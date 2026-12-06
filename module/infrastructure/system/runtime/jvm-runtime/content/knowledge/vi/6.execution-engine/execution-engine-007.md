# Phân biệt stack trace logic với frame mã máy đã được tối ưu

## 1. Vì sao stack trace Java không giống stack máy?

Khi một ứng dụng Java gặp lỗi, stack trace thường hiển thị chuỗi phương thức quen thuộc như `main()`, `handleRequest()`, `createOrder()` và `validate()`. Chuỗi này mô tả **đường gọi logic của chương trình Java**. Tuy nhiên, JVM có thể đã biên dịch các phương thức đó thành mã máy và tối ưu bằng cách inline, loại bỏ một số thao tác hoặc giữ giá trị trong thanh ghi CPU. Khi đó, các frame vật lý trên native stack không nhất thiết tương ứng một-một với các phương thức Java trong stack trace.

Để đọc đúng dữ liệu chẩn đoán, cần phân biệt ba góc nhìn:

- **Stack trace logic (Java-level stack):** các phương thức Java theo đường gọi mà lập trình viên cần hiểu, thường kèm lớp, file và số dòng.
- **JVM frame theo mô hình đặc tả:** frame trừu tượng của một lần gọi phương thức, gồm local variables, operand stack và thông tin liên kết. Đây là mô hình ngữ nghĩa của JVM.
- **Frame mã máy (native/machine frame):** trạng thái thực thi vật lý của mã máy trên CPU, gồm địa chỉ trả về, thanh ghi được lưu, vùng stack và dữ liệu quản lý theo quy ước của ABI/JVM.

Khi chạy bằng interpreter, quan hệ giữa lời gọi Java và frame thực thi thường trực quan hơn. Khi chạy mã JIT đã tối ưu, một frame vật lý có thể đại diện cho nhiều frame Java logic, hoặc một số phương thức có thể được inline vào caller và không còn frame máy riêng.

```mermaid
flowchart TD
    A[Ma nguon Java: main -> service -> helper] --> B[Bytecode va JVM frame theo mo hinh]
    B --> C{Cach thuc thi}
    C -->|Interpreter| D[Thuc thi bytecode voi frame runtime]
    C -->|JIT compiled| E[Ma may trong code cache]
    E --> F[Inlining va cac toi uu hoa]
    D --> G[Stack trace logic]
    F --> H[Metadata mo ta inline frame va vi tri bytecode]
    H --> G
    E --> I[Native stack / machine frame]
```

Vì vậy, stack trace Java không phải bản in trực tiếp của native stack. JVM dùng metadata runtime để trình bày đường gọi Java có ý nghĩa, kể cả khi mã đã được tối ưu.

## 2. Ba loại frame cần phân biệt

### 2.1. Frame logic của Java

Một stack trace Java thường gồm các `StackTraceElement`, mỗi phần tử biểu diễn một điểm gọi hoặc thực thi trong một lớp/phương thức. Ví dụ:

```text
java.lang.IllegalArgumentException: invalid order
    at demo.Validator.validate(Validator.java:18)
    at demo.OrderService.create(OrderService.java:42)
    at demo.ApiHandler.handle(ApiHandler.java:27)
    at demo.Main.main(Main.java:11)
```

Đây là cách biểu diễn hữu ích để trả lời: phương thức nào đã gọi phương thức nào, lỗi phát sinh ở vị trí mã nguồn nào và đường đi qua các lớp ra sao. Nó không cho biết mỗi phương thức đang chiếm một frame máy riêng hay đã được inline.

Một stack trace có thể có thêm thông tin như module, class loader, `Native Method` hoặc `Unknown Source`. Nếu mã được biên dịch không có debug line information, JVM có thể không cung cấp số dòng nguồn. Các frame phản chiếu hoặc frame nội bộ cũng có thể được trình bày theo quy tắc của runtime.

### 2.2. JVM frame theo đặc tả

Đặc tả JVM mô tả mỗi lần gọi phương thức bằng một frame. Frame có các thành phần khái niệm:

- **Local variable array:** chứa tham số và biến cục bộ; với phương thức instance, slot đầu tiên thường chứa `this`.
- **Operand stack:** vùng thao tác các giá trị trung gian của bytecode.
- **Dynamic linking và dữ liệu hỗ trợ:** phục vụ tham chiếu runtime, trả về caller và xử lý ngoại lệ.

Frame thuộc JVM stack riêng của luồng. Khi phương thức được gọi, frame mới được tạo theo mô hình; khi phương thức trả về hoặc kết thúc do ngoại lệ không được xử lý, frame được tháo khỏi call stack.

Đây là mô hình trừu tượng mà bytecode dựa vào. Một JVM tối ưu không bắt buộc phải lưu mọi thành phần theo đúng hình thức vật lý đó ở từng thời điểm. Trình biên dịch JIT có thể ánh xạ local variable vào thanh ghi CPU, giữ giá trị trên machine stack, loại bỏ biến không còn cần hoặc inline một phương thức vào caller.

### 2.3. Frame vật lý của mã máy

Khi JIT biên dịch phương thức, JVM tạo một đoạn mã máy, thường được gọi là compiled method hoặc `nmethod` trong HotSpot. Mã này được lưu trong **code cache** và thực thi trực tiếp trên CPU.

Native stack chứa các frame theo quy ước của mã máy và nền tảng. Một frame vật lý có thể tương ứng với một phương thức Java đã biên dịch, nhưng không phải lúc nào cũng vậy:

- Một phương thức Java có thể được inline vào phương thức gọi nên không tạo frame máy độc lập.
- Một compiled method có thể chứa mã của nhiều phương thức Java sau khi inline.
- Một số giá trị có thể nằm trong thanh ghi thay vì stack memory.
- Interpreter, JNI hoặc thư viện native có thể tạo các frame vật lý theo cơ chế khác.

Vì vậy, số frame trong native stack không nhất thiết bằng số dòng trong stack trace Java.

## 3. JIT tối ưu lời gọi bằng inlining như thế nào?

**Inlining** là kỹ thuật thay một lời gọi phương thức bằng phần thân phương thức được chèn vào mã của caller. Mục tiêu là giảm chi phí gọi hàm và giúp trình biên dịch tối ưu xuyên qua ranh giới phương thức.

Ví dụ:

```java
static int addTax(int price) {
    return price + price / 10;
}

static int total(int price) {
    return addTax(price);
}
```

Nếu JIT inline `addTax()` vào `total()`, mã máy của `total()` có thể thực hiện trực tiếp phép tính mà không cần một lệnh gọi hàm riêng cho `addTax()`. Phương thức `addTax()` vẫn tồn tại trong bytecode và vẫn là một phần của mô hình Java, nhưng không nhất thiết có một native frame độc lập trong lần thực thi đó.

Inlining còn mở đường cho các tối ưu hóa khác:

- **Constant propagation:** truyền giá trị đã biết qua các lời gọi để đơn giản hóa biểu thức.
- **Dead code elimination:** bỏ thao tác không ảnh hưởng đến kết quả quan sát được.
- **Escape analysis và scalar replacement:** nếu đối tượng không thoát khỏi phạm vi phù hợp, JVM có thể loại bỏ việc cấp phát đối tượng thực tế hoặc thay nó bằng các giá trị riêng lẻ.
- **Lock elimination:** trong một số trường hợp, loại bỏ đồng bộ hóa không cần thiết khi JVM chứng minh khóa không thể được quan sát từ luồng khác.
- **Loop optimization:** tối ưu đường lặp, nhánh và truy cập dữ liệu dựa trên profile.

Các tối ưu hóa này phải giữ nguyên hành vi Java quan sát được. Chúng thay đổi cách thực thi vật lý, không thay đổi hợp đồng logic của chương trình.

### 3.1. Vì sao JIT quyết định inline?

JIT thường thu thập profile từ quá trình chạy như tần suất gọi, kiểu receiver thực tế và nhánh thường được chọn. Một phương thức nhỏ, được gọi thường xuyên và có kiểu receiver ổn định có thể là ứng viên inline tốt.

