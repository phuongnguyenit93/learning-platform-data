# Sử dụng maven-publish để tạo MavenPublication

## 1. Bối cảnh và mục tiêu

Nexus Repository lưu trữ và phân phối các artifact của quy trình build và phát hành. Một đội sử dụng Gradle có thể tạo thành công file JAR nhưng vẫn chưa có **Maven publication** để các ứng dụng khác tải theo tọa độ `groupId:artifactId:version` (GAV). Plugin `maven-publish` của Gradle giúp mô tả artifact và metadata cần publish tới Nexus **Maven hosted repository**, nơi phục vụ cả CI/CD và consumer Maven/Gradle.

Bài học thuộc chương **Gradle** của module quản lý Nexus Repository này giúp bạn:

- Bật plugin `maven-publish` và tạo một `MavenPublication` hợp lệ.
- Giải thích vai trò của `publishing.publications`, `publishing.repositories` và `from(components["java"])`.
- Đặt GAV đúng, thêm POM, sources, Javadoc hoặc artifact bổ sung khi cần.
- Cấu hình URL và credential để publish release/SNAPSHOT tới Nexus hosted.
- Kiểm tra POM và Gradle Module Metadata trước khi publish; xác minh artifact sau khi upload.
- Xử lý các lỗi thường gặp về component, version, repository, quyền và CI/CD.

> **Quy tắc ghi nhớ:** `MavenPublication` trả lời **publish những gì**. `publishing.repositories` trả lời **publish tới đâu**. `repositories` hoặc `dependencyResolutionManagement.repositories` chủ yếu dùng để **tải dependency khi build**.

## 2. Từ source code tới Maven component trên Nexus

~~~mermaid
flowchart LR
  A["Source Java + Gradle build"] --> B["Java software component"]
  B --> C["MavenPublication: GAV + artifacts + POM"]
  C --> D["Gradle publish task"]
  D --> E["Nexus Maven hosted"]
  E --> F["Nexus Maven group (đọc)"]
  G["Nexus proxy tới Maven Central"] --> F
  F --> H["Gradle/Maven consumer"]
~~~

Một publication thư viện Java ví dụ có tọa độ:

~~~text
groupId:    com.acme.billing
artifactId: billing-sdk
version:    1.2.0

GAV: com.acme.billing:billing-sdk:1.2.0
~~~

Nexus hosted có thể phục vụ các asset dưới đường dẫn Maven2:

~~~text
/repository/maven-releases/com/acme/billing/billing-sdk/1.2.0/
  billing-sdk-1.2.0.pom
  billing-sdk-1.2.0.jar
  billing-sdk-1.2.0-sources.jar   # nếu bật sources
  billing-sdk-1.2.0-javadoc.jar   # nếu bật Javadoc
  billing-sdk-1.2.0.module        # nếu xuất Gradle Module Metadata
  ...                            # checksum/signature/metadata tùy cấu hình
~~~

Các file liên quan đến một GAV không nhất thiết là các component riêng: Nexus thường trình bày **một component Maven với nhiều asset**. Mỗi asset vẫn có tên/path, checksum và kích thước riêng. Nexus **group** tạo URL download tổng hợp; nó không phải đích ghi của pipeline.

### 2.1. Ba lớp cấu hình thường bị nhầm

| Lớp | Gradle DSL | Ý nghĩa |
|---|---|---|
| Nơi tải thư viện | `repositories { maven { ... } }` | Gradle tìm dependency/plugin phù hợp để build |
| Nội dung phát hành | `publishing.publications` | Chọn component, GAV, artifact và POM |
| Đích phát hành | `publishing.repositories` | Repository Maven nhận upload; với Nexus thường là hosted |

Nếu bạn chỉ khai báo URL `maven-public` trong `repositories { }`, Gradle có thể tải thư viện nhưng **chưa được cấu hình để publish**. Cần có publication và publishing repository riêng.

## 3. Điều kiện trước khi cấu hình

Giả sử tổ chức đã có:

| Tên Nexus | Type | Mục đích |
|---|---|---|
| `maven-releases` | hosted | Nhận release ổn định; thường cấm redeploy |
| `maven-snapshots` | hosted | Nhận phiên bản `-SNAPSHOT`, áp dụng retention phù hợp |
| `maven-central-proxy` | proxy | Cache dependency từ Maven Central |
| `maven-public` | group | Cung cấp URL tải dependency từ hosted và proxy |

