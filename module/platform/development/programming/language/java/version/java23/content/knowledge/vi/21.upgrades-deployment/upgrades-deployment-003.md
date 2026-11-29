# Nâng cấp và triển khai

## Biên dịch lại ví dụ preview khi chuyển phiên bản JDK

Preview feature cho phép thử nghiệm một tính năng Java đã có thiết kế, đặc tả và triển khai, nhưng chưa được cam kết là vĩnh viễn. Vì vậy, ví dụ dùng preview phải được biên dịch và chạy bằng đúng phiên bản JDK đã cung cấp preview đó. Khi nâng JDK, hãy đọc lại trạng thái JEP, cập nhật mã nguồn theo API/ngữ nghĩa của release mới rồi biên dịch lại. **Không thể dùng `--enable-preview` của JDK mới để mở class file preview được tạo bởi JDK cũ.**

Trong JDK 27, preview feature vẫn tồn tại ở cả ngôn ngữ và API. Ví dụ, Primitive Types in Patterns, `instanceof`, and `switch` là preview lần thứ năm (JEP 532); Lazy Constants là preview lần thứ ba (JEP 531); Structured Concurrency là preview lần thứ bảy (JEP 533). Vector API là incubator, một cơ chế khác với preview. Các trạng thái này được ghi trong JDK 27 Release Notes và có thể thay đổi ở release sau.

### 1. Preview feature có vòng đời riêng

Một preview feature là tính năng đã đủ hoàn chỉnh để nhà phát triển thử nghiệm và phản hồi, nhưng chưa phải hợp đồng ổn định của Java SE. Sau một hoặc nhiều vòng preview, tính năng có thể:

- Trở thành tính năng chính thức, có thể kèm thay đổi cú pháp, API hoặc ngữ nghĩa.
- Tiếp tục preview ở release tiếp theo, có thể giữ nguyên hoặc điều chỉnh.
- Bị rút lại hoặc loại bỏ nếu thiết kế chưa phù hợp.

Mỗi release có tập preview feature riêng. Khi chuyển từ JDK N sang JDK N+1, không được giả định preview của N vẫn tồn tại hoặc giữ nguyên. Cần xem JEP và tài liệu của release đích để xác định tính năng đã được hoàn tất, tiếp tục preview hay bị rút lại.

Preview không phải cơ chế bật riêng từng tính năng. `--enable-preview` bật các preview feature mà release hiện tại cung cấp. JDK 27 phân biệt rõ preview language feature, preview API và incubator API; đừng dùng trạng thái incubator thay cho preview. Ví dụ Vector API trong JDK 27 vẫn là incubator module `jdk.incubator.vector`, không phải preview feature chỉ cần bật bằng `--enable-preview`.

### 2. Phải bật preview ở cả compiler và runtime

Để dùng preview feature từ JDK release N, cần đáp ứng đồng thời hai điều kiện:

1. Biên dịch bằng `javac` của chính JDK N và bật `--enable-preview` cùng `--release N` hoặc `-source N`.
2. Chạy chương trình bằng `java` của chính JDK N và bật `--enable-preview`.

Ví dụ dùng primitive type pattern của JDK 27:

```java
public class PreviewPatternExample {
    public static void main(String[] args) {
        Object value = Integer.valueOf(42);

        if (value instanceof int number) {
            System.out.println("Giá trị int: " + number);
        }
    }
}
```

Biên dịch và chạy bằng JDK 27:

```bash
javac --enable-preview --release 27 -d out PreviewPatternExample.java
java --enable-preview -cp out PreviewPatternExample
```

Nếu bỏ `--enable-preview` ở bước biên dịch, compiler báo preview feature đang bị tắt. Nếu biên dịch thành công nhưng chạy mà không bật `--enable-preview`, JVM từ chối class file phụ thuộc preview feature. Cờ ở compiler và cờ ở runtime giải quyết hai bước khác nhau; chỉ thêm một trong hai là chưa đủ.

`--enable-preview` là tùy chọn của tiến trình compiler hoặc JVM, không phải cấu hình được lưu trong JAR để tự bật khi người khác chạy ứng dụng. Mọi môi trường thực thi có thể nạp class phụ thuộc preview đều phải bật tùy chọn này và dùng đúng JDK release.

