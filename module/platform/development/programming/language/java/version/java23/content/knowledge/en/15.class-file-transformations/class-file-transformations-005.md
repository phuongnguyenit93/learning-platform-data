# Nhãn, nhánh, biến cục bộ và luồng điều khiển

Khi biến đổi bytecode, không nên xem mã lệnh của một phương thức chỉ là một dãy opcode độc lập. Nhánh điều kiện, vòng lặp, `switch`, vùng `try/catch` và phạm vi biến cục bộ đều liên kết với những vị trí cụ thể trong thân phương thức. Java Class-File API biểu diễn các vị trí đó bằng `Label`, các lệnh chuyển điều khiển bằng những model như `BranchInstruction`, và metadata biến cục bộ bằng `LocalVariable` cùng các pseudo-instruction liên quan.

**Class-File API là API ổn định từ Java 24 qua JEP 484 và tiếp tục được hỗ trợ trong JDK 27.** JDK 22 (JEP 457) và Java 23 (JEP 466) chỉ là các vòng preview lịch sử. Với JDK 24 trở lên, dùng package `java.lang.classfile` trực tiếp, không cần `--enable-preview` và không cần thêm dependency bên ngoài.

## 1. Các thành phần của thân phương thức

`MethodModel.code()` trả về `CodeModel` nếu phương thức có phần thân. `CodeModel` là một chuỗi có thứ tự gồm các `CodeElement`; thứ tự này quan trọng vì nó quyết định thứ tự bytecode được tạo.

Các phần tử thường gặp:

| Thành phần | Vai trò | Ví dụ API |
|---|---|---|
| Instruction | Một lệnh bytecode thực thi trên JVM | `BranchInstruction`, `LoadInstruction`, `StoreInstruction`, `ReturnInstruction` |
| Label | Đánh dấu một vị trí trong thân phương thức | `Label`, `LabelTarget` |
| Local-variable metadata | Mô tả tên, kiểu và phạm vi của biến trong bảng debug | `LocalVariable`, `LocalVariableType` |
| Line-number metadata | Liên kết vị trí bytecode với dòng nguồn | `LineNumber` |
| Exception handler | Mô tả vùng lệnh được bảo vệ và vị trí xử lý ngoại lệ | `ExceptionCatch` |
| Switch metadata | Các nhánh của `tableswitch` hoặc `lookupswitch` | `SwitchCase`, `TableSwitchInstruction`, `LookupSwitchInstruction` |

`Instruction` là lệnh thực thi. Một số `CodeElement` khác là *pseudo-instruction*: chúng không tạo opcode mới nhưng cung cấp vị trí hoặc metadata cần thiết để đọc và viết class file. Ví dụ `LabelTarget` đánh dấu vị trí của label, còn `LocalVariable` mô tả một entry trong `LocalVariableTable`.

```java
import java.io.IOException;
import java.nio.file.Path;
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.lang.classfile.CodeElement;
import java.lang.classfile.MethodModel;

final class ListCodeElements {
    public static void main(String[] args) throws IOException {
        ClassModel model = ClassFile.of().parse(Path.of(args[0]));

        for (MethodModel method : model.methods()) {
            method.code().ifPresent(code -> {
                for (CodeElement element : code) {
                    System.out.println(element);
                }
            });
        }
    }
}
```

Không phải phương thức nào cũng có `CodeModel`: phương thức `abstract` và `native` không có `Code` attribute. Vì vậy, hãy kiểm tra `Optional` từ `method.code()` thay vì giả định mọi phương thức đều có bytecode.

## 2. Label: vị trí ổn định để tham chiếu

`Label` là một dấu mốc tại vị trí giữa các lệnh của thân phương thức. Nó hoạt động giống một cursor trong danh sách lệnh. Branch, switch case, exception handler và phạm vi biến cục bộ tham chiếu đến label thay vì tự giữ offset bytecode cố định.

Khi đọc class file, label tương ứng với một bytecode index (BCI), còn gọi là program counter (PC). Khi thêm hoặc xóa lệnh, BCI của các vị trí phía sau có thể thay đổi. Label vẫn biểu diễn vị trí logic trong chuỗi `CodeElement`; Class-File API tính lại offset khi ghi class file.

