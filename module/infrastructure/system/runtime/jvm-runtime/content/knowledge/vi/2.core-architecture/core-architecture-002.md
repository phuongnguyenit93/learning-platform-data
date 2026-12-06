# Luồng đi của một lớp từ lúc được tìm thấy đến khi gọi phương thức

## 1. Bức tranh tổng thể

Khi một chương trình Java cần dùng một lớp, JVM phải tìm được định nghĩa lớp, nạp nó vào runtime, kiểm tra và liên kết các tham chiếu cần thiết, rồi khởi tạo lớp khi có thao tác sử dụng chủ động. Sau đó, khi bytecode gọi một phương thức, JVM phân giải tham chiếu đến phương thức và chọn cách thực thi phù hợp với loại lời gọi.

Đây là một chuỗi hoạt động có liên hệ nhưng không đồng nghĩa với nhau:

- **Loading – nạp lớp:** tìm bytecode và tạo định nghĩa lớp trong JVM.
- **Linking – liên kết:** xác minh bytecode, chuẩn bị dữ liệu lớp và phân giải các tham chiếu ký hiệu.
- **Initialization – khởi tạo:** chạy bộ khởi tạo tĩnh của lớp.
- **Method invocation – gọi phương thức:** thực hiện lệnh gọi, chọn phương thức đích, tạo frame thực thi và trả kết quả hoặc truyền ngoại lệ về caller.

```mermaid
flowchart TD
    A[Chuong trinh can mot lop] --> B[Class Loader tim dinh nghia]
    B --> C[Loading: nap bytecode va tao lop]
    C --> D[Linking]
    D --> E[Verification: xac minh]
    E --> F[Preparation: chuan bi du lieu]
    F --> G[Resolution: phan giai tham chieu]
    G --> H[Initialization: chay clinit khi can]
    H --> I[Bytecode thuc hien lenh goi phuong thuc]
    I --> J[Phan giai va chon phuong thuc dich]
    J --> K[Tao frame va thuc thi]
    K --> L[Tra ket qua hoac nem ngoai le]
```

Không phải tất cả các lớp đều được nạp ngay khi JVM khởi động. Lớp thường được nạp khi có nhu cầu, và một số tham chiếu có thể chỉ được phân giải khi lệnh bytecode tương ứng thực sự cần đến. Vì vậy, thời điểm nhìn thấy log nạp lớp, thời điểm chạy static initializer và thời điểm gọi phương thức có thể cách nhau.

## 2. JVM tìm lớp ở đâu?

Mỗi lớp Java có một tên nhị phân, ví dụ `com.example.payment.PaymentService`. Khi mã nguồn được biên dịch, tham chiếu đến kiểu và thành viên thường được ghi vào constant pool của tệp `.class` dưới dạng thông tin ký hiệu. Khi runtime cần lớp, cơ chế nạp lớp sẽ tìm bytecode theo môi trường và quy tắc của class loader.

Nguồn tìm lớp thường gồm:

- **Classpath:** nơi chứa thư mục lớp đã biên dịch và các tệp JAR dùng bởi ứng dụng.
- **Module path:** nơi chứa các module Java, có thể là module đóng gói trong JAR hoặc module dạng thư mục.
- **Nguồn do class loader tùy chỉnh cung cấp:** ví dụ plugin, ứng dụng server, framework hoặc môi trường nạp lớp từ một kho lưu trữ riêng.

JVM không tự tìm mọi tệp `.class` trên toàn bộ ổ đĩa. Class loader nhận trách nhiệm xác định nơi lấy định nghĩa lớp. Cấu hình sai classpath/module path, thiếu JAR hoặc dùng nhầm class loader có thể khiến lớp không được tìm thấy dù tệp vẫn tồn tại ở một vị trí khác trên máy.

### 2.1. Class loader và cơ chế ủy quyền

Trong Java, `ClassLoader` là API dùng để nạp lớp. Các bộ nạp lớp tích hợp thường được nhắc đến gồm:

- **Bootstrap Class Loader:** nạp các lớp nền tảng cốt lõi của Java.
- **Platform Class Loader:** nạp các lớp thuộc nền tảng Java.
- **Application Class Loader:** nạp các lớp ứng dụng từ classpath hoặc module path tương ứng.

Ứng dụng có thể tạo class loader tùy chỉnh bằng cách kế thừa `ClassLoader` hoặc dùng các cơ chế nạp lớp phù hợp với kiến trúc ứng dụng. Ví dụ, máy chủ ứng dụng có thể dùng các loader riêng để cô lập thư viện của từng ứng dụng hoặc từng plugin.

Mô hình phổ biến là **parent delegation** (ủy quyền cho loader cha): loader kiểm tra lớp đã được nạp hay chưa, hỏi loader cha trước, rồi mới tự tìm định nghĩa nếu cha không tìm thấy. Cách này giúp những lớp nền tảng được nạp thống nhất và hạn chế việc ứng dụng vô tình thay thế các lớp cốt lõi. Tuy nhiên, một số framework hoặc container có thể áp dụng chiến lược child-first hay quy tắc riêng cho một số package.

```mermaid
flowchart TD
    A[Application Class Loader] --> B{Da nap lop?}
    B -->|Co| C[Tra ve Class da nap]
    B -->|Chua| D[Hoi Platform Class Loader]
    D --> E{Loader cha tim thay?}
    E -->|Co| F[Su dung dinh nghia cua cha]
    E -->|Khong| G[Tu tim trong nguon cua minh]
    G --> H{Tim thay bytecode?}
    H -->|Co| I[Define Class]
    H -->|Khong| J[ClassNotFoundException]
```

Sơ đồ thể hiện ý tưởng ủy quyền thông dụng; chi tiết thực tế phụ thuộc loader, module và cách triển khai. `ClassLoader.loadClass()` có thể trả về lớp đã nạp hoặc yêu cầu tìm định nghĩa mới. Việc nạp và việc phân giải liên kết là hai khái niệm riêng, dù một loader có thể yêu cầu JVM resolve lớp trong quá trình xử lý.

### 2.2. Danh tính của một lớp

Một lớp trong JVM được nhận diện bởi **tên nhị phân và defining class loader** (class loader đã định nghĩa lớp đó). Vì vậy, hai class loader khác nhau có thể định nghĩa hai lớp cùng tên nhưng JVM vẫn xem chúng là hai kiểu khác nhau.

Điều này rất quan trọng trong ứng dụng có plugin hoặc nhiều module triển khai độc lập. Một đối tượng được tạo từ `com.example.Plugin` do loader A định nghĩa có thể không ép kiểu được sang `com.example.Plugin` do loader B định nghĩa. Lỗi có thể xuất hiện dưới dạng `ClassCastException` dù tên lớp trong thông báo giống nhau.

Khi điều tra vấn đề class loading, cần xem cả tên lớp lẫn class loader định nghĩa nó. Chỉ tìm thấy một JAR có tên đúng chưa đủ để chứng minh ứng dụng đang dùng đúng định nghĩa lớp.

## 3. Loading: nạp và định nghĩa lớp

Trong giai đoạn **loading**, JVM lấy dữ liệu định nghĩa lớp từ class loader và tạo biểu diễn runtime cho lớp đó. Với lớp thông thường, dữ liệu nguồn là bytecode trong tệp `.class`; một class loader tùy chỉnh cũng có thể tạo bytecode hoặc lấy nó từ nguồn khác.

Một tệp `.class` chứa magic number, phiên bản class file, constant pool, thông tin truy cập, lớp cha, interface, trường, phương thức và các thuộc tính. JVM đọc cấu trúc này để tạo định nghĩa lớp mà runtime có thể sử dụng.

Nạp lớp không có nghĩa là chạy toàn bộ mã static của lớp. Ví dụ, yêu cầu lấy đối tượng `Class` bằng `Class.forName(name, false, loader)` có thể nạp lớp mà không yêu cầu khởi tạo nó. Đây là cách hữu ích khi muốn kiểm tra sự tồn tại hoặc metadata của plugin trước khi thực sự sử dụng.

