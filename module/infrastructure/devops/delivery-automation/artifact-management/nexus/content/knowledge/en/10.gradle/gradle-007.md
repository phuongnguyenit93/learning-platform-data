# Chọn kho release hoặc snapshot theo phiên bản artifact trong Gradle

## 1. Vì sao Gradle phải chọn đúng kho phát hành?

Trong hệ thống sử dụng **Sonatype Nexus Repository** để quản lý artifact, nhóm phát triển thường có hai Maven hosted repository: **`maven-releases`** dành cho bản phát hành chính thức và **`maven-snapshots`** dành cho phiên bản đang phát triển. Một thư viện Java/Kotlin xuất bản bằng Gradle phải đến đúng kho dựa trên **phiên bản của artifact**.

Ví dụ:

- `com.acme.platform:payment-sdk:1.4.0-SNAPSHOT` là bản snapshot, phải được publish vào `maven-snapshots`.
- `com.acme.platform:payment-sdk:1.4.0` là bản release, phải được publish vào `maven-releases`.
- `1.4.0-rc.1` **không** có hậu tố `-SNAPSHOT` nên theo quy tắc của bài sẽ đi vào kho release; tên “RC” không tự biến bản đó thành snapshot.

Gradle không tự suy ra hai URL Nexus của tổ chức. Chúng ta cấu hình plugin **`maven-publish`**, khai báo một Maven publication và chọn **một endpoint publish** theo version. Cách làm này giúp CI/CD chạy cùng một task `publish` cho cả snapshot và release, trong khi chính sách Nexus kiểm soát riêng hai loại artifact.

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **repository để tải dependency** với **repository để publish artifact** trong Gradle.
2. Cấu hình `maven-publish` bằng **Kotlin DSL** (`build.gradle.kts`) và **Groovy DSL** (`build.gradle`), điều hướng URL Nexus theo hậu tố `-SNAPSHOT`.
3. Sử dụng Gradle properties/secret của CI để xác thực mà không ghi mật khẩu vào source code.
4. Kiểm chứng tọa độ GAV, file JAR/POM, metadata snapshot và kết quả tải lại artifact.
5. Xử lý nhầm kho, lỗi 401/403/404, redeploy release và tình huống pipeline xuất bản ngoài ý muốn.

> **Bối cảnh:** Các ví dụ dành cho Nexus Repository **3**, dùng hostname minh họa `https://nexus.example.com`, Gradle hiện đại có plugin `maven-publish` và một project Java library. Kiểm tra phiên bản Gradle, loại project, quyền truy cập và URL thật trước khi chạy trên môi trường của bạn.

## 2. Sơ đồ: đọc dependency qua group, phát hành vào hosted

```mermaid
flowchart LR
    C["Gradle trên máy dev / CI"] -->|"Resolve dependencies"| G["maven-public<br/>Maven group"]
    G --> HR["maven-releases<br/>hosted"]
    G --> HS["maven-snapshots<br/>hosted"]
    G --> PX["maven-central<br/>proxy"]
    PX --> UP["Maven Central"]
    C -->|"Publish version 1.4.0"| HR
    C -->|"Publish version 1.4.0-SNAPSHOT"| HS
```

Hai nơi khai báo repository trong Gradle có ý nghĩa khác nhau:

| Khối Gradle | Vai trò | URL Nexus thường dùng |
|---|---|---|
| `repositories { ... }` trong project hoặc dependency resolution management | **Tải** thư viện và metadata lúc build/test | `/repository/maven-public/` |
| `publishing { repositories { ... } }` | **Gửi** publication do project tạo lên Nexus | `/repository/maven-releases/` hoặc `/repository/maven-snapshots/` |
| `publishing { publications { ... } }` | Khai báo artifact và metadata **được publish** | Không trực tiếp quyết định địa chỉ server |
| `pluginManagement { repositories { ... } }` trong settings | Tải Gradle plugins | Repository hoặc plugin portal được cấu hình riêng |

**Không dùng `maven-public` làm URL phát hành** chỉ vì nó giúp build lấy dependency thành công. Maven group thường phục vụ tải từ các repository thành viên. Hãy dùng hosted release/snapshot làm đích ghi; việc có quyền đọc group không đồng nghĩa có quyền publish vào hosted.

## 3. Chuẩn bị phía Nexus Repository

Trong giao diện quản trị Nexus, mở **Repositories** và xác nhận hai repository sau tồn tại, ở trạng thái Online:

| Trường cấu hình | Release hosted | Snapshot hosted |
|---|---|---|
| Format | `maven2` | `maven2` |
| Type | `hosted` | `hosted` |
| Name minh họa | `maven-releases` | `maven-snapshots` |
| Maven Version Policy | **Release** | **Snapshot** |
| Deployment Policy | Nên cấm redeploy cho bản phát hành bất biến | Theo chính sách snapshot của tổ chức |
| URL publish | `https://nexus.example.com/repository/maven-releases/` | `https://nexus.example.com/repository/maven-snapshots/` |
| Storage | Blob store hoạt động và đủ dung lượng | Blob store hoạt động và đủ dung lượng |

Nếu Nexus được triển khai sau reverse proxy hoặc có context path riêng, URL có thể khác ví dụ. **Luôn lấy URL đang hoạt động từ instance**, không sao chép các đường dẫn Nexus Repository 2 như `/nexus/content/repositories/...` sang triển khai Nexus 3 mặc định.

### Version Policy khác Deployment Policy

**Version Policy** quyết định repository nhận **release**, **snapshot** hay cả hai nếu được cấu hình Mixed. Với kho snapshot, version Maven thông thường kết thúc bằng `-SNAPSHOT`; Nexus và client cùng quản lý metadata để chuyển tên phiên bản logic sang bản cụ thể có timestamp/build number.

**Deployment Policy** kiểm soát cho phép triển khai lần đầu hoặc ghi lại cùng tọa độ artifact. Trong thực tế, release nên được phát hành với version bất biến; việc chạy lại job để ghi đè `1.4.0` thường phải bị từ chối. Snapshot có thể được phát hành nhiều lần và cần cleanup policy để tránh tích lũy không giới hạn.

