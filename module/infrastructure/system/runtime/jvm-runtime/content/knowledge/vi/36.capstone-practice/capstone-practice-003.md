# Nạp hai lớp cùng tên bằng hai class loader để quan sát định danh kiểu

Trong Java, tên đầy đủ của một class chưa đủ để xác định kiểu runtime. JVM còn xét class loader đã định nghĩa class đó. Vì vậy, hai class có cùng binary name và thậm chí được tạo từ cùng một file bytecode vẫn có thể là hai kiểu khác nhau nếu được định nghĩa bởi hai class loader khác nhau.

Đặc điểm này là nền tảng của plugin isolation, application server, module reload và nhiều kiến trúc dùng class loader riêng. Nó cũng giải thích một số lỗi khó hiểu như hai object in ra cùng tên class nhưng không thể cast cho nhau, static state bị tách đôi hoặc class loader cũ không được thu hồi.

Bài học thuộc phần Thực hành tổng hợp của module RUNTIME_JVM_RUNTIME. Nội dung hướng dẫn tạo hai class loader độc lập, nạp cùng bytecode có cùng tên, quan sát class identity bằng Java reflection, giải thích parent delegation và defining loader, sau đó liên hệ với type compatibility, runtime package, static state, class unloading và lỗi vận hành thường gặp.

## Mục tiêu

Sau bài học, bạn có thể:

- Giải thích class identity phụ thuộc binary name và defining class loader.
- Phân biệt defining loader với initiating loader.
- Tạo hai class loader độc lập cùng định nghĩa một class có cùng tên.
- Quan sát kết quả qua Class.getName, Class.getClassLoader, toán tử == và isInstance.
- Giải thích vì sao hai object cùng tên class vẫn không cast được cho nhau.
- Hiểu ảnh hưởng của parent delegation và child-first loading.
- Nhận diện sự khác nhau về static state và runtime package giữa hai bản class.
- Phân tích class loader isolation trong plugin, application server và redeploy.
- Điều tra lỗi ClassCastException và class loader leak.

## 1. Class identity trong JVM

JVM không định danh một kiểu chỉ bằng tên class. Theo mô hình type identity của JVM, một class được xác định bởi binary name cùng với defining class loader của nó.

Có thể biểu diễn khái niệm này như sau:

\[
\text{Class identity} =
(\text{binary name}, \text{defining loader})
\]

Ví dụ, hai class sau có cùng binary name:

- demo.model.Payload được định nghĩa bởi loader A.
- demo.model.Payload được định nghĩa bởi loader B.

Nếu loader A và loader B là hai defining loader khác nhau, JVM xem chúng là hai kiểu khác nhau.

### 1.1. Cùng tên không có nghĩa cùng kiểu

| Thuộc tính | Class A | Class B |
|---|---|---|
| Binary name | demo.model.Payload | demo.model.Payload |
| Bytecode source | Payload.class | Payload.class |
| Defining loader | Loader A | Loader B |
| Class object | Class object A | Class object B |
| Type identity | Khác A | Khác B |

Hai class có thể có cùng method, field, modifier và bytecode nhưng vẫn không tương thích kiểu ở runtime.

### 1.2. Vai trò của class loader

Class loader chịu trách nhiệm tìm và định nghĩa class. Khi JVM cần một class, cơ chế loading sẽ xác định loader được hỏi, kiểm tra class đã được nạp chưa, tìm bytecode và định nghĩa class nếu cần.

Một class loader có thể:

- Ủy quyền cho parent loader.
- Tìm class trong JAR, directory hoặc network location.
- Đọc bytecode từ nguồn riêng.
- Định nghĩa class bằng defineClass.
- Tạo namespace class riêng cho plugin hoặc ứng dụng.

Class loader tạo ranh giới định danh kiểu và có thể hỗ trợ cách ly dependency, nhưng không phải sandbox bảo mật đầy đủ cho mã Java không tin cậy.

## 2. Defining loader và initiating loader

