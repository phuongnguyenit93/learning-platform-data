# Phân biệt JAR chính, sources JAR và Javadoc JAR

Khi xuất bản một thư viện Java lên Maven Central, một phiên bản thường đi kèm **ba tệp có đuôi `.jar`**: JAR chính, sources JAR và Javadoc JAR. Cả ba đều là tệp lưu trữ theo định dạng JAR, nhưng phục vụ ba mục đích riêng: cung cấp mã đã biên dịch, cung cấp mã nguồn và cung cấp tài liệu API. Phân biệt đúng chúng giúp người phát hành tạo bản phân phối đầy đủ và giúp người sử dụng hiểu IDE hoặc hệ thống build tải từng tệp để làm gì.

Sau bài này, người học có thể:

- Nhận diện ba loại JAR từ tên tệp, nội dung bên trong và `classifier`.
- Giải thích vì sao ứng dụng cần JAR chính để biên dịch/chạy, còn sources và Javadoc chủ yếu phục vụ đọc hiểu, gỡ lỗi và tra cứu API.
- Cấu hình Maven hoặc Gradle tạo và đính kèm các JAR vào **cùng một phiên bản** thư viện.
- Kiểm tra gói phát hành trước khi ký và đưa lên Maven Central.

## 1. Một GAV, nhiều tệp khác vai trò

Một thư viện JVM được nhận diện cơ bản bởi ba tọa độ **GAV**:

| Thành phần | Ví dụ | Ý nghĩa |
|---|---|---|
| `groupId` | `com.example` | Không gian tên của đơn vị phát hành; khi xuất bản thật phải dùng namespace mình có quyền sử dụng. |
| `artifactId` | `date-utils` | Tên module/thư viện. |
| `version` | `1.2.0` | Phiên bản phát hành cụ thể. |

Với GAV minh họa `com.example:date-utils:1.2.0`, một thư mục phiên bản trong kho Maven có thể chứa:

```text
com/example/date-utils/1.2.0/
├── date-utils-1.2.0.pom
├── date-utils-1.2.0.jar
├── date-utils-1.2.0-sources.jar
└── date-utils-1.2.0-javadoc.jar
```

`date-utils-1.2.0.jar` là **artifact chính** của một module có kiểu đóng gói `jar`; theo quy ước, tệp này **không có classifier**. Hai tệp còn lại dùng chính GAV đó nhưng thêm `classifier`:

- **`sources`**: `date-utils-1.2.0-sources.jar`.
- **`javadoc`**: `date-utils-1.2.0-javadoc.jar`.

`classifier` là phần định danh biến thể của artifact, không phải một phiên bản mới, một `artifactId` mới hay một phần của `groupId`. Cả ba tệp cùng có phần mở rộng `jar`. Trong Maven, loại tệp (thường là `jar`) và classifier là hai khái niệm riêng. Cách hiển thị đầy đủ trong một số công cụ có thể đặt `type` và `classifier` ở các vị trí khác nhau; tên tệp là cách trực quan nhất để nhận diện.

Tệp `.pom` trong ví dụ **không phải JAR thứ tư**: POM lưu metadata của bản phát hành, thông tin phụ thuộc và các thông tin dự án. Công cụ build dùng POM để tìm và giải quyết dependency; nó không chứa mã bytecode của thư viện. Khi ký artifact, kho có thể có thêm các tệp chữ ký `.asc` và tệp checksum; các tệp đó cũng không thay đổi vai trò của ba JAR.

## 2. So sánh ba loại JAR

| Tiêu chí | JAR chính | Sources JAR | Javadoc JAR |
|---|---|---|---|
| Tên thông dụng | `artifactId-version.jar` | `artifactId-version-sources.jar` | `artifactId-version-javadoc.jar` |
| Classifier | Không có | `sources` | `javadoc` |
| Nội dung tiêu biểu | `.class`, tài nguyên chạy, `META-INF/` | `.java` hoặc `.kt`, tài nguyên nguồn thích hợp | `.html`, CSS, JavaScript, chỉ mục tra cứu |
| Đối tượng sử dụng | Trình biên dịch, JVM, công cụ build, ứng dụng phụ thuộc | Lập trình viên, IDE, debugger, công cụ đọc mã nguồn | Lập trình viên, IDE, công cụ hiển thị tài liệu API |
| Có cung cấp lớp đã biên dịch để ứng dụng gọi API? | **Có** | **Không** | **Không** |
| Thiếu tệp này thì sao? | Phụ thuộc thư viện thường không thể biên dịch/chạy | Chương trình vẫn chạy; khó đọc mã và gỡ lỗi trong IDE hơn | Chương trình vẫn chạy; khó tra cứu tài liệu đóng gói hơn |

### 2.1. JAR chính: mã thực sự được liên kết và chạy

Xét một lớp nguồn:

```java
package com.example.dateutils;

import java.time.LocalDate;

/** Các tiện ích xử lý ngày tháng. */
public final class DateFormatter {
    private DateFormatter() {}

    /** Trả về biểu diễn ISO-8601 của một ngày. */
    public static String toIso(LocalDate date) {
        return date.toString();
    }
}
```

Sau khi biên dịch, JAR chính sẽ chứa một mục tương tự:

```text
META-INF/MANIFEST.MF
com/example/dateutils/DateFormatter.class
```

Tệp `.class` chứa **Java bytecode** để JVM nạp khi ứng dụng dùng `DateFormatter.toIso(...)`. JAR cũng có thể chứa cấu hình, tài nguyên, thông tin service provider và các tệp cần thiết lúc chạy. Thông thường, JAR của thư viện **không tự đóng gói toàn bộ dependency bên thứ ba**; các phụ thuộc được khai báo trong POM/metadata và được công cụ build giải quyết. Một *fat JAR* hoặc *uber JAR* là cách đóng gói khác, không phải bản chất bắt buộc của JAR chính.

JAR chính của thư viện cũng **không nhất thiết chạy được với `java -jar`**: lệnh đó chỉ phù hợp khi artifact có entry point được khai báo và được đóng gói như ứng dụng thực thi. Thư viện thường được dùng bằng cách khai báo dependency, rồi gọi các lớp/phương thức từ chương trình khác.

### 2.2. Sources JAR: mã nguồn tương ứng với bản phát hành

Sources JAR chứa các tệp nguồn để đọc và tra cứu, chẳng hạn:

```text
com/example/dateutils/DateFormatter.java
```

Khi người dùng đặt breakpoint, mở định nghĩa phương thức hoặc chọn *Go to Declaration* trong IDE, sources JAR giúp IDE hiển thị **mã nguồn thực** thay vì chỉ xem chữ ký lớp hoặc mã được dịch ngược từ `.class`. Với thư viện Kotlin, tệp nguồn có thể mang đuôi `.kt`.

Sources JAR **không được đưa vào classpath để thay cho JAR chính**: mã `.java` bên trong chưa phải bytecode mà JVM có thể nạp. Nó cũng không tự động làm cho ứng dụng sử dụng dependency chạy nhanh hơn hoặc đổi hành vi runtime. Chất lượng của sources JAR phụ thuộc vào việc nguồn được đóng gói có **đúng commit/nội dung** tạo ra JAR chính hay không. Nếu nguồn sai phiên bản, IDE có thể hiển thị các dòng mã khác với bytecode đang thực thi, gây nhầm lẫn khi gỡ lỗi.

Trước khi phát hành, cần kiểm tra nguồn đưa vào sources JAR không vô tình chứa khóa riêng, token, cấu hình bí mật hoặc tệp nội bộ. Với thư viện công khai, sources JAR có thể được tải và đọc như các artifact công khai khác.

### 2.3. Javadoc JAR: tài liệu HTML của API

Javadoc JAR chứa **tài liệu API được sinh ra**, thường từ chú thích Javadoc và khai báo lớp/phương thức công khai. Với lớp ví dụ ở trên, nội dung có thể gồm:

```text
index.html
com/example/dateutils/package-summary.html
com/example/dateutils/DateFormatter.html
stylesheet.css
```

Trình đọc tài liệu hoặc IDE có thể mở các trang này để giải thích tham số, kiểu trả về, mục đích của API và các lưu ý sử dụng. Chú thích `/** ... */` trong nguồn là đầu vào của công cụ Javadoc; **Javadoc JAR chứa kết quả tài liệu**, không phải tập hợp bản sao của tất cả file `.java`.

Javadoc JAR vẫn là một tệp JAR vì JAR là một dạng tệp lưu trữ ZIP; bên trong nó chủ yếu là HTML và tài nguyên trình bày. Không dùng `java -jar ...-javadoc.jar` để chạy thư viện. Có Javadoc JAR cũng chưa bảo đảm tài liệu hữu ích: cần viết chú thích rõ nghĩa, chọn đúng phạm vi API và kiểm tra quá trình sinh tài liệu thành công.

## 3. Điều gì xảy ra khi ứng dụng khai báo dependency?

Ứng dụng Maven có thể khai báo:

```xml
<dependency>
    <groupId>com.example</groupId>
    <artifactId>date-utils</artifactId>
    <version>1.2.0</version>
</dependency>
```

Với Gradle Kotlin DSL, cách dùng tương đương là:

```kotlin
dependencies {
    implementation("com.example:date-utils:1.2.0")
}
```

