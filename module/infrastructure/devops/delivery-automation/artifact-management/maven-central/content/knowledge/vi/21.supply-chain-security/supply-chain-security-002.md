# Giới hạn kho và phạm vi groupId để giảm rủi ro nhầm nguồn phụ thuộc

Một dependency Maven được nhận diện bằng tọa độ GAV, nhưng GAV tự nó không nói cho build biết nguồn nào đáng tin để cung cấp artifact. Nếu dự án khai báo đồng thời repository nội bộ và repository công khai mà không giới hạn phạm vi, build có thể tải một package cùng tên từ nguồn ngoài dự kiến. Đây là một dạng **dependency confusion** hoặc **repository shadowing**: kẻ tấn công lợi dụng sự nhập nhằng giữa package nội bộ và package công khai để đưa mã không mong muốn vào quá trình build.

Biện pháp quan trọng là biến repository thành một ranh giới tin cậy có chính sách rõ ràng: chỉ dùng kho đã kiểm soát, gắn từng namespace/groupId với nguồn được phép cung cấp nó, và buộc Maven/Gradle tuân theo cấu hình tập trung. Thứ tự repository hoặc một checksum tải từ cùng nguồn không đủ để chứng minh artifact đến từ đúng publisher.

Bài học thuộc chương **An toàn chuỗi cung ứng** của dịch vụ quản lý và xuất bản thư viện JVM lên Maven Central. Nội dung tập trung vào cách giới hạn repository và phạm vi groupId để giảm nguy cơ nhầm nguồn phụ thuộc trong Maven, Gradle và CI/CD.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích dependency confusion, namespace confusion và repository shadowing.
2. Phân biệt GAV identity với nguồn repository cung cấp artifact.
3. Thiết kế namespace groupId riêng cho component nội bộ và component công khai.
4. Cấu hình Maven mirror để đưa mọi yêu cầu repository qua repository manager nội bộ.
5. Dùng routing rules hoặc chính sách hosted/proxy để ngăn public proxy cung cấp namespace nội bộ.
6. Dùng Gradle content filter và exclusiveContent để ràng buộc groupId vào một repository duy nhất.
7. Tập trung repository declaration trong Gradle settings và kiểm soát plugin repositories riêng.
8. Kết hợp pin version, dependency locking, checksum và signature verification.
9. Kiểm tra nguồn dependency trong CI và xử lý khi phát hiện artifact đến từ repository ngoài chính sách.

## 2. GAV xác định artifact, repository xác định nguồn tải

Một dependency Maven thường có tọa độ:

```text
groupId:    com.acme.platform
artifactId: telemetry-core
version:    1.4.0
```

GAV trả lời câu hỏi **đang yêu cầu component nào**. Repository URL và chính sách phân giải trả lời câu hỏi **build lấy component đó từ đâu**.

Cùng một tọa độ có thể xuất hiện trong nhiều repository. Ví dụ, nhóm có component nội bộ `com.acme.internal:release-helper:2.3.0`, trong khi một public repository có component cùng tọa độ do bên ngoài publish. Nếu build được phép hỏi cả hai nguồn và không có ràng buộc namespace, nguồn không mong muốn có thể cung cấp artifact trước hoặc trở thành nguồn thay thế khi kho nội bộ không có component.

| Thành phần | Chức năng | Câu hỏi bảo mật |
| --- | --- | --- |
| GAV | Định danh component và version | Có đúng groupId/artifactId/version mà nhóm dự kiến không? |
| Repository | Nơi lưu và phục vụ artifact | Nguồn này có được phép cung cấp GAV đó không? |
| Mirror/proxy | Điểm truy cập thay thế hoặc trung gian | Chính sách upstream có ngăn namespace nội bộ đi ra public không? |
| Content filter | Giới hạn tọa độ mà repository được phép phục vụ | Repository này có được hỏi về groupId đó không? |
| Checksum/signature | Kiểm tra byte và chữ ký | Artifact có đúng nội dung và được ký bởi khóa đã tin cậy không? |

Một dependency có GAV đúng vẫn có thể đến từ nguồn sai. Ngược lại, tải qua HTTPS chỉ bảo vệ kết nối đến endpoint; HTTPS không tự xác nhận package được publish bởi đúng nhóm sở hữu namespace.

## 3. Dependency confusion xảy ra như thế nào?

Giả sử tổ chức có một thư viện nội bộ:

```text
com.acme.internal:release-helper:1.2.0
```

Build được cấu hình với cả repository nội bộ và Maven Central. Repository nội bộ tạm thời không có artifact do cấu hình sai, cache bị xóa hoặc module chưa được publish. Một người ngoài biết tên package có thể publish component trùng tọa độ hoặc tạo một biến thể cùng tên trong namespace công khai mà build đang tìm kiếm. Nếu chính sách phân giải cho phép lấy package từ public repository, build có thể tải mã ngoài dự kiến.

