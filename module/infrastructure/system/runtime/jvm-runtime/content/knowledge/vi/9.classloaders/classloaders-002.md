# Định danh kiểu theo tên nhị phân và bộ nạp định nghĩa

## Mục tiêu bài học

Trong Java, hai lớp có cùng tên đầy đủ vẫn có thể là hai kiểu khác nhau. Điều này thường xuất hiện khi ứng dụng dùng plugin, application server, framework có class loader riêng hoặc nạp nhiều phiên bản thư viện trong cùng một tiến trình. Nếu chỉ nhìn tên lớp trong log, bạn có thể không hiểu vì sao phép ép kiểu thất bại hoặc vì sao một phương thức nhận tham số có tên kiểu giống hệt nhưng vẫn báo lỗi liên kết.

JVM xác định danh tính của một lớp thông thường bằng **tên nhị phân (binary name) kết hợp với defining class loader** — bộ nạp trực tiếp định nghĩa lớp đó. Bài học này giải thích quy tắc này, phân biệt defining loader với initiating loader và chỉ ra ảnh hưởng của nó đến ép kiểu, package, mảng, lời gọi phương thức và ranh giới plugin.

Sau bài học, bạn có thể:

- Phát biểu và áp dụng quy tắc định danh kiểu của JVM.
- Phân biệt binary name, defining class loader và initiating class loader.
- Giải thích lỗi `ClassCastException` có cùng tên lớp ở hai phía.
- Xác định defining loader bằng Java API.
- Hiểu ảnh hưởng của loader đến runtime package, truy cập package-private và kiểu mảng.
- Nhận diện loading constraint và lỗi liên kết do các loader không thống nhất kiểu.
- Thiết kế ranh giới API chia sẻ giữa host và plugin để tránh tạo bản sao kiểu ngoài ý muốn.

## 1. Tên lớp chưa đủ để xác định một kiểu

Trong mã nguồn, bạn thường nhận diện lớp bằng tên đầy đủ, ví dụ `com.example.Message`. Tên này là **binary name** của lớp. Tuy nhiên, trong một JVM có nhiều class loader, mỗi loader có thể định nghĩa một lớp cùng binary name.

Quy tắc định danh kiểu của JVM là:

\[
\text{Class identity} = (\text{binary name},\ \text{defining class loader})
\]

Ví dụ:

```text
com.example.Message được định nghĩa bởi PluginLoader-A
com.example.Message được định nghĩa bởi PluginLoader-B
```

Hai lớp trên có cùng binary name nhưng defining loader khác nhau, vì vậy JVM xem chúng là hai kiểu riêng biệt. Một object được tạo từ định nghĩa thứ nhất không tự động trở thành instance của định nghĩa thứ hai.

Điều này khác với việc cùng một lớp được nhiều thành phần yêu cầu sử dụng. Nếu nhiều loader cùng yêu cầu `java.lang.String`, cơ chế ủy quyền thường đưa yêu cầu về bootstrap loader; chỉ một định nghĩa bootstrap được dùng. Số loader đã yêu cầu lớp không phải số định nghĩa lớp.

### 1.1. Binary name là gì?

Binary name là tên lớp dùng trong API Java và trong tham chiếu kiểu ở runtime, ví dụ:

| Khai báo | Binary name |
|---|---|
| `package com.example; class Message {}` | `com.example.Message` |
| `package com.example; class Outer { class Inner {} }` | `com.example.Outer$Inner` |
| Lớp không thuộc package, `class Main {}` | `Main` |

Trong class file, tên lớp thường được lưu trong internal form với dấu `/` thay cho dấu `.` — chẳng hạn `com/example/Message`. Khi dùng `Class.forName`, `Class.getName` hoặc `ClassLoader.loadClass`, bạn thường làm việc với binary name có dấu chấm.

Tên lớp giống nhau không có nghĩa bytecode giống nhau. Hai JAR có thể chứa hai phiên bản khác nhau của `com.example.Message`; nếu hai defining loader khác nhau, JVM có thể giữ hai định nghĩa cùng lúc. Ngược lại, một defining loader không thể tùy ý định nghĩa hai lớp độc lập cùng binary name trong cùng namespace của nó; việc định nghĩa trùng thường dẫn đến `LinkageError`.

## 2. Defining loader và initiating loader

Hai khái niệm này cần được phân biệt khi đọc log hoặc điều tra class identity.

