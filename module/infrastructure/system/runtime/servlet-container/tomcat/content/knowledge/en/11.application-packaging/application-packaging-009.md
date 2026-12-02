# Chọn context path và ứng dụng ROOT

Khi triển khai một ứng dụng web lên Apache Tomcat, một quyết định quan trọng là ứng dụng sẽ được truy cập qua URL nào. Tomcat gọi phần đường dẫn dùng để chọn một web application là **context path**. Một ứng dụng có thể được đặt dưới một đường dẫn như `/shop`, hoặc trở thành ứng dụng mặc định của một virtual host thông qua **ROOT context**.

Việc chọn đúng context path ảnh hưởng đến URL public, servlet mapping, redirect, cookie session, reverse proxy và cách Tomcat tìm ứng dụng từ WAR hoặc thư mục đã giải nén. Tomcat thường suy ra context path từ tên file triển khai, vì vậy cần hiểu quy tắc đặt tên trước khi đưa WAR vào appBase.

## 1. Context và context path là gì?

### 1.1. Context đại diện cho một web application

Trong kiến trúc Catalina, mỗi web application chạy trong một Context. Context quản lý cấu hình và tài nguyên của ứng dụng như:

- Web application class loader.
- Servlet, Filter và Listener.
- ServletContext.
- Session manager.
- Tài nguyên JNDI và các cấu hình riêng của ứng dụng.
- Document base chứa nội dung web application.

Context là khái niệm ở phía Tomcat. Một ứng dụng Java web có thể được đóng gói thành WAR hoặc triển khai dưới dạng thư mục đã giải nén.

### 1.2. Context path xác định ứng dụng từ request URI

Tomcat chọn Host theo thông tin host của request, sau đó chọn Context phù hợp dựa trên context path. Trong một Host, Tomcat so khớp prefix dài nhất phù hợp với request URI.

Ví dụ có ba ứng dụng:

| Ứng dụng | Context path | URL ví dụ |
|---|---|---|
| Cửa hàng | `/shop` | `https://example.com/shop/products` |
| Quản trị | `/admin` | `https://example.com/admin/users` |
| Trang mặc định | Chuỗi rỗng | `https://example.com/` |

Với request `/shop/products/42`, Tomcat chọn Context `/shop`. Phần đường dẫn còn lại được xử lý bên trong ứng dụng theo servlet mapping, filter mapping và các quy tắc web application.

Nếu có Context `/shop` và `/shop/api`, request `/shop/api/orders` được chọn vào Context `/shop/api` vì đây là prefix cụ thể hơn.

### 1.3. Context path khác servlet mapping

Context path chọn web application. Servlet mapping chọn servlet bên trong web application.

Ví dụ:

- Context path: `/shop`
- Servlet mapping: `/orders/*`
- URL đầy đủ: `/shop/orders/123`

Nếu ứng dụng là ROOT context, context path có giá trị chuỗi rỗng. Cùng servlet mapping `/orders/*` sẽ nhận URL `/orders/123`.

Không nhầm context path với:

- Tên WAR.
- Tên servlet.
- Welcome file như index.html.
- Đường dẫn thư mục chứa source code.
- Prefix URL mà reverse proxy tự thêm vào.

### 1.4. ROOT context có nghĩa gì?

ROOT là tên đặc biệt Tomcat dùng cho web application mặc định của một Host. Context path của ứng dụng này là chuỗi rỗng. Context mặc định nhận các request không khớp context path cụ thể nào khác trong cùng Host.

Ví dụ:

~~~text
https://example.com/          -> ROOT context
https://example.com/shop      -> /shop context
https://example.com/admin     -> /admin context
~~~

Trong cấu hình và API, context path của ROOT là chuỗi rỗng `""`. Trên URL, người dùng vẫn truy cập bằng dấu `/` ở root của website.

ROOT context chỉ là ứng dụng mặc định của một Host cụ thể. Nếu Tomcat có nhiều virtual host, mỗi Host có thể có ROOT application riêng.

## 2. Tomcat ánh xạ tên WAR thành context path

### 2.1. Quy tắc đặt tên cơ bản

Khi Host triển khai ứng dụng từ appBase bằng deployOnStartup hoặc autoDeploy, Tomcat suy ra context path từ tên file WAR hoặc tên thư mục.

| Tên trong appBase | Context path |
|---|---|
| `shop.war` | `/shop` |
| `shop/` | `/shop` |
| `admin.war` | `/admin` |
| `ROOT.war` | Chuỗi rỗng |
| `ROOT/` | Chuỗi rỗng |

Tên `ROOT` phải viết hoa. Tên file WAR không cần chứa context path dưới dạng một thuộc tính riêng.

Ví dụ appBase mặc định:

~~~text
$CATALINA_BASE/
└── webapps/
    ├── ROOT.war
    ├── shop.war
    └── admin.war
~~~

Tomcat sẽ triển khai ba ứng dụng tương ứng với ROOT, `/shop` và `/admin`, nếu cấu hình Host cho phép deploy các ứng dụng đó.

