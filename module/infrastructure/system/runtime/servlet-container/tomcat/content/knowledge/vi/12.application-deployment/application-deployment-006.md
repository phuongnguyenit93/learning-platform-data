# Context path, tên tệp WAR và quy tắc đặt phiên bản

## 1. Mục tiêu bài học

Sau bài này, người học có thể:

- Giải thích Context đại diện cho một web application trong một virtual Host của Tomcat.
- Xác định context path từ tên WAR hoặc thư mục được triển khai tự động.
- Đặt tên WAR cho ứng dụng ở root context, context thông thường và context có nhiều cấp.
- Phân biệt context path, context name, context version và tên artifact của Maven.
- Hiểu quy tắc ##version của Tomcat và cơ chế parallel deployment.
- Giải thích cách Tomcat chọn phiên bản ứng dụng theo session hiện tại.
- Cấu hình Context descriptor và docBase đúng vị trí, tránh triển khai trùng ứng dụng.
- Thiết kế quy tắc đặt tên artifact và phiên bản có thể dự đoán, hỗ trợ rollback và nâng cấp.
- Xử lý lỗi ứng dụng chạy sai URL, trùng context path, sai tên WAR hoặc chọn nhầm phiên bản.

## 2. Context và context path là gì?

Trong Tomcat, Context đại diện cho một web application được chạy bên trong một virtual Host. Mỗi Context có document root, classloader, session manager, cấu hình riêng và tập Servlet mapping của ứng dụng.

Context path là phần đầu của request URI dùng để chọn web application. Ví dụ, nếu ứng dụng được gắn context path /shop, request:

~~~http
GET /shop/orders/123 HTTP/1.1
Host: example.com
~~~

được Catalina chuyển tới Context /shop. Sau đó, các quy tắc Servlet mapping bên trong Context mới chọn Servlet xử lý /orders/123.

Một Host có thể chứa nhiều Context:

~~~text
Engine
└── Host: example.com
    ├── Context: /                 (root application)
    ├── Context: /shop
    ├── Context: /admin
    └── Context: /api
~~~

Tomcat chọn Context bằng cách tìm context path phù hợp dài nhất với request URI. Vì vậy, nếu có /shop và /shop/admin, request /shop/admin/users được chuyển đến Context /shop/admin.

Context path được xác định riêng trong từng Host. Hai virtual Host khác nhau có thể cùng có Context /shop, vì hostname đã phân biệt chúng. Trong cùng một Host, các Context thông thường cần có context name duy nhất; trường hợp cùng context path nhưng khác context version được xử lý bằng parallel deployment.

### 2.1. Root context

Root context là ứng dụng mặc định của một Host. Context path của nó là chuỗi rỗng, không phải ký tự /.

| Thuộc tính | Giá trị của root context |
|---|---|
| Context path | Chuỗi rỗng "" |
| URL gốc | / |
| Tên ứng dụng tự triển khai | ROOT |
| Tên WAR | ROOT.war |
| request.getContextPath() | "" |

Ví dụ, khi ứng dụng được triển khai từ ROOT.war, URL https://example.com/ đi vào ứng dụng đó. Nếu triển khai shop.war, URL tương ứng là https://example.com/shop/.

Không đặt tên root.war nếu mục tiêu là root context. Quy ước của Tomcat yêu cầu tên ROOT viết hoa.

## 3. Tên WAR quyết định context path khi tự triển khai

Khi Host thực hiện deployOnStartup hoặc autoDeploy, Tomcat suy ra context path và context version từ tên file WAR, tên thư mục ứng dụng hoặc tên Context descriptor.

Với một WAR không có context version:

- Bỏ phần mở rộng .war để lấy base file name.
- Nếu tên là ROOT, context path là chuỗi rỗng.
- Nếu tên thông thường, context path là tên đó với dấu / đứng đầu.
- Dấu # trong base file name biểu diễn dấu / trong context path.

Ví dụ:

| Tên file trong appBase | Context path | Context version |
|---|---|---|
| ROOT.war | "" (root) | Không có |
| shop.war | /shop | Không có |
| admin.war | /admin | Không có |
| foo#bar.war | /foo/bar | Không có |
| company#portal.war | /company/portal | Không có |