- **Initiating loader:** loader bắt đầu yêu cầu nạp một lớp, ví dụ loader mà ứng dụng truyền vào `Class.forName(name, initialize, loader)`.
- **Defining loader:** loader thực sự tạo định nghĩa lớp, thường thông qua `defineClass`. Đây là loader tham gia xác định class identity và được trả về bởi `Class.getClassLoader()`.

Với parent-first delegation, initiating loader có thể hỏi parent. Nếu parent tìm thấy lớp, parent trở thành defining loader; loader ban đầu chỉ là initiating loader cho yêu cầu đó.

```mermaid
sequenceDiagram
    participant App as Application loader
    participant Parent as Parent loader
    participant Boot as Bootstrap loader
    App->>App: loadClass("java.lang.String")
    App->>Parent: yêu cầu parent nạp lớp
    Parent->>Boot: tiếp tục ủy quyền
    Boot-->>Parent: định nghĩa String
    Parent-->>App: trả về Class của String
    Note over Boot: Defining loader
    Note over App: Initiating loader của yêu cầu ban đầu
```

Bootstrap loader không được biểu diễn bằng một đối tượng `ClassLoader` Java thông thường. Vì vậy, `Class.getClassLoader()` trả về `null` đối với lớp do bootstrap loader định nghĩa. `null` không có nghĩa lớp chưa được nạp.

### 2.1. Quan sát defining loader

Ví dụ:

```java
public class LoaderIdentity {
    private static void printLoader(Class<?> type) {
        ClassLoader definingLoader = type.getClassLoader();

        System.out.println("Class: " + type.getName());
        System.out.println("Defining loader: "
                + (definingLoader == null
                    ? "bootstrap (null)"
                    : definingLoader));
    }

    public static void main(String[] args) throws Exception {
        printLoader(String.class);
        printLoader(java.sql.Driver.class);
        printLoader(LoaderIdentity.class);
    }
}
```

Trên JDK 9 trở lên với cấu hình thông thường, `String` do bootstrap loader định nghĩa, `java.sql.Driver` thường do platform loader định nghĩa và `LoaderIdentity` thường do application/system loader định nghĩa. Chi tiết có thể thay đổi theo JVM, cấu hình module và cách chạy ứng dụng.

### 2.2. Một loader yêu cầu lớp không có nghĩa nó định nghĩa lớp

Có thể dùng `Class.forName` để minh họa initiating loader:

```java
ClassLoader system = ClassLoader.getSystemClassLoader();
Class<?> stringType = Class.forName("java.lang.String", false, system);

System.out.println(stringType == String.class); // true
System.out.println(stringType.getClassLoader()); // null: bootstrap
```

Lời gọi yêu cầu lớp thông qua system loader, nhưng parent delegation đưa việc định nghĩa `String` về bootstrap loader. Kết quả trả về vẫn là cùng đối tượng `Class` với `String.class`.

Khi điều tra, hãy ghi nhận cả loader bắt đầu yêu cầu và loader định nghĩa lớp. Chỉ ghi tên loader từ log hoặc chỉ nhìn classpath thường chưa đủ để giải thích class identity.

## 3. Hai lớp cùng tên có thể không ép kiểu được

Giả sử một plugin chứa `plugin.model.Message`. Host và plugin đều có thể nhìn thấy một lớp mang tên đó, nhưng nếu hai loader định nghĩa riêng, hai kiểu không tương thích.

Ví dụ lỗi thường được mô tả như sau:

```text
plugin.model.Message cannot be cast to plugin.model.Message
```

Thông báo trông có vẻ nghịch lý vì tên nguồn và đích giống nhau. Thực tế, một phía là `plugin.model.Message` do loader A định nghĩa, phía còn lại là lớp cùng tên do loader B định nghĩa.

### 3.1. Kiểm tra bằng đối tượng Class

Giả sử `plugin.jar` chứa lớp `demo.Message` và lớp này không nằm trên classpath của host. Ví dụ sau tạo hai loader độc lập để nạp cùng JAR:

Tạo file `plugin-src/demo/Message.java`:

```java
package demo;

public class Message {
    public Message() {
    }
}
```

Biên dịch và đóng gói:

```bash
javac -d plugin-classes plugin-src/demo/Message.java
jar --create --file plugin.jar -C plugin-classes .
```

Sau đó chạy host bên dưới từ thư mục chứa `plugin.jar`:

```java
import java.net.URL;
import java.net.URLClassLoader;
import java.nio.file.Path;

public class DuplicateTypeDemo {
    public static void main(String[] args) throws Exception {
        URL pluginUrl = Path.of("plugin.jar").toUri().toURL();
        ClassLoader parent = ClassLoader.getPlatformClassLoader();

        try (URLClassLoader loaderA = new URLClassLoader(
                     new URL[] { pluginUrl }, parent);
             URLClassLoader loaderB = new URLClassLoader(
                     new URL[] { pluginUrl }, parent)) {

            Class<?> typeA = Class.forName("demo.Message", true, loaderA);
            Class<?> typeB = Class.forName("demo.Message", true, loaderB);

            System.out.println(typeA.getName());
            System.out.println(typeB.getName());
            System.out.println(typeA == typeB); // false
            System.out.println(typeA.isAssignableFrom(typeB)); // false

            Object objectB = typeB.getDeclaredConstructor().newInstance();

            try {
                typeA.cast(objectB);
            } catch (ClassCastException e) {
                System.out.println("Different runtime types: " + e);
            }
        }
    }
}
```

Ví dụ cần JDK 9 trở lên vì dùng `ClassLoader.getPlatformClassLoader()`. Parent là platform loader để hai loader con không lấy `demo.Message` từ application classpath. `URLClassLoader` dùng parent-first, nhưng parent không có lớp plugin nên mỗi loader con tự định nghĩa một bản.

Kết quả quan trọng:

- `typeA.getName()` và `typeB.getName()` giống nhau.
- `typeA == typeB` là `false` vì hai đối tượng `Class` đại diện hai định nghĩa khác nhau.
- `typeA.isAssignableFrom(typeB)` là `false` vì kiểu B không phải kiểu con hoặc cùng kiểu với A.
- `typeA.cast(objectB)` ném `ClassCastException`.

Đóng hai `URLClassLoader` giải phóng tài nguyên JAR mà chúng quản lý. Các biến `typeA`, `typeB` và `objectB` vẫn còn tham chiếu trong phạm vi phương thức; sau khi không còn được giữ, loader mới có thể đủ điều kiện cho class unloading trong một chu kỳ GC phù hợp.

### 3.2. instanceof và cast dùng class identity

`instanceof`, phép ép kiểu và `Class.isInstance` đều dựa trên quan hệ kiểu runtime. Nếu object được tạo từ định nghĩa của loader B, nó không phải instance của cùng binary name do loader A định nghĩa.

Khi mã nguồn có thể tham chiếu cả hai kiểu qua các API reflection, dùng:

```java
boolean compatible = typeA.isInstance(objectB);
```

Kết quả tương đương phép kiểm tra `instanceof` đối với đối tượng và `Class` đích, nhưng không cần lớp phải có mặt như kiểu compile-time trong host.

## 4. Ảnh hưởng đến mảng và kiểu phần tử

Mảng cũng là kiểu trong JVM. Danh tính kiểu mảng phụ thuộc vào kiểu thành phần và số chiều. Vì vậy, nếu hai loader định nghĩa hai kiểu `demo.Message` khác nhau, các kiểu mảng tương ứng cũng khác nhau:

```text
demo.Message[] do Loader-A định nghĩa component type
demo.Message[] do Loader-B định nghĩa component type
```

Hai mảng có cùng tên hiển thị nhưng không thể gán qua lại chỉ vì binary name của phần tử giống nhau. Mảng reference giữ kiểu thành phần runtime và JVM kiểm tra kiểu khi ghi phần tử.

Ví dụ reflection:

```java
Class<?> arrayA = java.lang.reflect.Array
        .newInstance(typeA, 0).getClass();
Class<?> arrayB = java.lang.reflect.Array
        .newInstance(typeB, 0).getClass();

System.out.println(arrayA.getName()); // [Ldemo.Message;
System.out.println(arrayB.getName()); // [Ldemo.Message;
System.out.println(arrayA == arrayB); // false
```

Tên mảng giống nhau nhưng component type khác nhau, nên class identity của hai kiểu mảng cũng khác nhau. Với mảng kiểu nguyên thủy như `int[]`, kiểu thành phần là primitive và không phụ thuộc custom class loader.

Các kiểu nguyên thủy như `int`, `long` hoặc `boolean` không được định nghĩa bởi class loader. `int.class.getClassLoader()` trả về `null`; các primitive type có danh tính duy nhất trong JVM.

## 5. Runtime package cũng phụ thuộc defining loader

Java có quy tắc truy cập package-private: một thành viên hoặc lớp không `public` có thể được truy cập từ các lớp trong cùng runtime package theo điều kiện ngôn ngữ và JVM. Runtime package không chỉ được xác định bằng chuỗi tên package; nó gắn với **tên package và defining loader**.

