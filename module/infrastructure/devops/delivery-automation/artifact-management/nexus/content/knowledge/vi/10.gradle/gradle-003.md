# Phân biệt pluginManagement với dependencyResolutionManagement

> **Chương:** Gradle
> **Học phần:** `DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS`
> **Phạm vi:** Sử dụng Sonatype Nexus Repository để cung cấp repository hosted, proxy và group cho Gradle; kiểm soát đường tải plugin, dependency, quyền đọc, tích hợp CI/CD và xử lý sự cố.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt vai trò của `pluginManagement` và `dependencyResolutionManagement` trong `settings.gradle` hoặc `settings.gradle.kts`.
2. Giải thích **plugin được tìm và tải theo cơ chế riêng**, còn thư viện của dự án dùng repository cấu hình cho dependency resolution.
3. Cấu hình Nexus **Maven proxy / hosted / group** để Gradle đọc plugin marker, plugin implementation và dependency ứng dụng qua các endpoint thích hợp.
4. Sử dụng `repositoriesMode` để tập trung hóa repository và hiểu giới hạn của từng chế độ.
5. Biết nơi khai báo phiên bản plugin, version catalog và lý do chúng không làm thay đổi đường tải plugin.
6. Phân biệt cấu hình **đọc** với `publishing.repositories` dùng để **đẩy artifact** lên Nexus hosted.
7. Chẩn đoán lỗi bằng thông điệp Gradle, log Nexus, trạng thái proxy, cache và kiểm tra trên runner CI.

**Bối cảnh ví dụ:** Tổ chức có Nexus Repository 3 với Maven 2 hosted, Maven 2 proxy tới Maven Central, Maven 2 proxy tới Gradle Plugin Portal và Maven group cho client. Các tên repository, tài khoản và hostname dùng trong bài là **giả định minh họa**, phải tạo và xác minh trước khi chạy.

## 2. Hai vùng cấu hình, hai luồng tải khác nhau

Gradle có nhiều loại mã cần tải trong quá trình build. Hai loại phổ biến nhất:

- **Plugin Gradle**: mở rộng Gradle, tạo task và convention. Ví dụ `org.springframework.boot`, `com.diffplug.spotless` hoặc plugin nội bộ `com.acme.quality`. Plugin có thể chạy ngay ở giai đoạn configuration của build.
- **Project dependency**: thư viện nằm trong các configuration như `compileClasspath`, `runtimeClasspath`, `testRuntimeClasspath`, ví dụ `com.fasterxml.jackson.core:jackson-databind:2.17.2` hoặc `org.junit.jupiter:junit-jupiter:5.11.4`.

Cùng là artifact Maven với POM/JAR, nhưng **Gradle quyết định repository cần dùng dựa trên mục đích tải**.

| Nội dung | `pluginManagement { }` | `dependencyResolutionManagement { }` |
| --- | --- | --- |
| **Mục đích** | Chọn kho tìm **Gradle plugins** sử dụng `plugins { }` và quy tắc/version plugin | Chọn kho tìm **dependency của project** và quản lý version catalog |
| **Vị trí** | `settings.gradle` hoặc `settings.gradle.kts`; phải là block đầu tiên | `settings.gradle` hoặc `settings.gradle.kts` |
| **Nguồn khai báo chính** | `repositories { }` bên trong `pluginManagement` | `repositories { }` bên trong `dependencyResolutionManagement` |
| **Khách hàng sử dụng** | `plugins { id("...") version "..." }` trong settings/project builds | `dependencies { implementation("group:name:version") }` và configurations của project |
| **Chọn version** | `plugins { }`, `resolutionStrategy` hoặc version được yêu cầu | `versionCatalogs { }`, constraints và metadata dependency |
| **Giới hạn repository project** | Không có `repositoriesMode` tương đương | `PREFER_PROJECT`, `PREFER_SETTINGS`, `FAIL_ON_PROJECT_REPOS` |
| **Mặc định liên quan** | Nếu không tự cấu hình, Plugins DSL tìm ở Gradle Plugin Portal cho plugin bên ngoài | Không có Maven Central tự động cho mọi project; phải khai báo các repository cần thiết |
| **Nexus endpoint phù hợp** | Group có plugin marker, implementation và các dependency liên quan | Maven group chứa hosted nội bộ và proxy các nguồn dependency cần dùng |
| **Có thay thế publish?** | Không | Không |

### Ví dụ hành vi sai

Dự án chỉ có:

```kotlin
// settings.gradle.kts
dependencyResolutionManagement {
    repositories {
        maven {
            url = uri("https://nexus.example.internal/repository/maven-public/")
        }
    }
}
```

```kotlin
// build.gradle.kts
plugins {
    id("com.diffplug.spotless") version "6.25.0"
}

dependencies {
    implementation("com.fasterxml.jackson.core:jackson-databind:2.17.2")
}
```

Dependency Jackson có thể đi qua Nexus, nhưng **plugin Spotless chưa được hướng qua Nexus bằng `pluginManagement`**. Nếu không có cấu hình khác, Gradle có thể truy cập Plugin Portal mặc định; khi runner không có Internet, lỗi có thể xảy ra trước cả lúc dependency ứng dụng được tải. Mẫu này còn giả định plugin Java thích hợp đã được áp dụng để có configuration `implementation`; ví dụ bên dưới sẽ bổ sung `java-library` cho đầy đủ.

### Tại sao plugin cần được giải quyết sớm?

Gradle thường trải qua ba giai đoạn:

1. **Initialization**: xử lý settings, danh sách project và cơ chế plugin resolution ban đầu.
2. **Configuration**: nạp project build scripts, xử lý `plugins { }`, tạo task, dependency graph và cấu hình.
3. **Execution**: thực thi task như `compileJava`, `test`, `publish`.

Plugin dùng để tạo chính các task và convention đó nên phải được tìm trước hoặc trong giai đoạn cấu hình. Dependency ứng dụng sẽ được resolve khi một configuration cần tới chúng, tùy cách sử dụng và tính lazy của Gradle. Hai luồng có thể giao nhau về **hệ thống lưu trữ Nexus**, nhưng không dùng chung khai báo repository một cách tự động.