Hai khai báo trên **mặc định yêu cầu artifact chính** và metadata phụ thuộc; chúng không biến sources hay Javadoc thành thư viện thực thi. IDE có thể tự tải thêm biến thể `sources` hoặc `javadoc` để hỗ trợ đọc code và tài liệu, tùy cấu hình và khả năng cung cấp của kho. Vì vậy, việc thấy IDE tải `-sources.jar` không có nghĩa hai JAR đang chạy song song trên JVM.

Một số biểu hiện thường gặp:

1. **Có JAR chính, thiếu sources JAR:** chương trình vẫn biên dịch/chạy, nhưng IDE có thể chỉ hiển thị chữ ký phương thức hoặc mã dịch ngược.
2. **Có JAR chính, thiếu Javadoc JAR:** chương trình vẫn biên dịch/chạy, nhưng tài liệu API đóng gói không sẵn có để IDE tra cứu.
3. **Có sources và Javadoc nhưng thiếu JAR chính:** những tệp hỗ trợ đó không cung cấp lớp `.class` để thay thế; dependency thông thường không thể dùng đúng cách.
4. **Tên classifier sai**, chẳng hạn `-source.jar` thay vì `-sources.jar`: hệ thống/IDE tìm classifier chuẩn `sources` sẽ không tự ghép được tệp như mong đợi.

## 4. Tạo đủ ba JAR khi dùng Maven

Với dự án Maven có `<packaging>jar</packaging>`, vòng đời đóng gói mặc định tạo JAR chính. Để đính kèm hai tệp hỗ trợ, khai báo plugin tạo sources và Javadoc trong `pom.xml`. Đoạn dưới minh họa phần `<build>`; phiên bản plugin được cố định để giúp build có thể lặp lại:

```xml
<build>
    <plugins>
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

Khi chạy:

```shell
mvn clean package
```

với `artifactId=date-utils` và `version=1.2.0`, thư mục `target/` dự kiến có:

```text
target/
├── date-utils-1.2.0.jar
├── date-utils-1.2.0-sources.jar
└── date-utils-1.2.0-javadoc.jar
```

`maven-source-plugin` gắn tệp có classifier `sources`; `maven-javadoc-plugin` gắn tệp có classifier `javadoc` vào cùng Maven project. Nếu API hoặc chú thích Javadoc có vấn đề khiến tác vụ sinh tài liệu lỗi, cần sửa nguyên nhân trước khi phát hành. Ví dụ này tập trung vào ba JAR; một POM đủ điều kiện xuất bản Maven Central còn cần metadata dự án phù hợp, thông tin bản quyền/SCM và cơ chế ký các artifact theo quy trình phát hành.

## 5. Tạo đủ ba JAR khi dùng Gradle

Với dự án **Java Library** sử dụng Gradle Kotlin DSL (`build.gradle.kts`), có thể bật tác vụ tạo cả sources JAR và Javadoc JAR:

```kotlin
plugins {
    `java-library`
    `maven-publish`
}

group = "com.example"
version = "1.2.0"

