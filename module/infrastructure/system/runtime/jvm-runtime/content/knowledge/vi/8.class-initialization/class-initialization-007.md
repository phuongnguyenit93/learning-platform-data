# ExceptionInInitializerError và trạng thái lớp sau khi khởi tạo thất bại

JVM khởi tạo một lớp khi chương trình lần đầu thực hiện một thao tác chủ động cần lớp đó, chẳng hạn tạo instance, gọi static method hoặc truy cập static field không phải hằng compile-time. Mã khởi tạo static được compiler gom vào phương thức đặc biệt `<clinit>`. Nếu mã này kết thúc bất thường, JVM đánh dấu định nghĩa lớp đó là **erroneous** (khởi tạo thất bại). Lớp không được thử khởi tạo lại trong cùng defining class loader.

Khi initializer ném một throwable không thuộc `Error`, JVM thường bọc nó trong `ExceptionInInitializerError` để báo lần khởi tạo đầu tiên thất bại. Nếu initializer ném một `Error`, JVM truyền lỗi đó ra mà không bọc thêm. Những lần chủ động sử dụng lớp sau đó thường nhận `NoClassDefFoundError` vì định nghĩa lớp đã ở trạng thái erroneous. Đây là quy tắc quan trọng để phân biệt lỗi gốc với lỗi phát sinh khi ứng dụng tiếp tục chạy.

## 1. Khi nào JVM khởi tạo lớp?

### 1.1 Khởi tạo không xảy ra ngay khi đọc file class

JVM phân biệt **loading**, **linking** và **initialization**. Tìm được file `.class`, định nghĩa lớp hoặc tạo đối tượng `Class` chưa nhất thiết làm các static initializer chạy. Khởi tạo xảy ra khi có một thao tác chủ động theo quy tắc của JVM.

Những thao tác thường kích hoạt initialization của một class:

- Tạo instance mới bằng `new`.
- Gọi một static method được khai báo bởi lớp đó.
- Đọc hoặc ghi một static field được khai báo bởi lớp đó, nếu field không phải constant variable theo định nghĩa của Java.
- Một số thao tác reflection, ví dụ `Class.forName(String)` với chế độ mặc định `initialize = true`.

Một số thao tác thường không tự kích hoạt initialization:

- Gọi `ClassLoader.loadClass(name)` để nạp lớp.
- Gọi `Class.forName(name, false, loader)` để nạp lớp mà không khởi tạo.
- Dùng class literal như `RuntimeSettings.class`.
- Đọc một constant variable `static final` có kiểu primitive hoặc `String` và được khởi tạo bằng constant expression. Compiler thường nhúng giá trị hằng vào class file của bên sử dụng.

Ví dụ:

```java
Class<?> type = Class.forName(
    "com.acme.RuntimeSettings",
    false,
    Thread.currentThread().getContextClassLoader()
);
// Lớp được nạp nhưng static initializer chưa được yêu cầu chạy.
```

Nếu sau đó gọi `type.getDeclaredMethods()`, thao tác reflection này tự nó không đồng nghĩa với việc phải chạy `<clinit>`. Khi gọi static method hoặc tạo instance của lớp, JVM mới cần initialization theo quy tắc tương ứng.

### 1.2 Static field initializer và static block được gom vào `<clinit>`

Xét lớp:

```java
public class RuntimeSettings {
    static int timeout = readTimeout();

    static {
        validate(timeout);
    }

    private static int readTimeout() {
        return Integer.parseInt(System.getProperty("app.timeout", "30"));
    }

    private static void validate(int value) {
        if (value <= 0) {
            throw new IllegalArgumentException("timeout must be positive");
        }
    }
}
```

Compiler tạo phương thức khởi tạo lớp có tên `<clinit>`. Phương thức này thực thi các static field initializer và static block theo thứ tự xuất hiện trong mã nguồn. Nếu `readTimeout()` hoặc `validate()` ném exception, `<clinit>` kết thúc bất thường và JVM áp dụng quy tắc đánh dấu trạng thái lớp.

