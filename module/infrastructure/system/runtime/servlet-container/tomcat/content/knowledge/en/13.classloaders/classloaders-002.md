# Bootstrap, System, Common và Webapp classloader

Tomcat dùng nhiều ClassLoader để nạp lớp nền tảng Java, lớp khởi động máy chủ, thư viện dùng chung và lớp riêng của từng web application. Cách tổ chức này giúp container tách biệt các ứng dụng, cho phép mỗi WAR có phiên bản thư viện riêng và kiểm soát những API mà ứng dụng được phép sử dụng.

Khi một class không được tìm thấy, một thư viện bị nạp sai phiên bản hoặc hai object có cùng tên class nhưng không ép kiểu được cho nhau, nguyên nhân thường nằm ở classpath và quan hệ ClassLoader. Hiểu đúng Bootstrap, System, Common và Webapp classloader giúp xác định JAR nên đặt ở đâu, vì sao Servlet API không nên đóng gói trong WAR và cách xử lý lỗi khi reload hoặc redeploy.

## 1. ClassLoader trong JVM làm nhiệm vụ gì?

JVM không nạp tất cả class ngay khi tiến trình khởi động. Khi chương trình cần một class, một ClassLoader tìm bytecode từ nguồn phù hợp, định nghĩa class trong JVM rồi trả về đối tượng Class<?>. Nguồn bytecode có thể là thư mục class, JAR, module hoặc một nguồn tùy chỉnh.

Quá trình này thường gồm ba khái niệm:

- **Loading:** tìm và đọc bytecode, sau đó tạo biểu diễn class trong JVM.
- **Linking:** kiểm tra bytecode, chuẩn bị vùng dữ liệu và giải quyết tham chiếu symbolic khi cần.
- **Initialization:** thực thi các khối khởi tạo static và gán giá trị khởi tạo cho static field theo quy tắc JVM.

ClassLoader chịu trách nhiệm tìm và định nghĩa class; JVM chịu trách nhiệm xác minh, liên kết và khởi tạo class theo quy định. Không nên coi việc tìm thấy file JAR là bằng chứng class đã được nạp hoặc khởi tạo thành công.

### Một ClassLoader có thể nạp nhiều class

Một ClassLoader có thể nạp hàng nghìn class từ nhiều thư mục và JAR. Các class được nạp bởi cùng loader có thể tham chiếu lẫn nhau theo visibility và module rules.

Ngược lại, hai ClassLoader khác nhau có thể nạp hai class có cùng tên đầy đủ từ hai bản JAR giống nhau. JVM vẫn có thể coi đó là hai kiểu khác nhau vì class identity không chỉ dựa trên tên.

## 2. Sơ đồ ClassLoader mặc định của Tomcat

Trong cấu hình thông thường, Tomcat có một cây loader chính:

```mermaid
flowchart TB
    BOOT["Bootstrap ClassLoader<br/>Java platform classes"]
    SYSTEM["System ClassLoader<br/>Tomcat startup classpath"]
    COMMON["Common ClassLoader<br/>Thư viện dùng chung"]
    WEB_A["Webapp ClassLoader A<br/>WEB-INF/classes + WEB-INF/lib"]
    WEB_B["Webapp ClassLoader B<br/>WEB-INF/classes + WEB-INF/lib"]
    BOOT --> SYSTEM --> COMMON
    COMMON --> WEB_A
    COMMON --> WEB_B
```

Ý nghĩa:

- **Bootstrap ClassLoader:** nạp các lớp nền tảng Java thuộc runtime.
- **System ClassLoader:** nạp các lớp nằm trên classpath khởi động của tiến trình Tomcat.
- **Common ClassLoader:** nạp thư viện có thể được dùng bởi Tomcat và các web application.
- **Webapp ClassLoader:** mỗi web application có loader riêng để nạp lớp và thư viện của chính WAR đó.