Ví dụ:

```java
ClassLoader loader = Thread.currentThread().getContextClassLoader();

// Yêu cầu nạp lớp nhưng không khởi tạo static initializer.
Class<?> type = Class.forName("com.example.Plugin", false, loader);

System.out.println(type.getName());
```

Lệnh `Class.forName(String)` dạng một tham số mặc định yêu cầu khởi tạo lớp. Dạng ba tham số cho phép chỉ định rõ có khởi tạo hay không và dùng class loader nào.

## 4. Linking: xác minh, chuẩn bị và phân giải

Sau khi lớp được nạp, JVM thực hiện **linking**. Đặc tả JVM chia liên kết thành ba hoạt động chính: verification, preparation và resolution. Một số bước phân giải có thể được trì hoãn đến lúc tham chiếu cần được sử dụng.

### 4.1. Verification – xác minh bytecode

JVM kiểm tra tệp class và bytecode có hợp lệ theo đặc tả hay không. Việc xác minh giúp bảo đảm các lệnh bytecode tuân thủ những ràng buộc về kiểu, stack, quyền truy cập và cấu trúc điều khiển trước khi được thực thi.

Ví dụ, bytecode không hợp lệ có thể cố sử dụng một giá trị như thể nó có kiểu không tương thích, thao tác stack sai hoặc vi phạm quy tắc định dạng class file. Nếu phát hiện lỗi, JVM có thể từ chối lớp và ném lỗi thuộc nhóm `LinkageError`, chẳng hạn `VerifyError`.

Xác minh bytecode không thay thế kiểm thử logic nghiệp vụ. Một lớp có bytecode hợp lệ vẫn có thể chứa lỗi tính toán, lỗi đồng thời hoặc hành vi sai về mặt chức năng.

### 4.2. Preparation – chuẩn bị dữ liệu lớp

JVM cấp phát vùng lưu trữ cho các biến lớp (`static`) và thiết lập giá trị mặc định theo kiểu dữ liệu. Ví dụ, trường `static int count` có giá trị mặc định là `0`, trường tham chiếu có giá trị mặc định là `null`.

Giá trị khởi tạo được viết trong mã nguồn, như `static int count = 10`, thường được thực hiện trong giai đoạn initialization thông qua mã khởi tạo tĩnh. Có ngoại lệ quan trọng: trường `static final` có giá trị hằng tại thời điểm biên dịch và được biểu diễn bằng thuộc tính `ConstantValue` có thể được gán trong giai đoạn preparation theo đặc tả.

Preparation không chạy thân phương thức `static { ... }` và không tạo các đối tượng ứng dụng theo mọi phép gán static thông thường. Nó thiết lập trạng thái dữ liệu ban đầu để giai đoạn khởi tạo tiếp tục.

### 4.3. Resolution – phân giải tham chiếu ký hiệu

Trong constant pool của tệp class có thể có các tham chiếu ký hiệu đến lớp, trường hoặc phương thức. Chẳng hạn, bytecode của `orderService.save()` cần biểu diễn thông tin về lớp/interface, tên phương thức và descriptor (mô tả tham số cùng kiểu trả về).

**Resolution** chuyển tham chiếu ký hiệu thành tham chiếu trực tiếp mà runtime có thể sử dụng. JVM kiểm tra lớp hoặc interface đích, tìm thành viên phù hợp và áp dụng các quy tắc truy cập. Nếu không tìm thấy thành viên hoặc quyền truy cập không hợp lệ, lỗi liên kết có thể xuất hiện khi tham chiếu được phân giải.

Resolution có thể được thực hiện sớm hoặc trì hoãn. Vì vậy, một ứng dụng có thể khởi động thành công nhưng chỉ gặp `NoSuchMethodError` khi một nhánh ít được chạy lần đầu gọi đến phương thức đã bị thay đổi hoặc thiếu trong dependency runtime.

Phân giải tham chiếu không đồng nghĩa với chọn xong mọi implementation của lời gọi đa hình. Với lời gọi virtual hoặc interface, JVM còn phải chọn implementation dựa trên lớp thực tế của đối tượng nhận tại thời điểm gọi.

