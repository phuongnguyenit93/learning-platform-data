# Tạo JAR nguồn và JAR Javadoc có nội dung phù hợp

Khi phát hành một thư viện JVM lên Maven Central, người dùng thường cần nhiều hơn tệp JAR chứa bytecode. Họ cần xem mã nguồn để hiểu cách thư viện hoạt động, điều hướng từ API đến phần triển khai trong IDE và đọc tài liệu API ngay trong trình soạn thảo. Vì vậy, một bản phát hành thư viện Java thường đính kèm **JAR nguồn** (*sources JAR*) và **JAR Javadoc** (*Javadoc JAR*) bên cạnh JAR chính.

JAR nguồn đóng gói các tệp mã nguồn tương ứng với bản binary. JAR Javadoc đóng gói tài liệu HTML được tạo từ Javadoc của API. Cả hai thường được phát hành cùng GAV với artifact chính, sử dụng classifier **sources** và **javadoc**. Muốn người dùng thực sự khai thác được chúng, nhóm cần bảo đảm nội dung đầy đủ, khớp đúng phiên bản, không chứa tệp nội bộ và có thể kiểm tra được trước khi xuất bản.

## 1. Vai trò và cấu trúc của ba loại JAR

Giả sử nhóm phát hành thư viện **date-kit** với tọa độ:

~~~
org.example.tools:date-kit:1.2.0
~~~

Một thư mục đầu ra thường có dạng:

~~~
date-kit-1.2.0.jar
date-kit-1.2.0-sources.jar
date-kit-1.2.0-javadoc.jar
date-kit-1.2.0.pom
~~~

Đây là tên tệp minh họa cho một module JAR thông thường.

| Tệp | Nội dung chính | Người dùng khai thác |
| --- | --- | --- |
| date-kit-1.2.0.jar | Bytecode đã biên dịch, tài nguyên runtime và metadata cần thiết | JVM và ứng dụng phụ thuộc vào thư viện |
| date-kit-1.2.0-sources.jar | Tệp nguồn tương ứng với bản phát hành, thường gồm các tệp .java và nguồn liên quan | IDE, lập trình viên đọc hoặc gỡ lỗi thư viện |
| date-kit-1.2.0-javadoc.jar | Trang HTML mô tả package, class, method, tham số, kết quả và ngoại lệ | IDE, trình duyệt và công cụ tạo tài liệu |
| date-kit-1.2.0.pom | Tọa độ, metadata, dependency và thông tin dự án | Maven, Gradle và công cụ quản lý phụ thuộc |

Ba tệp JAR có cùng groupId, artifactId và version. Phần **sources** hoặc **javadoc** là **classifier**, dùng để phân biệt biến thể artifact. Classifier không phải thành phần thứ tư của GAV.

Ví dụ tọa độ đầy đủ của binary là:

~~~
org.example.tools:date-kit:1.2.0
~~~

Tọa độ có classifier sources có thể được biểu diễn trong Maven như:

~~~xml
<dependency>
    <groupId>org.example.tools</groupId>
    <artifactId>date-kit</artifactId>
    <version>1.2.0</version>
    <classifier>sources</classifier>
    <type>jar</type>
</dependency>
~~~

Đây là cách chỉ định artifact bổ sung trong một số thao tác tải hoặc kiểm tra. Ứng dụng thông thường chỉ khai báo dependency đến JAR chính; IDE và công cụ phát triển có thể tự tìm, tải source/Javadoc theo cùng GAV và classifier.

## 2. Thế nào là JAR nguồn có nội dung phù hợp?

JAR nguồn tốt phải giúp người đọc hiểu đúng mã đã tạo ra binary đang dùng. Tối thiểu cần chú ý:

- **Khớp bản phát hành:** mã nguồn phải lấy từ đúng commit/tag dùng để tạo JAR chính. Không đính kèm source của nhánh mới hơn hoặc một bản sửa chưa phát hành.
- **Đủ mã nguồn công khai:** các lớp, interface, enum, annotation và package cần thiết để IDE điều hướng được phải có mặt.
- **Bao gồm nguồn sinh ra khi cần:** nếu API công khai được sinh từ annotation processor hoặc công cụ build, xác định rõ phần nguồn sinh ra có cần đưa vào JAR nguồn hay không và cấu hình source root tương ứng.
- **Không chứa đầu ra build hoặc bí mật:** không đóng gói .class, log, file tạm, cấu hình chứa token, khóa riêng, dữ liệu môi trường hay tệp chỉ dùng nội bộ.
- **Có thể đọc và tuân thủ giấy phép:** giữ header bản quyền và thông tin license cần thiết; kiểm tra các nguồn được gom vào archive có được phép phân phối hay không.

Một cấu trúc nguồn minh họa:

~~~
src/main/java/
└── org/example/tools/date/
    ├── DateParser.java
    ├── DateFormat.java
    └── package-info.java
src/main/resources/
└── org/example/tools/date/
    └── date-patterns.properties
~~~

JAR nguồn có thể chứa mã Java và những tệp nguồn/tài nguyên được cấu hình để đính kèm. Không nên giả định mọi plugin đều tự đưa mọi thư mục trong repository vào archive; cần kiểm tra danh sách entry thực tế.

### Mã nguồn cần đi cùng binary

Ví dụ JAR chính được build từ commit a1b2c3, nhưng source JAR lại được tạo từ commit mới hơn d4e5f6. Khi người dùng mở class trong IDE, phần source có thể không khớp bytecode đang chạy. Đây là lỗi phân phối gây khó khăn khi gỡ lỗi.

Do đó, CI nên tạo binary và source JAR từ **cùng một checkout, cùng version và cùng bộ source input**. Không tải mã nguồn từ một URL nhánh mặc định sau khi build rồi đóng gói độc lập.

## 3. Thế nào là JAR Javadoc có nội dung phù hợp?

Javadoc là tài liệu HTML được sinh từ comment có cấu trúc trong mã Java. Một JAR Javadoc hữu ích nên:

1. Có trang tổng quan hoặc trang chỉ mục cho package và các API công khai.
2. Mô tả chính xác hành vi của class và method, gồm điều kiện đầu vào, kết quả, tác dụng phụ và giới hạn.
3. Giải thích đầy đủ tham số bằng @param, kết quả bằng @return, ngoại lệ bằng @throws và trạng thái API bằng @since, @deprecated khi thích hợp.
4. Dùng liên kết nội bộ nhất quán để người đọc chuyển giữa class, method và package.
5. Không đưa tài liệu bí mật, thông tin vận hành nội bộ hoặc đường dẫn máy build vào nội dung công khai.

Ví dụ một API có Javadoc:

~~~java
package org.example.tools.date;

/**
 * Parses a date string using an explicitly supplied pattern.
 *
 * <p>The parser does not use the machine's default locale or time zone.
 */
public final class DateParser {

    /**
     * Parses a date value.
     *
     * @param value the text to parse; must not be null
     * @param pattern the date pattern; must not be blank
     * @return the parsed date
     * @throws IllegalArgumentException if the text does not match the pattern
     * @since 1.0
     */
    public ParsedDate parse(String value, String pattern) {
        // Implementation omitted.
        throw new UnsupportedOperationException("Example only");
    }
}
~~~

Phần thân method chỉ minh họa cấu trúc tài liệu, không phải triển khai có thể phát hành. Trong mã thật, mô tả phải phản ánh chính xác hành vi và ngoại lệ được ném.

Với API ở cấp package, có thể bổ sung package-info.java:

~~~java
/**
 * Utilities for parsing and formatting date values.
 *
 * <p>All operations require an explicit format pattern.
 */
package org.example.tools.date;
~~~

Javadoc có thể sinh trang package từ tệp này. Nếu package không có mô tả, tài liệu sinh ra dễ trở thành danh sách class rời rạc, khó giúp người dùng hiểu phạm vi API.

### Kiểm tra liên kết và tài liệu bên ngoài

Khi Javadoc tham chiếu đến API của JDK hoặc thư viện khác, cần cấu hình liên kết ngoài phù hợp để các thẻ {@link ...} trỏ đến tài liệu có thể truy cập. Nếu link sai hoặc class không tồn tại trong classpath, bước sinh Javadoc có thể cảnh báo hoặc thất bại tùy cấu hình.

