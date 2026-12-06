# Thread context class loader và tích hợp thư viện mở rộng

Trong một ứng dụng Java có plugin, framework hoặc thư viện mở rộng, mã đang chạy có thể được nạp bởi một class loader nhưng cần tìm lớp và tài nguyên do một class loader khác quản lý. Trường hợp điển hình là framework được nạp ở loader cha, còn ứng dụng hoặc plugin được nạp ở loader con. Theo cơ chế parent delegation, loader cha không tự nhìn thấy các lớp chỉ tồn tại trong loader con.

**Thread context class loader (TCCL)** cung cấp một cách để mã đang chạy yêu cầu tìm lớp hoặc tài nguyên thông qua class loader gắn với thread hiện tại. Cơ chế này đặc biệt hữu ích cho Service Provider Interface (SPI), ServiceLoader, framework và thư viện mở rộng cần khám phá implementation do ứng dụng cung cấp.

TCCL là thuộc tính của từng thread, có thể thay đổi trong runtime và được kế thừa khi tạo thread mới theo quy tắc của Java. Vì thế, việc sử dụng nó cần có phạm vi rõ ràng, khôi phục giá trị cũ sau khi gọi plugin và quản lý chặt chẽ thread pool. Nếu một thread sống lâu giữ TCCL trỏ tới class loader của ứng dụng đã undeploy, class loader đó có thể không được thu hồi.

Bài học giải thích TCCL hoạt động ra sao, cách nó kết nối framework với SPI và plugin, cách chọn giữa TCCL với loader tường minh, và cách tránh lỗi namespace, rò rỉ class loader cùng nhiễm context giữa các task.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích TCCL là gì và phân biệt nó với defining class loader, system class loader.
2. Mô tả cách thread mới kế thừa context class loader và hệ quả với executor/thread pool.
3. Giải thích vì sao framework được nạp ở parent loader cần TCCL để khám phá provider ở child loader.
4. Sử dụng ServiceLoader với TCCL, loader tường minh và module layer.
5. Tìm tài nguyên bằng context class loader và phân tích kết quả khi có nhiều resource trùng tên.
6. Thiết kế phạm vi thay đổi TCCL an toàn bằng try/finally hoặc AutoCloseable.
7. Tổ chức API và plugin class loader để tránh lỗi kiểu dữ liệu do nạp trùng interface.
8. Phòng tránh class loader leak khi dừng plugin hoặc undeploy ứng dụng.
9. Chẩn đoán lỗi SPI, thiếu provider, sai loader và TCCL bị giữ sai trên thread.

## 1. Vì sao cần Thread Context Class Loader?

### 1.1. Parent delegation tạo ra ranh giới nhìn thấy lớp

Trong mô hình class loader phân cấp phổ biến, loader con có thể hỏi loader cha trước khi tự tìm lớp. Loader cha thường không thể nhìn thấy các lớp chỉ có trong loader con.

Ví dụ trong một máy chủ ứng dụng:

~~~text
Bootstrap / Platform loaders
          |
          v
Application server loader
          |
          +--------------------+
          |                    |
          v                    v
      Web app A             Web app B
      app classes           app classes
      libraries A           libraries B
~~~

Framework của máy chủ có thể được nạp ở Application server loader. Các lớp nghiệp vụ và thư viện riêng của từng ứng dụng được nạp bởi loader con tương ứng.

Khi framework cần gọi một API mà ứng dụng triển khai, nó gặp vấn đề: mã framework ở loader cha không thể tự tìm implementation chỉ nằm trong loader con bằng cách dùng defining loader của chính framework.

TCCL giải quyết nhu cầu này bằng cách cho phép framework hỏi loader gắn với thread hiện tại. Trong môi trường server, container có thể thiết lập TCCL của request thread thành class loader của ứng dụng đang xử lý request.

### 1.2. TCCL là gì?

Mỗi Java Thread có một context class loader. Có thể đọc hoặc thay đổi bằng:

~~~java
Thread thread = Thread.currentThread();

ClassLoader loader = thread.getContextClassLoader();
thread.setContextClassLoader(loader);
~~~

Hai phương thức quan trọng:

- **getContextClassLoader():** trả về context class loader của thread hiện tại.
- **setContextClassLoader(loader):** thay đổi context class loader của thread hiện tại.

TCCL là một tham chiếu class loader gắn với thread. Nó không thay đổi class loader đã định nghĩa lớp đang chạy, cũng không thay đổi danh tính của các lớp đã được nạp.

TCCL thường được dùng bởi API hoặc thư viện có chủ đích tra cứu thông qua context loader. Một số API có overload nhận loader trực tiếp; khi có thể truyền loader rõ ràng, cách đó thường dễ kiểm soát hơn.

### 1.3. TCCL khác defining loader và system loader

