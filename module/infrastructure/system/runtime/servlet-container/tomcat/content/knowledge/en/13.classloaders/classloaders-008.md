# ClassCastException do lớp cùng tên được nạp bởi loader khác nhau

Trong ứng dụng web chạy trên Apache Tomcat, một thông báo như sau thoạt nhìn có vẻ vô lý:

~~~text
java.lang.ClassCastException:
  class com.example.contract.OrderEvent cannot be cast to
  class com.example.contract.OrderEvent
~~~

Tên class ở hai vế giống hệt nhau, nhưng JVM vẫn từ chối phép ép kiểu. Đây là lỗi có thể xảy ra khi hai bản class mang **cùng tên nhị phân (binary name)** được định nghĩa bởi **hai classloader khác nhau**. Bản class nằm trong WAR, một bản trong thư viện dùng chung của Tomcat, hoặc một bản thuộc classloader của lần triển khai ứng dụng trước. Với JVM, chúng là hai kiểu riêng biệt.

Hiểu lỗi này đòi hỏi phân biệt tên class, đối tượng `Class` ở runtime và classloader đã **định nghĩa** class. Trong module học kiến trúc và vận hành Apache Tomcat, đây là kiến thức thiết yếu để tổ chức `WEB-INF/lib`, thư viện dùng chung, plugin, JNDI, vòng đời Context và quy trình redeploy an toàn. Nó cũng giúp xử lý sự cố production mà không phải thử đổi thứ tự JAR một cách ngẫu nhiên.

## 1. JVM xác định danh tính một class bằng gì?

Trong Java, **chỉ giống tên package và tên class là chưa đủ để trở thành cùng một kiểu**. Một class được xác định tại runtime bởi cặp:

~~~text
(binary name, defining classloader)
~~~

Ví dụ:

~~~text
(com.example.contract.OrderEvent, WebappClassLoader@A)
(com.example.contract.OrderEvent, WebappClassLoader@B)
~~~

Hai cặp trên không giống nhau vì defining classloader khác nhau. Do đó:

- Hai class có thể có bytecode giống hệt và cùng tên nhưng `Class<?>` object khác nhau.
- Một instance tạo từ class do loader A định nghĩa không tự nhiên là instance của class cùng tên do loader B định nghĩa.
- `instanceof` và ép kiểu sử dụng quan hệ kiểu thực sự của JVM, không chỉ so sánh chuỗi tên.
- Các method có tham số, field, interface và generic runtime boundary cũng có thể bị ảnh hưởng khi hai phía nhìn thấy các type khác nhau.

Ví dụ kiểm tra:

~~~java
Class<?> typeA = objectFromA.getClass();
Class<?> typeB = objectFromB.getClass();

System.out.println(typeA.getName().equals(typeB.getName())); // Có thể true
System.out.println(typeA == typeB);                         // Có thể false
System.out.println(typeA.getClassLoader());
System.out.println(typeB.getClassLoader());
~~~

Phương thức `getName()` trả về tên. Phép `==` giữa hai đối tượng `Class` kiểm tra hai tham chiếu có trỏ tới đúng một runtime class hay không. Khi loader khác nhau, hai class không có cùng danh tính, dù được build từ cùng một file `.java`.

### 1.1. Defining loader và initiating loader

JVM phân biệt *defining classloader* (loader thực sự định nghĩa class, thường thông qua `defineClass`) với *initiating classloader* (loader khởi đầu một yêu cầu nạp class, có thể ủy quyền cho loader khác).

Giả sử webapp A yêu cầu nạp `java.lang.String`. Webapp loader có thể khởi đầu yêu cầu, nhưng class do bootstrap loader định nghĩa. Do đó không thể kết luận hai class khác nhau chỉ vì mã của hai webapp đã gọi `loadClass` từ các loader khác nhau. **Phải xác định loader định nghĩa thực tế của từng `Class`.**

JVM cho phép loader ủy quyền theo quan hệ parent, nhưng parent chỉ là cơ chế tổ chức việc tìm class. Danh tính class vẫn dựa trên defining loader chứ không dựa trên đường dẫn file hoặc thời điểm gọi `loadClass`.

### 1.2. Package, module và tên file không quyết định danh tính

Hai class có cùng `com.example.OrderEvent`, cùng checksum JAR, cùng phiên bản Maven và cùng `package` vẫn có thể khác kiểu nếu mỗi loader tự định nghĩa một bản. Ngược lại, nếu hai webapp cùng tham chiếu một class do Common loader định nghĩa, chúng có thể sử dụng đúng một runtime type đó.

Java 9 trở lên có Java Platform Module System (JPMS); thông báo ngoại lệ có thể thêm tên module. Module ảnh hưởng khả năng truy cập và tổ chức mã, nhưng không thay thế quy tắc danh tính cơ bản của class là tên nhị phân và defining classloader.

## 2. Ví dụ thông báo lỗi và cách đọc

Trên JVM hiện đại, lỗi có thể kèm thông tin classloader như:

~~~text
java.lang.ClassCastException:
  class com.example.contract.OrderEvent cannot be cast to
  class com.example.contract.OrderEvent
  (com.example.contract.OrderEvent is in unnamed module of loader
   org.apache.catalina.loader.ParallelWebappClassLoader @2a4f...;
   com.example.contract.OrderEvent is in unnamed module of loader
   java.net.URLClassLoader @7c93...)
~~~

Đây là thông báo minh họa; lớp loader, định dạng chi tiết và mã nhận dạng thay đổi theo JVM/Tomcat. Các thông tin cần đọc là:

| Dấu hiệu | Ý nghĩa |
|---|---|
| Tên type hai vế giống nhau | Có thể đang tồn tại hai runtime class cùng binary name |
| `ParallelWebappClassLoader` | Thường liên quan classloader của một web application Tomcat |
| `URLClassLoader` hoặc loader do framework tạo | Có thể là plugin loader, loader của thư viện hoặc loader tùy biến |
| Hai định danh loader khác nhau | Bằng chứng quan trọng về ranh giới nạp class |
| `unnamed module` | Thông tin module runtime; tự nó không phải nguyên nhân lỗi |
| Stack trace chỉ vào phép cast hoặc lời gọi library | Nơi sự khác biệt kiểu được quan sát, chưa chắc nơi tạo duplicate class |

