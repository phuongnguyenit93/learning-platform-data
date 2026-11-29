# Rolling deployment và tương thích dữ liệu session

Rolling deployment (triển khai cuốn chiếu) thay từng Apache Tomcat instance trong khi các instance còn lại vẫn phục vụ người dùng. Mục tiêu là phát hành WAR mới, cập nhật Java/Tomcat hoặc thay cấu hình mà không phải dừng toàn bộ dịch vụ. Nhưng với ứng dụng dùng `HttpSession`, việc thay node không chỉ là chuyển luồng HTTP: **session có thể chứa object do phiên bản WAR cũ tạo ra, trong khi phiên bản mới phải đọc hoặc ghi những object đó, rồi bản cũ có thể đọc lại khi xảy ra failover hoặc rollback**.

Ví dụ, release R1 lưu giỏ hàng dưới dạng `com.example.session.Cart` với trường `List<String> skuIds`; R2 đổi trường này thành `List<CartLine> lines` và lưu lại cùng tên session attribute. Nếu hai phiên bản cùng truy cập một session store hoặc cùng cụm replication, request thứ nhất có thể được R1 xử lý, request thứ hai đến R2 và request thứ ba quay về R1. Tùy cơ chế lưu session, kết quả có thể là `InvalidClassException`, `ClassNotFoundException`, lỗi ép kiểu, giá trị mặc định ngoài ý muốn, dữ liệu bị ghi đè, logout hoặc giỏ hàng sai. Chỉ cấu hình sticky session chưa chắc loại bỏ được tình huống failover, canary, restart hoặc rollback.

Bài học thuộc chương **Cụm và tính sẵn sàng** của module học kiến trúc và vận hành **Apache Tomcat** như servlet container cho ứng dụng Java, bao gồm triển khai WAR, session, connector, giám sát và xử lý sự cố production. Trọng tâm là **tương thích dữ liệu session giữa hai bản ứng dụng trong giai đoạn mixed-version**, kết hợp chiến lược triển khai, lưu/replicate session, database schema, authentication, readiness/draining và các bài kiểm thử hồi quy. Ví dụ mặc định hướng tới Tomcat 11, Java 17+ và Jakarta Servlet 6.1; điểm khác biệt giữa các thế hệ Tomcat được ghi rõ ở phần riêng.

**Nguyên tắc:** một deployment không thể được gọi là “zero-downtime” chỉ vì LB luôn trả HTTP 200. Phải kiểm tra người dùng có giữ được phiên, giỏ hàng, quyền truy cập và giao dịch hay không; hệ thống có chịu được failover, deploy ngược và tải N-1 mà không mất dữ liệu ngoài mức RPO chấp nhận được hay không.

## 1. Rolling deployment khác khởi động lại toàn bộ cụm

Giả sử pool có ba Tomcat nodes chạy chung ứng dụng `/shop`:

~~~text
Trước deploy:       A[R1]   B[R1]   C[R1]
Thay A:             A[R2]   B[R1]   C[R1]   <-- mixed-version
Thay B:             A[R2]   B[R2]   C[R1]   <-- mixed-version
Thay C:             A[R2]   B[R2]   C[R2]
~~~

Trong cửa sổ mixed-version, R1 và R2 có thể:

- Nhận request từ cùng người dùng khi affinity thay đổi hoặc backend gặp lỗi.
- Đọc/ghi cùng khóa trong Redis/JDBC session store hoặc cùng session replicas.
- Chạy song song các listeners, scheduled jobs và consumer event của hai phiên bản.
- Cùng truy cập một database vừa được thay schema.
- Tạo hoặc đọc cookie, authentication ticket, CSRF token và URL theo hai contract khác nhau.
- Đồng thời nhận dữ liệu do các phiên bản client khác nhau gửi tới.

~~~mermaid
sequenceDiagram
    participant U as Browser
    participant LB as Load balancer
    participant A as Tomcat A - R1
    participant B as Tomcat B - R2
    participant S as Shared/replicated session

    U->>LB: GET /shop/cart (JSESSIONID=S)
    LB->>A: Route R1
    A->>S: Ghi cart ở schema v1
    A-->>U: Response
    Note over A,B: Rolling deploy / backend drain
    U->>LB: POST /shop/cart/item (cùng session)
    LB->>B: Route R2
    B->>S: Đọc schema v1, ghi schema v2 nếu được phép
    B-->>U: Response
    Note over A,B: Có thể rollback / failover về R1
    U->>LB: GET /shop/cart
    LB->>A: Route R1
    A->>S: R1 phải đọc được state do R2 đã ghi
~~~

Sơ đồ là kịch bản kiểm thử, không phải luồng tự động trong mọi triển khai. Khi session chỉ nằm trong heap một node, R2 có thể **không đọc được session nào** thay vì đọc schema v1. Khi sử dụng sticky LB cookie, request có thể tiếp tục đến A cho tới lúc A bị drain; nhưng điều này không chứng minh bản mới tương thích nếu cần failover.

### Những bảo đảm cần phân biệt

| Yêu cầu | Điều phải xảy ra | Không được ngộ nhận |
|---|---|---|
| **Traffic availability** | Có backend healthy trả response | HTTP 200 không chứng minh state đúng |
| **Session continuity** | User còn được nhận diện/session state giữ đúng theo SLA | Affinity không phải replication |
| **Data compatibility** | R1/R2 hiểu dữ liệu qua lại trong mixed window | Cùng `serialVersionUID` không đủ |
| **Business correctness** | Không tạo đơn trùng, bỏ giỏ hàng hay sai quyền | Có session không nghĩa là transaction an toàn |
| **Rollback ability** | R1 đọc được dữ liệu do R2 đã tạo hoặc có kế hoạch chuyển đổi | Rollback binary không tự rollback data |
| **Capacity during rollout** | N-1 nodes chịu tải peak với SLO | N node healthy trước rollout không bảo đảm N-1 |

## 2. Xác định hợp đồng và giới hạn mất dữ liệu của phiên

Trước khi triển khai, nhóm phát triển và vận hành cần trả lời:

1. Ứng dụng có dùng server-side `HttpSession` hay phần lớn stateless?
2. Session chứa những keys gì, kiểu Java nào, classloader nào sở hữu?
3. Session đang lưu ở **heap local**, Tomcat cluster, session store bên ngoài, cookie/token hay kết hợp?
4. Session có thể mất khi node restart không? Nếu có, UX chấp nhận re-login hay không?
5. Session state có gắn với **giao dịch quan trọng** như đơn hàng hoặc payment không?
6. Mixed-version dự kiến kéo dài vài phút, vài giờ hay lâu hơn TTL của session?
7. Sau rollback, phiên bản cũ có đọc được dữ liệu R2 đã ghi không?
8. Người dùng có WebSocket/SSE và in-flight POST kéo dài cần hoàn tất không?
9. Auth/CSRF/cookie signing keys có được chia sẻ, thay đổi hay luân chuyển khi deploy?
10. SLO/RTO/RPO nào áp dụng cho session, giỏ hàng và nghiệp vụ?

### Phân loại state theo mức quan trọng

| State | Mức chịu mất mát gợi ý | Thiết kế thích hợp |
|---|---|---|
| Filter/sort UI, theme preference | Có thể tạo lại | Cookie hợp lệ, snapshot hoặc session TTL ngắn |
| Trạng thái đăng nhập | Mất phiên có thể gây khó chịu hoặc rủi ro | Session store/auth contract có khả năng migrate và kiểm tra quyền |
| Giỏ hàng tạm | Tùy sản phẩm; thường cần khôi phục | Durable cart store, session chỉ giữ cart ID |
| Progress của form nhiều bước | Có thể rất khó tái nhập | Draft store/versioned DTO, checkpoint |
| Lệnh thanh toán/đặt hàng | Không chấp nhận mất/nhân đôi | Database transaction + idempotency key; không chỉ HttpSession |
| Session CSRF/security data | Không được tự bỏ qua validation | Giữ hợp đồng bảo mật khi thay phiên bản |
| WebSocket connection | Bị ngắt khi node chết | Reconnect + re-auth + resume/replay khi cần |

Với state **không thể mất**, đưa nó vào authoritative database/broker có transaction/idempotency phù hợp; session nên giữ **khóa định danh nhỏ** thay vì toàn bộ source of truth. Session replication chỉ là một cơ chế availability cho state của phiên, **không biến session thành transactional durable store**.

## 3. Ba thời gian cần đo riêng

Rolling deployment tác động các mốc thời gian khác nhau:

- **Startup/readiness:** JVM, Context, WAR, JNDI và dependencies đã sẵn sàng nhận traffic chưa?
- **Drain/in-flight completion:** bao lâu để node ngừng nhận request mới, xử lý request còn mở và đóng connection theo policy?
- **Session lifetime/compatibility:** trong bao lâu một session do R1 tạo còn có thể đến R2, hoặc R2 ghi state rồi R1 đọc lại?

~~~text
09:00  Bắt đầu rollout R2
09:01  A[R1] bắt đầu drain
09:02  A[R2] ready
09:05  B[R2] ready, C[R1] vẫn active
09:08  C[R2] ready, mixed window kết thúc tại LB
09:35  Các session R1 còn tồn tại trong shared store
10:00  Có thể rollback ứng dụng sang R1 theo incident policy
~~~

Các mốc trên là giả định. **Thời gian mixed-version nhận request** có thể chỉ vài phút, nhưng **thời gian dữ liệu session cũ còn tồn tại** dài bằng TTL/persistence policy, thậm chí lâu hơn khi có session renewal. Vì vậy, việc tất cả nodes đã chạy R2 không có nghĩa có thể xóa ngay bộ đọc schema v1.

### Hai chiều tương thích

- **New reads old (backward data compatibility):** R2 hiểu state do R1 tạo trước khi deploy.
- **Old reads new (forward data compatibility):** R1 hiểu state do R2 ghi trong lúc mixed hoặc sau rollback.

Mọi rolling/rollback không mất phiên cần kiểm tra **cả hai chiều**. Khi không thể hỗ trợ chiều thứ hai, phải chọn chiến lược triển khai có kiểm soát khác (đóng session cũ, phân vùng traffic, blue-green tách state, hoặc chấp nhận re-login được truyền thông rõ) thay vì cam kết rollback không ảnh hưởng.

## 4. Năm cách lưu session và hệ quả khi thay phiên bản

| Mô hình | Node mới có thể đọc session cũ? | Rủi ro khi triển khai R1 + R2 |
|---|---|---|
| **Local StandardManager** | Thường **không**, trừ một cơ chế persistence/migration đã cấu hình | Session mất khi chuyển backend; sticky chỉ giảm xác suất |
| **Tomcat DeltaManager** | Có nếu cluster và serialization tương thích | All-to-all, giả định homogeneous app/nodes, schema classloader khác |
| **Tomcat BackupManager** | Có nếu node có replica và deserialization tương thích | Chọn backup phụ thuộc membership/deploy, vẫn có rủi ro mixed schema |
| **PersistentManager + Store** | Tùy shared Store, lifecycle và policy | Format Java serialization, store read/write và DB/file contention |
| **Session store bên ngoài** (Redis/JDBC qua framework) | Có khi cùng namespace và serializer được hỗ trợ | Hai phiên bản đọc/ghi chung keys/JSON/Java blobs; stale overwrite |

