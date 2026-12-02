# Jasper và quá trình JSP được chuyển thành Servlet

Một trang JSP (Jakarta Server Pages) trông giống HTML có thêm biểu thức, directive và thẻ xử lý phía máy chủ. Nhưng Apache Tomcat không gửi nguyên file JSP cho trình duyệt để trình duyệt thực thi Java. Khi một request tới JSP, **Jasper** — JSP engine của Tomcat — dịch JSP thành mã Java của một Servlet, biên dịch mã Java thành bytecode, nạp class rồi gọi Servlet đó để tạo HTTP response. Hiểu được chuỗi xử lý này giúp giải thích vì sao request đầu tiên tới JSP đôi khi chậm, vì sao một lỗi JSP xuất hiện như lỗi biên dịch Java, và vì sao thư mục `work` có những file như `index_jsp.java` hoặc `index_jsp.class`.

Trong module vận hành Tomcat, JSP cần được đặt đúng vị trí trong WAR, dùng API và tag library tương thích với nhánh container, có chính sách biên dịch phù hợp môi trường, và được triển khai cùng artifact ứng dụng thay vì chỉnh tay các file Java do Jasper tạo. Bài viết đi từ request thực tế, phân biệt giai đoạn translation/compilation/execution, giới thiệu vòng đời JSP Servlet, cấu hình Jasper, tài nguyên phụ thuộc, tiền biên dịch và các cách chẩn đoán lỗi production.

## 1. JSP đứng ở đâu trong một ứng dụng Tomcat?

JSP là công nghệ tạo nội dung response trên server, thường phục vụ HTML. Trình duyệt vẫn chỉ nhận HTTP response với HTML, JSON hoặc định dạng khác do ứng dụng quyết định. Mã Java hoặc biểu thức JSP chạy trong JVM của Tomcat, không chạy trong browser.

Ví dụ trong một WAR:

~~~text
shop.war
├── index.jsp
├── assets/
│   └── styles.css
└── WEB-INF/
    ├── web.xml
    ├── classes/
    │   └── com/example/shop/OrderServlet.class
    ├── lib/
    │   └── some-app-library.jar
    └── views/
        ├── orders.jsp
        └── error.jsp
~~~

Trong mô hình MVC thông dụng:

1. Client gửi request tới Controller Servlet, ví dụ `GET /shop/orders`.
2. Controller đọc dữ liệu từ service hoặc repository.
3. Controller đặt dữ liệu vào request attribute.
4. Controller forward nội bộ tới `/WEB-INF/views/orders.jsp`.
5. Jasper xử lý JSP, tạo HTML và gửi kết quả qua Tomcat Connector.

Ví dụ Controller:

~~~java
import jakarta.servlet.ServletException;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;

@WebServlet("/orders")
public class OrderController extends HttpServlet {
    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response)
            throws ServletException, IOException {
        request.setAttribute("orders", orderService.listOrders());
        request.getRequestDispatcher("/WEB-INF/views/orders.jsp")
               .forward(request, response);
    }
}
~~~

Đoạn mã giả định `orderService` đã được khai báo và khởi tạo bởi ứng dụng. Mục tiêu là minh họa luồng request, không phải chương trình độc lập chạy được khi copy từng phần. JSP đặt trong `WEB-INF` không truy cập trực tiếp bằng URL nhưng vẫn có thể được container dispatch nội bộ.

JSP phù hợp cho lớp view của ứng dụng server-side. Với API trả JSON, Servlet hoặc framework controller/serializer thường phù hợp hơn JSP vì quản lý header, mã hóa và schema response rõ ràng hơn.

## 2. Jasper là gì?

**Jasper** là engine triển khai Jakarta Pages của Tomcat. Trên Tomcat 11, Jasper 2 triển khai **Jakarta Pages 4.0** và dùng namespace `jakarta.servlet.jsp`. Phần Servlet nhận JSP request là:

~~~text
org.apache.jasper.servlet.JspServlet
~~~

Tomcat cung cấp implementation, runtime support, công cụ dịch JSP và trình biên dịch Java phục vụ các trang JSP. Trong cấu hình thông thường, Jasper dùng **Eclipse JDT Java compiler** để biên dịch phần mã Java được sinh ra. Đây là cơ chế của Jasper, không có nghĩa máy production bắt buộc phải cài Ant chỉ để biên dịch JSP ở runtime.

Jasper xử lý nhiều dạng thành phần JSP:

| Thành phần | Mục đích |
|---|---|
| `.jsp` | Trang JSP theo cú pháp truyền thống |
| `.jspx` | Trang JSP dùng cú pháp XML |
| `.jspf` | Fragment thường được include tĩnh từ JSP khác |
| `.tag` / `.tagx` | Tag file dùng tạo custom tag |
| TLD (`.tld`) | Tag Library Descriptor mô tả tag và cách dùng |
| EL | Expression Language để đọc thuộc tính và gọi phép biểu thức được cho phép |
| JSP runtime | Hỗ trợ `PageContext`, `JspWriter`, tag handling và các implicit object |

Tomcat là Servlet container, không phải full Jakarta EE server. Các API/JAR ngoài JSP/Servlet/EL/WebSocket mà ứng dụng sử dụng có thể vẫn phải được đóng gói vào `WEB-INF/lib`. Ví dụ Jakarta Tags (tên mới của JSTL) có các API/implementation riêng; không mặc định kỳ vọng mọi bản Tomcat đã chứa đầy đủ tag library của ứng dụng.

## 3. Đường đi của request đến JspServlet