Javadoc phải mô tả **API được phát hành**, không chỉ lặp lại tên method. Với method generic, overload, asynchronous API hoặc API có nullability, hãy giải thích kiểu dữ liệu và điều kiện sử dụng đủ rõ để người tiêu thụ không phải đọc mã triển khai mới hiểu được hợp đồng.

## 4. Tạo JAR nguồn và JAR Javadoc bằng Maven

Maven có các plugin chuyên dụng để tạo và gắn artifact bổ sung vào quá trình đóng gói:

- **maven-source-plugin** tạo JAR nguồn.
- **maven-javadoc-plugin** sinh HTML Javadoc và đóng gói thành JAR.

Ví dụ cấu hình trong pom.xml:

~~~xml
<project>
    <modelVersion>4.0.0</modelVersion>

    <groupId>org.example.tools</groupId>
    <artifactId>date-kit</artifactId>
    <version>1.2.0</version>
    <packaging>jar</packaging>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
    </properties>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
                <configuration>
                    <release>17</release>
                </configuration>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-source-plugin</artifactId>
                <version>3.3.1</version>
                <executions>
                    <execution>
                        <id>attach-sources</id>
                        <phase>package</phase>
                        <goals>
                            <goal>jar-no-fork</goal>
                        </goals>
                    </execution>
                </executions>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-javadoc-plugin</artifactId>
                <version>3.11.2</version>
                <configuration>
                    <source>17</source>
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
</project>
~~~

Đây là ví dụ tối giản để minh họa phần tạo archive. Trong dự án thật, cần giữ nguyên các metadata POM và cấu hình build hiện có, đồng thời sử dụng phiên bản plugin đã được tổ chức phê duyệt và cập nhật theo chính sách bảo trì.

### Vai trò của các goal

| Plugin/goal | Công việc |
| --- | --- |
| maven-source-plugin:jar-no-fork | Đóng gói source thành JAR và gắn artifact có classifier sources vào project. |
| maven-javadoc-plugin:jar | Chạy Javadoc, đóng gói HTML và gắn artifact classifier javadoc. |
| maven-compiler-plugin | Biên dịch mã nguồn theo mức Java đã chọn; cấu hình release giúp thống nhất mục tiêu bytecode/API. |

Các execution được gắn vào phase package, vì vậy lệnh:

~~~bash
mvn clean package
~~~

sẽ tạo JAR chính, source JAR và Javadoc JAR nếu build hoàn tất. Khi dự án có kiểm thử, kiểm tra tích hợp và các bước xác minh khác, nên chạy:

~~~bash
mvn clean verify
~~~

verify chạy các phase trước đó trong lifecycle, bao gồm package, rồi thực hiện các kiểm tra đã cấu hình. Không dùng -DskipTests để che lỗi kiểm thử khi xác nhận một bản phát hành.

### Vì sao dùng jar-no-fork?

Goal jar-no-fork tạo source archive mà không yêu cầu plugin fork lại lifecycle build. Điều này hữu ích khi đã cấu hình execution ở phase package, tránh việc vô tình kích hoạt một vòng lifecycle lồng nhau. Nếu dùng goal khác, cần đọc đúng tài liệu plugin và kiểm tra phase/goal để tránh chạy build trùng lặp.

### Xử lý lỗi Javadoc

Với doclint=all và failOnError=true, lỗi trong comment hoặc cấu trúc tài liệu có thể khiến build thất bại. Đây là tín hiệu cần xử lý trước khi phát hành:

- Bổ sung mô tả cho tham số, giá trị trả về và ngoại lệ.
- Sửa thẻ HTML không hợp lệ hoặc thẻ Javadoc dùng sai.
- Kiểm tra link tới class/package không tồn tại.
- Cấu hình classpath và liên kết ngoài khi tài liệu tham chiếu API khác.
- Không tắt toàn bộ kiểm tra chỉ để pipeline chuyển xanh; nếu có ngoại lệ có chủ đích, ghi rõ lý do và phạm vi.

## 5. Tạo JAR nguồn và JAR Javadoc bằng Gradle

