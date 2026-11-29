# Phân tích, biến đổi rồi kiểm tra class file bằng API JDK 24 trở lên

Bài thực hành này đưa một class file qua trọn quy trình: biên dịch mã nguồn, đọc cấu trúc class, kiểm tra method và bytecode, thay đổi đúng một hằng số trong một method, xác minh class file mới, nạp class đã biến đổi để chạy thử và dùng `javap` kiểm tra bytecode sau cùng.

Công cụ sử dụng **Class-File API** trong package `java.lang.classfile`. API này được hoàn thiện trong **JDK 24 qua JEP 484**, vì vậy ví dụ chạy trên JDK 24 trở lên, gồm JDK 27, không cần `--enable-preview` hoặc `--enable-native-access`.

Bài thuộc nhóm thực hành tổng hợp trong module Java 23, nơi khảo sát các cải tiến quanh Java 23 còn áp dụng với Java hiện đại. Vì Class-File API đã chuyển từ preview sang API ổn định ở JDK 24, bài chỉ sử dụng chữ ký API đã được chuẩn hóa và tài liệu JDK 27; không dùng ví dụ preview cũ của JDK 22/23.

## 1. Mục tiêu và kết quả cần đạt

Sau bài này, bạn có thể:

1. Biên dịch một class Java thành file `.class`.
2. Dùng `ClassFile.parse(Path)` đọc class file mà không cần nạp class vào JVM.
3. Duyệt `ClassModel` để xem phiên bản class, method name, descriptor và các hằng được nạp trong bytecode.
4. Dùng `ClassTransform.transformingMethodBodies(...)` chọn đúng một method cần sửa.
5. Dùng `CodeTransform` thay một constant instruction và chuyển mọi code element khác qua builder.
6. Ghi class file mới, gọi `ClassFile.verify(byte[])` và đọc lại kết quả.
7. Nạp class file đã biến đổi bằng class loader cô lập để xác nhận hành vi runtime.
8. Dùng `javap -c -p` để kiểm tra bytecode sau biến đổi.

Kết quả mong đợi: `answer()` trả về `42` sau biến đổi, trong khi `unchanged()` vẫn trả về `7` và method `label()` vẫn trả về chuỗi ban đầu.

## 2. Trạng thái của Class-File API theo phiên bản

Class-File API là API thao tác class file của Java Virtual Machine. API mô hình hóa cấu trúc class file thành các element bất biến, cho phép đọc, tạo và biến đổi class mà không phải tự tính offset byte, constant-pool index hay độ dài instruction.

| JDK | JEP | Trạng thái |
|---|---|---|
| JDK 22 | JEP 457 | Preview lần đầu |
| JDK 23 | JEP 466 | Preview lần thứ hai |
| JDK 24 | JEP 484 | Final, API ổn định |
| JDK 25–27 | — | Tiếp tục là API ổn định; API được mở rộng theo từng JDK |

Từ JDK 24, package chính là `java.lang.classfile`. Các package liên quan gồm:

- `java.lang.classfile.attribute`: mô hình hóa attribute như `Code`, `Exceptions`, annotations và metadata.
- `java.lang.classfile.constantpool`: mô hình hóa constant-pool entries.
- `java.lang.classfile.instruction`: mô hình hóa bytecode instructions.

Các abstraction quan trọng:

| Abstraction | Vai trò |
|---|---|
| `ClassFile` | Context để parse, build, transform và verify class file |
| `ClassModel` | Mô hình bất biến của một class file |
| `MethodModel` / `FieldModel` | Mô hình method và field |
| `CodeModel` | Các code element trong method body |
| `ClassTransform` / `CodeTransform` | Quy tắc biến đổi class hoặc bytecode |
| `ClassBuilder` / `CodeBuilder` | Builder tạo cấu trúc class hoặc code mới |

### Vì sao không dùng API preview cũ?

Ví dụ từ JDK 22/23 có thể dùng tên method, factory hoặc cách duyệt khác với API cuối cùng. Khi biên dịch trên JDK 24 trở lên:

- Dùng import từ `java.lang.classfile`.
- Không bật `--enable-preview` cho Class-File API.
- Không sao chép nguyên ví dụ JEP 457 hoặc JEP 466 nếu chữ ký đã thay đổi.
- Đối chiếu tài liệu của đúng JDK đang dùng, nhất là khi chạy tool trên class file được biên dịch bởi JDK mới hơn.

## 3. Bài toán thực hành

Ta có class `demo.Sample` với ba method:

- `answer()` trả về số nguyên `41`.
- `unchanged()` trả về số nguyên `7`.
- `label()` trả về chuỗi `"class-file-api"`.

Nhiệm vụ là thay hằng số `41` thành `42` **chỉ bên trong bytecode của `answer()I`**. Không thay đổi hai method còn lại, field, access flags, superclass hay class metadata.

| Thành phần | Giá trị |
|---|---|
| Method name | `answer` |
| Method descriptor | `()I` |
| Constant ban đầu | `41` |
| Constant sau biến đổi | `42` |

Descriptor `()I` nghĩa là method không có tham số và trả về `int`. Việc dùng descriptor giúp tránh chọn nhầm một overload khác có cùng tên.

## 4. Chuẩn bị project

Tạo cấu trúc thư mục:

~~~text
class-file-lab/
├── src/
│   ├── demo/
│   │   └── Sample.java
│   └── tool/
│       └── ClassFileExercise.java
├── out/
└── transformed/
~~~

`Sample.java`:

~~~java
package demo;

public class Sample {

    public int answer() {
        return 41;
    }

    public int unchanged() {
        return 7;
    }

    public String label() {
        return "class-file-api";
    }
}
~~~

Đây là class đầu vào. Ta sẽ biên dịch nó thành `out/demo/Sample.class`, sau đó tạo một class file đã biến đổi ở `transformed/demo/Sample.class`.


## 5. Đọc và phân tích class file

`ClassFile.of()` tạo một context với cấu hình mặc định. Có thể đọc class file trực tiếp từ `Path`:

~~~java
ClassFile classFile = ClassFile.of();
ClassModel model = classFile.parse(Path.of("out/demo/Sample.class"));
~~~

`parse(Path)` trả về `ClassModel`. Đây là mô hình bất biến, không phải một object `Class<?>` đã được JVM nạp. Có thể đọc metadata mà không chạy static initializer của class đang phân tích.

Việc parse được thực hiện theo nhu cầu (lazy). Với class file malformed, `IllegalArgumentException` có thể chỉ xuất hiện khi gọi accessor của model hoặc một element con, không nhất thiết ngay tại lời gọi `parse`. Vì vậy, hãy xử lý lỗi trong cả lúc parse lẫn lúc duyệt model.

### Đọc class metadata và danh sách method

~~~java
System.out.println("Major version: " + model.majorVersion());
System.out.println("Minor version: " + model.minorVersion());

for (MethodModel method : model.methods()) {
    System.out.println(
            method.methodName().stringValue()
            + method.methodType().stringValue()
    );
}
~~~

`ClassModel` cung cấp `thisClass()`, `superclass()`, `interfaces()`, `fields()`, `methods()`, `majorVersion()` và `minorVersion()`.

`MethodModel` cung cấp `methodName()`, `methodType()`, `flags()`, `attributes()` và `code()`. `code()` trả về `Optional<CodeModel>` vì abstract/native method không có bytecode body.

### Duyệt constant instructions

Các instruction nạp hằng được biểu diễn bằng `ConstantInstruction`. Giá trị hằng được đọc qua `constantValue()`:

~~~java
for (MethodModel method : model.methods()) {
    System.out.println(
            method.methodName().stringValue()
            + method.methodType().stringValue()
    );

    method.code().ifPresent(code ->
            code.forEach(element -> {
                if (element instanceof ConstantInstruction constant) {
                    System.out.println(
                            "  constant = " + constant.constantValue()
                    );
                }
            })
    );
}
~~~

Không phải mọi bytecode instruction đều là `ConstantInstruction`. Ví dụ `invokevirtual`, `getfield`, branch và return có các model riêng. Pattern matching cho phép xử lý loại instruction cần quan tâm, trong khi các element còn lại được chuyển tiếp nguyên trạng.