Với cấu hình mặc định, Tomcat khai báo JSP Servlet trong `CATALINA_BASE/conf/web.xml` và ánh xạ các URL JSP thường dùng (như `*.jsp` và `*.jspx`) vào servlet này. Mapping hoặc cấu hình có thể bị ghi đè bởi deployment descriptor của ứng dụng; cần kiểm tra cấu hình hiệu lực thay vì mặc định mọi ứng dụng đều dùng nguyên cấu hình global.

Một request bình thường đi qua:

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant C as Tomcat Connector
    participant A as Catalina
    participant J as Jasper JspServlet
    participant K as JSP Servlet sinh ra

    B->>C: GET /shop/index.jsp
    C->>A: Request đã parse
    A->>A: Host, Context, Servlet mapping và Filters
    A->>J: Gọi JSP Servlet
    J->>J: Kiểm tra trang đã compile và còn hợp lệ?
    alt Chưa compile hoặc cần compile lại
        J->>J: Parse JSP, dịch sang Java
        J->>J: Biên dịch .java thành .class
        J->>K: Nạp/khởi tạo Servlet mới
    end
    J->>K: Gọi _jspService(request,response)
    K-->>A: Ghi nội dung vào response
    A-->>C: HTTP response
    C-->>B: HTML hoặc nội dung được tạo
~~~

Trình tự biên dịch có thể diễn ra lúc request đầu tiên, khi file thay đổi hoặc trước lúc deploy nếu ứng dụng đã được precompile. Không được giả định mọi request đều tạo lại class Java: sau khi biên dịch và nạp thành công, Jasper thường tái sử dụng servlet đã tạo cho các request tiếp theo.

### Request đầu tiên và những request sau

| Thời điểm | Công việc chính |
|---|---|
| JSP chưa từng được dịch/biên dịch | Parse JSP, xử lý directive/tag, sinh Java, biên dịch, nạp class, khởi tạo Servlet, xử lý request |
| JSP đã compile và không thay đổi | Dùng Servlet đã nạp và gọi phương thức xử lý request |
| JSP hoặc dependency cần theo dõi đã thay đổi | Kiểm tra timestamp/dependency rồi dịch và biên dịch lại theo cấu hình Jasper |
| JSP đã được precompile phù hợp | Container có thể nạp Servlet class đã sinh, giảm hoặc tránh chi phí biên dịch lúc nhận traffic |

Chi phí thực tế phụ thuộc số lượng JSP, tag library, kích thước file, classpath, cache, filesystem, JVM và cấu hình `development`/`checkInterval`.

## 4. Translation: từ JSP thành mã nguồn Java

**Translation** là giai đoạn Jasper đọc JSP và biến cấu trúc trang thành mã nguồn Java hợp lệ. Nó không chỉ thay mọi thẻ JSP bằng một dòng `println`. Jasper còn xử lý directive, include tĩnh, tag libraries, EL, khai báo biến và logic tạo response.

Ví dụ JSP:

~~~jsp
<%@ page contentType="text/html; charset=UTF-8"
         pageEncoding="UTF-8" %>
<!doctype html>
<html lang="vi">
<head><title>Xin chào</title></head>
<body>
    <h1>Chào ${requestScope.displayName}</h1>
</body>
</html>
~~~

Ở giai đoạn translation, Jasper nhận biết:

- `<%@ page ... %>` là directive điều khiển thuộc tính trang.
- Các dòng HTML là template text được ghi ra HTTP response.
- Biểu thức EL `${requestScope.displayName}` phải được đánh giá ở runtime theo ngữ cảnh request.
- File cần thiết cho compile và tag handling được xác định dựa trên các import, include và TLD.

Mã Java được tạo ra có thể dài hơn JSP nhiều lần. Nó cần chuẩn bị JSP runtime object, xử lý exception, quản lý buffer, gọi EL evaluator và thực thi tag handler. Vì vậy, khi debug không nên xem nội dung HTML như Java source được viết bằng tay; Jasper là bước dịch quan trọng ở giữa.

### Hình dung mã Java mà Jasper sinh ra

Đây là **pseudocode rút gọn để giải thích cấu trúc**, không phải output nguyên văn của phiên bản Jasper cụ thể:

~~~java
package org.apache.jsp;

public final class hello_jsp
        extends org.apache.jasper.runtime.HttpJspBase {

    @Override
    public void _jspService(
            jakarta.servlet.http.HttpServletRequest request,
            jakarta.servlet.http.HttpServletResponse response)
            throws java.io.IOException, jakarta.servlet.ServletException {

        response.setContentType("text/html; charset=UTF-8");
        jakarta.servlet.jsp.JspWriter out = /* lấy từ PageContext */;
        out.write("<h1>Chào ");
        out.write(/* kết quả EL đã được xử lý */);
        out.write("</h1>");
    }
}
~~~

Với output thực tế, Jasper chèn các thành phần đã được generate, method khởi tạo và xử lý exception cần thiết. Không sửa trực tiếp lớp `hello_jsp` để thay logic ứng dụng; lần compile sau có thể ghi đè toàn bộ mã đó.

## 5. Compilation: Java được biên dịch thành .class

Sau khi translation thành công, Jasper dùng Java compiler để biên dịch mã nguồn Java được sinh thành bytecode `.class`. Khi biên dịch, compiler cần classpath có:

- Servlet, JSP và EL API đúng phiên bản container;
- các class trong `WEB-INF/classes`;
- các JAR trong `WEB-INF/lib`;
- các thư viện dùng chung mà web application có quyền nhìn thấy từ classloader.

Nếu JSP import một class không nằm trong classpath triển khai, lỗi có thể không xuất hiện khi build WAR mà chỉ xuất hiện ở lần JSP đầu tiên được biên dịch trong Tomcat.

