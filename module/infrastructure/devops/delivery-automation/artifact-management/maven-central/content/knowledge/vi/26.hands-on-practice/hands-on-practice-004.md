# Bài tập đóng gói: tạo JAR chính, sources, Javadoc và POM của thư viện Java

Trong bài thực hành này, bạn sẽ tạo một thư viện Java nhỏ tên **slugifier**, cấu hình Maven để đóng gói bốn thành phần cần thiết cho một thư viện JVM: JAR chính, Sources JAR, Javadoc JAR và POM. Sau đó, bạn cài bộ artifact vào một local Maven repository riêng, kiểm tra nội dung từng tệp và đối chiếu với cấu trúc Maven Repository Layout.

Đây là bước chuẩn bị publication. Bài tập dừng ở local repository, không upload lên Maven Central và không cần Central Portal token hay khóa ký. Khi bộ artifact đã đúng, có thể dùng nó làm đầu vào cho quy trình ký, tạo checksum và publish ở các bài tiếp theo.

## 1. Mục tiêu và kết quả cần đạt

Sau khi hoàn thành, bạn có thể:

- Tạo một Java library có GAV xác định.
- Cấu hình Maven Compiler Plugin để biên dịch theo Java 17.
- Tạo JAR chính từ bytecode và resource.
- Gắn Sources JAR và Javadoc JAR vào cùng publication.
- Khai báo metadata POM cần thiết cho một component công khai.
- Chạy test trước khi đóng gói.
- Cài artifact và POM vào local Maven repository sạch.
- Kiểm tra file list, classifier và nội dung archive.

Kết quả mong đợi:

| Thành phần | Tên tệp |
| --- | --- |
| JAR chính | slugifier-1.0.0.jar |
| Sources JAR | slugifier-1.0.0-sources.jar |
| Javadoc JAR | slugifier-1.0.0-javadoc.jar |
| POM | slugifier-1.0.0.pom |

Ba JAR được tạo trong thư mục target. POM là file pom.xml của dự án; Maven cài nó cùng các JAR vào local repository khi chạy install. Vì vậy, không tìm POM trong target sau lệnh package rồi kết luận rằng Maven chưa tạo POM.

## 2. Chuẩn bị môi trường

Bạn cần:

- JDK 17 hoặc tương thích.
- Maven 3.9.x hoặc Maven Wrapper của dự án.
- Terminal có lệnh java, mvn hoặc mvnw.
- IDE Java tùy chọn.

Kiểm tra:

~~~bash
java -version
mvn -version
~~~

Nếu dự án đã có Maven Wrapper, ưu tiên dùng wrapper để các thành viên chạy cùng phiên bản Maven:

~~~bash
./mvnw -version
~~~

Trên Windows PowerShell:

~~~powershell
.\mvnw.cmd -version
~~~

Trong các ví dụ tiếp theo, dùng ./mvnw trên Linux/macOS và .\mvnw.cmd trên Windows. Nếu chưa có wrapper, có thể thay bằng mvn.

## 3. Tạo cấu trúc dự án

Tạo thư mục slugifier-lab với cấu trúc:

~~~text
slugifier-lab/
├── pom.xml
└── src/
    ├── main/
    │   └── java/
    │       └── com/
    │           └── example/
    │               └── training/
    │                   └── slugifier/
    │                       └── Slugifier.java
    └── test/
        └── java/
            └── com/
                └── example/
                    └── training/
                        └── slugifier/
                            └── SlugifierTest.java
~~~

Ví dụ dùng groupId com.example.training. Đây là namespace minh họa dành cho bài tập, không dùng để publish thật. Khi phát hành, thay groupId bằng namespace đã được xác minh và thuộc quyền sử dụng của tổ chức.

Tọa độ mẫu:

~~~text
groupId:    com.example.training
artifactId: slugifier
version:    1.0.0
packaging:  jar
~~~

GAV đầy đủ:

~~~text
com.example.training:slugifier:1.0.0
~~~

