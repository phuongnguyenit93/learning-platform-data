# Tải tài nguyên, ServiceLoader và phát hiện thành phần

Ứng dụng Java thường cần đọc tài nguyên đi kèm với class hoặc JAR: file cấu hình, template, schema, thông điệp, chứng thư, metadata plugin và danh sách thành phần mở rộng. Ứng dụng cũng có thể cần tìm các implementation của một interface để chọn bộ mã hóa, driver, bộ xử lý hoặc plugin phù hợp khi chạy.

Java cung cấp hai nhóm cơ chế liên quan:

- **Resource loading:** tìm và đọc tài nguyên thông qua Class, ClassLoader hoặc Module.
- **Service discovery:** phát hiện implementation của một service, thường thông qua ServiceLoader và Java Service Provider Interface (SPI).

Hiểu class loader nào đang tìm tài nguyên, đường dẫn resource được diễn giải ra sao và ServiceLoader sử dụng class loader nào giúp tránh các lỗi như không tìm thấy file trong JAR, chỉ phát hiện một plugin, provider không tương thích kiểu hoặc ứng dụng chạy khác nhau giữa IDE và môi trường triển khai.

Bài học thuộc chương **Bộ nạp lớp** của module **RUNTIME_JVM_RUNTIME**. Module khám phá hoạt động bên trong JVM từ nạp lớp, thực thi bytecode, JIT, mô hình bộ nhớ, GC đến cơ chế luồng và quản lý tài nguyên; đồng thời thực hành đọc GC log, thread dump, heap dump và Java Flight Recorder để giải thích lỗi và tối ưu runtime.

Sau bài học, bạn có thể:

- Phân biệt resource loading qua Class, ClassLoader và Module.
- Xác định cách viết đường dẫn resource tương đối và tuyệt đối.
- Đọc tài nguyên từ thư mục class output hoặc JAR bằng stream an toàn.
- Tìm nhiều resource cùng tên bằng getResources và hiểu ảnh hưởng của class loader.
- Khai báo service provider trên classpath và module path.
- Dùng ServiceLoader để tìm, duyệt và khởi tạo provider.
- Hiểu vai trò của thread context class loader trong ứng dụng có plugin hoặc framework.
- Thiết kế quy trình phát hiện thành phần có kiểm soát lỗi, vòng đời và khả năng tương thích.

## 1. Resource là gì và được lưu ở đâu?

Resource là dữ liệu mà ứng dụng cần đọc khi chạy nhưng không nhất thiết là bytecode của class. Ví dụ:

- File cấu hình như properties, YAML hoặc JSON.
- Template email, HTML hoặc báo cáo.
- Schema XML, JSON Schema hoặc dữ liệu kiểm thử.
- File ngôn ngữ và thông điệp quốc tế hóa.
- Metadata mô tả plugin hoặc service provider.
- Tệp dữ liệu mặc định được đóng gói trong JAR.

Resource thường được đóng gói cùng ứng dụng trong thư mục class output hoặc bên trong JAR:

~~~text
application/
+-- com/example/Main.class
+-- com/example/config/Defaults.class
+-- app.properties
+-- templates/
|   +-- invoice.html
+-- META-INF/
    +-- services/
        +-- com.example.spi.Formatter
~~~

Trong một JAR, các mục này là entry trong archive. Chúng không nhất thiết là file độc lập trên filesystem sau khi ứng dụng được triển khai.

### Resource path là tên logic

Resource API tìm tài nguyên theo tên đường dẫn, ví dụ:

~~~text
app.properties
com/example/config/defaults.properties
templates/invoice.html
META-INF/services/com.example.spi.Formatter
~~~

Tên resource thường dùng dấu gạch chéo / làm dấu phân tách, kể cả trên Windows. Không dùng dấu gạch chéo ngược (backslash) để ghép tên resource theo filesystem.

Tên resource thường phân biệt chữ hoa và chữ thường khi được lưu trong JAR hoặc trên filesystem phân biệt hoa thường. config/app.properties và Config/app.properties có thể là hai tên khác nhau.

### Resource không nhất thiết là File

Một resource có thể đến từ:

- Thư mục class output.
- JAR trên classpath.
- Module trong runtime image.
- Class loader tùy chỉnh.
- Cơ chế resource do framework hoặc container cung cấp.

Do đó, không nên giả định mọi resource URL đều chuyển được thành java.io.File hoặc java.nio.file.Path. URL có thể dùng protocol file:, jar:, jrt: hoặc protocol do implementation khác cung cấp.

## 2. Ba cách tìm resource phổ biến

Java có nhiều API để tìm resource. Lựa chọn API ảnh hưởng đến cách diễn giải đường dẫn và class loader được dùng.

### 2.1. Class.getResource

