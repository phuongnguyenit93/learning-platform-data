# Kiểm tra class file bằng `ClassFile.verify`

Khi một class file được biên dịch, sinh tự động hoặc biến đổi bởi công cụ bytecode, việc ghi được file ra đĩa chưa chứng minh nội dung đó hợp lệ đối với JVM. Một class file có thể chứa cấu trúc hoặc bytecode không đáp ứng các ràng buộc của định dạng. `ClassFile.verify` cung cấp cách kiểm tra chủ động bằng Java API và trả về danh sách các lỗi verification tìm thấy.

Class-File API nằm trong `java.lang.classfile` và đã trở thành API chính thức từ Java 24 theo JEP 484. API được giới thiệu dưới dạng preview ở Java 22 (JEP 457), tiếp tục ở Java 23 (JEP 466), sau đó được hoàn tất. Vì vậy, các ví dụ trong bài dùng API ổn định trên JDK 24 trở lên, đặc biệt JDK 27; không cần `--enable-preview` và không dùng phiên bản preview cũ của API.

## 1. `ClassFile.verify` làm gì?

`ClassFile.verify` kiểm tra class file và trả về `List<VerifyError>`:

- Danh sách rỗng: không tìm thấy lỗi verification.
- Danh sách có phần tử: mỗi phần tử mô tả một lỗi verification được phát hiện.
- Lỗi đọc file vẫn được báo qua `IOException`.
- File sai định dạng hoặc có phiên bản class file không được runtime hỗ trợ có thể gây `IllegalArgumentException` trong quá trình parse/verify.

JDK 27 cung cấp ba overload:

| Phương thức | Dùng khi |
| --- | --- |
| `verify(Path path)` | Kiểm tra trực tiếp một file `.class` trên đĩa; thuận tiện cho CLI và build pipeline |
| `verify(byte[] bytes)` | Kiểm tra bytes đang nằm trong bộ nhớ, ví dụ kết quả từ công cụ sinh hoặc biến đổi class file |
| `verify(ClassModel model)` | Kiểm tra một model đã parse, tránh phải đọc và parse lại cùng dữ liệu |

Ví dụ đơn giản nhất:

```java
import java.lang.classfile.ClassFile;
import java.nio.file.Path;
import java.util.List;

public class VerifyOneClass {
    public static void main(String[] args) {
        if (args.length != 1) {
            throw new IllegalArgumentException(
                    "Usage: java VerifyOneClass <path-to-class-file>");
        }

        Path path = Path.of(args[0]);

        try {
            List<VerifyError> errors = ClassFile.of().verify(path);

            if (errors.isEmpty()) {
                System.out.println("No verification errors found: " + path);
                return;
            }

            System.err.println("Verification errors in " + path + ":");
            for (int i = 0; i < errors.size(); i++) {
                VerifyError error = errors.get(i);
                System.err.printf("%d. %s%n", i + 1, error.getMessage());
            }

            System.exit(1);
        } catch (java.io.IOException ex) {
            System.err.println("Cannot read class file: " + ex.getMessage());
            System.exit(2);
        } catch (IllegalArgumentException ex) {
            System.err.println("Cannot parse or verify class file: "
                    + ex.getMessage());
            System.exit(2);
        }
    }
}
```

Biên dịch và chạy bằng JDK 27:

```bash
javac VerifyOneClass.java
java VerifyOneClass build/classes/java/main/com/example/OrderService.class
```

`VerifyError` ở đây là đối tượng được trả về trong danh sách, không phải exception mà chương trình phải chờ được ném ra cho từng lỗi. Cần duyệt danh sách và quyết định kết quả kiểm tra dựa trên việc danh sách rỗng hay không.

## 2. Phân biệt lỗi verification với lỗi đọc và parse

Không phải mọi file `.class` có vấn đề đều được biểu diễn thành một phần tử `VerifyError`. Có ba giai đoạn cần phân biệt:

| Giai đoạn | Ví dụ | Cách API báo lỗi |
| --- | --- | --- |
| Đọc file | File không tồn tại, không có quyền đọc, lỗi I/O | `IOException` từ overload `verify(Path)` |
| Parse class file | Header sai, cấu trúc bị cắt cụt, dữ liệu không hợp lệ, phiên bản vượt khả năng runtime | Có thể ném `IllegalArgumentException` khi parse hoặc truy cập model |
| Verification | Cấu trúc đã parse nhưng có ràng buộc verification không đạt | Các đối tượng `VerifyError` trong danh sách trả về |

