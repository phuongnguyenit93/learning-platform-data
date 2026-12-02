# Tạo lớp, phương thức và mã lệnh đơn giản

**Class-File API** là API chuẩn của Java để đọc, tạo và biến đổi Java class file trực tiếp từ chương trình Java. API nằm trong package **java.lang.classfile** thuộc module **java.base**, được chuẩn hóa từ Java 24 theo JEP 484. Với JDK 24 trở lên, có thể dùng API này mà không cần bật preview hoặc thêm thư viện bytecode bên ngoài.

Java 22 giới thiệu API dưới dạng preview lần đầu (JEP 457), Java 23 là preview lần hai (JEP 466), và Java 24 hoàn thiện API. Vì vậy, mã thử nghiệm viết theo preview của Java 22/23 cần được chuyển sang chữ ký API cuối cùng trước khi dùng trong ứng dụng hiện đại. Bài này tập trung vào việc tạo một class file có field, constructor, method và một số lệnh bytecode cơ bản.

## 1. Class file là gì?

Trình biên dịch javac chuyển mã nguồn Java thành class file. JVM đọc class file để nạp lớp, liên kết kiểu và thực thi bytecode.

Một class file chứa nhiều phần:

| Thành phần | Vai trò |
|---|---|
| Magic number | Nhận diện định dạng class file bằng giá trị 0xCAFEBABE |
| Version | Major/minor version, xác định phiên bản định dạng class file |
| Constant pool | Chứa hằng số, tên lớp, tên field, tên method, descriptor và các tham chiếu |
| Access flags | Mô tả lớp là public, final, interface, abstract... |
| This class / super class | Tên lớp hiện tại và lớp cha |
| Fields | Khai báo field cùng kiểu và access flags |
| Methods | Khai báo constructor và method |
| Attributes | Metadata như Code, Signature, SourceFile, annotation và debug information |

Phần Code của một method chứa các instruction mà JVM thực thi. Ví dụ, phép cộng hai số nguyên thường được biểu diễn bằng các lệnh tải biến cục bộ, iadd và ireturn.

Class-File API thao tác trên cấu trúc class file này. Nó không biên dịch mã nguồn Java và cũng không tự động nạp class vào JVM. Sau khi tạo byte array hoặc ghi file .class, chương trình có thể kiểm tra, lưu trữ, biến đổi hoặc nạp lớp bằng class loader.

## 2. Trạng thái phiên bản và package

| JDK | JEP | Trạng thái Class-File API |
|---|---|---|
| Java 22 | JEP 457 | Preview lần đầu |
| Java 23 | JEP 466 | Preview lần hai |
| Java 24 | JEP 484 | API chính thức, ổn định |
| Java 25–27 | — | Tiếp tục là API ổn định trong java.lang.classfile |

Từ Java 24, các kiểu ClassFile, ClassBuilder, MethodBuilder, CodeBuilder và những model liên quan không còn là preview API. Không cần --enable-preview, --add-exports hoặc module incubator để sử dụng.

Ví dụ trong bài dùng JDK 24+ và API cuối cùng. Không sao chép nguyên mã nguồn preview từ JDK 22/23 vì trong quá trình hoàn thiện, một số kiểu và phương thức đã được đổi tên, di chuyển hoặc loại bỏ.

## 3. Mô hình chính: ClassFile, Builder và Model

Class-File API có hai nhóm abstraction chính:

- **Builder** dùng để tạo class file hoặc một phần của nó.
- **Model** dùng để đọc và duyệt một class file đã tồn tại.

| Kiểu API | Nhiệm vụ |
|---|---|
| ClassFile | Context để build, parse, verify và transform class file |
| ClassBuilder | Khai báo flags, superclass, field và method của lớp |
| FieldBuilder | Tạo field và metadata liên quan |
| MethodBuilder | Tạo method, flags và các attribute của method |
| CodeBuilder | Tạo các instruction theo thứ tự để hình thành method body |
| ClassModel | Mô hình đọc của toàn bộ class file |
| MethodModel | Mô hình đọc của một method |
| CodeModel | Mô hình đọc các instruction trong Code attribute |