## 5. Initialization: khi nào mã static được chạy?

**Initialization** là giai đoạn JVM thực thi các bộ khởi tạo tĩnh của lớp hoặc interface. Mã nguồn như `static { ... }` và phép gán static thông thường được biên dịch vào phương thức khởi tạo lớp có tên đặc biệt `<clinit>` nếu cần.

Một lớp thường được khởi tạo ngay trước lần sử dụng chủ động đầu tiên. Các thao tác thường kích hoạt khởi tạo gồm:

- Tạo instance bằng `new`.
- Gọi phương thức static của lớp (`invokestatic`).
- Đọc hoặc ghi trường static không phải hằng số thời điểm biên dịch (`getstatic`, `putstatic`).
- Một số thao tác phản chiếu hoặc API Java yêu cầu khởi tạo lớp.

Ngược lại, chỉ tham chiếu đến literal kiểu lớp như `SomeType.class`, hoặc đọc một hằng số compile-time được nhúng vào mã gọi, không nhất thiết kích hoạt khởi tạo lớp. Nạp lớp và khởi tạo lớp vì thế có thể xảy ra ở những thời điểm khác nhau.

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

public class Main {
    public static void main(String[] args) throws Exception {
        System.out.println("before");
        Class.forName("Settings", false, Main.class.getClassLoader());
        System.out.println("after load request");
        Settings.printMode();
    }
}
```

Với điều kiện `Settings` được tìm thấy bởi loader đã chọn, thứ tự thông điệp minh họa là:

```text
before
after load request
Settings initialized
mode=production
```

Lệnh `Class.forName(..., false, ...)` yêu cầu nạp lớp mà không khởi tạo. Lời gọi `Settings.printMode()` là thao tác sử dụng static và kích hoạt initialization trước khi thân phương thức chạy.

### 5.1. Thứ tự khởi tạo lớp cha và lớp con

Khi khởi tạo một lớp, JVM bảo đảm lớp cha của nó đã được khởi tạo trước. Với lớp con, thứ tự thường thấy là:

1. Khởi tạo superclass.
2. Khởi tạo các superinterface liên quan có khai báo default method theo thứ tự quy định.
3. Chạy bộ khởi tạo tĩnh của lớp hiện tại.

Đối với interface, quy tắc khởi tạo khác với class; không nên suy ra rằng khởi tạo một interface luôn khởi tạo tất cả superinterface của nó. Khi làm việc với interface có default method và hệ thống module phức tạp, cần dựa vào quy tắc của Java Language Specification.

JVM bảo đảm việc khởi tạo một lớp được đồng bộ hóa: một luồng thực hiện khởi tạo, các luồng khác cần chờ cho đến khi quá trình đó hoàn tất. Nếu khởi tạo thất bại, lớp có thể chuyển sang trạng thái erroneous; lần sử dụng sau có thể nhận `NoClassDefFoundError`. Lỗi đầu tiên thường được báo qua `ExceptionInInitializerError` nếu ngoại lệ ban đầu không phải một `Error`.

## 6. Từ lời gọi trong mã nguồn đến bytecode

Trước khi JVM thực thi lời gọi phương thức, trình biên dịch Java đã thực hiện một phần công việc. Ví dụ, khi mã nguồn gọi `printer.print("hello")`, compiler xác định overload nào phù hợp dựa trên kiểu khai báo, kiểu đối số và quy tắc phân giải overload của Java. Thông tin lời gọi được ghi vào bytecode cùng tham chiếu ký hiệu trong constant pool.

Đây là điểm cần phân biệt:

- **Overloading (nạp chồng):** chọn phương thức dựa trên chữ ký tham số trong quá trình biên dịch.
- **Overriding (ghi đè):** với lời gọi instance virtual/interface, implementation được chọn khi chạy dựa trên lớp thực tế của receiver.

Ví dụ:

```java
class Printer {
    void print(Object value) {
        System.out.println("Object");
    }

    void print(String value) {
        System.out.println("String");
    }
}

