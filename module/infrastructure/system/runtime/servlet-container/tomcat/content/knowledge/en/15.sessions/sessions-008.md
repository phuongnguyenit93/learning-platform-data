# Kích thước dữ liệu session và áp lực bộ nhớ

Một ứng dụng Java web có thể xử lý rất tốt vài trăm người dùng nhưng chậm dần, tăng thời gian Garbage Collection (GC) hoặc gặp `OutOfMemoryError: Java heap space` khi số người dùng đồng thời tăng. Đôi khi nguyên nhân không nằm ở thuật toán xử lý request hay connection pool: mỗi phiên HTTP (session) đang giữ hàng chục, hàng trăm kilobyte hoặc cả megabyte dữ liệu trong bộ nhớ JVM. Khi nhân kích thước ấy với hàng nghìn session, chi phí có thể vượt xa phần heap dành cho nghiệp vụ.

Apache Tomcat quản lý session qua đối tượng `Manager` gắn với một web application `Context`. Với `StandardManager` mặc định, các session hoạt động được quản lý trong bộ nhớ; mỗi session có thể tham chiếu tới một mạng lưới object do ứng dụng đặt vào `HttpSession`. Việc session còn tồn tại làm các object này có thể tiếp tục được JVM giữ lại, kể cả khi request đã kết thúc. Vì vậy, tối ưu bộ nhớ session là bài toán gồm **số lượng session**, **kích thước object graph**, **thời gian sống**, **cách phân phối/khôi phục session** và **hành vi truy cập thực tế**.

Bài học tập trung vào cách ước lượng dung lượng, đo và giới hạn áp lực bộ nhớ, tránh lưu sai dữ liệu vào session, lựa chọn cơ chế persistence/replication của Tomcat và xử lý sự cố production. Các cấu hình được minh họa theo Apache Tomcat 11 và Jakarta Servlet 6.1; khi vận hành Tomcat 9 hoặc 10.1, hãy đối chiếu tài liệu đúng nhánh.

## 1. Session thực sự lưu ở đâu?

Client thường chỉ giữ một **session identifier** qua cookie như `JSESSIONID`. Cookie không tự mang toàn bộ Map, giỏ hàng, dữ liệu người dùng hay Java object nằm trong `HttpSession`. Với session phía máy chủ, Tomcat dùng session ID để tìm trạng thái tương ứng trong `Manager` của Context.

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant T as Tomcat Connector
    participant M as Session Manager
    participant S as Servlet

    B->>T: GET /shop/cart + JSESSIONID
    T->>M: Tìm session theo ID
    M-->>T: Session và các attribute
    T->>S: Xử lý request
    S->>S: Đọc/ghi session attributes
    S-->>T: HTTP response
    T-->>B: Response (có thể cập nhật cookie)
~~~

Nếu một request cần tạo session, code thường dùng:

~~~java
HttpSession session = request.getSession();
session.setAttribute("cart", cart);
~~~

Nếu chỉ cần **đọc session đã có** mà không muốn tạo thêm, nên dùng:

~~~java
HttpSession session = request.getSession(false);
if (session != null) {
    Object cart = session.getAttribute("cart");
    // Xử lý khi client thực sự có session.
}
~~~

Việc vô tình gọi `getSession()` ở một Filter, JSP hoặc endpoint truy cập thường xuyên có thể làm phát sinh rất nhiều session không cần thiết. Không phải request nào cũng cần state phía server.

### Một session gồm những gì?

Tomcat không chỉ giữ Map attribute:

- Session ID và metadata thời gian tạo, lần truy cập trước, thời gian hết hạn.
- Cấu trúc quản lý session của container và các tham chiếu nội bộ.
- Tên attribute cùng những object mà ứng dụng đưa vào session.
- Những object được tham chiếu gián tiếp bởi attribute, ví dụ List, Map, String, ảnh, DTO và cache.
- Trong một số cơ chế đặc biệt: dữ liệu phục vụ authentication, serialization, replication hoặc persistence.

Một session rỗng vẫn có overhead; một session chứa vài attribute có thể giữ object graph lớn gấp hàng trăm lần overhead này. Để tối ưu, không nên chỉ đếm số key từ `getAttributeNames()`.

## 2. Sự khác nhau giữa kích thước object và retained heap

Java quản lý bộ nhớ theo object graph. Kích thước một giá trị session không đơn thuần bằng dung lượng của chuỗi được hiển thị hoặc kích thước JSON tương ứng.

Ví dụ:

~~~text
HttpSession
  └── "checkout" -> CheckoutState
                     ├── user -> UserProfile
                     │          ├── preferences -> Map
                     │          └── avatarBytes -> byte[262144]
                     ├── cart -> ArrayList<CartItem>
                     │          └── 150 CartItem objects
                     └── recommendations -> List<Product>
                                                  └── 500 Product objects
~~~

Giữ một tham chiếu `CheckoutState` có thể khiến cả cây dữ liệu được giữ lại. Một `byte[]` 256 KiB đã lớn hơn nhiều so với vài String định danh; List và Map còn có object/header, capacity và reference overhead.

### Shallow size, graph size và retained size

| Khái niệm | Mô tả | Dùng để làm gì? |
|---|---|---|
| Shallow size | Bộ nhớ trực tiếp của một object, không cộng mọi object được nó tham chiếu | Xem overhead của class/object |
| Reachable graph size | Tổng object có thể đi tới từ một gốc tham chiếu; có thể chứa các object được chia sẻ | Xem session có thể tham chiếu tới những gì |
| Retained size | Lượng heap có thể được giải phóng nếu object/gốc được loại bỏ, theo quan hệ dominator trong heap dump | Đánh giá tác động giữ bộ nhớ của session hoặc Manager |
| Serialized size | Số byte sau serialization theo một định dạng cụ thể | Ước lượng dữ liệu truyền replication hoặc ghi store |

