# Phạm vi class loader và khả năng truy cập lớp hỗ trợ

## 1. Vì sao Java agent phải hiểu class loader?

Java agent có thể biến đổi bytecode của class khi JVM định nghĩa class. Bytecode sau biến đổi có thể gọi thêm method hoặc tham chiếu tới một lớp hỗ trợ do agent cung cấp. Khi đó, câu hỏi quan trọng là: **class loader nào sẽ tìm và định nghĩa lớp hỗ trợ đó?**

Agent tự tải được một class không có nghĩa mọi class trong ứng dụng cũng nhìn thấy class đó. Mỗi class loader có phạm vi tìm kiếm và namespace riêng. Nếu class mục tiêu không thể nhìn thấy helper class mà bytecode mới tham chiếu, ứng dụng có thể gặp `NoClassDefFoundError`, `ClassNotFoundException` hoặc lỗi liên kết khác.

Bài thuộc chương **Java agent** của module `JAVA_VERSION_JAVA5`. Nội dung tập trung vào class loader delegation, class identity, khả năng nhìn thấy helper class, context class loader và ranh giới module trên JDK hiện đại. Đây là kiến thức vẫn cần khi viết agent, plugin, framework và ứng dụng container. Ví dụ cú pháp Java giữ tương thích Java 5; API được bổ sung sau Java 5 được ghi rõ mốc phiên bản.

## 2. Class loader định nghĩa class như thế nào?

Class loader chịu trách nhiệm tìm bytecode và yêu cầu JVM định nghĩa class. Mỗi class runtime được nhận diện không chỉ bằng tên nhị phân mà còn bởi **defining class loader**.

Có thể hình dung:

```mermaid
flowchart TD
    A["JVM"] --> B["Bootstrap loader"]
    A --> C["Platform loader (JDK 9+)"]
    A --> D["Application/System loader"]
    D --> E["Loader của plugin A"]
    D --> F["Loader của plugin B"]
    E --> G["Class của plugin A"]
    F --> H["Class của plugin B"]
```

Sơ đồ minh họa các vai trò thường gặp trên JDK hiện đại. Class loader tùy chỉnh có thể tạo thêm nhiều nhánh và có thể áp dụng quy tắc tìm kiếm riêng.

### 2.1. Ba vai trò loader thường gặp trên JDK hiện đại

- **Bootstrap loader:** nạp các class nền tảng cốt lõi của JVM. Khi gọi `Class.getClassLoader()` với class do bootstrap loader định nghĩa, kết quả thường là `null`.
- **Platform class loader:** từ Java 9, nạp các class nền tảng thuộc platform modules.
- **Application/System class loader:** thường nạp class ứng dụng từ class path hoặc module path theo cấu hình runtime.

API `ClassLoader.getPlatformClassLoader()` cũng được bổ sung từ Java 9. Trên Java 5, không có platform loader API này; mã tương thích Java 5 chỉ nên dựa vào các API class loader đã có ở baseline đó.

Từ Java 9, không nên dựa vào mô hình Extension ClassLoader cũ. Extension mechanism đã bị loại bỏ cùng với cơ chế extension directory. Khi cần class loader nền tảng trên JDK mới, dùng API platform class loader hoặc các API module phù hợp.

### 2.2. Class loader tùy chỉnh

Ứng dụng có thể tạo class loader riêng để tải plugin, script engine, framework hoặc module triển khai độc lập.

Một class loader tùy chỉnh thường kế thừa `ClassLoader` hoặc `URLClassLoader`. Nó có thể dùng parent delegation, child-first hoặc một chính sách chọn lọc theo package.

Ví dụ tạo loader từ thư mục JAR:

```java
URL[] urls = new URL[] {
        new File("/opt/plugins/reporting.jar").toURI().toURL()
};

URLClassLoader pluginLoader = new URLClassLoader(
        urls,
        ClassLoader.getSystemClassLoader()
);
```

`URLClassLoader` vẫn là API chuẩn có thể dùng cho plugin isolation. Khi quản lý plugin, phải có quy trình đóng loader, ngừng thread và xóa tham chiếu để class có thể được unload. Phương thức `URLClassLoader.close()` có từ Java 7; mã tương thích Java 5 cần quản lý tài nguyên theo khả năng của runtime cũ.

