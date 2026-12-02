# Biên dịch JSP, bộ nhớ đệm và thư mục work

Trong Apache Tomcat, JSP (JavaServer Pages, trên nền Jakarta Pages ở các phiên bản mới) là công nghệ tạo HTML và nội dung động trên server. Một trang `.jsp` không được gửi nguyên mã nguồn tới trình duyệt: **Jasper**, bộ máy JSP của Tomcat, dịch trang thành một Servlet Java, biên dịch mã đó thành bytecode rồi thực thi Servlet để tạo HTTP response. Những file trung gian thường xuất hiện ở thư mục `work` của Tomcat.

Cơ chế này giải thích vì sao request đầu tiên có thể chậm, vì sao trang JSP đôi khi không cập nhật sau khi sửa, và vì sao lỗi quyền ghi vào `work` có thể khiến một ứng dụng WAR vẫn deploy được nhưng endpoint JSP lại lỗi. Để vận hành ổn định, cần phân biệt ba nhóm: **mã JSP đã biên dịch**, **cache tài nguyên trong container** và **cache HTTP ở browser/reverse proxy/CDN**.

## 1. JSP khác HTML tĩnh và Servlet viết tay thế nào?

HTML tĩnh được Tomcat phục vụ như tài nguyên. JSP có bước dịch/biên dịch thành Servlet trước khi chạy, còn Servlet viết tay đã được biên dịch từ source Java thành class trong quá trình build.

| Thành phần | Định dạng khi đóng gói | Điều Tomcat làm khi nhận request |
|---|---|---|
| HTML/CSS/JS tĩnh | File nằm trong WAR/exploded directory | Đọc/phục vụ tài nguyên và áp dụng HTTP caching phù hợp |
| JSP/JSPX | File `.jsp`/`.jspx` | Jasper dịch, biên dịch hoặc tái sử dụng Servlet JSP, sau đó chạy logic render |
| Servlet Java | Class trong `WEB-INF/classes` hoặc JAR | Container nạp Servlet, gọi `service`/`doGet`/`doPost` |
| JSP tag file | File tag trong vị trí được hỗ trợ | Jasper xử lý/biên dịch phần tag tương ứng |
| JSP có EL và tag library | JSP cùng các thư viện/tài nguyên cần thiết | Đánh giá biểu thức và thực thi tag trong lúc render |

Ví dụ trang `status.jsp`:

~~~jsp
<%@ page contentType="text/html; charset=UTF-8"
         pageEncoding="UTF-8" %>
<!DOCTYPE html>
<html lang="vi">
<head><meta charset="UTF-8"><title>Trạng thái</title></head>
<body>
    <h1>Ứng dụng đang hoạt động</h1>
    <p>Trang này được render trên Tomcat.</p>
</body>
</html>
~~~

Câu lệnh JSP directive khai báo encoding và kiểu nội dung. HTML được đưa vào response. Với trang dùng dữ liệu request, Jasper vẫn chạy phần render ở mỗi request cần xử lý; **compile một lần không có nghĩa HTML đã được tạo một lần để dùng cho mọi user**.

## 2. Jasper, JspServlet và luồng HTTP

Jasper của Tomcat cung cấp `org.apache.jasper.servlet.JspServlet`. Cấu hình mặc định thường có mapping cho `*.jsp` và `*.jspx`; ứng dụng có thể điều chỉnh mapping qua deployment descriptor phù hợp.

~~~mermaid
flowchart TD
    A[Client gửi HTTP request] --> B[Connector / Coyote nhận và parse HTTP]
    B --> C[Mapper chọn Host, Context, Wrapper]
    C --> D[JspServlet / Jasper]
    D --> E{JSP compiled class hợp lệ?}
    E -- Chưa có hoặc cần compile lại --> F[Đọc JSP, directive, tag và include]
    F --> G[Dịch JSP thành mã Servlet Java]
    G --> H[Biên dịch thành bytecode]
    H --> I[Lưu file sinh vào work/workDir]
    I --> J[Nạp lớp Servlet JSP]
    E -- Có --> J
    J --> K[Thực thi logic JSP theo request]
    K --> L[Gửi HTML/response về client]
