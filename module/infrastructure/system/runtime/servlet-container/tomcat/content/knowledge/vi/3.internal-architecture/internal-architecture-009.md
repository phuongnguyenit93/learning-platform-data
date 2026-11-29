# Mapper và quá trình định tuyến tới ứng dụng

Khi một HTTP request đến Apache Tomcat, container phải xác định request thuộc virtual host nào, ứng dụng web nào và Servlet nào sẽ xử lý. Thành phần **Mapper** thực hiện việc ánh xạ thông tin host và đường dẫn request vào các đối tượng container tương ứng. Kết quả định tuyến thường đi qua ba cấp: `Host` → `Context` → `Wrapper`.

Hiểu Mapper giúp giải thích vì sao một request đến đúng máy chủ nhưng nhận `404`, vì sao một URL chạy vào Servlet khác dự kiến, hoặc vì sao request tĩnh được phục vụ bởi DefaultServlet. Cần phân biệt Mapper của Tomcat với cơ chế định tuyến bên trong framework như Spring MVC: Tomcat chọn ứng dụng và Servlet trước; framework mới chọn controller hoặc handler bên trong Servlet đó.

## 1. Mapper nằm ở đâu trong kiến trúc Tomcat?

Tomcat tiếp nhận request qua Connector. Phần xử lý giao thức Coyote chuyển request đã được phân tích vào Catalina. Trong quá trình xử lý, Mapper tra cứu cấu trúc container để tìm Host, Context và Wrapper phù hợp. Sau đó request đi qua các Pipeline/Valve và Filter chain liên quan trước khi đến phương thức xử lý của Servlet.

```mermaid
flowchart TD
    C[Client / Reverse proxy] --> CN[Connector - Coyote]
    CN --> R[Request đã được phân tích]
    R --> M[Mapper]
    M --> H[Host phù hợp]
    H --> CT[Context phù hợp]
    CT --> W[Wrapper / Servlet phù hợp]
    W --> VP[Engine, Host, Context, Wrapper Valve]
    VP --> F[Web application Filter chain]
    F --> S[Servlet service / doGet / doPost]
    S --> RS[Response]
```

Mapper không tự thực hiện nghiệp vụ HTTP của ứng dụng và cũng không chạy controller. Nó giải quyết câu hỏi: **request này thuộc Host, Context và Wrapper nào?** Sau khi có đích, container tiếp tục xử lý các Valve và Filter phù hợp rồi gọi Servlet.

Trong Tomcat, `MapperListener` theo dõi các sự kiện vòng đời của Engine, Host, Context và Wrapper để cập nhật cấu trúc ánh xạ. Vì vậy, khi deploy hoặc undeploy một ứng dụng, các đường dẫn tương ứng được thêm hoặc loại khỏi bảng ánh xạ của Tomcat.

## 2. Ba cấp định tuyến: Host, Context và Wrapper

### 2.1. Chọn Host

Một Engine có thể quản lý nhiều Host ảo. Mapper dùng tên máy chủ của request để tìm Host tương ứng. Với HTTP/1.1, thông tin thường đến từ header `Host`; với HTTP/2, authority của request đóng vai trò tương ứng. Host có thể khai báo tên chính qua `name` và các tên bổ sung qua `Alias`.

Ví dụ cấu hình rút gọn:

```xml
<Engine name="Catalina" defaultHost="shop.example.com">
    <Host name="shop.example.com" appBase="shop-apps">
        <Alias>www.shop.example.com</Alias>
    </Host>

    <Host name="admin.example.com" appBase="admin-apps" />
</Engine>
```

Request có Host `www.shop.example.com` có thể được đưa đến Host `shop.example.com` nhờ Alias. Request có tên không khớp Host nào có thể được chuyển đến `defaultHost` của Engine. Cần cấu hình defaultHost có chủ đích; không nên để một Host mặc định không mong muốn vô tình phục vụ nội dung cho mọi tên miền lạ.