Tên thư mục ứng dụng đã giải nén được áp dụng cùng quy tắc:

~~~text
webapps/
├── ROOT/
├── shop/
├── admin/
└── company#portal/
~~~

Tomcat có thể triển khai các thư mục này như các web application tương ứng. Khi vừa có WAR vừa có thư mục đã giải nén cùng tên, quy trình startup có thể dùng thời gian sửa đổi để quyết định có giải nén lại từ WAR hay không; vì vậy cần quản lý artifact và thư mục triển khai theo một quy trình nhất quán.

### 3.1. Dấu # trong tên file

Dấu # có ý nghĩa đặc biệt trong tên base file của Tomcat: nó đại diện cho dấu / của context path.

~~~text
Tên WAR:       sales#report.war
Context path:  /sales/report
URL:           https://example.com/sales/report/
~~~

Đây là quy tắc tên file trên filesystem, không phải cách viết URL. Trong URL, dấu # thường bắt đầu fragment của trình duyệt; không thay dấu / bằng # khi người dùng truy cập ứng dụng.

### 3.2. Tên WAR chứa phiên bản Maven không tự động là parallel deployment

Một lỗi đặt tên phổ biến là dùng tên artifact có version như:

~~~text
shop-1.2.3.war
~~~

Khi Tomcat tự triển khai file này trong appBase, context path sẽ là:

~~~text
/shop-1.2.3
~~~

Tomcat không tự hiểu dấu gạch nối và chuỗi 1.2.3 là version của ứng dụng. Để triển khai nhiều phiên bản tại cùng context path /shop, quy ước dành riêng của Tomcat là:

~~~text
shop##1.2.3.war
~~~

Khi đó:

- Context path là /shop.
- Context version là chuỗi 1.2.3.
- Context name nội bộ là /shop##1.2.3.

Hãy phân biệt tên artifact dùng trong Maven/repository với tên triển khai mà Tomcat dùng để xác định context.

## 4. Quy tắc tên Context descriptor

Tomcat cũng có thể tạo Context từ một file cấu hình XML. Tên file descriptor tuân theo quy tắc tương tự tên WAR:

| Context descriptor | Context path |
|---|---|
| ROOT.xml | "" (root) |
| shop.xml | /shop |
| foo#bar.xml | /foo/bar |
| shop##1.2.3.xml | /shop, version 1.2.3 |
| foo#bar##1.2.3.xml | /foo/bar, version 1.2.3 |
| ROOT##1.2.3.xml | "" (root), version 1.2.3 |

Vị trí thường dùng cho Context descriptor riêng là:

~~~text
$CATALINA_BASE/conf/[engine-name]/[host-name]/
~~~

Ví dụ với Engine Catalina và Host localhost:

~~~text
$CATALINA_BASE/conf/Catalina/localhost/shop.xml
~~~

Nội dung file có thể khai báo docBase và các cấu hình Context:

~~~xml
<Context
    docBase="/srv/tomcat-apps/shop.war"
    reloadable="false">
    <!-- Resource, Valve hoặc cấu hình riêng của ứng dụng -->
</Context>
~~~

Trong ví dụ này, tên shop.xml xác định context path /shop; docBase xác định vị trí WAR được triển khai. Đường dẫn docBase có thể là đường dẫn tuyệt đối hoặc đường dẫn tương đối với appBase của Host.

### 4.1. META-INF/context.xml không quyết định context path trong auto deployment

WAR có thể chứa:

~~~text
META-INF/context.xml
~~~

File này dùng để đóng gói cấu hình Tomcat riêng cho ứng dụng, chẳng hạn Resource hoặc Valve. Khi Host tự triển khai WAR từ appBase bằng autoDeploy hoặc deployOnStartup, context path được suy ra từ tên WAR. Không dựa vào thuộc tính path trong META-INF/context.xml để đổi tên URL.

Ví dụ, WAR tên shop.war vẫn được tự triển khai thành /shop, dù file META-INF/context.xml có khai báo một giá trị path khác. Vì vậy, không đặt thuộc tính path trong Context descriptor nhúng để cố thay đổi context path của WAR tự triển khai.