`ClassFile.parse(Path)` tạo `ClassModel` theo cơ chế lazy. Một số phần của class file chỉ được phân tích khi accessor hoặc verifier cần đến. Vì vậy, parse trả về model không có nghĩa toàn bộ nội dung đã được kiểm tra; `IllegalArgumentException` vẫn có thể xuất hiện ở bước truy cập tiếp theo. Nếu mục tiêu là kiểm tra file trên đĩa, gọi thẳng `verify(Path)` giúp tránh tự xây pipeline parse rồi mới verify.

Ví dụ phân biệt các tình huống bằng thông báo riêng:

```java
import java.io.IOException;
import java.lang.classfile.ClassFile;
import java.nio.file.Path;
import java.util.List;

public class VerifyWithDiagnostics {
    static boolean verify(Path path) {
        try {
            List<VerifyError> errors = ClassFile.of().verify(path);
            if (errors.isEmpty()) {
                System.out.println("PASS " + path);
                return true;
            }

            System.err.println("VERIFY FAILED " + path);
            errors.forEach(error ->
                    System.err.println("  " + error));
            return false;
        } catch (IOException ex) {
            System.err.println("I/O FAILED " + path + ": " + ex.getMessage());
            return false;
        } catch (IllegalArgumentException ex) {
            System.err.println("PARSE/FORMAT FAILED " + path + ": "
                    + ex.getMessage());
            return false;
        }
    }

    public static void main(String[] args) {
        if (args.length != 1) {
            throw new IllegalArgumentException("Pass one class file path");
        }
        if (!verify(Path.of(args[0]))) {
            System.exit(1);
        }
    }
}
```

Không nên bắt mọi lỗi rồi in `PASS` nếu danh sách rỗng. I/O failure, parse failure và verification failure đều phải làm bước kiểm tra thất bại, nhưng cần được báo riêng để biết cần sửa file, môi trường đọc hay bytecode.

## 3. Kiểm tra bytes và model trong bộ nhớ

Khi công cụ khác đã tạo hoặc biến đổi class file, kết quả thường là `byte[]`. Có thể xác minh trực tiếp trước khi ghi ra đĩa:

```java
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;

public class VerifyClassBytes {
    public static void main(String[] args) throws Exception {
        Path input = Path.of(args[0]);
        byte[] bytes = Files.readAllBytes(input);

        ClassFile classFile = ClassFile.of();

        // Cách 1: xác minh trực tiếp byte array.
        List<VerifyError> byteErrors = classFile.verify(bytes);

        // Cách 2: parse thành model rồi xác minh model.
        ClassModel model = classFile.parse(bytes);
        List<VerifyError> modelErrors = classFile.verify(model);

        if (!byteErrors.isEmpty() || !modelErrors.isEmpty()) {
            throw new IllegalStateException("Class file verification failed");
        }

        System.out.println("Class file passed verification: " + input);
    }
}
```

Trong thực tế, chỉ cần chọn một overload phù hợp với dữ liệu đang có. Ví dụ trên gọi cả hai để minh họa API; không cần xác minh hai lần trong cùng một quy trình production. Nếu đã có `ClassModel`, dùng `verify(model)`. Nếu mới có bytes, dùng `verify(bytes)`. Nếu file đang nằm trên đĩa, dùng `verify(path)`.

## 4. Class hierarchy resolver ảnh hưởng đến verification

Một số quy tắc verification cần biết quan hệ kế thừa và triển khai interface để xác định kiểu của giá trị trên operand stack. Class-File API dùng `ClassHierarchyResolver` để cung cấp thông tin đó.

Resolver mặc định là `ClassHierarchyResolver.defaultResolver()`. Nó dùng reflection với system class loader để tìm và kiểm tra class. Cách này có thể không phù hợp khi:

- Class cần kiểm tra chỉ nằm trong application class loader hoặc custom class loader.
- Công cụ đang phân tích artifact trước khi triển khai và không muốn nạp class vào JVM.
- Công cụ instrumentation/agent không muốn resolver mặc định nạp các system class chưa được nạp.

