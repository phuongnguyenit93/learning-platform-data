# Ủy quyền cho bộ nạp cha và lựa chọn cơ chế nạp riêng

Khi JVM cần một class, class loader chịu trách nhiệm tìm bytecode, định nghĩa class và kết nối class đó với runtime. Một ứng dụng có thể có nhiều class loader: loader của JDK, loader của ứng dụng, loader của framework và loader riêng cho plugin. Vì thế, câu hỏi không chỉ là “class có trong JAR hay không?”, mà còn là “loader nào đang tìm class, loader đó hỏi ai trước, và loader nào thực sự định nghĩa class?”.

Mặc định, `ClassLoader` của Java dùng cơ chế **parent delegation**: kiểm tra class đã được nạp, hỏi loader cha trước, rồi mới tự tìm class nếu parent không tìm thấy. Cơ chế này giúp các class nền tảng và API dùng chung có một định nghĩa nhất quán. Một số ứng dụng như plugin platform hoặc application server cần cách ly phiên bản thư viện, nên có thể chọn child-first hoặc một chính sách nạp riêng có chọn lọc.

Bài học này thuộc chương **Bộ nạp lớp** của module RUNTIME_JVM_RUNTIME. Trọng tâm là hiểu quy trình mặc định, biết điểm mở rộng của `ClassLoader`, chọn chính sách delegation phù hợp và nhận diện các lỗi có thể xuất hiện khi thay đổi chính sách nạp.

Sau bài học, bạn có thể:

- Mô tả quy trình parent-first trong `ClassLoader.loadClass()`.
- Phân biệt bootstrap, platform và application/system class loader.
- Giải thích vai trò của `findLoadedClass()`, `findClass()`, `defineClass()` và `resolveClass()`.
- Chọn parent-first, child-first hoặc delegation theo package dựa trên yêu cầu cách ly và chia sẻ API.
- Giải thích class identity theo tên nhị phân và defining class loader.
- Nhận diện lỗi `ClassCastException`, `LinkageError`, xung đột class và rò rỉ class loader.
- Dùng class-loading log, `jcmd`, JFR và thông tin runtime để chẩn đoán.

## 1. Vì sao class loader cần ủy quyền?

Một class Java không được xác định chỉ bởi tên file `.class`. JVM cần một class loader định nghĩa nó. Nhiều loader có thể cùng tồn tại để tạo các namespace độc lập, nhưng các phần của ứng dụng vẫn cần chia sẻ những kiểu nền tảng và API chung.

Ví dụ, một ứng dụng có thể có:

```text
JVM
├── Bootstrap loader
│   └── Các class nền tảng của Java
├── Platform loader
│   └── Các module/nền tảng Java
└── Application (system) loader
    ├── Ứng dụng chính
    ├── Framework
    └── Plugin loader
        ├── Plugin A
        └── Plugin B
```

Nếu mỗi plugin tự định nghĩa một bản sao của `java.lang.String`, `java.sql.Connection` hoặc API mà ứng dụng và plugin dùng chung, các thành phần có thể không còn nói cùng một kiểu runtime. Parent delegation giảm nguy cơ này bằng cách ưu tiên định nghĩa đã có ở loader cha.

Các lợi ích thường gặp:

- **Nhất quán kiểu nền tảng:** class cốt lõi của Java được nạp bởi loader nền tảng thích hợp.
- **Chia sẻ API:** ứng dụng và plugin cùng nhìn thấy một định nghĩa API do loader cha cung cấp.
- **Tránh nạp lặp:** loader con có thể dùng lại class đã được loader cha nạp.
- **Ranh giới namespace:** plugin có thể có class riêng, trong khi vẫn dùng các kiểu chung từ parent.
- **Kiểm soát thứ tự ưu tiên:** hệ thống có thể quyết định package nào dùng bản thư viện của ứng dụng và package nào dùng bản riêng của plugin.

Parent delegation là chính sách phổ biến của các loader chuẩn, không phải yêu cầu bắt buộc rằng mọi class loader tùy chỉnh đều phải hỏi parent trước. JVM cho phép ứng dụng xây dựng loader với chính sách khác, miễn là vẫn tuân thủ các ràng buộc và quy tắc bảo vệ của nền tảng.

## 2. Hệ thống class loader thường gặp

Trong các JDK hiện đại, có ba loader nền tảng thường được nhắc đến:

| Loader | Vai trò khái quát | Cách nhận diện |
|---|---|---|
| Bootstrap class loader | Nạp các class nền tảng cốt lõi từ runtime image. | Thường được biểu diễn bằng `null` khi gọi `Class.getClassLoader()` cho class do bootstrap loader định nghĩa. |
| Platform class loader | Nạp các class thuộc nền tảng Java mà không thuộc nhóm bootstrap. | Có thể lấy bằng `ClassLoader.getPlatformClassLoader()` từ Java 9. |
| Application/system class loader | Nạp ứng dụng và thư viện trên classpath hoặc module path theo cấu hình launcher. | Có thể lấy bằng `ClassLoader.getSystemClassLoader()`. |

Quan hệ parent thường có dạng:

```text
Bootstrap loader
       ↑
Platform loader
       ↑
Application/system loader
       ↑
Custom loader (ví dụ plugin loader)
```

Mũi tên biểu diễn quan hệ parent: loader ở dưới thường ủy quyền lên loader ở trên trước khi tự tìm class. Bootstrap loader không phải một đối tượng `ClassLoader` Java thông thường mà ứng dụng có thể thao tác trực tiếp; API biểu diễn nó bằng `null` trong một số trường hợp.

### Khác biệt lịch sử giữa JDK 8 và JDK 9+

Trong JDK 8 và các phiên bản cũ hơn, cấu trúc thường được mô tả bằng bootstrap, extension và application class loader. Từ JDK 9, platform class loader thay vị trí extension loader trong mô hình loader chuẩn cùng với hệ thống module. Khi đọc tài liệu hoặc thread dump cũ, cần lưu ý tên loader và cấu trúc runtime thay đổi theo phiên bản.

### Quan hệ giữa class loader và module

Class loader quyết định cách tìm và định nghĩa class. Module system còn quản lý module readability, exports và opens. Một class được loader tìm thấy chưa chắc package của nó đã được module khác đọc hoặc truy cập hợp lệ. Vì vậy, lỗi do module access không thể giải quyết chỉ bằng cách đổi thứ tự delegation.

## 3. Quy trình parent delegation mặc định

Phương thức `ClassLoader.loadClass(name)` thường gọi overload `loadClass(name, false)`. Cách triển khai mặc định có thể tóm tắt như sau:

1. Lấy khóa đồng bộ phù hợp cho tên class bằng `getClassLoadingLock(name)`.
2. Kiểm tra `findLoadedClass(name)` để xem loader đã được ghi nhận là loader khởi tạo cho class đó hay chưa.
3. Nếu chưa có, thử nạp qua parent. Nếu parent là `null`, thử bootstrap loader.
4. Nếu parent/bootstrap không tìm thấy, gọi `findClass(name)` để loader hiện tại tự tìm và định nghĩa class.
5. Nếu caller yêu cầu resolve, gọi `resolveClass(c)`.
6. Trả về đối tượng `Class`.

Sơ đồ parent-first:

```mermaid
flowchart TD
    A[loadClass tên class] --> B[Đồng bộ theo khóa tên class]
    B --> C{findLoadedClass đã có?}
    C -->|Có| H[Trả về Class]
    C -->|Chưa| D{Có parent?}
    D -->|Có| E[Parent loadClass]
    D -->|Không| F[Tìm ở bootstrap loader]
    E --> G{Tìm thấy?}
    F --> G
    G -->|Có| H
    G -->|Không| I[findClass của loader hiện tại]
    I --> J{resolve được yêu cầu?}
    J -->|Có| K[resolveClass]
    J -->|Không| H
    K --> H
```

Đây là mô hình khái quát của cách `ClassLoader` triển khai parent-first. Một số loader nền tảng hoặc loader tùy chỉnh có thể có logic riêng. Việc nạp và resolution cũng có thể được JVM thực hiện theo thời điểm phù hợp với đặc tả; không nên giả định toàn bộ class trong dependency được nạp ngay khi ứng dụng khởi động.

### 3.1. `findLoadedClass(name)`

`findLoadedClass()` kiểm tra class loader đã được ghi nhận là initiating loader cho class có tên nhị phân đó hay chưa. Nó giúp tránh định nghĩa lặp class khi loader đã tham gia vào việc nạp class trước đó.

Điểm cần phân biệt: initiating loader không nhất thiết là defining loader. Ví dụ, plugin loader gọi `loadClass("com.example.Api")`, parent tìm thấy và trả về class do parent định nghĩa. Plugin loader đã khởi tạo yêu cầu nạp và có thể được ghi nhận là initiating loader, nhưng parent mới là defining loader.

### 3.2. `findClass(name)`

