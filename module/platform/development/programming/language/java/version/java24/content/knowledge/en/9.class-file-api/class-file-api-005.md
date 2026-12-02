# Sinh lớp bằng `ClassFile`, `ClassBuilder`, `MethodBuilder` và `CodeBuilder`

## 1. Mục tiêu và tình trạng hỗ trợ

**Class-File API** là API chuẩn của JDK để **đọc, tạo và biến đổi tệp `.class`** (Java bytecode) theo định dạng được quy định trong Java Virtual Machine Specification (JVMS). Trong Java 24, API này được chuẩn hóa theo **JEP 484** và đặt tại các package `java.lang.classfile`, `java.lang.classfile.attribute`, `java.lang.classfile.constantpool` cùng `java.lang.classfile.instruction` thuộc module `java.base`.

Trong chủ đề này, chúng ta sẽ **sinh một lớp có thể chạy được** bằng bốn thành phần:

1. `ClassFile` khởi tạo ngữ cảnh đọc/ghi và tạo ra `byte[]` của class file.
2. `ClassBuilder` khai báo cấu trúc lớp, access flags, superclass và các phương thức.
3. `MethodBuilder` khai báo phần thân/phần tử thuộc một phương thức.
4. `CodeBuilder` phát sinh các JVM instruction cho thuộc tính `Code` của phương thức.

Các ứng dụng thực tế gồm: công cụ sinh mã, framework cần tạo class động, công cụ phân tích và biến đổi bytecode, công cụ xây dựng/kiểm tra tương thích và các tác vụ nghiên cứu bytecode khi nâng cấp JDK. Đây là một mảng trong module **`JAVA_VERSION_JAVA24`**, bên cạnh Stream Gatherers, cải tiến virtual threads, AOT và mật mã hậu lượng tử; mỗi nhóm tính năng cần đánh giá riêng về tính chuẩn hóa và phạm vi sử dụng.

> **Trạng thái đến tháng 11/2026:** Class-File API **đã chính thức từ Java 24** (JEP 484) và tiếp tục có trong Java SE 25/26. **Không cần `--enable-preview`** để dùng API này từ JDK 24 trở đi. JDK 24 là bản *non-LTS* và đã qua thời gian cập nhật thông thường của Oracle; khi xây dựng hệ thống duy trì lâu dài, hãy ưu tiên JDK được hỗ trợ (chẳng hạn JDK 25 LTS), đồng thời kiểm tra mức bytecode đầu ra của lớp sinh ra. Tránh dùng mã ví dụ từ các bản JEP 457/466/484 preview cũ mà không đối chiếu API `java.lang.classfile` chính thức.

## 2. Nắm mô hình: lớp → phương thức → bytecode

Tệp `.java` là **mã nguồn**; tệp `.class` là **định dạng binary** mà JVM nạp, xác minh và liên kết. Class-File API thao tác ở tầng thứ hai, **không** tự biên dịch biểu thức Java tùy ý thành bytecode giống `javac`.

```text
                  ClassFile.of().build(ClassDesc, handler)
                                    │
                                    ▼
                            ClassBuilder
                     (tên lớp, flags, superclass)
                                    │
                           withMethod(...)
                                    ▼
                            MethodBuilder
                       (name, descriptor, flags)
                                    │
                              withCode(...)
                                    ▼
                             CodeBuilder
                  (aload, iload, iadd, invoke, return...)
                                    │
                                    ▼
                                byte[]
                                    │
                     verify → Files.write → .class
                                    │
                          java / javap / JVM
```