### 2.2. Context path nhiều cấp

Tomcat dùng ký tự `#` trong tên file để biểu diễn dấu `/` bên trong context path.

| Tên file hoặc thư mục | Context path |
|---|---|
| `company#portal.war` | `/company/portal` |
| `api#v1.war` | `/api/v1` |
| `department#reports.war` | `/department/reports` |

Ví dụ:

~~~text
webapps/
├── company#portal.war
└── api#v1.war
~~~

Các URL tương ứng:

~~~text
https://example.com/company/portal/
https://example.com/api/v1/
~~~

Không tạo thư mục lồng nhau `company/portal` trong appBase để biểu diễn context path nhiều cấp. Theo quy tắc triển khai Tomcat, phần `/` bên trong context path được mã hóa thành `#` trong base file name.

### 2.3. Tên file ROOT là trường hợp đặc biệt

Nếu muốn ứng dụng nhận request ở root của Host, hãy dùng tên chính xác `ROOT.war` hoặc thư mục `ROOT`.

Ví dụ:

~~~text
webapps/
├── ROOT.war
├── shop.war
└── docs.war
~~~

Kết quả:

- `ROOT.war` xử lý `/`.
- `shop.war` xử lý `/shop`.
- `docs.war` xử lý `/docs`.

Tên `root.war`, `Root.war` hoặc `default.war` không biểu thị ROOT theo quy tắc tên đặc biệt. Chúng có thể được suy ra thành các context path khác tùy tên file.

### 2.4. Quy tắc tên có phiên bản

Tomcat hỗ trợ parallel deployment bằng cách thêm dấu phân cách `##` và một version identifier vào tên ứng dụng.

Ví dụ:

~~~text
webapps/
├── catalog##001.war
├── catalog##002.war
└── catalog##003.war
~~~

Cả ba WAR có cùng context path `/catalog` nhưng có context version khác nhau. Tomcat có thể giữ nhiều phiên bản cùng triển khai trong thời gian chuyển đổi, tùy session và cấu hình Host.

Một số ví dụ khác:

| Tên file | Context path | Version |
|---|---|---|
| `catalog##001.war` | `/catalog` | `001` |
| `catalog##002.war` | `/catalog` | `002` |
| `ROOT##2026-11.war` | Chuỗi rỗng | `2026-11` |
| `api#v1##003.war` | `/api/v1` | `003` |

Version được xử lý như chuỗi ký tự. Nếu dùng version dạng số, nên zero-pad để thứ tự so sánh theo chuỗi phù hợp với thứ tự mong muốn. Ví dụ `002` và `011` rõ ràng hơn `2` và `11` khi sắp xếp theo chuỗi.

Tomcat có thể định tuyến request tới phiên bản ứng dụng phù hợp theo session hiện có; request không có session phù hợp được xử lý theo phiên bản mới nhất theo quy tắc parallel deployment. Thuộc tính Host `undeployOldVersions` có thể được dùng để dọn các phiên bản cũ khi không còn được sử dụng.

Parallel deployment không phải cơ chế thay thế cho quy trình phát hành và rollback. Cần kiểm thử tương thích session, cookie, dữ liệu database và khả năng chạy song song giữa hai phiên bản.

## 3. Triển khai ROOT application

### 3.1. Dùng ROOT.war trong appBase

Cách đơn giản là đặt WAR tên ROOT.war trong appBase của Host.

Ví dụ:

~~~text
$CATALINA_BASE/webapps/ROOT.war
~~~

Nếu Host mặc định có appBase là `$CATALINA_BASE/webapps`, Tomcat có thể tự triển khai WAR này khi deployOnStartup hoặc autoDeploy được bật.

URL:

~~~text
http://localhost:8080/
~~~

Nếu ứng dụng có servlet mapping `/home`, URL sẽ là:

~~~text
http://localhost:8080/home
~~~

Context path của ROOT vẫn là chuỗi rỗng. `/home` là đường dẫn bên trong ứng dụng.

### 3.2. Dùng thư mục ROOT đã giải nén

Có thể triển khai trực tiếp thư mục:

~~~text
$CATALINA_BASE/webapps/ROOT/
├── index.html
├── assets/
├── WEB-INF/
│   ├── web.xml
│   ├── classes/
│   └── lib/
└── META-INF/
~~~

Cách này thường hữu ích khi phát triển hoặc khi quy trình triển khai quản lý thư mục đã giải nén.

Nếu Host bật unpackWARs, Tomcat có thể giải nén ROOT.war thành thư mục ROOT. Tùy cấu hình, ứng dụng có thể chạy trực tiếp từ WAR hoặc từ thư mục đã unpack.

Không chỉnh sửa thư mục được Tomcat tự giải nén trong lúc ứng dụng đang chạy như một phương pháp phát hành. Hãy tạo artifact mới, triển khai theo quy trình rõ ràng và để Tomcat quản lý document base.

### 3.3. Thay ứng dụng ROOT mặc định