Tomcat còn hỗ trợ Server ClassLoader và Shared ClassLoader thông qua cấu hình. Hai loader này không nhất thiết được tạo trong cấu hình mặc định; nếu server.loader hoặc shared.loader để trống, các vai trò tương ứng được gộp vào Common ClassLoader theo cấu hình mặc định.

Cây thực tế có thể thay đổi theo catalina.properties, biến môi trường, phiên bản Tomcat và cách khởi chạy. Sơ đồ trên mô tả quan hệ điển hình, không phải danh sách mọi loader có thể tồn tại trong một instance.

## 3. Bootstrap ClassLoader

Bootstrap ClassLoader là loader nền tảng của JVM. Nó nạp các class Java platform cần thiết để JVM và ứng dụng hoạt động, chẳng hạn các lớp cốt lõi trong java.lang, java.util và các module thuộc Java runtime.

Một số đặc điểm:

- Đây là loader đặc biệt do JVM quản lý.
- Nó nằm ở gốc của hệ thống delegation.
- Class thuộc nền tảng Java được bảo vệ khỏi việc ứng dụng thay thế tùy tiện bằng class cùng tên trong WAR.
- Trong một số JVM, Class.getClassLoader() đối với class nền tảng có thể trả về null để biểu diễn Bootstrap loader.

Ví dụ:

```java
ClassLoader loader = String.class.getClassLoader();
System.out.println(loader); // Thường là null với Bootstrap loader
```

Không được hiểu null là class không có loader hoặc class chưa được nạp. Đây là cách JVM biểu diễn Bootstrap ClassLoader qua API Java thông thường.

Bootstrap ClassLoader không phải nơi đặt JAR ứng dụng. Không đưa thư viện nghiệp vụ vào thư mục runtime Java hoặc cố thay thế class nền tảng bằng cách thêm JAR vào Tomcat.

## 4. System ClassLoader

System ClassLoader (còn gọi là Application ClassLoader trong nhiều JVM) nạp các class nằm trên classpath của tiến trình Java. Khi khởi động Tomcat bằng script, classpath này chứa các thành phần cần thiết để khởi chạy Bootstrap và JULI.

Một số JAR khởi động thường gặp trong bản phân phối Tomcat:

- bootstrap.jar.
- tomcat-juli.jar.

Đây là thư viện phục vụ quá trình khởi động và logging của Tomcat. Chúng không phải thư viện mà ứng dụng web nên sao chép vào WEB-INF/lib.

Có thể xem System ClassLoader từ code:

```java
ClassLoader systemLoader = ClassLoader.getSystemClassLoader();
System.out.println(systemLoader);
```

Không nên nhầm System ClassLoader với Common ClassLoader. System loader thuộc classpath của tiến trình Java; Common loader là loader Tomcat dùng để chia sẻ các thư viện được cấu hình cho container và web application. Một thư viện có trong WEB-INF/lib không tự động xuất hiện trong System ClassLoader.

## 5. Common ClassLoader và thư viện dùng chung

Common ClassLoader là nơi đặt các thư viện cần được nhiều web application hoặc thành phần Tomcat nhìn thấy. Cấu hình mặc định của Tomcat thường tìm JAR trong các thư mục lib thuộc CATALINA_BASE và CATALINA_HOME.

Ví dụ cấu hình thường gặp trong conf/catalina.properties:

```properties
common.loader="${catalina.base}/lib","${catalina.base}/lib/*.jar","${catalina.home}/lib","${catalina.home}/lib/*.jar"
```

Vai trò:

- Thư viện ở Common có thể được dùng chung bởi nhiều web application.
- Một số thư viện nền tảng của Tomcat được nạp qua loader này.
- Ứng dụng có thể nhìn thấy các class được Common loader cung cấp theo quy tắc delegation.
- Việc nâng cấp một JAR trong Common có thể ảnh hưởng nhiều ứng dụng cùng lúc.

