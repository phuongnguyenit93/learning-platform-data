# Khôi phục session qua khởi động lại và giới hạn thực tế

## 1. Khôi phục session có nghĩa là gì?

Trong ứng dụng Java web chạy trên Apache Tomcat, `HttpSession` cho phép giữ trạng thái giữa nhiều HTTP request của cùng một phiên làm việc. Một session thường có định danh `JSESSIONID` được trình duyệt gửi lại bằng cookie, trong khi dữ liệu như mã giỏ hàng, tùy chọn tạm thời hoặc dấu hiệu đăng nhập được lưu ở phía server.

Khi Tomcat dừng rồi khởi động lại, **trạng thái trong heap của JVM cũ không còn tồn tại**. Nếu muốn một session cũ tiếp tục sử dụng được sau restart, phải có một cơ chế lưu trạng thái ra nơi khác và nạp lại khi ứng dụng chạy tiếp. Tomcat có các cơ chế Session Manager hỗ trợ điều này trong những điều kiện nhất định, nhưng chúng **không phải cam kết giữ mọi session qua mọi kiểu sự cố**.

Những câu hỏi quan trọng khi thiết kế là:

- Đang muốn sống sót qua **shutdown sạch rồi start lại**, hay qua **crash, mất điện, kill -9**, lỗi node và nâng cấp ứng dụng?
- Cookie `JSESSIONID` của client có còn hay không? Session trên server đã được lưu và có thể nạp lại chưa?
- Những object trong session có serialize/deserialize được không, và có tương thích với phiên bản code mới không?
- Session có hết hạn trong lúc dịch vụ dừng hay không?
- Một Tomcat instance, nhiều instance độc lập hay nhiều node có load balancer?
- Mức mất dữ liệu và thời gian phục hồi nào có thể chấp nhận?

Bài này giải thích cơ chế thực tế của Tomcat và ranh giới giữa **khôi phục sau restart**, **lưu bền trạng thái nghiệp vụ** và **high availability**.

## 2. Phân biệt HttpSession, session ID và cookie

Một session có hai mặt:

1. **Phía client:** browser lưu cookie `JSESSIONID` nếu chính sách cookie cho phép. Cookie chủ yếu chứa định danh opaque, không phải toàn bộ object giỏ hàng hay quyền của người dùng.
2. **Phía server:** Session Manager của web application quản lý bản ghi session, thời điểm truy cập, timeout và các attribute mà ứng dụng đặt qua `setAttribute()`.

Ví dụ:

~~~java
HttpSession session = request.getSession();
session.setAttribute("cartId", "cart-42");
~~~

Browser có thể nhận response:

~~~http
HTTP/1.1 200 OK
Set-Cookie: JSESSIONID=opaque-id; Path=/shop; Secure; HttpOnly
Content-Type: text/plain

Cart saved
~~~

Request tiếp theo:

~~~http
GET /shop/cart HTTP/1.1
Host: shop.example.com
Cookie: JSESSIONID=opaque-id

~~~

Nếu server đã mất session `opaque-id` sau restart, cookie còn trong browser không tự khôi phục được dữ liệu. Ngược lại, nếu Manager đã nạp lại session nhưng browser xóa cookie, người dùng có thể không truy cập lại được session cũ thông qua định danh đó.

Định danh session cũng không phải bằng chứng đầy đủ cho authentication còn hiệu lực. Ứng dụng vẫn phải kiểm tra user account, token, timeout, revocation và các chính sách bảo mật theo mô hình xác thực đang dùng.

## 3. Ba khái niệm thường bị nhầm

| Khái niệm | Mục tiêu | Ví dụ | Giới hạn |
|---|---|---|---|
| Session persistence | Lưu và khôi phục trạng thái session | Ghi session ra file khi Tomcat dừng bình thường | Không bảo đảm có snapshot mới nhất nếu tiến trình chết đột ngột |
| Session replication / shared session | Giúp node khác có thể tìm hoặc sử dụng session | Replication, external session store | Có thể có độ trễ, xung đột và lỗi khi mạng chia cắt |
| Dữ liệu nghiệp vụ bền vững | Không mất thông tin quan trọng khi session mất | Database lưu đơn hàng và thanh toán | Cần transaction, backup và chính sách nhất quán riêng |

**Session có thể mất mà dữ liệu nghiệp vụ vẫn đúng** là một thiết kế được ưu tiên. Ví dụ, giỏ hàng tạm có thể được tái tạo từ database hoặc từ cart ID đã xác thực. Trạng thái đơn hàng đã thanh toán không nên chỉ nằm trong `HttpSession`, dù Tomcat có bật persistence.

Không coi file session của Tomcat là database chính hoặc cơ chế disaster recovery. Đó là định dạng và vòng đời gắn với container, class Java và cấu hình ứng dụng.

## 4. Vòng đời một session qua shutdown và startup

Một luồng khôi phục lý tưởng ở một Tomcat instance:

~~~text
User sends cookie JSESSIONID
             |
             v
Tomcat /shop Context
             |
             v
Session Manager: session A
  - userId = 42
  - cartId = cart-42
             |
     normal shutdown
             |
             v
Manager serializes eligible sessions
             |
             v
