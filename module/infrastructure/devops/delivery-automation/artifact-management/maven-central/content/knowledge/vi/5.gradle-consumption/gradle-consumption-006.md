# Quản lý phiên bản bằng platform, constraints hoặc version catalog

## 1. Vì sao Gradle cần nhiều cơ chế quản lý phiên bản?

Khi một ứng dụng JVM khai báo thư viện từ Maven Central, định danh cơ bản là **GAV** (*group*, *artifact*, *version*). Ví dụ:

~~~kotlin
dependencies {
    implementation("org.slf4j:slf4j-api:2.0.13")
}
~~~

Trong dự án một module, viết phiên bản trực tiếp có thể đủ. Tuy nhiên, với nhiều module và dependency bắc cầu, nhóm phát triển thường gặp những vấn đề sau:

- Module `:api` và `:worker` yêu cầu các phiên bản khác nhau của cùng một thư viện.
- Một dependency trực tiếp kéo vào phiên bản khác của thư viện mà dự án cũng dùng.
- Một hệ sinh thái như JUnit, Jackson hoặc Spring có nhiều module cần các phiên bản tương thích với nhau.
- Nhóm muốn nâng phiên bản ở một chỗ, ghi lại lý do lựa chọn và kiểm chứng trên CI/CD.
- Thư viện sắp publish lên Maven Central phải ghi dependency metadata đủ rõ để Maven và Gradle của người dùng resolve được.

Gradle cung cấp ba cơ chế bổ sung cho nhau:

1. **Version catalog** tập trung alias, GAV và phiên bản để dùng trong build script.
2. **Dependency constraints** đặt yêu cầu phiên bản khi một module xuất hiện trong dependency graph, kể cả từ dependency bắc cầu.
3. **Platform/BOM** gom các constraints thành một bộ quy tắc để nhiều module hoặc nhiều dự án dùng phiên bản phối hợp.

Cả ba đều liên quan đến phiên bản, nhưng **mỗi cơ chế tác động ở một giai đoạn khác nhau**. Cần phân biệt phiên bản được *khai báo* (requested) với phiên bản được Gradle *chọn sau resolution* (selected).

> Các version như `2.0.13`, `5.10.0` hoặc `33.0.0-jre` trong bài được cố định để minh họa cấu hình. Không mặc định coi đó là phiên bản mới nhất hoặc phù hợp với mọi ứng dụng.

## 2. Bối cảnh: Gradle giải quyết phiên bản như thế nào?

Giả sử ứng dụng dùng A `1.0` và C `3.0`. A phụ thuộc B `2.0`, còn C phụ thuộc B `2.5`. Gradle xây dựng dependency graph từ khai báo trực tiếp cùng POM/Gradle Module Metadata tải từ repository, rồi chọn phiên bản B đáp ứng các yêu cầu trong graph.

~~~mermaid
flowchart TB
    APP["Ứng dụng"] --> A["A:1.0"]
    APP --> C["C:3.0"]
    A --> B1["B:2.0"]
    C --> B2["B:2.5"]
    B1 --> R["Gradle dependency resolution"]
    B2 --> R
    POLICY["Platform / constraints"] --> R
    R --> SELECTED["Phiên bản B thực tế được chọn"]
~~~

Với quy tắc xử lý xung đột mặc định và không có giới hạn khác, Gradle thường chọn phiên bản mới hơn là B `2.5`. Nếu có `strictly`, version range, rejection hoặc quy tắc resolution bổ sung, kết quả có thể khác hoặc build có thể thất bại vì xung đột.

Về mặt trách nhiệm:

- **Repository** như `mavenCentral()` quyết định Gradle tìm POM, JAR và metadata ở đâu.
- **Dependency declaration** đưa module cần dùng vào graph.
- **Version catalog** chuẩn hóa cách viết dependency declaration.
- **Constraints và platforms** ảnh hưởng lựa chọn phiên bản trong graph.
- **Dependency locking** ghi và kiểm soát kết quả đã resolve, nhằm tái lập build.

Cần xem xét đúng **configuration**. Ví dụ `runtimeClasspath` mô tả dependency khi chạy ứng dụng chính; `testRuntimeClasspath` mô tả dependency cho kiểm thử. Một BOM import trong `testImplementation` không mặc nhiên quản lý phiên bản production ở `runtimeClasspath`.

Các cấu hình phổ biến:

| Cấu hình | Ý nghĩa |
| --- | --- |
| `implementation` | Dependency dùng để triển khai; tham gia các classpath liên quan |
| `api` | Dependency cần xuất hiện trong API của thư viện có plugin `java-library` |
| `runtimeOnly` | Dependency cần cho runtime |
| `compileOnly` | Dependency chỉ cần cho compile |
| `testImplementation` | Dependency phục vụ kiểm thử |
| `compileClasspath` | Graph đã resolve khi biên dịch mã chính |
| `runtimeClasspath` | Graph đã resolve cho runtime của mã chính |
| `testRuntimeClasspath` | Graph đã resolve cho runtime kiểm thử |

## 3. So sánh nhanh các cơ chế

| Cơ chế | Khai báo thường gặp | Tác động đến version resolution? | Có tự thêm thư viện vào classpath? | Dùng khi nào? |
| --- | --- | --- | --- | --- |
| GAV trực tiếp | `implementation("g:a:1.0")` | Có, như một yêu cầu trực tiếp | Có | Ít dependency, ví dụ nhỏ |
| **Version catalog** | `implementation(libs.some.lib)` | Catalog riêng lẻ không tác động; dependency được tham chiếu mới tạo request | Chỉ khi alias được dùng | Chuẩn hóa GAV nhiều module |
| **Constraint** | `constraints { implementation("g:a:1.0") }` | Có, nếu module hiện diện trong graph | Không | Ràng buộc bản trực tiếp hoặc bắc cầu |
| **Platform/BOM** | `implementation(platform("g:bom:1.0"))` | Có, đưa tập constraints vào graph | Không tự thêm các module trong BOM | Căn chỉnh bộ thư viện liên quan |
| **enforcedPlatform** | `implementation(enforcedPlatform(...))` | Có, ép ràng buộc nghiêm ngặt theo BOM | Không | Chỉ khi cần khóa tập phiên bản |
| Dependency locking | `gradle.lockfile` | Có, kiểm soát phiên bản đã resolve | Không | Build tái lập được trên máy/CI |

**Điểm cần ghi nhớ:** version catalog ghi `1.0` chưa đảm bảo Gradle sẽ dùng đúng `1.0`. Dependency khác có thể khiến selected version cao hơn; chỉ đổi biến trong catalog không giải quyết được mọi xung đột.

## 4. Platform: dùng BOM từ Maven Central

### 4.1. BOM là gì?

**BOM** (*Bill of Materials*) thường là một Maven POM với `packaging=pom` và phần `<dependencyManagement>`, liệt kê phiên bản của các module cần dùng cùng nhau. Gradle import thông tin này dưới dạng **platform dependency**, chuyển các mục quản lý phiên bản thành constraints.

Ví dụ, JUnit công bố `org.junit:junit-bom` trên Maven Central để phối hợp phiên bản JUnit Jupiter và JUnit Platform. Trong `build.gradle.kts` của dự án Java:

~~~kotlin
plugins {
    java
}

repositories {
    mavenCentral()
}

dependencies {
    // Nhập BOM dưới dạng platform.
    testImplementation(platform("org.junit:junit-bom:5.10.0"))

    // Các module có thể bỏ version riêng vì BOM cung cấp constraint.
    testImplementation("org.junit.jupiter:junit-jupiter")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}

tasks.test {
    useJUnitPlatform()
}
~~~

Phân tích:

- `platform(...)` báo cho Gradle xử lý POM này như tập ràng buộc phiên bản.
- BOM **không tự thêm JUnit Jupiter hay launcher**; phải khai báo những module ứng dụng cần.
- Những module nằm trong BOM có thể bỏ phiên bản trong declaration; Gradle chọn bản theo BOM cùng các yêu cầu khác.
- `useJUnitPlatform()` là cấu hình chạy test, độc lập với cơ chế quản lý version.

Cú pháp không có modifier `platform` sẽ làm thay đổi ý nghĩa dependency; cần tránh viết `testImplementation("org.junit:junit-bom:5.10.0")` rồi kỳ vọng nó tự quản lý phiên bản.

### 4.2. Vì sao BOM hữu ích hơn một biến phiên bản chung?

Có thể viết:

~~~kotlin
val junitVersion = "5.10.0"

dependencies {
    testImplementation("org.junit.jupiter:junit-jupiter:$junitVersion")
}
~~~

Nhưng các thành phần trong cùng hệ sinh thái **không nhất thiết cùng chuỗi version**: JUnit Jupiter `5.10.0` có thể đi với JUnit Platform `1.10.0`. BOM mô tả đúng tập phiên bản mà nhà phát hành phối hợp, không buộc người dùng tự lập bảng chuyển đổi giữa các nhóm module.

