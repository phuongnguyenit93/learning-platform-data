# Xử lý lỗi tạo Javadoc trước khi bước vào quy trình xuất bản

Javadoc là tài liệu API được sinh từ mã nguồn Java và các chú thích trong mã. Với một thư viện JVM phát hành qua Maven Central, **Javadoc JAR** là artifact hỗ trợ quan trọng: IDE và người dùng có thể tra cứu mô tả lớp, phương thức, tham số, giá trị trả về và ngoại lệ mà không cần mở mã nguồn. Vì vậy, cần tạo và kiểm tra Javadoc trước khi ký, đóng gói và phát hành thư viện.

Lỗi Javadoc có thể xuất phát từ chú thích sai cú pháp, HTML không hợp lệ, liên kết tới kiểu không tồn tại, thiếu dependency trên classpath, sai JDK hoặc cấu hình encoding. Một số lỗi khiến tác vụ sinh tài liệu dừng hẳn; một số chỉ tạo cảnh báo nhưng vẫn để lại tài liệu thiếu hoặc sai. Bài học này hướng dẫn cách đọc thông báo, xác định nguyên nhân và sửa tại nguồn để tạo Javadoc JAR nhất quán.

Sau bài học, bạn có thể:

- Giải thích vai trò của Javadoc và phân biệt Javadoc JAR với JAR chính, sources JAR.
- Chạy riêng tác vụ Javadoc bằng Maven hoặc Gradle để tái hiện lỗi trước khi publish.
- Sửa các lỗi thường gặp trong doc comment, HTML, tag, tham chiếu API, dependency, module path và encoding.
- Cấu hình plugin Javadoc để kiểm tra tài liệu và tạo artifact có thể kiểm chứng.
- Đưa bước tạo Javadoc vào cổng kiểm tra trước khi ký và phát hành Maven Central.

## 1. Javadoc nằm ở đâu trong gói thư viện?

Một phiên bản thư viện có thể được phát hành với các tệp:

```text
date-utils-1.2.0.jar
date-utils-1.2.0-sources.jar
date-utils-1.2.0-javadoc.jar
date-utils-1.2.0.pom
```

| Artifact | Nội dung | Mục đích |
|---|---|---|
JAR chính | Bytecode `.class` và tài nguyên chạy | Được trình biên dịch/JVM dùng khi ứng dụng phụ thuộc vào thư viện |
Sources JAR | Mã nguồn `.java` hoặc nguồn JVM tương ứng | Giúp IDE mở mã nguồn và hỗ trợ gỡ lỗi |
Javadoc JAR | HTML, CSS, JavaScript và chỉ mục tài liệu API | Giúp người dùng tra cứu API trong IDE hoặc trình duyệt |
POM | Metadata và dependency | Giúp Maven nhận diện artifact và giải quyết các phụ thuộc |

Javadoc JAR là một tệp JAR theo định dạng ZIP, nhưng nội dung chính là **tài liệu HTML đã sinh**, không phải bytecode dùng để chạy chương trình. Tệp này thường mang classifier `javadoc`. Tạo thành công JAR chính không chứng minh Javadoc cũng tạo được; hai tác vụ cần được kiểm tra riêng.

Javadoc được sinh từ các comment dạng `/** ... */` gắn với package, lớp, constructor, field hoặc method. Comment thường `/* ... */` và comment dòng `// ...` không phải doc comment. Nội dung được xử lý bởi Javadoc tool của JDK, vì vậy JDK dùng để chạy build có ảnh hưởng trực tiếp đến kết quả.

## 2. Tái hiện lỗi bằng cách chạy riêng tác vụ Javadoc

Khi build phát hành thất bại, trước tiên hãy xác định **tác vụ Javadoc cụ thể** và chạy riêng nó. Cách này giúp tách lỗi tài liệu khỏi lỗi kiểm thử, đóng gói hoặc upload.

### Với Maven

Kiểm tra JDK và Maven đang được dùng:

```sh
mvn -version
```

Chạy mục tiêu tạo tài liệu HTML:

```sh
mvn javadoc:javadoc
```

Chạy mục tiêu tạo Javadoc JAR:

```sh
mvn javadoc:jar
```

Nếu là dự án nhiều module, có thể chạy từ thư mục gốc và chọn module cần kiểm tra; khi module phụ thuộc module khác trong cùng reactor, dùng thêm `-am` để build các module cần thiết:

```sh
mvn -pl :date-utils -am javadoc:javadoc
```

Tên artifact `date-utils` ở đây là ví dụ. Tùy cấu trúc dự án, có thể cần chạy từ module hoặc cấu hình profile tương ứng.

### Với Gradle

Kiểm tra phiên bản Gradle Wrapper và JDK:

```sh
./gradlew --version
```

Chạy tác vụ Javadoc và Javadoc JAR của module:

```sh
./gradlew :date-utils:javadoc --stacktrace
./gradlew :date-utils:javadocJar --stacktrace
```

Trên Windows, dùng `gradlew.bat` thay cho `./gradlew`. Tên module trong lệnh là ví dụ; thay bằng đường dẫn project path thực tế. Nếu dự án chưa cấu hình `withJavadocJar()`, task `javadocJar` có thể chưa tồn tại.

Khi tái hiện lỗi, lưu lại:

- Lệnh đầy đủ, module và task đang chạy.
- Phiên bản JDK, Maven hoặc Gradle Wrapper.
- Thông báo lỗi đầu tiên có ý nghĩa cùng phần stack trace liên quan.
- Cấu hình source level, dependency và Javadoc options của module.

Không nên chỉ nhìn dòng cuối như `BUILD FAILURE`. Nguyên nhân thường nằm ở thông báo đầu tiên như `reference not found`, `malformed HTML`, `package ... does not exist` hoặc lỗi không tìm thấy source file.

## 3. Hiểu các nhóm kiểm tra của DocLint

Javadoc tool trên các JDK hiện đại có **DocLint** để phát hiện vấn đề trong doc comment và tài liệu. Các nhóm kiểm tra thường gặp gồm:

| Nhóm | Nội dung kiểm tra | Ví dụ lỗi |
|---|---|---|
`syntax` | Cú pháp doc comment và block/inline tag | Tag mở nhưng không đúng cú pháp hoặc đặt sai vị trí |
`html` | Cấu trúc HTML trong comment | Thẻ HTML không đóng, lồng thẻ sai |
`reference` | Liên kết và tham chiếu đến kiểu/thành viên | `{@link MissingType}` không resolve được |
`accessibility` | Một số vấn đề về khả năng truy cập của HTML | Hình ảnh HTML thiếu văn bản thay thế phù hợp |
`missing` | Thiếu comment hoặc tag tài liệu theo phạm vi kiểm tra | API công khai thiếu mô tả hoặc thiếu tag cần thiết |

Mức kiểm tra mặc định và cách nhóm `missing` được áp dụng có thể phụ thuộc JDK và options của build. Nếu muốn chủ động kiểm tra chặt, có thể yêu cầu `-Xdoclint:all`. Một số dự án chọn `-Xdoclint:all,-missing` để giữ các kiểm tra cú pháp, HTML, tham chiếu và accessibility nhưng chưa bắt buộc mọi API phải có comment. Cần thống nhất chính sách của dự án thay vì tắt toàn bộ DocLint để che lỗi.

**Cảnh báo và lỗi khác nhau.** Một cảnh báo có thể không làm task thất bại theo cấu hình hiện tại, nhưng vẫn báo tài liệu chưa đạt chất lượng. Khi phát hành thư viện công khai, nên xử lý cảnh báo có ảnh hưởng tới người dùng và chỉ nới điều kiện khi đã hiểu rõ nguyên nhân.

## 4. Sửa lỗi trong doc comment và tag Javadoc

