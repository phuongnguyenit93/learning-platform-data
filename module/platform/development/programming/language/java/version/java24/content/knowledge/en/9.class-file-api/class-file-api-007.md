# Làm việc với constant pool, descriptor và symbolic reference bằng Class-File API

## 1. Mục tiêu và phạm vi phiên bản

Khi biên dịch Java, chương trình không chỉ được chuyển thành các lệnh bytecode. Tệp `.class` còn lưu **constant pool**: bảng các hằng số và tham chiếu có cấu trúc đến lớp, field, method cùng những thông tin cần thiết để JVM liên kết chúng khi thực thi. Hiểu bảng này giúp đọc, phân tích và tạo classfile đúng cách, nhất là khi xây dựng công cụ kiểm tra phụ thuộc, instrument bytecode hoặc chuyển đổi lớp.

Bài học thuộc chương **Class-File API** của học phần `JAVA_VERSION_JAVA24`. Phạm vi tập trung vào ba khái niệm:

1. **Constant pool:** các mục `PoolEntry`, chỉ số, loại mục và cách chúng tham chiếu lẫn nhau.
2. **Descriptor:** chuỗi mô tả kiểu theo cú pháp JVM và biểu diễn có kiểu bằng `ClassDesc`, `MethodTypeDesc`.
3. **Symbolic reference:** bộ thông tin *owner + tên + descriptor* để chỉ đến một field hoặc method mà không cần tải lớp chứa chúng.

**Trạng thái hiện hành:** Class-File API được **chuẩn hóa trong Java 24 theo JEP 484**, nằm trong `java.lang.classfile` cùng các package `java.lang.classfile.constantpool`, `.attribute` và `.instruction`. API này tiếp tục được hỗ trợ trong JDK 25–26, nên các nguyên tắc và ví dụ tiêu chuẩn dưới đây vẫn còn áp dụng. **Không cần `--enable-preview`** khi sử dụng API chính thức trên JDK 24 trở lên. Không nhầm nó với các phiên bản preview ở JDK 22–23.

> **Lựa chọn JDK:** Java 24 không phải bản LTS. Khi cần tái hiện đúng API của bản phát hành này, dùng JDK 24; khi xây dựng ứng dụng mới, chọn bản JDK được bảo trì phù hợp như JDK 25 LTS. Tính năng được chuẩn hóa không có nghĩa rằng các chi tiết implementation hoặc thứ tự constant pool sẽ giống hệt nhau giữa các trình biên dịch và phiên bản JDK.

Trong hệ sinh thái Java hiện đại, API này có giá trị cho công cụ phân tích classfile được sinh từ mã dùng Stream Gatherers, virtual threads, AOT hoặc các API mật mã mới; **việc nhìn thấy một symbolic reference không tự xác nhận tính tương thích lúc chạy**. Cần kết hợp kiểm thử trên JDK đích.

## 2. Mô hình constant pool trong tệp `.class`

### 2.1. Constant pool chứa những gì?

Trong định dạng classfile của JVM, `constant_pool_count` quy định cận trên của bảng hằng số; **chỉ số hợp lệ bắt đầu từ 1**, không phải từ 0. Mỗi entry có một **tag** xác định loại dữ liệu.

Các loại đáng quan tâm khi phân tích tham chiếu:

| Loại mục trong JVM | Interface Class-File API | Ý nghĩa |
| --- | --- | --- |
| `CONSTANT_Utf8` | `Utf8Entry` | Tên, mô tả kiểu và chuỗi dữ liệu ở dạng *Modified UTF-8* |
| `CONSTANT_Class` | `ClassEntry` | Kiểu tham chiếu (class, interface hoặc array), thường gián tiếp trỏ tới `Utf8Entry` |
| `CONSTANT_NameAndType` | `NameAndTypeEntry` | Cặp **tên thành viên + chuỗi descriptor**, chưa có owner |
| `CONSTANT_Fieldref` | `FieldRefEntry` | Tham chiếu có owner tới field |
| `CONSTANT_Methodref` | `MethodRefEntry` | Tham chiếu có owner tới method của class |
| `CONSTANT_InterfaceMethodref` | `InterfaceMethodRefEntry` | Tham chiếu có owner tới method của interface |
| `CONSTANT_MethodType` | `MethodTypeEntry` | Descriptor của method, không gắn với một method cụ thể |
| `CONSTANT_MethodHandle` | `MethodHandleEntry` | Tham chiếu kiểu method handle có `reference kind` |
| `CONSTANT_String` | `StringEntry` | Hằng chuỗi được tham chiếu qua một entry UTF-8 |
| `CONSTANT_Dynamic`, `CONSTANT_InvokeDynamic` | `ConstantDynamicEntry`, `InvokeDynamicEntry` | Liên hệ bootstrap method, không tương đương tham chiếu method thông thường |

Ví dụ minh họa cấu trúc các mục mà một lời gọi constructor có thể sử dụng:

```text
#1  Utf8        java/lang/Object
#2  Class       #1
#3  Utf8        <init>
#4  Utf8        ()V
#5  NameAndType #3:#4
#6  Methodref   #2:#5

Methodref #6
  ├── owner        → Class #2 → java/lang/Object
  └── nameAndType  → #5
       ├── name    → <init>
       └── type    → ()V
```

Đây là **ví dụ cấu trúc**, không phải cam kết rằng `javac` sẽ gán các chỉ số chính xác như trên. Chỉ số và thứ tự mục trong constant pool phụ thuộc classfile cụ thể.

### 2.2. Chỉ số, tag và width

Các API được chuẩn hóa:

- `ClassModel.constantPool()` trả về một `ConstantPool`.
- `ConstantPool.size()` trả về **cận trên độc quyền** của chỉ số, không phải số phần tử thực tế.
- `ConstantPool.entryByIndex(i)` truy cập mục theo chỉ số; `entryByIndex(i, Class<T>)` kiểm tra loại kỳ vọng.
- `PoolEntry.index()` cho biết chỉ số, `tag()` cho biết loại mục và `width()` cho biết số slot bị chiếm.
- `ConstantPool` triển khai `Iterable<PoolEntry>` nên có thể duyệt trực tiếp bằng `for-each`.

Đặc biệt, `LongEntry` và `DoubleEntry` **chiếm hai slot**. Slot ngay sau chúng **không được dùng**; gọi `entryByIndex` vào slot trống này có thể gây `ConstantPoolException`. Vì vậy, khi chỉ cần liệt kê các mục có thật, **ưu tiên vòng lặp `for (PoolEntry entry : pool)`** thay vì tự giả định mọi số trong khoảng từ 1 đến `size()-1` đều hợp lệ.

Ngoài constant pool, classfile còn có bảng **bootstrap methods** cho các cơ chế như `invokedynamic` và *dynamic constants*. API đọc bảng này bằng `bootstrapMethodCount()` và `bootstrapMethodEntry(i)`. Không nên quy mọi trường hợp `invokedynamic` về một `MethodRefEntry` thông thường.

## 3. Descriptor: ngôn ngữ kiểu ở mức JVM

### 3.1. Phân biệt binary name, internal name và descriptor

Ba biểu diễn sau phục vụ những mục đích khác nhau:

| Khái niệm | Ví dụ cho `java.lang.String` | Dùng ở đâu |
| --- | --- | --- |
| **Binary name** | `java.lang.String` | Tên class thường gặp trong Java, reflection |
| **Internal name** | `java/lang/String` | Tên trong `CONSTANT_Class` cho một class/interface |
| **Field descriptor** | `Ljava/lang/String;` | Biểu diễn kiểu ở trường, tham số và kết quả phương thức |

Với **array class**, `ClassEntry` có thể giữ ngay một *array descriptor* như `[I` hoặc `[Ljava/lang/String;` thay vì một internal name của class thông thường.

### 3.2. Ký hiệu descriptor thường gặp

