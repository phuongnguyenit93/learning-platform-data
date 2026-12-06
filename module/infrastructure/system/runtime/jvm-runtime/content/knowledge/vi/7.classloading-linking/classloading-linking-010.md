# Quan sát nạp, liên kết và dỡ lớp bằng công cụ runtime

## Mục tiêu bài học

Trong một ứng dụng Java đang chạy, số lớp được nạp có thể tăng dần khi người dùng gọi các chức năng mới, framework khởi tạo thành phần hoặc plugin được mở. Khi ứng dụng dừng một plugin hay triển khai lại một ứng dụng web, các lớp thuộc class loader cũ có thể được dỡ khỏi JVM nếu loader đó không còn được tham chiếu. Nếu class loader bị giữ lại ngoài ý muốn, metadata lớp có thể tiếp tục chiếm Metaspace và tạo ra hiện tượng tăng bộ nhớ theo mỗi lần reload.

Bạn có thể quan sát những hoạt động này bằng unified logging, JMX, `jcmd` và Java Flight Recorder (JFR). Mỗi công cụ cho một góc nhìn khác nhau: log cho biết sự kiện theo thời gian, MXBean cung cấp bộ đếm tổng, `jcmd` cho biết cấu trúc loader tại thời điểm chụp, còn JFR giúp tương quan việc nạp lớp với hoạt động runtime.

Sau bài học, bạn có thể:

- Bật log nạp, khởi tạo, phân giải và dỡ lớp trên các phiên bản JDK phù hợp.
- Đọc nguồn class file và class loader trong log nạp lớp.
- Theo dõi số lớp đã nạp và đã dỡ bằng `ClassLoadingMXBean`.
- Dùng `jcmd` để xem thống kê và cây class loader của một tiến trình JVM.
- Thu JFR để phân tích sự kiện class loading/unloading.
- Giải thích điều kiện dỡ lớp và nhận diện các tham chiếu khiến class loader không được thu hồi.
- Xây dựng một thử nghiệm reload plugin và phân biệt đóng JAR với dỡ lớp khỏi JVM.

## 1. Cần quan sát những giai đoạn nào?

Vòng đời lớp có các giai đoạn khác nhau và không phải sự kiện nào cũng xảy ra cùng lúc:

- **Loading:** JVM tìm bytecode và tạo định nghĩa lớp. Lớp có defining class loader xác định.
- **Linking:** JVM verification bytecode, preparation dữ liệu lớp và resolution các tham chiếu biểu tượng. Resolution có thể được trì hoãn đến khi tham chiếu cần dùng.
- **Initialization:** JVM chạy các bộ khởi tạo tĩnh và phép gán static theo quy tắc Java. Một lớp đã được load chưa chắc đã được initialize.
- **Unloading:** JVM thu hồi metadata lớp khi class loader định nghĩa lớp không còn được giữ sống và điều kiện thu hồi phù hợp được đáp ứng.

```mermaid
flowchart TD
    A["Ứng dụng yêu cầu một kiểu"] --> B["Loading: tìm bytecode và định nghĩa lớp"]
    B --> C["Linking: verification và preparation"]
    C --> D["Resolution: phân giải tham chiếu khi cần"]
    D --> E["Initialization: chạy static initializer khi được kích hoạt"]
    E --> F["Lớp được sử dụng trong runtime"]
    F --> G{"Defining loader còn được giữ sống?"}
    G -->|"Có"| F
    G -->|"Không, và GC thu hồi loader data"| H["Unloading: thu hồi metadata lớp"]
```

Đây là sơ đồ khái niệm. Loading và linking có thể được thực hiện theo nhu cầu; resolution có thể diễn ra muộn. Một lớp có thể được nạp trước khi phương thức tĩnh của nó chạy. Ngược lại, một số tham chiếu chỉ được phân giải khi đường mã thực tế đi đến lệnh cần tham chiếu đó.

Khi đọc log, đừng đồng nhất `class load` với “class đã chạy static initializer”. Hãy bật log `class+init` nếu cần quan sát khởi tạo. Tương tự, log nạp lớp không cho biết ngay lớp đó có được sử dụng thường xuyên hay không.

## 2. Log nạp và dỡ lớp trên JDK 9 trở lên

JDK 9 trở lên dùng unified logging. Các tag liên quan đến lớp cho phép lọc sự kiện theo loại hoạt động.