Một bản cài Tomcat có thể đã có ứng dụng ROOT mẫu trong webapps. Khi muốn dùng ROOT.war của mình, cần kiểm tra:

- Có thư mục `webapps/ROOT` cũ không.
- Có `webapps/ROOT.war` cũ không.
- Có Context descriptor `conf/Catalina/localhost/ROOT.xml` không.
- Host có đang dùng appBase khác không.
- Có deployment nào khác đã chiếm context path rỗng không.

Không nên chép đè hoặc xóa trực tiếp dữ liệu đang chạy mà chưa xác định ứng dụng nào sở hữu Context. Sao lưu và triển khai theo quy trình vận hành của instance.

### 3.4. ROOT của từng virtual host là độc lập

Một Tomcat có thể cấu hình nhiều Host:

~~~xml
<Engine name="Catalina" defaultHost="www.example.com">

    <Host name="www.example.com"
          appBase="webapps/www"
          autoDeploy="true"
          deployOnStartup="true" />

    <Host name="api.example.com"
          appBase="webapps/api"
          autoDeploy="true"
          deployOnStartup="true" />

</Engine>
~~~

Mỗi Host có appBase và bộ Context riêng. Có thể triển khai:

~~~text
webapps/
├── www/
│   └── ROOT.war
└── api/
    └── ROOT.war
~~~

Khi request có Host header `www.example.com`, Tomcat chọn Host tương ứng rồi dùng ROOT của Host đó. Request tới `api.example.com` có thể được xử lý bởi ROOT khác.

Nếu request Host header không khớp Host nào, Tomcat sử dụng defaultHost theo cấu hình Engine. Vì vậy, cần kiểm tra defaultHost và DNS/Host header khi thấy ứng dụng ROOT không đúng được hiển thị.

## 4. appBase, docBase và vị trí triển khai

### 4.1. appBase là nơi Host tìm ứng dụng

Mỗi Host có thuộc tính appBase. Giá trị mặc định thường là `webapps`, được phân giải tương đối với CATALINA_BASE.

Ví dụ:

~~~xml
<Host name="www.example.com"
      appBase="webapps/www"
      autoDeploy="true"
      deployOnStartup="true"
      unpackWARs="true" />
~~~

Trong ví dụ, Tomcat tìm WAR và thư mục ứng dụng dưới:

~~~text
$CATALINA_BASE/webapps/www/
~~~

appBase là thư mục triển khai của Host. Không đặt file log, backup, source code không liên quan hoặc file upload của người dùng vào appBase.

### 4.2. docBase là document base của một Context

docBase chỉ tới WAR hoặc thư mục chứa web application thực tế. Với ứng dụng triển khai từ appBase, Tomcat có thể suy ra docBase từ file WAR hoặc thư mục.

Không cần thêm một Context thủ công chỉ để trỏ tới WAR đã nằm trong appBase và đã được Tomcat tự phát hiện.

Nếu khai báo docBase trong Context descriptor, cần hiểu quy tắc vị trí và tránh triển khai trùng. Đặc biệt, không đặt docBase của một Context trùng với chính appBase của Host.

### 4.3. Khi cần context path khác tên file

Thông thường, nên đặt tên WAR theo context path mong muốn. Nếu cần một context path không liên quan đến tên WAR, Tomcat khuyến nghị đặt WAR hoặc thư mục ứng dụng ngoài appBase và dùng Context descriptor bên ngoài có docBase trỏ tới vị trí đó.

Ví dụ:

~~~text
$CATALINA_BASE/
├── conf/
│   └── Catalina/
│       └── localhost/
│           └── storefront.xml
└── external-apps/
    └── release-2026/
        └── storefront.war
~~~

Nội dung `storefront.xml`:

~~~xml
<Context docBase="/srv/tomcat/external-apps/release-2026/storefront.war">
</Context>
~~~

Tên descriptor `storefront.xml` quyết định context path `/storefront`. docBase chỉ tới WAR thực tế.

Đường dẫn trên là ví dụ Linux. Trên Windows, dùng đường dẫn tuyệt đối hợp lệ theo môi trường và bảo đảm tài khoản chạy Tomcat có quyền đọc.

Nếu app nằm trong appBase và được autoDeploy, không tùy tiện dùng tên descriptor khác để ánh xạ lại cùng WAR. Điều này có thể gây double deployment hoặc lỗi context path trùng.

### 4.4. Không lạm dụng Context trong server.xml

Có thể khai báo Context trực tiếp trong server.xml, nhưng đây không phải cách khuyến nghị cho cấu hình ứng dụng thông thường. Cấu hình đó gắn ứng dụng với cấu hình khởi động của Server và khiến thay đổi Context thường cần restart Tomcat.

Các lựa chọn thường dễ quản lý hơn:

- WAR hoặc thư mục trong appBase.
- Context descriptor trong `conf/[engine]/[host]/`.
- META-INF/context.xml bên trong ứng dụng nếu chính sách Host cho phép.

