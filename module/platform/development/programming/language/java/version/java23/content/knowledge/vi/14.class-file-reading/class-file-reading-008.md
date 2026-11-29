# Đọc tên, chữ ký và các tham chiếu phụ thuộc

Khi phân tích một thư viện Java đã biên dịch, ba nhóm thông tin thường cần tìm là: tên lớp và thành viên, chữ ký kiểu của field/method, và các lớp hoặc thành viên mà bytecode tham chiếu. Những thông tin này có thể lấy trực tiếp từ tệp `.class` mà không cần nạp lớp vào JVM.

Java có Class-File API chuẩn trong `java.lang.classfile` từ JDK 24. API này được giới thiệu dưới dạng preview ở Java 22 (JEP 457), tiếp tục ở Java 23 (JEP 466), rồi hoàn tất ở Java 24 (JEP 484). Vì vậy, các ví dụ trong bài dùng API ổn định từ JDK 24 trở lên, không cần `--enable-preview`. Mã viết cho preview Java 22/23 chỉ còn giá trị tham khảo lịch sử; hãy dùng chữ ký API của JDK mục tiêu khi đọc ví dụ cũ.

## 1. Ba lớp thông tin trong một class file

Một class file chứa nhiều hơn tên lớp và danh sách method. Với mục tiêu đọc tên, chữ ký và tham chiếu, hãy bắt đầu từ ba nhóm sau:

| Nhóm | Nơi lưu trong class file | Có thể trả lời câu hỏi |
| --- | --- | --- |
| Định danh và cấu trúc | `this_class`, `super_class`, `interfaces`, `field_info`, `method_info` | Lớp tên gì, kế thừa lớp nào, triển khai interface nào, có field/method nào? |
| Chữ ký | Descriptor trong field/method; `Signature` attribute khi có generic type | Kiểu field là gì, method nhận tham số và trả về kiểu nào, generic type nào được khai báo? |
| Tham chiếu | Constant pool, bytecode instruction và các attribute | Bytecode gọi method nào, đọc/ghi field nào, dùng kiểu nào, có call site động nào? |

API mô hình hóa các cấu trúc đó bằng những kiểu như `ClassModel`, `FieldModel`, `MethodModel`, `CodeModel`, `ClassEntry`, `MemberRefEntry` và các instruction. Các model là mô tả bất biến, được phân tích lười khi truy cập. Điều này giúp đọc metadata mà không cần tự giải mã offset hoặc constant pool index trong mảng byte.

## 2. Đọc một class file bằng `ClassFile`

`ClassFile` là context cung cấp thao tác parse, build, transform và verify. Để đọc tệp trên đĩa, dùng `ClassFile.of().parse(Path)`:

```java
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.nio.file.Path;

public class ReadClassIdentity {
    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException(
                    "Usage: java ReadClassIdentity <class-file>");
        }

        ClassModel model = ClassFile.of().parse(Path.of(args[0]));

        System.out.println("Class: " + model.thisClass().asInternalName());
        System.out.println("Class-file version: "
                + model.majorVersion() + "." + model.minorVersion());

        model.superclass().ifPresentOrElse(
                parent -> System.out.println(
                        "Superclass: " + parent.asInternalName()),
                () -> System.out.println("Superclass: <none>"));

        System.out.println("Interfaces:");
        model.interfaces().forEach(type ->
                System.out.println("  " + type.asInternalName()));
    }
}
```

Biên dịch và chạy trên JDK 24 trở lên:

```bash
javac ReadClassIdentity.java
java ReadClassIdentity path/to/com/example/OrderService.class
```

`thisClass()` trả về `ClassEntry`; `asInternalName()` dùng tên nội bộ của JVM, trong đó dấu `/` phân cách package. Ví dụ `com/example/OrderService` tương ứng tên nhị phân `com.example.OrderService` trong mã Java. Với superclass, API trả `Optional<ClassEntry>` vì `java.lang.Object` và module descriptor không có superclass thông thường.

`majorVersion()` và `minorVersion()` cho biết phiên bản định dạng class file. Nếu cần kiểm tra JDK đang chạy hỗ trợ đến phiên bản nào, dùng `ClassFile.latestMajorVersion()` thay vì tự duy trì bảng số phiên bản. `ClassFile.parse` ném `IOException` khi không đọc được tệp và có thể ném `IllegalArgumentException` khi dữ liệu sai định dạng hoặc phiên bản class file không được runtime hỗ trợ.

