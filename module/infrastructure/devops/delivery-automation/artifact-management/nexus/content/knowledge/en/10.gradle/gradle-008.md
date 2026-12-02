# Truyền thông tin xác thực qua biến môi trường hoặc cấu hình riêng khi dùng Gradle với Nexus Repository

## 1. Mục tiêu và tình huống

**Sonatype Nexus Repository** thường là điểm tập trung để đội phát triển tải dependency và để CI/CD phát hành artifact. Khi dùng **Gradle** để build ứng dụng JVM, thư viện Maven hoặc plugin nội bộ, có hai luồng truy cập cần bảo vệ:

- **Đọc** dependency từ **Maven Group** (có thể gom Hosted và Proxy); developer, CI và môi trường build cần quyền `browse/read` thích hợp.
- **Xuất bản** kết quả từ plugin `maven-publish` vào **Maven Hosted**; chỉ job phát hành được cấp quyền `add`/`edit` theo chính sách Nexus.

Trong chương **Gradle**, bài học này trả lời: **Làm thế nào truyền username/password hoặc user token vào Gradle mà không ghi secret trong `build.gradle(.kts)` hay Git?** Nội dung áp dụng cho repository format `maven2` của Nexus; với npm hay Docker cần cấu hình client/registry và cơ chế xác thực tương ứng.

Sau khi học, bạn có thể:

1. Phân biệt cấu hình URL repository **được phép commit** với credential **phải quản lý kín**.
2. Dùng cơ chế `PasswordCredentials` của Gradle để lấy credential theo **tên repository** từ project properties.
3. Cấp project properties qua biến môi trường `ORG_GRADLE_PROJECT_...` hoặc `gradle.properties` của người dùng.
4. Cấu hình **Kotlin DSL** và **Groovy DSL** cho luồng đọc Maven Group và publish Maven Hosted.
5. Tổ chức secret injection trong CI/CD, hạn chế quyền, xử lý `401/403` và kiểm thử bằng tài khoản thật.
6. Giải thích rủi ro khi lộ token trong log, lệnh shell, file cấu hình, build scan hoặc máy runner dùng chung.

> **Nguyên tắc:** Tài khoản `admin` của Nexus không phải credential dùng cho build. Sử dụng tài khoản/token riêng cho **read** và **publish**, lưu tại nơi được kiểm soát, không in giá trị ra log. Hướng dẫn dùng API/DSL Gradle phổ biến; hãy đối chiếu với phiên bản Gradle Wrapper và Nexus đang vận hành.

## 2. Phân biệt URL, danh tính và bí mật

Ví dụ hệ thống nội bộ có các repository sau (URL minh họa):

| Đích | Type | URL | Quyền |
|---|---|---|---|
| `maven-public` | Group | `https://nexus.example.internal/repository/maven-public/` | Build/developer chỉ đọc |
| `maven-releases` | Hosted | `https://nexus.example.internal/repository/maven-releases/` | CI publish release |
| `maven-snapshots` | Hosted | `https://nexus.example.internal/repository/maven-snapshots/` | CI publish snapshot |
| `maven-central` | Proxy | Cấu hình bên trong Group | Nexus cache upstream, không phải nơi CI publish |

Các loại giá trị cần được xử lý khác nhau:

| Dữ liệu | Ví dụ | Cách quản lý |
|---|---|---|
| URL repository, định danh kho | `maven-public` | Có thể đặt trong file Gradle của project, review và commit |
| Username của tài khoản kỹ thuật | `gradle-ci-publisher` | Có thể coi là cấu hình nhạy cảm tùy chính sách tổ chức; quản lý cùng secret nếu cần |
| Password hoặc Nexus user token | Giá trị do vault cấp | Chỉ cấp qua Gradle user home được bảo vệ hoặc biến môi trường của CI |
| Build version và GAV | `com.acme:orders-client:1.4.2` | Có thể commit theo quy trình release |
| Role/permission | Read Group, Add/Edit Hosted | Cấp trong Nexus theo nguyên tắc quyền tối thiểu |

**Group không phải đích `publish` mặc định.** Một build có thể resolve dependency thành công qua `maven-public` nhưng bị `405/403` khi cố gửi artifact vào Group; phải cấu hình riêng URL Hosted cùng quyền ghi phù hợp.

### Luồng dữ liệu credential

```mermaid
flowchart LR
    VAULT["Vault / CI secret store"] --> ENV["ORG_GRADLE_PROJECT_*"]
    LOCAL["Gradle User Home: gradle.properties"] --> PROPS["Gradle project properties"]
    ENV --> PROPS
    PROPS --> DSL["PasswordCredentials theo repository name"]
    DSL --> READ["Nexus Maven Group: READ"]
    DSL --> WRITE["Nexus Maven Hosted: PUBLISH"]
```

Sơ đồ mô tả hai nguồn cấu hình có thể được dùng độc lập; không yêu cầu người vận hành sao chép cùng secret vào cả hai nơi. Tài khoản dùng cho Group và Hosted nên tách nhau; mỗi credential được đọc theo **tên repo riêng**.

## 3. Cách khuyến nghị: `credentials(PasswordCredentials)`

Gradle hỗ trợ khai báo **kiểu credential** và **tên repository** để tự tìm giá trị, không cần đặt username/password trong build script. Ví dụ trong Kotlin DSL:

```kotlin
import org.gradle.api.credentials.PasswordCredentials

repositories {
    maven {
        name = "nexusRead"
        url = uri("https://nexus.example.internal/repository/maven-public/")
        credentials(PasswordCredentials::class)
    }
}
```

Từ tên `nexusRead`, Gradle tìm hai **project properties**:

```properties
nexusReadUsername=<username-or-token-user>
nexusReadPassword=<password-or-token-secret>
```

