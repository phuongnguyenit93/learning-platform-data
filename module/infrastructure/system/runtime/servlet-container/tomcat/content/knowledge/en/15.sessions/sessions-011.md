# Serialization của thuộc tính session

Ứng dụng Java web thường lưu trạng thái ngắn hạn của người dùng bằng `HttpSession`: mã người dùng, tùy chọn giao diện, giỏ hàng hoặc bước hiện tại của một quy trình. Apache Tomcat quản lý những session này thông qua thành phần `Manager` của từng web application. Trong một lần xử lý thông thường, thuộc tính session có thể chỉ là các object đang nằm trong bộ nhớ JVM. Nhưng khi cần **lưu để khôi phục**, **đưa session ra storage** hoặc **chuyển trạng thái sang node khác**, Manager phải xử lý việc chuyển object thành dạng có thể lưu hoặc truyền.

Đó là **serialization của thuộc tính session**. Khả năng này phụ thuộc vào class của object, toàn bộ dữ liệu mà object tham chiếu, cấu hình Manager, phiên bản ứng dụng và chính sách an toàn. Một object `implements Serializable` chưa chắc khôi phục được sau nâng cấp WAR; ngược lại, một ứng dụng lưu toàn bộ session trong RAM có thể chạy bình thường dù không thể serialize.

Bài này giải thích bản chất serialization, cách Tomcat 11 sử dụng `StandardManager` và `PersistentManager`, cơ chế `HttpSessionActivationListener`, rủi ro khi replicate session trong cluster, ví dụ Java, kiểm thử khôi phục và checklist vận hành production.

## 1. HttpSession, session ID và attribute

### 1.1. JSESSIONID không chứa toàn bộ session

Trong mô hình session thông thường, browser gửi:

~~~http
GET /shop/cart HTTP/1.1
Host: example.com
Cookie: JSESSIONID=A13F...C902
~~~

Cookie `JSESSIONID` là **định danh** để Tomcat tìm session tương ứng. Dữ liệu Java object nằm ở phía server hoặc ở storage được Manager sử dụng, **không mặc định được nhét vào cookie**.

~~~text
Browser
  Cookie JSESSIONID=abc123
           |
           v
Tomcat /shop Context
  Session Manager
     |
     +-- Session abc123
           +-- userView: UserView
           +-- cart: CartSnapshot
           +-- locale: "vi-VN"
           +-- creationTime
           +-- lastAccessedTime
           +-- maxInactiveInterval
~~~

Giữ được cookie sau restart không có nghĩa server vẫn còn session cũ. Ngược lại, một session đang còn trong RAM có thể không được tìm thấy nếu browser đã mất cookie.

### 1.2. Mỗi Context có phạm vi session riêng

Trong Tomcat, session do Manager của một web application (Context) quản lý. Hai WAR trên cùng Host không tự chia sẻ cùng `HttpSession` chỉ vì browser gửi cookie trùng tên.

Lập trình viên có thể truy cập thuộc tính:

~~~java
HttpSession session = request.getSession(true);
session.setAttribute("locale", "vi-VN");
session.setAttribute("userView", userView);
~~~

`setAttribute` lưu reference tới object theo tên. Nó **không tự tạo một bản byte serialized** trong mọi lần gọi. Với `StandardManager` chưa bật persistence, phần lớn thao tác session chỉ làm thay đổi object trong bộ nhớ.

### 1.3. Những thứ nên giữ trong session

Phù hợp: mã người dùng, mã giỏ hàng, mã quy trình, tùy chọn ngôn ngữ, snapshot nhỏ và có khả năng khôi phục. Không phù hợp: password, private key, JDBC `Connection`, thread, executor, service, Hibernate persistence context, stream hoặc hàng nghìn entity.

Về mặt kiến trúc, session là dữ liệu **tạm thời**. Những dữ liệu nghiệp vụ quan trọng cần lưu trong database hoặc một cơ chế transaction khác.

## 2. Serialization và deserialization là gì?

**Serialization** biến trạng thái một object graph thành dữ liệu có thể lưu hoặc truyền. **Deserialization** khôi phục object từ dữ liệu đã lưu.

~~~text
Session abc123
  userView -> UserView
  cart     -> CartSnapshot
  locale   -> String
        |
        v
   Serialization
        |
        v
     Byte stream
        |
        +------> File / database Store
        |
        +------> Replication message
        |
        v
   Deserialization
        |
        v
  Object graph được tạo lại
~~~

Tomcat có các implementation Manager thường sử dụng Java object serialization. Nhưng **Jakarta Servlet cho phép container phân tán chọn cách truyền session riêng**, không bắt buộc mọi container gọi Java `writeObject` và `readObject`. Ứng dụng nên dựa vào hợp đồng về dữ liệu session và callback Servlet, không giả định cơ chế byte-stream của mọi runtime.

### 2.1. Các trường hợp phát sinh serialization

| Sự kiện | Có thể liên quan serialization? | Ghi chú |
|---|---|---|
| Request thường đọc `getAttribute` | Không nhất thiết | Object có thể vẫn nằm trong RAM |
| Dừng Tomcat bình thường rồi restart | Có nếu đã bật session persistence | Không tự bật ở StandardManager Tomcat 11.0.29 |
| Reload web application | Có nếu cấu hình Manager hỗ trợ | Phải đọc được class sau redeploy |
| PersistentManager swap session idle | Có | Có thể tải lại từ Store khi truy cập |
| PersistentManager backup session | Có | Thời điểm backup quyết định độ mới của dữ liệu |
| Replicate session qua Tomcat cluster | Có hoặc cơ chế tương đương | Tùy Manager/topology |
| JVM bị kill đột ngột | Không bảo đảm có lần serialize cuối | Cần store/replica đã cập nhật trước sự cố |

