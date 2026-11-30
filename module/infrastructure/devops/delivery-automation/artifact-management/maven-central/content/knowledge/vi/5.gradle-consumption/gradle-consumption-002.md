# Phân biệt nơi phân giải thư viện với nơi phân giải plugin Gradle

Trong một dự án JVM dùng Gradle, cả thư viện ứng dụng lẫn plugin build đều có thể được đóng gói dưới dạng artifact và lưu trong Maven repository. Tuy nhiên, Gradle **phân giải plugin** và **phân giải thư viện của dự án** qua hai cơ chế cấu hình khác nhau. Vì vậy, việc thêm `mavenCentral()` vào một nơi chưa chắc giải quyết được lỗi tải artifact ở nơi còn lại.

Ví dụ, dự án khai báo `implementation("org.apache.commons:commons-lang3:3.14.0")` và áp dụng plugin `id("com.github.ben-manes.versions") version "0.51.0"`. Thư viện `commons-lang3` phục vụ mã ứng dụng; plugin `versions` mở rộng Gradle để kiểm tra phiên bản dependency. Chúng có cách định danh, thời điểm nạp và nguồn phân giải khác nhau.

Mục tiêu của bài học là chọn đúng repository cho từng loại, hiểu cơ chế plugin marker, tập trung cấu hình trong `settings.gradle.kts` và chẩn đoán lỗi trên máy cá nhân hoặc CI.

## 1. Hai loại phụ thuộc trong cùng một build

**Thư viện (project dependency)** là thành phần mã nguồn hoặc runtime mà chương trình cần. Ví dụ:

```kotlin
dependencies {
    implementation("org.apache.commons:commons-lang3:3.14.0")
    testImplementation("org.junit.jupiter:junit-jupiter:5.11.0")
}
```

Các dependency này được gắn với configuration như `implementation`, `api`, `runtimeOnly` hoặc `testImplementation`. Gradle phân giải chúng theo các repository khai báo cho **project dependency resolution**. Một artifact Maven thường mang tọa độ `group:artifact:version`, POM/module metadata và tệp JAR.

**Gradle plugin** bổ sung logic vào chính quá trình build: tạo task, cấu hình compiler, xuất bản artifact, kiểm tra chất lượng hoặc thực hiện thao tác khác. Ví dụ:

```kotlin
plugins {
    id("java-library")
    id("com.github.ben-manes.versions") version "0.51.0"
}
```

`java-library` là **plugin lõi** do Gradle cung cấp; nó không cần tải một plugin bên ngoài từ Maven Central hay Gradle Plugin Portal. Ngược lại, `com.github.ben-manes.versions` là plugin bên ngoài; Gradle phải tìm phần mềm triển khai plugin trong các **plugin repositories** mà build cho phép.

Điểm quan trọng: cả hai cơ chế đều có thể đọc dữ liệu định dạng Maven repository, nhưng chúng **không dùng chung danh sách repository theo mặc định**.

## 2. Bảng phân biệt nơi phân giải

| Đặc điểm | Thư viện của project | Plugin trong `plugins {}` |
| --- | --- | --- |
| Cú pháp tiêu biểu | `implementation("group:artifact:version")` | `id("plugin.id") version "x.y.z"` |
| Cấu hình repository tập trung | `dependencyResolutionManagement { repositories { ... } }` | `pluginManagement { repositories { ... } }` |
| Vị trí cấu hình nên dùng | `settings.gradle.kts` | `settings.gradle.kts`, gần đầu file |
| Nguồn thông dụng | Maven Central, Maven nội bộ, Ivy repository | Gradle Plugin Portal, Maven repo chứa plugin marker/implementation |
| Thời điểm dùng | Khi Gradle phân giải configuration của project | Khi Gradle xử lý yêu cầu plugin và cấu hình build |
| Khóa định danh cơ bản | GAV: `group:artifact:version` | Plugin ID + version; có thể qua plugin marker |
| Khi lỗi tải | “Could not find/resolve …” trong dependency configuration | “Plugin [id: …] was not found …” |
| Có thể lấy từ cache? | Có, nếu dữ liệu và metadata cần thiết đã sẵn có | Có, nếu plugin marker/implementation và các phụ thuộc cần thiết đã sẵn có |

Ngoài `plugins {}` còn có cơ chế cũ `buildscript { dependencies { classpath(...) } }` với tập repository riêng. Cơ chế này sẽ được phân biệt ở phần sau.

