# Cấu hình phiên bản JDK, mức ngôn ngữ và encoding phù hợp

Phân tích chất lượng mã Java chỉ đáng tin khi môi trường build và scanner hiểu mã theo cùng một hợp đồng kỹ thuật. Nếu developer biên dịch bằng JDK mới nhưng CI dùng JDK cũ, một cú pháp có thể chạy ở máy cá nhân nhưng thất bại trong pipeline. Nếu compiler tạo bytecode cho phiên bản Java khác với phiên bản runtime triển khai, ứng dụng có thể không khởi động. Nếu source code hoặc báo cáo được đọc bằng encoding không thống nhất, ký tự tiếng Việt và các chuỗi đặc biệt có thể bị lỗi dù logic chương trình không đổi.

Khi tích hợp Java vào kiểm tra liên tục, cần xác định riêng phiên bản JDK dùng để chạy công cụ, phiên bản compiler dùng để biên dịch, mức ngôn ngữ Java mà dự án cho phép và encoding của source/resource/report. Các giá trị này cần được khai báo rõ trong build, IDE và CI để mọi lần phân tích có thể tái lập.

## Phân biệt JDK, runtime và mức ngôn ngữ

Các khái niệm thường bị gộp thành một trường “Java version”, nhưng chúng trả lời những câu hỏi khác nhau:

| Khái niệm | Ý nghĩa | Ví dụ câu hỏi |
|---|---|---|
| **JDK dùng để chạy build tool** | JDK/JVM khởi chạy Maven, Gradle hoặc một plugin. | Maven/Gradle cần chạy trên JDK nào? |
| **JDK toolchain/compiler** | JDK cung cấp `javac` và công cụ dùng để biên dịch project. | Source được biên dịch bằng compiler phiên bản nào? |
| **Mức ngôn ngữ (language level)** | Tập cú pháp Java được phép sử dụng. | Có được dùng record, pattern matching hoặc cú pháp mới hơn không? |
| **Mức API nền tảng** | Các API của Java platform mà mã được phép tham chiếu. | Ứng dụng có thể gọi API chỉ xuất hiện ở JDK mới không? |
| **Mục tiêu bytecode** | Phiên bản class file được compiler tạo ra. | JVM tối thiểu nào có thể nạp bytecode này? |
| **JDK/runtime chạy ứng dụng và test** | JVM thực thi ứng dụng, test hoặc integration test. | Môi trường triển khai và test dùng runtime nào? |
| **JDK/runtime chạy scanner** | JVM cần thiết để khởi chạy scanner hoặc analyzer. | Phiên bản scanner có yêu cầu runtime riêng không? |

Một dự án có thể dùng JDK mới để chạy build tool, nhưng vẫn biên dịch ứng dụng theo phiên bản Java cũ hơn. Ví dụ, build có thể chạy trên JDK 21 nhưng tạo bytecode và chỉ sử dụng API Java 17. Đây là lựa chọn hợp lệ nếu build tool, plugin và quy trình kiểm thử hỗ trợ cấu hình đó.

Không nên chỉ xem kết quả `java -version` rồi kết luận compiler, runtime test và scanner đều dùng cùng phiên bản. Mỗi thành phần có thể được chọn riêng.

## Chọn phiên bản JDK theo vòng đời sản phẩm

Phiên bản JDK nên được chọn dựa trên phiên bản runtime mà hệ thống hỗ trợ, chính sách cập nhật bảo mật, thư viện, framework và build tool. Một số câu hỏi cần thống nhất:

- Phiên bản Java tối thiểu mà ứng dụng phải hỗ trợ là bao nhiêu?
- Môi trường production hiện chạy JDK nào và kế hoạch nâng cấp ra sao?
- Các framework, thư viện, plugin Maven/Gradle và scanner có hỗ trợ JDK dự kiến không?
- Nhóm cần dùng tính năng ngôn ngữ mới nào, và lợi ích có đáng với chi phí nâng cấp không?
- JDK được phân phối bởi nhà cung cấp nào, bản cập nhật bảo mật được nhận theo quy trình nào?
- CI có thể cài hoặc truy cập đúng JDK một cách ổn định không?

Nên chọn một phiên bản mục tiêu được hỗ trợ lâu dài và ghi rõ trong tài liệu dự án. Không nên dùng phiên bản JDK “mới nhất có trên máy” làm chuẩn ngầm vì kết quả build sẽ thay đổi theo máy developer và image CI.