class FancyPrinter extends Printer {
    @Override
    void print(String value) {
        System.out.println("Fancy String");
    }
}

public class OverloadDemo {
    public static void main(String[] args) {
        Printer printer = new FancyPrinter();
        printer.print("hello");
    }
}
```

Compiler chọn overload `print(String)` vì đối số là `String`. Khi chạy, receiver thực tế là `FancyPrinter`, nên lời gọi virtual chọn implementation `FancyPrinter.print(String)`. Kết quả là `Fancy String`.

Nếu thay đối số bằng một biến có kiểu khai báo `Object`, compiler có thể chọn overload `print(Object)` ngay cả khi object thực tế là `String`. Runtime dispatch chỉ chọn implementation override của chữ ký đã được compiler chọn; nó không chạy lại quá trình overload theo kiểu runtime của đối số.

## 7. Các lệnh bytecode dùng để gọi phương thức

JVM có nhiều instruction cho các kiểu lời gọi khác nhau. Khi xem kết quả `javap -c`, các lệnh sau thường xuất hiện:

| Bytecode instruction | Trường hợp sử dụng | Cách hiểu |
|---|---|---|
| `invokestatic` | Gọi phương thức static | Không có receiver object; phương thức được xác định qua tham chiếu lớp/interface |
| `invokevirtual` | Gọi phương thức instance theo cơ chế virtual | Chọn implementation dựa trên lớp runtime của receiver, theo quy tắc dispatch |
| `invokeinterface` | Gọi phương thức qua kiểu interface | JVM chọn implementation phù hợp từ lớp runtime của receiver |
| `invokespecial` | Constructor, lời gọi private hoặc lời gọi đặc biệt như `super` | Không thực hiện virtual dispatch thông thường |
| `invokedynamic` | Call site có cơ chế liên kết động | JVM dùng bootstrap method để liên kết call site; thường gặp trong lambda và nối chuỗi hiện đại |

Một số điểm cần lưu ý:

- Constructor có tên đặc biệt `<init>` và được gọi bằng `invokespecial` sau khi đối tượng được cấp phát.
- Phương thức static bị **ẩn** (method hiding) giữa lớp cha và lớp con, không được override theo cơ chế virtual instance method.
- Phương thức `final` không thể bị override, nên JVM có thêm cơ hội tối ưu hóa lời gọi; bytecode vẫn phải tuân theo ngữ nghĩa gọi phương thức của Java.
- `invokedynamic` không phải lời gọi reflection. Đây là cơ chế call site linh hoạt, được bootstrap và liên kết theo giao thức của JVM.

Ví dụ lambda:

```java
public class LambdaDemo {
    public static void main(String[] args) {
        Runnable task = () -> System.out.println("run task");
        task.run();
    }
}
```

Compiler hiện đại thường biểu diễn việc tạo lambda bằng `invokedynamic` và một bootstrap method phù hợp, thường liên quan đến `LambdaMetafactory`. Chi tiết bytecode có thể thay đổi giữa phiên bản compiler, nhưng hành vi Java quan sát được vẫn phải đúng theo đặc tả ngôn ngữ.

## 8. Runtime dispatch: chọn implementation nào?

Với lời gọi virtual hoặc interface, JVM cần xác định phương thức thực tế sẽ chạy dựa trên receiver. Ví dụ:

```java
interface Payment {
    void pay();
}

class CardPayment implements Payment {
    @Override
    public void pay() {
        System.out.println("pay by card");
    }
}

class WalletPayment implements Payment {
    @Override
    public void pay() {
        System.out.println("pay by wallet");
    }
}

public class DispatchDemo {
    public static void main(String[] args) {
        Payment payment = new WalletPayment();
        payment.pay();
    }
}
```

Biến `payment` có kiểu khai báo là `Payment`, nhưng object runtime là `WalletPayment`. Bytecode có thể dùng `invokeinterface`; JVM chọn `WalletPayment.pay()` làm implementation phù hợp. Nếu object là `CardPayment`, implementation tương ứng sẽ được gọi.

```mermaid
flowchart TD
    A[invokeinterface Payment.pay] --> B[Doc receiver tu operand stack]
    B --> C[Xac dinh lop runtime cua object]
    C --> D[Tim implementation phu hop]
    D --> E[WalletPayment.pay hoac CardPayment.pay]
    E --> F[Thuc thi phuong thuc duoc chon]