Với JVM cũ, thông báo có thể chỉ ghi "X cannot be cast to X", không in nguồn classloader. Khi đó phải ghi log bổ sung từ code hoặc kiểm tra artifact để xác định hai phiên bản runtime type.

Lưu ý: `ClassCastException` cũng xảy ra với các type khác tên và không có quan hệ kế thừa; không phải mọi lỗi cast đều do classloader. Chẩn đoán chỉ nên đi đến kết luận duplicate loader khi có bằng chứng về class identity.

## 3. Cấu trúc classloader của Tomcat

Tomcat tổ chức classloader nhằm cô lập ứng dụng với nhau và phân biệt mã của container với mã của ứng dụng:

~~~mermaid
flowchart TD
    B[Bootstrap loader: Java runtime]
    B --> P[Platform / system loader chain]
    P --> SYS[Tomcat System loader]
    SYS --> COM[Tomcat Common loader]
    COM --> WA[Webapp classloader: /orders]
    COM --> WB[Webapp classloader: /admin]
    WA --> CA[WEB-INF/classes and WEB-INF/lib of orders]
    WB --> CB[WEB-INF/classes and WEB-INF/lib of admin]
~~~

Sơ đồ đã đơn giản hóa các classloader của JVM để nhấn mạnh quan hệ của Tomcat. Tên và chi tiết Java platform/system loader có thể thay đổi theo JDK và cách Tomcat được khởi động.

| Loader / phạm vi | Mã thường nhìn thấy | Điều cần nhớ |
|---|---|---|
| Bootstrap / platform | API và class nền tảng Java | Không đóng gói bản `java.*` thay thế trong WAR |
| System | Bootstrap classes và mã khởi động Tomcat | Không dùng làm nơi chứa dependency ứng dụng tùy tiện |
| Common | Các thư viện container dùng chung theo `common.loader` | Thường gồm `$CATALINA_BASE/lib` và `$CATALINA_HOME/lib` |
| Webapp A | `WEB-INF/classes` và `WEB-INF/lib/*.jar` của ứng dụng A | Có thể định nghĩa class cùng tên với webapp B |
| Webapp B | Class và JAR của ứng dụng B | Classloader riêng, độc lập với A |

Thông thường mỗi Context có một WebappClassLoader riêng. Khi Context reload/redeploy, Tomcat có thể tạo một classloader **mới**; class cùng tên của phiên bản cũ và mới vì thế cũng là các type khác nhau.

### 3.1. Chiến lược nạp class của WebappClassLoader

WebappClassLoader của Tomcat thường **ưu tiên mã ứng dụng** (`WEB-INF/classes`, rồi JAR trong `WEB-INF/lib`) trước các thư viện Common cho nhiều class ứng dụng. Đây là cách *webapp-first* (hay delegate=false theo cấu hình Loader phổ biến), khác với parent-first của nhiều loader Java thông thường.

Tuy nhiên, có ngoại lệ quan trọng: class nền tảng Java và các API mà container phải cung cấp theo specification như Servlet/JSP/EL/WebSocket được nạp theo quy tắc bảo vệ phù hợp. Không diễn giải webapp-first thành quyền thay thế mọi class của Tomcat.

Ví dụ một cùng tên `com.example.contract.OrderEvent` nằm trong:

~~~text
$CATALINA_BASE/lib/contracts.jar
$CATALINA_BASE/webapps/orders/WEB-INF/lib/contracts.jar
~~~

Common loader có thể định nghĩa một bản từ `lib/contracts.jar`. Webapp loader của orders có thể định nghĩa một bản khác từ JAR của chính webapp. **Cả hai lớp cùng tên có thể cùng tồn tại**.

### 3.2. Có nên bật delegate=true?

Tomcat hỗ trợ cấu hình `<Loader delegate="true" />` trong Context để thay đổi quy tắc delegation cho WebappClassLoader. Khi đó, loader có thể ưu tiên parent trước với nhiều class hơn.

Không nên bật `delegate=true` như giải pháp đầu tiên khi gặp ClassCastException. Nó có thể chỉ khiến ứng dụng chọn bản thư viện khác, che giấu duplicate JAR và làm xuất hiện `NoSuchMethodError`, `LinkageError` hoặc lỗi không tương thích phiên bản. Cách sửa bền vững là xác định **một chủ sở hữu của API/type được chia sẻ** rồi đóng gói dependency theo ranh giới đó.

## 4. Ba tình huống điển hình trong Tomcat

### 4.1. Trùng contract JAR giữa Common và WEB-INF/lib

Giả sử thư viện `contracts.jar` định nghĩa:

~~~java
package com.example.contract;

public class OrderEvent {
    private final String orderId;

    public OrderEvent(String orderId) {
        this.orderId = orderId;
    }

    public String orderId() {
        return orderId;
    }
}
~~~

Thư viện `shared-service.jar` ở Common loader tạo một `OrderEvent` theo bản `contracts.jar` ở Common. Ứng dụng orders đồng thời đóng gói bản `contracts.jar` trong `WEB-INF/lib` rồi nạp `OrderEvent` từ webapp loader.

~~~mermaid
flowchart LR
    COM[Common loader] --> C1[OrderEvent in common contracts.jar]
    COM --> S[Shared service]
    WEB[Orders webapp loader] --> C2[OrderEvent in WEB-INF/lib/contracts.jar]
    S -->|returns Object created as C1| CAST[Webapp cast to C2]
    C2 --> CAST
    CAST --> EX[ClassCastException]
~~~

Đường truyền đối tượng là yếu tố kích hoạt: nếu hai loader chỉ giữ hai class riêng mà không trao đổi object, lỗi có thể chưa xuất hiện. Khi ứng dụng cố cast object được tạo dưới loader Common thành class do webapp loader định nghĩa, cast thất bại.

**Hướng sửa:** Đưa contract API cần dùng xuyên ranh giới về một loader chung, loại bản duplicate khỏi phạm vi không nên sở hữu, và bảo đảm phía tạo lẫn phía nhận tham chiếu cùng một `Class`. Không di chuyển tất cả dependency ứng dụng lên Common một cách máy móc.

### 4.2. Hai web application trao đổi object trực tiếp

Giả sử `orders.war` và `reports.war` đều chứa:

~~~text
WEB-INF/lib/contracts.jar
~~~

Mỗi Context có classloader riêng. `com.example.contract.OrderEvent` trong orders và class cùng tên trong reports có thể là hai runtime type khác nhau. Một object đi từ Context orders sang reports thông qua API bridge, registry toàn cục hoặc mã container-level sẽ không tự động cast sang class của reports.

Đây là lý do Tomcat cố ý cô lập các webapp. Nếu cần giao tiếp giữa các ứng dụng, ưu tiên HTTP API, messaging hoặc định dạng dữ liệu trung lập (JSON, Protocol Buffers, Avro...) theo hợp đồng rõ ràng. Bên nhận sẽ deserialize dữ liệu thành type **do chính loader của nó định nghĩa**.

Chỉ chia sẻ Java object trực tiếp khi kiến trúc thực sự đòi hỏi và có một contract type được định nghĩa ở loader chung. Việc bật `crossContext` trong Tomcat không hợp nhất classloader của hai Context.

### 4.3. Reload/redeploy làm đổi class identity

Một trường hợp khó phát hiện xảy ra sau khi deploy phiên bản mới:

~~~text
Before redeploy:
  com.example.contract.OrderEvent @ WebappClassLoader#old

After redeploy:
  com.example.contract.OrderEvent @ WebappClassLoader#new
~~~

Dù cả hai trỏ tới cùng đường dẫn JAR và bytecode giống nhau, `#old` khác `#new`. Một object còn sống từ lần triển khai trước có thể không cast được thành type của lần triển khai mới.

Vì sao object cũ còn tồn tại?

- Thread do ứng dụng tạo chưa dừng, giữ reference tới class hoặc callback cũ.
- ThreadLocal/MDC trên worker thread không được cleanup.
- MBean, timer, scheduler, logging appender hoặc listener đăng ký toàn cục chưa được gỡ.
- Cache/registry `static` ở thư viện được Common loader nạp giữ object của webapp.
- Plugin manager hoặc background executor giữ instance có classloader cũ.

Ngoài ClassCastException, kiểu leak này còn làm heap tăng qua mỗi lần redeploy. Khởi động lại Tomcat có thể làm triệu chứng tạm biến mất nhưng không sửa được nguyên nhân quản lý vòng đời.

## 5. Thí nghiệm Java: cùng tên, cùng bytecode, khác kiểu

Thí nghiệm sau dùng Java thuần để tái hiện cơ chế trước khi xét Tomcat. Nó tạo hai URLClassLoader độc lập, cùng nạp một file `Payload.class`.

### 5.1. Class dùng chung

Tạo file `src/com/example/dto/Payload.java`:

~~~java
package com.example.dto;

public class Payload {
    public Payload() {
    }

    public String value() {
        return "hello";
    }
}
~~~

### 5.2. Chương trình dùng hai classloader

Tạo `ClassIdentityDemo.java`:

~~~java
import java.net.URL;
import java.net.URLClassLoader;
import java.nio.file.Path;

public class ClassIdentityDemo {
    public static void main(String[] args) throws Exception {
        URL classes = Path.of("classes").toAbsolutePath().toUri().toURL();
        URL[] classpath = { classes };

        try (URLClassLoader loaderA = new URLClassLoader(classpath, null);
             URLClassLoader loaderB = new URLClassLoader(classpath, null)) {

            Class<?> typeA = Class.forName(
                    "com.example.dto.Payload", true, loaderA);
            Class<?> typeB = Class.forName(
                    "com.example.dto.Payload", true, loaderB);

            Object valueFromA = typeA.getDeclaredConstructor().newInstance();

            System.out.println("Same name: " +
                    typeA.getName().equals(typeB.getName()));
            System.out.println("Same Class object: " + (typeA == typeB));
            System.out.println("B accepts A: " + typeB.isInstance(valueFromA));
            System.out.println("Defining A: " + typeA.getClassLoader());
            System.out.println("Defining B: " + typeB.getClassLoader());

            try {
                typeB.cast(valueFromA);
            } catch (ClassCastException exception) {
                System.out.println("Expected ClassCastException:");
                exception.printStackTrace(System.out);
            }
        }
    }
}
~~~

Lưu ý: truyền `null` làm parent cho URLClassLoader trong ví dụ để hai loader chỉ chia sẻ các class nền tảng qua bootstrap, không ủy quyền cho application classloader đang chạy demo. Đây là thiết lập phục vụ thí nghiệm, không phải đề xuất cấu hình parent loader cho ứng dụng production.

### 5.3. Compile và chạy

Từ thư mục chứa `src` và `ClassIdentityDemo.java`:

~~~bash
mkdir -p classes
javac -d classes src/com/example/dto/Payload.java
javac ClassIdentityDemo.java
java ClassIdentityDemo
~~~

Kết quả cốt lõi dự kiến:

~~~text
Same name: true
Same Class object: false
B accepts A: false
Defining A: java.net.URLClassLoader@...
Defining B: java.net.URLClassLoader@...
Expected ClassCastException:
java.lang.ClassCastException: ...
~~~

Mã hash và chuỗi thông báo thay đổi theo JVM. `typeB.cast(valueFromA)` thất bại dù cả hai loader dùng **cùng file** `Payload.class`. Thí nghiệm chứng minh vấn đề nằm ở định danh classloader, không nhất thiết nằm ở sự khác nhau giữa hai phiên bản JAR.

### 5.4. Thử thay đổi và dự đoán

Nếu cả `typeA` và `typeB` được nạp qua cùng `loaderA`, chúng tham chiếu tới cùng `Class` và `typeB.isInstance(valueFromA)` là true. Nếu `loaderB` là child của `loaderA` và ủy quyền yêu cầu nạp `Payload` cho parent, nó cũng có thể nhận đúng `Class` do `loaderA` định nghĩa. Tuy nhiên, nếu child tự định nghĩa lại class thay vì delegate, ta lại có hai type khác nhau.

Điều này cũng giải thích vì sao việc thay đổi delegation có thể làm triệu chứng đổi đi, nhưng **loại bỏ duplicate definition và thống nhất ownership** mới là mục tiêu thiết kế.

## 6. Ranh giới API/implementation: thiết kế đúng để chia sẻ object