Các điều kiện cần kiểm tra gồm: phiên bản Gradle Wrapper do project quản lý, plugin Java phù hợp, username/token chỉ có quyền ghi vào hosted đích, HTTPS/TLS hợp lệ và version chưa xung đột với policy của Nexus. Không dùng tài khoản admin Nexus để publish nếu tài khoản service quyền tối thiểu đáp ứng yêu cầu.

Ví dụ project:

~~~text
billing-sdk/
  settings.gradle.kts
  build.gradle.kts
  gradlew
  gradlew.bat
  gradle/wrapper/...
  src/main/java/com/acme/billing/BillingClient.java
  src/test/java/com/acme/billing/BillingClientTest.java
~~~

`settings.gradle.kts`:

~~~kotlin
rootProject.name = "billing-sdk"
~~~

## 4. Kotlin DSL: tạo MavenPublication bằng build.gradle.kts

Dưới đây là ví dụ đầy đủ cho Java library, dùng tên publication `mavenJava` và repository Gradle `nexus`. URL/credential chỉ mang tính minh họa.

~~~kotlin
plugins {
    `java-library`
    `maven-publish`
}

group = "com.acme.billing"
version = providers.gradleProperty("publishVersion")
    .orElse("1.2.0-SNAPSHOT")
    .get()

java {
    withSourcesJar()
    withJavadocJar()
}

dependencies {
    api("org.slf4j:slf4j-api:2.0.13")
}

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
            artifactId = "billing-sdk"

            pom {
                name.set("Billing SDK")
                description.set("SDK tích hợp hệ thống Billing")
                url.set("https://example.org/billing-sdk")
            }
        }
    }

    repositories {
        maven {
            name = "nexus"
            val releasesUrl =
                uri("https://nexus.example.org/repository/maven-releases/")
            val snapshotsUrl =
                uri("https://nexus.example.org/repository/maven-snapshots/")

            url = if (project.version.toString().endsWith("-SNAPSHOT")) {
                snapshotsUrl
            } else {
                releasesUrl
            }

            credentials {
                username = providers.environmentVariable("NEXUS_USER").orNull
                password = providers.environmentVariable("NEXUS_PASSWORD").orNull
            }
        }
    }
}
~~~

### 4.1. Giải thích từng phần

1. **`java-library`** tạo `components["java"]` và các configuration dành cho API/implementation. Plugin `maven-publish` thêm `publishing` và các task Maven publication.
2. **`group` / `version`** của project trở thành groupId/version mặc định của publication. Property `publishVersion` có thể được CI truyền bằng `-PpublishVersion=...`.
3. **`create<MavenPublication>("mavenJava")`** đặt tên publication logic; đây chưa phải tên repository trên Nexus.
4. **`from(components["java"])`** chọn component Java, đưa artifact chính và metadata dependency vào publication. Sources/Javadoc được attach bởi cấu hình `java { ... }`.
5. **`artifactId = "billing-sdk"`** có thể bỏ nếu tên `project.name` đã đúng tên package mong muốn.
6. **`pom { ... }`** bổ sung metadata POM cho consumer; không đặt credential trong POM.
7. **`repositories.maven.name = "nexus"`** đặt tên repository trong Gradle, được dùng để sinh task publish.
8. **`url`** chọn hosted theo version: `-SNAPSHOT` tới snapshots, version khác tới releases.
9. **`credentials`** lấy secrets từ môi trường; token thật phải được CI secret manager cấp trước khi gọi Gradle.

Quy tắc chọn URL là **logic ví dụ**. Nexus còn áp dụng version policy, deployment policy, quyền và yêu cầu immutable release. CI nên kiểm tra format phiên bản, quyền và policy, không chỉ tin vào hậu tố chuỗi.

### 4.2. Ba tên phải phân biệt

~~~text
Publication name trong Gradle: "mavenJava"
Publishing repo name:          "nexus"
Artifact ID (GAV):             "billing-sdk"
Nexus repository thật:         "maven-releases" hoặc "maven-snapshots"
~~~

Task publish tương ứng:

~~~text
publishMavenJavaPublicationToNexusRepository
~~~

Tên task được Gradle xây từ **tên publication** và **tên publishing repository**, không phải từ GAV hay tên hosted trên Nexus.

## 5. Groovy DSL: build.gradle

Nếu dự án dùng `build.gradle` thay vì `build.gradle.kts`, cú pháp tương ứng:

~~~groovy
plugins {
    id 'java-library'
    id 'maven-publish'
}

group = 'com.acme.billing'
version = providers.gradleProperty('publishVersion')
        .orElse('1.2.0-SNAPSHOT')
        .get()

java {
    withSourcesJar()
    withJavadocJar()
}

