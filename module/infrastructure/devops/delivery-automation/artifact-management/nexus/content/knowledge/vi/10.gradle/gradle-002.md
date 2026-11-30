# Quản lý repository tập trung trong settings.gradle

## Mục tiêu bài học

Khi một tổ chức có hàng chục dự án Gradle và nhiều nhóm phát triển, khai báo `mavenCentral()`, `google()` hoặc URL repository riêng trong từng `build.gradle` dễ dẫn đến cấu hình không nhất quán: pipeline này tải qua Sonatype Nexus Repository, pipeline khác truy cập Internet trực tiếp, còn dự án thứ ba có token được lưu sai chỗ. Gradle hỗ trợ **quản lý tập trung nguồn dependency trong `settings.gradle` hoặc `settings.gradle.kts`** để thống nhất đường đọc artifact và thực thi quy tắc sử dụng repository đã duyệt.

Bài học thuộc chương **Gradle** của module vận hành Sonatype Nexus Repository, tập trung vào cách kết nối Gradle với các **Maven hosted/proxy/group repository** phục vụ build và CI/CD, đồng thời làm rõ luồng plugin, quyền truy cập, publish, cache và xử lý sự cố.

Sau bài học, bạn có thể:

1. Phân biệt nguồn tải **plugin**, nguồn tải **dependency của dự án** và đích **publish artifact**.
2. Đặt `pluginManagement` và `dependencyResolutionManagement` đúng vị trí trong `settings.gradle(.kts)`.
3. Chọn `RepositoriesMode` phù hợp để ngăn dự án con tự thêm repository ngoài chính sách.
4. Cấu hình Gradle sử dụng Nexus Maven **group** cho đọc và Maven **hosted** cho publish.
5. Quản lý credential an toàn trong CI, xử lý plugin marker, cache, lỗi xác thực và dependency không tìm thấy.
6. Kiểm chứng bằng Gradle Wrapper và thông tin kết nối thực tế trước khi triển khai chính sách toàn tổ chức.

> **Mốc tham chiếu:** Nội dung dựa trên Gradle 8/9 và Nexus Repository 3.x; cú pháp, tính năng và yêu cầu plugin có thể khác ở phiên bản cũ. Ví dụ URL `nexus.example.org` và tọa độ package đều là giả định. `SPECIAL_NOTE` của bài được giao rỗng, vì vậy không có yêu cầu riêng bổ sung.

## 1. Vì sao cần đưa repository về settings.gradle?

Trong một dự án nhiều module, nếu mỗi subproject tự viết:

~~~groovy
// Ví dụ cách khai báo phân tán cần rà soát
repositories {
    mavenCentral()
    maven { url = uri("https://packages.partner.example/repository") }
}
~~~

thì cùng một dependency có thể được tìm ở những nơi khác nhau. Khi doanh nghiệp đã dùng Nexus Repository để làm proxy, kiểm soát quyền truy cập và cache thư viện Maven, kiểu cấu hình phân tán gây khó cho kiểm toán nguồn package.

**Cấu hình tập trung** đặt các nguồn được phép tại root settings, nơi Gradle đọc trong giai đoạn khởi tạo build:

~~~mermaid
flowchart TD
    Git["Git: settings.gradle(.kts), build files"] --> Runner["Gradle Wrapper trên CI/developer"]
    Runner --> Plugins["pluginManagement: Gradle plugins"]
    Runner --> Deps["dependencyResolutionManagement: project dependencies"]
    Plugins --> PG["Nexus Maven group cho Gradle plugins"]
    Deps --> MG["Nexus Maven group cho dependencies"]
    PG --> PP["Proxy Plugin Portal / hosted nội bộ"]
    MG --> HP["Hosted Maven nội bộ + proxy Maven Central"]
    Runner --> Publish["maven-publish: publish repository"]
    Publish --> Releases["Nexus Maven hosted release/snapshot"]
~~~

Sơ đồ tách **đường đọc** và **đường ghi**:

- Gradle tìm plugin theo `pluginManagement.repositories` khi dùng plugin DSL.
- Gradle tìm thư viện dự án theo `dependencyResolutionManagement.repositories`.
- Gradle publish bản build bằng `publishing.repositories` của plugin `maven-publish`, tới **hosted** tương ứng; cài đặt nguồn dependency trong settings không tự cấu hình upload.
- Nexus group cung cấp endpoint đọc chung, hosted lưu artifact nội bộ, proxy cache upstream. Một group của Nexus không tự biến thành nơi publish mọi loại package.

**Mục tiêu vận hành:** các module của cùng một build dùng danh sách nguồn được kiểm duyệt, đúng thứ tự, quyền truy cập ít nhất và đường dẫn có thể kiểm chứng trong CI.

## 2. Ba hệ thống repository trong Gradle

| Nhu cầu | Nơi khai báo chính | Gradle dùng để làm gì? | Ví dụ Nexus |
|---|---|---|---|
| **Resolve plugin DSL** | `pluginManagement { repositories { ... } }` trong settings | Lấy plugin marker và implementation của plugin được khai báo bằng `plugins { id(...) version(...) }` | `gradle-plugins` (Maven group với proxy/plugin hosted phù hợp) |
| **Resolve project dependencies** | `dependencyResolutionManagement { repositories { ... } }` trong settings | Lấy thư viện `implementation`, `api`, `testImplementation`, v.v. | `maven-public` (Maven group) |
| **Publish artifact** | `publishing { repositories { ... } }` ở module áp dụng `maven-publish` | Upload POM, JAR/module metadata và bản phát hành | `maven-releases` hoặc `maven-snapshots` (Maven hosted) |