| Khái niệm | Ý nghĩa | Phạm vi |
|---|---|---|
| Defining class loader | Loader đã định nghĩa một lớp cụ thể | Gắn với từng định nghĩa lớp |
| Context class loader | Loader được thread hiện tại cung cấp cho mã cần tra cứu theo context | Gắn với từng thread, có thể thay đổi |
| System class loader | Loader hệ thống dùng để nạp lớp ứng dụng theo cấu hình khởi chạy | Một loader ở phạm vi JVM |
| Bootstrap loader | Loader đặc biệt định nghĩa các lớp nền tảng cốt lõi | Không phải đối tượng ClassLoader Java thông thường |

Ví dụ, lớp FrameworkEngine có thể được định nghĩa bởi server loader nhưng chạy trên thread có TCCL là web-app loader. Khi framework gọi ServiceLoader.load(Extension.class), ServiceLoader có thể dùng TCCL để tìm provider thuộc ứng dụng.

Điều này không có nghĩa FrameworkEngine đã được định nghĩa lại bởi web-app loader. Defining loader của FrameworkEngine vẫn là server loader.

### 1.4. TCCL không phải một cấp mới trong cây class loader

TCCL không tự tạo một class loader mới và cũng không thay đổi quan hệ parent-child giữa các loader. Nó chỉ cung cấp một tham chiếu để API có thể chọn loader dùng cho một thao tác tra cứu.

~~~mermaid
flowchart TD
    A["Framework class được định nghĩa ở parent loader"] --> B["Framework cần tìm extension"]
    B --> C["Đọc TCCL của thread hiện tại"]
    C --> D["TCCL trỏ tới application/plugin loader"]
    D --> E["Tra cứu provider hoặc resource"]
    E --> F["Trả về implementation do ứng dụng cung cấp"]
~~~

TCCL là một cơ chế phối hợp giữa các thành phần có class loader khác nhau. Nó không phá bỏ quy tắc visibility của từng loader và không bảo đảm mọi lớp đều có thể được nạp từ mọi nơi.

## 2. Vòng đời và kế thừa TCCL theo thread

### 2.1. Thread mới kế thừa context loader

Khi một thread mới được tạo, context class loader mặc định của thread mới được thiết lập theo context class loader của thread tạo ra nó. Có thể thay đổi giá trị sau khi tạo thread bằng setContextClassLoader().

Ví dụ:

~~~java
ClassLoader applicationLoader =
        Thread.currentThread().getContextClassLoader();

Thread worker = new Thread(() -> {
    ClassLoader current =
            Thread.currentThread().getContextClassLoader();

    System.out.println(current);
}, "extension-worker");

worker.start();
~~~

Nếu thread tạo worker đang có TCCL là applicationLoader tại thời điểm tạo worker, worker thường kế thừa giá trị đó.

Điểm cần chú ý là TCCL được kế thừa khi thread được tạo, không phải tự động cập nhật theo TCCL của thread gửi từng task sau này.

### 2.2. Thread pool có thể giữ TCCL từ lúc tạo worker

Executor thường tạo worker khi cần, có thể tạo ngay khi khởi tạo hoặc tạo muộn khi task đầu tiên được submit. TCCL mặc định của worker phụ thuộc thread đã tạo worker tại thời điểm đó.

~~~java
ExecutorService executor = Executors.newFixedThreadPool(4);
~~~

Nếu executor tạo worker trong khi thread tạo executor đang mang TCCL của ứng dụng A, worker có thể kế thừa loader của A. Nếu executor được dùng lại để chạy task của ứng dụng B, TCCL không tự đổi sang loader B chỉ vì task đến từ B.

Ngược lại, nếu một task tự thay đổi TCCL và không khôi phục, task kế tiếp chạy trên cùng worker có thể nhận nhầm context loader.

Với thread pool, cần quản lý TCCL tại ranh giới thực thi từng task hoặc cấu hình ThreadFactory rõ ràng. Không nên giả định TCCL của worker luôn phản ánh ứng dụng gửi task gần nhất.

### 2.3. TCCL của thread không phải thuộc tính của task

Một task trong executor không sở hữu thread chạy nó. Nhiều task có thể lần lượt dùng cùng một worker thread. Vì TCCL nằm trên thread, thay đổi TCCL trong một task sẽ tồn tại trên worker sau khi task kết thúc nếu không được khôi phục.

~~~text
Worker thread:
    TCCL = loader A

    Task A bắt đầu
    Task A đổi TCCL thành loader B
    Task A kết thúc nhưng quên khôi phục

    Task B bắt đầu
    Task B thấy TCCL vẫn là loader B
    Task B tra cứu nhầm resource/provider
~~~

Đây là lỗi context contamination. Nó có thể dẫn tới provider không đúng, đọc nhầm cấu hình, ClassCastException hoặc rò rỉ class loader.

### 2.4. Thiết lập TCCL bằng ThreadFactory

Nếu một executor chỉ phục vụ một ứng dụng hoặc một nhóm plugin, có thể đặt TCCL ngay khi tạo worker:

~~~java
ClassLoader applicationLoader = MyApplication.class.getClassLoader();

ThreadFactory factory = runnable -> {
    Thread thread = new Thread(runnable, "application-worker");
    thread.setContextClassLoader(applicationLoader);
    return thread;
};

ExecutorService executor =
        Executors.newFixedThreadPool(4, factory);
