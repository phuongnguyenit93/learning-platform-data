# JSP, EL, tag library và khả năng tương thích phụ thuộc

## 1. JSP nằm ở đâu trong Apache Tomcat?

JavaServer Pages (JSP), nay được chuẩn hóa dưới tên **Jakarta Server Pages**, là công nghệ tạo nội dung động phía server từ một trang có cú pháp gần HTML. Trên Tomcat, JSP không phải trình duyệt template bên ngoài JVM: container dùng **Jasper** để phân tích JSP, sinh mã Java cho một Servlet, biên dịch và chạy Servlet đó để trả response.

Một ứng dụng truyền thống có thể dùng Servlet/Controller để xử lý request và JSP để trình bày HTML. **Expression Language (EL)** giúp đọc dữ liệu của request, session và application mà không cần đặt mã Java dài vào trang. **Tag library** như JSTL/Jakarta Tags đóng gói các cấu trúc hiển thị thường gặp: lặp, rẽ nhánh, tạo URL và định dạng dữ liệu.

Luồng xử lý đơn giản:

~~~text
Browser: GET /shop/products
           |
           v
Tomcat HTTP Connector
           |
           v
Servlet / Controller
  - gọi service
  - set request attributes
           |
           | forward("/WEB-INF/views/products.jsp")
           v
Jasper / JSP Servlet
  - JSP -> generated Java Servlet (nếu cần compile)
  - EL tìm dữ liệu theo scope
  - Tag handler xử lý c:forEach, c:out, fmt:...
           |
           v
HTML response
~~~

Tomcat cung cấp Servlet container và JSP/EL engine phù hợp với nhánh Tomcat được cài đặt. Tuy nhiên, các thư viện tag tiêu chuẩn như JSTL/Jakarta Tags **không nên được mặc định coi là đã có sẵn trong mọi bản Tomcat**: ứng dụng thường cần đóng gói API/implementation taglib tương thích hoặc có cơ chế cung cấp được quản lý rõ ràng.

Bài này tập trung vào cách JSP, EL và tag library hoạt động trên Tomcat, cách đóng gói dependency và cách tránh lỗi khi chuyển giữa thế hệ `javax.*` và `jakarta.*`.

## 2. Phân chia trách nhiệm giữa Servlet và JSP

Một kiến trúc dễ bảo trì giữ JSP ở vai trò **view**, không xử lý truy vấn database, quy tắc nghiệp vụ hoặc xác thực. Servlet/Controller nên xử lý các bước đó rồi chuyển các giá trị cần hiển thị sang request scope.

| Thành phần | Nên đảm nhiệm | Tránh |
|---|---|---|
| Servlet / Controller | Nhận tham số, xác thực, gọi service, chọn view | Ghép HTML bằng chuỗi phức tạp |
| Service | Nghiệp vụ, giao dịch, truy cập repository thông qua abstraction | Phụ thuộc trực tiếp JSP |
| JSP | Trình bày HTML, hiển thị dữ liệu có escaping, tạo URL | JDBC, ghi file, phân quyền phức tạp |
| EL | Đọc property, Map, collection, giá trị trong scope | Dùng biểu thức dài để thay thế nghiệp vụ |
| JSTL/Jakarta Tags | Điều kiện, vòng lặp, định dạng, dựng URL | Ẩn tác dụng phụ trong custom tag khó kiểm thử |

JSP có thể truy cập các đối tượng request/session/application, nhưng một trang view không nên tự tạo session hoặc thay đổi trạng thái người dùng chỉ để hiển thị. Điều đó khiến lần render phụ thuộc tác dụng phụ và khó kiểm thử.

Nếu ứng dụng trả JSON, streaming binary, WebSocket hoặc là API không có server-side HTML, không nhất thiết cần JSP. Không nên thêm JSP/taglib vào WAR chỉ vì Tomcat hỗ trợ chúng.

## 3. Vị trí JSP trong WAR và quyền truy cập

Ví dụ bố cục WAR:

~~~text
shop.war
├── META-INF/
│   └── MANIFEST.MF
├── assets/
│   ├── css/site.css
│   └── js/site.js
├── WEB-INF/
│   ├── web.xml
│   ├── classes/
│   │   └── com/example/web/ProductsServlet.class
│   ├── lib/
│   │   ├── jakarta.servlet.jsp.jstl-api-*.jar
│   │   └── jakarta.servlet.jsp.jstl-*.jar
│   └── views/
│       ├── products.jsp
│       └── error.jsp
└── index.html
~~~

Tài nguyên trong `WEB-INF` không được client tải trực tiếp bằng URL thông thường. Ví dụ người dùng không thể trực tiếp GET `/shop/WEB-INF/views/products.jsp` qua HTTP, nhưng Servlet có thể forward nội bộ tới trang này. Đây là cấu trúc hữu ích để buộc request đi qua Controller, Filter và logic xác thực trước khi render view.

Nếu JSP được đặt tại gốc web application như `/products.jsp`, client có thể gọi trực tiếp URL tương ứng nếu không có ràng buộc bảo mật khác. Đặt JSP trong `WEB-INF/views` là một quy ước quản lý view, không phải biện pháp bảo mật toàn diện: vẫn phải kiểm tra quyền trong Controller/Filter và API.

Đường dẫn static resource như `/assets/css/site.css` không thuộc phạm vi JSP engine trừ khi có mapping đặc biệt. Tomcat thường dùng DefaultServlet để phục vụ static resource; Jasper đảm nhiệm JSP. Đừng đặt file upload của người dùng vào vị trí có khả năng được thực thi như JSP.

## 4. Vòng đời JSP và Jasper

Trong Tomcat, Jasper là bộ xử lý JSP. Khi một JSP được yêu cầu, container kiểm tra bản đã biên dịch, phân tích JSP và các dependency cần thiết nếu phải biên dịch lại, sinh mã nguồn Servlet, biên dịch thành class, nạp và thực thi.

Các giai đoạn khái quát:

1. Tomcat nhận request và ánh xạ tới JSP hoặc Servlet forward đến JSP.
2. Jasper xác định trang JSP và metadata/directive liên quan.
3. Nếu chưa có lớp đã biên dịch hợp lệ, Jasper parse trang, resolve tag library và include, sinh Java Servlet.
4. Jasper biên dịch Java được sinh ra, nạp class qua cơ chế classloader phù hợp.
5. JSP Servlet chạy phương thức xử lý request để tạo response.
6. Khi trang hoặc dependency thay đổi, Jasper có thể kiểm tra và biên dịch lại tùy cấu hình và chế độ triển khai.

