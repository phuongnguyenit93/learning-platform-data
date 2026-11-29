# Session Manager và chiến lược lưu trạng thái

Ứng dụng chạy trên Apache Tomcat thường cần giữ trạng thái giữa các HTTP request: một người dùng đăng nhập, chọn ngôn ngữ, hoặc mở giỏ hàng qua nhiều lần truy cập. Servlet API cung cấp `HttpSession`, còn **Session Manager** trong Tomcat chịu trách nhiệm tạo, tra cứu, hết hạn và—khi được cấu hình—lưu hoặc sao chép phiên làm việc.

Tuy nhiên, cookie `JSESSIONID` vẫn còn trong browser **không có nghĩa** dữ liệu session vẫn tồn tại sau khi Tomcat khởi động lại, Context được deploy lại hoặc load balancer chuyển request sang node khác. Lựa chọn chiến lược lưu trạng thái cần dựa trên nhu cầu uptime, số instance, dung lượng session, bảo mật và khả năng vận hành.

## 1. HttpSession: định danh ở client, trạng thái ở server

HTTP không tự ghi nhớ người dùng giữa các request. Khi ứng dụng gọi `request.getSession()`, container trả về session hiện có hoặc tạo session mới. Ứng dụng có thể lưu thuộc tính bằng `setAttribute` và đọc lại qua `getAttribute`.

Ví dụ:

~~~java
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import jakarta.servlet.http.HttpSession;

import java.io.IOException;

public class CartServlet extends HttpServlet {
    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response)
            throws IOException {
        HttpSession session = request.getSession();
        String cartId = (String) session.getAttribute("cartId");

        if (cartId == null) {
            cartId = "CART-EXAMPLE";
            session.setAttribute("cartId", cartId);
        }

        response.setContentType("text/plain;charset=UTF-8");
        response.getWriter().println(cartId);
    }
}
~~~

Browser thường lưu cookie `JSESSIONID`. Cookie này mang **mã định danh phiên**, không mang toàn bộ thuộc tính Java của session. Tomcat tra session trong Manager của **Context ứng dụng** dựa trên ID đó.

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant T as Tomcat Context
    participant M as Session Manager
    B->>T: Request đầu tiên
    T->>M: Tạo hoặc lấy HttpSession
    M-->>T: Session ID và thuộc tính
    T-->>B: Set-Cookie JSESSIONID
    B->>T: Request tiếp theo + JSESSIONID
    T->>M: Tra cứu session
    M-->>T: Dữ liệu phiên
    T-->>B: Response của ứng dụng
~~~

Một Context có Session Manager riêng. Hai ứng dụng web khác nhau không tự chia sẻ `HttpSession` chỉ vì được deploy trong cùng JVM hoặc có cookie tên giống nhau.

## 2. Session Manager làm những việc gì?

Trong Catalina, mỗi Web Application Context được liên kết với một Manager. Servlet thao tác thông qua API `HttpSession` chuẩn, không cần biết Manager dùng RAM, file, database hay cơ chế cluster nào.

Các trách nhiệm quan trọng:

- Tạo ID phiên khó đoán và quản lý ánh xạ ID → session.
- Quản lý attribute, thời điểm tạo và thời điểm truy cập.
- Hết hạn phiên theo `maxInactiveInterval`.
- Vô hiệu hóa phiên khi ứng dụng gọi `invalidate()`.
- Phát thông báo vòng đời đến các listener liên quan.
- Lưu/phục hồi session theo cấu hình của Manager.
- Nếu được cấu hình clustering, chuyển trạng thái session giữa các node.

Cần phân biệt **Session Manager** với **database của ứng dụng**: Manager giữ trạng thái phiên HTTP; còn đơn hàng, thanh toán, dữ liệu khách hàng hay giao dịch cần có nguồn dữ liệu nghiệp vụ bền vững.

## 3. Vòng đời và API cơ bản của HttpSession

Một phiên được tạo khi ứng dụng yêu cầu, có thể được sử dụng trong nhiều request, rồi hết hạn vì không hoạt động hoặc bị hủy chủ động.

### Kiểm tra session mà không tạo phiên mới

~~~java
HttpSession session = request.getSession(false);
if (session == null) {
    response.sendError(HttpServletResponse.SC_UNAUTHORIZED);
    return;
}
~~~

