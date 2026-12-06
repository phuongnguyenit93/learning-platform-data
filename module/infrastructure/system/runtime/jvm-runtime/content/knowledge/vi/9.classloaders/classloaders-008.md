# Vì sao hai lớp cùng tên vẫn có thể không ép kiểu được

Trong Java, tên lớp giống nhau và thậm chí bytecode giống hệt nhau vẫn chưa đủ để hai đối tượng có cùng kiểu runtime. Với một class hoặc interface thông thường, **định danh kiểu runtime được xác định bởi tên nhị phân (binary name) và defining class loader**. Nếu hai class loader khác nhau cùng định nghĩa một lớp `com.example.Message`, JVM xem đó là hai kiểu khác nhau.

Đây là nguyên nhân của lỗi khó hiểu như `com.example.Message cannot be cast to com.example.Message`: thông báo hiển thị cùng một tên ở hai phía, nhưng hai tên đó thuộc hai class identity khác nhau. Hiểu quy tắc này đặc biệt quan trọng khi làm việc với plugin, application server, framework có class loader riêng, hot reload, module runtime và thư viện được nạp động.

## 1. Tên lớp không phải toàn bộ định danh kiểu

Trong mã nguồn, lập trình viên thường nhận diện kiểu qua tên như `String`, `Message` hoặc `com.example.api.Message`. Khi JVM chạy, một class hoặc interface còn gắn với class loader đã **định nghĩa** nó.

Với reference type thông thường, có thể ghi nhớ quy tắc:

```text
Runtime class identity = (binary name, defining class loader)
```

Ví dụ, hai class identity sau khác nhau:

```text
("com.example.api.Message", PluginClassLoader-A)
("com.example.api.Message", PluginClassLoader-B)
```

Ngay cả khi hai class loader đọc cùng một file `Message.class`, cùng phiên bản JAR và cùng bytecode, kết quả vẫn là hai kiểu khác nhau nếu mỗi loader tự định nghĩa class đó.

Điều này cũng áp dụng cho interface. Một class triển khai `com.example.api.Plugin` do loader A định nghĩa không tự động được coi là triển khai một interface cùng tên do loader B định nghĩa. Tương thích kiểu được xác định bởi class identity, không phải phép so sánh chuỗi tên.

### 1.1 Cùng tên, cùng loader

Nếu cùng một defining class loader đã nạp `com.example.api.Message`, các lần yêu cầu nạp lớp đó thường trả về cùng một `Class<?>` object. JVM không tạo một class identity mới mỗi khi một class được tham chiếu.

Vì vậy, chỉ có hai JAR chứa cùng một file `.class` trong class path chưa chắc tạo ra lỗi ép kiểu. Nếu một class loader duy nhất tìm thấy tên lớp ở một vị trí theo thứ tự tìm kiếm của nó, loader đó thường định nghĩa một phiên bản được chọn. Lỗi identity thường xuất hiện khi có nhiều loader độc lập cùng định nghĩa tên lớp đó.

### 1.2 Cùng bytecode, khác defining loader

Giả sử hai plugin được nạp độc lập. Mỗi plugin có một bản sao của `com.example.api.Message`:

```text
Plugin A                         Plugin B
  Message.class                    Message.class
       |                                |
       v                                v
PluginClassLoader-A              PluginClassLoader-B
       |                                |
       v                                v
Message identity A               Message identity B
```

Hai lớp có thể có cùng binary name, field, method, constructor và bytecode. Nhưng defining loader khác nhau nên `Message identity A` không phải `Message identity B`.

## 2. Phân biệt defining loader và initiating loader

Một class loader có thể yêu cầu nạp một lớp nhưng không tự định nghĩa lớp đó. Theo cơ chế delegation, loader con có thể hỏi loader cha trước. Nếu loader cha tìm thấy và định nghĩa lớp, loader con chỉ là **initiating loader** cho lần nạp đó; **defining loader** vẫn là loader cha.

Ví dụ:

```text
ApplicationClassLoader yêu cầu com.example.api.Message
                |
                v
          Parent loader
                |
       định nghĩa Message
                |
                v
Class identity = (com.example.api.Message, Parent loader)
```

Khi gọi `Message.class.getClassLoader()`, kết quả là defining loader. Nó không nhất thiết là loader ban đầu nhận yêu cầu nạp lớp.