~~~

Sơ đồ là mô hình logic: Jasper có thể biên dịch trước hoặc sử dụng class đã nạp, và cách ghi file trung gian phụ thuộc cấu hình. Request đi vào JSP thường qua URL `.jsp` hoặc một Servlet/controller `forward` tới JSP trong `WEB-INF`.

Tomcat quản lý vòng đời của JSP Servlet tương tự các Servlet khác. JSP được dịch ra lớp có phương thức phục vụ request, thường chứa logic trong `_jspService(...)`. Các method/lifecycle nội bộ cụ thể do Jasper sinh và có thể khác giữa phiên bản.

## 3. Quá trình dịch, biên dịch, nạp và thực thi

Khi một JSP lần đầu được yêu cầu mà chưa có generated class sử dụng được:

1. **Định tuyến:** Connector, Mapper và Servlet mapping xác định JspServlet nhận request.
2. **Translation:** Jasper đọc file JSP, chỉ thị, tag library, các include và dependency liên quan.
3. **Sinh Java:** JSP được biến thành mã một lớp Servlet, với lệnh ghi HTML và logic biểu thức/tag.
4. **Compilation:** Trình biên dịch mà Jasper sử dụng tạo file `.class` từ mã Java. Không nhất thiết cần gọi tiến trình `javac` ngoài.
5. **Class loading:** Container nạp lớp JSP Servlet và hoàn tất khởi tạo cần thiết.
6. **Execution:** Servlet được gọi để render response cho request hiện tại.

Luồng khái niệm:

~~~text
/WEB-INF/views/products.jsp
        |
        v
Jasper JSP Translator
        |
        v
Generated Servlet source (.java)
        |
        v
Compiled bytecode (.class)
        |
        v
JSP Servlet chạy trong JVM
        |
        v
HTML response
~~~

Tên generated class có thể phản ánh vị trí JSP. Ví dụ với JSP `index.jsp` ở gốc ứng dụng, bạn có thể thấy class có tên gần như `org.apache.jsp.index_jsp`. Tên thực tế phụ thuộc Jasper, đường dẫn JSP và phiên bản Tomcat; không nên hard-code nó trong ứng dụng.

Ở các request tiếp theo, Jasper có thể dùng lại class đã biên dịch nếu không có thay đổi cần xử lý. Điều đó giúp giảm chi phí translation, compilation và classloading.

## 4. JSP thực chất trở thành mã Java nào?

Ví dụ:

~~~jsp
<%@ page contentType="text/html; charset=UTF-8" %>
<p>Xin chào từ JSP!</p>
~~~

Ý tưởng dịch có thể hình dung:

~~~java
// Pseudocode minh họa ý tưởng, KHÔNG phải output thực tế của Jasper.
public final class ExamplePage extends HttpServlet {
    @Override
    protected void service(HttpServletRequest request,
                           HttpServletResponse response)
            throws IOException {
        response.setContentType("text/html; charset=UTF-8");
        PrintWriter out = response.getWriter();
        out.write("<p>Xin chào từ JSP!</p>");
    }
}
~~~

Mã Jasper thực tế xử lý `PageContext`, `JspWriter`, JSP lifecycle, tag handler và ngoại lệ phức tạp hơn pseudocode. Để xem bản Java sinh ra phục vụ điều tra, cấu hình `keepgenerated` khi thích hợp và tìm file trong thư mục làm việc.

Không nên viết JSP theo kiểu chứa nhiều Java scriptlet. Cách triển khai MVC thường đặt logic nghiệp vụ trong controller/service, còn JSP làm view với EL/tag library và escaping an toàn.

## 5. JSP nằm đâu trong WAR?

Ví dụ:

~~~text
shop.war
├── index.jsp
├── assets/
│   ├── styles.css
│   └── shop.js
├── WEB-INF/
│   ├── web.xml
│   ├── classes/
│   │   └── com/example/web/ProductServlet.class
│   ├── lib/
│   │   └── view-library.jar
│   ├── views/
│   │   ├── products.jsp
│   │   └── detail.jsp
│   └── tags/
│       └── currency.tag
└── META-INF/
    └── MANIFEST.MF
