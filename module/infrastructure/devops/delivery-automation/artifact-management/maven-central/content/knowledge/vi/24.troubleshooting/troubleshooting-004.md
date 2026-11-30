# Sửa thiếu sources, Javadoc hoặc chữ ký theo loại thành phần

## 1. Vì sao bundle phát hành thiếu file?

Một release Maven Central không chỉ có JAR chính. Với project có packaging khác `pom`, publisher phải cung cấp source JAR và Javadoc JAR tương ứng. Mọi file được publish cũng cần chữ ký OpenPGP dạng `.asc`. Nếu build chỉ tạo JAR chính, chỉ ký một file, hoặc plugin không đưa artifact phụ vào publication, Central Publisher Portal có thể từ chối deployment trong bước validation.

Lỗi thường xuất hiện ở một trong bốn giai đoạn:

1. **Tạo artifact:** plugin sources/Javadoc không chạy, bị skip hoặc không tìm thấy source root.
2. **Gắn vào publication:** file đã tạo trong thư mục build nhưng không được attach vào Maven project hoặc Gradle publication.
3. **Ký artifact:** signing goal không chạy, khóa không được nạp hoặc chỉ ký JAR chính.
4. **Đóng gói và upload:** staging bundle thiếu file, classifier sai, plugin loại artifact hoặc pipeline upload nhầm thư mục.

Trong module **DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL**, bài học này hướng dẫn chẩn đoán theo loại thành phần để xác định file nào thiếu và lỗi xảy ra ở bước nào. Mục tiêu là sửa đúng cấu hình tạo/attach/ký artifact, sau đó kiểm tra lại bundle trước khi gửi lên Portal.

Sau bài học, bạn có thể:

- Đọc danh sách file bắt buộc theo GAV và classifier.
- Phân biệt file không được tạo với file đã tạo nhưng chưa attach hoặc chưa upload.
- Cấu hình Maven Source Plugin, Javadoc Plugin và GPG Plugin.
- Cấu hình Gradle Java, Maven Publish và Signing Plugin.
- Xác minh chữ ký `.asc`, checksum và nội dung JAR.
- Chẩn đoán lỗi theo module, packaging, profile, lifecycle và publication.
- Kiểm tra bundle cuối cùng trước khi upload lại.

## 2. Xác định file nào phải có

Giả sử project phát hành:

```text
groupId:    com.example.platform
artifactId: report-core
version:    1.4.0
packaging:  jar
```

Với packaging `jar`, các file chính cần có:

| Thành phần | Tên file |
| --- | --- |
| POM | `report-core-1.4.0.pom` |
| JAR chính | `report-core-1.4.0.jar` |
| Sources | `report-core-1.4.0-sources.jar` |
| Javadoc | `report-core-1.4.0-javadoc.jar` |

Mỗi file payload cần chữ ký tương ứng:

```text
report-core-1.4.0.pom.asc
report-core-1.4.0.jar.asc
report-core-1.4.0-sources.jar.asc
report-core-1.4.0-javadoc.jar.asc
```

Mỗi file được publish cần checksum hợp lệ. Theo yêu cầu hiện hành của Sonatype, `.md5` và `.sha1` là bắt buộc; `.sha256` và `.sha512` được hỗ trợ nhưng không bắt buộc. Các file `.asc` không cần checksum; file checksum cũng không cần file chữ ký `.asc`.

Ví dụ cấu trúc thư mục Maven Repository Layout:

```text
com/example/platform/report-core/1.4.0/
├── report-core-1.4.0.pom
├── report-core-1.4.0.pom.asc
├── report-core-1.4.0.pom.md5
├── report-core-1.4.0.pom.sha1
├── report-core-1.4.0.jar
├── report-core-1.4.0.jar.asc
├── report-core-1.4.0.jar.md5
├── report-core-1.4.0.jar.sha1
├── report-core-1.4.0-sources.jar
├── report-core-1.4.0-sources.jar.asc
├── report-core-1.4.0-sources.jar.md5
├── report-core-1.4.0-sources.jar.sha1
├── report-core-1.4.0-javadoc.jar
├── report-core-1.4.0-javadoc.jar.asc
├── report-core-1.4.0-javadoc.jar.md5
└── report-core-1.4.0-javadoc.jar.sha1
```

