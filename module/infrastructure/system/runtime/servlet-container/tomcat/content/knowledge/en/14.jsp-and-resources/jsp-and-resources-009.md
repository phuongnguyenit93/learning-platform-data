# WebResourceRoot và nguồn tài nguyên của ứng dụng

Một ứng dụng Java web trên Apache Tomcat không nhất thiết chỉ đọc tài nguyên từ thư mục WAR đã giải nén. Trang HTML, JSP, ảnh, CSS, JavaScript, file cấu hình trong `WEB-INF`, class Java, JAR và tài nguyên được đóng gói trong thư viện đều có thể đóng góp vào không gian tài nguyên của ứng dụng. Tomcat còn cho phép gắn thêm thư mục hoặc archive ngoài WAR, hoặc ưu tiên tài nguyên ngoài để thay thế tài nguyên trong gói triển khai.

Để thống nhất cách tìm và quản lý các nguồn đó, Tomcat dùng giao diện nội bộ **`org.apache.catalina.WebResourceRoot`**. Implementation thường gặp là **`org.apache.catalina.webresources.StandardRoot`**, quản lý nhiều `WebResourceSet` và trình bày chúng như một cây đường dẫn của một web application. Khi ứng dụng gọi `ServletContext.getResource()`, JSP engine nạp JSP, DefaultServlet tìm file tĩnh hoặc webapp classloader cần tìm class/resource, các đường tra cứu có thể sử dụng hạ tầng WebResourceRoot tương ứng.

Chủ đề này thuộc chương **JSP và tài nguyên** của module `RUNTIME_SERVLET_CONTAINER_TOMCAT`: học kiến trúc và vận hành Tomcat như servlet container cho ứng dụng web Java, từ triển khai WAR và classloader đến cấu hình, giám sát, hiệu năng và xử lý sự cố production. Sau bài học, người đọc cần phân biệt chính xác nguồn tài nguyên và thứ tự ưu tiên, cấu hình mount an toàn, hiểu tài nguyên classpath khác tài nguyên web, và chẩn đoán trường hợp file “có trong JAR nhưng trả 404” hoặc “file vừa đổi nhưng Tomcat vẫn phục vụ bản cũ”.

## 1. Tài nguyên của web application nằm ở đâu?

Giả sử ứng dụng `orders.war` được triển khai với context path `/orders`:

~~~text
orders.war
├── index.html
├── assets/
│   ├── app.css
│   ├── app.js
│   └── logo.svg
├── views/
│   └── catalog.jsp
├── META-INF/
│   ├── MANIFEST.MF
│   └── context.xml
└── WEB-INF/
    ├── web.xml
    ├── views/
    │   └── order-detail.jsp
    ├── classes/
    │   └── com/example/orders/
    │       ├── OrderServlet.class
    │       └── messages.properties
    └── lib/
        ├── orders-core.jar
        └── ui-kit.jar
            └── META-INF/
                └── resources/
                    └── widgets/
                        └── widgets.css
~~~

Mỗi vị trí phục vụ một mục đích khác nhau:

| Nơi chứa | Loại dữ liệu | Có thể truy cập trực tiếp qua URL HTTP? |
|---|---|---|
| Gốc WAR, ví dụ `/index.html` | Nội dung web công khai | Có, nếu mapping và security configuration cho phép |
| `/assets/app.css` | Tài nguyên tĩnh của ứng dụng | Thông thường có |
| `/views/catalog.jsp` | Nguồn JSP để JSP engine biên dịch/thi hành | Thường được dispatch qua JSP servlet |
| `/WEB-INF/views/order-detail.jsp` | JSP dành cho server-side dispatch | Không được truy cập trực tiếp qua URL; có thể forward từ Servlet |
| `/WEB-INF/classes/` | Class và resource trên webapp classpath | Không được truy cập trực tiếp qua URL |
| `/WEB-INF/lib/*.jar` | Thư viện và metadata Java | Không được tải trực tiếp như file JAR qua URL |
| `META-INF/resources/widgets/widgets.css` bên trong `ui-kit.jar` | Web resources công bố bởi thư viện | Có thể xuất hiện tại `/widgets/widgets.css` |
| `META-INF/context.xml` ở gốc WAR | Context descriptor của Tomcat | Không nên và không được công bố như tài nguyên HTTP thông thường |

Phải phân biệt **đường dẫn bên trong archive**, **đường dẫn web application** và **URL mà client gửi**. Với ứng dụng `/orders`, đường dẫn web `/assets/app.css` thường tương ứng URL `/orders/assets/app.css`. Context path không nằm trong tham số path tương đối ứng dụng mà `ServletContext.getResource()` mong đợi.

Để xem cấu trúc archive trước khi triển khai:

~~~bash
jar tf orders.war
~~~

Với JAR lồng bên trong WAR, cần giải nén riêng hoặc dùng công cụ đọc archive lồng để kiểm tra nội dung. Lệnh liệt kê WAR chỉ cho biết tên `WEB-INF/lib/ui-kit.jar`, chưa liệt kê các entry bên trong JAR đó.

## 2. WebResourceRoot giải quyết bài toán gì?

Thay vì buộc từng thành phần của Tomcat tự biết cách mở file từ một thư mục, WAR hoặc JAR, `WebResourceRoot` cung cấp một lớp trừu tượng thống nhất cho tài nguyên của **một Context**.

~~~mermaid
flowchart TD
    APP[ServletContext / DefaultServlet / JSP Engine]
    CL[Webapp classloader]
    APP --> ROOT[WebResourceRoot - StandardRoot]
    CL --> ROOT
    ROOT --> PRE[PreResources - external overrides]
    ROOT --> MAIN[MainResources - WAR or exploded directory]
    ROOT --> CLASS[ClassResources - classpath JAR views]
    ROOT --> JAR[JarResources - META-INF/resources]
    ROOT --> POST[PostResources - external fallbacks]
~~~

Sơ đồ đơn giản hóa luồng gọi của Tomcat, bởi các component không nhất thiết dùng cùng một phương thức lookup và classloader còn có quy tắc ủy quyền riêng. Điểm chung là một Context có thể sử dụng nhiều nguồn tài nguyên như một không gian web resources.

Các trách nhiệm chính:

1. **Tìm kiếm:** xác định resource tương ứng với một web application path, theo thứ tự nguồn.
2. **Hợp nhất:** cho phép một đường dẫn logic nhận tài nguyên từ WAR, thư mục ngoài hoặc archive.
3. **Liệt kê:** tạo danh sách file/thư mục ở một vị trí logic.
4. **Thông tin metadata:** trả kích thước, thời điểm sửa, URL, ETag, trạng thái file/directory và input stream.
5. **Caching:** tăng tốc tra cứu static resources theo cấu hình.
6. **Lifecycle:** khởi tạo, mở và giải phóng những resource set thuộc Context.
7. **An toàn đường dẫn:** kiểm tra resource path, symlink và các ranh giới của web application.

`WebResourceRoot` là API **nội bộ Tomcat**, khác với Servlet API chuẩn như `ServletContext`. Với code nghiệp vụ cần portable sang server khác, ưu tiên `ServletContext.getResourceAsStream()` hoặc classloader resource API. Chỉ dùng trực tiếp `org.apache.catalina.*` khi viết extension hoặc tích hợp phụ thuộc Tomcat và đã chủ động chấp nhận ràng buộc phiên bản.

### 2.1. WebResource khác java.io.File

Tomcat đại diện từng tài nguyên thông qua `org.apache.catalina.WebResource`. Đối tượng này có thể mô tả file nằm trong directory, entry bên trong WAR/JAR hoặc một resource ảo do các set tạo ra để trình bày đúng cấu trúc đường dẫn.

Một số thao tác nội bộ:

| WebResource API | Ý nghĩa |
|---|---|
| `exists()` | Resource có tồn tại không |
| `isFile()` / `isDirectory()` | Phân biệt file và directory |
| `getInputStream()` | Đọc nội dung, cần đóng stream |
| `getContentLength()` | Độ dài nội dung |
| `getLastModified()` | Thời điểm cập nhật |
| `getETag()` | Metadata hỗ trợ kiểm tra thay đổi |
| `getURL()` | URL nguồn nếu implementation cung cấp |
| `getWebappPath()` | Đường dẫn logic trong web application |
| `isVirtual()` | Resource ảo được dựng để bảo toàn cấu trúc cây |