Các builder được API cung cấp qua callback. Không cần tự khởi tạo ClassBuilder, MethodBuilder hoặc CodeBuilder:

    ClassFile classFile = ClassFile.of();

    byte[] bytes = classFile.build(
            ClassDesc.of("demo.Simple"),
            classBuilder -> {
                classBuilder.withFlags(ClassFile.ACC_PUBLIC);
            });

ClassFile.of() tạo context với các option mặc định. build(...) nhận tên lớp dưới dạng ClassDesc và callback để cấu hình ClassBuilder; kết quả là byte array chứa class file.

Nếu muốn ghi trực tiếp ra file, dùng buildTo(Path, ClassDesc, Consumer<ClassBuilder>). Nếu đã có byte array, có thể dùng Files.write(...).

## 4. Dùng descriptor thay cho chuỗi mô tả thô

Class file lưu tên kiểu và method descriptor theo định dạng JVM. Thay vì tự nối chuỗi descriptor, API dùng các kiểu trong java.lang.constant:

- ClassDesc mô tả một kiểu class hoặc primitive.
- MethodTypeDesc mô tả kiểu trả về và danh sách tham số của method.
- ConstantDescs cung cấp các descriptor có sẵn như CD_int, CD_void, CD_Object, INIT_NAME và MTD_void.

Ví dụ:

    ClassDesc className = ClassDesc.of("demo.GeneratedMath");
    ClassDesc intType = ConstantDescs.CD_int;

    MethodTypeDesc noArgumentsReturnsInt =
            MethodTypeDesc.of(ConstantDescs.CD_int);

    MethodTypeDesc takesTwoIntsReturnsInt =
            MethodTypeDesc.of(
                    ConstantDescs.CD_int,
                    ConstantDescs.CD_int,
                    ConstantDescs.CD_int);

MethodTypeDesc.of(returnType, parameterTypes...) nhận kiểu trả về trước, sau đó là các kiểu tham số. Descriptor của method có hai tham số int và trả về int tương ứng với dạng JVM (II)I.

Sử dụng descriptor giúp API kiểm tra kiểu ngay khi tạo cấu trúc, giảm lỗi do gõ sai tên hoặc descriptor.

## 5. Ví dụ hoàn chỉnh: tạo lớp có field, constructor và method

Ta sẽ tạo class demo.GeneratedMath có cấu trúc tương đương mã Java:

    package demo;

    public class GeneratedMath {
        private int value;

        public GeneratedMath(int value) {
            this.value = value;
        }

        public int value() {
            return value;
        }

        public static int twice(int number) {
            return number * 2;
        }

        public static int add(int left, int right) {
            return left + right;
        }
    }