Class.getResource tìm resource tương đối với package của class nếu tên không bắt đầu bằng /. Nếu tên bắt đầu bằng /, tên được hiểu từ gốc resource namespace.

~~~java
package com.example.config;

public class Settings {
    public void load() {
        var relative = Settings.class.getResource("defaults.properties");
        var absolute = Settings.class.getResource("/app.properties");
    }
}
~~~

Hai lời gọi tìm:

- defaults.properties trong package resource com/example/config/.
- app.properties từ gốc resource namespace.

Khi resource được đặt cùng package với class, cách viết tương đối thường tiện lợi. Khi resource nằm ở gốc classpath hoặc module resource namespace, dùng đường dẫn bắt đầu bằng /.

### 2.2. ClassLoader.getResource

ClassLoader.getResource nhận tên resource không có dấu / ở đầu. Tên được tìm từ gốc resource namespace của class loader.

~~~java
ClassLoader loader = Settings.class.getClassLoader();

var defaults = loader.getResource(
        "com/example/config/defaults.properties");

var appConfig = loader.getResource("app.properties");
~~~

Nếu truyền /app.properties vào ClassLoader.getResource, tên đó không được diễn giải giống Class.getResource. Hãy bỏ dấu / đầu đường dẫn.

ClassLoader.getResource trả về URL hoặc null nếu không tìm thấy resource.

### 2.3. Module.getResourceAsStream

Với ứng dụng dùng Java Platform Module System (JPMS), Module cung cấp API để lấy resource trong module:

~~~java
Module module = Settings.class.getModule();

try (var input = module.getResourceAsStream(
        "com/example/config/defaults.properties")) {
    if (input == null) {
        throw new IllegalStateException("Resource not found");
    }
    // Đọc input stream.
}
~~~

Tên resource truyền vào Module.getResourceAsStream được tính từ gốc module và không có dấu / đầu.

Resource trong package của named module chịu quy tắc đóng gói module. Một số resource thuộc package không được mở có thể không truy cập được qua API resource từ module khác. Khi thiết kế module, cần quyết định rõ package nào được mở nếu resource cần được truy cập từ module khác theo cơ chế tương ứng.

### So sánh nhanh

| API | Cách diễn giải đường dẫn | Cơ chế tìm |
|---|---|---|
| Class.getResource("x") | Tương đối với package của class | Class loader/module gắn với class |
| Class.getResource("/x") | Từ gốc resource namespace | Class loader/module gắn với class |
| ClassLoader.getResource("x") | Từ gốc, không có / đầu | Class loader được gọi |
| Module.getResourceAsStream("x") | Từ gốc module, không có / đầu | Resource thuộc module đó |

Nếu không chắc class loader nào đang được dùng, hãy bắt đầu từ class đại diện của component hoặc truyền loader một cách tường minh thay vì dựa vào loader ngầm định.

## 3. Đọc resource an toàn bằng stream

Một cách phổ biến là lấy InputStream rồi đọc dữ liệu. Luôn đóng stream bằng try-with-resources.

Ví dụ đọc properties với UTF-8:

~~~java
import java.io.InputStream;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.util.Properties;

public final class AppConfig {
    public static Properties load() {
        Properties properties = new Properties();

        try (InputStream input =
                     AppConfig.class.getResourceAsStream("/app.properties")) {
            if (input == null) {
                throw new IllegalStateException(
                        "Missing resource: /app.properties");
            }

            try (var reader = new InputStreamReader(
                    input, StandardCharsets.UTF_8)) {
                properties.load(reader);
            }
        } catch (java.io.IOException e) {
            throw new IllegalStateException("Cannot read app.properties", e);
        }

        return properties;
    }
}
~~~

Ở đây:

- getResourceAsStream trả về null nếu không tìm thấy resource.
- InputStreamReader chỉ định rõ UTF-8 để đọc nội dung Unicode.
- try-with-resources đảm bảo reader và stream được đóng.
- Exception được bọc với thông tin resource để dễ chẩn đoán.

Lưu ý: Properties.load(InputStream) dùng quy tắc encoding truyền thống ISO-8859-1. Nếu file properties được lưu bằng UTF-8, dùng Properties.load(Reader) với InputStreamReader và StandardCharsets.UTF_8 như ví dụ.

### Đọc text thành String

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;

static String readText(String name) throws IOException {
    try (InputStream input =
                 Main.class.getResourceAsStream(name)) {
        if (input == null) {
            throw new IOException("Resource not found: " + name);
        }

        return new String(input.readAllBytes(), StandardCharsets.UTF_8);
    }
}
~~~

readAllBytes phù hợp với resource có kích thước nhỏ và được kiểm soát. Với file lớn, dữ liệu stream liên tục hoặc nội dung không giới hạn, nên đọc theo buffer thay vì tải toàn bộ vào bộ nhớ.

### Đọc URL và xử lý protocol

Nếu cần URL:

~~~java
var url = Main.class.getResource("/templates/invoice.html");

if (url == null) {
    throw new IllegalStateException("Template not found");
}

try (var input = url.openStream()) {
    // Đọc nội dung resource.
}
~~~

Không làm như sau một cách mặc định:

~~~java
// Không giả định URL resource luôn là file trên đĩa.
var file = new java.io.File(url.toURI());
~~~

Khi ứng dụng chạy từ JAR, URL có thể có dạng jar:file:...!/templates/invoice.html, không phải đường dẫn file thông thường. Nếu chỉ cần đọc dữ liệu, dùng URL.openStream hoặc getResourceAsStream. Chỉ chuyển sang Path khi đã xác định protocol là file hoặc đã mount JAR filesystem đúng cách.

## 4. Tìm một hay nhiều resource cùng tên

ClassLoader.getResource trả về một resource đầu tiên mà loader tìm được. Trong ứng dụng có nhiều JAR, có thể có nhiều resource trùng tên.

Ví dụ, hai thư viện cùng chứa:

~~~text
META-INF/app/extensions.properties
~~~

Nếu chỉ gọi getResource, ứng dụng chỉ nhận một URL theo thứ tự tìm kiếm của class loader. Muốn liệt kê tất cả resource trùng tên, dùng getResources.

~~~java
import java.io.IOException;
import java.net.URL;
import java.util.Enumeration;

static void listExtensionMetadata(ClassLoader loader)
        throws IOException {
    Enumeration<URL> resources =
            loader.getResources("META-INF/app/extensions.properties");

    while (resources.hasMoreElements()) {
        URL url = resources.nextElement();
        System.out.println(url);

        try (var input = url.openStream()) {
            // Đọc metadata tại URL này.
        }
    }
}
~~~

### Vì sao getResources quan trọng?

Một ứng dụng có thể được ghép từ nhiều JAR:

~~~text
application
|
+-- app.jar
|   +-- META-INF/app/extensions.properties
|
+-- plugin-a.jar
|   +-- META-INF/app/extensions.properties
|
+-- plugin-b.jar
    +-- META-INF/app/extensions.properties
~~~

getResources giúp tìm tất cả metadata cùng tên mà class loader có thể nhìn thấy. Ứng dụng có thể hợp nhất các khai báo đó thành một danh sách component.

### Thứ tự resource không nên được dùng làm hợp đồng

ClassLoader mặc định thường dùng cơ chế delegation tới parent loader trước khi tự tìm resource. Tuy nhiên, custom class loader có thể thay đổi cách tìm kiếm hoặc thứ tự.

Không nên giả định thứ tự URL luôn giống nhau giữa IDE, application server, plugin container và môi trường chạy độc lập. Nếu thứ tự có ý nghĩa nghiệp vụ, hãy ghi rõ priority trong metadata và sắp xếp sau khi đọc, thay vì dựa vào thứ tự enumeration.

### Resource trùng tên có thể gây nhầm cấu hình

Nếu hai JAR cùng chứa app.properties, getResource có thể trả về một file khác với file mà lập trình viên đang xem trong project. Khi điều tra:

1. In URL resource thực tế.
2. Dùng getResources để xem có bao nhiêu bản.
3. Kiểm tra class loader nào đang tìm.
4. Kiểm tra thứ tự classpath/module path.
5. Xác định quy tắc chọn hoặc hợp nhất cấu hình.

## 5. Service Provider Interface (SPI) và ServiceLoader

Resource loading giúp tìm dữ liệu. ServiceLoader giúp tìm các implementation của một service interface theo một quy ước chuẩn của Java.

SPI thường gồm:

- Một interface hoặc abstract service được module API công bố.
- Một hoặc nhiều provider triển khai service.
- Metadata mô tả provider để runtime phát hiện.
- Consumer dùng ServiceLoader để tìm và sử dụng provider.

Ví dụ, ứng dụng cần các bộ định dạng báo cáo:

~~~java
package com.example.spi;

public interface ReportFormatter {
    String format(Report report);
}
~~~

Provider thứ nhất:

~~~java
package com.example.csv;

import com.example.spi.Report;
import com.example.spi.ReportFormatter;

public final class CsvFormatter implements ReportFormatter {
    public String format(Report report) {
        return "CSV:" + report.title();
    }
}
~~~

Provider thứ hai:

~~~java
package com.example.json;

import com.example.spi.Report;
import com.example.spi.ReportFormatter;

public final class JsonFormatter implements ReportFormatter {
    public String format(Report report) {
        return "JSON:" + report.title();
    }
}
~~~

Consumer không cần import trực tiếp từng implementation. Nó có thể phát hiện provider qua ServiceLoader.

~~~java
import java.util.ServiceLoader;
import com.example.spi.ReportFormatter;

ServiceLoader<ReportFormatter> loader =
        ServiceLoader.load(ReportFormatter.class);

