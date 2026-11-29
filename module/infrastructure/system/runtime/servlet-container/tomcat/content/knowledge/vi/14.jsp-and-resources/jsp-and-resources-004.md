# Biên dịch trước JSP và kiểm tra lỗi trước triển khai

Trong Apache Tomcat, **JSP (JavaServer Pages, hiện thuộc Jakarta Server Pages)** là công nghệ tạo nội dung web động được xử lý bởi **Jasper**. Jasper dịch JSP thành mã nguồn servlet Java, biên dịch thành bytecode rồi thực thi để trả HTTP response. Khi quá trình này chỉ diễn ra ở lần truy cập đầu, một lỗi JSP chưa được phát hiện lúc build có thể trở thành lỗi HTTP 500 trong production.

**Biên dịch trước JSP (JSP precompilation)** đưa nhiều lỗi cú pháp, tag library và classpath từ thời điểm phục vụ request về bước build hoặc kiểm thử trước phát hành. Với module học kiến trúc và vận hành Tomcat, đây là bước quan trọng để quản lý WAR, kiểm soát thời gian khởi động và giảm rủi ro triển khai.

Có hai mục tiêu khác nhau:

- **Kiểm tra trước triển khai (validation-only):** chạy JSPC để phát hiện lỗi, không nhất thiết phân phối generated servlet classes.
- **Đóng gói JSP đã biên dịch (runtime precompiled):** đưa generated classes và servlet mappings phù hợp vào WAR để Tomcat sử dụng ở runtime.

Một lần chạy JSPC thành công **không tự động** có nghĩa WAR đã đóng gói JSP ở dạng servlet đã biên dịch. Bài học này giải thích cả hai quy trình và cách kiểm chứng đúng.

## 1. Vì sao JSP có thể lỗi dù Java build thành công?

Một WAR có thể có cấu trúc:

~~~text
orders.war
├── index.jsp
├── assets/
│   ├── app.css
│   └── app.js
└── WEB-INF/
    ├── web.xml
    ├── views/
    │   ├── order-list.jsp
    │   ├── order-detail.jsp
    │   └── error.jsp
    ├── tags/
    │   └── badge.tag
    ├── classes/
    │   └── com/example/orders/
    └── lib/
        └── orders-dependencies.jar
~~~

Các class Java của ứng dụng thường được biên dịch ở bước build. Tuy nhiên, JSP có thể vẫn được đóng gói ở dạng source; Tomcat mới biên dịch trang khi có request phù hợp.

Ví dụ:

~~~jsp
<%@ page contentType="text/html;charset=UTF-8" %>
<%@ page import="com.example.orders.OrderView" %>
<%
    OrderView view = (OrderView) request.getAttribute("order");
    out.print(view.getId());
%>
~~~

Nếu OrderView đã bị chuyển sang package khác, build Java vẫn có thể pass vì JSP chưa được dịch thành servlet. Lần truy cập trang chi tiết đầu tiên sẽ kích hoạt Jasper và báo lỗi.

Những lỗi thường được phát hiện muộn:

- JSP chứa directive, scriptlet hoặc cú pháp EL không hợp lệ.
- Class được import đã bị đổi tên hoặc thiếu trong WAR.
- Thư viện tag/TLD không được đóng gói.
- Custom tag hoặc fragment bị lỗi.
- JSP sử dụng API Servlet/JSP không tương thích phiên bản Tomcat.
- Một trang ít sử dụng không nằm trong các smoke test.
- Bản runtime dùng version dependency khác bản đã dùng để compile.

Mục tiêu của precompilation là chuyển các lỗi kỹ thuật này thành **lỗi build có thể sửa trước release**.

## 2. Vòng đời dịch và biên dịch JSP của Jasper

Jasper thực hiện các bước khái niệm:

~~~mermaid
flowchart TD
    JSP["JSP / JSPX / tag files"]
    Parse["Phân tích directives, includes, taglib và cú pháp"]
    Java["Sinh mã Java servlet"]
    Compile["Biên dịch thành .class"]
    Load["Webapp ClassLoader nạp servlet"]
    Init["Khởi tạo Servlet khi cần"]
    Execute["Xử lý request và tạo response"]

    JSP --> Parse
    Parse --> Java
    Java --> Compile
    Compile --> Load
    Load --> Init
    Init --> Execute
