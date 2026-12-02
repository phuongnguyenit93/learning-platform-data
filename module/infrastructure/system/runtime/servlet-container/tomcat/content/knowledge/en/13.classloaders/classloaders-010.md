# Context ClassLoader và thư viện tự khám phá implementation

Trong Apache Tomcat, thư viện có thể nằm ở classloader của container hoặc của từng web application. Khi một framework dùng chung cần phát hiện implementation do riêng một WAR cung cấp, classloader của chính framework có thể không tìm được lớp nằm trong WAR. **Thread Context ClassLoader (TCCL)** và cơ chế **Service Provider Interface (SPI)**, phổ biến qua Java ServiceLoader, giúp giải quyết bài toán này.

Bài học tập trung vào cách Tomcat đặt TCCL cho code ứng dụng, cách thư viện tìm provider qua META-INF/services, sự khác nhau giữa defining loader và context loader, lỗi khi đặt API/implementation không đúng chỗ, cùng vấn đề thread pool và redeploy trong production.

## 1. Vì sao thư viện cần tự khám phá implementation?

Một framework có thể chỉ biết interface nhưng không biết trước tên class triển khai. Ví dụ ReportExporter là hợp đồng xuất báo cáo, còn mỗi WAR có thể cung cấp CsvExporter, JsonExporter hoặc một implementation khác. Framework gọi SPI để tìm provider thay vì khai báo cứng từng class.

Các trường hợp tương tự:

- Java ServiceLoader tìm implementation của interface.
- JDBC tự khám phá driver qua service provider.
- Thư viện XML/JAXP tìm parser hoặc transformer implementation.
- SLF4J 2.x tìm logging provider.
- Framework tìm codec, plugin, formatter hoặc adapter qua SPI hay cơ chế quét riêng.

Thách thức của Tomcat là mỗi WAR có một classloader riêng. Thư viện ở Common loader không tự động thấy implementation nằm trong classloader con của một WAR.

## 2. Những classloader liên quan trong Tomcat

```mermaid
flowchart TB
    PLATFORM["Bootstrap / Java platform"]
    SYSTEM["System loader<br/>Tomcat bootstrap"]
    COMMON["Common loader<br/>CATALINA_BASE/lib và CATALINA_HOME/lib"]
    WEB_A["Webapp loader /orders<br/>WEB-INF/classes, WEB-INF/lib"]
    WEB_B["Webapp loader /reports<br/>WEB-INF/classes, WEB-INF/lib"]
    PLATFORM --> SYSTEM --> COMMON
    COMMON --> WEB_A
    COMMON --> WEB_B
```

- **Bootstrap** nạp lớp nền tảng Java.
- **System** phục vụ classpath khởi động tiến trình.
- **Common** nạp thư viện của container và thư viện dùng chung theo cấu hình.
- **Webapp** nạp code và dependency riêng của một web application.
- **Server** và **Shared** có thể được cấu hình thêm để phân tách thư viện nội bộ của server với các thư viện chỉ chia sẻ cho web application.

Quan hệ cha–con giúp webapp dùng API có thể nhìn thấy từ loader cha. Nhưng loader cha không tự đi tìm class trong mọi loader con. Đây là lý do một framework ở Common không thể chỉ dựa vào loader của chính nó để khám phá provider trong WEB-INF/lib.

## 3. Defining ClassLoader khác gì Thread Context ClassLoader?

Một class Java được JVM định danh bởi tên nhị phân và **defining ClassLoader**. TCCL là một tham chiếu loader được lưu trên Thread, dùng khi code chủ động cần tìm class hoặc resource theo ngữ cảnh thực thi.

Ví dụ:

```java
ClassLoader definingLoader = MyFramework.class.getClassLoader();
ClassLoader contextLoader =
        Thread.currentThread().getContextClassLoader();

System.out.println("Defining loader: " + definingLoader);
System.out.println("TCCL: " + contextLoader);
```

Hai giá trị có thể khác nhau: MyFramework được Common loader định nghĩa, nhưng thread đang gọi nó để xử lý request /orders có TCCL trỏ đến Webapp loader của /orders.