Phần mã được sinh thường có lớp tương đương `org.apache.jsp...` và phương thức xử lý như `_jspService(...)`. Đây là chi tiết của JSP implementation, không phải API để application gọi trực tiếp.

Các phương thức vòng đời đặc thù JSP có thể được biểu diễn bằng `jspInit()` và `jspDestroy()`, nhưng JSP engine vẫn chạy trên nền Servlet lifecycle. Không đặt các tài nguyên nghiệp vụ dài hạn hoặc thread pool trong các biến khai báo JSP.

Thời gian response đầu tiên có thể lớn hơn request sau vì JSP phải được biên dịch. Nếu phát hành nhiều JSP mới, startup và cold request có thể bị ảnh hưởng bởi số view, tag library và tốc độ I/O/CPU.

## 5. Page directive và encoding

JSP có directive để khai báo cấu hình trang. Ví dụ:

~~~jsp
<%@ page
    language="java"
    contentType="text/html; charset=UTF-8"
    pageEncoding="UTF-8"
    session="false" %>
<!doctype html>
<html lang="vi">
<head>
    <meta charset="UTF-8">
    <title>Danh sách sản phẩm</title>
</head>
<body>
    <h1>Sản phẩm</h1>
</body>
</html>
~~~

Các thuộc tính chính:

- `contentType`: media type và charset của response, ví dụ `text/html; charset=UTF-8`.
- `pageEncoding`: encoding của file JSP nguồn để parser đọc đúng ký tự.
- `session`: có cho phép trang sử dụng đối tượng session hay không; `false` giúp trang thuần view không vô tình tạo phiên.
- `errorPage` và `isErrorPage`: chỉ định hoặc đánh dấu trang lỗi theo cơ chế JSP.
- `import`: cho phép import class Java vào trang, nhưng không phải lời mời viết toàn bộ nghiệp vụ bằng scriptlet.

File JSP nên được lưu UTF-8 trong source control. Nếu `pageEncoding`, encoding thực tế của file và charset response không nhất quán, ký tự tiếng Việt có thể bị lỗi. Nội dung text được tạo từ nguồn khác cũng cần được xử lý theo encoding phù hợp.

Trong ứng dụng dùng JSP tag library và EL, không cần khai báo import Java cho việc đọc request attribute thông thường.

## 6. Scriptlet, JSP expression và EL không giống nhau

JSP truyền thống cho phép Java code nằm trực tiếp trong trang:

~~~jsp
<% int count = 3; %>
<p>Đếm: <%= count %></p>
~~~

Cú pháp này còn được gọi là **scriptlet** (`<% ... %>`), **JSP expression** (`<%= ... %>`) và **declaration** (`<%! ... %>`). Chúng làm Java code trộn lẫn với HTML, gây khó kiểm thử, bảo trì và kiểm soát escaping.

EL sử dụng cú pháp biểu thức như `${product.name}` và được thiết kế để truy cập dữ liệu trình bày đơn giản hơn:

~~~jsp
<p>Tên: <c:out value="${product.name}" /></p>
~~~

Trong ví dụ này, `product` được Servlet đặt vào request attribute trước khi forward; `c:out` là tag hiển thị có escaping HTML/XML theo mặc định. EL **không tự động escape HTML chỉ vì được viết trong JSP**: nếu in trực tiếp `${param.q}` vào HTML, giá trị do client kiểm soát có thể làm phát sinh XSS tùy ngữ cảnh.

Một quy ước tốt là giữ scriptlet ngoài JSP mới, áp dụng các tag/EL đơn giản cho view, và chuyển logic phức tạp về Controller hoặc helper/service. Có thể dùng `<scripting-invalid>true</scripting-invalid>` trong JSP property group để chủ động cấm scripting ở những trang áp dụng, sau khi kiểm tra khả năng tương thích của code cũ.

## 7. Expression Language: cách đọc dữ liệu

EL hỗ trợ truy cập JavaBeans, Map, List/array và các đối tượng đặc biệt do JSP cung cấp. Ví dụ:

| EL | Ý nghĩa |
|---|---|
| `${product.name}` | Đọc property `name` của object hoặc Map phù hợp |
| `${product["name"]}` | Dạng truy cập property theo key |
| `${products[0].name}` | Đọc phần tử đầu danh sách rồi property |
| `${requestScope.products}` | Đọc attribute `products` của request |
| `${sessionScope.user}` | Đọc attribute `user` của session |
| `${applicationScope.settings}` | Đọc attribute chung của ServletContext |
| `${param.q}` | Đọc request parameter `q` |
| `${paramValues.tag}` | Đọc nhiều giá trị parameter `tag` |
| `${header["User-Agent"]}` | Đọc header request |
| `${cookie.JSESSIONID.value}` | Đọc giá trị cookie session nếu có |
| `${pageContext.request.contextPath}` | Đọc context path qua pageContext |
| `${empty products}` | Kiểm tra null/empty theo quy tắc EL |

EL hỗ trợ toán tử so sánh, logic và số học theo phiên bản như `eq`, `ne`, `lt`, `and`, `or`, `not`. Một biểu thức ví dụ:

~~~jsp
<c:if test="${not empty products and showCatalog}">
    <p>Có sản phẩm để hiển thị.</p>
</c:if>
~~~

Cần phân biệt truy cập JavaBean getter với truy cập trường Java thông thường. Ví dụ `${user.displayName}` thường cần property tương ứng có getter `getDisplayName()`, trừ khi đối tượng hoặc ELResolver hỗ trợ cơ chế khác. Một field `private` không tự nhiên trở thành EL property chỉ vì nó có tên giống nhau.

EL có coercion (chuyển đổi kiểu) và quy tắc null tùy toán tử/phiên bản. Không dựa vào các chuyển đổi ngầm mơ hồ để làm logic tài chính hoặc kiểm tra quyền; hãy thực hiện kiểm tra kiểu và tính toán trong Java, rồi đưa giá trị đã chuẩn hóa sang view.

## 8. Scope và thứ tự tìm tên không chỉ rõ

Một tên EL không nêu scope, ví dụ `${message}`, có thể được tìm qua các phạm vi chuẩn:

1. `pageScope`.
2. `requestScope`.
3. `sessionScope`.
4. `applicationScope`.