Không giả định một `WebResource` luôn tương ứng với một file vật lý có thể truy cập bằng `File`. Một WAR chưa giải nén hoặc custom resource set không phải filesystem thông thường; `getRealPath()` ở Servlet API cũng có thể trả `null`.

## 3. StandardRoot và các nhóm WebResourceSet

Implementation mặc định `StandardRoot` quản lý các tập nguồn `WebResourceSet`. Với cấu hình thông dụng, MainResources đến từ `docBase` của Context; các nguồn khác có thể do cấu hình hoặc quá trình phát hiện JAR tạo ra.

| Nhóm | Nguồn điển hình | Mục đích |
|---|---|---|
| **PreResources** | `DirResourceSet` hoặc `FileResourceSet` ngoài WAR | Gắn và ưu tiên tài nguyên so với MainResources |
| **MainResources** | WAR hoặc thư mục giải nén được chỉ bởi `docBase` | Nguồn chính của ứng dụng |
| **ClassResources** | Dạng nhìn phục vụ classloader từ những JAR mapping vào classpath | Giúp tra cứu classpath resource thống nhất |
| **JarResources** | Nội dung `META-INF/resources` của JAR được phát hiện | Công bố static/web resources từ thư viện |
| **PostResources** | Directory, file hoặc JAR ngoài WAR | Bổ sung fallback khi các nguồn ưu tiên hơn không có resource |

Với Tomcat StandardRoot hiện đại, tài liệu cấu hình diễn tả thứ tự đầy đủ là:

~~~text
PreResources
    ↓
MainResources
    ↓
ClassResources
    ↓
JarResources
    ↓
PostResources
~~~

**Cần đọc đúng ngữ cảnh của ClassResources.** Đây là nhóm đặc biệt gắn với tìm kiếm classloader. Với đường dẫn web công khai, cách dễ hiểu là **Pre → Main → tài nguyên JAR → Post**; không nên suy ra rằng một `.class` trong `WEB-INF/lib` sẽ được tự động công khai ra URL chỉ vì ClassResources tồn tại.

Theo tài liệu API `WebResourceRoot`, `getResource(path)` trả resource đầu tiên theo quy tắc tìm kiếm phù hợp, còn `getResources(path)` có thể trả cả những bản bị nguồn ưu tiên cao hơn che khuất. Vì vậy, một file “có trong WAR” vẫn có thể không phải file được thực sự đọc khi cùng web path được mount từ PreResources.

### 3.1. PreResources: ghi đè có chủ đích

PreResources được tra cứu trước MainResources. Nếu có `/assets/theme.css` ở PreResources và cũng có trong WAR, bản ở PreResources có thể thắng khi Tomcat tìm đường dẫn đó.

Đây là cơ chế mạnh để override asset theo môi trường hoặc kết nối nguồn đã quản trị. Nó cũng dễ tạo khác biệt âm thầm giữa staging và production nếu không ghi lại cấu hình nguồn.

### 3.2. MainResources: nguồn chuẩn của release

MainResources được tạo từ `docBase` của Context; đó có thể là WAR nén hoặc directory sau giải nén. Đối với deployment thông thường, MainResources là nguồn có thể truy vết nhất vì nó gắn với artifact build và checksum của release.

Thay đổi trực tiếp file trong thư mục WAR đã giải nén không nên được dùng làm cơ chế phát hành lâu dài. Tomcat có thể tạo lại nội dung trong lần redeploy; việc thay file ngoài pipeline còn làm mất khả năng đối chiếu artifact.

### 3.3. JarResources: tài nguyên trong META-INF/resources

Trong quá trình khởi động ứng dụng, Tomcat quét các JAR phù hợp và phát hiện tài nguyên nằm dưới `META-INF/resources`. Các tài nguyên này được thêm vào JarResources để tìm kiếm theo web path.

Ví dụ `ui-kit.jar` chứa:

~~~text
META-INF/resources/ui/reset.css
~~~

thì path logic được công bố là:

~~~text
/ui/reset.css
~~~

Không phải `/META-INF/resources/ui/reset.css` và cũng không phải `/WEB-INF/lib/ui-kit.jar/META-INF/resources/ui/reset.css`. Các path vật lý/đóng gói đó không phải URL công khai tương ứng.

### 3.4. PostResources: bổ sung sau cùng

PostResources được tìm sau Main và JarResources. Đây là lựa chọn phù hợp khi muốn cung cấp file ngoài nếu ứng dụng chưa có file cùng path, ví dụ một bộ hình ảnh dùng chung được mount ở `/shared-media`.

Nếu tồn tại file cùng path trong MainResources, nó thường che khuất file ở PostResources. Chọn Post khi không muốn nguồn ngoài ghi đè file do release cung cấp.

### 3.5. Quy tắc che khuất

Thứ tự ưu tiên không chỉ áp dụng file trùng tên. Một **file** từ resource set ưu tiên cao có thể che một **directory cùng tên** và toàn bộ nội dung phía dưới ở resource set được tìm sau.

Ví dụ, nếu PreResources chứa file `/docs` còn MainResources có directory `/docs/guide.html`, web path `/docs/guide.html` có thể không còn truy cập được theo cách mong đợi. Đừng chỉ so sánh basename; phải kiểm tra cả path ancestor và kiểu file/directory.

### 3.6. Resource-set ordering không phải classloader delegation

Thứ tự **tìm web resource** và thứ tự **nạp Java class** là hai vấn đề khác nhau. Webapp classloader còn chịu các quy tắc parent delegation, Servlet/Jakarta API do container cung cấp và lựa chọn `WEB-INF/classes` trước `WEB-INF/lib`. Không dùng thứ tự Pre/Main/Jar/Post như một lời giải thích đầy đủ cho `ClassCastException` hoặc `NoSuchMethodError`.

## 4. Các implementation của WebResourceSet

Tomcat cung cấp những loại resource set phổ biến:

| Implementation | Đường dẫn `base` trỏ tới | Tình huống sử dụng |
|---|---|---|
| `org.apache.catalina.webresources.DirResourceSet` | Directory trên filesystem | Mount cả cây file/directory vào webapp |
| `org.apache.catalina.webresources.FileResourceSet` | Một file cụ thể | Mount một file vào một web path |
| `org.apache.catalina.webresources.JarResourceSet` | JAR | Mount nội dung từ JAR với `internalPath` phù hợp |
| Resource set main do Tomcat tạo | WAR hoặc exploded directory | Nguồn chính của ứng dụng |

Các implementation khác phục vụ WAR, JAR lồng hoặc cơ chế đặc biệt; không phải mọi loại đều cần khai báo bằng XML. Phần lớn ứng dụng dùng StandardRoot mặc định mà không cần custom ResourceSet.

Ba thuộc tính cần hiểu khi khai báo nguồn bổ sung:

| Thuộc tính | Ý nghĩa |
|---|---|
| `base` | Đường dẫn tuyệt đối tới directory, file hoặc JAR thực tế |
| `webAppMount` | Đường dẫn trong không gian tài nguyên web app; bắt đầu bằng `/` |
| `internalPath` | Đường dẫn bên trong `base` được lấy làm gốc; bắt đầu bằng `/`; thường là `/` với directory |

Ví dụ ánh xạ:

~~~text
Filesystem base:   /srv/orders/shared-assets
webAppMount:       /media
internalPath:      /

File vật lý:       /srv/orders/shared-assets/logo.svg
Webapp path:       /media/logo.svg
Client URL:        /orders/media/logo.svg
~~~

Context path `/orders` nằm ngoài giá trị `webAppMount`. Không thêm Context path vào `webAppMount`, nếu không path thực tế sẽ bị lặp.

## 5. Khai báo Resources trong Context descriptor

`<Resources>` là thành phần con của `<Context>`. Nếu không khai báo, Tomcat tự tạo implementation tài nguyên mặc định, thường đủ cho đa số ứng dụng.

Ví dụ Context descriptor gắn thêm thư mục public media từ filesystem:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<Context>
    <Resources className="org.apache.catalina.webresources.StandardRoot"
               cachingAllowed="true"
               cacheMaxSize="20480"
               cacheObjectMaxSize="512"
               cacheTtl="5000"
               allowLinking="false"
               readOnly="true">

        <PostResources
            className="org.apache.catalina.webresources.DirResourceSet"
            base="/srv/orders/shared-assets"
            webAppMount="/media"
            internalPath="/"
            readOnly="true" />
    </Resources>