```mermaid
flowchart TD
    A["Build yêu cầu com.acme.internal:release-helper:1.2.0"] --> B["Repository nội bộ"]
    B --> C{"Artifact nội bộ có sẵn?"}
    C -->|"Có"| D["Tải artifact nội bộ"]
    C -->|"Không / lỗi"| E["Build hỏi public repository"]
    E --> F["Package cùng tên hoặc nguồn thay thế"]
    F --> G["Artifact ngoài dự kiến đi vào build"]
    G --> H["Mã không tin cậy chạy trong compile/test/plugin/CI"]
```

Rủi ro không chỉ nằm ở dependency trực tiếp. POM của một thư viện có thể khai báo dependency bắc cầu; plugin build cũng có dependency riêng; build script có thể tải plugin hoặc artifact trước khi compile. Vì vậy, chỉ kiểm tra danh sách dependency trực tiếp là chưa đủ.

Các dạng nhầm nguồn thường gặp:

- **Dependency confusion:** package công khai được tạo để trùng hoặc cạnh tranh với package nội bộ.
- **Repository shadowing:** một repository ít tin cậy cung cấp tọa độ mà nhóm nghĩ sẽ đến từ repository đáng tin hơn.
- **Typosquatting:** groupId hoặc artifactId gần giống tên thật, ví dụ `com.acrne` thay cho `com.acme`.
- **Namespace leakage:** build gửi tên package nội bộ tới public repository trong lúc dò tìm artifact, làm lộ tên module hoặc dự án nội bộ.
- **Plugin repository confusion:** plugin hoặc plugin marker được tải từ nguồn ngoài chính sách, rồi chạy code trong quá trình build.