~~~

Trong quá trình compile runtime, các file Java và class trung gian thường xuất hiện trong thư mục **work** của Tomcat, ví dụ dưới **$CATALINA_BASE/work/Catalina/** theo Host và Context.

Đừng nhầm các giai đoạn:

1. **Translation:** phân tích JSP và sinh mã Java.
2. **Compilation:** biến mã Java được sinh thành bytecode.
3. **Loading:** nạp class qua ClassLoader.
4. **Initialization:** khởi tạo servlet theo quy tắc của container.
5. **Execution:** chạy servlet với request cụ thể.

Một trang có thể translation/compilation pass nhưng execution vẫn lỗi do dữ liệu request, JNDI, database, phân quyền hoặc các dependency.

### 2.1. JSP nằm trong WEB-INF

Một file dưới **/WEB-INF/views/order-detail.jsp** không được client tải trực tiếp qua HTTP. Ứng dụng thường dùng controller hoặc Servlet để forward:

~~~java
request.setAttribute("order", order);
request.getRequestDispatcher("/WEB-INF/views/order-detail.jsp")
        .forward(request, response);
~~~

Trang vẫn cần được JSPC kiểm tra dù URL trực tiếp trả 404. Smoke test của nó phải thực hiện qua controller hoặc luồng forward tương ứng.

### 2.2. Mã Java do Jasper sinh ra

Một JSP có thể được Jasper dịch thành một servlet class dưới package như **org.apache.jsp**. Vì vậy, stack trace đôi lúc có tên class và số dòng trong generated Java thay vì chỉ ra trực tiếp vị trí JSP.

Không nên sửa trực tiếp code sinh ra trong thư mục work hoặc thư mục JSPC output. Hãy tìm JSP, tag file hoặc dependency gốc gây lỗi rồi build lại.

## 3. Jasper JspC: công cụ biên dịch trước

Tomcat phân phối công cụ có main class thường là:

~~~text
org.apache.jasper.JspC
~~~

**JspC** dùng các thành phần Jasper để dịch và có thể biên dịch JSP trước khi web application phục vụ request.

Nó cần:

| Đầu vào | Vai trò |
|---|---|
| Web application root | Thư mục có cấu trúc giống nội dung WAR |
| Tomcat/Jasper libraries | JSP engine và Servlet/JSP API tương thích |
| WEB-INF/classes | Class đã compile của ứng dụng |
| WEB-INF/lib | Dependency runtime, taglib và TLD |
| Output directory | Nơi ghi generated source/class |
| Metadata | web.xml, JSP directives, custom tags và tài nguyên cần thiết |

Chạy javac trực tiếp trên một file .jsp không có ý nghĩa: JSP cần được dịch thành Java trước.

### 3.1. Phiên bản Tomcat và JSP API

| Tomcat | Servlet API | JSP/Pages API | Namespace Java |
|---|---|---|---|
| Tomcat 9 | Servlet 4.0 | JSP 2.3 | javax.servlet / javax.servlet.jsp |
| Tomcat 10.1 | Servlet 6.0 | Jakarta Pages 3.1 | jakarta.servlet / jakarta.servlet.jsp |
| Tomcat 11 | Servlet 6.1 | Jakarta Pages 4.0 | jakarta.servlet / jakarta.servlet.jsp |

Cần dùng Jasper và bộ API tương thích với Tomcat mục tiêu. Việc trộn JspC của Tomcat 9 với dependency servlet thuộc thế hệ jakarta có thể làm build báo lỗi hoặc tạo artifact không phù hợp.

JDK chạy JSPC cũng cần hỗ trợ class file version mà ứng dụng và dependency đã được biên dịch.

### 3.2. Không dùng JSPC để che lỗi javax/jakarta

Ví dụ import của Tomcat 9:

~~~java
import javax.servlet.http.HttpServlet;
~~~

Đối với Tomcat 10.1:

~~~java
import jakarta.servlet.http.HttpServlet;
~~~

Đây là hai API khác nhau. Nếu WAR và thư viện tag vẫn dùng javax trên Tomcat 10.1, cần cập nhật source và dependency tương thích; thêm một servlet-api JAR cũ vào WEB-INF/lib không giải quyết bản chất sai namespace.