</Context>
~~~

Với Context path `/orders`, file `/srv/orders/shared-assets/logo.svg` có thể được phục vụ tại `/orders/media/logo.svg`, miễn file thực sự tồn tại và servlet mapping/security cho phép.

Các giá trị chỉ minh họa; kiểm tra đường dẫn và tài khoản vận hành có quyền đọc. Directory mount ở đây phải chứa **chỉ nội dung được phép công khai**. Đặc biệt không map nguyên `/srv/orders` nếu thư mục ấy có credential, backup, dữ liệu người dùng hoặc file cấu hình nhạy cảm.

### 5.1. Đổi PostResources thành PreResources

Nếu muốn override tài nguyên trong WAR theo chính sách rõ ràng:

~~~xml
<Context>
    <Resources className="org.apache.catalina.webresources.StandardRoot">
        <PreResources
            className="org.apache.catalina.webresources.DirResourceSet"
            base="/srv/orders/approved-overrides"
            webAppMount="/assets"
            internalPath="/"
            readOnly="true" />
    </Resources>
</Context>
~~~

Khi file `/srv/orders/approved-overrides/theme.css` tồn tại, path `/assets/theme.css` sẽ ưu tiên nó trước file cùng path trong WAR. Nếu không tồn tại, Tomcat tiếp tục tra nguồn sau theo quy tắc. Override làm tăng tính linh hoạt nhưng cần kiểm soát quyền ghi và audit: người có quyền sửa thư mục override có thể thay nội dung trình duyệt nhận được mà không phải build lại WAR.

### 5.2. Không đưa XML Resources vào web.xml

`<Resources>` thuộc **Tomcat Context configuration**, chẳng hạn external descriptor:

~~~text
$CATALINA_BASE/conf/Catalina/localhost/orders.xml
~~~

hoặc `META-INF/context.xml` của WAR khi Host cho phép. Nó không phải element chuẩn của `WEB-INF/web.xml`.

Nếu môi trường có external Context descriptor, descriptor đó có thể được ưu tiên theo quy tắc deploy. Các cờ Host như `deployXML` và `copyXML` ảnh hưởng cách Tomcat xử lý descriptor được đóng gói. Nên dùng một nguồn cấu hình được quản trị rõ ràng và kiểm tra Context runtime thực tế.

### 5.3. Khi nào cần FileResourceSet hoặc JarResourceSet?

Nếu chỉ cần một file, có thể dùng `FileResourceSet` với base là file và mount tới path đích. Nếu muốn lấy tài nguyên từ một JAR ngoài WAR, dùng `JarResourceSet` và chỉ ra đúng vùng `internalPath`. Cách cấu hình phải tuân theo thuộc tính của implementation và phiên bản Tomcat.

Ví dụ mount nội dung đã được phép công bố từ JAR:

~~~xml
<Context>
    <Resources>
        <PostResources
            className="org.apache.catalina.webresources.JarResourceSet"
            base="/srv/orders/libs/ui-assets.jar"
            webAppMount="/ui"
            internalPath="/META-INF/resources/ui" />
    </Resources>
</Context>
~~~

Nếu JAR có entry `META-INF/resources/ui/main.css`, webapp path tương ứng là `/ui/main.css`. Không nên gắn toàn bộ nội dung JAR (bao gồm class hoặc META-INF không công khai) vào web root một cách tùy tiện.

Đối với `JarResourceSet`, read-only là đặc tính cố hữu của nguồn JAR. Khi cấu hình resource set dùng để cung cấp thư viện vào classpath, semantics và thứ tự tìm kiếm có thể khác static resources; cần kiểm tra Tomcat API/configuration của đúng nhánh.

## 6. Truy cập tài nguyên bằng ServletContext

Ứng dụng Java nên ưu tiên Servlet API tiêu chuẩn khi muốn đọc file thuộc web application. `ServletContext` hiểu path logic của một Context, bất kể resource có nằm trong expanded WAR, packaged WAR hay resource set bổ sung.

| API | Giá trị nhận/trả | Sử dụng khi |
|---|---|---|
| `getResource("/path")` | URL hoặc `null` nếu không thấy resource | Cần URL của resource |
| `getResourceAsStream("/path")` | InputStream hoặc `null` nếu không thấy | Đọc byte nội dung, kể cả resource không có real filesystem path |
| `getResourcePaths("/dir/")` | Set các path con hoặc `null` nếu không có | Duyệt danh sách resource ở một directory |
| `getRealPath("/path")` | Đường dẫn filesystem hoặc `null` | Chỉ khi triển khai có filesystem path thực và API hỗ trợ |
| `getMimeType("name")` | MIME type được container xác định nếu biết | Trả Content-Type phù hợp cho resource |

Path của `getResource` và `getResourceAsStream` cần bắt đầu bằng `/` và được hiểu tương đối với root của **web application**, không phải root của máy chủ hay URL chứa context path.

### 6.1. Đọc template nằm trong WEB-INF

Ví dụ file `WEB-INF/templates/receipt.txt` không được phép tải trực tiếp qua URL, nhưng ứng dụng vẫn có thể đọc:

~~~java
import jakarta.servlet.ServletContext;
import java.io.InputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;

public final class ReceiptTemplateReader {
    private ReceiptTemplateReader() {
    }

    public static String load(ServletContext context) throws IOException {
        String path = "/WEB-INF/templates/receipt.txt";

        try (InputStream input = context.getResourceAsStream(path)) {
            if (input == null) {
                throw new IOException("Missing web resource: " + path);
            }
            return new String(input.readAllBytes(), StandardCharsets.UTF_8);
        }
    }
}
~~~

`readAllBytes()` phù hợp với template nhỏ, có giới hạn kích thước và được kiểm soát tại build time. Với file lớn, đọc theo stream từng khối và giới hạn số byte. Không sử dụng cách này để đưa file người dùng upload nhiều gigabyte vào heap.

Đoạn code dùng namespace `jakarta.servlet` (thích hợp cho Tomcat thuộc thế hệ Jakarta); với Tomcat 9 hoặc Servlet API cũ, import tương ứng là `javax.servlet.ServletContext`. Java API cũng phải khớp phiên bản JDK đang chạy.

### 6.2. Liệt kê một directory logic

~~~java
Set<String> paths =
        servletContext.getResourcePaths("/assets/");

if (paths != null) {
    for (String path : paths) {
        System.out.println(path);
    }
}
~~~

Danh sách này phản ánh những resource mà Context có thể nhìn thấy theo cấu hình, có thể bao gồm nguồn ngoài WAR. Đừng coi đó là cơ chế quản lý file hoàn chỉnh hoặc trả tất cả đường dẫn này cho người dùng chưa được cấp quyền.

### 6.3. Vì sao getRealPath có thể trả null?

Một lỗi phổ biến:

~~~java
String filename = servletContext.getRealPath("/WEB-INF/data/schema.json");
Files.readString(Path.of(filename)); // Có thể lỗi vì filename == null
~~~

Với packed WAR, custom ResourceSet hoặc cách triển khai không ánh xạ resource thành file riêng, `getRealPath` có thể trả `null`. Code này còn phụ thuộc vào cấu trúc filesystem của container.

Cách portable hơn:

~~~java
try (InputStream input =
        servletContext.getResourceAsStream("/WEB-INF/data/schema.json")) {
    if (input == null) {
        throw new FileNotFoundException("schema.json");
    }
    // Đọc/parse dữ liệu từ input.
}
~~~

Chỉ dùng `getRealPath` nếu thực sự cần native filesystem path, chấp nhận nó có thể không tồn tại và có phương án thay thế. Khi framework cần path thật cho thư viện native, nên externalize file vào directory riêng có lifecycle rõ ràng.

### 6.4. Không lạm dụng resource API để ghi file

`ServletContext` chủ yếu cung cấp API đọc resource. Dù WebResourceRoot có các method nội bộ như `write`, `mkdir` hoặc `delete`, chúng chỉ tác động lên **MainResources** theo các điều kiện nhất định; source từ JAR hoặc Pre/Post có thể read-only hoặc che resource ở Main.

Để lưu upload hoặc dữ liệu nghiệp vụ, dùng directory hoặc object storage được cấp quyền, ngoài web root, với giới hạn và cơ chế cleanup. Không ghi trực tiếp vào WAR/exploded webapp như một kho lưu trữ lâu dài.

