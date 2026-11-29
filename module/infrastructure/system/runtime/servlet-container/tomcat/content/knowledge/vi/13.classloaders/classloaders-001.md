# Cây classloader của JVM và Tomcat

Classloader là cơ chế JVM dùng để nạp định nghĩa lớp Java khi chương trình cần sử dụng chúng. Trong một ứng dụng Java đơn giản, classpath và classloader hệ thống thường đủ để giải thích cách lớp được tìm thấy. Khi chạy ứng dụng web trên Apache Tomcat, mô hình phức tạp hơn: Tomcat có các classloader dành cho chính container, còn mỗi web application thường có một classloader riêng.

Cây classloader quyết định lớp nào nhìn thấy lớp nào, thư viện nào được chia sẻ giữa các ứng dụng, phiên bản dependency nào được ưu tiên và điều gì xảy ra khi redeploy một ứng dụng. Hiểu đúng cây này giúp xử lý các lỗi như ClassNotFoundException, NoClassDefFoundError, ClassCastException, NoSuchMethodError và classloader leak.

## 1. Classloader giải quyết vấn đề gì?

JVM không nhất thiết nạp tất cả lớp ngay khi khởi động. Khi bytecode tham chiếu đến một kiểu chưa được nạp, JVM yêu cầu một classloader tìm bytecode, định nghĩa lớp và trả về đối tượng Class tương ứng.

Một classloader thường chịu trách nhiệm:

- Tìm bytecode từ thư mục, JAR, module hoặc nguồn khác.
- Định nghĩa lớp trong JVM bằng tên nhị phân và bytecode.
- Áp dụng quy tắc delegation để quyết định hỏi parent loader hay tự tìm lớp.
- Nạp tài nguyên đi kèm theo cơ chế resource lookup.
- Xác định phạm vi nhìn thấy của lớp đối với các thành phần chạy trong ứng dụng.

Ví dụ, khi code tham chiếu đến `java.util.ArrayList` thuộc module `java.base`, JVM thường sử dụng Bootstrap ClassLoader để tìm lớp. Khi code tham chiếu đến `com.example.orders.OrderService`, classloader của ứng dụng cần tìm lớp trong thư mục classes hoặc JAR chứa ứng dụng.

### Class là tên lớp cộng với classloader định nghĩa nó

Một điểm quan trọng của JVM là định danh runtime của một lớp không chỉ dựa vào tên đầy đủ. Có thể hình dung:

~~~text
Runtime type identity = binary class name + defining classloader
~~~

Nếu hai classloader độc lập cùng định nghĩa lớp com.example.shared.Message, JVM xem đó là hai kiểu khác nhau dù tên lớp và bytecode giống hệt nhau. Vì vậy một object do loader A tạo ra không nhất thiết ép kiểu được sang cùng tên lớp do loader B định nghĩa.

Điều này giải thích một số lỗi khó hiểu trong ứng dụng server: hai thư viện cùng có một class name nhưng đến từ các classloader khác nhau, dẫn đến ClassCastException hoặc lỗi tương thích kiểu ở ranh giới giữa các module.

## 2. Cây classloader tiêu chuẩn của JVM

Trên các JVM hiện đại, có thể gặp ba loader nền tảng sau:

| Classloader | Vai trò |
|---|---|
| Bootstrap ClassLoader | Nạp các lớp cốt lõi của Java runtime |
| Platform ClassLoader | Nạp các lớp nền tảng của JDK |
| Application/System ClassLoader | Nạp lớp từ application classpath và các đường dẫn ứng dụng |

Quan hệ khái quát:

~~~text
Bootstrap ClassLoader
        |
        v
Platform ClassLoader
        |
        v
Application / System ClassLoader
        |
        v
Các classloader do ứng dụng hoặc framework tạo
~~~

Bootstrap ClassLoader được triển khai ở mức JVM. Khi gọi Class.getClassLoader() cho một số lớp được nạp bởi bootstrap loader, kết quả có thể là null; điều đó không có nghĩa lớp không có classloader, mà thể hiện loader này không được biểu diễn như một đối tượng ClassLoader Java thông thường.

Platform ClassLoader thay thế khái niệm Extension ClassLoader từ các phiên bản Java cũ. Các thư viện từng được cài trong thư mục extension trước đây không còn được nạp theo cơ chế extension loader ở Java hiện đại.

Application ClassLoader thường là loader mặc định cho lớp trên application classpath. Tên thực tế của implementation có thể là một lớp nội bộ của JDK; không nên phụ thuộc vào tên implementation đó trong logic ứng dụng.

### Parent delegation trong JVM

Mô hình classloader thông thường dùng parent delegation: trước khi tự tìm lớp, loader hỏi parent có thể nạp lớp đó hay không. Cách này giúp các lớp cốt lõi được định nghĩa nhất quán và tránh việc ứng dụng tự thay thế tùy tiện những kiểu nền tảng.

Thuật toán khái quát:

1. Kiểm tra lớp đã được loader này nạp trước đó chưa.
2. Nếu có parent, yêu cầu parent nạp lớp.
3. Nếu parent không tìm thấy lớp, loader hiện tại thử tìm bytecode theo phạm vi của nó.
4. Nếu tìm thấy, loader định nghĩa lớp và trả về đối tượng Class.
5. Nếu không tìm thấy ở mọi nơi, phát sinh ClassNotFoundException tại API nạp lớp tương ứng.

Chi tiết thuật toán có thể thay đổi theo loader cụ thể. Tomcat có classloader web application với quy tắc riêng, nên không thể áp dụng máy móc mô hình parent-first cho mọi lớp trong ứng dụng web.

## 3. Vì sao Tomcat cần nhiều classloader?

Tomcat là servlet container phục vụ nhiều web application trong cùng một JVM. Mỗi ứng dụng có thể mang phiên bản thư viện khác nhau. Ví dụ:

- Ứng dụng A cần thư viện JSON phiên bản 2.x.
- Ứng dụng B vẫn dùng phiên bản 1.x.
- Tomcat cần dùng các lớp nội bộ và API Servlet/Jakarta Servlet tương thích với chính phiên bản container.

