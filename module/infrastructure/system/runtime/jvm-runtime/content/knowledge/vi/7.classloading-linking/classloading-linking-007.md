# Ràng buộc nạp lớp khi các lớp có quan hệ kế thừa hoặc gọi nhau

Trong một ứng dụng Java đơn giản, các lớp thường được nạp bởi cùng một class loader nên quan hệ kế thừa và lời gọi phương thức diễn ra khá tự nhiên. Trong hệ thống plugin, application server hoặc môi trường có nhiều phiên bản thư viện, các lớp có thể đến từ những class loader khác nhau. Khi đó, hai lớp cùng tên chưa chắc là cùng một kiểu runtime.

JVM sử dụng **loading constraints (ràng buộc nạp lớp)** để bảo đảm các kiểu xuất hiện ở những ranh giới liên kết nhất định được nhìn nhận nhất quán. Ràng buộc này đặc biệt quan trọng khi một lớp con override phương thức của lớp cha, hoặc khi một lớp resolve phương thức/field được khai báo bởi lớp do loader khác định nghĩa. Nếu hai loader cung cấp hai định nghĩa khác nhau cho một kiểu mà JVM yêu cầu phải thống nhất, quá trình liên kết có thể thất bại với `LinkageError`.

## 1. Danh tính lớp phụ thuộc vào tên và defining class loader

### 1.1 Cùng tên không nhất thiết cùng kiểu

JVM xác định danh tính của một lớp thông thường bằng hai yếu tố:

- Tên nhị phân của lớp, ví dụ `com.acme.api.Message`.
- **Defining class loader**: class loader thực sự định nghĩa lớp đó.

Vì vậy, nếu hai loader khác nhau tự định nghĩa `com.acme.api.Message`, JVM tạo ra hai kiểu runtime khác nhau, dù hai file `.class` có cùng nội dung.

```java
Class<?> fromA = loaderA.loadClass("com.acme.api.Message");
Class<?> fromB = loaderB.loadClass("com.acme.api.Message");

System.out.println(fromA.getName().equals(fromB.getName())); // true
System.out.println(fromA == fromB);                          // có thể false
System.out.println(fromA.getClassLoader());
System.out.println(fromB.getClassLoader());
```

Nếu `fromA` và `fromB` là hai định nghĩa khác nhau, một instance của lớp thứ nhất không thể ép kiểu sang lớp thứ hai. Điều này giải thích một số lỗi `ClassCastException` có thông báo tên lớp giống nhau ở cả hai phía.

### 1.2 Defining loader và initiating loader

Hai vai trò loader cần được phân biệt:

| Vai trò | Ý nghĩa |
|---|---|
| Defining loader | Loader đã gọi cơ chế định nghĩa và tạo định nghĩa runtime của lớp. Nó quyết định namespace và danh tính kiểu. |
| Initiating loader | Loader đã khởi phát yêu cầu nạp lớp. Nó có thể tự định nghĩa lớp hoặc ủy quyền cho loader khác. |

Ví dụ, loader con yêu cầu `java.lang.String` và ủy quyền cho bootstrap loader. Loader con là initiating loader trong yêu cầu đó, còn bootstrap loader là defining loader. Khi gọi `Class.getClassLoader()`, chương trình quan sát defining loader; với lớp do bootstrap loader định nghĩa, kết quả là `null`.

Một lớp được định nghĩa bởi parent vẫn có thể được nhiều loader con khởi phát yêu cầu và sử dụng chung. Điều này khác với trường hợp mỗi loader con tự định nghĩa một bản sao cùng tên.

Khi định nghĩa lớp con, class loader của lớp con cũng khởi phát việc nạp superclass trực tiếp và các superinterface. Loader đó có thể ủy quyền cho parent, nên lớp con do child loader định nghĩa kế thừa một lớp cha do parent loader định nghĩa là tình huống bình thường. JVM không yêu cầu toàn bộ cây kế thừa phải có cùng defining loader; yêu cầu nhất quán tập trung vào danh tính các kiểu ở những ranh giới liên kết cụ thể.

## 2. Cơ chế delegation tạo ra namespace lớp

### 2.1 Parent-first là hành vi mặc định phổ biến

Triển khai mặc định của `ClassLoader.loadClass` thường thực hiện theo thứ tự:

1. Kiểm tra loader hiện tại đã nạp lớp chưa (`findLoadedClass`).
2. Thử nhờ parent loader nạp lớp.
3. Nếu parent không tìm thấy, loader hiện tại gọi `findClass` để tìm bytecode.
4. Định nghĩa lớp bằng `defineClass`; nếu caller yêu cầu thì tiếp tục resolve lớp.

