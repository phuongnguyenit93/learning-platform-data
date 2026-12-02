# Bật preview bằng `javac --enable-preview --release 24` và `java --enable-preview`

> **Chủ đề:** Cờ tính năng và tương thích trong Java 24. Bài hướng dẫn cách **tái hiện và kiểm thử các tính năng preview của JDK 24**, đồng thời chỉ rõ cách chuyển sang JDK mới hơn. **Tại ngày 29/11/2026, JDK 24 là bản non-LTS đã hết vòng cập nhật thông thường**; chỉ nên dùng để nghiên cứu hoặc kiểm tra tương thích có kiểm soát. Với ứng dụng cần bảo trì lâu dài, ưu tiên một dòng JDK còn nhận bản vá, chẳng hạn **JDK 25 LTS**.

## 1. Preview là gì, vì sao mặc định bị tắt?

**Preview** là trạng thái dành cho tính năng đã có thiết kế, đặc tả và hiện thực đủ để lập trình viên dùng thử, nhưng **chưa cam kết trở thành một phần cố định** của nền tảng Java. Trong bản JDK tiếp theo, tính năng có thể được điều chỉnh, tiếp tục preview, hoàn thiện (*final*) hoặc bị rút lại.

Các cờ thông dụng có trách nhiệm khác nhau:

| Cờ | Nơi sử dụng | Tác dụng |
| --- | --- | --- |
| `javac --enable-preview --release 24` | **Biên dịch bằng `javac` của JDK 24** | Cho phép mã nguồn dùng các preview được hỗ trợ trong **chính Java 24**, đồng thời xác định ngôn ngữ/API đích 24 |
| `java --enable-preview` | **Chạy bằng `java` của JDK 24** | Cho phép JVM nạp/chạy mã phụ thuộc preview **của Java 24** |
| `javac -Xlint:preview` | Biên dịch | Hiển thị cảnh báo chi tiết hơn về chỗ sử dụng preview |
| `--release 24` | Biên dịch | Đặt mức mã nguồn, bytecode và API nền tảng đích là Java 24; **bản thân nó không bật preview** |

**Hai cờ phải đi đúng hai giai đoạn**: compiler phải chấp nhận nguồn preview, và runtime phải được bật để chạy các class có phụ thuộc preview. Bật preview tại compile **không tự động** bật trong JVM của test, IDE, server hoặc container.

**Lưu ý theo phiên bản:** `--enable-preview` cho phép các preview của **phiên bản JDK đang sử dụng**, không phải công tắc bật mọi tính năng từng là preview ở bất cứ phiên bản Java nào. Không có cờ CLI chung để chỉ bật riêng một JEP preview.

## 2. Những tính năng nào thực sự cần preview trong JDK 24?

Trong Java SE 24, các **preview về cú pháp/ngôn ngữ** gồm:

| JEP | Tính năng | Trạng thái **trong Java 24** | Tình trạng cần lưu ý khi nâng cấp |
| --- | --- | --- | --- |
| **JEP 488** | Primitive Types in Patterns, `instanceof`, and `switch` | Preview lần 2 | **Vẫn preview trong Java 27** (JEP 532, lần 5); phải xem đặc tả của từng bản |
| **JEP 492** | Flexible Constructor Bodies | Preview lần 3 | **Final từ Java 25** (JEP 513) |
| **JEP 494** | Module Import Declarations, ví dụ `import module java.base;` | Preview lần 2 | **Final từ Java 25** (JEP 511) |
| **JEP 495** | Simple Source Files and Instance `main` Methods | Preview lần 4 | **Final từ Java 25** dưới tên *Compact Source Files and Instance Main Methods* (JEP 512); có thay đổi API tiện ích nhập/xuất |

JDK 24 còn có **API preview**, tiêu biểu **Scoped Values (JEP 487, lần 4)**, **Structured Concurrency (JEP 499, lần 4)** và **Key Derivation Function API (JEP 478, preview)**. API preview cũng cần kiểm tra đúng đặc tả, chữ ký và điều kiện bật của bản đang sử dụng; **không mặc định là API sản xuất ổn định**. Ví dụ, Scoped Values và KDF API được hoàn thiện trong JDK 25, còn Structured Concurrency vẫn là preview trong JDK 27.