`getSession(false)` không tạo session khi client chưa có phiên hợp lệ. Đây là cách phù hợp khi chỉ kiểm tra phiên hiện tại; tránh tạo session vô tình cho crawler hoặc request ẩn danh.

### Hủy phiên khi đăng xuất

~~~java
HttpSession session = request.getSession(false);
if (session != null) {
    session.invalidate();
}
~~~

`invalidate()` làm session server-side không còn hợp lệ và kích hoạt callback vòng đời tương ứng. Chỉ xóa cookie phía browser nhưng không invalidate phía server chưa đủ để thu hồi phiên.

### Listener để quan sát session

~~~java
import jakarta.servlet.annotation.WebListener;
import jakarta.servlet.http.HttpSessionEvent;
import jakarta.servlet.http.HttpSessionListener;

@WebListener
public class SessionAuditListener implements HttpSessionListener {
    @Override
    public void sessionCreated(HttpSessionEvent event) {
        // Tăng metric; không log nguyên session ID.
    }

    @Override
    public void sessionDestroyed(HttpSessionEvent event) {
        // Giảm metric hoặc giải phóng trạng thái phụ trợ phù hợp.
    }
}
~~~

Listener hữu ích cho metrics và cleanup, nhưng không nên chứa nghiệp vụ quan trọng có yêu cầu exactly-once chỉ dựa vào sự kiện session expiration; callback có thể không chạy nếu JVM chết đột ngột.

## 4. Chiến lược 1: StandardManager và session trong RAM

`org.apache.catalina.session.StandardManager` là Manager phổ biến trong Tomcat. Trong lúc ứng dụng hoạt động, các session thường nằm trong bộ nhớ JVM của instance.

~~~text
Browser A  --> Tomcat A
               └─ StandardManager
                    ├─ Session A
                    └─ Session B

Browser C  --> Tomcat B
               └─ StandardManager
                    └─ Session C
~~~

**Lợi ích:** đơn giản, tốc độ tra cứu trong RAM nhanh, không phụ thuộc vào một kho session riêng trong hoạt động thường ngày.

**Giới hạn:** session của Tomcat A không tự có mặt ở Tomcat B; số session và dung lượng attribute làm tăng heap/GC; JVM crash có thể làm mất dữ liệu chưa được lưu.

Mô hình này phù hợp ứng dụng nội bộ nhỏ, môi trường dev hoặc dịch vụ chấp nhận người dùng phải đăng nhập lại khi node lỗi. Không nên dùng local-only session mà lại cam kết failover trong suốt giữa nhiều instance.

## 5. StandardManager và persistence khi dừng bình thường

StandardManager có cơ chế serialize session ra file khi Context dừng **bình thường**, rồi khôi phục theo cấu hình và quy tắc của phiên bản Tomcat. Đây không phải cơ chế tự động ghi mọi thay đổi session liên tục ra đĩa.

Ví dụ cấu hình minh họa trong Context descriptor:

~~~xml
<Context>
    <Manager
        className="org.apache.catalina.session.StandardManager"
        pathname="SESSIONS.ser" />
</Context>
~~~

Một `pathname` tương đối thường được phân giải dưới thư mục làm việc của Context. Trường hợp đặt `pathname=""` có thể dùng để tắt persistence tương ứng. Cần đối chiếu mặc định của đúng phiên bản Tomcat thay vì giả định mọi môi trường đều cấu hình như ví dụ.

**Giới hạn cần nhớ:**

- Không bảo đảm khôi phục nếu JVM bị kill cưỡng bức, máy mất điện hoặc filesystem hỏng.
- Không tự đồng bộ session giữa các instance.
- Object lưu trong session phải serialize được và tương thích với code sau redeploy.
- File session có thể chứa dữ liệu nhạy cảm; phải bảo vệ quyền đọc/ghi, backup và vòng đời.
- Phiên hết hạn hoặc không đủ điều kiện khôi phục có thể không được phục hồi.

Nếu mục tiêu là "restart sạch không làm user mất phiên", hãy kiểm tra thực nghiệm với session dữ liệu thật. Nếu mục tiêu là "node chết bất kỳ vẫn giữ phiên", StandardManager persistence đơn thuần không đủ.

