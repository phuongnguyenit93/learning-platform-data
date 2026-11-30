# Khai báo repository Maven của Nexus để phân giải thư viện bằng Gradle

## 1. Tình huống: Gradle lấy thư viện từ đâu?

Giả sử nhóm phát triển một dịch vụ Java bằng **Gradle**. Dịch vụ cần thư viện nội bộ `com.example.platform:billing-client:1.4.0` và thư viện công khai `org.apache.commons:commons-lang3:3.14.0`. Nếu mỗi dự án tự trỏ tới một địa chỉ khác nhau, các build có thể không nhất quán: máy lập trình viên tải từ Maven Central, CI tải từ một kho khác, còn dịch vụ mới không truy cập được package nội bộ.

**Sonatype Nexus Repository** có thể làm đầu mối để Gradle phân giải (resolve) dependency theo giao thức Maven. Thay vì đặt nhiều repository URL rải rác trong các dự án, nhóm công bố một **Maven group repository** chứa hosted nội bộ và proxy của upstream. Gradle sử dụng URL của group để tìm **POM, Gradle Module Metadata nếu được phát hành, JAR và các asset liên quan**.

Bài nằm trong chương **Gradle** thuộc module quản lý artifact với Nexus Repository. Trọng tâm là **khai báo đúng repository Maven của Nexus để Gradle tải thư viện**; những kiến thức về publish, quyền, cache và CI/CD được đưa vào khi chúng giải thích việc phân giải hoặc giúp kiểm tra kết quả.

Sau khi hoàn thành, người học có thể:

1. Phân biệt URL Nexus Maven **group**, **hosted** và **proxy**, đồng thời chọn endpoint phù hợp để resolve.
2. Khai báo `repositories { maven { ... } }` bằng **Groovy DSL** và **Kotlin DSL**.
3. Cấu hình repository tập trung trong `settings.gradle` hoặc `settings.gradle.kts` cho dự án nhiều module.
4. Cấp credentials an toàn khi repository không cho phép đọc ẩn danh.
5. Hiểu sự khác biệt giữa dependency resolution thông thường, plugin resolution và publishing.
6. Kiểm tra dependency graph, lỗi mạng/xác thực và tác động cache ở Gradle cũng như Nexus.

> Các hostname và repository name ở đây chỉ là ví dụ. Cần thay bằng endpoint thực tế của Nexus, kiểm tra định dạng repository, group members, quyền và cấu hình TLS trên hệ thống đang dùng. Ví dụ Gradle DSL theo cách sử dụng phổ biến của Gradle hiện đại; khả năng áp dụng cụ thể cần đối chiếu với phiên bản Gradle Wrapper của dự án.

## 2. Bản đồ đường đi của dependency

### 2.1. Ba loại repository Nexus

Một mô hình Maven thường có:

| Repository Nexus | Type | Vai trò | Có nên dùng làm URL Gradle resolve? |
| --- | --- | --- | --- |
| `maven-releases` | **hosted** | Lưu release Maven do tổ chức phát hành | Có thể, nhưng thường đi qua group |
| `maven-snapshots` | **hosted** | Lưu snapshot nội bộ | Có thể nếu dự án được phép dùng snapshot |
| `maven-central` | **proxy** | Lấy/cache dependency từ Maven Central | Có thể, nhưng thường đi qua group |
| `maven-public` | **group** | Tổng hợp các repository Maven cần cho người dùng | **Khuyến nghị làm endpoint đọc thống nhất** |

Repository **group** kết hợp các repository cùng định dạng. Nó là điểm đọc; Gradle không publish artifact nội bộ vào group. Pipeline phát hành artifact mới phải dùng đúng **hosted** repository thông qua cơ chế publishing phù hợp.

~~~mermaid
flowchart LR
  G["Gradle build: resolve dependencies"] -->|"HTTPS"| GP["maven-public (group)"]
  GP --> R["maven-releases (hosted)"]
  GP --> S["maven-snapshots (hosted)"]
  GP --> P["maven-central (proxy)"]
  P --> MC["Maven Central upstream"]
  CI["CI producer"] -->|"Publish release"| R
  CI -->|"Publish snapshot"| S
~~~

Nếu sản phẩm production không được phép dùng snapshot, group phục vụ production có thể **không chứa** `maven-snapshots`. Việc nhóm phát triển có dùng chung một group hay được tách group theo mức tin cậy phụ thuộc yêu cầu bảo mật và quản trị của tổ chức.

### 2.2. URL mà Gradle cần khai báo

Trong một triển khai Nexus Repository 3 điển hình, Maven repository dùng đường dẫn:

~~~text
https://nexus.example.internal/repository/<repository-name>/
~~~

Ví dụ:

~~~text
Gradle resolve:
https://nexus.example.internal/repository/maven-public/

CI publish release:
https://nexus.example.internal/repository/maven-releases/

CI publish snapshot:
https://nexus.example.internal/repository/maven-snapshots/
~~~

Trong URL này, `maven-public` là **tên repository thực tế** đã cấu hình trên Nexus; không phải một từ khóa đặc biệt của Gradle. Bản Nexus sau reverse proxy thường công bố HTTPS cổng 443, dù ứng dụng Nexus có thể lắng nghe tại cổng nội bộ khác.

### 2.3. Maven coordinates khác repository URL

Tọa độ một thư viện:

~~~text
group    = com.example.platform
name     = billing-client
version  = 1.4.0
~~~

