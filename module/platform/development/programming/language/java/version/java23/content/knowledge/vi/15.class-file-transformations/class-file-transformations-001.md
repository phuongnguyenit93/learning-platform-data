# ClassBuilder, MethodBuilder và CodeBuilder

Bài này trình bày ba builder cốt lõi của Class-File API: **ClassBuilder**, **MethodBuilder** và **CodeBuilder**. Chúng tạo thành một chuỗi từ cấu trúc lớp đến từng lệnh bytecode, giúp sinh mới hoặc tái tạo một file .class bằng API chuẩn của JDK.

Trong phạm vi module JAVA_VERSION_JAVA23, điểm cần phân biệt là trạng thái phiên bản: Class-File API từng ở giai đoạn preview trong JDK 22 và JDK 23; JEP 484 đã đưa API này thành tính năng chính thức từ JDK 24. Vì vậy, ví dụ trong bài dùng API ổn định của JDK 24 trở lên và đối chiếu theo tài liệu Java SE 26. Mã mới trên JDK 24+ không cần bật preview.

## 1. Vị trí của ba builder trong Class-File API

Class-File API nằm trong module **java.base**, với các package chính:

- **java.lang.classfile**: mô hình lớp, phương thức, builder và các phép biến đổi.
- **java.lang.classfile.attribute**: mô hình các attribute trong class file.
- **java.lang.classfile.constantpool**: các entry của constant pool.
- **java.lang.classfile.instruction**: mô hình các lệnh bytecode.

API hỗ trợ ba công việc liên quan trực tiếp đến file .class:

1. **Đọc:** **ClassFile.parse(...)** phân tích byte array hoặc đường dẫn thành **ClassModel**.
2. **Sinh:** **ClassFile.build(...)** hoặc **buildTo(...)** tạo class file mới thông qua các builder.
3. **Biến đổi:** các transform nhận model hiện có, giữ lại, bỏ hoặc thay thế những thành phần cần xử lý.

Các model và element biểu diễn nội dung class file ở phía đọc. Chúng là các cấu trúc bất biến. Các builder nhận element hoặc callback ở phía ghi để tạo cấu trúc mới.

### Luồng builder

~~~mermaid
flowchart TD
    A["ClassFile.of().build(...)"] --> B["ClassBuilder"]
    B --> C["withMethod(...)"]
    C --> D["MethodBuilder"]
    D --> E["withCode(...)"]
    E --> F["CodeBuilder"]
    F --> G["Các lệnh JVM và control flow"]
    G --> H["byte[] của file .class"]
~~~

Ba builder có phạm vi khác nhau:

| Builder | Phạm vi chịu trách nhiệm | Cách nhận builder |
|---|---|---|
| **ClassBuilder** | Header của lớp, access flags, superclass, interfaces, fields và methods | Callback truyền vào **ClassFile.build(...)** |
| **MethodBuilder** | Các thành phần của một method, access flags, attributes và phần code | Callback truyền vào **ClassBuilder.withMethod(...)** |
| **CodeBuilder** | Nội dung Code attribute: lệnh bytecode, nhãn, nhánh, vùng try/catch và thông tin local variable | Callback truyền vào **MethodBuilder.withCode(...)** |

Không cần và không nên tự tạo các builder bằng constructor. API cung cấp builder trong callback phù hợp với cấp cấu trúc đang được xây dựng. Các lời gọi thường trả lại chính builder để có thể nối chuỗi.

## 2. ClassBuilder: xây dựng cấu trúc lớp

**ClassBuilder** đại diện cho toàn bộ một class file. Nó được cung cấp bởi **ClassFile.build(...)** hoặc **ClassFile.buildTo(...)**.

Ví dụ khung tạo lớp:

~~~java
ClassFile classFile = ClassFile.of();

byte[] bytes = classFile.build(
        ClassDesc.of("demo.Greeting"),
        classBuilder -> classBuilder
                .withFlags(ClassFile.ACC_PUBLIC)
                .withSuperclass(CD_Object)
);
~~~

Tham số đầu tiên của **build** là **ClassDesc** mô tả tên lớp. Callback nhận **ClassBuilder** để khai báo nội dung của lớp. Kết quả của **build** là byte array chứa class file.

Các thao tác thường dùng:

- **withFlags(...)**: đặt access flags của lớp, chẳng hạn **ACC_PUBLIC**, **ACC_FINAL** hoặc **ACC_INTERFACE**.
- **withSuperclass(...)**: khai báo lớp cha.
- **withInterfaces(...)** hoặc **withInterfaceSymbols(...)**: khai báo các interface được triển khai.
- **withField(...)**: thêm field; callback có thể nhận **FieldBuilder** để khai báo thêm attribute.
- **withMethod(...)**: thêm method và cung cấp **MethodBuilder** để cấu hình method.
- **withMethodBody(...)**: thêm method khi chỉ cần khai báo flags và phần thân code; callback nhận thẳng **CodeBuilder**.
- **withVersion(major, minor)**: đặt phiên bản class file nếu cần kiểm soát khả năng tương thích.
- **transformField(...)** và **transformMethod(...)**: thêm field hoặc method được biến đổi từ model hiện có.

Có hai cách thêm method đáng chú ý:

**Dùng withMethod(...)** khi cần cấu hình method ở cấp **MethodBuilder**, ví dụ thêm hoặc biến đổi các attribute ngoài phần thân code.

**Dùng withMethodBody(...)** khi method chỉ cần access flags và code. Cách này rút gọn một tầng callback vì **ClassBuilder** cung cấp trực tiếp **CodeBuilder**.

Nếu không cần kiểm soát constant pool ở mức thấp, overload nhận **ClassDesc** thường là điểm bắt đầu phù hợp. Overload nhận **ClassEntry** và **ConstantPoolBuilder** dành cho trường hợp cần kiểm soát cách tạo hoặc chia sẻ constant pool.

## 3. MethodBuilder: xây dựng một phương thức

**MethodBuilder** đại diện cho một method trong class file. Thông thường, builder này được nhận từ **ClassBuilder.withMethod(...)**:

~~~java
classBuilder.withMethod(
        "calculate",
        MethodTypeDesc.of(CD_int, CD_int, CD_int),
        ClassFile.ACC_PUBLIC | ClassFile.ACC_STATIC,
        methodBuilder -> methodBuilder
                .withCode(codeBuilder -> codeBuilder
                        .iload(0)
                        .iload(1)
                        .iadd()
                        .ireturn())
);
~~~

Trong lời gọi trên:

- Tên method là **calculate**.
- **MethodTypeDesc** mô tả method nhận hai tham số **int** và trả về **int**.
- **ACC_PUBLIC | ACC_STATIC** xác định method là public và static.
- Callback nhận **MethodBuilder**; **withCode(...)** tiếp tục cung cấp **CodeBuilder** để phát sinh lệnh.

Tên và descriptor của method được truyền vào **withMethod(...)**. **MethodBuilder** chịu trách nhiệm tích hợp các thành phần của method, chứ không phải nơi đặt lại tên hoặc descriptor.

Các thao tác quan trọng:

- **withCode(...)**: xây dựng phần thân method.
- **withFlags(...)**: đặt các access flags của method.
- **transformCode(codeModel, codeTransform)**: tạo phần thân bằng cách áp dụng transform lên code của một method khác.
- **with(...)** hoặc **transform(...)**: tích hợp element hoặc biến đổi các thành phần method ở mức tổng quát.

**Lưu ý về ACC_STATIC:** trạng thái static phải được xác định ngay trong **methodFlags** của **withMethod(...)**. Sau khi builder được tạo, **MethodBuilder.withFlags(...)** không cho phép thay đổi bit **ACC_STATIC**. Vì vậy, hãy quyết định method là static hay instance method trước khi tạo builder.

Method abstract hoặc native không có Code attribute. Với các method đó, không gọi **withCode(...)**; chỉ khai báo flags và các thành phần cần thiết.

## 4. CodeBuilder: phát sinh bytecode của method

**CodeBuilder** xây dựng Code attribute, tức chuỗi lệnh JVM mà method sẽ thực thi. Đây là tầng thao tác trực tiếp nhất trong ba builder.

Các method của **CodeBuilder** thường có tên gần với mnemonic trong JVM Specification. Ví dụ:

| Lời gọi | Ý nghĩa |
|---|---|
| **aload(0)** | Đưa reference ở local slot 0 lên operand stack |
| **iload(0)** | Đưa giá trị int ở local slot 0 lên operand stack |
| **ldc("text")** | Đưa hằng số lên operand stack |
| **getstatic(owner, name, type)** | Đọc static field |
| **invokevirtual(owner, name, type)** | Gọi instance method theo cơ chế virtual dispatch |
| **invokestatic(owner, name, type)** | Gọi static method |
| **invokespecial(owner, name, type)** | Gọi constructor hoặc method cần cơ chế invokespecial |
| **iadd()** | Cộng hai giá trị int trên operand stack |
| **ireturn()** | Trả về một giá trị int |
| **return_()** | Kết thúc method có kiểu trả về void |

