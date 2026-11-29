# Ủy quyền nạp lớp và các ngoại lệ đối với API nền tảng

Trong Apache Tomcat, **ClassLoader** quyết định một class Java được tìm ở đâu, được định nghĩa bởi thành phần nào và có thể được nhìn thấy từ ứng dụng web nào. Hiểu cơ chế **ủy quyền nạp lớp (class-loading delegation)** là điều kiện quan trọng để chẩn đoán các lỗi như **ClassNotFoundException**, **NoClassDefFoundError**, **ClassCastException**, xung đột phiên bản thư viện hoặc rò rỉ bộ nhớ sau khi redeploy.

Điểm dễ nhầm nhất là: Java truyền thống thường dùng mô hình **parent-first**; trong khi ClassLoader riêng của web application trên Tomcat, với cấu hình mặc định, thường ưu tiên **class của ứng dụng trước (local-first)** cho nhiều thư viện. Cơ chế local-first này vẫn có những **ngoại lệ bắt buộc**: các lớp nền tảng Java và các API chuẩn do Tomcat cung cấp phải được bảo vệ khỏi việc bị ứng dụng thay thế.

Bài học nằm trong chương **Classloader** của module vận hành Tomcat. Mục tiêu là hiểu cơ chế lựa chọn lớp, biết ngoại lệ áp dụng ở đâu, dự đoán xung đột classpath khi deploy WAR và có quy trình điều tra lỗi class loading ở production.

## 1. ClassLoader, classpath và danh tính của class

### 1.1. ClassLoader thực hiện nhiệm vụ gì?

Java không nạp mọi class của toàn bộ chương trình ngay từ đầu. Khi một class được tham chiếu, JVM sử dụng một ClassLoader thích hợp để tìm bytecode, định nghĩa class và liên kết class đó vào quá trình thực thi.

Một ClassLoader có thể lấy bytecode từ JAR, thư mục class, module hoặc nguồn khác được cho phép bởi thiết kế của loader.

Với ứng dụng Tomcat:

- Các class của Java SE đến từ runtime Java.
- Các class phục vụ chính Tomcat đến từ thư viện của máy chủ.
- Các class riêng của ứng dụng đến từ **WEB-INF/classes** và **WEB-INF/lib**.
- Các thư viện dùng chung có thể nằm trong vùng classpath dùng chung do quản trị viên cấu hình.

ClassLoader khác với hệ thống file. Một JAR nằm trên đĩa chưa chắc nằm trong phạm vi tìm kiếm của ClassLoader đang được dùng.

### 1.2. Danh tính của class gồm tên và ClassLoader

Trong JVM, hai class có cùng tên đầy đủ vẫn có thể là **hai kiểu khác nhau** nếu được định nghĩa bởi hai ClassLoader khác nhau.

Có thể hình dung danh tính lớp:

~~~text
Class identity = (binary class name, defining ClassLoader)

(com.example.dto.Order, WebappClassLoader-A)
(com.example.dto.Order, WebappClassLoader-B)
~~~

Hai class này có cùng tên Java, nhưng không thể tự động ép kiểu qua lại. Chúng có thể xuất hiện khi hai ứng dụng Tomcat cùng đóng gói một thư viện hoặc khi một ứng dụng redeploy tạo ClassLoader mới.

Do đó, thông báo **ClassCastException** có thể đề cập cùng một tên class ở cả hai phía. Khi đó cần kiểm tra ClassLoader đã định nghĩa từng class, thay vì chỉ đối chiếu tên package.

### 1.3. Loading, linking và initialization là các việc khác nhau

Quá trình thực thi class có thể bao gồm:

1. **Loading:** tìm và định nghĩa class từ bytecode.
2. **Linking:** kiểm tra bytecode, chuẩn bị metadata và giải quyết tham chiếu theo quy tắc JVM.
3. **Initialization:** chạy phần khởi tạo static khi Java yêu cầu.

Những giai đoạn này giúp phân biệt lỗi: không tìm được class, tìm thấy nhưng thiếu dependency, hoặc class đã nạp nhưng khởi tạo static thất bại.

Không nên đồng nhất **class được tìm thấy** với **class đã khởi tạo thành công**.

## 2. Mô hình ủy quyền parent-first của Java

Trong mô hình delegation thông thường, một loader hỏi loader cha trước khi tự tìm class.

Luồng khái niệm:

~~~mermaid
flowchart TD
    Need["Cần nạp com.example.Feature"]
    Loaded{"Class đã nạp?"}
    Parent["Ủy quyền cho parent"]
    FoundParent{"Parent tìm được?"}
    Local["Tìm trong nguồn của loader hiện tại"]
    FoundLocal{"Tìm được?"}
    Return["Trả về Class"]
    Fail["ClassNotFoundException"]

    Need --> Loaded
    Loaded -->|"Có"| Return
    Loaded -->|"Chưa"| Parent
    Parent --> FoundParent
    FoundParent -->|"Có"| Return
    FoundParent -->|"Không"| Local
    Local --> FoundLocal
    FoundLocal -->|"Có"| Return
    FoundLocal -->|"Không"| Fail
~~~

Đây là mô hình **parent-first** ở mức khái niệm, không phải toàn bộ thuật toán nội bộ của từng ClassLoader. Các loader chuyên biệt có thể dùng quy tắc riêng; cơ chế nạp class của Java còn chịu ảnh hưởng của hệ thống module và các ràng buộc JVM.

Ưu điểm chính của parent-first:

- Hạn chế việc ứng dụng vô tình thay thế lớp chung của runtime.
- Giữ một định nghĩa class nhất quán cho các API mà nhiều thành phần cần chia sẻ.
- Giảm xung đột kiểu giữa code ứng dụng và thư viện của nền tảng.

Ví dụ, class **java.lang.String** phải đến từ runtime Java, không thể được thay thế bằng một class có cùng tên trong WEB-INF/lib.

## 3. Các tầng ClassLoader của Tomcat

Tomcat tổ chức classpath để code máy chủ và từng web application có phạm vi riêng. Một mô hình đơn giản:

~~~mermaid
flowchart TD
    Runtime["Java runtime / Bootstrap và platform classes"]
    System["System ClassLoader<br/>Thành phần khởi động Tomcat"]
    Common["Common ClassLoader<br/>Thư viện dùng chung của Tomcat"]
    WebA["Webapp ClassLoader A<br/>WEB-INF/classes + WEB-INF/lib"]
    WebB["Webapp ClassLoader B<br/>WEB-INF/classes + WEB-INF/lib"]

    Runtime --> System
    System --> Common
    Common --> WebA
    Common --> WebB
~~~

Sơ đồ chỉ thể hiện đường liên hệ và khả năng ủy quyền điển hình, không thể hiện đầy đủ mọi loader hoặc thay đổi trong từng bản Tomcat. Nếu cấu hình thêm **Server** hoặc **Shared** classloader, phạm vi nhìn thấy của class có thể khác.

| Tầng | Vai trò chính | Ví dụ nội dung |
|---|---|---|
| Java runtime | Cung cấp API và implementation của Java SE | java.lang, java.util, java.sql |
| System | Hỗ trợ quá trình khởi động Tomcat | Thành phần bootstrap của Tomcat |
| Common | Thư viện chung nhìn thấy từ Tomcat và các webapp | Các thư viện trong vùng common.loader |
| Webapp A | Class riêng của ứng dụng A | WEB-INF/classes và WEB-INF/lib của A |
| Webapp B | Class riêng của ứng dụng B | WEB-INF/classes và WEB-INF/lib của B |

Trong cấu hình điển hình, Tomcat sử dụng các vùng dưới **CATALINA_HOME** và **CATALINA_BASE** để nạp class cho chính máy chủ; **conf/catalina.properties** có thể định nghĩa các repository như **common.loader**. Đường dẫn thực tế phụ thuộc cách cài đặt, tách CATALINA_BASE và cấu hình classloader của instance.

Không được suy ra rằng mọi JAR trong thư mục lib của một webapp sẽ tự động hiển thị cho webapp khác. Các webapp có ClassLoader riêng để cách ly class và dependency.

### 3.1. WEB-INF/classes và WEB-INF/lib

Một WAR điển hình:

~~~text
orders.war
├── WEB-INF/
│   ├── classes/
│   │   └── com/example/orders/OrderServlet.class
│   ├── lib/
│   │   ├── orders-core.jar
│   │   └── jackson-databind.jar
│   └── web.xml
└── index.html
~~~

Webapp ClassLoader có thể tìm class của ứng dụng trong WEB-INF/classes và các JAR trong WEB-INF/lib.

Thứ tự giữa nhiều JAR trong WEB-INF/lib không nên được dùng như một cơ chế chọn version thư viện. Nếu hai JAR chứa cùng một class, cần loại bỏ dependency trùng lặp tại bước build thay vì trông chờ Tomcat chọn đúng JAR theo tên file.

### 3.2. Phạm vi thư viện chung

Đưa một thư viện vào vùng dùng chung có thể khiến nhiều ứng dụng thấy cùng class do một loader cha định nghĩa. Cách này có ích với một số thành phần quản trị chung nhưng cần quản lý version cẩn thận.

Nếu hai ứng dụng yêu cầu hai version không tương thích của cùng thư viện, đóng gói chúng vào WEB-INF/lib riêng thường giúp tách biệt hơn so với đặt cả hai trong Common.

Đặc biệt chú ý ranh giới type của object được chuyển giữa code dùng chung và code trong ứng dụng: cùng tên class nhưng loader định nghĩa khác nhau có thể gây lỗi ép kiểu.

## 4. Quy tắc local-first mặc định của Webapp ClassLoader

Theo hành vi mặc định của Webapp ClassLoader trong Tomcat, với nhiều class của ứng dụng, loader sẽ **tìm trong vùng local trước khi nhờ parent**.

Một sơ đồ đơn giản cho các class không thuộc ngoại lệ:

~~~mermaid
flowchart TD
    Need["Cần nạp com.example.util.Parser"]
    Loaded{"Đã nạp?"}
    Local["Tìm WEB-INF/classes,<br/>WEB-INF/lib"]
    LocalFound{"Tìm thấy?"}
    Parent["Tìm ở parent classloaders"]
    ParentFound{"Tìm thấy?"}
    Success["Trả về Class"]
    Fail["ClassNotFoundException"]

    Need --> Loaded
    Loaded -->|"Có"| Success
    Loaded -->|"Không"| Local
    Local --> LocalFound
    LocalFound -->|"Có"| Success
    LocalFound -->|"Không"| Parent
    Parent --> ParentFound
    ParentFound -->|"Có"| Success
    ParentFound -->|"Không"| Fail
~~~

Điều này giúp ứng dụng dùng version thư viện của riêng nó khi Common cũng có một version khác.

Ví dụ:

~~~text
$CATALINA_BASE/lib/
└── example-util-1.0.jar
    └── com.example.util.Parser

orders.war/WEB-INF/lib/
└── example-util-2.0.jar
    └── com.example.util.Parser
~~~

Trong chế độ local-first thông thường, **OrderServlet** có thể nạp **com.example.util.Parser** từ thư viện local của Orders, thay vì từ Common.

Tuy nhiên, quy tắc này **không áp dụng vô điều kiện**. Nó có các ngoại lệ bắt buộc cho Java platform và API đặc tả mà Tomcat cung cấp.

### 4.1. Thứ tự khái niệm khi delegate=false

Với các class bình thường, thứ tự có thể mô tả như sau:

1. Kiểm tra class đã được loader nạp chưa.
2. Tuân thủ ngoại lệ bắt buộc đối với class nền tảng.
3. Tìm trong WEB-INF/classes.
4. Tìm trong JAR thuộc WEB-INF/lib.
5. Ủy quyền cho parent để tìm ở vùng classpath mà parent quản lý.

Đây là cách hiểu để phân tích cấu hình, không phải cam kết về mọi phương thức nội bộ hoặc mọi cách quét resource. Class và resource có thể có các API tìm kiếm khác nhau.

### 4.2. Vì sao Tomcat chọn local-first?

Ứng dụng web thường mang theo dependency trong WAR. Local-first giúp:

- Mỗi ứng dụng quản lý version dependency riêng.
- Hai ứng dụng có thể dùng hai version của cùng thư viện.
- Nâng cấp dependency của một ứng dụng mà ít ảnh hưởng ứng dụng khác.
- Giảm phụ thuộc vào classpath dùng chung của máy chủ.

Đổi lại, nếu code máy chủ hoặc framework dùng chung cần trao đổi object cụ thể với code ứng dụng, ranh giới ClassLoader phải được thiết kế rõ ràng.

## 5. Ngoại lệ thứ nhất: lớp nền tảng Java SE

Những class thuộc **nền tảng Java**, chẳng hạn **java.lang.String**, **java.util.List**, **java.lang.Thread** và các API Java SE khác, phải được nạp theo ranh giới mà JVM và module runtime quy định.

Ví dụ, dù một WAR chứa:

~~~text
WEB-INF/classes/
└── java/
    └── lang/
        └── String.class
~~~

nó **không thể thay thế java.lang.String của Java runtime**. Việc định nghĩa class trong các package được JVM bảo vệ là không hợp lệ.

Ý nghĩa thực tế:

- Ứng dụng không thể "vá" Java SE API bằng cách thả một class cùng tên vào WAR.
- Nếu một chương trình yêu cầu API không tồn tại trên phiên bản Java đang chạy, thêm class giả mạo trong package Java không phải cách sửa.
- Cần chọn đúng phiên bản Java cho Tomcat và ứng dụng hoặc dùng thư viện hỗ trợ tương thích.

### 5.1. Java platform API và thư viện ngoài không đồng nhất

Đừng đánh đồng mọi package bắt đầu bằng **javax.** hoặc **jakarta.** với nền tảng Java.

Ví dụ:

- **java.sql.DataSource** không phải tên API đúng; API chuẩn là **javax.sql.DataSource**, thuộc Java SE.
- **javax.servlet.Servlet** trong Tomcat 9 và **jakarta.servlet.Servlet** trong Tomcat 10+ là Servlet API do container cung cấp.
- **jakarta.persistence.Entity** là API thuộc hệ sinh thái Jakarta Persistence; một Tomcat servlet container thuần không tự động cung cấp đầy đủ Jakarta Persistence implementation.
- Các thư viện ứng dụng khác có thể dùng package jakarta.* nhưng không thuộc danh sách API mà Tomcat bảo vệ theo cùng cách.

Hãy xác định **API thuộc thành phần nào cung cấp**, thay vì chỉ nhìn tiền tố package.

### 5.2. Java module system

Trên Java hiện đại, nhiều API nền tảng nằm trong module của JDK. Điều này bổ sung quy tắc truy cập package, module và reflective access.

Nếu gặp **InaccessibleObjectException** hoặc lỗi truy cập module, nguyên nhân có thể là hạn chế reflection của Java Module System, không phải đơn thuần là thứ tự ưu tiên WEB-INF/lib.

Không dùng tùy tiện các tham số mở package của JVM để giải quyết lỗi classpath; trước hết phải hiểu thư viện cần truy cập API nào.

## 6. Ngoại lệ thứ hai: API đặc tả do Tomcat triển khai

Tomcat phải bảo đảm ứng dụng sử dụng một định nghĩa nhất quán của các API container mà Tomcat triển khai. Vì vậy, Webapp ClassLoader **luôn ưu tiên ủy quyền** cho các API chuẩn nhất định, bất kể quy tắc local-first của các thư viện thông thường.

Những nhóm thường được nhắc đến gồm:

- **Servlet API**.
- **JSP API**.
- **Expression Language (EL) API**.
- **WebSocket API**.

Tên package cụ thể phụ thuộc thế hệ Tomcat và phiên bản đặc tả.

| Hệ sinh thái | Ví dụ API | Cách hiểu |
|---|---|---|
| Tomcat 9 / Java EE | javax.servlet.*, javax.servlet.jsp.*, javax.el.*, javax.websocket.* | Container cung cấp API theo namespace javax |
| Tomcat 10.1+ / Jakarta EE | jakarta.servlet.*, jakarta.servlet.jsp.*, jakarta.el.*, jakarta.websocket.* | Container cung cấp API theo namespace jakarta |
| API Java SE | java.*, javax.sql.* và các gói thuộc JDK | Bị ràng buộc bởi Java runtime/platform |
| Thư viện ứng dụng khác | com.fasterxml.*, org.example.*, các Jakarta API không do Tomcat cung cấp | Xét theo classpath và cơ chế loader thực tế |