Hai khái niệm này thường bị nhầm lẫn.

### 2.1. Defining loader

Defining loader là class loader thực sự định nghĩa class bằng cơ chế JVM, thường thông qua defineClass. Loader này là thành phần quan trọng trong class identity.

Nếu hai loader khác nhau đều gọi defineClass cho cùng binary name trong namespace riêng của mình, chúng có thể tạo ra hai class identity khác nhau.

### 2.2. Initiating loader

Initiating loader là loader mà JVM ghi nhận đã khởi tạo quá trình loading một class, kể cả khi nó ủy quyền cho loader khác định nghĩa class đó.

Ví dụ:

~~~text
ApplicationLoader yêu cầu java.lang.String
        |
        v
ApplicationLoader ủy quyền parent
        |
        v
Bootstrap loader định nghĩa String
        |
        v
ApplicationLoader là initiating loader
Bootstrap loader là defining loader
~~~

Khi phân tích type identity, cần quan tâm defining loader. Chỉ biết loader nào được hỏi đầu tiên chưa đủ để kết luận class thuộc namespace nào.

### 2.3. Quan sát defining loader

Java reflection cung cấp:

~~~java
ClassLoader loader = SomeType.class.getClassLoader();
System.out.println(loader);
~~~

Nếu kết quả là null, class được định nghĩa bởi bootstrap loader. Không diễn giải null là class không có loader; đó là cách API biểu diễn bootstrap loader.

## 3. Class loader hierarchy và parent delegation

Các loader phổ biến trong một JVM hiện đại gồm:

- Bootstrap loader: nạp các class nền tảng của runtime.
- Platform loader: nạp các module/platform classes được runtime cung cấp.
- Application/System loader: nạp classpath hoặc application class path theo cấu hình.
- Custom loader: loader do ứng dụng tạo để nạp plugin, module hoặc bytecode từ nguồn riêng.

Tên class cụ thể và chi tiết triển khai phụ thuộc JDK. Không nên dựa vào tên lớp implementation nội bộ như một API ổn định.

### 3.1. Parent delegation

Mẫu phổ biến là loader hỏi parent trước. Nếu parent không tìm được class, loader hiện tại mới thử tìm ở nguồn của mình.

~~~text
Request loadClass(name)
        |
        v
Kiểm tra class đã được loader này nạp?
        |
        +-- Có --> trả về Class đã có
        |
        +-- Không
             |
             v
        Hỏi parent loader
             |
        +----+----+
        |         |
      Tìm thấy  Không tìm thấy
        |         |
        v         v
    Dùng class   Loader hiện tại
    từ parent    tự tìm/định nghĩa
~~~

Parent delegation giúp các class nền tảng và shared API có một định danh thống nhất. Ví dụ, ứng dụng không nên tự định nghĩa một bản java.lang.String khác để thay thế class nền tảng.

### 3.2. Khi nào cần child-first?

Một plugin loader có thể cần ưu tiên class riêng của plugin để cô lập các dependency khác phiên bản. Cách này thường được gọi là child-first hoặc local-first loading.

Tuy nhiên, child-first phải được áp dụng có chọn lọc. Những API cần chia sẻ giữa host và plugin nên được nạp bởi một loader chung, nếu không host có thể nhận object có tên giống interface nhưng không implement đúng interface identity mà host đang dùng.

### 3.3. Hai loader không nhất thiết tạo hai class

Nếu cả hai custom loader đều parent-first và parent đã định nghĩa class mục tiêu, cả hai có thể nhận về cùng một Class object từ parent. Khi đó:

- Tên class giống nhau.
- Defining loader giống nhau.
- Class identity giống nhau.

Để quan sát hai identity riêng, cần bảo đảm mỗi loader thực sự định nghĩa class mục tiêu trong namespace riêng của nó.

## 4. Chuẩn bị bài thực hành

Tạo cấu trúc thư mục:

~~~text
class-loader-lab/
  src/
    demo/model/Payload.java
    demo/LoaderIdentityDemo.java
    demo/IsolatedPayloadLoader.java
  out/
