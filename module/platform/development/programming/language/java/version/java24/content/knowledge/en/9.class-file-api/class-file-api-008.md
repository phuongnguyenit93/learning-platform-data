# Quản lý label, nhánh điều khiển, stack map và exception handler với Class-File API

## 1. Vì sao bốn khái niệm này phải được xử lý cùng nhau?

Khi một công cụ tạo hoặc biến đổi bytecode, chỉ cần thay đổi một lệnh nhảy, chèn lệnh vào giữa phương thức hoặc di chuyển điểm bắt ngoại lệ cũng có thể làm tệp `.class` mất tính hợp lệ. Mã vẫn có thể có cú pháp bytecode đúng nhưng JVM từ chối nạp vì **operand stack**, **kiểu của local variables**, **đích nhảy** hoặc **stack map frames** không còn nhất quán.

Từ **JDK 24**, [JEP 484 — Class-File API](https://openjdk.org/jeps/484) trở thành tính năng **chính thức** của Java SE. API `java.lang.classfile` cho phép phân tích, tạo và biến đổi tệp `.class` bằng cách làm việc với các mô hình và builder có kiểu rõ ràng, thay cho việc tính thủ công offset và viết lại toàn bộ bảng cấu trúc ở mức byte.

Phạm vi bài học thuộc chương **Class-File API** của `JAVA_VERSION_JAVA24`: **quản lý `Label`, nhánh điều khiển, `StackMapTable` và exception handler**. Nội dung được đối chiếu đến **29/11/2026**: Class-File API **vẫn là API chuẩn trong JDK 25 LTS, 26 và 27**. Các ví dụ Java dưới đây chỉ dùng API có từ JDK 24 và **không cần `--enable-preview`**. Dự án mới nên lựa chọn JDK được nhà cung cấp hỗ trợ, chẳng hạn JDK 25 LTS, rồi kiểm tra phiên bản lớp đích và các thư viện liên quan.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **label** (vị trí logic trong bytecode) với **BCI** (bytecode index/offset số nguyên).
2. Tạo nhánh có điều kiện và nhánh không điều kiện bằng `CodeBuilder`; bind mỗi label đúng vị trí và đúng một lần.
3. Hiểu vì sao JVM cần `StackMapTable` tại các điểm điều khiển, khi nào để Class-File API sinh lại hoặc tái sử dụng frames.
4. Tạo vùng bảo vệ `[tryStart, tryEnd)` và exception handler, xử lý operand stack lúc đi vào handler.
5. Dùng `ClassFile.verify`, `javap -v` và kiểm tra runtime để xác nhận bytecode sau khi sinh/biến đổi.
6. Tránh lỗi thường gặp khi chèn/xóa lệnh, đổi target hoặc biến đổi mã có `try/catch`.

## 2. Mô hình nền tảng: class, method, code và pseudo-instructions

Các thành phần thường gặp của API:

| Kiểu Java | Vai trò |
| --- | --- |
| `ClassFile` | Entry point tạo `ClassModel` từ bytes, xây dựng/biến đổi class và xác minh kết quả. |
| `ClassModel` | Mô hình cấu trúc của một tệp `.class`. |
| `MethodModel` | Mô hình phương thức; có thể đọc thuộc tính `Code` khi phương thức có thân mã. |
| `CodeModel` / `CodeAttribute` | Mô hình các phần tử của thân phương thức và thuộc tính mã bytecode. |
| `CodeBuilder` | Builder tạo lệnh, label, nhánh, exception handler và thông tin gắn với code. |
| `Label` | Dấu mốc vị trí trong dòng lệnh, dùng làm đích nhảy và giới hạn vùng code. |
| `LabelTarget` | Pseudo-instruction biểu diễn điểm bind label khi đọc/biến đổi `CodeModel`. |
| `BranchInstruction` | Lệnh nhảy tham chiếu đến target label. |
| `ExceptionCatch` | Pseudo-instruction mô tả entry của `exception_table`. |
| `StackMapTableAttribute` | Thuộc tính mô tả trạng thái kiểu tại các điểm điều khiển để JVM verifier kiểm tra. |

**Pseudo-instruction** như `LabelTarget` và `ExceptionCatch` là phần tử mô hình hóa thông tin của bytecode/metadata, **không có nghĩa JVM thực thi một opcode tên là `LabelTarget` hay `ExceptionCatch`**. Chúng giúp lập trình viên không phải thao tác trực tiếp với offset số.

```mermaid
flowchart TD
    A["ClassFile"] --> B["ClassModel / ClassBuilder"]
    B --> C["MethodModel / MethodBuilder"]
    C --> D["CodeModel / CodeBuilder"]
    D --> E["Lệnh bytecode và BranchInstruction"]
    D --> F["Label / LabelTarget"]
    D --> G["ExceptionCatch (exception_table)"]
    D --> H["StackMapTable (verification frames)"]
    F --> E
    F --> G
    F --> H
```

Một lỗi điều khiển luồng thường ảnh hưởng **cả ba mối quan hệ**: target của branch, phạm vi xử lý exception và frame tương ứng. Vì vậy không nên sửa từng phần độc lập mà không kiểm tra lại toàn bộ phương thức.

## 3. Label: điểm logic thay cho offset cố định

### 3.1. Tạo và bind label

`Label` đại diện cho **một vị trí giữa các lệnh**. Khi xây dựng code:

- `code.newLabel()` tạo label **chưa bind**.
- `code.labelBinding(label)` bind label vào **vị trí hiện tại**.
- `code.newBoundLabel()` tạo và bind tại vị trí hiện tại.
- `code.startLabel()` và `code.endLabel()` đại diện điểm đầu/cuối block tương ứng.
- `BlockCodeBuilder.breakLabel()` hỗ trợ ranh giới kết thúc block khi dùng helper có cấu trúc.

Cú pháp cốt lõi:

```java
Label nonNegative = code.newLabel();

code.iload(0);
code.ifge(nonNegative);     // nếu local slot 0 >= 0 thì nhảy đến label
code.iconst_0();
code.ireturn();

code.labelBinding(nonNegative); // target của nhánh ifge
code.iload(0);
code.ireturn();
```

**Mỗi label cần được bind đúng một lần trong `CodeBuilder` nơi nó được dùng**. Nếu bỏ quên target, API mặc định báo lỗi khi sinh class (xem `DeadLabelsOption`); nếu bind hai lần, cách xây dựng cũng không hợp lệ. Một label lấy từ model đã parse **không tự động là label đã bind trong builder khác**; khi copy/transform cần xử lý các `LabelTarget` và target tương ứng.

### 3.2. Label không phải bytecode index

Khi file `.class` được tạo, một label có thể được ánh xạ sang BCI (*bytecode index*); trong file đã parse, `CodeAttribute.labelToBci(label)` hỗ trợ xem vị trí. Tuy nhiên, trước khi builder hoàn thành, **không nên tự tính BCI**.

Ví dụ chèn thêm `ldc`, `invokestatic` hoặc một khối kiểm tra vào đầu method sẽ làm các lệnh phía sau dịch chuyển. Label giúp target giữ ý nghĩa “nhảy tới block X” mà không cần thay số offset thủ công.

| Thuộc tính | `Label` | BCI / offset |
| --- | --- | --- |
| Bản chất | Định danh vị trí logic | Chỉ số byte trong `code` đã được tuần tự hóa |
| Khi xây dựng | Có trước khi biết kích thước cuối của code | Chỉ ổn định khi bố trí lệnh hoàn tất |
| Dùng trong API | `ifge(label)`, `goto_(label)`, `exceptionCatch(...)` | Chủ yếu để phân tích/hiển thị bytecode đã parse |
| Khi chèn lệnh | Giữ được quan hệ target nếu bind/copy đúng | Có thể đổi do độ dài lệnh thay đổi |

Không cố tạo `Label` bằng một số nguyên offset giả định; hãy dùng các factory và phần tử mô hình do Class-File API cung cấp.

## 4. Nhánh điều khiển và kỷ luật operand stack

### 4.1. Điều kiện tiêu thụ dữ liệu trên stack

Nhiều lệnh nhảy có điều kiện **lấy toán hạng từ operand stack**, không đọc trực tiếp biến Java cấp nguồn:

| Lệnh builder | Điều kiện và stack trước lệnh | Tác động |
| --- | --- | --- |
| `ifeq(target)` | Một giá trị `int` ở đỉnh stack bằng 0 | Pop một `int`, nhảy nếu đúng |
| `ifne(target)` | Một `int` khác 0 | Pop một `int` |
| `ifge(target)` | Một `int` lớn hơn hoặc bằng 0 | Pop một `int` |
| `if_icmplt(target)` | Hai `int`, so sánh toán hạng thứ nhất nhỏ hơn thứ hai | Pop hai `int` |
| `ifnull(target)` | Một reference là `null` | Pop một reference |
| `goto_(target)` | Không có toán hạng điều kiện | Nhảy không điều kiện |
| `tableswitch(...)` / `lookupswitch(...)` | Một khóa `int` | Chọn target theo bảng ánh xạ và nhánh mặc định |

Ví dụ:

```java
code.iload(0);        // push local slot 0 (int) lên operand stack
code.ifge(nonNegative);// pop int; nếu >= 0 thì nhảy
```

Khi có nhiều nhánh nhập về cùng một điểm, các đường điều khiển phải mang trạng thái kiểu **tương thích** của stack và locals. Nếu một đường đẩy `int` nhưng đường khác đẩy reference, hoặc một đường còn thừa giá trị trên stack, JVM có thể báo `VerifyError` dù target label đã bind.

### 4.2. Không phải nhánh nào cũng cần đặt target thủ công

Ngoài `ifge`, `ifeq` và `goto_`, `CodeBuilder` hỗ trợ helper **có cấu trúc** như `ifThen`, `ifThenElse`, `block` và `trying`. Các helper này hữu ích khi muốn giảm lỗi target và exception table; chúng tự xử lý một phần ranh giới block.

Đối với công cụ đọc và biến đổi bytecode có sẵn, thao tác trên `CodeModel` thường bắt buộc phải hiểu các target label cụ thể, nên khả năng tạo/bind label trực tiếp vẫn rất quan trọng.

## 5. Ví dụ hoàn chỉnh: tạo class có nhánh và exception handler

Chương trình sau **tạo một tệp class bằng API chuẩn**, không dùng ASM/JDK internal API và không yêu cầu preview. Nó sinh class `demo.GeneratedOps` với hai phương thức `static`:

- `nonNegative(int value)`: trả `0` nếu `value < 0`, ngược lại trả chính `value`. Đây là ví dụ nhánh có điều kiện.
- `divideOrMinusOne(int left, int right)`: thực hiện chia số nguyên; nếu `right == 0` và phép chia ném `ArithmeticException`, trả `-1` từ handler. Đây là ví dụ bảng exception.

Lưu tệp **`GenerateOps.java`**:

```java
import java.lang.classfile.ClassFile;
import java.lang.classfile.Label;
import java.lang.constant.ClassDesc;
import java.lang.constant.ConstantDescs;
import java.lang.constant.MethodTypeDesc;
import java.nio.file.Files;
import java.nio.file.Path;

public final class GenerateOps {
    private static final int PUBLIC_STATIC =
            ClassFile.ACC_PUBLIC | ClassFile.ACC_STATIC;

    public static void main(String[] args) throws Exception {
        ClassFile cf = ClassFile.of(
                ClassFile.StackMapsOption.GENERATE_STACK_MAPS);

        byte[] bytes = cf.build(
                ClassDesc.of("demo.GeneratedOps"),
                classBuilder -> {
                    classBuilder.withFlags(
                            ClassFile.ACC_PUBLIC | ClassFile.ACC_SUPER);

                    // public static int nonNegative(int value)
                    classBuilder.withMethodBody(
                            "nonNegative",
                            MethodTypeDesc.of(
                                    ConstantDescs.CD_int,
                                    ConstantDescs.CD_int),
                            PUBLIC_STATIC,
                            code -> {
                                Label nonNegative = code.newLabel();

                                code.iload(0);             // int value
                                code.ifge(nonNegative);    // value >= 0
                                code.iconst_0().ireturn(); // giá trị âm

                                code.labelBinding(nonNegative);
                                code.iload(0).ireturn();    // giá trị không âm
                            });

                    // public static int divideOrMinusOne(int left, int right)
                    classBuilder.withMethodBody(
                            "divideOrMinusOne",
                            MethodTypeDesc.of(
                                    ConstantDescs.CD_int,
                                    ConstantDescs.CD_int,
                                    ConstantDescs.CD_int),
                            PUBLIC_STATIC,
                            code -> {
                                Label start = code.newLabel();
                                Label end = code.newLabel();
                                Label handler = code.newLabel();

                                code.labelBinding(start);
                                code.iload(0);   // left
                                code.iload(1);   // right
                                code.idiv();     // có thể ném ArithmeticException
                                code.ireturn();
                                code.labelBinding(end);

                                code.labelBinding(handler);
                                code.pop();      // bỏ reference exception trên stack
                                code.iconst_m1();
                                code.ireturn();

                                // start <= bytecode index < end
                                code.exceptionCatch(
                                        start, end, handler,
                                        ClassDesc.of(
                                                "java.lang.ArithmeticException"));
                            });
                });

        var problems = cf.verify(bytes);
        if (!problems.isEmpty()) {
            throw new IllegalStateException(
                    "Invalid generated class: " + problems);
        }

        Path output = Path.of("out", "demo", "GeneratedOps.class");
        Files.createDirectories(output.getParent());
        Files.write(output, bytes);
        System.out.println("Generated " + output);
    }
}
```

Lệnh biên dịch/chạy với **JDK 24+** tại thư mục chứa `GenerateOps.java`:

```bash
javac --release 24 GenerateOps.java
java GenerateOps
javap -classpath out -c -v demo.GeneratedOps
```

`javap -c -v` hiển thị các lệnh, `Code`, `Exception table` và `StackMapTable`. **Không có `--enable-preview`** vì Class-File API đã final từ Java 24. Nếu dùng `javac` JDK 25/27 cùng `--release 24`, mã generator vẫn chỉ dựa vào API có từ JDK 24; class được **tạo ra** bằng `ClassFile.of()` có phiên bản class theo builder/JDK đang chạy, cần kiểm tra phiên bản bytecode đầu ra riêng.

### 5.1. Kiểm tra chạy phương thức đã sinh

Đặt tệp **`CheckGeneratedOps.java`** bên cạnh `GenerateOps.java`:

```java
public class CheckGeneratedOps {
    public static void main(String[] args) {
        System.out.println(demo.GeneratedOps.nonNegative(-7));
        System.out.println(demo.GeneratedOps.nonNegative(5));
        System.out.println(demo.GeneratedOps.divideOrMinusOne(20, 4));
        System.out.println(demo.GeneratedOps.divideOrMinusOne(20, 0));
    }
}
```

Biên dịch và chạy bằng **cùng JDK đã sinh class**:

```bash
javac -cp out -d out CheckGeneratedOps.java
java -Xverify:all -cp out CheckGeneratedOps
```

Kết quả kỳ vọng:

```text
0
5
5
-1
```

Giá trị `-1` ở đây chỉ là **quy ước minh họa**; nó không phân biệt được trường hợp chia hợp lệ cho kết quả `-1`. Trong API sản phẩm, hãy chọn hợp đồng phản hồi rõ ràng, chẳng hạn ném exception, trả `OptionalInt` hoặc một kiểu kết quả có trạng thái riêng. Hơn nữa, phương thức sinh ra **không cần constructor** vì chỉ được dùng qua các phương thức `static`.

### 5.2. Từng bước ở nhánh `nonNegative`

```text
bci 0:  iload_0       -> stack: [value]
bci 1:  ifge L_ok     -> pop value; nếu >= 0 đi L_ok
         iconst_0     -> stack: [0]
         ireturn      -> trả 0

L_ok:    iload_0      -> stack: [value]
         ireturn      -> trả value
```

Các BCI hiển thị là **minh họa**, không cam kết kích thước/offset của bytecode do mọi phiên bản JDK sinh ra. Điều quan trọng: **đầu mỗi nhánh có stack phù hợp** và mỗi đường kết thúc bằng `ireturn` với đúng một `int` trên stack.

## 6. Exception handler: vùng bảo vệ, loại ngoại lệ và stack đầu handler

Lời gọi:

```java
code.exceptionCatch(start, end, handler,
        ClassDesc.of("java.lang.ArithmeticException"));
```

tạo một entry trong `exception_table`, tương ứng:

| Trường | Ý nghĩa |
| --- | --- |
| `start` | Điểm bắt đầu vùng được bảo vệ, **bao gồm** instruction tại đây |
| `end` | Điểm kết thúc vùng bảo vệ, **không bao gồm** instruction tại đây |
| `handler` | Điểm bắt đầu mã xử lý exception |
| `catchType` | Kiểu ngoại lệ áp dụng; ở ví dụ là `ArithmeticException` |

Tức là vùng code được bảo vệ theo khoảng **`[start, end)`**. Khi một instruction trong vùng này ném một ngoại lệ thuộc loại được bắt, JVM chuyển điều khiển tới `handler`.

**Stack lúc vào handler không rỗng**: JVM đặt **tham chiếu ngoại lệ vừa bắt** lên operand stack; các phần tử stack bình thường của đường trước đó không được giữ nguyên. Vì ví dụ không cần sử dụng exception object, câu lệnh `code.pop()` xóa reference này trước khi đẩy `-1` và `ireturn`.

Nếu muốn lưu ngoại lệ để xử lý thêm, dùng một slot reference phù hợp:

```java
// Đoạn chèn ở đầu handler, thay cho pop():
code.astore(2);  // lưu reference exception vào local slot 2
```

Ví dụ này giả định phương thức `static int divideOrMinusOne(int, int)`: slot 0 và 1 giữ hai tham số `int`, slot 2 là vị trí cục bộ còn trống. Nếu bạn dùng instance method, `this` chiếm slot 0; nếu tham số gồm `long`/`double`, mỗi tham số chiếm hai slot. Việc quản lý local slots phải chính xác.

### 6.1. Handler không phải câu lệnh `throws`

- `exceptionCatch(...)` tạo **đường điều khiển khi runtime ném ngoại lệ**.
- Thuộc tính `Exceptions` trong class file mô tả **các checked exception được khai báo** ở phương thức.
- Chúng **không thay thế nhau**: khai báo `throws` không tự sinh code bắt ngoại lệ, còn thêm `exceptionCatch` không phải khai báo `throws`.

`exceptionCatchAll(start, end, handler)` hoặc một entry có kiểu bắt trống có thể bắt mọi `Throwable`; chỉ dùng khi thật sự cần semantics dạng `finally` hoặc dọn dẹp. Tránh nuốt cả lỗi nghiêm trọng một cách vô tình.

### 6.2. Nhiều catch blocks và thứ tự ưu tiên

Một phương thức có thể có nhiều entry cùng vùng bảo vệ. Các handler được JVM xét theo thứ tự phù hợp với `exception_table`; **handler rộng có thể che khuất handler hẹp** nếu đặt trước. Ví dụ bắt `Exception` trước `ArithmeticException` sẽ khiến nhánh xử lý chuyên biệt không còn khả năng được chọn cho các ngoại lệ toán học.

Hãy định nghĩa rõ phạm vi và thứ tự, nhất là khi transform class hiện có. `CodeBuilder.trying(tryBlock, catchesBuilder)` và `CatchBuilder.catching(...)` là lựa chọn có cấu trúc để giảm lỗi quản lý label và exception table.

```java
code.trying(
    tryBlock -> {
        // Phát bytecode có thể ném exception
    },
    catches -> catches.catching(
        ClassDesc.of("java.lang.ArithmeticException"),
        handlerBlock -> {
            // Khi vào handler, operand stack có reference ngoại lệ
            handlerBlock.pop();
            handlerBlock.iconst_m1().ireturn();
        }
    )
);
```

Đoạn này minh họa **cú pháp builder**; khối `tryBlock` cần có **instruction thực sự** và logic điều khiển đầy đủ khi dùng vào code thật. Trong ví dụ hoàn chỉnh ở mục 5, `exceptionCatch(...)` được chọn để người học thấy rõ ba label đầu/cuối/handler.

## 7. Stack map frames: JVM cần biết kiểu tại điểm nối luồng

`StackMapTable` là metadata của thuộc tính `Code`, giúp verifier xác định các **verification types** của local variables và operand stack tại các điểm liên quan đến điều khiển luồng. Nó khác:

- **Operand stack thực tế**: dữ liệu các lệnh như `iload`, `idiv`, `ireturn` đang thao tác lúc runtime.
- **Max stack / max locals**: giới hạn kích thước tài nguyên của method.
- **Java StackTraceElement**: thông tin gỡ lỗi khi ném exception.
- **StackMapTable**: thông tin **kiểu** của state tại các block để verifier có thể kiểm tra tính an toàn.

Ví dụ trong hai phương thức đã sinh:

| Điểm điều khiển | Stack trước/sau về mặt ý nghĩa | Điều verifier phải xác định |
| --- | --- | --- |
| Đích `nonNegative` của `ifge` | Trước `ifge` có một `int`; khi vào target stack rỗng | Local slot 0 là `int`, không có value thừa. |
| Lệnh `ireturn` của mỗi nhánh | Một `int` nằm trên operand stack | Kiểu trả về phù hợp descriptor `(I)I`. |
| Đầu `handler` | Một reference ngoại lệ được JVM đưa vào stack | Entry frame cần mô tả reference tương thích với loại catch, locals hợp lệ. |
| Sau `pop` trong handler | Stack rỗng | `iconst_m1` đẩy `int` và `ireturn` dùng đúng kiểu. |

Có thể hình dung:

```mermaid
flowchart TD
    A["iload_0"] --> B{"ifge L_ok"}
    B -->|value < 0| C["iconst_0; ireturn"]
    B -->|value >= 0| D["L_ok (stack map target)"]
    D --> E["iload_0; ireturn"]
    F["iload_0; iload_1; idiv"] -->|bình thường| G["ireturn"]
    F -->|ArithmeticException| H["handler (exception reference trên stack)"]
    H --> I["pop; iconst_m1; ireturn"]
```

### 7.1. Mặc định tạo/tái sử dụng stack map

`ClassFile.StackMapsOption` có ba lựa chọn:

| Option | Hành vi | Khuyến nghị |
| --- | --- | --- |
| **`STACK_MAPS_WHEN_REQUIRED` (mặc định)** | Cố tái sử dụng stack maps đã có nếu còn tương thích; nếu không thì tạo mới khi cần. | **Chọn mặc định** cho phần lớn công cụ biến đổi. |
| `GENERATE_STACK_MAPS` | Buộc chạy sinh stack maps lại, có thể báo lỗi nếu phương thức không thể phân tích. | Hữu ích khi cố ý đổi control flow/exception table; ví dụ mục 5 dùng lựa chọn này. |
| `DROP_STACK_MAPS` | Không sinh stack maps tự động. Muốn class có branch/handler hợp lệ, người dùng phải tự cung cấp frame thích hợp khi cần. | **Chỉ dùng khi hiểu đầy đủ quy tắc verification và chủ động quản lý `StackMapTableAttribute`.** |

Với class file hiện đại (major version **50 trở lên**), verifier dùng kiểm tra kiểu theo stack map; ở các target branch hoặc handler thường cần thông tin frame phù hợp. Việc sinh/tái sử dụng frame là chức năng của Class-File API, nên hầu hết công cụ **không nên tự điền `offset_delta` hay tự viết từng `verification_type_info`**.

**Đừng suy rằng chỉ cần tạo được đối tượng `Label` là verifier chấp nhận class.** Label chỉ định vị trí; stack maps và operand stack/local types tại vị trí đó vẫn phải tương thích.

### 7.2. Khi nào quá trình tạo stack map thất bại?

Một số nguyên nhân:

- Có đoạn bytecode không tới được (*unreachable/dead code*) sau các nhánh không điều kiện, làm phân tích frame không thể suy ra đúng.
- Có lệnh legacy `jsr`/`ret` được sinh hoặc giữ lại ở class version không phù hợp; đây là cơ chế bytecode cũ, **không nên dùng cho công cụ mới**.
- Chuyển đổi làm sai kiểu stack tại điểm nối: một đường để lại `int`, đường khác để lại reference.
- Handler nằm sai vùng, target không bind hoặc bắt reference exception nhưng xử lý bằng opcode đòi `int`.
- Sinh stack map cho class có các type ngoài khả năng tra cứu hierarchy của resolver. Với class loader tùy chỉnh, cần cung cấp `ClassFile.ClassHierarchyResolverOption` thích hợp để tra cứu subtype/supertype khi sinh frames.

`ClassFile.DeadCodeOption` hỗ trợ xử lý một số dạng dead code (mặc định `PATCH_DEAD_CODE`). **Không coi tùy chọn này là cách sửa mọi thuật toán sinh code sai**: kiểm soát cấu trúc và loại bỏ lệnh thừa vẫn là việc của tác giả tool.

### 7.3. Tự cung cấp stack map có cần thiết không?

Trong trường hợp đặc biệt, bạn có thể đọc `Attributes.stackMapTable()` từ `CodeAttribute` và cung cấp `StackMapTableAttribute` do mình kiểm soát. Nhưng:

1. `StackMapTableAttribute` là metadata **phụ thuộc vào labels và code offsets**.
2. Stack maps **không được duyệt như các instruction thông thường** trong traversal của `CodeModel`; việc đọc thuộc tính và chỉnh `CodeElement` là hai thao tác khác nhau.
3. Khi giữ frame cũ sau khi chèn/xóa nhánh hoặc đổi exception table, frame có thể không còn đúng.
4. `DROP_STACK_MAPS` chỉ phù hợp nếu đã tự xây dựng frame chuẩn; không được hiểu là “bỏ kiểm tra của JVM”.

Đối với chương trình hiện đại, nên để `STACK_MAPS_WHEN_REQUIRED` hoặc `GENERATE_STACK_MAPS` làm việc và xác minh kết quả thay vì thử tự thao tác bảng frame bằng byte array.

## 8. Biến đổi class hiện có: giữ nhất quán control-flow graph

Công cụ *instrumentation*, *coverage* hay *bytecode rewriting* thường đọc một `ClassModel`, áp dụng `ClassTransform`/`CodeTransform` rồi xuất class mới.

Một phương thức có thể chứa những phần tử liên quan nhau:

```text
CodeModel
  |
  +-- LabelTarget(L_start)
  +-- LoadInstruction / InvokeInstruction / BranchInstruction(L_exit)
  +-- LabelTarget(L_end)
  +-- ExceptionCatch(handler=L_catch, tryStart=L_start, tryEnd=L_end)
  +-- LabelTarget(L_catch)
  +-- ...
  +-- StackMapTableAttribute (đọc riêng từ CodeAttribute)
```

Khi thực hiện transform:

1. **Tạo graph luồng điều khiển** dựa trên instruction, label target và exception handlers; không dựa vào số BCI cũ như dữ liệu bất biến.
2. **Giữ hoặc tái ràng buộc labels** cho tất cả nhánh còn sống. Nếu xóa target, phải chuyển nhánh sang target hợp lệ hoặc loại bỏ nhánh đó đúng ngữ nghĩa.
3. **Cập nhật vùng exception** khi chèn lệnh ở đầu/cuối `try`. Quyết định liệu lệnh mới có được bắt ngoại lệ hay không; đừng vô tình mở rộng hẹp vùng.
4. **Kiểm tra stack và locals** ở mọi điểm nối và điểm bắt; luôn xét đường thực thi khi có exception, không chỉ luồng bình thường.
5. **Tạo/tái tạo stack maps** qua Class-File API và rà lại thuộc tính/metadata phụ thuộc offset, đặc biệt line numbers, local-variable ranges, switch targets.
6. **Xác minh class đầu ra**, chạy mã trên JVM mục tiêu và so sánh hành vi trước/sau với dữ liệu kiểm thử.

Đặc biệt, **`ClassFile.verify(...)` là một bước kiểm tra tĩnh**; nó không thể thay thế hoàn toàn việc JVM nạp class và chạy test. Nếu transformation thay đổi hợp đồng runtime, hãy kiểm thử cả việc liên kết class và xử lý ngoại lệ trên cấu hình classloader thật.

### 8.1. Một lỗi khó phát hiện: đổi nhánh nhưng giữ handler cũ

Giả sử trước transform có:

```text
L_start:
  invoke service
  goto L_after
L_end:
L_catch:
  handle Exception
L_after:
  continue
```

Nếu bạn chèn một instruction có thể ném ngoại lệ **ngay trước `L_start`**, instruction mới **không thuộc** `[L_start, L_end)`. Nếu chủ định nó cần được catch, phải chuyển `L_start` lên trước instruction đó (hoặc tạo vùng xử lý mới). Ngược lại, nếu chèn instruction ngay **trong** vùng `try`, ngoại lệ của lệnh mới có thể bị handler cũ bắt dù trước đây không có.

Đây là quyết định **ngữ nghĩa nghiệp vụ**, không chỉ quyết định về số offset hay fix stack map. Cần ghi vào test để đảm bảo hành vi dự kiến.

## 9. Phân biệt các công cụ xác minh và quan sát

| Công cụ | Kiểm tra được gì | Giới hạn |
| --- | --- | --- |
| `ClassFile.verify(byte[])` | Kiểm tra tính hợp lệ và các lỗi verification phát hiện được; trả danh sách `VerifyError`. | Không thay thế kiểm thử nghiệp vụ, việc tải/link trong runtime thật hoặc kiểm tra mọi dependency động. |
| `javap -c -v` | Xem opcodes, BCI, descriptors, exception table, StackMapTable, attributes. | Là công cụ quan sát, không tự sửa class. |
| `java -Xverify:all ...` | Yêu cầu JVM thực hiện xác minh đầy đủ các class được tải. | Chỉ kiểm tra các class thực sự được tải và vẫn cần test các đường đi/ngoại lệ. |
| Unit/integration tests | Kiểm chứng logic branch và handler theo input, exception, classloader và cấu hình thực tế. | Không thay thế việc rà bytecode/frames khi viết transformer. |
| Benchmark/observability | Đánh giá overhead của instrumentation/transform trên ứng dụng thực tế. | Không bảo đảm tính đúng nếu verification hoặc logic sai. |

Với ví dụ ở mục 5, nên xác minh cả **ngữ nghĩa**:

- `nonNegative(-7) == 0`, `nonNegative(0) == 0` và `nonNegative(5) == 5`.
- `divideOrMinusOne(20, 4) == 5` và `divideOrMinusOne(20, 0) == -1`.
- Lỗi `ArithmeticException` từ `idiv` được bắt, nhưng các ngoại lệ khác không được tự động biến thành `-1`.
- Bảng `Exception table` có loại `java/lang/ArithmeticException` và các điểm `from`/`to`/`target` phù hợp.
- `StackMapTable` của class mới có frame cần thiết tại đích nhảy và handler; JVM không báo `VerifyError` khi nạp class.

### 9.1. Chọn đúng JDK và version đầu ra

`Class-File API` thuộc `java.base` từ **JDK 24**, nên chương trình **sử dụng API** có baseline **24+**. Tuy nhiên, cần phân biệt:

- **JDK chạy generator**: quyết định phiên bản API có sẵn và default major class-file version khi build.
- **Class được sinh**: có thể cần major version cụ thể nếu mục tiêu là runtime khác; kiểm tra `javap -v` trước khi phát hành.
- **JDK chạy class được sinh**: phải hỗ trợ major version và mọi API/dependency được reference trong class.

Nếu sản phẩm cần chạy Java 21, không thể lấy class major 68 (Java 24) hoặc 69 (Java 25) rồi đưa trực tiếp cho JVM 21. Hãy thiết kế công cụ đặt class-file version đích và bảo đảm bytecode, frames, constant pool và API tham chiếu đều tương thích. Việc dùng Class-File API trên JDK mới **không tự động biến class được tạo thành class Java 21**.

## 10. Lỗi thường gặp và hướng xử lý

| Triệu chứng / lỗi | Nguyên nhân phổ biến | Cách xử lý |
| --- | --- | --- |
| `IllegalArgumentException` vì label chưa bind | `newLabel()` được dùng làm target nhưng quên `labelBinding(...)`. | Bind đúng một lần vào builder phù hợp; kiểm tra toàn bộ target branch/handler. |
| Label bind nhiều lần | Dùng chung một label cho nhiều vị trí. | Mỗi vị trí có label riêng hoặc tái sử dụng cùng label **chỉ khi đúng cùng vị trí**. |
| `VerifyError: Inconsistent stackmap frames` | Types/stack height ở các nhánh nhập về không khớp. | Phân tích CFG và operand stack từng nhánh; tạo lại stack maps sau transform. |
| `VerifyError: Expecting a stackmap frame at branch target` | Thiếu hoặc sai frame ở target. | Dùng generation mặc định/`GENERATE_STACK_MAPS` và kiểm tra opcode, labels. |
| `VerifyError` tại exception handler | Handler mong stack rỗng dù có exception reference, hoặc loại catch/locals sai. | Bắt đầu handler bằng trạng thái stack chứa ngoại lệ; `pop` hoặc `astore` đúng loại. |
| Exception không bị bắt | Vùng `[start, end)` không chứa instruction gây exception, hoặc catch type không tương thích. | Kiểm tra `javap -v` và vị trí labels, thiết kế lại vùng bảo vệ. |
| Catch handler “che” handler khác | Entry catch rộng đứng trước catch chuyên biệt. | Sắp đúng thứ tự handler theo ngữ nghĩa mong muốn. |
| Lỗi khi đổi JDK/classfile | Major version class lớn hơn runtime, resolver hoặc API không còn phù hợp. | Gắn version đầu ra với runtime mục tiêu; thử đúng JDK, không dựa vào default. |
| Stack map generation thất bại | Dead code, legacy `jsr`/`ret` hoặc hierarchy không resolve. | Loại code không tới được, dùng resolver thích hợp, không tạo legacy jumps trong mã mới. |
| Công cụ chỉ chạy trên classpath nhưng parser không thấy type hierarchy | Stack map generator cần loại cha chung của hai class chưa load được. | Cấu hình `ClassHierarchyResolverOption` cho dependency/classloader phù hợp. |
| Dùng API từ `jdk.internal.org.objectweb.asm` | Phụ thuộc nội bộ JDK, encapsulation và tương thích thấp. | Với baseline 24+, ưu tiên `java.lang.classfile` chính thức; chỉ đánh giá thư viện ngoài khi có lý do rõ ràng. |

Không dùng mẹo vô hiệu hóa verification hoặc xóa `StackMapTable` như cách “sửa nhanh” cho bytecode sai: điều đó che khuất nguyên nhân và có thể khiến lớp bị từ chối ở môi trường khác.

## 11. Kịch bản áp dụng: transformer thêm logging trước và sau nhánh

Giả sử một agent kiểm tra hiệu suất muốn chèn logging trước nhánh trả kết quả ở phương thức tính toán. Để an toàn, quy trình thiết kế nên:

1. Đọc `ClassModel` và `CodeModel` của method cần instrument, xác định các `LabelTarget` và handler.
2. Đặt điểm instrumentation **ngoài** hoặc **trong** vùng `try` dựa trên ngữ nghĩa ngoại lệ mong muốn.
3. Không làm thay đổi giá trị đang nằm trên operand stack trước `ireturn`. Nếu muốn gọi logger, lưu giá trị trả về vào local slot riêng hoặc dùng stack operations hợp lệ rồi khôi phục stack.
4. Nếu nhánh hoặc handler được chuyển đi, bind lại label và tạo stack maps đúng kiểu/đúng target.
5. Dùng `ClassFile.verify`, `javap -v` và unit test với cả đường thành công và đường exception.
6. Đo chi phí instrumentation sau khi đã kiểm tra tính đúng. Việc gọi logger ở nhánh nóng có thể ảnh hưởng throughput dù bytecode vẫn hợp lệ.

**Ví dụ tư duy:** Trước transform, một phương thức có thể có `goto L_exit` tới block trả về. Sau transform, nếu chèn logging vào đầu `L_exit`, mọi nhánh nhảy tới label đó sẽ log. Nếu logging được đặt **sau** một lệnh `ireturn`, nó không chạy; trình sinh stack map còn có thể coi đoạn code đó là unreachable. Chính xác vị trí label quan trọng hơn vẻ ngoài của mã nguồn được decompile.

## 12. Bài tập và bộ kiểm tra chất lượng

1. Sửa `nonNegative` thành `absoluteOrZero`: kiểm tra số âm rồi biến đổi, nhưng xác định chính sách đặc biệt cho `Integer.MIN_VALUE` trước khi dùng `Math.abs` để tránh tràn.
2. Thêm phương thức `isZero(int)` trả `1` nếu giá trị bằng 0, ngược lại trả `0`, dùng `ifeq` và hai nhánh `ireturn`. Xác minh stack rỗng ở target.
3. Thử bỏ `labelBinding(nonNegative)` trong ví dụ generator. Ghi nhận lỗi API khi sinh class rồi khôi phục label.
4. Trong `divideOrMinusOne`, thay `code.pop()` bằng `code.astore(2)`; kiểm tra handler hoạt động. Sau đó cố ý bỏ cả hai cách tiêu thụ ngoại lệ, xem vì sao stack không hợp lệ trước `ireturn`.
5. Di chuyển `start`/`end` để chỉ bảo vệ `idiv` (thay vì cả vùng load + div); xác nhận kết quả vẫn đúng khi chia cho 0 và đọc bảng `Exception table`.
6. Dùng `ClassFile.of(ClassFile.StackMapsOption.STACK_MAPS_WHEN_REQUIRED)` thay `GENERATE_STACK_MAPS`; so sánh kết quả cùng hành vi, tránh suy ra hiệu năng chỉ từ ví dụ nhỏ.
7. Dùng `javap -v` để nhận biết major version, BCI của branch, exception table và stack map frames. Ghi nhận các thông tin đó có thể đổi theo JDK/generator.
8. Thử build bằng JDK 25/27 nhưng chạy class sinh trên JDK cũ hơn: giải thích `UnsupportedClassVersionError` và hướng đặt version đích đúng cách.
9. Chọn một phương thức trong dự án có `try/catch/finally`, mô tả các vùng `[start, end)` và các đường nhảy, trước khi cân nhắc bất kỳ biến đổi bytecode nào.

## 13. Nguồn chính thức và tài liệu đối chiếu

- [OpenJDK JEP 484 — Class-File API (JDK 24)](https://openjdk.org/jeps/484): mốc final và phạm vi API.
- [Oracle JDK 24 — `java.lang.classfile`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/package-summary.html): mô hình và các option mặc định.
- [Oracle JDK 24 — `ClassFile`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/ClassFile.html): `build`, `parse`, `verify`, các option và class-file version.
- [Oracle JDK 24 — `CodeBuilder`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/CodeBuilder.html): `newLabel`, `labelBinding`, branch opcodes, `trying`, `exceptionCatch`.
- [Oracle JDK 24 — `Label`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/Label.html): cách đọc và bind label.
- [Oracle JDK 24 — `ExceptionCatch`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/instruction/ExceptionCatch.html): entry trong exception table.
- [Oracle JDK 24 — `ClassFile.StackMapsOption`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/ClassFile.StackMapsOption.html): default, generation, drop, yêu cầu verifier.
- [Oracle JDK 24 — `StackMapTableAttribute`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/attribute/StackMapTableAttribute.html): thuộc tính stack map và phụ thuộc labels.
- [Oracle JDK 27 — `CodeBuilder`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/CodeBuilder.html) và [`StackMapsOption`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassFile.StackMapsOption.html): đối chiếu API hiện hành.
- [Java Virtual Machine Specification, `4.7.3 Code Attribute](https://docs.oracle.com/javase/specs/jvms/se24/html/jvms-4.html#jvms-4.7.3), [`4.7.4 StackMapTable](https://docs.oracle.com/javase/specs/jvms/se24/html/jvms-4.html#jvms-4.7.4) và [`4.10.1 Type Checking](https://docs.oracle.com/javase/specs/jvms/se24/html/jvms-4.html#jvms-4.10.1): nền tảng verification.

**Ghi nhớ:** `Label` mô tả vị trí logic; `BranchInstruction` và `ExceptionCatch` cùng trỏ đến các vị trí đó; `StackMapTable` mô tả kiểu tại những điểm quan trọng để JVM xác minh mã. Khi tạo hoặc biến đổi bytecode, hãy quản lý **label, operand stack, handler và stack maps như một hệ thống liên quan**, để Class-File API sinh/tái sử dụng frame theo hợp đồng, rồi xác minh bằng `ClassFile.verify` và thực thi trên JVM mục tiêu. Class-File API **đã final từ JDK 24** và còn phù hợp trên các JDK mới.