## 4. Chuẩn bị staging webroot đúng với artifact cuối

Một pipeline nên thực hiện:

1. Compile Java và generated source nếu có.
2. Copy JSP, JSPX, tag files và các tài nguyên vào staging webroot.
3. Copy WEB-INF/web.xml và metadata khác.
4. Đưa class ứng dụng vào WEB-INF/classes.
5. Đưa dependency runtime và taglib vào WEB-INF/lib.
6. Chạy JspC trên **chính staging webroot** này.
7. Kiểm tra kết quả rồi mới đóng gói WAR.

Ví dụ:

~~~text
build/staged-webapp/
├── index.jsp
└── WEB-INF/
    ├── web.xml
    ├── views/
    │   ├── order-list.jsp
    │   └── order-detail.jsp
    ├── tags/
    ├── classes/
    │   └── com/example/orders/OrderDto.class
    └── lib/
        └── jstl-dependencies.jar
~~~

Nếu JSPC sử dụng classpath khác với WAR cuối cùng, kết quả precompile không còn đại diện cho runtime. Một class chỉ tồn tại trên build machine nhưng không được đóng gói có thể giúp JSPC pass trong khi production vẫn lỗi.

### 4.1. Classpath phải có gì?

- Các JAR của Jasper/Tomcat tương ứng với phiên bản mục tiêu.
- WEB-INF/classes chứa application classes.
- WEB-INF/lib chứa thư viện JSP dùng ở runtime.
- Tag library JAR/TLD và các dependency mở rộng.
- Các output do annotation processing hoặc source generation tạo ra nếu JSP tham chiếu.

Nếu một trang import OrderDto nhưng JspC không thấy class, cần kiểm tra build order và classpath trước khi đổi code JSP.

## 5. Ví dụ chạy JspC bằng dòng lệnh

Ví dụ trên Linux/macOS, giả sử CATALINA_HOME trỏ đến Tomcat của môi trường build:

~~~bash
APP_DIR="/workspace/build/orders-webapp"
OUT_DIR="/workspace/build/jspc-output"

mkdir -p "$OUT_DIR"

APP_CP="$APP_DIR/WEB-INF/classes:$APP_DIR/WEB-INF/lib/*"
JASPER_CP="$CATALINA_HOME/lib/*:$APP_CP"

java -cp "$JASPER_CP" org.apache.jasper.JspC \
  -uriroot "$APP_DIR" \
  -d "$OUT_DIR" \
  -classpath "$JASPER_CP" \
  -webinc "$OUT_DIR/jsp-mappings.xml" \
  -compile
~~~

Ý nghĩa tham số thường gặp:

| Tham số | Mục đích |
|---|---|
| -uriroot | Chỉ định root của web application |
| -d | Chỉ định output directory |
| -classpath | Classpath phục vụ dịch và biên dịch |
| -compile | Biên dịch generated Java thành class |
| -webinc | Sinh đoạn khai báo servlet/mapping để tích hợp web.xml |
| -webxml | Sinh web.xml theo cơ chế mà JspC hỗ trợ |

Cú pháp là mẫu minh họa. Khi đưa vào build script, hãy kiểm tra các option được hỗ trợ bởi **đúng phiên bản JspC** và quy tắc classpath của môi trường. Không tự ghi đè descriptor ứng dụng chỉ vì JspC sinh được một file XML.

### 5.1. Dùng PowerShell trên Windows

Trên Windows, các phần tử classpath được ngăn bằng dấu chấm phẩy, thay vì dấu hai chấm như nhiều môi trường Unix.

~~~powershell
$appDir = "C:\build\orders-webapp"
$outDir = "C:\build\jspc-output"

$tomcatLib = Join-Path $env:CATALINA_HOME "lib\*"
$appClasses = Join-Path $appDir "WEB-INF\classes"
$appLib = Join-Path $appDir "WEB-INF\lib\*"
$cp = @($tomcatLib, $appClasses, $appLib) -join [IO.Path]::PathSeparator

New-Item -ItemType Directory -Force -Path $outDir | Out-Null