Mô hình này thường được gọi là **parent delegation** hoặc parent-first. Nó giúp các API dùng chung được định nghĩa ở một nơi, để lớp ứng dụng ở nhiều loader có thể trao đổi cùng một kiểu `Message`, `Request` hoặc `Service`.

### 2.2 Child-first và plugin isolation

Một số framework cần child-first để mỗi plugin có thể mang phiên bản thư viện riêng. Loader con sẽ ưu tiên tìm trong vùng quản lý của nó trước, rồi mới hỏi parent. Chính sách này hữu ích khi cô lập implementation, nhưng phải cẩn thận với các kiểu API cần trao đổi qua ranh giới plugin.

Một quy tắc thiết kế thường dùng:

- Các API chung, interface giao tiếp, DTO trao đổi và kiểu nền tảng nên được định nghĩa trong loader cha hoặc một loader chia sẻ.
- Các implementation nội bộ và dependency riêng của plugin có thể được định nghĩa trong loader con.
- Tránh đóng gói bản sao của kiểu API trong mỗi plugin nếu các instance sẽ được truyền qua lại giữa plugin và host.

Nếu host và plugin dùng hai định nghĩa khác nhau cho cùng một kiểu API, việc gọi phương thức, override, cast hoặc reflection có thể thất bại dù tên lớp và chữ ký hiển thị giống nhau.

## 3. Loading constraint là gì?

### 3.1 Cách biểu diễn ràng buộc

Đặc tả JVM mô tả một loading constraint bằng tên kiểu và hai class loader. Có thể viết khái niệm như sau:

```text
N ^ L1 = N ^ L2
```

Nghĩa là: khi tên nhị phân `N` được nhìn từ loader `L1` và `L2`, hai bên phải nhận được **cùng một đối tượng `Class`**. JVM không chỉ so sánh chuỗi tên; nó yêu cầu danh tính runtime của kiểu phải thống nhất.

Ràng buộc có thể được đặt trước khi cả hai loader thực sự nạp kiểu đó. Khi một bên hoặc cả hai bên yêu cầu nạp, JVM phải bảo đảm kết quả tuân thủ ràng buộc. Các ràng buộc cùng tên kiểu được kết hợp nhất quán: nếu `N ^ L1 = N ^ L2` và `N ^ L2 = N ^ L3`, thì cả ba loader phải nhìn thấy cùng một định nghĩa `N`. Nếu một loader đã định nghĩa `N` thành một `Class` khác với kết quả mà ràng buộc yêu cầu, JVM phát hiện vi phạm và ném lỗi liên kết.

### 3.2 Không phải mọi lớp trùng tên đều bị buộc phải giống nhau

Loading constraint không phải quy tắc toàn cục rằng mọi lớp cùng tên trong toàn bộ JVM phải là một lớp. Nhiều ứng dụng hoặc plugin có thể cô lập các lớp nội bộ cùng tên mà không xung đột, miễn là các kiểu đó không cần thống nhất tại ranh giới liên kết do JVM quy định.

Ràng buộc chủ yếu xuất hiện khi JVM cần bảo đảm tính nhất quán của kiểu qua quan hệ kế thừa, override hoặc resolution của thành viên và descriptor liên quan. Nếu hai plugin giữ các lớp implementation hoàn toàn riêng tư và không trao đổi kiểu đó qua API chung, chúng có thể cùng dùng một tên nhị phân mà vẫn hoạt động độc lập.

### 3.3 Descriptor là nơi kiểu được thể hiện trong chữ ký

Loading constraint thường liên quan đến các kiểu tham chiếu xuất hiện trong descriptor của field hoặc method. Ví dụ:

```text
(Lcom/acme/api/Message;)Lcom/acme/api/Result;
```

Descriptor trên mô tả một method nhận `Message` và trả về `Result`. Nếu method được khai báo trong lớp cha do loader cha định nghĩa, còn lớp con do loader con định nghĩa một method cùng tên và descriptor nhưng resolve `Message` hoặc `Result` thành các định nghĩa khác, JVM không thể coi hai chữ ký đó là cùng một hợp đồng kiểu.

Các kiểu mảng cũng phụ thuộc kiểu phần tử. Ví dụ `Message[]` là kiểu mảng có thành phần là `Message`; nếu hai loader nhìn thấy hai định nghĩa `Message` khác nhau, các kiểu mảng tương ứng cũng khác nhau.