| Java type | Descriptor | Giải thích |
| --- | --- | --- |
| `boolean` | `Z` | Boolean |
| `byte` | `B` | Byte |
| `char` | `C` | Character |
| `short` | `S` | Short |
| `int` | `I` | Integer |
| `long` | `J` | Long |
| `float` | `F` | Float |
| `double` | `D` | Double |
| `void` | `V` | **Chỉ hợp lệ cho kiểu trả về của method** |
| `java.lang.String` | `Ljava/lang/String;` | `L` + internal name + `;` |
| `int[]` | `[I` | Một chiều |
| `java.lang.String[][]` | `[[Ljava/lang/String;` | Hai chiều |

**Method descriptor** có hình thức:

```text
(<descriptor-tham-so-1><descriptor-tham-so-2>...)<descriptor-ket-qua>
```

Ví dụ:

```text
()V
    → không nhận tham số; trả về void

(I)Ljava/lang/String;
    → nhận int; trả về String

([ILjava/lang/String;)Z
    → nhận int[] và String; trả về boolean
```

**Không nhầm descriptor với generic signature.** Ví dụ `List<String>` thường có field descriptor `Ljava/util/List;`; thông tin kiểu tổng quát như tham số `String` có thể nằm trong thuộc tính `Signature` riêng. Descriptor theo JVM mô tả **erased type** cần thiết để liên kết field/method; nó không biểu diễn đầy đủ generic types của mã nguồn.

### 3.3. Dùng `ClassDesc` và `MethodTypeDesc` thay vì tự ghép chuỗi

Các kiểu **nominal descriptor** trong `java.lang.constant` đã là API ổn định từ trước Java 24. Chúng biểu diễn tên/kiểu ở mức biểu tượng và giúp tránh nhiều lỗi định dạng chuỗi.

```java
import java.lang.constant.ClassDesc;
import java.lang.constant.MethodTypeDesc;

public class DescribeTypes {
    public static void main(String[] args) {
        ClassDesc stringType = ClassDesc.of("java.lang.String");
        ClassDesc intArray = ClassDesc.ofDescriptor("[I");
        MethodTypeDesc methodType = MethodTypeDesc.ofDescriptor(
            "([ILjava/lang/String;)Z"
        );

        System.out.println(stringType.descriptorString());
        System.out.println(intArray.descriptorString());
        System.out.println(methodType.descriptorString());
        System.out.println(methodType.parameterCount());
    }
}
```

Kết quả:

```text
Ljava/lang/String;
[I
([ILjava/lang/String;)Z
2
```

`ClassDesc.of("java.lang.String")` nhận **binary name**, trong khi `ClassDesc.ofDescriptor(...)` và `MethodTypeDesc.ofDescriptor(...)` nhận **descriptor theo JVM**. Dùng nhầm `java.lang.String` và `Ljava/lang/String;` ở các API đó là một nguồn lỗi phổ biến.

**Giới hạn quan trọng:** tạo `ClassDesc` hoặc `MethodTypeDesc` **không tải class và không kiểm tra lớp thực sự có mặt trên classpath**. Chúng là mô tả biểu tượng; kiểm chứng sự tồn tại và khả năng liên kết thuộc giai đoạn riêng.

## 4. Symbolic reference: owner + name + type

### 4.1. Tham chiếu đến field và method

Một `MemberRefEntry` chứa hai thành phần liên kết:

```text
MemberRefEntry
  ├── owner()       → ClassEntry
  └── nameAndType() → NameAndTypeEntry
        ├── name()  → Utf8Entry
        └── type()  → Utf8Entry (descriptor)
```

Trong API, `MemberRefEntry` là interface chung của:

- `FieldRefEntry`: `typeSymbol()` trả về `ClassDesc`.
- `MethodRefEntry`: `typeSymbol()` trả về `MethodTypeDesc`.
- `InterfaceMethodRefEntry`: cũng dùng `MethodTypeDesc` để mô tả method.

