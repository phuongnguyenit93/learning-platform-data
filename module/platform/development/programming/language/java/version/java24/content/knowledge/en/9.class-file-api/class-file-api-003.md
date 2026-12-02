# Đọc ClassModel, FieldModel, MethodModel và CodeModel

## 1. Mục tiêu và tình trạng Class-File API

Bài học thuộc chương **Class-File API** của module `JAVA_VERSION_JAVA24`. Sau khi hoàn thành, bạn có thể dùng API Java chuẩn để đọc tệp `.class`, đi từ `ClassModel` đến `FieldModel`, `MethodModel` rồi `CodeModel`, trích xuất tên, descriptor, flags và các opcode, đồng thời hiểu các giới hạn về phiên bản bytecode và phân tích lazy.

> **Tình trạng hiện hành (11/2026):** JDK 24 chuẩn hóa Class-File API theo **JEP 484**, sau hai lần preview ở JDK 22 (JEP 457) và 23 (JEP 466). API này tiếp tục tồn tại trong các JDK 25, 26 và các bản sau. **Không cần `--enable-preview`** để sử dụng các lớp `java.lang.classfile` ở JDK 24 trở lên. JDK 24 là bản non-LTS đã qua chu kỳ cập nhật thông thường; dự án sản xuất mới nên dùng một JDK còn được nhà cung cấp hỗ trợ, ví dụ JDK 25 LTS. Khi bảo trì mã phụ thuộc JDK 24, hãy giữ bộ kiểm thử tương thích với chính phiên bản đang sử dụng.

Trong bối cảnh học các khả năng Java 24, công cụ đọc class file giúp khảo sát bytecode của chương trình dùng Stream Gatherers, virtual threads hoặc các API mới. Việc phân tích class file không tự kích hoạt AOT, thay đổi cơ chế mật mã hay biến đổi lớp đang chạy: API ở bài này chỉ **đọc cấu trúc tĩnh**.

## 2. Bốn tầng mô hình cần phân biệt

Một tệp `.class` chứa constant pool, metadata của class, danh sách field, danh sách method và các attributes. API chuẩn biểu diễn các phần này bằng các **model** bất biến, có thể duyệt tuần tự hoặc truy cập qua accessor.

```text
.class (dạng byte[])
  |
  v
ClassFile.of().parse(Path / byte[])
  |
  v
ClassModel
  |-- thisClass(), flags(), majorVersion(), constantPool()
  |-- fields() --> FieldModel [0..n]
  |                 |-- fieldName(), fieldType()
  |                 `-- flags(), attributes()
  |
  `-- methods() --> MethodModel [0..n]
                    |-- methodName(), methodType()
                    |-- flags(), attributes()
                    `-- code(): Optional<CodeModel>
                                  |-- Instruction
                                  |-- PseudoInstruction / metadata
                                  `-- exceptionHandlers()
```

| Mô hình | Ý nghĩa | Các API tiêu biểu |
|---|---|---|
| `ClassModel` | Mô tả toàn bộ một class file | `thisClass()`, `majorVersion()`, `minorVersion()`, `fields()`, `methods()`, `constantPool()` |
| `FieldModel` | Mô tả một field của lớp | `fieldName()`, `fieldType()`, `fieldTypeSymbol()`, `flags()` |
| `MethodModel` | Mô tả một method/constructor ở mức JVM | `methodName()`, `methodType()`, `methodTypeSymbol()`, `code()` |
| `CodeModel` | Mô hình phần thân bytecode của method | `elementStream()`, vòng `for`, `exceptionHandlers()` |
| `CodeAttribute` | Một dạng `CodeModel` phản ánh thuộc tính `Code` được đọc từ class file | `codeLength()`, `maxStack()`, `maxLocals()`, `codeArray()` |

`ClassModel`, `FieldModel`, `MethodModel`, `CodeModel`, `Instruction` và `CodeElement` thuộc `java.lang.classfile`; `CodeAttribute` thuộc `java.lang.classfile.attribute`; `InvokeInstruction` thuộc `java.lang.classfile.instruction`.

