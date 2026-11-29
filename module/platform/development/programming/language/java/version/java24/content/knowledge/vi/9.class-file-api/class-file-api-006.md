# Biến đổi bytecode bằng ClassTransform, MethodTransform và CodeTransform

> **Chương:** Class-File API — **JAVA_VERSION_JAVA24**. Bài học hướng dẫn đọc một tệp `.class` thành mô hình, biến đổi cấu trúc lớp/phương thức/lệnh bytecode, ghi tệp mới và xác minh kết quả bằng ba giao diện `ClassTransform`, `MethodTransform` và `CodeTransform`. Đây là nền tảng hữu ích cho các công cụ kiểm tra, đo đạc, tái cấu trúc bytecode, tạo mã và kiểm thử khi nâng cấp JDK.

**Trạng thái cập nhật:** Class-File API (`java.lang.classfile`) đã trở thành **API chuẩn trong JDK 24 theo JEP 484** và tiếp tục được cung cấp ở các JDK sau. Trong JDK 22–23, các phiên bản trước của API còn preview; mã hướng dẫn dưới đây dùng **API đã chuẩn hóa của Java 24+**, không cần `--enable-preview` hoặc API nội bộ như `jdk.internal.org.objectweb.asm`. Không mặc định mã nguồn viết theo API preview cũ còn tương thích nguyên vẹn với JDK 24.

## 1. Mục tiêu và tình huống sử dụng

Khi xây dựng một công cụ đo đạc, bạn có thể cần biến đổi class đã được biên dịch để **ghi lại lời gọi phương thức** mà không sửa mã nguồn gốc. Bạn cũng có thể bỏ các phương thức chỉ dùng thử nghiệm khỏi một bản build đặc biệt, hoặc thay một lệnh gọi API bằng lệnh khác có cùng chữ ký. Những thay đổi như vậy tác động lên **bytecode**, không phải mã Java ban đầu.

Sau bài học, bạn sẽ có khả năng:

1. Phân biệt `ClassModel`/`ClassBuilder`, `MethodModel`/`MethodBuilder` và `CodeModel`/`CodeBuilder`.
2. Biết dùng `ClassFile.parse`, `ClassFile.transformClass` và `ClassFile.verify` trong một quy trình đầy đủ.
3. Viết `ClassTransform` để **giữ, loại bỏ hoặc thay thế** phần tử ở cấp lớp.
4. Nâng `CodeTransform` từ cấp lệnh bytecode lên `MethodTransform` và `ClassTransform`, có điều kiện chọn phương thức.
5. Chèn lời gọi ghi log ngay trước một lệnh `Math.abs(int)` mà vẫn giữ lệnh gốc.
6. Kết hợp các transform bằng `andThen`; phân tích các rủi ro về operand stack, nhãn, stack-map frame, thuộc tính và hành vi runtime.
7. Kiểm thử hai tệp `.class` trước/sau bằng `javap`, `ClassFile.verify` và JVM.

**Yêu cầu môi trường:** JDK 24 hoặc JDK mới hơn, terminal, trình soạn thảo UTF-8. Không cần framework ngoài JDK.

## 2. Mô hình ba cấp của Class-File API

Class-File API có trong `java.base` với các package:

- `java.lang.classfile`: `ClassFile`, các model/builder/transform ở cấp lớp, phương thức và code;
- `java.lang.classfile.instruction`: các phần tử biểu diễn bytecode như `InvokeInstruction`, `FieldInstruction`, `LoadInstruction`;
- `java.lang.classfile.attribute`: thuộc tính class file;
- `java.lang.classfile.constantpool`: constant pool entries.

Một class file có cấu trúc lồng nhau:

~~~mermaid
flowchart TD
    A["ClassModel<br/>ClassElement"] --> B["FieldModel"]
    A --> C["MethodModel<br/>MethodElement"]
    A --> D["Class attributes"]
    C --> E["CodeModel<br/>CodeElement"]
    C --> F["Method attributes"]
    E --> G["Instructions<br/>labels / debug elements"]
    A -. "ClassTransform → ClassBuilder" .-> H["Tệp .class mới"]
    C -. "MethodTransform → MethodBuilder" .-> H
    E -. "CodeTransform → CodeBuilder" .-> H
~~~

| Cấp | Đọc | Tạo đầu ra | Giao diện transform | Phần tử được xử lý |
|---|---|---|---|---|
| Lớp | `ClassModel` | `ClassBuilder` | `ClassTransform` | `ClassElement` như `MethodModel`, `FieldModel`, thuộc tính lớp |
| Phương thức | `MethodModel` | `MethodBuilder` | `MethodTransform` | `MethodElement` như `CodeModel` và thuộc tính phương thức |
| Mã bytecode | `CodeModel` | `CodeBuilder` | `CodeTransform` | `CodeElement` như lệnh invoke, nhãn, nhánh, metadata mã |

