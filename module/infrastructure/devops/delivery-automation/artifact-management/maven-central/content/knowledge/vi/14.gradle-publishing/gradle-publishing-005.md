# Chọn công cụ hỗ trợ Central Portal và kiểm tra đơn vị duy trì

Gradle có plugin `maven-publish` để tạo publication Maven, POM và đẩy artifact tới repository tương thích với giao thức Maven. Tuy nhiên, **`maven-publish` không tự tích hợp Central Publisher Portal API**. Từ ngày 30-06-2025, Maven Central đã ngừng giao thức deploy OSSRH cũ; dự án Gradle cần dùng một công cụ hỗ trợ Central Portal hoặc API hiện hành để đưa publication lên Portal.

Một điểm cần phân biệt ngay khi chọn công cụ: theo tài liệu Sonatype được kiểm tra ngày **30-11-2026**, Sonatype chưa cung cấp Gradle plugin chính thức cho Central Publishing Portal. Các plugin Gradle được giới thiệu là đóng góp cộng đồng; Sonatype không hỗ trợ kỹ thuật cho các plugin này và yêu cầu người dùng liên hệ tác giả của plugin khi gặp lỗi. Vì vậy, việc lựa chọn cần xét cả chức năng, tương thích Gradle, chất lượng phát hành và **đơn vị/nhóm maintainer thực sự đứng sau mã nguồn**.

Bài học thuộc phần **Xuất bản với Gradle** trong quy trình phân phối thư viện JVM lên Maven Central. Sau bài học, bạn có thể:

- Phân biệt vai trò của `maven-publish` với công cụ gửi publication qua Central Publisher Portal.
- Chọn giữa Vanniktech Maven Publish Plugin, JReleaser và GradleUp/nmcp theo nhu cầu dự án.
- Kiểm tra tổ chức/tài khoản sở hữu repository, maintainer, lịch sử release, issue và ma trận tương thích.
- Cấu hình metadata POM, sources/Javadoc JAR, chữ ký OpenPGP và credential cho Central Portal.
- Thực hiện publication theo hai giai đoạn upload, validation và publish có kiểm soát.

## 1. Hiểu đúng lớp công cụ cần có

Một quy trình phát hành Gradle thường gồm ba lớp:

| Lớp | Trách nhiệm | Ví dụ |
|---|---|---|
Tạo publication | Chọn component, artifact, tọa độ GAV và metadata POM | Gradle `maven-publish` |
Đáp ứng yêu cầu phát hành | Tạo sources/Javadoc JAR, ký OpenPGP, chuẩn bị checksum và kiểm tra metadata | `java-library`, `signing` hoặc plugin hỗ trợ |
Gửi lên Central Portal | Gọi Central Publisher API, upload bundle, theo dõi validation và publish | Vanniktech, JReleaser, nmcp hoặc công cụ cộng đồng khác |

Plugin Gradle chuẩn có thể thực hiện hai lớp đầu và publish tới một Maven repository thông thường. Nhưng với Maven Central hiện nay, **không thể chỉ cấu hình một URL OSSRH cũ trong `publishing.repositories` rồi kỳ vọng Central Portal nhận được publication**. Gradle docs ghi rõ giao thức deploy legacy của Maven Central đã ngừng hỗ trợ từ 30-06-2025.

Trước khi chọn plugin, hãy xác định dự án cần:

- Chỉ publish thư viện Java/Kotlin thông thường.
- Tự động tạo POM, sources/Javadoc JAR và ký các publication.
- Tái sử dụng các `MavenPublication` đã có.
- Quản lý cả release GitHub, checksum, chữ ký, thông báo và nhiều kênh phân phối trong cùng một release workflow.

Phạm vi càng rộng thì công cụ cần kiểm soát càng nhiều bước. Không nên thêm một hệ thống release tổng quát nếu dự án chỉ cần upload một thư viện Maven đơn giản.

## 2. Các lựa chọn cộng đồng hỗ trợ Central Portal