| Khái niệm | Chức năng |
|---|---|
| Defining loader | Xác định class identity cùng với tên class |
| Parent/child delegation | Quyết định nơi loader tìm class/resource |
| TCCL | Loader theo thread mà thư viện có thể sử dụng khi thực hiện discovery |
| ServiceLoader | Cơ chế Java dùng loader đã chọn để tìm service descriptor và provider |

**Thay TCCL không thay defining loader của class đã nạp.** TCCL chỉ ảnh hưởng code chủ động tra cứu bằng loader đó, ví dụ Java ServiceLoader.

## 4. Tomcat thiết lập TCCL theo ngữ cảnh web application

Trong những callback và dispatch do Tomcat thực hiện cho web application, Tomcat thường thiết lập TCCL phù hợp để code ứng dụng tìm được class và resource của WAR. Sau khi hoàn tất phần xử lý, container quản lý việc khôi phục ngữ cảnh thread.

```mermaid
sequenceDiagram
    participant T as Tomcat worker
    participant W as Webapp /orders
    participant F as Framework
    participant P as SPI Provider
    T->>T: Lưu context trước đó
    T->>T: Đặt TCCL = loader /orders
    T->>W: Gọi Servlet / Filter
    W->>F: Yêu cầu exporter
    F->>P: ServiceLoader dùng TCCL
    P-->>F: Implementation trong WAR
    F-->>W: Kết quả
    W-->>T: Kết thúc dispatch
    T->>T: Khôi phục ngữ cảnh
```

Không nên suy ra mọi thread của tiến trình có cùng TCCL. Thread do Tomcat gọi Servlet, thread nền do ứng dụng tạo, thread pool của framework và thread dùng chung ở container có thể mang TCCL khác nhau.

Với Servlet async, việc gọi startAsync() không tự biến thread bất kỳ thành thread có đầy đủ ngữ cảnh webapp. Khi công việc được đưa vào executor riêng, hãy kiểm tra context ở thread thực hiện discovery.

## 5. Java SPI và cấu trúc META-INF/services

Java ServiceLoader hỗ trợ quy ước đặt file khai báo provider tại:

```text
META-INF/services/<ten-day-du-cua-interface>
```

Ví dụ interface có tên com.example.spi.ReportExporter thì đường dẫn đúng là:

```text
META-INF/services/com.example.spi.ReportExporter
```

Nội dung file là danh sách tên đầy đủ các provider class:

```text
com.example.export.csv.CsvReportExporter
com.example.export.json.JsonReportExporter
```

Một service descriptor có thể khai báo nhiều provider; nhiều JAR cũng có thể cung cấp descriptor cho cùng một interface. ServiceLoader đọc descriptor, tìm provider class và khởi tạo provider khi được duyệt.

Cần phân biệt cơ chế SPI chuẩn với framework tự quét annotation hoặc classpath. Không phải thư viện nào nói “tự phát hiện plugin” cũng sử dụng Java ServiceLoader.

## 6. Bài thực hành: định nghĩa service interface và provider

Giả sử ứng dụng chạy trên Tomcat 10.1 và dùng Jakarta Servlet API. Ta tạo interface ReportExporter cùng provider xuất nội dung mẫu.

File src/main/java/com/example/spi/ReportExporter.java:

```java
package com.example.spi;

public interface ReportExporter {
    String id();
    String renderSample();
}
```

File src/main/java/com/example/export/csv/CsvReportExporter.java:

```java
package com.example.export.csv;

import com.example.spi.ReportExporter;

public final class CsvReportExporter implements ReportExporter {
    public CsvReportExporter() {
    }

    @Override
    public String id() {
        return "csv";
    }

    @Override
    public String renderSample() {
        return "metric,value\nrequests,42\n";
    }
}
```

Tạo file src/main/resources/META-INF/services/com.example.spi.ReportExporter:

```text
com.example.export.csv.CsvReportExporter
```

