# Chọn phiên bản class file đích tương thích môi trường chạy

Một ứng dụng Java có thể được biên dịch bằng JDK mới nhưng vẫn phải chạy trên JDK cũ hơn. Để làm được điều đó, cần chọn **mức Java thấp nhất mà hệ thống triển khai phải hỗ trợ** và biên dịch toàn bộ mã nguồn theo mức đó. Phiên bản class file quyết định JVM có đọc được bytecode hay không; API được dùng trong lúc biên dịch quyết định chương trình có gọi được các lớp và phương thức tồn tại trên runtime mục tiêu hay không.

Trong môi trường hiện tại, JDK 27 là bản GA mới nhất; JDK 28 đang ở giai đoạn Early Access. Java 23 tương ứng class-file major version 67, Java 27 là 71. Khi dùng compiler mới để phát hành cho Java 23, lựa chọn thông thường là `javac --release 23`.

## 1. Phiên bản class file là gì?

Mỗi file `.class` có header nhận diện định dạng và hai trường version:

- `magic`: giá trị `0xCAFEBABE`, xác nhận đây là Java class file.
- `minor_version`: phiên bản phụ, trong đó có giá trị đặc biệt dành cho preview.
- `major_version`: phiên bản chính của định dạng class file.

JVM kiểm tra các trường này khi nạp class. Một runtime thường đọc được class file của các phiên bản Java cũ hơn mà nó hỗ trợ, nhưng không thể nạp định dạng class file được tạo cho một phiên bản mới hơn nó chưa hỗ trợ.

Ví dụ, JDK 23 hỗ trợ class file major version 67. Nếu một thư viện được biên dịch mặc định bằng JDK 27, class của nó thường có major version 71. Khi ứng dụng chạy trên JDK 23, JVM có thể dừng lúc nạp class và báo `UnsupportedClassVersionError`.

## 2. Bảng major version thường gặp

| Java release | Class-file major version | Trạng thái |
| --- | ---: | --- |
| Java 8 | 52 | Ổn định |
| Java 11 | 55 | Ổn định |
| Java 17 | 61 | Ổn định |
| Java 21 | 65 | Ổn định |
| Java 22 | 66 | Ổn định |
| Java 23 | 67 | Ổn định |
| Java 24 | 68 | Ổn định |
| Java 25 | 69 | Ổn định |
| Java 26 | 70 | Ổn định |
| Java 27 | 71 | Bản GA mới nhất tại thời điểm biên soạn |
| Java 28 | 72 | JDK Early Access; chưa phải baseline production GA |

Từ Java 9 trở đi, major version tăng một đơn vị theo mỗi Java feature release. JDK 27 hỗ trợ các major version từ 45 đến 71; JDK 28 Early Access đã định nghĩa major version 72. Bảng này giúp đọc lỗi và kiểm tra artifact, nhưng không nên tự đặt major version bằng cách sửa byte trong file `.class`.

## 3. Chọn runtime thấp nhất cần hỗ trợ

Phiên bản đích nên xuất phát từ runtime thực tế trong môi trường triển khai, ví dụ:

| Môi trường triển khai | Mức biên dịch đề xuất | Major version mong đợi |
| --- | --- | ---: |
| Tất cả máy chủ chạy JDK 17 | `--release 17` | 61 |
| Một số máy chủ còn chạy JDK 21 | `--release 21` | 65 |
| Hệ thống đã chuẩn hóa JDK 23 | `--release 23` | 67 |
| Chỉ chạy JDK 27 | `--release 27` | 71 |

Không nên đặt target bằng phiên bản JDK đang cài trên máy build nếu máy chủ production dùng phiên bản thấp hơn. Ví dụ, build bằng JDK 27 nhưng ứng dụng phải chạy trên JDK 21 thì hãy biên dịch theo Java 21.

