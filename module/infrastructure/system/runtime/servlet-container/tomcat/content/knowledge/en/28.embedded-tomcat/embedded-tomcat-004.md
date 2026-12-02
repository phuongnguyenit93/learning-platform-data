# Thiết lập base directory và tài nguyên ứng dụng

Khi chạy **Apache Tomcat nhúng (embedded Tomcat)**, ứng dụng Java tự tạo và điều khiển Tomcat qua API thay vì nhất thiết cài một server Tomcat độc lập rồi sao chép WAR vào thư mục webapps. Cách triển khai này phổ biến trong ứng dụng có hàm main(), service đóng gói executable JAR, bài kiểm thử tích hợp và các framework như Spring Boot. Dù hình thức khởi động thay đổi, Tomcat vẫn cần nơi đặt dữ liệu làm việc và một **web application Context** có thể tìm thấy Servlet, static resources, cấu hình và thư viện.

Hai khái niệm bị nhầm nhiều nhất:

- **Base directory (Tomcat instance base):** nơi Tomcat lấy mặc định cho một số đường dẫn vận hành của container, đặc biệt những thư mục làm việc. Trong API embedded thường được chọn bằng Tomcat.setBaseDir(...).
- **Document base (docBase) của Context:** nguồn tài nguyên cho một web application, thường là thư mục webapp đã bung hoặc WAR. Nó **không phải** toàn bộ base directory của Tomcat.

Nếu dùng nhầm hai đường dẫn, các lỗi thường gặp là 404 với CSS/JavaScript, không nạp được WEB-INF/web.xml hoặc Servlet class, file tạm ghi vào thư mục không có quyền, nhầm thư viện giữa các webapp, hoặc vô tình công khai file cấu hình. Những lỗi này có thể chỉ lộ ra sau khi đổi working directory, đóng gói JAR, chạy trong container hoặc deploy trên production.

Bài thuộc chương **Tomcat nhúng** của module **RUNTIME_SERVLET_CONTAINER_TOMCAT**. Mục tiêu là hiểu và thực hành thiết lập base directory, Context/docBase, nguồn tài nguyên web, classpath, thư mục làm việc, quyền hệ điều hành và vòng đời của tài nguyên trong Apache Tomcat. Ví dụ hướng tới **Tomcat 10.1 / namespace Jakarta Servlet** và cần đối chiếu API đúng phiên bản; Tomcat 9 dùng javax.servlet, còn các nhánh mới dùng jakarta.servlet. Ghi chú bổ sung (SPECIAL_NOTE) không có, nên nội dung giữ trong phạm vi bài và kiến trúc Tomcat.

## 1. Vì sao Tomcat nhúng vẫn cần hệ thống thư mục?

Embedded không đồng nghĩa mọi tài nguyên nằm trong một classpath đơn giản. Tomcat có các thành phần quen thuộc: **Server → Service → Engine → Host → Context**, Connector nhận HTTP, web application có Servlet mapping, classloader và resource root.

~~~mermaid
flowchart TD
    M["main() của ứng dụng Java"] --> T["new Tomcat()"]
    T --> B["setBaseDir: instance base / work / temp"]
    T --> H["Host: appBase và Context"]
    H --> C["Context: contextPath + docBase"]
    C --> R["WebResourceRoot: WAR, thư mục, resource JAR, overlays"]
    C --> S["Servlets / Filters / Listeners"]
    S --> L["WEB-INF/classes và WEB-INF/lib"]
    C --> W["Context workDir và tempdir"]
    T --> P["Connector: HTTP/TLS/threads"]
    P --> C
~~~

Tomcat có thể không cần server.xml hay một cấu trúc CATALINA_HOME đầy đủ để chạy embedded, nhưng **các khái niệm Host, Context, WebResourceRoot và thư mục work vẫn tồn tại**. Cấu hình hợp lệ phải phân biệt nguồn code/tài nguyên đóng gói với dữ liệu runtime cần ghi.

### Bốn loại đường dẫn quan trọng

| Loại | Ví dụ | Vai trò | Có nên gộp? |
|---|---|---|---|
| Tomcat base directory | /var/lib/orders/tomcat | Không gian dữ liệu/runtime của instance | Tách theo instance |
| Host appBase | /opt/orders/webapps | Vị trí triển khai ứng dụng dưới Host khi cần | Không nhất thiết bằng baseDir |
| Context docBase | /opt/orders/app-web | Gốc tài nguyên của một web application | Không đặt bằng thư mục chứa secret |
| Context work/temp | /var/lib/orders/tomcat/work, thư mục temp của Context | Tệp tạm, nội dung tạo trong lúc chạy, JSP work files nếu dùng | Tách khỏi tài nguyên public và dữ liệu bền vững |

**Không suy ra một URL từ đường dẫn vật lý.** Context path /orders xác định prefix HTTP, còn docBase /opt/orders/app-web là nguồn file bên trong webapp. Không có quy tắc rằng hai chuỗi này phải cùng tên.

## 2. Tomcat.setBaseDir có ý nghĩa gì?

API org.apache.catalina.startup.Tomcat.setBaseDir(String) chọn **base directory cho embedded Tomcat**. Tomcat dùng giá trị này để thiết lập vị trí mặc định cho những thư mục khác, chẳng hạn work. Theo tài liệu API, đây nên là **một trong những lời gọi đầu tiên**, trước khi khởi tạo và cấu hình sâu các thành phần phụ thuộc đường dẫn.

~~~java
import org.apache.catalina.startup.Tomcat;

Tomcat tomcat = new Tomcat();
tomcat.setBaseDir("/var/lib/orders/tomcat");
tomcat.setPort(8080);
~~~

Đừng hiểu setBaseDir như lệnh “chỉ định vị trí WAR”. Đường dẫn WAR/thư mục webapp được cung cấp riêng khi gọi addWebapp hoặc addContext.

Nếu không gọi setBaseDir, embedded Tomcat có cơ chế chọn giá trị dự phòng dựa trên các thuộc tính như catalina.base, catalina.home và những mặc định khác tùy phiên bản. Hệ quả là chạy từ IDE, Maven test, systemd hoặc container có thể sinh work/temp ở nơi khác nhau. **Khai báo baseDir tường minh giúp kết quả nhất quán và dễ vận hành hơn.**

### CATALINA_HOME, CATALINA_BASE và biến môi trường

Trong Tomcat truyền thống:

- **CATALINA_HOME** thường chỉ nơi cài đặt binary/library được dùng chung.
- **CATALINA_BASE** thường chỉ nơi cấu hình, webapps và dữ liệu của một instance.

Khi dùng API nhúng, những khái niệm này có thể được triển khai bằng cấu hình Java và đường dẫn runtime thay vì dựa hoàn toàn vào shell script. **Giá trị truyền vào setBaseDir không tự cài Tomcat distribution, không thay mọi biến môi trường và không tự tạo một WAR.**

Ứng dụng/framework có thể chọn đường dẫn bằng property riêng; cần kiểm tra nó có thực sự gọi API Tomcat đúng thời điểm không. Không thay đồng thời system property, biến môi trường và cấu hình framework rồi không biết nguồn nào có hiệu lực.

## 3. Chọn đường dẫn tuyệt đối và khả năng ghi

Ví dụ một layout cho ứng dụng chạy với service account orders:

~~~text
/opt/orders/
  app-web/                 # webapp static/docBase, read-only
    index.html
    assets/
    WEB-INF/
      web.xml
      classes/
      lib/
  app.jar                  # code khởi động embedded Tomcat
/var/lib/orders/
  tomcat/                  # writable runtime base
    work/
    temp/
  uploads-private/         # dữ liệu riêng, không mount làm public webroot
/etc/orders/
  app-config.yml           # bảo mật bằng file permissions
~~~

Đây là **layout minh họa**, không phải cây thư mục mà Tomcat chắc chắn sẽ tự tạo nguyên vẹn. Ứng dụng hoặc quá trình provision phải chuẩn bị các đường dẫn cần thiết.

Nguyên tắc:

1. Chọn absolute path ổn định, không phụ thuộc user.dir hoặc một working directory tùy ý.
2. Tách **thư mục runtime cần ghi** khỏi **docBase có thể đọc công khai một phần**.
3. Tách secret, private uploads, database files và persistent storage khỏi webroot.
4. Service account chỉ được cấp quyền đọc/ghi tối thiểu trên từng directory.
5. Tránh thư mục dùng chung không kiểm soát giữa nhiều Tomcat instances hoặc nhiều tenants.
6. Trong container, hiểu rõ đường dẫn nằm ở read-only image layer, writable layer, emptyDir hay persistent volume.
7. Không dọn work/temp khi instance vẫn chạy trừ khi runbook của đúng ứng dụng cho phép.

### Chuẩn bị thư mục bằng Java

~~~java
import java.nio.file.Files;
import java.nio.file.Path;

Path baseDir = Path.of("/var/lib/orders/tomcat").toAbsolutePath().normalize();
Path webRoot = Path.of("/opt/orders/app-web").toAbsolutePath().normalize();

Files.createDirectories(baseDir);
if (!Files.isDirectory(webRoot)) {
    throw new IllegalStateException("Web root does not exist: " + webRoot);
}
~~~

Đối với baseDir, việc Files.createDirectories không tự bảo đảm quyền file an toàn. Provisioning cần tạo owner/group/ACL phù hợp và kiểm tra writable location thực tế. Đối với webRoot, yêu cầu tồn tại trước khi gọi addWebapp giúp tránh lỗi khó chẩn đoán. **Không tự chấp nhận một đường dẫn webRoot do HTTP client truyền vào**; nguồn đường dẫn phải đến từ cấu hình đáng tin cậy.

### Tại sao không dùng System.getProperty("user.dir") như một hằng số?