| Thành phần | Trách nhiệm | Ví dụ API |
| --- | --- | --- |
| `ClassFile` | Ngữ cảnh parse, generate, transform và verify | `ClassFile.of().build(...)`, `verify(byte[])`, `parse(byte[])` |
| `ClassDesc` | Mô tả tên/kiểu lớp theo ký hiệu chuẩn, tránh nối chuỗi JVM descriptor thủ công | `ClassDesc.of("demo.GeneratedAdder")` |
| `ClassBuilder` | Xây dựng thành phần cấp class | `withFlags(...)`, `withSuperclass(...)`, `withMethod(...)` |
| `MethodTypeDesc` | Mô tả chính xác kiểu tham số và kiểu trả về của phương thức | `MethodTypeDesc.of(CD_int, CD_int, CD_int)` |
| `MethodBuilder` | Cấu hình nội dung method/attributes; yêu cầu CodeBuilder khi phương thức có body | `mb.withCode(code -> ...)` |
| `CodeBuilder` | Viết thứ tự các instruction và điều khiển operand stack/local variables | `iload(0)`, `iadd()`, `ireturn()` |
| `ClassModel` | Mô hình bất biến để đọc lại/duyệt class đã sinh hoặc đã có | `ClassFile.of().parse(bytes)` |

Builders được API **cung cấp qua lambda**, không tự `new ClassBuilder()` hay `new CodeBuilder()`. Các builder tạo ra cấu trúc class theo lớp lồng nhau: class chứa method, method chứa Code attribute, Code chứa lệnh bytecode. Đây là điểm khác với việc thao tác trực tiếp mảng byte và bảng constant pool.

## 3. Chuẩn bị JDK 24

Ví dụ dùng **JDK 24 chính thức**. Kiểm tra JDK mà terminal thực sự sử dụng:

```bash
java -version
javac -version
```

Hai lệnh cần báo **24.x** nếu muốn tái hiện đúng bản Java 24. Các lớp `ClassFile`, `ClassBuilder`, `MethodBuilder` và `CodeBuilder` thuộc `java.base`, do đó **không cần thêm dependency, module `requires` đặc biệt hay compiler preview flag** trong một ứng dụng Java cơ bản chạy với JDK 24.

Nếu dự án Maven/Gradle đang đặt `--release 21` hoặc compiler JDK 21, các package `java.lang.classfile` sẽ không khả dụng. Hãy cập nhật toolchain và release/target theo JDK đích mà dự án chấp nhận; chỉ đổi IDE Project SDK có thể chưa đủ.

## 4. Làm quen với `ClassDesc` và `MethodTypeDesc`

API sử dụng *nominal descriptors* từ `java.lang.constant` để diễn đạt kiểu trong class file:

```java
import java.lang.constant.ClassDesc;
import java.lang.constant.ConstantDescs;
import java.lang.constant.MethodTypeDesc;

ClassDesc generated = ClassDesc.of("demo.GeneratedAdder");
ClassDesc printStream = ClassDesc.of("java.io.PrintStream");

// add(int, int) -> int
MethodTypeDesc addType = MethodTypeDesc.of(
        ConstantDescs.CD_int,
        ConstantDescs.CD_int,
        ConstantDescs.CD_int);

// main(String[]) -> void
MethodTypeDesc mainType = MethodTypeDesc.of(
        ConstantDescs.CD_void,
        ConstantDescs.CD_String.arrayType());
```

Lưu ý: đây là **đoạn minh họa khai báo biến trong thân phương thức**, không phải chương trình Java độc lập.

| Ký hiệu | Java code | JVM descriptor |
| --- | --- | --- |
| `ClassDesc.of("demo.GeneratedAdder")` | `demo.GeneratedAdder` | `Ldemo/GeneratedAdder;` |
| `ConstantDescs.CD_int` | `int` | `I` |
| `ConstantDescs.CD_void` | `void` | `V` |
| `ConstantDescs.CD_String.arrayType()` | `String[]` | `[Ljava/lang/String;` |
| `MethodTypeDesc.of(CD_int, CD_int, CD_int)` | `int add(int a, int b)` | `(II)I` |
| `MethodTypeDesc.of(CD_void, CD_String.arrayType())` | `void main(String[] args)` | `([Ljava/lang/String;)V` |

Trong `MethodTypeDesc.of(returnType, parameterTypes...)`, **đối số thứ nhất là kiểu trả về**, các đối số sau là kiểu tham số. Ví dụ `(II)I` có **hai** `I` trong ngoặc là hai tham số, và `I` cuối là kết quả. Sai descriptor là nguyên nhân điển hình dẫn tới `NoSuchMethodError` hoặc lỗi verifier khi lệnh `invoke*` dùng sai chữ ký.

