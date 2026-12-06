# Bootstrap, platform và application class loader

## Mục tiêu bài học

Trong JVM, class loader chịu trách nhiệm tìm bytecode và định nghĩa lớp để chương trình có thể sử dụng lớp đó. Trên một ứng dụng Java thông thường, phần lớn lớp được nạp thông qua ba bộ nạp dựng sẵn: **bootstrap**, **platform** và **application**. Hiểu đúng vai trò và quan hệ cha–con của chúng giúp bạn giải thích vì sao một lớp được tìm thấy hoặc không được tìm thấy, vì sao hai lớp trùng tên vẫn có thể không tương thích kiểu, và vì sao ứng dụng chạy trên JDK 8 có cấu trúc bộ nạp khác JDK 9 trở lên.

Sau bài học, bạn có thể:

- Phân biệt nhiệm vụ của bootstrap, platform và application class loader.
- Mô tả cơ chế ủy quyền nạp lớp mặc định theo hướng parent-first.
- Kiểm tra bộ nạp đã định nghĩa một lớp bằng Java API và log của JVM.
- Nhận diện các lỗi thường gặp liên quan đến class loader, classpath, module path và context class loader.

## 1. Class loader làm gì?

File `.class` chứa bytecode. Trước khi JVM có thể tạo đối tượng từ một lớp, JVM phải có một định nghĩa lớp tương ứng trong tiến trình. Class loader tìm bytecode từ một nguồn như thư mục, JAR, module hoặc một nguồn tùy chỉnh, rồi yêu cầu JVM định nghĩa lớp từ các byte đó.

Quá trình nạp lớp thường được mô tả qua ba giai đoạn lớn:

1. **Loading – nạp:** tìm biểu diễn bytecode và tạo đối tượng `Class<?>` trong JVM.
2. **Linking – liên kết:** kiểm tra bytecode (verification), cấp phát và thiết lập cấu trúc lớp (preparation), rồi phân giải các tham chiếu biểu tượng khi cần (resolution).
3. **Initialization – khởi tạo:** thực thi các bộ khởi tạo tĩnh và phép gán giá trị khởi tạo cho biến `static` theo quy tắc của Java.

Class loader trực tiếp tham gia giai đoạn loading và có thể ảnh hưởng đến việc phân giải lớp. Việc một lớp đã được nạp không có nghĩa các nhánh mã tĩnh của nó đã chạy; initialization diễn ra theo các điều kiện kích hoạt của JVM.

Một class loader thường có hai trách nhiệm liên quan:

- **Tìm lớp:** xác định bytecode ở đâu, chẳng hạn trong JAR hoặc thư mục.
- **Định nghĩa lớp:** chuyển bytecode thành một định nghĩa lớp thuộc về class loader đó thông qua cơ chế như `defineClass`.

Hai trách nhiệm này giải thích vì sao “tìm thấy file `.class`” và “JVM sử dụng đúng định nghĩa lớp” không phải lúc nào cũng là cùng một việc.

## 2. Ba bộ nạp dựng sẵn trong JDK 9 trở lên

Từ Java 9, JDK có ba bộ nạp dựng sẵn chính. Quan hệ cha của chúng theo cấu hình mặc định như sau:

```mermaid
flowchart BT
    B["Bootstrap class loader"]
    P["Platform class loader"]
    A["Application / system class loader"]
    C["Custom class loader (ví dụ plugin hoặc framework)"]
    P -->|"parent"| B
    A -->|"parent"| P
    C -->|"parent có thể là"| A
```

Mũi tên biểu thị quan hệ **loader ở phía trên là parent của loader ở phía dưới**. Bootstrap nằm ở gốc. Trong JVM, bootstrap loader không được biểu diễn bằng một đối tượng `ClassLoader` Java thông thường, vì vậy API trả về `null` khi hỏi parent của platform loader hoặc class loader đã định nghĩa một lớp do bootstrap nạp.