## 3. Đọc tên field, method và descriptor

`ClassModel.fields()` trả về danh sách `FieldModel`; `ClassModel.methods()` trả về danh sách `MethodModel`. Hai model cung cấp tên, cờ truy cập và descriptor tương ứng.

```java
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.lang.classfile.FieldModel;
import java.lang.classfile.MethodModel;
import java.nio.file.Path;

public class ReadMembers {
    public static void main(String[] args) throws Exception {
        ClassModel model = ClassFile.of().parse(Path.of(args[0]));

        System.out.println("Fields:");
        for (FieldModel field : model.fields()) {
            System.out.printf("  %s : %s%n",
                    field.fieldName().stringValue(),
                    field.fieldType().stringValue());
        }

        System.out.println("Methods:");
        for (MethodModel method : model.methods()) {
            System.out.printf("  %s%s%n",
                    method.methodName().stringValue(),
                    method.methodType().stringValue());
        }
    }
}
```

`fieldName()` và `methodName()` trả về `Utf8Entry`; gọi `stringValue()` để lấy chuỗi. `fieldType()` và `methodType()` cũng trả về `Utf8Entry`, nhưng nội dung là descriptor của JVM chứ không phải tên kiểu Java đã định dạng.

### Đọc descriptor

Descriptor là cách JVM biểu diễn kiểu của field hoặc method. Nó là thông tin quan trọng cho liên kết bytecode và khác với chữ ký generic trong `Signature` attribute.

| Ký hiệu | Kiểu |
| --- | --- |
| `B` | `byte` |
| `C` | `char` |
| `D` | `double` |
| `F` | `float` |
| `I` | `int` |
| `J` | `long` |
| `S` | `short` |
| `Z` | `boolean` |
| `V` | `void` — chỉ dùng làm kiểu trả về method |
| `Lpkg/Type;` | Kiểu tham chiếu, ví dụ `Ljava/lang/String;` |
| `[` | Mảng, ví dụ `[I` là `int[]`, `[Ljava/lang/String;` là `String[]` |

Descriptor method có dạng `(tham-số)kiểu-trả-về`. Ví dụ:

```text
find(Ljava/lang/String;I)Z
```

Descriptor này mô tả method nhận `String` và `int`, trả về `boolean`. Một method `public boolean find(String key, int limit)` có descriptor như trên. Descriptor không ghi tên tham số, modifier `public`, `static` hay tên generic type.

Các cờ truy cập được cung cấp qua `field.flags()`, `method.flags()` và `model.flags()`. Nếu cần tạo báo cáo tương tự chữ ký Java, kết hợp cờ truy cập với tên và descriptor; không suy ra modifier chỉ từ descriptor.

## 4. Descriptor và generic signature không giống nhau

Java compiler thường xóa thông tin generic khỏi descriptor để JVM liên kết kiểu đã xóa (*type erasure*). Nếu cần biết một field khai báo `List<String>` thay vì chỉ `List`, hãy đọc `Signature` attribute.

Ví dụ:

```java
import java.util.List;

public class Catalog {
    private List<String> names;

    public List<String> findByPrefix(String prefix) {
        return names.stream()
                .filter(name -> name.startsWith(prefix))
                .toList();
    }
}
```

Field `names` có descriptor `Ljava/util/List;`, nhưng generic signature là `Ljava/util/List<Ljava/lang/String;>;`. Method `findByPrefix` có descriptor `(Ljava/lang/String;)Ljava/util/List;`; generic signature giữ thêm kiểu `String` của phần tử trong `List`.

Có thể đọc attribute này bằng mapper dựng sẵn:

```java
import java.lang.classfile.Attributes;

model.findAttribute(Attributes.signature())
        .ifPresent(signature -> System.out.println(
                "Class generic signature: "
                        + signature.signature().stringValue()));

for (FieldModel field : model.fields()) {
    field.findAttribute(Attributes.signature())
            .ifPresent(signature -> System.out.println(
                    field.fieldName().stringValue() + " generic signature: "
                            + signature.signature().stringValue()));
}

for (MethodModel method : model.methods()) {
    method.findAttribute(Attributes.signature())
            .ifPresent(signature -> System.out.println(
                    method.methodName().stringValue() + " generic signature: "
                            + signature.signature().stringValue()));
}
```