### Phân biệt JDK dùng để build với JDK dùng để chạy ứng dụng

JDK cung cấp compiler và các công cụ phát triển. Runtime Java dùng để chạy ứng dụng có thể là JDK hoặc runtime image phù hợp với cách đóng gói. Điều quan trọng là runtime triển khai phải hỗ trợ bytecode và API mà ứng dụng sử dụng.

Ví dụ, nếu ứng dụng được biên dịch để nhắm tới Java 17, môi trường runtime phải tương thích với class file và API của Java 17. Chạy ứng dụng đó trên runtime cũ hơn có thể gây lỗi như `UnsupportedClassVersionError` hoặc lỗi thiếu API.

Build tool cũng có yêu cầu riêng. Một phiên bản Gradle hoặc plugin có thể yêu cầu JDK mới để chạy, dù project vẫn nhắm tới Java thấp hơn. Khi nâng JDK cho build tool, cần kiểm tra khả năng tương thích của wrapper, plugin, compiler và runtime triển khai thay vì thay tất cả phiên bản cùng lúc.

## Cấu hình mức ngôn ngữ, API và bytecode

Khi biên dịch Java, ba khía cạnh cần được hiểu rõ:

- **Source/language level:** giới hạn cú pháp Java mà compiler chấp nhận.
- **Target bytecode:** xác định phiên bản class file đầu ra.
- **Platform API level:** xác định API Java platform được phép sử dụng.

Trên JDK 9 trở lên, tùy chọn `javac --release` thường là lựa chọn phù hợp để khai báo phiên bản Java mục tiêu vì nó kết hợp giới hạn ngôn ngữ, bytecode và API của phiên bản được chọn. Nếu chỉ đặt `-source` và `-target`, compiler có thể vẫn nhìn thấy API của JDK đang chạy; mã có thể biên dịch thành công nhưng gọi API không tồn tại ở runtime cũ hơn.

Ví dụ, biên dịch với `--release 17` có nghĩa mã dùng cú pháp và API phù hợp với Java 17, đồng thời tạo bytecode tương ứng. Điều này khác với việc chỉ đặt `-target 17` trên một JDK mới mà không kiểm soát API được tham chiếu.

Với dự án cũ dùng JDK trước Java 9, `--release` không có sẵn. Khi đó, nhóm cần cấu hình source/target tương ứng và bảo đảm compiler chạy với API phù hợp, hoặc dùng toolchain/compiler tương thích để tránh vô tình tham chiếu API mới.

### Tránh dùng cú pháp mới hơn mức dự án công bố

Nếu project công bố hỗ trợ Java 17 nhưng một file sử dụng cú pháp chỉ có ở Java 21, CI cần phát hiện ngay ở bước compile. Không nên chỉ dựa vào JDK trên máy developer hoặc cấu hình language level của IDE.

IDE có thể tự chọn JDK hoặc language level riêng. Hãy đồng bộ cấu hình project với build tool và để CI chạy cùng hợp đồng. IDE giúp phát hiện lỗi sớm, nhưng build trong CI mới xác nhận cấu hình được áp dụng trong quy trình chung.

## Cấu hình Java toolchain để chọn compiler ổn định

Java toolchain cho phép build tool chọn một JDK cụ thể cho tác vụ biên dịch hoặc kiểm thử thay vì phụ thuộc hoàn toàn vào `JAVA_HOME` của máy đang chạy build. Đây là cách hữu ích để giữ compiler nhất quán giữa máy developer và CI.

Toolchain không tự giải quyết mọi khác biệt. Cần kiểm tra JDK phù hợp có sẵn hoặc được provision đúng cách, và plugin/build task có thực sự dùng toolchain đó không. Một số tác vụ tùy chỉnh có thể vẫn gọi `java` từ PATH nếu không được cấu hình rõ.

### Ví dụ cấu hình Maven

Với Maven, có thể khai báo phiên bản mục tiêu và encoding trong `pom.xml`:

```xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
</properties>

<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-compiler-plugin</artifactId>
            <version>3.13.0</version>
            <configuration>
                <release>${maven.compiler.release}</release>
                <encoding>${project.build.sourceEncoding}</encoding>
            </configuration>
        </plugin>
    </plugins>
</build>
```

