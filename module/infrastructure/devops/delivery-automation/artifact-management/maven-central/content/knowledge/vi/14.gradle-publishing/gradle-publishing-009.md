# Ghim phiên bản plugin và kiểm tra tương thích với Gradle cùng JDK

Một dự án Gradle có thể build thành công hôm nay nhưng thất bại trên runner khác sau khi plugin được cập nhật, Gradle Wrapper thay đổi hoặc JDK chạy build không còn tương thích. Với thư viện JVM phát hành lên Maven Central, lỗi này có thể làm gián đoạn việc tạo POM, sources/Javadoc, chữ ký hoặc deployment bundle.

Để release có thể lặp lại, nhóm cần quản lý đồng thời ba phiên bản: **Gradle dùng để chạy build, JDK chạy Gradle và phiên bản của từng plugin bên ngoài**. Ngoài ra, cần xác định JDK toolchain dùng để biên dịch/test mã nguồn và Java release mà artifact cam kết hỗ trợ. Các giá trị này có quan hệ với nhau nhưng không đồng nghĩa.

Bài thuộc chương **Xuất bản với Gradle**, tập trung vào cách ghim plugin version, quản lý Gradle Wrapper, xác minh tương thích plugin–Gradle–JDK và thiết lập kiểm tra trước khi publish thư viện JVM lên Maven Central.

## 1. Phân biệt các phiên bản trong một build Gradle

Một pipeline có thể sử dụng nhiều phiên bản Java và Gradle cho những mục đích khác nhau:

| Thành phần | Vai trò | Ví dụ |
|---|---|---|
| Gradle Wrapper version | Phiên bản Gradle được dự án chọn để chạy build | Gradle 8.10.2 |
| Gradle runtime JDK | JDK chạy Gradle daemon và các plugin build | JDK 21 |
| Java toolchain | JDK được chọn cho compile, test hoặc Javadoc tasks | JDK 21 |
| Java release/target | Bytecode và API Java nền tảng mà artifact được phép dùng | Java 17 |
| External plugin version | Phiên bản plugin bổ sung chức năng cho build | Plugin publishing 0.30.0 |

Ví dụ: Gradle 8.10.2 chạy trên JDK 21, Java toolchain cũng chọn JDK 21, nhưng compiler dùng release 17. Khi đó Gradle và compiler được chạy bằng JDK 21, còn artifact được tạo theo baseline Java 17 nếu dependency và mã nguồn đều đáp ứng.

**Ghim plugin version không ghim Gradle hoặc JDK.** Ngược lại, ghim Gradle Wrapper cũng không tự cố định phiên bản plugin bên thứ ba nếu build script dùng phiên bản động.

~~~mermaid
flowchart TD
    A["Gradle Wrapper version"] --> B["Gradle runtime trên JDK"]
    B --> C["Resolve plugin đã ghim version"]
    C --> D["Plugin và build logic"]
    D --> E["Java toolchain cho compile/test"]
    E --> F["Compiler release / bytecode baseline"]
    F --> G["Build, ký và publish artifact"]
~~~

Khi điều tra lỗi, hãy xác định đúng lớp phiên bản bị xung đột. Ví dụ, lỗi daemon không khởi động thường liên quan Gradle runtime JDK; lỗi không resolve plugin có thể liên quan plugin repository hoặc plugin marker; lỗi compile source lại có thể liên quan toolchain và Java release.

## 2. Core plugin và plugin bên thứ ba

Gradle có hai nhóm plugin thường gặp:

- **Core plugin** được phân phối cùng Gradle, ví dụ `java`, `java-library`, `maven-publish` và `signing`.
- **Plugin bên thứ ba** được phân phối qua Gradle Plugin Portal hoặc repository plugin khác, ví dụ plugin hỗ trợ chuẩn hóa metadata, phát hành hoặc kiểm tra dependency.

Core plugin được xác định bởi phiên bản Gradle Wrapper. Khi dùng plugins DSL, thường không khai báo version cho core plugin:

~~~kotlin
plugins {
    `java-library`
    `maven-publish`
    signing
}
~~~

Các plugin bên thứ ba cần có version rõ ràng:

~~~kotlin
plugins {
    id("com.vanniktech.maven.publish") version "0.30.0"
}
~~~

Phiên bản 0.30.0 ở đây chỉ là ví dụ minh họa cách ghim một plugin bên ngoài, không phải khuyến nghị chọn phiên bản đó cho mọi dự án. Trước khi dùng, kiểm tra tài liệu và release notes của đúng plugin version để xác nhận yêu cầu Gradle, JDK và cách tích hợp Central Publishing Portal.

### 2.1. Vì sao không nên dùng version động?

Các cách khai báo như `latest.release`, `1.+` hoặc version range có thể khiến cùng một commit build ra kết quả khác nhau theo thời điểm. Một plugin mới có thể thay đổi yêu cầu Gradle, JDK, cấu hình hoặc hành vi mặc định.

Ví dụ không nên dùng:

~~~kotlin
plugins {
    id("com.example.release-plugin") version "1.+"
}
~~~

Hãy ghim một version cụ thể đã được review:

~~~kotlin
plugins {
    id("com.example.release-plugin") version "1.4.2"
}
~~~

ID và version trong ví dụ thứ hai chỉ minh họa cú pháp. Khi nâng version, cập nhật có chủ đích trong pull request, đọc release notes, chạy compatibility checks và ghi nhận lý do thay đổi.

### 2.2. Version plugin không phải version của thư viện

Plugin version quyết định công cụ build được sử dụng. Version thư viện là version artifact mà consumer khai báo qua GAV. Hai giá trị có vòng đời khác nhau:

- Có thể nâng plugin publishing mà không thay đổi API thư viện.
- Có thể phát hành version thư viện mới mà không cần nâng plugin nếu plugin vẫn đáp ứng yêu cầu.
- Không nên tự động đồng bộ plugin version với library version chỉ vì chúng cùng xuất hiện trong build script.

Tách hai loại version giúp release notes, dependency updates và quá trình rollback rõ ràng hơn.

## 3. Ghim plugin bằng plugins DSL

Với Gradle hiện đại, `plugins {}` là cách khai báo plugin trực tiếp và dễ kiểm tra nhất. Ví dụ:

~~~kotlin
plugins {
    `java-library`
    `maven-publish`
    signing
    id("com.vanniktech.maven.publish") version "0.30.0"
}
~~~

Trong đó:

- `java-library`, `maven-publish` và `signing` là core plugin do Gradle cung cấp.
- `com.vanniktech.maven.publish` là ví dụ plugin bên ngoài có version cụ thể.
- Version plugin bên ngoài được resolve khi Gradle cấu hình build.

Nếu plugin chỉ cần cho một số module, có thể khai báo trong module tương ứng hoặc dùng convention plugin để tập trung cấu hình chung. Tránh áp dụng plugin phát hành cho mọi module nếu chỉ một số module được công bố.

### 3.1. Khai báo nơi tìm plugin trong settings

Plugin resolution repository được cấu hình trong `settings.gradle.kts`:

~~~kotlin
pluginManagement {
    repositories {
        gradlePluginPortal()
        mavenCentral()
    }
}
~~~

`pluginManagement.repositories` dùng để tìm plugin marker và plugin implementation. Nó khác với `repositories` trong project, vốn dùng để tìm dependency của ứng dụng/thư viện.

Nếu tổ chức dùng plugin repository riêng, khai báo endpoint đó trong `pluginManagement` theo chính sách của môi trường. Với build public, hãy xác nhận runner và consumer build có thể truy cập các repository cần thiết.

Không đưa credential vào URL repository. Credential truy cập kho private nên đến từ secret store hoặc cấu hình môi trường được bảo vệ.

### 3.2. Hiểu plugin marker và plugin implementation

Khi khai báo plugin bằng ID trong `plugins {}`, Gradle thường tìm plugin marker artifact tương ứng, sau đó resolve implementation mà marker tham chiếu. Vì vậy, một plugin có thể tồn tại trên một Maven repository nhưng không resolve được nếu plugin marker chưa được publish ở repository đó hoặc mapping chưa được cấu hình.

Nếu plugin resolution thất bại:

1. Kiểm tra plugin ID có chính xác không.
2. Kiểm tra version đã ghim có tồn tại không.
3. Kiểm tra `pluginManagement.repositories`.
4. Xác minh repository có chứa plugin marker hoặc cấu hình mapping phù hợp.
5. Kiểm tra proxy, mirror và quyền truy cập nếu build chạy trong mạng công ty.

Không nên chuyển ngay sang `buildscript` chỉ để che lỗi repository resolution. Trước hết xác định cách plugin được phân phối và cơ chế resolve đúng của nó.

## 4. Quản lý plugin version bằng Version Catalog

Với dự án nhiều module, khai báo version ở nhiều file build có thể tạo ra các giá trị không đồng nhất. Gradle Version Catalog cho phép tập trung plugin aliases và version trong `gradle/libs.versions.toml`.

Ví dụ:

~~~toml
[versions]
maven-publish-plugin = "0.30.0"

[plugins]
maven-publish-convention = { id = "com.vanniktech.maven.publish", version.ref = "maven-publish-plugin" }
~~~

Module sử dụng alias:

~~~kotlin
plugins {
    alias(libs.plugins.maven.publish.convention)
}
~~~

Alias và version trên minh họa cách quản lý tập trung. Dự án có thể chọn tên khác theo quy ước của mình.

### 4.1. Lợi ích của Version Catalog

- Một nơi quản lý version plugin dùng chung.
- Nhiều module có thể dùng cùng alias.
- Pull request nâng plugin cho thấy rõ thay đổi version.
- Giảm nguy cơ module A và module B dùng hai cấu hình phát hành khác nhau.
- Có thể tái sử dụng alias trong nhiều build script thuộc cùng build.

Version Catalog không tự đảm bảo plugin tương thích. Version được tập trung hóa vẫn cần được kiểm tra với Gradle Wrapper, JDK runtime và toolchain của dự án.

### 4.2. Khi nào dùng pluginManagement để quản lý version?

Có thể dùng `pluginManagement.plugins` trong `settings.gradle.kts` để đặt version mặc định cho plugin ID:

~~~kotlin
pluginManagement {
    plugins {
        id("com.example.release-plugin") version "1.4.2"
    }
    repositories {
        gradlePluginPortal()
        mavenCentral()
    }
}
~~~

Module có thể áp dụng plugin mà không lặp version:

~~~kotlin
plugins {
    id("com.example.release-plugin")
}
~~~

Đây là một cách tập trung version khác. Chọn Version Catalog hoặc `pluginManagement` theo cấu trúc build và quy ước dự án; tránh đặt cùng một plugin version ở nhiều nơi với các giá trị khác nhau.

## 5. Ghim Gradle Wrapper để kiểm soát build runtime

Gradle Wrapper giúp mọi developer và CI chạy cùng một phiên bản Gradle mà không phụ thuộc Gradle cài toàn cục trên máy.

File `gradle/wrapper/gradle-wrapper.properties` thường chứa:

~~~properties
distributionBase=GRADLE_USER_HOME
distributionPath=wrapper/dists
distributionUrl=https\://services.gradle.org/distributions/gradle-8.10.2-bin.zip
networkTimeout=10000
validateDistributionUrl=true
zipStoreBase=GRADLE_USER_HOME
zipStorePath=wrapper/dists
~~~

Version trong URL là ví dụ. Dự án cần chọn phiên bản Gradle đã được kiểm thử và commit đầy đủ Wrapper files.

Không chỉ commit `gradle-wrapper.properties`; cần giữ các file Wrapper script và Wrapper JAR được tạo theo quy trình Gradle. Không thay Wrapper JAR bằng một file không rõ nguồn gốc.

### 5.1. Kiểm tra checksum của Gradle distribution

Gradle Wrapper hỗ trợ thuộc tính `distributionSha256Sum`. Khi dùng, lấy checksum chính thức tương ứng đúng file distribution từ nguồn Gradle đáng tin cậy:

~~~properties
distributionUrl=https\://services.gradle.org/distributions/gradle-8.10.2-bin.zip
distributionSha256Sum=<SHA-256 chính thức của đúng distribution>
~~~

Giá trị trong dấu ngoặc nhọn là chỗ cần thay bằng checksum thực tế; không commit placeholder. Checksum giúp xác minh distribution tải về khớp với giá trị đã duyệt.