```mermaid
flowchart TD
    SETTINGS["settings.gradle(.kts)"] --> PM["pluginManagement.repositories"]
    SETTINGS --> DRM["dependencyResolutionManagement.repositories"]
    PM --> MARKER["Plugin marker: ID -> implementation"]
    MARKER --> IMPL["Plugin implementation + dependencies"]
    DRM --> DEPS["Project dependencies"]
    IMPL --> BUILD["Gradle build/tasks"]
    DEPS --> BUILD
    PM --> PG["Nexus plugin Maven group"]
    DRM --> DG["Nexus dependency Maven group"]
    PG --> HP["Hosted plugin nội bộ"]
    PG --> GP["Proxy Gradle Plugin Portal"]
    PG --> MC["Proxy Maven Central"]
    DG --> HI["Hosted Maven nội bộ"]
    DG --> MC
```

Một group Nexus có thể phục vụ **cả hai** luồng nếu chứa đầy đủ nguồn tương ứng, nhưng để kiểm toán rõ ràng, tổ chức có thể tách `gradle-plugins` và `maven-public`.

## 3. Plugin marker artifact: vì sao plugin không đơn giản là một JAR?

Với `plugins { id("com.acme.quality") version "1.2.0" }`, Gradle thường cần xác định **artifact thực thi** của plugin. Mặc định, nó tìm một **plugin marker** theo tọa độ Maven:

```text
groupId    = com.acme.quality
artifactId = com.acme.quality.gradle.plugin
version    = 1.2.0

=> com.acme.quality:com.acme.quality.gradle.plugin:1.2.0
```

Marker thường là POM chỉ đến implementation, ví dụ:

```xml
<!-- Minh họa ý tưởng plugin marker POM -->
<project xmlns="http://maven.apache.org/POM/4.0.0">
  <modelVersion>4.0.0</modelVersion>
  <groupId>com.acme.quality</groupId>
  <artifactId>com.acme.quality.gradle.plugin</artifactId>
  <version>1.2.0</version>
  <packaging>pom</packaging>
  <dependencies>
    <dependency>
      <groupId>com.acme.build</groupId>
      <artifactId>quality-gradle-plugin</artifactId>
      <version>1.2.0</version>
    </dependency>
  </dependencies>
</project>
```

**Marker và implementation có thể ở hai tọa độ khác nhau**, thậm chí cần nguồn khác nhau. Vì vậy:

- Nexus `gradle-plugins` phải phục vụ marker `com.acme.quality:com.acme.quality.gradle.plugin:1.2.0`.
- Nexus cũng phải phục vụ `com.acme.build:quality-gradle-plugin:1.2.0` và những dependency cần cho implementation.
- Nếu chỉ upload JAR implementation vào hosted mà không có marker, request theo `plugins { }` có thể báo **plugin not found** dù JAR đã tồn tại.
- Khi publish plugin tự phát triển bằng `java-gradle-plugin` và `maven-publish` theo cấu hình phù hợp, Gradle có thể tạo và publish marker publications cùng plugin implementation.
- Nếu cần ánh xạ plugin ID trực tiếp sang implementation khi marker không có, sử dụng `pluginManagement.resolutionStrategy` có kiểm soát (xem mục 7).

**Plugin core** như `java`, `java-library`, `application` và `maven-publish` thuộc Gradle distribution, không yêu cầu Nexus có marker bên ngoài cho những plugin này.

### Plugin Portal qua Nexus

Gradle Plugin Portal có endpoint tương thích Maven repository:

```text
https://plugins.gradle.org/m2/
```

Để cache bằng Nexus, tạo **Maven 2 proxy** tới endpoint này, ví dụ `gradle-plugin-portal-proxy`. Plugin Portal có thể chuyển hướng download artifact tới `https://plugins-artifacts.gradle.org/`; firewall/outbound proxy cần cho phép hostname thực tế cần thiết.

Một số implementation hoặc dependency của plugin được phát hành trên **Maven Central**. Vì thế, proxy Portal **một mình** có thể chưa đủ. Giải pháp thực tế thường là group Maven cho plugin bao gồm Maven Central proxy, Gradle Plugin Portal proxy và hosted plugin nội bộ.

```text
Nexus Repository
├── gradle-plugin-portal-proxy (maven2/proxy)
│     remote: https://plugins.gradle.org/m2/
├── maven-central-proxy       (maven2/proxy)
│     remote: https://repo.maven.apache.org/maven2/
├── gradle-plugins-internal   (maven2/hosted)
│     private plugin markers + implementations
├── maven-releases            (maven2/hosted)
│     internal application libraries
├── gradle-plugins            (maven2/group)
│     includes internal plugin hosted + plugin portal + central proxy
└── maven-public              (maven2/group)
      includes internal application hosted + central proxy
```

Những tên trên chỉ là **mẫu kiến trúc**. Nếu group không có đúng member chứa plugin marker và implementation, việc cấu hình Gradle đúng URL vẫn không khiến plugin tải được. Cần xét group member order, repository routing, release/snapshot policy và quyền đọc theo định dạng Maven.

## 4. Vị trí và thứ tự block trong settings

`pluginManagement { }` phải là **block đầu tiên trong `settings.gradle(.kts)`** theo quy tắc Gradle. Không đặt `rootProject.name`, `include`, `dependencyResolutionManagement` hoặc biến tùy ý ở phía trước.

Cấu trúc khuyến nghị:

```kotlin
// settings.gradle.kts
pluginManagement {
    repositories {
        // Các repository dùng để resolve plugin
    }
    // plugins { } và resolutionStrategy { } nếu cần
}

dependencyResolutionManagement {
    repositories {
        // Các repository dùng để resolve dependency của project
    }
}

rootProject.name = "orders-service"
include(":app", ":core")
```

**Thứ tự này quan trọng về mặt cú pháp lẫn vòng đời:** settings được xử lý sớm để biết cách resolve plugin trong build. Nếu có `plugins { }` áp dụng **settings plugin**, Gradle cũng sẽ cần plugin repository ở giai đoạn xử lý settings. Đường tải project dependency không thay thế nó.

### Một điều thường gây nhầm

Trong `settings.gradle.kts`, cú pháp:

```kotlin
pluginManagement {
    repositories {
        gradlePluginPortal()
    }
}
```

điều khiển plugin tải bởi Plugins DSL. Còn trong `build.gradle.kts`:

```kotlin
repositories {
    mavenCentral()
}
```

chủ yếu định nghĩa nguồn dependency của project đó. Một `repositories { }` thuộc **buildscript** có phạm vi khác:

```kotlin
buildscript {
    repositories {
        mavenCentral()
    }
    dependencies {
        classpath("com.acme.build:legacy-plugin:1.0.0")
    }
}
```

Mẫu `buildscript.classpath` và `apply(plugin = "...")` là đường sử dụng plugin kiểu cũ; cần xét riêng khi chuyển dự án legacy sang chính sách Nexus. Cấu hình `pluginManagement.repositories` **không tự viết lại toàn bộ** repository trong `buildscript { repositories { } }`, init scripts hoặc các included builds có settings riêng.