`findClass()` là điểm mở rộng được khuyến nghị khi loader cần tự tìm bytecode. Cách triển khai parent-first mặc định chỉ gọi `findClass()` sau khi parent không tìm thấy class.

Custom loader thường override `findClass()` để tìm bytecode trong thư mục, JAR, kho lưu trữ hoặc nguồn từ xa rồi định nghĩa class bằng `defineClass()`. Việc override `findClass()` vẫn giữ được thứ tự parent-first của `loadClass()` mặc định.

### 3.3. `defineClass()`

`defineClass()` chuyển mảng byte chứa class file thành đối tượng `Class` gắn với defining loader hiện tại. JVM kiểm tra tên, định dạng, version, verifier và các ràng buộc liên quan. Nếu bytecode không hợp lệ hoặc tên không phù hợp, thao tác có thể thất bại bằng các lỗi như `ClassFormatError`, `UnsupportedClassVersionError`, `VerifyError`, `SecurityException` hoặc lỗi liên kết khác.

Định nghĩa class là thao tác có ràng buộc về package, signer và protection domain. Loader sản xuất cần xử lý package metadata, sealing, CodeSource và quyền truy cập nhất quán; không nên xem `defineClass()` như thao tác đơn giản để nạp mọi byte bất kỳ.

### 3.4. `resolveClass()`

`resolveClass()` yêu cầu JVM liên kết class đã được định nghĩa theo cơ chế của runtime. Nó không tương đương với initialization và không chạy static initializer chỉ vì được gọi. Initialization là giai đoạn riêng, xảy ra khi có active use phù hợp theo quy tắc JVM.

## 4. Viết một class loader mở rộng `findClass()`

Nếu mục tiêu chỉ là nạp class từ một thư mục hoặc kho lưu trữ riêng trong khi vẫn ưu tiên parent, hãy giữ `loadClass()` mặc định và override `findClass()`.

Ví dụ minh họa loader đọc class file từ một thư mục:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

public final class DirectoryClassLoader extends ClassLoader {
    private final Path root;

    public DirectoryClassLoader(Path root, ClassLoader parent) {
        super(parent);
        this.root = root.toAbsolutePath().normalize();
    }

    @Override
    protected Class<?> findClass(String name) throws ClassNotFoundException {
        if (!name.startsWith("plugins.")) {
            throw new ClassNotFoundException(name);
        }

        Path classFile = root
                .resolve(name.replace('.', '/') + ".class")
                .normalize();

        if (!classFile.startsWith(root)) {
            throw new ClassNotFoundException(name);
        }

        try {
            byte[] bytes = Files.readAllBytes(classFile);
            return defineClass(name, bytes, 0, bytes.length);
        } catch (IOException ex) {
            throw new ClassNotFoundException(name, ex);
        }
    }
}
```

Sử dụng:

```java
Path pluginDirectory = Path.of("plugins/classes");
ClassLoader loader = new DirectoryClassLoader(
        pluginDirectory,
        ClassLoader.getSystemClassLoader()
);

Class<?> pluginType = loader.loadClass("plugins.PdfPlugin");
```

Khi gọi `loader.loadClass("plugins.PdfPlugin")`, parent được hỏi trước. Chỉ khi parent không tìm thấy, `findClass()` mới đọc file trong thư mục plugin. Ví dụ giới hạn package `plugins.` để loader không tự định nghĩa tùy tiện class nền tảng hoặc API dùng chung.

Đây là ví dụ học tập, chưa phải một loader sản xuất đầy đủ. Một triển khai thật cần xác định rõ cách xử lý package metadata, resource, JAR sealing, CodeSource, chữ ký, quyền truy cập, đồng bộ hóa và vòng đời đóng tài nguyên. Nếu chỉ cần nạp từ JAR hoặc URL, hãy cân nhắc `URLClassLoader`, `ModuleLayer` hoặc cơ chế plugin có sẵn thay vì tự viết loader.

## 5. Khi nào cần child-first?

Parent-first phù hợp khi ứng dụng muốn class nền tảng và API dùng chung có một định nghĩa thống nhất. Nhưng có những hệ thống cần ưu tiên bản thư viện nằm trong loader con.

Ví dụ, một ứng dụng server có hai plugin:

```text
Plugin A ── dùng library-json phiên bản 1
Plugin B ── dùng library-json phiên bản 2
```

Nếu cả hai plugin cùng dùng một application loader và classpath chỉ chứa một phiên bản, chúng có thể xung đột dependency. Mỗi plugin loader riêng với child-first có thể giúp nạp bản thư viện riêng cho plugin đó, trong khi vẫn ủy quyền các API chia sẻ cho parent.

Child-first thường có các đặc điểm:

- Kiểm tra class đã được loader con nạp chưa.
- Thử tìm và định nghĩa class trong nguồn của loader con trước.
- Nếu không tìm thấy, mới ủy quyền lên parent/bootstrap.
- Có thể dùng chính sách theo package: child-first cho thư viện nội bộ, parent-first cho API dùng chung và class nền tảng.

Child-first không phải cách sửa mặc định cho `ClassNotFoundException`. Nó là quyết định kiến trúc về namespace và cách ly dependency.

### 5.1. Mã giả child-first

Không nên sao chép một override `loadClass()` đơn giản mà bỏ qua khóa, class đã nạp hoặc bootstrap delegation. Mã giả sau mô tả ý tưởng chính:

```text
loadClass(name, resolve):
    khóa = getClassLoadingLock(name)
    đồng bộ trên khóa:
        class = findLoadedClass(name)

        nếu class chưa có:
            nếu name thuộc package phải parent-first:
                thử parent/bootstrap trước
                nếu không tìm thấy: thử findClass(name)
            ngược lại:
                thử findClass(name) trước
                nếu không tìm thấy: thử parent/bootstrap

        nếu resolve:
            resolveClass(class)

        trả về class