```

Đối với `invokestatic`, không có receiver để dispatch đa hình. Với `invokespecial`, JVM áp dụng quy tắc gọi đặc biệt thay vì lựa chọn override như `invokevirtual`. Vì vậy, khi đọc bytecode cần xem cả opcode lẫn kiểu tham chiếu và receiver.

## 9. Tạo stack frame và thực thi phương thức

Khi một phương thức được gọi, JVM tạo **stack frame** trên JVM stack của luồng đang thực thi. Frame chứa dữ liệu phục vụ lời gọi, bao gồm:

- **Local variables:** tham số và biến cục bộ. Với phương thức instance, slot đầu tiên thường chứa `this`; các slot tiếp theo chứa tham số.
- **Operand stack:** nơi bytecode đẩy, lấy và thao tác các giá trị trung gian.
- **Thông tin liên kết động và dữ liệu hỗ trợ runtime:** phục vụ việc trả về caller, xử lý ngoại lệ và các cơ chế thực thi liên quan.

Ví dụ một phép tính đơn giản:

```java
class Calculator {
    static int add(int a, int b) {
        int result = a + b;
        return result;
    }
}
```

Bytecode của phương thức có thể nạp `a` và `b` lên operand stack, thực hiện phép cộng, lưu kết quả vào local variable rồi trả giá trị về caller. Cách bố trí instruction cụ thể phụ thuộc compiler và phiên bản class file.

Khi phương thức kết thúc bình thường, frame của nó được loại bỏ và giá trị trả về (nếu có) được chuyển về caller. Nếu phương thức ném ngoại lệ, JVM tìm exception handler phù hợp trong các frame trên call stack; nếu không có handler, ngoại lệ tiếp tục lan lên caller và các frame lần lượt bị unwind.

Mỗi luồng có JVM stack riêng, nên các frame lời gọi phương thức thuộc luồng đó. Định nghĩa lớp và metadata được chia sẻ theo phạm vi class loader/JVM, còn biến cục bộ của từng lần gọi thuộc frame riêng. Đây là một phần quan trọng để hiểu dữ liệu nào được chia sẻ giữa các luồng và dữ liệu nào gắn với một lần gọi.

### 9.1. Interpreter, JIT và tối ưu hóa lời gọi

Ở giai đoạn đầu, JVM có thể thực thi bytecode bằng interpreter. Khi nhận thấy phương thức hoặc đường chạy được sử dụng thường xuyên, JIT compiler có thể biên dịch thành mã máy và áp dụng tối ưu hóa như inline method, loại bỏ kiểm tra dư thừa hoặc tối ưu nhánh dựa trên profile.

Vì vậy, một lời gọi phương thức trong mã nguồn không nhất thiết luôn trở thành một lệnh gọi hàm máy riêng biệt. JIT có thể **inline** thân phương thức vào caller để giảm chi phí gọi. JVM vẫn phải giữ đúng ngữ nghĩa Java; metadata và thông tin debug/runtime cho phép công cụ quan sát tái dựng stack trace phù hợp trong nhiều trường hợp.

Điều này cũng giải thích vì sao khi đo hiệu năng cần phân biệt giai đoạn warm-up và giai đoạn ổn định. Kết quả benchmark ngắn có thể phản ánh interpreter hoặc mã chưa được tối ưu đầy đủ, trong khi tải dài hạn có thể chạy qua mã JIT.

## 10. Ví dụ quan sát toàn bộ luồng

Tạo ba lớp sau trong cùng package `demo`:

```java
// Service.java
package demo;

public interface Service {
    void execute();
}
```

```java
// FileService.java
package demo;

public class FileService implements Service {
    static {
        System.out.println("FileService initialized");
    }