Khi class file và dependency có thể đọc như resource qua một class loader, dùng `ClassHierarchyResolver.ofResourceParsing(loader)`. Resolver này lấy thông tin hierarchy bằng cách đọc class file resource thay vì dùng reflection để nạp class.

```java
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassHierarchyResolver;
import java.lang.classfile.ClassFile.ClassHierarchyResolverOption;
import java.nio.file.Path;
import java.util.List;

public class VerifyWithApplicationLoader {
    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException(
                    "Usage: java VerifyWithApplicationLoader <class-file>");
        }

        ClassLoader loader = Thread.currentThread().getContextClassLoader();
        if (loader == null) {
            loader = ClassLoader.getSystemClassLoader();
        }

        ClassHierarchyResolver resolver =
                ClassHierarchyResolver.ofResourceParsing(loader);

        ClassFile classFile = ClassFile.of(
                ClassHierarchyResolverOption.of(resolver));

        List<VerifyError> errors = classFile.verify(Path.of(args[0]));
        if (errors.isEmpty()) {
            System.out.println("No verification errors found.");
        } else {
            errors.forEach(error -> System.err.println(error.getMessage()));
            System.exit(1);
        }
    }
}
```

Nếu ứng dụng có class loader riêng, hãy truyền đúng loader có thể tìm được class resource của các kiểu liên quan. Nếu hierarchy nằm trong một kho artifact khác, có thể tạo `ClassHierarchyResolver` tùy chỉnh từ metadata của kho đó hoặc dùng overload `ofResourceParsing(Function<ClassDesc, InputStream>)` để ánh xạ descriptor sang class file stream.

Không nên mặc định dùng `ofClassLoading(loader)` cho file không tin cậy. Phương thức đó lấy thông tin hierarchy bằng reflection trên các class được load bởi loader. Khi chỉ cần xác minh artifact trước khi chạy, resource parsing giúp kiểm soát việc nạp class tốt hơn.

## 5. Quét một thư mục class file

Trong build pipeline, thường cần kiểm tra tất cả `.class` trong thư mục output thay vì gọi chương trình cho từng file. Ví dụ sau quét thư mục, đếm số file đạt và không đạt, đồng thời phân biệt lỗi verification với lỗi đọc/parse:

```java
import java.io.IOException;
import java.lang.classfile.ClassFile;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.stream.Stream;

public class VerifyClassDirectory {
    public static void main(String[] args) throws IOException {
        if (args.length != 1) {
            throw new IllegalArgumentException(
                    "Usage: java VerifyClassDirectory <classes-directory>");
        }

        Path root = Path.of(args[0]);
        ClassFile classFile = ClassFile.of();
        int passed = 0;
        int failed = 0;

        try (Stream<Path> paths = Files.walk(root)) {
            for (Path path : paths
                    .filter(Files::isRegularFile)
                    .filter(p -> p.toString().endsWith(".class"))
                    .toList()) {
                try {
                    List<VerifyError> errors = classFile.verify(path);
                    if (errors.isEmpty()) {
                        passed++;
                    } else {
                        failed++;
                        System.err.println("VERIFY FAILED: " + path);
                        errors.forEach(error ->
                                System.err.println("  " + error.getMessage()));
                    }
                } catch (IOException | IllegalArgumentException ex) {
                    failed++;
                    System.err.println("UNREADABLE/INVALID: " + path
                            + " - " + ex.getMessage());
                }
            }
        }

        System.out.printf("Passed: %d, failed: %d%n", passed, failed);
        if (failed != 0) {
            System.exit(1);
        }
    }
}
```

Chạy chương trình:

```bash
javac VerifyClassDirectory.java
java VerifyClassDirectory build/classes/java/main
```

Trong một quy trình build, có thể chạy bước này sau `javac` hoặc sau công cụ instrumentation/transform. Chỉ tiếp tục đóng gói hoặc phát hành khi số file không đạt bằng 0. Nên lưu đường dẫn file cùng thông báo lỗi để có thể truy ngược artifact gây lỗi.

## 6. Dùng `verify` sau khi tạo hoặc biến đổi class file