Tài liệu Central Portal của Sonatype liệt kê JReleaser và một số lựa chọn cộng đồng, trong đó có Vanniktech và GradleUp/nmcp. Các dự án này **không phải plugin chính thức do Sonatype phát hành hoặc hỗ trợ**. Thông tin phiên bản dưới đây được đối chiếu tại ngày 30-11-2026; hãy kiểm tra lại trang release và ma trận tương thích trước khi pin version trong dự án.

| Công cụ | Đơn vị/tài khoản maintainer quan sát được | Khả năng chính | Khi nào nên xem xét |
|---|---|---|---|
Vanniktech Maven Publish Plugin — `com.vanniktech.maven.publish` | Repository `vanniktech/gradle-maven-publish-plugin`; Plugin Portal ghi owner Niklas Baudy; release 0.37.0 do dự án phát hành ngày 21-06-2026 | Tự cấu hình publication cho Java/Kotlin/Android, POM, sources/Javadoc JAR, ký và publish qua Central Portal | Lựa chọn phù hợp để đánh giá đầu tiên cho thư viện JVM thông thường |
JReleaser — `org.jreleaser` | Repository `jreleaser/jreleaser`; Plugin Portal ghi owner Andres Almiray; release 1.26.0 ngày 31-08-2026 với nhiều contributor | Tự động hóa release tổng thể, kiểm tra POM, ký, checksum, deploy qua Central Publisher API và các kênh phát hành khác | Phù hợp khi dự án muốn một release workflow rộng hơn Maven publication |
GradleUp/nmcp — New Maven Central Publishing | Tổ chức GitHub `GradleUp`, repository `gradleup/nmcp`; mã nguồn, tài liệu, changelog, test và workflow được công khai | Dùng Central Portal Publisher API để publish các publication Gradle hiện có; hỗ trợ multi-project và các tính năng Gradle hiện đại | Phù hợp khi muốn giữ cấu hình publication hiện tại và bổ sung lớp upload Portal |

### Vanniktech Maven Publish Plugin

Đây là lựa chọn có cấu hình tương đối gọn cho thư viện Java, Kotlin và Android. Tài liệu hiện hành mô tả cách publish trực tiếp lên Central Portal, ký toàn bộ publication và tự cấu hình sources/Javadoc JAR theo plugin dự án đã áp dụng.

Release `0.37.0` công bố ngày 21-06-2026 nêu các phiên bản tối thiểu: JDK 17, Gradle 9.0.0, Android Gradle Plugin 8.13.0 và Kotlin Gradle Plugin 2.2.0. Nếu dự án đang dùng Gradle/JDK thấp hơn, không nên sao chép cấu hình mới nhất mà chưa kiểm tra phiên bản tương thích.

### JReleaser

JReleaser là công cụ tự động hóa phát hành đa mục tiêu, có Gradle plugin và hỗ trợ Central Publisher API. Bên cạnh deploy Maven Central, công cụ có thể kiểm tra quy tắc POM, kiểm tra sources/Javadoc JAR, tạo checksum và ký artifact đã staging. Nếu dự án còn phát hành binary, GitHub release hoặc package cho các hệ sinh thái khác, JReleaser có thể gom các bước đó vào cùng một quy trình.

Đổi lại, phạm vi cấu hình rộng hơn và nhóm cần hiểu workflow staging/deploy của JReleaser. Không nên coi nó chỉ là một plugin thay thế cho một dòng `publish` đơn giản.

### GradleUp/nmcp

Nmcp (New Maven Central Publishing) dùng Central Portal Publisher API để gửi các publication đã được tạo trong Gradle. Repository công khai mô tả hỗ trợ configuration cache, isolated projects, multi-project build và classloader isolation; README cũng nêu một số dự án sử dụng như Apollo Kotlin, Koin, Kotest và Minestom.

Khi chọn nmcp, cần kiểm tra phiên bản plugin mới nhất, plugin ID, yêu cầu Gradle và cấu hình cụ thể trong tài liệu của dự án. Đừng lấy ví dụ cấu hình của một plugin Central khác rồi áp dụng cho nmcp vì DSL, task và cách khai báo credential không nhất thiết giống nhau.

## 3. Kiểm tra đơn vị duy trì trước khi thêm plugin