Đối với repository tên `nexusPublish`, cặp tên sẽ là `nexusPublishUsername` và `nexusPublishPassword`. Chữ hoa, chữ thường và spelling của **repository name** phải nhất quán. Gradle hỗ trợ quy ước này cả cho repository dùng để resolve và repository của `maven-publish`.

Ưu điểm của cách khai báo:

- Bí mật không xuất hiện trong `settings.gradle(.kts)` hoặc `build.gradle(.kts)`.
- Gradle tự kiểm tra credential khi một tác vụ cần truy cập repository được bảo vệ; nếu thiếu, sẽ báo thiếu cấu hình trước khi thực hiện tác vụ liên quan.
- Có thể cấp cùng một property qua các nguồn chính thức của Gradle: user `gradle.properties`, biến môi trường project property, hệ thống quản lý secret được tích hợp.
- Không tự viết code xử lý mật khẩu, giảm nguy cơ in lộ trong exception hoặc log.

**Điều kiện:** repo cần được **đặt `name` rõ ràng**. Nếu đổi `name = "nexusRead"` thành `"internal"`, tên property phải đổi thành `internalUsername` / `internalPassword`. Đừng dựa vào tên tự sinh như `Maven` khi bạn cần kiểm soát ổn định.

Theo [Gradle Supported Protocols — Handling credentials](https://docs.gradle.org/current/userguide/supported_repository_protocols.html), typed lookup lấy prefix từ repository name. [Securing Repositories](https://docs.gradle.org/current/userguide/securing_repositories.html) khuyến nghị giữ secret ngoài build script và trung tâm hóa repository declaration.

## 4. Truyền qua biến môi trường: cách dùng trên CI/CD

Gradle ánh xạ biến môi trường có dạng **`ORG_GRADLE_PROJECT_<propertyName>`** thành project property. Với cặp property được chọn:

| Nguồn bí mật trong CI | Tên biến môi trường truyền cho Gradle | Property được tạo |
|---|---|---|
| Secret read username | `ORG_GRADLE_PROJECT_nexusReadUsername` | `nexusReadUsername` |
| Secret read password/token | `ORG_GRADLE_PROJECT_nexusReadPassword` | `nexusReadPassword` |
| Secret publish username | `ORG_GRADLE_PROJECT_nexusPublishUsername` | `nexusPublishUsername` |
| Secret publish password/token | `ORG_GRADLE_PROJECT_nexusPublishPassword` | `nexusPublishPassword` |

Gradle không tự đọc tùy ý biến tên `NEXUS_PASSWORD` khi bạn dùng `credentials(PasswordCredentials)`. Nếu muốn dùng tên này, cần cấu hình `providers.environmentVariable("NEXUS_PASSWORD")` theo cách thủ công, hoặc ánh xạ secret trong runner sang tên `ORG_GRADLE_PROJECT_nexusPublishPassword`.

### Ví dụ biến môi trường được CI secret store chèn

Một job Linux/macOS có thể nhận môi trường như sau:

```text
ORG_GRADLE_PROJECT_nexusReadUsername=<injected-read-username>
ORG_GRADLE_PROJECT_nexusReadPassword=<injected-read-token>
ORG_GRADLE_PROJECT_nexusPublishUsername=<injected-publish-username>
ORG_GRADLE_PROJECT_nexusPublishPassword=<injected-publish-token>
```

**Đây là sơ đồ tên biến**, không phải lệnh để copy một mật khẩu thật vào lịch sử shell. Pipeline nên lấy secret trực tiếp từ **CI secret manager** hoặc vault và chèn vào environment của **đúng bước Gradle**, trong thời gian ngắn nhất. Không bật shell trace (`set -x`), `printenv`, `env`, `echo` token, hoặc upload file chứa biến môi trường thành artifact CI.

Khi cần chạy thủ công, sử dụng giao diện secret injection hoặc terminal được quản lý. Đừng khai báo username/password thật trực tiếp trong commit, lệnh `-P...` hay tham số `-D...`; tham số dòng lệnh có thể lộ qua process list, job log và shell history.

### Ví dụ GitHub Actions minh họa

Đoạn sau minh họa cách liên kết **secrets đã tồn tại trong hệ thống CI** vào tên biến Gradle cho job publish có quyền. Chạy job publish chỉ trên nhánh/tag, môi trường và sự kiện được duyệt:

```yaml
jobs:
  publish:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '21'
      - name: Publish to Nexus Hosted
        env:
          ORG_GRADLE_PROJECT_nexusReadUsername: ${{ secrets.NEXUS_READ_USER }}
          ORG_GRADLE_PROJECT_nexusReadPassword: ${{ secrets.NEXUS_READ_TOKEN }}
          ORG_GRADLE_PROJECT_nexusPublishUsername: ${{ secrets.NEXUS_PUBLISH_USER }}
          ORG_GRADLE_PROJECT_nexusPublishPassword: ${{ secrets.NEXUS_PUBLISH_TOKEN }}
        run: ./gradlew publish --no-daemon
```

Ví dụ dùng Java 21 chỉ để minh họa JDK của **runner**, phải chọn Java được **Gradle Wrapper và dự án** hỗ trợ; JDK chạy Gradle không nhất thiết giống Java mà Nexus server đang dùng. Trong hệ thống thật, pin/review phiên bản action và giới hạn credential theo nhánh/tag hoặc deployment environment. **Không cấp publish secrets cho pull request không đáng tin cậy** vì build scripts và plugin có thể thực thi mã tùy ý.

Không đặt credential trên toàn workflow nếu chỉ một bước cần dùng. Gradle daemon, test/plugin hay subprocess do build khởi chạy có thể nhìn thấy môi trường của process; máy CI nên chạy job ngắn hạn và cô lập.

## 5. Truyền qua `gradle.properties` cá nhân

Trên máy phát triển, Gradle có thể đọc project properties từ file **Gradle User Home**:

```text
Linux/macOS: ~/.gradle/gradle.properties
Windows:      %USERPROFILE%\.gradle\gradle.properties
```

`GRADLE_USER_HOME` có thể thay vị trí mặc định; file nằm tại **Gradle user home thực tế** của user chạy Gradle. Ví dụ nội dung file **cục bộ, không commit**:

```properties
nexusReadUsername=<my-read-username>
nexusReadPassword=<my-read-token-from-vault>
```

Chỉ bổ sung `nexusPublishUsername/Password` trên máy hoặc tài khoản thực sự được phép phát hành. Cấp quyền file hạn chế:

```bash
chmod 600 ~/.gradle/gradle.properties
```

Lệnh phù hợp với hệ Unix. Với Windows, áp dụng ACL riêng cho user chạy Gradle. **`gradle.properties` lưu giá trị ở dạng văn bản**, nên chỉ là một cách tách khỏi Git, không phải kho secret được mã hóa. Trên máy chia sẻ, nên ưu tiên credential manager/vault hoặc injection ngắn hạn; rà soát các process chạy dưới cùng tài khoản OS.

### Phân biệt ba nơi dễ nhầm

| Đường dẫn | Mục đích | Có nên lưu secret? |
|---|---|---|
| `<repo>/gradle.properties` | Cấu hình dự án được chia sẻ | **Không** lưu password/token; có thể commit property không nhạy cảm |
| `~/.gradle/gradle.properties` | Cấu hình cá nhân/CI agent | Có thể dùng nếu file có ACL phù hợp, song vẫn là plaintext |
| `<repo>/gradle/wrapper/gradle-wrapper.properties` | Version/URL distribution của Gradle Wrapper | **Không** phải nơi chứa credentials cho Nexus |

Không thêm secret vào `settings.gradle.kts`, `build.gradle`, `gradlew`, `gradlew.bat` hoặc version catalog. Nếu project đã từng commit secret, phải thu hồi/rotate nó; chỉ xóa khỏi commit mới chưa ngăn được lịch sử Git bị đọc.

Gradle cho phép project property từ `-P`, system property `-Dorg.gradle.project...`, env `ORG_GRADLE_PROJECT_...` và các file `gradle.properties`. Thứ tự ưu tiên có quy tắc cụ thể, cần tra [Build Environment Configuration](https://docs.gradle.org/current/userguide/project_properties.html) theo Gradle version. Một `-P` từ runner hoặc property của user home **có thể ghi đè** giá trị mong muốn từ env; đây là nguyên nhân phổ biến khiến CI dùng nhầm credential.

## 6. Kotlin DSL: cấu hình đọc dependency từ Group

Với dự án Gradle hiện đại, nên khai báo repository tập trung ở **`settings.gradle.kts`** để các module không tự bổ sung endpoint ngoài chính sách:

```kotlin
import org.gradle.api.credentials.PasswordCredentials
import org.gradle.api.initialization.resolve.RepositoriesMode

dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
    repositories {
        maven {
            name = "nexusRead"
            url = uri("https://nexus.example.internal/repository/maven-public/")
            credentials(PasswordCredentials::class)
        }
    }
}
```

Để cấu hình này hoạt động, cung cấp hai property `nexusReadUsername`, `nexusReadPassword` từ env/user `gradle.properties`. Lúc `./gradlew dependencies`, `test` hoặc `build` cần tải artifact từ Group, Gradle dùng credential đọc. `repositoriesMode = FAIL_ON_PROJECT_REPOS` sẽ báo lỗi nếu module cố thêm repository riêng trong `build.gradle(.kts)`, giúp người review nhìn thấy routing ngay tại settings.

**Plugin resolution là luồng riêng.** Nếu build cần Gradle plugin từ private repository, khai báo thêm `pluginManagement.repositories` trong `settings.gradle.kts` với URL và repository name khác, ví dụ `nexusPlugins`, cùng cặp `nexusPluginsUsername/Password`. `dependencyResolutionManagement` không tự thay `pluginManagement`; và một Maven Group chứa runtime dependencies không đương nhiên có Gradle Plugin Marker artifacts.

Nếu hệ thống cố ý cho phép **đọc anonymous**, có thể bỏ `credentials(PasswordCredentials::class)` cho repository được công khai. Khi khai báo typed credentials, Gradle yêu cầu property phù hợp **nếu build sử dụng repository đó**, nên đừng thêm khai báo cho các kho hoàn toàn không dùng xác thực rồi ngạc nhiên khi báo thiếu credential.

## 7. Kotlin DSL: publish riêng vào Maven Hosted

Với library Java, plugin `maven-publish` định nghĩa `MavenPublication`. Trong **`build.gradle.kts`**:

```kotlin
import org.gradle.api.credentials.PasswordCredentials
import org.gradle.api.publish.maven.MavenPublication

plugins {
    `java-library`
    `maven-publish`
}

group = "com.acme.platform"
version = "1.4.2"

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
        }
    }
    repositories {
        maven {
            name = "nexusPublish"
            val target = if (project.version.toString().endsWith("-SNAPSHOT")) {
                "maven-snapshots"
            } else {
                "maven-releases"
            }
            url = uri("https://nexus.example.internal/repository/" + target + "/")
            credentials(PasswordCredentials::class)
        }
    }
}
```

Đoạn code minh họa cấu hình xuất bản của library; Gradle sẽ tìm `nexusPublishUsername` và `nexusPublishPassword` khi tác vụ publish vào Nexus được gọi. `nexusRead*` chỉ phục vụ resolve dependency. Dù cùng máy chủ, không nên dùng chung token nếu có thể tách quyền.

Lưu ý:

1. `group` và `version` của project quyết định GAV mặc định; `artifactId` mặc định từ tên project nếu publication không ghi đè.
2. `maven-publish` gửi POM và artifact gắn với publication. Nếu cần sources/Javadoc, cấu hình `java { withSourcesJar(); withJavadocJar() }` theo yêu cầu dự án.
3. Đường `-SNAPSHOT` trỏ tới Hosted snapshots; release trỏ Hosted releases. Chính sách version/deployment trong Nexus phải tương ứng.
4. `publish` có thể chạy **nhiều publication/repository** nếu dự án định nghĩa nhiều nơi nhận. Khi cần chính xác một đích, chọn task cụ thể như `publishMavenJavaPublicationToNexusPublishRepository` và xem trước task graph.
5. Trước khi publish production, thử `publishToMavenLocal` hoặc publish vào Hosted staging được cho phép; `publishToMavenLocal` không xác minh credentials/network của Nexus.

Hướng dẫn chính thức: [Gradle Maven Publish Plugin](https://docs.gradle.org/current/userguide/publishing_maven.html), trong đó có cách publish release/snapshot và mô hình MavenPublication.

## 8. Cấu hình tương đương bằng Groovy DSL

Các dự án cũ hoặc dự án ưu tiên Groovy thường dùng `settings.gradle` và `build.gradle` thay vì đuôi `.kts`. Quy ước tên repository/property vẫn giống Kotlin DSL.

### Đọc Maven Group — `settings.gradle`

```groovy
import org.gradle.api.credentials.PasswordCredentials
import org.gradle.api.initialization.resolve.RepositoriesMode

dependencyResolutionManagement {
    repositoriesMode = RepositoriesMode.FAIL_ON_PROJECT_REPOS
    repositories {
        maven {
            name = 'nexusRead'
            url = uri('https://nexus.example.internal/repository/maven-public/')
            credentials(PasswordCredentials)
        }
    }
}
```

### Publish Maven Hosted — `build.gradle`

```groovy
import org.gradle.api.credentials.PasswordCredentials
import org.gradle.api.publish.maven.MavenPublication

plugins {
    id 'java-library'
    id 'maven-publish'
}

group = 'com.acme.platform'
version = '1.4.2'

publishing {
    publications {
        mavenJava(MavenPublication) {
            from components.java
        }
    }
    repositories {
        maven {
            name = 'nexusPublish'
            def target = project.version.toString().endsWith('-SNAPSHOT')
                ? 'maven-snapshots'
                : 'maven-releases'
            url = uri('https://nexus.example.internal/repository/' + target + '/')
            credentials(PasswordCredentials)
        }
    }
}
```

Trên cả hai DSL, **tên repo `nexusRead`/`nexusPublish`** chi phối tên project property, không phải URL hay tên publication. Nếu đổi tên repo trong một DSL, đồng bộ lại tên biến môi trường hoặc khóa trong user `gradle.properties`.

## 9. Khi bắt buộc dùng tên biến môi trường tùy chỉnh

Một số tổ chức có kho bí mật/CI lâu đời đặt biến như `NEXUS_READ_USER`, `NEXUS_READ_TOKEN` hoặc `NEXUS_PUBLISH_TOKEN`. Khi không thể đổi tên ở hệ thống CI, có hai cách:

1. **Ánh xạ tại CI**: chèn secret từ tên biến của vault vào `ORG_GRADLE_PROJECT_nexusReadUsername/Password`, `ORG_GRADLE_PROJECT_nexusPublishUsername/Password`. Build script vẫn dùng typed credentials và không cần biết tên secret nguồn. Đây là cách dễ chuẩn hóa cho nhiều repo.
2. **Đọc environment có chủ đích qua Provider API** trong Gradle; chỉ sử dụng với tên biến đã được kiểm soát, khi typed lookup không phù hợp.

Ví dụ Kotlin DSL sử dụng tên `NEXUS_READ_USER` và `NEXUS_READ_TOKEN`:

```kotlin
repositories {
    maven {
        name = "nexusRead"
        url = uri("https://nexus.example.internal/repository/maven-public/")
        credentials {
            username = providers.environmentVariable("NEXUS_READ_USER").orNull
            password = providers.environmentVariable("NEXUS_READ_TOKEN").orNull
        }
    }
}
```

Đây là phương án **cấu hình username/password rõ ràng** chứ không còn dùng typed lookup `credentials(PasswordCredentials::class)`. Nếu không có biến, `orNull` cho ra `null`; request có thể bị `401` hoặc repo không thể xác thực. Khi cần kiểm soát thiếu secret, có thể kiểm tra đầu vào một cách an toàn **mà không in nội dung**, hoặc ưu tiên typed lookup để Gradle tự báo thiếu property khi task cần repository.

Tránh xử lý secret bằng `System.getenv(...)` rồi `println`, `logger.lifecycle` hoặc nội suy vào exception. `providers.environmentVariable(...)` là API chính thức phù hợp hơn cho cấu hình Gradle và các tính năng như configuration cache, nhưng **không khiến secret tự động an toàn** nếu bạn tùy ý truyền nó vào log, task input, artifact hoặc telemetry.

### Dùng fallback giữa property và môi trường

Đối với một dự án buộc phải hỗ trợ hai nguồn đặt tên:

```kotlin
val readUser = providers.gradleProperty("nexusReadUsername")
    .orElse(providers.environmentVariable("NEXUS_READ_USER"))
val readSecret = providers.gradleProperty("nexusReadPassword")
    .orElse(providers.environmentVariable("NEXUS_READ_TOKEN"))

repositories {
    maven {
        name = "nexusRead"
        url = uri("https://nexus.example.internal/repository/maven-public/")
        credentials {
            username = readUser.orNull
            password = readSecret.orNull
        }
    }
}
```

Trong trường hợp này, **project property được ưu tiên** nếu cả hai được cấp; không nhầm thứ tự đó với thứ tự chọn nguồn project properties của Gradle. Chọn **một quy ước chuẩn** cho tổ chức để tránh cùng build lấy username từ nguồn này và password từ nguồn khác mà người vận hành không nhận ra.

## 10. Phân biệt các vùng cấu hình Gradle

Một dự án dùng Nexus có thể có nhiều kiểu tải artifact, không phải tất cả đều sử dụng chung `repositories`:

| Vị trí | Dùng để làm gì? | Secret thích hợp |
|---|---|---|
| `settings.gradle(.kts)` → `pluginManagement.repositories` | Resolve Gradle plugin trong khối `plugins` | Credential đọc plugin repository, có thể là repo riêng |
| `settings.gradle(.kts)` → `dependencyResolutionManagement.repositories` | Resolve dependency của các module | Credential đọc Maven Group |
| `build.gradle(.kts)` → `repositories` | Resolve dependency khi dự án không tập trung repositories ở settings | Credential đọc Group, tuân theo repositoriesMode |
| `build.gradle(.kts)` → `publishing.repositories` | Publish output của `maven-publish` | Credential **ghi Hosted** |
| `buildscript.repositories` | Resolve dependency cho buildscript legacy | Credential riêng nếu hệ thống thực sự sử dụng |

**Hai lỗi cấu hình thường gặp:**

- Khai báo `nexusRead` trong `dependencyResolutionManagement` nhưng plugin `com.example.plugin` vẫn không resolve vì **`pluginManagement` có danh sách kho riêng**.
- Khai báo `nexusPublish` trong `publishing` nhưng dependency runtime vẫn không tải được vì chưa có `repositories` phục vụ **đọc**.

Với mô hình nhiều dự án, có thể tập trung routing ở settings và dùng `RepositoriesMode.FAIL_ON_PROJECT_REPOS` để phát hiện module tự thêm kho. Khi cần một nguồn đáng tin cậy cho namespace nội bộ, cân nhắc **repository content filters / exclusiveContent** theo tài liệu Gradle. Cấu hình đọc có ảnh hưởng đến khả năng bị **dependency confusion**: một package nội bộ có tọa độ trùng artifact ở upstream có thể được resolve từ nguồn ngoài dự kiến nếu thứ tự/filters sai.

**Không nhầm Gradle plugin marker với JAR thường.** Nếu chỉ có Maven Group proxy Central mà không proxy các plugin marker cần thiết, `plugins { ... }` có thể fail dù `implementation("group:artifact:version")` hoạt động. Kiểm tra từng luồng bằng đúng task.

## 11. Phân quyền Nexus phù hợp với secret được cấp

Sự an toàn của credential phụ thuộc cả nơi lưu lẫn **quyền thật** mà token mang trong Nexus:

| Danh tính | Đích | Quyền nên xét | Không nên có |
|---|---|---|---|
| Developer hoặc job dependency-read | Maven Group `maven-public` | `read/browse` | Quyền publish, delete, repository admin |
| Job publish release | Maven Hosted `maven-releases` | `add`; `edit` chỉ khi workflow và policy thực sự cần | Quyền cấu hình Nexus toàn hệ thống |
| Job publish snapshot | Maven Hosted `maven-snapshots` | Quyền ghi trong phạm vi snapshot | Quyền xóa release production |
| Job audit | API/UI repo và artifact được phép | Read/browse hoặc quyền kiểm tra cần thiết | Truy cập vault publish khi không cần |
| Tài khoản `admin` | Quản trị và khôi phục khẩn cấp | Quản trị được bảo vệ | Không xuất hiện trong Gradle/CI |

Trong Nexus, phiên bản/edition, role, content selector và cách định nghĩa repository privilege có thể ảnh hưởng việc quyền `add` hay `edit` được kiểm tra. **Thử publish thật ở Hosted staging** với credential tương ứng trước khi cho phép production. Nếu xuất hiện `403`, xem privilege và deployment policy thay vì cấp `nx-admin` cho CI.

### User token và HTTP authentication

Nexus có cơ chế **user token** trong những cấu hình/edition cho phép. Với kiểu tài khoản/token dùng **Basic authentication** ở Maven repository, Gradle `PasswordCredentials` vẫn nhận hai trường username/password do Nexus cung cấp cho user token. Đừng tự giả định mọi token có thể đặt vào password của username đăng nhập thông thường: xem **hướng dẫn token của đúng instance**. Nếu endpoint thực sự yêu cầu Bearer/header authentication, Gradle hỗ trợ `HttpHeaderCredentials` cho repository phù hợp, nhưng việc chọn header phải dựa trên **cơ chế xác thực đang được Nexus cấu hình**, không suy từ chữ “token”.

Sử dụng HTTPS đáng tin cậy và quản lý vòng đời secret: cấp phát, hạn dùng, rotate, thu hồi khi nhân sự/CI job không còn cần, audit quyền và rà soát thất bại đăng nhập. Xóa secret khỏi máy build sau khi kết thúc nếu là credential tạm thời.

## 12. Kiểm thử mà không làm lộ credential

Để biết cấu hình và quyền thực sự đúng, cần kiểm thử từng tầng:

### 12.1. Kiểm tra trước khi truy cập mạng

1. Chạy Gradle Wrapper chính thức của project, ví dụ `./gradlew --version` (Windows: `gradlew.bat --version`), để biết Gradle/JDK của runner.
2. Kiểm tra **chỉ tên biến** đã được CI cung cấp, tuyệt đối không in giá trị. Ví dụ trong script kiểm tra của CI, chỉ thông báo `nexusReadPassword configured: yes/no` bằng cơ chế được kiểm soát mà không xuất giá trị.
3. Xem Gradle repository `name` trong DSL có khớp tên property không; chú ý phân biệt `nexusReadPassword` với `nexusReaderPassword`.
4. Đảm bảo tài khoản/token tương ứng có quyền Nexus phù hợp và URL dùng **https**.
5. Xem có file user `gradle.properties` cũ hoặc `-P` đang **ghi đè** biến môi trường hay không, nhất là trên runner dùng chung.

Không cần chạy Gradle với `--debug` chỉ để xem mật khẩu. Log chi tiết có thể lộ URL nội bộ và dữ liệu build; khi cần chia sẻ, ẩn host, headers, user/token theo chính sách tổ chức.

### 12.2. Kiểm thử luồng đọc

Với project có dependency ở Nexus:

```bash
./gradlew --refresh-dependencies :app:compileJava --info
```

`:app:compileJava` chỉ là ví dụ task: thay bằng module/task thật sự **resolve dependency**. `--refresh-dependencies` khuyến khích Gradle kiểm tra lại metadata/artifacts nhưng có thể vẫn tận dụng cache hợp lệ; trên runner **mới, cache sạch** hoặc Gradle User Home cô lập thì kết quả phản ánh truy cập mạng tốt hơn. Nếu tách `GRADLE_USER_HOME` để thử, nhớ rằng **user `gradle.properties` cũ sẽ không được đọc**; lúc đó hãy truyền test credentials từ CI env.

Kết quả mong đợi: đúng tọa độ dependency được resolve từ **`maven-public`** bằng tài khoản read. Có thể kiểm tra HTTP status và repository trong log (đã loại bỏ secret) hoặc quan sát server access logs của Nexus để xác nhận request đến đúng kho.

### 12.3. Kiểm thử luồng publish

Xem danh sách task của dự án:

```bash
./gradlew tasks --all
```

Với publication tên `mavenJava` và repository `nexusPublish`, Gradle thường tạo task:

```text
publishMavenJavaPublicationToNexusPublishRepository
```

Có thể kiểm tra cấu hình không phát hành bằng:

```bash
./gradlew publishMavenJavaPublicationToNexusPublishRepository --dry-run
```

**`--dry-run` chỉ cho thấy task graph**, không xác nhận network, password, quyền ghi hoặc artifact có mặt trong Nexus. Sau khi cấu hình staging và cấp phép publish, chạy task thật lên **Hosted staging**, kiểm tra POM/JAR/Gradle module metadata, checksum và xem artifact xuất hiện dưới đúng `groupId:artifactId:version`. Không thử ghi vào Hosted releases production chỉ để “kiểm tra credential”.

Nếu task publish báo thành công nhưng consumer chưa tải được, kiểm tra Group có chứa Hosted vừa publish và quyền đọc Group, thay vì đổi credential publish.

### 12.4. Thử ranh giới quyền âm tính

Khi đã có kho thử nghiệm:

- User `nexusRead` có thể resolve dependency qua Group nhưng **không** publish vào Hosted.
- User `nexusPublish` chỉ ghi Hosted được giao, không có quyền thay role, xóa repository hoặc upload vào Hosted dự án khác.
- Credential không được cấp hoặc bị thu hồi phải cho lỗi xác thực phù hợp; không được fallback sang anonymous nếu kho chứa artifact riêng và chính sách không cho phép.

Những kiểm tra này nên thực hiện trong staging với log được che bí mật. Đừng đưa password thật vào request URL hoặc commit một file thử nghiệm có chứa credential.

## 13. Chẩn đoán các lỗi xác thực và cấu hình

| Triệu chứng | Giả thuyết chính | Bước kiểm tra |
|---|---|---|
| `Missing value for ...Username/Password` hoặc Gradle báo credential chưa cấu hình | Repo `name` sai, biến `ORG_GRADLE_PROJECT_...` sai chính tả/hoa thường, secret chưa inject | So tên repo với tên project property; kiểm tra runner và nguồn cấu hình |
| Build trên máy dev thành công, CI báo `401` | Máy dev dùng `~/.gradle/gradle.properties`, CI chưa có env secret | Cấp đúng `ORG_GRADLE_PROJECT_nexusRead*` trong CI |
| Dùng env mới nhưng vẫn đăng nhập bằng user cũ | Property bị `-P`/system property/user gradle.properties ghi đè | Kiểm tra thứ tự ưu tiên và xóa nguồn cấu hình cũ được phép |
| Gradle download nhận `401 Unauthorized` | Username/token sai, realm hoặc auth challenge | Xác minh Nexus authentication và credential cho Group đúng |
| Gradle download nhận `403 Forbidden` | User đọc thiếu quyền Group hoặc content selector chặn | Xem role/privilege; thử lại bằng đúng tài khoản |
| Publish nhận `403` | Job publish thiếu `add/edit` hoặc target Hosted sai | Kiểm tra `publishing.repositories`, role và repo policy |
| Publish nhận `400/409` | Trùng release, version/snapshot policy hoặc file chưa đúng | Xem HTTP response và deployment policy; không tự bật redeploy |
| Publish nhận `405` hoặc không thấy artifact | Publish vào Group/Proxy hoặc URL API không đúng | Chuyển đúng Maven Hosted, kiểm tra endpoint publish |
| `PKIX path building failed` / SSL handshake | JVM của Gradle runner không tin CA hoặc chứng chỉ server sai | Sửa truststore/CA, hostname/TLS; không bỏ qua xác minh chứng chỉ |
| `407 Proxy Authentication Required` | HTTP proxy doanh nghiệp yêu cầu xác thực | Xem cấu hình network proxy; tách credential proxy khỏi Nexus |
| `Plugin [id: ...] was not found` | `pluginManagement` chưa có private plugin repo/marker | Kiểm tra settings plugin repositories, group/plugin marker và quyền |
| `Could not resolve ...` với HTTP 404 | Sai GAV/version/path, Group thiếu Hosted member | Browse Nexus, kiểm tra Group members, metadata/cache |
| `publishToMavenLocal` thành công, publish Nexus thất bại | Local publish không dùng Nexus network/credentials | Kiểm tra task publish remote thật ở staging |
| Mật khẩu xuất hiện trong build log | Script/plugin tự in env hoặc dòng lệnh chứa secret | Dừng chia sẻ log, thu hồi secret, sửa script/plugin và log retention |
| Credential đúng mà task vẫn dùng repo ngoài | `repositoriesMode`/`pluginManagement`/init script cấu hình chồng chéo | Kiểm tra effective repository routing và Gradle version |

Khi mở ticket sự cố, ghi **Gradle Wrapper version, JDK version, Nexus version, repo URL/type, username hoặc service account ID (nếu được phép), action, HTTP code, thời điểm, CI job ID** và log đã loại bỏ secret. Không cung cấp password, user token, header `Authorization`, URL gắn userinfo hay bản sao `gradle.properties` chứa bí mật.

## 14. Những kiểm soát bảo mật thiết yếu

**Bí mật không nằm trong Git** chỉ là một điều kiện. Các nguồn lộ khác cũng cần được kiểm soát:

| Rủi ro | Ví dụ | Biện pháp |
|---|---|---|
| Commit vô ý | `password = "abc123"` trong `build.gradle.kts` | Dùng typed credentials, secret scanning, review trước merge |
| Shell history/process list | `./gradlew -PnexusPublishPassword=... publish` | Inject env từ secret manager, không đưa secret vào CLI |
| Log/build scan | Task `println(System.getenv())` | Không in env; dùng typed APIs và kiểm tra plugins/build scripts |
| File cấu hình cá nhân bị đọc | `~/.gradle/gradle.properties` dạng plaintext | File ACL, bảo vệ máy, ưu tiên vault với môi trường dùng chung |
| Runner nhiều dự án dùng chung token | Một job khác đọc environment/file | Runner cô lập, secret scope theo job, hủy tài nguyên sau chạy |
| Token quá quyền | Cả read và publish dùng `nx-admin` | Tách tài khoản/role, cấp đúng kho, review định kỳ |
| Token còn hiệu lực sau sự cố | Nhân sự nghỉ việc hoặc CI log bị lộ | Rotation, revoke và audit trên Nexus |
| Kết nối không tin cậy | Dùng HTTP hoặc tắt TLS vì lỗi chứng chỉ | HTTPS, CA tin cậy, hostname/TLS đúng |
| Dependency confusion | Tọa độ nội bộ resolve từ upstream ngoài | Content filtering, Group member order và quyền publish |

Gradle [Securing the Build Tool](https://docs.gradle.org/current/userguide/securing_build_tool.html) nhấn mạnh user `gradle.properties` là plaintext và khuyến nghị Gradle credentials API; [Configuration Cache](https://docs.gradle.org/current/userguide/configuration_cache.html) lưu cấu hình đã tính toán và có cơ chế bảo vệ phù hợp, song vẫn cần hạn chế truy cập các thư mục cache và key. Không tự cho rằng build cache hoặc build scan tự xóa sạch mọi secret nếu build script/plugin của bạn đã làm lộ chúng.

Nếu phát hiện secret bị commit hoặc xuất hiện trong CI log, hành động quan trọng nhất là **thu hồi/rotate secret ở Nexus**, sau đó xóa khỏi mã, log/artifact được phép quản lý và kiểm tra tác động. Chỉ thay dòng trong Git hiện tại là chưa đủ vì lịch sử commit hoặc bản log cũ có thể đã bị đọc.

## 15. Bài thực hành: chuyển dự án Gradle sang credential an toàn

**Bối cảnh:** một nhóm đang dùng Nexus Repository cho ứng dụng Java. Cấu hình ban đầu của dự án có password hardcode:

```groovy
repositories {
    maven {
        url = uri('https://nexus.example.internal/repository/maven-public/')
        credentials {
            username = 'old-ci-user'
            password = 'example-hardcoded-password'
        }
    }
}
```

Đoạn trên là **mẫu sai để phân tích**, chuỗi ví dụ không phải secret thật. Nếu dự án thực tế đã lộ password trong Git, phải thu hồi và cấp mới.

### Nhiệm vụ A — chỉnh sửa cấu hình

1. Chuyển dependency repository về `settings.gradle(.kts)` với `name = "nexusRead"` và `credentials(PasswordCredentials...)`.
2. Thêm `maven-publish` ở module thư viện; tạo publication `mavenJava` và Maven Hosted `name = "nexusPublish"`.
3. Tách URL Hosted snapshot/release theo version, không publish qua Group.
4. Đảm bảo trong Git chỉ có **URL, tên repository và cấu trúc publish**, không có secret.

### Nhiệm vụ B — cấu hình nguồn credential

1. Trên máy dev thử dùng user `~/.gradle/gradle.properties` chỉ có `nexusReadUsername` và `nexusReadPassword`; giới hạn ACL.
2. Trong CI, cấp bốn biến `ORG_GRADLE_PROJECT_nexusReadUsername/Password`, `ORG_GRADLE_PROJECT_nexusPublishUsername/Password` từ secret manager.
3. Thiết kế role sao cho read account không ghi Hosted và publish account không có quyền admin.
4. Đảm bảo publish secret chỉ xuất hiện ở job release được duyệt, không được cấp cho PR không tin cậy.

### Nhiệm vụ C — kiểm thử và ghi bằng chứng

1. Chạy Gradle Wrapper và một task thực sự resolve dependency qua Maven Group bằng cache phù hợp; ghi URL/HTTP kết quả đã che secret.
2. Chạy `tasks --all` và `--dry-run` để xem task publish; **không xem đây là chứng minh quyền remote**.
3. Trên Hosted staging được phép, chạy task publish thực tế và đối chiếu GAV/POM/JAR trên Nexus.
4. Cố ý dùng tài khoản read cho thao tác publish ở staging; xác minh thao tác bị từ chối.
5. Thử bỏ `ORG_GRADLE_PROJECT_nexusPublishPassword` trong job publish và ghi trạng thái fail do thiếu credential, không in giá trị token.

### Kết quả mẫu cần nộp

| Tiêu chí | Bằng chứng đạt |
|---|---|
| Project build scripts | Không có literal password/token, có typed credentials |
| User local config | User `gradle.properties` có ACL hạn chế, không commit |
| CI secret injection | Có đúng bốn biến môi trường với tên property khớp repository name |
| Đọc dependency | Resolve qua Maven Group thành công với read account |
| Publish | MavenPublication xuất bản lên Hosted staging thành công |
| Phân quyền | Read không publish; publish chỉ ghi phạm vi được duyệt |
| Không lộ bí mật | Log không chứa password/token, không truyền qua `-P` |
| Recovery | Có quy trình rotate/revoke token và người phụ trách |

**Tiêu chí đạt:** giải thích rõ quá trình **vault/Gradle User Home → property Gradle → repository credentials → Nexus**, chứng minh tác vụ thật truy cập đúng Group/Hosted với quyền tối thiểu và không để secret xuất hiện trong file được commit, lệnh hoặc log.

## 16. Checklist trước khi áp dụng vào production

- [ ] Đã tách **read Maven Group** và **publish Maven Hosted** theo vai trò.
- [ ] Mỗi repository cần auth có tên ổn định như `nexusRead` hoặc `nexusPublish`.
- [ ] Dùng `PasswordCredentials` hoặc Provider API có kiểm soát, không hardcode giá trị.
- [ ] Tên `ORG_GRADLE_PROJECT_*` khớp chính xác cặp `<repoName>Username/Password`.
- [ ] Credential không được commit trong `build.gradle`, `settings.gradle`, `gradle.properties` của project hoặc wrapper.
- [ ] User `gradle.properties` có ACL phù hợp; trên CI ưu tiên secret injection vào scope job/bước cần thiết.
- [ ] Không cấp token publish cho PR không tin cậy, runner nhiều người dùng hoặc tài khoản không liên quan.
- [ ] Đã kiểm tra `pluginManagement`, `dependencyResolutionManagement` và `publishing` được cấu hình đúng vai trò.
- [ ] Đã test read qua Group với Gradle consumer và publish trên Hosted staging được phép.
- [ ] Đã kiểm tra HTTP status, quyền Nexus, metadata và version policy khi có lỗi.
- [ ] Đã thiết lập HTTPS, CA tin cậy, rotation/revocation và giám sát truy cập.
- [ ] Không in token trong `--debug`, build scan, logs, artifact, test report hoặc exception tùy biến.

## 17. Tài liệu tham khảo

1. [Gradle — Supported Protocols, Handling Credentials](https://docs.gradle.org/current/userguide/supported_repository_protocols.html): typed repository credentials, tên property và điều kiện kiểm tra credential.
2. [Gradle — Build Environment Configuration](https://docs.gradle.org/current/userguide/project_properties.html): `ORG_GRADLE_PROJECT_*`, file `gradle.properties` và thứ tự ưu tiên các nguồn.
3. [Gradle — Securing Repositories](https://docs.gradle.org/current/userguide/securing_repositories.html): tập trung routing, HTTPS, content filters và typed `PasswordCredentials`.
4. [Gradle — The Maven Publish Plugin](https://docs.gradle.org/current/userguide/publishing_maven.html): publication, task publish, URL snapshot/release và cấu hình repository.
5. [Gradle — Securing the Build Tool](https://docs.gradle.org/current/userguide/securing_build_tool.html): quản lý secrets ngoài Git, Gradle User Home và tác động của plugin/script.
6. [Gradle — Configuration Cache](https://docs.gradle.org/current/userguide/configuration_cache.html): bảo vệ cache, Gradle credentials API và môi trường.
7. [Gradle — Declaring Repositories](https://docs.gradle.org/current/userguide/declaring_repositories.html): Maven repository DSL và cách sử dụng HTTPS.
8. [Sonatype Nexus Repository — Repository Types](https://help.sonatype.com/en/repository-types.html): Hosted/Proxy/Group và tác động tới đường đọc/ghi.
9. [Sonatype Nexus Repository — Privileges](https://help.sonatype.com/en/privileges.html): phân quyền repository theo tác vụ, định dạng và người dùng.
10. [Sonatype Nexus Repository — User Tokens](https://help.sonatype.com/en/user-tokens.html): đánh giá tính năng token và cơ chế sử dụng được hỗ trợ ở instance.

**Ghi nhớ:** Để Gradle xác thực với Nexus an toàn, khai báo repository có `name` cố định và `credentials(PasswordCredentials)`, rồi cung cấp `<repoName>Username/Password` qua **`ORG_GRADLE_PROJECT_*` của CI** hoặc **`gradle.properties` cá nhân được bảo vệ**. Tách credential **đọc Group** khỏi credential **publish Hosted**, kiểm thử bằng task thật và tuyệt đối tránh để bí mật đi vào Git, shell history, log hoặc quyền admin quá rộng.