### 5.2. Nâng Gradle Wrapper có kiểm soát

Có thể cập nhật Wrapper bằng task Gradle:

~~~bash
./gradlew wrapper --gradle-version 8.10.2 --distribution-type bin
~~~

Sau khi chạy, review mọi thay đổi trong `gradle/wrapper/` và script Wrapper. Tiếp theo chạy `./gradlew --version`, `help`, `check` và các task publish local để xác nhận build mới hoạt động.

Không nâng Gradle Wrapper và plugin publishing cùng lúc nếu chưa có lý do. Nếu cả hai thay đổi đồng thời, khi build lỗi sẽ khó xác định nguyên nhân thuộc Gradle hay plugin.

## 6. Gradle runtime JDK và Java toolchain là hai việc khác nhau

Gradle daemon chạy trên một JDK. Có thể xác định JDK này từ môi trường `JAVA_HOME`, cấu hình `org.gradle.java.home`, IDE hoặc cấu hình runner. Plugin build cũng chạy trong môi trường JVM của Gradle, do đó phải tương thích với JDK này.

Java Toolchains cho phép chọn JDK cho compile/test/Javadoc tasks mà không nhất thiết đổi JDK chạy Gradle.

Ví dụ trong `build.gradle.kts`:

~~~kotlin
java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(21))
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release.set(17)
}
~~~

Trong cấu hình này:

- Gradle runtime JDK do môi trường chạy Gradle quyết định.
- Toolchain chọn JDK 21 cho các task Java tương ứng.
- Compiler dùng `release=17`, tạo bytecode và giới hạn API Java nền tảng theo Java 17.

Nếu thư viện cần hỗ trợ Java 17, chỉ đặt toolchain 21 là chưa đủ. Cần cấu hình release và kiểm thử trên runtime Java 17 thực tế. Ngược lại, nếu Gradle daemon không thể chạy trên JDK đang chọn, toolchain compile không thể sửa được vấn đề daemon.

### 6.1. Xác định JDK mà Gradle đang dùng

Chạy:

~~~bash
./gradlew --version
~~~

Output cho biết Gradle version và JVM đang sử dụng. Nếu kết quả khác với JDK mong đợi, kiểm tra:

- `JAVA_HOME` của runner hoặc shell;
- `org.gradle.java.home` trong `gradle.properties`;
- JDK được chọn trong IDE;
- cấu hình toolchain và task launcher;
- biến môi trường của service/agent chạy CI.

Không suy ra Gradle runtime JDK từ `java.toolchain`. Hai cấu hình này có thể khác nhau.

### 6.2. Kiểm tra tương thích Gradle với JDK

Gradle có ma trận tương thích riêng cho JDK chạy Gradle và JDK dùng làm toolchain. Một số mốc tham khảo:

| Java dùng để chạy Gradle | Phiên bản Gradle tối thiểu hỗ trợ |
|---|---:|
| Java 17 | Gradle 7.3 |
| Java 21 | Gradle 8.4 |

Các mốc này là thông tin tham khảo cho những dòng Java nêu trên. Khi nâng JDK hoặc Gradle, hãy kiểm tra ma trận tương thích chính thức của phiên bản Gradle đang chọn, vì các bản mới có thể bổ sung hoặc loại bỏ hỗ trợ.

Nếu dùng JDK mới hơn mốc mà Gradle Wrapper hỗ trợ, Gradle có thể từ chối khởi động hoặc phát sinh lỗi khi chạy build logic. Toolchain không làm cho Gradle daemon cũ tương thích với một JVM mới.

## 7. Kiểm tra plugin tương thích với Gradle và JDK

Một plugin bên thứ ba có ít nhất ba nhóm ràng buộc:

1. **Gradle API:** plugin có thể cần một API chỉ xuất hiện từ Gradle version nhất định.
2. **Java runtime:** bytecode và thư viện mà plugin sử dụng phải chạy được trên JDK của Gradle daemon.
3. **Plugin dependencies:** các thư viện phụ thuộc của plugin cũng phải tương thích với Gradle/JDK và có thể resolve từ repository cấu hình.