Version 1.0.0 là release version. Không thêm hậu tố -SNAPSHOT trong bài tập này vì mục tiêu là mô phỏng một bộ artifact release.

## 4. Viết lớp Java cần đóng gói

Tạo file src/main/java/com/example/training/slugifier/Slugifier.java:

~~~java
package com.example.training.slugifier;

import java.text.Normalizer;
import java.util.Locale;

/**
 * Converts human-readable text into lowercase URL-friendly slugs.
 *
 * <p>Accented Latin characters are normalized, groups of non-alphanumeric
 * characters become a single hyphen, and leading or trailing hyphens
 * are removed.</p>
 */
public final class Slugifier {

    private Slugifier() {
        // Utility class.
    }

    /**
     * Converts the supplied text into a URL-friendly slug.
     *
     * @param text text to normalize; must not be null
     * @return a lowercase slug containing ASCII letters, digits and hyphens
     * @throws IllegalArgumentException if text is null
     */
    public static String toSlug(String text) {
        if (text == null) {
            throw new IllegalArgumentException("text must not be null");
        }

        String normalized = Normalizer.normalize(text, Normalizer.Form.NFD)
                .replaceAll("\\p{M}+", "")
                .toLowerCase(Locale.ROOT)
                .replaceAll("[^a-z0-9]+", "-");

        if (normalized.startsWith("-")) {
            normalized = normalized.substring(1);
        }
        if (normalized.endsWith("-")) {
            normalized = normalized.substring(0, normalized.length() - 1);
        }

        return normalized;
    }
}
~~~

Lớp này có một API public là toSlug. Javadoc đã mô tả class, tham số, kết quả và exception. Đây là điều kiện tốt để thực hành tạo Javadoc JAR: người tiêu thụ có thể đọc được cách dùng API thay vì nhận một archive tài liệu trống.

## 5. Viết unit test để kiểm tra hành vi

Tạo file src/test/java/com/example/training/slugifier/SlugifierTest.java:

~~~java
package com.example.training.slugifier;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class SlugifierTest {

    @Test
    void normalizesAccentsAndSeparators() {
        assertEquals("cafe-tea", Slugifier.toSlug("  Café & Tea  "));
    }

    @Test
    void removesLeadingAndTrailingSeparators() {
        assertEquals("release-notes-2", Slugifier.toSlug("--Release Notes 2--"));
    }

    @Test
    void returnsEmptyStringWhenNoLettersOrDigitsRemain() {
        assertEquals("", Slugifier.toSlug(" --- "));
    }

    @Test
    void rejectsNullInput() {
        assertThrows(IllegalArgumentException.class, () -> Slugifier.toSlug(null));
    }
}
~~~

Test không tạo ra JAR riêng. Test chứng minh mã nguồn hoạt động trước khi đóng gói; Maven Surefire chạy test trong lifecycle test và báo kết quả trong target/surefire-reports.

## 6. Khai báo POM cho thư viện

Tạo pom.xml ở thư mục gốc:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example.training</groupId>
    <artifactId>slugifier</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <name>Slugifier</name>
    <description>A small Java library that converts text into URL-friendly slugs.</description>
    <url>https://github.com/example-training/slugifier</url>

    <licenses>
        <license>
            <name>Apache License, Version 2.0</name>
            <url>https://www.apache.org/licenses/LICENSE-2.0.txt</url>
            <distribution>repo</distribution>
        </license>
    </licenses>

    <developers>
        <developer>
            <id>example-training</id>
            <name>Example Training Team</name>
            <organization>Example Training</organization>
        </developer>
    </developers>

    <scm>
        <connection>scm:git:https://github.com/example-training/slugifier.git</connection>
        <developerConnection>scm:git:ssh://git@github.com/example-training/slugifier.git</developerConnection>
        <url>https://github.com/example-training/slugifier</url>
    </scm>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>5.11.4</version>
            <scope>test</scope>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.16.0</version>
                <configuration>
                    <release>17</release>
                </configuration>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.6.1</version>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.5.1</version>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-source-plugin</artifactId>
                <version>3.4.0</version>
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
                <version>3.12.0</version>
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