## 6. Chiến lược 2: PersistentManager và Store

Tomcat có `org.apache.catalina.session.PersistentManager` kết hợp với một Store để lưu và có thể swap/passivate các session theo chính sách riêng. Một số Store thường gặp:

- `FileStore`: lưu dữ liệu session trên filesystem.
- `JDBCStore`: lưu vào database theo schema/driver/cấu hình phù hợp.

Ví dụ minh họa:

~~~xml
<Context>
    <Manager
        className="org.apache.catalina.session.PersistentManager"
        saveOnRestart="true"
        minIdleSwap="60"
        maxIdleSwap="600">

        <Store
            className="org.apache.catalina.session.FileStore"
            directory="/var/lib/tomcat/session-store/shop" />
    </Manager>
</Context>
~~~

Đây là ví dụ về cấu trúc Manager–Store, không phải cấu hình production có thể copy nguyên. Ý nghĩa chính xác của `minIdleSwap`, `maxIdleSwap`, hành vi backup, timeout và mặc định cần đối chiếu tài liệu đúng phiên bản Tomcat.

Các điểm vận hành:

- Store không nhất thiết được cập nhật sau **mỗi lần setAttribute**.
- Việc serialize/deserialize tốn CPU và I/O, đặc biệt với session lớn.
- Cần giới hạn dung lượng, bảo vệ quyền và giám sát lỗi I/O.
- FileStore cục bộ không tự trở thành shared session store an toàn giữa nhiều node.
- JDBCStore thêm phụ thuộc database, kết nối, schema và độ trễ.
- Khi dữ liệu Java thay đổi giữa các lần deploy, session đã lưu có thể không còn đọc được.

Dùng PersistentManager khi cần chiến lược swap/persistence cụ thể và đã hiểu rõ các tình huống mất điện, lỗi store, failover và lớp dữ liệu phiên.

## 7. Chiến lược 3: Tomcat cluster và session replication

Với nhiều instance phục vụ cùng ứng dụng, Tomcat có cơ chế cluster session replication nếu triển khai và cấu hình đầy đủ.

| Manager | Ý tưởng | Điểm đánh đổi |
|---|---|---|
| `DeltaManager` | Sao chép các thay đổi session theo cơ chế cluster tới các thành viên phù hợp | Chi phí mạng/serialization có thể tăng nhanh khi nhiều node hoặc session thay đổi thường xuyên |
| `BackupManager` | Sử dụng cách tổ chức phiên chính và phiên sao lưu trong cluster | Cần hiểu node backup, membership, failover và cách đồng bộ |

Chỉ đổi `className` Manager chưa đủ để bật HA. Cần cấu hình `Cluster`, channel/transport, membership, replication valve, mạng riêng và các thành phần được hỗ trợ đúng phiên bản.

~~~mermaid
flowchart LR
    B[Client] --> LB[Load balancer]
    LB --> A[Tomcat A]
    LB --> C[Tomcat B]
    A <-->|Replicate session| C
    A --> DB[(Database nghiệp vụ)]
    C --> DB
~~~

Khi A lỗi, B có thể tiếp tục với bản sao session nếu dữ liệu đã kịp đồng bộ, session vẫn còn hạn và application classes tương thích. Không thể mặc định rằng mọi thay đổi ở thời điểm ngay trước crash đã được replicate thành công.

**Checklist cluster:** session nhỏ và serializable; cấu hình ứng dụng/context nhất quán; kết nối replication chỉ giữa node tin cậy; thông lượng mạng/GC đủ; log replication có giám sát; kiểm thử việc node chết đúng lúc session đang thay đổi.

## 8. Session affinity: sticky session không phải replication

Load balancer có thể được cấu hình **session affinity** để nhiều request của cùng user quay về cùng Tomcat instance.

~~~text
Browser A --> LB --> Tomcat A (có session A)
Browser A --> LB --> Tomcat A (request tiếp)
Browser B --> LB --> Tomcat B (có session B)
~~~

Tomcat cho phép cấu hình route trong Engine:

~~~xml
<Engine
    name="Catalina"
    defaultHost="localhost"
    jvmRoute="tomcat-a">
    <!-- Host và ứng dụng -->
</Engine>
~~~