Các model/element là mô tả **bất biến** (*immutable*) về thành phần class file. API có thể phân tích nội dung **lười** (*lazy*): gọi `ClassFile.parse(...)` không bắt buộc đọc/mở rộng ngay toàn bộ mọi thuộc tính và thân phương thức. Tính bất biến của model không đồng nghĩa mọi thao tác truy cập/lazy parsing có thể tự động chia sẻ an toàn giữa nhiều luồng; không nên tự ý chia sẻ một graph model đang được duyệt giữa các thread nếu chưa kiểm tra hợp đồng API.

### Nguyên lý quan trọng: builder quyết định phần tử nào được giữ lại

Giao diện `XxxTransform` nhận **builder** và **element**:

~~~java
ClassTransform passThrough = (builder, element) -> {
    builder.with(element);
};
~~~

- `builder.with(element)`: chuyển phần tử sang class file kết quả, giữ nguyên nội dung được mô hình hóa.
- Không gọi `with` hoặc bất kỳ phương thức ghi nào cho phần tử: **loại phần tử đó**.
- Gọi một hay nhiều phương thức trên builder: **thay thế hoặc thêm phần tử**.
- Mỗi lần biến đổi, output được dựng từ các phần tử đã ghi sang builder; không sửa in-place `ClassModel` hay byte mảng gốc.

Đừng hiểu `with(element)` chỉ là lệnh kiểm tra: **thiếu `with` ở nhánh `else` có thể làm mất code, field hoặc thuộc tính quan trọng**.

## 3. Tạo chương trình đầu vào để thử biến đổi

Tạo thư mục thực hành rồi tạo tệp **`DemoTarget.java`**:

~~~java
public class DemoTarget {

    public static void main(String[] args) {
        System.out.println(Math.abs(-7));
    }

    // Không được gọi ở đâu trong ví dụ; sẽ bị loại trong bản .class mới.
    private static void debugUnused() {
        System.out.println("Chỉ dùng khi debug");
    }
}
~~~

Chương trình gốc in:

~~~text
7
~~~

Điểm bạn sẽ thay đổi:

1. Bỏ phương thức `debugUnused()` bằng **`ClassTransform`**.
2. Chỉ chọn phương thức `main(String[])` để xử lý bằng **`MethodTransform`**.
3. Trong code của `main`, phát hiện `invokestatic java/lang/Math.abs(I)I` và chèn `System.out.println("Calling Math.abs(int)")` ngay trước lời gọi đó bằng **`CodeTransform`**.
4. **Giữ lại** lời gọi `Math.abs` ban đầu, nên kết quả số vẫn bằng `7`.

Sự biến đổi được giới hạn rõ: đây là ví dụ về *instrumentation*, không phải thay thế toàn bộ implementation của `Math.abs`.

## 4. Đọc class file: ClassFile và ClassModel

Ví dụ đoạn đọc độc lập:

~~~java
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.lang.classfile.MethodModel;
import java.nio.file.Path;

public class InspectClass {
    public static void main(String[] args) throws Exception {
        ClassFile api = ClassFile.of();
        ClassModel model = api.parse(Path.of("input/DemoTarget.class"));

        System.out.println("Class: "
                + model.thisClass().asInternalName());

        for (MethodModel method : model.methods()) {
            System.out.println("Method: "
                    + method.methodName().stringValue()
                    + method.methodTypeSymbol().descriptorString());
        }
    }
}
~~~

Sau khi đã biên dịch `DemoTarget.java` vào thư mục `input`, đoạn này có thể cho kết quả dạng:

~~~text
Class: DemoTarget
Method: <init>()V
Method: main([Ljava/lang/String;)V
Method: debugUnused()V
~~~

Trình biên dịch tạo thêm constructor mặc định `<init>`. Các method descriptor là dạng JVM: `([Ljava/lang/String;)V` nghĩa là nhận một mảng `String` và trả về `void`; `()V` không có tham số và trả `void`.

**Điểm kiểm chứng:** `ClassFile.of().parse(Path)` trả về `ClassModel` để đọc; `ClassFile.of().transformClass(ClassModel, ClassTransform)` tạo **mảng byte[] mới**. Các hàm nằm trong gói `java.lang.classfile` đã là API chuẩn của `java.base`, không cần `--add-exports`.

## 5. ClassTransform: can thiệp ở cấp lớp

Trước tiên, tạo một transform loại phương thức có tên `debugUnused`:

~~~java
import java.lang.classfile.ClassTransform;
import java.lang.classfile.MethodModel;

ClassTransform dropDebug = ClassTransform.dropping(element ->
        element instanceof MethodModel method
        && method.methodName().stringValue().equals("debugUnused")
);
~~~

`ClassTransform.dropping(Predicate<ClassElement>)` truyền qua mọi phần tử **trừ** phần tử có predicate đúng. Ở đây, `MethodModel` đồng thời là `ClassElement`, nên toàn bộ phương thức `debugUnused` cùng code và các thuộc tính thành viên của nó bị bỏ khỏi class file đầu ra.

Cách viết tương đương bằng lambda tường minh:

~~~java
ClassTransform dropDebug = (builder, element) -> {
    if (element instanceof MethodModel method
            && method.methodName().stringValue().equals("debugUnused")) {
        return; // Không phát phần tử: bỏ toàn bộ phương thức.
    }

    builder.with(element); // Giữ mọi phần tử khác.
};
~~~

> **Chú ý:** Ví dụ bỏ `debugUnused()` an toàn trong phạm vi chương trình học vì không có nơi gọi nó. Trong dự án thực, một phương thức tưởng là “không dùng” vẫn có thể được gọi bằng reflection, `MethodHandle`, framework, serialization hoặc code ở module khác. Không áp dụng bộ lọc theo tên `debug*` một cách đại trà mà thiếu kiểm tra quan hệ phụ thuộc.

Các tiện ích `ClassTransform` quan trọng:

| API | Ý nghĩa |
|---|---|
| `ClassTransform.ACCEPT_ALL` | Giữ toàn bộ phần tử. |
| `ClassTransform.dropping(predicate)` | Bỏ phần tử ở cấp lớp khớp điều kiện. |
| `ClassTransform.transformingFields(fieldTransform)` | Áp dụng `FieldTransform` cho các field. |
| `ClassTransform.transformingMethods(methodTransform)` | Áp dụng transform cho các method. |
| `ClassTransform.transformingMethods(predicate, methodTransform)` | Chỉ áp dụng lên các method được chọn. |
| `ClassTransform.transformingMethodBodies(predicate, codeTransform)` | Chọn method và biến đổi trực tiếp thân code. |
| `ClassTransform.andThen(next)` | Đưa phần tử đầu ra của transform trước vào transform tiếp theo. |
| `ClassTransform.ofStateful(supplier)` | Cấp một transform stateful mới cho mỗi lần duyệt. |

## 6. CodeTransform: chèn lệnh trước Math.abs(int)

Một phương thức Java được biên dịch thành chuỗi instruction. `Math.abs(-7)` xuất hiện trong bytecode dưới dạng **`invokestatic`** tới phương thức có:

- Owner: `java/lang/Math`;
- Name: `abs`;
- Descriptor: `(I)I` — nhận `int`, trả `int`;
- Opcode: `INVOKESTATIC`.

Cần kiểm tra **đồng thời** owner, tên, descriptor và opcode. Nếu chỉ kiểm tra tên `abs`, bạn có thể vô tình xử lý cả overload `abs(long)` hoặc một phương thức ở class khác.

~~~java
import java.lang.classfile.CodeTransform;
import java.lang.classfile.Opcode;
import java.lang.classfile.instruction.InvokeInstruction;
import java.lang.constant.ClassDesc;
import java.lang.constant.MethodTypeDesc;

ClassDesc math = ClassDesc.of("java.lang.Math");
ClassDesc system = ClassDesc.of("java.lang.System");
ClassDesc printStream = ClassDesc.of("java.io.PrintStream");

MethodTypeDesc absInt = MethodTypeDesc.ofDescriptor("(I)I");
MethodTypeDesc printlnString =
        MethodTypeDesc.ofDescriptor("(Ljava/lang/String;)V");

CodeTransform logAbs = (builder, element) -> {
    if (element instanceof InvokeInstruction invoke
            && invoke.opcode() == Opcode.INVOKESTATIC
            && invoke.owner().asSymbol().equals(math)
            && invoke.name().stringValue().equals("abs")
            && invoke.typeSymbol().equals(absInt)) {

        builder.getstatic(system, "out", printStream)
               .ldc("Calling Math.abs(int)")
               .invokevirtual(printStream, "println", printlnString);
    }

    builder.with(element); // Vẫn giữ cả lời gọi Math.abs gốc.
};
~~~

**Lệnh đã chèn làm gì?**

~~~text
getstatic     java/lang/System.out : Ljava/io/PrintStream;
ldc           "Calling Math.abs(int)"
invokevirtual java/io/PrintStream.println : (Ljava/lang/String;)V
~~~

`System.out` được đặt lên operand stack; `ldc` đẩy chuỗi; `println(String)` lấy hai giá trị cần thiết và không trả về giá trị. Vì thế stack trở lại trạng thái trước đoạn instrumentation rồi mới thực thi `Math.abs(int)` gốc. Khi chèn lệnh thật, vẫn cần xác minh stack-map và điều khiển luồng ở vị trí được chèn.

**Tại sao phải gọi `builder.with(element)` bên ngoài `if`?** Đoạn mã chỉ **thêm** log; nó không thay thế lời gọi `Math.abs`. Nếu bỏ `with(element)`, lời gọi gốc sẽ bị loại, có thể làm sai ngăn xếp toán hạng và dẫn đến bytecode không hợp lệ.

### Khi muốn thay thế một lệnh

Một transform **thay thế** `Math.abs(int)` bằng `Math.absExact(int)` có thể viết:

~~~java
CodeTransform strictAbs = (builder, element) -> {
    if (element instanceof InvokeInstruction invoke
            && invoke.opcode() == Opcode.INVOKESTATIC
            && invoke.owner().asSymbol().equals(math)
            && invoke.name().stringValue().equals("abs")
            && invoke.typeSymbol().equals(absInt)) {

        builder.invokestatic(math, "absExact", absInt, false);
    } else {
        builder.with(element);
    }
};
~~~

Ở đây **không gọi `with` đối với lệnh cũ**. Cả `Math.abs(int)` và `Math.absExact(int)` đều nhận/trả `int` nên cấu trúc stack của lệnh được thay là tương đương. Tuy nhiên, **ngữ nghĩa không hoàn toàn giống nhau**: `Math.abs(Integer.MIN_VALUE)` trả lại chính số âm vì tràn, còn `Math.absExact(Integer.MIN_VALUE)` ném `ArithmeticException`. Chỉ thay thế khi chủ đích nghiệp vụ và kiểm thử chấp nhận thay đổi này. Đây là ví dụ riêng, không dùng trong pipeline chính.

## 7. MethodTransform: biến đổi thân code của method được chọn

`CodeTransform` thao tác trên các `CodeElement` trong một `CodeModel`, còn `MethodTransform` thao tác trên `MethodElement` như `CodeModel`, annotations và thuộc tính phương thức. Để chèn log **chỉ vào `main(String[])`**, có thể nâng code transform lên method transform:

~~~java
import java.lang.classfile.MethodTransform;

MethodTransform instrumentMethod =
        MethodTransform.transformingCode(logAbs);
~~~

Sau đó nâng thêm lên class transform có bộ lọc:

~~~java
import java.lang.classfile.ClassTransform;
import java.lang.constant.MethodTypeDesc;

MethodTypeDesc mainType =
        MethodTypeDesc.ofDescriptor("([Ljava/lang/String;)V");

ClassTransform instrumentMain = ClassTransform.transformingMethods(
        method -> method.methodName().stringValue().equals("main")
                && method.methodTypeSymbol().equals(mainType),
        instrumentMethod
);
~~~

Tại sao kiểm tra descriptor `([Ljava/lang/String;)V`? Trong một class có thể có nhiều overload mang tên `main`. Xác định **đúng tên và chữ ký** giúp công cụ biến đổi chính xác method đích, đặc biệt với dự án có bytecode được sinh tự động.

Một cách ngắn hơn có cùng ý nghĩa:

~~~java
ClassTransform instrumentMain = ClassTransform.transformingMethodBodies(
        method -> method.methodName().stringValue().equals("main")
                && method.methodTypeSymbol().equals(mainType),
        logAbs
);
~~~

Hai cách đều là API chuẩn Java 24+. Tuy nhiên, cách đầu tiên giúp bạn nhìn thấy rõ vai trò **`MethodTransform.transformingCode`** trong chuỗi ba cấp.

### Khi cần tự kiểm soát MethodElement

Bạn có thể viết một method transform không đổi:

~~~java
MethodTransform unchanged = (builder, element) -> {
    builder.with(element);
};
~~~

Hoặc áp dụng xử lý có điều kiện theo loại `MethodElement`, rồi tiếp tục `builder.with(element)` cho những thuộc tính cần giữ. **Không loại `CodeModel` của một phương thức concrete** nếu không thay thế bằng thân code hợp lệ, vì class file có thể trở nên không hợp lệ hoặc không thực thi được.

## 8. Ghép ClassTransform, MethodTransform và CodeTransform

Ba cấp đã có thể kết hợp thành một pipeline:

~~~mermaid
flowchart LR
    A["DemoTarget.class (input)"] --> B["ClassTransform<br/>dropDebug"]
    B --> C["ClassTransform<br/>transformingMethods"]
    C --> D["MethodTransform<br/>transformingCode"]
    D --> E["CodeTransform<br/>logAbs"]
    E --> F["ClassFile.transformClass"]
    F --> G["verify + ghi<br/>DemoTarget.class (output)"]
~~~

`ClassTransform.andThen(...)` chạy các transform **theo thứ tự nối chuỗi**: các phần tử đầu ra từ transform trước là đầu vào của transform sau. Đây không phải hai lần ghi class file riêng biệt.

~~~java
ClassTransform pipeline = dropDebug.andThen(instrumentMain);
byte[] transformed = ClassFile.of()
        .transformClass(classModel, pipeline);
~~~

Với thứ tự này, `debugUnused` bị loại trước; `main` còn lại được biến đổi code. Nếu đảo thứ tự, ví dụ cụ thể này vẫn có thể cho kết quả tương tự vì cả hai transform thao tác trên những method khác nhau; trong các pipeline phức tạp hơn, **thứ tự transform có thể thay đổi kết quả**.

## 9. Ví dụ hoàn chỉnh từ đọc đến ghi tệp mới

Tạo **`BytecodeTransformer.java`**. Đây là phiên bản đầy đủ chứa các import, hằng mô tả kiểu và logic từ phần trước:

~~~java
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.lang.classfile.ClassTransform;
import java.lang.classfile.MethodTransform;
import java.lang.classfile.MethodModel;
import java.lang.classfile.CodeTransform;
import java.lang.classfile.Opcode;
import java.lang.classfile.instruction.InvokeInstruction;
import java.lang.constant.ClassDesc;
import java.lang.constant.MethodTypeDesc;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;

public class BytecodeTransformer {
    private static final ClassDesc MATH =
            ClassDesc.of("java.lang.Math");
    private static final ClassDesc SYSTEM =
            ClassDesc.of("java.lang.System");
    private static final ClassDesc PRINT_STREAM =
            ClassDesc.of("java.io.PrintStream");

    private static final MethodTypeDesc ABS_INT =
            MethodTypeDesc.ofDescriptor("(I)I");
    private static final MethodTypeDesc PRINTLN_STRING =
            MethodTypeDesc.ofDescriptor("(Ljava/lang/String;)V");
    private static final MethodTypeDesc MAIN =
            MethodTypeDesc.ofDescriptor("([Ljava/lang/String;)V");

    public static void main(String[] args) throws Exception {
        if (args.length != 2) {
            throw new IllegalArgumentException(
                    "Usage: java BytecodeTransformer input.class output.class");
        }

        Path input = Path.of(args[0]);
        Path output = Path.of(args[1]);

        ClassFile api = ClassFile.of();
        ClassModel source = api.parse(Files.readAllBytes(input));

        // Tầng 1: bỏ đúng method thử nghiệm khỏi bản class mới.
        ClassTransform dropDebug = ClassTransform.dropping(
                element -> element instanceof MethodModel method
                        && method.methodName().stringValue()
                                .equals("debugUnused")
        );

        // Tầng 3: chọn đúng invokestatic Math.abs(int), chèn log trước lệnh.
        CodeTransform logAbs = (builder, element) -> {
            if (element instanceof InvokeInstruction invoke
                    && invoke.opcode() == Opcode.INVOKESTATIC
                    && invoke.owner().asSymbol().equals(MATH)
                    && invoke.name().stringValue().equals("abs")
                    && invoke.typeSymbol().equals(ABS_INT)) {
                builder.getstatic(SYSTEM, "out", PRINT_STREAM)
                       .ldc("Calling Math.abs(int)")
                       .invokevirtual(PRINT_STREAM, "println", PRINTLN_STRING);
            }
            builder.with(element);
        };

        // Tầng 2: nâng CodeTransform thành MethodTransform.
        MethodTransform instrumentCode =
                MethodTransform.transformingCode(logAbs);

        // Nâng MethodTransform thành ClassTransform; chỉ chọn main(String[]).
        ClassTransform instrumentMain =
                ClassTransform.transformingMethods(
                        method -> method.methodName().stringValue()
                                    .equals("main")
                                && method.methodTypeSymbol().equals(MAIN),
                        instrumentCode
                );

        ClassTransform pipeline = dropDebug.andThen(instrumentMain);

        // Sinh byte[] mới; không thay đổi tệp nguồn.
        byte[] result = api.transformClass(source, pipeline);

        List<VerifyError> errors = api.verify(result);
        if (!errors.isEmpty()) {
            throw new IllegalStateException(
                    "Bytecode verification failed: " + errors);
        }

        Path parent = output.toAbsolutePath().getParent();
        if (parent != null) {
            Files.createDirectories(parent);
        }

        Files.write(output, result);
        System.out.println("Wrote " + output);
    }
}
~~~

### Hướng dẫn chạy

Tạo hai thư mục `input` và `output` trong thư mục làm việc, rồi chạy:

~~~shell
mkdir input
mkdir output
javac -d input DemoTarget.java
javac BytecodeTransformer.java
java BytecodeTransformer input/DemoTarget.class output/DemoTarget.class
~~~

Chạy **class gốc** và **class đã biến đổi** riêng:

~~~shell
java -cp input DemoTarget
java -Xverify:all -cp output DemoTarget
~~~

Đầu ra kỳ vọng của class gốc:

~~~text
7
~~~

Đầu ra kỳ vọng của class mới:

~~~text
Calling Math.abs(int)
7
~~~

Lệnh Java chạy class ở thư mục `output` dùng **cùng tên `DemoTarget`** nhưng classpath khác. Vì vậy không cần đổi tên class bên trong bytecode. Nếu chạy `java -cp . DemoTarget` khi thư mục hiện tại có một `DemoTarget.class` khác, bạn có thể vô tình chạy sai bản.

### Kiểm tra bằng javap

~~~shell
javap -p -classpath input DemoTarget
javap -p -classpath output DemoTarget
javap -c -p -classpath output DemoTarget
~~~

Kỳ vọng:

- `input/DemoTarget.class` có method `debugUnused`.
- `output/DemoTarget.class` **không còn** method `debugUnused`.
- Bytecode của `main` ở bản mới chứa các lệnh nạp `System.out` và chuỗi log, gọi `PrintStream.println(String)` rồi vẫn có `Math.abs(int)`.
- Kết quả chạy vẫn là `7`, với một dòng log mới phía trước.

`javap` đọc bytecode phục vụ đối chiếu; nó không thay thế kiểm chứng runtime, cũng không đảm bảo mọi đường đi của ứng dụng đều đúng.

## 10. Ba mức API có thể dùng độc lập

Các transform có thể áp dụng trực tiếp từ các builder tương ứng; không nhất thiết lúc nào cũng cần viết đủ ba mức.

| Mục tiêu | API thường dùng |
|---|---|
| Biến đổi toàn bộ class file | `ClassFile.transformClass(model, classTransform)` |
| Biến đổi một method khi đã có `ClassBuilder` | `ClassBuilder.transformMethod(methodModel, methodTransform)` |
| Biến đổi code khi đã có `MethodBuilder` | `MethodBuilder.transformCode(codeModel, codeTransform)` |
| Lựa chọn method rồi biến đổi thân code | `ClassTransform.transformingMethodBodies(predicate, codeTransform)` |
| Biến đổi mọi method bằng cùng logic | `ClassTransform.transformingMethods(methodTransform)` |
| Ghép nhiều thao tác cùng cấp | `classTransform1.andThen(classTransform2)` hoặc `codeTransform1.andThen(codeTransform2)` |

Ví dụ các bộ khung API:

~~~java
// Giữ nguyên một class file bằng transform không thay đổi nội dung.
byte[] classCopy = ClassFile.of().transformClass(
        sourceModel, ClassTransform.ACCEPT_ALL
);
~~~

~~~java
// Trong một lambda đã nhận được ClassBuilder classBuilder:
classBuilder.transformMethod(methodModel, methodTransform);
~~~

~~~java
// Trong một lambda đã nhận được MethodBuilder methodBuilder:
methodBuilder.transformCode(codeModel, codeTransform);
~~~

Hai đoạn cuối chỉ mô tả **câu lệnh trong ngữ cảnh builder đã có**, không phải chương trình độc lập. Khi cần tạo chương trình hoàn chỉnh, tham khảo đoạn `BytecodeTransformer.java`.

## 11. Lỗi thường gặp và rủi ro kỹ thuật

| Triệu chứng | Nguyên nhân | Cách xử lý |
|---|---|---|
| `package java.lang.classfile does not exist` | Đang dùng JDK cũ hơn 24 hoặc `javac` không trỏ đúng JDK | Kiểm tra `java --version`/`javac --version`; chọn JDK 24+ cho mã dùng API chuẩn. |
| Dùng `ClassFile.transform(...)` theo ví dụ cũ rồi compiler báo lỗi | Dùng chữ ký từ bản preview hoặc nhầm với API builder tổng quát | Dùng `ClassFile.transformClass(ClassModel, ClassTransform)` trong JDK 24+. |
| Biến đổi xong mất method hoặc field | Quên `builder.with(element)` ở nhánh không xử lý | Thêm lệnh truyền qua cho các phần tử cần giữ; dùng `ACCEPT_ALL` khi muốn giữ toàn bộ. |
| `VerifyError` / `ClassFormatError` | Làm sai operand stack, lệnh invoke, label, stack map, attribute hoặc descriptor | Kiểm tra theo JVM Specification, `ClassFile.verify(...)`, `-Xverify:all` và `javap -c -v`. |
| Lệnh log được thêm nhiều lần | Transform áp dụng vào nhiều method/lời gọi, hoặc chạy transformer lặp trên chính bản đã instrument | Giới hạn bằng predicate, kiểm tra/đánh dấu đã instrument trước khi chạy lại, kiểm thử tính idempotent nếu bắt buộc. |
| `NoSuchMethodError` | Xóa method còn được gọi từ class khác hoặc thay tên/descriptor không tương thích | Phân tích phụ thuộc, kiểm thử liên lớp và rollback artifact đầu ra. |
| Không thấy thay đổi khi chạy | Classpath ưu tiên nhầm bản `.class` cũ hoặc biến đổi sai method | Dùng đường dẫn classpath tường minh, `javap -classpath output` và so sánh đầu ra. |
| Đổi chỉ tên method mà JVM không tìm thấy | Thay đổi tên hoặc descriptor nhưng không cập nhật các reference tương ứng | Lập kế hoạch cập nhật mọi call site; thay đổi method signature cần kiểm tra binary compatibility. |
| Bị lỗi khi xử lý class của JDK mới hơn | Class file có major version hoặc element/attribute mà runtime đọc chưa hỗ trợ | Dùng JDK đủ mới, kiểm tra định dạng, thêm logic xử lý unknown elements/attributes cẩn thận. |
| Biên dịch transformer thành công nhưng JVM từ chối class mới | Xác minh ở bước build chưa bao phủ mọi tình huống load/link hoặc lỗi xuất hiện trong tương tác với class khác | Thực thi kiểm thử tích hợp bằng JVM thực và classpath/module path của ứng dụng. |

### 11.1. Nhãn, nhánh và stack-map frame

Ở mức bytecode, một thay đổi nhỏ cũng có thể ảnh hưởng **vị trí nhảy**, bảng ngoại lệ, local variables và stack-map frames. Class-File API có cơ chế hỗ trợ dựng lại thông tin cấu trúc liên quan, nhưng không thể đảm bảo một transform bất kỳ đều hợp lệ hoặc đúng ngữ nghĩa.

- Nếu thêm code trước một lệnh, phải bảo đảm **operand stack** trở lại trạng thái mong đợi.
- Nếu chèn/xóa nhánh, cần xử lý chính xác `Label`, đích nhảy và các vùng exception handler.
- Các tùy chọn `ClassFile.StackMapsOption`, `DeadCodeOption` và `ShortJumpsOption` ảnh hưởng đến việc viết bytecode. Hãy ưu tiên cấu hình mặc định trước khi tùy chỉnh.
- Tạo stack map có thể cần giải quyết thứ bậc class; khi làm agent hoặc xử lý lớp không thuộc system class loader, xem `ClassHierarchyResolverOption` để có resolver phù hợp.

`ClassFile.verify(byte[])` trả về danh sách `VerifyError` được phát hiện. **Danh sách rỗng không đồng nghĩa chương trình đã đúng nghiệp vụ**, và không thay thế các kiểm thử trên JVM thực.

### 11.2. Constant pool, thuộc tính và thông tin gỡ lỗi

API mặc định có thể **chia sẻ constant pool từ input** để giúp biến đổi nhỏ hiệu quả hơn. Vì vậy, sau khi bỏ một method, một số constant-pool entries cũ có thể vẫn nằm trong class mới. Điều đó không nhất thiết là lỗi, nhưng cần biết nếu công cụ yêu cầu chuẩn hóa, giảm kích thước hoặc loại dữ liệu nhạy cảm khỏi constant pool.

- `ClassFile.ConstantPoolSharingOption` cho phép điều chỉnh cách chia sẻ constant pool.
- Thuộc tính không được nhận biết hoặc thuộc tính tùy biến cần xem xét theo `AttributesProcessingOption` và `AttributeMapperOption`.
- Thông tin `LineNumberTable`, local variables và stack maps có mô hình xử lý riêng; đừng giả định mọi thuộc tính xuất hiện nguyên dạng như một `CodeElement` dễ xóa.
- Nếu công cụ có mục tiêu **xóa mọi dấu vết một chuỗi bí mật**, chỉ xóa method chứa chuỗi đó **không đủ**: chuỗi có thể còn trong constant pool, thuộc tính hoặc tài nguyên khác.

### 11.3. Chọn giới hạn tương thích và trạng thái API

| Phiên bản JDK | Trạng thái Class-File API | Khuyến nghị |
|---|---|---|
| JDK 22 | JEP 457 — preview | Chỉ tham khảo lịch sử; không dùng trực tiếp ví dụ API chuẩn cho 24 mà không kiểm tra khác biệt. |
| JDK 23 | JEP 466 — second preview | Bản API preview có thể khác về chữ ký và mô hình. |
| **JDK 24** | **JEP 484 — chuẩn hóa** | Bản thấp nhất để biên dịch trực tiếp ví dụ của bài. |
| JDK 25+ | API chuẩn tiếp tục được cung cấp | Đối chiếu Javadoc theo phiên bản chạy, kiểm thử bytecode khi nâng cấp. |

JDK 24 là bản phát hành không thuộc nhánh LTS. Khi triển khai công cụ thực tế, ưu tiên JDK hiện còn được bảo trì phù hợp vòng đời dự án, đồng thời **cố định mức class file được tạo ra** cho runtime đích. Đừng mặc định class file sinh bởi JDK mới có thể chạy trên JVM cũ. Muốn dùng API để biến đổi mã dành cho một phiên bản JVM cũ, hãy kiểm tra `ClassFileVersion`, instruction và các thuộc tính có được phiên bản đích hỗ trợ hay không.

## 12. Bài tập và checklist kiểm thử

1. **Giữ nguyên bytecode:** Thay pipeline bằng `ClassTransform.ACCEPT_ALL`, so sánh các method và chạy lại `DemoTarget`. Nội dung có thể tương đương về cấu trúc/hành vi dù byte array không nhất thiết trùng từng byte trong mọi trường hợp.
2. **Loại bỏ method:** Dùng `ClassTransform.dropping` để bỏ `debugUnused` rồi chứng minh method không còn với `javap -p`.
3. **Tách tầng:** Viết trực tiếp `ClassTransform.transformingMethodBodies(predicate, logAbs)` rồi so sánh với chuỗi qua `MethodTransform.transformingCode`.
4. **Chọn theo chữ ký:** Bổ sung overload `main()` hoặc method khác tên `main`. Xác nhận chỉ `main(String[])` được instrument.
5. **Đổi lệnh invoke:** Thử thay `Math.abs(int)` bằng `Math.absExact(int)` ở bản thử nghiệm. Kiểm tra với `-7` và `Integer.MIN_VALUE` để thấy khác biệt nghiệp vụ.
6. **Chống chạy lặp:** Tạo một bộ kiểm tra xem method đã có chuỗi log hay chưa, rồi quyết định chỉ instrument khi chưa có. Hạn chế transform nhiều lần lên cùng class đã biến đổi.
7. **Kiểm tra trường hợp lỗi:** Cố tình bỏ lời gọi `builder.with(element)` trong `CodeTransform` (chỉ trong môi trường thử nghiệm), quan sát `ClassFile.verify` hoặc JVM báo lỗi. Sau đó khôi phục.
8. **Đọc bytecode bằng javap:** Dùng `javap -c -v -p` cho cả input/output; phân biệt tên owner, descriptor, opcode và constant pool.
9. **Tương thích:** Mô tả kế hoạch kiểm thử class file sau khi nâng JDK hoặc thay bộ biên dịch, gồm verify, bytecode diff, smoke test và regression test.
10. **Hiệu năng:** Nếu phải xử lý nhiều class, đo thời gian parse/transform/write, số lần mở model, chi phí chia sẻ constant pool và bộ nhớ; không kết luận API mới tự động nhanh hơn mọi thư viện bytecode ngoài JDK.

**Tiêu chí hoàn thành:** Bạn có thể giải thích cách một `CodeTransform` được **nâng** lên `MethodTransform` rồi `ClassTransform`; tự chạy ví dụ, chứng minh method bị loại, log được chèn, class mới chạy được, và biết các giới hạn của bước verify.

## 13. Tài liệu tham khảo chính thức

1. OpenJDK, [JEP 484: Class-File API](https://openjdk.org/jeps/484) — trạng thái chuẩn hóa từ JDK 24, mục tiêu API, thiết kế đọc/ghi/biến đổi.
2. Oracle, [Class-File API — JDK 24 JVM Guide](https://docs.oracle.com/en/java/javase/24/vm/jvm-apis.html) — kiến trúc elements, models, builders, transforms.
3. Oracle, [`java.lang.classfile` Package Summary — Java SE 24](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/package-summary.html) — hướng dẫn duyệt, biến đổi, lifting và composing transforms; đặc điểm constant pool/attributes.
4. Oracle, [`ClassFile` — Java SE 24](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/ClassFile.html) — `parse`, `transformClass`, `verify` và options.
5. Oracle, [`ClassTransform` — Java SE 24](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/ClassTransform.html) — `dropping`, `transformingMethods`, `transformingMethodBodies` và `andThen`.
6. Oracle, [`MethodTransform` — Java SE 24](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/MethodTransform.html) — biến đổi `MethodElement` và `transformingCode`.
7. Oracle, [`CodeTransform` — Java SE 24](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/CodeTransform.html) — biến đổi `CodeElement`.
8. Oracle, [`CodeBuilder` — Java SE 24](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/CodeBuilder.html) — `getstatic`, `ldc`, `invokevirtual`, `invokestatic` và kiểm soát stack.
9. Oracle, [`ClassFile` — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassFile.html) — tham chiếu khi kiểm tra tiếp tục hỗ trợ API trên JDK mới hơn.
