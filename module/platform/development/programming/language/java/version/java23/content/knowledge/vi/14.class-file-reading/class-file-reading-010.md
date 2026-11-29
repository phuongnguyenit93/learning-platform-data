# Đối chiếu kết quả đọc class file với `javap`

Sau khi biên dịch mã Java, kết quả trực tiếp mà JVM sử dụng là file `.class`, không phải file `.java`. Có thể kiểm tra nội dung class file bằng hai cách bổ trợ cho nhau:

- `javap` là công cụ dòng lệnh của JDK, hiển thị class file dưới dạng văn bản dễ đọc: phiên bản class file, field, method, descriptor, constant pool, attribute và bytecode.
- Class-File API (`java.lang.classfile`) là API Java có mô hình dữ liệu có kiểu. Chương trình có thể parse file `.class`, truy vấn class, field, method, attribute và instruction mà không phải phân tích chuỗi output của `javap`.

Đối chiếu hai kết quả giúp kiểm tra xem chương trình đang đọc đúng file hay không, hiểu được descriptor và bytecode mà compiler tạo ra, đồng thời phát hiện các khác biệt giữa góc nhìn chẩn đoán của `javap` và mô hình có cấu trúc của Class-File API.

## Trạng thái và phiên bản

Class-File API được preview trong Java 22 và Java 23, sau đó trở thành API chính thức trong Java 24:

| Phiên bản | JEP | Trạng thái |
|---|---|---|
| Java 22 | JEP 457 | Preview lần đầu |
| Java 23 | JEP 466 | Preview lần thứ hai |
| Java 24 | JEP 484 | Chính thức, không còn preview |
| Java 25, 26 và 27 | — | API ổn định được kế thừa từ Java 24 |

Tại ngày 29-11-2026, Class-File API nằm trong `java.base`, package `java.lang.classfile`, và có từ Java 24. Mã dùng `ClassFile`, `ClassModel`, `MethodModel` hoặc `CodeModel` không cần `--enable-preview` trên JDK 24 trở lên.

`javap` là công cụ đi kèm JDK, được định nghĩa trong module `jdk.jdeps`. Nó không phải API preview và không cần bật preview. Khi cần đối chiếu, hãy dùng `javap` từ cùng JDK với compiler/runtime đang kiểm tra để tránh nhầm khác biệt giữa các phiên bản công cụ.

## `javap` hiển thị điều gì?

`javap` disassemble một hoặc nhiều class file. Output thay đổi theo các tùy chọn:

| Tùy chọn | Nội dung |
|---|---|
| `-p` hoặc `-private` | Hiển thị tất cả class member, kể cả private |
| `-s` | Hiển thị internal type descriptor của field và method |
| `-c` | Disassemble bytecode trong từng method |
| `-v` hoặc `-verbose` | Hiển thị chi tiết như constant pool, class version, flags, attributes, stack/local và code |
| `-l` | Hiển thị line number table và local variable table nếu có |
| `-constants` | Hiển thị giá trị constant của các trường `static final` phù hợp |
| `-verify` | Hiển thị thêm thông tin xác minh class |
| `-sysinfo` | Hiển thị đường dẫn, kích thước, ngày và SHA-256 của class file |

Để kiểm tra toàn diện một class trong lúc học, tổ hợp thường hữu ích là:

```bash
javap -p -s -c -v demo.PriceCalculator
```

Nếu truyền đường dẫn file trực tiếp, `javap` cũng nhận file `.class`:

```bash
javap -p -s -c -v out/demo/PriceCalculator.class
```

Output là văn bản dành cho con người đọc. Định dạng trình bày, cách đánh số constant pool và cách chú thích instruction có thể thay đổi theo phiên bản JDK; không nên dùng regex để phân tích output `javap` như một giao thức dữ liệu ổn định.

## Class-File API cung cấp mô hình có cấu trúc

Class-File API đọc class file thành các model bất biến:

| Model | Nội dung |
|---|---|
| `ClassFile` | Context để parse, build, transform và verify class file |
| `ClassModel` | Tên class, superclass, interfaces, version, flags, constant pool, fields, methods và attributes |
| `FieldModel` | Tên field, descriptor, access flags và attributes |
| `MethodModel` | Tên method, descriptor, access flags, attributes và phần code nếu có |
| `CodeModel` | Các code element trong `Code` attribute, bao gồm instruction và pseudo-instruction |
| `Instruction` | Một JVM instruction có opcode và kích thước byte |