## 5. Sinh class hoàn chỉnh bằng cả bốn builder

Ta sẽ tạo một lớp mà **không viết nguồn `demo/GeneratedAdder.java`**. Lớp được tạo ra có:

- Constructor mặc định `public GeneratedAdder()` gọi `Object.<init>()`.
- Phương thức `public static int add(int a, int b)` cộng hai số bằng JVM instruction.
- `public static void main(String[] args)` gọi `add(2, 3)` và in kết quả.

Viết file **`GenerateAdder.java`** tại thư mục làm việc:

```java
import java.lang.classfile.ClassFile;
import java.lang.constant.ClassDesc;
import java.lang.constant.MethodTypeDesc;
import java.nio.file.Files;
import java.nio.file.Path;

import static java.lang.classfile.ClassFile.ACC_PUBLIC;
import static java.lang.classfile.ClassFile.ACC_STATIC;
import static java.lang.constant.ConstantDescs.CD_Object;
import static java.lang.constant.ConstantDescs.CD_String;
import static java.lang.constant.ConstantDescs.CD_System;
import static java.lang.constant.ConstantDescs.CD_int;
import static java.lang.constant.ConstantDescs.CD_void;
import static java.lang.constant.ConstantDescs.INIT_NAME;
import static java.lang.constant.ConstantDescs.MTD_void;

public class GenerateAdder {
    public static void main(String[] args) throws Exception {
        ClassDesc generated = ClassDesc.of("demo.GeneratedAdder");
        ClassDesc printStream = ClassDesc.of("java.io.PrintStream");

        MethodTypeDesc constructorType = MTD_void;
        MethodTypeDesc addType =
                MethodTypeDesc.of(CD_int, CD_int, CD_int);
        MethodTypeDesc mainType =
                MethodTypeDesc.of(CD_void, CD_String.arrayType());
        MethodTypeDesc printlnIntType =
                MethodTypeDesc.of(CD_void, CD_int);

        ClassFile classFile = ClassFile.of();
        byte[] bytes = classFile.build(generated, cb -> cb
            .withVersion(ClassFile.JAVA_24_VERSION, 0)
            .withFlags(ACC_PUBLIC)
            .withSuperclass(CD_Object)

            // public GeneratedAdder() { super(); }
            .withMethod(INIT_NAME, constructorType, ACC_PUBLIC,
                mb -> mb.withCode(code -> code
                    .aload(0)
                    .invokespecial(CD_Object, INIT_NAME, MTD_void)
                    .return_()))

            // public static int add(int a, int b) { return a + b; }
            .withMethod("add", addType, ACC_PUBLIC | ACC_STATIC,
                mb -> mb.withCode(code -> code
                    .iload(0)
                    .iload(1)
                    .iadd()
                    .ireturn()))

            // public static void main(String[] args) {
            //     System.out.println(add(2, 3));
            // }
            .withMethod("main", mainType, ACC_PUBLIC | ACC_STATIC,
                mb -> mb.withCode(code -> code
                    .getstatic(CD_System, "out", printStream)
                    .iconst_2()
                    .iconst_3()
                    .invokestatic(generated, "add", addType)
                    .invokevirtual(printStream, "println", printlnIntType)
                    .return_()))
        );

        var errors = classFile.verify(bytes);
        if (!errors.isEmpty()) {
            throw new IllegalStateException("Class không hợp lệ: " + errors);
        }

        // Tên package phải khớp đường dẫn dưới classpath root.
        Path output = Path.of("out", "demo", "GeneratedAdder.class");
        Files.createDirectories(output.getParent());
        Files.write(output, bytes);

        System.out.println("Đã sinh: " + output);
        System.out.println("Số byte: " + bytes.length);

        // Parse lại để kiểm tra thông tin lớp/phương thức ở mức API.
        var parsed = classFile.parse(bytes);
        for (var method : parsed.methods()) {
            System.out.println("Phương thức: "
                    + method.methodName().stringValue());
        }
    }
}
```