Thuộc tính path của Context chỉ nên được đặt khi khai báo Context tĩnh trong server.xml. Ngay cả khi khai báo tĩnh, không đặt path nếu docBase nằm trong appBase và Host vẫn bật deployOnStartup hoặc autoDeploy, vì có thể gây double deployment. Với Context descriptor bên ngoài hoặc META-INF/context.xml, Tomcat suy ra path từ tên file triển khai hoặc tên descriptor.

## 5. Context descriptor và cách đặt tên

### 5.1. Vị trí Context descriptor bên ngoài

Vị trí phổ biến:

~~~text
$CATALINA_BASE/conf/[engine-name]/[host-name]/[base-name].xml
~~~

Với Engine mặc định Catalina và Host localhost:

~~~text
$CATALINA_BASE/conf/Catalina/localhost/
~~~

Ví dụ:

| Descriptor | Context path |
|---|---|
| `shop.xml` | `/shop` |
| `company#portal.xml` | `/company/portal` |
| `ROOT.xml` | Chuỗi rỗng |
| `shop##002.xml` | `/shop`, version `002` |
| `ROOT##002.xml` | Chuỗi rỗng, version `002` |

Tên file descriptor xác định context name/path và version theo cùng quy tắc đặt tên của WAR.

### 5.2. META-INF/context.xml bên trong WAR

Ứng dụng có thể chứa descriptor riêng cho Tomcat:

~~~text
META-INF/context.xml
~~~

Ví dụ:

~~~xml
<Context>
    <Manager pathname="" />
</Context>
~~~

Descriptor này chứa cấu hình Tomcat-specific của Context, chẳng hạn Manager, Resource hoặc các thuộc tính vận hành phù hợp. Nó không phải nơi đặt context path khi triển khai tự động; context path vẫn được suy ra từ tên WAR/thư mục hoặc descriptor bên ngoài.

Không đưa mật khẩu, token hoặc secret trực tiếp vào WAR nếu artifact được chia sẻ qua registry hoặc môi trường build. Dùng secret management hoặc cấu hình ngoài với quyền truy cập phù hợp.

### 5.3. deployXML và chính sách bảo mật

Host có thuộc tính deployXML để kiểm soát việc Tomcat có chấp nhận Context XML descriptor được triển khai từ appBase hay không.

Trong môi trường mà người dùng không đáng tin cậy có thể đưa WAR lên server, cần cân nhắc tắt deployXML. Điều này hạn chế khả năng ứng dụng cung cấp Context descriptor tùy ý, đặc biệt các cấu hình có thể trỏ tới tài nguyên ngoài appBase.

Chính sách triển khai cần xét cả quyền ghi appBase, quyền quản trị Manager và quyền sửa cấu hình dưới CATALINA_BASE/conf. Không cấp quyền ghi các thư mục cấu hình Tomcat cho tài khoản build hoặc người dùng ứng dụng.

## 6. autoDeploy, deployOnStartup và unpackWARs

Ba thuộc tính Host ảnh hưởng cách ứng dụng được triển khai.

| Thuộc tính | Vai trò |
|---|---|
| deployOnStartup | Quét và triển khai các ứng dụng có trong appBase khi Host khởi động |
| autoDeploy | Theo dõi appBase và triển khai hoặc cập nhật ứng dụng khi có thay đổi trong lúc Tomcat đang chạy |
| unpackWARs | Giải nén WAR thành thư mục khi triển khai |

Ví dụ:

~~~xml
<Host name="localhost"
      appBase="webapps"
      deployOnStartup="true"
      autoDeploy="true"
      unpackWARs="true" />
~~~

Với cấu hình này, Tomcat triển khai các ứng dụng tìm thấy trong appBase khi khởi động, theo dõi thay đổi trong appBase và giải nén WAR.

### 6.1. autoDeploy có thể tạo ra deployment ngoài dự kiến

Khi autoDeploy bật, việc copy một file WAR vào appBase có thể kích hoạt triển khai ngay. Copy file chưa hoàn chỉnh hoặc thay file theo cách không nguyên tử có thể khiến Tomcat đọc artifact ở trạng thái chưa hoàn tất.

Trong production, hãy:

- Upload artifact tới thư mục staging nằm ngoài appBase.
- Kiểm tra checksum và quyền file.
- Chuyển artifact hoàn chỉnh vào appBase bằng thao tác rename nguyên tử khi filesystem hỗ trợ.
- Theo dõi log deploy và trạng thái Context.
- Tránh chỉnh sửa WAR hoặc thư mục exploded đang được phục vụ.

Nếu quy trình release cần kiểm soát chặt, có thể cân nhắc tắt autoDeploy và thực hiện deploy theo lịch hoặc qua công cụ quản trị đã được bảo vệ.

### 6.2. WAR và exploded directory

| Cách triển khai | Đặc điểm |
|---|---|
| WAR trực tiếp | Artifact gọn, dễ checksum và phát hành; Tomcat đọc nội dung từ archive |
| Exploded directory | Có thể xem và kiểm tra file trực tiếp; phù hợp một số workflow phát triển |
| WAR với unpackWARs=true | Tomcat tạo thư mục giải nén để chạy ứng dụng theo cấu hình |