Persistence file / session store
             |
    Tomcat JVM process stops
             |
          startup
             |
             v
Context and Session Manager initialize
             |
             v
Manager loads/deserializes sessions
             |
             v
Browser requests with old JSESSIONID
             |
             v
Session A reused if valid and compatible
~~~

Mỗi mũi tên là một điều kiện, không phải điều bảo đảm. Nếu shutdown không sạch, quá trình ghi file thất bại, file bị mất, class thay đổi không tương thích, session hết hạn hoặc cookie không còn, trạng thái không được phục hồi như kỳ vọng.

Cần kiểm tra **cơ chế Manager thực sự được cấu hình**, chứ không chỉ xem tính năng “session” đang có trong ứng dụng.

## 5. StandardManager và persistence khi dừng bình thường

Với một Context Tomcat thông thường, `StandardManager` là một Session Manager phổ biến. Nó quản lý các session trong bộ nhớ và có cơ chế lưu session phục vụ **shutdown/startup bình thường**, nếu chức năng persistence được bật theo cấu hình.

Một Context descriptor minh họa:

~~~xml
<Context>
    <Manager
        className="org.apache.catalina.session.StandardManager"
        pathname="SESSIONS.ser" />
</Context>
~~~

Thuộc tính `pathname` xác định tệp dùng để lưu trạng thái session. Với đường dẫn tương đối, vị trí được diễn giải theo working directory của Context theo quy tắc Tomcat, thường dưới cây `work` của instance. Không đoán đường dẫn trên một máy production: kiểm tra config và log của phiên bản thực tế.

Tệp `SESSIONS.ser` được dùng trong quá trình lưu và khôi phục trạng thái, không phải nhật ký giao dịch được ghi đồng bộ sau mỗi `session.setAttribute()`. Vì vậy, nếu JVM chết đột ngột trước khi snapshot được tạo thì thay đổi session trong heap có thể không còn.

Ví dụ cấu hình vô hiệu hóa chức năng lưu bằng StandardManager:

~~~xml
<Context>
    <Manager
        className="org.apache.catalina.session.StandardManager"
        pathname="" />
</Context>
~~~

`pathname=""` có ý nghĩa tắt tính năng lưu trên shutdown đối với cấu hình StandardManager hỗ trợ thuộc tính này. Không dùng đoạn trên nếu yêu cầu nghiệp vụ là khôi phục session. Luôn kiểm tra tài liệu đúng phiên bản Tomcat trước khi thay default.

**Quan trọng:** Việc StandardManager có thuộc tính `pathname` không chứng minh session sẽ được giữ sau mọi thao tác redeploy, reload hoặc crash. Cần test trực tiếp kịch bản mà hệ thống phải đáp ứng.

## 6. Tệp session được lưu ở đâu?

Trong cấu hình thường gặp, session file có thể được tạo dưới Context work directory, ví dụ dạng:

~~~text
$CATALINA_BASE/
└── work/
    └── Catalina/
        └── localhost/
            └── shop/
                └── SESSIONS.ser
~~~

Đường dẫn cụ thể phụ thuộc Engine, Host, Context, cấu hình Manager và cách hệ thống triển khai Tomcat. Nếu `pathname` là đường dẫn tuyệt đối, hãy đảm bảo thư mục đích có quyền truy cập chính xác và không nằm trong vị trí bị xóa bởi hệ thống cleanup tự động.

Một lỗi phổ biến trong container/Kubernetes là filesystem cho session nằm trên lớp lưu trữ tạm. Khi Pod bị thay thế, toàn bộ dữ liệu local có thể biến mất ngay cả khi file đã được ghi lúc shutdown. Việc Pod mới chạy cùng tên service không có nghĩa nó có cùng filesystem.

Không sao chép tệp session từ instance khác rồi nạp tùy tiện. Session đã serialize phụ thuộc vào code, version, classloader và metadata của ứng dụng; copy giữa node có thể không tương thích hoặc gây session hijacking nếu không kiểm soát.

## 7. Điều gì thực sự xảy ra khi Tomcat stop/start?

Hãy phân biệt:

- **Graceful shutdown:** Tomcat nhận lệnh stop phù hợp, cho các thành phần hoàn tất vòng đời dừng và Manager có cơ hội lưu session. Khả năng phục hồi cao hơn nếu file ghi thành công và không bị xóa.
- **Restart service có thời hạn ngắn:** systemd/service manager gửi tín hiệu dừng nhưng có thể cưỡng bức kill nếu vượt timeout. Manager không chắc hoàn tất serialization nếu thời gian không đủ.
- **Kill -9, crash JVM, OOM kill, mất điện:** Manager không có cơ hội đảm bảo snapshot lúc shutdown; StandardManager thông thường không phải giải pháp chống mất session cho các tình huống này.
- **Restart container mới với ephemeral storage:** ngay cả shutdown sạch cũng có thể mất file khi volume cũ không được giữ lại.
- **Ứng dụng redeploy/reload riêng lẻ:** lifecycle của Context và Manager thay đổi; khả năng giữ session phụ thuộc quy tắc deploy, cấu hình Manager, tệp và tính tương thích của app.