**Serialized size không phải heap size.** Một object graph 150 KiB trong Java có thể serialize nhỏ hơn hoặc lớn hơn đáng kể vì định dạng, object header, compression, string representation và reference sharing khác nhau.

Ngoài ra, một object có thể được tham chiếu đồng thời từ session, cache dùng chung hoặc một static field. Xóa session khi đó chưa chắc giải phóng object vì còn root khác giữ lại. Muốn ước lượng **retained memory thực sự**, cần công cụ heap analysis và hiểu quan hệ giữ object.

## 3. Mô hình tính áp lực bộ nhớ session

Để lập kế hoạch capacity, có thể dùng xấp xỉ đầu tiên:

\[
M_{\text{sessions}} \approx N_{\text{active}} \times S_{\text{average}}
\]

Trong đó:

- `N_active` là số session đang được giữ bởi Manager trên node.
- `S_average` là lượng heap trung bình mà mỗi session khiến hệ thống giữ lại, bao gồm metadata và object graph thuộc session.
- `M_sessions` là tổng heap ước lượng dùng cho session.

Đây là **mô hình capacity planning**, không phải cách đo chính xác toàn bộ heap. Trường hợp object chia sẻ và nhiều root tham chiếu làm cho phép cộng đơn giản có thể sai lệch. Với cluster, cần tính thêm những bản sao trên các node khác.

### Ví dụ 1: Session nhỏ

Một node có 9.000 session hoạt động, trung bình mỗi session giữ lại 60 KiB:

\[
9{,}000 \times 60\ \text{KiB} = 540{,}000\ \text{KiB}
\approx 527\ \text{MiB}
\]

Gần 527 MiB chỉ dành cho session là lượng đáng kể trên một JVM có heap 2 GiB, đặc biệt khi còn request objects, framework cache, application cache, buffer và bộ nhớ dùng cho GC.

### Ví dụ 2: Tăng dữ liệu mà không tăng số session

Giữ nguyên 9.000 session nhưng thêm dữ liệu khiến trung bình mỗi session lên 240 KiB:

\[
9{,}000 \times 240\ \text{KiB} = 2{,}160{,}000\ \text{KiB}
\approx 2.06\ \text{GiB}
\]

Chỉ riêng dữ liệu session ước lượng đã vượt một heap 2 GiB. Tăng `-Xmx` có thể làm triệu chứng xuất hiện muộn hơn nhưng không giải quyết nguyên nhân: object graph quá lớn trên mỗi session.

### Phân bố quan trọng hơn một giá trị trung bình

Không nên chỉ thu thập average. Session phổ biến có thể giữ 10 KiB nhưng 1% session của người dùng đặc biệt lại giữ vài MiB. Nên quan sát cả:

- Median (p50) kích thước session.
- p90, p95 và p99.
- Session lớn nhất và các nhóm attribute tạo ra phần lớn dữ liệu.
- Số session mới mỗi giây, số session hết hạn mỗi giây.
- Số session theo từng web application và từng node.

Phân bố dài đuôi (long-tail) có thể gây memory spike bất ngờ khi một nhóm request thêm file, báo cáo hoặc danh sách sản phẩm lớn vào session.

## 4. Số session hoạt động phụ thuộc vòng đời và traffic

Session có thể tồn tại lâu hơn một request hàng nghìn lần. Ví dụ một request HTTP kết thúc sau 50 ms, nhưng session có idle timeout 30 phút. Trong khoảng thời gian ấy, Java object trong session vẫn có thể được giữ trong bộ nhớ dù client đã đóng tab.

Trong trạng thái ổn định, có thể ước lượng:

\[
N_{\text{active}} \approx \lambda_{\text{new sessions}} \times T_{\text{lifetime}}
\]

Trong đó `lambda` là tốc độ tạo session trung bình và `T_lifetime` là thời gian tồn tại trung bình của session. Đây là ứng dụng gần đúng của Little's Law; nó **không đồng nghĩa** lifetime của mọi session luôn bằng idle timeout, vì mỗi request có thể làm mới thời điểm truy cập.

Ví dụ tạo trung bình 5 session mới/giây, mỗi session tồn tại 30 phút:

~~~text
5 session/giây × 30 phút × 60 giây/phút = 9.000 session
~~~

Nếu ứng dụng tăng timeout từ 30 lên 120 phút, số session đang tồn tại có thể tăng đáng kể ngay cả khi traffic không đổi. Hành vi thực tế còn phụ thuộc tần suất user quay lại, login/logout và những request nào thực sự tham gia session.

### Một số nguồn làm session tăng bất thường

- Mỗi request từ bot hoặc health checker vô tình gọi `getSession()`.
- Endpoint public tạo session trước khi biết client có cần login không.
- Client không gửi lại cookie đúng nên request nào cũng tạo session mới.
- Cookie path/domain sai sau khi chuyển reverse proxy hoặc context path.
- Session timeout quá dài hoặc bị đặt bằng giá trị không dương.
- Ứng dụng không invalidate session lúc logout hoặc sau khi hoàn tất workflow.
- Sticky session ở proxy không ổn định khiến session phân bố lệch giữa các node.
- Một node nhận quá nhiều request/session do cân bằng tải thiếu đồng đều.

