# Chẩn đoán HTTP 404 do context path, servlet mapping hoặc tài nguyên không tồn tại trên Apache Tomcat

## 1. Mục tiêu và tình huống thực tế

Ứng dụng Java triển khai lên **Apache Tomcat** có thể khởi động thành công nhưng người dùng vẫn gặp **HTTP 404 Not Found** khi gọi API, mở trang JSP hoặc tải file CSS, JavaScript, hình ảnh. Nguyên nhân phổ biến là URL gọi vào không khớp **context path**, không có **servlet mapping** tương ứng, hoặc trỏ tới một **tài nguyên không tồn tại trong bản triển khai**. Hệ thống dùng reverse proxy, virtual host hoặc Spring MVC còn có thêm tầng định tuyến cần kiểm tra.

Bài thuộc chương **Chẩn đoán sự cố** của module `RUNTIME_SERVLET_CONTAINER_TOMCAT`. Kiến thức được đặt trong bối cảnh vận hành Tomcat làm servlet container cho ứng dụng Java, từ deploy WAR, servlet và connector đến chẩn đoán hệ thống production.

Sau khi học, người đọc có thể:

- Phân rã URL thành Host, context path và path bên trong web application.
- Hiểu thứ tự chọn servlet theo exact, path-prefix, extension và default mapping.
- Phân biệt 404 do chưa deploy, sai context, sai mapping, thiếu static resource hay logic nghiệp vụ.
- Dùng `curl`, Catalina log, Tomcat access log và log ứng dụng để tìm tầng trả 404.
- Xử lý sự khác biệt giữa URL public và URL backend khi dùng reverse proxy.
- Đưa ra sửa đổi có thể kiểm chứng bằng cả test hợp lệ lẫn test URL thực sự không tồn tại.

**Phiên bản ví dụ:** Tomcat 10.1 và `jakarta.servlet`. Tomcat 9 dùng namespace `javax.servlet`; không mặc định đem WAR cũ dùng `javax.*` chạy trên Tomcat 10.1 mà không chuyển đổi/đảm bảo tương thích.

## 2. Cách Tomcat phân giải một URL

Giả sử ứng dụng được deploy thành `inventory.war` với context path `/inventory`, Servlet xử lý endpoint `/api/products/42`. Một URL hoàn chỉnh có dạng:

```text
https://shop.example.test/inventory/api/products/42?detail=true
│       │                 │          │
│       │                 │          └── Path bên trong context: /api/products/42
│       │                 └───────────── Context path: /inventory
│       └─────────────────────────────── Host (có thể kèm port)
└─────────────────────────────────────── Scheme

Query string: detail=true (không thuộc servlet mapping).
```

Tomcat trước tiên nhận request trên connector, chọn Host phù hợp rồi xác định web application/context. Trong context, container chọn servlet hoặc DefaultServlet; sau đó framework hoặc servlet có thể định tuyến thêm và tạo phản hồi. Không phải mọi 404 đều xuất phát từ cùng một tầng.

```mermaid
flowchart TD
    A["Client thấy HTTP 404"] --> B{"Request có tới Tomcat?"}
    B -- "Không / chưa rõ" --> P["Kiểm tra proxy, LB, CDN, upstream"]
    B -- "Có" --> C{"Đúng Host và context?"}
    C -- "Không" --> D["Kiểm tra context deploy và virtual host"]
    C -- "Có" --> E{"Có servlet/resource mapping?"}
    E -- "Không" --> F["Kiểm tra @WebServlet, web.xml và DefaultServlet"]
    E -- "Có" --> G{"Ai tạo 404?"}
    G -- "Framework / nghiệp vụ" --> H["Kiểm tra controller, route, dữ liệu"]
    G -- "Static / JSP" --> I["Kiểm tra WAR, đường dẫn và quyền truy cập"]
    P --> J["Sửa đúng tầng, chạy test hồi quy"]
    D --> J
    F --> J
    H --> J
    I --> J
```