**Lưu ý:** `CodeModel` không trực tiếp có phương thức `maxStack()` hoặc `maxLocals()` ở JDK 24. Các phương thức ấy nằm ở `CodeAttribute`. Phân biệt hai interface ngay từ đầu sẽ tránh nhiều lỗi khi viết công cụ.

## 3. Tạo class file mẫu

Tạo tệp `SampleTarget.java`:

```java
public class SampleTarget {
    private final int offset = 7;

    public int add(int value) {
        return value + offset;
    }

    public static void main(String[] args) {
        System.out.println(new SampleTarget().add(5));
    }
}
```

Trước tiên xác minh `java --version` và `javac --version` đều báo **24**, sau đó chạy:

```bash
javac -d out SampleTarget.java
java -cp out SampleTarget
```

Kết quả là `12`, còn class file cần đọc nằm ở `out/SampleTarget.class`. Nếu biên dịch mặc định bằng JDK 24, tệp này có **major version 68**, thường có minor version `0`. Để so sánh bằng công cụ đi kèm JDK:

```bash
javap -p -c out/SampleTarget.class
javap -verbose out/SampleTarget.class
```

`javap` hữu ích cho kiểm tra thủ công; khi cần kết quả có cấu trúc, tìm kiếm, kiểm thử hoặc thống kê hàng nghìn class file, Class-File API cho phép viết chương trình phân tích trực tiếp.

## 4. ClassModel: đọc tên lớp, phiên bản và các thành viên

Cách mở một `.class` trên JDK 24:

```java
import java.io.IOException;
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.nio.file.Path;

public class ClassHeader {
    public static void main(String[] args) throws IOException {
        ClassModel model = ClassFile.of()
                .parse(Path.of("out/SampleTarget.class"));

        System.out.println("Class: " + model.thisClass().asInternalName());
        System.out.printf("Version: %d.%d%n",
                model.majorVersion(), model.minorVersion());
        System.out.println("Flags: " + model.flags().flags());
        System.out.println("Fields: " + model.fields().size());
        System.out.println("Methods: " + model.methods().size());
    }
}
```

`ClassFile.of()` tạo ngữ cảnh đọc/ghi mặc định; `parse(Path)` đọc class file và trả `ClassModel`. Nếu đã có dữ liệu trong bộ nhớ, có thể dùng `ClassFile.of().parse(byte[])`; không cần ghi ra file.

Các API có ý nghĩa khác nhau:

- `thisClass()` trả một `ClassEntry` từ constant pool. `asInternalName()` tạo tên dạng JVM, ví dụ `org/example/Service`, khác với tên Java `org.example.Service`. Có thể dùng `asSymbol()` để lấy `ClassDesc`.
- `majorVersion()`/`minorVersion()` nói về **định dạng class file**, không phải phiên bản JVM đang chạy công cụ. Java 21 tương ứng major `65`, Java 24 là `68`, Java 25 là `69`.
- `flags()` trả `AccessFlags`; `flags().flags()` là tập `AccessFlag`, và `flags().has(AccessFlag.PUBLIC)` kiểm tra một cờ.
- `fields()`/`methods()` trả danh sách các field/method **được khai báo trong class file**, không bao gồm tự động các thành viên kế thừa từ lớp cha.
- `superclass()` trả `Optional<ClassEntry>`; có trường hợp không có superclass, như `java.lang.Object`.
- `constantPool()` cho view chỉ đọc của constant pool, được phân tích khi cần.

**Class-File API không gọi `Class.forName` và không chạy static initializer** của lớp đang được phân tích. Điều đó đặc biệt có ích khi kiểm tra bytecode của thư viện chưa thể chạy trong môi trường hiện tại.

## 5. FieldModel: field name, descriptor và flags

Với biến `ClassModel model`, duyệt trực tiếp:

```java
for (FieldModel field : model.fields()) {
    String name = field.fieldName().stringValue();
    String descriptor = field.fieldType().stringValue();

    System.out.printf("Field %s : %s; flags=%s%n",
            name, descriptor, field.flags().flags());
}
```

`fieldName()` và `fieldType()` trả `Utf8Entry` của constant pool; gọi `.stringValue()` mới lấy chuỗi. Nếu cần kiểu biểu diễn có cấu trúc mà không phải nạp lớp, dùng `fieldTypeSymbol()` trả `ClassDesc`.