dependencies {
    api 'org.slf4j:slf4j-api:2.0.13'
}

publishing {
    publications {
        mavenJava(MavenPublication) {
            from components.java
            artifactId = 'billing-sdk'

            pom {
                name = 'Billing SDK'
                description = 'SDK tích hợp hệ thống Billing'
                url = 'https://example.org/billing-sdk'
            }
        }
    }

    repositories {
        maven {
            name = 'nexus'
            def releasesUrl =
                uri('https://nexus.example.org/repository/maven-releases/')
            def snapshotsUrl =
                uri('https://nexus.example.org/repository/maven-snapshots/')

            url = project.version.toString().endsWith('-SNAPSHOT') ?
                    snapshotsUrl : releasesUrl

            credentials {
                username = providers.environmentVariable('NEXUS_USER').orNull
                password = providers.environmentVariable('NEXUS_PASSWORD').orNull
            }
        }
    }
}
~~~

So sánh:

| Kotlin DSL | Groovy DSL |
|---|---|
| `create<MavenPublication>("mavenJava")` | `mavenJava(MavenPublication)` |
| `from(components["java"])` | `from components.java` |
| `name.set("...")` ở POM | `name = '...'` |
| `plugins { `java-library` }` | `plugins { id 'java-library' }` |

Đừng trộn hai DSL trong một file. Nếu project Kotlin Multiplatform, Android hoặc dùng plugin tùy chỉnh, hãy kiểm tra software component mà plugin thật sự tạo; `components["java"]` là ví dụ chuẩn của Java/Java Library, không tồn tại trong mọi loại project Gradle.

## 6. GAV mặc định và override

Gradle mặc định xác định:

| Trường Maven publication | Nguồn mặc định |
|---|---|
| `groupId` | `project.group` |
| `artifactId` | `project.name` |
| `version` | `project.version` |

Ví dụ:

~~~kotlin
// settings.gradle.kts
rootProject.name = "billing-core"

// build.gradle.kts
group = "com.acme.billing"
version = "1.2.0"

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
            artifactId = "billing-sdk"
        }
    }
}
~~~

GAV được công bố là `com.acme.billing:billing-sdk:1.2.0`, dù tên project là `billing-core`. Bạn cũng có thể override `groupId` và `version` trên publication, nhưng nên dùng một nguồn version đáng tin cậy để thông tin build, tag Git, release và artifact trên Nexus nhất quán.

**Cảnh báo:** đổi `artifactId` không tự sửa tọa độ các module khác đã khai báo dependency cũ. Trước khi thay tên, cập nhật consumer và kiểm tra không có xung đột GAV trên Nexus.

## 7. Vì sao dùng from(components["java"])?

`components["java"]` là `SoftwareComponent` do plugin Java cung cấp. Khi dùng `from(...)`:

- Gradle đưa JAR chính của component vào publication.
- Các artifact được gắn vào component (như sources/Javadoc) được tính tới.
- Dependency metadata của library được chuyển sang POM và Gradle Module Metadata theo khả năng định dạng.
- Các task tạo artifact được liên kết với quy trình publish phù hợp.

Ngược lại, dùng:

~~~kotlin
publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            artifact(tasks.named("jar"))
        }
    }
}
~~~

có thể chỉ thêm file JAR thủ công mà **không mang đầy đủ thông tin dependency của Java component**. Nếu mục tiêu là phát hành Java library để ứng dụng khác sử dụng, ưu tiên `from(components["java"])`.

### 7.1. api và implementation ảnh hưởng POM

Với `java-library`:

~~~kotlin
dependencies {
    api("com.google.guava:guava:33.2.1-jre")
    implementation("org.slf4j:slf4j-api:2.0.13")
}
~~~

Gradle ánh xạ dependency `api` sang vai trò compile API và `implementation` thường sang Maven runtime scope khi tạo POM. Điều này quyết định dependency nào consumer nhìn thấy ở compile/runtime classpath. Sau khi sinh POM, cần kiểm tra thực tế thay vì suy từ `build.gradle.kts`, đặc biệt khi có plugin can thiệp variants hoặc dependency constraints.

### 7.2. Mỗi publication nhận một software component

Theo API Gradle, một `MavenPublication` dùng `from(...)` với **một** component. Bạn có thể thêm nhiều artifact riêng qua `artifact(...)`, nhưng không nối nhiều software components vào một publication bằng các lệnh `from` lặp tùy ý. Với nhiều binary/variant đặc thù, cân nhắc plugin chuyên dụng hoặc nhiều publications theo thiết kế.