~~~

Một JSP ở gốc WAR có thể truy cập qua URL tùy mapping và bảo mật. JSP trong `WEB-INF` không được truy cập trực tiếp từ browser, mà thường được Servlet/Controller chuyển tiếp đến:

~~~java
// Trích đoạn trong Servlet/controller.
request.setAttribute("pageTitle", "Danh sách sản phẩm");
request.getRequestDispatcher("/WEB-INF/views/products.jsp")
       .forward(request, response);
~~~

Đặt view trong `WEB-INF` giúp tránh gọi JSP trực tiếp mà bỏ qua controller. Điều này không thay thế việc xác thực và phân quyền cho các URL nghiệp vụ.

Một WAR vẫn có thể dùng JSP khi `unpackWARs=false`: Tomcat có thể đọc nội dung trong archive và vẫn cần vùng work để biên dịch/đặt file sinh.

## 6. Work directory là gì?

`CATALINA_BASE/work` là vùng làm việc của Tomcat. Jasper thường sử dụng một thư mục con tương ứng Engine, Host, Context để đặt các file `.java` và `.class` sinh ra từ JSP.

Ví dụ bố cục phổ biến:

~~~text
CATALINA_BASE/
├── conf/
├── logs/
├── temp/
├── webapps/
│   └── shop.war
└── work/
    └── Catalina/
        └── localhost/
            └── shop/
                └── org/
                    └── apache/
                        └── jsp/
                            ├── index_jsp.class
                            └── index_jsp.java
~~~

File `.java` có thể không được giữ lại nếu `keepgenerated=false`. Tên và cấu trúc file sinh ra có thể khác, nhất là JSP dưới thư mục con hoặc với Engine/Host/Context khác mặc định. Không giả định mọi instance đều có đường dẫn `work/Catalina/localhost/...`.

- `CATALINA_HOME` là bộ cài Tomcat.
- `CATALINA_BASE` là cấu hình và runtime data riêng của instance.
- Nếu có nhiều Tomcat instance dùng chung HOME, chúng vẫn nên có BASE và work directory riêng.

**Work không phải nơi lưu source chính thức hay dữ liệu nghiệp vụ**. Không sửa trực tiếp các file sinh ra để vá lỗi; JSP class có thể bị tạo lại từ artifact và ghi đè mọi thay đổi thủ công.

## 7. Work, temp, logs và webapps khác nhau

| Vị trí | Loại dữ liệu | Trách nhiệm vận hành |
|---|---|---|
| `webapps` hoặc `docBase` | WAR, JSP nguồn, thư viện và static resources | Quản lý như artifact/release đã kiểm thử |
| `work` / `workDir` | Dữ liệu làm việc do container tạo, gồm compiled JSP | Cấp quyền ghi, dung lượng đủ, không lưu nghiệp vụ |
| `temp` | File tạm của container/ứng dụng | Có thể dọn theo chính sách, không lưu dữ liệu bền vững |
| `logs` | Access log, Catalina log và application log | Rotation, retention, bảo mật và dung lượng |
| Thư mục dữ liệu ứng dụng | Upload, export, report, dữ liệu do người dùng tạo | Backup/retention/quyền riêng |

Tomcat có thể giữ lại dữ liệu work qua một số lần restart, hoặc tạo lại khi deployment thay đổi. Vì vậy, không kết luận rằng **mọi restart đều xóa sạch work** hoặc **mọi file work đều được tái sử dụng**.

Thấy một `index_jsp.class` trong work không chứng minh client hiện đang dùng class đó: JVM có thể đã nạp class khác, Context version khác còn hoạt động hoặc traffic đang đi tới một instance khác.

## 8. Phân biệt các lớp cache liên quan tới JSP

"Bộ nhớ đệm JSP" thực chất gồm nhiều cơ chế độc lập:

| Lớp cache / tái sử dụng | Dữ liệu | Cần kiểm tra khi nào |
|---|---|---|
| Jasper generated class | Servlet Java/bytecode sinh từ JSP | Khi JSP không cập nhật, biên dịch lỗi hoặc cold start chậm |
| JVM class và Servlet instance | Class đã nạp và instance phục vụ nhiều request | Khi xử lý concurrency hoặc lifecycle/redeploy |
| WebResourceRoot cache | Một số tài nguyên web/metadata của Context | Khi thay đổi static/JSP resource mà container đọc tài nguyên cũ |
| Application/service cache | Dữ liệu nghiệp vụ do ứng dụng lưu | Khi JSP mới nhưng giá trị hiển thị vẫn cũ |
| Reverse proxy/CDN | HTTP response được cache | Khi Tomcat không nhận request mới dù browser refresh |
| Browser cache | HTML/CSS/JS/ảnh đã lưu | Khi giao diện cũ do asset hoặc response vẫn còn trong cache |

**JSP đã compile không có nghĩa HTML response đã được cache.** Trang động dùng request/session vẫn được render tương ứng với từng request. Việc cache một response có dữ liệu cá nhân là quyết định HTTP/application riêng, phải được quản lý bằng header và policy phù hợp.

## 9. Khi nào JSP được biên dịch lại?

Jasper có thể cần dịch/biên dịch lại khi:

- Trang chưa có class hợp lệ.
- Nội dung JSP thay đổi và cơ chế theo dõi modification cho phép phát hiện.
- File phụ thuộc như include tĩnh/tag file được cập nhật theo cách Jasper có thể theo dõi.
- Context được reload/redeploy hoặc sử dụng artifact WAR mới.
- Generated class không còn sử dụng được và cần tạo lại.

Tuy nhiên, thời điểm phát hiện thay đổi **không nhất thiết ngay lập tức**. Nó phụ thuộc chế độ Jasper và cách triển khai.

Cũng cần phân biệt:

- **JSP recompilation:** tạo lại Servlet từ JSP hoặc dependency, không mặc nhiên reload cả webapp.
- **Context reload/redeploy:** thay đổi vòng đời ứng dụng, classloader và nhiều thành phần khác.
- **Host autoDeploy:** cơ chế phát hiện thay đổi WAR/exploded directory để deploy theo chính sách.
- **Context reloadable:** cơ chế theo dõi thay đổi class/JAR được hỗ trợ; không phải tùy chọn điều khiển trực tiếp mọi JSP modification.

Trong production, nên đưa nội dung JSP mới vào **artifact version mới và deploy có kiểm soát**, thay vì chỉnh sửa file JSP nóng trên server.

## 10. Các tham số của Jasper JspServlet

Jasper thường được cấu hình trong Servlet có tên `jsp` thuộc file cấu hình mặc định của Tomcat (thường ở `CATALINA_BASE/conf/web.xml`).

| Tham số | Tác dụng |
|---|---|
| `development` | Chế độ phát triển; ảnh hưởng cách kiểm tra JSP modification |
| `modificationTestInterval` | Khoảng cách tối thiểu giữa các lần kiểm tra JSP thay đổi khi development bật, đơn vị giây |
| `checkInterval` | Khoảng thời gian kiểm tra lại trong cơ chế background compilation khi development tắt, đơn vị giây |
| `keepgenerated` | Có giữ file Java sinh từ JSP phục vụ debug hay không |
| `mappedfile` | Điều chỉnh cách sinh Java để dễ đối chiếu vị trí JSP với generated source khi được hỗ trợ |
| `scratchdir` | Thư mục tạo file trung gian của Jasper; mặc định thường dựa trên work của Context |
| `trimSpaces` | Điều chỉnh việc loại khoảng trắng template text theo cấu hình Jasper |

Cấu hình và giá trị mặc định phụ thuộc phiên bản Tomcat, cần đối chiếu tài liệu phiên bản đang dùng. Đặc biệt, không nhầm `modificationTestInterval` với `checkInterval`: mỗi tham số có bối cảnh hoạt động riêng.

### Ví dụ dành cho môi trường phát triển

Các đoạn `init-param` dưới đây được đặt **bên trong khai báo JspServlet hiện có** (không dán ở cấp gốc `web.xml`):

~~~xml
<init-param>
    <param-name>development</param-name>
    <param-value>true</param-value>