Đây là cấu hình minh họa với Maven Compiler Plugin 3.13.0; dự án cần kiểm tra khả năng tương thích với Maven/JDK và có thể nâng hoặc pin phiên bản khác theo ma trận hỗ trợ của mình. Nếu dùng phiên bản plugin cũ, thuộc tính có thể không được áp dụng như mong đợi. Nên kiểm tra effective POM hoặc log compiler để xác nhận cấu hình thực tế.

Nếu cần chọn một JDK cụ thể cho Maven khi máy có nhiều JDK, có thể dùng Maven Toolchains Plugin và cấu hình toolchain trên từng môi trường. File toolchain của developer và CI cần trỏ tới JDK đúng phiên bản; không commit đường dẫn tuyệt đối riêng của một máy vào repository.

### Ví dụ cấu hình Gradle

Với Gradle, khai báo toolchain và release trong build script giúp chọn compiler có phiên bản xác định:

```kotlin
java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release.set(17)
    options.encoding = "UTF-8"
}
```

Đây là ví dụ Kotlin DSL. Với Groovy DSL, cú pháp tương ứng khác đôi chút. Cần dùng Gradle wrapper và phiên bản Gradle hỗ trợ toolchain/API cấu hình đang chọn. Nếu build có nhiều source set hoặc task biên dịch tùy chỉnh, kiểm tra chúng có nhận cùng compiler options không.

### Kiểm tra cấu hình thực sự có hiệu lực

Việc khai báo trong build file chưa đủ. Hãy kiểm tra:

- Build tool có nhận đúng toolchain không.
- Compiler được gọi có đúng phiên bản không.
- Compiler arguments có `--release` hoặc cấu hình source/target dự kiến không.
- Task biên dịch test có dùng cùng language/API level không.
- Plugin hoặc task tùy chỉnh có bỏ qua cấu hình chung không.
- CI có cài đúng JDK hoặc tải toolchain theo cách được phép không.

Với Maven, xem `mvn -version`, effective POM và log compiler. Với Gradle, xem `./gradlew -version`, thông tin toolchain và log task compile. Không nên suy luận chỉ từ nội dung file cấu hình; cần kiểm tra kết quả build thực tế.

## Encoding của source code

Encoding xác định cách byte trong file được diễn giải thành ký tự. Nếu source file được lưu bằng UTF-8 nhưng compiler đọc theo một encoding khác, các ký tự ngoài ASCII có thể bị lỗi hoặc biến thành ký tự sai.

Java source thường nên được chuẩn hóa về UTF-8 cho repository mới và dự án có thể chuyển đổi an toàn. Cần khai báo rõ thay vì phụ thuộc encoding mặc định của hệ điều hành hoặc JDK. Điều này đặc biệt quan trọng với comment, string literal, tên hiển thị và dữ liệu tiếng Việt.

Có thể cấu hình encoding khi gọi compiler trực tiếp:

```bash
javac -encoding UTF-8 --release 17 -d build/classes src/main/java/example/App.java
```

Với Maven, dùng `project.build.sourceEncoding` và compiler plugin như ví dụ trước. Với Gradle, đặt `options.encoding` cho các task `JavaCompile`. Các giá trị cần nhất quán với encoding thực tế của file.

### Không phụ thuộc vào encoding mặc định của máy

Trước JDK 18, default charset của JVM thường phụ thuộc môi trường và hệ điều hành. Từ JDK 18, UTF-8 được chuẩn hóa làm default charset theo JEP 400, trừ các trường hợp cấu hình hoặc môi trường đặc biệt. Dù vậy, không nên dựa vào default charset cho dữ liệu quan trọng.

Hãy chỉ định encoding rõ khi đọc/ghi file và khi compile. Ví dụ:

```java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

String content = Files.readString(path, StandardCharsets.UTF_8);
Files.writeString(outputPath, content, StandardCharsets.UTF_8);
```

API có overload dùng charset tường minh giúp hành vi ổn định trên máy developer, CI và production. Tránh dùng `Charset.defaultCharset()` cho file có hợp đồng encoding đã biết.

## Encoding của resource và file cấu hình

Source code không phải loại file duy nhất cần encoding. Dự án Java có thể đọc properties, XML, JSON, YAML, CSV, template, file SQL, script và tài nguyên được đóng gói trong JAR. Mỗi công cụ hoặc API có thể có quy tắc riêng.

