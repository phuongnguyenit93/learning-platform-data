# Quan hệ giữa class file, constant pool, descriptor và instruction

Một file `.class` là dạng biểu diễn nhị phân mà Java Virtual Machine (JVM) đọc để nạp, liên kết, kiểm tra và thực thi một class, interface hoặc module. Bên trong file, bốn thành phần có quan hệ chặt chẽ: **class file** chứa cấu trúc tổng thể; **constant pool** lưu các hằng số và tham chiếu tượng trưng; **descriptor** mô tả kiểu của field và method; **instruction** là các lệnh bytecode dùng những tham chiếu đó để thao tác trên operand stack, local variables và đối tượng.

Bài này dùng JVM Specification Java SE 27 và API hiện hành của JDK 27. JDK 27 là bản GA mới nhất tại thời điểm biên soạn; class file do JDK 27 tạo có major version **71**. JDK 28 vẫn ở giai đoạn Early Access, vì vậy không dùng nó làm mốc tương thích phát hành. Class-File API trong `java.lang.classfile` đã ổn định từ JDK 24 theo JEP 484; không cần bật preview khi đọc class file bằng API này.

## 1. Class file là cấu trúc nhị phân có định dạng

Một file `.class` không phải là bản sao văn bản của mã Java. Nó là một luồng byte theo cấu trúc do JVM Specification quy định. Các giá trị nhiều byte được lưu theo thứ tự **big-endian**: byte có trọng số cao đứng trước.

Các kiểu số trong đặc tả thường gặp:

- `u1`: số nguyên không dấu 1 byte.
- `u2`: số nguyên không dấu 2 byte.
- `u4`: số nguyên không dấu 4 byte.

Cấu trúc tổng quát của một class file:

~~~text
ClassFile {
    u4             magic;
    u2             minor_version;
    u2             major_version;
    u2             constant_pool_count;
    cp_info        constant_pool[constant_pool_count - 1];
    u2             access_flags;
    u2             this_class;
    u2             super_class;
    u2             interfaces_count;
    u2             interfaces[interfaces_count];
    u2             fields_count;
    field_info     fields[fields_count];
    u2             methods_count;
    method_info    methods[methods_count];
    u2             attributes_count;
    attribute_info attributes[attributes_count];
}
~~~

| Thành phần | Vai trò |
|---|---|
| `magic` | Dấu nhận diện định dạng, luôn là `0xCAFEBABE` |
| `minor_version`, `major_version` | Phiên bản định dạng class file |
| `constant_pool` | Bảng hằng số, tên kiểu, tên member, descriptor và tham chiếu tượng trưng |
| `access_flags` | Cờ mô tả quyền truy cập và đặc tính của class/interface |
| `this_class`, `super_class` | Chỉ mục constant pool mô tả lớp hiện tại và lớp cha |
| `interfaces` | Các interface trực tiếp mà lớp triển khai |
| `fields` | Mô tả field được khai báo trong lớp |
| `methods` | Mô tả method được khai báo trong lớp |
| `attributes` | Metadata bổ sung của class, field, method hoặc code |

Bốn byte đầu tiên luôn là magic number `CAFEBABE`. JVM dùng cặp major/minor version để xác định định dạng class file và các quy tắc tương ứng. Phiên bản major thường tăng theo từng Java release:

| Java release | Class file major version |
|---|---:|
| Java 21 | 65 |
| Java 22 | 66 |
| Java 23 | 67 |
| Java 24 | 68 |
| Java 25 | 69 |
| Java 26 | 70 |
| Java 27 | 71 |

Với class file từ major version 56 trở lên, minor version thường là `0`. Giá trị `65535` biểu thị class file phụ thuộc vào preview feature của đúng Java release tương ứng. Class file preview cần chạy trên JVM của release đó với preview được bật; class file preview của một release cũ không trở thành class file hợp lệ cho release mới hơn chỉ bằng cách bật preview.

### Sơ đồ quan hệ tổng thể

~~~mermaid
flowchart TD
    A["Class file"] --> B["Class metadata"]
    A --> C["Constant pool"]
    A --> D["Field_info và method_info"]
    D --> E["Descriptor"]
    D --> F["Attributes"]
    F --> G["Code attribute"]
    G --> H["Instruction bytecode"]
    H --> C
    C --> I["Tên class / field / method / hằng số"]
    E --> C
    H --> J["Operand stack và local variables"]