### Quyền truy cập CI

Tài khoản dịch vụ cần đủ quyền `add`/các hành động cần thiết với đúng hosted repository. Tách credential dành cho snapshot và release khi tổ chức có yêu cầu kiểm soát phát hành nghiêm ngặt. Một job chạy `publish` với quyền release nên được giới hạn bằng protected branch/tag, approval hoặc workflow release tương đương.

Ví dụ privilege dạng NXRM3:

- `nx-repository-view-maven2-maven-snapshots-add` cho tài khoản đăng snapshot.
- `nx-repository-view-maven2-maven-releases-add` cho tài khoản đăng release.
- Quyền `read`/`browse` trên các kho hoặc group khi job cần tải lại để xác minh.

Quyền upload metadata và hành vi deploy có thể cần thêm quyền tùy cấu hình, nên kiểm tra logs và yêu cầu tối thiểu của format trước khi mở rộng role. Không cấp `nx-admin` để giải quyết một lỗi publish thông thường.

Nguồn: [Sonatype – Maven Repositories](https://help.sonatype.com/en/maven-repositories.html), [Sonatype – Repository Management](https://help.sonatype.com/en/repository-management.html).

## 4. Quy tắc điều hướng dựa trên phiên bản

Quy tắc đơn giản, phù hợp quy ước Maven:

```text
Nếu project.version kết thúc bằng "-SNAPSHOT"
  → publish vào https://nexus.example.com/repository/maven-snapshots/
Ngược lại
  → publish vào https://nexus.example.com/repository/maven-releases/
```

### Bảng dự đoán

| `project.version` | Phân loại theo quy tắc | Repository được chọn |
|---|---|---|
| `0.9.0-SNAPSHOT` | Snapshot | `maven-snapshots` |
| `1.4.0-SNAPSHOT` | Snapshot | `maven-snapshots` |
| `1.4.0` | Release | `maven-releases` |
| `1.4.1-rc.1` | Không kết thúc `-SNAPSHOT` | `maven-releases` |
| `1.4.1-SNAPSHOT2` | Không khớp hậu tố chính xác | `maven-releases` theo phép kiểm tra chuỗi, nhưng **không nên phát hành** vì version không đúng quy ước snapshot |
| `1.4.1-snapshot` | Không khớp do phân biệt hoa/thường | `maven-releases` theo phép kiểm tra chuỗi; cần chuẩn hóa version |

**Điểm dễ nhầm:** `project.version` là giá trị Gradle thực sự dùng để tạo publication. Branch Git mang tên `main`, `release/*` hay `develop` không tự động thay version. Pipeline có trách nhiệm xác định version trước khi chạy publish, đồng thời kiểm tra branch/tag phù hợp với loại phát hành.

```mermaid
flowchart TD
    A["./gradlew publish"] --> V["Đọc project.version"]
    V --> Q{"endsWith('-SNAPSHOT')?"}
    Q -->|"Có"| S["Chọn URL maven-snapshots"]
    Q -->|"Không"| R["Chọn URL maven-releases"]
    S --> P["Tạo JAR/POM/metadata<br/>và publish"]
    R --> P
    P --> N["Nexus kiểm tra policy + privilege"]
    N --> T["Kiểm chứng GAV và tải lại"]
```

Một số tài liệu Gradle dùng `endsWith("SNAPSHOT")`. Bài này dùng hậu tố **`-SNAPSHOT`** để tránh phân loại nhầm các version kết thúc bằng chữ `SNAPSHOT` nhưng không tuân theo quy ước Maven của tổ chức.

## 5. Cấu hình hoàn chỉnh bằng Kotlin DSL

Ví dụ một thư viện Java tên `payment-sdk`; `settings.gradle.kts`:

```kotlin
rootProject.name = "payment-sdk"
```

Tạo `build.gradle.kts` với nội dung:

```kotlin
import org.gradle.api.credentials.PasswordCredentials
import org.gradle.api.publish.maven.MavenPublication

plugins {
    `java-library`
    `maven-publish`
}

group = "com.acme.platform"

// Cho phép CI truyền -PartifactVersion=1.4.0 khi phát hành release.
// Mặc định là snapshot để tránh vô tình phát hành release.
version = providers.gradleProperty("artifactVersion")
    .orElse("1.4.0-SNAPSHOT")
    .get()

repositories {
    // Chỉ dùng cho tải dependency lúc build.
    mavenCentral()
}

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
            artifactId = "payment-sdk"
        }
    }

    repositories {
        maven {
            // Một repository publishing duy nhất trong Gradle:
            // URL được chọn từ project.version.
            name = "nexusTarget"

            val isSnapshot = project.version.toString().endsWith("-SNAPSHOT")
            url = uri(
                if (isSnapshot)
                    "https://nexus.example.com/repository/maven-snapshots/"
                else
                    "https://nexus.example.com/repository/maven-releases/"
            )

            // Gradle tìm các property:
            // nexusTargetUsername / nexusTargetPassword
            credentials(PasswordCredentials::class)
        }
    }
}
```

**Giải thích:**

1. `java-library` cung cấp component `java` và JAR cho thư viện.
2. `maven-publish` tạo task publication theo chuẩn Maven.
3. `group`, `artifactId`, `version` xác định tọa độ GAV: `com.acme.platform:payment-sdk:1.4.0-SNAPSHOT` hoặc `com.acme.platform:payment-sdk:1.4.0`.
4. `providers.gradleProperty("artifactVersion")` đọc phiên bản do CI cấp bằng `-PartifactVersion=...` hoặc Gradle property; mặc định snapshot để tránh tình cờ đẩy release nếu chưa cấp version.
5. `publishing.publications.mavenJava` xuất bản component Java, tạo POM tương ứng; Gradle có thể tạo thêm Gradle Module Metadata và các asset bổ sung theo cấu hình.
6. `publishing.repositories.maven` chỉ đăng ký **một** đích tên `nexusTarget`, chọn URL theo version hiện hành.
7. `credentials(PasswordCredentials::class)` yêu cầu Gradle lấy credential từ các property tương ứng với tên repository. Không cần viết secret trong build script.

**Không nhầm `project.version` với Maven group/version của dependency.** Ở đây ta xuất bản **artifact do project tạo**. Khi version được khai báo trong `gradle.properties`, parent/convention plugin hoặc CI, hãy xem giá trị cuối cùng tại thời điểm Gradle cấu hình publication.

### Kiểm tra không có version mặc định sai

Nếu tổ chức không muốn có giá trị snapshot mặc định, có thể thay dòng khai báo version bằng giá trị bắt buộc:

```kotlin
version = providers.gradleProperty("artifactVersion").get()
```

Khi thiếu `artifactVersion`, cấu hình này sẽ báo lỗi sớm và yêu cầu người chạy job xác định version rõ ràng. Đây là lựa chọn phù hợp cho pipeline phát hành tập trung; khi làm lab hoặc phát triển, default snapshot sẽ tiện hơn.

## 6. Cấu hình tương đương bằng Groovy DSL

Nếu dự án dùng `build.gradle`, cách cấu hình tương ứng là:

```groovy
import org.gradle.api.credentials.PasswordCredentials
import org.gradle.api.publish.maven.MavenPublication

plugins {
    id 'java-library'
    id 'maven-publish'
}

group = 'com.acme.platform'
version = providers.gradleProperty('artifactVersion')
    .orElse('1.4.0-SNAPSHOT')
    .get()

repositories {
    mavenCentral()
}

publishing {
    publications {
        mavenJava(MavenPublication) {
            from components.java
            artifactId = 'payment-sdk'
        }
    }

    repositories {
        maven {
            name = 'nexusTarget'
            def isSnapshot = project.version.toString().endsWith('-SNAPSHOT')
            url = uri(isSnapshot
                ? 'https://nexus.example.com/repository/maven-snapshots/'
                : 'https://nexus.example.com/repository/maven-releases/')

            // Tìm Gradle properties:
            // nexusTargetUsername / nexusTargetPassword
            credentials(PasswordCredentials)
        }
    }
}
```

Với Groovy DSL, có thể đặt `rootProject.name = 'payment-sdk'` trong `settings.gradle` nếu cần khớp tên JAR minh họa. **Không đặt cả hai file `build.gradle` và `build.gradle.kts` để cùng cấu hình một project**; lựa chọn cú pháp đúng theo project hiện hành.

### Vì sao chỉ đăng ký một publishing repository?

Một cấu hình trông hợp lý nhưng **nguy hiểm** là khai báo đồng thời hai mục trong `publishing.repositories`:

```groovy
// Ví dụ tình huống dễ sai, KHÔNG dùng cho ./gradlew publish:
publishing {
    repositories {
        maven {
            name = 'nexusReleases'
            url = uri('https://nexus.example.com/repository/maven-releases/')
        }
        maven {
            name = 'nexusSnapshots'
            url = uri('https://nexus.example.com/repository/maven-snapshots/')
        }
    }
}
```

Task tổng hợp **`publish` của Gradle phụ thuộc các task publish của tất cả publication tới tất cả repository đã đăng ký**. Nếu cấu hình cả hai như trên, chạy `./gradlew publish` sẽ **thử gửi cùng publication tới cả hai đích**, rồi một đích có thể bị Nexus từ chối do Version Policy. Đây không phải cơ chế Gradle tự chọn release/snapshot.

Có thể cố ý đăng ký nhiều repository và chạy **task publish riêng** theo tên trong hệ thống nhiều đích, nhưng CI phải điều phối đúng task/credential. Với một artifact cần chọn release **hoặc** snapshot theo version, dùng **một repository với URL động** đơn giản và ít rủi ro hơn.

Nguồn: [Gradle – Maven Publish Plugin](https://docs.gradle.org/current/userguide/publishing_maven.html), [Gradle – Supported Repository Protocols](https://docs.gradle.org/current/userguide/supported_repository_protocols.html).

## 7. Cấp credential an toàn cho Gradle

### 7.1. Tự suy ra tên property từ `name` của repository

Với khai báo:

```kotlin
publishing {
    repositories {
        maven {
            name = "nexusTarget"
            credentials(PasswordCredentials::class)
        }
    }
}
```

Gradle tìm hai **project properties**:

| Tên property | Giá trị mong đợi |
|---|---|
| `nexusTargetUsername` | Username của tài khoản publish hoặc username đi kèm token |
| `nexusTargetPassword` | Password/token hợp lệ theo cơ chế xác thực Nexus |

Phần trên chỉ minh họa tên credential; để publish, repository vẫn cần `url` được cấu hình như mục 5. Gradle tra cứu properties khi một task thật sự cần kết nối tới repository. Task `build` hoặc `publishToMavenLocal` thông thường không cần cung cấp credential Nexus nếu không có thao tác khác phụ thuộc kho này.

**Điểm dễ sai:** đổi `name = "nexusTarget"` thành `name = "companyNexus"` thì các property tự động cần đổi tương ứng thành `companyNexusUsername` và `companyNexusPassword`.

### 7.2. Dùng biến môi trường từ CI

Gradle biến environment variable có prefix **`ORG_GRADLE_PROJECT_`** thành project property. Vì vậy:

```text
ORG_GRADLE_PROJECT_nexusTargetUsername
    → Gradle property nexusTargetUsername

ORG_GRADLE_PROJECT_nexusTargetPassword
    → Gradle property nexusTargetPassword
```

Trong CI, cấu hình job cấp hai biến từ **secret manager/credential store**, không lưu giá trị trong repository mã nguồn. Mã lệnh minh họa cho runner Bash đã được CI cấp sẵn `CI_NEXUS_USER` và `CI_NEXUS_TOKEN`:

```bash
export ORG_GRADLE_PROJECT_nexusTargetUsername="$CI_NEXUS_USER"
export ORG_GRADLE_PROJECT_nexusTargetPassword="$CI_NEXUS_TOKEN"

./gradlew --no-daemon -PartifactVersion=1.4.0-SNAPSHOT clean build publish
```

Đây là ví dụ **bên trong môi trường CI có secret thật**. Nếu biến nguồn rỗng hoặc tài khoản không có quyền ghi snapshot, Gradle/Nexus sẽ báo lỗi. Tránh bật shell tracing `set -x` trong bước xử lý secret, không in các biến nhạy cảm và không đưa mật khẩu vào tham số `-P...Password=...` vì command line có thể hiển thị trong log/danh sách tiến trình.

Nếu làm việc trên máy cá nhân, có thể lưu credential vào **`~/.gradle/gradle.properties`** (file thuộc Gradle User Home của người dùng, giới hạn quyền filesystem):

```properties
# Ví dụ tên property; thay bằng tài khoản/secret thật trong file cá nhân.
nexusTargetUsername=your-nexus-user
nexusTargetPassword=your-personal-token
```

**Không commit** file người dùng chứa secret vào Git. Tránh ghi password/token trong `gradle.properties` nằm trong project được quản lý phiên bản, trong `build.gradle.kts` hoặc trong `settings.gradle.kts`. Khi dùng Gradle Configuration Cache, cân nhắc chính sách bảo vệ dữ liệu cache trên runner vì các thông tin cấu hình nhạy cảm có thể được lưu trong cache đã mã hóa; sử dụng runner riêng/ephemeral và kiểm soát quyền truy cập cache.

### 7.3. Dùng tài khoản khác nhau cho snapshot và release

Một repository publishing tên `nexusTarget` có thể dùng **credential được pipeline cấp theo loại phát hành**:

| Loại build | URL do version chọn | Secret CI nên cấp |
|---|---|---|
| Snapshot | `maven-snapshots` | Account/token chỉ được publish snapshot |
| Release | `maven-releases` | Account/token được publish release, chỉ có ở release job được cho phép |

Không cần đưa hai account vào build script. Khi chạy snapshot, job thiết lập `ORG_GRADLE_PROJECT_nexusTargetUsername/Password` từ snapshot secret. Khi chạy release, job cấp chúng từ release secret. Cấu hình repository vẫn chọn URL từ `project.version`.

Hệ thống CI phải kiểm soát quyền truy cập release secret **ngoài bản thân Gradle**. Một người có khả năng thay project version hoặc chạy `publish` không nên tự động có khả năng lấy credential release.

Nguồn: [Gradle – Securing Repositories](https://docs.gradle.org/current/userguide/securing_repositories.html), [Gradle – Build Environment Configuration](https://docs.gradle.org/current/userguide/build_environment.html).

## 8. Thực hành publish snapshot và release

### 8.1. Chuẩn bị project

Với cấu hình Kotlin DSL ở mục 5 hoặc Groovy DSL ở mục 6:

1. Kiểm tra Gradle Wrapper hoạt động: `./gradlew --version`.
2. Xác minh project có thể chạy `./gradlew clean build`; nếu chưa có mã nguồn Java, Java plugin có thể tạo JAR trống để thực hành, nhưng trong dự án thật phải kiểm tra nội dung build.
3. Kiểm tra URL, account, license/chính sách Nexus và network/TLS.
4. Kiểm tra repository publication đã tạo các task tương ứng.
5. Chọn một version chưa được publish nếu thử release; version snapshot phải đúng hậu tố `-SNAPSHOT`.

Liệt kê các task publish:

```bash
./gradlew tasks --all
```

Với publication `mavenJava` và repository `nexusTarget`, task điển hình là:

```text
publishMavenJavaPublicationToNexusTargetRepository
publish
publishToMavenLocal
generatePomFileForMavenJavaPublication
generateMetadataFileForMavenJavaPublication
```

Tên task cụ thể phụ thuộc tên publication và repository đã khai báo. `publishToMavenLocal` chỉ xuất bản vào Maven local repository trên máy chạy Gradle; nó **không gửi artifact lên Nexus**, dù project có khai báo publishing repository từ xa.

### 8.2. Kiểm thử snapshot

Đưa bản snapshot lên Nexus:

```bash
./gradlew -PartifactVersion=1.4.0-SNAPSHOT clean build publish
```

**Kỳ vọng:**

- Publication có GAV `com.acme.platform:payment-sdk:1.4.0-SNAPSHOT`.
- URL được chọn là `https://nexus.example.com/repository/maven-snapshots/`.
- Log Gradle hiển thị task `publishMavenJavaPublicationToNexusTargetRepository` thành công.
- Nexus Browse chứa component/asset tương ứng trong repository `maven-snapshots`.
- Snapshot có POM, JAR và metadata do Gradle/Nexus quản lý; file vật lý có thể dùng tên chứa timestamp/build number theo cơ chế Maven snapshot.

Nếu job chạy lại nhiều lần với cùng version `1.4.0-SNAPSHOT`, hành vi nhận thêm bản snapshot phụ thuộc cấu hình hosted/metadata/deployment policy và retention. Hãy sử dụng cleanup policy để hạn chế tích lũy snapshot không cần thiết.

### 8.3. Kiểm thử release

Release nên gắn với commit/tag đã được duyệt và một version chưa có trên Nexus:

```bash
./gradlew -PartifactVersion=1.4.0 clean build publish
```

**Kỳ vọng:**

- Publication có GAV `com.acme.platform:payment-sdk:1.4.0`.
- URL được chọn là `https://nexus.example.com/repository/maven-releases/`.
- Nexus chấp nhận deploy lần đầu vào hosted release có đúng version policy.
- Sau khi publish, JAR/POM tải lại được từ repository release hoặc group chứa repository này.

Nếu cùng version đã được publish và Nexus cấm redeploy, Gradle sẽ báo lỗi từ server. **Không bật ghi đè release chỉ để chạy lại job cho qua.** Trước tiên xem version tồn tại, checksum và bản build có đúng commit/tag hay không; nếu artifact cần sửa, phát hành version mới theo quy trình của tổ chức.

### 8.4. Task publish riêng và dry-run

Để chạy một publication cụ thể:

```bash
./gradlew -PartifactVersion=1.4.0-SNAPSHOT \
  publishMavenJavaPublicationToNexusTargetRepository
```

Để xem kế hoạch thực thi task mà không gửi artifact:

```bash
./gradlew -PartifactVersion=1.4.0 publish --dry-run
```

```text
--dry-run chỉ mô phỏng việc chạy task Gradle.
Nó không xác minh credential, Nexus HTTP endpoint,
quyền publish hoặc tình trạng blob store thực tế.
```

Một lần dry-run thành công **chưa đủ** để kết luận release sẽ publish được. Phải thử upload trên repository môi trường kiểm thử có policy tương đương, hoặc dùng một GAV riêng được phép phát hành rồi kiểm tra bằng request thật.

## 9. Kiểm chứng artifact trên Nexus và từ client

### 9.1. Kiểm tra GAV và đường dẫn Maven

GAV trong ví dụ:

```text
groupId    = com.acme.platform
artifactId = payment-sdk
version    = 1.4.0
```

Với Maven layout, release có URL JAR điển hình:

```text
https://nexus.example.com/repository/maven-releases/com/acme/platform/payment-sdk/1.4.0/payment-sdk-1.4.0.jar
```

Và POM:

```text
https://nexus.example.com/repository/maven-releases/com/acme/platform/payment-sdk/1.4.0/payment-sdk-1.4.0.pom
```

Trong Nexus Browse, kiểm tra đúng **repository**, groupId, artifactId và version. Không chỉ tìm file JAR: Gradle phát hành POM để Maven/Gradle consumer phân giải dependency và có thể phát hành Gradle Module Metadata, sources/Javadoc nếu đã cấu hình. Snapshot có thêm metadata cần thiết để client ánh xạ version logic sang bản timestamp cụ thể.

### 9.2. Download release và so SHA-256

Nếu project theo ví dụ đặt tên `payment-sdk`, JAR đầu ra khi build bản release thường là `build/libs/payment-sdk-1.4.0.jar`. Có thể tải lại từ Nexus:

```bash
RELEASE_JAR_URL='https://nexus.example.com/repository/maven-releases/com/acme/platform/payment-sdk/1.4.0/payment-sdk-1.4.0.jar'

curl --fail --silent --show-error \
  --user "$NEXUS_READ_USER:$NEXUS_READ_TOKEN" \
  --output /tmp/payment-sdk-1.4.0-from-nexus.jar \
  --write-out 'download_http=%{http_code}\n' \
  "$RELEASE_JAR_URL"

sha256sum \
  build/libs/payment-sdk-1.4.0.jar \
  /tmp/payment-sdk-1.4.0-from-nexus.jar
```

Đoạn trên giả định đã cung cấp `NEXUS_READ_USER` và `NEXUS_READ_TOKEN` an toàn từ môi trường và file nguồn còn nguyên sau build. Chỉ chấp nhận nghiệm thu khi HTTP 200 và hai checksum trùng. Nếu JAR bị tái tạo sau publish, timestamp/cách build có thể khiến checksum khác; vì vậy luôn so với **chính file vừa được publish**, không rebuild một bản khác rồi kỳ vọng byte giống hệt.

Đối với snapshot, không tự suy đoán tên file có timestamp. Hãy dùng Maven/Gradle resolver để đọc `maven-metadata.xml` và tìm bản phù hợp.

### 9.3. Kiểm tra một consumer Gradle khác

Trong project tiêu thụ thư viện, khai báo nguồn đọc:

```kotlin
repositories {
    maven {
        name = "nexusRead"
        url = uri("https://nexus.example.com/repository/maven-public/")
        credentials(org.gradle.api.credentials.PasswordCredentials::class)
    }
}

dependencies {
    implementation("com.acme.platform:payment-sdk:1.4.0")
}
```

Đoạn trên là fragment của `build.gradle.kts` và giả định project có plugin cung cấp configuration `implementation` (như `java-library`). Nếu `maven-public` cho anonymous read, có thể bỏ `credentials(...)`; nếu yêu cầu auth, Gradle cần hai property `nexusReadUsername` và `nexusReadPassword`.

Chạy từ workspace của **consumer**:

```bash
./gradlew dependencies --configuration runtimeClasspath

./gradlew dependencyInsight \
  --dependency payment-sdk \
  --configuration runtimeClasspath
```

Nếu thử snapshot, thay version trong dependency thành `1.4.0-SNAPSHOT` và bảo đảm group Nexus chứa `maven-snapshots`. Gradle mặc định xem snapshot Maven là **changing dependency**; dependency cache có thể giữ thông tin trong khoảng **24 giờ** trước khi kiểm tra lại. Khi cần kiểm tra bản mới, thử:

```bash
./gradlew --refresh-dependencies dependencyInsight \
  --dependency payment-sdk \
  --configuration runtimeClasspath
```

```text
--refresh-dependencies yêu cầu Gradle kiểm tra lại metadata / artifact.
Gradle vẫn có thể tận dụng cache nếu checksum và dữ liệu không đổi.
```

Đừng sử dụng việc một lần resolve thành công trên máy đã có cache làm bằng chứng chắc chắn Nexus hiện tại đang truy cập được. Với smoke test quan trọng, dùng workspace/Gradle User Home tách biệt hoặc kiểm tra thêm request HTTP và checksum.

Nguồn: [Gradle – Dependency Caching](https://docs.gradle.org/current/userguide/dependency_caching.html), [Gradle – Declaring Repositories](https://docs.gradle.org/current/userguide/declaring_repositories.html).

## 10. Tích hợp CI/CD: kiểm tra version và quyền trước khi publish

### 10.1. Cấu hình URL chỉ là lớp bảo vệ đầu tiên

Quy tắc `endsWith("-SNAPSHOT")` giúp định tuyến kỹ thuật, nhưng **không thay thế policy phát hành**. Nếu người dùng đặt `-PartifactVersion=1.4.0` trên một nhánh chưa được duyệt, Gradle vẫn chọn URL release. Vì vậy pipeline phải kiểm soát cả **source Git**, **version** và **credential được cấp**.

| Loại job | Điều kiện đầu vào | Version hợp lệ | Secret cấp cho job | Kết quả |
|---|---|---|---|---|
| CI nhánh phát triển | Commit được phép chạy build | Kết thúc `-SNAPSHOT` | Chỉ có quyền publish snapshot | Thử nghiệm liên tục, không đẩy release |
| CI của pull request | Source chưa được duyệt | Có thể thử compile/test | Thường **không cấp** secret publish | Không phát hành artifact từ mã chưa tin cậy |
| Release pipeline | Tag/commit đã duyệt và các kiểm tra đạt | Không có `-SNAPSHOT` | Credential release được bảo vệ | Đẩy một GAV phát hành mới |
| Thử nghiệm staging | Được phê duyệt và tách dữ liệu production | Theo policy staging | Credential staging hẹp quyền | Xác minh URL, role, checksum |

Một guard ở bước shell của CI có thể kiểm tra version trước khi gọi Gradle. Ví dụ bên dưới dùng hai biến **`ARTIFACT_VERSION`** và **`CI_RELEASE_APPROVED`** do hệ thống CI quản lý, không được lấy tùy ý từ pull request không tin cậy:

```bash
# Mọi điều kiện branch/tag/approval phải được kiểm tra trước bước này.
case "$ARTIFACT_VERSION" in
  *-SNAPSHOT)
    if [ "$CI_RELEASE_APPROVED" = "true" ]; then
      echo 'FAIL: Release job cannot publish a snapshot version'
      exit 1
    fi
    ;;
  *)
    if [ "$CI_RELEASE_APPROVED" != "true" ]; then
      echo 'FAIL: Release version requires an approved release job'
      exit 1
    fi
    ;;
esac

# CI đã cấp đúng ORG_GRADLE_PROJECT_nexusTargetUsername/Password.
./gradlew --no-daemon -PartifactVersion="$ARTIFACT_VERSION" clean build publish
```

Đây là guard minh họa, không phải một hệ thống authorization hoàn chỉnh. Điều kiện protected branch/tag, quyền duyệt phát hành và quyền đọc release secret phải được thực thi tại **CI platform**. Nếu job có thể tự đặt `CI_RELEASE_APPROVED=true` và nhận release credential mà không qua kiểm soát, guard shell không ngăn được phát hành trái quy trình.

### 10.2. Không phát hành release bằng cách đổi URL thủ công

Một anti-pattern thường gặp:

```kotlin
// Ví dụ KHÔNG khuyến nghị:
val releaseUrl = "https://nexus.example.com/repository/maven-releases/"
// Developer sửa tay url giữa releaseUrl và snapshotUrl trước mỗi lần CI chạy.
```

Việc đổi URL thủ công khiến commit chứa phiên bản snapshot vẫn có thể publish nhầm kho release; người review khó biết job có dùng cấu hình mới nhất. Quy tắc định tuyến theo version và quyền CI tách biệt giúp luồng phát hành rõ ràng, có thể tái hiện.

### 10.3. Dự án đa module

Giả sử có cấu trúc:

```text
payments-platform/
├── settings.gradle.kts
├── build.gradle.kts
├── payment-sdk/
│   └── build.gradle.kts
└── payment-api/
    └── build.gradle.kts
```

Nếu chỉ muốn phát hành `payment-sdk`, chạy rõ task của module:

```bash
./gradlew :payment-sdk:publish -PartifactVersion=1.4.0-SNAPSHOT
```

Mỗi module được xuất bản cần plugin `maven-publish`, publication phù hợp, `group`, `version` và repository publishing. Có thể dùng convention plugin để chia sẻ cấu hình; cần xác minh version **trên từng subproject**, vì một giá trị được gán ở root project không mặc nhiên là version publish của tất cả module.

Với nhiều module, không phải tất cả artifact đều có cùng vòng đời. Ví dụ thư viện `payment-sdk` có thể phát hành snapshot trong khi `payment-api` chỉ là ứng dụng triển khai Docker và không cần publish Maven. Đừng bật publishing cho mọi module chỉ để “đồng bộ” cấu hình nếu không có nhu cầu.

### 10.4. Chính sách phát hành và lưu giữ

Khi quy trình đã hoạt động:

- Release: ưu tiên **version bất biến**, kiểm tra tag, source commit, dependency locking và yêu cầu ký artifact nếu chính sách tổ chức quy định.
- Snapshot: đặt **cleanup policy** tương thích thời gian giữ các bản debug quan trọng; xem tác động của timestamped snapshots và Gradle cache.
- Repository: theo dõi blob store, dung lượng, lỗi 4xx/5xx và sao lưu/khôi phục theo runbook Nexus.
- Credential: định kỳ kiểm tra scope và vòng đời token; không tái sử dụng tài khoản quản trị cho job publish.
- Truy xuất: duy trì group đọc `maven-public` với đúng member release/snapshot/proxy; kiểm tra cả client Maven và Gradle nếu tổ chức sử dụng cả hai.

## 11. Các lỗi thường gặp khi chọn nhầm kho

| Triệu chứng | Nguyên nhân khả dĩ | Cách điều tra và xử lý |
|---|---|---|
| Gradle báo thiếu `nexusTargetUsername` hoặc `nexusTargetPassword` | Chưa cấp credential property tương ứng với `name` | Kiểm tra tên repository và biến `ORG_GRADLE_PROJECT_...` của runner |
| HTTP `401 Unauthorized` khi publish | Token/user sai, credential chưa truyền hoặc realm xác thực không phù hợp | Kiểm tra CI secret, account, URL và log auth; không in token |
| HTTP `403 Forbidden` | Xác thực được nhưng thiếu quyền `add/edit` cần thiết | Đối chiếu role/privilege đúng Maven hosted repository |
| HTTP `404 Not Found` | Sai Nexus base URL, context path hoặc tên hosted repository | Dùng URL thực tế của instance, kiểm tra reverse proxy |
| HTTP `405 Method Not Allowed` | Đích không hỗ trợ ghi, có thể trỏ tới group/proxy hoặc proxy mạng chặn request | Chuyển sang Maven hosted và kiểm tra gateway |
| HTTP `400` / lỗi version policy | `-SNAPSHOT` gửi nhầm release, hoặc release gửi nhầm snapshot | Xem `project.version` thực tế và URL được Gradle chọn |
| HTTP `400/409` khi publish lại release | Deployment Policy cấm redeploy một GAV đã tồn tại | So artifact đã phát hành, dùng version mới khi cần sửa |
| Lỗi `PKIX path building failed` / TLS | Java không tin cậy certificate của Nexus | Cập nhật CA/truststore hợp lệ, kiểm tra TLS; tránh bỏ xác thực SSL |
| `Could not find method publishing()` | Plugin `maven-publish` chưa được áp dụng cho project đang cấu hình | Xác minh khối `plugins` và phạm vi subproject |
| `publish` gửi đến cả hai repository | Khai báo hai publishing Maven repository đồng thời | Dùng một URL động hoặc gọi task đích có chủ đích |
| Artifact xuất hiện ở release dù job tên “snapshot” | `artifactVersion` không kết thúc chính xác `-SNAPSHOT` | Xem version cuối cùng Gradle cấu hình và nguồn ghi đè `-P` |
| `publishToMavenLocal` thành công nhưng Nexus không có artifact | Task chỉ xuất bản vào máy local | Chạy `publish` hoặc task publish tới repository từ xa |
| `publish` thành công nhưng consumer không resolve được | Group đọc thiếu hosted, thiếu quyền, sai tọa độ hoặc metadata/cache | Kiểm tra GAV, group membership, Gradle repo và POM |
| Snapshot mới chưa được consumer thấy | Gradle cache changing modules, cache metadata Nexus hoặc bản chưa publish đúng kho | Thử `--refresh-dependencies`, kiểm tra metadata và URL |
| JAR có nhưng POM hoặc sources khác dự kiến | Chỉ cấu hình JAR publication, sai component/metadata, thiếu sourcesJar | Xem `publications` và các file trong `build/publications/...` |

### Quy trình chẩn đoán có thứ tự

1. **Xác định version**: log hoặc inspect project version, tìm hậu tố `-SNAPSHOT` chính xác.
2. **Xác định publication**: plugin, component, GAV, task Gradle chạy và tên publishing repository.
3. **Xác định endpoint**: URL hosted được chọn, kết nối/TLS và context path.
4. **Xác định credential**: tên Gradle property, tài khoản/role của CI và loại secret được cấp theo job.
5. **Xác định chính sách server**: Version Policy và Deployment Policy của Nexus.
6. **Kiểm tra bằng chứng**: Gradle task thành công, Nexus Browse, POM/JAR/metadata, checksum và consumer resolve.

Khi lỗi xảy ra trong CI, lưu timestamp, GAV, job ID, tên repository, HTTP code và stack trace cần thiết. **Không chia sẻ log chứa token, password hoặc header Authorization**. Không bật redeploy hoặc nới quyền toàn kho khi chưa xác định rõ nguyên nhân.

## 12. Tình huống thực hành

### Tình huống A — Branch release nhưng artifact vẫn là snapshot

**Hiện trạng:** pipeline chạy trên tag `v2.0.0`, song `artifactVersion` vẫn có giá trị `2.0.0-SNAPSHOT`.

**Kết quả:** Với cấu hình ở mục 5, Gradle chọn `maven-snapshots`. Tên tag không ảnh hưởng đến điều kiện kiểm tra version.

**Cách xử lý:** Release pipeline phải xác nhận `artifactVersion=2.0.0`, bảo vệ release credential và kiểm tra GAV chưa tồn tại trước khi gọi `publish`. Không sửa URL thủ công.

### Tình huống B — Publish snapshot thành công, release bị 403

**Hiện trạng:** job phát triển có thể publish `2.1.0-SNAPSHOT`, nhưng thử `2.1.0` trả HTTP 403.

**Kết luận hợp lý:** URL đã được chọn theo version; Nexus có thể từ chối vì credential job hiện tại chỉ có quyền snapshot. Đây có thể là **chính sách bảo mật hoạt động đúng**.

**Cách xử lý:** Chỉ cấp release credential trong job được duyệt. Không thêm quyền ghi release vào mọi runner snapshot.

### Tình huống C — Khai báo hai publishing repository rồi chạy `publish`

**Hiện trạng:** build script có `nexusReleases` và `nexusSnapshots` đều nằm trong `publishing.repositories`; một dev nghĩ Gradle sẽ chọn dựa trên version.

**Kết quả:** Task `publish` sẽ thử publish tới cả hai. Version Policy có thể làm job lỗi sau khi một repository đã nhận artifact.

**Cách xử lý:** Chọn **một** Maven publishing repository với URL động theo `project.version`, hoặc kiểm soát chính xác task đích nếu có lý do dùng nhiều repository.

### Tình huống D — Snapshot mới chưa xuất hiện khi test downstream

**Hiện trạng:** Gradle consumer vẫn dùng bản `2.2.0-SNAPSHOT` cũ dù task publish hoàn tất.

**Phân tích:** Kiểm tra snapshot trên đúng Nexus hosted, member của group, metadata Maven và caching của Gradle consumer. Với dependency thay đổi, Gradle có thể cache trong 24 giờ theo cấu hình mặc định.

**Cách xử lý:** Thử `--refresh-dependencies` trên consumer trong môi trường kiểm thử; chỉ giảm TTL cache toàn dự án khi có lý do rõ ràng vì thay đổi này làm tăng request và thời gian build.

## 13. Checklist trước khi phát hành thật

### Cấu hình

- [ ] `maven-publish` đã được áp dụng cho đúng module cần xuất bản.
- [ ] `group`, `artifactId`, `version` phù hợp GAV dự kiến.
- [ ] Quy tắc `endsWith("-SNAPSHOT")` được thống nhất và kiểm tra trước publish.
- [ ] Chỉ có một publishing repository `nexusTarget` nếu dùng task `publish` chung.
- [ ] URL snapshot trỏ `maven-snapshots` hosted, URL release trỏ `maven-releases` hosted.
- [ ] Nexus Version Policy và Deployment Policy phù hợp với version cần gửi.
- [ ] Kho đọc dependency được cấu hình riêng qua `repositories` hoặc settings; không nhầm với đích publish.

### Credential và CI

- [ ] `nexusTargetUsername` / `nexusTargetPassword` được cấp bằng secret của môi trường.
- [ ] Secret release chỉ tồn tại trong workflow/tag/branch được bảo vệ.
- [ ] CI xác nhận version phù hợp loại job và release source đã được duyệt.
- [ ] Không có token/password trong build script, source file hoặc log.
- [ ] Runner có Java/Gradle Wrapper đúng và truy cập Nexus bằng HTTPS với CA tin cậy.

### Xác minh

- [ ] `./gradlew clean build publish` hoàn tất, task publish tới đúng Nexus URL.
- [ ] JAR và POM xuất hiện ở hosted repository mong đợi với version đúng.
- [ ] Với release, tải lại artifact và checksum trùng file đã publish.
- [ ] Với snapshot, metadata hợp lệ và consumer có thể resolve bản snapshot mới.
- [ ] Các hệ thống Maven/Gradle khác tải được qua group đọc phù hợp.
- [ ] Policy lưu giữ và giám sát blob store đáp ứng tần suất publish.

## 14. Câu hỏi tự kiểm tra

**Câu 1.** Với cấu hình `endsWith("-SNAPSHOT")`, version `3.0.0-rc.2` sẽ được gửi đi đâu?

*Đáp án:* Vào `maven-releases` theo quy tắc đang dùng, vì version không kết thúc bằng `-SNAPSHOT`. Tổ chức có thể đặt thêm chính sách riêng cho pre-release.

**Câu 2.** `./gradlew publishToMavenLocal` trả `BUILD SUCCESSFUL`, nhưng Nexus không xuất hiện artifact. Có mâu thuẫn không?

*Đáp án:* Không. Task này chỉ xuất bản vào Maven local repository, không phải Nexus.

**Câu 3.** Build có hai repository dưới `publishing.repositories`, một release và một snapshot. `./gradlew publish` có tự chọn đúng một repo không?

*Đáp án:* Không. Task publish tổng hợp cố gắng xuất bản các publication tới tất cả publishing repository đã khai báo.

**Câu 4.** `nexusTargetUsername` được cấp nhưng `nexusTargetPassword` không có. Gradle có thể hoàn tất `build` nhưng thất bại khi `publish` không?

*Đáp án:* Có. Credential của repository thường được yêu cầu khi task cần kết nối đến kho đó. Publish cần đủ username/password.

**Câu 5.** Tag Git là `v4.0.0`, song Gradle `project.version` là `4.0.0-SNAPSHOT`. Gradle sẽ chọn gì?

*Đáp án:* Kho snapshot. Pipeline cần thay version thành release và kiểm tra nguồn phát hành trước khi publish.

**Câu 6.** Vì sao không chỉ nhìn thấy JAR trên Nexus rồi kết luận consumer dùng được?

*Đáp án:* Maven/Gradle còn cần POM hoặc module metadata, dependency graph và URL/permission phù hợp; snapshot còn có metadata và cache.

### Ghi nhớ

1. Gradle `maven-publish` cho phép chọn **URL hosted Maven release/snapshot theo project version**.
2. Version kết thúc bằng **`-SNAPSHOT`** là snapshot; còn lại được xử lý như release theo quy tắc minh họa.
3. **Một publishing repository với URL động** giúp task `publish` không thử gửi artifact sang cả hai hosted.
4. **Tên repository publishing quyết định tên credential properties**; secret nên do CI cung cấp.
5. Luồng **đọc dependency** qua group và luồng **publish artifact** vào hosted là hai cấu hình riêng.
6. Cần kiểm chứng **GAV, JAR/POM, checksum/metadata, consumer resolve** và quyền CI trước khi phát hành chính thức.

### Tài liệu tham khảo chính thức

1. [Gradle – The Maven Publish Plugin](https://docs.gradle.org/current/userguide/publishing_maven.html) — publication, task `publish` và URL release/snapshot.
2. [Gradle – Securing Repositories](https://docs.gradle.org/current/userguide/securing_repositories.html) — credential theo tên repository.
3. [Gradle – Supported Protocols and Credentials](https://docs.gradle.org/current/userguide/supported_repository_protocols.html) — xác thực cho repository.
4. [Gradle – Build Environment Configuration](https://docs.gradle.org/current/userguide/build_environment.html) — `-P` và `ORG_GRADLE_PROJECT_`.
5. [Gradle – Dependency Caching](https://docs.gradle.org/current/userguide/dependency_caching.html) — snapshot/changing dependencies và `--refresh-dependencies`.
6. [Gradle – Declaring Repositories](https://docs.gradle.org/current/userguide/declaring_repositories.html) — các nơi khai báo kho để tải dependency.
7. [Sonatype – Maven Repositories](https://help.sonatype.com/en/maven-repositories.html) — Maven hosted, snapshot và release Version Policy.
8. [Sonatype – Repository Management](https://help.sonatype.com/en/repository-management.html) — hosted/proxy/group và cấu hình repository.