</init-param>
<init-param>
    <param-name>modificationTestInterval</param-name>
    <param-value>1</param-value>
</init-param>
<init-param>
    <param-name>keepgenerated</param-name>
    <param-value>true</param-value>
</init-param>
~~~

Chế độ phát triển có thể phù hợp khi sửa JSP trong exploded directory. Dù vậy, cần đợi khoảng kiểm tra và xác định đang gửi request tới đúng instance.

### Ví dụ định hướng cho production có WAR bất biến

~~~xml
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
    <param-value>false</param-value>
</init-param>
~~~

Ở chế độ này, thay đổi JSP trực tiếp trên filesystem có thể **không được tự động áp dụng**. Điều đó chỉ phù hợp khi triển khai qua WAR/redeploy có kiểm soát, không trông chờ hot reload.

Tránh tạo hai định nghĩa Servlet `jsp` hoặc mapping `*.jsp` trùng nhau mà chưa hiểu quy tắc kết hợp descriptor của ứng dụng và container.

## 11. Cấu hình workDir của Context

Tomcat hỗ trợ thuộc tính `workDir` của Context để chỉ định thư mục làm việc trong trường hợp cần tách biệt đường dẫn.

Ví dụ minh họa trong Context descriptor:

~~~xml
<Context
    docBase="/srv/apps/shop/releases/shop.war"
    workDir="/srv/tomcat/instance1/work-shop">
</Context>
~~~

Đường dẫn cần có quyền ghi cho user chạy Tomcat và đủ dung lượng. Cấu hình descriptor phải được đặt ở vị trí đúng với cách triển khai Host/Context của instance. Nếu `docBase` nằm ngoài `appBase`, phải tránh tạo thêm deployment trùng từ WAR/tên thư mục bên trong appBase.

Một workDir riêng giúp tổ chức dữ liệu sinh theo Context nhưng **không** phải ranh giới bảo mật tương đương JVM/container độc lập.

## 12. Include tĩnh, include động và tag files

Các file JSP thường phụ thuộc vào file khác. Jasper phải xử lý các mối quan hệ này.

**Include tĩnh:** nội dung được kết hợp khi dịch JSP.

~~~jsp
<%@ include file="/WEB-INF/fragments/header.jspf" %>
<main>Danh sách sản phẩm</main>
~~~

Khi fragment thay đổi, JSP phụ thuộc có thể cần được dịch lại; cơ chế phát hiện phụ thuộc tùy cấu hình và cách triển khai.

**Include động:** runtime thực hiện include như một bước request dispatch thích hợp.

~~~jsp
<jsp:include page="/WEB-INF/fragments/menu.jsp" />
~~~

Trang include có thể được dịch/biên dịch như JSP riêng. Do đó, lỗi của include động không nhất thiết nằm trong class được sinh từ JSP cha.

**Tag files và tag libraries:** ứng dụng có thể chứa `WEB-INF/tags`, TLD hoặc thư viện tag dưới `WEB-INF/lib`. Sửa JAR hoặc tag implementation có thể cần redeploy Context chứ không chỉ biên dịch lại một JSP.

## 13. Tình huống với WAR mới và nhiều node

Giả sử có hai Tomcat instance sau load balancer, cùng chạy `shop.war`:

~~~text
Browser -> Load Balancer -> tomcat-a (shop v2)
                        -> tomcat-b (shop v1)
~~~

Ngay cả khi `tomcat-a` có JSP v2 và class sinh mới, một số request vẫn có thể vào `tomcat-b` và hiển thị v1. Xóa work trên `tomcat-a` không giúp giải quyết lỗi do release không đồng nhất.

Khi deploy, cần xác nhận:

1. Tên artifact/version hoặc checksum trên mỗi node.
2. Mỗi Context đã được deploy thành công, không còn session gắn bản cũ ngoài kế hoạch.
3. JSP mới có được nạp/biên dịch mà không có lỗi hay không.
4. Reverse proxy có chuyển traffic vào đúng nhóm node hay không.
5. Cache HTTP có phục vụ bản HTML/asset cũ hay không.

Không sử dụng việc sửa file sinh trong work để đồng bộ các node. Hãy sửa artifact nguồn và thực hiện rollout thống nhất.