Các lời gọi nối tiếp nhau theo đúng thứ tự phát sinh bytecode. Thứ tự element trong **CodeBuilder** có ý nghĩa trực tiếp với kết quả cuối cùng; đổi thứ tự có thể làm thay đổi ngữ nghĩa hoặc khiến bytecode không hợp lệ.

### Operand stack và local variable

Khi viết bytecode, cần theo dõi hai vùng dữ liệu của mỗi method:

- **Operand stack:** nơi các lệnh nạp toán hạng, tính toán, gọi method và trả kết quả lấy hoặc đặt giá trị.
- **Local variable array:** nơi lưu **this** và các tham số hoặc biến cục bộ theo slot.

Với instance method, slot 0 thường dành cho **this**; tham số đầu tiên bắt đầu ở slot 1. Với static method, tham số đầu tiên bắt đầu ở slot 0. Giá trị **long** và **double** chiếm hai slot. Không nên giả định chỉ số slot của tham số luôn bằng vị trí tham số.

**CodeBuilder.parameterSlot(index)** giúp lấy slot của tham số theo đúng quy tắc có xét receiver và kiểu hai slot. **allocateLocal(TypeKind)** cấp slot mới cho biến cục bộ được thêm vào khi sinh hoặc biến đổi method. Các lệnh **loadLocal(...)** và **storeLocal(...)** hỗ trợ thao tác theo **TypeKind** khi không muốn chọn mnemonic cụ thể.

### Nhánh, label và vùng xử lý ngoại lệ

Với control flow, **CodeBuilder** cung cấp các cách diễn đạt ở mức cao hơn việc tự nối từng nhánh:

- **ifThen(...)** và **ifThenElse(...)**: tạo cấu trúc rẽ nhánh.
- **block(...)**: tạo một khối code có label đầu và cuối.
- **trying(...)**: tạo cấu trúc try/catch và các handler.
- **branch(opcode, label)** hoặc các lệnh như **goto_(label)**: phát sinh nhánh tới vị trí được đánh dấu.

**Label** đánh dấu một vị trí trong chuỗi lệnh. Có thể lấy label từ **startLabel()** hoặc **endLabel()**, hoặc tạo bằng **newLabel()** rồi gắn vị trí bằng **labelBinding(...)**. Một label chưa gắn vị trí hoặc bị gắn nhiều lần sẽ làm quá trình xây dựng thất bại. Label được đọc từ model cũ cũng không tự động trở thành label đã gắn trong builder mới.

Với **Opcode** được import từ **java.lang.classfile.Opcode**, ví dụ tạo method kiểm tra một số nguyên có dương hay không:

~~~java
classBuilder.withMethod(
        "isPositive",
        MethodTypeDesc.of(CD_boolean, CD_int),
        ClassFile.ACC_PUBLIC | ClassFile.ACC_STATIC,
        methodBuilder -> methodBuilder.withCode(codeBuilder -> codeBuilder
                .iload(0)
                .ifThenElse(
                        Opcode.IFGT,
                        thenCode -> thenCode.iconst_1().ireturn(),
                        elseCode -> elseCode.iconst_0().ireturn()
                ))
);
~~~

Lệnh **iload(0)** đưa tham số lên stack. **ifThenElse(Opcode.IFGT, ...)** kiểm tra giá trị đó lớn hơn 0 hay không, sau đó phát sinh một trong hai nhánh. Nhánh đúng trả về 1, nhánh sai trả về 0. Cách này giúp mô tả cấu trúc rẽ nhánh rõ ràng trong khi API chịu trách nhiệm tạo các label và lệnh nhảy cần thiết.

## 5. Ví dụ hoàn chỉnh: sinh lớp Greeting

Ví dụ sau tạo class **demo.Greeting** có constructor mặc định và method **main**. Class file được đặt ở phiên bản Java 24 để có thể chạy trên JDK 24 trở lên.

~~~java
import java.lang.classfile.ClassFile;
import java.lang.constant.ClassDesc;
import java.lang.constant.MethodTypeDesc;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;

import static java.lang.constant.ConstantDescs.*;

public class GenerateGreeting {