~~~

Cách này phù hợp khi vòng đời executor gắn với vòng đời loader đã chọn. Khi ứng dụng hoặc plugin dừng, cần shutdown executor và giải phóng tham chiếu tới loader.

Với executor dùng chung cho nhiều ứng dụng, một TCCL cố định không đủ để biểu diễn context của mọi task. Khi đó, hãy truyền loader rõ ràng cho API hoặc đặt TCCL tạm thời quanh task rồi khôi phục.

## 3. TCCL và Service Provider Interface (SPI)

### 3.1. SPI tách API khỏi implementation

Service Provider Interface là một mẫu tích hợp trong đó một thư viện công bố interface hoặc abstract service, còn ứng dụng hay plugin cung cấp implementation.

Ví dụ, framework định nghĩa API:

~~~java
package com.example.spi;

public interface Formatter {
    String format(String input);
}
~~~

Plugin cung cấp implementation:

~~~java
package com.example.plugin;

import com.example.spi.Formatter;

public class JsonFormatter implements Formatter {
    @Override
    public String format(String input) {
        return "{\"value\":\"" + input + "\"}";
    }
}
~~~

Framework có thể được nạp bởi loader cha; JsonFormatter được nạp bởi loader của ứng dụng hoặc plugin.

Để tích hợp thành công, interface Formatter cần được chia sẻ qua một loader chung mà cả framework và provider đều nhìn thấy. Thông thường API được đặt ở loader cha, implementation nằm ở loader con.

### 3.2. ServiceLoader.load dùng TCCL

Với classpath, ServiceLoader có overload:

~~~java
ServiceLoader<Formatter> services =
        ServiceLoader.load(Formatter.class);
~~~

Overload này dùng context class loader của thread hiện tại để tìm provider. Đây là một trong những trường hợp sử dụng TCCL quan trọng nhất trong Java.

Nếu muốn chỉ định loader rõ ràng, có thể dùng:

~~~java
ServiceLoader<Formatter> services =
        ServiceLoader.load(Formatter.class, pluginLoader);
~~~

Cách thứ hai giúp thao tác tra cứu không phụ thuộc TCCL hiện tại của thread. Khi code chạy trong thread pool dùng chung hoặc môi trường có nhiều ứng dụng, truyền loader tường minh thường dễ kiểm soát hơn.

### 3.3. Cấu hình provider trên classpath

Với provider theo cơ chế classpath, JAR của plugin có thể chứa file:

~~~text
META-INF/services/com.example.spi.Formatter
~~~

Nội dung file liệt kê tên nhị phân của provider, mỗi provider trên một dòng:

~~~text
com.example.plugin.JsonFormatter
com.example.plugin.XmlFormatter
~~~

ServiceLoader tìm cấu hình provider thông qua loader được chọn, nạp provider và tạo instance khi duyệt danh sách provider.

Ví dụ:

~~~java
ServiceLoader<Formatter> services =
        ServiceLoader.load(Formatter.class, pluginLoader);

for (Formatter formatter : services) {
    System.out.println(formatter.format("hello"));
}
~~~

Với provider kiểu classpath truyền thống, lớp provider cần đáp ứng quy tắc constructor public không tham số của ServiceLoader. Cấu hình sai, provider không tìm thấy hoặc provider không tương thích có thể dẫn tới ServiceConfigurationError.

Việc duyệt ServiceLoader có thể kích hoạt nạp lớp và khởi tạo provider. Không nên giả định việc tạo đối tượng ServiceLoader đã tạo sẵn mọi implementation.

### 3.4. ServiceLoader trong Java Platform Module System

Với named module, SPI có thể được khai báo bằng module descriptor.

Module cung cấp API:

~~~java
module com.example.api {
    exports com.example.spi;
}
~~~

Module của ứng dụng khai báo sử dụng service:

~~~java
module com.example.application {
    requires com.example.api;
    uses com.example.spi.Formatter;
}
~~~

Module của plugin khai báo provider:

~~~java
module com.example.formatter.json {
    requires com.example.api;
    provides com.example.spi.Formatter
        with com.example.plugin.JsonFormatter;
}
~~~

Khi ứng dụng sử dụng một module layer cụ thể, có thể tìm provider trong layer bằng:

~~~java
ServiceLoader<Formatter> services =
        ServiceLoader.load(pluginLayer, Formatter.class);
~~~

Module layer bổ sung cơ chế quản lý module và provider cho môi trường module. Khi tích hợp plugin modular, cần xác định module layer chứa provider và quan hệ đọc module phù hợp.

Không nên đồng nhất cơ chế khám phá provider trên classpath với cơ chế module layer. Cần chọn overload ServiceLoader phù hợp với cách ứng dụng tổ chức module.

### 3.5. TCCL giúp framework ở parent loader tìm provider ở child loader

Mô hình điển hình:

~~~text
Parent / Server loader
    |
    +-- Framework
    +-- com.example.spi.Formatter
    |
    +-- Child / Application loader
          |
          +-- com.example.plugin.JsonFormatter
          +-- META-INF/services/...