Khi tạo bytecode, có thể lấy label theo ba cách:

- `code.newLabel()` tạo label mới chưa được bind.
- `code.newBoundLabel()` tạo label và bind ngay tại vị trí hiện tại.
- `code.startLabel()`, `code.endLabel()` hoặc các label của `BlockCodeBuilder` cung cấp sẵn những mốc của block.

Một label chưa bind được gắn vào vị trí hiện tại bằng `code.labelBinding(label)`. Mỗi label phải được bind đúng một lần trong builder đang dùng. Nếu một label được tham chiếu bởi branch nhưng không được bind, quá trình tạo class file sẽ thất bại.

Ví dụ:

```java
Label loopStart = code.newLabel();
Label loopEnd = code.newLabel();

code.labelBinding(loopStart);
code.iload(conditionSlot).ifeq(loopEnd);
// Các lệnh trong vòng lặp được tạo ở đây; thân vòng lặp cập nhật điều kiện.
code.branch(Opcode.GOTO, loopStart);

code.labelBinding(loopEnd);
// Các lệnh sau vòng lặp được tạo ở đây.
```

Trong ví dụ này, `loopStart` là đích của nhánh quay lại đầu vòng lặp. `loopEnd` là vị trí ngay sau vòng lặp. Các nhánh có thể tham chiếu label trước khi label được bind, miễn là tất cả label được bind hợp lệ trước khi builder hoàn tất.

### LabelTarget khi đọc và biến đổi

Khi duyệt `CodeModel`, `LabelTarget` là pseudo-instruction cho biết một label được gắn với vị trí hiện tại. Khi `LabelTarget` được chuyển vào `CodeBuilder`, label tương ứng được bind tại vị trí builder hiện tại.

Điều này đặc biệt quan trọng khi biến đổi code. Label đọc từ `CodeModel` thuộc về model nguồn; chúng không tự động được bind trong builder đích. Khi dùng `builder.with(labelTarget)`, API chuyển dấu mốc đó sang vị trí tương ứng trong code mới. Nếu tự viết transform, đừng bỏ qua `LabelTarget` khi các branch, switch hoặc metadata vẫn tham chiếu tới nó.

Để lấy BCI khi đang phân tích một `CodeAttribute`, dùng `codeAttribute.labelToBci(label)`. Không lưu BCI rồi dùng lại sau một phép biến đổi, vì chiều dài lệnh và offset nhánh có thể đã thay đổi.

## 3. BranchInstruction và nhánh điều kiện

`BranchInstruction` mô hình hóa nhánh có điều kiện hoặc vô điều kiện. Nó chứa hai thông tin chính:

- `opcode()`: điều kiện hoặc loại nhánh, chẳng hạn `IFEQ`, `IF_ICMPGE`, `IFNULL` hoặc `GOTO`.
- `target()`: label đích của nhánh.

Khi tạo bytecode, `CodeBuilder.branch(Opcode, Label)` tạo một lệnh nhánh. API cũng có các helper theo mnemonic như `ifeq(label)`, `ifne(label)`, `iflt(label)` và `goto_(label)`.

Ví dụ điều kiện `if (value >= limit) goto end`:

```java
code.iload(valueSlot)
        .iload(limitSlot)
        .branch(Opcode.IF_ICMPGE, endLabel);
```

Hai giá trị `int` được đẩy lên operand stack. `IF_ICMPGE` lấy hai giá trị đó, so sánh và chuyển điều khiển đến `endLabel` nếu giá trị bên trái lớn hơn hoặc bằng giá trị bên phải. Nếu điều kiện không đúng, JVM tiếp tục lệnh ngay sau branch; đó là luồng *fall-through*.

Khi duyệt bytecode, có thể đọc nhánh bằng pattern matching:

```java
if (element instanceof BranchInstruction branch) {
    Opcode opcode = branch.opcode();
    Label target = branch.target();
    System.out.println(opcode + " -> " + target);
}
```

Đối với một `CodeAttribute`, có thể đổi target label sang BCI chỉ để hiển thị hoặc phân tích:

```java
int targetBci = codeAttribute.labelToBci(branch.target());
```