Có thể xem mã bytecode và phần method này bằng:

```bash
javac -g RuntimeSettings.java
javap -c -v -p RuntimeSettings
```

Trong output, tìm mục `static {};` hoặc `<clinit>` tùy cách `javap` trình bày. Nó cho thấy lệnh gọi và phép gán nào được thực thi trong quá trình initialization.

## 2. Trạng thái khởi tạo của một lớp

### 2.1 Các trạng thái logic

Với mỗi định nghĩa lớp runtime, JVM quản lý tiến trình initialization. Có thể hình dung các trạng thái chính như sau:

| Trạng thái | Ý nghĩa |
|---|---|
| Chưa khởi tạo | JVM chưa bắt đầu chạy initializer của định nghĩa lớp này. |
| Đang khởi tạo | Một thread đang thực hiện quy trình initialization; JVM ghi nhận thread sở hữu tiến trình này. |
| Đã khởi tạo | Initializer hoàn tất bình thường. Các lần active use sau không chạy lại `<clinit>`. |
| Erroneous | Initialization đã kết thúc bất thường. JVM không thử chạy lại initializer của cùng định nghĩa lớp. |

Đây là trạng thái của **định nghĩa lớp**, không phải trạng thái của một object instance. Một lớp có nhiều instance vẫn chỉ có một lần initialization cho mỗi định nghĩa runtime.

### 2.2 Trạng thái gắn với defining class loader

Danh tính lớp runtime phụ thuộc tên nhị phân và defining class loader. Vì thế, nếu hai class loader định nghĩa hai lớp cùng tên, mỗi định nghĩa có trạng thái initialization riêng.

Ví dụ, `com.acme.PluginConfig` do loader A định nghĩa và cùng tên đó do loader B định nghĩa là hai kiểu runtime khác nhau. Nếu initialization của bản A thất bại, trạng thái erroneous của A không tự động làm bản B erroneous.

Ngược lại, gọi `loadClass` nhiều lần trên cùng loader thường trả về cùng định nghĩa đã nạp. Không thể yêu cầu cùng loader tạo lại một định nghĩa mới chỉ bằng cách gọi `loadClass` lần nữa.

### 2.3 JVM đồng bộ initialization giữa các thread

Initialization được điều phối bằng initialization lock gắn với lớp. Khi một thread bắt đầu khởi tạo lớp, thread khác cần sử dụng lớp đó sẽ chờ cho đến khi initialization hoàn tất.

- Nếu initializer hoàn tất bình thường, các thread đang chờ được tiếp tục và quan sát trạng thái đã khởi tạo theo các bảo đảm đồng bộ của JVM.
- Nếu initializer thất bại, JVM đánh dấu lớp erroneous và đánh thức các thread đang chờ. Những thread này thấy trạng thái erroneous và không chạy initializer lần nữa.
- Nếu chính thread đang khởi tạo lớp lại yêu cầu initialization của chính lớp đó (đường gọi đệ quy), JVM nhận biết thread sở hữu initialization và không chờ chính nó. Điều này có thể khiến code trong initializer quan sát các giá trị static mặc định hoặc trạng thái mới gán một phần.

Vì vậy, static initializer không nên gọi qua nhiều lớp theo chu trình phức tạp nếu thứ tự phụ thuộc vào giá trị static của nhau.

## 3. JVM xử lý exception trong `<clinit>` như thế nào?

### 3.1 Throwable không phải `Error` được bọc trong `ExceptionInInitializerError`

Theo quy tắc initialization của JVM, nếu mã khởi tạo kết thúc bất thường với throwable `E` và `E` **không phải instance của `Error`**, JVM tạo một `ExceptionInInitializerError` dùng `E` làm nguyên nhân. Lỗi bọc này được truyền cho thread đang kích hoạt initialization.