## 7. Web resources và classloader resources là hai không gian khác nhau

Một tài nguyên có thể là static web file, classpath resource hoặc cả hai trong những cơ chế đặc biệt. Cần biết API nào tìm trong không gian nào:

| Nhu cầu | API/đường dẫn | Ghi chú |
|---|---|---|
| Lấy file web `/assets/app.css` | `ServletContext.getResourceAsStream("/assets/app.css")` | Path bắt đầu bằng `/`, tương đối web root |
| Đọc file bảo vệ trong `/WEB-INF/templates` | `ServletContext.getResourceAsStream("/WEB-INF/templates/a.txt")` | Server có thể đọc, client không truy cập trực tiếp |
| Tìm resource trong `WEB-INF/classes/com/example` | `ClassLoader.getResourceAsStream("com/example/messages.properties")` | Classpath name thường không bắt đầu `/` |
| Tìm resource đi kèm một package Java | `SomeClass.getResourceAsStream("messages.properties")` | Relative với package nếu không có dấu `/` đầu |
| Tìm resource absolute bằng Class API | `SomeClass.getResourceAsStream("/com/example/messages.properties")` | Dấu `/` là absolute trong classpath |
| Tìm trực tiếp qua API Tomcat | `WebResourceRoot.getClassLoaderResource("/...")` | Dành cho code nội bộ/phụ thuộc Tomcat |

Ví dụ, file `WEB-INF/classes/com/example/orders/messages.properties` có thể được đọc bằng:

~~~java
try (InputStream input = OrderServlet.class.getResourceAsStream(
        "/com/example/orders/messages.properties")) {
    if (input == null) {
        throw new FileNotFoundException("messages.properties");
    }
    // Load Properties hoặc parse nội dung.
}
~~~

Trong khi đó, `ServletContext.getResourceAsStream("/WEB-INF/classes/com/example/orders/messages.properties")` dùng web application path. Cả hai có thể dẫn tới cùng byte vật lý, nhưng đường tra cứu và cơ chế classloader khác nhau.

### 7.1. WEB-INF/classes và WEB-INF/lib

Webapp classloader của Tomcat có nhiệm vụ tải class và Java classpath resources. Theo hợp đồng API WebResourceRoot, `getClassLoaderResource` ưu tiên `WEB-INF/classes` trước các JAR trong `WEB-INF/lib`. Thứ tự duyệt giữa các JAR cần ổn định trong vòng đời web application nhưng không được giả định thứ tự cố định từ tên file nếu specification không bảo đảm.

Nếu hai JAR cùng có `application.properties` hoặc một service provider file, hành vi đọc resource phụ thuộc loader, thứ tự JAR và API sử dụng. Khi cần chọn chính xác một resource, sử dụng đường dẫn/namespacing rõ ràng, tránh xung đột tên.

### 7.2. ClassResources trong StandardRoot

Ở các phiên bản Tomcat hiện đại, khi JAR được mount ở `/WEB-INF/lib`, Tomcat có thể tạo ClassResources để tra classpath content từ JAR. Vì vậy, **thứ tự resource set khai báo trong XML không phải luôn là thứ tự load class**.

Ví dụ, một PostResources gắn thêm directory class ở `/WEB-INF/classes` nhưng một JAR khác được mount vào `/WEB-INF/lib` có thể đi qua ClassResources trước, làm kết quả trái với suy đoán từ thứ tự các PostResources. Tài liệu Tomcat phân biệt cách mount JAR bằng `FileResourceSet` vào `/WEB-INF/lib` và cách mount `JarResourceSet` trực tiếp ở `/WEB-INF/classes` cho nhu cầu classpath chuyên biệt.

Đây là lý do nên ưu tiên cấu trúc WAR chuẩn và khai báo dependency qua build tool. Chỉ mở rộng classpath bằng ResourceSet khi có nhu cầu thật và có bài kiểm thử classloader/resource order.

### 7.3. Không để classloader boundary che giấu lỗi packaging

Nếu thư viện ở `$CATALINA_BASE/lib` có resource giống thư viện ở `WEB-INF/lib`, classloader delegation cũng ảnh hưởng bản được nạp. WebResourceRoot của webapp **không thay thế toàn bộ** classloader của Tomcat. Khi gặp `ClassCastException` cùng tên, `NoSuchMethodError` hoặc SPI provider không được nhận diện, phải đối chiếu cả defining loader, dependency scope và nguồn resource.

## 8. Vai trò của WebResourceRoot trong JSP

JSP nằm trong web application resources và được Tomcat xử lý qua JSP engine (Jasper) cùng mapping của JSP Servlet. Khi client yêu cầu một trang JSP được phép truy cập, container tìm resource, Jasper có thể biên dịch JSP thành Servlet Java, sau đó thực thi Servlet sinh ra để trả HTML hoặc nội dung khác.

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant T as Tomcat
    participant R as WebResourceRoot
    participant J as Jasper / JSP Servlet
    B->>T: GET /orders/views/catalog.jsp
    T->>J: Route to JSP servlet
    J->>R: Locate JSP resource
    R-->>J: JSP source / resource metadata
    J->>J: Translate, compile if required
    J-->>T: Generated servlet executes
    T-->>B: HTML response
~~~

Sơ đồ khái quát quá trình. Jasper có thể cache kết quả biên dịch, kiểm tra thay đổi của JSP và tải class JSP đã compile. Nguồn chính thức có thể là WAR, directory giải nén hoặc resource set được mount; vì vậy, JSP không nhất thiết phải xuất phát từ một đường dẫn vật lý đơn giản.

### 8.1. JSP trong WEB-INF và server-side forward

Một cách tổ chức phổ biến là đặt JSP template ở:

~~~text
WEB-INF/views/order-detail.jsp
~~~

Servlet Controller forward request:

~~~java
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;

public final class OrderController extends HttpServlet {
    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response)
            throws ServletException, IOException {
        request.setAttribute("orderId", "O-100");
        request.getRequestDispatcher("/WEB-INF/views/order-detail.jsp")
               .forward(request, response);
    }
}
~~~

Client không được trực tiếp tải URL `/orders/WEB-INF/views/order-detail.jsp`. Tuy nhiên, Dispatcher của ứng dụng có thể xử lý JSP này vì container nhìn thấy resource bên trong Context. Đây là cơ chế bảo vệ server-rendered view khỏi truy cập trực tiếp ngoài ý muốn.

Không forward sau khi response đã commit. Dữ liệu đưa vào JSP phải được HTML-escape theo ngữ cảnh khi render để tránh XSS.

### 8.2. JSP include và lookup resource

JSP có thể include file để tái sử dụng view:

~~~jsp
<%@ include file="/WEB-INF/views/fragments/header.jspf" %>
<main>
    <h1>Đơn hàng</h1>
</main>
~~~

Include directive diễn ra trong giai đoạn dịch JSP thành Servlet, khác với include động bằng `<jsp:include>` ở lúc xử lý request. Khi file được include thay đổi, Jasper cần biết dependency và biên dịch lại theo chính sách kiểm tra JSP. Nếu gắn override cho các JSP fragment, phải xác minh hệ thống phát hiện thay đổi hoạt động đúng trong môi trường đó.

### 8.3. JSP tag libraries trong JAR

Một JAR ở `WEB-INF/lib` có thể đóng gói TLD trong `META-INF` và tag files trong `META-INF/tags`. Đây là metadata phục vụ JSP engine, khác với `META-INF/resources` dùng để công bố nội dung web tĩnh. Không map toàn bộ `META-INF` thành public resource để “giải quyết” lỗi không tìm thấy taglib.

Khi JSP báo không tìm thấy tag library, cần kiểm tra JAR, TLD, URI, namespace Jakarta/JSP tương thích và cấu hình scanning. Một file CSS có thể 200 OK không chứng minh taglib trong cùng JAR đã được phát hiện đúng.

## 9. META-INF/resources và static asset trong thư viện

Servlet specification cho phép các thư viện JAR trong `WEB-INF/lib` mang tài nguyên web theo cấu trúc:

~~~text
ui-kit.jar
└── META-INF/
    └── resources/
        ├── ui/
        │   ├── theme.css
        │   └── widget.js
        └── images/
            └── icon.svg
~~~

