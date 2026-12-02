# Đọc `javap -verify` để bổ sung thông tin kiểm tra class file

Khi một ứng dụng gặp `VerifyError`, hoặc một công cụ biến đổi bytecode tạo ra class file không thể nạp, cần xác định lỗi nằm ở cấu trúc file, bytecode, stack map frame hay môi trường liên kết lúc chạy. `javap` là công cụ đi kèm JDK để đọc cấu trúc class file và giải mã instruction. Kết hợp `-verify`, `-v` và `-c` giúp bổ sung thông tin kiểm tra, metadata và bytecode để điều tra.

Với chương trình cần tự động kiểm tra hàng loạt file, Class-File API cung cấp `ClassFile.verify()` từ Java 24. API trả về danh sách `VerifyError` mà bộ kiểm tra phát hiện. Tuy nhiên, kiểm tra một file độc lập không thay thế hoàn toàn việc JVM nạp và liên kết lớp trong môi trường triển khai thực tế: JVM sử dụng class loader, module layer và class hierarchy thực tế khi verification và resolution diễn ra.

**Trạng thái hiện tại:** JDK 27 vẫn hỗ trợ `javap -verify`, `-v` và `-c`. Class-File API là API chính thức từ Java 24. Cần phân biệt `javap -verify` với tùy chọn `java -verify`: JDK 27 vẫn có tùy chọn của `javap`, trong khi các alias launcher cũ như `java -verify`, `-verifyremote`, `-noverify` và `-Xverify:none` đã bị loại bỏ.

## 1. Class file cần được kiểm tra những gì?

File `.class` là biểu diễn nhị phân mà JVM sử dụng để tạo class hoặc interface. Một class file chứa nhiều phần, trong đó các phần liên quan trực tiếp đến bytecode verification gồm:

- **Phiên bản class file:** cặp major/minor version xác định định dạng mà compiler đã tạo.
- **Constant pool:** tên lớp, tên trường, method descriptor, method handle và các hằng được bytecode tham chiếu.
- **Access flags:** các cờ như `public`, `final`, `abstract`, `interface`, `synthetic`.
- **Method descriptor:** mô tả kiểu tham số và kiểu trả về theo định dạng JVM.
- **`Code` attribute:** giới hạn stack/local, dãy bytecode và exception table của phương thức.
- **`StackMapTable`:** các frame mô tả kiểu của local variables và operand stack tại những điểm trong luồng điều khiển.
- **Attributes khác:** metadata về module, annotation, nest, record, source line và thông tin debug.

Verifier kiểm tra nhiều ràng buộc, ví dụ instruction phải hợp lệ, branch phải nhảy đến đầu instruction, operand stack phải có kiểu phù hợp, local variable phải được dùng đúng kiểu và lời gọi phương thức phải có đối số tương thích với descriptor.

## 2. Dùng `javap -verify`, `-v` và `-c`

JDK 27 mô tả ba tùy chọn như sau:

| Tùy chọn | Công dụng |
| --- | --- |
| `-verify` | In thêm thông tin verification của class |
| `-v` hoặc `-verbose` | In thông tin chi tiết của class, gồm constant pool và attributes |
| `-c` | Giải mã và in các JVM instruction của từng phương thức |
| `-p` hoặc `-private` | Hiển thị tất cả thành viên, kể cả private |
| `-l` | In line number table và local variable table nếu có |
| `-sysinfo` | In đường dẫn, kích thước, ngày và SHA-256 của class file |

Ví dụ đọc một class theo tên đầy đủ trên classpath:

```shell
javap -verify -v -c -p \
  --class-path target/classes \
  com.example.PaymentService
```

Hoặc đưa đường dẫn file `.class` trực tiếp:

```shell
javap -verify -v -c -p \
  target/classes/com/example/PaymentService.class
```

Khi cần xác nhận đúng artifact đang kiểm tra, thêm `-sysinfo`:

```shell
javap -sysinfo -verify -v -c -p \
  target/classes/com/example/PaymentService.class
```

`-verify` bổ sung thông tin verification vào output của `javap`. Tài liệu lệnh không định nghĩa nó như một báo cáo pass/fail có thể thay thế việc chạy verifier trong JVM. Khi cần đọc stack map frame, constant pool và instruction, hãy kết hợp `-v` với `-c`; khi cần kiểm tra tự động theo chương trình, dùng Class-File API hoặc nạp class trong runtime đích.

### Đọc output `-c`

Một đoạn disassembly có thể trông như sau:

```text
public int calculate(int, int);
  Code:
     0: iload_1
     1: iload_2
     2: iadd
     3: ireturn
```

Các con số ở đầu dòng là bytecode offset trong `Code` attribute. `iload_1` và `iload_2` đẩy hai giá trị `int` từ local variable lên operand stack; `iadd` lấy hai giá trị `int` và đẩy kết quả lên stack; `ireturn` trả giá trị `int` từ phương thức.

Khi JVM báo lỗi tại offset, hãy tìm đúng phương thức và offset trong output `-c`. Sau đó kiểm tra instruction ở vị trí đó cùng những instruction trước nó để xác định kiểu dữ liệu nào đang nằm trên operand stack hoặc trong local variable.

### Đọc output `-v`

`-v` cung cấp thông tin giúp diễn giải bytecode:

- `major version` và `minor version`: phiên bản định dạng class file.
- `Constant pool`: ánh xạ các chỉ số `#n` được instruction sử dụng thành tên lớp, trường, phương thức hoặc chuỗi.
- `stack`: giới hạn operand stack của phương thức.
- `locals`: số slot local variable mà phương thức khai báo.
- `Exception table`: vùng instruction được bảo vệ và handler tương ứng.
- `StackMapTable`: frame verification tại các offset trong luồng điều khiển.

Ví dụ rút gọn:

```text
Code:
  stack=2, locals=3, args_size=3
     0: iload_1
     1: iload_2
     2: if_icmpge     10
     5: iload_1
     6: ireturn
     10: iload_2
     11: ireturn
  StackMapTable: number_of_entries = 1
    frame_type = 10 /* same */
```

Stack map frame ghi lại trạng thái kiểu tại một điểm của luồng điều khiển. Với class file hiện đại, verifier dùng những frame này để kiểm tra rằng trạng thái operand stack và local variable tại nhánh đến tương thích với frame đã khai báo. Nếu công cụ sửa instruction nhưng không cập nhật stack map, class file có thể bị JVM từ chối bằng `VerifyError`.

## 3. Dùng Class-File API để nhận danh sách lỗi verification

Class-File API nằm trong package `java.lang.classfile`, module `java.base` và là API chính thức từ Java 24. Trên JDK 27, có thể dùng trực tiếp mà không cần bật Preview.

`ClassFile.verify(Path)` nhận đường dẫn một class file và trả về `List<VerifyError>`:

- Danh sách rỗng nghĩa là API không phát hiện verification error.
- Danh sách có phần tử nghĩa là bộ kiểm tra phát hiện một hoặc nhiều lỗi.
- `IOException` có thể xảy ra khi không đọc được file.
- `IllegalArgumentException` có thể xảy ra nếu class file malformed hoặc có phiên bản không được runtime hiện tại hỗ trợ.

Ví dụ CLI nhỏ:

```java
import java.io.IOException;
import java.lang.classfile.ClassFile;
import java.nio.file.Path;
import java.util.List;

public class VerifyClassFile {
    public static void main(String[] args) throws IOException {
        if (args.length != 1) {
            System.err.println("Usage: java VerifyClassFile <class-file>");
            System.exit(2);
        }

        Path path = Path.of(args[0]);
        List<VerifyError> errors = ClassFile.of().verify(path);

        if (errors.isEmpty()) {
            System.out.println("No verification errors reported.");
            return;
        }

        for (VerifyError error : errors) {
            System.err.println(error);
        }
        System.exit(1);
    }
}
```

Biên dịch và chạy bằng JDK 27:

```shell
javac VerifyClassFile.java
java VerifyClassFile target/classes/com/example/PaymentService.class
```

`VerifyError` trong ví dụ là lớp `java.lang.VerifyError`. `ClassFile.verify()` trả danh sách các lỗi này thay vì ném ngay lỗi đầu tiên như khi JVM từ chối một class lúc liên kết.

### Chọn class hierarchy resolver phù hợp

Verification có thể cần thông tin về quan hệ kế thừa và interface để kiểm tra kiểu. `ClassFile.of()` dùng resolver mặc định `ClassHierarchyResolver.defaultResolver()`. Resolver mặc định dùng reflection để tìm lớp bằng system class loader; nó có thể không tìm thấy class chỉ tồn tại trong custom class loader hoặc môi trường agent.

Nếu class hierarchy nằm trong resource có thể truy cập bằng class loader, có thể cấu hình resolver đọc trực tiếp class file:

```java
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassHierarchyResolver;

ClassFile classFile = ClassFile.of(
        ClassFile.ClassHierarchyResolverOption.of(
                ClassHierarchyResolver.ofResourceParsing(
                        ClassLoader.getSystemClassLoader())));

List<VerifyError> errors = classFile.verify(path);
```

Với ứng dụng có custom class loader, module layer hoặc class hierarchy nằm trong một nguồn riêng, hãy cung cấp resolver tương ứng. Một resolver không tìm thấy kiểu cần thiết có thể làm quá trình kiểm tra thất bại; điều đó cần được phân biệt với kết luận rằng bytecode chắc chắn sai.

## 4. Phân biệt ba lớp kiểm tra

Các công cụ cùng đề cập đến verification nhưng làm việc ở những ranh giới khác nhau:

| Cơ chế | Thực hiện điều gì? | Không chứng minh điều gì? |
| --- | --- | --- |
| `javap -verify -v -c` | In thêm thông tin verification, metadata và bytecode để con người phân tích | Không chứng minh class sẽ được nạp thành công trong class loader/module layer của ứng dụng |
| `ClassFile.verify(Path)` | Kiểm tra class file bằng verifier của Class-File API và class hierarchy resolver được cấu hình | Không tái hiện toàn bộ quá trình load, link, access control và resolution trong runtime đích |
| JVM verification | JVM kiểm tra class khi linking theo JVMS, sử dụng class loader và môi trường runtime thực tế | Không kiểm tra logic nghiệp vụ hoặc bảo đảm chương trình không có bug |

### JVM verification diễn ra khi nào?

JVM thực hiện verification trong giai đoạn linking. Linking bao gồm verification và preparation; resolution các symbolic reference cũng thuộc linking nhưng JVM có thể thực hiện resolution theo kiểu lazy hoặc eager.

Verification bảo đảm binary representation thỏa các ràng buộc cấu trúc và type-safety của JVM. Nó kiểm tra, trong số những điều khác:

- Instruction và operand của instruction có hợp lệ không.
- Branch target có trỏ đến đầu instruction không.
- Operand stack có đúng chiều cao và kiểu tại các điểm điều khiển không.
- Local variable có được đọc sau khi đã có giá trị phù hợp không.
- Lời gọi phương thức có receiver và argument tương thích với descriptor không.
- Đối tượng mới tạo có được khởi tạo đúng trước khi sử dụng không.
- Stack map frame có tương thích với trạng thái kiểu được suy ra từ bytecode không.

Verification có thể khiến JVM tải thêm class hoặc interface để xác định quan hệ kiểu. Tuy nhiên, việc tải thêm không đồng nghĩa tất cả các lớp đó đã được verify, prepare hoặc resolve ngay tại thời điểm ấy. JVM có quyền trì hoãn một số thao tác linking cho đến khi chương trình thực sự dùng symbolic reference.

## 5. Các dạng lỗi verifier thường gặp

Thông báo chính xác phụ thuộc JVM và ngữ cảnh. Những chuỗi dưới đây là dạng thường gặp để định hướng điều tra, không phải danh sách thông báo cố định cho mọi implementation.

| Dạng thông báo | Ý nghĩa thường gặp | Nơi nên kiểm tra |
| --- | --- | --- |
| `Bad type on operand stack` | Kiểu giá trị đang nằm trên operand stack không phù hợp với instruction đang chạy | `-c` tại bytecode offset; descriptor trong constant pool; frame tương ứng trong `StackMapTable` |
| `Bad local variable type` | Local variable chưa được gán trên mọi nhánh hoặc có kiểu không phù hợp khi được đọc | Các lệnh `iload`, `aload`, `istore`, `astore`; luồng điều khiển và frame tại nhánh hợp nhất |
| `Expecting a stackmap frame at branch target` | Một branch target cần frame nhưng class file không có frame phù hợp | `StackMapTable`, offset của jump và công cụ đã biến đổi bytecode |
| `Inconsistent stackmap frames` | Các trạng thái kiểu đi vào cùng một điểm không tương thích với frame hoặc không thể hợp nhất | Kiểu object ở từng nhánh, class hierarchy và frame tại branch target |
| `Illegal target of jump or branch` | Branch nhảy ra ngoài vùng code hoặc vào giữa một instruction | Offset của `goto`, `if_*`, `tableswitch`, `lookupswitch`; chiều dài instruction |
| Lỗi liên quan uninitialized object | Dùng object trước khi constructor phù hợp hoàn tất hoặc gọi constructor sai thứ tự | Chuỗi `new`, `dup`, `invokespecial <init>` và các frame trong constructor |