Tên file descriptor phải là tên đầy đủ của **service interface**, còn dòng bên trong phải là tên đầy đủ của **provider implementation**. Viết sai package, viết thêm đuôi .txt hoặc đặt file nhầm thư mục sẽ khiến discovery thất bại.

## 7. Gọi ServiceLoader từ Servlet

Ví dụ Servlet khai báo endpoint thử nghiệm:

```java
package com.example.web;

import com.example.spi.ReportExporter;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import java.io.IOException;
import java.util.ServiceLoader;

@WebServlet("/exporters")
public class ExporterServlet extends HttpServlet {
    @Override
    protected void doGet(
            HttpServletRequest request,
            HttpServletResponse response) throws IOException {

        response.setContentType("text/plain; charset=UTF-8");

        ServiceLoader<ReportExporter> loader =
                ServiceLoader.load(ReportExporter.class);

        boolean found = false;
        for (ReportExporter exporter : loader) {
            found = true;
            response.getWriter().println("Provider: " + exporter.id());
            response.getWriter().print(exporter.renderSample());
        }

        if (!found) {
            response.getWriter().println("No ReportExporter provider");
        }
    }
}
```

Khi truy cập /exporters, kết quả minh họa:

```text
Provider: csv
metric,value
requests,42
```

Ở request được Tomcat điều phối thông thường, TCCL có thể nhìn thấy code và service descriptor trong web application. Nhờ vậy ServiceLoader tìm được CsvReportExporter mà Servlet không cần trực tiếp gọi new CsvReportExporter().

Ví dụ cố định trên để học discovery; ứng dụng xuất dữ liệu thật cần xử lý encoding, phân quyền, giới hạn kích thước và dữ liệu người dùng.

## 8. Cấu trúc WAR và nơi đặt service descriptor

Nếu source và resources đều thuộc ứng dụng, WAR thường chứa:

```text
reports.war
└── WEB-INF/
    ├── classes/
    │   ├── com/example/spi/ReportExporter.class
    │   ├── com/example/export/csv/CsvReportExporter.class
    │   ├── com/example/web/ExporterServlet.class
    │   └── META-INF/services/
    │       └── com.example.spi.ReportExporter
    └── lib/
        └── application-dependency.jar
```

Nếu provider được phát hành trong JAR riêng, class implementation và descriptor cần nằm trong JAR đó, ví dụ:

```text
report-csv-provider.jar
├── com/example/export/csv/CsvReportExporter.class
└── META-INF/services/com.example.spi.ReportExporter
```

Kiểm tra artifact đã đóng gói:

```bash
jar tf target/reports.war
jar tf path/to/report-csv-provider.jar
```

Chỉ có provider class nhưng thiếu descriptor thì Java ServiceLoader không tự tìm ra provider theo quy ước SPI. Có descriptor nhưng thiếu class hoặc dependency cần thiết thì lỗi có thể phát sinh lúc duyệt provider.

## 9. Framework ở Common và implementation trong WEB-INF/lib

Một cấu hình hữu ích:

- Common loader: interface ReportExporter và framework dùng SPI.
- /orders: implementation CsvReportExporter trong WEB-INF/lib.
- /reports: implementation JsonReportExporter trong WEB-INF/lib.

Vì framework ở Common không thể tự truy cập các class con, nó phải sử dụng loader phù hợp với ứng dụng đang gọi, thường là TCCL. Khi xử lý request của /orders, TCCL có thể trỏ đến loader /orders; khi xử lý request /reports, TCCL có thể trỏ đến loader /reports.

```mermaid
flowchart TD
    API["Common: ReportExporter + Framework"]
    A["/orders: CsvReportExporter"]
    B["/reports: JsonReportExporter"]
    T_A["Request /orders<br/>TCCL = loader A"]
    T_B["Request /reports<br/>TCCL = loader B"]
    API --> A
    API --> B
    T_A -->|"Discovery"| A
    T_B -->|"Discovery"| B
```