$jspArgs = @(
    "-uriroot", $appDir,
    "-d", $outDir,
    "-classpath", $cp,
    "-webinc", (Join-Path $outDir "jsp-mappings.xml"),
    "-compile"
)

& java -cp $cp org.apache.jasper.JspC @jspArgs

if ($LASTEXITCODE -ne 0) {
    throw "JSP precompilation failed"
}
~~~

Đường dẫn trong ví dụ cần thay theo dự án thực tế. Nếu build tool có cách định nghĩa classpath riêng, nên sử dụng cơ chế đó để tránh sai khác giữa Windows và Linux.

### 5.2. Bắt lỗi trong pipeline

Một script không được bỏ qua exit status:

~~~bash
java -cp "$JASPER_CP" org.apache.jasper.JspC \
  -uriroot "$APP_DIR" \
  -d "$OUT_DIR" \
  -classpath "$JASPER_CP" \
  -compile

code=$?
if [ "$code" -ne 0 ]; then
    echo "JSPC failed; release blocked" >&2
    exit "$code"
fi
~~~

Nếu JspC được gọi từ plugin, Ant task hoặc wrapper, cần cấu hình để lỗi dịch/biên dịch thực sự làm pipeline thất bại. Hãy lưu log lỗi và kiểm tra phạm vi JSP đã được quét.

## 6. Các lỗi JSPC có thể phát hiện

### 6.1. Lỗi cú pháp trong JSP

~~~jsp
<%@ page contentType="text/html;charset=UTF-8" %>
<%
    int count = ;
%>
~~~

Đây là Java code không hợp lệ trong scriptlet. Jasper sẽ tạo lỗi ở translation hoặc compilation. Cần sửa source JSP, không bỏ qua chỉ vì trang ít được truy cập.

### 6.2. Lỗi import class

~~~jsp
<%@ page import="com.example.orders.OldOrderDto" %>
<%
    OldOrderDto dto = null;
%>
~~~

Nếu class không có trong WEB-INF/classes hoặc dependency, JSPC có thể báo import/type không tồn tại.

Cách khoanh vùng:

1. Package trong JSP có đúng với source hiện tại không?
2. Class đã được biên dịch trước JSPC chưa?
3. Generated classes có trong staging WEB-INF/classes không?
4. Class nằm trong JAR nào và JAR có trong WEB-INF/lib không?
5. Có dùng nhầm phiên bản thư viện không?

### 6.3. Lỗi tag library và JSTL

Ví dụ dùng Jakarta Tags:

~~~jsp
<%@ taglib prefix="c" uri="jakarta.tags.core" %>
<c:if test="${not empty order}">
    <span>${order.id}</span>
</c:if>
~~~

Tomcat tích hợp JSP engine nhưng không mặc định cung cấp mọi thư viện tag bên ngoài. Nếu ứng dụng dùng Jakarta Tags/JSTL, cần đưa API/implementation/TLD tương thích vào dependency của ứng dụng theo cách library yêu cầu.

Với ứng dụng Tomcat 9, JSTL thế hệ Java EE có URI và artifact khác. Không dùng URI jakarta mới trong khi dependency vẫn là JSTL cũ dựa trên javax.

### 6.4. Lỗi custom tag

~~~jsp
<%@ taglib prefix="app" tagdir="/WEB-INF/tags" %>
<app:badge label="PAID" />
~~~

Cần bảo đảm file tag tồn tại, thuộc tính truyền vào hợp lệ và dependency của tag có sẵn. Một lỗi custom tag có thể khiến nhiều trang dùng tag đó không biên dịch được.

### 6.5. Lỗi Expression Language

~~~jsp
<p>Order: ${order.id}</p>
<p>Total: ${order.total}</p>
~~~

JSPC có thể phát hiện lỗi cú pháp EL, nhưng không bảo đảm request sẽ luôn có object order hoặc getter chạy thành công. Kiểm thử runtime vẫn cần dữ liệu và các nhánh điều kiện thực tế.

## 7. JSP, JSPX, JSPF và tag files khác nhau thế nào?