### Ví dụ: sai kiểu trên operand stack

Giả sử instruction `invokevirtual` yêu cầu receiver là một object tương thích với lớp sở hữu method và các argument phải khớp descriptor. Nếu bytecode transformation để lại một `int` ở vị trí mà verifier mong đợi reference, JVM có thể báo `Bad type on operand stack`.

Cách điều tra:

1. Dùng `javap -c -v` để tìm method và offset trong lỗi.
2. Xác định instruction tại offset đó và descriptor mà constant pool entry tham chiếu.
3. Lần ngược các instruction trước đó để biết giá trị nào được push lên stack.
4. Kiểm tra `StackMapTable` ở branch target gần nhất.
5. Nếu bytecode do transformer sinh ra, kiểm tra transformer có cập nhật stack map và max stack/local đúng cách không.

### Ví dụ: stack map không còn đồng bộ

Bytecode transformer có thể chèn instruction, thay đổi thứ tự nhánh hoặc xóa một basic block. Khi đó offset của frame có thể thay đổi và trạng thái kiểu ở branch target có thể khác với frame cũ.

Không nên giải quyết bằng cách xóa tùy tiện `StackMapTable` hoặc bỏ verification. Hãy dùng bytecode transformation API có khả năng tính lại frame, cung cấp class hierarchy đúng và xác minh lại class file sau khi biến đổi.

## 6. Phân biệt `VerifyError` với lỗi format và lỗi linkage

Không phải mọi lỗi khi nạp class đều là lỗi verifier. Phân loại đúng giúp tránh sửa bytecode khi vấn đề thực sự nằm ở phiên bản class file hoặc dependency runtime.

| Lỗi | Giai đoạn/nguyên nhân điển hình | Hướng xử lý |
| --- | --- | --- |
| `ClassFormatError` | Cấu trúc class file không hợp lệ hoặc không tuân thủ định dạng | Kiểm tra magic, constant pool, attribute length, method descriptor và file có bị cắt cụt không |
| `UnsupportedClassVersionError` | Runtime không hỗ trợ major/minor version của class file | Nâng runtime hoặc biên dịch với `--release` phù hợp |
| `VerifyError` | Bytecode không thỏa static/structural/type constraints của JVM | Kiểm tra instruction, operand stack, local variables và stack map frames |
| `NoClassDefFoundError` | Class cần thiết không có hoặc không thể được định nghĩa trong runtime | Kiểm tra classpath, module path, class loader và packaging |
| `NoSuchMethodError` / `NoSuchFieldError` | Symbolic reference không tìm được thành viên tương ứng khi resolution | Kiểm tra binary compatibility và phiên bản dependency thực sự được nạp |
| `IllegalAccessError` | Thành viên hoặc kiểu được tham chiếu không truy cập được theo runtime access rules | Kiểm tra access modifier, module exports và module readability |
| `IncompatibleClassChangeError` | Cách dùng class/interface hoặc static/instance không tương thích với định nghĩa được nạp | Kiểm tra opcode và phiên bản binary của dependency |

Verifier có thể kiểm tra một method reference được mã hóa đúng cấu trúc và descriptor hợp lệ mà không chứng minh method đó thực sự tồn tại trong dependency được triển khai. Việc tồn tại và quyền truy cập của thành viên được kiểm tra khi symbolic reference được resolve. Vì thế, một class file có thể vượt qua kiểm tra verifier nhưng vẫn gặp `NoSuchMethodError`, `NoClassDefFoundError` hoặc lỗi linkage khác khi chạy.

## 7. Kiểm tra phiên bản class file trước khi điều tra sâu

Trong output `javap -v`, kiểm tra hai dòng:

```text
minor version: 0
major version: 71
```

JDK 27 hỗ trợ major version 71. Với class file dùng Preview của Java 27, minor version là `65535` và runtime phải bật Preview tương ứng. Class file Preview của release cũ không thể được nạp bằng JDK 27 chỉ vì runtime đã mới hơn; class file Preview chỉ được nạp bởi JVM của release tương ứng.

Class-File API cũng cung cấp `ClassFile.latestMajorVersion()` và `latestMinorVersion()` để biết giới hạn định dạng mà runtime hiện tại hỗ trợ. Nếu `parse()` không chấp nhận file vì phiên bản quá mới hoặc malformed, cần xử lý đây là lỗi đọc/format trước khi diễn giải kết quả verifier.