Tên file phải khớp chính xác GAV và classifier. Ví dụ `report-core-1.4.0-test-sources.jar` là test sources, không thay thế cho `report-core-1.4.0-sources.jar`.

### 2.1. Ngoại lệ cho POM-only component
Nếu dự án thực sự không thể phân phối source code hoặc tài liệu, Sonatype cho phép dùng placeholder JAR để vượt qua validation. Hãy đặt `README.md` trong JAR, giải thích vì sao nội dung không được cung cấp và chỉ dẫn consumer tới nơi có thông tin thay thế. Chỉ dùng cách này khi có lý do rõ ràng; không tạo JAR rỗng để che lỗi plugin hoặc source root.

Sonatype yêu cầu sources và Javadoc JAR cho project có packaging khác `pom`. Parent POM hoặc BOM chỉ phát hành POM không có JAR chính để tạo sources/Javadoc tương ứng. Tuy nhiên, POM vẫn là file được publish và vẫn phải có chữ ký cùng checksum theo yêu cầu.

Nếu một module có packaging `pom` nhưng thực tế phát hành thêm JAR classifier hoặc artifact riêng, hãy đánh giá các file payload đó theo yêu cầu tương ứng; không suy luận rằng mọi file trong một POM-only deployment đều được miễn ký.

### 2.2. Ma trận nhanh để định vị lỗi

| File bị thiếu | Nơi kiểm tra đầu tiên | Lỗi thường gặp |
| --- | --- | --- |
| `*-sources.jar` | Source Plugin hoặc `withSourcesJar()` | Plugin không chạy, `skipSource`, source root không được khai báo |
| `*-javadoc.jar` | Javadoc Plugin hoặc `withJavadocJar()` | Plugin chỉ nằm trong `reporting`, Javadoc task không chạy hoặc bị lỗi |
| `*.pom.asc` | GPG/Signing Plugin và POM publication | Chưa ký POM hoặc signing chỉ áp dụng cho JAR |
| `*.jar.asc` | Signing goal/publication | Khóa không có, signing profile không active |
| `*-sources.jar.asc` | Thứ tự tạo/attach và ký | Sources được tạo sau bước ký hoặc chưa attach |
| `*-javadoc.jar.asc` | Thứ tự tạo/attach và ký | Javadoc được tạo sau bước ký hoặc chưa attach |
| `.md5` / `.sha1` | Bundle/staging và publisher plugin | Checksum không được tạo hoặc upload thiếu sidecar |

## 3. Bước đầu tiên: kiểm tra bundle, không đoán từ cấu hình

Trước khi thay POM hoặc build script, hãy xác định file có mặt ở đâu:

1. Thư mục output của module (`target/` với Maven hoặc `build/libs/` với Gradle).
2. Danh sách artifact đã attach hoặc publication đã tạo.
3. Thư mục staging/bundle mà publishing plugin chuẩn bị.
4. Danh sách file trong deployment Portal.

Nếu file không tồn tại ở output, điều tra bước tạo artifact. Nếu file có trong output nhưng không có trong staging, điều tra attach/publication hoặc exclude rule. Nếu file có trong staging nhưng không có trên Portal, kiểm tra upload bundle, cấu trúc ZIP và file list. Nếu file có trên Portal nhưng thiếu `.asc`, điều tra signing và bundle assembly.

Không chỉ kiểm tra tên file. Mở JAR để xác nhận nội dung:

```bash
jar tf target/report-core-1.4.0-sources.jar
jar tf target/report-core-1.4.0-javadoc.jar
```

Với Javadoc JAR, thường cần thấy các trang HTML và resource tài liệu. Với sources JAR, cần thấy source file và resource liên quan, không phải chỉ một JAR rỗng hoặc chứa nhầm test source.

## 4. Sửa thiếu sources bằng Maven

### 4.1. Gắn Maven Source Plugin vào lifecycle

Maven Source Plugin tạo JAR từ source files của project. Goal `jar-no-fork` phù hợp để gắn vào lifecycle; classifier mặc định là `sources`. Ví dụ sau đặt plugin trong profile phát hành:

```xml
<profile>
    <id>release-artifacts</id>
    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-source-plugin</artifactId>
                <version>3.4.0</version>
                <executions>
                    <execution>
                        <id>attach-sources</id>
                        <goals>
                            <goal>jar-no-fork</goal>
                        </goals>
                    </execution>
                </executions>
            </plugin>
        </plugins>
    </build>
</profile>
```