TLS SNI và HTTP Host/authority có liên quan nhưng đảm nhiệm các việc khác nhau. SNI được gửi trong quá trình bắt tay TLS để máy chủ chọn chứng thư phù hợp trước khi trao đổi HTTP. Sau khi kết nối TLS được thiết lập, Host hoặc `:authority` được dùng để định tuyến request HTTP. Nếu proxy chuyển tiếp sai host hoặc cấu hình SNI/Host không nhất quán, client có thể thấy chứng thư đúng nhưng request lại vào website khác, hoặc ngược lại.

### 2.2. Chọn Context

`Context` đại diện cho một ứng dụng web đã triển khai trong Host. Mỗi Context có context path, ví dụ:

| Ứng dụng | Context path | URL ví dụ |
|---|---|---|
| ROOT | chuỗi rỗng | `/` hoặc `/products` |
| Shop | `/shop` | `/shop/cart` |
| Admin | `/admin` | `/admin/users` |
| API | `/api` | `/api/orders/42` |

Khi có nhiều Context, Tomcat chọn context path khớp dài nhất với đường dẫn request. Việc khớp phải theo ranh giới segment, tránh coi `/shopper` là đường dẫn thuộc Context `/shop`. Ví dụ, với Context `/shop` và `/shop/internal`, request `/shop/internal/report` được định tuyến đến Context `/shop/internal`; request `/shop/cart` thuộc Context `/shop`.

Context ROOT có context path rỗng nên là ứng dụng dự phòng cho các đường dẫn không khớp Context có tên cụ thể trong Host đó. Tên WAR hoặc cấu hình Context thường quyết định context path khi triển khai tự động; WAR `shop.war` thường tạo Context `/shop`, còn `ROOT.war` tạo Context ROOT. Nếu Context được cấu hình bằng descriptor riêng, cần kiểm tra context path thực tế thay vì chỉ suy từ tên file WAR.

Context path là phần đầu của đường dẫn URL được dùng để xác định ứng dụng. Nó không phải servlet mapping. Ví dụ `/shop` xác định ứng dụng Shop; phần `/api/orders` còn lại mới được xét để chọn Servlet trong ứng dụng đó.

### 2.3. Chọn Wrapper và Servlet

Trong Catalina, `Wrapper` là đối tượng container đại diện cho một Servlet cụ thể. Một Context thường có nhiều Wrapper. Các servlet mapping được khai báo qua `web.xml`, annotation `@WebServlet` hoặc đăng ký bằng API trong quá trình khởi tạo ứng dụng.

Ví dụ `web.xml`:

```xml
<servlet>
    <servlet-name>OrderServlet</servlet-name>
    <servlet-class>com.example.web.OrderServlet</servlet-class>
</servlet>

<servlet-mapping>
    <servlet-name>OrderServlet</servlet-name>
    <url-pattern>/api/orders/*</url-pattern>
</servlet-mapping>
```

Hoặc khai báo bằng annotation:

```java
@WebServlet("/api/orders/*")
public class OrderServlet extends HttpServlet {
    // Xử lý request cho các URL khớp mapping
}
```

Trong cùng một Context, Servlet specification quy định thứ tự ưu tiên khi so khớp URL pattern:

1. **Exact match:** pattern chính xác như `/health`.
2. **Longest path-prefix match:** pattern dạng `/api/*`; prefix dài nhất phù hợp được chọn.
3. **Extension match:** pattern dạng `*.jsp` hoặc `*.do`.
4. **Default mapping:** pattern `/`, xử lý các request chưa khớp mapping cụ thể khác.

Ngoài các nhóm trên, pattern chuỗi rỗng `""` ánh xạ chính xác request đến context root. Cần phân biệt `""` với `/`: `""` là mapping đặc biệt cho root của Context; `/` là default mapping cho những đường dẫn còn lại.

Ví dụ có các mapping sau:

| URL pattern | Servlet | Request ví dụ | Kết quả |
|---|---|---|---|
| `/health` | HealthServlet | `/shop/health` | Exact match |
| `/api/*` | ApiServlet | `/shop/api/orders/42` | Path-prefix match |
| `*.jsp` | JspServlet | `/shop/views/order.jsp` | Extension match |
| `/` | DefaultServlet | `/shop/assets/logo.png` | Default mapping |