### Không nên chọn từ bảng bằng cảm giác

Nếu một ứng dụng chỉ cần tải trang công khai, session local có thể đủ. Nếu portal có hàng chục nghìn phiên đăng nhập và yêu cầu không mất phiên qua rolling, cần session store/cluster với hợp đồng tương thích rõ ràng. Nếu state nghiệp vụ phải durable, cần authoritative store riêng bất kể chọn kiểu Manager nào.

### Local StandardManager và restart persistence

Tomcat 11 sử dụng `org.apache.catalina.session.StandardManager` cho Context thông thường. Theo tài liệu Tomcat 11, attribute `pathname` mặc định là **null**; nghĩa là không tự cấu hình file persistence nếu chưa bật. Có thể bật lưu session qua restart bằng cấu hình Context minh họa:

~~~xml
<Context>
    <Manager className="org.apache.catalina.session.StandardManager"
             pathname="SESSIONS.ser" />
</Context>
~~~

Với file persistence được bật, Manager có thể serialize những session còn active khi **shutdown/reload bình thường**, rồi deserialize sau startup nếu chúng chưa hết hạn. Đây **không** phải HA replication: JVM crash, disk pod bị xóa, quyền file, dữ liệu đã hết TTL hoặc class schema mới không tương thích vẫn có thể làm mất session. Không dùng `SESSIONS.ser` như cơ chế đảm bảo bảo toàn dữ liệu giao dịch.

Các session attributes cần thực hiện `Serializable` khi persistence cần serialize; `persistAuthentication`, Principal và filters của Manager có thể ảnh hưởng việc khôi phục authenticated session. Vì đây là dữ liệu nhạy cảm, file persist phải được bảo vệ quyền đọc/ghi, encryption-at-rest theo chính sách, retention và quy trình cleanup.

## 5. Java serialization và `serialVersionUID`: điều nó giải quyết và không giải quyết

Tomcat cluster replication và StandardManager/PersistentManager persistence có thể phải serialize Java objects trong `HttpSession`. Java serialization gắn dữ liệu với **tên class, cấu trúc trường và `serialVersionUID`**. Nếu class ghi và class đọc có serialVersionUID không khớp, Java có thể ném `java.io.InvalidClassException`. Nhưng việc giữ nguyên UID **không làm các thay đổi incompatible trở thành compatible**.

### Hai bản class cùng tên, khác release

~~~java
// R1: com.example.session.CartState
package com.example.session;

import java.io.Serializable;
import java.util.List;

public final class CartState implements Serializable {
    private static final long serialVersionUID = 1L;

    private List<String> skuIds;

    public CartState(List<String> skuIds) {
        this.skuIds = List.copyOf(skuIds);
    }

    public List<String> getSkuIds() {
        return skuIds;
    }
}
~~~

R2 dự định thay đổi cấu trúc:

~~~java
// R2: cùng FQN com.example.session.CartState, nhưng thay đổi lớn.
package com.example.session;

import java.io.Serializable;
import java.util.List;

public final class CartState implements Serializable {
    private static final long serialVersionUID = 1L;

    private List<CartLine> lines; // Thay cho skuIds của R1.

    public List<CartLine> getLines() {
        return lines;
    }
}
~~~

Hai block là **hai source files ở hai phiên bản khác nhau**, không biên dịch chung vào một artifact. `CartLine` chỉ là kiểu nghiệp vụ minh họa. Giữ `serialVersionUID=1L` có thể giúp stream kiểm tra UID không thất bại; nhưng R2 đọc stream của R1 sẽ có `lines=null` khi field chưa tồn tại. Nếu code R2 gọi `lines.size()` ngay, nó có thể ném `NullPointerException`. R1 đọc stream có `lines` mới thì không thể tự suy ra `skuIds` đã bị bỏ.

### Những kiểu thay đổi phải đánh giá

| Thay đổi | Điều gì có thể xảy ra khi deserialize? | Cách quản lý |
|---|---|---|
| Thêm optional field cùng tên class và UID ổn định | Reader cũ có thể bỏ qua field mới; reader mới có giá trị mặc định khi đọc stream cũ | Null/default handling và cả hai chiều test |
| Đổi tên field | Reader đối diện không thấy field mong đợi, lấy null/0 | Giữ alias hoặc chuyển đổi có version |
| Đổi kiểu field, hierarchy hoặc serialization protocol | Có thể incompatible/InvalidClassException/lỗi khác | Schema mới kèm migration, không overwrite trực tiếp |
| Đổi tên package/class | Class không tìm thấy ở node kia | Giữ serialized contract hoặc migrate riêng |
| Dùng dynamic proxy/classes từ framework | Class names/serialized graph phụ thuộc phiên bản | Không lưu proxy/entity manager vào session |
| Xóa field quan trọng | Reader cũ có thể nhận default hoặc mất ngữ nghĩa | Dual-write/expand-contract |
| Đổi semantics nhưng binary format không đổi | Deserialize thành công nhưng **state sai nghiệp vụ** | Contract tests và schema version |
| Chứa object không Serializable | Session persist/replicate thất bại hoặc attribute bị lọc | Lưu ID/DTO thuần, kiểm tra filters/logs |

Với Java Serialization, **compatibility của object graph** gồm mọi class mà field tham chiếu tới, không chỉ class top-level. Một `Map<String, Object>` cũng có thể giấu object không serializable hoặc phụ thuộc class chỉ có ở R2.

## 6. Thiết kế session DTO ổn định, nhỏ và có kiểm tra dữ liệu

Một cách giảm rủi ro là chỉ lưu **khóa định danh ổn định, các primitive wrapper/String/DTO nhỏ** trong session. Ví dụ thay vì lưu toàn bộ `Cart` với product entities, images và Hibernate proxies, có thể lưu một `String cartId` rồi lấy dữ liệu từ database có schema migration:

~~~java
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpSession;

public final class CartSessionKeys {
    public static final String CART_ID = "cart.id";

    public static String readCartId(HttpServletRequest request) {
        HttpSession session = request.getSession(false);
        if (session == null) {
            return null;
        }
        Object raw = session.getAttribute(CART_ID);
        return raw instanceof String value ? value : null;
    }

    public static void writeCartId(HttpSession session, String cartId) {
        if (cartId == null || cartId.isBlank() || cartId.length() > 128) {
            throw new IllegalArgumentException("Invalid cart ID");
        }
        session.setAttribute(CART_ID, cartId);
    }
}
~~~

R1 và R2 đều có thể giữ hợp đồng `cart.id` là `String`. Nhưng **ID không phải chứng cứ người dùng sở hữu giỏ hàng**: mỗi lần truy vấn cart ở database phải kiểm tra quyền theo authenticated principal/tenant, không chỉ tin session attribute hoặc tham số client.

### Khi cần DTO Java Serializable

Nếu phải lưu một snapshot Java object, thiết kế các field theo contract lâu dài, có UID rõ ràng và xử lý dữ liệu vắng mặt:

~~~java
package com.example.session;

import java.io.Serial;
import java.io.Serializable;
import java.util.ArrayList;
import java.util.List;

public final class CartSnapshot implements Serializable {
    @Serial
    private static final long serialVersionUID = 3L;

    // Không tùy tiện đổi FQN, tên, kiểu của field trong mixed window.
    private String cartId;
    private List<String> skuIds;
    private int schemaVersion;

    public CartSnapshot(String cartId, List<String> skuIds) {
        this.cartId = cartId;
        this.skuIds = new ArrayList<>(skuIds);
        this.schemaVersion = 1;
    }

    public String getCartId() {
        return cartId;
    }

    public List<String> getSkuIds() {
        return skuIds == null ? List.of() : List.copyOf(skuIds);
    }

    public int getSchemaVersion() {
        return schemaVersion == 0 ? 1 : schemaVersion;
    }
}
~~~

Ví dụ giả định một reader mới có thể nhìn thấy `skuIds=null` hoặc `schemaVersion=0` từ stream cũ; fallback ở getter **chỉ** xử lý điều kiện giản đơn này. Code production cần validate cartId, SKU lengths, object graph, session ownership và mọi invariant khác; không coi object deserialize thành công là dữ liệu đáng tin.

**Không đưa `HttpServletRequest`, `HttpSession`, database connection, network client, thread, Spring Bean hoặc Hibernate `EntityManager` trực tiếp vào serialized state.** Những đối tượng đó gắn với runtime node/classloader và có thể không serializable hoặc sai khi khôi phục sang node khác.

### Khi có transient cache

Một field `transient` không được serialize theo Java serialization thông thường; sau restore có thể là `null`. Nếu session attribute có internal cache/scheduler handle, hãy khởi tạo lại an toàn trong getter hoặc qua lifecycle contract, **không** giữ stale pointer sang instance JVM cũ. Đừng dùng custom `readObject` để tự mở kết nối mạng hoặc truy cập DB vô điều kiện khi deserialize; nó làm đường đọc session có side effects và tăng rủi ro bảo mật.

## 7. Tomcat clustering: replication không bảo đảm mixed-version compatibility

Tomcat 11 cung cấp `SimpleTcpCluster` và hai cluster Manager chính:

- `org.apache.catalina.ha.session.DeltaManager` nhân bản session state tới **mọi node** và được tài liệu mô tả phù hợp cụm nhỏ, các nodes **homogeneous, chạy cùng ứng dụng và là exact replicas**.
- `org.apache.catalina.ha.session.BackupManager` giữ bản sao ở **một backup node**, có thể dùng topology heterogeneous theo **vị trí deployed context**; nhưng điều này **không** có nghĩa R1/R2 tự đọc được mọi serialized object schema khác nhau.

Ví dụ cấu hình mô phỏng Tomcat cluster:

~~~xml
<!-- Fragment dưới Engine hoặc Host: DEMO trong mạng staging tin cậy. -->
<Cluster className="org.apache.catalina.ha.tcp.SimpleTcpCluster">
    <Manager className="org.apache.catalina.ha.session.BackupManager"
             expireSessionsOnShutdown="false" />
</Cluster>
~~~

Ví dụ trên **chưa đủ để triển khai production**: cần cấu hình membership, sender/receiver, security/network encryption, ReplicationValve, node ID, session attributes, health và phiên bản WAR. Không bật default multicast trên mạng không tin cậy. Cần kiểm tra cấu hình Cluster hiện hữu vì chỉ thêm vài XML nodes có thể làm thay các mặc định phụ thuộc version.

Ứng dụng phân phối session thường cần `<distributable/>` trong `WEB-INF/web.xml`:

~~~xml
<web-app xmlns="https://jakarta.ee/xml/ns/jakartaee"
         version="6.1">
    <distributable/>
    <!-- Những phần cấu hình thực tế khác của WAR vẫn phải giữ nguyên. -->
</web-app>
~~~

Đây là skeleton, không phải replacement cho toàn bộ file hiện hữu. Các attributes phải đạt điều kiện Serializable/phù hợp với container serialization và các nodes phải kết nối đúng cluster.

### Khi nào replication xảy ra?

Tomcat `ReplicationValve` tìm thời điểm request hoàn tất để gửi thay đổi session theo Manager/configuration. Với DeltaManager, tài liệu thảo luận việc session thay đổi qua `setAttribute`/`removeAttribute` và lựa chọn `useDirtyFlag`; **không tự mặc định mọi mutation của object lồng trong session luôn được nhận ra** với mọi Manager và flags.