**Một số luồng khác cần kiểm tra riêng:** `buildscript { repositories { ... } }` kiểu cũ, các included builds, `buildSrc`, init scripts, và plugin/configuration có cơ chế resolve riêng. `dependencyResolutionManagement` không phải một bộ lọc HTTP toàn máy: nó điều khiển **project dependency repositories** trong build đang xét. Khi cần cấm đường ra public registry, dùng thêm network egress policy hoặc quy chuẩn runner và audit.

### Hiểu plugin marker

Với:

~~~kotlin
plugins {
    id("com.acme.quality") version "1.3.0"
}
~~~

Gradle thường tìm **plugin marker** theo quy tắc Maven:

~~~text
groupId    = com.acme.quality
artifactId = com.acme.quality.gradle.plugin
version    = 1.3.0
~~~

Marker trỏ đến implementation artifact của plugin. Vì thế một Nexus group chỉ proxy Maven Central có thể tải được JAR dự án nhưng **không tải được plugin marker trên Gradle Plugin Portal**. Cần proxy đúng upstream Plugin Portal (`https://plugins.gradle.org/m2/`), các repository được plugin yêu cầu, hoặc publish plugin nội bộ với marker phù hợp. Với plugin tích hợp sẵn của Gradle như `java` và `java-library`, thường không có chuyện tải marker từ Portal.

## 3. Cấu hình chuẩn với settings.gradle (Groovy DSL)

Ví dụ một repository Gradle đa module có cấu trúc:

~~~text
payments-platform/
├── settings.gradle
├── build.gradle
├── gradlew
├── gradle/wrapper/gradle-wrapper.properties
├── app/build.gradle
└── billing-sdk/build.gradle
~~~

Giả sử đội Platform đã tạo hai endpoint đọc Nexus có khả năng truy cập từ runner:

- `https://nexus.example.org/repository/gradle-plugins/`: Maven **group** phục vụ plugin marker và implementation (các member được kiểm tra theo loại plugin).
- `https://nexus.example.org/repository/maven-public/`: Maven **group** phục vụ thư viện nội bộ và proxy upstream Maven Central.

Nội dung `settings.gradle` (Groovy DSL):

~~~groovy
// pluginManagement nên đặt ở đầu settings.gradle.
pluginManagement {
    repositories {
        maven {
            name = 'nexusGradlePlugins'
            url = uri('https://nexus.example.org/repository/gradle-plugins/')
        }
    }
}

dependencyResolutionManagement {
    // Cấm các module tự thêm repositories trong build.gradle.
    repositoriesMode = RepositoriesMode.FAIL_ON_PROJECT_REPOS

    repositories {
        maven {
            name = 'nexusMavenPublic'
            url = uri('https://nexus.example.org/repository/maven-public/')
        }
    }
}

rootProject.name = 'payments-platform'
include 'app', 'billing-sdk'
~~~

Đây là cấu hình **đọc không cần xác thực** để trình bày rõ ý tưởng. Nếu Nexus yêu cầu token, xem phần credential bên dưới; đừng giữ URL fallback `mavenCentral()` hay `gradlePluginPortal()` công khai nếu mục tiêu là mọi traffic đi qua Nexus.

Ví dụ `app/build.gradle`:

~~~groovy
plugins {
    id 'java'
}

dependencies {
    implementation 'org.apache.commons:commons-lang3:3.17.0'
    implementation project(':billing-sdk')
}

// Không cần khối repositories {} trong subproject.
~~~

Điểm mấu chốt: `settings.gradle` xác định **nơi tải**, còn `build.gradle` giữ **phụ thuộc gì** và **cách build/test**. Phiên bản thư viện nên được pin hoặc quản lý qua version catalog/lockfile; Nexus không tự chọn phiên bản an toàn thay developer.

### Vì sao không thêm Maven Central làm dự phòng?

~~~groovy
// Chỉ để minh họa cấu hình làm suy yếu chủ trương tập trung:
dependencyResolutionManagement {
    repositories {
        maven { url = uri('https://nexus.example.org/repository/maven-public/') }
        mavenCentral() // Đường Internet trực tiếp vẫn được phép.
    }
}
~~~

Nếu đường Nexus gặp lỗi và Gradle có thể truy cập Maven Central, build có thể đi qua đường ngoài ý muốn. Điều này làm giảm khả năng theo dõi cache, kiểm soát policy và audit. Nếu doanh nghiệp yêu cầu kiểm soát toàn bộ dependency, hãy **đưa nguồn upstream vào proxy của Nexus**, sửa nguyên nhân lỗi upstream và quản lý egress tại runner.

## 4. Cấu hình tương đương với settings.gradle.kts (Kotlin DSL)

Nếu dự án dùng Kotlin DSL thì tên file là `settings.gradle.kts`:

~~~kotlin
pluginManagement {
    repositories {
        maven {
            name = "nexusGradlePlugins"
            url = uri("https://nexus.example.org/repository/gradle-plugins/")
        }
    }
}

dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)

    repositories {
        maven {
            name = "nexusMavenPublic"
            url = uri("https://nexus.example.org/repository/maven-public/")
        }
    }
}

rootProject.name = "payments-platform"
include(":app", ":billing-sdk")
~~~

Ví dụ `app/build.gradle.kts`:

~~~kotlin
plugins {
    java
}