Ví dụ `/inventory/api/health` và `/api/health` thường **không** là cùng một endpoint: URL thứ hai được tìm trong root context, nếu root context tồn tại. Tên context có phân biệt chữ hoa/chữ thường, do đó `/Inventory` khác `/inventory`. Dấu `/` cuối URL, redirect và ký tự URL-encoded cũng cần được ghi lại trong quá trình điều tra.

## 3. Nguyên nhân 1: context path sai hoặc webapp chưa deploy

### 3.1. WAR và context path

Khi Tomcat tự triển khai WAR theo quy ước phổ biến tại Host có `appBase=webapps`, basename thường quyết định context path:

| WAR | Context path | URL truy cập minh họa |
|---|---|---|
| `inventory.war` | `/inventory` | `http://localhost:8080/inventory/` |
| `ROOT.war` | Root context, `getContextPath()` trả chuỗi rỗng | `http://localhost:8080/` |
| `customer-portal.war` | `/customer-portal` | `http://localhost:8080/customer-portal/` |
| `inventory##v2.war` | `/inventory` với version song song `v2` | `http://localhost:8080/inventory/` |

Tomcat còn hỗ trợ context descriptor và các cách deploy khác; vì vậy **tên WAR chỉ là gợi ý**, không thay thế việc xác nhận context đang chạy. Với Spring Boot nhúng Tomcat, config ứng dụng quyết định context path chứ không dựa vào tên WAR được thả vào `webapps`.

Một phép thử nhanh:

```bash
curl -i http://127.0.0.1:8080/inventory/api/health
curl -i http://127.0.0.1:8080/api/health
curl -i http://127.0.0.1:8080/Inventory/api/health
```

Nếu chỉ URL đầu tiên 200, nhiều khả năng API được publish trong context `/inventory`. Nếu cả ba 404, **chưa thể kết luận** do sai context: mapping, ứng dụng chưa khởi động hoặc controller đều có thể là nguyên nhân.

### 3.2. File WAR tồn tại chưa có nghĩa deploy thành công

WAR có thể nằm ở `webapps` mà webapp vẫn không chạy vì lỗi `web.xml`, thiếu class/dependency, lỗi `ServletContextListener`, ứng dụng khởi động thất bại hoặc conflict servlet mapping. Khi đó client có thể thấy 404 hoặc lỗi khác tùy trạng thái và cấu hình.

Thực hiện theo thứ tự:

1. Xác nhận WAR/context được deployment manager nhận và đang ở trạng thái running; Tomcat Manager chỉ dùng nếu hệ thống đã bật và người vận hành có quyền phù hợp.
2. Đọc thông báo deploy ở `catalina.*.log`, `localhost.*.log` hoặc console/systemd/container log đúng môi trường. Tìm **exception gốc**, không chỉ dòng cuối stack trace.
3. Kiểm tra tên context, cấu hình trong `conf/Catalina/<host>/<context>.xml` nếu dùng context descriptor, cùng cấu hình Host liên quan.
4. So sánh bản artifact đang triển khai với bản release kỳ vọng; code local có thể đã khác WAR production.
5. Sau khi xử lý lỗi startup, thử lại một endpoint **đã biết tồn tại** và kiểm tra access log.

Với virtual host, `Host` header còn ảnh hưởng nơi Tomcat tìm context. Cùng IP:port có thể phục vụ nhiều Host:

```bash
curl -i --http1.1 \
  -H "Host: inventory.example.test" \
  http://127.0.0.1:8080/inventory/api/health
```

Lệnh trên phù hợp cho HTTP. Với HTTPS và TLS/SNI, nên giữ đúng hostname trong URL và dùng `curl --resolve` để chỉ định IP; đổi mỗi Host header chưa chắc tái hiện đầy đủ đường đi.

## 4. Nguyên nhân 2: servlet mapping không trùng đường dẫn

Sau khi chọn webapp, Tomcat tìm servlet phù hợp theo các quy tắc mapping tiêu chuẩn:

| Kiểu | Mapping | Ví dụ match | Ghi chú |
|---|---|---|---|
| Exact | `/api/health` | `/api/health` | Chính xác từng segment |
| Path-prefix | `/api/*` | `/api/products` | Chọn tiền tố dài nhất phù hợp |
| Extension | `*.jsp` | `/pages/home.jsp` | Theo đuôi tệp |
| Default | `/` | Path chưa được mapping ưu tiên hơn chọn | Thường phục vụ static resource |
| Context-root | Chuỗi rỗng `""` | URL gốc context | Mapping riêng cho root |

Thứ tự ưu tiên: **exact → longest path-prefix → extension → default**. Mapping `/*` và `/` không tương đương: `/*` là path-prefix bao trùm và có thể nhận cả URL static/JSP mà ứng dụng muốn Servlet mặc định xử lý. `/` là default mapping.

### 4.1. Ví dụ Servlet dùng đúng context

Giả sử WAR `inventory.war` chứa:

```java
package example;

import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;

@WebServlet(name = "HealthServlet", urlPatterns = "/api/health")
public class HealthServlet extends HttpServlet {
    @Override
    protected void doGet(HttpServletRequest req,
                         HttpServletResponse resp) throws IOException {
        resp.setContentType("text/plain;charset=UTF-8");
        resp.getWriter().write("OK");
    }
}
```

URL hợp lệ nếu context là `/inventory`:

```bash
curl -i http://127.0.0.1:8080/inventory/api/health
```

Nếu client gọi `/inventory/health` thì sẽ không match annotation `/api/health`. Nếu gọi `/api/health`, context prefix lại bị thiếu. Sửa URL của client, thiết lập context phù hợp hoặc bổ sung mapping **có chủ đích**; đừng dùng mapping toàn cục chỉ để che một endpoint sai.

### 4.2. Phân biệt requestURI, contextPath, servletPath và pathInfo

Khi một servlet có mapping `/api/*` nhận `/inventory/api/products/42`, các giá trị điển hình là:

```text
request.getRequestURI()   = /inventory/api/products/42
request.getContextPath()  = /inventory
request.getServletPath()  = /api
request.getPathInfo()     = /products/42
```

Có thể dùng Servlet chẩn đoán ngắn gọn **trong môi trường lab**:

```java
@WebServlet("/debug-path/*")
public class DebugPathServlet extends HttpServlet {
    @Override
    protected void doGet(HttpServletRequest req,
                         HttpServletResponse resp) throws IOException {
        resp.setContentType("text/plain;charset=UTF-8");
        resp.getWriter().printf(
            "uri=%s%ncontext=%s%nservlet=%s%npathInfo=%s%n",
            req.getRequestURI(),
            req.getContextPath(),
            req.getServletPath(),
            req.getPathInfo());
    }
}
```

Ví dụ cần các import Jakarta Servlet/Java tương tự Servlet ở trên. Nên xóa hoặc hạn chế quyền truy cập endpoint debug sau khi kiểm thử. `requestURI` là URL path mà container **nhìn thấy**, có thể khác URL ngoài nếu proxy rewrite.

### 4.3. Mapping khai báo nhưng không có hiệu lực

- Class Servlet không được đóng gói vào `WEB-INF/classes` hoặc JAR phù hợp trong `WEB-INF/lib`.
- Annotation `@WebServlet` bị bỏ qua do cấu hình deployment descriptor, ví dụ `web.xml` có `metadata-complete="true"`.
- `web.xml` khai báo sai `<servlet-name>`, `<url-pattern>` hoặc bị trùng/xung đột mapping gây deploy failure.
- Ứng dụng build theo `javax.servlet` nhưng chạy trên container Jakarta Servlet không tương thích.
- Servlet dispatcher được chọn nhưng **controller route** trong framework không khớp.
- Filter, forward, error handler hoặc nghiệp vụ chủ động trả 404 dù servlet đã match.

Chẩn đoán phải dựa trên **mapping runtime của artifact đang deploy**. Thay đổi annotation trong source nhưng chưa redeploy sẽ không thay đổi hành vi trên server.

## 5. Nguyên nhân 3: tài nguyên tĩnh hoặc JSP không tồn tại ở URL public