## 4. Ràng buộc khi kế thừa và override phương thức

### 4.1 Quan hệ kế thừa dùng chung kiểu chữ ký

Giả sử host định nghĩa API trong hai file riêng `Message.java` và `Service.java`.

`Message.java`:

```java
package api;

public class Message {
    public String text;
}
```

`Service.java`:

```java
package api;

public class Service {
    public Message process(Message input) {
        return input;
    }
}
```

Plugin định nghĩa lớp con:

```java
package plugin;

public class PluginService extends api.Service {
    @Override
    public api.Message process(api.Message input) {
        // Xử lý message của host.
        return input;
    }
}
```

Trong thiết kế đúng, `PluginService` dùng cùng định nghĩa `api.Message` với `Service`. Khi đó chữ ký method override thống nhất về cả tên lẫn danh tính kiểu.

Nếu loader của plugin tự định nghĩa một bản sao `api.Message`, chữ ký method trong `PluginService` có thể tham chiếu đến `api.Message` của loader con, trong khi method ở `Service` dùng `api.Message` của loader cha. Hai descriptor có cùng chuỗi tên nhưng các kiểu tham chiếu khác nhau. JVM áp dụng loading constraint để bảo đảm các kiểu trong chữ ký override phải nhất quán; vi phạm có thể dẫn đến `LinkageError` dạng loader constraint violation.

### 4.2 Override và overload không giống nhau

Đây là điểm quan trọng khi chẩn đoán:

- **Override**: method của lớp con thay thế implementation của method kế thừa theo quy tắc Java/JVM. Kiểu trong descriptor phải thống nhất với method được override.
- **Overload**: cùng tên method nhưng descriptor khác nhau, ví dụ khác số lượng hoặc kiểu tham số. Đây là method khác; chỉ giống tên không tạo ra quan hệ override.

Hai method có descriptor chứa tên lớp giống nhau nhưng hai định nghĩa kiểu khác nhau có thể không tạo thành cùng một chữ ký runtime. Không nên kết luận override chỉ bằng cách nhìn văn bản mã nguồn hoặc tên method.

### 4.3 Interface cũng tạo ranh giới kiểu

Các ràng buộc tương tự áp dụng khi lớp triển khai interface. Nếu interface do loader cha định nghĩa có method:

```java
public interface Handler {
    Result handle(Request request);
}
```

thì implementation do loader con định nghĩa phải dùng cùng định nghĩa runtime của `Request` và `Result` trong chữ ký tương ứng. Nếu plugin tự nạp bản sao của một trong các kiểu API này, việc liên kết implementation với interface có thể vi phạm loading constraint.

Điều này thường gặp trong SPI, service provider, proxy, dependency injection và hệ thống plugin: interface có thể nhìn thấy từ parent loader, nhưng implementation hoặc các DTO trong method descriptor lại bị child loader nạp riêng.

## 5. Ràng buộc khi các lớp gọi phương thức hoặc truy cập field của nhau

### 5.1 Lời gọi method đi qua symbolic reference

Khi compiler biên dịch lời gọi:

```java
public class Client {
    public Result execute(Service service, Request request) {
        return service.handle(request);
    }
}
```

class file của `Client` chứa symbolic reference trong constant pool mô tả lớp, tên method và descriptor, chẳng hạn:

```text
api/Service.handle:(Lapi/Request;)Lapi/Result;
```

Khi JVM resolve tham chiếu method, nó tìm lớp và method đích, kiểm tra quyền truy cập và bảo đảm các kiểu xuất hiện trong descriptor được nhìn nhận nhất quán giữa loader của lớp tham chiếu và loader định nghĩa thành viên được resolve. Đây là một tình huống có thể đặt loading constraint.

Do đó, chỉ riêng việc lớp A gọi lớp B không đồng nghĩa mọi kiểu trong hai namespace bị gộp lại. Ràng buộc tập trung vào các kiểu phải thống nhất theo quy tắc resolution và descriptor của thành viên liên quan.

### 5.2 Field reference cũng chứa descriptor

Field reference trong constant pool có tên lớp khai báo, tên field và descriptor kiểu field. Ví dụ:

```text
api/Envelope.payload:Lapi/Message;
```

Khi JVM resolve field này, kiểu `api.Message` trong descriptor cần được diễn giải đúng theo ngữ cảnh loader liên quan. Nếu hai phía có định nghĩa không tương thích về danh tính kiểu tại ranh giới cần thống nhất, quá trình liên kết có thể thất bại.

