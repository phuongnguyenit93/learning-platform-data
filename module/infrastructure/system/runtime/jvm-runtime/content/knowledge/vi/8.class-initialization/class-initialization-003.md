# Thứ tự khởi tạo lớp cha, trường static và khối static

## 1. Vì sao thứ tự khởi tạo lớp quan trọng?

Trong Java, một lớp có thể khai báo trường `static`, khối khởi tạo `static { ... }` và kế thừa từ lớp khác. Các phần này không chạy tùy ý khi JVM đọc tệp `.class`. JVM thực hiện khởi tạo lớp theo quy tắc xác định để bảo đảm trạng thái static được thiết lập trước khi lớp được sử dụng chủ động.

Khi một lớp con được khởi tạo lần đầu, JVM xử lý lớp cha trước. Trong mỗi lớp, các phép gán khởi tạo trường static và các khối static chạy theo thứ tự xuất hiện trong phần thân lớp. Vì vậy, thứ tự khai báo trong mã nguồn có thể quyết định giá trị cuối cùng của trường và nội dung log khi ứng dụng khởi động.

Ví dụ, với `Child extends Parent`, thứ tự tổng quát là:

1. Chuẩn bị dữ liệu lớp và đặt giá trị mặc định cho các trường.
2. Khởi tạo lớp cha `Parent` nếu chưa được khởi tạo.
3. Khởi tạo các superinterface liên quan có khai báo default method theo quy tắc của JVM.
4. Chạy các khởi tạo trường static và khối static của `Child` theo thứ tự văn bản.
5. Sau khi khởi tạo lớp hoàn tất, JVM mới tiếp tục thao tác chủ động đang yêu cầu lớp, chẳng hạn tạo đối tượng hoặc gọi phương thức static.

Quy tắc này giúp các lớp cha thiết lập trạng thái nền trước khi lớp con sử dụng hoặc ghi đè hành vi dựa trên trạng thái đó.

## 2. Phân biệt loading, preparation và initialization

Khởi tạo lớp là một giai đoạn trong vòng đời lớp. Không nên nhầm việc JVM đã nạp lớp với việc mã static của lớp đã chạy.

| Giai đoạn | Việc chính | Mã static có chạy không? |
|---|---|---|
| Loading (nạp lớp) | Tìm bytecode và tạo định nghĩa lớp trong JVM | Chưa |
| Verification (xác minh) | Kiểm tra cấu trúc và tính hợp lệ của bytecode | Chưa |
| Preparation (chuẩn bị) | Cấp vùng lưu trữ cho trường static và đặt giá trị mặc định; xử lý giá trị hằng theo quy tắc class file | Chưa chạy các biểu thức khởi tạo thông thường |
| Resolution (phân giải) | Chuyển tham chiếu ký hiệu thành tham chiếu runtime khi cần | Không phải bước chạy khối static |
| Initialization (khởi tạo) | Thực thi các bộ khởi tạo tĩnh của lớp/interface | Có |

Trong giai đoạn preparation, trường static kiểu số nhận `0`, boolean nhận `false`, còn trường tham chiếu nhận `null`. Những phép gán như `static int count = 10` và mã trong `static { ... }` được thực hiện ở giai đoạn initialization, theo thứ tự quy định.

Có một ngoại lệ cần nhớ: trường `static final` là **constant variable** theo định nghĩa của Java (kiểu nguyên thủy hoặc `String`, được khởi tạo bằng constant expression) có thể được gán qua thuộc tính `ConstantValue` trong class file. Giá trị hằng này được thiết lập trong preparation. Trường `static final Integer`, hoặc trường có biểu thức khởi tạo gọi phương thức, không phải constant variable theo định nghĩa đó.

## 3. Điều gì kích hoạt initialization?

JVM không nhất thiết khởi tạo mọi lớp ngay khi ứng dụng khởi động. Một lớp thường được khởi tạo ngay trước lần sử dụng chủ động đầu tiên. Các thao tác điển hình kích hoạt initialization gồm:

- Tạo một instance của lớp bằng `new`.
- Gọi phương thức static được khai báo trong lớp (`invokestatic`).
- Đọc hoặc ghi trường static được khai báo trong lớp (`getstatic` hoặc `putstatic`), trừ trường hợp đọc constant variable theo quy tắc của Java.
- Một số thao tác phản chiếu hoặc API runtime yêu cầu khởi tạo lớp.
- Gọi `Class.forName(name)` dạng một tham số, vì dạng này yêu cầu khởi tạo lớp.

Các thao tác thường không tự kích hoạt initialization:

- Tham chiếu đến literal kiểu lớp như `SomeType.class`.
- Tạo mảng có thành phần là một kiểu lớp, ví dụ `new SomeType[10]`.
- Đọc một hằng compile-time được nhúng vào bytecode của lớp sử dụng.
- Nạp lớp bằng `Class.forName(name, false, loader)`, vì tham số `false` yêu cầu không khởi tạo.

Ví dụ:

```java
class Settings {
    static {
        System.out.println("Settings initialized");
    }

    static void printMode() {
        System.out.println("mode=production");
    }
}

public class TriggerDemo {
    public static void main(String[] args) throws Exception {
        System.out.println("before load");
        Class.forName("Settings", false, TriggerDemo.class.getClassLoader());
        System.out.println("after load");
        Settings.printMode();
    }
}
```

Với điều kiện loader tìm thấy `Settings`, kết quả minh họa:

```text
before load
after load
Settings initialized
mode=production
```

Lệnh `Class.forName(..., false, ...)` nạp lớp mà không chạy static initializer. Lời gọi `Settings.printMode()` là thao tác sử dụng static và kích hoạt initialization trước khi thân phương thức chạy.

### 3.1. Trường static được khai báo ở lớp cha

Khi truy cập một trường static thông qua tên lớp con nhưng trường thực sự được khai báo trong lớp cha, lớp được khởi tạo vì thao tác truy cập là lớp **khai báo trường**. Ví dụ, `Child.PARENT_VALUE` nếu `PARENT_VALUE` chỉ được khai báo trong `Parent` sẽ kích hoạt `Parent`; việc viết tên `Child` làm qualifier không tự động yêu cầu khởi tạo `Child`.

Điều này quan trọng khi đọc code có trường static kế thừa. Hãy xác định lớp khai báo trường hoặc phương thức, không chỉ nhìn tên lớp đứng trước dấu chấm.

## 4. Lớp cha luôn được khởi tạo trước lớp con

Khi JVM khởi tạo một lớp thông thường, nó bảo đảm superclass đã được khởi tạo trước. Nếu lớp cha có lớp cha khác, quá trình tiếp tục đệ quy lên trên. Sau phần lớp cha, JVM xử lý các superinterface có khai báo default method theo quy tắc đặc tả, rồi mới chạy khởi tạo static của lớp hiện tại.

Ví dụ:

```java
class Parent {
    static String PARENT_VALUE = mark("Parent: static field");

    static {
        mark("Parent: static block");
    }

    static String mark(String message) {
        System.out.println(message);
        return message;
    }
}

class Child extends Parent {
    static String CHILD_VALUE = mark("Child: static field");

    static {
        mark("Child: static block");
    }
}

public class ParentChildOrderDemo {
    public static void main(String[] args) {
        System.out.println("Before new Child");
        new Child();
        System.out.println("After new Child");
    }
}
```

Đầu ra:

```text
Before new Child
Parent: static field
Parent: static block
Child: static field
Child: static block
After new Child
```

Khi `new Child()` được thực hiện, JVM phải khởi tạo `Child` trước khi tạo instance. Vì `Child` kế thừa `Parent`, `Parent` được khởi tạo trước. Static initializer của mỗi lớp chỉ chạy một lần cho mỗi định nghĩa lớp trong JVM.