### 4.1. Dùng đúng loại comment

Javadoc chỉ xử lý doc comment mở đầu bằng ba dấu sao:

```java
/**
 * Chuyển một ngày thành chuỗi ISO-8601.
 */
public String format(LocalDate date) {
    return date.toString();
}
```

Nếu viết `/* Chuyển một ngày ... */` hoặc `// Chuyển một ngày ...`, nội dung đó không được dùng làm tài liệu API của thành viên. Hãy đặt doc comment ngay trước khai báo mà nó mô tả; không chèn một khai báo khác giữa comment và thành viên.

### 4.2. Khớp tag với chữ ký method

Ví dụ method có tham số, giá trị trả về và ngoại lệ:

```java
/**
 * Phân tích nội dung JSON và trả về nút gốc.
 *
 * @param json nội dung JSON cần phân tích
 * @return nút đại diện cho nội dung JSON
 * @throws IOException nếu nội dung không thể được đọc hoặc phân tích
 * @throws IllegalArgumentException nếu json là null hoặc rỗng
 */
public JsonNode parse(String json) throws IOException {
    if (json == null || json.isBlank()) {
        throw new IllegalArgumentException("json must not be blank");
    }
    return objectMapper.readTree(json);
}
```

Các quy tắc cần nhớ:

- Mỗi tham số phải có `@param` tương ứng; với generic type parameter, dùng dạng `@param <T>`.
- Method có giá trị trả về khác `void` nên có `@return` mô tả ý nghĩa giá trị.
- Dùng `@throws` hoặc `@exception` cho ngoại lệ có ý nghĩa trong hợp đồng API.
- Không viết `@return` cho method `void`.
- Tag phải nằm trong doc comment của đúng thành viên; tránh sao chép tag từ method khác khiến tên tham số không khớp.

Ví dụ generic:

```java
/**
 * Trả về giá trị đầu tiên trong danh sách.
 *
 * @param <T> kiểu phần tử
 * @param values danh sách đầu vào
 * @return phần tử đầu tiên
 * @throws IllegalArgumentException nếu danh sách rỗng
 */
public <T> T first(List<T> values) {
    if (values.isEmpty()) {
        throw new IllegalArgumentException("values must not be empty");
    }
    return values.get(0);
}
```

### 4.3. Viết inline tag đúng cú pháp

Các inline tag thường dùng:

| Tag | Cách dùng |
|---|---|
`{@code ...}` | Hiển thị đoạn mã hoặc tên biến/lớp như code |
`{@literal ...}` | Hiển thị nguyên văn mà không xử lý như HTML/tag |
`{@link Type#method(...)}` | Tạo liên kết tới kiểu hoặc thành viên API |
`{@linkplain Type}` | Liên kết nhưng hiển thị như văn bản thông thường |
`{@inheritDoc}` | Kế thừa nội dung tài liệu từ khai báo cha khi phù hợp |
`{@value #CONSTANT}` | Chèn giá trị hằng số được hỗ trợ |

Ví dụ:

```java
/**
 * Trả về {@link String#trim()} sau khi chuẩn hóa đầu vào.
 * Giá trị null được xem là {@code ""}.
 * Ký hiệu {@literal <T>} biểu thị một kiểu tổng quát.
 */
```

Nếu viết `{@link String#trimm()}` trong khi method không tồn tại, DocLint có thể báo không resolve được tham chiếu. Kiểm tra tên lớp, package, tên method, số lượng và kiểu tham số. Với method overload, chỉ rõ chữ ký phù hợp để liên kết không mơ hồ.

## 5. Sửa HTML không hợp lệ trong Javadoc

Doc comment cho phép dùng HTML để định dạng tài liệu. HTML lỗi là một trong những nguyên nhân phổ biến khiến tác vụ Javadoc thất bại.

Ví dụ chưa đúng:

```java
/**
 * Các bước sử dụng:
 * <ul>
 *   <li>Tạo đối tượng
 *   <li>Gọi phương thức
 * </ul>
 */
```