Khi plugin hoặc service thuộc loader khác cần tương tác với ứng dụng, nên xác định nơi đặt **contract** trước khi quyết định đặt implementation.

Một mô hình:

~~~text
Tomcat Common loader
  ├── plugin-api.jar             (interface/DTO thật sự cần chia sẻ)
  └── plugin-manager.jar         (quản lý vòng đời plugin)

Orders WebappClassLoader
  ├── WEB-INF/classes           (ứng dụng)
  └── WEB-INF/lib/orders-impl.jar

Reports WebappClassLoader
  ├── WEB-INF/classes           (ứng dụng khác)
  └── WEB-INF/lib/reports-impl.jar
~~~

Trong mô hình này, nếu một interface như `com.example.spi.TaskHandler` nằm ở Common và **không bị định nghĩa lặp** trong webapp, implementation ở webapp có thể implement chính interface đó. Interface do Common loader định nghĩa trở thành hợp đồng kiểu duy nhất khi trao đổi với mã ở Common.

Tuy vậy, các class implementation thuộc webapp không nên bị giữ vô thời hạn trong singleton ở Common. Registry cần hủy đăng ký và xóa tham chiếu khi Context dừng, nếu không classloader của ứng dụng không được garbage collect khi redeploy.

Khi không cần tương tác qua Java object trực tiếp, cách ít ràng buộc classloader hơn là dùng DTO thuần ở ranh giới dịch vụ: một bên serialize thành JSON hoặc một định dạng hợp đồng, bên kia parse thành object của loader riêng. Không coi serialization là cách vượt kiểm tra kiểu tùy tiện; vẫn phải xác thực dữ liệu và áp dụng schema/version phù hợp.

## 7. Chẩn đoán ngay tại vị trí xảy ra phép cast

Khi gặp lỗi trong thực tế, nên thu thập **hai đối tượng `Class<?>` ở hai phía của phép cast**, không chỉ nhìn vào tên class trong exception.

Giả sử một service trả về `Object value`, còn Servlet muốn sử dụng `OrderEvent`:

~~~java
Object value = sharedService.loadEvent();
Class<?> actualType = value.getClass();
Class<?> expectedType = OrderEvent.class;

System.out.println("Actual name: " + actualType.getName());
System.out.println("Expected name: " + expectedType.getName());
System.out.println("Same runtime type: " + (actualType == expectedType));
System.out.println("Assignable: " +
        expectedType.isAssignableFrom(actualType));
System.out.println("Instance: " + expectedType.isInstance(value));

System.out.println("Actual loader: " + actualType.getClassLoader());
System.out.println("Expected loader: " + expectedType.getClassLoader());
~~~

Nếu tên giống nhau nhưng `actualType == expectedType` là false, hãy tiếp tục tìm nguồn định nghĩa. `isAssignableFrom` và `isInstance` phản ánh quan hệ kiểu thật: một subclass có thể được chấp nhận mà không cần cùng `Class` object, nhưng hai class cùng tên do hai loader độc lập định nghĩa thường không có quan hệ gán kiểu đó.

### 7.1. Ghi nguồn bytecode bằng CodeSource

JVM thường cho phép truy ra URL của class hoặc JAR đã định nghĩa một class qua protection domain:

~~~java
import java.security.CodeSource;
import java.security.ProtectionDomain;

public final class ClassOrigin {
    private ClassOrigin() {
    }

    public static void print(String label, Class<?> type) {
        ClassLoader loader = type.getClassLoader();
        ProtectionDomain domain = type.getProtectionDomain();
        CodeSource source = domain == null ? null : domain.getCodeSource();

        System.out.println("== " + label + " ==");
        System.out.println("name: " + type.getName());
        System.out.println("class identity: " +
                System.identityHashCode(type));
        System.out.println("defining loader: " + loader);
        System.out.println("loader identity: " +
                (loader == null ? "bootstrap" :
                        System.identityHashCode(loader)));
        System.out.println("code source: " +
                (source == null ? "unknown" : source.getLocation()));
    }
}
~~~

Sử dụng ở hai phía:

~~~java
ClassOrigin.print("actual", value.getClass());
ClassOrigin.print("expected", OrderEvent.class);
~~~

Kết quả có thể tương tự:

~~~text
== actual ==
name: com.example.contract.OrderEvent
defining loader: java.net.URLClassLoader@9a3b...
code source: file:/opt/tomcat/lib/contracts.jar

== expected ==
name: com.example.contract.OrderEvent
defining loader: ParallelWebappClassLoader
code source: file:/opt/tomcat/webapps/orders/WEB-INF/lib/contracts.jar
~~~

Đây chỉ là ví dụ kết quả. `CodeSource` có thể bằng null; class sinh động, class bootstrap hoặc các chế độ classloading đặc biệt không nhất thiết có URL nguồn thuận tiện. Với security policy hạn chế, truy vấn protection domain cũng có thể bị giới hạn. Hãy xử lý trường hợp không có nguồn và không để code diagnostic làm hỏng request.

Khi ghi log production, nên dùng logger có request ID thay vì `System.out`. Không gửi đường dẫn nội bộ, đường dẫn secret hoặc thông tin triển khai chi tiết trở lại HTTP response cho client.

### 7.2. So sánh loader từ chính type, không chỉ TCCL

Có thể xem thread context classloader (TCCL):

~~~java
ClassLoader tccl = Thread.currentThread().getContextClassLoader();
System.out.println("TCCL: " + tccl);
~~~

TCCL là loader mà framework/SPI có thể dùng để tìm class và resource trong bối cảnh thread hiện tại. Nó **không nhất thiết** là defining loader của `value.getClass()` hoặc `OrderEvent.class`. Vì vậy, log TCCL hữu ích để tìm nguyên nhân discovery nhưng không thay thế kiểm tra hai runtime type thực tế.

### 7.3. Liệt kê resource cùng tên

Một class có thể xuất hiện ở nhiều URL. Để tìm resource class có thể nhìn thấy từ một loader:

~~~java
import java.net.URL;
import java.util.Enumeration;

ClassLoader loader = Thread.currentThread().getContextClassLoader();
String resource = "com/example/contract/OrderEvent.class";
Enumeration<URL> locations = loader.getResources(resource);

while (locations.hasMoreElements()) {
    System.out.println(locations.nextElement());
}
~~~

