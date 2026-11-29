# Trạng thái của Class-File API: preview lần hai ở Java 23, chính thức từ Java 24

Class-File API là thư viện chuẩn để đọc, tạo và biến đổi tệp `.class` của Java. API này đáng chú ý trong nhóm cải tiến thư viện và công cụ quanh Java 23 vì nó cung cấp một mô hình có cấu trúc cho bytecode, constant pool, field, method và attribute. Điểm cần cập nhật khi học chủ đề này là trạng thái preview chỉ đúng với Java 23: API đã trở thành API chính thức từ Java 24 và vẫn có mặt trong JDK 27.

Khi đọc tài liệu hoặc mã nguồn cũ, hãy phân biệt ví dụ viết cho bản preview Java 23 với cách dùng API ổn định hiện nay. Các ví dụ trong bài này dùng API đã được chuẩn hóa, yêu cầu JDK 24 trở lên và không cần bật preview.

## 1. Lịch sử và trạng thái hiện tại

Class-File API được phát triển qua ba mốc chính:

| Phiên bản JDK | JEP | Trạng thái | Ý nghĩa |
| --- | --- | --- | --- |
| Java 22 | [JEP 457](https://openjdk.org/jeps/457) | Preview lần đầu | Đưa API đọc, tạo và biến đổi class file vào JDK để nhận phản hồi từ cộng đồng. |
| Java 23 | [JEP 466](https://openjdk.org/jeps/466) | Preview lần hai | Tiếp tục hoàn thiện thiết kế trước khi chuẩn hóa. Đây là trạng thái được nhắc đến trong tiêu đề bài học. |
| Java 24 | [JEP 484](https://openjdk.org/jeps/484) | Chính thức | API được hoàn tất và trở thành một phần ổn định của Java SE. |
| Java 25, 26 và 27 | Java SE API | API chuẩn | Có thể sử dụng như thư viện nền tảng thông thường trên các JDK này. |

Tính đến JDK 27, `java.lang.classfile.ClassFile` vẫn được ghi nhận là có từ phiên bản 24 (`Since: 24`). Vì vậy, mốc áp dụng thực tế hiện nay là **JDK 24 trở lên**. Mã nguồn mới chạy trên các JDK này không cần `--enable-preview` cho Class-File API.

Trong giai đoạn Java 23, API vẫn là preview. Việc biên dịch và chạy mã dùng preview phải bật `--enable-preview` trên đúng phiên bản JDK tương ứng. Không nên lấy các ví dụ preview đó làm cấu hình mặc định cho dự án mới. Nếu dự án bắt buộc chạy trên JDK 23, cần kiểm tra đúng tài liệu Java 23 và chấp nhận ràng buộc của preview; nếu có thể chọn JDK đích từ 24 trở lên, hãy dùng API chính thức.

## 2. Vì sao cần đọc tệp `.class`?

Trình biên dịch `javac` chuyển mã nguồn Java thành tệp `.class`. Tệp này lưu biểu diễn mà JVM hiểu, không lưu nguyên văn mã nguồn ban đầu. Một class file thường chứa các phần sau:

| Thành phần | Nội dung |
| --- | --- |
| Magic number | Bốn byte nhận diện định dạng class file, có giá trị `0xCAFEBABE`. |
| Phiên bản | Major và minor version, cho biết phiên bản định dạng class file và một số trạng thái đặc biệt như preview. |
| Constant pool | Các hằng số và tham chiếu được bytecode sử dụng, chẳng hạn tên class, tên method, descriptor, chuỗi và giá trị số. |
| Khai báo class | Access flags, class hiện tại, superclass và các interface. |
| Field và method | Tên, descriptor, cờ truy cập và các attribute liên quan. |
| Attribute | Metadata như annotation, generic signature, thông tin debug, exception và nội dung bytecode của method. |

Với method có phần thân, attribute `Code` chứa các lệnh bytecode, giới hạn stack và local variable, bảng xử lý exception cùng những metadata liên quan. Đây là dữ liệu mà công cụ phân tích bytecode hoặc instrumentation cần truy cập.

Đọc class file hữu ích trong các tình huống như:

- Phân tích dependency thực tế được tham chiếu trong bytecode, kể cả dependency không thể suy ra đầy đủ chỉ từ import trong source.
- Kiểm tra method, field, annotation, generic signature hoặc phiên bản bytecode của một thư viện đã biên dịch.
- Xây dựng công cụ kiểm tra chất lượng, kiểm tra tương thích hoặc rà soát artifact trước khi phát hành.
- Phát triển framework, agent hoặc công cụ instrumentation cần đọc và có thể biến đổi bytecode.
- Phân tích class file mà không cần nạp class đó vào JVM như khi dùng reflection.

## 3. Class-File API giải quyết vấn đề gì?

Trước khi có API chuẩn, công cụ Java thường dựa vào thư viện bytecode bên ngoài hoặc tự đọc định dạng nhị phân. Tự xử lý class file đòi hỏi hiểu chi tiết cấu trúc constant pool, attribute, descriptor, opcode, nhãn nhảy và các thay đổi của định dạng qua từng phiên bản Java. Việc tự duy trì bộ đọc hoặc bộ ghi có thể trở nên khó khăn khi JVM bổ sung cấu trúc mới.

Class-File API đưa khả năng xử lý đó vào JDK. API nằm trong module `java.base`, với các package chính:

| Package | Vai trò |
| --- | --- |
| `java.lang.classfile` | Mô hình class file, phần tử, builder, transform và các thao tác đọc/ghi chính. |
| `java.lang.classfile.attribute` | Mô hình các attribute của class file. |
| `java.lang.classfile.constantpool` | Mô hình các entry trong constant pool. |
| `java.lang.classfile.instruction` | Mô hình các lệnh bytecode và pseudo-instruction. |

API cung cấp ba nhóm khả năng liên kết với nhau:

1. **Đọc (parse):** chuyển byte array hoặc đường dẫn tệp `.class` thành mô hình có thể duyệt và truy vấn.
2. **Tạo (build):** tạo class file thông qua các builder có kiểu rõ ràng.
3. **Biến đổi (transform):** đọc một class file, giữ lại những phần cần thiết, thay đổi hoặc loại bỏ phần được chọn rồi tạo ra class file mới.

API không yêu cầu class phải được nạp hoặc khởi tạo. Đây là khác biệt quan trọng so với reflection: reflection làm việc với class đã được JVM nạp, còn Class-File API làm việc trực tiếp với biểu diễn class file. Vì thế, API phù hợp cho phân tích tĩnh, công cụ build và xử lý thư viện trước khi ứng dụng chạy.

## 4. Mô hình dữ liệu: model, element và instruction

Điểm cốt lõi của API là biểu diễn cấu trúc class file thành các model và element thay vì buộc người dùng tự tính offset trong mảng byte.

- `ClassFile` là context cung cấp các thao tác parse, build, transform và verify. `ClassFile.of()` tạo context với các tùy chọn mặc định.
- `ClassModel` biểu diễn một class file. Có thể truy cập các phần chính bằng những phương thức như `fields()`, `methods()`, `interfaces()`, `flags()`, `majorVersion()` và `minorVersion()`.
- `FieldModel` biểu diễn một field; `MethodModel` biểu diễn một method. Mỗi model cung cấp metadata và các phần tử con tương ứng.
- `CodeModel` biểu diễn phần thân của method, tức attribute `Code`. Có thể duyệt các `CodeElement` theo thứ tự xuất hiện.
- Các kiểu như `InvokeInstruction`, `FieldInstruction` và `BranchInstruction` mô tả từng nhóm lệnh bytecode. Các pseudo-instruction biểu diễn nhãn, số dòng, local variable hoặc vùng bắt exception.

Ví dụ, để tìm các class mà một method gọi đến, chương trình có thể duyệt method, lấy `CodeModel`, rồi lọc các `InvokeInstruction`. Để phân tích truy cập field, có thể tìm `FieldInstruction`. Cách duyệt này giữ được mối quan hệ giữa class, method và các lệnh bên trong method.

Class-File API còn dùng các kiểu descriptor trong `java.lang.constant`, chẳng hạn `ClassDesc` và `MethodTypeDesc`, để biểu diễn tên class và kiểu method dưới dạng có cấu trúc. Cách này giảm phụ thuộc vào chuỗi descriptor tự ghép và giúp các thao tác build hoặc transform rõ ràng hơn.

Một đặc điểm cần nhớ là các model được phân tích theo nhu cầu (lazy). `ClassModel` là mô tả bất biến của class file, nhưng các phần bên trong chỉ được phân tích khi được truy cập. Vì vậy, lỗi định dạng có thể xuất hiện lúc gọi accessor chứ không nhất thiết ngay tại thời điểm `parse`. Tài liệu API cũng lưu ý các model được nạp lười có thể không an toàn khi dùng đồng thời từ nhiều thread; không nên mặc định chia sẻ cùng một model cho nhiều thread mà không thiết kế đồng bộ phù hợp.

## 5. Đọc metadata của một class file

Ví dụ dưới đây đọc một class file từ đường dẫn, in phiên bản định dạng, danh sách field và danh sách method. Mã sử dụng API ổn định từ JDK 24.

```java
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.lang.classfile.FieldModel;
import java.lang.classfile.MethodModel;
import java.nio.file.Path;

public class ReadClassFile {
    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException(
                    "Usage: java ReadClassFile <path-to-class-file>");
        }

        Path classPath = Path.of(args[0]);
        ClassModel model = ClassFile.of().parse(classPath);

        System.out.printf("Class-file version: %d.%d%n",
                model.majorVersion(), model.minorVersion());

        System.out.println("Fields:");
        for (FieldModel field : model.fields()) {
            System.out.printf("  %s%n", field.fieldName().stringValue());
        }

        System.out.println("Methods:");
        for (MethodModel method : model.methods()) {
            System.out.printf("  %s%n", method.methodName().stringValue());
        }
    }
}
```

Giả sử class cần kiểm tra đã được biên dịch thành `out/com/example/Order.class`, có thể chạy chương trình bằng JDK 24 trở lên:

```bash
javac ReadClassFile.java
java ReadClassFile out/com/example/Order.class
```

`ClassFile.of().parse(Path)` đọc trực tiếp từ đường dẫn. Nếu chương trình đã có byte array, có thể dùng overload `parse(byte[])`. Hai cách đều trả về `ClassModel` để truy cập metadata.

Ví dụ cũng in major và minor version. Các hằng số `ClassFile.JAVA_23_VERSION` và `ClassFile.JAVA_24_VERSION` giúp đối chiếu major version với phiên bản Java khi biên dịch bằng JDK 24; những hằng số cho các bản Java mới hơn được bổ sung theo từng JDK, chẳng hạn `JAVA_27_VERSION` có từ JDK 27. Không nên tự duy trì bảng số phiên bản nếu chương trình có thể dùng hằng số đã có trong JDK đích. Khi cần biết runtime hiện tại hỗ trợ đến major version nào, gọi `ClassFile.latestMajorVersion()`.

## 6. Đọc các lệnh gọi trong bytecode

Metadata cho biết method nào tồn tại; `CodeModel` cho phép đi sâu vào phần thân method. Ví dụ sau in ra class và method đích của từng lệnh gọi method trong class file:

```java
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.lang.classfile.CodeElement;
import java.lang.classfile.MethodModel;
import java.lang.classfile.instruction.InvokeInstruction;
import java.nio.file.Path;

public class ListInvocations {
    public static void main(String[] args) throws Exception {
        ClassModel model = ClassFile.of().parse(Path.of(args[0]));

        for (MethodModel method : model.methods()) {
            method.code().ifPresent(code -> {
                for (CodeElement element : code) {
                    if (element instanceof InvokeInstruction invoke) {
                        System.out.printf("%s -> %s.%s%n",
                                method.methodName().stringValue(),
                                invoke.owner().asInternalName(),
                                invoke.name().stringValue());
                    }
                }
            });
        }
    }
}
```

`MethodModel.code()` trả về `Optional<CodeModel>` vì method abstract hoặc native không có phần thân bytecode thông thường. Dùng `ifPresent` giúp xử lý trường hợp đó mà không giả định mọi method đều có `Code` attribute.

`InvokeInstruction` mô tả các lệnh gọi method như `invokevirtual`, `invokestatic`, `invokespecial` và `invokeinterface`. Lệnh `invokedynamic` có mô hình riêng là `InvokeDynamicInstruction`, nên cần xử lý riêng nếu mục tiêu là thống kê mọi dạng call site. Tương tự, truy cập field được mô hình hóa bằng `FieldInstruction`; không thể suy ra mọi dependency chỉ bằng cách tìm lệnh gọi method.

## 7. Khi nào dùng `javap`, khi nào dùng Class-File API?

JDK vẫn cung cấp `javap` để xem nhanh nội dung class file từ dòng lệnh. Ví dụ:

```bash
javap -p -c -v out/com/example/Order.class
```

Trong đó:

- `-p` hiển thị cả thành viên private.
- `-c` hiển thị các lệnh bytecode của method.
- `-v` hiển thị thông tin chi tiết như constant pool và attribute.

`javap` phù hợp khi cần kiểm tra thủ công một class hoặc tìm nguyên nhân một khác biệt trong bytecode. Class-File API phù hợp khi cần biến việc đọc đó thành logic của chương trình: duyệt hàng loạt class, tạo báo cáo, lọc instruction, kiểm tra quy tắc hoặc tự động biến đổi class file.

Hai công cụ phục vụ các cách làm việc khác nhau và có thể bổ trợ cho nhau. Dùng `javap` để quan sát nhanh một artifact, sau đó dùng Class-File API khi cần tự động hóa việc phân tích.

## 8. Kiểm tra tính hợp lệ và các giới hạn cần biết

Class-File API cung cấp `verify` để kiểm tra class file và trả về danh sách `VerifyError`. Ví dụ:

```java
import java.lang.classfile.ClassFile;
import java.nio.file.Path;
import java.util.List;

public class VerifyClassFile {
    public static void main(String[] args) throws Exception {
        List<VerifyError> errors = ClassFile.of().verify(Path.of(args[0]));

        if (errors.isEmpty()) {
            System.out.println("No verification errors found.");
        } else {
            errors.forEach(System.out::println);
        }
    }
}
```

Khi đưa API vào công cụ thực tế, cần lưu ý:

1. **Phiên bản class file phải được runtime hỗ trợ.** `parse` có thể ném `IllegalArgumentException` nếu file sai định dạng hoặc dùng phiên bản class file mới hơn khả năng hỗ trợ của JDK đang chạy. Dùng `ClassFile.latestMajorVersion()` để biết giới hạn của runtime hiện tại; khi xử lý bytecode mới, hãy nâng JDK hoặc chọn công cụ có hỗ trợ định dạng đó.
2. **Lỗi có thể xuất hiện trong lúc duyệt.** Do parse lười, việc tạo `ClassModel` thành công không đảm bảo mọi attribute và constant pool entry đều hợp lệ. Các accessor có thể ném `IllegalArgumentException` khi chạm đến dữ liệu hỏng.
3. **Attribute tùy biến cần cách diễn giải phù hợp.** Attribute không được nhận diện có thể được cung cấp dưới dạng `UnknownAttribute`. Nếu cần đọc cấu trúc riêng của một attribute, cấu hình `AttributeMapperOption` và triển khai mapper tương ứng.
4. **Verify không thay thế toàn bộ quy trình kiểm thử.** Kết quả verify hỗ trợ phát hiện lỗi class file, nhưng ứng dụng vẫn cần kiểm thử hành vi, tương thích thư viện và các điều kiện chạy thực tế.
5. **Tạo hoặc biến đổi bytecode cần hiểu ngữ nghĩa JVM.** Builder giúp tạo cấu trúc đúng định dạng, nhưng người viết vẫn phải bảo đảm logic instruction, nhãn nhảy, exception handler và stack map phù hợp. Với class hierarchy không có sẵn trên system class loader, việc tạo stack map hoặc verify có thể cần cấu hình `ClassHierarchyResolverOption`.

Class-File API là thư viện chuẩn từ Java 24, nhưng điều đó không có nghĩa mọi dự án cần loại bỏ thư viện bytecode bên ngoài. Nếu thư viện của bạn phải chạy trên JDK trước 24, đang tích hợp sâu với ASM hoặc cần khả năng tương thích hệ sinh thái cụ thể, hãy tiếp tục đánh giá thư viện đó theo yêu cầu thực tế. Với công cụ mới chỉ nhắm đến JDK 24 trở lên, API chuẩn là lựa chọn đáng cân nhắc vì có sẵn trong JDK và không cần thêm dependency chỉ để parse, build hoặc transform class file.

## 9. Cách áp dụng trong dự án Java hiện đại

Khi thêm xử lý class file vào một dự án, có thể đi theo quy trình sau:

1. Xác định mục tiêu: chỉ đọc metadata, phân tích instruction, xác minh hay cần biến đổi class file.
2. Xác định JDK tối thiểu mà ứng dụng phải hỗ trợ. Dùng API ổn định trực tiếp khi mức tối thiểu là Java 24 trở lên.
3. Bắt đầu bằng `ClassFile.of().parse(Path)` hoặc `parse(byte[])`, sau đó chỉ truy cập model và attribute cần thiết.
4. Nếu phân tích bytecode, duyệt `MethodModel.code()` và phân loại `CodeElement` theo kiểu instruction; xử lý riêng `InvokeDynamicInstruction` nếu thống kê call site.
5. Nếu cần ghi lại hoặc biến đổi class, dùng builder/transform tương ứng, kiểm tra kết quả bằng `ClassFile.verify` và kiểm thử trên môi trường chạy mục tiêu.
6. Với attribute tùy biến hoặc class hierarchy đặc thù, cấu hình mapper và resolver thay vì giả định tùy chọn mặc định phù hợp mọi artifact.

Không nên chọn Class-File API chỉ vì dự án dùng Java 23. Lý do sử dụng hiện nay là dự án chạy trên JDK 24 trở lên và cần xử lý class file bằng API nền tảng ổn định. Java 23 có ý nghĩa trong lịch sử phát triển của API: đó là lần preview thứ hai trước khi JEP 484 hoàn tất nó ở Java 24.

## 10. Tài liệu tham khảo

- [JEP 457: Class-File API (Preview)](https://openjdk.org/jeps/457) — bản preview đầu tiên ở JDK 22.
- [JEP 466: Class-File API (Second Preview)](https://openjdk.org/jeps/466) — lần preview thứ hai ở JDK 23.
- [JEP 484: Class-File API](https://openjdk.org/jeps/484) — API được hoàn tất ở JDK 24.
- [Package `java.lang.classfile` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/package-summary.html) — mô hình đọc, duyệt, tạo và biến đổi class file.
- [Interface `ClassFile` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassFile.html) — các thao tác `parse`, `build`, `transformClass`, `verify` và giới hạn phiên bản.
- [Package `java.lang.classfile.instruction` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/instruction/package-summary.html) — các kiểu instruction và pseudo-instruction.
- [Lệnh `javap` — JDK 27 Tool Specifications](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javap.html) — cú pháp và tùy chọn xem class file.
- [JVM Specification, Chapter 4: The `class` File Format](https://docs.oracle.com/javase/specs/jvms/se27/html/jvms-4.html) — đặc tả định dạng class file.