Các field descriptors JVM thường gặp:

| Descriptor | Kiểu Java |
|---|---|
| `I` | `int` |
| `J` | `long` |
| `Z` | `boolean` |
| `D` | `double` |
| `Ljava/lang/String;` | `String` |
| `[I` | `int[]` |
| `[Ljava/lang/String;` | `String[]` |

Field `offset` của ví dụ có descriptor `I` và các flags `PRIVATE`, `FINAL`.

**Descriptor và generic signature không đồng nhất.** Một field `List<String>` thường có descriptor `Ljava/util/List;` do type erasure; thông tin generic chi tiết có thể nằm trong attribute `Signature`. Dùng `attributes()` hoặc `findAttribute(...)` và loại attribute thích hợp khi muốn đọc generic/annotation; không suy diễn từ một chuỗi descriptor.

## 6. MethodModel: method descriptor và Optional<CodeModel>

Đọc danh sách method:

```java
for (MethodModel method : model.methods()) {
    System.out.printf("Method %s%s; flags=%s%n",
            method.methodName().stringValue(),
            method.methodType().stringValue(),
            method.flags().flags());

    if (method.code().isPresent()) {
        System.out.println("  has Code");
    } else {
        System.out.println("  no Code");
    }
}
```

`methodName()` và `methodType()` cũng trả `Utf8Entry`. `methodTypeSymbol()` trả `MethodTypeDesc` khi muốn dùng symbolic descriptor.

| Mã Java | Tên JVM | Descriptor |
|---|---|---|
| Constructor `SampleTarget()` | `<init>` | `()V` |
| `int add(int value)` | `add` | `(I)I` |
| `void main(String[] args)` | `main` | `([Ljava/lang/String;)V` |

Đoạn trong `(...)` biểu diễn tham số; phần sau là kiểu trả về (`V` tương ứng `void`). Static initializer được biểu diễn là `<clinit>` nếu class file có phần này.

**Vì sao `code()` là Optional?** Các method `abstract` hoặc `native` không có `Code` attribute, nên `method.code()` trả `Optional.empty()`. Các method bình thường và constructor có bytecode. Không gọi `method.code().get()` khi chưa kiểm tra; dùng `ifPresent`, `isEmpty`, hoặc `orElseThrow` sau kiểm tra.

## 7. CodeModel: duyệt bytecode thay vì tự giải mã byte[]

`CodeModel` biểu diễn nội dung của `Code` attribute theo các `CodeElement`. Trong đó:

- `Instruction` là một lệnh JVM thực thi: `ILOAD_1`, `IADD`, `GETFIELD`, `INVOKEVIRTUAL`, `IRETURN`, v.v.
- `PseudoInstruction` và các element bổ sung có thể biểu diễn nhãn nhảy, thông tin dòng nguồn, biến cục bộ hoặc metadata ngoại lệ.
- `exceptionHandlers()` trả bảng các vùng catch của method.

Ví dụ thống kê opcode:

```java
method.code().ifPresent(code -> {
    int count = 0;

    for (CodeElement element : code) {
        if (element instanceof Instruction instruction) {
            count++;
            System.out.println("  " + instruction.opcode());
        }
    }

    System.out.println("instructionCount = " + count);
    System.out.println("exceptionHandlers = "
            + code.exceptionHandlers().size());
});
```

Khi chỉ cần số lượng instruction:

```java
long count = code.elementStream()
        .filter(element -> element instanceof Instruction)
        .count();
```

Ở đây `code` là một `CodeModel` đã được lấy từ `method.code()`; không sử dụng đoạn thứ hai ngoài ngữ cảnh ấy. **Số `CodeElement` khác số `Instruction`**, và số instruction cũng khác số **byte** của bytecode vì một instruction có thể dài hơn một byte.

### Đọc invocation

`InvokeInstruction` biểu diễn các lời gọi JVM như `INVOKESTATIC`, `INVOKEVIRTUAL`, `INVOKESPECIAL`, `INVOKEINTERFACE`:

```java
for (CodeElement element : code) {
    if (element instanceof InvokeInstruction call) {
        System.out.printf("Call %s.%s %s%n",
                call.owner().asInternalName(),
                call.name().stringValue(),
                call.type().stringValue());
    }
}
```

Khi phân tích `SampleTarget`, có thể nhận thấy constructor `<init>`, method `add` và `println` của `PrintStream`. Lưu ý `invokedynamic` sử dụng `InvokeDynamicInstruction` khác với `InvokeInstruction`. Nếu muốn lập call graph toàn diện, còn phải xét liên kết động, reflection, native calls và các lời gọi không xác định được chỉ từ bytecode tĩnh.

### Khi nào dùng CodeAttribute?

`CodeAttribute` (không phải `CodeModel` nói chung) có những accessors phản ánh cấu trúc `Code` đọc từ file:

```java
if (code instanceof CodeAttribute attr) {
    System.out.printf("bytes=%d maxStack=%d maxLocals=%d%n",
            attr.codeLength(), attr.maxStack(), attr.maxLocals());
}
```

- `codeLength()` là số **byte** trong mã lệnh.
- `maxStack()` là số slot tối đa của operand stack.
- `maxLocals()` là số slot tối đa của local variable array.
- `codeArray()` trả các byte lệnh gốc nếu thật sự cần xử lý nhị phân mức thấp.

Ưu tiên đọc `Instruction` qua model để tránh tự tính kích thước opcode, branch offsets và tham chiếu constant pool từ `byte[]`.

## 8. Chương trình hoàn chỉnh đọc cả bốn Model

Lưu thành `InspectClassFile.java` bên cạnh `SampleTarget.java`:

```java
import java.io.IOException;
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.lang.classfile.CodeElement;
import java.lang.classfile.CodeModel;
import java.lang.classfile.FieldModel;
import java.lang.classfile.Instruction;
import java.lang.classfile.MethodModel;
import java.lang.classfile.attribute.CodeAttribute;
import java.lang.classfile.instruction.InvokeInstruction;
import java.nio.file.Path;

public class InspectClassFile {
    public static void main(String[] args) throws IOException {
        if (args.length != 1) {
            System.err.println("Usage: java InspectClassFile <path-to-class-file>");
            return;
        }

        ClassModel clazz = ClassFile.of().parse(Path.of(args[0]));
        System.out.println("Class: " + clazz.thisClass().asInternalName());
        System.out.printf("Version: %d.%d%n",
                clazz.majorVersion(), clazz.minorVersion());
        System.out.println("Class flags: " + clazz.flags().flags());

        for (FieldModel field : clazz.fields()) {
            System.out.printf("Field %s : %s; flags=%s%n",
                    field.fieldName().stringValue(),
                    field.fieldType().stringValue(),
                    field.flags().flags());
        }

        for (MethodModel method : clazz.methods()) {
            System.out.printf("Method %s%s; flags=%s%n",
                    method.methodName().stringValue(),
                    method.methodType().stringValue(),
                    method.flags().flags());

            if (method.code().isEmpty()) {
                System.out.println("  <no Code attribute>");
                continue;
            }

            CodeModel code = method.code().orElseThrow();
            int instructionCount = 0;

            for (CodeElement element : code) {
                if (element instanceof Instruction instruction) {
                    instructionCount++;
                    System.out.println("  " + instruction.opcode());
                }
                if (element instanceof InvokeInstruction invocation) {
                    System.out.printf("    call %s.%s %s%n",
                            invocation.owner().asInternalName(),
                            invocation.name().stringValue(),
                            invocation.type().stringValue());
                }
            }

            System.out.println("  instructionCount=" + instructionCount);
            System.out.println("  handlers=" + code.exceptionHandlers().size());

            if (code instanceof CodeAttribute attr) {
                System.out.printf("  bytes=%d maxStack=%d maxLocals=%d%n",
                        attr.codeLength(), attr.maxStack(), attr.maxLocals());
            }
        }
    }
}
```

Dùng JDK 24 (không cần preview):

```bash
javac -d out SampleTarget.java InspectClassFile.java
java -cp out InspectClassFile out/SampleTarget.class
```

Đầu ra có dạng (lược bỏ phần opcode dài):