Gradle dùng thông tin trên để tìm metadata và file theo layout Maven. Ví dụ đường dẫn POM dự kiến:

~~~text
/repository/maven-public/com/example/platform/billing-client/1.4.0/billing-client-1.4.0.pom
~~~

Tên repository `maven-public` không được thêm vào group hoặc artifact ID. Một thư viện có thể chuyển từ hosted này sang hosted khác trong Nexus mà vẫn giữ nguyên Maven coordinates, miễn endpoint group và nội dung được bảo toàn đúng theo kế hoạch chuyển đổi.

## 3. Cách đơn giản nhất: khai báo trong build.gradle (Groovy DSL)

Với một dự án Java nhỏ dùng Groovy DSL, mở `build.gradle` và khai báo plugin Java, dependency và repository:

~~~groovy
plugins {
    id 'java'
}

repositories {
    maven {
        name = 'nexusMavenPublic'
        url = uri('https://nexus.example.internal/repository/maven-public/')
    }
}

dependencies {
    implementation 'org.apache.commons:commons-lang3:3.14.0'
    implementation 'com.example.platform:billing-client:1.4.0'
}
~~~

Giải thích:

- `plugins { id 'java' }` dùng **Java plugin có sẵn** của Gradle, cung cấp các dependency configuration như `implementation`, `compileClasspath`, `runtimeClasspath`. Ví dụ chưa cần resolve một plugin bên ngoài.
- `repositories` cho Gradle biết **tìm dependency ở đâu**. Khối này không dùng để định nghĩa nơi upload artifact do dự án tạo ra.
- `maven` chọn repository theo layout/giao thức Maven.
- `url = uri(...)` là URL của **group** trên Nexus.
- `name` giúp đọc thông báo/log dễ hơn; không cần khớp tên Nexus repository.
- `implementation` khai báo dependency theo dạng `group:name:version`.

Khi chạy các task cần resolve dependency, Gradle sẽ truy vấn repository đã khai báo (trừ khi có cache hợp lệ đáp ứng yêu cầu). Ví dụ:

~~~bash
./gradlew dependencies --configuration runtimeClasspath
~~~

Trên Windows, dùng `gradlew.bat dependencies --configuration runtimeClasspath` trong thư mục dự án. Cả hai giả định dự án có **Gradle Wrapper**. Nếu dự án chưa có Java plugin hoặc configuration này, phải dùng tên configuration thực tế.

**Điểm cốt lõi:** một khối `repositories` chứa đúng URL Nexus đủ để khai báo **nguồn phân giải thư viện**, nếu group chứa các dependency cần thiết và endpoint cho phép tài khoản đọc.

## 4. Cấu hình tương đương với Kotlin DSL

Nếu dự án dùng `build.gradle.kts`, cú pháp khác đôi chút:

~~~kotlin
plugins {
    java
}

repositories {
    maven {
        name = "nexusMavenPublic"
        url = uri("https://nexus.example.internal/repository/maven-public/")
    }
}

dependencies {
    implementation("org.apache.commons:commons-lang3:3.14.0")
    implementation("com.example.platform:billing-client:1.4.0")
}
~~~

Hai DSL thực hiện cùng nhiệm vụ; không nên chép nguyên cú pháp Groovy vào file Kotlin hoặc ngược lại. Một số lỗi điển hình:

| Sai sót | Ví dụ | Hậu quả |
| --- | --- | --- |
| Đặt cú pháp Groovy trong Kotlin DSL | `implementation 'g:a:v'` | Lỗi biên dịch script |
| Thiếu `uri(...)` tại nơi cần URI | Gán string không phù hợp API | Lỗi cấu hình tùy API/phiên bản |
| Chỉ khai báo `dependencies`, không có repository | `implementation(...)` nhưng không có nơi tải | Resolution thất bại, trừ khi có cấu hình từ nơi khác |
| Trỏ nhầm URL vào group npm/Docker | `/repository/npm-group/` | Không phù hợp Maven dependency layout |
| Trỏ tới `maven-releases` nhưng muốn dùng Maven Central | Hosted nội bộ không chứa gói ngoài | Không tìm được dependency công khai |

Một cách kiểm chứng không cần đoán là nhìn **URL truy cập thực tế trong log Gradle/Nexus** và thấy dependency được resolve đúng version.

## 5. Cấu hình tập trung bằng settings.gradle cho dự án nhiều module

Trong dự án nhiều module, để mỗi `build.gradle` có một danh sách repository khác nhau sẽ khó kiểm soát. Gradle cung cấp **dependencyResolutionManagement** trong settings để áp dụng tập trung cho project dependencies.

### 5.1. Groovy DSL: settings.gradle

~~~groovy
import org.gradle.api.initialization.resolve.RepositoriesMode

dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)

    repositories {
        maven {
            name = 'nexusMavenPublic'
            url = uri('https://nexus.example.internal/repository/maven-public/')
        }
    }
}

rootProject.name = 'billing-service'
include 'app'
include 'shared'
~~~

Khi dùng `RepositoriesMode.FAIL_ON_PROJECT_REPOS`, Gradle báo lỗi nếu project hoặc plugin cố thêm repository vào danh sách project repositories. Do đó, **không để thêm `repositories { ... }` trong các `build.gradle` của module** trừ khi chính sách được thay đổi.