Goal `jar-no-fork` mặc định gắn vào phase `package`. Khi chạy lifecycle tới `verify` hoặc `deploy`, Maven sẽ đi qua `package`, tạo và attach sources JAR trước bước ký ở `verify`.

Chạy:

```bash
mvn -Prelease-artifacts clean verify
```

### 4.2. Kiểm tra plugin có thực sự attach file

Các nguyên nhân phổ biến khiến sources không xuất hiện:

- Profile chứa Source Plugin không được bật trong lệnh release.
- `maven.source.skip=true` hoặc cấu hình `<skipSource>true</skipSource>`.
- `<attach>false</attach>` khiến file có thể được tạo nhưng không gắn vào project artifact set.
- Classifier bị đổi khỏi `sources`.
- Source files nằm ngoài source root mà Maven Source Plugin biết.
- Module chỉ có Kotlin/Scala/generated sources nhưng source root chưa được cấu hình cho plugin.
- Pipeline chạy một goal deploy file riêng lẻ thay vì lifecycle của project.

Kiểm tra effective POM và log:

```bash
mvn -Prelease-artifacts help:effective-pom
mvn -Prelease-artifacts -DskipTests package
```

Trong effective POM, xác nhận plugin có trong profile đang active, goal `jar-no-fork` được khai báo và không có property skip. Trong output, tìm dòng thực thi `maven-source-plugin` và file `*-sources.jar`.

### 4.3. Kiểm tra source root và ngôn ngữ

Source Plugin mặc định lấy source từ các thư mục Maven project đã cấu hình. Với project Java chuẩn, source chính thường ở `src/main/java`. Với Kotlin, Scala hoặc generated source, bảo đảm build plugin đăng ký source root trước khi Source Plugin chạy hoặc cấu hình các thư mục cần đưa vào archive.

Không dùng `source:test-jar` để thay thế sources của thư viện chính. `test-jar` tạo test source artifact với classifier riêng; Central cần source JAR tương ứng với main artifact.

### 4.4. Multi-module Maven

Trong reactor nhiều module, mỗi module phát hành JAR cần source JAR tương ứng. Nếu chỉ chạy plugin ở aggregator POM mà không có execution áp dụng cho module con, một số module có thể không được attach sources như mong muốn.

Kiểm tra từng module có packaging `jar`, active profile và execution của plugin. Chỉ dùng goal aggregate khi mục tiêu là tạo một artifact tổng hợp có chủ đích; không nhầm aggregate sources với source JAR riêng của từng GAV.

## 5. Sửa thiếu Javadoc bằng Maven

### 5.1. Dùng Javadoc Plugin để tạo và attach JAR

`maven-javadoc-plugin` có goal `javadoc:jar`, tạo tài liệu từ main Java code và đóng gói thành JAR classifier mặc định `javadoc`. Goal này mặc định gắn vào phase `package`.

Ví dụ:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-javadoc-plugin</artifactId>
    <version>3.12.0</version>
    <executions>
        <execution>
            <id>attach-javadocs</id>
            <goals>
                <goal>jar</goal>
            </goals>
        </execution>
    </executions>