Các domain, tên nhóm và metadata trong POM là dữ liệu minh họa. Trước khi phát hành thật, thay bằng thông tin chính xác của dự án và namespace mà bạn sở hữu.

### Vai trò của từng cấu hình

| Cấu hình | Tác dụng |
| --- | --- |
| groupId, artifactId, version | Định danh component bằng GAV |
| packaging jar | Chọn kiểu artifact chính là JAR |
| name, description, url | Giúp người dùng nhận biết dự án |
| licenses | Công bố giấy phép sử dụng |
| developers | Ghi nhận thông tin nhóm phát triển |
| scm | Liên kết kho mã nguồn |
| maven.compiler.release | Chọn Java release mục tiêu |
| maven-jar-plugin | Đóng gói class và resource thành JAR chính |
| maven-source-plugin | Tạo và attach Sources JAR |
| maven-javadoc-plugin | Tạo và attach Javadoc JAR |
| maven-surefire-plugin | Chạy unit test |

Với packaging jar, Maven đã gắn JAR Plugin vào lifecycle package. Khai báo version tường minh giúp build không phụ thuộc phiên bản plugin ngầm định từ môi trường Maven.

Source Plugin dùng goal jar-no-fork để đóng gói mã nguồn và gắn classifier sources. Javadoc Plugin dùng goal jar để tạo tài liệu API và gắn classifier javadoc. Hai goal được bind vào phase package để chạy cùng lần đóng gói.

## 7. Chạy build và cài vào local repository riêng

Tại thư mục có pom.xml, chạy:

~~~bash
rm -rf .m2-lab
./mvnw -B -ntp -Dmaven.repo.local=.m2-lab clean install
~~~

Trên Windows PowerShell:

~~~powershell
Remove-Item -LiteralPath .m2-lab -Recurse -Force -ErrorAction SilentlyContinue
.\mvnw.cmd -B -ntp -Dmaven.repo.local=.m2-lab clean install
~~~

Lệnh này:

1. Xóa output build cũ trong target.
2. Biên dịch mã nguồn chính và mã nguồn test.
3. Chạy unit test bằng Surefire.
4. Đóng gói JAR chính.
5. Tạo Sources JAR và Javadoc JAR.
6. Cài POM cùng các artifact vào local repository .m2-lab.

Lần đầu chạy có thể mất thời gian tải plugin và dependency. Nếu build thất bại ở bước Javadoc, xem phần lỗi thường gặp bên dưới trước khi bỏ qua goal tạo tài liệu.

### Kết quả trong target

Sau khi BUILD SUCCESS, kiểm tra:

~~~text
target/
├── classes/
├── generated-sources/
├── surefire-reports/
├── apidocs/
├── slugifier-1.0.0.jar
├── slugifier-1.0.0-sources.jar
└── slugifier-1.0.0-javadoc.jar
~~~

Một số thư mục phụ thuộc phiên bản plugin và cấu hình. Ba JAR có tên như trên là kết quả cần xác nhận.

### Kết quả trong local Maven repository

POM và ba JAR được cài theo Maven Repository Layout:

~~~text
.m2-lab/
└── com/
    └── example/
        └── training/
            └── slugifier/
                └── 1.0.0/
                    ├── slugifier-1.0.0.pom
                    ├── slugifier-1.0.0.jar
                    ├── slugifier-1.0.0-sources.jar
                    └── slugifier-1.0.0-javadoc.jar
~~~

Maven chuyển groupId thành các thư mục con, sau đó là artifactId và version. POM được lưu cạnh các JAR vì nó là metadata của component.

## 8. Kiểm tra từng JAR

Dùng lệnh jar tf để xem nội dung archive:

~~~bash
jar tf target/slugifier-1.0.0.jar
jar tf target/slugifier-1.0.0-sources.jar
jar tf target/slugifier-1.0.0-javadoc.jar
~~~