Các URL ở Context `/orders` có thể là:

~~~text
/orders/ui/theme.css
/orders/ui/widget.js
/orders/images/icon.svg
~~~

Tomcat phát hiện `META-INF/resources` khi khởi động Context và đưa những resource này vào nhóm JarResources phù hợp. Nếu cùng path có file ở MainResources, file ở Main thường được ưu tiên hơn JarResources.

### 9.1. Ưu tiên khi nhiều JAR có cùng path

Giả sử cả `ui-kit-a.jar` và `ui-kit-b.jar` đều chứa `META-INF/resources/ui/theme.css`. Thứ tự giữa các JAR resources chịu quy tắc thêm vào WebResourceRoot; không nên dựa vào thứ tự file trên đĩa hoặc tên JAR để chọn phiên bản.

Giải pháp là đặt path riêng theo thư viện hoặc version, ví dụ:

~~~text
/ui-kit-a/v1/theme.css
/ui-kit-b/v2/theme.css
~~~

Điều này giảm rủi ro override âm thầm khi nâng dependency. Nếu cần một file ứng dụng override thư viện, đặt override vào MainResources hoặc PreResources có quản trị rõ ràng thay vì hy vọng một JAR “được duyệt sau” sẽ thắng.

### 9.2. WEB-INF/classes/META-INF/resources không mặc định tương đương JAR

Các resource đặt ở `WEB-INF/classes/META-INF/resources` không mặc định được xử lý giống resource JAR theo chuẩn. Tomcat có extension `addWebinfClassesResources` ở Context để cho phép một số trường hợp ánh xạ bổ sung; tính năng này không bật mặc định ở những phiên bản có hỗ trợ.

Nếu muốn cung cấp public assets từ mã nguồn của ứng dụng, cách dễ hiểu nhất là đặt đúng ở root WAR, ví dụ `src/main/webapp/assets` trong dự án Maven WAR, hoặc dùng cơ chế bundling frontend được thiết kế cho framework. Không dựa vào extension đặc thù Tomcat khi ứng dụng cần portable.

### 9.3. Không nhầm root META-INF của WAR với META-INF của JAR

`META-INF/resources` trong **JAR nằm ở WEB-INF/lib** có semantics đặc biệt cho web resources. Đặt JAR từ thư viện vào `META-INF` của **WAR** hoặc tự thêm folder `META-INF/resources` ở root WAR không tự tạo ra cùng quy tắc phát hiện như JAR trong WEB-INF/lib.

Luôn kiểm tra **cấp archive** trước khi chẩn đoán lỗi 404: WAR, JAR trong WAR và exploded directory là các cấp khác nhau.

## 10. DefaultServlet và việc phục vụ file tĩnh

Tomcat có `org.apache.catalina.servlets.DefaultServlet` để phục vụ static resources và, nếu được bật, directory listing. Mapping thường có trong `$CATALINA_BASE/conf/web.xml` và có thể bị ứng dụng thay đổi qua deployment descriptor.

DefaultServlet sử dụng hạ tầng web resources để tìm file, đọc metadata, gửi response với Content-Type, Content-Length/ETag/Last-Modified hoặc xử lý điều kiện request phù hợp. Khi một file tĩnh ở web root không được phục vụ, hãy kiểm tra cả mapping và cấu hình resource root.

### 10.1. Directory listing

Directory listing thường được tắt mặc định. Không nên bật chỉ để debug nguồn tài nguyên trong môi trường public: một directory có thể chứa nhiều entry, tiêu tốn tài nguyên và vô tình lộ tên file. Nếu cần duyệt file nội bộ, dùng công cụ quản trị và kiểm soát quyền.

### 10.2. Trạng thái read-only của DefaultServlet

DefaultServlet có init-param `readonly` liên quan đến việc chấp nhận các HTTP method có thể ghi như PUT hoặc DELETE. Thông số đó **khác** với thuộc tính `readOnly` của WebResourceRoot hoặc từng ResourceSet:

| Cấu hình | Phạm vi |
|---|---|
| `DefaultServlet readonly` | Chính sách HTTP method của Servlet phục vụ static resources |
| `Resources readOnly` | Khả năng ghi vào MainResources thông qua API quản lý resources |
| `ResourceSet readOnly` | Khả năng thay đổi chính resource set đó |

Không bật PUT/DELETE trên DefaultServlet chỉ vì ứng dụng có tính năng upload. Endpoint upload nên được triển khai riêng với authentication, validation, quota và storage ngoài web root.

### 10.3. Sendfile và file lớn

Với Connector và file nguồn hỗ trợ, Tomcat có thể dùng `sendfile` để chuyển dữ liệu file hiệu quả hơn. Tính năng này khác với JSP hay API đọc vào một `byte[]`. Nếu resource đến từ JAR archive, custom ResourceSet hoặc nguồn không có filesystem path trực tiếp, khả năng tối ưu qua sendfile có thể khác.

Không mặc định rằng mọi file đi qua WebResourceRoot đều dùng zero-copy sendfile. Theo dõi throughput, CPU, I/O và tài liệu Connector khi tối ưu phục vụ nội dung lớn; với CDN hoặc object storage, cân nhắc để hệ thống chuyên dụng phục vụ download.

## 11. Resource cache của StandardRoot

Tomcat có cache cho **static web resources** để giảm chi phí mở/tra cứu file hoặc archive liên tục. Các thuộc tính quen thuộc ở `<Resources>`:

| Thuộc tính | Đơn vị | Ý nghĩa |
|---|---|---|
| `cachingAllowed` | Boolean | Cho phép dùng cache resource |
| `cacheMaxSize` | KiB | Tổng dung lượng cache tối đa |
| `cacheObjectMaxSize` | KiB | Ngưỡng một resource được phép đưa vào cache |
| `cacheTtl` | Millisecond | Chu kỳ cần revalidate cache entry |
| `archiveIndexStrategy` | Enum/string | Cách lập chỉ mục khi tra cứu JAR archive |
| `trackLockedFiles` | Boolean | Thu thông tin stream/handle còn mở để hỗ trợ chẩn đoán |

Theo tài liệu Tomcat 11 (những giá trị này cần kiểm tra lại với nhánh đang dùng):

- `cachingAllowed` mặc định `true`.
- `cacheMaxSize` mặc định 10240 KiB (10 MiB).
- `cacheObjectMaxSize` mặc định 512 KiB và có thể bị giảm để không vượt `cacheMaxSize / 20`.
- `cacheTtl` mặc định 5000 ms (5 giây).
- `trackLockedFiles` mặc định `false`.

Ví dụ:

~~~xml
<Context>
    <Resources
        className="org.apache.catalina.webresources.StandardRoot"
        cachingAllowed="true"
        cacheMaxSize="20480"
        cacheObjectMaxSize="512"
        cacheTtl="5000" />
</Context>
~~~

Giá trị này minh họa cấu hình cache 20 MiB; không phải khuyến nghị mặc định cho mọi ứng dụng. Khi nhiều Context chạy trong cùng JVM, mỗi bộ resource cache đều góp phần tiêu thụ bộ nhớ.

### 11.1. cacheTtl không phải Cache-Control của trình duyệt

`cacheTtl` liên quan việc Tomcat revalidate entry trong **resource cache phía server**. Nó không có nghĩa browser tự cache tài nguyên 5 giây, và không thay thế header HTTP `Cache-Control`, `Expires` hay CDN policy.

Nếu người dùng vẫn thấy CSS cũ, có thể có nhiều lớp cache:

~~~mermaid
flowchart LR
    B[Browser cache] --> C[CDN / reverse proxy cache]
    C --> D[Tomcat DefaultServlet]
    D --> T[WebResourceRoot cache]
    T --> F[WAR / JAR / external directory]
~~~

Kiểm tra từng lớp bằng response header, cache key, version file và log tương ứng trước khi thay đổi `cacheTtl`.

### 11.2. Khi nào tăng cache?

Cache phù hợp với ứng dụng có nhiều lookup tài nguyên lặp lại hoặc JAR chứa nhiều asset. Nhưng tăng quá lớn có thể làm heap tăng và ảnh hưởng GC. Nếu cache quá nhỏ, Tomcat có thể ghi cảnh báo không đủ dung lượng cache cho resource; cần đo hit/miss, số entry và memory trước khi đổi.

