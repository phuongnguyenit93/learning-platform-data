# Kiểm chứng thư viện đã xuất bản từ một dự án sử dụng độc lập

## Mục tiêu bài học

Một pipeline Gradle báo `BUILD SUCCESSFUL`, hoặc Sonatype Nexus Repository hiển thị JAR trong **Browse**, chưa chứng minh rằng **một dự án khác** có thể sử dụng thư viện đó. Bản publish có thể thiếu POM, sai tọa độ, thiếu Gradle Module Metadata, mất dependency bắc cầu, chỉ có trong cache của người tạo, hoặc không tải được bằng quyền đọc của consumer.

Trong chương **Gradle** của module vận hành Sonatype Nexus Repository, bài này xây một phép thử **consumer độc lập**: thư viện được build và publish bằng Gradle sang Maven hosted trên Nexus; một dự án Gradle hoàn toàn tách biệt sẽ lấy chính phiên bản đã publish qua Maven group, biên dịch, thực thi chức năng thật và xác minh dependency graph, metadata, checksum, quyền truy cập cùng khả năng lặp lại trên CI.

Sau khi hoàn thành, bạn có thể:

- Xác định **định danh phát hành** bằng `groupId:artifactId:version` và URL của JAR/POM/`.module`.
- Tạo consumer Gradle **không** dùng `project(...)`, `includeBuild(...)`, `mavenLocal()`, file JAR cục bộ hoặc cache ấm của nhà phát triển.
- Cấu hình repository chỉ đọc trong `settings.gradle(.kts)`, dùng tài khoản/token giới hạn quyền.
- Kiểm chứng thư viện bằng **compile + run + dependency graph** và cả `api`/transitive dependencies.
- Phân biệt "publish thành công", "có artifact", "consumer resolve được", "chạy đúng" và "có thể triển khai lại cùng nội dung".
- Thiết kế smoke test ở CI và quy trình chẩn đoán lỗi `401/403/404`, metadata, variant, bytecode và cache.

> **Phạm vi:** Nexus Repository 3.x cung cấp Maven hosted/proxy/group; Gradle hiện đại với `java-library`, `maven-publish` và `application`. Các tọa độ, hostname và version dưới đây là dữ liệu giả lập có thể thay bằng thông tin của doanh nghiệp. Mục tiêu chính là **thử nghiệm độc lập**, không phải viết lại cấu hình publish cho mọi dự án.

## 1. Vì sao phải kiểm chứng từ dự án độc lập?

Một build đa module có thể thành công nhờ những điều kiện không tồn tại ở consumer bên ngoài:

- Gradle resolve `project(":billing-sdk")` trực tiếp từ source/class output, không đi qua Nexus.
- Developer dùng `mavenLocal()` nên tải bản đã `publishToMavenLocal`, dù bản trên Nexus chưa tồn tại.
- Runner có cache `~/.gradle/caches`, che giấu lỗi quyền, metadata hoặc proxy upstream.
- CI publish JAR nhưng quên publish POM/dependencies, khiến ứng dụng khác biên dịch được một phần rồi lỗi runtime.
- Consumer có quyền admin vô tình tải được package mà tài khoản production không được đọc.
- Cùng version đã bị ghi đè, khiến consumer dùng binary khác bản đã kiểm thử.

Vì vậy hãy tách rõ năm tầng nghiệm thu:

| Tầng | Điều cần chứng minh | Phép thử thích hợp |
|---|---|---|
| **Tạo gói** | Gradle tạo được JAR và metadata publication | Build/test và task `generatePomFileFor...`/`publish...` |
| **Lưu trữ** | Nexus hosted thực sự chứa đúng version và file cần thiết | Browse/API và HTTP GET vào hosted |
| **Phân phối** | Consumer đọc được qua group/endpoint thực tế và service account chỉ đọc | Resolve từ runner/cache riêng |
| **Tương thích** | Public API, transitive deps, variants hoạt động | Consumer `compileJava`, `run`, kiểm tra graph |
| **Tính toàn vẹn & tái lập** | Bản tải đúng bytes đã chấp thuận, không đổi khi tái sử dụng | SHA-256, Gradle verification, kiểm tra version/metadata và CI repeat |

Chỉ khi các tầng được kiểm chứng bằng **cấu hình và quyền giống consumer thực tế**, thư viện mới nên được tuyên bố đủ điều kiện chia sẻ.

## 2. Luồng publish → consume qua Nexus

Giả sử công ty có thư viện Java **billing-sdk** thuộc nhóm Payments và một ứng dụng **invoice-consumer** do nhóm khác sở hữu.

~~~mermaid
flowchart LR
    subgraph Producer["Dự án A: billing-sdk"]
      Code["Source + build.gradle.kts"]
      Test["Gradle test / jar"]
      Pub["maven-publish"]
      Code --> Test --> Pub
    end
    subgraph Nexus["Sonatype Nexus Repository"]
      Host["maven-releases (hosted)"]
      Group["maven-public (group đọc)"]
      Proxy["maven-central-proxy"]
      Host --> Group
      Proxy --> Group
    end
    subgraph Consumer["Dự án B: invoice-consumer"]
      Settings["settings.gradle.kts: Nexus URL"]
      Resolve["Gradle resolve dependency"]
      Run["compile / run / verify"]
      Settings --> Resolve --> Run
    end
    Pub -->|"Write credential, publish version 1.4.0"| Host
    Group -->|"Read-only credential"| Resolve
    Proxy --> External["Maven Central upstream"]
~~~

**Chú ý:** Mũi tên từ proxy lên upstream là luồng lấy gói ngoài, không phải consumer truy cập Internet trực tiếp. `maven-public` cần chứa `maven-releases` và nguồn chứa các transitive dependencies. Không mặc định một group luôn chứa tất cả repository cần thiết; thành viên và thứ tự do đội quản trị Nexus cấu hình.

### Hợp đồng tích hợp

| Thuộc tính | Giá trị minh họa |
|---|---|
| Library coordinates | `com.acme.billing:billing-sdk:1.4.0` |
| Producer source | Repository Git A: `billing-sdk` |
| Publish destination | `https://nexus.example.org/repository/maven-releases/` |
| Consumer read endpoint | `https://nexus.example.org/repository/maven-public/` |
| Expected main artifact | `billing-sdk-1.4.0.jar` |
| Expected descriptors | `billing-sdk-1.4.0.pom`, thường có `billing-sdk-1.4.0.module` |
| Required transitive API dependency | `org.apache.commons:commons-lang3:3.17.0` |
| Consumer result | In ra `CONSUMER_OK INV-1042/VND` |
| CI identity | Producer có quyền publish hosted; consumer chỉ có quyền đọc group |
| Release policy | Không ghi đè `1.4.0`, ghi lại SHA-256 và commit tạo bản phát hành |