## 14. Xóa work để sửa lỗi: khi nào hợp lý?

Trong một số tình huống, làm sạch generated JSP files giúp loại bỏ file tạm hỏng hoặc không còn phù hợp. Nhưng thao tác này phải thực hiện đúng thời điểm và phạm vi.

Trước hết hãy loại trừ lỗi ở:

- WAR/JSP nguồn không đúng version.
- Cấu hình Jasper không phát hiện modification.
- Browser, CDN hoặc reverse proxy vẫn cache response.
- Lỗi compile mới khiến JSP mới chưa được sử dụng.
- Traffic được gửi tới node khác.
- Dữ liệu ứng dụng được cache ở service hoặc database.

Nếu việc làm sạch work được xác nhận là cần thiết:

1. Xác định **đúng CATALINA_BASE và Context**.
2. Đưa instance ra khỏi load balancer hoặc sắp xếp maintenance.
3. Dừng Context/instance có kiểm soát.
4. Chỉ dọn **phần file sinh của đúng Context** sau khi xác minh đường dẫn; không xóa dữ liệu nghiệp vụ.
5. Khởi động/triển khai lại và quan sát Jasper compile, sau đó smoke test.

**Không xóa toàn bộ work của JVM đang chạy** như thao tác chữa lỗi mặc định. Nhiều Context có thể chia sẻ cây thư mục và các class JSP đang được sử dụng có thể tạo ra tình trạng không nhất quán nếu bị can thiệp giữa chừng.

## 15. JSP precompilation và warm-up

JSP có thể tạo độ trễ cho request đầu tiên do translation, compilation và classloading.

Hai giải pháp:

| Phương án | Mục tiêu | Điều cần lưu ý |
|---|---|---|
| Precompile JSP trong build | Sinh/biên dịch JSP trước khi triển khai để giảm thời gian cold start | Dùng compiler/JspC integration tương thích Tomcat, Jakarta API và classpath |
| Warm-up sau khi deploy | Gọi trước các URL JSP quan trọng trên node mới | Chỉ dùng request an toàn, tránh side effect; readiness sau khi warm-up |

Không nhầm `load-on-startup` của **JspServlet** với việc **precompile mọi JSP**. Việc khởi tạo JspServlet sớm không có nghĩa mọi file JSP trong WAR đã được dịch thành class.

Nếu dùng công cụ `org.apache.jasper.JspC` hoặc build plugin hỗ trợ JSP compilation, cần xử lý đúng tag libraries, include, dependency, Java target và cách đóng gói compiled JSP. Không đem file sinh từ phiên bản Tomcat cũ sang một runtime mới mà chưa kiểm tra tương thích.

Warm-up nên thực hiện trước khi node nhận traffic thật và theo dõi p95/p99 latency, CPU, GC, lỗi Jasper trong thời gian chuyển phiên.

## 16. HTTP caching và WebResource cache

Để xác định lớp cache giữ trang cũ, tách các trường hợp:

- Nếu browser/proxy cache HTML, Tomcat có thể **không nhận request**.
- Nếu Tomcat nhận request nhưng JSP chưa recompile, xem Jasper config và artifact.
- Nếu JSP mới chạy nhưng dữ liệu cũ, xem application cache/database.
- Nếu HTML mới nhưng CSS/JS cũ, xem tên file asset, Cache-Control, ETag hoặc CDN.

Ví dụ response nhạy cảm không nên được lưu bởi cache:

~~~java
response.setHeader("Cache-Control", "no-store");
response.setContentType("text/html;charset=UTF-8");
~~~

`no-store` không có nghĩa mọi lớp dữ liệu nghiệp vụ của ứng dụng đều được xóa. Ngược lại, tài nguyên CSS/JS có tên chứa hash có thể được cache lâu nếu khi build đổi tên file khi nội dung thay đổi.

Tomcat còn có WebResourceRoot cache riêng với các tùy chọn phù hợp phiên bản như `cachingAllowed`, `cacheTtl` và `cacheMaxSize`. Cache này không đồng nhất với bộ máy biên dịch Jasper. Đừng thay đổi tham số cache resource để giải quyết một lỗi session hoặc lỗi JSP syntax.