Ngược lại, **không cần `--enable-preview` chỉ để dùng** các khả năng đã được phát hành ổn định trong JDK 24 như **Stream Gatherers (JEP 485)**, **Class-File API (JEP 484)**, cải tiến virtual threads với `synchronized` (**JEP 491**), mật mã **ML-KEM (JEP 496)**, **ML-DSA (JEP 497)**. **AOT Class Loading & Linking (JEP 483)** là khả năng runtime có quy trình/cờ cấu hình riêng, không phải preview của ngôn ngữ. **Vector API (JEP 489)** vẫn là *incubator module*, áp dụng cơ chế `--add-modules jdk.incubator.vector`, khác với preview.

**Quy tắc áp dụng lâu dài:** đọc **JEP và API specification theo đúng phiên bản runtime mục tiêu**. Nhãn preview của Java 24 không được chuyển nguyên xi thành nhãn preview của Java 25, 26 hoặc 27.

## 3. Thực hành: biên dịch và chạy một preview của Java 24

Ví dụ dùng **Module Import Declarations (JEP 494)**, một cú pháp preview trong Java 24 nhưng đã trở thành chính thức ở Java 25. Đây là ví dụ phù hợp để thấy chính xác tác dụng của hai cờ.

### Bước 1 — Xác minh đang dùng đúng JDK 24

Chạy trong cùng terminal sẽ biên dịch:

```sh
java --version
javac --version
```

Với bài thử **Java 24 preview**, cả hai phải thuộc **feature release 24**; chẳng hạn `24.0.x`. Nếu máy có nhiều JDK, kiểm tra đường dẫn thực tế:

```sh
# Linux/macOS
command -v java
command -v javac

# Windows PowerShell/CMD
where.exe java
where.exe javac
```

Một biến `JAVA_HOME` trỏ tới JDK 24 chưa đủ để kết luận hai lệnh trên dùng JDK 24; `PATH`, IDE hoặc toolchain có thể ghi đè. Với môi trường CI, khóa **nhà phân phối, phiên bản build và hệ điều hành** để bài thử có thể tái lập.

### Bước 2 — Tạo `Preview24Demo.java`

```java
import module java.base; // Preview trong JDK 24 (JEP 494)

public class Preview24Demo {
    public static void main(String[] args) {
        List<String> topics = List.of("Java", "24", "preview");
        System.out.println(String.join(" ", topics));
    }
}
```

Trong ví dụ này, `java.util.List` có thể dùng mà không cần `import java.util.List;`, vì `import module java.base;` import theo nhu cầu các kiểu được export từ module `java.base`. Cú pháp `import module` chính là phần cần preview trên JDK 24.

### Bước 3 — Biên dịch với preview

```sh
javac --enable-preview --release 24 Preview24Demo.java
```

Kết quả mong đợi: tạo `Preview24Demo.class`. `javac` có thể in ghi chú mã đang dùng tính năng preview. Muốn thấy cảnh báo chi tiết:

```sh
javac --enable-preview --release 24 -Xlint:preview Preview24Demo.java
```

Để học cách compiler báo lỗi, có thể thử **có chủ đích** lệnh không bật preview:

```sh
javac --release 24 Preview24Demo.java
```

Lệnh cuối **dự kiến thất bại** trên JDK 24 vì `import module` vẫn là cú pháp preview ở bản đó. Đây là thử nghiệm âm tính để xác nhận tính năng thực sự phụ thuộc cờ.

### Bước 4 — Chạy trên JDK 24 với preview

```sh
java --enable-preview Preview24Demo
```

Kết quả:

```text
Java 24 preview
```

Khi đã tạo `.class` dùng preview, chạy `java Preview24Demo` mà thiếu `--enable-preview` sẽ bị JVM từ chối nạp class phụ thuộc preview. Tương tự, **không thể lấy class preview của Java 24 sang JDK 25/26/27 và kỳ vọng `--enable-preview` trên JDK mới sẽ làm nó chạy được**.

### Cách nhanh cho một tệp nguồn

JDK 24 hỗ trợ **source-file mode**: Java launcher biên dịch mã nguồn trong bộ nhớ và chạy luôn.

```sh
java --enable-preview Preview24Demo.java
```