Nếu nhiều scope cùng có attribute tên `message`, biểu thức ngắn có thể lấy giá trị khác dự kiến. Để tránh lỗi, nên dùng scope tường minh khi dữ liệu nhạy cảm hoặc nhiều Controller chia sẻ cùng view:

~~~jsp
<c:out value="${requestScope.notice}" />
<c:out value="${sessionScope.user.displayName}" />
~~~

Không lưu dữ liệu của người dùng vào `applicationScope`. Những attribute của application được mọi request trong cùng web application dùng chung và có rủi ro rò rỉ dữ liệu. Với dữ liệu chỉ dùng trong một request, dùng `request.setAttribute` và forward. Với dữ liệu phiên người dùng, cân nhắc session với quản lý concurrency và bảo mật thích hợp.

Nếu dùng Spring MVC hoặc một framework khác, tên và scope của model attribute do framework cung cấp cần được hiểu riêng. Cơ chế EL có thể truy cập những attribute đó, nhưng cách framework đặt model không đồng nghĩa mọi bean trong container đều là request attribute.

## 9. JSTL và Jakarta Tags là gì?

**JSTL (JavaServer Pages Standard Tag Library)** là bộ tag tiêu chuẩn phổ biến cho JSP ở thế hệ Java EE/`javax`. Trong hệ sinh thái Jakarta mới hơn, tên specification tương ứng là **Jakarta Standard Tag Library / Jakarta Tags**, với artifact và một số URI đã thay đổi.

Các nhóm tag thường gặp:

| Nhóm | Prefix thường dùng | Chức năng |
|---|---|---|
| Core | `c` | Điều kiện, vòng lặp, hiển thị, tạo URL |
| Formatting | `fmt` | Định dạng số, ngày giờ, locale, resource bundle |
| Functions | `fn` | Hàm chuỗi, collection và thao tác hỗ trợ |
| SQL | `sql` | Tag truy vấn dữ liệu theo specification |
| XML | `x` | Các thao tác XML theo bộ tag tương ứng |

Trong ứng dụng production, hạn chế dùng nhóm SQL trực tiếp trong JSP. Database access nên nằm trong repository/service nơi có thể quản lý transaction, timeout, connection pool và bảo mật.

Tag library hoạt động nhờ **tag handler** hoặc tag file. JSP parser cần resolve taglib URI và tìm Tag Library Descriptor (TLD) tương ứng. Bởi vậy, khai báo đúng URI chưa đủ: các class và TLD của tag library phải nằm trên classpath phù hợp.

## 10. Khai báo taglib theo thế hệ

Với **Jakarta Tags 3.x** trên nền Jakarta tương thích, URI dạng mới thường dùng:

~~~jsp
<%@ taglib prefix="c" uri="jakarta.tags.core" %>
<%@ taglib prefix="fmt" uri="jakarta.tags.fmt" %>
<%@ taglib prefix="fn" uri="jakarta.tags.functions" %>
~~~

Với **JSTL 1.2** ở thế hệ `javax`, URI quen thuộc là:

~~~jsp
<%@ taglib prefix="c" uri="http://java.sun.com/jsp/jstl/core" %>
<%@ taglib prefix="fmt" uri="http://java.sun.com/jsp/jstl/fmt" %>
<%@ taglib prefix="fn" uri="http://java.sun.com/jsp/jstl/functions" %>
~~~

**URI trong taglib directive là định danh logic**, không nhất thiết là địa chỉ mà Tomcat tải qua HTTP lúc request đến. Jasper tra URI trong các TLD được tìm thấy qua WEB-INF hoặc thư viện trong WAR. Vì thế, việc đổi URI theo thế hệ Jakarta phải đi cùng dependency đúng; chỉ sửa text trong directive không tạo ra class tag handler bị thiếu.

Một số gói transitional Jakarta Tags có thể giữ URI tương thích cũ tùy phiên bản. Tuy nhiên, không nên dựa vào điều đó khi nâng cấp: đối chiếu TLD và tài liệu của artifact đang dùng, sau đó thống nhất URI phù hợp với version đích.

## 11. Ví dụ đầy đủ: Servlet -> JSP -> EL/Jakarta Tags

Giả sử ứng dụng chạy trên một nhánh Tomcat dùng `jakarta.servlet` và có Jakarta Tags 3.x. Controller truy vấn dữ liệu (ở đây dùng dữ liệu tĩnh để bài tập tự chứa), đặt request attribute rồi forward đến JSP dưới WEB-INF:

~~~java
package com.example.web;

import jakarta.servlet.ServletException;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.util.List;
import java.util.Map;

@WebServlet("/products")
public class ProductsServlet extends HttpServlet {
    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response)
            throws ServletException, IOException {

        List<Map<String, Object>> products = List.of(
            Map.of("name", "Bàn làm việc", "price", 249000),
            Map.of("name", "Đèn bàn", "price", 89000)
        );

        request.setAttribute("products", products);
        request.setAttribute("title", "Sản phẩm");
        request.getRequestDispatcher("/WEB-INF/views/products.jsp")
               .forward(request, response);
    }
}
~~~

Trang `WEB-INF/views/products.jsp`:

~~~jsp
<%@ page contentType="text/html; charset=UTF-8"
         pageEncoding="UTF-8" session="false" %>
<%@ taglib prefix="c" uri="jakarta.tags.core" %>
<!doctype html>
<html lang="vi">
<head>
    <meta charset="UTF-8">
    <title><c:out value="${requestScope.title}" /></title>
</head>
<body>
    <h1><c:out value="${requestScope.title}" /></h1>

    <c:choose>
        <c:when test="${empty requestScope.products}">
            <p>Chưa có sản phẩm.</p>
        </c:when>
        <c:otherwise>
            <ul>
                <c:forEach items="${requestScope.products}"
                           var="p" varStatus="loop">
                    <li>
                        ${loop.count}.
                        <c:out value="${p.name}" />
                        — <c:out value="${p.price}" /> VND
                    </li>
                </c:forEach>
            </ul>
        </c:otherwise>
    </c:choose>

    <c:url var="homeUrl" value="/" />
    <a href="<c:out value='${homeUrl}' />">Trang chủ</a>
</body>
</html>
~~~

Trong ví dụ:

- Controller quyết định dữ liệu hiển thị và dùng `request.setAttribute`.
- `forward` dùng cùng request, nên JSP đọc được `requestScope.products`.
- `c:forEach` lặp qua danh sách; `p.name` hoạt động với Map key `name`.
- `c:out` giúp escape ký tự HTML/XML trong text output theo mặc định.
- `c:url` hỗ trợ tạo URL có xét đến context path cho URI bắt đầu bằng `/`.

Ví dụ sử dụng `List.of` và `Map.of` nên yêu cầu Java 9+. Bản Tomcat/Java đích phải tương thích với cú pháp Java và dependency Servlet tương ứng. Với ứng dụng có mô hình dữ liệu thực, nên đưa DTO/JavaBean từ service sang Controller, không lấy entity persistence lớn rồi để JSP truy cập trực tiếp.

## 12. Dùng JSTL cho URL, điều kiện và định dạng

Một số cấu trúc tag thường gặp:

~~~jsp
<%@ taglib prefix="c" uri="jakarta.tags.core" %>
<%@ taglib prefix="fmt" uri="jakarta.tags.fmt" %>

<c:if test="${not empty requestScope.flashMessage}">
    <p><c:out value="${requestScope.flashMessage}" /></p>
</c:if>

<c:url var="detailUrl" value="/products/detail">
    <c:param name="id" value="${product.id}" />
</c:url>
<a href="<c:out value='${detailUrl}' />">Chi tiết</a>

<fmt:formatNumber value="${product.price}"
                  type="number"
                  minFractionDigits="0" />
~~~

`c:param` giúp encode tham số URL theo cơ chế taglib, tránh tự nối query string từ dữ liệu không tin cậy. `fmt:formatNumber` hữu ích cho trình bày số, nhưng số tiền và quy tắc làm tròn nghiệp vụ nên được xác định trong Java trước khi đưa tới view.

Locale có thể được chọn theo người dùng hoặc request; đừng để định dạng locale ở JSP âm thầm quyết định giá trị lưu trữ. Chuỗi đã định dạng là để hiển thị, không phải dữ liệu chuẩn để đưa lại vào cơ sở dữ liệu.

Cần kiểm tra kiểu dữ liệu khi render; `null` hoặc thiếu attribute có thể tạo output rỗng, không phải lúc nào cũng ném exception rõ ràng. Nếu thiếu dữ liệu là lỗi nghiệp vụ, xử lý trước ở Controller thay vì để trang hiển thị âm thầm sai.

## 13. HTML escaping, XSS và an toàn của EL

EL dùng để lấy giá trị, **không tự động bảo vệ mọi ngữ cảnh đầu ra**. Ví dụ nguy hiểm khi hiển thị input trực tiếp:

~~~jsp
<p>Từ khóa: ${param.q}</p>
~~~

Nếu client gửi dữ liệu chứa markup hoặc script không mong muốn, output HTML có thể tạo rủi ro XSS. Với nội dung text thông thường, ưu tiên:

~~~jsp
<p>Từ khóa: <c:out value="${param.q}" /></p>
~~~

Nhưng HTML/XML escaping của `c:out` **không đồng nghĩa** với encoding an toàn cho mọi nơi. Các ngữ cảnh khác nhau cần cách xử lý riêng:

| Vị trí output | Nguy cơ | Giải pháp |
|---|---|---|
| HTML text node | Chèn markup/script | Escape HTML, ví dụ `c:out` |
| HTML attribute | Phá dấu nháy hoặc chèn thuộc tính | Quoting và encoding theo ngữ cảnh attribute |
| JavaScript string | Thoát chuỗi, chèn mã JavaScript | Tránh nhúng dữ liệu thô vào JS; xuất JSON an toàn từ server hoặc dùng DOM API |
| URL/query | Chuyển hướng độc hại hoặc URL sai cú pháp | Tạo URL bằng API/tag có encoding; kiểm tra scheme/host |
| CSS/style | Injection theo cú pháp CSS | Tránh dữ liệu tùy ý; dùng giá trị allowlist |
| Raw HTML có chủ đích | Nội dung có thể chứa thành phần nguy hiểm | Sanitize theo chính sách trước khi render; không chỉ tắt escaping |

Đừng bật `escapeXml="false"` cho dữ liệu do client kiểm soát nếu chưa có chính sách sanitization đáng tin cậy. Với form nhập liệu hoặc rich text, cần xác định rõ được phép lưu HTML hay chỉ lưu text.

JSP không tự thay thế các biện pháp an toàn phía server: authentication, authorization, CSRF protection, kiểm tra input và Content Security Policy vẫn quan trọng.

## 14. Include directive, jsp:include và jsp:forward

JSP có nhiều cơ chế kết hợp trang:

| Cơ chế | Thời điểm | Đặc điểm |
|---|---|---|
| `<%@ include file="..." %>` | Dịch/biên dịch trang JSP | Ghép nội dung nguồn ở mức translation; phụ thuộc nội dung include |
| `<jsp:include page="..." />` | Runtime request | Gọi tài nguyên khác và chèn output theo cơ chế include |
| `<jsp:forward page="..." />` | Runtime request | Chuyển xử lý đến tài nguyên khác; cần lưu ý response đã commit |
| Servlet `RequestDispatcher.forward(...)` | Runtime request | Controller chuyển tiếp nội bộ đến JSP/view |

Ví dụ static include:

~~~jsp
<%@ include file="/WEB-INF/views/fragments/header.jspf" %>
~~~

Ví dụ runtime include:

~~~jsp
<jsp:include page="/WEB-INF/views/fragments/navigation.jsp" />
~~~

Static include phù hợp cho fragment có tính cấu trúc ổn định, còn runtime include cho trường hợp muốn tách xử lý/hiển thị tại request time. Mỗi cơ chế có quy tắc về scope, tham số và phản hồi; không xem chúng là thay thế một-một cho mọi tình huống.

Với thiết kế MVC, thường để Controller chọn view rồi forward, không để JSP điều phối nhiều lần sang các Controller khác.

## 15. Custom tag, tag file và TLD

Ngoài các tag chuẩn, ứng dụng có thể viết custom tag để tái sử dụng một thành phần trình bày. Hai hướng phổ biến là:

- **Tag file** trong `WEB-INF/tags`; viết bằng cú pháp JSP tag.
- **Tag handler Java** đóng gói trong WAR hoặc JAR, được mô tả bằng TLD.

Ví dụ cấu trúc tag file:

~~~text
WEB-INF/
├── tags/
│   └── badge.tag
└── views/
    └── products.jsp
~~~

Nội dung `WEB-INF/tags/badge.tag`:

~~~jsp
<%@ tag pageEncoding="UTF-8" %>
<%@ attribute name="text" required="true" %>
<%@ taglib prefix="c" uri="jakarta.tags.core" %>
<span class="badge"><c:out value="${text}" /></span>
~~~

Sử dụng từ JSP:

~~~jsp
<%@ taglib prefix="ui" tagdir="/WEB-INF/tags" %>
<ui:badge text="Đang bán" />
~~~

Tag file giúp gom UI fragment. Tuy nhiên, custom tag không nên thực hiện truy vấn database, mở connection hoặc giữ state mutable không được quản lý. Với tag handler Java, cần kiểm soát thread safety, lifecycle và scope của object.

TLD có thể nằm dưới `WEB-INF` hoặc `META-INF/*.tld` trong JAR. Jasper dùng TLD để ánh xạ URI, tên tag, attribute và tag handler. Khi Tomcat không tìm thấy TLD, việc thêm lại taglib directive trong JSP sẽ không đủ: cần kiểm tra thư viện và cơ chế JAR scanning.

## 16. Kiến trúc dependency: Tomcat cung cấp gì, WAR mang gì?

Với một WAR triển khai trên Tomcat độc lập, có ba nhóm dependency:

1. **Servlet API**: được Tomcat cung cấp; ứng dụng cần API ở lúc compile nhưng thường không nên đóng gói lại vào WEB-INF/lib.
2. **JSP/EL API và Jasper implementation**: do Tomcat cung cấp trong môi trường JSP tương ứng; tránh đóng gói một Jasper/EL implementation khác vào WAR khi không có thiết kế classloading đặc biệt.
3. **JSTL/Jakarta Tags API và implementation**: ứng dụng thường cần khai báo cả bộ tag tương thích và để chúng hiện diện ở runtime, trừ khi nền tảng cụ thể đã cung cấp chúng một cách được quản lý.

Một mô hình đơn giản:

~~~text
Tomcat common/container libraries
  ├── Servlet API / implementation
  ├── JSP / Pages API + Jasper
  └── EL API + EL implementation

WEB-INF/lib
  ├── Application dependencies
  ├── Jakarta Tags API
  └── Jakarta Tags implementation + TLD
~~~

Không đưa `servlet-api.jar`, `jsp-api.jar` hoặc một bản EL implementation tùy ý vào WEB-INF/lib nếu container đã sở hữu các API đó. Classloader có thể dẫn tới `ClassCastException`, `NoSuchMethodError`, `NoClassDefFoundError` hoặc lỗi biên dịch JSP.

Ngược lại, nếu thiếu JSTL implementation hoặc thiếu JAR chứa TLD, Jasper có thể không resolve được URI của taglib ngay cả khi Servlet/JSP engine vẫn hoạt động bình thường.

## 17. Bảng tương thích theo nhánh Tomcat

Đây là các ranh giới phiên bản quan trọng để chọn dependency:

| Nhánh Tomcat | Servlet API | JSP/Pages | EL | Namespace ứng dụng |
|---|---|---|---|---|
| Tomcat 9.x | Servlet 4.0 | JSP 2.3 | EL 3.0 | `javax.servlet.*`, `javax.servlet.jsp.*` |
| Tomcat 10.0.x | Jakarta Servlet 5.0 | Jakarta Pages 3.0 | Jakarta EL 4.0 | `jakarta.servlet.*`, `jakarta.servlet.jsp.*` |
| Tomcat 10.1.x | Jakarta Servlet 6.0 | Jakarta Pages 3.1 | Jakarta EL 5.0 | `jakarta.servlet.*`, `jakarta.servlet.jsp.*` |
| Tomcat 11.x | Jakarta Servlet 6.1 | Jakarta Pages 4.0 | Jakarta EL 6.0 | `jakarta.servlet.*`, `jakarta.servlet.jsp.*` |

Mỗi nhánh còn có yêu cầu Java runtime tối thiểu, tình trạng hỗ trợ bảo mật và thay đổi mặc định. Hãy kiểm tra tài liệu của **đúng bản Tomcat đang vận hành**, nhất là khi dùng ứng dụng cũ hoặc nâng cấp lớn.

Thay đổi từ Java EE sang Jakarta EE không chỉ là đổi tên thư viện:

- Import trong Servlet, Filter, Listener và tag handler phải khớp `javax` hoặc `jakarta`.
- File service provider, descriptor, TLD và lớp implement cần dùng API tương ứng.
- JSP taglib URI và artifact JSTL/Jakarta Tags phải đi cùng thế hệ.
- Framework và thư viện phụ thuộc trực tiếp vào Servlet/JSP phải tương thích với nhánh container.
- Ứng dụng có mã biên dịch sẵn tham chiếu `javax.servlet.jsp.tagext.*` không thể chỉ chạy nguyên trạng với API `jakarta.servlet.jsp.tagext.*`.

Đừng kết luận một WAR đã tương thích chỉ vì mã Servlet chính đã được chuyển từ `javax` sang `jakarta`. Tag handler, JSP custom function và thư viện tích hợp cũng phải được kiểm tra.

## 18. Ví dụ Maven cho Tomcat 10.1 và Jakarta Tags 3.x

Ví dụ `pom.xml` cho WAR chạy trên Tomcat 10.1. Các phiên bản dependency bên dưới chỉ minh họa bộ API tương thích theo thế hệ; khi triển khai thật, chọn patch version đã được tổ chức kiểm duyệt và kiểm tra kho artifact.

~~~xml
<project>
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example</groupId>
    <artifactId>shop-web</artifactId>
    <version>1.0.0</version>
    <packaging>war</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <!-- Servlet API do Tomcat 10.1 cung cấp. -->
        <dependency>
            <groupId>jakarta.servlet</groupId>
            <artifactId>jakarta.servlet-api</artifactId>
            <version>6.0.0</version>
            <scope>provided</scope>
        </dependency>

        <!-- JSP API do Tomcat/Jasper cung cấp nếu code cần compile
             trực tiếp với interface JSP hoặc tag handler. -->
        <dependency>
            <groupId>jakarta.servlet.jsp</groupId>
            <artifactId>jakarta.servlet.jsp-api</artifactId>
            <version>3.1.1</version>
            <scope>provided</scope>
        </dependency>

        <!-- Jakarta Standard Tag Library: API + implementation. -->
        <dependency>
            <groupId>jakarta.servlet.jsp.jstl</groupId>
            <artifactId>jakarta.servlet.jsp.jstl-api</artifactId>
            <version>3.0.2</version>
        </dependency>
        <dependency>
            <groupId>org.glassfish.web</groupId>
            <artifactId>jakarta.servlet.jsp.jstl</artifactId>
            <version>3.0.1</version>
        </dependency>
    </dependencies>