Mỗi instance dùng một route ID riêng. Một số load balancer có thể sử dụng suffix của session ID hoặc một cookie affinity riêng để quyết định node; cần kiểm tra cấu hình cụ thể, không giả định proxy tự hiểu `jvmRoute`.

**Sticky session chỉ giúp định tuyến trở lại node đang giữ session.** Nếu node đó mất, node dự phòng không tự có dữ liệu cũ trừ khi triển khai replication/shared store. Khi rolling deployment, việc rút node ra khỏi pool có thể làm người dùng của node đó mất phiên.

## 9. Chiến lược 4: session store dùng chung bên ngoài JVM

Một số framework hoặc thư viện tích hợp hỗ trợ lưu trạng thái phiên vào Redis/database, ví dụ mô hình dùng Spring Session với ứng dụng tương thích. Đây **không phải** khả năng tự động có sẵn khi chỉ bật StandardManager mặc định của Tomcat.

~~~text
                    Load balancer
                     /          \
                  Tomcat A    Tomcat B
                     \          /
                      \        /
                    Shared Session Store
                     Redis / Database
~~~

Lợi ích có thể đạt:

- Node khác có thể truy cập session đã được ghi vào store.
- Giảm phụ thuộc vào local JVM state; thuận lợi hơn khi autoscaling.
- TTL và giám sát session có thể tập trung.
- Rollout/replace instance linh hoạt hơn nếu dữ liệu vẫn tương thích.

Đánh đổi và rủi ro:

- Thêm network round-trip và latency; store có thể là bottleneck.
- Cần HA, backup, truy cập mạng an toàn và giám sát store.
- Session data phải có schema/serializer tương thích giữa version ứng dụng.
- Cần hiểu TTL được làm mới khi nào và cách xử lý kết nối store lỗi.
- Hai request cùng ghi session có thể xung đột hoặc gây lost update.
- Shared store không tự giải quyết idempotency của đơn hàng/thanh toán.

Nếu ứng dụng dùng framework riêng, phải kiểm tra compatibility Jakarta Servlet/Tomcat cùng thứ tự tích hợp Filter hoặc session wrapper trong request pipeline.

## 10. Bảng so sánh lựa chọn lưu session

| Phương án | Khả năng qua crash | Nhiều instance | Độ phức tạp | Phù hợp |
|---|---|---|---|---|
| StandardManager chỉ RAM | Không bảo đảm | Không chia sẻ tự động | Thấp | Dev, nội bộ, chấp nhận đăng nhập lại |
| StandardManager persistence khi stop sạch | Phụ thuộc việc dừng đúng và serialization; không bảo đảm crash | Không chia sẻ tự động | Thấp–trung bình | Restart có kiểm soát |
| PersistentManager + Store | Phụ thuộc chính sách ghi và độ bền Store | Không tự bảo đảm HA | Trung bình | Passivation/swap và persistence có kiểm thử |
| DeltaManager / BackupManager | Có thể nếu bản sao đã tồn tại | Có, trong cluster cấu hình đúng | Cao | HA cụm Tomcat |
| External session store | Phụ thuộc độ bền và HA store | Có thể dùng chung | Trung bình–cao | Scale nhiều instance, container orchestration |
| API không phụ thuộc server-side session | Không cần khôi phục HttpSession | Thuận lợi hơn cho stateless request | Thiết kế auth và data riêng | API token-based |

Chọn theo SLA, mức cho phép user phải đăng nhập lại, mục tiêu RTO/RPO, lượng session, tần suất cập nhật, số node, độ trễ và khả năng vận hành. Không có một lựa chọn tối ưu cho mọi hệ thống.

## 11. Session và JWT/token-based authentication

Server-side HttpSession và JWT là hai cách thiết kế trạng thái xác thực khác nhau.

- Session có thể được thu hồi phía server bằng `invalidate` hoặc chính sách Manager, nhưng yêu cầu store/route phù hợp khi nhiều node.
- Access token/JWT có thể được xác minh mà không cần đọc HttpSession ở mỗi request, nhưng thu hồi trước hạn và bảo vệ refresh token cần cơ chế riêng.
- JWT ký số **không mặc nhiên mã hóa payload**; không đặt dữ liệu bí mật vào token mà client có thể đọc.
- API stateless vẫn cần database cho dữ liệu nghiệp vụ và có thể cần token revocation, quota hoặc trạng thái bảo mật.