Tùy yêu cầu, có thể dùng chế độ khác như `PREFER_SETTINGS` để ưu tiên repository trong settings. Khi mục tiêu là ngăn dự án tự ý gọi registry ngoài, `FAIL_ON_PROJECT_REPOS` giúp phát hiện các khai báo trái quy tắc sớm; nhưng phải kiểm tra plugin và build logic được sử dụng.

### 5.2. Kotlin DSL: settings.gradle.kts

~~~kotlin
import org.gradle.api.initialization.resolve.RepositoriesMode

dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)

    repositories {
        maven {
            name = "nexusMavenPublic"
            url = uri("https://nexus.example.internal/repository/maven-public/")
        }
    }
}

rootProject.name = "billing-service"
include("app", "shared")
~~~

Tùy dự án, `include("app", "shared")` phải khớp các module thật. Nếu dự án chỉ có một project, có thể bỏ `include`.

**Lợi ích vận hành:** chỉ một tệp settings xác định địa chỉ Nexus cho các module, giúp giảm khác biệt giữa máy developer và CI. Khi thay URL, việc review và rollout cũng dễ hơn.

### 5.3. Cần phân biệt với pluginManagement và buildscript

Gradle có những đường resolution khác nhau:

| Thành phần | Khai báo ở đâu | Giải quyết điều gì? |
| --- | --- | --- |
| **Project dependencies** | `repositories` của project hoặc `dependencyResolutionManagement.repositories` trong settings | Thư viện Java/Kotlin, dependency ứng dụng |
| **Plugin DSL** | `pluginManagement.repositories` trong settings | Plugin được khai báo bằng `plugins { id(...) version ... }` |
| **Legacy buildscript classpath** | `buildscript { repositories { ... }; dependencies { ... } }` | Thư viện/plugin dùng trực tiếp trong buildscript legacy |
| **Publishing** | `publishing.repositories` cùng plugin `maven-publish` | Endpoint gửi artifact **lên** hosted |

Vì vậy, chỉ cấu hình `dependencyResolutionManagement` **không tự buộc mọi Gradle plugin** phải đi qua Nexus. Nếu tổ chức yêu cầu mọi artifact/marker đều qua Nexus, cần thiết kế thêm plugin repository và kiểm tra riêng.

## 6. Plugin resolution: khi nào cần thêm một endpoint?

Với plugin lõi như `java`, Gradle đã có sẵn. Nhưng plugin bên ngoài, chẳng hạn một plugin phát hành trên Gradle Plugin Portal, có thể cần Gradle tìm **plugin marker artifacts** và các phụ thuộc của plugin.

Ví dụ trong `settings.gradle.kts`:

~~~kotlin
pluginManagement {
    repositories {
        maven {
            name = "nexusGradlePlugins"
            url = uri("https://nexus.example.internal/repository/gradle-plugins/")
        }
    }
}

dependencyResolutionManagement {
    repositories {
        maven {
            url = uri("https://nexus.example.internal/repository/maven-public/")
        }
    }
}
~~~

`gradle-plugins` ở đây là **một Maven repository hoặc group do người quản trị Nexus chuẩn bị** và đã kiểm thử khả năng phục vụ plugin marker cùng artifact liên quan; không phải repository được tạo sẵn trong mọi Nexus. Gradle Plugin Portal và một số dependency của plugin có thể yêu cầu thêm upstream phù hợp.

Nếu tổ chức cho phép truy cập Plugin Portal trực tiếp, có thể cấu hình `gradlePluginPortal()` trong `pluginManagement.repositories`; điều đó tạo thêm một đường tải ngoài Nexus. Khi mạng bắt buộc qua Nexus, cần cấu hình upstream/proxy phù hợp trong Nexus, thử bằng plugin cụ thể và không để fallback ngoài gây sai lệch chính sách.

**Ví dụ cần tránh:** cho rằng khai báo `maven-public` trong `build.gradle` sẽ giải quyết mọi plugin của `plugins { ... }`. Các giai đoạn resolution khác nhau và có thể xảy ra lỗi plugin trước khi project dependency được giải quyết.

## 7. Xác thực Nexus private repository

### 7.1. Mô hình quyền đọc

Nexus có thể cho phép anonymous read hoặc yêu cầu tài khoản/nhóm được cấp quyền. Nếu repository private, Gradle phải gửi credentials thích hợp qua HTTPS.

Trong **Kotlin DSL**, có thể đọc từ biến môi trường được CI cấp:

~~~kotlin
repositories {
    maven {
        url = uri("https://nexus.example.internal/repository/maven-public/")

        credentials {
            username = providers.environmentVariable("NEXUS_READ_USER").orNull
            password = providers.environmentVariable("NEXUS_READ_PASSWORD").orNull
        }
    }
}
~~~

Trong **Groovy DSL**:

~~~groovy
repositories {
    maven {
        url = uri('https://nexus.example.internal/repository/maven-public/')

        credentials {
            username = providers.environmentVariable('NEXUS_READ_USER').orNull
            password = providers.environmentVariable('NEXUS_READ_PASSWORD').orNull
        }
    }
}
~~~

Các ví dụ dùng `providers.environmentVariable` và `orNull`, phù hợp cơ chế Provider API của Gradle hiện đại. Khi thiếu biến, giá trị có thể là null và request tới repository có xác thực sẽ thất bại hoặc cần xử lý cấu hình; với pipeline bắt buộc dùng Nexus private, nên kiểm tra biến sớm và báo lỗi rõ ràng.