## 3. `dependencyResolutionManagement.repositories`: nơi tìm thư viện

Với Gradle hiện đại, nên đặt repository dùng cho thư viện tại **settings** để các module tuân theo cùng chính sách:

```kotlin
// settings.gradle.kts
import org.gradle.api.initialization.resolve.RepositoriesMode

dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)

    repositories {
        mavenCentral()
    }
}
```

Cấu hình này nói rằng các dependency khai báo trong `dependencies {}` của project sẽ được tìm qua Maven Central. Chế độ `FAIL_ON_PROJECT_REPOS` yêu cầu dự án không tự khai báo thêm repository ở cấp project; nếu một plugin hoặc build script thêm `repositories { ... }` trái chính sách, Gradle có thể báo lỗi để tránh nguồn tải không đồng nhất. Trong trường hợp cần linh hoạt hơn, Gradle có các `RepositoriesMode` khác như `PREFER_SETTINGS`.

Đối với dự án dùng cấu hình cũ, repository thư viện cũng có thể khai báo ngay trong `build.gradle.kts`:

```kotlin
// build.gradle.kts — dạng cấu hình ở cấp project
repositories {
    mavenCentral()
}

dependencies {
    implementation("org.apache.commons:commons-lang3:3.14.0")
}
```

Đoạn trên chỉ dùng được nếu build không áp dụng chính sách settings cấm repository ở cấp project. Một `mavenCentral()` đặt ở đây **không biến Maven Central thành plugin repository** cho khối `plugins {}`.

### Maven Central và artifact nội bộ

Với dependency công khai, `mavenCentral()` thường là lựa chọn đúng. Với thư viện chưa công bố lên Central, cần khai báo kho doanh nghiệp có chứa GAV đó:

```kotlin
// Trong dependencyResolutionManagement.repositories
maven {
    url = uri("https://repo.example.org/repository/maven-releases/")
    content {
        includeGroup("com.example.internal")
    }
}
mavenCentral()
```

URL `repo.example.org` chỉ để minh họa. Filter `content` hạn chế nhóm artifact cần hỏi tại repository, giúp rõ nguồn và giảm nguy cơ chọn artifact sai. Nếu cần buộc một nhóm **chỉ** đến từ một repository nhất định, hãy cân nhắc cơ chế `exclusiveContent`. Việc artifact có tọa độ GAV hợp lệ không có nghĩa nó hiện diện trên Maven Central.

## 4. `pluginManagement.repositories`: nơi tìm plugin

Plugin được khai báo bằng `plugins {}` phải được Gradle xác định **trước khi** áp dụng logic của plugin đó vào project. Vì vậy, repository dành cho plugin được thiết lập trong `settings.gradle.kts`:

```kotlin
// settings.gradle.kts — khối pluginManagement là khối đầu tiên
pluginManagement {
    repositories {
        gradlePluginPortal()
        mavenCentral()
    }
}
```

`gradlePluginPortal()` khai báo Gradle Plugin Portal, nơi phổ biến để tìm plugin do cộng đồng phát hành. Repository Maven bổ sung có thể hữu ích khi plugin marker hoặc artifact triển khai nằm trên Maven Central. Gradle tìm theo các repository được cấu hình và điều kiện phân giải; thứ tự, metadata và cache có thể ảnh hưởng kết quả thực tế.

Nếu **không khai báo** danh sách `pluginManagement.repositories`, Gradle sử dụng Gradle Plugin Portal làm plugin repository mặc định cho cơ chế `plugins {}` (trừ những trường hợp như plugin lõi hoặc plugin được cung cấp qua included build). Khi **đã tự khai báo** repositories trong `pluginManagement`, danh sách đó trở thành cấu hình hiệu lực: nếu muốn truy cập Plugin Portal, hãy thêm `gradlePluginPortal()`.

Địa chỉ Maven repository của Plugin Portal thường có dạng:

```text
https://plugins.gradle.org/m2/
```