| Bộ nạp | Vai trò chính | Cách nhận diện thường gặp |
|---|---|---|
| Bootstrap | Nạp các lớp nền tảng cốt lõi của JVM và Java, đặc biệt các lớp thuộc module `java.base` | `Class.getClassLoader()` trả về `null` |
| Platform | Nạp các lớp thuộc nền tảng Java mà bootstrap không định nghĩa, ví dụ nhiều lớp trong các module như `java.sql` | Lấy đối tượng qua `ClassLoader.getPlatformClassLoader()` |
| Application (system) | Nạp lớp của ứng dụng từ classpath và các module ứng dụng trên module path | Lấy đối tượng qua `ClassLoader.getSystemClassLoader()` |

### 2.1. Bootstrap class loader

Bootstrap class loader là bộ nạp ở gốc của hệ thống. Nó cung cấp những lớp cốt lõi mà môi trường Java cần để khởi động và vận hành, chẳng hạn các lớp trong `java.lang`, `java.util` và phần lớn nội dung của module `java.base`.

Trong các JDK hiện đại, bootstrap loader làm việc cùng ảnh runtime dạng module của JDK. Vì vậy, không nên mô tả nó như một bộ nạp chỉ đọc file `rt.jar`: `rt.jar` là chi tiết của các bản JDK cũ, còn từ Java 9 cấu trúc runtime đã thay đổi.

Bootstrap loader được triển khai ở tầng JVM/native và không có đối tượng Java công khai đại diện. Vì thế:

```java
System.out.println(String.class.getClassLoader()); // null
```

`null` ở đây có nghĩa là lớp được định nghĩa bởi bootstrap loader. Nó không có nghĩa lớp `String` không được nạp hoặc không có class loader.

### 2.2. Platform class loader

Platform class loader là parent của application class loader. Nó chịu trách nhiệm nạp các lớp thuộc nền tảng Java mà bootstrap loader không nạp, bao gồm nhiều API trong các module Java SE khác ngoài `java.base`. Ví dụ, trên JDK thông dụng, lớp `java.sql.Driver` thuộc module `java.sql` và được nạp bởi platform loader.

Có thể lấy bộ nạp này bằng API:

```java
ClassLoader platform = ClassLoader.getPlatformClassLoader();
System.out.println(platform);
System.out.println(platform.getParent()); // null: parent là bootstrap
```

Platform loader không phải là một tên mới cho extension class loader của Java 8. Java 9 đã thay đổi cơ chế mở rộng của JDK và đưa vào platform loader trong cấu trúc class loader mới. Các hướng dẫn cũ dựa vào thư mục `jre/lib/ext` hoặc thuộc tính `java.ext.dirs` không còn phù hợp với JDK 9 trở lên.

### 2.3. Application class loader

Application class loader, còn gọi là system class loader, thường nạp mã của ứng dụng. Với cấu hình mặc định, nó tìm lớp trên classpath và nạp các module ứng dụng được cấu hình trên module path.

Lấy bộ nạp này bằng:

```java
ClassLoader application = ClassLoader.getSystemClassLoader();
System.out.println(application);
System.out.println(application.getParent()); // platform loader trong JDK 9+
```

Một lớp do ứng dụng biên dịch, chẳng hạn `com.example.Main`, thường được application loader định nghĩa khi ứng dụng chạy theo cách thông thường. Nếu ứng dụng chạy trong application server, plugin host hoặc framework có class loader riêng, lớp ứng dụng có thể do một custom loader định nghĩa thay vì system loader.

### 2.4. Khác biệt quan trọng giữa Java 8 và Java 9+

Nếu đọc log hoặc tài liệu cũ, bạn có thể gặp cấu trúc khác:

| JDK | Chuỗi bộ nạp dựng sẵn mặc định |
|---|---|
| Java 8 | Bootstrap → Extension → Application |
| Java 9 trở lên | Bootstrap → Platform → Application |

