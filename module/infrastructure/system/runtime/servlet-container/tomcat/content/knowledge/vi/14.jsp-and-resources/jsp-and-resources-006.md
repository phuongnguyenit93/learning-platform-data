# Welcome file, MIME type và ánh xạ trang lỗi

## 1. Mục tiêu bài học

Apache Tomcat không chỉ gọi Servlet để xử lý request. Khi chạy ứng dụng Java web, Tomcat còn xác định trang mở đầu cho URL thư mục, phục vụ CSS/JavaScript/ảnh với kiểu nội dung thích hợp và điều hướng nội bộ tới trang lỗi khi request thất bại. Ba cơ chế này liên quan trực tiếp đến DefaultServlet, JSP Servlet, Servlet mapping và cấu hình của từng web application.

Sau bài học, người học có thể:

- Giải thích cách Tomcat tìm welcome file khi client truy cập context root hoặc một thư mục.
- Cấu hình welcome-file-list trong WEB-INF/web.xml, phân biệt trang HTML/JSP với Servlet được ánh xạ.
- Hiểu DefaultServlet, JSP Servlet, Context path và thứ tự xử lý mapping ảnh hưởng đến tài nguyên tĩnh.
- Chỉ định MIME type cho phần mở rộng file và phân biệt MIME type với charset.
- Đặt Content-Type đúng cho response do Servlet/JSP tạo, tránh gửi nhầm HTML, JSON hoặc file nhị phân.
- Sử dụng error-page để xử lý lỗi HTTP theo status code hoặc theo exception type.
- Phân biệt sendError, setStatus, sendRedirect và RequestDispatcher.forward trong vòng đời xử lý lỗi.
- Lấy các request attribute chuẩn của ERROR dispatch mà không làm lộ thông tin nhạy cảm.
- Kiểm tra hành vi welcome file, MIME và trang lỗi bằng curl, log và một web application mẫu.
- Chẩn đoán các tình huống 404, 500, charset sai, browser chặn MIME và lỗi xảy ra sau khi response đã commit.

Trong ví dụ chính, ứng dụng được đóng gói thành catalog.war, triển khai tại context path /catalog trên Tomcat 10.1, dùng Jakarta Servlet 6.0. Tomcat 9 sử dụng namespace javax.servlet thay vì jakarta.servlet, và schema web.xml phải phù hợp với Servlet Specification tương ứng.

## 2. Ba cơ chế trong đường đi của HTTP request

Tomcat lựa chọn Host và Context trước khi áp dụng quy tắc xử lý tài nguyên bên trong web application. Sau khi Context được chọn, yêu cầu tới thư mục, file tĩnh, JSP hay Servlet có thể có các nhánh xử lý khác nhau.

~~~mermaid
flowchart TD
    A[Client gửi HTTP request] --> B[Connector phân tích HTTP]
    B --> C[Catalina chọn Host và Context]
    C --> D{Request tới đâu?}
    D -->|Thư mục hoặc context root| E[Kiểm tra welcome file]
    D -->|File tĩnh| F[DefaultServlet hoặc mapping phù hợp]
    D -->|JSP hoặc Servlet route| G[Servlet / JSP Servlet]
    E --> H[Chọn tài nguyên hoặc Servlet mapping]
    H --> F
    H --> G
    F --> I{Kết quả xử lý}
    G --> I
    I -->|Thành công| J[Response + Content-Type]
    I -->|Status lỗi hoặc exception| K[Error dispatch / trang lỗi]
    K --> L[Response lỗi với status thích hợp]
~~~

Sơ đồ là mô hình khái quát, không thay thế thuật toán Servlet mapping. Một Servlet hoặc Filter có thể xử lý request trước khi DefaultServlet được gọi; một endpoint API có thể tự tạo response và không cần JSP hay tài nguyên tĩnh.

| Cơ chế | Câu hỏi nó giải quyết | Nơi cấu hình thường gặp |
|---|---|---|
| Welcome file | Khi client gọi /catalog/ thì mở trang hay route nào? | WEB-INF/web.xml hoặc cấu hình web.xml kế thừa |
| MIME mapping | File .css, .svg, .webp hoặc .json được công bố với Content-Type gì? | WEB-INF/web.xml hoặc conf/web.xml của Tomcat |
| Error page | Nếu request thất bại với 404, 500 hoặc exception, render trang lỗi nào? | WEB-INF/web.xml; lỗi cấp Host/Connector có thể do cấu hình container khác xử lý |

## 3. Cấu trúc ứng dụng ví dụ

~~~text
catalog.war
├── index.html
├── assets/
│   ├── css/site.css
│   ├── js/app.js
│   ├── images/logo.svg
│   └── images/banner.webp
├── docs/
│   └── index.html
├── public/
│   └── sample.csv
└── WEB-INF/
    ├── web.xml
    ├── classes/
    │   └── com/example/catalog/StatusServlet.class
    └── views/
        ├── catalog.jsp
        └── errors/
            ├── not-found.jsp
            ├── server-error.jsp
            └── unexpected.jsp
~~~

Các file index.html và assets nằm trong web document root, nên có thể được client yêu cầu trực tiếp nếu không bị quy tắc bảo mật hoặc Servlet mapping khác chặn. Các JSP dưới WEB-INF/views chỉ dành cho truy cập nội bộ, chẳng hạn forward từ controller hoặc error dispatch.

Đối với file tài nguyên công khai, DefaultServlet thường là thành phần đọc file và phát response. Khi request cần thực thi JSP, JSP Servlet biên dịch hoặc thực thi JSP thành Servlet và ghi response tương ứng.

## 4. Welcome file là gì?

Welcome file là tên tài nguyên mà Servlet container thử dùng khi một URL yêu cầu thư mục hoặc context root, nhưng client không chỉ rõ tên trang cụ thể.

Giả sử có:

~~~text
catalog/
├── index.html
├── welcome.jsp
└── docs/
    └── index.html
~~~

Với cấu hình welcome-file-list phù hợp:

- GET /catalog/ có thể được phục vụ bởi /catalog/index.html.
- GET /catalog/docs/ có thể được phục vụ bởi /catalog/docs/index.html.
- GET /catalog/missing/ không tự sinh ra trang chào mừng nếu không có tài nguyên hoặc mapping phù hợp dưới thư mục đó.