Không chỉnh sửa thư mục exploded do Tomcat quản lý trong lúc chạy để phát hành từng class hoặc JSP. Việc cập nhật một phần có thể tạo trạng thái hỗn hợp giữa phiên bản cũ và mới.

Nếu ứng dụng được triển khai trực tiếp từ WAR mà không unpack, lệnh reload không hỗ trợ thay đổi nội dung WAR theo cách giống ứng dụng exploded; cần undeploy/deploy hoặc quy trình update tương ứng.

## 7. URL, redirect và liên kết trong ứng dụng

### 7.1. Không hard-code context path

Ứng dụng có thể được triển khai ở `/shop` trong môi trường này và ở ROOT trong môi trường khác. Nếu hard-code URL `/shop/orders`, khi chuyển sang ROOT các liên kết sẽ sai.

Trong servlet:

~~~java
String contextPath = request.getContextPath();

String ordersUrl = contextPath + "/orders";
response.sendRedirect(response.encodeRedirectURL(ordersUrl));
~~~

`request.getContextPath()` trả về context path của ứng dụng hiện tại. Với ROOT context, giá trị là chuỗi rỗng.

Trong JSP, dùng cơ chế tạo URL theo context path, ví dụ JSTL c:url:

~~~jsp
<c:url var="ordersUrl" value="/orders" />
<a href="<c:url value='/orders' />">Orders</a>
~~~

JSTL sẽ tạo URL phù hợp với context hiện tại. Với ứng dụng dùng framework, hãy dùng URL builder hoặc cơ chế link của framework để giữ tính độc lập với context path.

### 7.2. Redirect phải giữ đúng context

Một redirect như:

~~~java
response.sendRedirect("/login");
~~~

sẽ trỏ tới `/login` ở root của Host, không nhất thiết tới `/login` bên trong ứng dụng hiện tại.

Nếu login thuộc chính ứng dụng `/shop`, hãy tạo URL:

~~~java
response.sendRedirect(
        response.encodeRedirectURL(
                request.getContextPath() + "/login"));
~~~

Đối với redirect tới domain khác hoặc URL tuyệt đối, cần kiểm tra scheme, host và port mà Tomcat nhìn thấy phía sau reverse proxy để tránh tạo URL sai.

### 7.3. Welcome file không quyết định ROOT context

Cấu hình welcome-file trong web.xml có thể xác định trang được chọn khi người dùng truy cập thư mục hoặc context root:

~~~xml
<welcome-file-list>
    <welcome-file>index.html</welcome-file>
    <welcome-file>index.jsp</welcome-file>
</welcome-file-list>
~~~

Welcome file chỉ quyết định tài nguyên mặc định bên trong Context. Nó không biến `/shop` thành ROOT và cũng không thay đổi context path.

## 8. Session cookie và context path

### 8.1. Cookie path gắn với ứng dụng

Session cookie mặc định của Servlet thường là JSESSIONID. Cookie được gửi theo quy tắc Path của cookie.

Tomcat mặc định dùng context path làm session cookie path nếu ứng dụng không cấu hình đường dẫn cookie riêng. Với ROOT context, context path là chuỗi rỗng; hãy kiểm tra header Set-Cookie thực tế của phiên bản Tomcat và cấu hình ứng dụng đang chạy thay vì giả định path được phát ra. Với ứng dụng `/shop`, cookie path mặc định thường gắn với `/shop`.

Khi có nhiều ứng dụng trên một domain, hãy kiểm tra:

- Tên cookie session.
- Cookie Path.
- Cookie Domain.
- Secure và HttpOnly.
- SameSite theo luồng đăng nhập và điều hướng.
- Chính sách SSO nếu các ứng dụng chia sẻ xác thực.

Không tùy tiện đặt cookie path `/` cho mọi ứng dụng. Việc mở rộng path có thể làm cookie được gửi tới các Context khác và tạo va chạm tên cookie.

### 8.2. ROOT context và cookie JSESSIONID

Nếu ROOT application dùng JSESSIONID với Path `/`, request tới `/shop` cũng có thể mang cookie này. Ứng dụng `/shop` có thể phát một cookie JSESSIONID khác với Path `/shop`.

Browser có thể lưu nhiều cookie cùng tên nhưng khác Path. Server và proxy cần xử lý đúng header Cookie khi có các giá trị trùng tên. Nếu cấu hình cookie không nhất quán, người vận hành có thể gặp tình trạng session không ổn định hoặc khó debug.

Tomcat có thuộc tính Context `sessionCookieName` và `sessionCookiePath` để ghi đè tên và path cookie do ứng dụng đặt. Tránh cấu hình nhiều ứng dụng trên cùng Host cùng dùng `sessionCookiePath="/"` nếu không chủ ý chia sẻ session: Tomcat lưu ý các Context cùng cấu hình path này có thể dùng chung session ID sau khi một ứng dụng tạo session, kể cả khi session bị invalidate rồi tạo mới. Điều đó làm việc bảo vệ session fixation phức tạp hơn.