</plugin>
```

Đặt plugin trong `<build><plugins>`. Cấu hình plugin chỉ trong `<reporting>` có thể tạo site report khi chạy `mvn site`, nhưng không tự động attach `*-javadoc.jar` vào publication của project.

### 5.2. Xử lý Javadoc generation failure

Nếu Javadoc JAR không được tạo, kiểm tra log của goal `javadoc:jar`:

- JDK/Javadoc tool không tương thích với source level hoặc API đang dùng.
- Source code có lỗi Javadoc hoặc doclint.
- Classpath compile thiếu dependency hoặc module path không đúng.
- Package/module không được export hoặc source root không được plugin nhận diện.
- Profile release không bật plugin.
- Plugin bị cấu hình skip hoặc classifier/output directory bị thay đổi.

Có thể gọi goal riêng để cô lập lỗi:

```bash
mvn -Prelease-artifacts javadoc:jar
```

Nếu lệnh này thất bại, sửa lỗi Javadoc trước khi chạy lại toàn bộ release. Không đặt `failOnError=false` chỉ để pipeline tiếp tục khi Javadoc không được tạo; cách đó có thể che mất file bị thiếu hoặc tài liệu không hoàn chỉnh.

### 5.3. Phân biệt Javadoc JAR với site report

Hai đầu ra này khác nhau:

| Đầu ra | Mục đích | Có đáp ứng Javadoc JAR cho Central? |
| --- | --- | --- |
| `target/reports/apidocs/` hoặc site HTML | Xem tài liệu trong build/site | Chưa, nếu chưa đóng gói và attach JAR |
| `*-javadoc.jar` | Phân phối tài liệu cùng artifact | Có |
| `*-test-javadoc.jar` | Tài liệu API của test source | Không thay cho main Javadoc JAR |
| Aggregate Javadoc JAR | Tài liệu tổng hợp nhiều module | Chỉ phù hợp nếu đó là artifact phát hành được khai báo rõ ràng |

Với multi-module Maven, kiểm tra mỗi module phát hành JAR có `javadoc:jar` riêng. Goal `javadoc:aggregate-jar` phục vụ tài liệu tổng hợp; nó không tự thay thế Javadoc JAR của từng module.

## 6. Sửa thiếu chữ ký bằng Maven GPG Plugin

### 6.1. Ký project artifact, POM và các artifact đã attach

Maven GPG Plugin goal `gpg:sign` ký project artifact, POM và các attached artifacts. Gắn goal vào phase `verify` để ký sau khi sources và Javadoc được tạo ở phase `package`:

```xml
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
```

Đặt GPG Plugin trong cùng profile phát hành hoặc trong cấu hình build luôn được bật. Nếu plugin chỉ nằm trong profile nhưng lệnh release không kích hoạt profile, bundle sẽ thiếu chữ ký.

### 6.2. Cung cấp private key và passphrase

GPG cần private key tương ứng với publisher. Trên máy phát triển, có thể dùng `gpg-agent`. Trong CI batch, Maven GPG Plugin khuyến nghị truyền passphrase qua biến môi trường `MAVEN_GPG_PASSPHRASE` hoặc dùng agent đã chuẩn bị phù hợp.

Không ghi passphrase vào POM, không truyền bằng `-Dgpg.passphrase=...` và không commit private key vào source repository. Với plugin từ 3.2.0, bật `bestPractices=true` để plugin từ chối cách xử lý secret không an toàn.

Kiểm tra keyring:

```bash
gpg --list-secret-keys --keyid-format LONG
gpg --list-keys --keyid-format LONG
```

Đối chiếu fingerprint của public key với fingerprint publisher đã công bố. Chỉ có private key trong runner chưa đủ; cần bảo đảm đó là đúng khóa ký đã đăng ký/công bố cho artifact.

### 6.3. Vì sao chỉ JAR chính có chữ ký?

Các nguyên nhân thường gặp:

- Sources/Javadoc được tạo sau phase ký.
- Sources/Javadoc được tạo nhưng không attach vào Maven project.
- GPG Plugin ký riêng file JAR bằng một lệnh thủ công, không ký publication.
- Lệnh `deploy:deploy-file` được dùng thay lifecycle nên các plugin attach/sign không chạy.
- Profile ký không active hoặc plugin bị skip.
- Build nhiều module nhưng GPG Plugin không áp dụng ở module phát hành.

Với lifecycle bình thường, `mvn deploy` chạy qua `verify`, do đó GPG Plugin bound ở `verify` sẽ chạy trước deploy. Nếu dùng lệnh deploy file riêng, phải tạo và ký từng file một cách tường minh hoặc chuyển về lifecycle project có plugin đã cấu hình.

### 6.4. Xác minh chữ ký

Sau khi có file chữ ký, xác minh từng payload:

```bash
gpg --verify report-core-1.4.0.pom.asc report-core-1.4.0.pom
gpg --verify report-core-1.4.0.jar.asc report-core-1.4.0.jar
gpg --verify report-core-1.4.0-sources.jar.asc report-core-1.4.0-sources.jar
gpg --verify report-core-1.4.0-javadoc.jar.asc report-core-1.4.0-javadoc.jar
```

Lệnh xác minh phải kiểm tra đúng cặp signature và file dữ liệu. Một file `.asc` có tồn tại chưa chứng minh chữ ký hợp lệ hoặc được tạo bởi khóa publisher đúng.

## 7. Sửa thiếu sources, Javadoc hoặc chữ ký bằng Gradle

### 7.1. Tạo source và Javadoc JAR

Với Java Library Plugin, bật hai variant documentation bằng `withSourcesJar()` và `withJavadocJar()`. Khi Maven Publish Plugin publish `components["java"]`, các artifact classifier này được đưa vào publication:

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
            artifactId = "report-core"
        }
    }
}
```

