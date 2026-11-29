# Yêu cầu distributable và dữ liệu có thể tuần tự hóa

Trong một hệ thống web Java chạy trên **Apache Tomcat**, chuyển từ một node sang hai hoặc nhiều node không đơn giản là đặt load balancer phía trước các WAR giống nhau. Ứng dụng có thể vẫn hoạt động trên từng node riêng lẻ nhưng người dùng bị mất giỏ hàng, phải đăng nhập lại hoặc nhận kết quả không nhất quán khi node đang giữ phiên HTTP gặp lỗi. Một trong những nguyên nhân cốt lõi là **trạng thái phiên chưa được thiết kế để phân phối (distributable)** hoặc **attributes của `HttpSession` không thể tuần tự hóa (serialize)** qua ranh giới JVM và phiên bản ứng dụng.

Jakarta Servlet có khai báo `<distributable/>` trong deployment descriptor để xác định web application được thiết kế cho môi trường có thể phân phối. Tuy nhiên, **khai báo này không tự tạo cluster, không tự bật replication và không bảo đảm failover không mất dữ liệu**. Tomcat còn cần cấu hình Manager/Cluster hoặc một giải pháp session store bên ngoài, quy tắc định tuyến, các node có ứng dụng tương thích và kiểm thử trong điều kiện lỗi thực tế.

Bài học tập trung vào mối liên hệ giữa `<distributable/>`, `HttpSession`, `java.io.Serializable`, các **đồ thị object**, Tomcat `DeltaManager`/`BackupManager`, sticky sessions, passivation/activation, Java serialization compatibility, rolling deployment và bảo mật dữ liệu phiên. Các ví dụ sử dụng Tomcat 10.1/Jakarta Servlet 6.0 và Java 17; với Tomcat 9 dùng `javax.servlet` thay `jakarta.servlet`. Chi tiết cấu hình cluster, yêu cầu Serializable và các lifecycle notifications cần đối chiếu tài liệu của **phiên bản Tomcat/Manager được triển khai**.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích ý nghĩa và giới hạn của `<distributable/>`.
2. Mô tả quan hệ giữa HTTP session, session manager, load balancer và các Tomcat nodes.
3. Phân biệt object implements `Serializable` với **toàn bộ đồ thị thuộc tính phiên có thể serialize thành công**.
4. Nhận biết các loại object không nên đặt trong session như JDBC Connection, InputStream, Thread, request/response và bean chứa service.
5. Thiết kế session DTO nhỏ, ổn định, độc lập tài nguyên runtime.
6. Hiểu vai trò `serialVersionUID`, tương thích schema và thay đổi class khi rolling deployment.
7. Phân biệt `DeltaManager`, `BackupManager`, sticky routing và external session store.
8. Giải thích những trường hợp replication không kịp, session bị stale, mất update hoặc không failover như kỳ vọng.
9. Áp dụng session lifecycle listeners, invalidation, expiry và security policy phù hợp.
10. Lập kế hoạch kiểm thử serialize, restart, node failure, version skew, concurrent requests, monitoring và bảo vệ production.

## 2. Bối cảnh: một ứng dụng đang chạy tốt trên một Tomcat node

Giả sử ứng dụng thương mại điện tử có WAR `shop.war` và một giỏ hàng lưu trong session:

```text
Browser
  Cookie: JSESSIONID=ABC...
        |
        v
     Tomcat A
     /shop.war
        |
        v
    HttpSession
      cartItems = [...]
```

Khi chỉ có một Tomcat, mọi request hợp lệ của cùng session thường đến cùng Manager của ứng dụng. Nếu không cấu hình lưu/persist session khi restart, phiên có thể mất khi tiến trình dừng, nhưng trong lúc node hoạt động người dùng ít nhận thấy vấn đề.

Khi mở rộng thành hai Tomcat nodes:

```mermaid
flowchart TB
    B["Browser<br/>JSESSIONID"]
    LB["Load balancer"]
    A["Tomcat A<br/>Session Manager A"]
    C["Tomcat B<br/>Session Manager B"]
    B --> LB
    LB --> A
    LB --> C
```

Nếu session chỉ tồn tại ở heap của A, request đến B có thể không tìm được trạng thái tương ứng. Ngay cả khi load balancer luôn gửi client về A, **A bị mất hoặc bị drain** vẫn có thể làm người dùng mất phiên. Vì vậy, cần tách rõ **routing continuity** và **state availability**.

## 3. Distributable là một hợp đồng của web application

Jakarta Servlet định nghĩa khả năng khai báo một ứng dụng có thể được triển khai trong môi trường phân phối. Trong `WEB-INF/web.xml`, phần tử:

```xml
<distributable/>
```

là tín hiệu rằng ứng dụng được thiết kế để container có thể phân phối xử lý giữa nhiều JVM theo yêu cầu của Servlet specification và container.

Điều đó đặt ra một số ràng buộc cho **session attributes** và việc sử dụng state. Đặc biệt, các object được lưu trong session phải tuân thủ mô hình phân phối mà container/Manager hỗ trợ; ứng dụng không được mặc định tham chiếu Java trong heap node A sẽ hiện diện nguyên vẹn ở node B.

Nhưng `<distributable/>` **không phải**:

- Công tắc tự khởi tạo Tomcat cluster.
- Bảo đảm mọi request của một session được xử lý trên mọi node mà không cần routing.
- Một phương pháp chuyển thread, JDBC Connection hoặc open socket giữa JVM.
- Cam kết consistency tuyến tính của mọi session attribute.
- Bằng chứng ứng dụng không có dữ liệu static/thread-local hoặc cache cục bộ.
- Giải pháp thay thế cho backup, disaster recovery hay durable persistence.

Hiểu đúng: đó là một **cam kết và điều kiện triển khai**, không phải bản thân giải pháp high availability.

## 4. Khai báo đúng trong deployment descriptor

Ví dụ `WEB-INF/web.xml` cho Tomcat 10.1/Jakarta Servlet 6.0:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<web-app
    xmlns="https://jakarta.ee/xml/ns/jakartaee"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
    xsi:schemaLocation="
      https://jakarta.ee/xml/ns/jakartaee
      https://jakarta.ee/xml/ns/jakartaee/web-app_6_0.xsd"
    version="6.0">

    <display-name>Shop web application</display-name>

    <distributable/>

    <session-config>
        <session-timeout>20</session-timeout>
        <cookie-config>
            <http-only>true</http-only>
            <secure>true</secure>
        </cookie-config>
    </session-config>

</web-app>
```

Ví dụ dành cho ứng dụng public qua HTTPS, nơi cookie Secure phù hợp; backend trực tiếp qua HTTP nội bộ cần bảo vệ đường mạng và hiểu cách TLS kết thúc ở reverse proxy. Cookie `Secure` làm trình duyệt chỉ gửi qua kết nối đáp ứng quy tắc bảo mật của browser, không làm lưu lượng Tomcat ↔ cluster được mã hóa.

Với Tomcat 9, dùng namespace/schema Servlet tương ứng thay vì sao chép nguyên descriptor Jakarta 6.0. Đừng sửa descriptor mà không xác nhận WAR packaging, tính năng Servlet và runtime target.

## 5. Ba thành phần khác nhau: declaration, replication, routing

| Thành phần | Câu hỏi nó giải quyết | Ai cấu hình? |
|---|---|---|
| `<distributable/>` | Ứng dụng tuyên bố có thể chạy trong môi trường phân phối? | WAR/deployment descriptor |
| Session Manager/cluster | Trạng thái phiên được lưu, sao chép hoặc đọc từ đâu? | Tomcat administrator / application platform |
| Load balancer routing | Request của client được gửi đến node nào? | Nginx/Apache httpd/ingress/LB |
| Application data model | Attributes có thể serialize, tương thích và nhỏ? | Developer |
| Backend persistence | Trạng thái nghiệp vụ có bền vững ngoài session không? | Application/data architecture |

Một đường đi đúng có thể có:

```mermaid
flowchart LR
    USER["Browser"]
    LB["Load balancer<br/>sticky routing"]
    A["Tomcat A"]
    B["Tomcat B"]
    REPL["Session replication / shared store"]
    USER --> LB
    LB --> A
    LB --> B
    A <--> REPL
    B <--> REPL