Trong hệ thống nhiều web application trên cùng host, hãy kiểm tra cookie thực tế bằng browser developer tools hoặc curl, thay vì chỉ nhìn cấu hình.

### 8.3. Context path và session khi parallel deployment

Các phiên bản cùng context path có thể cần giữ session trong thời gian chuyển đổi. Tomcat có cơ chế chọn phiên bản ứng dụng dựa trên thông tin session và version. Không nên giả định mọi phiên bản đều chia sẻ cùng session state hoặc tương thích object trong session.

Nếu session chứa Java object được serialize, phiên bản mới có thể không đọc được object cũ khi class thay đổi. Hãy thiết kế session lưu dữ liệu ổn định, dùng shared session store phù hợp hoặc có kế hoạch buộc người dùng đăng nhập lại khi cần.

## 9. Context path sau reverse proxy

### 9.1. Context path nội bộ và public path có thể khác

Một kiến trúc có thể công bố ứng dụng tại:

~~~text
https://example.com/portal/
~~~

nhưng proxy chuyển request tới Tomcat với context path `/app`.

~~~text
Client
  https://example.com/portal/orders
        |
        v
Reverse proxy
  rewrite /portal -> /app
        |
        v
Tomcat
  Context path /app
  Servlet mapping /orders
~~~

Trong ví dụ, Tomcat nhìn thấy request `/app/orders`, còn client nhìn thấy `/portal/orders`.

Nếu proxy rewrite path, cần xử lý cả chiều response:

- Redirect Location.
- Cookie Path.
- URL tuyệt đối trong HTML.
- OAuth callback URL.
- Link trong email.
- WebSocket endpoint.
- API endpoint và CORS configuration.

Không mặc định Tomcat tự biết public prefix mà proxy đã loại bỏ.

### 9.2. Proxy headers không tự thay đổi context path

Các header như Host, X-Forwarded-Proto hoặc Forwarded có thể cung cấp thông tin public host/scheme khi Tomcat được cấu hình xử lý qua RemoteIpValve hoặc cơ chế tương ứng.

Chúng không tự đổi context path của ứng dụng. Nếu proxy thêm hoặc bỏ prefix, phải cấu hình rewrite/forwarding nhất quán ở proxy và ứng dụng.

Không tin forwarded header do client gửi trực tiếp. Chỉ chấp nhận header từ proxy đáng tin cậy đã được giới hạn bằng cấu hình network và Valve phù hợp.

### 9.3. Kiểm tra redirect và cookie sau proxy

Sau khi triển khai context path phía sau proxy, hãy kiểm tra:

1. Request public có được rewrite tới đúng Context không?
2. Redirect có giữ public path không?
3. Cookie Path có phù hợp với public path không?
4. Absolute URL có dùng HTTPS và hostname public không?
5. Link static asset có chứa context path nội bộ không?
6. Callback của OAuth/SAML có đúng URL đã đăng ký không?
7. WebSocket hoặc SSE có hoạt động qua proxy không?

Đừng sửa context path của WAR chỉ để bù cho một rewrite rule không nhất quán. Xác định rõ public path và internal path ở từng lớp.

## 10. Tránh trùng context path và double deployment

### 10.1. Mỗi Host phải có context path duy nhất

Trong cùng một Host, các Context đang hoạt động phải có context path duy nhất, ngoại trừ các phiên bản song song được phân biệt bằng version identifier theo cơ chế Tomcat.

Nếu đã có `shop.war` và `shop` directory, hoặc descriptor khác cùng xác định `/shop`, cần kiểm tra thứ tự deploy và trạng thái artifact để tránh ứng dụng bị triển khai trùng hoặc không như dự kiến.

### 10.2. Context descriptor và WAR phải khớp

Khi dùng descriptor bên ngoài trong conf/Catalina/localhost, tên descriptor quyết định context path. Nếu WAR nằm trong appBase, tên WAR cũng phải tuân theo quy tắc mapping tương ứng khi Host autoDeploy/deployOnStartup hoạt động.

Nếu cần ánh xạ WAR sang context path tùy ý, hãy đặt WAR ngoài appBase và dùng descriptor có docBase trỏ tới WAR đó. Tránh để cùng một docBase được Host phát hiện thêm lần nữa theo một tên khác.

### 10.3. Lỗi context path đã tồn tại

Khi deploy qua Manager hoặc cơ chế deploy khác, Tomcat có thể từ chối nếu context path đang được sử dụng.

Hướng xử lý:

- Xác định Host đích.
- Liệt kê các ứng dụng đang chạy và context path của chúng.
- Tìm WAR, exploded directory và Context descriptor liên quan.
- Xác định artifact nào là nguồn triển khai có thẩm quyền.
- Undeploy hoặc dọn artifact cũ theo quy trình đã được phê duyệt.
- Triển khai lại và kiểm tra log.

Không xóa ngẫu nhiên file XML hoặc thư mục trong appBase để xử lý lỗi. Một số lệnh undeploy có thể xóa cả WAR, thư mục exploded và Context descriptor tương ứng.