Việc chọn mức thấp hơn giúp mở rộng phạm vi runtime có thể chạy ứng dụng, nhưng cần cân nhắc các tính năng ngôn ngữ và API cần dùng. Nếu mã nguồn cần một API chỉ có từ JDK 25, không thể chỉ hạ major version xuống 65 rồi kỳ vọng API đó tồn tại trên JDK 21. Khi đó phải chọn một API thay thế, hoặc nâng runtime tối thiểu của sản phẩm.

## 4. Dùng `javac --release` để chọn đúng baseline

`--release N` là cách nên ưu tiên khi dùng một JDK mới để biên dịch cho Java release cũ hơn. Tùy chọn này đồng thời:

1. Áp dụng quy tắc ngôn ngữ của release `N`.
2. Sinh class file tương thích với release `N`.
3. Giới hạn chương trình vào các API Java SE và JDK được cung cấp ở release `N`.

Ví dụ, biên dịch ứng dụng cho Java 23 bằng JDK 27:

```bash
javac --release 23 -d out src/com/example/Main.java
```

Kết quả class thông thường sẽ có major version 67 và minor version 0. Chương trình cũng không thể vô tình gọi một phương thức JDK chỉ xuất hiện từ Java 24, 25 hoặc các bản mới hơn.

Nếu baseline là Java 21:

```bash
javac --release 21 -d out src/com/example/Main.java
```

Nếu baseline là Java 17:

```bash
javac --release 17 -d out src/com/example/Main.java
```

Không kết hợp `--release` với `--source` hoặc `--target`; `--release` đã bao gồm các lựa chọn đó cùng API tương ứng. Giá trị release mà compiler hỗ trợ phụ thuộc phiên bản `javac`; có thể kiểm tra bằng `javac --help`.

## 5. Vì sao chỉ dùng `-source` và `-target` là chưa đủ?

Hai tùy chọn cũ vẫn có ý nghĩa riêng:

- `--source N` chọn cú pháp và quy tắc ngôn ngữ của Java `N`.
- `--target N` chọn định dạng class file đầu ra tương thích với Java `N`.

Nhưng `--target` không giới hạn API mà compiler nhìn thấy. Nếu dùng JDK 27 và chỉ đặt `--source 21 --target 21`, mã nguồn vẫn có thể tham chiếu một phương thức chỉ tồn tại trong JDK 27. Class file có thể mang major version 65, nhưng khi chạy trên JDK 21, JVM vẫn có thể gặp `NoSuchMethodError` hoặc `NoClassDefFoundError` khi đường chạy đó được thực thi.

```bash
# Chỉ chọn cú pháp và class format; không tự giới hạn API JDK 21.
javac --source 21 --target 21 -d out src/com/example/Main.java

# Chọn cả cú pháp, class format và API của Java 21.
javac --release 21 -d out src/com/example/Main.java
```

Nếu buộc phải dùng `--source` và `--target`, cần cung cấp đúng platform classes của runtime mục tiêu. Với JDK 9 trở lên, `javac` có tùy chọn `--system` để trỏ đến JDK tương ứng; với JDK 8 trở xuống, cách cấu hình platform classes khác. Cấu hình thủ công này dễ sai hơn `--release`, vì vậy chỉ dùng khi có yêu cầu đặc biệt mà `--release` không đáp ứng.

## 6. Preview feature làm thay đổi minor version

Từ Java 12, class file dùng preview feature có minor version đặc biệt là `65535`. Ví dụ:

| Class-file version | Ý nghĩa |
| --- | --- |
| `67.0` | Class file Java 23 thông thường |
| `67.65535` | Class file phụ thuộc preview feature của Java 23 |
| `71.0` | Class file Java 27 thông thường |
| `71.65535` | Class file phụ thuộc preview feature của Java 27 |

Class file có minor version `65535` chỉ được nạp bởi đúng Java release đã tạo nó và khi runtime bật preview. Vì thế, class file `67.65535` của Java 23 không thể chạy trên JDK 27, kể cả khi JDK 27 được khởi chạy với `--enable-preview`. Preview feature có thể thay đổi hoặc bị loại bỏ giữa các release, nên class file preview bị ràng buộc với đúng release.

