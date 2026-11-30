# Lộ trình từ tìm thư viện đến xuất bản và kiểm chứng một phiên bản

Maven Central là kho lưu trữ công khai quan trọng của hệ sinh thái JVM. Một nhóm có thể **tiêu thụ** thư viện do người khác phát hành bằng Maven hoặc Gradle, đồng thời có thể **sản xuất và phát hành** thư viện của chính mình. Hai chiều này gặp nhau ở một điểm: người dùng chỉ có thể tái sử dụng đáng tin cậy một phiên bản khi định danh, nội dung, metadata và nguồn gốc của phiên bản đó được kiểm tra.

Bài học dẫn qua toàn bộ vòng đời: tìm thư viện → chọn đúng phiên bản → tích hợp vào ứng dụng → định danh thư viện mới → xác minh quyền xuất bản → chuẩn bị POM, artifact và chữ ký → đưa lên Central Publisher Portal → xác nhận phiên bản đã thực sự được phân phối. Ví dụ sử dụng Java, Maven và Gradle; nguyên tắc áp dụng tương tự cho các thư viện JVM khác.

> **Bối cảnh dịch vụ:** Từ ngày 30/06/2025, OSSRH đã ngừng hoạt động. Quy trình phát hành hiện hành sử dụng **Central Publisher Portal** tại https://central.sonatype.com cùng plugin, API hoặc công cụ tích hợp phù hợp. Những hướng dẫn cũ yêu cầu đăng nhập Nexus 2/OSSRH hoặc đóng staging repository trên OSSRH không còn là quy trình mặc định.

## 1. Kết quả cần đạt

Sau bài học, người học có thể:

1. Giải thích tọa độ **GAV** và đường dẫn một phiên bản trong kho Maven.
2. Tìm và thẩm định một dependency trước khi thêm vào dự án.
3. Phân biệt build thành công, upload thành công, validation thành công và phát hành công khai thành công.
4. Chuẩn bị một thư viện có POM, license, source JAR, Javadoc JAR, chữ ký và checksum hợp lệ.
5. Mô tả vai trò của namespace, Portal user token, Maven/Gradle và pipeline CI/CD.
6. Kiểm chứng phiên bản bằng Portal, HTTP, một dự án sử dụng mới và kiểm tra chữ ký.

## 2. Sơ đồ tổng thể của một bản phát hành

```mermaid
flowchart LR
    A["Tìm thư viện"] --> B["Đọc GAV, POM và nguồn gốc"]
    B --> C["Thử tích hợp, kiểm tra tương thích"]
    C --> D["Thiết kế thư viện và chọn GAV phát hành"]
    D --> E["Xác minh namespace"]
    E --> F["Build, test, tạo sources/javadoc/POM"]
    F --> G["Ký artifact, tạo checksum"]
    G --> H["Upload lên Central Portal"]
    H --> I{"Validation đạt?"}
    I -- "Không" --> F
    I -- "Có" --> J["Publish phiên bản"]
    J --> K["Đọc lại từ Maven Central và xác minh"]
```

Quy trình có hai vai trò:

| Vai trò | Công việc | Minh chứng cần có |
| --- | --- | --- |
| Người sử dụng thư viện (*consumer*) | Tìm và đánh giá dependency, khai báo phiên bản, chạy thử | Build khóa được phiên bản và chạy được với thư viện |
| Người phát hành (*publisher*) | Chứng minh quyền với `groupId`, đóng gói, ký và publish | Portal hiển thị `PUBLISHED`, tệp tồn tại ở kho công khai, consumer độc lập tải được |
| CI/CD | Tự động hóa kiểm thử, kiểm tra release và phân phối | Log build/test/sign/upload cùng định danh deployment và commit/tag |

**Điểm chuyển giao quan trọng:** Lệnh build hoặc upload báo thành công chưa chứng minh người khác đã tải được phiên bản từ Maven Central. Cần kiểm chứng ở bước cuối.

## 3. Đọc đúng định danh GAV và cấu trúc kho lưu trữ

Mỗi phiên bản của một thư viện thường được nhận diện bởi:

```text
groupId:artifactId:version
org.apache.commons:commons-lang3:3.12.0
```

| Trường | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `groupId` | Namespace của tổ chức/nhóm phát hành; thường dựa trên tên miền viết ngược | `org.apache.commons` |
| `artifactId` | Tên thành phần bên trong namespace | `commons-lang3` |
| `version` | Phiên bản chính xác | `3.12.0` |
| `packaging` | Cách đóng gói, mặc định thường là `jar`; có thể là `pom` hoặc kiểu khác | `jar` |
| `classifier` | Biến thể bổ sung gắn với cùng GAV | `sources`, `javadoc` |

Cặp `groupId:artifactId` xác định một dòng thư viện; thêm `version` xác định một bản phát hành cụ thể. Không nên coi `artifactId` đơn lẻ là duy nhất: hai tổ chức có thể dùng cùng một tên artifact.

