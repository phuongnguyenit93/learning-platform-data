# Duyệt field, method, attribute và `CodeModel`

Class-File API cung cấp mô hình Java để đọc cấu trúc nhị phân của file `.class`: metadata của class, field, method, attribute và các lệnh bytecode trong thân method. API này phù hợp khi xây dựng công cụ phân tích bytecode, kiểm tra dependency, rà soát metadata hoặc hỗ trợ framework cần đọc class file.

**Class-File API là API ổn định từ Java 24 theo JEP 484.** Java 22 (JEP 457) và Java 23 (JEP 466) chỉ là hai giai đoạn preview. Với dự án hiện tại, dùng package `java.lang.classfile` từ JDK 24 trở lên; các ví dụ trong bài không cần `--enable-preview`.

## 1. Trạng thái theo phiên bản

| Phiên bản | JEP | Trạng thái |
| --- | --- | --- |
| Java 22 | JEP 457 – Class-File API | Preview lần đầu. |
| Java 23 | JEP 466 – Class-File API | Preview lần hai. |
| Java 24 | JEP 484 – Class-File API | Chính thức, không còn preview. |
| Java 25 trở lên | API `java.lang.classfile` | Tiếp tục là API chuẩn của JDK. |

Không dùng lại ví dụ preview cũ mà chưa kiểm tra API signature. Cách tạo context, đọc class model và duyệt thành phần trong bài này dùng API đã final từ Java 24.

## 2. Cách tổ chức dữ liệu: model và element

Class-File API biểu diễn file `.class` như một cây các model và element:

```text
ClassModel
├── metadata: tên class, superclass, interfaces, version, flags
├── FieldModel
│   ├── field name, descriptor, flags
│   └── field attributes
├── MethodModel
│   ├── method name, descriptor, flags
│   ├── method attributes
│   └── CodeModel (nếu method có thân)
│       ├── Instruction
│       ├── PseudoInstruction
│       └── code attributes / exception handlers
└── class attributes
```

Các kiểu quan trọng:

| Kiểu | Vai trò | Cách truy cập thường dùng |
| --- | --- | --- |
| `ClassFile` | Context để parse, build, transform và verify class file | `ClassFile.of()` |
| `ClassModel` | Mô hình của toàn bộ class file | `ClassFile.parse(...)` |
| `FieldModel` | Mô hình một field | `ClassModel.fields()` |
| `MethodModel` | Mô hình một method hoặc constructor | `ClassModel.methods()` |
| `AttributedElement` | Thành phần có thể chứa attribute | `attributes()`, `findAttribute(...)` |
| `CodeModel` | Mô hình `Code` attribute, tức thân bytecode của method | `MethodModel.code()` |
| `CodeElement` | Một thành phần trong `CodeModel` | Duyệt `CodeModel` |
| `Instruction` | Lệnh bytecode thực thi | `opcode()`, `sizeInBytes()` |
| `PseudoInstruction` | Metadata được biểu diễn trong quá trình duyệt code | Ví dụ label, line number, local variable |

Model và element là các mô tả immutable. Các model hỗ trợ cả truy cập trực tiếp qua accessor lẫn duyệt tuần tự như một chuỗi element.

## 3. Đọc class file thành `ClassModel`

`ClassFile.of()` tạo context với các option mặc định. Có thể parse từ `Path` hoặc từ mảng byte:

```java
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.nio.file.Path;

ClassFile classFile = ClassFile.of();
ClassModel model = classFile.parse(Path.of("build/classes/java/main/com/example/Order.class"));

System.out.println(model.thisClass().name().stringValue());
System.out.println("Version: " + model.majorVersion() + "." + model.minorVersion());
System.out.println("Superclass: " + model.superclass());
System.out.println("Fields: " + model.fields().size());
System.out.println("Methods: " + model.methods().size());
```