| Loại file | Vai trò | Cần lưu ý |
|---|---|---|
| .jsp | JSP page thông thường | Nên được kiểm tra như trang độc lập |
| .jspx | JSP document theo cú pháp XML | Có yêu cầu cú pháp XML/JSP riêng |
| .jspf | JSP fragment | Thường được dịch trong ngữ cảnh trang include |
| .tag/.tagx | Custom tag file | Cần kiểm tra khi tag được sử dụng |
| TLD | Mô tả tag library | Cần được Jasper tìm thấy trong phạm vi scan |

### 7.1. Static include

~~~jsp
<%@ include file="/WEB-INF/fragments/header.jspf" %>
~~~

Nội dung header.jspf được hợp nhất khi dịch trang. Cùng một fragment có thể hoạt động khác nhau tùy trang cha, directive và các biến đã khai báo.

### 7.2. Dynamic include

~~~jsp
<jsp:include page="/WEB-INF/fragments/banner.jsp" />
~~~

Dynamic include được xử lý lúc chạy. Precompile trang gọi không nhất thiết bao phủ mọi trang được chọn động. Cần quét trang đích và viết smoke test cho các nhánh quan trọng.

### 7.3. JSP trong WEB-INF

Trang:

~~~text
/WEB-INF/views/order-detail.jsp
~~~

không được truy cập trực tiếp bằng URL:

~~~text
http://localhost:8080/orders/WEB-INF/views/order-detail.jsp
~~~

Cần test qua Servlet/controller forward. Không xem response 404 của URL truy cập trực tiếp là lỗi JSPC.

## 8. Hai cách sử dụng output của JSPC

### 8.1. Chỉ kiểm tra (validation-only)

Quy trình:

~~~text
Compile Java
→ Assemble staged webapp
→ Chạy JspC
→ Kiểm tra lỗi
→ Bỏ output tạm
→ Đóng gói WAR có JSP source
~~~

Ưu điểm:

- Dễ bổ sung vào CI.
- Giữ nguyên cơ chế runtime compilation.
- Bắt sớm nhiều lỗi JSP.

Hạn chế:

- Runtime vẫn có thể dịch/biên dịch JSP khi request đầu.
- Không giảm chắc chắn độ trễ cold start.
- Nếu WAR runtime khác staging build, vẫn có thể phát sinh lỗi.

### 8.2. Đóng gói servlet đã biên dịch

Quy trình:

~~~text
Compile Java
→ Assemble staged webapp
→ Chạy JspC và tạo generated classes/mappings
→ Đưa generated classes vào WEB-INF/classes
→ Tích hợp mappings vào WEB-INF/web.xml
→ Đóng gói WAR
→ Deploy kiểm thử
~~~

Cần xác minh **class và mapping khớp nhau**. Nếu chỉ bỏ generated class vào WAR nhưng request vẫn được JspServlet mặc định xử lý, Tomcat có thể tiếp tục compile JSP runtime.

### 8.3. Generated mapping

Ví dụ mang tính minh họa:

~~~xml
<servlet>
    <servlet-name>org.apache.jsp.order_jsp</servlet-name>
    <servlet-class>org.apache.jsp.order_jsp</servlet-class>
</servlet>
<servlet-mapping>
    <servlet-name>org.apache.jsp.order_jsp</servlet-name>
    <url-pattern>/order.jsp</url-pattern>
</servlet-mapping>
~~~

Không tự hardcode tên class này. Hãy dùng tên và mappings **thực sự do Jasper sinh ra** cho JSP đang build.

Khi merge với WEB-INF/web.xml:

- Không ghi đè Filter, Listener, session-config hoặc security constraint.
- Không tạo servlet-name/URL mapping trùng ngoài ý muốn.
- Dùng đúng namespace/schema Servlet API.
- Không xem fragment từ -webinc là một web.xml hoàn chỉnh.
- Kiểm tra file web.xml thực tế bên trong WAR cuối.
- Test controller forward đến JSP nằm dưới WEB-INF.

## 9. Tích hợp Maven, Gradle và Ant

Có thể chạy JspC thông qua:

- **Ant:** task Java hoặc taskdef phù hợp Jasper, classpath xác định tường minh.
- **Maven:** plugin/precompile step hỗ trợ đúng Tomcat/Servlet API đang dùng.
- **Gradle:** JavaExec hoặc build task chuyên biệt với inputs, outputs và classpath chuẩn.
- **Build container:** image chứa JDK/Tomcat version cố định để giảm khác biệt môi trường.

