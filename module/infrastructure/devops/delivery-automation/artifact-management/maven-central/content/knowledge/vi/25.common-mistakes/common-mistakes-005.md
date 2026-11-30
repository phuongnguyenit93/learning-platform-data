# Cho rằng plugin upload tự tạo đủ nguồn, Javadoc và chữ ký

## 1. Hiểu nhầm phổ biến

Một lỗi thiết kế release pipeline thường gặp là thêm `central-publishing-maven-plugin` vào POM, chạy `mvn deploy` rồi cho rằng plugin sẽ tự tạo toàn bộ file cần thiết cho Maven Central. Thực tế, plugin này phụ trách đóng gói các file đã được build, tạo checksum và upload bundle lên Central Publisher Portal. Nó không tự viết source JAR, sinh tài liệu Javadoc hay tạo chữ ký GPG/PGP cho các artifact.

Nếu project chỉ tạo JAR chính rồi giao cho plugin upload, bundle có thể thiếu:

- `*-sources.jar`: mã nguồn để IDE và consumer tra cứu.
- `*-javadoc.jar`: tài liệu API để IDE và consumer xem.
- Các file chữ ký `.asc` cho POM, JAR chính, sources và Javadoc.

Portal có thể từ chối deployment trong bước validation. Trường hợp nguy hiểm hơn là nhóm chỉ kiểm tra build thành công mà không kiểm tra danh sách file trong bundle, nên lỗi chỉ được phát hiện sát thời điểm phát hành.

Trong module **DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL**, bài học này giúp phân biệt trách nhiệm của build plugin, signing plugin và publishing plugin. Mục tiêu là tránh phụ thuộc vào giả định rằng một plugin upload có thể tự tạo nội dung mà nó không sở hữu.

Sau bài học, bạn có thể:

- Giải thích plugin Central Publishing tạo gì và không tạo gì.
- Phân công đúng công cụ cho việc tạo sources, Javadoc, chữ ký, checksum và upload.
- Hiểu thứ tự build, attach, sign và bundle.
- Nhận diện cấu hình Maven/Gradle chỉ tạo file nhưng không đưa file vào publication.
- Kiểm tra file list trước khi upload và đọc validation error theo từng loại file.

## 2. Ai chịu trách nhiệm cho từng thành phần?

Một release JAR điển hình có nhiều công đoạn. Mỗi công đoạn có công cụ và đầu ra riêng:

| Thành phần/việc cần làm | Công cụ hoặc cơ chế | Đầu ra |
| --- | --- | --- |
| Biên dịch thư viện | Maven Compiler Plugin hoặc Gradle Java Plugin | JAR chính |
| Đóng gói source code | Maven Source Plugin hoặc Gradle `withSourcesJar()` | `*-sources.jar` |
| Sinh và đóng gói API docs | Maven Javadoc Plugin hoặc Gradle `withJavadocJar()` | `*-javadoc.jar` |
| Đưa artifact phụ vào publication | Maven attach/lifecycle hoặc Gradle component/publication | Publication có đủ classifier |
| Ký payload | Maven GPG Plugin hoặc Gradle Signing Plugin | File `.asc` cho POM và từng artifact |
| Tạo checksum | Central Publishing Maven Plugin hoặc công cụ checksum tương ứng | `.md5`, `.sha1` và tùy chọn `.sha256`, `.sha512` |
| Tạo bundle và upload | Central Publishing Maven Plugin hoặc quy trình upload Portal tương thích | Deployment trên Central Publisher Portal |
| Kiểm tra yêu cầu Central | Portal validation và kiểm tra nội bộ | Kết quả validation, lỗi cần sửa |

Điểm cần nhớ:

- **Build tool tạo file.**
- **Publication đưa file vào tập artifact sẽ phát hành.**
- **Signing tool ký các file đã được chọn.**
- **Publishing tool đóng gói và gửi những file đã có.**
- **Portal validation kiểm tra bundle theo yêu cầu công bố.**