Ví dụ:

~~~java
// Không đủ để bảo đảm ứng dụng nhận biết dirty state ở mọi cấu hình.
CartSnapshot cart =
        (CartSnapshot) session.getAttribute("cart");
// Nếu mã ứng dụng mutate một collection nằm trong cart,
// Manager có thể không đánh dấu changed theo cách bạn kỳ vọng.
~~~

Để an toàn, thích hợp hơn là lưu immutable DTO/ID và cập nhật qua `session.setAttribute(...)` theo contract của Manager đã chọn; kiểm thử trên bản Tomcat thực tế, không dựa vào phỏng đoán từ container khác.

### Cấu hình đồng bộ/bất đồng bộ ảnh hưởng RPO

| Chế độ | Hành vi khái quát | Ảnh hưởng rolling/failover |
|---|---|---|
| **Async replication** | Gửi mà không chờ replication hoàn tất trước khi trả response theo mode | Có thể giảm latency, nhưng session update mới nhất có thể chưa ở backup khi node chết |
| **Sync/ack replication** | Có thể chờ node nhận/ack tùy flags và contract | Tail latency cao hơn; vẫn phải kiểm thử consistency và partial failures |

Đừng tuyên bố `synchronized_ack` biến session thành durable transaction; nó chỉ điều khiển replication channel theo cấu hình, không bảo đảm business transaction exactly-once.

### Rủi ro riêng của mixed-version cluster

1. Node R2 ghi object class mới mà R1 không có → `ClassNotFoundException` hoặc attribute không restore.
2. Cùng tên class, khác UID → `InvalidClassException`.
3. Cùng UID nhưng đổi fields/semantics → lỗi logic không nhất thiết có exception.
4. Node R1 ghi đè replica đã cập nhật bởi R2 do concurrent requests.
5. Một WAR chưa deploy trên node tham gia cluster (DeltaManager) vẫn có thể nhận replication traffic, ảnh hưởng state transfer và log.
6. Authentication Principal class hoặc session listeners thay đổi qua release.
7. Cập nhật mixed Tomcat major versions có thể thay internal Manager/protocol/serialization assumptions, dù WAR có schema ổn định.

Vì tài liệu `DeltaManager` yêu cầu các node homogeneous/exact replicas, **không xem rolling giữa WAR R1/R2 với DeltaManager như một mô hình luôn được hỗ trợ chỉ nhờ Java Serializable**. Cần compatibility testing thực tế và phương án session lưu bên ngoài/tách cohort hoặc maintenance window tùy SLA.

## 8. Session store ngoài JVM: schema và concurrency là trách nhiệm của ứng dụng

Một session store như Redis hoặc JDBC được framework tích hợp có thể giúp Tomcat A/B truy cập cùng dữ liệu, không phải giữ bản sao của toàn bộ JVM heap. Nhưng lưu state ngoài node chỉ chuyển vấn đề tương thích sang **định dạng serialization và hành vi read/write của hai phiên bản**.

Đừng mặc định rằng “dùng Redis” đồng nghĩa mọi session là JSON. Một framework có thể dùng Java serialization, JSON, binary codec hoặc hybrid. Cần xác nhận serializer thật, namespace/key prefix, TTL, authentication metadata và quyền đọc/ghi của cả R1/R2.

### Schema có version rõ ràng

Ví dụ một representation JSON do ứng dụng **chủ động thiết kế** (không phải cấu trúc mặc định Tomcat):

~~~json
{
  "schema_version": 1,
  "session_id_hash": "redacted",
  "cart_id": "cart-1835",
  "locale": "vi-VN",
  "revision": 42,
  "updated_at": "2026-11-28T09:00:00Z"
}
~~~

`session_id_hash` chỉ minh họa metadata pseudonymous, **không phải session ID thật**. Với dữ liệu session production, không cần lưu hash ID bên trong payload nếu key đã quản lý định danh; càng không log raw bearer/session ID. Không để payload chứa mật khẩu hoặc private key.

### Hợp đồng versioned reader/writer

R2 cần có:

- Reader cho schema v1 và v2.
- Writer v1 hoặc dual-write trong thời gian R1 còn có thể đọc cùng store.
- Migration function **deterministic**, idempotent, có test dữ liệu null/legacy.
- Quy tắc xử lý unknown fields và missing/default values.
- Giới hạn size, TTL, validation, tenant ownership và tránh object instantiation tùy ý.
- Chính sách khi gặp schema > version hỗ trợ: không ghi đè bằng default rỗng; trả lỗi có kiểm soát hoặc bỏ qua state nếu contract cho phép.

R1 cũng cần tồn tại capability để **đọc state mà R2 ghi trong mixed window/rollback**. Nếu R1 không biết schema v2, không được để R2 overwrite một key shared duy nhất bằng schema v2 khi R1 vẫn còn là reader.

### Concurrency và lost updates

Kịch bản:

~~~text
R1 đọc revision 42     -> chuẩn bị thêm món A
R2 đọc revision 42     -> chuẩn bị thêm món B
R2 ghi revision 43     -> cart gồm B
R1 ghi revision 43     -> cart gồm A, mất B
~~~

Đó là **lost update**, dù cả hai versions đều deserialize được. Cần dùng optimistic locking với compare-and-set/ETag/version check, atomic transaction/script của store, business idempotency hoặc thiết kế event log tùy workload.

Không tự viết `GET → deserialize → SET` như transaction phân tán. Khi write bị conflict, merge/retry phải dựa trên **ngữ nghĩa nghiệp vụ**, không chỉ “last writer wins”.

## 9. Expand → migrate → contract cho session schema

Khi thay đổi không thể triển khai trong một version mà vẫn hỗ trợ R1 và R2, dùng **một chuỗi release**:

~~~mermaid
flowchart LR
    R1["R1: chỉ schema v1"] --> R1a["R1.1: đọc v1/v2, vẫn ghi v1"]
    R1a --> R2["R2: đọc v1/v2, ghi tương thích / dual-write"]
    R2 --> R3["R3: migrate và chặn tạo state v1 mới"]
    R3 --> R4["R4: bỏ reader/field v1 sau TTL + rollback window"]
~~~

### Giai đoạn A — Expand

- Thêm reader có thể đọc format cũ và format mới.
- Thêm field/schema optional; không phá naming/class/UID của contract cũ khi session serialization trực tiếp.
- Thêm database columns/indexes mới theo hướng backward compatible nếu state tham chiếu DB.
- Deploy thay đổi **reader trước** lên mọi node; chỉ khi các node hiểu version mới mới bắt đầu ghi.

### Giai đoạn B — Compatible writes và migrate

- R2 có thể lưu cả `cart.v1` và `cart.v2` nếu hai representations thực sự được đồng bộ và có revision/authority rõ ràng.
- Nếu R1 chỉ đọc `cart.v1`, R2 **phải tiếp tục cập nhật v1** trong mixed window, nếu không R1 thấy dữ liệu cũ.
- Nếu R1 cũng **ghi** `cart.v1` sau khi R2 đã tạo `cart.v2`, R2 phải phát hiện v1 vừa cập nhật (revision/timestamp/atomic state) để không tiếp tục tin snapshot v2 cũ.
- Có thể tách cohort R1/R2 không cùng ghi một session thay vì dual-write, nhưng phải có giải pháp khi node hỏng hoặc rollback.
- Ghi metric số session đã chuyển sang format mới, số legacy readers và migration failures.

### Giai đoạn C — Contract

Chỉ xóa legacy key/serializer/fields khi **đã hết mọi điều kiện**:

1. Không còn R1 nodes hay rollback path sử dụng schema v1.
2. Đã qua thời gian sống tối đa của session cũ, kể cả sliding expiration và persistence/backup retention; hoặc đã migrate hết theo bằng chứng.
3. Không còn lazy readers ở batch/consumer/secondary region.
4. Có thể chứng minh dữ liệu v2 được authoritative store/replica giữ đúng.
5. Canary và rollback đã được kiểm tra trên dữ liệu thật đã được ẩn danh.

Nếu một session được refresh mãi khi người dùng liên tục truy cập, **TTL có thể liên tục được gia hạn**, không có mốc “chờ 30 phút là hết tất cả session cũ”. Có thể cần migration-on-read, hard expiration theo policy hoặc một đợt chuyển format có kiểm soát.

## 10. Ví dụ dual-read với session keys ổn định

Giả sử R1 lưu `cart.id` là `String`. R2 muốn thêm chế độ giỏ hàng “shared cart”, nhưng vẫn chỉ cần lưu ID trong HttpSession:

~~~java
import jakarta.servlet.http.HttpSession;

public final class CartSessionAdapter {
    // Tương thích với R1.
    private static final String LEGACY_ID = "cart.id";
    // Field optional mới của R2; R1 không đòi hỏi biết nó.
    private static final String SHARING_ENABLED = "cart.sharingEnabled";

    public static String cartId(HttpSession session) {
        Object raw = session.getAttribute(LEGACY_ID);
        return raw instanceof String id && !id.isBlank() ? id : null;
    }

    public static boolean sharingEnabled(HttpSession session) {
        return Boolean.TRUE.equals(session.getAttribute(SHARING_ENABLED));
    }

    public static void update(HttpSession session,
                              String cartId,
                              boolean sharingEnabled) {
        if (cartId == null || cartId.isBlank()) {
            throw new IllegalArgumentException("cartId required");
        }

        // Phần contract cũ vẫn được R1 hiểu.
        session.setAttribute(LEGACY_ID, cartId);
        // R1 thường bỏ qua field mới khi chỉ đọc ID.
        session.setAttribute(SHARING_ENABLED, sharingEnabled);
    }
}
~~~

Ví dụ này **chỉ an toàn khi contract R1 đã kiểm chứng bỏ qua key mới**, shared session Manager chấp nhận `Boolean` và logic R1 không xóa/overwrite attribute lạ. Việc R1 không biết một field không đồng nghĩa nó không thể xóa session hoặc sửa cart ID. Nếu R2 muốn chia sẻ giỏ hàng giữa người dùng, **authorization và data ownership phải kiểm soát trong database**, không dựa trên một Boolean trong session. Đây là ví dụ về *thêm metadata optional* chứ không giải quyết toàn bộ migration state có giá trị giao dịch.

## 11. Authentication, Principal, cookie và CSRF trong rolling deployment

Khả năng **deserialize một session** không đồng nghĩa trạng thái đăng nhập vẫn hợp lệ. Một authentication flow có thể phụ thuộc:

- `JSESSIONID` hoặc cookie của security framework (định danh phiên).
- `Principal`/authentication object được lưu trong session hoặc manager/Realm.
- CSRF token gắn với session hoặc token repository.
- SSO/OIDC state, PKCE code verifier, callback URL và nonce.
- Quy tắc phân quyền/role names và security attributes của release.
- Encryption/signing keys, cookie domain/path/SameSite, rotation policy.
- Session fixation protection hoặc `request.changeSessionId()` sau login.

### Hai sự cố khác nhau nhưng giống biểu hiện