Không nên chọn một plugin precompile cũ chỉ vì chạy được trên Tomcat 9 nếu ứng dụng đã chuyển sang Jakarta Servlet.

Khi triển khai:

1. Đặt task sau bước compile Java và dựng webroot.
2. Truyền classpath gần nhất với runtime WAR.
3. Khóa version của Jasper và dependency.
4. Khi JSPC fail, chặn package/release.
5. Lưu log có tên trang JSP và nguyên nhân lỗi.
6. Nếu có output runtime precompiled, ghi rõ nơi đóng gói class và mapping.

## 10. Một pipeline CI hoàn chỉnh

~~~mermaid
flowchart TD
    Checkout["Checkout source đúng revision"]
    Java["Compile Java, generated sources và resources"]
    Stage["Assemble staged webapp"]
    JSPC["Jasper JSPC: scan, translate, compile"]
    Passed{"JSPC thành công?"}
    Failed["Fail build và báo lỗi"]
    Package["Package WAR"]
    Inspect["Kiểm tra WAR contents"]
    Deploy["Deploy trên Tomcat test"]
    Smoke["Smoke/integration test"]
    Release["Phát hành theo quy trình"]

    Checkout --> Java
    Java --> Stage
    Stage --> JSPC
    JSPC --> Passed
    Passed -->|"Không"| Failed
    Passed -->|"Có"| Package
    Package --> Inspect
    Inspect --> Deploy
    Deploy --> Smoke
    Smoke --> Release
~~~

Tiêu chí để kết quả đáng tin cậy:

- Staged webroot đại diện cho WAR cuối.
- Mọi JSP cần được quét đều thực sự có trong phạm vi JspC.
- Log/exit status không bị wrapper che đi.
- Dependency classpath không thay đổi bất ngờ giữa JSPC và WAR.
- Nếu precompiled runtime, artifact phải có generated class và mapping.
- Trên Tomcat test, các trang hoạt động với dữ liệu, security và session thực tế.

## 11. Kiểm tra WAR trước deploy

Sau build:

~~~bash
jar tf orders.war
~~~

Đối chiếu:

| Thành phần | Điều cần xác minh |
|---|---|
| JSP/JSPX nguồn | Có đủ nếu chọn phát hành JSP dạng source |
| WEB-INF/classes | Có application classes; thêm generated JSP classes nếu runtime precompiled |
| WEB-INF/lib | Đúng dependency và taglib cần thiết |
| WEB-INF/web.xml | Đúng mapping, không mất Filter/Listener/security |
| META-INF/TLD/tag files | Metadata và resources cần thiết tồn tại |
| JSP/Servlet APIs | Tương thích Tomcat; tránh đóng gói API để thay thế container |
| CSS/JS/ảnh | Không bị loại nhầm khỏi artifact |

Kết quả build precompile không đủ nếu WAR cuối bị đóng gói thiếu file hoặc chứa phiên bản thư viện khác với classpath validation.

## 12. Deploy test và smoke test

Thực hiện trên cùng dòng Tomcat với production:

1. Deploy WAR vào đúng Host/Context path.
2. Kiểm tra Catalina log và application log để xác nhận Context start.
3. Test JSP công khai nếu có.
4. Test các JSP dưới WEB-INF qua endpoint controller.
5. Test trang danh sách, chi tiết, form và lỗi.
6. Test custom tags, JSTL và EL với dữ liệu đại diện.
7. Kiểm tra response status, Content-Type và nội dung quan trọng.
8. Kiểm tra CSS, JavaScript và ảnh có được tải không.
9. Theo dõi JasperException hoặc dependency errors.
10. Nếu dùng precompiled runtime, xác minh servlet mapping thực sự dùng generated class.

Ví dụ:

~~~text
GET /orders/order/123
→ OrderController
→ RequestDispatcher.forward(...)
→ /WEB-INF/views/order-detail.jsp
→ HTTP 200 + nội dung chi tiết
~~~

HTTP 200 không đủ nếu nội dung chính bị thiếu. Nên kiểm tra ít nhất một giá trị quan trọng của view.