Trong cluster, “user đồng thời” khác với “session đang được giữ”. Một người có thể có nhiều session do nhiều trình duyệt, thiết bị, profile hoặc lỗi quản lý cookie.

## 5. Quản lý thời gian sống của session

Servlet cung cấp cơ chế timeout và invalidate:

~~~java
HttpSession session = request.getSession(false);
if (session != null) {
    session.setMaxInactiveInterval(900); // 900 giây = 15 phút.
}
~~~

`HttpSession.setMaxInactiveInterval(int)` nhận **giây**, trong khi `<session-timeout>` của `web.xml` và `ServletContext.setSessionTimeout(int)` dùng **phút**.

~~~xml
<session-config>
    <session-timeout>15</session-timeout>
</session-config>
~~~

Để kết thúc session khi logout:

~~~java
HttpSession session = request.getSession(false);
if (session != null) {
    session.invalidate();
}
~~~

Theo Jakarta Servlet, giá trị `setMaxInactiveInterval(0)` hoặc số âm có nghĩa session không hết hạn do không hoạt động. Đây là lựa chọn rất nguy hiểm nếu ứng dụng không có cơ chế dọn session khác, vì session có thể tích lũy mãi.

### Hết hạn không phải luôn giải phóng đúng từng giây

Tomcat có thể phát hiện session không còn hợp lệ khi request truy cập hoặc trong quá trình background processing của Manager. Do đó, vượt qua idle timeout không có nghĩa toàn bộ object được giải phóng tức thì đúng thời điểm trên đồng hồ.

Tomcat `StandardManager` có `processExpiresFrequency`, quy định sau bao nhiêu lần gọi background process thì Manager thực hiện vòng kiểm tra hết hạn; mặc định trong Tomcat 11 là `6`. Tốc độ gọi background process còn phụ thuộc Container. Không nên tự suy ra một tần suất dọn cố định chỉ từ thông số này.

Khi session không còn được Manager và các root khác giữ lại, object có thể được Garbage Collector thu hồi vào những chu kỳ GC sau; `invalidate()` cũng không bảo đảm JVM lập tức giảm heap-used đo tại thời điểm gọi.

### Cleanup attribute không còn cần thiết

Khi giỏ hàng đã checkout hoặc wizard hoàn tất, có thể xóa đúng attribute:

~~~java
HttpSession session = request.getSession(false);
if (session != null) {
    session.removeAttribute("checkoutDraft");
}
~~~

Lựa chọn xóa attribute hay invalidate toàn session phụ thuộc nghiệp vụ. Xóa tất cả session khi một bước kết thúc có thể vô tình làm mất login state; giữ nguyên mọi attribute sau khi hoàn tất lại gây giữ bộ nhớ không cần thiết.

## 6. Dữ liệu nào nên và không nên lưu trong session?

Một session lý tưởng chỉ chứa **trạng thái ngắn hạn, nhỏ, cần thiết** giữa các request.

| Dữ liệu | Nên lưu thế nào? | Lý do |
|---|---|---|
| User ID hoặc mã định danh phiên đăng nhập | Giá trị nhỏ, cần thiết, có kiểm soát | Tránh duplicate toàn bộ hồ sơ |
| CSRF token hoặc state xác thực ngắn hạn | Giá trị nhỏ với vòng đời rõ ràng | Phục vụ bảo mật |
| Current step của form nhiều bước | Mã step và key đến dữ liệu bên ngoài | Không nhân bản form lớn |
| Cart ID hoặc danh sách ID sản phẩm nhỏ | Có thể lưu ngắn hạn; cân nhắc database/cache khi lớn | Giới hạn object graph |
| Toàn bộ danh sách hàng nghìn sản phẩm | Không nên | Memory và replication cost cao |
| Ảnh/file upload dạng `byte[]` | Không nên | Dữ liệu nhị phân lớn, khó dự đoán |
| JPA Entity/Hibernate session | Không nên | Có thể kéo theo graph lazy relation và tài nguyên |
| JDBC Connection, ResultSet, stream | Không nên | Resource không serializable, gắn với request/connection |
| HttpServletRequest/HttpServletResponse | Không nên | Chỉ hợp lệ trong vòng đời request |
| Secret/password/token dài hạn | Tránh tối đa | Rủi ro lộ dữ liệu trong heap dump/replication |
| Kết quả query/báo cáo hàng MB | Đưa vào cache/store với TTL và quyền riêng | Tránh duplicate mỗi người dùng |

### Anti-pattern: lưu toàn bộ dữ liệu nghiệp vụ

~~~java
// KHÔNG NÊN: mỗi session giữ bản sao dữ liệu catalog lớn.
List<Product> products = productRepository.findAll();
request.getSession().setAttribute("allProducts", products);
~~~

Với 10.000 session, cùng một catalog có thể bị giữ thành nhiều object graph khác nhau. Nếu tất cả người dùng đọc cùng dữ liệu, nên có cache dùng chung với cơ chế giới hạn kích thước/TTL hoặc truy xuất theo page.

### Anti-pattern: lưu file upload vào session

~~~java
// KHÔNG NÊN: payload có thể lên vài MB hoặc hơn.
request.getSession().setAttribute("uploadedFile", uploadedBytes);
~~~

Thay bằng cách đưa file vào object storage hoặc vùng lưu trữ an toàn bên ngoài Tomcat, rồi chỉ lưu key hoặc upload token ngắn hạn. Phải giới hạn quyền truy cập, TTL, kích thước file và cleanup file lỗi.

### Anti-pattern: dùng session thay cho database