Không thể yêu cầu upload plugin tạo source code hoặc tài liệu API nếu build chưa cung cấp đầu vào. Cũng không thể coi checksum do publishing plugin tạo ra là chữ ký của publisher.

## 3. Plugin upload thực sự làm gì?

Với Maven, tọa độ plugin là `org.sonatype.central:central-publishing-maven-plugin`. Plugin tích hợp quá trình tạo bundle và upload lên Central Publisher Portal. Theo tài liệu Sonatype:

- Plugin tạo checksum cho các file thuộc bundle.
- Mặc định, cấu hình checksum tạo MD5, SHA-1, SHA-256 và SHA-512.
- Plugin không tự tạo sources JAR, Javadoc JAR hoặc chữ ký GPG/PGP.
- Plugin không tự bảo đảm mọi metadata bắt buộc trong POM đã có đủ.
- `autoPublish` mặc định là `false`; upload và publish là hai trạng thái/quyết định riêng.

Do đó, nếu cấu hình:

```xml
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
```

thì bạn mới cấu hình cơ chế đóng gói và gửi deployment. Bạn vẫn phải cấu hình riêng việc tạo sources, Javadoc và ký artifact trước khi upload.

### 3.1. Checksum không phải chữ ký

Checksum giúp phát hiện nội dung file thay đổi so với digest đã ghi nhận. Chữ ký OpenPGP xác nhận file được ký bằng private key tương ứng với public key. Hai cơ chế phục vụ mục đích khác nhau:

| File | Mục đích | Có thay thế chữ ký không? |
| --- | --- | --- |
| `.md5`, `.sha1`, `.sha256`, `.sha512` | Kiểm tra digest của file | Không |
| `.asc` | Chữ ký OpenPGP detached | Không |

Sonatype yêu cầu checksum `.md5` và `.sha1` cho mỗi file được publish; `.sha256` và `.sha512` được hỗ trợ. Mỗi payload được publish cần chữ ký `.asc`. File `.asc` không cần checksum; file checksum không cần chữ ký `.asc`.

Một pipeline có đủ checksum nhưng không có `.asc` vẫn thiếu chữ ký. Ngược lại, có `.asc` nhưng thiếu checksum bắt buộc vẫn có thể không đạt validation.

## 4. Những sai lầm thường gặp và hậu quả

### 4.1. Chỉ thêm publishing plugin rồi chạy deploy

**Sai lầm:** POM có `central-publishing-maven-plugin`, nên nhóm cho rằng `mvn deploy` tự sinh mọi prerequisite.

**Hậu quả:** Bundle chỉ có POM và JAR chính, thiếu source JAR, Javadoc JAR hoặc chữ ký.

**Cách sửa:** Thêm Source Plugin, Javadoc Plugin và GPG Plugin vào lifecycle; kiểm tra output trước khi upload.

### 4.2. Nhầm checksum do plugin tạo với chữ ký GPG

**Sai lầm:** Thấy `.sha1` và `.sha256` xuất hiện nên cho rằng artifact đã được ký.

**Hậu quả:** Thiếu file `.asc` hoặc file chữ ký không xác minh được.

**Cách sửa:** Kiểm tra độc lập từng cặp payload và signature bằng GPG; xác minh fingerprint của public key.

### 4.3. Tạo Javadoc site nhưng không tạo Javadoc JAR

**Sai lầm:** `mvn site` chạy thành công và có trang API HTML nên nghĩ đã đáp ứng yêu cầu Javadoc.

**Hậu quả:** Không có file `*-javadoc.jar` trong publication.

**Cách sửa:** Cấu hình goal `javadoc:jar` trong `<build><plugins>` để tạo và attach JAR classifier `javadoc`. Plugin nằm trong `<reporting>` chỉ phục vụ site/report, không tự thay thế artifact Javadoc được publish.

### 4.4. Có source code trong repository nên nghĩ sources JAR tự xuất hiện

**Sai lầm:** Mã nguồn đã nằm trong `src/main/java`, vì vậy nhóm cho rằng JAR chính hoặc publishing plugin sẽ tự mang source code theo.