user.dir có thể khác khi:

- Chạy từ IDE hoặc terminal.
- Chạy bằng service manager/systemd.
- Đóng gói executable JAR rồi khởi động từ thư mục khác.
- Chạy trong Docker/Kubernetes với WORKDIR tùy biến.
- Thực thi test trong temporary directory.

Relative path như ./webapp có thể là file tồn tại ở IDE nhưng không tồn tại trên server. **Chọn absolute path hoặc resolve tương đối từ một application home đáng tin cậy**, sau đó normalize và xác minh tồn tại/owner/quyền.

## 4. Context path, docBase và Host appBase

Ba thuộc tính mô tả các lớp khác nhau:

~~~text
Tomcat instance:
  baseDir = /var/lib/orders/tomcat

Host:
  appBase = /opt/orders/webapps

Web application Context:
  contextPath = /orders
  docBase     = /opt/orders/app-web

Request:
  GET http://localhost:8080/orders/assets/main.css
                                  |
                                  v
                          app-web/assets/main.css
~~~

**contextPath** là đường URL của ứng dụng. Root context thường dùng chuỗi rỗng "" trong API. **docBase** là nơi Tomcat tìm nội dung của một Context, thường là thư mục webapp hoặc WAR; nó không phải một path để ghép trực tiếp với contextPath. **Host appBase** là thư mục triển khai mặc định của Host, có ý nghĩa khi auto deployment hoặc một số API dựa vào Host.

Khi gọi addWebapp(String contextPath, String docBase), tài liệu Tomcat 10.1 yêu cầu docBase là **đường dẫn tuyệt đối và đang tồn tại** cho ứng dụng tương ứng. Trong cấu hình Context từ XML hoặc trong các API khác, một số đường dẫn tương đối có quy tắc resolve theo Host appBase, nhưng không nên suy rằng mọi overload API dùng cùng quy tắc. Với embedded code, ưu tiên absolute normalized path.

| Điều muốn làm | API/khái niệm | Không nhầm với |
|---|---|---|
| Chọn runtime instance base | Tomcat.setBaseDir(...) | Chọn WAR |
| Chọn HTTP port | Tomcat.setPort(...) hoặc Connector cụ thể | Chọn webroot |
| Đăng ký WAR/webapp có cấu hình Servlet chuẩn | Tomcat.addWebapp(...) | Tạo thư mục base |
| Tạo Context tối giản rồi đăng ký Servlet thủ công | Tomcat.addContext(...) | Đầy đủ xử lý cấu hình webapp |
| Chọn nơi triển khai tự động của Host | Host.setAppBase(...) | Context path |
| Cấu hình nguồn tài nguyên bổ sung | Context.setResources(WebResourceRoot) | Classpath toàn JVM |
| Chọn vùng work cụ thể của Context | Context.setWorkDir(...) | Thư mục chứa dữ liệu nghiệp vụ bền vững |

**Lưu ý về auto-deployment:** nếu vừa tự đăng ký webapp bằng Java vừa để Host quét cùng tài nguyên trong appBase, có thể sinh cấu hình trùng/không mong đợi. Phân biệt mode quản lý deployment và cấu hình Host theo quy trình rõ ràng.

## 5. addWebapp và addContext không tương đương

Embedded Tomcat cung cấp hai cách phổ biến:

**Tomcat.addWebapp(...)**

- Hướng tới triển khai một web application theo cấu trúc Servlet/Jakarta EE thông thường.
- Xử lý web.xml của ứng dụng, web fragments, ServletContainerInitializer và các thành phần deployment theo API/phiên bản.
- Theo tài liệu Tomcat, có thể áp dụng cấu hình tương đương default web.xml cho ứng dụng, trừ khi được thay đổi bằng thiết lập tương ứng.
- Phù hợp cho WAR hoặc exploded webapp có static assets, Servlet annotations, filters, listeners hoặc JSP khi bổ sung dependencies cần thiết.

**Tomcat.addContext(...)**

- Tạo Context tối giản để gắn Servlet/Mapping theo chương trình.
- Không mặc nhiên mang toàn bộ xử lý web.xml/default webapp configuration như addWebapp.
- Phù hợp cho embedded demo, test hoặc một service nhỏ kiểm soát mọi mapping.
- Nếu cần static file serving, phải **kiểm tra DefaultServlet được đăng ký/mapping hay chưa**; đừng giả định có chỉ vì đã đặt docBase.

Sự khác biệt này giải thích lỗi thường gặp: copy code từ ví dụ addWebapp sang addContext, vẫn có /WEB-INF/... và /assets/... nhưng request trả 404 vì default servlet mapping không tồn tại.

### Khi nào dùng cách nào?

| Trường hợp | Điểm xuất phát hợp lý |
|---|---|
| Có WAR/exploded webapp và web.xml hoặc Servlet annotations | addWebapp |
| Cần mô phỏng deploy WAR gần Tomcat truyền thống | addWebapp |
| Chỉ có một Servlet, cấu hình hoàn toàn bằng code | addContext + addServlet/mapping |
| Muốn kiểm soát chính xác overlay resource bên ngoài | Cả hai đều được, cần cấu hình WebResourceRoot tường minh |
| Có JSP | addWebapp thường tiện, nhưng cần JSP engine/dependencies tương ứng |
| Executable JAR với framework quản lý embedded Tomcat | Dùng API/config của framework, tránh tạo thêm Tomcat instance trùng |

## 6. Ví dụ hoàn chỉnh: chạy static web application qua addWebapp

Giả sử một ứng dụng nhỏ có file trên ổ đĩa:

~~~text
/opt/orders/app-web/
  index.html
  assets/
    main.css
  WEB-INF/
    web.xml
~~~

Chương trình Java dưới đây khởi động Tomcat 10.1 embedded, đặt base directory riêng, rồi nạp web application tại Context path /orders.

~~~java
package com.example.orders;

import java.nio.file.Files;
import java.nio.file.Path;
import org.apache.catalina.Context;
import org.apache.catalina.startup.Tomcat;

public final class EmbeddedOrdersServer {
    public static void main(String[] args) throws Exception {
        Path base = Path.of("/var/lib/orders/tomcat")
                        .toAbsolutePath().normalize();
        Path docBase = Path.of("/opt/orders/app-web")
                           .toAbsolutePath().normalize();

        Files.createDirectories(base);
        if (!Files.isDirectory(docBase)) {
            throw new IllegalStateException("Missing webapp: " + docBase);
        }

        Tomcat tomcat = new Tomcat();
        tomcat.setBaseDir(base.toString());  // Đặt sớm.
        tomcat.setPort(8080);
        Context context = tomcat.addWebapp("/orders", docBase.toString());

        // Buộc khởi tạo Connector mặc định trong các cấu hình embedded
        // dựa trên Tomcat helper API.
        tomcat.getConnector();

        Runtime.getRuntime().addShutdownHook(new Thread(() -> {
            try {
                tomcat.stop();
                tomcat.destroy();
            } catch (Exception ex) {
                System.err.println("Unable to stop embedded Tomcat cleanly");
            }
        }, "embedded-tomcat-shutdown"));

        tomcat.start();
        System.out.println("Serving /orders on port 8080");
        tomcat.getServer().await();
    }
}
~~~

Ở đây biến context cho phép cấu hình thêm resource root, servlet/filter hoặc logging theo nhu cầu. Trong bài demo nó chưa được dùng để chỉnh cấu hình; có thể bỏ biến và chỉ gọi tomcat.addWebapp(...) khi không cần customization. Hàm getConnector() bảo đảm Connector mặc định được tạo theo hành vi helper API; tự tạo Connector riêng phải cấu hình và gắn vào Service đúng cách. Cần kiểm tra đường dừng lifecycle nếu application hoặc framework đã tự có shutdown management để tránh stop/destroy trùng.

**Đây là ví dụ vận hành cục bộ, chưa phải mẫu production có TLS, auth, giới hạn thread/connection, monitoring và graceful drain đầy đủ.** Không mở public port 8080 trên máy production chỉ vì demo truy cập được. Có thể bind riêng interface loopback/private và để proxy TLS phía trước theo kiến trúc đã phê duyệt.

### Gợi ý cấu hình Maven

Nếu tự viết embedded Java server trên Tomcat 10.1, có thể dùng dependency core có version cụ thể trùng nhau trong toàn bộ các Tomcat modules:

~~~xml
<dependency>
    <groupId>org.apache.tomcat.embed</groupId>
    <artifactId>tomcat-embed-core</artifactId>
    <version>10.1.61</version>
</dependency>
~~~

Version trên là **minh họa một phiên bản của nhánh 10.1**, không có nghĩa đó là bản mới nhất hoặc nên pin phiên bản này cho production. Cần dùng bản vá phù hợp và đồng bộ nếu có tomcat-embed-jasper, tomcat-embed-websocket hay các component Tomcat khác. Java platform/Jakarta Servlet namespace phải tương thích nhánh đang dùng.

Trong ứng dụng **thật sự nhúng Tomcat và tự khởi động nó**, dependency runtime của Tomcat phải có mặt trên classpath khi chạy. Không lấy quy tắc scope provided của WAR deploy lên external Tomcat rồi áp dụng máy móc cho standalone executable JAR.

### Kiểm thử kết quả

~~~bash
curl -i http://127.0.0.1:8080/orders/index.html
curl -i http://127.0.0.1:8080/orders/assets/main.css
curl -i http://127.0.0.1:8080/orders/no-such-file.css
~~~

Hai URL đầu dự kiến trả 200 khi file tồn tại và DefaultServlet/route hoạt động; URL cuối phải trả 404 theo cấu hình thông thường. Nếu request không đến process, kiểm tra Connector/network; nếu tới nhưng 404, kiểm tra Context path, default servlet mapping, docBase và Host routing. Không dùng HTTP 200 từ một health endpoint để kết luận toàn bộ static resources đã sẵn sàng.