## 5. Cấu hình Kotlin DSL hoàn chỉnh với Nexus

Ví dụ này phù hợp một multi-project Gradle dùng Nexus group riêng cho plugin và dependency. Các endpoint yêu cầu read authentication; môi trường public/anonymous có thể bỏ `credentials`.

### 5.1. `settings.gradle.kts`

```kotlin
pluginManagement {
    repositories {
        maven {
            name = "nexus-gradle-plugins"
            url = uri(
                "https://nexus.example.internal/repository/gradle-plugins/"
            )
            credentials {
                username = providers.environmentVariable("NEXUS_READ_USER").orNull
                password = providers.environmentVariable("NEXUS_READ_PASSWORD").orNull
            }
        }
        // Không khai báo gradlePluginPortal() ở đây khi muốn
        // toàn bộ plugin bên ngoài đi qua Nexus.
    }
}

dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)

    repositories {
        maven {
            name = "nexus-maven-public"
            url = uri(
                "https://nexus.example.internal/repository/maven-public/"
            )
            credentials {
                username = providers.environmentVariable("NEXUS_READ_USER").orNull
                password = providers.environmentVariable("NEXUS_READ_PASSWORD").orNull
            }
        }
    }
}

rootProject.name = "orders-service"
include(":app")
```

Điều kiện để chạy:

- **Nexus `gradle-plugins`** phải có member hosted/plugin portal/Maven Central cần thiết, giúp Gradle tìm được marker và implementation.
- **Nexus `maven-public`** phải có dependency được project sử dụng, ví dụ Maven Central proxy và Maven hosted nội bộ.
- `NEXUS_READ_USER` và `NEXUS_READ_PASSWORD` do CI/CD hoặc secret manager cấp ở môi trường chạy Gradle, không được commit.
- Máy chạy phải tin cậy chứng chỉ TLS của Nexus. Không dùng `allowInsecureProtocol` hoặc vô hiệu hóa kiểm tra chứng chỉ để “sửa nhanh”.
- `FAIL_ON_PROJECT_REPOS` sẽ cố ý gây lỗi nếu project/plugin cố thêm repository vào project, nhằm áp dụng chính sách tập trung.

Nếu dùng proxy/anonymous repository không cần credential, nên loại bỏ block `credentials` để tránh Gradle yêu cầu thông tin xác thực không cần thiết.

### 5.2. `app/build.gradle.kts`

```kotlin
plugins {
    id("java-library")
    id("com.acme.quality") version "1.2.0"
}

dependencies {
    implementation("com.fasterxml.jackson.core:jackson-databind:2.17.2")
    testImplementation("org.junit.jupiter:junit-jupiter:5.11.4")
}

tasks.test {
    useJUnitPlatform()
}
```

Trong ví dụ:

- `java-library` là core plugin Gradle, không cần tải marker từ Nexus.
- `com.acme.quality` **là plugin giả định**, phải tồn tại thực tế trên Nexus (marker + implementation) hoặc cấu hình resolution strategy thay thế.
- Jackson/JUnit là **project dependencies** và được tải theo `dependencyResolutionManagement.repositories`.
- Gradle có thể cần thêm các plugin hoặc dependency của chính plugin; chúng được xử lý theo luồng plugin resolution, không tự lấy từ `maven-public` trừ khi group plugin có member cần thiết.

Nếu chỉ muốn thử luồng dependency mà chưa có plugin nội bộ, có thể tạm bỏ dòng `id("com.acme.quality") version "1.2.0"` trong bản lab. Nếu muốn thử plugin công cộng, thay bằng một ID/version thật đã kiểm tra marker/implementation qua Nexus.

### 5.3. Bản Groovy DSL tương đương

```groovy
// settings.gradle
pluginManagement {
    repositories {
        maven {
            name = 'nexus-gradle-plugins'
            url = uri('https://nexus.example.internal/repository/gradle-plugins/')
            credentials {
                username = System.getenv('NEXUS_READ_USER')
                password = System.getenv('NEXUS_READ_PASSWORD')
            }
        }
    }
}

dependencyResolutionManagement {
    repositoriesMode = RepositoriesMode.FAIL_ON_PROJECT_REPOS

    repositories {
        maven {
            name = 'nexus-maven-public'
            url = uri('https://nexus.example.internal/repository/maven-public/')
            credentials {
                username = System.getenv('NEXUS_READ_USER')
                password = System.getenv('NEXUS_READ_PASSWORD')
            }
        }
    }
}

rootProject.name = 'orders-service'
include 'app'
```

```groovy
// app/build.gradle
plugins {
    id 'java-library'
    id 'com.acme.quality' version '1.2.0'
}

dependencies {
    implementation 'com.fasterxml.jackson.core:jackson-databind:2.17.2'
    testImplementation 'org.junit.jupiter:junit-jupiter:5.11.4'
}

test {
    useJUnitPlatform()
}
```

Hai ví dụ Kotlin/Groovy cùng một mô hình. Không sao chép cú pháp Groovy sang `.gradle.kts` hay ngược lại. Trong môi trường nhiều project, khai báo repository tập trung tại settings giúp giảm việc mỗi module tự trỏ trực tiếp ra Internet.

## 6. Ba chế độ repositoriesMode của dependencyResolutionManagement

`dependencyResolutionManagement.repositoriesMode` là công cụ quản trị quan trọng. Nó kiểm soát cách Gradle phản ứng khi `build.gradle(.kts)` hoặc plugin áp dụng vào project khai báo repository mới.

| Chế độ | Hành vi | Khi nên chọn |
| --- | --- | --- |
| `PREFER_PROJECT` (**mặc định**) | Khi project có repository riêng, project repositories được ưu tiên và có thể thay thế danh sách từ settings trong phạm vi đó | Môi trường ít tập trung, đang chuyển đổi, team cần repo khác nhau |
| `PREFER_SETTINGS` | Danh sách repositories ở settings được ưu tiên; repository thêm vào project bị bỏ qua và sinh cảnh báo | Giai đoạn chuyển đổi sang quản trị tập trung |
| `FAIL_ON_PROJECT_REPOS` | Thêm project repository gây lỗi build ngay cả khi plugin làm việc đó | Môi trường yêu cầu chỉ các repository được phê duyệt |

### 6.1. Chế độ mặc định có thể làm lộ nguồn ngoài

Ví dụ settings:

```kotlin
dependencyResolutionManagement {
    repositories {
        maven {
            url = uri("https://nexus.example.internal/repository/maven-public/")
        }
    }
}
```

Project con lại có:

```kotlin
repositories {
    mavenCentral()
}
```

Khi dùng mặc định `PREFER_PROJECT`, dự án có thể dùng nguồn riêng thay vì repository tập trung. Nếu yêu cầu kiểm soát mọi dependency qua Nexus, chỉ thêm `dependencyResolutionManagement.repositories` là **chưa đủ**; phải xác định và khai báo `repositoriesMode` phù hợp.

### 6.2. FAIL_ON_PROJECT_REPOS và plugin tự thêm repo

Một số Gradle plugin tự cấu hình repository trong project. Với `FAIL_ON_PROJECT_REPOS`, build có thể lỗi kiểu:

```text
Build was configured to prefer settings repositories over project repositories
but repository 'MavenRepo' was added by build file / plugin ...
```

Đây thường là **hành vi dự kiến của chính sách**, không chứng minh Nexus hỏng. Cách xử lý:

1. Tìm chính xác plugin/file đã thêm repository.
2. Xem Gradle plugin có hỗ trợ tắt tự động thêm repository không.
3. Chuyển repository cần thiết vào settings theo chính sách và lọc đúng nội dung.
4. Nếu plugin thật sự không tương thích, đánh giá ngoại lệ hoặc chọn phiên bản/plugin phù hợp; không tắt strict mode chỉ để build nhanh trên production.

**Phạm vi của `repositoriesMode` là project dependency repositories.** Nó không phải “tường lửa tuyệt đối” cho mọi kết nối có thể thực hiện từ build script hoặc plugin; script tự gọi HTTP, legacy `buildscript`, init scripts, plugin management và included builds cần được kiểm soát riêng.

### 6.3. pluginManagement không có repositoriesMode tương tự

Plugin repositories cho `plugins { }` được xác định ở `pluginManagement` hoặc mặc định tương ứng. Một subproject không thêm được repository cho Plugins DSL bằng `pluginManagement.repositories` trong `build.gradle`. Do đó không có `PREFER_PROJECT`/`FAIL_ON_PROJECT_REPOS` cho plugin repositories trong chính block này.

Tuy nhiên, **cơ chế plugin legacy dùng `buildscript { }`**, convention plugin build hoặc included build có thể có cấu hình riêng. Chính sách kiểm soát build không thể chỉ dựa trên một block.

## 7. pluginManagement quản lý thêm version và resolution strategy

### 7.1. Tập trung version plugin trong settings

`pluginManagement` có thể chọn version mặc định cho plugin trong các build script:

```kotlin
// settings.gradle.kts
pluginManagement {
    plugins {
        id("com.acme.quality") version "1.2.0"
    }
    repositories {
        maven {
            url = uri(
                "https://nexus.example.internal/repository/gradle-plugins/"
            )
        }
    }
}
```

```kotlin
// app/build.gradle.kts
plugins {
    id("com.acme.quality")
}
```

Version được chọn là `1.2.0` từ settings. Đây là **quản lý version/plugin resolution**, không phải cấu hình version thư viện ứng dụng.

### 7.2. Ánh xạ ID plugin sang module implementation khi thiếu marker

Nếu một plugin nội bộ đã publish implementation `com.acme.build:quality-gradle-plugin:1.2.0` nhưng **không có marker**, có thể thêm resolution rule:

```kotlin
pluginManagement {
    resolutionStrategy {
        eachPlugin {
            if (requested.id.id == "com.acme.quality") {
                useModule(
                    "com.acme.build:quality-gradle-plugin:" +
                        (requested.version ?: "1.2.0")
                )
            }
        }
    }
    repositories {
        maven {
            url = uri(
                "https://nexus.example.internal/repository/gradle-plugins/"
            )
        }
    }
}
```

Rule này bỏ qua phép dò marker mặc định cho plugin ID đã match, rồi tìm implementation theo tọa độ chỉ định. **Implementation JAR vẫn phải là Gradle plugin hợp lệ**, có plugin descriptor/ID tương ứng. Nếu chỉ là một thư viện Java thông thường, `useModule` không biến nó thành plugin.

Đây là phương án có mục đích rõ khi dùng plugin tự quản lý. Trong hệ thống có thể publish đầy đủ marker, thường nên giữ cơ chế mặc định để giảm quy tắc riêng và hỗ trợ plugin portal tốt hơn.

## 8. dependencyResolutionManagement quản lý version catalog, nhưng không quyết định nguồn plugin

`dependencyResolutionManagement` còn hỗ trợ **version catalogs** để định nghĩa thống nhất version và alias thư viện/plugin.

Ví dụ sử dụng `gradle/libs.versions.toml`:

```toml
[versions]
junit = "5.11.4"
spotless = "6.25.0"

[libraries]
junit-jupiter = { module = "org.junit.jupiter:junit-jupiter", version.ref = "junit" }

[plugins]
spotless = { id = "com.diffplug.spotless", version.ref = "spotless" }
```

Trong `build.gradle.kts`:

```kotlin
plugins {
    id("java-library")
    alias(libs.plugins.spotless)
}

dependencies {
    testImplementation(libs.junit.jupiter)
}

tasks.test {
    useJUnitPlatform()
}
```

**Điểm tinh tế:** plugin alias được định nghĩa trong version catalog, nhưng **plugin vẫn được tải qua `pluginManagement.repositories`**. JUnit dependency từ cùng catalog lại được tìm qua `dependencyResolutionManagement.repositories`. Catalog quyết định **tọa độ và version**, repository block quyết định **nguồn tải**.

Một catalog mặc định tên `libs` có thể được Gradle nhận từ `gradle/libs.versions.toml`; nếu tổ chức dùng catalog tùy chỉnh hoặc build Gradle cũ, cần kiểm tra mức hỗ trợ/version và cách khai báo riêng. Trong settings plugin DSL, việc dùng catalog alias có những hạn chế khác với project build scripts; tránh chuyển nguyên mọi dòng `alias(libs.plugins...)` vào `pluginManagement`.

## 9. Nội dung Nexus: thiết kế endpoint plugin và dependency

### 9.1. Thiết kế gộp trong một Maven group

Phù hợp tổ chức nhỏ hoặc lab khi muốn cấu hình tối giản:

```text
maven-releases          hosted
maven-snapshots         hosted
maven-central-proxy     proxy (Maven Central)
gradle-portal-proxy     proxy (Gradle Plugin Portal Maven URL)
maven-all               group: tổng hợp các member trên
```