Trong bảng, mũi tên đi từ parent đến child. Java 8 dùng **extension class loader** để nạp các thư viện được cài trong cơ chế extension. Từ Java 9, cơ chế extension đó bị loại bỏ và **platform class loader** đảm nhiệm vai trò bộ nạp cha của application loader trong kiến trúc mới. Vì vậy, khi phân tích hành vi class loader, hãy xác định phiên bản JDK trước khi áp dụng sơ đồ hoặc lệnh chẩn đoán.

## 3. Cơ chế parent-first delegation

Mặc định, `ClassLoader` sử dụng cơ chế **parent-first delegation**: trước khi tự tìm một lớp, loader sẽ hỏi parent của nó. Nếu parent không tìm được lớp, loader hiện tại mới tìm trong nguồn mà nó quản lý.

Luồng xử lý khái quát của `loadClass(name, resolve)` như sau:

1. Kiểm tra lớp đã được loader hiện tại nạp trước đó chưa bằng `findLoadedClass`.
2. Nếu chưa, yêu cầu parent nạp lớp. Nếu parent là `null`, JVM thử bootstrap loader.
3. Nếu parent không tìm thấy, loader hiện tại gọi `findClass` để tìm và định nghĩa lớp.
4. Nếu được yêu cầu, gọi `resolveClass` để liên kết lớp.

Đây là hành vi mặc định của `ClassLoader`; một custom loader có thể thay đổi thứ tự bằng cách ghi đè `loadClass`, nhưng cần làm cẩn thận để không phá vỡ tính nhất quán của các kiểu dùng chung.

Ví dụ, khi application loader cần `java.lang.String`, nó hỏi platform loader trước. Platform loader tiếp tục hỏi bootstrap loader. Bootstrap loader tìm thấy lớp và trả về định nghĩa đó. Application loader sử dụng kết quả của parent, không tự định nghĩa một bản `String` khác.

```mermaid
sequenceDiagram
    participant App as Application loader
    participant Platform as Platform loader
    participant Boot as Bootstrap loader
    App->>App: findLoadedClass(name)
    App->>Platform: loadClass(name)
    Platform->>Platform: findLoadedClass(name)
    Platform->>Boot: yêu cầu bootstrap nạp lớp
    Boot-->>Platform: Class nếu tìm thấy
    Platform-->>App: Class
```

Nếu bootstrap không tìm được lớp, platform loader có thể tìm trong nguồn của nó. Nếu platform cũng không tìm được, application loader mới tìm trong nguồn ứng dụng. Nếu mọi nơi đều thất bại, thao tác nạp kết thúc với `ClassNotFoundException`.

Parent-first đem lại hai lợi ích quan trọng:

- **Tính nhất quán:** các lớp nền tảng và API dùng chung thường được định nghĩa ở một nơi, giúp các thành phần trao đổi đối tượng có cùng kiểu.
- **Bảo vệ ranh giới nền tảng:** ứng dụng không thể thay thế tùy tiện các lớp cốt lõi như `java.lang.String` bằng cách đặt một file cùng tên trên classpath.

Một số hệ thống plugin, application server hoặc framework dùng **child-first delegation** cho một số nhóm lớp để cô lập phiên bản thư viện. Cách này có thể hữu ích khi hai ứng dụng cần các phiên bản thư viện khác nhau, nhưng cũng dễ tạo ra hai định nghĩa kiểu không tương thích. Các loader tùy chỉnh thường phải giữ quy tắc parent-first cho những API nền tảng hoặc API chia sẻ giữa host và plugin.

## 4. Class identity: tên lớp chưa đủ để xác định kiểu

Một điểm rất quan trọng trong JVM là danh tính của một lớp được xác định bởi **tên nhị phân của lớp và defining class loader** (loader trực tiếp định nghĩa lớp đó).

Giả sử hai plugin có cùng file `com.example.Message`, nhưng mỗi plugin được nạp bởi một custom class loader khác nhau. JVM xem đây là hai kiểu khác nhau:

```text
com.example.Message được định nghĩa bởi PluginLoaderA
com.example.Message được định nghĩa bởi PluginLoaderB
```