Nếu một thư viện đóng gói class file preview, ứng dụng phụ thuộc thư viện đó cũng chịu ràng buộc cùng JDK release và runtime flag. Vì thế, phát hành thư viện công khai có class file preview sẽ buộc người dùng thư viện khóa phiên bản JDK tương ứng. Chỉ làm điều này khi người tiêu thụ chấp nhận rõ ràng giới hạn đó; với thư viện cần tương thích rộng, ưu tiên API đã final.

### 3. Ràng buộc của `--release`, `-source` và `-target`

Các tùy chọn này giải quyết những phần khác nhau của quá trình biên dịch:

| Tùy chọn | Vai trò | Giới hạn cần nhớ |
|---|---|---|
| `--release N` | Chọn quy tắc ngôn ngữ, class-file target và tập API Java/JDK được phép dùng của release N. | Không thể kết hợp với `--source`/`-source` hoặc `--target`/`-target`. Khi dùng preview, N phải là release của chính compiler JDK đang chạy. |
| `-source N` hoặc `--source N` | Chọn cú pháp và quy tắc ngôn ngữ của release N. | Với `--enable-preview`, N phải là release hiện tại của compiler. Chỉ chọn source version không tự giới hạn API của JDK đang cài. |
| `-target N` hoặc `--target N` | Chọn phiên bản class file đích. | Không bật preview và không giới hạn tập API được dùng. Khi dùng cùng `-source`, target phải bằng hoặc cao hơn source. |
| `--enable-preview` | Cho phép compiler chấp nhận preview feature của release hiện tại. | Phải dùng cùng `--release` hoặc `-source`; không thể dùng để biên dịch preview của một release cũ. |

Với mã preview, nên ưu tiên `--release N` cùng `--enable-preview` vì `--release` đồng thời khóa ngôn ngữ, bytecode và API. Không dùng `-source`/`-target` như một cách thay thế đầy đủ cho `--release`: ví dụ `-source 27 -target 27` vẫn có thể nhìn thấy API của JDK đang chạy nếu không cấu hình platform API phù hợp.

Ví dụ các trường hợp sau:

```bash
# Đúng: JDK 27 javac, preview của Java 27, API và bytecode Java 27.
javac --enable-preview --release 27 -d out PreviewPatternExample.java

# Sai: JDK 27 không thể bật preview của Java 26 bằng --release 26.
javac --enable-preview --release 26 PreviewPatternExample.java

# Không đủ: -target chỉ chọn class-file version, không bật preview.
javac -target 27 PreviewPatternExample.java
```

`--release 26` vẫn hữu ích khi biên dịch mã **không dùng preview** để chạy trên Java 26. Nó không cho phép sử dụng preview feature của Java 26 từ compiler JDK 27. Nếu muốn thử preview của Java 26, phải dùng JDK 26 và bật preview ở cả compile lẫn run.

### 4. Vì sao preview class file bị khóa theo release?

Class file có hai trường phiên bản: `major_version` và `minor_version`. Từ Java 12, class file phụ thuộc preview feature dùng `minor_version = 65535`. Major version xác định release Java tương ứng.

| JDK | Class-file major | Class file preview |
|---|---:|---:|
| Java 23 | 67 | `67.65535` |
| Java 24 | 68 | `68.65535` |
| Java 25 | 69 | `69.65535` |
| Java 26 | 70 | `70.65535` |
| Java 27 | 71 | `71.65535` |

Ví dụ, class file `71.65535` phụ thuộc preview feature của Java 27. JVM JDK 27 chỉ nạp class file này khi `--enable-preview` được bật. Class file `70.65535` phụ thuộc preview của Java 26 và không được JDK 27 nạp, kể cả khi chạy `java --enable-preview`.

Đây là ràng buộc có chủ ý của JVM: preview feature có thể đổi hoặc biến mất giữa các release, nên class file preview được gắn với đúng release đã tạo ra nó. `--enable-preview` trên JDK 27 chỉ bật preview của JDK 27, không phải chế độ tương thích cho mọi class file preview cũ.

Class file thông thường có minor version `0`. Ví dụ `71.0` là class file Java 27 không đánh dấu phụ thuộc preview. Một tính năng đã trở thành chính thức và được biên dịch không cần preview sẽ tạo class file thông thường, không phải class file preview của release trước.

