# Tài nguyên tĩnh qua DefaultServlet

Apache Tomcat là Servlet container cho ứng dụng web Java, nhưng không phải mọi HTTP request đều cần đi qua Servlet nghiệp vụ hoặc JSP. Khi client yêu cầu một tệp CSS, JavaScript, ảnh, font hay tài liệu nằm trong vùng tài nguyên công khai của ứng dụng, Tomcat thường giao request cho **DefaultServlet**. Thành phần này xác định tài nguyên web, đọc nội dung và tạo HTTP response phù hợp, bao gồm thông tin kiểu nội dung, điều kiện cache, xử lý `HEAD` và đôi khi cả yêu cầu tải một phần tệp.

Hiểu DefaultServlet giúp giải thích vì sao `/assets/app.css` trả `404`, vì sao JSP chạy nhưng ảnh không tải, tại sao một mapping `/*` chặn mất tài nguyên tĩnh, hoặc vì sao browser vẫn hiển thị phiên bản JavaScript cũ sau khi triển khai WAR mới. Bài này tập trung vào đường đi của tài nguyên tĩnh từ URL đến WAR/JAR, các quy tắc ánh xạ Servlet, cấu hình an toàn và phương pháp kiểm tra trong production.

## 1. DefaultServlet là gì?

Trong Tomcat, `org.apache.catalina.servlets.DefaultServlet` là Servlet mặc định dùng để phục vụ các tài nguyên web không được một Servlet mapping cụ thể hơn xử lý. Trong cấu hình chuẩn, Tomcat khai báo Servlet tên `default` và ánh xạ nó với URL pattern `/` thông qua cấu hình `conf/web.xml` dùng chung cho các ứng dụng.

DefaultServlet không phải là Servlet mang nghiệp vụ của ứng dụng. Nó chủ yếu thực hiện những việc sau:

- Tìm tài nguyên tương ứng với URL bên trong **web resource root** của Context.
- Đọc và trả nội dung tệp được phép công khai như HTML, CSS, JavaScript, ảnh, font hoặc tài liệu tải xuống.
- Trả `404` khi không có tài nguyên hợp lệ tương ứng; xử lý yêu cầu thư mục và welcome file theo cấu hình.
- Đáp ứng các ngữ nghĩa HTTP hữu ích cho tài nguyên tĩnh như `GET`, `HEAD`, `ETag`, `Last-Modified`, conditional requests và byte ranges khi áp dụng được.
- Phối hợp với Connector và hệ thống resource của Tomcat để tối ưu truyền tệp và cache tài nguyên nội bộ.

**DefaultServlet không đồng nghĩa với JspServlet.** JSP được Tomcat/Jasper biên dịch thành Servlet và thường được xử lý bởi ánh xạ dạng `*.jsp`; DefaultServlet không có nhiệm vụ biên dịch JSP. Tương tự, nếu một framework đăng ký DispatcherServlet hoặc một Servlet tùy chỉnh bao phủ đường dẫn, request có thể không đến DefaultServlet.

## 2. Đường đi của một yêu cầu tài nguyên tĩnh

Giả sử triển khai `shop.war` thành Context `/shop`, trong đó có `assets/css/app.css`. Client gửi:

```http
GET /shop/assets/css/app.css HTTP/1.1
Host: shop.example.com
Accept: text/css,*/*
```

Luồng xử lý khái quát:

```mermaid
flowchart TD
    C[Browser / reverse proxy] --> CN[Tomcat HTTP Connector]
    CN --> H[Mapper chọn Host]
    H --> CT[Mapper chọn Context /shop]
    CT --> SM{Có Servlet mapping cụ thể hơn?}
    SM -->|Có| APP[Servlet ứng dụng / JSP / framework]
    SM -->|Không| DS[DefaultServlet mapping /]
    DS --> RES[WebResourceRoot tìm /assets/css/app.css]
    RES --> FOUND{Tìm được tài nguyên công khai?}
    FOUND -->|Có| HTTP[Kiểm tra HTTP condition, range và tạo response]
    FOUND -->|Không| ERR[404 hoặc lỗi thích hợp]
    HTTP --> C
    ERR --> C
```

Các bước cần phân biệt:

1. Connector nhận và phân tích HTTP request.
2. Mapper chọn virtual Host và Context phù hợp. Phần `/shop` là context path của ứng dụng.
3. Mapper so khớp đường dẫn còn lại `/assets/css/app.css` với các servlet mapping trong Context.
4. Nếu không có mapping exact, path-prefix hoặc extension phù hợp hơn, mapping mặc định `/` dẫn đến DefaultServlet.
5. DefaultServlet tra cứu tài nguyên theo đường dẫn trong vùng tài nguyên của ứng dụng, kiểm tra các điều kiện HTTP rồi trả response.