Plugin phát hành có quyền truy cập credential Portal và khóa ký. Vì vậy, cần đánh giá nguồn cung cấp plugin tương tự một dependency có quyền nhạy cảm, không chỉ chọn theo số lượt tải hoặc số sao.

### Kiểm tra danh tính maintainer

1. Mở trang plugin trên Gradle Plugin Portal và ghi nhận **plugin ID**, owner hiển thị và liên kết source repository.
2. Mở repository nguồn; xác minh tổ chức/tài khoản quản lý repository có liên quan đến tác giả hoặc nhóm công bố plugin.
3. Kiểm tra phần `README`, `CONTRIBUTING`, `CODEOWNERS`, release notes và thông tin liên hệ hỗ trợ.
4. Xem ai có quyền phát hành release, ai review pull request và liệu có nhiều maintainer có thể tiếp quản khi người chính vắng mặt.
5. Đối chiếu plugin marker/artifact được Gradle resolve với repository nguồn được công bố; tránh plugin có tên gần giống nhưng tọa độ hoặc owner khác.

### Đánh giá hoạt động và khả năng duy trì

| Dấu hiệu | Câu hỏi cần đặt ra |
|---|---|
Release cadence | Lần release ổn định gần nhất khi nào? Có lịch sử cập nhật khi Gradle hoặc Central Portal thay đổi không? |
Release notes | Có ghi breaking change, migration guide, phiên bản Gradle/JDK được kiểm thử không? |
Issue và pull request | Bug liên quan upload, signing, credentials được phản hồi và đóng như thế nào? |
CI và test | Repository có pipeline build/test, kiểm thử tương thích và quy trình tạo release không? |
Security | Có security policy, cách báo lỗ hổng và quy trình xử lý dependency dễ bị tổn thương không? |
License | License có phù hợp với chính sách sử dụng dependency của tổ chức không? |
Bus factor | Có một maintainer duy nhất nắm toàn bộ quyền release hay có nhóm có thể tiếp quản? |
Tài liệu | Hướng dẫn có nói rõ Central Portal, snapshot/release, signing và cách lưu secret không? |

Một repository có nhiều commit hoặc nhiều stars chưa chắc đang được duy trì tốt. Cần đọc nội dung release, tình trạng issue, ma trận tương thích và bằng chứng có người review/phát hành.

### Kiểm tra trạng thái hỗ trợ

Sonatype nói rõ các Gradle plugin cộng đồng trong danh sách của họ không được Sonatype hỗ trợ. Khi lỗi xảy ra:

- Lỗi API/validation của Central Portal: kiểm tra tài liệu Portal và liên hệ Sonatype theo kênh hỗ trợ.
- Lỗi task, DSL, Gradle compatibility hoặc xử lý credential của plugin: kiểm tra issue tracker và liên hệ maintainer plugin.
- Lỗi POM, signature hoặc artifact không đạt yêu cầu: kiểm tra cấu hình build và các yêu cầu phát hành Central.

Đừng gửi ticket cho Sonatype để yêu cầu họ sửa plugin do cộng đồng duy trì; cần xác định đúng bên chịu trách nhiệm.

## 4. Cấu hình mẫu với Vanniktech Maven Publish Plugin

Ví dụ dưới đây dành cho thư viện Java dùng Kotlin DSL. Phiên bản `0.37.0` được chọn theo release hiện có tại ngày kiểm tra của bài; cần xác nhận lại compatibility với Gradle Wrapper và JDK của dự án.

Trong `build.gradle.kts`:

```kotlin
plugins {
    id("java-library")
    id("com.vanniktech.maven.publish") version "0.37.0"
}

group = "com.acme.platform"
version = "1.2.0"

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

mavenPublishing {
    coordinates(
        groupId = "com.acme.platform",
        artifactId = "date-utils",
        version = "1.2.0"
    )

    pom {
        name.set("Acme Date Utilities")
        description.set("Date and time utilities for JVM applications.")
        url.set("https://example.org/projects/date-utils")

        licenses {
            license {
                name.set("Apache-2.0")
                url.set("https://www.apache.org/licenses/LICENSE-2.0.txt")
                distribution.set("repo")
            }
        }

        developers {
            developer {
                id.set("acme-maintainers")
                name.set("Acme Platform Maintainers")
                url.set("https://example.org")
            }
        }

        scm {
            url.set("https://github.com/acme/date-utils")
            connection.set("scm:git:https://github.com/acme/date-utils.git")
            developerConnection.set("scm:git:ssh://git@github.com/acme/date-utils.git")
        }
    }

    publishToMavenCentral()
    signAllPublications()
}
```