Để đọc file từ đường dẫn, API cơ bản là:

```java
ClassModel model = ClassFile.of().parse(Path.of("out/demo/PriceCalculator.class"));
```

`ClassFile.of()` tạo context với option mặc định; `parse(Path)` đọc file và trả về `ClassModel`. Có thể đọc từ `byte[]` bằng `parse(byte[])` nếu chương trình đã có bytes trong bộ nhớ.

### Đọc metadata, field và method

Ví dụ sau in thông tin cấu trúc của một class:

```java
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.lang.classfile.FieldModel;
import java.lang.classfile.MethodModel;
import java.nio.file.Path;

public class InspectClass {
    public static void main(String[] args) throws Exception {
        ClassModel model = ClassFile.of().parse(Path.of(args[0]));

        String className = model.thisClass().name().stringValue();
        String superName = model.superclass()
                .map(entry -> entry.name().stringValue())
                .orElse("<none>");

        System.out.println("Class: " + className);
        System.out.println("Version: " + model.majorVersion()
                + "." + model.minorVersion());
        System.out.println("Superclass: " + superName);

        for (FieldModel field : model.fields()) {
            System.out.printf("FIELD flags=%s name=%s descriptor=%s%n",
                    field.flags().flags(),
                    field.fieldName().stringValue(),
                    field.fieldType().stringValue());
        }

        for (MethodModel method : model.methods()) {
            System.out.printf("METHOD flags=%s name=%s descriptor=%s%n",
                    method.flags().flags(),
                    method.methodName().stringValue(),
                    method.methodType().stringValue());
        }
    }
}
```

Các accessor có ý nghĩa tương ứng với những phần `javap -v` hiển thị:

- `majorVersion()` và `minorVersion()` đọc phiên bản class file.
- `thisClass()` và `superclass()` đọc class name và superclass.
- `fields()` và `methods()` trả về danh sách model của member.
- `fieldType()` và `methodType()` trả về descriptor ở dạng chuỗi JVM.
- `flags().flags()` trả về tập access flag đã được giải mã, thay vì chỉ một số bitmask.

### Đọc bytecode trong method

`MethodModel.code()` trả về `Optional<CodeModel>` vì abstract method, native method hoặc method không có `Code` attribute sẽ không có phần code. Các instruction được truy cập qua `CodeModel`:

```java
import java.lang.classfile.Instruction;

model.methods().forEach(method -> {
    System.out.println("Method: " + method.methodName().stringValue());

    method.code().ifPresent(code ->
            code.elementStream()
                    .filter(Instruction.class::isInstance)
                    .map(Instruction.class::cast)
                    .forEach(instruction ->
                            System.out.println("  " + instruction.opcode())
                    )
    );
});
```

`CodeModel` là một chuỗi các `CodeElement`; trong đó có instruction thực thi và pseudo-instruction phục vụ biểu diễn cấu trúc hoặc thông tin debug. Lọc bằng `Instruction.class::isInstance` để chỉ lấy opcode thực thi. Nếu cần thông tin sâu hơn, có thể pattern match theo loại instruction như `FieldInstruction`, `InvokeInstruction`, `BranchInstruction` hoặc `ConstantInstruction` để đọc operand đã được giải mã.

Class-File API không nhất thiết in cùng định dạng với `javap`. API trả về các object có kiểu, ví dụ `FieldModel`, `MethodModel`, `Instruction`; chương trình quyết định cách lọc, kiểm tra và trình bày dữ liệu.

## Ví dụ thực hành: đọc cùng một class bằng hai công cụ

Ta sẽ biên dịch một class nhỏ có field, constructor và method số học, sau đó đọc đúng file `.class` đó bằng Class-File API và `javap`.

### Bước 1: tạo class mẫu

Tạo file `src/demo/PriceCalculator.java`:

```java
package demo;

public final class PriceCalculator {
    private final int unitPrice;

    public PriceCalculator(int unitPrice) {
        this.unitPrice = unitPrice;
    }

    public int total(int quantity) {
        return unitPrice * quantity + 10;
    }
}
```

### Bước 2: biên dịch class mẫu

Để có class file mang phiên bản Java 23, dùng `--release 23`:

```bash
javac --release 23 -d out src/demo/PriceCalculator.java
```

Class file Java 23 có major version `67`. Dùng `javap -v` sẽ thấy dòng `major version: 67`; Class-File API cũng trả `model.majorVersion() == 67`.

### Bước 3: chạy chương trình đọc bằng Class-File API

Lưu `InspectClass.java` ở thư mục nguồn riêng hoặc thư mục làm việc. Biên dịch chương trình inspector bằng JDK 24 trở lên vì Class-File API chỉ có từ Java 24:

```bash
javac -d out -cp out InspectClass.java
java -cp out InspectClass out/demo/PriceCalculator.class
```

Ví dụ output rút gọn:

```text
Class: demo/PriceCalculator
Version: 67.0
Superclass: java/lang/Object
FIELD flags=[PRIVATE, FINAL] name=unitPrice descriptor=I
METHOD flags=[PUBLIC] name=<init> descriptor=(I)V
METHOD flags=[PUBLIC] name=total descriptor=(I)I
```

Tên class và superclass trong `ClassEntry` dùng internal name với dấu `/`. Descriptor `I` biểu diễn `int`; `(I)V` là method nhận một `int` và trả về `void`; `(I)I` là method nhận một `int` và trả về `int`.

### Bước 4: chạy `javap` trên đúng file đó

```bash
javap -classpath out -p -s -c -v demo.PriceCalculator
```

Trong output, các phần quan trọng có dạng:

```text
public final class demo.PriceCalculator
  minor version: 0
  major version: 67

private final int unitPrice;
  descriptor: I

public demo.PriceCalculator(int);
  descriptor: (I)V
  Code:
     0: aload_0
     1: invokespecial #1  // Method java/lang/Object."<init>":()V
     4: aload_0
     5: iload_1
     6: putfield      #7  // Field unitPrice:I
     9: return

public int total(int);
  descriptor: (I)I
  Code:
     0: aload_0
     1: getfield      #7  // Field unitPrice:I
     4: iload_1
     5: imul
     6: bipush        10
     8: iadd
     9: ireturn
```

Chỉ số constant pool như `#1` hoặc `#7` phụ thuộc nội dung cụ thể của class file; không nên hard-code chúng khi viết công cụ phân tích.

## Bảng đối chiếu Class-File API với `javap`

| Nội dung cần xác minh | Class-File API | `javap` |
|---|---|---|
| Tên class | `model.thisClass().name()` | Dòng khai báo `class` |
| Superclass | `model.superclass()` | Phần `extends` trong header |
| Phiên bản class file | `majorVersion()`, `minorVersion()` | `major version`, `minor version` trong `-v` |
| Field | `model.fields()` và `FieldModel` | Danh sách field trong output |
| Method | `model.methods()` và `MethodModel` | Danh sách method trong output |
| Descriptor | `fieldType()`, `methodType()` | `descriptor:` khi dùng `-s` hoặc `-v` |
| Access flags | `flags().flags()` | `flags:` khi dùng `-v` |
| Bytecode | `MethodModel.code()` và `CodeModel` | `Code:` khi dùng `-c` |
| Opcode | `Instruction.opcode()` | Mnemonic như `aload_0`, `getfield`, `ireturn` |
| Constant pool | `model.constantPool()` và các `PoolEntry` | Mục `Constant pool:` trong `-v` |
| Attributes | `AttributedElement.attributes()` và các attribute model | Các mục `SourceFile`, `LineNumberTable`, `StackMapTable`, `RuntimeVisibleAnnotations`... trong `-v` |

Hai công cụ có thể biểu diễn cùng một thông tin ở mức trừu tượng khác nhau. Ví dụ, `javap -c` in bytecode offset và mnemonic; Class-File API cung cấp `Instruction` có opcode và accessor riêng cho operand. Một instruction có thể tham chiếu constant pool entry, nhưng API cho phép truy cập entry có kiểu thay vì buộc chương trình tách chuỗi comment của `javap`.

