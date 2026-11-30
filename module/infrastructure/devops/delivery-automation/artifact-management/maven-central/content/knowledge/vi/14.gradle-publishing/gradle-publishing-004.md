# Kết hợp signing với các publication cần phát hành

## 1. Vì sao phải gắn chữ ký với đúng publication?

Một dự án JVM có thể tạo ra nhiều sản phẩm từ cùng một build: JAR chính, sources JAR, Javadoc JAR, BOM, plugin marker hoặc artifact có classifier. Khi phát hành lên Maven Central, từng artifact và POM được triển khai phải có chữ ký OpenPGP tương ứng. Nếu chỉ ký JAR chính mà bỏ qua POM hoặc sources JAR, bộ publication không đầy đủ chữ ký; nếu ký một cấu hình runtime riêng rồi quên đính chữ ký vào publication, người tiêu thụ có thể không nhận được file .asc đi kèm.

Trong chương **Xuất bản với Gradle** của module **DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL**, bài học này tập trung vào cách kết hợp Gradle Signing Plugin với các publication cần phát hành. Ta sẽ phân biệt cấu hình người ký với đối tượng được ký, chọn đúng publication, cấp khóa an toàn cho build và kiểm tra chữ ký trước khi upload.

Sau bài học, bạn có thể:

- Giải thích vai trò của maven-publish và signing trong một quy trình phát hành.
- Ký một MavenPublication để chữ ký được đính vào đúng publication.
- Chọn một, nhiều hoặc toàn bộ publication cần phát hành.
- Hiểu task ký theo publication, ví dụ signMavenJavaPublication, và quan hệ phụ thuộc với task publish.
- Cấu hình khóa OpenPGP trong bộ nhớ hoặc sử dụng GnuPG agent.
- Chỉ bắt buộc ký ở release build, đồng thời giữ lỗi nếu release thiếu thông tin khóa.
- Kiểm tra POM, JAR, sources, Javadoc và các chữ ký .asc trong repository staging.
- Phân biệt việc ký publication với cơ chế upload lên Central Publisher Portal.

## 2. Publication, artifact và signatory

Trước khi cấu hình, cần phân biệt các thành phần:

| Khái niệm | Ý nghĩa trong Gradle |
| --- | --- |
| **Artifact** | Tệp được phân phối, ví dụ JAR, sources JAR, Javadoc JAR hoặc file đính kèm có classifier |
| **Publication** | Mô tả một đơn vị phát hành: tọa độ Maven, artifact, POM và metadata liên quan |
| **Repository** | Nơi nhận publication, ví dụ repository Maven nội bộ hoặc thư mục staging |
| **Signatory** | Danh tính/khóa được dùng để tạo chữ ký số |
| **Signature artifact** | Tệp chữ ký OpenPGP, thường có hậu tố .asc, được tạo cho artifact hoặc metadata |

maven-publish tạo các publication và task xuất bản. signing cung cấp cơ chế OpenPGP và cần biết hai điều: **dùng khóa nào để ký** và **publication nào cần được ký**. Hai cấu hình này độc lập. Có khóa hợp lệ nhưng không gọi sign(...) thì publication không tự được ký; chọn publication để ký nhưng không cấp khóa thì task ký không thể tạo chữ ký khi nó được yêu cầu.

Gradle Signing Plugin hiện hỗ trợ chữ ký OpenPGP, là định dạng chữ ký được Maven Central yêu cầu. Plugin có thể ký artifact và metadata của publication, bao gồm POM Maven và metadata module Gradle khi chúng thuộc publication.

## 3. Khai báo publication trước khi ký