Ví dụ JSP:

~~~jsp
<%@ page import="com.example.shop.OrderFormatter" %>
<%= OrderFormatter.format("123") %>
~~~

Nếu `OrderFormatter` không có trong `WEB-INF/classes` hoặc JAR phù hợp, Jasper có thể báo lỗi:

~~~text
org.apache.jasper.JasperException:
Unable to compile class for JSP

The import com.example.shop.OrderFormatter cannot be resolved
~~~

Đây là **lỗi biên dịch JSP Servlet**, khác với exception xảy ra trong quá trình Servlet đã compile xử lý request. Khi phân tích, đọc cả dòng JSP và phần nguyên nhân gốc trong server log.

### Compile bằng Java mới khác với chạy trên Java cũ

Khi tạo `.class`, bytecode target cần phù hợp với Java runtime của Tomcat. Tomcat 11 yêu cầu Java 17 trở lên; các option `compilerSourceVM` và `compilerTargetVM` có baseline tương ứng của nhánh. Không sao chép cấu hình bytecode từ một bản Tomcat cũ sang bản mới nếu chưa kiểm tra.

Việc ứng dụng WAR đã được biên dịch với Java 17 không bảo đảm mọi JSP sẽ biên dịch thành công: JSP có thể import dependency thiếu, dùng cú pháp không tương thích hoặc tham chiếu API mà container không cung cấp.

## 6. Class loading và vòng đời JSP Servlet

Khi JSP đã được biên dịch, Jasper nạp class Servlet được sinh ra bằng classloader phù hợp với web application. Trong cấu hình thông thường, Servlet này kế thừa `org.apache.jasper.runtime.HttpJspBase`.

Jakarta Pages định nghĩa vòng đời trang JSP qua interface `JspPage`, trong đó có các hook:

- `jspInit()`: được gọi khi JSP Servlet được khởi tạo.
- `_jspService(request, response)`: xử lý request và tạo response.
- `jspDestroy()`: được gọi trước khi JSP Servlet bị hủy.

Mã `_jspService` do JSP container sinh ra. Lập trình viên JSP **không tự định nghĩa** `_jspService`. Trong JSP cũ, có thể khai báo `jspInit()` và `jspDestroy()` bằng declaration, nhưng thông thường nên để logic khởi tạo và cleanup ở Servlet/Listener/service layer thay vì view.

~~~mermaid
flowchart TD
    A["Đọc JSP và dependency"] --> B["Dịch JSP thành mã Java"]
    B --> C["Biên dịch Java thành .class"]
    C --> D["Nạp class và tạo JSP Servlet"]
    D --> E["jspInit()"]
    E --> F["_jspService() cho mỗi request"]
    F --> G{"JSP được thay thế hoặc Context dừng?"}
    G -->|"Không"| F
    G -->|"Có"| H["jspDestroy()"]
~~~

Mô hình trên nhấn mạnh logic một instance; chi tiết pooling, nạp lại và unload JSP phụ thuộc cơ chế Jasper và cấu hình Tomcat.

### JSP Servlet xử lý nhiều request

JSP Servlet là Servlet chạy trong môi trường đa luồng. Một JSP class có thể phục vụ nhiều request đồng thời; mỗi request có đối tượng request/response và các biến cục bộ riêng, nhưng các instance field và static field có thể bị chia sẻ.

Đặc biệt, JSP declaration:

~~~jsp
<%! private int requestCounter = 0; %>
<%
    requestCounter++;
%>
Số lần gọi: <%= requestCounter %>
~~~

Đây là **ví dụ không an toàn**: declaration trở thành field của class Servlet và phép tăng không thread-safe. Dữ liệu sẽ race khi nhiều request chạy đồng thời. Đồng thời đây không phải giải pháp thống kê bền vững vì Servlet có thể bị reload.

Nên đặt nghiệp vụ và trạng thái trong service có thiết kế concurrency rõ ràng; trong JSP chỉ render dữ liệu đã chuẩn bị. Tránh scriptlet và declaration trong dự án mới.

## 7. JSP syntax chuyển thành code như thế nào?

| Thành phần JSP | Ví dụ | Jasper làm gì? |
|---|---|---|
| Template text | `<p>Hello</p>` | Sinh lệnh ghi text ra response |
| Page directive | `<%@ page import="java.time.*" %>` | Điều chỉnh import, encoding và cấu hình translation |
| Scriptlet | `<% int a = 1; %>` | Đưa Java statement vào phương thức xử lý |
| Expression | `<%= a %>` | Đánh giá biểu thức và ghi kết quả |
| Declaration | `<%! int count; %>` | Tạo field/method cấp class trong Servlet |
| EL | `${order.name}` | Gọi EL evaluator với PageContext/variable resolver |
| Custom tag | `<my:badge ... />` | Sinh code sử dụng tag handler/tag file |
| Include tĩnh | `<%@ include file="header.jspf" %>` | Gộp nội dung khi translation |
| Include động | `<jsp:include page="header.jsp" />` | Gọi include trong runtime |

### Include tĩnh và include động khác nhau

Include tĩnh:

~~~jsp
<%@ include file="/WEB-INF/views/common/header.jspf" %>
~~~

Jasper đưa fragment vào đơn vị translation của JSP sử dụng. Khi fragment thay đổi, Jasper có thể phát hiện dependency và biên dịch lại JSP cha.

Include động:

~~~jsp
<jsp:include page="/WEB-INF/views/common/header.jsp" />
~~~

Ở runtime, container thực hiện include của resource đích. Tài nguyên được include được xử lý như một request include nội bộ; nó có vòng đời JSP translation/compilation của riêng mình khi là một JSP. Đây là lý do include động có thể có hành vi caching và lỗi khác include tĩnh.