Nếu session chứa toàn bộ dữ liệu nghiệp vụ cần sống lâu, deployment có thể mất dữ liệu khi timeout, invalidate, shutdown hoặc failover. `HttpSession` không phải database có durability transaction và backup theo nghiệp vụ.

## 7. Thiết kế session nhỏ: chỉ giữ định danh và DTO tối thiểu

Thay vì lưu cả một graph `UserProfile` với mọi lịch sử mua hàng, recommendation, avatar và quyền, ta có thể giữ identifier cùng trạng thái tối thiểu:

~~~java
import java.io.Serializable;

public record SessionPrincipal(
        String userId,
        String selectedLocale
) implements Serializable {
    private static final long serialVersionUID = 1L;
}
~~~

Khi người dùng login thành công:

~~~java
HttpSession session = request.getSession(true);
session.setAttribute(
        "principal",
        new SessionPrincipal(user.id(), "vi-VN")
);
~~~

Khi request cần dữ liệu mới:

~~~java
HttpSession session = request.getSession(false);
if (session == null) {
    response.sendError(HttpServletResponse.SC_UNAUTHORIZED);
    return;
}

SessionPrincipal principal =
        (SessionPrincipal) session.getAttribute("principal");
if (principal == null) {
    response.sendError(HttpServletResponse.SC_UNAUTHORIZED);
    return;
}

UserProfile profile = userService.loadProfile(principal.userId());
// Chỉ dùng profile trong request, không tự động nhét vào session.
~~~

Ví dụ giả định `userService` và `UserProfile` do ứng dụng cung cấp. DTO implements `Serializable` chỉ minh họa khả năng tương thích với cơ chế session serialization; việc dùng một record nhỏ không tự đảm bảo an toàn xác thực hay bảo mật.

### Những đánh đổi cần cân nhắc

Lưu chỉ identifier có thể tạo thêm lượt đọc database/cache trên mỗi request. Không vì thế mà đưa toàn bộ dữ liệu ngược vào session. Thay vào đó:

- Dùng cache dùng chung có bounded size, TTL và eviction policy.
- Dùng batch request hoặc load theo nhu cầu.
- Chỉ giữ dữ liệu có kích thước ổn định, thật sự cần giữa các request.
- Dùng key để tham chiếu đến dữ liệu ngoài session.
- Đo chi phí query, cache hit rate và heap trước khi tối ưu.

Mục tiêu là chuyển từ **trạng thái nhân bản theo số session** sang **dữ liệu được quản lý có giới hạn**, đồng thời giữ hiệu năng và tính đúng đắn nghiệp vụ.

## 8. Một vấn đề khác: concurrency và thay đổi session attribute

Các request cùng session có thể chạy đồng thời. Chẳng hạn người dùng mở hai tab hoặc browser gửi AJAX song song. Container quản lý cấu trúc session nhưng **không tự làm mọi object ứng dụng đặt vào session trở nên thread-safe**.

Ví dụ:

~~~java
// Có race condition nếu nhiều request sửa cùng một ArrayList.
List<String> items =
        (List<String>) session.getAttribute("cartItems");
items.add(productId);
~~~

Ngoài race condition, cấu trúc Mutable List/Map có thể lớn dần nếu ứng dụng chỉ append, không có giới hạn số phần tử. Việc mutation in-place có thể khiến cơ chế replication dựa trên thay đổi attribute không quan sát được đúng những thay đổi cần truyền, tùy manager và cấu hình.

Nên:

- Áp đặt giới hạn số phần tử và tổng kích thước cart/history.
- Thiết kế object bất biến hoặc cập nhật có kiểm soát.
- Khi dùng cluster replication, hiểu cơ chế đánh dấu attribute thay đổi, `setAttribute()` và quy ước đồng bộ của manager.
- Với dữ liệu có tính cạnh tranh cao, cân nhắc đưa vào store có concurrency semantics rõ ràng.

Không khóa đồng bộ toàn bộ Servlet chỉ để bảo vệ session; điều đó có thể làm nghẽn request của mọi người dùng.

## 9. Manager mặc định của Tomcat và giới hạn session

Một `Context` có một `Manager` quản lý session của web application. Nếu không cấu hình riêng, Tomcat dùng `org.apache.catalina.session.StandardManager`. Tài liệu Tomcat 11 nêu hai điểm cần nhớ:

- Active sessions được StandardManager giữ trong bộ nhớ.
- `maxActiveSessions` mặc định là `-1` (không giới hạn số session được tạo).

Khai báo ví dụ trong Context descriptor do quản trị viên quản lý:

~~~xml
<Context>
    <Manager className="org.apache.catalina.session.StandardManager"
             maxActiveSessions="10000"
             processExpiresFrequency="6" />
</Context>
~~~

**10.000 chỉ là ví dụ**, không phải ngưỡng khuyến nghị chung. Trước khi đặt giới hạn, hãy đo số session peak, kích thước, tình trạng cân bằng tải, chi phí request và heap thực tế.

Khi đạt giới hạn, Tomcat sẽ từ chối **tạo session mới**; lệnh như `request.getSession()` có thể ném `IllegalStateException`. Những session đang tồn tại không tự bị xóa chỉ vì chạm trần. Giới hạn này không giải quyết trường hợp một session giữ object graph cực lớn và không bảo đảm JVM sẽ không OOM vì heap còn được dùng cho nhiều việc khác.

### Không lấy maxActiveSessions làm cơ chế duy nhất

Một chiến lược an toàn hơn cần đồng thời:

1. Hạn chế số session mới vô ích.
2. Giảm dung lượng giữ lại trong mỗi session.
3. Chọn timeout và chính sách logout hợp lý.
4. Định tuyến và phân phối tải đều.
5. Theo dõi ngưỡng cảnh báo trước khi vượt capacity.
6. Giới hạn/rate-limit ở proxy hoặc application layer khi traffic bất thường.
7. Chuẩn bị cách xử lý khi không tạo thêm session: response phù hợp, log và bảo vệ dịch vụ.

`maxActiveSessions` là guardrail, không thay thế kiến trúc session tốt.

## 10. Session persistence có loại bỏ áp lực bộ nhớ không?

Tomcat có hai cơ chế cần phân biệt:

### StandardManager và lưu session qua restart

`StandardManager` có thuộc tính `pathname` dùng để lưu session state qua restart khi được cấu hình cho phép. Trong Tomcat 11, mặc định của `pathname` là `null`, nên không mặc định có file lưu session qua restart chỉ vì sử dụng StandardManager.

Ví dụ:

~~~xml
<Context>
    <Manager className="org.apache.catalina.session.StandardManager"
             pathname="sessions.ser" />
</Context>
~~~

File tương đối được xử lý theo work directory của Context. Cấu hình này phục vụ khả năng lưu/khôi phục theo vòng đời ứng dụng, **không phải cơ chế liên tục chuyển session nhàn rỗi khỏi heap** khi ứng dụng đang chạy. Không dùng nó như một giải pháp tức thời cho heap pressure.

### PersistentManager và Store

`org.apache.catalina.session.PersistentManager` có thể chuyển các session đủ điều kiện ra persistent Store, chẳng hạn `FileStore` hoặc `DataSourceStore` trong Tomcat 11. Khi session sau đó được truy cập, manager có thể phải load lại từ store.

Những thuộc tính cần hiểu:

| Thuộc tính | Ý nghĩa tổng quát |
|---|---|
| `maxIdleSwap` | Số giây idle trước khi một session có thể được chuyển khỏi bộ nhớ |
| `minIdleSwap` | Mức idle tối thiểu cần xét khi swap dưới áp lực số session |
| `maxIdleBackup` | Số giây idle trước khi session đủ điều kiện ghi bản sao xuống store |
| `maxActiveSessions` | Giới hạn active sessions theo Manager |
| `saveOnRestart` | Điều khiển lưu session khi manager dừng |
| `Store` | Nơi lưu vật lý, ví dụ file hoặc database |

Với Tomcat 11, tài liệu Manager yêu cầu bật cơ chế session activity check thích hợp để PersistentManager hoạt động đúng. Cần đọc đầy đủ tài liệu và kiểm thử behavior khi request đồng thời trước khi đưa vào production.

**Swapping không làm dữ liệu biến mất**: bộ nhớ heap có thể giảm, nhưng chi phí chuyển sang disk/database I/O, serialization, latency và khả năng lỗi khi store không sẵn sàng. Không nên lựa chọn PersistentManager chỉ bằng cách đặt vài thuộc tính rồi bỏ qua capacity và monitoring của Store.

## 11. Session replication có thể nhân áp lực bộ nhớ

Trong môi trường nhiều node, Tomcat có thể dùng cluster manager:

- `DeltaManager`: replicate dữ liệu session tới **mọi** member trong cluster.
- `BackupManager`: replicate dữ liệu session tới **một** backup node tương ứng.

Theo tài liệu Tomcat, DeltaManager phù hợp cluster nhỏ; số node càng nhiều, overhead bộ nhớ và traffic replication càng đáng kể.

Ví dụ một node primary có 9.000 session, mỗi session 60 KiB, phần session ước lượng khoảng 527 MiB. Với cơ chế all-to-all, mỗi node tham gia có thể phải giữ một bản trạng thái cho nhiều session, khiến tổng bộ nhớ **toàn cluster** lớn hơn rất nhiều so với chỉ một bản trên primary. Chi phí serialization/network còn tăng mỗi khi session thay đổi.

~~~mermaid
flowchart LR
    A["Request thay đổi session"] --> B["Primary Tomcat"]
    B -->|"DeltaManager"| C["Replica Node 2"]
    B -->|"DeltaManager"| D["Replica Node 3"]
    B -->|"DeltaManager"| E["Replica Node N"]
    B -.->|"BackupManager: một backup"| F["Backup Node"]
~~~

Sơ đồ minh họa hai lựa chọn riêng biệt, không đề xuất bật cả hai manager cùng lúc.

### Serializable không đồng nghĩa với nhẹ

Khi cần replication hoặc persistence, session attributes phải đáp ứng yêu cầu serialization của cơ chế đang dùng; Tomcat clustering hướng dẫn các attribute phải triển khai `java.io.Serializable`. Nhưng một object Serializable có thể vẫn chứa hàng megabyte dữ liệu.

Ngoài heap, replication có chi phí:

- Byte được serialize và truyền trên mạng.
- CPU để serialize/deserialize.
- Buffer/queue tạm trong lúc gửi nhận.
- Heap được giữ trên node backup.
- Thời gian failover và đồng bộ nhất quán.

Đừng chuyển toàn bộ session thành Serializable rồi mặc định cơ chế cluster sẽ chịu tải tốt. Hãy benchmark với kích thước thực và tỷ lệ cập nhật attribute thực tế.

### Sticky session không loại bỏ nhu cầu thiết kế state

Load balancer có thể dùng sticky session để request của cùng người dùng thường về một node. Điều này giảm truy cập chéo node nhưng không bảo đảm dữ liệu session vẫn còn khi node lỗi. Nếu cần failover, vẫn phải thiết kế replication, persistence hoặc external session store.