Nếu gọi `new Child()` lần thứ hai, các trường static và khối static không chạy lại. Lần tạo đối tượng tiếp theo chỉ thực hiện quy trình khởi tạo instance và constructor.

## 5. Trường static và khối static chạy theo thứ tự văn bản

Trong cùng một lớp, JVM thực hiện các bộ khởi tạo trường static và khối static theo thứ tự chúng xuất hiện trong phần thân lớp. Chúng không được gom thành hai nhóm riêng kiểu “tất cả trường trước, rồi tất cả khối”.

Ví dụ:

```java
class StartupSequence {
    static int first = mark("field A");

    static {
        mark("block A");
    }

    static int second = mark("field B");

    static {
        mark("block B");
    }

    static int mark(String label) {
        System.out.println(label);
        return 1;
    }
}

public class StaticTextOrderDemo {
    public static void main(String[] args) {
        System.out.println(StartupSequence.first);
    }
}
```

Đầu ra:

```text
field A
block A
field B
block B
1
```

Có thể hiểu các bộ khởi tạo static trong một lớp như một chuỗi thao tác được thực thi từ trên xuống dưới. Khi sắp xếp lại trường static hoặc khối static, hành vi khởi tạo có thể thay đổi dù tên và kiểu trường không đổi.

### 5.1. Ví dụ đọc trường trước khi đến dòng khởi tạo

Java đặt giá trị mặc định cho mọi trường trước khi chạy các initializer. Vì vậy, nếu một initializer gọi phương thức đọc trường static được khai báo ở phía dưới, phương thức có thể nhìn thấy giá trị mặc định.

```java
class DefaultsDuringInit {
    static int first = readSecond();
    static int second = 10;

    static int readSecond() {
        return second + 1;
    }
}

public class DefaultValueDemo {
    public static void main(String[] args) {
        System.out.println(DefaultsDuringInit.first);
        System.out.println(DefaultsDuringInit.second);
    }
}
```

Kết quả:

```text
1
10
```

Khi `first` được khởi tạo, `second` vẫn đang mang giá trị mặc định `0`; vì thế `readSecond()` trả về `1`. Sau đó initializer của `second` mới gán `10`. Ví dụ này gọi getter qua một phương thức để tránh lỗi biên dịch về forward reference khi tham chiếu trực tiếp đến trường khai báo phía sau trong một số ngữ cảnh.

Tránh để static initializer phụ thuộc vào trường chưa được thiết lập. Nếu có phụ thuộc giữa các trường, hãy sắp xếp thứ tự rõ ràng hoặc gom logic vào một phương thức khởi tạo có chủ đích.

## 6. Thứ tự với interface có default method

Quy tắc khởi tạo interface có một điểm khác với class: **khởi tạo một interface không tự động khởi tạo các superinterface của nó**. Tuy nhiên, khi khởi tạo một class, JVM sẽ khởi tạo các superinterface trong hệ phân cấp có khai báo ít nhất một default method, theo thứ tự quy định và xử lý đệ quy các superinterface liên quan.

Ví dụ:

```java
class InitLog {
    static String show(String text) {
        System.out.println(text);
        return text;
    }
}

interface RootFeature {
    String ROOT = InitLog.show("RootFeature initialized");

    default void rootAction() {}
}

interface ExtraFeature extends RootFeature {
    String EXTRA = InitLog.show("ExtraFeature initialized");

    default void extraAction() {}
}

class BaseService implements ExtraFeature {
    static String BASE = InitLog.show("BaseService initialized");
}

class SpecialService extends BaseService {
    static String SPECIAL = InitLog.show("SpecialService initialized");
}

public class InterfaceInitOrderDemo {
    public static void main(String[] args) {
        new SpecialService();
    }
}
```

Khi khởi tạo `SpecialService`, lớp cha `BaseService` được khởi tạo trước. Trong quá trình khởi tạo `BaseService`, các superinterface liên quan có default method được xử lý theo thứ tự: `RootFeature` trước `ExtraFeature`, sau đó mới đến static initializer của `BaseService`. Tiếp theo, JVM chạy initializer của `SpecialService`.