Hai hàm tiện ích của `MemberRefEntry`, `name()` và `type()`, trả về `Utf8Entry`. Khi muốn chuỗi, gọi `stringValue()`; khi muốn biểu diễn kiểu phù hợp, dùng `typeSymbol()` trên interface chuyên biệt.

Ví dụ về lời gọi `System.out.println("Hi")`:

```text
FieldRefEntry:
  owner = java/lang/System
  name  = out
  type  = Ljava/io/PrintStream;

MethodRefEntry:
  owner = java/io/PrintStream
  name  = println
  type  = (Ljava/lang/String;)V
```

Một `NameAndTypeEntry` đơn lẻ **chưa nói được thành viên thuộc lớp nào**; owner mới hoàn thiện tham chiếu. Đồng thời, hai method cùng tên nhưng khác tham số là hai signature khác nhau, được phân biệt bởi descriptor. Fieldref và Methodref có các quy tắc phân giải khác nhau theo JVM.

### 4.2. Định nghĩa thành viên và tham chiếu đến thành viên là hai thứ khác nhau

Giả sử một class khai báo `String label;` nhưng cũng gọi `String.length()`:

- `ClassModel.fields()` và `FieldModel.fieldName()/fieldType()` mô tả **field được khai báo trong chính class**.
- `ClassModel.methods()` và `MethodModel.methodName()/methodType()` mô tả **method được khai báo**.
- `FieldRefEntry` hoặc `MethodRefEntry` trong constant pool mô tả **tham chiếu biểu tượng** có thể được bytecode sử dụng.

Một constant-pool reference **không bảo đảm** rằng method/field đích tồn tại, có thể truy cập, hay đã được JVM liên kết thành công. Nó cũng không nhất thiết xuất hiện dưới dạng lời gọi thực tế trong bytecode đang thực thi (một entry có thể không được dùng). Khi thực thi, JVM áp dụng các quy tắc **resolution, access checks và dynamic dispatch** tùy loại chỉ thị.

### 4.3. Tại sao không dùng tên class như khóa định danh duy nhất?

`java/lang/String` chỉ định kiểu, chưa chỉ định method; `println` chỉ định tên, chưa chỉ định kiểu tham số; còn `(Ljava/lang/String;)V` chỉ định method descriptor, chưa chỉ định owner. Khi đối chiếu các tham chiếu giữa nhiều classfile, khóa phân tích hữu ích thường là:

```text
(member-kind, owner-internal-name, member-name, descriptor)
```

Ví dụ `(METHOD, java/io/PrintStream, println, (Ljava/lang/String;)V)`. Ngoài bộ bốn đó, loại opcode và các quy tắc JVM liên quan đến interface, static/instance và dispatch vẫn có thể ảnh hưởng ý nghĩa của thao tác.

## 5. Ví dụ thực hành: đọc constant pool của một tệp `.class`

### 5.1. Tạo lớp mẫu

Tạo tệp `Sample.java`:

```java
public class Sample {
    private final String message;

    public Sample(String message) {
        this.message = message;
    }

    public int length() {
        return message.length();
    }

    public static void main(String[] args) {
        System.out.println(new Sample("JDK 24").length());
    }
}
```

Biên dịch:

```bash
javac Sample.java
```

Mã này tạo ra `Sample.class` để chương trình kế tiếp đọc. Không cần bật preview, không cần Maven/Gradle.

### 5.2. Công cụ liệt kê mục có tham chiếu

Tạo tệp `InspectPool.java`:

```java
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.lang.classfile.FieldModel;
import java.lang.classfile.MethodModel;
import java.lang.classfile.constantpool.ClassEntry;
import java.lang.classfile.constantpool.ConstantPool;
import java.lang.classfile.constantpool.MemberRefEntry;
import java.lang.classfile.constantpool.PoolEntry;
import java.nio.file.Files;
import java.nio.file.Path;

public class InspectPool {
    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException(
                "Cách dùng: java InspectPool.java <duong-dan-class>"
            );
        }

        byte[] bytes = Files.readAllBytes(Path.of(args[0]));
        ClassModel model = ClassFile.of().parse(bytes);
        ConstantPool pool = model.constantPool();

        System.out.println("Class: " + model.thisClass().asInternalName());
        System.out.println("Constant pool size: " + pool.size());

        for (FieldModel field : model.fields()) {
            System.out.printf(
                "Khai báo field: %s : %s%n",
                field.fieldName().stringValue(),
                field.fieldType().stringValue()
            );
        }

        for (MethodModel method : model.methods()) {
            System.out.printf(
                "Khai báo method: %s %s%n",
                method.methodName().stringValue(),
                method.methodType().stringValue()
            );
        }

        for (PoolEntry entry : pool) {
            if (entry instanceof MemberRefEntry ref) {
                System.out.printf(
                    "#%-4d tag=%d  %s.%s : %s%n",
                    entry.index(),
                    entry.tag(),
                    ref.owner().asInternalName(),
                    ref.name().stringValue(),
                    ref.type().stringValue()
                );
            } else if (entry instanceof ClassEntry cls) {
                System.out.printf(
                    "#%-4d class %s%n",
                    cls.index(),
                    cls.asInternalName()
                );
            }
        }
    }
}
```

Chạy với **JDK 24 trở lên**:

```bash
java InspectPool.java Sample.class
```

Bạn sẽ thấy phần khai báo của `Sample` (như field `message : Ljava/lang/String;` và method `length ()I`) cùng các tham chiếu trong constant pool đến `java/lang/Object.<init>()V`, `java/lang/String.length()I`, `java/lang/System.out:Ljava/io/PrintStream;`, v.v.

**Không so khớp toàn bộ output như một “snapshot” cố định**: `javac` có thể sinh các mục khác và sắp xếp khác theo phiên bản, tùy chọn biên dịch hoặc thay đổi mã. Chỉ nên kiểm tra các thuộc tính ngữ nghĩa mong đợi như owner, tên, descriptor và loại entry.

Các chi tiết đáng chú ý trong mã:

- `ClassFile.of().parse(byte[])` xây dựng `ClassModel` mà **không tự load class để thực thi**.
- `model.thisClass().asInternalName()` lấy tên nội bộ từ `ClassEntry`.
- `field.fieldType()` và `method.methodType()` trả về descriptor dưới dạng `Utf8Entry`; có thể dùng `field.fieldTypeSymbol()` và `method.methodTypeSymbol()` nếu muốn biểu diễn có kiểu.
- `for (PoolEntry entry : pool)` tránh truy cập nhầm slot trống sau `LongEntry`/`DoubleEntry`.
- `MemberRefEntry.owner()/name()/type()` cho thông tin trực tiếp để xây công cụ kiểm kê phụ thuộc.

### 5.3. Khi cần xem đúng chỉ thị nào đang dùng reference

Việc một `MethodRefEntry` xuất hiện trong constant pool chưa đủ khẳng định nó được gọi. Để kiểm tra **bytecode thực tế**, dùng `CodeModel` và các instruction models. Thêm phương thức sau vào một chương trình đọc classfile (và gọi nó sau khi đã có `model`):

```java
import java.lang.classfile.ClassModel;
import java.lang.classfile.CodeElement;
import java.lang.classfile.MethodModel;
import java.lang.classfile.instruction.FieldInstruction;
import java.lang.classfile.instruction.InvokeInstruction;

static void showReferencedMembers(ClassModel model) {
    for (MethodModel method : model.methods()) {
        method.code().ifPresent(code -> {
            for (CodeElement element : code) {
                if (element instanceof InvokeInstruction call) {
                    System.out.printf(
                        "%s: invoke %s.%s %s%n",
                        method.methodName().stringValue(),
                        call.owner().asInternalName(),
                        call.name().stringValue(),
                        call.type().stringValue()
                    );
                } else if (element instanceof FieldInstruction field) {
                    System.out.printf(
                        "%s: field %s.%s %s%n",
                        method.methodName().stringValue(),
                        field.owner().asInternalName(),
                        field.name().stringValue(),
                        field.type().stringValue()
                    );
                }
            }
        });
    }
}
```