Query string không được dùng để chọn tệp vật lý. Ví dụ `/shop/assets/css/app.css?v=2026-11` vẫn tham chiếu tài nguyên `/assets/css/app.css`; `v` là tham số phía URL, có thể ảnh hưởng cache key của browser/CDN nhưng không biến thành tên tệp mới trên đĩa.

## 3. Vị trí tài nguyên trong WAR

Một WAR thông thường có thể được xây dựng từ cấu trúc sau:

```text
src/main/webapp/
├── index.html
├── assets/
│   ├── css/
│   │   └── app.css
│   ├── js/
│   │   └── app.4f82c1.js
│   ├── img/
│   │   └── logo.svg
│   └── fonts/
│       └── site.woff2
└── WEB-INF/
    ├── web.xml
    ├── classes/
    ├── lib/
    │   └── ui-components.jar
    └── views/
        └── checkout.jsp
```

Nếu WAR được triển khai ở Context `/shop`, các địa chỉ công khai thường là:

| Tài nguyên trong webapp | URL client yêu cầu | Hành vi mong đợi |
|---|---|---|
| `/index.html` | `/shop/index.html` | DefaultServlet có thể trả HTML |
| `/assets/css/app.css` | `/shop/assets/css/app.css` | DefaultServlet trả CSS |
| `/assets/js/app.4f82c1.js` | `/shop/assets/js/app.4f82c1.js` | DefaultServlet trả JavaScript |
| `/assets/img/logo.svg` | `/shop/assets/img/logo.svg` | DefaultServlet trả ảnh SVG |
| `/WEB-INF/views/checkout.jsp` | `/shop/WEB-INF/views/checkout.jsp` | Không được phục vụ trực tiếp từ URL client |
| `/WEB-INF/lib/ui-components.jar` | `/shop/WEB-INF/lib/ui-components.jar` | Không được tải trực tiếp từ URL client |

Các thư mục `WEB-INF` và `META-INF` ở web application root có quy tắc bảo vệ của Servlet container; chúng không phải thư mục tải xuống công khai. JSP đặt dưới `WEB-INF/views` có thể được ứng dụng sử dụng thông qua dispatch nội bộ phù hợp, nhưng browser không được truy cập trực tiếp vào JSP đó qua HTTP URL.

**Đừng đặt mật khẩu, file `.env`, private key, backup database hoặc cấu hình nội bộ trong vùng tài nguyên công khai**, kể cả khi đặt tên file khó đoán. Cần bảo vệ dữ liệu bằng vị trí lưu trữ và kiểm soát quyền, không dựa vào việc URL chưa được ai biết.

### 3.1. Tài nguyên nằm trong JAR của ứng dụng

Servlet specification hỗ trợ tài nguyên tĩnh được đóng gói dưới `META-INF/resources` trong các JAR thuộc `WEB-INF/lib`. Ví dụ:

```text
WEB-INF/lib/ui-components.jar
└── META-INF/
    └── resources/
        └── ui/
            ├── components.css
            └── icons.svg
```

Các tài nguyên tương ứng có thể được truy cập theo đường dẫn web `/ui/components.css` hoặc `/ui/icons.svg` khi chúng được container đưa vào resource set của web application và không bị một tài nguyên ưu tiên cao hơn che khuất. Đây là cách thư viện UI đóng gói asset dùng chung mà không cần copy thủ công từng file vào thư mục public của WAR.

Ví dụ đó **không có nghĩa client được phép duyệt toàn bộ nội dung JAR** hay truy cập trực tiếp `WEB-INF/lib/ui-components.jar`. Chỉ các resource theo vị trí và quy tắc Servlet web resource được công khai; thứ tự ưu tiên có thể phụ thuộc các resource set được cấu hình và những tài nguyên trùng tên.

### 3.2. Document base và WebResourceRoot

Context của Tomcat có `docBase`, trỏ tới thư mục web application đã bung hoặc WAR tương ứng. Tomcat sử dụng hệ thống `WebResourceRoot` (thường là `StandardRoot`) để trình bày tài nguyên của Context. Nó có thể kết hợp tài nguyên chính, tài nguyên trong JAR và các resource set được cấu hình bổ sung.

Vì vậy, **URL không phải đường dẫn tuyệt đối của hệ điều hành**. Không lấy chuỗi URL rồi tự ghép với `$CATALINA_HOME` để xác định file, đặc biệt khi ứng dụng chạy từ WAR chưa bung, có resource set bên ngoài hoặc triển khai trên nhiều instance với `CATALINA_BASE` khác nhau.