### 4.2. Tránh triển khai trùng khi dùng docBase

Nếu Context descriptor bên ngoài trỏ tới một WAR hoặc thư mục nằm trong appBase, trong khi Host vẫn bật autoDeploy hoặc deployOnStartup, Tomcat có thể phát hiện cùng artifact như một ứng dụng độc lập và tạo ra tình huống triển khai trùng.

Khi context path cần khác tên file WAR, có hai hướng cấu hình được tài liệu Tomcat nêu:

1. Tắt autoDeploy và deployOnStartup, sau đó khai báo Context tường minh trong server.xml.
2. Đặt WAR/thư mục ở ngoài appBase và dùng Context descriptor bên ngoài có docBase trỏ tới artifact đó.

Trong vận hành thông thường, nên ưu tiên cách dùng tên WAR khớp context path để quy trình tự triển khai dễ dự đoán. Không khai báo <Context> trực tiếp trong server.xml nếu không có lý do đặc biệt; thay đổi Context khi đó gắn chặt với cấu hình server chính và có thể cần restart Tomcat.

## 5. Context path và các thuộc tính Servlet

Trong Servlet, có thể lấy context path của request bằng:

~~~java
String contextPath = request.getContextPath();
~~~

Một số giá trị:

| URL được gọi | request.getContextPath() |
|---|---|
| /shop/orders/123 | /shop |
| /admin/users | /admin |
| /orders/123 trong root application | "" |

Các API liên quan:

~~~java
String contextPath = request.getContextPath();
String requestUri = request.getRequestURI();
String servletPath = request.getServletPath();
String pathInfo = request.getPathInfo();
~~~

- getContextPath() trả context path của web application, không gồm servlet path.
- getRequestURI() trả URI của request.
- getServletPath() trả phần path được ánh xạ tới Servlet.
- getPathInfo() trả phần path bổ sung nếu mapping và request có phần đó.

Không nối cố định /shop vào URL trong JSP hoặc Java. Hãy lấy context path từ request hoặc ServletContext để ứng dụng có thể được triển khai ở root context hoặc dưới một path khác.

Ví dụ tạo URL trong JSP:

~~~jsp
<a href="${pageContext.request.contextPath}/orders">Đơn hàng</a>
~~~

Ví dụ tạo URL trong Servlet:

~~~java
String ordersUrl = request.getContextPath() + "/orders";
response.sendRedirect(response.encodeRedirectURL(ordersUrl));
~~~

encodeRedirectURL() cho phép container áp dụng cơ chế viết lại URL session nếu cần, ví dụ khi client không hỗ trợ cookie và ứng dụng dùng URL rewriting.

## 6. Context version và parallel deployment

Tomcat hỗ trợ triển khai nhiều phiên bản của cùng một web application tại cùng context path. Tính năng này gọi là parallel deployment.

Ví dụ, trong appBase có:

~~~text
webapps/
├── shop##001.war
├── shop##002.war
└── shop##003.war
~~~

Cả ba artifact đều có context path /shop, nhưng có context version lần lượt là 001, 002 và 003.

Quy tắc này cũng áp dụng cho context nhiều cấp và root context:

| Tên WAR | Context path | Context version |
|---|---|---|
| foo#bar##42.war | /foo/bar | 42 |
| ROOT##42.war | "" (root) | 42 |

Tomcat có thể chạy đồng thời nhiều phiên bản. Điều này hỗ trợ phát hành phiên bản mới trong khi các session đang hoạt động ở phiên bản cũ vẫn tiếp tục được phục vụ.

### 6.1. Cách Tomcat chọn phiên bản cho request

Quy tắc chọn Context version dựa trên session:

1. Nếu request không có thông tin session, Tomcat chọn phiên bản mới nhất.
2. Nếu request có thông tin session, Tomcat kiểm tra Session Manager của từng phiên bản để tìm session tương ứng.
3. Nếu tìm thấy session trong một phiên bản cũ, request được chuyển tới phiên bản đó.
4. Nếu có session nhưng không phiên bản nào còn session tương ứng, request được chuyển tới phiên bản mới nhất.