dependencies {
    implementation("org.apache.commons:commons-lang3:3.17.0")
    implementation(project(":billing-sdk"))
}

// Repository đã được quản lý trong settings.gradle.kts.
~~~

Hai DSL có khác biệt cú pháp quan trọng:

| Chủ đề | Groovy DSL | Kotlin DSL |
|---|---|---|
| File root | `settings.gradle` | `settings.gradle.kts` |
| Chuỗi | `'maven-public'` | `"maven-public"` |
| Gán repository mode | `repositoriesMode = RepositoriesMode.FAIL_ON_PROJECT_REPOS` | `repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)` |
| Khai báo module | `include 'app'` | `include(":app")` |
| Định nghĩa URL | `url = uri('https://...')` | `url = uri("https://...")` |

Nếu hai file `settings.gradle` và `settings.gradle.kts` cùng tồn tại, đừng giả định Gradle sẽ hợp nhất chúng. Hãy chuẩn hóa dự án dùng **một settings script**, theo hướng dẫn version Gradle đang vận hành.

### Phạm vi tác dụng trong multi-project

Khi các module `:app`, `:billing-sdk`, `:api` thuộc một root build, một khối `dependencyResolutionManagement` ở root settings có thể cung cấp repository chung cho chúng. Tuy nhiên **included builds** (khi dùng composite builds) và build logic được quản lý như build riêng (ví dụ `buildSrc`) có vòng đời/config riêng. Cần kiểm tra `settings.gradle(.kts)` của từng build đó để ngăn nguồn ngoài lọt qua.

## 5. Lựa chọn RepositoriesMode

Gradle mặc định **không tự áp một danh sách repository trong settings như ràng buộc duy nhất**. Ba chế độ:

| Mode | Khi project/plugin thêm `repositories { ... }` vào project | Trường hợp dùng |
|---|---|---|
| `PREFER_PROJECT` | Repository ở project có thể **ghi đè ưu tiên** repository của settings; đây là mặc định | Dự án có nhu cầu override, chưa có kiểm soát tập trung |
| `PREFER_SETTINGS` | Ưu tiên repository trong settings; Gradle cảnh báo về khai báo project | Giai đoạn chuyển đổi, muốn đo các khai báo phân tán |
| `FAIL_ON_PROJECT_REPOS` | **Báo lỗi cấu hình** khi project hoặc plugin thêm repository cấp project | Pipeline doanh nghiệp cần thi hành danh sách nguồn được duyệt |

Ví dụ Groovy dùng cảnh báo trước khi chuyển sang chế độ chặn:

~~~groovy
dependencyResolutionManagement {
    repositoriesMode = RepositoriesMode.PREFER_SETTINGS
    repositories {
        maven {
            url = uri('https://nexus.example.org/repository/maven-public/')
        }
    }
}
~~~

Sau khi các nhóm đã dọn `repositories { }` ở project và plugin bổ sung nguồn, chuyển sang:

~~~groovy
repositoriesMode = RepositoriesMode.FAIL_ON_PROJECT_REPOS
~~~

*Dòng trên chỉ được dùng bên trong khối `dependencyResolutionManagement`.*

**Hệ quả cần dự kiến:** một plugin bên thứ ba có thể tự thêm repository vào `project.repositories`; `FAIL_ON_PROJECT_REPOS` sẽ làm build fail dù file `build.gradle` của nhóm không có khối repository. Đây là tín hiệu cần sửa thiết kế plugin hoặc tìm cách cấu hình tương thích, thay vì tắt toàn bộ chính sách mà không phân tích.

### Hạn chế của FAIL_ON_PROJECT_REPOS

Mode này **không tự kiểm soát mọi điểm tải trong hệ sinh thái Gradle**. Đặc biệt:

- `pluginManagement.repositories` là tập cấu hình **riêng**, phải thiết kế rõ.
- `buildscript.repositories` và init scripts có thể có cơ chế resolution riêng.
- `buildSrc`, included builds, toolchain download hoặc công cụ được Gradle task gọi ngoài (npm, Docker, `curl`) cần được kiểm kê độc lập.
- `publishing.repositories` là **đích ghi**, không phải project dependency source.
- Không thay thế kiểm soát DNS/firewall/egress nếu yêu cầu tuân thủ buộc cấm direct public download.

Vì vậy, nghiệm thu cần quan sát **network và log** thực tế khi build chạy, không chỉ tìm chuỗi `mavenCentral()` trong root settings.

## 6. Dùng Nexus group, proxy và hosted đúng mục đích

Một cấu trúc tham khảo:

~~~mermaid
flowchart LR
    subgraph Client["Gradle"]
      P["plugins DSL"]
      D["implementation, testImplementation"]
      U["maven-publish"]
    end
    subgraph Nexus["Nexus Repository"]
      GP["gradle-plugins : Maven group"]
      GD["maven-public : Maven group"]
      Host["maven-releases : Maven hosted"]
      Snap["maven-snapshots : Maven hosted"]
      PP["gradle-plugin-portal-proxy"]
      MC["maven-central-proxy"]
      Internal["maven-internal-releases"]
    end
    P --> GP
    D --> GD
    GP --> PP
    GP --> MC
    GD --> MC
    GD --> Internal
    U --> Host
    U --> Snap
~~~