~~~

Sơ đồ cho thấy instruction không chứa toàn bộ tên field, method hoặc kiểu dữ liệu dưới dạng chuỗi lặp lại. Instruction thường tham chiếu đến constant pool; các entry trong constant pool kết nối tên và descriptor với class hoặc member tương ứng.

## 2. Constant pool: nơi lưu thông tin được tham chiếu

Constant pool là bảng các entry được đánh số từ **1** đến `constant_pool_count - 1`. Chỉ mục `0` không hợp lệ. Mỗi entry bắt đầu bằng một byte `tag` để cho biết loại thông tin được lưu; phần còn lại phụ thuộc vào tag.

JVM instruction dùng các tham chiếu tượng trưng trong constant pool thay vì phụ thuộc vào bố cục bộ nhớ runtime của class, object hay array.

### Các loại entry thường gặp

JVM Specification hiện hành định nghĩa 17 loại constant pool entry:

| Loại entry | Nội dung |
|---|---|
| `CONSTANT_Utf8` | Chuỗi tên, descriptor, tên attribute và các chuỗi metadata |
| `CONSTANT_Integer`, `CONSTANT_Float` | Hằng số số nguyên và số thực 32-bit |
| `CONSTANT_Long`, `CONSTANT_Double` | Hằng số số nguyên và số thực 64-bit |
| `CONSTANT_Class` | Tên class/interface hoặc descriptor của array type |
| `CONSTANT_String` | Hằng số chuỗi |
| `CONSTANT_Fieldref` | Tham chiếu tượng trưng tới field |
| `CONSTANT_Methodref` | Tham chiếu tượng trưng tới method của class |
| `CONSTANT_InterfaceMethodref` | Tham chiếu tượng trưng tới method của interface |
| `CONSTANT_NameAndType` | Cặp tên member và descriptor |
| `CONSTANT_MethodHandle` | Method handle |
| `CONSTANT_MethodType` | Method descriptor dùng cho method handle và dynamic invocation |
| `CONSTANT_Dynamic` | Hằng số được tính động qua bootstrap method |
| `CONSTANT_InvokeDynamic` | Call site được liên kết động qua bootstrap method |
| `CONSTANT_Module` | Tên module |
| `CONSTANT_Package` | Tên package |

Các entry thường tham chiếu đến entry khác. Ví dụ:

- `CONSTANT_Class` tham chiếu tới `CONSTANT_Utf8` chứa internal name của class.
- `CONSTANT_Fieldref` chứa `class_index` và `name_and_type_index`.
- `CONSTANT_Methodref` cũng chứa class và name-and-type, nhưng descriptor phải là method descriptor.
- `CONSTANT_NameAndType` kết nối tên member với descriptor của nó.

### Ví dụ: một tham chiếu field

Giả sử class có field:

~~~java
private int value;
~~~

Một phần constant pool có thể biểu diễn liên kết tượng trưng như sau:

~~~text
CONSTANT_Fieldref
    class_index
        -> CONSTANT_Class
            -> "demo/Meter"
    name_and_type_index
        -> CONSTANT_NameAndType
            name       -> "value"
            descriptor -> "I"
~~~

`CONSTANT_Fieldref` không chứa địa chỉ bộ nhớ của field. Nó mô tả field nào được tham chiếu bằng class sở hữu, tên và descriptor. JVM sẽ giải quyết tham chiếu này trong quá trình linking/resolution khi cần.

### Hai lưu ý khi đọc constant pool

**Chỉ mục của long và double chiếm hai slot.** Một entry `CONSTANT_Long` hoặc `CONSTANT_Double` chiếm hai vị trí trong chỉ mục constant pool; vị trí kế tiếp không thể được dùng như một entry độc lập. Vì thế, không giả định mọi chỉ mục đều liên tiếp ứng với một entry có thể đọc.

**CONSTANT_Utf8 dùng Modified UTF-8.** Chuỗi trong constant pool dùng biến thể Modified UTF-8 theo JVM Specification, không phải lúc nào cũng có thể diễn giải trực tiếp bằng bộ giải mã UTF-8 thông thường. Không tự phân tích byte của entry này bằng giả định UTF-8 chuẩn.

## 3. Descriptor: cách class file mô tả kiểu dữ liệu