~~~

Framework gọi ServiceLoader.load(Formatter.class). Nếu thread hiện tại có TCCL trỏ tới application loader, ServiceLoader có thể tìm provider trong ứng dụng.

Nếu framework dùng defining loader của chính nó để tìm provider, loader cha có thể không nhìn thấy cấu hình và implementation nằm trong loader con. TCCL cho phép ứng dụng hoặc container cung cấp loader phù hợp với ngữ cảnh đang xử lý.

### 3.6. Kiểm tra tính nhất quán của service type

TCCL không giải quyết được vấn đề nếu API interface bị nạp riêng biệt bởi hai loader.

Giả sử:

- Framework dùng Formatter được định nghĩa bởi parent loader.
- Plugin đóng gói thêm một bản Formatter khác và child loader định nghĩa bản đó.
- JsonFormatter implements bản Formatter của child loader.

Mặc dù hai interface có cùng tên nhị phân, chúng là hai kiểu khác nhau. Provider có thể bị từ chối vì không assignable với Formatter mà framework yêu cầu.

Thiết kế plugin nên:

1. Đặt API dùng chung ở một loader chung, thường là parent.
2. Để plugin loader ủy quyền nạp API đó cho parent.
3. Chỉ nạp implementation và dependency riêng trong child loader.
4. Tránh đóng gói trùng bản API trong từng plugin nếu không có chủ đích cô lập namespace.
5. Kiểm tra defining loader của interface và provider khi xảy ra ServiceConfigurationError hoặc ClassCastException.

## 4. TCCL và tra cứu resource

### 4.1. Tìm resource bằng context loader

Một thư viện có thể cần đọc file cấu hình hoặc metadata do ứng dụng cung cấp. Có thể dùng TCCL:

~~~java
ClassLoader loader =
        Thread.currentThread().getContextClassLoader();

if (loader == null) {
    loader = MyLibrary.class.getClassLoader();
}

URL resource = loader != null
        ? loader.getResource("config/extension.properties")
        : ClassLoader.getSystemResource("config/extension.properties");

if (resource == null) {
    throw new IllegalStateException("Resource not found");
}
~~~

Cách này hữu ích khi thư viện được nạp ở parent loader nhưng resource nằm trong ứng dụng hoặc plugin ở child loader.

Cần xử lý trường hợp TCCL là null nếu API hoặc môi trường cho phép. Khi đó, chọn loader fallback theo thiết kế ứng dụng, ví dụ defining loader của lớp hiện tại hoặc loader được truyền vào từ caller. Không nên âm thầm giả định system loader luôn nhìn thấy resource của ứng dụng.

### 4.2. getResource và getResources

- getResource(name) trả về một resource phù hợp đầu tiên theo quy tắc của loader.
- getResources(name) trả về enumeration các resource có cùng tên mà loader tìm thấy.

Ví dụ:

~~~java
Enumeration<URL> resources =
        loader.getResources("META-INF/services/com.example.spi.Formatter");

while (resources.hasMoreElements()) {
    URL url = resources.nextElement();
    System.out.println(url);
}
~~~

getResources hữu ích khi nhiều JAR cùng đóng góp provider hoặc resource cùng tên. Khi cần hợp nhất cấu hình, hãy dùng API hiểu đúng định dạng thay vì chỉ lấy resource đầu tiên.

Thứ tự resource phụ thuộc class loader và cách triển khai. Không nên dựa vào thứ tự ngẫu nhiên giữa các JAR như một quy tắc ưu tiên cấu hình.

### 4.3. Phân biệt Class.getResource và ClassLoader.getResource

Hai cách tra cứu có quy tắc tên khác nhau:

~~~java
URL a = MyPlugin.class.getResource("settings.properties");
URL b = MyPlugin.class.getResource("/config/settings.properties");

ClassLoader loader = MyPlugin.class.getClassLoader();
URL c = loader.getResource("config/settings.properties");
~~~

Class.getResource cho phép tên tương đối với package của lớp hoặc tên bắt đầu bằng dấu / để chỉ đường dẫn tuyệt đối từ gốc resource. ClassLoader.getResource thường nhận tên không có dấu / ở đầu và tra cứu qua loader đó.

Class.getResource sử dụng ngữ cảnh loader gắn với lớp đó; nó không tự động đổi sang TCCL. Khi mục tiêu là tìm resource của ứng dụng đang gọi framework, hãy chọn API có loader phù hợp một cách rõ ràng.

## 5. Quản lý TCCL theo phạm vi an toàn

### 5.1. Luôn khôi phục loader cũ trong finally

Nếu cần đặt TCCL tạm thời để gọi framework hoặc plugin, hãy lưu giá trị cũ và khôi phục trong finally:

~~~java
Thread thread = Thread.currentThread();
ClassLoader previous = thread.getContextClassLoader();

try {
    thread.setContextClassLoader(pluginLoader);
    plugin.execute();
} finally {
    thread.setContextClassLoader(previous);
}
~~~