### 2.1. Bật log cơ bản

Chạy ứng dụng với log nạp, khởi tạo và dỡ lớp:

```bash
java -Xlog:class+load=info,class+init=info,class+unload=info \
     -jar app.jar
```

Ý nghĩa:

- `class+load=info`: ghi nhận lớp được nạp.
- `class+init=info`: ghi nhận lớp được khởi tạo.
- `class+unload=info`: ghi nhận lớp được dỡ.

Nếu cần lưu ra file để phân tích sau:

```bash
java -Xlog:class+load=info,class+init=info,class+unload=info:file=class-lifecycle.log:time,uptime,level,tags \
     -jar app.jar
```

Các decorator `time`, `uptime`, `level` và `tags` bổ sung thời gian thực, thời gian kể từ lúc JVM khởi động, mức log và tag. Log có thể rất lớn trong ứng dụng framework-heavy hoặc hệ thống chạy lâu; nên bật trong môi trường tái hiện lỗi, giới hạn thời gian thu thập hoặc chọn mức log phù hợp.

### 2.2. Tăng chi tiết khi điều tra

Có thể tăng mức log cho class loading hoặc resolution trên HotSpot:

```bash
java -Xlog:class+load=debug,class+resolve=debug,class+unload=info \
     -jar app.jar
```

Mức chi tiết và tag được hỗ trợ phụ thuộc bản JVM. Kiểm tra tag và cú pháp thực tế bằng:

```bash
java -Xlog:help
```

Nếu tùy chọn log bị từ chối, hãy xem danh sách tag trên đúng bản JDK thay vì suy đoán. Log debug/trace có thể tạo nhiều dữ liệu và tăng chi phí ghi log.

### 2.3. Đọc một dòng class load

Một dòng log nạp lớp trên HotSpot thường chứa tên lớp, thông tin loader và nguồn bytecode. Hình thức chính xác thay đổi theo phiên bản JDK, nhưng có thể thấy các thông tin như:

- Tên nhị phân của lớp, ví dụ `java.lang.String` hoặc `com.example.PluginEntry`.
- Class loader định nghĩa lớp, đôi khi kèm tên và định danh nội bộ.
- Nguồn lớp như module runtime, thư mục class, JAR hoặc URL.
- Một số thông tin liên quan đến module và thời điểm.

Khi điều tra, hãy tìm lớp ứng dụng cụ thể rồi xác nhận nó đến từ JAR hoặc thư mục mong đợi. Nếu hai phiên bản cùng tên xuất hiện từ các nguồn khác nhau, hãy xác định defining loader của từng lớp. Tên lớp giống nhau không chứng minh đó là cùng một kiểu runtime.

Một log class load cho biết JVM đã định nghĩa lớp. Nó không nhất thiết cho biết lớp đã được khởi tạo hoặc phương thức của lớp đã được gọi. Đối chiếu `class+init` để xác định thời điểm initialization.

## 3. Log trên JDK 8

JDK 8 chưa có unified logging theo cú pháp `-Xlog`. Có thể dùng:

```bash
java -verbose:class -jar app.jar
```

Trên HotSpot JDK 8, các cờ chẩn đoán sau cũng thường được dùng:

```bash
java -XX:+TraceClassLoading -XX:+TraceClassUnloading -jar app.jar
```

Đây là các tùy chọn phụ thuộc HotSpot và phiên bản cụ thể. Hãy kiểm tra chúng trên runtime thực tế. Khi viết tài liệu vận hành, ghi rõ phiên bản JDK vì cú pháp unified logging của JDK 9+ không thể áp dụng nguyên trạng cho JDK 8.

## 4. Theo dõi bộ đếm bằng ClassLoadingMXBean

Java Management API cung cấp `ClassLoadingMXBean`, một MXBean theo dõi số lớp trong JVM. Có thể lấy bean bằng `ManagementFactory`:

```java
import java.lang.management.ClassLoadingMXBean;
import java.lang.management.ManagementFactory;

public class ClassLoadingMetrics {
    public static void main(String[] args) {
        ClassLoadingMXBean bean =
                ManagementFactory.getClassLoadingMXBean();

        System.out.println("Currently loaded: "
                + bean.getLoadedClassCount());
        System.out.println("Total loaded since startup: "
                + bean.getTotalLoadedClassCount());
        System.out.println("Total unloaded since startup: "
                + bean.getUnloadedClassCount());
    }
}
```

