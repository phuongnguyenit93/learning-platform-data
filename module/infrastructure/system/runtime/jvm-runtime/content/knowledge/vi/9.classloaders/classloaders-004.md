# Defining loader, initiating loader và giới hạn nhìn thấy lớp

## 1. Vì sao cần phân biệt hai vai trò của class loader?

Khi JVM cần một lớp, yêu cầu nạp lớp có thể đi qua nhiều class loader. Một loader nhận yêu cầu đầu tiên chưa chắc là loader thực sự định nghĩa lớp. Với mô hình ủy quyền phổ biến, loader ứng dụng có thể hỏi loader cha; loader cha tìm thấy bytecode và định nghĩa lớp. Khi đó, loader ứng dụng đã khởi phát yêu cầu, nhưng loader cha mới là loader định nghĩa lớp.

JVM phân biệt hai vai trò:

- **Defining loader (bộ nạp định nghĩa):** loader thực sự tạo định nghĩa lớp trong JVM, thường bằng `defineClass()` hoặc cơ chế định nghĩa tương ứng. Loader này quyết định danh tính kiểu của lớp.
- **Initiating loader (bộ nạp khởi phát):** loader đã khởi phát quá trình nạp lớp đó. Nó có thể tự định nghĩa lớp hoặc ủy quyền cho loader khác và nhận lại định nghĩa do loader kia tạo.

Sự khác biệt này giải thích vì sao hai lớp có cùng tên vẫn có thể không tương thích, vì sao class loader cha và con nhìn thấy các lớp khác nhau, và vì sao một lỗi `ClassCastException` có thể hiển thị cùng tên lớp ở cả hai phía.

## 2. Defining loader là gì?

Mỗi lớp được JVM định nghĩa gắn với một **defining class loader**. Loader này chịu trách nhiệm tạo định nghĩa lớp từ bytecode hoặc dữ liệu lớp tương ứng. Trong class loader tùy chỉnh, thao tác thường thấy là gọi `defineClass()` sau khi đã đọc byte array của tệp `.class`.

Ví dụ tối giản:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

public class DirectoryClassLoader extends ClassLoader {
    private final Path classesDirectory;

    public DirectoryClassLoader(Path classesDirectory, ClassLoader parent) {
        super(parent);
        this.classesDirectory = classesDirectory;
    }

    @Override
    protected Class<?> findClass(String name) throws ClassNotFoundException {
        Path classFile = classesDirectory.resolve(
                name.replace('.', '/') + ".class");
        try {
            byte[] bytecode = Files.readAllBytes(classFile);
            return defineClass(name, bytecode, 0, bytecode.length);
        } catch (IOException e) {
            throw new ClassNotFoundException(name, e);
        }
    }
}
```

Ví dụ này minh họa vai trò định nghĩa lớp: khi cơ chế `loadClass()` quyết định gọi `findClass()`, loader đọc bytecode rồi gọi `defineClass()`. Trong ứng dụng thực tế, cần xử lý thêm package, bảo mật, tài nguyên, module và việc đóng nguồn dữ liệu nếu có. Không nên tự viết class loader nếu `URLClassLoader`, module system hoặc cơ chế plugin của framework đã đáp ứng nhu cầu.

Với một đối tượng `Class<?>`, API `getClassLoader()` trả về defining loader của lớp đó. Nếu lớp được định nghĩa bởi bootstrap class loader, giá trị trả về là `null`.

```java
Class<?> type = java.util.ArrayList.class;
System.out.println(type.getName());
System.out.println(type.getClassLoader()); // null trên các runtime chuẩn thông dụng
```

Lưu ý: `null` ở đây biểu diễn bootstrap loader, không có nghĩa lớp không có loader.

## 3. Initiating loader là gì?

Một loader là **initiating loader** của một lớp khi nó khởi phát việc nạp lớp đó. Loader có thể định nghĩa lớp trực tiếp hoặc ủy quyền cho loader cha. Nếu loader cha tìm thấy và định nghĩa lớp, loader đã ủy quyền vẫn là một initiating loader của lớp đó.

Ví dụ với mô hình parent-first:

```text
ApplicationClassLoader yêu cầu demo.shared.Message
        |
        v