Với class mẫu, phần output quan trọng trước biến đổi sẽ tương tự:

~~~text
answer()I
  constant = 41
unchanged()I
  constant = 7
label()Ljava/lang/String;
  constant = class-file-api
~~~

Ngoài các constant instruction, method body còn có thể chứa label, exception handler, line number, local-variable metadata và các pseudo-instruction. Không được xóa chúng chỉ vì bài toán chỉ sửa một constant.

## 6. Viết CodeTransform thay đúng hằng số

`CodeTransform` là một functional interface nhận `CodeBuilder` và `CodeElement`. Ta viết quy tắc:

- Nếu element là `ConstantInstruction` có giá trị `Integer.valueOf(41)`, ghi constant `42` vào builder.
- Với mọi element khác, gọi `builder.accept(element)` để giữ nguyên element đó.

~~~java
int[] replacementCount = {0};

CodeTransform replace41With42 = (builder, element) -> {
    if (element instanceof ConstantInstruction constant
            && Integer.valueOf(41).equals(constant.constantValue())) {

        replacementCount[0]++;
        builder.loadConstant(42);

    } else {
        builder.accept(element);
    }
};
~~~

`CodeBuilder.loadConstant(42)` yêu cầu API sinh instruction nạp giá trị `int` thích hợp. Tool không cần tự chọn `iconst`, `bipush` hay `sipush`; builder chịu trách nhiệm chọn encoding phù hợp.

Mảng `replacementCount` được dùng để bảo đảm bài toán thực sự thay đúng một hằng số. Nếu source thay đổi hoặc compiler tạo bytecode khác khiến không có constant `41` trong method mục tiêu, tool sẽ báo lỗi thay vì âm thầm tạo một output không như mong đợi.

## 7. Chỉ áp dụng CodeTransform cho method mục tiêu

Không đưa `CodeTransform` trực tiếp lên tất cả method. Dùng `ClassTransform.transformingMethodBodies(Predicate<MethodModel>, CodeTransform)` để chọn method bằng tên và descriptor:

~~~java
ClassTransform transform =
        ClassTransform.transformingMethodBodies(
                method ->
                        method.methodName().stringValue().equals("answer")
                        && method.methodType().stringValue().equals("()I"),
                replace41With42
        );
~~~

Overload này chỉ áp dụng code transform với `MethodModel` thỏa predicate. Các method khác và các class element không thuộc code body được chuyển tiếp cho builder.

Đây là điểm giữ nguyên cấu trúc quan trọng của bài:

- Chỉ method `answer()I` được duyệt bằng `replace41With42`.
- Các code element không phải hằng `41` vẫn được `builder.accept(element)` chuyển tiếp.
- Method `unchanged()I` không bị transform.
- Method `label()Ljava/lang/String;` không bị transform.
- Class attributes, field và các method element khác được giữ theo quy tắc transform.

## 8. Chuyển đổi class file và xác minh

Sau khi có `ClassModel` và `ClassTransform`, gọi:

~~~java
byte[] transformedBytes =
        classFile.transformClass(original, transform);
~~~

`transformClass` tạo bytes của class file mới. Nó không ghi đè file đầu vào. Có thể lưu output vào một đường dẫn khác để so sánh, rollback hoặc kiểm tra độc lập.

Trước khi ghi và nạp class, dùng `verify(byte[])`:

~~~java
List<VerifyError> errors = classFile.verify(transformedBytes);

if (!errors.isEmpty()) {
    throw new IllegalStateException(
            "Class file verification failed: " + errors
    );
}
~~~

Nếu danh sách rỗng, Class-File API không tìm thấy lỗi verify trong lần kiểm tra này. Đây là một bước kiểm tra cấu trúc và bytecode; nó không thay thế việc nạp class trên JVM thật, kiểm thử hành vi hoặc xác nhận tương thích của toàn bộ dependency.

Sau khi verify thành công, ghi file:

~~~java
Files.createDirectories(outputClass.toAbsolutePath().getParent());
Files.write(outputClass, transformedBytes);
~~~

Đọc lại output bằng `classFile.parse(transformedBytes)` để kiểm tra model sau biến đổi. Có thể chạy lại hàm `printModel` để xác nhận `answer()` có constant `42` và các method còn lại vẫn giữ constant cũ.

## 9. Chương trình ClassFileExercise hoàn chỉnh

Tạo file `src/tool/ClassFileExercise.java`:

~~~java
package tool;

import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.lang.classfile.ClassTransform;
import java.lang.classfile.CodeTransform;
import java.lang.classfile.MethodModel;
import java.lang.classfile.instruction.ConstantInstruction;

import java.net.URL;
import java.net.URLClassLoader;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;

public final class ClassFileExercise {

    private ClassFileExercise() {
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 3) {
            throw new IllegalArgumentException(
                    "Usage: ClassFileExercise <input.class> "
                    + "<output.class> <output-root>"
            );
        }

        Path inputClass = Path.of(args[0]);
        Path outputClass = Path.of(args[1]);
        Path outputRoot = Path.of(args[2]);

        ClassFile classFile = ClassFile.of();

        // 1. Parse class file đầu vào.
        ClassModel original = classFile.parse(inputClass);

        System.out.println("== Original class ==");
        printModel(original);

        // 2. Xác nhận method mục tiêu tồn tại.
        boolean targetFound = original.methods().stream()
                .anyMatch(method ->
                        method.methodName().stringValue().equals("answer")
                        && method.methodType().stringValue().equals("()I")
                );

        if (!targetFound) {
            throw new IllegalStateException(
                    "Target method answer()I was not found"
            );
        }

        // 3. Chỉ thay constant int 41 thành 42.
        int[] replacementCount = {0};

        CodeTransform replace41With42 = (builder, element) -> {
            if (element instanceof ConstantInstruction constant
                    && Integer.valueOf(41).equals(
                            constant.constantValue())) {

                replacementCount[0]++;
                builder.loadConstant(42);

            } else {
                // Giữ nguyên mọi code element khác.
                builder.accept(element);
            }
        };

        // 4. Chỉ áp dụng CodeTransform trong answer()I.
        ClassTransform transform =
                ClassTransform.transformingMethodBodies(
                        method ->
                                method.methodName().stringValue()
                                        .equals("answer")
                                && method.methodType().stringValue()
                                        .equals("()I"),
                        replace41With42
                );

        // 5. Sinh class file mới.
        byte[] transformedBytes =
                classFile.transformClass(original, transform);

        if (replacementCount[0] != 1) {
            throw new IllegalStateException(
                    "Expected one replacement, actual: "
                    + replacementCount[0]
            );
        }

        // 6. Verify trước khi ghi và nạp class.
        List<VerifyError> errors =
                classFile.verify(transformedBytes);

        if (!errors.isEmpty()) {
            throw new IllegalStateException(
                    "Class file verification failed: " + errors
            );
        }

        // 7. Ghi class file đã biến đổi ra output riêng.
        Files.createDirectories(
                outputClass.toAbsolutePath().getParent()
        );
        Files.write(outputClass, transformedBytes);

        // 8. Parse lại output để kiểm tra cấu trúc sau transform.
        ClassModel transformed = classFile.parse(transformedBytes);

        System.out.println();
        System.out.println("== Transformed class ==");
        printModel(transformed);
        System.out.println("ClassFile.verify: OK");
        System.out.println("Replacements: " + replacementCount[0]);