## 4. Servlet mapping quyết định ai phục vụ file

Quy tắc ưu tiên URL pattern trong Servlet container thường theo trình tự:

1. **Exact mapping:** ví dụ `/assets/manifest.json`.
2. **Longest path-prefix mapping:** ví dụ `/assets/*`, `/api/*` hoặc `/*`; prefix phù hợp dài nhất được chọn.
3. **Extension mapping:** ví dụ `*.jsp` hoặc `*.do`.
4. **Default mapping:** pattern `/`, thường thuộc DefaultServlet nếu không bị thay thế.

| Request trong Context `/shop` | Mapping có thể khớp | Servlet được chọn |
|---|---|---|
| `/shop/assets/app.css` | Chỉ mapping `/` | DefaultServlet |
| `/shop/report.jsp` | `*.jsp` và `/` | JspServlet (extension mapping) |
| `/shop/api/orders` | `/api/*` và `/` | Servlet cho API |
| `/shop/assets/app.css` | `/assets/*` và `/` | Servlet ánh xạ `/assets/*` |
| `/shop/assets/app.css` | `/*` và `/` | Servlet ánh xạ `/*`, không phải DefaultServlet |

**Phân biệt `/` với `/*`:** `/` là default mapping dùng khi không có mapping cụ thể hơn; `/*` là path-prefix mapping rộng và thường được ưu tiên trước extension mapping như `*.jsp`. Vì vậy, đăng ký một Servlet tại `/*` có thể vô tình chặn cả CSS, JS, hình ảnh và JSP, trong khi đăng ký ở `/` có semantics khác.

### 4.1. Khi framework chiếm default mapping

Một số ứng dụng Spring MVC đăng ký `DispatcherServlet` với mapping `/`. Khi đó request chưa khớp Servlet khác sẽ đến DispatcherServlet của framework, không tự động đi vào DefaultServlet của Tomcat. Framework cần có resource handler hoặc cơ chế chuyển request tài nguyên tĩnh cho default servlet phù hợp.

Ví dụ Java config Spring MVC (minh họa riêng cho framework):

```java
@Configuration
@EnableWebMvc
public class WebMvcConfig implements WebMvcConfigurer {
    @Override
    public void addResourceHandlers(ResourceHandlerRegistry registry) {
        registry.addResourceHandler("/assets/**")
                .addResourceLocations("/assets/");
    }
}
```

Cấu hình trên yêu cầu Spring MVC phục vụ asset từ resource location đã khai báo. Đó là logic resource handler của **Spring**, không phải bằng chứng Tomcat DefaultServlet được gọi. Với cấu hình khác, framework có thể dùng named dispatcher để chuyển tiếp tới Servlet tên `default`; cần xem framework đang cấu hình theo cách nào.

Khi asset trả `404`, hãy xác định request thực sự đã đến Servlet nào trước khi kết luận DefaultServlet không tìm thấy file.

## 5. Cấu hình DefaultServlet trong Tomcat

Tomcat chuẩn khai báo DefaultServlet trong `conf/web.xml`. Cấu hình dùng chung này cung cấp default servlet và các mapping phổ biến cho webapp. Có thể cấu hình hành vi ở cấp application `WEB-INF/web.xml` nếu cần, nhưng phải hiểu rằng việc khai báo/ghi đè mapping có thể ảnh hưởng những Servlet khác.

Ví dụ khai báo minh họa trong `WEB-INF/web.xml` của một ứng dụng:

```xml
<servlet>
    <servlet-name>default</servlet-name>
    <servlet-class>org.apache.catalina.servlets.DefaultServlet</servlet-class>
    <init-param>
        <param-name>listings</param-name>
        <param-value>false</param-value>
    </init-param>
    <init-param>
        <param-name>readonly</param-name>
        <param-value>true</param-value>
    </init-param>
    <load-on-startup>1</load-on-startup>
</servlet>

<servlet-mapping>
    <servlet-name>default</servlet-name>
    <url-pattern>/</url-pattern>
</servlet-mapping>
```

Ở đây, `listings=false` ngăn tạo danh sách thư mục tự động, còn `readonly=true` ngăn các thao tác ghi tệp qua DefaultServlet. Đây là lựa chọn phù hợp cho phần lớn ứng dụng public; đừng bật ghi file từ HTTP nếu không có nhu cầu và cơ chế bảo vệ đã được kiểm chứng.

Một số tham số DefaultServlet thường được nhắc tới:

| Tham số | Ý nghĩa | Lưu ý vận hành |
|---|---|---|
| `listings` | Cho phép/không cho phép hiển thị danh sách thư mục | Nên để `false` trừ khi có yêu cầu rất cụ thể |
| `readonly` | Cho phép hay ngăn thay đổi tài nguyên bằng các HTTP method ghi | Nên giữ `true` với asset web |
| `sendfileSize` | Ngưỡng kích thước để dùng sendfile khi endpoint hỗ trợ | Có thể tối ưu file lớn, phụ thuộc Connector và môi trường |
| `useAcceptRanges` | Hỗ trợ byte range theo khả năng của phiên bản Tomcat | Hữu ích cho download/seek, cần kiểm tra response thật |
| `precompressed` | Cho phép tìm và dùng biến thể đã nén sẵn khi được hỗ trợ | Cần cấu hình, artifact nén và `Accept-Encoding` nhất quán |

Tập tham số, giá trị mặc định và chi tiết hiệu lực thay đổi theo phiên bản Tomcat. Không copy nguyên cấu hình tối ưu từ Tomcat 9 sang Tomcat 10/11 mà không đối chiếu tài liệu của phiên bản triển khai. Nếu sửa cấu hình dùng chung, hãy đánh giá tác động tới **mọi ứng dụng** trong instance; nếu thay cấu hình một webapp, xác minh cấu hình đó có được áp dụng đúng khi redeploy.

### 5.1. Chú ý khi thay đổi mapping `/`

Nếu một Servlet khác được đăng ký với mapping `/`, Servlet đó sẽ thay thế vai trò default mapping cho web application; DefaultServlet không còn tự động nhận các request chưa khớp mapping khác. Để khắc phục lỗi asset, cần sửa đúng routing hoặc cấu hình resource serving của framework, chứ không nên thêm nhiều khai báo trùng mapping với hy vọng container tự chọn đúng.

## 6. Welcome file và yêu cầu thư mục

Khi browser yêu cầu context root hoặc một thư mục, Servlet container có cơ chế welcome file để tìm tài nguyên mặc định phù hợp, chẳng hạn `index.html`, `index.htm` hoặc `index.jsp`.

Ví dụ `web.xml`:

```xml
<welcome-file-list>
    <welcome-file>index.html</welcome-file>
    <welcome-file>index.jsp</welcome-file>
</welcome-file-list>
```

Giả sử `/shop/index.html` tồn tại, request tới `/shop/` có thể được xử lý thông qua welcome-file resolution và trả tài nguyên HTML đó. Nếu chỉ có `index.jsp`, request có thể được chuyển theo mapping dành cho JSP thay vì đưa file JSP thô vào DefaultServlet.

Nếu không có welcome file hợp lệ, container sẽ xử lý yêu cầu thư mục theo quy tắc của DefaultServlet. Với `listings=false`, không nên trông đợi việc duyệt nội dung thư mục tự động. Chi tiết status cho một URL thư mục không có welcome file có thể phụ thuộc cấu hình và phiên bản; hãy thử bằng `curl` thay vì giả định luôn có trang danh mục.

Một URL thư mục thiếu dấu `/` cuối có thể được container chuẩn hóa/redirect đến URL dạng thư mục nếu cần bảo đảm relative URL hoạt động đúng. Khi xây dựng link asset, nên dùng URL tuyệt đối theo context hoặc cơ chế URL rewriting của framework để tránh sai đường dẫn tương đối.

## 7. DefaultServlet trả những HTTP response nào?

DefaultServlet không chỉ đọc file rồi trả toàn bộ body. Nó cần đáp ứng nhiều ngữ nghĩa HTTP để browser, CDN và client tải tệp hiệu quả.

### 7.1. GET và HEAD

- `GET /shop/assets/css/app.css`: trả body của tài nguyên nếu file tồn tại và request hợp lệ.
- `HEAD /shop/assets/css/app.css`: thường trả các header mô tả nội dung tương ứng mà **không** gửi body.
- Nếu file không tồn tại hoặc đường dẫn không được công khai, container trả mã lỗi thích hợp; đừng giả định mọi lỗi tài nguyên tĩnh đều là `500`.

Ví dụ:

```bash
curl -i https://shop.example.com/shop/assets/css/app.css
curl -I https://shop.example.com/shop/assets/css/app.css
```

Trong response thành công có thể thấy `Content-Type`, `Content-Length`, `Last-Modified`, `ETag`, `Accept-Ranges` hoặc các header khác tùy phiên bản, Connector, reverse proxy và cách resource được phục vụ.

### 7.2. MIME type

Browser cần biết nội dung là CSS, JavaScript, ảnh hay font. Tomcat xác định MIME type theo cấu hình MIME mapping và phần mở rộng tài nguyên.

