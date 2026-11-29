# Lựa chọn Host, Context và Wrapper qua Mapper

Khi một HTTP request đến Apache Tomcat, container phải xác định request thuộc website nào, ứng dụng web nào và Servlet nào sẽ xử lý URL đó. Tomcat thực hiện công việc định tuyến này thông qua **Mapper**: chọn Host từ tên máy chủ, chọn Context từ đường dẫn ứng dụng, rồi chọn Wrapper từ servlet mapping.

Ba bước này diễn ra theo thứ tự. Nếu hiểu rõ cách Mapper lựa chọn từng thành phần, bạn có thể giải thích vì sao hai domain dùng cùng một URL path lại vào hai ứng dụng khác nhau, vì sao request trả về 404 dù WAR đã được deploy, hoặc vì sao một URL đi vào DefaultServlet thay vì Servlet nghiệp vụ.

## 1. Host, Context và Wrapper là ba cấp định tuyến

Trong Catalina, cấu trúc container liên quan đến định tuyến có dạng:

```text
Engine
├── Host: shop.example.com
│   ├── Context: (ROOT, path rỗng)
│   │   ├── Wrapper: DefaultServlet
│   │   └── Wrapper: HealthServlet
│   └── Context: /store
│       ├── Wrapper: ProductServlet
│       └── Wrapper: OrderServlet
└── Host: admin.example.com
    └── Context: (ROOT, path rỗng)
        ├── Wrapper: AdminServlet
        └── Wrapper: DefaultServlet
```

| Thành phần | Đại diện cho | Câu hỏi Mapper cần trả lời |
|---|---|---|
| Engine | Nhóm các máy chủ ảo của một Service | Request thuộc Host nào? |
| Host | Một website hoặc tên máy chủ ảo | Host name nào khớp với request? |
| Context | Một ứng dụng web trong Host | URL path thuộc ứng dụng nào? |
| Wrapper | Một Servlet trong Context | Servlet mapping nào khớp đường dẫn còn lại? |

Một Host có thể chứa nhiều Context. Một Context có thể chứa nhiều Wrapper. Vì thế, cùng một Host có thể phục vụ `/`, `/store` và `/reports`; mỗi Context lại có nhiều Servlet mapping.

Wrapper là thành phần container bao quanh Servlet, quản lý cấu hình và vòng đời của Servlet. Mapper chọn Wrapper tương ứng; sau đó pipeline và filter chain thực hiện các bước xử lý để gọi Servlet.

## 2. Mapper nằm ở đâu trong luồng xử lý HTTP?

Trong Tomcat, Mapper thuộc Catalina và phối hợp với Coyote thông qua `CoyoteAdapter`. Sau khi Connector tiếp nhận và phân tích request, Adapter sử dụng thông tin tên máy chủ và đường dẫn để yêu cầu Mapper xác định Host, Context và Wrapper.

Luồng tổng quát:

```mermaid
flowchart TD
    A[Client gửi HTTP request] --> B[Connector / Coyote phân tích request]
    B --> C[CoyoteAdapter chuẩn bị mapping]
    C --> D[Mapper chọn Host theo hostname]
    D --> E[Mapper chọn Context theo URL path]
    E --> F[Mapper chọn Wrapper theo servlet mapping]
    F --> G[Container pipeline và Valve]
    G --> H[Filter chain]
    H --> I[Wrapper gọi Servlet]
    I --> J[Servlet tạo response]
```

Trong triển khai thực tế, một số bước như welcome-file processing, redirect, async dispatch, forward hoặc error dispatch có thể khiến container tiếp tục xử lý hay mapping lại request. Sơ đồ mô tả đường đi cơ bản của một request ban đầu.

Mapper không thực thi logic nghiệp vụ. Nó xác định đích đến trong cây container để Catalina có thể tiếp tục xử lý request.

## 3. Bước 1: chọn Host từ hostname

Với HTTP/1.1, hostname thường đến từ header `Host`. Với HTTP/2, thông tin tương ứng nằm trong pseudo-header `:authority`. Tomcat sử dụng server name đã được phân tích từ request để tìm Host phù hợp trong Engine.

