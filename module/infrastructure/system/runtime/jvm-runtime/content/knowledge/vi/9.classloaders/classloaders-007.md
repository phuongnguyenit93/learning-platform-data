# Bộ nạp tùy biến, plugin và cô lập các phiên bản thư viện

Một ứng dụng Java có thể cần nạp plugin sau khi host đã khởi động, chạy nhiều plugin cùng lúc hoặc cho phép mỗi plugin dùng phiên bản thư viện riêng. Class loader tùy biến là cơ chế nền tảng để tổ chức những namespace lớp độc lập đó. Tuy nhiên, một thiết kế plugin chỉ hoạt động ổn định khi xác định rõ **kiểu nào được chia sẻ**, **kiểu nào được cô lập**, **loader nào định nghĩa chúng** và **khi nào loader được giải phóng**.

JVM nhận diện một lớp thông thường bằng tên nhị phân cùng defining class loader. Vì vậy, hai lớp cùng tên nhưng do hai loader định nghĩa là hai kiểu runtime khác nhau. Điều này cho phép plugin A và plugin B dùng hai phiên bản thư viện có cùng tên lớp, nhưng cũng có nghĩa các đối tượng của hai phiên bản không thể tự động truyền qua lại như cùng một kiểu. Bài học này trình bày cách xây dựng ranh giới đó, dùng `URLClassLoader` và `ServiceLoader`, xử lý resource/context class loader, quản lý vòng đời plugin và tránh class loader leak.

## 1. Vì sao cần class loader tùy biến?

### 1.1 Nạp lớp theo namespace

Class loader tìm bytecode và yêu cầu JVM định nghĩa lớp. Một loader thường quản lý một namespace riêng. Nếu loader A và loader B cùng định nghĩa `com.acme.Plugin`, JVM tạo hai đối tượng `Class` khác nhau:

```java
Class<?> a = loaderA.loadClass("com.acme.Plugin");
Class<?> b = loaderB.loadClass("com.acme.Plugin");

System.out.println(a.getName().equals(b.getName())); // true
System.out.println(a == b);                          // false nếu hai loader định nghĩa riêng
System.out.println(a.getClassLoader());
System.out.println(b.getClassLoader());
```

Đây là nền tảng cho plugin isolation. Hai plugin có thể nạp các phiên bản khác nhau của một thư viện mà không đụng vào namespace của nhau, miễn là các kiểu nội bộ của thư viện không bị trao đổi qua ranh giới plugin.

### 1.2 Những trường hợp thực tế

- **Plugin runtime:** host nạp implementation từ JAR sau khi khởi động, gọi lifecycle method và có thể dừng plugin riêng lẻ.
- **Nhiều phiên bản dependency:** plugin A cần thư viện `codec` phiên bản 1, plugin B cần phiên bản 2.
- **Hot reload:** cập nhật implementation bằng class loader mới, sau đó giải phóng loader cũ khi không còn tham chiếu.
- **Application server:** mỗi ứng dụng triển khai có thể có loader riêng để cô lập classpath và vòng đời.
- **Công cụ và framework:** container, scripting engine, test runner hoặc framework proxy có thể nạp lớp theo nguồn và chính sách riêng.

Class loader giải quyết việc định nghĩa và tìm lớp. Nó không tự thiết kế API plugin, dừng thread, đóng tài nguyên hoặc bảo đảm an toàn cho mã không đáng tin cậy. Các phần đó cần được thiết kế riêng.

## 2. Kiến trúc loader cho host và plugin

### 2.1 Chia sẻ API, cô lập implementation

Một kiến trúc phổ biến có một loader cha chứa API chung của host và các loader con riêng cho từng plugin:

```mermaid
flowchart TD
    B[Bootstrap / Platform loaders]
    H[Application loader của host\nPlugin API và DTO dùng chung]
    A[Plugin loader A\nImplementation A + dependency riêng]
    C[Plugin loader B\nImplementation B + dependency riêng]
    B --> H
    H --> A
    H --> C
```