Tomcat thường phục vụ static resource qua **DefaultServlet**. Đường dẫn public được xác định theo cấu trúc **webapp sau build và deploy**, không nhất thiết tương ứng đường dẫn trong IDE.

Giả sử WAR có cấu trúc:

```text
inventory.war
├── index.html
├── assets/
│   ├── app.css
│   └── logo.svg
├── WEB-INF/
│   ├── web.xml
│   ├── classes/
│   ├── lib/
│   └── views/
│       └── invoice.jsp
└── META-INF/
```

Khi context path là `/inventory`:

| Request URL | Kỳ vọng | Giải thích |
|---|---|---|
| `/inventory/index.html` | Có thể 200 | File ở root của WAR |
| `/inventory/assets/app.css` | Có thể 200 | File public tồn tại đúng chỗ |
| `/inventory/assets/App.css` | Thường 404 | Sai chữ hoa/thường |
| `/inventory/static/app.css` | 404 nếu không được map riêng | Không có path đó trong WAR |
| `/inventory/WEB-INF/views/invoice.jsp` | Không được truy cập trực tiếp | `WEB-INF` chứa tài nguyên được bảo vệ |
| `/inventory/WEB-INF/web.xml` | Không được truy cập trực tiếp | Không được lộ cấu hình |

Resource trong `WEB-INF` và `META-INF` được container bảo vệ khỏi truy cập trực tiếp theo quy định. JSP trong `WEB-INF/views` vẫn có thể render bằng `RequestDispatcher.forward(...)` hoặc view resolver của framework.

### 5.1. Chẩn đoán lỗi đường dẫn CSS/JS

Khi mở `https://example.com/inventory/orders/42`, HTML có đoạn:

```html
<!-- Đường dẫn tương đối có thể bị resolve từ URL trang hiện tại -->
<link rel="stylesheet" href="assets/app.css">

<!-- Đường dẫn tuyệt đối theo URL public đang dùng -->
<link rel="stylesheet" href="/inventory/assets/app.css">
```

Hãy mở tab **Network** của trình duyệt, xem **Request URL thực tế** của file CSS/JS rồi so với đường dẫn bên trong WAR. Nếu trình duyệt yêu cầu `/inventory/orders/assets/app.css` nhưng file ở `/inventory/assets/app.css`, nguyên nhân nằm ở cách HTML sinh URL.

Với JSP, có thể xây dựng URL theo context:

```jsp
<link rel="stylesheet"
      href="${pageContext.request.contextPath}/assets/app.css">
```

Ở root context, `request.getContextPath()` trả chuỗi rỗng. Nếu proxy publish ứng dụng dưới prefix khác context path backend, cần thêm cấu hình URL public/forwarded prefix phù hợp; cách nối context trong JSP không tự giải quyết mọi kiểu proxy rewrite.

Các điểm cần kiểm tra khác:

1. File thực sự có mặt trong WAR đang chạy, đúng path và đúng chữ hoa/thường.
2. `src/main/webapp/assets/app.css` thường trở thành `/assets/app.css` trong WAR truyền thống, nhưng cấu hình build có thể thay đổi.
3. Mapping `/*` hoặc filter có thể can thiệp trước khi DefaultServlet phục vụ file.
4. Browser cache/CDN có thể giữ URL cũ sau release hoặc request asset với hash mới chưa deploy.
5. Với URL `/inventory/`, kiểm tra `welcome-file-list`, `index.html` hoặc trang root tương ứng. Context có API chạy được nhưng không có trang welcome vẫn có thể 404 tại root.

**Chú ý với redirect:** `/inventory` và `/inventory/` có thể được xử lý khác ở container và proxy. Khi điều tra hãy xem status trung gian và header `Location`; `curl -L` tự theo redirect dễ giấu lần chuyển hướng gây sai URL.

## 6. Phân biệt 404 của Servlet với 404 của framework/nghiệp vụ