Nên đo cả thời gian stop, số session trước và sau restart, log save/load và số phiên thực sự được nhận lại. Không chỉ kiểm tra lệnh `systemctl restart tomcat` trả exit code 0 rồi kết luận persistence thành công.

## 8. Chỉ object có thể serialize mới phù hợp để lưu

Tomcat không thể phục hồi một tham chiếu JVM trực tiếp sang tiến trình khác. Các attribute cần được biểu diễn dưới dạng dữ liệu có thể tuần tự hóa.

Với Java serialization, `java.io.Serializable` là hợp đồng quan trọng cho các object được lưu theo cơ chế này. Một object gốc implements Serializable chưa đủ nếu nó chứa trường tham chiếu tới object không serializable và không được đánh dấu/transformed phù hợp.

Ví dụ DTO nhỏ, tương đối ổn định:

~~~java
package com.example.session;

import java.io.Serializable;

public final class CartSummary implements Serializable {
    private static final long serialVersionUID = 1L;

    private final String cartId;
    private final int itemCount;

    public CartSummary(String cartId, int itemCount) {
        this.cartId = cartId;
        this.itemCount = itemCount;
    }

    public String getCartId() {
        return cartId;
    }

    public int getItemCount() {
        return itemCount;
    }
}
~~~

Servlet sử dụng:

~~~java
HttpSession session = request.getSession();
session.setAttribute("cart", new CartSummary("cart-42", 3));
~~~

`CartSummary` chỉ chứa String và int, có `serialVersionUID` ổn định. Trong hệ thống thực tế, nên lưu tối thiểu một `cartId` hoặc định danh có thể truy vấn lại từ database; các số lượng, giá và trạng thái có thể thay đổi không nên chỉ là sự thật duy nhất trong session.

Dữ liệu serialize không nhất thiết được mã hóa; hãy xem file session là dữ liệu nhạy cảm nếu attribute chứa định danh cá nhân, access token hoặc trạng thái đăng nhập.

## 9. Những object không nên lưu trong HttpSession

Tránh đưa các object sau vào session:

| Loại dữ liệu | Vấn đề khi khôi phục | Lựa chọn tốt hơn |
|---|---|---|
| `Connection` JDBC, transaction, ResultSet | Tài nguyên gắn với connection/process, không thể khôi phục nguyên trạng | Giữ trong request/service; mở lại khi cần |
| `HttpServletRequest`, `HttpServletResponse` | Gắn với vòng đời request và socket | Lưu mã tham chiếu hoặc dữ liệu đã trích xuất |
| `Thread`, `ExecutorService`, lock | Gắn với JVM/thread đang chạy | Khởi tạo như resource cấp ứng dụng sau startup |
| Hibernate EntityManager hoặc entity graph lớn | Không phù hợp serialize, lazy proxy/class thay đổi | Lưu khóa chính/DTO nhỏ, truy vấn lại |
| InputStream, OutputStream, FileDescriptor | Trạng thái I/O không đại diện được sau restart | Lưu thông tin vị trí hoặc ID object storage |
| Cache lớn hoặc collection vô hạn | Tệp session lớn, load chậm, heap tăng | Cache chuyên dụng hoặc store ngoài |
| Token bí mật dạng rõ | File session trở thành nguồn rò rỉ bí mật | Lưu ít nhất có thể, kiểm soát secret và session policy |

Nếu class có trường `transient`, trường đó không được Java serialization lưu; sau deserialize, giá trị phải được khởi tạo lại khi cần. Không dựa vào `transient` để “giữ” một JDBC connection xuyên restart.

Một ứng dụng có thể chạy bình thường hàng tuần rồi chỉ gặp `NotSerializableException` tại thời điểm shutdown. Vì thế, cần thử vòng đời persistence trên staging, không chờ đến ngày maintenance production.

## 10. serialVersionUID và tương thích qua phiên bản ứng dụng

Java deserialization phụ thuộc tên class, cấu trúc class và `serialVersionUID`. Nếu WAR mới thay đổi DTO/session class theo cách không tương thích, session được ghi bởi WAR cũ có thể không nạp lại được.

Ví dụ:

- Bản A lưu `CartSummary` với `serialVersionUID = 1L`.
- Bản B thay đổi class, field hoặc cách xử lý serialization.
- Tomcat khởi động lại với bản B, cố deserialize session cũ.
- Một số session có thể bị từ chối, attribute bị mất hoặc exception xuất hiện trong log tùy cơ chế và lỗi.

Đặt `serialVersionUID` cố định không tự bảo đảm tương thích về semantics. Nếu phiên bản mới diễn giải cùng field theo cách khác, dù deserialization thành công, logic nghiệp vụ vẫn có thể sai.

Khi chuẩn bị release:

1. Kiểm tra mọi class có thể nằm trong session.
2. Giữ dữ liệu session nhỏ và ít phụ thuộc triển khai nội bộ.
3. Xây dựng chiến lược migration nếu session bắt buộc giữ qua nâng cấp lớn.
4. Test stop/start với chính artifact phiên bản cũ và phiên bản mới.
5. Chấp nhận có chính sách fallback khi session không thể phục hồi: yêu cầu đăng nhập lại hoặc tái tạo trạng thái từ database.