Ví dụ:

```java
final class BrokenConfig {
    static final int PORT = Integer.parseInt("not-a-port");

    static int port() {
        return PORT;
    }
}
```

`Integer.parseInt` ném `NumberFormatException`, là một `RuntimeException` và không phải `Error`. Khi chương trình lần đầu gọi `BrokenConfig.port()`, JVM khởi tạo lớp, `<clinit>` thất bại và caller nhận `ExceptionInInitializerError`. Cause của lỗi là `NumberFormatException`.

Một số throwable khác có thể được bọc tương tự nếu chúng không phải `Error`, ví dụ `NullPointerException`, `IllegalArgumentException` hoặc exception được ném từ lời gọi trong static initializer.

### 3.2 Nếu initializer ném `Error`, JVM truyền lỗi đó ra

Nếu throwable gây thất bại đã là một `Error`, JVM không tạo thêm `ExceptionInInitializerError` bên ngoài. Ví dụ:

```java
public class BrokenNativeSetup {
    static {
        throw new AssertionError("required invariant is false");
    }
}
```

Lần active use đầu tiên của `BrokenNativeSetup` nhận `AssertionError`. Các loại `Error` khác, chẳng hạn `OutOfMemoryError`, `LinkageError` hoặc một `ExceptionInInitializerError` đã được ném từ initializer khác, cũng được truyền theo quy tắc này.

Do đó, không phải mọi lỗi khởi tạo thất bại đều có lớp ngoài cùng là `ExceptionInInitializerError`. Khi phân tích, hãy đọc loại throwable đầu tiên được ném và toàn bộ cause chain.

### 3.3 JVM đánh dấu lớp erroneous dù đã bọc hay không

Sau khi initialization kết thúc bất thường, JVM đánh dấu định nghĩa lớp là erroneous trước khi báo lỗi cho thread gọi. Việc bọc throwable trong `ExceptionInInitializerError` chỉ là cách biểu diễn lỗi của lần đầu tiên; nó không làm trạng thái lớp trở lại chưa khởi tạo.

```mermaid
flowchart TD
    A[Active use lần đầu] --> B[JVM chạy <clinit>]
    B --> C{Initializer hoàn tất?}
    C -- Có --> D[Đánh dấu initialized]
    D --> E[Active use sau dùng lớp bình thường]
    C -- Không --> F{Throwable có phải Error?}
    F -- Không --> G[Bọc trong ExceptionInInitializerError]
    F -- Có --> H[Truyền Error ban đầu]
    G --> I[Đánh dấu erroneous]
    H --> I
    I --> J[Active use về sau]
    J --> K[NoClassDefFoundError]
```

## 4. Vì sao lần sử dụng tiếp theo ném `NoClassDefFoundError`?

### 4.1 JVM không thử khởi tạo lại

Khi một thread yêu cầu initialization của lớp đã ở trạng thái erroneous, JVM ném `NoClassDefFoundError`. JVM không chạy lại `<clinit>`, ngay cả khi nguyên nhân ban đầu có vẻ tạm thời, ví dụ cấu hình hệ thống vừa được sửa hoặc dịch vụ bên ngoài đã hoạt động trở lại.

Vì thế, một chương trình có thể thấy hai loại lỗi khác nhau:

1. Thread kích hoạt lần đầu nhận `ExceptionInInitializerError` (hoặc `Error` gốc nếu throwable đã là `Error`).
2. Các lần active use sau nhận `NoClassDefFoundError`, thường có thông điệp kiểu `Could not initialize class ...` trên HotSpot.

`NoClassDefFoundError` vốn cũng được dùng khi JVM không thể tìm/định nghĩa một lớp cần thiết. Khi message nói rõ `Could not initialize class`, hãy tìm lỗi initialization xảy ra trước đó thay vì chỉ kiểm tra classpath.