Một session đã lưu vẫn có thể hết hạn theo `maxInactiveInterval`. Persist không có nghĩa session sống mãi mãi.

### 2.2. Thuật ngữ cần phân biệt

- **Persistence:** lưu dữ liệu để đọc lại.
- **Passivation:** chuẩn bị đưa session ra nơi lưu/di chuyển.
- **Activation:** đưa session đã lưu/di chuyển trở lại hoạt động.
- **Replication:** truyền bản trạng thái sang node khác.
- **Sticky session:** load balancer hướng request cùng session đến cùng node.
- **Failover:** chuyển xử lý sang node khác khi node hiện tại gặp lỗi.

Sticky session không tự tạo bản sao của session. Replication cũng không thay thế database transaction cho trạng thái nghiệp vụ quan trọng.

## 3. java.io.Serializable và toàn bộ object graph

### 3.1. Serializable là marker interface

Một DTO dùng trong session có thể được khai báo:

~~~java
package com.example.session;

import java.io.Serial;
import java.io.Serializable;

public final class UserView implements Serializable {

    @Serial
    private static final long serialVersionUID = 1L;

    private final String userId;
    private final String displayName;

    public UserView(String userId, String displayName) {
        this.userId = userId;
        this.displayName = displayName;
    }

    public String getUserId() {
        return userId;
    }

    public String getDisplayName() {
        return displayName;
    }
}
~~~

`Serializable` không có phương thức cần triển khai. `serialVersionUID` là định danh phiên bản serialized form để Java kiểm tra tính tương thích. Annotation `@Serial` hỗ trợ kiểm tra các khai báo liên quan serialization trong Java hiện đại.

### 3.2. Không chỉ class gốc

Giả sử DTO khác:

~~~java
public final class CartSnapshot implements Serializable {

    @Serial
    private static final long serialVersionUID = 1L;

    private final String cartId;
    private final ArrayList<String> productIds;

    public CartSnapshot(String cartId, List<String> productIds) {
        this.cartId = cartId;
        this.productIds = new ArrayList<>(productIds);
    }
}
~~~

`String` và `ArrayList` hỗ trợ Serializable, và các phần tử trong list đều là String. Nhưng nếu list chứa object `Product` không Serializable, serialization có thể ném `NotSerializableException`.

Object graph có thể lồng nhiều tầng:

~~~text
CartSnapshot
  -> List<Product>
       -> Product
            -> Price
            -> Category
            -> SomethingNonSerializable  (lỗi)
~~~

Điều kiện phải áp dụng cho toàn bộ state được ghi, không chỉ class đầu tiên. Kể cả collection implements Serializable thì phần tử bên trong vẫn phải phù hợp.

### 3.3. transient, static và constructor

| Field | Hành vi trong Java serialization mặc định |
|---|---|
| `int`, `boolean` hoặc primitive instance | Được lưu |
| `String` hoặc Serializable object | Được lưu nếu object graph hợp lệ |
| Field instance `transient` | Không được lưu |
| Field `static` | Không thuộc trạng thái của object instance |
| Object non-Serializable trong field không transient | Có thể làm serialize thất bại |

Ví dụ:

~~~java
public final class UserPreferences implements Serializable {

    @Serial
    private static final long serialVersionUID = 1L;

    private final String locale;
    private transient Map<String, String> cachedLabels;

    public UserPreferences(String locale) {
        this.locale = locale;
        this.cachedLabels = new HashMap<>();
    }

    public String getLocale() {
        return locale;
    }
}
~~~

Sau deserialize, `cachedLabels` có thể trở lại `null`: constructor không được chạy lại như khi tạo instance thông thường. Nếu ứng dụng cần cache này, hãy tái tạo khi sử dụng hoặc trong một callback phù hợp.

Không biến service thành Serializable chỉ để tắt lỗi. Service thường có connection, thread, pool hoặc resource gắn với vòng đời ứng dụng, không có ý nghĩa khi phục hồi thành object Java.

### 3.4. Những giá trị phổ biến

| Giá trị | Nhận xét |
|---|---|
| `String`, `Integer`, `Long`, `Boolean`, `UUID` | Hỗ trợ Serializable |
| `BigDecimal` | Hỗ trợ Serializable |
| `ArrayList<String>` | Hợp lệ khi mọi phần tử hợp lệ |
| `HashMap<String, String>` | Hợp lệ trong graph thông thường |
| DTO `implements Serializable` | Kiểm tra mọi field và nested object |
| `HttpServletRequest` / `ServletContext` | Không nên lưu trong session |
| JDBC `Connection` / `ResultSet` | Không phù hợp |
| `ExecutorService` / `Thread` | Không phù hợp |
| `InputStream` / `OutputStream` | Không phù hợp |

Đừng suy ra khả năng serialize từ kiểu khai báo `List` hay `Map`: implementation thực tế và các phần tử mới quyết định kết quả.

## 4. Ví dụ lưu và đọc một session attribute

Servlet minh họa dùng `UserView` ở trên:

~~~java
package com.example.web;

import com.example.session.UserView;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import jakarta.servlet.http.HttpSession;
import java.io.IOException;

@WebServlet("/session-demo")
public class SessionDemoServlet extends HttpServlet {