Với nhiều asset lớn, ưu tiên tên file có fingerprint và cấu hình cache HTTP/CDN hợp lý hơn việc cố chứa mọi file trong cache nội bộ Tomcat.

### 11.3. archiveIndexStrategy và ứng dụng nhiều JAR

Trong các bản Tomcat hỗ trợ, `archiveIndexStrategy` có thể chọn các cách như `simple`, `bloom` hoặc `purged` để tối ưu tra cứu archive. Các chiến lược này chủ yếu liên quan đến thời gian tra cứu hoặc khởi động khi có lượng JAR lớn; hiệu quả phụ thuộc workload.

Không thay đổi chiến lược chỉ vì xuất hiện 404. Trước hết cần chứng minh file nằm ở đúng nơi và mapping resource đã được tạo; chỉ benchmark/index tuning khi biết vấn đề là hiệu năng tra cứu.

## 12. Lifecycle của resource root khi deploy và redeploy

WebResourceRoot gắn với Context và tham gia vòng đời của web application. Khi ứng dụng được deploy, Tomcat phải chuẩn bị MainResources, các nguồn khai báo thêm, xử lý JAR liên quan rồi cho những thành phần khác tra cứu tài nguyên. Khi ứng dụng dừng, các resource set, cache và handle do container quản lý cần được giải phóng.

~~~mermaid
flowchart TD
    A[Deploy WAR or expanded directory] --> B[Create Context and resources]
    B --> C[Initialize StandardRoot and resource sets]
    C --> D[Discover JARs and metadata]
    D --> E[Make resources available for app start]
    E --> F[Requests: static, JSP, Servlet]
    F --> G[Stop / reload / undeploy]
    G --> H[Release caches, streams and archive handles]
    H --> I[Next deployment gets new resource state]
~~~

Thứ tự callback nội bộ chính xác còn phụ thuộc phiên bản và cấu hình Tomcat; sơ đồ dùng để diễn giải trách nhiệm và thời điểm thay đổi nguồn. Một thay đổi file trên đĩa **không luôn đồng nghĩa** resource root đã được tạo lại hay cache đã invalidated ngay lập tức.

### 12.1. Packed WAR và exploded WAR

| Kiểu deploy | Đặc điểm | Hệ quả khi tra resource |
|---|---|---|
| Packed WAR | Dùng archive nén làm nguồn | Không giả định mọi resource có filesystem path riêng |
| Exploded WAR | Nội dung được giải nén thành directory | File nằm trên disk nhưng vẫn đi qua resource/cache layer |
| External directory/JAR set | Được khai báo trong `<Resources>` | Có thể nằm ngoài artifact, quyền và lifecycle phụ thuộc cấu hình |
| Custom non-filesystem implementation | Nguồn từ database hoặc repository khác | Code dựa vào `getRealPath()` dễ gặp lỗi; cần dùng ServletContext resource API |

Tomcat còn có implementation `ExtractingRoot` cho một số nhu cầu: khi dùng packed WAR, nó có thể giải nén các JAR trong `WEB-INF/lib` vào directory làm việc của ứng dụng để giảm chi phí quét/truy cập archive trong những tình huống nhất định. Đây là tối ưu container, không thay đổi quy tắc đóng gói WAR của Servlet specification.

### 12.2. Đừng sửa artifact đang chạy như một cơ chế cập nhật

Khi Tomcat auto-deploy, thay một WAR hoặc một descriptor có thể dẫn tới reload/redeploy theo chính sách Host. Nhưng việc copy file dở dang, chỉnh exploded directory thủ công hoặc thay JAR đang được mở có thể gây trạng thái khó dự đoán, nhất là trên Windows khi file lock còn tồn tại.

Quy trình production nên dùng artifact bất biến, kiểm tra checksum và triển khai có kiểm soát. Với asset cần cập nhật độc lập, dùng nguồn ngoài có version và cơ chế cache invalidation rõ ràng thay vì ghi chồng file dưới ứng dụng đang phục vụ request.

### 12.3. trackLockedFiles để chẩn đoán leak

Khi bật `trackLockedFiles="true"`, Tomcat có thể ghi nhận những resource stream/handle chưa được đóng và thông báo khi Context shutdown. Ví dụ:

~~~xml
<Context>
    <Resources
        className="org.apache.catalina.webresources.StandardRoot"
        trackLockedFiles="true" />
</Context>
~~~

Tính năng này tạo thêm overhead vì phải theo dõi nguồn mở và stack trace. Nên dùng như công cụ chẩn đoán có mục tiêu, không thay thế `try-with-resources` hoặc việc đóng stream, reader và JAR handle do ứng dụng sở hữu.

Nếu nhiều lần redeploy dẫn tới file không xóa được hoặc memory tăng, kiểm tra cả classloader leak, scheduler/ThreadLocal và resource stream còn mở. `trackLockedFiles` hỗ trợ phát hiện một số handle, nhưng không bảo đảm phát hiện mọi loại memory/resource leak.

## 13. Bảo mật khi ánh xạ nguồn tài nguyên

WebResourceRoot quyết định resource nào có thể nhìn thấy trong không gian ứng dụng; lớp HTTP còn có Servlet mappings và security constraints. Đưa một directory bên ngoài vào `PreResources` hoặc `PostResources` có thể khiến dữ liệu trong directory ấy trở nên truy cập được qua URL.

### 13.1. allowLinking và symbolic link

`allowLinking` xác định việc resource set có được đi theo symbolic link hay không. Mặc định thường là `false`. Trên hệ điều hành có filesystem không phân biệt chữ hoa/chữ thường, đặc biệt Windows, tài liệu Tomcat cảnh báo **không được bật `allowLinking=true`** vì có thể làm mất kiểm tra phân biệt chữ hoa/chữ thường và dẫn tới lộ source JSP hoặc file được bảo vệ.

Ví dụ cấu hình an toàn:

~~~xml
<Context>
    <Resources allowLinking="false" />
</Context>
~~~

Đừng bật symbolic link chỉ để sửa lỗi file 404. Hãy xác định real path, quyền đọc, case sensitivity, mount root và yêu cầu vận hành. Nếu phải dùng symlink trên môi trường được phép, áp dụng review bảo mật và chỉ map những directory chứa tài nguyên công khai.

### 13.2. WEB-INF và META-INF là vùng được bảo vệ

Servlet container ngăn truy cập HTTP trực tiếp tới đường dẫn thuộc `WEB-INF` và `META-INF` của ứng dụng theo quy tắc chuẩn. Nhưng điều đó **không biến mọi nguồn filesystem gắn thêm thành an toàn**.

Ví dụ:

~~~text
/srv/orders/config/secret.properties
~~~

Nếu directory `/srv/orders/config` được mount vào `/public-config`, file `secret.properties` có thể xuất hiện thành resource tại `/public-config/secret.properties`. Nó không được bảo vệ chỉ vì vốn là một file “cấu hình server”. Không được mount secrets, private keys, backup, logs hoặc dữ liệu cá nhân vào web root.

Việc ứng dụng đọc file trong `WEB-INF` từ server code là trường hợp hợp lệ. Điều bị ngăn là truy cập trực tiếp từ client qua HTTP; không nên nhầm hai phạm vi này.

### 13.3. Không để PreResources ghi đè mã hoặc security-critical asset tùy ý

PreResources có quyền ưu tiên cao. Nếu người có quyền sửa thư mục override chèn `index.html`, JavaScript hoặc JSP, họ có thể thay đổi nội dung được ứng dụng phục vụ theo mapping. Vì vậy:

- Chỉ mount đường dẫn cụ thể, có tên rõ ràng.
- Hạn chế quyền ghi filesystem và dùng mount read-only nếu thích hợp.
- Kiểm tra path overlap với tài nguyên có liên quan authentication/session.
- Review source ngoài như một phần của release/configuration management.
- Ghi lại file nào được override, version/checksum và người sở hữu.

Không mount một thư mục writable bởi client vào cùng path có thể thực thi JSP hoặc chứa file được load như classpath resource.

### 13.4. Cấu hình readOnly ở đúng cấp

`readOnly=true` trên Resources có thể cấm ghi vào MainResources qua API của Tomcat; một ResourceSet riêng cũng có readOnly. Đây là biện pháp giảm rủi ro sửa nội dung ứng dụng lúc chạy, nhưng không thay thế quyền NTFS/POSIX, quyền file của process, security constraints và cấu hình DefaultServlet.