### Encoding của JSP và của response

Hai khái niệm khác nhau:

- **pageEncoding**: mã hóa dùng để đọc file nguồn JSP khi translation.
- **contentType/charset**: content type và encoding dùng khi gửi nội dung ra client.

Ví dụ:

~~~jsp
<%@ page pageEncoding="UTF-8"
         contentType="text/html; charset=UTF-8" %>
~~~

File JSP phải thực sự được lưu bằng UTF-8. Nếu trình biên dịch đọc nguồn theo một charset khác, chữ tiếng Việt có thể sai ngay khi sinh Java; nếu response charset sai, chữ có thể sai ở client dù source được đọc đúng.

## 8. EL, tag library và Jasper

Expression Language (EL) cho phép JSP đọc dữ liệu từ page, request, session và application scope mà không chèn Java scriptlet vào giao diện.

Ví dụ Controller đặt dữ liệu:

~~~java
request.setAttribute("displayName", "Nguyễn An");
request.getRequestDispatcher("/WEB-INF/views/greeting.jsp")
       .forward(request, response);
~~~

JSP:

~~~jsp
<%@ page contentType="text/html; charset=UTF-8" pageEncoding="UTF-8" %>
<p>Xin chào ${requestScope.displayName}</p>
~~~

Ở translation, Jasper nhận diện cú pháp EL và chuẩn bị code tương ứng; ở runtime, EL đánh giá giá trị từ request scope. **EL không có nghĩa là HTML được escape tự động trong mọi trường hợp.** Nếu dữ liệu do người dùng nhập có thể chứa thẻ HTML hoặc script, phải sử dụng cơ chế output encoding phù hợp, chẳng hạn thẻ `c:out` của Jakarta Tags hoặc công cụ escaping theo ngữ cảnh HTML/attribute/JavaScript.

### TLD và tag handler

Đối với custom tag:

~~~jsp
<%@ taglib prefix="app" uri="https://example.com/tags/shop" %>
<app:price value="99.5" />
~~~

Jasper cần tìm Tag Library Descriptor (TLD) mô tả URI, tag, attribute và handler. TLD có thể nằm trong `WEB-INF` hoặc trong `META-INF` của JAR trong `WEB-INF/lib`. Tomcat sử dụng cơ chế JarScanner trong quá trình khởi tạo ứng dụng để tìm các TLD, web-fragment và metadata liên quan.

Tag file `.tag` hoặc `.tagx` thường nằm trong `WEB-INF/tags` hoặc trong `META-INF/tags` của JAR theo quy ước. Jasper chuyển chúng thành tag handler Java để sử dụng từ JSP.

Nếu ứng dụng dùng Jakarta Tags thay cho JSTL cũ, hãy chọn API/implementation khớp với Jakarta Pages/EL của nhánh Tomcat. Một URI taglib cũ thuộc namespace `javax` có thể không tương thích trực tiếp với thư viện Jakarta mới. Không khắc phục bằng cách copy mọi JAR có chữ `taglib` vào `WEB-INF/lib`.

### JarScanner và hiệu năng khởi động

JarScanner đọc các JAR/thư mục cần thiết để phát hiện TLD và web-fragment. Một WAR chứa hàng trăm JAR có thể tăng thời gian scan.

Tomcat hỗ trợ `JarScanFilter` với các danh sách `tldSkip` và `tldScan`. Không tắt TLD scan trên toàn bộ JAR chỉ để tăng tốc, vì Jasper có thể không tìm thấy taglib và báo lỗi biên dịch JSP. Hãy đo thời gian khởi động, xác định JAR thực sự không chứa TLD rồi thay đổi filter có kiểm thử.

## 9. Jasper lưu file Java và .class ở đâu?

Trong Tomcat độc lập, các Servlet được sinh từ JSP thường được lưu dưới vùng làm việc của Context:

~~~text
$CATALINA_BASE/
└── work/
    └── Catalina/
        └── localhost/
            └── shop/
                └── org/
                    └── apache/
                        └── jsp/
                            ├── index_jsp.java
                            └── index_jsp.class
~~~

Đây là **ví dụ hình dung đường dẫn**: tên Engine, Host, Context và cấu hình workDir/scratchdir quyết định đường dẫn thật. Package sinh mặc định trong Tomcat 11 là `org.apache.jsp`, nhưng có thể được điều chỉnh.

Phân biệt các nơi lưu:

| Nơi | Vai trò |
|---|---|
| `WEB-INF/classes` | Class do ứng dụng build, nằm trong WAR |
| `WEB-INF/lib` | JAR runtime của ứng dụng |
| `work/.../org/apache/jsp` | Java và class do Jasper sinh trong runtime |
| `CATALINA_BASE/temp` | Khu vực tạm chung, không nhất thiết là nơi lưu JSP class |
| `logs` | Lỗi translation, compile và runtime được ghi qua logging system |

JSP-generated Java/class trong `work` là **artifact phát sinh**, không phải source of truth. Khi ứng dụng deploy lại, đổi nhánh Tomcat hoặc thay đổi JSP, chúng có thể được tái tạo.

Nếu nghi ngờ cache JSP cũ, trước tiên kiểm tra bản WAR/JSP đang được deploy, cấu hình development và log biên dịch. Không xóa tùy tiện toàn bộ `work` khi Tomcat đang chạy hoặc khi nhiều Context dùng cùng vùng làm việc.

### keepgenerated và scratchdir