Vì vậy:

```text
com.example.Helper do Loader-A định nghĩa
com.example.Service do Loader-B định nghĩa
```

Mặc dù cả hai có cùng tên package `com.example`, chúng thuộc hai runtime package khác nhau. Thành viên package-private của `Helper` không tự động được `Service` truy cập.

Điều này thường gây bất ngờ trong plugin hoặc framework khi các lớp cùng package name nhưng bị chia sang nhiều loader. Lỗi có thể xuất hiện dưới dạng `IllegalAccessError`, `IllegalAccessException` trong reflection hoặc lỗi truy cập khác tùy đường gọi.

Từ Java 9, module system bổ sung các quy tắc readability, exports và opens. Module không thay thế quy tắc defining loader của runtime package; ứng dụng cần đáp ứng cả điều kiện package/loader lẫn điều kiện truy cập module khi áp dụng.

## 6. Kiểu trong chữ ký phương thức và loading constraints

Class identity ảnh hưởng đến kiểu tham số, kiểu trả về, trường và interface mà các lớp trao đổi với nhau. Hai API cùng hiển thị tên `com.example.Message` nhưng được định nghĩa bởi hai loader khác nhau không phải cùng một kiểu trong chữ ký runtime.

Ví dụ, host có thể khai báo:

```java
package host.api;

public interface Plugin {
    void accept(com.example.Message message);
}
```

Nếu plugin được biên dịch với một bản `com.example.Message` khác và loader của plugin định nghĩa bản đó độc lập, việc kết nối implementation với API host có thể thất bại. JVM có cơ chế **loading constraints** để buộc một số tên kiểu xuất hiện trong các ràng buộc liên kết giữa phương thức phải được phân giải nhất quán. Khi các loader cố gắng gán hai định nghĩa khác nhau cho một kiểu bị ràng buộc, JVM có thể ném `LinkageError` với thông báo liên quan đến loader constraint violation.

Loading constraint giúp bảo vệ tính nhất quán của chữ ký phương thức qua ranh giới loader. Nó không tự động hợp nhất hai lớp cùng tên thành một kiểu. Kiến trúc ứng dụng vẫn phải quyết định loader nào sở hữu các API chia sẻ.

### 6.1. Lỗi thường gặp ở ranh giới loader

| Triệu chứng | Nguyên nhân có thể có |
|---|---|
| `ClassCastException: X cannot be cast to X` | Object và kiểu đích có cùng binary name nhưng defining loader khác nhau |
| `LinkageError: loader constraint violation` | Hai loader phân giải một kiểu trong chữ ký liên kết thành các định nghĩa không tương thích |
| `IllegalAccessError` với lớp cùng package | Các lớp có cùng package name nhưng khác defining loader nên không cùng runtime package; cũng cần kiểm tra access flags và module |
| `NoSuchMethodError` | Chữ ký phương thức runtime khác chữ ký mà caller đã biên dịch hoặc kiểu tham số được phân giải khác |
| `ClassNotFoundException` | Loader được dùng không tìm thấy binary name trong nguồn của nó hoặc chuỗi parent |
| `NoClassDefFoundError` | Lớp cần thiết không sẵn có khi liên kết/sử dụng hoặc initialization trước đó thất bại |

Không phải mọi `NoSuchMethodError` đều do class loader; thay đổi phiên bản thư viện cũng là nguyên nhân phổ biến. Hãy xác định defining loader của lớp caller, lớp khai báo phương thức và các kiểu trong descriptor.

## 7. Parent-first, child-first và vùng chia sẻ API

Chiến lược delegation quyết định loader nào có cơ hội định nghĩa lớp. Với parent-first mặc định, loader con hỏi parent trước. Nếu parent đã định nghĩa API chia sẻ, cả host và plugin có thể nhận cùng một `Class` object cho API đó.

Với child-first, loader con ưu tiên tìm lớp trong nguồn riêng trước khi hỏi parent. Chiến lược này hữu ích khi plugin cần phiên bản thư viện riêng, nhưng nếu áp dụng lên API giao tiếp giữa host và plugin, mỗi bên có thể nhận một định nghĩa khác nhau.

Một kiến trúc plugin thường chia lớp thành hai nhóm:

- **API chia sẻ:** interface, DTO hoặc kiểu giao tiếp mà host và plugin cùng sử dụng. Những kiểu này nên do một loader chung (thường là parent/host API loader) định nghĩa.
- **Implementation riêng:** thư viện nội bộ của plugin, có thể được định nghĩa bởi loader riêng để cô lập phiên bản.