Class-File API có thể build hoặc transform class file mà không tự động thực hiện toàn bộ consistency verification. Các builder kiểm tra những giá trị có thể biểu diễn trong định dạng, nhưng việc truyền một chuỗi hoặc cấu trúc có thể biểu diễn không đảm bảo quan hệ giữa các phần tử, bytecode và stack map đều hợp lệ.

Vì vậy, khi công cụ sinh hoặc biến đổi class file tạo ra `byte[]`, hãy gọi `verify` trước khi ghi kết quả hoặc đưa file vào pipeline:

```java
import java.lang.classfile.ClassFile;
import java.util.List;

static byte[] verifyBeforeWrite(ClassFile classFile, byte[] transformedBytes) {
    List<VerifyError> errors = classFile.verify(transformedBytes);
    if (!errors.isEmpty()) {
        String details = errors.stream()
                .map(VerifyError::getMessage)
                .reduce((left, right) -> left + System.lineSeparator() + right)
                .orElse("Unknown verification error");
        throw new IllegalStateException(
                "Transformed class file is not valid:" + System.lineSeparator()
                        + details);
    }
    return transformedBytes;
}
```

Đây là quality gate cho artifact do công cụ tạo ra. Nếu verify thất bại, hãy kiểm tra các nguyên nhân thường gặp:

- Bytecode không đúng kiểu dữ liệu trên operand stack hoặc local variable.
- Nhánh điều khiển và stack map frame không tương thích.
- Constructor hoặc đường khởi tạo object không tuân theo quy tắc của JVM.
- Thông tin hierarchy cần cho verification không có trong resolver.
- Transformation thay đổi instruction nhưng không cập nhật các cấu trúc phụ thuộc tương ứng.

Sau khi sửa, chạy verify lại trên chính bytes cuối cùng sẽ được ghi ra. Không chỉ xác minh model trước transform rồi mặc định bytes sau transform vẫn hợp lệ.

## 7. `ClassFile.verify` không thay thế kiểm tra link và runtime

Verification là một phần của quá trình kiểm tra class file, không phải chứng nhận toàn bộ ứng dụng có thể chạy đúng. JVM còn thực hiện linking và resolution theo class loader, module và môi trường chạy thực tế.

| Kiểm tra | `ClassFile.verify` | Cần kiểm tra ở bước khác |
| --- | --- | --- |
| Cấu trúc và ràng buộc verification của class file | Có, trong phạm vi verifier và hierarchy resolver cung cấp | Parse/format lỗi vẫn có thể phát sinh trước hoặc trong verify |
| Tính hợp lệ kiểu của bytecode, stack và local variable | Có, là trọng tâm của verification | Kiểm thử hành vi vẫn cần thiết |
| Tìm thấy mọi class trong runtime classpath | Không bảo đảm | Kiểm tra classpath/module path và môi trường triển khai |
| Đảm bảo mọi field/method được tham chiếu tồn tại và truy cập được khi link | Không bảo đảm | JVM resolution, linkage test và kiểm tra tương thích binary |
| Đảm bảo static initializer hoặc method chạy thành công | Không | Integration test/runtime test |
| Đảm bảo logic nghiệp vụ đúng hoặc không có lỗ hổng | Không | Test, review và các bước kiểm tra bảo mật phù hợp |

Ví dụ, constant pool có thể chứa tham chiếu method với tên và descriptor hợp lệ về mặt cú pháp, nhưng method đó không còn tồn tại trong phiên bản thư viện đang được triển khai. Verification không đồng nghĩa với việc mọi symbolic reference đã được resolve thành công. JVM có thể phát hiện lỗi liên kết khi class hoặc method thực sự được sử dụng.

Vì vậy, dùng `ClassFile.verify` cùng với kiểm tra dependency, kiểm tra tương thích binary và test chạy ứng dụng. Một danh sách lỗi rỗng chỉ có nghĩa là verifier không tìm thấy lỗi trong class file theo ngữ cảnh kiểm tra đã cung cấp.

## 8. Lưu ý về class hierarchy và phiên bản class file

`ClassFile.latestMajorVersion()` trả về major version mới nhất mà runtime hiện tại hỗ trợ. Trên JDK 27, class file Java 27 có major version `71`, tương ứng `ClassFile.JAVA_27_VERSION`.