```

Nếu chỉ bật `<distributable/>` và không triển khai cluster/shared store, state vẫn có thể chỉ ở node cục bộ. Nếu bật replication nhưng session graph không serialize được, failover vẫn thất bại.

## 6. Tại sao HttpSession khác JVM object thông thường?

`HttpSession` là container-managed session abstraction gắn với một web application. Ứng dụng tương tác qua:

```java
HttpSession session = request.getSession(false);

if (session != null) {
    Object value = session.getAttribute("cart");
    session.setAttribute("lastPage", "/cart");
}
```

Phía sau interface này, Tomcat Session Manager có thể lưu attributes trong một cấu trúc nội bộ. Khi cần replication hoặc persistence, Manager phải biểu diễn dữ liệu session sao cho phía nhận có thể dựng lại object graph phù hợp.

**Không phải cứ object nằm trong request là phải Serializable.** Chỉ trạng thái được chọn đưa qua boundary session replication/persistence cần tuân thủ cơ chế serialization tương ứng. Ngược lại, việc object đã được `setAttribute()` không có nghĩa nó đã được sao chép sang mọi node.

## 7. Serializable là gì và không phải là gì?

Trong Java, `java.io.Serializable` là marker interface cho cơ chế Java Object Serialization:

```java
public final class CartState
        implements java.io.Serializable {
    private static final long serialVersionUID = 1L;

    private final String currency;
    private final int itemCount;

    public CartState(String currency, int itemCount) {
        this.currency = currency;
        this.itemCount = itemCount;
    }
}
```

Chỉ khai báo `implements Serializable` **chưa bảo đảm mọi field đi qua serialization đều serialize thành công**. Object có thể chứa field tham chiếu một object khác không Serializable, tạo `NotSerializableException` khi serialize sâu xuống graph.

Ngoài ra, `Serializable` không bảo đảm:

- Dữ liệu không chứa bí mật.
- Kích thước serialized bytes nhỏ.
- Định dạng tương thích với mọi version trong rolling deploy.
- Thread safety/concurrent updates.
- Object phù hợp giữ trong heap lâu dài.
- Có thể giải mã dữ liệu từ nguồn không đáng tin một cách an toàn.

Không xem Java serialization là cơ chế mặc định an toàn cho dữ liệu có nguồn không đáng tin hoặc data exchange giữa các dịch vụ.

## 8. Object graph: một field không Serializable có thể làm cả session lỗi

Giả sử:

```mermaid
flowchart TD
    S["HttpSession"]
    C["CartState implements Serializable"]
    L["ArrayList<CartLine>"]
    LINE["CartLine implements Serializable"]
    FILE["UploadHandle / InputStream<br/>không Serializable"]
    S --> C --> L --> LINE --> FILE
```

Nếu `CartLine` giữ một `InputStream` hoặc resource handle không Serializable trong field có tham gia serialization, quá trình có thể thất bại dù `CartState` và `CartLine` đều implements Serializable.

Quy tắc kiểm tra là **tính tuần tự hóa bắc cầu (transitive serializability)** của graph, bao gồm nested lists/maps, các phần tử collection, custom comparators, callbacks, closure và những object được giữ gián tiếp. Không chỉ kiểm tra type khai báo của field: một field `Object value` có thể chứa runtime type không Serializable.

Một số implementation của JDK collections hỗ trợ Serializable khi phần tử thích hợp, nhưng không nên suy rằng mọi custom collection, view, comparator hoặc framework proxy đều serialize được.

## 9. Session DTO thiết kế nhỏ và độc lập runtime

Ví dụ DTO dành riêng cho trạng thái giỏ hàng, không giữ JPA entity, JDBC connection hoặc dịch vụ Spring:

```java
package com.example.shop.session;

import java.io.Serializable;
import java.util.ArrayList;
import java.util.List;

public final class CartState implements Serializable {
    private static final long serialVersionUID = 2L;

    private final List<String> skus;
    private final long version;

    public CartState(List<String> skus, long version) {
        if (skus == null || skus.size() > 50) {
            throw new IllegalArgumentException("Invalid cart size");
        }
        this.skus = new ArrayList<>(skus);
        this.version = version;
    }

    public List<String> getSkus() {
        return new ArrayList<>(skus);
    }

    public long getVersion() {
        return version;
    }

    public CartState addSku(String sku) {
        if (sku == null ||
            !sku.matches("[A-Z0-9-]{1,32}") ||
            skus.size() >= 50) {
            throw new IllegalArgumentException("Invalid SKU/limit");
        }

        List<String> updated = new ArrayList<>(skus);
        updated.add(sku);
        return new CartState(updated, version + 1);
    }
}
```

Đặc điểm:

- Class và `ArrayList<String>` có thể được serialize qua Java Object Serialization.
- Giới hạn tối đa 50 SKU để hạn chế memory/replication payload.
- Ghi nhận `version` để minh họa optimistic versioning; **chỉ một field version không tự giải quyết race giữa hai nodes**.
- Không chứa `EntityManager`, `HttpServletRequest`, `Connection`, `InputStream`, file contents hay service injection.
- Copy list để tránh caller sửa list bên trong; getter trả bản sao.

Production phải bổ sung authorization/CSRF, idempotency và concurrency policy; một session DTO serializable chưa bảo đảm logic cart đúng khi hai request cập nhật đồng thời.

## 10. Những object không nên đưa vào HttpSession

| Object / kiểu dữ liệu | Rủi ro |
|---|---|
| `java.sql.Connection` / `DataSource` | Không được chuyển như một connection sống sang node khác |
| `HttpServletRequest` / `HttpServletResponse` | Gắn với một request/lifecycle cụ thể |
| `Thread`, `ExecutorService`, `Future` | Trạng thái thực thi cục bộ, không serializable theo nghĩa di chuyển execution |
| `InputStream`, `OutputStream`, socket, file handle | Gắn với tài nguyên OS/connection node hiện tại |
| JPA `EntityManager` / Hibernate Session | Persistence context có lifecycle và proxies |
| Spring service/controller/repository beans | Có graph phụ thuộc lớn, lazy proxies, runtime resources |
| File upload `Part` / `MultipartFile` | Content/buffer lớn, tài nguyên tạm |
| `byte[]` lớn hoặc toàn bộ danh sách search results | Dù serializable vẫn quá lớn và có thể lộ dữ liệu |
| Security token/credential thô | Tăng bề mặt rò rỉ khi replica/persist; cần policy riêng |

Nên đưa vào session **định danh, dữ liệu nhỏ đã validate và cấu trúc ổn định**. Dữ liệu nghiệp vụ cần bền vững phải lưu tại database hoặc hệ thống trạng thái chuyên dụng; session chỉ giữ reference có ý nghĩa.

## 11. Transient: bỏ field khỏi serialization, không tự khôi phục được runtime state

Java hỗ trợ modifier `transient` để loại một field khỏi cơ chế serialization mặc định:

```java
import java.io.Serializable;

public final class SearchPreferences implements Serializable {
    private static final long serialVersionUID = 1L;

    private final String language;
    private transient byte[] previewCache;

    public SearchPreferences(String language) {
        this.language = language;
    }

    public String language() {
        return language;
    }
}
```

Sau khi object được deserialize, `previewCache` không được khôi phục theo serialization mặc định (thường là `null`). Điều này hợp lý khi đó là cache có thể dựng lại, nhưng nguy hiểm nếu ứng dụng cần field ấy để thực thi chính xác.

Không dùng `transient` để “làm Serializable” một session chứa các phụ thuộc nghiệp vụ quan trọng. Thay vào đó hãy **tách DTO khỏi service và resource objects**. Đặc biệt, một `transient DataSource` không đột nhiên tự được inject lại khi session được deserialize ở node B.

## 12. Thử serialize thực tế thay vì chỉ xem implements Serializable

Trong test với dữ liệu giả và giới hạn kích thước, có thể kiểm tra object graph bằng Java `ObjectOutputStream`:

```java
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.ObjectOutputStream;