Để giảm blast radius, tài khoản chạy Tomcat chỉ nên có quyền cần thiết đối với thư mục đã được phép đọc/ghi. Các file cấu hình vận hành chứa secret nên được quản lý ở một nơi không có URL mount.

## 14. Chẩn đoán tài nguyên không tìm thấy hoặc bị sai nội dung

Khi một URL trả 404, nguồn gốc có thể là path sai, Context không deploy, resource set không mount được, JAR thiếu `META-INF/resources`, DefaultServlet mapping bị thay đổi, hoặc tài nguyên bị một file/directory ở set có độ ưu tiên cao che khuất.

| Triệu chứng | Khả năng thường gặp | Bằng chứng cần kiểm tra |
|---|---|---|
| `/orders/media/logo.svg` trả 404 | PostResources base sai, thiếu file, quyền đọc hoặc Context path sai | External descriptor, real filesystem, log startup |
| File có trong JAR nhưng URL 404 | Đặt sai `META-INF/resources` hoặc JAR không ở `WEB-INF/lib` | Liệt kê JAR, kiểm tra JarResources và scanning |
| CSS trả 200 nhưng là bản cũ | MainResources/PreResources che phiên bản khác hoặc cache ở một tầng | Nguồn path, checksum, HTTP headers, CDN và resource cache |
| JSP trong WEB-INF truy cập trực tiếp bị 404 | Hành vi bảo vệ URL đúng thiết kế | Dùng server-side forward |
| JSP forward vẫn lỗi | Sai request dispatcher path, JSP compile error, thiếu class/taglib | Log Jasper, file JSP trong artifact |
| `getRealPath()` trả null | Packed WAR hoặc resource không có real filesystem path | Đổi sang `getResourceAsStream()` |
| File upload biến mất sau redeploy | Ứng dụng ghi vào exploded WAR | Chuyển dữ liệu sang storage độc lập |
| Một asset khác nhau giữa các node | External resource set/config không đồng bộ | So sánh checksum và Context descriptor trên từng node |
| Khi deploy trên Windows bị lỗi symlink/case | Path normalization và allowLinking không phù hợp | Kiểm tra real path, symlink, filesystem case |
| JAR lookup/startup chậm | Nhiều JAR/resource entries, scanning/index hoặc cấu hình cache | Startup profile, JAR inventory, archive index |
| Không xóa được WAR cũ | Stream/archive handle chưa đóng, ứng dụng còn dùng resource | Log lock, `trackLockedFiles`, undeploy lifecycle |

### 14.1. Quy trình kiểm tra theo thứ tự

1. Xác nhận Context path, Host, status deploy và version artifact đang chạy.
2. Kiểm tra URL và servlet mapping: request có được DefaultServlet/JSP Servlet hoặc endpoint mong đợi xử lý không.
3. Liệt kê tài nguyên đúng cấp: WAR root, `WEB-INF/classes`, JAR `META-INF/resources` hoặc external `base`.
4. Xác định `Resources` nào đang thực sự được dùng và có Pre/Post mount không.
5. So sánh các path trùng nhau theo thứ tự ưu tiên.
6. Kiểm tra quyền đọc, symbolic link, case sensitivity và path normalization.
7. Nếu file tồn tại mà nội dung sai, kiểm tra cache server, reverse proxy, CDN và browser.
8. Kiểm tra log Tomcat (Context/JAR scanning/Jasper) và chỉ bật diagnostic chuyên sâu khi cần.
9. Sửa cấu hình hoặc artifact rồi deploy lại qua quy trình có kiểm soát.
10. Kiểm tra URL, checksum và response header sau thay đổi.

### 14.2. So sánh server response bằng curl

Kiểm tra resource qua HTTP:

~~~bash
curl -i http://127.0.0.1:8080/orders/media/logo.svg
~~~

Xem riêng header:

~~~bash
curl -I http://127.0.0.1:8080/orders/assets/app.css
~~~

Tải bản phản hồi để so checksum với file kỳ vọng:

~~~bash
curl -fsS -o observed.css \
    http://127.0.0.1:8080/orders/assets/app.css
sha256sum observed.css
~~~

Nếu đặt sau reverse proxy/CDN, kiểm tra cả URL public và endpoint backend trong môi trường test được phép. Nếu hai hop khác nhau, tìm header Cache-Control, ETag, Last-Modified, Age và dấu hiệu proxy cache. Lưu ý các header đó phụ thuộc chính sách HTTP của từng lớp, không chỉ WebResourceRoot.

### 14.3. Liệt kê nội dung archive đúng cấp

Liệt kê WAR:

~~~bash
jar tf orders.war | grep -E '^(assets/|WEB-INF/lib/|META-INF/)'
~~~

Kiểm tra một thư viện đã tách ra thư mục kiểm tra riêng:

~~~bash
jar tf ui-kit.jar | grep '^META-INF/resources/'
~~~

Đường dẫn trong JAR phải chính xác. Ví dụ `META-INF/resource/ui.css` thiếu chữ “s” sẽ không được phát hiện như `META-INF/resources/ui.css`. Tương tự, JAR chứa asset nhưng bị đặt dưới `WEB-INF/classes` thay vì `WEB-INF/lib` có thể không dùng cùng cơ chế phát hiện JarResources.

### 14.4. Chẩn đoán bằng ServletContext

Có thể tạo một endpoint **chỉ dùng trong môi trường test**, để xem container có tìm thấy resource logic hay không:

~~~java
import jakarta.servlet.ServletException;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.net.URL;

@WebServlet("/internal-resource-check")
public class ResourceCheckServlet extends HttpServlet {
    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response)
            throws ServletException, IOException {
        String path = "/media/logo.svg"; // Path cố định, không lấy từ input.
        URL url = getServletContext().getResource(path);

        response.setContentType("text/plain; charset=UTF-8");
        response.getWriter().println(
                url == null ? "Resource missing" : "Resource available");
    }
}
~~~

Ví dụ cố ý không trả URL vật lý ra client. Trong production, đừng mở endpoint tự do nhận path do người dùng nhập rồi tiết lộ nguồn file, nhất là resource nằm trong `WEB-INF` hoặc external mounts.

Nếu ServletContext tìm thấy file nhưng URL HTTP 404, tập trung vào route, security mapping hoặc cơ chế phục vụ file. Nếu cả ServletContext không thấy, tập trung vào resource root và nguồn file.

### 14.5. Phân biệt file bị che với file thực sự không tồn tại

`WebResourceRoot.getResource(path)` thường trả nguồn ưu tiên đã chọn; `getResources(path)` có thể liệt kê các bản trùng được tìm thấy kể cả khi bản ở set sau bị che. API này hữu ích cho extension hoặc công cụ chẩn đoán trong Tomcat; ứng dụng portable nên ưu tiên log cấu hình mount và đối chiếu artifact, thay vì phụ thuộc API Tomcat nội bộ.

Ví dụ mô phỏng:

~~~text
PreResources:   /assets/app.css => v2 (override)
MainResources:  /assets/app.css => v1 (WAR)
JarResources:   /assets/app.css => v0 (library)
PostResources:  /assets/app.css => fallback

Visible at /assets/app.css: PreResources v2
~~~

Nếu xóa bản v2 trong PreResources, Main v1 có thể trở thành bản được chọn. Tuy nhiên, resource cache có thời gian revalidation và việc đổi file/cấu hình khi Context đang chạy có thể cần reload tùy loại thay đổi. Trong production, kiểm tra lại lifecycle/configuration sau cập nhật.

## 15. Thiết kế nguồn tài nguyên trong production

### 15.1. Giữ artifact ứng dụng bất biến

Đặt phần lớn HTML, JSP, CSS và JavaScript trong WAR đã build; gắn build version hoặc content hash vào asset nếu cần cache dài hạn. Cấu hình có yếu tố môi trường như host name, secret, chứng chỉ, đường dẫn storage và endpoint backend nên đặt bên ngoài artifact theo quy trình bảo mật.

Không coi PreResources là cơ chế tùy tiện để hotfix mã JSP trên máy production. Nếu cần thay đổi giao diện gấp, nên build và phát hành có version; external override chỉ nên dùng khi có chính sách cụ thể và cơ chế rollback/audit.

### 15.2. Chỉ mount nguồn ngoài cho use case rõ ràng