```text
Class: SampleTarget
Version: 68.0
Class flags: [PUBLIC, SUPER]
Field offset : I; flags=[PRIVATE, FINAL]
Method <init>()V; flags=[PUBLIC]
  ...
Method add(I)I; flags=[PUBLIC]
  ...
Method main([Ljava/lang/String;)V; flags=[PUBLIC, STATIC]
  ...
```

Đây là **ví dụ minh họa**: thứ tự in của `Set<AccessFlag>`, opcode cụ thể, số instruction và debug metadata phụ thuộc compiler/cờ biên dịch. Các descriptor, tên method và major version từ tệp được biên dịch bằng JDK 24 mặc định là những đối chiếu chắc chắn hơn.

Có thể chạy tiếp với `out/InspectClassFile.class` hoặc một `.class` bất kỳ có định dạng được JDK đang dùng hỗ trợ. Trên Windows PowerShell/CMD, nếu đường dẫn có khoảng trắng, đặt đường dẫn tệp trong dấu ngoặc kép.

## 9. Duyệt element hay dùng accessor?

Hai cách đều là API chính thức của JDK 24:

**Accessor** — hữu ích khi chỉ quan tâm fields và methods:

```java
for (FieldModel f : clazz.fields()) {
    System.out.println(f.fieldName().stringValue());
}
for (MethodModel m : clazz.methods()) {
    System.out.println(m.methodName().stringValue());
}
```

**Element traversal** — hữu ích khi phân tích nhiều thành phần hơn:

```java
for (ClassElement element : clazz) {
    switch (element) {
        case FieldModel f ->
            System.out.println("field " + f.fieldName().stringValue());
        case MethodModel m ->
            System.out.println("method " + m.methodName().stringValue());
        default -> { }
    }
}
```

`ClassModel` là `Iterable<ClassElement>`, `MethodModel` là `Iterable<MethodElement>`, `CodeModel` là `Iterable<CodeElement>`. Bạn cũng có thể dùng `elementStream()` và pipeline Stream để lọc, thống kê. Pattern matching trong ví dụ này đã là tính năng Java chuẩn trước JDK 24, không yêu cầu preview.

## 10. Hiệu năng, lỗi và giới hạn thực tế

Các model là **immutable** theo API công khai và hỗ trợ **lazy parsing**. Điều này có nghĩa `parse(...)` thành công **không đảm bảo** tất cả attributes hoặc instructions hợp lệ: khi truy cập sâu tới `FieldModel`, `MethodModel` hay `CodeModel`, parser vẫn có thể ném `IllegalArgumentException`. Vì dữ liệu được phân tích theo nhu cầu, Oracle cũng lưu ý việc chia sẻ cùng model cho nhiều thread không mặc nhiên thread-safe.

| Hiện tượng | Nguyên nhân khả dĩ | Cách xử lý |
|---|---|---|
| `NoSuchFileException` hoặc `IOException` | Đường dẫn sai, chưa biên dịch hoặc không có quyền đọc. | Kiểm tra tệp trong thư mục `out` và quyền truy cập. |
| `IllegalArgumentException` khi parse hoặc duyệt sâu | Class file hỏng hoặc phiên bản cao hơn mức JDK đọc được. | Dùng JDK phù hợp, log tệp bị lỗi, không giả định parse đã kiểm tra toàn bộ dữ liệu. |
| `method.code()` rỗng | Method `abstract` hoặc `native` không có bytecode. | Xử lý `Optional.empty()`. |
| `code.maxStack()` không biên dịch | Phương thức thuộc `CodeAttribute`, không phải `CodeModel`. | Kiểm tra `code instanceof CodeAttribute attr` trước khi gọi. |
| Số `CodeElement` khác số opcode thực | Có cả pseudo-instructions và metadata. | Chỉ đếm `element instanceof Instruction`. |
| Không thấy tên biến cục bộ/dòng nguồn | Class file thiếu debug info hoặc tùy chọn duyệt không đưa metadata ra. | Thử `javac -g`, `javap -v`, kiểm tra các `ClassFile.Option`. |
| Descriptor không thể hiện `List<String>` | Generic type erasure; chi tiết có thể ở `Signature` attribute. | Đọc attributes phù hợp. |
| Chạy mã trên JDK cũ báo thiếu `java.lang.classfile` | API chỉ chuẩn từ JDK 24. | Dùng JDK 24+ hoặc giải pháp phân tích bytecode tương thích với baseline cũ. |