Đầu ra minh họa:

```text
RootFeature initialized
ExtraFeature initialized
BaseService initialized
SpecialService initialized
```

Nếu một interface không khai báo default method, việc khởi tạo một class triển khai interface đó không tự động làm interface được khởi tạo chỉ vì quan hệ `implements` tồn tại. Interface vẫn được khởi tạo khi chính nó được sử dụng chủ động theo quy tắc initialization.

## 7. Constant variable và trường static final

Không phải mọi trường `static final` đều là hằng compile-time. Java chỉ xem một trường là **constant variable** khi nó có kiểu nguyên thủy hoặc `String`, được khai báo `final` và khởi tạo bằng constant expression.

```java
class AppConfig {
    static {
        System.out.println("AppConfig initialized");
    }

    static final int MAX_RETRIES = 3;
    static final String MODE = "production";
    static final Integer TIMEOUT_SECONDS = 30;
    static final int DYNAMIC_LIMIT = Integer.parseInt("30");
}

public class ConstantDemo {
    public static void main(String[] args) {
        System.out.println(AppConfig.MAX_RETRIES);
        System.out.println(AppConfig.MODE);
        System.out.println(AppConfig.TIMEOUT_SECONDS);
    }
}
```

Hai trường `MAX_RETRIES` và `MODE` là constant variable. Compiler có thể nhúng giá trị của chúng vào bytecode của lớp sử dụng; đọc chúng không yêu cầu khởi tạo `AppConfig`. `TIMEOUT_SECONDS` có kiểu wrapper `Integer`, còn `DYNAMIC_LIMIT` gọi phương thức trong biểu thức khởi tạo, nên cả hai không phải constant variable. Lần đọc `TIMEOUT_SECONDS` kích hoạt initialization của `AppConfig` trước khi giá trị được truy cập.

Đầu ra có thể quan sát:

```text
3
production
AppConfig initialized
30
```

Điều này cũng giải thích một số vấn đề khi nâng cấp thư viện: nếu một trường hằng được nhúng vào bytecode của ứng dụng, thay đổi giá trị hằng trong thư viện không nhất thiết có hiệu lực với ứng dụng đã biên dịch trước đó. Cần biên dịch lại consumer nếu muốn nhận giá trị constant mới.

## 8. Initialization chỉ diễn ra một lần và có đồng bộ hóa

JVM bảo đảm initialization của một định nghĩa lớp/interface diễn ra một lần. Khi nhiều luồng cùng lần đầu sử dụng một lớp:

1. Một luồng giành quyền thực hiện quá trình initialization.
2. Luồng đó chạy initializer theo đúng thứ tự.
3. Luồng khác cần sử dụng lớp sẽ chờ cho đến khi initialization hoàn tất.
4. Khi initialization thành công, các luồng tiếp theo sử dụng trạng thái đã được thiết lập.

Việc đồng bộ hóa initialization do JVM quản lý. Lập trình viên không cần tự bọc static initializer bằng `synchronized`. Cơ chế này cũng tạo ra bảo đảm an toàn công bố cho trạng thái static được thiết lập trong quá trình khởi tạo thành công.

Nếu cùng luồng đang khởi tạo một lớp lại yêu cầu khởi tạo chính lớp đó (trực tiếp hoặc gián tiếp), JVM nhận biết quá trình đang diễn ra và không chạy initializer lặp lại. Tuy nhiên, các trường chưa được gán có thể vẫn mang giá trị mặc định. Đây là một nguyên nhân khiến phụ thuộc vòng giữa các static initializer tạo ra kết quả khó hiểu.

## 9. Phụ thuộc vòng giữa các lớp

Ví dụ:

```java
class Alpha {
    static int VALUE = Beta.VALUE + 1;
}

class Beta {
    static int VALUE = Alpha.VALUE + 1;
}

public class CircularInitDemo {
    public static void main(String[] args) {
        System.out.println(Alpha.VALUE);
        System.out.println(Beta.VALUE);
    }
}
```