Ví dụ hai tên miền cùng trỏ về một IP Tomcat:

- `shop.example.com`
- `admin.example.com`

Engine có thể khai báo hai Host:

```xml
<Engine name="Catalina" defaultHost="shop.example.com">
    <Host name="shop.example.com" appBase="webapps/shop">
        <Alias>www.shop.example.com</Alias>
    </Host>

    <Host name="admin.example.com" appBase="webapps/admin">
    </Host>
</Engine>
```

Khi request mang hostname `www.shop.example.com`, Tomcat nhận diện alias và chọn Host `shop.example.com`. Request có hostname `admin.example.com` được định tuyến tới Host quản trị.

### Alias và defaultHost

- `name` là tên chính của Host.
- `Alias` là hostname bổ sung trỏ tới cùng Host.
- `defaultHost` của Engine xác định Host dự phòng khi không tìm được hostname phù hợp.

Alias không tạo một Host hay Context mới. Nếu hai hostname là alias của cùng Host, chúng dùng chung các Context được triển khai trong Host đó.

Nếu hostname không khớp Host hoặc Alias nào, Engine có thể chọn `defaultHost`. Do đó, defaultHost nên được cấu hình có chủ đích. Không nên đặt ứng dụng quản trị nhạy cảm làm đích mặc định cho mọi hostname không xác định.

Hostname không phân biệt chữ hoa/chữ thường theo quy tắc tên DNS. Việc so khớp tên Host vì vậy khác với servlet URL pattern, vốn phân biệt chữ hoa/chữ thường.

### Host header và TLS SNI là hai việc khác nhau

Với HTTPS, client có thể gửi SNI trong TLS handshake để máy chủ chọn chứng thư phù hợp trước khi HTTP request được truyền. Sau khi TLS được thiết lập, HTTP Host hoặc `:authority` được dùng để định tuyến request vào Host trong Tomcat.

SNI không thay thế Host header. Một chứng thư TLS đúng không đảm bảo request được định tuyến tới đúng Context. Nếu TLS kết thúc ở reverse proxy, Tomcat chỉ nhìn thấy hostname mà proxy chuyển tiếp trong HTTP request; proxy cần giữ hoặc đặt lại Host theo thiết kế.

## 4. Bước 2: chọn Context theo URL path

Sau khi chọn Host, Mapper xác định Context phù hợp dựa trên đường dẫn request. Context path là tiền tố xác định vị trí của ứng dụng web trong Host.

Ví dụ Host `shop.example.com` có:

| Artifact triển khai | Context path | URL ví dụ |
|---|---|---|
| `ROOT.war` | `/` (context path rỗng trong API) | `https://shop.example.com/` |
| `store.war` | `/store` | `https://shop.example.com/store/products` |
| `reports.war` | `/reports` | `https://shop.example.com/reports/monthly` |

Nếu có nhiều Context path có thể khớp, Tomcat chọn Context có đường dẫn khớp dài nhất theo ranh giới path. Ví dụ:

- `/store` khớp request `/store/products`.
- `/store/admin` khớp request `/store/admin/users` và cụ thể hơn `/store`.
- Context `/store` không nên được hiểu là khớp `/storefront`; ranh giới path phải được xét.

ROOT Context có context path rỗng và là ứng dụng gốc của Host. Nếu không có Context path cụ thể nào khớp, ROOT Context có thể nhận request.

Ví dụ một Host có các ứng dụng:

```text
Host: shop.example.com
├── ROOT.war       -> /
├── store.war      -> /store
└── reports.war    -> /reports
```

Request `/store/products/42` trước hết chọn Context `/store`. Phần đường dẫn còn lại được dùng ở bước chọn Wrapper bên trong Context đó.

### Context path không phải servlet path

Các giá trị trong Servlet API phản ánh các phần khác nhau của URL:

- `getRequestURI()`: URI path của request, không gồm query string.
- `getContextPath()`: đường dẫn định danh ứng dụng web; ROOT Context trả về chuỗi rỗng.
- `getServletPath()`: phần đường dẫn được ánh xạ tới Servlet.
- `getPathInfo()`: phần đường dẫn bổ sung sau servlet path trong trường hợp mapping phù hợp; có thể là `null`.

Ví dụ Context `/store` có Servlet mapping `/products/*`. Với request:

```text
GET /store/products/42?view=full
```

Các giá trị thường thấy là:

| API | Giá trị |
|---|---|
| `getRequestURI()` | `/store/products/42` |
| `getContextPath()` | `/store` |
| `getServletPath()` | `/products` |
| `getPathInfo()` | `/42` |
| `getQueryString()` | `view=full` |

Query string không tham gia chọn Context hoặc Wrapper. Nó chứa tham số ứng dụng sau dấu `?`.

## 5. Bước 3: chọn Wrapper theo servlet mapping

Sau khi chọn Context, Mapper tìm Servlet dựa trên các URL pattern được khai báo bằng `web.xml`, annotation hoặc cấu hình tương ứng.

Ví dụ:

```xml
<servlet>
    <servlet-name>ProductServlet</servlet-name>
    <servlet-class>com.example.store.ProductServlet</servlet-class>
</servlet>

<servlet-mapping>
    <servlet-name>ProductServlet</servlet-name>
    <url-pattern>/products/*</url-pattern>
</servlet-mapping>
```

Có thể khai báo tương đương bằng annotation:

```java
@WebServlet(urlPatterns = "/products/*")
public class ProductServlet extends HttpServlet {
    // Xử lý request sản phẩm
}
```

Tomcat tạo hoặc quản lý Wrapper cho Servlet và đăng ký mapping trong Context. Khi request đến, Mapper chọn Wrapper có pattern phù hợp.

### Thứ tự ưu tiên servlet mapping

Theo quy tắc mapping của Servlet, việc chọn Servlet tuân theo thứ tự:

1. **Exact match:** URL pattern khớp chính xác.
2. **Longest path-prefix match:** pattern dạng `/path/*` có tiền tố dài nhất khớp request.
3. **Extension match:** pattern dạng `*.jsp` hoặc `*.do` khớp phần mở rộng.
4. **Default servlet:** pattern `/` xử lý khi không có mapping cụ thể phù hợp.

Ví dụ Context `/store` có các mapping:

| Servlet | Pattern |
|---|---|
| `ProductDetailServlet` | `/products/detail` |
| `ProductServlet` | `/products/*` |
| `JspServlet` | `*.jsp` |
| `DefaultServlet` | `/` |

Với request tương ứng:

| Request path trong Context | Wrapper được chọn |
|---|---|
| `/products/detail` | `ProductDetailServlet` (exact match) |
| `/products/42` | `ProductServlet` (path-prefix match) |
| `/pages/help.jsp` | `JspServlet` (extension match) |
| `/assets/site.css` | `DefaultServlet` nếu không có mapping cụ thể hơn |

Nếu có nhiều path-prefix pattern khớp, pattern cụ thể hơn được ưu tiên. Ví dụ `/products/admin/*` cụ thể hơn `/products/*`.

Mapping `/` là default servlet mapping, khác với `/*`. Pattern `/*` là path mapping rộng và có thể bắt gần như mọi đường dẫn trong Context, khiến extension mapping hoặc default static resource behavior không còn được chọn như mong đợi. Cần thận trọng khi dùng `/*` cho một Servlet tùy chỉnh.

## 6. Ví dụ đi hết ba bước mapping

Giả sử Tomcat có Engine:

- Host `shop.example.com`
- Host `admin.example.com`

Trong Host shop có Context `/store`; trong Context này có `ProductServlet` mapping `/products/*`.

Client gửi:

```http
GET /store/products/42 HTTP/1.1
Host: shop.example.com
```

Mapper thực hiện:

1. Đọc hostname `shop.example.com`, chọn Host shop.
2. Đọc path `/store/products/42`, chọn Context `/store`.
3. Loại phần Context path khỏi phần path dùng cho Servlet mapping, còn `/products/42`.
4. So khớp servlet mapping và chọn Wrapper của `ProductServlet`.
5. Catalina chạy pipeline và Filter chain, rồi Wrapper gọi Servlet.

Nếu cùng path được gửi tới `admin.example.com`, Mapper chọn Host admin trước. Context và Wrapper được tìm trong cây container của Host admin, vì vậy kết quả có thể hoàn toàn khác.

## 7. Welcome file và DefaultServlet

Không phải mọi request đều khớp một Servlet mapping tường minh. Tomcat còn phải xử lý các trường hợp như truy cập thư mục, welcome file và nội dung tĩnh.

Ví dụ ứng dụng có:

```text
webapps/store/
├── index.html
├── assets/
│   └── site.css
└── WEB-INF/
    └── web.xml
```

Nếu client truy cập `/store/`, container có thể tìm welcome file theo danh sách được cấu hình, chẳng hạn `index.html` hoặc `index.jsp`. Welcome file có thể được ánh xạ tiếp tới DefaultServlet hoặc Servlet xử lý JSP tùy loại file và cấu hình ứng dụng.

DefaultServlet thường phục vụ tài nguyên tĩnh trong ứng dụng web. Không nên vô hiệu hóa hoặc thay thế nó nếu chưa hiểu tác động tới static assets, welcome files và các URL không có mapping riêng.

Nếu muốn thay đổi thứ tự welcome file, có thể khai báo trong `web.xml`:

```xml
<welcome-file-list>
    <welcome-file>index.html</welcome-file>
    <welcome-file>index.jsp</welcome-file>
</welcome-file-list>
```

Welcome file là một bước xử lý bổ sung quanh quá trình mapping. Do đó, khi một URL thư mục không vào Servlet mong muốn, hãy kiểm tra cả welcome-file list và servlet mapping.

## 8. Parallel deployment và Context version

Tomcat hỗ trợ triển khai song song nhiều phiên bản của cùng một ứng dụng Context bằng cách đặt version trong tên artifact theo quy ước `##`.

Ví dụ:

```text
webapps/
├── shop##2026-10.war
└── shop##2026-11.war
```

Hai artifact cùng có context path `/shop` nhưng mang version khác nhau. Tomcat có thể giữ nhiều phiên bản cùng hoạt động trong thời gian chuyển đổi. Cơ chế chọn phiên bản có liên hệ tới session: session hiện có có thể tiếp tục được phục vụ bởi phiên bản mà session đó gắn với, trong khi session mới được đưa tới phiên bản mới nhất theo quy tắc parallel deployment.

Điều này hữu ích cho rollout giảm gián đoạn, nhưng cần kiểm tra tương thích session, cấu trúc dữ liệu chia sẻ và thời điểm gỡ phiên bản cũ. Nếu session không tương thích giữa hai phiên bản, việc giữ phiên bản cũ cho session hiện có là cần thiết để tránh lỗi người dùng.

Parallel deployment không có nghĩa mọi Context version đều nhận request ngẫu nhiên. Hãy quản lý tên artifact, session và quá trình undeploy theo đúng tài liệu của phiên bản Tomcat đang chạy.

## 9. Mapper cập nhật khi Host hoặc Context thay đổi

Danh sách Host, Context và Wrapper không phải một cấu trúc cố định chỉ được đọc khi Tomcat khởi động. Khi ứng dụng được deploy, reload hoặc undeploy, Catalina cập nhật thông tin container và Mapper cần phản ánh thay đổi đó.

Trong kiến trúc Tomcat, `MapperListener` theo dõi các sự kiện vòng đời container và cập nhật ánh xạ tương ứng. Khi Host hoặc Context được thêm/xóa, bảng ánh xạ phải được cập nhật để request mới được định tuyến tới cấu trúc đang hoạt động.

Điều này giải thích một số hiện tượng vận hành:

- WAR đã được copy vào `appBase` nhưng chưa được deploy thì Context chưa chắc đã xuất hiện trong mapping.
- Context vừa undeploy thì request mới không còn được định tuyến tới Context đó.
- Reload ứng dụng có thể thay đổi Wrapper hoặc cấu hình Servlet mapping.
- Nếu `autoDeploy` bị tắt, thay đổi file trong appBase không nhất thiết được triển khai ngay.

Khi kiểm tra sự cố, hãy xác nhận trạng thái deployment và log của Host/Context thay vì chỉ kiểm tra file WAR có tồn tại.

## 10. Phân biệt mapping với Filter, Valve và Security Constraint

Mapper chọn Host, Context và Wrapper. Các thành phần sau đó xử lý request theo phạm vi riêng:

- **Valve:** chạy trong pipeline của Engine, Host hoặc Context; có thể ghi access log, kiểm tra IP, xác thực hoặc áp dụng chính sách container.
- **Filter:** chạy trong filter chain của ứng dụng theo URL pattern và DispatcherType đã khai báo.
- **Servlet:** xử lý request sau khi Wrapper được chọn.
- **Security constraint:** áp dụng quy tắc bảo vệ URL và phương thức HTTP trong phạm vi ứng dụng; container thực hiện các bước xác thực/ủy quyền tương ứng.

Filter mapping không phải là bước chọn Wrapper. Một request có thể được ánh xạ tới Servlet A nhưng đi qua nhiều Filter trước khi Servlet chạy. Tương tự, Valve có thể từ chối request trước khi logic Servlet được gọi.

Khi một URL trả 403, không nên chỉ kiểm tra servlet mapping; cần xem security constraint, authenticator, Valve và Filter. Khi trả 404, hãy xác định Host, Context và Wrapper có được chọn đúng hay không.

## 11. URL normalization và an toàn khi mapping

Định tuyến theo path có liên quan trực tiếp tới bảo mật. Các biến thể đường dẫn như encoded slash, backslash, dấu chấm thư mục, dấu gạch chéo lặp hoặc ký tự percent-encoded có thể khiến proxy, container và ứng dụng hiểu URL khác nhau nếu mỗi lớp chuẩn hóa theo cách khác.

Một số nguyên tắc:

- Để Tomcat thực hiện parsing và normalization theo chính sách của phiên bản; không tự decode URI nhiều lần trong Filter.
- Không nối trực tiếp path do client gửi vào filesystem path nếu chưa chuẩn hóa và kiểm tra ranh giới thư mục.
- Đồng bộ quy tắc URL giữa reverse proxy, WAF và Tomcat.
- Kiểm tra các thiết lập liên quan encoded solidus, backslash và URI character encoding theo đúng phiên bản.
- Không cho phép Host header tùy ý đi tới ứng dụng nhạy cảm; giới hạn hostname ở proxy và/hoặc tầng ứng dụng.
- Tránh các cấu hình mapping quá rộng như `/*` nếu không cần thiết.

Nếu proxy giải mã `%2F` nhưng Tomcat vẫn xem đó là ký tự encoded, hoặc ứng dụng decode thêm lần nữa, các lớp có thể chọn route khác nhau. Sự khác biệt này có thể tạo path confusion, làm sai lệch kiểm soát truy cập hoặc khiến request tới tài nguyên ngoài dự kiến. Khi thay đổi chính sách normalization, phải kiểm thử cả đường dẫn hợp lệ và đường dẫn bất thường trong staging.

## 12. Chẩn đoán lỗi mapping thường gặp