Gradle mô tả repository được khai báo là một tuyên bố tin cậy: repository có thể cung cấp artifact hoặc metadata mà build sẽ sử dụng. OWASP cũng khuyến nghị buộc client dùng repository nội bộ đã được kiểm duyệt và ràng buộc package riêng vào namespace của tổ chức. [OWASP — CI/CD Security Risks: Dependency Chain Abuse](https://owasp.github.io/www-project-top-10-ci-cd-security-risks/CICD-SEC-03-Dependency-Chain-Abuse/) và [Gradle — Securing Repositories](https://docs.gradle.org/current/userguide/securing_repositories.html).

## 4. Thiết kế groupId như một ranh giới sở hữu

GroupId nên phản ánh namespace mà tổ chức thực sự kiểm soát. Với thư viện công khai, dùng namespace có thể chứng minh quyền sở hữu theo quy trình của Maven Central. Với component chỉ dùng nội bộ, chọn một nhánh groupId riêng, nhất quán và không tái sử dụng tùy tiện.

Ví dụ quy ước:

| Phạm vi | GroupId ví dụ | Nguồn được phép |
| --- | --- | --- |
| Thư viện công khai | `com.acme.platform` | Maven Central release repository |
| Thư viện nội bộ | `com.acme.internal` | Hosted repository nội bộ |
| Plugin build nội bộ | `com.acme.build` | Hosted repository nội bộ |
| Dependency open source | `org.slf4j`, `com.fasterxml.jackson` | Proxy đã kiểm duyệt tới Maven Central |

Quy ước groupId phải được ghi thành chính sách của tổ chức. Chỉ đặt tên `com.acme.internal` chưa đủ nếu bất kỳ repository công khai nào vẫn được phép cung cấp group này.

Các nguyên tắc:

1. Dùng domain hoặc namespace mà tổ chức kiểm soát; tránh các groupId chung chung như `internal`, `company` hoặc `test`.
2. Tách groupId cho package nội bộ khỏi groupId dùng để phát hành công khai khi có thể.
3. Đăng ký/xác minh namespace công khai theo quy trình của Central để người khác không thể tự nhận quyền publish namespace đó.
4. Không publish package nội bộ lên public repository chỉ để giải quyết lỗi resolve tạm thời.
5. Không để package nội bộ dùng tọa độ có thể bị một nhóm không liên quan đăng ký trên public registry.
6. Ghi rõ chủ sở hữu groupId, repository nguồn và nhóm có quyền publish.
7. Áp dụng quy tắc cho cả dependency, plugin, parent POM và BOM.

Nếu tổ chức dùng chung một groupId cho artifact công khai và nội bộ, repository manager phải có chính sách định tuyến chính xác theo GAV hoặc groupId. Tách namespace sẽ đơn giản hóa chính sách và giảm khả năng cấu hình sai.

## 5. Maven: đưa repository qua một mirror nội bộ

Maven cho phép cấu hình mirror trong `settings.xml`. Mirror thay thế repository ID được chỉ định bằng endpoint mirror. Một cách phổ biến trong doanh nghiệp là đưa mọi yêu cầu remote repository qua một repository manager như Nexus Repository hoặc Artifactory.

Ví dụ `settings.xml`:

```xml
<settings>
  <mirrors>
    <mirror>
      <id>acme-maven</id>
      <name>Acme approved Maven repositories</name>
      <url>https://repo.acme.example/repository/maven-all/</url>
      <mirrorOf>*</mirrorOf>
    </mirror>
  </mirrors>

  <servers>
    <server>
      <id>acme-maven</id>
      <username>ACME_REPOSITORY_USER</username>
      <password>ACME_REPOSITORY_PASSWORD</password>
    </server>
  </servers>
</settings>
```

Trong ví dụ:

- `mirrorOf` bằng `*` khiến các repository remote mà Maven gặp được chuyển qua mirror này.
- URL trỏ tới một endpoint group/virtual do repository manager cung cấp.
- `server.id` phải khớp với `mirror.id` để Maven lấy đúng credential.
- Repository manager quyết định artifact nào đến từ hosted repository nội bộ và artifact nào được proxy từ public repository.
- Credential chỉ cấp quyền đọc cho build job; quyền publish dành riêng cho release job.

Một mirror chỉ thay thế nguồn truy cập. Nó không tự tạo chính sách phân biệt groupId nội bộ với public. Chính sách đó phải được thực hiện ở repository manager.

### 5.1. Vì sao mirrorOf=* cần đi cùng routing rules?

Giả sử endpoint `maven-all` là group repository gồm:

- Hosted repository `maven-internal` chứa component nội bộ.
- Proxy repository `maven-central-proxy` lấy dependency từ Maven Central.
- Group repository `maven-all` là điểm truy cập duy nhất của build.

Nếu public proxy được phép hỏi Maven Central về `com/acme/internal/**`, namespace nội bộ vẫn có thể bị lộ hoặc bị shadow. Hãy cấu hình routing rule/content selector trên public proxy để **block** đường dẫn groupId nội bộ, đồng thời chỉ cho hosted internal repository phục vụ các groupId đó.

```mermaid
flowchart TD
    A["Maven build"] --> B["mirrorOf=*"]
    B --> C["Repository manager: maven-all"]
    C --> D{"GroupId thuộc namespace nội bộ?"}
    D -->|"Có"| E["Hosted internal repository"]
    D -->|"Không"| F["Approved public proxy"]
    E --> G["Artifact nội bộ"]
    F --> H["Artifact public đã qua policy"]
```

Routing rule nên áp dụng trên mọi proxy có thể truy cập nguồn public, không chỉ một proxy chính. Với groupId `com.acme.internal`, đường dẫn Maven tương ứng bắt đầu bằng `com/acme/internal/`. Chặn namespace ở proxy bảo đảm package nội bộ không bị tìm kiếm trên upstream công khai.

Nếu một dự án chỉ cần dependency nội bộ, có thể dùng endpoint hosted/internal-only không có public upstream. Đây là lựa chọn đơn giản và chặt hơn một virtual repository pha trộn nhiều nguồn.

Sonatype khuyến nghị dùng routing rules để giới hạn request tới external repository và block namespace component nội bộ nhằm giảm dependency confusion. [Sonatype — Repository Manager Concepts: Routing Rules](https://help.sonatype.com/en/repository-manager-concepts.html).

### 5.2. mirrorOf không phải bộ lọc theo groupId

`mirrorOf` chọn repository theo repository ID hoặc biểu thức mirror, không dựa trên groupId/artifactId. Ví dụ:

| Biểu thức | Ý nghĩa |
| --- | --- |
| `central` | Chỉ mirror repository có ID `central` |
| `*` | Match mọi repository ID |
| `external:*` | Match repository external, loại localhost và file-based |
| `repo1,repo2` | Match hai repository ID được nêu |
| `*,!repo1` | Match mọi repository trừ `repo1` |

Maven chọn một mirror phù hợp cho repository; mirror không hợp nhất nhiều mirror thành một danh sách nguồn. Nếu muốn một endpoint đại diện cho nhiều upstream, dùng repository manager group/virtual repository.

Không nhầm `mirrorOf=*` với chính sách groupId. Nếu endpoint mirror cho phép mọi groupId được tìm trên mọi upstream, rủi ro dependency confusion vẫn còn. [Apache Maven — Using Mirrors for Repositories](https://maven.apache.org/guides/mini/guide-mirror-settings).

### 5.3. Kiểm soát repository khai báo trong POM

Một POM hoặc POM bắc cầu có thể khai báo thêm `<repositories>` và `<pluginRepositories>`. Mirror trong `settings.xml` giúp Maven áp dụng chính sách mirror khi phân giải các repository đó. Vì vậy, kiểm tra cả:

- `<repositories>` cho dependency.
- `<pluginRepositories>` cho Maven plugin.
- `<distributionManagement>` cho publish destination.
- Active profiles trong `settings.xml`.
- Mirror được áp dụng trong effective settings.

`distributionManagement` là đích deploy, không phải nguồn resolve dependency. Không để cấu hình publish credential xuất hiện trong POM chia sẻ; giữ credential trong `settings.xml` hoặc secret store của CI.

Maven 3.10.0 và Maven 4 có thêm cơ chế ràng buộc credential của server với repository origins được biết từ settings/mirrors. Điều này giúp giảm nguy cơ một POM khai báo repository khác nhưng dùng trùng server ID để nhận credential. Dù vậy, vẫn cần kiểm soát endpoint và không cấp credential cho repository không tin cậy. [Apache Maven — Settings Reference](https://maven.apache.org/settings.html).

## 6. Maven repository policy: release, snapshot và checksum

Mỗi repository khai báo trong Maven có thể bật/tắt release và snapshot riêng. Không nên để repository snapshot không kiểm soát phục vụ release dependency hoặc ngược lại.

Ví dụ khai báo repository nội bộ trong profile:

```xml
<profiles>
  <profile>
    <id>acme-internal</id>
    <repositories>
      <repository>
        <id>acme-internal-releases</id>
        <url>https://repo.acme.example/repository/maven-releases/</url>
        <releases>
          <enabled>true</enabled>
          <checksumPolicy>fail</checksumPolicy>
        </releases>
        <snapshots>
          <enabled>false</enabled>
        </snapshots>
      </repository>
    </repositories>
  </profile>
</profiles>

<activeProfiles>
  <activeProfile>acme-internal</activeProfile>
</activeProfiles>
```

`checksumPolicy=fail` yêu cầu Maven thất bại nếu checksum mà repository cung cấp không khớp artifact đã tải. Đây là biện pháp phát hiện lỗi truyền tải hoặc nội dung không nhất quán. Nếu attacker kiểm soát cả artifact lẫn checksum trên cùng repository, checksum đó không chứng minh nguồn gốc. Với artifact quan trọng, cần checksum được xác minh từ nguồn độc lập hoặc chữ ký gắn với khóa đã tin cậy.

Một số nguyên tắc bổ sung:

- Không dùng version `LATEST`, `RELEASE`, version range hoặc dynamic version cho dependency quan trọng trong release build.
- Pin version cụ thể và quản lý tập trung bằng parent/BOM.
- Pin version Maven plugin trong `pluginManagement`.
- Kiểm soát `pluginRepositories` như dependency repositories vì plugin có thể chạy code trong build.
- Không bật snapshots trong release repository nếu không có nhu cầu rõ ràng.
- Dùng HTTPS và xác minh chứng thư endpoint; không tắt TLS validation để vượt lỗi cấu hình.
- Không cấp quyền deploy cho token dùng trong job chỉ resolve dependency.

## 7. Gradle: tập trung repository declaration trong settings

Gradle có thể khai báo repository trong từng `build.gradle(.kts)`, nhưng điều này khiến subproject dễ thêm nguồn tải ngoài chính sách. Với build cần kiểm soát tập trung, khai báo repository trong `settings.gradle.kts` và đặt `repositoriesMode` rõ ràng.

Ví dụ:

```kotlin
dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)

    repositories {
        mavenCentral()
    }
}
```

Các chế độ:

| Chế độ | Hành vi |
| --- | --- |
| `PREFER_PROJECT` | Mặc định; repository trong project có thể ghi đè repository trong settings |
| `PREFER_SETTINGS` | Repository trong settings được ưu tiên; khai báo ở project bị bỏ qua và có cảnh báo |
| `FAIL_ON_PROJECT_REPOS` | Build thất bại nếu project khai báo repository riêng |

Với build nhạy cảm, `FAIL_ON_PROJECT_REPOS` bảo đảm subproject không tự thêm repository dependency. Nó không thay thế chính sách cho plugin repositories; plugin được cấu hình riêng trong `pluginManagement.repositories`.

### 7.1. Giới hạn groupId bằng content filter

Nếu repository nội bộ chỉ được phép phục vụ groupId của tổ chức, dùng content filter:

```kotlin
dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)

    repositories {
        maven {
            name = "acmeInternal"
            url = uri("https://repo.acme.example/repository/maven-internal/")

            credentials {
                username = providers.environmentVariable("ACME_REPO_USER").orNull
                password = providers.environmentVariable("ACME_REPO_PASSWORD").orNull
            }

            content {
                includeGroupAndSubgroups("com.acme.internal")
            }
        }

        mavenCentral {
            content {
                excludeGroupAndSubgroups("com.acme.internal")
            }
        }
    }
}
```

`includeGroupAndSubgroups("com.acme.internal")` cho phép group chính và các group con như `com.acme.internal.build`, nhưng không match `com.acme.internalized`. Đây là ranh giới theo dấu chấm của groupId, không phải so khớp chuỗi tiền tố tùy ý.

Content filter loại repository khỏi quá trình truy vấn với tọa độ không thuộc phạm vi. Nó giảm cả khả năng tải nhầm artifact lẫn việc public repository nhìn thấy tên package nội bộ.

### 7.2. Dùng exclusiveContent khi groupId phải đến từ đúng một nguồn

Content filter thông thường không độc quyền. Nếu repository A include group `com.acme.internal`, repository B vẫn có thể được hỏi về cùng group đó nếu B cũng cho phép hoặc không có filter. Khi một namespace chỉ được phép đến từ một repository, dùng `exclusiveContent`:

```kotlin
dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)

    repositories {
        exclusiveContent {
            forRepository {
                maven {
                    name = "acmeInternal"
                    url = uri("https://repo.acme.example/repository/maven-internal/")

                    credentials {
                        username = providers.environmentVariable("ACME_REPO_USER").orNull
                        password = providers.environmentVariable("ACME_REPO_PASSWORD").orNull
                    }
                }
            }

            filter {
                includeGroupAndSubgroups("com.acme.internal")
            }
        }

        mavenCentral()
    }
}
```

Với cấu hình này, group `com.acme.internal` chỉ được resolve từ repository `acmeInternal`. Gradle không hỏi Maven Central về tọa độ đó, kể cả khi artifact không tồn tại ở repository nội bộ. Đây là điểm khác biệt cốt lõi giữa include filter thông thường và exclusive content.

`includeGroupAndSubgroups` được giới thiệu trong Gradle 8.1. Nếu dùng phiên bản cũ hơn, liệt kê các group chính xác bằng `includeGroup(...)` hoặc dùng regex đã được kiểm thử. Không dùng regex tiền tố quá rộng, vì có thể match nhầm groupId lân cận. [Gradle — Filtering Repository Content](https://docs.gradle.org/current/userguide/filtering_repository_content.html).

## 8. Repository cho plugin cũng cần được giới hạn

Dependency của ứng dụng và plugin build được resolve qua các cấu hình khác nhau. Trong Gradle, `pluginManagement.repositories` nằm trong `settings.gradle(.kts)` và độc lập với `dependencyResolutionManagement.repositories`.

Ví dụ:

```kotlin
pluginManagement {
    repositories {
        gradlePluginPortal()
        maven {
            name = "acmePluginRepository"
            url = uri("https://repo.acme.example/repository/gradle-plugins/")

            content {
                includeGroupAndSubgroups("com.acme.build")
            }
        }
    }
}
```

Plugin nội bộ nên có groupId riêng, ví dụ `com.acme.build`, và chỉ được resolve từ repository nội bộ. Các plugin public được lấy từ Gradle Plugin Portal hoặc repository public đã được tổ chức phê duyệt.

Nếu dùng `exclusiveContent` trong `pluginManagement`, Gradle cũng kiểm soát việc project thêm `buildscript.repositories`; cần khai báo đầy đủ plugin repositories tại settings hoặc chọn content filter phù hợp. Không bỏ qua `buildscript` classpath khi audit: một plugin cũ khai báo trong `buildscript.dependencies` cũng có thể chạy code trong quá trình build.

## 9. Khóa version và xác minh artifact sau khi đã giới hạn nguồn

Repository policy quyết định nguồn nào được phép cung cấp tọa độ. Nó nên được kết hợp với kiểm soát version và nội dung.

### 9.1. Pin version cụ thể

Dùng version cố định trong Maven/Gradle và BOM. Tránh dynamic version, range, `LATEST` hoặc `RELEASE` trong release build. Một version cụ thể không tự bảo đảm nguồn đúng, nhưng giảm việc build tự chuyển sang version mới do metadata của repository thay đổi.

### 9.2. Gradle dependency locking

Dependency locking ghi lại version đã được resolve để lần build sau dùng cùng version cho các configuration đã lock:

```kotlin
allprojects {
    dependencyLocking {
        lockAllConfigurations()
    }
}
```

Tạo hoặc cập nhật lock state có chủ đích:

```bash
./gradlew dependencies --write-locks
```

Commit lockfile vào version control và review thay đổi khi nâng dependency. Locking khóa version; nó không thay thế repository content filters và không tự chứng minh artifact được tải từ đúng nguồn.

### 9.3. Gradle dependency verification

Gradle hỗ trợ kiểm tra checksum và chữ ký của artifact qua `gradle/verification-metadata.xml`. Ví dụ khởi tạo metadata:

```bash
./gradlew --write-verification-metadata sha256,pgp build
```

Sau khi tạo file, review từng checksum và public key trước khi tin cậy. Lệnh bootstrap ghi nhận dữ liệu của artifact đang được resolve; nếu build đã tải nhầm package, việc bootstrap có thể vô tình ghi nhận chính package sai đó. Với dependency quan trọng, đối chiếu checksum từ website chính thức hoặc xác minh fingerprint chữ ký qua kênh độc lập trước khi commit metadata.

Checksum xác nhận byte không đổi so với giá trị đã ghi nhận. Chữ ký cho biết artifact được ký bằng khóa nào; người review vẫn phải xác minh khóa đó thuộc đúng publisher. Dùng cả hai khi có thể. [Gradle — Dependency Verification](https://docs.gradle.org/current/userguide/dependency_verification.html).

### 9.4. Maven checksum và signature

Maven có thể yêu cầu checksum mismatch làm build thất bại bằng `checksumPolicy=fail`. Đối với chữ ký, có thể xác minh file `.asc` bằng GnuPG và fingerprint publisher đã kiểm tra. Không coi checksum tải từ cùng endpoint là bằng chứng độc lập về publisher.

Maven dependency resolution không có cùng định dạng verification metadata mặc định như Gradle. Tổ chức có thể bổ sung kiểm tra qua repository manager, CI policy, script xác minh chữ ký/checksum hoặc công cụ SCA. Điều quan trọng là chính sách phải bao phủ cả dependency bắc cầu và plugin, không chỉ dependency trực tiếp.

## 10. Kiểm tra dependency tree và nguồn repository trong CI

Một pipeline nên kiểm tra ít nhất bốn điều:

1. Repository declaration có đúng danh sách được phê duyệt không?
2. GroupId nội bộ có bị hỏi ở public repository không?
3. Version đã pin và dependency verification/lock state có được review không?
4. Plugin, parent POM và dependency bắc cầu có tuân theo cùng chính sách không?

Các lệnh hữu ích:

```bash
# Maven: xem dependency tree của project
mvn -B dependency:tree

# Maven: xem effective POM để rà repository và pluginRepository
mvn help:effective-pom

# Maven: xem mirror và profile trong effective settings
mvn help:effective-settings

# Gradle: xem dependency graph
./gradlew dependencies

# Gradle: xem lý do một module/version được chọn
./gradlew dependencyInsight --dependency telemetry-core --configuration runtimeClasspath

# Gradle: chạy build với dependency verification strict (mặc định)
./gradlew --dependency-verification strict build
```

Các lệnh `dependency:tree` và `dependencies` hiển thị dependency graph, không nhất thiết cung cấp bằng chứng đầy đủ về repository origin cho từng byte đã tải. Kết hợp chúng với log/audit của repository manager, build scan hoặc log resolve có kiểm soát để xác định nguồn thực tế.

Không bật debug log tràn lan trong CI nếu có thể lộ credential hoặc thông tin nội bộ. Nếu cần điều tra, lọc secret trước khi lưu hoặc chia sẻ log.

### 10.1. Kiểm tra repository declaration trong pull request

- Chặn thay đổi thêm repository mới nếu không có review của nhóm sở hữu build platform.
- Kiểm tra `repositories`, `pluginRepositories`, `pluginManagement` và `buildscript.repositories`.
- Kiểm tra `settings.gradle(.kts)` và các init script được CI áp dụng.
- Kiểm tra Maven `settings.xml`, mirror và active profiles của runner.
- Không cho pull request từ fork nhận publish token hoặc credential đọc repository vượt quá quyền cần thiết.
- Dùng read-only token cho dependency resolution; token publish chỉ xuất hiện trong job release tin cậy.

## 11. Repository manager: nơi thực thi chính sách tập trung

Một repository manager không chỉ là cache. Nó là nơi tổ chức có thể:

- Lưu component nội bộ trong hosted repository.
- Proxy Maven Central và upstream được phê duyệt.
- Gom nhiều hosted/proxy repository thành group hoặc virtual endpoint.
- Dùng routing rule để block groupId nội bộ khỏi public proxy.
- Chặn component có vấn đề theo chính sách bảo mật/license.
- Lưu log request để điều tra nguồn dependency.
- Giới hạn quyền deploy theo repository và service account.

Mô hình thường dùng:

| Repository | Vai trò | Chính sách |
| --- | --- | --- |
| `maven-internal` | Hosted artifact nội bộ | Chỉ CI/release identity được publish; developer/CI khác chỉ read |
| `maven-central-proxy` | Proxy Maven Central | Chỉ proxy upstream đã phê duyệt; block namespace nội bộ |
| `maven-approved` | Group/virtual endpoint | Là URL duy nhất client được phép dùng |
| `maven-staging` | Staging hoặc kiểm thử nội bộ nếu tổ chức cần | Không được tự động xem là public release |

Không để developer tự cấu hình endpoint tùy ý trong mỗi project. Đặt URL chuẩn, routing rule và quyền trên repository manager; build client chỉ cần biết một endpoint được tổ chức quản lý.

## 12. Xử lý khi phát hiện dependency đến từ nguồn sai

Nếu build phát hiện artifact của namespace nội bộ xuất hiện trong public proxy hoặc checksum/signature không khớp, xử lý như một sự cố chuỗi cung ứng:

1. Dừng release job và ngăn artifact đáng ngờ đi vào package phát hành.
2. Lưu GAV, version, repository URL, thời điểm, checksum, dependency path và log repository manager.
3. Xác định build nào đã tải artifact và artifact có được đưa vào output hay không.
4. Tạm block groupId/GAV ở proxy hoặc virtual repository; bảo đảm hosted internal repo là nguồn duy nhất.
5. Xóa hoặc quarantine cache sai theo quy trình repository manager sau khi đã lưu bằng chứng.
6. Xác minh artifact đúng từ nguồn độc lập, checksum và chữ ký publisher.
7. Kiểm tra dependency bắc cầu, plugin và build script có cùng nguồn sai không.
8. Xoay credential nếu log hoặc build có khả năng làm lộ secret.
9. Rebuild từ môi trường sạch sau khi sửa repository policy.
10. Ghi lại nguyên nhân gốc và cập nhật rule/CI gate để ngăn tái diễn.

Không chỉ xóa cache local rồi chạy lại. Nếu repository manager vẫn định tuyến sai, build tiếp theo có thể tải lại cùng artifact.

## 13. Bài thực hành: cô lập namespace nội bộ khỏi Maven Central

**Bối cảnh:** Acme có hai nhóm component:

```text
com.acme.internal:release-helper:2.3.0
com.acme.internal:build-conventions:1.7.0

org.slf4j:slf4j-api:2.0.17
com.fasterxml.jackson.core:jackson-databind:2.19.0
```

Hai group đầu là package nội bộ; hai group sau là dependency public. Một dự án Maven và một dự án Gradle cùng sử dụng các component này.

### Phần A — Maven

1. Tạo hosted repository cho `com.acme.internal`.
2. Tạo public proxy tới Maven Central và cấu hình routing rule block `com/acme/internal/**`.
3. Tạo group endpoint gồm hosted internal và public proxy.
4. Cấu hình Maven mirror `mirrorOf=*` tới group endpoint.
5. Đảm bảo `server.id` trùng `mirror.id` và credential chỉ có quyền read.
6. Chạy `mvn help:effective-settings`, `mvn help:effective-pom` và `mvn dependency:tree`.
7. Kiểm tra repository manager log: group nội bộ chỉ được phục vụ từ hosted internal; public dependency được lấy từ proxy.

### Phần B — Gradle

1. Đưa repository declaration vào `settings.gradle.kts`.
2. Đặt `RepositoriesMode.FAIL_ON_PROJECT_REPOS`.
3. Dùng `exclusiveContent` để `com.acme.internal` chỉ resolve từ hosted internal.
4. Khai báo Maven Central cho dependency public.
5. Đưa plugin repository vào `pluginManagement.repositories` và giới hạn plugin nội bộ.
6. Bật dependency locking và dependency verification.
7. Chạy `dependencyInsight` cho `release-helper` và kiểm tra log repository.

### Phần C — Kiểm tra tình huống tấn công

1. Giả lập hosted internal không có `release-helper:2.3.0`.
2. Xác nhận Maven proxy không hỏi Maven Central cho đường dẫn `com/acme/internal`.
3. Xác nhận Gradle không hỏi Maven Central cho group `com.acme.internal`.
4. Thêm một repository mới trong subproject Gradle và xác nhận build thất bại do `FAIL_ON_PROJECT_REPOS`.
5. Thay đổi checksum của artifact thử nghiệm và xác nhận dependency verification thất bại.
6. Ghi lại log, GAV, repository origin và cách khắc phục.

### Câu hỏi đánh giá

1. Vì sao GAV đúng chưa đủ để chứng minh dependency đáng tin?
2. Dependency confusion khai thác sự nhập nhằng nào giữa private và public repository?
3. `mirrorOf=*` có tự giới hạn groupId không?
4. Vì sao Maven cần routing rule ở repository manager?
5. Content filter và `exclusiveContent` khác nhau thế nào trong Gradle?
6. Vì sao `FAIL_ON_PROJECT_REPOS` có ích trong build nhiều subproject?
7. `pluginManagement.repositories` có nằm trong cùng cấu hình với `dependencyResolutionManagement.repositories` không?
8. Dependency locking có xác minh repository origin không?
9. Checksum lấy từ cùng repository có đủ chứng minh publisher không?
10. Vì sao cần review metadata do Gradle bootstrap tạo ra?
11. Nếu private artifact không có trong hosted repo, vì sao public proxy không được phép làm fallback?
12. Nếu phát hiện artifact sai nguồn đã được tải, vì sao chỉ xóa local cache là chưa đủ?

**Đáp án gợi ý:**

| Câu | Đáp án |
| --- | --- |
| 1 | GAV chỉ định danh component; repository origin và verification mới cho biết nguồn và nội dung có được tin cậy không. |
| 2 | Build có thể hỏi cả private lẫn public repository; package công khai trùng tên hoặc version cao hơn có thể được chọn. |
| 3 | Không. `mirrorOf=*` chọn repository ID; groupId routing phải được thực thi ở repository manager. |
| 4 | Để public proxy không truy vấn upstream cho namespace nội bộ và chỉ hosted internal được phép phục vụ group đó. |
| 5 | Content filter giới hạn repository được hỏi nhưng không độc quyền; `exclusiveContent` bảo đảm coordinate chỉ resolve từ repository được chỉ định. |
| 6 | Ngăn subproject tự thêm repository ngoài danh sách tập trung. |
| 7 | Không. Plugin repositories được khai báo riêng trong `pluginManagement`. |
| 8 | Không. Locking giữ version; nó không chứng minh nguồn repository. |
| 9 | Không. Artifact và checksum cùng nguồn có thể cùng bị thay thế. |
| 10 | Vì bootstrap ghi nhận dữ liệu đang resolve; nếu nguồn đã bị compromise thì metadata có thể ghi nhận artifact sai. |
| 11 | Để build fail rõ ràng thay vì âm thầm nhận package public cùng tên. |
| 12 | Repository manager hoặc cấu hình build vẫn có thể phục vụ lại artifact sai ở lần build tiếp theo. |

## 14. Checklist giới hạn repository và groupId

**Namespace và GAV**

- [ ] GroupId nội bộ nằm trong namespace tổ chức kiểm soát.
- [ ] GroupId public đã được đăng ký/xác minh theo quy trình publisher.
- [ ] Không dùng chung namespace không rõ quyền sở hữu giữa package nội bộ và public.
- [ ] Dependency, plugin, parent POM và BOM đều tuân theo quy ước groupId.

**Maven**

- [ ] Mirror nội bộ được cấu hình trong `settings.xml`.
- [ ] Mirror ID khớp server ID dùng cho credential.
- [ ] Repository manager có hosted internal và approved public proxy.
- [ ] Routing rules block namespace nội bộ khỏi mọi public proxy.
- [ ] `repositories` và `pluginRepositories` không mở thêm nguồn ngoài chính sách.
- [ ] Version dependency và plugin được pin cụ thể.
- [ ] Checksum mismatch làm build thất bại; signature được xác minh với fingerprint tin cậy.

**Gradle**

- [ ] Repository declaration tập trung trong `settings.gradle(.kts)`.
- [ ] `repositoriesMode` được đặt rõ ràng, ưu tiên `FAIL_ON_PROJECT_REPOS`.
- [ ] Internal groupId được ràng buộc bằng `exclusiveContent`.
- [ ] Content filters không dùng regex tiền tố quá rộng.
- [ ] `pluginManagement.repositories` được kiểm soát riêng.
- [ ] Dependency locking và dependency verification được commit/review.

**CI/CD và vận hành**

- [ ] Build job dùng read-only repository credential.
- [ ] Publish credential chỉ cấp cho release job tin cậy.
- [ ] Pull request không tin cậy không nhận secret.
- [ ] Có log repository manager để điều tra origin.
- [ ] Có quy trình quarantine/block và rebuild từ môi trường sạch khi phát hiện nhầm nguồn.
- [ ] Có owner chịu trách nhiệm phê duyệt thay đổi repository policy.

## 15. Tài liệu tham khảo chính thức

- [Apache Maven — Using Mirrors for Repositories](https://maven.apache.org/guides/mini/guide-mirror-settings): mirrorOf, mirror selection và cách đưa repository qua một endpoint.
- [Apache Maven — Settings Reference](https://maven.apache.org/settings.html): servers, mirrors, profiles, pluginRepositories và repository origins.
- [Gradle — Securing Repositories](https://docs.gradle.org/current/userguide/securing_repositories.html): trusted repositories, centralization, content filters và exclusive content.
- [Gradle — Filtering Repository Content](https://docs.gradle.org/current/userguide/filtering_repository_content.html): includeGroup, includeGroupAndSubgroups, exclusiveContent và repository-specific filters.
- [Gradle — Dependency Verification](https://docs.gradle.org/current/userguide/dependency_verification.html): checksum, PGP signatures, trusted keys và verification metadata.
- [Sonatype — Repository Manager Concepts](https://help.sonatype.com/en/repository-manager-concepts.html): proxy repository và routing rules để block namespace nội bộ.
- [OWASP — CI/CD Security Risks: Dependency Chain Abuse](https://owasp.github.io/www-project-top-10-ci-cd-security-risks/CICD-SEC-03-Dependency-Chain-Abuse): dependency confusion, package scope, repository enforcement và kiểm chứng dependency.
- [ENISA — Technical Advisory for Secure Use of Package Managers](https://www.enisa.europa.eu/sites/default/files/2026-03/ENISA%20Technical%20Advisory%20-%20Package_Managers_Final.pdf): namespace/dependency confusion và biện pháp bảo vệ package manager.

Các groupId, repository URL và credential name trong bài là ví dụ. Khi triển khai thật, thay bằng namespace và endpoint do tổ chức quản lý, kiểm tra effective Maven settings/Gradle settings cùng log repository manager, rồi xác minh chính sách chặn groupId nội bộ trước khi đưa vào CI release.