### 4.2 Ví dụ quan sát hai lần truy cập

```java
final class BrokenConfig {
    static final int PORT = Integer.parseInt(
        System.getProperty("app.port", "invalid")
    );

    static int port() {
        return PORT;
    }
}

public class Main {
    public static void main(String[] args) {
        try {
            System.out.println(BrokenConfig.port());
        } catch (ExceptionInInitializerError e) {
            System.err.println("First failure: " + e);
            System.err.println("Root cause: " + e.getCause());
        }

        try {
            System.out.println(BrokenConfig.port());
        } catch (NoClassDefFoundError e) {
            System.err.println("Later use: " + e);
        }
    }
}
```

Với thuộc tính `app.port` không phải số, lần gọi đầu tiên chạy `<clinit>`, gặp `NumberFormatException` và nhận `ExceptionInInitializerError`. Lần gọi thứ hai không chạy lại `Integer.parseInt`; JVM thấy `BrokenConfig` đã erroneous và ném `NoClassDefFoundError`.

Để tương thích với code cũ, `ExceptionInInitializerError` còn có phương thức `getException()`. Trong code hiện đại, ưu tiên `getCause()` để đọc nguyên nhân theo cơ chế cause chung của `Throwable`.

### 4.3 Không nhầm lỗi lần sau với nguyên nhân ban đầu

Thông báo `NoClassDefFoundError` ở lần truy cập sau thường không chứa toàn bộ stack trace của lỗi đầu tiên. Nếu log chỉ ghi lỗi thứ hai, nguyên nhân gốc có thể đã bị bỏ lỡ.

Khi ghi log ở biên khởi động ứng dụng, nên lưu toàn bộ exception và cause chain của lần active use đầu tiên. Tránh chỉ log `e.getMessage()` vì thông tin quan trọng thường nằm trong nested cause và stack trace của `<clinit>`.

## 5. Điều gì xảy ra với static field và side effect khi khởi tạo thất bại?

### 5.1 Không có rollback tự động

Trước khi chạy `<clinit>`, giai đoạn preparation đã cấp phát vùng lưu trữ cho static field và gán giá trị mặc định theo kiểu. Sau đó `<clinit>` thực thi các phép gán và lời gọi theo thứ tự.

Nếu initializer thất bại giữa chừng, JVM không chạy một giao dịch rollback để hoàn tác các side effect đã xảy ra. Ví dụ:

```java
public class StartupRegistry {
    static final List<String> names = new ArrayList<>();

    static {
        names.add("first");
        registerWithExternalSystem();
        names.add("second");
        throw new IllegalStateException("startup failed");
    }
}
```

Lời gọi `registerWithExternalSystem()` có thể đã gửi request, ghi file hoặc tạo tài nguyên bên ngoài trước khi exception xảy ra. JVM đánh dấu lớp erroneous nhưng không tự hủy tác động ở hệ thống bên ngoài.

Không nên dựa vào việc đọc lại các static field đã được gán một phần để tiếp tục sử dụng lớp. Mọi active use cần initialization của định nghĩa lớp đó đều gặp lỗi vì trạng thái erroneous.

### 5.2 Giá trị mặc định và thứ tự gán

Static field nhận giá trị mặc định ở preparation: số là `0`, boolean là `false`, reference là `null`. Mã `<clinit>` mới thực hiện các initializer bằng Java. Nếu một static initializer gọi method khác trong khi lớp vẫn đang được khởi tạo bởi cùng thread, lời gọi đệ quy có thể nhìn thấy giá trị mặc định hoặc một phần giá trị đã gán.

Ví dụ:

```java
class CircularConfig {
    static int first = readSecond();
    static int second = 20;

    static int readSecond() {
        return second;
    }
}
```