### Biên dịch và chạy trình sinh lớp

```bash
javac --release 24 GenerateAdder.java
java GenerateAdder
```

Với JDK 24 và file `GenerateAdder.java` đúng như trên, chương trình sinh ra `out/demo/GeneratedAdder.class`, thông báo số byte và liệt kê tên các phương thức `<init>`, `add`, `main`. Số byte cụ thể tùy cách builder ghi dữ liệu, không nên hard-code trong bài kiểm tra.

Chạy **lớp vừa được tạo** bằng classpath trỏ tới thư mục `out`:

```bash
java -cp out demo.GeneratedAdder
```

Đầu ra:

```text
5
```

Điểm cần phân biệt: `java GenerateAdder` chạy **chương trình sinh bytecode**, còn `java -cp out demo.GeneratedAdder` chạy **chương trình được sinh**. Class-File API trả `byte[]` chứ không tự nạp class vào JVM. Ví dụ này chọn ghi file rồi để Java launcher nạp class; nếu cần nạp trong bộ nhớ, phải dùng cơ chế nạp/định nghĩa lớp thích hợp và chú ý phạm vi class loader, tên package và quyền truy cập.

## 6. Giải phẫu từng builder trong ví dụ

### 6.1. `ClassFile`: bắt đầu và kết thúc quá trình dựng

```java
ClassFile classFile = ClassFile.of();
byte[] bytes = classFile.build(
        ClassDesc.of("demo.GeneratedAdder"),
        classBuilder -> {
            // Khai báo các thành phần của lớp.
        });
```

`ClassFile.of()` tạo ngữ cảnh với các tùy chọn mặc định. `build(ClassDesc, Consumer<ClassBuilder>)` gọi handler để điền cấu trúc lớp và **trả mảng byte**. Builder chỉ tồn tại trong quá trình `build`; không giữ lại để dùng ở lần build khác.

`ClassFile.of().build(...)` **không sinh ra tệp trên đĩa**. Để ghi trực tiếp, API có `buildTo(Path, ClassDesc, Consumer<ClassBuilder>)`; khi cần verify trước khi ghi, cách `build(...)` → `verify(bytes)` → `Files.write(...)` dễ kiểm soát hơn. Đừng nhầm `parse` (đọc class) với `build` (sinh class), hoặc `transformClass` (biến đổi từ class có sẵn).

### 6.2. `ClassBuilder`: tên, version, flags, superclass và method

```java
cb.withVersion(ClassFile.JAVA_24_VERSION, 0)
  .withFlags(ClassFile.ACC_PUBLIC)
  .withSuperclass(ConstantDescs.CD_Object)
  .withMethod("add", addType,
              ClassFile.ACC_PUBLIC | ClassFile.ACC_STATIC,
              mb -> mb.withCode(...));
```

Đây là **đoạn lược đồ**: ký hiệu `...` thay cho phần thân lambda đã có trong chương trình hoàn chỉnh, không phải mã Java biên dịch độc lập.

**Các yếu tố quan trọng:**

- `withVersion(ClassFile.JAVA_24_VERSION, 0)` tạo class file **major 68, minor 0**, tương ứng Java 24 và **không dùng preview bytecode**. Khi chạy chương trình sinh bằng JDK mới hơn, đặt version rõ ràng giúp không vô tình sinh bytecode đích mới hơn ý định. Điều này **không tự bảo đảm** bytecode chỉ tham chiếu API có sẵn trong Java 24; vẫn phải kiểm thử trên runtime đích.
- `withFlags(ACC_PUBLIC)` đặt quyền truy cập cấp class. Nếu có nhiều flag, dùng phép OR theo bit (`|`), không phải cộng ngẫu nhiên các giá trị.
- `withSuperclass(CD_Object)` xác nhận superclass là `java.lang.Object`; một lớp thông thường phải có cấu trúc kế thừa hợp lệ.
- `withMethod(name, MethodTypeDesc, flags, handler)` nhận thông tin method và cung cấp `MethodBuilder` qua lambda.
- **`ACC_STATIC` của phương thức phải được quyết định khi gọi `withMethod(...)`**; không thể đổi static/instance sau đó bằng `MethodBuilder.withFlags(...)`.