~~~

Bài thực hành dùng một class Payload độc lập, không phụ thuộc class ứng dụng khác ngoài java.lang.String. Điều này giúp tránh trường hợp dependency trong cùng package lại bị nạp từ parent loader và làm nhiễu kết quả.

### 4.1. Class được nạp hai lần

File Payload.java:

~~~java
package demo.model;

public class Payload {
    public static int counter = 0;

    public String value() {
        return "payload";
    }
}
~~~

Biên dịch class này một lần. Hai class loader trong bài sẽ đọc cùng bytecode Payload.class và định nghĩa nó trong hai namespace riêng.

## 5. Viết custom class loader

Ta cần một loader chỉ ưu tiên child-first cho đúng class mục tiêu. Những class khác vẫn dùng parent delegation để tránh tạo bản sao của các class nền tảng và thư viện dùng chung.

File IsolatedPayloadLoader.java:

~~~java
package demo;

public final class IsolatedPayloadLoader extends ClassLoader {
    private final String targetName;
    private final byte[] targetBytes;

    public IsolatedPayloadLoader(
            ClassLoader parent,
            String targetName,
            byte[] targetBytes) {
        super(parent);
        this.targetName = targetName;
        this.targetBytes = targetBytes.clone();
    }

    @Override
    protected Class<?> loadClass(String name, boolean resolve)
            throws ClassNotFoundException {
        synchronized (getClassLoadingLock(name)) {
            Class<?> loaded = findLoadedClass(name);

            if (loaded == null && name.equals(targetName)) {
                loaded = defineClass(
                        name,
                        targetBytes,
                        0,
                        targetBytes.length);
            }

            if (loaded == null) {
                loaded = super.loadClass(name, false);
            }

            if (resolve) {
                resolveClass(loaded);
            }
            return loaded;
        }
    }
}
~~~

### 5.1. Giải thích các phần quan trọng

- targetName xác định class duy nhất loader này sẽ tự định nghĩa.
- targetBytes chứa bytecode đã đọc từ Payload.class.
- findLoadedClass tránh định nghĩa lặp cùng class trong một loader.
- defineClass tạo Class object gắn với loader hiện tại.
- Các class khác được chuyển cho super.loadClass để giữ parent delegation.
- getClassLoadingLock đồng bộ việc loading theo tên class khi hỗ trợ parallel-capable semantics.

Ví dụ này chỉ dành cho lab. Class loader production cần xử lý nguồn bytecode, package sealing, protection domain, signer, resource loading, concurrency, dependency graph và lifecycle.

### 5.2. Vì sao chỉ child-first cho một class?

Nếu child-first cho mọi class, loader có thể định nghĩa lại API mà host cần chia sẻ. Ví dụ host và plugin có hai bản interface com.example.spi.Plugin, mỗi bản do loader riêng định nghĩa. Một object implement bản interface của plugin loader có thể không được host nhận là instance của interface do host loader định nghĩa.

Trong hệ thống plugin, thường có nhóm package cần parent-first hoặc shared loader, nhóm dependency riêng được child-first và quy tắc rõ cho package API.

## 6. Nạp cùng bytecode bằng hai loader

File LoaderIdentityDemo.java:

~~~java
package demo;

import java.io.IOException;
import java.io.InputStream;