**Điều kiện rất quan trọng:** Provider và framework phải nhìn thấy cùng một định nghĩa interface. Nếu interface được đóng gói một bản trong Common và một bản trong WAR, hai class cùng tên có thể có defining loader khác nhau. Provider khi đó có thể không được coi là subtype của interface mà framework đang dùng.

Nếu API và implementation chỉ dùng bên trong một WAR, có thể giữ cả hai trong vùng WAR. Không bắt buộc đặt API ở Common chỉ để dùng ServiceLoader.

## 10. ServiceLoader chọn classloader nào?

| API | Quy tắc lựa chọn |
|---|---|
| ServiceLoader.load(Service.class) | Dùng TCCL của thread hiện tại |
| ServiceLoader.load(Service.class, loader) | Dùng loader được truyền vào |
| Service.class.getClassLoader() | Lấy defining loader của interface |
| SomeClass.class.getClassLoader() | Lấy defining loader của class cụ thể |
| Thread.currentThread().getContextClassLoader() | Lấy TCCL hiện tại |
| Class.forName(name) | Thường dùng defining loader của class gọi; không tự lấy TCCL |

Ví dụ chỉ định loader tường minh:

```java
ClassLoader loader =
        Thread.currentThread().getContextClassLoader();

ServiceLoader<ReportExporter> providers =
        ServiceLoader.load(ReportExporter.class, loader);
```

ServiceLoader không tự quét mọi web application trong JVM. Nó tìm trong phạm vi loader được chọn và các class/resource loader đó thấy được. Một thư viện ở Common tự dùng Class.forName với loader của nó có thể không nạp được provider riêng của WAR.

## 11. Điều kiện hợp lệ của provider và descriptor

Với JAR theo classpath truyền thống:

- Tên descriptor chính xác, có phân biệt chữ hoa/thường.
- File nằm dưới META-INF/services ở classpath root.
- Mỗi dòng chứa tên class provider đầy đủ; dòng trống và comment bắt đầu bằng # được hỗ trợ.
- Provider phải có thể nạp bằng loader đã chọn.
- Provider phải tương thích với service interface do caller dùng.
- Provider cần cách khởi tạo phù hợp với quy tắc Java SPI, thường là public constructor không tham số trong mô hình classpath.
- Các dependency của provider cũng phải nhìn thấy được.

Ví dụ descriptor có chú thích:

```text
# Exporter do ứng dụng triển khai
com.example.export.csv.CsvReportExporter
com.example.export.json.JsonReportExporter
```

Nếu build uber JAR hoặc shaded JAR, hai descriptor cùng tên có thể bị ghi đè. Hãy dùng cấu hình merge service descriptors phù hợp và kiểm tra chính artifact cuối cùng, thay vì chỉ kiểm tra dependency tree.

## 12. Discovery, lazy initialization và ServiceConfigurationError

Gọi ServiceLoader.load() thường tạo đối tượng loader; việc khám phá và khởi tạo provider diễn ra khi ứng dụng duyệt các phần tử.

```java
ServiceLoader<ReportExporter> providers =
        ServiceLoader.load(ReportExporter.class);

for (ReportExporter exporter : providers) {
    System.out.println(exporter.id());
}
```

Lỗi có thể chỉ xuất hiện khi duyệt, ví dụ:

- Provider class không tồn tại.
- Một dependency của provider thiếu.
- Provider không triển khai đúng interface identity.
- Constructor hoặc initialization của provider thất bại.
- Service descriptor sai nội dung hoặc format.

Java thường báo ServiceConfigurationError ở tầng SPI; cần đọc nguyên nhân sâu hơn, bao gồm ClassNotFoundException, NoClassDefFoundError và các lỗi khởi tạo.

Một ServiceLoader instance có thể cache provider đã khám phá. Phương thức reload() xóa cache discovery của instance đó, nhưng **không thay bytecode trong classloader hiện có**. Nếu update JAR trong WAR, cần redeploy đúng cách; nếu thay thư viện Common, thường cần restart instance Tomcat.

## 13. Nhiều implementation: chọn rõ ràng, không dựa thứ tự