Các nội dung cần thấy:

| Archive | Nội dung mong đợi |
| --- | --- |
| JAR chính | com/example/training/slugifier/Slugifier.class và metadata archive |
| Sources JAR | com/example/training/slugifier/Slugifier.java |
| Javadoc JAR | index.html, package summary và tài liệu API cho Slugifier |

Có thể kiểm tra trực tiếp file trong local repository:

~~~bash
jar tf .m2-lab/com/example/training/slugifier/1.0.0/slugifier-1.0.0-sources.jar
jar tf .m2-lab/com/example/training/slugifier/1.0.0/slugifier-1.0.0-javadoc.jar
~~~

Nếu muốn đọc nội dung Javadoc, mở target/apidocs/index.html trong trình duyệt. Javadoc JAR phải chứa trang tài liệu được tạo từ source; chỉ có tên file JAR mà không có nội dung HTML cần thiết chưa phải kết quả đạt.

## 9. Kiểm tra POM đã cài

Mở:

~~~text
.m2-lab/com/example/training/slugifier/1.0.0/slugifier-1.0.0.pom
~~~

Đối chiếu các trường:

- groupId là com.example.training.
- artifactId là slugifier.
- version là 1.0.0.
- packaging là jar.
- Có name, description và url.
- Có licenses, developers và scm.
- Dependency JUnit có scope test.
- Không có version SNAPSHOT hoặc placeholder ngoài ý muốn.

Có thể xem POM hiệu lực bằng:

~~~bash
./mvnw -B help:effective-pom -Doutput=target/effective-pom.xml
~~~

Effective POM là kết quả hợp nhất POM hiện tại với parent, properties, profiles và cấu hình plugin. Nó hữu ích để chẩn đoán cấu hình build; file được publish như artifact vẫn là POM dự án đã cài vào local repository, không phải file effective-pom.xml.

## 10. Kiểm tra test và tọa độ artifact

Xem kết quả test:

~~~text
target/surefire-reports/
~~~

Kết quả mong đợi là bốn test chạy thành công, không có failure hoặc error. Nếu test không chạy, kiểm tra tên lớp test, dependency JUnit và Maven Surefire Plugin.

Kiểm tra tên artifact theo GAV:

~~~text
groupId    = com.example.training
artifactId = slugifier
version    = 1.0.0
classifier = sources hoặc javadoc (đối với hai JAR bổ sung)
type       = jar
~~~

Classifier phân biệt các biến thể của cùng artifact:

- slugifier-1.0.0.jar là artifact chính.
- slugifier-1.0.0-sources.jar là artifact có classifier sources.
- slugifier-1.0.0-javadoc.jar là artifact có classifier javadoc.

Ba file cùng thuộc một GAV. Không tăng version hoặc đổi artifactId chỉ để tạo tên file sources/Javadoc.

## 11. Đối chiếu với yêu cầu Maven Central

Đối với component có packaging khác pom, Sonatype yêu cầu JAR chính có các JAR tương ứng chứa sources và Javadoc. POM phải có tọa độ chính xác và metadata dự án. Các file được deploy cũng cần checksum hợp lệ theo yêu cầu hiện hành.

Với bài thực hành này, kiểm tra:

| Yêu cầu | Bằng chứng trong bài |
| --- | --- |
| GAV đúng | POM và đường dẫn local repository |
| POM metadata | name, description, url, license, developers, scm |
| Main artifact | slugifier-1.0.0.jar |
| Sources | slugifier-1.0.0-sources.jar |
| Javadoc | slugifier-1.0.0-javadoc.jar |
| Nội dung đúng | jar tf và trang target/apidocs |
| Dependency metadata | Dependency JUnit chỉ có scope test |

Bài này chưa tạo chữ ký OpenPGP hoặc checksum sidecar và chưa upload lên Portal. Đây là các bước tiếp theo của quy trình phát hành. Không chạy deploy để thử với GAV mẫu hoặc namespace chưa được xác minh.