## 3. Parent delegation và thứ tự tìm class

Mặc định, `ClassLoader.loadClass(String)` thường áp dụng parent delegation:

1. Kiểm tra class đã được loader này nạp trước đó chưa.
2. Nếu chưa, hỏi parent loader.
3. Nếu parent không tìm thấy, loader hiện tại thử `findClass`.
4. Nếu tìm thấy bytecode, loader định nghĩa class bằng `defineClass`.

Quy tắc này giúp class nền tảng được chia sẻ nhất quán và hạn chế ứng dụng tự định nghĩa lại các class lõi.

### 3.1. Parent-first

Với parent-first, loader ưu tiên tìm class ở parent. Đây là hành vi mặc định của `ClassLoader` và thường phù hợp cho ứng dụng thông thường.

Ưu điểm:

- Các thư viện dùng chung có thể được chia sẻ.
- Class nền tảng không dễ bị che khuất bởi bản sao trong plugin.
- Giảm nguy cơ cùng một API bị định nghĩa nhiều lần trong các loader khác nhau.

### 3.2. Child-first

Một số plugin container dùng child-first cho một số package để cô lập phiên bản thư viện. Loader tìm trong vùng của nó trước, rồi mới hỏi parent.

Child-first có thể hữu ích khi plugin cần phiên bản dependency riêng, nhưng phải kiểm soát package dùng chung. Nếu API giao tiếp giữa host và plugin bị tải riêng ở hai loader, object truyền qua ranh giới có thể không tương thích kiểu.

Không nên triển khai child-first cho toàn bộ package mà không có quy tắc bảo vệ class lõi, API chia sẻ và package nền tảng.

### 3.3. Không giả định mọi loader đều parent-first

Framework có thể thay đổi delegation theo package hoặc theo loại tài nguyên. Khi debug, hãy kiểm tra class loader thực tế qua `Class.getClassLoader()` và tài liệu container. Không chỉ nhìn class path rồi kết luận class nào sẽ được nạp.

## 4. Class identity: tên giống nhau chưa chắc là cùng kiểu

Hai class có cùng binary name nhưng được định nghĩa bởi hai class loader khác nhau là hai class runtime khác nhau.

Ví dụ khái niệm:

```text
com.example.api.Message + PluginLoaderA
com.example.api.Message + PluginLoaderB
=> hai kiểu runtime khác nhau
```

Điều này ảnh hưởng đến:

- Ép kiểu và phép kiểm tra `instanceof`.
- So sánh `Class` object.
- Truyền object giữa host và plugin.
- Serialization/deserialization.
- Quyền truy cập package-private.
- Kiểm tra chữ ký method và linkage.

### 4.1. Vì sao có ClassCastException dù tên class giống nhau?

Nếu host tạo object bằng bản `Message` của loader A rồi plugin cố ép sang bản `Message` của loader B, JVM có thể ném `ClassCastException`. Hai class cùng tên nhưng không cùng identity.

Khi thiết kế plugin API, đặt interface và DTO dùng chung ở loader cha mà cả host lẫn plugin đều nhìn thấy. Chỉ để implementation riêng của plugin trong loader con.

### 4.2. Runtime package gắn với defining loader

Hai class cùng package name nhưng được định nghĩa bởi loader khác nhau không tự động thuộc cùng runtime package. Vì vậy, package-private access không được cấp chỉ vì hai class có cùng chuỗi package.

Đây là lý do không nên chia class nội bộ package-private qua nhiều plugin loader rồi kỳ vọng chúng truy cập được nhau.

## 5. Class mục tiêu nhìn thấy helper class khi nào?

Giả sử agent biến đổi `com.example.OrderService` và chèn lời gọi:

```java
AgentBridge.record("order-created");
```

Khi JVM liên kết class đã biến đổi, loader định nghĩa `OrderService` phải tìm được `AgentBridge` theo quy tắc delegation của nó.

Nếu `AgentBridge` chỉ được agent loader nhìn thấy, class mục tiêu có thể không phân giải được tên đó. Việc agent gọi được `AgentBridge` trong code của chính agent không chứng minh loader của `OrderService` cũng truy cập được.

### 5.1. Quy tắc thiết kế helper

Một helper được bytecode ứng dụng gọi nên:

- Có visibility phù hợp, thường là public.
- Được nạp bởi loader mà class mục tiêu có thể nhìn thấy.
- Chỉ phụ thuộc vào các class có visibility tương ứng.
- Có API nhỏ và ổn định.
- Tránh tham chiếu ngược tới implementation chỉ có trong agent loader.
- Không nằm trong package dành riêng của JDK như `java.*`.

Nếu helper dùng một thư viện phụ thuộc, các dependency đó cũng phải nhìn thấy được từ loader của class mục tiêu. Chỉ thêm một JAR helper nhưng quên dependency có thể chuyển lỗi từ helper class sang một dependency khác.

### 5.2. Tránh tham chiếu helper nếu không cần

Nếu chỉ cần đo thời gian, tăng counter hoặc ghi sự kiện đơn giản, cân nhắc chèn logic bytecode trực tiếp hoặc dùng một bridge API cực nhỏ.

Không đưa cả thư viện agent lớn vào bootstrap loader chỉ để một class nghiệp vụ gọi một method. Phạm vi càng rộng thì nguy cơ xung đột namespace và ảnh hưởng toàn JVM càng cao.

## 6. Bootstrap class loader và helper dùng chung

Class do bootstrap loader định nghĩa không nhìn thấy class chỉ có trong application class path. Nếu transformer tác động tới class nền tảng hoặc một class loader rất sớm, helper nằm trong application loader thường không đủ.

Từ Java 6, Instrumentation bổ sung `appendToBootstrapClassLoaderSearch(JarFile)` để thêm JAR helper vào search path của bootstrap loader.

Ví dụ API Java 6+:

```java
JarFile helperJar = new JarFile(
        "/opt/agent/agent-bootstrap-bridge.jar"
);

instrumentation.appendToBootstrapClassLoaderSearch(helperJar);
```

JAR này nên chỉ chứa bridge class nhỏ, ít dependency và được thiết kế để bootstrap loader có thể nạp. Không đặt class của ứng dụng hoặc thư viện lớn vào bootstrap search path.

### 6.1. Vì sao bootstrap helper cần tối giản?

Bootstrap loader không thể tự nhìn thấy dependency chỉ nằm trong application class path. Nếu bridge class tham chiếu một thư viện chỉ có ở loader ứng dụng, việc liên kết bridge có thể thất bại.

Thiết kế bridge nên ưu tiên:

- Các kiểu primitive và kiểu nền tảng.
- Một số interface nhỏ, ổn định.
- Không phụ thuộc framework, logging implementation hoặc dependency container.
- Tránh giữ object ứng dụng hoặc class loader lâu dài.
- Có namespace riêng, không dùng package `java.*`.

### 6.2. Rủi ro khi thêm helper vào bootstrap

Class được bootstrap loader định nghĩa có phạm vi toàn JVM. Nếu hai agent cùng đưa các class trùng tên vào bootstrap search path, xung đột class identity hoặc thứ tự tìm kiếm có thể gây hành vi khó dự đoán.

Chỉ dùng cách này khi thật sự cần class mục tiêu do bootstrap loader định nghĩa gọi helper. Đặt tên package duy nhất cho bridge và kiểm tra tương thích giữa các agent.

## 7. System class loader search path

Từ Java 6, Instrumentation có `appendToSystemClassLoaderSearch(JarFile)` để thêm JAR vào search path của system class loader.

Ví dụ:

```java
JarFile helperJar = new JarFile(
        "/opt/agent/agent-system-bridge.jar"
);

instrumentation.appendToSystemClassLoaderSearch(helperJar);
```

Cách này phù hợp khi class mục tiêu được nạp bởi system/application loader hoặc loader con có delegation tới system loader.

Nó không bảo đảm mọi custom loader đều nhìn thấy helper. Một plugin loader child-first có thể tự tìm class cùng tên trước hoặc không hỏi system loader theo cách dự kiến.

### 7.1. So sánh bootstrap và system search