Ba chỉ số có ý nghĩa khác nhau:

| API | Ý nghĩa |
|---|---|
| `getLoadedClassCount()` | Số lớp hiện đang được JVM xem là đã nạp |
| `getTotalLoadedClassCount()` | Tổng số lớp đã được nạp kể từ khi JVM khởi động, bao gồm cả lớp đã dỡ |
| `getUnloadedClassCount()` | Tổng số lớp đã được dỡ kể từ khi JVM khởi động |

Có thể suy ra xu hướng theo thời gian bằng cách lấy mẫu định kỳ. Ví dụ, nếu tổng số lớp nạp tăng liên tục nhưng số lớp dỡ gần như không đổi, cần tìm xem ứng dụng có đang tạo class loader mới hoặc sinh lớp động không. Tuy nhiên, bộ đếm toàn JVM không chỉ ra lớp nào hoặc loader nào chịu trách nhiệm.

### 4.1. Xuất số liệu định kỳ

Trong dịch vụ thực tế, có thể xuất ba giá trị này thành metric để quan sát theo thời gian:

```java
static void reportClassLoadingMetrics() {
    ClassLoadingMXBean bean =
            ManagementFactory.getClassLoadingMXBean();

    System.out.printf(
            "loaded=%d totalLoaded=%d unloaded=%d%n",
            bean.getLoadedClassCount(),
            bean.getTotalLoadedClassCount(),
            bean.getUnloadedClassCount());
}
```

Đọc xu hướng cùng với Metaspace usage, số lượng deployment/reload, số plugin đang hoạt động và số class loader. Một lần tăng số lớp khi khởi động hoặc khi nạp một module mới thường là bình thường. Điều đáng điều tra là mức tăng không ngừng qua nhiều chu kỳ trong khi số thành phần đang hoạt động không tăng tương ứng.

## 5. Quan sát class loader bằng jcmd

`jcmd` gửi lệnh chẩn đoán đến một JVM đang chạy. Đây là công cụ hữu ích để chụp thống kê class loader tại một thời điểm.

Trước hết liệt kê các JVM có thể quan sát:

```bash
jcmd
```

Sau đó dùng process ID của ứng dụng:

```bash
jcmd <pid> help
```

Danh sách lệnh cụ thể phụ thuộc JVM. Trên nhiều bản HotSpot hiện đại, các lệnh liên quan gồm:

```bash
jcmd <pid> VM.classloader_stats
jcmd <pid> VM.classloaders
jcmd <pid> VM.class_hierarchy
```

- `VM.classloader_stats` cung cấp thống kê theo class loader, chẳng hạn số lớp được định nghĩa và dữ liệu metadata liên quan.
- `VM.classloaders` hiển thị cấu trúc class loader/hệ phân cấp loader trên các phiên bản hỗ trợ.
- `VM.class_hierarchy` giúp xem các lớp và quan hệ kế thừa, hữu ích khi điều tra lớp được nạp hoặc quan hệ kiểu.

Không phải mọi JVM implementation hoặc mọi bản JDK đều hỗ trợ đủ các lệnh này. Xác nhận trước bằng `jcmd <pid> help` và xem trợ giúp riêng, ví dụ:

```bash
jcmd <pid> help VM.classloader_stats
```

Các lệnh này là ảnh chụp tại thời điểm thực thi. Nếu lỗi chỉ xuất hiện trong một khoảng thời gian ngắn, hãy kết hợp với log hoặc JFR để giữ lại chuỗi sự kiện.

### 5.1. Đọc thống kê theo loader

Khi xem thống kê, hãy tìm:

- Loader nào định nghĩa nhiều lớp nhất.
- Số lượng loader tăng theo mỗi lần reload hay không.
- Một loader có tồn tại lâu sau khi ứng dụng/plugin tương ứng đã dừng hay không.
- Metadata/class count có tăng cùng với số lần triển khai hay không.

Tên loader có thể chứa tên implementation và định danh nội bộ. Hai loader cùng loại nhưng khác instance vẫn là hai loader khác nhau. Hãy so sánh identity/định danh của loader giữa các lần chụp, không chỉ so sánh tên lớp loader.

## 6. Dùng Java Flight Recorder để quan sát theo thời gian

