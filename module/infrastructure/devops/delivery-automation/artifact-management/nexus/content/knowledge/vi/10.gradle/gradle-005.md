# Khai báo tọa độ, thành phần Java và thông tin POM

> **Chương:** Gradle. **Học phần:** `DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS` — vận hành Sonatype Nexus Repository để quản lý và phân phối artifact trong chuỗi build/phát hành. Bài này tập trung vào cách Gradle tạo một Maven publication cho thư viện Java, ghi metadata trong POM và xuất bản đúng hosted repository của Nexus.

## 1. Bài toán: từ mã nguồn Gradle đến thư viện dùng lại được

Một nhóm phát triển thư viện `pricing-core` với Gradle. Dịch vụ `order-service` viết bằng Maven và `checkout-service` viết bằng Gradle cùng cần dùng thư viện ở phiên bản `1.4.2`. Nếu chỉ đưa file JAR lên một thư mục chia sẻ, các nhóm khác không biết chính xác **tọa độ artifact**, thư viện phụ thuộc vào những package nào, version nào đã được kiểm thử hay JAR này tương ứng commit nào.

Với **plugin `maven-publish`** và một **Java software component**, Gradle có thể đóng gói JAR, tạo POM chứa định danh/metadata và các dependency liên quan, rồi publish thành một Maven module vào **Nexus Maven hosted**. Consumer dùng Maven hoặc Gradle khai báo tọa độ để tải qua **Nexus Maven group**.

Kết quả học tập:

1. Đặt đúng tọa độ **groupId:artifactId:version** (GAV), tránh đụng tên giữa các module.
2. Hiểu vai trò của `java-library`, `components["java"]` và `MavenPublication`.
3. Tạo một `build.gradle.kts` khai báo metadata POM: tên, mô tả, URL, giấy phép, nhóm phát triển và nguồn mã.
4. Đọc POM được tạo và kiểm tra cách `api`, `implementation`, `runtimeOnly` được thể hiện.
5. Phân biệt kho **đọc dependency** và kho **publish**, xử lý release/snapshot, xác thực CI/CD và bảo vệ artifact.

Ví dụ dưới đây dùng tên miền `nexus.example.internal`, namespace `com.acme` và đường dẫn Git giả định để minh họa. Hãy thay bằng dữ liệu thực tế, đồng thời tra tính năng/phiên bản Gradle và Sonatype Nexus Repository đang vận hành.

## 2. Ba lớp cần khai báo: tọa độ, component và POM

Một thư viện Java có ba phần độc lập nhưng liên quan:

| Lớp | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Tọa độ Maven (GAV)** | Danh tính duy nhất để consumer khai báo dependency | `com.acme:pricing-core:1.4.2` |
| **Component Java** | Tập artifact/variant và dependency được Gradle chọn để phát hành | `from(components["java"])` |
| **POM metadata** | XML mô tả dự án, dependency và thông tin phục vụ consumer/hệ thống quản trị | `pricing-core-1.4.2.pom` |

```mermaid
flowchart LR
    SRC["Source + build.gradle.kts"] --> JAVA["java-library: Java component"]
    JAVA --> PUB["maven-publish: MavenPublication"]
    GAV["groupId / artifactId / version"] --> PUB
    POM["pom { metadata }"] --> PUB
    PUB --> N["Nexus Maven hosted"]
    N --> GR["Nexus Maven group"]
    GR --> C["Maven / Gradle consumer"]
```

Điểm quan trọng: **tọa độ đặt tên cho module**, **component xác định nội dung được xuất bản**, **POM nói cho client biết module này là gì và cần phụ thuộc nào**. Có tọa độ đúng nhưng thiếu component có thể khiến publication không có JAR; có JAR nhưng POM sai dependency sẽ khiến consumer compile/runtime lỗi.

## 3. Tọa độ Maven: groupId, artifactId và version

### 3.1. Gradle lấy giá trị mặc định từ đâu?

Gradle `maven-publish` ánh xạ các thuộc tính:

| Trường POM | Giá trị mặc định từ Gradle | Có thể ghi đè |
| --- | --- | --- |
| `groupId` | Thuộc tính project `group` | `MavenPublication.groupId` |
| `artifactId` | Tên project `project.name` | `MavenPublication.artifactId` |
| `version` | Thuộc tính project `version` | `MavenPublication.version` |

Ví dụ trong `build.gradle.kts`:

```kotlin
group = "com.acme"
version = "1.4.2"

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            groupId = project.group.toString()
            artifactId = "pricing-core"
            version = project.version.toString()
            from(components["java"])
        }
    }
}
```

Đây là **đoạn trích** cần được đặt trong project đã áp dụng `java-library` và `maven-publish`. Khi đó tên project có thể là `pricing` nhưng artifact đã xuất bản vẫn tên `pricing-core` nhờ ghi đè `artifactId`.

Maven lưu module theo đường dẫn tương ứng tọa độ:

```text
com.acme:pricing-core:1.4.2
          |
          v
<repository-root>/com/acme/pricing-core/1.4.2/
    pricing-core-1.4.2.jar
    pricing-core-1.4.2.pom
    pricing-core-1.4.2.module       # khi Gradle Module Metadata được publish
    pricing-core-1.4.2-sources.jar  # nếu bật withSourcesJar()
    pricing-core-1.4.2-javadoc.jar  # nếu bật withJavadocJar()
```

Đường dẫn trên là **cách tổ chức Maven repository**, không phải cấu trúc vật lý bên trong Nexus blob store. Nexus quản lý cách lưu bytes thực tế. Các checksum và metadata bổ trợ có thể xuất hiện tùy publisher/repository.

### 3.2. Quy tắc đặt tọa độ

- `groupId` đại diện namespace của nhóm/sản phẩm, thường dùng tên miền đảo ngược như `com.acme.platform`; thống nhất theo chủ sở hữu.
- `artifactId` mô tả một thư viện/module, nên ngắn gọn và ổn định như `pricing-core`.
- `version` phải phản ánh vòng đời. `1.4.2` là release ổn định; `1.5.0-SNAPSHOT` là bản phát triển có thể thay đổi theo quy trình snapshot.
- Hai dự án khác nhau **không được vô tình dùng cùng GAV** để publish hai nội dung khác nhau. Nếu nội dung đã phát hành thay đổi, hãy tăng version.
- Khi dự án multi-module, mỗi module phát hành phải có `artifactId` riêng; sử dụng cùng `groupId` và `version` có thể hợp lý nhưng cần tránh trùng GAV.

Đối với release Maven trong Nexus, nên dùng **Deployment Policy = Disable redeploy** để tránh ghi đè một GAV. Với snapshot, cần policy riêng tương thích cơ chế Maven timestamped snapshots và retention. Không coi Docker tag, npm version hay Maven snapshot có cùng thuộc tính bất biến như một Maven release được bảo vệ.

## 4. Java software component: vì sao phải dùng from(components["java"])?

Gradle **`java-library`** tạo thành phần Java gồm output chính và các variant để client phân giải. Khi dùng **`maven-publish`**, lệnh `from(components["java"])` khai báo rằng publication lấy **JAR và dependency metadata** của chính component Java đó.

```kotlin
plugins {
    `java-library`
    `maven-publish`
}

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
```

Khi dùng cách này, publication thông thường bao gồm:

1. **Main JAR** chứa classes/resource của Java library.
2. **Sources JAR** nếu bật `withSourcesJar()`.
3. **Javadoc JAR** nếu bật `withJavadocJar()`.
4. **POM** do Gradle sinh, có tọa độ và dependency phù hợp.
5. **Gradle Module Metadata** (`.module`) chứa thêm thông tin variant khi được publish theo mặc định.

**Không cần thêm `artifact(tasks.jar)` chỉ để có JAR** khi đã `from(components["java"])`. Nếu thay bằng xuất bản file JAR thủ công mà bỏ component, POM có thể mất dependency transitive hoặc metadata variant cần thiết. Với thư viện Kotlin/JVM, Android hay Java Platform/BOM, component và plugin tạo component có thể khác; không gán `components["java"]` cho mọi loại project một cách máy móc.

## 5. Cấu hình Kotlin DSL hoàn chỉnh để publish thư viện Java