    @Override
    public void execute() {
        System.out.println("execute file service");
    }
}
```

```java
// Main.java
package demo;

public class Main {
    public static void main(String[] args) {
        Service service = new FileService();
        service.execute();
    }
}
```

Biên dịch và chạy:

```bash
javac -d out src/demo/Service.java src/demo/FileService.java src/demo/Main.java
java -cp out demo.Main
```

Luồng chính:

1. Trình khởi chạy tìm lớp `demo.Main` trên classpath và JVM nạp lớp cần thiết để gọi `main`.
2. Khi thực thi `new FileService()`, JVM cần định nghĩa `FileService`; class loader tìm bytecode và nạp lớp nếu chưa có.
3. JVM xác minh và liên kết lớp. Tham chiếu đến interface `Service` cùng các thành viên được phân giải khi cần.
4. Trước khi tạo instance, JVM khởi tạo `FileService` theo quy tắc khởi tạo lớp; superclass và các superinterface liên quan được xử lý theo thứ tự đặc tả. Static initializer in ra `FileService initialized`.
5. JVM cấp phát đối tượng, thiết lập giá trị mặc định, thực hiện khởi tạo trường/instance initializer và constructor chain.
6. Lệnh gọi `service.execute()` được biên dịch thành lời gọi interface. Receiver thực tế là `FileService`, nên JVM chọn `FileService.execute()`.
7. JVM tạo frame cho phương thức, thực thi và trả về `main`.

Đầu ra minh họa:

```text
FileService initialized
execute file service
```

Nếu `FileService` đã được nạp hoặc khởi tạo trước đó, một số bước không lặp lại. Một lớp được khởi tạo thành công chỉ chạy static initializer một lần cho mỗi định nghĩa lớp trong JVM.

## 11. Quan sát class loading và bytecode

Có thể dùng các công cụ JDK để kiểm tra từng phần của luồng.

**Xem bytecode và constant pool:**

```bash
javap -c -v -classpath out demo.Main
```

Tùy chọn `-c` hiển thị bytecode; `-v` hiển thị thêm constant pool và metadata. Hãy tìm các lệnh như `new`, `invokespecial`, `invokeinterface`, `invokevirtual` hoặc `invokestatic` để nối mã nguồn với instruction thực tế.

**Ghi log nạp lớp và khởi tạo lớp trên JDK 9 trở lên:**

```bash
java -Xlog:class+load=info,class+init=info -cp out demo.Main
```

Log class loading cho biết lớp được nạp từ nguồn nào theo thông tin JVM cung cấp; log class initialization giúp nhận biết thời điểm lớp được khởi tạo. Log có thể rất dài trong ứng dụng lớn, nên có thể lọc theo tên lớp hoặc điều chỉnh mức log khi phân tích.

Với JDK 8, có thể dùng tùy chọn:

```bash
java -verbose:class -cp out demo.Main
```

Tùy chọn và định dạng log khác nhau theo phiên bản JVM. Không nên dùng kết quả từ một triển khai để khẳng định mọi JVM có cùng định dạng hoặc thứ tự log nội bộ.

## 12. Lỗi thường gặp trên đường đi của lớp và phương thức

| Lỗi | Thời điểm hoặc nguyên nhân thường gặp | Hướng kiểm tra |
|---|---|---|
| `ClassNotFoundException` | Ứng dụng yêu cầu nạp lớp bằng API nhưng loader không tìm thấy định nghĩa | Kiểm tra tên nhị phân, classpath/module path, loader và nguồn plugin |
| `NoClassDefFoundError` | JVM cần một lớp không thể tìm thấy hoặc lớp trước đó khởi tạo thất bại | Kiểm tra dependency runtime, log lỗi đầu tiên và trạng thái khởi tạo lớp |
| `UnsupportedClassVersionError` | Class file được biên dịch bằng phiên bản mới hơn khả năng của runtime | Kiểm tra JDK biên dịch, JVM chạy và tùy chọn `--release` |
| `VerifyError` | Bytecode không hợp lệ hoặc không thỏa điều kiện xác minh | Kiểm tra công cụ bytecode, dependency đã biến đổi và phiên bản thư viện |
| `NoSuchMethodError` | Bytecode tham chiếu phương thức không tồn tại trong dependency runtime thực tế | So sánh compile-time dependency với JAR được nạp khi chạy |
| `IllegalAccessError` | Liên kết thành viên vi phạm quyền truy cập hoặc ranh giới module | Kiểm tra visibility, module exports/opens và phiên bản thư viện |
| `ExceptionInInitializerError` | Mã static initializer ném ngoại lệ khi lớp được khởi tạo | Đọc nguyên nhân gốc (cause) và kiểm tra cấu hình/tài nguyên dùng trong static initializer |
| `ClassCastException` dù tên lớp giống nhau | Hai class loader khác nhau đã định nghĩa hai lớp cùng tên | Kiểm tra defining class loader và ranh giới plugin/container |
| `AbstractMethodError` | Lớp runtime không cung cấp implementation phù hợp với lời gọi đã liên kết | Kiểm tra sự không đồng bộ giữa interface, class và dependency ở runtime |

Không nên chỉ xử lý exception cuối cùng. Với lỗi liên kết hoặc khởi tạo, nguyên nhân gốc có thể xuất hiện sớm hơn trong log, ở một lần nạp lớp hoặc một lần khởi tạo trước đó.

## 13. Checklist khi điều tra một lớp không chạy đúng

1. Xác nhận tên lớp đầy đủ (package + tên lớp), phiên bản class file và artifact chứa lớp.
2. Xác nhận tiến trình đang dùng đúng JVM, classpath/module path và class loader.
3. Kiểm tra log class loading để biết lớp được nạp từ đâu và do loader nào.
4. Phân biệt lớp đã được nạp, đã liên kết và đã khởi tạo hay chưa.
5. Nếu lỗi xuất hiện khi gọi phương thức, xem bytecode bằng `javap -c -v` và đối chiếu chữ ký trong dependency runtime.
6. Xác định opcode lời gọi và receiver thực tế để hiểu vì sao implementation đó được chọn.
7. Đọc đầy đủ stack trace và nguyên nhân gốc; kiểm tra các lỗi xảy ra trước thời điểm ứng dụng thất bại.

## 14. Tự kiểm tra kiến thức

1. Loading, linking và initialization khác nhau thế nào? Giai đoạn nào chạy `static { ... }`?
2. Vì sao một lớp có thể đã được nạp nhưng static initializer vẫn chưa chạy?
3. Class loader delegation giúp giải quyết vấn đề gì? Khi nào ứng dụng có thể cần chiến lược loader khác?
4. Vì sao hai lớp cùng tên nhưng do hai defining class loader khác nhau có thể không tương thích kiểu?
5. Verification, preparation và resolution lần lượt kiểm tra hoặc chuẩn bị điều gì?
6. Phân biệt overloading ở thời điểm biên dịch với overriding ở thời điểm chạy.
7. Khi nào bytecode dùng `invokevirtual`, `invokeinterface`, `invokestatic`, `invokespecial` và `invokedynamic`?
8. Khi phương thức được gọi, stack frame chứa những loại dữ liệu nào?
9. Vì sao `NoSuchMethodError` có thể chỉ xuất hiện khi một nhánh code được thực thi lần đầu?
10. Nên dùng `javap` và log class loading/class initialization để tìm loại bằng chứng nào?

## 15. Ghi nhớ

Một lớp đi qua nhiều trạng thái trước khi phương thức của nó được thực thi: class loader tìm và định nghĩa lớp; JVM xác minh, chuẩn bị và phân giải các tham chiếu; initialization chạy mã static khi có thao tác sử dụng chủ động; bytecode sau đó phát ra lệnh gọi phù hợp. Với lời gọi virtual hoặc interface, implementation được chọn theo lớp runtime của receiver. Nắm rõ từng giai đoạn giúp phân biệt lỗi thiếu lớp, lỗi liên kết, lỗi khởi tạo và lỗi dispatch khi điều tra ứng dụng Java.