Các giá trị `com.acme.platform` và URL trong ví dụ là dữ liệu minh họa; thay bằng namespace đã xác minh và thông tin dự án thật. Plugin tự cấu hình publication dựa trên loại project, có thể tạo sources/Javadoc JAR theo plugin Java/Kotlin/Android đang dùng. Hãy kiểm tra cấu hình đầu ra thay vì giả định mọi loại project có cùng tập artifact.

### Lưu credential ngoài source code

Plugin dùng username/password từ **user token của Central Portal**, không phải mật khẩu đăng nhập tài khoản Portal. Với máy phát triển, có thể đặt trong `gradleUserHome/gradle.properties`:

```properties
mavenCentralUsername=PORTAL_TOKEN_USERNAME
mavenCentralPassword=PORTAL_TOKEN_PASSWORD

signingInMemoryKey=ARMORED_PRIVATE_KEY
signingInMemoryKeyPassword=SIGNING_KEY_PASSPHRASE
```

Các giá trị là placeholder. File này thuộc Gradle user home, không commit vào Git. Với CI, truyền qua secret store dưới dạng Gradle project properties:

```sh
ORG_GRADLE_PROJECT_mavenCentralUsername
ORG_GRADLE_PROJECT_mavenCentralPassword
ORG_GRADLE_PROJECT_signingInMemoryKey
ORG_GRADLE_PROJECT_signingInMemoryKeyPassword
```

Các biến trên là **tên secret/environment variable**, không phải lệnh gán giá trị. Cấu hình giá trị trực tiếp trong secret manager của CI. Không in private key, passphrase hoặc Portal token ra log; chỉ cấp chúng cho job release được bảo vệ. Nếu dùng khóa file thay vì in-memory key, lưu file khóa trong secret storage và giới hạn quyền đọc.

## 5. Quy trình upload, validation và publish

Với cấu hình manual publishing ở ví dụ:

```sh
./gradlew publishToMavenCentral
```

Luồng thông thường:

1. Plugin tạo publication và upload các artifact tới một deployment mới trên Central Portal.
2. Central Portal kiểm tra bundle và metadata.
3. Người phát hành kiểm tra deployment, sau đó chọn **Publish** trên Portal.
4. Portal đồng bộ artifact lên Maven Central; chỉ sau khi đồng bộ xong consumer mới tải được từ repository công khai.

Tài liệu plugin lưu ý bước đồng bộ cuối có thể mất khoảng 10-30 phút. Do đó, task upload thành công chưa đồng nghĩa artifact đã xuất hiện ngay ở mọi endpoint Central.

### Manual release và automatic release

Với manual release, nhóm có cơ hội xem deployment, đọc kết quả validation và chủ động bấm Publish sau khi kiểm tra. Đây là cách phù hợp để bắt đầu hoặc với dự án cần phê duyệt trước khi công khai.

Plugin cũng hỗ trợ automatic release, ví dụ:

```sh
./gradlew publishAndReleaseToMavenCentral
```

Hoặc bật `automaticRelease = true` trong DSL `publishToMavenCentral`. Chỉ bật khi nhóm đã kiểm thử pipeline, bảo vệ quyền tạo tag và phê duyệt release, cũng như hiểu rằng task có thể tự publish ngay khi validation thành công. Không đưa tự động publish vào mọi pull request hoặc build không được bảo vệ.

### Snapshot

Snapshot là phiên bản kết thúc bằng `-SNAPSHOT` và được publish vào snapshot repository của Central Portal nếu namespace đã bật tính năng này. Snapshot phục vụ kiểm thử tích hợp, không thay thế bản release cố định. Hãy tách quy tắc snapshot khỏi release và không dùng snapshot như tọa độ dependency ổn định trong tài liệu người dùng.