| Tiêu chí | Bootstrap search | System search |
| --- | --- | --- |
| API | `appendToBootstrapClassLoaderSearch` | `appendToSystemClassLoaderSearch` |
| Mốc phiên bản | Java 6 | Java 6 |
| Phạm vi | Bootstrap loader | System/application loader |
| Tầm ảnh hưởng | Rộng, có thể tác động mọi loader qua delegation | Hẹp hơn, phụ thuộc delegation |
| Rủi ro | Namespace toàn JVM và dependency hạn chế | Custom loader có thể không nhìn thấy |
| Khi dùng | Class nền tảng cần gọi bridge | Class ứng dụng dùng bridge chung |

Không dùng hai API này để sửa một class đã được định nghĩa. Chúng bổ sung JAR vào search path cho việc tìm class về sau; chúng không thay đổi defining loader của class hiện có.

## 8. Transformer nhận class loader nào?

Phương thức `ClassFileTransformer.transform` nhận tham số `loader`. Đây là loader đang định nghĩa class được xử lý.

- Nếu `loader` khác null, class đang được định nghĩa bởi loader đó.
- Nếu `loader` là null, class đang được định nghĩa bởi bootstrap loader.
- `className` dùng internal name với dấu slash.
- `classBeingRedefined` khác null khi xử lý class đã được nạp trong thao tác redefine/retransform; khi load lần đầu, giá trị thường null.

Ví dụ lọc class mục tiêu và ghi nhận loader:

```java
public byte[] transform(
        ClassLoader loader,
        String className,
        Class<?> classBeingRedefined,
        ProtectionDomain protectionDomain,
        byte[] classfileBuffer)
        throws IllegalClassFormatException {

    if ("com/example/OrderService".equals(className)) {
        System.out.println(
                "loader=" + loader
                + ", redefining=" + (classBeingRedefined != null)
        );
    }

    return null;
}
```

Không giữ tham chiếu tới mọi loader trong collection toàn cục để debug. Một tham chiếu mạnh từ agent có thể ngăn loader cũ được thu hồi sau redeploy.

### 8.1. Tránh nạp lại class đang được transform

Trong callback transform, không gọi `Class.forName(className)` để lấy class đang được định nghĩa. Class chưa được định nghĩa hoàn chỉnh; yêu cầu nạp lại có thể gây đệ quy, deadlock hoặc lỗi linkage.

Dùng tham số `className`, `loader` và bytecode đầu vào để ra quyết định. Nếu cần kiểm tra helper visibility, làm trong bước khởi tạo agent hoặc kiểm tra loader theo cách không kích hoạt việc nạp chính class đang transform.

## 9. Kiểm tra class visibility bằng API

`Class.forName(String, boolean, ClassLoader)` cho phép chỉ định loader và lựa chọn có khởi tạo class hay không.

Ví dụ kiểm tra một helper class có thể được loader mục tiêu nhìn thấy:

```java
public static boolean canLoad(
        String className,
        ClassLoader targetLoader) {

    try {
        Class.forName(className, false, targetLoader);
        return true;
    } catch (ClassNotFoundException e) {
        return false;
    } catch (LinkageError e) {
        return false;
    }
}
```

Tham số false yêu cầu không khởi tạo class. Tuy vậy, việc tìm class vẫn có thể kích hoạt class loading và liên kết dependency. Chỉ chạy kiểm tra này trong giai đoạn an toàn, không tùy tiện gọi trong transform callback.

Khi `targetLoader` là null, lời gọi dùng bootstrap loader. Vì thế helper chỉ có ở application loader sẽ không được tìm thấy theo cách này.

### 9.1. Phân biệt load, link và initialize

Các giai đoạn thường được mô tả:

1. **Loading:** tìm bytecode và tạo biểu diễn Class.
2. **Linking:** verify, prepare và resolve các tham chiếu theo nhu cầu của JVM.
3. **Initialization:** chạy static initializer và gán giá trị khởi tạo static theo quy tắc Java.

`Class.forName(name, false, loader)` tránh yêu cầu initialization ngay tại lời gọi, trong khi `Class.forName(name)` có semantics khởi tạo class. Tránh khởi tạo class tùy tiện trong agent vì static initializer có thể chạy code ứng dụng hoặc tạo side effect.

### 9.2. Class.forName và context loader khác nhau

`Class.forName(name, false, loader)` dùng loader được truyền trực tiếp. Nó không tự dùng thread context class loader.

`Thread.currentThread().getContextClassLoader()` là một cơ chế riêng, thường được thư viện dùng để tìm provider, plugin hoặc resource theo context của thread.