for (ReportFormatter formatter : loader) {
    System.out.println(formatter.getClass().getName());
}
~~~

Mô hình này giảm phụ thuộc compile-time giữa consumer và từng provider. Consumer chỉ cần biết service interface.

## 6. Khai báo provider trên classpath

Với ứng dụng dùng classpath hoặc unnamed module, ServiceLoader tìm file cấu hình theo quy ước:

~~~text
META-INF/services/<fully-qualified-service-name>
~~~

Với service com.example.spi.ReportFormatter, tên file là:

~~~text
META-INF/services/com.example.spi.ReportFormatter
~~~

Nội dung ví dụ:

~~~text
com.example.csv.CsvFormatter
com.example.json.JsonFormatter
~~~

Mỗi dòng là tên đầy đủ của một provider class. File được đọc theo UTF-8; có thể có khoảng trắng và dòng comment bắt đầu bằng #.

Một JAR provider có thể có cấu trúc:

~~~text
report-csv.jar
+-- com/example/csv/CsvFormatter.class
+-- META-INF/
    +-- services/
        +-- com.example.spi.ReportFormatter
~~~

Khi JAR này nằm trong classpath mà class loader dùng cho ServiceLoader có thể nhìn thấy, provider được khai báo có thể được phát hiện.

### Điều kiện của provider trên classpath

Với provider được khai báo trong file META-INF/services trên classpath:

- Tên provider phải đúng binary name của class.
- Provider phải được tìm thấy bởi class loader dùng để load service.
- Provider class phải public, concrete và triển khai service type.
- Provider cần public no-argument constructor để ServiceLoader tạo instance theo cơ chế classpath provider.
- Service interface phải là cùng một class identity mà provider triển khai.

Nếu class không thể nạp hoặc khởi tạo, ServiceLoader có thể ném ServiceConfigurationError khi duyệt provider.

### Nhiều JAR cùng khai báo một service

Mỗi JAR có thể chứa file META-INF/services với cùng tên service. ServiceLoader có thể tổng hợp các khai báo mà class loader tìm thấy.

Ví dụ:

~~~text
provider-csv.jar
  META-INF/services/com.example.spi.ReportFormatter
    com.example.csv.CsvFormatter

provider-json.jar
  META-INF/services/com.example.spi.ReportFormatter
    com.example.json.JsonFormatter
~~~

Consumer có thể tìm cả hai provider mà không cần sửa code khi thêm JAR mới vào môi trường runtime, miễn là class loader và cấu hình đóng gói đúng.

## 7. Khai báo provider trên module path

Với JPMS, provider có thể được khai báo trong module descriptor thay vì file META-INF/services.

Module API định nghĩa service interface và export package API:

~~~java
module com.example.report.api {
    exports com.example.spi;
}
~~~

Module consumer khai báo sử dụng service:

~~~java
module com.example.report.app {
    requires com.example.report.api;
    uses com.example.spi.ReportFormatter;
}
~~~

Module provider khai báo implementation:

~~~java
module com.example.report.csv {
    requires com.example.report.api;

    provides com.example.spi.ReportFormatter
        with com.example.csv.CsvFormatter;
}
~~~

Cú pháp:

~~~java
uses <service-type>;
provides <service-type> with <provider-type>;
~~~

### Provider class trong named module

Provider được khai báo trong module descriptor cần tuân thủ quy tắc provider của ServiceLoader. Thông thường, provider class là public và có public no-argument constructor. Named module cũng có thể khai báo public static provider method tên provider trả về service type; trong trường hợp này class cung cấp method không bắt buộc phải trực tiếp implement service interface.

Ví dụ provider method:

~~~java
package com.example.csv;

import com.example.spi.ReportFormatter;

public final class CsvProvider {
    public static ReportFormatter provider() {
        return new CsvFormatter();
    }
}
~~~

Module descriptor:

~~~java
module com.example.report.csv {
    requires com.example.report.api;

    provides com.example.spi.ReportFormatter
        with com.example.csv.CsvProvider;
}
~~~

Provider method hữu ích khi việc tạo implementation cần factory, cấu hình hoặc lựa chọn object cụ thể.

### uses là khai báo ở phía consumer

Trong named module, module dùng ServiceLoader phải khai báo uses cho service type. Nếu thiếu khai báo này, việc tìm service trong ngữ cảnh module có thể thất bại với lỗi cấu hình service.

Provider module cần được resolve vào module layer đang được sử dụng. Chỉ có file JAR nằm đâu đó trên đĩa không đồng nghĩa provider module đã được đưa vào layer hoặc được runtime nhìn thấy.

### ServiceLoader theo module layer

Khi ứng dụng tạo module layer riêng, có thể dùng overload nhận ModuleLayer:

~~~java
ServiceLoader<ReportFormatter> loader =
        ServiceLoader.load(moduleLayer, ReportFormatter.class);
~~~

Cách này phù hợp với hệ thống plugin dùng module layer để nạp một nhóm module độc lập. Nó giúp phạm vi phát hiện provider gắn với layer thay vì chỉ dựa trên context class loader mặc định.

## 8. Duyệt provider và thời điểm khởi tạo

ServiceLoader hỗ trợ duyệt provider qua iterator hoặc stream.

### Iterator

~~~java
ServiceLoader<ReportFormatter> loader =
        ServiceLoader.load(ReportFormatter.class);

for (ReportFormatter formatter : loader) {
    String output = formatter.format(report);
    System.out.println(output);
}
~~~

Provider được phát hiện và tạo instance khi cần duyệt. Việc tạo instance có thể chạy constructor hoặc provider method, vì vậy quá trình duyệt không phải lúc nào cũng là thao tác metadata thuần túy.

ServiceLoader cache provider đã được nạp trong instance loader. Các lần duyệt sau có thể tái sử dụng provider đã được cache.

### Stream và Provider

Java 9 trở lên cung cấp stream để xem thông tin provider trước khi tạo instance:

~~~java
ServiceLoader<ReportFormatter> loader =
        ServiceLoader.load(ReportFormatter.class);

loader.stream()
        .map(ServiceLoader.Provider::type)
        .forEach(type -> System.out.println(type.getName()));
~~~

Provider.type() cho biết kiểu provider. Khi cần instance, gọi Provider.get():

~~~java
loader.stream()
        .filter(provider ->
                provider.type().getName().contains("Csv"))
        .map(ServiceLoader.Provider::get)
        .forEach(formatter -> System.out.println(formatter.getClass()));
~~~

Stream cho phép lọc dựa trên metadata kiểu trước khi tạo provider. Tuy nhiên, việc phân tích provider configuration và nạp class vẫn có thể diễn ra trong quá trình duyệt stream.

### Provider lazy không có nghĩa lỗi không bao giờ xảy ra

Một số lỗi chỉ xuất hiện khi ServiceLoader thực sự duyệt tới provider có vấn đề:

- Provider class không tìm thấy.
- Provider không có constructor hoặc provider method hợp lệ.
- Provider không tương thích service type.
- Constructor hoặc provider method ném exception.
- Metadata khai báo sai tên class hoặc sai cú pháp.

Các lỗi cấu hình service thường được biểu diễn bằng ServiceConfigurationError. Hãy giữ nguyên cause khi ghi log để tìm nguyên nhân gốc.

### reload()

ServiceLoader có phương thức reload() để xóa cache provider đã nạp, cho phép lần duyệt tiếp theo tìm lại provider theo cơ chế của loader.

~~~java
loader.reload();
~~~

reload() không tự thêm JAR mới vào classpath của một class loader đã được tạo, cũng không thay đổi module layer đã resolve. Muốn phát hiện plugin mới, ứng dụng thường phải tạo class loader hoặc module layer phù hợp, rồi tạo ServiceLoader mới hoặc reload trong phạm vi có thể nhìn thấy provider đó.

ServiceLoader không được thiết kế để dùng đồng thời an toàn từ nhiều thread mà không có đồng bộ bên ngoài. Tránh chia sẻ cùng một instance ServiceLoader cho nhiều thread cùng duyệt hoặc gọi reload.

## 9. Thread context class loader

Trong ứng dụng đơn giản, class loader của class hiện tại thường đủ để tìm dependency. Nhưng trong framework, application server, executor hoặc plugin system, code thư viện có thể cần tìm class/resource thuộc ứng dụng gọi nó.

Java có **thread context class loader (TCCL)** để truyền ngữ cảnh class loading theo thread.

Lấy TCCL:

~~~java
ClassLoader contextLoader =
        Thread.currentThread().getContextClassLoader();
~~~

Đặt TCCL:

~~~java
Thread thread = Thread.currentThread();
ClassLoader previous = thread.getContextClassLoader();

try {
    thread.setContextClassLoader(pluginLoader);
    runFrameworkOperation();
} finally {
    thread.setContextClassLoader(previous);
}
~~~

TCCL thường được framework hoặc thư viện dùng để tìm provider, driver hoặc resource trong ngữ cảnh của ứng dụng. Ví dụ, ServiceLoader.load(Service.class) sử dụng thread context class loader của thread hiện tại theo quy tắc API.

### Vì sao TCCL quan trọng?

Giả sử:

- Framework được load bởi parent class loader.
- Plugin được load bởi child class loader.
- Framework gọi một thư viện cần phát hiện provider do plugin cung cấp.

Nếu thư viện chỉ dùng defining class loader của chính nó, nó có thể không nhìn thấy provider ở child loader. TCCL cho phép container đặt loader phù hợp để code framework có thể tìm provider trong ngữ cảnh ứng dụng.