Class file được tạo trực tiếp bằng Class-File API:

    import java.lang.classfile.ClassFile;
    import java.lang.classfile.ClassModel;
    import java.lang.classfile.MethodModel;
    import java.lang.constant.ClassDesc;
    import java.lang.constant.ConstantDescs;
    import java.lang.constant.MethodTypeDesc;
    import java.util.List;

    public class GenerateMath {
        private static final ClassDesc GENERATED_MATH =
                ClassDesc.of("demo.GeneratedMath");

        public static void main(String[] args)
                throws ReflectiveOperationException {
            ClassFile classFile = ClassFile.of();

            byte[] classBytes = classFile.build(
                    GENERATED_MATH,
                    classBuilder -> classBuilder
                            .withVersion(ClassFile.JAVA_24_VERSION, 0)
                            .withFlags(
                                    ClassFile.ACC_PUBLIC | ClassFile.ACC_SUPER)
                            .withSuperclass(ConstantDescs.CD_Object)
                            .withField(
                                    "value",
                                    ConstantDescs.CD_int,
                                    ClassFile.ACC_PRIVATE)
                            .withMethodBody(
                                    ConstantDescs.INIT_NAME,
                                    MethodTypeDesc.of(
                                            ConstantDescs.CD_void,
                                            ConstantDescs.CD_int),
                                    ClassFile.ACC_PUBLIC,
                                    code -> code
                                            .aload(0)
                                            .invokespecial(
                                                    ConstantDescs.CD_Object,
                                                    ConstantDescs.INIT_NAME,
                                                    ConstantDescs.MTD_void)
                                            .aload(0)
                                            .iload(1)
                                            .putfield(
                                                    GENERATED_MATH,
                                                    "value",
                                                    ConstantDescs.CD_int)
                                            .return_())
                            .withMethodBody(
                                    "value",
                                    MethodTypeDesc.of(ConstantDescs.CD_int),
                                    ClassFile.ACC_PUBLIC,
                                    code -> code
                                            .aload(0)
                                            .getfield(
                                                    GENERATED_MATH,
                                                    "value",
                                                    ConstantDescs.CD_int)
                                            .ireturn())
                            .withMethodBody(
                                    "twice",
                                    MethodTypeDesc.of(
                                            ConstantDescs.CD_int,
                                            ConstantDescs.CD_int),
                                    ClassFile.ACC_PUBLIC | ClassFile.ACC_STATIC,
                                    code -> code
                                            .iload(0)
                                            .iconst_2()
                                            .imul()
                                            .ireturn())
                            .withMethodBody(
                                    "add",
                                    MethodTypeDesc.of(
                                            ConstantDescs.CD_int,
                                            ConstantDescs.CD_int,
                                            ConstantDescs.CD_int),
                                    ClassFile.ACC_PUBLIC | ClassFile.ACC_STATIC,
                                    code -> code
                                            .iload(0)
                                            .iload(1)
                                            .iadd()
                                            .ireturn()));

            List<VerifyError> errors = classFile.verify(classBytes);
            if (!errors.isEmpty()) {
                throw new IllegalStateException(errors.toString());
            }

            class ByteArrayLoader extends ClassLoader {
                Class<?> define(byte[] bytes) {
                    return defineClass(
                            "demo.GeneratedMath",
                            bytes,
                            0,
                            bytes.length);
                }
            }

            Class<?> generatedClass =
                    new ByteArrayLoader().define(classBytes);
            Object instance =
                    generatedClass.getConstructor(int.class).newInstance(21);

            System.out.println("value = "
                    + generatedClass.getMethod("value").invoke(instance));
            System.out.println("twice(21) = "
                    + generatedClass.getMethod("twice", int.class)
                            .invoke(null, 21));
            System.out.println("add(21, 5) = "
                    + generatedClass.getMethod("add", int.class, int.class)
                            .invoke(null, 21, 5));

            inspectMethods(classFile, classBytes);
        }

        private static void inspectMethods(
                ClassFile classFile,
                byte[] classBytes) {
            ClassModel model = classFile.parse(classBytes);

            for (MethodModel method : model.methods()) {
                System.out.println(
                        method.methodName().stringValue()
                                + method.methodType().stringValue());

                method.code().ifPresent(code ->
                        code.forEach(element ->
                                System.out.println("    " + element)));
            }
        }
    }

Kết quả mong đợi:

    value = 21
    twice(21) = 42
    add(21, 5) = 26

Đây là một ví dụ dùng JDK 24+; class file được đặt phiên bản Java 24 bằng JAVA_24_VERSION (major version 68). Khi cần chạy trên runtime cũ hơn, phải chọn major version phù hợp với runtime đích và chỉ dùng các cấu trúc bytecode mà phiên bản đó hỗ trợ.

## 6. Đọc từng phần của ví dụ

### Tạo context và tên lớp

    ClassFile classFile = ClassFile.of();
    ClassDesc className = ClassDesc.of("demo.GeneratedMath");