```

Đây là mã giả để làm rõ thứ tự, không phải đoạn Java có thể biên dịch trực tiếp. Trong Java, cần xử lý parent `null` bằng bootstrap lookup thích hợp, giữ nguyên lỗi có ý nghĩa, tránh định nghĩa trùng khi có tải đồng thời và tuân thủ giới hạn package nền tảng.

### 5.2. Không tự định nghĩa class nền tảng

Class loader ứng dụng không được phép tự định nghĩa các class trong namespace được bảo vệ như `java.*`. Một nỗ lực định nghĩa class có tên thuộc package nền tảng bị cấm có thể gây `SecurityException` hoặc bị JVM từ chối. Với child-first, luôn ủy quyền các class nền tảng cho loader chuẩn.

Đối với package khác, cần xác định rõ package nào phải dùng bản dùng chung. Ví dụ, nếu API `com.example.plugin.spi.Plugin` được định nghĩa lại trong từng plugin loader, object plugin có thể không cast được về interface mà ứng dụng mong đợi. Vì thế, package API thường cần parent-first; thư viện triển khai riêng mới có thể child-first.

## 6. Delegation theo package và chính sách lai

Trong thực tế, chính sách thường không phải parent-first cho mọi class hoặc child-first cho mọi class. Một loader có thể phân loại package:

| Nhóm package | Chính sách thường phù hợp | Lý do |
|---|---|---|
| `java.*` và class nền tảng | Luôn ủy quyền loader nền tảng | Không được tự định nghĩa bản thay thế và phải dùng runtime chuẩn. |
| API plugin dùng chung | Parent-first | Host và plugin phải thống nhất class identity của interface/DTO. |
| Thư viện riêng của plugin | Có thể child-first | Cho phép plugin dùng phiên bản độc lập. |
| Thư viện logging, JDBC hoặc SPI dùng chung | Cần quyết định rõ theo kiến trúc | Tránh nạp trùng provider, driver hoặc API mà framework kỳ vọng dùng chung. |
| Package nội bộ của ứng dụng | Thường parent-first hoặc chỉ một loader sở hữu | Tránh nhiều định nghĩa không cần thiết. |

Chính sách package cần được thiết kế cùng với resource lookup. `getResource()`, `getResources()` và `ServiceLoader` có quy tắc tìm resource/provider riêng; child-first class loading nhưng parent-first resource loading có thể tạo tình huống class và file cấu hình/provider đến từ hai nguồn khác nhau.

Ví dụ, `META-INF/services/com.example.spi.Codec` khai báo provider cho `ServiceLoader`. Nếu plugin loader nạp provider class từ thư mục riêng nhưng resource service được lấy từ parent hoặc ngược lại, provider có thể không được phát hiện hoặc có kiểu không tương thích. Hãy kiểm tra cả class lookup lẫn resource lookup.

## 7. Class identity: tên class và defining loader

Danh tính runtime của class được xác định bởi tên nhị phân và defining class loader:

\[
\text{Class identity} = (\text{binary name},\; \text{defining loader})
\]

Giả sử hai loader cùng định nghĩa `com.example.api.Message`:

```text
Loader A ── defineClass("com.example.api.Message")
Loader B ── defineClass("com.example.api.Message")
```

Hai kết quả là hai kiểu runtime khác nhau dù tên hiển thị giống hệt. Object được tạo từ class của loader A không thể tự động cast sang class cùng tên do loader B định nghĩa.

Một lỗi điển hình:

```text
ClassCastException: class com.example.api.Message
cannot be cast to class com.example.api.Message
```

Thông báo nhìn có vẻ vô lý, nhưng nguyên nhân thường là hai defining loader khác nhau. Hãy in loader của hai class:

```java
System.out.println(typeA.getClassLoader());
System.out.println(typeB.getClassLoader());
System.out.println(typeA == typeB);
```

`Class.getClassLoader()` cho biết defining loader. Nếu kết quả là `null`, class được định nghĩa bởi bootstrap loader.

### 7.1. Initiating loader và defining loader

Hai vai trò này không giống nhau:

- **Initiating loader:** loader đã bắt đầu hoặc tham gia yêu cầu nạp class và được JVM ghi nhận là initiating loader.
- **Defining loader:** loader thực sự gọi cơ chế định nghĩa class và tạo class identity.

Trong parent delegation, child có thể là initiating loader trong khi parent là defining loader. Khi chẩn đoán, hãy hỏi cả “loader nào yêu cầu class?” và “loader nào định nghĩa class?”.

### 7.2. Loader constraints và lỗi liên kết

JVM có các ràng buộc về kiểu để bảo đảm các phương thức được liên kết nhất quán, đặc biệt với kiểu xuất hiện trong descriptor của phương thức có quan hệ override hoặc lời gọi qua nhiều loader. Nếu các loader định nghĩa các kiểu không tương thích tại những vị trí phải thống nhất, JVM có thể ném `LinkageError` như `LinkageError` cụ thể liên quan đến loader constraint violation hoặc `IncompatibleClassChangeError`, tùy tình huống.

Đừng chỉ kiểm tra tên class trong stack trace; hãy kiểm tra defining loader, descriptor và nguồn artifact của từng class.

## 8. Rủi ro khi thay đổi chính sách delegation

Child-first có thể giải quyết xung đột dependency nhưng cũng tạo ra các rủi ro mới:

- **API bị nạp trùng:** host và plugin không còn dùng cùng interface hoặc DTO, gây `ClassCastException` hoặc lỗi liên kết.
- **Phiên bản class không đồng bộ:** class từ thư viện A tham chiếu method/field của phiên bản B, dẫn đến `NoSuchMethodError`, `NoSuchFieldError` hoặc `IncompatibleClassChangeError`.
- **Xung đột package:** nhiều loader định nghĩa cùng package hoặc package sealing bị vi phạm.
- **Service/provider bị lệch:** resource `META-INF/services` và provider class đến từ các loader khác nhau.
- **Reflection khó dự đoán:** framework dùng một loader để tìm class nhưng code ứng dụng dùng loader khác.
- **Tăng footprint:** mỗi loader có thể giữ metadata và class riêng, làm tăng Metaspace và số class đã nạp.
- **Rò rỉ class loader:** tham chiếu còn sống từ thread, ThreadLocal, static cache, listener hoặc JNI có thể giữ loader và toàn bộ class của nó không được unload.
- **Deadlock khi nạp đồng thời:** custom loader đồng bộ hóa không đúng có thể tạo chu trình chờ giữa các loader.

Vì vậy, chỉ chọn child-first cho namespace thật sự cần cách ly. Các API trao đổi giữa host và plugin nên được định nghĩa ở loader cha chung.

## 9. Nạp class đồng thời và khóa của class loader

Nhiều luồng có thể đồng thời yêu cầu cùng một class. Class loader cần ngăn việc định nghĩa cùng một class nhiều lần và tránh trạng thái không nhất quán.

Triển khai mặc định của `ClassLoader.loadClass()` đồng bộ theo khóa trả về bởi `getClassLoadingLock(name)`. Với loader không parallel-capable, khóa thường là chính loader; với loader parallel-capable, runtime có thể dùng khóa theo từng tên class để cho phép nạp các class khác nhau song song.

Một custom loader có thể đăng ký khả năng parallel-capable bằng `registerAsParallelCapable()` trong quá trình khởi tạo lớp loader, với điều kiện các superclass cần thiết cũng hỗ trợ. Khi đó, code override `loadClass()` phải dùng `getClassLoadingLock(name)` thay vì tự tạo khóa toàn cục hoặc đồng bộ tùy tiện.

### 9.1. Tránh deadlock giữa các loader

Giả sử loader A đang giữ khóa của A và yêu cầu class từ B; đồng thời loader B đang giữ khóa của B và yêu cầu class từ A. Nếu mỗi loader giữ khóa trong suốt quá trình gọi sang loader kia, hai luồng có thể chờ nhau mãi.

Để giảm rủi ro:

- Ưu tiên cơ chế `loadClass()` chuẩn và chỉ override phần cần thiết.
- Dùng `getClassLoadingLock(name)` đúng quy tắc.
- Tránh gọi callback ứng dụng hoặc thực hiện công việc dài trong vùng khóa.
- Thiết kế quan hệ delegation không tạo chu trình A → B → A.
- Kiểm thử nạp đồng thời các class có dependency chéo.

## 10. Resource loading và `ServiceLoader`

Class loader còn cung cấp API tìm resource như:

```java
URL resource = loader.getResource("config/plugin.properties");
Enumeration<URL> all = loader.getResources("META-INF/services/com.example.spi.Codec");
```

Việc tìm resource liên quan đến loader nhưng không đồng nhất với việc định nghĩa class. Một loader có thể dùng chính sách riêng cho `getResource()` hoặc `getResources()`. Khi thiết kế child-first, cần quyết định thứ tự tìm resource và cách hợp nhất nhiều resource cùng tên.

`ServiceLoader` thường dùng thread context class loader khi gọi `ServiceLoader.load(ServiceType.class)` mà không truyền loader cụ thể. Có thể chỉ định loader tường minh:

```java
ServiceLoader<Codec> codecs = ServiceLoader.load(
        Codec.class,
        pluginClassLoader
);
```

Đảm bảo `Codec.class` là API dùng chung mà plugin provider có thể nhìn thấy. Nếu host và plugin có hai bản `Codec` do hai loader khác nhau định nghĩa, provider có thể không tương thích với kiểu mà host yêu cầu.

## 11. Vòng đời và unload class loader

Class thường được unload khi defining class loader có thể được thu gom và không còn class/object/reference nào giữ nó sống theo các quy tắc runtime. JVM không cung cấp thao tác đơn giản để “unload một class” trong khi loader và các tham chiếu liên quan vẫn còn sống.

Các nguồn tham chiếu thường giữ class loader ngoài ý muốn:

- Thread còn chạy với context class loader trỏ đến plugin loader.
- `ThreadLocal` trên thread dùng object hoặc class của plugin.
- Static cache trong class do loader cha định nghĩa giữ object của plugin.
- Listener, callback, timer hoặc executor chưa được hủy.
- JNI global reference hoặc thư viện native giữ object/class.
- Thread pool hoặc framework giữ class, method handle hay proxy của plugin.

Khi undeploy plugin, cần dừng thread do plugin sở hữu, hủy task, xóa listener, dọn ThreadLocal và cache, đóng loader nếu API hỗ trợ, rồi giải phóng các tham chiếu từ host. `URLClassLoader.close()` đóng các JAR/file resource mà loader quản lý; nó không cưỡng bức unload class ngay lập tức. Unloading vẫn phụ thuộc khả năng thu gom class loader và thời điểm GC phù hợp.

Class loader leak có thể biểu hiện bằng số class đã nạp hoặc Metaspace tăng sau nhiều lần deploy/undeploy. Hãy kết hợp class-loader statistics, heap dump và đường tham chiếu để tìm đối tượng giữ loader sống.

## 12. Công cụ quan sát delegation và class loading

### 12.1. In defining loader của một class

```java
static void printLoader(Class<?> type) {
    ClassLoader loader = type.getClassLoader();
    System.out.println(type.getName() + " -> " + loader);

    for (ClassLoader current = loader;
         current != null;
         current = current.getParent()) {
        System.out.println("  parent chain: " + current);
    }
    System.out.println("  parent chain: bootstrap");
}
```

Vòng lặp in chuỗi parent đến khi `null`, đại diện bootstrap trong API. Lưu ý loader của class nền tảng thường là `null`, nên không thể gọi `getParent()` trên chính bootstrap loader.

### 12.2. Bật class-loading log

Trên HotSpot JDK 9 trở lên:

```bash
java -Xlog:class+load=info -jar service.jar
```

Để xem thêm class unloading:

```bash
java -Xlog:class+load=info,class+unload=info -jar service.jar
```

Trên JDK cũ hơn, có thể dùng:

```bash
java -verbose:class -jar service.jar
```

Log có thể cho biết class nào được nạp và nguồn nạp mà JVM báo cáo. Cú pháp và độ chi tiết tùy phiên bản; log class loading có thể rất lớn nên chỉ bật trong phạm vi cần thiết.

### 12.3. Dùng `jcmd`

Với HotSpot, kiểm tra lệnh mà tiến trình hỗ trợ:

```bash
jcmd <pid> help
```

Một số bản JDK hỗ trợ các lệnh thống kê class loader như:

```bash
jcmd <pid> VM.classloaders
jcmd <pid> VM.classloader_stats
```

Tên lệnh và mức chi tiết thay đổi theo phiên bản. Hãy dùng `jcmd <pid> help` để xác nhận lệnh trên runtime đang chạy. Thống kê giúp quan sát cây loader, số class hoặc metadata liên quan; heap dump có thể cần thiết để tìm tham chiếu giữ loader.

### 12.4. JFR và heap dump

Java Flight Recorder có thể cung cấp sự kiện class loading, class definition, class unloading hoặc stack trace liên quan tùy cấu hình và phiên bản JDK. JFR hữu ích để theo dõi thời điểm nạp class và luồng thực hiện thao tác.

Heap dump hữu ích khi nghi ngờ class loader không được thu gom. Trong công cụ phân tích heap, tìm instance của custom loader, xem retained set và đường tham chiếu từ GC root. Đặc biệt kiểm tra thread, `ThreadLocal`, static cache và executor.

## 13. Bài thực hành: so sánh parent-first và child-first

Mục tiêu là quan sát cùng một binary name có thể được phân giải từ nguồn khác nhau tùy chính sách loader.

### Bước 1: Chuẩn bị hai phiên bản class

Tạo hai thư mục chứa class cùng tên `demo.version.VersionInfo`, nhưng nội dung khác nhau:

```java
package demo.version;