**Không commit giá trị thật** của `NEXUS_READ_PASSWORD` trong `build.gradle[.kts]`, settings, `gradle.properties` nằm trong repository hoặc script CI. Secrets nên đến từ secret manager của CI hoặc môi trường developer được bảo vệ. Tránh `println` credentials và tránh đưa log Gradle `--debug` chưa lọc vào nơi công khai.

### 7.2. Khi nào cần cơ chế xác thực khác?

Ví dụ trên sử dụng cấu hình username/password phổ biến. Nexus có thể hỗ trợ cơ chế token/realm khác tùy phiên bản và chính sách bảo mật. Trong những trường hợp đó, phải cấu hình theo cách Gradle HTTP transport và Nexus hỗ trợ, rồi xác minh từ client thật.

Với môi trường yêu cầu xác thực HTTP Basic từ yêu cầu đầu tiên, Gradle còn có thể cấu hình authentication scheme phù hợp. Không mặc định thay đổi cơ chế auth chỉ vì gặp 401; trước tiên kiểm tra URL, role, credential, chứng chỉ và phản hồi từ server.

### 7.3. Phân biệt quyền đọc và quyền publish

Tài khoản Gradle consumer chỉ cần **đọc artifact** qua group/hosted thích hợp. Không sử dụng tài khoản admin hoặc CI publisher để xử lý download thông thường.

Khi cần phát hành từ Gradle, plugin `maven-publish` khai báo repository trong `publishing { repositories { ... } }` và ghi vào **hosted** như `maven-releases` hoặc `maven-snapshots`. Đó là một công việc riêng với cấu hình read-only repository trong bài này.

## 8. Thiết kế thứ tự repository và ranh giới tin cậy

### 8.1. Tránh phụ thuộc đường tải không thống nhất

Một cấu hình có thể chạy trên laptop nhưng thất bại trong CI:

~~~groovy
repositories {
    mavenLocal()
    mavenCentral()
    maven {
        url = uri('https://nexus.example.internal/repository/maven-public/')
    }
}
~~~

Những vấn đề có thể phát sinh:

- `mavenLocal()` lấy package từng publish vào cache Maven cục bộ, khiến build một máy khác không tái hiện được.
- `mavenCentral()` cho phép tải trực tiếp từ upstream, có thể bỏ qua kiểm soát/cache tập trung của Nexus.
- Nhiều nguồn chứa cùng tọa độ có thể gây khác biệt metadata/artifact hoặc tình huống dependency confusion.
- Repository order và quy tắc chọn nguồn của Gradle ảnh hưởng nơi Gradle tìm module; không nên kỳ vọng đơn giản “nếu tải asset thất bại thì luôn tự chuyển sang repository tiếp theo”.

Đối với một tổ chức đã chuẩn hóa Nexus group, thường nên cấu hình **một endpoint group chính** và kiểm tra các nguồn cần thiết đã nằm trong group. Nếu có nhu cầu tải từ repository đặc thù, thêm nguồn có chủ đích và giới hạn nội dung được phép lấy, thay vì mở rộng tùy tiện.

### 8.2. Lọc nguồn theo nhóm package

Gradle có khả năng dùng **content filters** để xác định repository nào được phục vụ nhóm package nào. Đây là tính năng nâng cao khi phải dùng nhiều repository, không cần thiết cho kịch bản chỉ có một Nexus group.

Ví dụ Groovy DSL: chỉ nhận các module thuộc group nội bộ từ một hosted riêng:

~~~groovy
repositories {
    maven {
        url = uri('https://nexus.example.internal/repository/maven-releases/')
        content {
            includeGroup 'com.example.platform'
        }
    }
    maven {
        url = uri('https://nexus.example.internal/repository/maven-public/')
        content {
            excludeGroup 'com.example.platform'
        }
    }
}
~~~

Đây là **ví dụ phân tách nguồn có chủ đích**, không phải cấu hình khuyến nghị mặc định. Nó chỉ phù hợp nếu repository hosted đầu tiên thật sự chứa **tất cả** module nội bộ thuộc `com.example.platform` mà build cần. Nếu snapshot nằm ở hosted khác hoặc group chung chứa nội bộ, bộ lọc có thể khiến Gradle báo không tìm thấy package. Phải kiểm thử tính đầy đủ và quyền trước khi đưa vào sử dụng.

Trong nhiều hệ thống, kiểm soát ranh giới nguồn gói ngay ở **Nexus group members, RBAC và upstream proxy** dễ bảo trì hơn việc lặp các bộ lọc dài trên từng dự án.

## 9. Quy trình kiểm chứng: dependency có thật sự đi qua Nexus?

Một cấu hình hợp lệ về cú pháp chưa bảo đảm build lấy package từ đúng nơi. Hãy kiểm chứng ở cả client và Nexus.

### Bước 1 — Chọn dependency có thật

Ví dụ package công khai:

~~~text
org.apache.commons:commons-lang3:3.14.0
~~~

và package nội bộ do tổ chức đã publish:

~~~text
com.example.platform:billing-client:1.4.0
~~~

Nếu package nội bộ chưa được phát hành, hãy dùng một package đã biết tồn tại trong Nexus lab. Đừng kết luận endpoint sai chỉ vì một tọa độ minh họa chưa bao giờ được upload.

### Bước 2 — Kiểm tra group trong Nexus

Bằng tài khoản có quyền phù hợp, kiểm tra:

- `maven-public` có format **maven2**, type **group** hay không.
- Group có chứa đúng hosted/proxy cần thiết và đúng phạm vi người dùng.
- Hosted nội bộ thực sự có tọa độ và phiên bản đang khai báo.
- Proxy upstream Maven Central hoạt động, có quyền truy cập upstream khi cache miss.
- Consumer có quyền đọc qua đường dẫn group.

Nhóm consumer chỉ cần URL đọc đã được công bố; họ không cần quyền quản trị để thay group members.

### Bước 3 — Chạy Gradle dependency report

Trong dự án có Java plugin:

~~~bash
./gradlew dependencies --configuration runtimeClasspath
~~~

Lệnh này giúp xem cây dependency được resolve cho `runtimeClasspath`. Nếu một dependency không tìm thấy, Gradle thường liệt kê các vị trí được tìm hoặc thông điệp liên quan; thông tin hiện có phụ thuộc caching và phiên bản.

Để xem vì sao một module cụ thể được chọn:

~~~bash
./gradlew dependencyInsight --dependency commons-lang3 --configuration runtimeClasspath
~~~

`dependencyInsight` có ích khi nhiều dependency kéo những phiên bản khác nhau hoặc có rule conflict resolution. Nó không nhất thiết cho biết URL HTTP chính xác đã dùng nếu dependency được phục vụ từ cache, nên cần kết hợp bước tiếp theo.

### Bước 4 — Kiểm tra request và cache

Chạy từ một môi trường có cache Gradle chưa chứa package đang kiểm tra, ví dụ runner CI thử nghiệm sạch, để quan sát hoạt động tải thực tế. Kết hợp log client ở mức phù hợp:

~~~bash
./gradlew --info dependencies --configuration runtimeClasspath
~~~

`--info` có thể hữu ích nhưng không bảo đảm hiển thị mọi request/URL trong mọi phiên bản Gradle. Dùng **access log Nexus/reverse proxy** để đối chiếu request tới `/repository/maven-public/` cùng thời điểm. Tránh chia sẻ log có token, username hoặc URL nhạy cảm.

Nếu chỉ chạy lại Gradle trên máy đã có artifact trong Gradle cache, **không có request mới tới Nexus cũng có thể hoàn toàn bình thường**. Để phân biệt client cache và Nexus proxy cache, ghi rõ trạng thái của cả hai bên.

### Bước 5 — Kiểm tra một POM qua endpoint

Với group có quyền đọc ẩn danh, một lệnh minh họa:

~~~bash
curl --fail --location --silent --show-error \
  --output /dev/null \
  --write-out 'HTTP=%{http_code} total=%{time_total}s\n' \
  'https://nexus.example.internal/repository/maven-public/org/apache/commons/commons-lang3/3.14.0/commons-lang3-3.14.0.pom'
~~~

Nếu group yêu cầu xác thực, lệnh `curl` không credentials có thể trả 401 dù Gradle đã cấu hình đúng username/password và chạy thành công. Với private endpoint, thực hiện kiểm tra bằng công cụ/cấu hình có hỗ trợ credential an toàn; tránh truyền password trực tiếp trên command line có thể lọt vào lịch sử shell.

Dấu hiệu thành công là **Gradle resolve được version mong muốn, access log cho thấy nguồn đúng khi có request thật, và nội dung tải khớp với artifact mong đợi**.

## 10. Gradle cache khác Nexus proxy cache như thế nào?

Hai lớp cache có mục đích riêng:

| Lớp cache | Nằm ở đâu? | Có thể giúp gì? |
| --- | --- | --- |
| **Gradle dependency cache** | Máy developer hoặc runner Gradle | Tránh tải lại metadata và artifact đã có nếu vẫn hợp lệ |
| **Nexus proxy cache** | Nexus proxy repository và blob store | Tránh phải lấy lại nội dung từ upstream cho nhiều client |
| **OS/network caches** | Hệ điều hành hoặc các lớp mạng theo triển khai | Giảm thời gian I/O/kết nối trong một số tình huống |

Ba kịch bản cần phân biệt:

~~~text
Client Gradle có cache:
Gradle → cache local (có thể không gọi Nexus)

Client cache trống, Nexus proxy đã cache:
Gradle → Nexus group → proxy cache → Gradle

Client cache trống, Nexus proxy chưa cache:
Gradle → Nexus group → proxy → upstream → Nexus cache → Gradle
~~~

Lần đầu chậm, lần sau nhanh có thể do cache ở **bất kỳ lớp nào**, không chỉ do Nexus. Không xóa toàn bộ cache production để chứng minh một giả thuyết; sử dụng môi trường kiểm thử và dữ liệu có kiểm soát.

### 10.1. Dùng --refresh-dependencies đúng mục đích

Khi nghi ngờ metadata đã thay đổi:

~~~bash
./gradlew --refresh-dependencies dependencies --configuration runtimeClasspath
~~~

Cờ `--refresh-dependencies` yêu cầu Gradle kiểm tra lại trạng thái metadata/artifact theo cơ chế cache; **không có nghĩa mọi JAR sẽ bị tải lại toàn bộ** nếu Gradle xác minh nội dung đã có là phù hợp. Nếu Nexus proxy giữ metadata cũ hoặc gặp lỗi upstream, việc refresh phía client không chắc đã giải quyết nguyên nhân.

Tránh xóa tùy tiện `~/.gradle/caches` hoặc blob store của Nexus làm biện pháp xử lý đầu tiên: mất cache gây tăng tải và có thể che lỗi thật.

### 10.2. SNAPSHOT và dependency thay đổi