Bảng mang tính định hướng. Không nên suy ra mọi gói thuộc jakarta.* đều được Tomcat cung cấp hoặc ưu tiên nạp từ parent.

### 6.1. Điều gì xảy ra nếu WAR đóng gói servlet-api.jar?

Giả sử Tomcat 10.1 đã cung cấp API **jakarta.servlet**; WAR lại có:

~~~text
orders.war
└── WEB-INF/
    └── lib/
        └── jakarta.servlet-api.jar
~~~

Đây là cách đóng gói không cần thiết và dễ gây nhầm lẫn về phiên bản. Đối với các API container thực thi, Tomcat ưu tiên định nghĩa API do container cung cấp. Vì vậy, **thả thêm JAR cùng API vào WEB-INF/lib không phải cách hợp lệ để nâng cấp Servlet API của Tomcat**.

Trong dự án Maven, dependency Servlet API thường khai báo với scope **provided**:

~~~xml
<dependency>
    <groupId>jakarta.servlet</groupId>
    <artifactId>jakarta.servlet-api</artifactId>
    <version>6.0.0</version>
    <scope>provided</scope>
</dependency>
~~~

Ví dụ này minh họa cách để API sẵn có cho biên dịch mà không đóng gói vào WAR. Version thực tế phải phù hợp phiên bản Tomcat mục tiêu; Tomcat 9 dùng tọa độ và namespace javax tương ứng.

Trong Gradle, ý tưởng tương đương là đặt Servlet API trong cấu hình dependency chỉ phục vụ biên dịch, theo plugin và cấu trúc build đang dùng.

### 6.2. Không dùng delegate=false để ép override API nền tảng

Một hiểu nhầm phổ biến là "Tomcat local-first nên WAR muốn cung cấp bất kỳ class nào cũng được".

Sai ở ranh giới API nền tảng:

- Java SE phải tuân thủ quy tắc JVM.
- Servlet/JSP/EL/WebSocket API mà Tomcat triển khai được loader bảo vệ theo cơ chế delegation tương ứng.
- Việc ứng dụng đóng gói API khác version không biến Tomcat thành phiên bản mới của đặc tả.
- Thư viện triển khai API và class API phải tương thích với container thực tế.

Nếu ứng dụng yêu cầu Servlet API mới hơn Tomcat có thể hỗ trợ, hướng sửa là nâng cấp Tomcat hoặc biên dịch lại ứng dụng cho API được hỗ trợ, thay vì sao chép một Servlet API JAR vào WAR.

## 7. Cấu hình delegate=true: khi nào parent-first trở lại?

Tomcat cho phép thay đổi thứ tự delegation của Webapp ClassLoader thông qua thuộc tính **delegate** của Loader gắn với Context.

Ví dụ Context descriptor:

~~~xml
<Context>
    <Loader
        className="org.apache.catalina.loader.WebappLoader"
        delegate="true" />
</Context>
~~~

Khi **delegate=true**, Webapp ClassLoader ưu tiên nạp từ parent trước cho các class thông thường, gần với mô hình Java parent-first truyền thống.

| Tình huống | delegate=false (thường mặc định) | delegate=true |
|---|---|---|
| Class thư viện thường có trong WAR và parent | Ưu tiên class local | Ưu tiên class ở parent |
| Class chỉ có trong WEB-INF/lib | Nạp từ WEB-INF/lib | Parent không có thì nạp local |
| Java SE class | Dùng định nghĩa Java platform | Dùng định nghĩa Java platform |
| API container mà Tomcat bảo vệ | Ưu tiên API container | Ưu tiên API container |
| Hai WAR cùng chứa thư viện riêng | Thường vẫn tách theo webapp loader | Vẫn tách nếu parent không chứa class đó |

### 7.1. Ví dụ chọn class khác nhau

Giả sử:

~~~text
Common:
  com.example.util.Parser phiên bản 1

WEB-INF/lib của Orders:
  com.example.util.Parser phiên bản 2
~~~

Với **delegate=false**, Orders thường nhận Parser phiên bản 2 từ WEB-INF/lib.

Với **delegate=true**, Orders có thể nhận Parser phiên bản 1 từ Common nếu class đó đã có ở parent.

Chỉ đổi delegate có thể làm ứng dụng gặp **NoSuchMethodError**, vì bytecode biên dịch theo version 2 nhưng lúc chạy lại nạp version 1 không có phương thức cần gọi.

### 7.2. Khi nào nên cân nhắc delegate=true?

Một số tích hợp legacy hoặc môi trường đặc thù yêu cầu application sử dụng đúng version thư viện chung do parent cung cấp. Khi ấy có thể cân nhắc delegate=true sau khi xác định rõ dependency graph.

Trước khi thay đổi:

1. Xác định class/JAR nào đang nạp từ webapp, class/JAR nào từ Common.
2. Xác nhận thư viện ở parent tương thích ABI với code ứng dụng.
3. Kiểm tra nhiều ứng dụng cùng dùng Common có yêu cầu version khác nhau không.
4. Thử triển khai với các chức năng chính và log nguồn class.
5. Chuẩn bị rollback về cấu hình trước đó.