## 11. Quy trình chọn context path

Có thể chọn theo các bước:

1. **Xác định URL public.** Ứng dụng cần chạy ở root domain hay dưới một prefix riêng?
2. **Xác định Host.** Ứng dụng thuộc localhost, một domain riêng hay một virtual host?
3. **Chọn context path.** ROOT cho ứng dụng mặc định; tên riêng như `/shop` hoặc `/admin` cho ứng dụng độc lập.
4. **Đặt tên WAR.** Dùng ROOT.war cho root, hoặc tên WAR tương ứng với context path.
5. **Chọn appBase.** Bảo đảm WAR nằm dưới appBase của đúng Host nếu dùng auto deployment.
6. **Chọn Context descriptor.** Chỉ dùng khi cần cấu hình Tomcat-specific hoặc docBase ngoài appBase.
7. **Kiểm tra trùng lặp.** Xác nhận không có Context khác chiếm cùng path.
8. **Kiểm tra proxy.** Đồng bộ public prefix, rewrite, redirect và cookie.
9. **Kiểm tra session.** Xác nhận cookie path và tên cookie phù hợp với các ứng dụng cùng host.
10. **Triển khai và quan sát.** Kiểm tra log, danh sách Context và URL thực tế.

### 11.1. Ví dụ chọn ROOT

Một website chính cần truy cập trực tiếp từ domain:

~~~text
https://example.com/
~~~

Có thể triển khai:

~~~text
webapps/ROOT.war
~~~

Ứng dụng marketing và API phụ có thể đặt:

~~~text
webapps/marketing.war
webapps/api.war
~~~

URL:

~~~text
https://example.com/                 -> ROOT
https://example.com/marketing/       -> /marketing
https://example.com/api/             -> /api
~~~

### 11.2. Ví dụ tách ứng dụng theo prefix

Một hệ thống nội bộ có các ứng dụng:

- `/portal`: giao diện người dùng.
- `/admin`: quản trị.
- `/api`: API.
- `/monitoring`: trang giám sát.

WAR trong appBase:

~~~text
portal.war
admin.war
api.war
monitoring.war
~~~

Không cần dùng ROOT nếu domain root không có ứng dụng mặc định hoặc được dành cho một landing page riêng.

### 11.3. Ví dụ dùng nhiều virtual host

Một instance phục vụ hai domain:

~~~text
www.example.com -> appBase webapps/www -> ROOT.war
api.example.com -> appBase webapps/api -> ROOT.war
~~~

Cùng tên ROOT.war nhưng thuộc hai Host khác nhau nên mỗi domain có ứng dụng mặc định riêng.

## 12. Kiểm tra context path sau khi deploy

### 12.1. Kiểm tra URL bằng curl

Sau khi triển khai, kiểm tra status và redirect:

~~~bash
curl -i http://localhost:8080/
curl -i http://localhost:8080/shop/
curl -i http://localhost:8080/admin/
~~~

Kiểm tra cả URL có và không có dấu slash cuối nếu ứng dụng có redirect chuẩn hóa.

Nếu ứng dụng yêu cầu xác thực, dùng endpoint health/readiness không chứa dữ liệu nhạy cảm để kiểm tra deployment.

### 12.2. Kiểm tra danh sách ứng dụng trong Tomcat Manager

Nếu Manager được bật và được bảo vệ đúng cách, danh sách ứng dụng cho biết Context path và trạng thái running/stopped.

Manager là công cụ quản trị nhạy cảm. Không công khai Manager cho Internet nếu không có yêu cầu rõ ràng và biện pháp bảo vệ. Dùng quyền tối thiểu và giới hạn truy cập qua mạng quản trị.

### 12.3. Kiểm tra ServletContext

Trong servlet hoặc filter, có thể ghi nhận context path:

~~~java
String contextPath = request.getServletContext().getContextPath();
String servletPath = request.getServletPath();
String requestUri = request.getRequestURI();

LOGGER.info(() -> "contextPath=" + contextPath
        + ", servletPath=" + servletPath
        + ", requestURI=" + requestUri);
~~~

Với ROOT context, contextPath là chuỗi rỗng. requestURI chứa đường dẫn request mà Tomcat nhận được sau các bước xử lý connector/proxy tương ứng.

Không ghi query string có token hoặc dữ liệu nhạy cảm vào log.

### 12.4. Kiểm tra descriptor và appBase

Khi context không xuất hiện:

- Xác nhận appBase của Host.
- Kiểm tra tên WAR/thư mục.
- Kiểm tra quyền đọc của tài khoản Tomcat.
- Kiểm tra deployOnStartup và autoDeploy.
- Kiểm tra Context descriptor trong conf.
- Kiểm tra lỗi parse web.xml hoặc lỗi khởi tạo listener/filter.
- Kiểm tra context path đã được sử dụng chưa.
- Đọc catalina log và log ứng dụng đúng thời điểm deploy.