Quyết định phụ thuộc nhiều yếu tố: kích thước phương thức, độ sâu inline, ngân sách mã máy, profile, mức biên dịch và implementation. Không có quy tắc rằng mọi phương thức nhỏ đều được inline hoặc mọi phương thức `private`/`final` chắc chắn được inline.

HotSpot có thể biên dịch theo nhiều mức. Một phương thức có thể bắt đầu bằng interpreter hoặc mức biên dịch thấp, sau đó được biên dịch tối ưu hơn khi nóng. Vòng lặp đang chạy cũng có thể được chuyển sang mã biên dịch bằng cơ chế **On-Stack Replacement (OSR)**. Do đó, cùng một phương thức có thể trải qua nhiều dạng thực thi trong một tiến trình.

## 4. JVM tái dựng stack trace logic từ mã đã tối ưu ra sao?

JIT cần giữ metadata mô tả cách trạng thái mã máy tương ứng với trạng thái Java. Trong HotSpot, metadata của compiled code có thông tin để ánh xạ vị trí mã máy về bytecode index, scope của phương thức và các frame inline. Thông tin này còn hỗ trợ exception handling, deoptimization, debugging và stack walking.

Khi một công cụ yêu cầu stack trace, JVM có thể đi qua các frame thực thi và dùng metadata để tái dựng các frame Java logic. Nếu `normalize()` được inline trong `calculate()`, stack trace vẫn có thể hiển thị cả `normalize()` và `calculate()` dù native stack chỉ có frame vật lý của compiled method chứa cả hai phần mã.

Điểm cần nhớ:

- Stack trace Java là biểu diễn logic do runtime cung cấp.
- Native stack là cấu trúc thực thi vật lý, có thể không chứa một frame riêng cho từng phương thức Java.
- Metadata của compiled code giúp JVM ánh xạ vị trí mã máy sang phương thức Java và vị trí bytecode phù hợp.
- Khả năng tái dựng và mức chi tiết phụ thuộc runtime, loại frame, trạng thái tối ưu hóa và công cụ đang lấy dữ liệu.

Vì vậy, không nên kết luận một phương thức không chạy chỉ vì không thấy tên của nó trong danh sách native frame thô. Cần biết công cụ đang hiển thị Java frame, native frame hay mixed-mode stack.

## 5. Deoptimization: quay về trạng thái Java có thể diễn giải

JIT có thể tối ưu dựa trên các giả định từ profile, ví dụ receiver thường có một kiểu cụ thể. Khi giả định không còn đúng, hoặc runtime cần một trạng thái thực thi có thể diễn giải, JVM có thể **deoptimize** compiled code.

Deoptimization là quá trình chuyển từ trạng thái mã máy đã tối ưu sang trạng thái Java tương đương mà interpreter hoặc một mức thực thi khác có thể tiếp tục. JVM dùng metadata của compiled code để tái dựng các frame logic, local variable và trạng thái cần thiết tại vị trí tương ứng.

Ví dụ, JIT có thể tối ưu một lời gọi virtual dựa trên giả định rằng receiver luôn là `CardPayment`. Sau đó chương trình nhận `WalletPayment`. Nếu tối ưu hóa phụ thuộc giả định đó, JVM có thể hủy tối ưu hóa tại điểm thích hợp rồi tiếp tục theo đường thực thi tổng quát hơn.

Deoptimization không có nghĩa ứng dụng bị lỗi. Đây là một cơ chế runtime hợp lệ để bảo toàn ngữ nghĩa khi giả định tối ưu không còn đúng. Nó có thể làm tăng chi phí CPU trong một khoảng thời gian, vì vậy deoptimization lặp lại bất thường có thể là một tín hiệu cần phân tích khi tối ưu hiệu năng.

Không phải mọi lần lấy stack trace đều buộc toàn bộ phương thức phải deoptimize. JVM thường có metadata để walk compiled frame và tái dựng inline frame. Một số tình huống cần interpreter-compatible state hoặc thao tác runtime cụ thể có thể kích hoạt deoptimization.