## 7. Ví dụ khác: addContext với Servlet đăng ký thủ công

Khi chỉ muốn một API/Servlet nhỏ và **không cần xử lý web.xml hoặc web fragments**, addContext là lựa chọn đơn giản hơn. Ví dụ:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.apache.catalina.Context;
import org.apache.catalina.startup.Tomcat;

public final class EmbeddedHealthServer {
    public static void main(String[] args) throws Exception {
        Path base = Files.createTempDirectory("tomcat-health-base-");
        Path emptyDocBase = Files.createTempDirectory("tomcat-health-docbase-");

        Tomcat tomcat = new Tomcat();
        tomcat.setBaseDir(base.toAbsolutePath().toString());
        tomcat.setPort(8080);

        Context context =
            tomcat.addContext("", emptyDocBase.toAbsolutePath().toString());
        Tomcat.addServlet(context, "health", new HttpServlet() {
            @Override
            protected void doGet(HttpServletRequest request,
                                 HttpServletResponse response)
                    throws IOException {
                response.setContentType("text/plain;charset=UTF-8");
                response.getWriter().println("ok");
            }
        });
        context.addServletMappingDecoded("/health", "health");

        tomcat.getConnector();
        try {
            tomcat.start();
            tomcat.getServer().await();
        } finally {
            tomcat.stop();
            tomcat.destroy();
        }
    }
}
~~~

Kết quả:

~~~text
GET http://localhost:8080/health  -> 200, body "ok"
~~~

Đoạn này chủ yếu minh họa **addContext + addServlet + mapping**. Hai temporary directories được tạo qua createTempDirectory, nhưng ví dụ **không tự xóa chúng** khi dừng; đây là lý do không dùng thử nghiệm này nguyên dạng làm service chạy liên tục. Trong integration test, hãy dùng cơ chế teardown an toàn và xóa đúng đường dẫn do test đã tạo **sau** khi Tomcat dừng hoàn toàn. Không quét xóa một base directory dùng chung.

**Vì sao /assets/logo.svg có thể 404 trong cùng Context?** addContext không mặc nhiên thêm toàn bộ DefaultServlet/default web.xml behavior. Khi cần phục vụ static resource từ emptyDocBase hoặc một webroot khác, hãy chủ động đăng ký DefaultServlet/mapping hoặc chuyển sang addWebapp.

### Khai báo DefaultServlet tường minh nếu chọn addContext

~~~java
import org.apache.catalina.Wrapper;
import org.apache.catalina.servlets.DefaultServlet;

Wrapper defaultServlet =
    Tomcat.addServlet(context, "default", new DefaultServlet());
defaultServlet.setLoadOnStartup(1);
context.addServletMappingDecoded("/", "default");
~~~

Thực hiện việc này **trước tomcat.start()** và chỉ khi Context chưa có mapping default tương đương. DefaultServlet cung cấp static resources qua WebResourceRoot của Context; không có nghĩa mọi đường trên filesystem sẽ được public. Kiểm tra resource path, MIME, directory listing, filtering và chính sách bảo mật trên request thật.

## 8. Cấu trúc web application và những vị trí đặc biệt

Với một exploded webapp theo Servlet specification:

~~~text
/opt/orders/app-web/
  index.html
  public/
    app.css
    app.js
    logo.svg
  WEB-INF/
    web.xml
    classes/
      com/example/orders/OrderServlet.class
      application.properties
    lib/
      helper-library.jar
  META-INF/
    context.xml
~~~

| Đường dẫn trong webapp | Vai trò | Phục vụ trực tiếp qua URL? |
|---|---|---|
| /index.html, /public/app.css | Nội dung công khai nếu DefaultServlet và security mapping cho phép | Có thể |
| /WEB-INF/web.xml | Cấu hình deployment descriptor | **Không** là file public |
| /WEB-INF/classes/... | Compiled application classes và classpath resources | **Không** là URL public |
| /WEB-INF/lib/*.jar | Thư viện webapp và resource JARs | **Không** là URL tải JAR trực tiếp |
| /META-INF/context.xml | Cấu hình Context nếu được xử lý | **Không** là file public |

Trong web application chuẩn, container bảo vệ các vùng WEB-INF và META-INF khỏi việc phục vụ trực tiếp theo resource serving rules, nhưng **không có nghĩa mọi tài nguyên bên ngoài hai vùng đó đều an toàn để xuất bản**. File backup, .env, source map hoặc cấu hình có secret ở public/ vẫn có nguy cơ rò rỉ.

### Tài nguyên trong JAR của thư viện

Servlet specification hỗ trợ các static resources đóng gói trong **META-INF/resources/** của JAR nằm trong WEB-INF/lib của webapp. Ví dụ:

~~~text
WEB-INF/lib/widget-ui.jar
  META-INF/resources/widgets/app.css
~~~

Trong một Context có resource processing đúng, tài nguyên có thể được nhìn thấy như **/widgets/app.css**. Điều này khác với việc một JAR ngẫu nhiên nằm trong classpath của executable launcher: Tomcat cần có cách nhận diện JAR là thành phần webapp resources hoặc được framework lập map.

Khi tài nguyên trùng path giữa exploded webroot và resource JAR, thứ tự tìm kiếm/ưu tiên resource sets quyết định nội dung được chọn. Không mong cache hoặc classloader tự giải quyết xung đột tên.

## 9. WebResourceRoot: mô hình tài nguyên của một Context

Tomcat dùng **org.apache.catalina.WebResourceRoot** để đại diện tập tài nguyên của một web application. Một implementation thông dụng là **org.apache.catalina.webresources.StandardRoot**. Nó kết hợp nhiều WebResourceSet theo thứ tự ưu tiên:

1. **Pre resources:** resources được gắn để ưu tiên trước main.
2. **Main resources:** docBase của webapp (WAR hoặc exploded directory).
3. **Resource JARs:** resources JAR theo Servlet specification.
4. **Post resources:** resources bổ sung được tìm sau các nguồn trên.

~~~mermaid
flowchart TD
    Q["Resource lookup: /assets/app.css"] --> PRE{"Pre resources có file?"}
    PRE -->|Có| RP["Trả tài nguyên từ Pre"]
    PRE -->|Không| MAIN{"Main docBase có file?"}
    MAIN -->|Có| RM["Trả tài nguyên từ Main"]
    MAIN -->|Không| JAR{"Resource JAR có file?"}
    JAR -->|Có| RJ["Trả tài nguyên từ JAR"]
    JAR -->|Không| POST{"Post resources có file?"}
    POST -->|Có| RPOST["Trả tài nguyên từ Post"]
    POST -->|Không| NOTFOUND["404 / no resource"]
~~~