**Mô hình cần tùy chỉnh:** `gradle-plugins` phải có member cung cấp marker và plugin implementation. Có thể cần thêm hosted plugin nội bộ hoặc proxy đặc thù theo tổ chức. `maven-public` có thể chứa hosted, proxy Maven Central và nguồn đối tác đã phê duyệt. Không trộn Maven/npm/Docker vào cùng **một repository group**, vì Nexus group dùng cùng format.

### Thứ tự member và dependency confusion

Nếu cùng `group:artifact:version` xuất hiện ở hosted nội bộ và proxy public, thứ tự member và cách metadata được trả về có thể ảnh hưởng kết quả. Đừng dựa hoàn toàn vào một danh sách member mà bỏ qua nguy cơ **gói giả mạo trùng tên**.

Các biện pháp nên cân nhắc:

1. Dùng namespace `groupId` thuộc quyền kiểm soát tổ chức.
2. Thiết kế hosted/group rõ owner, member order, RBAC và policy.
3. Nếu các nhóm có nguồn tin cậy khác nhau, sử dụng **repository hoặc group riêng** để thi hành ranh giới đọc.
4. Dùng **content filters/exclusive content** của Gradle khi cần đảm bảo các tọa độ nội bộ chỉ được resolve từ nguồn nội bộ.
5. Pin version và xác minh checksum/provenance hoặc dependency verification theo yêu cầu, không chỉ tin tên gói.

Ví dụ Kotlin DSL cho một namespace chỉ được lấy từ Maven hosted nội bộ, còn dependency ngoài từ Nexus group khác:

~~~kotlin
dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)

    repositories {
        exclusiveContent {
            forRepository {
                maven {
                    name = "acmeInternal"
                    url = uri("https://nexus.example.org/repository/maven-internal/")
                }
            }
            filter {
                // Chỉ ví dụ một groupId chính xác; mở rộng theo namespace thật.
                includeGroup("org.acme.internal")
            }
        }
        maven {
            name = "approvedExternal"
            url = uri("https://nexus.example.org/repository/maven-external/")
        }
    }
}
~~~

Với ví dụ này, tọa độ thuộc **chính xác** `org.acme.internal` sẽ chỉ được hỏi ở `acmeInternal`; các groupId con như `org.acme.internal.tools` cần quy tắc lọc bổ sung khi có nhu cầu. Không trỏ `approvedExternal` tới một Nexus group vẫn chứa hosted nội bộ rồi coi đó là cô lập vật lý; kiểm tra lại member của mỗi group.

**Chú ý:** `exclusiveContent` trong `pluginManagement` có các ràng buộc riêng với `buildscript.repositories`; áp dụng sau khi thử với build logic và plugins hiện có.

## 7. Credential an toàn khi dùng Nexus trong CI

### 7.1. Đặt credential bên ngoài Git

Nexus thường giới hạn quyền đọc các package nội bộ bằng service account/token. Không hard-code username/password vào settings:

~~~groovy
// Không làm như sau: bí mật sẽ theo Git và có thể lộ qua log.
maven {
    url = uri('https://nexus.example.org/repository/maven-public/')
    credentials {
        username = 'ci-user'
        password = 'hard-coded-secret'
    }
}
~~~

Thay vào đó dùng **Gradle properties** hoặc biến môi trường do CI secret store cung cấp. Một ví dụ bảo mật hơn trong `settings.gradle.kts`:

~~~kotlin
pluginManagement {
    repositories {
        maven {
            name = "nexusGradlePlugins"
            url = uri("https://nexus.example.org/repository/gradle-plugins/")
            credentials {
                username = providers.gradleProperty("nexusReadUser").orNull
                password = providers.gradleProperty("nexusReadPassword").orNull
            }
        }
    }
}

dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
    repositories {
        maven {
            name = "nexusMavenPublic"
            url = uri("https://nexus.example.org/repository/maven-public/")
            credentials {
                username = providers.gradleProperty("nexusReadUser").orNull
                password = providers.gradleProperty("nexusReadPassword").orNull
            }
        }
    }
}
~~~

Trong CI, cung cấp các secret như:

~~~text
ORG_GRADLE_PROJECT_nexusReadUser       = (secret CI)
ORG_GRADLE_PROJECT_nexusReadPassword   = (secret CI)
~~~

Đây là **tên biến**, không phải lệnh gán giá trị. Gradle có thể đọc các `ORG_GRADLE_PROJECT_` environment variables thành project properties; `providers.gradleProperty(...)` truy xuất chúng trong settings. Trên máy developer, có thể cấu hình tương ứng ở **Gradle user home** (`~/.gradle/gradle.properties`, hoặc `%USERPROFILE%\.gradle\gradle.properties` trên Windows), bảo vệ quyền file và không đưa vào Git.

Nếu Nexus cho phép anonymous read, có thể không cần `credentials` ở endpoint đọc. Nếu auth dùng token, username/password có thể là tên tài khoản và token theo cơ chế của Nexus, kiểm tra yêu cầu auth của repository. Với server sử dụng Basic authentication, chỉ truyền thông tin qua **HTTPS** và kiểm thử hành vi auth theo cấu hình server.

### 7.2. Tách danh tính đọc và ghi

| Tác vụ | Danh tính đề xuất | Quyền Nexus |
|---|---|---|
| Developer và PR build | `gradle-read` | Read trên group/hosted cần thiết |
| Job kiểm thử tích hợp | `gradle-ci-read` | Read; không cấp publish trừ trường hợp có quy trình |
| Job snapshot | `gradle-snapshot-publisher` | Write vào Maven snapshot hosted của dự án |
| Job release từ tag được bảo vệ | `gradle-release-publisher` | Write vào Maven release hosted đã phê duyệt |
| Platform admin | Tài khoản quản trị riêng | Cấu hình repo, role, cleanup, backup theo nhiệm vụ |