Thư viện **không cần** có thật ở hostname ví dụ; người học phải thay giá trị theo môi trường Nexus đang sử dụng.

## 3. Tạo publication minh họa trong dự án thư viện

Phần này mô tả đủ dữ kiện để hiểu producer, nhưng **nghiệm thu chính nằm ở dự án B**. Nếu thư viện của tổ chức đã publish, có thể bỏ qua khâu tạo thư viện và chỉ dùng tọa độ/bằng chứng từ release owner.

### 3.1. Producer Java library và metadata công bố

Giả định cấu trúc:

~~~text
billing-sdk/                       # Git repository A
├── settings.gradle.kts
├── build.gradle.kts
├── gradlew / gradlew.bat
└── src/main/java/com/acme/billing/BillingFormatter.java
~~~

`settings.gradle.kts`:

~~~kotlin
rootProject.name = "billing-sdk"
~~~

`build.gradle.kts`:

~~~kotlin
plugins {
    `java-library`
    `maven-publish`
}

group = "com.acme.billing"
version = "1.4.0"

dependencies {
    // Pair xuất hiện trong public method của BillingFormatter.
    api("org.apache.commons:commons-lang3:3.17.0")
}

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

Ví dụ producer có nguồn lớp Java:

~~~java
package com.acme.billing;

import org.apache.commons.lang3.tuple.Pair;

public final class BillingFormatter {
    private BillingFormatter() {}

    public static Pair<String, String> invoice(String code, String currency) {
        return Pair.of(code, currency);
    }
}
~~~

Lựa chọn `api(...)` ở đây **có chủ đích**: `Pair` xuất hiện trong chữ ký public method, nên consumer phải nhìn thấy `commons-lang3` trên **compileClasspath**. Nếu producer ghi nhầm `implementation` cho dependency lộ ra từ public API, bản publish có thể khiến consumer bị lỗi biên dịch. Với thư viện thông thường, ưu tiên `implementation` cho dependency chỉ dùng bên trong.

Thực tế, producer còn cần cấu hình Java toolchain, test, định dạng release và chính sách an ninh. Ví dụ tập trung vào publication và hợp đồng sử dụng, không đại diện một quy trình release hoàn chỉnh.

### 3.2. Publish vào hosted và ghi lại bằng chứng

Trước khi chạy, xác nhận `maven-releases` là **Maven 2 hosted**, chấp nhận release và có quyền publish theo đúng service account. Nexus Maven group thường dành cho đọc; **không upload vào group** khi chỉ cần cơ chế Maven hosted chuẩn.

Trong job release được bảo vệ:

~~~bash
# Biến ORG_GRADLE_PROJECT_* được cấp từ secret store của CI:
# ORG_GRADLE_PROJECT_nexusPublishUser
# ORG_GRADLE_PROJECT_nexusPublishPassword

./gradlew --no-daemon clean build publish
~~~

Lệnh được mô tả, **không chạy** trong bài học này. `publish` thuộc `maven-publish`; với publication `mavenJava` và repository `nexusReleases`, Gradle tạo task publish tương ứng. Phải đọc log xác nhận **upload tới URL hosted**, không nhầm với `publishToMavenLocal`.

Lưu thông tin bàn giao từ Producer A cho Consumer B:

1. Tọa độ chính xác `com.acme.billing:billing-sdk:1.4.0`.
2. URL **đọc** được cấp cho consumer (Maven group), không chỉ URL upload.
3. Commit/tag của bản release, phiên bản Gradle/JDK, thời điểm publish và ID job.
4. SHA-256 của JAR, cùng POM và Gradle Module Metadata (`.module`) nếu được xuất bản.
5. Phiên bản Java tối thiểu, public API cần test, danh sách transitive dependencies và hạn mức truy cập.
6. Chính sách retention/immutability để CI có thể tải lại đúng phiên bản trong tương lai.

## 4. Kiểm tra artifact trên Nexus trước khi tạo consumer

### 4.1. Tính URL từ GAV

Maven layout biến dấu chấm trong groupId thành dấu `/`:

~~~text
com.acme.billing
  → com/acme/billing

Repository base:
https://nexus.example.org/repository/maven-public/

Expected paths:
com/acme/billing/billing-sdk/1.4.0/billing-sdk-1.4.0.pom
com/acme/billing/billing-sdk/1.4.0/billing-sdk-1.4.0.jar
com/acme/billing/billing-sdk/1.4.0/billing-sdk-1.4.0.module
~~~

Kết hợp base URL với từng path để GET. Với một publication Gradle chuẩn tạo từ Java component, `.module` thường được publish **cùng POM**. Nhưng có thể nó bị tắt theo cấu hình task, do legacy tool không hỗ trợ hoặc do lỗi publish; **không khẳng định mọi Maven artifact đều phải có `.module`**. Nếu muốn giữ metadata dành riêng cho Gradle, xem phần dưới.

### 4.2. Kiểm tra POM, JAR và Gradle Module Metadata

Mở **Browse** trong Nexus rồi chọn `maven-releases` để xem path, hoặc thử download qua group bằng tài khoản chỉ đọc. Một ví dụ không chứa secret:

~~~bash
BASE="https://nexus.example.org/repository/maven-public"
GAV_PATH="com/acme/billing/billing-sdk/1.4.0"

# Nếu endpoint public-read, có thể thử không có credentials.
curl -fsS -o billing-sdk-1.4.0.pom \
  "$BASE/$GAV_PATH/billing-sdk-1.4.0.pom"

curl -fsS -o billing-sdk-1.4.0.jar \
  "$BASE/$GAV_PATH/billing-sdk-1.4.0.jar"

# Tệp .module có thể vắng mặt nếu publication không phát hành.
curl -fsS -o billing-sdk-1.4.0.module \
  "$BASE/$GAV_PATH/billing-sdk-1.4.0.module"
~~~

**Nếu Nexus private:** không chạy nguyên văn mà thiếu credential. Dùng account **read-only**, CLI hỗ trợ token từ secret store, và tránh lộ mật khẩu trong lịch sử shell, URL hoặc logs. Không ghi trực tiếp token vào ví dụ hoặc repository. Các tệp được tải bằng `curl` chỉ phục vụ kiểm tra; Gradle consumer bên dưới phải tự resolve qua endpoint thật để tránh phụ thuộc artifact tải sẵn.