    @Override
    protected void doPost(HttpServletRequest request,
                          HttpServletResponse response)
            throws IOException {

        // Dữ liệu cố định chỉ cho bài thực hành, không phải xác thực.
        UserView value = new UserView("demo-123", "Demo User");
        HttpSession session = request.getSession(true);
        session.setAttribute("userView", value);

        response.setStatus(HttpServletResponse.SC_NO_CONTENT);
    }

    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response)
            throws IOException {

        HttpSession session = request.getSession(false);

        if (session == null) {
            response.sendError(HttpServletResponse.SC_UNAUTHORIZED);
            return;
        }

        UserView value =
                (UserView) session.getAttribute("userView");

        if (value == null) {
            response.sendError(HttpServletResponse.SC_NOT_FOUND);
            return;
        }

        response.setContentType("text/plain;charset=UTF-8");
        response.getWriter().write(value.getUserId());
    }
}
~~~

Các điểm chính:

1. `getSession(true)` tạo session nếu chưa có.
2. `getSession(false)` chỉ tìm session đang tồn tại, không tạo session mới.
3. `setAttribute` lưu object vào session, chưa khẳng định đã persist.
4. `getAttribute` trả lại object hoặc `null` khi không có thuộc tính.
5. ID và tên hiển thị là dữ liệu demo; không dùng attribute này như bằng chứng người dùng đã đăng nhập.

Trong thực tế, chỉ giữ snapshot nhỏ và tải dữ liệu cập nhật từ repository theo quyền của người dùng, không nhét nguyên ORM entity graph vào session.

## 5. Khi attribute không hỗ trợ serialization

### 5.1. Không phải lúc nào lỗi cũng xuất hiện ở setAttribute

Một ứng dụng bình thường **chưa khai báo distributable** có thể thêm một object không Serializable vào session RAM mà không nhận lỗi ngay:

~~~java
session.setAttribute("reportService", reportService);
~~~

Đến khi Tomcat cố serialize để lưu/replicate, đối tượng mới có thể bị bỏ hoặc gây lỗi. Vì thế việc một request trả HTTP 200 sau `setAttribute` không chứng minh trạng thái đó sẽ sống qua restart.

Theo Jakarta Servlet, trong ứng dụng distributable, container phải có khả năng di chuyển các giá trị được hỗ trợ, và có thể ném `IllegalArgumentException` khi một giá trị không thể được di chuyển phù hợp.

### 5.2. NotSerializableException

Ví dụ object graph không phù hợp:

~~~java
public final class BadSessionValue implements Serializable {

    @Serial
    private static final long serialVersionUID = 1L;

    private final String jobId;
    private final Object nonSerializableState = new Object();

    public BadSessionValue(String jobId) {
        this.jobId = jobId;
    }
}
~~~

Khi dùng `ObjectOutputStream`:

~~~text
java.io.NotSerializableException: java.lang.Object
~~~

Giải pháp không phải `implements Serializable` lên tất cả class tùy tiện. Cần xóa hoặc đánh dấu `transient` cho state không cần lưu, tốt hơn là lưu một ID và tái tạo tài nguyên bằng service khi có request mới.

### 5.3. Attribute có thể bị loại khi lưu

API `StandardSession` của Tomcat mô tả rằng attribute không Serializable có thể bị **unbind** trong quá trình viết serialized session, với callback `HttpSessionBindingListener` phù hợp nếu có.

Kết quả có thể là session vẫn còn nhưng thiếu `cart`, `userView` hoặc state tùy chỉnh. Đây là lý do cần kiểm tra chính các attribute sau khôi phục, không chỉ xem cookie `JSESSIONID` còn được browser gửi.

### 5.4. Một lỗi vẫn có thể nằm ở field lồng sâu

Đôi khi stack trace ghi:

~~~text
java.io.NotSerializableException:
    com.example.infrastructure.RepositoryImpl
~~~

nhưng value đặt trong session là `UserProfile`. Cần đi theo reference graph để tìm field hoặc collection đã kéo RepositoryImpl vào.

Không lưu object của framework đang quản lý resource như Hibernate session, Spring bean có repository, JDBC DataSource, HTTP client hoặc service chỉ để tiết kiệm một lần lookup.

## 6. StandardManager và lưu session qua restart

### 6.1. Manager mặc định

Tomcat mặc định dùng `org.apache.catalina.session.StandardManager` khi web application không khai báo Manager khác. Nó giữ session đang hoạt động trong RAM và có thể lưu/khôi phục session khi ứng dụng reload hoặc Tomcat shutdown bình thường, **nếu cấu hình persistence được bật**.

### 6.2. Mặc định của Tomcat 11.0.29

**Theo tài liệu Tomcat 11.0.29, thuộc tính `pathname` của StandardManager mặc định là `null`.** Vì thế persistence của StandardManager qua restart không tự bật nếu chưa chỉ rõ đường dẫn.

Ở các dòng Tomcat cũ, chẳng hạn Tomcat 9, tài liệu mô tả giá trị mặc định `SESSIONS.ser`. Không nên sao chép giả định về mặc định từ bài viết dùng Tomcat 9 sang phiên bản 11.

### 6.3. Bật lưu session có chủ đích

Trong Context descriptor:

~~~xml
<Context>
    <Manager
        className="org.apache.catalina.session.StandardManager"
        pathname="SESSIONS.ser" />
</Context>
~~~

`pathname` có thể là đường dẫn tuyệt đối hoặc đường dẫn tương đối với **work directory của Context**. Tên `SESSIONS.ser` chỉ là ví dụ; không được coi đây là format có khả năng phục hồi xuyên mọi version Java/Tomcat.