Trong thứ tự này, `first` có thể nhận `0`, vì `second` chưa được initializer gán `20` khi `readSecond()` chạy. Đây là vấn đề thứ tự initialization; nó không nhất thiết gây `ExceptionInInitializerError`, nhưng minh họa vì sao static initializer không nên phụ thuộc vòng vào nhau.

## 6. Lớp con và các lớp phụ thuộc khi initializer thất bại

### 6.1 Superclass được khởi tạo trước subclass

Khi JVM khởi tạo một class, nó bảo đảm superclass cần thiết được khởi tạo trước khi chạy initializer của lớp con. Các superinterface khai báo default method cũng tham gia trình tự theo quy tắc của đặc tả.

Nếu initialization của superclass thất bại, initialization của subclass không thể tiếp tục bình thường. Lần active use đầu tiên của subclass nhận lỗi được truyền từ bước khởi tạo superclass; subclass cũng được đánh dấu erroneous. Các lần sử dụng sau của subclass sẽ gặp `NoClassDefFoundError` do trạng thái của chính định nghĩa subclass.

### 6.2 Một class lỗi không tự làm mọi class khác erroneous

Chỉ các định nghĩa lớp đang tham gia chuỗi initialization và bị kết thúc bất thường mới bị đánh dấu erroneous. Một lớp khác chỉ tham chiếu đến lớp lỗi không tự động trở thành erroneous nếu initializer của chính nó chưa thất bại.

Tuy nhiên, nếu `<clinit>` của lớp A chủ động gọi static method của lớp B và B thất bại, lỗi có thể truyền ngược ra initializer của A. Khi đó cả B và A đều có thể bị đánh dấu erroneous. Hãy đọc stack trace để xác định lớp nào khởi tạo thất bại đầu tiên và lớp nào chỉ bị ảnh hưởng dây chuyền.

## 7. Nhiều thread cùng chạm vào lớp đang khởi tạo

### 7.1 Thread đầu tiên thực hiện initializer

Giả sử hai thread cùng gọi `Service.start()` lần đầu. Một thread giành initialization lock và thực thi `<clinit>`. Thread còn lại chờ quá trình initialization kết thúc; nó không chạy một bản `<clinit>` song song cho cùng định nghĩa lớp.

Nếu initializer hoàn tất, cả hai thread có thể tiếp tục sử dụng lớp. Nếu initializer thất bại, thread thực hiện initialization nhận lỗi đầu tiên theo quy tắc bọc; thread chờ sau đó thấy trạng thái erroneous và nhận `NoClassDefFoundError`.

### 7.2 Tránh khởi tạo static kéo dài hoặc chờ tài nguyên không kiểm soát

Static initializer có thể thực thi I/O, gọi dịch vụ ngoài hoặc lấy lock của ứng dụng. Vì thread khác cần lớp đó phải chờ, một initializer chậm có thể làm nhiều thread cùng bị chặn. Nếu initializer tạo chu trình khóa giữa các lớp hoặc chờ một thread khác mà thread đó lại cần lớp đang khởi tạo, ứng dụng có thể deadlock.

Ví dụ không nên làm trong `<clinit>`:

- Kết nối database hoặc gọi HTTP không có timeout.
- Chờ executor task trong khi task cần gọi static method của chính lớp đang khởi tạo.
- Giữ lock ứng dụng rồi gọi initializer của lớp khác có thứ tự lock ngược lại.
- Đọc cấu hình phức tạp và tạo nhiều tài nguyên native không có quy trình cleanup rõ ràng.

## 8. Có thể khôi phục lớp erroneous không?

### 8.1 Không thể reset trạng thái trong cùng defining loader

Java không cung cấp API công khai để chuyển một định nghĩa lớp từ erroneous trở lại uninitialized. Gọi `Class.forName` lần nữa, tạo instance khác hoặc gọi static method khác không làm JVM chạy lại `<clinit>`.

Sửa system property, file cấu hình hoặc database sau lỗi cũng không thay đổi trạng thái của định nghĩa lớp đã thất bại. Phải sửa nguyên nhân và dùng một định nghĩa lớp mới trong một vòng đời phù hợp.