`settings.gradle.kts` dùng **cùng `maven-all`** cho cả `pluginManagement.repositories` và `dependencyResolutionManagement.repositories`. Cần kiểm tra rủi ro trùng tọa độ, thứ tự member, namespace nội bộ và chính sách đọc. Mỗi group Maven phải chứa repository đúng **format Maven 2**; không gộp trực tiếp npm hoặc Docker vào group Maven.

### 9.2. Tách nhóm plugin và library

Phù hợp môi trường bảo mật/kiểm toán muốn kiểm soát plugin riêng:

```text
gradle-plugins          group: gradle-internal-hosted,
                              gradle-portal-proxy, maven-central-proxy
maven-public            group: maven-releases, maven-snapshots,
                              maven-central-proxy
```

Lợi ích: phân tích log và kiểm soát plugin độc lập; có thể áp content selector, routing rule, repository membership và quyền đọc đúng theo chính sách. Chi phí: cần bảo đảm dependency của **plugin implementation** có đủ trong group plugin.

### 9.3. Thứ tự và bảo mật nguồn tải

Gradle có các quy tắc tìm kiếm/cache repository của riêng nó; Nexus group cũng có thứ tự thành viên. Nếu public và private có cùng coordinates, rủi ro **dependency confusion** có thể phát sinh. Nên:

- Dùng namespace riêng cho artifact nội bộ, ví dụ `com.acme.*`, và plugin ID do tổ chức kiểm soát.
- Kiểm soát repository membership, thứ tự và nguồn upstream; không cho CI tự thêm remote URL ngoài danh sách chấp thuận.
- Pin version khi có thể, tránh `latest.release` hoặc `1.+` cho release pipeline.
- Cân nhắc **content filters** hoặc `exclusiveContent` của Gradle để chỉ định nguồn cho nhóm tọa độ nội bộ.
- Dùng checksum/digest, dependency verification, SCA/SBOM và quy trình kiểm định; Nexus lưu/cache artifact không tự bảo đảm plugin an toàn.

Lưu ý: nếu chỉ trỏ Gradle tới **một group Nexus chung**, content filter ở phía Gradle không thể phân biệt mỗi **member bên trong Nexus group**. Muốn cô lập nguồn chính xác cho `com.acme` khỏi public, cần thiết kế endpoint/group hoặc routing/content selector tại Nexus phù hợp, và kiểm tra phép resolve bằng artifact thử nghiệm.

## 10. Phân biệt download với publish

`pluginManagement.repositories` và `dependencyResolutionManagement.repositories` đều nói về **tải nội dung**. Khi dùng `maven-publish`, Gradle đẩy artifact thông qua **`publishing.repositories`**.

Ví dụ:

```kotlin
// build.gradle.kts, cho module cần publish
plugins {
    id("java-library")
    id("maven-publish") // Core plugin Gradle
}

group = "com.acme.orders"
version = "1.7.3"

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
        }
    }
    repositories {
        maven {
            name = "nexusReleases"
            url = uri(
                "https://nexus.example.internal/repository/maven-releases/"
            )
            credentials {
                username = providers.environmentVariable("NEXUS_PUBLISH_USER").orNull
                password = providers.environmentVariable("NEXUS_PUBLISH_PASSWORD").orNull
            }
        }
    }
}
```

Những điểm cần rõ:

- `id("maven-publish")` là **core plugin**, không cần tải plugin marker công cộng.
- `publishing.repositories` trỏ tới **hosted repository có quyền upload**, không phải proxy hoặc group đọc.
- Nếu version `-SNAPSHOT`, quy trình thường cần chọn Maven hosted snapshots (có thể chọn URL theo version hoặc định nghĩa task/pipeline riêng).
- Credential publish nên tách khỏi read; CI chỉ có quyền ghi repository cần thiết.
- Đăng ký repository ở `dependencyResolutionManagement` **không có nghĩa Gradle sẽ publish vào đó**.
- Các tác vụ như `publishMavenJavaPublicationToNexusReleasesRepository` hoặc `publish` phải được chạy trong pipeline sau khi kiểm thử và phê duyệt. Tên task được Gradle sinh từ publication/repository thực tế, cần xác minh bằng `./gradlew tasks`.

Việc giữ lại version đã phát hành, quyền redeploy, cleanup và backup do chính sách Nexus hosted quyết định. Để release có thể rollback, pipeline phải ghi lại tọa độ version, checksum và kết quả kiểm định, tránh xây dựng lại trên production.

## 11. Tầng cache: Gradle local khác Nexus proxy

Gradle và Nexus đều có cache nhưng phục vụ hai nơi:

| Nơi | Nội dung | Tác động nếu stale/thiếu |
| --- | --- | --- |
| **Gradle local cache** (`GRADLE_USER_HOME/caches`) | Metadata/artifact Gradle đã resolve trên máy dev/runner | Một runner thấy artifact/plugin, runner sạch không thấy; offline phụ thuộc cache local |
| **Nexus Maven proxy cache** | Component, metadata, negative cache từ upstream | Đầu nguồn đã có artifact mới nhưng Nexus vẫn có thể trả 404/metadata cũ theo TTL |
| **Gradle Plugin Portal và Maven Central** | Nơi phát hành marker, implementation và library | Outage, auth/rate limit, TLS hoặc tải thiếu có thể ảnh hưởng cache miss |
| **Nexus Maven hosted** | Artifact do tổ chức publish | Nếu thiếu marker, implementation hoặc bị xóa, plugin nội bộ không resolve |

### 11.1. Các chế độ Gradle hay bị hiểu nhầm

- `--refresh-dependencies` yêu cầu Gradle kiểm tra lại trạng thái dependency/metadata từ các repository được cấu hình; **không đồng nghĩa xóa sạch toàn bộ Gradle cache hoặc Nexus cache**.
- `--offline` không truy cập remote repository, chỉ sử dụng nội dung sẵn có trong **Gradle local cache**. Nó không phải bài thử trực tiếp khả năng Nexus tiếp tục hoạt động khi upstream Internet mất.
- `--info` tăng chi tiết log giúp thấy repository/metadata/HTTP request; `--debug` có thể chứa nhiều dữ liệu nhạy cảm, không chia sẻ bừa bãi.
- Nexus **Invalidate Cache** tác động đến cache của repository proxy được chọn; không tự xóa cache Gradle trên runner.

### 11.2. Negative cache và marker POM

Một plugin mới publish lúc 10:05 nhưng lúc 10:00 Gradle đã yêu cầu marker chưa tồn tại qua Nexus. Nếu proxy có negative-cache TTL, request sau có thể tiếp tục thấy `404` dù upstream đã xuất bản. Trước khi invalidate cache, xác nhận:

1. Marker đúng tọa độ có thật trong Nexus hosted hoặc Plugin Portal.
2. Implementation POM/JAR và mọi dependency liên quan có thể lấy qua group plugin.
3. Group plugin có proxy/hosted phù hợp, trạng thái online và không bị auth/TLS/Firewall chặn.
4. Nexus negative cache và metadata TTL có thực sự là nguyên nhân không.
5. Cache Gradle trên runner có đang dùng metadata cũ không.

Không xóa thư mục database/blob của Nexus hoặc xóa toàn bộ Gradle user home trong CI fleet chỉ để sửa một plugin.

## 12. Chẩn đoán lỗi theo vị trí xảy ra

### 12.1. Thông điệp phổ biến

| Triệu chứng | Khả năng liên quan | Kiểm tra ưu tiên |
| --- | --- | --- |
| `Plugin [id: ..., version: ...] was not found` | Plugin marker không tồn tại, plugin repos sai, version sai, group thiếu member | `pluginManagement.repositories`, marker coordinates, Nexus group và log |
| `Could not resolve plugin artifact ...` | Marker/implementation hoặc dependency plugin không lấy được | Tọa độ artifact trong lỗi, upstream proxy, quyền và TLS |
| `Could not resolve all files for configuration ':app:runtimeClasspath'` | Project dependency | `dependencyResolutionManagement.repositories`, version, policy, local/Nexus cache |
| `Build was configured to prefer settings repositories over project repositories ...` | `repositoriesMode` ngăn plugin/project thêm repo | Tìm nơi thêm repo; đưa nguồn cần thiết vào settings theo chính sách |
| `Could not GET ... 401 Unauthorized` | Client thiếu credential đọc Nexus | Username/password token, quyền đọc, URL endpoint |
| `403 Forbidden` | Có auth nhưng thiếu privilege hoặc policy/quarantine chặn | Nexus role, content selector, security policy nếu có |
| `404 Not Found` khi tải plugin marker | Group không chứa marker; upstream chưa publish, negative cache, sai ID | Đường dẫn marker Maven và cache TTL |
| `PKIX path building failed` | Gradle JVM chưa tin CA của Nexus, hoặc Nexus chưa tin upstream | Kiểm tra certificate chain đúng chiều kết nối |
| `Could not find group:artifact:version` chỉ trên CI | Config/cache khác laptop; project có repo khác | So sánh settings, Gradle wrapper, env và Nexus access logs |
| `Received status code 502/503` | Nexus/reverse proxy hoặc upstream unavailable | Proxy, DNS, TLS, log và tình trạng blob/database |
| Publish báo `403` trong khi dependency tải được | Credential publish/hosted privilege | `publishing.repositories`, quyền upload, version/redeploy policy |
| Plugin core `java-library` chạy nhưng plugin `com.acme.quality` lỗi | Core plugin không cần external repo | Marker/implementation, không suy ra Gradle plugin source đã đúng |

### 12.2. Quy trình khoanh vùng

1. **Chụp thông tin build:** `./gradlew --version`, settings/build script, commit, runner image, Java version và phần lỗi có tọa độ.
2. **Phân loại lỗi:** plugin, project dependency, legacy buildscript, publishing, TLS hay Nexus service.
3. **Xem URL repository có hiệu lực:** `pluginManagement`/`dependencyResolutionManagement`/buildscript/publishing. Kiểm tra config nào thật sự được áp dụng.
4. **Thử từ runner có cache độc lập:** tránh laptop chạy được chỉ vì artifact đã có trong local cache.
5. **Đọc Nexus log/access:** request đã đến group nào, status 401/403/404/5xx, upstream proxy có sẵn không?
6. **Kiểm tra marker và implementation:** Với plugin ID/version, tìm marker POM, implementation và transitive dependencies.
7. **Kiểm tra policy:** `repositoriesMode`, group members, routing, snapshot/release, auth, TLS, content filter và kiểm định bảo mật.
8. **Sửa đúng tầng rồi xác minh:** Giảm thay đổi và chạy lại build; ghi lại kết quả trên cùng runner/profile.

### 12.3. Lệnh thực hành chỉ đọc/diagnostic

```bash
# Linux/macOS; trên Windows dùng gradlew.bat.
./gradlew --version

# Chạy task nhẹ để kiểm tra configuration và plugin resolution.
./gradlew help --info --stacktrace

# Chỉ dependency graph của configuration có thật trong project Java.
./gradlew :app:dependencies --configuration runtimeClasspath

# Truy nguyên phiên bản của một dependency.
./gradlew :app:dependencyInsight \
  --dependency jackson-databind \
  --configuration runtimeClasspath

# Kiểm tra lại metadata/artifact từ repository được cấu hình.
./gradlew help --refresh-dependencies --info
```

`dependencyInsight` là công cụ cho **project dependency configurations**, không phải cách tra đầy đủ marker resolution của Plugins DSL. Với plugin, xem lỗi marker/implementation trong log, cấu hình plugin repositories và request Nexus.

**Bảo vệ secret:** các dòng `--info`/`--debug`, build scan, CI logs hoặc output HTTP có thể bộc lộ URL nội bộ và metadata nhạy cảm. Trước khi chia sẻ, loại bỏ thông tin đăng nhập, token, thông tin dự án nội bộ. Không đưa mật khẩu trực tiếp vào `settings.gradle` hoặc `gradle.properties` có commit.

## 13. Bài thực hành: cấu hình hai nhóm Nexus và quan sát sự khác biệt

### Điều kiện

- Nexus Repository 3 ở môi trường lab, có quyền tạo Maven proxy/group/hosted.
- Gradle Wrapper trong project demo và runner có Java tương thích với Gradle/plugin được chọn.
- Nexus có outbound tới Maven Central và Gradle Plugin Portal; máy client truy cập Nexus bằng HTTPS.
- Có thể xem request/access log hoặc ít nhất log Gradle tương ứng.
- Các URL `nexus.example.internal` chỉ là placeholder. Không chạy lab gây invalidate chung trong production.

### Phần A — Chuẩn bị repository

Tạo hoặc xác minh:

1. `maven-central-proxy` → remote `https://repo.maven.apache.org/maven2/`.
2. `gradle-portal-proxy` → remote `https://plugins.gradle.org/m2/`; đảm bảo network tới hostname redirect cần thiết.
3. `gradle-internal-hosted` → chứa plugin marker/implementation nội bộ nếu có.
4. `gradle-plugins` group → các member cần cho marker/implementation/transitive dependencies.
5. `maven-public` group → Maven hosted nội bộ và Maven Central proxy.