**Hậu quả:** Không có `*-sources.jar`, hoặc chỉ có test sources với classifier sai.

**Cách sửa:** Cấu hình `maven-source-plugin:jar-no-fork` hoặc `withSourcesJar()` trong Gradle. Xác minh classifier chính xác là `sources`.

### 4.5. Ký JAR chính nhưng quên POM và artifact phụ

**Sai lầm:** Chạy GPG thủ công trên file JAR chính rồi cho rằng release đã được ký đầy đủ.

**Hậu quả:** POM, sources hoặc Javadoc không có `.asc`.

**Cách sửa:** Ký toàn bộ Maven project artifact và attached artifacts; với Gradle, ký publication thay vì chỉ ký task `jar`.

### 4.6. Ký trước khi tạo sources/Javadoc

**Sai lầm:** Gắn signing vào phase quá sớm, sau đó mới tạo hoặc attach source/Javadoc.

**Hậu quả:** File được tạo sau bước ký không có chữ ký.

**Cách sửa:** Tạo và attach sources/Javadoc ở phase `package`, ký ở phase `verify`, sau đó mới deploy.

### 4.7. Cấu hình đúng nhưng profile release không được bật

**Sai lầm:** Plugin chỉ được khai báo trong profile `release`, nhưng CI chạy `mvn deploy` mà không bật profile.

**Hậu quả:** Local build có đủ file nhưng CI release bundle lại thiếu.

**Cách sửa:** Ghi rõ profile trong release command, kiểm tra effective POM và log của đúng workflow run.

### 4.8. Cho rằng Gradle Maven Publish tự sinh đủ artifact

**Sai lầm:** Đã áp dụng `maven-publish`, nên nhóm nghĩ source, Javadoc và chữ ký tự có.

**Hậu quả:** Publication chỉ có artifact chính hoặc không có signature.

**Cách sửa:** Bật `withSourcesJar()` và `withJavadocJar()`, rồi dùng Signing Plugin ký `MavenPublication`. Việc upload lên Central Portal vẫn là bước riêng, cần một quy trình uploader tương thích.

### 4.9. Chỉ kiểm tra target/ hoặc build/libs/

**Sai lầm:** File đã tồn tại trong thư mục build nên cho rằng file chắc chắn có trong bundle.

**Hậu quả:** File bị bỏ qua do không attach, bị exclude hoặc staging directory cũ được upload.

**Cách sửa:** Kiểm tra cả ba tầng: build output, publication/staging và file list trong bundle cuối.

### 4.10. Dùng packaging=pom để bỏ qua mọi yêu cầu

**Sai lầm:** Vì một module là parent POM hoặc BOM, nhóm nghĩ mọi file trong deployment đều được miễn ký.

**Hậu quả:** POM được publish nhưng thiếu chữ ký hoặc checksum.

**Cách sửa:** Packaging `pom` được miễn source/Javadoc JAR tương ứng vì không có JAR chính; POM vẫn là file được publish và vẫn phải có checksum cùng chữ ký.

## 5. Thứ tự đúng trong Maven lifecycle

Một luồng Maven dễ kiểm soát:

```mermaid
flowchart TD
    A["compile: tạo class"] --> B["package: tạo JAR chính"]
    B --> C["package: tạo và attach sources.jar"]
    C --> D["package: tạo và attach javadoc.jar"]
    D --> E["verify: ký POM và mọi artifact đã attach"]
    E --> F["Central Publishing: tạo checksum và bundle"]
    F --> G["Upload Central Publisher Portal"]
    G --> H["Portal validation"]
    H --> I["Publish sau khi đạt điều kiện"]
```

Thứ tự này giải quyết hai vấn đề:

- Sources và Javadoc phải được tạo và attach trước khi signing chạy.
- Publishing plugin nhận được tập artifact đã hoàn thiện, kèm chữ ký, để tạo checksum và bundle.