        // 9. Nạp class đã biến đổi bằng loader cô lập và chạy thử.
        loadAndInvoke(outputRoot);
    }

    private static void printModel(ClassModel model) {
        System.out.println(
                "Class-file version: "
                + model.majorVersion()
                + "."
                + model.minorVersion()
        );

        for (MethodModel method : model.methods()) {
            System.out.println(
                    "method "
                    + method.methodName().stringValue()
                    + method.methodType().stringValue()
            );

            method.code().ifPresent(code ->
                    code.forEach(element -> {
                        if (element instanceof ConstantInstruction constant) {
                            System.out.println(
                                    "  constant = "
                                    + constant.constantValue()
                            );
                        }
                    })
            );
        }
    }

    private static void loadAndInvoke(Path outputRoot)
            throws Exception {

        URL outputUrl = outputRoot.toAbsolutePath().toUri().toURL();

        // Parent là platform loader để không lấy demo.Sample
        // từ application class path đang chứa class gốc.
        try (URLClassLoader loader = new URLClassLoader(
                new URL[]{outputUrl},
                ClassLoader.getPlatformClassLoader())) {

            Class<?> sampleClass =
                    Class.forName("demo.Sample", true, loader);

            Object sample = sampleClass
                    .getDeclaredConstructor()
                    .newInstance();

            Object answer = sampleClass
                    .getMethod("answer")
                    .invoke(sample);

            Object unchanged = sampleClass
                    .getMethod("unchanged")
                    .invoke(sample);

            Object label = sampleClass
                    .getMethod("label")
                    .invoke(sample);

            System.out.println();
            System.out.println("== Runtime result ==");
            System.out.println("answer() = " + answer);
            System.out.println("unchanged() = " + unchanged);
            System.out.println("label() = " + label);
        }
    }
}
~~~

Class loader dùng `ClassLoader.getPlatformClassLoader()` làm parent. Cách này ngăn parent application class loader lấy nhầm `demo.Sample` gốc từ thư mục `out`. Nhờ vậy, lời gọi reflection thực sự chạy class file mới trong thư mục `transformed`.

## 10. Biên dịch và chạy trên Windows PowerShell

Mở PowerShell tại thư mục `class-file-lab`. Kiểm tra JDK đang được sử dụng:

~~~powershell
java -version
javac -version
javap -version
~~~

Dùng JDK 24 trở lên cho cả compiler và runtime. Tạo thư mục output và biên dịch hai source file:

~~~powershell
New-Item -ItemType Directory -Force out | Out-Null

javac -d out src/demo/Sample.java src/tool/ClassFileExercise.java
~~~

Chạy tool với ba tham số:

1. Class file gốc.
2. Đường dẫn class file sau biến đổi.
3. Root directory dùng để nạp class đã biến đổi.

~~~powershell
java -cp out tool.ClassFileExercise out/demo/Sample.class transformed/demo/Sample.class transformed
~~~

Tool sẽ parse class đầu vào, in method và constant, thay `41` thành `42`, verify output, ghi file mới và nạp class để gọi method.

Cuối cùng, xem bytecode của class đã biến đổi:

~~~powershell
javap -classpath transformed -c -p demo.Sample
~~~

## 11. Lệnh tương đương trên Linux/macOS

Tại thư mục `class-file-lab`:

~~~shell
mkdir -p out
javac -d out src/demo/Sample.java src/tool/ClassFileExercise.java
java -cp out tool.ClassFileExercise out/demo/Sample.class transformed/demo/Sample.class transformed
javap -classpath transformed -c -p demo.Sample
~~~

Không cần thêm `--enable-preview`. Class-File API là API ổn định trong `java.base` từ JDK 24.

## 12. Kết quả mong đợi

Phần output của tool trước biến đổi sẽ cho thấy:

~~~text
== Original class ==
method answer()I
  constant = 41
method unchanged()I
  constant = 7
method label()Ljava/lang/String;
  constant = class-file-api
~~~

Sau biến đổi:

~~~text
== Transformed class ==
method answer()I
  constant = 42
method unchanged()I
  constant = 7
method label()Ljava/lang/String;
  constant = class-file-api
ClassFile.verify: OK
Replacements: 1

== Runtime result ==
answer() = 42
unchanged() = 7
label() = class-file-api
~~~

Thứ tự in method và các constant khác có thể phụ thuộc thứ tự element trong class file. Các dòng kết quả quan trọng phải đúng:

| Kiểm tra | Kết quả mong đợi |
|---|---|
| Constant trong `answer()I` trước transform | `41` |
| Constant trong `answer()I` sau transform | `42` |
| Constant trong `unchanged()I` | Vẫn là `7` |
| String trong `label()` | Vẫn là `class-file-api` |
| `ClassFile.verify` | Danh sách lỗi rỗng |
| Runtime `answer()` | `42` |
| Runtime `unchanged()` | `7` |