## 6. Khi nào chọn JReleaser hoặc nmcp?

### Dùng JReleaser khi release có nhiều đầu ra

JReleaser có Gradle plugin `org.jreleaser` và Maven Central deployer sử dụng Central Publisher API. Một cấu hình Gradle tối giản có thể gồm:

```kotlin
plugins {
    id("java-library")
    id("maven-publish")
    id("org.jreleaser") version "1.26.0"
}

java {
    withSourcesJar()
    withJavadocJar()
}

publishing {
    publications {
        create<MavenPublication>("maven") {
            from(components["java"])
        }
    }
}

jreleaser {
    signing {
        pgp {
            active = "ALWAYS"
            armored = true
        }
    }
    deploy {
        maven {
            mavenCentral {
                sonatype {
                    active = "RELEASE"
                    url = "https://central.sonatype.com/api/v1/publisher"
                    stagingRepository("build/staging-deploy")
                }
            }
        }
    }
}
```

Đây là khung cấu hình để minh họa Gradle integration và Central Publisher API. Publication metadata, staging path, credential và key signing phải được cấu hình theo tài liệu JReleaser của version đã pin; không sao chép nguyên trạng vào dự án phát hành thật nếu chưa xác minh.

JReleaser có thể kiểm tra POM, yêu cầu sources/Javadoc JAR khi phù hợp, tạo checksum và ký các artifact staging. Hãy xem tài liệu của JReleaser để cấu hình secret/credential; không đưa private key hoặc passphrase trực tiếp vào file build được commit.

### Dùng nmcp khi muốn giữ publication hiện có

Nmcp tập trung vào việc gửi các publication Gradle hiện có qua Central Portal Publisher API. Điều này hữu ích nếu dự án đã tự tạo `MavenPublication`, cấu hình metadata và signing, và chỉ cần thêm bước upload/Portal. Trước khi dùng, kiểm tra đúng plugin ID và DSL trong tài liệu nmcp, rồi thử với một module mẫu và xác minh bundle.

Không nên đồng thời để hai plugin quản lý cùng một bước upload/signing nếu chưa hiểu rõ trách nhiệm của từng plugin. Nếu vừa dùng Vanniktech để tạo publication/ký/upload, vừa bật nmcp hoặc JReleaser cho cùng publication, có thể tạo task trùng, upload lặp hoặc ký khác nhau.

## 7. Kiểm tra maintainer và plugin trước khi đưa vào pipeline

Trước khi pin plugin trong dự án, lập một hồ sơ ngắn:

| Trường kiểm tra | Cần ghi nhận |
|---|---|
Plugin ID và version | Tọa độ chính xác trong plugins DSL |
Nguồn chính thức | Trang Gradle Plugin Portal và URL repository từ trang đó |
Maintainer | Owner/organization, người phát hành và nhóm reviewer |
Release gần nhất | Version, ngày phát hành, changelog |
Tương thích | Gradle Wrapper, JDK, Kotlin/Android plugin và configuration cache |
License | License của mã nguồn plugin |
Security | Security policy, cách báo lỗ hổng, dependency update |
Support boundary | Lỗi nào hỏi maintainer, lỗi nào hỏi Sonatype |
Quy trình chuyển giao | Có maintainer dự phòng, fork nội bộ hoặc phương án thay thế không |

Đánh giá lại khi:

- Plugin lâu không có release trong khi Gradle/Central Portal thay đổi.
- Issue bảo mật hoặc lỗi publish nghiêm trọng không được phản hồi.
- Repository chuyển owner, bị archive hoặc mất pipeline release.
- Plugin nâng minimum Gradle/JDK vượt khỏi toolchain dự án.
- Plugin thay đổi API hoặc bỏ hỗ trợ Portal.

Với plugin có quyền ký và publish, có thể pin version, bật Gradle dependency verification, kiểm tra plugin marker/artifact được resolve và thử trên staging/namespace thử nghiệm trước khi cấp secret production. Nếu tổ chức cần bảo đảm dài hạn, cân nhắc duy trì fork có người sở hữu rõ ràng và lịch nâng cấp định kỳ.