Trong POM, đối chiếu `groupId`, `artifactId`, `version` và dependency:

~~~xml
<!-- Đoạn trích minh họa từ POM, không phải toàn bộ nội dung XML -->
<groupId>com.acme.billing</groupId>
<artifactId>billing-sdk</artifactId>
<version>1.4.0</version>
<dependencies>
  <dependency>
    <groupId>org.apache.commons</groupId>
    <artifactId>commons-lang3</artifactId>
    <version>3.17.0</version>
    <scope>compile</scope>
  </dependency>
</dependencies>
~~~

Vì thư viện dùng `java-library` và khai báo `api`, POM sinh ra thể hiện dependency API bằng Maven `compile` scope; với `implementation`, dependency thường được publish sang `runtime` scope. Nội dung chi tiết có thể bị thay đổi bởi version mapping, BOM, custom POM và publication settings; **hãy đọc POM thực tế** thay vì tự suy nó giống y ví dụ.

`billing-sdk-1.4.0.module` là **Gradle Module Metadata**, thông thường chứa các variant `apiElements`, `runtimeElements` và dependency theo variant. Gradle có thể dùng metadata này để chọn classpath chính xác hơn cách chỉ đọc POM. Bản `.module` **không thay** POM; hai định dạng thường cùng tồn tại để Gradle và Maven đều có thể tiêu thụ thư viện.

### 4.3. Đừng kết luận chỉ từ kết quả Browse

| Quan sát | Kết luận có thể rút ra | Điều còn chưa được chứng minh |
|---|---|---|
| Nexus Browse có JAR | Asset đã được ghi nhận tại repo đang xem | Consumer có quyền download qua group và chạy được |
| GET POM trả 200 | POM sẵn tại endpoint được thử | Nội dung transitive dependency và JAR có đúng không |
| GET JAR trả 200 | Binary đã được trả qua endpoint thử | Bytecode/JDK/public API có tương thích không |
| GET `.module` trả 200 | Gradle Module Metadata hiện hữu | Variant đã mô tả đúng mọi consumer target chưa |
| Dự án A `build` pass | Thư viện biên dịch/test thành công ở producer | POM/metadata/publish/consumer độc lập có hoạt động không |
| CI A `publish` pass | Client báo upload thành công | Nexus group đã có member, consumer read-only đủ quyền chưa |

Cần tiếp tục với **dự án B độc lập**.

## 5. Tạo dự án tiêu thụ hoàn toàn tách biệt

### 5.1. Chống các “lối tắt” làm sai kết quả

Đặt consumer trong **một repository Git hoặc thư mục không nằm trong build composite/multi-project của producer**:

~~~text
workspace/
├── billing-sdk/               # Source producer A
└── invoice-consumer/          # Source consumer B, build độc lập
    ├── settings.gradle.kts
    ├── build.gradle.kts
    ├── gradlew / gradlew.bat
    ├── gradle/wrapper/...
    └── src/main/java/com/acme/consumer/Main.java
~~~

Consumer **không** sử dụng:

- `implementation(project(":billing-sdk"))` (đây là dependency trong cùng build).
- `includeBuild("../billing-sdk")` hoặc dependency substitution trỏ vào source producer.
- `mavenLocal()`, `flatDir`, `files("../billing-sdk/build/libs/...")`, hoặc classpath tự trỏ đến JAR vừa build.
- Maven/Gradle cache của producer hay cache global đã có sẵn artifact cần kiểm chứng.
- Credential của tài khoản publish/administrator khi chỉ cần quyền đọc.

Nếu ứng dụng thật có dùng composite builds hoặc `buildSrc`, hãy tạo một **test consumer độc lập** chuyên để xác minh artifact đã xuất bản. Không thay đổi kiến trúc dự án thật chỉ nhằm làm được phép thử.

### 5.2. settings.gradle.kts: chỉ cho phép nguồn đã duyệt

~~~kotlin
pluginManagement {
    // Với ví dụ dùng plugin "application" tích hợp Gradle thì không cần
    // repository plugin ngoài. Dự án thật dùng plugin bên thứ ba cần
    // cấu hình Nexus Maven group cho plugin marker/implementation.
    repositories {
        maven {
            url = uri("https://nexus.example.org/repository/gradle-plugins/")
        }
    }
}

dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)

    repositories {
        maven {
            name = "nexusReadOnly"
            url = uri("https://nexus.example.org/repository/maven-public/")
            credentials {
                username = providers.gradleProperty("nexusReadUser").orNull
                password = providers.gradleProperty("nexusReadPassword").orNull
            }
        }
    }
}

rootProject.name = "invoice-consumer"
~~~

Hai điểm cần xác nhận:

1. `maven-public` là Maven **group**, có member `maven-releases` và proxy chứa `commons-lang3`. Một lần resolve có thể cần nhiều gói ngoài cùng JAR nội bộ.
2. Nếu Nexus cho phép anonymous read, có thể **bỏ khối credentials** hoàn toàn; nếu yêu cầu auth thì cung cấp từ Gradle properties/CI secret store. Việc dùng `.orNull` chỉ nhằm minh họa truy xuất cấu hình — không đảm bảo server sẽ chấp nhận credential rỗng.

`RepositoriesMode.FAIL_ON_PROJECT_REPOS` ngăn các subproject/plugin thêm **project dependency repositories** khác; nó **không thay thế** kiểm soát `pluginManagement`, `buildscript.repositories`, init scripts, Gradle Wrapper distribution URL hoặc egress mạng. Trên production, chính sách toàn tổ chức cần bao phủ các đường ngoài đó.

Nếu dự án không dùng external plugin, có thể lược bỏ hẳn `pluginManagement` trong ví dụ consumer đơn giản. Nếu có, vị trí khối này phải hợp lệ ở đầu settings theo hướng dẫn Gradle.

### 5.3. build.gradle.kts: dùng tọa độ đã publish

~~~kotlin
plugins {
    application
}

dependencies {
    implementation("com.acme.billing:billing-sdk:1.4.0")
}

application {
    mainClass.set("com.acme.consumer.Main")
}
~~~

Không khai báo `repositories { ... }` ở đây vì settings đã quản lý tập trung. Và **không thêm trực tiếp `org.apache.commons:commons-lang3`**: bài kiểm chứng muốn chứng minh `commons-lang3` được truyền qua **metadata của thư viện** (do producer công bố là `api`).