### Kiểm tra bằng javap

Trong output của `javap -c -p demo.Sample`, method `answer()` phải có instruction nạp `42`, ví dụ:

~~~text
public int answer();
  Code:
     0: bipush        42
     2: ireturn
~~~

Method `unchanged()` vẫn phải nạp `7`. Tên opcode hoặc offset có thể khác nếu compiler hoặc phiên bản JDK chọn encoding khác, nhưng giá trị trả về phải được giữ nguyên.

## 13. Hiểu vì sao các thành phần khác được giữ nguyên

`ClassTransform.transformingMethodBodies(filter, codeTransform)` được thiết kế để biến đổi `CodeAttribute` của method thỏa predicate và chuyển tiếp các element còn lại. Trong `CodeTransform`, lệnh:

~~~java
builder.accept(element);
~~~

chuyển code element hiện tại sang builder mà không thay đổi nội dung của element đó.

Nếu bỏ nhánh `builder.accept(element)` và chỉ ghi constant mới, code body có thể mất instruction, label, exception handler hoặc metadata khác. Một transform đúng phải xử lý cả hai nhánh: thay element cần đổi và giữ tất cả element còn lại.

Class-File API dùng element bất biến, builder và transform. Quá trình serialize có thể viết lại constant pool index, bytecode offset, instruction encoding hoặc thứ tự dữ liệu nội bộ. Vì vậy, yêu cầu “giữ nguyên” ở bài này có nghĩa **giữ nguyên ngữ nghĩa và cấu trúc không thuộc phạm vi biến đổi**, không yêu cầu file output phải giống từng byte với file input.

## 14. Đọc class file, verify và nạp class là ba bước khác nhau

| Bước | Công cụ | Điều nó xác nhận |
|---|---|---|
| Parse | `ClassFile.parse` | Có thể đọc cấu trúc class file và truy cập model |
| Verify | `ClassFile.verify` | Class-File API không tìm thấy lỗi verify trong dữ liệu đã tạo |
| Load và invoke | `ClassLoader` / reflection | JVM thực sự nạp class và method chạy theo hành vi mong đợi |
| Inspect bytecode | `javap -c -p` | Có thể quan sát bytecode đã được ghi ra file |

Không dùng một bước để thay thế các bước còn lại:

- Parse thành công không chứng minh bytecode chạy đúng.
- Verify thành công không chứng minh logic nghiệp vụ đúng.
- Load thành công không chứng minh các method khác không bị thay đổi ngoài ý muốn.
- `javap` hiển thị bytecode nhưng không thực thi class.

Trong pipeline build hoặc instrumentation thực tế, nên giữ cả kiểm tra cấu trúc, verify, test runtime và kiểm tra output.

## 15. Những lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| `package java.lang.classfile does not exist` | Đang biên dịch bằng JDK 23 hoặc thấp hơn | Kiểm tra `javac -version`; dùng JDK 24+ |
| Phải thêm `--enable-preview` theo ví dụ cũ | Đang dùng sample preview từ JDK 22/23 | Chuyển sang API final JEP 484 |
| `IllegalArgumentException` khi parse/accessor | Class file lỗi, constant pool sai hoặc version vượt quá runtime hỗ trợ | Xác nhận file đầu vào, JDK tool và `javap -verbose` |
| Không có constant `41` được thay | Method descriptor không khớp hoặc compiler không sinh constant như giả định | In method name, descriptor và constant instructions trước transform |
| Thay nhầm overload | Chỉ lọc theo tên method | Lọc thêm method descriptor |
| Class file mới verify lỗi | Transform bỏ element cần thiết hoặc thay instruction sai kiểu stack | Chuyển tiếp mọi element khác qua builder và kiểm tra stack semantics |
| Class load vẫn trả `41` | Parent class loader nạp class gốc trước class đã biến đổi | Dùng loader cô lập và kiểm tra class path |
| `javap` hiển thị class gốc | Dùng sai `-classpath` hoặc output path | Chạy `javap -classpath transformed -c -p demo.Sample` |
| Class file dùng custom attribute bị lỗi hoặc mất metadata | Attribute mapper/options mặc định không phù hợp với class file đó | Cấu hình `ClassFile.AttributeMapperOption` và kiểm tra `AttributesProcessingOption` theo tài liệu |