| Biểu hiện | Nguyên nhân có thể | Dấu hiệu cần kiểm tra |
|---|---|---|
| Sau chuyển node, người dùng bị logout | Session local không tồn tại trên node khác | Mỗi node có Manager gì? LB affinity? |
| Session ID vẫn có nhưng user bị coi là anonymous | Principal không được persist hoặc auth format khác | Realm, `persistAuthentication`, security context |
| POST trả 403 sau deploy | CSRF token/session state khác, cookie/path/SameSite | CSRF repository, invalidation và server version |
| Login redirect loop | Proxy scheme/Host, cookie Secure/path hoặc callback version | `X-Forwarded-*` trust, Location headers |
| User A đọc dữ liệu user B | Bug authorization sau migration/tenant mapping | Không chỉ xử lý bằng việc tạo lại session |
| Session key bị đổi dù không login | Framework gọi rotate/changeSessionId hoặc session fixation logic | Cookie sequence, session ID changes, audit |

Tomcat `StandardManager` có thuộc tính `persistAuthentication` điều khiển việc đưa thông tin xác thực vào session persistence qua restart; tài liệu Tomcat 11 nêu mặc định `false`. Kể cả khi bật, `Principal` và object graph phải hỗ trợ serialization và phù hợp bộ lọc class names, và điều này vẫn không thay thế kiểm tra security framework/Realm sau restore.

**Không khuyên “để giữ session thì tắt CSRF hoặc không rotate session ID”**. Nếu rollback làm auth data không tương thích, giải pháp an toàn hơn là yêu cầu đăng nhập lại có thông báo, hoặc thiết kế hợp đồng auth/session versioned trước rollout.

### Cookie và route suffix

LB có thể dùng một affinity cookie riêng như `ROUTE=nodeA`, hoặc parse route suffix của `JSESSIONID` khi Tomcat `Engine.jvmRoute` đã được cấu hình. Khi A drain/failover, định tuyến đến B cần giữ **session data thực sự** và có thể cần cập nhật route theo cơ chế của LB/JvmRouteBinderValve trong mô hình tương ứng.

Không ghi raw `JSESSIONID` vào access logs, metrics labels hoặc deployment events. Với request tracing, dùng correlation ID tách biệt, sinh/kiểm soát ở tầng tin cậy. Cookie session chỉ là bearer identifier; log, replica/store và debug endpoint đều phải bảo vệ như dữ liệu nhạy cảm.

### Key rotation không nhất thiết trùng code deployment

Nếu cookie hoặc token do framework ký/mã hóa, R1 và R2 cần có giai đoạn **verify-old/sign-new** được thiết kế, với key IDs và thời gian giữ keys đủ bao phủ token/session lifetime. Không xóa key cũ cùng lúc rollout R2 nếu R1 vẫn phải giải mã/verify token phát hành trước đó. Với mọi giải pháp, thực hiện theo thư viện bảo mật tương ứng; không tự viết mã hóa hay lưu private key vào session.

## 12. HttpSessionActivationListener và vòng đời phục hồi state

Jakarta Servlet có `jakarta.servlet.http.HttpSessionActivationListener`. Một session attribute object implement listener này có thể được container thông báo trước khi **passivation** và sau **activation**, chẳng hạn khi session được persist/restore hoặc migrate giữa JVMs theo cơ chế container.

~~~java
import jakarta.servlet.http.HttpSessionActivationListener;
import jakarta.servlet.http.HttpSessionEvent;
import java.io.Serial;
import java.io.Serializable;

public final class SessionDiagnostic implements
        Serializable, HttpSessionActivationListener {

    @Serial
    private static final long serialVersionUID = 1L;

    // Không serialized, chỉ để đo hoạt động trong JVM hiện tại.
    private transient long lastActivatedEpochMillis;

    @Override
    public void sessionWillPassivate(HttpSessionEvent event) {
        // Có thể ghi counter/log nội bộ, tuyệt đối không log session ID.
        // Tránh network call blocking hoặc sửa object graph lớn ở đây.
    }

    @Override
    public void sessionDidActivate(HttpSessionEvent event) {
        lastActivatedEpochMillis = System.currentTimeMillis();
    }

    public long getLastActivatedEpochMillis() {
        return lastActivatedEpochMillis;
    }
}
~~~

### Hiểu đúng giới hạn

- Listener không phải phiên bản schema migration tự động và không hứa xử lý mọi mixed-version incompatibility.
- Không giả định mọi store/framework đều đi qua đúng listener này nếu không dùng container session persistence/migration.
- Nếu Java deserialization đã thất bại trước khi object được tạo, activation callback không thể tự sửa class không đọc được.
- Không làm kết nối database trực tiếp, thay Principal hoặc chạy business transaction trong listener callback.
- Listener cũng không giải quyết việc hai requests cùng session sửa các fields concurrent trên hai nodes.

Ứng dụng có thể dùng `HttpSessionBindingListener`/`HttpSessionAttributeListener` để nhận thông báo gắn/thay attribute, nhưng các callback này có semantics khác. Hãy chọn event đúng lifecycle và dùng metrics để đo, không lợi dụng listener làm một distributed lock.

## 13. Khi rolling cả phiên bản Tomcat/JDK, rủi ro lớn hơn thay WAR

Thay một WAR cùng Tomcat major version đã có nhiều rủi ro. Rolling giữa **Tomcat 9, 10.1 và 11** còn thay Servlet/Jakarta API và đôi khi internal serialization/classloading/runtime behavior:

| Tomcat | Servlet API | Namespace web APIs | Java tối thiểu |
|---|---|---|---|
| 9.x | Servlet 4.0 | `javax.servlet.*` | Java 8 |
| 10.1.x | Jakarta Servlet 6.0 | `jakarta.servlet.*` | Java 11 |
| 11.0.x | Jakarta Servlet 6.1 | `jakarta.servlet.*` | Java 17 |

Tomcat 11 còn hỗ trợ Jakarta Pages 4.0/WebSocket 2.2 và có thay đổi internal APIs so với 10.1. Bảng thể hiện thông tin về các nhánh chính, không thay thế Migration Guide của đúng release.

### Không xem serialized sessions là “portable binary” giữa mọi major

Một session có thể chứa:

- Class từ chính WAR được build với namespace/phiên bản khác.
- Authentication Principal/Realm class phụ thuộc container/framework.
- Serialized proxies hoặc caches từ thư viện thay đổi binary layout.
- Internal session/cluster Manager protocol của Tomcat.

Vì vậy, **không mặc định dùng cùng một Tomcat Tribes replication cluster giữa hai major khác nhau** hoặc copy file serialized session qua hai đời Tomcat rồi coi như tương thích. Đối với migration Tomcat major, ưu tiên tách pool/cluster, thử shared state có schema độc lập/JVM-compatible codec, hoặc chấp nhận session reset được quản lý; xác minh mỗi cơ chế trên staging trước khi cam kết no-logout.

### Quy trình nâng Tomcat major

1. Đọc Migration Guide từ version cũ sang version mới.
2. Build/test WAR đúng `jakarta.*`/Servlet API tương ứng.
3. Dùng cấu hình default của Tomcat mới làm baseline rồi áp thay đổi có kiểm chứng, không copy `server.xml` cũ nguyên xi.
4. Kiểm tra Realm/JNDI/Connector, JSP/taglibs, WebSocket endpoint, listeners và security.
5. Xác nhận session serializer/state store **độc lập với thay đổi container internals** nếu muốn giữ phiên.
6. Kiểm tra backward/forward compatibility trong mixed window, rollback và database schema.
7. Triển khai canary, quan sát authentication/session errors và xử lý fallback.

### Classloader trong cùng một version cũng gây lỗi

Một class `com.example.session.CartSnapshot` được nạp bởi WebappClassLoader của R2 khác với object class cùng tên được nạp bởi WebappClassLoader R1 ở JVM khác. Khi deserialize, **class name/serialization contract** cần tồn tại và tương thích trên JVM đích. Đừng lưu live Spring Bean, Hibernate proxy, lambda capture hay object do runtime generate vào session và giả rằng Tomcat sẽ tự điều chỉnh giữa hai application classloaders.

## 14. Database expand-contract đi cùng session expand-contract

Trong rolling deployment, R1/R2 thường dùng chung **một database schema**. Session chỉ lưu `cartId` thì nhìn có vẻ nhẹ, nhưng nếu R2 đổi schema bảng `cart` hoặc status enum theo kiểu R1 không hiểu, request đến R1 vẫn lỗi.

### Ví dụ thay tên cột

R1 đọc `customer_name`, R2 muốn dùng `display_name`. **Không** trực tiếp:

~~~sql
-- KHÔNG nên chạy như thay đổi đầu tiên trong mixed-version window:
ALTER TABLE customer RENAME COLUMN customer_name TO display_name;
~~~

Thay bằng một chuỗi có thể rollback:

1. **Expand DB:** thêm `display_name` nullable, giữ `customer_name`; chạy migration được phê duyệt với lock/IO budget.
2. **Expand app readers:** phát hành phiên bản hiểu cả hai cột, ưu tiên fallback rõ ràng; giữ writer tương thích với R1.
3. **Backfill:** chuyển dữ liệu theo batches có checkpoint và consistency check.
4. **Dual-write hoặc một cơ chế đồng bộ có ownership:** tránh hai giá trị chệch nhau; có cơ chế phát hiện conflict.
5. **Deploy R2:** đọc field mới nhưng vẫn bảo vệ R1 trong mixed window và rollback window.
6. **Contract:** chỉ xóa `customer_name` khi không còn consumer cũ, migration đã PASS và rollback không cần nó.

Không có dual-write đơn giản luôn đúng: DB trigger/transactional application update/outbox và optimistic locking phải được lựa chọn theo workload. Nếu có hai writers đồng thời và một field chưa được cập nhật ở một path, dữ liệu có thể mất lặng lẽ.

### Bảng tương thích schema/app

| Trạng thái DB | R1 | R2 |
|---|---|---|
| Chỉ cột v1 | Chạy | Chỉ chạy nếu R2 vẫn hỗ trợ v1 |
| Đã expand v1+v2 | Chạy | Chạy nếu reader/writer được thiết kế đúng |
| Đã backfill v1+v2 | Chạy | Chạy |
| Đã drop v1 | **Có thể hỏng** | Chạy |

Rollback chỉ bằng cách redeploy R1 sau khi drop cột v1 sẽ không khôi phục schema/data cũ. Đây là lý do **database contract phase phải diễn ra sau** thời hạn rollback ứng dụng; không dùng deploy script tự động drop schema ngay khi tất cả Tomcat nodes healthy.

## 15. Chọn rolling, blue-green hay canary theo khả năng tương thích

| Phương pháp | Cách thực hiện | Ưu điểm | Cạm bẫy session |
|---|---|---|---|
| **Rolling** | Thay lần lượt các nodes trong cùng pool | Ít thêm hạ tầng | R1/R2 cùng thấy traffic và đôi khi cùng session state |
| **Blue-green** | Dựng pool R2 riêng, chuyển traffic từ pool R1 | Rollback routing nhanh, giảm mixed node config | Nếu dùng chung session store, data compatibility vẫn bắt buộc |
| **Canary** | Đưa một tỷ lệ nhỏ traffic/cohort sang R2 | Phát hiện lỗi sớm, giảm blast radius | Session của một user có thể bị chuyển version nếu phân phối không sticky theo cohort |
| **All-at-once/maintenance** | Ngừng traffic rồi thay toàn bộ nodes | Tránh mixed-version requests | Có downtime/re-login hoặc cần session migrate riêng |
| **Parallel-version with cohort affinity** | Giữ user/cohort ổn định ở R1 hoặc R2 | Giảm read/write chéo giữa releases | Cần xử lý crash/scale-in/expiry/failover và session store ownership |