Nếu có nhiều URL, đó là tín hiệu cần kiểm tra duplicate class/JAR. Tuy nhiên, `getResources` chỉ liệt kê tài nguyên mà loader hiện tại có thể nhìn thấy theo thuật toán tìm kiếm của nó; nó **không chứng minh** một đối tượng cụ thể đã được định nghĩa từ URL nào. Để xác nhận nguồn của object, dùng `value.getClass()` và `CodeSource` như trên.

## 8. Kiểm tra nội dung WAR và thư viện dùng chung

Trong Tomcat độc lập, cần xem xét ít nhất ba nơi:

~~~text
$CATALINA_BASE/lib/
$CATALINA_HOME/lib/
<deployed-app>/WEB-INF/lib/
~~~

Các đường dẫn thực tế phụ thuộc `catalina.properties`, `common.loader`, CATALINA_BASE/CATALINA_HOME và cấu hình Host. Một số ứng dụng dùng `WEB-INF/classes` hoặc JAR được cung cấp bằng custom resource set; cần đưa các nguồn này vào kiểm kê nếu chúng xuất hiện trong log.

### 8.1. Kiểm tra JAR trong WAR

Liệt kê file của WAR:

~~~bash
jar tf orders.war
~~~

Tìm dấu hiệu dependency trùng:

~~~bash
jar tf orders.war | grep 'WEB-INF/lib/.*contracts.*\.jar'
~~~

Trên Windows PowerShell:

~~~powershell
jar tf orders.war | Select-String 'WEB-INF/lib/.*contracts.*\.jar'
~~~

`jar tf` chỉ liệt kê entry của archive, chưa kiểm tra class bên trong mỗi JAR lồng nhau. Nếu cần kiểm tra cụ thể, giải nén WAR vào thư mục kiểm tra riêng rồi xem nội dung JAR:

~~~bash
mkdir -p inspect-war
cd inspect-war
jar xf ../orders.war
jar tf WEB-INF/lib/contracts.jar | grep 'com/example/contract/OrderEvent.class'
~~~

Chỉ dùng thư mục kiểm tra tách biệt; đừng giải nén đè vào thư mục Context đang chạy. Với executable JAR Spring Boot, class và dependency thường nằm trong `BOOT-INF/classes` và `BOOT-INF/lib`, nên đường dẫn kiểm tra khác WAR truyền thống.

### 8.2. Kiểm tra thư viện cấp Tomcat

Ví dụ Linux:

~~~bash
find "$CATALINA_BASE/lib" "$CATALINA_HOME/lib" \
  -type f -name '*.jar' -print
~~~

Nếu hai biến trỏ cùng vị trí, kết quả có thể bị lặp; cần xử lý khi tổng hợp. Không chỉ tìm tên `contracts.jar`: hai JAR tên khác nhau vẫn có thể chứa cùng file `com/example/contract/OrderEvent.class`.

Tìm nguồn class theo `CodeSource` là bước nhanh nhất nếu có thể tái hiện. Sau đó kiểm tra xem tại sao JAR ấy hiện diện trong phạm vi loader đó.

### 8.3. Kiểm tra cây dependency của Maven và Gradle

Với Maven:

~~~bash
mvn dependency:tree
mvn dependency:tree -Dincludes=com.example:contracts
~~~

Với Gradle:

~~~bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency contracts --configuration runtimeClasspath
~~~

Đây là lệnh minh họa dùng khi làm việc trong dự án thật; cấu hình runtime và dependency coordinates phải phù hợp build tool. Cây dependency giúp phát hiện các đường dẫn transitive, nhưng **không liệt kê** đầy đủ JAR đã được quản trị viên đặt thủ công trong Tomcat Common loader. Vì vậy luôn so sánh cả artifact build và môi trường runtime.

Nếu một dependency chỉ cần thiết ở runtime do Tomcat cung cấp, scope `provided` trong Maven hoặc cấu hình tương ứng của Gradle có thể giúp tránh đóng gói trùng vào WAR. Chỉ đánh dấu `provided` khi đã xác nhận container thực sự cung cấp dependency phù hợp ở môi trường đích; nếu không ứng dụng có thể gặp `ClassNotFoundException`.

## 9. Phân biệt lỗi classloader với lỗi phiên bản API

Các lỗi sau có thể liên quan classpath/classloader nhưng biểu hiện khác nhau:

| Ngoại lệ hoặc triệu chứng | Nguyên nhân điển hình | Kiểm tra đầu tiên |
|---|---|---|
| `ClassCastException: X cannot be cast to X` | Hai runtime class cùng binary name nhưng khác defining loader | Log `actual.getClassLoader()` và `expected.getClassLoader()` |
| `ClassCastException: X cannot be cast to Y` | Type không tương thích; có thể không liên quan duplicate loader | Kiểm tra inheritance/interface và loader nếu nghi ngờ |
| `NoClassDefFoundError` / `ClassNotFoundException` | Class không tìm được hoặc không thể khởi tạo/link đúng | Nguồn class, dependency bị thiếu và lỗi nguyên nhân |
| `NoSuchMethodError` | Code đang chạy với binary API khác bản dùng lúc biên dịch | Dependency version và bytecode thực tế |
| `LinkageError: loader constraint violation` | Các type được nạp ở ranh giới loader vi phạm ràng buộc liên kết | Type trong method signature, defining loader mỗi bên |
| `ServiceConfigurationError: ... not a subtype` | Provider SPI không implement cùng runtime interface mà consumer mong đợi | API của provider/consumer và service file |
| `IllegalArgumentException: argument type mismatch` khi reflection | Argument runtime không tương thích tham số method; có thể liên quan loader | `Method.getParameterTypes()` và `arg.getClass()` |
| Lỗi chỉ xuất hiện sau redeploy | Classloader cũ vẫn bị giữ bởi thread/cache/registry | Classloader identity trước/sau deploy và tham chiếu tồn tại |

Đừng sửa tất cả bằng cách tăng version của một thư viện. Một `NoSuchMethodError` có thể được giải quyết bằng version alignment; trong khi `X cannot be cast to X` đòi hỏi xác định ai định nghĩa type và object đi qua boundary nào.

### 9.1. Vì sao lỗi có thể xuất hiện trễ?