Ngoài ra, plugin có thể có yêu cầu riêng với Kotlin DSL, Android Gradle Plugin, configuration cache hoặc các plugin khác trong build.

### 7.1. Đọc thông tin tương thích của đúng plugin version

Trước khi nâng version:

- Đọc release notes của plugin.
- Xem Gradle version tối thiểu và JDK tối thiểu nếu tác giả công bố.
- Kiểm tra các breaking changes trong cấu hình extension/task.
- Xem plugin có hỗ trợ Gradle configuration cache hoặc chế độ build mà dự án đang dùng không.
- Kiểm tra các issue đã biết liên quan đến JDK/toolchain của dự án.
- Xác nhận plugin version còn được duy trì và có nguồn phân phối tin cậy.

Không lấy yêu cầu của version mới nhất để suy ra yêu cầu của version đang dùng. Cũng không lấy một build thành công trên máy cá nhân làm bằng chứng plugin tương thích với mọi JDK/Gradle trong CI.

### 7.2. Pin plugin nhưng vẫn cần kiểm tra transitive dependencies

Khai báo plugin version cụ thể giúp cố định điểm bắt đầu resolve plugin, nhưng plugin có thể phụ thuộc vào nhiều artifact khác. Các dependency đó cũng có thể thay đổi nếu repository metadata hoặc quy tắc resolution không được kiểm soát.

Gradle dependency verification có thể được dùng để xác minh artifact tải về theo checksum hoặc chữ ký đã được duyệt. File `gradle/verification-metadata.xml` lưu các thông tin kiểm chứng cho dependency/plugin artifacts mà build sử dụng.

Có thể tạo metadata ban đầu bằng lệnh:

~~~bash
./gradlew --write-verification-metadata sha256 help
~~~

Đây là bước khởi tạo để thu thập checksum, không phải thao tác có thể chấp nhận tự động mà không review. Hãy kiểm tra file được tạo, xác minh checksum với nguồn tin cậy theo chính sách tổ chức rồi commit metadata đã duyệt.

Ghim version và dependency verification giải quyết hai vấn đề khác nhau: version pin chọn phiên bản; verification kiểm tra nội dung artifact tải về có khớp dữ liệu được tin cậy hay không.

## 8. Tổ chức cấu hình publishing để giảm xung đột plugin

Gradle core `maven-publish` cung cấp mô hình publication và cơ chế publish tới Maven-compatible repository. Plugin `signing` hỗ trợ ký publication. Để phát hành lên Maven Central, dự án cần dùng quy trình hoặc plugin tương thích Central Publishing Portal và cấu hình đúng theo tài liệu plugin đang chọn.

Ví dụ phần publication cơ bản:

~~~kotlin
plugins {
    `java-library`
    `maven-publish`
    signing
}

group = "com.example"
version = "2.1.0"

java {
    withSourcesJar()
    withJavadocJar()
}

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
            pom {
                name.set("Order Client")
                description.set("JVM client for order service APIs")
                url.set("https://example.org/order-client")
            }
        }
    }
}
~~~

Ví dụ này tạo publication Maven từ Java component và attach sources/Javadoc. Các trường POM như license, SCM, developer và dependency metadata cần được bổ sung theo dự án thực tế.

### 8.1. `maven-publish` không tự publish lên Maven Central Portal

Có thể khai báo một Maven repository trong Gradle:

~~~kotlin
publishing {
    repositories {
        maven {
            name = "internalReleases"
            url = uri("https://artifacts.example.org/repository/releases/")
            credentials {
                username = providers.environmentVariable("MAVEN_REPO_USER").orNull
                password = providers.environmentVariable("MAVEN_REPO_PASSWORD").orNull
            }
        }
    }
}
~~~

Cấu hình này minh họa publish đến Maven-compatible repository thông thường. Central Publishing Portal có cơ chế tiếp nhận deployment bundle và trạng thái deployment riêng. Không giả định chỉ cần đặt URL Portal vào `maven {}` là đủ.

Nếu dùng plugin bên thứ ba để tích hợp Central, hãy pin version của plugin đó, đọc tài liệu đúng version, kiểm tra tương thích với Gradle/JDK và cấu hình token qua secret store. Không nhầm plugin hỗ trợ Portal với core plugin `maven-publish`.