## 6. Stack trace của exception và stack hiện tại khác nhau

Java cung cấp nhiều cách xem stack, nhưng chúng trả lời những câu hỏi khác nhau.

| Cách lấy | Ý nghĩa |
|---|---|
| `Throwable.printStackTrace()` | In stack trace được lưu trong đối tượng throwable |
| `Throwable.getStackTrace()` | Trả về các `StackTraceElement` đã được ghi nhận cho throwable |
| `StackWalker` | Duyệt stack logic hiện tại của luồng đang gọi |
| Thread dump (`jcmd ... Thread.print`) | Ảnh chụp stack của các luồng trong tiến trình tại thời điểm lấy dump |
| Native/mixed stack | Thể hiện frame vật lý và có thể gồm cả frame Java lẫn native, tùy công cụ |

Stack trace của `Throwable` thường được ghi khi throwable được tạo, không nhất thiết ở thời điểm nó được bắt hoặc in. Nếu một ngoại lệ được tạo ở phương thức A, sau đó truyền qua B và C rồi mới được in, stack trace vẫn tập trung vào vị trí tạo ngoại lệ. `fillInStackTrace()` có thể ghi lại stack tại thời điểm gọi.

Ví dụ:

```java
static void validateOrder() {
    throw new IllegalArgumentException("invalid order");
}

static void createOrder() {
    validateOrder();
}

static void handleRequest() {
    createOrder();
}

public static void main(String[] args) {
    try {
        handleRequest();
    } catch (IllegalArgumentException ex) {
        ex.printStackTrace();
    }
}
```

Stack trace của exception cho thấy đường gọi tại thời điểm exception được tạo, kể cả khi một số lời gọi đã được JIT inline. Để quan sát stack hiện tại của luồng, có thể dùng `StackWalker`:

```java
StackWalker.getInstance().forEach(frame ->
        System.out.println(
                frame.getClassName() + "." + frame.getMethodName()
                + ":" + frame.getLineNumber()
        )
);
```

`StackWalker` có từ Java 9. Nó duyệt stack logic hiện tại theo API, không phải API đọc native stack thô. Các frame ẩn hoặc giới hạn quyền truy cập có thể phụ thuộc tùy chọn tạo `StackWalker` và quy tắc runtime.

## 7. Thực nghiệm quan sát inlining và stack trace

Ví dụ sau tạo một đường gọi nhỏ và lặp lại để làm nóng các phương thức trước khi ném exception:

```java
public class InlineTraceDemo {
    static int normalize(int value) {
        if (value == 0) {
            throw new IllegalArgumentException("zero is invalid");
        }
        return value < 0 ? -value : value;
    }

    static int calculatePrice(int value) {
        return normalize(value) * 110 / 100;
    }

    static int checkout(int value) {
        return calculatePrice(value);
    }

    public static void main(String[] args) {
        long total = 0;
        for (int i = 1; i < 500_000; i++) {
            total += checkout(i);
        }

        try {
            checkout(0);
        } catch (IllegalArgumentException ex) {
            ex.printStackTrace();
        }

        System.out.println("total=" + total);
    }
}
```

Biên dịch:

```bash
javac -d out InlineTraceDemo.java
```

Chạy bình thường:

```bash
java -cp out InlineTraceDemo
```

Stack trace có thể hiển thị các phương thức logic `normalize`, `calculatePrice`, `checkout` và `main`, tùy theo cách runtime tái dựng frame tại điểm exception. Đây là biểu diễn logic, không chứng minh rằng mỗi phương thức có một frame máy riêng.

Trên HotSpot, có thể quan sát quyết định biên dịch và inlining bằng các tùy chọn chẩn đoán:

```bash
java -XX:+UnlockDiagnosticVMOptions -XX:+PrintCompilation -XX:+PrintInlining -cp out InlineTraceDemo
```