finally bảo đảm khôi phục khi plugin trả về bình thường hoặc ném exception. Không đặt lệnh khôi phục chỉ ở cuối try vì exception có thể bỏ qua dòng đó.

Đây là quy tắc đặc biệt quan trọng khi chạy trên worker thread được tái sử dụng.

### 5.2. Đóng gói bằng AutoCloseable

Có thể tạo scope để tránh lặp lại mẫu lưu/khôi phục:

~~~java
public final class ContextClassLoaderScope implements AutoCloseable {
    private final Thread thread;
    private final ClassLoader previous;

    private ContextClassLoaderScope(ClassLoader next) {
        this.thread = Thread.currentThread();
        this.previous = thread.getContextClassLoader();
        thread.setContextClassLoader(next);
    }

    public static ContextClassLoaderScope open(ClassLoader next) {
        return new ContextClassLoaderScope(next);
    }

    @Override
    public void close() {
        thread.setContextClassLoader(previous);
    }
}
~~~

Sử dụng:

~~~java
try (ContextClassLoaderScope ignored =
        ContextClassLoaderScope.open(pluginLoader)) {
    framework.discoverExtensions();
}
~~~

Khi ra khỏi try-with-resources, close() khôi phục TCCL trước đó. Scope phải được tạo và đóng trên cùng thread; không truyền scope sang thread khác để đóng vì TCCL là thuộc tính của thread đã mở scope.

### 5.3. Không đổi TCCL rộng hơn phạm vi cần thiết

Tránh đặt TCCL của một thread server hoặc worker dùng chung thành plugin loader trong toàn bộ vòng đời thread nếu thread đó có thể phục vụ nhiều ứng dụng.

Thay đổi TCCL chỉ quanh đoạn code thực sự cần tra cứu theo context. Nếu API hỗ trợ truyền class loader rõ ràng, ưu tiên truyền loader đó để giảm trạng thái ẩn.

### 5.4. Chạy task bất đồng bộ

Khi gửi task tới executor, cần xác định loader nào phải được dùng khi task thực thi. Có thể bao bọc task để đặt và khôi phục TCCL trong worker:

~~~java
static Runnable withContextClassLoader(
        ClassLoader loader,
        Runnable task) {

    return () -> {
        Thread thread = Thread.currentThread();
        ClassLoader previous = thread.getContextClassLoader();

        try {
            thread.setContextClassLoader(loader);
            task.run();
        } finally {
            thread.setContextClassLoader(previous);
        }
    };
}
~~~

Sử dụng:

~~~java
executor.submit(
    withContextClassLoader(pluginLoader, plugin::run)
);
~~~

Cách này tạo phạm vi TCCL theo từng task ngay cả khi worker thread được tái sử dụng. Nếu task ném exception, finally vẫn khôi phục context cũ.

Với CompletableFuture, reactive framework hoặc callback chạy trên executor khác, hãy xác định chính xác thread thực thi từng stage. TCCL của thread nơi tạo pipeline không tự động bảo đảm mọi stage ở executor khác dùng cùng loader. Khi có thể, truyền loader trực tiếp hoặc bọc từng ranh giới thực thi.

## 6. Tích hợp thư viện mở rộng và plugin class loader

### 6.1. Phân tách API và implementation

Một cấu trúc plugin thường có:

~~~text
Common parent loader
    |
    +-- Plugin API
    +-- Framework / Extension manager
    |
    +-- Plugin loader A
    |     +-- Plugin A implementation
    |     +-- Dependencies A
    |
    +-- Plugin loader B
          +-- Plugin B implementation
          +-- Dependencies B
~~~

API cần được chia sẻ giữa framework và plugin. Implementation cùng dependency riêng có thể nằm trong loader con để cô lập phiên bản thư viện.

TCCL có thể được thiết lập thành plugin loader khi framework gọi một extension cần khám phá thêm resource hoặc provider theo context của plugin.

### 6.2. Ví dụ dùng URLClassLoader

Ví dụ đơn giản cho plugin theo classpath:

~~~java
URL[] pluginJars = {
    pluginJarUrl
};

ClassLoader apiLoader = Formatter.class.getClassLoader();

try (URLClassLoader pluginLoader =
        new URLClassLoader(pluginJars, apiLoader)) {

    ServiceLoader<Formatter> providers =
            ServiceLoader.load(Formatter.class, pluginLoader);

    for (Formatter formatter : providers) {
        System.out.println(formatter.format("hello"));
    }
}
~~~

Parent của pluginLoader là loader định nghĩa API Formatter. Vì vậy, khi plugin loader cần nạp Formatter, nó có thể ủy quyền cho parent và nhận đúng định nghĩa interface dùng chung. Implementation JsonFormatter được tìm trong JAR plugin.

URLClassLoader triển khai Closeable. Đóng loader giúp đóng các JAR/file resource mà loader mở. Tuy nhiên, close() không ép JVM unload các class đã nạp. Class unloading chỉ có thể xảy ra khi loader và các lớp do nó định nghĩa không còn reachable và JVM thực hiện thu hồi phù hợp.