Nên đóng từng phần tử và tạo cấu trúc hợp lệ:

```java
/**
 * Các bước sử dụng:
 * <ul>
 *   <li>Tạo đối tượng.</li>
 *   <li>Gọi phương thức.</li>
 * </ul>
 */
```

Một số lỗi và cách sửa:

| Lỗi | Cách sửa |
|---|---|
Mở `<ul>` nhưng không đóng `</ul>` | Đóng danh sách sau các phần tử `<li>` |
Thẻ `<p>` hoặc `<table>` lồng sai | Kiểm tra cấu trúc và đóng thẻ theo HTML hợp lệ |
Viết dấu `<` hoặc `>` như văn bản | Dùng `{@literal ...}`, `{@code ...}` hoặc entity HTML phù hợp |
Gắn thuộc tính HTML lỗi thời/không hợp lệ | Dùng HTML phù hợp với doclet/JDK đang chạy |
Ảnh thiếu mô tả | Bổ sung thuộc tính thay thế phù hợp nếu dùng ảnh HTML |

Đối với ví dụ mã có dấu ngoặc nhọn, nên dùng `{@code List<String>}` thay vì để chuỗi đó như một thẻ HTML tự do. Với nội dung cần hiển thị nguyên văn, `{@literal ...}` giúp tránh việc Javadoc diễn giải ký tự đặc biệt như markup.

Javadoc hiện đại sinh HTML5; không nên sao chép markup cũ từ tài liệu HTML đời trước mà không kiểm tra. Nếu lỗi chỉ xuất hiện sau khi nâng JDK, xem kỹ thông báo DocLint và quy tắc HTML của Javadoc tool trong JDK mới.

## 6. Sửa lỗi không tìm thấy kiểu, package hoặc liên kết API

Các thông báo như `package ... does not exist`, `cannot find symbol` hoặc `reference not found` có thể đến từ nhiều nguyên nhân:

1. Dependency chứa kiểu được tham chiếu chưa có trên **Javadoc classpath**.
2. Source code khai báo package khác với đường dẫn hoặc module không được đưa vào phạm vi tạo tài liệu.
3. Tên lớp, method hoặc tham số trong `{@link}`/`@see` sai.
4. Module Java chưa được cấu hình đúng module path hoặc package không được export theo thiết kế module.
5. Tài liệu liên kết tới API bên ngoài nhưng không truy cập được file index/package list của API đó.

### Kiểm tra dependency

Với Maven, xem dependency graph và đảm bảo thư viện chứa kiểu tham chiếu có trong cấu hình dự án:

```sh
mvn dependency:tree
mvn javadoc:javadoc
```

Với Gradle:

```sh
./gradlew :date-utils:dependencies --configuration compileClasspath
./gradlew :date-utils:javadoc --stacktrace
```

Không phải mọi lỗi Javadoc đều được sửa bằng cách thêm dependency. Nếu chỉ sai tên trong `{@link}`, hãy sửa tham chiếu. Nếu dependency thực sự bị thiếu, thêm nó vào đúng module và cấu hình cần thiết.

### Kiểm tra module Java

Với dự án dùng `module-info.java`, kiểm tra module được đưa vào Javadoc có khai báo `requires` và `exports` phù hợp. Một package nội bộ không export không nên được coi là API công khai để người dùng tra cứu. Cấu hình module path cho doclet phải tương thích với JDK và cấu trúc dự án.

### Kiểm tra liên kết tới tài liệu bên ngoài

Nếu Javadoc tạo liên kết tới Java SE hoặc API bên thứ ba, build có thể phụ thuộc vào mạng và tài liệu ngoài. Hãy xác nhận URL/version đúng và máy build truy cập được nguồn index tài liệu. Với môi trường CI bị giới hạn mạng, có thể dùng bản tài liệu tham chiếu đã cache và cấu hình liên kết offline tương ứng; đừng xóa liên kết một cách tùy tiện nếu nó là một phần của trải nghiệm API.