Với GAV giả định `io.github.examplepublisher:tiny-math:1.0.0`, bản JAR chính được lưu theo Maven Repository Layout tại:

```text
https://repo.maven.apache.org/maven2/
  io/github/examplepublisher/tiny-math/1.0.0/
    tiny-math-1.0.0.pom
    tiny-math-1.0.0.jar
    tiny-math-1.0.0-sources.jar
    tiny-math-1.0.0-javadoc.jar
```

Các tệp `.asc` là chữ ký, các tệp `.md5`/`.sha1` và có thể `.sha256`/`.sha512` là checksum của tệp tương ứng. POM còn mô tả dependencies, license, nhà phát triển và SCM. Công cụ build dựa vào POM để giải quyết *transitive dependencies*, không chỉ tải JAR chính.

**Release khác SNAPSHOT:** `1.0.0` là phiên bản phát hành xác định và về nguyên tắc bất biến. `1.0.1-SNAPSHOT` là nhãn phát triển với cơ chế phân phối riêng; không dùng snapshot làm ví dụ của bản release công khai. Một bản release đã phát hành lên Central không được thay thế byte dưới cùng GAV; sửa lỗi bằng phiên bản mới.

## 4. Chặng A — Tìm và thẩm định thư viện để sử dụng

Giả sử cần các hàm xử lý chuỗi Java. Thư viện có thật dùng để minh họa là `org.apache.commons:commons-lang3:3.12.0`.

### Bước A1. Tìm tọa độ từ nguồn đáng tin cậy