Ghi chú thứ tự thành viên, quyền read, quota/cache và phiên bản snapshot/release. Test với plugin/dep có thật; nếu có Repository Firewall hoặc policy chặn, kiểm tra trạng thái theo sản phẩm/edition.

### Phần B — Cấu hình Gradle hai luồng

Tạo `settings.gradle.kts` theo phần 5.1; nếu không có plugin nội bộ, dùng plugin công cộng hợp lệ đã biết marker của version bạn chọn. Trong `build.gradle.kts` khai báo:

```kotlin
plugins {
    id("java-library")
    id("com.diffplug.spotless") version "6.25.0"
}

dependencies {
    implementation("org.apache.commons:commons-lang3:3.14.0")
}
```

Spotless là ví dụ plugin bên ngoài; version phải được lab xác minh là còn tương thích Gradle/JDK và có thể lấy qua Nexus. Chỉ dùng test mà không bắt buộc thực thi task đặc thù của plugin khi đang kiểm tra resolve.

### Phần C — Cố ý cấu hình thiếu một block

1. Giữ `dependencyResolutionManagement` trỏ `maven-public` nhưng bỏ `pluginManagement.repositories`.
2. Chạy với local Gradle user home riêng và `--info`; ghi nhận plugin tìm ở đâu. Nếu runner được phép Internet, build có thể vẫn thành công do default Portal, nhưng **request có thể đi thẳng ra Internet**.
3. Khôi phục `pluginManagement.repositories` trỏ `gradle-plugins`, chạy lại với cache riêng và kiểm tra plugin request qua Nexus.
4. Tạo một project dependency ở Maven Central; đảm bảo dependency đi qua `maven-public` chứ không bị ảnh hưởng bởi thay đổi `pluginManagement`.

Để tách cache trên Linux/macOS, dùng biến môi trường `GRADLE_USER_HOME` trỏ đến thư mục test có quyền ghi; không cần xóa cache người dùng thật. Ví dụ:

```bash
GRADLE_USER_HOME=/tmp/gradle-nexus-lab ./gradlew help --info
```

Một lần chạy `help` có thể giải quyết plugins, nhưng chưa chắc resolve toàn bộ `implementation`. Muốn kiểm tra project dependencies, chạy task phù hợp như `:app:compileJava` hoặc `:app:dependencies --configuration runtimeClasspath`.

### Phần D — Kiểm thử repositoriesMode

Đặt `FAIL_ON_PROJECT_REPOS` trong settings. Sau đó thử thêm `repositories { mavenCentral() }` vào `build.gradle.kts` của project lab. Build cần thất bại ở configuration. Xóa block repo sai, chỉ giữ Nexus trong settings và chạy lại. Ghi rõ:

- `PREFER_PROJECT` khiến project có thể dùng repository riêng.
- `PREFER_SETTINGS` bỏ qua project repo và cảnh báo.
- `FAIL_ON_PROJECT_REPOS` từ chối project repo mới.

### Phần E — Kiểm tra plugin marker nội bộ

Nếu lab có plugin `com.acme.quality:1.2.0`:

- Tìm marker `com.acme.quality:com.acme.quality.gradle.plugin:1.2.0` trong hosted/group.
- Tìm implementation được marker tham chiếu.
- Thử thiếu marker để quan sát lỗi `Plugin ... was not found`; có thể tạo một bản demo cô lập, **không xóa marker khỏi repository đang phục vụ team khác**.
- Thêm `resolutionStrategy.eachPlugin.useModule` trên project thử nghiệm nếu cần đánh giá trường hợp không publish marker.
- Ghi lại điểm khác biệt giữa lỗi marker và lỗi dependency ứng dụng.

### Phiếu kết quả

| Trường hợp | Nguồn plugin thực tế | Nguồn dependency thực tế | Kết quả | Bài học |
| --- | --- | --- | --- | --- |
| Chỉ có `dependencyResolutionManagement` | Ghi từ Gradle/Nexus log | Ghi từ log | ... | Plugin có luồng riêng |
| Đủ cả hai block tới Nexus | `gradle-plugins` | `maven-public` | ... | Hai endpoint đều được kiểm soát |
| `PREFER_PROJECT` + project `mavenCentral()` | `gradle-plugins` | Có thể dùng repo project | ... | Chế độ mặc định cho phép override |
| `FAIL_ON_PROJECT_REPOS` + project `mavenCentral()` | ... | Dừng tại config | ... | Chính sách phát hiện repo ngoài |
| Plugin thiếu marker trong lab | Plugin group nhưng không có marker | Có thể vẫn bình thường | ... | Marker khác implementation |
| Chỉ dùng `--offline` với cache sạch | Không truy cập Nexus | Không truy cập Nexus | ... | Offline kiểm tra local cache |

## 14. Các tình huống CI/CD thường gặp

### 14.1. Dependency chạy tốt, plugin lỗi `Plugin ... was not found`

**Bối cảnh:** Jenkins dùng Nexus `maven-public` trong `dependencyResolutionManagement`. Pipeline thử áp `com.acme.quality` nhưng báo không tìm thấy marker. Developer chạy được ở máy cá nhân.

**Phân tích:** developer có thể đã cache plugin hoặc còn truy cập Gradle Plugin Portal. Trên CI, `pluginManagement` chưa được cấu hình hoặc trỏ tới group chỉ chứa Maven Central/hosted không có marker. Cần kiểm tra marker, implementation, plugin group và token read; không chỉnh `implementation("...")` để sửa luồng plugin.

### 14.2. Plugin resolve được, Jackson vẫn tải trực tiếp Maven Central

**Bối cảnh:** settings khai báo `pluginManagement` trỏ tới Nexus, còn project `build.gradle.kts` có `repositories { mavenCentral() }`. Build thành công nhưng traffic không đi qua Nexus.

**Phân tích:** plugin management chỉ điều khiển plugin repositories. Cần thêm `dependencyResolutionManagement.repositories` và chọn `repositoriesMode` theo chính sách. Với `FAIL_ON_PROJECT_REPOS`, Gradle sẽ phát hiện project tự thêm Maven Central.

### 14.3. Nexus group có JAR plugin nhưng vẫn báo thiếu marker

**Bối cảnh:** team upload `com.acme.build:quality-gradle-plugin:1.2.0` vào hosted. `plugins { id("com.acme.quality") version "1.2.0" }` không tìm được.