### 5.4. Java consumer thật sự gọi API được publish

Tạo `src/main/java/com/acme/consumer/Main.java`:

~~~java
package com.acme.consumer;

import com.acme.billing.BillingFormatter;
import org.apache.commons.lang3.tuple.Pair;

public final class Main {
    public static void main(String[] args) {
        Pair<String, String> result =
                BillingFormatter.invoice("INV-1042", "VND");

        if (!"INV-1042".equals(result.getLeft())
                || !"VND".equals(result.getRight())) {
            throw new IllegalStateException("Unexpected library result");
        }

        System.out.println("CONSUMER_OK "
                + result.getLeft() + "/" + result.getRight());
    }
}
~~~

Nếu project B biên dịch được khi **không khai báo `commons-lang3` trực tiếp**, nghĩa là API dependency đã được truyền qua metadata được Gradle resolve (và namespace `Pair` có trên compile classpath). Nếu chạy được và in:

~~~text
CONSUMER_OK INV-1042/VND
~~~

thì đã có bằng chứng kết nối public API và runtime dependency của một bản thư viện đã xuất bản. Đó vẫn chưa phải bằng chứng đầy đủ về tương thích ngược, tính toàn vẹn hay mọi môi trường sản xuất.

### 5.5. Phiên bản Groovy DSL tương đương

Nếu consumer dùng Groovy, đặt trong `settings.gradle`:

~~~groovy
dependencyResolutionManagement {
    repositoriesMode = RepositoriesMode.FAIL_ON_PROJECT_REPOS
    repositories {
        maven {
            name = 'nexusReadOnly'
            url = uri('https://nexus.example.org/repository/maven-public/')
            credentials {
                username = providers.gradleProperty('nexusReadUser').orNull
                password = providers.gradleProperty('nexusReadPassword').orNull
            }
        }
    }
}

rootProject.name = 'invoice-consumer'
~~~

Và `build.gradle`:

~~~groovy
plugins {
    id 'application'
}

dependencies {
    implementation 'com.acme.billing:billing-sdk:1.4.0'
}

application {
    mainClass = 'com.acme.consumer.Main'
}
~~~

Chọn **một DSL** và dùng nhất quán. Không giữ cả `settings.gradle` lẫn `settings.gradle.kts` và kỳ vọng Gradle kết hợp chúng.

## 6. Chạy consumer bằng môi trường và danh tính độc lập

### 6.1. Tạo/chuẩn bị Gradle Wrapper

Giả định consumer có Gradle Wrapper (`gradlew`, `gradlew.bat`, `gradle/wrapper/gradle-wrapper.jar`, `gradle-wrapper.properties`) đã được quản lý trong Git. Nếu đây là dự án mới, dùng Gradle phù hợp để tạo Wrapper theo hướng dẫn chính thức trước khi thử; không chép wrapper JAR tùy tiện từ nguồn lạ.

**Lưu ý:** URL `distributionUrl` của Wrapper tải **Gradle distribution** theo cơ chế riêng, **không đi qua** `dependencyResolutionManagement`. Trong mạng hạn chế, phải chuẩn bị distribution hợp lệ hoặc cấu hình mirror được phê duyệt. Lỗi tải Gradle Wrapper **chưa phải lỗi** Maven repository của Nexus.

### 6.2. Truyền quyền đọc qua CI

Ví dụ các biến môi trường **do CI secret store cấp**, không ghi giá trị thật vào script hay Git:

~~~text
ORG_GRADLE_PROJECT_nexusReadUser       = (CI read-only username)
ORG_GRADLE_PROJECT_nexusReadPassword   = (CI read-only token)
~~~

Gradle đọc `ORG_GRADLE_PROJECT_...` thành project properties. Có thể dùng `~/.gradle/gradle.properties` trên máy developer, nhưng tệp chứa secret phải được bảo vệ và **không commit**. Không dùng `--info`/`--debug` để in cả môi trường hoặc log URL kèm thông tin xác thực; chỉ chia sẻ log đã che secret.

Đường đi của danh tính:

~~~mermaid
sequenceDiagram
    participant CI as Consumer CI
    participant Gradle as Gradle consumer
    participant Nexus as Nexus Maven group
    participant Hosted as Nexus Maven hosted
    participant Proxy as Nexus Maven proxy
    CI->>Gradle: Chạy Wrapper + read-only credentials
    Gradle->>Nexus: Resolve billing-sdk:1.4.0
    Nexus->>Hosted: Tìm POM/JAR/.module nội bộ
    Hosted-->>Gradle: Metadata + binary qua group
    Gradle->>Nexus: Resolve commons-lang3:3.17.0
    Nexus->>Proxy: Tìm dependency upstream/cache
    Proxy-->>Gradle: POM/JAR qua group
    Gradle->>Gradle: compileJava / run
    Gradle-->>CI: CONSUMER_OK hoặc lỗi
~~~

Sơ đồ mô tả trách nhiệm logic; các request thực tế có thể được phục vụ từ cache ở những điểm khác nhau.

### 6.3. Chạy với cache Gradle riêng

Một phép thử đáng tin cậy nên được chạy trên runner riêng hoặc dùng một `GRADLE_USER_HOME` mới, không chia sẻ cache với thư viện:

~~~bash
# Ví dụ shell Unix, thực thi trong thư mục invoice-consumer.
# Nên dùng đường dẫn cache tạm trong CI do runner quản lý.
export GRADLE_USER_HOME="$(mktemp -d)"

./gradlew --no-daemon --version
./gradlew --no-daemon clean run
~~~

Trên Windows, dùng `gradlew.bat` và biến môi trường tương ứng, hoặc chạy trong runner Windows có sandbox riêng. Đối với runner không có mạng tải Wrapper distribution, tải bản Wrapper đã được kiểm chứng vào môi trường theo chính sách; tuyệt đối không lách bằng cách đưa JAR của producer vào classpath consumer.

**Tiêu chí PASS cốt lõi:** Từ consumer độc lập, build có thể resolve `billing-sdk:1.4.0` qua Nexus bằng quyền đọc, biên dịch được API và chạy ra `CONSUMER_OK INV-1042/VND`. Nếu chỉ chạy `./gradlew dependencies` mà không compile/run, chưa kiểm tra hết runtime.

## 7. Kiểm tra dependency graph, metadata và variant

### 7.1. Xem dependency được chọn ở compile và runtime

Trong consumer:

~~~bash
./gradlew --no-daemon dependencies --configuration compileClasspath
./gradlew --no-daemon dependencies --configuration runtimeClasspath

./gradlew --no-daemon dependencyInsight \
  --configuration compileClasspath \
  --dependency billing-sdk

./gradlew --no-daemon dependencyInsight \
  --configuration compileClasspath \
  --dependency commons-lang3
~~~

Những thông tin cần ghi:

- Gradle resolve đúng `com.acme.billing:billing-sdk:1.4.0`, không có ký hiệu chọn version khác do conflict.
- `commons-lang3:3.17.0` xuất hiện trên `compileClasspath` và `runtimeClasspath` theo lời hứa API của producer, trừ khi consumer đặt dependency constraints/platform làm chọn version khác; nếu khác, phải giải thích rõ.
- Log/provenance chỉ ra metadata được lấy qua endpoint group Nexus, không phải `mavenLocal` hoặc file path.
- Không có missing dependency, variant mismatch hay classpath error.

Gradle có thể chọn phiên bản transitive cao hơn theo conflict resolution. Vì vậy ví dụ kỳ vọng `3.17.0` chỉ chắc khi không có constraint khác; hãy ghi lại **selected version** và giải thích resolution reason, không kết luận sai ngay khi phiên bản chọn khác version khai báo.

### 7.2. Sự khác biệt giữa POM và .module

| Nội dung | POM của Maven | Gradle Module Metadata |
|---|---|---|
| Tọa độ | Có `groupId`, `artifactId`, `version` | Có component identity |
| Dependencies | Maven scopes như `compile`, `runtime` | Dependency theo từng variant |
| Thuộc tính variant | Hạn chế | Hỗ trợ attributes, capabilities, rich constraints |
| Công cụ tiêu thụ | Maven và nhiều công cụ khác | Gradle và các consumer hỗ trợ định dạng |
| Lợi ích nghiệm thu | Bảo đảm tương thích Maven cơ bản | Phát hiện bất thường ở việc chọn variant cho Gradle |

Với publication chuẩn của `maven-publish`, Gradle thường xuất bản `.module` song song với POM. POM có thể có dấu chỉ dẫn rằng Gradle Module Metadata tồn tại, và Gradle consumer thường ưu tiên metadata này khi có. Nếu chỉ có POM, Gradle vẫn có thể dùng Maven metadata để suy variant, nhưng một số tính năng dành riêng cho Gradle không còn được mô tả đầy đủ.

Khi cùng một GAV tiêu thụ bởi cả Maven và Gradle, cần thử **ít nhất một client cho mỗi hệ sinh thái** nếu có yêu cầu tương thích chéo. Bài này tập trung Gradle consumer độc lập.

### 7.3. Kiểm chứng API vs implementation

Giả sử producer thay:

~~~kotlin
dependencies {
    // Sai với ví dụ này nếu Pair vẫn nằm trong public method signature:
    implementation("org.apache.commons:commons-lang3:3.17.0")
}
~~~

Khi đó, trong dự án consumer, `Pair` có thể không nằm trên `compileClasspath` (do implementation dependency không được xuất bản như API); `compileJava` có thể báo thiếu type. Đây là lỗi **thiết kế public API/publication**, không phải lỗi kho Nexus nếu POM/.module phản ánh chính xác những gì producer khai báo.

Ngược lại, một dependency được sử dụng chỉ trong phần nội bộ thư viện nên ở `implementation` để tránh rò rỉ không cần thiết vào API consumer. Bằng thử nghiệm consumer, người làm thư viện mới xác minh được hợp đồng hai bên, thay vì chỉ nhìn kết quả compile của producer.

### 7.4. Binary/JDK compatibility

Nếu producer biên dịch bytecode bằng JDK cao hơn runtime consumer, có thể gặp `UnsupportedClassVersionError`; nếu Gradle Java variant metadata không tương thích, quá trình resolve có thể báo **No matching variant** trước cả lúc chạy.

Do đó biên bản nghiệm thu phải lưu: **JDK target/toolchain của producer, Gradle/JDK của consumer và môi trường runtime dự kiến**. Không chỉ kiểm tra trên máy producer. Nếu thư viện hỗ trợ Java 17, thử một consumer chạy Java 17 thật, thay vì build mọi thứ trên Java 21 rồi suy có tương thích ngược.

## 8. Kiểm chứng tính toàn vẹn và tính lặp lại

### 8.1. Bản release phải có định danh ổn định

Phiên bản `1.4.0` chỉ thực sự ổn định khi repository **không cho ghi đè tùy ý**. Một bản Maven SNAPSHOT có thể thay đổi theo thời gian và metadata timestamp; phù hợp integration nhưng không nên dùng làm bằng chứng bất biến cho phát hành production.

Một quy trình nên ghi:

- GAV, JAR/POM/`.module` tương ứng và SHA-256 của binary.
- Commit/tag, build ID, người phê duyệt và trạng thái test/scan.
- Repository hosted lưu bản gốc và group consumer sử dụng.
- Lịch retention/backup bảo đảm artifact còn tồn tại khi cần rollback.

Nếu consumer lặp lại sau một tháng tải được **cùng version** nhưng SHA-256 khác, phải coi là sự kiện cần điều tra (overwrite, corruption, nguồn resolve khác hoặc publication mới) chứ không mặc định hợp lệ.

### 8.2. Gradle dependency verification

Gradle hỗ trợ `gradle/verification-metadata.xml` để kiểm tra SHA-256 và/hoặc chữ ký của artifact, POM và `.module`. Với consumer đã kiểm chứng nguồn tin cậy, có thể tạo baseline:

~~~bash
# Chạy tại project consumer sau khi đã xác minh nguồn artifact.
./gradlew --write-verification-metadata sha256 help
~~~

**Cảnh báo:** Tạo file checksum tự động sẽ chấp nhận đúng **những bytes đang được server trả về lúc đó**. Nếu gói đã bị đánh tráo, thao tác bootstrap cũng ghi nhận checksum độc hại. Phải **review** kết quả, so checksum với nguồn release đáng tin cậy/đường độc lập và quản lý file trong Git. Đừng chỉ tạo rồi coi là chứng chỉ bảo mật.

Trong chế độ verification nghiêm ngặt, thay artifact hoặc metadata đã pin bằng nội dung khác có thể làm build fail; điều này giúp phát hiện thay đổi không mong muốn. Với SNAPSHOT/changing modules, hashes có thể đổi sau lần publish mới và cần một chính sách xác minh thích hợp; không nên chữa verification failure bằng cách tắt kiểm tra toàn bộ CI.