Với dự án Java dùng Gradle, plugin java hỗ trợ tạo hai archive này thông qua các cấu hình withSourcesJar() và withJavadocJar(). Khi kết hợp với maven-publish, các biến thể được gắn vào Java component để publication có thể xuất bản cùng artifact chính.

Ví dụ trong build.gradle.kts:

~~~kotlin
plugins {
    id("java-library")
    id("maven-publish")
}

group = "org.example.tools"
version = "1.2.0"

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
    withSourcesJar()
    withJavadocJar()
}

tasks.withType<Javadoc>().configureEach {
    options.encoding = "UTF-8"
    (options as StandardJavadocDocletOptions).apply {
        encoding = "UTF-8"
        charSet = "UTF-8"
        docEncoding = "UTF-8"
    }
}

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
            artifactId = "date-kit"
        }
    }
}
~~~

Ví dụ này dùng Java toolchain 17 để minh họa. Trong dự án thật, thay mức Java theo baseline đã cam kết. Các task source/Javadoc được tạo từ source set chính; nếu có nhiều source set hoặc nguồn sinh ra, phải xác định rõ phần nào thuộc API được phát hành.

### Các cấu hình Gradle làm gì?

- **withSourcesJar()** tạo task sourcesJar, đóng gói source của source set chính và đăng ký biến thể nguồn với Java component.
- **withJavadocJar()** tạo task javadocJar, dùng output Javadoc để tạo archive và đăng ký biến thể tài liệu.
- **from(components["java"])** đưa các biến thể của Java component vào Maven publication. Khi hai cấu hình trên đã được bật, Gradle có thể xuất bản các artifact bổ sung cùng publication.
- **maven-publish** cung cấp cơ chế tạo publication và đẩy các artifact lên Maven repository.

Không cần khai báo thủ công thêm artifact(tasks.named("sourcesJar")) hoặc artifact(tasks.named("javadocJar")) khi đã dùng Java component được cấu hình đúng, vì có thể tạo artifact trùng lặp. Với publication tự tạo không xuất phát từ components["java"], cần cấu hình đính kèm artifact tương ứng một cách tường minh và kiểm tra POM/kết quả publish.

### Chạy task để kiểm tra

~~~bash
./gradlew clean jar sourcesJar javadoc javadocJar
~~~

Trên Windows có thể dùng gradlew.bat. Lệnh gọi trực tiếp các task giúp kiểm tra riêng binary, source và Javadoc archive. Nếu source/Javadoc task không tồn tại, kiểm tra đã áp dụng Java plugin và gọi withSourcesJar(), withJavadocJar() trong khối java chưa.

### Thư viện Kotlin hoặc đa ngôn ngữ

Các ví dụ Gradle ở trên dùng Java plugin và Javadoc tool. Với thư viện Kotlin, withSourcesJar() cần được kiểm tra cùng Kotlin plugin và source set của dự án; tài liệu KDoc thường được tạo bằng Dokka. Khi đó, nhóm có thể cần cấu hình Dokka để sinh HTML và đóng gói thành classifier javadoc theo quy ước publication của mình. Không nên giả định Javadoc tool tự hiểu đầy đủ KDoc hoặc mọi source set của Kotlin.

## 6. Kiểm tra nội dung archive trước khi phát hành

Việc task kết thúc thành công chưa chứng minh archive có nội dung đúng. Cần kiểm tra **tên tệp, classifier và danh sách entry**.

### 6.1. Kiểm tra đầu ra Maven

Sau mvn clean package, xem thư mục target/:

~~~
target/
├── date-kit-1.2.0.jar
├── date-kit-1.2.0-sources.jar
└── date-kit-1.2.0-javadoc.jar
~~~

Liệt kê nội dung từng JAR:

~~~bash
jar tf target/date-kit-1.2.0.jar
jar tf target/date-kit-1.2.0-sources.jar
jar tf target/date-kit-1.2.0-javadoc.jar
~~~

### 6.2. Kiểm tra đầu ra Gradle

Sau các task Gradle, kiểm tra thư mục build/libs/:

~~~
build/libs/
├── date-kit-1.2.0.jar
├── date-kit-1.2.0-sources.jar
└── date-kit-1.2.0-javadoc.jar
~~~

Lệnh kiểm tra:

~~~bash
jar tf build/libs/date-kit-1.2.0-sources.jar
jar tf build/libs/date-kit-1.2.0-javadoc.jar
~~~

Nếu cần xem cấu trúc chi tiết hơn, có thể dùng unzip -l trên hệ điều hành có tiện ích unzip. Lệnh jar tf thuộc JDK và phù hợp để kiểm tra archive độc lập với Maven/Gradle.

### 6.3. Những dấu hiệu cần có

| Archive | Dấu hiệu nội dung hợp lý | Dấu hiệu cần điều tra |
| --- | --- | --- |
| JAR chính | Các entry .class, tài nguyên runtime và metadata dự kiến | Thiếu class công khai, lẫn file tạm hoặc chứa cấu hình bí mật |
| Sources JAR | Các package và tệp nguồn tương ứng với API của bản release | Archive rỗng, sai package, source không cùng phiên bản hoặc thiếu nguồn được mong đợi |
| Javadoc JAR | index.html, trang package/class và tài nguyên HTML/CSS/JS do Javadoc tạo | Không có trang API, link hỏng, nội dung rỗng hoặc tài liệu không phản ánh public API |

Ví dụ một phần cấu trúc:

~~~
date-kit-1.2.0-sources.jar
└── org/example/tools/date/
    ├── DateParser.java
    ├── DateFormat.java
    └── package-info.java

date-kit-1.2.0-javadoc.jar
├── index.html
├── overview-tree.html
└── org/example/tools/date/
    ├── package-summary.html
    └── DateParser.html
~~~

Tên và cấu trúc HTML cụ thể có thể khác giữa phiên bản JDK/Javadoc; cần kiểm tra nội dung thật thay vì phụ thuộc vào một danh sách entry cố định.

### 6.4. Kiểm tra độ tương ứng giữa các archive

Trước release, xác nhận:

1. Ba tệp cùng artifactId và version.
2. Source JAR chứa mã nguồn được dùng để tạo JAR chính.
3. Javadoc JAR mô tả đúng API có trong JAR chính.
4. Javadoc không có link quan trọng bị hỏng hoặc trang public API bị bỏ sót.
5. Không archive nào chứa file nội bộ, dữ liệu bí mật, output không mong muốn hoặc nội dung không có quyền phân phối.

Có thể so sánh danh sách package/class của JAR chính với nguồn và tài liệu sinh ra để phát hiện thiếu sót. Việc kiểm tra tự động có thể bổ sung kiểm tra tên archive, entry bắt buộc và dung lượng tối thiểu; tuy nhiên, đánh giá chất lượng mô tả API vẫn cần review nội dung.

## 7. Những trường hợp cần xử lý riêng

### Nguồn sinh từ annotation processor

Một số thư viện sinh Java source trong quá trình compile, chẳng hạn lớp adapter hoặc metamodel. Nếu các tệp này là một phần API người dùng cần đọc, cấu hình source JAR để bao gồm chúng theo cách build có thể tái lập. Không gom toàn bộ target/ hoặc build/ vào archive vì có thể đưa bytecode, log và file tạm vào nguồn phát hành.

Với Maven, xác định source root được plugin nhận diện và bổ sung source directory được kiểm soát khi cần. Với Gradle, đưa thư mục generated source vào source set phù hợp thay vì thêm đường dẫn đầu ra build một cách tùy tiện. Sau đó kiểm tra archive để xác nhận chỉ có các tệp mong muốn.

### Module nhiều source set

Source JAR tiêu chuẩn thường đại diện cho source set chính (main). Các source set như test, integrationTest, benchmark hoặc sample không tự động thuộc API thư viện phát hành. Chỉ đính kèm chúng khi có mục đích phân phối rõ ràng và classifier riêng, tránh nhầm source kiểm thử với source production.

### API có nhiều module

Trong Maven multi-module, mỗi module có GAV và artifact riêng. Một module date-kit-core có source/Javadoc JAR riêng; module date-kit-jackson cũng có bộ archive tương ứng. Không gộp nguồn và Javadoc của tất cả module vào một artifact nếu tọa độ phát hành được quản lý độc lập, trừ khi dự án chủ động tạo một tài liệu tổng hợp riêng.

### Javadoc có liên kết ngoài