public final class SerializationProbe {

    public static byte[] serializeForTest(Object state)
            throws IOException {

        try (ByteArrayOutputStream bytes =
                new ByteArrayOutputStream();
             ObjectOutputStream out =
                new ObjectOutputStream(bytes)) {

            out.writeObject(state);
            out.flush();
            return bytes.toByteArray();
        }
    }
}
```

Ví dụ sử dụng trong unit/integration test:

```java
CartState cart = new CartState(
    java.util.List.of("SKU-001", "SKU-002"), 1L);

byte[] encoded = SerializationProbe.serializeForTest(cart);

if (encoded.length > 16 * 1024) {
    throw new AssertionError("Cart state is unexpectedly large");
}
```

Bài test giúp phát hiện `NotSerializableException` hoặc payload quá lớn. Nhưng **serialize một instance thành công không bảo đảm mọi trạng thái runtime đều thành công**, ví dụ lúc field polymorphic chứa object khác hoặc cache được lazy-populate.

Đây **không phải lời khuyên dùng Java serialization cho payload không đáng tin**: không deserialize bytes do client gửi mà không có thiết kế bảo mật và bộ lọc deserialization. Và không serialize toàn bộ session trên từng HTTP request production chỉ để kiểm tra; chi phí CPU, allocation và security quá lớn.

## 13. SerialVersionUID: cơ chế kiểm tra class compatibility

Java Object Serialization có thể sử dụng `serialVersionUID` để đối chiếu class phiên bản gửi và nhận. Với class Serializable thông thường, nên khai báo rõ:

```java
private static final long serialVersionUID = 2L;
```

Nếu class ở node A và node B có `serialVersionUID` không tương thích, deserialize có thể phát sinh `InvalidClassException`. Nếu không khai báo, JVM có thể tính một UID từ cấu trúc class; các thay đổi source/build có thể vô tình làm UID khác.

**Nhưng việc giữ nguyên UID không bảo đảm compatibility nghiệp vụ.** Thêm hoặc bỏ fields, đổi tên class/package, thay đổi kiểu dữ liệu hoặc thay đổi semantics có thể khiến object được deserialize nhưng không còn đáp ứng invariant của phiên bản mới.

Cần thiết kế contract versioned, defaults cho fields mới, migration cho data lâu sống và chiến lược rolling deploy. Không tùy tiện đổi UID để “ép” các class không tương thích đọc được state cũ.

## 14. Rolling deployment và version skew

Trong một cụm Tomcat, rolling deployment có thời điểm node A chạy WAR version `v1` còn node B chạy `v2`:

```mermaid
flowchart LR
    CLIENT["Browser session"]
    LB["Load balancer"]
    A["Node A<br/>shop.war v1"]
    B["Node B<br/>shop.war v2"]
    STATE["Serialized CartState"]
    CLIENT --> LB
    LB --> A
    LB --> B
    A --> STATE
    STATE --> B
```

Nếu version `v2` đổi class từ `com.example.CartState` sang `com.example.checkout.CartState`, đổi type field hoặc bỏ logic migration, node B có thể không deserialize được state của A.

Kế hoạch rollout nên xác định:

1. Những versions nào đồng thời xuất hiện trong cluster.
2. Session schema có backward/forward compatibility trong cửa sổ đó không.
3. Có cần “session drain” trước khi thay WAR không.
4. Có thể chuyển state sang representation ổn định như ID + enum/primitive không.
5. Có thể giữ clients dính vào node cũ cho đến khi phiên kết thúc không.
6. Có dữ liệu quan trọng nào chỉ tồn tại trong session và có thể mất khi deploy không.
7. Có automated failover test giữa `v1` và `v2` không.

Không triển khai schema breaking change cùng lúc với đổi cơ chế replication mà chưa có đường rollback.

## 15. Classloader và khả năng tìm thấy class khi deserialize

Tomcat thông thường có **Webapp ClassLoader riêng** cho từng ứng dụng. Class `CartState` có thể đến từ:

```text
shop.war
  WEB-INF/classes/com/example/shop/session/CartState.class

hoặc

shop.war
  WEB-INF/lib/shop-session-model.jar
```

Khi node B deserialize, nó cần **đúng class và phiên bản đủ tương thích** trong Webapp ClassLoader của `/shop` trên node B. Java serialization không mang theo bytecode của class, cũng không cài JAR vào node nhận.

Các tình huống lỗi:

- Node B chưa deploy WAR hoặc Context khác.
- Tên package/class đổi giữa versions.
- JAR model class thiếu hoặc lệch version.
- `serialVersionUID` không tương thích.
- Nested class/enum không tồn tại ở node nhận.
- Custom deserialization code phụ thuộc resource/runtime khác.
- Class được nạp từ Common loader và WAR loader theo cách không nhất quán.

**Không giải quyết thiếu class bằng cách copy toàn bộ application JAR sang `CATALINA_HOME/lib`**, bởi điều đó phá vỡ isolation giữa webapps và có thể gây class identity/leak. Sửa packaging và chiến lược phiên bản đúng chỗ.

## 16. Serializable session có thể vẫn rất lớn

Một session chứa `ArrayList<String>` nhỏ dễ serialize. Một session khác chứa `ArrayList<OrderLine>` gồm 10.000 object dù tất cả Serializable vẫn có thể tạo payload hàng megabyte.

Dự toán:

```text
Serialized session size (giả định): 64 KiB
Active sessions trên node:        20.000

20.000 × 64 KiB = 1.280.000 KiB
                ≈ 1.250 MiB payload
```

Đây chỉ là bytes payload serialized; **heap retained size khác serialized size** vì object headers, alignment, references, compression và buffer copies. Replication có thể tạo temporary byte arrays và network buffers, làm peak memory tăng trong khi ứng dụng vẫn giữ original objects.

Đừng coi “có thể serialize” là “thích hợp replicate”. Cần **ngân sách bytes/session** và giới hạn session count, đồng thời đo traffic thực tế.

## 17. Mutation tại chỗ không phải lúc nào cũng được phát hiện để replicate

Một sai lầm thường gặp:

```java
@SuppressWarnings("unchecked")
java.util.List<String> cart =
    (java.util.List<String>) session.getAttribute("cart");

cart.add("SKU-123"); // Sửa object tại chỗ.
```

Một số replication Manager sử dụng sự kiện `setAttribute()` hoặc cơ chế dirty tracking ở session; sửa object ở chỗ **có thể không được ghi nhận** là thay đổi cần gửi sang node khác. Kết quả: node A thấy SKU mới, nhưng node B sau failover chỉ có phiên cũ.

Cách dễ kiểm soát hơn là thay trạng thái một cách rõ ràng:

```java
CartState previous =
    (CartState) session.getAttribute("cart");

CartState next = previous == null
    ? new CartState(java.util.List.of("SKU-123"), 1L)
    : previous.addSku("SKU-123");

session.setAttribute("cart", next);
```

Ngay cả khi gọi `setAttribute()`, việc replication **không nhất thiết đồng bộ tức thời** hoặc bảo đảm commit trên mọi node trước khi trả response. Cần hiểu cụ thể DeltaManager/BackupManager hoặc external session store: phiên bản, replication trigger, delay, failure handling và consistency.

## 18. Nhiều request cùng một session và lost update

Người dùng mở hai tab và đồng thời thêm hai SKU:

```mermaid
sequenceDiagram
    participant A as Request A
    participant S as HttpSession
    participant B as Request B
    A->>S: Read CartState version=5
    B->>S: Read CartState version=5
    A->>S: Write version=6 with SKU-A
    B->>S: Write version=6 with SKU-B
    Note over S: SKU-A có thể bị ghi đè