JFR thu thập sự kiện runtime với timestamp và metadata. Tùy JDK, JVM implementation và recording settings, bản ghi có thể chứa các sự kiện class load, class define, class unload và thống kê class loading. JFR hữu ích khi cần biết lớp nào được nạp trong khoảng thời gian nào và hoạt động đó xảy ra cùng lúc với CPU, allocation, GC hoặc thread events ra sao.

### 6.1. Bắt đầu một recording

Với tiến trình đang chạy, xem PID bằng `jcmd`, sau đó bắt đầu recording:

```bash
jcmd <pid> JFR.start name=class-observe settings=profile duration=60s filename=class-observe.jfr
```

Lệnh yêu cầu JVM thu thập dữ liệu trong 60 giây và ghi file `class-observe.jfr`. Tùy môi trường, đường dẫn file được phân giải theo working directory của tiến trình hoặc theo quy tắc của JFR; dùng đường dẫn tuyệt đối nếu cần xác định chính xác nơi lưu.

Nếu muốn dừng sớm hoặc kiểm tra recording:

```bash
jcmd <pid> JFR.check
jcmd <pid> JFR.stop name=class-observe
```

### 6.2. Đọc recording

Dùng công cụ `jfr` trong JDK:

```bash
jfr summary class-observe.jfr
jfr print --events jdk.ClassLoad,jdk.ClassUnload class-observe.jfr
```

Tên event, trường dữ liệu và mức bật mặc định có thể khác theo phiên bản JDK và recording settings. Nếu không thấy event mong muốn, kiểm tra metadata và cấu hình recording thay vì kết luận không có class load/unload. Có thể dùng:

```bash
jfr metadata class-observe.jfr
```

JFR có thể giúp tương quan sự kiện class load/unload với GC, allocation và hoạt động thread. Nó không tự động giải thích vì sao một class loader bị giữ sống; cần kết hợp thống kê loader, heap dump hoặc phân tích tham chiếu giữ loader khi nghi ngờ leak.

## 7. Điều kiện để một lớp được dỡ

Trong JVM thông dụng, class unloading gắn với vòng đời của **defining class loader**. Khi loader không còn reachable từ các GC roots và không còn tham chiếu giữ loader data, JVM có thể thu hồi metadata các lớp do loader đó định nghĩa trong một chu kỳ GC hỗ trợ class unloading.

Các điểm quan trọng:

- Một lớp do custom class loader định nghĩa có thể được dỡ khi loader đó đủ điều kiện thu hồi.
- Nhiều lớp được định nghĩa bởi cùng loader thường được thu hồi như một đơn vị loader data; không nên giả định từng class có thể unload độc lập trong khi loader vẫn sống.
- Đóng `URLClassLoader` giải phóng các tài nguyên JAR/URL mà loader đang giữ, nhưng không tự nó dỡ lớp.
- Gọi `System.gc()` chỉ là yêu cầu/hint; không bảo đảm GC xảy ra hoặc lớp được dỡ ngay.
- Việc class unloading phụ thuộc collector, cấu hình JVM và trạng thái reachability. Thời điểm cụ thể không được bảo đảm.

Các loader nền tảng như bootstrap, platform và application/system thường tồn tại trong phần lớn vòng đời tiến trình, vì vậy các lớp cốt lõi và lớp ứng dụng thông thường cũng tồn tại theo loader đó. Unloading thường được quan sát rõ hơn với custom loader dùng cho plugin, ứng dụng web, scripting hoặc reload module.

### 7.1. Đóng JAR không đồng nghĩa unload class

`URLClassLoader` triển khai `Closeable`. Gọi `close()` giúp đóng các JAR đã mở và ngăn loader mở thêm resource mới từ những URL đã quản lý theo hợp đồng API. Tuy nhiên, các đối tượng `Class`, instance, method handle hoặc tham chiếu khác vẫn có thể giữ class loader sống. JVM chỉ có thể thu hồi lớp khi loader và dữ liệu liên quan đủ điều kiện được thu hồi.

Ví dụ:

```java
try (var loader = new java.net.URLClassLoader(
        new java.net.URL[] { pluginJar.toUri().toURL() },
        ClassLoader.getSystemClassLoader())) {
    Class<?> pluginClass = Class.forName(
            "plugin.PluginEntry", true, loader);
    Object plugin = pluginClass.getDeclaredConstructor().newInstance();
    pluginClass.getMethod("run").invoke(plugin);
}
```