Mặc dù tên đầy đủ giống nhau, một đối tượng của kiểu thứ nhất không thể tự động ép kiểu thành kiểu thứ hai. Đây là nguyên nhân phổ biến của lỗi có dạng `ClassCastException: com.example.Message cannot be cast to com.example.Message`.

Hãy phân biệt hai khái niệm:

- **Initiating loader:** loader bắt đầu yêu cầu nạp lớp.
- **Defining loader:** loader thực sự tạo định nghĩa lớp. Đây là loader được trả về bởi `SomeClass.class.getClassLoader()` và tham gia xác định class identity.

Khi parent delegation thành công, application loader có thể là initiating loader nhưng bootstrap hoặc platform loader mới là defining loader.

Các lỗi liên quan thường gặp:

| Lỗi hoặc triệu chứng | Nguyên nhân cần kiểm tra |
|---|---|
| `ClassNotFoundException` | Lệnh nạp lớp không tìm thấy tên lớp trong loader và chuỗi parent đã hỏi |
| `NoClassDefFoundError` | Lớp cần thiết không sẵn có khi JVM liên kết hoặc sử dụng; cũng có thể lớp từng khởi tạo thất bại |
| `ClassCastException` với hai tên lớp trông giống hệt nhau | Hai bản định nghĩa có thể thuộc hai defining loader khác nhau |
| `LinkageError` | Có xung đột định nghĩa, ràng buộc kiểu giữa các loader hoặc không tương thích ở giai đoạn liên kết |

Không nên xử lý mọi lỗi trên bằng cách thêm JAR vào classpath ngay lập tức. Trước hết hãy xác định loader nào đang yêu cầu lớp, loader nào định nghĩa lớp và nguồn bytecode thực tế của từng bản.

## 5. Quan sát class loader bằng Java

Ví dụ sau yêu cầu JDK 9 trở lên vì sử dụng API module và platform loader:

```java
public class LoaderProbe {
    private static void printClassInfo(Class<?> type) {
        ClassLoader loader = type.getClassLoader();
        String loaderName = loader == null
                ? "bootstrap (null)"
                : loader.toString();

        String moduleName = type.getModule().isNamed()
                ? type.getModule().getName()
                : "unnamed module";

        System.out.printf("%-30s loader=%s, module=%s%n",
                type.getName(), loaderName, moduleName);
    }

    public static void main(String[] args) {
        System.out.println("System loader: "
                + ClassLoader.getSystemClassLoader());
        System.out.println("Platform loader: "
                + ClassLoader.getPlatformClassLoader());
        System.out.println("System loader parent: "
                + ClassLoader.getSystemClassLoader().getParent());
        System.out.println("Platform loader parent: "
                + ClassLoader.getPlatformClassLoader().getParent());

        printClassInfo(String.class);
        printClassInfo(java.sql.Driver.class);
        printClassInfo(LoaderProbe.class);
    }
}
```

Với một JDK thông dụng và cách chạy mặc định, kết quả thể hiện ba trường hợp:

- `java.lang.String` có loader là `bootstrap (null)` và thuộc module `java.base`.
- `java.sql.Driver` thường do platform loader định nghĩa và thuộc module `java.sql`.
- `LoaderProbe` thường do application/system loader định nghĩa và thuộc unnamed module nếu được chạy từ classpath.

Tên cụ thể trong phần `toString()` có thể khác giữa các bản JDK và cách đóng gói ứng dụng. Hãy tập trung vào quan hệ loader và module, thay vì phụ thuộc vào chuỗi nội bộ của một implementation.

Bạn cũng có thể in toàn bộ chuỗi parent của một loader:

```java
static void printParentChain(ClassLoader loader) {
    ClassLoader current = loader;
    while (current != null) {
        System.out.println(current);
        current = current.getParent();
    }
    System.out.println("bootstrap (null)");
}
```

Gọi `printParentChain(ClassLoader.getSystemClassLoader())` trên JDK 9 trở lên thường hiển thị application loader, platform loader, sau đó là bootstrap. Vòng lặp dừng ở `null` vì bootstrap không có đối tượng Java để trả về.