Nếu có các field hoặc interface, `ClassBuilder` còn cung cấp `withField(...)` và `withInterfaces(...)`/`withInterfaceSymbols(...)`. Chỉ thêm khi bài toán cần, để tránh sinh ra các thuộc tính thừa hoặc bytecode mâu thuẫn.

### 6.3. `MethodBuilder`: phương thức và Code attribute

```java
.withMethod("add", addType,
            ClassFile.ACC_PUBLIC | ClassFile.ACC_STATIC,
    mb -> mb.withCode(code -> code
        .iload(0)
        .iload(1)
        .iadd()
        .ireturn()))
```

Handler `mb` là `MethodBuilder`. `mb.withCode(...)` cấp `CodeBuilder` để ghi thuộc tính **Code**, nơi chứa danh sách JVM instructions của phương thức cụ thể. Một phương thức **concrete** muốn có phần thân thì cần Code attribute phù hợp; với phương thức `abstract`/`native`, không thêm Code như ví dụ này.

Nếu chỉ cần access flags và Code attribute, `ClassBuilder` cung cấp cú pháp ngắn:

```java
// Viết trong handler của ClassBuilder:
cb.withMethodBody(
    "five",
    MethodTypeDesc.of(CD_int),
    ClassFile.ACC_PUBLIC | ClassFile.ACC_STATIC,
    code -> code.iconst_5().ireturn());
```

`withMethodBody(...)` về mặt ý nghĩa tương đương `withMethod(..., mb -> mb.withCode(...))` đối với ví dụ đơn giản. Trong bài này dùng đường `withMethod` để học rõ trách nhiệm của **MethodBuilder**, sau đó mới rút gọn khi phù hợp.

### 6.4. `CodeBuilder`: bytecode có thứ tự và operand stack

**CodeBuilder ghi instruction cấp JVM**, không ghi trực tiếp biểu thức nguồn Java. Thứ tự các lệnh là quan trọng; JVM sử dụng **operand stack** và **local variable slots**.

Với phương thức static `add(int a, int b)`:

```text
Lệnh        Operand stack sau lệnh     Ý nghĩa
------------------------------------------------------------
iload(0)    [a]                         Đọc tham số a ở slot 0
iload(1)    [a, b]                      Đọc tham số b ở slot 1
iadd()      [a + b]                    Cộng hai int, còn một int
ireturn()   []                         Trả kết quả int cho caller
```

Vì phương thức là `static`, **slot 0 là tham số đầu tiên**, không có `this`. Ngược lại, với constructor `<init>`, `aload(0)` đẩy **`this`** lên stack, `invokespecial(Object, "<init>", "()V")` gọi constructor của superclass, rồi `return_()` kết thúc phương thức `void`.

**Lệnh trong `main`:**

| Lệnh | Tác dụng |
| --- | --- |
| `getstatic(CD_System, "out", printStream)` | Đưa `System.out` lên stack |
| `iconst_2()` và `iconst_3()` | Đưa hai hằng số nguyên 2, 3 lên stack |
| `invokestatic(generated, "add", addType)` | Tiêu thụ hai int, gọi `add`, đẩy int kết quả lên stack |
| `invokevirtual(printStream, "println", printlnIntType)` | Lấy đối tượng `PrintStream` và int kết quả, gọi `println(int)` |
| `return_()` | Kết thúc phương thức `main` trả `void` |

**Những cặp cần ghi nhớ:** `ireturn()` trả giá trị `int`; `return_()` dùng cho `void`. `aload`/`iload` đọc dữ liệu kiểu reference/int từ local slots phù hợp. `invokestatic` dành cho static method, `invokevirtual` dành cho instance method như `PrintStream.println`, còn `invokespecial` phù hợp để gọi superclass constructor. Sai thứ tự stack, kiểu dữ liệu hay kiểu return là lỗi nghiêm trọng của bytecode.

### 6.5. Constant pool và tên ký hiệu