`PrintCompilation` cho biết các phương thức được biên dịch; `PrintInlining` hiển thị thông tin quyết định inline trong quá trình biên dịch. Output có thể dài và thay đổi theo phiên bản HotSpot, mức biên dịch, profile và phần cứng. Nếu một phương thức không được inline trong lần chạy, điều đó không chứng minh phương thức ấy không bao giờ được inline trong workload khác.

Có thể ghi log biên dịch chi tiết hơn trên HotSpot:

```bash
java -XX:+UnlockDiagnosticVMOptions -XX:+LogCompilation -XX:LogFile=jit.xml -cp out InlineTraceDemo
```

Tệp XML có thể được phân tích bằng JITWatch để xem compilation task, inline decision và các thông tin liên quan. JITWatch là công cụ ngoài JDK; định dạng log và mức chi tiết phụ thuộc HotSpot.

## 8. Quan sát Java stack, mixed stack và JIT bằng công cụ

Không có một công cụ duy nhất trả lời mọi câu hỏi. Hãy chọn công cụ theo loại stack cần quan sát.

| Công cụ | Góc nhìn | Khi nên dùng |
|---|---|---|
| `jcmd PID Thread.print -l` | Java thread dump và stack logic | Tìm luồng đang chạy, chờ, bị khóa hoặc deadlock |
| `jstack -l PID` | Java thread dump; tùy chọn và khả năng phụ thuộc JDK | Thu thập stack của tiến trình đang chạy |
| `jstack -m PID` trên HotSpot hỗ trợ | Mixed-mode stack có thể gồm Java và native frame | Điều tra ranh giới JNI/native hoặc cần xem thêm frame máy |
| `-XX:+PrintCompilation` | Hoạt động biên dịch JIT trên HotSpot | Xác định phương thức được biên dịch và mức biên dịch |
| `-XX:+PrintInlining` | Quyết định inline trên HotSpot | Kiểm tra phương thức nào được inline hoặc vì sao bị từ chối |
| JFR | Sự kiện runtime và execution samples theo thời gian | Phân tích CPU, call stack mẫu, compilation và hoạt động luồng |
| Assembly/disassembly | Mã máy thực tế | Điều tra tối ưu hóa cấp thấp khi đã có câu hỏi cụ thể |

### 8.1. Thread dump Java

Lấy thread dump bằng:

```bash
jcmd 24680 Thread.print -l
```

Thay `24680` bằng PID thật. Thread dump thường cho biết tên thread, trạng thái và stack Java. Đây là lựa chọn đầu tiên khi cần hiểu luồng logic đang chờ ở đâu hoặc gọi phương thức nào.

### 8.2. Mixed-mode stack

Trên HotSpot, `jstack -m PID` có thể hiển thị cả Java frame và native frame. Dữ liệu mixed-mode hữu ích khi ứng dụng gọi JNI, thư viện native hoặc bị kẹt trong native code. Tuy nhiên, native stack có thể khó đọc nếu thiếu symbol, debug information hoặc công cụ phù hợp; nó cũng không đảm bảo một frame vật lý cho từng phương thức Java đã inline.

Không nên so sánh trực tiếp số frame của mixed stack với số dòng trong `Throwable.printStackTrace()`. Hai công cụ có thể đang biểu diễn hai tầng khác nhau của cùng một lần thực thi.

### 8.3. Java Flight Recorder

JFR thu thập sự kiện runtime và execution sample với timestamp. Trên HotSpot có hỗ trợ JFR, có thể bắt đầu recording:

```bash
jcmd 24680 JFR.start name=stack-analysis settings=profile duration=60s filename=stack-analysis.jfr
```

Mở file bằng Java Mission Control để xem execution samples, stack trace và các sự kiện liên quan. Stack trong JFR thường được trình bày theo góc nhìn Java/runtime mà recording cung cấp; đây không phải bản dump đầy đủ của mọi native frame tại mọi thời điểm. Mức chi tiết phụ thuộc cấu hình recording, phiên bản JDK và loại sự kiện.

### 8.4. Assembly và disassembly

