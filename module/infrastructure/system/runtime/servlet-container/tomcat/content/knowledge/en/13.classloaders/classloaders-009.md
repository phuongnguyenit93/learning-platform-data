# Xung đột phiên bản thư viện và lỗi liên kết nhị phân

Một ứng dụng Java có thể biên dịch thành công, tạo WAR hợp lệ và được Apache Tomcat phát hiện, nhưng vẫn thất bại khi khởi tạo listener, servlet hoặc khi xử lý request đầu tiên. Stack trace có thể chứa NoSuchMethodError, NoClassDefFoundError, AbstractMethodError, IncompatibleClassChangeError hoặc thông báo loader constraint violation. Những lỗi này thường xuất hiện khi các class được biên dịch với một tập API nhưng JVM thực tế nạp một tập bytecode khác, hoặc cùng một kiểu dữ liệu được định nghĩa bởi những classloader không tương thích.

Trong Tomcat, xác định lỗi phức tạp hơn một chương trình Java chạy độc lập vì mỗi web application có classloader riêng, trong khi container có các thư viện dùng chung. Hai ứng dụng có thể sử dụng hai phiên bản thư viện độc lập; ngược lại, một thư viện đặt nhầm vào phạm vi dùng chung có thể ảnh hưởng nhiều Context. Vì thế, chẩn đoán cần trả lời ba câu hỏi: **class nào đang được nạp**, **classloader nào định nghĩa class đó** và **file JAR hay thư mục nào chứa bytecode thực tế**.

Bài này thuộc chương Classloader của module RUNTIME_SERVLET_CONTAINER_TOMCAT. Trong hành trình học kiến trúc và vận hành servlet container Java, từ connector, vòng đời servlet, classloader, WAR đến JNDI, session, TLS, logging và xử lý sự cố production, việc kiểm soát dependency runtime là điều kiện để deploy ổn định và rollback an toàn.

## 1. Hiểu ba khái niệm dễ bị nhầm

### 1.1. Xung đột phiên bản thư viện

Xung đột phiên bản xảy ra khi các thành phần cần những phiên bản hoặc hợp đồng API không tương thích của cùng thư viện. Ví dụ ứng dụng được biên dịch với library A phiên bản 2 nhưng tại runtime JVM nạp A phiên bản 1. API mới mà ứng dụng gọi không có trong bytecode phiên bản cũ.

Một dạng khác là hai dependency gián tiếp cùng kéo vào các phiên bản khác nhau của thư viện. Build tool sẽ áp dụng quy tắc giải quyết dependency của nó, nhưng phiên bản được chọn có thể không tương thích với một trong các thư viện tiêu thụ.

### 1.2. Binary compatibility

Java biên dịch lời gọi phương thức và truy cập field thành các tham chiếu có tên, kiểu, descriptor và các yêu cầu về class/interface. Khi JVM liên kết (link) bytecode đang chạy với class được nạp ở runtime, các tham chiếu này phải còn hợp lệ.

Một thay đổi có thể cho phép biên dịch lại mã nguồn theo API mới nhưng **không tương thích nhị phân** với ứng dụng đã biên dịch trước đó. Ví dụ, xóa phương thức mà bytecode cũ vẫn gọi có thể gây NoSuchMethodError. Đổi một phương thức từ instance sang static hoặc ngược lại có thể dẫn tới IncompatibleClassChangeError.

Không đồng nhất source compatibility, binary compatibility và behavioral compatibility. Một API không gây LinkageError vẫn có thể thay đổi hành vi, tạo lỗi nghiệp vụ hoặc exception khác.

### 1.3. Class identity

Trong JVM, tên đầy đủ của class chưa đủ xác định kiểu. Định danh runtime của một class gắn với **binary name và defining classloader**. Hai class cùng tên, cùng bytecode, nhưng được định nghĩa bởi hai classloader khác nhau có thể là hai kiểu khác nhau.

Ví dụ, hai WAR cùng có com.example.model.Order trong WEB-INF/classes. Mỗi WAR có WebappClassLoader riêng, nên object Order của WAR A không tự động ép kiểu được thành Order của WAR B. Ngay cả hai thư viện cùng version cũng có thể gặp lỗi nếu đối tượng bị truyền qua ranh giới classloader không tương thích.

Đây là nguyên nhân vì sao việc chỉ so sánh tên JAR hoặc version đôi khi chưa đủ để lý giải ClassCastException và loader constraint violation.

## 2. Cấu trúc classloader của Tomcat

Mô hình mặc định thường được mô tả:

~~~text
                   JVM Bootstrap
                        |
                     System
                        |
                      Common
                     /      \
              Webapp A     Webapp B
              /WEB-INF     /WEB-INF
~~~

| Classloader | Nguồn class chủ yếu | Phạm vi nhìn thấy |
|---|---|---|
| Bootstrap / Java runtime | Các lớp do JDK và runtime cung cấp | JVM và mọi ứng dụng theo quy tắc module/class loading |
| System | Classpath Tomcat startup scripts thiết lập | Tomcat và các classloader con |
| Common | Cấu hình common.loader, thường gồm CATALINA_BASE/lib và CATALINA_HOME/lib | Tomcat và mọi web application |
| Webapp A | WEB-INF/classes và WEB-INF/lib của WAR A | Web application A |
| Webapp B | WEB-INF/classes và WEB-INF/lib của WAR B | Web application B |

Mặc định, Tomcat tạo classloader riêng cho từng Context. Class đặt trong WEB-INF/lib của WAR A không tự nhiên xuất hiện trong WAR B. Việc cô lập này hỗ trợ triển khai các ứng dụng độc lập với phiên bản thư viện riêng.

Tomcat có thể được cấu hình thêm Server và Shared classloader thông qua server.loader và shared.loader trong conf/catalina.properties. Đây là cấu hình nâng cao, **không tồn tại mặc định**, và nên dùng khi có yêu cầu tổ chức rõ ràng.

### 2.1. WEB-INF/classes, WEB-INF/lib và Common lib

Một WAR thường có:

~~~text
inventory.war
└── WEB-INF/
    ├── classes/
    │   └── com/example/inventory/OrderService.class
    └── lib/
        ├── inventory-core-2.3.jar
        ├── jackson-databind-2.x.jar
        └── postgres-driver.jar
~~~

Class ứng dụng và các dependency gắn riêng với ứng dụng thường nằm trong WEB-INF/classes hoặc WEB-INF/lib. Các thư viện hỗ trợ toàn bộ container, nếu thực sự cần dùng chung, có thể thuộc phạm vi Common:

~~~text
$CATALINA_BASE/lib/
$CATALINA_HOME/lib/
~~~

Đường dẫn thực tế phụ thuộc common.loader và cấu hình instance. Không nên đặt toàn bộ JAR ứng dụng vào thư mục lib của Tomcat để “sửa” lỗi ClassNotFoundException. Điều đó mở rộng phạm vi ảnh hưởng, làm phụ thuộc giữa các WAR khó kiểm soát và có thể đòi hỏi restart toàn Tomcat khi thay library dùng chung.

### 2.2. Webapp-first và các ngoại lệ

Trong Tomcat, WebappClassLoader mặc định tìm ở kho class riêng của ứng dụng trước khi giao cho classloader cha, khác với quy tắc parent-first thông thường:

~~~text
JVM Bootstrap
    ↓
WEB-INF/classes
    ↓
WEB-INF/lib/*.jar
    ↓
System / Common
~~~

Đây là thứ tự khái quát đối với phần lớn class ứng dụng. Có các ngoại lệ quan trọng:

- Những class nền tảng của Java runtime không được ghi đè bằng JAR trong WAR.
- Những API Jakarta EE do Tomcat triển khai, như Servlet, JSP, EL và WebSocket, được xử lý theo quy tắc ưu tiên container để tránh ứng dụng ghi đè API của Tomcat.
- Một số thành phần như XML parser có quy tắc riêng theo cơ chế module của JDK.

Vì vậy, không thể khẳng định “mọi JAR trong WEB-INF/lib luôn được ưu tiên hơn Tomcat”. Phải xác định class cụ thể thuộc loại nào.

### 2.3. Thuộc tính delegate

Tomcat cho phép khai báo Loader trong Context:

~~~xml
<Context>
    <Loader delegate="true" />
</Context>
~~~

Mặc định delegate là false. Khi đặt true, webapp classloader dùng hành vi parent-first cho các class chịu điều khiển của thuộc tính này: thử nguồn cha trước rồi mới đến WEB-INF/classes và WEB-INF/lib.

Thay đổi delegate có thể làm một phiên bản thư viện ở Common được chọn thay cho phiên bản trong WAR, hoặc ngược lại. Chỉ đổi thuộc tính này khi đã xác định xung đột cụ thể và đã kiểm tra toàn bộ ứng dụng. Nó không phải mẹo sửa mọi lỗi LinkageError.

## 3. Vì sao build thành công nhưng deploy hoặc request lại lỗi?

Build tool giải quyết dependency theo cấu hình của project. JVM khi Tomcat chạy lại nạp class từ cấu trúc runtime mà nó thực sự nhìn thấy. Hai tập hợp này không nhất thiết giống nhau.

~~~mermaid
flowchart TD
    A[Mã nguồn ứng dụng] --> B[Compile với API phiên bản X]
    B --> C[Tạo WAR và dependency runtime]
    C --> D[Tomcat tạo WebappClassLoader]
    D --> E{Class runtime đúng API X?}
    E -->|Có| F[Liên kết phương thức và field thành công]
    E -->|Không| G[NoSuchMethodError hoặc lỗi liên kết]
    D --> H{Class đi qua ranh giới loader?}
    H -->|Có và identity khác| I[ClassCastException hoặc loader constraint violation]
~~~

Một số lý do khiến compile-time và runtime khác nhau:

- Maven hoặc Gradle giải quyết dependency gián tiếp sang version khác dự kiến.
- WAR không chứa JAR mà ứng dụng cần, hoặc đóng gói thừa nhiều bản của cùng thư viện.
- Thư viện cũ nằm trong CATALINA_BASE/lib hoặc CATALINA_HOME/lib.
- Một framework nạp class qua reflection, SPI hoặc ServiceLoader tại runtime.
- Build và deploy dùng artifact khác nhau; một WAR cũ hoặc thư mục exploded cũ vẫn đang chạy.
- Một phần ứng dụng được nâng version còn một plugin, extension hoặc thư viện nội bộ vẫn biên dịch theo ABI cũ.
- Một API Servlet/Jakarta không cùng thế hệ với phiên bản Tomcat đang vận hành.

Vì class có thể được nạp hoặc khởi tạo muộn, một lỗi liên kết có thể chỉ xuất hiện khi request đầu tiên đến endpoint có sử dụng class đó. Tomcat process vẫn sống và các Context khác vẫn phục vụ bình thường.

## 4. Nhận diện các lỗi thường gặp

| Lỗi hoặc triệu chứng | Ý nghĩa thường gặp | Hướng kiểm tra đầu tiên |
|---|---|---|
| NoSuchMethodError | Bytecode gọi phương thức/constructor không còn với descriptor mong đợi | Version JAR và chữ ký phương thức runtime |
| NoSuchFieldError | Bytecode tham chiếu field không có trong class runtime | JAR chứa class, tên và kiểu field |
| AbstractMethodError | Một lời gọi tới method cần triển khai nhưng implementation runtime không cung cấp hợp lệ | Version interface và implementation |
| IncompatibleClassChangeError | Thay đổi không tương thích như static/instance, class/interface hoặc method dispatch | ABI lúc compile và class runtime |
| IllegalAccessError | Bytecode truy cập class/member không còn quyền truy cập hợp lệ | Visibility, module boundary và version |
| VerifyError | JVM verifier phát hiện bytecode không đáp ứng ràng buộc kiểu/cấu trúc | JAR bị thay, bytecode instrumentation, thay đổi hierarchy |
| UnsupportedClassVersionError | Bytecode có class-file version JVM hiện tại chưa hỗ trợ | JDK build và JDK chạy Tomcat |
| NoClassDefFoundError | JVM không thể định nghĩa/sử dụng class cần thiết; có thể do thiếu dependency hoặc khởi tạo class từng lỗi | Log lỗi gốc, classpath và static initializer |
| ClassNotFoundException | Lệnh nạp class theo tên không tìm thấy class; đây là checked exception, không phải LinkageError | ClassLoader được dùng, tên class và JAR |
| ClassCastException | Object không ép được sang kiểu mong đợi; có thể do cùng tên class từ hai loader | Defining loader của hai phía, đường truyền object |
| ServiceConfigurationError | Lỗi ServiceLoader/SPI, provider không tìm thấy hoặc không tương thích với API | META-INF/services, API/provider loader, TCCL |

NoSuchMethodError, NoSuchFieldError, AbstractMethodError và một số lỗi trên thuộc họ LinkageError. ClassNotFoundException và ClassCastException không thuộc họ đó, nhưng trong Tomcat có thể có cùng nguyên nhân gốc là dependency/runtime classloader sai.

### 4.1. NoSuchMethodError

Một thư viện được biên dịch để gọi:

~~~java
String text = formatter.format("hello");
~~~

Nếu bytecode runtime của Formatter chỉ còn phương thức format() không tham số, phương thức format(String) không được tìm thấy khi liên kết:

~~~text
java.lang.NoSuchMethodError:
  'java.lang.String com.example.text.Formatter.format(java.lang.String)'
~~~

Đây không phải lỗi “quên import”; nó chỉ ra bytecode thực tế không khớp tham chiếu đã biên dịch. Cần xác định class Formatter nào JVM đang nạp, không chỉ kiểm tra version khai báo trong pom.xml hay build.gradle.

### 4.2. NoClassDefFoundError

Ví dụ:

~~~text
java.lang.NoClassDefFoundError: com/example/sdk/Client
~~~

Có thể JAR chứa Client không có trong runtime, hoặc class này phụ thuộc vào một class khác bị thiếu. Nhưng cũng có trường hợp:

~~~text
java.lang.NoClassDefFoundError: Could not initialize class
  com.example.sdk.ClientHolder
~~~

Trường hợp thứ hai có thể xảy ra sau khi static initializer của ClientHolder đã lỗi trong một lần khởi tạo trước, thường với ExceptionInInitializerError ban đầu. Phải tìm **exception đầu tiên** trong cùng quá trình chạy; chỉ thêm JAR mới không chắc sửa được lỗi.

### 4.3. ClassCastException cùng tên class

Hai class cùng tên có thể khác identity vì được định nghĩa bởi hai loader:

~~~text
com.example.shared.Event loaded by WebappClassLoader A
com.example.shared.Event loaded by WebappClassLoader B
~~~

Một đối tượng Event từ A không phải kiểu Event từ B. Nếu API giao tiếp giữa các ứng dụng hoặc plugin đi qua ranh giới classloader, cần đảm bảo các kiểu chia sẻ được định nghĩa ở loader chung có chủ đích hoặc chuyển dữ liệu qua định dạng trung lập như JSON với hợp đồng rõ ràng.

### 4.4. LinkageError: loader constraint violation

Khi JVM xác minh các kiểu xuất hiện trong lời gọi method vượt qua ranh giới classloader, có thể hình thành các ràng buộc về identity. Nếu hai loader đã định nghĩa những class cùng binary name nhưng identity không thống nhất theo yêu cầu của lời gọi, JVM có thể báo loader constraint violation.

Không nên chữa lỗi này bằng cách ép kiểu, catch LinkageError rồi tiếp tục hoặc đổi ngẫu nhiên thuộc tính delegate. Hãy xem chính xác tên class bị ràng buộc, hai loader liên quan và điểm giao tiếp giữa API dùng chung với implementation của ứng dụng.

## 5. Các kịch bản xung đột thư viện trong Tomcat

### 5.1. Hai dependency gián tiếp cần những version khác nhau

Giả sử Inventory API phụ thuộc:

~~~text
inventory-app
├── reporting-client
│   └── format-core 1.x
└── document-exporter
    └── format-core 2.x
~~~

Build tool thường chỉ chọn một version format-core cho cấu hình runtime nhất định. Nếu reporting-client được biên dịch với method có ở 1.x nhưng method đó bị xóa trong 2.x, nó có thể gây NoSuchMethodError khi request gọi chức năng báo cáo. Chiều ngược lại cũng có thể xảy ra nếu version được chọn quá cũ.

Những việc cần xác minh:

1. Dependency tree **đã giải quyết** chứ không chỉ danh sách dependency khai báo trực tiếp.
2. Version thực sự có trong WAR sau đóng gói.
3. API/ABI mà reporting-client và document-exporter được biên dịch để sử dụng.
4. Class thực sự được JVM tải khi request chạy.

Không mặc định chọn version cao nhất sẽ sửa được lỗi: library mới có thể xóa API cũ hoặc thay đổi hợp đồng binary.

### 5.2. Thư viện chung ở Tomcat/lib khác phiên bản trong WAR

Giả sử Tomcat có:

~~~text
$CATALINA_BASE/lib/example-codec-1.0.jar
~~~

Trong khi WAR có:

~~~text
WEB-INF/lib/example-codec-2.0.jar
~~~

Với các class ứng dụng thông thường, WebappClassLoader của Tomcat mặc định tìm trong WEB-INF/lib trước, nên WAR có thể nạp version 2.0. Nhưng code do Common loader nạp không thể tự nhìn thấy các class chỉ có ở Webapp loader con, và một API hoặc đối tượng trao đổi qua hai phạm vi này có thể gây lỗi identity hoặc linkage.

Nếu cấu hình Loader delegate=true, thứ tự ưu tiên thay đổi và version 1.0 từ Common có thể được chọn trước. Việc này có thể làm một ứng dụng đang chạy tốt với 2.0 bắt đầu gặp NoSuchMethodError.

**Nguyên tắc:** library riêng của ứng dụng nên đặt trong WAR. Chỉ đặt JAR ở phạm vi Common khi container hoặc nhiều ứng dụng thực sự cần chia sẻ class đó và có hợp đồng version được kiểm soát.

### 5.3. Đóng gói Servlet API hoặc dùng sai namespace

Tomcat cung cấp các API Servlet/JSP tương ứng với nhánh Tomcat đang chạy. Ví dụ, Tomcat 9 triển khai API dùng package javax.servlet, còn Tomcat 10.1 dùng jakarta.servlet.

Nếu một WAR viết cho javax.servlet được đưa trực tiếp vào Tomcat 10.1 mà chưa migration, các lớp Servlet hoặc Listener có thể không tương thích. Những package này là các type khác nhau; chỉ thêm JAR API cũ vào WEB-INF/lib không biến javax.servlet.Servlet thành jakarta.servlet.Servlet.

Một ứng dụng dành cho Tomcat 10.1 thường khai báo Servlet API để **compile** nhưng không đóng gói implementation/API do Tomcat cung cấp vào WAR. Ví dụ Maven:

~~~xml
<dependency>
    <groupId>jakarta.servlet</groupId>
    <artifactId>jakarta.servlet-api</artifactId>
    <version>6.0.0</version>
    <scope>provided</scope>
</dependency>
~~~

Với Gradle, có thể dùng cấu hình compileOnly để không đưa dependency này vào runtime WAR theo quy trình đóng gói phù hợp:

~~~groovy
dependencies {
    compileOnly 'jakarta.servlet:jakarta.servlet-api:6.0.0'
}
~~~

Version API phải khớp nhánh Tomcat và mức đặc tả thực sự được hỗ trợ. Ví dụ chỉ nhằm minh họa Tomcat 10.1; không áp dụng máy móc cho Tomcat 9 hoặc 11.

### 5.4. JDBC driver và JNDI DataSource

Phạm vi classloader đặc biệt quan trọng khi Tomcat tự tạo DataSource từ Context Resource. Pool và factory do Tomcat nạp ở phạm vi container có thể cần nhìn thấy JDBC driver ở Common loader. Một driver chỉ có trong WEB-INF/lib có thể không hiện diện với factory của container.

Ngược lại, nếu ứng dụng tự tạo DataSource/pool trong Webapp classloader, việc để driver trong WEB-INF/lib có thể phù hợp. Cần biết **ai tạo pool** và **classloader nào nạp factory**.

Tomcat cũng có cơ chế JDBC driver scan lúc startup và logic ngăn memory leak. Một JDBC driver do webapp tự đăng ký với DriverManager cần được quản lý và deregister phù hợp khi Context dừng. Không chỉ thêm hoặc di chuyển driver giữa các thư mục mà không kiểm tra vòng đời và tất cả ứng dụng dùng chung.

### 5.5. SPI, ServiceLoader, logging và Thread Context ClassLoader

Nhiều thư viện tìm implementation qua META-INF/services, ServiceLoader, annotation scanning hoặc reflection. Chúng có thể dùng Thread Context ClassLoader (TCCL) để tìm provider.

Ví dụ API nằm ở Common nhưng provider được đóng gói trong WAR. Nếu một thư viện sử dụng sai classloader khi tra cứu provider, có thể gặp ServiceConfigurationError, ClassNotFoundException hoặc provider không assignable với service type.

Các bước kiểm tra:

- JAR chứa API/service interface nằm ở đâu?
- Provider implementation nằm ở đâu?
- META-INF/services có đúng tên interface và implementation không?
- TCCL của thread đang thực thi là classloader nào?
- Có hơn một bản API service interface ở Common và WEB-INF/lib không?

Hệ thống logging cũng có thể gặp rắc rối tương tự nếu API, binding/provider và bridge được phân bố qua những loader khác nhau. Không nên copy hàng loạt logging JAR vào Tomcat/lib nếu chưa có thiết kế logging tập trung.

### 5.6. Shaded/fat JAR và thư viện bị đóng gói hai lần

Một dependency có thể được “shading” vào JAR khác. Vì vậy, dù WEB-INF/lib chỉ xuất hiện một tên JAR, class trùng vẫn có thể nằm bên trong hai artifact. Shading mà không relocation package có thể tạo xung đột khó nhận thấy.

Relocation cho phép đổi package của thư viện được đóng gói, nhưng cần cập nhật hoặc merge chính xác META-INF/services, resource, reflection configuration và các class name được tạo động. Một JAR shaded không có nghĩa mặc nhiên an toàn về classloader.

### 5.7. Phiên bản bytecode vượt quá JDK runtime

Ví dụ ứng dụng được biên dịch cho JDK mới nhưng Tomcat chạy trên JVM cũ:

~~~text
java.lang.UnsupportedClassVersionError:
  com/example/inventory/OrderService has been compiled
  by a more recent version of the Java Runtime
~~~

Đây là vấn đề tương thích class-file version. Kiểm tra JDK chạy **process Tomcat** thay vì chỉ JDK của IDE/CI. Khi cần hỗ trợ một runtime cũ, dùng mức release phù hợp ở build và kiểm tra tất cả dependency có hỗ trợ mức Java đó hay không.

## 6. Bài thực hành tái hiện NoSuchMethodError

Ví dụ sau chứng minh khác biệt giữa phiên bản biên dịch và phiên bản runtime bằng Java thuần, sau đó áp dụng cùng nguyên lý cho WAR. Không cần Tomcat để tái hiện bản chất của lỗi.

### 6.1. Phiên bản library lúc compile

Giả sử file src/v1/com/example/text/Formatter.java có nội dung:

~~~java
package com.example.text;

public class Formatter {
    public static String format(String input) {
        return input.trim();
    }
}
~~~

Ứng dụng App.java:

~~~java
import com.example.text.Formatter;

public class App {
    public static void main(String[] args) {
        System.out.println(Formatter.format(" Tomcat "));
    }
}
~~~

Đầu ra khi ứng dụng được compile và chạy với Formatter v1 là Tomcat (đã loại khoảng trắng).

### 6.2. Thay library ở runtime

Trong src/v2/com/example/text/Formatter.java, giả sử phiên bản mới đã xóa method format(String):

~~~java
package com.example.text;

public class Formatter {
    public static String format() {
        return "new-api";
    }
}
~~~

Biên dịch App với v1, rồi chạy với v2. Ví dụ lệnh trên Linux/macOS, trong thư mục có hai cây source như mô tả:

~~~bash
mkdir -p out/v1 out/v2 out/client dist

javac -d out/v1 src/v1/com/example/text/Formatter.java
jar --create --file dist/formatter-v1.jar -C out/v1 .

javac -cp dist/formatter-v1.jar -d out/client src/client/App.java

javac -d out/v2 src/v2/com/example/text/Formatter.java
jar --create --file dist/formatter-v2.jar -C out/v2 .

# Cố ý thay v1 bằng v2 trong runtime classpath.
java -cp dist/formatter-v2.jar:out/client App
~~~

Trên Windows, dấu phân cách giữa các phần tử classpath là dấu chấm phẩy, ví dụ:

~~~powershell
java -cp "dist/formatter-v2.jar;out/client" App
~~~

Kết quả dự kiến là NoSuchMethodError cho Formatter.format(String), vì App.class vẫn chứa tham chiếu đến method v1. Để chứng minh sự khác biệt, so sánh chữ ký method bằng javap:

~~~bash
javap -classpath dist/formatter-v1.jar -p com.example.text.Formatter
javap -classpath dist/formatter-v2.jar -p com.example.text.Formatter
~~~

Hãy liên hệ với Tomcat: thay classpath bằng các nguồn mà WebappClassLoader nhìn thấy. Nếu WAR được build với formatter-v1.jar nhưng file thực tế được classloader chọn là formatter-v2.jar, nguyên lý lỗi cũng giống ví dụ.

### 6.3. Cách khắc phục

Có hai lựa chọn đúng về nguyên tắc:

- Dùng runtime library giữ nguyên ABI mà ứng dụng đã biên dịch để gọi.
- Chuyển mã ứng dụng sang API mới, biên dịch và kiểm thử lại toàn bộ artifact đi kèm version runtime mới.

Không sửa bằng cách bắt NoSuchMethodError, dùng reflection để gọi method còn tồn tại một cách tùy tiện hoặc thêm cả hai JAR vào classpath để JVM tự chọn. Cần xác định version chuẩn và bảo đảm chỉ có một nguồn class phù hợp tại phạm vi classloader liên quan.

## 7. Quan sát class được nạp từ đâu

Khi gặp LinkageError, dữ liệu có giá trị nhất là class **thực sự** được runtime nạp. Kiểm tra tên file trong repository chỉ là bước đầu.

### 7.1. In defining classloader và code source

Ví dụ phương thức chẩn đoán Java có thể đặt tạm trong mã ứng dụng:

~~~java
import java.security.CodeSource;
import java.security.ProtectionDomain;

public final class ClassOrigin {
    public static void log(Class<?> type) {
        ClassLoader loader = type.getClassLoader();
        ProtectionDomain domain = type.getProtectionDomain();
        CodeSource source = domain == null
                ? null
                : domain.getCodeSource();

        System.out.printf(
                "class=%s loader=%s source=%s%n",
                type.getName(),
                loader,
                source == null ? "(unknown or runtime module)"
                        : source.getLocation()
        );
    }
}
~~~

Ví dụ sử dụng:

~~~java
ClassOrigin.log(com.example.text.Formatter.class);
System.out.println("TCCL=" +
        Thread.currentThread().getContextClassLoader());
~~~

Với class do JDK cung cấp, getClassLoader() có thể trả null. CodeSource cũng có thể null; đừng suy ra “không có file” hoặc “bị lỗi” chỉ từ giá trị này. Trong một số trường hợp nguồn được biểu diễn bằng URL JAR hoặc vị trí do container tạo.

Thông tin source path hữu ích cho log nội bộ khi điều tra, nhưng không đưa đường dẫn server, thông tin file nhạy cảm hoặc cấu hình classloader vào response public.

### 7.2. Tìm nhiều resource cùng tên

Nếu nghi có nhiều bản cùng một class, liệt kê resource từ classloader phù hợp:

~~~java
import java.net.URL;
import java.util.Enumeration;

ClassLoader loader =
        Thread.currentThread().getContextClassLoader();

Enumeration<URL> urls = loader.getResources(
        "com/example/text/Formatter.class");

while (urls.hasMoreElements()) {
    System.out.println(urls.nextElement());
}
~~~

TCCL không luôn trùng defining classloader của class đang lỗi. Đoạn mã trên liệt kê nguồn nhìn thấy qua TCCL hiện tại; cần so sánh với nguồn của class bị lỗi và loader đang gọi nó. Một resource được tìm thấy không chứng minh nó đã được JVM chọn để định nghĩa class. Dùng CodeSource để xác định nguồn class đã load.

### 7.3. Quan sát JVM class loading

Trên JDK hiện đại, có thể sử dụng unified logging khi khởi động một instance thử nghiệm:

~~~text
-Xlog:class+load=info
~~~

JVM có thể ghi class được nạp cùng nguồn. Tùy phiên bản JDK và mức log, output có thể rất lớn. Chỉ bật với thời gian kiểm thử có kiểm soát; nếu cấu hình log ra file phải dự trù dung lượng và vòng đời log. Có thể dùng Java Flight Recorder hoặc công cụ quan sát class loading tương đương nếu đội vận hành đã triển khai.

Khi nghi ngờ Tomcat dùng JDK hoặc startup options khác kỳ vọng, kiểm tra command line của đúng process:

~~~bash
jcmd <PID> VM.command_line
~~~

Thay <PID> bằng PID thực tế. Lệnh cần JDK tools và quyền attach phù hợp. Việc gọi trên môi trường container hoặc service bị giới hạn quyền có thể không khả dụng.

## 8. Kiểm tra dependency ở ba giai đoạn

Không chỉ kiểm tra pom.xml hoặc build.gradle. Muốn kết luận chính xác, cần xem sự khác biệt giữa dependency được giải quyết khi build, artifact đã đóng gói và class runtime thực sự được nạp.

### 8.1. Maven dependency tree

Trong project Maven, chạy ở thư mục project:

~~~bash
mvn dependency:tree

# Lọc nhóm dependency cần điều tra.
mvn dependency:tree -Dincludes=org.apache.commons:commons-lang3
~~~

Với Maven, các phiên bản dependency gián tiếp có thể bị ảnh hưởng bởi dependency mediation và dependencyManagement/BOM. Hãy xem version được chọn cuối cùng và đường đi kéo dependency đó vào project. Khi nâng cấp một thư viện nền, xác minh các thành phần phụ thuộc vẫn hỗ trợ ABI mới.

### 8.2. Gradle dependency graph

Trong project Gradle:

~~~bash
./gradlew dependencies --configuration runtimeClasspath

# Xem tại sao một dependency/version được chọn.
./gradlew dependencyInsight \
  --dependency commons-lang3 \
  --configuration runtimeClasspath
~~~

Trên Windows, dùng gradlew.bat thay cho ./gradlew nếu phù hợp. Build variant, source set hoặc plugin có thể dùng configuration khác; hãy chọn configuration tương ứng với WAR runtime đang nghiên cứu.

Kết quả dependency tree không chứng minh thư viện đã được đóng gói đúng; cần kiểm tra artifact cuối cùng.

### 8.3. Kiểm tra WAR đã được phát hành

Giả sử artifact đầu ra tên target/inventory.war:

~~~bash
# Liệt kê nội dung WAR.
jar tf target/inventory.war

# Xác nhận các dependency bên trong WEB-INF/lib.
jar tf target/inventory.war | grep '^WEB-INF/lib/'
~~~

Trên PowerShell:

~~~powershell
jar tf target\inventory.war | Select-String '^WEB-INF/lib/'
~~~

Kiểm tra xem WAR có đúng version JAR không, có file cũ hay dependency thừa không, và servlet-api có bị đóng gói vào WAR không. Khi nghi trùng class, phải kiểm tra **bên trong từng JAR liên quan**, vì lệnh jar tf trên WAR chỉ liệt kê tên nested JAR, không tự liệt kê toàn bộ class nằm bên trong nested JAR đó.

Tốt nhất lưu checksum của WAR đã kiểm thử, rồi đối chiếu với artifact thực sự đã deploy. Điều này tránh điều tra một bản build trong khi production đang chạy bản khác.

### 8.4. So sánh chữ ký method bằng javap

Ví dụ:

~~~bash
javap -classpath example-lib-v1.jar -p com.example.api.Client
javap -classpath example-lib-v2.jar -p com.example.api.Client
~~~

Với lỗi khó đọc, tùy chọn -s có thể hiện JVM type descriptor, còn -c có thể hiện instruction gọi method:

~~~bash
javap -classpath example-lib-v1.jar -p -s com.example.api.Client
javap -classpath app-classes -c com.example.inventory.OrderService
~~~

Đặc biệt chú ý đến tên method, tham số, kiểu trả về, static/instance và visibility. Khi so sánh bytecode nhiều release, nhớ rằng multi-release JAR có thể chứa class dành riêng cho một phiên bản Java; javap có tùy chọn --multi-release để chọn phiên bản khi cần.

### 8.5. jdeps hỗ trợ nhưng không giải quyết thay JVM

jdeps có thể phân tích dependency ở mức bytecode và giúp phát hiện reference đến package hoặc module. Nó hữu ích để xem những library nào có quan hệ tĩnh, nhưng không phát hiện đầy đủ class được nạp bằng reflection, ServiceLoader hoặc cấu hình runtime. Với lỗi LinkageError, vẫn phải kết hợp log và nguồn class thực tế.

## 9. Quy trình chẩn đoán production theo từng bước

Khi Tomcat báo lỗi liên quan đến class, hãy khoanh vùng trước khi thay đổi thư viện.

### Bước 1: Xác định phạm vi lỗi

Ghi lại:

- Tên Context và context path bị ảnh hưởng.
- Thời điểm deploy, request đầu tiên xuất hiện lỗi và thay đổi gần nhất.
- Phiên bản Tomcat, JDK runtime và CATALINA_BASE.
- Một hay nhiều ứng dụng cùng bị ảnh hưởng.
- Lỗi xuất hiện khi Context startup, servlet/filter init hay trong request.

Nếu chỉ một WAR lỗi sau release, bắt đầu từ WAR và WEB-INF/lib của ứng dụng đó. Nếu nhiều ứng dụng đồng thời lỗi sau khi cập nhật Common lib hoặc JDK, bắt đầu từ thư viện dùng chung và cấu hình Tomcat.

### Bước 2: Lưu stack trace hoàn chỉnh

Thu thập log của Context và ứng dụng ở thời điểm lỗi. Trên Tomcat phổ biến, có thể có catalina.<date>.log, localhost.<date>.log và log ứng dụng theo cấu hình JULI/framework. Tên file phụ thuộc instance và cách cấu hình logging.

Xác định:

1. Loại error/exception thực tế.
2. Tên class, method hoặc field trong thông báo.
3. Class gọi nó ở stack frame gần nhất.
4. Những dòng Caused by, đặc biệt exception khởi tạo đầu tiên.
5. Context classloader và file/JAR bị đề cập.

Ví dụ:

~~~text
java.lang.NoSuchMethodError:
  'java.lang.String com.example.text.Formatter.format(java.lang.String)'
    at com.example.inventory.InvoiceService.render(InvoiceService.java:81)
    at com.example.inventory.InvoiceServlet.doGet(InvoiceServlet.java:52)
~~~

Điểm cần kiểm tra là Formatter.format(String), không nhất thiết là InvoiceServlet. Servlet chỉ là caller làm lộ lỗi.

### Bước 3: Xác định defining classloader và CodeSource

Sử dụng log có kiểm soát hoặc phương thức ClassOrigin ở phần trước để xác định version Formatter JVM đã tải. Đồng thời kiểm tra classloader và code source của thành phần gọi nó nếu có thể.

Đừng nhầm resource mà TCCL nhìn thấy với class đã được define. Nếu cần, bật class-loading log trong môi trường thử nghiệm để tìm bằng chứng trực tiếp.

### Bước 4: Đối chiếu WAR và Common lib

So sánh artifact hiện tại với dependency graph và thư viện trong:

~~~text
WEB-INF/classes/
WEB-INF/lib/
$CATALINA_BASE/lib/
$CATALINA_HOME/lib/
~~~

Chỉ các đường dẫn đó mới không đủ nếu instance dùng common.loader, server.loader hoặc shared.loader tùy chỉnh. Khi đó phải kiểm tra cấu hình loader hiệu lực và nơi thực sự chứa class.

### Bước 5: So sánh ABI

Dùng javap trên đúng JAR compile-time và runtime. Kiểm tra method descriptor, interface hierarchy và visibility. Nếu class chỉ được tạo bằng reflection hoặc qua provider, xác minh resource META-INF/services, tên provider và API được provider triển khai.

### Bước 6: Sửa đúng phạm vi và build lại artifact

Chọn một phương án có chủ đích: đồng bộ version dependency, sửa dependency scope, gỡ JAR trùng, di chuyển một library thực sự thuộc container về Common hoặc chuyển library ứng dụng về WAR. Khi đổi shared lib, đánh giá ảnh hưởng đến mọi Context.

### Bước 7: Kiểm thử và phục hồi

Kiểm tra startup, request gây lỗi, readiness, endpoint nghiệp vụ và các ứng dụng khác trên instance. Nếu sửa lỗi bằng cập nhật Common lib, dự kiến cần restart Tomcat để classloader dùng chung được tạo lại. Nếu chỉ thay WAR, triển khai lại đúng Context theo quy trình và đánh giá session đang hoạt động.

~~~mermaid
flowchart TD
    A[LinkageError hoặc class loading error] --> B[Xác định Context, JDK, timestamp]
    B --> C[Đọc error và caller trong stack trace]
    C --> D[In classloader và CodeSource]
    D --> E{Class đến từ đâu?}
    E -->|WEB-INF/lib| F[Kiểm tra WAR và dependency graph]
    E -->|Common hoặc Shared| G[Kiểm tra Tomcat lib và loader config]
    F --> H[So sánh ABI bằng javap]
    G --> H
    H --> I[Đồng bộ version và phạm vi thư viện]
    I --> J[Build, deploy và kiểm tra lại]
~~~

## 10. Các phương án sửa lỗi và đánh đổi

| Giải pháp | Khi nào dùng | Lưu ý |
|---|---|---|
| Đồng bộ version qua BOM hoặc dependency management | Nhiều module dùng cùng thư viện với version lệch nhau | Kiểm thử binary và behavioral compatibility |
| Loại dependency gián tiếp xung đột | Một transitive dependency kéo version không mong muốn | Kiểm tra module khác có cần dependency đó không |
| Đặt thư viện ứng dụng vào WEB-INF/lib | Thư viện chỉ thuộc một WAR | Không tạo bản duplicate ở Common |
| Giữ thư viện container ở Common | Tài nguyên do container/factory khởi tạo cần cùng thư viện | Cần quản lý version chung và restart khi thay |
| Chuyển Servlet API sang provided/compileOnly | API do Tomcat cung cấp | Dùng namespace và version phù hợp |
| Rebuild plugin/integration theo API mới | Library đã thay đổi ABI | Cùng kiểm thử implementation và caller |
| Shade với package relocation có kiểm soát | Bắt buộc dùng hai implementation không tương thích trong cùng loader | Rà soát SPI, resource, reflection và license |
| Tách ứng dụng hoặc thành phần thành process độc lập | Không thể thống nhất thư viện dùng chung | Chi phí vận hành và giao tiếp tăng |

### 10.1. Dependency version là hợp đồng của cả hệ thống

Khi quyết định nâng một thư viện nền, cần xác minh mọi module thực sự gọi API của nó. Một BOM hoặc constraint đảm bảo version được giải quyết nhất quán nhưng không tự sửa mã đã biên dịch với ABI cũ.

Nếu muốn version hóa độc lập giữa các ứng dụng, giữ dependency trong WEB-INF/lib của mỗi WAR và hạn chế API xuyên Context. Nếu bắt buộc chia sẻ dữ liệu giữa các ứng dụng, ưu tiên thông điệp hoặc giao thức ổn định thay vì truyền object Java trực tiếp giữa các WebappClassLoader.

### 10.2. Có nên đặt delegate=true để sửa lỗi?

Đôi khi lỗi biến mất khi bật parent-first vì ứng dụng được nạp một thư viện phiên bản Common. Nhưng đó chỉ là thay đổi thứ tự chọn class, không chứng minh cấu hình đã hợp lý. Một class khác có thể bắt đầu gặp lỗi vì version Common không tương thích với library ứng dụng.

Hãy dùng delegate=true như một quyết định kiến trúc có kiểm thử, không dùng như giải pháp mặc định khi xuất hiện NoSuchMethodError. Cần ghi nhận class nào bắt buộc do parent cung cấp và lý do.

### 10.3. Đừng thay JAR nóng một cách tùy tiện

Class một khi đã được định nghĩa bởi classloader không tự thay đổi chỉ vì file JAR trên disk được ghi đè. Copy một version mới vào WEB-INF/lib của ứng dụng đang chạy có thể gây trạng thái không nhất quán giữa class đã nạp và class nạp sau. Thay Common lib lại có phạm vi JVM rộng hơn.

Với production, nên xây artifact bất biến, triển khai theo quy trình redeploy/rolling/canary, kiểm tra log và rollback bằng artifact đã biết hoạt động. Không xóa cache/work/log hoặc restart nhiều lần trước khi lưu bằng chứng.

## 11. Reload, classloader cũ và rò rỉ bộ nhớ

Mỗi lần reload hoặc redeploy Context, Tomcat có thể tạo một WebappClassLoader mới để nạp lại class ứng dụng. Classloader cũ chỉ được thu hồi khi không còn reference mạnh giữ lại nó hoặc các object/class mà nó nạp.

Những nguồn giữ reference thường gặp:

- Thread hoặc scheduler do ứng dụng tạo nhưng chưa dừng.
- ThreadLocal hoặc InheritableThreadLocal trên thread sống lâu.
- JDBC driver do ứng dụng đăng ký nhưng chưa deregister.
- Static cache hoặc singleton ở classloader cha giữ object của webapp.
- Listener, timer, callback, MBean hoặc registry đăng ký ở phạm vi toàn JVM.
- Provider hoặc thư viện dùng TCCL sai và giữ WebappClassLoader cũ.

Triệu chứng có thể là metaspace/heap tăng sau nhiều lần redeploy, log Tomcat cảnh báo webapp started a thread but failed to stop it, hoặc classloader của Context cũ vẫn còn trong heap dump.

Tomcat có cơ chế bảo vệ và cảnh báo một số kiểu memory leak, nhưng ứng dụng vẫn phải quản lý tài nguyên mà mình sở hữu. Dừng executor, unregister callback, đóng client và dọn ThreadLocal đúng vòng đời của Context.

Nếu Tomcat Manager được cài và bảo vệ, chức năng kiểm tra leaking web applications có thể giúp nhận biết Context đã dừng mà classloader cũ vẫn tồn tại. Các tính năng này cần quyền quản trị; không mở Manager công khai chỉ để debug.

## 12. Thực hành phân tích lỗi sau một lần nâng thư viện

Giả sử một ứng dụng chạy Tomcat 10.1 có cấu trúc:

~~~text
inventory.war
└── WEB-INF/lib/
    ├── report-service-3.0.jar
    └── text-format-2.0.jar
~~~

Sau release, endpoint xuất báo cáo trả 500 và log ghi NoSuchMethodError cho text-format.TextWriter.render(String). Request khác vẫn hoạt động.

Quy trình xử lý:

1. Xác nhận JVM và Connector vẫn hoạt động, lỗi chỉ xuất hiện trong chức năng report.
2. Đọc stack trace, ghi lại tên method, descriptor và class caller.
3. Dùng CodeSource hoặc log class load xác định text-format JAR đang thực sự được JVM nạp.
4. Kiểm tra report-service-3.0.jar được biên dịch với text-format version nào.
5. Dùng javap so sánh method render(String) giữa version build và runtime.
6. Kiểm tra Maven/Gradle dependency resolution và nội dung WAR đã phát hành.
7. Quyết định nâng report-service lên bản tương thích text-format 2.0, hoặc dùng bản text-format mà report-service được hỗ trợ.
8. Build WAR mới, kiểm tra endpoint, các luồng lỗi và dependency quan trọng trên staging.
9. Triển khai có kiểm soát, giữ WAR trước đó để rollback nếu số lỗi/latency tăng.

Nếu cùng thời điểm Tomcat/lib cũng có text-format 1.0, phải kiểm tra classloader và Loader delegate trước khi kết luận version nào được nạp. Nếu method lỗi thuộc thư viện được container sử dụng, không được chỉ kiểm tra WEB-INF/lib.

### 12.1. Khi lỗi xuất hiện ở startup thay vì request

Nếu framework khởi tạo bean, listener hoặc servlet eagerly trong quá trình deploy, lỗi liên kết có thể xuất hiện trước khi ứng dụng phục vụ request. Log Tomcat có thể ghi Error starting child hoặc One or more listeners failed to start, nhưng dòng quan trọng nằm ở các Caused by phía sau.

Tomcat có thể tiếp tục chạy vì lỗi chỉ thuộc một Context. Không dùng thông báo Server startup in ... milliseconds để kết luận mọi WAR đã deploy thành công.

## 13. Các lỗi chẩn đoán cần tránh

**Đổ lỗi cho JDK mà chưa xác định class đang nạp.** Nhiều NoSuchMethodError liên quan dependency JAR, không liên quan JDK. Ngược lại, UnsupportedClassVersionError cần xem runtime Java và target bytecode.

**Chỉ đọc dependency khai báo trực tiếp.** Transitive dependency, plugin đóng gói WAR, shaded JAR và dependency scope có thể làm runtime khác với điều mong đợi.

**Coi cùng tên class là cùng một kiểu.** Trong container, class identity còn phụ thuộc defining classloader.

**Đưa toàn bộ JAR vào Tomcat/lib.** Cách này mở rộng phạm vi xung đột, gây phụ thuộc giữa các ứng dụng và khiến rollback khó hơn.

**Bật delegate=true mà không kiểm tra toàn bộ ứng dụng.** Thay thứ tự nạp có thể chỉ chuyển lỗi từ thư viện này sang thư viện khác.

**Bắt LinkageError rồi tiếp tục phục vụ.** Lỗi liên kết phản ánh bytecode runtime không tương thích; xử lý kiểu nuốt lỗi có thể để ứng dụng ở trạng thái không nhất quán.

**Dùng reload khi cần thay thư viện Common.** Webapp reload không tạo lại mọi classloader cha. Thay Common lib thường cần restart instance Tomcat có kiểm soát.

**Tự ý xóa WAR/exploded directory khi điều tra.** Xóa nóng có thể kích hoạt autoDeploy, gây redeploy hoặc làm mất bằng chứng về artifact được nạp. Trước tiên thu thập log, checksum và thông tin class origin.

## 14. Checklist kiểm tra dependency trước production

- [ ] Biết phiên bản Tomcat/JDK thực tế của instance và namespace Servlet tương ứng.
- [ ] Dependency runtime đã giải quyết được kiểm tra bằng Maven/Gradle.
- [ ] WAR cuối cùng chứa đúng phiên bản library cần thiết trong WEB-INF/lib.
- [ ] Servlet/JSP/WebSocket API do Tomcat cung cấp không bị đóng gói trái quy tắc.
- [ ] Thư viện ở CATALINA_BASE/lib và CATALINA_HOME/lib có mục đích container hoặc dùng chung rõ ràng.
- [ ] Không có nhiều định nghĩa ngoài ý muốn của cùng binary class name trong cùng phạm vi loader.
- [ ] Các API xuyên ranh giới classloader được quản lý nhất quán.
- [ ] SPI/ServiceLoader, META-INF/services và TCCL đã được kiểm thử nếu ứng dụng sử dụng.
- [ ] CodeSource và defining classloader có thể được quan sát khi cần điều tra.
- [ ] Method/field ABI đã được đối chiếu khi nâng major/minor library quan trọng.
- [ ] Đã thử startup, endpoint lazy-load và tác vụ nền, không chỉ test compile.
- [ ] Các listener, thread, JDBC driver và cache được dọn khi undeploy/redeploy.
- [ ] Artifact phát hành có checksum/version và có phương án rollback.
- [ ] Các thay đổi Common lib có kế hoạch restart và đánh giá mọi Context liên quan.
- [ ] Log không chứa secret, cookie, token hoặc dữ liệu khách hàng trong quá trình debug.

## 15. Tài liệu tham khảo chính thức

- [Apache Tomcat 10.1 - Class Loader How-To](https://tomcat.apache.org/tomcat-10.1-doc/class-loader-howto.html): mô hình Bootstrap, System, Common và Webapp classloader; thứ tự nạp và ngoại lệ.
- [Apache Tomcat 10.1 - The Loader Component](https://tomcat.apache.org/tomcat-10.1-doc/config/loader.html): Loader delegate và WebappLoader.
- [Apache Tomcat 10.1 - JNDI Datasource How-To](https://tomcat.apache.org/tomcat-10.1-doc/jndi-datasource-examples-howto.html): JDBC driver, phạm vi classloader và nguy cơ memory leak.
- [Apache Tomcat 10.1 - JNDI Resources How-To](https://tomcat.apache.org/tomcat-10.1-doc/jndi-resources-howto.html): yêu cầu driver và factory khi container cung cấp DataSource.
- [Apache Tomcat 10.1 - Manager Application](https://tomcat.apache.org/tomcat-10.1-doc/manager-howto.html): deploy, reload và kiểm tra webapp gây memory leak.
- [Java Language Specification, Chapter 13 - Binary Compatibility](https://docs.oracle.com/javase/specs/jls/se21/html/jls-13.html): hợp đồng binary của class, method, field và interface.
- [Java SE 21 - LinkageError](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/LinkageError.html): các loại lỗi liên kết trong JVM.
- [JDK 21 - javap](https://docs.oracle.com/en/java/javase/21/docs/specs/man/javap.html): xem chữ ký method, descriptor và bytecode.
- [JDK 21 - jcmd](https://docs.oracle.com/en/java/javase/21/docs/specs/man/jcmd.html): lệnh chẩn đoán process Java, classloader và runtime options.

Ví dụ trong bài dùng mô hình classloader của Tomcat 10.1 và Java hiện đại làm mốc. Với Tomcat 9, các API Servlet dùng namespace javax.servlet; với Tomcat 10.1 và 11, dùng jakarta.servlet theo phiên bản đặc tả tương ứng. Khi cấu hình classloader, hãy kiểm tra tài liệu của đúng nhánh Tomcat và cấu hình loader thực tế.

Xung đột phiên bản thư viện chỉ được giải quyết đáng tin cậy khi compile-time API và runtime bytecode nhất quán, đồng thời các type đi qua ranh giới classloader có identity phù hợp. Trong Tomcat, bắt đầu bằng xác định class đã nạp, defining loader và CodeSource; tiếp đó đối chiếu dependency tree, nội dung WAR, thư viện Common và chữ ký method bằng javap. Cách làm này giúp phân biệt lỗi thiếu JAR, lệch ABI, trùng class hoặc sai namespace, từ đó sửa đúng phạm vi và triển khai an toàn trong production.