Khi không cần persistence, có thể để mặc định `pathname=null` ở Tomcat 11 để tránh ghi dữ liệu phiên lên disk không cần thiết.

### 6.4. Trình tự graceful shutdown

~~~text
Context đang chạy, session trong RAM
               |
               v
Tomcat shutdown hoặc app reload bình thường
               |
               v
StandardManager unload
               |
               v
Serialize những session/attribute đủ điều kiện
               |
               v
Ghi file theo pathname
               |
               v
Tomcat/Context start lại
               |
               v
StandardManager load + deserialize
               |
               v
Khôi phục session còn hạn và class tương thích
~~~

Điều kiện:

- Manager lifecycle phải chạy đúng.
- File storage có quyền đọc/ghi.
- Object graph phù hợp.
- Class sau deploy có thể đọc state cũ.
- Session chưa hết hạn.

**Kill -9, crash JVM hoặc máy mất điện không bảo đảm file session đã được ghi.** Nếu cần phục hồi sau sự cố bất ngờ, phải thiết kế storage/replication cập nhật trong khi chạy, không chỉ rely vào shutdown hook.

### 6.5. persistAuthentication

`persistAuthentication` điều khiển việc lưu thông tin xác thực do container/Realm quản lý. Theo tài liệu Manager của Tomcat 11, mặc định là `false`. Khi bật, Principal và các class lồng trong Principal phải hỗ trợ serialization và có thể phải khớp class filter.

Một attribute do ứng dụng tạo như `userView` không đồng nghĩa container authentication được phục hồi. Sau restart, có thể còn userView nhưng request vẫn cần đăng nhập lại theo chính sách Realm. Cần kiểm thử riêng vòng đời xác thực.

## 7. PersistentManager và Store

### 7.1. Khi nào dùng PersistentManager?

`org.apache.catalina.session.PersistentManager` hỗ trợ quản lý session với `Store`. Các trường hợp:

- Swap session idle ra storage để giảm lượng session ở RAM.
- Ghi backup session idle.
- Khôi phục session sau restart bình thường.
- Tải lại session từ Store khi có request.

Store là thành phần bắt buộc khi dùng PersistentManager; không thể chỉ đổi className rồi bỏ nested Store.

### 7.2. Ví dụ FileStore

~~~xml
<Context>
    <Manager
        className="org.apache.catalina.session.PersistentManager"
        maxIdleSwap="600"
        saveOnRestart="true">

        <Store
            className="org.apache.catalina.session.FileStore"
            directory="sessions" />
    </Manager>
</Context>
~~~

Đây là **cấu hình học tập**, không phải production blueprint. Tomcat 11 lưu ý cần cấu hình activity checking chính xác cho PersistentManager, chẳng hạn đặt system property `org.apache.catalina.session.StandardSession.ACTIVITY_CHECK=true` hoặc `org.apache.catalina.STRICT_SERVLET_COMPLIANCE=true` theo hướng dẫn phiên bản. Khi dùng swap theo idle, Manager còn phải tránh swap session đang có request active.

### 7.3. FileStore và DataSourceStore

| Store | Cách lưu | Đánh đổi |
|---|---|---|
| `org.apache.catalina.session.FileStore` | Một file theo session ID trong thư mục chỉ định | Dễ thử; số file rất lớn có vấn đề mở rộng |
| `org.apache.catalina.session.DataSourceStore` | Một row trong database qua JNDI DataSource | Cần schema, kết nối, credential, monitoring |

Tomcat ghi rõ FileStore có thể gặp giới hạn khi số session lớn và nên được xem chủ yếu như phương tiện thực nghiệm. Với môi trường production, cần chọn cơ chế persistence dựa trên RPO/RTO, kích thước, tần suất cập nhật và khả năng phục hồi.

### 7.4. Các thuộc tính idle

- `maxIdleSwap`: khoảng idle tối đa trước khi session đủ điều kiện swap.
- `minIdleSwap`: ngưỡng idle tối thiểu để swap nhằm giữ số session active trong giới hạn.
- `maxIdleBackup`: khoảng idle trước khi session đủ điều kiện ghi backup mà vẫn giữ ở RAM.
- `saveOnRestart`: có lưu session khi Manager shutdown để khôi phục hay không; PersistentManager mặc định `true`.

Các giá trị idle liên quan thường tính theo **giây**. Phân biệt với `<session-timeout>` trong `web.xml`, được tính theo phút.

Backup có thể cũ hơn phiên bản object mới nhất trong RAM. Nếu node crash sau khi session thay đổi nhưng trước khi backup, bản Store không nhất thiết đã nhận update cuối.

## 8. Distributable session và cluster replication

### 8.1. Khai báo distributable

Trong `WEB-INF/web.xml` của ứng dụng:

~~~xml
<web-app xmlns="https://jakarta.ee/xml/ns/jakartaee"
         version="6.1">
    <distributable/>
</web-app>
~~~

Khai báo này thể hiện ứng dụng sẵn sàng chạy trong môi trường phân tán. Theo Jakarta Servlet, container có nghĩa vụ hỗ trợ di chuyển các object Serializable; với giá trị không được hỗ trợ, container phải từ chối theo quy tắc của đặc tả.

**`<distributable/>` không tự thiết lập cluster**, không mở kết nối giữa các node và không tự sửa class không Serializable.

### 8.2. DeltaManager và BackupManager