## 8. Một quy trình điều tra thực tế

Khi nhận được một class file gây `VerifyError`, có thể làm theo trình tự:

1. **Xác định đúng file đang được nạp.** Dùng `javap -sysinfo` hoặc kiểm tra classpath/module path để phát hiện class trùng tên trong nhiều JAR.
2. **Đọc metadata và bytecode.** Chạy `javap -verify -v -c -p` trên đúng file.
3. **Đọc offset trong lỗi.** Tìm method và instruction tại offset được JVM báo.
4. **Đối chiếu frame.** Kiểm tra `StackMapTable`, nhánh điều khiển và kiểu của operand stack/local variables.
5. **Kiểm tra công cụ biến đổi.** Xác định bytecode đã qua obfuscator, enhancer, agent, weaver hay instrumenter nào; xác nhận công cụ hỗ trợ class-file version hiện tại.
6. **Chạy Class-File API verifier.** Dùng `ClassFile.verify()` và resolver phù hợp để thu thập lỗi trước khi triển khai.
7. **Tái hiện trong runtime đích.** Dùng đúng JDK, classpath/module path, class loader và dependency của môi trường thực tế.
8. **Phân loại lỗi.** Nếu là `VerifyError`, sửa bytecode/frame; nếu là lỗi format, sửa file hoặc version; nếu là linkage error, sửa dependency hoặc runtime configuration.

Ví dụ lệnh kiểm tra kết hợp:

```shell
# Đọc class file và xác định đúng artifact.
javap -sysinfo -verify -v -c -p \
  target/classes/com/example/PaymentService.class

# Kiểm tra bằng Class-File API.
java VerifyClassFile target/classes/com/example/PaymentService.class

# Sau đó chạy integration test bằng đúng JDK và dependency của ứng dụng.
```

## 9. Những nhầm lẫn cần tránh trên JDK 27

- `javap -verify` vẫn là tùy chọn của công cụ disassembler trong JDK 27.
- `java -verify` là alias launcher cũ và đã bị loại bỏ trong JDK 27. Không dùng lệnh này để thay thế `javap -verify`.
- `-verifyremote`, `-noverify` và `-Xverify:none` cũng đã bị loại bỏ trong JDK 27. Không hướng dẫn tắt bytecode verification để “sửa” lỗi.
- `-v` hiển thị metadata chi tiết; `-c` hiển thị instruction; hai tùy chọn này bổ sung cho thông tin `-verify`.
- `ClassFile.verify()` là API ổn định từ Java 24, không cần `--enable-preview` trên JDK 27.
- Kết quả không có lỗi từ Class-File API không chứng minh class sẽ link thành công trong mọi môi trường. Cần resolver phù hợp và kiểm tra runtime thực tế.
- Một class file hợp lệ về verifier vẫn có thể có lỗi logic, lỗi API, lỗi quyền truy cập module hoặc lỗi resolution khi chạy.

## 10. Tài liệu tham khảo

- [The `javap` Command (Java SE 27)](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javap.html) — định nghĩa `-verify`, `-v`, `-c`, `-p`, `-sysinfo` và cách chọn class file.
- [ClassFile (Java SE 27 API)](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassFile.html) — `verify(Path)`, `verify(byte[])`, `verify(ClassModel)` và các giới hạn khi parse.
- [ClassHierarchyResolver (Java SE 27 API)](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassHierarchyResolver.html) — cách cung cấp class hierarchy cho verification và lựa chọn resolver theo class loader/resource.
- [ClassFile.ClassHierarchyResolverOption (Java SE 27 API)](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassFile.ClassHierarchyResolverOption.html) — resolver mặc định và khi nào cần thay thế.
- [The Java Virtual Machine Specification, Chapter 4 (Java SE 27)](https://docs.oracle.com/en/java/javase/27/docs/specs/jvms/jvms-4.html) — định dạng class file, static/structural constraints, verification type checking và StackMapTable.
- [The Java Virtual Machine Specification, Chapter 5 (Java SE 27)](https://docs.oracle.com/en/java/javase/27/docs/specs/jvms/jvms-5.html) — loading, linking, verification và resolution của symbolic reference.
- [JDK 27 Removed Tools and Components](https://docs.oracle.com/en/java/javase/27/migrate/removed-tools-components.html) — các launcher option `-verify`, `-verifyremote`, `-noverify` và `-Xverify:none` đã bị loại bỏ.