Những phiên bản được BOM cung cấp là **constraints**, không mặc định trở thành khóa tuyệt đối. Nếu một dependency khác yêu cầu bản tương thích cao hơn, Gradle có thể nâng selected version. Riêng constraints `strictly` do tác giả platform công bố có quy tắc chặt hơn; `platform(...)` mặc định endorse strict versions và có thể khiến resolution thất bại khi xung đột.

### 4.3. `enforcedPlatform` khác gì?

Nếu thực sự cần ép toàn bộ phiên bản theo BOM:

~~~kotlin
dependencies {
    testImplementation(enforcedPlatform("org.junit:junit-bom:5.10.0"))
    testImplementation("org.junit.jupiter:junit-jupiter")
}
~~~

`enforcedPlatform` chuyển version constraints của BOM thành ràng buộc strict trong graph. Điều này có thể làm Gradle từ chối yêu cầu không tương thích; với **thư viện được publish**, enforced platform còn có thể gây ảnh hưởng xuống consumer của thư viện.

Vì thế nên ưu tiên `platform` trong thư viện dùng chung. Dùng `enforcedPlatform` khi đã chủ ý kiểm soát toàn bộ graph và đã hiểu ảnh hưởng lan truyền, thường là ở ứng dụng độc lập được quản lý tập trung.

## 5. Tạo platform nội bộ bằng java-platform

Khi không có BOM phù hợp cho nhóm thư viện cần quản lý, có thể định nghĩa platform trong một module riêng của multi-project build.

Cấu trúc:

~~~text
sample/
├── settings.gradle.kts
├── platform/
│   └── build.gradle.kts
└── app/
    └── build.gradle.kts
~~~

`settings.gradle.kts`:

~~~kotlin
rootProject.name = "sample"
include(":platform", ":app")
~~~

`platform/build.gradle.kts`:

~~~kotlin
plugins {
    `java-platform`
}

dependencies {
    constraints {
        api("org.slf4j:slf4j-api:2.0.13")
        api("com.google.guava:guava:33.0.0-jre")
    }
}
~~~

`app/build.gradle.kts`:

~~~kotlin
plugins {
    application
}

repositories {
    mavenCentral()
}

dependencies {
    implementation(platform(project(":platform")))
    implementation("org.slf4j:slf4j-api")
    implementation("com.google.guava:guava")
}
~~~

Module `:platform` không tạo JAR chứa mã ứng dụng. Nó cung cấp constraints về phiên bản để các dự án dùng chung; `api` trong `java-platform` nghĩa là constraint được công bố cho consumer của platform. Trong `java-library`, `api` mang ý nghĩa khác: dependency lộ qua API của thư viện.

Để dùng platform ở nhiều repository khác nhau, nhóm có thể xuất bản nó dưới dạng Maven BOM với `maven-publish`, sau đó consumer khai báo:

~~~kotlin
dependencies {
    implementation(platform("com.example.build:company-bom:1.0.0"))
}
~~~

`com.example.build:company-bom:1.0.0` là GAV minh họa; không khẳng định có sẵn trên Maven Central. Quy trình publish thực tế cần namespace đã xác minh, POM metadata hợp lệ, ký artifact, xác thực Central Portal và xác minh bản phát hành.

Nếu một hệ sinh thái đã có BOM chính thức, nên ưu tiên tìm hiểu và kiểm chứng BOM đó trước khi tự duy trì phiên bản từng module.

## 6. Dependency constraints: kiểm soát từng module

### 6.1. Constraint không phải dependency trực tiếp

Giả sử ứng dụng dùng Apache HttpClient `4.5.13`, vốn có thể đưa `commons-codec` vào graph. Để yêu cầu ít nhất `commons-codec:1.15` trong phạm vi triển khai:

~~~kotlin
plugins {
    java
}

repositories {
    mavenCentral()
}

dependencies {
    implementation("org.apache.httpcomponents:httpclient:4.5.13")

    constraints {
        implementation("commons-codec:commons-codec:1.15") {
            because("phien ban da duoc nhom kiem thu")
        }
    }
}
~~~

Một **constraint chỉ tác động khi module được yêu cầu từ nơi khác**. Nếu không có dependency nào đưa `commons-codec` vào graph, constraint đơn lẻ không tự tải `commons-codec.jar`.

Ngược lại:

~~~kotlin
implementation("commons-codec:commons-codec:1.15")
~~~

đưa module thành dependency trực tiếp, dù không có thư viện nào khác yêu cầu nó.

Theo mặc định, constraint ghi `1.15` thường đóng vai trò yêu cầu tối thiểu; Gradle vẫn có thể chọn phiên bản cao hơn nếu các yêu cầu khác dẫn tới kết quả đó. Không dùng `1.15` trong constraint thông thường với kỳ vọng nó khóa duy nhất `1.15`.

### 6.2. Rich version constraints

Gradle hỗ trợ nhiều mức độ kiểm soát:

| Thành phần | Ý nghĩa | Điều cần lưu ý |
| --- | --- | --- |
| `require("1.15")` | Yêu cầu phiên bản tối thiểu theo cách Gradle diễn giải | Có thể chọn bản cao hơn |
| `prefer("1.15")` | Ưu tiên phiên bản nếu không có ràng buộc mạnh hơn | Không bảo đảm chọn đúng phiên bản |
| `strictly("1.15")` | Ràng buộc đúng phiên bản | Xung đột với request khác có thể làm build fail |
| `strictly("[1.15,2.0[")` | Chỉ cho phép phiên bản trong khoảng | Phải hiểu cú pháp khoảng phiên bản |
| `reject("1.16")` | Loại một phiên bản cụ thể | Có thể khiến không còn lựa chọn hợp lệ |
| `rejectAll()` | Loại toàn bộ phiên bản cho yêu cầu đó | Chỉ dùng cho chính sách đặc biệt |

Ví dụ khóa đúng một phiên bản:

~~~kotlin
dependencies {
    constraints {
        implementation("commons-codec:commons-codec") {
            version {
                strictly("1.15")
            }
            because("kiem chung tuong thich voi ban nay")
        }
    }
}
~~~

Ví dụ ràng buộc trong khoảng, ưu tiên một bản và loại một bản:

~~~kotlin
dependencies {
    constraints {
        implementation("commons-codec:commons-codec") {
            version {
                strictly("[1.15,2.0[")
                prefer("1.15")
                reject("1.16")
            }
        }
    }
}
~~~

Các con số trên chỉ minh họa cú pháp, không phải nhận định về lỗ hổng hay chính sách tương thích của `commons-codec`. Với `strictly`, nếu có yêu cầu ngoài khoảng mà không thể thỏa mãn đồng thời, Gradle sẽ báo lỗi; không nên vội giải quyết bằng `resolutionStrategy.force(...)` trước khi hiểu nguồn xung đột.

### 6.3. Constraint trong thư viện publish lên Maven Central

Constraints có thể truyền ảnh hưởng đến consumer khi thư viện Gradle được publish kèm **Gradle Module Metadata**. Tuy nhiên, theo tài liệu Gradle, constraints được công bố đầy đủ qua Gradle Module Metadata và có thể **không được giữ nguyên** khi một consumer dùng Maven/Ivy chỉ đọc POM.

Nếu cần quản lý phiên bản thống nhất giữa Maven và Gradle, hãy xem xét xuất bản **Maven BOM** tương thích và thử resolve trong cả hai công cụ. Không nên mặc định rằng việc một build Gradle chạy đúng đảm bảo consumer Maven sẽ hiểu toàn bộ rich constraints của nhà phát hành.

## 7. Version catalog: tập trung alias và phiên bản

### 7.1. Tạo `gradle/libs.versions.toml`

Gradle tự nhận diện file catalog mặc định tại `gradle/libs.versions.toml` của root project và cung cấp accessor tên `libs` trong build scripts.

~~~toml
# gradle/libs.versions.toml

[versions]
junit = "5.10.0"
slf4j = "2.0.13"
guava = "33.0.0-jre"

[libraries]
junit-bom = { module = "org.junit:junit-bom", version.ref = "junit" }
junit-jupiter = { module = "org.junit.jupiter:junit-jupiter" }
junit-launcher = { module = "org.junit.platform:junit-platform-launcher" }
slf4j-api = { module = "org.slf4j:slf4j-api", version.ref = "slf4j" }
guava = { module = "com.google.guava:guava", version.ref = "guava" }

[bundles]
logging = ["slf4j-api"]
~~~

Ý nghĩa:

- `[versions]` khai báo nhãn version dùng lại ở nhiều dependency.
- `[libraries]` ánh xạ alias tới group, artifact và optional version.
- `[bundles]` gom các alias thường dùng cùng nhau, nhưng **không phải BOM/platform**.
- `[plugins]` (nếu có) dùng khai báo Gradle plugin, khác với dependency ứng dụng.