Cách này tiện cho mẫu mã nhỏ. Với dự án thực tế, vẫn nên dùng bước biên dịch và kiểm thử tách biệt để kiểm soát artifact, compiler options và dependencies.

## 4. Vì sao class preview bị ràng buộc vào đúng phiên bản Java?

Java 24 dùng **class-file major version 68**. Khi một class phụ thuộc vào preview của phiên bản này, class file được đánh dấu **minor version 65535** (`0xFFFF`). Quy tắc nạp class của JVM từ chối class preview của **phiên bản khác**, kể cả khi người chạy đã bật preview trên JDK mới.

Có thể kiểm tra sau khi biên dịch ví dụ bằng `javap`:

```sh
javap -verbose Preview24Demo
```

Xem các dòng `major version` và `minor version`: class sử dụng cú pháp preview của ví dụ thường cho thấy **68** và **65535**. Đây là lý do cấu hình “build bằng JDK 24, chạy bằng JDK 25” không thể sử dụng lại nguyên bytecode preview. Hãy **biên dịch lại mã nguồn bằng JDK mục tiêu**, giải quyết các thay đổi API/cú pháp và chạy test.

Phân biệt với **class Java 24 bình thường** (không phụ thuộc preview): major 68, minor thông thường 0; runtime mới hơn thường có thể đọc bytecode cũ, **nhưng vẫn cần kiểm tra thư viện, API bị thay đổi và cờ JVM**. Một runtime cũ hơn Java 24 không hiểu major 68 dù preview có bật hay không.

| Trường hợp | Kỳ vọng |
| --- | --- |
| JDK 24: `javac --enable-preview --release 24` + `java --enable-preview` | **Đúng** cho tính năng preview Java 24 |
| JDK 24: `javac --release 24` với nguồn dùng `import module` | **Lỗi biên dịch** vì preview tắt |
| JDK 24: chạy class preview mà thiếu `java --enable-preview` | **Lỗi nạp class** |
| JDK 25+: chạy lại `.class` đã build từ preview JDK 24 | **Không tương thích class preview cũ**; phải biên dịch lại |
| JDK 24: `javac --enable-preview --release 21` | **Không hỗ trợ** preview Java 21 từ compiler JDK 24 |
| JDK 25+: dùng `javac --enable-preview --release 24` để tái hiện preview Java 24 | **Không hỗ trợ**: preview chỉ thuộc phiên bản hiện tại của compiler |

**Đừng nhầm `--release` với `--enable-preview`:** `--release 24` khóa mức Java đích của quá trình biên dịch; nó không hồi sinh một preview 24 trên compiler 25 và không làm artifact có thể chạy trên JDK 21.

## 5. Áp dụng trong Maven và Gradle

Trong công cụ build, phải cấu hình **compiler**, **JVM chạy test** và **JVM chạy ứng dụng**. Các ví dụ dưới đây dành cho **môi trường học/tương thích JDK 24**, không phải khuyến nghị tạo hệ thống production mới bằng JDK 24.

### Maven: `pom.xml`

Trong dự án dùng `maven-compiler-plugin` từ phiên bản hỗ trợ `enablePreview` (có từ **3.10.1**), cấu hình:

```xml
<properties>
    <maven.compiler.release>24</maven.compiler.release>
    <maven.compiler.enablePreview>true</maven.compiler.enablePreview>
</properties>
```

Đặt JVM arguments cho các test được Maven Surefire khởi chạy:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-surefire-plugin</artifactId>
    <configuration>
        <argLine>--enable-preview</argLine>
    </configuration>
</plugin>
```

Đây là **đoạn cấu hình minh họa** cho mục `<build><plugins>`, không phải toàn bộ `pom.xml`. Trong dự án thực tế cần **ghim phiên bản plugin tương thích** và **hợp nhất** `argLine` đang có (ví dụ các agent thu thập coverage), tránh vô tình xóa những tham số JVM khác. Với integration test được chạy bằng **Failsafe** hoặc runner riêng, cũng phải cấp `--enable-preview` cho JVM tương ứng.

Xác minh Maven dùng đúng JDK:

```sh
mvn --version
mvn test
```

Nếu Maven chạy bởi một JDK khác nhưng dự án chọn JDK qua toolchains, hãy xác nhận **JDK thực sự được Maven Compiler Plugin chọn**, chứ không chỉ nhìn `mvn --version`.

### Gradle Kotlin DSL: `build.gradle.kts`

```kotlin
plugins {
    java
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(24))
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release.set(24)
    options.compilerArgs.add("--enable-preview")
}