### 8.3. Cache và các phép thử sai

| Phép thử | Có chứng minh Nexus đọc tốt không? | Lưu ý |
|---|---|---|
| Build producer dùng `project(...)` | **Không** | Đi tắt qua source |
| Consumer dùng `mavenLocal()` | **Không chắc** | Có thể lấy artifact cục bộ |
| Consumer cache Gradle đã ấm | **Không chắc** | Có thể không cần gọi Nexus |
| `--offline run` thành công | **Không** | Dùng các gói đã cache |
| Consumer mới, cache riêng, qua group và read-only account | **Có bằng chứng mạnh** | Vẫn cần quan sát access log/egress và checksum |
| `--refresh-dependencies` | Chỉ hỗ trợ kiểm tra lại cache | Không bảo đảm tải lại toàn bộ binary giống runner sạch |
| GET JAR trả 200 nhưng consumer compile fail | **Không đủ** | Có thể sai metadata/JDK/API |

Trong CI nên có một job thử nghiệm trên runner sạch **không chia sẻ cache** cho ít nhất một bản release của thư viện. Một số job phát triển thường ngày vẫn có thể dùng cache vì hiệu năng; bài kiểm chứng độc lập nên chạy ở tần suất và thời điểm được policy quy định.

## 9. Tiêu chí đạt và bảng bằng chứng

Một bản nghiệm thu đơn giản có thể lưu như sau:

| Tiêu chí | Bằng chứng kỳ vọng | PASS khi |
|---|---|---|
| Tọa độ và hosted | GAV + URL release + Nexus Browse | JAR/POM đúng version xuất hiện |
| Đường đọc group | Nexus group membership + HTTP response | Consumer tải qua group bằng quyền read-only |
| Consumer độc lập | Repo Git/đường dẫn và settings của B | Không dùng source, local JAR, mavenLocal hoặc build substitution |
| Clean cache | Runner/GRADLE_USER_HOME riêng | Không dựa vào cache producer |
| Build API | `compileJava` | Biên dịch được `BillingFormatter` |
| Transitive API | `compileClasspath` + `dependencyInsight` | Commons Lang có mặt đúng phạm vi |
| Runtime | `./gradlew run` | In đúng `CONSUMER_OK INV-1042/VND` |
| Metadata | POM/`.module`, selected variant nếu có | Dependency và variant phù hợp |
| Integrity | SHA-256 + metadata verification | Hash khớp bản phát hành đã duyệt |
| Security | Role Nexus và CI secret scope | Không cần credential publish/admin |
| Tái lập | Chạy lại với same GAV trên runner khác | Nội dung/behavior đúng, không bị overwrite |
| Phục hồi | Retention/backup owner | Release còn phục vụ trong kỳ rollback |

**Lưu ý:** PASS của consumer trên Gradle hiện hành chưa chứng minh Maven consumer, Android, Kotlin Multiplatform, Java module system hay mọi JDK mục tiêu đều tương thích. Mở rộng ma trận cho những nền tảng mà thư viện tuyên bố hỗ trợ.

### Ví dụ phiếu ghi nhận

~~~text
Consumer project: invoice-consumer (repo Git B)
Tested artifact: com.acme.billing:billing-sdk:1.4.0
Read endpoint: https://nexus.example.org/repository/maven-public/
Authentication: read-only CI service account
Gradle/JDK: <điền phiên bản đã dùng>
Cache isolation: GRADLE_USER_HOME riêng
Hosted browse: PASS
POM/JAR: PASS
.module: PASS hoặc lý do không phát hành
compileClasspath: billing-sdk + commons-lang3 (selected version)
compileJava: PASS
run: CONSUMER_OK INV-1042/VND
SHA-256: <điền hash thực tế từ nguồn đã duyệt>
CI job / commit: <điền>
Result: PASS hoặc FAIL và lỗi cụ thể
~~~

Không điền hash hoặc version giả rồi lưu thành bằng chứng production: mọi trường cần được thu thập từ một lần chạy thật.

## 10. Quy trình CI nghiệm thu khi publish thư viện

Thay vì trộn bài test consumer vào source của producer và dùng `project(...)`, tạo một bước **sau publish** hoặc một pipeline riêng nhận tọa độ phát hành.

~~~mermaid
flowchart TD
    Commit["Commit/tag Producer A"] --> Build["Gradle build + test"]
    Build --> Gate{"Test/scan/release gate đạt?"}
    Gate -->|Không| Stop["Không publish release"]
    Gate -->|Có| Publish["Gradle maven-publish -> Nexus hosted"]
    Publish --> Record["Ghi version, SHA-256, commit và POM/.module"]
    Record --> Consumer["Chạy repo B với runner/cache riêng"]
    Consumer --> Resolve["Resolve qua Nexus group, read-only token"]
    Resolve --> Compile["compileJava + dependencyInsight + run"]
    Compile --> Result{"Behavior, transitive, hash đạt?"}
    Result -->|Có| Approved["Đánh dấu bản phát hành đủ điều kiện tiêu thụ"]
    Result -->|Không| Incident["Chặn quảng bá; điều tra publication/metadata/Nexus"]
~~~

**Phân công trách nhiệm:**

- **Producer owner:** public API, versioning, ABI/JDK, publication metadata, mã nguồn và unit tests.
- **Platform/Nexus owner:** hosted/proxy/group, routing, TLS, RBAC, cache, retention và vận hành kho.
- **CI/Release owner:** thời điểm publish, secret, gate, chạy consumer độc lập và lưu báo cáo.
- **Consumer owner:** kiểm tra tương thích theo phiên bản/JDK/hành vi mà ứng dụng cần, không tự kết luận dựa trên kết quả producer.

### Tách quyền và rủi ro của artifact tạm

Nếu doanh nghiệp chỉ cho release được upload sau toàn bộ gate, có thể kiểm chứng ở **hosted staging/candidate** trước khi chuyển thành release. Bước promotion/copy/upload lại phải được hỗ trợ với format và đảm bảo **cùng bytes**, metadata và provenance — không “rebuild một bản mới” sau khi test rồi coi là đã nghiệm thu. Cách triển khai promotion tùy phiên bản Nexus và workflow của tổ chức.

Khi một phiên bản release đã được công bố và không được ghi đè, nếu consumer test thất bại hãy **chặn thông báo phát hành**, xử lý nguyên nhân và phát hành version sửa mới nếu cần. Không chỉnh JAR/POM trong blob store hoặc xóa ngẫu nhiên các file trên máy Nexus.