Với thư viện Java thông thường, cần tạo publication bằng maven-publish. Ví dụ Kotlin DSL trong build.gradle.kts:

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

            pom {
                name = "Report Core"
                description = "Core APIs for generating and validating reports on the JVM."
                url = "https://example.com/platform/report-core"
            }
        }
    }

    repositories {
        maven {
            name = "staging"
            url = uri(layout.buildDirectory.dir("staging-repository"))
        }
    }
}
```

Đây là repository Maven dạng thư mục cục bộ để kiểm tra đầu ra. Các tọa độ và URL chỉ là ví dụ. withSourcesJar() và withJavadocJar() thêm sources/Javadoc vào component Java; from(components["java"]) đưa component cùng các artifact của nó vào publication mavenJava.

Maven Publish Plugin tạo POM từ thông tin publication, gồm GAV, dependency và metadata đã cấu hình. Publication có tên mavenJava, vì vậy Gradle tạo task sinh POM là generatePomFileForMavenJavaPublication và task publish có tên dựa trên publication cùng repository.

**Cấu hình publication hoàn tất trước khi gọi sign(...).** Nếu dự án đính thêm classifier hoặc artifact tùy chỉnh, hãy thêm chúng vào publication trước khi cấu hình ký để chữ ký bao phủ đúng tập file phát hành.

## 4. Ký một publication cụ thể

Sau khi đã tạo publication, thêm:

```kotlin
signing {
    sign(publishing.publications["mavenJava"])
}
```

Lệnh này yêu cầu Signing Plugin ký các artifact và metadata có thể phát hành trong mavenJava. Gradle tạo task:

```bash
./gradlew signMavenJavaPublication
```

Task ký sẽ xây các artifact cần thiết nếu chúng chưa được tạo, sinh chữ ký rồi đặt file chữ ký bên cạnh file tương ứng. Ví dụ đầu ra có thể gồm:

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

Danh sách thực tế phụ thuộc những artifact được đưa vào publication. Nếu dự án có thêm classifier, chẳng hạn tests, chữ ký tương ứng cũng cần được tạo cho artifact đó.

### Vì sao nên ký publication thay vì chỉ ký JAR?

Gradle cho phép ký configuration hoặc output của task riêng. Tuy nhiên, khi mục tiêu là phát hành Maven, ký trực tiếp publication có lợi thế quan trọng: chữ ký được thêm vào publication tương ứng và được publish cùng các artifact khác.

| Cách gọi | Phạm vi |
| --- | --- |
| sign(publishing.publications["mavenJava"]) | Ký các artifact và metadata thuộc publication Maven đó |
| sign(configurations.runtimeElements.get()) | Ký artifact của configuration runtime; chữ ký được đưa vào configuration signatures |
| sign(tasks["someArchiveTask"]) | Ký archive do task cụ thể tạo ra |

Khi ký configuration hoặc task riêng, không nên giả định chữ ký tự được gắn vào Maven publication. Nếu release được mô hình hóa bằng MavenPublication, hãy ký chính publication đó để Gradle đưa chữ ký vào đúng tập file sẽ xuất bản.

## 5. Ký nhiều publication trong cùng một project

Một project có thể công bố nhiều publication, ví dụ:

- mavenJava: thư viện JVM chính.
- pluginMaven: artifact plugin.
- bom: BOM quản lý version.
- sourcesOnly: publication riêng cho một tập artifact đặc biệt nếu dự án thực sự cần.

Nếu chỉ một số publication được đưa lên repository công khai, hãy chỉ định đúng chúng:

```kotlin
signing {
    sign(
        publishing.publications["mavenJava"],
        publishing.publications["bom"]
    )
}
```

Signing DSL hỗ trợ truyền nhiều publication. Có thể dùng publishing.publications để ký toàn bộ publication:

```kotlin
signing {
    sign(publishing.publications)
}
```

Hoặc lọc theo tên:

```kotlin
signing {
    sign(
        publishing.publications.matching {
            it.name in setOf("mavenJava", "pluginMaven", "bom")
        }
    )
}
```

Chỉ dùng cách ký toàn bộ khi mọi publication trong container đều thuộc phạm vi phát hành cần ký. Một build có thể tạo publication phục vụ kiểm thử, repository nội bộ hoặc quy trình trung gian; ký tất cả không tự làm chúng trở thành artifact cần công bố. Duy trì danh sách publication được duyệt giúp kiểm soát chính xác những gì sẽ được phát hành.

## 6. Task ký được nối với task publish như thế nào?

Khi gọi sign(publishing.publications["mavenJava"]), Gradle tạo task signMavenJavaPublication. Các task publish của publication đó được nối phụ thuộc vào task ký. Vì vậy, khi chạy task publish, Gradle sẽ thực hiện ký trước rồi mới gửi publication cùng chữ ký đến repository.

Ví dụ với repository tên staging trong phần cấu hình ở trên:

```bash
# Tạo chữ ký để kiểm tra độc lập
./gradlew signMavenJavaPublication

# Publish publication đã ký tới repository staging dạng file
./gradlew publishMavenJavaPublicationToStagingRepository