Nếu có nhiều path mapping phù hợp, prefix cụ thể hơn thắng. Ví dụ `/api/*` và `/api/admin/*` cùng tồn tại thì `/api/admin/users` đi vào mapping `/api/admin/*`. Exact match có độ ưu tiên cao hơn path mapping; path mapping có độ ưu tiên cao hơn extension mapping; extension mapping có độ ưu tiên cao hơn default mapping.

Tomcat thường dùng DefaultServlet để phục vụ tài nguyên tĩnh trong web application và dùng servlet JSP cho các đường dẫn JSP khi ứng dụng có cấu hình tương ứng. Nếu một mapping `/` tùy chỉnh được khai báo trong ứng dụng, nó có thể thay đổi cách xử lý request mặc định; cần cân nhắc để không vô tình làm mất khả năng phục vụ tài nguyên tĩnh.

## 3. Ví dụ định tuyến một request từ đầu đến cuối

Giả sử Tomcat có Host `shop.example.com`, Context `/shop`, và ứng dụng khai báo:

- `/health` → `HealthServlet`
- `/api/*` → `ApiServlet`
- `*.jsp` → `JspServlet`
- `/` → `DefaultServlet`

Client gửi:

```http
GET /shop/api/orders/42?expand=items HTTP/1.1
Host: shop.example.com
Accept: application/json
```

Mapper xử lý theo trình tự khái quát:

1. Lấy host name `shop.example.com` từ thông tin request và tìm Host tương ứng.
2. Trong Host đó, tìm Context có context path khớp dài nhất; `/shop` được chọn.
3. Bỏ phần context path khỏi đường dẫn dùng để xét servlet mapping. Phần path còn lại là `/api/orders/42`.
4. So khớp các URL pattern của Context; `/api/*` khớp và được ánh xạ đến Wrapper của `ApiServlet`.
5. Container chạy các Valve và Filter áp dụng cho request, sau đó gọi Servlet.
6. Servlet xử lý nghiệp vụ và tạo response; Tomcat chuyển response về Connector để gửi cho client.

Query string `expand=items` không tham gia chọn Context hoặc URL pattern của Servlet. Servlet có thể đọc nó bằng `request.getQueryString()` hoặc `request.getParameter("expand")` nếu parameter được phân tích phù hợp.

```mermaid
flowchart LR
    A[shop.example.com] --> B[Host shop.example.com]
    B --> C[Context /shop]
    C --> D[Đường dẫn còn lại /api/orders/42]
    D --> E[Pattern /api/*]
    E --> F[Wrapper ApiServlet]
```

## 4. Quan hệ giữa URL, context path và servlet path

Servlet API cung cấp nhiều phương thức để quan sát kết quả định tuyến. Không nên coi chúng là các cách viết khác nhau của cùng một URL.

Với request:

```text
GET /shop/api/orders/42?expand=items
```

và mapping `/api/*` trong Context `/shop`, các giá trị điển hình là:

| Phương thức | Giá trị | Ý nghĩa |
|---|---|---|
| `getRequestURI()` | `/shop/api/orders/42` | Request URI, không gồm query string |
| `getContextPath()` | `/shop` | Đường dẫn của ứng dụng |
| `getServletPath()` | `/api` | Phần khớp servlet mapping path |
| `getPathInfo()` | `/orders/42` | Phần còn lại sau path mapping |
| `getQueryString()` | `expand=items` | Query string thô |
| `mapping.getServletName()` | `ApiServlet` | Tên Servlet được chọn từ `HttpServletMapping` |

Với exact mapping `/health`, `getServletPath()` thường là `/health` và `getPathInfo()` là `null`. Với extension mapping, servlet path thường chứa đường dẫn được yêu cầu và path info là `null`. Giá trị thực tế cần được xác nhận theo mapping và Servlet API đang dùng.

Từ Servlet 4.0 trở lên, `HttpServletRequest.getHttpServletMapping()` cung cấp thông tin về mapping đã chọn như pattern, match value, tên Servlet và loại mapping (`EXACT`, `PATH`, `EXTENSION`, `DEFAULT`, `CONTEXT_ROOT`). Đây là công cụ hữu ích khi cần xác định request đã khớp quy tắc nào. `getServletName()` là phương thức của đối tượng `HttpServletMapping`, không phải phương thức trực tiếp của `HttpServletRequest`.