- `keepgenerated=true`: giữ Java source sinh ra từ JSP để hỗ trợ debug; mặc định Tomcat 11 là `true`.
- `scratchdir`: chỉ định nơi Jasper ghi source/class tạm; mặc định là work directory của web application.
- `classdebuginfo=true`: tạo class file có thông tin debug; mặc định là `true`.
- `mappedfile=true`: tạo nội dung static với mapping thuận tiện cho chẩn đoán source; mặc định là `true`.

Trong production, các file Java sinh ra có thể hữu ích khi điều tra lỗi compile, nhưng không nên để thư mục work được phục vụ qua HTTP hoặc cho người dùng không tin cậy đọc. Quyền đọc/ghi cần dành cho tài khoản Tomcat và đội vận hành có thẩm quyền.

## 10. Cấu hình Jasper trong Tomcat

Jasper được cấu hình qua init-param của `org.apache.jasper.servlet.JspServlet`. File global thường là:

~~~text
$CATALINA_BASE/conf/web.xml
~~~

Đây là cấu hình mặc định áp dụng cho web application theo cơ chế container. Trong Tomcat, ứng dụng có thể ghi đè cấu hình JSP Servlet trong `WEB-INF/web.xml`. Tài liệu Tomcat cũng cung cấp `WEB-INF/tomcat-web.xml` để override cấu hình dành riêng cho Tomcat mà không làm ứng dụng mất khả năng deploy portable lên container khác.

Các thông số quan trọng trong Tomcat 11:

| Init-param | Ý nghĩa | Mặc định được tài liệu Tomcat 11 nêu |
|---|---|---|
| `development` | Cho phép kiểm tra JSP thay đổi theo luồng phát triển | `true` |
| `modificationTestInterval` | Số giây giữa các lần kiểm tra thay đổi khi development=true | `4` |
| `checkInterval` | Số giây giữa các lần background check khi development=false; 0 tắt | `0` |
| `keepgenerated` | Giữ file Java được generate | `true` |
| `classdebuginfo` | Giữ debug information trong class | `true` |
| `mappedfile` | Sinh code static text thuận tiện debug source | `true` |
| `javaEncoding` | Encoding của Java source được Jasper sinh | `UTF8` |
| `compilerSourceVM` | Java source level dùng khi compile JSP | `17` |
| `compilerTargetVM` | Bytecode target của JSP class | `17` |
| `displaySourceFragment` | Cho phép kèm source fragment trong thông báo lỗi | `true` |
| `xpoweredBy` | Thêm header X-Powered-By | `false` |
| `recompileOnFail` | Trong development, thử biên dịch lại khi trang compile lỗi | `false` |
| `maxLoadedJsps` | Giới hạn số JSP nạp trong một webapp; số không dương là không giới hạn | `-1` |
| `jspIdleTimeout` | Thời gian nhàn rỗi trước khi unload JSP; số không dương là không timeout | `-1` |

Giá trị cụ thể phụ thuộc nhánh, phiên bản và cách ứng dụng override cấu hình. Trước khi copy một cấu hình, đọc trang Jasper JSP Engine How-To của đúng phiên bản Tomcat.

### Ví dụ cấu hình ưu tiên production

Một cấu hình JSP Servlet trong `WEB-INF/tomcat-web.xml` có thể chứa:

~~~xml
<web-app xmlns="https://jakarta.ee/xml/ns/jakartaee"
         version="6.1">
    <servlet>
        <servlet-name>jsp</servlet-name>
        <servlet-class>org.apache.jasper.servlet.JspServlet</servlet-class>
        <init-param>
            <param-name>development</param-name>
            <param-value>false</param-value>
        </init-param>
        <init-param>
            <param-name>checkInterval</param-name>
            <param-value>0</param-value>
        </init-param>
        <init-param>
            <param-name>keepgenerated</param-name>
            <param-value>true</param-value>
        </init-param>
    </servlet>
</web-app>
~~~

Ví dụ chỉ minh họa khai báo init-param, không phải toàn bộ descriptor cho mọi dự án. Nếu chủ động định nghĩa lại Servlet `jsp`, cần kiểm tra mapping `*.jsp`/`*.jspx` vẫn được cấu hình hiệu lực như mong muốn. `WEB-INF/tomcat-web.xml` là extension của Tomcat; container khác có thể bỏ qua.

### Development và production khác nhau

Ở development, việc Jasper thường xuyên kiểm tra timestamp của JSP và dependency giúp thấy thay đổi nhanh. Ở production, chi phí kiểm tra trên mỗi request hoặc nhiều request có thể không cần thiết nếu artifact WAR chỉ thay qua quy trình deploy.

Tài liệu Jasper gợi ý đặt `development=false` để tránh kiểm tra sửa đổi JSP lúc truy cập. Nếu vẫn cần cập nhật JSP trong thời gian chạy, có thể cân nhắc `checkInterval` cho background recompile; đổi lại phải chấp nhận quản trị vòng đời deployment phức tạp hơn.

Đặc biệt:

- `modificationTestInterval` chỉ áp dụng khi `development=true`.
- `checkInterval` được dùng cho kiểm tra nền khi `development=false` và giá trị lớn hơn 0.
- Khi background compile được bật, Jasper có thể tiếp tục phục vụ JSP class trước đó trong lúc biên dịch bản mới; sau khi compile thành công thì thay thế.
- Khi compile thất bại, theo dõi log và `recompileOnFail`; không giả định thay JSP lỗi sẽ lập tức được tải lại thành công.

Không sửa JSP trực tiếp trên production như cách phát hành chính. Nên build WAR, kiểm thử và deploy có kiểm soát, để tránh trạng thái source/class không nhất quán giữa các node.

## 11. Precompile JSP trước khi nhận traffic