public final class LoaderIdentityDemo {
    public static void main(String[] args) throws Exception {
        String className = "demo.model.Payload";
        byte[] bytes = readPayloadBytes();
        ClassLoader parent = LoaderIdentityDemo.class.getClassLoader();

        ClassLoader loaderA =
                new IsolatedPayloadLoader(parent, className, bytes);
        ClassLoader loaderB =
                new IsolatedPayloadLoader(parent, className, bytes);

        Class<?> typeA = Class.forName(className, true, loaderA);
        Class<?> typeB = Class.forName(className, true, loaderB);

        Object objectA = typeA.getDeclaredConstructor().newInstance();
        Object objectB = typeB.getDeclaredConstructor().newInstance();

        System.out.println("name A = " + typeA.getName());
        System.out.println("name B = " + typeB.getName());
        System.out.println("same name = "
                + typeA.getName().equals(typeB.getName()));
        System.out.println("same Class object = " + (typeA == typeB));
        System.out.println("same defining loader = "
                + (typeA.getClassLoader() == typeB.getClassLoader()));
        System.out.println("A accepts object B = "
                + typeA.isInstance(objectB));

        typeA.getField("counter").setInt(null, 10);
        System.out.println("counter A = "
                + typeA.getField("counter").getInt(null));
        System.out.println("counter B = "
                + typeB.getField("counter").getInt(null));

        System.out.println("loader A = " + typeA.getClassLoader());
        System.out.println("loader B = " + typeB.getClassLoader());
    }

    private static byte[] readPayloadBytes() throws IOException {
        String resource = "/demo/model/Payload.class";
        try (InputStream in =
                     LoaderIdentityDemo.class.getResourceAsStream(resource)) {
            if (in == null) {
                throw new IOException("Cannot find " + resource);
            }
            return in.readAllBytes();
        }
    }
}
~~~

Ví dụ dùng InputStream.readAllBytes, có từ Java 9. Với JDK cũ hơn, thay bằng ByteArrayOutputStream và vòng lặp đọc stream.

### 6.1. Biên dịch và chạy

Từ thư mục class-loader-lab:

~~~bash
javac -d out src/demo/model/Payload.java
javac -cp out -d out src/demo/IsolatedPayloadLoader.java
javac -cp out -d out src/demo/LoaderIdentityDemo.java
java -cp out demo.LoaderIdentityDemo
~~~

Lệnh đầu tiên biên dịch Payload để có bytecode. Hai lệnh tiếp theo biên dịch loader và chương trình demo. Khi chạy, application loader có thể nạp LoaderIdentityDemo, còn hai IsolatedPayloadLoader độc lập tự định nghĩa Payload từ cùng byte array.

## 7. Quan sát kết quả

Kết quả dự kiến có dạng:

~~~text
name A = demo.model.Payload
name B = demo.model.Payload
same name = true
same Class object = false
same defining loader = false
A accepts object B = false
counter A = 10
counter B = 0
loader A = demo.IsolatedPayloadLoader@...
loader B = demo.IsolatedPayloadLoader@...
~~~

Địa chỉ hiển thị trong tên loader thay đổi theo lần chạy. Các giá trị boolean và static counter mới là điều cần quan sát.

### 7.1. Cùng binary name

typeA.getName() và typeB.getName() đều trả về demo.model.Payload. Điều này chỉ xác nhận hai class có cùng tên nhị phân.

### 7.2. Khác Class object

typeA == typeB trả về false. JVM có hai đối tượng java.lang.Class đại diện cho hai class identity khác nhau.

### 7.3. Khác defining loader

getClassLoader() trả về hai instance IsolatedPayloadLoader khác nhau. Đây là bằng chứng trực tiếp cho hai defining loader.

### 7.4. Không tương thích instance

typeA.isInstance(objectB) trả về false. Object B là instance của class identity B, không phải class identity A.

### 7.5. Static state tách biệt

counter A bằng 10 còn counter B bằng 0. Mỗi class definition có static state riêng. Điều này cũng áp dụng cho static registries, caches, singleton fields và các biến static khác.

## 8. Thử cast để quan sát ClassCastException

Thêm đoạn sau sau khi tạo objectA và objectB:

~~~java
try {
    Object impossible = typeA.cast(objectB);
    System.out.println(impossible);
} catch (ClassCastException ex) {
    System.out.println(ex);
}
~~~

Kết quả là ClassCastException dù tên class ở hai phía giống nhau. Thông báo trên các JDK hiện đại có thể ghi cả tên class và thông tin loader, giúp nhận ra xung đột identity.