Khi viết `getstatic`, `invokevirtual` hay `invokestatic` bằng `ClassDesc` và `MethodTypeDesc`, builder có thể xử lý việc tạo các **constant pool entries** tương ứng. Không cần tự ghi chỉ mục `#12`, `#23` rồi sửa chúng khi thêm method.

Sử dụng `ClassDesc.of("java.io.PrintStream")` đáng tin cậy hơn tự nối tên `java/io/PrintStream` không kiểm soát. Tuy nhiên việc một descriptor có đúng **cú pháp** không chứng minh rằng lớp/phương thức tương ứng **thật sự tồn tại** trong runtime; sai owner, tên hay descriptor vẫn có thể làm chương trình lỗi ở lúc link/chạy.

## 7. Kiểm tra đầu ra: `verify`, `parse`, `javap` và chạy JVM

Một quy trình xác minh đầy đủ gồm **nhiều lớp kiểm tra**, mỗi lớp phát hiện nhóm lỗi khác nhau.

### 7.1. `ClassFile.verify(bytes)`

```java
var errors = ClassFile.of().verify(bytes);
if (!errors.isEmpty()) {
    throw new IllegalStateException(errors.toString());
}
```

`verify` trả danh sách `VerifyError`; danh sách rỗng là tín hiệu tốt về cấu trúc/bytecode. **Nó không là bằng chứng** rằng mọi symbol ngoài class đều tồn tại, logic của chương trình đúng, hoặc bytecode an toàn để chạy từ nguồn không tin cậy. Công cụ sinh mã cần thêm kiểm thử hành vi và kiểm thử môi trường chạy thực tế.

### 7.2. `ClassFile.parse(bytes)`

```java
var model = ClassFile.of().parse(bytes);
System.out.println(model.thisClass().asSymbol());
for (var method : model.methods()) {
    System.out.println(method.methodName().stringValue());
}
```

Kết quả phải bao gồm các phương thức **`<init>`**, **`add`** và **`main`**. `ClassModel` là mô hình bất biến, hỗ trợ duyệt class/method/field và nhiều nội dung được parse theo nhu cầu. Lưu ý parse thành công **không đồng nghĩa** mọi phần bytecode đã được JVM xác minh.

### 7.3. Dùng `javap` đọc class file được sinh

```bash
javap -classpath out -p -c demo.GeneratedAdder
javap -classpath out -verbose demo.GeneratedAdder
```

`-c` hiển thị instruction của method, `-p` hiển thị cả thành viên không công khai; `-verbose` cho biết **major version: 68** và cấu trúc constant pool/attributes. Tìm thấy `iadd` ở phương thức `add` và `invokestatic` trong `main` để xác minh bản code thực sự tương ứng với chương trình nguồn mô tả.

### 7.4. Chạy trên JVM thực và test hành vi

```bash
java -Xverify:all -cp out demo.GeneratedAdder
```

Kết quả mong đợi: **`5`**. `-Xverify:all` yêu cầu JVM xác minh chặt chẽ lớp được nạp trong khi khởi chạy; đây là phép kiểm bổ sung, không thay thế test hành vi. Hãy chạy ít nhất trên **JDK 24** nếu cần bảo đảm class file major 68 chạy được trên phiên bản đích.

## 8. Những lỗi thường gặp và cách khắc phục