PlatformClassLoader / parent chain
        |
        v
Loader cha không tìm thấy lớp
        |
        v
ApplicationClassLoader tìm thấy bytecode
        |
        v
ApplicationClassLoader gọi defineClass()
        |
        +--> Defining loader: ApplicationClassLoader
        +--> Initiating loader: ApplicationClassLoader
```

Nếu loader ứng dụng yêu cầu một lớp đã có ở loader cha:

```text
ApplicationClassLoader yêu cầu java.lang.String
        |
        v
Bootstrap loader tìm thấy và định nghĩa lớp
        |
        +--> Defining loader: Bootstrap loader
        +--> Initiating loader: Bootstrap loader
        +--> Initiating loader: ApplicationClassLoader
```

Ở tình huống thứ hai, `ApplicationClassLoader` khởi phát yêu cầu nhưng không định nghĩa `String`. Việc ủy quyền giúp nhiều ứng dụng dùng chung một định nghĩa của lớp nền tảng.

### 3.1. API nào cho biết loader nào đã định nghĩa lớp?

API phổ biến nhất là:

```java
Class<?> type = Class.forName("demo.shared.Message");
ClassLoader definingLoader = type.getClassLoader();
System.out.println(definingLoader);
```

`Class.getClassLoader()` cho biết defining loader, không phải danh sách initiating loader. Java SE không cung cấp một API công khai tổng quát để liệt kê mọi initiating loader của một lớp.

Trong API `ClassLoader`, `findLoadedClass(name)` trả về lớp nếu JVM đã ghi nhận loader hiện tại là initiating loader của lớp có tên đó; nếu chưa, phương thức trả về `null`. Đây là phương thức được dùng trong quá trình triển khai class loading, không phải API để truy vấn một danh sách đầy đủ initiating loader từ bên ngoài.

## 4. Class identity: tên lớp và defining loader

Trong JVM, danh tính của một lớp không chỉ dựa vào tên nhị phân. Một định nghĩa lớp được xác định bởi cặp:

\[
\text{Class identity} = (\text{binary name},\ \text{defining loader})
\]

Do đó, hai lớp `com.example.Plugin` do hai defining loader khác nhau tạo ra là hai kiểu riêng biệt, dù tên nhị phân và bytecode giống hệt nhau.

Ví dụ, ứng dụng plugin có thể nạp cùng một lớp qua hai `URLClassLoader` độc lập:

```java
import java.net.URL;
import java.net.URLClassLoader;
import java.nio.file.Paths;