Ví dụ, nếu tất cả WAR dùng chung một JDBC driver và đội vận hành muốn quản lý một bản duy nhất, driver có thể được đặt trong vùng thư viện dùng chung. Tuy nhiên, cần kiểm tra cách driver đăng ký, classloader của pool và yêu cầu của từng ứng dụng trước khi chọn cách này.

### CATALINA_HOME và CATALINA_BASE

| Thư mục | Ý nghĩa |
|---|---|
| CATALINA_HOME | Bản cài đặt Tomcat, chứa binary và thư viện phân phối |
| CATALINA_BASE | Cấu hình và dữ liệu của một Tomcat instance |

Nếu chạy nhiều instance từ cùng bản cài đặt, mỗi instance có thể có CATALINA_BASE riêng. Khi đó thư viện trong CATALINA_BASE/lib có thể khác nhau giữa các instance, trong khi thư viện ở CATALINA_HOME/lib được chia sẻ theo bản cài đặt.

Không đặt JAR vào một thư mục lib bất kỳ rồi mặc định Tomcat sẽ nhìn thấy nó. Hãy kiểm tra đúng thuộc tính loader và đường dẫn thực tế.

## 6. Server ClassLoader và Shared ClassLoader

Tomcat cho phép tách riêng thư viện nội bộ của server khỏi thư viện muốn chia sẻ với web application.

| Loader | Mục đích |
|---|---|
| Server ClassLoader | Dùng cho các lớp nội bộ của Tomcat; không cung cấp trực tiếp cho web application |
| Shared ClassLoader | Cung cấp thư viện dùng chung cho các web application |
| Common ClassLoader | Loader chung mặc định; có thể làm parent cho các loader còn lại |

Các thuộc tính tương ứng trong catalina.properties:

```properties
server.loader=
shared.loader=
```

Nếu để trống, Tomcat dùng Common loader theo cấu hình mặc định. Nếu khai báo đường dẫn cho server.loader, Tomcat có thể tạo loader riêng cho các lớp server. Nếu khai báo shared.loader, các web application có thể nhìn thấy thư viện trong vùng Shared.

Chỉ nên tách loader khi có yêu cầu vận hành rõ ràng. Mỗi lớp loader bổ sung làm tăng độ phức tạp của class visibility, resource lookup và troubleshooting.

Ví dụ, một thư viện quản trị nội bộ chỉ dùng cho thành phần server không nên đưa vào Shared nếu ứng dụng web không cần truy cập. Ngược lại, thư viện mà nhiều WAR cần dùng chung có thể thuộc Shared hoặc Common tùy kiến trúc.

## 7. Webapp ClassLoader: vùng lớp riêng của mỗi WAR

Mỗi web application được Tomcat triển khai có Webapp ClassLoader riêng. Loader này nạp class và thư viện của ứng dụng từ cấu trúc WAR đã triển khai.

Các vị trí chính:

```text
orders.war
└── WEB-INF/
    ├── classes/
    │   └── com/example/orders/OrderServlet.class
    └── lib/
        ├── jackson-databind.jar
        ├── orders-service.jar
        └── database-client.jar
```

- WEB-INF/classes chứa class và resource của ứng dụng.
- WEB-INF/lib chứa các JAR runtime của ứng dụng.
- Các class này chỉ thuộc phạm vi web application tương ứng, theo quy tắc classloader.
- Ứng dụng /orders và /admin có thể dùng hai phiên bản khác nhau của cùng thư viện nếu không có ràng buộc chia sẻ từ loader cha.

Đây là cơ chế cách ly quan trọng. Ví dụ /orders dùng Jackson phiên bản A còn /admin dùng phiên bản B; hai webapp loader riêng giúp tránh xung đột trực tiếp nếu class không bị chia sẻ qua Common hoặc một loader chung khác.

Không nên đưa mọi thư viện vào Common chỉ để tránh copy JAR giữa WAR. Chia sẻ một bản library có thể buộc các ứng dụng dùng cùng phiên bản và làm giảm khả năng nâng cấp độc lập.