### Tránh để TCCL bị thay đổi ngoài ý muốn

Nếu thay TCCL, luôn khôi phục giá trị cũ trong finally. Nếu không, thread được tái sử dụng trong thread pool có thể giữ class loader của plugin hoặc ứng dụng trước đó.

Điều này có thể gây:

- Resource hoặc provider được tìm trong sai ứng dụng.
- Class loader của ứng dụng cũ bị giữ lại.
- Memory leak khi redeploy ứng dụng trong container.
- Hành vi khó tái hiện vì chỉ một số thread có context loader khác nhau.

## 10. Phát hiện component và plugin

ServiceLoader là lựa chọn chuẩn khi component có thể được mô hình hóa bằng service interface. Tuy nhiên, một số hệ thống cần metadata phong phú hơn như tên hiển thị, priority, capability, phiên bản hoặc điều kiện kích hoạt.

Có thể xây dựng registry bằng resource metadata tùy chỉnh.

Ví dụ, mỗi JAR chứa:

~~~text
META-INF/app/components.properties
~~~

Nội dung:

~~~properties
component.csv=com.example.csv.CsvFormatter
component.json=com.example.json.JsonFormatter
~~~

Ứng dụng có thể dùng getResources để tìm tất cả file metadata, đọc chúng và xây registry. Nếu dùng properties có Unicode, đọc bằng Reader với UTF-8 như ví dụ trước.

Một dạng index riêng có thể chứa:

~~~text
com.example.csv.CsvFormatter
com.example.json.JsonFormatter
~~~

Mỗi dòng mô tả một component. Đây là quy ước do ứng dụng tự định nghĩa; JVM không tự động hiểu các file metadata tùy chỉnh này.

### ServiceLoader hay custom registry?

| Nhu cầu | Cơ chế phù hợp |
|---|---|
| Tìm implementation của một interface | ServiceLoader |
| Provider có thể được thêm bằng JAR mới | ServiceLoader hoặc metadata registry |
| Cần nhiều metadata như priority, capability | ServiceLoader kết hợp annotation/config, hoặc custom registry |
| Cần tìm mọi resource cùng tên trong nhiều JAR | ClassLoader.getResources |
| Cần quét class theo annotation | Thư viện/framework scanning chuyên dụng hoặc metadata index |
| Plugin được cô lập theo module layer | ServiceLoader.load(ModuleLayer, Service) |
| Cần kiểm soát class loader cho plugin | ServiceLoader.load(service, pluginLoader) hoặc loader riêng |

Java SE không cung cấp một API chuẩn để quét toàn bộ classpath và tự tìm mọi class có annotation bất kỳ. Classpath scanning thường do framework thực hiện bằng cách duyệt JAR/directory hoặc dùng index được tạo khi build. Hãy phân biệt cơ chế framework với tính năng chuẩn của JVM.

## 11. Thiết kế plugin với class loader riêng

Một plugin system đơn giản có thể dùng một class loader cho mỗi plugin:

~~~text
Application
|
+-- API / Service interface (parent loader)
|
+-- Plugin loader A
|   +-- Plugin A implementation
|   +-- Plugin A dependencies
|
+-- Plugin loader B
    +-- Plugin B implementation
    +-- Plugin B dependencies
~~~

Điểm quan trọng là service interface nên được định nghĩa ở một loader dùng chung, thường là parent loader. Các plugin có thể triển khai interface đó bằng class của loader riêng.

Nếu plugin tự đóng gói một bản copy của service interface và child loader định nghĩa lại interface đó, provider có thể không được xem là implementation của service type mà ứng dụng đang dùng. Hai class cùng tên nhưng khác defining class loader vẫn là hai kiểu khác nhau.

### Ví dụ load provider bằng loader tường minh

~~~java
ClassLoader pluginLoader = createPluginClassLoader(pluginPath);

ServiceLoader<ReportFormatter> loader =
        ServiceLoader.load(ReportFormatter.class, pluginLoader);

for (ReportFormatter formatter : loader) {
    register(formatter);
}
~~~

Đoạn code minh họa ý tưởng. createPluginClassLoader cần được thiết kế với parent phù hợp, quy tắc delegation, quyền truy cập và vòng đời đóng loader.

### Đóng URLClassLoader

Nếu dùng URLClassLoader để nạp plugin từ JAR, URLClassLoader implements Closeable. Khi plugin được dỡ bỏ và không còn dùng, hãy đóng loader:

~~~java
try (var pluginLoader = new java.net.URLClassLoader(
        pluginUrls,
        ReportFormatter.class.getClassLoader())) {

    ServiceLoader<ReportFormatter> services =
            ServiceLoader.load(ReportFormatter.class, pluginLoader);

    for (ReportFormatter formatter : services) {
        register(formatter);
    }
}
~~~