Các kiểu đi qua ranh giới host/plugin phải có một định nghĩa chung, thường được đặt trong loader cha:

- Interface mà plugin triển khai.
- DTO hoặc kiểu dữ liệu mà host truyền vào plugin và nhận lại.
- Callback, exception và contract dùng chung.
- Những API nền tảng hoặc thư viện mà cả host và plugin cần cùng nhìn thấy.

Implementation và dependency chỉ dùng bên trong plugin có thể thuộc loader con. Ví dụ, plugin A có thể dùng `com.vendor.codec.Parser` phiên bản cũ và plugin B dùng cùng tên đó ở phiên bản mới, nhưng hai plugin chỉ trao đổi `byte[]`, `String` hoặc DTO của host.

### 2.2 Định nghĩa API plugin

Ví dụ API trong module/JAR được host chia sẻ:

```java
package com.acme.spi;

public interface Plugin {
    String name();
    void start(PluginContext context) throws Exception;
    void stop() throws Exception;
}
```

`PluginContext` cũng nên thuộc API dùng chung. Nó có thể cung cấp logger, cấu hình, dịch vụ host và các kiểu dữ liệu đã thống nhất. Không nên để method công khai của interface trả về một kiểu chỉ có trong dependency riêng của plugin.

Ví dụ không nên thiết kế API như sau nếu `VendorSession` có thể khác phiên bản ở từng plugin:

```java
// Tránh đưa kiểu dependency riêng qua API host/plugin.
VendorSession openSession();
```

Thay vào đó, bọc kiểu nội bộ bên trong implementation và trả về interface/DTO do host chia sẻ:

```java
public interface PluginSession extends AutoCloseable {
    byte[] exchange(byte[] request) throws Exception;
    @Override
    void close() throws Exception;
}
```

### 2.3 Vì sao không thể chỉ dựa vào tên lớp?

Nếu host truyền một instance `com.acme.api.Message` do loader A định nghĩa sang plugin đang mong `com.acme.api.Message` do loader B định nghĩa, cast có thể thất bại dù tên in ra giống nhau. Loading constraints cũng có thể làm quá trình liên kết thất bại nếu hai loader phải nhìn nhận cùng một kiểu trong descriptor nhưng lại định nghĩa hai bản khác nhau.

Runtime package cũng phụ thuộc defining loader. Hai lớp có cùng tên package nhưng do loader khác nhau định nghĩa không thuộc cùng runtime package; vì thế không thể dựa vào package-private access để trao đổi thành viên giữa chúng.

## 3. Parent-first và child-first delegation

### 3.1 Parent-first mặc định

`ClassLoader.loadClass` theo triển khai mặc định thường:

1. Kiểm tra loader hiện tại đã nạp lớp chưa.
2. Thử nạp qua parent (hoặc bootstrap loader nếu parent là `null`).
3. Nếu parent không tìm thấy, gọi `findClass` của loader hiện tại.
4. Resolve lớp nếu caller yêu cầu.

Parent-first giúp host và các plugin cùng dùng một định nghĩa API. `URLClassLoader` mặc định cũng sử dụng cơ chế ủy quyền này.

Nếu host đã có `com.vendor.codec.Parser` phiên bản mới trên classpath, một plugin dùng `URLClassLoader` parent-first có thể nhận chính lớp từ host thay vì bản cũ đặt trong thư mục plugin. Điều này là hành vi có chủ đích của delegation, nhưng có thể gây `NoSuchMethodError` nếu plugin được biên dịch với API khác.

### 3.2 Child-first có chọn lọc

Child-first ưu tiên tìm lớp trong vùng của plugin trước rồi mới hỏi parent. Cách này hữu ích để cô lập dependency riêng, nhưng không nên áp dụng cho API dùng chung hoặc các lớp nền tảng.

Một chính sách thường gặp:

| Namespace | Chính sách thường dùng |
|---|---|
| `java.*` và các API nền tảng | Parent/bootstrap-first |
| Package SPI và DTO của host, ví dụ `com.acme.spi.*` | Parent-first |
| Implementation của plugin | Child-first hoặc chỉ tìm trong loader plugin |
| Dependency riêng, không lộ qua API | Child-first nếu cần cô lập phiên bản |
| Thư viện dùng chung có yêu cầu tương thích | Parent-first theo phiên bản host đã kiểm soát |

Phải so khớp package theo ranh giới chính xác. Ví dụ `com.acme.spi.` là prefix rõ ràng; kiểm tra bằng `startsWith("com.acme.spi")` có thể vô tình bắt cả `com.acme.spihelper`.

### 3.3 Ví dụ loader child-first có danh sách package parent-first

`URLClassLoader` đã cung cấp `findClass` để tìm class trong các URL. Có thể mở rộng nó và chỉ đổi thứ tự delegation cho những namespace được phép:

```java
import java.net.URL;
import java.net.URLClassLoader;

public final class PluginClassLoader extends URLClassLoader {
    public PluginClassLoader(URL[] pluginJars, ClassLoader parent) {
        super(pluginJars, parent);
    }

    @Override
    protected Class<?> loadClass(String name, boolean resolve)
            throws ClassNotFoundException {
        synchronized (getClassLoadingLock(name)) {
            Class<?> type = findLoadedClass(name);

            if (type == null) {
                if (isParentFirst(name)) {
                    type = loadFromParent(name);
                } else {
                    try {
                        type = findClass(name); // Ưu tiên JAR của plugin.
                    } catch (ClassNotFoundException notInPlugin) {
                        type = loadFromParent(name);
                    }
                }
            }

            if (resolve) {
                resolveClass(type);
            }
            return type;
        }
    }

    private boolean isParentFirst(String name) {
        return name.startsWith("java.")
            || name.startsWith("com.acme.spi.");
    }

    private Class<?> loadFromParent(String name)
            throws ClassNotFoundException {
        ClassLoader parent = getParent();
        return parent != null
            ? parent.loadClass(name)
            : Class.forName(name, false, null); // Bootstrap loader.
    }
}
```

Đây là mẫu minh họa chính sách, cần điều chỉnh danh sách package và xử lý resource theo cấu trúc ứng dụng thực tế. `getClassLoadingLock(name)` đồng bộ theo tên lớp; `findLoadedClass` tránh định nghĩa lại lớp đã nạp; `findClass` dùng URL của plugin; `loadFromParent` bảo đảm namespace chia sẻ được lấy từ parent. Nếu parent không có một lớp thuộc namespace parent-first, ví dụ trên sẽ báo `ClassNotFoundException` thay vì lén định nghĩa bản sao từ plugin.

Không nên viết child-first bằng cách bỏ qua đồng bộ hoặc bỏ qua `findLoadedClass`. Làm như vậy có thể dẫn đến định nghĩa trùng, race condition hoặc lỗi liên kết khó tái hiện. Các loader phức tạp còn phải xử lý package, sealing, signer, resource và quy tắc module.

### 3.4 Không phải mọi dependency đều cần child-first

Child-first làm tăng khả năng plugin dùng đúng JAR riêng, nhưng cũng có thể tạo hai bản sao của thư viện mà host kỳ vọng dùng chung. Nếu kiểu từ thư viện xuất hiện trong callback, exception, proxy hoặc DTO trao đổi, các bản sao có thể không tương thích.

Hãy bắt đầu bằng parent-first và chỉ chuyển một số namespace dependency sang child-first khi có nhu cầu phiên bản rõ ràng. Danh sách package chia sẻ nên được quản lý như một phần của hợp đồng plugin.

## 4. Nạp plugin từ JAR bằng URLClassLoader

### 4.1 URLClassLoader