## 6. Class loader và Java Platform Module System

Từ Java 9, module system bổ sung một lớp tổ chức và kiểm soát truy cập ở cấp module. Class loader và module có liên quan, nhưng chúng giải quyết hai vấn đề khác nhau:

- Class loader tìm và định nghĩa lớp.
- Module quy định quan hệ phụ thuộc, package được export và các quyền truy cập phản chiếu được mở.

Các lớp trên classpath thường thuộc **unnamed module** của loader tương ứng. Các module có tên trên module path thuộc module layer được khởi tạo khi ứng dụng chạy. Nhiều module có thể dùng chung một class loader; không nên giả định mỗi module luôn có một loader riêng.

Vì vậy, tìm được bytecode không đảm bảo mã có quyền truy cập lớp hoặc package đó. Ví dụ, một package có thể không được module chứa nó export cho module đang gọi. Khi điều tra lỗi trên Java 9+, hãy kiểm tra cả class loader, module chứa lớp và quan hệ readability/export của module.

## 7. Context class loader của thread

Ngoài defining loader của một lớp, Java còn có **thread context class loader** (TCCL). Đây là class loader được gắn với từng thread và có thể được đọc bằng:

```java
ClassLoader contextLoader =
        Thread.currentThread().getContextClassLoader();
```

TCCL phục vụ các thư viện cần tìm lớp hoặc resource thuộc ứng dụng gọi chúng. Ví dụ, một thư viện được nạp bởi loader của framework có thể cần tìm implementation của ứng dụng; dùng loader của chính thư viện có thể không nhìn thấy các lớp ứng dụng, trong khi TCCL thường được host hoặc framework thiết lập để trỏ đến vùng ứng dụng thích hợp.

`ServiceLoader.load(MyService.class)` mặc định sử dụng TCCL của thread hiện tại. Nếu cần kiểm soát rõ ràng loader, có thể truyền loader tường minh:

```java
ServiceLoader<MyService> services =
        ServiceLoader.load(MyService.class, chosenLoader);
```

TCCL không phải là một tầng cố định trong chuỗi bootstrap → platform → application. Nó có thể khác với `MyClass.class.getClassLoader()`, và có thể được framework thay đổi theo vòng đời request hoặc tác vụ. Khi điều tra lỗi tìm provider hoặc resource, hãy kiểm tra cả hai giá trị.

## 8. Cách chẩn đoán lỗi nạp lớp

Khi ứng dụng báo không tìm thấy lớp hoặc gặp lỗi ép kiểu, hãy đi theo trình tự sau:

1. **Xác nhận phiên bản JDK.** Java 8 có extension loader; Java 9 trở lên có platform loader và module system.
2. **Xác định lớp cần nạp.** Ghi lại tên nhị phân đầy đủ, ví dụ `com.example.Message`, và nơi dự kiến chứa bytecode.
3. **In defining loader.** Với lớp đã có thể tham chiếu, dùng `SomeClass.class.getClassLoader()`; giá trị `null` biểu thị bootstrap.
4. **In parent chain và TCCL.** Dùng `getParent()` để xem chuỗi ủy quyền và `Thread.currentThread().getContextClassLoader()` để kiểm tra loader phục vụ thư viện.
5. **Kiểm tra classpath, module path và module access.** Xác minh JAR/thư mục thực sự có trong cấu hình chạy; nếu dùng module có tên, kiểm tra cả quan hệ module.
6. **Đọc log nạp lớp.** So sánh tên lớp, nguồn bytecode và loader được ghi trong log.

Các tùy chọn log hữu ích:

```bash
# JDK 9 trở lên: log các lớp được nạp
java -Xlog:class+load=info -jar app.jar

# JDK 9 trở lên: log cả sự kiện unload
java -Xlog:class+load=info,class+unload=info -jar app.jar

# JDK 8: cách bật log nạp lớp phổ biến
java -verbose:class -jar app.jar
```