### 2.1 Cơ chế parent-first phổ biến

Triển khai `ClassLoader.loadClass()` mặc định thường theo mô hình parent-first:

1. Kiểm tra lớp đã được loader này nạp trước đó chưa (`findLoadedClass`).
2. Nếu chưa, yêu cầu parent loader nạp lớp.
3. Nếu parent không tìm thấy, loader hiện tại thử tìm và định nghĩa lớp bằng `findClass()`.
4. Nếu không loader nào tìm thấy, việc nạp lớp thất bại với `ClassNotFoundException`.

Đây là mô hình phổ biến, nhưng một số hệ thống plugin hoặc application server dùng child-first hoặc quy tắc ưu tiên riêng cho một số package. Quy tắc cụ thể quyết định lớp nào được định nghĩa và chia sẻ giữa các thành phần.

### 2.2 Parent-first giúp chia sẻ API

Một kiến trúc plugin thường đặt API chung ở loader cha và mã triển khai riêng ở loader con:

```text
                 Parent / Application loader
                 ----------------------------
                 com.example.spi.Plugin
                 com.example.api.Message
                         ^       ^
                         |       |
             ------------+       +------------
             |                               |
       Plugin loader A                 Plugin loader B
       implementation A                implementation B
```

Hai plugin có thể có implementation riêng, nhưng cùng nhìn thấy một `Plugin` interface và một `Message` DTO do parent loader định nghĩa. Khi đó, object từ plugin A có thể được truyền qua API chung sang code chạy ở plugin B nếu nó thực sự tuân thủ cùng interface/type identity.

Nếu mỗi plugin đóng gói thêm bản sao của API và child-first loader tự định nghĩa bản sao đó, ranh giới kiểu bị tách đôi. Một object có thể bị từ chối khi ép sang interface cùng tên ở phía host.

## 3. Ví dụ thực tế: cùng tên `Message` nhưng không ép kiểu được

Giả sử `shared-api.jar` chứa class sau:

```java
package example.api;

public final class Message {
    private final String text;

    public Message(String text) {
        this.text = text;
    }

    public String text() {
        return text;
    }
}
```

Chương trình sau nạp cùng class từ cùng JAR bằng hai `URLClassLoader` độc lập. Parent được đặt là `null`, nghĩa là hai loader dùng bootstrap loader làm parent và mỗi loader tự tìm class ứng dụng trong JAR:

```java
import java.net.URL;
import java.net.URLClassLoader;
import java.nio.file.Path;

public class LoaderIdentityDemo {
    public static void main(String[] args) throws Exception {
        URL jar = Path.of("shared-api.jar").toUri().toURL();

        try (URLClassLoader loaderA = new URLClassLoader(new URL[]{jar}, null);
             URLClassLoader loaderB = new URLClassLoader(new URL[]{jar}, null)) {

            Class<?> typeA = Class.forName("example.api.Message", true, loaderA);
            Class<?> typeB = Class.forName("example.api.Message", true, loaderB);

            Object valueA = typeA.getConstructor(String.class).newInstance("hello");

            System.out.println(typeA.getName().equals(typeB.getName())); // true
            System.out.println(typeA == typeB);                          // false
            System.out.println(typeB.isInstance(valueA));                // false

            typeB.cast(valueA); // ClassCastException
        }
    }
}
```

Kết quả ba dòng đầu là `true`, `false`, `false`. Dòng cuối ném `ClassCastException`, dù `typeA.getName()` và `typeB.getName()` giống nhau. Lý do là:

- `typeA` được định nghĩa bởi `loaderA`.
- `typeB` được định nghĩa bởi `loaderB`.
- `valueA` là instance của `typeA`, không phải `typeB`.

Đóng `URLClassLoader` giải phóng tài nguyên JAR mà loader quản lý; việc đóng loader không có nghĩa class lập tức bị unload. Class unloading chỉ có thể xảy ra khi defining loader và các class/object liên quan không còn reachable, và GC thực hiện việc thu hồi phù hợp.

## 4. Vì sao thông báo lỗi có thể ghi cùng tên ở hai phía?

Một `ClassCastException` có thể hiển thị:

```text
class example.api.Message cannot be cast to class example.api.Message
```

Thông báo tập trung vào tên lớp để con người nhận diện. Nó không nhất thiết in đầy đủ defining loader ở dạng dễ đọc. Trên một số phiên bản Java, phần mô tả có thể kèm module hoặc thông tin loader, nhưng không nên dựa vào định dạng thông báo để chẩn đoán.