### Khi không thể bảo đảm forward compatibility

Nếu R1 không thể deserialize state R2, rolling bình thường có rủi ro. Có thể chọn **blue-green với store namespace tách biệt**, định tuyến một cohort sang R2 và migration theo user flow, hoặc chấp nhận yêu cầu re-login khi chuyển cohort. Nhưng tách store làm nảy sinh vấn đề đồng bộ shopping cart/draft, revoke/logout, CSRF và auth giữa hai pools. Chỉ dùng nếu bài toán dữ liệu có lộ trình xử lý đầy đủ.

### Canary phải sticky theo cả phiên bản, không chỉ theo node

Nếu LB chọn canary ngẫu nhiên 1% **mỗi request**, một user có thể liên tục nhảy giữa R1/R2, làm bài kiểm thử session compatibility bị nhiễu và có thể gây mất state. Với ứng dụng stateful, canary nên dùng cohort assignment ổn định (cookie/identity rule được bảo vệ), có thời gian sống và failover policy rõ ràng.

Đồng thời, đừng dùng client-supplied header `X-Canary: true` làm bằng chứng được phép truy cập dữ liệu hoặc feature nhạy cảm. Canary/feature flag không thay authentication/authorization.

## 16. Readiness, liveness và drain: ba tín hiệu khác nhau

Khi thay node A, LB cần biết thời điểm **ngừng gửi traffic mới** và lúc nào nó có thể nhận traffic trở lại. Một probe chỉ kiểm tra port 8080 đang mở sẽ bỏ qua thời gian WAR bootstrap, session store chưa kết nối được, schema migration chưa xong hoặc ứng dụng đang draining.

| Tín hiệu | Mục đích | Hành vi kỳ vọng |
|---|---|---|
| **Liveness** | JVM/process còn hoạt động đủ để không bị restart liên tục? | Không đánh fail chỉ vì DB chậm trong vài giây nếu làm restart storm |
| **Startup** | WAR/context đã hoàn tất quá trình initialization chưa? | Cho cold start/JSP/framework có thời gian hợp lý |
| **Readiness** | Có nên định tuyến **request mới** vào node? | Trả 503 khi draining, chưa khởi tạo xong hoặc không đáp ứng contract |
| **In-flight count** | Bao nhiêu requests đang xử lý? | Giảm dần trong grace period, không chỉ dựa vào readiness |
| **Session compatibility gate** | Node/version có đọc được data hiện còn trong store? | Không đánh ready nếu contract session không được đáp ứng |

### Servlet readiness sử dụng cờ có owner rõ ràng

~~~java
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.util.concurrent.atomic.AtomicBoolean;

@WebServlet("/internal/ready")
public final class ReadinessServlet extends HttpServlet {
    @Override
    protected void doGet(HttpServletRequest req,
                         HttpServletResponse resp) throws IOException {
        Object value = getServletContext().getAttribute("trafficReady");
        boolean ready = value instanceof AtomicBoolean gate && gate.get();

        resp.setStatus(ready ? 200 : 503);
        resp.setContentType("text/plain; charset=UTF-8");
        resp.getWriter().write(ready ? "ready" : "draining-or-not-ready");
    }
}
~~~

Đây là **một phần** của readiness implementation. Một startup/lifecycle coordinator của ứng dụng cần tạo `AtomicBoolean(false)` dưới khóa `trafficReady`, đặt thành `true` **sau khi** dependencies và session reader đã sẵn sàng, và chuyển về `false` **trước** drain. Không expose endpoint công khai cho bất kỳ ai đổi cờ này. Trong hệ thống dùng Spring Boot Actuator/Kubernetes, có thể ưu tiên readiness mechanism đã được framework quản lý.

Không đồng bộ readiness trực tiếp theo một phép check DB quá nặng mỗi request/health poll; dùng kết quả health cache có deadline, phân biệt dependency critical/degraded và thiết kế alert riêng.

### Readiness không tự đợi session cũ hết hạn

Readiness false làm LB dừng chọn node cho request mới **theo policy sau khi trạng thái lan truyền**, nhưng:

- Các connections/request đang chạy có thể còn được xử lý.
- Sticky LB có thể vẫn route một số existing sessions/requests tùy drain semantics.
- Các sessions ở shared store không bị xóa và vẫn có thể do phiên bản khác đọc.
- WebSocket/streaming có thể sống lâu hơn grace period.
- Sau khi R2 sẵn sàng, client dùng session cũ vẫn có thể được route sang R2.

Vì vậy, rollout plan phải có **cả drain contract và session schema contract**.

## 17. Trình tự rolling deployment an toàn có kiểm chứng

Một quy trình có thể kiểm tra:

~~~mermaid
sequenceDiagram
    participant Ops as Release controller
    participant LB as Load balancer
    participant A as Tomcat A - R1
    participant B as Tomcat B - R2
    participant S as Session store / DB
    participant U as Clients

    Ops->>S: Xác minh expanded schema, session version support
    Ops->>B: Deploy R2, không vào traffic ngay
    B->>S: Check store, reader v1/v2, auth keys
    B-->>Ops: Readiness PASS
    Ops->>LB: Cho R2 nhận canary traffic
    U->>LB: Request với session từ R1
    LB->>B: Canary/cohort route
    B->>S: Read v1, write compatible state
    B-->>U: Response
    Ops->>LB: Drain A/R1 có kiểm soát
    LB->>A: Hoàn tất in-flight theo policy
    Ops->>A: Stop sau grace period
    Ops->>LB: Tăng traffic R2
    Ops->>Ops: Theo dõi errors, session loss, rollback gate
~~~

Sơ đồ minh họa cơ chế tổng thể, không yêu cầu **R2 chỉ có một node** hoặc thực hiện canary và rolling cùng cách trong mọi tổ chức.

### Bước A — Preflight

1. Ghi lại Tomcat/JDK/WAR versions, artifact hash, config, database schema và session serializer.
2. Xác định R1 có thể đọc R2 state không, R2 có thể đọc R1 không; test automated trên artifact thực.
3. Xác định active sessions, TTL tối đa, session size, serialization failures và replication lag.
4. Xác định số nodes sẽ còn sau khi rút một node; chứng minh **N-1 capacity** cho peak RPS, DB pool và memory.
5. Xác định authentication keys, CSRF, cookie domain/path và SSO callback compatibility.
6. Đảm bảo migrations mở rộng schema đã được áp dụng, chưa drop fields mà R1 cần.
7. Chọn rõ phiên bản dùng để rollback và thời điểm bắt đầu **irreversible write** nếu có.

### Bước B — Deploy R2 ở trạng thái chưa nhận traffic

1. Dựng một backend mới hoặc rút một node R1 ra khỏi pool theo thiết kế.
2. Deploy R2 từ immutable artifact; không chép WAR từng phần trong khi Tomcat nhận requests.
3. Kiểm tra Context ready, JNDI/DB dependencies, session store connectivity, classpath và logs.
4. Chạy synthetic checks có **session v1 thật đã ẩn danh/giả lập** từ R1.
5. Xác minh auth/CSRF và server-generated redirect/cookie dưới đúng public hostname/TLS.
6. Đánh dấu readiness true chỉ sau khi các checks bắt buộc thành công.

### Bước C — Canary và mixed-version

1. Đưa một tỷ lệ/cohort nhỏ traffic vào R2, theo dõi session loss, login redirects, 4xx/5xx và rollback safety.
2. Kiểm tra traffic tới R1 vẫn đọc được state mà R2 đã ghi nếu rollback/failover đòi hỏi.
3. Theo dõi session deserialization exception và unknown schema/version counters.
4. Kiểm tra R2 không tạo side effects/DB schema mà R1 không thể xử lý.
5. Giảm/stop rollout ngay nếu xuất hiện mất phiên bất thường, CSRF failures, corrupt state hoặc unexpected migration rate.

### Bước D — Drain node R1 tiếp theo

1. Chuyển backend sang drain/weight=0 hoặc đặt readiness false theo cơ chế LB.
2. Chờ LB routing state/EndpointSlice cập nhật; không chỉ sleep một số giây cố định mà bỏ metrics.
3. Để in-flight requests có thời gian hoàn thành, xử lý streaming/WebSocket theo deadline.
4. Chuyển/hủy background consumers, scheduled jobs, leader lease an toàn.
5. Nếu dùng sticky + local-only session, thực hiện migration đã kiểm thử hoặc chấp nhận session loss/re-login theo SLA.
6. Dừng Tomcat đúng signal/lifecycle, không kill -9 trừ khi đã vượt deadline hoặc incident bắt buộc.

### Bước E — Kết thúc rollout

1. Lặp node-by-node, không cho quá nhiều backend mất readiness cùng lúc.
2. Sau khi mọi node chạy R2, vẫn giữ old session readers/writers cần thiết **qua session lifetime và rollback window**.
3. Không drop database columns hoặc xóa signing keys cũ ngay.
4. Xác minh RTO/RPO, performance và các trạng thái session thực tế; chỉ sau đó mới đóng change.
5. Lên kế hoạch **release contract** riêng để loại legacy readers/fields sau khi có bằng chứng không còn consumer cũ.

### Khi cần dừng hoặc rollback

Một rollback trigger nên cụ thể hơn “có lỗi”:

- Tỷ lệ session deserialization failure > ngưỡng đã đặt.
- Login success rate/403 CSRF thay đổi vượt SLO ở canary.
- Cart/draft state validation mismatch, revision conflict hoặc data loss.
- HTTP p99, 5xx, queue depth, GC/Metaspace xấu hơn baseline trong khoảng xác định.
- DB migration không còn backward compatible.
- Một node lỗi khiến remaining nodes không đủ capacity N-1.

**Không tự động rollback về R1** nếu R2 đã ghi dữ liệu mà R1 không đọc được: rollback binary có thể làm lỗi lan rộng. Khi ấy cần chuyển traffic tới R2 healthy/roll-forward, dừng writes không tương thích, hoặc thực hiện data migration/backfill được phê duyệt.

## 18. Rolling trong Kubernetes: probes, EndpointSlices và termination

Với Kubernetes, `Deployment` có `maxSurge` và `maxUnavailable` để kiểm soát số Pods mới/cũ cùng tồn tại. Ví dụ đoạn cấu hình minh họa:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: shop-tomcat
spec:
  replicas: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  template:
    metadata:
      labels:
        app: shop-tomcat
    spec:
      terminationGracePeriodSeconds: 90
      containers:
        - name: shop
          image: registry.example.test/shop/tomcat:r2
          ports:
            - name: http
              containerPort: 8080
          startupProbe:
            httpGet:
              path: /shop/internal/live
              port: http
            periodSeconds: 5
            failureThreshold: 30
          readinessProbe:
            httpGet:
              path: /shop/internal/ready
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 2
          livenessProbe:
            httpGet:
              path: /shop/internal/live
              port: http
            periodSeconds: 15
            timeoutSeconds: 2
~~~