### 5.3 Gọi qua `Object` không buộc mọi kiểu nội bộ phải trùng

Một API có thể cố ý dùng kiểu chung như `Object` hoặc một interface chia sẻ:

```java
public interface Plugin {
    Object execute(Object input);
}
```

Hai plugin có thể giữ các kiểu nội bộ riêng bên trong implementation của mình. Nhưng nếu một đối tượng nội bộ được truyền ra ngoài dưới dạng `Object`, bên nhận vẫn không thể cast nó sang bản sao cùng tên do loader khác định nghĩa. Ràng buộc trên chữ ký `Object` không làm các kiểu implementation riêng trở thành một kiểu chung.

Thiết kế API nên xác định rõ kiểu nào được phép đi qua ranh giới loader. Nếu cần trao đổi payload, hãy dùng DTO hoặc interface được định nghĩa trong loader chia sẻ, hoặc dùng biểu diễn trung lập như dữ liệu serialize.

## 6. Các lỗi liên quan đến quan hệ lớp và loading constraints

### 6.1 `LinkageError: loader constraint violation`

Đây là dấu hiệu điển hình cho thấy JVM cần hai loader nhìn nhận cùng một tên kiểu là một định nghĩa, nhưng kết quả nạp không giống nhau.

Thông báo lỗi thường đề cập đến:

- Tên lớp đang vi phạm constraint.
- Loader muốn định nghĩa lớp.
- Loader hoặc định nghĩa khác đã được dùng trong liên kết trước đó.
- Method hoặc chữ ký liên quan đến constraint.

Thông báo cụ thể thay đổi theo JVM và thời điểm lỗi được phát hiện. Vì resolution có thể lazy, lỗi có thể xuất hiện khi method được gọi hoặc thành viên được sử dụng, không nhất thiết đúng lúc class file lần đầu được tìm thấy.

### 6.2 `ClassCastException` với tên lớp giống nhau

Ví dụ thông báo:

```text
com.acme.api.Message cannot be cast to com.acme.api.Message
```

Nhìn qua có vẻ vô lý, nhưng hai tên giống nhau có thể thuộc hai defining loader khác nhau. Hãy in `getClassLoader()` của lớp thực tế và lớp đích để xác định namespace.

### 6.3 `ClassCircularityError`

Loading constraint và circularity là hai vấn đề khác nhau. Nếu quan hệ superclass hoặc superinterface tạo thành chu trình, ví dụ `A extends B` và `B extends A`, JVM không thể hoàn tất việc nạp/liên kết quan hệ kiểu và có thể ném `ClassCircularityError`.

Ngược lại, hai lớp gọi phương thức của nhau không tự tạo ra class circularity. Ví dụ `A.callB()` gọi `B.callA()` là quan hệ điều khiển lúc chạy; nó có thể gây đệ quy vô hạn hoặc deadlock nhưng không phải chu trình kế thừa.

### 6.4 Các lỗi liên kết khác

| Lỗi | Nguyên nhân có thể gặp |
|---|---|
| `NoClassDefFoundError` | Lớp được tham chiếu không thể được cung cấp trong môi trường runtime, hoặc lớp đã thất bại khi khởi tạo trước đó. |
| `NoSuchMethodError` | Method có tên/descriptor được bytecode mong đợi không tồn tại trong phiên bản class được nạp. |
| `NoSuchFieldError` | Field được tham chiếu không tồn tại với tên/descriptor mong đợi. |
| `IncompatibleClassChangeError` | Class/interface hoặc loại thành viên thay đổi không tương thích với bytecode đã biên dịch. |
| `IllegalAccessError` | Thành viên tìm thấy nhưng không thể truy cập theo quy tắc runtime/package/module. |
| `ClassCircularityError` | Quan hệ superclass hoặc superinterface tạo chu trình. |

Các lỗi này có thể cùng xuất hiện trong ứng dụng có dependency bị trùng hoặc class loader tùy biến, nhưng không phải tất cả đều là loading constraint violation.

## 7. Ví dụ thiết kế plugin tránh xung đột kiểu

### 7.1 Cấu trúc loader có API dùng chung

Giả sử ứng dụng có host và hai plugin:

```mermaid
flowchart TD
    B[Bootstrap / Platform loaders]
    P[Application parent loader\napi: Plugin, Request, Result]
    C1[Plugin loader A\nimplementation A + dependencies riêng]
    C2[Plugin loader B\nimplementation B + dependencies riêng]
    B --> P
    P --> C1
    P --> C2
```