External store có thể giảm giữ object trong heap của Tomcat nhưng đặt thêm áp lực lên network, cache/database, latency và cơ chế TTL. Cần mô hình hóa capacity của cả store, không chỉ của JVM.

## 12. Đo lường qua JMX và JVM

Tomcat expose các MBean để quan sát session Manager, ví dụ object name dạng:

~~~text
Catalina:type=Manager,host=localhost,context=/shop
~~~

Tên thực tế phụ thuộc Engine/Host/Context của hệ thống; hãy query danh sách MBean thay vì hardcode tất cả giá trị. Có thể dùng JConsole/JMC, exporter giám sát hoặc công cụ JMX khác.

Những thuộc tính Manager thường hữu ích:

| Chỉ số | Ý nghĩa |
|---|---|
| `activeSessions` | Số session hiện được Manager quản lý |
| `maxActive` | Giá trị peak active session từng ghi nhận |
| `maxActiveSessions` | Giới hạn tạo session đã cấu hình |
| `sessionCounter` | Tổng session đã tạo kể từ khi thống kê bắt đầu |
| `expiredSessions` | Số session đã hết hạn |
| `rejectedSessions` | Số lần tạo session bị từ chối do giới hạn |
| `sessionAverageAliveTime` | Thời gian sống trung bình của session đã hết hạn nếu manager expose |
| `sessionMaxAliveTime` | Thời gian sống dài nhất của session đã hết hạn nếu manager expose |

Không phải mọi Manager implementation hoặc phiên bản đều expose bộ thuộc tính giống nhau. Với cluster, activeSessions và cách tính có thể bao gồm session được replica giữ. Cần biết manager nào đang chạy trước khi dùng chỉ số để tính “số người dùng”.

### Kết hợp Manager metrics với JVM metrics

| Nhóm | Chỉ số cần theo dõi | Tín hiệu |
|---|---|---|
| Session | activeSessions, session creation/expiration | Tăng số session hoặc không dọn được |
| Heap | used/committed/max heap, old-generation usage | Heap bị chiếm giữ lâu |
| GC | pause time, frequency, allocation rate, promotion | Áp lực GC tăng |
| Thread/requests | busy threads, request latency, error rate | Tác động đến phục vụ client |
| Container | restart/OOM count, CPU, RSS | Rủi ro tiến trình hoặc pod bị kill |
| Persistence/cluster | Store latency, replication bytes, queue, failover | Chi phí chuyển từ heap sang IO/mạng |

Một mối tương quan cần tìm là **activeSessions tăng trong khi old-generation heap sau GC cũng tăng**, và heap không giảm theo tỷ lệ mong đợi khi session expire. Đây là tín hiệu tốt để điều tra nhưng chưa chứng minh root cause; cần phân tích object graph/retained paths.

### Giữ an toàn cho JMX

JMX có thể expose thao tác quản trị session và thông tin nhạy cảm. Không mở JMX remote không xác thực ra Internet. Với remote access, dùng TLS, authentication, network ACL, quyền tối thiểu và tài khoản giám sát riêng. Trên cùng máy, có thể dùng công cụ local với quyền hệ điều hành phù hợp.

## 13. Xem heap dump và đo session thật

Một cách chắc chắn hơn để hiểu session memory là phân tích heap dump bằng công cụ như Eclipse Memory Analyzer (MAT), JDK tooling hoặc Java Mission Control.

Ví dụ với JDK và quyền phù hợp:

~~~bash
jcmd <PID> GC.class_histogram
~~~

Class histogram cho biết số instance và shallow bytes theo class, hữu ích để tìm `byte[]`, `char[]`, `HashMap`, DTO, session class hoặc object bất thường. Nó **không** trực tiếp trả lời “mỗi session chiếm bao nhiêu heap” vì chưa thể hiện retained graph và đường tham chiếu.

Khi cần heap dump:

~~~bash
jcmd <PID> GC.heap_dump /secure-diagnostics/tomcat-heap.hprof
~~~

**Thận trọng:** lệnh có thể gây pause đáng kể, thực hiện GC và tạo file rất lớn. Chỉ chạy khi được phép, đủ disk, có phương án xử lý tác động trên production và nơi lưu có quyền bảo vệ phù hợp.

### Các bước phân tích trong MAT

1. Mở heap dump trong môi trường kiểm soát.
2. Xem histogram các class lớn như `byte[]`, String, List/Map, DTO.
3. Xem Dominator Tree để tìm nhóm object giữ phần lớn retained heap.
4. Truy vết tới Manager và các Session được giữ trong Map.
5. Mở rộng session attribute để tìm key và class gây dung lượng lớn.
6. Kiểm tra object bị chia sẻ bởi cache/static field, không gán mọi bộ nhớ cho session.
7. So sánh với heap dump ở thời điểm ít session hơn hoặc sau khi session expire.
8. Ghi nhận số session, p95/p99 size, class/root lớn nhất để lập backlog tối ưu.

Heap dump có thể chứa session ID, user profile, token, password hoặc dữ liệu cá nhân còn nằm trong RAM. Cần mã hóa lúc lưu/chuyển, giới hạn truy cập, xóa sau thời gian điều tra và không gửi dump qua kênh chat/ticket công khai.

### Đo bằng serialization chỉ là một phép đo phụ

Có thể serialize một session DTO trong test để ước lượng chi phí truyền qua cluster/store. Tuy nhiên, kết quả serialized bytes không thể được lấy làm heap footprint. Cách serialization cũng có thể fail nếu object không hỗ trợ, thay đổi giữa phiên bản class hoặc có rủi ro deserialize dữ liệu không tin cậy.