Không nên xem delegate=true như cách sửa chung cho mọi ClassNotFoundException hoặc ClassCastException. Nếu lớp thiếu hoặc nhiều phiên bản bị trộn, cần sửa classpath trước.

## 8. Bảng quyết định: ai định nghĩa class?

Bảng sau tổng hợp quy tắc ở mức vận hành:

| Class cần nạp | Có trong WEB-INF/lib? | Có ở parent? | Kết quả thường gặp |
|---|---:|---:|---|
| java.lang.String | Có file trùng tên | Có trong Java runtime | Java runtime định nghĩa; ứng dụng không override |
| jakarta.servlet.http.HttpServlet trên Tomcat 10.1 | Có bản API riêng | Có API do Tomcat cung cấp | Dùng API container |
| com.example.util.Parser với delegate=false | Có | Có | Ưu tiên webapp local |
| com.example.util.Parser với delegate=true | Có | Có | Ưu tiên parent |
| com.example.orders.OrderServlet | Có trong WEB-INF/classes | Không | Webapp loader định nghĩa |
| com.vendor.SpecialLib | Không | Có | Có thể được nạp qua parent |
| com.vendor.MissingLib | Không | Không | ClassNotFoundException hoặc lỗi liên quan |

Kết quả "thường gặp" phụ thuộc loader thực tế, class đã được nạp trước đó, cách loadClass được gọi và cấu hình. Khi có nghi ngờ, luôn xác minh **class đã được định nghĩa bởi loader nào**.

### 8.1. Quy tắc điều tra từng bước

Đối với một class cụ thể:

1. Ghi tên đầy đủ của class.
2. Xác định ứng dụng và Context đang cần class đó.
3. Xác định loader được gọi: webapp, parent hay Thread Context ClassLoader.
4. Kiểm tra class có trong WEB-INF/classes hoặc WEB-INF/lib không.
5. Kiểm tra class tương tự có trong Common hoặc vùng parent không.
6. Xác định class thuộc Java SE, API container hay thư viện ứng dụng.
7. Kiểm tra thuộc tính delegate của Context.
8. Xác minh nguồn class được chọn lúc chạy.

Bước 6 thường quyết định toàn bộ hướng giải thích: API nền tảng là một ngoại lệ, còn thư viện ứng dụng bình thường có thể chịu ảnh hưởng local-first.

## 9. Ví dụ quan sát ClassLoader trong ứng dụng

Để điều tra, có thể ghi ra loader của một số class trong môi trường kiểm thử.

~~~java
public class ClassLoaderDiagnostics {

    public static void inspect(ServletContext context) {
        log(context, "Servlet class", HttpServlet.class);
        log(context, "App class", ClassLoaderDiagnostics.class);
        log(context, "Java class", String.class);
    }

    private static void log(
            ServletContext context,
            String label,
            Class<?> type
    ) {
        ClassLoader loader = type.getClassLoader();
        context.log(label + " -> " + type.getName()
                + ", loader=" + loader);
    }
}
~~~

Nếu **type.getClassLoader()** là null, trong nhiều trường hợp điều đó biểu thị class được định nghĩa bởi bootstrap loader; nó **không** có nghĩa class chưa được nạp.

Với class của ứng dụng, kết quả thường là một Webapp ClassLoader của Tomcat; với class API container, có thể là loader cha của ứng dụng. Không gán cứng tên object của loader làm API ổn định giữa các phiên bản.

### 9.1. Tìm vị trí bytecode của một class

Có thể xem code source nếu có:

~~~java
public static void printCodeSource(
        ServletContext context,
        Class<?> type
) {
    ProtectionDomain domain = type.getProtectionDomain();
    CodeSource source =
            domain == null ? null : domain.getCodeSource();

    String location = (source == null
            || source.getLocation() == null)
            ? "<unknown or runtime module>"
            : source.getLocation().toString();

    context.log(type.getName() + " loaded from " + location);
}
~~~

Thao tác này hỗ trợ phát hiện class đang đến từ JAR nào. Không phải mọi class đều có một CodeSource URL hiển thị, đặc biệt các class của nền tảng Java hiện đại.

Chỉ bật diagnostic phù hợp với môi trường và tránh công khai đường dẫn hệ thống cho người dùng bên ngoài.

### 9.2. Tìm resource và ClassLoader không luôn giống nhau

API **ClassLoader.loadClass** tìm định nghĩa Java class; API **getResource/getResources** tìm resource. Thứ tự tìm resource có thể chịu các quy tắc khác với thứ tự loadClass, đặc biệt khi framework dùng ServiceLoader hoặc resource cấu hình trong META-INF.

Không suy ra rằng thứ tự tìm được file cấu hình cũng chính là thứ tự chọn một class cùng tên.

## 10. Thread Context ClassLoader (TCCL) và framework

Ngoài loader định nghĩa class, một thread còn có **Context ClassLoader**:

~~~java
ClassLoader tccl =
        Thread.currentThread().getContextClassLoader();
~~~

Một số framework hoặc thư viện dùng TCCL để tìm provider, resource hoặc class khi chính thư viện đó không biết trực tiếp tên implementation.

Ví dụ, Java ServiceLoader thường sử dụng TCCL theo hành vi API được gọi:

~~~java
ServiceLoader<MyExtension> loader =
        ServiceLoader.load(MyExtension.class);

for (MyExtension extension : loader) {
    // Sử dụng provider được khám phá
}
~~~