| Manager | Cơ chế | Lưu ý |
|---|---|---|
| `DeltaManager` | Replicate thay đổi session tới các node cluster | Phù hợp hơn với cluster nhỏ |
| `BackupManager` | Giữ một bản backup ở node phù hợp | Giảm overhead khi số node tăng |
| PersistentManager + Store | Lưu qua backend persistence | Đánh giá consistency và I/O riêng |

Tomcat cluster cần cấu hình thành phần cluster, membership, transport, Manager và deployment tương ứng. Không tự kết luận rằng đổi `Manager` trong một Context là đã có high availability.

### 8.3. Mutation tại chỗ không chắc replicate

Ví dụ:

~~~java
List<String> cart =
        (List<String>) session.getAttribute("cart");

cart.add("item-42");
~~~

Trên node hiện tại, list đã thay đổi. Nhưng một cơ chế delta replication có thể dựa vào sự kiện `setAttribute` và không quan sát được mọi thay đổi bên trong mutable object.

An toàn hơn là tạo snapshot mới rồi gán lại:

~~~java
List<String> current =
        (List<String>) session.getAttribute("cart");

List<String> updated = new ArrayList<>(current);
updated.add("item-42");

session.setAttribute("cart", updated);
~~~

Cần bảo đảm object graph được serialize. Hai request đồng thời vẫn có thể cùng đọc và ghi session; container chỉ bảo vệ cấu trúc thuộc tính, **không tự bảo vệ tính nhất quán của mutable object** bên trong.

### 8.4. Rolling deployment và schema session

Nếu node A dùng WAR version 1 và node B dùng version 2, object session được serialize bởi A có thể không đọc được bởi B. Việc giữ session theo sticky routing giảm một số chuyển node nhưng không loại bỏ rủi ro khi failover.

Thiết kế session DTO tương thích giữa phiên bản và có kế hoạch migration/invalidation khi thay đổi lớn. Thông tin giao dịch quan trọng phải nằm trong storage nghiệp vụ thay vì phụ thuộc object trong session.

## 9. HttpSessionActivationListener

### 9.1. Passivation và activation callback

Một object được bind làm session attribute có thể triển khai `HttpSessionActivationListener`:

- `sessionWillPassivate(HttpSessionEvent)`: session chuẩn bị passivate.
- `sessionDidActivate(HttpSessionEvent)`: session vừa được activate.

Servlet specification yêu cầu container chuyển session giữa VM hoặc persist session phát những thông báo này tới attribute hỗ trợ listener. Đây không phải callback chạy sau mỗi request.

### 9.2. Ví dụ cache tạm

~~~java
package com.example.session;

import jakarta.servlet.http.HttpSessionActivationListener;
import jakarta.servlet.http.HttpSessionEvent;
import java.io.Serial;
import java.io.Serializable;
import java.util.Map;

public final class PreferenceSnapshot
        implements Serializable, HttpSessionActivationListener {

    @Serial
    private static final long serialVersionUID = 1L;

    private final String locale;
    private transient Map<String, String> cachedLabels;

    public PreferenceSnapshot(String locale) {
        this.locale = locale;
    }

    public String getLocale() {
        return locale;
    }

    @Override
    public void sessionWillPassivate(HttpSessionEvent event) {
        cachedLabels = null;
    }

    @Override
    public void sessionDidActivate(HttpSessionEvent event) {
        cachedLabels = null; // tái tạo khi được dùng
    }
}
~~~

Callback làm sạch state dẫn xuất, không phải nơi mở một database connection rồi giữ trong session. Nếu cần một service, hãy lấy từ dependency injection/context theo vòng đời ứng dụng tại thời điểm sử dụng.

### 9.3. Phân biệt listener

| Interface | Công việc |
|---|---|
| `HttpSessionListener` | Session created/destroyed |
| `HttpSessionAttributeListener` | Attribute added/replaced/removed |
| `HttpSessionBindingListener` | Chính value nhận sự kiện bind/unbind |
| `HttpSessionActivationListener` | Chính value nhận passivate/activate |

Đừng tự ghi serialized session bằng `HttpSessionListener.sessionDestroyed()`. Session có thể bị destroy vì timeout/logout; hoạt động persist/replicate thuộc Manager.

### 9.4. Không dựa hoàn toàn vào writeObject/readObject

Tomcat thường dùng Java serialization cho các Manager nêu trên, nhưng Jakarta Servlet không yêu cầu mọi distributed container phải gọi Java `writeObject` và `readObject`. Đối với sự kiện passivate/activate, dùng hợp đồng `HttpSessionActivationListener`, và kiểm tra hành vi trên Manager thực tế.

## 10. serialVersionUID và tương thích dữ liệu sau release

### 10.1. InvalidClassException

Ví dụ khi dữ liệu cũ và class mới không tương thích:

~~~text
java.io.InvalidClassException:
  com.example.session.UserView;
  local class incompatible:
  stream classdesc serialVersionUID = 1,
  local class serialVersionUID = 2
~~~

Giữ `serialVersionUID` ổn định giúp tránh lỗi do UID tự sinh đổi khi có thay đổi tương thích. Nó **không** bảo đảm mọi thay đổi binary/schema đều tương thích.

### 10.2. Các thay đổi cần đánh giá