### Giới hạn phiên bản class file

Class-File API chỉ parse được class-file version mà runtime hiện tại hỗ trợ. Ví dụ:

| JDK | Major version |
|---|---:|
| JDK 24 | 68 |
| JDK 25 | 69 |
| JDK 26 | 70 |
| JDK 27 | 71 |

Nếu tool chạy trên JDK 24 nhưng đầu vào được biên dịch thành class file JDK 27, parser JDK 24 không được bảo đảm hiểu version mới hơn. Hãy chạy tool bằng JDK bằng hoặc mới hơn JDK đã tạo class file.

## 16. Bài tập mở rộng

Sau khi hoàn thành bài chính, có thể tiếp tục:

1. Thay đổi một string constant trong method `label()` mà không thay đổi method khác.
2. Duyệt `FieldModel` để in tên field, descriptor và access flags.
3. Chỉ transform method static có descriptor xác định.
4. Thay đổi nhiều constant nhưng giới hạn trong một method.
5. Thêm một class-level marker attribute hoặc annotation và kiểm tra bằng `javap -v`.
6. Thử parse class file có lambda, record, sealed class hoặc annotation để quan sát các attribute khác nhau.
7. So sánh class file trước/sau bằng `javap -v` và phân loại khác biệt nào là do transform, khác biệt nào là do serializer.

Khi thay đổi bytecode phức tạp hơn, cần chú ý operand stack, local-variable slots, branch targets, exception table, stack-map frames và các attribute phụ thuộc offset. Không nên sửa instruction theo cách thủ công nếu chưa hiểu các ràng buộc của JVM verifier.

## 17. Checklist hoàn thành

- [ ] Xác nhận đang dùng JDK 24 trở lên và `javac`, `java`, `javap` cùng version.
- [ ] Biên dịch `Sample.java` thành class file.
- [ ] Parse class bằng `ClassFile.of().parse(Path)`.
- [ ] In major/minor version, method names, descriptors và constant instructions.
- [ ] Chọn method bằng cả name và descriptor.
- [ ] Thay đúng một constant `41` thành `42`.
- [ ] Chuyển tiếp mọi code element không cần thay đổi bằng `builder.accept(element)`.
- [ ] Transform chỉ áp dụng cho method body được chọn.
- [ ] Kiểm tra replacement count bằng 1.
- [ ] Ghi output thành class file riêng.
- [ ] `ClassFile.verify` trả về danh sách lỗi rỗng.
- [ ] Nạp output bằng class loader cô lập.
- [ ] Xác nhận `answer()` trả `42`, `unchanged()` trả `7` và `label()` không đổi.
- [ ] Dùng `javap -c -p` xác nhận bytecode đã ghi ra file.

## Tài liệu tham khảo

- [JEP 484 — Class-File API (Final, JDK 24)](https://openjdk.org/jeps/484)
- [JEP 466 — Class-File API (Second Preview, JDK 23)](https://openjdk.org/jeps/466)
- [JEP 457 — Class-File API (Preview, JDK 22)](https://openjdk.org/jeps/457)
- [Class-File API package — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/package-summary.html)
- [ClassFile — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassFile.html)
- [ClassModel — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassModel.html)
- [MethodModel — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/MethodModel.html)
- [ClassTransform — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassTransform.html)
- [CodeTransform — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/CodeTransform.html)
- [CodeBuilder — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/CodeBuilder.html)
- [ConstantInstruction — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/instruction/ConstantInstruction.html)
- [JVM APIs — Java SE 27, Class-File API overview](https://docs.oracle.com/en/java/javase/27/vm/jvm-apis.html)
- [javap — Java SE 27 command reference](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javap.html)