Không sửa lỗi này bằng cách so sánh tên class rồi ép kiểu. Hai object chỉ tương thích khi quan hệ type identity và assignability của JVM cho phép.

### 8.1. Vì sao reflection không làm chúng tương thích?

Reflection cho phép tìm method hoặc field theo metadata, nhưng không thay đổi class identity. Method cùng tên và descriptor trên hai class vẫn thuộc hai declaring class khác nhau.

Nếu cần giao tiếp giữa host và plugin, hãy định nghĩa interface/API ở một loader chung. Plugin loader nạp implementation riêng nhưng ủy quyền interface shared cho parent.

## 9. Runtime package cũng phụ thuộc class loader

Trong Java, hai class có cùng tên package nhưng được định nghĩa bởi hai class loader khác nhau không nhất thiết thuộc cùng runtime package.

Runtime package identity gắn với package name và defining loader. Điều này ảnh hưởng đến package-private access.

Ví dụ:

- demo.model.Payload do loader A định nghĩa.
- demo.model.Helper do loader B định nghĩa.

Dù cả hai khai báo package demo.model, chúng có thể không truy cập package-private member của nhau vì không thuộc cùng runtime package.

Đây là lý do một class có thể báo IllegalAccessError hoặc lỗi truy cập dù source code nhìn như cùng package.

### 9.1. Public API và package-private API

Khi thiết kế plugin:

- Dùng public interface/classes trong package API được chia sẻ qua parent.
- Không dựa vào package-private access giữa các loader.
- Tránh split package nếu module/class loader architecture không hỗ trợ rõ.
- Kiểm tra module access rules nếu ứng dụng dùng JPMS.

## 10. Parent delegation có thể làm mất hiệu ứng thử nghiệm

Giả sử tạo hai URLClassLoader cùng parent và gọi loadClass("demo.model.Payload"). Nếu parent đã có class này, cả hai loader có thể ủy quyền lên parent và trả về cùng Class object.

~~~text
Loader A asks parent for Payload
        |
        v
Parent already has Payload
        |
        v
Loader A receives parent Class

Loader B asks parent for Payload
        |
        v
Parent already has Payload
        |
        v
Loader B receives the same parent Class
~~~

Trong trường hợp đó, hai loader không định nghĩa hai class identity riêng. Đây là hành vi đúng của parent delegation, không phải lỗi JVM.

Muốn nạp riêng class mục tiêu:

- Dùng child-first có chọn lọc.
- Hoặc gọi defineClass từ loader riêng sau khi có bytecode.
- Đảm bảo class chưa bị loader đó định nghĩa trước.
- Giữ các dependency chung trong parent loader.

## 11. Liên hệ với plugin và application server

Class loader isolation cho phép nhiều ứng dụng hoặc plugin dùng các phiên bản thư viện khác nhau trong cùng JVM.

Ví dụ:

~~~text
Application Server
|
+-- Shared API Loader
|   +-- com.example.spi.Plugin
|
+-- Plugin Loader A
|   +-- Plugin A
|   +-- library-x version 1
|
+-- Plugin Loader B
    +-- Plugin B
    +-- library-x version 2
~~~

Hai plugin có thể nạp library-x khác phiên bản vì mỗi loader sở hữu namespace riêng. Tuy nhiên, object chỉ trao đổi an toàn qua API type được chia sẻ từ loader chung hoặc qua boundary trung lập như byte array, string, primitive, serialization hoặc protocol.

### 11.1. API shared phải được nạp từ loader chung

Nếu host định nghĩa Plugin interface trong application loader, plugin loader nên ủy quyền package API đó cho parent. Plugin implementation có thể được định nghĩa bởi plugin loader nhưng implement đúng interface identity do parent cung cấp.

Nếu plugin tự nạp một bản Plugin interface khác, JVM coi đó là kiểu khác và phép cast về interface của host thất bại.

### 11.2. Dependency isolation không tự động giải quyết mọi xung đột

Class loader riêng giúp cô lập class namespace, nhưng vẫn có thể gặp:

- Native library loading conflicts.
- Thread context class loader bị giữ sai.
- Logging/provider registry dùng static state.
- ServiceLoader tìm provider theo loader không mong muốn.
- Resource lookup khác thứ tự.
- Reflection hoặc serialization cần class loader cụ thể.
- JPMS module access và split package constraints.

Phải thiết kế lifecycle và API boundary đồng bộ với class loader architecture.

## 12. Class unloading và class loader lifecycle

Class unloading thường gắn với khả năng thu hồi class loader đã định nghĩa class. Khi class loader không còn reachable từ GC roots và không còn điều kiện runtime giữ nó, JVM có thể thu hồi loader cùng class metadata của nó.

### 12.1. Những thứ có thể giữ class loader sống

- Thread còn chạy với context class loader trỏ đến plugin loader.
- Static field hoặc registry giữ object của plugin.
- ThreadLocal giữ object thuộc plugin.
- JNI global reference giữ callback/object của plugin.
- Executor hoặc scheduled task chưa dừng.
- Logging, JDBC driver hoặc service registry giữ provider.
- Cache reflection hoặc framework registry giữ Class/Method/Constructor.

### 12.2. Class unloading không xảy ra ngay

Ngay cả khi loader trở thành unreachable, thời điểm class unloading phụ thuộc GC cycle và collector. Không nên kiểm tra bằng cách gọi System.gc() rồi giả định nếu loader chưa biến mất thì chắc chắn leak.

Theo dõi:

- Class loading/unloading logs.
- Metaspace usage theo thời gian.
- Class loader statistics.
- Heap dump và GC root path.
- Thread context class loader và thread lifecycle.

### 12.3. Đóng plugin đúng cách

Một quy trình unload có thể gồm:

1. Ngừng nhận request mới cho plugin.
2. Hủy task, timer và executor của plugin.
3. Chờ các request/callback đang chạy kết thúc.
4. Gỡ listener, service provider và registry entry.
5. Xóa JNI global references nếu có.
6. Xóa ThreadLocal và dừng thread có context loader của plugin.
7. Giải phóng tài nguyên native.
8. Bỏ các Java reference còn lại đến plugin loader.
9. Quan sát class unloading/Metaspace sau các chu kỳ GC phù hợp.

Không thể ép unload một class loader bằng một API close chung nếu mọi reference vẫn còn sống.

## 13. Chẩn đoán ClassCastException có cùng tên class

Một lỗi thường gặp:

~~~text
ClassCastException:
com.example.api.Message cannot be cast to com.example.api.Message
~~~

Thông báo có vẻ vô lý nhưng thường cho biết hai class cùng tên được định nghĩa bởi loader khác nhau.

### 13.1. Thu thập bằng chứng

Trong log hoặc debugger, ghi:

- Class name của object và target type.
- Defining loader của object class.
- Defining loader của target class.
- Class loader hierarchy.
- Code path gọi cast.
- Nguồn JAR/bytecode được nạp.

### 13.2. Dùng reflection

~~~java
static void printType(String label, Class<?> type) {
    System.out.println(label + ".name=" + type.getName());
    System.out.println(label + ".loader=" + type.getClassLoader());
    System.out.println(label + ".module=" + type.getModule());
}
~~~

Gọi hàm với object.getClass() và target type để so sánh. Module name là thông tin bổ sung; nó không thay thế class identity.

### 13.3. Kiểm tra class loading logs

Với HotSpot, có thể bật:

~~~bash
-Xlog:class+load=info
~~~

Log giúp xác định class được nạp từ nguồn nào và loader nào theo thông tin runtime cung cấp. Mức log và chi tiết phụ thuộc JDK.

### 13.4. Cách sửa

- Chia sẻ API type từ một loader chung.
- Điều chỉnh delegation rule cho package API.
- Loại bỏ duplicate API JAR trong plugin artifact nếu không cần.
- Tránh truyền implementation object qua boundary yêu cầu type identity khác.
- Nếu cần boundary độc lập, chuyển dữ liệu qua DTO/protocol trung lập.