Descriptor là chuỗi mô tả kiểu của một field hoặc method. Descriptor được lưu dưới dạng chuỗi trong constant pool, thường qua `CONSTANT_Utf8`.

Descriptor không phải tên field hoặc tên method. `CONSTANT_NameAndType` lưu tên và descriptor như hai phần riêng biệt.

### Field descriptor

Một field descriptor biểu diễn kiểu của field. Các ký hiệu cơ bản:

| Descriptor | Kiểu Java |
|---|---|
| `B` | `byte` |
| `C` | `char` |
| `D` | `double` |
| `F` | `float` |
| `I` | `int` |
| `J` | `long` |
| `S` | `short` |
| `Z` | `boolean` |
| `Lpkg/Type;` | Kiểu tham chiếu |
| `[T` | Mảng của kiểu có descriptor `T` |

Ví dụ:

| Kiểu khai báo Java | Field descriptor |
|---|---|
| `int` | `I` |
| `long` | `J` |
| `String` | `Ljava/lang/String;` |
| `int[]` | `[I` |
| `String[]` | `[Ljava/lang/String;` |
| `String[][]` | `[[Ljava/lang/String;` |

Tên class trong descriptor dùng internal form: dấu chấm giữa package và class được thay bằng dấu gạch chéo. Ví dụ, `java.lang.String` trở thành `java/lang/String`.

### Method descriptor

Method descriptor có cấu trúc:

~~~text
(ParameterDescriptor*)ReturnDescriptor
~~~

Danh sách descriptor của tham số nằm trong cặp ngoặc tròn. Descriptor trả về nằm ngay sau dấu ngoặc đóng. Nếu method trả về void, phần return descriptor là `V`.

Ví dụ:

| Chữ ký Java | Method descriptor |
|---|---|
| `void run()` | `()V` |
| `int size()` | `()I` |
| `boolean contains(String value)` | `(Ljava/lang/String;)Z` |
| `long add(int a, long b)` | `(IJ)J` |
| `String format(String name, int count)` | `(Ljava/lang/String;I)Ljava/lang/String;` |

Với method instance, tham chiếu `this` được truyền ngầm trong quá trình gọi method và **không xuất hiện trong method descriptor**. Descriptor chỉ mô tả các tham số được khai báo và kiểu trả về.

Ví dụ, method:

~~~java
public int add(int delta) {
    return value + delta;
}
~~~

có descriptor `(I)I`: nhận một `int` và trả về `int`.

### Descriptor không phải generic Signature

Java generics được xóa kiểu (type erasure) khi biểu diễn method/field trong descriptor. Metadata generic có thể được lưu riêng trong `Signature` attribute.

Ví dụ:

~~~java
private List<String> names;
~~~

Descriptor của field là:

~~~text
Ljava/util/List;
~~~

Generic signature có thể biểu diễn thêm tham số kiểu:

~~~text
Ljava/util/List<Ljava/lang/String;>;
~~~

Vì vậy, khi đọc descriptor, không kết luận được đầy đủ tham số generic từ chuỗi descriptor. Hãy kiểm tra `Signature` attribute nếu cần thông tin generic được lưu trong class file.

## 4. Instruction: bytecode sử dụng constant pool và descriptor

Instruction là lệnh của JVM được lưu trong `code[]` bên trong `Code` attribute của method. Mỗi instruction có opcode và có thể có operand.

Một số nhóm instruction:

| Nhóm | Ví dụ | Vai trò |
|---|---|---|
| Load/store | `aload`, `iload`, `astore`, `istore` | Đọc/ghi local variable |
| Constant | `iconst_1`, `bipush`, `ldc` | Đưa hằng số lên operand stack |
| Field access | `getfield`, `putfield`, `getstatic`, `putstatic` | Đọc/ghi field |
| Invocation | `invokevirtual`, `invokespecial`, `invokestatic`, `invokeinterface`, `invokedynamic` | Gọi method hoặc call site |
| Arithmetic | `iadd`, `isub`, `imul`, `idiv` | Tính toán số học |
| Branch | `ifeq`, `if_icmpge`, `goto`, `tableswitch` | Điều khiển luồng thực thi |
| Return | `ireturn`, `areturn`, `return` | Trả kết quả hoặc kết thúc method |

Instruction có thể tham chiếu constant pool theo nhiều cách:

- `ldc` có thể tải hằng số từ constant pool.
- `getfield` và `putfield` dùng tham chiếu field, thường là `CONSTANT_Fieldref`.
- `invokevirtual`, `invokestatic` và `invokespecial` dùng tham chiếu method.
- `invokeinterface` dùng tham chiếu method của interface.
- `invokedynamic` dùng `CONSTANT_InvokeDynamic` để mô tả call site liên kết động.

Các lệnh branch thường dùng offset tương đối để xác định instruction đích. Một số instruction có operand là local variable index hoặc giá trị immediate. Vì vậy, bytecode là chuỗi lệnh có cấu trúc và offset theo byte, không phải danh sách câu lệnh Java.

### Instruction thao tác trên operand stack

Mỗi lần method được gọi, JVM tạo frame có local variable array và operand stack. Instruction lấy toán hạng từ stack, thực hiện thao tác rồi đẩy kết quả trở lại stack.

Ví dụ, đoạn:

~~~java
int result = left + right;
~~~

có thể được biên dịch thành chuỗi lệnh có dạng:

~~~text
iload_1
iload_2
iadd
istore_3
~~~

Ý nghĩa:

1. `iload_1` đưa local variable ở slot 1 lên operand stack.
2. `iload_2` đưa local variable ở slot 2 lên operand stack.
3. `iadd` lấy hai giá trị int trên stack, cộng chúng và đẩy kết quả trở lại.
4. `istore_3` lấy kết quả trên stack và lưu vào local slot 3.

Chỉ số slot thực tế phụ thuộc vào method, tham số, biến cục bộ và cách compiler bố trí local variables. `long` và `double` chiếm hai slot trong local variable array.

## 5. Ví dụ xuyên suốt: từ Java source tới class file

Tạo một lớp đơn giản để thấy quan hệ giữa field descriptor, method descriptor, constant pool reference và bytecode.

~~~java
package demo;

public final class Meter {
    private int value;

    public Meter(int value) {
        this.value = value;
    }

    public int add(int delta) {
        value += delta;
        return value;
    }
}
~~~

Biên dịch bằng JDK 27:

~~~shell
javac --release 27 -d out src/demo/Meter.java
~~~

Dùng `javap` để xem cấu trúc và bytecode:

~~~shell
javap -classpath out -p -s -c -v demo.Meter
~~~

Các tùy chọn:

- `-p`: hiển thị cả member không public.
- `-s`: hiển thị descriptor của field và method.
- `-c`: hiển thị instruction bytecode.
- `-v`: hiển thị thông tin chi tiết, gồm constant pool và attributes.

Một phần disassembly của constructor có thể có dạng:

~~~text
public demo.Meter(int);
  descriptor: (I)V
  Code:
     0: aload_0
     1: invokespecial #1
     4: aload_0
     5: iload_1
     6: putfield      #7
     9: return
~~~

Và method `add` có thể có dạng:

~~~text
public int add(int);
  descriptor: (I)I
  Code:
     0: aload_0
     1: dup
     2: getfield      #7
     5: iload_1
     6: iadd
     7: putfield      #7
    10: aload_0
    11: getfield      #7
    14: ireturn
~~~

Các chỉ mục constant pool và offset cụ thể phụ thuộc compiler, phiên bản compiler, debug information và các thành phần được đưa vào class file. Khi đọc output thực tế, hãy dùng các entry được hiển thị trong chính phần `Constant pool` của lệnh `javap` tương ứng.

Có thể diễn giải các liên kết quan trọng như sau:

| Instruction | Constant pool entry | Descriptor liên quan |
|---|---|---|
| `invokespecial` trong constructor | `CONSTANT_Methodref` tới `java/lang/Object.<init>` | `()V` |
| `putfield` | `CONSTANT_Fieldref` tới `demo/Meter.value` | `I` |
| `getfield` | Cùng tham chiếu field `demo/Meter.value` | `I` |
| `iadd` | Không cần constant pool entry | Hai toán hạng int trên stack |
| `ireturn` | Không cần constant pool entry | Method descriptor trả về `I` |

Đọc từng lệnh cùng constant pool sẽ thấy mối quan hệ:

1. Descriptor `(I)I` cho biết method `add` nhận và trả về int.
2. `aload_0` đưa tham chiếu object hiện tại lên stack.
3. `getfield` dùng field reference trong constant pool; descriptor `I` cho JVM biết kiểu giá trị được đọc.
4. `iload_1` lấy tham số `delta` từ local slot.
5. `iadd` tính tổng trên operand stack.
6. `putfield` dùng lại field reference để ghi giá trị int trở lại object.
7. `ireturn` trả về int theo descriptor của method.