### 5. Chuyển từ JDK cũ sang JDK mới: luôn quay lại source

Giả sử dự án có `PreviewPatternExample.class` được tạo bằng JDK 26 và preview feature của Java 26. Khi chuyển sang JDK 27:

1. Không thể chỉ thay runtime thành JDK 27 rồi thêm `--enable-preview`; class file cũ có major 70, minor 65535 và bị từ chối.
2. Lấy lại source code cùng dependency và build configuration đã tạo class file.
3. Đọc tài liệu JDK 27 để xác định feature còn preview, đã final hay bị thay đổi.
4. Cập nhật source code theo cú pháp/API/ngữ nghĩa của JDK 27.
5. Biên dịch lại bằng `javac` JDK 27 với `--enable-preview --release 27` nếu feature vẫn là preview.
6. Chạy bằng `java` JDK 27 với `--enable-preview`.
7. Kiểm tra lại các test và mọi môi trường chạy, kể cả test runner, integration test, container và production launcher.

Nếu tính năng đã final trong JDK 27, cập nhật code theo API chính thức rồi biên dịch bằng JDK 27 mà không cần `--enable-preview`. Nếu tính năng tiếp tục preview, cập nhật theo JEP mới và giữ cờ ở cả hai bước. Nếu tính năng bị rút lại, thay bằng API hoặc thiết kế ổn định khác. Không giữ class file preview cũ chỉ vì source nhìn có vẻ tương thích.

### 6. Ví dụ chuyển từ preview Java 23 sang JDK 27

Primitive Types in Patterns, `instanceof`, and `switch` bắt đầu preview ở Java 23 theo JEP 455 và được preview lại qua các release tiếp theo. Trong JDK 27, tính năng này là preview lần thứ năm theo JEP 532. Vì thế, source của ví dụ primitive pattern cần được biên dịch lại bằng JDK 27 nếu muốn dùng bản preview hiện hành.

| Tình huống | Cách xử lý trên JDK 27 |
|---|---|
| Có source Java 23 và muốn thử primitive patterns trong JDK 27 | Kiểm tra source theo JEP 532/JDK 27, sửa nếu cần, rồi compile với `--enable-preview --release 27`. |
| Chỉ có class file preview Java 23 (`67.65535`) | Không thể chạy trên JDK 27; cần source để biên dịch lại. |
| Feature đã final ở một release sau Java 23 | Chuyển source sang cú pháp/API final và compile theo release đích, không dùng cờ preview. |
| Feature đã bị rút khỏi JDK | Thay source bằng giải pháp khác; không thể làm class file cũ hoạt động bằng cách thêm flag. |

Một feature có thể được preview nhiều lần nhưng không bảo đảm binary compatibility hoặc source compatibility giữa các lần preview. Cần đọc phần migration/change log của JEP và tài liệu ngôn ngữ/API ở release đích, không chỉ thay số `23` thành `27` trong lệnh build.

### 7. Kiểm tra class file được tạo ra

Dùng `javap -verbose` để xem major/minor version của class file:

```bash
javap -verbose -classpath out PreviewPatternExample
```

Với class file preview Java 27, phần đầu output có dạng:

```text
minor version: 65535
major version: 71
```

Với class file Java 27 không phụ thuộc preview, minor version là `0` và major version là `71`. Đây là cách kiểm tra nhanh để xác định output build có còn mang marker preview hay không.

Khi gặp `UnsupportedClassVersionError`, kiểm tra cả hai trường version và JDK runtime thực tế. Không chỉ nhìn `major version`: class file `71.0` và `71.65535` có cùng major nhưng khác yêu cầu bật preview.

### 8. Cấu hình build tool phải đồng bộ compile và run

Build tool có thể gọi compiler và runtime khác JDK nếu không cấu hình toolchain. Cần bảo đảm JDK được dùng cho compile, test và chạy ứng dụng là cùng release khi dùng preview.

Với Gradle, cấu hình Java toolchain, release và compiler argument; đồng thời truyền preview flag cho JVM chạy test:

```kotlin
java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(27))
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release.set(27)
    options.compilerArgs.add("--enable-preview")
}

tasks.withType<Test>().configureEach {
    jvmArgs("--enable-preview")
}
```