```

Vấn đề **lost update** có thể xảy ra ngay trên một node và càng phức tạp khi có replication hoặc shared store. `Serializable` không cấp transaction isolation.

Các lựa chọn:

- Đồng bộ ở mức session trong một JVM, biết rõ giới hạn khi phân phối qua nhiều node.
- Optimistic versioning/CAS tại storage hỗ trợ atomic update.
- Lưu cart tại database với transaction và version column.
- Thiết kế operation idempotent, cho phép merge các event theo business rules.
- Giới hạn hoặc serialize thao tác thay đổi state theo user khi có cơ chế phù hợp.

Không dùng khóa Java `synchronized(session)` để hứa xử lý an toàn giữa node A và B: mỗi JVM có object/lock khác nhau.

## 19. Sticky sessions: định tuyến không phải replication

**Sticky session / session affinity** là chiến lược load balancer cố gắng chuyển các request tiếp theo của một client về cùng backend node.

```mermaid
flowchart LR
    B["Browser"]
    LB["LB có sticky policy"]
    A["Tomcat A<br/>session chính"]
    C["Tomcat B<br/>session backup nếu có"]
    B --> LB --> A
    A -. "Replication nếu bật" .-> C
```

Lợi ích:

- Giảm việc một session được truy cập liên tục từ nhiều nodes.
- Có thể giảm chi phí remote lookup hoặc concurrency conflicts.
- Tối ưu locality/cache của session.

Giới hạn:

- Node A chết, routing phải chuyển tới node khác.
- Không có replica/shared session store thì node khác có thể không có session.
- Rolling deploy/drain đòi kế hoạch chuyển traffic.
- Session affinity có thể làm tải mất cân bằng khi một số người dùng tạo nhiều traffic.
- Proxy stickiness policy có thể khác dựa trên cookie, route suffix hoặc LB-generated token.

**Sticky sessions + local-only session không tạo high availability của session state.** Nó chỉ giúp ổn định routing trong lúc node còn hoạt động.

## 20. jvmRoute và route suffix trong JSESSIONID

Tomcat có thuộc tính `jvmRoute` của Engine để định danh node phục vụ session routing:

```xml
<Engine name="Catalina" defaultHost="localhost"
        jvmRoute="tomcat-a">
    <!-- Host và các cấu hình khác do instance quản lý. -->
</Engine>
```

Trong một số thiết lập sticky routing, session ID có dạng:

```text
JSESSIONID=ABCD...tomcat-a
```

Phần `tomcat-a` là route suffix để load balancer nhận biết node khi cấu hình hỗ trợ. **Không tự suy rằng chỉ cần đặt `jvmRoute` là load balancer sẽ hiểu cookie**: proxy cần thuật toán affinity đúng, mapping route ↔ backend phù hợp và health checks.

Lưu ý bảo mật: session ID là **credential cần giữ bí mật**. Không ghi nguyên `JSESSIONID` vào access logs, URL, traces hoặc tài liệu debug; khi minh họa chỉ sử dụng token giả.

## 21. Session failover: một luồng thực tế

```mermaid
sequenceDiagram
    participant B as Browser
    participant L as Load balancer
    participant A as Tomcat A
    participant C as Tomcat B
    B->>L: GET /shop/cart + JSESSIONID
    L->>A: Route theo affinity
    A->>A: Session state cập nhật
    A-->>C: Replicate state (theo Manager)
    A-->>L: HTTP 200
    L-->>B: Cart updated
    Note over A: Node A gặp sự cố
    B->>L: GET /shop/cart
    L->>C: Chuyển sang backend còn sống
    C->>C: Tìm/khôi phục session state có sẵn
    C-->>B: Cart có thể khôi phục tới snapshot đã nhận
```

**Phần quan trọng là “snapshot đã nhận”**. Nếu node A trả 200 trước khi state cuối được nhân bản thành công, node B có thể chỉ có bản cũ. Nếu session ID/route rewriting không chính xác, client có thể bị gán phiên mới dù dữ liệu replica tồn tại.

Bảo đảm cần được định nghĩa rõ: failover giữ nguyên identity, state tới thời điểm nào, mức độ mất update cho phép, và hệ thống làm gì khi node sở hữu session chết đúng lúc đang ghi.

## 22. DeltaManager: sao chép thay đổi tới các thành viên cluster

Tomcat có `org.apache.catalina.ha.session.DeltaManager` cho clustered session replication. Theo mô hình thường gặp, Manager phát tán dữ liệu/changes của session đến các nodes thành viên.

Ưu điểm:

- Có thể khôi phục session ở node khác khi node chính gặp lỗi, trong phạm vi cấu hình thành công.
- Phù hợp môi trường quy mô cluster nhỏ hoặc use case cần nhiều replica.
- Không buộc ứng dụng tự thực hiện copy object graph giữa nodes.

Trade-off:

- Replication traffic và serialization overhead tăng theo số node/changes.
- Những session có graph lớn làm tốn CPU, heap và network.
- Các lỗi `NotSerializableException` hoặc `InvalidClassException` có thể ảnh hưởng state replication.
- Thành viên cluster, channel, network partitions và sự khác biệt phiên bản cần được quản lý.
- Không tương đương một distributed database với giao dịch mạnh.

Chính sách trigger replication, gửi delta, listener notification, trạng thái sessions khi node rời cluster và attributes hỗ trợ **phụ thuộc phiên bản/cấu hình Manager**.

## 23. BackupManager: mô hình sao lưu ít bản hơn

Tomcat cũng có `org.apache.catalina.ha.session.BackupManager` trong nhóm các giải pháp cluster session, thường theo hướng giữ dữ liệu tại node sở hữu và một backup được chỉ định thay vì sao chép mọi session cho toàn bộ cluster.

Khái quát:

| Tiêu chí | DeltaManager | BackupManager |
|---|---|---|
| Số replica logic | Có thể phân phối tới các thành viên khác trong cluster | Thường một primary và backup theo chiến lược |
| Network overhead | Có thể tăng đáng kể khi cluster lớn | Có thể thấp hơn tùy topology |
| Failover | Phụ thuộc state đã replicate | Phụ thuộc backup được chọn/cập nhật |
| Tái cân bằng | Thành viên nhiều có thể tăng overhead | Cần quản lý phân bố owner/backup |
| Serialization | Vẫn cần attributes phù hợp | Vẫn cần attributes phù hợp |
| Consistency | Không phải linearizable DB transaction | Không phải linearizable DB transaction |

Đừng coi BackupManager là một cơ chế backup dữ liệu nghiệp vụ bền vững: session vẫn là state tạm thời, backup có thể mất khi nhiều node lỗi hoặc cluster/network không ổn định.

## 24. Cấu hình cluster không nằm trong web.xml

`<distributable/>` thuộc application descriptor. Cấu hình cụm của Tomcat lại nằm ở **container configuration**, ví dụ các thành phần `<Cluster>`, `<Manager>`, session replication channel và membership theo thiết kế.

Một trích đoạn **khái niệm, không phải cấu hình cluster hoàn chỉnh**:

```xml
<Cluster className="org.apache.catalina.ha.tcp.SimpleTcpCluster">

    <Manager
        className="org.apache.catalina.ha.session.DeltaManager"
        expireSessionsOnShutdown="false"
        notifyListenersOnReplication="true"/>

    <!-- Production còn cần xem Channel/Membership,
         Sender/Receiver, Interceptors, Listener,
         address, ports, security và network topology. -->