Một service interface có thể có nhiều provider. Không nên chọn provider đầu tiên rồi giả định classpath luôn được sắp xếp giống nhau.

Ví dụ lựa chọn dựa trên ID:

```java
ReportExporter selected = null;

for (ReportExporter exporter :
        ServiceLoader.load(ReportExporter.class)) {
    if ("csv".equals(exporter.id())) {
        selected = exporter;
        break;
    }
}

if (selected == null) {
    throw new IllegalStateException(
            "CSV exporter is unavailable");
}
```

Cần có chính sách khi nhiều provider cùng id: coi là lỗi cấu hình, hoặc đưa ra quy tắc ưu tiên được tài liệu hóa. Chỉ sử dụng JAR provider từ nguồn tin cậy, bởi constructor và method của provider thực thi code trong tiến trình ứng dụng.

## 14. JDBC, JAXP, SLF4J và các ví dụ thực tế

| Thành phần | Cơ chế liên quan | Vấn đề cần lưu ý |
|---|---|---|
| JDBC driver | Java SPI với java.sql.Driver | Ai sở hữu connection pool, và loader nào nạp driver |
| DataSource JNDI do Tomcat tạo | Factory/container loader | Driver thường phải ở loader mà factory của container nhìn thấy |
| JAXP XML | Provider discovery cho parser/transformer | Property, classpath và TCCL có thể ảnh hưởng |
| SLF4J 2.x | SPI tìm logging provider | Tránh trùng provider, chọn phiên bản tương thích |
| Framework plugin | ServiceLoader hoặc registry/quét riêng | Xác minh library thực sự chọn loader nào |

Ví dụ JDBC: nếu ứng dụng tự tạo HikariCP và driver nằm trong WEB-INF/lib thì Webapp loader có thể nạp chúng. Nhưng nếu Tomcat tạo JNDI DataSource, pool factory thường nằm phía container và driver thường phải nằm trong CATALINA_BASE/lib hoặc vùng classloader tương ứng.

Đừng chuyển mọi driver vào WAR hoặc Common theo một quy tắc duy nhất. Hãy kiểm tra bên nào khởi tạo pool. Các package java.sql và javax.sql là Java SE; chúng không đổi thành jakarta.sql khi nâng từ Tomcat 9 lên 10+.

## 15. TCCL khi dùng executor, scheduler và Servlet async

TCCL gắn với thread, không gắn trực tiếp với HTTP request hoặc CompletableFuture. Nếu một task chạy trong executor tùy chỉnh, TCCL của worker phụ thuộc vào nguồn gốc thread và ThreadFactory.

Kiểm tra thực tế:

```java
ExecutorService executor = Executors.newFixedThreadPool(4);

executor.submit(() -> {
    ClassLoader tccl =
            Thread.currentThread().getContextClassLoader();
    System.out.println("Worker TCCL: " + tccl);
});
```

Một thread được tạo khi TCCL đang trỏ đến Webapp loader có thể kế thừa tham chiếu đó và giữ lâu sau khi request hoàn tất. Nếu executor không shutdown khi undeploy, classloader cũ có thể bị giữ trong bộ nhớ.

Nếu thật sự cần dùng TCCL của thread gọi trong một task, hãy đặt và khôi phục tại ranh giới task:

```java
ClassLoader callerLoader =
        Thread.currentThread().getContextClassLoader();

executor.submit(() -> {
    Thread worker = Thread.currentThread();
    ClassLoader previous = worker.getContextClassLoader();

    try {
        worker.setContextClassLoader(callerLoader);
        for (ReportExporter exporter :
                ServiceLoader.load(ReportExporter.class)) {
            System.out.println(exporter.id());
        }
    } finally {
        worker.setContextClassLoader(previous);
    }
});
```

Ví dụ cần đi kèm quản lý vòng đời executor, timeout, cancellation và xử lý lỗi. Việc khôi phục trong finally là cần thiết nhưng chưa đủ nếu queue hoặc callback sống lâu vẫn giữ reference đến class của WAR.