| Thay đổi | Rủi ro |
|---|---|
| Thêm field mới có thể null | Cần xử lý giá trị mặc định sau deserialize |
| Bỏ field cũ | Dữ liệu cũ bị bỏ qua nếu còn tương thích |
| Đổi kiểu field | Có thể làm deserialize thất bại |
| Đổi package/tên class | ClassNotFoundException ở phiên bản mới |
| Đổi serialVersionUID | InvalidClassException |
| Đổi hierarchy/interface | Có thể phá serialized form |
| Thêm custom readObject/writeObject | Cần test tương thích và bảo mật |
| Đổi class lồng trong collection | Có thể làm cả graph không đọc được |

Constructor của Serializable object không nhất thiết chạy như khi tạo mới, nên những invariant được constructor đảm bảo có thể không còn đúng với dữ liệu cũ.

### 10.3. Nên lưu DTO nhỏ thay vì domain graph lớn

Giữ vài field như:

~~~text
userId: String
locale: String
cartId: String
~~~

dễ nâng cấp hơn giữ nguyên Hibernate entity, lazy proxy và service dependencies. Những dữ liệu cần tồn tại lâu dài nên đưa vào database; session chỉ lưu ID để tải lại.

### 10.4. Nâng Tomcat hoặc rolling update

Trước khi nâng phiên bản:

1. Xác định Manager có persistence/replication hay không.
2. Liệt kê class và field của session attributes.
3. Test serialize bằng build cũ và deserialize bằng build mới.
4. Test session timeout và version classloader.
5. Có kế hoạch invalidate/cho đăng nhập lại nếu serialized data không tương thích.
6. Không khôi phục session từ file không đáng tin cậy bằng công cụ tự viết.

Đặc biệt cần thận trọng khi chuyển nền tảng từ `javax.servlet` sang `jakarta.servlet` hoặc thay đổi nhiều dependency.

## 11. Bảo mật serialized session

### 11.1. Serialization không phải mã hóa

File `SESSIONS.ser` hoặc BLOB session có thể chứa user ID, preferences và các dữ liệu riêng tư. Đây là **dữ liệu nhị phân**, không có nghĩa đã được mã hóa.

Hạn chế giữ password, access token lâu dài, private key và dữ liệu thanh toán nhạy cảm trong session. Chỉ lưu thông tin thực sự cần; bảo vệ filesystem, database, backup và snapshot.

### 11.2. Rủi ro Java deserialization

Java `ObjectInputStream.readObject()` có thể nguy hiểm khi xử lý byte từ nguồn không tin cậy. Không bao giờ deserialize trực tiếp request body, upload hoặc file do attacker kiểm soát thành Java object.

Với Tomcat session persistence, cần bảo vệ Store khỏi ghi trái phép; cập nhật Tomcat/JDK, giới hạn lớp được phép khôi phục và cân nhắc các filter của Java serialization khi thích hợp.

### 11.3. Lọc attribute ở Manager

Tomcat cung cấp:

- `sessionAttributeNameFilter`: regex match tên attribute.
- `sessionAttributeValueClassNameFilter`: regex match class implementation của value.
- `warnOnSessionAttributeFilterFailure`: ghi warning khi attribute bị loại.

Ví dụ:

~~~xml
<Context>
    <Manager
        className="org.apache.catalina.session.StandardManager"
        pathname="SESSIONS.ser"
        sessionAttributeNameFilter="(userView|locale)"
        sessionAttributeValueClassNameFilter="(com[.]example[.]session[.]UserView|java[.]lang[.]String)"
        warnOnSessionAttributeFilterFailure="true" />
</Context>
~~~

Các regex này **khớp toàn bộ tên hoặc class name** tương ứng. Nếu bạn đổi package class nhưng không sửa regex, attribute có thể không được lưu/replicate.

Bộ lọc class của attribute không phải giải pháp thay thế cho kiểm soát toàn bộ object graph và bảo vệ dữ liệu serialized; không khai báo pattern `.*` chỉ để dập lỗi.

### 11.4. Quyền truy cập và retention

Áp dụng quyền tối thiểu cho tài khoản chạy Tomcat và credential Store. Không đặt file session dưới web root. Bảo vệ truyền dữ liệu nếu dùng backend ngoài, dọn file hết hạn, kiểm soát backup và cân nhắc encryption at rest theo mức nhạy cảm.

## 12. Hiệu năng, dung lượng và concurrency

### 12.1. Session lớn có chi phí lớn

Nếu một session cần 20 KiB serialized data, 10.000 session đã tương đương khoảng 200 MiB payload chưa tính overhead. Với replication nhiều node, network/memory cost có thể tăng theo topology.

Session quá lớn gây:

- Tăng heap và GC.
- Tăng serialization/deserialization CPU.
- Tăng Store I/O.
- Tăng thời gian restart.
- Tăng độ phức tạp khi version class.
- Tăng rủi ro mất trạng thái khi serialize lỗi.

Hãy đo kích thước và thời gian thực tế thay vì mặc định các con số minh họa là chuẩn production.

### 12.2. Giữ session gọn

Nên: lưu ID, snapshot nhỏ, xóa attribute khi workflow kết thúc, timeout phù hợp, invalidate sau logout.

Tránh: file upload trong `byte[]`, danh sách hàng nghìn entity, kết quả SQL lớn, object graph của framework, dữ liệu bí mật hoặc cache không giới hạn.

### 12.3. Session attributes không tự thread-safe

Jakarta Servlet yêu cầu container bảo vệ cấu trúc tập attribute của session, nhưng **object value bên trong do ứng dụng chịu trách nhiệm đồng bộ**. Hai request có thể cùng lấy một mutable list rồi cập nhật, gây mất dữ liệu.