Trong công cụ đọc file không đáng tin cậy, hãy giới hạn kích thước input, số file, thời gian và bộ nhớ. Không tải hoặc chạy class file chỉ để xem metadata. Để kiểm tra lớp **đã nạp tại runtime**, reflection (`Class.getDeclaredMethods()`, v.v.) thường phù hợp hơn; reflection lại không cho phép duyệt opcode như Class-File API.

Các thư viện bên thứ ba như ASM vẫn có giá trị với dự án có yêu cầu tương thích cũ; tuy nhiên từ Java 24, công cụ mới có thể chọn **Class-File API chuẩn** mà không phụ thuộc vào API nội bộ JDK như `jdk.internal.org.objectweb.asm`.

## 11. Bài tập và checklist

1. Thêm field `private String name;` vào `SampleTarget`, biên dịch lại và tìm descriptor `Ljava/lang/String;`.
2. Thêm method `static long multiply(long a, long b)`, dự đoán descriptor `(JJ)J` rồi kiểm tra bằng chương trình.
3. Tạo interface với method `abstract`; quan sát `MethodModel.code().isEmpty()`.
4. Đếm số opcode `INVOKEVIRTUAL`, `INVOKESPECIAL`, `INVOKESTATIC` trong bytecode; giải thích vì sao thống kê này chưa phải call graph đầy đủ.
5. Biên dịch `SampleTarget` bằng `javac --release 21 -d out21 SampleTarget.java`, đọc major version **65** và đối chiếu **68** của JDK 24.
6. Dùng một JDK từ 25 trở lên để phân tích class file của cùng phiên bản; giải thích sự khác nhau giữa version của **tool** và version của **tệp đích**.

**Checklist hoàn thành:**

- [ ] Biết `ClassFile.of().parse(Path)` và `parse(byte[])`.
- [ ] Phân biệt `ClassModel`, `FieldModel`, `MethodModel`, `CodeModel`.
- [ ] Đọc được tên, descriptor, flags và class file version.
- [ ] Xử lý đúng `Optional<CodeModel>` và method thiếu `Code`.
- [ ] Phân biệt `Instruction` với các `CodeElement` khác.
- [ ] Biết `maxStack`, `maxLocals`, `codeLength` thuộc `CodeAttribute`.
- [ ] Hiểu lazy parsing, lỗi có thể phát sinh khi truy cập sâu và giới hạn thread safety.
- [ ] Chạy được ví dụ bằng JDK 24+ **không bật preview**.

## Tài liệu tham khảo chính thức

1. [OpenJDK — JEP 484: Class-File API](https://openjdk.org/jeps/484) — Class-File API chuẩn từ Java 24.
2. [Oracle JDK 24 — JVM APIs](https://docs.oracle.com/en/java/javase/24/vm/jvm-apis.html) — nguyên tắc immutable, tree, lazy parsing.
3. [Oracle JDK 24 — Package java.lang.classfile](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/package-summary.html) — hướng dẫn đọc models và elements.
4. [Oracle JDK 24 — ClassFile](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/ClassFile.html) — parse từ Path hoặc byte array.
5. [Oracle JDK 24 — ClassModel](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/ClassModel.html) — tên lớp, version, fields và methods.
6. [Oracle JDK 24 — FieldModel](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/FieldModel.html) — field name/type/flags.
7. [Oracle JDK 24 — MethodModel](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/MethodModel.html) — method descriptor và Optional code.
8. [Oracle JDK 24 — CodeModel](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/CodeModel.html) — nội dung method.
9. [Oracle JDK 24 — CodeAttribute](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/attribute/CodeAttribute.html) — codeLength, maxStack, maxLocals.
10. [Oracle JDK 24 — InvokeInstruction](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/instruction/InvokeInstruction.html) — lời gọi method trong bytecode.
11. [Oracle JDK 26 — Package java.lang.classfile](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/classfile/package-summary.html) — API vẫn được hỗ trợ trong JDK mới.