Không dùng `ObjectInputStream` tùy ý với dữ liệu từ nguồn không đáng tin cậy. File session được deserialize trong JVM là một tài sản nhạy cảm; phải bảo vệ quyền ghi, nguồn gốc và chuỗi cung ứng của nó.

## 11. Listener cho passivation và activation

Servlet API có `HttpSessionActivationListener` để object trong session được thông báo khi container chuẩn bị passivate hoặc activate session. Điều này có ích khi object cần giải phóng hoặc thiết lập lại một số tài nguyên có thể tạo lại.

Ví dụ:

~~~java
package com.example.session;

import jakarta.servlet.http.HttpSessionActivationListener;
import jakarta.servlet.http.HttpSessionEvent;
import java.io.Serializable;

public class SessionPreferences
        implements Serializable, HttpSessionActivationListener {

    private static final long serialVersionUID = 1L;

    private String locale = "vi";
    private transient Object derivedCache;

    @Override
    public void sessionWillPassivate(HttpSessionEvent event) {
        derivedCache = null;
    }

    @Override
    public void sessionDidActivate(HttpSessionEvent event) {
        // Có thể tạo lại dữ liệu cache nếu thực sự cần.
        derivedCache = null;
    }
}
~~~

Với Tomcat dùng Servlet API `javax` cũ, import phải chuyển sang `javax.servlet.http.*`. Cấu trúc listener và callback cần khớp phiên bản API của container.

Listener không biến object không serializable thành serializable và không cung cấp transaction durable. Không đặt công việc nặng, remote call hoặc logic phụ thuộc mạng vào callback này; quá trình dừng/khởi động có thể bị kéo dài hoặc lỗi.

Phân biệt với `HttpSessionBindingListener` (được thông báo khi attribute bind/unbind) và `HttpSessionListener` (sự kiện tạo/hủy session). Không dùng listener count làm bằng chứng duy nhất rằng một session đã được khôi phục thành công; tùy Manager và lifecycle, luồng sự kiện có thể khác với tạo session mới.

## 12. Timeout và thời gian hệ thống ngừng phục vụ

Một session thường có giới hạn inactivity. Trong `WEB-INF/web.xml` có thể cấu hình:

~~~xml
<session-config>
    <session-timeout>30</session-timeout>
</session-config>
~~~

`session-timeout` ở đây tính bằng phút. Với từng session:

~~~java
HttpSession session = request.getSession();
session.setMaxInactiveInterval(30 * 60);
~~~

`setMaxInactiveInterval` tính bằng giây.

Giả sử người dùng cuối cùng hoạt động lúc 10:00, timeout là 30 phút và server dừng lúc 10:05 rồi chỉ hoạt động lại lúc 10:45. Dù file session đã được ghi lúc dừng, phiên có thể bị coi là hết hạn khi hệ thống khôi phục hoặc lúc được truy cập lại, tùy logic Manager.

Khả năng tồn tại qua restart không đồng nghĩa được “tạm dừng thời gian” khi server ngừng chạy. Cần xét thời điểm truy cập cuối cùng, timeout, policy bảo mật và thời gian downtime.

Không đặt session timeout vô hạn chỉ để bảo đảm phiên sống qua maintenance. Session không hết hạn làm tăng rủi ro nếu cookie bị đánh cắp và làm tăng dữ liệu Manager phải giữ/lưu.

## 13. Session ID, cookie, Path, Domain và Secure

Persistence phía server chỉ có ích nếu client còn gửi đúng session identifier. Cookie có thể bị trình duyệt xóa hoặc không được gửi vì:

- Cookie là session cookie theo chính sách browser và bị xóa khi kết thúc phiên browser.
- `Path` hoặc `Domain` thay đổi sau deploy.
- Ứng dụng chuyển từ HTTP sang HTTPS hoặc cấu hình proxy làm sai nhận biết `Secure`.
- Reverse proxy đổi Host, context path hoặc session cookie path.
- Browser áp dụng chính sách SameSite, private mode hoặc chặn cookie.
- Session ID được ứng dụng đổi sau login/logout hoặc do cơ chế chống session fixation.

Ví dụ cookie nên được bảo vệ:

~~~http
Set-Cookie: JSESSIONID=opaque-id; Path=/shop; Secure; HttpOnly; SameSite=Lax
~~~

`HttpOnly` giảm khả năng JavaScript đọc session ID; `Secure` yêu cầu gửi qua kết nối bảo mật; `SameSite` giúp giảm một số request cross-site. Các thuộc tính không thay thế bảo vệ CSRF, XSS hay kiểm tra server-side.

Nếu sau restart người dùng bị logout, hãy kiểm tra **cả cookie client và session Manager**. Không suy ngay rằng file session bị mất. Một session có thể được phục hồi thành công nhưng browser gửi cookie cho Path khác nên Tomcat không khớp được ID.

## 14. PersistentManager và Store: cách tiếp cận khác

Bên cạnh StandardManager, Tomcat còn có `PersistentManager`, có thể kết hợp với một `Store` để lưu session bên ngoài bộ nhớ. Các backend tích hợp quen thuộc gồm `FileStore` và `JDBCStore`, với thuộc tính và hành vi cụ thể tùy nhánh Tomcat.