**Đây là đoạn phương thức minh họa**, cần đặt bên trong một lớp Java và thêm các `import` ở đầu tệp; nó không phải chương trình độc lập. `InvokeInstruction` áp dụng cho các lệnh gọi method thông thường; `invokedynamic` có model riêng và không được liệt kê bởi nhánh `InvokeInstruction` này. Tùy nhu cầu, cần phân tích thêm các loại instruction khác.

## 6. Dùng symbolic descriptor khi tạo tham chiếu mới

Không nên tự tạo mảng byte hoặc nối chuỗi `CONSTANT_Utf8`, `CONSTANT_Class`, `NameAndType` và `Methodref` để mô tả một method. Class-File API có **`ConstantPoolBuilder`**, giúp tạo và tái sử dụng các entry tương ứng từ các descriptor có kiểu.

Ví dụ minh họa **cách mô tả tham chiếu**, chưa tạo một classfile hoàn chỉnh:

```java
import java.lang.classfile.constantpool.ConstantPoolBuilder;
import java.lang.classfile.constantpool.FieldRefEntry;
import java.lang.classfile.constantpool.MethodRefEntry;
import java.lang.constant.ClassDesc;
import java.lang.constant.MethodTypeDesc;

public class BuildSymbols {
    public static void main(String[] args) {
        ConstantPoolBuilder pool = ConstantPoolBuilder.of();

        FieldRefEntry out = pool.fieldRefEntry(
            ClassDesc.of("java.lang.System"),
            "out",
            ClassDesc.of("java.io.PrintStream")
        );

        MethodRefEntry println = pool.methodRefEntry(
            ClassDesc.of("java.io.PrintStream"),
            "println",
            MethodTypeDesc.ofDescriptor("(Ljava/lang/String;)V")
        );

        System.out.println(
            out.owner().asInternalName() + "." +
            out.name().stringValue() + " : " +
            out.typeSymbol().descriptorString()
        );
        System.out.println(
            println.owner().asInternalName() + "." +
            println.name().stringValue() + " : " +
            println.typeSymbol().descriptorString()
        );
    }
}
```

Kết quả:

```text
java/lang/System.out : Ljava/io/PrintStream;
java/io/PrintStream.println : (Ljava/lang/String;)V
```

`ConstantPoolBuilder.of()` tạo builder độc lập. Các factory như `fieldRefEntry(ClassDesc, String, ClassDesc)` và `methodRefEntry(ClassDesc, String, MethodTypeDesc)` tạo/reuse các entry tương ứng. **Chỉ tạo `FieldRefEntry` và `MethodRefEntry` không sinh bytecode gọi method**: để tạo classfile chạy được, còn cần thiết lập class, methods, instructions, stack/locals và những thuộc tính bắt buộc khác.

Khi dùng `ClassFile.build(...)` hoặc `ClassFile.transformClass(...)` để tạo/chuyển đổi class, builder của classfile có một `constantPool()` tương ứng; thông thường nên để nó **tự quản lý constant-pool entries** từ symbolic descriptors. Nếu cần tận dụng mục có sẵn khi biến đổi một `ClassModel`, API cung cấp `ConstantPoolBuilder.of(ClassModel)` và các tùy chọn chia sẻ pool. Tránh sao chép một **chỉ số `#n` từ classfile nguồn** rồi giả định nó vẫn trỏ cùng entry trong classfile đích.

## 7. Hiệu năng, an toàn và giới hạn phân tích

### 7.1. Parsing theo nhu cầu

Class-File API thiết kế để mô hình các mục đọc từ classfile được **khởi tạo/phân tích lười (*lazy*)**. Nội dung của `PoolEntry` có thể chưa được giải mã hoặc kiểm tra đầy đủ ngay khi `parse(byte[])` trả về.

Nếu tệp `.class` bị hỏng, `IllegalArgumentException` hoặc các ngoại lệ liên quan đến cấu trúc constant pool có thể chỉ xuất hiện **khi truy cập entry** hoặc khi gọi `asSymbol()`/`stringValue()`. Vì thế, một lần `parse` thành công **không đồng nghĩa toàn bộ tệp đã được xác minh**.