Không tráo hai khái niệm này khi điều tra lỗi visibility.

## 10. Thread context class loader

Thread context class loader (TCCL) cho phép code thư viện tìm class hoặc resource theo ngữ cảnh của thread gọi nó. Nó thường được dùng trong SPI, plugin discovery và framework.

Đọc TCCL:

```java
ClassLoader contextLoader =
        Thread.currentThread().getContextClassLoader();
```

`ServiceLoader` được bổ sung từ Java 6; overload `ServiceLoader.load(Class)` dùng context class loader theo hợp đồng của API. TCCL hữu ích khi thư viện nằm ở loader cha nhưng cần tìm implementation trong loader ứng dụng hoặc plugin.

### 10.1. Đặt và khôi phục TCCL

Nếu cần tạm thời đặt context loader, luôn khôi phục giá trị cũ trong finally:

```java
Thread thread = Thread.currentThread();
ClassLoader previous = thread.getContextClassLoader();

try {
    thread.setContextClassLoader(pluginLoader);

    // Gọi thư viện cần tìm provider trong pluginLoader.
} finally {
    thread.setContextClassLoader(previous);
}
```

Không để TCCL của thread pool trỏ tới plugin loader sau khi tác vụ kết thúc. Thread sống lâu có thể giữ loader cũ và ngăn class unloading.

### 10.2. TCCL không thay thế bytecode visibility

Đặt TCCL không làm cho mọi symbolic reference trong bytecode tự động nhìn thấy class mới. JVM phân giải class reference theo defining loader và quy tắc delegation; TCCL chỉ được dùng bởi code chủ động hỏi nó.

Nếu bytecode đã biến đổi gọi trực tiếp `AgentBridge.record()`, helper vẫn phải được nhìn thấy bởi loader định nghĩa class mục tiêu.

## 11. Resource lookup và class lookup

Class loader cũng cung cấp API tìm resource:

- `getResource(String)` trả về một URL resource theo quy tắc loader.
- `getResources(String)` có thể trả nhiều resource cùng tên.
- `Class.getResource(String)` tìm resource tương đối hoặc tuyệt đối theo package/class.
- `ClassLoader.getSystemResource(String)` tìm qua system loader.

Resource lookup và class lookup có thể theo delegation khác nhau tùy implementation. Một JAR có thể được tìm thấy như resource nhưng class tương ứng vẫn không load được do bytecode, dependency hoặc module access.

### 11.1. Resource trùng tên trong plugin

Nếu nhiều plugin có resource cùng tên như `META-INF/services/...`, kết quả có thể phụ thuộc loader và API được dùng. Khi cần tất cả provider, dùng API được thiết kế để liệt kê nhiều resource thay vì chỉ lấy kết quả đầu tiên.

Không giả định resource được tìm thấy nghĩa là class provider đã có thể instantiate thành công.

## 12. Java 9+ module access là lớp kiểm soát bổ sung

Từ Java 9, module system bổ sung ranh giới truy cập bên cạnh class loader. Một class có thể được tìm thấy bởi loader nhưng code trong module khác vẫn không được phép truy cập package của nó.

Cần phân biệt:

- **Class loader visibility:** loader có thể tìm và định nghĩa class không?
- **Module readability:** module của code gọi có đọc module chứa class đó không?
- **Package export:** package có được export cho module gọi không?
- **Package open:** package có được mở cho reflective access sâu không?

Một package public trong module không tự động có nghĩa mọi module đều được truy cập. `exports` phục vụ truy cập thông thường tới public type; `opens` phục vụ reflective access theo chính sách module.

### 12.1. Agent và module

Trên JDK 9+, transformer overload nhận thêm đối tượng `Module` để biết module của class đang được biến đổi. Instrumentation cũng có `redefineModule` để bổ sung quan hệ reads, exports, opens, uses hoặc provides theo capability API.

Đây là API Java 9+, không có trong Java 5. Chỉ thêm quyền tối thiểu cần thiết cho module cụ thể; không mở toàn bộ package hoặc module JDK một cách rộng rãi.

### 12.2. Module access không sửa được class loader identity

Thêm read edge hoặc export không biến hai class cùng tên từ hai loader thành một class. Module system và class loader identity giải quyết hai vấn đề khác nhau.