public class LoaderIdentityDemo {
    public static void main(String[] args) throws Exception {
        URL pluginClasses = Paths.get("plugin-classes").toUri().toURL();
        ClassLoader parent = ClassLoader.getPlatformClassLoader();

        try (URLClassLoader loaderA =
                     new URLClassLoader(new URL[]{pluginClasses}, parent);
             URLClassLoader loaderB =
                     new URLClassLoader(new URL[]{pluginClasses}, parent)) {

            Class<?> typeA = Class.forName("plugin.Message", true, loaderA);
            Class<?> typeB = Class.forName("plugin.Message", true, loaderB);

            System.out.println(typeA.getName().equals(typeB.getName()));
            System.out.println(typeA == typeB);
            System.out.println(typeA.getClassLoader() == loaderA);
            System.out.println(typeB.getClassLoader() == loaderB);
            System.out.println(typeA.isAssignableFrom(typeB));
        }
    }
}
```

Giả sử `plugin.Message` có trong thư mục `plugin-classes`, đầu ra là:

```text
true
false
true
true
false
```

Hai lớp có cùng tên, nhưng `typeA` và `typeB` khác nhau vì defining loader khác nhau. Một đối tượng tạo từ `typeA` không thể ép kiểu thành `typeB`. Đây là nguyên nhân của lỗi thường được mô tả là `plugin.Message cannot be cast to plugin.Message`.

Ví dụ dùng `ClassLoader.getPlatformClassLoader()` có từ Java 9. Parent loader này không nhìn thấy lớp ứng dụng trong classpath thông thường, nên mỗi `URLClassLoader` có thể tự định nghĩa `plugin.Message`. Trong hệ thống thật, cần chọn parent phù hợp với API dùng chung và dependency của plugin.

## 5. Runtime package cũng phụ thuộc defining loader

Trong Java, hai lớp có cùng tên package chưa chắc thuộc cùng một **runtime package**. Runtime package được xác định bởi tên package và defining loader.

Ví dụ, hai lớp đều khai báo:

```java
package com.example.internal;
```

nhưng một lớp do loader A định nghĩa và lớp còn lại do loader B định nghĩa. Chúng thuộc hai runtime package khác nhau. Vì vậy, quyền truy cập package-private giữa chúng không được cấp chỉ vì chuỗi package giống nhau.

Điều này ảnh hưởng đến:

- Trường và phương thức không khai báo `public`, `protected` hoặc `private`.
- Constructor package-private.
- Một số cơ chế truy cập reflection và framework tạo proxy.
- Các lỗi `IllegalAccessError` hoặc lỗi truy cập runtime khi lớp được định nghĩa ở namespace khác.

Nếu cần chia sẻ API giữa plugin và ứng dụng host, nên đặt interface/DTO dùng chung trong một loader cha mà cả host lẫn plugin đều nhìn thấy. Plugin có thể triển khai interface đó bằng lớp riêng trong loader con. Tránh đóng gói một bản sao của API chia sẻ vào từng plugin nếu các đối tượng phải truyền qua ranh giới loader.

## 6. Giới hạn nhìn thấy lớp trong mô hình delegation

### 6.1. Parent-first delegation

Triển khai `ClassLoader.loadClass()` mặc định thường thực hiện các bước khái quát:

1. Kiểm tra lớp đã được loader ghi nhận là đã nạp chưa.
2. Nếu có parent, yêu cầu parent nạp lớp; nếu không, thử bootstrap loader.
3. Nếu parent không tìm thấy, gọi `findClass()` của loader hiện tại.
4. Nếu được yêu cầu, resolve lớp sau khi nạp.

Mô hình này gọi là **parent-first**. Nó ưu tiên lớp mà loader cha đã cung cấp, giúp tránh nạp trùng những API nền tảng hoặc API chia sẻ.

### 6.2. Parent thường không nhìn thấy lớp do child định nghĩa

Trong cây loader parent-first thông thường, child có thể hỏi parent và dùng lớp parent cung cấp. Chiều ngược lại không tự động xảy ra: parent không hỏi child để tìm lớp. Vì vậy:

- Lớp do parent định nghĩa thường nhìn thấy lớp nền tảng và lớp mà parent có thể nạp.
- Lớp do child định nghĩa có thể nhìn thấy lớp parent cung cấp qua delegation.
- Lớp do một child sibling định nghĩa thường không nhìn thấy từ child khác.
- Parent không tự động nhìn thấy implementation riêng chỉ có trong child.

Đây là quy tắc tra cứu phổ biến, không phải giới hạn tuyệt đối của mọi class loader. Loader tùy chỉnh có thể thay đổi thứ tự delegation hoặc trao đổi trực tiếp `Class<?>` giữa các thành phần. Khi làm vậy, cần kiểm soát chặt namespace và tránh định nghĩa trùng các API cần chia sẻ.

```mermaid
flowchart TD
    P[Parent loader: API dung chung] --> A[Child loader A: Plugin A]
    P --> B[Child loader B: Plugin B]
    A -->|Co the uy quyen len parent| P
    B -->|Co the uy quyen len parent| P
    A -.->|Khong tu dong thay lop rieng| B
    B -.->|Khong tu dong thay lop rieng| A