Khi quét lượng lớn classfile:

- Chỉ truy cập phần dữ liệu thực sự cần thiết; không giải mã mọi `Utf8Entry` chỉ để tìm một tên.
- Khi lọc tên, `Utf8Entry.equalsString("target")` là lựa chọn tối ưu hơn việc giải mã chuỗi bằng `stringValue()` rồi so sánh, theo hướng dẫn API.
- Xử lý lỗi theo **từng tệp** và ghi rõ đường dẫn/class gây lỗi để một classfile hỏng không làm dừng toàn bộ batch ngoài ý muốn.
- Với dữ liệu bên ngoài không đáng tin cậy, đặt giới hạn kích thước, thời gian và phạm vi đọc; không tải hoặc thực thi mã của classfile chỉ để phân tích biểu tượng.

### 7.2. Symbolic reference không tương đương runtime linkage

Một `ClassDesc` hoặc `MemberRefEntry` có thể mô tả tên không tồn tại trong runtime hiện tại. Class-File API đọc/ghi cấu trúc; **JVM class loading, resolution, verification và access checks** là các bước khác. Không dùng sự tồn tại của entry để kết luận rằng chương trình chắc chắn khởi chạy trên JDK khác, có đủ module, hay vượt qua các ràng buộc truy cập.

Những trường hợp làm phân tích phụ thuộc khó hơn:

- **Reflection:** mã dùng tên lớp ở chuỗi ký tự có thể tải lớp trong runtime, nhưng không có `MethodRefEntry` tương ứng.
- **Dynamic invocation:** `InvokeDynamicEntry` và bảng bootstrap methods mang thông tin về call site khác với method invocation thông thường.
- **Generic signatures:** `Signature` attribute chứa thông tin generic vượt ngoài field/method descriptor đã bị xóa kiểu.
- **Thay đổi ABI:** một method có cùng tên nhưng đổi tham số hoặc kiểu trả về tạo descriptor khác, dẫn đến khả năng lỗi liên kết khi chạy.
- **Chuyển đổi classfile:** thêm/xóa constant pool entry có thể làm thay đổi các chỉ số; thao tác bytecode nên để API builder xử lý tham chiếu.

### 7.3. Khi nào dùng Class-File API, `javap` hay reflection?

| Mục đích | Công cụ phù hợp |
| --- | --- |
| Xem nhanh bytecode và constant pool để học hoặc debug | `javap -v Sample.class`, `javap -c Sample` |
| Quét hàng loạt tệp `.class`, tìm descriptor, owner, opcode | Class-File API |
| Sinh hoặc chuyển đổi classfile theo mô hình có kiểu | Class-File API với các builders và transforms |
| Tìm các thành viên **đã load** và được runtime phản ánh | Reflection (`Class`, `Method`, `Field`) |
| Đánh giá compatibility/linkage trên runtime đích | Biên dịch, kiểm thử, chạy trên JDK đích; kết hợp phân tích classfile khi cần |

Tránh phụ thuộc vào các class **nội bộ của JDK** (ví dụ thư viện ASM được đóng gói trong package `jdk.internal.*`) vì chúng không phải API công khai ổn định. Với công cụ dùng thư viện ngoài như ASM, vẫn có thể dùng phiên bản thư viện được bảo trì nếu có lý do phù hợp; Class-File API là lựa chọn chuẩn trong JDK 24+ cho nhiều tác vụ tương ứng.

## 8. Bài thực hành và kết quả kỳ vọng