Host định nghĩa interface và DTO dùng chung trong parent loader. Mỗi plugin loader có thể nạp implementation và dependency riêng, nhưng các API type được chia sẻ phải được ủy quyền cho parent. Khi plugin trả `Result` hoặc nhận `Request`, cả host và plugin cùng nhìn thấy một đối tượng `Class` cho mỗi kiểu API.

### 7.2 Những cách thường gây xung đột

- Đóng gói lại JAR API vào thư mục plugin trong khi host đã cung cấp API đó.
- Child-first áp dụng cho cả package API cần chia sẻ.
- Tạo nhiều loader độc lập nhưng truyền trực tiếp DTO của loader này sang loader khác.
- Reload plugin bằng loader mới nhưng cache, static field hoặc thread vẫn giữ instance/`Class` từ loader cũ.
- Dùng cùng tên package cho lớp ở hai loader rồi kỳ vọng package-private access được chia sẻ; runtime package còn phụ thuộc defining loader.

### 7.3 Cô lập dependency nhưng chia sẻ hợp đồng

Một chiến lược an toàn thường là phân vùng rõ:

| Nhóm lớp | Loader đề xuất | Lý do |
|---|---|---|
| Interface plugin và DTO trao đổi | Parent/shared loader | Bảo đảm cùng danh tính kiểu ở hai phía. |
| Implementation của plugin | Plugin loader | Cho phép nạp, thay thế và cô lập implementation. |
| Thư viện chỉ dùng nội bộ plugin | Plugin loader | Có thể dùng phiên bản riêng nếu không lộ kiểu qua API. |
| Lớp nền tảng Java | Bootstrap/platform theo JVM | Giữ nhất quán các kiểu nền tảng. |

Không có một chính sách parent-first hay child-first phù hợp mọi hệ thống. Điều quan trọng là các package API cần dùng chung phải có chính sách delegation nhất quán, còn dependency nội bộ mới được cô lập.

## 8. Nạp lớp, linking và initialization không phải một bước

Khi điều tra lỗi giữa các lớp có quan hệ, hãy phân biệt các giai đoạn:

1. **Loading:** loader tìm bytecode và JVM tạo định nghĩa lớp.
2. **Verification:** JVM kiểm tra cấu trúc class file, bytecode, kiểu và các quy tắc an toàn.
3. **Preparation:** tạo vùng lưu trữ cho field static và đặt giá trị mặc định; hằng `ConstantValue` được xử lý theo quy tắc class file.
4. **Resolution:** symbolic reference trong runtime constant pool được chuyển thành liên kết runtime. Loading constraint có thể được áp dụng ở những tình huống resolution hoặc quan hệ override liên quan.
5. **Initialization:** JVM chạy mã khởi tạo lớp, gồm initializer của static field và static block.

Khi khởi tạo một class, superclass cần thiết được khởi tạo trước. Quy tắc khởi tạo superinterface có default method cũng được đặc tả. Việc hai lớp tham chiếu static field của nhau có thể làm lộ giá trị mặc định hoặc hành vi khởi tạo theo thứ tự, nhưng không đồng nghĩa với class circularity.

Ví dụ, `A` có static initializer gọi `B.value()` và `B` có static initializer tham chiếu ngược lại `A`. Đây là vấn đề thứ tự initialization và có thể quan sát giá trị chưa được gán; nó khác với `A extends B` và `B extends A`, vốn là chu trình trong quan hệ kiểu.

## 9. Cách chẩn đoán vi phạm loading constraint

### 9.1 Đọc đầy đủ thông báo LinkageError

Đừng chỉ lấy dòng đầu của exception. Giữ nguyên tên lớp, tên method, descriptor và thông tin loader trong message. Chúng giúp xác định kiểu nào cần được thống nhất và các loader nào đang định nghĩa khác nhau.

### 9.2 In defining loader và nguồn class

Có thể thêm đoạn chẩn đoán trong ứng dụng:

```java
static void describe(Class<?> type) {
    ClassLoader loader = type.getClassLoader();
    var source = type.getProtectionDomain().getCodeSource();

    System.out.println("type   = " + type.getName());
    System.out.println("loader = " + loader);
    System.out.println("source = " + (source == null ? null : source.getLocation()));
}
```