## 8. Thêm sources, Javadoc và artifact tùy chỉnh

Cách ngắn gọn cho Java library:

~~~kotlin
java {
    withSourcesJar()
    withJavadocJar()
}
~~~

Với `from(components["java"])`, Gradle có thể phát hành:

~~~text
billing-sdk-1.2.0.jar
billing-sdk-1.2.0-sources.jar
billing-sdk-1.2.0-javadoc.jar
billing-sdk-1.2.0.pom
billing-sdk-1.2.0.module
~~~

Không cần đính kèm lại sources/Javadoc thủ công nếu component đã chứa chúng: cùng classifier + extension có thể gây lỗi artifact trùng nhau.

Khi cần đính kèm file tài liệu riêng, có thể tạo task ZIP:

~~~kotlin
val docsZip by tasks.registering(Zip::class) {
    archiveClassifier.set("docs")
    from(layout.projectDirectory.dir("docs"))
}

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
            artifact(docsZip)
        }
    }
}
~~~

Đoạn này là **mẫu riêng** để minh họa attachment; đưa vào project đã có publication `mavenJava` thì phải **bổ sung trong block đang có**, không khai báo cùng tên thêm lần nữa. File ZIP sẽ gắn classifier `docs`, extension `zip` theo task.

## 9. Trường hợp khác: phát hành BOM từ java-platform

BOM không nhất thiết tạo JAR chính. Với plugin `java-platform`, dùng component `javaPlatform`:

~~~kotlin
plugins {
    `java-platform`
    `maven-publish`
}

group = "com.acme.platform"
version = "2.0.0"

dependencies {
    constraints {
        api("com.acme.billing:billing-sdk:1.2.0")
    }
}

publishing {
    publications {
        create<MavenPublication>("platformBom") {
            from(components["javaPlatform"])
            artifactId = "acme-bom"
        }
    }
}
~~~

Một publication BOM tạo metadata POM với dependency constraints chuyển sang `dependencyManagement`. Vì vậy, lựa chọn component phụ thuộc **loại dự án**: Java library dùng `java`, Java platform dùng `javaPlatform`. Không tạo JAR giả chỉ để có một publication.

## 10. Tùy biến metadata POM

Một số trường POM giúp người dùng và đội vận hành xác định gói, quyền sử dụng và nguồn code:

~~~kotlin
publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
            pom {
                name.set("Billing SDK")
                description.set("Thư viện tích hợp Billing")
                url.set("https://example.org/billing-sdk")

                licenses {
                    license {
                        name.set("Apache License, Version 2.0")
                        url.set("https://www.apache.org/licenses/LICENSE-2.0.txt")
                    }
                }

                developers {
                    developer {
                        id.set("platform-team")
                        name.set("Platform Team")
                    }
                }

                scm {
                    connection.set("scm:git:https://example.org/billing-sdk.git")
                    url.set("https://example.org/billing-sdk")
                }
            }
        }
    }
}
~~~

Thông tin license, SCM và URL trong ví dụ **chỉ minh họa**; phải dùng giá trị thật của dự án. Không ghi email cá nhân, token, endpoint bí mật hoặc credential vào POM.

### 10.1. POM và Gradle Module Metadata khác nhau ra sao?

| File | Consumer thường dùng | Đặc điểm |
|---|---|---|
| `.pom` | Maven và Gradle | GAV, packaging, scopes và metadata Maven |
| `.module` | Gradle | Biểu diễn các variants, attributes, dependency constraints phong phú hơn POM |
| `.jar` | JVM | Bytecode và tài nguyên |
| `-sources.jar` | IDE/nguồn | Source code đi kèm |
| `-javadoc.jar` | IDE/tài liệu API | API documentation |

Gradle có thể đưa marker vào POM để Gradle consumer biết có file `.module`. Maven consumer tiếp tục đọc POM. Một số thông tin variant của Gradle có thể không biểu diễn đầy đủ trong Maven POM; cần chú ý cảnh báo về metadata khi phát hành thư viện đa biến thể.

### 10.2. Version dependency được publish

Mặc định, Gradle publish **declared dependency versions** theo cấu hình build. Nếu dự án dùng dynamic versions, resolution rules hoặc dependency locking, dependency được giải khi test có thể khác version được ghi ra POM. Gradle hỗ trợ `versionMapping` để publish resolved versions khi có chủ đích.

Ví dụ minh họa:

~~~kotlin
publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
            versionMapping {
                usage("java-api") {
                    fromResolutionOf("runtimeClasspath")
                }
                usage("java-runtime") {
                    fromResolutionResult()
                }
            }
        }
    }
}
~~~