ClassFile giữ các option liên quan tới quá trình đọc và tạo class file. ClassDesc mô tả tên lớp theo dạng tên nhị phân có package; API tự chuyển đổi sang dạng nội bộ trong constant pool khi ghi.

### Thiết lập version và access flags

    .withVersion(ClassFile.JAVA_24_VERSION, 0)
    .withFlags(ClassFile.ACC_PUBLIC | ClassFile.ACC_SUPER)
    .withSuperclass(ConstantDescs.CD_Object)

withVersion(major, minor) chọn phiên bản định dạng class file. Ví dụ chọn major version của Java 24 để lớp sinh ra không yêu cầu định dạng mới hơn.

withFlags(...) đặt access flags cho lớp. ACC_PUBLIC cho phép truy cập công khai; ACC_SUPER là flag thông dụng trên class file hiện đại. withSuperclass(...) khai báo lớp cha là java.lang.Object.

Không nên nhầm class file version với phiên bản API dùng để sinh class. Chương trình có thể chạy Class-File API trên JDK 27 nhưng tạo class file ở version Java 24 để tương thích với runtime Java 24.

### Tạo field

    .withField(
            "value",
            ConstantDescs.CD_int,
            ClassFile.ACC_PRIVATE)

withField(name, descriptor, flags) tạo field có tên value, kiểu int và access private. Với field cần thêm annotation, constant value hoặc attribute khác, dùng overload nhận callback FieldBuilder.

### Tạo constructor

Constructor trong class file là một method đặc biệt tên <init>. Nó không có kiểu trả về theo nghĩa Java source; descriptor JVM của constructor có tham số int là (I)V.

    .withMethodBody(
            ConstantDescs.INIT_NAME,
            MethodTypeDesc.of(
                    ConstantDescs.CD_void,
                    ConstantDescs.CD_int),
            ClassFile.ACC_PUBLIC,
            code -> code
                    .aload(0)
                    .invokespecial(
                            ConstantDescs.CD_Object,
                            ConstantDescs.INIT_NAME,
                            ConstantDescs.MTD_void)
                    .aload(0)
                    .iload(1)
                    .putfield(
                            GENERATED_MATH,
                            "value",
                            ConstantDescs.CD_int)
                    .return_())

Trong constructor instance:

- Slot 0 chứa this.
- Slot 1 chứa tham số value.
- aload(0) đẩy tham chiếu this lên operand stack.
- invokespecial(Object, <init>, ()V) gọi constructor của lớp cha.
- aload(0) và iload(1) chuẩn bị object reference và giá trị field.
- putfield(...) gán giá trị cho field value.
- return_() kết thúc constructor không trả kết quả.

Thứ tự instruction rất quan trọng. CodeBuilder ghi bytecode theo thứ tự các lời gọi; nó không tự hiểu ý định Java source để sắp xếp lại biểu thức.

### Tạo getter

    .withMethodBody(
            "value",
            MethodTypeDesc.of(ConstantDescs.CD_int),
            ClassFile.ACC_PUBLIC,
            code -> code
                    .aload(0)
                    .getfield(
                            GENERATED_MATH,
                            "value",
                            ConstantDescs.CD_int)
                    .ireturn())

Method value() không có tham số và trả về int. aload(0) tải this, getfield(...) đọc field, còn ireturn() trả giá trị int đang nằm trên operand stack.

### Tạo method static

    .withMethodBody(
            "twice",
            MethodTypeDesc.of(
                    ConstantDescs.CD_int,
                    ConstantDescs.CD_int),
            ClassFile.ACC_PUBLIC | ClassFile.ACC_STATIC,
            code -> code
                    .iload(0)
                    .iconst_2()
                    .imul()
                    .ireturn())

Method twice(int) là static nên slot 0 là tham số đầu tiên, không có this. Chuỗi lệnh:

| Instruction | Tác dụng |
|---|---|
| iload(0) | Đẩy tham số int lên operand stack |
| iconst_2() | Đẩy hằng số 2 lên stack |
| imul() | Lấy hai int ở đỉnh stack, nhân chúng và đẩy kết quả |
| ireturn() | Trả kết quả int |

Tương tự, add(int, int) tải hai tham số bằng iload(0) và iload(1), dùng iadd() rồi trả bằng ireturn().

## 7. Hai cách tạo method: withMethod và withMethodBody

ClassBuilder cung cấp hai cách thường dùng:

| API | Dùng khi |
|---|---|
| withMethod(name, methodType, flags, handler) | Cần cấu hình method builder và các attribute bổ sung như annotation hoặc exception metadata |
| withMethodBody(name, methodType, flags, codeHandler) | Chỉ cần access flags và bytecode body; API tạo CodeBuilder trực tiếp |

Với method đơn giản chỉ có mã lệnh, withMethodBody(...) ngắn gọn hơn. Nếu cần cấu hình thêm thông tin của method, dùng withMethod(...), sau đó gọi MethodBuilder.withCode(...).

## 8. Lưu class file ra đĩa

Nếu muốn ghi class file thay vì nạp trực tiếp từ byte array, có thể dùng:

Đoạn mã lưu file cần import java.nio.file.Files và java.nio.file.Path.

    Path output = Path.of("out/demo/GeneratedMath.class");
    Files.createDirectories(output.getParent());

    classFile.buildTo(
            output,
            GENERATED_MATH,
            classBuilder -> {
                // Cấu hình ClassBuilder giống ví dụ build(...)
            });

Hoặc dùng Files.write(output, classBytes) sau khi gọi build(...). Đường dẫn lưu nên khớp với tên nhị phân của lớp khi đặt file vào classpath, ví dụ demo/GeneratedMath.class.

Sau đó có thể kiểm tra bằng công cụ JDK:

    javap -v -c out/demo/GeneratedMath.class

javap -v hiển thị metadata và constant pool; javap -c hiển thị bytecode đã sinh. Đây là cách hữu ích để so sánh chuỗi instruction trong CodeBuilder với bytecode cuối cùng.

## 9. Đọc lại class file bằng ClassModel

Class-File API có thể đọc class file từ byte array hoặc từ Path:

    ClassModel model = classFile.parse(classBytes);

    for (FieldModel field : model.fields()) {
        System.out.println(
                "Field: " + field.fieldName().stringValue());
    }

    for (MethodModel method : model.methods()) {
        System.out.println(
                "Method: "
                        + method.methodName().stringValue()
                        + method.methodType().stringValue());
    }

ClassModel là mô hình bất biến mô tả class file. Có thể truy cập các thành phần bằng fields(), methods(), attributes() hoặc duyệt theo chuỗi ClassElement.

Method có body cung cấp Optional<CodeModel>:

    for (MethodModel method : model.methods()) {
        method.code().ifPresent(code -> {
            System.out.println("Code for " + method.methodName());
            code.forEach(System.out::println);
        });
    }

CodeModel chứa các CodeElement theo đúng thứ tự bytecode. Một số phần tử là instruction; một số phần tử khác là metadata hoặc pseudo-instruction liên quan tới debug information và label.

Class-File API đọc theo kiểu lazy: model có thể chưa giải mã toàn bộ nội dung class file ngay khi parse. Khi truy cập một phần tử, API mới phân tích phần cần thiết. Vì vậy, lỗi dữ liệu class file hỏng có thể xuất hiện ở accessor thay vì ngay tại lời gọi parse(...). Model lazy cũng không nên mặc định được chia sẻ đồng thời giữa các thread.

## 10. Kiểm tra class file trước khi sử dụng

Builder kiểm tra các giới hạn biểu diễn của định dạng, chẳng hạn kích thước bảng hoặc giá trị không nằm trong miền mà class file hỗ trợ. Tuy nhiên, không nên xem việc build(...) trả về byte array là bằng chứng rằng mọi chuỗi instruction đều đúng về mặt ngữ nghĩa.