**JSP precompilation** đưa chi phí dịch và biên dịch JSP sang giai đoạn build/deploy thay vì request đầu tiên của người dùng. Công cụ Jasper `JspC` có thể dịch JSP thành Java và tạo thông tin mapping servlet để đóng gói các class được biên dịch cùng WAR.

Lợi ích:

- Phát hiện lỗi syntax JSP, import và taglib sớm trong CI.
- Giảm nguy cơ request đầu tiên ở production phải chịu chi phí compile.
- Có thể giảm quyền ghi cần thiết trong môi trường runtime nếu kiến trúc thực sự đã đóng gói đủ class và tài nguyên.
- Tạo artifact có thể kiểm thử, checksum và phát hành như một đơn vị.

### Quy trình tổng quát

~~~mermaid
flowchart LR
    A["JSP + taglib + source code"] --> B["Build ứng dụng"]
    B --> C["JspC translation"]
    C --> D["javac/JDT compile Servlet"]
    D --> E["Đóng gói class và mappings vào WAR"]
    E --> F["Deploy vào Tomcat"]
    F --> G["Request dùng JSP Servlet đã compile"]
~~~

Tomcat có hướng dẫn dùng Ant với task Jasper để precompile web application. Ví dụ minh họa phần quan trọng:

~~~xml
<project name="JSP Precompile" default="jspc" basedir=".">
    <import file="${tomcat.home}/bin/catalina-tasks.xml"/>

    <target name="jspc">
        <jasper
            uriroot="${webapp.path}"
            outputDir="${webapp.path}/WEB-INF/src"
            webXmlInclude="${webapp.path}/WEB-INF/generated_web.xml"/>
    </target>
</project>
~~~

Các property `tomcat.home`, `webapp.path` và classpath/build steps cần được cấu hình đầy đủ trong pipeline thực tế. Task trên minh họa **translation**, không thay thế bước compile Java source, merge servlet mappings theo cơ chế được hỗ trợ, đóng gói class và kiểm thử WAR cuối. Cần theo đúng hướng dẫn của bản Tomcat sử dụng. Khi chuyển phiên bản Tomcat, nên regenerate/recompile JSP bằng đúng Jasper target để tránh sử dụng class cũ không tương thích.

### Query precompilation và JspC khác nhau

JSP specification có query parameter `jsp_precompile`. Khi JSP Servlet nhận URL chứa `?jsp_precompile=true`, engine có thể chỉ dịch/biên dịch trang mà không chạy nội dung JSP như một request thông thường:

~~~text
/shop/index.jsp?jsp_precompile=true
~~~

Đây là cơ chế của engine trong runtime, **không tương đương CI precompilation toàn bộ JSP vào WAR**. Không dùng cách gửi hàng loạt request tới URL public làm quy trình build chính, vì có thể gây tải lớn, lộ thông tin tồn tại trang hoặc tương tác không mong muốn với lớp xác thực. Nếu cần warmup, thực hiện từ mạng quản trị có kiểm soát sau khi deploy và theo quy trình bảo mật.

## 12. Tương thích phiên bản Servlet, JSP và namespace

JSP cần tương thích đồng thời với nhánh Tomcat, Java runtime và tag library.

| Tomcat | API Servlet | JSP/Pages chính | Namespace thông thường |
|---|---|---|---|
| 9.0.x | Servlet 4.0 | JavaServer Pages 2.3 | `javax.servlet.jsp.*` |
| 10.1.x | Jakarta Servlet 6.0 | Jakarta Pages 3.1 | `jakarta.servlet.jsp.*` |
| 11.0.x | Jakarta Servlet 6.1 | Jakarta Pages 4.0 | `jakarta.servlet.jsp.*` |

Tomcat 9 thuộc hệ sinh thái Java EE với package `javax.servlet`; Tomcat 10 trở lên dùng `jakarta.servlet`. Thay namespace ảnh hưởng JSP, tag handler, custom tag, listener và thư viện liên quan. Đưa cả hai phiên bản Servlet/JSP API vào `WEB-INF/lib` không giải quyết xung đột nhị phân.

Từ Tomcat 11, một số API và hành vi cũ đã được loại bỏ hoặc thay đổi theo Jakarta Pages 4.0. Khi nâng cấp, cần xem migration guide và chạy integration test cho JSP, JSTL/Jakarta Tags, tag file, JSP EL và lỗi ở request đầu tiên; không chỉ kiểm thử Controller Servlet.

### Dependency nên để provided

Nếu ứng dụng triển khai WAR lên Tomcat ngoài, các API/implementation thuộc Servlet, JSP và EL mà Tomcat cung cấp nên được khai báo `provided` theo Maven hoặc configuration tương đương trong Gradle WAR Plugin. Các thư viện ngoài container như custom tag implementation, Jakarta Tags hoặc thư viện dùng trong view cần được đóng gói theo hợp đồng runtime của chúng.

Ví dụ Maven dependency API có thể dùng cho Tomcat 11:

~~~xml
<dependency>
    <groupId>jakarta.servlet.jsp</groupId>
    <artifactId>jakarta.servlet.jsp-api</artifactId>
    <version>4.0.0</version>
    <scope>provided</scope>
</dependency>
~~~

Đây là ví dụ API level cho nhánh Tomcat 11; ứng dụng còn cần Servlet API và các dependency khác theo framework. Khi build thực tế, dùng dependency management/BOM đã được tổ chức phê duyệt và xác minh đúng phiên bản Tomcat triển khai.

## 13. Bảo mật khi render JSP

Do Jasper chuyển JSP thành Servlet và chạy code trong JVM, một JSP không đáng tin cậy có thể thực thi logic phía server với quyền của ứng dụng. Điều này có hậu quả bảo mật trực tiếp:

- Không cho người dùng upload file có đuôi JSP/JSPX/tag vào vị trí Tomcat có thể biên dịch/thực thi.
- Không đưa thông tin bí mật, access token, mật khẩu hay server stack trace trực tiếp vào JSP.
- Escape output dựa trên ngữ cảnh HTML, URL, JavaScript hoặc CSS; không tin rằng EL mặc định ngăn XSS.
- Hạn chế scriptlet, tránh chạy JDBC hoặc logic nghiệp vụ phức tạp từ view.
- Đặt JSP chỉ dùng nội bộ dưới `WEB-INF/views` và dùng Controller forward, tránh lộ URL view ngoài ý muốn.
- Giới hạn quyền filesystem của tài khoản chạy Tomcat; quản lý quyền ghi vào `work` và `webapps`.
- Cập nhật Jasper, JSP API, EL implementation và thư viện tag theo bản Tomcat đang được hỗ trợ.

Nếu error page tự render exception message, không xuất trực tiếp dữ liệu lỗi ra HTML. Hãy log lỗi phía server cùng trace ID và trả thông báo đơn giản an toàn cho người dùng.

## 14. Troubleshooting JSP/Jasper

| Triệu chứng | Nguyên nhân thường gặp | Hướng kiểm tra |
|---|---|---|
| Request JSP đầu tiên chậm | Jasper phải translate, compile, load class hoặc scan TLD | Phân biệt first-hit và steady-state latency, xem `work` và Jasper log |
| `JasperException: Unable to compile class for JSP` | Cú pháp JSP hoặc Java sinh ra bị lỗi | Xem line gốc JSP, generated Java và root cause |
| `The import ... cannot be resolved` | Class/JAR thiếu trên webapp classpath | Kiểm tra `WEB-INF/classes`, `WEB-INF/lib` và Maven/Gradle scopes |
| `Tag library ... cannot be found` | TLD không có, URI sai hoặc JAR bị loại khỏi WAR | Kiểm tra taglib directive, JAR, `META-INF/*.tld` và JarScanner |
| `NoClassDefFoundError` khi render | Thiếu dependency runtime hoặc classloader conflict | So khớp jar, namespace và full stack trace |
| `ClassNotFoundException: javax.servlet.jsp...` trên Tomcat 11 | Ứng dụng/taglib chưa chuyển sang Jakarta | Nâng dependency và mã sang `jakarta.*` |
| JSP đã sửa nhưng response vẫn cũ | Chế độ production không kiểm tra thay đổi, WAR cũ, cache ở proxy/browser | Xem `development`, `checkInterval`, deployment log và asset cache |
| Chữ tiếng Việt bị lỗi | File source JSP/response encoding không khớp | Kiểm tra UTF-8 file, `pageEncoding` và `contentType` charset |
| `404` với JSP dưới WEB-INF | Không thể truy cập trực tiếp thư mục bảo vệ | Dùng Controller và `RequestDispatcher.forward` |
| JSP build đúng nhưng production lỗi | Java target/API version sai hoặc dependency provided thiếu | Kiểm tra Java version, Tomcat branch, WAR contents |
| Compile JSP thất bại do không ghi được file | Tài khoản Tomcat không có quyền vào scratchdir/work hoặc hết disk/inode | Kiểm tra quyền filesystem, dung lượng, `scratchdir` |
| JSP có XSS | Dữ liệu EL/scriptlet xuất HTML chưa được escape | Dùng encoding theo ngữ cảnh và kiểm thử bảo mật |
| JSP dùng declaration bị đếm sai | Instance field được dùng chung giữa nhiều request | Loại shared mutable state khỏi JSP |
| Error page tự phát sinh JSP compile exception | Trang lỗi phức tạp hoặc thiếu taglib | Giữ error page tối giản, kiểm thử compile trước khi phát hành |

### Lần theo lỗi biên dịch

Khi gặp `JasperException`:

1. Xác nhận URL và Context thực sự được deploy.
2. Đọc nguyên nhân sâu nhất trong Catalina/application log.
3. Xác định trang `.jsp` hoặc `.jspx` và số dòng báo lỗi.
4. Kiểm tra source encoding và syntax JSP/EL/taglib.
5. Nếu lỗi Java, xem generated `_jsp.java` trong `work` khi `keepgenerated=true`.
6. Kiểm tra classpath trong `WEB-INF/classes` và `WEB-INF/lib`.
7. Nếu dùng JSP fragment, kiểm tra cả các file include tĩnh.
8. Sửa source trong repository, build lại WAR và triển khai có kiểm soát.
9. Xác minh request đầu tiên lẫn request tiếp theo đều thành công.

Không xóa toàn bộ vùng `work` để che nguyên nhân rồi kết luận đã sửa xong. Nếu có nhu cầu cleanup cache, nên dừng instance hoặc thực hiện theo quy trình vận hành được kiểm chứng, chỉ tác động đúng Context.

## 15. Thực hành: quan sát Jasper biến JSP thành Servlet

Thực hành trên một instance Tomcat 11 thử nghiệm, không thực hiện trực tiếp trên production.

### Bước 1: Tạo một JSP đơn giản

Trong một ứng dụng exploded thử nghiệm, tạo:

~~~text
webapps/jsp-demo/hello.jsp
~~~

Nội dung:

~~~jsp
<%@ page pageEncoding="UTF-8"
         contentType="text/html; charset=UTF-8" %>
<!doctype html>
<html lang="vi">
<body>
  <h1>Jasper đang tạo HTML</h1>
  <p>Server: ${pageContext.servletContext.serverInfo}</p>
