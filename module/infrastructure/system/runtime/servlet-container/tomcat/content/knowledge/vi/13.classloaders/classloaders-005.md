# delegate và ảnh hưởng tới thứ tự tìm lớp

Khi một ứng dụng Java chạy trong Apache Tomcat, việc tìm một class không đơn giản là tìm tên class trong tất cả JAR rồi chọn file đầu tiên. JVM yêu cầu **class loader** xác định class nào được nạp và từ nguồn nào. Tomcat tổ chức nhiều class loader theo cấp bậc để tách mã của container khỏi mã ứng dụng và để các web application có thể dùng dependency khác nhau.

Thuộc tính `delegate` của Tomcat Webapp Loader quyết định khi một ứng dụng yêu cầu nạp class, Tomcat ưu tiên hỏi class loader cha trước hay tìm trong `WEB-INF/classes` và `WEB-INF/lib` trước. Một lựa chọn nhỏ ở cấu hình này có thể khiến ứng dụng dùng **hai phiên bản khác nhau của cùng một thư viện**; kết quả là lỗi `NoSuchMethodError`, `ClassCastException`, hoặc một thay đổi hành vi khó phát hiện.

Bài học giải thích cơ chế class loading và parent delegation trong Tomcat, cách `delegate=true` hoặc `false` đổi thứ tự tìm lớp, ngoại lệ bắt buộc cho class nền tảng và API do Tomcat triển khai, cách chẩn đoán nguồn JAR thực tế và những trường hợp nên hoặc không nên chỉnh cấu hình này.

## 1. Class loader quyết định điều gì?

### 1.1. Class loader không chỉ tìm file

Một `ClassLoader` trong Java thực hiện việc nạp định nghĩa lớp từ nguồn như JAR, thư mục class, module hoặc vị trí khác. JVM dùng class loader để định danh và liên kết class trong quá trình chạy.

Hai định nghĩa có **cùng tên đầy đủ** (`com.example.model.User`) nhưng được nạp bởi hai class loader khác nhau là **hai kiểu khác nhau** đối với JVM:

~~~text
Webapp A loader -> com.example.model.User
Webapp B loader -> com.example.model.User

Tên class giống nhau,
nhưng Java type identity không giống nhau.
~~~

Vì vậy, trong một máy chủ Tomcat có nhiều WAR, class từ `WEB-INF/lib` của ứng dụng A thường không nhìn thấy được từ ứng dụng B. Điều này cho phép mỗi WAR dùng dependency riêng, đồng thời ngăn việc chia sẻ object class tùy ý giữa hai loader.

### 1.2. Parent delegation là gì?

Trong mô hình delegation thông thường của Java, một class loader khi được yêu cầu nạp class sẽ **nhờ parent loader trước**. Nếu parent tìm thấy class, kết quả của parent được sử dụng; loader con chỉ tìm trong nguồn của mình khi parent không tìm thấy.

Ví dụ khái quát:

~~~text
Yêu cầu nạp com.example.Util
           |
           v
      Child Loader
           |
           v
     Hỏi Parent trước
       /         \
  Có class       Không có
      |              |
  Dùng class      Tìm class
  của parent      của Child
~~~

Lợi ích của parent-first là các class nền tảng hoặc thư viện dùng chung có thể được chia sẻ ổn định. Tuy nhiên, nếu container và ứng dụng cùng có một JAR khác phiên bản, parent-first có thể khiến phiên bản trong container thắng phiên bản đi kèm WAR.

### 1.3. Class identity và khả năng nhìn thấy

Có ba nguyên tắc quan trọng:

- **Class identity** gồm tên lớp và class loader định nghĩa lớp.
- Loader con thường truy cập được class được parent cung cấp theo quan hệ delegation; parent không tự nhìn thấy class chỉ có trong child.
- Hai webapp loader cùng có thể nạp class trùng tên từ JAR riêng mà không chia sẻ cùng một Class object.

Giới hạn khả năng nhìn thấy của loader không thay thế cơ chế bảo mật. Ứng dụng vẫn cần kiểm soát quyền truy cập file, secret, database và network bằng chính sách phù hợp.

## 2. Cây class loader của Tomcat

### 2.1. Sơ đồ mặc định

Tomcat 11 mô tả cây class loader phổ biến như sau:

~~~mermaid
flowchart TD
    B["Bootstrap / JVM platform"] --> S["System"]
    S --> C["Common"]
    C --> W1["Webapp A"]
    C --> W2["Webapp B"]
    C --> W3["Webapp C"]
~~~

Đây là sơ đồ quan hệ cha–con, **không phải** thứ tự nạp class trong mọi tình huống. Thứ tự tìm lớp bên trong webapp loader còn phụ thuộc `delegate` và các ngoại lệ được bảo vệ.

| Loader | Vai trò chính | Class hoặc resource thường có |
|---|---|---|
| Bootstrap / JVM platform | Class nền tảng của Java | `java.lang.*`, Java runtime API và các module nền tảng |
| System | Mã bootstrap của Tomcat khi chạy theo script chuẩn | `bootstrap.jar`, JULI và thành phần khởi chạy |
| Common | Thư viện Tomcat và thư viện chung khả dụng cho container và các webapp | `$CATALINA_BASE/lib`, `$CATALINA_HOME/lib` theo cấu hình |
| Webapp A | Class riêng của WAR A | `WEB-INF/classes` và `WEB-INF/lib/*.jar` của A |
| Webapp B | Class riêng của WAR B | `WEB-INF/classes` và `WEB-INF/lib/*.jar` của B |

Ở Java hiện đại, nền tảng JVM có thể sử dụng nhiều loader/module và không mọi class Java đều do một loader tên Bootstrap định nghĩa. Sơ đồ trên giúp hiểu cấu trúc mà Tomcat công bố, không nên suy ra toàn bộ nội bộ JPMS chỉ từ hình này.

### 2.2. System loader

Khi khởi chạy bằng `catalina.sh` hoặc `catalina.bat`, Tomcat tự xây dựng classpath cho các thành phần bootstrap, thay vì chỉ dùng trực tiếp biến `CLASSPATH` của shell.

Các thành phần liên quan có thể bao gồm:

- `$CATALINA_HOME/bin/bootstrap.jar`.
- `$CATALINA_BASE/bin/tomcat-juli.jar` hoặc `$CATALINA_HOME/bin/tomcat-juli.jar`.
- Mã thư viện khởi động được tham chiếu qua manifest.

Không nên thêm dependency ứng dụng trực tiếp vào bootstrap classpath vì nó làm tăng phạm vi chia sẻ và khó kiểm soát lúc nâng cấp.

### 2.3. Common loader

Common loader cung cấp class cho **Tomcat nội bộ và mọi web application**. Vị trí tìm lớp mặc định được quy định trong `$CATALINA_BASE/conf/catalina.properties` qua `common.loader`.

Bộ cấu hình mặc định xét các nguồn theo thứ tự:

1. Class và resource rời trong `$CATALINA_BASE/lib`.
2. Các JAR trong `$CATALINA_BASE/lib`.
3. Class và resource rời trong `$CATALINA_HOME/lib`.
4. Các JAR trong `$CATALINA_HOME/lib`.

Với hệ thống có CATALINA_HOME và CATALINA_BASE riêng, `BASE/lib` là nơi thích hợp hơn để đặt thư viện chung cho **một instance**; `HOME/lib` gắn với bộ cài Tomcat và có thể dùng chung cho nhiều instance.

Thư viện trong Common có phạm vi rộng. Nếu hai WAR cần hai phiên bản khác nhau của một thư viện, không nên đặt thư viện đó vào Common chỉ để tránh đóng gói vào WAR.

### 2.4. Mỗi web application có class loader riêng

Tomcat tạo webapp loader cho từng ứng dụng được deploy. Các class và resource nằm dưới:

~~~text
shop.war
├── META-INF/
├── WEB-INF/
│   ├── classes/
│   │   ├── com/example/shop/OrderService.class
│   │   └── application.properties
│   └── lib/
│       ├── jackson-databind-x.y.z.jar
│       ├── httpclient-x.y.z.jar
│       └── shop-core.jar
└── index.html
~~~

Mã trong `WEB-INF/classes` và `WEB-INF/lib` của WAR thường chỉ nhìn thấy trong chính ứng dụng đó. Một class ở Common không tự nhìn thấy class chỉ tồn tại ở `WEB-INF/classes` của WAR.

## 3. Thuộc tính delegate của Webapp Loader

### 3.1. delegate=false: mặc định trong Tomcat

Theo tài liệu Loader của Tomcat 11, thuộc tính `delegate` có giá trị mặc định là `false`. Webapp loader ưu tiên tìm trong ứng dụng trước, rồi mới tìm ở các parent loader, ngoại trừ class nền tảng và API bắt buộc delegate.

Cấu hình tương đương với lựa chọn mặc định:

~~~xml
<Context>
    <Loader delegate="false" />
</Context>
~~~

Trong phần lớn WAR thông thường, có thể **không khai báo** phần tử Loader; Tomcat tạo Loader mặc định.

Cơ chế tìm trước trong ứng dụng giúp WAR mang theo phiên bản dependency của chính nó, kể cả khi một thư viện có tên class trùng đã tồn tại trong Common.

### 3.2. Thứ tự tìm lớp khi delegate=false

Đối với những class **được phép ưu tiên ở webapp**, thứ tự khái quát mà Tomcat công bố là:

~~~text
1. JVM Bootstrap/platform class
2. WEB-INF/classes
3. WEB-INF/lib/*.jar
4. System class loader
5. Common class loader
~~~

Diễn giải:

- Class của Java platform không thể bị một WAR ghi đè chỉ bằng cách chép class trùng tên vào WEB-INF.
- Với dependency ứng dụng thông thường, `WEB-INF/classes` ưu tiên trước các JAR trong `WEB-INF/lib`.
- Nếu không tìm thấy class trong webapp, loader có thể nhờ parent tìm ở System/Common.
- Một class từ Common không thể tải tùy tiện class chỉ có trong child webapp.

Thứ tự mô tả trên áp dụng cho cơ chế tìm lớp nói chung; các namespace được bảo vệ được giải thích ở mục tiếp theo.

### 3.3. delegate=true: parent-first

Khi đặt:

~~~xml
<Context>
    <Loader delegate="true" />
</Context>
~~~

webapp loader theo mô hình parent-first. Thứ tự tìm lớp thường là:

~~~text
1. JVM Bootstrap/platform class
2. System class loader
3. Common class loader
4. WEB-INF/classes
5. WEB-INF/lib/*.jar
~~~

Nếu Common có `com.example.JsonHelper`, class đó được chọn trước bản có cùng tên trong `WEB-INF/lib`. Nếu parent không tìm thấy class, webapp loader vẫn có thể tải bản ứng dụng đóng gói.

`delegate=true` **không tắt** `WEB-INF/classes` và `WEB-INF/lib`. Nó đổi quyền ưu tiên khi cùng một class hiện diện ở cả parent và webapp.

### 3.4. Bảng so sánh trực tiếp

| Tình huống | `delegate=false` | `delegate=true` |
|---|---|---|
| Chỉ WAR có class | Lấy class của WAR | Lấy class của WAR |
| Chỉ Common có class | Lấy class của Common | Lấy class của Common |
| WAR và Common đều có class thông thường cùng tên | Ưu tiên WAR | Ưu tiên Common |
| `WEB-INF/classes` và `WEB-INF/lib` trùng class, parent không có | Ưu tiên `WEB-INF/classes` | Ưu tiên `WEB-INF/classes` |
| Class nền tảng Java/Jakarta API do Tomcat bảo vệ | Không được ghi đè tùy ý | Vẫn ưu tiên API do nền tảng/container cung cấp |
| Hai WAR dùng dependency khác nhau | Mỗi WAR có thể dùng bản riêng | Vẫn độc lập nếu Common không cung cấp cùng class; nếu Common có, bản chung có thể thắng |

Vì thay đổi có thể diễn ra âm thầm, cần kiểm chứng nguồn class thực tế trước và sau khi bật `delegate=true`.

## 4. Những ngoại lệ mà delegate không ghi đè được

### 4.1. Class nền tảng của Java

Class lõi như `java.lang.String`, `java.util.List` hoặc các Java platform API không được một WAR thay thế bằng một bản tự đóng gói.

Đặt một class có tên `java.lang.String` trong `WEB-INF/classes` không thể biến nó thành implementation thay thế String của JVM.

Trên Java hiện đại, một số API thuộc module của JDK. Thay thế thành phần nền tảng có quy tắc riêng liên quan module và upgradeable module; đây không phải mục đích của `delegate` trên Webapp Loader.

### 4.2. Jakarta API do Tomcat triển khai

Tomcat luôn ưu tiên delegation cho các Jakarta EE API thuộc các specification mà Tomcat cung cấp, chẳng hạn:

- Jakarta Servlet: `jakarta.servlet.*`.
- Jakarta Pages / JSP.
- Jakarta Expression Language (EL).
- Jakarta WebSocket API.

Ví dụ, WAR dùng Tomcat 11 nên biên dịch theo Servlet API tương thích, nhưng không nên đóng gói một bản `jakarta.servlet-api.jar` khác vào `WEB-INF/lib` nhằm thay thế class Servlet API của container.

Đây là ngoại lệ quan trọng: bật `delegate=false` **không** khiến bản Servlet API trong WAR thắng bản Tomcat cung cấp. Lựa chọn này giúp các interface và container implementation chia sẻ đúng class identity.

### 4.3. Namespace không đồng nghĩa mọi Jakarta EE API đều được Tomcat cung cấp

Tomcat là servlet container, không phải Jakarta EE Platform đầy đủ. Không được kết luận rằng mọi package `jakarta.*` đều luôn do Tomcat cung cấp.

Ví dụ, JPA, CDI, Jakarta REST hoặc Jakarta Mail chỉ hoạt động khi ứng dụng/runtime có implementation phù hợp. Phạm vi API được Tomcat bảo vệ cần đối chiếu với các specification Tomcat thực sự triển khai.

Nếu ứng dụng cần một API mà Tomcat không cung cấp, các dependency đó có thể phải nằm trong WAR hoặc được cấu hình ở cấp thích hợp theo hợp đồng của framework.

### 4.4. API namespace khác nhau giữa các phiên bản Tomcat

| Dòng Tomcat | Namespace Servlet thường dùng | Lưu ý |
|---|---|---|
| Tomcat 9 | `javax.servlet.*` | Ứng dụng Java EE Servlet đời cũ |
| Tomcat 10 trở lên | `jakarta.servlet.*` | Ứng dụng Jakarta Servlet |
| Tomcat 11 | `jakarta.servlet.*`, Servlet 6.1 | Cần Java 17 trở lên theo yêu cầu của bản phân phối |

Không đổi `delegate` để sửa lỗi WAR build theo namespace `javax.servlet` rồi deploy trực tiếp lên Tomcat 11. Đây là vấn đề tương thích API/bytecode và cần migration hoặc build lại ứng dụng.

## 5. Ví dụ: cùng một class xuất hiện ở nhiều nơi

### 5.1. Hai phiên bản của thư viện

Giả sử có class:

~~~text
com.example.codec.JsonCodec
~~~

Thư viện version 1 đặt ở Common:

~~~text
$CATALINA_BASE/lib/codec-v1.jar
~~~

Ứng dụng đóng gói version 2 trong WAR:

~~~text
shop.war/WEB-INF/lib/codec-v2.jar
~~~

Giả sử cả hai JAR đều định nghĩa chính xác class `com.example.codec.JsonCodec`. Kết quả lựa chọn:

| Cấu hình | Class được ưu tiên | Rủi ro |
|---|---|---|
| `delegate=false` | Bản trong `WEB-INF/lib/codec-v2.jar` | Ứng dụng có thể chạy với API version 2 như đã build |
| `delegate=true` | Bản trong `$CATALINA_BASE/lib/codec-v1.jar` | Nếu code gọi method chỉ có ở v2, có thể gặp `NoSuchMethodError` |
| Không có bản trong Common | Bản trong WAR | Hai chế độ cho kết quả giống nhau |
| Không có bản trong WAR | Bản trong Common | Ứng dụng phụ thuộc vào cấu hình instance |

Ví dụ ứng dụng được biên dịch với version 2:

~~~java
JsonCodec codec = new JsonCodec();
codec.encodeCompact(order);
~~~

Nếu version 1 không có phương thức `encodeCompact`, khi runtime liên kết lời gọi có thể gặp:

~~~text
java.lang.NoSuchMethodError:
  'java.lang.String com.example.codec.JsonCodec.encodeCompact(...)'
~~~

`NoSuchMethodError` xảy ra do **mã đã biên dịch và class thực tế lúc chạy không tương thích**. Nó không chỉ ra trực tiếp file JAR nào gây lỗi; cần kiểm tra class loader và CodeSource.

### 5.2. Class trùng giữa WEB-INF/classes và WEB-INF/lib

Giả sử webapp có:

~~~text
WEB-INF/classes/com/example/Config.class
WEB-INF/lib/shop-common.jar
    -> com/example/Config.class
~~~

Với cả hai giá trị `delegate`, nếu parent không cung cấp `com.example.Config`, bản ở `WEB-INF/classes` được ưu tiên hơn bản trong `WEB-INF/lib`.

Đây là xung đột ngay trong WAR. Thay đổi `delegate` không tự sửa xung đột đó. Cần loại bỏ class duplicate và thống nhất build/dependency.

### 5.3. Parent-first không cho parent nhìn xuống child

Một thư viện trong `$CATALINA_BASE/lib` có thể tham chiếu tới class `com.example.shop.Order` chỉ có trong `shop.war/WEB-INF/classes`. Không nên kỳ vọng Common loader tự tìm được Order thông qua webapp loader.

Quan hệ delegation đi từ child lên parent; parent không tự dò ngược toàn bộ các WAR. Trong một số framework có thể dùng Thread Context ClassLoader để tải class ứng dụng theo ngữ cảnh, nhưng đó là cơ chế khác và phải được thiết kế rõ ràng.

### 5.4. Hai WAR vẫn có vùng nạp class riêng

Nếu WAR A và WAR B cùng đóng gói `codec-v2.jar`:

~~~text
Webapp A loader -> codec-v2.jar -> JsonCodec
Webapp B loader -> codec-v2.jar -> JsonCodec
~~~

Hai class có cùng tên và bytecode nhưng **không tự trở thành cùng một type**. Mỗi webapp loader có vùng class riêng.

Nếu cần chia sẻ dữ liệu giữa hai ứng dụng, nên trao đổi DTO qua HTTP, message broker, database hoặc API có hợp đồng ổn định. Truyền trực tiếp object do webapp loader A định nghĩa vào B thường gây coupling và khó quản lý khi redeploy.

## 6. Cấu hình delegate cho một Context

### 6.1. Cấu hình mặc định

Trong đa số ứng dụng, **không cần thêm `<Loader>`**. Tomcat tạo `WebappLoader` với `delegate=false` theo mặc định.

Nếu muốn cấu hình tường minh cho mục đích thử nghiệm:

~~~xml
<Context>
    <Loader delegate="false" />
</Context>
~~~

Chỉ đổi sang `true` khi có yêu cầu cụ thể về phiên bản thư viện từ parent hoặc một runtime/framework đòi hỏi mô hình parent-first và đã được kiểm thử.

### 6.2. Cấu hình trong Context descriptor

Một Context descriptor ngoài có thể nằm ở:

~~~text
$CATALINA_BASE/conf/Catalina/localhost/shop.xml
~~~

Nội dung:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<Context>
    <Loader delegate="true" />
</Context>
~~~

Tên `shop.xml` tương ứng với Context `/shop` theo quy tắc deployment của Tomcat. Cần kiểm tra Host/Engine name thực tế thay vì mặc định mọi instance đều dùng Catalina/localhost.

Có thể dùng `META-INF/context.xml` trong WAR nếu chính sách `deployXML` của Host cho phép và không có descriptor bên ngoài được ưu tiên. Không đặt thuộc tính `path` để tự đổi context path trong file nhúng này.

### 6.3. Không nhầm với thuộc tính của Connector

`delegate` là thuộc tính của **Loader** gắn với Context, không phải `Connector`, `Executor` hoặc `Host`.

Cấu hình không hợp lệ về ý nghĩa:

~~~xml
<!-- Sai vị trí: Connector không có nghĩa vụ thay đổi WebappLoader -->
<Connector port="8080" delegate="true" />
~~~

Cấu hình đúng:

~~~xml
<Context>
    <Loader delegate="true" />
</Context>
~~~

### 6.4. Khi thay đổi có hiệu lực?

Thay đổi cấu hình Loader cần được áp dụng khi Context và webapp class loader được tạo lại. Trong vận hành, hãy redeploy/restart Context theo cơ chế triển khai đang dùng, sau đó xác minh class thực tế được nạp.

Không giả định thay đổi file XML trong lúc ứng dụng đang chạy sẽ đổi class loader của các class đã nạp. JVM không tự thay Class object đang được sử dụng chỉ vì sửa cấu hình.

### 6.5. Không dùng delegate như công cụ sửa mọi lỗi dependency

Nếu một JAR đang bị đặt sai phạm vi, cách sửa tốt thường là:

1. Xác định class thực sự cần bản nào.
2. Loại JAR trùng không cần thiết.
3. Đưa dependency ứng dụng về `WEB-INF/lib`.
4. Chỉ giữ thư viện thật sự dùng chung trong Common.
5. Xác minh Maven/Gradle dependency tree và nội dung WAR.
6. Kiểm thử với Loader mặc định.

Chỉnh `delegate=true` chỉ để làm mất lỗi nhất thời có thể khiến dependency khác âm thầm chọn bản Common và tạo lỗi mới.

## 7. Đóng gói dependency phù hợp với delegation

### 7.1. Phân loại theo phạm vi

| Thư viện | Vị trí phù hợp thường gặp | Vì sao |
|---|---|---|
| Servlet/JSP/EL/WebSocket API do Tomcat triển khai | Tomcat cung cấp; scope `provided` khi build | Tránh đóng gói API container khác phiên bản |
| Jackson hoặc thư viện JSON chỉ phục vụ một WAR | `WEB-INF/lib` | Ứng dụng kiểm soát phiên bản |
| Library nội bộ của một webapp | `WEB-INF/classes` hoặc `WEB-INF/lib` | Không ảnh hưởng webapp khác |
| Driver JDBC dùng trong JNDI DataSource do Tomcat quản lý | Loader chung phù hợp với cấu hình resource | Resource factory cấp container cần nhìn thấy driver |
| Driver JDBC do ứng dụng tự quản lý | Thường là `WEB-INF/lib` | Đảm bảo driver và pool trong phạm vi ứng dụng |
| Thư viện container extension dùng chung instance | `CATALINA_BASE/lib` | Có thể được nạp bởi Common |
| Thư viện lõi Tomcat | `CATALINA_HOME/lib` | Gắn với version Tomcat |

Vị trí của JDBC driver còn phụ thuộc ai sở hữu DataSource và factory, class loader của pool và cách cấu hình JNDI. Không sao chép mọi JDBC driver vào cả Common lẫn WAR nếu không hiểu hệ quả.

### 7.2. Ví dụ Maven WAR

Ứng dụng chạy Tomcat 11 có thể khai báo:

~~~xml
<project>
    <!-- Các phần tử groupId, artifactId và version của project -->
    <packaging>war</packaging>

    <dependencies>
        <dependency>
            <groupId>jakarta.servlet</groupId>
            <artifactId>jakarta.servlet-api</artifactId>
            <version>6.1.0</version>
            <scope>provided</scope>
        </dependency>

        <dependency>
            <groupId>com.fasterxml.jackson.core</groupId>
            <artifactId>jackson-databind</artifactId>
            <version>2.18.3</version>
        </dependency>
    </dependencies>
</project>
~~~

Phiên bản Jackson minh họa, cần được chọn theo dependency management và bản vá bảo mật thực tế. `provided` cho Servlet API nghĩa là dùng khi biên dịch nhưng không đóng gói JAR Servlet API đó vào `WEB-INF/lib`.

Maven không sử dụng `delegate` để chọn dependency khi build. Maven quyết định classpath biên dịch theo cấu hình project; Tomcat dùng Loader và cây class loader khi chạy. Hai kết quả có thể khác nhau.

### 7.3. Kiểm tra artifact

Có thể kiểm tra WAR sau khi build:

~~~bash
jar tf target/shop.war | grep -E 'WEB-INF/(classes|lib)/'
~~~

Tìm dependency trùng trong build:

~~~bash
mvn dependency:tree
~~~

Để kiểm tra JAR nào chứa một class, có thể dùng:

~~~bash
jar tf my-library.jar | grep 'com/example/codec/JsonCodec.class'
~~~

Các lệnh trên kiểm tra artifact và dependency graph, chưa xác định được class **thực sự** được JVM nạp từ đâu khi Tomcat đang chạy. Cần thêm bước runtime diagnosis.

## 8. Chẩn đoán class nào đã được nạp

### 8.1. Xem ClassLoader của một class

Java cung cấp `Class#getClassLoader()`:

~~~java
Class<?> type = com.example.codec.JsonCodec.class;
ClassLoader loader = type.getClassLoader();

System.out.println("Class: " + type.getName());
System.out.println("Loader: " + loader);
~~~

ClassLoader có thể là `null` đối với class do Bootstrap loader cung cấp; `null` không có nghĩa class bị lỗi.

Cần thực hiện trong môi trường test hoặc ghi log có kiểm soát. Thông tin class loader có thể tiết lộ đường dẫn nội bộ và tên JAR.

### 8.2. Xem vị trí class được nạp

Có thể kiểm tra `ProtectionDomain` và `CodeSource`:

~~~java
import java.net.URL;
import java.security.CodeSource;
import java.security.ProtectionDomain;

public final class ClassOrigin {
    public static String describe(Class<?> type) {
        ProtectionDomain domain = type.getProtectionDomain();
        CodeSource source = domain == null
                ? null : domain.getCodeSource();
        URL location = source == null
                ? null : source.getLocation();

        return "name=" + type.getName()
                + ", loader=" + type.getClassLoader()
                + ", location=" + location;
    }
}
~~~

Gọi:

~~~java
LOGGER.info(ClassOrigin.describe(
        com.example.codec.JsonCodec.class));
~~~

Log có thể cho biết class đang tới từ:

~~~text
.../WEB-INF/lib/codec-v2.jar
~~~

hoặc:

~~~text
.../lib/codec-v1.jar
~~~

`CodeSource` có thể là null cho class được nạp từ Java runtime hoặc từ nguồn không có location rõ ràng. Không nên coi đây là phương pháp duy nhất để chứng minh nguồn mọi class.

### 8.3. Xem Thread Context ClassLoader (TCCL)

Một số thư viện và Service Provider Interface không chỉ dùng loader định nghĩa class hiện tại mà dùng context class loader của thread:

~~~java
ClassLoader tccl =
        Thread.currentThread().getContextClassLoader();

LOGGER.info("TCCL=" + tccl);
~~~

Trong quá trình xử lý request, Tomcat thường thiết lập TCCL phù hợp với web application. Nhưng thread ứng dụng tự tạo hoặc thread pool bên ngoài có thể có TCCL khác.

Vì vậy, nếu `Class.forName("com.example.X")` chạy được trong một code path nhưng `ServiceLoader.load(...)` không tìm thấy provider trong code path khác, hãy kiểm tra cả loader dùng bởi code và TCCL.

### 8.4. Xem resource trùng nhau

Nếu nhiều JAR chứa resource cùng tên, có thể kiểm tra các URL mà loader nhìn thấy:

~~~java
import java.net.URL;
import java.util.Enumeration;

ClassLoader loader = Thread.currentThread()
        .getContextClassLoader();

Enumeration<URL> found = loader.getResources(
        "META-INF/services/com.example.spi.Plugin");

while (found.hasMoreElements()) {
    LOGGER.info("Service descriptor: " + found.nextElement());
}
~~~

`getResources()` trả về nhiều resource nếu loader nhìn thấy nhiều bản. Thứ tự resource và cách một thư viện chọn resource có thể ảnh hưởng hành vi dù không có class duplicate.

Không lạm dụng `ClassLoader.getResource("...")` để kết luận chắc chắn thứ tự class loading; resource lookup còn tuân theo hợp đồng của loader và API được gọi.

### 8.5. Log class loading của JVM

Trên JDK hiện đại có thể dùng Unified Logging để quan sát class loading khi khởi động Tomcat:

~~~text
-Xlog:class+load=info
~~~

Ví dụ chỉ dùng trong môi trường chẩn đoán:

~~~text
-Xlog:class+load=info:file=/tmp/tomcat-classes.log:time,level,tags
~~~

Log class loading có thể rất lớn và có overhead. Không bật liên tục trong production nếu chưa có kế hoạch dung lượng, lọc log và bảo mật đường dẫn nội bộ.

Có thể dùng `jcmd <PID> VM.classloaders` trên các JDK hỗ trợ lệnh đó để xem cây loader; cú pháp chi tiết tùy phiên bản JDK.

## 9. Lỗi thường gặp liên quan đến delegate

### 9.1. ClassNotFoundException

~~~text
java.lang.ClassNotFoundException:
    com.example.codec.JsonCodec
~~~

ClassLoader được yêu cầu không tìm thấy class trong phạm vi của nó và các loader được phép delegate tới.

Các khả năng:

- JAR chưa có trong WAR.
- JAR nằm sai phạm vi, ví dụ parent cần class nhưng class chỉ ở child.
- `META-INF/services` chỉ tên implementation không tồn tại.
- TCCL không nhìn thấy class cần nạp.
- Deploy chưa thực sự dùng WAR mới.

Kiểm tra artifact bằng `jar tf`, runtime loader và `CodeSource` của những class liên quan.

### 9.2. NoClassDefFoundError

~~~text
java.lang.NoClassDefFoundError:
    com/example/codec/JsonCodec
~~~

Một class từng được tham chiếu trong bytecode nhưng runtime không thể hoàn tất việc nạp hoặc liên kết khi cần sử dụng. Cũng có thể xảy ra khi static initializer thất bại ở lần nạp trước.

Đừng nhầm đơn giản lỗi này với ClassNotFoundException: cần đọc **cause chain** và các lỗi xuất hiện trước đó trong log để xác định nguyên nhân.

### 9.3. NoSuchMethodError / NoSuchFieldError

~~~text
java.lang.NoSuchMethodError:
  com.example.codec.JsonCodec.encodeCompact(...)
~~~

Ứng dụng biên dịch với class có method/field mong đợi nhưng runtime dùng bản khác. Các bước điều tra:

1. Tìm version đang build từ dependency tree.
2. Tìm version trong `WEB-INF/lib` và Common.
3. Log `CodeSource` của class ở runtime.
4. Kiểm tra `delegate` có chuyển quyền ưu tiên sang Common không.
5. Loại duplicate, đồng bộ version và redeploy.

Đổi `delegate` có thể thay class được chọn nhưng không bảo đảm giải quyết tương thích nhị phân của mọi dependency.

### 9.4. ClassCastException với cùng tên class

Một lỗi có thể hiện tên class giống nhau ở hai phía của cast vì chúng được định nghĩa bởi hai loader khác nhau:

~~~text
java.lang.ClassCastException:
  class com.example.User cannot be cast to class com.example.User
~~~

Ví dụ giả định:

~~~java
Class<?> typeFromAppA = appALoader.loadClass(
        "com.example.User");

Class<?> typeFromAppB = appBLoader.loadClass(
        "com.example.User");

System.out.println(typeFromAppA == typeFromAppB);
// false khi hai loader tự định nghĩa hai class riêng
~~~

Nếu ứng dụng cần giao tiếp qua ranh giới loader, hãy dùng interface thuộc API chung có class identity thống nhất hoặc trao đổi dữ liệu qua serialization/DTO. Không cast object tùy ý giữa hai webapp class loader.

### 9.5. LinkageError và các lỗi hỗn hợp

`LinkageError`, `IncompatibleClassChangeError` hoặc `ServiceConfigurationError` có thể xuất hiện khi class, interface hoặc provider được nạp từ những phiên bản không tương thích.

Một hệ thống có thể hoạt động ở startup nhưng chỉ lỗi khi request đầu tiên chạm tới method cụ thể, vì nhiều class được nạp hoặc liên kết theo nhu cầu. Do đó, health check chỉ khởi động ứng dụng là chưa đủ để phát hiện mọi xung đột dependency.

## 10. delegate ảnh hưởng resource và SPI ra sao?

### 10.1. Resource có thể tồn tại nhiều bản

Class loader còn được dùng để tìm các resource như:

- `application.properties`.
- `logback.xml`.
- `META-INF/services/...`.
- File cấu hình framework.
- Template hoặc metadata trong JAR.

Khi một resource cùng tên tồn tại trong Webapp và Common, cách tìm và kết quả có thể thay đổi theo đường lookup và delegation.

Ví dụ:

~~~text
Common:
  config/defaults.properties

Webapp:
  WEB-INF/classes/config/defaults.properties
~~~

Nếu ứng dụng cần một resource riêng, hãy đặt tên đủ cụ thể, tránh trùng với resource toàn server và kiểm tra URL thực tế:

~~~java
URL resource = Thread.currentThread()
        .getContextClassLoader()
        .getResource("config/defaults.properties");

LOGGER.info("Resource URL=" + resource);
~~~

### 10.2. ServiceLoader và TCCL

Java `ServiceLoader` có thể dùng TCCL để tìm service provider. Ví dụ:

~~~java
ServiceLoader<MyPlugin> plugins =
        ServiceLoader.load(MyPlugin.class);
~~~

Nếu service interface được load từ Common nhưng implementation nằm trong WAR, việc dùng đúng TCCL và tương thích class identity của interface rất quan trọng. Nếu một interface khác phiên bản tồn tại cả ở Common và WAR, provider có thể không được coi là subtype hợp lệ.

Lỗi có thể biểu hiện:

~~~text
java.util.ServiceConfigurationError:
  Provider ... not a subtype
~~~

Trước khi chỉnh `delegate`, hãy kiểm tra class loader của interface, implementation và TCCL, cũng như file `META-INF/services`. Đảm bảo SPI interface nằm ở một phạm vi dùng chung nhất quán nếu thiết kế yêu cầu chia sẻ giữa container và ứng dụng.

### 10.3. Class.getResource và ClassLoader.getResource

Hai API này nhận tên resource khác nhau:

~~~java
// Tương đối với package của MyClass:
URL a = MyClass.class.getResource("defaults.properties");

// Tuyệt đối từ root classpath:
URL b = MyClass.class.getResource(
        "/com/example/defaults.properties");

// ClassLoader nhận tên resource tương đối với root,
// không có dấu slash ở đầu:
URL c = MyClass.class.getClassLoader()
        .getResource("com/example/defaults.properties");
~~~

Đừng gắn sai dấu `/` rồi kết luận loader không nhìn thấy resource. Trước tiên cần xác định API đang sử dụng và đường dẫn resource thực tế trong WAR/JAR.

## 11. server.loader và shared.loader nâng cao

### 11.1. Cây loader mở rộng

Tomcat hỗ trợ cấu hình thêm `server.loader` và `shared.loader` trong `catalina.properties`. Khi các giá trị này được khai báo, sơ đồ khái quát có thể là:

~~~mermaid
flowchart TD
    B["Bootstrap"] --> S["System"]
    S --> C["Common"]
    C --> SERVER["Server"]
    C --> SHARED["Shared"]
    SHARED --> A["Webapp A"]
    SHARED --> D["Webapp B"]
~~~

Trong cấu hình mặc định, Server và Shared loader không được định nghĩa riêng, nên cây đơn giản Bootstrap → System → Common → Webapp thường được dùng.

### 11.2. Server loader

Server loader dùng cho mã nội bộ Tomcat và **không hiển thị** với các web application. Nó phù hợp khi cần tách thư viện nội bộ server khỏi môi trường ứng dụng theo thiết kế triển khai đã được kiểm thử.

### 11.3. Shared loader

Shared loader cho phép chia sẻ mã tới các web application. Tuy nhiên, nâng cấp mã trong Shared thường cần restart Tomcat và có thể ảnh hưởng tất cả ứng dụng đang dùng chung thư viện đó.

Một thay đổi ở Shared hoặc Common có thể làm đổi hành vi class loading của nhiều ứng dụng cùng lúc. Vì vậy, cần quản lý version, thử nghiệm tương thích và phối hợp restart theo quy trình.

### 11.4. Không tự ý sửa catalina.properties để chữa xung đột

Các thuộc tính `common.loader`, `server.loader` và `shared.loader` thay đổi cấu trúc classpath ở cấp Tomcat instance. Chúng có tác động lớn hơn `delegate` của một Context.

Nếu mục tiêu chỉ là sửa dependency của một WAR, ưu tiên sửa POM/Gradle và nội dung WAR trước khi thay đổi loader hierarchy của cả instance.

## 12. Classloader và vòng đời redeploy

### 12.1. Mỗi lần redeploy có thể tạo webapp loader mới

Khi Tomcat undeploy/redeploy một WAR, webapp class loader cũ cần được giải phóng để JVM có thể thu hồi các class do nó định nghĩa. Context mới có loader mới; object của WAR cũ không được tự truyền sang WAR mới.

Nếu ứng dụng còn giữ thread, scheduler, ThreadLocal, callback, driver hoặc static registry gắn tới class của loader cũ, JVM có thể không thu hồi được loader đó.

### 12.2. delegate không sửa được classloader leak

`delegate=true` có thể làm một số class được định nghĩa ở parent thay vì ở webapp, nhưng không tự dừng thread, đóng resource hoặc xóa tham chiếu tới class loader cũ.

Những việc ứng dụng phải tự quản lý:

- Dừng executor và scheduler khi `ServletContext` bị hủy.
- Đóng HTTP client, datasource hoặc connection pool do ứng dụng sở hữu.
- Xóa `ThreadLocal` trong `finally`.
- Gỡ listener, MBean và callback đã đăng ký vào thành phần sống lâu.
- Không giữ object từ webapp trong static registry của thư viện Common.

### 12.3. Dấu hiệu memory leak

Sau nhiều lần redeploy:

- Heap hoặc Metaspace tăng liên tục.
- Số thread ứng dụng tăng.
- Tomcat log cảnh báo về thread chưa được dừng.
- Heap dump cho thấy nhiều bản WebappClassLoader còn reachable.

Để điều tra, lấy thread dump/heap dump trong môi trường có quyền phù hợp và xem GC roots giữ classloader cũ. Không coi thay đổi `delegate` là phương án thay thế cleanup.

## 13. Bài thực hành: quan sát class thắng khi delegate đổi

### 13.1. Mục tiêu

Trong môi trường test riêng, chuẩn bị hai JAR có cùng tên class nhưng trả về version khác nhau:

~~~java
package com.example.demo;

public final class LibraryVersion {
    public static String value() {
        return "COMMON";
    }
}
~~~

Bản đóng gói trong WAR trả về:

~~~java
package com.example.demo;

public final class LibraryVersion {
    public static String value() {
        return "WEBAPP";
    }
}
~~~

Hai bản có cùng tên lớp và cùng chữ ký phương thức. Hành vi chỉ khác giá trị trả về, giúp dễ quan sát thứ tự tìm lớp.

### 13.2. Bố trí thư viện

Trong instance Tomcat test:

~~~text
$CATALINA_BASE/
├── lib/
│   └── demo-common.jar
└── webapps/
    └── shop.war
        └── WEB-INF/lib/demo-webapp.jar
~~~

Sơ đồ chỉ minh họa nội dung archive. File `shop.war` thực tế là một ZIP archive; không chép file con trực tiếp “vào” WAR sau khi build nếu không có bước đóng gói lại.

Để test, ứng dụng hiển thị:

~~~java
LOGGER.info("Version=" + LibraryVersion.value());
LOGGER.info(ClassOrigin.describe(LibraryVersion.class));
~~~

### 13.3. So sánh hai lần chạy

Lần 1: dùng mặc định `delegate=false`.

Dự kiến:

~~~text
Version=WEBAPP
location=.../WEB-INF/lib/demo-webapp.jar
~~~

Lần 2: cấu hình `delegate=true` cho Context rồi redeploy/restart Context.

Dự kiến:

~~~text
Version=COMMON
location=.../lib/demo-common.jar
~~~

Nếu kết quả không như dự kiến, cần kiểm tra: có class nằm trong `WEB-INF/classes` không, Context có đọc đúng Loader descriptor không, thư viện Common có thực sự được nạp ở instance đó không và có JAR trùng ở nơi khác không.

### 13.4. Kiểm tra trường hợp được bảo vệ

Không thử ghi đè `jakarta.servlet.http.HttpServlet` bằng cách đóng gói servlet API khác vào WAR để “test override”. Thay vào đó, kiểm tra class nguồn của những API Tomcat cung cấp và đối chiếu tài liệu về parent delegation.

Bài thực hành này nên chạy trên Tomcat test, tránh sửa thư viện hoặc cấu hình của instance production đang có nhiều WAR.

## 14. Quy trình chẩn đoán khi gặp lỗi class loading

Khi gặp lỗi sau khi thay WAR, nâng Tomcat hoặc đổi `delegate`:

1. **Ghi nhận triệu chứng.** Lưu stack trace đầy đủ, cause chain và request/operation gây lỗi.
2. **Xác nhận phiên bản môi trường.** Java, Tomcat, CATALINA_HOME, CATALINA_BASE, namespace Servlet và ứng dụng đang deploy.
3. **Kiểm tra cấu hình Loader.** `delegate` thực tế là `false` hay `true`? Context descriptor nào có hiệu lực?
4. **Kiểm tra artifact.** WAR chứa những JAR nào? Có nhiều class cùng tên trong `WEB-INF/classes` và `WEB-INF/lib` không?
5. **Kiểm tra parent repositories.** Có JAR cùng tên hoặc cùng package trong `BASE/lib`, `HOME/lib` hoặc Shared loader không?
6. **Lấy nguồn runtime.** Ghi `Class#getClassLoader()` và `CodeSource` cho class nghi vấn.
7. **Kiểm tra TCCL/SPI.** Đặc biệt nếu lỗi chỉ xuất hiện trong task nền hoặc `ServiceLoader`.
8. **Loại duplicate theo quyền sở hữu.** Đưa thư viện về đúng phạm vi, điều chỉnh dependency management và scope build.
9. **Redeploy/restart có kiểm soát.** Đảm bảo class loader mới thực sự được tạo và không còn code cũ giữ reference.
10. **Kiểm thử đường xử lý bị lỗi.** Smoke test startup chưa đủ; chạy request hoặc job chạm vào đúng method/class trước đó gây lỗi.

Nếu cần đổi `delegate=true` để đáp ứng một thư viện cấp container, hãy ghi rõ lý do và kiểm thử toàn bộ webapp, vì những dependency thông thường khác cũng có thể đổi nguồn class.

## 15. Bảng xử lý nhanh

| Triệu chứng | Điều cần kiểm tra trước | Hướng xử lý |
|---|---|---|
| `NoSuchMethodError` sau khi bật delegate=true | Common có version cũ thắng WAR không? | Log CodeSource, loại duplicate hoặc đồng bộ version |
| `ClassNotFoundException` ở thư viện Common | Class chỉ có trong WEB-INF của WAR? | Chuyển thư viện cùng API/provider tới loader phù hợp |
| `ClassCastException` cùng tên class | Hai webapp loader hoặc parent/child định nghĩa cùng class? | Dùng API chung ổn định; tránh truyền object qua loader boundary |
| `ServiceConfigurationError` | SPI interface và provider được nạp bởi loader nào? | Kiểm tra TCCL, `META-INF/services` và version interface |
| `NoClassDefFoundError` khi deploy | Thiếu dependency, lỗi init class hoặc classpath sai? | Đọc nguyên nhân gốc và class loading log |
| WAR có servlet-api nhưng vẫn dùng API của Tomcat | Namespace do Tomcat bảo vệ | Đặt API ở scope provided; dùng đúng Servlet version |
| Chỉ lỗi sau redeploy nhiều lần | Thread/ThreadLocal giữ classloader cũ | Cleanup tài nguyên, phân tích heap/thread dump |
| Cùng WAR chạy được nơi này nhưng lỗi nơi khác | `BASE/lib`/`HOME/lib`, Loader, Java/Tomcat khác nhau | So sánh runtime versions, class origins và cấu hình instance |
| Resource cùng tên trả cấu hình sai | Trùng resource trong Common và WAR | Đọc URL từ getResource/getResources, đổi tên hoặc bỏ duplicate |

## 16. Checklist cho production

Trước khi chỉnh Loader và phát hành WAR, hãy xác nhận:

1. WAR chứa đúng dependency ứng dụng và không đóng gói trùng API Servlet/JSP/EL/WebSocket của Tomcat.
2. `WEB-INF/classes` và `WEB-INF/lib` không có class duplicate ngoài chủ đích.
3. Các thư viện dùng chung trong Common thực sự cần được chia sẻ ở phạm vi đó.
4. CATALINA_BASE và CATALINA_HOME đang được hiểu và cấu hình đúng.
5. Biết chính xác `delegate` đang có hiệu lực trên Context.
6. Nếu bật `delegate=true`, đã kiểm thử tất cả dependency có thể trùng class ở Common.
7. Có log nguồn class và class loader cho những class từng gây xung đột.
8. TCCL và `ServiceLoader` hoạt động trong request thread và background task.
9. Servlet API namespace tương thích với phiên bản Tomcat.
10. Có smoke test chạy đúng các method quan trọng, không chỉ kiểm tra HTTP 200.
11. Có cách rollback WAR/Loader config khi class loading đổi ngoài ý muốn.
12. Executor, ThreadLocal và resource đã được cleanup khi redeploy.
13. Không công khai endpoint chẩn đoán classpath hoặc đường dẫn server cho client.
14. Những thay đổi Common/Shared loader đã được kiểm thử với tất cả ứng dụng trên instance.
15. Sau deploy, đã kiểm tra log startup, stack trace và class origin của các lớp nghi vấn.

## 17. Tổng kết

`delegate` xác định ưu tiên tìm lớp của **Webapp Loader** trong Tomcat. Mặc định `delegate=false` giúp WAR ưu tiên `WEB-INF/classes` rồi `WEB-INF/lib` cho thư viện ứng dụng; khi `delegate=true`, class loader cha được hỏi trước và phiên bản Common có thể thắng phiên bản trong WAR.

Hai cơ chế vẫn tuân theo ngoại lệ cho Java platform class và Jakarta API do Tomcat triển khai. `delegate` không tự thay đổi cấu trúc thư viện trong WAR, không cho parent nhìn xuống child, không đồng nhất class giữa hai WAR và không giải quyết các memory leak của class loader.

Khi gặp xung đột, hãy xác minh class loader và `CodeSource` thực tế, rà soát dependency tree, đặt JAR đúng phạm vi rồi kiểm thử lại. Chỉ thay đổi delegation khi có yêu cầu cụ thể, hiểu được toàn bộ tác động và có kết quả kiểm chứng trên phiên bản Tomcat đang vận hành.

## Tài liệu tham khảo

- [Apache Tomcat 11 – Class Loader How-To](https://tomcat.apache.org/tomcat-11.0-doc/class-loader-howto.html): cây loader mặc định/nâng cao, thứ tự tìm lớp và các ngoại lệ.
- [Apache Tomcat 11 – Loader Configuration](https://tomcat.apache.org/tomcat-11.0-doc/config/loader.html): `delegate`, mặc định `false`, `WebappLoader` và `loaderClass`.
- [Apache Tomcat 11 – Context Configuration](https://tomcat.apache.org/tomcat-11.0-doc/config/context.html): Context descriptor và nơi khai báo Loader.
- [Apache Tomcat 11 – Application Deployment](https://tomcat.apache.org/tomcat-11.0-doc/deployer-howto.html): deploy/redeploy Context và artifact.
- [Java SE 21 – ClassLoader API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/ClassLoader.html): class loading, resource lookup và parent delegation.
- [Java SE 21 – ServiceLoader API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/ServiceLoader.html): service providers và class loader.