Gọi hàm cho cả lớp cha, lớp con, interface và các kiểu tham số/trả về trong method descriptor. Nếu cùng tên nhưng loader hoặc nguồn khác nhau, hãy kiểm tra xem đó có phải API cần chia sẻ hay dependency nội bộ được cố ý cô lập.

### 9.3 Bật class loading log

Trên JDK hiện đại, có thể chạy:

```bash
java -Xlog:class+load=info,class+unload=info -jar app.jar
```

Log giúp xác định lớp được nạp từ nguồn nào và có unload hay không. Với JDK cũ, `-verbose:class` là lựa chọn phổ biến.

### 9.4 Xem thống kê class loader

Với HotSpot, dùng:

```bash
jcmd <pid> VM.classloader_stats
```

Lệnh này cung cấp thống kê loader và lượng class metadata liên quan. Tên lệnh và mức hỗ trợ phụ thuộc phiên bản JDK; dùng `jcmd <pid> help` để xem các lệnh có sẵn.

### 9.5 Kiểm tra descriptor trong class file

Dùng `javap` để xác nhận method mà compiler đã ghi vào class file:

```bash
javap -classpath app.jar -p -s -c -v com.acme.api.Service
javap -classpath plugin.jar -p -s -c -v plugin.PluginService
```

Các tùy chọn hữu ích:

- `-s`: in descriptor của field và method.
- `-p`: hiển thị cả thành viên private.
- `-c`: in bytecode.
- `-v`: in constant pool, access flags, exception table và metadata chi tiết.

So sánh descriptor của method cha/interface với method triển khai. Nếu descriptor có kiểu API, xác định loader nào sẽ định nghĩa kiểu đó ở runtime.

### 9.6 Quy trình điều tra thực tế

1. Xác định lớp và method được nhắc trong `LinkageError`.
2. Xác định defining loader của lớp tham chiếu, lớp khai báo method và lớp con/implementation.
3. Kiểm tra các kiểu tham số và kiểu trả về trong descriptor.
4. Xác định loader nào đang tự định nghĩa bản sao của kiểu API.
5. Bật class loading log để xác nhận nguồn bytecode thực tế.
6. Kiểm tra chính sách parent-first/child-first và thứ tự dependency của plugin hoặc application server.
7. Chia sẻ một định nghĩa API qua loader cha, hoặc thay đổi ranh giới API để kiểu nội bộ không bị truyền qua lại.
8. Khởi động lại trong môi trường sạch và xác nhận các lớp được nạp bởi loader dự kiến.

## 10. Những điểm cần ghi nhớ

- Danh tính lớp runtime là tên nhị phân cộng với defining class loader. Hai lớp cùng tên từ hai defining loader khác nhau là hai kiểu khác nhau.
- Initiating loader khởi phát yêu cầu nạp; defining loader thực sự tạo định nghĩa lớp.
- Parent delegation giúp nhiều loader con dùng chung một định nghĩa API. Child-first hữu ích cho cô lập dependency nhưng cần loại trừ các kiểu hợp đồng phải chia sẻ.
- Loading constraint có dạng `N ^ L1 = N ^ L2`: hai loader phải nhìn thấy cùng một định nghĩa runtime cho kiểu `N` trong ngữ cảnh cần thống nhất.
- Ràng buộc thường liên quan đến kiểu trong descriptor khi resolution thành viên hoặc kiểm tra quan hệ override/implementation.
- Override phải thống nhất danh tính các kiểu trong chữ ký với method được kế thừa; chỉ trùng tên method không đủ để xác định override.
- Hai lớp gọi nhau không tự tạo class circularity. Chu trình superclass/superinterface mới là vấn đề có thể dẫn đến `ClassCircularityError`.
- `LinkageError: loader constraint violation`, `ClassCastException` với tên lớp giống nhau và các lỗi `NoSuchMethodError`/`NoSuchFieldError` là dấu hiệu cần kiểm tra loader và phiên bản class.
- Dùng class loading log, `jcmd VM.classloader_stats`, `Class.getClassLoader()` và `javap -s -v` để đối chiếu nguồn lớp, loader và descriptor.

Khi các lớp kế thừa hoặc gọi nhau qua nhiều class loader, hãy kiểm tra ba điều: **lớp nào định nghĩa method**, **descriptor chứa những kiểu nào**, và **loader nào định nghĩa từng kiểu đó**. Nếu một kiểu phải được chia sẻ qua ranh giới liên kết, các loader liên quan phải cùng nhìn thấy một định nghĩa runtime.