Welcome file không phải một hệ thống định tuyến tổng quát cho tất cả URL. Nó là cơ chế lựa chọn tài nguyên mặc định tại một đường dẫn thư mục theo quy tắc của Servlet container.

### 4.1. Cấu hình welcome-file-list

Trong WEB-INF/web.xml:

~~~xml
<welcome-file-list>
    <welcome-file>index.html</welcome-file>
    <welcome-file>index.jsp</welcome-file>
    <welcome-file>home</welcome-file>
</welcome-file-list>
~~~

Tomcat thử các tên theo thứ tự khai báo và quy tắc khớp tài nguyên/mapping. Nếu index.html tồn tại, nó có thể được chọn trước index.jsp. Khi index.html không tồn tại, container có thể xét tên tiếp theo. Mục home có thể tương ứng với một Servlet mapping thích hợp, không bắt buộc là file vật lý.

Các mục welcome-file là tên tương đối với thư mục đang được yêu cầu:

- Viết index.html thay vì /index.html.
- Viết docs/start.html nếu muốn chỉ tới một đường dẫn con cố định từ vị trí áp dụng; lưu ý nó sẽ được ghép tương đối với từng URL thư mục đang xử lý.
- Đảm bảo chữ hoa/chữ thường khớp tên thật, đặc biệt khi chuyển từ Windows sang Linux.
- Không đặt một URL tuyệt đối có scheme hoặc hostname trong welcome-file-list.

Danh sách được khai báo ở cấp web application, không phải riêng một trang. Tomcat có cấu hình web.xml toàn cục với các mặc định, nhưng web.xml của ứng dụng có thể khai báo danh sách riêng để không phụ thuộc vào mặc định của bản cài Tomcat.

### 4.2. Welcome file có thể là Servlet

Giả sử ứng dụng có một Servlet điều khiển trang đầu:

~~~java
package com.example.catalog;

import jakarta.servlet.ServletException;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;

@WebServlet("/home")
public class HomeServlet extends HttpServlet {
    @Override
    protected void doGet(
            HttpServletRequest request,
            HttpServletResponse response
    ) throws ServletException, IOException {
        request.setAttribute("title", "Danh mục sản phẩm");
        request.getRequestDispatcher("/WEB-INF/views/catalog.jsp")
               .forward(request, response);
    }
}
~~~

WEB-INF/web.xml có thể chỉ định:

~~~xml
<welcome-file-list>
    <welcome-file>home</welcome-file>
</welcome-file-list>
~~~

Khi người dùng gọi /catalog/, container có thể dùng mapping /home như welcome target. Controller chạy trước, chuẩn bị dữ liệu và forward tới JSP nằm dưới WEB-INF. Cách tổ chức này hữu ích khi trang đầu cần kiểm tra session, phân quyền hoặc tải dữ liệu từ service.

Không cố đặt /WEB-INF/views/catalog.jsp thành URL công khai của welcome file. JSP dưới WEB-INF được bảo vệ khỏi request trực tiếp; hãy định tuyến qua controller rồi forward nội bộ nếu cần render view đó.

### 4.3. Dấu gạch chéo cuối URL

Thư mục thường được truy cập qua đường dẫn kết thúc bằng /. Ví dụ:

~~~text
http://localhost:8080/catalog/
http://localhost:8080/catalog/docs/
~~~

Một request tới /catalog có thể được Tomcat chuyển hướng đến /catalog/ để chuẩn hóa đường dẫn. Tương tự, việc chuyển hướng thêm / ở cuối đường dẫn thư mục tùy thuộc mapping và cách server xử lý resource.

Điều này quan trọng vì URL tương đối trong HTML được trình duyệt tính dựa trên URL hiện tại. Với đường dẫn kết thúc bằng /, tham chiếu css/site.css được hiểu khác với cùng tham chiếu tại /catalog không có dấu / cuối.

Khi tạo link trong JSP, ưu tiên ghép đường dẫn dựa trên context path thay vì dựa vào URL tương đối khó kiểm soát:

~~~jsp
<link rel="stylesheet"
      href="${pageContext.request.contextPath}/assets/css/site.css">
~~~

### 4.4. Không tìm thấy welcome file

Nếu danh sách welcome không khớp file hay Servlet mapping phù hợp, Tomcat có thể trả 404 hoặc thực hiện hành vi phục vụ thư mục theo DefaultServlet và cấu hình của ứng dụng.

Tomcat DefaultServlet có tham số listings, mặc định thường là false; điều này ngăn việc liệt kê tự động các file trong thư mục. Không bật directory listing trong production chỉ để tránh 404 cho một thư mục thiếu welcome file. Hãy tạo trang phù hợp hoặc route tường minh.

## 5. Thứ tự Servlet mapping và DefaultServlet

Việc một file có tồn tại trong WAR không đảm bảo DefaultServlet sẽ xử lý nó. Servlet container ưu tiên xác định mapping thích hợp.

Với các Servlet mapping, quy tắc khái quát gồm:

1. Exact match: ví dụ /health.
2. Path-prefix match dài nhất: ví dụ /api/*.
3. Extension mapping: ví dụ *.jsp.
4. Default mapping: ví dụ / thường do DefaultServlet nhận.

Ví dụ web.xml:

~~~xml
<servlet-mapping>
    <servlet-name>api</servlet-name>
    <url-pattern>/assets/*</url-pattern>
</servlet-mapping>
~~~

Nếu Servlet api thực sự được khai báo và mapping như trên, request /catalog/assets/css/site.css có thể đi vào Servlet api thay vì DefaultServlet. File CSS vẫn nằm trong WAR nhưng không được phục vụ như file tĩnh theo cách mong đợi.

Khi một welcome file không hoạt động, cần kiểm tra cả resource path, exact/path/extension mapping, các Filter và security constraint. Không chỉ kiểm tra rằng index.html đã tồn tại.

### 5.1. JSP Servlet và file JSP

Tomcat dùng Jasper làm JSP engine, thông thường có JSP Servlet xử lý các URL JSP theo mapping như *.jsp và *.jspx. JSP được chuyển thành Servlet, biên dịch và thực thi. Điều này khác với việc trả byte của file HTML.

Với file /index.jsp trong web root, URL /catalog/index.jsp có thể truy cập trực tiếp. Với /WEB-INF/views/catalog.jsp, client không thể gọi URL đó trực tiếp; ứng dụng có thể dùng RequestDispatcher.forward để render nội bộ.

Nếu cấu hình JSP Servlet bị xóa hoặc thay đổi sai, request tới JSP có thể trả 404, 500 hoặc bị xử lý không đúng. Không dùng DefaultServlet để phát file .jsp như tài nguyên tĩnh, vì như vậy có nguy cơ làm lộ mã JSP.

## 6. MIME type: nói cho client biết body là dữ liệu gì

MIME type, còn gọi là media type, thường xuất hiện trong HTTP response header Content-Type:

~~~http
HTTP/1.1 200 OK
Content-Type: text/css

body { color: #333; }
~~~

Browser và các HTTP client dựa vào Content-Type để quyết định cách giải thích response. Ví dụ:

| Loại tài nguyên | Media type điển hình |
|---|---|
| Trang HTML | text/html |
| CSS | text/css |
| JavaScript | text/javascript |
| JSON | application/json |
| SVG | image/svg+xml |
| WEBP | image/webp |
| PNG | image/png |
| CSV | text/csv |
| PDF | application/pdf |
| Byte stream không xác định | application/octet-stream |

Media type không phải phép chuyển đổi dữ liệu. Nếu file thật chứa HTML nhưng cấu hình trả application/json, Tomcat không tự chuyển HTML thành JSON. Một response có thể bị browser từ chối hoặc xử lý sai dù HTTP status là 200.

### 6.1. Cấu hình mime-mapping trong web.xml

Trong web.xml, ứng dụng có thể khai báo phần mở rộng và media type:

~~~xml
<mime-mapping>
    <extension>webp</extension>
    <mime-type>image/webp</mime-type>
</mime-mapping>
<mime-mapping>
    <extension>csv</extension>
    <mime-type>text/csv</mime-type>
</mime-mapping>
<mime-mapping>
    <extension>avif</extension>
    <mime-type>image/avif</mime-type>
</mime-mapping>
~~~

Các phần mở rộng được khai báo không có dấu chấm, ví dụ csv thay vì .csv. Quy tắc mapping hoạt động trên phần mở rộng tên tài nguyên; nó không kiểm tra chữ ký file để chứng minh nội dung bên trong đúng kiểu đã công bố.

Tomcat có sẵn nhiều mapping phổ biến trong conf/web.xml. Cấu hình riêng của ứng dụng giúp bổ sung hoặc ghi đè kiểu nội dung cần thiết. Với loại chưa có mapping, hành vi Content-Type mặc định phụ thuộc container và luồng xử lý; không dựa vào một fallback không được kiểm chứng trong ứng dụng.

### 6.2. ServletContext.getMimeType

Ứng dụng có thể hỏi media type đã cấu hình cho tên file:

~~~java
String mime = getServletContext().getMimeType("report.csv");
if (mime == null) {
    mime = "application/octet-stream";
}
~~~

Phương thức getMimeType dựa trên tên/path file và mapping MIME, không phải phân tích nội dung thật của file. Nó có thể trả null nếu không xác định được loại. Không dùng kết quả này để tin tưởng file do người dùng upload là an toàn.

### 6.3. Đặt Content-Type cho Servlet response

Một Servlet tự tạo JSON cần đặt Content-Type phù hợp:

~~~java
response.setCharacterEncoding("UTF-8");
response.setContentType("application/json");
response.getWriter().write("{\"status\":\"ok\"}");
~~~

Hoặc:

~~~java
response.setContentType("application/json;charset=UTF-8");
response.getWriter().write("{\"status\":\"ok\"}");
~~~

Chỉ đặt MIME mapping cho phần mở rộng .json không tự động làm response của Servlet trở thành application/json; Servlet phải tự thiết lập header nếu nó tạo body.

Response binary như PDF hoặc ZIP thường dùng getOutputStream, còn text/JSON/HTML thường dùng getWriter. Với response, không dùng getWriter và getOutputStream lẫn nhau trên cùng một response.

### 6.4. MIME type khác với charset

MIME type mô tả loại dữ liệu; charset mô tả cách giải mã byte thành ký tự đối với một số kiểu nội dung văn bản:

~~~http
Content-Type: text/html; charset=UTF-8
~~~

Ví dụ với JSP:

~~~jsp
<%@ page contentType="text/html;charset=UTF-8" pageEncoding="UTF-8" %>
<!doctype html>
<html lang="vi">
<head><meta charset="UTF-8"><title>Danh mục</title></head>
<body><h1>Chào mừng đến cửa hàng</h1></body>
</html>
~~~

Trong đó pageEncoding quyết định cách Jasper đọc mã nguồn JSP; charset trong contentType quyết định encoding của response gửi tới client. Cả hai nên thống nhất với file nguồn và response, đặc biệt khi có tiếng Việt.

Với Servlet, hãy đặt character encoding trước khi gọi getWriter hoặc trước khi response được commit. Sau thời điểm đó, việc thay đổi charset có thể không còn hiệu lực như kỳ vọng.

Không nhầm charset response với URIEncoding của Connector hoặc request.setCharacterEncoding. Đó là những cấu hình khác nhau, áp dụng cho đường dẫn request, dữ liệu request và dữ liệu response.

### 6.5. Tránh MIME sniffing khi phục vụ nội dung từ người dùng

Một số client có thể cố đoán media type theo nội dung. Điều này nguy hiểm nếu một file upload có chứa HTML/JavaScript nhưng server công bố kiểu dữ liệu không rõ ràng.

Với response do ứng dụng kiểm soát, có thể sử dụng:

~~~http
X-Content-Type-Options: nosniff
~~~

Header này giúp ngăn một số hành vi diễn giải kiểu nội dung không đúng với Content-Type. Tuy nhiên, nó không thay thế việc xác minh file upload, kiểm tra quyền truy cập và chọn Content-Disposition phù hợp cho nội dung tải xuống.

Với file do người dùng upload, nên lưu ngoài document root, dùng endpoint được bảo vệ để stream nội dung và đặt Content-Type theo dữ liệu đã xác minh. Nếu file không được phép mở trực tiếp trong trình duyệt, có thể sử dụng:

~~~http
Content-Type: application/octet-stream
Content-Disposition: attachment; filename="report.bin"
X-Content-Type-Options: nosniff
~~~

Khi tên file do người dùng cung cấp, phải xử lý ký tự đặc biệt và kiểm tra input trước khi tạo Content-Disposition; không nối trực tiếp chuỗi chưa được kiểm tra vào HTTP header.

## 7. Ánh xạ trang lỗi trong web.xml

Web application có thể khai báo trang xử lý lỗi bằng phần tử error-page. Có hai nhóm điều kiện:

- error-code: chọn trang dựa trên HTTP status, ví dụ 404 hoặc 500.
- exception-type: chọn trang khi một ngoại lệ không được ứng dụng xử lý lan tới servlet container.

Ví dụ:

~~~xml
<error-page>
    <error-code>404</error-code>
    <location>/WEB-INF/views/errors/not-found.jsp</location>
</error-page>

<error-page>
    <error-code>500</error-code>
    <location>/WEB-INF/views/errors/server-error.jsp</location>
</error-page>

<error-page>
    <exception-type>java.lang.Exception</exception-type>
    <location>/WEB-INF/views/errors/unexpected.jsp</location>
</error-page>
~~~

Location là virtual path bên trong cùng web application và bắt đầu bằng /. Nó không phải đường dẫn filesystem như CATALINA_BASE/webapps/catalog/WEB-INF/... và không phải URL tuyệt đối sang website khác.

Các JSP lỗi đặt dưới WEB-INF có lợi vì client không thể truy cập trực tiếp. Container vẫn có thể dispatch nội bộ tới JSP khi lỗi phát sinh.

### 7.1. Error dispatch không phải HTTP redirect

Khi lỗi phù hợp với error-page và response còn có thể thay đổi, Tomcat thực hiện một dạng request dispatch nội bộ tới location đã cấu hình.

~~~mermaid
flowchart TD
    A[GET /catalog/item/999] --> B[Servlet xử lý]
    B --> C{Kết quả}
    C -->|200| D[Response bình thường]
    C -->|sendError 404| E[Container tìm error-page 404]
    C -->|Exception chưa được xử lý| F[Container tìm exception mapping]
    E --> G[ERROR dispatch nội bộ]
    F --> G
    G --> H[Render JSP dưới WEB-INF]
    H --> I[Trả response lỗi cho client]
~~~

Trình duyệt tiếp tục thấy URL ban đầu, ví dụ /catalog/item/999, chứ không tự đổi thành /catalog/WEB-INF/views/errors/not-found.jsp. HTTP status của lỗi cần được giữ thích hợp; việc có trang HTML đẹp không được biến 404 thành 200.

Điều này khác với sendRedirect, vốn yêu cầu browser thực hiện một HTTP request mới và thông thường dùng status thuộc nhóm 3xx.

### 7.2. Thứ tự và phạm vi áp dụng

Khi có exception chưa được xử lý, container tìm error page phù hợp với kiểu exception theo quy tắc Servlet Specification, bao gồm các kiểu kế thừa phù hợp. Các mapping error-code xử lý lỗi dựa vào status. Hành vi chi tiết khi vừa có exception mapping vừa có status mapping phải được kiểm thử trên phiên bản Servlet/Tomcat đang chạy.

Ví dụ một IllegalArgumentException không được catch có thể đi tới mapping exception-type java.lang.Exception. Một request gọi sendError(404) sẽ tìm mapping error-code 404. Nếu ứng dụng chưa cấu hình mapping tương ứng, Tomcat có thể sử dụng error response mặc định của container.

Error-page ở WEB-INF/web.xml thuộc phạm vi Context đó. Nó không nhất thiết xử lý mọi lỗi của reverse proxy, Connector hoặc Host, chẳng hạn request không tìm thấy Host/Context, HTTP request line không hợp lệ trước khi chọn ứng dụng, hoặc TLS handshake chưa hoàn tất.

### 7.3. sendError và setStatus khác nhau

Để báo một HTTP lỗi và cho phép cơ chế error-page xử lý, Servlet thường gọi sendError:

~~~java
response.sendError(
        HttpServletResponse.SC_NOT_FOUND,
        "Resource not found");
return;
~~~

sendError đặt trạng thái lỗi và kích hoạt cơ chế lỗi của container nếu điều kiện cho phép. Không tiếp tục ghi response sau sendError.

Ngược lại:

~~~java
response.setStatus(HttpServletResponse.SC_NOT_FOUND);
response.setContentType("application/json;charset=UTF-8");
response.getWriter().write("{\"error\":\"not_found\"}");
~~~

setStatus chỉ đặt status; nó không tự động yêu cầu container dùng error-page như sendError. Đây là cách hợp lệ để API tự tạo response JSON có status 404.

| Thao tác | Ý nghĩa | Có tự gọi error-page không? |
|---|---|---|
| sendError(404) | Báo lỗi HTTP cho container | Có thể kích hoạt error-page 404 nếu response chưa commit |
| setStatus(404) | Đặt status của response hiện tại | Không tự động kích hoạt error-page |
| sendRedirect("/path") | Yêu cầu client chuyển sang URL khác | Không; tạo redirect response |
| RequestDispatcher.forward | Dispatch nội bộ tới tài nguyên khác | Không mặc nhiên là error dispatch |
| Exception chưa được xử lý | Đẩy lỗi lên container | Container có thể tìm exception-type hoặc trang lỗi chung |

Không gọi sendError sau khi đã gửi body và commit response. Khi response đã commit, container không thể thay thế status/header bằng trang lỗi như lúc chưa gửi dữ liệu.

### 7.4. Ví dụ Servlet tạo lỗi có kiểm soát

~~~java
package com.example.catalog;

import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;

@WebServlet("/demo/missing")
public class MissingItemServlet extends HttpServlet {
    @Override
    protected void doGet(
            HttpServletRequest request,
            HttpServletResponse response
    ) throws IOException {
        response.sendError(HttpServletResponse.SC_NOT_FOUND);
    }
}
~~~

Với error-page 404 đã khai báo, GET /catalog/demo/missing sẽ có cơ hội được render qua /WEB-INF/views/errors/not-found.jsp. Nếu không có trang lỗi tùy chỉnh, Tomcat dùng hành vi lỗi mặc định của nó.

Ví dụ JSP lỗi đơn giản, tránh phản chiếu dữ liệu chưa kiểm tra từ request:

~~~jsp
<%@ page contentType="text/html;charset=UTF-8" pageEncoding="UTF-8" %>
<!doctype html>
<html lang="vi">
<head>
    <meta charset="UTF-8">
    <title>Không tìm thấy trang</title>
</head>
<body>
    <h1>404 - Không tìm thấy nội dung</h1>
    <p>Địa chỉ được yêu cầu không tồn tại hoặc đã thay đổi.</p>
    <a href="${pageContext.request.contextPath}/">Về trang chủ</a>
</body>
</html>
~~~

Trang JSP trả nội dung HTML, nhưng status cuối cùng của response vẫn là 404 do cơ chế dispatch lỗi. Nếu cần khẳng định điều này, phải kiểm tra header của response thực tế bằng curl.

## 8. Request attributes trong ERROR dispatch

Servlet Specification cung cấp các request attributes giúp error target biết nguyên nhân, status và request gốc. Với Jakarta Servlet, tên attribute có dạng jakarta.servlet.error.*.

| Attribute | Nội dung |
|---|---|
| jakarta.servlet.error.status_code | HTTP status code, thường là Integer |
| jakarta.servlet.error.request_uri | URI của request ban đầu phát sinh lỗi |
| jakarta.servlet.error.exception | Đối tượng Throwable nếu có |
| jakarta.servlet.error.exception_type | Kiểu exception liên quan nếu có |
| jakarta.servlet.error.message | Thông điệp lỗi nếu có |
| jakarta.servlet.error.servlet_name | Tên Servlet liên quan tới lỗi nếu xác định được |

Không phải mọi thuộc tính đều có ở mọi trường hợp. Với sendError(404), có thể không có exception object. Với exception phát sinh lúc xử lý request, exception, status và message có thể được container điền theo quy tắc xử lý lỗi.

### 8.1. Đọc lỗi bằng RequestDispatcher constants

Nên dùng hằng số của Servlet API thay vì hardcode tên attribute:

~~~java
import jakarta.servlet.RequestDispatcher;
import jakarta.servlet.http.HttpServletRequest;

Object status = request.getAttribute(
        RequestDispatcher.ERROR_STATUS_CODE);
Object originalUri = request.getAttribute(
        RequestDispatcher.ERROR_REQUEST_URI);
Throwable cause = (Throwable) request.getAttribute(
        RequestDispatcher.ERROR_EXCEPTION);
~~~

Trong Tomcat 9, API và tên attribute chuẩn dùng namespace javax.servlet thay cho jakarta.servlet. Nếu code đang chạy trên Tomcat 10.1/11, dùng dependency và namespace Jakarta phù hợp.

### 8.2. Phân biệt ERROR dispatch và REQUEST dispatch

Một Filter chỉ được ánh xạ cho DispatcherType.REQUEST không nhất thiết chạy lại khi container dispatch lỗi với DispatcherType.ERROR.

Nếu một Filter thực sự cần áp dụng với lỗi, có thể cấu hình dispatcher:

~~~xml
<filter-mapping>
    <filter-name>securityHeaders</filter-name>
    <url-pattern>/*</url-pattern>
    <dispatcher>REQUEST</dispatcher>
    <dispatcher>ERROR</dispatcher>
</filter-mapping>
~~~

Ví dụ chỉ minh họa filter-mapping; ứng dụng còn phải khai báo filter tên securityHeaders ở phần filter tương ứng. Thứ tự và loại dispatcher cần được thiết kế rõ nếu Filter có tác dụng thay đổi authentication, tracing, charset hoặc HTTP headers.

Không giả định một Filter thông thường tự chạy ở cả forward, include, async và error dispatch. Các dispatcher type này có ý nghĩa khác nhau; cần cấu hình đúng loại mà nghiệp vụ yêu cầu.

### 8.3. Tránh lộ stack trace và nội dung request

Trang lỗi production không nên hiển thị:

- Exception stack trace, tên class và package nội bộ.
- File path trên server, phiên bản thư viện hoặc cấu trúc hệ thống.
- SQL query, database credentials hoặc giá trị cấu hình.
- Session ID, access token, cookie hay dữ liệu cá nhân.
- URI hoặc error message chưa được escape trực tiếp vào HTML.

Trang lỗi nên cung cấp thông báo ngắn, an toàn, hướng dẫn tiếp tục thao tác và một mã tương quan (correlation ID) nếu hệ thống có cơ chế tracing. Log chi tiết ở phía server để vận hành tìm nguyên nhân. Nếu hiển thị request URI, phải HTML-escape để tránh reflected XSS.

## 9. Ví dụ web.xml hoàn chỉnh

Giả sử WAR catalog.war chạy trên Tomcat 10.1. Dưới đây là một deployment descriptor kết hợp welcome file, MIME mapping và trang lỗi:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<web-app xmlns="https://jakarta.ee/xml/ns/jakartaee"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="
           https://jakarta.ee/xml/ns/jakartaee
           https://jakarta.ee/xml/ns/jakartaee/web-app_6_0.xsd"
         version="6.0">

    <display-name>Catalog Web Application</display-name>

    <welcome-file-list>
        <welcome-file>index.html</welcome-file>
        <welcome-file>index.jsp</welcome-file>
        <welcome-file>home</welcome-file>
    </welcome-file-list>

    <mime-mapping>
        <extension>webp</extension>
        <mime-type>image/webp</mime-type>
    </mime-mapping>

    <mime-mapping>
        <extension>csv</extension>
        <mime-type>text/csv</mime-type>
    </mime-mapping>

    <error-page>
        <error-code>404</error-code>
        <location>/WEB-INF/views/errors/not-found.jsp</location>
    </error-page>

    <error-page>
        <error-code>500</error-code>
        <location>/WEB-INF/views/errors/server-error.jsp</location>
    </error-page>

    <error-page>
        <exception-type>java.lang.Exception</exception-type>
        <location>/WEB-INF/views/errors/unexpected.jsp</location>
    </error-page>
</web-app>
~~~

Cần có các file tương ứng trong WAR. Nếu trang lỗi JSP chưa được đóng gói, error dispatch có thể tiếp tục lỗi hoặc trả response mặc định. Khi dùng annotation để khai báo Servlet, không nhất thiết phải thêm servlet-mapping vào ví dụ trên, nhưng phải đảm bảo quá trình scan annotation không bị vô hiệu hóa ngoài ý muốn.

### 9.1. Kịch bản A: mở URL thư mục

Giả sử có index.html ở root WAR và docs/index.html:

~~~text
GET /catalog/        -> /index.html
GET /catalog/docs/   -> /docs/index.html
~~~

Kết quả chính xác chịu ảnh hưởng bởi mapping, quyền truy cập và sự hiện diện của file. Đây là kết quả mong đợi khi DefaultServlet và welcome-file-list hoạt động bình thường.

### 9.2. Kịch bản B: tải tài nguyên có MIME mapping

Giả sử có assets/images/banner.webp, response hợp lệ có thể là:

~~~http
HTTP/1.1 200 OK
Content-Type: image/webp
~~~

Nếu cùng file được trả với text/html, trình duyệt có thể không hiển thị đúng hình. Kiểm tra tên file, MIME mapping và lớp proxy có thể ghi đè header.

### 9.3. Kịch bản C: yêu cầu đường dẫn không tồn tại

~~~text
GET /catalog/item/khong-ton-tai
    -> Servlet/DefaultServlet tạo 404
    -> Error dispatch tới /WEB-INF/views/errors/not-found.jsp
    -> Client nhận HTTP 404 cùng HTML thông báo
~~~

Lưu ý: nếu ứng dụng hoặc framework tự tạo HTML/JSON response với setStatus(404) thay vì sendError, cơ chế error-page của Tomcat không bắt buộc chạy.

### 9.4. Kịch bản D: exception chưa được xử lý

Một Servlet phát sinh exception không được catch, response chưa commit, Tomcat tìm mapping exception-type phù hợp. Với ví dụ trên, mapping java.lang.Exception có thể render unexpected.jsp. Điều này khác với một Servlet tự bắt exception rồi trả JSON 500; trong trường hợp đã bắt và ghi response, container không tự dispatch lại tới JSP.

## 10. Những giới hạn khi dùng error-page

### 10.1. Response đã commit

Trong Servlet, header và status chỉ có thể thay đổi trước khi response đã commit. Response có thể commit khi buffer đầy, flushBuffer được gọi hoặc dữ liệu bắt đầu được gửi theo cơ chế container.

Ví dụ không nên làm:

~~~java
response.setContentType("text/plain;charset=UTF-8");
response.getWriter().write("Partial output...");
response.flushBuffer();
response.sendError(500);
~~~

Sau flushBuffer, response đã commit; sendError sẽ không thể thay thế status/response bình thường và có thể gây IllegalStateException. Vì vậy, hãy kiểm tra điều kiện lỗi quan trọng trước khi stream dữ liệu lớn, hoặc thiết kế giao thức xử lý lỗi trong luồng đang truyền.

### 10.2. Lỗi trong chính trang lỗi

Nếu not-found.jsp tham chiếu một CSS/JS không tồn tại, trang lỗi vẫn có thể render nhưng giao diện thiếu tài nguyên. Nghiêm trọng hơn, nếu JSP lỗi có exception do gọi database hoặc truy cập session không hợp lệ, ứng dụng có thể lặp lỗi hoặc rơi về error response của container.

Giữ trang lỗi đơn giản:

- Không phụ thuộc database, session hay service bên ngoài để render nội dung cơ bản.
- Dùng HTML/JSP tối giản, có thể inline một ít CSS khi cần.
- Hạn chế EL truy cập đối tượng phức tạp có thể tạo exception.
- Đảm bảo đường dẫn tài nguyên công khai được tính từ context path.
- Kiểm thử trang lỗi ngay cả khi ứng dụng mất kết nối database.

### 10.3. Lỗi tại proxy, Connector và ngoài Context

Nếu Nginx hoặc load balancer trả 502/503 trước khi request đến Tomcat, error-page trong WAR không xử lý được response đó. Tương tự, nếu Tomcat không xác định được Context phù hợp hoặc request bị từ chối trước giai đoạn ứng dụng, cấu hình web.xml của ứng dụng có thể không được áp dụng.

Tomcat có ErrorReportValve để kiểm soát error report ở cấp container/Host. Cơ chế này khác với error-page của từng web application. Không coi việc cấu hình 404.jsp trong catalog.war là cách thay đổi mọi trang lỗi của toàn server.

### 10.4. Lỗi của REST API không nhất thiết là HTML

Error-page JSP phù hợp cho giao diện browser. Với REST API, client có thể mong đợi application/json hoặc application/problem+json ngay cả khi status là 404 hay 500.

Trong trường hợp đó, nên thiết kế exception handling ở tầng API/framework để trả error representation phù hợp. Ví dụ controller có thể dùng setStatus(404), Content-Type application/json và một body JSON nhất quán; không bắt buộc chuyển lỗi API vào JSP toàn cục.

Nếu một ứng dụng có cả giao diện HTML và REST API, cần thiết kế rõ hành vi theo route, Accept header và kiểu lỗi. Tránh một error-page HTML mặc định làm client JSON parse thất bại.

## 11. Quy trình smoke test bằng curl

Giả sử Tomcat đang chạy ở localhost:8080, ứng dụng catalog.war đã deploy thành /catalog và WAR chứa các file trong ví dụ.

### 11.1. Welcome file

~~~sh
curl -i http://localhost:8080/catalog/
curl -i http://localhost:8080/catalog/docs/
~~~

Kết quả mong đợi: response 200 cùng nội dung index.html hoặc tài nguyên welcome được cấu hình. Nếu request bị redirect thêm dấu /, dùng curl -i -L để theo dõi các bước redirect.

~~~sh
curl -i -L http://localhost:8080/catalog
~~~

Không chỉ kiểm tra status; hãy kiểm tra nội dung trả về thực sự là trang mong đợi.

### 11.2. MIME type

~~~sh
curl -I http://localhost:8080/catalog/assets/css/site.css
curl -I http://localhost:8080/catalog/assets/js/app.js
curl -I http://localhost:8080/catalog/assets/images/banner.webp
curl -I http://localhost:8080/catalog/public/sample.csv
~~~

Kiểm tra Content-Type. Với CSS cần text/css; WEBP cần image/webp; CSV theo mapping ví dụ là text/csv. Response của Servlet sinh động vẫn phải được kiểm tra riêng vì không tự phụ thuộc mime-mapping theo extension.

Để kiểm tra nội dung và header đồng thời:

~~~sh
curl -i http://localhost:8080/catalog/assets/css/site.css
~~~

### 11.3. Error-page 404

~~~sh
curl -i http://localhost:8080/catalog/khong-co-trang-nay
curl -i http://localhost:8080/catalog/demo/missing
~~~

Kết quả mong đợi: HTTP status 404, body là trang lỗi tùy chỉnh nếu request đi qua Context catalog và mapping 404 được áp dụng.

### 11.4. Error-page 500

Tạo một endpoint kiểm thử trong môi trường staging có thể chủ động phát sinh exception chưa được xử lý hoặc gọi sendError(500), rồi kiểm tra:

~~~sh
curl -i http://localhost:8080/catalog/demo/fail
~~~

Kết quả mong đợi: status 500, trang lỗi được render, không có stack trace hoặc secret trong HTML. Không công khai endpoint cố ý gây lỗi trên production.

### 11.5. Kiểm tra file nội bộ WEB-INF

~~~sh
curl -i http://localhost:8080/catalog/WEB-INF/web.xml
curl -i http://localhost:8080/catalog/WEB-INF/views/errors/not-found.jsp
~~~

Client không được nhận nội dung file WEB-INF. Thông thường Tomcat trả 404; nếu ứng dụng có trang lỗi 404 tùy chỉnh, response có thể hiển thị giao diện lỗi nhưng tuyệt đối không được lộ source XML hoặc JSP.

## 12. Troubleshooting theo triệu chứng

| Triệu chứng | Nguyên nhân cần xem xét | Hướng xử lý |
|---|---|---|
| /catalog/ trả 404 | Không có welcome file, mapping không khớp hoặc Context chưa deploy | Kiểm tra tên WAR/context path, log deploy, welcome-file-list và file trong WAR |
| /catalog/index.html chạy nhưng /catalog/ không chạy | Welcome file thiếu/sai tên hoặc servlet mapping đặc biệt | Kiểm tra web.xml có được nạp, lỗi schema và danh sách welcome |
| /docs/ chạy trên Windows nhưng 404 trên Linux | Khác biệt chữ hoa/chữ thường của filename/path | So sánh tên trong WAR và tên welcome-file chính xác |
| Truy cập thư mục xuất hiện danh sách file | DefaultServlet directory listings được bật | Tắt listings trong production và dùng welcome page hoặc route rõ ràng |
| CSS URL trả 200 nhưng không áp dụng style | Content-Type không phải text/css hoặc body trả HTML | Kiểm tra MIME mapping, Servlet mapping và error-page trả HTML |
| Browser chặn JavaScript vì MIME | JS file được trả text/html hoặc một kiểu không phù hợp | Kiểm tra status/body, Content-Type và X-Content-Type-Options |
| Trang JSP sai dấu tiếng Việt | Page encoding, source file encoding hoặc response charset không khớp | Cấu hình pageEncoding và contentType UTF-8, kiểm tra file nguồn |
| File WEBP không hiển thị | MIME mapping thiếu/sai hoặc file không đúng định dạng | Kiểm tra Content-Type, extension và nội dung thật |
| getMimeType trả null | Extension chưa được map | Bổ sung mime-mapping hoặc chọn loại mặc định phù hợp tại ứng dụng |
| Lỗi 404 vẫn dùng giao diện mặc định | error-page không được nạp hoặc lỗi xảy ra ngoài Context | Kiểm tra WEB-INF/web.xml, log deploy và proxy/Host |
| Servlet đặt status 404 nhưng không hiện JSP lỗi | Gọi setStatus thay vì sendError | Quyết định app tự trả body hay để container xử lý qua sendError |
| Exception không vào unexpected.jsp | Mapping exception không khớp, exception đã catch hoặc response đã commit | Kiểm tra cause chain, log, error-page và thời điểm ghi body |
| Lỗi 500 dẫn tới một lỗi JSP khác | Error page phụ thuộc DB/session, thiếu JSP/taglib hoặc sai EL | Dùng trang lỗi tối giản, không phụ thuộc hệ thống đang lỗi |
| JSON client nhận HTML 404 | Error-page HTML áp dụng cho route API | Tạo error handling JSON riêng tại API |
| File dưới WEB-INF bị tải trực tiếp | Cấu hình phát tài nguyên không an toàn hoặc endpoint tùy chỉnh đọc file | Rà soát DefaultServlet, mapping, path traversal và quyền truy cập |
| Header trả 200 cho trang lỗi | Servlet ghi HTML rồi không đặt status phù hợp, hoặc redirect sai | Dùng status phù hợp, kiểm tra bằng curl -i |

Khi xử lý sự cố, ghi lại request URL, Host, context path, request method, status, Content-Type, web.xml đã deploy, Servlet mapping và log Catalina. Không ghi nguyên body chứa dữ liệu nhạy cảm vào log để điều tra một lỗi định tuyến đơn giản.

## 13. Các lưu ý khi triển khai production

### 13.1. Phân biệt cấu hình cấp container và cấp ứng dụng

Tomcat có conf/web.xml làm default web configuration, bao gồm DefaultServlet, JSP Servlet và một số mapping MIME/welcome thông dụng. Mỗi WAR có thể khai báo WEB-INF/web.xml riêng để cấu hình theo ứng dụng.

Việc sửa conf/web.xml ảnh hưởng nhiều ứng dụng chạy trên cùng instance. Do đó, các quy tắc welcome, MIME và error page mang tính nghiệp vụ nên ưu tiên đặt trong WAR. Chỉ điều chỉnh default toàn cục khi có chính sách vận hành chung và đã đánh giá tác động đến tất cả Context.

### 13.2. MIME và cache

Static resource thường có thể được cache, còn trang lỗi hoặc response có dữ liệu riêng cần chính sách cache phù hợp. MIME mapping không tự quyết định Cache-Control, ETag hay thời hạn cache.

Nếu dùng CDN hoặc reverse proxy, hãy kiểm tra response header từ phía client ngoài cùng, không chỉ response trực tiếp từ Tomcat. Proxy có thể thay đổi Content-Type, Cache-Control, error page hoặc HTTP status.

### 13.3. Không biến error-page thành kênh phát tán lỗi

Trang lỗi có thể bị kích hoạt bởi input tùy ý của client. Không đưa exception message hay stack trace vào HTML rồi tin rằng chúng an toàn. Những chuỗi chứa ký tự HTML đặc biệt cần được escape nếu thật sự cần hiển thị.

Ngoài ra, error-page không phải lớp authorization. Một request không được phép nên nhận status thích hợp như 401/403 và chỉ hiển thị thông báo tổng quát; không tiết lộ sự tồn tại của tài nguyên riêng tư hoặc thông tin tài khoản khác.

### 13.4. Hợp nhất quy ước URL với proxy

Nếu reverse proxy gắn prefix hoặc bỏ prefix trước khi chuyển tới Tomcat, đường dẫn URL bên ngoài có thể khác context path mà Servlet thấy. Khi cấu hình link tới CSS, JS và trang chủ trong JSP lỗi, cần kiểm tra external URL thực tế và các forwarded headers đáng tin cậy.

Không tự lấy header X-Forwarded-* từ Internet để xây URL bảo mật nếu proxy chưa lọc và xác thực header đó. Cấu hình proxy mapping cần đồng bộ với Tomcat RemoteIpValve/ForwardedHeader strategy của framework khi sử dụng.

## 14. Checklist trước khi phát hành

1. WAR có WEB-INF/web.xml hợp lệ và phù hợp phiên bản Servlet của Tomcat.
2. Welcome-file-list được khai báo theo thứ tự mong muốn; file hoặc Servlet mapping thực sự tồn tại.
3. Đường dẫn trong welcome-file không có leading slash hoặc URL tuyệt đối.
4. Trang đầu hoạt động với cả /context/ và đường dẫn thư mục con nếu cần.
5. DefaultServlet không bị API mapping chiếm nhầm URL tài nguyên tĩnh.
6. MIME mapping có các extension ứng dụng sử dụng, như webp, svg, csv hoặc font.
7. Servlet tự tạo JSON/HTML/binary đặt Content-Type đúng; text có charset phù hợp.
8. JSP thống nhất pageEncoding và response charset UTF-8.
9. Cấu hình error-page cho các lỗi browser quan trọng; status không bị đổi thành 200.
10. Error JSP nằm dưới WEB-INF và không phụ thuộc database hay service ngoài.
11. REST API trả error representation tương thích với client, không vô tình nhận HTML từ trang lỗi.
12. Response không bị commit trước khi gọi sendError hoặc xử lý exception.
13. Kiểm tra status, Content-Type và body bằng curl; kiểm tra header thực tế qua proxy nếu có.
14. Chặn truy cập trực tiếp tới WEB-INF; tắt directory listing không cần thiết.
15. Không lộ stack trace, file path, token hoặc dữ liệu cá nhân trên trang lỗi.
16. Có log và correlation ID đủ để vận hành truy vết lỗi mà không tiết lộ dữ liệu ra client.

## 15. Kết luận

Welcome file, MIME type và error-page đều nằm ở ranh giới giữa cấu hình Servlet và hành vi HTTP của Tomcat. Welcome-file-list xác định tài nguyên được thử khi URL trỏ tới thư mục; DefaultServlet và JSP Servlet xử lý tài nguyên theo mapping; MIME mapping giúp client hiểu body được gửi; error-page chuyển lỗi vào trang hoặc Servlet nội bộ khi response vẫn có thể được xử lý.

Điểm quan trọng nhất là phân biệt **có file** với **được mapping tới file**, phân biệt **MIME type** với **character encoding**, và phân biệt **sendError** với **setStatus**. Khi thiết kế trang lỗi, giữ status chính xác, dùng ERROR dispatch có kiểm soát, hạn chế phụ thuộc vào những thành phần có thể đang gặp sự cố và không công khai dữ liệu nội bộ.

Một web application đóng gói WAR đúng chuẩn nên có welcome page rõ ràng, media type đúng cho static resource, JSP dùng UTF-8 và cơ chế xử lý lỗi nhất quán giữa trình duyệt, API, Tomcat và reverse proxy. Hãy xác minh bằng request thực trước khi triển khai production.

## 16. Tài liệu tham khảo chính thức

- Apache Tomcat 10.1 - Default Servlet Reference: https://tomcat.apache.org/tomcat-10.1-doc/default-servlet.html
- Apache Tomcat 10.1 - Application Developer's Guide, Deployment: https://tomcat.apache.org/tomcat-10.1-doc/appdev/deployment.html
- Apache Tomcat 10.1 - The Context Container: https://tomcat.apache.org/tomcat-10.1-doc/config/context.html
- Apache Tomcat 10.1 - The Host Container: https://tomcat.apache.org/tomcat-10.1-doc/config/host.html
- Apache Tomcat 10.1 - Error Report Valve: https://tomcat.apache.org/tomcat-10.1-doc/config/valve.html
- Jakarta Servlet 6.0 Specification: https://jakarta.ee/specifications/servlet/6.0/
- Jakarta Servlet 6.0 - RequestDispatcher API: https://jakarta.ee/specifications/servlet/6.0/apidocs/jakarta.servlet/jakarta/servlet/RequestDispatcher.html
- Jakarta Servlet 6.0 - HttpServletResponse API: https://jakarta.ee/specifications/servlet/6.0/apidocs/jakarta.servlet/jakarta/servlet/http/HttpServletResponse.html
- Jakarta Server Pages 3.1 Specification: https://jakarta.ee/specifications/pages/3.1/
- RFC 9110 - HTTP Semantics: https://www.rfc-editor.org/rfc/rfc9110
- RFC 9239 - Updates to ECMAScript Media Types: https://www.rfc-editor.org/rfc/rfc9239