```java
import java.lang.classfile.ClassFile;

System.out.println("Runtime supports class major version up to: "
        + ClassFile.latestMajorVersion());
System.out.println("Java 27 class major version: "
        + ClassFile.JAVA_27_VERSION); // 71
```

Không nên hard-code `71` làm giới hạn chung cho mọi máy chạy công cụ. Nếu công cụ được chạy trên nhiều JDK, hãy dùng `latestMajorVersion()` để biết runtime đó hỗ trợ đến đâu. Một class file mới hơn runtime có thể không parse/verify được và dẫn tới `IllegalArgumentException`.

Ngoài ra, resolver mặc định có thể không tìm thấy hierarchy của class chỉ có trong application loader. Khi đó, một lỗi hoặc thất bại do thiếu thông tin hierarchy không nhất thiết chứng minh bytecode chắc chắn sai; hãy cấu hình resolver phù hợp với class loader hoặc artifact repository của ứng dụng rồi kiểm tra lại.

## 9. Quy trình kiểm tra class file trong dự án

1. **Chọn đầu vào:** dùng `verify(Path)` cho file trên đĩa, `verify(byte[])` cho bytes trong bộ nhớ hoặc `verify(ClassModel)` khi model đã có sẵn.
2. **Chọn đúng runtime:** chạy verifier trên JDK hỗ trợ phiên bản class file mục tiêu; kiểm tra `latestMajorVersion()` khi xử lý artifact từ nhiều JDK.
3. **Cấu hình hierarchy resolver:** dùng resolver mặc định khi system class loader có đủ class; dùng `ofResourceParsing` hoặc resolver riêng cho ứng dụng có custom class loader hoặc instrumentation.
4. **Xử lý ba kết quả riêng:** danh sách `VerifyError`, `IOException` và `IllegalArgumentException` cần được ghi nhận khác nhau.
5. **Đặt verify sau transform:** xác minh bytes cuối cùng trước khi ghi, đóng gói hoặc phát hành.
6. **Kết hợp kiểm tra runtime:** chạy test liên kết, integration test và compatibility test để phát hiện lỗi resolution hoặc hành vi mà verification không thể kết luận.

## 10. Trạng thái phiên bản và tài liệu tham khảo

| Phiên bản | JEP | Trạng thái |
| --- | --- | --- |
| Java 22 | JEP 457 | Class-File API preview lần đầu |
| Java 23 | JEP 466 | Preview lần hai |
| Java 24 | JEP 484 | API chính thức; `ClassFile.verify` không cần preview flag |
| Java 25–27 | Java SE API | API ổn định; ví dụ trong bài đối chiếu với JDK 27 |

- [JEP 457: Class-File API (Preview)](https://openjdk.org/jeps/457) — giới thiệu API trong JDK 22.
- [JEP 466: Class-File API (Second Preview)](https://openjdk.org/jeps/466) — tiếp tục preview trong JDK 23.
- [JEP 484: Class-File API](https://openjdk.org/jeps/484) — hoàn tất API trong JDK 24.
- [ClassFile — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassFile.html) — ba overload `verify`, kết quả và ngoại lệ.
- [ClassFile package — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/package-summary.html) — consistency checks, lazy parsing và mục đích của `ClassFile.verify`.
- [ClassHierarchyResolver — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassHierarchyResolver.html) — resolver mặc định, resource parsing và custom resolver.
- [ClassFile.ClassHierarchyResolverOption — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassFile.ClassHierarchyResolverOption.html) — cấu hình resolver cho verification và stack map generation.
- [JVM Specification, Chapter 4: The `class` File Format](https://docs.oracle.com/en/java/javase/27/docs/specs/jvms/jvms-4.html) — cấu trúc class file, static/structural constraints và verification.

`ClassFile.verify` là bước kiểm tra hữu ích sau compile hoặc bytecode transformation vì nó cho chương trình kết quả verification có cấu trúc thay vì phải chờ class được nạp trong ứng dụng. Hãy dùng nó như một quality gate cho artifact, đồng thời cấu hình hierarchy resolver đúng với môi trường và tiếp tục kiểm tra link, dependency và hành vi ở runtime.