| Tệp | MIME type thường dùng |
|---|---|
| `.css` | `text/css` |
| `.js` | `text/javascript` |
| `.svg` | `image/svg+xml` |
| `.png` | `image/png` |
| `.webp` | `image/webp` |
| `.woff2` | `font/woff2` |

Khi dùng một định dạng ít phổ biến, có thể bổ sung mapping trong `WEB-INF/web.xml`:

```xml
<mime-mapping>
    <extension>webp</extension>
    <mime-type>image/webp</mime-type>
</mime-mapping>
```

Nếu browser báo stylesheet có MIME type không hợp lệ, cần kiểm tra cả response status và body. Một URL CSS thực tế bị redirect tới trang đăng nhập hoặc trả HTML `404` có thể khiến browser thông báo lỗi MIME, dù file CSS trên đĩa hoàn toàn bình thường.

### 7.3. Conditional requests: ETag và Last-Modified

Sau lần tải đầu, client có thể gửi thông tin xác thực cache để hỏi file có thay đổi hay chưa:

```http
GET /shop/assets/js/app.4f82c1.js HTTP/1.1
Host: shop.example.com
If-None-Match: "etag-copied-from-previous-response"
```

Nếu validator còn phù hợp, server có thể trả `304 Not Modified` mà không gửi lại body. `If-Modified-Since` hoạt động tương tự với thời gian sửa đổi tài nguyên. Header `ETag` thực tế có thể khác ví dụ; client cần gửi lại nguyên giá trị do server cấp, bao gồm dấu nháy hoặc tiền tố weak validator nếu có.

```bash
curl -I https://shop.example.com/shop/assets/js/app.4f82c1.js

# Thay ETag dưới đây bằng giá trị ETag thật nhận từ response trước.
curl -i -H 'If-None-Match: "actual-etag-from-server"' \
  https://shop.example.com/shop/assets/js/app.4f82c1.js
```

`304` không có nghĩa file rỗng hay Tomcat đọc file lỗi; nó thường biểu thị client đã có bản cache phù hợp. Khi kiểm tra lỗi cache, so sánh request headers, response headers và phiên bản asset chứ không chỉ nhìn mã trạng thái.

### 7.4. Byte ranges và tải một phần tệp

Đối với tài nguyên thích hợp, client có thể yêu cầu một đoạn nội dung:

```http
GET /shop/assets/video/demo.mp4 HTTP/1.1
Host: shop.example.com
Range: bytes=0-999
```

Nếu server chấp nhận range và tài nguyên đủ lớn, response có thể là `206 Partial Content` cùng `Content-Range` và phần body tương ứng. Range không hợp lệ hoặc vượt kích thước tài nguyên có thể dẫn đến `416 Range Not Satisfiable`. Khi server không hỗ trợ hoặc không áp dụng range, nó có thể trả toàn bộ nội dung thay vì một đoạn.

```bash
curl -sS -D - -H 'Range: bytes=0-999' \
  https://shop.example.com/shop/assets/video/demo.mp4 \
  -o /dev/null
```

Lệnh trên in response headers nhờ `-D -` và bỏ phần body bằng `-o /dev/null`. Nếu muốn lưu cả đoạn dữ liệu đã tải để kiểm tra, thay `/dev/null` bằng tên file như `partial.bin` trong thư mục kiểm tra.

## 8. Cache của browser/CDN khác cache tài nguyên nội bộ Tomcat

Có ít nhất ba lớp cache dễ bị nhầm:

| Lớp cache | Lưu gì? | Điều khiển/quan sát ở đâu? |
|---|---|---|
| Web resource cache của Tomcat | Metadata và nội dung tài nguyên đã tra cứu nội bộ khi phù hợp | Cấu hình `Resources`, các chỉ số/log resource của Tomcat |
| Browser HTTP cache | Response đã tải ở trình duyệt | `Cache-Control`, `ETag`, `Last-Modified`, browser DevTools |
| Reverse proxy/CDN cache | Response HTTP ở tầng trung gian | Quy tắc CDN/proxy, response header, cache key, purge policy |

Tăng cache tài nguyên nội bộ Tomcat không tự động đặt `Cache-Control: public, max-age=...` cho browser. Ngược lại, CDN có thể tiếp tục phục vụ một bản JavaScript cũ dù WAR mới đã được deploy và Tomcat resource cache đã thay đổi.

### 8.1. Cache busting bằng tên file có hash

Một chiến lược phát hành frontend phổ biến là đổi tên asset theo hash nội dung:

```text
assets/js/app.4f82c1.js
assets/js/app.91d0ae.js
assets/css/site.2d19a7.css
```