## 17. Quyền ghi work và dung lượng filesystem

Để biên dịch JSP theo nhu cầu, tài khoản chạy Tomcat thường cần ghi vào thư mục làm việc.

Hãy kiểm tra:

- Thư mục đúng với instance và Context thực tế.
- User/group/ACL có quyền tạo file, thư mục con và ghi file.
- Quyền đi qua các thư mục cha.
- Ổ đĩa còn dung lượng và không bị quota hoặc mount read-only.
- Chính sách SELinux/AppArmor/Windows NTFS không từ chối truy cập.
- Không có nhiều instance cùng dùng một workDir sai cách.

Ví dụ trên Linux:

~~~bash
ls -ld /srv/tomcat/instance1/work
df -h /srv/tomcat/instance1/work
namei -l /srv/tomcat/instance1/work
~~~

Kiểm tra bằng chính tài khoản service:

~~~bash
sudo -u tomcat test -w /srv/tomcat/instance1/work \
  && echo "work writable" \
  || echo "work NOT writable"
~~~

Nếu thiếu quyền, sửa owner/group/ACL theo phạm vi nhỏ nhất. Không chạy `chmod -R 777` và không cấp quyền quản trị cho tiến trình Tomcat để che giấu lỗi.

## 18. JSP và concurrency, bảo mật output

JSP Servlet có thể được nhiều thread gọi đồng thời. Không dùng field mutable trong JSP declaration để lưu trạng thái của từng user.

Ví dụ không an toàn:

~~~jsp
<%! private int counter = 0; %>
<p><%= ++counter %></p>
~~~

`counter` có thể bị nhiều request cập nhật cùng lúc. Đặt dữ liệu riêng của request trong request attribute, tránh field mutable và tách logic nghiệp vụ khỏi JSP.

Ngoài ra, JSP EL **không phải cơ chế HTML escaping tự động cho mọi ngữ cảnh**. Nếu đưa dữ liệu người dùng vào HTML, attribute, JavaScript hoặc URL mà không escape theo đúng context, ứng dụng có nguy cơ Cross-Site Scripting (XSS). Dùng tag/encoder hoặc thư viện view có hỗ trợ escape đúng ngữ cảnh. Với JSTL cần khai báo đúng tag library và dependency tương thích Jakarta/Tomcat; không giả định Tomcat tự đóng gói đầy đủ JSTL.

Không đặt secret hoặc source nhạy cảm trong tài nguyên công khai. JSP dưới `WEB-INF` phù hợp khi muốn render thông qua controller, nhưng vẫn phải kiểm tra authentication/authorization ở lớp ứng dụng.

## 19. Bảng chẩn đoán lỗi JSP và work

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Request đầu tiên chậm, sau nhanh | Jasper compile/nạp class lần đầu | Log JSP, first-hit latency, precompile/warm-up |
| `JasperException: Unable to compile class for JSP` | JSP syntax sai, class/tag thiếu hoặc compiler lỗi | Stack trace, JSP line, `WEB-INF/lib` và Java runtime |
| `AccessDeniedException` khi compile | WorkDir sai quyền, chính sách hệ điều hành chặn | Service user, ACL, SELinux, quyền thư mục cha |
| `No space left on device` | Phân vùng chứa work/temp/log đầy | `df -h`, quota, cleanup có kiểm soát |
| `ClassNotFoundException` | Dependency thiếu hoặc classpath sai | `WEB-INF/classes`, `WEB-INF/lib`, version API |
| `UnsupportedClassVersionError` | Bytecode mới hơn Java runtime | Java version, build target |
| File JSP sửa nhưng trang không đổi | Chưa detect modification, sai node hoặc HTTP cache | Jasper params, artifact, response headers, load balancer |
| Lỗi chỉ khi include/tag chạy | Fragment/tag/TLD dependency sai | Include type, log Jasper, tag library |
| JSP dưới `WEB-INF` trả 404 khi gọi trực tiếp | Tài nguyên bị container bảo vệ | Forward qua controller đúng URL |
| Chỉ production bị lỗi JSP mới | Chưa redeploy, artifact khác hoặc policy khác | Build checksum, deploy log, Jasper config |
| Jasper giữ file `.java` nhưng không có `.class` mới | Compiler thất bại hoặc work không ghi được | Log biên dịch, quyền, syntax và dependency |
| Sau migration Tomcat 9 lên 10.1 lỗi API | JSP/tag library vẫn phụ thuộc `javax.*` | Jakarta migration, version dependency và TLD |