# Publish mọi publication tới mọi repository đã khai báo
./gradlew publish
```

Sơ đồ phụ thuộc:

```mermaid
flowchart TD
    A["compile / jar / sourcesJar / javadocJar"] --> B["generatePomFileForMavenJavaPublication"]
    A --> C["signMavenJavaPublication"]
    B --> C
    C --> D["publishMavenJavaPublicationToStagingRepository"]
    D --> E["publish"]
```

Task graph thực tế có thể chứa thêm task tạo metadata, kiểm tra hoặc đóng gói. Điểm quan trọng là task publish của publication được ký sẽ chờ task ký hoàn tất. Không cần tự thêm dependsOn("signMavenJavaPublication") vào task publish trong cấu hình thông thường; Signing Plugin đã thiết lập quan hệ này.

Có thể xem trước task graph:

```bash
./gradlew publishMavenJavaPublicationToStagingRepository --dry-run
```

--dry-run chỉ hiển thị task dự kiến, không tạo chữ ký hoặc publish file. Để kiểm tra artifact thực tế, chạy task ký hoặc publish tới repository staging cục bộ.

## 7. Cấp khóa OpenPGP cho Gradle

Signing Plugin cần khóa bí mật để ký. Gradle hỗ trợ hai cách phổ biến: nạp khóa ASCII-armored vào bộ nhớ của build hoặc gọi GnuPG để dùng keyring/agent của hệ thống.

### 7.1. Khóa ASCII-armored trong bộ nhớ

Với CI, có thể đưa private key đã export ở dạng ASCII-armored và passphrase vào secret store. Kotlin DSL:

```kotlin
signing {
    val signingKey = providers.gradleProperty("signingKey").orNull
    val signingPassword = providers.gradleProperty("signingPassword").orNull

    useInMemoryPgpKeys(signingKey, signingPassword)
    sign(publishing.publications["mavenJava"])
}
```

Gradle ánh xạ biến môi trường có tiền tố ORG_GRADLE_PROJECT_ thành project property. Ví dụ:

```text
ORG_GRADLE_PROJECT_signingKey
ORG_GRADLE_PROJECT_signingPassword
```

Trong CI, tạo hai secret có tên tương ứng:

- ORG_GRADLE_PROJECT_signingKey: nội dung private key ASCII-armored.
- ORG_GRADLE_PROJECT_signingPassword: passphrase của private key.

Không đặt giá trị thật trong build.gradle.kts, gradle.properties được commit hoặc command line. Trên máy phát triển cá nhân, nếu cần file gradle.properties, hãy lưu ở Gradle User Home và giới hạn quyền truy cập. Với CI, chỉ cấp secret cho job release được bảo vệ; không cung cấp cho pull request hoặc job chạy mã chưa được tin cậy.

Phương thức useInMemoryPgpKeys(signingKey, signingPassword) dùng khóa chính ASCII-armored. Nếu tổ chức dùng signing subkey, cần chọn cách cấu hình tương thích với phiên bản Gradle đang sử dụng và kiểm tra output bằng GnuPG trước khi phát hành. Không giả định mọi overload hoặc định dạng khóa có cùng khả năng tương thích ở mọi phiên bản.

### 7.2. Dùng GnuPG agent

Nếu khóa đã được quản lý trong keyring của GnuPG và môi trường có gpg-agent, có thể yêu cầu Signing Plugin dùng lệnh GnuPG:

```kotlin
signing {
    useGpgCmd()
    sign(publishing.publications["mavenJava"])
}
```

GnuPG phải được cài trên máy build và lệnh gpg phải có trong PATH. Agent xử lý việc mở khóa và nhập passphrase theo cấu hình của môi trường. Có thể chỉ định khóa qua thuộc tính signing.gnupg.keyName trong Gradle User Home nếu keyring có nhiều khóa; tránh ghi passphrase rõ vào build script.

Chọn phương thức theo môi trường:

| Môi trường | Cách thường dùng | Điều cần kiểm soát |
| --- | --- | --- |
| Workstation có GnuPG | useGpgCmd() | Keyring, agent, quyền truy cập và fingerprint |
| CI có secret store | useInMemoryPgpKeys(...) | Secret chỉ cấp cho job release và không in vào log |
| CI có runner ký chuyên dụng | useGpgCmd() | Cài GnuPG, agent/keyring và cô lập runner |

Gradle Signing Plugin mặc định dùng implementation Java cho OpenPGP. useGpgCmd() chuyển sang GnuPG signatory, nhờ đó có thể dùng gpg-agent. Xem [Gradle Signing Plugin](https://docs.gradle.org/current/userguide/signing_plugin.html).

## 8. Chỉ yêu cầu ký ở release build

Một số dự án không cần ký snapshot nội bộ, nhưng mọi release công khai phải có chữ ký. Gradle cho phép điều kiện hóa việc **bắt buộc** ký:

```kotlin
val isReleaseVersion = !version.toString().endsWith("-SNAPSHOT")