HTML mới tham chiếu tên mới, nhờ đó asset cũ và mới có thể cùng tồn tại trong giai đoạn rollout. Với nội dung bất biến theo hash, reverse proxy/CDN có thể cấu hình cache dài theo chính sách phù hợp. HTML entrypoint hoặc asset có tên cố định nên có chính sách kiểm tra lại cache ngắn hơn để browser phát hiện bản mới.

Không gắn cache dài cho nội dung thay đổi theo user, response có token hoặc file cần thu hồi nhanh. Nếu CDN đang cache nhầm trang HTML hoặc trang lỗi, cần kiểm tra status, Content-Type và cache policy trước khi nghi ngờ DefaultServlet.

### 8.2. Các tình huống nhiều phiên bản cùng tồn tại

Trong rolling deployment, phiên bản HTML mới có thể được phục vụ từ node A trong khi request asset tiếp theo được load balancer đưa tới node B còn chạy WAR cũ. Nếu WAR cũ không có file hash mới, browser có thể nhận `404` dù bản phát hành mới đúng.

Hướng xử lý gồm:

- Phát hành asset lên shared static origin/CDN trước khi đổi HTML tham chiếu chúng.
- Giữ asset của các phiên bản gần đây trong giai đoạn mixed-version nếu thiết kế cho phép.
- Dùng routing hoặc rollout plan bảo đảm HTML và asset tương thích trong suốt quá trình phát hành.
- Không xóa asset cũ ngay khi còn người dùng đang mở trang tham chiếu phiên bản đó.

## 9. Hiệu năng: sendfile, compression và phân phối qua CDN

### 9.1. Sendfile

Khi Connector hỗ trợ, Tomcat có thể dùng cơ chế sendfile của hệ điều hành để truyền tệp lớn hiệu quả hơn, giảm một số bước copy dữ liệu qua user-space. DefaultServlet có tham số liên quan như `sendfileSize`, và Connector có cấu hình sendfile tùy implementation.

Sendfile không phải lúc nào cũng khả dụng: loại Connector, TLS termination, bộ lọc response, resource không phải file vật lý thông thường và cơ chế nén có thể ảnh hưởng đường truyền thực tế. Không coi việc bật sendfile là bảo đảm tối ưu mọi file. Nên đo CPU, throughput, latency và bytes sent trước/sau thay đổi.

### 9.2. Nén response

Connector có thể hỗ trợ HTTP compression cho MIME type đủ điều kiện, ví dụ CSS và JavaScript, dựa trên `Accept-Encoding`, kích thước và cấu hình. Một số phiên bản Tomcat cũng hỗ trợ tài nguyên đã nén sẵn, ví dụ biến thể `.gz` hoặc `.br`, qua cấu hình DefaultServlet thích hợp.

Điều cần kiểm tra là **response thực tế**:

```bash
curl -I -H 'Accept-Encoding: gzip' \
  https://shop.example.com/shop/assets/js/app.4f82c1.js
```

Nếu server/proxy nén response, có thể thấy `Content-Encoding: gzip`. Không bật nén tùy tiện với dữ liệu bí mật lẫn dữ liệu do đối thủ kiểm soát trong cùng response; cần xem xét rủi ro side channel với những trường hợp nhạy cảm. Bảo đảm proxy/CDN phân biệt biến thể response theo `Accept-Encoding` khi cần.

### 9.3. Khi nào nên để CDN hoặc reverse proxy phục vụ tĩnh?

Tomcat có thể phục vụ tài nguyên tĩnh đúng chuẩn, rất phù hợp cho triển khai đơn giản, trang quản trị nội bộ hoặc asset gắn chặt với WAR. Với hệ thống công khai lưu lượng lớn, chuyển các asset public, bất biến sang CDN hoặc static origin riêng thường có lợi về latency, cache, giảm băng thông và tải cho JVM.

Quyết định cần dựa trên đo lường: số request tài nguyên tĩnh, tỷ lệ cache hit, kích thước file, địa lý người dùng, yêu cầu xác thực và quy trình invalidation. Không phải mọi file có đuôi `.jpg` đều nên public hoặc được cache chung cho mọi người dùng.

## 10. Bảo mật tài nguyên tĩnh

### 10.1. Nguyên tắc giữ vùng public nhỏ nhất

- Chỉ đóng gói nội dung cần public dưới vị trí có thể phục vụ trực tiếp.
- Giữ config nội bộ và class/JAR bên trong `WEB-INF`, secret ở hệ thống quản lý secret hoặc đường dẫn bên ngoài web root.
- Không đưa file backup như `database.sql`, `app.properties.bak`, `.git` hoặc file debug vào WAR public.
- Không bật directory listing cho ứng dụng public nếu không có nhu cầu rất cụ thể.
- Giữ `readonly=true` với DefaultServlet; việc cho phép PUT/DELETE đòi hỏi thiết kế xác thực, phân quyền, kiểm soát path và audit riêng.
- Không cho phép tải file người dùng upload trực tiếp từ vùng chạy mã ứng dụng nếu upload chưa được kiểm tra và xử lý an toàn.