Khi dùng Servlet async, startAsync() cho phép request tồn tại sau khi dispatch ban đầu kết thúc. Nó không bảo đảm mọi executor riêng có ngữ cảnh classloader phù hợp.

## 16. Thay TCCL an toàn

Một mẫu tối thiểu:

```java
Thread thread = Thread.currentThread();
ClassLoader original = thread.getContextClassLoader();

try {
    thread.setContextClassLoader(desiredLoader);
    // Gọi library cần khám phá implementation.
} finally {
    thread.setContextClassLoader(original);
}
```

Quy tắc áp dụng:

1. Chỉ thay TCCL khi có nhu cầu rõ ràng.
2. Lưu loader cũ trước khi thay.
3. Luôn khôi phục trong finally, kể cả khi provider ném exception.
4. Không lưu Webapp loader trong static registry toàn cục ở Common.
5. Không để task hoặc thread sống quá vòng đời Context nếu nó giữ loader của WAR.
6. Ưu tiên overload có loader tường minh nếu API hỗ trợ và việc truyền loader rõ ràng hơn.
7. Không xem TCCL như sandbox bảo mật hoặc cơ chế phân quyền.

Một số framework tự thiết lập TCCL khi gọi vào ứng dụng. Thay đổi thủ công mà không hiểu lifecycle của framework có thể khiến callback khác chạy sai ngữ cảnh.

## 17. Chẩn đoán provider discovery trên Tomcat

Khi ServiceLoader không tìm được provider, hãy kiểm tra theo thứ tự: descriptor, TCCL, provider class và class identity.

Ví dụ in loader của interface và TCCL:

```java
Class<?> service = ReportExporter.class;
ClassLoader tccl =
        Thread.currentThread().getContextClassLoader();

System.out.println(
        "Service loader: " + service.getClassLoader());
System.out.println("TCCL: " + tccl);

String descriptor =
        "META-INF/services/" + service.getName();

if (tccl != null) {
    Enumeration<URL> urls = tccl.getResources(descriptor);
    while (urls.hasMoreElements()) {
        System.out.println("Descriptor: " + urls.nextElement());
    }
}
```

Nếu descriptor có mặt, kiểm tra provider:

```java
ClassLoader tccl =
        Thread.currentThread().getContextClassLoader();

Class<?> provider = Class.forName(
        "com.example.export.csv.CsvReportExporter",
        false,
        tccl);

System.out.println("Provider loader: " +
        provider.getClassLoader());

System.out.println("Assignable: " +
        ReportExporter.class.isAssignableFrom(provider));
```

Nếu assignable là false, có thể interface bị nạp ở hai classloader khác nhau hoặc provider không thực sự triển khai interface. Có thể in CodeSource của class khi cần xác định JAR thực tế, và đối chiếu với WAR cùng thư viện Common. Không ghi secret hoặc dữ liệu request vào log chẩn đoán.

## 18. Troubleshooting theo triệu chứng

| Triệu chứng | Nguyên nhân khả dĩ | Kiểm tra |
|---|---|---|
| Không có provider nào | Descriptor thiếu, sai path hoặc TCCL không thấy JAR | jar tf và getResources() |
| ServiceConfigurationError: Provider not found | Sai FQCN hoặc provider JAR thiếu | Nội dung descriptor và Class.forName |
| Provider not a subtype | Hai bản service interface có defining loader khác nhau | isAssignableFrom và getClassLoader |
| Provider constructor lỗi | Thiếu dependency hoặc exception khởi tạo | Stack trace và Caused by |
| HTTP request thấy provider, scheduled job không thấy | TCCL của hai thread khác nhau | In TCCL tại cả hai entry point |
| Sau shading chỉ còn một provider | Descriptor bị ghi đè | Kiểm tra JAR cuối cùng và cấu hình merge |
| Provider được chọn thay đổi bất ngờ | Ứng dụng dựa vào thứ tự discovery | Chọn theo ID/cấu hình rõ ràng |
| JDBC JNDI Resource không tìm thấy driver | Driver chỉ ở WAR, factory ở Common | Xác minh loader của Resource factory |
| Memory tăng sau mỗi redeploy | Thread, cache hoặc provider giữ Webapp loader cũ | Thread dump, heap dump, TCCL và cleanup |