### 8.2. Không cấu hình hai cơ chế publish chồng nhau ngoài ý muốn

Một build có thể có task `publish` của Gradle Maven Publish và task riêng của Central Publishing plugin. Xác định rõ task nào tạo publication, task nào gửi bundle, task nào ký artifact và task nào theo dõi trạng thái Portal.

Nếu cùng một lệnh kích hoạt cả publish tới Nexus và Central, cần chắc chắn đó là chủ đích. Không để một cấu hình môi trường vô tình gửi release đến repository không dự định.

## 9. Kiểm tra cấu hình plugin và task trước khi publish

Trước khi chạy task có thể gửi artifact ra ngoài, hãy kiểm tra plugin được resolve và task graph đúng.

Các lệnh hữu ích:

~~~bash
# Xác nhận Gradle và JVM đang dùng
./gradlew --version

# Xem task có sẵn, bao gồm task publishing
./gradlew tasks --all

# Kiểm tra build script và cấu hình
./gradlew help --warning-mode all

# Chạy test và các verification tasks
./gradlew clean check

# Publish tới local Maven repository để kiểm tra publication
./gradlew publishToMavenLocal
~~~

`publishToMavenLocal` thường được tạo bởi core `maven-publish` và ghi publication vào local Maven repository. Nó hữu ích để kiểm tra POM, artifact và classifier mà không upload tới remote. Nó không xác minh token Central hoặc trạng thái publish của Portal.

### 9.1. Kiểm tra task graph

Có thể xem task graph bằng dry run:

~~~bash
./gradlew publish --dry-run
~~~

Dry run cho biết task nào sẽ được lên lịch, nhưng không chứng minh nội dung artifact đúng hoặc credentials hợp lệ. Nếu task `publish` có remote repository, chỉ chạy thực tế sau khi đã xác nhận endpoint, publication và secret scope.

Kiểm tra task cụ thể:

- Có task tạo Sources JAR và Javadoc JAR không?
- Task ký có phụ thuộc vào các publication/artifact cần ký không?
- Task publish có đúng repository đích không?
- Có task upload nào chạy ngoài dự kiến không?
- Các task verification/test có nằm trước publish theo dependency graph không?

### 9.2. Kiểm tra POM và artifact local

Sau `publishToMavenLocal`, tìm GAV trong local Maven repository và xem:

- POM có đúng groupId, artifactId, version không?
- Dependency, scope, optional và exclusion có đúng không?
- Sources/Javadoc classifier có được tạo không?
- POM có parent hoặc repository private không thể resolve từ consumer public không?
- Artifact có chứa đúng class/resource và không chứa file bí mật không?

Nếu dự án dùng plugin tạo bundle Central riêng, local Maven publication chỉ kiểm tra một phần mô hình. Cần chạy thêm task/validation mà plugin Central hỗ trợ trong môi trường không có credential production nếu có thể.

## 10. Ma trận kiểm thử Gradle, JDK và plugin

Không phải mọi tổ hợp Gradle/JDK đều cần hỗ trợ. Nhóm nên xác định rõ ma trận phù hợp với môi trường phát triển, CI và consumer.

Ví dụ một thư viện có baseline Java 17, dùng Gradle 8.10.2 và kiểm thử trên JDK 17/21:

| Job | Gradle Wrapper | JDK chạy Gradle | Java toolchain | Mục tiêu |
|---|---|---:|---:|---|
| `build-java17` | 8.10.2 | 17 | 17 | Kiểm tra runtime build và test trên baseline |
| `build-java21` | 8.10.2 | 21 | 21 | Kiểm tra build trên JDK mới hơn |
| `consumer-java17` | 8.10.2 | 17 | 17 | Resolve publication và chạy consumer trên baseline |
| `plugin-compat` | Phiên bản trong phạm vi hỗ trợ | JDK tương ứng | Theo dự án | Kiểm tra plugin/convention plugin qua các Gradle version |

Đây là ma trận minh họa. Nếu release pipeline chỉ hỗ trợ một Gradle Wrapper version, hãy ghim một version đó cho release. Có thể kiểm tra các Gradle version khác trong job compatibility riêng nếu dự án cam kết hỗ trợ nhiều version.