    public static void main(String[] args) throws Exception {
        ClassFile classFile = ClassFile.of();

        ClassDesc systemType = ClassDesc.of("java.lang.System");
        ClassDesc printStreamType = ClassDesc.of("java.io.PrintStream");

        MethodTypeDesc mainDescriptor =
                MethodTypeDesc.of(CD_void, CD_String.arrayType());
        MethodTypeDesc printlnDescriptor =
                MethodTypeDesc.of(CD_void, CD_String);

        byte[] classBytes = classFile.build(
                ClassDesc.of("demo.Greeting"),
                classBuilder -> classBuilder
                        .withVersion(ClassFile.JAVA_24_VERSION, 0)
                        .withFlags(ClassFile.ACC_PUBLIC)
                        .withSuperclass(CD_Object)
                        .withMethod(
                                INIT_NAME,
                                MTD_void,
                                ClassFile.ACC_PUBLIC,
                                methodBuilder -> methodBuilder.withCode(codeBuilder ->
                                        codeBuilder
                                                .aload(0)
                                                .invokespecial(
                                                        CD_Object,
                                                        INIT_NAME,
                                                        MTD_void)
                                                .return_())
                        )
                        .withMethod(
                                "main",
                                mainDescriptor,
                                ClassFile.ACC_PUBLIC | ClassFile.ACC_STATIC,
                                methodBuilder -> methodBuilder.withCode(codeBuilder ->
                                        codeBuilder
                                                .getstatic(
                                                        systemType,
                                                        "out",
                                                        printStreamType)
                                                .ldc("Hello from Class-File API")
                                                .invokevirtual(
                                                        printStreamType,
                                                        "println",
                                                        printlnDescriptor)
                                                .return_())
                        )
        );

        List<VerifyError> errors = classFile.verify(classBytes);
        if (!errors.isEmpty()) {
            throw new IllegalStateException(
                    "Class file verification failed: " + errors);
        }

        Path output = Path.of("out", "demo", "Greeting.class");
        Files.createDirectories(output.getParent());
        Files.write(output, classBytes);
    }
}
~~~

Trong ví dụ:

1. **ClassFile.of()** tạo context với các option mặc định.
2. **build(...)** bắt đầu tạo lớp và cung cấp **ClassBuilder**.
3. **withVersion(...)**, **withFlags(...)** và **withSuperclass(...)** thiết lập thông tin lớp.
4. **withMethod(...)** tạo constructor và **main**; mỗi callback nhận một **MethodBuilder**.
5. **withCode(...)** chuyển sang tầng **CodeBuilder** để phát sinh lệnh.
6. **verify(...)** kiểm tra class file và trả về danh sách **VerifyError**. Danh sách rỗng nghĩa là không tìm thấy lỗi verification.
7. **Files.write(...)** lưu byte array vào đường dẫn tương ứng với tên lớp.

Sau khi biên dịch và chạy chương trình tạo file, có thể chạy lớp vừa sinh bằng:

~~~shell
java -cp out demo.Greeting
~~~

Kết quả:

~~~text
Hello from Class-File API
~~~

Ví dụ thể hiện rõ vai trò của từng builder: **ClassBuilder** định nghĩa lớp, **MethodBuilder** định nghĩa từng method, còn **CodeBuilder** tạo các lệnh bên trong method.

## 6. Dùng builder trong quá trình biến đổi class file

Ba builder cũng là đích nhận kết quả của các phép biến đổi, không chỉ dùng để tạo lớp hoàn toàn mới.

Quy trình thường gặp:

1. Dùng **ClassFile.parse(...)** đọc byte array thành **ClassModel**.
2. Chọn class, method hoặc code model cần thay đổi.
3. Dùng **ClassFile.transformClass(...)**, **ClassBuilder.transformMethod(...)** hoặc **MethodBuilder.transformCode(...)** để áp dụng transform ở đúng cấp.
4. Builder tương ứng nhận các element được giữ lại, bỏ đi hoặc thay thế.
5. Lấy byte array mới, kiểm tra và ghi ra file hoặc chuyển cho bước xử lý tiếp theo.

Các cấp transform tương ứng với cấu trúc cần sửa:

| Phạm vi biến đổi | API liên quan |
|---|---|
| Toàn bộ class | **ClassFile.transformClass(...)**, **ClassTransform** |
| Field hoặc method trong class | **ClassBuilder.transformField(...)**, **ClassBuilder.transformMethod(...)** |
| Code của một method | **MethodBuilder.transformCode(...)**, **CodeTransform** |

Nếu chỉ chèn một vài lệnh vào code hiện có, nên tận dụng **CodeModel** và **CodeTransform** để giữ các instruction hoặc metadata không liên quan. Khi cần thêm local slot, hãy cấp phát slot phù hợp và tránh ghi đè lên slot đang được method gốc sử dụng.

## 7. Các điểm cần kiểm tra khi sử dụng