</Cluster>
```

Đây chỉ minh họa vị trí chọn Manager trong cấu hình cluster theo nhánh Tomcat có hỗ trợ; **không copy như một mẫu `server.xml` có thể chạy ngay**. Cluster còn cần xác định vị trí gắn với Engine/Host và các tham số network, discovery, membership, session id routing, failure handling, deployment consistency và bảo mật.

Trong Kubernetes, cơ chế multicast membership truyền thống có thể không phù hợp môi trường mạng; phải dùng discovery/topology thực tế được platform hỗ trợ. Không bật cluster replication trên mạng public.

## 25. Khai báo distributable phải đi kèm chính sách application state

Trước khi đánh dấu WAR `distributable`, rà soát:

1. Những Servlet/filters/controllers nào tạo session không cần thiết?
2. Những keys nào đang tồn tại trong `HttpSession`?
3. Runtime types của mọi attribute là gì, có serialize được tới cùng không?
4. Có object nào chứa `JDBC Connection`, request scope, Spring bean hoặc InputStream?
5. Có mutation tại chỗ mà Manager không phát hiện?
6. Có static/global caches chứa state riêng của người dùng không?
7. Có upload file bytes hoặc PII lớn lưu qua nhiều request?
8. Có code giả định in-memory state ở cùng JVM cho mọi request?
9. Có handler tự gắn listener hoặc ThreadLocal giữ object từ session?
10. Có session ID/route và TLS/cookie policy nhất quán giữa nodes?
11. Thư viện và class definitions có tương thích giữa mọi node trong rollout không?
12. Có kiểm thử thực sự khi node chết và khi rolling deploy, không chỉ test `implements Serializable`?

**Mục tiêu không phải thêm một dòng XML rồi làm cluster xanh**, mà là thiết kế dữ liệu phiên không phụ thuộc những tài nguyên cục bộ của node.

## 26. Session lifecycle và HttpSessionActivationListener

Khi session được **passivate** (đưa ra khỏi memory hoặc chuyển trạng thái theo implementation) và **activate** (khôi phục vào môi trường được sử dụng), Servlet API có `HttpSessionActivationListener` để object trong session nhận notification theo cơ chế container.

Ví dụ:

```java
import jakarta.servlet.http.HttpSessionActivationListener;
import jakarta.servlet.http.HttpSessionEvent;
import java.io.Serializable;

public final class SessionPreferences
        implements Serializable, HttpSessionActivationListener {

    private static final long serialVersionUID = 1L;
    private final String localeTag;

    public SessionPreferences(String localeTag) {
        this.localeTag = localeTag;
    }

    @Override
    public void sessionWillPassivate(HttpSessionEvent event) {
        // Chỉ ghi metric/log ngắn, không mở JDBC resource ở đây.
    }

    @Override
    public void sessionDidActivate(HttpSessionEvent event) {
        // Nếu cần: dựng lại derived state không serialized.
    }
}
```

**Không mặc định mọi request replication/delta update đều gọi hai callback này.** Passivation/activation có semantics riêng và việc callback được gọi phụ thuộc container/Manager, thời điểm chuyển session và chính sách listener. Test trên đúng môi trường staging cần sử dụng.

Nếu session object giữ resource cục bộ, thay vì phụ thuộc vào activation callback để “sửa” nó, hãy **không serialize resource đó**, và tách việc lấy service/resource khỏi session DTO.

## 27. HttpSessionBindingListener và HttpSessionAttributeListener

Những listeners liên quan session khác có mục đích khác nhau:

| Listener | Sự kiện chính |
|---|---|
| `HttpSessionListener` | Session được tạo/hủy theo lifecycle container |
| `HttpSessionAttributeListener` | Session attribute được added/removed/replaced |
| `HttpSessionBindingListener` | Một object được bind/unbind vào/from session |
| `HttpSessionActivationListener` | Session passivation/activation events |

Các listeners hữu ích cho audit và cleanup nhẹ, nhưng không thay thế consistency protocol. Ví dụ `session.setAttribute("cart", next)` có thể tạo attribute event ở node chính, còn cách notification ở backup phụ thuộc Manager và flag như `notifyListenersOnReplication` khi được hỗ trợ.

Không dùng listener để tạo giao dịch thanh toán hoặc gửi email **mà không có idempotency**: trong cluster, một event có thể được kích hoạt ở nhiều nodes hoặc không phát sinh như test đơn-node. Tác vụ business quan trọng cần pipeline bền vững và có deduplication.

## 28. Expiry, inactivity và invalidate trong cluster

`HttpSession.setMaxInactiveInterval(int)` đặt thời gian không hoạt động tính theo **giây**. Trong `web.xml`, `<session-timeout>` lại tính bằng **phút**.

Ví dụ:

```xml
<session-config>
    <session-timeout>20</session-timeout>
</session-config>
```

Và chủ động logout:

```java
HttpSession existing = request.getSession(false);
if (existing != null) {
    existing.invalidate();
}
```

Với cluster, cần đánh giá:

- Ai là owner quyết định session đã idle/expired?
- Expiry và last-accessed metadata có được đồng bộ giữa các nodes không?
- Nếu node khác thấy state cũ, nó có thể khôi phục một session đã logout không?
- Session invalidation có được propagate với mức reliability yêu cầu không?
- Nếu network partition, hệ thống ưu tiên availability hay sự nhất quán logout?
- Cookie hết hạn và server session expiry có chính sách tương ứng không?
- Có external identity/session revocation source nếu yêu cầu bảo mật cao không?

**Không phụ thuộc riêng vào asynchronous session replication để bảo đảm thu hồi quyền ngay lập tức trên mọi node.** Với tác vụ nhạy cảm, xác thực và phân quyền phải kiểm tra tại lớp cần thiết.

## 29. Replication không làm JDBC Connection hay transaction “di chuyển”

Một session có thể chứa cart DTO, nhưng bản thân request đang thực hiện:

```text
Tomcat A
  - HTTP request đang chạy
  - JDBC Connection đang mở
  - SQL transaction đang chờ lock
  - Payment HTTP call đang xử lý
```

Nếu A bị kill, chỉ session state đã được replicate/persist tới lúc đó mới có thể giúp B tiếp tục **request mới**. Node B không kế thừa stack frame, live Java thread, open file descriptor hoặc uncommitted transaction của A.

Một tài nguyên `Connection` không Serializable là điều hợp lý: connection thực sự gắn với DB session/socket và transaction trên node A. Cần giữ JDBC connection trong request/transaction scope, còn session chỉ nên lưu ID phục vụ truy vấn lại.

Với nghiệp vụ đã commit nhưng response mất, cần **idempotency và reconciliation**. Failover của HttpSession không thay thế cơ chế chống thanh toán trùng hoặc giao dịch phân tán.

## 30. Dữ liệu nghiệp vụ cần bền vững không nên chỉ sống trong session

Một giỏ hàng có thể chấp nhận mất vài thao tác tùy UX; một khoản tiền hoặc phiếu đặt chỗ đã được xác nhận thì không được chỉ tồn tại dưới dạng `HttpSession`.

Hướng thiết kế:

```mermaid
flowchart LR
    C["Client"]
    T["Tomcat"]
    S["Session<br/>userId / cartId"]
    DB["Database<br/>durable cart/order records"]
    C --> T --> S
    T --> DB