## 8. Kiểm tra publication trước khi upload

Trước khi chạy task publish, hãy xác nhận:

- GAV đúng namespace đã xác minh; không dùng group ID minh họa.
- POM có name, description, URL, license, developer và SCM phù hợp.
- Sources/Javadoc JAR đã được tạo nếu yêu cầu phát hành áp dụng.
- Artifact chính, POM và metadata có đúng version/classifier.
- Chữ ký OpenPGP dùng khóa được phê duyệt và public key đã công bố.
- Credential Portal là user token; secret chỉ được cấp cho job release.
- Không còn task sửa POM hoặc artifact sau khi ký.
- Publication được tạo một lần và không bị hai plugin cùng upload.

Có thể kiểm tra task và publication mà không thực hiện release thật:

```sh
./gradlew tasks --all
./gradlew generatePomFileForMavenPublication
./gradlew publishToMavenLocal
```

Tên task tạo POM phụ thuộc tên publication. `publishToMavenLocal` giúp thử consumer Maven/Gradle với publication đã tạo, nhưng không kiểm tra Central Publisher API. Trước khi cấp token production, dùng chế độ dry-run/validation hoặc quy trình thử được công cụ hỗ trợ nếu có.

Sau upload, xem deployment trên Central Portal, đọc lỗi validation và chỉ publish khi các artifact, POM, chữ ký và namespace đều đúng. Sau khi trạng thái đã publish và đồng bộ, tải lại artifact từ Central để kiểm tra GAV, chữ ký và checksum.

## 9. Lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
Gradle publish tới URL OSSRH cũ bị từ chối | Dùng giao thức deploy đã ngừng hỗ trợ | Chuyển sang công cụ dùng Central Publisher API |
Task `publishToMavenCentral` không tồn tại | Chưa áp dụng plugin cung cấp task đó hoặc dùng sai plugin ID | Kiểm tra plugins DSL và tài liệu đúng version |
`401 Unauthorized` | Token sai, hết hạn hoặc tên Gradle property không khớp | Kiểm tra user token và secret mapping, không in giá trị |
`403 Forbidden` | Tài khoản chưa có quyền namespace hoặc token không đủ quyền | Kiểm tra Central Portal account/namespace |
Validation báo thiếu POM metadata | Publication thiếu license, SCM, developer hoặc trường bắt buộc | Sửa metadata POM và tạo lại publication |
Validation báo thiếu signature | Chưa bật signing hoặc plugin không ký toàn bộ artifact cần thiết | Kiểm tra signing task và inventory publication |
Sources/Javadoc JAR thiếu | Chưa bật task tương ứng hoặc plugin không nhận diện loại project | Cấu hình sources/Javadoc và kiểm tra artifact staging |
Build thành công nhưng chưa thấy trên Central | Deployment mới upload/validated, chưa publish hoặc chưa đồng bộ | Kiểm tra trạng thái Portal và chờ đồng bộ hoàn tất |
Plugin lỗi sau khi nâng Gradle | Phiên bản plugin chưa tương thích Gradle/JDK mới | Đọc ma trận tương thích, release notes và thử version phù hợp |
Hai plugin upload cùng publication | Chồng lấn trách nhiệm giữa publisher/signing plugins | Chọn một đường upload và xác định rõ plugin nào tạo, ký, gửi artifact |

## 10. Bài tập tự kiểm tra

**Bài 1.** Dự án chỉ áp dụng `maven-publish` và cấu hình repository URL cũ của OSSRH. Vì sao publish lên Central Portal thất bại?

**Đáp án:** `maven-publish` tạo Maven publication và hỗ trợ repository theo giao thức Maven, nhưng không tự gọi Central Publisher API. Central đã ngừng giao thức deploy OSSRH cũ từ 30-06-2025; cần dùng plugin/công cụ hỗ trợ Portal.

**Bài 2.** Sonatype liệt kê một Gradle plugin trên trang hướng dẫn. Điều đó có nghĩa Sonatype chịu trách nhiệm hỗ trợ lỗi plugin không?