Mở [Central Portal](https://central.sonatype.com/) và tìm tên thư viện hoặc `groupId:artifactId`. Đọc trang artifact để lấy tọa độ, danh sách phiên bản, POM và liên kết đến mã nguồn. Đối chiếu thêm với repository chính thức của dự án; tránh lấy tọa độ chỉ từ bài viết không rõ tác giả hay bản sao không được duy trì.

Khi có nhiều kết quả gần tên nhau, cần đối chiếu cả `groupId`, chủ sở hữu, SCM, license và mô tả chức năng. Không suy ra một thư viện “chính chủ” chỉ từ tên trùng với tên dự án.

### Bước A2. Đánh giá trước khi thêm vào ứng dụng

| Câu hỏi | Cách kiểm tra |
| --- | --- |
| Đúng chức năng? | API/reference, ví dụ sử dụng, phạm vi của module |
| Phù hợp môi trường? | Phiên bản Java/Kotlin, kiến trúc, framework, hệ điều hành nếu có native code |
| Có thể phân phối hợp pháp? | License và nghĩa vụ đi kèm |
| Có nguồn gốc rõ ràng? | Trang dự án, SCM, tác giả/nhà phát hành, changelog |
| Rủi ro phụ thuộc? | Dependency tree, transitive dependencies, CVE, dependency conflict |
| Có duy trì và ổn định? | Release notes, lịch sử cập nhật, thay đổi phá vỡ tương thích |

Phiên bản lớn nhất không tự động là phiên bản phù hợp nhất. Trong dự án thật, chọn phiên bản đã kiểm tra tương thích, lưu cố định phiên bản và cập nhật theo quy trình kiểm thử.

### Bước A3. Khai báo dependency

Trong Maven `pom.xml`:

```xml
<dependencies>
  <dependency>
    <groupId>org.apache.commons</groupId>
    <artifactId>commons-lang3</artifactId>
    <version>3.12.0</version>
  </dependency>
</dependencies>
```

Trong Gradle Kotlin DSL `build.gradle.kts`:

```kotlin
repositories {
    mavenCentral()
}

dependencies {
    implementation("org.apache.commons:commons-lang3:3.12.0")
}
```

Kiểm tra việc resolve:

```bash
mvn dependency:tree
./gradlew dependencies --configuration runtimeClasspath
```

Trong ví dụ, chạy lệnh phù hợp với công cụ build đang sử dụng. Cần quan sát xem phiên bản cuối cùng trên dependency graph có đúng hay không, có bị BOM, dependency constraint hoặc xung đột phiên bản ghi đè hay không. Có thể viết một phép thử gọi API thực để xác nhận ứng dụng chạy được.

**Đầu ra chặng A:** ghi lại GAV, đường dẫn mã nguồn, license, phiên bản Java tối thiểu, lý do chọn phiên bản và kết quả thử tích hợp.

## 5. Chặng B — Thiết kế thư viện sẽ phát hành

Để minh họa chiều phát hành, dùng dự án **Tiny Math** và GAV giả định:

```text
io.github.examplepublisher:tiny-math:1.0.0
```

Mọi URL mang `examplepublisher` đều là placeholder phục vụ bài học. Khi thực hành phải thay bằng tài khoản, repository và namespace do chính người học sở hữu/được cấp quyền.

### Bước B1. Quyết định danh tính và chính sách phiên bản

Chọn một `groupId` nằm dưới namespace đã được xác minh, một `artifactId` ổn định và một phiên bản chưa từng công bố. Quyết định rõ Java target, các API công khai, license, mức ổn định tương thích ngược và cách phát hành bản vá.

Sử dụng Semantic Versioning làm quy ước giao tiếp khi thích hợp, nhưng không nhầm nó với yêu cầu kỹ thuật bắt buộc của kho. Tạo Git tag tương ứng với đúng commit tạo ra bản phát hành; ghi release notes/changelog giải thích thay đổi.

### Bước B2. Tạo tài khoản và xác minh namespace

1. Đăng ký/đăng nhập tại [Central Publisher Portal](https://central.sonatype.com/).
2. Khai báo namespace khớp `groupId` dự kiến. Ví dụ, người sở hữu `example.com` có thể yêu cầu `com.example`; người dùng một nền tảng mã nguồn được hỗ trợ có thể dùng namespace cá nhân như `io.github.<username>`.
3. Hoàn thành xác minh quyền sở hữu theo hướng dẫn Portal: bản ghi DNS TXT chứa khóa xác minh hoặc quy trình xác minh qua dịch vụ lưu trữ mã nguồn.
4. Kiểm tra namespace đã ở trạng thái được xác minh và tài khoản thực sự có quyền publish. Việc sở hữu repository Git không mặc nhiên cấp quyền cho mọi `groupId`.

Sau đó tạo **Portal user token** trong [trang quản lý token](https://central.sonatype.com/usertoken). Token phục vụ xác thực quá trình upload; đây là bộ thông tin đăng nhập do Portal tạo ra và phải lưu vào nơi quản lý bí mật của máy hoặc CI, không commit vào repository. Token không thay thế khóa ký.

### Bước B3. Lập danh mục các tệp bắt buộc

Một thư viện JAR thông thường cần các tệp sau:

| Thành phần | Vai trò |
| --- | --- |
| `tiny-math-1.0.0.jar` | Bytecode/ tài nguyên để consumer chạy |
| `tiny-math-1.0.0.pom` | GAV, metadata, dependency graph |
| `tiny-math-1.0.0-sources.jar` | Mã nguồn phục vụ IDE, đọc và debug |
| `tiny-math-1.0.0-javadoc.jar` | API documentation |
| `*.asc` tương ứng với mỗi tệp ở trên | Chữ ký OpenPGP để kiểm tra tính xác thực/tính toàn vẹn khi tin cậy đúng khóa |
| `*.md5`, `*.sha1` tương ứng | Checksum theo yêu cầu phân phối của Central |
| `*.sha256`, `*.sha512` nếu có | Checksum mạnh hơn để kiểm tra tính toàn vẹn |

Với artifact đóng gói kiểu `pom` thuần túy, quy tắc đính kèm source/Javadoc khác JAR thông thường; xem yêu cầu của Central cho kiểu packaging thực tế. Không tùy ý đưa các tệp thử nghiệm, secret, log hoặc tài liệu nội bộ vào artifact.

**Phân biệt ba bằng chứng:** checksum cho biết byte có khớp giá trị công bố hay không; chữ ký chứng minh nội dung được ký bằng một khóa nhất định; quyền sở hữu/nguồn gốc đáng tin đòi hỏi thêm việc xác minh danh tính và chuỗi tin cậy của khóa, SCM, quy trình CI. Một checksum có thể bị kẻ tấn công thay cùng với tệp nên không thể thay chữ ký.

## 6. Chặng C — Chuẩn bị POM và build bằng Maven

Ví dụ sau giả định một thư viện Java 17, dự án đã có source code và unit test. Cần thay metadata mẫu bằng thông tin thật; license trong POM phải đúng với giấy phép thực tế của mã nguồn.

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>

  <groupId>io.github.examplepublisher</groupId>
  <artifactId>tiny-math</artifactId>
  <version>1.0.0</version>
  <packaging>jar</packaging>

  <name>Tiny Math</name>
  <description>A small illustrative Java math library</description>
  <url>https://github.com/examplepublisher/tiny-math</url>

  <licenses>
    <license>
      <name>The Apache License, Version 2.0</name>
      <url>https://www.apache.org/licenses/LICENSE-2.0.txt</url>
    </license>
  </licenses>
  <developers>
    <developer>
      <id>examplepublisher</id>
      <name>Example Publisher</name>
      <url>https://github.com/examplepublisher</url>
    </developer>
  </developers>
  <scm>
    <connection>scm:git:https://github.com/examplepublisher/tiny-math.git</connection>
    <developerConnection>scm:git:ssh://git@github.com/examplepublisher/tiny-math.git</developerConnection>
    <url>https://github.com/examplepublisher/tiny-math</url>
  </scm>

  <properties>
    <maven.compiler.release>17</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
  </properties>

  <build>
    <plugins>
      <plugin>
        <groupId>org.apache.maven.plugins</groupId>
        <artifactId>maven-source-plugin</artifactId>
        <version>3.3.1</version>
        <executions>
          <execution>
            <id>attach-sources</id>
            <goals><goal>jar-no-fork</goal></goals>
          </execution>
        </executions>
      </plugin>

      <plugin>
        <groupId>org.apache.maven.plugins</groupId>
        <artifactId>maven-javadoc-plugin</artifactId>
        <version>3.11.3</version>
        <executions>
          <execution>
            <id>attach-javadocs</id>
            <goals><goal>jar</goal></goals>
          </execution>
        </executions>
      </plugin>

      <plugin>
        <groupId>org.apache.maven.plugins</groupId>
        <artifactId>maven-gpg-plugin</artifactId>
        <version>3.2.7</version>
        <configuration>
          <gpgArguments>
            <arg>--pinentry-mode</arg>
            <arg>loopback</arg>
          </gpgArguments>
        </configuration>
        <executions>
          <execution>
            <id>sign-artifacts</id>
            <phase>verify</phase>
            <goals><goal>sign</goal></goals>
          </execution>
        </executions>
      </plugin>

      <plugin>
        <groupId>org.sonatype.central</groupId>
        <artifactId>central-publishing-maven-plugin</artifactId>
        <version>0.12.0</version>
        <extensions>true</extensions>
        <configuration>
          <publishingServerId>central</publishingServerId>
          <autoPublish>false</autoPublish>
        </configuration>
      </plugin>
    </plugins>
  </build>
</project>
```

Trong cấu hình này:

- `maven-source-plugin` và `maven-javadoc-plugin` tạo các artifact bổ sung để IDE và người đọc có thể xem source/API.
- `maven-gpg-plugin` ký các tệp được đính kèm khi lifecycle đến `verify`; cần cấu hình khóa riêng, mật khẩu khóa và GPG trong môi trường chạy.
- `central-publishing-maven-plugin` gom bundle và đưa lên Publisher Portal khi chạy `deploy`; plugin tự tạo checksum theo cấu hình của nó nhưng không tự cung cấp metadata, source/Javadoc hoặc chữ ký còn thiếu.
- `autoPublish=false` giúp người thực hành xem kết quả validation rồi quyết định phát hành. Khi đã tin cậy pipeline, có thể cấu hình `true` theo chính sách release.

Trên máy phát triển, thông tin user token nằm trong `~/.m2/settings.xml` (không đặt vào `pom.xml`):

```xml
<settings>
  <servers>
    <server>
      <id>central</id>
      <username>REPLACE_WITH_PORTAL_TOKEN_USERNAME</username>
      <password>REPLACE_WITH_PORTAL_TOKEN_PASSWORD</password>
    </server>
  </servers>
</settings>
```

`id` phải trùng `publishingServerId` của plugin. Trong thực tế, dùng cơ chế nạp bí mật từ biến môi trường/secret manager, hạn chế quyền truy cập `settings.xml`. Ví dụ này cố ý chứa placeholder, không phải credential dùng được.

Các lệnh minh họa:

```bash
# Kiểm thử tại máy phát triển khi chưa cấu hình khóa ký:
mvn -B clean verify -Dgpg.skip=true

# Phát hành: phải có khóa ký và Portal token hợp lệ:
mvn -B clean deploy
```

Chỉ thực thi `deploy` sau khi namespace, version, POM, mã nguồn, kiểm thử và chính sách release đã sẵn sàng. Với `autoPublish=false`, `mvn deploy` có thể hoàn tất upload/validation nhưng vẫn cần thao tác **Publish** trong Portal.

## 7. Chặng D — Nếu dự án dùng Gradle

Gradle có thể tạo POM, source/Javadoc JAR và chữ ký thông qua các plugin `maven-publish`, `java`/`java-library` và `signing`. Ví dụ tối giản bằng Kotlin DSL:

```kotlin
plugins {
    `java-library`
    `maven-publish`
    signing
}

group = "io.github.examplepublisher"
version = "1.0.0"

java {
    withSourcesJar()
    withJavadocJar()
}

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
            pom {
                name.set("Tiny Math")
                description.set("A small illustrative Java math library")
                url.set("https://github.com/examplepublisher/tiny-math")
                licenses {
                    license {
                        name.set("The Apache License, Version 2.0")
                        url.set("https://www.apache.org/licenses/LICENSE-2.0.txt")
                    }
                }
                developers {
                    developer {
                        id.set("examplepublisher")
                        name.set("Example Publisher")
                    }
                }
                scm {
                    url.set("https://github.com/examplepublisher/tiny-math")
                    connection.set("scm:git:https://github.com/examplepublisher/tiny-math.git")
                }
            }
        }
    }
}