| Triệu chứng | Nguyên nhân có thể | Nơi kiểm tra |
|---|---|---|
| Domain vào sai website | Host header không đúng, Alias thiếu hoặc proxy ghi đè Host | Request Host/`:authority`, Host name, Alias, proxy |
| Domain lạ vẫn hiển thị website mặc định | Request rơi vào defaultHost | Engine `defaultHost`, cấu hình proxy và chính sách hostname |
| WAR tồn tại nhưng trả 404 | Context chưa deploy, appBase sai hoặc Context path khác | Log deploy, Host appBase, tên WAR, Context descriptor |
| URL vào nhầm ứng dụng | Context path chồng lấn hoặc request path không như dự kiến | Danh sách Context và URL thực tế sau proxy |
| Context đúng nhưng Servlet không được gọi | Không có servlet mapping phù hợp hoặc mapping ưu tiên khác | `web.xml`, `@WebServlet`, URL pattern |
| Static file trả 404 | DefaultServlet bị thay đổi, resource không tồn tại hoặc mapping rộng bắt request | DefaultServlet, `/*`, thư mục ứng dụng |
| URL thư mục không mở trang mặc định | Welcome file không khai báo hoặc file không tồn tại | `welcome-file-list`, DefaultServlet |
| Chỉ lỗi với URL có ký tự đặc biệt | Proxy/Tomcat/ứng dụng chuẩn hóa hoặc decode khác nhau | URI encoding, encoded slash, backslash và rewrite rules |
| Sau deploy vẫn chạy bản cũ | Parallel deployment hoặc session đang gắn phiên bản cũ | Context version, session và log deployment |

### Các bước điều tra theo thứ tự

1. Ghi lại URL đầy đủ, hostname, method và request path mà Tomcat thực sự nhận.
2. Kiểm tra Host header hoặc `:authority`; nếu có proxy, xác nhận proxy chuyển tiếp đúng hostname.
3. Kiểm tra Engine có Host và Alias phù hợp, đồng thời xem defaultHost.
4. Xác nhận Context đã deploy dưới Host đó và context path đúng.
5. Tính phần path còn lại sau Context path.
6. Đối chiếu phần path đó với thứ tự ưu tiên servlet mapping.
7. Kiểm tra Filter, Valve, security constraint và welcome-file processing.
8. Đọc log Catalina và access log để xác định request có vào đúng Context hay không.

Có thể dùng curl để kiểm tra hostname mà không cần thay đổi DNS:

```bash
curl -i -H "Host: shop.example.com" http://127.0.0.1:8080/store/products/42
curl -i -H "Host: admin.example.com" http://127.0.0.1:8080/
```

Với HTTPS, dùng `--resolve` để giữ hostname trên URL và ép kết nối tới IP thử nghiệm; cách này cho phép kiểm tra cả SNI lẫn Host theo hostname mong muốn:

```bash
curl -i --resolve shop.example.com:8443:127.0.0.1 \
  https://shop.example.com:8443/store/products/42
```

## 13. Checklist kiểm tra Host, Context và Wrapper

Trước khi đưa cấu hình hoặc ứng dụng mới vào production, hãy xác nhận:

- [ ] Engine có `defaultHost` trỏ tới Host tồn tại.
- [ ] Host name và Alias khớp với hostname mà proxy/client gửi.
- [ ] Host có `appBase` đúng và ứng dụng đã deploy thành công.
- [ ] Context path không xung đột và đúng với URL công bố.
- [ ] ROOT Context được hiểu là context path rỗng.
- [ ] Servlet mapping có pattern đúng và không bị mapping rộng bắt mất.
- [ ] Thứ tự exact, path-prefix, extension và default được hiểu đúng.
- [ ] Welcome file và DefaultServlet hoạt động theo mong muốn.
- [ ] Filter, Valve và security constraint được kiểm tra riêng với mapping.
- [ ] Parallel deployment và session version có kế hoạch tương thích.
- [ ] Reverse proxy, Host header, SNI và URL normalization nhất quán.
- [ ] Đã kiểm thử domain hợp lệ, domain lạ, URL hợp lệ và URL không tồn tại.

Mapper thực hiện định tuyến theo ba cấp: Host xác định website, Context xác định ứng dụng web, Wrapper xác định Servlet. Khi kiểm tra một request, hãy lần lượt xác minh hostname, context path và phần path dùng cho servlet mapping. Cách tiếp cận này giúp khoanh vùng lỗi 404/403, tránh cấu hình virtual host sai và làm rõ vì sao một URL được xử lý bởi một Servlet cụ thể trong Apache Tomcat.