Gradle tạo các task `sourcesJar` và `javadocJar`. Nếu task không xuất hiện trong `./gradlew tasks --all`, kiểm tra plugin Java/JVM đã được áp dụng và `java` component có tồn tại.

### 7.2. Ký toàn bộ publication

Signing Plugin cần ký publication, không chỉ task JAR:

```kotlin
signing {
    val signingKey = providers.gradleProperty("signingKey").orNull
    val signingPassword = providers.gradleProperty("signingPassword").orNull

    useInMemoryPgpKeys(signingKey, signingPassword)
    sign(publishing.publications["mavenJava"])
}
```

Trong CI, cung cấp `ORG_GRADLE_PROJECT_signingKey` và `ORG_GRADLE_PROJECT_signingPassword` từ secret store. Không ghi khóa hoặc passphrase vào `gradle.properties` đã commit. Signing Plugin tạo task ký cho các artifact và metadata của publication, đồng thời nối task publish với task sign.

Nếu project có nhiều publication, hãy ký từng publication được phát hành. Chỉ ký `tasks["jar"]` hoặc một file archive riêng có thể khiến POM và các artifact classifier không có chữ ký.

### 7.3. Kiểm tra publication và task graph

Chạy các task để kiểm tra:

```bash
./gradlew tasks --all
./gradlew assemble
./gradlew publishToMavenLocal
```

Kiểm tra `build/libs/` có:

```text
report-core-1.4.0.jar
report-core-1.4.0-sources.jar
report-core-1.4.0-javadoc.jar
```

Kiểm tra publication trong Maven local hoặc repository file thử nghiệm để xác nhận POM, classifier và `.asc` được tạo. `publishToMavenLocal` là bước kiểm tra publication cục bộ; không suy ra Central Portal đã nhận bundle hoặc đã validation từ kết quả task này.

### 7.4. Chẩn đoán Gradle không publish artifact phụ

| Biểu hiện | Kiểm tra |
| --- | --- |
| Không có `sourcesJar` | `java-library`/Java plugin chưa áp dụng hoặc chưa gọi `withSourcesJar()` |
| Không có `javadocJar` | Chưa gọi `withJavadocJar()`, task Javadoc lỗi hoặc Java component không tồn tại |
| Có file trong `build/libs` nhưng không publish | Publication không dùng `from(components["java"])`, hoặc variant bị `skip()` |
| Chỉ JAR có `.asc` | Signing cấu hình cho task/file riêng thay vì Maven publication |
| POM không có `.asc` | Publication chưa được ký hoặc POM nằm ngoài publication được sign |
| Secret không được nhận | Sai tên Gradle property hoặc CI chưa inject `ORG_GRADLE_PROJECT_...` |

## 8. Central Publishing Maven Plugin không tự tạo mọi thành phần
Plugin có tọa độ `org.sonatype.central:central-publishing-maven-plugin`.

Central Publishing Maven Plugin tạo bundle và checksum cho các file nằm trong bundle theo cấu hình. Plugin không tự sinh tất cả prerequisites của một bundle hợp lệ: publisher vẫn phải cấu hình tạo sources JAR, Javadoc JAR và GPG/PGP signature files. Vì vậy, thêm plugin Central vào POM không tự sửa được lỗi thiếu `sources`, `javadoc` hoặc `.asc`.

Kiểm tra các tùy chọn có thể làm thay đổi file được đưa vào bundle:

- `excludeArtifacts`: loại artifact khỏi bundle theo cấu hình.
- `stagingDirectory` / `outputDirectory`: vị trí bundle được tạo.
- `skipPublishing` / `skipUpload`: bỏ qua bước publish hoặc upload.
- Profile Maven: có thể chứa Source/Javadoc/GPG Plugin nhưng không được active.

Sau khi build, mở bundle ZIP hoặc thư mục staging và kiểm tra file list. Không chỉ xem `target/` hoặc `build/libs/`, vì file tồn tại trong output chưa chắc đã được publisher đưa vào bundle.