Ứng dụng có thể dùng session cookie cho giao diện web và token cho API. Đừng đổi cả kiến trúc session chỉ vì một thành phần dùng JWT.

## 12. Timeout và điều kiện session hết hạn

Trong deployment descriptor của ứng dụng:

~~~xml
<session-config>
    <!-- Đơn vị: phút -->
    <session-timeout>30</session-timeout>
</session-config>
~~~

Trong Java:

~~~java
HttpSession session = request.getSession();
session.setMaxInactiveInterval(15 * 60); // Đơn vị: giây
~~~

**Đơn vị khác nhau:** `session-timeout` trong `web.xml` dùng phút, còn `setMaxInactiveInterval(int)` dùng giây. Giá trị âm trong API biểu thị không hết hạn vì inactivity, thường không phù hợp phiên xác thực production.

| Loại timeout | Hết hạn điều gì? |
|---|---|
| HttpSession idle timeout | Phiên không được sử dụng quá khoảng thời gian cho phép |
| Absolute login lifetime | Thời gian đăng nhập tối đa dù session vẫn active; thường do app/identity system quản lý |
| Load balancer idle timeout | HTTP/TCP connection không hoạt động, không phải HttpSession |
| External store TTL | Bản ghi session trong Redis/database; phải đồng bộ chính sách với ứng dụng |
| Remember-me token lifetime | Token nhớ đăng nhập có vòng đời/thu hồi riêng |

Thời điểm session được thực sự dọn có thể phụ thuộc request hoặc background expiry scan. Không suy đoán lịch dọn chính xác đến mili giây từ cấu hình idle timeout.

## 13. Dữ liệu nào nên hoặc không nên lưu vào HttpSession?

**Nên lưu dữ liệu nhỏ, có thể tái tạo hoặc tham chiếu:**

- ID user hoặc thông tin phiên xác thực được kiểm soát.
- Locale, timezone, tùy chọn giao diện.
- Mã giỏ hàng, mã bản nháp hoặc mã công việc được lưu bền vững.
- Một số trạng thái tương tác ngắn hạn với TTL rõ ràng.

**Tránh lưu:**

- JDBC `Connection`, `EntityManager`, thread, socket, file handle.
- Object graph lớn hoặc cache nghiệp vụ cho từng user.
- Password, private key hoặc credential nhạy cảm không được bảo vệ.
- Dữ liệu quan trọng chỉ tồn tại trong session RAM.
- Object không serializable nếu cần persistence/replication.
- Trạng thái transactional mà client có thể gửi lại nhiều lần.

Ví dụ nếu mỗi session chứa 200 KB và có 20.000 phiên hoạt động, payload thô đã xấp xỉ **4 GB**, chưa tính overhead object, Manager, JDK và garbage collector. Vì vậy, giữ session nhỏ thường quan trọng hơn chỉ tăng JVM heap.

## 14. Serializable và tương thích qua redeploy

Persistence và replication thường cần serialize session attribute. Ví dụ một DTO đơn giản:

~~~java
package com.example.web;

import java.io.Serializable;

public final class CartPreferences implements Serializable {
    private static final long serialVersionUID = 1L;

    private final String currency;
    private final String locale;

    public CartPreferences(String currency, String locale) {
        this.currency = currency;
        this.locale = locale;
    }

    public String getCurrency() { return currency; }
    public String getLocale() { return locale; }
}
~~~

Chỉ `implements Serializable` không bảo đảm object đọc lại được sau mọi bản release. Rủi ro gồm thay tên package/class, đổi `serialVersionUID`, thay kiểu field, thiếu nested dependency, hoặc hai phiên bản định nghĩa cùng class nhưng có logic khác nhau.

**Mẫu thiết kế an toàn hơn:** lưu các định danh, field đơn giản, schema version rõ ràng, rồi lấy dữ liệu nghiệp vụ hiện tại từ database. Tránh serialize cả graph entity/JPA proxy.

Dữ liệu Java serialized phải được bảo vệ khỏi thay đổi trái phép: deserialization object từ nơi không đáng tin cậy có thể tạo nguy cơ bảo mật. Giới hạn quyền ghi store, bảo vệ đường truyền và kiểm soát class/format được phục hồi.