```

Session giữ:

- `userId` hoặc security context tối thiểu, theo framework auth policy.
- `cartId` hoặc một số lựa chọn UI không nhạy cảm.
- Trạng thái ngắn hạn nhỏ có TTL và policy.

Database/external store giữ:

- Cart/order có version/transaction.
- Thanh toán, tồn kho, sự kiện nghiệp vụ.
- Lịch sử thay đổi hoặc đối soát cần độ tin cậy.
- TTL và xóa dữ liệu theo policy rõ.

Không tự tạo session khi chỉ cần đọc một API stateless: `request.getSession(false)` giúp tránh phát sinh phiên vô ích, giảm memory và replication overhead.

## 31. Security context, cookie và session fixation

Trong cluster, session ID được browser gửi qua cookie (thường `JSESSIONID`, tùy cấu hình). Bảo vệ session ID vẫn quan trọng dù state được replicate:

- Dùng HTTPS/WSS ở public edge, cookie `Secure`, `HttpOnly` và SameSite theo threat model.
- Thay đổi session ID sau login để giảm session fixation, chẳng hạn Servlet API `request.changeSessionId()` trong điều kiện phù hợp.
- Không đưa session ID vào query string, access log hoặc tracing tags.
- Kiểm tra `Origin`/CSRF policy cho các tác vụ state-changing.
- Không cho mọi client tự chọn `jvmRoute` như bằng chứng identity.
- Nếu Tomcat sau reverse proxy, chỉ tin các forwarded headers từ trusted proxies.
- Có revocation/logout logic phù hợp với mức bảo mật và replication semantics.
- Dùng authorization theo resource/tenant trên mỗi request quan trọng, không chỉ vì session đã có attribute `role=ADMIN` cũ.

**Replication network cũng cần bảo mật** vì serialized session payload có thể chứa dữ liệu cá nhân và thông tin xác thực. Không coi việc cluster hoạt động trong VPC là đủ để bỏ qua network isolation, TLS/encryption khi được yêu cầu và quyền truy cập.

## 32. Java deserialization và ranh giới tin cậy

Java Object Serialization có những nguy cơ bảo mật nếu deserialize dữ liệu do attacker kiểm soát và classpath chứa các gadget nguy hiểm. Trong cluster Tomcat, serialized session state có thể di chuyển giữa nodes hoặc đọc từ nơi persistence theo cơ chế Manager.

Quy tắc:

1. Chỉ cho cluster members được xác thực và mạng được kiểm soát gửi state.
2. Không để bất kỳ client bên ngoài nào đẩy Java serialized bytes trực tiếp vào session manager.
3. Bảo vệ quyền đọc/ghi filesystem chứa persisted sessions.
4. Giới hạn kích thước state và phân quyền hệ thống truy cập snapshot.
5. Cập nhật JDK/Tomcat/libraries theo security policy.
6. Áp dụng serialization filters/allowlist khi phù hợp với JDK và cơ chế của container, cần test trước.
7. Không log nguyên serialized payload hoặc credentials.
8. Không tự viết generic deserialize endpoint để “test cluster”.

Một session attribute implements Serializable là điều kiện kỹ thuật, **không phải giấy chứng nhận an toàn khi deserialize dữ liệu từ bất kỳ nguồn nào**.

## 33. Giới hạn serialized payload và chi phí mạng

Ước lượng sơ bộ:

```text
Sessions đang cập nhật mỗi giây:       2.000
Serialized delta trung bình:          8 KiB
Network data trước overhead:          16.000 KiB/s
                                     ≈ 15,6 MiB/s
```

Đây là giả định **mỗi update phát sinh một payload 8 KiB và một copy**. Với mô hình fan-out tới `N-1` nodes, traffic có thể tăng theo số receivers; serialization còn tạo CPU/heap allocations và replication acknowledgments tùy Manager.

Cần tính:

- Số session updates/second, không chỉ số active sessions.
- Serialized bytes/update và full-state vs delta strategy.
- Số replicas và network hops.
- Peak traffic khi login đồng loạt hoặc cache/session refresh.
- Hàng đợi replication khi node chậm/mạng nghẽn.
- Dung lượng RAM dự phòng cho snapshots và buffers.
- Latency tới node backup, failover recovery time.
- Chi phí khi số session gần hết hạn đồng loạt.

Một graph chứa 5.000 item vừa serializable vừa **không phù hợp high throughput replication**. Cắt state về IDs/những lựa chọn nhỏ thường hiệu quả hơn nâng network bandwidth.

## 34. Sticky session giảm chi phí nhưng không chữa graph sai

Một cluster có thể bật sticky sessions để giảm số lần request đọc session trên node khác. Tuy nhiên, mỗi khi session state được thay đổi, Manager vẫn có thể serialize/replicate state theo policy; **affinity không làm object không Serializable trở nên hợp lệ**.

Lưu ý:

- Nếu load balancer stick đúng, ta vẫn phải test failover tới node khác.
- Nếu LB không còn biết route vì cookie/path/proxy rewrite lỗi, user có thể bị tạo phiên mới.
- Nếu một node unhealthy nhưng không bị loại khỏi rotation, sticky routing có thể giữ user trên node lỗi.
- Khi rolling deploy, pin tất cả users vào old version có thể kéo dài thời gian drain.
- Nếu một application server chứa nhiều WAR, sticky policy phải phù hợp context path/cookie strategy.
- Một số LB có cookie riêng, không phụ thuộc `JSESSIONID` route suffix.

**High availability** không đồng nghĩa chỉ “session vẫn đúng khi tất cả nodes khỏe mạnh”. Phải xác minh behavior **khi node mất đột ngột**, bao gồm cả update cuối chưa kịp replicate.

## 35. External session store: một lựa chọn thay Java session replication

Một kiến trúc khác sử dụng session store ngoài JVM, ví dụ Redis với framework/session manager phù hợp:

```mermaid
flowchart LR
    CLIENT["Browser"]
    LB["Load balancer"]
    A["Tomcat A"]
    B["Tomcat B"]
    REDIS["External session store<br/>Redis / managed service"]
    CLIENT --> LB
    LB --> A --> REDIS
    LB --> B --> REDIS