```

Ví dụ, parent chứa `com.example.spi.Plugin`; child A chứa `pluginA.Implementation`; child B chứa `pluginB.Implementation`. Cả hai implementation có thể triển khai cùng interface SPI do parent định nghĩa. Nhưng child A không thể mặc nhiên nạp lớp riêng của child B chỉ bằng tên lớp.

### 6.3. Child-first và chiến lược tùy chỉnh

Một số container hoặc plugin framework dùng **child-first** cho một số package: loader con thử tìm lớp của mình trước rồi mới hỏi parent. Cách này cho phép mỗi ứng dụng mang phiên bản thư viện riêng, nhưng có thể gây xung đột nếu child nạp lại lớp nền tảng hoặc API mà host kỳ vọng dùng chung.

Chiến lược thực tế thường là hybrid:

- Các package nền tảng như `java.*` luôn được xử lý theo quy tắc đặc biệt của nền tảng.
- API chia sẻ hoặc API của container được ưu tiên từ parent.
- Dependency riêng của plugin có thể được ưu tiên từ child.

Không nên tự triển khai child-first cho mọi package nếu chưa xác định rõ những kiểu dữ liệu nào phải chia sẻ qua ranh giới host/plugin.

## 7. Loadability khác với accessibility

Một lớp có thể **được tìm thấy và nạp thành công** nhưng vẫn không thể được sử dụng từ mã gọi vì quy tắc truy cập Java hoặc module system.

Cần phân biệt:

1. **Loadability:** loader có thể tìm và định nghĩa lớp hay không.
2. **Linkage:** các tham chiếu đến lớp, trường, phương thức có phân giải được không; loader constraint có được đáp ứng không.
3. **Language access:** lớp/thành viên có cho phép mã gọi truy cập theo `public`, `protected`, package-private và `private` hay không.
4. **Module access:** package có được module chứa nó export tới module gọi không; reflection sâu có được mở bằng `opens` khi cần không.

Ví dụ, một module có thể chứa lớp `com.example.internal.Secret` và lớp đó có thể được tìm thấy, nhưng package chưa được export cho module khác. Mã module ngoài có thể không truy cập được API public trong package đó theo quy tắc module.

Các lỗi thường gặp:

- `ClassNotFoundException`: yêu cầu nạp bằng API không tìm được lớp.
- `NoClassDefFoundError`: JVM cần một định nghĩa lớp nhưng không thể sử dụng được; nguyên nhân có thể là thiếu dependency, lỗi liên kết hoặc lớp từng khởi tạo thất bại.
- `IllegalAccessError`: bytecode đã liên kết nhưng quyền truy cập runtime không hợp lệ, chẳng hạn do khác biệt class loader hoặc module.
- `InaccessibleObjectException`: thao tác reflection sâu bị module system chặn trong các tình huống tương ứng.
- `LinkageError` hoặc `loader constraint violation`: các loader tạo ra những định nghĩa kiểu không thỏa ràng buộc nhất quán mà JVM yêu cầu.

Vì vậy, khi thấy “class exists” trong JAR nhưng ứng dụng vẫn không dùng được, hãy kiểm tra cả loader, module và quyền truy cập thay vì chỉ kiểm tra file có tồn tại hay không.

## 8. Loader nào được dùng để nạp dependency của một lớp?

Khi JVM phân giải tham chiếu ký hiệu từ một lớp, defining loader của lớp đang chứa tham chiếu là điểm xuất phát quan trọng để nạp kiểu được tham chiếu. Điều này bảo đảm một lớp được liên kết trong namespace của loader đã định nghĩa nó.

Ví dụ, `pluginA.ServiceImpl` được định nghĩa bởi loader A và bytecode tham chiếu `com.example.spi.Service`. Khi JVM phân giải tham chiếu đó, việc nạp `Service` diễn ra theo defining loader của `ServiceImpl` và quy tắc delegation của loader A. Nếu API `Service` nằm ở parent, loader A có thể ủy quyền lên parent và nhận lại đúng định nghĩa dùng chung.

Nếu API chia sẻ chỉ tồn tại trong loader B (một sibling của A), loader A thường không thể tìm thấy nó theo parent-first delegation. Khi đó, việc truyền object qua ranh giới có thể thất bại do thiếu lớp hoặc do hai phía dùng hai định nghĩa khác nhau.

## 9. Context class loader: cơ chế truyền loader qua luồng gọi

Java có **thread context class loader (TCCL)** để một thành phần có thể yêu cầu thư viện khác nạp lớp hoặc tài nguyên theo ngữ cảnh của luồng hiện tại. TCCL thường hữu ích trong framework, container, service provider và thư viện được gọi từ code nền tảng nhưng cần nhìn thấy implementation của ứng dụng.

Ví dụ, `ServiceLoader` thường dùng context class loader của luồng khi nạp provider theo overload phù hợp:

```java
import java.util.ServiceLoader;