Tomcat có thể deploy thành công dù tồn tại duplicate class. JVM chỉ thực sự kiểm tra một số quan hệ kiểu khi code thực hiện cast, truy cập method, link signature hoặc framework load provider. Do đó cùng WAR có thể chạy nhiều giờ rồi mới lỗi khi một chức năng hiếm gặp gọi plugin hoặc cache trả object đến từ loader khác.

Hãy tìm **đường truyền object tới vị trí cast**, không chỉ tìm duplicate JAR. Hỏi: ai tạo object, ai giữ object, ai gọi method, ai chọn loader cho expected type? Hai câu trả lời "cùng tên class" và "cùng file JAR" chưa đủ giải thích tại sao object vượt qua boundary.

## 10. TCCL, SPI và framework discovery

Nhiều framework sử dụng thread context classloader để tìm provider và resource. Ví dụ `ServiceLoader`:

~~~java
import java.util.ServiceLoader;

ServiceLoader<TaskHandler> providers =
        ServiceLoader.load(TaskHandler.class);

for (TaskHandler provider : providers) {
    provider.handle();
}
~~~

Trong ví dụ này, `TaskHandler.class` là **type contract** mà consumer mong đợi. `ServiceLoader` có thể dùng TCCL để phát hiện provider; nhưng class implement contract vẫn phải implement **chính runtime interface** của `TaskHandler.class`. Nếu plugin loader nạp thêm một bản `TaskHandler`, provider có thể bị đánh giá không phải subtype.

Một số hệ thống plugin chủ động đặt TCCL khi chạy mã plugin:

~~~java
Thread thread = Thread.currentThread();
ClassLoader previous = thread.getContextClassLoader();
try {
    thread.setContextClassLoader(pluginLoader);
    // Chạy hoạt động discovery/callback theo hợp đồng plugin.
} finally {
    thread.setContextClassLoader(previous);
}
~~~

Thay TCCL có thể thay đổi việc **tìm** provider/resource; nó không biến các class cùng tên thuộc hai loader thành cùng kiểu. Luôn khôi phục TCCL trong `finally` vì Tomcat tái sử dụng worker thread. Không giữ TCCL trỏ đến loader cũ sau undeploy, vì điều đó có thể cản trở garbage collection.

### 10.1. Dynamic proxy và reflection

Java dynamic proxy được tạo dựa trên interface `Class` cụ thể và một classloader. Nếu consumer nghĩ tới interface cùng tên nhưng do loader khác định nghĩa, `instanceof` hoặc cast có thể thất bại. Tương tự, reflection có thể tìm được một method có tên đúng nhưng tham số nhận một `Class` khác identity với argument thực tế.

Khi debug proxy, log:

- Các interface từ `proxy.getClass().getInterfaces()`.
- Defining loader của proxy class và từng interface.
- Runtime class của object/argument truyền vào.
- Những method signature thực tế từ `Method.getParameterTypes()`.

Không cố sửa bằng `Class.forName` ở loader bất kỳ rồi ép kiểu tiếp; hãy xác định contract type mà cả hai phía cần chia sẻ.

## 11. Reload, undeploy và memory leak

Tomcat có cơ chế tạo WebappClassLoader mới cho một lần triển khai mới. Classloader cũ chỉ có thể được garbage collect khi không còn object, thread hoặc registry giữ tham chiếu tới classloader đó hay các class/object mà nó định nghĩa.

Ví dụ nguy cơ:

~~~java
// Mã ứng dụng được gọi khi Context khởi động:
GlobalRegistry.register(new OrderEventListener());
~~~

Nếu `GlobalRegistry` được Common loader định nghĩa và giữ listener trong `static List`, registry sống lâu hơn Context. Khi redeploy, listener cũ vẫn được giữ trong Common registry và classloader cũ không được giải phóng.

Hướng quản lý vòng đời:

~~~java
public class AppLifecycleListener implements ServletContextListener {
    private OrderEventListener listener;

    @Override
    public void contextInitialized(ServletContextEvent event) {
        listener = new OrderEventListener();
        GlobalRegistry.register(listener);
    }

    @Override
    public void contextDestroyed(ServletContextEvent event) {
        if (listener != null) {
            GlobalRegistry.unregister(listener);
            listener = null;
        }
    }
}
~~~

Ví dụ giả định registry có API `unregister` và implementation thread-safe. Trong ứng dụng thật, cần đảm bảo registry không giữ tham chiếu sau khi remove và không có callback đang chạy. Các tài nguyên khác như executor, timer, MBean, shutdown hook, JDBC driver đăng ký thủ công, ThreadLocal và logging listener cũng phải được cleanup theo quyền sở hữu.

Tomcat có thể phát hiện hoặc cảnh báo một số leak của webapp classloader, nhưng không thể sửa hết lỗi ứng dụng tự đăng ký callback vào hệ thống bên ngoài. Nếu lỗi chỉ xảy ra sau vài lần redeploy và biến mất khi restart cả JVM, đặc biệt nên kiểm tra classloader cũ và tham chiếu còn sống.

### 11.1. Không giữ HttpServletRequest hoặc webapp object trong static global

Một field `static` thuộc class do **webapp loader** định nghĩa chỉ tồn tại trong phạm vi loader ấy; sau redeploy sẽ có bản static field mới. Tuy nhiên, một field `static` thuộc class do **Common loader** định nghĩa sống lâu theo Tomcat process và có thể giữ object của bất kỳ webapp nào. Đây là khác biệt quan trọng khi phân tích memory leak.

Không đăng ký request, response, session object hoặc bean của webapp vào cache/registry toàn JVM nếu không có giới hạn vòng đời rõ ràng. Nếu cần lưu metadata, ưu tiên identifier hoặc dữ liệu bất biến không giữ reference tới object/classloader của ứng dụng.

## 12. Chiến lược sửa lỗi theo từng nguyên nhân