~~~mermaid
flowchart TD
    A[Request tới /shop] --> B{Có session ID?}
    B -->|Không| C[Chọn context version mới nhất]
    B -->|Có| D[Tìm session trong từng version]
    D --> E{Có session khớp?}
    E -->|Có| F[Chọn version sở hữu session]
    E -->|Không| C
    C --> G[Xử lý request]
    F --> G
~~~

Ví dụ:

- Người dùng mới truy cập /shop sau khi shop##003.war đã được triển khai sẽ vào version 003.
- Người dùng đã có session trong version 002 tiếp tục được phục vụ bởi version 002.
- Khi session cũ hết hạn hoặc không còn được tìm thấy, request tiếp theo sẽ được chuyển tới version mới nhất.

Điều này giảm gián đoạn đối với người dùng đang có session. Nó không tự động chuyển trạng thái session hoặc dữ liệu đang xử lý từ code cũ sang code mới. Ứng dụng vẫn phải thiết kế session tương thích, thời gian timeout hợp lý và xử lý dữ liệu bền vững ở database/queue.

### 6.2. Quy tắc đặt context version

Phần version sau ## được Tomcat xem là một chuỗi (String). Tomcat so sánh chuỗi để xác định thứ tự version; nó không phân tích semantic version hoặc số nguyên theo cách của Maven.

Ví dụ thứ tự chuỗi:

~~~text
shop.war          -> version rỗng
shop##11.war      -> version "11"
shop##2.war       -> version "2"
~~~

Theo so sánh chuỗi, version rỗng đứng trước "11", và "11" đứng trước "2". Vì vậy, nếu dùng version thuần số, hãy thêm số 0 ở đầu:

~~~text
shop##0002.war
shop##0011.war
shop##0012.war
~~~

Nếu dùng ngày giờ, định dạng cố định từ lớn đến nhỏ như yyyyMMdd-HHmmss giúp thứ tự chuỗi trùng với thứ tự thời gian:

~~~text
shop##20261128-090000.war
shop##20261128-103000.war
shop##20261129-080000.war
~~~

Chọn một quy tắc duy nhất cho toàn bộ pipeline. Không trộn số không padding, semantic version và timestamp tùy ý vì thứ tự latest có thể khác kỳ vọng của nhóm phát hành.

### 6.3. Version rỗng và version có tên

Artifact shop.war có context version rỗng. Khi triển khai song song với shop##0001.war, shop##0002.war, version rỗng được xem là phiên bản cũ hơn các version có tên.

Nếu bắt đầu sử dụng parallel deployment, nên áp dụng quy ước ##version nhất quán cho tất cả bản phát hành mới. Tránh để một artifact không version tồn tại lâu trong appBase vì nó có thể làm quy trình rollout khó hiểu.

### 6.4. Xác định version đang chạy trong ứng dụng

Tomcat cung cấp Context attribute riêng:

~~~java
String webappVersion = (String) request.getServletContext()
        .getAttribute("org.apache.catalina.webappVersion");
~~~

Giá trị này phản ánh context version do Tomcat sử dụng. Nó hữu ích để đưa vào health endpoint, log hoặc response header nội bộ khi cần xác minh request đang chạy ở phiên bản nào.

Đây là thuộc tính riêng của Tomcat, không phải API chuẩn của Jakarta Servlet. Nếu ứng dụng cần chạy trên nhiều Servlet container, nên cung cấp thêm application build version riêng trong metadata của ứng dụng.

## 7. Phân biệt các loại version

Trong quy trình build và deploy, có thể tồn tại nhiều loại version:

| Loại version | Ví dụ | Dùng để làm gì? |
|---|---|---|
| Maven project version | 1.2.3 trong pom.xml | Quản lý artifact trong build và repository |
| WAR file name | shop-1.2.3.war | Tên file artifact; khi auto deploy, phần tên này ảnh hưởng context path |
| Tomcat context version | shop##00123.war | Phân biệt các phiên bản chạy song song tại cùng context path |
| Git commit/build ID | a1b2c3d hoặc build number | Truy vết source code tạo artifact |
| Application version | 1.2.3+build.45 | Hiển thị phiên bản nghiệp vụ/build trong log hoặc health endpoint |