Nếu đã có bytes, dùng `classFile.parse(bytes)`. `ClassModel.thisClass()` trả về entry trong constant pool mô tả tên class; tên nội bộ dùng dấu `/`, ví dụ `com/example/Order`.

`majorVersion()` và `minorVersion()` là phiên bản định dạng class file, không phải chuỗi phiên bản JDK được ghi trực tiếp. Ví dụ, major version 68 tương ứng Java 24, 69 tương ứng Java 25, 70 tương ứng Java 26 và 71 tương ứng Java 27.

## 4. Duyệt field bằng `FieldModel`

`ClassModel.fields()` trả về danh sách `FieldModel`. Mỗi field cung cấp tên, descriptor, kiểu biểu tượng và access flags:

```java
import java.lang.classfile.FieldModel;
import java.lang.reflect.AccessFlag;

for (FieldModel field : model.fields()) {
    System.out.printf(
        "Field: %s %s, flags=%s%n",
        field.fieldType().stringValue(),
        field.fieldName().stringValue(),
        field.flags().flags()
    );

    if (field.flags().has(AccessFlag.STATIC)) {
        System.out.println("  static field");
    }
}
```

`fieldType()` trả về descriptor của JVM, ví dụ:

| Kiểu Java | Field descriptor |
| --- | --- |
| `int` | `I` |
| `boolean` | `Z` |
| `String` | `Ljava/lang/String;` |
| `byte[]` | `[B` |
| `String[][]` | `[[Ljava/lang/String;` |

Nếu muốn làm việc với kiểu biểu tượng thay vì tự giải mã descriptor, dùng `fieldTypeSymbol()`, trả về `ClassDesc`.

`flags()` trả về `AccessFlags`; có thể lấy tập `AccessFlag` bằng `flags().flags()`, kiểm tra một cờ bằng `has(...)`, hoặc đọc bit mask bằng `flagsMask()`. Access flags phụ thuộc vị trí class, field hay method, vì vậy không nên suy diễn modifier Java chỉ từ một bit mà không xét ngữ cảnh.

## 5. Duyệt method bằng `MethodModel`

`ClassModel.methods()` trả về cả method và constructor. Tên constructor trong class file là `<init>`; static initializer có tên `<clinit>`.

```java
import java.lang.classfile.MethodModel;

for (MethodModel method : model.methods()) {
    System.out.printf(
        "Method: %s %s, flags=%s%n",
        method.methodName().stringValue(),
        method.methodType().stringValue(),
        method.flags().flags()
    );
}
```

`methodType()` là method descriptor của JVM, bao gồm danh sách tham số và kiểu trả về. Ví dụ:

```text
()V                              không tham số, trả về void
(I)Z                             nhận int, trả về boolean
(Ljava/lang/String;)V            nhận String, trả về void
([Ljava/lang/String;)V           nhận String[], trả về void
```

`methodTypeSymbol()` trả về `MethodTypeDesc` để thao tác theo kiểu biểu tượng. `MethodModel.code()` trả về `Optional<CodeModel>` vì abstract method, native method và một số method đặc biệt không có `Code` attribute.

## 6. Duyệt attribute

Class file lưu nhiều metadata trong attribute. Attribute có thể nằm ở cấp class, field, method, record component hoặc trong `Code` attribute. Các model có `AttributedElement` cung cấp hai cách đọc chính:

```java
import java.lang.classfile.Attribute;
import java.lang.classfile.AttributedElement;

static void printAttributes(String owner, AttributedElement element) {
    for (Attribute<?> attribute : element.attributes()) {
        System.out.printf(
            "Attribute %s on %s%n",
            attribute.attributeName().stringValue(),
            owner
        );
    }
}
```

Gọi hàm cho class, field và method:

```java
printAttributes("class", model);

for (FieldModel field : model.fields()) {
    printAttributes("field " + field.fieldName().stringValue(), field);
}

for (MethodModel method : model.methods()) {
    printAttributes("method " + method.methodName().stringValue(), method);
}
```