Khi block kết thúc, loader được đóng. Nhưng nếu `plugin`, `pluginClass` hoặc một đối tượng do plugin tạo được lưu vào cache static của application loader, loader plugin vẫn có thể được giữ sống. Phải gỡ các tham chiếu đó trước khi kỳ vọng class unloading.

## 8. Thử nghiệm quan sát nạp và dỡ một plugin

Thử nghiệm này cần một JAR plugin nhỏ và một ứng dụng host. Mục tiêu là quan sát một custom loader định nghĩa lớp, đóng loader, bỏ các tham chiếu rồi theo dõi log unload.

### 8.1. Tạo plugin

Tạo file `plugin-src/plugin/PluginEntry.java`:

```java
package plugin;

public class PluginEntry {
    public PluginEntry() {
        System.out.println("PluginEntry constructed");
    }

    public void run() {
        System.out.println("Plugin is running");
    }
}
```

Biên dịch và đóng gói:

```bash
javac -d plugin-classes plugin-src/plugin/PluginEntry.java
jar --create --file plugin.jar -C plugin-classes .
```

### 8.2. Host nạp plugin trong một phạm vi riêng

Tạo file `PluginHost.java`:

```java
import java.net.URL;
import java.net.URLClassLoader;
import java.nio.file.Path;

public class PluginHost {
    private static void runPlugin(Path jar) throws Exception {
        URL pluginUrl = jar.toUri().toURL();

        try (URLClassLoader loader = new URLClassLoader(
                new URL[] { pluginUrl },
                ClassLoader.getSystemClassLoader())) {

            Class<?> type = Class.forName(
                    "plugin.PluginEntry", true, loader);
            Object instance = type.getDeclaredConstructor().newInstance();
            type.getMethod("run").invoke(instance);

            System.out.println("Defining loader: " + type.getClassLoader());
        }
    }

    public static void main(String[] args) throws Exception {
        runPlugin(Path.of("plugin.jar"));
        System.out.println("Plugin loader scope has ended");
    }
}
```

Biên dịch và chạy host với plugin JAR trên đường dẫn mà chương trình chỉ định:

```bash
javac PluginHost.java
java -Xlog:class+load=info,class+unload=info -cp . PluginHost
```

Class `PluginEntry` được định nghĩa bởi `URLClassLoader` mới. `PluginHost` được định nghĩa bởi application loader. Hai loader có vai trò khác nhau trong cùng một tiến trình.

Sau khi `runPlugin` trả về, local reference đến loader, `Class` và instance rời khỏi phạm vi phương thức. `URLClassLoader.close()` đóng tài nguyên JAR. Tuy nhiên, thời điểm JVM dỡ `PluginEntry` không được bảo đảm; có thể cần một chu kỳ GC phù hợp và không có tham chiếu khác giữ loader sống.

### 8.3. Thử reload nhiều lần

Có thể gọi `runPlugin` nhiều lần để tạo nhiều loader độc lập:

```java
for (int i = 0; i < 5; i++) {
    runPlugin(Path.of("plugin.jar"));
}
```

Mỗi lần gọi tạo một `URLClassLoader` mới, do đó cùng tên `plugin.PluginEntry` có thể được định nghĩa nhiều lần bởi các loader khác nhau. Khi loader cũ đủ điều kiện thu hồi, log `class+unload` có thể ghi nhận lớp được dỡ. Nếu không thấy unload ngay, điều đó không chứng minh loader bị leak; GC có thể chưa chạy hoặc collector chưa thực hiện unloading tại thời điểm quan sát.

Không dùng vòng lặp tạo hàng nghìn loader trong production để “ép” unload. Hãy chạy thử nghiệm giới hạn, quan sát số loader, bộ đếm unload và Metaspace, rồi dừng tiến trình thử nghiệm.

## 9. Class loader leak và các tham chiếu giữ loader sống

Một class loader leak xảy ra khi loader của một module/plugin đã hết nhiệm vụ nhưng vẫn reachable từ một đối tượng sống lâu hơn. Vì class metadata gắn với loader data, việc giữ loader có thể khiến nhiều lớp và metadata của chúng không được thu hồi.

Các nguồn giữ tham chiếu thường gặp:

| Nguồn tham chiếu | Cách nó giữ class loader |
|---|---|
| Static cache của application loader | Cache giữ `Class`, instance, lambda hoặc callback được tạo bởi plugin |
| Thread còn sống | Thread có thể giữ context class loader, Runnable, context hoặc stack frame thuộc plugin |
| Thread context class loader (TCCL) | Một thread dùng chung đặt TCCL thành plugin loader rồi không khôi phục trước khi trả thread về pool |
| `ThreadLocal` trên worker dùng chung | Giá trị thread-local giữ instance của plugin sau khi request/plugin kết thúc |
| Executor hoặc scheduler | Task đang chờ, task định kỳ hoặc thread factory giữ class và loader của plugin |
| Listener và callback đăng ký toàn cục | Registry sống lâu giữ listener được định nghĩa bởi plugin |
| Shutdown hook hoặc MBean chưa gỡ | Runtime registry giữ đối tượng hoặc class của plugin |
| JNI global reference | Mã native giữ reference đến object/class trong Java heap |
| Reflection, method handle hoặc service registry | Một cấu trúc sống lâu giữ `Class`, `Method`, provider hoặc instance của plugin |

### 9.1. Tình huống TCCL thường gặp

Một request được xử lý bởi worker thread dùng chung. Framework tạm đặt context class loader của thread thành loader của plugin để tìm resource. Nếu sau request không khôi phục loader cũ, worker vẫn sống trong pool và giữ plugin loader qua TCCL.

Cách dùng an toàn là lưu giá trị cũ và khôi phục trong `finally`:

```java
Thread thread = Thread.currentThread();
ClassLoader previous = thread.getContextClassLoader();
try {
    thread.setContextClassLoader(pluginLoader);
    handlePluginRequest();
} finally {
    thread.setContextClassLoader(previous);
}
```

Việc khôi phục TCCL không thay thế việc dừng thread riêng do plugin tạo hoặc gỡ listener/cache. Nó chỉ giải phóng một trong những đường tham chiếu có thể giữ loader.

### 9.2. Dấu hiệu nghi ngờ class loader leak

- Sau mỗi lần reload, số class loader hoặc số lớp hiện tại tiếp tục tăng.
- Số lớp dỡ không theo kịp số lớp nạp dù plugin đã dừng.
- Metaspace tăng theo số lần redeploy và không giảm sau các chu kỳ GC có unloading.
- Thread dump còn thread có tên, context hoặc stack trace liên quan plugin cũ.
- Heap dump cho thấy đường tham chiếu từ static cache, executor, ThreadLocal, MBean hoặc registry đến `ClassLoader`.

Một metric đơn lẻ không đủ để kết luận leak. Ví dụ, tổng số lớp đã nạp tăng là bình thường nếu ứng dụng tiếp tục mở rộng chức năng. Hãy so sánh số loader đang tồn tại, số lớp hiện tại, số unload, Metaspace và số lần reload trong cùng một khoảng thời gian.

## 10. Kết hợp log, JMX, jcmd và JFR

Mỗi công cụ trả lời một câu hỏi khác nhau:

| Công cụ | Câu hỏi chính | Giới hạn |
|---|---|---|
| `-Xlog:class+load` | Lớp nào được nạp, từ nguồn nào và lúc nào? | Log có thể lớn; format phụ thuộc JVM |
| `-Xlog:class+init` | Lớp nào được khởi tạo? | Không phải toàn bộ thông tin linking |
| `-Xlog:class+unload` | Lớp nào đã được dỡ? | Không thấy unload ngay không có nghĩa chắc chắn bị leak |
| `ClassLoadingMXBean` | Tổng lớp hiện tại, tổng đã nạp và đã dỡ là bao nhiêu? | Bộ đếm tổng, không phân rã theo loader |
| `jcmd VM.classloader_stats` | Loader nào định nghĩa bao nhiêu lớp và dùng metadata ra sao? | Ảnh chụp tại thời điểm; phụ thuộc HotSpot/JDK |
| `jcmd VM.classloaders` | Quan hệ giữa các loader như thế nào? | Không phải JVM nào cũng hỗ trợ |
| JFR | Sự kiện class load/unload diễn ra khi nào và tương quan với hoạt động nào? | Event/settings phụ thuộc phiên bản và cấu hình |
| Heap dump | Đối tượng nào đang giữ tham chiếu đến loader? | File lớn, cần phân tích retention path |
| Thread dump | Thread nào hoặc context nào có thể giữ loader? | Chỉ là ảnh chụp trạng thái luồng |