Ví dụ cho thấy descriptor là thông tin kiểu được chia sẻ giữa phần mô tả member và các tham chiếu trong instruction. Constant pool giữ liên kết tượng trưng, còn instruction quyết định thao tác nào được thực hiện trên giá trị đó.

## 6. Code attribute và các metadata liên quan

Bytecode của method nằm trong `Code` attribute thuộc `method_info`. Một Code attribute chứa:

| Thành phần | Ý nghĩa |
|---|---|
| `max_stack` | Độ sâu tối đa của operand stack trong method |
| `max_locals` | Số slot local variable được cấp cho method |
| `code_length`, `code[]` | Độ dài và chuỗi bytecode instruction |
| `exception_table` | Vùng try/catch và vị trí handler |
| `attributes` | Metadata bổ sung của code |

Method `abstract` hoặc `native` không có Code attribute. Method thông thường có phần thân bytecode phải có đúng một Code attribute.

Các attribute khác cũng cung cấp thông tin cần thiết khi phân tích class file:

- `StackMapTable`: các stack map frame dùng trong bytecode verification.
- `LineNumberTable`: ánh xạ bytecode offset tới số dòng source khi debug.
- `LocalVariableTable`: tên và phạm vi local variable nếu compiler ghi debug information.
- `Signature`: thông tin generic signature.
- `Exceptions`: checked exception được khai báo trong method.
- `RuntimeVisibleAnnotations` và `RuntimeInvisibleAnnotations`: annotation được lưu trong class file.
- `BootstrapMethods`: bootstrap method được dùng bởi `CONSTANT_Dynamic` và `CONSTANT_InvokeDynamic`.
- `Record`, `PermittedSubclasses` và `Module`: metadata cho record, sealed class và module.

Không phải mọi metadata đều bắt buộc có trong mọi class file. Ví dụ, tên local variable thường chỉ có khi compiler được cấu hình ghi debug information; không nên giả định tên biến source luôn xuất hiện trong bytecode.

## 7. invokedynamic và các tham chiếu động hiện đại

Constant pool không chỉ chứa tên class, field, method và hằng số tĩnh. Định dạng hiện hành còn có:

- `CONSTANT_MethodHandle` và `CONSTANT_MethodType` để mô tả method handle và method type.
- `CONSTANT_Dynamic` để biểu diễn một hằng số được tính thông qua bootstrap method.
- `CONSTANT_InvokeDynamic` để biểu diễn một call site được liên kết động.

`invokedynamic` cho phép JVM liên kết một call site thông qua bootstrap method được mô tả trong `BootstrapMethods` attribute. Cơ chế này được dùng trong các tính năng ngôn ngữ và compiler hiện đại, ví dụ lambda expression và string concatenation.

Điều cần nhớ khi đọc bytecode: một biểu thức Java nhìn giống lời gọi method thông thường có thể được biên dịch thành `invokedynamic`. Không phải mọi hành vi đều được biểu diễn bằng `invokevirtual` hoặc `invokestatic`.

Không nên suy luận ngữ nghĩa source code chỉ từ tên opcode. Hãy lần theo entry trong constant pool, descriptor, bootstrap method và các argument được liên kết.

## 8. Đọc class file bằng Class-File API hiện hành

Từ JDK 24, `java.lang.classfile` là API chuẩn để parse, đọc model, biến đổi và tạo class file. API này từng là preview trong JDK 22 và JDK 23, sau đó được hoàn thiện theo JEP 484 trong JDK 24. Trên JDK 27, có thể sử dụng trực tiếp mà không bật preview.

Ví dụ đọc class file bằng `ClassFile.parse(Path)`:

~~~java
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.lang.classfile.MethodModel;
import java.nio.file.Path;

public class ReadMeterClass {