| Nguyên nhân đã xác nhận | Hướng sửa ưu tiên | Điều cần tránh |
|---|---|---|
| Contract JAR bị đóng gói ở cả Common và WAR | Chọn một loader chủ sở hữu contract, loại bản không cần thiết và kiểm thử cả hai phía | Chỉ đổi tên JAR hoặc bật delegate tùy tiện |
| Hai WAR trao đổi Java object trực tiếp | Dùng API/message có schema hoặc contract đặt ở loader chung có kiểm soát | Coi crossContext là cơ chế hợp nhất classloader |
| Provider SPI có bản interface riêng | Đặt interface contract ở loader có thể chia sẻ và tránh duplicate API trong provider | Chỉ đổi TCCL mà không kiểm tra `provider instanceof interface` |
| Plugin loader tự nạp lại API parent | Cấu hình plugin loader delegate API cho parent; chỉ cô lập implementation | Parent=null cho mọi class mà không có allowlist |
| Webapp loader cũ còn tồn tại sau redeploy | Hủy callback, registry, thread, MBean và ThreadLocal khi stop | Restart JVM làm giải pháp duy nhất |
| Dependency transitive kéo thêm một API cũ | Loại trừ dependency trùng và dùng version phù hợp với owner | Dựa vào thứ tự file JAR may rủi |
| `javax.servlet` và `jakarta.servlet` lẫn lộn | Chọn đúng Tomcat/Servlet generation và build lại dependency | Cast/đổi tên package thủ công tại runtime |

### 12.1. Chọn nơi đặt contract type

Trong ứng dụng độc lập không cần giao tiếp Java object với container plugin hoặc webapp khác, thường để domain class **bên trong WAR** là đơn giản và an toàn nhất. Không có lý do đưa toàn bộ domain/library lên Common.

Trong hệ thống plugin do container quản lý, contract API dùng xuyên boundary có thể được đặt ở Common. Khi đó, webapp dùng contract do Common cung cấp, còn implementation và dependency nội bộ vẫn thuộc webapp. Quyết định này đòi hỏi quản lý version chặt chẽ: một nâng cấp contract ở Common có thể ảnh hưởng nhiều ứng dụng.

Trong kiến trúc nhiều service, ưu tiên hợp đồng qua mạng và một schema có version; đó là cách cô lập version và lifecycle giữa các JVM/Context tốt hơn.

### 12.2. Đồng bộ code và cấu hình deploy

Giải pháp thực sự thường cần cả thay đổi build và thay đổi hạ tầng:

1. Cập nhật POM/Gradle để dependency scope/exclusion đúng.
2. Kiểm tra artifact sau build không còn copy trùng ngoài dự định.
3. Kiểm tra Common lib của đúng CATALINA_BASE/CATALINA_HOME đang chạy.
4. Nếu thay JAR ở Common loader, lên kế hoạch restart Tomcat vì class đã được nạp trong JVM không tự được thay thế chỉ bằng copy file.
5. Nếu chỉ thay WAR, redeploy Context theo quy trình và đảm bảo cleanup.
6. Kiểm tra lại `ClassOrigin` hoặc log tương đương trên runtime mới.

Không copy đè JAR khi nó đang được JVM sử dụng rồi kết luận class mới đã có hiệu lực. Trạng thái runtime phụ thuộc những class đã nạp, loader lifetime và chính sách deploy.

## 13. Quy trình xử lý sự cố trên production

Khi một `ClassCastException` cùng tên xuất hiện trong Tomcat:

1. **Ghi nhận bối cảnh:** timestamp, Context path, artifact version, request ID, stack trace và việc có redeploy/restart gần đây không.
2. **Xác định cast boundary:** dòng code/framework thực hiện cast và object nào đi vào từ plugin, JNDI, callback, cache, Webapp khác hoặc lớp dùng chung.
3. **Log hai runtime type:** `actual.getClass()`, expected `Class`, defining loader và CodeSource của cả hai.
4. **Kiểm kê JAR:** so sánh `WEB-INF/classes`, `WEB-INF/lib`, Common lib và classloader tùy biến; kiểm tra đường dẫn lẫn phiên bản.
5. **Kiểm tra dependency tree:** tìm bản transitively included, shading không nhất quán, exclusion hoặc scope sai.
6. **Kiểm tra lifecycle:** nếu lỗi chỉ xảy ra sau redeploy, tìm worker thread/callback/registry giữ object từ classloader cũ.
7. **Sửa ownership:** để contract có một runtime owner hoặc chuyển giao tiếp sang dữ liệu trung lập; không chỉ thay đổi thứ tự classpath.
8. **Thử nghiệm:** build lại, deploy staging, thực hiện đúng luồng gây lỗi và thử reload/redeploy nhiều lần nếu có nguy cơ leak.
9. **Xác minh production:** đối chiếu loader identity mới, tỷ lệ lỗi, heap sau redeploy và phiên bản artifact trên mọi node.

Không bật class loading debug log tràn lan trong production lâu dài. Nếu cần log JVM class loading, tùy JDK có thể dùng `-verbose:class` hoặc cơ chế unified logging như `-Xlog:class+load=info`; hãy áp dụng ở staging hoặc trong một khoảng chẩn đoán có kiểm soát vì log có thể rất lớn.

### 13.1. Ví dụ tình huống điều tra

Một API `/orders/export` chạy bình thường lúc mới deploy. Sau ba lần redeploy, API đôi khi báo:

~~~text
com.example.export.ExportJob cannot be cast to
com.example.export.ExportJob
~~~

Khi thu log, actual type đến từ `ParallelWebappClassLoader@old`, expected type đến từ `ParallelWebappClassLoader@new`. Điều tra thấy scheduler cũ chưa dừng và vẫn gửi `ExportJob` vào một registry cấp Common.

Giải pháp là dừng scheduler ở `contextDestroyed`, hủy đăng ký listener/registry, xóa queue giữ object cũ và bảo đảm lần redeploy mới không nhận dữ liệu Java object từ loader cũ. Thay một JAR bằng bản giống hệt sẽ không sửa vấn đề này vì bytecode không phải nguồn gây khác identity.

### 13.2. Khi nào cần thread dump hoặc heap analysis?

Nếu nghi classloader leak sau redeploy, thread dump giúp tìm thread do ứng dụng cũ tạo còn chạy hoặc đang chờ. Heap analysis (khi được phép và đã đánh giá chi phí) giúp tìm đường tham chiếu giữ WebappClassLoader cũ, ví dụ static registry, timer, executor hoặc ThreadLocal. Một heap dump có thể chứa dữ liệu nhạy cảm, vì vậy cần bảo vệ theo chính sách vận hành và không thu thập tùy tiện.