Khi hai class có cùng tên nhưng khác loader, phép so sánh sau vẫn trả về `false`:

```java
typeA == typeB
```

Và các phép kiểm tra runtime cũng phản ánh identity khác nhau:

```java
typeB.isInstance(valueA); // false
typeB.isAssignableFrom(typeA); // false
```

`Class.cast()` ném `ClassCastException` nếu object không phải instance của class/interface đích theo quan hệ kiểu runtime. `instanceof` cũng trả về `false` trong tình huống tương ứng; nó không so sánh tên lớp bằng chuỗi.

## 5. Runtime package cũng phụ thuộc defining loader

Một hệ quả ít được chú ý là hai lớp cùng tên package nhưng do hai loader định nghĩa không nhất thiết thuộc cùng một **runtime package**.

Trong Java, runtime package được xác định bởi tên package và defining class loader. Vì vậy:

```text
("com.example.internal", Loader-A)
("com.example.internal", Loader-B)
```

là hai runtime package khác nhau, dù cả hai đều có tên source package `com.example.internal`.

Điều này ảnh hưởng tới quyền truy cập package-private. Một class có thể nhìn thấy tên package giống class khác nhưng vẫn không truy cập được thành viên không có modifier `public`, `protected` hoặc `private` theo cách mong đợi, bởi chúng không thuộc cùng runtime package.

Ví dụ, `A` và `B` cùng khai báo `package com.example.internal;` nhưng được hai loader định nghĩa. Nếu `A` gọi constructor hoặc method package-private của `B`, việc truy cập có thể thất bại với `IllegalAccessError` hoặc lỗi truy cập liên quan, tùy tình huống liên kết và module. Chỉ trùng dòng `package` trong source không tạo ra cùng runtime package.

## 6. Array type cũng mang identity của component type

Kiểu mảng tham chiếu phụ thuộc vào kiểu phần tử. Nếu hai loader định nghĩa hai `Message` khác identity, thì `Message[]` được tạo từ hai kiểu đó cũng là hai kiểu mảng khác nhau.

Ví dụ:

```java
Object arrayA = java.lang.reflect.Array.newInstance(typeA, 1);
Object arrayB = java.lang.reflect.Array.newInstance(typeB, 1);

System.out.println(arrayA.getClass() == arrayB.getClass()); // false
System.out.println(arrayB.getClass().isInstance(arrayA));   // false
```

Với mảng reference, identity của kiểu mảng được xác định từ kiểu component và số chiều. Do đó, bọc một class trong array không giải quyết được xung đột class loader.

## 7. Khi nào xung đột class loader xuất hiện?

Các tình huống phổ biến gồm:

- **Plugin architecture:** mỗi plugin có class loader riêng và đóng gói bản sao của API hoặc DTO dùng chung.
- **Application server:** nhiều ứng dụng web được cô lập bằng class loader riêng nhưng cùng phụ thuộc một thư viện có phiên bản khác nhau.
- **Hot reload/dev tools:** mỗi lần reload tạo loader mới; object từ lần chạy cũ vẫn còn tham chiếu và được truyền sang code của lần chạy mới.
- **Shading/relocation không nhất quán:** thư viện được đóng gói lại, một số thành phần dùng bản relocated còn một số dùng bản gốc.
- **Reflection hoặc ServiceLoader:** framework nạp implementation qua context class loader khác với loader dùng để nạp API.
- **Thread context class loader:** một thư viện tìm provider/resource bằng loader của thread, trong khi kiểu API được nạp bởi loader khác.
- **Container hoặc module framework:** loader có chính sách parent-first/child-first khác nhau cho package hệ thống, ứng dụng và thư viện.

Một trường hợp đặc biệt là class loader leak. Loader cũ vẫn được giữ bởi thread, `ThreadLocal`, static registry, callback hoặc object sống lâu. Khi đó class của lần triển khai cũ không được unload; nếu ứng dụng tiếp tục tạo loader mới, số class identity cùng tên và metadata có thể tăng theo thời gian.

## 8. Class loader constraints và lỗi liên kết khác

Không phải mọi vấn đề class loader đều xuất hiện dưới dạng `ClassCastException`. JVM còn có **loader constraints** để bảo đảm tính nhất quán của kiểu trong những tình huống liên kết, đặc biệt khi các method có cùng chữ ký tương tác qua các class loader.