`URLClassLoader` có thể nạp class và resource từ thư mục hoặc JAR được chỉ định bằng URL. Đây là lựa chọn đơn giản cho plugin classpath-based:

```java
URL[] urls = {
    pluginDirectory.resolve("plugin.jar").toUri().toURL(),
    pluginDirectory.resolve("lib/codec.jar").toUri().toURL()
};

URLClassLoader loader = new URLClassLoader(
    urls,
    Plugin.class.getClassLoader()
);
```

Parent của loader là loader định nghĩa `Plugin` API. Nhờ parent delegation, plugin sẽ nhìn thấy cùng một `Plugin.class` với host. Các class/resource không có trong parent có thể được tìm từ URL plugin.

Không đóng gói một bản sao của JAR chứa `com.acme.spi.Plugin` vào plugin nếu API đã được host cung cấp. Parent-first thường khiến bản host được chọn, nhưng loại bỏ bản sao khỏi artifact giúp tránh nhầm lẫn khi đổi chính sách loader hoặc debug dependency.

`URLClassLoader` là API vẫn dùng được trong các JDK hiện đại, dù nhiều hệ thống module mới có thể chọn `ModuleLayer` hoặc cơ chế plugin riêng. Đối với JAR được mở bởi loader, gọi `close()` khi plugin đã dừng để đóng các tài nguyên JAR/URL mà loader quản lý.

### 4.2 Đăng ký plugin bằng ServiceLoader

Một cách phổ biến để khám phá implementation là Java SPI với `ServiceLoader`.

API dùng chung:

```java
package com.acme.spi;

public interface Plugin {
    String name();
    void start(PluginContext context) throws Exception;
    void stop() throws Exception;
}
```

Trong JAR plugin, tạo file resource:

```text
META-INF/services/com.acme.spi.Plugin
```

Nội dung file là tên nhị phân của provider, mỗi dòng một implementation, ví dụ:

```text
com.vendor.analytics.AnalyticsPlugin
```

Host khám phá provider bằng loader plugin:

```java
ServiceLoader<Plugin> discovered =
    ServiceLoader.load(Plugin.class, pluginLoader);

for (Plugin plugin : discovered) {
    System.out.println("Found: " + plugin.name());
    plugin.start(context);
}
```

`Plugin.class` phải đến từ loader chia sẻ của host. Provider được nạp bằng `pluginLoader`, nhưng kiểu provider vẫn phải triển khai đúng định nghĩa `Plugin` mà host nhìn thấy.

`ServiceLoader` thường khám phá provider một cách lazy khi duyệt. Vì vậy, nếu muốn đóng loader sau khi khởi tạo, hãy duyệt và giữ danh sách provider trong phạm vi lifecycle plugin, sau đó dừng chúng trước khi đóng loader. Đừng để iterator hoặc `ServiceLoader` được dùng sau khi loader đã đóng.

### 4.3 Module layer với JPMS

Với ứng dụng sử dụng Java Platform Module System, có thể đóng gói plugin thành named module và tạo `ModuleLayer`. Module layer quản lý đồ thị module, readability, exports và service binding. API như `ModuleLayer.defineModulesWithOneLoader` hoặc `defineModulesWithManyLoaders` cho phép chọn cách gắn module với class loader; `ServiceLoader.load(layer, Plugin.class)` khám phá provider trong layer.

Module layer và class loader giải quyết hai khía cạnh liên quan nhưng khác nhau: module layer mô tả quan hệ module, còn class loader định nghĩa lớp. Tạo layer không tự động tạo sandbox bảo mật và cũng không tự động giải quyết lifecycle plugin.

## 5. Cô lập phiên bản thư viện

### 5.1 Ví dụ hai plugin cần hai phiên bản

Giả sử host có hai plugin:

| Thành phần | Dependency nội bộ |
|---|---|
| Plugin A | `com.vendor.codec` phiên bản 1.x |
| Plugin B | `com.vendor.codec` phiên bản 2.x |
| Host | Chỉ phụ thuộc API plugin chung, không dùng kiểu codec nội bộ |