Trong ứng dụng thực tế, phải bảo đảm ServiceLoader, provider instance, thread, callback, cache và TCCL không còn giữ tham chiếu tới plugin loader trước khi mong đợi class unloading.

### 6.3. Không để provider vượt qua vòng đời plugin

ServiceLoader có thể tìm và cache provider đã được khởi tạo trong instance ServiceLoader. Nếu giữ ServiceLoader hoặc provider instance trong một singleton thuộc parent loader, singleton đó có thể giữ class loader của plugin sống lâu hơn dự kiến.

Khi dừng plugin:

1. Ngừng nhận lời gọi mới tới plugin.
2. Chờ task và callback đang chạy kết thúc.
3. Đóng resource do plugin sở hữu.
4. Xóa tham chiếu tới provider instance và ServiceLoader.
5. Khôi phục TCCL của các thread liên quan.
6. Dừng thread do plugin tạo và giải phóng executor.
7. Đóng URLClassLoader nếu dùng loader này.
8. Bảo đảm registry/cache của parent không còn tham chiếu tới plugin class hoặc object.

Đóng URLClassLoader là một bước giải phóng tài nguyên, không phải lệnh unload class.

### 6.4. Tránh API trả về kiểu chỉ có plugin loader biết

Nếu framework cần giữ object sau khi plugin kết thúc, API nên dùng các kiểu được chia sẻ ở parent loader hoặc chuyển dữ liệu qua representation trung lập như DTO, byte array, String hay message.

Nếu parent giữ trực tiếp instance của class do plugin loader định nghĩa, tham chiếu đó có thể giữ plugin loader sống. Tương tự, callback, proxy, lambda hoặc exception object từ plugin cũng có thể giữ tham chiếu tới class loader của plugin.

## 7. Class loader leak liên quan đến TCCL

### 7.1. Thread sống lâu có thể giữ loader sống lâu

Một thread giữ tham chiếu tới context class loader của nó. Nếu TCCL trỏ tới web application loader hoặc plugin loader, thread còn sống có thể giữ loader đó reachable.

~~~text
Long-lived worker thread
        |
        v
Thread.contextClassLoader
        |
        v
Web application class loader
        |
        +--> Application classes
        +--> Static fields
        +--> Loaded resources
        +--> Plugin objects
~~~

Khi undeploy ứng dụng, container có thể xóa các registry chính nhưng một worker thread vẫn giữ TCCL cũ. Class loader không thể được GC vì còn đường tham chiếu từ thread.

Các nguồn giữ loader khác có thể gồm:

- Thread được ứng dụng tạo nhưng không dừng.
- Executor hoặc scheduler còn hoạt động.
- ThreadLocal giữ object của ứng dụng.
- Static cache trong thư viện parent loader giữ Class hoặc provider instance.
- Callback/listener đăng ký vào registry toàn cục nhưng không được hủy.
- ServiceLoader hoặc resource cache còn được giữ.

TCCL là một nguồn phổ biến nhưng không phải nguyên nhân duy nhất của class loader leak.

### 7.2. Triệu chứng của class loader leak

Một số dấu hiệu:

- Mỗi lần redeploy, số lượng class loader tăng.
- Metaspace tăng dần qua nhiều lần deploy/undeploy.
- Heap dump có nhiều instance của WebAppClassLoader hoặc URLClassLoader cũ.
- Thread dump cho thấy worker hoặc timer của ứng dụng cũ vẫn còn sống.
- Heap dominator tree chỉ ra đường tham chiếu từ Thread tới context class loader.
- Log của container cảnh báo thread chưa dừng khi ứng dụng undeploy.

Không phải mọi lần tăng Metaspace đều là class loader leak. Cần xác định loader nào còn reachable và ai đang giữ nó.

### 7.3. Khôi phục TCCL khi dừng worker

Nếu ứng dụng tự quản lý worker thread, cần dừng worker và xóa context gắn với ứng dụng trước khi giải phóng loader. Với thread thuộc container, không tự ý sửa TCCL của thread ngoài phạm vi request/task; container chịu trách nhiệm đặt context cho lần sử dụng tiếp theo. Ứng dụng cần khôi phục mọi thay đổi mà chính nó đã thực hiện.

Một thread do plugin tạo có thể được thiết lập về loader phù hợp trong khi chạy, nhưng khi kết thúc lifecycle, cần dừng thread. Chỉ đổi TCCL sang system loader mà để thread chạy mã plugin vẫn không giải phóng được toàn bộ tham chiếu tới plugin loader.

## 8. Ranh giới bảo mật và tính đúng đắn

### 8.1. TCCL không phải sandbox

TCCL chỉ chọn class loader dùng cho một số thao tác tra cứu. Nó không phải ranh giới bảo mật đáng tin cậy để chạy mã không tin cậy.

Một plugin có thể thực thi mã Java với quyền của tiến trình nếu nó đã được nạp và chạy trong cùng JVM. Việc không đưa một lớp vào TCCL không bảo đảm plugin không thể truy cập tài nguyên khác thông qua loader, reflection, API hoặc các đường tham chiếu đã có.