**Descriptor phải khớp với bytecode.** **ClassDesc** mô tả kiểu lớp hoặc kiểu field; **MethodTypeDesc** mô tả kiểu trả về và danh sách tham số của method. Nên ưu tiên các descriptor này thay vì tự ghép chuỗi descriptor JVM. Ví dụ, **ClassDesc.of("java.lang.String")** mô tả String và **CD_String.arrayType()** mô tả mảng String. Descriptor dạng biểu tượng giúp API chọn cách ghi phù hợp vào constant pool và kiểm tra định dạng ngay khi tạo descriptor.

**Access flags phải nhất quán.** Method static cần có **ACC_STATIC** ngay trong lời gọi **withMethod(...)**. Kiểu method, descriptor, access flags và phần code phải tương thích với nhau. Method có kiểu trả về khác void cần lệnh return phù hợp; constructor phải khởi tạo superclass trước khi sử dụng instance theo đúng quy tắc JVM.

**Operand stack phải cân bằng theo từng đường thực thi.** Mỗi lệnh tiêu thụ hoặc tạo giá trị trên stack. Các nhánh hợp lệ cần có trạng thái stack tương thích tại điểm hợp nhất. Việc gọi sai lệnh load, invoke hoặc return có thể tạo class file không vượt qua bước verification.

**Label phải được gắn đúng.** Nhánh, exception handler và một số metadata tham chiếu tới label. Label dùng để phát sinh class file mới phải được gắn vào đúng **CodeBuilder**; không tái sử dụng một label theo cách khiến nó được gắn nhiều lần.

**Phiên bản class file phải phù hợp với runtime đích.** Nếu tạo class file bằng JDK mới nhưng triển khai trên runtime cũ hơn, hãy đặt major version phù hợp bằng **withVersion(...)**. Chỉ đặt phiên bản thấp hơn khi các cấu trúc và bytecode được sinh thực sự tương thích với phiên bản đó.

**Stack map frame và class hierarchy cần được xử lý đúng.** Mặc định, **ClassFile.StackMapsOption.STACK_MAPS_WHEN_REQUIRED** cho phép API tái sử dụng stack map tương thích hoặc sinh stack map khi cần. Quá trình sinh có thể thất bại nếu code có cấu trúc không thể xác định trạng thái stack hợp lệ, chẳng hạn code không thể tới được. Với class tham chiếu tới kiểu nằm ngoài class path của system class loader, cần cân nhắc cấu hình **ClassHierarchyResolver** phù hợp thay vì phụ thuộc vào resolver mặc định.

**Verification không thay thế kiểm thử runtime.** **ClassFile.verify(...)** hữu ích để phát hiện lỗi verification trong class file. Sau đó vẫn cần kiểm thử việc load và thực thi lớp trong đúng class loader, module và môi trường triển khai, bởi các vấn đề liên kết hoặc phụ thuộc runtime có thể chỉ xuất hiện khi lớp được nạp hoặc chạy.

## 8. Khi nào chọn từng builder?

- Chọn **ClassBuilder** khi cần tạo lớp mới, thêm field hoặc method, đặt superclass/interface, hoặc ghép các thành phần được biến đổi vào class file.
- Chọn **MethodBuilder** khi cần tạo một method với descriptor và flags cụ thể, thêm hoặc xử lý attribute của method, hoặc thay code của method hiện có.
- Chọn **CodeBuilder** khi cần viết instruction, điều khiển operand stack, thao tác local variable, tạo nhánh, label hoặc exception handler.
- Chọn **withMethodBody(...)** khi method chỉ cần flags và code; chọn **withMethod(...)** khi cần kiểm soát method thông qua **MethodBuilder**.

Có thể xem ba builder như ba cấp độ của cùng một cấu trúc: lớp chứa các method, method chứa code, và code chứa chuỗi lệnh JVM. Chọn đúng cấp giúp phần sinh hoặc biến đổi class file tập trung vào đúng phạm vi cần thay đổi.

## Tài liệu tham khảo

- [JEP 466 — Class-File API (Second Preview)](https://openjdk.org/jeps/466)
- [JEP 484 — Class-File API](https://openjdk.org/jeps/484)
- [Package java.lang.classfile — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/classfile/package-summary.html)
- [ClassBuilder — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/classfile/ClassBuilder.html)
- [MethodBuilder — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/classfile/MethodBuilder.html)
- [CodeBuilder — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/classfile/CodeBuilder.html)
- [ClassFile — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/classfile/ClassFile.html)
- [ClassFile.StackMapsOption — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/classfile/ClassFile.StackMapsOption.html)