## 9. Chẩn đoán theo thông báo validation

| Thông báo hoặc dấu hiệu | Nguyên nhân có thể | Cách sửa |
| --- | --- | --- |
| Thiếu `*-sources.jar` | Source Plugin không chạy hoặc file không attach | Bật profile, bỏ skip, kiểm tra source root và classifier |
| Thiếu `*-javadoc.jar` | Javadoc Plugin chỉ tạo site report hoặc goal lỗi | Đưa `javadoc:jar` vào build lifecycle, sửa lỗi Javadoc |
| Thiếu `*.pom.asc` | POM không được ký | Ký Maven publication/project artifact và POM |
| Thiếu `*-sources.jar.asc` | Sources không có trước bước ký hoặc chưa attach | Tạo ở `package`, ký ở `verify`, kiểm tra attachment |
| Thiếu `*-javadoc.jar.asc` | Javadoc không có trước bước ký hoặc chưa attach | Tạo ở `package`, ký publication sau đó |
| Signature invalid | File thay đổi sau khi ký hoặc ký nhầm payload | Ký lại đúng file cuối, xác minh bằng public key |
| Signature không khớp publisher | Dùng sai key/fingerprint | Nạp đúng private key và xác minh fingerprint |
| Checksum missing/invalid | Sidecar thiếu hoặc được tạo trước khi file thay đổi | Tạo checksum từ đúng file cuối và kiểm tra nội dung hex |
| Bundle thiếu file dù output có đủ | File bị exclude hoặc staging cũ | Kiểm tra bundle output, exclusion và clean staging |
| Một module có đủ, module khác thiếu | Plugin/profile không áp dụng cho toàn reactor | Kiểm tra effective POM và execution của từng module |

## 10. Quy trình sửa lỗi có kiểm soát

Thực hiện theo thứ tự để không che khuất nguyên nhân:

1. Ghi lại deployment ID, module GAV và thông báo validation cụ thể.
2. Tải hoặc mở bundle staging để lập danh sách file thực tế.
3. So sánh với danh sách mong đợi: POM, JAR chính, sources, Javadoc, chữ ký và checksum.
4. Nếu payload thiếu, sửa plugin tạo artifact hoặc source root.
5. Nếu payload có nhưng không được publish, sửa attachment/publication/exclusion.
6. Nếu payload có nhưng thiếu `.asc`, sửa GPG/Signing Plugin và thứ tự task.
7. Nếu `.asc` có nhưng invalid, ký lại sau khi payload đã hoàn tất và xác minh bằng public key.
8. Tạo bundle mới từ staging sạch; không tái sử dụng ZIP cũ sau khi thay artifact.
9. Kiểm tra file list và chữ ký trước khi upload lại.
10. Upload deployment mới và theo dõi validation; không publish cho tới khi deployment đạt trạng thái phù hợp.

Không sửa hoặc thay thế file của release đã publish trên Maven Central. Nếu phát hiện thiếu artifact sau khi release công khai, phát hành version mới theo chính sách versioning của dự án.

## 11. Checklist trước khi upload

Với một module JAR:

- [ ] GAV và version khớp với tag/release.
- [ ] POM đúng tọa độ và có metadata cần thiết.
- [ ] JAR chính mở được và chứa class/resources mong muốn.
- [ ] Sources JAR đúng classifier `sources` và chứa main source.
- [ ] Javadoc JAR đúng classifier `javadoc` và chứa HTML/API docs.
- [ ] POM, JAR, sources và Javadoc đều có `.asc`.
- [ ] Chữ ký xác minh thành công bằng public key/fingerprint mong đợi.
- [ ] Mỗi payload có checksum `.md5` và `.sha1` hợp lệ.
- [ ] Bundle cuối có đủ file, không chứa staging cũ hoặc classifier trùng lặp.
- [ ] Profile release và task graph đúng với lệnh build đã chạy.

Với module packaging `pom`, bỏ qua kiểm tra sources/Javadoc khi không có JAR payload; vẫn kiểm tra POM, chữ ký và checksum.

## 12. Bài tập tự kiểm tra