Một điểm cần chú ý: `Properties.load(InputStream)` diễn giải dữ liệu theo ISO-8859-1 theo hợp đồng API truyền thống, trong khi `Properties.load(Reader)` dùng ký tự mà Reader đã giải mã. Nếu file properties được lưu bằng UTF-8 và có tiếng Việt, có thể dùng `Files.newBufferedReader(path, StandardCharsets.UTF_8)` rồi truyền Reader vào `load`, hoặc chọn cơ chế phù hợp với runtime và định dạng của dự án.

Ví dụ:

```java
Properties properties = new Properties();
try (Reader reader = Files.newBufferedReader(
        Path.of("config/messages.properties"), StandardCharsets.UTF_8)) {
    properties.load(reader);
}
```

Đừng giả định tất cả resource đều tuân theo `project.build.sourceEncoding`. Encoding của file được biên dịch, file được copy, file được filter và file được đọc lúc runtime có thể được cấu hình ở các bước khác nhau.

Với resource filtering, hãy kiểm tra encoding của bước thay thế placeholder. Nếu filter chạy bằng charset khác, nội dung tiếng Việt có thể bị hỏng dù source compile thành công. Với JSON/XML, tuân thủ encoding và khai báo phù hợp trong định dạng hoặc giao thức sử dụng.

## Đồng bộ encoding trong IDE, Git và CI

Một cấu hình đáng tin cần nhất quán từ lúc sửa file đến lúc scanner đọc kết quả:

- **IDE/editor:** đặt encoding UTF-8 cho source và resource theo quy ước repository; tránh tự chuyển đổi file khi mở.
- **Repository:** có thể dùng `.editorconfig` để khai báo charset và quy tắc xuống dòng.
- **Build tool:** cấu hình compiler và resource processing rõ ràng.
- **Test:** dùng charset tường minh khi đọc fixture hoặc tạo file tạm.
- **CI runner:** dùng image và JDK xác định; không phụ thuộc locale ngẫu nhiên của máy runner.
- **Scanner/report:** bảo đảm log, report và file nguồn được đọc đúng encoding; cấu hình report encoding nếu công cụ hỗ trợ.
- **Artifact/runtime:** kiểm tra nội dung resource sau khi đóng gói và cách ứng dụng đọc chúng.

Ví dụ `.editorconfig`:

```ini
root = true

[*]
charset = utf-8
end_of_line = lf
insert_final_newline = true

[*.java]
indent_style = space
indent_size = 4
```

`.editorconfig` giúp editor áp dụng quy ước khi mở/lưu file, nhưng không thay thế cấu hình compiler hoặc resource loader. CI vẫn cần kiểm tra encoding thực tế của các file trong repository.

## Tách runtime của scanner khỏi phiên bản Java của ứng dụng

Scanner hoặc analyzer Java có thể có yêu cầu JDK để khởi chạy khác với phiên bản Java mà project đang nhắm tới. Ví dụ, analyzer có thể cần runtime mới để chạy nhưng vẫn phân tích project tạo bytecode cho phiên bản Java cũ hơn.

Khi tích hợp scanner, cần kiểm tra riêng:

1. Phiên bản Java tối thiểu mà scanner/server/plugin yêu cầu để chạy.
2. JDK toolchain mà project dùng để biên dịch.
3. Phiên bản bytecode và API mà project nhắm tới.
4. Cách analyzer nhận source, class files và dependency để phân tích chính xác.
5. Khả năng tương thích giữa scanner, analyzer, build plugin và phiên bản JDK.

Một số analyzer Java cần bytecode đã biên dịch và classpath để phân tích chính xác hơn. Nếu CI chỉ chạy scanner mà không build project hoặc không cung cấp bytecode/classpath cần thiết, analyzer có thể cảnh báo thiếu bytecode hoặc giảm độ chính xác. Hãy theo hướng dẫn tích hợp của scanner để chạy build trước phân tích và cung cấp đúng output directory.

Không nên nâng target bytecode của ứng dụng chỉ để đáp ứng runtime của scanner. Hãy chọn runtime scanner và cấu hình project thành hai quyết định riêng, sau đó xác minh chúng tương thích.

## Khóa môi trường Java trong CI

CI cần dùng một môi trường xác định để cùng commit tạo ra kết quả build và phân tích nhất quán. Có thể quản lý bằng container image theo digest, JDK distribution và version đã pin, Maven/Gradle wrapper, cùng phiên bản plugin được khai báo trong build.

Những thông tin nên lưu trong log pipeline:

- Phiên bản và vendor JDK.
- `java -version` và `javac -version`.
- Phiên bản Maven/Gradle và wrapper.
- JDK toolchain được chọn cho compile/test.
- Compiler release/language level và encoding.
- Phiên bản scanner, analyzer và plugin.
- Locale/timezone nếu chúng ảnh hưởng đến công cụ hoặc test.
- Commit SHA, source scope và artifact/report được sử dụng.

Ví dụ các lệnh kiểm tra môi trường:

```bash
java -version
javac -version
mvn -version
./mvnw -version
./gradlew -version
```

Chỉ chạy các lệnh phù hợp với build tool của dự án. `mvn -version` và `./gradlew -version` cho biết JVM mà build tool đang chạy; compiler toolchain có thể khác và cần được xác minh riêng qua log task hoặc cấu hình toolchain.

### Tránh thay đổi JDK ngầm theo runner

Nếu CI dùng image tag di động như `latest`, một lần chạy sau có thể nhận JDK khác mà không có commit cấu hình nào thay đổi. Điều này làm phát sinh khác biệt compiler, plugin hoặc default charset. Hãy pin image/version theo chính sách cập nhật và chủ động nâng cấp qua PR có review.

Khi cần kiểm tra nhiều runtime, dùng build matrix rõ ràng. Ví dụ, compile một lần theo release mục tiêu rồi chạy test trên các runtime được hỗ trợ, hoặc compile/test riêng theo từng JDK nếu dự án thực sự hỗ trợ nhiều cấu hình. Không để matrix vô tình thay đổi release target mà không có chủ đích.

## Triệu chứng thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| `invalid source release` hoặc compiler không hỗ trợ release | JDK/compiler đang dùng quá cũ so với release được cấu hình. | Kiểm tra `javac -version`, toolchain và compiler plugin. |
| `UnsupportedClassVersionError` | Bytecode mới hơn runtime đang chạy ứng dụng hoặc test. | Kiểm tra class file target và `java -version` của runtime thực tế. |
| Compile được trên máy cá nhân nhưng CI báo cú pháp không hỗ trợ | IDE và CI dùng language level/JDK khác nhau. | So sánh toolchain, compiler args và build wrapper. |
| Ký tự tiếng Việt thành `?` hoặc mojibake | File được đọc bằng encoding khác encoding khi lưu hoặc resource bị filter sai. | Kiểm tra byte/file encoding, compiler `-encoding`, resource processing và API đọc file. |
| `unmappable character` hoặc `malformed input` | Charset được chọn không thể giải mã nội dung file. | Xác minh encoding thật và cấu hình compiler/reader. |
| Scanner không nhận class files hoặc báo thiếu bytecode | Build chưa chạy, output path sai hoặc classpath không được cung cấp. | Kiểm tra thứ tự build-analysis và đường dẫn output. |
| Scanner không khởi động với JDK hiện tại | Runtime scanner không tương thích với JDK của runner. | Kiểm tra yêu cầu runtime của scanner và tách JDK scanner khỏi project toolchain. |
| Test pass cục bộ nhưng fail trong CI với resource | Locale, charset, timezone hoặc file path khác nhau. | Ghi log môi trường và dùng charset/path tường minh trong test. |

Khi điều tra, thay đổi từng yếu tố một và chạy lại trên cùng commit. Nếu đồng thời nâng JDK, compiler plugin, scanner và encoding, rất khó xác định thay đổi nào gây lỗi.

## Quy trình thiết lập và xác minh

Nhóm có thể áp dụng quy trình sau khi đưa một dự án Java vào pipeline kiểm tra liên tục:

1. **Xác định runtime mục tiêu:** ghi phiên bản Java tối thiểu của production và các runtime được hỗ trợ.
2. **Chọn JDK build:** chọn distribution/version phù hợp với build tool, plugin và chính sách cập nhật.
3. **Chọn compiler toolchain:** cấu hình JDK compiler cụ thể để build có thể tái lập.
4. **Chốt language/API/bytecode level:** ưu tiên `--release` khi JDK hỗ trợ; xác minh runtime thấp nhất có thể chạy đầu ra.
5. **Chốt encoding:** thống nhất UTF-8 cho source/resource phù hợp, đồng thời xác định các định dạng có quy tắc riêng.
6. **Đồng bộ IDE và CI:** cập nhật project settings, build wrapper, toolchain và image runner.
7. **Kiểm tra scanner:** xác minh runtime scanner, analyzer, class files và classpath cần thiết.
8. **Chạy build và test sạch:** thực hiện từ workspace sạch, kiểm tra compile/test và nội dung resource sau đóng gói.
9. **Kiểm tra phân tích:** xác nhận scanner đọc đúng source, bytecode, SCM và báo cáo coverage.
10. **Ghi lại cấu hình:** lưu phiên bản JDK, compiler release, encoding, plugin và cách cập nhật trong repository.