Với Maven, compiler cần `--release 27` và `--enable-preview`; Surefire/Failsafe hoặc launcher tương ứng cũng phải truyền `--enable-preview` cho JVM chạy test. Ví dụ cấu hình compiler:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-compiler-plugin</artifactId>
    <configuration>
        <release>27</release>
        <compilerArgs>
            <arg>--enable-preview</arg>
        </compilerArgs>
    </configuration>
</plugin>
```

Đoạn compiler config không tự cấu hình JVM chạy test. Hãy thêm `--enable-preview` vào cấu hình runtime của Surefire/Failsafe và môi trường triển khai. Cú pháp cấu hình cụ thể có thể phụ thuộc phiên bản plugin đang dùng; kiểm tra tài liệu plugin và xác nhận command line thực tế mà build tool gọi.

Không chỉ dựa vào `JAVA_HOME` của terminal. IDE, CI agent, Maven/Gradle daemon, toolchain và container có thể chọn JDK khác nhau. Ghi lại `java -version`, `javac -version` hoặc log toolchain ở cả compile và runtime để chẩn đoán.

### 9. Preview feature, incubator API và tính năng đã final

Ba trạng thái này có cách sử dụng khác nhau:

| Trạng thái | Ý nghĩa | Cách bật/biên dịch |
|---|---|---|
| Preview language feature | Cú pháp/ngữ nghĩa ngôn ngữ đang được đánh giá | `--enable-preview` khi compile và run bằng đúng JDK release. |
| Preview API | API thư viện chưa final | Dùng `--enable-preview` khi compile và run bằng đúng JDK release. |
| Incubator API | API thử nghiệm trong module incubator, có thể thay đổi hoặc bị loại bỏ | Thêm module bằng `--add-modules` theo tài liệu API; không mặc định dùng `--enable-preview`. |
| Final API/feature | Đã trở thành một phần ổn định của Java SE/JDK | Không cần `--enable-preview`; vẫn cần `--release` phù hợp với JDK mục tiêu nếu cần tương thích ngược. |

Ví dụ JDK 27: JEP 532, JEP 531 và JEP 533 là preview; JEP 537 Vector API là incubator. Không áp dụng cùng một quy trình bật cờ cho tất cả.

### 10. Checklist khi nâng JDK có preview code

- [ ] Xác định JDK thực tế đang dùng để compile, test và run.
- [ ] Tra cứu JEP và release notes của cả release nguồn lẫn release đích.
- [ ] Xác định feature đã final, tiếp tục preview, đổi thiết kế hay bị rút lại.
- [ ] Lấy source code và dependency; không cố tái sử dụng class file preview cũ.
- [ ] Cập nhật cú pháp và API theo tài liệu release đích.
- [ ] Dùng compiler của release đích với `--enable-preview --release N` nếu feature vẫn preview.
- [ ] Dùng runtime của cùng release với `--enable-preview`.
- [ ] Kiểm tra `major_version` và `minor_version` bằng `javap -verbose`.
- [ ] Cấu hình đồng nhất IDE, build daemon, test runner, CI, container và production launcher.
- [ ] Chỉ loại bỏ `--enable-preview` sau khi source đã chuyển sang tính năng final và được biên dịch lại.

### Tài liệu tham khảo chính thức

- [Preview Features — Java SE 27 Language Guide](https://docs.oracle.com/en/java/javase/27/language/preview-language-vm-features.html)
- [The javac Command — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html)
- [The java Command — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html)
- [The Java Virtual Machine Specification, Java SE 27 — §1.5.1 Restrictions on the Use of Preview Features](https://docs.oracle.com/javase/specs/jvms/se27/html/jvms-1.html#jvms-1.5.1)
- [The Java Virtual Machine Specification, Java SE 27 — §4.1 The ClassFile Structure](https://docs.oracle.com/javase/specs/jvms/se27/html/jvms-4.html#jvms-4.1)
- [JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27all-relnotes.html)
- [Java Language Changes by Release — Java SE 27](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-release.html)
- [JEP 12: Preview Features](https://openjdk.org/jeps/12)
- [JEP 532: Primitive Types in Patterns, instanceof, and switch (Fifth Preview)](https://openjdk.org/jeps/532)