Mỗi plugin được nạp bởi một loader riêng. Plugin A và B có thể cùng nạp tên `com.vendor.codec.Parser`, nhưng `Parser` của A và `Parser` của B là hai kiểu runtime khác nhau.

Để isolation hoạt động:

- JAR dependency riêng nằm trong vùng URL của loader tương ứng.
- Host không đưa dependency đó vào parent classpath nếu plugin cần một phiên bản riêng và dùng parent-first.
- Nếu host bắt buộc có một phiên bản khác, loader plugin cần chính sách child-first có chọn lọc cho package dependency.
- Kiểu dependency riêng không được xuất hiện trong chữ ký API trao đổi giữa host và plugin.

### 5.2 Giữ kiểu nội bộ ở bên trong plugin

Ví dụ plugin tự tạo parser và chuyển kết quả thành DTO dùng chung:

```java
public final class AnalyticsPlugin implements Plugin {
    private VendorParser parser;

    @Override
    public void start(PluginContext context) {
        parser = new VendorParser(); // Kiểu chỉ thuộc plugin.
    }

    public PluginResult analyze(byte[] input) {
        VendorRecord record = parser.parse(input);
        return new PluginResult(record.toSummary());
    }
}
```

Trong ví dụ, `VendorParser` và `VendorRecord` không đi qua ranh giới loader. Chỉ `byte[]` và `PluginResult` của API dùng chung được trao đổi.

### 5.3 Các lỗi khi dependency bị lệch phiên bản

| Lỗi | Ý nghĩa thường gặp |
|---|---|
| `NoSuchMethodError` | Bytecode được biên dịch với method không có trong phiên bản class được nạp. |
| `NoSuchFieldError` | Field có tên/descriptor mong đợi không tồn tại ở runtime. |
| `IncompatibleClassChangeError` | Thành viên hoặc quan hệ class/interface đã thay đổi không tương thích nhị phân. |
| `ClassCastException` | Hai phía dùng hai định nghĩa kiểu khác nhau, thường do loader khác nhau. |
| `LinkageError: loader constraint violation` | JVM yêu cầu hai loader nhìn thấy cùng một kiểu trong ranh giới liên kết nhưng chúng định nghĩa khác nhau. |
| `ServiceConfigurationError` | Provider SPI không thể được nạp, khởi tạo hoặc không phù hợp với service API. |

Khi gặp lỗi, hãy xác định class loader và nguồn JAR của lớp thực tế. Tên thư viện hoặc tên package giống nhau không đủ để chứng minh đúng phiên bản đang được sử dụng.

## 6. Resource và context class loader

### 6.1 Resource cũng có namespace và thứ tự tìm kiếm

Plugin thường chứa resource như:

- `plugin.properties` hoặc YAML cấu hình.
- File template, schema và dữ liệu mặc định.
- `META-INF/services/...` cho SPI.
- Resource cho logging, serializer hoặc framework.

`ClassLoader.getResource(name)` và `getResources(name)` dùng chính sách tìm kiếm của loader. Mặc định, `getResource` thường hỏi parent trước rồi mới tìm local. Nếu class loading được cấu hình child-first nhưng resource vẫn parent-first, plugin có thể nạp class từ JAR riêng nhưng lại đọc nhầm resource cùng tên từ host.

Với service descriptor, `getResources` có thể cần trả về nhiều resource từ nhiều JAR. Khi tùy biến resource lookup, đừng vô tình bỏ các provider descriptor khác; thứ tự và cách gộp resource là một phần của hợp đồng plugin.

### 6.2 Thread context class loader (TCCL)

Một số thư viện không biết loader của class gọi trực tiếp. Chúng dùng **thread context class loader** để khám phá provider, driver hoặc resource theo ngữ cảnh ứng dụng. API lấy/đặt TCCL:

```java
Thread thread = Thread.currentThread();
ClassLoader previous = thread.getContextClassLoader();

try {
    thread.setContextClassLoader(pluginLoader);
    plugin.start(context);
} finally {
    thread.setContextClassLoader(previous);
}
```

Luôn khôi phục TCCL trong `finally`. Nếu một thread pool sống lâu giữ TCCL trỏ đến plugin loader sau khi plugin đã dừng, thread đó có thể giữ loader và toàn bộ class metadata của plugin sống lâu hơn dự kiến.

### 6.3 Worker thread và TCCL kế thừa

Thread mới thường kế thừa context class loader từ thread tạo nó. Nếu plugin tạo worker trong khi TCCL đang trỏ đến plugin loader, worker có thể tiếp tục giữ loader đó. Khi dừng plugin, hãy yêu cầu worker kết thúc, khôi phục/đặt TCCL phù hợp và kiểm tra thread dump để chắc chắn không còn thread plugin sống.

## 7. Resource, package và metadata khi định nghĩa lớp

### 7.1 Package thuộc về defining loader

Runtime package được xác định bởi tên package và defining class loader. Vì vậy, hai lớp cùng khai báo `package com.acme.internal` nhưng được định nghĩa bởi hai loader khác nhau không thuộc cùng runtime package. Package-private access giữa chúng không được bảo đảm.

Khi xây dựng custom loader, hãy tránh chia một package nội bộ thành nhiều loader nếu thiết kế dựa vào package-private access. Đặt các lớp cần truy cập package-private cùng một defining loader.

### 7.2 Package sealing và signer

JAR có thể khai báo package sealing để yêu cầu các lớp trong package phải đến từ cùng code source theo quy tắc của `URLClassLoader`. JAR có chữ ký cũng mang signer information được JVM kiểm tra khi định nghĩa lớp. Nếu plugin ghép các JAR khác nhau chứa cùng package, package sealing hoặc signer mismatch có thể khiến định nghĩa lớp thất bại.

Với plugin loader, cần quyết định rõ package nào thuộc plugin, package nào được chia sẻ và nguồn JAR nào được phép cung cấp lớp trong từng package. Tránh đặt các lớp cùng package vào nhiều loader khi cần package access hoặc sealing nhất quán.

### 7.3 Code source và ProtectionDomain

Khi định nghĩa lớp, loader có thể gắn thông tin `CodeSource` và `ProtectionDomain` để thể hiện nguồn bytecode và các thuộc tính liên quan. Điều này hữu ích cho chẩn đoán nguồn JAR, nhưng không biến class loader thành ranh giới bảo mật đáng tin cậy cho mã không tin cậy.

## 8. Vòng đời plugin và class loader unloading

### 8.1 Đóng URLClassLoader không đồng nghĩa unload class

`URLClassLoader.close()` đóng các tài nguyên JAR/URL mà loader đã mở và ngăn việc mở thêm một số resource mới qua loader đó. Lời gọi này **không** tự động xóa các lớp đã định nghĩa khỏi JVM và không bảo đảm class metadata được thu hồi ngay.

Class unloading có thể xảy ra khi class loader đủ điều kiện được garbage collector thu hồi, thường là khi loader và các lớp do nó định nghĩa không còn reachable từ các root có thể truy cập. Thời điểm thu hồi do JVM/GC quyết định.

### 8.2 Quy trình dừng plugin

Một lifecycle có kiểm soát thường theo thứ tự:

1. Ngừng nhận request hoặc task mới cho plugin.
2. Gọi `stop()` để plugin hoàn tất công việc đang diễn ra trong giới hạn thời gian.
3. Shutdown executor/scheduler do plugin tạo; chờ task kết thúc, sau đó interrupt các task còn lại nếu cần.
4. Đóng socket, file, database connection, native resource và các tài nguyên do plugin sở hữu.
5. Hủy đăng ký listener, callback, MBean, JDBC driver hoặc registry entry do plugin đăng ký.
6. Xóa reference trong cache, static registry, thread local, proxy và host service container.
7. Khôi phục TCCL trên các thread host; bảo đảm thread plugin đã kết thúc.
8. Gọi `URLClassLoader.close()`.
9. Bỏ mọi reference còn lại đến provider instance, `Class`, `Method`, `MethodHandle`, reflection metadata và loader.