Offset BCI là dữ liệu dẫn xuất từ thứ tự và kích thước instruction hiện tại. Label mới là tham chiếu nên giữ khi viết transform.

### Nhánh ngắn và nhánh xa

Một số opcode nhánh trong class file dùng offset có dấu 16 bit, vì vậy không thể biểu diễn mọi khoảng cách trong một phương thức. `ClassFile.ShortJumpsOption.FIX_SHORT_JUMPS` là mặc định; khi nhánh ngắn vượt giới hạn, builder tự chuyển thành chuỗi lệnh tương đương có thể biểu diễn khoảng cách xa hơn. Nếu chọn `FAIL_ON_SHORT_JUMPS`, builder ném `IllegalArgumentException` khi offset không vừa.

Vì vậy, khi transform chèn nhiều lệnh vào trước hoặc giữa các đích nhánh, hãy để builder quản lý việc tính offset và sửa short jump. Không tự tính lại offset theo số byte hoặc sửa bytecode array bằng tay.

## 4. Switch và nhiều nhánh đích

Bytecode có hai dạng switch chính:

- `tableswitch` phù hợp với các khóa số nguyên liên tiếp hoặc gần liên tiếp; bảng có một khoảng `low` đến `high` và một label mặc định.
- `lookupswitch` phù hợp với các khóa rời rạc; mỗi `SwitchCase` chứa một giá trị và label đích, cùng một label mặc định.

Class-File API biểu diễn chúng bằng `TableSwitchInstruction`, `LookupSwitchInstruction` và `SwitchCase`. Khi tạo code, `CodeBuilder.tableswitch(...)` hoặc `CodeBuilder.lookupswitch(...)` nhận các label đích. Mỗi case target và default target phải được bind như các label khác.

```java
import java.util.List;

Label one = code.newLabel();
Label two = code.newLabel();
Label other = code.newLabel();

code.iload(0).lookupswitch(
        other,
        List.of(
                SwitchCase.of(1, one),
                SwitchCase.of(7, two)
        )
);

code.labelBinding(one);
code.iconst_1().ireturn();

code.labelBinding(two);
code.bipush(7).ireturn();

code.labelBinding(other);
code.iconst_m1().ireturn();
```

Ví dụ này trả về `1` nếu selector là `1`, trả về `7` nếu selector là `7`, và `-1` cho các giá trị khác. Khi tạo `lookupswitch`, API sắp xếp các case theo `caseValue` tăng dần nếu danh sách đầu vào chưa được sắp xếp. Với `tableswitch`, các giá trị trong khoảng `low` đến `high` được ánh xạ thành các đích nhảy; cần cung cấp đúng target cho từng giá trị trong khoảng đó.

Khi đọc switch, không chỉ kiểm tra opcode. Cần duyệt `defaultTarget()` và toàn bộ `cases()` để tái tạo đầy đủ các cạnh điều khiển.

## 5. Biến cục bộ: slot thực thi và metadata debug

JVM lưu biến cục bộ trong local-variable array của mỗi frame. Instruction đọc/ghi biến dùng chỉ số slot, ví dụ `iload(1)`, `istore(1)`, `aload(2)` hoặc `astore(2)`. Slot `0` thường là tham số đầu tiên của phương thức static hoặc `this` trong phương thức instance. Các tham số tiếp theo chiếm slot theo kích thước kiểu; `long` và `double` cần hai slot.

Tên biến và phạm vi source-level không nằm trong instruction `iload` hoặc `istore`. Chúng được mô tả bởi metadata tùy chọn trong `LocalVariableTable`:

| Trường | Ý nghĩa |
|---|---|
| `slot` | Chỉ số slot của biến trong local-variable array |
| `name` | Tên biến để công cụ debug hiển thị |
| `type` | Descriptor của kiểu biến |
| `startScope` | Label bắt đầu phạm vi biến |
| `endScope` | Label kết thúc phạm vi biến |

`LocalVariable` là pseudo-instruction đại diện cho một entry trong `LocalVariableTable`. `LocalVariableType` mô tả generic signature trong `LocalVariableTypeTable`. Với biến có kiểu generic, cần có cả entry `LocalVariable` dùng kiểu đã xóa (erasure) và entry `LocalVariableType` chứa generic signature.