## 15. Cạnh tranh giữa các request cùng session

Cùng một người có thể mở hai tab và tạo request đồng thời:

~~~text
Tab A: đọc cartQuantity = 2
Tab B: đọc cartQuantity = 2
Tab A: tăng rồi ghi = 3
Tab B: tăng rồi ghi = 3
Kết quả: mất một lần cập nhật
~~~

Container có thể bảo vệ cấu trúc quản lý attribute nội bộ, nhưng không bảo đảm tính nguyên tử của toàn bộ chuỗi đọc–sửa–ghi và không làm object Java mutable trở nên thread-safe.

Biện pháp phù hợp:

- Transaction/optimistic locking ở database cho dữ liệu nghiệp vụ.
- Dùng lệnh cập nhật nguyên tử khi phù hợp.
- Không giữ lock phiên trong lúc chờ database/network dài.
- Với external store, tìm hiểu chính sách last-write-wins, compare-and-set hoặc conflict handling.
- Không xem `synchronized(session)` là khóa xuyên node: nó chỉ đồng bộ những thread dùng đúng object trong cùng JVM.

## 16. Bảo mật session cookie và session fixation

Mã session có thể được dùng để giả mạo người dùng nếu bị đánh cắp. Cần áp dụng:

- **Secure:** chỉ gửi cookie session qua HTTPS.
- **HttpOnly:** ngăn JavaScript thông thường đọc trực tiếp cookie.
- **SameSite:** chọn Lax/Strict/None theo luồng cross-site; với None, browser hiện đại thường yêu cầu Secure.
- **Path/Domain:** giới hạn cookie vào phạm vi cần thiết.
- Không log JSESSIONID đầy đủ hoặc gửi ID trong URL nếu tránh được.
- Thiết kế chống CSRF cho thao tác thay đổi trạng thái; SameSite không thay thế mọi biện pháp CSRF.
- Xoay ID khi đăng nhập và hủy phiên khi đăng xuất.

Ví dụ cấu hình cookie session:

~~~xml
<session-config>
    <session-timeout>30</session-timeout>
    <cookie-config>
        <http-only>true</http-only>
        <secure>true</secure>
    </cookie-config>
</session-config>
~~~

Nếu TLS kết thúc tại reverse proxy, phải xử lý forwarded scheme một cách đáng tin cậy và không cho client truy cập backend bằng kênh HTTP không được kiểm soát.

Sau khi xác thực thành công có thể gọi:

~~~java
request.changeSessionId();
~~~

Đây là biện pháp chống session fixation theo Servlet API. Nếu framework bảo mật đã tự đổi ID, cần tránh nhân đôi hoặc làm sai lifecycle. Logout phải invalidate server-side session và thu hồi credential/token khác theo chính sách ứng dụng.

Tomcat có cấu hình CookieProcessor như `sameSiteCookies` ở những phiên bản hỗ trợ. Hãy kiểm tra đúng nhánh Tomcat và các yêu cầu callback/SSO cross-site trước khi chọn giá trị.

## 17. Failover, rolling deployment và session

Giả sử hai instance:

~~~text
Browser --> Load balancer --> Tomcat A (v1)
                          --> Tomcat B (v1)
~~~

Nếu A bị rút khỏi pool:

| Chiến lược hiện tại | Hậu quả có thể |
|---|---|
| Chỉ RAM tại A | User chuyển sang B thường mất phiên |
| Sticky vào A nhưng A đã dừng | Sticky không còn giúp ích |
| Replication A → B | B có thể tiếp tục nếu đã nhận session và lớp tương thích |
| Shared session store | B có thể tiếp tục nếu store và TTL vẫn hợp lệ |
| Parallel deployment v1/v2 | Session cũ có thể tiếp tục vào Context version cũ theo chính sách Tomcat |

Rolling deployment đảm bảo duy trì năng lực phục vụ tổng thể khi triển khai đúng, **không tự đảm bảo giữ session cho từng người dùng**.

Khi lên kế hoạch release cần kiểm tra dữ liệu session cũ/mới, database schema tương thích, drain traffic, session affinity, số active sessions và khả năng rollback. Nếu hai version cùng đọc/write store, hãy áp dụng schema/session compatibility thay vì giả định dữ liệu Java serialized sẽ luôn tương thích.