ClassLoader contextLoader = Thread.currentThread().getContextClassLoader();
ServiceLoader<PaymentProvider> providers =
        ServiceLoader.load(PaymentProvider.class, contextLoader);

for (PaymentProvider provider : providers) {
    provider.process();
}
```

TCCL khác defining loader của lớp đang chạy. Một lớp có thể được định nghĩa bởi loader cha nhưng phương thức của nó chạy trên luồng có context loader là loader con. Điều này cho phép code thư viện tìm provider do ứng dụng triển khai.

Tuy nhiên, TCCL có thể gây rò rỉ class loader nếu một luồng sống lâu giữ tham chiếu đến loader của ứng dụng đã dừng. Khi thay đổi TCCL thủ công, hãy khôi phục giá trị cũ:

```java
Thread thread = Thread.currentThread();
ClassLoader previous = thread.getContextClassLoader();
try {
    thread.setContextClassLoader(pluginLoader);
    runPluginOperation();
} finally {
    thread.setContextClassLoader(previous);
}
```

Chỉ thay TCCL trong phạm vi cần thiết và bảo đảm thread pool, scheduler hoặc callback không giữ nhầm loader sau khi plugin được unload.

## 10. Quan sát defining loader và nguồn lớp

Có thể ghi thông tin loader ngay trong ứng dụng:

```java
public static void describeClass(Class<?> type) {
    ClassLoader loader = type.getClassLoader();
    Module module = type.getModule();

    System.out.println("class=" + type.getName());
    System.out.println("definingLoader=" + loader);
    System.out.println("module=" + module.getName());
    System.out.println("moduleLayer=" + module.getLayer());
    System.out.println("classResource=" +
            type.getResource(type.getSimpleName() + ".class"));
}
```

`Class.getClassLoader()` cho biết defining loader; `getModule()` cho biết module chứa lớp; `getResource()` có thể giúp nhận diện nguồn tài nguyên lớp. Với lớp bootstrap, loader là `null`. Với lớp được sinh động hoặc loader tùy chỉnh, resource URL có thể không tồn tại hoặc không phản ánh một file trên đĩa.

Để xem log nạp lớp trên JDK 9 trở lên:

```bash
java -Xlog:class+load=info -jar app.jar
```

Để xem thêm thông tin unload lớp:

```bash
java -Xlog:class+load=info,class+unload=info -jar app.jar
```

Trên JDK 8, có thể dùng:

```bash
java -verbose:class -jar app.jar
```

Log class loading có thể rất dài trong ứng dụng lớn. Hãy lọc theo tên lớp hoặc thu log trong một khoảng thời gian có mục tiêu. Định dạng log và chi tiết về loader phụ thuộc implementation và phiên bản JVM.

## 11. Các lỗi điển hình liên quan đến loader namespace

| Triệu chứng | Nguyên nhân thường gặp | Hướng kiểm tra |
|---|---|---|
| `X cannot be cast to X` | Hai định nghĩa cùng tên do hai defining loader khác nhau | In `getClassLoader()` của object và target type |
| `ClassNotFoundException` | Initiating loader không tìm thấy lớp trong namespace của nó | Kiểm tra parent chain, classpath, module path và nguồn plugin |
| `NoClassDefFoundError` | Lớp phụ thuộc thiếu, lỗi liên kết hoặc initialization thất bại trước đó | Tìm nguyên nhân gốc trong log và xác định loader của lớp tham chiếu |
| `NoSuchMethodError` | Lớp được nạp từ phiên bản dependency khác với phiên bản lúc biên dịch | Kiểm tra nguồn JAR và loader đã định nghĩa từng kiểu liên quan |
| `IllegalAccessError` | Runtime package khác nhau hoặc module/package không cho phép truy cập | Kiểm tra defining loader, package, exports và opens |
| `LinkageError: loader constraint violation` | Các loader đưa ra định nghĩa không tương thích cho cùng kiểu cần thống nhất qua chữ ký phương thức | Kiểm tra API chia sẻ, kiểu tham số/giá trị trả về và dependency trùng |
| Plugin không tìm thấy provider | TCCL hoặc loader dùng bởi `ServiceLoader` không nhìn thấy provider/module | Kiểm tra context loader, file service descriptor và module `provides` |
| Class loader không được giải phóng | Thread, TCCL, ThreadLocal, static reference hoặc callback còn giữ lớp của loader | Tìm tham chiếu giữ loader và đóng tài nguyên khi unload |

### 11.1. Vì sao lỗi cast có cùng tên lớp?

Giả sử host và plugin mỗi bên đóng gói một bản `com.example.api.Event`. Host định nghĩa `Event` bằng app loader, plugin định nghĩa một bản khác bằng plugin loader. Dù tên đầy đủ giống nhau, hai kiểu không bằng nhau. Khi plugin trả object của bản riêng, host không thể ép kiểu sang bản `Event` của mình.

Cách khắc phục thường là đặt API chung ở loader cha và loại bản sao API đó khỏi dependency đóng gói riêng của plugin. Sau đó, plugin chỉ đóng gói implementation và dependency thực sự riêng của nó.

### 11.2. Loader constraint violation

JVM áp đặt một số **loading constraints** để bảo đảm các kiểu xuất hiện trong chữ ký phương thức được hiểu nhất quán khi phương thức được gọi qua các lớp hoặc interface liên quan. Nếu hai loader cố định nghĩa hai lớp cùng tên cho một kiểu mà quy tắc liên kết yêu cầu thống nhất, JVM có thể ném `LinkageError` với thông báo loader constraint violation.

Lỗi này thường xuất hiện trong môi trường plugin/container có nhiều phiên bản API. Hãy kiểm tra kiểu tham số, kiểu trả về, interface chung và dependency trùng lặp; chỉ xem tên lớp hoặc vị trí JAR riêng lẻ thường chưa đủ.

## 12. Quy trình chẩn đoán vấn đề class visibility

Khi một lớp tồn tại trong artifact nhưng không được tìm thấy hoặc không ép kiểu được, hãy thực hiện theo thứ tự:

1. Ghi tên nhị phân đầy đủ của lớp và class loader của đối tượng hoặc lớp đích.
2. Dùng `Class.getClassLoader()` để xác định defining loader ở hai phía.
3. Kiểm tra parent chain và chiến lược delegation của từng loader.
4. Kiểm tra nguồn bytecode: classpath, module path, JAR, thư mục plugin hoặc loader tùy chỉnh.
5. Xác định lớp API chia sẻ được định nghĩa ở loader nào; bảo đảm host và plugin dùng cùng một định nghĩa.
6. Phân biệt loadability với quyền truy cập Java/module.
7. Kiểm tra TCCL nếu framework hoặc `ServiceLoader` nạp provider theo ngữ cảnh luồng.
8. Bật class loading log trong một lần tái hiện có kiểm soát và đối chiếu nguồn lớp.
9. Nếu nghi ngờ rò rỉ loader, tìm thread, TCCL, ThreadLocal, static field và callback còn giữ tham chiếu đến loader cũ.

Không nên giải quyết lỗi cast bằng cách chuyển mọi lớp sang một loader duy nhất mà chưa xác định ranh giới chia sẻ. Một số ứng dụng cần cô lập dependency; điều cần bảo đảm là các kiểu đi qua API chung được định nghĩa thống nhất.

## 13. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Loader nhận yêu cầu đầu tiên luôn là defining loader | Nó có thể ủy quyền; loader cha mới định nghĩa lớp |
| `Class.getClassLoader()` trả về initiating loader | API này trả về defining loader |
| Hai lớp cùng tên chắc chắn là cùng kiểu | Danh tính còn phụ thuộc defining loader |
| Hai lớp cùng package luôn chia sẻ package-private access | Runtime package còn phụ thuộc defining loader |
| Parent-first nghĩa parent nhìn thấy mọi lớp của child | Delegation mặc định đi từ child lên parent; parent không tự động tìm ngược xuống child |
| Child A có thể tự động dùng lớp riêng của child B | Các sibling loader thường có namespace riêng |
| Nạp được lớp nghĩa là truy cập được lớp | Java access và module exports/opens vẫn có thể chặn truy cập |
| TCCL là loader đã định nghĩa lớp đang chạy | TCCL là loader gắn với luồng hiện tại để thư viện dùng khi cần tìm lớp/tài nguyên theo ngữ cảnh |
| `null` từ `getClassLoader()` nghĩa là lớp không có loader | `null` biểu diễn bootstrap loader |

## 14. Tự kiểm tra kiến thức

1. Defining loader khác initiating loader như thế nào?
2. Nếu `AppClassLoader` ủy quyền cho parent và parent định nghĩa lớp thành công, loader nào là defining loader và loader nào có thể là initiating loader?
3. Vì sao `Class.getClassLoader()` không thể dùng để liệt kê mọi initiating loader?
4. Danh tính của một lớp trong JVM được xác định bởi những yếu tố nào?
5. Vì sao hai lớp cùng tên package nhưng do hai loader khác nhau có thể không truy cập package-private của nhau?
6. Trong mô hình parent-first, child nhìn thấy parent và sibling như thế nào? Parent có tự động nhìn thấy child không?
7. Phân biệt loadability, linkage, Java access và module access.
8. TCCL giải quyết nhu cầu nào trong framework hoặc `ServiceLoader`?
9. Nguyên nhân phổ biến của lỗi `X cannot be cast to X` là gì?
10. Cần kiểm tra những loại tham chiếu nào khi một class loader cũ không được giải phóng?

## 15. Ghi nhớ

Defining loader tạo định nghĩa lớp và là một phần của class identity; initiating loader là loader đã khởi phát yêu cầu nạp, kể cả khi nó ủy quyền cho loader khác. Trong parent-first delegation, child thường nhìn thấy lớp do parent cung cấp, còn parent và sibling không tự động nhìn thấy lớp riêng của child khác. Danh tính kiểu, runtime package, quyền truy cập module và TCCL đều ảnh hưởng đến việc một lớp có thể được tìm thấy, liên kết và sử dụng qua ranh giới loader hay không. Khi điều tra, hãy xác định defining loader ở cả hai phía trước khi kết luận hai lớp cùng tên là cùng một kiểu.