## 11. Bảng chẩn đoán sự cố

| Triệu chứng trong consumer | Nguyên nhân cần kiểm tra | Bên phụ trách |
|---|---|---|
| `Could not find com.acme.billing:billing-sdk:1.4.0` | Sai GAV, producer chưa publish, group không chứa hosted, version bị xóa | Producer + Nexus |
| HTTP `401` | Token read thiếu/sai, credential không được CI cấp, auth realm/URL sai | CI/identity + Nexus |
| HTTP `403` | Account không có quyền read/browse cần thiết; policy repository chặn | Nexus RBAC |
| `404` trên POM/JAR nhưng Nexus Browse có component | Sai group URL, asset thiếu, group member/negative cache | Nexus + producer |
| JAR tải được, `Pair` không tìm thấy | `commons-lang3` không nằm trong API transitive metadata, sai variant/POM | Producer |
| `No matching variant` | Java/Gradle attributes, target JVM không tương thích hoặc metadata sai | Producer + consumer |
| `UnsupportedClassVersionError` | Producer bytecode mới hơn JDK runtime | Producer + consumer/runtime |
| `NoClassDefFoundError` lúc chạy | Thiếu dependency runtime, variant sai, nội dung package không đầy đủ | Producer + consumer |
| Build qua `mavenLocal` được, qua Nexus fail | Chỉ có local publish; chưa upload đúng hosted/group | Producer CI |
| Consumer cũ chạy được, CI sạch lỗi | Cache local che lỗi, wrapper/plugin repo thiếu, quyền CI khác | CI + Nexus |
| Hash JAR không khớp bản duyệt | Overwrite, sai nguồn, corruption hoặc artifact đã đổi | Platform/security + release |
| Có POM nhưng `.module` thiếu | Metadata publishing bị tắt, publish thiếu hoặc tool legacy | Producer; xác định consumer có cần `.module` không |
| Dynamic version chọn bản không mong đợi | `latest`/version range, conflict resolution, metadata/cache | Consumer/producer |
| Publish thành công nhưng consumer không thấy | Sai group membership, client cache, policy phiên bản hoặc quyền | Nexus/CI |
| Consumer thiếu dependency chỉ khi dùng offline | Cache chưa có transitive dependency | Consumer CI; không kết luận Nexus lỗi nếu offline |

### Tình huống A — Producer build tốt, consumer thiếu Pair

Producer dùng `implementation("org.apache.commons:commons-lang3:3.17.0")`, trong khi public API trả về `Pair`. Consumer không tự khai báo Commons Lang nên `compileJava` thất bại. Cách xử lý là xem lại ranh giới API: đổi khai báo producer sang `api` khi đúng về kiến trúc, publish **version mới** và lặp lại phép thử. Nexus không thể tự suy ra dependency nào nên là API.

### Tình huống B — Nexus Browse có gói nhưng runner báo 404

Kiểm tra URL của consumer có đúng `maven-public` không; member group có chứa `maven-releases` không; artifact nằm đúng path của `com/acme/billing/billing-sdk/1.4.0` không; service account có được đọc không; negative cache ở proxy/group hay local Gradle cache có ảnh hưởng không. Nếu chỉ xuất hiện trong hosted nhưng không ở group consumer dùng, **không sửa build source để copy JAR vào workspace**.

### Tình huống C — Build chỉ thành công trên máy tác giả

Máy tác giả có `publishToMavenLocal` và `mavenLocal()`; CI độc lập không có JAR nên fail. Đây là phát hiện đúng của bài test. Chỉ cấp quyền read và trỏ consumer tới Nexus group, không sao chép local Maven repo sang CI như một cách “chữa” quy trình publish.

### Tình huống D — Metadata hoặc checksum sai

Nexus có bản version 1.4.0 nhưng SHA-256 khác bản producer lưu sau phát hành. Dừng phát hành/tiêu thụ mới theo mức độ ảnh hưởng, đối chiếu repository origin, task publish, policy overwrite và log. Nếu metadata hỏng, dùng task hỗ trợ của Nexus sau backup và review; **không sửa blob hoặc database trực tiếp**. Phải phát hành version mới khi không thể bảo đảm cùng bytes của bản đã được chấp thuận.

## 12. Những sai lầm thường gặp

**Sai lầm 1 — Test consumer ngay trong producer multi-project.** Điều đó chỉ xác minh source/classpath nội bộ, không chứng minh Nexus phân phối được artifact.

**Sai lầm 2 — Xem `publishToMavenLocal` là bằng chứng release.** Đây chỉ là xuất bản vào local Maven repository. Consumer CI độc lập không nhìn thấy nó.

**Sai lầm 3 — Chỉ tải JAR bằng `curl` rồi kết luận đạt.** POM, transitive dependencies, variant metadata, JDK và runtime có thể vẫn lỗi.

**Sai lầm 4 — Dùng cùng tài khoản admin cho publisher và consumer.** Quyền thật của ứng dụng CI/CD chưa được thử; đồng thời tăng rủi ro lộ quyền ghi/xóa.

**Sai lầm 5 — Cấu hình `mavenCentral()` hoặc `mavenLocal()` làm fallback không kiểm soát.** Một dependency có thể được lấy từ nguồn khác Nexus, phá khả năng truy xuất provenance và policy.

**Sai lầm 6 — Dùng `1.+`, `latest.release` hoặc SNAPSHOT để nghiệm thu release cố định.** Bản được chọn có thể thay đổi trong lần chạy sau; dùng GAV cụ thể và checksum được ghi nhận.

**Sai lầm 7 — Không kiểm thử consumer có Java thấp hơn producer.** JAR có thể publish hoàn hảo nhưng không chạy được trong runtime của khách hàng.

**Sai lầm 8 — Kiểm chứng chỉ trên runner đã cache đủ mọi gói.** Hãy có ít nhất một thử nghiệm độc lập với cache riêng và xác minh truy cập mạng thực tế.

## 13. Bài tập thực hành

### Bài 1 — Thiết kế consumer độc lập

Một thư viện đã publish với tọa độ:

~~~text
groupId:    org.example.finance
artifactId: tax-rules
version:    2.6.0
Maven read: https://nexus.example.org/repository/maven-company/
~~~