Nếu cần cô lập mã không tin cậy, hãy dùng ranh giới tiến trình, container hoặc cơ chế cách ly phù hợp. Không dựa vào class loader hoặc TCCL như một sandbox bảo mật.

### 8.2. Chọn loader tường minh khi có thể

TCCL là trạng thái ẩn theo thread. API nhận loader tường minh làm cho dependency dễ đọc và dễ kiểm thử hơn:

~~~java
ServiceLoader<Formatter> providers =
        ServiceLoader.load(Formatter.class, pluginLoader);
~~~

Cách này hữu ích khi:

- Chạy trong executor dùng chung.
- Có nhiều plugin loader.
- Thực hiện tác vụ bất đồng bộ.
- Cần tái lập kết quả trong test.
- Muốn tránh phụ thuộc TCCL do container hoặc framework thiết lập.

Dùng TCCL khi đang tích hợp với API hoặc framework được thiết kế để tra cứu theo context của thread. Khi thay đổi TCCL, luôn giới hạn phạm vi và khôi phục giá trị cũ.

### 8.3. Kiểm tra loader và nguồn lớp

Khi provider hoặc resource không đúng, hãy log thông tin có ích:

~~~java
Thread thread = Thread.currentThread();

System.out.println("thread = " + thread.getName());
System.out.println("tccl = " + thread.getContextClassLoader());
System.out.println("service loader = " + Formatter.class.getClassLoader());
System.out.println("provider loader = " + provider.getClass().getClassLoader());
~~~

Không chỉ log tên lớp. Hai lớp cùng tên có thể đến từ loader khác nhau. Khi cần, log code source hoặc URL resource tương ứng để xác định JAR thực sự được dùng.

## 9. Chẩn đoán lỗi tích hợp SPI và TCCL

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| ServiceLoader không tìm thấy provider | TCCL trỏ sai loader hoặc provider descriptor thiếu | Kiểm tra TCCL, META-INF/services và JAR của plugin. |
| ServiceConfigurationError | Provider không hợp lệ, không thể nạp hoặc không assignable | Kiểm tra constructor/provider method, service type và defining loader. |
| ClassCastException dù tên lớp giống nhau | API bị nạp riêng bởi nhiều loader | So sánh defining loader của service interface và provider. |
| Resource trả về null | Loader được dùng không nhìn thấy resource | So sánh TCCL với defining loader; kiểm tra đường dẫn và module/resource packaging. |
| Đọc nhầm file cấu hình | Nhiều resource cùng tên hoặc TCCL bị nhiễm từ task trước | Dùng getResources, log URL và khôi phục TCCL trong finally. |
| Plugin không unload sau undeploy | Thread, ServiceLoader, cache hoặc callback giữ loader | Heap dump, thread dump và phân tích GC root. |
| Lỗi chỉ xuất hiện trong executor | Worker giữ TCCL từ lúc được tạo hoặc task không khôi phục | Kiểm tra ThreadFactory và bọc từng task bằng context scope. |
| Provider hoạt động ở môi trường classpath nhưng không ở module | Module thiếu uses/provides hoặc dùng sai module layer | Kiểm tra module-info và ServiceLoader.load(layer, service). |

### 9.1. Kiểm tra ServiceLoader trực tiếp

Khi provider không xuất hiện, kiểm tra lần lượt:

1. Service interface có được nạp bởi loader chung mà provider và framework cùng nhìn thấy không?
2. TCCL của thread đang gọi ServiceLoader.load(service) có phải loader chứa provider không?
3. File META-INF/services có đúng tên service interface và tên provider không?
4. JAR provider có nằm trong phạm vi loader đang dùng không?
5. Provider có constructor public không tham số theo cơ chế classpath không?
6. Với named module, module có khai báo uses và provides phù hợp không?
7. Có provider lỗi hoặc dependency provider bị thiếu không?

Có thể kiểm tra resource descriptor bằng:

~~~java
String serviceFile =
        "META-INF/services/" + Formatter.class.getName();

ClassLoader loader = Thread.currentThread().getContextClassLoader();
if (loader == null) {
    loader = Formatter.class.getClassLoader();
}

Enumeration<URL> urls =
        loader != null
                ? loader.getResources(serviceFile)
                : ClassLoader.getSystemResources(serviceFile);

while (urls.hasMoreElements()) {
    System.out.println(urls.nextElement());
}
~~~

Nếu không có URL nào, vấn đề có thể nằm ở resource visibility hoặc loader. Nếu có descriptor nhưng ServiceLoader báo lỗi, hãy kiểm tra nội dung provider và khả năng nạp implementation.
Khi đã biết plugin loader cụ thể, hãy dùng trực tiếp loader đó thay cho TCCL để việc chẩn đoán không phụ thuộc context của thread.

### 9.2. Điều tra class loader leak

Khi nghi ngờ leak:

- Lấy heap dump sau nhiều chu kỳ deploy/undeploy.
- Tìm class loader cũ còn reachable.
- Xem đường tham chiếu từ thread, ThreadLocal, ServiceLoader, registry hoặc cache.
- Lấy thread dump để xác định thread thuộc ứng dụng nào và còn chạy hay không.
- Kiểm tra TCCL của các thread sống lâu.
- Xác minh executor, scheduler và listener được dừng hoặc unregister khi undeploy.