Hai alias `junit-jupiter` và `junit-launcher` cố ý không có version để nhận constraint từ JUnit BOM. `slf4j-api` và `guava` dùng version được quản lý trực tiếp tại catalog.

### 7.2. Dùng alias trong Kotlin DSL

~~~kotlin
plugins {
    java
}

repositories {
    mavenCentral()
}

dependencies {
    implementation(libs.guava)
    implementation(libs.slf4j.api)

    testImplementation(platform(libs.junit.bom))
    testImplementation(libs.junit.jupiter)
    testRuntimeOnly(libs.junit.launcher)
}

tasks.test {
    useJUnitPlatform()
}
~~~

Gradle sinh accessor kiểu an toàn từ alias: `slf4j-api` thành `libs.slf4j.api`, `junit-bom` thành `libs.junit.bom`.

**Lưu ý:** `platform(libs.junit.bom)` vẫn cần modifier `platform`. Catalog chỉ cung cấp định danh của BOM; nếu import BOM như một dependency thường, Gradle không nhận được cùng chỉ thị sử dụng nó làm platform.

Catalog cũng không tự thêm các thư viện chỉ vì chúng xuất hiện trong TOML. Alias phải được tham chiếu từ `dependencies` hoặc constraints tại vị trí phù hợp.

### 7.3. Khai báo rich version trong TOML

Catalog có thể giữ rich versions:

~~~toml
[versions]
codec-policy = { strictly = "[1.15,2.0[", prefer = "1.15", reject = ["1.16"] }

[libraries]
commons-codec = { module = "commons-codec:commons-codec", version.ref = "codec-policy" }
~~~

Nếu muốn alias này là **constraint** thay vì thêm dependency trực tiếp:

~~~kotlin
dependencies {
    constraints {
        implementation(libs.commons.codec)
    }
}
~~~

Ở đây catalog giúp chia sẻ GAV cùng chính sách version, nhưng chính `constraints { ... }` mới đưa ràng buộc vào dependency graph.

### 7.4. Giới hạn của version catalog

- Version catalog không tự cưỡng chế một phiên bản xuyên suốt graph.
- Alias xuất hiện trong TOML nhưng không được dùng sẽ không tham gia resolution.
- Bundle nhóm nhiều dependency declaration, không căn chỉnh version như BOM.
- TOML không biểu diễn trực tiếp mọi thuộc tính dependency nâng cao như classifier, loại artifact, exclude và capabilities; cấu hình những phần đó tại nơi khai báo dependency.
- Catalog không tự trở thành metadata để người dùng Maven/Gradle ở dự án khác nhận được khi nhóm publish một JAR.
- Với nhiều catalog hoặc catalog đã publish, có thể cấu hình qua `dependencyResolutionManagement.versionCatalogs` trong `settings.gradle.kts`.

Khi có nhiều module, nên quy định tên alias rõ ràng và review thay đổi TOML cùng thay đổi mã sử dụng nó.

## 8. Kết hợp catalog, platform và constraints trong một ứng dụng

Ví dụ một project Java có module `:app` và dùng Maven Central.

~~~text
product/
├── settings.gradle.kts
├── gradle/
│   └── libs.versions.toml
└── app/
    └── build.gradle.kts
~~~

`settings.gradle.kts`:

~~~kotlin
rootProject.name = "product"
include(":app")

dependencyResolutionManagement {
    repositories {
        mavenCentral()
    }
}
~~~

`gradle/libs.versions.toml`:

~~~toml
[versions]
junit = "5.10.0"
httpclient = "4.5.13"

[libraries]
junit-bom = { module = "org.junit:junit-bom", version.ref = "junit" }
junit-jupiter = { module = "org.junit.jupiter:junit-jupiter" }
junit-launcher = { module = "org.junit.platform:junit-platform-launcher" }
httpclient = { module = "org.apache.httpcomponents:httpclient", version.ref = "httpclient" }
commons-codec = { module = "commons-codec:commons-codec", version = "1.15" }
~~~

`app/build.gradle.kts`:

~~~kotlin
plugins {
    java
}