tasks.withType<Test>().configureEach {
    jvmArgs("--enable-preview")
}

tasks.withType<JavaExec>().configureEach {
    jvmArgs("--enable-preview")
}
```

`toolchain` chỉ rõ JDK 24 dùng cho biên dịch/chạy các tác vụ Java được cấu hình; bản Gradle phải **hỗ trợ chạy và quản lý toolchain với Java 24**. Các tác vụ riêng như test tích hợp, công cụ sinh mã hoặc chương trình chạy bằng container vẫn cần xác minh JVM và tham số của chính chúng. Với Gradle, có thể kiểm tra bằng:

```sh
./gradlew test
./gradlew run
```

Lệnh `run` chỉ có khi dự án cấu hình application plugin (hoặc một task `run` tương ứng). Trên Windows, dùng `gradlew.bat`.

## 6. Kiểm thử preview đúng cách trong IDE, CI và môi trường triển khai

Mỗi nơi có thể tạo một tiến trình JVM riêng. Một hệ thống build “biên dịch thành công” không đảm bảo các test hoặc runtime triển khai đã bật preview.

| Bối cảnh | Điều phải cấu hình / xác minh |
| --- | --- |
| **Terminal** | `javac` và `java` cùng JDK 24, biên dịch có `--release 24 --enable-preview`, chạy có `--enable-preview` |
| **IDE** | SDK/toolchain là JDK 24; mức ngôn ngữ 24 preview; Run/Debug Configuration đưa `--enable-preview` vào VM options |
| **Unit test** | Compiler cho cả main/test source; JVM chạy JUnit/runner có `--enable-preview` |
| **Integration test** | JVM test fork, service phụ trợ và môi trường dựng trong test có đúng JDK/flags |
| **CI** | Ghim bản JDK 24 cho pipeline tái hiện preview 24, in `java --version`, `javac --version`, chạy âm tính/dương tính cần thiết |
| **JAR/container** | Entry point phải dùng JDK 24 và đặt `--enable-preview` **trước** `-jar` hoặc tên main class |
| **Nâng cấp** | Build sạch bằng JDK đích, kiểm tra preview nào đã final/đổi API, test trên runtime đích và bỏ cờ không cần thiết |

Ví dụ chạy JAR có sử dụng Java 24 preview:

```sh
java --enable-preview -jar app.jar
```

Chỉ sử dụng dòng này trong môi trường tái hiện JDK 24 có kiểm soát. Khi triển khai sản phẩm lâu dài, nên **migrate** sang JDK còn cập nhật, đánh giá trạng thái preview mới và có thể bỏ phụ thuộc preview ở các thành phần quan trọng.

### Kiểm thử hai chiều

Một bộ kiểm thử tối thiểu nên gồm:

1. **Positive compile:** mã preview biên dịch với `javac --enable-preview --release 24`.
2. **Negative compile:** mã có cú pháp preview bị từ chối nếu bỏ `--enable-preview` trên JDK 24.
3. **Positive run:** artifact preview chạy thành công với `java --enable-preview` trên JDK 24.
4. **Negative run:** artifact preview bị từ chối nếu bỏ flag JVM, để xác minh tình trạng phụ thuộc preview.
5. **Migration check:** biên dịch **lại từ source** trên JDK đích, chạy unit/integration test, kiểm tra API và khác biệt hành vi.

Đây là phương pháp hữu ích khi lập tài liệu học hoặc đánh giá khả năng nâng cấp; không nên biến việc chạy JDK 24 không còn bảo trì thành điều kiện bắt buộc của pipeline production vô thời hạn.

## 7. Lỗi thường gặp và hướng xử lý

| Triệu chứng | Nguyên nhân có thể xảy ra | Cách xử lý |
| --- | --- | --- |
| Compiler báo tính năng preview bị tắt | Thiếu `--enable-preview` ở **biên dịch** | Dùng compiler JDK 24 với `javac --enable-preview --release 24` |
| Compiler nói preview chỉ được hỗ trợ cho release hiện tại | Phiên bản `--release` khác phiên bản compiler | Chọn đúng bộ JDK. Với preview 24, phải dùng **`javac` 24** |
| `UnsupportedClassVersionError` hoặc thông báo preview feature không được bật | Chạy sai JDK hoặc JVM chưa bật preview | Đối chiếu `java --version`, class-file version và VM options |
| IDE build được nhưng `mvn test` / `gradlew test` lỗi | JVM chạy test thiếu flag, hoặc build và IDE dùng JDK khác | Cấu hình test runner và toolchain rõ ràng |
| Module import gây xung đột tên kiểu | `import module` có thể nhập nhiều kiểu trùng simple name | Dùng single-type import hoặc tên lớp đầy đủ để giải quyết |
| Chuyển sang JDK mới nhưng cú pháp/API preview không hợp lệ | Tính năng đã final, đổi tên, đổi chữ ký hoặc tiếp tục preview | Đọc spec của JDK đích, sửa source, **clean build** |
| Muốn dùng Stream Gatherers/ML-KEM nhưng nghĩ phải bật preview | Nhầm trạng thái của JEP | Dùng API/provider chuẩn với JDK hỗ trợ; chỉ bật các cờ thực sự cần |

Không nên xử lý lỗi phiên bản bằng việc thêm ngẫu nhiên `--enable-preview` vào mọi lệnh. Đầu tiên hãy xác minh **feature release**, **trạng thái JEP** và **JDK thực tế của tiến trình gặp lỗi**.

## 8. Nâng cấp Java 24 preview sang JDK hiện hành

Với ví dụ `import module java.base;`, từ **JDK 25** trở đi cú pháp đã là tính năng **final**. Khi dùng **`javac`/runtime của JDK 25**, có thể biên dịch lại mã nguồn:

```sh
# Thực hiện khi java và javac đều là JDK 25
javac --release 25 Preview24Demo.java
java Preview24Demo
```

Không còn cần `--enable-preview` **cho riêng cú pháp module import**. Điều này không áp dụng tự động cho các tính năng còn preview khác trong cùng dự án. Để nâng cấp toàn bộ dự án, cần rà soát từng JEP:

- **JEP 494**, **JEP 492**, **JEP 495**: đã thành final từ Java 25 (với JEP 495 có đổi tên thành Compact Source Files và thay đổi cách dùng `IO`).
- **JEP 488**: vẫn preview ở **Java 27**; nếu ứng dụng sử dụng, phải xem kỹ thay đổi của Java 26/27 và dùng preview đúng bản JDK mục tiêu.
- **Scoped Values**: API được final ở Java 25 (**JEP 506**); so sánh API của phiên bản đích trước khi sửa mã.
- **Structured Concurrency**: vẫn preview trong Java 27 (**JEP 533**); không nên coi chữ ký API của JDK 24 là hợp đồng dài hạn.
- **KDF API**: đã final ở Java 25 (**JEP 510**); kiểm tra provider/thuật toán trước khi dùng trong luồng bảo mật thực tế.

Lộ trình thực hành nên là: **xác định preview đang dùng → chọn JDK có hỗ trợ còn hiệu lực → so diff JEP/API → cập nhật mã và build config → clean build → chạy test toàn diện trên JDK đích → cập nhật tài liệu triển khai**. Nếu một tính năng đã final, cân nhắc **gỡ `--enable-preview`** khỏi build và runtime để tránh vô tình phụ thuộc preview khác.

**Không mang `.class` preview Java 24 sang phiên bản mới:** đây là ràng buộc định dạng class của JVM, không phải một cảnh báo có thể bỏ qua.

## 9. Phân biệt preview, incubator và các tùy chọn JVM khác

Một số tính năng gắn với Java 24 thường bị gọi chung là “bật flag”, nhưng cơ chế khác nhau:

| Loại | Ví dụ trong JDK 24 | Công tắc hoặc cách truy cập | Ý nghĩa |
| --- | --- | --- | --- |
| **Preview ngôn ngữ/VM** | `import module`, flexible constructor bodies, primitive patterns | `javac --enable-preview --release 24`; `java --enable-preview` | Chưa final; ràng buộc chặt vào JDK 24 |
| **Preview API** | Scoped Values, Structured Concurrency, KDF API | Dùng đúng JDK/spec; bật preview khi biên dịch/chạy theo hướng dẫn API | Có thể đổi chữ ký hoặc chuyển thành final |
| **Incubator module** | Vector API, `jdk.incubator.vector` | `--add-modules jdk.incubator.vector` theo hướng dẫn incubator | API trong module thử nghiệm; không đồng nghĩa preview |
| **Tính năng chuẩn** | Stream Gatherers, Class-File API, ML-KEM/ML-DSA | Sử dụng API, provider thích hợp; không cần flag preview | Đã là tính năng chính thức ở JDK 24 |
| **Cấu hình runtime** | AOT Class Loading & Linking, GC, tối ưu JVM | Các tham số và quy trình riêng của JDK/runtime | Không biến thành preview chỉ vì có cờ CLI |

Ngay cả khi tên API vẫn giữ nguyên, **điều kiện dùng trong production phụ thuộc vào phiên bản JDK đang được bảo trì**, lộ trình cập nhật bảo mật, hỗ trợ từ nhà cung cấp và kiểm thử hiệu năng/ổn định.

## 10. Checklist thực hành

Trước khi kết luận “đã bật preview thành công”, hãy kiểm tra:

- [ ] Đã xác minh **`java` và `javac` đều thuộc JDK 24** cho bài thử Java 24.
- [ ] Đã xác định **JEP thực sự là preview trong phiên bản đang dùng**.
- [ ] Biên dịch bằng **`javac --enable-preview --release 24`**, không chỉ đặt `--release 24`.
- [ ] Runtime, IDE, JUnit, CI, container và tiến trình test fork đã nhận `java --enable-preview` ở nơi cần thiết.
- [ ] Đã đối chiếu bytecode, warning và ít nhất một trường hợp thiếu cờ.
- [ ] Đã ghi rõ phiên bản JDK, vendor, patch/build, nguồn tải và trạng thái hỗ trợ.
- [ ] Đã có kế hoạch **biên dịch lại trên JDK được hỗ trợ** và loại bỏ những phụ thuộc preview đã không còn cần thiết.

## Nguồn chính thức để tra cứu

- [Oracle Java 24 — Preview Features](https://docs.oracle.com/en/java/javase/24/language/preview-language-and-vm-features.html): quy tắc `javac --enable-preview --release n`, `java --enable-preview`.
- [Oracle JDK 24 — `javac` command](https://docs.oracle.com/en/java/javase/24/docs/specs/man/javac.html): `--release`, `--enable-preview`, `-Xlint:preview`.
- [Oracle JDK 24 — `java` command](https://docs.oracle.com/en/java/javase/24/docs/specs/man/java.html): chạy ứng dụng và source-file mode.
- [Oracle JDK 24 — `javap` command](https://docs.oracle.com/en/java/javase/24/docs/specs/man/javap.html): xem class file bằng `-verbose`.
- [Oracle Java 24 — Language Changes Summary](https://docs.oracle.com/en/java/javase/24/language/java-language-changes-summary.html): bốn preview ngôn ngữ và JEP tương ứng.
- [Oracle JDK 24 — Significant Changes](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html): preview API, tính năng chuẩn, incubator.
- [Oracle Java 27 — Changes by Release](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-release.html): trạng thái đã final hoặc còn preview đến Java 27.
- [Oracle JDK 27 — Significant Changes](https://docs.oracle.com/en/java/javase/27/migrate/significant-changes-jdk-27-release.html): Structured Concurrency preview và các tính năng mới.
- [Java SE 24 & JDK 24 — ClassFile API](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/ClassFile.html): major version Java 24 và `PREVIEW_MINOR_VERSION`.
- [Maven Compiler Plugin — `enablePreview`](https://maven.apache.org/plugins/maven-compiler-plugin/compile-mojo.html): property `maven.compiler.enablePreview`.
- [Gradle — Building Java & JVM Projects](https://docs.gradle.org/current/userguide/building_java_projects.html): compiler, test và run JVM flags.
- [Oracle — Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html): vòng đời non-LTS/LTS để chọn runtime còn nhận bản vá.