### 10.2. Đường dẫn đặc biệt và canonicalization

Request có thể chứa ký tự percent-encoded, dấu `..`, slash hoặc backslash. Tomcat và reverse proxy có thể có chính sách chuẩn hóa/từ chối đường dẫn khác nhau tùy phiên bản. Không tự ghép `request.getPathInfo()` với đường dẫn file rồi đọc file không qua resource security của container.

Đừng tắt các cơ chế từ chối đường dẫn mơ hồ chỉ để làm một URL cũ hoạt động. Khi proxy rewrite path, cần kiểm tra chính sách của proxy và Connector thống nhất để không tạo đường vượt qua kiểm soát truy cập.

### 10.3. Kiểu nội dung và browser security

Kiểm tra MIME type và các header bảo vệ phù hợp cho nội dung phục vụ công khai. Ví dụ `X-Content-Type-Options: nosniff` giúp hạn chế browser đoán kiểu nội dung sai; Content Security Policy có thể giảm rủi ro thực thi script không mong muốn trong ứng dụng. Các header này thường được cấu hình qua Filter, proxy hoặc security layer khác, không nên giả định DefaultServlet luôn tự đặt chúng.

SVG và HTML là nội dung có khả năng tương tác/script trong các tình huống nhất định; đừng coi mọi định dạng ảnh hoặc text là an toàn chỉ vì được phục vụ như file tĩnh. Với file do người dùng upload, nên tách domain hoặc origin, đặt content-disposition và kiểm soát kiểu file theo mô hình bảo mật của hệ thống.

## 11. Thực hành kiểm tra tài nguyên tĩnh

Giả sử deploy `shop.war` ở `/shop` và có file `/assets/css/app.css`. Các bước tối thiểu:

### 11.1. Kiểm tra đúng URL và Context

```bash
# Kiểm tra HTTP status, Content-Type và phần header khác.
curl -i https://shop.example.com/shop/assets/css/app.css

# HEAD: kiểm tra metadata mà không tải body.
curl -I https://shop.example.com/shop/assets/css/app.css

# URL sai: kỳ vọng lỗi chứ không phải âm thầm trả HTML thành công.
curl -i https://shop.example.com/shop/assets/missing.css
```

Nếu `/shop/assets/css/app.css` thành công nhưng `/assets/css/app.css` trả `404`, cần kiểm tra context path. Nếu response CSS chứa trang HTML, cần kiểm tra redirect của proxy, xác thực, framework routing và mapping Servlet.

### 11.2. Kiểm tra conditional request và range

```bash
# Xem validator thật từ server.
curl -sS -D - -o /dev/null \
  https://shop.example.com/shop/assets/js/app.4f82c1.js

# Thay giá trị bằng ETag trả về từ lệnh trên.
curl -sS -D - -o /dev/null \
  -H 'If-None-Match: "actual-etag-from-server"' \
  https://shop.example.com/shop/assets/js/app.4f82c1.js

# Byte range nếu tài nguyên và endpoint hỗ trợ.
curl -sS -D - -o /dev/null \
  -H 'Range: bytes=0-99' \
  https://shop.example.com/shop/assets/video/demo.mp4
```

Kết quả có thể lần lượt là `200`, `304` và `206` khi server áp dụng điều kiện tương ứng. Nếu response đi qua CDN/proxy, header có thể do lớp trung gian quyết định; hãy thử cả đường public và đường tới backend được phép kiểm tra.

### 11.3. Kiểm tra nội dung artifact thực tế

```bash
# Liệt kê entry công khai và nội bộ trong WAR.
jar tf shop.war | grep -E '^(assets/|WEB-INF/|META-INF/)'

# Xác nhận đúng file có trong WAR.
jar tf shop.war | grep '^assets/css/app.css$'
```

Nếu file có mặt trong mã nguồn frontend nhưng không có trong WAR, hãy kiểm tra bước build/copy asset và cấu hình packaging. Nếu WAR có file nhưng URL trả `404`, hãy kiểm tra Context đã deploy đúng artifact chưa, mapping nào xử lý URL, resource set và trạng thái deploy của instance nhận request.