PR đến từ fork hoặc nguồn chưa tin cậy **không được nhận secret publish**. Không dùng admin token để giải quyết lỗi `403`; hãy sửa đúng privilege hoặc URL theo policy.

## 8. Publish Gradle artifact vẫn cấu hình riêng

Để giải quyết nhầm lẫn phổ biến, `dependencyResolutionManagement` chỉ cấu hình **đọc project dependencies**, không làm thay nhiệm vụ của `maven-publish`. Ví dụ module Java Kotlin DSL phát hành vào hosted:

~~~kotlin
plugins {
    `java-library`
    `maven-publish`
}

group = "org.acme.payments"
version = "1.2.0"

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
        }
    }
    repositories {
        maven {
            name = "nexusReleases"
            url = uri("https://nexus.example.org/repository/maven-releases/")
            credentials {
                username = providers.gradleProperty("nexusPublishUser").orNull
                password = providers.gradleProperty("nexusPublishPassword").orNull
            }
        }
    }
}
~~~

Trong CI release, cấp:

~~~text
ORG_GRADLE_PROJECT_nexusPublishUser     = (secret publish)
ORG_GRADLE_PROJECT_nexusPublishPassword = (secret publish)
~~~

Rồi chạy bằng **Gradle Wrapper**:

~~~bash
./gradlew --no-daemon clean test publish
~~~

Trên Windows chạy `gradlew.bat` tương ứng. Đây là ví dụ cho bản **release**. Với snapshot, cần chọn URL hosted snapshot theo version/điều kiện phát hành và policy; không đẩy `1.2.0-SNAPSHOT` vào hosted chỉ nhận release. Gradle có thể publish POM và Gradle Module Metadata (`.module`) khi cấu hình publication phù hợp; Nexus phải hỗ trợ format/đường dẫn, quyền và artifact được phát hành.

**Ba tầng trách nhiệm:** Gradle tạo artifact và upload; CI quyết định gate/release credentials; Nexus xác thực, lưu và phân phối. Nếu `build` thành công nhưng không thấy package trong Nexus, xác định pipeline có thực sự chạy task `publish` hay chưa.

### Build một lần, dùng nhiều môi trường

Tạo bản release với version cố định, checksum và provenance, rồi triển khai cùng binary qua staging và production. Không sửa JAR trong blob store hay ghi đè version production để “đổi cấu hình”; nếu cần thay ứng dụng, phát hành version mới và cập nhật consumer.

## 9. Gradle Wrapper, cache và cấu hình phiên bản

### 9.1. Wrapper và phiên bản Gradle

`gradlew` (hoặc `gradlew.bat`) chạy Gradle theo phiên bản được cấu hình cho dự án. Dùng Wrapper thay vì `gradle` cài trên máy giúp CI/developer dùng version đồng nhất.

Tuy vậy **Gradle Wrapper distribution** thường được tải theo URL trong `gradle/wrapper/gradle-wrapper.properties` và **không được điều khiển bởi `dependencyResolutionManagement.repositories`**. Nếu công ty muốn tất cả bản tải qua hạ tầng nội bộ, cần quản lý `distributionUrl`/mirror theo quy trình chính thức, xác minh checksum và quyền truy cập distribution. Đừng giả định thay Maven repository trong settings sẽ tự chuyển nguồn tải Gradle distribution.

### 9.2. Cache tại runner khác cache của Nexus

| Nơi cache | Chứa gì? | Ai sở hữu? |
|---|---|---|
| Gradle user home | Module/artifact metadata, dependency files và các cache build liên quan | Developer/CI runner |
| Nexus proxy | Package/metadata lấy từ upstream registry | Đội vận hành Nexus |
| CI cache | Nội dung runner lưu để tái sử dụng giữa job, thường gồm Gradle user home | Đội CI |
| Nexus hosted | Artifact do tổ chức publish | Đội Nexus + owner release |

Vì có nhiều lớp cache, một lần build thành công không chứng minh đã truy cập Nexus. Dùng runner mới hoặc Gradle user home tạm để kiểm tra đường đọc; không tùy tiện xóa toàn bộ `~/.gradle` trên máy shared hoặc production build runner.

### 9.3. Gradle --refresh-dependencies và --offline

~~~bash
# Yêu cầu Gradle kiểm tra lại trạng thái dependency qua repository.
./gradlew --refresh-dependencies dependencies --configuration runtimeClasspath

# Chỉ dùng những dependency đã cache, không kiểm tra Nexus thực tế.
./gradlew --offline test
~~~

`--refresh-dependencies` khiến Gradle **kiểm tra lại** trạng thái cache/repository, nhưng không bảo đảm mọi binary được tải lại nếu nội dung không thay đổi; cần xem log và server access để phân biệt. `--offline` hữu ích cho build không có mạng, song **không thích hợp để chứng minh Nexus hoạt động**.

Gradle có chính sách cache cho dynamic/changing modules; `1.+` hoặc SNAPSHOT/changing dependency có thể làm kết quả thay đổi theo thời gian. Đối với release, pin version, hạn chế dynamic versions và cân nhắc dependency locking/verification theo nhu cầu.

## 10. Kiểm tra cấu hình bằng Gradle và Nexus