Nếu gặp ClassCastException do hai defining loader, thêm `opens` không khắc phục được. Phải sửa cách chia sẻ API hoặc cách nạp class.

### 12.3. Kiểm tra lỗi reflective access

Trên JDK mới, reflective access sâu vào package không mở có thể thất bại dù class đã load thành công. Chẩn đoán bằng cách xem module, package và access mode; chỉ dùng `--add-opens` hoặc Instrumentation module adjustment khi có lý do rõ ràng và kiểm soát được.

Không phụ thuộc truy cập JDK internals bằng reflection như một thiết kế mặc định. Ưu tiên API công khai.

## 13. Phân biệt lỗi class loading và lỗi truy cập

| Lỗi | Nguyên nhân thường gặp | Hướng kiểm tra |
| --- | --- | --- |
| `ClassNotFoundException` | API tìm class theo tên không tìm thấy | Kiểm tra loader, class path và delegation |
| `NoClassDefFoundError` | Class cần cho linkage không có hoặc khởi tạo class trước đó thất bại | Kiểm tra dependency và lỗi khởi tạo ban đầu |
| `ClassCastException` | Hai class cùng tên nhưng defining loader khác nhau | So sánh `getClassLoader()` ở hai Class object |
| `LinkageError` | Xung đột định nghĩa, chữ ký hoặc ràng buộc loader | Kiểm tra duplicate class và loader constraints |
| `IllegalAccessError` | Truy cập type/member không hợp lệ ở runtime | Kiểm tra visibility, runtime package và module exports |
| `InaccessibleObjectException` | Reflective access bị module encapsulation chặn trên JDK mới | Kiểm tra opens và API thay thế |
| `UnsupportedClassVersionError` | Bytecode mới hơn runtime có thể hiểu | Kiểm tra class-file version và JDK mục tiêu |

`ClassNotFoundException` thường xuất hiện từ thao tác tìm class tường minh. `NoClassDefFoundError` là lỗi linkage khi JVM cần class trong quá trình chạy hoặc class initialization. Cần đọc cả nguyên nhân gốc và log trước đó, không chỉ nhìn exception cuối.

## 14. Quản lý vòng đời plugin loader

Class loader tùy chỉnh thường được dùng để cô lập plugin. Khi dỡ plugin, chỉ gọi một phương thức close là chưa đủ; phải giải phóng các tham chiếu giữ loader.

Quy trình shutdown thường gồm:

1. Ngừng nhận công việc mới cho plugin.
2. Hủy hoặc chờ task đang chạy.
3. Dừng thread do plugin tạo.
4. Gỡ listener, callback và MBean đã đăng ký.
5. Xóa ThreadLocal liên quan.
6. Xóa cache giữ Class, Method, proxy hoặc object của plugin.
7. Khôi phục TCCL của thread pool.
8. Đóng URLClassLoader nếu runtime hỗ trợ.
9. Xóa mọi tham chiếu mạnh tới loader và object plugin.
10. Quan sát class unloading qua metric hoặc công cụ runtime.

Class unloading phụ thuộc GC và điều kiện reachability; không có API chuẩn để yêu cầu unload một class riêng lẻ theo tên.

### 14.1. Tránh giữ loader trong cache agent

Agent thường có cache theo class hoặc loader để tránh biến đổi lặp. Cache này có thể vô tình giữ class loader sau redeploy.

Nếu cần gắn metadata với Class hoặc loader, cân nhắc cấu trúc tham chiếu yếu phù hợp và có quy trình dọn dẹp. Không lưu `ClassLoader` làm key trong map toàn cục không giới hạn nếu loader có vòng đời ngắn.

### 14.2. Không dựa vào System.gc()

`System.gc()` chỉ là yêu cầu gợi ý cho JVM. Nó không giải phóng class loader còn được tham chiếu mạnh và không đảm bảo class unloading xảy ra ngay.

Sửa đường tham chiếu giữ loader, sau đó theo dõi xu hướng unload qua MXBean hoặc công cụ runtime.

## 15. Hỗ trợ class helper trong các kiểu loader khác nhau

Bảng sau giúp chọn chiến lược theo loader của class mục tiêu:

| Class mục tiêu được định nghĩa bởi | Vấn đề visibility | Hướng xử lý |
| --- | --- | --- |
| Bootstrap loader | Không thấy helper chỉ có ở application loader | Cân nhắc bootstrap bridge tối giản từ Java 6+ |
| System/application loader | Có thể thấy helper trong system search path | Cân nhắc `appendToSystemClassLoaderSearch` từ Java 6+ |
| Child-first plugin loader | Có thể không hỏi system loader hoặc ưu tiên bản riêng | Đưa API chia sẻ vào parent chung hoặc dùng cơ chế plugin chính thức |
| Custom loader cô lập | Không có bảo đảm thấy class ngoài phạm vi loader | Dùng extension point của loader hoặc tránh symbolic reference tới helper |
| Named module | Loader có thể thấy class nhưng module access vẫn bị chặn | Kiểm tra reads/exports/opens trên JDK 9+ |

Không có một cách thêm JAR nào giải quyết mọi loader. Trước khi chọn bootstrap/system search, hãy xác định class mục tiêu được định nghĩa bởi loader nào và dependency của helper được nhìn thấy từ đâu.

## 16. Các lỗi thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Nghĩ agent loader nhìn thấy helper thì app loader cũng nhìn thấy | Class mục tiêu lỗi linkage | Kiểm tra defining loader của class mục tiêu |
| Chỉ so sánh tên class | ClassCastException giữa hai loader | So sánh cả Class object và loader |
| Đặt helper trong package `java.*` | Vi phạm namespace dành cho platform | Dùng package riêng của agent |
| Đưa toàn bộ thư viện agent vào bootstrap | Xung đột namespace và dependency | Chỉ đưa bridge tối giản |
| Nghĩ system search path bao phủ child-first loader | Plugin vẫn không thấy helper | Kiểm tra delegation hoặc dùng parent chung |
| Nhầm TCCL với defining loader | Class reference vẫn không resolve | Phân biệt TCCL với bytecode linkage |
| Gọi Class.forName trong transform | Đệ quy loading hoặc deadlock | Dùng metadata callback và kiểm tra ngoài transform |
| Chỉ đóng URLClassLoader khi unload plugin | Thread/cache/listener vẫn giữ loader | Thực hiện đầy đủ shutdown lifecycle |
| Coi module export là thay đổi class identity | Không sửa được ClassCastException | Phân biệt module access với loader identity |
| Dùng reflection vào JDK internals mặc định | Gặp module encapsulation và phụ thuộc implementation | Ưu tiên API công khai |
| Bỏ qua duplicate resource/service | Chọn sai provider hoặc plugin | Kiểm tra loader và liệt kê resource đúng API |
| Dùng API Java 6/9 trong mã Java 5 | Không biên dịch trên baseline cũ | Tách source set hoặc đánh dấu rõ phiên bản |

## 17. Checklist thiết kế class loader cho Java agent

- Đã xác định defining class loader của class mục tiêu chưa?
- Transformer có xử lý trường hợp loader null (bootstrap) chưa?
- Helper class có thể được target loader nhìn thấy không?
- Dependency của helper có cùng khả năng visibility không?
- Có thể tránh helper reference hoặc dùng bridge nhỏ hơn không?
- Nếu dùng bootstrap search, có thật sự cần tác động tới bootstrap class không?
- Nếu dùng system search, custom loader có delegation tới system loader không?
- Agent có tránh package `java.*` và package nền tảng không?
- Có phân biệt class name với class identity không?
- Có kiểm tra runtime package và package-private access không?
- TCCL có được khôi phục sau thao tác plugin không?
- Transform callback có tránh Class.forName cho class đang được xử lý không?
- Module reads/exports/opens có được xem xét trên JDK 9+ không?
- Plugin shutdown có dừng thread, xóa cache, listener và ThreadLocal không?
- Agent cache có thể giữ class loader ngoài vòng đời dự kiến không?
- Có theo dõi class unloading và điều tra theo xu hướng không?

## 18. Bài tập tự kiểm tra