Nếu `Alpha` được khởi tạo trước, `Alpha.VALUE` ban đầu là `0`. Khi initializer của `Alpha` đọc `Beta.VALUE`, JVM bắt đầu khởi tạo `Beta`. Trong lúc đó, `Beta` đọc `Alpha.VALUE`; vì cùng luồng đã ở giữa quá trình khởi tạo `Alpha`, JVM không chạy lại `Alpha` và giá trị hiện tại vẫn là `0`. `Beta.VALUE` trở thành `1`, sau đó `Alpha.VALUE` trở thành `2`.

Đầu ra minh họa:

```text
2
1
```

Nếu chương trình bắt đầu bằng `Beta.VALUE`, kết quả có thể khác vì thứ tự khởi tạo ban đầu khác. Tránh thiết kế static initializer của hai lớp gọi lẫn nhau hoặc đọc trạng thái static chưa sẵn sàng. Có thể chuyển việc thiết lập phụ thuộc sang factory hoặc bước bootstrap tường minh để kiểm soát thứ tự.

## 10. Khi static initializer thất bại

Nếu mã trong static field initializer hoặc static block ném ngoại lệ, quá trình initialization thất bại. JVM đánh dấu định nghĩa lớp đó ở trạng thái erroneous; nó không thử chạy lại initializer như một lần khởi động mới.

Ví dụ:

```java
class BrokenConfig {
    static {
        if (System.getProperty("app.mode") == null) {
            throw new IllegalStateException("app.mode is required");
        }
    }

    static void touch() {
        // Phuong thuc rong de kich hoat initialization khi duoc goi.
    }
}

public class InitFailureDemo {
    public static void main(String[] args) {
        try {
            System.out.println(BrokenConfig.class.getName());
            BrokenConfig.touch();
        } catch (Throwable error) {
            error.printStackTrace();
        }
    }
}
```

Đoạn mã minh họa lỗi có thể xuất hiện khi lớp được sử dụng chủ động; chỉ lấy class literal `BrokenConfig.class` không bắt buộc khởi tạo lớp. Nếu initializer ném một ngoại lệ không phải `Error`, JVM thường bọc nó trong `ExceptionInInitializerError`. Các lần sử dụng chủ động sau có thể nhận `NoClassDefFoundError` vì lớp đã bị đánh dấu không thể khởi tạo.

Khi điều tra, hãy tìm **lỗi đầu tiên** và nguyên nhân gốc trong stack trace. `NoClassDefFoundError: Could not initialize class ...` xuất hiện ở lần dùng sau có thể chỉ là hậu quả của lần initialization thất bại trước đó.

## 11. Quan sát thứ tự khởi tạo trong bytecode

Trình biên dịch Java thường gom các phép gán trường static thông thường và khối static của một lớp vào phương thức khởi tạo lớp có tên đặc biệt là `<clinit>` trong bytecode.

Với ví dụ `StartupSequence`, có thể biên dịch và xem bytecode:

```bash
javac -d out StaticTextOrderDemo.java
javap -c -p -classpath out StartupSequence
```

Trong output, tìm phần:

```text
static {};
  Code:
     ...
```

Tên hiển thị của `javap` có thể là `static {}`; trong class file, phương thức khởi tạo lớp có tên `<clinit>` và descriptor `()V`. Các instruction trong đó phản ánh thứ tự các initializer được compiler tạo ra.

Có thể dùng `javap -v` để xem thêm thuộc tính `ConstantValue` của constant variable:

```bash
javap -v -classpath out AppConfig
```

Nếu trường có giá trị hằng được compiler ghi vào thuộc tính `ConstantValue`, đó là một dấu hiệu để phân biệt với phép gán được thực hiện trong `<clinit>`. Cấu trúc bytecode cụ thể phụ thuộc compiler, nhưng hành vi quan sát được phải tuân thủ đặc tả Java.

## 12. Quy trình đọc một tình huống khởi tạo lớp