## 7. Sửa lỗi JDK, source level và encoding

Javadoc chạy bằng JDK của build, vì vậy **phiên bản JDK thực tế** quan trọng hơn phiên bản JDK bạn nghĩ IDE đang sử dụng.

Kiểm tra:

```sh
java -version
mvn -version
./gradlew --version
```

Một số nguyên nhân thường gặp:

- Build chạy bằng JDK cũ hơn source level hoặc API mà mã nguồn yêu cầu.
- IDE dùng một JDK, CI dùng JDK khác; lỗi chỉ xuất hiện khi release.
- Javadoc tool không nhận biết source syntax mới hoặc module API cần thiết.
- Comment chứa tiếng Việt nhưng source encoding, encoding đầu vào và encoding HTML đầu ra không thống nhất.

Nên thống nhất JDK/toolchain giữa máy phát triển và CI. Nếu dự án biên dịch với Java 17, hãy cấu hình compiler và Javadoc chạy bằng toolchain phù hợp; chỉ đặt source/target trong compiler không tự đảm bảo tiến trình Javadoc dùng cùng JDK nếu build có cấu hình riêng.

Đối với tiếng Việt, đặt rõ:

- **Encoding đầu vào**: cách đọc file source và comment, thường là UTF-8.
- **Charset của HTML**: bộ ký tự mà trình duyệt/IDE dùng để hiển thị tài liệu.
- **Doc encoding**: encoding của các tệp HTML được sinh.

Nếu thiếu cấu hình, tài liệu có thể sinh thành công nhưng chữ tiếng Việt bị lỗi dấu hoặc hiển thị sai. Vì vậy cần kiểm tra trực tiếp HTML sau khi sinh, không chỉ dựa vào exit code.

## 8. Cấu hình Maven tạo và kiểm tra Javadoc JAR

Với dự án Maven có `<packaging>jar</packaging>`, thêm `maven-javadoc-plugin` để tạo và đính kèm Javadoc JAR:

```xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-javadoc-plugin</artifactId>
            <version>3.11.2</version>
            <configuration>
                <encoding>UTF-8</encoding>
                <charset>UTF-8</charset>
                <docencoding>UTF-8</docencoding>
                <doclint>all</doclint>
                <failOnError>true</failOnError>
            </configuration>
            <executions>
                <execution>
                    <id>attach-javadocs</id>
                    <phase>package</phase>
                    <goals>
                        <goal>jar</goal>
                    </goals>
                </execution>
            </executions>
        </plugin>
    </plugins>
</build>
```

Các thiết lập chính:

- `encoding` đọc source theo UTF-8.
- `charset` và `docencoding` xác định encoding cho tài liệu được sinh.
- `doclint` chọn nhóm kiểm tra; `all` yêu cầu kiểm tra đầy đủ, gồm cả nhóm missing theo Javadoc tool hỗ trợ.
- `failOnError` giữ build ở trạng thái thất bại nếu có lỗi Javadoc, giúp lỗi được phát hiện trước release.
- Goal `jar` tạo Javadoc và đóng gói thành artifact có classifier `javadoc`.

Sau khi sửa doc comment, chạy:

```sh
mvn clean javadoc:javadoc
mvn clean package
```

Với execution đã gắn ở phase `package`, lệnh thứ hai sẽ tạo Javadoc JAR trong quá trình đóng gói. Tên tệp dự kiến:

```text
target/
├── date-utils-1.2.0.jar
└── date-utils-1.2.0-javadoc.jar
```

Nếu dự án cũng cấu hình `maven-source-plugin`, sources JAR sẽ được tạo riêng. Chạy `mvn clean verify` là bước kiểm tra vòng đời dự án thường dùng trước khi phát hành; hãy bảo đảm goal Javadoc đã được gắn vào lifecycle như cấu hình trên.