Chỉ áp dụng chiến lược mapping sau khi kiểm tra POM, dependency graph và khả năng tái lập. Trong nhiều thư viện nội bộ, dùng version cụ thể và lockfile/quy trình phát hành rõ ràng đã là lựa chọn đơn giản, đáng tin cậy.

## 11. Chọn đúng Nexus hosted và chính sách version

Nexus hosted có thể cấu hình **version policy** (release/snapshot/mixed) và **deployment policy** (đặc biệt cấm redeploy release). Logic trong Gradle chỉ chọn URL, còn Nexus quyết định artifact có được chấp nhận hay không.

| Version | Đích ví dụ | Ý nghĩa |
|---|---|---|
| `1.2.0-SNAPSHOT` | `maven-snapshots` | Bản phát triển, có thể publish nhiều lần theo chính sách |
| `1.2.0` | `maven-releases` | Release có GAV ổn định, thường bất biến |
| `1.2.1` | `maven-releases` | Version mới thay vì ghi đè `1.2.0` |

Đừng gửi publication tới `maven-public` (group) hoặc `maven-central-proxy` (proxy). Đối với download, group phục vụ Maven/Gradle client; đối với upload, dùng hosted cụ thể có phân quyền phù hợp.

Nếu khai báo **hai remote repositories cùng lúc** trong `publishing.repositories`, chạy task `publish` sẽ gửi publication tới mọi remote đã cấu hình. Muốn một version chỉ lên một đích, nên có điều kiện chọn một URL như phần 4, hoặc chạy task cụ thể với thiết kế CI đủ rõ ràng.

## 12. Bảo vệ thông tin xác thực

Cấp `NEXUS_USER` và `NEXUS_PASSWORD` bằng secret manager khi CI chạy. Không commit secret vào `build.gradle`, `gradle.properties` trong repository hoặc logs. Các biến môi trường vẫn có thể bị lộ qua debug/process có quyền, nên giới hạn phạm vi runner và không in giá trị ra màn hình.

Ví dụ kiểm tra release, **chỉ là lệnh để người học chạy trong lab có quyền**:

~~~bash
./gradlew -PpublishVersion=1.2.0 clean check \
  publishMavenJavaPublicationToNexusRepository
~~~

Tài khoản đọc `maven-public` nên tách khỏi tài khoản publish hosted. Với release quan trọng, CI chỉ cấp publisher secret cho nhánh/tag đã được phê duyệt, sau các quality/security gates.

### 12.1. Dùng named credentials của Gradle

Ngoài `providers.environmentVariable`, Gradle hỗ trợ cách dựa trên repository name:

~~~kotlin
import org.gradle.api.credentials.PasswordCredentials

publishing {
    repositories {
        maven {
            name = "nexus"
            url = uri("https://nexus.example.org/repository/maven-releases/")
            credentials(PasswordCredentials::class)
        }
    }
}
~~~

Khi đó tên Gradle repository `nexus` gợi ý các Gradle properties:

~~~text
nexusUsername
nexusPassword
~~~

Một cách cấp bằng môi trường CI:

~~~text
ORG_GRADLE_PROJECT_nexusUsername = tài khoản publish
ORG_GRADLE_PROJECT_nexusPassword = secret/token
~~~

Không đưa giá trị thật vào file chia sẻ. Lưu ý `nexusUsername` là **Gradle property theo repo name**, khác `<server><id>` của Maven `settings.xml`; hai hệ công cụ không sử dụng chung một quy tắc ánh xạ credentials.

## 13. Task của plugin và cách kiểm tra trước publish

Tên task liên quan đến publication `mavenJava` và repository `nexus`:

| Task | Mục đích |
|---|---|
| `generatePomFileForMavenJavaPublication` | Sinh POM nhưng không upload |
| `generateMetadataFileForMavenJavaPublication` | Sinh Gradle Module Metadata khi áp dụng |
| `publishMavenJavaPublicationToMavenLocal` | Chép một publication vào local Maven repository |
| `publishToMavenLocal` | Chép mọi publication vào local Maven repository |
| `publishMavenJavaPublicationToNexusRepository` | Gửi đúng publication vào Gradle repo tên `nexus` |
| `publish` | Gửi mọi publication tới mọi publishing repository đã khai báo |

Lệnh kiểm tra lý thuyết:

~~~bash
./gradlew tasks --all
./gradlew generatePomFileForMavenJavaPublication

# Kiểm tra POM được tạo:
# build/publications/mavenJava/pom-default.xml
~~~