Khi thấy lỗi Jasper, đọc nguyên nhân gốc trong startup log/application log. Mã Java sinh bởi Jasper có thể hỗ trợ debug nếu bật `keepgenerated` ở môi trường phù hợp.

## 20. Quy trình chẩn đoán theo lớp

Tình huống: `catalog.jsp` đã được sửa nhưng browser vẫn hiển thị danh mục cũ.

1. **Xác định request thực tế.** Ghi URL, thời điểm, node nhận traffic và build version.
2. **Kiểm tra artifact.** WAR/JSP trên đúng node có nội dung mới chưa? Có lỗi deploy/reload không?
3. **Kiểm tra lớp Jasper.** JSP đã dịch/biên dịch lại chưa? Có lỗi trong log hoặc work thiếu quyền không?
4. **Kiểm tra các include/tag.** Nội dung cũ đến từ JSP con, TLD, JAR hoặc tag file không?
5. **Kiểm tra HTTP response.** Có header cache, CDN hoặc reverse proxy trả bản cũ không?
6. **Kiểm tra application data.** Dữ liệu render có đến từ cache service/database không?
7. **Sửa đúng lớp lỗi.** Redeploy artifact, điều chỉnh invalidation, sửa quyền/compile hoặc cấu hình proxy.
8. **Smoke test trên mọi node.** Kiểm tra trang mới, asset, lỗi, tốc độ và hành vi session.

Không vội xóa work khi chưa biết request đang đến máy nào. Trong cụm nhiều instance, sai version ở node khác sẽ không được giải quyết bằng cách dọn file của một node.

## 21. Checklist vận hành JSP production

- [ ] Xác nhận Tomcat, Java và Servlet/JSP API tương thích, nhất là thay đổi `javax` sang `jakarta`.
- [ ] WAR chứa JSP, tag files và TLD đúng đường dẫn.
- [ ] JSP dưới `WEB-INF` được forward qua controller nếu không muốn truy cập trực tiếp.
- [ ] JspServlet/Jasper được cấu hình theo mô hình dev hoặc artifact bất biến của production.
- [ ] Phân biệt `development`, `modificationTestInterval` và `checkInterval`.
- [ ] WorkDir/`CATALINA_BASE/work` ghi được, đủ dung lượng và tách đúng instance.
- [ ] Không lưu file upload hoặc dữ liệu cần backup vào work/temp.
- [ ] Đã kiểm tra JSP include tĩnh/động và tag libraries sau nâng cấp.
- [ ] JSP không chứa field mutable dùng chung gây lỗi concurrency.
- [ ] Dữ liệu người dùng được escape đúng ngữ cảnh HTML/attribute/JS/URL.
- [ ] Có chính sách HTTP cache khác nhau cho HTML riêng tư và static assets.
- [ ] Có kế hoạch precompile/warm-up nếu first-hit latency đáng kể.
- [ ] Có thể xác định chính xác release/build đang chạy trên từng node.
- [ ] Đã chạy smoke test JSP sau deploy, restart và rollback.
- [ ] Có quy trình đọc Jasper log, kiểm tra generated source, dọn work đúng phạm vi.

**Ghi nhớ:** JSP trong Tomcat được dịch thành Servlet Java, biên dịch thành bytecode rồi thực thi để tạo response. Các file trung gian thường thuộc `work`, không phải artifact nguồn. Cache class JSP, WebResource cache, cache dữ liệu ứng dụng và HTTP response cache là các lớp khác nhau. Phân biệt chúng là chìa khóa để tìm đúng nguyên nhân khi JSP biên dịch lỗi, trang không cập nhật hoặc hệ thống chậm sau khi triển khai.