## 8. Delegation: parent-first và webapp-first

ClassLoader cần quyết định tìm class ở loader cha trước hay tìm trong vùng của chính nó trước. Tomcat Webapp ClassLoader có quy tắc đặc biệt so với mô hình parent-first mặc định của nhiều ClassLoader Java.

Trong cấu hình Webapp ClassLoader mặc định:

- Với các lớp nền tảng Java và các API mà Tomcat triển khai, loader ưu tiên delegation lên parent để ứng dụng dùng đúng API của container.
- Với phần lớn class còn lại, Webapp loader có thể tìm trong WEB-INF/classes và WEB-INF/lib trước.
- Nếu không tìm thấy ở vùng web application, loader mới tìm tiếp ở parent theo quy tắc của Tomcat.

Thuộc tính delegate trên Context có thể thay đổi hành vi sang parent-first cho class loading thông thường.

Ví dụ:

```xml
<Context>
    <Loader delegate="true" />
</Context>
```

Với delegate=true, Webapp ClassLoader ưu tiên parent trước khi tìm class ở vùng ứng dụng, ngoại trừ các nhóm API có quy tắc bảo vệ riêng. Cần kiểm tra tài liệu đúng phiên bản Tomcat và phạm vi áp dụng trước khi bật.

### Vì sao không nên tùy tiện bật delegate?

Bật parent-first có thể khiến một thư viện trong WEB-INF/lib bị bỏ qua nếu Common loader đã có class cùng tên. Kết quả là ứng dụng dùng phiên bản thư viện mà container cung cấp, có thể khác phiên bản đã kiểm thử.

Ngược lại, webapp-first mặc định cũng không cho phép ứng dụng thay thế tùy tiện Servlet API hoặc class nền tảng. Tomcat bảo vệ các API mà container phải kiểm soát.

Không dùng delegate=true như cách sửa chung cho ClassNotFoundException. Trước tiên phải xác định class nằm ở đâu, loader nào đang tìm và API nào đang được cung cấp.

## 9. Class identity: cùng tên nhưng có thể là hai kiểu khác nhau

Trong JVM, identity của một class được xác định bởi tên nhị phân và defining ClassLoader. Vì vậy, hai class có cùng tên đầy đủ nhưng do hai loader định nghĩa có thể không tương thích kiểu.

Ví dụ:

```java
Class<?> fromLoaderA = loaderA.loadClass("com.example.Plugin");
Class<?> fromLoaderB = loaderB.loadClass("com.example.Plugin");

System.out.println(fromLoaderA.getName());
System.out.println(fromLoaderB.getName());
System.out.println(fromLoaderA == fromLoaderB);
```

Nếu loaderA và loaderB thực sự định nghĩa hai bản class riêng, phép so sánh cuối có thể trả về false.

Điều này giải thích lỗi:

```text
ClassCastException:
com.example.Plugin cannot be cast to com.example.Plugin
```

Tên hai phía giống nhau nhưng class identity khác nhau. Một số nguyên nhân thường gặp:

- JAR bị đặt đồng thời trong Common và WEB-INF/lib.
- Plugin được nạp bởi loader riêng nhưng object được truyền sang ứng dụng qua API dùng class của loader khác.
- Một framework tạo child ClassLoader để nạp module.
- Ứng dụng dùng nhiều phiên bản thư viện có cùng package/class.
- Một API dùng chung bị đóng gói hoặc nạp lại ở loader khác.

Cách khắc phục thường là thống nhất nơi định nghĩa class giao tiếp giữa hai phía, đưa interface dùng chung vào loader cha phù hợp và tránh truyền implementation class qua ranh giới loader nếu không cần thiết.

## 10. Class visibility và cách đặt JAR

Vị trí JAR quyết định thành phần nào có thể nhìn thấy class và ai chịu trách nhiệm nâng cấp nó.