Sau khi cập nhật settings, nên có bài kiểm tra **cấu hình**, **đường đọc**, **đường plugin** và **đường publish**.

### 10.1. Kiểm tra settings đã được dùng

~~~bash
# Dùng Wrapper của dự án
./gradlew --version

# Kiểm tra dependency của một module cụ thể
./gradlew :app:dependencies --configuration runtimeClasspath

# Xem vì sao một version được chọn
./gradlew :app:dependencyInsight \
  --dependency commons-lang3 \
  --configuration runtimeClasspath
~~~

Trên máy Windows, thay `./gradlew` bằng `gradlew.bat`. Task `dependencies` hoặc `dependencyInsight` đôi khi không tải toàn bộ artifact binary; để xác minh download thật, cần task compile/test hoặc một build thử với cache được kiểm soát.

### 10.2. Dùng một Gradle user home độc lập khi thử

Một runner thử nghiệm có thể đặt `GRADLE_USER_HOME` thành thư mục riêng chưa có dependency cache, rồi chạy:

~~~bash
# Ví dụ Unix shell, chỉ dùng ở môi trường thử nghiệm.
GRADLE_USER_HOME="$(mktemp -d)" ./gradlew :app:test --info
~~~

Lệnh trên tạo cache riêng nhưng sẽ cần tải Gradle Wrapper distribution nếu chưa có; phải đảm bảo môi trường có đường tải Wrapper hợp lệ. Không dùng nó thay toàn bộ pipeline khi chưa phân tích thời gian và chi phí mạng; tránh in secret ra log khi bật `--info`.

Nếu cần kiểm thử độc lập hoàn toàn, cân nhắc dùng runner/container riêng với Gradle version đã chuẩn bị sẵn, nhưng vẫn theo dõi source của dependency và plugin trên Nexus access log.

### 10.3. Quan sát bằng chứng

- Trong log Gradle, xác định URL Nexus dùng để lấy plugin marker và Maven artifact.
- Trên Nexus, kiểm tra repository group, member order, status của proxy/upstream, quyền và HTTP access log theo policy.
- Khi test publish, xác minh artifact có tọa độ `group:artifact:version`, file POM/JAR/module metadata đúng hosted và checksum nếu phù hợp.
- Kiểm tra CI credential thực tế; đừng dùng admin account để mô phỏng runner.
- Nếu yêu cầu cấm Internet trực tiếp, kiểm tra network egress và log proxy/firewall ngoài Gradle.

**Không ghi kết luận “mọi dependency đã qua Nexus” chỉ dựa vào việc có URL Nexus trong settings.** Chỉ có một lần build thành công qua Nexus ở chế độ quan sát được mới cho bằng chứng sử dụng đúng endpoint cho luồng đã thử; các luồng khác vẫn cần kiểm tra.

## 11. Lỗi thường gặp và cách tìm nguyên nhân

| Triệu chứng | Điều cần xem trước | Hướng xử lý |
|---|---|---|
| `Plugin [id: ..., version: ...] was not found` | `pluginManagement.repositories`, plugin marker, proxy Gradle Plugin Portal | Kiểm tra đường marker và implementation, thêm Nexus member/upstream được phép |
| `Could not resolve ...` cho thư viện dự án | `dependencyResolutionManagement.repositories`, GAV, group Nexus, upstream | Thử URL POM/JAR qua endpoint đọc và kiểm tra version |
| `Build was configured to prefer settings repositories ...` | `repositories` ở module hoặc plugin | Gỡ/migrate khai báo dự án hoặc điều chỉnh plugin phù hợp |
| `Build was configured to fail on project repositories...` | `FAIL_ON_PROJECT_REPOS` gặp repository thêm tại project level | Xác định plugin/script thêm nguồn, chuyển về settings |
| HTTP `401` khi resolve | Tài khoản/token read, Gradle properties, endpoint Nexus | Dùng quyền đọc đúng group, kiểm tra secret injection |
| HTTP `403` khi publish | URL hosted, role write, protected CI job, token publish | Xác nhận `publishing.repositories` và quyền đúng hosted |
| HTTP `404` ở Maven group | Sai GAV, member thiếu hosted/proxy, metadata hoặc upstream | Đọc đúng URL qua Nexus, kiểm tra proxy/group và cache |
| Build vẫn thấy phiên bản cũ | Local cache Gradle, dynamic/changing module, Nexus metadata cache | Thử `--refresh-dependencies`, runner sạch, kiểm tra Nexus proxy |
| `publish` không tạo artifact | Chưa áp dụng `maven-publish`/publication, sai task hoặc URL | Kiểm tra cấu hình publication và output task |
| Plugin chạy được trên máy dev nhưng lỗi CI | Plugin cached ở dev; CI thiếu Portal/proxy/credential | Dùng runner sạch để phát hiện nguồn plugin thiếu |
| Build chạy được nhưng policy không chặn package public | Có `mavenCentral()`/Portal fallback, included builds, init script hoặc egress mở | Audit mọi nguồn và enforce egress theo yêu cầu |
| `--offline` chạy thành công khi Nexus đã down | Cache local đủ dependency | Không dùng offline làm bài kiểm tra Nexus |

### Tình huống A — Plugin không tải được nhưng dependency bình thường

Dự án có `plugins { id("com.acme.quality") version "1.3.0" }`. `dependencies` resolve qua `maven-public` thành công, nhưng Gradle báo không tìm thấy plugin. Kiểm tra `pluginManagement.repositories` và plugin marker trước; có thể `gradle-plugins` chưa proxy Gradle Plugin Portal hoặc chưa có artifact implementation nội bộ. Thêm `mavenCentral()` trong `dependencies` **không giải quyết trực tiếp** đường plugin nếu `pluginManagement` vẫn sai.