1. Vì sao `mvn site` có thể tạo Javadoc HTML nhưng deployment vẫn thiếu `*-javadoc.jar`?
2. `maven-source-plugin:jar-no-fork` mặc định gắn vào phase nào và classifier mặc định là gì?
3. Vì sao nên tạo sources/Javadoc trước phase ký?
4. Maven GPG Plugin `gpg:sign` ký những loại thành phần nào?
5. Vì sao `deploy:deploy-file` có thể bỏ qua Source/Javadoc/GPG Plugin đã khai báo trong lifecycle?
6. Gradle cần cấu hình nào để tạo `sourcesJar` và `javadocJar`?
7. Vì sao `sign(publishing.publications["mavenJava"])` bao quát publication tốt hơn ký riêng task `jar`?
8. Central Publishing Maven Plugin có tự sinh sources, Javadoc và chữ ký không?
9. File `.asc` có cần `.md5`/`.sha1` và file checksum có cần `.asc` không?
10. Nếu file có trong `target/` nhưng không có trong bundle Portal, cần kiểm tra lớp nào?
11. Vì sao module packaging `pom` không cần source/Javadoc JAR nhưng vẫn cần chữ ký POM?
12. Nếu release đã publish và phát hiện thiếu sources, nên xử lý thế nào?

**Gợi ý trả lời:** (1) `site` tạo tài liệu báo cáo, không nhất thiết attach Javadoc JAR vào publication. (2) `package`, classifier `sources`. (3) Để GPG Plugin ký được tất cả attached artifacts. (4) Project artifact, POM và attached artifacts. (5) Goal deploy file riêng không chạy lifecycle và các execution plugin của project. (6) `java { withSourcesJar(); withJavadocJar() }`. (7) Nó ký toàn bộ artifact và metadata thuộc publication, gồm POM và classifier. (8) Không; plugin tạo bundle/checksum, còn source, Javadoc và signature do build cần tạo. (9) Không. (10) Attachment, publication, exclude rule và staging bundle. (11) Không có JAR chính để đối chiếu source/Javadoc, nhưng POM vẫn là file được publish. (12) Phát hành version mới; artifact đã publish không được thay thế.

## 13. Tài liệu tham khảo chính thức

- [Sonatype Central — Publishing Requirements](https://central.sonatype.org/publish/requirements/): yêu cầu sources, Javadoc, checksum và GPG/PGP signatures.
- [Sonatype Central — Publishing by Using the Maven Plugin](https://central.sonatype.org/publish/publish-portal-maven/): trách nhiệm của Central Publishing Maven Plugin và các prerequisite của bundle.
- [Apache Maven Source Plugin — Usage](https://maven.apache.org/plugins/maven-source-plugin/usage.html): tạo và attach sources JAR bằng `jar-no-fork`.
- [Apache Maven Source Plugin — jar-no-fork](https://maven.apache.org/plugins/maven-source-plugin/jar-no-fork-mojo.html): classifier, attachment và phase mặc định.
- [Apache Maven Javadoc Plugin — Usage](https://maven.apache.org/plugins/maven-javadoc-plugin/usage.html): tạo Javadoc JAR bằng `javadoc:jar`.
- [Apache Maven Javadoc Plugin — javadoc:jar](https://maven.apache.org/plugins/maven-javadoc-plugin/jar-mojo.html): classifier `javadoc` và phase mặc định.
- [Apache Maven GPG Plugin — Usage](https://maven.apache.org/plugins/maven-gpg-plugin/usage.html): ký project artifact và attached artifacts.
- [Apache Maven GPG Plugin — gpg:sign](https://maven.apache.org/plugins/maven-gpg-plugin/sign-mojo.html): chữ ký cho artifact, POM và attached artifacts; xử lý passphrase an toàn.
- [Gradle — Building Java Projects](https://docs.gradle.org/current/userguide/building_java_projects.html): tạo và publish `sourcesJar`/`javadocJar`.
- [Gradle — Signing Plugin](https://docs.gradle.org/current/userguide/signing_plugin.html): ký artifact và publication bằng OpenPGP.

Khi chẩn đoán bundle thiếu file, hãy theo dõi từng thành phần qua bốn điểm: được tạo, được attach, được ký và được đưa vào bundle. Sources/Javadoc cần xuất hiện trước khi signing chạy; signing cần bao phủ POM cùng mọi artifact đã attach. Kiểm tra bundle cuối cùng mới xác nhận release candidate có đầy đủ file mà Central yêu cầu.