Ví dụ `build.gradle.kts` dưới đây gồm phần đọc dependency qua **Maven group**, định nghĩa Java component, metadata POM và đường **publish vào Maven hosted**. Maven 2 hosted repository của Nexus có thể phục vụ artifact từ Gradle.

```kotlin
plugins {
    `java-library`
    `maven-publish`
}

group = "com.acme"
version = "1.4.2"

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
    withSourcesJar()
    withJavadocJar()
}

// Dùng Maven group để resolve phụ thuộc của chính thư viện.
repositories {
    maven {
        name = "nexusPublic"
        url = uri("https://nexus.example.internal/repository/maven-public/")
        credentials {
            username = providers.environmentVariable("NEXUS_READ_USER").orNull
            password = providers.environmentVariable("NEXUS_READ_TOKEN").orNull
        }
    }
}

dependencies {
    // API public của thư viện dùng SLF4J.
    api("org.slf4j:slf4j-api:2.0.16")

    // Thư viện dùng Jackson bên trong implementation.
    implementation("com.fasterxml.jackson.core:jackson-databind:2.17.2")

    // Test dependency không nên xuất hiện trong POM production.
    testImplementation("org.junit.jupiter:junit-jupiter:5.11.0")
}

tasks.test {
    useJUnitPlatform()
}

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            groupId = project.group.toString()
            artifactId = "pricing-core"
            version = project.version.toString()

            // Xuất bản JAR và metadata dependency của Java component.
            from(components["java"])

            pom {
                name.set("Pricing Core")
                description.set("Thu vien quy tac tinh gia dung chung")
                url.set("https://git.example.internal/platform/pricing-core")
                licenses {
                    license {
                        name.set("Proprietary")
                        url.set("https://git.example.internal/policies/software-license")
                        distribution.set("repo")
                    }
                }
                developers {
                    developer {
                        id.set("platform-team")
                        name.set("Platform Team")
                    }
                }
                scm {
                    url.set("https://git.example.internal/platform/pricing-core")
                    connection.set(
                        "scm:git:https://git.example.internal/platform/pricing-core.git"
                    )
                }
            }
        }
    }

    // Đích publish là hosted; không publish vào group đọc.
    repositories {
        maven {
            name = "nexus"
            url = uri(
                if (project.version.toString().endsWith("-SNAPSHOT")) {
                    "https://nexus.example.internal/repository/maven-snapshots/"
                } else {
                    "https://nexus.example.internal/repository/maven-releases/"
                }
            )
            credentials {
                username = providers.environmentVariable("NEXUS_PUBLISH_USER").orNull
                password = providers.environmentVariable("NEXUS_PUBLISH_TOKEN").orNull
            }
        }
    }
}
```

**Trước khi chạy thực tế:** tạo Maven hosted `maven-releases` với version policy Release, `maven-snapshots` với policy Snapshot, và group `maven-public` có các member/proxy phù hợp. Thêm TLS/CA, quyền read/publish và cấp biến môi trường bí mật. Nếu repository đọc cho anonymous, có thể bỏ khối `credentials` đọc; nếu policy yêu cầu login, tài khoản đọc phải có quyền phù hợp. Các URL Git và trang license đều là placeholder cần thay theo quyền sở hữu thực tế; không tuyên bố mã nội bộ có giấy phép `Apache-2.0` nếu không đúng.

Các version của SLF4J, Jackson và JUnit ở ví dụ là **version minh họa để giải thích POM**, không phải khuyến cáo cập nhật thư viện hiện hành. Khi dùng production cần kiểm tra security advisory, khả năng tương thích và chính sách dependency của tổ chức.

### 5.1. Đọc và publish là hai cấu hình khác nhau