Để khẳng định đã sửa, cần xác minh loader cũ không còn bị giữ sau khi Context dừng và hệ thống đã có cơ hội garbage collect. Không chỉ kiểm tra việc exception biến mất trong một request.

## 14. Các bẫy và cách hiểu sai

**“Hai class có cùng checksum, chắc chắn ép kiểu được.”** Sai. Bytecode giống nhau không thay đổi danh tính defining loader.

**“Tên class giống nên ClassCastException là bug của JVM.”** Sai. JVM cố ý cô lập class theo loader. Cơ chế này cho phép hai webapp dùng các version khác nhau trong cùng Tomcat.

**“Bật delegate=true luôn sửa được.”** Không chắc. Nó có thể chuyển lỗi sang version/API không tương thích và phá cô lập ứng dụng.

**“TCCL đang là webapp loader nên object cũng do loader đó tạo.”** Không nhất thiết. Phải xem `object.getClass().getClassLoader()`.

**“Mọi lỗi classloader đều do hai JAR khác version.”** Không. Cùng một bytecode có thể sinh hai class khác nhau; version mismatch cũng có thể tạo ra lỗi khác như `NoSuchMethodError`.

**“Lỗi biến mất sau restart Tomcat nghĩa là đã sửa.”** Không. Restart xóa classloader cũ, registry và thread, nên có thể che giấu leak chỉ xuất hiện qua các lần redeploy.

**“Dùng reflection hoặc ép qua Object sẽ vượt qua cast.”** Không. Reflection, `Class.cast` và method invocation cuối cùng vẫn kiểm tra tính tương thích của runtime type. Ép qua `Object` không thay đổi class identity.

**“Đặt tất cả JAR trong Common để chia sẻ sẽ tốt hơn.”** Không. Điều này làm nhiều ứng dụng phụ thuộc chung version và tăng rủi ro xung đột, leak, lỗi bảo mật hoặc nâng cấp dây chuyền.

**“Mọi object có cùng interface tên giống nhau đều giao tiếp được.”** Không. Interface `com.example.spi.TaskHandler` cũng phải là cùng runtime interface được định nghĩa ở cùng loader.

## 15. Thực hành kiểm chứng

### Bài tập 1: Chứng minh class identity

Chạy chương trình `ClassIdentityDemo` ở mục 5. Dự đoán trước các giá trị của `typeA.getName().equals(typeB.getName())`, `typeA == typeB` và `typeB.isInstance(valueFromA)`, rồi giải thích vì sao ba kết quả không mâu thuẫn.

Tiếp theo, sửa chương trình để nạp cả hai type bằng `loaderA`. So sánh kết quả. Thử cấu hình `loaderB` ủy quyền cho `loaderA`, rồi nêu điều kiện để class được định nghĩa một lần.

### Bài tập 2: Xử lý duplicate contract JAR

Giả lập hai bản `contracts.jar`: một trong `$CATALINA_BASE/lib`, một trong `orders.war/WEB-INF/lib`. Xác định nơi sẽ đặt contract nếu chỉ orders dùng nó; nếu một plugin cấp Common cần trao đổi object với orders thì lựa chọn có gì khác? Giải thích quyết định bằng class identity và phạm vi dependency.

### Bài tập 3: Chẩn đoán sự cố sau redeploy

Một báo cáo lỗi xuất hiện sau lần reload thứ ba. Thông báo có hai `ParallelWebappClassLoader` khác identity; checksum JAR hai phía giống nhau. Lập kế hoạch thu bằng chứng từ registry, thread, MBean và TCCL; đề xuất cleanup trong lifecycle và cách xác minh loader cũ được giải phóng.

### Bài tập 4: Phân biệt cast và version mismatch

Đối chiếu hai tình huống: (a) `ClassCastException` với cùng binary name và hai loader khác nhau; (b) `NoSuchMethodError` khi gọi method chỉ có ở phiên bản thư viện mới. Với mỗi trường hợp, xác định log cần thu, nguồn JAR phải kiểm tra và giải pháp nào có khả năng tác dụng.

## 16. Checklist để phòng tránh

- Xác định đúng phạm vi owner của mỗi contract API trước khi đóng gói JAR.
- Không đặt tùy tiện cùng contract JAR ở cả Common và WEB-INF/lib khi object phải đi qua hai loader.
- Giữ dependency nội bộ ứng dụng trong WEB-INF/lib; chỉ chia sẻ ở Common khi cần thiết và quản lý version tập trung.
- Kiểm tra Maven/Gradle dependency tree và **nội dung artifact build thực tế**.
- Với plugin/SPI, đảm bảo interface phía provider và consumer là cùng runtime `Class`.
- Với nhiều WAR, ưu tiên HTTP/message và schema thay cho chia sẻ domain object trực tiếp.
- Không coi TCCL và CodeSource là danh tính class; luôn đối chiếu defining loader.
- Không dùng `delegate=true` như bản vá tổng quát.
- Cleanup thread, ThreadLocal, scheduler, listener, MBean và registry khi Context dừng.
- Test cả startup mới lẫn reload/redeploy nhiều lần nếu có callback hoặc mã dùng chung.
- Khi debug, lưu stack trace, actual/expected `Class`, loader identity, CodeSource và artifact version.
- Sau sửa lỗi, xác nhận duplicate definition đã được loại bỏ hoặc được cô lập có chủ đích.

## 17. Ghi nhớ

**Với JVM, một class không chỉ là tên `com.example.Type`; đó là cặp (binary name, defining classloader).** Vì vậy, hai class trùng tên và trùng bytecode vẫn không ép kiểu được nếu được định nghĩa bởi hai classloader độc lập. Tomcat có Common loader cho các thư viện chia sẻ và WebappClassLoader riêng cho từng Context; mỗi lần redeploy cũng có thể tạo webapp loader mới.

Khi gặp `ClassCastException: X cannot be cast to X`, thu thập `actual.getClass()` và expected `Class`, so sánh defining loader cùng CodeSource, rồi lần theo object crossing boundary. Khắc phục bằng thiết kế contract ownership rõ ràng, loại dependency trùng không cần thiết và cleanup tài nguyên gắn với classloader. Các bước đó xử lý nguyên nhân gốc thay vì chỉ làm triệu chứng tạm biến mất sau restart.