1. Class runtime được nhận diện dựa trên những thành phần nào?
2. Vì sao hai class cùng binary name có thể không tương thích?
3. Parent delegation hoạt động theo thứ tự nào?
4. Child-first loader thường được dùng trong trường hợp nào?
5. Vì sao package-private access phụ thuộc defining loader?
6. Vì sao agent loader thấy helper không có nghĩa app loader thấy helper?
7. Transformer nhận class loader qua tham số nào?
8. Giá trị null của loader trong transform có ý nghĩa gì?
9. Khi nào nên dùng appendToBootstrapClassLoaderSearch?
10. appendToSystemClassLoaderSearch có từ Java mấy?
11. Vì sao bootstrap bridge cần ít dependency?
12. TCCL được dùng cho mục đích gì?
13. TCCL có thay đổi cách JVM resolve symbolic reference trong bytecode không?
14. Class.forName(name, false, loader) khác Class.forName(name) thế nào?
15. Vì sao không nên gọi Class.forName cho class đang được transform?
16. Module readability khác class loader visibility ở điểm nào?
17. exports và opens phục vụ hai dạng truy cập nào?
18. Vì sao thêm module opens không khắc phục ClassCastException do hai loader?
19. Những tham chiếu nào có thể giữ plugin class loader sau shutdown?
20. Vì sao System.gc không bảo đảm class unloading?

**Gợi ý đáp án:**

1. Binary name và defining class loader.
2. Vì mỗi loader có namespace riêng và tạo Class object riêng.
3. Kiểm tra đã nạp, hỏi parent, rồi loader hiện tại tìm/define class.
4. Khi plugin cần cô lập dependency hoặc phiên bản thư viện.
5. Runtime package gắn với package name và defining loader.
6. Vì mỗi loader có phạm vi tìm class riêng.
7. Tham số loader của transform.
8. Class đang được định nghĩa bởi bootstrap loader.
9. Khi class do bootstrap loader định nghĩa cần gọi bridge helper.
10. Java 6.
11. Bootstrap loader không tự thấy dependency chỉ có trong application loader.
12. Tìm provider, plugin hoặc resource theo context của thread.
13. Không; TCCL chỉ có tác dụng khi code chủ động sử dụng nó.
14. Overload ba tham số cho phép chọn loader và tránh initialize; overload một tham số có semantics initialize.
15. Có thể gây đệ quy, deadlock hoặc lỗi linkage.
16. Visibility nói loader tìm được class; readability nói module có được phép đọc module kia.
17. exports cho truy cập thông thường; opens cho reflective access sâu.
18. Vì module access không thay đổi class identity của loader.
19. Thread, ThreadLocal, static cache, listener, executor, MBean và TCCL.
20. Vì GC không xóa tham chiếu mạnh và không bảo đảm unload ngay.

## 19. Tài liệu tham khảo

- [Java SE API — ClassLoader](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ClassLoader.html): delegation, loadClass, parent, resource lookup và platform/system loader.
- [Java SE API — Class](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Class.html): class identity, getClassLoader và Class.forName.
- [Java SE API — Instrumentation](https://docs.oracle.com/en/java/javase/25/docs/api/java.instrument/java/lang/instrument/Instrumentation.html): transformer registration và bootstrap/system class loader search.
- [Java SE API — ClassFileTransformer](https://docs.oracle.com/en/java/javase/25/docs/api/java.instrument/java/lang/instrument/ClassFileTransformer.html): loader parameter và callback transform.
- [Java SE API — Thread](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Thread.html): thread context class loader.
- [Java SE API — URLClassLoader](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/net/URLClassLoader.html): loader cho URL/JAR và lifecycle close.
- [Java Platform Module System](https://openjdk.org/projects/jigsaw/spec/): module readability, exports, opens và encapsulation.
- [Java SE API — Instrumentation.redefineModule](https://docs.oracle.com/en/java/javase/25/docs/api/java.instrument/java/lang/instrument/Instrumentation.html#redefineModule(java.lang.Module,java.util.Set,java.util.Map,java.util.Map,java.util.Set,java.util.Map)): điều chỉnh quan hệ module từ JDK 9+.

**Ghi nhớ:** Class loader xác định namespace và khả năng tìm class. Bytecode do agent thêm chỉ chạy được nếu loader của class mục tiêu nhìn thấy helper cùng dependency của nó. Hãy kiểm tra defining loader, delegation, TCCL và module access riêng biệt; dùng bootstrap/system bridge có chọn lọc, giữ helper tối giản và quản lý vòng đời plugin để tránh giữ class loader ngoài ý muốn.