Ví dụ này chỉ minh họa đóng loader sau khi sử dụng. Trong ứng dụng thực tế, không thể đóng loader ngay khi thoát khỏi block nếu provider hoặc class của plugin vẫn còn được dùng. Cần có quy trình dừng plugin, giải phóng thread, callback, executor, resource và tham chiếu trước khi đóng loader.

Đóng URLClassLoader giải phóng các tài nguyên mà loader quản lý; điều đó không tự bảo đảm class của plugin được unload ngay lập tức. Class unloading phụ thuộc class loader không còn reachable và điều kiện GC phù hợp.

### Thread và resource có thể giữ plugin sống

Một plugin có thể không unload nếu còn tham chiếu từ:

- Thread đang chạy code của plugin.
- ThreadLocal trên thread pool.
- TCCL của thread dùng chung.
- Static registry của ứng dụng.
- Listener hoặc callback chưa đăng ký hủy.
- Executor hoặc timer do plugin tạo.
- ServiceLoader/provider instance được cache và giữ lại.

Khi hỗ trợ reload plugin, cần xác định rõ ai sở hữu các thread, listener, cache và provider instance, rồi dọn các tham chiếu trước khi bỏ loader.

## 12. Lỗi thường gặp khi tải resource và phát hiện service

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| getResource trả về null | Sai đường dẫn, sai chữ hoa/thường hoặc resource không được đóng gói | In tên resource, kiểm tra nội dung JAR và class output |
| Class.getResource tìm sai vị trí | Nhầm đường dẫn tương đối với package và đường dẫn bắt đầu bằng / | Xem package của class và thêm/bỏ / đúng cách |
| ClassLoader.getResource không tìm thấy | Đưa dấu / đầu tên hoặc gọi sai loader | Dùng tên từ gốc không có /, kiểm tra loader |
| Resource đọc được trong IDE nhưng thiếu trong JAR | Build không copy resource hoặc resource nằm ngoài source/resource root | Kiểm tra JAR bằng công cụ liệt kê archive |
| Đọc resource từ JAR bị lỗi FileNotFound | Chuyển URL jar: thành File | Dùng openStream hoặc getResourceAsStream |
| Chỉ tìm thấy một file metadata | Dùng getResource thay vì getResources | Liệt kê toàn bộ URL cùng tên |
| ServiceLoader không phát hiện provider | Thiếu META-INF/services hoặc thiếu uses/provides trong module | Kiểm tra JAR/module descriptor và loader |
| ServiceConfigurationError | Provider name sai, class không load được hoặc constructor/provider method lỗi | Đọc cause và kiểm tra metadata |
| Provider không assignable | Service interface bị nạp bởi loader khác | Kiểm tra defining loader của service và provider |
| Plugin mới không xuất hiện sau reload | Class loader/module layer hiện tại không nhìn thấy JAR mới | Tạo loader/layer phù hợp rồi tạo ServiceLoader tương ứng |
| Plugin không unload sau redeploy | Thread, TCCL, ThreadLocal hoặc registry vẫn giữ loader | Dọn vòng đời và kiểm tra heap dump/GC roots |

### Kiểm tra nội dung JAR

Có thể dùng lệnh JDK:

~~~bash
jar tf application.jar
~~~

Tìm các đường dẫn như:

~~~text
app.properties
templates/invoice.html
META-INF/services/com.example.spi.ReportFormatter
~~~

Nếu resource không xuất hiện trong danh sách entry, vấn đề nằm ở đóng gói hoặc cấu hình build trước khi đến bước tìm resource trong JVM.

### In nguồn resource thực tế

~~~java
var url = Main.class.getResource("/app.properties");
System.out.println("app.properties = " + url);
~~~

Nếu có nhiều bản:

~~~java
var loader = Main.class.getClassLoader();
var all = loader.getResources("app.properties");

while (all.hasMoreElements()) {
    System.out.println(all.nextElement());
}
~~~

URL cho biết resource đến từ thư mục, JAR hay một protocol khác. Đây là bước chẩn đoán nhanh khi môi trường runtime chọn nhầm cấu hình.

## 13. Quy trình điều tra service không được phát hiện

Khi ServiceLoader không tìm thấy provider, hãy kiểm tra theo thứ tự:

1. **Service type:** xác nhận đúng interface hoặc abstract service mà consumer đang yêu cầu.
2. **Provider metadata:** với classpath, kiểm tra tên file META-INF/services và tên provider trong từng dòng.
3. **Module descriptor:** với named module, kiểm tra uses ở consumer và provides ... with ... ở provider.
4. **Runtime packaging:** xác nhận JAR/module provider thực sự nằm trong classpath hoặc module layer được dùng.
5. **Class loader:** in defining loader của service interface và provider class; xác nhận loader nhìn thấy cùng service type.
6. **Provider construction:** kiểm tra public no-argument constructor hoặc public static provider method theo loại provider.
7. **Duyệt provider:** ghi log quanh iterator/stream vì lỗi có thể chỉ xuất hiện khi provider được nạp hoặc khởi tạo.
8. **Provider dependencies:** kiểm tra class mà constructor/provider method cần có mặt và tương thích.
9. **Module layer:** nếu dùng JPMS, xác nhận provider module đã được resolve vào layer.
10. **Cache và reload:** xác định ServiceLoader instance có cache cũ hay không; tạo loader phù hợp nếu plugin set đã thay đổi.

Đừng chỉ kiểm tra file service descriptor trong project source. Hãy kiểm tra descriptor nằm trong JAR cuối cùng và class loader thực tế đang đọc descriptor đó.

## 14. Bài tập tự kiểm tra

### Bài 1: Đường dẫn resource tương đối và tuyệt đối

Một class nằm trong package com.example.config cần đọc defaults.properties cùng package và app.properties ở gốc resource namespace.

**Câu hỏi:** Hãy viết hai lời gọi Class.getResource phù hợp. Nếu dùng ClassLoader.getResource, đường dẫn cần thay đổi như thế nào?

**Gợi ý:** Class.getResource cho phép đường dẫn tương đối package hoặc bắt đầu bằng /; ClassLoader.getResource dùng tên từ gốc và bỏ / đầu.

### Bài 2: Tìm resource trùng tên

Hai JAR cùng chứa META-INF/app/extensions.properties. Ứng dụng chỉ đọc được file ở JAR thứ nhất.

**Câu hỏi:** Vì sao getResource có thể chỉ trả về một URL? Hãy dùng getResources để liệt kê tất cả metadata và đề xuất cách hợp nhất.

**Gợi ý:** Không phụ thuộc thứ tự enumeration nếu priority là quy tắc nghiệp vụ.

### Bài 3: Khai báo ServiceLoader trên classpath

Bạn có interface PaymentProcessor và hai implementation CardProcessor, WalletProcessor.

**Câu hỏi:** File service descriptor cần có tên gì và nội dung ra sao? Những điều kiện nào provider phải đáp ứng để ServiceLoader tạo instance?

**Gợi ý:** Đường dẫn nằm dưới META-INF/services và tên file là fully qualified name của service interface.

### Bài 4: Khai báo service trên module path

Một module ứng dụng sử dụng ReportFormatter, còn module khác cung cấp CsvFormatter.

**Câu hỏi:** Consumer cần khai báo directive nào? Provider module cần khai báo directive nào?

**Gợi ý:** Phân biệt uses với provides ... with ....

### Bài 5: Provider không được phát hiện trong plugin

Framework nằm ở parent class loader, plugin nằm trong child class loader và plugin chứa service provider. ServiceLoader.load(Service.class) không tìm thấy provider.

**Câu hỏi:** Vai trò của thread context class loader là gì? Hãy thử dùng overload nhận class loader tường minh và xác nhận service interface được chia sẻ từ loader cha.

**Gợi ý:** Cùng tên class chưa đủ; defining class loader quyết định class identity.

### Bài 6: Plugin không unload

Sau khi reload plugin, heap dump vẫn cho thấy class loader cũ reachable.

**Câu hỏi:** Những tham chiếu nào có thể giữ loader sống? Hãy đề xuất thứ tự dừng thread, xóa ThreadLocal, khôi phục TCCL, hủy listener và đóng URLClassLoader.

**Gợi ý:** Đóng loader không tự xóa mọi tham chiếu tới class hoặc object đã được load.

## 15. Ghi nhớ khi tải tài nguyên và phát hiện thành phần

Khi một resource hoặc provider không được tìm thấy, hãy trả lời bốn câu hỏi:

1. **Tên resource/service chính xác là gì?** Kiểm tra package, dấu /, chữ hoa/thường và service binary name.
2. **Ai đang tìm?** Xác định Class, ClassLoader, Module hoặc thread context class loader được dùng.
3. **Resource/provider được đóng gói ở đâu?** Kiểm tra thư mục output, JAR entry, service descriptor hoặc module descriptor.
4. **Vòng đời được quản lý thế nào?** Đóng stream, quản lý provider cache, dừng plugin thread và giải phóng class loader khi cần.

Dùng Class hoặc Module khi resource gắn với một thành phần cụ thể; dùng ClassLoader khi cần chọn loader hoặc tìm resource theo tên; dùng getResources khi cần tổng hợp metadata từ nhiều JAR. Dùng ServiceLoader cho SPI tiêu chuẩn và custom registry khi cần metadata riêng. Với plugin, hãy coi class loader, TCCL, thread và provider instance là một phần của vòng đời component để tránh lỗi discovery và rò rỉ bộ nhớ khi triển khai hoặc reload.