## 12. Mở rộng: tạo cùng publication bằng Gradle

Nếu dự án dùng Gradle, Java plugin có thể tạo Sources JAR và Javadoc JAR qua hai cấu hình java.withSourcesJar() và java.withJavadocJar(). Maven Publish Plugin xuất các thành phần đó thành một Maven publication.

Ví dụ Kotlin DSL:

~~~kotlin
plugins {
    id("java-library")
    id("maven-publish")
}

group = "com.example.training"
version = "1.0.0"

java {
    withSourcesJar()
    withJavadocJar()
}

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
            artifactId = "slugifier"
        }
    }

    repositories {
        maven {
            name = "staging"
            url = uri(layout.buildDirectory.dir("staging-repository").get().asFile)
        }
    }
}
~~~

Chạy:

~~~bash
./gradlew clean check publishAllPublicationsToStagingRepository
~~~

Kiểm tra task được Gradle tạo theo tên repository staging của dự án. Trong thư mục build/staging-repository, xác nhận có POM, JAR chính, Sources JAR và Javadoc JAR với cùng GAV. Gradle version catalog hoặc plugin version của dự án cần được ghim theo chính sách build.

Phần mở rộng này chỉ tạo publication vào repository staging cục bộ. Không trỏ tới Maven Central trong bài tập này.

## 13. Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| Không có JAR chính | Packaging không phải jar hoặc compile/package thất bại | Kiểm tra packaging, compiler output và lỗi build trước package |
| Có JAR chính nhưng thiếu Sources JAR | Source Plugin chưa được khai báo hoặc execution không chạy | Kiểm tra maven-source-plugin và goal jar-no-fork ở phase package |
| Thiếu Javadoc JAR | Javadoc Plugin không được gắn vào lifecycle hoặc Javadoc generation lỗi | Xem log javadoc:jar, sửa lỗi Javadoc rồi chạy package lại |
| Javadoc báo lỗi ký tự/encoding | Source encoding không được khai báo hoặc file không phải UTF-8 | Đặt project.build.sourceEncoding là UTF-8 và lưu source đúng encoding |
| Javadoc không có mô tả API | Thiếu Javadoc comment trên class/member public | Bổ sung mô tả class, method, param, return và throws |
| Test không chạy | Sai package/name, thiếu JUnit hoặc Surefire chưa nhận test | Kiểm tra src/test/java, dependency và target/surefire-reports |
| POM không xuất hiện trong target | Nhầm POM artifact với output directory của package | Chạy install và kiểm tra POM trong local repository |
| POM thiếu metadata | Chưa khai báo license/developer/SCM/name/description/url | Bổ sung POM metadata rồi build/install lại |
| Local repository vẫn chứa version cũ | Đang nhìn nhầm ~/.m2 hoặc build chưa cài lại | Dùng .m2-lab riêng, xóa local repo thử nghiệm và chạy install |
| JAR có package path sai | Package khai báo không khớp thư mục hoặc source package | Đối chiếu package declaration với src/main/java |
| Version có hậu tố SNAPSHOT | POM đang dùng version phát triển | Đổi sang release version chỉ khi chuẩn bị phát hành release |

Không xử lý lỗi Javadoc bằng cách xóa plugin khỏi build chỉ để tạo JAR chính. Với publication thư viện, Sources và Javadoc là các thành phần cần được kiểm tra riêng.

## 14. Bài nộp và tiêu chí đánh giá

Nộp:

1. pom.xml hoàn chỉnh.
2. Slugifier.java và SlugifierTest.java.
3. Danh sách file trong target.
4. Danh sách file trong local repository .m2-lab.
5. Kết quả bốn unit test.
6. Kết quả jar tf của ba JAR.
7. POM đã cài trong local repository.

Thang điểm gợi ý:

| Tiêu chí | Điểm |
| --- | ---: |
| GAV và POM metadata đúng | 20 |
| JAR chính chứa class/resource đúng | 20 |
| Sources JAR có mã nguồn tương ứng | 15 |
| Javadoc JAR có tài liệu API hữu ích | 15 |
| Unit test chạy thành công | 10 |
| POM được cài đúng Maven Repository Layout | 10 |
| Giải thích đúng vai trò classifier và bước tiếp theo trước Central | 10 |
| **Tổng** | **100** |

Điều kiện đạt: có đủ POM, JAR chính, Sources JAR và Javadoc JAR; test pass; GAV của cả bốn tệp thống nhất.

## 15. Câu hỏi tự kiểm tra

### Câu 1

Vì sao chỉ có slugifier-1.0.0.jar là chưa đủ cho một thư viện Java chuẩn bị phát hành lên Maven Central?

**Đáp án:** Component có packaging jar cần cung cấp thêm Sources JAR và Javadoc JAR tương ứng để người tiêu thụ xem mã nguồn và tài liệu API. POM cũng cần metadata đúng.

### Câu 2

Vì sao POM không nằm trong target sau lệnh package?

**Đáp án:** pom.xml là POM artifact của dự án, không phải file JAR được đóng gói trong target. Khi chạy install hoặc deploy, Maven cài/gửi POM cùng artifact vào repository theo GAV.

### Câu 3

Classifier sources và javadoc có làm thay đổi GAV không?

**Đáp án:** Không. Chúng là các biến thể được gắn với cùng GAV, phân biệt qua classifier và tên file.

### Câu 4

Nếu Javadoc JAR được tạo nhưng không có trang tài liệu cho Slugifier, cần kiểm tra gì?

**Đáp án:** Kiểm tra source JAR/Javadoc Plugin có lấy đúng source không, public API đã có Javadoc comment chưa, và nội dung trong target/apidocs trước khi đóng gói.

### Câu 5

Có thể dùng groupId com.example.training để publish thư viện thật không?

**Đáp án:** Không nên. Đây là namespace minh họa. Khi phát hành, groupId phải thuộc namespace đã đăng ký/xác minh và do tổ chức có quyền sử dụng.

### Câu 6

Sau khi tạo đủ bốn thành phần, đã có thể kết luận release PUBLISHED chưa?

**Đáp án:** Chưa. Bài này mới tạo và cài artifact ở local repository. Quy trình Central còn cần kiểm tra POM/GAV, tạo checksum, ký artifact, upload bundle, validation và publish.

### Câu 7

Khi thay đổi mã nguồn sau khi tạo Sources JAR và Javadoc JAR, có nên chỉ thay JAR chính không?

**Đáp án:** Không. Cần chạy lại build để ba JAR phản ánh cùng source revision, kiểm tra lại POM và tạo lại bộ artifact đồng bộ.

## Tài liệu tham khảo chính thức

- [Apache Maven JAR Plugin — Usage](https://maven.apache.org/plugins/maven-jar-plugin/usage) — cách Maven tạo JAR chính trong phase package.
- [Apache Maven Source Plugin — Usage](https://maven.apache.org/plugins/maven-source-plugin/usage.html) — tạo Sources JAR và gắn goal jar-no-fork vào lifecycle.
- [Apache Maven Javadoc Plugin — javadoc:jar](https://maven.apache.org/plugins/maven-javadoc-plugin/jar-mojo.html) — tạo Javadoc JAR từ mã nguồn Java.
- [Apache Maven Surefire Plugin — Usage](https://maven.apache.org/surefire/maven-surefire-plugin/usage.html) — chạy unit test trong phase test.
- [Sonatype Central — Publishing Requirements](https://central.sonatype.org/publish/requirements/) — yêu cầu POM metadata, sources/Javadoc và checksum cho component.

Phiên bản plugin trong POM là ví dụ đã được ghim theo tài liệu Apache Maven tại thời điểm biên soạn. Trước khi áp dụng cho dự án thật, kiểm tra Maven/JDK tương thích và cập nhật version qua thay đổi được review.