</body>
</html>
~~~

Biểu thức `pageContext.servletContext.serverInfo` chỉ để minh họa EL và có thể làm lộ phiên bản server nếu công khai; không nên đưa giá trị này vào trang production.

### Bước 2: Gọi request đầu tiên

~~~bash
curl -i http://localhost:8080/jsp-demo/hello.jsp
~~~

Kiểm tra HTTP status, `Content-Type`, encoding và phần HTML. Nếu request đầu tiên chậm hơn các request tiếp theo, ghi lại thời gian để đối chiếu chi phí translation/compilation.

### Bước 3: Xem Java và class đã generate

Trong Tomcat thông thường:

~~~text
$CATALINA_BASE/work/Catalina/localhost/jsp-demo/org/apache/jsp/
~~~

Tìm các file `hello_jsp.java` và `hello_jsp.class` nếu `keepgenerated=true`. Mở Java source do Jasper sinh và tìm phương thức `_jspService`, các đoạn ghi text và đoạn đánh giá EL.

### Bước 4: Sửa JSP và kiểm tra cơ chế rebuild

Đổi một dòng text trong `hello.jsp` ở môi trường thử nghiệm. Nếu `development=true`, đợi qua khoảng kiểm tra `modificationTestInterval` rồi gửi request mới. Quan sát timestamp của generated class và log.

Đặt lại JSP ban đầu, kiểm tra kết quả và ghi nhận hành vi. Trong production không sửa trực tiếp JSP bên trong appBase; thực hành này chỉ giúp hiểu cơ chế Jasper.

### Bước 5: Chủ động tạo một lỗi compile

Thêm một directive import class không tồn tại vào bản thử nghiệm:

~~~jsp
<%@ page import="com.example.missing.ClassNotExist" %>
~~~

Gọi lại JSP và quan sát lỗi Jasper trong log. Sau đó xóa directive, để Jasper compile lại trang hợp lệ. Không đưa file thử nghiệm chứa lỗi vào artifact phát hành.

## 16. Checklist vận hành JSP trên Tomcat

- [ ] Đã xác định đúng nhánh Tomcat, Java, Jakarta Servlet và Jakarta Pages API.
- [ ] WAR chứa JSP, tag file, resource, class và JAR runtime cần thiết.
- [ ] Servlet/JSP/EL API do Tomcat cung cấp không bị đóng gói chồng chéo.
- [ ] Controller forward tới JSP nội bộ nếu dùng MVC.
- [ ] `pageEncoding` và `contentType` phản ánh đúng UTF-8 của source và response.
- [ ] Dữ liệu động được encode theo ngữ cảnh đầu ra, không chỉ nối chuỗi/EL trực tiếp.
- [ ] TLD và tag libraries được đóng gói và quét đúng phạm vi.
- [ ] `development`, `modificationTestInterval`, `checkInterval` phù hợp môi trường.
- [ ] `keepgenerated` và `scratchdir` đã được kiểm tra phục vụ chẩn đoán.
- [ ] Tài khoản Tomcat có quyền cần thiết với work/scratchdir.
- [ ] JSP precompile được thực hiện trong CI nếu dự án có yêu cầu thời gian đáp ứng request đầu tiên.
- [ ] Đã kiểm tra nội dung/generated mapping phù hợp khi chuyển nhánh Tomcat.
- [ ] Không lưu dữ liệu bền vững hoặc chỉnh source chính trong `work`.
- [ ] Error page JSP đơn giản, đã kiểm thử compile, không lộ stack trace.
- [ ] Đã kiểm thử first request, subsequent requests và trường hợp JSP/taglib lỗi.
- [ ] Đã đưa log Jasper, access log và request correlation vào quy trình troubleshooting.

## Kết luận

JSP chạy trong Tomcat dưới dạng **Servlet được Jasper sinh ra**, không phải file HTML có Java chạy trên trình duyệt. Jasper nhận JSP và các dependency, dịch thành Java, biên dịch thành bytecode, nạp một Servlet và gọi `_jspService` để tạo response. Servlet này tuân theo vòng đời JSP với `jspInit` và `jspDestroy`; generated Java/class thường nằm trong vùng `work` của Context và có thể được tái tạo.

Trong production, hãy quản lý JSP như source của một WAR được version hóa, giữ classpath/taglib tương thích với nhánh Tomcat, cân nhắc precompile, không phụ thuộc vào việc sửa file trực tiếp trên máy chủ, và bảo vệ view khỏi XSS hoặc lộ thông tin. Khi gặp lỗi Jasper, hãy xác định giai đoạn lỗi là translation, Java compilation, class loading hay runtime trước khi xử lý.

## Tài liệu tham khảo

- [Apache Tomcat 11 — Jasper 2 JSP Engine How-To](https://tomcat.apache.org/tomcat-11.0-doc/jasper-howto.html)
- [Apache Tomcat 11 — Jar Scanner Component](https://tomcat.apache.org/tomcat-11.0-doc/config/jar-scanner.html)
- [Apache Tomcat 11 — Jar Scan Filter Component](https://tomcat.apache.org/tomcat-11.0-doc/config/jar-scan-filter.html)
- [Apache Tomcat 11 — Class Loader How-To](https://tomcat.apache.org/tomcat-11.0-doc/class-loader-howto.html)
- [Jakarta Pages 4.0 — Specification](https://jakarta.ee/specifications/pages/4.0/)
- [Jakarta Pages 4.0 — JspPage API](https://jakarta.ee/specifications/pages/4.0/apidocs/jakarta.servlet.jsp/jakarta/servlet/jsp/JspPage.html)