Trong ngữ cảnh Tomcat, thread đang xử lý request của một Context thường có TCCL phù hợp với ứng dụng để hỗ trợ class/resource discovery.

### 10.1. Vì sao TCCL quan trọng?

Một thư viện được nạp từ Common có thể cần tìm provider do ứng dụng đóng gói trong WEB-INF/lib. Nếu chỉ sử dụng loader định nghĩa thư viện ở Common, thư viện đó có thể không nhìn thấy implementation của ứng dụng. TCCL cung cấp một cách để tra cứu trong ngữ cảnh ứng dụng hiện tại.

Đây cũng là lý do một số lỗi xảy ra dù class vẫn tồn tại trong WAR: lời gọi đang dùng loader khác với loader của ứng dụng.

### 10.2. Lưu và khôi phục TCCL khi tự chuyển ngữ cảnh

Trong code tự tạo luồng hoặc thực hiện thao tác có đổi TCCL, phải khôi phục loader cũ:

~~~java
Thread thread = Thread.currentThread();
ClassLoader original = thread.getContextClassLoader();

try {
    thread.setContextClassLoader(applicationLoader);
    // Chỉ thực hiện tác vụ có phạm vi và quyền rõ ràng
} finally {
    thread.setContextClassLoader(original);
}
~~~

Đoạn code minh họa nguyên tắc khôi phục trạng thái; **applicationLoader** phải được lấy từ ngữ cảnh hợp lệ. Không cần tự can thiệp TCCL trong Servlet thông thường nếu Tomcat hoặc framework đã quản lý.

Tự tạo thread và giữ TCCL tham chiếu đến Webapp ClassLoader có thể ngăn loader cũ được giải phóng khi Context undeploy.

## 11. Servlet API và sự chuyển đổi javax sang jakarta

Đây là một tình huống thực tế dễ bị nhầm với vấn đề delegation.

Tomcat 9 dùng API Servlet thế hệ **javax.servlet**. Tomcat 10 trở lên chuyển sang **jakarta.servlet** theo thế hệ Jakarta EE.

Ví dụ import cho Tomcat 9:

~~~java
import javax.servlet.http.HttpServlet;
~~~

Ví dụ import cho Tomcat 10.1:

~~~java
import jakarta.servlet.http.HttpServlet;
~~~

Đây là **hai kiểu có tên khác nhau**, không phải hai bản sao của cùng class mà ClassLoader có thể tự động quy đổi.

Nếu WAR sử dụng javax.servlet.* được triển khai trên Tomcat 10.1 mà chưa chuyển đổi, việc thêm javax.servlet-api.jar vào WEB-INF/lib không biến ứng dụng thành ứng dụng Jakarta hợp lệ. Class của ứng dụng vẫn có thể không tương thích với Servlet interface mà container yêu cầu.

Cách xử lý:

1. Xác định Tomcat mục tiêu và Servlet API mà Tomcat hỗ trợ.
2. Chọn source/dependency tương thích namespace.
3. Biên dịch lại và đóng gói đúng thư viện ứng dụng.
4. Loại Servlet API JAR khỏi WAR nếu container đã cung cấp.
5. Kiểm tra extension, Filter, Listener, JSP tag library và framework cùng hệ API.
6. Kiểm tra log deploy để phát hiện lỗi class loading hoặc interface mismatch.

### 11.1. NoClassDefFoundError không có nghĩa delegation sai

Ví dụ:

~~~text
java.lang.NoClassDefFoundError: javax/servlet/Filter
~~~

Nếu lỗi xuất hiện khi chạy WAR cũ trên Tomcat Jakarta, nguyên nhân rất có thể là **ứng dụng cần javax.servlet.Filter nhưng container cung cấp jakarta.servlet.Filter**.

Thay đổi delegate=true hoặc delegate=false không chuyển namespace giữa hai API. Cần sửa sự tương thích của artifact.

## 12. Lỗi thường gặp do classpath và delegation

### 12.1. ClassNotFoundException

Thông báo điển hình:

~~~text
java.lang.ClassNotFoundException:
    com.example.integration.PaymentClient
~~~

Nguyên nhân có thể:

- JAR chứa class không được đóng gói vào WEB-INF/lib.
- Class chưa được biên dịch vào WEB-INF/classes.
- Dependency scope không đúng.
- Class nằm ở ứng dụng khác, không thuộc classpath hiện tại.
- Code dùng ClassLoader không nhìn thấy JAR chứa class.

Kiểm tra class có thật trong WAR và loader nào đang gọi loadClass.

### 12.2. NoClassDefFoundError

Ví dụ:

~~~text
java.lang.NoClassDefFoundError:
    com/vendor/Dependency
~~~

Có thể class ban đầu được tìm thấy nhưng dependency của nó thiếu, bị lỗi linkage hoặc class initialization đã thất bại. Hãy đọc chuỗi **Caused by** để tìm class hoặc exception đầu tiên gây lỗi.

Không chỉ tìm class được nêu ở dòng cuối; lớp thiếu thật có thể là một dependency sâu hơn.

### 12.3. NoSuchMethodError và NoSuchFieldError

Ví dụ:

~~~text
java.lang.NoSuchMethodError:
    com.example.util.Parser.parseV2(...)
~~~

Lỗi này thường xảy ra khi bytecode được biên dịch với một version thư viện nhưng runtime nạp version khác không chứa method hoặc field cần dùng.

Nếu thư viện có cả ở Common và WEB-INF/lib, hãy xác định chính xác code source được nạp và thuộc tính delegate. Sau đó thống nhất version dependency.