signing {
    setRequired {
        isReleaseVersion && gradle.taskGraph.hasTask("publish")
    }
    sign(publishing.publications["mavenJava"])
}
```

Trong ví dụ, điều kiện được đánh giá khi Gradle đã biết task graph. Khi chạy task aggregate publish cho release, Gradle yêu cầu signatory credentials; thiếu khóa hoặc passphrase thì build không thể hoàn tất bước ký.

Có một khác biệt cần hiểu: nếu điều kiện required không đúng nhưng credentials vẫn được cấu hình, Gradle vẫn có thể ký. Nếu muốn bỏ qua task ký hoàn toàn ở snapshot build, có thể thêm điều kiện onlyIf cho các task Sign:

```kotlin
tasks.withType<Sign>().configureEach {
    onlyIf {
        isReleaseVersion
    }
}
```

Khi dùng task publish theo tên riêng thay vì task aggregate publish, điều kiện task graph cần được điều chỉnh cho đúng các task publish mà pipeline gọi. Không để điều kiện quá rộng khiến release publication chạy mà việc ký lại bị coi là không bắt buộc.

Chính sách nên rõ ràng: snapshot nội bộ có thể bỏ qua ký theo quy ước của dự án; release hướng tới Maven Central phải thất bại nếu không tạo được chữ ký hợp lệ.

## 9. Kiểm tra chữ ký và publication trước khi upload

### 9.1. Kiểm tra file được tạo

Sau khi chạy:

```bash
./gradlew signMavenJavaPublication
```

Kiểm tra thư mục output hoặc repository staging. Với publication Maven, cần tìm chữ ký .asc tương ứng cho:

- POM đã sinh.
- JAR chính.
- Sources JAR.
- Javadoc JAR.
- Mọi classifier hoặc artifact bổ sung đã đưa vào publication.

Ví dụ:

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

Tên file phụ thuộc GAV, classifier và cấu hình publication thực tế. Không chỉ kiểm tra có một file .asc; phải ghép từng chữ ký với đúng payload.

### 9.2. Xác minh chữ ký bằng GnuPG

Nếu có public key tương ứng trong keyring, xác minh từng cặp:

```bash
gpg --verify report-core-1.4.0.jar.asc report-core-1.4.0.jar
gpg --verify report-core-1.4.0.pom.asc report-core-1.4.0.pom
gpg --verify report-core-1.4.0-sources.jar.asc report-core-1.4.0-sources.jar
gpg --verify report-core-1.4.0-javadoc.jar.asc report-core-1.4.0-javadoc.jar
```

Kết quả Good signature chứng minh phép kiểm tra mật mã thành công với khóa công khai được dùng. Vẫn phải đối chiếu toàn bộ fingerprint của khóa với fingerprint publisher đã công bố qua kênh tin cậy. Chữ ký hợp lệ không tự chứng minh khóa thuộc đúng tổ chức nếu chưa xác minh danh tính khóa.

### 9.3. Kiểm tra checksum và file phụ

Gradle Maven Publish Plugin tạo checksum cho các artifact được publish trong repository Maven; publishToMavenLocal không tạo checksum sidecar trong local Maven cache. Nếu muốn kiểm tra output đầy đủ, hãy dùng một repository Maven dạng file:// như staging trong ví dụ thay vì chỉ dựa vào mavenLocal().

Sonatype lưu ý một số cấu hình Gradle tạo thêm checksum cho chính file .asc. Các checksum này thường không cần thiết cho Maven Central và có thể làm tăng số lượng file của release. Hãy kiểm tra danh sách file sau khi publish staging, giữ lại những artifact/chữ ký/checksum cần thiết và rà soát sidecar thừa theo yêu cầu Central hiện hành. Xem [Sonatype — Reducing Publishing Usage](https://central.sonatype.org/publish/reducing-publishing-usage/).

## 10. Multi-project build: ký ở đúng project phát hành

Trong build nhiều module, mỗi subproject có thể có publication riêng. Plugin signing được áp dụng theo từng project; khai báo ở root project không tự động bảo đảm publication của mọi subproject đều được ký.

Ví dụ:

```text
platform/
├── settings.gradle.kts
├── build.gradle.kts
├── api/
│   └── build.gradle.kts
├── core/
│   └── build.gradle.kts
└── bom/
    └── build.gradle.kts