    public static void main(String[] args) throws Exception {
        ClassFile classFile = ClassFile.of();
        ClassModel model =
                classFile.parse(Path.of("out/demo/Meter.class"));

        System.out.println("Class: "
                + model.thisClass().asInternalName());

        System.out.printf("Class version: %d.%d%n",
                model.majorVersion(),
                model.minorVersion());

        System.out.println("Fields:");
        model.fields().forEach(field ->
                System.out.printf("  %s : %s%n",
                        field.fieldName().stringValue(),
                        field.fieldType().stringValue())
        );

        System.out.println("Methods:");
        for (MethodModel method : model.methods()) {
            System.out.printf("  %s %s%n",
                    method.methodName().stringValue(),
                    method.methodType().stringValue());

            method.code().ifPresent(code ->
                    code.forEach(element ->
                            System.out.println("    " + element)
                    )
            );
        }

        System.out.println("Constant pool:");
        model.constantPool().forEach(entry ->
                System.out.printf("  #%d tag=%d %s%n",
                        entry.index(),
                        entry.tag(),
                        entry)
        );
    }
}
~~~

API mô hình hóa các phần của class file:

| API model | Thành phần class file |
|---|---|
| `ClassModel` | Toàn bộ class file |
| `FieldModel` | Một field |
| `MethodModel` | Một method |
| `CodeModel` | Code attribute của method |
| `Instruction` | Một bytecode instruction |
| `ConstantPool` | Các entry trong constant pool |
| `ClassEntry`, `FieldRefEntry`, `MethodRefEntry` | Các tham chiếu tượng trưng trong constant pool |

`ClassModel` là mô hình bất biến của class file. `MethodModel.code()` trả về `Optional<CodeModel>` vì method abstract hoặc native không có code body. `CodeModel` cho phép duyệt các `CodeElement` theo đúng thứ tự trong code model. Constant pool được đọc theo nhu cầu; accessor có thể phát hiện dữ liệu sai khi entry được truy cập lần đầu.

Ví dụ duyệt constant pool ở trên dùng iterator do API cung cấp. Cách này tự bỏ qua slot không sử dụng, chẳng hạn slot thứ hai của `long` hoặc `double`, tránh việc coi mọi chỉ mục số là một entry độc lập.

### Khi nào dùng javap và khi nào dùng Class-File API?

| Nhu cầu | Công cụ phù hợp |
|---|---|
| Kiểm tra nhanh descriptor, constant pool, attributes và bytecode | `javap -v -c -s` |
| Viết công cụ phân tích nhiều class file | `ClassFile.parse` và `ClassModel` |
| Tìm method theo tên/flags và đọc descriptor | `ClassModel.methods()`, `MethodModel` |
| Duyệt instruction theo chương trình | `MethodModel.code()` và `CodeModel` |
| Đọc tham chiếu field/method hoặc bootstrap metadata | `ConstantPool` và các entry trong `java.lang.classfile.constantpool` |
| Kiểm tra bytecode trước khi xử lý tiếp | `ClassFile.verify(...)` |

Nếu chỉ cần đọc thông tin để debug, `javap` thường nhanh và dễ sử dụng. Khi cần xây dựng analyzer, transformer hoặc công cụ kiểm tra class file, Class-File API giúp tránh tự viết parser nhị phân và tự quản lý cấu trúc constant pool.

## 9. Phân biệt format checking, verification và resolution

Một class file hợp lệ về mặt byte không đồng nghĩa mọi tham chiếu trong đó đều có thể được sử dụng thành công khi chạy.

| Giai đoạn | Kiểm tra điều gì? | Ví dụ lỗi |
|---|---|---|
| Format checking | Magic, version, cấu trúc bảng, index constant pool, độ dài attribute và descriptor đúng định dạng | Index trỏ ra ngoài constant pool, file bị cắt cụt, descriptor sai cú pháp |
| Bytecode verification | Cấu trúc instruction, kiểu trên operand stack, local variable, branch target và stack map | Stack không tương thích tại điểm hợp nhất, instruction dùng sai kiểu |
| Resolution/linking | Giải quyết symbolic reference thành class, field hoặc method thực tế, đồng thời áp dụng các quy tắc truy cập | Không tìm thấy method được tham chiếu hoặc truy cập member không hợp lệ |
| Execution | Thực thi instruction trong runtime context | Exception do logic chương trình, lỗi dữ liệu hoặc lỗi từ dịch vụ được gọi |

Format checking chỉ bảo đảm các tham chiếu và descriptor có hình dạng hợp lệ. Nó không xác nhận field hoặc method được nhắc tới thực sự tồn tại trong class được chỉ định. Các kiểm tra sâu hơn được thực hiện trong verification và resolution.