Với lifecycle Maven tiêu chuẩn, `mvn deploy` đi qua các phase trước đó. Nếu dùng `deploy:deploy-file` hoặc tự upload file bằng script, không giả định các execution trong lifecycle project sẽ tự chạy. Bạn phải tạo, ký và đưa đủ file vào bundle bằng cách tường minh.

## 6. Cấu hình Maven đúng trách nhiệm

Ví dụ sau đặt các plugin tạo nguồn, tài liệu và chữ ký trong `<build><plugins>`. Các phiên bản được pin để build có thể tái lập:

```xml
<build>
    <plugins>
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

        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-gpg-plugin</artifactId>
            <version>3.2.8</version>
            <executions>
                <execution>
                    <id>sign-artifacts</id>
                    <phase>verify</phase>
                    <goals>
                        <goal>sign</goal>
                    </goals>
                    <configuration>
                        <bestPractices>true</bestPractices>
                    </configuration>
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
```

Với cấu hình này, release command thông thường là:

```bash
mvn --batch-mode clean deploy
```

Maven đi qua `package` để tạo JAR chính, sources và Javadoc; đi qua `verify` để ký; sau đó mới tới bước deploy được Central Publishing extension xử lý. `mvn clean verify` chỉ build và ký, chưa upload.

Trong CI, nạp private key vào keyring và cấp passphrase qua secret store. Maven GPG Plugin hỗ trợ biến môi trường `MAVEN_GPG_PASSPHRASE` hoặc `gpg-agent`; không ghi passphrase vào POM, log hay command line.

### 6.1. POM metadata cũng không tự hoàn thiện

Central Publishing Maven Plugin không tự bổ sung mọi metadata bắt buộc. POM vẫn cần có các thông tin như:

- `groupId`, `artifactId`, `version` hợp lệ.
- `name`, `description`, `url`.
- Ít nhất một license.
- Thông tin developer.
- SCM connection và URL.

Ví dụ:

```xml
<name>Report Core</name>
<description>Core reporting library for JVM applications.</description>
<url>https://example.org/report-core</url>
<licenses>
    <license>
        <name>Apache License, Version 2.0</name>
        <url>https://www.apache.org/licenses/LICENSE-2.0.txt</url>
    </license>
</licenses>
<developers>
    <developer>
        <name>Example Engineering</name>
        <email>dev-team@example.org</email>
    </developer>
</developers>
<scm>
    <connection>scm:git:https://example.org/scm/report-core.git</connection>
    <developerConnection>scm:git:ssh://git@example.org/report-core.git</developerConnection>
    <url>https://example.org/scm/report-core</url>
</scm>
```

Đây là metadata minh họa; thay bằng thông tin thật của dự án. Plugin upload không thể tự xác định license hoặc SCM đúng nếu nhóm chưa khai báo.

## 7. Cấu hình Gradle đúng trách nhiệm

Với Java Library Plugin, `withSourcesJar()` và `withJavadocJar()` tạo documentation variants cho component Java. Maven Publish Plugin đưa các variant này vào publication khi dùng `from(components["java"])`. Signing Plugin ký publication, gồm POM và các artifact.

Ví dụ Kotlin DSL:

```kotlin
plugins {
    `java-library`
    `maven-publish`
    signing
}

group = "com.example.platform"
version = "1.4.0"

java {
    withSourcesJar()
    withJavadocJar()
}

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
        }
    }
}

signing {
    sign(publishing.publications["mavenJava"])
}
```

Để dùng trong CI, cấu hình signatory và nạp private key/passphrase từ secret store. Không commit key hoặc passphrase vào `gradle.properties`.

`maven-publish` tạo Maven publication và publish tới Maven-compatible repository. Đoạn cấu hình trên không tự upload lên Central Publisher Portal. Cần thêm bước tạo bundle và uploader/Portal integration tương ứng sau khi publication đã có đủ artifact và chữ ký.

### 7.1. Một số lệnh kiểm tra Gradle

```bash
./gradlew tasks --all
./gradlew assemble
./gradlew signMavenJavaPublication
./gradlew publishToMavenLocal
```