## 13. Lỗi thường gặp và cách khoanh vùng

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Không nạp được org.apache.jasper.JspC | Thiếu Jasper JAR hoặc classpath sai | Dùng lib từ đúng Tomcat/Jasper |
| JSPC thiếu Servlet/JSP API | Classpath build chưa đủ | Thêm đúng API từ Tomcat mục tiêu |
| Không tìm thấy application class | Chưa compile Java hoặc thiếu WEB-INF/classes | Chạy compile trước, sửa classpath |
| URI taglib không được resolve | Thiếu TLD/JSTL hoặc dùng URI sai thế hệ | Sửa dependency và taglib URI |
| JSP báo lỗi cú pháp | Directive/scriptlet/EL/include sai | Sửa JSP hoặc tag file gốc |
| JSPC pass nhưng runtime lỗi | Artifact hoặc runtime classpath khác build | Kiểm tra WAR và log container |
| Lần đầu request vẫn compile JSP | Pipeline validation-only | Chấp nhận runtime compile hoặc đóng gói precompiled output |
| JSP dưới WEB-INF trả 404 khi truy cập trực tiếp | Cơ chế bảo vệ chuẩn | Test qua controller/forward |
| 500 với JasperException | Lỗi JSP hoặc classpath | Đọc stack trace và Caused by |
| NoSuchMethodError | Dependency version khác lúc compile | Đồng bộ version thư viện |
| Mapping bị trùng | Merge generated XML sai | Kiểm tra web.xml cuối |
| Khởi động chậm | Quét JAR/TLD hoặc khởi tạo ứng dụng | Đo thời gian và kiểm tra JarScanner |
| Lỗi sau nâng cấp Tomcat | javax/jakarta và API không tương thích | Dùng Jasper/dependency đúng dòng Tomcat |

### 13.1. Đọc stack trace của Jasper

Ví dụ:

~~~text
org.apache.jasper.JasperException:
    Unable to compile class for JSP
    An error occurred at line 18 in /WEB-INF/views/order-detail.jsp
~~~

Khi xử lý:

1. Xác định JSP path và line được báo.
2. Xem directive, tag hoặc include ở vị trí tương ứng.
3. Tìm Caused by đầu tiên để xác định lỗi gốc.
4. Đối chiếu application classpath và JSP/Tomcat API.
5. Sửa source/dependency, build lại.
6. Chạy lại JSPC rồi deploy test.

Không sửa generated Java trong thư mục work để che lỗi của JSP nguồn.

## 14. Những lỗi không được bảo đảm phát hiện bằng JSPC

Precompilation tập trung vào translation/compilation. Những lỗi sau vẫn có thể xuất hiện runtime:

- Controller quên đặt model attribute cần thiết.
- EL gọi getter phát sinh exception.
- Dynamic include chọn view chưa được kiểm tra.
- Custom tag handler gọi database và thất bại.
- JNDI Resource thiếu hoặc sai cấu hình.
- Session hoặc quyền truy cập làm flow khác dự kiến.
- CSS/JS/ảnh bị 404 hoặc bị Filter chặn.
- Runtime nạp version JAR khác so với lúc build.
- Dữ liệu null hoặc logic nghiệp vụ sai.
- JSP hoặc template được lựa chọn động từ nguồn ngoài phạm vi JspC.

Do đó, **JSPC pass là một kiểm soát quan trọng nhưng chưa phải điều kiện đủ cho release**.

## 15. Hiệu năng và vận hành

### 15.1. Cold start

Khi output precompiled thực sự được đóng gói, Tomcat có thể tránh một phần chi phí dịch/biên dịch JSP ở request đầu. Tác động thực tế phụ thuộc vào số lượng JSP, cách dùng generated classes và tải hệ thống.

Nếu chỉ chạy validation rồi bỏ output, Tomcat vẫn có thể dịch/biên dịch JSP ở runtime. Đừng kỳ vọng validation-only sẽ tự giảm response time.

### 15.2. TLD scanning

Tomcat có cơ chế quét JAR/TLD để hỗ trợ tag library. Nếu startup chậm, có thể đánh giá JarScanner/JarScanFilter nhưng cần tránh bỏ qua JAR đang cung cấp TLD quan trọng.

Trước khi tối ưu:

- Xác định JAR nào chứa taglib.
- Quan sát startup log và thời gian scan.
- Thay đổi có kiểm soát.
- Chạy lại JSPC và smoke test.
- Xác nhận không phát sinh taglib resolution error.