Ví dụ **minh họa để thử trên staging**, không phải cấu hình mặc định cho mọi production:

~~~xml
<Context>
    <Manager
        className="org.apache.catalina.session.PersistentManager"
        saveOnRestart="true"
        maxIdleSwap="600"
        minIdleSwap="300"
        maxIdleBackup="300">
        <Store
            className="org.apache.catalina.session.FileStore"
            directory="/srv/secure/tomcat-session-store" />
    </Manager>
</Context>
~~~

Ý nghĩa khái quát:

- `saveOnRestart`: yêu cầu Manager lưu session theo chính sách trong quá trình restart bình thường.
- `maxIdleSwap` và `minIdleSwap`: liên quan điều kiện session nhàn rỗi có thể được chuyển từ memory sang Store.
- `maxIdleBackup`: có thể hỗ trợ sao lưu session đang trong memory vào Store sau khoảng nhàn rỗi phù hợp.
- `FileStore`: lưu session ra file dưới thư mục được chỉ định.

Không được mặc định rằng mọi thao tác `setAttribute` lập tức được flush xuống disk. Store có chu kỳ/điều kiện hoạt động riêng, nên có thể mất cập nhật gần nhất khi crash. Thư mục FileStore phải có permission chặt, dung lượng đủ, cơ chế dọn dẹp và chính sách backup phù hợp.

Kiểm tra lại tên/giá trị thuộc tính theo **đúng phiên bản Tomcat**. Một số thiết lập có quy tắc đặc biệt với giá trị âm, session idle hoặc tác động tới swap; không đổi hàng loạt mà không test.

## 15. FileStore và JDBCStore: giới hạn vận hành

| Chủ đề | FileStore | JDBCStore |
|---|---|---|
| Nơi lưu | Filesystem | Database được cấu hình |
| Phụ thuộc ngoài | Disk/volume và quyền truy cập | Database, driver, pool/connection |
| Rủi ro | Mất volume, full disk, quyền lỗi, file bị xóa | Database down, schema lỗi, timeout, transaction |
| Phục hồi | Cần file tồn tại và class tương thích | Cần data record và class tương thích |
| Cách quản lý | Quy hoạch directory và storage lifecycle | Quy hoạch DB schema, quyền, connection, backup |
| HA đa node | Không tự có khi đặt trên local disk | Không tự có chỉ nhờ dùng chung DB; cần thiết kế concurrency/ownership |

Không tự ý trỏ nhiều Tomcat node vào cùng một thư mục FileStore qua shared filesystem và cho rằng đó là một distributed session store an toàn. Đồng thời cũng không giả định hai PersistentManager dùng chung JDBCStore sẽ tự bảo đảm isolation, lock, transaction và session affinity như một sản phẩm session store được thiết kế cho cluster.

Nếu mục tiêu là high availability, hãy đánh giá cơ chế Tomcat clustering/replication phù hợp hoặc giải pháp session store bên ngoài có thiết kế concurrency rõ ràng. `PersistentManager` là cơ chế persistence/swap, không tự động biến cả ứng dụng thành distributed stateless service.

## 16. Sticky session, replication và khôi phục sau node failure

Trong hệ thống nhiều Tomcat node sau load balancer:

~~~text
Browser JSESSIONID
       |
       v
Load balancer
   |       |
   v       v
Node A   Node B
Session  Session
Manager  Manager
~~~

Có ba chiến lược khác nhau:

1. **Sticky session (session affinity):** client được gửi về cùng node. Giảm nhu cầu chia sẻ session liên tục, nhưng nếu node A chết và session chỉ ở memory A thì node B không thể tự khôi phục.
2. **Session replication/cluster:** trạng thái được truyền tới node khác theo cơ chế cluster. Cần xét serialization, latency, bandwidth, consistency và session manager tương thích.
3. **External session store hoặc thiết kế ít state:** node có thể lấy dữ liệu chung từ hệ thống riêng; cần timeout, security, transactions và chiến lược giải quyết xung đột.

Persistence của StandardManager khi shutdown sạch giải quyết một bài toán **khác** với node failover không gián đoạn. Trong thực tế, SLO về availability cao thường đòi hỏi nhiều node, traffic draining, cơ chế lưu trạng thái phù hợp và thiết kế ứng dụng chịu được việc session mất.

Khi dùng nhiều node, không chỉ đo tỷ lệ HTTP 200. Hãy kiểm tra khả năng người dùng tiếp tục thao tác khi node đang giữ session bất ngờ bị loại khỏi pool, và kiểm tra session cũ có bị phân kỳ hoặc bị đổi định danh không.

## 17. Rủi ro từ session lớn và serialization

Lưu hàng nghìn session với object lớn có thể gây:

- **Stop chậm:** Manager phải duyệt và serialize nhiều session khi service đang dừng.
- **Start chậm:** nạp dữ liệu session, deserialize object, khởi tạo class và đưa session vào bộ nhớ.
- **Heap tăng:** các object được nạp lại cùng lúc, dễ tạo GC pressure.
- **Disk/DB đầy:** file hoặc Store lớn, ghi/đọc tốn I/O.
- **Độ trễ hoặc lỗi lẻ tẻ:** một số attribute không tương thích hoặc session expire.
- **Rủi ro bảo mật:** bản ghi session chứa trạng thái xác thực hoặc thông tin nhạy cảm.