1. **Đọc cấu trúc:** biên dịch `Sample.java`, dùng `javap -v Sample.class` rồi chạy `InspectPool.java`. Tìm `ClassEntry` của `java/lang/Object`, `MethodRefEntry` cho `String.length()I` và `FieldRefEntry` cho `System.out`. So sánh thông tin owner, name, descriptor mà không dựa vào chỉ số cụ thể.
2. **Phân biệt descriptor:** viết `ClassDesc.of("java.util.List").descriptorString()` và `ClassDesc.ofDescriptor("[[I").descriptorString()`. Dự đoán lần lượt `Ljava/util/List;` và `[[I`.
3. **Method descriptor:** dùng `MethodTypeDesc.ofDescriptor("(ILjava/lang/String;)V")`; kiểm tra `parameterCount() == 2` và kiểu trả về `void`.
4. **Thử quá tải:** tạo hai overload `calculate(int)` và `calculate(long)` trong một lớp. Xác nhận method descriptors khác nhau (`(I)...` so với `(J)...`) và tên method giống nhau.
5. **Phân tích instruction:** đặt `showReferencedMembers(model)` vào một lớp tiện ích rồi kiểm tra lệnh `invokevirtual` đối với `String.length` và `getstatic` đối với `System.out`.
6. **Đánh giá lỗi:** thử đọc một file bất kỳ không đúng định dạng `.class`, bắt ngoại lệ ở tầng quét và trả thông báo có tên tệp; không gọi `defineClass` hoặc tải lớp chỉ để xem constant pool.

**Gợi ý tự kiểm tra:** kiểu `String` trong descriptor phải có dấu `L...;`; `int` có mã `I`; method descriptor phải có dấu ngoặc tham số. `NameAndTypeEntry` không chứa owner; `MemberRefEntry` mới ghép owner với name/type. `ConstantPool.size()` là cận trên chỉ số chứ không phải số mục thật. Kiểu kết quả của `FieldRefEntry.typeSymbol()` là `ClassDesc`, còn `MethodRefEntry.typeSymbol()` là `MethodTypeDesc`.

## 9. Tài liệu chính thức để đối chiếu

- [OpenJDK — JEP 484: Class-File API](https://openjdk.org/jeps/484): API được chuẩn hóa trong Java 24, mục tiêu và thiết kế.
- [Oracle JDK 24 — `java.lang.classfile`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/package-summary.html): cách parse, build, transform, symbolic information, lazy parsing.
- [Oracle JDK 24 — `java.lang.classfile.constantpool`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/constantpool/package-summary.html): `PoolEntry`, cách đọc và tạo entries, `ConstantPoolBuilder`, lưu ý đối với chuỗi UTF-8 và ngoại lệ.
- [Oracle JDK 24 — `ConstantPool`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/constantpool/ConstantPool.html): `size()`, `iterator()`, `entryByIndex()` và các chỉ số không sử dụng được.
- [Oracle JDK 24 — `MemberRefEntry`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/constantpool/MemberRefEntry.html), [`NameAndTypeEntry`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/constantpool/NameAndTypeEntry.html): cấu trúc owner/name/descriptor.
- [Oracle JDK 24 — `ClassDesc`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/constant/ClassDesc.html), [`MethodTypeDesc`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/constant/MethodTypeDesc.html): thao tác descriptor có kiểu.
- [Oracle JDK 24 — `InvokeInstruction`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/instruction/InvokeInstruction.html) và [`FieldInstruction`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/instruction/FieldInstruction.html): liên kết chỉ thị bytecode với member references.
- [Oracle JDK 26 — Class-File API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/classfile/package-summary.html): đối chiếu sự hiện diện và cách dùng trong JDK hiện đại.
- [Java Virtual Machine Specification — Chapter 4, Class File Format](https://docs.oracle.com/javase/specs/jvms/se24/html/jvms-4.html): định dạng constant pool, internal names, field/method descriptors và symbolic references.

**Ghi nhớ:** `PoolEntry` lưu cấu trúc classfile; `ClassDesc`/`MethodTypeDesc` cung cấp biểu diễn kiểu mang tính biểu tượng; `MemberRefEntry` gắn **owner + name + descriptor**. Phân tích chúng bằng Class-File API giúp đọc và biến đổi bytecode mà không phải tự giải mã mọi byte hoặc tải các lớp được tham chiếu.