### 10.1. Tách kiểm tra build runtime và artifact runtime

Một job chạy Gradle trên JDK 21 không chứng minh thư viện chạy trên Java 17. Cần có consumer test thực sự dùng JDK 17 và tải artifact đã publish/local-published.

Nếu compile bằng JDK 21, đặt `options.release` phù hợp và kiểm tra bytecode. Sau đó chạy test/consumer trên Java baseline. Điều này phát hiện các lỗi API hoặc dependency chỉ xuất hiện khi chạy trên runtime thấp hơn.

### 10.2. Kiểm tra convention plugin bằng Gradle TestKit

Nếu nhóm tự viết plugin hoặc convention plugin dùng chung, Gradle TestKit giúp tạo fixture build và chạy plugin trên Gradle version cụ thể.

Có thể thiết kế test để xác nhận:

- Plugin áp dụng đúng core plugin.
- Task publishing được tạo.
- Publication có đúng GAV và metadata.
- Sources/Javadoc được attach.
- Cấu hình tương thích với Gradle version được hỗ trợ.
- Không yêu cầu secret khi chỉ chạy test cấu hình.

Với plugin bên thứ ba, không phải lúc nào cũng cần tự viết TestKit test cho toàn bộ implementation. Có thể tạo một sample project nhỏ để smoke test cấu hình và task mà dự án thực sự sử dụng.

## 11. Quy trình nâng plugin version an toàn

Khi có bản plugin mới, thực hiện theo thứ tự:

1. **Xác định lý do nâng:** sửa lỗi, vá bảo mật, hỗ trợ Gradle/JDK mới hay tính năng publishing cần thiết.
2. **Đọc release notes:** kiểm tra breaking changes, Gradle/JDK minimum và thay đổi cấu hình.
3. **Cập nhật một nơi quản lý version:** plugins DSL, Version Catalog hoặc pluginManagement theo quy ước.
4. **Kiểm tra Gradle Wrapper:** xác nhận Gradle hiện tại đáp ứng yêu cầu của plugin; chỉ nâng Wrapper nếu có lý do.
5. **Chạy dependency verification:** cập nhật metadata checksum/chữ ký sau khi xác minh nguồn artifact.
6. **Chạy build/test:** help, check, publishToMavenLocal và kiểm tra task graph.
7. **Kiểm tra release bundle:** POM, JAR, sources, Javadoc và chữ ký.
8. **Chạy consumer smoke test:** dùng local Maven repository hoặc một môi trường staging phù hợp.
9. **Ghi nhận thay đổi:** plugin version cũ/mới, Gradle/JDK đã test và kết quả.

Không nâng plugin trực tiếp trong một release production nếu chưa chạy compatibility checks. Nếu nâng cấp thất bại, có thể revert riêng version plugin trong khi giữ các thay đổi source không liên quan.

## 12. Lỗi thường gặp và cách chẩn đoán

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Gradle daemon không khởi động | Gradle Wrapper không hỗ trợ JDK runtime | Chọn JDK được Gradle version hỗ trợ hoặc nâng Wrapper có kiểm soát |
| Plugin không resolve được | Plugin ID/version sai, plugin marker không có trong repository | Kiểm tra plugins DSL, version và pluginManagement.repositories |
| Plugin báo thiếu Gradle API | Plugin version yêu cầu Gradle mới hơn | Đối chiếu yêu cầu plugin, nâng Wrapper hoặc dùng plugin version tương thích |
| UnsupportedClassVersionError khi load plugin | Plugin hoặc dependency được biên dịch bằng Java mới hơn JDK chạy Gradle | Nâng JDK runtime phù hợp hoặc chọn plugin version hỗ trợ JDK hiện tại |
| Compile source thất bại dù Gradle chạy được | Toolchain/JDK compiler không đúng hoặc release API không phù hợp | Kiểm tra toolchain, options.release và Java baseline |
| publishToMavenLocal thành công nhưng Central publish lỗi | Local publication không kiểm tra token/Portal/validation | Kiểm tra plugin Central, credentials, bundle và trạng thái Portal |
| Sources/Javadoc không xuất hiện | Chưa bật withSourcesJar/withJavadocJar hoặc plugin không attach | Kiểm tra publication component và output archive |
| Build thay đổi giữa hai lần chạy | Version động, dependency/plugin chưa được xác minh hoặc Wrapper không được ghim | Pin version, dùng Wrapper, dependency verification và lock phù hợp |
| CI và máy developer khác kết quả | JDK runtime, Gradle Wrapper hoặc environment khác nhau | So sánh gradlew --version, toolchain và biến môi trường |