Ví dụ với 20.000 session, chỉ cần mỗi session giữ một graph dữ liệu nhiều chục KiB là tổng dữ liệu serialized đã đáng kể; còn overhead và số bản sao trong bộ nhớ có thể tăng thêm. Các con số này thay đổi theo class, dữ liệu và kiểu serialization; cần đo bằng artifact và workload thực tế.

Giảm session size bằng cách chỉ giữ các định danh nhỏ, DTO bất biến và giá trị có vòng đời rõ ràng. Không lưu toàn bộ danh sách sản phẩm, lịch sử giao dịch hay entity object graph nếu có thể truy vấn lại.

Nên xác lập một **ngân sách session**: số session đồng thời, kích thước serialized trung bình/p95, thời gian lưu, thời gian khôi phục và dung lượng lưu trữ. Nếu không đo, một tính năng mới thêm attribute lớn có thể khiến restart đột ngột kéo dài nhiều lần.

## 18. Session không phải nơi lưu trạng thái nghiệp vụ quan trọng

Các trường hợp không nên chỉ dựa vào HttpSession:

- Đơn hàng và kết quả thanh toán.
- Giữ chỗ/tồn kho cần nhất quán giữa các phiên hoặc người dùng.
- Tác vụ nền dài hạn, workflow có nhiều bước không thể làm lại.
- Token hoặc secret nhạy cảm không có chiến lược bảo vệ/revocation.
- Log kiểm toán và trạng thái phục hồi disaster recovery.

Thay vào đó:

1. Ghi dữ liệu nghiệp vụ vào database trong transaction phù hợp.
2. Dùng session lưu `orderId`, `cartId` hoặc bước UI hiện tại nếu cần.
3. Khi session mất, ứng dụng dựa vào danh tính đã xác thực và dữ liệu bền vững để tái tạo giao diện.
4. Với thao tác có thể retry, dùng idempotency key hoặc versioning để tránh tạo giao dịch trùng.

Thiết kế này giúp việc Tomcat restart, redeploy hoặc scale out ít tác động đến dữ liệu cốt lõi. Persistence session khi đó là một cơ chế cải thiện trải nghiệm, không phải yếu tố duy nhất quyết định tính đúng đắn của ứng dụng.

## 19. Bảo mật file session và dữ liệu deserialize

File session chứa trạng thái xuất phát từ môi trường chạy ứng dụng. Nếu người không có quyền chỉnh sửa được file, họ có thể gây lỗi deserialization, làm hỏng state hoặc tạo rủi ro nghiêm trọng cho JVM.

Những yêu cầu cần có:

- Chỉ user/service account chạy Tomcat và quy trình backup được ủy quyền có thể đọc/ghi Store.
- Không để thư mục session nằm trong web root hoặc thư mục static có thể tải qua HTTP.
- Không cấp quyền ghi chung cho nhiều tài khoản không liên quan.
- Dùng encryption-at-rest, volume permission và chính sách backup tương ứng nếu session có dữ liệu nhạy cảm.
- Không ghi session ID, cookie hoặc attribute bí mật vào log.
- Xóa dữ liệu persistence cũ theo quy trình retention; tránh các bản sao file nằm ngoài vùng quản lý.
- Không chấp nhận file session lấy từ nguồn không tin cậy để deserialize trong production.

Tomcat và Java có các cơ chế hạn chế hoặc lọc quá trình deserialize tùy version và cấu hình. Nếu có chính sách lọc class/attribute, phải đảm bảo nó không cản những DTO hợp lệ và không bị vô hiệu hóa tùy tiện chỉ để “cho session load được”.

Các quy định về backup, quyền truy cập và kiểm soát dữ liệu cá nhân vẫn áp dụng cho file Store, dù đó chỉ là state “tạm thời”.

## 20. Bài thực hành: kiểm chứng StandardManager sau graceful restart

**Mục tiêu:** trong một môi trường staging đơn node, xác minh session có thể được lưu và nạp lại khi Tomcat dừng/start đúng cách.

### Chuẩn bị

1. Chạy đúng Tomcat instance đã biết CATALINA_BASE.
2. Dùng một WAR thử nghiệm với Servlet có thể tạo session, lưu `CartSummary` Serializable và hiển thị session ID, cart ID, thời điểm truy cập.
3. Cấu hình StandardManager có `pathname` rõ ràng và timeout đủ dài cho lần thử.
4. Đảm bảo volume chứa file session được giữ lại qua restart.
5. Xác định URL/context path và cookie `JSESSIONID`.

Ví dụ Servlet kiểm tra:

~~~java
package com.example.web;

import com.example.session.CartSummary;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import jakarta.servlet.http.HttpSession;
import java.io.IOException;