Khi public API sử dụng kiểu từ JDK hoặc thư viện khác, cấu hình link tới tài liệu tương ứng giúp người đọc điều hướng. Chỉ sử dụng URL tài liệu ổn định và đúng phiên bản; tránh đưa đường dẫn nội bộ hoặc địa chỉ chỉ truy cập được trong mạng công ty vào Javadoc công khai.

## 8. Đưa source/Javadoc JAR vào quy trình phát hành Maven Central

Source và Javadoc JAR là artifact bổ sung của cùng một publication. Khi publish, chúng cần được đưa vào **cùng quy trình release** với JAR chính và POM:

1. Build binary, source và Javadoc từ cùng revision.
2. Chạy test và kiểm tra Javadoc; xử lý lỗi tài liệu trước khi phát hành.
3. Kiểm tra nội dung các archive và metadata POM.
4. Gắn classifier sources và javadoc cho đúng GAV.
5. Ký các artifact theo quy trình ký của tổ chức và chính sách phát hành đang áp dụng; kiểm tra chữ ký/checksum tương ứng.
6. Publish publication đầy đủ lên Maven Central.
7. Xác minh POM, JAR chính, source JAR, Javadoc JAR và chữ ký của từng tệp đã được công bố.
8. Tạo một dự án tiêu thụ thử để kiểm tra dependency; trong IDE, xác nhận có thể tải và điều hướng source/Javadoc nếu công cụ hỗ trợ.

Với Maven, các plugin source/Javadoc đính kèm archive vào project trước khi giai đoạn deploy thực hiện. Với Gradle, from(components["java"]) có thể đưa các biến thể đã bật vào Maven publication. Dù dùng công cụ nào, hãy kiểm tra **nội dung publication cuối cùng**, không chỉ nhìn thấy task tạo archive.

### Kiểm tra publication trước khi gửi đi

Với Maven, có thể xem thư mục staging hoặc thư mục đầu ra do pipeline chuẩn bị. Với Gradle, có thể dùng publication và repository thử nghiệm nội bộ để xem các tệp được tạo ra trước khi publish Central. Khi xem kết quả, bộ artifact kỳ vọng cho module JAR thông thường là:

~~~
date-kit-1.2.0.pom
date-kit-1.2.0.jar
date-kit-1.2.0-sources.jar
date-kit-1.2.0-javadoc.jar
~~~

Đây là danh sách tệp minh họa; repository có thể có thêm checksum và chữ ký. Với module packaging=pom, BOM hoặc parent POM, không kỳ vọng luôn có JAR chính, nhưng source/Javadoc JAR cũng không mặc nhiên có ý nghĩa nếu artifact không chứa mã nguồn API.

## 9. Lỗi thường gặp và cách khắc phục

| Hiện tượng | Nguyên nhân thường gặp | Hướng xử lý |
| --- | --- | --- |
| Sources JAR được tạo nhưng rỗng hoặc thiếu package | Source root chưa được nhận diện, generated source chưa được cấu hình | Kiểm tra source set/source directory và liệt kê entry trong archive. |
| Source không khớp binary | Hai archive được tạo từ revision hoặc checkout khác nhau | Dùng cùng revision, version và input của một build release. |
| Javadoc task thất bại | Comment sai cú pháp, thiếu tham số, link không giải được hoặc cấu hình JDK không phù hợp | Đọc lỗi Javadoc, sửa tài liệu và kiểm tra toolchain/classpath. |
| Javadoc JAR tồn tại nhưng thiếu API công khai | Chỉ một phần source được đưa vào Javadoc hoặc package chưa có tài liệu | Kiểm tra source set, package và cấu hình include/exclude của plugin. |
| Gradle publication không có -sources.jar | Chưa bật withSourcesJar() hoặc publication không lấy từ Java component | Kiểm tra Java plugin, cấu hình java và from(components["java"]). |
| Có task javadocJar nhưng archive rỗng | Javadoc không có nguồn phù hợp hoặc task bị cấu hình sai | Xem output task javadoc, source set và entry trong archive. |
| Maven build không gắn source/Javadoc artifact | Execution của plugin chưa được khai báo trong build hoặc goal/phase không chạy | Kiểm tra plugin nằm trong build/plugins, execution ID, phase và goal. |
| Pipeline bỏ qua Javadoc để build thành công | Cấu hình skip hoặc không gắn goal vào lifecycle | Kiểm tra profile/parameter và bảo đảm release job thực thi goal tạo Javadoc. |
| JAR chứa source test hoặc file nội bộ | Đưa quá nhiều source directory vào archive | Chỉ chọn source set phát hành và rà soát entry trước khi ký. |
| Người dùng tải được JAR nhưng IDE không tải source | Source classifier chưa được publish hoặc repository chưa đồng bộ đầy đủ | Kiểm tra URL classifier sources, POM và trạng thái đồng bộ repository. |