Khi lỗi xảy ra, thu thập version Gradle/JDK, plugin ID/version, task đang chạy và thông báo lỗi đầu tiên. Không bật log quá chi tiết trong job có token hoặc private key nếu chưa có biện pháp lọc bí mật.

## 13. Ví dụ pipeline CI kiểm tra trước khi publish

Một pipeline có thể chia thành hai lớp: kiểm tra không cần credential và job publish được bảo vệ.

~~~yaml
jobs:
  verify:
    strategy:
      matrix:
        java: [17, 21]
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: ${{ matrix.java }}
      - name: Verify Gradle build
        run: ./gradlew --no-daemon clean check publishToMavenLocal

  publish:
    if: startsWith(github.ref, 'refs/tags/')
    environment: maven-central-release
    needs: verify
    permissions:
      contents: read
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: 21
      - name: Publish
        run: ./gradlew --no-daemon <central-publishing-task>
        env:
          CENTRAL_USERNAME: ${{ secrets.CENTRAL_USERNAME }}
          CENTRAL_PASSWORD: ${{ secrets.CENTRAL_PASSWORD }}
~~~

Đây là cấu trúc minh họa, không phải workflow hoàn chỉnh có thể dán vào mọi dự án:

- `verify` chạy trên ma trận JDK và không nhận Central token.
- `publish` chỉ chạy với tag, sau khi verify thành công và qua protected environment.
- `<central-publishing-task>` phải được thay bằng task thật của plugin Central mà dự án chọn.
- Cấu hình plugin, signing key và các secret khác phải theo tài liệu plugin; không phải mọi plugin dùng cùng tên biến hoặc task.
- Hãy pin action theo chính sách supply-chain của tổ chức; không dùng workflow đặc quyền để chạy mã chưa review từ fork.

Với release thật, cần xác minh artifact được publish chính là artifact từ commit/tag đã kiểm tra. Nếu build lại trong job publish, giữ cùng commit, Wrapper, plugin versions, JDK và cấu hình để tránh sai khác.

## 14. Bài tập thực hành

Một thư viện order-client có cấu hình:

- Gradle Wrapper không được commit; developer dùng Gradle cài toàn cục.
- Plugin publishing khai báo version `1.+`.
- Gradle daemon chạy trên JDK 11.
- Java toolchain chọn JDK 21.
- `options.release` không được đặt.
- CI chỉ chạy trên một runner JDK 21 và publish ngay sau compile.

Hãy đánh giá:

1. Vì sao hai developer có thể chạy hai phiên bản Gradle khác nhau?
2. Plugin version `1.+` gây rủi ro gì cho tính lặp lại của release?
3. JDK 11 có phù hợp để chạy một Gradle version yêu cầu JDK 17 không?
4. Toolchain 21 có tự bảo đảm artifact tương thích Java 17 không?
5. Cần bổ sung kiểm tra nào để biết plugin version đã tương thích với Gradle/JDK?
6. CI nên tách verify và publish như thế nào để Central token chỉ được cấp cho release job?

**Gợi ý:** Commit Gradle Wrapper và ghim distribution cụ thể; ghim plugin version; kiểm tra Gradle runtime JDK theo compatibility matrix; đặt `options.release` theo baseline đã công bố; test trên runtime tối thiểu; xác minh plugin dependency; tách job verify không có token khỏi publish job được bảo vệ.

Một quy trình Gradle phát hành đáng tin cậy cần **ghim plugin version, ghim Gradle Wrapper và kiểm tra JDK chạy Gradle độc lập với Java toolchain của artifact**. Kết hợp dependency verification, compatibility matrix, kiểm tra publication local và consumer smoke test giúp nhóm phát hiện sớm lỗi trước khi gửi deployment bundle lên Maven Central.