```mermaid
flowchart TD
    H["Host application"] --> API["Shared API loader\nPlugin, Message, Service"]
    P1["Plugin A loader"] --> API
    P2["Plugin B loader"] --> API
    P1 --> A["Plugin A implementation\nLibrary version A"]
    P2 --> B["Plugin B implementation\nLibrary version B"]
```

Sơ đồ minh họa các plugin dùng chung một định nghĩa API từ parent, trong khi implementation và dependency nội bộ có namespace riêng. Trong thực tế, custom loader cần định tuyến package có chủ đích; chỉ đổi toàn bộ loader sang child-first có thể phá vỡ ranh giới kiểu.

### 7.1. Quy tắc thiết kế ranh giới plugin

1. Xác định rõ package nào thuộc API chia sẻ và package nào thuộc implementation riêng.
2. Đảm bảo host và plugin nhìn thấy cùng defining loader cho các kiểu trao đổi qua interface.
3. Không đóng gói một bản sao API host vào JAR plugin nếu loader có thể định nghĩa nó độc lập.
4. Nếu plugin cần thư viện riêng, cô lập các package đó khỏi API chia sẻ bằng quy tắc delegation rõ ràng.
5. Tránh truyền đối tượng implementation nội bộ qua ranh giới loader; chuyển đổi sang DTO/API được chia sẻ.
6. Khi unload plugin, xóa callback, cache, ThreadLocal, TCCL và task có thể giữ loader cũ.

## 8. Quan sát class identity bằng Java API

Một số API hữu ích:

| API | Câu hỏi trả lời |
|---|---|
| `Class.getName()` | Binary name của kiểu là gì? |
| `Class.getClassLoader()` | Loader nào trực tiếp định nghĩa lớp? `null` biểu thị bootstrap |
| `Class.getModule()` | Lớp thuộc module nào? |
| `Class.getPackageName()` | Tên package của lớp là gì? |
| `Class.isInstance(object)` | Object có phải instance của kiểu này theo identity runtime không? |
| `Class.isAssignableFrom(other)` | Kiểu `other` có thể gán cho biến kiểu hiện tại không? |
| `Class.cast(object)` | Kiểm tra và ép object sang kiểu này, ném `ClassCastException` nếu không tương thích |
| `Class.forName(name, initialize, loader)` | Yêu cầu nạp lớp qua loader được chỉ định; defining loader có thể là parent |

Ví dụ hàm in danh tính:

```java
static void describe(Class<?> type) {
    ClassLoader loader = type.getClassLoader();
    System.out.printf(
            "name=%s, loader=%s, module=%s, package=%s%n",
            type.getName(),
            loader == null ? "bootstrap" : loader,
            type.getModule(),
            type.getPackageName());
}
```

Khi so sánh hai kiểu, đừng chỉ so sánh `getName()`. Hãy so sánh trực tiếp hai đối tượng `Class` bằng `==`, xem defining loader và kiểm tra `isAssignableFrom`:

```java
if (typeA != typeB) {
    System.out.println("The classes have different runtime identities");
    System.out.println("A loader: " + typeA.getClassLoader());
    System.out.println("B loader: " + typeB.getClassLoader());
}
```

Không dựa vào `toString()` hoặc tên hiển thị của loader để kết luận hai loader là cùng một instance. Hai loader có thể cùng lớp implementation và cùng tên mô tả nhưng là hai đối tượng khác nhau.

## 9. Quy trình điều tra lỗi cùng tên nhưng khác kiểu

Khi gặp `ClassCastException`, `LinkageError` hoặc lỗi truy cập ở môi trường plugin, hãy điều tra theo thứ tự:

1. **Ghi binary name đầy đủ.** Lấy tên của lớp nguồn và lớp đích từ stack trace hoặc API.
2. **Lấy defining loader.** In `object.getClass().getClassLoader()` và `Target.class.getClassLoader()` hoặc loader từ `Class<?>` tương ứng.
3. **So sánh Class object.** Dùng `==`, `isAssignableFrom` và `isInstance` để xác nhận quan hệ kiểu.
4. **Xác định initiating loader.** Kiểm tra loader được truyền cho `Class.forName`, `loadClass`, `ServiceLoader` hoặc framework.
5. **Kiểm tra delegation.** Xác định parent-first hay child-first và package nào được định tuyến qua loader riêng.
6. **Kiểm tra nguồn bytecode.** Tìm JAR hoặc thư mục cung cấp từng định nghĩa; dùng log class loading để đối chiếu nguồn thực tế.
7. **Kiểm tra chữ ký và loading constraints.** Nếu lỗi liên quan invoke/interface hoặc method descriptor, xem kiểu tham số và kiểu trả về ở cả hai phía.
8. **Kiểm tra runtime package và module.** Với lỗi truy cập, so sánh package name, defining loader, module readability, exports và opens.
9. **Sửa ranh giới sở hữu kiểu.** Đưa API chia sẻ về loader chung hoặc chuyển dữ liệu qua DTO/API ổn định.

Trên JDK 9 trở lên, bật log nạp lớp:

```bash
java -Xlog:class+load=info -jar app.jar
```

Với JDK 8, dùng:

```bash
java -verbose:class -jar app.jar
```

Log giúp xác định lớp đến từ JAR/module nào và loader nào định nghĩa nó. Nếu có nhiều bản cùng tên, hãy ghép thông tin log với `Class.getClassLoader()` tại đúng điểm xảy ra lỗi.

## 10. Các ngộ nhận cần tránh

- **“Tên đầy đủ giống nhau thì là cùng kiểu.”** JVM còn xét defining loader.
- **“Loader gọi `loadClass` là loader định nghĩa lớp.”** Parent có thể định nghĩa lớp sau khi nhận ủy quyền.
- **“Hai loader có cùng tên là một loader.”** Cần so sánh instance loader thực tế.
- **“Đưa cùng JAR vào classpath hai lần tạo hai định nghĩa.”** Một defining loader thường chỉ có một định nghĩa cho một binary name; cần namespace loader khác nhau để có hai định nghĩa độc lập.
- **“`ClassCastException` cùng tên là lỗi compiler.”** Đây thường là dấu hiệu cần kiểm tra class identity và ranh giới loader.
- **“Cùng package name thì truy cập package-private được.”** Runtime package còn phụ thuộc defining loader.
- **“Module là thành phần thứ ba trong công thức class identity.”** Quy tắc identity của lớp thông thường dựa trên binary name và defining loader; module bổ sung quy tắc tổ chức và truy cập.
- **“Đóng loader sẽ làm mọi object của plugin biến mất.”** Loader và lớp chỉ được thu hồi khi không còn tham chiếu giữ chúng và GC thực hiện unloading phù hợp.

## 11. Bài thực hành

Thực hành với JDK 17 hoặc mới hơn:

1. Tạo `demo.Message` trong thư mục plugin, biên dịch và đóng gói thành `plugin.jar`.
2. Tạo hai `URLClassLoader` độc lập cùng trỏ đến JAR, dùng platform loader làm parent.
3. Nạp `demo.Message` qua từng loader bằng `Class.forName`.
4. In `getName()` và `getClassLoader()` của hai kiểu. Xác nhận tên giống nhau nhưng `Class` object khác nhau.
5. Tạo object bằng constructor reflection của loader B rồi thử `typeA.cast(objectB)`. Ghi nhận `ClassCastException`.
6. Tạo `Message[]` cho mỗi component type bằng `Array.newInstance`; so sánh hai đối tượng `Class` đại diện kiểu mảng.
7. Tạo thêm một lớp API nằm trên classpath của host. Nạp lớp đó qua một loader con parent-first và xác nhận defining loader là parent nếu parent đã tìm thấy lớp.
8. Đóng loader, bỏ toàn bộ tham chiếu đến `Class`, instance và loader; quan sát class unloading bằng log nếu JVM thực hiện GC phù hợp.

Khi hoàn thành, hãy giải thích được vì sao tên giống nhau chưa đủ để ép kiểu, tại sao API chia sẻ cần một defining loader chung và vì sao đóng JAR chưa đồng nghĩa lớp đã được dỡ.

## Ghi nhớ

Danh tính của một lớp JVM thông thường được xác định bởi binary name và defining class loader. Initiating loader chỉ là loader bắt đầu yêu cầu; parent có thể trở thành defining loader nhờ delegation. Hai định nghĩa cùng tên từ hai loader khác nhau là hai kiểu riêng, kéo theo khác biệt trong cast, `instanceof`, mảng, runtime package và chữ ký phương thức. Để host và plugin trao đổi an toàn, hãy đặt API chia sẻ dưới một loader chung, cô lập implementation riêng và kiểm tra defining loader khi điều tra lỗi.