Nếu dùng Spring MVC, request có thể đã vào `DispatcherServlet` nhưng không có handler tương ứng. Ngược lại, một controller match thành công vẫn có thể cố ý trả `404` vì không tìm thấy dữ liệu.

Ví dụ:

```java
@RestController
@RequestMapping("/api/products")
public class ProductController {
    @GetMapping("/{id}")
    public ResponseEntity<String> get(@PathVariable long id) {
        return id == 42
            ? ResponseEntity.ok("Product 42")
            : ResponseEntity.notFound().build();
    }
}
```

Với context `/inventory`:

- `GET /inventory/api/products/42`: match route, ví dụ trả 200.
- `GET /inventory/api/product/42`: có thể 404 vì **route không tồn tại**.
- `GET /inventory/api/products/99`: match route nhưng ví dụ **chủ động trả 404** vì product không tồn tại.

Không sửa servlet mapping khi vấn đề thực ra do thiếu entity trong cơ sở dữ liệu.

Spring Boot dùng embedded Tomcat có thể khai báo:

```properties
server.port=8080
server.servlet.context-path=/inventory
```

Thuộc tính `spring.mvc.servlet.path`, nếu được cấu hình, có thể tạo thêm prefix cho DispatcherServlet. Chẳng hạn context `/inventory`, servlet path `/api` và controller mapping `/products` thì URL thường là `/inventory/api/products`. Cần đọc đúng các giá trị thực tế, không cộng prefix theo phỏng đoán.

Trong Spring Boot với Spring MVC mặc định, file `src/main/resources/static/app.css` thường public tại `/inventory/app.css`, **không** phải `/inventory/static/app.css`. Cách phục vụ file này phụ thuộc cấu hình resource handler của framework và kiểu đóng gói.

## 7. Reverse proxy làm thay đổi path khiến backend trả 404

Đây là nguyên nhân thường gặp khi **gọi trực tiếp Tomcat thành công nhưng domain public trả 404**.

Ví dụ Nginx, khi Tomcat deploy app tại context `/inventory`:

```nginx
# Giữ nguyên prefix /inventory/ khi forward.
location /inventory/ {
    proxy_pass http://127.0.0.1:8080;
}
```

Ở dạng này, URL ngoài `/inventory/api/health` thường được forward tới backend vẫn là `/inventory/api/health`.

Nếu viết:

```nginx
# Dấu "/" ở URI của proxy_pass thay thế prefix location.
location /inventory/ {
    proxy_pass http://127.0.0.1:8080/;
}
```

Trong trường hợp Nginx điển hình, request ngoài `/inventory/api/health` sẽ được forward thành `/api/health`; Tomcat tìm route ở root context và có thể trả 404. Kết quả cuối còn phụ thuộc `rewrite`, các `location` khác và topology thực tế.

Việc bỏ prefix cũng **có thể là thiết kế đúng** nếu webapp backend được deploy ở root context. Do đó phải đối chiếu **URL public → URI tới upstream → context thực**.

| Tầng | Kiểm tra gì? | Bằng chứng |
|---|---|---|
| Trình duyệt/client | URL public, method, redirect | DevTools Network, `curl -v` |
| CDN/load balancer | Route, upstream đã chọn | Access/error log, upstream status |
| Nginx/Ingress | `location`, `rewrite`, `proxy_pass` | Config và URI upstream quan sát được |
| Tomcat | Host, requestURI, context path | Access log, diagnostics ở server |
| Framework | Controller mapping và trạng thái nghiệp vụ | Handler mapping, application log |

Các header `X-Forwarded-Proto`, `X-Forwarded-Host` và `X-Forwarded-Prefix` có thể được framework tin cậy sử dụng để xây dựng URL public, **nhưng không tự thay đổi** cách Tomcat chọn context deploy. Nếu dùng `RemoteIpValve` hoặc forwarded-header handling, xác định rõ proxy được tin cậy; đừng tin header do client Internet tự khai báo.

## 8. Thu thập chứng cứ bằng curl và log Tomcat

### 8.1. Ba request xác định tầng lỗi