Khi cần giải thích vì sao một dòng log hoặc giá trị static xuất hiện trước/sau dòng khác, hãy kiểm tra theo trình tự:

1. Xác định thao tác nào kích hoạt initialization: `new`, gọi static method, đọc/ghi static field hay API phản chiếu.
2. Xác định lớp thực sự được khởi tạo và defining class loader của nó.
3. Lần theo superclass chain từ trên xuống để biết lớp cha nào chưa khởi tạo.
4. Kiểm tra các superinterface khai báo default method và thứ tự khai báo trong `implements`/`extends`.
5. Trong từng lớp, đọc các field initializer và static block theo thứ tự từ trên xuống.
6. Phân biệt constant variable được thiết lập trong preparation với phép gán static thông thường.
7. Tìm phụ thuộc vòng hoặc phương thức được gọi gián tiếp trong initializer.
8. Nếu có lỗi, tìm exception đầu tiên trong `<clinit>` và kiểm tra trạng thái erroneous ở các lần sử dụng sau.

## 13. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| JVM chạy tất cả static field trước rồi mới chạy static block | Field initializer và static block chạy xen kẽ theo thứ tự xuất hiện trong lớp |
| Khởi tạo lớp con thì static của con chạy trước | Superclass được khởi tạo trước lớp con |
| Nạp lớp đồng nghĩa với chạy static initializer | Loading và initialization là hai giai đoạn khác nhau |
| Mọi `static final` đều là hằng compile-time | Chỉ constant variable kiểu nguyên thủy hoặc `String` với constant expression đáp ứng định nghĩa |
| Implement một interface thì luôn khởi tạo interface đó | Class initialization chỉ kéo theo các superinterface có default method theo quy tắc đặc tả |
| Đọc `Child.PARENT_FIELD` luôn khởi tạo Child | Nếu field được khai báo ở Parent, lớp khai báo field là lớp được khởi tạo bởi thao tác truy cập đó |
| Static initializer có thể chạy lại nếu lần trước lỗi | Lớp đã lỗi initialization được đánh dấu erroneous; lần dùng sau có thể nhận `NoClassDefFoundError` |
| Tạo `SomeType.class` luôn chạy static block | Class literal không tự kích hoạt initialization |

## 14. Tự kiểm tra kiến thức

1. Phân biệt preparation với initialization. Giá trị mặc định của trường static được thiết lập ở bước nào?
2. Khi gọi `new Child()`, vì sao static initializer của `Parent` chạy trước?
3. Trong một lớp, thứ tự field initializer và static block được xác định như thế nào?
4. Vì sao đọc một trường `static final int` có constant expression có thể không khởi tạo lớp khai báo nó?
5. `Class.forName(name, false, loader)` khác `Class.forName(name)` ở điểm nào?
6. Khi một class triển khai interface có default method, interface nào có thể được khởi tạo trước static initializer của class?
7. Vì sao một static initializer có thể đọc giá trị `0` của trường được khai báo phía dưới?
8. JVM xử lý thế nào khi nhiều luồng đồng thời yêu cầu khởi tạo cùng một lớp?
9. Phụ thuộc vòng giữa hai static initializer có thể tạo ra kết quả nào?
10. Vì sao lỗi `NoClassDefFoundError` có thể xuất hiện sau một `ExceptionInInitializerError`?

## 15. Ghi nhớ

JVM đặt giá trị mặc định cho trường static trong preparation, sau đó initialization chạy khi lớp được sử dụng chủ động. Khi khởi tạo một class, JVM khởi tạo superclass trước, xử lý các superinterface có default method theo quy tắc đặc tả, rồi thực thi field initializer và static block của lớp theo thứ tự văn bản. Constant variable có thể được thiết lập sớm trong preparation và được nhúng vào bytecode consumer. Hiểu đúng thứ tự này giúp giải thích log khởi động, giá trị static bất ngờ, phụ thuộc vòng và lỗi trong `<clinit>`.