Ví dụ, một interface được định nghĩa bởi loader cha khai báo:

```java
package example.spi;

public interface Processor {
    example.api.Message process(example.api.Message input);
}
```

Nếu implementation được nạp bởi loader con nhưng loader con lại tự định nghĩa một bản `example.api.Message` khác với kiểu trong interface của parent, JVM có thể phát hiện xung đột khi resolve method hoặc kiểm tra override. Kết quả có thể là `LinkageError` với thông báo `loader constraint violation`.

Loader constraints không phải cơ chế hợp nhất hai class identity. Chúng buộc các kiểu xuất hiện ở một số vị trí liên kết phải nhất quán; nếu không thể thỏa mãn, liên kết thất bại thay vì cho phép một method override với kiểu tham số/giá trị trả về không tương thích.

Phân biệt các lỗi thường gặp:

| Lỗi | Ý nghĩa thường gặp |
|---|---|
| `ClassNotFoundException` | Một API nạp lớp theo yêu cầu không tìm thấy tên lớp. |
| `NoClassDefFoundError` | JVM cần một lớp đã được tham chiếu nhưng không thể định nghĩa hoặc sử dụng lớp đó; cũng có thể xuất hiện sau lỗi khởi tạo trước đó. |
| `ClassCastException` | Object không phải instance của kiểu đích theo class identity runtime. |
| `LinkageError: loader constraint violation` | Các kiểu được resolve qua những loader khác nhau vi phạm ràng buộc nhất quán khi liên kết. |
| `NoSuchMethodError` | Bytecode gọi method không tồn tại trong class được resolve lúc runtime, thường do khác phiên bản hoặc classpath. |
| `IllegalAccessError` | Liên kết truy cập thành viên hoặc lớp không được phép theo quy tắc truy cập runtime/module. |

## 9. Cách chẩn đoán hai lớp cùng tên nhưng không tương thích

### 9.1 In defining loader của hai kiểu

Khi có hai `Class<?>`, hãy so sánh tên và defining loader:

```java
static void describe(Class<?> type) {
    ClassLoader loader = type.getClassLoader();

    System.out.println("name   = " + type.getName());
    System.out.println("module = " + type.getModule());
    System.out.println("loader = " + (loader == null ? "bootstrap" : loader));
    System.out.println("loader identity = " +
            (loader == null ? "bootstrap" :
                    Integer.toHexString(System.identityHashCode(loader))));
}
```

`Class.getClassLoader()` trả về defining loader; với class do bootstrap loader định nghĩa, giá trị là `null`. `System.identityHashCode()` hữu ích để ghi log nhận diện loader, nhưng chỉ là dấu hiệu hỗ trợ vì hash có thể trùng; phép so sánh chính xác vẫn là `loaderA == loaderB`.

### 9.2 So sánh class identity và khả năng gán kiểu

```java
System.out.println(typeA.getName().equals(typeB.getName()));
System.out.println(typeA == typeB);
System.out.println(typeA.getClassLoader() == typeB.getClassLoader());
System.out.println(typeA.isAssignableFrom(typeB));
```

Nếu tên giống nhau nhưng `Class` object hoặc defining loader khác nhau, cần điều tra ranh giới loader trước khi sửa bằng cast hoặc reflection.

### 9.3 Xem nguồn class được nạp

Có thể ghi nhận `ProtectionDomain` và `CodeSource` để biết class đến từ JAR hoặc vị trí nào:

```java
var source = type.getProtectionDomain().getCodeSource();
System.out.println(source == null ? "unknown source" : source.getLocation());
```

`CodeSource` có thể là `null`, đặc biệt với một số class do bootstrap loader hoặc runtime định nghĩa. Nguồn file giống nhau cũng không chứng minh identity giống nhau; cùng JAR vẫn có thể được hai loader định nghĩa độc lập.

### 9.4 Bật log class loading

Trên HotSpot hiện đại, unified logging hỗ trợ theo dõi quá trình nạp lớp:

```bash
java -Xlog:class+load=info,class+unload=info -jar application.jar
```

Log có thể cho biết tên class, loader và nguồn nạp theo định dạng của phiên bản JVM. Khi điều tra hot reload hoặc plugin, so sánh log ở thời điểm tạo loader mới và thời điểm class cùng tên được nạp.