Một quy trình điều tra thực tế:

1. Bật class load/unload logging trong một khoảng thời gian tái hiện reload.
2. Lấy mẫu `ClassLoadingMXBean` trước và sau mỗi lần reload.
3. Chạy `jcmd <pid> VM.classloader_stats` để so sánh số loader và lớp được định nghĩa.
4. Thu JFR nếu cần tương quan với GC, thread, allocation và hoạt động ứng dụng.
5. Nếu số loader cũ không giảm, lấy heap dump và tìm đường tham chiếu từ GC roots đến loader.
6. Kiểm tra thread dump, TCCL, ThreadLocal, executor, listener và static cache.
7. Sửa nơi sở hữu tham chiếu: dừng thread, hủy task, xóa listener, clear cache, khôi phục TCCL và đóng loader.
8. Lặp lại phép đo qua nhiều chu kỳ reload để xác nhận số loader và Metaspace ổn định.

## 11. Các ngộ nhận cần tránh

- **“Class load log có nghĩa static initializer đã chạy.”** Không đúng; dùng `class+init` để quan sát initialization.
- **“Resolution luôn xảy ra ngay sau loading.”** JVM có thể trì hoãn resolution đến khi tham chiếu cần dùng.
- **“Đóng URLClassLoader là dỡ toàn bộ lớp.”** `close()` đóng tài nguyên URL/JAR; unload phụ thuộc reachability và GC.
- **“Gọi `System.gc()` bảo đảm class unload.”** Đây chỉ là yêu cầu/hint, không phải cam kết.
- **“Không thấy log unload ngay nghĩa là leak.”** GC có thể chưa xảy ra hoặc chưa thực hiện unloading.
- **“Hai lớp cùng tên là cùng một lớp.”** Class identity gồm tên nhị phân và defining class loader.
- **“Class loader leak chỉ làm tăng số đối tượng Java.”** Nó có thể giữ metadata lớp trong Metaspace cùng các đối tượng và cấu trúc liên quan.
- **“Một lần chụp jcmd đủ để chứng minh leak.”** Cần chuỗi số liệu qua thời gian và đường tham chiếu giữ loader.

## 12. Bài thực hành

1. Tạo `PluginEntry.java`, đóng gói thành `plugin.jar` và chạy `PluginHost` ở phần 8.
2. Bật `-Xlog:class+load=info,class+unload=info` và xác định loader định nghĩa `plugin.PluginEntry`.
3. Thêm `-Xlog:class+init=info` để phân biệt thời điểm load với thời điểm initialize.
4. Gọi `runPlugin` nhiều lần. Ghi nhận số loader và số lớp hiện tại bằng `ClassLoadingMXBean`.
5. Chụp `jcmd <pid> VM.classloader_stats` trước và sau chuỗi reload nếu lệnh được JVM hỗ trợ.
6. Thu một recording JFR 60 giây và xem summary cùng các event class load/unload mà recording có chứa.
7. Tạo một biến static ở host giữ lại `Class<?>` của plugin sau khi loader đóng. Quan sát vì sao loader cũ có thể vẫn sống. Sau đó xóa tham chiếu và chạy lại thử nghiệm.
8. Thử để một worker thread giữ TCCL trỏ đến plugin loader, rồi sửa bằng cách khôi phục TCCL trong `finally`. So sánh kết quả qua nhiều chu kỳ.

Không yêu cầu một lần chạy phải xuất hiện class unload ngay lập tức. Kết quả cần giải thích được sự khác biệt giữa loader đã đóng, loader đủ điều kiện GC và lớp thực sự được JVM ghi nhận là unloaded.

## Ghi nhớ

Unified logging cho biết sự kiện nạp, khởi tạo và dỡ lớp; `ClassLoadingMXBean` cung cấp bộ đếm tổng; `jcmd` cho biết thống kê và cấu trúc class loader; JFR ghi lại sự kiện theo thời gian. Class unloading phụ thuộc vòng đời của defining class loader và một chu kỳ thu hồi phù hợp. `URLClassLoader.close()` giải phóng tài nguyên JAR nhưng không tự dỡ lớp. Khi nghi ngờ class loader leak, hãy tìm các tham chiếu sống lâu như static cache, thread, TCCL, ThreadLocal, executor, listener và JNI global reference, sau đó xác nhận bằng số liệu qua nhiều chu kỳ reload.