Trong Maven, version `1.5.0-SNAPSHOT` có thể được phát hành nhiều lần với timestamped artifacts và metadata cập nhật. Gradle có cơ chế **changing modules** và thời hạn cache cho metadata/artifact có thể thay đổi. Nếu dự án phụ thuộc snapshot và cần lấy bản mới thường xuyên, phải hiểu quy tắc caching của phiên bản Gradle và cách repository cung cấp metadata.

Một ví dụ Groovy DSL cho **cấu hình có chủ đích trong môi trường phát triển**:

~~~groovy
configurations.configureEach {
    resolutionStrategy.cacheChangingModulesFor 5, 'minutes'
}
~~~

Điều này đặt thời gian cache changing modules ở mức 5 phút trên những configuration áp dụng. **Không dùng như một giá trị tối ưu phổ quát**: TTL ngắn làm tăng request và tải trên Nexus; TTL dài có thể khiến consumer chưa thấy snapshot mới. Đối với production, nên dùng phiên bản release ổn định thay cho phụ thuộc snapshot trôi nổi.

Để bảo đảm một dependency cụ thể được xem là changing nếu cần, Gradle có cách đánh dấu `changing` ở khai báo dependency. Hành vi tự nhận diện Maven SNAPSHOT và caching phụ thuộc version/client/metadata; khi điều tra, kiểm chứng bằng kết quả resolve thực tế thay vì chỉ dựa vào một lần build.

### 10.3. Phiên bản động và khả năng tái hiện build

Khai báo:

~~~groovy
dependencies {
    implementation 'com.example.platform:billing-client:1.+'
}
~~~

cho phép phiên bản được chọn thay đổi khi repository có release mới. Đó là lựa chọn rủi ro nếu cần build tái lập, nhất là khi group/proxy/caching và lockfile khác nhau giữa các môi trường.

Trong pipeline release, ưu tiên **phiên bản cụ thể** hoặc các cơ chế **dependency locking / dependency verification** mà Gradle hỗ trợ. Để kiểm chứng tính toàn vẹn, lưu version, checksum và provenance của artifact được phân phối qua Nexus; không coi thành công của lệnh resolve là bằng chứng package đã được kiểm tra bảo mật.

## 11. Tích hợp cấu hình repository vào CI/CD

Một runner CI dùng Gradle cần ba nhóm điều kiện:

1. **Build logic**: Gradle Wrapper, `settings.gradle[.kts]`, `build.gradle[.kts]` và dependency versions.
2. **Network + TLS**: runner resolve DNS của Nexus, có đường HTTPS và tin cậy chứng chỉ.
3. **Credentials + permissions**: tài khoản read-only đúng repository; secret được cấp ở runtime.

Một pipeline thông thường:

~~~mermaid
flowchart TD
  A["Checkout commit và Gradle Wrapper"] --> B["Nạp cấu hình Nexus và secrets"]
  B --> C["Kết nối HTTPS tới Nexus group"]
  C --> D{"Có dependency trong Gradle cache?"}
  D -->|"Có, còn hợp lệ"| E["Dùng cache Gradle"]
  D -->|"Chưa có/cần kiểm tra"| F["Resolve từ Nexus"]
  F --> G["Hosted hoặc proxy member"]
  G --> H["Tải metadata và artifact"]
  H --> I["Compile, test, package"]
  E --> I
  I --> J{"Kết quả đạt?"}
  J -->|"Không"| K["Dừng và lưu log lỗi"]
  J -->|"Có"| L["Ghi version, dependency lock/report và kết quả build"]
~~~

Lưu ý cache trong sơ đồ là mô hình logic; Gradle có thể phải kiểm tra metadata dù đã có artifact, và Nexus có thể được gọi để xác thực trạng thái cache.

### 11.1. Nên commit gì vào Git?

| Thành phần | Có thể commit? | Lý do |
| --- | --- | --- |
| URL Nexus công khai và repository name | **Có**, nếu không nhạy cảm theo chính sách công ty | Giúp build nhất quán |
| `settings.gradle[.kts]` và `build.gradle[.kts]` | **Có** | Cấu hình build cần review được |
| Gradle Wrapper scripts và wrapper properties | **Có** | Gắn phiên bản Gradle mà dự án dùng |
| Dependency lockfiles / verification metadata | **Có**, sau khi kiểm tra đúng nội dung | Hỗ trợ build tái lập và phát hiện thay đổi |
| Username/password/token thật | **Không** | Bí mật phải được bảo vệ, thu hồi và luân chuyển |
| Output log chứa Authorization header | **Không** | Có thể lộ quyền đọc/publish |
| Cache Gradle của cá nhân | **Không** | Dữ liệu máy cục bộ, dễ không tái lập |

Trong CI, nên sử dụng credential có phạm vi **read-only** cho bước resolve. Pipeline publish cần tài khoản và endpoint khác, với quyền tối thiểu trên hosted đích.

### 11.2. Tác động của timeout và số lượng request

Một build Gradle có thể tải rất nhiều POM và JAR nhỏ. Nếu Nexus proxy đang cache miss hoặc blob store có độ trễ cao, thời gian build tăng dù tổng MiB không lớn. Khi đánh giá hiệu năng, xem:

- Số dependency và artifact thực sự phải tải.
- Trạng thái cache local của Gradle và proxy cache của Nexus.
- p95/p99 latency/HTTP status, thời gian tới byte đầu, tốc độ truyền.
- Số runner chạy song song và tải backend.
- Tình trạng Maven Central upstream, DNS/TLS và reverse proxy.