Các giá trị này có thể liên hệ với nhau nhưng không tự động đồng nhất. Ví dụ, artifact Maven shop-app:1.2.3 có thể được đóng gói và đổi tên thành shop##20261128-001.war khi triển khai parallel deployment. Context path vẫn là /shop, còn application version vẫn có thể là 1.2.3.

## 8. Đặt tên artifact với Maven

Maven mặc định thường tạo tên WAR theo dạng:

~~~text
artifactId-version.war
~~~

Ví dụ:

~~~xml
<groupId>com.example</groupId>
<artifactId>shop</artifactId>
<version>1.2.3</version>
<packaging>war</packaging>
~~~

Artifact có thể được tạo thành:

~~~text
target/shop-1.2.3.war
~~~

Nếu đưa nguyên file này vào appBase để Tomcat tự triển khai, context path sẽ là /shop-1.2.3. Nếu mục tiêu là context path ổn định /shop, có thể cấu hình finalName:

~~~xml
<build>
    <finalName>shop</finalName>
</build>
~~~

Khi đó artifact đầu ra là target/shop.war.

Nếu cần parallel deployment, pipeline có thể đổi tên artifact đã build thành:

~~~text
shop##20261128-001.war
~~~

Việc đổi tên triển khai không làm thay đổi Maven coordinates của artifact trong repository. Hãy lưu checksum và metadata build để truy ngược WAR triển khai về đúng artifact nguồn.

## 9. Cấu hình Host ảnh hưởng quá trình deploy

Các thuộc tính Host quan trọng:

| Thuộc tính | Vai trò |
|---|---|
| appBase | Thư mục chứa WAR và thư mục web application để Host tự triển khai |
| deployOnStartup | Triển khai ứng dụng từ appBase khi Tomcat khởi động |
| autoDeploy | Theo dõi và triển khai/thay đổi ứng dụng khi Tomcat đang chạy |
| unpackWARs | Có giải nén WAR thành thư mục ứng dụng hay không |
| undeployOldVersions | Cho phép loại bỏ các phiên bản cũ của parallel deployment khi không còn được sử dụng theo quy tắc của Host |

Ví dụ:

~~~xml
<Host
    name="localhost"
    appBase="webapps"
    deployOnStartup="true"
    autoDeploy="true"
    unpackWARs="true">
    <!-- Valve và cấu hình Host -->
</Host>
~~~

Với cấu hình này, WAR trong webapps được triển khai khi Tomcat khởi động và Host có thể theo dõi thay đổi khi đang chạy. Khi triển khai một WAR mới, Tomcat có thể giải nén WAR và cập nhật thư mục ứng dụng tương ứng.

Trong production, hãy quyết định rõ ai chịu trách nhiệm deploy: pipeline, Tomcat autoDeploy hay công cụ quản trị. Nếu pipeline đã kiểm soát thời điểm phát hành và restart, có thể chọn cấu hình Host phù hợp để tránh một lần copy file chưa hoàn tất bị nhận diện là bản deploy mới.

### 9.1. Không sửa trực tiếp thư mục đã giải nén khi WAR là nguồn triển khai

Nếu unpackWARs=true và có shop.war, thư mục shop/ thường là bản giải nén của WAR. Khi WAR mới hơn thư mục, Tomcat có thể xóa thư mục cũ và giải nén lại từ WAR.

Do đó, không sửa file trực tiếp trong thư mục đã giải nén rồi xem đó là bản phát hành bền vững. Hãy sửa source, build WAR mới và triển khai artifact. Nếu cần quản lý ứng dụng dạng exploded directory, hãy thiết kế quy trình riêng và không để một WAR khác cùng tên ghi đè nó.

## 10. Ví dụ triển khai theo từng trường hợp

### 10.1. Một ứng dụng với URL ổn định

Mục tiêu: triển khai shop tại /shop.

Build WAR:

~~~text
shop.war
~~~

Đặt vào:

~~~text
$CATALINA_BASE/webapps/shop.war
~~~

Kết quả:

- Context path: /shop.
- URL: https://example.com/shop/.
- Context version: rỗng.

### 10.2. Ứng dụng tại root domain

Mục tiêu: ứng dụng chính phục vụ https://example.com/.

Tên WAR:

~~~text
ROOT.war
~~~

Đặt vào appBase của Host. Context path là chuỗi rỗng, nên request / được xử lý bởi ứng dụng này.

### 10.3. Context path nhiều cấp

Mục tiêu: triển khai ứng dụng tại /company/portal.

Tên WAR:

~~~text
company#portal.war
~~~

Tomcat diễn giải dấu # trong base file name thành dấu / của context path. Không đặt file là company/portal.war trong appBase nếu muốn biểu diễn context path theo quy tắc tên file của Tomcat.

### 10.4. Triển khai song song hai phiên bản

Mục tiêu: giữ session của bản cũ và chuyển người dùng mới sang bản mới tại /shop.

Đặt hai WAR:

~~~text
shop##20261128-001.war
shop##20261128-002.war
~~~

Tomcat chọn version 20261128-002 cho request mới không có session; session còn hiệu lực thuộc version cũ vẫn có thể tiếp tục được xử lý ở version 20261128-001.

Sau khi rollout hoàn tất, theo dõi session cũ và cấu hình undeployOldVersions theo chính sách vận hành. Không xóa WAR hoặc thư mục version cũ bằng tay khi Context đó vẫn còn phục vụ session.

## 11. Kiểm tra context path và version từ ứng dụng

Có thể thêm endpoint health nội bộ để hiển thị context path và version:

~~~java
import jakarta.servlet.ServletContext;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;

public class DeploymentInfoServlet extends HttpServlet {
    @Override
    protected void doGet(
            HttpServletRequest request,
            HttpServletResponse response
    ) throws IOException {
        ServletContext context = request.getServletContext();
        String contextPath = request.getContextPath();
        String contextVersion = (String) context.getAttribute(
                "org.apache.catalina.webappVersion");

        response.setContentType("text/plain;charset=UTF-8");
        response.getWriter().printf(
                "contextPath=%s%ncontextVersion=%s%n",
                contextPath,
                contextVersion);
    }
}
~~~

Endpoint này giúp xác minh tên WAR được diễn giải đúng và request đang vào version nào. Không công khai thông tin build chi tiết, commit nội bộ hoặc đường dẫn filesystem ra endpoint public nếu không có nhu cầu.

## 12. Troubleshooting

| Triệu chứng | Nguyên nhân có thể có | Hướng kiểm tra |
|---|---|---|
| Truy cập /shop nhưng nhận 404 | WAR được đặt tên khác hoặc nằm sai appBase | Kiểm tra tên WAR, Host appBase và log deploy |
| Ứng dụng xuất hiện ở /shop-1.2.3 | Dùng tên shop-1.2.3.war và Tomcat xem toàn bộ base name là context path | Đổi tên thành shop.war hoặc shop##1.2.3.war theo mục tiêu |
| Ứng dụng chạy ở root ngoài dự kiến | WAR hoặc thư mục tên ROOT | Kiểm tra artifact trong appBase và Context descriptor |
| Context nhiều cấp không hoạt động | Dùng dấu / hoặc tên file không theo quy tắc # | Dùng foo#bar.war cho /foo/bar |
| Tomcat chọn nhầm version mới nhất | Version string được so sánh theo thứ tự từ điển | Kiểm tra padding hoặc chuẩn hóa timestamp/version |
| Người dùng cũ vẫn chạy code cũ sau deploy | Session của họ vẫn được tìm thấy ở Context version cũ | Kiểm tra session, cookie và parallel deployment |
| Người dùng mới vào bản cũ | Version suffix không có thứ tự chuỗi như mong đợi hoặc artifact mới chưa deploy | Kiểm tra tên file, log Host và version endpoint |
| Context descriptor bị triển khai hai lần | WAR trong appBase đồng thời được tham chiếu bởi Context descriptor khác tên | Kiểm tra appBase, docBase, autoDeploy và deployOnStartup |
| Thuộc tính path trong META-INF/context.xml không đổi URL | Tên WAR quyết định context path trong auto deployment | Đổi tên WAR hoặc dùng cơ chế Context descriptor phù hợp |
| WAR mới không được cập nhật | autoDeploy tắt, deployOnStartup chỉ chạy lúc startup hoặc file chưa được nhận diện | Kiểm tra Host settings, thời gian file và log deploy |
| Thư mục exploded bị ghi đè | WAR cùng tên mới hơn thư mục đã giải nén | Triển khai từ WAR hoặc quản lý exploded directory riêng |
| Context descriptor báo docBase không tồn tại | Đường dẫn sai, service user không đọc được hoặc docBase tương đối với appBase khác dự kiến | Kiểm tra đường dẫn, quyền filesystem và Host appBase |