| Vị trí | Phạm vi nhìn thấy | Ví dụ sử dụng |
|---|---|---|
| Java runtime | Toàn tiến trình theo module/runtime rules | Class nền tảng Java |
| Tomcat startup classpath | Thành phần khởi động | Bootstrap/JULI |
| CATALINA_BASE/lib hoặc CATALINA_HOME/lib | Common loader theo cấu hình | Thư viện server hoặc thư viện chia sẻ |
| Shared loader path | Các web application theo cấu hình Shared | Thư viện dùng chung có chủ đích |
| WEB-INF/classes | Một web application | Class của ứng dụng |
| WEB-INF/lib | Một web application | Dependency runtime riêng |

Ví dụ quyết định:

- Servlet API: để Tomcat cung cấp, không đóng gói vào WEB-INF/lib.
- Thư viện JSON chỉ một ứng dụng dùng: đóng gói trong WAR.
- JDBC driver chỉ một ứng dụng dùng: có thể đóng gói trong WAR nếu pool và kiến trúc ứng dụng quản lý driver ở đó.
- JDBC driver được nhiều ứng dụng chia sẻ: có thể đặt trong Common/Shared, nhưng phải quản lý lifecycle và đăng ký driver cẩn thận.
- JAR nội bộ Tomcat: không copy vào WAR để tạo một Tomcat implementation thứ hai.

Đừng đặt một JAR ở cả Common và WEB-INF/lib để “chắc chắn class được tìm thấy”. Điều này có thể tạo ra hai class identity hoặc khiến loader chọn bản không mong muốn.

## 11. Resource loading và ServiceLoader

ClassLoader không chỉ nạp class mà còn cung cấp API tìm resource. Ví dụ:

```java
ClassLoader loader = Thread.currentThread().getContextClassLoader();

URL resource = loader.getResource("application.properties");
Enumeration<URL> all =
        loader.getResources("META-INF/services/com.example.Plugin");

System.out.println(resource);
while (all.hasMoreElements()) {
    System.out.println(all.nextElement());
}
```

Các API thường dùng:

| API | Mục đích |
|---|---|
| ClassLoader.loadClass(name) | Nạp class theo loader |
| Class.forName(name) | Nạp và khởi tạo class bằng defining loader của class gọi phương thức |
| Class.forName(name, initialize, loader) | Chỉ định loader và việc initialize |
| getResource(name) | Tìm resource đầu tiên |
| getResources(name) | Tìm tất cả resource cùng tên |
| ServiceLoader.load(service) | Phát hiện provider theo cơ chế ServiceLoader |

Resource cùng tên có thể tồn tại trong nhiều JAR. Nếu ứng dụng chỉ gọi getResource(), kết quả phụ thuộc thứ tự tìm kiếm của loader. Khi debug cấu hình không được nạp như mong đợi, hãy liệt kê tất cả URL bằng getResources() thay vì chỉ kiểm tra một file.

Khác với Class.forName(name), thao tác ClassLoader.loadClass(name) thông thường chỉ nạp class mà không chủ động khởi tạo nó. Nếu cần kiểm soát việc khởi tạo, có thể dùng Class.forName(name, false, loader) để nạp mà chưa chạy static initializer, hoặc Class.forName(name, true, loader) để yêu cầu khởi tạo.

ServiceLoader thường dùng Thread Context ClassLoader để tìm provider trong các trường hợp thông dụng. Nếu code chạy trên một thread tự tạo hoặc executor có TCCL không phù hợp, provider trong web application có thể không được phát hiện. Hãy kiểm tra TCCL và vị trí file META-INF/services.

## 12. Thread Context ClassLoader (TCCL)

Ngoài quan hệ parent/child, Java thread còn có Thread Context ClassLoader. Đây là loader được lưu trên từng thread và có thể lấy qua:

```java
ClassLoader contextLoader =
        Thread.currentThread().getContextClassLoader();
```

TCCL hữu ích khi thư viện trung gian cần nạp class hoặc resource của ứng dụng nhưng bản thân thư viện nằm trong loader cha. Các framework, JDBC provider, logging plugin và ServiceLoader có thể dựa vào TCCL.