Đọc dòng Caused by gốc, xác định service interface, provider FQCN và loader thực sự. Không chỉ dựa vào thông báo lỗi khởi tạo Servlet bên ngoài.

## 19. Redeploy và nguy cơ classloader leak

Khi Tomcat undeploy ứng dụng, Webapp ClassLoader cũ chỉ được thu hồi khi không còn reference sống đến nó hoặc các class/object mà nó định nghĩa.

Các nguồn gây leak thường gặp:

- Executor và scheduler chưa shutdown.
- Thread pool còn giữ TCCL của Context cũ.
- ThreadLocal ở worker dùng chung chứa object từ WAR.
- ServiceLoader hoặc provider instance được giữ trong singleton của Common.
- Static registry/cache ở thư viện chung chứa callback của WAR.
- JDBC driver, logging provider, listener hoặc tài nguyên ứng dụng chưa cleanup.

Đặc biệt, nếu một thư viện ở Common cache ServiceLoader đã dùng TCCL của WAR, cache đó có thể giữ provider instance và classloader của WAR sau khi undeploy.

Khi Context dừng, cần đóng executor, connection pool, HTTP client; gỡ listener, callback và driver registration do ứng dụng sở hữu; xóa dữ liệu ThreadLocal thích hợp; giải phóng cache/reference tới provider. ServiceLoader.reload() chỉ làm mới cache của một instance, không tự dừng thread hoặc tháo mọi reference toàn cục.

## 20. Bài thực hành và checklist production

Một bài thực hành an toàn trên Tomcat staging:

1. Deploy WAR có ReportExporter, CsvReportExporter và service descriptor.
2. Gọi /exporters, xác nhận provider được khám phá.
3. In defining loader của interface/provider và TCCL của request thread.
4. Thử gọi ServiceLoader trên executor riêng, so sánh TCCL và kết quả discovery.
5. Thử loader không nhìn thấy provider rồi chuyển sang loader phù hợp.
6. Bỏ descriptor ở một build thử nghiệm; quan sát discovery không có provider.
7. Thêm provider thứ hai, xác nhận ứng dụng chọn theo ID thay vì vị trí đầu tiên.
8. Redeploy nhiều lần và kiểm tra thread/executor cùng classloader count.

Checklist trước production:

- [ ] Xác định interface thuộc Common hay Webapp loader.
- [ ] Provider class và META-INF/services nằm đúng vị trí trong artifact.
- [ ] Kiểm tra descriptor sau build, nhất là khi shading.
- [ ] Dùng TCCL hoặc loader tường minh đúng phạm vi ứng dụng.
- [ ] Không duplicate service interface ở Common và WAR khi hai bên cần cùng class identity.
- [ ] Không dựa vào thứ tự ServiceLoader khi chọn provider.
- [ ] Có xử lý thiếu, trùng hoặc lỗi khởi tạo provider.
- [ ] Kiểm tra TCCL trên thread pool, scheduler và async task.
- [ ] Đổi TCCL thì luôn khôi phục trong finally.
- [ ] Shutdown executor, đóng pool và xóa cache khi Context bị dừng.
- [ ] Tránh cache provider của WAR ở singleton sống lâu trong Common.
- [ ] Phân biệt JDBC pool do Tomcat quản lý với pool do ứng dụng quản lý.
- [ ] Kiểm thử redeploy và quan sát classloader leak.
- [ ] Giữ Servlet API do Tomcat cung cấp và chọn namespace javax/jakarta theo phiên bản đích.

**TCCL giúp thư viện dùng chung khám phá implementation trong phạm vi web application mà không làm thay đổi class identity.** Khi kết hợp đúng loader, service descriptor, quy tắc khởi tạo provider và cleanup theo vòng đời Tomcat, ứng dụng có thể mở rộng bằng SPI mà vẫn giữ khả năng cách ly và redeploy ổn định.