Đây là endpoint phục vụ artifact/plugin metadata cho Gradle, **khác** trang web [https://plugins.gradle.org/](https://plugins.gradle.org/) dùng để khám phá plugin trên trình duyệt. Khai báo `gradlePluginPortal()` giúp Gradle dùng endpoint phù hợp, thay vì tự dùng URL của trang HTML.

### Plugin marker là gì?

Một yêu cầu plugin ngoài như:

```kotlin
plugins {
    id("com.github.ben-manes.versions") version "0.51.0"
}
```

thường được phân giải qua **plugin marker artifact**. Theo quy ước, marker có tọa độ:

```text
<plugin-id>:<plugin-id>.gradle.plugin:<version>
```

Ví dụ plugin ID trên tương ứng với marker dạng:

```text
com.github.ben-manes.versions:
com.github.ben-manes.versions.gradle.plugin:
0.51.0
```

Marker metadata trỏ đến module **triển khai** plugin. Gradle còn phải tải module này và các dependency của nó. Do đó, một plugin có thể thất bại khi marker thiếu, implementation không truy cập được, hoặc một dependency bắc cầu không có trong các repository mà quá trình phân giải sử dụng.

**Đăng JAR plugin lên Maven Central chưa chắc đủ để sử dụng ngay bằng `plugins { id(...) version ... }`.** Repository phải chứa metadata/plugin marker thích hợp hoặc build phải có mapping plugin ID tới implementation module. Ngược lại, một artifact plugin có mặt trên Gradle Plugin Portal cũng không tự động khiến nó trở thành dependency thư viện của ứng dụng nếu chưa được khai báo đúng.

## 5. Ví dụ hoàn chỉnh: hai nguồn phân giải trong một project

Ví dụ này tách rõ hai nhóm repository và có thể dùng làm điểm bắt đầu cho một dự án Gradle Kotlin DSL. Chọn phiên bản plugin tương thích với phiên bản Gradle/JDK của dự án khi áp dụng thực tế.

```kotlin
// settings.gradle.kts
import org.gradle.api.initialization.resolve.RepositoriesMode

pluginManagement {
    repositories {
        gradlePluginPortal()
        mavenCentral()
    }
}

dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
    repositories {
        mavenCentral()
    }
}

rootProject.name = "jvm-central-consumer"
```

```kotlin
// build.gradle.kts
plugins {
    id("java-library") // Plugin lõi: Gradle cung cấp sẵn
    id("com.github.ben-manes.versions") version "0.51.0"
}

dependencies {
    implementation("org.apache.commons:commons-lang3:3.14.0")
    testImplementation("org.junit.jupiter:junit-jupiter:5.11.0")
}

tasks.test {
    useJUnitPlatform()
}
```

Trong ví dụ:

1. Khi xử lý `plugins {}`, Gradle cần tìm plugin ngoài `com.github.ben-manes.versions` qua `pluginManagement.repositories`. Plugin `java-library` đã đi kèm Gradle.
2. Khi project cần thư viện cho `compileClasspath` hoặc `testRuntimeClasspath`, Gradle tìm `commons-lang3` và JUnit qua `dependencyResolutionManagement.repositories`.
3. Cả hai cơ chế có thể tải artifact rồi cache trong Gradle user home (thường là `~/.gradle/caches/`). **Cache không thay đổi nguồn và chính sách repository của mỗi cơ chế**.

Nếu xóa `gradlePluginPortal()` và chỉ để `mavenCentral()` trong `pluginManagement`, một số plugin có thể không resolve được nếu marker chỉ xuất hiện trên Plugin Portal. Ngược lại, chỉ có `gradlePluginPortal()` không bảo đảm mọi dependency ứng dụng đều được resolve từ Maven Central.

## 6. Luồng phân giải: giống định dạng artifact, khác điểm bắt đầu

```mermaid
flowchart TD
  S["settings.gradle.kts"] --> PM["pluginManagement.repositories"]
  S --> DM["dependencyResolutionManagement.repositories"]
  B["build.gradle.kts"] --> P["plugins: id + version"]
  B --> D["dependencies: group:artifact:version"]
  P --> PM
  D --> DM
  PM --> M["Plugin marker (plugin ID → implementation)"]
  M --> I["JAR/plugin implementation + phụ thuộc"]
  DM --> A["POM/module metadata + JAR thư viện"]
  I --> C["Gradle cache cục bộ"]
  A --> C
```

Sơ đồ trên mô tả trường hợp plugin ngoài được phát hành qua plugin marker. Plugin lõi không cần kho ngoài; plugin được cung cấp từ `includeBuild` có thêm đường phân giải nội bộ. Với project dependency, `project(":module")` cũng không cần Maven Central.

Hai luồng có thể cùng trỏ về một máy chủ repository manager của doanh nghiệp, nhưng điều đó **không hợp nhất** ý nghĩa của hai khối cấu hình.

## 7. Dự án công ty: sử dụng proxy/mirror riêng cho từng loại

Trong CI/CD có chính sách chặn Internet, doanh nghiệp thường đặt repository manager nội bộ (Nexus Repository, Artifactory hoặc giải pháp tương đương). Hai điểm truy cập có thể là:

- `https://repo.example.org/repository/gradle-plugins/`: proxy hoặc group chứa plugin marker, implementation và dependency cần thiết.
- `https://repo.example.org/repository/maven-public/`: group chứa Maven Central proxy và artifact nội bộ phục vụ project dependencies.

Cấu hình có thể như sau:

```kotlin
// settings.gradle.kts
import org.gradle.api.initialization.resolve.RepositoriesMode

pluginManagement {
    repositories {
        maven {
            name = "companyPluginRepository"
            url = uri("https://repo.example.org/repository/gradle-plugins/")
            credentials {
                username = providers.environmentVariable("REPO_USER").orNull
                password = providers.environmentVariable("REPO_TOKEN").orNull
            }
        }
    }
}

dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
    repositories {
        maven {
            name = "companyMavenGroup"
            url = uri("https://repo.example.org/repository/maven-public/")
            credentials {
                username = providers.environmentVariable("REPO_USER").orNull
                password = providers.environmentVariable("REPO_TOKEN").orNull
            }
        }
    }
}
```

Trong ví dụ, chỉ có các endpoint nội bộ được khai báo. Quản trị viên phải cấu hình **upstream đúng**: kho plugin cần có plugin marker, plugin implementation và dependency của plugin; kho thư viện cần có những artifact ứng dụng sử dụng. Chỉ tạo URL nội bộ mà chưa cấu hình nội dung upstream không đủ.

Nếu công ty dùng chung một URL group đáp ứng cả hai nhu cầu, có thể khai báo cùng URL ở **cả hai khối**. Khái niệm repository tách biệt ở cấp cấu hình Gradle, dù hạ tầng vật lý có thể chung.

Không đưa username/password/token cố định vào VCS. Trong CI, biến môi trường được cung cấp từ secret store có quyền tối thiểu; nếu một repository cho phép anonymous read thì cấu hình credential có thể không cần thiết.

### Khi dùng proxy của Gradle Plugin Portal

Proxy plugin của tổ chức cần phục vụ được metadata marker và các module plugin phụ thuộc. Một số plugin có implementation hoặc dependency trên Maven Central hay các repository khác. Cần xác minh bản đồ nguồn cụ thể thay vì suy luận rằng proxy một hostname là đã đầy đủ.

Với yêu cầu kiểm soát chuỗi cung ứng, hãy quản trị quyền publish nội bộ, hạn chế repository nguồn theo group khi có thể, khóa phiên bản và xác minh artifact trong môi trường sạch. Cache có thể giúp tốc độ, nhưng không tự chứng minh nguồn gốc artifact.

## 8. Phân biệt `plugins {}`, `buildscript {}` và version catalogs

Bảng sau giúp tránh nhầm các cơ chế trông giống nhau:

| Cú pháp | Mục đích | Repository hiệu lực |
| --- | --- | --- |
| `plugins { id("...") version "..." }` | Áp dụng plugin theo plugin ID | `pluginManagement.repositories`, hoặc nguồn plugin đặc biệt như included build |
| `dependencies { implementation("g:a:v") }` | Thêm dependency ứng dụng | `dependencyResolutionManagement.repositories` hoặc project `repositories` theo chính sách |
| `buildscript { dependencies { classpath("g:a:v") } }` | Thêm JAR vào classpath build script kiểu cũ | `buildscript.repositories` |
| `alias(libs.plugins.somePlugin)` | Đọc plugin ID/version từ version catalog | Vẫn là plugin resolution, không biến thành thư viện |
| `implementation(libs.someLibrary)` | Đọc GAV/version từ version catalog | Vẫn là dependency resolution |

Ví dụ cách dùng plugin qua cơ chế `buildscript` cũ:

```kotlin
buildscript {
    repositories {
        mavenCentral()
    }
    dependencies {
        classpath("com.example.build:custom-gradle-plugin:1.2.3")
    }
}

apply(plugin = "com.example.custom")
```

Tọa độ và plugin ID trên chỉ để minh họa. Với cách này, `buildscript.repositories` quyết định nơi lấy JAR đưa vào classpath của script; `pluginManagement.repositories` không tự động thay thế nó. Với plugin hỗ trợ `plugins {}`, cách mới thường dễ tập trung và quản lý hơn.

**Version catalog** cũng chỉ đổi nơi lưu ID và phiên bản: alias `libs.plugins.versions` vẫn đi qua plugin resolution; alias `libs.commons.lang3` vẫn đi qua project dependency resolution. Đừng đọc tên alias rồi suy ra repository.

Một số phần build độc lập như `buildSrc` hoặc included build để tạo plugin nội bộ có thể có **settings/repositories riêng**. Nếu một phần build vẫn lỗi khi project chính đã cấu hình repositories, hãy kiểm tra phạm vi build sở hữu nó.

## 9. Các lỗi thực tế và cách xác định đúng chỗ sửa

| Thông báo hoặc triệu chứng | Thành phần liên quan | Hướng kiểm tra |
| --- | --- | --- |
| `Plugin [id: '…', version: '…'] was not found` | Plugin resolution | `pluginManagement.repositories`, plugin ID/version, marker metadata, Plugin Portal/proxy, included builds |
| Không tìm được `group:artifact:version` cho `compileClasspath` | Dependency resolution | `dependencyResolutionManagement.repositories`, GAV, artifact ở Maven Central/nội bộ |
| Có `mavenCentral()` trong `repositories {}` nhưng plugin vẫn lỗi | Plugin resolution | Kiểm tra plugin repositories, không chỉ project repositories |
| Có `gradlePluginPortal()` nhưng thư viện nội bộ vẫn lỗi | Dependency resolution | Thêm kho thư viện nội bộ vào dependency repositories |
| `401 Unauthorized` hoặc `403 Forbidden` trên URL repository | Quyền truy cập | Kiểm tra credential/secret CI, quyền đọc kho và endpoint được gọi |
| `Could not resolve plugin artifact` sau khi tìm được marker | Plugin implementation/phụ thuộc | Xem module mà marker trỏ tới và những repository có thể phục vụ nó |
| Gradle báo repository đã được khai báo ở project nhưng settings cấm | Chính sách repositories | Kiểm tra `FAIL_ON_PROJECT_REPOS` và nơi plugin/script đã thêm repository |
| Máy A build được, runner CI sạch không build được | Nguồn đã cache hoặc repository không đồng nhất | Kiểm tra `settings.gradle.kts`, nguồn mạng/secret runner, phiên bản Gradle và cache |
| Build chạy offline bị lỗi | Thiếu metadata/artifact trong cache | Chạy online qua nguồn hợp lệ để tải đầy đủ trước khi dùng offline |

### Lệnh chẩn đoán hữu ích

```bash
# Xác nhận bản Gradle đang dùng qua wrapper của dự án
./gradlew --version

# Xem phụ thuộc của một configuration
./gradlew dependencies --configuration compileClasspath

# Xem cách chọn một dependency cụ thể
./gradlew dependencyInsight \
  --dependency commons-lang3 \
  --configuration compileClasspath

# Chạy lại với log chi tiết hơn khi cần kiểm tra repository được truy cập
./gradlew help --info

# Chỉ dùng dữ liệu đã cache, không lấy thêm từ remote repositories
./gradlew help --offline
```

Các lệnh dùng cú pháp shell kiểu Linux/macOS. Trên Windows có thể dùng `gradlew.bat` thay cho `./gradlew`. `--info` hữu ích để xác định request thất bại, nhưng nếu dùng `--debug` trong CI hãy kiểm soát log để tránh lộ thông tin nhạy cảm. `--offline` chỉ chạy được nếu Gradle đã có đủ dữ liệu cần thiết cho các plugin và dependency liên quan.

**Lưu ý:** `--refresh-dependencies` yêu cầu Gradle kiểm tra làm mới dependency metadata/artifact khi phù hợp, nhưng không khắc phục được GAV không tồn tại, plugin marker thiếu hoặc credential sai. Đừng xóa toàn bộ `~/.gradle/caches` như bước đầu tiên khi chưa biết lỗi thuộc plugin hay dependency.

## 10. Tình huống thực hành có đáp án

**Tình huống A.** Một dự án có:

```kotlin
// build.gradle.kts
plugins {
    id("com.github.ben-manes.versions") version "0.51.0"
}

repositories {
    mavenCentral()
}
```

Dù Maven Central tải được thư viện bình thường, việc áp dụng plugin vẫn thất bại. Cần kiểm tra đâu trước?

**Đáp án:** Kiểm tra `pluginManagement.repositories` trong `settings.gradle.kts` (và nguồn Plugin Portal mặc định nếu chưa ghi đè), plugin ID/version và khả năng truy cập plugin marker/implementation. `repositories { mavenCentral() }` trong project chỉ điều khiển thư viện của project, không cấu hình nơi tìm plugin trong `plugins {}`.

**Tình huống B.** Công ty muốn mọi dependency ứng dụng phải qua `https://repo.example.org/repository/maven-public/`, còn plugin phải qua `https://repo.example.org/repository/gradle-plugins/`. Đặt hai URL ở đâu?

**Đáp án:** URL plugin trong `pluginManagement.repositories`; URL dependency trong `dependencyResolutionManagement.repositories` của `settings.gradle.kts`. Có thể sử dụng `FAIL_ON_PROJECT_REPOS` để ngăn project tự thêm kho khác. Bảo đảm proxy nội bộ được cấu hình đầy đủ và CI có quyền đọc.

**Tình huống C.** Người học chuyển từ `plugins { id("custom.plugin") version "1.2.3" }` sang một alias trong `libs.versions.toml`. Có cần chuyển repository của plugin vào `dependencyResolutionManagement` không?

**Đáp án:** Không. Alias cho plugin vẫn là plugin request; repository thuộc `pluginManagement`. Version catalog quản lý tên/phiên bản, không đổi cơ chế resolve.

**Tình huống D.** Team đã publish một JAR plugin vào Maven Central theo GAV `com.example.build:my-plugin:1.0.0`. Dự án khác gọi `id("com.example.my-plugin") version "1.0.0"` nhưng Gradle báo không tìm thấy plugin.

**Đáp án:** Kiểm tra xem repository plugin có marker cho ID/version đó hay chưa, có trỏ tới implementation module chính xác hay không, và repository ấy có nằm trong `pluginManagement.repositories` hay không. Nếu plugin chưa xuất bản marker, có thể bổ sung marker đúng chuẩn hoặc cấu hình `pluginManagement.resolutionStrategy` ánh xạ plugin ID sang module triển khai khi phù hợp. Việc Maven Central có JAR theo GAV chưa đủ bảo đảm cơ chế `plugins {}` tìm ra plugin.

**Tình huống E.** CI đã cache Maven Central proxy phục vụ thư viện nhưng build vẫn fail ở giai đoạn áp dụng plugin. Có thể kết luận cache đang hỏng không?

**Đáp án:** Chưa. Trước hết xác định request thuộc plugin marker hay plugin implementation, kiểm tra `pluginManagement` và nguồn proxy plugin riêng. Cache dependency ứng dụng có thể hoàn toàn bình thường trong khi plugin repository thiếu nội dung.

## 11. Tài liệu tham khảo

- [Gradle User Manual — Declaring Repositories](https://docs.gradle.org/current/userguide/declaring_repositories.html): nguyên tắc chọn nguồn dependency và plugin.
- [Gradle User Manual — Centralizing Repository Declarations](https://docs.gradle.org/current/userguide/centralizing_repositories.html): cấu hình repository tại `settings.gradle.kts`.
- [Gradle User Manual — Plugins](https://docs.gradle.org/current/userguide/plugins.html): cách áp dụng plugin và cơ chế plugin resolution.
- [Gradle User Manual — Version Catalogs](https://docs.gradle.org/current/userguide/version_catalogs.html): quản lý dependency/plugin aliases.
- [Gradle Plugin Portal](https://plugins.gradle.org/): khám phá Gradle plugin.
- [Maven Central](https://central.sonatype.com/): tra cứu artifact và thư viện JVM công khai.

Khi gặp lỗi “không tìm thấy artifact” trong Gradle, hãy nhìn **nơi yêu cầu được khai báo** trước: `plugins {}` cần kiểm tra `pluginManagement.repositories`, còn `implementation(...)` cần kiểm tra `dependencyResolutionManagement.repositories`. Việc hai bên cùng có thể tải JAR từ Maven repository không làm chúng trở thành một cơ chế. Phân biệt rõ từ đầu giúp build nhất quán giữa máy lập trình viên, CI và môi trường phân phối thư viện lên Maven Central.