Không sửa bằng cách so tên class rồi bỏ qua cast failure; điều đó không giải quyết type incompatibility.

## 14. Thí nghiệm mở rộng

### 14.1. So sánh static field

Thay đổi counter trong class A và B độc lập. Quan sát mỗi loader có static state riêng. Điều này mô phỏng hai plugin cùng nạp một thư viện có static cache: cache không được chia sẻ nếu class được định nghĩa riêng bởi mỗi loader.

### 14.2. Thử parent-first

Tạo một loader chỉ dùng super.loadClass cho mọi tên class. Khi parent đã nạp Payload, hai loader có thể nhận cùng Class object. So sánh với loader child-first ở bài chính.

### 14.3. Thử interface shared

Định nghĩa interface Plugin trong một package được parent loader nạp. Cho hai implementation class được nạp riêng bởi hai plugin loader. Xác minh cả hai implementation đều có thể cast về interface shared.

### 14.4. Thử duplicate interface

Đóng gói thêm một bản interface vào plugin artifact và thay đổi loader để child-first cả package API. Quan sát việc cast về interface của host thất bại. Sau đó loại bản duplicate hoặc đổi delegation rule để sửa.

### 14.5. Quan sát class unloading

Tạo loader trong một scope riêng, nạp class, tạo object rồi bỏ mọi reference. Có thể dùng WeakReference đến loader và quan sát trạng thái qua nhiều GC cycle trong lab. Kết quả không xác định thời điểm chính xác vì GC không bảo đảm chạy theo yêu cầu.

Để điều tra thực tế, dùng class unloading logs, class loader stats, Metaspace metrics và heap dump thay vì chỉ dựa vào một WeakReference test.

## 15. Các lệnh và công cụ hỗ trợ

### 15.1. Xem class loading

~~~bash
java -Xlog:class+load=info -cp out demo.LoaderIdentityDemo
~~~

Có thể ghi ra file:

~~~bash
java -Xlog:class+load=info:file=/evidence/class-load.log -cp out demo.LoaderIdentityDemo
~~~

### 15.2. Xem class loader statistics

Với HotSpot:

~~~bash
jcmd <pid> VM.classloader_stats
~~~

Output và khả năng command phụ thuộc JDK. Thống kê có thể giúp xác định số loader và metadata đang được giữ.

### 15.3. Xem Metaspace

~~~bash
jcmd <pid> VM.native_memory summary scale=MB
~~~

NMT cần được bật từ startup. Kết hợp với MemoryPoolMXBean hoặc JMX metrics để xem Metaspace usage. NMT không thay thế heap dump khi cần tìm object giữ class loader.

### 15.4. Heap dump

~~~bash
jcmd <pid> GC.heap_dump /evidence/classloaders.hprof
~~~

Trong heap analyzer, tìm:

- ClassLoader instances.
- Object graph giữ loader.
- Thread context class loader references.
- ThreadLocal values.
- JNI global roots nếu công cụ/runtime hiển thị.
- Plugin objects còn sống sau unload.

Heap dump có thể gây pause, tốn disk và chứa dữ liệu nhạy cảm. Lấy trong môi trường và thời điểm phù hợp.

## 16. Lỗi thực hành thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Hai class cùng tên nhưng cast thất bại | Defining loader khác nhau | So getClassLoader và Class object |
| Hai loader nhưng Class object giống nhau | Parent đã định nghĩa class | Kiểm tra delegation và defining loader |
| Static counter không chia sẻ | Hai class identity riêng | So static field qua từng Class |
| Package-private access thất bại | Runtime package khác loader | Kiểm tra package và defining loader |
| Plugin unload nhưng Metaspace không giảm | Loader còn reachable hoặc chưa có GC unload cycle | Heap root path, thread, JNI refs, registries |
| NoClassDefFoundError | Dependency không có trong loader namespace | Kiểm tra source và delegation |
| LinkageError | Duplicate/incompatible type hoặc class constraint | Kiểm tra loader constraints và API packages |
| ClassNotFoundException | Loader không tìm thấy binary name | Kiểm tra resource/path và load policy |
| UnsatisfiedLinkError khi plugin reload | Native library lifecycle/loader ownership conflict | Kiểm tra native library loading policy |