Kiểm tra task `sourcesJar`, `javadocJar`, `signMavenJavaPublication` và file trong `build/libs/`. `publishToMavenLocal` giúp kiểm tra publication cục bộ; nó không chứng minh bundle Central Portal đã được upload hoặc validation.

## 8. Kiểm tra kết quả thay vì tin vào trạng thái build xanh

Trước khi upload, lập file list mong đợi theo GAV. Ví dụ với `report-core:1.4.0`:

```text
report-core-1.4.0.pom
report-core-1.4.0.pom.asc
report-core-1.4.0.jar
report-core-1.4.0.jar.asc
report-core-1.4.0-sources.jar
report-core-1.4.0-sources.jar.asc
report-core-1.4.0-javadoc.jar
report-core-1.4.0-javadoc.jar.asc
```

Kiểm tra checksum `.md5` và `.sha1` cho từng payload. Nếu dùng Central Publishing Maven Plugin mặc định, plugin tạo checksum cho file trong bundle; nếu cấu hình `checksums=none`, phải có công cụ khác tạo checksum hợp lệ trước upload.

Xác minh chữ ký:

```bash
gpg --verify report-core-1.4.0.pom.asc report-core-1.4.0.pom
gpg --verify report-core-1.4.0.jar.asc report-core-1.4.0.jar
gpg --verify report-core-1.4.0-sources.jar.asc report-core-1.4.0-sources.jar
gpg --verify report-core-1.4.0-javadoc.jar.asc report-core-1.4.0-javadoc.jar
```

Kiểm tra bundle staging/ZIP sau khi publishing plugin tạo ra. Một file tồn tại trong `target/` hoặc `build/libs/` chưa chắc đã được attach vào publication hoặc đưa vào bundle cuối.

### 8.1. Kiểm tra nội dung sources và Javadoc

Không chỉ kiểm tra file có tồn tại:

```bash
jar tf target/report-core-1.4.0-sources.jar
jar tf target/report-core-1.4.0-javadoc.jar
```

Sources JAR phải chứa source chính của component. Javadoc JAR cần chứa tài liệu API và resource tương ứng. JAR rỗng hoặc chứa nhầm test source không phải là cách sửa lỗi đúng.

## 9. Ngoại lệ cần hiểu rõ

### 9.1. Module chỉ có packaging `pom`

Sonatype yêu cầu sources và Javadoc JAR đối với project có packaging khác `pom`. Parent POM hoặc BOM chỉ phát hành POM không cần source/Javadoc JAR tương ứng. Tuy nhiên, POM vẫn cần checksum và chữ ký `.asc`.

### 9.2. Không thể cung cấp source hoặc documentation

Nếu dự án thực sự không thể phân phối source hoặc tài liệu, Sonatype cho phép placeholder JAR để vượt qua validation. Nên có `README.md` bên trong JAR giải thích lý do và chỉ dẫn nơi consumer có thể tìm thêm thông tin. Đây là ngoại lệ có chủ đích, không phải cách thay thế việc cấu hình plugin đúng.

### 9.3. Plugin tạo thêm file ngoài yêu cầu

Không phải mọi file build tạo ra đều cần publish. Hãy xem xét classifier thừa, archive trùng nội dung và checksum của `.asc` nếu Gradle configuration tạo thêm file không cần thiết. Giữ các file Central yêu cầu và loại bỏ output thừa có chủ đích; không xóa sources, Javadoc, POM signature hoặc checksum bắt buộc chỉ để giảm file count.

## 10. Quy trình phòng tránh sai lầm

1. Đọc publishing requirements của Central cho loại packaging đang phát hành.
2. Xác định danh sách payload và classifier theo từng GAV.
3. Cấu hình plugin tạo sources và Javadoc.
4. Đảm bảo artifact phụ được attach vào publication.
5. Ký POM và mọi artifact đã attach.
6. Để publishing plugin tạo checksum, đóng bundle và upload.
7. Kiểm tra POM metadata, file list và signature trước khi upload.
8. Đọc validation result; chỉ publish khi deployment đạt trạng thái yêu cầu.
9. Lưu release manifest, checksum, fingerprint và deployment ID.