```bash
# A: trực tiếp tới Tomcat, có context.
curl --http1.1 -v --include \
  http://127.0.0.1:8080/inventory/api/health

# B: trực tiếp tới Tomcat, thiếu context.
curl --http1.1 -v --include \
  http://127.0.0.1:8080/api/health

# C: qua domain public.
curl --http1.1 -v --include \
  https://inventory.example.test/inventory/api/health
```

| Kết quả A | B | C | Hướng điều tra đầu tiên |
|---|---|---|---|
| 200 | 404 | 200 | Context/đường đi thường đã phù hợp |
| 200 | 404 | 404 | Proxy, virtual host, URL public |
| 404 | 404 | 404 | Deploy, context, mapping hoặc route nghiệp vụ |
| 200 | 200 | 404 | Vẫn cần xem proxy; root context có thể có route riêng |

Đây là gợi ý khoanh vùng, **không thay cho kiểm chứng bằng log**. Dùng GET để thử endpoint GET; `curl -I` gửi HEAD nên không nhất thiết có hành vi giống GET. Ghi response và thời điểm thay vì chỉ nhìn một dòng báo lỗi.

### 8.2. AccessLogValve và Catalina log

Ví dụ cấu hình AccessLogValve ở phạm vi Host phù hợp:

```xml
<Valve className="org.apache.catalina.valves.AccessLogValve"
       directory="logs"
       prefix="localhost_access_log"
       suffix=".txt"
       pattern="%h %t &quot;%r&quot; %s %b %D" />
```

`%r` biểu diễn request line, `%s` là status, `%b` là response size và `%D` là thời lượng xử lý tính bằng mili giây trong Tomcat hiện đại. Nếu hệ thống đã bật access log, hãy dùng cấu hình hiện có hoặc cập nhật có kiểm soát, tránh ghi trùng.

Tìm lỗi deploy và lifecycle trong `catalina.*.log`, `localhost.*.log` hoặc console/service/container log theo phương thức vận hành. Exception trong khởi tạo Servlet/Listener có thể làm context không chạy, sau đó người dùng chỉ thấy URL 404.

Nếu proxy trả 404 **trước khi forward**, Tomcat sẽ không có request tương ứng trong access log. Tuy vậy, log vắng mặt cũng có thể vì Valve chưa bật hoặc log nằm ở Host khác. Cần xác minh đường đi bằng proxy log và request ID/timestamp.

### 8.3. Dấu hiệu để phân biệt tầng tạo 404

- **Proxy/CDN:** không có bằng chứng request tới Tomcat; upstream route hoặc path rewrite có vấn đề.
- **Tomcat/context:** Host hoặc context được chọn không chứa ứng dụng kỳ vọng.
- **Servlet/DefaultServlet:** không có mapping ưu tiên phù hợp hoặc resource public không tồn tại.
- **Framework:** DispatcherServlet/JAX-RS nhận request nhưng không tìm thấy handler.
- **Nghiệp vụ:** handler match thành công, cố ý gọi `sendError(404)` hoặc trả `ResponseEntity.notFound()`.

Giao diện trang lỗi, header `Server` hoặc body 404 chỉ là **dấu hiệu**, vì mọi tầng đều có thể tùy chỉnh chúng. Bằng chứng tốt hơn là đối chiếu request ID, timestamp và URI giữa các tầng.

## 9. Quy trình xử lý sự cố từng bước

Giả sử sau release `inventory.war`, URL `https://inventory.example.test/inventory/api/health` trả 404.

**Bước 1 — Ghi nhận request thực.** Lưu scheme, Host, port, path, method, query, status, redirect, response body, thời điểm và release version. Đặc biệt xem URL do frontend thực sự tạo, không chỉ URL ghi trong tài liệu.

**Bước 2 — Tách proxy khỏi backend.** Gọi URL public và gọi trực tiếp Tomcat với Host/path thích hợp. Nếu backend 200 nhưng public 404, khoanh vùng ở LB, ingress, proxy hoặc Host routing. Nếu cả hai 404, kiểm tra context và mapping.