## Đối chiếu bytecode: đọc điều gì từ output?

Với method `total(int)` trong ví dụ, bytecode có thể được diễn giải như sau:

| Instruction trong `javap` | Ý nghĩa |
|---|---|
| `aload_0` | Đưa `this` từ local variable slot 0 lên operand stack |
| `getfield` | Đọc field `unitPrice` của đối tượng hiện tại |
| `iload_1` | Đưa tham số `quantity` từ local variable slot 1 lên stack |
| `imul` | Nhân hai giá trị `int` trên stack |
| `bipush 10` | Đẩy hằng số `10` lên stack |
| `iadd` | Cộng hai giá trị `int` trên stack |
| `ireturn` | Trả về kết quả kiểu `int` |

Đối chiếu với Class-File API, có thể duyệt `CodeModel`, lọc `Instruction`, sau đó phân loại opcode. Với `FieldInstruction`, accessor `owner()`, `name()` và `type()` cho biết class sở hữu, tên field và descriptor. Với `InvokeInstruction`, có thể đọc method được gọi. Nhờ vậy, một công cụ có thể tìm mọi method đọc một field hoặc gọi một API cụ thể mà không cần phân tích text output.

## Khi hai kết quả có vẻ khác nhau

Nếu output của Class-File API và `javap` không giống nhau từng ký tự, điều đó không tự động có nghĩa class file sai. Hãy kiểm tra theo thứ tự:

1. **Cùng file đầu vào chưa?** Đảm bảo `javap` và chương trình parse dùng cùng đường dẫn `.class`, không một bên đọc file cũ trong `target/classes` còn bên kia đọc file mới trong `out`.
2. **Cùng JDK chưa?** Ghi lại `java -version`, `javac -version` và `javap -version`. JDK khác nhau có thể hỗ trợ class version khác nhau hoặc trình bày khác nhau.
3. **Cùng phạm vi thông tin chưa?** `javap` mặc định không hiện private member; dùng `-p`. Muốn thấy descriptor cần `-s` hoặc `-v`; muốn thấy bytecode cần `-c`.
4. **Đang so sánh model với text hay cùng một giá trị?** Class-File API trả internal class name như `demo/PriceCalculator`; `javap` hiển thị tên Java như `demo.PriceCalculator`.
5. **Có attribute debug không?** `LineNumberTable` và `LocalVariableTable` chỉ xuất hiện nếu compiler ghi thông tin debug tương ứng. Dùng `javac -g` nếu cần kiểm tra line/local variable metadata.
6. **Có class file mới hơn JDK parser không?** `ClassFile.parse()` ném `IllegalArgumentException` nếu class file có format version không được runtime hiện tại hỗ trợ hoặc dữ liệu malformed.
7. **Có lazy parsing error không?** Class-File API parse theo nhu cầu; một số dữ liệu malformed chỉ bị phát hiện khi gọi accessor tương ứng, không nhất thiết ngay tại `parse()`.

### Lưu ý với multi-release JAR

`javap` không tự động chọn đúng versioned entry của multi-release JAR trong mọi cách gọi. Khi phân tích JAR có nhiều implementation theo Java release, hãy dùng `--multi-release <version>` hoặc chỉ rõ URL của entry cần đọc. Nếu dùng Class-File API, hãy đọc đúng entry từ JAR bằng `JarFile`/`ZipFile`, lấy bytes hoặc đường dẫn tương ứng rồi đưa cho `ClassFile.parse(...)`.

## Khi nào dùng `javap`, khi nào dùng Class-File API?

| Nhu cầu | Công cụ nên chọn |
|---|---|
| Xem nhanh class có method nào, access modifier nào | `javap -p` |
| Hiểu bytecode của một method | `javap -c -v` |
| Xem descriptor, constant pool, class version và attributes | `javap -s -v` |
| Kiểm tra thủ công một file class trong quá trình debug | `javap` |
| Quét hàng nghìn class và thống kê method/annotation/descriptor | Class-File API |
| Tìm instruction theo loại hoặc operand | Class-File API |
| Xây dựng static analysis, bytecode index hoặc migration tool | Class-File API |
| Tự động biến đổi hoặc tạo class file | Class-File API |