java {
    withSourcesJar()
    withJavadocJar()
}

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
            pom {
                name.set("date-utils")
                description.set("Tiện ích xử lý ngày tháng")
            }
        }
    }
}
```

Trong đoạn mã trên, `withSourcesJar()` tạo biến thể `sources` và `withJavadocJar()` tạo biến thể `javadoc`. Dòng `from(components["java"])` nối các artifact của Java component vào Maven publication để phát hành cùng JAR chính, cùng GAV. Các plugin/tác vụ phát hành lên Maven Central và ký GPG được cấu hình thêm trong quy trình thực tế; đoạn mã trên chỉ minh họa việc **tạo và gắn đúng ba JAR**.

Có thể chạy `./gradlew clean build` để kiểm tra build hoặc `./gradlew publishToMavenLocal` để kiểm tra Maven publication trong kho cục bộ (trên Windows có thể dùng `gradlew.bat`). Với cấu hình trên, những tệp JAR dự kiến xuất hiện trong `build/libs/`:

```text
build/libs/
├── date-utils-1.2.0.jar
├── date-utils-1.2.0-sources.jar
└── date-utils-1.2.0-javadoc.jar
```

Việc xuất bản thật phải bảo đảm các artifact được gắn vào đúng publication. Không nên tự tạo publication chỉ chứa JAR chính rồi giả định Gradle sẽ tự bổ sung hai tệp phụ trợ vào publication ấy.

## 6. Kiểm tra trước khi ký và xuất bản lên Maven Central

**Bước 1 — Kiểm tra tên và tọa độ.** Xác minh ba JAR có cùng `artifactId` và `version`, trong đó chỉ sources và Javadoc có classifier tương ứng. POM phải trỏ tới GAV của đúng module, khai báo dependencies và metadata cần thiết. Đối với dự án thật, `groupId` phải thuộc namespace đã được xác minh quyền sở hữu.

**Bước 2 — Mở nội dung của từng JAR.** Công cụ `jar` đi kèm JDK có thể liệt kê tệp:

```shell
jar tf target/date-utils-1.2.0.jar
jar tf target/date-utils-1.2.0-sources.jar
jar tf target/date-utils-1.2.0-javadoc.jar
```

Thay `target/` bằng `build/libs/` nếu dùng Gradle. Trong kết quả, JAR chính phải có `.class` của API đã biên dịch; sources JAR phải có các file `.java` tương ứng; Javadoc JAR phải có `index.html` cùng các trang tài liệu API. Việc chỉ nhìn thấy ba tên tệp mà không kiểm tra bên trong có thể bỏ sót JAR rỗng hoặc đóng gói nhầm nội dung.

**Bước 3 — Đối chiếu với mã nguồn và API.** Dùng một phiên bản source được kiểm soát để tạo cả ba JAR. Kiểm tra một lớp public đại diện: có `.class` trong JAR chính, `.java` trong sources JAR và trang tài liệu tương ứng trong Javadoc JAR. Nếu dự án không chứa API public hoặc chủ đích không sinh một số tài liệu, cần kiểm tra theo cấu trúc thật của dự án thay vì áp đặt tên file giả định.

**Bước 4 — Kiểm tra đường đi của người dùng.** Cài bản phát hành thử vào Maven local hoặc kho thử nghiệm, tạo ứng dụng mẫu chỉ khai báo GAV rồi xác nhận công cụ build resolve JAR chính và dependencies. Trong IDE, thử mở mã nguồn và tài liệu của một lớp để xác minh các attachment được liên kết đúng.

**Bước 5 — Hoàn tất gói phát hành.** Khi nội dung đã đúng, mới ký các artifact cần thiết (thường gồm JAR chính, sources JAR, Javadoc JAR và POM) và chạy bước kiểm chứng của quy trình phát hành Maven Central. Maven Central lưu các bản phát hành theo phiên bản ổn định; nếu phát hiện lỗi sau khi phát hành, cách xử lý thông thường là tạo **phiên bản mới** thay vì ghi đè nội dung phiên bản cũ.

### Các lỗi dễ mắc

| Hiện tượng | Nguyên nhân cần kiểm tra | Cách khắc phục |
|---|---|---|
IDE chỉ hiện mã dịch ngược | Chưa đính kèm `-sources.jar`, sai classifier hoặc file sources không khớp phiên bản | Tạo sources JAR từ đúng source và gắn classifier `sources` vào publication |
Không thấy tài liệu API | Thiếu `-javadoc.jar`, sinh tài liệu lỗi hoặc thiếu chú thích public API | Chạy tác vụ Javadoc, kiểm tra trang HTML và gắn classifier `javadoc` |
Lỗi `ClassNotFoundException` dù có `-sources.jar` | Thiếu JAR chính hoặc dependency runtime cần thiết | Kiểm tra JAR chính, POM và cây phụ thuộc |
Ba JAR có version khác nhau | Build/publish nhầm từ các lần hoặc cấu hình version khác nhau | Dùng một phiên bản và một lần build phát hành nhất quán |
Thư mục kho có đủ JAR nhưng consumer không tải được sources | Tệp chưa gắn đúng vào Maven publication hoặc có tên/classifier khác chuẩn | Kiểm tra nội dung publication, tên file thực và tọa độ trong kho |

## 7. Bài tập tự kiểm tra

Một kho có bốn tệp:

```text
calc-kit-2.4.0.jar
calc-kit-2.4.0-sources.jar
calc-kit-2.4.0-javadoc.jar
calc-kit-2.4.0.pom
```

Hãy trả lời:

1. Tệp nào cung cấp bytecode để một ứng dụng khác gọi `Calculator.add()`? **`calc-kit-2.4.0.jar`**.
2. Tệp nào giúp IDE mở định nghĩa lớp `Calculator` dưới dạng mã nguồn? **`calc-kit-2.4.0-sources.jar`**.
3. Tệp nào chứa trang HTML giới thiệu API `Calculator`? **`calc-kit-2.4.0-javadoc.jar`**.
4. Tệp nào khai báo dependency và metadata của bản phát hành? **`calc-kit-2.4.0.pom`**.
5. Nếu IDE không tải được sources JAR, runtime của ứng dụng có nhất thiết hỏng không? **Không**; runtime phụ thuộc trước hết vào JAR chính và các dependency cần thiết.

Khi xây dựng thư viện JVM để phân phối qua Maven Central, hãy nghĩ đến **JAR chính là sản phẩm chạy được trong ứng dụng sử dụng thư viện**, **sources JAR là bản mã nguồn để con người và IDE đối chiếu**, còn **Javadoc JAR là bộ tài liệu API để tra cứu**. Ba tệp cùng thuộc một phiên bản GAV; classifier phân biệt vai trò của chúng trong quá trình sử dụng và phát hành.