## 12. Các lỗi thường gặp trong production

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra trước |
|---|---|---|
| Mọi asset đều `404` nhưng API hoạt động | Sai context path, Servlet/framework đã thay mapping `/`, WAR không đóng gói asset | Xác nhận Context, servlet mapping và nội dung WAR |
| Chỉ asset từ một JAR không tải được | Tài nguyên không nằm đúng `META-INF/resources`, JAR không ở `WEB-INF/lib` hoặc bị che khuất | Kiểm tra cấu trúc JAR, resource root và tài nguyên trùng path |
| CSS bị báo sai MIME type | URL trả HTML lỗi/redirect hoặc thiếu MIME mapping | Xem status, `Content-Type`, body và redirect chain |
| JSP được tải thay vì xử lý | Mapping JSP bị chặn hoặc cấu hình JSP servlet sai | Xem `*.jsp`, mapping `/*` và cấu hình Jasper |
| URL thư mục hiện danh sách file | `listings` được bật | Kiểm tra DefaultServlet init-param và cấu hình chung |
| Browser vẫn dùng JS cũ sau deploy | HTTP cache, CDN cache hoặc HTML tham chiếu asset cũ | Xem `Cache-Control`, ETag, HTML, cache key và asset hash |
| Asset mới `404` ngẫu nhiên giữa các node | Rolling deploy có node vẫn dùng WAR cũ | Đối chiếu build ID/asset inventory của từng node |
| `GET` thành công nhưng `HEAD` hoặc `Range` bất thường | Proxy/Filter/resource handler can thiệp hoặc endpoint có quy tắc riêng | Thử trực tiếp backend, xem request/response headers |
| File static tải chậm, CPU cao | Compression không phù hợp, thiếu cache hit hoặc quá nhiều traffic tĩnh | Đo request rate, cache hit, bytes, CPU và sendfile |
| Request tĩnh bị chặn trước khi vào DefaultServlet | Security Filter, authentication hoặc Servlet mapping khác | Kiểm tra Filter chain và Servlet được chọn |
| File tồn tại nhưng server từ chối truy cập | Đường dẫn thuộc vùng bảo vệ hoặc bị từ chối theo quy tắc security | Kiểm tra `WEB-INF`, `META-INF`, URL normalization và quyền |

Trong log và metrics, nên phân loại các request `/assets/*` riêng với request nghiệp vụ; theo dõi tỉ lệ 404 asset, Content-Type lỗi, response bytes và cache hit của proxy/CDN. Một lượng lớn `404` cho file hash cũ sau deploy có thể là lỗi tương thích giữa HTML và asset trong rollout, không phải Tomcat tự mất file ngẫu nhiên.

## 13. Checklist vận hành DefaultServlet

- [ ] Đã xác nhận Context path và đường dẫn asset trong WAR đang chạy.
- [ ] Đã phân biệt Servlet mapping `/`, `/*`, `*.jsp` và các mapping của framework.
- [ ] DefaultServlet hoặc resource handler phù hợp đang thực sự nhận request tĩnh.
- [ ] Tài nguyên công khai nằm trong web root hoặc `META-INF/resources` hợp lệ của JAR; secret nằm ngoài vùng public.
- [ ] `listings=false` và `readonly=true` trừ trường hợp được phê duyệt đặc biệt.
- [ ] MIME type đúng cho CSS, JS, SVG, ảnh và font.
- [ ] `GET`/`HEAD` hoạt động, conditional request và byte range được kiểm tra khi nghiệp vụ cần.
- [ ] Có chính sách browser/CDN cache tách biệt với Tomcat resource cache.
- [ ] Asset có hash và rollout hỗ trợ giai đoạn nhiều phiên bản nếu hệ thống deploy rolling.
- [ ] Đã kiểm tra nén, sendfile và CDN bằng số liệu thực tế, không theo giả định.
- [ ] Proxy và Tomcat thống nhất chính sách đường dẫn, bảo mật và response header.
- [ ] Đã smoke test các asset trọng yếu sau mỗi lần deploy và theo dõi 404 theo version/node.

## Kết luận

DefaultServlet là thành phần phục vụ tài nguyên tĩnh mặc định của Tomcat khi request không được một Servlet mapping cụ thể hơn nhận. Nó tra cứu tài nguyên công khai trong web resource root của Context, xử lý các ngữ nghĩa HTTP như `GET`, `HEAD`, conditional requests và byte ranges, rồi trả response phù hợp. Để vận hành ổn định, cần hiểu rõ vị trí asset trong WAR/JAR, thứ tự ưu tiên Servlet mapping, sự khác biệt giữa DefaultServlet và JspServlet/framework resource handler, cũng như chính sách cache, MIME type và bảo mật. Khi asset lỗi, hãy kiểm tra tuần tự **URL và Context → Servlet mapping → resource có thực trong artifact → HTTP headers/proxy → trạng thái deployment**, thay vì chỉ tăng cache hoặc restart Tomcat.