Hãy viết `settings.gradle.kts`, `build.gradle.kts` cho một ứng dụng console độc lập, chỉ sử dụng Maven group này và `FAIL_ON_PROJECT_REPOS`. Tạo mã Java gọi một public method có thật của thư viện. Nêu rõ cách cấp read-only token và cách chứng minh `mavenLocal()` không được dùng.

**Đáp án định hướng:** settings khai báo đúng một Maven group được phép; build chỉ có `implementation("org.example.finance:tax-rules:2.6.0")`; consumer riêng repo Git/Gradle user home, chạy `compileJava` và `run` với account read-only. Method cụ thể cần lấy từ API đã phát hành, không tự đoán.

### Bài 2 — Phân tích bắc cầu API

Producer có public method trả về một kiểu `Pair` từ `commons-lang3`, nhưng khai báo `implementation`. Consumer không khai báo `commons-lang3` mà dùng kiểu trả về. Dự đoán lỗi có thể xảy ra trên `compileClasspath` và cách sửa.

**Đáp án định hướng:** transitive dependency của public API có thể thiếu trên compile classpath. Producer xem lại `api`/publication metadata, phát hành một version mới và chạy lại consumer; không nên thêm dependency vào consumer để che lỗi library contract.

### Bài 3 — Phân biệt mức bằng chứng

Xếp các kết quả theo mức đủ/không đủ để nghiệm thu:

1. Producer `./gradlew build` pass.
2. Nexus Browse thấy JAR.
3. HTTP GET POM + JAR qua group bằng read-only account đều 200.
4. Consumer Gradle độc lập, cache sạch, compile/run thành công.
5. Chạy lại sau một tuần với version/hash không đổi.
6. Consumer JDK thấp nhất được hỗ trợ chạy đúng.

**Đáp án định hướng:** (1) và (2) chỉ kiểm tra cục bộ/tình trạng kho; (3) chứng minh đường phân phối cơ bản; (4) chứng minh tương thích chức năng theo môi trường thử; (5) giúp xác minh tính lặp lại/toàn vẹn; (6) bổ sung bảo đảm JDK. Để nghiệm thu production, cần tập hợp các bằng chứng phù hợp yêu cầu sản phẩm, không chọn một mục riêng lẻ.

### Bài 4 — Lập pipeline nghiệm thu

Đề xuất job CI chạy sau publication của `billing-sdk`:

- Nhận tọa độ/version từ kết quả release.
- Checkout consumer repo B với quyền hạn riêng.
- Chạy Gradle Wrapper trên runner/cachedir tách biệt.
- Cấp chỉ **read token**, resolve qua Nexus group.
- Chạy `compileJava`, `dependencyInsight`, `run`; xác minh `CONSUMER_OK`.
- Ghi commit, Gradle/JDK version, checksum, task log và CI job ID.
- Dừng thông báo release nếu bất kỳ điều kiện nào không đạt.

Chỉ ra cách xử lý khi group không chứa hosted, token hết hạn hoặc artifact cần rollback đã bị xóa do retention quá ngắn.

## 14. Checklist nghiệm thu bản thư viện

- [ ] Producer công bố **GAV chính xác** và file JAR/POM; `.module` nếu Gradle Module Metadata được sử dụng.
- [ ] Hosted đúng Maven format, version policy và quyền publish; group consumer chứa hosted cùng nguồn transitive dependency cần thiết.
- [ ] Consumer đặt ở **dự án Git/build riêng**, không dùng `project(...)`, `includeBuild`, `mavenLocal()` hay local JAR.
- [ ] Dùng `settings.gradle(.kts)` cho endpoint đọc và `FAIL_ON_PROJECT_REPOS` khi cần hạn chế project repositories.
- [ ] Credential consumer chỉ có **read**, không mang admin/publish token; secret không xuất hiện trong log/Git.
- [ ] Gradle Wrapper và JDK được xác định; runner có cache riêng hoặc môi trường sạch.
- [ ] `compileJava` qua consumer thành công và gọi được **public API thật**.
- [ ] Transitive `api` xuất hiện trên compile classpath, runtime dependencies xuất hiện ở runtime classpath.
- [ ] `run` hoặc integration test thực thi hành vi mong đợi.
- [ ] POM và Gradle Module Metadata (nếu có) mô tả đúng dependencies, version và variants.
- [ ] SHA-256 hoặc dependency verification khớp bản publish được phê duyệt; không ghi đè release cũ.
- [ ] Đã thử môi trường/JDK tối thiểu được hỗ trợ và client khác nếu sản phẩm có cam kết tương thích.
- [ ] CI có job nghiệm thu độc lập, lưu bằng chứng và chặn release khi tiêu chí không đạt.
- [ ] Retention và backup của Nexus giữ đủ release cho rollback; có runbook khi thiếu artifact/metadata.

## Tài liệu tham khảo

- [Gradle — Maven Publish Plugin](https://docs.gradle.org/current/userguide/publishing_maven.html): publish tới Maven repository, POM và publication.
- [Gradle — Gradle Module Metadata](https://docs.gradle.org/current/userguide/publishing_gradle_module_metadata.html): metadata theo variants và tương tác với POM.
- [Gradle — The Java Library Plugin](https://docs.gradle.org/current/userguide/java_library_plugin.html): phân biệt `api` và `implementation`.
- [Gradle — Centralizing Repository Declarations](https://docs.gradle.org/current/userguide/centralizing_repositories.html): khai báo repository tập trung và `FAIL_ON_PROJECT_REPOS`.
- [Gradle — Viewing Dependencies](https://docs.gradle.org/current/userguide/viewing_debugging_dependencies.html): `dependencies` và `dependencyInsight`.
- [Gradle — Securing Dependencies](https://docs.gradle.org/current/userguide/dependency_verification.html): xác minh SHA-256, PGP và verification metadata.
- [Gradle — Dependency Caching](https://docs.gradle.org/current/userguide/dependency_caching.html): cache, `--refresh-dependencies`, dynamic/changing modules.
- [Gradle — The Application Plugin](https://docs.gradle.org/current/userguide/application_plugin.html): chạy application với `run`.
- [Gradle — Gradle Wrapper](https://docs.gradle.org/current/userguide/gradle_wrapper.html): phân phối Gradle version cho consumer và CI.
- [Sonatype — Nexus Repository](https://help.sonatype.com/en/sonatype-nexus-repository.html): repository hosted/proxy/group, quyền đọc và quản lý artifact.
- [Sonatype — Maven Repositories](https://help.sonatype.com/en/maven-repositories.html): Maven format, cấu hình release/snapshot và đường đọc/ghi.