Immutable snapshot hoặc transactional storage phù hợp hơn nếu trạng thái được nhiều request/node thay đổi đồng thời.

### 12.4. Giới hạn số lượng session

`maxActiveSessions` của Tomcat Manager giới hạn số session active; `-1` là mặc định không đặt giới hạn theo thuộc tính này. Đây không thay thế rate limiting hay bảo vệ endpoint đăng nhập.

Theo dõi active session count, rejected session creation, expirations, heap, Store latency và lỗi serialization.

## 13. Unit test Java serialization cho DTO

Ví dụ JUnit 5 kiểm tra round-trip của `UserView`:

~~~java
package com.example.session;

import static org.junit.jupiter.api.Assertions.assertEquals;

import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.ObjectInputStream;
import java.io.ObjectOutputStream;
import org.junit.jupiter.api.Test;

class UserViewSerializationTest {

    @Test
    void roundTrip() throws Exception {
        UserView original = new UserView("u-123", "An");

        byte[] bytes;
        try (ByteArrayOutputStream buffer =
                     new ByteArrayOutputStream();
             ObjectOutputStream output =
                     new ObjectOutputStream(buffer)) {

            output.writeObject(original);
            output.flush();
            bytes = buffer.toByteArray();
        }

        UserView restored;
        try (ObjectInputStream input = new ObjectInputStream(
                new ByteArrayInputStream(bytes))) {

            restored = (UserView) input.readObject();
        }

        assertEquals(original.getUserId(), restored.getUserId());
        assertEquals(original.getDisplayName(),
                     restored.getDisplayName());
    }
}
~~~

Dữ liệu dùng để deserialize ở ví dụ được tạo ngay trong test. Không thay bằng bytes lấy từ HTTP hoặc nguồn không tin cậy.

Test này chứng minh DTO có thể serialize trong môi trường kiểm thử, **không** chứng minh Tomcat đã bật persistence, các filter cho phép attribute, JSESSIONID được khôi phục, hay hai phiên bản WAR tương thích. Những điều đó cần integration test trên Manager thực tế.

## 14. Thực hành khôi phục session bằng Tomcat

### 14.1. Cấu hình và tạo session

Trong môi trường thử nghiệm riêng, cấu hình:

~~~xml
<Context>
    <Manager pathname="SESSIONS.ser" />
</Context>
~~~

Deploy WAR có servlet `/session-demo`; giả sử context path là `/demo`.

Tạo session và lưu cookie:

~~~bash
curl -i -c cookies.txt -X POST \
  http://localhost:8080/demo/session-demo

curl -i -b cookies.txt \
  http://localhost:8080/demo/session-demo
~~~

POST lưu `UserView`. GET gửi lại JSESSIONID và đọc attribute.

### 14.2. Graceful restart

Dừng Tomcat đúng cơ chế vận hành, xác nhận log không có lỗi lưu session, rồi start lại cùng WAR và Context.

Gọi:

~~~bash
curl -i -b cookies.txt \
  http://localhost:8080/demo/session-demo
~~~

Nếu `StandardManager` đã lưu/restore đúng và session chưa timeout, GET có thể đọc cùng `UserView`. Đừng thử bằng cookie hoặc dữ liệu tài khoản thật trong môi trường chia sẻ.

### 14.3. Thử khi không bật persistence

Trên Tomcat 11.0.29, bỏ cấu hình `pathname` cho StandardManager, tạo một session khác, dừng và start lại. Khi Manager không có persistence, session cũ không được phục hồi qua file theo cơ chế này dù browser vẫn gửi cookie.

### 14.4. Thử trường hợp lỗi

Tạo thêm vài trường hợp trong test:

1. Value không Serializable để xem log và behavior khi lưu.
2. Field `transient` để kiểm tra giá trị sau restore.
3. Đổi `serialVersionUID` để quan sát InvalidClassException.
4. Đổi package của DTO để quan sát ClassNotFoundException.
5. Bật `sessionAttributeValueClassNameFilter` không khớp, bật warning và kiểm tra attribute có bị bỏ.
6. Để session timeout trước restart để thấy restore không đồng nghĩa session còn hạn.

Nếu bật PersistentManager hoặc cluster, cần thêm test swap, replication, failover và class compatibility giữa các node.

## 15. Troubleshooting serialization của session

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Session mất sau restart | Persistence chưa bật hoặc timeout | Kiểm tra Tomcat version, `pathname` và log |
| `NotSerializableException` | Object graph chứa class không Serializable | Truy theo nested fields, thay resource bằng ID |
| `InvalidClassException` | serialVersionUID hoặc class schema bất tương thích | So sánh WAR trước/sau và kế hoạch migration |
| `ClassNotFoundException` khi restore | Class cũ không còn trong WAR mới | Kiểm tra package, JAR và classloader |
| Session còn, attribute bị mất | Attribute không serialize được hoặc bị filter | Kiểm tra warning và filter |
| Node A tốt, node B thiếu state | Replication/Store có vấn đề hoặc class khác nhau | Kiểm tra cluster, topology, version |
| Giỏ hàng mất item khi failover | Mutate collection trong session mà không setAttribute lại | Dùng snapshot mới, test delta replication |
| Field `transient` thành null | Dữ liệu không được ghi khi serialize | Xây dựng lại state khi cần |
| File session lớn, restart chậm | Graph quá lớn, số session cao | Giảm dữ liệu, đo I/O và object size |
| Store bị lỗi quyền | Manager không đọc/ghi được file/DB | Kiểm tra quyền filesystem/DataSource |
| Session tồn tại nhưng xác thực mất | `persistAuthentication` mặc định false | Kiểm tra Realm, Principal và policy |
| Đổi regex rồi state biến mất | Filter không match class/name | Kiểm tra regex anchored và warning |
| Crash làm mất session mới nhất | Chưa persist hoặc replicate trước sự cố | Thiết kế lại RPO/HA thay vì chỉ graceful persistence |