### 12.4. ClassCastException với cùng tên class

Ví dụ dạng khái niệm:

~~~text
class com.example.dto.Order cannot be cast to
class com.example.dto.Order
~~~

Đây có thể là dấu hiệu cùng tên class được định nghĩa bởi hai loader khác nhau. Trong các JVM hiện đại, thông báo lỗi thường có thêm thông tin module/loader giúp nhận diện.

Đừng chỉ nhìn tên class; hãy ghi loader của **source class** và **target class**. Nếu phải trao đổi dữ liệu giữa hai classloader, cân nhắc API chung được định nghĩa bởi loader cha hoặc truyền dữ liệu qua DTO có serialization/contract rõ ràng.

### 12.5. LinkageError và loader constraint violation

Khi hai loader có quan hệ phụ thuộc kiểu qua method signature nhưng định nghĩa cùng tên class bằng những version không tương thích, JVM có thể ném LinkageError.

Đây thường là dấu hiệu ranh giới chia sẻ API và implementation không nhất quán. Cần xem bytecode signature, loader của các type liên quan và việc đặt JAR trong Common/Webapp.

## 13. Bảng phân tích nhanh theo triệu chứng

| Triệu chứng | Giả thuyết chính | Cách xác minh |
|---|---|---|
| ClassNotFoundException | Class không nằm trong phạm vi loader | Kiểm tra WAR, classpath và loader gọi |
| NoClassDefFoundError | Thiếu dependency, lỗi initialization hoặc linkage | Đọc Caused by đầu tiên và nguồn class |
| NoSuchMethodError | Chạy nhầm version thư viện | In CodeSource và đối chiếu dependency |
| ClassCastException cùng tên | Hai defining ClassLoader khác nhau | Ghi type.getClassLoader() |
| API Servlet không tương thích | Sai phiên bản/namespace Tomcat | Kiểm tra javax/jakarta và dependency scope |
| Class trong WEB-INF/lib không được chọn | Parent-first hoặc ngoại lệ API | Kiểm tra delegate và loại class |
| Class ở Common được chọn ngoài ý muốn | delegate=true hoặc loader trực tiếp từ Common | Kiểm tra Context Loader và CodeSource |
| ServiceLoader không tìm provider | Sai TCCL, provider file hoặc classpath | Kiểm tra META-INF/services và TCCL |
| Lỗi sau redeploy | Loader cũ bị giữ hoặc có object từ hai đời Context | Kiểm tra thread, static reference, JMX và leak logs |
| Startup chậm vì quét JAR | Scanner cần kiểm tra nhiều dependency | Xem startup log và cấu hình JarScanner |

## 14. Redeploy và rò rỉ ClassLoader

Mỗi lần Tomcat undeploy hoặc redeploy một web application, ClassLoader cũ của ứng dụng cần được giải phóng khi không còn reference.

Nếu code để lại các tham chiếu sống tới loader cũ, JVM chưa thể giải phóng metadata/class thuộc thế hệ triển khai trước.

Những nguồn giữ reference thường gặp:

- Thread nền do ứng dụng tạo và chưa dừng.
- ThreadLocal trên thread pool chứa object của ứng dụng.
- Timer hoặc ScheduledExecutorService chưa shutdown.
- Driver JDBC chưa deregister trong ngữ cảnh cần thiết.
- Static registry ở loader dùng chung giữ Class, Listener hoặc object của ứng dụng.
- Thư viện dùng Thread Context ClassLoader không được reset đúng cách.
- MBean hoặc callback toàn cục chưa được unregister.

### 14.1. Ví dụ executor cần dọn dẹp

Một ServletContextListener có thể sở hữu executor của ứng dụng:

~~~java
public class WorkerLifecycle
        implements ServletContextListener {

    private ExecutorService executor;

    @Override
    public void contextInitialized(
            ServletContextEvent event) {
        executor = Executors.newFixedThreadPool(2);
    }

    @Override
    public void contextDestroyed(
            ServletContextEvent event) {
        if (executor != null) {
            executor.shutdownNow();
        }
    }
}
~~~

Đây là ví dụ vòng đời tối giản; ứng dụng production cần dừng công việc an toàn, chờ giới hạn thời gian nếu phù hợp và xử lý task đang thực thi.

Tomcat có cơ chế phát hiện/cảnh báo một số loại memory leak khi ứng dụng dừng, nhưng không thể thay ứng dụng quản lý toàn bộ tài nguyên tự tạo.

### 14.2. Kết nối với quy tắc delegation

Loader chia sẻ càng nhiều object từ webapp mà không có vòng đời rõ ràng, nguy cơ giữ lại ClassLoader cũ càng cao. Vì vậy:

- Hạn chế truyền object implementation từ webapp vào registry global ở Common.
- Ưu tiên API contract nhỏ được dùng nhất quán tại ranh giới.
- Dọn callback, resource và thread khi Context dừng.
- Không giữ ClassLoader hoặc Class của ứng dụng trong static cache có tuổi đời dài hơn ứng dụng.

## 15. Quy trình chẩn đoán classloading trong production

Khi lỗi xuất hiện sau deploy hoặc nâng cấp Tomcat, nên xử lý theo thứ tự:

1. **Khoanh vùng Context:** xác định ứng dụng nào gây lỗi và phiên bản WAR đang chạy.
2. **Xác định class thất bại:** ghi tên đầy đủ và thông báo exception gốc.
3. **Đọc stack trace đầy đủ:** đặc biệt các dòng Caused by đầu tiên.
4. **Xác minh phiên bản Java/Tomcat:** loại trừ yêu cầu API vượt khả năng container.
5. **Kiểm tra namespace:** phân biệt javax.servlet với jakarta.servlet.
6. **Xác minh artifact:** class nằm ở WEB-INF/classes hoặc JAR nào trong WEB-INF/lib.
7. **Kiểm tra dependency trùng:** cùng class có ở Common hoặc nhiều JAR không.
8. **Kiểm tra delegation:** Context có delegate=true không; class có thuộc ngoại lệ nền tảng không.
9. **Quan sát loader thực tế:** ghi ClassLoader và CodeSource trong môi trường kiểm soát.
10. **Xác minh cách load động:** framework có dùng TCCL, ServiceLoader hoặc reflection không.
11. **Đưa ra thay đổi tối thiểu:** sửa version/scope/JAR vị trí hoặc API tương thích.
12. **Redeploy và kiểm tra:** xác minh request chính, lifecycle và khả năng rollback.

Có thể dùng công cụ JDK để liệt kê WAR:

~~~bash
jar tf orders.war
~~~

Với JVM phù hợp, có thể bật logging class loading theo tùy chọn của Java đang dùng trong môi trường kiểm thử, rồi xác định loader và nguồn class. Cú pháp tùy chọn logging khác nhau giữa Java 8 và Java 9+; cần kiểm tra đúng version JVM.

Không thay đổi classpath dùng chung của Tomcat trong production chỉ để thử ngẫu nhiên. Một JAR ở Common có thể ảnh hưởng đồng thời nhiều ứng dụng.

## 16. Tình huống thực hành: hai ứng dụng, hai version thư viện

Giả sử Tomcat có hai webapp:

~~~text
webapps/
├── orders.war
│   └── WEB-INF/lib/example-util-2.0.jar
└── reports.war
    └── WEB-INF/lib/example-util-1.0.jar

$CATALINA_BASE/lib/
└── example-util-1.5.jar
~~~

Cả ba JAR đều định nghĩa **com.example.util.Parser**.

### 16.1. Cấu hình delegate mặc định

Khi hai webapp sử dụng local-first cho thư viện thường:

- Orders thường chọn Parser 2.0.
- Reports thường chọn Parser 1.0.
- Code chung trong Common có thể chọn Parser 1.5.

Mỗi webapp có thể chạy độc lập nếu không trao đổi object có định nghĩa class bị xung đột qua ranh giới loader.

### 16.2. Khi Orders chuyển sang delegate=true

Nếu Orders có:

~~~xml
<Context>
    <Loader delegate="true" />
</Context>
~~~

Orders có thể nạp Parser 1.5 từ Common trước khi thử Parser 2.0 local.

Nếu mã Orders được biên dịch với API chỉ có ở Parser 2.0, lỗi **NoSuchMethodError** có thể xảy ra lúc runtime.

### 16.3. Cách sửa bền vững

Giải pháp thường phù hợp là đưa thư viện riêng vào từng WAR và tránh đặt bản không cần thiết trong Common. Nếu bắt buộc dùng thư viện chung, phải thống nhất version API/ABI cho mọi ứng dụng cần dùng.

Không dùng tên JAR hoặc thứ tự copy file làm cơ chế điều khiển ưu tiên class. Cần thống nhất dependency và kiểm tra nguồn class thực tế sau deploy.

## 17. Câu hỏi kiểm tra hiểu biết

1. Vì sao Tomcat dùng Webapp ClassLoader riêng cho từng ứng dụng?
2. Local-first khác parent-first ở bước nào trong việc chọn class?
3. Vì sao WEB-INF/lib không thể override java.lang.String?
4. Vì sao thêm Servlet API JAR vào WAR không nâng cấp API container?
5. Tại sao không nên suy ra mọi package jakarta.* đều là API do Tomcat cung cấp?
6. Điều gì thay đổi khi đặt Loader delegate=true?
7. Vì sao hai class có cùng tên nhưng loader khác nhau không ép kiểu được?
8. Khi gặp NoSuchMethodError, cần kiểm tra điều gì trước?
9. TCCL hỗ trợ ServiceLoader và framework theo cơ chế nào?
10. Những resource nào cần dọn khi redeploy để ClassLoader cũ được giải phóng?

## 18. Tổng kết quy tắc cần nhớ

Có ba điểm cốt lõi:

1. **Java thông thường ưu tiên delegation parent-first**: loader hỏi parent trước, giúp bảo vệ class chung.
2. **Webapp ClassLoader của Tomcat thường ưu tiên local-first với thư viện ứng dụng**: giúp mỗi WAR quản lý dependency độc lập.
3. **Java SE và các API chuẩn do Tomcat triển khai là ngoại lệ quan trọng**: không được thay thế chỉ bằng cách thả class/JAR cùng tên vào WEB-INF/lib.

Cấu hình **delegate=true** đổi thứ tự ưu tiên cho nhiều thư viện bình thường nhưng **không bỏ qua các ràng buộc của JVM hoặc API container**.

Khi xử lý lỗi classloading, hãy xác minh **class được định nghĩa bởi loader nào, lấy bytecode từ JAR nào và được gọi qua API nào**. Cách phân tích dựa trên class identity và ranh giới loader giúp phân biệt lỗi thiếu dependency, trùng thư viện, không tương thích javax/jakarta và rò rỉ classloader sau redeploy.