Khi cần xác nhận mã máy thực tế, có thể dùng công cụ disassembler hoặc profiler có khả năng ánh xạ địa chỉ mã máy về phương thức Java. Trên HotSpot, `-XX:+PrintAssembly` là tùy chọn chẩn đoán cần `UnlockDiagnosticVMOptions` và thường cần thư viện disassembler `hsdis` phù hợp. Công cụ, output và hỗ trợ thay đổi theo JDK, hệ điều hành và kiến trúc CPU.

Không nên bắt đầu bằng việc đọc assembly nếu chưa biết phương thức nào nóng hoặc quyết định inline nào cần xác minh. Hãy dùng stack trace, JFR và log compilation để thu hẹp phạm vi trước.

## 9. Cách đọc sự khác biệt giữa hai loại stack

Giả sử stack trace Java hiển thị:

```text
at demo.Validator.normalize(Validator.java:12)
at demo.PriceService.calculate(PriceService.java:28)
at demo.CheckoutService.checkout(CheckoutService.java:41)
at demo.Main.main(Main.java:9)
```

Nhưng mixed-mode stack chỉ cho thấy một compiled frame của `CheckoutService.checkout` trước khi quay về caller hoặc runtime stub. Có thể `normalize()` và `calculate()` đã được inline vào compiled method đó. JVM có thể dùng metadata để tái dựng các Java frame tương ứng trong stack trace logic.

Khi phân tích, hãy hỏi:

1. Công cụ đang hiển thị Java-level stack, JVM frame hay native frame?
2. Phương thức vắng mặt có thể đã được inline vào caller không?
3. Có metadata hoặc debug information để ánh xạ mã máy về bytecode/source không?
4. Stack được lấy lúc exception được tạo, lúc stack walker chạy hay lúc thread dump được chụp?
5. Phương thức có đang chạy interpreter, compiled code hay đã deoptimize tại thời điểm quan sát?

Không nên coi khác biệt về số frame là bằng chứng lỗi runtime. Trước hết, cần xác định tầng biểu diễn và thời điểm thu thập dữ liệu.

## 10. Các yếu tố làm stack trace khác nhau

| Yếu tố | Tác động có thể thấy |
|---|---|
| JIT inlining | Nhiều phương thức Java có thể nằm trong một compiled method vật lý |
| Deoptimization | Runtime tái dựng trạng thái Java và có thể tiếp tục bằng interpreter hoặc mức biên dịch khác |
| Interpreter so với compiled code | Cách biểu diễn frame vật lý khác nhau dù đường gọi logic tương tự |
| JNI/native call | Stack có thêm frame native và ranh giới chuyển giữa Java với native |
| Thiếu debug line information | Stack trace có thể thiếu số dòng nguồn hoặc hiển thị `Unknown Source` |
| Reflection, proxy, generated code | Stack có thể chứa frame trung gian hoặc tên lớp được sinh tự động |
| Exception được tạo trước khi được bắt | Stack trace phản ánh nơi tạo throwable, không nhất thiết là nơi in hoặc bắt |
| Stack sampling | Profiler chỉ lấy mẫu một số thời điểm, nên không phải mọi lời gọi đều xuất hiện |

Một stack trace cũng không phải đồ thị đầy đủ của mọi luồng trong ứng dụng. Nó thường mô tả một đường gọi tại một thời điểm hoặc một đường gọi được lưu trong throwable. Muốn xem quan hệ giữa nhiều luồng, cần thread dump hoặc recording phù hợp.

## 11. Quy trình chẩn đoán khi stack logic và mã máy không khớp