ClassFile.verify(...) trả về danh sách lỗi xác minh:

    List<VerifyError> errors = classFile.verify(classBytes);

    if (errors.isEmpty()) {
        System.out.println("Class file verification passed");
    } else {
        errors.forEach(System.err::println);
    }

Ngoài API verify, hãy nạp lớp trong môi trường kiểm thử và gọi các method được tạo. JVM thực hiện kiểm tra bytecode khi nạp/liên kết lớp. Kiểm tra thực thi giúp phát hiện những lỗi mà việc đọc metadata hoặc kiểm tra cấu trúc chưa thể xác nhận.

Các lỗi thường gặp:

| Lỗi | Nguyên nhân | Cách xử lý |
|---|---|---|
| VerifyError | Operand stack, kiểu dữ liệu hoặc luồng điều khiển không hợp lệ | Kiểm tra thứ tự load/operator/return và các nhánh |
| NoSuchMethodError hoặc lỗi liên kết | Method reference trỏ tới tên hoặc descriptor không tồn tại | Đối chiếu MethodTypeDesc và chủ sở hữu method |
| NoSuchFieldError | getfield/putfield tham chiếu field sai | Kiểm tra tên, kiểu và class owner |
| ClassFormatError | Cấu trúc class file hoặc version không hợp lệ | Kiểm tra class version, flags và dữ liệu được tạo |
| IllegalArgumentException từ API | Đầu vào không biểu diễn được hoặc thao tác build gặp cấu trúc lỗi | Xem lại descriptor, flags, label và instruction |
| UnsupportedClassVersionError | Runtime thấp hơn class file version | Sinh class file ở version phù hợp với runtime đích |

## 11. Những điều cần nhớ khi viết bytecode

**Operand stack và local variable slots**

Bytecode thao tác trên operand stack. Trước khi gọi instruction, cần biết instruction sẽ lấy bao nhiêu giá trị và kiểu gì từ stack, rồi đẩy kết quả nào trở lại. Với instance method, slot 0 dành cho this; với static method, slot 0 là tham số đầu tiên.

**Opcode phải khớp với kiểu dữ liệu**

Một số ví dụ:

| Kiểu | Load | Return |
|---|---|---|
| int / boolean / byte / short / char | iload | ireturn |
| long | lload | lreturn |
| float | fload | freturn |
| double | dload | dreturn |
| object/reference | aload | areturn |
| void | — | return_ |

Không thể dùng ireturn() cho method có descriptor trả về String. Kiểu trong descriptor, opcode và giá trị trên operand stack phải tương thích.

**Method flags phải đặt đúng lúc tạo method**

ACC_STATIC quyết định slot tham số và cách gọi method. Với overload withMethod(...), bit static phải được đặt trong methodFlags; không thể thay đổi bit này trong callback của MethodBuilder.

**Constructor phải gọi constructor lớp cha**

Với constructor thông thường, cần gọi constructor lớp cha bằng invokespecial trước khi sử dụng các field instance. Nếu tạo constructor cho một lớp có superclass khác Object, tham chiếu owner và descriptor phải trỏ đúng constructor của superclass đó.

**Class file version phải phù hợp**

Một số major version phổ biến:

| Java | Major version |
|---|---:|
| Java 23 | 67 |
| Java 24 | 68 |
| Java 25 | 69 |
| Java 26 | 70 |
| Java 27 | 71 |

Ví dụ withVersion(ClassFile.JAVA_24_VERSION, 0) tạo class file major version 68. Không nên tạo version mới hơn runtime đích nếu cần nạp lớp trên runtime đó.

## 12. Khi nào nên dùng Class-File API?