## 13. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Truy cập `/` vẫn thấy trang Tomcat mặc định | ROOT.war chưa deploy hoặc ROOT directory cũ vẫn tồn tại | Kiểm tra appBase và ROOT.xml |
| Truy cập `/shop` trả 404 | WAR được đặt tên khác hoặc Context chưa start | Kiểm tra context path thực tế và log deploy |
| WAR `company-portal.war` không chạy ở `/company/portal` | Tên file không dùng dấu `#` theo quy tắc Tomcat | Đổi tên thành `company#portal.war` |
| Context path trùng | Có nhiều artifact hoặc descriptor cùng xác định một path | Kiểm tra WAR, directory và XML descriptor |
| ROOT hoạt động ở domain này nhưng không ở domain khác | ROOT thuộc Host khác hoặc request vào defaultHost | Kiểm tra Host header, Engine defaultHost và appBase |
| Redirect bỏ mất prefix public | Proxy rewrite nhưng ứng dụng tạo URL theo context nội bộ | Đồng bộ public prefix và redirect |
| Session cookie gửi sang ứng dụng khác | Cookie Path quá rộng hoặc tên cookie bị dùng chung | Kiểm tra Set-Cookie và cookie trong browser |
| Context không nhận META-INF/context.xml | deployXML hoặc chính sách Host không cho phép descriptor | Kiểm tra cấu hình Host và log deploy |
| Sửa WAR nhưng nội dung không đổi | Tomcat vẫn chạy artifact cũ hoặc deploy không thành công | Kiểm tra timestamp, deployment log và redeploy |
| Reload WAR trực tiếp không cập nhật | WAR được chạy trực tiếp, không phải exploded deployment | Thực hiện undeploy/deploy hoặc update theo quy trình |

## 14. Checklist production

Trước khi phát hành ứng dụng, hãy kiểm tra:

1. Context path đã được chốt theo URL public chưa?
2. ROOT có thực sự cần thiết cho Host này không?
3. WAR có tên đúng quy tắc, đặc biệt `ROOT` và `#` không?
4. Ứng dụng được triển khai vào appBase của đúng Host chưa?
5. Có WAR, exploded directory hoặc Context descriptor cũ chiếm cùng path không?
6. Có sử dụng docBase ngoài appBase đúng cách không?
7. Có tránh đặt Context không cần thiết trong server.xml không?
8. autoDeploy, deployOnStartup và unpackWARs có phù hợp quy trình release không?
9. deployXML có phù hợp chính sách bảo mật không?
10. Redirect và link có dùng context path động không?
11. Session cookie Path, Secure, HttpOnly và SameSite đã được kiểm tra chưa?
12. Public prefix và internal context path có nhất quán qua reverse proxy không?
13. ROOT của từng virtual host đã được kiểm tra riêng chưa?
14. Log deploy, trạng thái Context và health endpoint đều hoạt động không?
15. Có kế hoạch rollback và khôi phục artifact cũ không?

## 15. Kết luận

Context path là prefix Tomcat dùng để chọn web application trong một Host. ROOT context có context path là chuỗi rỗng và xử lý request tại root của Host. Trong triển khai tự động, Tomcat suy ra context path từ tên WAR, thư mục hoặc Context descriptor; tên `ROOT` dành riêng cho ứng dụng mặc định và ký tự `#` biểu diễn dấu `/` trong context path nhiều cấp.

Hãy chọn context path dựa trên URL public, đặt tên WAR theo quy tắc Tomcat và quản lý appBase theo từng Host. Dùng Context descriptor khi cần cấu hình Tomcat-specific hoặc docBase ngoài appBase, đồng thời tránh double deployment. Sau triển khai, kiểm tra redirect, session cookie và proxy rewrite vì những phần này có thể phụ thuộc context path.

## Tài liệu tham khảo

- [Apache Tomcat 11 – Context Configuration](https://tomcat.apache.org/tomcat-11.0-doc/config/context.html): quy tắc đặt tên, context path, context version, docBase và Context descriptor.
- [Apache Tomcat 11 – Application Deployment](https://tomcat.apache.org/tomcat-11.0-doc/deployer-howto.html): appBase, deployOnStartup, Context descriptor và triển khai WAR/thư mục.
- [Apache Tomcat 11 – Virtual Hosting](https://tomcat.apache.org/tomcat-11.0-doc/virtual-hosting-howto.html): Host, appBase và ROOT context theo từng virtual host.
- [Apache Tomcat 11 – Manager App](https://tomcat.apache.org/tomcat-11.0-doc/manager-howto.html): triển khai, undeploy và kiểm tra ứng dụng qua Manager.
- [Apache Tomcat 11 – Application Developer's Guide: Deployment](https://tomcat.apache.org/tomcat-11.0-doc/appdev/deployment.html): document root và cách context path ảnh hưởng URL của ứng dụng.
- [Jakarta Servlet 6.1 – Request Path Elements](https://jakarta.ee/specifications/servlet/6.1/jakarta-servlet-spec-6.1.html): quan hệ giữa context path, servlet path và path info.