Nếu mọi lớp của tất cả ứng dụng được nạp bởi một classloader duy nhất, các thư viện trùng tên dễ xung đột và một ứng dụng có thể nhìn thấy dependency riêng của ứng dụng khác. Classloader riêng cho từng web application tạo ranh giới nạp lớp và hỗ trợ triển khai, dừng hoặc reload từng ứng dụng.

Tomcat xây dựng một cây classloader bổ sung trên cây loader của JVM. Các loader này phân chia lớp dùng chung, lớp nội bộ container và lớp riêng của từng web application.

## 4. Cây classloader của Tomcat

Mô hình thường gặp của Tomcat có thể biểu diễn như sau:

~~~text
Bootstrap ClassLoader
        |
        v
System ClassLoader
        |
        v
Common ClassLoader
        |
        +----------------------+
        |                      |
        v                      v
Server ClassLoader       Shared ClassLoader
                               |
                    +----------+----------+
                    |                     |
                    v                     v
             Webapp ClassLoader A   Webapp ClassLoader B
                    |                     |
                    v                     v
             WEB-INF/classes         WEB-INF/classes
             WEB-INF/lib/*.jar       WEB-INF/lib/*.jar
~~~

Sơ đồ thể hiện quan hệ phổ biến khi các loader Server và Shared được cấu hình. Theo cấu hình mặc định, Server loader và Shared loader thường không có đường dẫn riêng; Common loader là loader dùng chung quan trọng nhất.

### Bootstrap ClassLoader

Đây là loader nền tảng của JVM, chịu trách nhiệm các lớp Java cốt lõi. Tomcat không thay thế loader này.

### System ClassLoader

System loader nạp các lớp khởi động Tomcat được đặt trên classpath khởi động, chẳng hạn các JAR bootstrap và logging cần thiết của Tomcat. Nó nằm phía trên Common loader trong cây Tomcat.

### Common ClassLoader

Common loader là parent chung cho các classloader liên quan của Tomcat. Lớp được nạp bởi Common loader có thể được Tomcat nội bộ và các web application nhìn thấy.

Đây là nơi thường đặt thư viện cần chia sẻ giữa nhiều ứng dụng hoặc thư viện mà thành phần container cần sử dụng. Cấu hình Common loader nằm trong catalina.properties.

### Server ClassLoader

Server loader dành cho lớp nội bộ Tomcat, không được web application nhìn thấy trực tiếp theo mô hình phân tách này. Nó phù hợp cho thư viện chỉ phục vụ thành phần server khi người vận hành chủ động cấu hình.

### Shared ClassLoader

Shared loader dành cho thư viện được nhiều web application chia sẻ, nhưng không được các lớp nội bộ Tomcat nhìn thấy như một phần của Server loader. Các Webapp ClassLoader là con của Shared loader.

Shared loader có thể giúp tránh đóng gói cùng một thư viện ở nhiều WAR, nhưng mọi ứng dụng dùng chung sẽ phải tương thích với cùng phiên bản thư viện đó.

### Webapp ClassLoader

Mỗi web application có một classloader riêng, thường là một implementation chuyên biệt của Tomcat dựa trên WebappClassLoaderBase. Loader này nạp lớp ứng dụng từ WEB-INF/classes và các JAR trong WEB-INF/lib, đồng thời có thể nhìn thấy lớp từ parent theo quy tắc delegation.

Hai ứng dụng trong cùng Tomcat thường có hai Webapp ClassLoader khác nhau. Vì thế chúng có thể chứa các phiên bản thư viện khác nhau mà không trực tiếp định nghĩa lớp của nhau.

## 5. Hiểu đúng hai sơ đồ classloader

Sơ đồ JVM ở mục 2 cho thấy ba loader thường gặp từ Java 9 trở lên: Bootstrap, Platform và Application/System. Sơ đồ Tomcat ở mục 4 là **sơ đồ logic của tầng container**, nên tài liệu Tomcat thường rút gọn đoạn phía trên Common thành `Bootstrap → System`. Trên JDK hiện đại, khi kiểm tra chuỗi `getParent()` thực tế, bạn có thể thấy Platform Loader nằm giữa System và Bootstrap. Đừng hiểu hai sơ đồ là hai cấu trúc JVM mâu thuẫn nhau.

Theo cấu hình Tomcat phổ biến, cấu trúc logic đơn giản là:

~~~text
Bootstrap (JVM; có thể được biểu diễn bằng null)
    |
Platform (JDK 9+; không luôn vẽ trong sơ đồ Tomcat)
    |
System (bootstrap.jar, tomcat-juli.jar và thành phần khởi động)
    |
Common (thư viện chung của Tomcat)
    +--------------------------+
    |                          |
Webapp A                    Webapp B
WEB-INF/classes             WEB-INF/classes
WEB-INF/lib                 WEB-INF/lib
~~~

Nếu cấu hình `server.loader` và `shared.loader` trong `catalina.properties`, Tomcat có thể tạo thêm các nhánh Server và Shared như mục 4. Mặc định hai loader bổ sung thường không được tạo, nên đừng tưởng rằng mỗi bản cài đặt đều có một Server loader và Shared loader riêng. `System` trong cách gọi của Tomcat là classloader được chuẩn bị khi bootstrap; các script chuẩn không đơn thuần sử dụng toàn bộ biến môi trường `CLASSPATH` mà tự dựng classpath khởi động.

## 6. Delegation: parent-first và child-first

**Delegation** là cơ chế classloader nhờ parent thử nạp class hoặc resource trước khi tự tìm. Với `ClassLoader` tiêu chuẩn của Java, mặc định là **parent-first**: hỏi parent trước, nếu parent không tìm thấy mới tra local repository. Điều này giúp tránh nạp nhiều định nghĩa khác nhau của các lớp nền tảng.

**Webapp ClassLoader của Tomcat mặc định có hành vi khác: ưu tiên local trước parent** đối với hầu hết lớp và resource của ứng dụng. Cách chọn này cho phép hai WAR dùng các phiên bản dependency khác nhau trong cùng JVM.

| Giai đoạn | Java classloader thông thường | Tomcat Webapp loader mặc định (`delegate=false`) |
|---|---|---|
| Kiểm tra lớp đã nạp | Kiểm tra cache/lớp đã load | Kiểm tra cache/lớp đã load |
| Tìm lớp ứng dụng | Thử parent rồi local | Thử local rồi parent, trừ các ngoại lệ bắt buộc |
| Lớp Java/JDK cốt lõi | Được nạp bởi loader nền tảng phù hợp | Không được ghi đè bằng `WEB-INF/lib` |
| API Servlet/JSP/EL/WebSocket do Tomcat cung cấp | Theo classloader đang dùng | Tomcat ưu tiên API của container, không cho WAR thay thế |
| Cấu hình đổi ưu tiên | Tùy implementation của loader | `<Loader delegate="true" />` chuyển sang parent-first |

### 6.1. Trình tự tìm kiếm thực tế với `delegate=false`

Với một class thông thường, ví dụ `com.fasterxml.jackson.databind.ObjectMapper`, thứ tự Tomcat mô tả cho web application mặc định là:

1. Các lớp nền tảng của JVM (được bảo vệ khỏi ghi đè).
2. `/WEB-INF/classes` của WAR.
3. Các JAR trong `/WEB-INF/lib` của WAR.
4. Lớp do System hoặc Common/Shared loader cung cấp, tùy cấu hình cây parent.

Đối với API Jakarta EE do Tomcat triển khai như Servlet, JSP, EL và WebSocket, Tomcat **delegate về container trước** dù `delegate=false`. Một WAR chứa `jakarta.servlet-api.jar` trong `WEB-INF/lib` không thể dùng bản JAR đó để âm thầm thay thế API mà container đang thực thi.

Thứ tự trên là mô hình dễ hiểu để dự đoán class lookup. Nó không khẳng định thứ tự giữa hai JAR cùng tên class trong `WEB-INF/lib` là ổn định hoặc có thể dùng để chọn phiên bản; không nên đóng gói các class trùng nhau rồi dựa vào thứ tự liệt kê file.

~~~text
Tomcat Webapp loader, delegate=false (mô hình khái quát)

             Yêu cầu nạp com.example.Foo
                        |
                 Đã nạp trước? ---- có ---> trả lớp đã nạp
                        |
                       chưa
                        |
           Lớp JDK/API container được bảo vệ?
               | có                 | không
               v                    v
        Ưu tiên parent       Tìm WEB-INF/classes
                                    |
                                 không có
                                    v
                             Tìm WEB-INF/lib
                                    |
                                 không có
                                    v
                              Hỏi parent
                                    |
                                 không có
                                    v
                         ClassNotFoundException
~~~

### 6.2. Chuyển sang `delegate=true` khi nào?

Một Context có thể cấu hình loader theo mô hình parent-first:

```xml
<Context>
    <Loader delegate="true" />
</Context>
```

Đoạn này là nội dung minh họa đặt trong Context descriptor của đúng ứng dụng, ví dụ `conf/Catalina/localhost/catalog.xml` hoặc nguồn Context mà môi trường đã chọn. Khi `delegate=true`, Tomcat ưu tiên System/Common/Shared theo cây parent trước khi tìm `WEB-INF/classes` và `WEB-INF/lib` (ngoại lệ nền tảng vẫn được áp dụng). Nếu parent đã nạp một version thư viện, version riêng trong WAR có thể không bao giờ được chọn.

Chỉ bật `delegate=true` khi có lý do tương thích cụ thể và đã kiểm thử toàn bộ dependency. Đây không phải giải pháp mặc định cho `ClassNotFoundException` hoặc `ClassCastException`: đổi thứ tự tìm class có thể làm ứng dụng khác phiên bản thư viện mong muốn và phát sinh lỗi mới. Theo tài liệu Tomcat, `delegate=false` là mặc định và phù hợp với đa số ứng dụng.

## 7. Classpath của System, Common, Server, Shared và Webapp

Các classloader nhận nguồn bytecode từ những repository khác nhau. Đặt JAR đúng vị trí là điều kiện quan trọng để class có thể được tìm thấy ở phạm vi dự kiến.

| Phạm vi | Đường dẫn/cấu hình thường gặp | Ai nhìn thấy? |
|---|---|---|
| System | Các JAR bootstrap do script Tomcat lựa chọn | Thành phần khởi động Tomcat; lớp của nó có thể được các loader con tìm thấy |
| Common | `common.loader` trong `$CATALINA_BASE/conf/catalina.properties`, thường gồm BASE/lib và HOME/lib | Tomcat nội bộ và mọi web application |
| Server (tùy chọn) | `server.loader` | Tomcat nội bộ; webapp không nhìn trực tiếp theo nhánh này |
| Shared (tùy chọn) | `shared.loader` | Các webapp, không phải nhánh Server nội bộ |
| Webapp A | `WEB-INF/classes`, `WEB-INF/lib/*.jar` trong WAR A | Chủ yếu WAR A; không tự động hiển thị cho WAR B |

Các giá trị mặc định điển hình trong `catalina.properties` (có thể khác theo bản phân phối):

```properties
common.loader="${catalina.base}/lib","${catalina.base}/lib/*.jar","${catalina.home}/lib","${catalina.home}/lib/*.jar"
server.loader=
shared.loader=
```

`CATALINA_HOME` chứa bản cài đặt Tomcat, còn `CATALINA_BASE` chứa cấu hình và dữ liệu của một instance. Khi dùng nhiều instance chung một HOME, có thể đặt dependency chung của một instance trong BASE/lib để không tự động áp dụng cho instance khác. Đổi JAR trong Common/Shared thường đòi hỏi **restart Tomcat** để loader cấp server đọc lại thư viện; redeploy riêng một WAR không phải cách cập nhật đáng tin cậy cho class đã được parent loader nạp.

### 7.1. Nên đặt thư viện ở đâu?

- Dependency nghiệp vụ riêng của WAR (JSON, HTTP client, validation, ORM…) thường nên được đóng gói vào `WEB-INF/lib`.
- JDBC driver có thể nằm trong `WEB-INF/lib` nếu ứng dụng tự quản lý kết nối, nhưng driver cần được factory/connection pool ở cấp container nạp có thể cần đặt trong Common loader. Vị trí đúng phụ thuộc thành phần nào tạo DataSource và cách JNDI được cấu hình.
- Servlet/JSP/EL/WebSocket API do Tomcat cung cấp nên được khai báo dependency `provided` hoặc `compileOnly`, tránh đóng gói duplicate vào WAR.
- Không đặt tùy tiện thư viện nghiệp vụ vào Common chỉ để “sửa nhanh” lỗi classpath. Phần mềm trong Common có thể được mọi ứng dụng nhìn thấy và khó nâng cấp độc lập.
- Nếu thật sự dùng Shared loader, mọi webapp có thể chịu chung một phiên bản API/thư viện; cần kiểm tra compatibility và kế hoạch restart khi đổi JAR.

### 7.2. Khi một thư viện nằm ở cả Common và Webapp

Giả sử Common có `widget-api-1.x.jar` và `catalog.war` đóng gói `widget-api-2.x.jar`. Với `delegate=false`, các class ứng dụng không thuộc nhóm API được bảo vệ thường có thể lấy phiên bản 2.x từ WAR. Nhưng một đối tượng do thành phần phía Common tạo có thể mang kiểu được định nghĩa bởi Common loader; chuyển trực tiếp đối tượng đó vào class của WAR có thể gây lỗi kiểu hoặc thiếu phương thức khi ABI khác nhau.

Một thiết kế ổn định là thống nhất API giao tiếp ở **một loader được cả hai phía nhìn thấy**, ví dụ đặt interface chung trong Common và chỉ đặt implementation riêng ở Webapp, hoặc dùng dữ liệu trung gian như DTO/JSON ở ranh giới tách biệt. Không đóng gói hai bản của cùng interface nếu đối tượng cần ép kiểu xuyên qua ranh giới loader.

## 8. Class identity và mức độ cô lập giữa hai WAR

Mỗi web application thường có `WebappClassLoaderBase` hoặc implementation con của nó. Cùng tên `com.example.api.Message` có thể được định nghĩa bởi loader A và loader B thành hai runtime type khác nhau:

~~~text
WAR A                    WAR B
  |                        |
  v                        v
WebappClassLoader A     WebappClassLoader B
  |                        |
  v                        v
Message.class A         Message.class B

Tên nhị phân đều là com.example.api.Message
Nhưng Class object khác nhau vì defining loader khác nhau.
~~~

Ví dụ minh họa trên chỉ đúng khi hai loader thực sự **tự định nghĩa** lớp này. Nếu cả hai WAR đều delegate để lấy `Message` từ cùng một Common/Shared loader, thì chúng có thể nhìn thấy cùng một `Class` object.

### 8.1. Quan sát định danh loader bằng Java

```java
Class<?> typeA = com.example.api.Message.class;
ClassLoader definingLoader = typeA.getClassLoader();

System.out.println("class=" + typeA.getName());
System.out.println("definingLoader=" + definingLoader);
System.out.println("identity=" + System.identityHashCode(typeA));
```

So sánh thông tin giữa hai WAR sẽ giúp thấy chúng được nạp bởi hai loader khác nhau hay cùng một parent. Tuy nhiên, không dùng `System.identityHashCode()` làm định danh ổn định giữa các tiến trình; nó chỉ hữu ích để đối chiếu trong cùng JVM khi chẩn đoán.

### 8.2. Classloader không phải sandbox bảo mật hoàn chỉnh

Cô lập classloader giúp tách namespace và dependency, nhưng **không cách ly CPU, heap, thread, system properties, filesystem hoặc network** của các ứng dụng cùng JVM. Một WAR có thể làm cạn tài nguyên hoặc tác động tới thành phần chung nếu được cấp quyền tương ứng. Mỗi ứng dụng cũng có thể truy cập dịch vụ chung qua API phù hợp hoặc thư viện đặt ở Common.

Nếu cần mức cô lập mạnh cho ứng dụng không tin cậy, hãy cân nhắc chạy chúng trong tiến trình/instance/container riêng với quyền hệ điều hành, giới hạn tài nguyên và chính sách mạng riêng. Không coi `WebappClassLoader` là ranh giới an toàn tương đương container OS hoặc sandbox.

## 9. Tìm class khác với tìm resource

Classloader không chỉ đọc bytecode `.class`; nó còn tìm resource như `.properties`, schema XML, cấu hình dịch vụ hoặc template nằm trong JAR. Cùng tên resource có thể xuất hiện ở nhiều nguồn, nên cần biết API lookup nhận đường dẫn tương đối hay tuyệt đối và có trả về nhiều bản hay không.

| API | Đối số tìm kiếm | Kết quả/đặc điểm |
|---|---|---|
| `ClassLoader.loadClass("com.example.Foo")` | Tên nhị phân có dấu chấm | Nạp hoặc tìm `Class`; không mặc định khởi tạo static code ngay |
| `Class.forName("com.example.Foo")` | Tên nhị phân | Thông thường nạp và khởi tạo lớp với loader của caller |
| `ClassLoader.getResource("config/app.properties")` | Resource path dùng `/`, **không có dấu `/` đầu** | Trả một URL hoặc `null` |
| `ClassLoader.getResources("META-INF/services/...")` | Resource path | Trả enumeration để xem nhiều resource trùng tên |
| `SomeClass.class.getResource("local.properties")` | Path tương đối package của SomeClass | Trả resource trong cùng package |
| `SomeClass.class.getResource("/config/app.properties")` | Path tuyệt đối từ root classpath | Trả resource từ root classpath |
| `ServletContext.getResourceAsStream("/WEB-INF/config.xml")` | Đường dẫn `/` tính từ gốc web application | Đọc resource webapp, không dùng cùng quy tắc lookup classloader |

Ví dụ WAR:

~~~text
WEB-INF/
  classes/
    com/example/catalog/CatalogServlet.class
    com/example/catalog/local.properties
    config/app.properties
  config.xml
  lib/catalog-support.jar
~~~

Ví dụ đọc resource:

```java
// Tìm trong classpath của class hiện tại.
try (var stream = CatalogServlet.class.getResourceAsStream("/config/app.properties")) {
    if (stream == null) {
        throw new IllegalStateException("Missing classpath config/app.properties");
    }
    // Đọc bằng Properties hoặc parser phù hợp.
}

// Tìm file cùng package của CatalogServlet.
try (var stream = CatalogServlet.class.getResourceAsStream("local.properties")) {
    // Đường dẫn tương đối với com/example/catalog/.
}

// Tìm theo đường dẫn trong WAR, thông qua ServletContext.
try (var stream = getServletContext().getResourceAsStream("/WEB-INF/config.xml")) {
    // API này sử dụng webapp path, không phải classpath path.
}
```

Một file ở `WEB-INF/config.xml` không nhất thiết được tìm thấy qua `ClassLoader.getResource("config.xml")`, vì nó không nằm trong root của classpath. Ngược lại, classpath resource trong `WEB-INF/classes` có thể có API tìm kiếm khác với resource gốc webapp. Không nên lấy file hệ thống bằng `getRealPath()` rồi mặc định nó luôn tồn tại: ứng dụng có thể được triển khai từ WAR không giải nén hoặc chạy trên filesystem không hỗ trợ đường dẫn thật.

### 9.1. Resource trùng tên và Service Provider Interface

Nếu hai JAR đều chứa `config/defaults.properties` hoặc `META-INF/services/com.example.Plugin`, `getResource()` thường chỉ cho một kết quả; `getResources()` có thể giúp tìm nhiều bản. Thứ tự giữa các resource thuộc các JAR khác nhau **không nên được coi là hợp đồng ổn định**. Hãy tránh đặt các cấu hình cần có một giá trị duy nhất dưới cùng tên rồi dựa vào vị trí JAR để chọn.

Trong cơ chế Java SPI, một JAR có thể chứa:

~~~text
META-INF/services/com.example.spi.PaymentProvider
~~~

File này liệt kê tên các lớp implementation. `ServiceLoader` có thể dùng loader phù hợp để tìm file dịch vụ và tạo implementation. Nếu contract `PaymentProvider` được nạp ở Common nhưng implementation đóng gói trong WAR, cần bảo đảm loader dùng để tìm provider nhìn thấy WAR và mọi implementation **thực sự implement cùng một Class object của interface**.

## 10. Thread Context ClassLoader (TCCL)

Java cho phép một thread giữ **context classloader** độc lập với defining loader của lớp đang chạy. API truy xuất:

```java
ClassLoader current = Thread.currentThread().getContextClassLoader();
```

TCCL đặc biệt hữu ích khi code thư viện ở parent loader cần tìm provider/resource nằm trong loader con của web application. Ví dụ một framework ở Common có thể dùng SPI để nạp implementation do WAR cung cấp. Trong luồng xử lý request bình thường, Tomcat thường đặt TCCL thích hợp cho Context trước khi gọi code ứng dụng và khôi phục trạng thái tương ứng khi rời phạm vi đó.

```java
import java.util.ServiceLoader;

ClassLoader contextLoader = Thread.currentThread().getContextClassLoader();
ServiceLoader<PaymentProvider> providers =
        ServiceLoader.load(PaymentProvider.class, contextLoader);

for (PaymentProvider provider : providers) {
    // Chỉ dùng provider đã được cấu hình và kiểm tra tương thích.
}
```

Không tự đặt TCCL của thread pool dùng chung sang Webapp ClassLoader rồi quên khôi phục. Một thread còn sống sau undeploy có thể giữ tham chiếu tới loader cũ và làm WAR không được giải phóng khỏi heap.

Nếu thực sự cần tạm đổi TCCL ở code hạ tầng, hãy lưu loader cũ, đặt loader cần thiết rồi khôi phục bằng `finally`:

```java
Thread thread = Thread.currentThread();
ClassLoader previous = thread.getContextClassLoader();
try {
    thread.setContextClassLoader(targetWebappLoader);
    // Gọi API cần lookup provider trong đúng classloader.
} finally {
    thread.setContextClassLoader(previous);
}
```

`targetWebappLoader` trong ví dụ là loader đã biết, được cấp đúng phạm vi. Việc thay TCCL là thao tác nâng cao, nên ưu tiên để container/framework quản lý trong đa số ứng dụng.

## 11. Ví dụ chẩn đoán class và nguồn JAR

Khi gặp hai phiên bản thư viện trùng tên, việc biết **class thực tế đến từ đâu** quan trọng hơn suy đoán từ danh sách dependency. Bạn có thể tạo một lớp chẩn đoán tạm thời trong môi trường lab:

```java
package com.example.catalog;

import java.net.URL;
import java.security.CodeSource;

public final class ClassOrigin {
    private ClassOrigin() { }

    public static String describe(Class<?> type) {
        ClassLoader definingLoader = type.getClassLoader();
        CodeSource codeSource = type.getProtectionDomain().getCodeSource();
        URL location = codeSource == null ? null : codeSource.getLocation();

        return "type=" + type.getName()
                + ", loader=" + (definingLoader == null ? "<bootstrap>" : definingLoader)
                + ", location=" + (location == null ? "<unavailable>" : location);
    }
}
```

Gọi khi chẩn đoán từ code ứng dụng:

```java
System.out.println(ClassOrigin.describe(getClass()));
System.out.println(ClassOrigin.describe(java.util.ArrayList.class));
System.out.println(ClassOrigin.describe(jakarta.servlet.Servlet.class));
System.out.println("TCCL=" + Thread.currentThread().getContextClassLoader());
```

Kết quả thường cho thấy class của ứng dụng đến từ `WEB-INF/classes` hoặc `WEB-INF/lib`, trong khi Servlet API được nạp từ lớp thư viện của Tomcat. `CodeSource` có thể không có ở một số lớp/module hoặc khi truy cập bị giới hạn; khi đó `location=<unavailable>` là bình thường.

Không mở endpoint chẩn đoán này ra Internet: đường dẫn JAR và chi tiết classloader tiết lộ cấu trúc triển khai. Dùng log nội bộ hoặc chỉ chạy trong lab/staging, sau đó bỏ mã chẩn đoán hoặc bảo vệ nó theo quy trình vận hành.

### 11.1. Liệt kê resource trùng nhau

```java
ClassLoader loader = getClass().getClassLoader();
var resources = loader.getResources("META-INF/services/com.example.spi.PaymentProvider");

while (resources.hasMoreElements()) {
    System.out.println(resources.nextElement());
}
```

Nếu có nhiều JAR cung cấp cùng service descriptor, output giúp xác định các URL thật. Không tự cho rằng resource đầu tiên luôn thuộc JAR được thêm vào dependency trước đó.

## 12. Những lỗi classloader thường gặp

| Hiện tượng | Nguyên nhân cần kiểm tra | Cách tiếp cận |
|---|---|---|
| `ClassNotFoundException` | Loader đang gọi không nhìn thấy class | Kiểm tra WAR, `WEB-INF/classes`, `WEB-INF/lib`, TCCL và loader đang thực thi `Class.forName()` |
| `NoClassDefFoundError` | Bytecode được tham chiếu nhưng không thể định nghĩa/khởi tạo, hoặc dependency thiếu lúc runtime | Đọc **cause** đầu tiên; kiểm tra thiếu JAR, static initializer và lỗi dependency liên quan |
| `ClassCastException` dù tên lớp giống | Hai loader đã định nghĩa hai runtime type khác nhau | In `type.getClassLoader()` ở hai phía và thống nhất loader của API giao tiếp |
| `NoSuchMethodError` / `NoSuchFieldError` | Runtime nạp version thư viện không khớp bytecode đã compile | Xác định `CodeSource`, kiểm tra binary compatibility và dependency trùng version |
| `UnsupportedClassVersionError` | Class được compile cho Java mới hơn runtime | Kiểm tra `java -version`, bytecode target và baseline Java của Tomcat |
| `ServiceConfigurationError` | Không tìm thấy provider, provider không implement đúng interface hoặc constructor/init lỗi | Kiểm tra `META-INF/services`, TCCL và identity interface/provider |
| `ExceptionInInitializerError` | Static initializer hoặc khởi tạo trường static thất bại | Tìm root cause bên trong static initialization; kiểm tra cấu hình/env |
| `LinkageError` | Lỗi liên kết binary, loader constraint hoặc định nghĩa trùng không tương thích | Kiểm tra chuỗi nguyên nhân, classpath và defining loader |

Một lỗi ghi trong log có thể là hậu quả của lỗi xảy ra sớm hơn. Ví dụ `NoClassDefFoundError: Could not initialize class` sau nhiều request thường bắt nguồn từ `ExceptionInInitializerError` ở request đầu. Hãy tìm **lần xuất hiện đầu tiên** và nguyên nhân sâu nhất trong stack trace trước khi quyết định sao chép JAR.

### 12.1. Quy trình điều tra classpath/classloader

1. Xác nhận phiên bản **Java, Tomcat, ứng dụng WAR** và môi trường chạy thực tế.
2. Ghi lại exception đầu tiên, full stack trace và class name bị lỗi.
3. Kiểm tra class có thực sự được đóng gói trong WAR/JAR chưa; xác định classpath nơi runtime sẽ tìm.
4. Xác định **loader gọi nạp** và **loader đã định nghĩa** class, đối chiếu TCCL nếu dùng SPI/reflection.
5. Kiểm tra dependency trùng phiên bản ở `WEB-INF/lib`, Common hoặc Shared.
6. Đối chiếu class version/namespace: `javax.servlet` và `jakarta.servlet` không thay thế trực tiếp cho nhau.
7. Thử trên staging với cùng artifact và cấu hình; sau khi tìm đúng nguyên nhân mới sửa phạm vi đóng gói/loader.
8. Đọc lại log startup, chạy request đại diện và kiểm tra lỗi khi reload/redeploy.

Các lệnh chỉ đọc để kiểm tra archive:

```bash
jar tf catalog.war
jar tf catalog.war | grep 'WEB-INF/lib/'
jar tf catalog.war | grep 'WEB-INF/classes/com/example/catalog/'

# Sau khi trích JAR cần kiểm tra vào thư mục tạm:
jar tf jackson-databind.jar | grep 'com/fasterxml/jackson/databind/ObjectMapper.class'
```

Đối với Gradle/Maven, kiểm tra dependency graph của **runtime classpath** hoặc cây dependency được đóng vào WAR; phiên bản khai báo trong build không bảo đảm đó là class/JAR Tomcat thực sự nạp. Không sửa trực tiếp JAR trong `CATALINA_HOME/lib` trên production để thử nghiệm. Mọi thay đổi classpath cấp container cần được kiểm thử, có phương án rollback và restart theo kế hoạch.

### 12.2. Dùng công cụ JVM khi cần

JDK có công cụ và tùy chọn giúp quan sát class loading. Ví dụ trên HotSpot/JDK có hỗ trợ:

```bash
# Bật log tải class khi khởi động JDK 9+ (nhiều dữ liệu, dùng có kiểm soát)
java -Xlog:class+load=info ...

# Liệt kê lệnh diagnostic được JVM đích hỗ trợ
jcmd <PID> help

# Một số phiên bản HotSpot hỗ trợ thống kê classloader
jcmd <PID> VM.classloader_stats
```

Đường dẫn `<PID>` là chỗ thay bằng process ID thật, không phải nội dung nhập nguyên văn. Hỗ trợ cụ thể phụ thuộc phiên bản và bản phân phối JDK. Log class loading có thể rất lớn và ảnh hưởng overhead/I/O; chỉ bật có chủ đích, với thời hạn và chính sách lưu trữ. Khi cần kiểm tra loader giữ bộ nhớ sau nhiều lần redeploy, có thể dùng JFR hoặc heap dump trên staging và phân tích GC root; cân nhắc chi phí và dữ liệu nhạy cảm trong dump.

## 13. Reload, undeploy và rò rỉ classloader

Khi Tomcat reload hoặc undeploy một Context, nó ngừng ứng dụng và đưa Webapp ClassLoader cũ ra khỏi cây loader đang hoạt động. Loader và các class chỉ được garbage collect khi **không còn tham chiếu mạnh** giữ chúng. Đổi WAR không tự bảo đảm bộ nhớ được giải phóng.

Những nguồn giữ tham chiếu thường gặp:

- Thread hoặc executor do ứng dụng tạo nhưng không dừng; thread có thể giữ TCCL cũ.
- `ThreadLocal` còn giá trị mang type thuộc Webapp loader trên worker thread được tái sử dụng.
- Timer, scheduler, callback hoặc subscription vẫn còn đăng ký với đối tượng sống lâu.
- Static cache, singleton hoặc registry ở Common giữ `Class`, object hay callback của ứng dụng.
- JDBC driver, MBean, logging appender hoặc thư viện native được đăng ký toàn cục nhưng không giải phóng.
- Tác vụ async/streaming bị treo giữ request, class hoặc instance của ứng dụng.

~~~text
Thread dùng chung / Common static registry / MBean
                  |
             tham chiếu mạnh
                  |
                  v
          Object hoặc Class của WAR cũ
                  |
                  v
         WebappClassLoader cũ
                  |
                  v
     Các Class/metadata của lần deploy cũ
~~~

### 13.1. Dọn tài nguyên khi Context dừng

Trong ứng dụng Servlet, `ServletContextListener.contextDestroyed()` hoặc lifecycle hook của framework là nơi phù hợp để dừng executor, timer, connection pool và đăng ký ngoài do ứng dụng sở hữu. Ví dụ quản lý executor có timeout:

```java
import jakarta.servlet.ServletContextEvent;
import jakarta.servlet.ServletContextListener;
import jakarta.servlet.annotation.WebListener;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

@WebListener
public final class BackgroundJobs implements ServletContextListener {
    private ExecutorService executor;

    @Override
    public void contextInitialized(ServletContextEvent event) {
        executor = Executors.newSingleThreadExecutor();
    }

    @Override
    public void contextDestroyed(ServletContextEvent event) {
        if (executor == null) return;
        executor.shutdown();
        try {
            if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                executor.shutdownNow();
            }
        } catch (InterruptedException e) {
            executor.shutdownNow();
            Thread.currentThread().interrupt();
        }
    }
}
```

Đây là ví dụ cleanup tối giản; tác vụ cần tự hợp tác với interrupt và timeout. Một số framework đã có executor/scheduler do chính chúng quản lý thì nên dùng callback của framework, không tạo thêm executor không cần thiết. Nếu ứng dụng chạy các tác vụ quan trọng kéo dài, hãy cân nhắc một worker service độc lập hoặc cơ chế hàng đợi bảo đảm retry thay vì dựa vào thread sống trong webapp.

### 13.2. Tomcat có thể hỗ trợ, nhưng không thay ứng dụng cleanup

Tomcat có cơ chế phát hiện/cảnh báo một số rò rỉ thường gặp khi webapp stop. Một số phiên bản có `ThreadLocalLeakPreventionListener` giúp đổi mới thread trong pool sau khi Context dừng; listener này chỉ hỗ trợ những trường hợp nhất định và phụ thuộc cấu hình container, không sửa được mọi reference leak trong code ứng dụng.

Không dựa vào tính năng `clearReferences...` hoặc tự động dừng thread của Tomcat như biện pháp chính. Dừng thread cưỡng bức hoặc thao tác vào nội bộ thread còn có nguy cơ để lại trạng thái không nhất quán. Hãy xử lý tài nguyên đúng nơi tạo ra nó, kiểm thử nhiều chu kỳ deploy/reload và theo dõi classloader cũ có được GC hay không.

## 14. Class loading, thư viện và bảo mật vận hành

**Thư viện ở Common có ảnh hưởng rộng.** Một JAR độc hại hoặc dễ bị tấn công được nạp vào Common có thể ảnh hưởng tới mọi webapp trong instance. Chỉ cho người quản trị/đường ống triển khai tin cậy quyền sửa `$CATALINA_BASE/lib`, `$CATALINA_HOME/lib` và file `catalina.properties`.

**Không dùng child-first để thay thế API container.** Không đóng gói bản Servlet/Jakarta API khác vào WAR để “nâng cấp riêng” một ứng dụng; contract giữa ứng dụng và container phải tương thích với version Tomcat đang chạy. `WEB-INF/lib` nên chứa dependency riêng, với Servlet API ở phạm vi `provided`/`compileOnly`.

**Không hot-replace JAR thủ công trong lúc đang chạy.** Class đã được định nghĩa không tự đổi bytecode khi file JAR thay đổi. Việc sửa JAR cấp Common/Shared giữa chừng còn có thể tạo trạng thái file/resource bất nhất. Dùng release artifact xác định, restart/redeploy theo đúng phạm vi loader và kiểm tra lại sau thay đổi.

**Tránh log hoặc phơi bày nội bộ classpath.** URL `CodeSource`, cấu trúc folder, tên JAR và classloader hữu ích khi chẩn đoán nhưng có thể lộ thông tin triển khai. Giữ log ở nơi có quyền truy cập phù hợp; không cung cấp endpoint công khai liệt kê classpath.

**Classloader isolation không thay cho phân tách tenant.** Hai webapp vẫn chia sẻ một JVM và nhiều tài nguyên toàn cục. Nếu các ứng dụng không cùng mức tin cậy, dùng tiến trình, tài khoản hệ điều hành, network policy và resource limit riêng khi cần.

## 15. Lưu ý phiên bản Java và Tomcat

| Môi trường | Điều cần nhớ |
|---|---|
| Java 8 và cũ hơn | Sơ đồ loader lịch sử có Extension ClassLoader; không dùng khái niệm Platform Loader như Java 9+ |
| Java 9+ | Platform Loader và module system (JPMS) thay thế cơ chế extension cũ; module access có thể gây lỗi reflection riêng với classpath |
| Tomcat 9 | Servlet API sử dụng namespace `javax.servlet` (Servlet 4.0) |
| Tomcat 10.0 | Chuyển sang namespace `jakarta.servlet` (Servlet 5.0) |
| Tomcat 10.1 | Jakarta Servlet 6.0; classloader webapp mặc định local-first với các ngoại lệ do container bảo vệ |
| Tomcat 11 | Jakarta Servlet 6.1; vẫn có Common/Webapp loader và cơ chế `delegate` theo tài liệu tương ứng |

Mặc định Tomcat tạo một `WebappLoader` đủ dùng cho đa số ứng dụng; tài liệu Tomcat 10.1/11 mô tả implementation class mặc định là `ParallelWebappClassLoader` (có khả năng nạp nhiều lớp song song). Không nên phụ thuộc vào tên classloader in ra ở log vì implementation hoặc cấu hình custom có thể thay đổi.

Với Java 9+, lỗi `InaccessibleObjectException` khi reflection vào JDK module thường là vấn đề **module encapsulation**; thêm JAR vào `WEB-INF/lib` không giải quyết được. Kiểm tra thư viện đã hỗ trợ phiên bản Java hay chưa trước khi cân nhắc cờ `--add-opens` có phạm vi phù hợp. Một lỗi `UnsupportedClassVersionError` lại thuộc chênh lệch version bytecode/JVM, cần sửa Java target hoặc runtime.

## 16. Bài thực hành: hai WAR dùng hai bản thư viện

Trong môi trường lab, chuẩn bị hai ứng dụng `alpha.war` và `beta.war` có cùng một API test nhưng khác phiên bản của thư viện JSON/utility:

1. Đóng gói bản thư viện A vào `alpha/WEB-INF/lib` và bản B vào `beta/WEB-INF/lib`; không đưa thư viện này vào Common.
2. Đặt servlet chẩn đoán tạm thời dùng `ClassOrigin.describe(SomeLibraryClass.class)` trong mỗi WAR.
3. Deploy cả hai WAR trên cùng Tomcat và ghi lại loader cùng URL nguồn class.
4. Xác minh mỗi WAR dùng đúng JAR của nó khi `delegate=false`.
5. Trong staging riêng, thử thêm một phiên bản thư viện vào Common và bật `delegate=true` cho một Context để quan sát khác biệt lookup. Khôi phục cấu hình sau thử nghiệm.
6. Tạo một interface có cùng FQCN riêng trong mỗi WAR, so sánh `ClassLoader` và giải thích tại sao các object không thể cast xuyên loader khi cả hai tự định nghĩa interface.
7. Tạo resource `config/build.properties` với nội dung khác nhau trong `WEB-INF/classes` của mỗi WAR; xác minh resource lookup trả đúng giá trị.
8. Redeploy nhiều lần rồi kiểm tra log cảnh báo thread/ThreadLocal và số classloader còn sống trong công cụ JVM nếu có.

Kết quả cần thu được là: sơ đồ loader thực tế, đường dẫn JAR đã được nạp cho từng WAR, sự khác nhau giữa local-first/parent-first, cách resource được tìm và bằng chứng ứng dụng giải phóng tài nguyên sau undeploy.

## 17. Checklist điều tra và triển khai

- [ ] Xác định JDK/Tomcat và mô hình Bootstrap/Platform/System/Common/Webapp hiệu lực.
- [ ] Kiểm tra `common.loader`, `server.loader`, `shared.loader` trước khi suy luận về thư viện chung.
- [ ] Xác nhận `delegate` của Context; giữ mặc định trừ khi có nhu cầu cụ thể đã được kiểm thử.
- [ ] Kiểm tra `WEB-INF/classes` và `WEB-INF/lib` có đúng artifact/version của ứng dụng.
- [ ] Không đóng gói Servlet/JSP/EL/WebSocket API do Tomcat đã cung cấp vào WAR.
- [ ] Kiểm tra binary name **và defining classloader** khi gặp `ClassCastException` khó hiểu.
- [ ] Kiểm tra `CodeSource` và dependency graph khi gặp `NoSuchMethodError`.
- [ ] Chọn đúng API classpath resource hoặc `ServletContext.getResource*` theo vị trí file.
- [ ] Kiểm tra TCCL và SPI khi framework không tìm thấy provider.
- [ ] Không dựa vào thứ tự JAR trùng class/resource để chọn version.
- [ ] Đóng thread, timer, pool, listener, MBean và các đăng ký toàn cục khi Context dừng.
- [ ] Kiểm tra classloader leak sau các lần reload/redeploy, không chỉ khi JVM restart.
- [ ] Kiểm thử trên staging và có rollback khi đổi classpath cấp Common/Shared.

## 18. Những điểm cần nhớ

- Class identity là **tên nhị phân + defining classloader**, nên cùng FQCN chưa chắc là cùng runtime type.
- Tomcat mặc định có Common và một Webapp loader cho mỗi ứng dụng; Server và Shared là các nhánh tùy chọn.
- Java classloader thông thường parent-first; webapp loader của Tomcat thường local-first với ngoại lệ cho lớp JDK và API Jakarta EE do container triển khai.
- `WEB-INF/classes` và `WEB-INF/lib` là nguồn chính của class và classpath resource riêng cho mỗi WAR.
- `ClassLoader.getResource*`, `Class.getResource*` và `ServletContext.getResource*` dùng các quy tắc đường dẫn khác nhau.
- TCCL giúp thư viện/framework tìm provider qua ranh giới loader, nhưng có thể gây leak nếu thread sống lâu giữ tham chiếu tới loader cũ.
- Redeploy an toàn đòi hỏi ứng dụng dọn dẹp thread, pool, ThreadLocal và global registration; classloader không tự bảo đảm cô lập tài nguyên.

## Tài liệu tham khảo

- [Apache Tomcat 11 — Class Loader How-To](https://tomcat.apache.org/tomcat-11.0-doc/class-loader-howto.html)
- [Apache Tomcat 10.1 — Class Loader How-To](https://tomcat.apache.org/tomcat-10.1-doc/class-loader-howto.html)
- [Apache Tomcat 11 — The Loader Component](https://tomcat.apache.org/tomcat-11.0-doc/config/loader.html)
- [Apache Tomcat 11 — ThreadLocal Leak Prevention Listener](https://tomcat.apache.org/tomcat-11.0-doc/config/listeners.html)
- [Java SE 21 — ClassLoader API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/ClassLoader.html)

Khi phân biệt rõ JVM parent delegation, Webapp classloader của Tomcat, vị trí thư viện và cách xử lý resource/TCCL, bạn có thể giải thích chính xác vì sao một class được nạp từ một JAR nhất định, sửa lỗi xung đột phiên bản và triển khai/redeploy ứng dụng an toàn hơn.