**Bước 3 — Xác nhận deployment.** Kiểm tra tên WAR, context descriptor, trạng thái webapp và log startup. Nếu ứng dụng không khởi động, sửa lỗi deploy trước khi tiếp tục điều tra servlet route.

**Bước 4 — Xác minh mapping thực.** Trích `contextPath`, `servletPath`, `pathInfo` và route framework trong môi trường kiểm thử. Kiểm tra `web.xml`, `@WebServlet` hoặc handler configuration trong WAR đang chạy.

**Bước 5 — Nếu chỉ static/JSP lỗi.** So URL Network với file trong WAR; xác nhận file public, welcome-file, path tương đối và tài nguyên được bảo vệ trong `WEB-INF`.

**Bước 6 — Sửa tại tầng tạo lỗi.** Có thể phải đổi URL frontend, context deployment, servlet mapping, resource packaging hoặc `proxy_pass`. Tránh catch-all trả 200 cho mọi URL vì sẽ che lỗi của API.

**Bước 7 — Hồi quy.** Thử API hợp lệ, API không tồn tại, static có/không có, JSP được render qua route, URL public, URL direct và Host phụ nếu có. Kiểm tra log/metric 404 sau sửa, không chỉ một request 200.

Ví dụ kết quả kỳ vọng:

```text
GET /inventory/api/health       → 200 OK
GET /inventory/assets/app.css   → 200 OK
GET /inventory/assets/no.css    → 404 đúng do thiếu file
GET /inventory/api/unknown      → 404 đúng do thiếu route
GET /api/health                 → 404 nếu root context không có route
GET /inventory/WEB-INF/web.xml  → không được trả nội dung file
```

**404 ở một URL không tồn tại là hành vi đúng**. Mục tiêu không phải giảm mọi 404 về 0, mà là khôi phục URL hợp lệ và giữ việc bảo vệ những resource không public.

## 10. Các lỗi sửa chữa thường gặp

**Đổi tên WAR nhưng quên sửa đường dẫn bên ngoài.** Ví dụ `order.war` nằm ở `/order` trong khi frontend gọi `/orders`. Cần thống nhất context publish hoặc tạo routing rõ ràng.

**Dùng mapping `/*` quá rộng.** Servlet chặn luôn URL JSP/static mà DefaultServlet hoặc JSP servlet phải xử lý. Xác minh pattern và thiết kế filter/dispatcher phù hợp.

**Chỉ sửa ở source, không kiểm tra WAR đang chạy.** Pipeline deploy có thể vẫn dùng bản cũ. Xác minh hash/version artifact và thời điểm deploy trước khi kết luận bản sửa không tác dụng.

**Chỉ dùng `curl -I`.** HEAD có thể khác GET vì servlet, controller hoặc proxy xử lý khác. Luôn tái hiện đúng HTTP method.

**Chỉ thử localhost.** Direct URL trả 200 nhưng domain production trả 404 do Nginx rewrite hoặc virtual host sai. Cần test cả đường đi client thật.

**Đọc sai đường dẫn static của framework.** Với WAR truyền thống, file public thường ở webapp root; với Spring Boot, classpath `static` thường được map trực tiếp ra URL path không chứa chữ `static`.

**Cho rằng 404 luôn là lỗi routing.** Controller có thể cố ý che tài nguyên không có quyền hoặc trả 404 do record không tồn tại. Đọc log nghiệp vụ trước khi thêm route.

**Bật SPA fallback quá rộng.** Chuyển mọi request về `index.html` có thể làm URL API sai trả HTTP 200 cùng HTML. Chỉ áp dụng fallback cho tập route giao diện đúng mục đích.

**Sửa nóng trong thư mục deploy mà không cập nhật nguồn.** Tomcat hoặc CI/CD có thể ghi đè. Đưa sửa đổi vào cấu hình, source hay artifact chính thống và deploy theo quy trình có thể rollback.

## 11. Bảng chẩn đoán nhanh