| Triệu chứng | Nguyên nhân thường gặp | Hướng xử lý |
| --- | --- | --- |
| `package java.lang.classfile does not exist` | Biên dịch bằng JDK 23 trở xuống hoặc đặt `--release` dưới 24 | Chọn compiler/toolchain JDK 24+ và release phù hợp. |
| `UnsupportedClassVersionError` với class major 68 | Đang chạy class đã sinh bằng JDK 23 hoặc cũ hơn | Dùng JVM 24+ hoặc xây lại theo target phù hợp và không dùng API/classfile feature quá mới. |
| `VerifyError` hoặc danh sách `verify(bytes)` có lỗi | Stack bị sai kiểu/thứ tự, phương thức trả sai kiểu, nhánh/stack map không hợp lệ | Đối chiếu từng instruction với operand stack, method descriptor và kết quả `javap`; sửa code generator rồi sinh lại. |
| `NoSuchMethodError`, `NoSuchFieldError` | Sai owner, tên hoặc descriptor của method/field mà bytecode tham chiếu | Kiểm tra `MethodTypeDesc`, `ClassDesc`, API của lớp đích và các dependency runtime. |
| `ClassNotFoundException` hoặc `Could not find or load main class` | Sai vị trí class file, sai classpath hoặc tên package | Với `demo.GeneratedAdder`, lưu thành `out/demo/GeneratedAdder.class` và chạy `java -cp out demo.GeneratedAdder`. |
| `IllegalAccessError` | Bytecode tham chiếu thành viên không thể truy cập từ ngữ cảnh thực thi | Rà soát access flags, package/module, visibility và quy tắc JVM linking. |
| `IllegalArgumentException` lúc xây dựng | Cấu trúc không biểu diễn được, tên/descriptor/label không hợp lệ, hoặc vấn đề nhất quán nghiêm trọng | Dùng descriptor type-safe, kiểm tra labels/flags và xem chỗ báo lỗi; không tạo bytecode bằng chuỗi tùy tiện. |
| JVM chạy được nhưng trả kết quả sai | Bytecode hợp lệ về cấu trúc nhưng sai logic | Thêm test hành vi cho đầu vào thường, biên, ngoại lệ; bytecode verifier không kiểm chứng nghiệp vụ. |
| Không tìm được `main` | Thiếu `ACC_PUBLIC` hoặc `ACC_STATIC`, hoặc descriptor của `main` không phải `([Ljava/lang/String;)V` cho launcher truyền thống | Sinh đúng `public static void main(String[])` rồi chạy lại. |

## 9. Lưu ý về tính tương thích, hiệu năng và bảo trì

### 9.1. Phân biệt JDK chạy trình sinh và class file đầu ra

Chạy chương trình sinh bằng JDK 25/26 **không có nghĩa** class file phải mang major 69/70. `ClassBuilder.withVersion(ClassFile.JAVA_24_VERSION, 0)` chỉ định **định dạng class file đầu ra Java 24**; kiểm tra bằng `javap -verbose`. Ngược lại, biên dịch `GenerateAdder.java` bằng `javac --release 24` chỉ đặt đích cho **chính lớp GenerateAdder**, không tự động áp dụng cho các mảng byte `ClassFile.build(...)` tạo sau khi chạy.

Để nhắm JVM Java 24, hãy giới hạn cả **class file format, instruction và các API mà bytecode tham chiếu**; kiểm thử trên JDK 24 thật. Nếu sinh class từ JDK mới hơn, không mặc định dùng các tính năng mới không được Java 24 hỗ trợ dù đầu ra ghi `major 68`.

### 9.2. Khi nào chọn API thay vì `javac`?

- Chọn **`javac`** để biên dịch mã nguồn Java thông thường và xây ứng dụng điển hình.
- Chọn **Class-File API** khi cần dựng class động, phân tích/biến đổi class hiện có hoặc tạo bytecode cho framework, tooling, instrumentation.
- Với bài toán chỉ cần reflection, method handles hoặc gọi API có sẵn, chưa chắc cần tạo class mới; ưu tiên cách đơn giản nhất có thể kiểm thử và bảo trì.
- Nếu đã có thư viện thao tác bytecode, đánh giá khả năng chuyển đổi và các tính năng đặc thù trước khi thay toàn bộ. API chuẩn trong JDK giảm một phần rủi ro khi phụ thuộc vào cấu trúc classfile thay đổi giữa các bản JDK, nhưng không tự chuyển logic thư viện ngoài.

### 9.3. Sinh class không đồng nghĩa có thể load class tùy ý

Đừng tự nạp class từ `byte[]` không đáng tin cậy rồi thực thi trong cùng ứng dụng mà không có biện pháp cô lập và kiểm tra phù hợp. `ClassFile.verify` chỉ là một phần của quy trình kiểm tra. Nếu cần sinh mã trong production, còn phải quản lý namespace, class loader, quyền truy cập, số lượng class đã nạp, tiêu thụ bộ nhớ và vòng đời của các class động.