Nếu POM thiếu dependency hoặc có GAV sai, hãy sửa trước khi upload. `publishToMavenLocal` có thể được dùng để thử consumer cục bộ:

~~~bash
./gradlew clean check publishToMavenLocal
~~~

Task này **không upload lên Nexus**. Ngoài ra, `publishToMavenLocal` thường không tạo file checksum giống remote publish; không dùng local test để suy luận mọi asset/checksum ở hosted sẽ giống hệt.

**Điểm quan trọng cho CI:** `publish` tự xử lý artifact cần publish nhưng không bảo đảm đã chạy đầy đủ unit test, SCA hoặc quality gates. Nên chạy `check` và những bước kiểm soát cần thiết trước publish.

## 14. CI/CD: từ xác minh đến phát hành

Một pipeline Gradle/Nexus có thể gồm:

~~~mermaid
flowchart TD
  A["Checkout + Gradle Wrapper"] --> B["Build, unit test, check"]
  B --> C["Tạo/kiểm tra POM và metadata"]
  C --> D{"Security / policy gate đạt?"}
  D -->|Không| X["Dừng, sửa dependency / policy"]
  D -->|Có| E["Inject publish credentials"]
  E --> F["publishMavenJavaPublicationToNexusRepository"]
  F --> G["Xác minh hosted assets và GAV"]
  G --> H["Consumer tải lại qua Nexus group"]
~~~

Pseudo CI (mô tả logic, không phải YAML chạy trực tiếp trong GitLab/GitHub/Jenkins):

~~~yaml
jobs:
  verify:
    commands:
      - "./gradlew clean check"
      - "./gradlew generatePomFileForMavenJavaPublication"
      - "review POM and dependency metadata"
  publish:
    requires: ["verify", "policy_gate"]
    secrets: ["NEXUS_USER", "NEXUS_PASSWORD"]
    commands:
      - "./gradlew -PpublishVersion=1.2.0 publishMavenJavaPublicationToNexusRepository"
  smoke_test:
    requires: ["publish"]
    commands:
      - "resolve com.acme.billing:billing-sdk:1.2.0 in clean consumer"
~~~

Khi tích hợp Sonatype Lifecycle/Repository Firewall, các policy check có vai trò khác với quản lý hosted/proxy/group của Nexus. Một artifact được upload thành công không mặc nhiên chứng minh các dependency đều an toàn.

### 14.1. Kiểm chứng sau publish

Dùng Nexus UI `Browse/Search` hoặc REST `Components/Assets` để tìm:

~~~text
Nexus hosted: maven-releases
Component:    com.acme.billing:billing-sdk:1.2.0
Expected:
  billing-sdk-1.2.0.pom
  billing-sdk-1.2.0.jar
  billing-sdk-1.2.0-sources.jar   # nếu bật sources
  billing-sdk-1.2.0-javadoc.jar   # nếu bật Javadoc
  billing-sdk-1.2.0.module        # nếu phát Gradle metadata
~~~

Sau đó thử consumer Gradle khác:

~~~kotlin
repositories {
    maven {
        url = uri("https://nexus.example.org/repository/maven-public/")
    }
}
dependencies {
    implementation("com.acme.billing:billing-sdk:1.2.0")
}
~~~

Ví dụ consumer giả định group được phép đọc không cần credential. Nếu Nexus group bảo vệ bằng xác thực, consumer phải cấu hình account **read-only**. Dùng project/cache riêng khi cần chứng minh remote fetch; kết quả thành công khi cache local đã có artifact không đủ chứng minh hosted/group đang hoạt động.

## 15. Xử lý sự cố MavenPublication