**Chưa phải Deployment đầy đủ:** ví dụ không khai báo container resources, service account, securityContext, env/Secrets, volume, imagePullPolicy, Service/Ingress, PodDisruptionBudget hoặc cấu hình graceful stop. `registry.example.test` là hostname mẫu; `/shop/internal/live` phải được ứng dụng cung cấp. Cần bổ sung `resources.requests/limits` và security chính thức trước khi dùng thật.

Kubernetes đánh dấu các terminating Pod endpoints là `ready=false` trong EndpointSlice theo semantics hiện hành. Nhưng thay đổi routing không luôn xảy ra ngay ở mọi Ingress, gateway, connection pool hoặc client; một số kết nối cũ vẫn còn sống. `terminationGracePeriodSeconds` là giới hạn tổng cho shutdown hooks, không phải bảo đảm mọi request/WebSocket đã hoàn thành.

### Cần gì ngoài probe?

- Ứng dụng/Tomcat nhận SIGTERM, hoàn tất in-flight và cleanup resources với deadline.
- Nếu cần **drain trước khi kill**, orchestration nên có preStop hook hoặc coordinated rollout step phù hợp; chỉ `sleep 10` không tự đảm bảo session migration.
- `PodDisruptionBudget` giúp hạn chế voluntary disruptions nhưng **không** tạo extra capacity nếu cluster đã quá tải.
- `maxUnavailable=0` điều khiển rolling update availability của Deployment, không tự tính DB/session store headroom hay bảo đảm không có bất kỳ request 5xx nào.
- Autoscaler có thể scale-in pod đang giữ nhiều sessions/WebSockets; cần cùng lifecycle drain/reconnect như rolling deploy.
- Nếu session nằm ở pod-local heap/filesystem, việc thay Pod có thể làm session mất dù Kubernetes Service còn chạy bình thường.

### Không dùng readiness để kiểm tra mọi thay đổi cơ sở dữ liệu theo request

Readiness probe chạy đều đặn; nếu mỗi lần probe cố migrate schema hoặc thực hiện SQL scan nặng, nó làm tăng tải DB và có thể khiến nhiều Pods rơi vào trạng thái not-ready cùng lúc. Migration là bước riêng của release pipeline, readiness chỉ kiểm tra điều kiện tối thiểu và tín hiệu đã khởi tạo xong.

## 19. HAProxy: chuyển một server sang drain và quay lại

HAProxy Runtime API có state `ready`, `drain` và `maint`. Theo tài liệu:

| State | Nhận traffic thông thường? | Health checks? | Mục đích |
|---|---|---|---|
| `ready` | Có | Có | Phục vụ bình thường |
| `drain` | Loại khỏi phân phối traffic mới thông thường | Có | Cho phép drain/persistent traffic theo policy |
| `maint` | Không | Không | Bảo trì node |

Ví dụ **chỉ để học trong lab có HAProxy Runtime API socket được bảo vệ**:

~~~bash
# Giả định HAProxy được cấu hình một admin UNIX socket private.
# Không chạy trên production khi chưa có change/runbook phê duyệt.
echo "set server shop_backend/tomcat_a state drain" |
  sudo socat stdio /run/haproxy/admin.sock

# Khi node đã được redeploy và kiểm thử readiness thành công:
echo "set server shop_backend/tomcat_a state ready" |
  sudo socat stdio /run/haproxy/admin.sock
~~~

`shop_backend/tomcat_a` và socket path là **ví dụ**, phải khớp backend/server names thật. `drain` không có nghĩa mọi persistent sessions hoặc WebSockets sẽ bị cắt ngay; sticky/connection behavior tùy version/cookie policy. Trước khi stop cần quan sát connections và in-flight requests.

Quan trọng: Runtime API thay đổi **trong bộ nhớ của HAProxy**, không tự ghi vào file config. Sau HAProxy reload/restart, state có thể trở về theo config/operational policy. Vì vậy, release controller phải phối hợp trạng thái runtime với source-of-truth/config management và trạng thái readiness thực tế; không coi một câu lệnh drain là trạng thái bền vững qua mọi restart.

### Tránh duplicate request khi proxy retry

Một POST vào R1 có thể đã commit DB rồi connection tới LB bị đứt khi R1 bị drain/kill. Nếu LB retry POST sang R2 mà không có idempotency, người dùng có thể bị tạo hai đơn hàng.

Hãy thiết kế:

- Graceful drain không cắt vội request đang chạy.
- Timeout và deadline truyền qua LB/Servlet/DB phù hợp.
- `Idempotency-Key` cho các nghiệp vụ tạo side effects; deduplication **trong authoritative store** với unique constraint/transaction.
- Không tự động retry request non-idempotent mà không có business contract rõ ràng.
- Tracing request ID/correlation ID để truy vết cả R1 và R2, không log session token.

## 20. WebSocket/SSE và công việc chạy nền khi chuyển phiên bản

WebSocket connection gắn với **một socket tới một node**. LB không thể chuyển một WebSocket đang mở từ R1 sang R2 mà giữ nguyên trạng thái TCP/WebSocket. Khi drain, client cần:

1. Nhận close có ý nghĩa nếu vẫn còn đường truyền; trong crash thì phát hiện disconnect/timeout.
2. Reconnect với exponential backoff và jitter.
3. Re-authenticate, subscribe lại và kiểm tra quyền.
4. Resume events qua sequence/ACK/replay hoặc nhận snapshot mới.
5. Hỗ trợ thay đổi schema message từ R1 sang R2 trong cùng mixed window.

SSE cũng là một response streaming kéo dài, cần deadline/drain/resume theo event ID nếu dữ liệu quan trọng. Rolling session state không tự bảo toàn socket, in-flight stream hoặc server-side subscription registry.

### Scheduled jobs và consumers

Khi R1/R2 cùng chạy, một scheduled job có thể được thực thi **hai lần** nếu cả hai WAR cùng có scheduler. Những job đọc/ghi database schema mới và cũ có thể xung đột. Nên chọn ownership rõ ràng:

- Leader election/lease có fencing token hoặc job scheduler có cluster coordination.
- Consumer group/partition ownership đối với message broker.
- Transactional outbox và idempotent handlers cho sự kiện quan trọng.
- Drain/handover của job trước khi node stop; không để R1 tiếp tục job cũ sau khi R2 đã bắt đầu.
- Kiểm thử retry/failover khi job commit xong nhưng ack chưa gửi.

Không dùng `static boolean isLeader` trong một WAR để điều phối leader giữa nhiều JVM. Một biến static chỉ sống trong process/classloader của nó.

## 21. Observability riêng cho mixed-version session rollout

Để phát hiện lỗi session compatibility, chỉ số CPU/GC và HTTP 5xx là **chưa đủ**. Một R2 có thể mất giỏ hàng nhưng vẫn trả HTTP 200 hoặc tạo session mới lặng lẽ. Cần có metrics ở tầng **session reader/writer và nghiệp vụ**.

| Nhóm | Metric hoặc event cần đo | Ý nghĩa |
|---|---|---|
| Node/release | Live backends theo `release`, readiness transitions, drain state | Cửa sổ R1/R2 cùng phục vụ thực tế |
| Session lifecycle | Active/created/expired/rejected sessions, invalidations | Có session churn/loss khi chuyển node? |
| Serialization | Deserialization/serialization failures theo exception class | Class/UID/format mismatch |
| Session schema | Reads/writes theo `schema_version`, unknown version count | R1/R2 đang đọc/ghi những format nào? |
| Migration | Legacy-to-current migrations thành công/thất bại, migration lag | Khi nào có thể contract? |
| Concurrency | Revision conflicts, CAS retries, stale-write rejections | Có lost-update risk khi hai phiên bản ghi? |
| Authentication | Login success, forced re-login, CSRF 403, token verification failures | Có gây mất phiên hoặc hở bảo mật? |
| Business continuity | Cart validation mismatch, draft recovery, duplicate order count | Người dùng mất/sai dữ liệu không? |
| Replication/store | Replication errors, pending bytes, store latency, expirations | Backup có nhận state trước failover? |
| LB/Kubernetes | Healthy backend count, traffic per version, terminating endpoints | Routing/drain có đúng kế hoạch? |
| JVM/Tomcat | Heap, GC pauses, threadsBusy, request latency p95/p99 | Version mới có ảnh hưởng capacity? |

### Đặt tên metric minh họa

~~~text
# Tên/tags minh họa cần instrumentation riêng, không phải metric mặc định Tomcat.
session_schema_reads_total{release="R2",schema="v1"} 1500
session_schema_reads_total{release="R2",schema="v2"}  400
session_deserialization_failures_total{release="R2",reason="InvalidClassException"} 3
session_revision_conflicts_total{release="R2"} 9
session_forced_relogins_total{release="R2"} 12
rolling_backend_ready{release="R1",node="tomcat-a"} 1
rolling_backend_ready{release="R2",node="tomcat-b"} 1
~~~

Không tạo metric label theo `JSESSIONID`, username, email, cart ID hoặc request ID. Đó là dữ liệu cá nhân/nhạy cảm và sẽ làm series cardinality lớn. Dùng labels ổn định như release, node, schema version, exception class chuẩn hóa, feature class hoặc outcome.

### Log diagnostic không chứa secrets

~~~json
{
  "timestamp_utc": "2026-11-28T09:07:10Z",
  "event": "session_schema_incompatible",
  "release": "R2",
  "node": "tomcat-b",
  "schema_seen": "v3",
  "schema_supported": ["v1", "v2"],
  "failure_class": "UnsupportedSessionSchema",
  "request_correlation_id": "req-example-0042"
}
~~~

Trong production, event phải được redact; không log raw serialized bytes, JSESSIONID, auth token, Principal object hoặc toàn bộ user attributes. Correlation ID chỉ có thể dùng để ghép log khi được sinh/validated ở trust boundary; không chấp nhận chuỗi tùy ý quá dài từ HTTP client.

### Có thêm guardrail về correctness

Một rollout có thể được coi là lỗi dù tất cả JVM healthy nếu:

- R2 session schema v1 reads thành công nhưng dữ liệu cart không đúng.
- R2 bắt đầu ghi schema v3 khi R1 chỉ hiểu tới v2.
- Session invalidations hoặc forced logins tăng đột biến.
- CSRF failures tại một phiên bản tăng trong khi phiên bản kia không tăng.
- Cùng business idempotency key xuất hiện hai transaction đã commit.

Hãy bổ sung **business invariants**, không chỉ HTTP status.

## 22. Ma trận kiểm thử tương thích qua hai phiên bản

Trước khi chạm production, phải chạy integration tests trên **artifact R1 thật và artifact R2 thật**, không chỉ unit test một class trong R2.

### Ma trận đọc/ghi cơ bản

| Writer | Reader | Dữ liệu thử | Kỳ vọng |
|---|---|---|---|
| R1 | R1 | Session schema v1 | Giữ nguyên baseline |
| R1 | R2 | Legacy session đã đăng nhập/giỏ hàng | Đọc, xử lý, không mất dữ liệu |
| R2 | R2 | New session/schema | Đọc/ghi đúng nghiệp vụ |
| R2 | R1 | State do R2 ghi trong mixed window | Đọc được nếu đã cam kết forward compatibility |
| R1 và R2 đồng thời | R1/R2 | Hai request cập nhật cùng cart | Không lost update, revision conflict có xử lý |
| R1 → R2 → R1 | R1 | Canary rồi rollback | Auth/cart/CSRF còn đúng |
| R2 → R1 → R2 | R2 | Failover qua lại | Không state corruption |
| R1 serialize | R2 deserialize | Invalid/missing/extra fields | Fallback an toàn hoặc reject có kiểm soát |