### 9.4. Stack maps và control flow phức tạp

Khi có `if/else`, vòng lặp, nhánh ngoại lệ, bảng chuyển hoặc mã sinh từ nhiều block, việc giữ đúng operand stack và nhãn nhảy khó hơn rất nhiều so với ví dụ `add`. API có `CodeBuilder.block(...)`, label APIs, các tùy chọn liên quan đến stack map frames và class hierarchy resolution. **Không tự ghi stack-map bytes bằng giả định thủ công** khi đã có builder xử lý chúng; kiểm tra cấu hình resolver nếu class đích tham chiếu các kiểu chỉ có trong classloader đặc biệt.

## 10. Bài tập tự kiểm tra và checklist

1. **Đổi hằng số:** Trong `main` được sinh, thay `iconst_2()` và `iconst_3()` bằng `iconst_4()` và `iconst_5()`. Dự đoán đầu ra **9**; chạy `java -cp out demo.GeneratedAdder` để xác nhận.
2. **Tạo một phương thức mới:** Dùng `withMethodBody("five", MethodTypeDesc.of(CD_int), ACC_PUBLIC | ACC_STATIC, code -> code.iconst_5().ireturn())`; chạy `javap -p -c` và xác nhận có phương thức `five()`. Lưu ý chỉ tạo phương thức chưa tự làm `main` gọi nó.
3. **Thử lỗi stack:** Tạm bỏ `iload(1)` trong `add`; quan sát chỗ build/verify hoặc JVM báo lỗi và khôi phục. Không chạy bytecode lỗi trên môi trường production.
4. **Đổi tên gói:** Đổi class thành `ClassDesc.of("school.math.Adder")` và lưu thành `out/school/math/Adder.class`; chạy `java -cp out school.math.Adder`.
5. **Đổi target:** Khi dùng JDK 25, sinh major 68 và kiểm tra bằng `javap -verbose`; nhắc lại vì sao `--release 24` của generator và `withVersion(...)` của class sinh ra là hai cấu hình khác nhau.

**Checklist hoàn thành:**

- [ ] Đang dùng JDK hỗ trợ Class-File API **Java 24+**, không bật preview khi chỉ sử dụng API này.
- [ ] Phân biệt vai trò `ClassFile`, `ClassBuilder`, `MethodBuilder`, `CodeBuilder`.
- [ ] Viết chính xác `ClassDesc`/`MethodTypeDesc`, method flags, constructor và `main`.
- [ ] Hiểu thứ tự operand stack và sự khác nhau giữa `ireturn()` với `return_()`.
- [ ] Sinh được `out/demo/GeneratedAdder.class`, `verify` không có lỗi và `javap` báo major **68**.
- [ ] Chạy lớp sinh ra in **5** bằng JVM Java 24.
- [ ] Khi nâng lên JDK mới, kiểm tra lại API, class file target và runtime thực tế.

## Tài liệu chính thức

- [OpenJDK — JEP 484: Class-File API](https://openjdk.org/jeps/484): tính năng được chuẩn hóa trong Java 24.
- [Oracle Java SE 24 — `java.lang.classfile` package](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/package-summary.html): kiến trúc model/builder, ví dụ sinh constructor và `main`, cách kiểm tra classfile.
- [Oracle Java SE 24 — `ClassFile`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/ClassFile.html): `of`, `build`, `buildTo`, `parse`, `verify` và các hằng class version.
- [Oracle Java SE 24 — `ClassBuilder`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/ClassBuilder.html): `withVersion`, `withFlags`, `withSuperclass`, `withMethod`, `withMethodBody`.
- [Oracle Java SE 24 — `MethodBuilder`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/MethodBuilder.html) và [`CodeBuilder`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/CodeBuilder.html): tạo `Code` attribute và các instruction của JVM.
- [Oracle Java SE 26 — `java.lang.classfile` package](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/classfile/package-summary.html): đối chiếu việc duy trì API trên JDK mới hơn.