| Triệu chứng | Nguyên nhân thường gặp | Kiểm tra ưu tiên |
|---|---|---|
| `SoftwareComponent with name 'java' not found` | Thiếu Java/Java Library plugin hoặc component không tồn tại | `plugins` và loại project |
| `create<MavenPublication>` lỗi trong `build.gradle` | Cú pháp Kotlin áp vào Groovy DSL | Dùng `mavenJava(MavenPublication)` |
| `mavenJava(MavenPublication)` lỗi trong Kotlin DSL | Cú pháp Groovy áp vào Kotlin | Dùng `create<MavenPublication>("mavenJava")` |
| Không có task `publish...ToNexusRepository` | Tên publication/repository không đúng | `./gradlew tasks --all` |
| Nexus HTTP `401` | Credential thiếu/sai, token hết hạn, proxy auth | Kiểm tra secret có được cấp cho runner |
| Nexus HTTP `403` | Tài khoản thiếu privilege publish | Đối chiếu RBAC Nexus trên hosted |
| Nexus HTTP `400` | Version không đúng policy hoặc request không hợp lệ | Version `-SNAPSHOT` và URL đích |
| Deploy release trùng GAV | Hosted cấm redeploy | Chọn version mới; kiểm tra trạng thái bản cũ |
| HTTP `405` hoặc method bị chặn | Trỏ group/proxy hoặc reverse proxy cấu hình sai | Đối chiếu target hosted URL |
| Gradle `PKIX` / TLS lỗi | JVM không tin CA/certificate | Cấu hình truststore/TLS đúng |
| Chỉ POM/JAR, không có sources | Không bật/không attach sources | `withSourcesJar()`, Gradle task |
| POM thiếu dependencies | Publish artifact thủ công không mang java component metadata | `from(components["java"])`, `api`/`implementation` |
| Duplicate artifact classifier | Sources/Javadoc được attach hai lần | Bỏ cấu hình `artifact(...)` trùng |
| Nexus upload thành công nhưng consumer lỗi | Group membership, quyền, cache, POM, GAV sai | Thử hosted trực tiếp, sau đó group |
| Upload timeout/5xx | Nexus không ready, storage, proxy, mạng | Log Nexus, HTTP status, blob store và CI timeout |

### 15.1. Quy trình điều tra theo thứ tự

1. **Xác minh Gradle Wrapper:** xem `./gradlew --version` để chắc chắn toolchain đúng bản của project.
2. **Xác minh plugin và publication:** `java-library` hoặc plugin tương ứng đã tạo component; POM sinh ra ở đúng task.
3. **Xác minh GAV và metadata:** đọc `build/publications/mavenJava/pom-default.xml` và phiên bản đã resolve.
4. **Xác minh đích upload:** URL là Maven hosted, release/SNAPSHOT đúng version policy.
5. **Xác minh danh tính:** CI có publisher credential, quyền upload tại repository chính xác, chứng chỉ TLS hợp lệ.
6. **Đọc status và logs:** phân biệt 401/403 với 400 do redeploy/version hoặc 5xx do hạ tầng.
7. **Xác minh artifact và client:** Nexus có đủ assets và consumer dùng đúng group, credential, phiên bản.
8. **Thử lại có kiểm soát:** không ghi đè release tồn tại hoặc xóa asset nếu chưa biết trạng thái upload và có phương án khôi phục.

## 16. Bài thực hành có kiểm chứng

**Bối cảnh:** tạo thư viện `com.acme.training:gradle-publish-demo:0.1.0-SNAPSHOT` trên Nexus lab, có hosted snapshots/releases và account đủ quyền. Các lệnh bên dưới là thao tác **cho người học thực hiện trong môi trường lab**, không phải yêu cầu chạy trong bước biên soạn bài.

### Bài A — Tạo publication và thử local

1. Bật `java-library` và `maven-publish`.
2. Đặt group, artifactId, version và `from(components["java"])`.
3. Bật `withSourcesJar()`; tùy chọn thêm Javadoc.
4. Chạy:

~~~bash
./gradlew clean check
./gradlew generatePomFileForMavenJavaPublication
./gradlew publishToMavenLocal
~~~

5. Đọc POM và các asset dưới local Maven repository; giải thích vì sao `publishToMavenLocal` chưa gửi dữ liệu lên Nexus.

### Bài B — Publish SNAPSHOT lên hosted

1. Đặt `-PpublishVersion=0.1.0-SNAPSHOT`.
2. Xác nhận URL đích trong cấu hình Gradle là `maven-snapshots`.
3. Cấp secrets cho CI/lab và chạy task publication cụ thể:

~~~bash
./gradlew -PpublishVersion=0.1.0-SNAPSHOT \
  publishMavenJavaPublicationToNexusRepository
~~~

4. Kiểm tra component và các assets bằng Nexus UI/API. Nếu dùng SNAPSHOT timestamped, tra metadata và đường dẫn thực, không tự đoán filename.
5. Dùng Maven/Gradle consumer khác tải đúng GAV qua group `maven-public`.

### Bài C — Release và nguyên tắc bất biến

1. Chọn version lab chưa tồn tại, ví dụ `0.1.0`.
2. Đảm bảo host đích là `maven-releases`, chạy `check`, sau đó publish.
3. Xác minh POM/JAR/source qua Nexus; kiểm tra người dùng read-only tải được.
4. Giải thích vì sao redeploy cùng version có thể bị Nexus từ chối. Không thử phá chính sách bất biến trong kho production.