Ví dụ biên dịch và chạy mã dùng preview feature của JDK 27:

```bash
javac --enable-preview --release 27 -d out src/com/example/Main.java
java --enable-preview -cp out com.example.Main
```

Không thể dùng `--enable-preview` để yêu cầu compiler JDK 27 tạo class file phụ thuộc preview của Java 23. Preview chỉ được bật cho release của chính compiler đang dùng. Với thư viện hoặc ứng dụng cần triển khai dài hạn trên nhiều runtime, nên tránh phụ thuộc preview feature.

## 7. Class-file version không đảm bảo toàn bộ dependency tương thích

`--release` chỉ kiểm soát việc biên dịch các source file trong lần gọi compiler đó. Nó không tự biên dịch lại hoặc hạ phiên bản class file của thư viện bên thứ ba.

Một ứng dụng có thể có class chính major 61 nhưng vẫn không chạy trên JDK 17 nếu một dependency chứa class major 69. Tất cả class được nạp trong quá trình chạy đều phải có định dạng mà runtime mục tiêu hỗ trợ. Cần kiểm tra:

- Framework, thư viện và plugin đã chọn có hỗ trợ runtime tối thiểu không.
- Các dependency bắc cầu có class file mới hơn baseline không.
- Annotation processor, bytecode enhancer, agent và công cụ đóng gói có tạo class file theo phiên bản JDK đang chạy hay không.
- Các API JDK được gọi có tồn tại trên runtime tối thiểu không.
- Các nhánh code được tải động, reflection, service provider và native integration có được kiểm tra trên runtime đích không.

Đặc biệt, một thư viện bytecode generator có thể phát class file mới hơn JDK chạy ứng dụng nếu nó mặc định chọn class format theo JDK build hoặc theo cấu hình riêng. Hãy kiểm tra cấu hình target của từng công cụ tạo bytecode, không chỉ cấu hình `javac`.

## 8. Kiểm tra class file đã sinh

### Dùng `javap`

`javap -verbose` hiển thị cả minor và major version:

```bash
javap -verbose -classpath out com.example.Main
```

Trong kết quả, tìm hai dòng tương tự:

```text
minor version: 0
major version: 67
```

Nếu kết quả là `67.0`, class file dùng định dạng thông thường của Java 23. Nếu minor là `65535`, class file phụ thuộc preview feature của release tương ứng.

### Kiểm tra bằng Class-File API

Class-File API là API chuẩn để đọc, tạo và biến đổi class file. API này từng là preview trong JDK 22 (JEP 457), preview lần hai trong JDK 23 (JEP 466), và ổn định từ **JDK 24** theo JEP 484. Trên JDK 24 trở lên, có thể đọc version của class file bằng `ClassModel`:

```java
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.nio.file.Path;

public class InspectClassVersion {
    public static void main(String[] args) throws Exception {
        Path classPath = Path.of("out/com/example/Main.class");
        ClassModel model = ClassFile.of().parse(classPath);

        System.out.printf(
            "major=%d, minor=%d%n",
            model.majorVersion(),
            model.minorVersion()
        );
    }
}
```

Class-File API cũng cung cấp `ClassFile.latestMajorVersion()` để biết major version mới nhất mà runtime hiện tại hỗ trợ. API phù hợp cho công cụ phân tích hoặc biến đổi bytecode. Tuy nhiên, việc parse và transform class file không tự biến một class được viết cho JDK mới thành class tương thích với JDK cũ.

## 9. Không hạ version bằng cách sửa header

Không sửa trực tiếp hai byte `major_version` trong header để làm cho JVM cũ chấp nhận class file mới. Việc đổi số version không loại bỏ các cấu trúc constant-pool, bytecode instruction, attribute hoặc quy tắc xác minh chỉ được runtime mới hỗ trợ.