Trong quá trình xử lý web request, Tomcat thiết lập context phù hợp để code ứng dụng có thể tìm class/resource của web application. Tuy nhiên, thread do ứng dụng tự tạo hoặc thread pool tồn tại lâu có thể giữ TCCL tham chiếu đến Webapp ClassLoader cũ sau redeploy.

Khi chủ động thay TCCL, cần lưu và khôi phục giá trị trước đó:

```java
Thread thread = Thread.currentThread();
ClassLoader previous = thread.getContextClassLoader();

try {
    thread.setContextClassLoader(applicationLoader);
    // Gọi thư viện cần TCCL của ứng dụng.
} finally {
    thread.setContextClassLoader(previous);
}
```

Không thay TCCL toàn cục hoặc giữ Webapp ClassLoader trong static field của thư viện dùng chung. Một tham chiếu còn sống có thể giữ toàn bộ class và resource của web application sau khi undeploy.

## 13. Cấu hình classloader trong Tomcat

Các loader được cấu hình chủ yếu trong conf/catalina.properties. Một số thuộc tính thường gặp:

| Thuộc tính | Vai trò |
|---|---|
| common.loader | Đường dẫn cho Common ClassLoader |
| server.loader | Đường dẫn cho Server ClassLoader riêng |
| shared.loader | Đường dẫn cho Shared ClassLoader |
| delegate trên Context Loader | Điều khiển thứ tự parent-first/webapp-first theo hỗ trợ của Tomcat |

Ví dụ thêm một thư mục JAR dùng chung:

```properties
common.loader="${catalina.base}/lib","${catalina.base}/lib/*.jar","${catalina.home}/lib","${catalina.home}/lib/*.jar","${catalina.base}/shared/*.jar"
```

Thay đổi common.loader ảnh hưởng phạm vi class nhìn thấy của nhiều thành phần. Cần giữ các entry mặc định cần thiết nếu thay toàn bộ giá trị; chỉ thêm một path mà vô tình bỏ các thư mục Tomcat mặc định có thể khiến server không khởi động.

Sau khi sửa catalina.properties, cần restart instance để loader được tạo lại. Không giả định thay file cấu hình khi Tomcat đang chạy sẽ làm classloader hiện tại tự nhận JAR mới.

Trước khi đặt thư viện vào Common, hãy trả lời:

1. Thành phần nào cần nhìn thấy class?
2. Có bao nhiêu web application dùng thư viện?
3. Các ứng dụng có cần cùng một phiên bản không?
4. Thư viện có tạo thread, đăng ký driver hoặc giữ static reference không?
5. Có thể nâng cấp/restart tất cả ứng dụng phụ thuộc trong cùng một lần không?

Nếu chỉ một WAR cần JAR, WEB-INF/lib thường là lựa chọn dễ quản lý hơn.

## 14. Chẩn đoán classloading trên Tomcat

Khi gặp lỗi class, hãy xác định tên class, nguồn JAR, loader đã định nghĩa và loader đang yêu cầu class.

### In loader của một class

```java
Class<?> type = com.example.orders.OrderService.class;

System.out.println("Class: " + type.getName());
System.out.println("Loader: " + type.getClassLoader());
System.out.println("Module: " + type.getModule());
System.out.println("Source: " +
        type.getProtectionDomain().getCodeSource());
```

CodeSource có thể là null tùy nguồn class và cách JVM định nghĩa class. Đừng xem null là bằng chứng class không tồn tại.

### Tìm resource từ nhiều vị trí

```java
ClassLoader loader = Thread.currentThread().getContextClassLoader();

Enumeration<URL> urls =
        loader.getResources("application.properties");

while (urls.hasMoreElements()) {
    System.out.println(urls.nextElement());
}
```

Nếu nhiều URL cùng xuất hiện, có thể ứng dụng đang nhìn thấy nhiều bản resource. Xác định URL nào được thư viện chọn và kiểm tra thứ tự loader.