```mermaid
flowchart TD
    A[Plugin đang hoạt động] --> B[Ngừng nhận việc mới]
    B --> C[Gọi Plugin.stop]
    C --> D[Shutdown thread và executor]
    D --> E[Đóng resource, unregister listener]
    E --> F[Xóa cache và reference]
    F --> G[Khôi phục TCCL]
    G --> H[Đóng URLClassLoader]
    H --> I[Loader không còn reachable]
    I --> J[GC có thể unload class metadata]
```

Nếu bỏ qua bước dừng thread hoặc xóa reference, loader có thể vẫn reachable và không được unload dù đã gọi `close()`.

### 8.3 Nguồn gây class loader leak

Các nguồn giữ loader plugin sống thường gặp:

- Thread hoặc executor sống lâu có TCCL trỏ đến plugin loader.
- `ThreadLocal` trên thread dùng chung giữ object do plugin định nghĩa.
- Static cache hoặc registry của host giữ `Class`, instance hoặc callback của plugin.
- Listener, timer, shutdown hook hoặc MBean chưa được unregister.
- JDBC driver, logging plugin, serializer hoặc framework registry giữ implementation.
- Proxy, lambda, `MethodHandle` hoặc reflection object được cache ở phía host.
- Plugin tạo thread nhưng không dừng; stack frame hoặc context của thread vẫn tham chiếu lớp plugin.

Hậu quả có thể là Metaspace tăng sau mỗi lần reload, số class loader tăng dần và cuối cùng gặp `OutOfMemoryError: Metaspace`.

### 8.4 Kiểm tra khả năng unload

Trên HotSpot, có thể dùng các công cụ:

```bash
java -Xlog:class+load=info,class+unload=info -jar host.jar
jcmd <pid> VM.classloader_stats
jcmd <pid> GC.class_histogram
```

Log `class+unload` giúp xác nhận lớp được unload; `VM.classloader_stats` cho thấy loader và metadata đang được quản lý; histogram giúp nhìn loại object còn giữ nhiều. Tùy phiên bản JDK, tên lệnh và mức thông tin có thể khác. Nếu loader không được thu hồi, hãy tìm reference chain trong heap dump và kiểm tra thread dump/TCCL.

## 9. Class loader không phải sandbox bảo mật

Class loader có thể cô lập namespace, phiên bản dependency và một phần tài nguyên nạp lớp. Nó không phải ranh giới bảo mật đủ mạnh để chạy plugin không đáng tin cậy trong cùng process. Plugin có thể truy cập tài nguyên và API mà process được phép sử dụng, tạo thread, dùng native code hoặc làm cạn CPU/bộ nhớ.

Nếu cần chạy code bên thứ ba không tin cậy, hãy cân nhắc process riêng hoặc container với quyền hệ điều hành, giới hạn CPU/bộ nhớ, filesystem/network policy và giao tiếp IPC được kiểm soát. Class loader vẫn hữu ích cho cấu trúc plugin trong mỗi process, nhưng không thay thế isolation ở cấp hệ điều hành.

## 10. Checklist thiết kế và chẩn đoán

### 10.1 Trước khi triển khai plugin

- Xác định API/DTO nào phải được chia sẻ và đặt chúng trong parent/shared loader.
- Liệt kê package dependency riêng cần cô lập phiên bản.
- Chọn parent-first mặc định; chỉ áp dụng child-first cho namespace được kiểm soát.
- Không để kiểu dependency nội bộ xuất hiện trong public method descriptor của API plugin.
- Quy định resource lookup và cách gộp `META-INF/services`.
- Xác định ai sở hữu thread, executor, TCCL, listener, cache và tài nguyên của plugin.
- Thiết kế `start`/`stop` có thể gọi theo lifecycle rõ ràng và có timeout.