Nếu dùng session replication/persistence, có thể kết hợp **serialized bytes per session** và **heap retained bytes per session** để tối ưu cả mạng lẫn bộ nhớ.

## 14. Kế hoạch load test cho session

Để đánh giá bộ nhớ session, không chỉ gửi một lượng lớn request vô trạng thái. Bài test cần mô phỏng cách người dùng thật tạo, dùng và kết thúc session.

### Kịch bản gợi ý

1. Khởi động Tomcat với phiên bản và JVM flags giống staging/production.
2. Cho nhóm virtual users login, tạo session và giữ cookie ổn định.
3. Mô phỏng duyệt sản phẩm, thêm/xóa cart, sử dụng form nhiều bước.
4. Tạo nhóm user có session nhỏ, trung bình và lớn theo phân bố thực.
5. Tạo spike login hoặc traffic từ client không giữ cookie để kiểm tra số session phát sinh.
6. Cho một phần user logout, một phần không logout và đợi idle timeout.
7. Ghi nhận activeSessions, used heap sau GC, GC pauses, response latency.
8. Nếu dùng cluster, bật đúng replication/sticky-session và đo băng thông/backup heap.
9. So sánh kết quả với mục tiêu heap headroom và SLO.

### Các câu hỏi test phải trả lời

- Khi tăng gấp đôi activeSessions, heap sau GC tăng gần tuyến tính hay có điểm gãy?
- Sau khi user logout và session expire, heap có giảm tương ứng hay còn root khác giữ object?
- Có session nào giữ hàng MB do file upload, cache hoặc ORM entity không?
- Số session mới/giây có tăng khi cookie hoặc proxy mapping lỗi không?
- GC pause, CPU và p99 latency tăng như thế nào?
- Một node trong cluster có nhiều session hơn các node khác không?
- Khi giới hạn `maxActiveSessions` bị chạm, người dùng thấy response gì và hệ thống có cảnh báo không?

Nên chạy nhiều chu kỳ để quan sát cả **ổn định dài hạn**. Một thử nghiệm vài phút có thể bỏ sót memory leak, idle timeout chưa tới hạn và session accumulation.

## 15. Xử lý sự cố khi heap bị session chiếm

Một số triệu chứng dễ gặp:

| Triệu chứng | Nguyên nhân có thể | Hướng điều tra |
|---|---|---|
| Heap tăng cùng activeSessions | Mỗi session giữ dữ liệu đáng kể | Tính N × S, kiểm tra heap dump/MAT |
| Heap cao dù activeSessions thấp | Static cache, thread-local, object đã thoát khỏi session hoặc leak classloader | Dominator Tree và GC roots |
| Session không giảm dù user rời hệ thống | Timeout dài, session non-expiring, bot tạo nhiều session | web.xml, API timeout, Manager metrics |
| OOM khi nhiều người login | Lưu profile/permission graph lớn, session creation spike | Phân tích attribute, login code và cookie flow |
| OOM khi upload file | Đưa `byte[]` hoặc file vào session | Bỏ dữ liệu nhị phân khỏi session |
| GC pause tăng sau khi bật cluster | Replica session, serialize buffers và object churn | DeltaManager/BackupManager, bytes replicated và heap |
| Database chậm sau khi bật external session store | Store overload, round-trip per request, serialization cost | Store metrics, latency, caching và network |
| `IllegalStateException` khi tạo session | `maxActiveSessions` bị chạm | rejectedSessions và giới hạn Manager |
| Log khó đọc, không biết session nào lớn | Không có telemetry attribute size hoặc heap analysis | Lập phép đo an toàn theo lớp attribute |
| Heap dump chứa nhiều Principal/UserProfile | Object graph được giữ bởi session hoặc framework security | Kiểm tra scope principal và cách lưu state |
| Redeploy xong heap không giảm | Classloader cũ còn bị listener/thread/static giữ | Kiểm tra thread leak, JNDI/driver cleanup và root paths |

### Thứ tự ứng phó production

1. **Bảo vệ tính sẵn sàng:** giảm lưu lượng mới, rate-limit, cân bằng tải hoặc thêm node nếu phù hợp.
2. **Ghi nhận bằng chứng:** chụp metrics hiện tại, activeSessions, heap/GC, error rate và thời điểm thay đổi.
3. **Phân biệt leak với tăng tải hợp lệ:** so sánh session count và retained heap qua thời gian.
4. **Tìm nhóm session/attribute quá lớn:** xem heap dump hoặc instrumentation được kiểm soát.
5. **Giảm mức độ nghiêm trọng:** tạm rút timeout hợp lý, tránh tạo session vô ích, giới hạn workload nặng; đánh giá tác động tới user đang đăng nhập.
6. **Sửa gốc:** đổi object graph lớn thành ID/DTO, đưa dữ liệu ra store có quota/TTL, dọn attribute khi workflow kết thúc.
7. **Kiểm tra regression:** test memory sau GC, latency và session preservation/failover.

Không tùy tiện gọi invalidate mọi session đang hoạt động chỉ để hạ heap: người dùng sẽ bị đăng xuất và có thể mất trạng thái công việc. Không chỉ tăng `-Xmx` mà bỏ qua phân tích dữ liệu được giữ lại.

## 16. Ví dụ tính capacity cho một hệ thống đặt hàng

Giả sử một cửa hàng trực tuyến triển khai Tomcat 11 với một Context `/shop`. Đội vận hành ghi nhận:

| Đầu vào | Giá trị minh họa |
|---|---:|
| Heap tối đa của JVM | 4 GiB |
| Peak active sessions trên node | 12.000 |
| Trung bình heap giữ bởi một session | 45 KiB |
| p99 session footprint | 400 KiB |
| Chế độ session | StandardManager, không cluster |
| Idle timeout | 20 phút |

Theo mô hình trung bình:

\[
12{,}000 \times 45\ \text{KiB}
= 540{,}000\ \text{KiB}
\approx 527\ \text{MiB}
\]

Tổng ước lượng này chưa bao gồm mọi object và overhead ứng dụng; p99 cho thấy có session lớn cần kiểm tra. Giả sử một chức năng báo cáo vô tình thêm 300 KiB vào **mọi** session, phần heap bổ sung:

\[
12{,}000 \times 300\ \text{KiB}
= 3{,}600{,}000\ \text{KiB}
\approx 3.43\ \text{GiB}
\]

Heap 4 GiB có thể rơi vào tình trạng rất nguy hiểm vì request objects, thread stacks (ngoài heap), class metadata (ngoài heap), cache và GC còn cần nguồn lực.

Một phương án cải tiến là lưu `reportId` và metadata ngắn hạn trong session; nội dung báo cáo được lưu ở object storage hoặc cache có TTL và giới hạn dung lượng. Sau khi đổi thiết kế, đo lại retained heap/session, độ trễ truy xuất report và chi phí store để xác nhận tổng thể hệ thống tốt lên.

## 17. Checklist tối ưu bộ nhớ session

- [ ] Phân biệt rõ cookie `JSESSIONID` với object data nằm ở server.
- [ ] Ghi nhận `activeSessions`, `sessionCounter`, `expiredSessions`, `rejectedSessions` cho từng Context.
- [ ] Có baseline heap sau GC và GC pause ở tải bình thường và peak.
- [ ] Đã đo hoặc ước lượng kích thước session trung bình cùng p95/p99.
- [ ] Không lưu file upload, ảnh, binary payload hoặc danh sách lớn trong `HttpSession`.
- [ ] Không lưu `HttpServletRequest`, JDBC connection, ORM session hoặc resource gắn với request.
- [ ] Không vô tình tạo session ở endpoint public, health check hoặc Filter không cần state.
- [ ] Dùng `getSession(false)` cho luồng chỉ cần đọc state.
- [ ] Idle timeout được chọn theo nghiệp vụ và cân đối memory/security.
- [ ] Không dùng timeout 0/âm nếu không có yêu cầu rất rõ và cơ chế cleanup khác.
- [ ] Xóa attribute khi workflow kết thúc; invalidate session đúng lúc logout.
- [ ] Hiểu session concurrency và cơ chế change tracking khi replication.
- [ ] `maxActiveSessions` được cấu hình có chủ đích, có giám sát và hành vi từ chối rõ ràng.
- [ ] Không nhầm StandardManager persistence với swapping của PersistentManager.
- [ ] Nếu dùng DeltaManager/BackupManager, đã tính thêm bộ nhớ bản sao và network cost.
- [ ] Session attributes cần replication/persistence phù hợp serialization và versioning.
- [ ] Heap dump và JMX được bảo vệ vì có thể chứa dữ liệu nhạy cảm.
- [ ] Test load bao gồm login/logout, session timeout, traffic không giữ cookie và nhóm session lớn.
- [ ] Đã có runbook xử lý memory spike, GC pause và OOM.
- [ ] Không dùng session làm database lâu dài hoặc làm cache dữ liệu lớn không giới hạn.

## Kết luận

Áp lực bộ nhớ session không chỉ phụ thuộc số người dùng đang online. Nó là kết quả của **bao nhiêu session đang được giữ**, **mỗi session giữ những object nào**, **các object tồn tại bao lâu**, và **có bao nhiêu bản sao state trên các node hoặc store**. Trong Tomcat, `StandardManager` giữ session hoạt động trong bộ nhớ, còn cơ chế persistence/cluster có đánh đổi riêng về serialization, I/O, mạng và thời gian đáp ứng.

Cách bền vững để tối ưu là tạo session đúng lúc, giữ attribute nhỏ và có vòng đời rõ ràng, chuyển dữ liệu lớn sang nguồn lưu trữ được giới hạn, đo cả Manager metrics lẫn JVM retained heap, và kiểm thử dưới workload thật. Giới hạn `maxActiveSessions`, giảm timeout hoặc tăng `-Xmx` chỉ là các công cụ phụ trợ; chất lượng thiết kế session mới quyết định hệ thống có mở rộng ổn định hay không.

## Tài liệu tham khảo

- [Apache Tomcat 11 — The Manager Component](https://tomcat.apache.org/tomcat-11.0-doc/config/manager.html)
- [Apache Tomcat 11 — Monitoring and Managing Tomcat](https://tomcat.apache.org/tomcat-11.0-doc/monitoring.html)
- [Apache Tomcat 11 — Clustering/Session Replication How-To](https://tomcat.apache.org/tomcat-11.0-doc/cluster-howto.html)
- [Apache Tomcat 11 — ClusterManager Configuration](https://tomcat.apache.org/tomcat-11.0-doc/config/cluster-manager.html)
- [Apache Tomcat 11 — Security Considerations](https://tomcat.apache.org/tomcat-11.0-doc/security-howto.html)
- [Jakarta Servlet 6.1 — Specification](https://jakarta.ee/specifications/servlet/6.1/jakarta-servlet-spec-6.1.html)
- [Jakarta Servlet — HttpSession API](https://jakarta.ee/specifications/webprofile/11/apidocs/jakarta/servlet/http/HttpSession.html)