```

Ưu điểm tiềm năng:

- Sessions không nhất thiết phải replicate theo kiểu Tomcat cluster fan-out.
- Các webapp instances có thể đọc từ một nơi chung.
- Rolling deployments/routing có thể linh hoạt hơn tùy store và serializer.
- Có thể có TTL, quota, monitoring và persistence riêng.

Nhưng không “miễn phí”:

- Network/store downtime có thể làm mọi session request chậm hoặc fail.
- Serialization format, class version và schema migration vẫn là bài toán.
- Redis memory/eviction policy có thể làm mất state.
- Concurrent updates cần transaction/CAS để tránh lost update.
- Credentials, encryption, TTL, partitioning và cost cần quản trị.
- Tuỳ framework, `<distributable/>` có thể không phải cơ chế bật store, và state representation có thể khác Java Object Serialization.

Đừng chọn Redis chỉ vì thiếu `Serializable`: một session chứa JDBC Connection vẫn không nên được đưa vào distributed store dưới bất cứ định dạng nào.

## 36. Ranh giới consistent, available và durable

Ba mục tiêu khác nhau:

| Mục tiêu | Ví dụ | Cluster session làm được đến đâu? |
|---|---|---|
| **Availability** | User còn có node phục vụ sau khi A chết | Có thể, nếu LB/cluster còn node khỏe |
| **Session continuity** | Giỏ hàng chưa biến mất khi chuyển sang B | Phụ thuộc state đã replicate/store |
| **Consistency** | Không mất thao tác thêm SKU đồng thời | Không tự bảo đảm nếu không có concurrency protocol |
| **Durability** | Order đã xác nhận còn tồn tại sau cả cluster restart | Cần durable persistence phù hợp |
| **Security revocation** | Logout làm mọi node không nhận session cũ | Cần invalidation propagation/revocation policy đã kiểm thử |

Tomcat session replication là một cơ chế giúp continuity, **không phải hệ thống giao dịch phân tán với bảo đảm linearizability và durability**. Cần thiết kế state quan trọng tại database hoặc store có đúng mức bảo đảm.

Trong network partition, hai nodes có thể xử lý request với view khác nhau về membership hoặc session state. Cần xác định fail-open/fail-closed behavior của authentication, authorization và nghiệp vụ; tuyệt đối không dùng trạng thái phân tán không chắc chắn để cấp thêm quyền truy cập.

## 37. Persistence khi restart khác với replication sang node khác

Tomcat có các cơ chế Manager/persistence khác nhau tùy cấu hình, ví dụ một Context có thể lưu sessions khi stop/restart trong một số điều kiện. **Lưu session ra disk cục bộ** khác hẳn **replication sang node B**:

| Cơ chế | Khi có tác dụng | Rủi ro |
|---|---|---|
| Local in-memory session | Node còn sống | Chết node có thể mất |
| Persist session trên disk local | Restart cùng môi trường/storage phù hợp | Disk mất, format lệch, restore lỗi |
| Replicate session qua cluster | Node khác còn bản state | Lag, network partition, multiple node failure |
| External session store | Node đọc state từ service chung | Store downtime, TTL, conflict, credentials |

Không mặc định `StandardManager` trong mọi Tomcat deployment đều giữ session qua restart. Cần xem chính xác `Manager` của Context, `pathname`/persistence configuration và policy stop/start; nhiều cloud deployments dùng ephemeral disk nên dữ liệu cũ không còn.

Khi nâng WAR version, restore serialized sessions cũ còn có thể gặp `ClassNotFoundException` hoặc `InvalidClassException`.

## 38. Khi nào cần HttpSessionActivationListener?

`HttpSessionActivationListener` thường hữu ích khi một object trong session cần biết lifecycle **passivate/activate** để cập nhật dữ liệu **dẫn xuất** hoặc ghi diagnostic nhẹ.

Không nên dùng nó để:

- Tái thiết lập long-lived DB transaction.
- Tạo lại servlet request cũ.
- Tự động gửi email/charge payment khi session chuyển node.
- Xây dựng custom session replication bằng HTTP calls trong callback.
- Đặt quyền người dùng từ cache cũ thay vì xác thực hiện tại.
- Trông chờ callback luôn chạy trước mỗi replicated update.

Dữ liệu quan trọng nên có source of truth độc lập. Nếu phải phục hồi service reference sau activation, tốt hơn thiết kế session object là DTO và lấy service từ component container-managed ở tầng Servlet/service khi xử lý request mới.

## 39. Monitoring session replication trên Tomcat

Một hệ thống có thể HTTP 200 khỏe mạnh nhưng session replication thất bại âm thầm. Cần quan sát nhiều lớp:

| Lớp | Tín hiệu đáng theo dõi |
|---|---|
| Application | Số active sessions, login/logout/session-created, attributes sizes |
| Cluster Manager | Replication success/failure, session serialization errors, active replicas |
| Cluster channel | Membership changes, send/receive failures, queue/backlog nếu được expose |
| JVM | Heap used/after-GC, GC pause, CPU, buffer allocations |
| Network | Bytes transmitted, latency, packet loss và firewall connections |
| Load balancer | Affinity hit, failover routing, backend health, 502/503 |
| Security | Invalidation propagation delays, invalid session reuse attempts |
| Business | Cart continuity, error rate sau failover, lost updates qua canary test |

Tên metrics/JMX MBeans cụ thể thay đổi theo Tomcat version, Manager và monitoring exporter; không giả định có sẵn toàn bộ. Có thể phải instrument application, đọc JMX hoặc thu thập cluster logs theo policy.

**Không đưa session ID hoặc serialized payload vào Prometheus labels**; cardinality quá cao và làm lộ credential. Dùng counters/histograms theo application, manager, node và kết quả replication.

## 40. Troubleshooting các lỗi điển hình

| Triệu chứng | Nguyên nhân có thể | Cách chẩn đoán |
|---|---|---|
| Bật `<distributable/>` nhưng failover mất phiên | Chưa bật Manager/Cluster/shared store | Xem effective Manager và cluster members |
| `NotSerializableException` | Attribute hoặc nested field không serializable | Stack trace và object graph |
| `InvalidClassException` | UID/class schema khác versions | So sánh WAR/JAR và serialVersionUID |
| `ClassNotFoundException` khi receive | Node B thiếu class/version | Deployment parity, classloader |
| Attribute update có trên A nhưng mất trên B | Mutation tại chỗ, delta chưa ghi nhận/replicate | `setAttribute`, timing, Manager semantics |
| Login lại sau failover | Session chưa replicated hoặc cookie/routing sai | LB route, Manager state, Set-Cookie |
| Session trở lại sau logout | Invalidation delay, stale replica hoặc policy yếu | Propagation và revocation layer |
| Session count quá cao | Không expire, abuse, timeout dài | Manager metrics và session tracking |
| Heap tăng khi bật replication | State graph lớn, nhiều replicas/buffers | Heap/JFR, payload size, fan-out |
| CPU/network tăng khi thêm nodes | DeltaManager fan-out/serialization overhead | Cluster metrics, number of receivers |
| Chỉ lỗi khi rolling deploy | Version skew, class/package đổi | Compat matrix, rollout schedule |
| BackupManager không failover | Backup không có/cập nhật sai, network | Cluster membership/backup status |
| LB stickiness đúng nhưng mất cart | Primary không có replica khi chết | Failover test, stored snapshots |
| Hai tab ghi giỏ hàng bị mất một item | Concurrent lost update | Version/CAS/transaction test |
| Session restore thất bại sau restart | Local persistence, schema hoặc file storage lỗi | Manager logs, file permissions |
| Có JSESSIONID nhưng không vào session cũ | Cookie domain/path/SameSite/route | Browser network, LB headers |
| Replication giữa nodes lúc được lúc không | Network ACL/membership/discovery/partition | Port/firewall/cluster channel logs |
| Không thấy bất kỳ cluster metrics nào | Exporter/Manager không expose, nhầm context | JMX setup, Tomcat docs/version |

Luôn điều tra **routing → Manager/cluster → serialized data → class compatibility → consistency** theo từng tầng. Một lỗi 401 sau failover có thể do cookie/token không được chuyển, không nhất thiết do `Serializable`.

## 41. Bài thực hành A: tạo WAR distributable và kiểm tra graph

**Mục tiêu:** nắm rõ điều kiện kỹ thuật trước khi chạy cluster.

1. Tạo WAR thử nghiệm trên Tomcat staging có Servlet phiên đơn giản.
2. Khai báo `<distributable/>` theo đúng Servlet schema.
3. Dùng `CartState implements Serializable` lưu `session.setAttribute("cart", ...)`.
4. Viết unit test serialize những graph thực tế bằng `ObjectOutputStream`.
5. Thêm nested object cố ý không Serializable trong **test-only code** và xác minh `NotSerializableException`.
6. Thử field `transient` và kiểm tra sau deserialize không còn dữ liệu dẫn xuất đó.
7. So sánh bytes serialized cho cart 1, 10, 50 SKU.
8. Thử version thay đổi class để ghi nhận hành vi `serialVersionUID`.
9. Kiểm tra WAR có đúng class/JAR model, không thiếu dependency ở node nhận.
10. Dọn test payloads và ghi kết quả.

Không dùng serialization test để deserialize bytes không đáng tin hoặc chứa thông tin người dùng thật.

## 42. Bài thực hành B: failover hai Tomcat nodes

**Mục tiêu:** kiểm chứng session continuity và giới hạn consistency.

### Chuẩn bị

- Hai Tomcat staging nodes A/B có JDK, WAR version và cluster configuration tương thích.
- Load balancer có health check và route mapping được kiểm chứng.
- Manager/cluster hoặc external store hỗ trợ session failover.
- Log/metrics cho Session Manager, cluster traffic và HTTP status.
- Người kiểm thử có quyền thay đổi/drain/stop **staging**, không ảnh hưởng production.

### Quy trình

1. Deploy cùng WAR, bảo đảm `<distributable/>` tồn tại và đã được container nhận.
2. Kiểm tra A/B thấy đúng cluster members hoặc cùng external session store.
3. Tạo session qua A, lưu cart nhỏ; ghi node ID, session existence và cart version (không ghi nguyên token).
4. Gửi request thứ hai qua affinity; xác nhận trạng thái trên A.
5. Đợi hoặc xác minh replication hoàn tất bằng cơ chế phù hợp với Manager đã chọn.
6. Drain/stop A có kiểm soát, chuyển request mới tới B.
7. Kiểm tra B khôi phục cart từ snapshot/backup, không tạo session mới ngoài ý muốn.
8. Lặp lại với **kill đột ngột A ngay sau `setAttribute()`** trên staging để quan sát replication window.
9. Thử sửa list tại chỗ vs tạo DTO mới và `setAttribute()`; so sánh kết quả.
10. Mở hai tab/request song song sửa cùng cart, kiểm tra lost updates và nhu cầu CAS.
11. Thử session timeout, logout và xem invalidation propagation.
12. Khởi động lại A, kiểm tra cluster membership và split-brain/failback behavior.
13. Ghi lại RTO, session data loss window, latency overhead và những lỗi quan sát.
14. Khôi phục cấu hình ban đầu và dọn sessions giả.

**Kết quả mong đợi không phải “failover luôn zero-loss”** mà là hiểu và đo được các bảo đảm thực của cấu hình cụ thể.

## 43. Bài thực hành C: rolling deploy và serialized schema

**Mục tiêu:** ngăn lỗi class compatibility khi nâng ứng dụng.

1. Tạo phiên bản WAR v1 có `CartState` với trường `skus` và UID rõ ràng.
2. Tạo các sessions thử trên node A chạy v1.
3. Chuẩn bị WAR v2 thêm một trường optional với default xử lý rõ.
4. Deploy v2 trên B trong khi A còn v1 theo rolling plan.
5. Kiểm tra deserialize state v1 trên v2 và chiều ngược lại khi cần.
6. Thử một phiên bản **breaking** trong test (ví dụ đổi package/type hoặc UID), xác nhận lỗi và log.
7. Kiểm tra backup/rollback path: v2 ghi data mà v1 có thể đọc lại không?
8. Đánh giá chiến lược tránh session schema breaking: stable DTO, external store, drain, session reset có thông báo hoặc versioned schema.
9. Đo bytes/session, heap/CPU/replication lag trong lúc rolling.
10. Ghi compatibility matrix với phiên bản Java, Tomcat, WAR và session model.
11. Phục hồi tất cả nodes về version được kiểm thử.

Đừng thử phá serialized schema trên production để “xem có lỗi không”. Các bước đòi migration/drain phải được diễn tập trong staging có thể rollback.

## 44. Runbook khi session failover lỗi ở production

Khi người dùng mất trạng thái đăng nhập/giỏ hàng sau một node failure:

1. **Khoanh vùng:** node, Context path, thời gian, deployment version, tỷ lệ user bị ảnh hưởng.
2. **Đọc load balancer events:** backend nào down, route/affinity thay đổi lúc nào.
3. **Kiểm tra cookies:** domain/path/Secure/SameSite, giá trị route có hợp lệ, không ghi lộ session ID.
4. **Xác định Manager:** local-only, DeltaManager, BackupManager hoặc external store, và cấu hình đang hiệu lực.
5. **Kiểm tra cluster membership:** node B có thật sự nhận state từ A không; network ACL có lỗi không.
6. **Tìm errors:** `NotSerializableException`, `InvalidClassException`, `ClassNotFoundException`, send/receive failures.
7. **So sánh WAR/JDK:** cùng release hay đang rolling; class session có đổi schema không.
8. **Kiểm tra mutation tracking:** state được cập nhật qua `setAttribute()` hay chỉ sửa nested collection?
9. **Đánh giá consistency:** update cuối có đến replica trước khi A down không; không tự hứa zero loss.
10. **Kiểm tra security:** logout/invalidation có bị replay trên replica cũ không; ưu tiên fail closed cho thao tác nhạy cảm.
11. **Giảm tác động:** drain node lỗi, ngừng rollout/rollback khi có bằng chứng, tránh reset tất cả users vô lý.
12. **Đánh giá business data:** order/payment phải đối chiếu DB chứ không dựa vào session cart.
13. **Xác minh phục hồi:** tạo session canary, kiểm thử request qua node khác, theo dõi replication errors.
14. **Postmortem:** xác định SLO session continuity, phiên bản session schema, monitoring và test hồi quy.

Không in session ID, cookies, serialized bytes hoặc token trong báo cáo sự cố có nhiều người truy cập. Khi cần correlation, dùng ID đã hash/pseudonymize theo policy và tránh lưu credential nguyên văn.

## 45. Checklist production: distributable và Serializable

- [ ] WAR được đánh dấu `<distributable/>` khi thực sự cam kết hỗ trợ phân phối.
- [ ] Có Manager/Cluster hoặc external store hoạt động; không coi XML declaration là replication.
- [ ] Mọi session attributes có object graph serialize được theo cơ chế Manager thực tế.
- [ ] Không đặt `Connection`, `Thread`, `InputStream`, request/response hoặc framework service trong session.
- [ ] State phiên nhỏ, bounded và chứa dữ liệu cần thiết tối thiểu.
- [ ] Có automated serialization tests với nested collections và runtime types thực.
- [ ] Có budget serialized bytes/session và session count/memory budget.
- [ ] Có `serialVersionUID` rõ cho các DTO Java Serializable khi phù hợp.
- [ ] Session schema/version có chính sách backward/forward compatibility khi rolling deploy.
- [ ] Nodes có WAR và dependent class versions được quản lý nhất quán.
- [ ] Classloader boundaries đúng, không copy toàn bộ application JAR vào Common lib.
- [ ] State updates dùng contract của Manager; không phụ thuộc mutation tại chỗ không được theo dõi.
- [ ] Có concurrency/lost-update strategy cho nhiều request cùng session.
- [ ] Load balancer affinity/route `jvmRoute` mapping được kiểm thử.
- [ ] Sticky routing có phương án node failure; không coi affinity là backup session.
- [ ] DeltaManager/BackupManager được chọn theo topology, số nodes và traffic.
- [ ] Cluster membership, network ACL, replication channel và failure handling được bảo vệ.
- [ ] Session replication có metric/log cho success/failure/lag nếu implementation hỗ trợ.
- [ ] Không gửi serialized state hoặc cookie qua network không đáng tin mà thiếu bảo vệ.
- [ ] Không deserialize dữ liệu session từ nguồn tùy ý; áp dụng security policy phù hợp.
- [ ] Session timeout, logout/invalidation propagation được kiểm thử trên nhiều nodes.
- [ ] Không dùng session replication làm cơ chế bảo đảm thanh toán/order durability.
- [ ] Persistent session và cluster replication được phân biệt về failure modes.
- [ ] Các listener passivation/binding không chứa side effect nghiệp vụ không idempotent.
- [ ] Monitoring có active sessions, replication errors, heap/GC và LB failover.
- [ ] Không log raw `JSESSIONID` hoặc dùng session ID làm metrics label.
- [ ] Có kiểm thử graceful drain, hard node failure, partition và cluster recovery.
- [ ] Có kiểm thử rolling WAR v1/v2 với session class/schema khác nhau.
- [ ] Có kiểm thử concurrent requests, stale replica, lost update và logout safety.
- [ ] Có kế hoạch canary/rollback không phụ thuộc việc deserialize session từ version mới vào version cũ.
- [ ] Có RTO/RPO hoặc session continuity SLO thực tế, không hứa “không mất một byte” nếu chưa chứng minh.
- [ ] Runbook xác định route → Manager → replication → object graph → version compatibility.
- [ ] Đã ghi rõ Owner giữa application, Tomcat admin, load balancer và external store.
- [ ] Chi phí replication CPU/heap/network được đo dưới tải giống production.

**`<distributable/>` là lời tuyên bố rằng ứng dụng được thiết kế để phân phối; `Serializable` và một object graph thích hợp là điều kiện quan trọng để Tomcat có thể sao chép/khôi phục session state theo cơ chế Java serialization.** Nhưng điều đó chưa đủ để tạo high availability. Để một ứng dụng Tomcat thực sự chịu được node failure, phải phối hợp **Manager/Cluster hoặc shared session store, routing, class compatibility, replication semantics, concurrency control, bảo mật và kiểm thử failover**. Hãy giữ session state nhỏ và ổn định; những nghiệp vụ cần tính bền vững hoặc nhất quán cao phải có source of truth riêng thay vì phụ thuộc vào nội dung của `HttpSession`.