## 17. Những nhầm lẫn thường gặp

1. **“Tên class giống nhau thì cùng kiểu.”** Không đúng. Defining loader là một phần của class identity.
2. **“Cùng bytecode thì JVM hợp nhất thành một class.”** Không đúng. Hai loader có thể định nghĩa hai class identity từ cùng bytes.
3. **“Loader được hỏi đầu tiên luôn là defining loader.”** Không đúng. Loader có thể ủy quyền cho parent.
4. **“Hai custom loader luôn tạo hai bản class.”** Không đúng. Parent delegation có thể trả về cùng class do parent định nghĩa.
5. **“Child-first nên dùng cho toàn bộ package.”** Không đúng. Shared API cần delegation nhất quán để host và plugin trao đổi kiểu.
6. **“Hai class cùng package name có thể truy cập package-private cho nhau.”** Không nhất thiết. Runtime package còn phụ thuộc defining loader.
7. **“Static field được chia sẻ theo tên class.”** Không đúng. Hai class identity riêng có static state riêng.
8. **“Reflection có thể làm hai class identity tương thích.”** Không đúng. Reflection không thay đổi defining loader hoặc type identity.
9. **“Class loader close đồng nghĩa class đã unload.”** Không đúng. Unloading phụ thuộc reachability và GC.
10. **“System.gc() bảo đảm unload plugin.”** Không đúng. GC không bảo đảm chạy hoặc unload ngay.
11. **“Class loader là sandbox bảo mật.”** Không đúng. Cần security/process isolation phù hợp; class loader chủ yếu quản lý namespace và loading.
12. **“ClassCastException cùng tên luôn do duplicate JAR.”** Không đủ. Có thể do cùng bytecode được định nghĩa bởi hai loader hoặc delegation khác nhau.

## 18. Checklist bài thực hành

- Đã biên dịch một class Payload độc lập.
- Đã đọc cùng bytecode Payload.class cho cả hai loader.
- Đã tạo hai instance class loader riêng.
- Đã bảo đảm mỗi loader tự định nghĩa class mục tiêu.
- Đã giữ parent delegation cho các class không thuộc mục tiêu.
- Đã so sánh binary name và Class object identity.
- Đã in defining loader của từng class.
- Đã kiểm tra isInstance và Class.cast.
- Đã quan sát static state tách biệt.
- Đã thử parent-first để thấy trường hợp hai loader nhận cùng class từ parent.
- Đã hiểu runtime package và package-private access.
- Đã giải thích shared API trong plugin architecture.
- Đã xác định các reference có thể giữ class loader sống.
- Đã biết dùng class loading logs, VM.classloader_stats và heap dump.
- Đã ghi nhận giới hạn của phép thử class unloading.

## Kết luận

Trong JVM, class identity được xác định bởi binary name cùng defining class loader. Hai class có cùng tên và cùng bytecode vẫn là hai kiểu khác nhau nếu hai loader khác nhau định nghĩa chúng. Bài thực hành dùng hai IsolatedPayloadLoader để tạo hai Class object, chứng minh chúng không tương thích qua isInstance/cast và có static state riêng.

Parent delegation giúp các API dùng chung có một định danh thống nhất, còn child-first loading có chọn lọc giúp cô lập dependency của plugin. Nếu áp dụng sai, ứng dụng có thể gặp ClassCastException dù tên class giống nhau, lỗi package access hoặc class loader leak. Khi điều tra, hãy kiểm tra defining loader, class loading logs, runtime package, thread context class loader, JNI references và GC root paths. Class loader architecture chỉ hoạt động ổn định khi quy tắc delegation, shared API và lifecycle được thiết kế nhất quán.