## 18. Parallel deployment và session theo phiên bản Context

Tomcat hỗ trợ đặt tên WAR với `##`:

~~~text
webapps/
├── shop##v1.war
└── shop##v2.war
~~~

Hai artifact cùng có context path `/shop` nhưng khác version. Tomcat có thể tiếp tục chuyển request mang session đã gắn với version cũ tới version đó, trong khi request mới không có session phù hợp thường được đưa tới version mới theo quy tắc lựa chọn version.

Cần lưu ý:

- V1 và v2 vẫn có thể dùng chung database/cache/message broker.
- Session của v1 không tự trở thành session v2.
- Khi undeploy v1, những session cũ còn tồn tại có thể bị gián đoạn.
- Cần giám sát số active sessions theo từng version và quyết định thời điểm gỡ v1.

Parallel deployment giúp giảm rủi ro thay đổi class session trong một đợt release, nhưng không bảo vệ session nếu **cả JVM chứa hai Context version** bị mất.

## 19. Metrics và chẩn đoán session

Tomcat thường cung cấp metrics Manager qua JMX, nhưng tên ObjectName/attribute thay đổi theo phiên bản và Context. Nên theo dõi:

| Tín hiệu | Ý nghĩa |
|---|---|
| Active sessions | Số session đang tồn tại |
| Session creation / expiration | Tốc độ tạo, hết hạn hoặc session churn |
| Rejected sessions | Có chạm giới hạn session khi được cấu hình |
| Size của attribute/session serialized | Áp lực heap, store và replication |
| Store read/write latency | Nguy cơ delay hoặc lỗi phục hồi |
| Replication failures | Mất hoặc chậm đồng bộ giữa node |
| Heap/GC pause | Tác động của nhiều session hoặc object lớn |
| Login rate sau rollout | Tỷ lệ người dùng bị đăng xuất bất ngờ |
| Load balancer routing | Affinity có chuyển đúng node hay không |

Một số lỗi thường gặp:

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Đăng nhập lại sau restart | RAM-only hoặc persistence không hoạt động | Manager, pathname/Store, log shutdown/restore |
| Mất session khi chuyển node | Thiếu replication/shared store hoặc sticky sai | LB route, jvmRoute, cluster/store |
| `InvalidClassException` khi restore | Class serialization không tương thích | Package, serialVersionUID, phiên bản WAR |
| Cookie vẫn có nhưng session không tồn tại | Session đã hết hạn, sai Context/cookie path hoặc sai node | JSESSIONID, Manager, TTL, Context |
| Session tăng nhanh và heap đầy | Vô tình tạo session, timeout quá dài, attribute lớn | `getSession()`, heap, active count |
| Giỏ hàng mất cập nhật | Hai request đồng thời sửa trạng thái | Transaction, locking và code service |
| Đăng xuất không thật sự thu hồi | Chỉ xóa cookie, token khác vẫn dùng được | Invalidate, auth framework, revocation |
| External store quá tải | Session lớn, tần suất ghi cao, store là bottleneck | Store QPS/latency, serializer, cache |
| Replication không đồng bộ kịp | Node crash sát thời điểm thay đổi attribute | Cluster health, lag, failover test |

Không đưa session ID nguyên vẹn hoặc thuộc tính nhạy cảm vào access log. Dùng correlation ID riêng nếu cần nối dữ liệu giữa các tầng.

## 20. Bài thực hành kiểm thử restart và failover

Tạo một Servlet đếm request theo session, ví dụ URL `/session-counter`. Đoạn dưới dùng Jakarta API cho Tomcat 10.1; với Tomcat 9 cần dùng namespace `javax.servlet`.

~~~java
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import jakarta.servlet.http.HttpSession;
import java.io.IOException;

@WebServlet("/session-counter")
public class SessionCounterServlet extends HttpServlet {
    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response)
            throws IOException {
        HttpSession session = request.getSession();
        Integer prior = (Integer) session.getAttribute("counter");
        int next = prior == null ? 1 : prior + 1;
        session.setAttribute("counter", next);
        response.setContentType("text/plain;charset=UTF-8");
        response.getWriter().println("count=" + next);
    }
}
~~~

Giữ cookie bằng curl:

~~~bash
curl -i -c cookies.txt -b cookies.txt \
  http://127.0.0.1:8080/shop/session-counter