Ví dụ, nếu `ClassCastException` nói rằng `com.example.Message` không thể ép kiểu thành chính `com.example.Message`, hãy log hai đối tượng `Class` liên quan và so sánh `getClassLoader()`. Nếu loader khác nhau, việc thêm cùng một JAR vào classpath có thể không giải quyết được vấn đề; bạn cần xem lại ranh giới loader và API trao đổi giữa host với plugin.

Nếu `ClassNotFoundException` xảy ra trong một thư viện, hãy kiểm tra loader mà thư viện dùng để tìm lớp. Trong ứng dụng server hoặc môi trường plugin, lớp có thể nhìn thấy qua TCCL nhưng không nhìn thấy qua loader của thư viện. Nếu lớp được tìm thấy nhưng JVM báo lỗi truy cập module, hãy kiểm tra `exports`, `opens` và các tùy chọn module liên quan thay vì chỉ thay đổi classpath.

## 9. Những ngộ nhận cần tránh

- **“`null` nghĩa là không có loader.”** Sai. Với các lớp như `String`, `null` là cách API biểu diễn bootstrap loader.
- **“Mọi lớp Java đều do bootstrap nạp.”** Sai. Platform và application loader nạp nhiều lớp nền tảng và lớp ứng dụng.
- **“Platform loader chính là extension loader.”** Không chính xác. Chúng thuộc hai kiến trúc JDK khác nhau; extension mechanism của Java 8 đã bị loại bỏ từ Java 9.
- **“Hai lớp cùng tên là cùng một kiểu.”** Sai. Defining loader cũng tham gia xác định class identity.
- **“Parent-first là quy tắc không thể thay đổi.”** Đây là hành vi mặc định của `ClassLoader`; custom loader có thể thay đổi chiến lược, nhưng phải bảo toàn tính nhất quán của các kiểu chia sẻ.
- **“Class loader là ranh giới bảo mật hoàn chỉnh.”** Không nên xem class loader như một sandbox bảo mật độc lập. Việc cô lập mã không đáng tin cậy cần cơ chế bảo mật và kiến trúc phù hợp với phiên bản Java đang triển khai.
- **“Nạp được lớp nghĩa là module cho phép truy cập lớp.”** Sai. Tìm thấy lớp và quyền truy cập theo module là hai bước kiểm tra khác nhau.

## 10. Bài thực hành ngắn

Tạo `LoaderProbe` như ví dụ ở trên, biên dịch và chạy bằng JDK 17 hoặc JDK mới hơn. Sau đó:

1. Ghi lại loader của `String.class`, `java.sql.Driver.class` và `LoaderProbe.class`.
2. In `getParent()` của system loader và platform loader. Giải thích vì sao kết quả của platform loader là `null`.
3. Chạy chương trình với `-Xlog:class+load=info`, tìm các dòng tương ứng với ba lớp trên và so sánh nguồn nạp với kết quả API.
4. Nếu có một ứng dụng plugin thử nghiệm, nạp cùng một JAR qua hai custom loader độc lập. So sánh `Class` object và defining loader của lớp trùng tên để quan sát khác biệt về class identity.

Khi hoàn thành, bạn cần giải thích được chuỗi parent mặc định trên JDK đang dùng, xác định được loader định nghĩa một lớp và phân biệt được lỗi tìm bytecode với lỗi do hai loader tạo ra hai định nghĩa kiểu khác nhau.

## Ghi nhớ

Trên JDK 9 trở lên, bootstrap nạp các lớp cốt lõi, platform nạp các lớp nền tảng còn lại theo phân công của JDK, và application nạp mã ứng dụng. Application thường hỏi platform trước; platform tiếp tục hỏi bootstrap. Cơ chế parent-first giúp chia sẻ một định nghĩa cho các lớp nền tảng, trong khi custom loader cho phép môi trường plugin hoặc server tạo vùng nạp riêng. Khi điều tra lỗi, hãy nhìn vào defining loader, chuỗi parent, TCCL và module chứa lớp cùng lúc.