Nếu validation báo thiếu file, xác định lỗi thuộc bước tạo, attach, ký hay bundle. Đừng chỉ thêm lại publishing plugin hoặc retry upload cùng bundle cũ.

## 11. Bài tập tự kiểm tra

1. `central-publishing-maven-plugin` tạo những đầu ra nào và không tạo những gì?
2. Vì sao checksum `.sha1` không thay thế chữ ký `.asc`?
3. Vì sao `mvn site` không chứng minh đã có `*-javadoc.jar`?
4. Goal `jar-no-fork` của Maven Source Plugin dùng để làm gì?
5. Vì sao signing nên chạy sau khi sources/Javadoc đã được attach?
6. Gradle cần bật những tính năng nào để tạo source và Javadoc JAR?
7. Vì sao nên ký `MavenPublication` thay vì chỉ ký task JAR?
8. `maven-publish` có tự upload publication lên Central Publisher Portal không?
9. Module packaging `pom` được miễn những artifact nào và vẫn cần gì?
10. Nếu file có trong `target/` nhưng thiếu trong bundle, cần kiểm tra gì?
11. Vì sao POM metadata vẫn cần được kiểm tra dù Central Publishing Plugin đã upload thành công?
12. Sau khi release đã publish, có thể sửa bundle cũ để thêm sources không?

**Gợi ý trả lời:** (1) Plugin tạo checksum, bundle và upload; không tự sinh sources, Javadoc, GPG signatures hoặc hoàn thiện POM metadata. (2) Checksum xác nhận digest; `.asc` là chữ ký OpenPGP. (3) Site report không nhất thiết tạo và attach classifier Javadoc vào publication. (4) Tạo và attach main source JAR mà không fork lifecycle. (5) Để chữ ký bao phủ POM, JAR chính và mọi artifact phụ. (6) `withSourcesJar()` và `withJavadocJar()`. (7) Signing Plugin ký các artifact và metadata của publication. (8) Không; Central Portal upload là bước tích hợp riêng. (9) Không cần source/Javadoc JAR tương ứng; POM vẫn cần checksum và chữ ký. (10) Attachment, publication, exclusion và staging bundle. (11) Plugin không enforce mọi metadata bắt buộc. (12) Không; release Central bất biến, cần phát hành version mới.

## 12. Tài liệu tham khảo chính thức

- [Sonatype Central — Publishing by Using the Maven Plugin](https://central.sonatype.org/publish/publish-portal-maven/): phạm vi của Central Publishing Maven Plugin, checksum và các prerequisite còn lại.
- [Sonatype Central — Publishing Requirements](https://central.sonatype.org/publish/requirements/): sources, Javadoc, checksum, chữ ký và POM metadata.
- [Apache Maven Source Plugin](https://maven.apache.org/plugins/maven-source-plugin/): tạo source JAR và các goal `jar`/`jar-no-fork`.
- [Apache Maven Javadoc Plugin](https://maven.apache.org/plugins/maven-javadoc-plugin/): tạo Javadoc JAR.
- [Apache Maven GPG Plugin](https://maven.apache.org/plugins/maven-gpg-plugin/): ký project artifact, POM và attached artifacts.
- [Gradle — Java Plugin](https://docs.gradle.org/current/userguide/java_plugin.html): `withSourcesJar()` và `withJavadocJar()`.
- [Gradle — Maven Publish Plugin](https://docs.gradle.org/current/userguide/publishing_maven.html): tạo và publish Maven publication.
- [Gradle — Signing Plugin](https://docs.gradle.org/current/userguide/signing_plugin.html): ký artifact và metadata của publication.

Đừng đồng nhất upload với build. Publishing plugin chỉ có thể đóng gói và gửi những file mà build đã tạo, publication đã tập hợp và signing đã ký. Kiểm tra trách nhiệm và file list ở từng bước sẽ ngăn lỗi thiếu sources, Javadoc hoặc chữ ký ngay trước khi release.