Khi biết loại attribute cần đọc, dùng mapper trong `Attributes` với `findAttribute(...)`:

```java
import java.lang.classfile.Attributes;

model.findAttribute(Attributes.sourceFile())
    .ifPresent(attribute ->
        System.out.println("Source file: " + attribute.sourceFile().stringValue())
    );

model.findAttribute(Attributes.signature())
    .ifPresent(attribute ->
        System.out.println("Generic signature: " + attribute.signature().stringValue())
    );
```

`findAttribute(...)` trả về `Optional` vì attribute có thể không tồn tại. Với loại attribute được phép xuất hiện nhiều lần, dùng `findAttributes(...)` để nhận danh sách. Không nên giả định mọi class đều có `SourceFile`, `Signature`, annotation hay debug metadata.

Một số attribute thường gặp:

| Attribute | Ý nghĩa |
| --- | --- |
| `SourceFile` | Tên file nguồn được compiler ghi vào class file. |
| `Signature` | Generic signature của class, field, method hoặc record component. |
| `ConstantValue` | Giá trị khởi tạo của một số field static final. |
| `Exceptions` | Các exception được khai báo trong `throws`. |
| `RuntimeVisibleAnnotations` | Annotation được lưu để runtime có thể đọc. |
| `MethodParameters` | Metadata tên và flags của tham số nếu compiler ghi vào. |
| `NestHost`, `NestMembers` | Quan hệ nest giữa các class. |
| `PermittedSubclasses` | Danh sách lớp con được phép của sealed class/interface. |

## 7. Truy cập `CodeModel` của method

`CodeModel` biểu diễn phần thân của `Code` attribute: bytecode, exception table và các metadata liên quan. Lấy model qua `MethodModel.code()`:

```java
for (MethodModel method : model.methods()) {
    method.code().ifPresent(code -> {
        long instructionCount = code.elementStream()
            .filter(Instruction.class::isInstance)
            .count();

        System.out.printf(
            "%s: %d bytecode instructions, %d exception handlers%n",
            method.methodName().stringValue(),
            instructionCount,
            code.exceptionHandlers().size()
        );
    });
}
```

Nếu cần các giá trị ở phần header của `Code` attribute như `max_stack`, `max_locals` hoặc độ dài mảng bytecode, đọc `CodeAttribute` qua mapper:

```java
import java.lang.classfile.MethodModel;
import java.lang.classfile.attribute.Attributes;

for (MethodModel method : model.methods()) {
    method.findAttribute(Attributes.code()).ifPresent(codeAttribute -> {
        System.out.println("max_stack=" + codeAttribute.maxStack());
        System.out.println("max_locals=" + codeAttribute.maxLocals());
        System.out.println("code_length=" + codeAttribute.codeLength());
    });
}
```

`CodeModel` có thể được duyệt trực tiếp. Thứ tự element trong `CodeModel` có ý nghĩa vì nó phản ánh thứ tự vị trí trong thân method:

```java
import java.lang.classfile.CodeModel;
import java.lang.classfile.CodeElement;
import java.lang.classfile.Instruction;
import java.lang.classfile.MethodModel;
import java.lang.classfile.instruction.InvokeInstruction;
import java.lang.classfile.instruction.FieldInstruction;

MethodModel method = model.methods().stream()
    .filter(candidate -> candidate.code().isPresent())
    .findFirst()
    .orElseThrow();
CodeModel code = method.code().orElseThrow();

for (CodeElement element : code) {
    if (element instanceof InvokeInstruction invoke) {
        System.out.printf(
            "CALL %s.%s%s%n",
            invoke.owner().name().stringValue(),
            invoke.name().stringValue(),
            invoke.type().stringValue()
        );
    } else if (element instanceof FieldInstruction field) {
        System.out.printf(
            "FIELD %s.%s:%s%n",
            field.owner().name().stringValue(),
            field.name().stringValue(),
            field.type().stringValue()
        );
    } else if (element instanceof Instruction instruction) {
        System.out.println(instruction.opcode());
    }
}
```