@WebServlet("/session-check")
public class SessionCheckServlet extends HttpServlet {
    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response) throws IOException {
        HttpSession session = request.getSession();
        CartSummary cart = (CartSummary) session.getAttribute("cart");

        if (cart == null) {
            cart = new CartSummary("cart-42", 3);
            session.setAttribute("cart", cart);
        }

        response.setContentType("text/plain; charset=UTF-8");
        response.getWriter().println("sessionId=" + session.getId());
        response.getWriter().println("isNew=" + session.isNew());
        response.getWriter().println("cartId=" + cart.getCartId());
        response.getWriter().println("itemCount=" + cart.getItemCount());
    }
}
~~~

Ví dụ dùng namespace `jakarta.servlet` phù hợp với các nhánh Tomcat Jakarta. Với Tomcat 9, thay bằng `javax.servlet` và biên dịch API tương ứng.

### Chạy kiểm thử

Trên staging HTTP loopback, có thể giữ cookie jar bằng curl:

~~~bash
curl -i -c cookies.txt -b cookies.txt \
  http://127.0.0.1:8080/shop/session-check

curl -i -c cookies.txt -b cookies.txt \
  http://127.0.0.1:8080/shop/session-check
~~~

Kiểm tra request thứ hai dùng lại cùng ID, `isNew=false` và cartId như cũ. Sau đó dừng Tomcat **bình thường**, chờ JVM thoát, xem log save session và kiểm tra file persistence theo đúng đường dẫn được cấu hình. Khởi động lại **cùng instance và cùng WAR**, rồi lặp lại request với cookie jar đó.

Nếu khôi phục thành công, session ID và cartId phải được giữ theo quy tắc Manager và chưa hết hạn. Không kiểm tra bằng cách gọi URL trong browser ẩn danh mới vì browser đó không có cookie cũ.

**Lưu ý bảo mật:** file cookies.txt chứa session ID nhạy cảm; chỉ dùng trên staging, không commit và xóa sau khi thử nghiệm. Không dùng HTTP không mã hóa trên mạng công cộng.

### Các kịch bản bắt buộc thử thêm

- Session chứa object không Serializable.
- Thay class phiên bản mới có `serialVersionUID` hoặc cấu trúc không tương thích.
- Session timeout trong lúc Tomcat dừng.
- File session không có quyền ghi/đọc hoặc bị mất.
- Container/Pod được thay thế thay vì restart tại cùng volume.
- Ứng dụng redeploy mà không restart toàn bộ Tomcat.
- Force kill JVM sau khi session thay đổi.
- Nhiều request đồng thời ghi cùng một session.

Với mỗi kịch bản, ghi nhận **session tồn tại hay không**, các attribute có còn không, log lỗi nào xuất hiện và hành vi ứng dụng khi phải tạo session mới.

## 21. Quan sát qua JMX, log và metric

Tomcat cung cấp các thông tin session manager qua JMX tùy triển khai/phiên bản. Những metric thường hữu ích gồm:

| Nhóm | Nên quan sát | Câu hỏi |
|---|---|---|
| Active sessions | Số session hiện hành | Session count có tăng vô hạn không? |
| Created/expired | Tốc độ tạo và hết hạn | Sau restart có burst tạo session mới? |
| Persistence | Số session được save/load, lỗi serialize/deserialize | Manager đã thực sự ghi và nạp được không? |
| Startup/stop duration | Thời gian dừng và khởi động Context | Session lớn có làm startup chậm? |
| Heap/GC | Memory, GC pause | Session khôi phục có làm heap tăng đột ngột? |
| Disk/Store | Dung lượng, I/O, quyền, độ trễ | Lưu file/DB có nghẽn hoặc hết chỗ? |
| Authentication | Login success/failure và số lần re-auth | Người dùng có bị logout sau restart? |

Không phải mọi Manager cung cấp cùng một metric hoặc MBean attribute. Hãy kiểm tra tên MBean, JMX exporter và phiên bản Tomcat thực tế; đừng giả định một dashboard chung đã đo đủ thông tin.

Log thường có thông điệp liên quan đến load/save session, exceptions serialize hoặc classloader. Cần tìm nguyên nhân gốc, không chỉ lỗi HTTP 500 ở lần request đầu tiên.

## 22. Bảng chẩn đoán sự cố khôi phục session

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Restart xong tất cả user bị logout | Không có persistence, file bị xóa, session hết hạn hoặc cookie không được gửi | Kiểm tra Manager, pathname, volume, cookie và timeout |
| File SESSIONS.ser không xuất hiện | Chức năng lưu tắt, chưa shutdown sạch, Manager khác hoặc save lỗi | Kiểm tra Context Manager, log dừng và đường dẫn chính xác |
| Tomcat báo NotSerializableException | Attribute chứa object không serializable | Giảm attribute thành DTO Serializable hoặc ID |
| InvalidClassException/không nạp class | WAR mới không tương thích object cũ | Kiểm tra class name, serialVersionUID, phiên bản artifact |
| Session file tồn tại nhưng không nạp | Sai vị trí/permission, classloader lỗi hoặc file hỏng | Đọc log Manager, work dir, quyền filesystem |
| Cookie còn nhưng request tạo session mới | Session không được nạp, expired hoặc Path/Domain/Host khác | So sánh ID, cookie và Context đang xử lý |
| Stop hoặc start rất chậm | Quá nhiều session hoặc graph attribute lớn | Đo session size, I/O, heap và thời gian serialization |
| Node B không có session của Node A | Sticky-only, không replication/shared store | Thiết kế HA đúng, không dựa riêng StandardManager |
| Mất state sau crash dù dùng PersistentManager | Thay đổi chưa được flush vào Store hoặc Store lỗi | Kiểm tra backup/swap policy và yêu cầu mất dữ liệu |
| Ứng dụng cũ và mới hiển thị state khác nhau | Class/schema không tương thích, parallel deployment | Kiểm tra chiến lược versioning và migration |
| Session được restore nhưng login không còn hợp lệ | Cơ chế auth token, account hoặc SSO hết hạn/revoked | Xác thực lại, không ép session cũ vượt chính sách bảo mật |
| Container restart nhưng dữ liệu không còn | Ephemeral filesystem hoặc volume không được gắn lại | Sử dụng storage/persistence phù hợp hoặc thiết kế stateless |