## 16. Chọn chiến lược theo yêu cầu

| Yêu cầu | Lựa chọn cần cân nhắc | Đánh đổi |
|---|---|---|
| Không cần session qua restart | StandardManager mặc định, session RAM | Đơn giản; user phải tạo session mới sau restart |
| Giữ session qua graceful restart | StandardManager với `pathname` | Cần bảo vệ file và kiểm tra version |
| Swap session idle sang Store | PersistentManager và Store | Tăng storage I/O và độ phức tạp |
| Khôi phục khi node lỗi | Replication hoặc shared session store | Cần HA design, consistency, capacity |
| Lưu dữ liệu nghiệp vụ lâu dài | Database hoặc business service | Không phụ thuộc vòng đời HttpSession |

Không có một thiết lập `Serializable` hay `<distributable/>` đơn lẻ nào đảm bảo zero data loss khi JVM chết đột ngột.

## 17. Checklist production

Trước khi deploy ứng dụng có session state:

1. Xác định Manager thực sự có hiệu lực và phiên bản Tomcat/JDK.
2. Không suy đoán `pathname` từ mặc định của dòng Tomcat cũ.
3. Xác định chính xác cần persistence, swap, replication hay chỉ RAM.
4. Audit từng session attribute có cần lưu và có thể serialize không.
5. Kiểm tra cả object graph lồng nhau, không chỉ class gốc.
6. Không lưu JDBC, thread, service, request/response hoặc secrets trong session.
7. DTO có versioning và kế hoạch nâng cấp class tương thích.
8. Field `transient` được xử lý khi khôi phục.
9. Có unit test serialize DTO và integration test trên Manager thật.
10. Có test graceful restart, session timeout, reload và trường hợp file không đọc được.
11. PersistentManager có Store và activity-check configuration chính xác.
12. Cluster có cơ chế replication đúng và test failover.
13. Không mutate object session theo cách bypass delta propagation.
14. Dữ liệu Store được bảo vệ khỏi đọc/ghi trái phép.
15. Attribute-name/class filters và cảnh báo được kiểm chứng.
16. Có chính sách xoay/invalidate session khi dữ liệu không tương thích.
17. Giới hạn kích thước, số session và tuổi thọ của state.
18. Theo dõi serialization errors, restore failures, active sessions và storage latency.
19. Có kế hoạch rollback khi nâng WAR và classloader.
20. Dữ liệu nghiệp vụ quan trọng không chỉ lưu trong HttpSession.

## 18. Tổng kết

**Serialization của thuộc tính session** biến Java object graph trong `HttpSession` thành dữ liệu có thể lưu hoặc truyền. Một class `implements Serializable` chỉ là điều kiện đầu tiên: toàn bộ dữ liệu được ghi phải phù hợp, runtime phải có class tương thích và Manager phải được cấu hình thực sự sử dụng persistence/replication.

Trong **Tomcat 11.0.29**, `StandardManager` mặc định có `pathname=null`. Muốn phục hồi session sau graceful restart, phải bật đường dẫn lưu có chủ đích. `PersistentManager` hỗ trợ Store/swap/backup; cluster replication lại có quy tắc vận hành riêng. `HttpSessionActivationListener` giúp attribute phản ứng với passivation/activation, nhưng không thay thế quản lý resource đúng vòng đời.

Nguyên tắc vận hành là **session nhỏ, object graph rõ ràng, DTO dễ nâng cấp, storage an toàn, có test khôi phục và có chiến lược HA tương ứng với yêu cầu thực tế**. Không biến session thành kho chứa resource hoặc dữ liệu nghiệp vụ dài hạn.

## Tài liệu tham khảo

- [Apache Tomcat 11.0.29 – Manager Configuration](https://tomcat.apache.org/tomcat-11.0-doc/config/manager.html): StandardManager, `pathname`, PersistentManager, Store, filter và persistAuthentication.
- [Apache Tomcat 11 – StandardSession API](https://tomcat.apache.org/tomcat-11.0-doc/api/org/apache/catalina/session/StandardSession.html): thuộc tính session, passivation, activation và serialization.
- [Apache Tomcat 11 – Cluster How-To](https://tomcat.apache.org/tomcat-11.0-doc/cluster-howto.html): DeltaManager, BackupManager và các chiến lược replication.
- [Apache Tomcat 11 – Security Considerations](https://tomcat.apache.org/tomcat-11.0-doc/security-howto.html): an toàn session persistence và deserialization filters.
- [Jakarta Servlet 6.1 Specification](https://jakarta.ee/specifications/servlet/6.1/jakarta-servlet-spec-6.1.html): session, distributable applications và threading.
- [Jakarta Servlet 6.1 – HttpSessionActivationListener](https://jakarta.ee/specifications/servlet/6.1/apidocs/jakarta.servlet/jakarta/servlet/http/HttpSessionActivationListener.html): callback passivation và activation.
- [Java SE 21 – Serializable](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/io/Serializable.html): Serializable, serialVersionUID, transient và object graph.
- [Java SE 21 – ObjectInputFilter](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/io/ObjectInputFilter.html): hạn chế deserialization trong Java object streams.