### Log class loading của JVM

Với Java 9 trở lên, có thể bật log class loading:

```bash
java -Xlog:class+load=info -jar application.jar
```

Với Java 8, tùy chọn thường dùng là:

```bash
java -verbose:class ...
```

Đây là ví dụ tham số JVM; khi chạy Tomcat, cần thêm vào CATALINA_OPTS hoặc cơ chế cấu hình JVM của service tương ứng. Log class loading có thể rất lớn, nên chỉ bật trong khoảng thời gian điều tra.

Nếu JVM hỗ trợ jcmd, có thể xem thông tin classloader của tiến trình:

```bash
jcmd <pid> VM.classloaders
jcmd <pid> VM.classloader_stats
```

Tên diagnostic command và mức chi tiết phụ thuộc phiên bản JDK. Chạy jcmd <pid> help để xác nhận lệnh có được hỗ trợ trên JVM đang dùng.

### Các lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| ClassNotFoundException | Loader không tìm thấy class | Kiểm tra JAR, package, loader và classpath |
| NoClassDefFoundError | Class từng được yêu cầu nhưng thiếu khi runtime hoặc khởi tạo trước đó thất bại | Đọc stack trace và nguyên nhân đầu tiên |
| ClassCastException với cùng tên class | Hai defining loader khác nhau | In getClassLoader() ở cả hai phía |
| NoSuchMethodError | Runtime nạp phiên bản class cũ hoặc API khác compile time | Xác định JAR và version thực tế |
| ServiceConfigurationError | Provider thiếu, không tương thích hoặc không nhìn thấy qua TCCL | Kiểm tra META-INF/services và TCCL |
| Resource trả về nội dung cũ | Có nhiều resource cùng tên hoặc thứ tự tìm kiếm khác dự kiến | Liệt kê toàn bộ URL từ getResources() |
| Lỗi chỉ xuất hiện sau redeploy | Classloader cũ còn bị giữ hoặc thư viện chia sẻ có trạng thái cũ | Kiểm tra thread, executor, TCCL, static cache và listener cleanup |

## 15. ClassLoader leak khi reload và redeploy

Khi một web application bị undeploy, Tomcat có thể dừng Context và loại Webapp ClassLoader khỏi cấu trúc quản lý. Tuy nhiên, JVM chỉ thu hồi loader cũ khi không còn tham chiếu sống đến nó hoặc các class do nó định nghĩa.

Một số nguồn giữ reference thường gặp:

- Thread do ứng dụng tạo nhưng không dừng.
- ScheduledExecutorService vẫn tiếp tục chạy.
- ThreadLocal trên thread dùng chung chứa object của ứng dụng.
- TCCL của thread pool trỏ đến Webapp ClassLoader cũ.
- JDBC driver đăng ký toàn cục mà không được deregister đúng cách.
- Logging framework hoặc thư viện tạo thread nền.
- Static registry/cache ở Common loader giữ object từ web application.
- Timer, callback hoặc shutdown hook giữ class của Context.

Khi classloader cũ không được thu hồi, mỗi lần redeploy có thể để lại một nhóm class, metadata và object trong heap. Sau nhiều lần deploy, memory usage tăng dù số ứng dụng đang chạy không đổi.

### Quy trình cleanup

Trong ServletContextListener.contextDestroyed() hoặc cơ chế lifecycle tương đương:

1. Ngừng nhận công việc mới.
2. Hủy scheduler và executor do ứng dụng tạo.
3. Chờ tác vụ đang chạy kết thúc trong thời gian có giới hạn.
4. Đóng connection pool, client và tài nguyên bên ngoài.
5. Xóa ThreadLocal do ứng dụng sở hữu trên các thread phù hợp.
6. Hủy listener/registry và giải phóng reference tĩnh.
7. Deregister JDBC driver do ứng dụng đăng ký nếu ứng dụng chịu trách nhiệm đăng ký.
8. Khôi phục TCCL trên thread mà ứng dụng đã thay đổi.