Nếu dự án có module dùng phiên bản Java khác nhau, hãy khai báo theo từng module hoặc source set và bảo đảm dependency giữa chúng tương thích. Không áp một mức ngôn ngữ chung bằng cách ép module legacy nâng phiên bản khi chưa xác nhận runtime và thư viện.

## Ví dụ: lỗi khác biệt JDK và encoding trong CI

Một nhóm phát triển dịch vụ Java trên máy cá nhân dùng JDK 21, trong khi production chạy JDK 17. Build file chỉ khai báo `target=17`, không giới hạn API. Một developer vô tình gọi API chỉ có từ JDK 21. Build trên máy cá nhân thành công nhưng ứng dụng lỗi khi chạy trên production.

Đồng thời, một file resource chứa thông báo tiếng Việt được lưu UTF-8 nhưng bước đọc properties dùng `Properties.load(InputStream)`. Nội dung bị giải mã theo ISO-8859-1 nên thông báo hiển thị sai.

Nhóm sửa cấu hình theo hai vấn đề độc lập:

- Dùng compiler toolchain đã chọn và `--release 17` để giới hạn cả cú pháp, bytecode và API được phép dùng.
- Đặt source/resource encoding rõ ràng; đọc properties UTF-8 bằng Reader được tạo với `StandardCharsets.UTF_8` nếu định dạng và runtime của ứng dụng yêu cầu.
- Ghi log JDK của build tool, compiler và test runtime trong CI.
- Thêm test kiểm tra nội dung resource tiếng Việt sau khi đóng gói.
- Chạy scanner sau build và xác nhận analyzer nhận đúng class files.

Kết quả là cùng một commit được biên dịch theo hợp đồng Java 17, resource được giải mã theo encoding đã chọn và phân tích chất lượng dựa trên bytecode của đúng snapshot. Việc sửa không chỉ làm pipeline xanh mà còn loại bỏ nguyên nhân khác biệt giữa môi trường phát triển và triển khai.

## Checklist trước khi bật Quality Gate cho dự án Java

- [ ] Phiên bản JDK và vendor dùng cho build được xác định.
- [ ] JDK toolchain/compiler được cấu hình rõ, không phụ thuộc ngầm vào PATH.
- [ ] Runtime production tối thiểu và các runtime được hỗ trợ được ghi nhận.
- [ ] Language level, API level và bytecode target tương thích với nhau.
- [ ] Dùng `--release` khi phù hợp hoặc có biện pháp tương đương cho dự án legacy.
- [ ] Maven/Gradle wrapper và plugin compiler được pin ở phiên bản đã kiểm chứng.
- [ ] Encoding source code được khai báo rõ, thường là UTF-8.
- [ ] Encoding resource, properties, report và test fixture được kiểm tra theo API thực tế.
- [ ] IDE, build tool và CI dùng cùng quy ước project.
- [ ] Scanner runtime được phân biệt với JDK compiler của ứng dụng.
- [ ] Build cung cấp class files và classpath nếu analyzer yêu cầu.
- [ ] CI ghi nhận version, release, encoding, commit và thông tin toolchain.
- [ ] Build/test sạch và nội dung resource được xác minh trên runner.
- [ ] Thay đổi JDK hoặc encoding được review và kiểm tra trên cùng commit trước khi áp dụng rộng.

Cấu hình phiên bản JDK, mức ngôn ngữ và encoding phù hợp giúp mọi môi trường hiểu cùng một mã nguồn và tạo ra kết quả phân tích nhất quán. Hãy tách runtime của build tool, compiler, ứng dụng và scanner; khai báo rõ language/API/bytecode target; chuẩn hóa encoding của source và resource; đồng thời pin môi trường CI. Khi các giá trị này được kiểm tra trên đúng commit và được ghi lại trong build, pipeline có thể phát hiện lỗi tương thích sớm, tránh sai lệch dữ liệu và cung cấp bằng chứng đáng tin cho Quality Gate.