Ví dụ ghi log thông tin mapping trong Servlet:

```java
var mapping = request.getHttpServletMapping();

log.info("uri={}, context={}, servletPath={}, pathInfo={}, servlet={}, pattern={}, match={}",
        request.getRequestURI(),
        request.getContextPath(),
        request.getServletPath(),
        request.getPathInfo(),
        mapping.getServletName(),
        mapping.getPattern(),
        mapping.getMappingMatch());
```

API trên có trong Servlet 4.0 trở lên. Với Tomcat dùng Servlet API cũ hơn, có thể ghi lại URI, context path, servlet path và path info để điều tra, nhưng không có `HttpServletMapping`.

## 5. Mapper, Valve và Filter làm những việc khác nhau

Ba thành phần thường xuất hiện gần nhau trong luồng request nhưng không thay thế nhau:

| Thành phần | Phạm vi | Vai trò |
|---|---|---|
| Mapper | Container Tomcat | Chọn Host, Context và Wrapper từ thông tin request |
| Valve | Pipeline của Engine, Host, Context hoặc Wrapper | Chặn, quan sát hoặc bổ sung xử lý ở cấp container |
| Filter | Bên trong web application | Bao quanh request/response trước hoặc sau Servlet theo URL/Servlet name và dispatcher type |

Mapper trả lời request sẽ đến Servlet nào. Valve có thể ghi access log, kiểm tra IP, xác thực ở cấp container hoặc áp dụng logic chung. Filter thường xử lý xác thực ứng dụng, CORS, encoding, logging, tracing hoặc nén response. Filter chain được xây dựng dựa trên các khai báo filter mapping và dispatcher type; Filter không phải một cấp trong cây Host → Context → Wrapper.

Dispatcher type cũng ảnh hưởng đến Filter nào chạy. `REQUEST` áp dụng cho request ban đầu; `FORWARD`, `INCLUDE`, `ERROR` và `ASYNC` áp dụng cho các kiểu dispatch tương ứng. Khi bảo vệ tài nguyên, cần kiểm tra các luồng forward, error và async có được bảo vệ theo chính sách hay không, thay vì chỉ kiểm tra request trực tiếp từ browser.

## 6. Mapper của Tomcat và HandlerMapping của framework

Tên “mapping” cũng xuất hiện trong framework web. Hai cấp định tuyến sau đây có phạm vi khác nhau:

```mermaid
flowchart TD
    R[HTTP request] --> TM[Tomcat Mapper]
    TM --> W[Wrapper của DispatcherServlet]
    W --> SM[Spring MVC HandlerMapping]
    SM --> H[Controller method / Handler]
    H --> OUT[Response]
```

Ví dụ ứng dụng Spring MVC chỉ có một `DispatcherServlet` ánh xạ `/`. Tomcat Mapper chọn Context của ứng dụng và Wrapper của `DispatcherServlet`. Sau đó Spring MVC đọc route như `/api/orders/{id}` và chọn controller method phù hợp. Nếu Tomcat không tìm thấy Context hoặc Wrapper, request có thể thất bại trước khi Spring MVC được gọi.

Vì vậy, cần xác định đúng lớp khi điều tra:

- Tomcat trả `404` trước khi request vào ứng dụng: kiểm tra Host, Context path, deployment và servlet mapping.
- `DispatcherServlet` đã nhận request nhưng Spring trả `404`: kiểm tra `@RequestMapping`, HTTP method, path, profile hoặc cấu hình component scan.
- Spring đã chọn controller nhưng nghiệp vụ trả lỗi: kiểm tra logic ứng dụng và dependency.

Không nên dùng từ “Tomcat Mapper” để chỉ cơ chế tìm controller của Spring, hoặc ngược lại.

## 7. Những yếu tố làm thay đổi kết quả định tuyến

### 7.1. Reverse proxy và rewrite đường dẫn