Các công cụ khác có thể giúp xem class loader tree hoặc thống kê class theo loader, tùy JDK và framework. Ví dụ, `jcmd <pid> VM.classloader_stats` có trên một số bản HotSpot; cần xác minh lệnh được runtime đang dùng hỗ trợ.

## 10. Thiết kế ranh giới plugin để tránh lỗi ép kiểu

Một quy tắc thiết kế hữu ích là: **các kiểu đi qua ranh giới giữa host và plugin phải được định nghĩa bởi một loader chung mà cả hai phía cùng sử dụng**.

Ví dụ kiến trúc:

```text
Host / Parent loader
  ├── Plugin SPI interfaces
  ├── Shared DTOs
  └── API contracts
        ▲                  ▲
        │                  │
Plugin loader A       Plugin loader B
  └── Implementation A   └── Implementation B
```

Các bước triển khai:

1. Đặt SPI interface và DTO dùng chung trong một JAR API được parent/application loader nạp.
2. Cấu hình plugin loader delegate các package API chung lên parent.
3. Chỉ để class implementation và thư viện riêng của plugin được child loader định nghĩa.
4. Không đóng gói bản sao API chung vào mỗi plugin nếu các object của API phải trao đổi trực tiếp giữa host và plugin.
5. Định nghĩa rõ kiểu dữ liệu qua biên: interface/DTO ổn định, primitive, `String`, byte array hoặc giao thức serialize khi cần cách ly mạnh.
6. Khi unload plugin, dừng thread, unregister listener, xóa `ThreadLocal`, đóng resource và loại bỏ tham chiếu tới class/loader cũ.

Nếu cần cô lập phiên bản thư viện hoàn toàn, có thể cho mỗi plugin giữ phiên bản riêng bên trong implementation, nhưng không để các kiểu riêng đó rò ra chữ ký API chung. Chuyển dữ liệu qua DTO/API do parent định nghĩa hoặc qua serialization boundary.

## 11. Những điều không nên dùng để kết luận class identity

| Dấu hiệu | Vì sao chưa đủ |
|---|---|
| Hai lớp có cùng `getName()` | `getName()` chỉ trả binary name; không bao gồm defining loader. |
| Hai class file có cùng checksum | Bytecode giống nhau vẫn có thể được định nghĩa bởi hai loader khác nhau. |
| Hai lớp đến từ cùng một JAR | Hai loader có thể đọc cùng URL và định nghĩa hai class identity. |
| Hai lớp có cùng package declaration | Runtime package còn phụ thuộc defining loader. |
| Hai class loader cùng là `URLClassLoader` | Cùng loại loader không có nghĩa là cùng instance loader. |
| Hai loader có cùng `toString()` hoặc identity hash | Chuỗi/hash chỉ hỗ trợ log; dùng `==` để so sánh loader object. |
| Ép kiểu bằng reflection | `Class.cast()` vẫn tuân thủ cùng quy tắc assignability của JVM. |

## 12. Những điểm cần ghi nhớ

- Với class/interface thông thường, runtime identity gồm binary name và defining class loader.
- Hai class loader có thể định nghĩa hai class cùng tên và cùng bytecode; JVM vẫn xem đó là hai kiểu khác nhau.
- Phân biệt initiating loader với defining loader: loader con có thể yêu cầu nạp nhưng parent mới là loader định nghĩa class.
- Parent-first delegation giúp chia sẻ API chung; child-first hoặc loader độc lập có thể tạo bản sao class identity.
- `ClassCastException` cùng tên ở hai phía thường là dấu hiệu cần kiểm tra defining loader và nguồn class.
- Runtime package cũng phụ thuộc defining loader; cùng tên package trong source không bảo đảm quyền truy cập package-private.
- Array type phụ thuộc identity của component type, nên mảng không tránh được xung đột loader.
- Loader constraints có thể làm liên kết thất bại với `LinkageError` khi kiểu trong method signature không nhất quán giữa các loader.
- Thiết kế plugin nên đặt SPI và DTO chung ở parent loader, giữ implementation riêng trong child loader và dọn tham chiếu khi unload.
- Chẩn đoán bằng `Class.getClassLoader()`, so sánh `Class` object, `CodeSource` và log `-Xlog:class+load` thay vì chỉ nhìn tên lớp.