### Kịch bản lifecycle

1. Session tạo ở R1 trước deploy, còn hạn khi R2 ready.
2. Session được refresh liên tục khiến TTL trượt tới cuối rollout.
3. Session chỉ lưu ở heap A; A bị drain, B không có replica.
4. DeltaManager async replication đang pending khi A crash.
5. BackupManager backup node chưa nhận Context cùng version.
6. Session được persist tại shutdown/reload, sau đó chạy R2.
7. Session chứa một object không Serializable.
8. Session có Java class name giống nhưng UID/field khác.
9. R2 ghi unknown future schema, R1 đọc lại; kiểm tra không overwrite bằng default.
10. Session principal/authentication data không restore được dù cart còn.
11. Login session ID bị rotate đúng policy, cookie cũ bị vô hiệu hóa.
12. CSRF token/session repo từ R1 được R2 chấp nhận hợp lệ hoặc chuyển đổi có kiểm soát.
13. Rollback sau khi DB đã được expand nhưng chưa contract.
14. Rollback sau khi R2 đã ghi những giá trị enum/status mới.
15. Một replica bị network partition, split-brain/lost update test theo store contract.
16. Hơn một browser tab gửi requests cùng session.
17. Hai phiên bản đồng thời chạy scheduler/consumer.
18. Long-lived WebSocket/SSE được disconnect rồi reconnect tới release khác.
19. Pod bị SIGTERM trong khi POST đã commit nhưng response chưa gửi.
20. LB và session store gặp lỗi cùng thời điểm; đo RTO/RPO thực tế.

### Kết quả test phải ghi cả trạng thái nghiệp vụ

Một script chỉ assert `HTTP 200` là không đủ. Cần xác minh:

- User ID và tenant trong session trùng với thông tin auth đã kiểm tra.
- Cart ID còn hợp lệ, cart lines và quantities không bị mất/trùng.
- CSRF/roles không bị reset theo đường tắt làm bỏ qua bảo vệ.
- Session expiration/invalidation được phản ánh nhất quán.
- Revision tăng đúng và optimistic conflicts không overwrite âm thầm.
- Requests với idempotency key không tạo thêm transaction.
- Payload output và logs không chứa session secret.

## 23. Ví dụ thử phiên bằng HTTP qua hai backend trong lab

Ứng dụng thử nghiệm nên cung cấp các endpoint **chỉ cho staging/private network**, ví dụ:

| Endpoint lab | Hành vi |
|---|---|
| `POST /shop/test-session/cart` | Tạo/cập nhật giỏ hàng giả trong session |
| `GET /shop/test-session/cart` | Trả cart ID, revision, dữ liệu test đã lọc |
| `GET /shop/internal/release` | Trả release ID và node ID, không có secret |
| `GET /shop/internal/ready` | Trả 200/503 theo readiness |

Không tạo các endpoint test này trên production công khai. Tối ưu là để test chạy trên bản clone staging của WAR, với authentication và dữ liệu giả lập.

### Kiểm thử bằng cookie jar

~~~bash
# Chỉ dùng trên môi trường staging có DNS/TLS hợp lệ.
BASE="https://app-staging.example.test/shop"
COOKIE_FILE="/tmp/tomcat-rolling-cookies.txt"

# Gọi node R1 qua rule/canary cohort của LB đã được chuẩn bị.
curl --fail-with-body --show-error --silent \
  --cookie-jar "$COOKIE_FILE" \
  "$BASE/test-session/cart"

# Giữ cùng cookie sau khi đổi traffic rule để tới R2.
curl --fail-with-body --show-error --silent \
  --cookie "$COOKIE_FILE" \
  "$BASE/test-session/cart"
~~~

Ở trên giả định `GET` cho route đọc state; ví dụ không bao gồm `POST` update vì cần biết chính xác body, CSRF và authentication của ứng dụng staging. Khi muốn ép request tới R1/R2, phải dùng cohort routing/LB policy có kiểm soát; chỉ đổi Host header tùy tiện không bảo đảm chọn đúng backend.

Cookie jar có thể chứa token phiên thật, dù chỉ là staging. Không lưu cookie vào repo/CI artifact công khai; set quyền file phù hợp, xóa theo test cleanup và không in nguyên nội dung ra console logs.

### Thử ép lỗi ClassNotFoundException

Trong lab, tạo R2 lưu một optional session attribute thuộc class **chỉ tồn tại ở R2** và định tuyến session đến R1. Quan sát cách Manager/store xử lý khi deserialize. Kỳ vọng là test phát hiện lỗi, không phải làm production an toàn. Sau đó thay bằng representation phiên bản hóa/stable DTO và xác minh lỗi biến mất cùng với việc business state được bảo toàn.

**Không đưa payload Java serialized từ nguồn không đáng tin vào session store để “test” bằng cách trực tiếp deserialize bất kỳ byte stream nào.** Dùng test objects được tạo bởi WAR fixture trong mạng lab và bảo vệ store.

### Thử rollback

1. Chạy R1, tạo session v1 và ghi cart revision 10.
2. Deploy R2 canary, đọc cart revision 10.
3. R2 cập nhật cart revision 11 bằng format tương thích.
4. Rollback routing sang R1, đọc cart revision 11.
5. Nếu R1 không đọc được hoặc revision rơi về 10, contract **FAIL**.
6. Khi contract FAIL, sửa schema/dual-write/cohort design thay vì bỏ qua assert.

Phép thử này nên chạy tự động trong CI/staging khi code thay đổi serialized DTO, security context, session store serializer hoặc DB mapping; không đợi tới lúc failover production mới biết.

## 24. Troubleshooting theo lỗi và triệu chứng

| Triệu chứng/log | Nguyên nhân có thể | Điều cần kiểm tra |
|---|---|---|
| `InvalidClassException` | `serialVersionUID`/class serialization không tương thích | R1/R2 JAR hash, UID/field differences, classloader |
| `ClassNotFoundException` khi restore | Session chứa class chỉ có ở release khác | Session attributes, WAR/dependency runtime, package names |
| `StreamCorruptedException` hoặc deserialize fail | Bytes/format/store codec khác hoặc data bị hỏng | Serializer version, storage integrity, tracing an toàn |
| `ClassCastException` sau restore | Attribute đổi kiểu, app cast trực tiếp | Contract key → type và reader fallback |
| Null/0 sau deserialize, HTTP 200 | Field mới đọc từ session cũ có default | Validation/defaults, business invariants |
| Cart mất món khi request qua hai nodes | Lost update của shared store/replication | Revision/CAS, requests concurrent, dirty tracking |
| Login loop sau rollout | Principal/auth serialization, token keys, cookie path/scheme | Realm, persistAuth, security framework, proxy headers |
| POST 403 sau rollover | CSRF token/state repo khác version | CSRF session data, filter changes, SameSite |
| User bị logout khi A down | Sticky local session, không có replica | Manager, affinity, failover and RPO policy |
| Session tồn tại nhưng role sai | Auth schema semantic mismatch | Authorization ở service, migration/security audit |
| R2 healthy nhưng /cart 500 | R2 reader không hiểu stored session schema | Schema version metrics, stack trace |
| Rollback R1 gây lỗi nhiều hơn | R2 đã ghi format/DB schema mới | Stop writes, compatibility gate, choose roll-forward |
| Tomcat cluster membership khỏe, data không replicate | Session not distributable/non-Serializable hoặc dirty tracking | `<distributable/>`, Manager logs, ReplicationValve |
| Mixed nodes cùng tên app nhưng state transfer sai | DeltaManager homogeneous assumption bị vi phạm | Version/deploy topology và store choice |
| 502/503/504 đúng lúc drain | LB routing propagation, timeout, early process stop | In-flight, runtime drain state, readiness/EndpointSlice |
| p99 tăng mạnh ở node còn lại | N-1 capacity thiếu, DB pool bottleneck | Connector busy, CPU/GC, DB connections |
| WebSocket reconnect storm | Drain/kill quá nhanh, không jitter | Client retry policy, LB tunnel timeout |
| Deployment đã xong nhưng legacy schema còn nhiều | Sliding TTL, inactive sessions trong store | Session age, migration-on-read và retention |
| Auth/cookie vẫn hợp lệ sau logout | Token/session revocation không đồng bộ giữa nodes | Shared revocation state và expiry policy |
| Không còn log lỗi nhưng dữ liệu sai | Reader fallback trả default mà không audit | Contract tests, metric mismatch, state validation |

### Nguyên tắc xử lý lỗi serialized state

Nếu app gặp format/schema chưa hỗ trợ:

1. **Không ghi đè** key cũ bằng object rỗng chỉ để request tiếp tục trả 200.
2. Log event đã redact, tăng metric và gắn release/schema ID.
3. Tách trường hợp có thể tự migrate khỏi trường hợp phải yêu cầu re-login/restore.
4. Không chạy code deserialize không an toàn trên payload ngoài trust boundary.
5. Nếu state nghiệp vụ quan trọng, giữ bản gốc được bảo vệ và phục hồi từ authoritative store.
6. Dừng rollout khi lỗi vượt compatibility/SLO threshold.

Mất giỏ hàng hay thay đổi quyền truy cập âm thầm nguy hiểm hơn một lỗi có kiểm soát được cảnh báo. Với authentication/security mismatch, fail-closed và re-authentication an toàn thường đúng hơn tạo một authenticated state giả từ dữ liệu thiếu.

## 25. Bảo mật dữ liệu session và deserialization

Serialized session state có thể chứa user/tenant IDs, auth context, CSRF material, draft form data hoặc cart metadata. Dù lưu trong Tomcat cluster, Redis/JDBC hay file persistence, nó là **dữ liệu nhạy cảm**.

### Nguyên tắc vận hành

- Chỉ cluster members và session-store clients được ủy quyền mới có quyền đọc/ghi dữ liệu session.
- Bảo vệ replication channel/private network, TLS/VPN/IPsec khi threat model yêu cầu; không expose Tomcat Tribes listener, JMX, Manager hoặc session store công khai.
- Dùng authentication/authorization riêng cho exporter và automation, không cấp quyền deploy/admin chỉ để đọc metrics.
- Không lưu raw access tokens, password, private keys hoặc object session nguyên vẹn trong structured logs.
- Không phản chiếu session schema/deserialization exception đầy đủ về HTTP response cho client bên ngoài.
- Không cho client chỉ định tên Java class hay gửi Java serialized bytes để server deserialize tùy ý.
- Áp max payload size, validation, TTL, memory budget và per-tenant quota cho session state.
- Thực hiện session fixation protection, CSRF, authorization và cookie attributes đúng framework.
- Có TTL/rotation/revocation của signing keys và session cookies tương thích hai chiều trong rollout.
- Bảo vệ file `SESSIONS.ser`/`.hprof`/JFR/debug dump có thể chứa dữ liệu cá nhân hoặc secret.