**Không nên** đặt `doclint=none` hoặc `failOnError=false` chỉ để build xanh khi chưa hiểu lỗi. Nếu dự án có một nhóm kiểm tra không phù hợp với chính sách hiện tại, có thể nới đúng nhóm đó, ví dụ `all,-missing`, đồng thời ghi nhận lý do và vẫn giữ các kiểm tra cú pháp/HTML/tham chiếu.

## 9. Cấu hình Gradle tạo Javadoc JAR

Với dự án thư viện dùng Kotlin DSL, plugin `java-library` cung cấp API để gắn Javadoc JAR vào Java component:

```kotlin
plugins {
    id("java-library")
    id("maven-publish")
}

group = "com.example"
version = "1.2.0"

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
    withJavadocJar()
}

tasks.withType<Javadoc>().configureEach {
    options.encoding = "UTF-8"
    options.charSet = "UTF-8"
    options.docEncoding = "UTF-8"
    options.addBooleanOption("Xdoclint:all", true)
}

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
        }
    }
}
```

Đây là cấu hình minh họa cho thư viện Java; namespace `com.example` cần được thay bằng namespace đã xác minh trước khi phát hành. `withJavadocJar()` tạo task `javadocJar` và thêm Javadoc artifact vào Java component được publication sử dụng. Cấu hình encoding giúp tài liệu tiếng Việt hiển thị nhất quán; `Xdoclint:all` yêu cầu Javadoc tool kiểm tra các nhóm DocLint.

Chạy:

```sh
./gradlew :date-utils:javadoc --stacktrace
./gradlew :date-utils:javadocJar --stacktrace
```

Nếu cần kiểm tra publication trong Maven local:

```sh
./gradlew :date-utils:publishToMavenLocal
```

Tác vụ publish cần publication/repository phù hợp trong build. Với cấu hình `maven-publish` ở ví dụ, `publishToMavenLocal` dùng Maven local để kiểm tra artifact; thao tác này không đồng nghĩa đã upload lên Maven Central.

Tệp dự kiến trong thư mục build:

```text
date-utils/build/
├── docs/javadoc/
└── libs/
    ├── date-utils-1.2.0.jar
    └── date-utils-1.2.0-javadoc.jar
```

Đường dẫn `docs/javadoc/` là đầu ra Javadoc mặc định thường gặp của Gradle; vị trí thực tế có thể đổi theo cấu hình task. Hãy xác minh artifact JAR đã được tạo và đính kèm vào publication, thay vì chỉ kiểm tra thư mục HTML.

## 10. Bảng chẩn đoán nhanh

| Thông báo hoặc biểu hiện | Nguyên nhân cần kiểm tra | Hướng xử lý |
|---|---|---|
`error: malformed HTML` | HTML trong doc comment sai cấu trúc | Đóng thẻ, sửa cách lồng HTML, dùng tag Javadoc cho code/literal |
`reference not found` | `{@link}`, `@see` hoặc tên kiểu/thành viên sai | Kiểm tra import, package, chữ ký method và dependency |
`package ... does not exist` | Thiếu dependency hoặc package không nằm trong source/module path | Kiểm tra compile/Javadoc classpath, module và source roots |
`unknown tag` | Tag không được Javadoc tool hoặc taglet nhận diện | Sửa tag, cấu hình taglet/custom tag nếu thật sự cần |
`@param name not found` | Tên tag không khớp tham số hoặc type parameter | Đối chiếu chữ ký method và đổi đúng tên |
`@return cannot be used here` | Gắn `@return` vào method `void` hoặc sai vị trí | Bỏ tag hoặc sửa tài liệu theo kiểu trả về |
Ký tự tiếng Việt lỗi dấu | Encoding source/HTML không thống nhất | Đặt UTF-8 cho source, charset và docencoding; mở HTML kiểm tra |
Javadoc chạy ở local nhưng fail trên CI | JDK, profile, dependency hoặc đường dẫn tài liệu khác nhau | So sánh JDK/toolchain, lệnh build và repository |
Tạo HTML thành công nhưng không có Javadoc JAR | Chỉ chạy goal Javadoc, chưa chạy goal đóng gói hoặc chưa bật `withJavadocJar()` | Maven chạy `javadoc:jar`; Gradle bật `withJavadocJar()` và chạy task `javadocJar` |
Link tài liệu ngoài không resolve | Không tải được index tài liệu hoặc sai URL/version | Sửa link hoặc cấu hình link offline/cache phù hợp |