### 8.2 Các cách phục hồi thực tế

| Cách phục hồi | Khi phù hợp | Lưu ý |
|---|---|---|
| Khởi động lại JVM/process | Ứng dụng thông thường hoặc lỗi ở lớp cấu hình cốt lõi. | Cách rõ ràng nhất để tạo lại trạng thái runtime sạch sau khi sửa nguyên nhân. |
| Tạo class loader mới | Plugin container hoặc môi trường có hỗ trợ reload/isolation. | Lớp được nạp bởi loader mới là kiểu runtime mới; không thể trộn instance cũ và mới như cùng một kiểu. |
| Tách khởi tạo thành bước tường minh | Cần retry, timeout, báo lỗi cấu hình rõ ràng hoặc quản lý vòng đời tài nguyên. | Dùng factory/bootstrap method trả kết quả hoặc ném exception có kiểm soát thay vì đặt toàn bộ công việc vào static initializer. |

Không nên tạo class loader mới chỉ để né lỗi mà không quản lý vòng đời loader cũ. Thread, cache, static reference, context class loader hoặc object còn sống có thể giữ loader cũ và làm tăng bộ nhớ metadata.

### 8.3 Thiết kế initializer an toàn hơn

Thay vì kết nối hệ thống ngoài ngay trong static initializer:

```java
class DatabaseConfig {
    static final DataSource SOURCE = connectToDatabase();
}
```

có thể dùng bước bootstrap tường minh:

```java
final class DatabaseConfig {
    private DatabaseConfig() {}

    static DataSource createDataSource(AppSettings settings) {
        validate(settings);
        return connectToDatabase(settings);
    }
}

public final class Application {
    public static void main(String[] args) {
        AppSettings settings = AppSettings.load();
        DataSource dataSource = DatabaseConfig.createDataSource(settings);
        startServices(dataSource);
    }
}
```

Factory method cho phép caller bắt exception thông thường, áp dụng retry có giới hạn, đóng tài nguyên đã tạo một phần và quyết định có tiếp tục khởi động hay không. Nếu cần cache kết quả, hãy quản lý trạng thái bằng một thành phần lifecycle rõ ràng thay vì dựa vào việc JVM chỉ chạy `<clinit>` một lần.

## 9. Chẩn đoán ExceptionInInitializerError

### 9.1 Đọc exception đầu tiên và cause

Khi gặp `ExceptionInInitializerError`:

1. Tìm lớp có `<clinit>` trong stack trace.
2. Đọc `getCause()` để xác định exception gốc.
3. Nếu cause chưa có trong runtime cũ, kiểm tra `getException()` để tương thích với API lịch sử.
4. Tìm dòng static field initializer hoặc static block tương ứng.
5. Kiểm tra cấu hình, dependency, tài nguyên hoặc lời gọi method được thực hiện trong initializer.

Đừng dừng ở dòng `ExceptionInInitializerError`; đó thường chỉ là wrapper. `NumberFormatException`, `NullPointerException`, `IllegalArgumentException`, `IOException` được chuyển đổi hoặc lỗi cấu hình bên trong mới là nguyên nhân cần sửa.

### 9.2 Phân biệt lỗi đầu tiên và lỗi ở lần sau

| Dấu hiệu | Cách hiểu |
|---|---|
| `ExceptionInInitializerError` với cause là runtime exception | Lần initialization đầu thất bại do throwable không phải `Error`. |
| `AssertionError`, `OutOfMemoryError` hoặc `LinkageError` xuất hiện trực tiếp trong `<clinit>` | Initializer ném `Error`; JVM không bọc thêm `ExceptionInInitializerError`. |
| `NoClassDefFoundError: Could not initialize class ...` | Định nghĩa lớp đã bị đánh dấu erroneous bởi lần initialization trước. Tìm log của lần đầu. |
| `NoClassDefFoundError` đề cập lớp khác bị thiếu | Có thể là dependency không tìm thấy, kể cả khi nó phát sinh trong initializer. Xem cause và tên lớp cụ thể. |