Tomcat Manager có các filter như `sessionAttributeNameFilter` và `sessionAttributeValueClassNameFilter` để giới hạn những attributes/class names được phép serialize/restore trong các cơ chế liên quan. Chúng cần được cấu hình/test cẩn thận, nhưng **không thay thế việc chỉ deserialize dữ liệu từ nguồn đáng tin, kiểm soát object graph và cập nhật framework/JDK**. Một regex cho attribute class names không phải sandbox chống mọi lỗ hổng Java deserialization.

### Không để schema migration trở thành bypass authorization

Giả sử R1 lưu `role="VIEWER"`, còn R2 thêm `isAdmin=true`. Nếu R2 coi field vắng mặt là `true` để “tương thích”, một session legacy có thể có quyền cao hơn ý định ban đầu. Mọi default của security fields phải theo nguyên tắc **fail closed/least privilege**; quyền cuối cùng lấy từ hệ thống identity/authorization đáng tin khi cần, không suy diễn từ một Boolean mới trong session.

Không chuyển user identity giữa tenants hoặc cấp quyền dựa vào việc serialized object có thể deserialize. Validation sau migration quan trọng như việc đọc bytes thành công.

## 26. Quyết định rollback hay roll-forward khi đã có dữ liệu phiên bản mới

Một release plan cần xác định **data rollback boundary**: thời điểm R2 được phép bắt đầu ghi state mà R1 không còn hiểu. Nếu chưa kiểm tra chính xác ranh giới này, automation không thể an toàn chỉ dựa trên số lượng 5xx.

| Tình trạng | Lựa chọn ưu tiên để đánh giá | Lưu ý |
|---|---|---|
| R2 mới deploy, chưa ghi format mới | Rollback routing/binary về R1 | Vẫn kiểm tra auth/cookie và DB changes |
| R2 ghi state mới nhưng R1 đã hỗ trợ đọc | Rollback có thể khả thi | Test cả session và schema DB dưới tải |
| R2 ghi state mới, R1 không đọc được | Stop incompatible writes, roll-forward hotfix hoặc migration có kiểm soát | Blind rollback có thể khiến nhiều user lỗi |
| Dữ liệu session chỉ local và node cũ mất | Re-login/restore từ authoritative store | Không hứa phục hồi state không có bản sao |
| Session store corrupt hoặc compromise | Cô lập store/credentials, forensic, restore sạch | Không tự deserialize/rehydrate dữ liệu đáng ngờ |
| DB schema đã drop fields R1 cần | Forward-fix/migration hoặc restore theo quy trình DB | Đổi image R1 không tự tái tạo dữ liệu cũ |
| Chỉ canary R2 lỗi, cohort R1 không ảnh hưởng | Freeze canary, giữ R1 pool healthy | Kiểm tra shared state đã bị R2 ghi chưa |

### Runbook xử lý incident

1. **Ngừng tăng tỷ lệ rollout.** Giữ số node healthy đủ capacity N-1; không restart toàn cluster.
2. Xác định lỗi ở node nào, bản WAR nào, session schema nào, serializer/store nào.
3. Dùng metrics và logs đã redact để ước lượng số sessions bị tác động và window từ khi R2 bắt đầu ghi.
4. Xác minh R1 có còn đọc R2 state được không bằng canary test **trên dữ liệu đã ẩn danh hoặc fixture**, không giả định.
5. Nếu state không tương thích, tạm ngăn writes không hợp lệ hoặc isolate canary cohort theo runbook; bảo toàn bản sao session store có quyền hạn phù hợp.
6. Giữ critical business state trong authoritative database, tránh dùng session object lỗi để tự suy ra đơn hàng đã thành công.
7. Quyết định rollback/roll-forward/migration dựa trên matrix và data-loss policy, có người phê duyệt.
8. Giữ/thu hồi signing keys đúng kế hoạch; không vô hiệu hóa mọi phiên trừ khi bảo mật yêu cầu.
9. Phát hành fix trên một node canary, test login/CSRF/cart/concurrent updates/failover rồi mới mở traffic.
10. Theo dõi forced re-logins, session schema failures, cart revision, business errors và p99 tới khi ổn định.
11. Sau incident, làm postmortem về data compatibility gate, migration tests, metrics và rollback safety.

**Không chạy code migrate/deserialize trực tiếp trên session store production để “thử sửa một bản ghi”** nếu chưa có backup, validation và change control. Migration có thể tạo hàng triệu session writes, gây cache eviction, network spike hoặc mất expiration metadata.

## 27. Checklist trước khi phát hành rolling deployment

- [ ] Đã xác định ứng dụng dùng server-side `HttpSession`, stateless cookies hay framework session store.
- [ ] Có inventory session attributes và các Java classes/serializers liên quan.
- [ ] Biết session Manager thực tế: StandardManager, DeltaManager, BackupManager, PersistentManager hay external store.
- [ ] Hiểu `StandardManager.pathname` mặc định trong Tomcat đang dùng; không mặc định session persist khi restart.
- [ ] Có hợp đồng R2 đọc R1 state và, nếu cần rollback, R1 đọc được state R2 ghi.
- [ ] `serialVersionUID`/class name/field types được kiểm thử nhưng không thay thế semantic compatibility test.
- [ ] Không lưu Connection, EntityManager, proxy hoặc graph phức tạp không cần thiết trong session.
- [ ] Session state quan trọng có authoritative store, chỉ giữ ID/DTO nhỏ trong HttpSession.
- [ ] Có schema version, validation, fallback, unknown schema policy và revision/CAS cho external session store.
- [ ] Đã xử lý lost updates khi hai tabs hoặc hai versions cùng ghi session.
- [ ] Thay đổi schema dùng expand → migrate → contract, có metric migration progress.
- [ ] Database schema cho phép R1/R2 cùng chạy, chưa xóa cột/enum trước rollback window.
- [ ] TTL/sliding expiration và backup retention được tính trước khi xóa legacy reader.
- [ ] Authentication Principal, SSO, CSRF và cookie attributes được thử qua mixed nodes.
- [ ] Signing/encryption keys và token validation hỗ trợ rollover có kiểm soát.
- [ ] Không đổi session/security semantics bằng default mở quyền hoặc bỏ kiểm tra CSRF.
- [ ] Tomcat 9→10.1→11 migration đã đọc tài liệu version-specific và có test javax/jakarta.
- [ ] Nếu dùng Tomcat cluster, đã đánh giá DeltaManager homogeneous requirements và chọn topology phù hợp.
- [ ] Nếu dùng BackupManager, test node backup có đúng WAR và deserialize được data.
- [ ] Cluster channels/membership và session store có network security, không mở Internet.
- [ ] Có session serialization/replication failure metrics và logs đã redact.
- [ ] LB sticky/cohort routing có test failover và không trộn version ngoài ý định.
- [ ] Có capacity N-1 cho Servlet threads, JVM heap, DB pool và session store throughput.
- [ ] Readiness chỉ bật khi R2 hiểu session schema đã tồn tại và dependencies thiết yếu sẵn sàng.
- [ ] Drain được điều phối, không giết process trước khi in-flight requests hoàn tất theo deadline.
- [ ] WebSocket/SSE clients có reconnect/resume; background consumers và jobs có handover.
- [ ] POST quan trọng có idempotency và không bị proxy retry mù khi request đã commit.
- [ ] Kubernetes maxSurge/maxUnavailable, probes, Pod termination và PDB phù hợp topology.
- [ ] HAProxy Runtime API hoặc LB management changes có audit, quyền hạn và persistence policy.
- [ ] Canary dashboards tách theo R1/R2, metrics có session schema và business correctness.
- [ ] Test R1→R2, R2→R1, concurrent edits, crash, restart, redeploy và rollback đã PASS.
- [ ] Có nguyên tắc rollback vs roll-forward khi R2 đã ghi state mà R1 không đọc được.
- [ ] Deployment plan có rollback artifact, migration rollback gate, owners và on-call runbook.
- [ ] Sau rollout, vẫn giữ legacy support tới khi session/rollback lifetime thực sự kết thúc.

## Kết luận

Rolling deployment Tomcat không chỉ là thay từng WAR hay Pod và đợi LB health check trả `200`. Khi ứng dụng giữ `HttpSession`, sự thay đổi phiên bản diễn ra trên **dữ liệu sống**: phiên bản mới cần đọc được session cũ, phiên bản cũ có thể phải đọc dữ liệu mới sau failover/rollback, đồng thời cả hai có thể ghi vào một store và tranh chấp cập nhật. Java Serialization, `serialVersionUID`, Tomcat clustering và sticky sessions đều **không tự bảo đảm tương thích ngữ nghĩa hoặc consistency**.

Thiết kế tin cậy bắt đầu từ session contract nhỏ và ổn định, state quan trọng nằm trong authoritative store, schema evolution có phiên bản, tests hai chiều và nguyên tắc expand → migrate → contract. Về vận hành, cần readiness/drain, capacity N-1, canary/cohort affinity, graceful shutdown, metrics cho session schema/errors và ranh giới rollback dựa trên **data** chứ không chỉ binary. Khi có bằng chứng qua mixed-version/failover/rollback tests, tổ chức mới có cơ sở thực tế để tuyên bố giảm downtime mà vẫn giữ đúng phiên, quyền truy cập và giao dịch người dùng.

## Tài liệu tham khảo

- [Apache Tomcat 11 — Clustering/Session Replication How-To](https://tomcat.apache.org/tomcat-11.0-doc/cluster-howto.html)
- [Apache Tomcat 11 — ClusterManager Component](https://tomcat.apache.org/tomcat-11.0-doc/config/cluster-manager.html)
- [Apache Tomcat 11 — Manager Component, persistence và session filters](https://tomcat.apache.org/tomcat-11.0-doc/config/manager.html)
- [Apache Tomcat 11 — Cluster Component](https://tomcat.apache.org/tomcat-11.0-doc/config/cluster.html)
- [Apache Tomcat 11 — Engine jvmRoute](https://tomcat.apache.org/tomcat-11.0-doc/config/engine.html)
- [Apache Tomcat 11 — Security Considerations](https://tomcat.apache.org/tomcat-11.0-doc/security-howto.html)
- [Apache Tomcat — Migration Guide to Tomcat 11.0](https://tomcat.apache.org/migration-11.0.html)
- [Apache Tomcat — Migration Guide to Tomcat 10.1](https://tomcat.apache.org/migration-10.1.html)
- [Jakarta Servlet 6.1 Specification — Distributed Environments và Sessions](https://jakarta.ee/specifications/servlet/6.1/jakarta-servlet-spec-6.1.html)
- [Jakarta Servlet 6.1 — HttpSessionActivationListener](https://jakarta.ee/specifications/servlet/6.1/apidocs/jakarta.servlet/jakarta/servlet/http/HttpSessionActivationListener.html)
- [Java SE 17 — Object Serialization Specification, Versioning of Serializable Objects](https://docs.oracle.com/en/java/javase/17/docs/specs/serialization/version.html)
- [HAProxy Runtime API — set server state ready/drain/maint](https://www.haproxy.com/documentation/haproxy-runtime-api/reference/set-server/)
- [HAProxy Runtime API — In-memory changes](https://www.haproxy.com/documentation/haproxy-runtime-api/)
- [Kubernetes — Pod Termination Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-termination/)
- [Kubernetes — Deployment Rolling Updates](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/)
- [Kubernetes — Configure Startup, Readiness, and Liveness Probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/)