`InvokeInstruction` mô tả lời gọi method như `invokevirtual`, `invokestatic`, `invokespecial` hoặc `invokeinterface`. `FieldInstruction` mô tả truy cập field như `getfield`, `putfield`, `getstatic` hoặc `putstatic`. Cả hai đều là `Instruction`, vì vậy cần kiểm tra loại cụ thể trước nhánh `Instruction` tổng quát.

## 8. `CodeElement` không phải lúc nào cũng là bytecode instruction

Khi duyệt `CodeModel`, không phải mọi element đều là lệnh thực thi. Ngoài `Instruction`, API còn đưa ra `PseudoInstruction` để biểu diễn metadata hoặc vị trí trong code, chẳng hạn:

- `LabelTarget`: vị trí mà một nhánh có thể nhảy tới.
- `LineNumber`: ánh xạ vị trí bytecode với số dòng nguồn.
- `LocalVariable` và `LocalVariableType`: metadata biến cục bộ nếu class file có debug information.
- `ExceptionCatch`: entry trong exception table.

Vì vậy, nếu muốn đếm bytecode instruction, hãy lọc `Instruction.class::isInstance`; không đếm toàn bộ `CodeElement`. Nếu muốn dựng sơ đồ control flow hoặc phân tích vị trí nhánh, cần giữ lại label và các pseudo-instruction liên quan.

Một số metadata của `Code` cũng có cách truy cập riêng:

- Line number và local variable metadata được biểu diễn như element trong `CodeModel`.
- `StackMapTable` được đọc tường minh bằng `code.findAttribute(Attributes.stackMapTable())` khi cần.
- `CodeModel.exceptionHandlers()` trả về exception table của method.

Không phải mọi class file đều có tên biến cục bộ hoặc số dòng. Compiler có thể bỏ debug information; khi đó việc thiếu các pseudo-instruction tương ứng là bình thường.

## 9. Duyệt toàn bộ model như một chuỗi element

Khi cần xử lý class theo cấu trúc tổng quát, có thể duyệt `ClassModel` trực tiếp vì nó là `Iterable<ClassElement>`:

```java
import java.lang.classfile.Attribute;
import java.lang.classfile.ClassElement;
import java.lang.classfile.FieldModel;
import java.lang.classfile.MethodModel;

for (ClassElement element : model) {
    if (element instanceof FieldModel field) {
        System.out.println("FIELD " + field.fieldName().stringValue());
    } else if (element instanceof MethodModel method) {
        System.out.println("METHOD " + method.methodName().stringValue());
    } else if (element instanceof Attribute<?> attribute) {
        System.out.println("ATTRIBUTE " + attribute.attributeName().stringValue());
    }
}
```

Tương tự, `FieldModel` và `MethodModel` cũng là compound element, có thể duyệt bằng `elementStream()`, `elementList()` hoặc vòng lặp `for`. Dùng accessor như `fields()`, `methods()` khi chỉ cần một loại thành phần; dùng element traversal khi muốn xử lý các loại thành phần theo cùng một luồng.

## 10. Attribute đặc biệt và attribute không nhận diện

Phần lớn attribute chuẩn được biểu diễn bằng các interface trong `java.lang.classfile.attribute` và có mapper tương ứng trong `Attributes`. Tuy nhiên, không phải tất cả attribute đều xuất hiện như một element thông thường:

- `BootstrapMethods` được xử lý như một phần của constant pool.
- `LineNumberTable`, `LocalVariableTable` và `LocalVariableTypeTable` được biểu diễn qua pseudo-instruction trong `CodeModel`.
- `StackMapTable` được truy cập qua API đọc attribute tường minh.

Nếu cần nội dung `BootstrapMethods`, đọc attribute tường minh qua `model.findAttribute(Attributes.bootstrapMethods())`; không trông đợi nó xuất hiện như một `ClassElement` khi duyệt cây.