Metadata này phục vụ debugger, decompiler và công cụ phân tích; nó không quyết định việc JVM thực thi instruction nào. Compiler có thể không ghi local-variable table, chẳng hạn khi biên dịch không bật debug info. Khi đó, bytecode vẫn có slot và lệnh load/store, nhưng tên biến và phạm vi source-level có thể không khôi phục được.

### Thêm metadata biến khi tạo code

`CodeBuilder.localVariable(slot, name, descriptor, startScope, endScope)` thêm một entry vào local-variable table. Các label phạm vi phải được bind. Ví dụ hoàn chỉnh ở phần tiếp theo tạo hai biến `i` và `sum`, đồng thời ghi metadata cho chúng.

### Cấp slot mới khi transform

Khi chèn biến tạm vào một method đang tồn tại, không nên tự chọn một slot có vẻ còn trống. Dùng `CodeBuilder.allocateLocal(TypeKind)` để lấy slot mới. Khi đang transform method, các slot mới bắt đầu từ `maxLocals` của method nguồn; builder tính đến slot đã dùng và kích thước kiểu. Với `long` hoặc `double`, truyền đúng `TypeKind` để builder dành đủ hai slot.

Nếu cần tên và kiểu cho biến tạm trong debugger, sau khi xác định hai label giới hạn phạm vi, thêm `localVariable(...)`. Một slot mới chỉ có giá trị thực thi khi các instruction thực sự ghi và đọc slot đó; metadata debug không tự tạo hay khởi tạo biến.

## 6. Ví dụ đầy đủ: tạo vòng lặp có nhãn và biến cục bộ

Ví dụ sau tạo class file `demo.ControlFlow` với phương thức static `sumTo(int n)`. Phương thức cộng các số từ `0` đến `n - 1`, dùng hai biến cục bộ `i` và `sum`, một label đầu vòng lặp và một label thoát vòng lặp.

```java
import java.lang.classfile.ClassFile;
import java.lang.classfile.Label;
import java.lang.classfile.Opcode;
import java.lang.constant.ClassDesc;
import java.lang.constant.ConstantDescs;
import java.lang.constant.MethodTypeDesc;

public final class GenerateControlFlowClass {
    private GenerateControlFlowClass() {
    }

    static byte[] build() {
        return ClassFile.of().build(
                ClassDesc.of("demo.ControlFlow"),
                classBuilder -> classBuilder.withMethodBody(
                        "sumTo",
                        MethodTypeDesc.of(
                                ConstantDescs.CD_int,
                                ConstantDescs.CD_int),
                        ClassFile.ACC_PUBLIC | ClassFile.ACC_STATIC,
                        code -> {
                            // Slot 0 là tham số n.
                            // Slot 1 là i; slot 2 là sum.
                            code.iconst_0().istore(1);
                            Label iStart = code.newBoundLabel();

                            code.iconst_0().istore(2);
                            Label sumStart = code.newBoundLabel();

                            Label loop = code.newLabel();
                            Label done = code.newLabel();

                            code.labelBinding(loop);
                            code.iload(1)
                                    .iload(0)
                                    .branch(Opcode.IF_ICMPGE, done);

                            code.iload(2)
                                    .iload(1)
                                    .iadd()
                                    .istore(2);
                            code.iinc(1, 1);
                            code.branch(Opcode.GOTO, loop);

                            code.labelBinding(done);
                            code.iload(2).ireturn();

                            Label methodEnd = code.newBoundLabel();
                            code.localVariable(
                                    1, "i", ConstantDescs.CD_int,
                                    iStart, methodEnd);
                            code.localVariable(
                                    2, "sum", ConstantDescs.CD_int,
                                    sumStart, methodEnd);
                        }));
    }
}
```

Luồng điều khiển được tạo theo trình tự:

1. Khởi tạo `i` và `sum` trong hai slot cục bộ.
2. Bind `loop` tại đầu vòng lặp.
3. So sánh `i` với tham số `n`; nếu `i >= n`, nhảy đến `done`.
4. Cộng `i` vào `sum`, tăng `i` và nhảy ngược về `loop`.
5. Tại `done`, trả về `sum`.
6. Ghi hai entry `LocalVariable` với phạm vi từ label sau khi khởi tạo đến cuối phương thức.