### Tình huống B — Subproject thêm repository và CI fail

Root settings dùng `FAIL_ON_PROJECT_REPOS`. Một plugin cũ tự thêm `mavenCentral()` vào `project.repositories`, khiến Gradle dừng ngay ở configuration phase. Đây là tác dụng đúng của chính sách. Xác định vị trí tạo repository từ error/stacktrace, chuyển plugin sang nguồn cấu hình tập trung, cập nhật plugin hoặc xây migration plan; không tắt mode trong toàn tổ chức chỉ để bỏ qua lỗi của một module.

### Tình huống C — Publish 403 dù test pass

`./gradlew test` tải dependency với read token và thành công. `./gradlew publish` trả 403 vì job release dùng lại read token hoặc publish URL trỏ vào Nexus group. Kiểm tra `maven-publish.publishing.repositories` và role write trên **hosted release**; CI phải cấp secret publish riêng chỉ cho protected tag. Test pass không chứng minh quyền ghi.

### Tình huống D — Cùng GAV nhưng khác nguồn

Một package nội bộ `org.acme.internal:security-core:2.3.0` xuất hiện cả ở hosted và proxy public. Nếu dùng nhiều URL mà không có quy tắc filter, resolver có nguy cơ lấy nguồn không mong muốn. Thiết kế repository group/naming và `exclusiveContent` cho internal groupId, kiểm tra artifact checksum/provenance và giới hạn egress. Đừng cho rằng tên group `trusted` tự đảm bảo gói được kiểm tra.

## 12. Quy trình chuyển đổi dự án cũ

Ví dụ tổ chức có 40 dự án sử dụng `allprojects { repositories { mavenCentral() } }` và nhiều module chèn thêm endpoint tự do. Đề xuất chuyển đổi theo từng giai đoạn:

1. **Kiểm kê** từng `settings.gradle(.kts)`, `build.gradle(.kts)`, plugins, `buildSrc`, included builds và CI scripts; ghi nguồn Maven Central, Plugin Portal, Google Maven, kho đối tác/nội bộ.
2. **Thiết kế Nexus**: tạo proxy tương ứng upstream, hosted nội bộ, Maven group đọc cho project dependencies và group đọc cho plugin markers; kiểm tra member order và quyền.
3. **Thử với Gradle Wrapper chuẩn**: cấu hình `pluginManagement` và `dependencyResolutionManagement` tại root settings trên một dự án mẫu, dùng `PREFER_SETTINGS` để phát hiện khai báo cũ.
4. **Dọn repository project-level**: chuyển các `repositories { }` sang settings, sửa các plugin tự thêm nguồn khi có thể; đồng thời hoàn thiện credential read qua CI secret store.
5. **Bật FAIL_ON_PROJECT_REPOS** sau khi build/test thành công với runner sạch; quan sát log/network để xác nhận source, không để fallback không được phê duyệt.
6. **Tách publish**: đảm bảo `maven-publish` ghi vào hosted theo version policy; token ghi chỉ có ở job release/snapshot.
7. **Kiểm thử sự cố**: mô phỏng thiếu artifact ở group, proxy upstream không sẵn, token hết hạn, plugin marker thiếu và lỗi 403 publish; gán owner để xử lý.
8. **Duy trì**: audit định kỳ danh sách nguồn, phiên bản Gradle Wrapper, token/role, latency/cache, release metadata và chính sách backup/retention của Nexus.

Không nhất thiết mọi team đều dùng một group Nexus nếu phạm vi tin cậy/quyền khác nhau. Mục tiêu là **cấu hình tập trung có chủ đích trong từng build**, các repository được Platform kiểm soát, và đường đi dependency rõ ràng với từng nhóm.

## 13. Bài tập thực hành

### Bài tập 1 — Sửa dự án đa module

Một dự án có `settings.gradle.kts` như sau:

~~~kotlin
rootProject.name = "billing-suite"
include(":api", ":service")
~~~

Trong `api/build.gradle.kts` có `repositories { mavenCentral() }`, còn `service/build.gradle.kts` có `repositories { mavenLocal() }`. Tổ chức yêu cầu mọi dependency Maven được tải qua `https://nexus.example.org/repository/maven-public/`.

**Yêu cầu:**

1. Viết lại `settings.gradle.kts` với `dependencyResolutionManagement` và `FAIL_ON_PROJECT_REPOS`.
2. Gỡ repository khỏi hai subproject; giữ nguyên các dependency/task thực tế.
3. Giải thích vì sao `mavenLocal()` có thể làm kết quả giữa dev và CI khác nhau.
4. Đề xuất cách kiểm tra với Gradle Wrapper và runner có cache sạch.

**Đáp án định hướng:**

~~~kotlin
dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
    repositories {
        maven {
            url = uri("https://nexus.example.org/repository/maven-public/")
        }
    }
}
rootProject.name = "billing-suite"
include(":api", ":service")
~~~

Nếu dự án dùng plugin ngoài Gradle core, bổ sung `pluginManagement` tại **đầu file** trỏ tới Nexus Maven group phục vụ plugin. Xác thực đúng policy, dùng Gradle property cho credential nếu repository không hỗ trợ anonymous read.

### Bài tập 2 — Phân biệt ba đường truy cập