Sơ đồ lược giản cách **resource lookup**; không thay thế các quy tắc classloading, Servlet mapping hoặc quyền truy cập. Một Servlet map trùng /assets/* có thể xử lý URL theo logic riêng, nên không thể kết luận đường nào trả file chỉ từ thứ tự WebResourceSet.

### Vì sao overlay cần kiểm soát?

PreResource có thể **che** một resource cùng path trong WAR. Điều này tiện cho overrides trong test hoặc static assets cấu hình bên ngoài, nhưng cũng khiến hai node có nội dung khác nhau dù dùng cùng WAR. PostResource thường an toàn hơn khi chỉ muốn bổ sung các tệp còn thiếu, vì không ưu tiên ghi đè tài nguyên main.

Không mount một thư mục chứa secret, private uploads hoặc cấu hình vận hành vào đường URL công khai. **Mount được filesystem không có nghĩa nên publish qua HTTP.**

## 10. Ví dụ mount thư mục public assets ngoài WAR

Giả sử frontend build được lưu ở:

~~~text
/srv/orders/public-assets/
  app.73cd.js
  styles.42ab.css
~~~

Trong khi webapp gốc nằm ở /opt/orders/app-web. Ta muốn truy cập:

~~~text
http://localhost:8080/orders/assets/app.73cd.js
~~~

Có thể tạo một **DirResourceSet** chỉ mount directory public-assets vào **/assets/** của Context:

~~~java
import java.nio.file.Files;
import java.nio.file.Path;
import org.apache.catalina.Context;
import org.apache.catalina.webresources.DirResourceSet;
import org.apache.catalina.webresources.StandardRoot;

Path assets = Path.of("/srv/orders/public-assets")
                  .toAbsolutePath().normalize();
if (!Files.isDirectory(assets)) {
    throw new IllegalStateException("Missing public assets: " + assets);
}

// context lấy từ tomcat.addWebapp("/orders", docBase)
// trước khi Tomcat được start.
StandardRoot resources = new StandardRoot(context);
resources.addPreResources(
    new DirResourceSet(resources, "/assets", assets.toString(), "/")
);
context.setResources(resources);
~~~

Cách trên sử dụng constructor DirResourceSet(WebResourceRoot root, String webAppMount, String base, String internalPath) của Tomcat. **webAppMount là đường dẫn tương đối bên trong web application**, bắt đầu bằng dấu /; nó không chứa contextPath /orders. Khi app được mount tại /orders, URL có dạng /orders/assets/...

Do dùng **PreResource**, các tệp trong thư mục external có thể ưu tiên hơn tệp cùng path trong Main resources. Nếu muốn cung cấp tài nguyên dự phòng thay vì override, hãy đánh giá addPostResources hoặc ResourceSetType.POST phù hợp.

Điều kiện để thấy file qua HTTP:

1. Context đã có WebResourceRoot được cấu hình **trước start**.
2. Thư mục trên filesystem tồn tại, process có quyền đọc.
3. Context path /orders và DefaultServlet hoặc mapping khác phục vụ URL.
4. Các tầng proxy/security không chặn URL.
5. Không có resource trùng ưu tiên khác làm che nội dung.

Một đường dẫn nằm trong web resource root **không tự được bảo vệ bằng authentication**; phải quyết định rõ nhóm file public và nhóm file cần quyền.

### Dùng StandardRoot.createWebResourceSet

Nếu cần sử dụng API ở mức WebResourceRoot, có thể tạo resource set theo type:

~~~java
import org.apache.catalina.WebResourceRoot;
import org.apache.catalina.webresources.StandardRoot;

StandardRoot root = new StandardRoot(context);
root.createWebResourceSet(
    WebResourceRoot.ResourceSetType.PRE,
    "/assets",
    assets.toUri().toURL(),
    "/"
);
context.setResources(root);
~~~

Tại đây URL phải trỏ đúng directory/file/JAR hỗ trợ và internalPath phải theo cú pháp API, bắt đầu bằng /. Với phiên bản, security và mục tiêu deploy khác nhau, constructor DirResourceSet có thể rõ ràng hơn. **Không cần đồng thời dùng hai ví dụ để mount một thư mục hai lần**.

### Không dùng overlay cho secret

Những kiểu đường dẫn như /etc/orders, /var/lib/orders/uploads-private, /home/service/.ssh hoặc folder chứa keystore không được mount thành tài nguyên web công khai. Nếu cần phục vụ một file riêng tư, hãy thiết kế Servlet/controller có **authorization từng request**, chống path traversal và không cho caller chọn đường filesystem trực tiếp.

## 11. Classpath resource khác ServletContext resource

Một vấn đề thường gặp: code chạy trong IDE nhưng không tìm được template hoặc file cấu hình khi đóng gói JAR/WAR. Nguyên nhân là **tài nguyên webapp và tài nguyên classpath không dùng cùng cơ chế lookup**.

| Nguồn dữ liệu | API tham khảo | Path ví dụ | Phạm vi |
|---|---|---|---|
| Web application resource | ServletContext.getResourceAsStream | /assets/app.css | Tài nguyên theo WebResourceRoot và context |
| Web application resource URL | ServletContext.getResource | /WEB-INF/config.yml | Webapp resource, có thể không là file vật lý |
| Webapp classpath resource | ClassLoader.getResourceAsStream | config/application.yml | WEB-INF/classes hoặc JAR theo webapp classloader |
| Java class resource | SomeClass.getResourceAsStream | /config/application.yml | Java resource lookup theo class/package |
| External config file | Files.newInputStream | /etc/orders/app-config.yml | OS filesystem, không cần public webroot |

Ví dụ đọc một static web resource:

~~~java
import jakarta.servlet.ServletContext;
import java.io.IOException;
import java.io.InputStream;

public byte[] readWebResource(ServletContext context) throws IOException {
    try (InputStream in = context.getResourceAsStream("/assets/app.css")) {
        if (in == null) {
            throw new IOException("Web resource not found");
        }
        return in.readAllBytes(); // Demo: chỉ dùng với file nhỏ có giới hạn.
    }
}
~~~

Đường dẫn của ServletContext resource thường **bắt đầu bằng /** tính từ gốc web application, không dùng /orders/assets/... vì /orders là contextPath của URL HTTP bên ngoài.

Ví dụ đọc classpath resource từ webapp classloader:

~~~java
import java.io.IOException;
import java.io.InputStream;

public byte[] readClasspathConfig() throws IOException {
    ClassLoader loader = getClass().getClassLoader();
    try (InputStream in = loader.getResourceAsStream("config/example.yml")) {
        if (in == null) {
            throw new IOException("Classpath resource not found");
        }
        return in.readAllBytes(); // Demo: chỉ dùng với file có giới hạn.
    }
}
~~~

Khi đóng gói Maven, src/main/resources thường được đặt vào classpath output hoặc bên trong JAR, nhưng vị trí cuối cùng còn phụ thuộc packaging plugin/framework. **Tài nguyên trong executable JAR không mặc nhiên là một File trên filesystem** và không thể lấy một URI jar:... rồi gọi Path.of(...) theo cách áp dụng cho file:.

### Đừng dựa vào getRealPath luôn có giá trị

ServletContext.getRealPath(...) có thể trả null khi ứng dụng chạy trực tiếp từ WAR hoặc một resource không tồn tại dưới dạng file vật lý. Nếu code bắt buộc cần real filesystem path, hãy giải nén/copy vào một location đã kiểm soát theo lifecycle, hoặc sửa API để xử lý InputStream/URL thay vì File.

Một API đọc file nên có **giới hạn kích thước** và đóng stream theo try-with-resources; không dùng readAllBytes cho input không tin cậy hoặc file lớn. Đối với file cấu hình có secret, ưu tiên external config path có ACL và secret management thay vì resource public.

## 12. Nguồn tài nguyên trong executable JAR và nested JAR

Hai cách đóng gói rất khác nhau:

**Exploded webapp / WAR trên filesystem:**

~~~text
/opt/orders/app-web/WEB-INF/classes/...
/opt/orders/app-web/WEB-INF/lib/...
/opt/orders/app-web/assets/...
~~~

**Executable JAR kiểu ứng dụng/framework:**

~~~text
orders-service.jar
  ... các classes và resources của launcher/app ...
  ... các dependency JAR nằm trong archive theo layout plugin ...
~~~

Trong trường hợp thứ hai, layout của Spring Boot hoặc một launcher khác có thể dùng nested JAR và các URL protocol/classloader đặc thù. **Không truyền đường dẫn đến executable JAR như thể nó chắc chắn là WAR có WEB-INF** rồi kỳ vọng addWebapp tự biết mọi resource của launcher.

Có các phương án rõ ràng:

1. **Dùng framework embedded Tomcat integration** vốn biết quy tắc package/classpath của nó.
2. **Đóng gói WAR/exploded webapp chuẩn** và gọi addWebapp với đường dẫn đúng.
3. **Giải nén một bộ static public assets đã kiểm chứng** ra directory tạm/được quản lý, rồi mount bằng WebResourceSet.
4. **Xây resource handler** đọc classpath InputStream để trả HTTP response nếu framework và yêu cầu bảo mật phù hợp.

Chọn một phương án có khả năng repeatable builds, đúng permission, test trước/sau đóng gói và cleanup. Tránh viết code giả định classes nằm tại /target/classes ở production.

### Không copy file ra temp mỗi request

Nếu resource nằm trong JAR, việc giải nén/copy ra filesystem nên diễn ra **một lần theo lifecycle có kiểm soát** hoặc dùng stream handler hiệu quả. Copy trong mỗi HTTP request làm tăng I/O, file descriptor churn, dung lượng temp, rủi ro đồng thời và cleanup khó. Nếu file lớn, cân nhắc immutable external asset store/CDN.

## 13. BaseDir, workDir và temporary directory

Tomcat có thể cần writable work directory để phục vụ các thành phần như JSP compilation hoặc dữ liệu runtime theo implementation; Servlet API cũng có khái niệm **temporary directory của từng web application**. Các loại này không nên bị trộn với nơi lưu tài liệu nghiệp vụ cần tồn tại lâu dài.

Ví dụ định hướng:

~~~text
/var/lib/orders/tomcat/          # instance base
  work/                          # work files do container quản lý
  temp/                          # vùng tạm theo cấu hình/runtime
/var/lib/orders/uploads-private/ # dữ liệu upload được quản lý riêng
~~~

Các tên con work/temp minh họa, không có nghĩa tất cả nhánh embedded Tomcat luôn tạo y hệt cấu trúc này.

### Lấy temporary directory theo Servlet API

~~~java
import jakarta.servlet.ServletContext;
import java.io.File;
import java.nio.file.Path;

File temp = (File) servletContext.getAttribute(ServletContext.TEMPDIR);
if (temp == null) {
    throw new IllegalStateException("ServletContext tempdir unavailable");
}
Path tempPath = temp.toPath();
~~~

ServletContext.TEMPDIR đại diện attribute chuẩn về thư mục tạm của web application, nhưng **không có nghĩa ứng dụng có thể giữ file trong đó bền vững qua restart/redeploy**. Nó cũng không thay cho một upload directory riêng có quota, backup và quyền truy cập.

### Context workDir

Tomcat Context có thuộc tính workDir để chỉ định nơi làm việc của web application khi cần:

~~~java
context.setWorkDir("/var/lib/orders/tomcat/work/orders");
~~~

Điều chỉnh trước khi start và kiểm tra quy tắc directory, permission, cấu hình mặc định của đúng phiên bản. **Không dùng cùng một work directory writable cho hai Context/instances không liên quan**, đặc biệt khi chúng có phiên bản WAR khác nhau.

### Dữ liệu nào cần lưu bền vững?

| Dữ liệu | Nơi hợp lý | Không nên |
|---|---|---|
| Compiled JSP/work artifacts | Work/temp do Tomcat quản lý | Coi là dữ liệu cần backup dài hạn |
| Multipart temp | Thư mục tạm có quota và cleanup | Lưu vĩnh viễn không kiểm soát |
| Hồ sơ upload hợp lệ | Object storage/PV ngoài webroot, có auth | Đặt trong docBase public |
| Secret/keystore | Secret store hoặc thư mục riêng có ACL | Đặt trong web assets/JAR public |
| File cấu hình môi trường | Config path/secret provider được quản trị | Sửa trực tiếp bên trong immutable WAR |
| Static hashed assets | Read-only WAR/image/CDN | Sửa nội dung cùng URL cache immutable |
| Logs | Console/central collector hoặc log directory quản trị | Ghi vô hạn vào exploded WAR |

## 14. Quyền sở hữu và cách xử lý symlink

Resource root có thể truy cập filesystem, nên cần đánh giá **symlink, filesystem mounts, đường dẫn không đáng tin cậy và quyền của service account**.

Ví dụ kịch bản nguy hiểm:

~~~text
/srv/orders/public-assets/config
    -> symlink tới /etc/orders/
~~~

Nếu cho phép theo symlink không được kiểm soát, static serving có thể vô tình công bố file cấu hình hoặc dữ liệu riêng. Tomcat có các tùy chọn bảo vệ/allowLinking cho WebResources tùy phiên bản; không bật allowLinking=true để “sửa 404” mà chưa kiểm tra hậu quả.

### Các nguyên tắc an toàn

- Chọn root directories cố định, owner đáng tin cậy, không world-writable.
- Chỉ mount một directory **được thiết kế để public**, không mount /, /etc hoặc thư mục nhà của service account.
- Kiểm tra symlink và mount tại provisioning, không chỉ normalize chuỗi path.
- Không dùng path từ HTTP request nối thẳng vào Files.newInputStream mà thiếu authorization và chống traversal.
- Thực thi OS file permissions để service chỉ đọc static assets và chỉ ghi vào temp/work cần thiết.
- Khi cho phép external resource write (nếu dùng), hiểu thứ tự resource sets và khả năng ghi đè.
- Bảo vệ WEB-INF/META-INF và tránh mount pre-resources phủ toàn Context mà không review.
- Tắt directory listings nếu không cần; không phơi stack trace hoặc local paths trong response lỗi.

### Không coi Path.normalize là ranh giới bảo mật hoàn chỉnh

Path.normalize xử lý phần tử . và .. ở mức cú pháp, **không tự xác thực** rằng một symlink trong đường dẫn không trỏ ra ngoài root. Nếu ứng dụng cần tự mở file theo user path, phải dùng quy tắc path validation, canonical/real path và cơ chế an toàn đối với symlink/race phù hợp OS, cùng quyền truy cập theo tài khoản.

Các thư mục public assets nên được triển khai bằng pipeline tin cậy thay vì cho end user upload file rồi Tomcat tự serve lại từ cùng đường dẫn mà không kiểm tra loại nội dung.

## 15. Static assets không đồng nghĩa classloader libraries

**Đưa một folder vào WebResourceRoot không tự thêm các JAR Java của nó vào classpath.** Ngược lại, thêm một dependency vào Java classpath không tự làm mọi tài nguyên trong đó truy cập bằng /assets/... qua DefaultServlet.

Một số trường hợp:

| Tình huống | Kết quả kỳ vọng |
|---|---|
| DirResourceSet mount /assets từ directory public | DefaultServlet có thể thấy /assets/*.css |
| JAR nằm ở WEB-INF/lib trong WAR hợp lệ | Webapp classloader có thể nạp classes theo thiết lập |
| JAR có META-INF/resources và được webapp xử lý theo Servlet spec | WebResourceRoot có thể expose tài nguyên public tương ứng |
| JAR nằm chỉ trong launcher classpath riêng | Không tự thành JAR resource của webapp theo mọi kiểu embedded deployment |
| Mount external folder làm PostResource | File có thể xuất hiện ở resource lookup nếu không bị các nguồn ưu tiên che |

Nếu gặp ClassNotFoundException trong khi CSS hoạt động, điều đó thường gợi ý **classloader/dependency packaging** hơn là static resource mapping. Nếu class Java hoạt động nhưng CSS 404, hãy kiểm tra web resource root và DefaultServlet/route. Tránh sửa toàn bộ Java classpath để chữa một URL tĩnh sai.

## 16. Đặt cấu hình đúng thời điểm của vòng đời Tomcat

Embedded Tomcat chịu sự điều phối của chương trình Java, nên **thứ tự cấu hình** là một phần của tính đúng đắn:

~~~mermaid
sequenceDiagram
    participant M as Application main()
    participant F as Filesystem
    participant T as Tomcat
    M->>F: Kiểm tra và tạo base/work dirs cần thiết
    M->>F: Xác minh docBase và external public assets
    M->>T: new Tomcat()
    M->>T: setBaseDir(), setPort(), cấu hình Host
    M->>T: addWebapp() hoặc addContext()
    M->>T: setResources(), Servlet mappings, listeners
    M->>T: getConnector() / cấu hình Connector
    M->>T: start()
    T->>F: Đọc WAR/resources, tạo work files
    M->>T: await() hoặc dùng lifecycle của framework
    M->>T: stop() và destroy() khi shutdown
    T->>F: Giải phóng các runtime resources
~~~

Một số thiết lập phải làm **trước init/start**; thay Context resources hoặc docBase sau khi đã phục vụ traffic không tương đương redeploy và có thể gây trạng thái không nhất quán. Nếu muốn hot reload static assets, cần hiểu cache, resource watch và chiến lược deployment theo đúng nhánh Tomcat.

### Vòng đời tối thiểu

| Giai đoạn | Điều cần có |
|---|---|
| Provision | Đúng baseDir writable, docBase/external assets read-only và ACL |
| Configure | Gắn Host/Context, resources, Servlet/default mappings, Connector |
| Initialize/start | Container load classes, web.xml, listeners/SCIs tùy addWebapp |
| Ready | Endpoint health **và static resource smoke test** đạt |
| Running | Metrics, logging, size/connection limits, cache policy |
| Draining | Không nhận traffic mới, hoàn thành/hủy request đang xử lý |
| Stop/destroy | Đóng Servlet/resources, thread pools, sockets, handles |
| Cleanup | Dọn temp do instance quản lý, **không xóa user data** |

Đừng chỉ đăng ký shutdown hook để chứng minh graceful shutdown đã hoàn thiện. Orchestrator có thời gian termination grace period, proxy cần drain, WebSocket sessions cần chính sách reconnect, và application workers cần được dừng theo thứ tự.

### Thư mục của instance có cần tồn tại sau stop?

Không có quy tắc chung “xóa baseDir sau mỗi shutdown”. Trong integration test, baseDir thường là temporary directory dùng cho một test và có thể xóa sau khi stop/destroy nếu mọi handle đã đóng. Trong production, instance base có thể chứa cấu hình hoặc dữ liệu work được giữ theo chính sách, và phải phân biệt dữ liệu runtime có thể tái tạo với dữ liệu cần giữ/audit.

## 17. Host appBase và chế độ deploy tự động

Một **Host** trong Tomcat sở hữu một hoặc nhiều Context. Nó có appBase dùng cho cơ chế triển khai ứng dụng của Host. Embedded code có thể đăng ký Context bằng Java, nên không nhất thiết cần auto-deploy/quét WAR trong appBase.

Ví dụ cấu hình appBase riêng, nếu đó là yêu cầu của hệ thống:

~~~java
import org.apache.catalina.Host;

Host host = tomcat.getHost();
host.setAppBase("/opt/orders/webapps");
host.setAutoDeploy(false);
host.setDeployOnStartup(false);
~~~

Các phương thức này thuộc cấu hình Host và cần thực hiện trước khi start. Không tự sao chép các giá trị này vào một ứng dụng mà framework đã quản lý deployment, vì app có thể cần cách khởi tạo/Context detection riêng. **Mục tiêu là tránh hai cơ chế cùng deploy một tài nguyên**.

### Vì sao cùng WAR có thể bị deploy hai lần?

Một kịch bản:

1. Code gọi tomcat.addWebapp("/orders", "/opt/orders/webapps/orders.war").
2. Host đang bật cơ chế phát hiện/deploy từ appBase.
3. WAR được nhìn thấy theo cả đường đăng ký chương trình và đường scan mặc định.

Tùy lifecycle/phiên bản, có thể xuất hiện conflict Context name/path, duplicated Context hoặc log deployment bất thường. Hãy chọn đúng một cơ chế làm nguồn sự thật cho deployment, và xác minh danh sách Context thực tế sau khi khởi động.

### addWebapp với URL

Một số overload của Tomcat.addWebapp nhận URL của WAR và **copy WAR vào appBase** trước khi triển khai. Theo tài liệu API Tomcat 10.1, bản sao này **không tự bị xóa** khi Tomcat dừng. Với service chạy nhiều lần, phải kiểm kê asset và retention; nếu không, thư mục appBase có thể tích lũy các WAR cũ.

Không coi bản sao WAR trong appBase là nơi lưu user uploads hoặc database. Tách **deployment artifact** với **runtime state**.

## 18. Framework tự quản embedded Tomcat: trường hợp Spring Boot

Với ứng dụng Spring Boot dùng embedded Tomcat, framework thường tự tạo và cấu hình container; lập trình viên **không cần tự new Tomcat()** trong Application main. Dùng property và customizer được framework hỗ trợ để chọn base directory hoặc context path.

Ví dụ property có mặt trong các nhánh Spring Boot tương ứng:

~~~properties
# Nơi Tomcat nhúng dùng làm base/work theo cấu hình của framework.
server.tomcat.basedir=/var/lib/orders/tomcat

# URL prefix của web application, KHÔNG phải đường tới file.
server.servlet.context-path=/orders
~~~

Giá trị và khả năng cấu hình phải **đối chiếu đúng phiên bản Spring Boot**. Đường dẫn thực của static assets có thể được framework map từ classpath locations như /static hoặc /public; **không nên giả định đó là docBase của Tomcat WebResourceRoot theo cách addWebapp chuẩn**.

### Điều dễ nhầm trong Spring Boot

| Mong muốn | Cần phân biệt |
|---|---|
| Đặt base directory của embedded Tomcat | server.tomcat.basedir nếu framework version hỗ trợ |
| Đổi prefix HTTP của tất cả servlet | server.servlet.context-path |
| Đổi thư mục static resources | Cấu hình static-locations/resource handlers của framework |
| Dùng WAR với embedded hoặc external container | Packaging và startup mode của framework |
| Tạo temp directory cho upload | Multipart/temp config và storage policy |
| Gắn resource ngoài WAR vào Tomcat | Framework customizer/WebResourceRoot khi thực sự cần, kiểm tra lifecycle |

Không sửa trực tiếp đối tượng StandardRoot sau khi Spring Boot đã khởi động và đang phục vụ traffic. Nếu cần tùy biến cấp thấp, sử dụng API hook/callback của framework **trước start**, theo documentation chính xác của phiên bản.

### Cảnh báo về executable JAR

Một executable JAR có layout nested dependencies không phải WAR trên filesystem; dùng File trỏ tới /target/classes/static có thể hoạt động trong IDE nhưng không chạy sau khi đóng JAR. Ưu tiên resource handler của framework hoặc classpath stream. **Không unpack toàn bộ executable JAR vào một thư mục public** để “sửa lỗi 404” vì có thể lộ classes, dependencies hoặc tài nguyên nội bộ.

## 19. Cấu hình JNDI và dữ liệu môi trường

Trong embedded Tomcat, một số tính năng thường thấy ở standalone container có thể không được bật sẵn. Ví dụ Tomcat helper có phương thức **enableNaming()** cho JNDI; theo tài liệu API, JNDI naming bị tắt mặc định cho helper khi chưa bật. Nếu một WAR phụ thuộc java:comp/env và app chuyển từ external Tomcat sang embedded, phải kiểm tra cấu hình và vòng đời naming resources.

~~~java
Tomcat tomcat = new Tomcat();
tomcat.setBaseDir("/var/lib/orders/tomcat");
tomcat.enableNaming();
// Cấu hình Context/resource JNDI theo yêu cầu cụ thể.
~~~

Đoạn này chỉ minh họa **bật khả năng JNDI naming**, chưa cung cấp datasource thực. Một JNDI Resource còn cần cấu hình Resource, factory, driver, credentials và pooling đúng cách; không hardcode password vào Java source hay file WAR public.

Đồng thời lưu ý:

- **External config path** như /etc/orders/app-config.yml là dữ liệu của app, không phải WebResourceRoot public.
- **Temporary upload path** thuộc lifecycle và quota riêng.
- **JNDI resource** thuộc namespace/cấu hình Context và classloader, không phải file static chỉ cần copy vào docBase.
- **Logging config và secrets** không được đặt chung thư mục public assets để “dễ deploy”.

Không trộn các nhu cầu này vào một biến path chung tên APP_HOME nếu mỗi loại tài nguyên có ranh giới bảo mật và vòng đời khác nhau.

## 20. WebResource cache và tài nguyên thay đổi

Tomcat WebResourceRoot có khả năng cache các mục dữ liệu/metadata để tránh phải đọc/tra cứu filesystem hoặc archive quá thường xuyên. Điều này **không đồng nghĩa browser/CDN cache**, cũng không có nghĩa file bên ngoài thay đổi là tất cả worker thấy thay đổi ngay lập tức.

Một số thuộc tính của StandardRoot/WebResourceRoot có thể gồm cachingAllowed, cacheMaxSize, cacheObjectMaxSize và cacheTtl theo phiên bản.

~~~java
import org.apache.catalina.webresources.StandardRoot;

StandardRoot root = new StandardRoot(context);
root.setCachingAllowed(true);
root.setCacheMaxSize(10 * 1024);
root.setCacheTtl(5000);
context.setResources(root);
~~~

Giá trị minh họa; cần kiểm tra **đơn vị và defaults** của Tomcat đang dùng (cacheMaxSize thường được cấu hình theo KiB, cacheTtl theo mili-giây trong tài liệu API tương ứng). Không coi cacheMaxSize=10240 là số byte nếu API quy định KiB.

### Khi cập nhật một file tĩnh

Giả sử public-assets/app.js được thay thế:

- Browser/CDN có thể tiếp tục dùng bản cũ do Cache-Control/max-age, dù Tomcat đã thấy file mới.
- WebResourceRoot có TTL/invalidation riêng.
- Nếu dùng hashed filenames, quy trình release phải tạo URL mới và cập nhật HTML tham chiếu.
- Khi nhiều instances cùng phục vụ, mỗi node có filesystem/resource cache khác nhau nếu deployment không đồng bộ.

Không đẩy đổi nội dung tại cùng URL rồi mong tất cả cache (browser, CDN, WebResourceRoot) ngay lập tức đồng bộ. Đối với assets immutable, dùng version/hash theo nội dung và giữ assets cũ đủ thời gian cho clients còn mở.

### Hiệu năng không phải lý do bật allowLinking

Nếu static resource lookup chậm, tối ưu cache, đóng gói assets hợp lý hoặc đưa assets lên CDN trước khi cân nhắc filesystem linking. Việc bật symlink following hay mount toàn filesystem để rút ngắn đường dẫn thường tăng rủi ro disclosure hơn là giải quyết một bottleneck đã được chứng minh.

## 21. Kiểm thử việc triển khai tài nguyên từ IDE đến production

Một bài test tốt nên chứng minh ứng dụng vẫn tìm thấy tài nguyên **khi working directory thay đổi**, không chỉ khi chạy trong IDE.

### Kiểm tra đường dẫn và HTTP

| Ca kiểm thử | Cách thực hiện | Kỳ vọng |
|---|---|---|
| Base directory xác định | Chạy từ hai working directories khác nhau | Runtime vẫn dùng cùng baseDir đã cấu hình |
| docBase không tồn tại | Truyền một path không có thư mục trước start | Fail-fast với thông điệp rõ ràng |
| Context path | GET /orders/index.html rồi GET /index.html | Chỉ route có contextPath đúng được phục vụ |
| Servlet Mapping | GET endpoint đã map | Gọi đúng Servlet, không bị default servlet che |
| Static assets | GET /orders/assets/app.js | Đúng asset từ resource root đã khai báo |
| Resource overlap | Có cùng filename ở Pre và Main | Hiểu và xác nhận thứ tự ưu tiên |
| Classpath resource | Đọc file từ WEB-INF/classes hoặc resource trong JAR | Hoạt động sau packaging, không cần source folder |
| Resource JAR | Đóng gói META-INF/resources trong WEB-INF/lib | Tài nguyên public theo rules của Servlet spec |
| Webroot protection | GET /orders/WEB-INF/web.xml | Không được trả file nội bộ |
| External secret | Thử URL dẫn tới /etc/orders/app-config.yml | Không truy cập được qua public HTTP |
| Read-only filesystem | Chạy với docBase read-only và baseDir writable | Khởi động và phục vụ file đúng |
| Stop/restart | Dừng rồi khởi động lại cùng cấu hình | Không giữ lock/FD/Context cũ ngoài ý muốn |

### Ví dụ smoke test bằng curl

~~~bash
BASE_URL="http://127.0.0.1:8080/orders"

curl --fail-with-body -i "$BASE_URL/index.html"
curl --fail-with-body -i "$BASE_URL/assets/app.73cd.js"

# Quy tắc bảo vệ WEB-INF phải tiếp tục có hiệu lực.
curl -i "$BASE_URL/WEB-INF/web.xml"

# Một đường không tồn tại phải không trả một resource tùy ý.
curl -i "$BASE_URL/assets/unknown-file-000.js"
~~~

Các lệnh giả định môi trường test chạy có file tương ứng; không cố định mọi ứng dụng phải có index.html. Với một số curl cũ không có --fail-with-body, dùng --fail/--show-error và xem HTTP status. **Đừng coi một 403 cho WEB-INF là lỗi**; mục đích là đảm bảo nội dung nội bộ không bị công khai (thường 404 hoặc cơ chế từ chối phù hợp).

### Khi dùng automated integration tests

Nên tạo **baseDir và docBase riêng cho mỗi test**, chọn port ngẫu nhiên hoặc cổng do test framework quản lý, stop/destroy Tomcat trong finally/teardown và xác minh thực sự giải phóng sockets/file descriptors. Nếu test chạy song song mà cùng port/baseDir, sẽ có lỗi ngẫu nhiên do chiếm cổng/lock hoặc ghi chồng work directory.

Các bài test cấu trúc resources cần chạy ít nhất ở hai hình thức:

1. Exploded webapp trong môi trường test.
2. Artifact đóng gói như khi chạy thực tế, bao gồm WAR hoặc executable JAR/framework launcher.

Test chỉ với thư mục target/classes trong IDE **không chứng minh** nested JAR layout và deployment manifest production hoạt động.

## 22. Tomcat logging và quan sát tài nguyên đang dùng

Khi một static resource trả 404, nên thu thập bằng chứng theo ba nguồn:

- **Startup/lifecycle logs:** Context khởi tạo thành công chưa, docBase có tồn tại, có lỗi scan JAR/web.xml/SCI hay không?
- **Access logs và proxy:** URL/path/Host nào thực sự được gửi tới Tomcat, status trả về là 404/403/500 hay lỗi upstream?
- **Application/config logs:** file path đã resolve là gì (sau khi loại bỏ secret), bản artifact/version nào đang chạy?

Với Tomcat nhúng, stdout/stderr có thể đi vào systemd journal hoặc Docker/Kubernetes logs thay vì catalina.out. Không suy từ việc không có CATALINA_BASE/logs/catalina.out rằng Tomcat không ghi log. Cấu hình JULI hoặc logging framework của app có thể có đường riêng, phụ thuộc launcher.

### Các chỉ số hữu ích

| Metric hoặc bằng chứng | Mục đích |
|---|---|
| Context name/path và startup state | Xác nhận webapp đã được khởi tạo |
| HTTP access status và request URI | Phân biệt route sai với file không tồn tại |
| Asset build ID và checksum | Xác nhận nhiều node phục vụ cùng nội dung |
| File descriptor count và work dir usage | Phát hiện cleanup/cache/temp leak |
| JVM heap/RSS và WebResource cache size | Quan sát footprint bộ nhớ của resource cache |
| Container restart/OOM events | Xác định runtime writable paths hoặc memory limits |
| 404 tỷ lệ theo asset/version | Phát hiện lỗi release thứ tự asset/HTML |
| Cache-Control, ETag, Content-Type | Đánh giá asset được phục vụ và cache đúng |

Lưu log đường dẫn tuyệt đối có thể bộc lộ cấu trúc máy chủ hoặc tên khách hàng. Chỉ ghi những trường cần chẩn đoán, ẩn secret và áp dụng access control cho hệ thống logging.

## 23. Bảng chẩn đoán: ứng dụng chạy nhưng resources không hoạt động

| Triệu chứng | Khả năng gây lỗi | Kiểm tra đầu tiên |
|---|---|---|
| Startup có NoSuchFileException cho docBase | Dùng relative path hoặc directory chưa tồn tại | Path absolute, working directory và provisioning |
| Không tạo được thư mục work/temp | BaseDir chưa có quyền ghi hoặc filesystem read-only | ACL, owner, mount, disk/inodes |
| /health trả 200 nhưng /assets/app.css trả 404 | addContext chưa map DefaultServlet, assets chưa mount | Servlet mapping, WebResourceRoot, docBase |
| /orders/index.html bị 404 còn /index.html được | Context path bị cấu hình khác kỳ vọng | Context getPath, proxy rewrite, Host |
| IDE chạy được, executable JAR trả 404 | Giả định resources có file path trên disk | JAR layout, classloader và resource handler |
| Static resource trả bản cũ | Browser/CDN/WebResource cache hoặc resource overlay cũ | Cache headers, ETag, bản checksum từng node |
| CSS có nhưng Servlet không load | WEB-INF/classes/lib sai, addContext thiếu processing | Packaging, servlet registration, classloader |
| JAR library có class nhưng tài nguyên META-INF/resources không xuất hiện | JAR không được nhìn như resource JAR của webapp | Vị trí JAR, resource processing, DefaultServlet |
| Hai node phục vụ CSS khác nhau | External assets trên filesystem riêng hoặc deploy lệch | Asset SHA-256, version manifest, mount |
| 403/404 khi đi qua proxy nhưng backend chạy | Path rewrite, Host/security policy ở proxy | Proxy access log, upstream path/headers |
| Tệp riêng tư bị download được | Mount sai thư mục, symlink/allowLinking hoặc static mapping quá rộng | ResourceSet mounts, ACL, URL negative tests |
| Embedded app không tìm được datasource | JNDI/naming chưa bật hoặc Resource config sai | enableNaming(), Context resource, driver |
| Sau redeploy FD/RSS tăng | Classloader leak, appender/thread/resource không đóng | Cleanup lifecycle, thread dump, FD count |
| Port đã nghe nhưng app chưa sẵn sàng | Connector khởi tạo trước khi Context ready | Health checks, startup state, app logs |

Không chỉnh một lúc baseDir, docBase, Host appBase, Java classpath và proxy rewrite. Sửa từng lớp theo bằng chứng; nếu URL sai, không cần tăng heap hoặc thay toàn bộ Tomcat distribution.

## 24. Tình huống A: chạy được trên IDE, 404 sau khi đóng executable JAR

**Bối cảnh:** Developer lưu webroot tại src/main/webapp, sau đó chạy:

~~~java
tomcat.addWebapp("/orders", "src/main/webapp");
~~~

Trong IDE, working directory đặt ở root dự án nên code có vẻ hoạt động. Khi chạy jar từ /opt/orders hoặc container WORKDIR=/app, đường tương đối trên không còn hợp lệ. Có thể Tomcat fail startup hoặc thiếu static resources.

### Phân tích

1. Đường docBase đang được resolve theo working directory của process, không phải theo vị trí source tự động.
2. Source tree src/main/webapp có thể không được giữ nguyên khi packaging executable JAR.
3. addWebapp kỳ vọng đúng cấu trúc web application và đường file thực; không tự đọc source folder từ bên trong JAR.

### Khắc phục

- Trong môi trường WAR/exploded deploy, cung cấp absolute docBase đã tồn tại.
- Trong executable JAR framework-managed, sử dụng classpath static locations/resource handler mà framework hỗ trợ.
- Nếu thực sự cần Tomcat.addWebapp, chuẩn bị WAR/exploded webapp phù hợp và biết nơi nó được cấp phát.
- Viết integration test chạy từ working directory bất kỳ với artifact cuối, không chỉ IDE.
- Log đường path đã resolve và phiên bản artifact theo cách không tiết lộ secret.

**Không sửa bằng cách đổi System.setProperty("user.dir", ...)** rồi hy vọng mọi thư viện xử lý relative path ổn định. Xác định application home và giải quyết từng đường dẫn một cách tường minh.

## 25. Tình huống B: mount thư mục cấu hình thành public assets

**Bối cảnh:** Để thay đổi template không phải build WAR, đội vận hành mount một thư mục shared configuration bằng DirResourceSet ở path "/". Trong đó có image public, nhưng cũng có .properties với JDBC credentials và file backup.

### Rủi ro

WebResourceRoot sẽ tìm tài nguyên theo resource sets. Nếu static servlet hoặc một mapping khác phục vụ file theo đường URL và thiếu bảo vệ, nội dung không nên public có thể được tải. PreResource còn có khả năng ưu tiên các file trên Main resources.

### Cách xử lý

1. Chặn truy cập công khai tới đường bất thường, đánh giá phạm vi file đã bị phơi lộ.
2. Nếu nghi ngờ credentials bị lộ, rotate secrets và ứng cứu theo chính sách tổ chức.
3. Tách một directory **chỉ có public assets** và mount vào prefix cụ thể như /assets, không mount /.
4. Giữ config/secrets ở external config/secret store, có ACL riêng.
5. Không cho process/người dùng không đáng tin ghi vào public directory.
6. Thêm negative tests cho file cấu hình, backup, WEB-INF/META-INF và symlink traversal.

**Bài học:** WebResourceRoot là công cụ resource mapping, **không phải hệ thống bảo vệ dữ liệu thay authorization**.

## 26. Tình huống C: nhiều embedded Tomcat instances ghi chung work directory

**Bối cảnh:** Hai Java processes chạy cùng binary và đều dùng:

~~~text
baseDir = /var/lib/tomcat/shared
contextPath = /orders
~~~

Chúng có thể dùng trùng vị trí work/temp cho cùng tên Host/Context. Trong một số tình huống, JSP work files, temp resources hoặc cleanup của một process gây ảnh hưởng process khác; cũng có thể khó xác định logs và state của instance nào.

### Khắc phục

- Cấp base directory riêng cho mỗi instance hoặc pod/replica.
- Tách work/temp khỏi persistent user data và cấu hình read-only.
- Không dùng chung writable directory chỉ vì các instances chạy cùng một WAR.
- Khi cần chia sẻ dữ liệu, dùng external storage/service được thiết kế cho concurrent access.
- Gắn instance identity vào logging/monitoring và kiểm tra file permissions.
- Kiểm thử rollout, pod restart và disk cleanup để bảo đảm không xóa dữ liệu của replica khác.

Một volume chia sẻ có thể phù hợp cho **read-only immutable assets** nếu consistency được đảm bảo, nhưng không nên xem đó là lý do dùng chung Tomcat work directory.

## 27. Tình huống D: container filesystem read-only làm embedded Tomcat khởi động thất bại

**Bối cảnh:** Một container image chạy tốt trên máy developer, nhưng khi bật chính sách readOnlyRootFilesystem trong Kubernetes, Tomcat không khởi động hoặc JSP compilation báo lỗi permission denied.

**Phân tích:** Ứng dụng đặt baseDir bên trong image layer mà process không thể ghi, hoặc không provision temp/work path dưới writable mount. Trong một số cấu hình, đường mặc định được suy ra từ catalina.base, catalina.home hay java.io.tmpdir và không trỏ vào volume được phép ghi.

### Hướng khắc phục

1. Xác định đường path chính xác được Tomcat dùng cho work/temp và ServletContext.TEMPDIR.
2. Bố trí writable emptyDir hoặc volume phù hợp tại **đường instance base/temp cần ghi**, không mở quyền ghi toàn image.
3. Giữ WAR/static assets read-only khi có thể.
4. Cấp runAsUser/fsGroup hoặc quyền mount tương thích với service account.
5. Đặt quota/giám sát cho writable volume, dọn temp đúng lifecycle.
6. Nếu dùng nhiều replicas, mỗi replica có vùng temp/work độc lập và không cạnh tranh đường ghi.
7. Test lại startup, static GET, Servlet/JSP (nếu có), multipart upload và graceful shutdown.

Không mount entire host filesystem vào container hay chạy process root chỉ để bỏ qua lỗi permission. **Tách rõ resource chỉ đọc với runtime state cần ghi** giúp giữ security boundary.

## 28. Tình huống E: đổi static assets nhưng người dùng vẫn thấy bản cũ

**Bối cảnh:** Đội phát triển thay file /srv/orders/public-assets/app.js. Trên node A curl tới backend đã thấy nội dung mới, nhưng một số clients và node B vẫn phục vụ nội dung cũ.

Có thể tồn tại nhiều tầng:

~~~text
build artifact / external directory
   -> Tomcat WebResourceRoot cache từng Context
   -> reverse proxy/CDN HTTP cache
   -> browser cache hoặc Service Worker
~~~

### Quy trình

1. Kiểm tra checksum và file timestamp của **asset đã deploy** trên từng node.
2. Gửi GET tới đúng backend/context path và xem Content-Type, ETag, Last-Modified, Cache-Control.
3. Kiểm tra Pre/Main/Post resource priority; một PreResource có thể đang che file Main mới.
4. Xác nhận URL HTML tham chiếu có content hash/version mới; không thay nội dung tại URL immutable rồi chờ cache tự biết.
5. Nếu dùng CDN, kiểm tra cache variant/key và chính sách invalidation.
6. Thử reload không cache và test client còn mở tab cũ/lazy chunk.
7. Không xóa assets cũ ngay nếu ứng dụng còn client cần tải chunk của bản trước.

**Tăng cacheTtl** để sửa tình trạng này thường là hướng sai. Cần thiết kế asset versioning và deployment consistency, rồi cân nhắc cache policy phù hợp.

## 29. Runbook xác định sai đường dẫn theo từng lớp

Khi 404, missing resource hoặc permission issue xuất hiện, thực hiện các bước theo thứ tự:

### Bước 1: ghi nhận đúng request và instance

Ghi Host, port, context path, request URI, HTTP status, thời điểm, artifact version và instance ID. Phân biệt response đến từ Tomcat hay một proxy/cache phía trước.

### Bước 2: xác định đường dẫn runtime

Đọc **giá trị đã cấu hình** của:

~~~text
Tomcat baseDir
Host appBase
Context contextPath
Context docBase
Context workDir
WebResourceRoot resource sets
Servlet mappings
~~~

Không đọc nhầm log/config của instance khác. Nếu giá trị được điều khiển bởi framework, xác định nó được set từ property, environment hay customizer nào.

### Bước 3: kiểm tra resource tồn tại, đúng quyền và đúng vị trí

~~~bash
# Ví dụ lệnh chỉ đọc trong môi trường Linux có quyền phù hợp.
ls -ld /opt/orders/app-web /srv/orders/public-assets
ls -l /opt/orders/app-web/index.html
ls -l /srv/orders/public-assets/app.73cd.js

# Không in nguyên nội dung secret; chỉ kiểm tra đường được phép.
stat /opt/orders/app-web/index.html
~~~

Với executable JAR, không giả định ls trên filesystem tìm ra classpath resource; xác minh artifact layout bằng tooling phù hợp và resource lookup API.

### Bước 4: kiểm tra mapping

| Kết quả | Tầng nghi ngờ |
|---|---|
| Không có listener/Connector | Khởi động Tomcat, bind/port, networking |
| Có HTTP 404 ở Context root | Context path/Host/docs |
| Chỉ static asset 404 | DefaultServlet, WebResourceRoot hoặc resource path |
| Servlet class không load | WEB-INF/classes/lib, classloader/dependencies, addWebapp vs addContext |
| Có asset cũ | PreResource, resource cache, CDN/browser, lệch deploy |
| Có permission denied | ACL/owner, writable mount, filesystem policies |
| File public nhưng sai quyền truy cập | Static mapping quá rộng, symlink, security filters |

### Bước 5: sửa một yếu tố, thử lại trọn đường

Ưu tiên sửa provisioning/path và build artifact hơn thay đổi toàn bộ Connector hoặc xóa work directory. Khi chỉnh resource mapping, cập nhật ở giai đoạn configuration trước startup rồi restart/redeploy theo runbook; đừng mutate WebResourceRoot của một Context đang phục vụ traffic mà không có hỗ trợ rõ ràng.

### Bước 6: kiểm chứng sau sửa

Kiểm thử request tồn tại/không tồn tại, WEB-INF/META-INF và secret negative tests, hoạt động sau đóng gói, sau restart, khi chạy từ working directory khác, và trên mọi replica. Theo dõi log, FD/work/temp growth và 404 rate để biết sửa được nguyên nhân chứ không chỉ che triệu chứng.

## 30. Checklist production cho base directory và tài nguyên ứng dụng

1. Xác định Tomcat API/framework và phiên bản thật (9, 10.1, 11; javax hay jakarta).
2. Chọn **baseDir riêng, tường minh và writable** cho mỗi embedded instance.
3. Gọi setBaseDir trước khi cấu hình phụ thuộc directory và trước init/start.
4. Phân biệt Host appBase, Context docBase, contextPath và workDir.
5. Dùng absolute/normalized docBase tồn tại khi gọi addWebapp theo API tương ứng.
6. Chọn addWebapp nếu cần web.xml, annotations/SCIs và webapp behavior tiêu chuẩn.
7. Nếu dùng addContext, đăng ký Servlet/default mapping **tường minh**.
8. Kiểm tra WebResourceRoot và thứ tự Pre/Main/JAR/Post khi mount assets ngoài.
9. Chỉ mount **public read-only assets** ở prefix hẹp; không mount thư mục secret hoặc private uploads.
10. Không bật allowLinking hoặc directory listing không có lý do/kiểm thử bảo mật.
11. Tách classpath resources khỏi webapp resources; không dùng File path giả định cho resource trong JAR.
12. Đảm bảo WEB-INF và META-INF không bị phục vụ trực tiếp.
13. Giữ build artifact immutable, dùng hashed filenames và cache policy tương ứng.
14. Chọn writable work/temp có quota, owner đúng; không lưu dữ liệu nghiệp vụ bền vững tại đây.
15. Tách thư mục upload private, keystore và config ngoài webroot với quyền hạn tối thiểu.
16. Trong container read-only, cấp writable mounts đúng chỗ thay vì chạy root.
17. Không dùng chung writable base/workDir giữa nhiều replica hoặc nhiều Context không liên quan.
18. Quản lý cleanup khi stop/redeploy, tránh orphan threads, file descriptors và thư mục temp cũ.
19. Không bật đồng thời auto-deploy và programmatic deploy cùng artifact một cách vô ý.
20. Nếu WAR cần JNDI, bật và cấu hình naming resources đúng lifecycle, giữ credentials riêng.
21. Kiểm tra HTTP static GET, Servlet mapping, negative paths và response headers.
22. Test sau đóng gói và từ working directory khác, không chỉ chạy IDE.
23. Kiểm tra cả nhiều node, restart và rollback, xác nhận asset version/checksum thống nhất.
24. Có monitoring/logging cho Context startup, resource 404, cache, work/temp usage và disk limits.
25. Ghi lại cách release/rollback và ownership của baseDir, docBase, mount và resource caches.

## 31. Tài liệu tham khảo

- Apache Tomcat 10.1 — Tomcat embedded helper API: https://tomcat.apache.org/tomcat-10.1-doc/api/org/apache/catalina/startup/Tomcat.html
- Apache Tomcat 10.1 — Context Container: https://tomcat.apache.org/tomcat-10.1-doc/config/context.html
- Apache Tomcat 10.1 — Resources Configuration: https://tomcat.apache.org/tomcat-10.1-doc/config/resources.html
- Apache Tomcat 10.1 — WebResourceRoot API: https://tomcat.apache.org/tomcat-10.1-doc/api/org/apache/catalina/WebResourceRoot.html
- Apache Tomcat 10.1 — StandardRoot API: https://tomcat.apache.org/tomcat-10.1-doc/api/org/apache/catalina/webresources/StandardRoot.html
- Apache Tomcat 10.1 — DirResourceSet API: https://tomcat.apache.org/tomcat-10.1-doc/api/org/apache/catalina/webresources/DirResourceSet.html
- Apache Tomcat 10.1 — Default Servlet: https://tomcat.apache.org/tomcat-10.1-doc/default-servlet.html
- Apache Tomcat 10.1 — Web Application Class Loader: https://tomcat.apache.org/tomcat-10.1-doc/class-loader-howto.html
- Jakarta Servlet Specification: https://jakarta.ee/specifications/servlet/
- Spring Boot Reference Documentation (đúng phiên bản dùng thực tế): https://docs.spring.io/spring-boot/reference/

Những đường dẫn trên nhằm tra cứu **API và cấu hình gốc**, không khẳng định mọi nhánh Tomcat/Boot có cùng defaults hoặc helper behavior. Khi dùng Tomcat 9, phải đối chiếu javax.servlet, tên/cú pháp của API và tương thích JDK. Với Tomcat 10.1/11 hoặc Spring Boot các phiên bản khác, cần kiểm tra Jakarta API, packaging và resource lookup thực tế trước khi chọn cấu hình.

## Kết luận

**Base directory của embedded Tomcat là không gian vận hành của container; docBase là nguồn tài nguyên của một Context; Host appBase là nơi quản lý deployment; WebResourceRoot là lớp hợp nhất nhiều nguồn resource.** Bốn khái niệm có liên hệ nhưng không thể thay thế nhau. Một ứng dụng chạy tốt từ IDE vẫn có thể thất bại sau khi đóng gói nếu code dựa vào relative path, tưởng executable JAR là WAR chuẩn, hoặc dùng addContext nhưng không đăng ký DefaultServlet.

Cách thiết kế bền vững là khai báo đường dẫn tường minh, **tách tài nguyên public chỉ đọc khỏi data private và work/temp cần ghi**, quản lý lớp classpath/webapp đúng API, mount external resource với prefix hẹp, kiểm soát symlink/permissions, rồi kiểm thử từ client qua đúng Context path và sau đóng gói/restart. Khi cần cải thiện hiệu năng hoặc cập nhật assets, hãy kiểm tra resource lookup và HTTP cache theo từng tầng thay vì sửa mọi path cùng lúc. Nhờ vậy một embedded Tomcat có thể được triển khai lặp lại, bảo mật, dễ quan sát và khôi phục trong môi trường production.