`SignatureAttribute.signature()` trả chuỗi generic signature thô. Khi cần phân tích cấu trúc generic, có thể dùng `asClassSignature()`, `asMethodSignature()` hoặc `asTypeSignature()` thay vì tự tách chuỗi. Attribute này chỉ xuất hiện khi cấu trúc có generic signature cần lưu; không có attribute không có nghĩa là field hoặc method không có kiểu.

Các attribute khác cũng mang tham chiếu kiểu. Ví dụ, `Attributes.exceptions()` đọc danh sách exception khai báo trong `throws`; annotation attribute lưu kiểu annotation và các giá trị; record attribute lưu thành phần record; `NestHost`, `NestMembers`, `PermittedSubclasses` lưu quan hệ giữa các lớp. Khi viết công cụ phân tích dependency toàn diện, đừng chỉ dựa vào danh sách instruction.

## 5. Đọc các tham chiếu trong constant pool

Constant pool là bảng các hằng số và tham chiếu tượng trưng được class file sử dụng. Trong đó có `ClassEntry` cho tên kiểu, `FieldRefEntry` cho tham chiếu field, `MethodRefEntry` cho method của class, `InterfaceMethodRefEntry` cho method của interface, cùng các entry cho method handle, method type, dynamic constant và call site.

`ClassModel.constantPool()` trả về `ConstantPool`, một `Iterable<PoolEntry>`. Có thể duyệt trực tiếp bằng vòng `for-each`; iterator tự bỏ qua index không sử dụng (ví dụ slot thứ hai của `long` hoặc `double`), do đó an toàn hơn việc tự lặp qua các index thô.

```java
import java.lang.classfile.ClassModel;
import java.lang.classfile.constantpool.ClassEntry;
import java.lang.classfile.constantpool.MemberRefEntry;
import java.lang.classfile.constantpool.PoolEntry;
import java.util.Set;
import java.util.TreeSet;

static void printConstantPoolReferences(ClassModel model) {
    Set<String> classNames = new TreeSet<>();
    Set<String> memberReferences = new TreeSet<>();

    for (PoolEntry entry : model.constantPool()) {
        if (entry instanceof ClassEntry classEntry) {
            classNames.add(classEntry.asInternalName());
        }

        if (entry instanceof MemberRefEntry memberRef) {
            memberReferences.add(describe(memberRef));
        }
    }

    System.out.println("Class entries:");
    classNames.forEach(name -> System.out.println("  " + name));

    System.out.println("Member references:");
    memberReferences.forEach(ref -> System.out.println("  " + ref));
}

static String describe(MemberRefEntry reference) {
    return reference.owner().asInternalName()
            + "." + reference.name().stringValue()
            + " " + reference.type().stringValue();
}
```

Một `MemberRefEntry` gồm owner và `NameAndTypeEntry`; API cung cấp trực tiếp `owner()`, `name()` và `type()`. Với field, `type()` là field descriptor; với method, đó là method descriptor. `FieldRefEntry`, `MethodRefEntry` và `InterfaceMethodRefEntry` đều là `MemberRefEntry`, vì vậy có thể xử lý chung.

`ClassEntry.asInternalName()` thường trả tên nội bộ như `java/util/List`. Nếu entry biểu diễn kiểu mảng, giá trị trả về là array descriptor, chẳng hạn `[Ljava/lang/String;`. Không được mặc định mọi `ClassEntry` đều là tên lớp dạng `package/Class`.

Lưu ý: constant pool có thể chứa entry được giữ lại nhưng không được một lệnh bytecode trực tiếp sử dụng. Vì vậy, danh sách trên là các tham chiếu được ghi trong constant pool, không phải bằng chứng rằng mọi lớp đều được nạp hoặc mọi method đều được thực thi.

## 6. Phân biệt tham chiếu trong bytecode với tham chiếu trong constant pool

Để biết method nào thực sự có lệnh gọi method hoặc truy cập field, hãy duyệt `CodeModel` của từng method. `MethodModel.code()` trả `Optional<CodeModel>` vì abstract method và native method không có phần thân bytecode thông thường.

Hai loại instruction thường gặp:

- `InvokeInstruction` mô tả `invokevirtual`, `invokestatic`, `invokespecial` và `invokeinterface`. Nó cung cấp `owner()`, `name()`, `type()` và `method()`.
- `FieldInstruction` mô tả `getfield`, `putfield`, `getstatic` và `putstatic`. Nó cung cấp `owner()`, `name()`, `type()` và `field()`.

```java
import java.lang.classfile.CodeElement;
import java.lang.classfile.MethodModel;
import java.lang.classfile.instruction.FieldInstruction;
import java.lang.classfile.instruction.InvokeInstruction;

static void printCodeReferences(MethodModel method) {
    method.code().ifPresent(code -> {
        String methodId = method.methodName().stringValue()
                + method.methodType().stringValue();

        for (CodeElement element : code) {
            if (element instanceof InvokeInstruction invoke) {
                System.out.printf("CALL %s in %s -> %s%n",
                        invoke.opcode(), methodId, describe(invoke.method()));
            } else if (element instanceof FieldInstruction field) {
                System.out.printf("FIELD %s in %s -> %s%n",
                        field.opcode(), methodId, describe(field.field()));
            }
        }
    });
}
```

Kết quả cho biết method nguồn nào có lệnh gọi hoặc truy cập đến thành viên nào. Nếu cùng một method được gọi nhiều lần, phần duyệt instruction sẽ cho thấy từng vị trí sử dụng; tập tham chiếu constant pool thường chỉ cần ghi nhận mỗi entry một lần.

### Xử lý riêng `invokedynamic`

`invokedynamic` không giống một lời gọi method tĩnh có owner/name/descriptor thông thường. Nó đại diện cho call site được tính toán động và liên kết qua bootstrap method. Java compiler sử dụng cơ chế này cho một số cấu trúc ngôn ngữ như lambda và nối chuỗi.

Class-File API mô hình hóa lệnh này bằng `InvokeDynamicInstruction`:

```java
import java.lang.classfile.instruction.InvokeDynamicInstruction;

if (element instanceof InvokeDynamicInstruction dynamic) {
    System.out.printf("INDY %s%s bootstrap=%s args=%s%n",
            dynamic.name().stringValue(),
            dynamic.type().stringValue(),
            dynamic.bootstrapMethod(),
            dynamic.bootstrapArgs());
}
```

Thông tin bootstrap method và bootstrap arguments giúp hiểu cơ chế liên kết call site. Nếu chỉ quét `InvokeInstruction`, công cụ sẽ bỏ sót `invokedynamic`. Tương tự, `ConstantDynamicEntry` biểu diễn hằng số được tính toán động; nó không phải lệnh gọi method thông thường.

## 7. Chương trình báo cáo tên, chữ ký và tham chiếu

Ví dụ sau kết hợp các phần trên thành một chương trình chạy độc lập. Nó in định danh lớp, superclass, interface, field, method, generic signature, tham chiếu trong constant pool và các lệnh gọi/truy cập trong bytecode.