Không nên dựa vào việc Tomcat tự xử lý mọi thread và resource leak. Tomcat có một số cơ chế phát hiện/cảnh báo, nhưng trách nhiệm đóng tài nguyên ứng dụng vẫn thuộc về code và thư viện được ứng dụng sử dụng.

## 16. Ví dụ thực tế: chọn vị trí đặt thư viện

Giả sử có ba ứng dụng:

- orders.war dùng Jackson 2.17.
- admin.war dùng Jackson 2.15.
- reports.war dùng Jackson 2.17.

Nếu đặt Jackson vào Common loader, cả ba ứng dụng có thể bị ràng buộc với cùng một bản thư viện được chia sẻ. Điều này có thể gây lỗi cho admin.war nếu ứng dụng cần API chỉ có ở phiên bản khác hoặc không tương thích.

Một cách tổ chức phù hợp hơn là:

```text
CATALINA_BASE/
└── webapps/
    ├── orders.war
    │   └── WEB-INF/lib/jackson-2.17.jar
    ├── admin.war
    │   └── WEB-INF/lib/jackson-2.15.jar
    └── reports.war
        └── WEB-INF/lib/jackson-2.17.jar
```

Mỗi Webapp ClassLoader quản lý phiên bản riêng. Đổi lại, mỗi WAR mang dependency của chính nó và pipeline phát hành phải kiểm soát các bản thư viện tương ứng.

Nếu cả ba ứng dụng bắt buộc dùng cùng một API nội bộ và cùng một phiên bản library, có thể cân nhắc Shared/Common loader. Khi đó cần có quy trình nâng cấp đồng bộ, kiểm thử tương thích toàn bộ ứng dụng và restart/redeploy phù hợp.

Servlet API không thuộc nhóm thư viện nên chia sẻ bằng cách tự copy JAR. Tomcat đã cung cấp API phù hợp với phiên bản container.

## 17. Checklist quản lý ClassLoader trong production

- [ ] Xác định phiên bản Tomcat và JDK đang chạy.
- [ ] Phân biệt Bootstrap, System, Common và từng Webapp ClassLoader.
- [ ] Kiểm tra common.loader, server.loader và shared.loader trước khi thêm JAR.
- [ ] Đặt dependency riêng của ứng dụng trong WEB-INF/classes hoặc WEB-INF/lib.
- [ ] Không đóng gói Servlet/JSP/EL/WebSocket API mà container cung cấp.
- [ ] Không đặt cùng một thư viện ở cả Common và WAR nếu không có chủ đích rõ ràng.
- [ ] Chỉ bật delegate=true khi hiểu tác động parent-first.
- [ ] Kiểm tra class identity khi gặp ClassCastException giữa hai class cùng tên.
- [ ] Kiểm tra TCCL và META-INF/services khi ServiceLoader không tìm thấy provider.
- [ ] Xác định nguồn class bằng ClassLoader, CodeSource và log class loading.
- [ ] Dừng executor, thread và scheduler trong quá trình undeploy.
- [ ] Dọn ThreadLocal, JDBC registration và static reference thuộc ứng dụng.
- [ ] Theo dõi heap, classloader statistics và số lần redeploy.
- [ ] Kiểm thử reload/redeploy nhiều lần trong staging để phát hiện memory leak.

Bootstrap, System và Common tạo nền tảng nạp lớp cho Tomcat; mỗi web application có Webapp ClassLoader riêng để giữ các class và thư viện trong phạm vi ứng dụng. Delegation quyết định loader nào được tìm trước, còn class identity phụ thuộc cả tên class lẫn defining loader. Khi đặt thư viện đúng vị trí, kiểm tra TCCL và dọn tài nguyên khi redeploy, hệ thống sẽ giảm xung đột dependency, lỗi liên kết và rò rỉ bộ nhớ.