## 11. Quy trình sửa lỗi trước khi xuất bản

1. **Chạy riêng tác vụ Javadoc.** Dùng Maven `javadoc:javadoc` hoặc Gradle `javadoc` để thu được thông báo gốc.
2. **Xác nhận môi trường.** Đối chiếu JDK, toolchain, source level, encoding và cấu hình module giữa máy local với CI.
3. **Sửa tại nguồn.** Sửa doc comment, tag, HTML, tham chiếu API, dependency hoặc source path. Chỉ nới DocLint khi có lý do rõ ràng và giữ các kiểm tra quan trọng.
4. **Tạo Javadoc JAR.** Dùng Maven `javadoc:jar` hoặc Gradle `javadocJar` và xác minh đúng tên/classifier.
5. **Mở và kiểm tra nội dung.** Xác nhận HTML có trang chỉ mục, package/class cần thiết, liên kết hoạt động và tiếng Việt hiển thị đúng.
6. **Kiểm tra publication thử.** Với Maven, chạy vòng đời có gắn goal Javadoc; với Gradle, kiểm tra Java component hoặc `publishToMavenLocal`. Đối chiếu JAR chính, sources JAR, Javadoc JAR và POM.
7. **Chỉ chuyển sang bước phát hành khi cổng Javadoc đạt.** Sau đó mới thực hiện các bước ký, upload và xác minh release theo quy trình Maven Central của dự án.

## 12. Bài tập tự kiểm tra

**Bài 1.** Một method có chữ ký `public String format(LocalDate date)` nhưng doc comment chứa `@param input`. Vì sao DocLint báo lỗi?

**Đáp án:** Tên tham số trong tag không tồn tại trong chữ ký method. Đổi thành `@param date` và mô tả đúng ý nghĩa tham số.

**Bài 2.** Build Maven tạo được JAR chính nhưng không có `date-utils-1.2.0-javadoc.jar`. Bạn cần kiểm tra điều gì?

**Đáp án:** Xác nhận `maven-javadoc-plugin` có được cấu hình goal `jar` hay không, execution có gắn vào lifecycle không và build đã chạy tới phase đó chưa. Goal `javadoc:javadoc` chỉ sinh tài liệu HTML, không thay cho goal đóng gói Javadoc JAR.

**Bài 3.** Javadoc chạy thành công trên máy cá nhân nhưng CI báo `reference not found`. Nên so sánh những gì?

**Đáp án:** JDK/toolchain, source set/module path, dependency và profile build, cấu hình liên kết tài liệu bên ngoài, cũng như version plugin Javadoc. Sau đó chạy cùng một lệnh trên hai môi trường để tái hiện.

**Bài 4.** Có nên đặt `doclint=none` để vượt qua lỗi HTML không?

**Đáp án:** Không nên. Hãy sửa HTML sai. Chỉ loại trừ một nhóm kiểm tra khi đã xác định cảnh báo nào không thuộc chính sách của dự án; không tắt toàn bộ kiểm tra để che lỗi trước phát hành.

Một Javadoc JAR đạt yêu cầu phải được sinh từ đúng source và JDK của bản phát hành, có liên kết API hợp lệ, HTML đúng cấu trúc, encoding chính xác và được gắn vào cùng phiên bản artifact. Kiểm tra những điều này trước khi ký và upload giúp người tiêu thụ thư viện nhận được tài liệu đúng với API mà họ đang sử dụng.