| Triệu chứng | Khả năng cao | Cách xác minh | Hướng khắc phục |
|---|---|---|---|
| Mọi `/inventory/*` đều 404 | Context sai, Host sai, deploy lỗi | Manager/log startup, thử đúng Host | Sửa deploy/context/virtual host |
| API 404, static 200 | Servlet mapping hoặc controller route sai | `@WebServlet`, `web.xml`, handler mapping | Sửa path/mapping |
| API 200, CSS/JS 404 | File thiếu hoặc URL static sai | Browser Network + WAR | Sửa resource build/URL |
| Chỉ qua proxy 404 | Rewrite prefix, upstream, Host | So direct và public | Sửa proxy/ingress |
| Route match nhưng ID 404 | Logic nghiệp vụ | Controller log và dữ liệu | Xác minh ID, semantics 404 |
| `/inventory/` 404, API 200 | Chưa có welcome page | `welcome-file-list`, root handler | Tạo route/page đúng mục đích |
| Sau deploy mọi URL lỗi | Context startup fail/artifact sai | Catalina log, trạng thái deploy | Sửa startup/rollback |
| URL `/WEB-INF/*` không truy cập được | Resource được bảo vệ | Kiểm tra layout WAR | Render qua forward/handler |

## 12. Thực hành điều tra 404

**Bối cảnh:** Tomcat 10.1 cổng 8080, WAR `inventory.war` có Servlet `/api/health`, static CSS `/assets/app.css`, phía trước là Nginx expose `/inventory/`.

1. Gọi `GET /inventory/api/health` và `GET /api/health` trực tiếp tới Tomcat; ghi status và body, giải thích khác biệt dựa trên context path.
2. Thử `/inventory/assets/app.css` và `/inventory/assets/missing.css`; kiểm tra vị trí file bên trong WAR để giải thích kết quả.
3. Trong môi trường lab, thay đổi `proxy_pass` giữa hai cấu hình ở phần 7, đối chiếu đường dẫn backend nhận và status public; khôi phục cấu hình đúng.
4. Giả lập đổi mapping `/api/health` sang `/api/status`, redeploy có kiểm soát và chứng minh vì sao URL cũ 404.
5. Xác nhận lại cả direct và public path, ghi log/trace chứng minh sửa lỗi. Chỉ đánh dấu PASS sau khi có kết quả thực tế.

Mẫu biên bản:

| Trường | Thông tin cần ghi |
|---|---|
| Artifact | Tên WAR, version hoặc build ID |
| Context | Context path thực tế và Host |
| Endpoint | Method, URL public, URI backend |
| Servlet | Mapping và path được chọn |
| Nguồn 404 | Proxy / container / framework / nghiệp vụ / static |
| Nguyên nhân | Bằng chứng từ config, log hoặc WAR |
| Sửa đổi | File/config/code thay đổi và release |
| Xác minh | Test hợp lệ + test thiếu resource + log sau sửa |

## 13. Tiêu chí hoàn thành

Một ca chẩn đoán 404 được xem là giải quyết khi:

- Đã xác nhận đúng **Connector, Host, context path và bản ứng dụng đang chạy**.
- Đã chỉ ra path bên trong context cùng servlet hoặc resource handler nhận request.
- Đã chứng minh **tầng tạo 404** bằng request và log/trace có thể đối chiếu.
- Đã sửa chính xác nguyên nhân về URL, context, mapping, WAR, resource hoặc proxy.
- Đã kiểm tra cả đường đi trực tiếp vào Tomcat và đường đi người dùng sử dụng, nếu có reverse proxy.
- Đã giữ đúng hành vi 404 cho URL không tồn tại và không làm lộ tài nguyên được bảo vệ.
- Đã ghi lại cấu hình, phiên bản, testcase và bằng chứng để người khác tái hiện.

Cách làm hiệu quả là đi theo chuỗi **URL thực tế → Connector/Host → context → servlet/resource → framework/nghiệp vụ**, kiểm tra từng bước bằng cấu hình và log. Khi biết Tomcat nhận URI nào và thành phần nào tạo response, lỗi 404 sẽ được khoanh vùng có hệ thống thay vì sửa bằng phỏng đoán.