### Bài D — Tìm nguyên nhân lỗi có chủ đích

| Thay đổi giả định | Điều cần chẩn đoán |
|---|---|
| Bỏ `java-library` nhưng giữ `components["java"]` | Thiếu software component |
| Đổi tên publishing repo từ `nexus` thành `internalRepo` | Tên task publish thay đổi |
| Version là `-SNAPSHOT` nhưng đích URL là releases | Version policy có thể từ chối |
| Không truyền `NEXUS_PASSWORD` | Lỗi credential hoặc 401 |
| Thêm sources JAR trùng với `withSourcesJar()` | Trùng classifier/extension |
| Chạy `publish` khi khai báo cả snapshots và releases URL | Có nguy cơ gửi publication tới cả hai |

### Tiêu chí PASS

Bài thực hành **PASS** khi người học giải thích được cấu trúc MavenPublication; tạo POM và JAR với GAV đúng; bảo vệ credentials; publish vào đúng hosted; chứng minh consumer đọc lại artifact; và phân biệt lỗi Gradle DSL, policy của Nexus, credential và metadata.

## 17. Câu hỏi tự kiểm tra

1. **`MavenPublication` tạo ra cái gì?** Mô hình publication gồm tọa độ GAV, artifacts, POM/metadata và quy tắc công bố.
2. **Vì sao cần `from(components["java"])`?** Đưa artifact cùng dependency metadata của Java component vào publication.
3. **Tên `mavenJava` có phải tên repository Nexus không?** Không, đó là tên publication trong Gradle.
4. **Tên `nexus` trong `publishing.repositories` dùng làm gì?** Đặt tên publishing repository và là phần của task publish.
5. **Muốn publish releases nên dùng URL nào?** Maven hosted releases, không dùng Maven group/proxy.
6. **Muốn thêm sources mà không tự viết task?** Dùng `java { withSourcesJar() }`.
7. **GAV mặc định lấy từ đâu?** `project.group`, `project.name` và `project.version`.
8. **`publishToMavenLocal` có gửi file lên Nexus không?** Không, nó ghi Maven local repository.
9. **Nếu dự án là BOM, dùng component nào?** `javaPlatform` của plugin `java-platform`.
10. **Chỉ chạy `publish` có đảm bảo tests hoàn tất không?** Không mặc định; phải điều phối `check` và quality/security gate riêng.
11. **Phát hành release cùng GAV lần hai bị từ chối thì làm gì?** Xem deployment policy, đối chiếu trạng thái và dùng version mới theo quy trình.
12. **Vì sao POM khác `.module`?** Gradle Module Metadata có thể lưu thông tin variants phong phú hơn Maven POM.

## Tài liệu tham khảo chính thức

- [Gradle – The Maven Publish Plugin](https://docs.gradle.org/current/userguide/publishing_maven.html): publication, POM, dependencies và publishing repository.
- [Gradle – Maven Publish Plugin Tasks](https://docs.gradle.org/current/userguide/maven_plugin.html): quy tắc sinh task và `publishToMavenLocal`.
- [Gradle – MavenPublication API](https://docs.gradle.org/current/javadoc/org/gradle/api/publish/maven/MavenPublication.html): `from(...)`, `artifact(...)`, `pom`.
- [Gradle – Publishing Overview](https://docs.gradle.org/current/userguide/publishing_overview.html): component, publication, repository.
- [Gradle – Supported Repository Protocols](https://docs.gradle.org/current/userguide/supported_repository_protocols.html): HTTP(S) và authentication.
- [Gradle – Securing Repositories](https://docs.gradle.org/current/userguide/securing_repositories.html): secure credentials và Gradle properties.
- [Gradle – Java Library Plugin](https://docs.gradle.org/current/userguide/java_library_plugin.html): `api`/`implementation` và component.
- [Gradle – Java Platform Plugin](https://docs.gradle.org/current/userguide/java_platform_plugin.html): publish BOM bằng `javaPlatform`.
- [Gradle – Publishing Customization](https://docs.gradle.org/current/userguide/publishing_customization.html): variants, sources và Javadoc.
- [Sonatype Nexus Repository – Maven Repositories](https://help.sonatype.com/en/maven-repositories.html): Nexus Maven hosted, proxy, group và Maven clients.

*Đường dẫn, hostname, GAV, version và secrets trong bài là ví dụ. Khi áp dụng thật, kiểm tra phiên bản Gradle Wrapper, Nexus edition, chính sách publish/retention và RBAC của tổ chức.*