Kết quả logic tương đương `sumTo(4) == 6`; với `n <= 0`, phương thức trả về `0`. `newBoundLabel()` tạo mốc phạm vi tại vị trí hiện tại, còn `newLabel()` tạo nhãn chờ được bind ở vị trí đích. Các nhánh tham chiếu đến `Label`, không cần biết offset bytecode cuối cùng.

## 7. Đọc nhánh, label và biến từ class file

Đoạn sau đọc một class file có sẵn, duyệt code của từng method và hiển thị branch target cùng metadata biến cục bộ. `CodeAttribute.labelToBci()` chỉ dùng để báo cáo vị trí trong bytecode hiện tại.

```java
import java.io.IOException;
import java.nio.file.Path;
import java.lang.classfile.ClassFile;
import java.lang.classfile.CodeAttribute;
import java.lang.classfile.CodeElement;
import java.lang.classfile.MethodModel;
import java.lang.classfile.instruction.BranchInstruction;
import java.lang.classfile.instruction.LabelTarget;
import java.lang.classfile.instruction.LocalVariable;

public final class InspectControlFlow {
    public static void main(String[] args) throws IOException {
        var classModel = ClassFile.of().parse(Path.of(args[0]));

        for (MethodModel method : classModel.methods()) {
            method.code().ifPresent(code -> {
                CodeAttribute attribute = (CodeAttribute) code;
                System.out.println("Method: " + method.methodName().stringValue());

                for (CodeElement element : code) {
                    if (element instanceof BranchInstruction branch) {
                        int targetBci = attribute.labelToBci(branch.target());
                        System.out.printf(
                                "  branch %s -> bci %d%n",
                                branch.opcode(), targetBci);
                    } else if (element instanceof LabelTarget target) {
                        System.out.printf(
                                "  label at bci %d%n",
                                attribute.labelToBci(target.label()));
                    } else if (element instanceof LocalVariable local) {
                        int start = attribute.labelToBci(local.startScope());
                        int end = attribute.labelToBci(local.endScope());
                        System.out.printf(
                                "  local %s slot=%d scope=[%d, %d)%n",
                                local.name().stringValue(), local.slot(), start, end);
                    }
                }
            });
        }
    }
}
```

Khi chạy, truyền đường dẫn một file `.class` làm đối số. Nếu class file không có `LocalVariableTable`, phần `LocalVariable` có thể không xuất hiện. Việc thiếu metadata debug không có nghĩa method không dùng biến cục bộ; các slot và lệnh load/store vẫn nằm trong bytecode.

`CodeModel.exceptionHandlers()` cung cấp danh sách `ExceptionCatch` của method. Khi phân tích control flow đầy đủ, cần tính cả cạnh đi tới handler do exception, không chỉ các branch tường minh. `try/catch` không chỉ là một chuỗi `GOTO`; nó còn được mô tả bằng exception table trong `Code` attribute.

## 8. Transform mà vẫn giữ đúng control flow

`CodeTransform` nhận từng `CodeElement` và quyết định giữ, bỏ hoặc thay thế element bằng cách ghi vào `CodeBuilder`. Có thể nâng một code transform lên cấp method hoặc class bằng `MethodTransform.transformingCode(...)` hoặc `ClassTransform.transformingMethodBodies(...)`.

Ví dụ sau loại bỏ các lệnh `nop` khỏi mọi method có thân, đồng thời chuyển nguyên vẹn các element còn lại:

```java
import java.io.IOException;
import java.nio.file.Path;
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.lang.classfile.ClassTransform;
import java.lang.classfile.CodeTransform;
import java.lang.classfile.instruction.NopInstruction;

final class RemoveNops {
    static byte[] transform(Path source) throws IOException {
        ClassModel classModel = ClassFile.of().parse(source);

        CodeTransform removeNops = (builder, element) -> {
            if (!(element instanceof NopInstruction)) {
                builder.with(element);
            }
        };

        return ClassFile.of().transformClass(
                classModel,
                ClassTransform.transformingMethodBodies(removeNops));
    }
}
```