Nếu một hệ thống cần đảm bảo không mất phiên khi process bị kill, câu trả lời không phải chỉ tăng timeout hoặc đổi tên `SESSIONS.ser`. Cần điều chỉnh kiến trúc session và cách lưu trạng thái.

## 23. Chiến lược vận hành khi restart production

Một quy trình có kiểm soát:

1. Xác định yêu cầu kinh doanh: có chấp nhận người dùng đăng nhập lại hoặc mất trạng thái UI không?
2. Kiểm kê Session Manager, session timeout, loại cookie và chiến lược load balancer.
3. Đo số session và kích thước trước maintenance.
4. Nếu chạy cluster, drain một node ra khỏi traffic, đợi request đang chạy hoàn tất.
5. Dừng Tomcat bình thường; không force kill ngay nếu còn thời gian shutdown cần thiết.
6. Kiểm tra log shutdown và lỗi persistence; không mặc định save thành công.
7. Khởi động Tomcat với artifact và cấu hình tương thích, đảm bảo Store còn truy cập được.
8. Kiểm tra readiness, log load session, một phiên thử có cookie cũ và các chức năng chính.
9. Đưa node trở lại pool; tiếp tục rolling restart theo quy trình.
10. Theo dõi lượng login lại, lỗi session, latency và khả năng rollback.

Nếu ứng dụng có schema migration hoặc thay đổi code session class, cần thử khả năng tương thích trước maintenance. Khi không thể bảo toàn session, nên thiết kế hành vi rõ ràng: thông báo session hết hạn, tạo phiên mới an toàn, giữ dữ liệu nghiệp vụ trong kho bền vững.

Không giữ session cũ bằng mọi giá nếu nó xung đột với yêu cầu đăng xuất, thay đổi quyền, revocation hoặc timeout bảo mật. Duy trì tính đúng đắn và an toàn quan trọng hơn tránh một lần đăng nhập lại.

## 24. Checklist triển khai và kiểm thử

**Cấu hình**

- Xác định Manager thực tế của đúng web application Context.
- Kiểm tra StandardManager pathname hoặc PersistentManager/Store theo version Tomcat.
- Xác định đường dẫn persistence, quyền đọc/ghi và vòng đời filesystem/volume.
- Kiểm tra session timeout, cookie Path/Domain/Secure/HttpOnly/SameSite.
- Không đánh đồng session persistence với cluster replication hay database backup.

**Ứng dụng**

- Lưu session attribute nhỏ, Serializable và ít phụ thuộc vào class nội bộ.
- Không lưu JDBC connection, request/response, thread pool hoặc secret không cần thiết.
- Định nghĩa chiến lược tương thích serialization khi nâng cấp WAR.
- Đảm bảo trạng thái nghiệp vụ quan trọng nằm trong database, không chỉ HttpSession.
- Thiết kế hành vi fallback nếu session restore thất bại.

**Vận hành**

- Test graceful restart, crash, expired session, incompatible class và volume mất.
- Xác minh cookie jar cũ và các thuộc tính sau khôi phục.
- Theo dõi lỗi serialization/deserialization, session count, thời gian stop/start và Store I/O.
- Bảo vệ file session như dữ liệu nhạy cảm, kiểm soát retention và backup.
- Với multi-node, xác định rõ sticky, replication hoặc shared session store.

## 25. Kết luận

Tomcat có thể giúp session sống qua một lần **dừng và khởi động lại bình thường** khi Session Manager được cấu hình để lưu rồi nạp trạng thái, các attribute có thể serialize, file/Store còn nguyên và session chưa hết hạn. Nhưng cơ chế đó không đồng nghĩa chịu được crash, mất node, mất volume, redeploy bất tương thích hoặc thay đổi bảo mật.

Giới hạn thực tế nằm ở chất lượng dữ liệu session, tương thích class, tốc độ I/O, timeout, quyền truy cập Store và kiến trúc nhiều node. Vì vậy, hãy sử dụng session persistence như một công cụ cải thiện trải nghiệm vận hành, đồng thời giữ dữ liệu nghiệp vụ quan trọng ở hệ thống bền vững và thiết kế ứng dụng xử lý an toàn khi session không thể khôi phục.