| Khối trong Gradle | Luồng dữ liệu | Repository của Nexus | Danh tính nên dùng |
| --- | --- | --- | --- |
| `repositories { ... }` | Đọc dependency để biên dịch/test | `maven-public` (group) | `NEXUS_READ_USER` / token chỉ đọc |
| `publishing.repositories { ... }` | Ghi artifact khi publish | `maven-releases` hoặc `maven-snapshots` (hosted) | `NEXUS_PUBLISH_USER` / token chỉ ghi vào phạm vi đã giao |
| `publishing.publications { ... }` | Xác định **cái gì** được publish | GAV + JAR/POM/metadata | Không tự cấp quyền |
| `pluginManagement.repositories` trong `settings.gradle.kts` | Đọc plugin bên ngoài từ nguồn plugin | Repo/plugin proxy tương ứng, nếu có | Theo chính sách plugin của tổ chức |

Một dự án có thể sử dụng Gradle settings-level `dependencyResolutionManagement` để quản lý repository đọc tập trung thay vì `repositories` ở build script. Khi dùng `RepositoriesMode.FAIL_ON_PROJECT_REPOS`, cần **bỏ repository đọc trong project** để tránh lỗi cấu hình do khai báo trùng vị trí.

## 6. POM được sinh ra gồm những gì?

POM là XML chuẩn Maven. Dựa trên cấu hình ở trên, phần nội dung quan trọng của file sinh ra sẽ có cấu trúc **đại ý** như sau (Gradle có thể thêm marker metadata, thứ tự và các phần tử khác):

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0">
  <modelVersion>4.0.0</modelVersion>
  <groupId>com.acme</groupId>
  <artifactId>pricing-core</artifactId>
  <version>1.4.2</version>
  <name>Pricing Core</name>
  <description>Thu vien quy tac tinh gia dung chung</description>
  <url>https://git.example.internal/platform/pricing-core</url>
  <licenses>
    <license>
      <name>Proprietary</name>
      <url>https://git.example.internal/policies/software-license</url>
    </license>
  </licenses>
  <developers>
    <developer><id>platform-team</id><name>Platform Team</name></developer>
  </developers>
  <dependencies>
    <dependency>
      <groupId>org.slf4j</groupId>
      <artifactId>slf4j-api</artifactId>
      <version>2.0.16</version>
      <scope>compile</scope>
    </dependency>
    <dependency>
      <groupId>com.fasterxml.jackson.core</groupId>
      <artifactId>jackson-databind</artifactId>
      <version>2.17.2</version>
      <scope>runtime</scope>
    </dependency>
  </dependencies>