### 9.3 Bật log class initialization

Với HotSpot trên JDK hiện đại, Unified Logging có thể giúp theo dõi hoạt động khởi tạo lớp:

```bash
java -Xlog:class+init=info -jar app.jar
```

Có thể kết hợp log nạp lớp:

```bash
java -Xlog:class+load=info,class+init=info -jar app.jar
```

Các tag và mức log có thể khác giữa phiên bản/bản phân phối; kiểm tra `java -Xlog:help` trên runtime đang dùng. Trên JDK cũ, `-verbose:class` chủ yếu cho biết class loading và không thay thế đầy đủ log initialization.

### 9.4 Dùng javap để xem `<clinit>`

```bash
javap -c -v -p com.acme.RuntimeSettings
```

Tìm phần `<clinit>` để xem thứ tự lệnh, các static field được gán, method được gọi và hằng số được nạp. Nếu stack trace trỏ đến dòng nguồn, đối chiếu với `LineNumberTable` trong class file.

### 9.5 Quy trình điều tra thực tế

1. Ghi lại exception đầu tiên, toàn bộ stack trace và cause chain.
2. Xác định lớp đang khởi tạo và thread kích hoạt active use.
3. Xem `<clinit>` bằng `javap -c -v -p` hoặc mã nguồn đúng phiên bản đã triển khai.
4. Kiểm tra static field initializer và static block theo đúng thứ tự.
5. Kiểm tra superclass/superinterface cần khởi tạo trước và các lớp được gọi từ initializer.
6. Xem class initialization log để xác định trình tự; nếu nhiều thread cùng chờ, lấy thread dump.
7. Sửa nguyên nhân, khởi chạy một process sạch hoặc một class loader mới có kiểm soát, rồi xác nhận initialization hoàn tất.

## 10. Những điểm cần ghi nhớ

- `<clinit>` thực thi static field initializer và static block theo thứ tự trong mã nguồn.
- Lần active use đầu tiên có thể kích hoạt initialization; loading hoặc class literal không đồng nghĩa với initialization.
- Nếu initializer ném throwable không phải `Error`, JVM bọc trong `ExceptionInInitializerError`. Nếu throwable đã là `Error`, JVM truyền lỗi đó ra.
- Sau khi initialization thất bại, JVM đánh dấu định nghĩa lớp là erroneous. Trạng thái này gắn với định nghĩa lớp và defining class loader.
- JVM không chạy lại `<clinit>` cho một định nghĩa erroneous. Những lần active use sau nhận `NoClassDefFoundError`, thường có thông điệp `Could not initialize class`.
- Thread kích hoạt đầu tiên có thể thấy lỗi gốc hoặc wrapper; các thread chờ và lần sử dụng sau thấy trạng thái erroneous.
- Static field và side effect đã xảy ra trước lỗi không được rollback tự động.
- Lỗi của superclass có thể làm initialization của subclass thất bại theo chuỗi.
- Không có API reset trạng thái erroneous trong cùng loader. Phục hồi thường cần restart process hoặc một class loader mới được quản lý đúng cách.
- Dùng `getCause()`, stack trace `<clinit>`, `-Xlog:class+init=info` và `javap -c -v -p` để tìm nguyên nhân đầu tiên.

Khi thấy `NoClassDefFoundError: Could not initialize class`, hãy tìm lần active use đầu tiên của lớp đó. `ExceptionInInitializerError` hoặc `Error` xuất hiện ở thời điểm đầu thường mới là bằng chứng giải thích vì sao định nghĩa lớp đã chuyển sang trạng thái erroneous và không thể được khởi tạo lại trong cùng JVM namespace.