Không tăng tất cả timeout hoặc concurrency một cách tùy tiện để che các lỗi 401/403/404; những lỗi đó thường cần xử lý quyền, tọa độ hoặc cấu hình repository trước.

## 12. Khắc phục các lỗi phổ biến

| Triệu chứng | Nguyên nhân cần kiểm tra | Cách xác minh |
| --- | --- | --- |
| `Could not resolve` module nội bộ | Sai coordinates, version chưa publish, group không chứa hosted | Browse/Search Nexus, so URL group và dependency |
| Không resolve được thư viện Maven Central | Group thiếu proxy, proxy offline, lỗi upstream | Kiểm tra Maven Central proxy và log Nexus |
| Gradle báo 401 | Thiếu/sai credentials hoặc auth scheme | Kiểm tra biến môi trường/secret, URL, realm |
| Gradle báo 403 | Tài khoản không đủ quyền đọc repository | Kiểm tra role/privilege trên group/members theo cấu hình |
| Gradle báo 404 | Sai repo name/path, group member, package hoặc metadata | Kiểm tra chính xác URL và đường POM |
| TLS handshake/certificate error | Runner không tin CA hoặc hostname sai | Kiểm tra certificate chain và truststore phía runner |
| Plugin resolve fail, dependency thường resolve OK | `pluginManagement` chưa được cấu hình hoặc thiếu plugin marker | Kiểm tra plugin repo và log resolution |
| Cấu hình settings có repo nhưng build vẫn gọi URL khác | `buildscript`, `pluginManagement`, init script hoặc repository project | Rà soát từng phạm vi repository và chế độ centralization |
| Build máy A được, runner sạch không được | Máy A có cache/mavenLocal hoặc credential riêng | Thử từ runner đại diện, kiểm tra nguồn/cấu hình |
| Snapshot cũ tiếp tục được sử dụng | Cache changing modules/metadata/update policy | Đối chiếu metadata timestamp, TTL, dùng refresh có kiểm soát |
| Kết quả build thay đổi theo ngày | Dynamic version, changing module, nguồn khác nhau | Pin version, locking/verification, so dependency reports |
| HTTP 502/504 hoặc tải ngắt giữa chừng | Reverse proxy/backend/upstream timeout hoặc quá tải | Đối chiếu log proxy, Nexus và metric storage |
| Public Gradle plugin vẫn tải trực tiếp | Plugin Portal được cấu hình riêng | Xem `pluginManagement.repositories` và nguồn plugin |

Một lời nhắc quan trọng: **HTTP status không tự xác định chính xác nguyên nhân**. Nexus, reverse proxy, Gradle và upstream có thể trả thông báo khác nhau. Cần đối chiếu timestamp, URL request, danh tính client, trạng thái package và log để kết luận.

### 12.1. Tình huống: có package trong hosted nhưng Gradle báo 404

Giả sử `billing-client:1.4.0` có trong `maven-releases`, nhưng Gradle gọi URL `maven-public` và báo không tìm thấy. Trình tự điều tra:

1. Xác nhận POM/JAR và tọa độ **com.example.platform:billing-client:1.4.0** có trong hosted.
2. Mở cấu hình group `maven-public` và kiểm tra nó có member `maven-releases`.
3. Xem read privilege của tài khoản Gradle trên URL group/members theo cơ chế Nexus đang dùng.
4. Kiểm tra build Gradle khai báo **đúng** URL `/repository/maven-public/` và không bị repo filter chặn group `com.example.platform`.
5. Xem có repository khác, `mavenLocal()`, init script hoặc cache lỗi đang ảnh hưởng không.
6. Thử resolve từ client mới với log và quyền tương đương CI.

Không nên tự publish lại cùng release version hoặc xóa blob store để khắc phục 404 khi chưa xác định package thật sự thiếu.

### 12.2. Tình huống: Gradle báo không tìm được plugin

Dự án dùng:

~~~kotlin
plugins {
    id("com.example.quality") version "1.2.0"
}
~~~

Dù `dependencyResolutionManagement` đã trỏ `maven-public`, plugin vẫn có thể thất bại vì Gradle phân giải plugin qua `pluginManagement.repositories`. Cần kiểm tra plugin marker, artifact, proxy upstream và repository được cấu hình cho plugin. Chỉ thêm `gradlePluginPortal()` trực tiếp nếu phù hợp chính sách mạng và bảo mật; nếu tổ chức bắt buộc đi qua Nexus, phải chuẩn bị group/proxy tương ứng.

## 13. Thực hành: chuyển một dự án Gradle sang Nexus

### 13.1. Điều kiện đầu vào

Một dự án Java dùng Gradle Wrapper và một Nexus lab đã có:

~~~text
maven-releases  -> hosted, lưu thư viện nội bộ
maven-central   -> proxy tới Maven Central
maven-public    -> group chứa maven-releases và maven-central
~~~

Có package công khai `org.apache.commons:commons-lang3:3.14.0`. Đối với package nội bộ `com.example.platform:billing-client:1.4.0`, người hướng dẫn cần chuẩn bị trước artifact thật hoặc thay bằng một tọa độ có sẵn trong lab.

### 13.2. Bài làm