</project>
```

Đây là XML **rút gọn để học cách đọc POM**, không phải file thật đã được Gradle chạy sinh trong nhiệm vụ viết bài. Khi nghiệm thu phải mở file generated thực tế vì nội dung có thể khác theo plugin, version mapping, dependency constraints và loại component.

### 6.1. Mapping dependency sang Maven scope

Khi project dùng `java-library` và publish từ `components["java"]`:

| Khai báo Gradle | Có mặt trong POM? | Scope Maven điển hình | Ý nghĩa với consumer |
| --- | --- | --- | --- |
| `api("...")` | Có | `compile` | Thư viện cần để biên dịch code dùng public API |
| `implementation("...")` | Có | `runtime` | Dependency nội bộ, vẫn cần ở runtime nhưng không mở rộng compile API |
| `runtimeOnly("...")` | Có | `runtime` | Cần chạy ứng dụng nhưng không cần ở compile |
| `testImplementation("...")` | Không đưa vào POM của main Java publication | — | Dependency dùng cho test của thư viện |
| `compileOnly("...")` | Thường không publish làm runtime dependency | — | Phụ thuộc chỉ cần lúc compile, không bảo đảm consumer có |
| `compileOnlyApi("...")` | Trường hợp đặc biệt | Cần xem metadata được Gradle phát hành | API consumer cần kiểu nhưng không cần runtime; kiểm tra Gradle Module Metadata/POM thực |

Không sửa trực tiếp XML trong kho Nexus khi scope không đúng; hãy sửa cách khai báo dependency trong `build.gradle.kts` và phát hành phiên bản mới. Với dependency có public type (ví dụ một interface trả về `org.slf4j.Logger`), xem xét `api`; dependency chỉ được dùng trong thân phương thức nên thường là `implementation`.

### 6.2. Metadata pháp lý và truy vết

POM nên phản ánh thông tin thật:

- `name` và `description`: mô tả dễ hiểu cho consumer.
- `url`: trang tài liệu/repository của thư viện, có thể là URL Git nội bộ.
- `licenses`: đúng giấy phép áp dụng thực tế; không tự chọn một license chỉ để đầy trường.
- `developers`, `organization` (nếu sử dụng): nhóm chịu trách nhiệm bảo trì.
- `scm`: URL và connection đến nguồn mã; giúp đối chiếu release với commit/tag trong hệ thống kiểm toán.

Các field này **không tự chứng minh** nguồn gốc, tính toàn vẹn hoặc tình trạng bảo mật. Pipeline nên lưu commit, build ID, checksum, SBOM/chữ ký nếu chính sách yêu cầu. POM chứa thông tin mô tả và dependency; artifact được upload phải được Nexus bảo vệ bằng phân quyền và chính sách phù hợp.

## 7. Gradle Module Metadata và khả năng tương thích với Maven

Gradle mặc định publish **`.module` (Gradle Module Metadata)** cùng POM khi dùng `maven-publish`. File này biểu đạt rich version constraints, variants, capabilities và nhiều thông tin mà Maven POM không thể biểu diễn đủ. POM có thể chứa marker cho Gradle biết có module metadata; Maven vẫn đọc POM theo chuẩn Maven.

| Consumer | Thông tin thường sử dụng | Điều cần kiểm thử |
| --- | --- | --- |
| Maven | `.pom` và JAR/classifier | Dependency scopes, version, source/Javadoc được publish |
| Gradle | Có thể ưu tiên `.module`, fallback sang POM theo metadataSources | Variant, API/runtime dependency và khả năng phân giải |
| Hệ thống quản trị artifact Nexus | POM, binary, metadata và checksum/asset | Định danh GAV, upload đầy đủ, quyền download |

Nếu Gradle báo **POM metadata warnings**, thường có thông tin Gradle variant không thể chuyển hoàn chỉnh sang Maven POM. Đọc cảnh báo và kiểm thử consumer Maven trước khi quyết định; **không che toàn bộ warning bằng `suppressAllPomMetadataWarnings()`** chỉ để pipeline xanh. Trường hợp cần thực sự bỏ `.module` vì giới hạn repository/consumer, Gradle có cách tắt task `GenerateModuleMetadata` nhưng phải đánh giá tác động tới Gradle consumers.

## 8. Version mapping: publish version đã khai báo hay đã resolve?

Theo Gradle, mặc định publication dùng **declared versions** từ `dependencies`. Nếu project dùng dynamic versions, rule thay version hoặc dependency locking, phiên bản thực tế đã resolve có thể khác version ghi trong POM. Khi muốn POM phản ánh kết quả resolution, cấu hình `versionMapping`:

```kotlin
publishing {
    publications {
        named<MavenPublication>("mavenJava") {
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
```

Đây là **đoạn bổ sung** vào publication `mavenJava` đã tạo, không phải một publication thứ hai. Cách này có thể khiến publish cần chạy dependency resolution và truy cập repository từ CI, vì vậy phải có quyền đọc Nexus và môi trường test phù hợp.

Đối với release cần khả năng tái lập, ưu tiên **pin version**, áp dụng dependency locking khi phù hợp và ghi lại tập dependency được kiểm thử. Không sử dụng `1.+` hay `latest.release` chỉ vì Gradle có thể resolve được tại thời điểm publish.

## 9. Hướng dẫn Groovy DSL cho dự án dùng build.gradle

Nếu dự án đang sử dụng `build.gradle` (Groovy), ý tưởng giống Kotlin DSL:

```groovy
plugins {
    id 'java-library'
    id 'maven-publish'
}

group = 'com.acme'
version = '1.4.2'

java {
    withSourcesJar()
    withJavadocJar()
}

publishing {
    publications {
        mavenJava(MavenPublication) {
            groupId = 'com.acme'
            artifactId = 'pricing-core'
            version = project.version
            from components.java

            pom {
                name = 'Pricing Core'
                description = 'Thu vien quy tac tinh gia dung chung'
                url = 'https://git.example.internal/platform/pricing-core'
                licenses {
                    license {
                        name = 'Proprietary'
                        url = 'https://git.example.internal/policies/software-license'
                    }
                }
            }
        }
    }
    repositories {
        maven {
            name = 'nexus'
            url = uri(
                project.version.toString().endsWith('-SNAPSHOT')
                    ? 'https://nexus.example.internal/repository/maven-snapshots/'
                    : 'https://nexus.example.internal/repository/maven-releases/'
            )
            credentials {
                username = System.getenv('NEXUS_PUBLISH_USER')
                password = System.getenv('NEXUS_PUBLISH_TOKEN')
            }
        }
    }
}
```

Đây là ví dụ thứ hai để **đối chiếu cú pháp**, không cần áp dụng cả Kotlin và Groovy trong cùng project. Plugin `java-library` và `maven-publish` là plugin tích hợp Gradle; nếu dự án dùng plugin đặc thù để tạo component, tra component thực tế trước khi publish.

## 10. Chạy các task và đọc output trước khi đưa lên Nexus

Gradle tự sinh task cho mỗi `MavenPublication`. Với publication tên `mavenJava` và publishing repository tên `nexus`:

| Task/command | Tác dụng | Ghi chú |
| --- | --- | --- |
| `./gradlew tasks --all` | Liệt kê task tạo POM và publish | Dùng để xác định tên task trong project thật |
| `./gradlew clean test` | Build/kiểm thử trước khi publish | Chạy thêm check/lint/scan nếu có |
| `./gradlew generatePomFileForMavenJavaPublication` | Tạo `build/publications/mavenJava/pom-default.xml` | Kiểm tra GAV, scope, license, SCM, dependency |
| `./gradlew publishMavenJavaPublicationToMavenLocal` | Publish bản mẫu vào `~/.m2/repository` | Không upload lên Nexus |
| `./gradlew publishMavenJavaPublicationToNexusRepository` | Publish publication vào repository tên `nexus` | Sử dụng credential ghi và URL hosted |
| `./gradlew publish` | Publish tất cả publication đến mọi publishing repository được khai báo | Chỉ dùng khi đã hiểu phạm vi sẽ upload |

Trên Windows, dùng `gradlew.bat`. Các lệnh trên là **hướng dẫn cho bài lab**, không được thực thi tự động khi chỉ soạn tài liệu.

Ví dụ kiểm tra generated POM trên Linux:

```bash
./gradlew clean test generatePomFileForMavenJavaPublication

grep -E '<(groupId|artifactId|version|scope|name|description)>' \
  build/publications/mavenJava/pom-default.xml

./gradlew publishMavenJavaPublicationToMavenLocal
```

Mở **toàn bộ** POM (không chỉ grep) để xác nhận XML hợp lệ, dependency scopes, SCM, license và các trường bắt buộc. Khi dùng Maven local, kiểm tra `~/.m2/repository/com/acme/pricing-core/1.4.2/`. Local publish hữu ích để thử packaging nhưng **không kiểm chứng được Nexus RBAC, TLS hay policy redeploy**; cần một lần publish vào hosted lab.

### 10.1. Publish bản thử lên Nexus

Trước khi gọi publish, CI cung cấp `NEXUS_READ_USER`, `NEXUS_READ_TOKEN` và `NEXUS_PUBLISH_USER`, `NEXUS_PUBLISH_TOKEN` thông qua secret store. Người vận hành xác nhận đúng hosted, version policy, quyền và backup. Sau đó:

```bash
# Chỉ thực hiện trong lab hoặc pipeline đã được ủy quyền.
./gradlew --no-daemon clean test \
  publishMavenJavaPublicationToNexusRepository
```

Điều kiện mong đợi: `pricing-core:1.4.2` xuất hiện trong `maven-releases`; có JAR, POM, source/javadoc JAR và `.module` nếu tính năng tương ứng được bật. Dùng một consumer **Maven** và một consumer **Gradle** để tải lại đúng GAV, kiểm tra dependency và checksum. Thử publish lại cùng version dưới `Disable redeploy` phải bị từ chối; với thay đổi mã nguồn, nâng version để phát hành bản mới.

## 11. Consumer đọc từ Nexus group, không phải hosted dành cho publish

Một dự án Gradle khác có thể khai báo:

```kotlin
repositories {
    maven {
        url = uri("https://nexus.example.internal/repository/maven-public/")
        credentials {
            username = providers.environmentVariable("NEXUS_READ_USER").orNull
            password = providers.environmentVariable("NEXUS_READ_TOKEN").orNull
        }
    }
}

dependencies {
    implementation("com.acme:pricing-core:1.4.2")
}
```

Maven consumer thì khai báo:

```xml
<dependency>
  <groupId>com.acme</groupId>
  <artifactId>pricing-core</artifactId>
  <version>1.4.2</version>
</dependency>
```

Maven consumer có thể dùng mirror trong `settings.xml` để truy xuất `maven-public`. **Đừng coi việc Gradle publish thành công là đủ:** POM phải phục vụ đúng dependency cho Maven consumer, còn Gradle consumer phải hiểu đúng variants/module metadata. Trong dự án multi-module, cần kiểm tra nhiều artifact khác nhau có GAV duy nhất và dependency giữa các module đã được chuyển thành tọa độ đúng.

## 12. Các lỗi thường gặp và cách tìm nguyên nhân

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| `SoftwareComponent with name 'java' not found` | Chưa áp dụng `java`/`java-library`, component khác hoặc cấu hình quá sớm | Kiểm tra plugin/component trước `from(components["java"])` |
| JAR có nhưng POM không có dependency | Publish file JAR thủ công, thiếu `from(components["java"])` | Dùng component Java; kiểm tra generated POM |
| GAV không như mong đợi | `project.name` khác `artifactId`, `group`/`version` bị ghi đè | Kiểm tra `groupId`, `artifactId`, `version` tại publication và generated POM |
| Maven consumer thiếu thư viện lúc compile | `implementation` đã che dependency cần có trên public API | Đánh giá chuyển dependency phù hợp sang `api` |
| Maven consumer báo lỗi runtime | Dependency được khai báo `compileOnly` dù thực tế cần runtime, hoặc POM chưa phản ánh dependency | Kiểm tra `runtimeOnly`/`implementation`, POM scope, chạy integration test |
| Generated POM thiếu metadata SCM/license | Chưa khai báo `pom` hoặc block đặt sai publication | Kiểm tra `build/publications/mavenJava/pom-default.xml` |
| Gradle warning về metadata không map được sang POM | Rich Gradle variants/constraints khác khả năng biểu đạt của Maven | Kiểm tra consumer Maven và cấu hình publication; tránh suppress warning bừa |
| Publish báo `401` | Không gửi token hoặc token hết hạn | Kiểm tra môi trường CI, URL, cơ chế xác thực, không lộ token |
| Publish báo `403` | Có auth nhưng thiếu quyền add/edit vào hosted | Kiểm tra Nexus RBAC cho đúng repository |
| Publish báo `400` hoặc bị từ chối version | Publish release vào snapshot hosted hoặc redeploy bị cấm | Kiểm tra version policy, URL hosted và Deployment Policy |
| Consumer nhận `404` | Nhầm GAV, group thiếu hosted hoặc POM/JAR chưa publish | Kiểm tra Nexus Browse, group members, tọa độ và logs |
| `PKIX path building failed` | JVM không tin CA của Nexus hoặc TLS chain sai | Cấu hình JVM truststore/certificate chain; không tắt TLS validation |
| Task publish lên nhầm repository | Nhiều publishing repository và dùng task `publish` tổng hợp | Dùng task publication-to-repository rõ ràng; kiểm tra `publishing.repositories` |
| `.module` có nhưng Maven vẫn lỗi | Maven đọc POM, không đọc Gradle Module Metadata | Kiểm tra Maven scopes, version và dependency transitive |

Khi gặp lỗi, điều tra theo chuỗi: **build script → generated POM/component → task publish → TLS/credential → Nexus hosted/permissions → Nexus group → consumer**. Mỗi bước nên có bằng chứng log hoặc file output. Tránh dùng tài khoản quản trị Nexus cho CI chỉ để vượt lỗi publish.

## 13. Bài thực hành và tiêu chí nghiệm thu

**Bối cảnh lab:** Nexus có hosted `maven-releases` (Release, `Disable redeploy`), `maven-snapshots` (Snapshot), proxy Maven Central và `maven-public` group phục vụ consumer. Một thư viện Gradle sử dụng Java 17, hai dependency công khai cho API/implementation và một dự án Maven consumer.

Các bước:

1. Tạo `build.gradle.kts` với `java-library`, `maven-publish` và tọa độ `com.acme:pricing-core:1.4.2`.
2. Chọn `from(components["java"])`, bật sources/Javadoc JAR và thêm POM metadata phù hợp.
3. Khai báo một dependency `api` và một `implementation`, chạy Gradle generate POM.
4. Đối chiếu `groupId`, `artifactId`, `version`, `scope`, `name`, `licenses`, `scm` trong file POM.
5. Publish thử vào Maven local và kiểm tra file output dưới đường dẫn tương ứng GAV.
6. Cấp secret CI riêng cho read/publish, đưa publication vào hosted Nexus và kiểm tra artifact metadata.
7. Dùng Maven consumer tải qua group và Gradle consumer tải cùng phiên bản; thử biên dịch/chạy và so checksum.
8. Thử publish lại release với nội dung khác, xác nhận policy chống ghi đè; đổi sang version `1.4.3` để phát hành bản tiếp theo.

| Mã | Điều kiện PASS | Bằng chứng |
| --- | --- | --- |
| `GR-01` | GAV chính xác, không trùng module khác | Tọa độ trong build script và generated POM |
| `GR-02` | Java component đầy đủ | JAR, sources, Javadoc và publication từ `components["java"]` |
| `GR-03` | POM metadata có ý nghĩa, hợp lệ | POM XML mở được, name/description/license/SCM đúng |
| `GR-04` | Dependency mapping đúng | `api` là compile; `implementation` là runtime; test không vào POM |
| `GR-05` | Publish đích chính xác và đúng quyền | Nexus hosted có JAR/POM và log CI không lộ token |
| `GR-06` | Consumer Maven và Gradle tải dùng được | Build/test từ máy hoặc cache mới, checksum đối chiếu |
| `GR-07` | Release không bị sửa âm thầm | Redeploy bị từ chối theo policy |
| `GR-08` | Có bản ghi phát hành | Version, commit, CI run, artifact checksum và người phê duyệt |

**Câu hỏi tự kiểm tra:** Nếu `project.name` là `pricing` nhưng muốn publish `pricing-core`, cần khai báo trường nào? Vì sao `artifact(tasks.jar)` không thay thế hoàn toàn `from(components["java"])`? Vì sao Maven consumer có thể thấy scope khác với Gradle consumer? Khi nào version mapping giúp POM đúng hơn? Tại sao credential đọc group và credential publish hosted cần tách?

Người học đạt yêu cầu khi **cùng một GAV được giải quyết nhất quán từ Maven và Gradle**, POM phản ánh đúng Java API/dependencies, và artifact được publish tới Nexus hosted với thông tin truy vết cùng quyền hợp lý.

## 14. Tài liệu tham khảo chính thức

- [Gradle — The Maven Publish Plugin](https://docs.gradle.org/current/userguide/publishing_maven.html): `MavenPublication`, GAV, `pom`, `versionMapping`, task và repositories publish.
- [Gradle — The Java Library Plugin](https://docs.gradle.org/current/userguide/java_library_plugin.html): `api`, `implementation`, `runtimeOnly`, public API và published dependency scopes.
- [Gradle — Gradle Module Metadata](https://docs.gradle.org/current/userguide/publishing_gradle_module_metadata.html): `.module`, variant, POM marker và tương thích Maven consumers.
- [Gradle — Publishing a Project as a Module](https://docs.gradle.org/current/userguide/artifact_management.html): component, repository, publish lifecycle.
- [Gradle — Supported Repository Protocols](https://docs.gradle.org/current/userguide/supported_repository_protocols.html): repository credentials, authentication và secure protocols.
- [Sonatype — Maven Repositories](https://help.sonatype.com/en/maven-repositories.html): Gradle sử dụng Nexus Maven repository và mô hình hosted/proxy/group.