| Công cụ | Vai trò phù hợp |
|---|---|
| javap | Xem cấu trúc class file và bytecode; chủ yếu phục vụ kiểm tra thủ công |
| Reflection | Làm việc với class đã được nạp; không đọc hoặc sửa tùy ý class file độc lập |
| Class-File API | Đọc, tạo và biến đổi class file bằng API chuẩn đi cùng JDK |
| ASM hoặc thư viện bytecode khác | Phù hợp khi cần hỗ trợ JDK cũ hơn Java 24 hoặc các tính năng chuyên biệt trong hệ sinh thái thư viện đó |

Class-File API đặc biệt hữu ích cho công cụ build, agent, framework, bộ phân tích bytecode, instrumentation và code generator muốn sử dụng API công khai được JDK duy trì. Với thao tác tạo lớp hoặc method đơn giản, không cần tự ghi byte array theo định dạng class file.

ASM vẫn là thư viện bên thứ ba hợp lệ và được sử dụng rộng rãi. Class-File API không có nghĩa mọi dự án phải thay ASM ngay lập tức; hãy chọn theo JDK tối thiểu mà sản phẩm hỗ trợ, yêu cầu transform và hệ sinh thái hiện tại.

## 13. Quy trình tạo một class file

1. Chọn tên lớp và version đích bằng ClassDesc cùng version phù hợp.
2. Tạo context bằng ClassFile.of().
3. Dùng build(...) hoặc buildTo(...) để nhận ClassBuilder.
4. Đặt class flags, superclass và các field.
5. Tạo constructor và method bằng withMethodBody(...) hoặc withMethod(...).
6. Viết từng instruction theo đúng thứ tự bằng CodeBuilder.
7. Gọi verify(...) để nhận các lỗi xác minh.
8. Parse lại bằng ClassFile.parse(...) để đọc metadata nếu cần.
9. Nạp và chạy lớp trong kiểm thử; dùng javap -v -c để quan sát bytecode khi cần.

## 14. Lịch sử và khả năng tương thích

- Java 22: Class-File API xuất hiện ở dạng preview theo JEP 457.
- Java 23: API được cập nhật trong preview lần hai theo JEP 466.
- Java 24: JEP 484 chuẩn hóa API.
- Java 25–27: dùng package ổn định java.lang.classfile; không bật preview.

Nếu dự án còn chạy JDK 23, API trong JDK đó vẫn là preview và yêu cầu --enable-preview cả khi biên dịch lẫn chạy. Đối với mã sản phẩm mới, nên nhắm JDK 24+ và dùng chữ ký API cuối cùng.

## 15. Tài liệu tham khảo

1. [JEP 484: Class-File API](https://openjdk.org/jeps/484) — chuẩn hóa Class-File API trong Java 24.
2. [JEP 466: Class-File API (Second Preview)](https://openjdk.org/jeps/466) — vòng preview của Java 23.
3. [JEP 457: Class-File API (Preview)](https://openjdk.org/jeps/457) — preview đầu tiên trong Java 22.
4. [Oracle Java SE 27 — java.lang.classfile package](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/package-summary.html) — mô hình, builder, đọc, tạo, transform và verify class file.
5. [Oracle Java SE 27 — ClassFile](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassFile.html) — build, buildTo, parse, verify và các option.
6. [Oracle Java SE 27 — ClassBuilder](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassBuilder.html) — class flags, fields, methods, superclass và version.
7. [Oracle Java SE 27 — CodeBuilder](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/CodeBuilder.html) — các factory tạo bytecode instruction.
8. [Oracle Java SE 27 — MethodBuilder](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/MethodBuilder.html) — tạo method body và method metadata.
9. [Oracle Java SE 27 — MethodModel](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/MethodModel.html) — đọc method descriptor, flags và CodeModel.
10. [Oracle Java SE 27 — CodeModel](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/CodeModel.html) — duyệt instruction và thành phần trong Code attribute.
11. [Oracle Java SE 27 — ConstantDescs](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/constant/ConstantDescs.html) và [MethodTypeDesc](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/constant/MethodTypeDesc.html) — descriptor biểu tượng cho class, primitive và method.