```java
import java.lang.classfile.attribute.Attributes;

model.findAttribute(Attributes.bootstrapMethods())
    .ifPresent(attribute -> System.out.println(attribute.bootstrapMethods()));
```

Attribute không được mapper nhận diện sẽ được biểu diễn bằng `UnknownAttribute`; nội dung có thể đọc dưới dạng `byte[]`. Nếu cần diễn giải một attribute riêng của công cụ/framework, đăng ký mapper phù hợp qua `ClassFile.AttributeMapperOption` hoặc xây dựng kiểu dựa trên `CustomAttribute`. Đừng tự giả định một attribute không biết tên có thể bỏ đi mà không ảnh hưởng đến mục đích xử lý class file.

## 11. Chương trình hoàn chỉnh: in metadata và các lời gọi trong bytecode

Ví dụ sau nhận đường dẫn tới file `.class`, in thông tin class, field, method, attribute và các lệnh gọi method/truy cập field trong `CodeModel`:

```java
import java.io.IOException;
import java.lang.classfile.Attribute;
import java.lang.classfile.AttributedElement;
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.lang.classfile.CodeElement;
import java.lang.classfile.CodeModel;
import java.lang.classfile.FieldModel;
import java.lang.classfile.Instruction;
import java.lang.classfile.MethodModel;
import java.lang.classfile.instruction.FieldInstruction;
import java.lang.classfile.instruction.InvokeInstruction;
import java.nio.file.Path;

public final class ClassFileInspector {
    public static void main(String[] args) throws IOException {
        if (args.length != 1) {
            throw new IllegalArgumentException("Usage: ClassFileInspector <file.class>");
        }

        ClassModel model = ClassFile.of().parse(Path.of(args[0]));

        System.out.println("Class: " + model.thisClass().name().stringValue());
        System.out.println("Version: " + model.majorVersion() + "." + model.minorVersion());
        printAttributes("class", model);

        for (FieldModel field : model.fields()) {
            System.out.printf(
                "FIELD %s %s %s%n",
                field.fieldType().stringValue(),
                field.fieldName().stringValue(),
                field.flags().flags()
            );
            printAttributes("field " + field.fieldName().stringValue(), field);
        }

        for (MethodModel method : model.methods()) {
            String name = method.methodName().stringValue();
            System.out.printf(
                "METHOD %s %s %s%n",
                name,
                method.methodType().stringValue(),
                method.flags().flags()
            );
            printAttributes("method " + name, method);
            method.code().ifPresent(code -> printCode(name, code));
        }
    }

    private static void printAttributes(String owner, AttributedElement element) {
        for (Attribute<?> attribute : element.attributes()) {
            System.out.printf(
                "  ATTRIBUTE %s on %s%n",
                attribute.attributeName().stringValue(),
                owner
            );
        }
    }

    private static void printCode(String methodName, CodeModel code) {
        long count = code.elementStream()
            .filter(Instruction.class::isInstance)
            .count();

        System.out.printf(
            "  CODE %s: %d instructions, %d exception handlers%n",
            methodName,
            count,
            code.exceptionHandlers().size()
        );

        for (CodeElement element : code) {
            if (element instanceof InvokeInstruction invoke) {
                System.out.printf(
                    "    CALL %s.%s%s%n",
                    invoke.owner().name().stringValue(),
                    invoke.name().stringValue(),
                    invoke.type().stringValue()
                );
            } else if (element instanceof FieldInstruction field) {
                System.out.printf(
                    "    FIELD %s.%s:%s%n",
                    field.owner().name().stringValue(),
                    field.name().stringValue(),
                    field.type().stringValue()
                );
            }
        }
    }
}
```

Biên dịch bằng JDK 24 trở lên:

```bash
javac --release 24 ClassFileInspector.java
java ClassFileInspector build/classes/java/main/com/example/Order.class
```

Nếu dùng JDK 25 hoặc mới hơn, `--release 24` giữ mức API tối thiểu của chương trình ở Java 24. Không cần `--enable-preview`.