Reverse proxy có thể thay đổi host, scheme hoặc path trước khi request đến Tomcat. Ví dụ client gọi `/store/api/orders`, proxy bỏ prefix `/store` và chuyển tiếp `/shop/api/orders`. Mapper chỉ nhìn thấy request mà Connector nhận được ở phía backend. Khi chẩn đoán, phải đối chiếu URL phía client, quy tắc rewrite của proxy và request URI thực tế tại Tomcat.

Nếu proxy chuyển tiếp Host nội bộ thay vì Host công khai, Tomcat có thể chọn nhầm virtual Host hoặc ứng dụng có thể tạo redirect sai. Cấu hình proxy cần nhất quán về Host/authority và các forwarded header; chỉ tin các header này từ proxy được kiểm soát.

### 7.2. Chuẩn hóa và mã hóa đường dẫn

Đường dẫn có thể chứa percent-encoding, dấu chấm, dấu gạch chéo hoặc ký tự Unicode. Proxy, Connector và ứng dụng phải diễn giải chúng nhất quán. Các đường dẫn bất thường như segment `..`, dấu gạch chéo mã hóa `%2F`, backslash hoặc encoding không hợp lệ có thể bị từ chối hoặc xử lý theo cấu hình Connector. Không tự decode URI nhiều lần trong Filter hoặc ứng dụng vì có thể tạo khác biệt giữa đường dẫn được bảo vệ và đường dẫn cuối cùng được truy cập.

Không nên xây dựng kiểm soát quyền dựa trên so sánh chuỗi URL tự viết nếu container và framework đã có API path/mapping chuẩn. Đặc biệt, kiểm tra quyền cần diễn ra trên tài nguyên đã được chuẩn hóa và nhất quán với quy tắc định tuyến.

### 7.3. Deploy, undeploy và nhiều phiên bản Context

Khi ứng dụng được deploy, Tomcat đăng ký Context và các Wrapper cùng URL pattern của chúng. Khi undeploy, các ánh xạ tương ứng được loại bỏ. Nếu Context chưa khởi động thành công, Host hoặc Context path có thể tồn tại trong cấu hình nhưng request không được xử lý như mong đợi; cần xem log deploy và trạng thái Context.

Tomcat hỗ trợ parallel deployment với các phiên bản ứng dụng cùng context path, thường được phân biệt bằng version trong tên WAR. Cơ chế chọn phiên bản Context có quy tắc riêng, có liên quan đến session và phiên bản triển khai. Khi dùng tính năng này, cần theo dõi chính sách phiên bản và session thay vì giả định hai Context cùng context path là hai ứng dụng độc lập được chọn ngẫu nhiên.

## 8. Ví dụ cấu hình và kiểm tra định tuyến

Giả sử cấu trúc triển khai:

```text
CATALINA_BASE/
└── webapps/
    ├── ROOT.war       -> Context ROOT
    ├── shop.war       -> Context /shop
    └── admin.war      -> Context /admin

Trong ứng dụng shop:
    /health            -> HealthServlet
    /api/*             -> ApiServlet
    *.jsp              -> JspServlet
    /                  -> DefaultServlet
```

Một số request và đích dự kiến:

| Request | Host | Context | Wrapper |
|---|---|---|---|
| `GET /` | Host được chọn theo Host header | ROOT | DefaultServlet hoặc mapping root phù hợp |
| `GET /shop/health` | Host shop | `/shop` | `HealthServlet` |
| `GET /shop/api/orders/42` | Host shop | `/shop` | `ApiServlet` |
| `GET /shop/views/report.jsp` | Host shop | `/shop` | `JspServlet` |
| `GET /admin/users` | Host admin | `/admin` | Servlet được mapping trong ứng dụng admin |

Kiểm tra Host và status response bằng curl:

```bash
curl -i https://shop.example.com/shop/health
```

Nếu DNS chưa trỏ đến máy Tomcat nhưng cần thử một IP cụ thể, có thể dùng `--resolve` để giữ nguyên Host và SNI theo hostname:

```bash
curl -i --resolve shop.example.com:443:192.0.2.25 \
  https://shop.example.com/shop/api/orders/42
```

Không dùng IP làm URL nếu mục tiêu là kiểm tra virtual host theo hostname, vì khi đó Host/authority và SNI có thể khác với request production.

## 9. Chẩn đoán lỗi định tuyến