`javap` phù hợp để quan sát và chẩn đoán. Class-File API phù hợp khi cần logic phân tích/generation/transform có cấu trúc trong chương trình Java. Không cần viết parser riêng cho output `javap` nếu Class-File API đã cung cấp model tương ứng.

## Các lỗi thường gặp

| Lỗi | Nguyên nhân | Cách khắc phục |
|---|---|---|
| Dùng `javap` nhưng không thấy private field/method | Mặc định chỉ hiện member package/protected/public | Thêm `-p` |
| Không thấy bytecode | Chưa bật disassembly | Thêm `-c` |
| Không tìm thấy descriptor | Chưa yêu cầu signature nội bộ | Thêm `-s` hoặc `-v` |
| Parse class file Java mới bằng JDK cũ | Runtime chưa hỗ trợ major version đó | Dùng JDK đủ mới để đọc file |
| Dùng Class-File API trên Java 23 như API ổn định | Java 23 chỉ có preview thứ hai | Dùng Java 24+ hoặc bật preview đúng JDK cũ chỉ cho kiểm thử lịch sử |
| Nhầm `ClassModel` với reflection `Class<?>` | ClassModel mô tả file nhị phân, không phải class đã load | Dùng `ClassModel` để đọc cấu trúc file; không cần load class vào JVM |
| Hard-code constant pool index từ output `javap` | Index phụ thuộc nội dung class file | Dùng constant pool entry model và symbolic accessor |
| So sánh hai file `.class` khác nhau | `javap` và API đang đọc hai output directory/JAR khác nhau | Kiểm tra đường dẫn và hash trước khi so sánh |

## Quy trình thực hành khuyến nghị

1. Biên dịch class mẫu vào một thư mục output sạch, chọn `--release` phù hợp với mục tiêu kiểm tra.
2. Ghi lại đường dẫn tuyệt đối hoặc tương đối của file `.class` vừa tạo.
3. Chạy `javap -p -s -c -v` trên đúng file đó để quan sát class version, fields, methods, descriptors và bytecode.
4. Dùng `ClassFile.of().parse(Path)` để đọc cùng file và in các thông tin tương ứng.
5. Đối chiếu từng mục theo bảng: version, class name, superclass, field/method descriptor, flags và opcode.
6. Nếu cần phân tích tự động, dùng model có kiểu của Class-File API thay vì đọc/regex output `javap`.
7. Lưu ý JEP/version của API và class file; dùng JDK đủ mới để parse class version cần kiểm tra.

## Biên dịch và chạy

Class-File API là API chính thức từ Java 24. Ví dụ inspector có thể biên dịch bằng JDK 24 trở lên, không cần bật preview:

```bash
javac -d out -cp out InspectClass.java
java -cp out InspectClass out/demo/PriceCalculator.class
```

`javap` chạy trực tiếp từ JDK:

```bash
javap -classpath out -p -s -c -v demo.PriceCalculator
```

Không cần `--enable-preview` cho Class-File API hoặc `javap` trong các phiên bản Java 24 trở lên.

## Tài liệu tham khảo

- [JEP 484: Class-File API](https://openjdk.org/jeps/484) — hoàn tất Class-File API trong Java 24.
- [java.lang.classfile — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/package-summary.html) — package, mô hình dữ liệu và cách đọc class file.
- [ClassFile — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassFile.html) — `of()`, `parse()`, build, transform và verify.
- [ClassModel — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassModel.html) — class metadata, fields, methods, superclass và constant pool.
- [MethodModel — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/MethodModel.html) — method name, descriptor, flags và code.
- [CodeModel — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/CodeModel.html) — duyệt code elements và instruction.
- [Instruction — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/Instruction.html) — opcode và kích thước instruction.
- [The `javap` Command — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javap.html) — tùy chọn `-p`, `-s`, `-c`, `-v`, `-l`, `--multi-release`.
- [JEP 457: Class-File API (Preview)](https://openjdk.org/jeps/457) — preview lần đầu trong Java 22.
- [JEP 466: Class-File API (Second Preview)](https://openjdk.org/jeps/466) — preview lần thứ hai trong Java 23.