Các `LabelTarget`, `BranchInstruction`, instruction switch (bao gồm danh sách `SwitchCase`) và metadata khác được chuyển nguyên vẹn. Khi builder ghi code mới, label được bind lại theo vị trí mới và offset branch được tính lại. Vì `nop` không làm thay đổi operand stack hay trạng thái chương trình, loại bỏ nó không đổi kết quả thực thi.

Khi transform phức tạp hơn, hãy giữ các quy tắc sau:

- **Giữ LabelTarget.** Nếu bỏ marker mà branch, switch, exception handler hoặc local-variable metadata vẫn tham chiếu tới label đó, label có thể không được bind trong builder đích.
- **Chú ý vị trí chèn lệnh so với LabelTarget.** Chèn trước marker khiến branch tới label bỏ qua lệnh mới; chèn sau marker khiến branch tới label thực thi lệnh mới. Chọn vị trí theo ngữ nghĩa mong muốn.
- **Giữ ExceptionCatch và phạm vi handler.** Thay đổi thứ tự lệnh có thể làm thay đổi vùng được bảo vệ hoặc vị trí bắt exception.
- **Cập nhật phạm vi local variable.** Nếu lệnh mới dùng biến tạm, cấp slot bằng `allocateLocal`; nếu cần debug metadata, thêm `LocalVariable` với label bắt đầu và kết thúc chính xác.
- **Không làm hỏng operand stack.** Mọi đường đi tới cùng một điểm nối phải có stack shape hợp lệ; các kiểu và độ sâu stack phải phù hợp với bytecode verifier.
- **Đừng giữ BCI cũ.** Sau khi chèn/xóa lệnh, BCI có thể thay đổi; dùng label để tham chiếu vị trí.

Khi thêm code vào đầu method, giữa branch target hoặc trong vùng `try/catch`, cần suy nghĩ về mọi đường đi có thể tới đoạn code đó. Một phép biến đổi đúng về cú pháp nhưng làm stack lệch kiểu, bỏ nhãn đích hoặc thay đổi phạm vi exception có thể tạo class file không hợp lệ hoặc đổi hành vi chương trình.

## 9. Stack map, nhảy xa và kiểm tra class file

`StackMapTable` mô tả trạng thái kiểu của operand stack và local-variable array tại các điểm kiểm tra của verifier. Nó là dữ liệu dẫn xuất từ thân phương thức; `CodeModel` xem nó là thuộc tính được đọc tường minh thay vì một phần tử code thông thường. Khi thay đổi branch, loại lệnh hoặc stack behavior, không sao chép mù quáng stack map cũ như thể BCI vẫn giữ nguyên.

Class-File API có các tùy chọn liên quan đến dead code, dead labels, stack maps, debug elements, line numbers và xử lý attributes. Hãy chọn cấu hình phù hợp với loại class file đang tạo hoặc biến đổi. Sau khi tạo bytecode, có thể dùng verifier tích hợp:

```java
var errors = ClassFile.of().verify(transformed);
if (!errors.isEmpty()) {
    throw new IllegalStateException("Invalid class file: " + errors);
}
```

`verify` giúp phát hiện lỗi xác minh class file, nhưng không chứng minh thuật toán transform giữ đúng ý nghĩa nghiệp vụ. Vẫn cần kiểm tra kết quả và chạy test trên class đã biến đổi.

Mặc định `ShortJumpsOption.FIX_SHORT_JUMPS` tự sửa nhánh ngắn khi khoảng cách vượt giới hạn offset 16 bit. Có thể chọn `FAIL_ON_SHORT_JUMPS` nếu cần fail-fast thay vì tự mở rộng nhánh. Với biến cục bộ, `DebugElementsOption.PASS_DEBUG` là mặc định; `DROP_DEBUG` loại bỏ `LocalVariable`, `LocalVariableType` và `CharacterRange` khỏi traversal/build, không ảnh hưởng logic runtime.

## 10. Trạng thái API và các cơ chế nên dùng hiện nay