### 10.2 Khi gặp lỗi

| Dấu hiệu | Kiểm tra đầu tiên |
|---|---|
| `ClassCastException` dù tên lớp giống nhau | So sánh `getClassLoader()` của hai kiểu. |
| `NoSuchMethodError` hoặc `NoSuchFieldError` | Xác định JAR và phiên bản class thực tế được nạp. |
| `LinkageError: loader constraint violation` | So sánh loader của các kiểu trong descriptor method/field. |
| Plugin không tìm thấy provider | Kiểm tra `META-INF/services`, loader truyền cho `ServiceLoader` và resource lookup. |
| Plugin đọc nhầm file cấu hình | Kiểm tra thứ tự `getResource`/`getResources` và resource trùng tên ở parent. |
| Metaspace tăng sau reload | Kiểm tra thread, TCCL, ThreadLocal, static cache, listener và registry. |
| Package-private access lỗi | Xác nhận các lớp thuộc cùng runtime package và defining loader. |

### 10.3 Đoạn code chẩn đoán lớp

```java
static void describe(Class<?> type) {
    var source = type.getProtectionDomain().getCodeSource();
    System.out.println("class  = " + type.getName());
    System.out.println("loader = " + type.getClassLoader());
    System.out.println("module = " + type.getModule());
    System.out.println("source = " + (source == null ? null : source.getLocation()));
}
```

Gọi hàm cho interface plugin, implementation, DTO và kiểu dependency nghi ngờ bị trùng. So sánh tên lớp, defining loader, module và code source sẽ cho biết JVM đang dùng đúng artifact và namespace dự kiến hay không.

## 11. Những điểm cần ghi nhớ

- Class loader tùy biến cho phép nạp lớp từ nguồn và namespace riêng; danh tính lớp phụ thuộc tên nhị phân cùng defining loader.
- Kiến trúc plugin ổn định thường chia sẻ API/DTO trong parent loader và cô lập implementation/dependency trong loader con.
- Parent-first là mặc định an toàn cho kiểu dùng chung. Child-first chỉ nên áp dụng có chọn lọc cho dependency nội bộ cần phiên bản riêng.
- `URLClassLoader` nạp class/resource từ URL; `ServiceLoader` có thể khám phá provider qua loader được chỉ định.
- Class và resource có thể có thứ tự delegation khác nhau. Cần kiểm tra cả `getResource` và `getResources`, đặc biệt với `META-INF/services`.
- TCCL giúp thư viện khám phá class/resource theo ngữ cảnh; phải khôi phục TCCL và dừng worker để tránh giữ loader.
- Runtime package bao gồm tên package và defining loader; cùng chuỗi package không đồng nghĩa cùng package runtime.
- `URLClassLoader.close()` đóng tài nguyên JAR nhưng không tự unload class. GC chỉ có thể thu hồi class metadata khi loader không còn reachable.
- Thread, ThreadLocal, cache, listener, registry và reflection object là các nguồn class loader leak phổ biến.
- Class loader isolation không phải sandbox bảo mật cho mã không đáng tin cậy; dùng process/container khi cần ranh giới bảo mật.
- Kết hợp class loading/unloading log, `jcmd VM.classloader_stats`, thread dump và heap dump để xác minh plugin được nạp và giải phóng đúng vòng đời.

Khi thiết kế plugin, hãy xác định trước ranh giới kiểu: API nào host và plugin cùng dùng, dependency nào chỉ thuộc plugin, và resource nào phải được tìm từ loader nào. Sau đó quản lý lifecycle đến cùng — dừng công việc, đóng tài nguyên, xóa reference và giải phóng loader — để vừa cô lập được phiên bản thư viện vừa tránh giữ class metadata không cần thiết trong JVM.