signing {
    sign(publishing.publications["mavenJava"])
}
```

Các lệnh thường dùng:

```bash
./gradlew test build
./gradlew publishToMavenLocal
```

Trước khi chạy `publishToMavenLocal` với cấu hình ký như trên, phải có khóa ký hợp lệ hoặc điều chỉnh riêng bước thử tại máy phát triển. Lệnh đó chỉ ghi vào repository Maven **cục bộ**.

Để phát hành **lên Central Publisher Portal**, cần thêm bước phân phối tương thích Portal: chẳng hạn tích hợp [JReleaser](https://jreleaser.org/) hoặc plugin cộng đồng được Sonatype liệt kê, hay đóng gói Maven repository layout thành bundle rồi gửi bằng [Publisher API](https://central.sonatype.org/publish/publish-portal-api/). **`maven-publish` của Gradle, khi đứng một mình, không tự động thực hiện luồng upload/validation/publish của Central Portal.** Sonatype hiện chưa cung cấp Gradle plugin chính thức cho Portal, nên phải kiểm tra tài liệu và phiên bản cụ thể của công cụ bổ sung.

Dù dùng Maven hay Gradle, điều kiện cuối cùng giống nhau: metadata hợp lệ, artifact được đóng gói đúng, chữ ký có thể kiểm tra và phiên bản được xác nhận trong kho công khai.

## 8. Chặng E — Ký, đóng gói và tự kiểm trước khi upload

### Bước E1. Quản lý khóa ký

OpenPGP sử dụng cặp khóa: **khóa riêng** để ký, **khóa công khai** để người nhận kiểm chứng. Với GnuPG, có thể kiểm tra khóa đã cấu hình:

```bash
gpg --list-secret-keys --keyid-format LONG
gpg --list-keys --keyid-format LONG
```

Đăng công khai khóa công khai theo hướng dẫn của nhà phát hành/khóa tin cậy để consumer có thể xác minh. Không commit khóa riêng, passphrase hoặc Portal token. CI cần secrets riêng, giới hạn quyền và cơ chế thay khóa khi bị lộ.

Ví dụ kiểm chứng một cặp tệp sau khi đã có đúng khóa công khai:

```bash
gpg --verify tiny-math-1.0.0.jar.asc tiny-math-1.0.0.jar
```

Kết quả “Good signature” chứng tỏ chữ ký phù hợp **với khóa đang được dùng**; vẫn cần xác minh fingerprint của khóa đó qua kênh đáng tin để ràng buộc khóa với chủ sở hữu dự án.

### Bước E2. Tự kiểm bundle

Trước khi phát hành, đối chiếu:

- Tọa độ `groupId/artifactId/version` trong POM và đường dẫn bundle khớp nhau.
- POM có `name`, `description`, `url`, `licenses`, `developers`, `scm` và dependency metadata đúng.
- JAR chính, sources, Javadoc có thể mở đọc; API công khai đúng version dự kiến.
- POM/JAR/source/Javadoc có chữ ký `.asc` tương ứng; checksum phù hợp với byte tệp.
- Không có secret, tệp máy cục bộ, dependency không phù hợp hay dữ liệu nội bộ trong gói.
- Tag release, commit, mã nguồn thực tế và phiên bản khai báo cùng một trạng thái đã kiểm thử.

Ví dụ kiểm tra nhanh bằng lệnh (trên môi trường có công cụ tương ứng):

```bash
jar tf target/tiny-math-1.0.0.jar
jar tf target/tiny-math-1.0.0-sources.jar
jar tf target/tiny-math-1.0.0-javadoc.jar
```

Việc tồn tại tệp chưa bảo đảm nội dung đúng; nên thử source/Javadoc, kiểm tra public API, unit test và những phụ thuộc được khai báo trong POM đã xuất bản.

## 9. Chặng F — Upload, validation và publish qua Central Portal

Một lần upload tạo một **deployment** trong Central Publisher Portal. Với Maven plugin, lệnh `mvn deploy` thực hiện phần chuẩn bị và upload tương ứng; với Gradle cần giải pháp tích hợp Portal riêng. Nếu upload bundle thủ công, bundle phải theo cấu trúc thư mục Maven Repository Layout và kèm metadata, chữ ký, checksum.

Nhìn trạng thái như một máy trạng thái:

```mermaid
stateDiagram-v2
    [*] --> PENDING: Upload bundle
    PENDING --> VALIDATING
    VALIDATING --> FAILED: Thiếu/sai metadata, chữ ký, quyền
    VALIDATING --> VALIDATED: Kiểm tra hợp lệ
    VALIDATED --> PUBLISHING: Người dùng chọn Publish
    PUBLISHING --> PUBLISHED: Phân phối thành công
    FAILED --> [*]: Sửa và tạo deployment mới
    PUBLISHED --> [*]