`StackMapTable` hỗ trợ bytecode verifier bằng cách mô tả trạng thái kiểu của local variables và operand stack tại các offset tương ứng. Nó không phải bản sao của source code hay danh sách instruction; đây là metadata phục vụ xác minh tính an toàn của bytecode.

## 10. Các lỗi thường gặp khi đọc class file

- **Nhầm constant pool index với vị trí byte trong file:** index là chỉ mục logic của bảng; không thể lấy index làm byte offset trực tiếp vì entry có độ dài khác nhau.
- **Cho rằng constant pool bắt đầu từ index 0:** index 0 không hợp lệ; các entry bắt đầu từ 1.
- **Bỏ qua slot của long và double:** hai loại entry này chiếm hai slot, slot tiếp theo không sử dụng.
- **Nhầm descriptor với generic signature:** descriptor phản ánh kiểu sau type erasure; generic metadata có thể nằm trong Signature attribute.
- **Cho rằng method descriptor chứa this:** receiver của instance method được truyền ngầm, không nằm trong descriptor.
- **Nhầm tên class nội bộ với tên Java source:** class name trong constant pool dùng dấu `/`, ví dụ `java/lang/String`.
- **Cho rằng mọi tên biến source đều nằm trong class file:** LocalVariableTable là debug attribute, có thể không được sinh.
- **Cho rằng mọi lời gọi method đều là invokevirtual:** constructor, static method, interface method và dynamic call site có instruction riêng.
- **Cho rằng format checking đã xác nhận member tồn tại:** format checking chỉ kiểm tra cấu trúc và tính hợp lệ của symbolic reference; resolution thực hiện bước liên kết sâu hơn.
- **Tự parse bytecode bằng cách giả định instruction có cùng độ dài:** instruction có operand dài khác nhau; một số lệnh switch còn có padding phụ thuộc offset.

## 11. Quy trình đọc một class file

Có thể áp dụng trình tự sau khi phân tích class file lạ hoặc điều tra lỗi tương thích:

1. Xác định nguồn file và runtime target; kiểm tra major/minor version.
2. Dùng `javap -v -c -s -p` để xem cấu trúc class, constant pool, descriptor và instruction.
3. Xác định class name, superclass, interfaces, access flags, fields và methods.
4. Với mỗi field/method, đọc `name_index` và descriptor tương ứng.
5. Với instruction có operand constant pool, lần theo entry để biết class, member, tên và descriptor.
6. Đọc Code attribute, exception table, StackMapTable và debug attributes khi cần.
7. Phân biệt lỗi định dạng, lỗi verification và lỗi resolution trước khi kết luận nguyên nhân.
8. Nếu cần tự động hóa, dùng Class-File API đã ổn định từ JDK 24 thay vì dựa vào API preview của JDK 22/23.

## 12. Checklist khi review

- [ ] Xác định đúng major/minor version và runtime có hỗ trợ định dạng đó.
- [ ] Hiểu magic number, cấu trúc ClassFile và vị trí của constant pool.
- [ ] Đọc constant pool theo tag và lần theo các entry tham chiếu lẫn nhau.
- [ ] Nhận diện đúng field descriptor và method descriptor.
- [ ] Phân biệt descriptor với generic Signature attribute.
- [ ] Theo dõi instruction operand về constant pool, local slot hoặc branch offset.
- [ ] Hiểu Code attribute, operand stack, local variables và StackMapTable.
- [ ] Phân biệt format checking, verification và resolution.
- [ ] Dùng javap cho việc kiểm tra thủ công và Class-File API ổn định cho công cụ đọc tự động.
- [ ] Không dựa vào API preview JDK 22/23 cho mã mới.

## Tài liệu tham khảo

- [Java Virtual Machine Specification — Java SE 27, Chapter 4: The class File Format](https://docs.oracle.com/en/java/javase/27/docs/specs/jvms/jvms-4.html)
- [Java Virtual Machine Specification — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/specs/jvms/index.html)
- [ClassFile — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassFile.html)
- [ClassModel — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassModel.html)
- [MethodModel — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/MethodModel.html)
- [CodeModel — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/CodeModel.html)
- [ConstantPool — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/constantpool/ConstantPool.html)
- [JEP 457 — Class-File API (Preview)](https://openjdk.org/jeps/457)
- [JEP 466 — Class-File API (Second Preview)](https://openjdk.org/jeps/466)
- [JEP 484 — Class-File API](https://openjdk.org/jeps/484)