| Triệu chứng | Điểm cần kiểm tra | Hướng xử lý |
|---|---|---|
| Request vào nhầm website | Host header, Alias, Engine `defaultHost`, proxy host rewrite | Kiểm tra Host/authority từ client đến Connector và cấu hình Host |
| `404` cho toàn bộ ứng dụng | Context chưa deploy, Context path sai, ứng dụng khởi động lỗi | Kiểm tra log deployment, trạng thái Context và URL thực tế |
| Chỉ một endpoint bị `404` | Servlet mapping sai, sai path, sai chữ hoa/thường hoặc framework route không khớp | Ghi `getRequestURI`, context path, servlet path, path info và mapping |
| Request vào nhầm Servlet | Exact/path/extension/default mapping có độ ưu tiên khác nhau | Đối chiếu toàn bộ URL pattern trong Context và quy tắc ưu tiên |
| Tài nguyên tĩnh không tải được | DefaultServlet bị thay mapping, resource path sai hoặc quyền truy cập file | Kiểm tra mapping `/`, vị trí resource và cấu hình ứng dụng |
| `405 Method Not Allowed` | Servlet hoặc framework không hỗ trợ method | Kiểm tra `doGet`, `doPost`, `Allow` và route của framework |
| Chỉ lỗi khi đi qua proxy | Rewrite path, Host, forwarded header hoặc encoding | So sánh request URI và Host trước/sau proxy |
| Lỗi với đường dẫn có `%2F` hoặc ký tự đặc biệt | Khác biệt chuẩn hóa/decoding giữa proxy và Connector | Kiểm tra chính sách encoded path, từ chối đường dẫn mơ hồ |
| Deploy xong nhưng mapping cũ còn được dùng | Phiên bản Context, cache phía proxy hoặc request đang đến node khác | Kiểm tra trạng thái deployment và backend thực sự nhận request |

Khi điều tra, nên ghi lại tối thiểu:

- Host/authority mà Tomcat nhận.
- Request URI, context path, servlet path, path info.
- Tên Servlet và thông tin mapping nếu Servlet API hỗ trợ.
- Context và Host được chọn, trạng thái deployment.
- HTTP method, status, request ID và node/backend xử lý request.

Không ghi token, Cookie hoặc dữ liệu cá nhân vào log. Nếu bật access log, có thể bổ sung các trường như virtual host, request line, URI, query string, status, thời gian xử lý và tên node để so sánh giữa các backend. Log ở cấp proxy và Tomcat nên dùng cùng correlation ID để theo dõi một request xuyên suốt.

## 10. Checklist kiểm tra khi một URL không đến đúng Servlet

1. Xác nhận client gọi đúng scheme, hostname, port, path và method.
2. Xác nhận DNS/TLS/SNI và Host hoặc `:authority` phù hợp với virtual Host mong muốn.
3. Kiểm tra reverse proxy có rewrite Host hoặc path hay không; xác nhận request URI Tomcat thực sự nhận.
4. Xác nhận Host tồn tại hoặc request được xử lý bởi `defaultHost` dự kiến.
5. Xác nhận Context đã deploy, context path chính xác và ứng dụng khởi động thành công.
6. Liệt kê servlet mapping và áp dụng thứ tự exact → path-prefix dài nhất → extension → default.
7. Kiểm tra Filter, Valve, security constraint và dispatcher type có chặn hoặc chuyển request không.
8. Nếu ứng dụng dùng framework, kiểm tra route/controller sau khi xác nhận request đã đến đúng Servlet.
9. Đối chiếu access log, application log và log của proxy bằng request ID.

## Kết luận

Mapper là lớp định tuyến của Tomcat, ánh xạ request vào Host, Context và Wrapper dựa trên host name, context path và servlet URL pattern. Kết quả đó xác định ứng dụng và Servlet nhận request; Valve và Filter tiếp tục áp dụng xử lý ở các phạm vi riêng, còn framework có thể định tuyến thêm đến controller bên trong Servlet. Khi debug, hãy lần lượt kiểm tra Host, Context, Wrapper và cuối cùng mới đến route của framework để tìm đúng tầng gây lỗi.