</project>
~~~

Các dependency `provided` phục vụ compile nhưng không được đóng gói trong WAR bởi Maven WAR plugin theo cơ chế scope. Hai artifact Jakarta Tags cần hiện diện trong môi trường runtime; khi không có nền tảng khác cung cấp, chúng thường được đóng trong WEB-INF/lib.

Các nhóm artifact có thể khác nhau giữa thế hệ Java EE, Jakarta Tags 2.x và Jakarta Tags 3.x. Không trộn `javax.servlet.jsp.jstl`/taglib cũ vào ứng dụng dùng `jakarta.servlet.jsp` rồi dựa vào việc tên class gần giống nhau.

Kiểm tra nội dung artifact đã đóng gói:

~~~bash
mvn clean package
jar tf target/shop-web-1.0.0.war | grep -E 'WEB-INF/lib|WEB-INF/classes'
~~~

WAR cuối cùng không nên chứa thêm bản Servlet/JSP/EL API do container đã cung cấp. Nếu artifact do framework hoặc plugin khác tạo, hãy quét dependency và WAR để xác nhận classpath thật.

## 19. Ví dụ Gradle và dependency scope

Với Gradle WAR plugin, có thể dùng `providedCompile` cho API do Tomcat cung cấp, còn Jakarta Tags vào runtime classpath:

~~~groovy
plugins {
    id 'java'
    id 'war'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

dependencies {
    providedCompile 'jakarta.servlet:jakarta.servlet-api:6.0.0'
    providedCompile 'jakarta.servlet.jsp:jakarta.servlet.jsp-api:3.1.1'

    implementation 'jakarta.servlet.jsp.jstl:jakarta.servlet.jsp.jstl-api:3.0.2'
    runtimeOnly 'org.glassfish.web:jakarta.servlet.jsp.jstl:3.0.1'
}
~~~

Đây là ví dụ cho cấu hình dùng Gradle Java và WAR plugin, không phải một build script áp dụng được nguyên xi cho mọi dự án. Nếu ứng dụng đóng gói executable JAR với embedded Tomcat, cách quản lý dependency có thể khác với WAR triển khai vào Tomcat độc lập.

Lệnh hỗ trợ điều tra:

~~~bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency jakarta.servlet.jsp.jstl \
    --configuration runtimeClasspath
./gradlew war
~~~

Cần xem cả dependency bắc cầu. Đôi khi một thư viện kéo vào EL implementation hoặc JSP API khác phiên bản, làm phát sinh xung đột classloader dù dependency trực tiếp trông đúng.

## 20. Một ứng dụng cũ Tomcat 9 cần bộ thư viện khác

Ứng dụng Java EE cũ dùng `javax.servlet`/`javax.servlet.jsp` thường có JSP:

~~~jsp
<%@ taglib prefix="c"
    uri="http://java.sun.com/jsp/jstl/core" %>
<c:forEach items="${requestScope.items}" var="item">
    <c:out value="${item.name}" />
</c:forEach>
~~~

Với Tomcat 9, chọn dependency **JSTL 1.2 / taglibs chuẩn cho thế hệ javax**. Một số bản phân phối dùng artifact `javax.servlet:jstl` hoặc bộ `org.apache.taglibs:taglibs-standard-spec` và `taglibs-standard-impl` tương thích. Cần kiểm tra bộ artifact thực tế được chọn có TLD và tag handler đầy đủ, tránh đóng gói cả nhiều implementation trùng lặp.

Với Tomcat 10.0 (Jakarta EE 9 thế hệ đầu), cần chọn Jakarta Tags/JSTL phiên bản phù hợp với Jakarta Pages 3.0; không tự suy luận rằng bản Jakarta Tags 3.x dành cho môi trường mới hơn sẽ luôn chạy trên Tomcat 10.0.

Lộ trình nâng cấp cần gồm: chọn nhánh Tomcat, yêu cầu Java, cập nhật framework, chuyển namespace, cập nhật JSTL/taglib và URI, rebuild toàn bộ WAR, sau đó test JSP/TLD thực tế. Cần thử các view ít được gọi, không chỉ trang chủ hoặc health endpoint.

## 21. JSP annotation scan và TLD scan của Tomcat

Jasper phải tìm taglib descriptor trước khi có thể dịch các tag. TLD thường nằm trong `WEB-INF` hoặc `META-INF/*.tld` của JAR tại `WEB-INF/lib`. Tomcat sử dụng cơ chế JarScanner/JarScanFilter để tìm tài nguyên phục vụ TLD scanning; riêng pluggability scanning phục vụ các cơ chế như `ServletContainerInitializer` hoặc `web-fragment.xml`.

Hai loại scan không đồng nhất:

| Scan | Tìm gì | Nếu bỏ nhầm |
|---|---|---|
| TLD scan | Descriptor của tag library | JSP báo không tìm thấy URI/taglib |
| Pluggability/annotation scan | SCI, web fragment và các component annotation | Servlet/Filter/Listener hoặc framework không khởi tạo đúng |

Ví dụ cấu hình Context có JarScanFilter:

~~~xml
<Context>
    <JarScanner>
        <JarScanFilter
            defaultTldScan="true"
            defaultPluggabilityScan="true"
            tldSkip="library-known-without-tld-*.jar" />
    </JarScanner>
</Context>
~~~

Chỉ skip JAR khi đã xác minh nó không mang TLD cần thiết. Một wildcard quá rộng hoặc danh sách skip được mang từ bản Tomcat cũ có thể vô tình bỏ qua bộ Jakarta Tags mới. Nếu JSP báo `The absolute uri ... cannot be resolved`, hãy kiểm tra JAR và TLD scan trước khi sửa hàng loạt directive trong JSP.

`metadata-complete` trong web.xml không nên được hiểu là công tắc tắt mọi hoạt động tìm taglib. Các cơ chế deployment metadata, annotation và TLD có quy tắc riêng; kiểm tra theo phiên bản Tomcat thực tế.

## 22. JSP config trong web.xml và hạn chế scriptlet

Ứng dụng có thể dùng JSP property group để áp dụng thiết lập cho một tập JSP:

~~~xml
<jsp-config>
    <jsp-property-group>
        <url-pattern>*.jsp</url-pattern>
        <page-encoding>UTF-8</page-encoding>
        <scripting-invalid>true</scripting-invalid>
        <trim-directive-whitespaces>true</trim-directive-whitespaces>
    </jsp-property-group>
</jsp-config>
~~~

Đoạn trên là một fragment trong `WEB-INF/web.xml`, không phải toàn bộ descriptor độc lập. Schema và phiên bản web.xml phải phù hợp với Servlet/Jakarta Servlet của container.

Một số lưu ý:

- `page-encoding` giúp thống nhất encoding cho các trang được pattern áp dụng, nhưng không thay thế việc lưu file thực tế bằng UTF-8.
- `scripting-invalid=true` ngăn scriptlet/declaration trong các trang phù hợp, có thể làm ứng dụng legacy lỗi biên dịch; hãy thử trên staging.
- `trim-directive-whitespaces` có thể ảnh hưởng whitespace trong output; kiểm thử nếu response format nhạy cảm.

Không áp dụng thay đổi cấu hình toàn cục `conf/web.xml` để giải quyết một ứng dụng cụ thể nếu có thể chỉnh trong chính WAR. Cấu hình ở cấp instance có thể ảnh hưởng tất cả Context.

## 23. Tối ưu biên dịch JSP và thời gian khởi động

Các yếu tố ảnh hưởng độ trễ JSP:

1. JSP chưa được Jasper dịch/biên dịch ở lần truy cập đầu.
2. Số lượng trang, static include, tag file và TLD lớn.
3. Java compiler/JVM, class loading và I/O filesystem chậm.
4. Tag handler hoặc logic view thực thi code blocking.
5. Nhiều WAR cùng khởi tạo hoặc ứng dụng sử dụng framework bootstrap nặng.
6. Cơ chế kiểm tra file thay đổi trong môi trường development.

Để tối ưu:

- Đo tách riêng **startup của Tomcat**, **deploy Context**, **lần request JSP đầu tiên** và **request đã warm**.
- Dùng JSP/Jasper precompilation (ví dụ JspC) trong quy trình build nếu cần và nếu tích hợp tương thích với nhánh Tomcat.
- Giới hạn dependency và TLD scan chỉ sau khi xác minh metadata cần thiết.
- Giữ view nhẹ; đưa dữ liệu đã chuẩn bị từ Controller vào request attributes.
- Chọn cấu hình development/JSP recompile phù hợp môi trường; không bật cơ chế kiểm tra biến động tốn kém mà không cần.
- Theo dõi CPU, filesystem I/O, GC, số lỗi compile và thời gian render.

Một số thiết lập của Jasper được cấu hình qua init-param của JSP Servlet (ví dụ `development`, `checkInterval`, `modificationTestInterval`, `keepgenerated`) tùy nhánh và bản Tomcat. Chúng kiểm soát hành vi kiểm tra/biên dịch trang hoặc giữ source đã sinh; phải đối chiếu tài liệu đúng phiên bản trước khi thay đổi.

Không tối ưu bằng cách xóa bừa TLD scan, tắt toàn bộ annotation processing hoặc đưa API container vào WAR. Một cải thiện startup vài giây không đáng đổi lấy trang lỗi khi người dùng mở một tính năng ít được dùng.

## 24. Thư mục work, classloader và lỗi sau redeploy

Các lớp Java được Jasper sinh ra thường nằm dưới cây thư mục `work` của CATALINA_BASE, được tổ chức theo Engine/Host/Context. Ví dụ khái quát:

~~~text
$CATALINA_BASE/work/
└── Catalina/
    └── localhost/
        └── shop/
            └── org/apache/jsp/
                ├── products_jsp.java
                └── products_jsp.class
~~~

Tên và cấu trúc thực tế thay đổi theo cấu hình Jasper. File Java source có thể không được giữ nếu `keepgenerated` không bật; class và dữ liệu cache phụ thuộc lifecycle.

Sau khi deploy WAR mới, nếu gặp lỗi JSP chỉ ở một node, kiểm tra:

- Artifact checksum của từng node có giống phiên bản dự kiến không.
- Tomcat có redeploy Context và tạo classloader mới không.
- Quyền đọc WEB-INF và quyền ghi work/temp có phù hợp không.
- Dependency taglib/JSP API trong WEB-INF/lib có bị trùng hoặc thiếu không.
- Có lỗi compiler, thiếu Java runtime/toolchain hoặc class được sinh không tương thích không.

Không xóa toàn bộ thư mục work của instance đang phục vụ request như biện pháp đầu tiên. Đó là cache và artifact do container quản lý; thao tác dọn dẹp cần đúng Context, đúng thời điểm, kế hoạch restart và khả năng rollback. Tìm nguyên nhân trong log Jasper trước khi xóa cache.

Một instance có nhiều Context sẽ có classloader và cache ứng dụng riêng. Đặt JAR ở `$CATALINA_BASE/lib` hoặc `$CATALINA_HOME/lib` có phạm vi lớn hơn WEB-INF/lib và có thể ảnh hưởng nhiều ứng dụng; tránh biến một lỗi taglib riêng thành thay đổi toàn instance nếu không có lý do.

## 25. Chẩn đoán các lỗi JSP/EL/taglib thường gặp

| Triệu chứng / log | Khả năng gây lỗi | Bước kiểm tra |
|---|---|---|
| `The absolute uri ... cannot be resolved` | Thiếu TLD/JSTL implementation, URI sai thế hệ, JAR bị skip scan | Kiểm tra WAR `WEB-INF/lib`, TLD và tldSkip |
| `ClassNotFoundException: javax.servlet.jsp...` | Taglib/handler cũ chạy trên container Jakarta | Chọn phiên bản Jakarta tương ứng và rebuild |
| `ClassNotFoundException: jakarta.servlet.jsp...` | Artifact Jakarta chạy trên Tomcat thế hệ javax hoặc JSP API thiếu | Kiểm tra nhánh Tomcat, runtime Java và dependency |
| `NoSuchMethodError` hoặc `ClassCastException` | API/JAR trùng hoặc phiên bản không tương thích | Xem dependency tree, WEB-INF/lib và classloader |
| `Unable to compile class for JSP` | JSP syntax sai, Java generated code lỗi, dependency thiếu | Đọc nguyên nhân gốc và line của JasperException |
| EL hiện trống dù object có dữ liệu | Scope sai, property thiếu getter hoặc Map key sai | Kiểm tra request attributes và tên property |
| JSP trực tiếp truy cập được dù phải qua Controller | Đặt JSP ngoài WEB-INF hoặc mapping quá rộng | Chuyển view vào WEB-INF và kiểm tra authorization |
| Lỗi encoding tiếng Việt | File encoding, pageEncoding, charset không nhất quán | Xác minh UTF-8 ở source và response |
| JSP lần đầu rất chậm | Jasper đang dịch/biên dịch hoặc taglib scan | Đo cold/warm request và log compile |
| Trang cũ sau redeploy | Request vào node cũ, Context chưa reload hoặc work cache có vấn đề | Kiểm tra build ID, proxy routing, deploy log |
| XSS khi in EL | In EL thô hoặc escape sai ngữ cảnh | Dùng contextual encoding và rà soát template |
| JSP taglib lỗi ở một node | WAR/dependency hoặc cấu hình JarScanner lệch giữa node | So sánh checksum và config từng instance |

Quy trình điều tra nên đi từ **URL/Context → Servlet/forward → JSP path → Jasper compile log → EL scope → TLD/tag handler → classloader/dependency**. Đừng vội nâng version JSTL khi lỗi thực chất là Controller chưa đặt request attribute, và cũng đừng sửa EL khi bản WAR thiếu taglib implementation.

## 26. Bài thực hành: xác minh JSP và taglib trên Tomcat

Một bài thực hành có kiểm soát trên staging:

1. Chọn nhánh Tomcat và Java runtime; xác minh ứng dụng dùng namespace `jakarta` hay `javax`.
2. Tạo WAR có Servlet `/products`, JSP `/WEB-INF/views/products.jsp` và dependency Tags đúng thế hệ.
3. Chạy build rồi dùng `jar tf` kiểm tra WAR có class Servlet, JSP và đúng JAR taglib.
4. Deploy WAR thành Context `/shop`, xem log Catalina/Jasper có lỗi compile hoặc TLD không.
5. Gọi endpoint `/shop/products`; xác nhận Servlet forward, JSP render danh sách đúng.
6. Đưa input chứa ký tự `<`, `>`, `&` hoặc dấu nháy vào tham số/request attribute để kiểm tra HTML escaping trong output text.
7. Đo request đầu tiên và những request tiếp theo, so sánh thời gian JSP compile.
8. Thử thay đổi/loại bỏ JAR taglib **chỉ trên môi trường test** để quan sát lỗi URI/TLD, sau đó phục hồi artifact chuẩn.
9. Thử mở trực tiếp `/shop/WEB-INF/views/products.jsp` và xác nhận tài nguyên không được phục vụ công khai.
10. Xem kết quả trên đúng node, không bỏ qua ảnh hưởng của cache/proxy.

Câu lệnh kiểm tra artifact và HTTP minh họa:

~~~bash
jar tf target/shop-web-1.0.0.war \
    | grep -E '(WEB-INF/views|WEB-INF/lib|ProductsServlet.class)'

curl -i http://127.0.0.1:8080/shop/products
curl -i http://127.0.0.1:8080/shop/WEB-INF/views/products.jsp
~~~

Các lệnh HTTP chỉ đúng khi context path thực sự là `/shop` và Connector đang lắng nghe cổng 8080. Nếu truy cập qua reverse proxy, phải dùng URL/Host phù hợp và so sánh với truy cập trực tiếp backend.

## 27. Checklist khi phát hành ứng dụng JSP lên production

**Đóng gói và tương thích**

- Chọn đúng Tomcat, Java, Servlet API, Pages/JSP API và EL API theo phiên bản.
- Xác nhận mọi tag handler/custom function dùng `javax` hoặc `jakarta` nhất quán.
- Đóng gói Jakarta Tags/JSTL API và implementation đúng thế hệ khi runtime cần.
- Không đóng gói lặp API/implementation JSP/EL do Tomcat đã cung cấp.
- Kiểm tra WAR cuối cùng, dependency bắc cầu, TLD và URI taglib.

**Thiết kế view và bảo mật**

- Giữ JSP chủ yếu để render dữ liệu; đưa nghiệp vụ về Servlet/Controller.
- Đặt JSP chỉ dùng nội bộ dưới WEB-INF.
- Ưu tiên EL và taglib thay scriptlet.
- Escape output đúng ngữ cảnh; không coi EL tự động an toàn XSS.
- Không để user upload JSP vào thư mục có thể thực thi.
- Không hiển thị stack trace, cookie, session ID hoặc secret trong JSP lỗi.

**Vận hành và hiệu năng**

- Kiểm tra JarScanner/TLD scan trước khi thêm skip list.
- Đo thời gian cold/warm JSP, log Jasper và lỗi translation/compile.
- Đảm bảo CATALINA_BASE/work, temp và thư mục deploy có quyền phù hợp.
- Kiểm thử mọi JSP quan trọng, đặc biệt những màn hình ít được truy cập.
- Dùng health/readiness, build identifier và rolling deployment khi chạy nhiều node.
- Theo dõi lỗi JSP sau mỗi lần đổi dependency hoặc nâng Tomcat.

## 28. Kết luận

JSP là một Servlet được Jasper sinh và chạy để tạo response; EL truy cập dữ liệu từ các scope, còn tag library đóng gói các cấu trúc trình bày thành phần tái sử dụng. Những lớp này liên quan chặt chẽ đến classloader, metadata/TLD scanning và dependency được đóng gói trong WAR.

Hai nguyên tắc quan trọng nhất là: **đúng vai trò** (Servlet xử lý logic, JSP hiển thị có escaping) và **đúng thế hệ dependency** (Tomcat, Servlet/JSP/EL, JSTL/Jakarta Tags, `javax`/`jakarta` cùng tương thích). Nếu kiểm soát WAR, TLD, URI taglib và quy trình Jasper compile, ứng dụng web Java chạy trên Tomcat sẽ ít gặp lỗi JSP sau deploy, giảm rủi ro bảo mật và có thời gian phản hồi ổn định hơn.