Một pipeline dùng:

- Plugin `com.acme.quality:1.3.0`.
- Dependency `org.apache.commons:commons-lang3:3.17.0`.
- Publish package `org.acme.billing:billing-client:1.2.0`.

Hãy vẽ và mô tả rõ:

1. Plugin được tìm qua khối settings nào?
2. Dependency được tìm qua khối settings nào?
3. Upload release được cấu hình ở đâu? Có cần grant write vào Maven group không?
4. Khi plugin marker thiếu mà dependency tải được, cần tìm lỗi ở đâu?
5. Role CI PR và role CI release khác nhau ra sao?

**Đáp án định hướng:** plugin từ `pluginManagement`; project dependency từ `dependencyResolutionManagement`; publish từ `maven-publish` vào Nexus **hosted**; quyền read khác quyền write; kiểm tra plugin group và marker trước nếu plugin không tải được.

### Bài tập 3 — Phân tích lỗi fail-on-project-repos

Sau khi bật `FAIL_ON_PROJECT_REPOS`, Gradle báo một plugin tạo repository ở subproject. Hãy giải thích lỗi này có chứng minh Nexus hỏng hay không, xác định nguồn cấu hình gây lỗi, và đề xuất hai cách chuyển đổi giữ được kiểm soát tập trung.

**Đáp án định hướng:** lỗi là do policy Gradle ngăn khai báo project repositories; chưa đủ kết luận Nexus mất kết nối. Cần nâng cấp/cấu hình lại plugin hoặc chuyển dependency source sang settings, thử với các plugin phiên bản tương thích và kiểm tra mạng thực tế trước khi thông qua CI.

### Bài tập 4 — Hoàn thiện bảo mật

Thiết kế một cấu hình dùng `nexusReadUser/nexusReadPassword` cho plugin và dependency, `nexusPublishUser/nexusPublishPassword` chỉ cho release job. Hãy trình bày vị trí lưu các secret, cách giới hạn quyền Nexus, cách chặn truy cập registry public ngoài luồng và cách rollback nếu thay đổi group member khiến Gradle lấy sai gói.

## 14. Checklist nghiệm thu

- [ ] Root build dùng đúng một `settings.gradle` hoặc `settings.gradle.kts`, gồm `pluginManagement` ở vị trí hợp lệ.
- [ ] `dependencyResolutionManagement.repositories` khai báo đúng Maven group Nexus và thứ tự nguồn được duyệt.
- [ ] `RepositoriesMode` được đặt rõ; `FAIL_ON_PROJECT_REPOS` dùng khi cần enforcement và đã kiểm thử plugin compatibility.
- [ ] Plugin marker/implementation có thể tải qua Nexus `gradle-plugins`, không phụ thuộc cache máy developer.
- [ ] Source của `buildSrc`, included builds, init scripts, legacy buildscript và wrapper distribution được kiểm kê.
- [ ] Credential được lấy từ Gradle properties/CI secret store, không có token trong Git hoặc log.
- [ ] PR runner chỉ có quyền đọc; release runner có quyền publish giới hạn vào Maven hosted và protected tag.
- [ ] Không còn `mavenCentral()`/`gradlePluginPortal()` direct fallback ngoài policy; network egress được kiểm tra khi yêu cầu.
- [ ] Gradle Wrapper, phiên bản dependency/plugin và build cache được quản lý nhất quán.
- [ ] Build thử với runner sạch tải được plugin lẫn library; Nexus logs xác nhận request qua group/proxy.
- [ ] Publish test tạo POM/JAR/module metadata đúng hosted; test readback bằng danh tính chỉ đọc.
- [ ] Đã lập runbook cho lỗi plugin không tìm thấy, `401/403/404`, cache cũ và lỗi do plugin thêm project repository.

## Tài liệu tham khảo

- [Gradle — Centralizing Repository Declarations](https://docs.gradle.org/current/userguide/centralizing_repositories.html): `dependencyResolutionManagement` và ba `RepositoriesMode`.
- [Gradle — Declaring Repositories Basics](https://docs.gradle.org/current/userguide/declaring_repositories_basics.html): khác biệt giữa nguồn plugin và nguồn dependency dự án.
- [Gradle — Securing Repositories](https://docs.gradle.org/current/userguide/securing_repositories.html): `FAIL_ON_PROJECT_REPOS`, content filters, `exclusiveContent`.
- [Gradle — Working with Plugins](https://docs.gradle.org/current/userguide/plugins_intermediate.html): `pluginManagement`, plugin markers và nguồn plugin.
- [Gradle — Best Practices for Dependencies](https://docs.gradle.org/current/userguide/best_practices_dependencies.html): ưu tiên cấu hình tập trung ở settings.
- [Gradle — Publishing Maven Artifacts](https://docs.gradle.org/current/userguide/publishing_maven.html): `maven-publish`, publications và repository publish.
- [Gradle — Build Environment](https://docs.gradle.org/current/userguide/build_environment.html): Gradle properties, environment variables và credential.
- [Gradle — Dependency Caching](https://docs.gradle.org/current/userguide/dependency_caching.html): cache metadata/artifact và `--refresh-dependencies`.
- [Sonatype — Nexus Repository Documentation](https://help.sonatype.com/en/sonatype-nexus-repository.html): Maven hosted/proxy/group, privilege và vận hành.
- [Sonatype — Maven Repositories](https://help.sonatype.com/en/maven-repositories.html): version policy, group và các cấu hình Maven của Nexus.