```

Nếu api, core và bom đều được phát hành, mỗi project cần:

1. Có publication được cấu hình với GAV và metadata đúng.
2. Áp dụng signing cho project có publication đó.
3. Chọn publication cần ký trong project.
4. Có credentials phù hợp trong release job.
5. Kiểm tra bundle tổng hợp sau khi các project publish.

Có thể dùng convention plugin nội bộ để chia sẻ logic ký giữa các module. Khi đó, convention plugin vẫn phải bảo đảm publication đã tồn tại và chỉ ký các publication thuộc phạm vi release. Không nên chỉ áp dụng plugin ở root rồi giả định các publication ở subproject đã nhận cấu hình ký.

## 11. Signing Plugin và Central Publisher Portal là hai phần riêng

Gradle maven-publish hỗ trợ tạo Maven publication và gửi tới repository Maven tương thích. Signing Plugin tạo chữ ký và gắn chúng vào publication. Hai plugin này không đồng nghĩa với một cơ chế upload chính thức tới Central Publisher Portal.

Theo tài liệu Sonatype hiện hành, **chưa có Gradle plugin chính thức do Sonatype phát hành để publish trực tiếp lên Central Publisher Portal**. Sonatype liệt kê JReleaser và một số community plugin như các lựa chọn; các tích hợp cộng đồng không được Sonatype hỗ trợ chính thức. Xem [Sonatype — Publishing by Using a Gradle Plugin](https://central.sonatype.org/publish/publish-portal-gradle/).

Do đó, quy trình thường được chia thành:

1. Gradle tạo publication và metadata.
2. Gradle Signing Plugin ký các artifact/POM cần phát hành.
3. Build kiểm tra chữ ký, checksum, POM và file list.
4. Một công cụ upload tương thích Central Portal, ví dụ JReleaser hoặc community plugin được tổ chức lựa chọn, gửi bundle/deployment lên Portal.
5. Pipeline đọc validation result và xác nhận publish.

Không cấu hình endpoint OSSRH cũ như thể đó là Central Portal hiện tại. Sonatype đã chuyển luồng phát hành sang Central Publisher Portal; nếu đang di chuyển từ OSSRH, cần dùng cơ chế tương thích được Sonatype tài liệu hóa hoặc một công cụ hỗ trợ Portal.

## 12. Lỗi thường gặp và cách khắc phục

| Dấu hiệu | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Không có task signMavenJavaPublication | Chưa áp dụng Signing Plugin hoặc publication không tồn tại | Kiểm tra plugins { signing }, maven-publish và tên publication |
| Task ký chạy nhưng không có chữ ký của POM | Ký nhầm task/configuration thay vì publication | Gọi sign(publishing.publications["mavenJava"]) |
| JAR chính có .asc nhưng sources/Javadoc không có | Sources/Javadoc được thêm sau hoặc không thuộc publication đã ký | Đưa artifact vào publication trước khi gọi sign(...), rồi chạy lại task ký |
| DSL không khớp | Dùng cú pháp Groovy trong Kotlin DSL hoặc ngược lại | Dùng đúng cú pháp theo build.gradle hay build.gradle.kts |
| Không tìm thấy signatory hoặc thiếu credentials | CI không nhận secret hoặc property sai tên | Kiểm tra ORG_GRADLE_PROJECT_signingKey/signingPassword, không in secret ra log |
| Bad passphrase hoặc GPG agent không mở khóa | Passphrase, agent hoặc keyring không sẵn sàng | Kiểm tra GnuPG, agent, key name và quyền runner |
| Good signature nhưng publisher không được xác nhận | Chưa đối chiếu fingerprint với nguồn tin cậy | Xác minh toàn bộ fingerprint qua kênh độc lập |
| Publish task không chờ task ký | Publication chưa được đưa vào Signing DSL | Ký publication trực tiếp và xem task graph |
| Snapshot build bị lỗi vì thiếu khóa | Signing đang bắt buộc cho mọi version | Cấu hình chính sách release/snapshot rõ ràng |
| Release publish không thất bại khi thiếu khóa | Điều kiện required không nhận diện đúng task publish | Điều chỉnh predicate theo task graph thực tế và kiểm tra release job |
| Có nhiều file .asc.sha256 không cần thiết | Plugin tạo checksum cho chữ ký | Kiểm tra cấu hình checksum và yêu cầu Central hiện hành |
| Upload Portal không thành công dù task Gradle publish thành công | Task Gradle chỉ publish tới repository Maven đã khai báo, không đồng nghĩa Portal đã nhận deployment | Dùng uploader/Portal integration phù hợp, đọc validation result và xác nhận trạng thái deployment |

## 13. Bài tập tự kiểm tra

1. Vì sao sign(publishing.publications["mavenJava"]) phù hợp hơn sign(configurations.runtimeElements.get()) khi phát hành Maven?
2. Một project có hai publication mavenJava và bom, nhưng chỉ mavenJava được phát hành công khai. Bạn sẽ viết cấu hình ký nào?
3. Sau khi gọi sign(publishing.publications["mavenJava"]), task publishMavenJavaPublicationToStagingRepository có cần tự khai dependsOn("signMavenJavaPublication") không? Giải thích.
4. CI có private key ASCII-armored và passphrase. Hai biến môi trường Gradle Project Property nên dùng tên gì?
5. Vì sao không nên commit signingPassword trong gradle.properties của project?
6. Một release JAR có chữ ký .asc hợp lệ, nhưng POM không có .asc. Bundle đã đáp ứng đầy đủ yêu cầu chữ ký chưa?
7. Sonatype nói chưa có Gradle plugin chính thức cho Central Portal. Vậy Gradle Signing Plugin có còn hữu ích không?
8. Vì sao publishToMavenLocal chưa đủ để kiểm tra checksum sidecar do Maven Publish Plugin tạo?

**Gợi ý trả lời:** (1) Ký publication gắn chữ ký với artifact và metadata được publish; ký configuration chỉ ký output của configuration. (2) Chỉ ký publication mavenJava, hoặc lọc đúng tên; không ký BOM nếu BOM không nằm trong phạm vi phát hành của bài toán đó. (3) Không, Signing Plugin tự nối task publish phụ thuộc vào task ký khi ký publication. (4) ORG_GRADLE_PROJECT_signingKey và ORG_GRADLE_PROJECT_signingPassword. (5) Vì passphrase có thể bị commit và lộ cho người có quyền đọc repository; dùng secret store hoặc Gradle User Home. (6) Chưa; mỗi payload được triển khai, bao gồm POM, cần chữ ký tương ứng. (7) Có; Signing Plugin tạo chữ ký OpenPGP cho publication, còn cơ chế upload Portal là phần riêng. (8) Gradle không tạo checksum sidecar trong local Maven cache; dùng repository Maven dạng file để kiểm tra output checksum.

## 14. Tài liệu tham khảo chính thức

- [Gradle — The Signing Plugin](https://docs.gradle.org/current/userguide/signing_plugin.html): cấu hình signatory, khóa trong bộ nhớ, GnuPG agent, ký publication, task ký và conditional signing.
- [Gradle — Signing artifacts](https://docs.gradle.org/current/userguide/publishing_signing.html): cách kết hợp signing với Maven/Ivy publication và output của task.
- [Gradle — The Maven Publish Plugin](https://docs.gradle.org/current/userguide/publishing_maven.html): tạo Maven publication, cấu hình POM, repository, sources/Javadoc và ví dụ ký + publish hoàn chỉnh.
- [Sonatype Central — Publishing by Using a Gradle Plugin](https://central.sonatype.org/publish/publish-portal-gradle/): trạng thái hỗ trợ Gradle của Central Portal và các lựa chọn community.
- [Sonatype Central — Reducing Publishing Usage](https://central.sonatype.org/publish/reducing-publishing-usage/): kiểm tra file sinh ra, checksum của chữ ký và artifact thừa.
- [Sonatype Central — Publishing Requirements](https://central.sonatype.org/publish/requirements/): yêu cầu POM, sources/Javadoc, checksum và chữ ký khi phát hành.

Khi kết hợp signing với Gradle publication, hãy chọn đúng publication trước, cấp khóa ký an toàn và để task publish chạy sau task ký. Sau đó kiểm tra từng file .asc với payload tương ứng, xác minh fingerprint, rà soát checksum và metadata. Cuối cùng, dùng cơ chế upload Central Portal phù hợp với trạng thái hỗ trợ Gradle hiện hành để hoàn tất phát hành.