public class VersionInfo {
    public String value() {
        return "parent-version";
    }
}
```

```java
package demo.version;

public class VersionInfo {
    public String value() {
        return "plugin-version";
    }
}
```

Biên dịch hai bản vào hai thư mục riêng. Đưa bản parent vào classpath ứng dụng và bản plugin vào thư mục mà custom loader có thể tìm.

### Bước 2: Dùng loader chỉ override `findClass()`

Kế thừa `ClassLoader` với parent là system loader, override `findClass()` để đọc bản plugin. Gọi `loadClass("demo.version.VersionInfo")`.

Kết quả dự kiến: parent-first tìm thấy class trên application classpath trước; `findClass()` của loader con không được gọi cho tên này. Giá trị trả về là `parent-version`.

### Bước 3: Thử child-first có chọn lọc

Tạo loader riêng thử tìm class trong package `demo.version` trước, nhưng vẫn ủy quyền các package nền tảng và API host dùng chung. Gọi cùng tên class qua loader mới.

Kết quả dự kiến: loader con định nghĩa bản plugin và trả về `plugin-version`. Khi so sánh `Class` của hai loader, `typeFromParent == typeFromPlugin` là `false` dù `getName()` giống nhau.

### Bước 4: Quan sát lỗi kiểu

Tạo một API interface dùng chung do parent định nghĩa, sau đó để plugin trả về một object có interface cùng tên nhưng bị định nghĩa lại trong child loader. Thử cast object đó sang API của parent.

Kết quả có thể là `ClassCastException`. Sửa thiết kế bằng cách đặt API trao đổi ở loader cha chung, còn implementation riêng của plugin nằm trong child loader.

### Bước 5: Quan sát class loader lifecycle

Tạo và giải phóng plugin loader nhiều lần. Sau khi đóng tài nguyên và xóa mọi tham chiếu, quan sát class unloading bằng log/JFR. Nếu loader vẫn còn được giữ, dùng heap dump để tìm đường tham chiếu từ GC root.

Không kỳ vọng class unload xảy ra ngay sau khi gọi `close()` hoặc gán biến loader thành `null`; GC và class unloading không được bảo đảm xảy ra tức thời.

## 14. Quy trình chọn chính sách loader

Trước khi viết custom class loader, hãy trả lời các câu hỏi:

1. **Có thật sự cần cách ly dependency không?** Nếu chỉ cần nạp class từ JAR bổ sung, parent-first với `URLClassLoader` hoặc loader chuẩn có thể đủ.
2. **API nào phải chia sẻ?** Đưa interface, DTO và contract host-plugin vào loader cha chung.
3. **Package nào được child-first?** Chỉ định rõ allowlist package riêng của plugin; mặc định parent-first cho phần còn lại.
4. **Resource được tìm theo chính sách nào?** Kiểm tra `META-INF/services`, file cấu hình, logging provider và resource cùng tên.
5. **Ai sở hữu loader và tài nguyên?** Xác định ai đóng URL/JAR resource, dừng thread, hủy task và giải phóng tham chiếu.
6. **Có cần module isolation không?** Nếu dùng JPMS, xem xét `ModuleLayer` thay vì chỉ dựa vào class loader.
7. **Đã kiểm tra tải đồng thời và unload chưa?** Thử nạp song song, undeploy nhiều lần và đo class count/Metaspace.

## 15. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| JVMS bắt buộc mọi class loader phải parent-first. | Parent delegation là chính sách mặc định/phổ biến; custom loader có thể chọn chính sách khác. |
| Override `findClass()` làm loader trở thành child-first. | Không. `loadClass()` mặc định vẫn hỏi parent trước rồi mới gọi `findClass()`. |
| Loader đã yêu cầu class cũng là loader định nghĩa class. | Không nhất thiết; parent có thể định nghĩa và trả class cho child. |
| Hai class cùng tên luôn tương thích. | Class identity còn phụ thuộc defining loader. |
| Child-first nên áp dụng cho tất cả package để cách ly triệt để. | API host-plugin và class nền tảng cần được chia sẻ; child-first toàn bộ dễ gây lỗi kiểu và linkage. |
| `resolveClass()` chạy static initializer. | Resolution/linking khác initialization; static initializer chạy khi có active use phù hợp. |
| Đóng `URLClassLoader` sẽ unload toàn bộ class ngay. | `close()` đóng resource; unloading phụ thuộc loader không còn reachable và GC. |
| Class loader chỉ tìm file `.class`. | Loader còn tham gia tìm resource; resource lookup có thể có chính sách khác class lookup. |
| Classpath chứa JAR thì mọi loader đều thấy JAR đó. | Visibility phụ thuộc loader, parent chain, module layer và chính sách tìm class. |
| Child-first tự động giải quyết xung đột dependency. | Nó có thể cách ly một số thư viện nhưng cũng tạo duplicate API, service và linkage conflict. |

## 16. Tự kiểm tra

**Tình huống 1:** Một custom loader chỉ override `findClass()` để đọc class từ thư mục plugin. Khi gọi `loadClass()`, parent vẫn có class cùng tên. Bản nào được dùng?

**Gợi ý:** Bản parent được dùng vì `loadClass()` mặc định hỏi parent trước khi gọi `findClass()`.

**Tình huống 2:** Loader con yêu cầu `com.example.api.Plugin`, parent tìm thấy và trả về class. Loader nào là defining loader?

**Gợi ý:** Parent là defining loader; loader con có thể là initiating loader.

**Tình huống 3:** Hai plugin loader cùng định nghĩa `com.example.api.Message`. Vì sao host không cast object plugin A sang kiểu `Message` mà host đã nạp?

**Gợi ý:** Hai class có cùng binary name nhưng defining loader khác nhau, nên là hai kiểu runtime khác nhau.

**Tình huống 4:** Vì sao child-first cần ngoại lệ cho package API dùng chung?

**Gợi ý:** Host và plugin cần cùng một class identity cho interface/DTO trao đổi; nếu nạp trùng, có thể gặp `ClassCastException` hoặc lỗi linkage.

**Tình huống 5:** Gọi `URLClassLoader.close()` rồi mà class của plugin vẫn xuất hiện trong heap dump. Có nhất thiết là lỗi của `close()` không?

**Gợi ý:** Không. `close()` đóng resource; class unloading cần loader không còn reachable và GC có thể thu gom nó.

**Tình huống 6:** Plugin loader nạp được provider class nhưng `ServiceLoader` không tìm thấy provider. Cần kiểm tra gì?

**Gợi ý:** Kiểm tra resource `META-INF/services`, TCCL/loader truyền vào `ServiceLoader.load`, chính sách `getResources()` và class identity của service interface.

## Kết luận

Parent delegation giúp các class nền tảng và API dùng chung được nạp nhất quán: loader kiểm tra class đã nạp, hỏi parent/bootstrap trước rồi mới tự tìm. Khi cần cách ly dependency, custom loader có thể chọn child-first hoặc delegation theo package, nhưng phải giữ đúng class identity cho API chia sẻ, xử lý resource, đồng bộ hóa và vòng đời loader. Hiểu rõ `loadClass`, `findClass`, `defineClass`, defining loader và initiating loader giúp bạn thiết kế plugin system có kiểm soát, đồng thời chẩn đoán được các lỗi kiểu và linkage khi nhiều loader cùng tham gia một ứng dụng.