Ví dụ, class file có thể dùng một bytecode instruction hoặc attribute được giới thiệu sau Java 17. Nếu chỉ sửa major version từ 69 xuống 61, JDK 17 vẫn không hiểu cấu trúc mới và có thể báo lỗi khi đọc hoặc verify class. Class-File API có thể biến đổi các thành phần bytecode, nhưng một phép chuyển đổi tương thích ngược phải thay thế hoặc loại bỏ mọi cấu trúc mới bằng dạng cũ tương đương, đồng thời kiểm tra lại bytecode và API được sử dụng. Đây là công việc backport thực sự, không phải thao tác đổi header.

Nếu có source code, hãy biên dịch lại bằng `--release` phù hợp. Nếu chỉ có bytecode, cần một quy trình backport có hiểu biết về ngữ nghĩa bytecode, dependency và class format; phải kiểm thử trên JVM mục tiêu.

## 10. Cấu hình target trong build tool

Với Maven Compiler Plugin hiện đại, cấu hình release bằng thuộc tính `maven.compiler.release`:

```xml
<properties>
    <maven.compiler.release>21</maven.compiler.release>
</properties>
```

Với Gradle Java plugin, đặt `options.release` cho task biên dịch:

```kotlin
tasks.withType<JavaCompile>().configureEach {
    options.release = 21
}
```

Toolchain và release có hai nhiệm vụ khác nhau. Toolchain chọn JDK được dùng để chạy compiler và các công cụ liên quan; `release` chọn ngôn ngữ, API và class-file target của sản phẩm. Có thể build bằng JDK 27 toolchain nhưng vẫn phát hành class file cho Java 21 bằng `--release 21` hoặc cấu hình tương ứng trong build tool.

## 11. Quy trình chọn và xác minh phiên bản đích

1. Xác định JDK thấp nhất có mặt trong production, container, máy người dùng và môi trường CI cần hỗ trợ.
2. Kiểm tra framework, dependency và công cụ bytecode có hỗ trợ runtime đó không.
3. Chọn `--release` bằng đúng Java feature version của runtime thấp nhất.
4. Tránh preview feature nếu artifact cần chạy trên các release khác nhau hoặc có vòng đời dài.
5. Kiểm tra major/minor version bằng `javap -verbose` hoặc Class-File API.
6. Kiểm tra tất cả class trong artifact và dependency, không chỉ class entry point.
7. Chạy test tích hợp trên đúng JDK thấp nhất được hỗ trợ.
8. Kiểm tra thêm trên JDK mới hơn để phát hiện cảnh báo, thay đổi hành vi hoặc vấn đề tương thích trong tương lai.

Ví dụ, nếu ứng dụng được build bằng JDK 27 nhưng cần chạy trên Java 23, cấu hình `--release 23`, kiểm tra class file có version `67.0`, xác minh các dependency hỗ trợ Java 23 và chạy test bằng chính JDK 23. Chỉ khi tất cả các bước này phù hợp mới có thể kết luận artifact tương thích với runtime mục tiêu.

## Tài liệu tham khảo

- [The `javac` Command — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html) — `--release`, `--source`, `--target` và biên dịch cho release cũ.
- [The Java Virtual Machine Specification, §4.1 — Java SE 27](https://docs.oracle.com/javase/specs/jvms/se27/html/jvms-4.html#jvms-4.1) — cấu trúc class file, major/minor version và preview minor version.
- [ClassFile — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassFile.html) — major version constants, parse, transform và verify.
- [ClassModel — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassModel.html) — `majorVersion()` và `minorVersion()`.
- [ClassFileVersion — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassFileVersion.html) — mô hình version class file và ý nghĩa minor version `65535`.
- [JEP 484: Class-File API](https://openjdk.org/jeps/484) — Class-File API trở thành API chuẩn từ JDK 24.
- [ClassFile — Java SE 28 Early Access API](https://download.java.net/java/early_access/jdk28/docs/api/java.base/java/lang/classfile/ClassFile.html) — version constants của JDK 28 Early Access; tài liệu còn có thể thay đổi.