### 15.3. Quyền ghi runtime

Tomcat có thể cần ghi vào work, temp và log. Precompile không có nghĩa có thể xóa bừa hoặc thay đổi quyền filesystem của các thư mục runtime đang được container sử dụng.

## 16. Thực hành: chuyển lỗi JSP thành lỗi build

Giả sử dự án Orders có ba view:

~~~text
/WEB-INF/views/order-list.jsp
/WEB-INF/views/order-detail.jsp
/WEB-INF/views/error.jsp
~~~

Class **com.example.orders.OrderView** vừa được chuyển thành **com.example.orders.web.OrderView**, nhưng order-detail.jsp vẫn import đường dẫn cũ.

### Khi chưa có JSPC

- Compile Java pass.
- WAR được deploy.
- Trang danh sách hoạt động.
- Người dùng xem chi tiết đơn hàng gặp JasperException.
- Lỗi xảy ra sau phát hành.

### Khi có JSPC validation

- Compile Java và dựng staging webroot.
- JSPC quét order-detail.jsp.
- Import sai gây lỗi compile.
- Pipeline chặn release.
- Developer sửa import và build lại.
- WAR được kiểm chứng trên Tomcat test trước production.

### Tiêu chí hoàn thành

- Cố tình tạo lỗi ở test branch khiến JSPC fail.
- Sửa source khiến JSPC pass.
- WAR cuối chứa đúng các class, JSP, taglib.
- Controller forward đến JSP thành công.
- Không có JasperException ở các request kiểm thử.
- Nếu chọn precompiled runtime, generated class/mapping thực sự nằm trong WAR.

## 17. Checklist trước khi phát hành

- [ ] Xác định Tomcat và JDK mục tiêu.
- [ ] JSP/Servlet/JSTL dùng đúng namespace javax hoặc jakarta.
- [ ] Compile Java hoàn tất trước JSPC.
- [ ] Staged webroot phản ánh WAR cuối.
- [ ] WEB-INF/classes và WEB-INF/lib đầy đủ.
- [ ] Các JSP/JSPX, custom tag và fragment quan trọng được kiểm tra.
- [ ] JSPC failure làm CI fail và có log rõ ràng.
- [ ] Quyết định rõ validation-only hay runtime precompiled.
- [ ] Nếu runtime precompiled, generated class/mapping đã được đóng gói đúng.
- [ ] web.xml cuối không trùng mapping, không mất security Filter.
- [ ] WAR cuối được kiểm tra bằng công cụ đóng gói.
- [ ] Deploy thử trên đúng Tomcat đích.
- [ ] Các trang trong WEB-INF được smoke test qua forward.
- [ ] Test EL, dữ liệu model, session, authorization.
- [ ] CSS/JS/ảnh và Content-Type đúng.
- [ ] Có artifact release trước để rollback.

## 18. Tổng kết

**Biên dịch trước JSP bằng Jasper JspC** là cách phát hiện nhiều lỗi cú pháp, taglib, import và classpath ở thời điểm build thay vì để người dùng production gặp lỗi. Để kết quả có ý nghĩa, JSPC phải sử dụng đúng bản Jasper/Tomcat, cùng hệ Javax hoặc Jakarta, và classpath đại diện cho WAR cuối.

Bốn nguyên tắc cần nhớ:

1. **Validation-only không đồng nghĩa runtime precompiled:** muốn dùng servlet class sinh sẵn cần đóng gói class và mapping phù hợp.
2. **Classpath và Servlet/JSP API phải chính xác:** JSPC pass trên môi trường khác WAR cuối không đủ tin cậy.
3. **Bao phủ các JSP nằm dưới WEB-INF, tag files và include:** không chỉ kiểm tra trang chủ.
4. **Luôn deploy test và smoke test:** nhiều lỗi model, JNDI, security, session và static resource chỉ lộ ra lúc chạy.

Kết hợp JSPC với kiểm tra WAR và kiểm thử trên đúng Tomcat mục tiêu giúp đưa lỗi JSP về sớm, giảm rủi ro phát hành và cải thiện tính lặp lại của quy trình vận hành ứng dụng web Java.