dependencies {
    // 1. Catalog: dùng GAV được chuẩn hóa.
    implementation(libs.httpclient)

    // 2. Constraint: kiểm soát phiên bản codec khi xuất hiện bắc cầu.
    constraints {
        implementation(libs.commons.codec) {
            because("da kiem thu phien ban nay")
        }
    }

    // 3. Platform: phối hợp các phiên bản JUnit.
    testImplementation(platform(libs.junit.bom))
    testImplementation(libs.junit.jupiter)
    testRuntimeOnly(libs.junit.launcher)
}

tasks.test {
    useJUnitPlatform()
}
~~~

Cấu hình trên có sự phân chia rõ ràng:

| Thành phần | Trách nhiệm |
| --- | --- |
| `mavenCentral()` | Chọn repository để lấy POM/JAR/metadata |
| `libs.httpclient` | Tập trung định danh và version trực tiếp |
| `constraints { implementation(libs.commons.codec) }` | Kiểm soát yêu cầu version của dependency bắc cầu |
| `platform(libs.junit.bom)` | Import tập constraints do tác giả JUnit công bố |
| `libs.junit.jupiter`, `libs.junit.launcher` | Chỉ định module JUnit thực sự cần |
| `dependencyInsight` | Chỉ ra selected version và nguyên nhân lựa chọn |

Nếu công ty có proxy Nexus hoặc Artifactory, Gradle có thể tải tệp qua repository nội bộ. Cơ chế quản lý version không thay đổi, nhưng cần biết **repository nào thực sự phục vụ artifact** khi kiểm chứng bản phát hành.

## 9. Kiểm tra version thực tế và chẩn đoán xung đột

### 9.1. Xem dependency tree

Với project `:app`:

~~~bash
./gradlew :app:dependencies --configuration runtimeClasspath
./gradlew :app:dependencies --configuration testRuntimeClasspath
~~~

Đoạn output **giả định** minh họa:

~~~text
runtimeClasspath
+--- org.apache.httpcomponents:httpclient:4.5.13
|    \--- commons-codec:commons-codec:1.11 -> 1.15
\--- commons-codec:commons-codec:1.15 (c)
~~~

Ký hiệu `1.11 -> 1.15` cho biết request một phiên bản đã resolve thành phiên bản khác. `(c)` thường biểu thị một constraint, không có nghĩa JAR của module đó được đưa vào graph hai lần. `(*)` trong cây Gradle biểu thị nhánh trùng đã được hiển thị ở nơi khác.

### 9.2. Giải thích lý do bằng dependencyInsight

~~~bash
./gradlew :app:dependencyInsight \
  --dependency commons-codec \
  --configuration runtimeClasspath
~~~

Trong PowerShell trên Windows, có thể gõ một dòng:

~~~powershell
.\gradlew.bat :app:dependencyInsight --dependency commons-codec --configuration runtimeClasspath
~~~

`dependencyInsight` cho biết module vào graph qua nhánh nào và nguyên nhân selected version (ví dụ conflict resolution, constraint, strict version). Khi BOM, catalog và constraint cho kết quả khác kỳ vọng, đây là lệnh cần dùng trước tiên.

### 9.3. Khi strict constraint dẫn đến lỗi

Giả sử constraint đặt `strictly("1.15")` trong khi một dependency khác có yêu cầu không thể thỏa mãn cùng version này. Gradle có thể báo không có phiên bản hợp lệ.

Cách xử lý:

1. Xác định configuration bị lỗi và chạy `dependencyInsight` nếu Gradle có thể tạo báo cáo.
2. Truy ra constraint đến từ build script, platform hoặc metadata của dependency bắc cầu.
3. So sánh yêu cầu tương thích và release notes của các thư viện liên quan.
4. Nới hoặc điều chỉnh ràng buộc khi có bằng chứng kỹ thuật, rồi kiểm thử lại.
5. Kiểm tra `runtimeClasspath` và `testRuntimeClasspath` vì mỗi graph có thể chịu chính sách khác nhau.

Không nên dùng `resolutionStrategy.force` chỉ để làm build xanh: ép mù quáng có thể biến lỗi resolution thành `NoSuchMethodError` hoặc `ClassNotFoundException` ở runtime.

## 10. Version catalog và platform không thay thế dependency locking

Ví dụ catalog ghi `codec:2.1`, nhưng một dependency khác yêu cầu `codec:2.3` nên Gradle chọn `2.3`. Catalog vẫn nhất quán về cách viết, nhưng không đủ để đảm bảo lần build sau chọn cùng một bộ dependency bắc cầu.

**Dependency locking** lưu các phiên bản thực tế đã resolve vào lockfile và giúp Gradle phát hiện thay đổi ngoài dự kiến. Ví dụ kích hoạt trong `app/build.gradle.kts`:

~~~kotlin
dependencyLocking {
    lockAllConfigurations()
}
~~~

Tạo lock state cho những configuration cần kiểm soát:

~~~bash
./gradlew :app:dependencies --configuration runtimeClasspath --write-locks
./gradlew :app:dependencies --configuration testRuntimeClasspath --write-locks
~~~

Gradle tạo/cập nhật `gradle.lockfile` tại project tương ứng. Review và commit lockfile cùng các thay đổi trong TOML/BOM/constraints. Khi nâng phiên bản có chủ đích, cập nhật lock state và review diff trước khi merge.

Locking hiệu quả với việc kiểm soát version đã resolve; nó **không chứng minh nội dung artifact đáng tin**. Tránh dùng `-SNAPSHOT` hoặc version thay đổi nội dung dưới cùng một GAV cho release cần tái lập, vì lock version không tự khóa bytes của artifact động.

## 11. Gắn quản lý version với CI/CD và bảo mật nguồn gốc

Để một ứng dụng hoặc thư viện JVM sử dụng dependency có nguồn gốc rõ ràng:

- Chỉ cấu hình repository được tổ chức phê duyệt, như Maven Central hoặc proxy nội bộ được quản lý.
- Ưu tiên phiên bản release cố định; thận trọng với `1.+`, `latest.release` và `-SNAPSHOT` trong pipeline release.
- Mỗi lần đổi BOM, catalog hoặc constraint, chạy lại dependency report và kiểm thử tương thích.
- Cân nhắc dependency locking để so sánh graph giữa máy phát triển và CI.
- Dùng **Gradle dependency verification** để xác minh checksum/chữ ký theo chính sách; tệp cấu hình nằm ở `gradle/verification-metadata.xml`.
- Với thư viện publish lên Maven Central, kiểm chứng POM, Gradle Module Metadata nếu có, namespace, chữ ký và danh sách artifact, rồi thử tiêu thụ bằng Maven lẫn Gradle.

Ví dụ lệnh tạo metadata kiểm tra checksum để review trong một project thật:

~~~bash
./gradlew :app:dependencies --configuration runtimeClasspath --write-verification-metadata sha256
~~~

Lệnh trên minh họa một task thực sự resolve dependency của `:app` để sinh metadata; hãy điều chỉnh tên module và configuration theo dự án. Metadata được sinh cần được đối chiếu với nguồn tin cậy trước khi commit. **Checksum** chứng minh bytes khớp với giá trị được ghi, không tự chứng minh danh tính nhà phát hành. **Chữ ký** chỉ có giá trị xác thực tác giả khi khóa công khai được tin cậy.

Quy trình CI có thể tổ chức:

~~~mermaid
flowchart LR
    CHANGE["Sửa catalog/BOM/constraint"] --> RESOLVE["Resolve bằng repository được duyệt"]
    RESOLVE --> REPORT["Xem dependency graph/lockfile"]
    REPORT --> VERIFY["Kiểm tra integrity nếu áp dụng"]
    VERIFY --> TEST["Compile/test/integration test"]
    TEST --> REVIEW["Review diff và phát hành"]
~~~

Nếu CI resolve ra phiên bản khác máy cá nhân, cần kiểm tra Gradle Wrapper version, cấu hình repository/mirror, lock state, metadata cache và các cấu hình cụ thể trước khi sửa BOM.

## 12. Những lỗi thường gặp

| Triệu chứng | Nguyên nhân khả dĩ | Hướng xử lý |
| --- | --- | --- |
| Catalog ghi `2.0.13` nhưng Gradle chọn bản khác | Alias chỉ tạo request; conflict hoặc platform thay đổi selected version | `dependencyInsight` và xem constraints |
| Không tìm thấy dependency dù GAV đúng | Sai repository, proxy, mạng hoặc phiên bản chưa publish | Đối chiếu Maven Central POM/JAR và cấu hình `repositories` |
| Import BOM nhưng Gradle tìm JAR của BOM | Thiếu `platform(...)` | Import BOM với modifier thích hợp |
| Có BOM nhưng module JUnit không xuất hiện | BOM không tự thêm module | Khai báo `testImplementation` hoặc `testRuntimeOnly` |
| Thêm constraint nhưng JAR không xuất hiện | Constraint không thêm dependency | Kiểm tra đường phụ thuộc trực tiếp/bắc cầu |
| `strictly` làm fail resolution | Yêu cầu phiên bản không thể cùng thỏa mãn | Kiểm tra graph, release notes, điều chỉnh policy |
| Không nhận `libs.x.y` | Alias TOML sai hoặc accessor lồng nhau khác dự kiến | Kiểm tra file, alias, Gradle sync |
| Test và runtime dùng version khác nhau | Khác configuration và phạm vi platform | So sánh hai dependency tree |
| Maven consumer không thấy constraint Gradle | Metadata Gradle không biểu diễn đầy đủ bằng POM | Kiểm tra POM và cân nhắc xuất bản BOM |
| Build đổi version dù TOML không đổi | Dynamic/transitive dependency hoặc thiếu lock state | Kiểm tra graph thực tế và locking |
| Version được chọn nhưng runtime lỗi API | Không tương thích nhị phân/thiếu implementation | Kiểm tra classpath, API, integration test |