Khi xử lý lỗi, kiểm tra lần lượt **source input → task sinh archive → classifier → nội dung JAR → publication → repository**. Cách này giúp xác định lỗi nằm ở mã nguồn, tài liệu, cấu hình plugin hay bước phát hành.

## 10. Bài tập thực hành

### Bài tập 1: Nhận diện classifier

Một nhóm phát hành:

~~~
org.example.tools:date-kit:1.2.0
~~~

**Câu hỏi:** Tên tệp source JAR và Javadoc JAR theo quy ước Maven là gì? Classifier có làm thay đổi GAV không?

**Đáp án:**

~~~
date-kit-1.2.0-sources.jar
date-kit-1.2.0-javadoc.jar
~~~

Classifier là thông tin phân biệt artifact bổ sung, không thay đổi ba thành phần GAV. Cả hai archive vẫn thuộc cùng module/version với JAR chính.

### Bài tập 2: Chọn cấu hình Maven

Một dự án Maven đã biên dịch thành công nhưng thư mục target/ chỉ có JAR chính. Nhóm muốn tự động đính kèm source và Javadoc trong phase package.

**Câu hỏi:** Cần khai báo plugin nào và goal nào?

**Đáp án:** Khai báo maven-source-plugin với goal jar-no-fork và maven-javadoc-plugin với goal jar, gắn các execution vào phase package. Sau đó chạy mvn clean package hoặc mvn clean verify và kiểm tra hai archive trong target/.

### Bài tập 3: Bật source và Javadoc trong Gradle

Một thư viện Java dùng java-library và maven-publish, publication được tạo từ components["java"].

**Câu hỏi:** Cần bật cấu hình nào để tạo hai archive bổ sung?

**Đáp án:**

~~~kotlin
java {
    withSourcesJar()
    withJavadocJar()
}
~~~

Giữ publication lấy từ Java component để các biến thể được đưa vào publication. Chạy các task sourcesJar và javadocJar rồi kiểm tra build/libs/.

### Bài tập 4: Đánh giá chất lượng archive

CI tạo được date-kit-1.2.0-sources.jar, nhưng khi chạy jar tf chỉ thấy một file README.md; không có package hoặc tệp Java.

**Câu hỏi:** Có thể coi source JAR đã đạt yêu cầu phát hành không? Cần kiểm tra gì?

**Đáp án:** Chưa. Kiểm tra source root, source set chính, cấu hình plugin và generated source nếu API được sinh tự động. Sau khi sửa, cần xác nhận archive có các tệp nguồn đúng package và cùng revision với binary.

### Bài tập 5: Javadoc task lỗi

Javadoc báo thiếu mô tả @param và liên kết tới một class bên ngoài không giải được.

**Câu hỏi:** Nên xử lý thế nào trước khi phát hành?

**Đáp án:** Bổ sung mô tả tham số phản ánh đúng hợp đồng API, kiểm tra classpath và cấu hình liên kết tài liệu ngoài. Chạy lại Javadoc với kiểm tra doclint; không tắt toàn bộ kiểm tra để che lỗi nếu chưa đánh giá tác động.

Một bản phát hành thư viện JVM có chất lượng cần giữ **binary, source và tài liệu API đồng bộ theo cùng GAV**. Khi source/Javadoc JAR có nội dung đầy đủ, đúng phiên bản và được kiểm tra trước khi ký, người tiêu thụ có thể điều hướng mã nguồn, đọc hợp đồng API và truy vết artifact thuận lợi hơn trong Maven Central.