```

Khi chọn chế độ tự động publish, hệ thống có thể đi tiếp sau validation mà không cần bước xác nhận thủ công. Không gộp các trạng thái:

| Trạng thái | Đã khẳng định được gì? | Cần làm tiếp |
| --- | --- | --- |
| `PENDING` / `VALIDATING` | Bundle đã gửi và đang được xử lý | Theo dõi kết quả kiểm tra |
| `FAILED` | Bundle chưa đáp ứng yêu cầu hoặc có lỗi xử lý | Đọc chi tiết, sửa build/bundle, upload lại |
| `VALIDATED` | Bundle vượt qua validation | Thử nghiệm/review, sau đó Publish nếu chế độ thủ công |
| `PUBLISHING` | Đang phân phối sang kho công khai | Chờ trạng thái phát hành thành công |
| `PUBLISHED` | Portal xác nhận deployment đã phát hành | Kiểm tra file tại repository và thử consumer độc lập |

Với [Publisher API](https://central.sonatype.org/publish/publish-portal-api/), có các thao tác upload bundle, hỏi trạng thái theo `deploymentId`, publish hoặc drop deployment theo quyền và trạng thái tương ứng. `deploymentId` nên được lưu trong log release để tra soát. API token và deploymentId phục vụ các vai trò khác nhau: token cho xác thực, deploymentId cho theo dõi một lần triển khai.

> **Ranh giới quan trọng:** Khi release đã công bố lên Maven Central, không thể sửa, ghi đè hay xóa bản công bố đó theo quy trình phát hành thông thường. Nếu tìm thấy lỗi, chuẩn bị bản `1.0.1` hoặc bản mới thích hợp và phát hành lại với GAV mới.

## 10. Chặng G — Tích hợp CI/CD với kiểm soát phát hành

Một pipeline có trách nhiệm tách **xác nhận chất lượng mã** khỏi **quyền phát hành**. Chẳng hạn:

1. Mỗi pull request: build, unit test, kiểm tra dependency, API và license.
2. Trước release: chọn version, cập nhật changelog, review POM và tạo tag từ commit đã kiểm thử.
3. Khi đẩy tag phát hành được phép: dựng artifact từ commit đó, chạy test, ký và upload.
4. Theo dõi validation, chủ động Publish nếu đang dùng `autoPublish=false`.
5. Sau publish: lưu deploymentId, commit SHA, GAV và kết quả kiểm chứng từ consumer.

Ví dụ workflow GitHub Actions rút gọn cho Maven (giả định `pom.xml` ở chặng C đã cấu hình và secrets đã được thiết lập):

```yaml
name: Publish to Maven Central