1. Viết `build.gradle` **hoặc** `build.gradle.kts` với Java plugin, `repositories.maven` trỏ URL `maven-public` và hai dependency.
2. Chuyển cấu hình repository sang `settings.gradle[.kts]` và đặt `FAIL_ON_PROJECT_REPOS` nếu Gradle Wrapper hỗ trợ. Bỏ khai báo project repositories ở từng module.
3. Nếu group private, đọc credentials qua biến môi trường hoặc secret store của runner, bảo đảm tệp commit không chứa token.
4. Chạy `dependencies --configuration runtimeClasspath` và `dependencyInsight` cho `commons-lang3`.
5. Quan sát Nexus/access log khi client thực sự cần tải dependency để xác minh request qua `maven-public`.
6. So sánh lần resolve từ client cache trống và lần chạy lặp lại; ghi rõ cache nào đã nóng.
7. Thử sai có kiểm soát trong lab (URL repo sai hoặc account không có read privilege), ghi lỗi và cách tìm nguyên nhân.
8. Nếu dự án dùng plugin ngoài, khai báo plugin repository riêng trong settings và kiểm chứng một plugin thật sự được giải quyết qua endpoint mong muốn.

### 13.3. Ví dụ cấu hình cuối cho Kotlin DSL

Trong `settings.gradle.kts`:

~~~kotlin
import org.gradle.api.initialization.resolve.RepositoriesMode

rootProject.name = "gradle-nexus-lab"

dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)

    repositories {
        maven {
            name = "nexusMavenPublic"
            url = uri("https://nexus.example.internal/repository/maven-public/")

            credentials {
                username = providers.environmentVariable("NEXUS_READ_USER").orNull
                password = providers.environmentVariable("NEXUS_READ_PASSWORD").orNull
            }
        }
    }
}
~~~

Và trong `build.gradle.kts`:

~~~kotlin
plugins {
    java
}

dependencies {
    implementation("org.apache.commons:commons-lang3:3.14.0")
    implementation("com.example.platform:billing-client:1.4.0")
}
~~~

**Lưu ý:** nếu Nexus cho phép đọc ẩn danh, có thể bỏ hoàn toàn khối `credentials`. Nếu hệ thống yêu cầu xác thực, cấp `NEXUS_READ_USER` và `NEXUS_READ_PASSWORD` từ secret manager trước khi chạy build.

Lệnh kiểm tra:

~~~bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency commons-lang3 --configuration runtimeClasspath
~~~

Đầu ra mong đợi là Gradle liệt kê đúng module/version, build có thể tải artifact từ group khi cần và không liên hệ trực tiếp upstream ngoài Nexus nếu thiết kế mạng yêu cầu tập trung.

### 13.4. Phiếu kết quả mẫu

| Nội dung kiểm tra | Bằng chứng hoàn thành |
| --- | --- |
| Nexus group đúng định dạng | `maven-public` là group maven2 với thành viên cần thiết |
| DSL hợp lệ | Gradle Wrapper cấu hình thành công |
| Thư viện công khai resolve được | `commons-lang3:3.14.0` xuất hiện trong dependency report |
| Thư viện nội bộ resolve được | Tọa độ thật có trong Nexus được Gradle tải thành công |
| Không khai báo repository ngoài ý muốn | Chỉ endpoint đã duyệt xuất hiện trong cấu hình/log phù hợp |
| Credentials an toàn | Không có mật khẩu/token trong source hoặc log chia sẻ |
| Centralization hoạt động | Module không cần khai báo repository riêng; chế độ policy được áp dụng |
| Plugin resolution được kiểm tra riêng | Plugin ngoài tải đúng nguồn khi có sử dụng |
| Cache được phân biệt | Có ghi nhận Gradle cache và Nexus proxy cache trong thử nghiệm |
| Lỗi được chẩn đoán | Tách 401/403/404/TLS/cache/plugin thành các giả thuyết có bằng chứng |

## 14. Câu hỏi tự đánh giá và tổng kết

1. Vì sao Gradle nên trỏ tới `maven-public` group để resolve dependency thay vì chỉ trỏ tới `maven-releases` hosted?
2. Khối `repositories` trong Gradle dùng để tải dependency hay publish artifact?
3. Điểm khác nhau giữa `build.gradle` và `build.gradle.kts` khi viết một Maven repository là gì?
4. Vì sao dùng `dependencyResolutionManagement` và `FAIL_ON_PROJECT_REPOS` có ích cho dự án nhiều module?
5. Tại sao một Gradle plugin có thể không resolve được dù thư viện Java từ Nexus group vẫn tải thành công?
6. Khi group yêu cầu xác thực, nên cung cấp credentials thế nào để không commit secrets vào Git?
7. Nếu Gradle chạy lại mà Nexus access log không có request mới, có phải group bị lỗi không?
8. `--refresh-dependencies` có chắc chắn tải lại toàn bộ JAR không? Nếu chưa, phải kiểm tra thêm gì?
9. Khi dùng `1.5.0-SNAPSHOT` hoặc `1.+`, những yếu tố nào làm build kém tái lập?
10. Nếu CI trả 404 với package đã thấy trong Nexus Browse, đâu là các kiểm tra ưu tiên?

**Tiêu chí hoàn thành:** người học có thể khai báo URL Maven group của Nexus trong Gradle bằng Groovy hoặc Kotlin DSL, đặt repository tập trung cho nhiều module, xác thực an toàn, giải thích rõ plugin/publishing là luồng riêng, và chứng minh dependency được resolve đúng version thông qua Gradle cùng bằng chứng từ Nexus.