```java
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.lang.classfile.CodeElement;
import java.lang.classfile.FieldModel;
import java.lang.classfile.MethodModel;
import java.lang.classfile.Attributes;
import java.lang.classfile.constantpool.ClassEntry;
import java.lang.classfile.constantpool.MemberRefEntry;
import java.lang.classfile.constantpool.PoolEntry;
import java.lang.classfile.instruction.FieldInstruction;
import java.lang.classfile.instruction.InvokeDynamicInstruction;
import java.lang.classfile.instruction.InvokeInstruction;
import java.nio.file.Path;
import java.util.Set;
import java.util.TreeSet;

public class ClassFileReport {
    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException(
                    "Usage: java ClassFileReport <class-file>");
        }

        ClassModel model = ClassFile.of().parse(Path.of(args[0]));
        reportClass(model);
    }

    private static void reportClass(ClassModel model) {
        System.out.println("CLASS " + model.thisClass().asInternalName());
        System.out.printf("VERSION %d.%d%n",
                model.majorVersion(), model.minorVersion());

        model.superclass().ifPresent(parent ->
                System.out.println("EXTENDS " + parent.asInternalName()));

        model.interfaces().forEach(type ->
                System.out.println("IMPLEMENTS " + type.asInternalName()));

        model.findAttribute(Attributes.signature()).ifPresent(signature ->
                System.out.println("GENERIC " + signature.signature().stringValue()));

        for (FieldModel field : model.fields()) {
            System.out.printf("FIELD %s : %s%n",
                    field.fieldName().stringValue(),
                    field.fieldType().stringValue());
            field.findAttribute(Attributes.signature()).ifPresent(signature ->
                    System.out.println("  GENERIC "
                            + signature.signature().stringValue()));
        }

        for (MethodModel method : model.methods()) {
            System.out.printf("METHOD %s%s%n",
                    method.methodName().stringValue(),
                    method.methodType().stringValue());

            method.findAttribute(Attributes.signature()).ifPresent(signature ->
                    System.out.println("  GENERIC "
                            + signature.signature().stringValue()));

            method.findAttribute(Attributes.exceptions()).ifPresent(exceptions ->
                    exceptions.exceptions().forEach(exception ->
                            System.out.println("  THROWS "
                                    + exception.asInternalName())));

            printCodeReferences(method);
        }

        printConstantPoolReferences(model);
    }

    private static void printConstantPoolReferences(ClassModel model) {
        Set<String> classes = new TreeSet<>();
        Set<String> members = new TreeSet<>();

        for (PoolEntry entry : model.constantPool()) {
            if (entry instanceof ClassEntry classEntry) {
                classes.add(classEntry.asInternalName());
            }
            if (entry instanceof MemberRefEntry memberRef) {
                members.add(describe(memberRef));
            }
        }

        System.out.println("CONSTANT-POOL CLASSES");
        classes.forEach(value -> System.out.println("  " + value));

        System.out.println("CONSTANT-POOL MEMBERS");
        members.forEach(value -> System.out.println("  " + value));
    }

    private static void printCodeReferences(MethodModel method) {
        method.code().ifPresent(code -> {
            String source = method.methodName().stringValue()
                    + method.methodType().stringValue();

            for (CodeElement element : code) {
                if (element instanceof InvokeInstruction invoke) {
                    System.out.printf("  CALL %s %s -> %s%n",
                            invoke.opcode(), source, describe(invoke.method()));
                } else if (element instanceof FieldInstruction field) {
                    System.out.printf("  FIELD %s %s -> %s%n",
                            field.opcode(), source, describe(field.field()));
                } else if (element instanceof InvokeDynamicInstruction dynamic) {
                    System.out.printf("  INDY %s%s bootstrap=%s args=%s%n",
                            dynamic.name().stringValue(),
                            dynamic.type().stringValue(),
                            dynamic.bootstrapMethod(),
                            dynamic.bootstrapArgs());
                }
            }
        });
    }

    private static String describe(MemberRefEntry reference) {
        return reference.owner().asInternalName()
                + "." + reference.name().stringValue()
                + " " + reference.type().stringValue();
    }
}
```

Biên dịch và chạy:

```bash
javac ClassFileReport.java
java ClassFileReport path/to/com/example/Catalog.class
```

Chương trình chỉ cần JDK 24 trở lên. `ClassFileReport` không dùng reflection, không nạp `Catalog.class` vào class loader và không cần thêm thư viện bytecode bên ngoài.

## 8. Hiểu đúng kết quả khi phân tích dependency

Một báo cáo class file giúp tìm tham chiếu tượng trưng, nhưng không tự giải quyết toàn bộ dependency graph của ứng dụng. Hãy phân biệt các loại kết quả:

| Nguồn thông tin | Ý nghĩa | Giới hạn |
| --- | --- | --- |
| `thisClass`, `superclass`, `interfaces` | Quan hệ cấu trúc trực tiếp của lớp | Không cho biết mọi lớp được dùng trong method body |
| Field/method descriptor | Kiểu JVM cần cho khai báo thành viên | Descriptor không giữ generic type đã bị xóa |
| `Signature` attribute | Generic type và type variable | Có thể không tồn tại; không thay descriptor trong liên kết JVM |
| `ClassEntry` trong constant pool | Kiểu được ghi thành entry trong class file | Có thể bao gồm entry không được instruction thực thi |
| `MemberRefEntry` | Tham chiếu tượng trưng đến field/method của owner | Không chứng minh owner có mặt trên runtime classpath hoặc lời gọi đã chạy |
| Bytecode instructions | Vị trí gọi method/truy cập field được mã hóa trong code | Không thể hiện mọi dependency qua reflection, cấu hình hoặc resource ngoài class file |
| `InvokeDynamicInstruction` và bootstrap | Call site động cùng bootstrap metadata | Cần phân tích bootstrap method/arguments để hiểu đích liên kết |