on:
  push:
    tags:
      - "v*"

permissions:
  contents: read

jobs:
  release:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - name: Set up Java, Maven credentials and GPG key
        uses: actions/setup-java@v6
        with:
          distribution: temurin
          java-version: "17"
          cache: maven
          server-id: central
          server-username-env-var: MAVEN_USERNAME
          server-password-env-var: MAVEN_PASSWORD
          gpg-private-key: ${{ secrets.MAVEN_GPG_PRIVATE_KEY }}
          gpg-passphrase-env-var: MAVEN_GPG_PASSPHRASE

      - name: Build, test, sign and upload
        run: mvn -B --no-transfer-progress clean deploy
        env:
          MAVEN_USERNAME: ${{ secrets.CENTRAL_TOKEN_USERNAME }}
          MAVEN_PASSWORD: ${{ secrets.CENTRAL_TOKEN_PASSWORD }}
          MAVEN_GPG_PASSPHRASE: ${{ secrets.MAVEN_GPG_PASSPHRASE }}
```

Ví dụ này chỉ tự động đến bước upload/validation vì `autoPublish=false`. Cần xác nhận deployment trong Portal để xuất bản. Một workflow hoàn chỉnh còn nên giới hạn ai có thể tạo tag release, kiểm tra tag `v1.0.0` tương ứng POM `1.0.0`, lưu log/release provenance và tách quyền publish khỏi tác vụ chạy code không tin cậy từ pull request.

**Ba loại bí mật cần phân biệt:** token username/password của Portal xác thực upload; khóa riêng OpenPGP ký artifact; passphrase mở khóa riêng. Không in chúng vào log, không đặt vào tệp mã nguồn và không cung cấp secrets cho build từ nhánh/PR không đáng tin.

## 11. Chặng H — Kiểm chứng một phiên bản đã phát hành

Giả sử `io.github.examplepublisher:tiny-math:1.0.0` đã thật sự được phát hành (tọa độ này vẫn là ví dụ giả định, không khẳng định đang tồn tại). Làm lần lượt bốn lớp kiểm tra.

### H1. Xác minh trạng thái ở Portal

Mở deployment và xác nhận trạng thái **`PUBLISHED`**. Ghi lại `deploymentId`, GAV, thời điểm phát hành và commit/tag liên quan. `VALIDATED` chưa đủ; phiên bản có thể chưa công khai.

### H2. Kiểm tra tệp trực tiếp ở Maven Central

Cấu trúc URL theo Maven Repository Layout, ví dụ:

```text
https://repo.maven.apache.org/maven2/io/github/examplepublisher/tiny-math/1.0.0/tiny-math-1.0.0.pom
https://repo.maven.apache.org/maven2/io/github/examplepublisher/tiny-math/1.0.0/tiny-math-1.0.0.jar
https://repo.maven.apache.org/maven2/io/github/examplepublisher/tiny-math/1.0.0/tiny-math-1.0.0.jar.asc
```

Có thể dùng `curl -fI <URL>` để kiểm tra HTTP status của POM/JAR. `404` ngay sau khi publish có thể do chậm đồng bộ hoặc URL/GAV sai; cần phân biệt với thông báo `FAILED` từ Portal. Việc có trang tìm kiếm không bảo đảm rằng artifact đã có mặt trên mọi cache, và việc artifact đã được tải qua URL không bảo đảm chỉ mục tìm kiếm đã cập nhật.

### H3. Thử từ một consumer độc lập

Tạo dự án Maven mới, **không sử dụng repository local** đã chứa artifact do chính mình build. Thêm dependency theo đúng GAV phát hành; chạy một unit test gọi một API công khai. Có thể kiểm tra việc tải artifact trước bằng:

```bash
mvn -U dependency:get -Dartifact=io.github.examplepublisher:tiny-math:1.0.0 -Dtransitive=false
```

Sau đó kiểm tra POM tải về và dependency tree của dự án thử. Nếu build thành công trên một môi trường sạch, khả năng phân phối cho người dùng được chứng minh mạnh hơn chỉ bằng log của pipeline phát hành.

### H4. Kiểm tra tính toàn vẹn và chữ ký

Tải JAR và file `.asc` từ cùng phiên bản, tìm/nhận fingerprint khóa công khai của nhà phát hành qua kênh đáng tin rồi kiểm tra:

```bash
gpg --verify tiny-math-1.0.0.jar.asc tiny-math-1.0.0.jar
sha256sum tiny-math-1.0.0.jar
```

Đối chiếu SHA-256 với checksum đáng tin cậy được ghi nhận hoặc tệp `.sha256` từ repository (nếu có). Nhớ rằng chữ ký hợp lệ chỉ đủ kết luận khi đã xác minh danh tính của khóa. Muốn kiểm soát supply chain chặt chẽ hơn, lưu thêm commit/tag, log CI, SBOM hoặc attestation nếu quy trình dự án hỗ trợ.

**Định nghĩa hoàn tất:** bản phát hành được xem là kiểm chứng thành công khi Portal `PUBLISHED`, các tệp đúng GAV có thể truy cập qua repository, consumer sạch resolve và dùng được API, checksum/chữ ký vượt qua kiểm tra phù hợp.

## 12. Lỗi thường gặp và cách xác định vị trí lỗi

| Triệu chứng | Nguyên nhân cần kiểm tra | Hướng xử lý |
| --- | --- | --- |
| Tìm thấy tên gần giống nhưng code không đúng | Sai `groupId`, artifact khác chủ sở hữu | Đối chiếu GAV, POM, SCM trên Central |
| Dependency conflict hoặc `NoSuchMethodError` | Phiên bản chuyển tiếp, binary incompatibility, JDK target | In dependency tree, chọn phiên bản thống nhất, kiểm thử runtime |
| `401 Unauthorized` khi upload | Sai/thiếu Portal token, token đã hết hạn | Tạo/kiểm tra lại token và cấu hình `settings.xml`/secrets |
| `403 Forbidden` hoặc namespace bị từ chối | Tài khoản không có quyền với `groupId`; phiên bản trùng | Kiểm tra namespace, quyền publisher và version |
| Validation fail vì metadata | Thiếu `licenses`/`developers`/`scm`, sai POM | Sửa POM, build và upload deployment mới |
| Validation fail vì tệp | Thiếu source/Javadoc JAR, chữ ký, checksum hoặc layout sai | Kiểm tra bundle và plugin tạo artifact |
| GPG signing fail trong CI | Khóa riêng chưa import, sai passphrase, thiếu pinentry loopback | Kiểm tra secret injection và chế độ ký của plugin |
| Gradle `publishToMavenLocal` chạy xong nhưng Central không có gì | Mới publish vào máy cục bộ | Bổ sung integration với Central Publisher Portal |
| `mvn deploy` đã kết thúc nhưng bên ngoài chưa tải được | Deployment chỉ `VALIDATED`; đang `PUBLISHING`; hoặc chậm phân phối | Kiểm tra trạng thái Portal, thực hiện Publish và thử URL |
| Muốn ghi đè `1.0.0` đã công bố | Release của Central là bất biến | Tăng phiên bản và phát hành `1.0.1`/phiên bản mới |

Cách điều tra hiệu quả là lần theo chặng thất bại: resolve dependency → build → tạo tệp → ký → xác thực/ủy quyền → validation → publish → phân phối. Lưu lại log có GAV, commit/tag, plugin version và deploymentId; loại bỏ token, passphrase và dữ liệu nhạy cảm khỏi log chia sẻ.

## 13. Bài thực hành tổng hợp

**Bối cảnh:** Một nhóm có thư viện Java `tiny-math` chứa API `add(int, int)`. Nhóm sở hữu namespace hợp lệ, dự kiến phát hành phiên bản `1.0.0`.

**Yêu cầu thực hiện:**

1. Chọn một dependency thật trên Central để phục vụ triển khai; ghi GAV, license, SCM, mức tương thích JDK và lý do lựa chọn.
2. Viết API `add(int, int)`, unit test và hướng dẫn sử dụng ngắn; tạo POM với metadata hợp lệ, source và Javadoc.
3. Cấu hình bước ký, kiểm tra JAR, POM và `.asc`; ghi nhận fingerprint khóa công khai.
4. Lập sơ đồ CI với các cổng build, test, ký, upload, validation và publish. Nêu ai được quyền thực hiện các bước.
5. Nếu có namespace/token/khóa hợp lệ, thực hiện upload thử theo quy trình đã được cho phép; kiểm tra `VALIDATED` trước khi phát hành công khai.
6. Sau khi phiên bản thực sự `PUBLISHED`, tạo consumer độc lập tải GAV, chạy test và kiểm tra chữ ký. Nếu chỉ học trên môi trường giả lập, mô tả các lệnh sẽ chạy và bằng chứng kỳ vọng; không coi đó là bản release thật.

**Bảng nghiệm thu đề nghị:**

| Cổng | Bằng chứng đạt |
| --- | --- |
| Khám phá | Link artifact thật, GAV, license, SCM |
| Chất lượng | Unit test pass, API/JDK target rõ ràng |
| Đóng gói | POM/JAR/sources/javadoc đầy đủ, metadata phù hợp |
| Nguồn gốc | Chữ ký hợp lệ, fingerprint đã đối chiếu, liên kết với commit/tag |
| Phát hành | Deployment `PUBLISHED` cùng GAV cụ thể |
| Người dùng | Clean consumer resolve thành công và test API pass |

**Câu hỏi tình huống:** Nếu đã phát hành `1.0.0` nhưng phát hiện hàm `add` trả kết quả sai với một trường hợp biên, có nên đóng gói lại và upload với cùng GAV hay không? Không. Cần sửa, kiểm thử, cập nhật changelog, chọn phiên bản mới (ví dụ `1.0.1` theo chính sách dự án), ký và kiểm chứng lại toàn bộ luồng. Quy tắc bất biến giúp các build cũ có thể tái lập dựa trên cùng nội dung đã phát hành.

## 14. Tài liệu tham khảo chính thức

Các liên kết dưới đây là tài liệu để kiểm tra yêu cầu và cấu hình tại thời điểm triển khai (đối chiếu ngày 30/11/2026):

- [Sonatype — Yêu cầu của Maven Central: metadata, source/Javadoc, chữ ký, checksum](https://central.sonatype.org/publish/requirements/)
- [Sonatype — Đăng ký và xác minh namespace](https://central.sonatype.org/register/namespace/)
- [Sonatype — Tạo Portal user token](https://central.sonatype.org/publish/generate-portal-token/)
- [Sonatype — Plugin phát hành Maven trên Central Portal](https://central.sonatype.org/publish/publish-portal-maven/)
- [Sonatype — Các lựa chọn phát hành từ Gradle](https://central.sonatype.org/publish/publish-portal-gradle/)
- [Sonatype — Publisher API và trạng thái deployment](https://central.sonatype.org/publish/publish-portal-api/)
- [Sonatype — Hướng dẫn tạo/kiểm chứng chữ ký OpenPGP](https://central.sonatype.org/publish/requirements/gpg/)
- [Sonatype — Tại sao không thể sửa bản phát hành đã công bố](https://central.sonatype.org/faq/can-i-change-a-component/)
- [Sonatype — OSSRH sunset](https://central.sonatype.org/pages/ossrh-eol/)
- [GitHub Actions — Maven publishing và GPG trong `setup-java`](https://github.com/actions/setup-java/blob/main/docs/advanced-usage.md)

Các bước tích hợp plugin và CI có thể thay đổi theo phiên bản công cụ. Khi áp dụng cho dự án thật, ghim phiên bản plugin đã kiểm tra, đối chiếu tài liệu tương ứng và chạy thử các cổng chất lượng trước khi tạo bản release công khai.