Những tình huống có thể phù hợp:

- Tập ảnh công khai được đội nội dung quản lý và mount read-only.
- Bộ tài nguyên fallback do nhiều ứng dụng dùng chung.
- Tài nguyên tĩnh phát sinh từ pipeline riêng có kiểm soát version.
- Lớp filesystem mô phỏng hoặc custom resource provider đã được kiểm thử.

Nếu nội dung thay đổi liên tục, nhiều node cần đồng bộ và truy cập public quy mô lớn, object storage hoặc CDN thường dễ quản lý hơn một directory mount riêng lẻ trên từng Tomcat node.

### 15.3. Chọn lớp cache đúng

| Loại nội dung | Cache phù hợp |
|---|---|
| CSS/JS có content hash trong tên | Browser/CDN cache dài hạn theo version |
| HTML/JSP động chứa dữ liệu người dùng | Cache có phân quyền hoặc không cache tùy chính sách |
| Static file nhỏ được đọc nhiều lần từ WAR/JAR | WebResourceRoot cache có thể giúp giảm lookup |
| File upload hoặc nội dung người dùng thay đổi | Storage riêng, cache invalidation và access control tường minh |
| Template/config file server-side | Đọc/parse một lần có kiểm soát nếu phù hợp, quản lý invalidation/lifecycle |

Không tăng tài nguyên cache server để “sửa” một response HTTP bị browser cache sai chính sách. Cần xác định cache nào đang giữ bản cũ.

## 16. Thực hành có kiểm chứng

### Bài tập 1: Dự đoán thứ tự ưu tiên

Cho bốn nguồn cùng cung cấp `/assets/logo.svg`: Pre có A, Main có B, Jar có C, Post có D. Hãy dự đoán file nào được chọn. Sau đó lần lượt xóa A và B trong môi trường test, giải thích vì sao nguồn được chọn thay đổi và trường hợp một file ở Pre che directory ở Main.

### Bài tập 2: Mount directory bằng PostResources

Tạo directory kiểm thử:

~~~text
/srv/orders/shared-assets/
└── logo.svg
~~~

Khai báo `DirResourceSet` với `base` trỏ tới directory trên, `webAppMount="/media"` và `internalPath="/"`. Deploy WAR vào context `/orders` và kiểm tra:

~~~bash
curl -I http://127.0.0.1:8080/orders/media/logo.svg
~~~

Thêm file `media/logo.svg` vào MainResources trong một bản WAR thử nghiệm để xác nhận thứ tự ưu tiên Main trước Post. Ghi kết quả HTTP status, nội dung và resource source dự kiến.

### Bài tập 3: Đóng gói static asset vào JAR

Tạo một JAR có `META-INF/resources/widgets/widget.css` và đặt trong `WEB-INF/lib`. Khi ứng dụng khởi động, yêu cầu:

~~~text
/orders/widgets/widget.css
~~~

Sau đó cố tình chuyển file sang `META-INF/widget.css` trong JAR và quan sát lỗi. Giải thích vì sao tên và cấp thư mục ảnh hưởng việc Tomcat đưa resource vào JarResources.

### Bài tập 4: So sánh resource API

Đặt:

~~~text
/WEB-INF/templates/receipt.txt
/WEB-INF/classes/com/example/orders/messages.properties
~~~

Đọc file thứ nhất bằng `ServletContext.getResourceAsStream()`, file thứ hai bằng `Class.getResourceAsStream()`. Sau đó thử `getRealPath()` khi deploy bằng packed WAR và exploded WAR, ghi lại trường hợp path có thể bằng null.

### Bài tập 5: Phân biệt server cache và browser cache

Deploy một file `app.123.css` có fingerprint, đo HTTP response headers qua curl và cấu hình browser/CDN cache. Sau đó đổi content và tên file sang `app.124.css`. So sánh kết quả với trường hợp giữ nguyên URL nhưng đổi nội dung trên disk; xác định tầng cache nào có thể giữ bản cũ.

### Bài tập 6: Khảo sát JSP và WEB-INF

Đặt `order-detail.jsp` dưới `WEB-INF/views`; xác minh GET trực tiếp đến URL tương ứng không trả nội dung JSP. Viết một Servlet forward tới JSP rồi kiểm tra response. So sánh hành vi khi JSP bị đặt sai path hoặc khi có lỗi compile của Jasper.

## 17. Checklist trước khi phát hành

- Xác định Context path và `docBase` của ứng dụng.
- Xác minh cấu trúc WAR và vị trí `WEB-INF`, `META-INF`, `WEB-INF/lib`.
- Phân biệt web root, classpath resource và resource đóng gói trong JAR.
- Dùng `ServletContext` cho resource thuộc webapp khi cần portable và hỗ trợ packed WAR.
- Không phụ thuộc mặc định `getRealPath()` có giá trị filesystem.
- Nếu cấu hình Pre/Post, ghi rõ `base`, `webAppMount`, `internalPath` và lý do mount.
- Kiểm tra collision giữa các source; tránh duplicate public path giữa các JAR.
- Giữ `allowLinking=false`, đặc biệt trên Windows và filesystem không phân biệt case.
- Không mount secret, config nội bộ hoặc directory upload vào public web root.
- Dùng `readOnly`, quyền filesystem và chính sách DefaultServlet đúng cấp.
- Đóng mọi stream và resource handle; theo dõi leak khi reload/redeploy.
- Phân biệt `cacheTtl` của Tomcat với HTTP Cache-Control, CDN và browser cache.
- Đo cache memory và JAR scanning trước khi điều chỉnh hiệu năng.
- Smoke test static asset, JSP, classpath resource và resource ngoài trên từng môi trường.
- Lưu checksum artifact cùng external config version để biết bản tài nguyên nào đang được phục vụ.

## 18. Ghi nhớ

`WebResourceRoot` là lớp trừu tượng nội bộ Tomcat quản lý **tập hợp tài nguyên của một web application**. `StandardRoot` có thể kết hợp MainResources từ WAR hoặc thư mục triển khai với PreResources, JarResources, PostResources và ClassResources phục vụ classloader. Thứ tự ưu tiên giải thích vì sao hai file cùng web path có thể cùng tồn tại nhưng chỉ một bản được trả về.

**Đừng đồng nhất ba khái niệm:** file vật lý trong WAR/JAR, đường dẫn resource tương đối Context, và URL HTTP có thêm context path. `ServletContext.getResourceAsStream` tìm tài nguyên webapp; Java classloader resource API tìm classpath resources; Jasper/JSP Servlet và DefaultServlet sử dụng những cơ chế phù hợp để dịch JSP hoặc phục vụ static file.

Khi xử lý sự cố, hãy đi từ Context path và request mapping, tới cấu trúc archive, cấu hình Pre/Main/Jar/Post, quyền truy cập và cache từng lớp. Khi mở rộng nguồn bằng resource set, chỉ mount directory đã được phép công khai, kiểm soát override và giữ lifecycle của artifact/redeploy có thể truy vết.

## Tài liệu tham khảo

- [Apache Tomcat – The Resources Component](https://tomcat.apache.org/tomcat-11.0-doc/config/resources.html): các thuộc tính StandardRoot, resource sets, thứ tự tìm kiếm, cache và `allowLinking`.
- [Apache Tomcat – WebResourceRoot API](https://tomcat.apache.org/tomcat-11.0-doc/api/org/apache/catalina/WebResourceRoot.html): hợp đồng tra cứu web resource và classloader resource.
- [Apache Tomcat – WebResourceSet API](https://tomcat.apache.org/tomcat-11.0-doc/api/org/apache/catalina/WebResourceSet.html): thao tác trên nguồn resource, phạm vi static/classloader và read-only.
- [Apache Tomcat – Default Servlet Reference](https://tomcat.apache.org/tomcat-11.0-doc/default-servlet.html): phục vụ static file, listings, readonly và sendfile.
- [Apache Tomcat – Application Developer's Guide: Deployment](https://tomcat.apache.org/tomcat-11.0-doc/appdev/deployment.html): layout WAR, WEB-INF/classes và WEB-INF/lib.

Các đường dẫn tài liệu trên tham chiếu nhánh Tomcat 11 tại thời điểm biên soạn; ví dụ API, default value và XML configuration cần được đối chiếu với phiên bản Tomcat và Servlet/Jakarta Servlet thực tế mà ứng dụng đang chạy.