## 12. Lưu ý về lazy parsing, lỗi dữ liệu và tương thích

Class-File API parse theo nhu cầu. `ClassFile.parse(...)` tạo model mà không nhất thiết giải mã toàn bộ nội dung ngay lập tức. Một số lỗi trong file class hỏng chỉ xuất hiện khi truy cập field, method, attribute hoặc instruction tương ứng.

- Với `parse(Path)`, xử lý `IOException` cho lỗi đọc file.
- Với file không hợp lệ hoặc class-file version không được runtime hỗ trợ, `IllegalArgumentException` có thể xuất hiện ở `parse(...)` hoặc ở lần gọi accessor sau đó.
- Vì model được inflate lazy, không mặc định chia sẻ cùng một `ClassModel` cho nhiều thread cùng lúc; hãy quản lý quyền truy cập hoặc parse riêng theo nhu cầu.
- Khi phân tích class từ nguồn không tin cậy, coi cả quá trình truy cập model là thao tác có thể thất bại; không chỉ bọc riêng lệnh `parse`.
- Runtime chỉ hỗ trợ các class-file version mà nó hiểu. Nếu cần xử lý class được biên dịch bởi JDK mới hơn, hãy chạy công cụ trên JDK có hỗ trợ version đó.

Class file cũng không phải bản sao đầy đủ của mã nguồn. Tên biến cục bộ, số dòng, generic signature và một số annotation chỉ có khi compiler ghi metadata tương ứng. Các method synthetic, bridge hoặc constructor được compiler sinh cũng có thể xuất hiện trong model.

## 13. Khi nào dùng Class-File API và khi nào dùng công cụ khác?

- Dùng **Class-File API** khi chương trình cần đọc có cấu trúc, phân tích dependency, kiểm tra attribute hoặc xử lý bytecode bằng Java code.
- Dùng **`javap -v`** khi cần xem nhanh một class file trong terminal hoặc debug thủ công; đây vẫn là công cụ JDK hữu ích.
- Dùng **Reflection** khi cần thông tin về class đã được load và hành vi runtime. Reflection không thay thế việc đọc bytecode hay attribute chưa được phản ánh trong mô hình reflection.
- Chỉ dùng thư viện bytecode bên ngoài khi dự án cần hỗ trợ runtime cũ hơn Java 24 hoặc có nhu cầu cụ thể mà API chuẩn không đáp ứng. Không phụ thuộc vào các bản sao nội bộ của thư viện trong JDK như một API công khai.

## Tài liệu tham khảo

- [JEP 484 – Class-File API](https://openjdk.org/jeps/484): API chính thức từ Java 24.
- [JEP 457 – Class-File API (Preview)](https://openjdk.org/jeps/457): giai đoạn preview đầu tiên trong Java 22.
- [JEP 466 – Class-File API (Second Preview)](https://openjdk.org/jeps/466): giai đoạn preview thứ hai trong Java 23.
- [Java SE 27 API – `java.lang.classfile`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/package-summary.html): tổng quan model, element, attribute, constant pool và lazy parsing.
- [Java SE 27 API – `ClassModel`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassModel.html): accessor cho fields, methods, flags, version và attributes.
- [Java SE 27 API – `FieldModel`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/FieldModel.html) và [Java SE 27 API – `MethodModel`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/MethodModel.html): metadata và traversal của field/method.
- [Java SE 27 API – `CodeModel`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/CodeModel.html): duyệt instruction, pseudo-instruction và exception handler.
- [Java SE 27 API – `Attribute`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/Attribute.html) và [Java SE 27 API – `Attributes`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/Attributes.html): attribute mappers và cách đọc attribute chuẩn.
- [Oracle JVM APIs – Class-File API](https://docs.oracle.com/en/java/javase/24/vm/jvm-apis.html): nguyên tắc model immutable, lazy parsing và kiến trúc API.