## 13. Chọn phương pháp theo tình huống

**Version catalog** phù hợp khi có nhiều module lặp lại GAV và bạn cần một nguồn khai báo dễ review. **Platform/BOM** phù hợp khi cần phối hợp phiên bản của một nhóm thư viện hoặc dùng chính sách đã được nhà phát hành kiểm thử. **Constraints** phù hợp khi cần giới hạn phiên bản của một module riêng, đặc biệt là dependency bắc cầu, mà không muốn kéo nó vào graph như dependency trực tiếp.

Đối với một ứng dụng cần tái lập build, hãy kết hợp **locking** với các cơ chế trên. Với yêu cầu nguồn gốc artifact, cần thêm **dependency verification** cùng kiểm soát repository. Chọn bộ công cụ dựa trên trách nhiệm của từng lớp, thay vì kỳ vọng một tệp TOML giải quyết toàn bộ vấn đề dependency.

## 14. Bài tập tự thực hành

1. Trong một ứng dụng Java, khai báo `org.apache.httpcomponents:httpclient:4.5.13`. Chạy `dependencies` và `dependencyInsight` để xác định phiên bản `commons-codec` thực tế. Thêm constraint, ghi nhận sự thay đổi và giải thích vì sao constraint không tự thêm module.
2. Import `org.junit:junit-bom:5.10.0` qua `platform(...)`, khai báo `junit-jupiter` và `junit-platform-launcher` không kèm version. Kiểm tra `testRuntimeClasspath`.
3. Chuyển các dependency trong `build.gradle.kts` sang `gradle/libs.versions.toml`, dùng ít nhất một `version.ref`. Chứng minh rằng catalog là nguồn khai báo, không phải cơ chế khóa graph.
4. Tạo module `java-platform` với constraints cho SLF4J và Guava; cho hai module ứng dụng import platform. So sánh dependency tree trước và sau khi đổi version constraint trong platform.
5. Tạo một xung đột `strictly` có chủ đích, đọc lỗi và đề xuất phương án sửa dựa trên yêu cầu tương thích.
6. Thiết kế quy trình CI kiểm tra dependency graph, lockfile, checksum và metadata của một thư viện dự định phát hành lên Maven Central. Giải thích giới hạn của từng loại bằng chứng.

## Tài liệu tham khảo

- Gradle — [Platforms](https://docs.gradle.org/current/userguide/platforms.html): sử dụng BOM, `platform`, `enforcedPlatform` và tạo Java platform.
- Gradle — [Declaring Dependency Constraints](https://docs.gradle.org/current/userguide/dependency_constraints.html): constraints, rich versions, truyền ràng buộc qua metadata.
- Gradle — [Version Catalogs](https://docs.gradle.org/current/userguide/version_catalogs.html): TOML, type-safe aliases, bundles và giới hạn.
- Gradle — [Using Catalogs with Platforms](https://docs.gradle.org/current/userguide/centralizing_catalog_platform.html): phân biệt vai trò catalog và platform.
- Gradle — [Locking Versions](https://docs.gradle.org/current/userguide/dependency_locking.html): tạo và duy trì lock state.
- Gradle — [Securing Dependencies](https://docs.gradle.org/current/userguide/dependency_verification.html): checksum/chữ ký và verification metadata.
- Gradle — [Viewing and Debugging Dependencies](https://docs.gradle.org/current/userguide/viewing_debugging_dependencies.html): `dependencies` và `dependencyInsight`.
- Sonatype — [Consume Maven Central](https://central.sonatype.org/consume/): truy cập artifact và repository chính thức.