JFR có thể hỗ trợ quan sát class loading/unloading, thread và allocation theo thời gian. Heap dump thường cần thiết để xác định chính xác object nào đang giữ loader.

## 10. Mẫu tích hợp khuyến nghị

Một quy trình tích hợp plugin an toàn có thể gồm:

~~~mermaid
flowchart TD
    A["Khởi tạo plugin loader"] --> B["Nạp API dùng chung từ parent"]
    B --> C["Nạp implementation từ plugin loader"]
    C --> D["Tìm provider bằng loader tường minh hoặc TCCL có scope"]
    D --> E["Tạo và đăng ký provider"]
    E --> F["Chạy plugin trong task có context phù hợp"]
    F --> G["Ngừng nhận task mới"]
    G --> H["Drain task và callback"]
    H --> I["Đóng resource, hủy đăng ký provider"]
    I --> J["Khôi phục TCCL và dừng thread"]
    J --> K["Xóa tham chiếu và đóng loader"]
~~~

Các nguyên tắc cần giữ:

1. API dùng chung được định nghĩa bởi loader chung.
2. Implementation và dependency riêng thuộc plugin loader.
3. Chọn loader rõ ràng cho ServiceLoader và resource lookup.
4. Nếu cần TCCL, thay đổi trong một scope ngắn và khôi phục bằng finally.
5. Với executor dùng chung, đặt context theo task thay vì tin vào TCCL worker.
6. Không giữ ServiceLoader/provider trong singleton parent nếu chúng giữ plugin loader.
7. Khi undeploy, dừng thread và task trước khi đóng loader.
8. Kiểm tra class loader leak bằng heap dump và thread dump sau nhiều chu kỳ lifecycle.

## 11. Những nhầm lẫn cần tránh

1. **Cho rằng TCCL là defining class loader của lớp đang chạy.** TCCL là loader được thread cung cấp cho một số thao tác tra cứu; defining loader của lớp không thay đổi.
2. **Cho rằng TCCL là một cấp mới trong cây class loader.** Nó là tham chiếu theo thread, không phải quan hệ parent-child mới.
3. **Cho rằng mọi API nạp lớp đều tự dùng TCCL.** Chỉ các API được thiết kế để dùng context loader mới làm vậy; API khác dùng defining loader hoặc loader được truyền tường minh.
4. **Cho rằng system class loader và TCCL luôn giống nhau.** TCCL có thể khác theo từng thread và có thể thay đổi trong runtime.
5. **Cho rằng task submit vào executor sẽ nhận TCCL của thread submit.** Worker thường kế thừa TCCL khi được tạo; task không tự cập nhật context của worker.
6. **Cho rằng đặt TCCL sang plugin loader sửa được mọi lỗi ClassCastException.** Nếu interface bị định nghĩa hai lần bởi hai loader, danh tính kiểu vẫn khác nhau.
7. **Cho rằng ServiceLoader luôn tìm provider từ classpath toàn JVM.** Nó tìm provider theo loader hoặc module layer được API lựa chọn.
8. **Cho rằng đóng URLClassLoader lập tức unload class.** close() giải phóng tài nguyên mở; class unloading cần loader không còn reachable.
9. **Cho rằng đổi TCCL về system loader là đủ để dừng plugin.** Thread vẫn có thể giữ object, callback hoặc stack frame của plugin; cần dừng thread và giải phóng toàn bộ tham chiếu.
10. **Cho rằng TCCL là cơ chế bảo mật.** TCCL không cô lập mã không tin cậy khỏi tiến trình Java.
11. **Cho rằng một resource name chỉ có một kết quả.** Nhiều JAR có thể cung cấp resource cùng tên; dùng getResources khi cần liệt kê và hợp nhất.
12. **Cho rằng static ServiceLoader dùng chung luôn an toàn cho plugin lifecycle.** Instance và provider được cache có thể giữ class loader của plugin sau khi plugin dừng.

## Kết luận

Thread context class loader cho phép mã đang chạy yêu cầu tra cứu lớp và resource bằng loader gắn với thread hiện tại. Nó giải quyết một nhu cầu quan trọng trong môi trường có framework ở parent loader và ứng dụng hoặc plugin ở child loader, đặc biệt với ServiceLoader và SPI.

TCCL là trạng thái theo thread, được kế thừa khi tạo thread và có thể tồn tại trên worker thread sau khi task kết thúc. Vì vậy, hãy chọn loader tường minh khi API hỗ trợ; nếu cần thay đổi TCCL, lưu giá trị cũ và khôi phục trong finally. Khi dừng plugin hoặc undeploy ứng dụng, cần dừng thread, giải phóng ServiceLoader/provider/cache, khôi phục context và xóa mọi tham chiếu tới loader. TCCL giúp tích hợp các namespace class loader, nhưng không thay thế thiết kế API dùng chung, quản lý vòng đời hay ranh giới bảo mật.