**Đáp án:** Không. Trang Sonatype nói các lựa chọn đó là plugin cộng đồng, không được Sonatype hỗ trợ. Lỗi plugin cần trao đổi với maintainer; lỗi Portal/API cần đối chiếu tài liệu và hỗ trợ Sonatype.

**Bài 3.** Một thư viện Java thông thường muốn cấu hình GAV, POM, sources/Javadoc JAR và ký publication với ít cấu hình riêng. Nên bắt đầu đánh giá công cụ nào?

**Đáp án:** Vanniktech Maven Publish Plugin là ứng viên phù hợp để đánh giá đầu tiên. Cần kiểm tra JDK/Gradle/Kotlin/Android compatibility, maintainer và release notes trước khi pin version.

**Bài 4.** Một tổ chức đã có nhiều MavenPublication và muốn giữ chúng, chỉ bổ sung bước gửi lên Central Portal. Công cụ nào nên được xem xét?

**Đáp án:** GradleUp/nmcp là một lựa chọn cần đánh giá vì mục tiêu của nó là dùng Central Portal Publisher API để publish các publication Gradle hiện có. Cần kiểm tra DSL, version và phạm vi signing thực tế.

**Bài 5.** Nhóm muốn một release workflow ngoài Maven Central còn tạo GitHub release, checksum và phát hành binary ở nhiều kênh. Công cụ nào đáng xem xét?

**Đáp án:** JReleaser có Gradle integration và hỗ trợ Central Publisher API, đồng thời quản lý các bước release rộng hơn. Cần đánh giá độ phức tạp cấu hình và phạm vi nhóm thực sự cần.

## 11. Quy trình chọn và triển khai công cụ

1. **Xác định nhu cầu publication.** Liệt kê loại thư viện, module, artifact, signing và các kênh phát hành.
2. **Loại bỏ giải pháp không dùng Portal API.** Không dùng cấu hình deploy OSSRH cũ hoặc chỉ dựa vào `maven-publish`.
3. **Chọn 2-3 ứng viên phù hợp.** So sánh Vanniktech, JReleaser và nmcp theo chức năng cần có.
4. **Kiểm tra maintainer.** Xác minh plugin ID, owner, repository, release cadence, issue, CI, license và security policy.
5. **Kiểm tra tương thích.** Đối chiếu Gradle Wrapper, JDK, Kotlin/Android plugin và cấu hình cache/isolated projects.
6. **Thử trên module mẫu.** Tạo POM, JAR, sources/Javadoc, chữ ký và publication; kiểm tra artifact staging trước khi upload.
7. **Cấp secret có kiểm soát.** Dùng Central Portal user token và khóa ký qua secret store; chỉ cấp cho job release được bảo vệ.
8. **Upload và review.** Theo dõi validation trên Central Portal, kiểm tra nội dung deployment rồi mới publish.
9. **Xác minh sau phát hành.** Tải artifact từ Central, kiểm tra GAV, chữ ký và checksum.
10. **Rà soát maintainer định kỳ.** Theo dõi release, security advisory, issue và thay đổi quyền sở hữu repository.

## Tài liệu tham khảo

- [Sonatype — Publishing by Using a Gradle Plugin](https://central.sonatype.org/publish/publish-portal-gradle/)
- [Vanniktech — Publishing to Maven Central](https://vanniktech.github.io/gradle-maven-publish-plugin/central/)
- [Vanniktech — GitHub releases](https://github.com/vanniktech/gradle-maven-publish-plugin/releases)
- [JReleaser — Publishing to Maven Central](https://jreleaser.org/guide/latest/examples/maven/maven-central.html)
- [JReleaser — GitHub releases](https://github.com/jreleaser/jreleaser/releases)
- [GradleUp/nmcp — Source repository](https://github.com/gradleup/nmcp)
- [Gradle — Maven Publish Plugin](https://docs.gradle.org/current/userguide/publishing_maven.html)

Chọn plugin Gradle cho Maven Central là quyết định về **công cụ phát hành và người chịu trách nhiệm duy trì nó**. Hãy xác nhận plugin gọi đúng Central Publisher API, kiểm tra maintainer và tương thích toolchain, bảo vệ credential/chữ ký, rồi thử toàn bộ publication trước khi cấp quyền publish production.