**Phân tích:** plugin DSL thường cần **plugin marker**. Publish marker bằng plugin publishing đúng cấu hình hoặc dùng `resolutionStrategy.eachPlugin.useModule`. Cũng kiểm tra JAR có plugin descriptor hợp lệ và những dependency implementation có thể tải qua plugin group.

### 14.4. `FAIL_ON_PROJECT_REPOS` khiến plugin bên thứ ba phá build

**Bối cảnh:** Đội bảo mật bật strict mode. Một plugin phân tích mã nguồn tự thêm Maven repository vào project, khiến build lỗi dù Nexus đã hoạt động.

**Phân tích:** đây là hành vi phát hiện repository ngoài theo thiết kế. Tìm plugin đang thêm repo, cấu hình plugin để không tự thêm, chuyển nguồn cần thiết vào settings hoặc cân nhắc giải pháp thay thế. Không làm yếu kiểm soát của toàn tổ chức chỉ vì một plugin không tương thích.

### 14.5. Publish không được dù download qua Nexus thành công

**Bối cảnh:** Gradle đã resolve plugin và dependency qua Nexus group, nhưng `./gradlew publish` trả `401` tại hosted repository.

**Phân tích:** luồng upload dùng `publishing.repositories` và credential publish riêng, có thể thiếu quyền hoặc bị chính sách version/redeploy chặn. Kiểm tra hosted URL, role và repository policy. Thay `pluginManagement.repositories` không giải quyết lỗi upload.

### 14.6. Gradle cache khiến kiểm thử sai

**Bối cảnh:** Trên laptop đã download plugin, build `--offline` thành công; nhóm kết luận Nexus proxy sẽ hoạt động khi mất Internet.

**Phân tích:** `--offline` chỉ dùng cache của Gradle local. Cần thử bằng runner mới kết nối Nexus trong điều kiện upstream mất mạng được kiểm soát, với plugin/dependency **đã cache ở Nexus** và một artifact chưa cache; xác minh hành vi Nexus proxy riêng.

## 15. Checklist trước khi đưa Gradle vào pipeline dùng Nexus

- [ ] Tổ chức đã phân biệt **plugin repository**, **project dependency repository**, **legacy buildscript repository** và **publishing repository**.
- [ ] `pluginManagement` là block đầu tiên trong `settings.gradle(.kts)`, có URL Nexus group chứa plugin marker và implementation.
- [ ] Nexus Maven proxy trỏ đúng `https://plugins.gradle.org/m2/`, đáp ứng redirect/network và có Maven Central proxy nếu plugin cần.
- [ ] `dependencyResolutionManagement` trỏ Nexus Maven group chứa thư viện ứng dụng và nội bộ.
- [ ] `repositoriesMode` được chọn rõ ràng; chính sách production ưu tiên kiểm tra tính tương thích với `FAIL_ON_PROJECT_REPOS`.
- [ ] Không còn project repository công cộng ngoài chính sách; legacy `buildscript` và included builds đã được kiểm kê riêng.
- [ ] Plugin alias từ version catalog vẫn resolve theo `pluginManagement.repositories`.
- [ ] Plugin nội bộ có marker POM và implementation hợp lệ hoặc một resolution rule có chủ đích.
- [ ] Build/publishing plugin core được hiểu đúng; `publishing.repositories` trỏ hosted với quyền upload tối thiểu.
- [ ] Read credentials và publish credentials tách biệt, lấy từ secret manager, không hardcode vào Git.
- [ ] TLS, role/privilege, remote proxy và group member order được xác minh từ runner CI.
- [ ] Đã pin plugin/dependency versions cần thiết, có review nguồn, dependency verification/SCA khi áp dụng.
- [ ] Đã thử với local Gradle cache cô lập, có log Nexus xác nhận request không đi trực tiếp ra Internet trái chính sách.
- [ ] Có quy trình kiểm tra plugin marker, negative cache, Gradle cache, Nexus cache và upstream khi xảy ra 404.
- [ ] Đã định nghĩa retention/backup cho artifact hosted và kiểm tra khả năng tải lại bản build phát hành để rollback.

## 16. Tài liệu tham khảo

Đối chiếu với **phiên bản Gradle và Nexus đang sử dụng**, vì cách xử lý repository, tên API và chính sách bảo mật có thể thay đổi theo phiên bản:

1. [Gradle — Working with Plugins](https://docs.gradle.org/current/userguide/plugins_intermediate.html): `pluginManagement`, plugin marker, plugin version, resolution strategy và custom repositories.
2. [Gradle — Centralizing Repository Declarations](https://docs.gradle.org/current/userguide/centralizing_repositories.html): `dependencyResolutionManagement`, `repositoriesMode` và hiệu lực của repository từ settings/project.
3. [Gradle — Securing Repositories](https://docs.gradle.org/current/userguide/securing_repositories.html): chính sách strict mode, repository filters và `exclusiveContent`.
4. [Gradle — Declaring Repositories](https://docs.gradle.org/current/userguide/declaring_repositories_basics.html): phân tách plugin resolution và project dependency repositories.
5. [Gradle Plugin Portal — Mirroring the Plugin Portal](https://plugins.gradle.org/docs/mirroring): endpoint `https://plugins.gradle.org/m2/`, redirect và nguồn Maven Central cho plugin dependencies.
6. [Gradle — Version Catalogs](https://docs.gradle.org/current/userguide/version_catalogs.html): quản lý alias/version thư viện và plugin.
7. [Gradle — Maven Publish Plugin](https://docs.gradle.org/current/userguide/publishing_maven.html): `publishing.repositories` và Maven publications.
8. [Sonatype — Maven Repositories](https://help.sonatype.com/en/maven-repositories.html): tạo Nexus Maven hosted, proxy, group và kết nối Maven-compatible build clients.

## 17. Ghi nhớ

**`pluginManagement`** trả lời: *Plugin được tìm ở đâu, yêu cầu plugin ID/version được xử lý như thế nào?*

**`dependencyResolutionManagement`** trả lời: *Project dependency được tải từ đâu, và project có được tự khai báo repository riêng không?*

Cả hai có thể cùng trỏ đến Nexus Maven group nhưng **không thay thế nhau**. Khi Nexus phục vụ CI/CD, phải kiểm soát cả plugin marker/implementation, thư viện ứng dụng, đường publish hosted và các cơ chế cache. Nếu biết chính xác bước nào đang resolve artifact nào, bạn sẽ sửa lỗi đúng cấu hình và xây dựng pipeline có khả năng tái lập, kiểm toán và rollback tốt hơn.