Khi điều tra, ghi lại tên WAR chính xác, context path kỳ vọng, Host, appBase, docBase, autoDeploy, deployOnStartup, context version và session cookie. Chỉ nhìn URL hoặc tên artifact Maven là chưa đủ để kết luận Tomcat đã triển khai đúng Context.

## 13. Quy trình đặt tên và phát hành khuyến nghị

1. Chọn context path ổn định theo sản phẩm, ví dụ /shop, /admin hoặc root.
2. Chọn tên WAR khớp context path: shop.war, admin.war hoặc ROOT.war.
3. Giữ Maven version trong metadata/artifact repository; không để hậu tố version thông thường vô tình thay đổi context path.
4. Nếu cần parallel deployment, thêm ## và một context version có thứ tự chuỗi ổn định.
5. Với version số, dùng zero-padding; với timestamp, dùng định dạng cố định như yyyyMMdd-HHmmss.
6. Gắn checksum và build metadata để truy nguyên artifact đã deploy.
7. Đưa artifact vào đúng appBase hoặc dùng Context descriptor có docBase rõ ràng.
8. Tránh triển khai trùng giữa appBase và Context descriptor.
9. Xác minh context path và context version bằng log hoặc endpoint nội bộ sau deploy.
10. Theo dõi session cũ trước khi undeploy phiên bản trước.
11. Giữ artifact trước đó và quy trình rollback đã được thử nghiệm.
12. Đồng bộ quy tắc tên WAR giữa môi trường development, staging và production.

## 14. Kết luận

Trong Tomcat, tên WAR và tên Context descriptor có thể quyết định context path khi Host tự triển khai. ROOT.war đại diện root context; dấu # biểu diễn dấu / trong context path nhiều cấp. Tên artifact như shop-1.2.3.war không tự mang ý nghĩa version của Tomcat và sẽ tạo context path /shop-1.2.3.

Parallel deployment dùng hậu tố ##version để triển khai nhiều phiên bản tại cùng context path. Tomcat so sánh version như chuỗi, chọn phiên bản mới nhất cho request không có session và tiếp tục định tuyến session cũ tới version còn giữ session tương ứng. Vì vậy, quy tắc đặt version cần ổn định, có padding hoặc timestamp chuẩn hóa.

Hãy tách bạch Maven artifact version, Tomcat context version và context path. Khi triển khai, xác minh tên WAR, Host appBase, Context descriptor và docBase cùng nhau. Một quy ước tên nhất quán giúp URL không đổi qua các lần phát hành, hỗ trợ rollout có session và làm rollback dễ kiểm soát.

## 15. Tài liệu tham khảo chính thức

- Apache Tomcat 10.1 - The Context Container: https://tomcat.apache.org/tomcat-10.1-doc/config/context
- Apache Tomcat 10.1 - Tomcat Web Application Deployment: https://tomcat.apache.org/tomcat-10.1-doc/deployer-howto.html
- Apache Tomcat 10.1 - Manager App How-To: https://tomcat.apache.org/tomcat-10.1-doc/manager-howto.html
- Apache Tomcat 10.1 - Application Developer's Guide: Deployment: https://tomcat.apache.org/tomcat-10.1-doc/appdev/deployment.html
- Apache Tomcat 10.1 - Context API: https://tomcat.apache.org/tomcat-10.1-doc/api/org/apache/catalina/Context.html