1. **Xác định câu hỏi:** cần biết đường gọi Java, trạng thái một thread, quyết định inline hay lệnh máy cụ thể?
2. **Thu thập stack logic:** lấy exception stack trace, `StackWalker`, thread dump hoặc JFR theo tình huống.
3. **Xác định runtime:** ghi lại phiên bản, nhà cung cấp, kiến trúc CPU và cờ JVM; tối ưu hóa khác nhau giữa các phiên bản có thể làm kết quả khác nhau.
4. **Kiểm tra JIT:** trên HotSpot, dùng `PrintCompilation` và `PrintInlining` để xem phương thức có được biên dịch và inline không.
5. **Đối chiếu thời điểm:** stack trace của throwable, thread dump và JFR có thể được thu ở những thời điểm khác nhau.
6. **Chỉ lấy native/mixed stack khi cần:** dùng mixed-mode hoặc công cụ profiler phù hợp nếu nghi ngờ JNI, native library hay vấn đề ở mã máy.
7. **Kiểm tra metadata:** xác nhận có symbol/debug information và mapping phù hợp nếu cần đọc assembly hoặc địa chỉ máy.
8. **So sánh workload ổn định:** JIT cần thời gian warm-up và profile; tránh kết luận từ một lần chạy ngắn hoặc một mẫu đơn lẻ.

Khi đánh giá hiệu năng, hãy phân biệt stack trace dùng để giải thích đường gọi với execution sample dùng để ước lượng nơi tiêu tốn CPU. Một phương thức xuất hiện nhiều trong stack trace không tự động là phương thức tốn CPU nhất.

## 12. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Mỗi dòng Java stack trace tương ứng một native frame | Inlining có thể gộp nhiều phương thức Java vào một frame máy |
| Không thấy phương thức trong native stack nghĩa là nó không chạy | Phương thức có thể đã inline hoặc bị tối ưu thành mã khác |
| Stack trace Java là bản in trực tiếp của CPU stack | JVM dùng metadata để trình bày đường gọi Java logic |
| JIT inline làm thay đổi ngữ nghĩa lời gọi | Inlining phải bảo toàn hành vi quan sát được của Java |
| Mọi lần lấy stack trace đều deoptimize toàn bộ mã | Runtime có thể walk compiled frame bằng metadata; chỉ một số tình huống cần deoptimization |
| `Throwable.getStackTrace()` luôn là stack hiện tại | Nó trả về stack được lưu trong throwable, thường ghi tại thời điểm tạo throwable |
| Thread dump và JFR là cùng một loại dữ liệu | Thread dump là ảnh chụp stack; JFR ghi sự kiện và mẫu theo thời gian |
| Một execution sample đại diện cho toàn bộ thời gian chạy | Sampling là quan sát theo mẫu, có thể bỏ lỡ các đoạn ngắn hoặc hiếm |

## 13. Tự kiểm tra kiến thức

1. Phân biệt stack trace logic Java, JVM frame theo đặc tả và frame vật lý của mã máy.
2. Vì sao một compiled method có thể đại diện cho nhiều phương thức Java sau khi inline?
3. JIT cần metadata gì để tái dựng các frame logic từ mã máy đã tối ưu?
4. Inlining giúp tối ưu hóa những gì ngoài việc giảm chi phí gọi hàm?
5. Deoptimization là gì và vì sao nó không nhất thiết biểu thị lỗi?
6. Phân biệt stack trace được lưu trong `Throwable` với stack hiện tại từ `StackWalker`.
7. `PrintCompilation` và `PrintInlining` cung cấp bằng chứng gì trên HotSpot?
8. Khi nào cần mixed-mode stack hoặc assembly/disassembly?
9. Vì sao không nên so sánh trực tiếp số frame của Java stack trace với native stack?
10. JFR và thread dump bổ sung cho nhau như thế nào khi điều tra hiệu năng?

## 14. Ghi nhớ

Stack trace Java mô tả đường gọi logic; frame JVM là mô hình trừu tượng của lời gọi bytecode; frame mã máy phản ánh cách CPU thực thi mã đã biên dịch. JIT có thể inline nhiều phương thức vào một compiled frame, còn metadata cho phép runtime tái dựng các Java frame có ý nghĩa. Khi phân tích sự khác biệt, hãy xác định loại stack và thời điểm thu thập, kiểm tra quyết định JIT bằng công cụ phù hợp, rồi chỉ đi xuống mixed stack hoặc assembly khi câu hỏi thực sự cần đến mức mã máy.