curl -i -c cookies.txt -b cookies.txt \
  http://127.0.0.1:8080/shop/session-counter
~~~

Lần lượt thường nhận `count=1` và `count=2`. Sau đó trên **staging**, thử:

1. Restart Tomcat bình thường và gửi request tiếp bằng cookie cũ.
2. Nếu có môi trường thử nghiệm phù hợp, dừng instance đột ngột và kiểm tra điều kiện mất phiên.
3. Với nhiều node, gửi request qua node A rồi B, so sánh sticky và non-sticky routing.
4. Kích hoạt cơ chế persistence, replication hoặc shared store được chọn, kiểm tra log/metric tương ứng.
5. Redeploy phiên bản WAR mới có thay đổi cấu trúc attribute và quan sát compatibility.
6. Kiểm tra song song cookie JSESSIONID và **giá trị attribute thực**: cookie còn không chứng minh session còn.

Không thử kill production hoặc thay đổi dữ liệu nhạy cảm thật chỉ để quan sát mất session.

## 21. Các kịch bản lựa chọn chiến lược

**Một Tomcat instance, ứng dụng nội bộ:** StandardManager trong RAM thường đủ nếu chấp nhận đăng nhập lại sau lỗi. Giữ session nhỏ, timeout hợp lý, có backup nghiệp vụ riêng.

**Một instance cần giữ session sau restart sạch:** có thể dùng StandardManager persistence hoặc PersistentManager, nhưng phải thử hành vi serialization và restore từ cùng artifact, và không hứa bảo vệ khi JVM crash.

**Nhiều node, yêu cầu HA:** đánh giá Tomcat cluster replication so với shared session store theo băng thông, số node, mức session churn và khả năng vận hành.

**Hệ thống container hóa, autoscaling liên tục:** giảm phụ thuộc vào local JVM; cân nhắc session store chung qua framework tương thích hoặc thiết kế API stateless với auth và database riêng.

**Rolling deployment thay đổi model:** ưu tiên dữ liệu phiên nhỏ và có version, test compatibility giữa v1/v2; cân nhắc parallel deployment để duy trì phiên cũ trong giai đoạn chuyển đổi.

## 22. Checklist production

- [ ] Đã xác định ứng dụng thực sự cần những attribute nào trong HttpSession.
- [ ] Đã chọn rõ StandardManager, PersistentManager, cluster manager hay external session layer.
- [ ] Đã thử restart, crash và failover theo SLA dự kiến.
- [ ] Idle timeout, absolute session lifetime và external store TTL tương thích.
- [ ] Cookie session có Secure, HttpOnly, SameSite và phạm vi path/domain thích hợp.
- [ ] Đã rotate ID sau login, invalidate đầy đủ khi logout và bảo vệ CSRF.
- [ ] Session nhỏ; không lưu JDBC Connection, Thread, secret hoặc dữ liệu nghiệp vụ duy nhất.
- [ ] Các attribute cần persistence/replication có thể serialize và tương thích khi redeploy.
- [ ] Concurrent request cùng session có chiến lược tránh lost update.
- [ ] Sticky session, jvmRoute, replication/store phù hợp với load balancer.
- [ ] Cluster/store được bảo vệ, giám sát và thử failover.
- [ ] Không dùng session persistence làm thay thế cho transaction và backup nghiệp vụ.
- [ ] Có metric active sessions, session churn, store I/O, replication error, heap/GC.
- [ ] Đã thử rolling deployment và rollback với session cũ/mới trên staging.
- [ ] Có runbook điều tra khi user bị logout hàng loạt hoặc store không khả dụng.

**Kết luận:** HttpSession là API để ứng dụng truy cập trạng thái phiên, còn **Session Manager và kiến trúc lưu trữ** quyết định dữ liệu phiên có nằm trong RAM, có được ghi xuống Store hoặc sao chép giữa các node hay không. Persistence khi shutdown sạch không giống failover; sticky session không phải replication; external store cải thiện chia sẻ trạng thái nhưng thêm chi phí và yêu cầu nhất quán. Giữ session nhỏ, kiểm soát bảo mật và tách dữ liệu nghiệp vụ bền vững khỏi vòng đời Tomcat là nền tảng cho triển khai production ổn định.