Một số nguồn phụ thuộc có thể nằm ngoài danh sách `MemberRefEntry`: tên lớp được tạo từ chuỗi rồi truyền cho `Class.forName`, tên provider trong `ServiceLoader`, cấu hình XML/JSON, tên lớp trong resource, module descriptor hoặc dependency được nạp bởi framework. Muốn lập dependency graph cho ứng dụng, cần kết hợp phân tích class file với module path, classpath, resource và cấu hình triển khai.

Class-File API cũng không xác nhận rằng một tham chiếu sẽ phân giải thành công trong môi trường chạy. Nó đọc biểu diễn nhị phân và tham chiếu tượng trưng; việc phân giải còn phụ thuộc class loader, module readability, visibility, phiên bản thư viện và môi trường triển khai.

## 9. Kiểm tra thủ công bằng `javap`

Khi cần đối chiếu kết quả của chương trình, `javap` là công cụ JDK phù hợp để xem nhanh class file:

```bash
javap -p -s -v path/to/com/example/Catalog.class
```

- `-p` hiển thị cả thành viên private.
- `-s` hiển thị descriptor của field và method.
- `-v` hiển thị chi tiết constant pool, attribute và bytecode.

`javap` thích hợp cho một lần kiểm tra thủ công. Class-File API phù hợp khi cần tự động quét nhiều class, tạo báo cáo, áp dụng quy tắc kiến trúc hoặc tích hợp phân tích vào công cụ build.

## 10. Trạng thái phiên bản và tài liệu tham khảo

| Phiên bản | JEP | Trạng thái |
| --- | --- | --- |
| Java 22 | JEP 457 | Preview lần đầu |
| Java 23 | JEP 466 | Preview lần hai; đây là trạng thái khi tính năng được giới thiệu trong module này |
| Java 24 | JEP 484 | API chính thức, không cần `--enable-preview` |
| Java 25–27 | Java SE API | API ổn định trong `java.base` |

- [JEP 457: Class-File API (Preview)](https://openjdk.org/jeps/457) — preview đầu tiên trong JDK 22.
- [JEP 466: Class-File API (Second Preview)](https://openjdk.org/jeps/466) — preview lần hai trong JDK 23.
- [JEP 484: Class-File API](https://openjdk.org/jeps/484) — hoàn tất API trong JDK 24.
- [ClassFile — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassFile.html) — parse, build, transform, verify và phiên bản class file runtime hỗ trợ.
- [ClassModel — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassModel.html) — tên lớp, superclass, interface, field, method và constant pool.
- [FieldModel — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/FieldModel.html) — tên, descriptor và cờ truy cập của field.
- [MethodModel — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/MethodModel.html) — tên, method descriptor, generic attributes và code body.
- [ConstantPool — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/constantpool/ConstantPool.html) — duyệt các entry và truy cập bootstrap method table.
- [MemberRefEntry — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/constantpool/MemberRefEntry.html) — owner, member name và descriptor.
- [InvokeInstruction — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/instruction/InvokeInstruction.html) — tham chiếu method trong bytecode.
- [FieldInstruction — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/instruction/FieldInstruction.html) — tham chiếu field trong bytecode.
- [InvokeDynamicInstruction — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/instruction/InvokeDynamicInstruction.html) — call site động và bootstrap metadata.
- [SignatureAttribute — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/attribute/SignatureAttribute.html) — generic signature của class, field, method và record component.
- [JVM Specification, Chapter 4: The `class` File Format](https://docs.oracle.com/javase/specs/jvms/se27/html/jvms-4.html) — cấu trúc class file, descriptor, constant pool và attribute.

Khi cần đọc tên, chữ ký và tham chiếu dependency trên JDK hiện đại, hãy bắt đầu bằng `ClassModel` và các model thành viên; dùng descriptor cho kiểu JVM, `Signature` attribute cho generic metadata, constant pool cho tham chiếu tượng trưng và instruction traversal để xác định nơi bytecode gọi hoặc truy cập thành viên. Cách phân lớp này giúp báo cáo chính xác hơn và tránh kết luận rằng một entry trong constant pool chắc chắn là dependency đã được thực thi.