| JDK | JEP | Trạng thái Class-File API |
|---|---:|---|
| Java 22 | [JEP 457](https://openjdk.org/jeps/457) | Preview lần 1 |
| Java 23 | [JEP 466](https://openjdk.org/jeps/466) | Preview lần 2 |
| Java 24 | [JEP 484](https://openjdk.org/jeps/484) | Hoàn tất, API ổn định |
| Java 25–27 | — | API ổn định trong `java.base` |

Trên JDK 24 trở lên, không bật `--enable-preview` để dùng Class-File API. Package nằm trong module `java.base`, do đó không cần `--add-modules`. Không dùng các helper hoặc signature từ preview JDK 22/23 nếu chúng đã thay đổi trước khi JEP 484 được hoàn tất.

Class-File API hiện đại cũng không cung cấp factory cho `jsr`, `jsr_w`, `ret` và `wide ret`, vì các instruction subroutine này không thể xuất hiện trong class file có major version 51 trở lên. Không xây dựng control flow mới dựa trên các opcode đó. Với nhu cầu parse, build và transform class file phổ biến, hãy ưu tiên `java.lang.classfile` thay vì phụ thuộc vào bản sao nội bộ không được hỗ trợ của thư viện ASM trong JDK. Thư viện ASM bên ngoài vẫn có thể được chọn khi dự án cần tính năng chuyên biệt mà API chuẩn chưa cung cấp.

## 11. Checklist khi biến đổi control flow

- Mọi `Label` được tham chiếu đều được bind đúng một lần trong builder đích.
- Giữ `LabelTarget` nếu branch, switch, exception table hoặc local metadata còn tham chiếu tới label đó.
- Không dùng BCI cũ làm offset sau khi chèn, xóa hoặc thay đổi instruction.
- Giữ đủ case target và default target khi biến đổi switch.
- Kiểm tra fall-through sau branch điều kiện và mọi nhánh vô điều kiện.
- Giữ exception range và handler target khi thay đổi code trong vùng `try/catch`.
- Dùng `allocateLocal(TypeKind)` để cấp slot mới; nhớ `long` và `double` chiếm hai slot.
- Phân biệt instruction thực thi với pseudo-instruction debug như `LocalVariable` và `LineNumber`.
- Không giả định local-variable names tồn tại trong mọi class file.
- Kiểm tra short jump, stack shape, stack map và chạy `ClassFile.verify()` sau transform.

## Kết luận

Trong Class-File API, `Label` là cách tham chiếu bền vững tới vị trí trong thân phương thức; `BranchInstruction` và switch instruction dùng label để mô tả luồng điều khiển; `LocalVariable` dùng label để mô tả phạm vi debug của biến cục bộ. Khi transform, cần giữ các marker và metadata liên quan, để builder tính lại offset, đồng thời bảo toàn operand stack và exception ranges. Với JDK 24–27, dùng API ổn định JEP 484 trong `java.base`, không bật preview và không xây dựng bytecode mới bằng các opcode subroutine đã lỗi thời.

## Tài liệu tham khảo

- [JEP 484 — Class-File API (Final), JDK 24](https://openjdk.org/jeps/484)
- [JEP 466 — Class-File API (Second Preview), JDK 23](https://openjdk.org/jeps/466)
- [JEP 457 — Class-File API (Preview), JDK 22](https://openjdk.org/jeps/457)
- [Java SE 27 API — `CodeModel`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/CodeModel.html)
- [Java SE 27 API — `CodeAttribute`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/attribute/CodeAttribute.html)
- [Java SE 27 API — `CodeBuilder`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/CodeBuilder.html)
- [Java SE 27 API — `ClassTransform`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassTransform.html)
- [Java SE 27 API — `Label`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/Label.html)
- [Java SE 27 API — `LabelTarget`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/instruction/LabelTarget.html)
- [Java SE 27 API — `BranchInstruction`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/instruction/BranchInstruction.html)
- [Java SE 27 API — `LocalVariable`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/instruction/LocalVariable.html)
- [Java SE 27 API — `LocalVariableType`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/instruction/LocalVariableType.html)
- [Java SE 27 API — `SwitchCase`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/instruction/SwitchCase.html)
- [Java SE 27 API — `ClassFile.DebugElementsOption`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassFile.DebugElementsOption.html)
- [Java SE 27 API — `ClassFile.ShortJumpsOption`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassFile.ShortJumpsOption.html)
