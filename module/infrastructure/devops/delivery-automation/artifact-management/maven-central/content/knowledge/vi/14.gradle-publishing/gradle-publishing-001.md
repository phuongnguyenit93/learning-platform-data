# Vai trò của maven-publish trong tạo publication và metadata

Trong một dự án JVM, Gradle có thể biên dịch mã nguồn và tạo JAR, nhưng một tệp JAR riêng lẻ chưa đủ để người khác sử dụng thư viện qua Maven Central. Consumer cần tọa độ GAV, metadata về dependency, thông tin dự án và các artifact phụ như sources/Javadoc. Plugin **Maven Publish** (`maven-publish`) cung cấp mô hình để biến đầu ra của build thành một **publication** theo định dạng Maven, sinh POM và Gradle Module Metadata, rồi gửi publication tới một Maven-compatible repository đã cấu hình.

Trong chương **Xuất bản với Gradle** của module **DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL**, bài học này tập trung vào vai trò của `maven-publish` trong việc tạo publication và metadata. Người học sẽ phân biệt component với publication, cấu hình `MavenPublication`, xác định GAV, bổ sung POM metadata, hiểu dependency scope và artifact classifier, kiểm tra các tệp được sinh trước khi publish, đồng thời phân biệt việc xuất bản tới một Maven repository với quy trình phát hành lên Central Publisher Portal.

## 1. maven-publish giải quyết phần nào của quy trình?

Một thư viện được phát hành cần nhiều đầu ra phối hợp:

- **Artifact chính:** thường là JAR chứa bytecode và resource.
- **Metadata Maven:** POM mô tả GAV, dependency, license, SCM và thông tin dự án.
- **Gradle Module Metadata:** tệp `.module` giữ các variant và thuộc tính giàu ngữ nghĩa của Gradle.
- **Artifact phụ:** ví dụ `-sources.jar`, `-javadoc.jar` hoặc các biến thể được dự án công bố.
- **Thông tin phân phối:** repository đích và thông tin xác thực cần thiết để chuyển publication tới nơi lưu trữ.

`maven-publish` là Gradle core plugin dùng để mô hình hóa và xuất bản các đầu ra đó theo Maven repository format. Plugin cung cấp extension `publishing`, nơi khai báo các publication và repository đích. Nó cũng tạo các task tương ứng để sinh metadata, publish từng publication và chạy các thao tác tổng hợp.

Có thể hình dung luồng chính:

~~~mermaid
flowchart TD
    A["Plugin build: java-library"] --> B["Software component: java"]
    B --> C["MavenPublication"]
    C --> D["Artifact set: JAR, sources, Javadoc"]
    C --> E["Maven POM"]
    C --> F["Gradle Module Metadata"]
    D --> G["Publication output"]
    E --> G
    F --> G
    G --> H["Maven-compatible repository"]
~~~

Điểm cần nhớ: `maven-publish` định nghĩa **cái gì được xuất bản và metadata mô tả nó**. Cấu hình repository quyết định **xuất bản đi đâu**. Cơ chế ký, xác minh namespace, token Central Portal và quy trình validation của Maven Central là các phần việc liên quan khác.

## 2. Phân biệt component, publication và repository

Ba khái niệm này có vai trò khác nhau trong Gradle:

| Khái niệm | Vai trò | Ví dụ |
| --- | --- | --- |
| Software component | Mô tả sản phẩm mà plugin build cung cấp, gồm artifact và thông tin dependency/variant | `components["java"]` |
| Publication | Cách đóng gói một component hoặc các artifact cụ thể để xuất bản theo một định dạng | `MavenPublication("mavenJava")` |
| Publishing repository | Đích nhận publication | Maven repository nội bộ, repository thử nghiệm dạng file, Maven Local |

Plugin `java` hoặc `java-library` tạo component `java`. Plugin `java-platform` tạo component `javaPlatform` để xuất bản platform/BOM. `maven-publish` không tự đoán module nào là sản phẩm cần phát hành; build script phải chọn component và đăng ký một publication.

Tên publication là tên nội bộ trong build, dùng để tạo task và phân biệt các publication. Ví dụ publication tên `mavenJava` không có nghĩa artifactId của nó phải là `mavenJava`. Tọa độ cuối cùng được xác định bởi `groupId`, `artifactId`, `version` của publication.

Một project có thể tạo nhiều publication. Ví dụ một module có thể công bố publication Maven cho thư viện Java, publication khác cho BOM, hoặc publication dành cho một biến thể đóng gói riêng. Mỗi publication phải có tọa độ và tập artifact hợp lệ, không được vô tình tạo hai publication trùng định danh trong cùng một repository.

## 3. Bật plugin và khai báo GAV

Ví dụ Kotlin DSL trong `build.gradle.kts`:

~~~kotlin
plugins {
    id("java-library")
    id("maven-publish")
}

group = "com.acme.libs"
version = "1.0.0"

java {
    withSourcesJar()
    withJavadocJar()
}
~~~

`java-library` tạo component Java library và các configuration cho API/implementation. `maven-publish` bổ sung mô hình publication. `withSourcesJar()` và `withJavadocJar()` yêu cầu Gradle tạo artifact mã nguồn và Javadoc; nếu không bật hoặc tự cấu hình artifact tương ứng, `maven-publish` không tự tạo hai JAR này chỉ vì publication đã tồn tại.

Theo mặc định, Gradle ánh xạ thuộc tính dự án sang tọa độ trong POM:

| Trường Maven | Giá trị mặc định trong Gradle |
| --- | --- |
| `groupId` | `project.group` |
| `artifactId` | `project.name` |
| `version` | `project.version` |

Ví dụ nếu `rootProject.name` hoặc tên subproject thay đổi, `project.name` cũng có thể đổi và làm artifactId khác với dự kiến. Với thư viện phát hành công khai, nên khai báo artifactId rõ ràng trong publication để tránh phụ thuộc ngoài ý muốn vào tên thư mục hoặc tên project.

Có thể ghi đè từng trường GAV ngay trên `MavenPublication`. Trước khi publish, kiểm tra GAV khớp namespace đã xác minh, tên module trong tài liệu và kế hoạch version của dự án.

## 4. Tạo MavenPublication từ software component

Ví dụ đầy đủ hơn:

~~~kotlin
plugins {
    id("java-library")
    id("maven-publish")
}

group = "com.acme.libs"
version = "1.0.0"

java {
    withSourcesJar()
    withJavadocJar()
}

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
            artifactId = "vector-core"
        }
    }
}
~~~

`create<MavenPublication>("mavenJava")` đăng ký một publication có tên nội bộ `mavenJava`. `from(components["java"])` lấy component Java làm nguồn. Từ component, Gradle xác định artifact chính, các variant được công bố và dependency tương ứng để sinh metadata. Với ví dụ này, publication thường gồm JAR chính cùng sources/Javadoc đã được bật trong khối `java`.

`from(component)` là cách nên bắt đầu với một thư viện Java thông thường vì Gradle có thể giữ liên kết giữa artifact và dependency model. Nếu chỉ tạo publication bằng cách đính kèm một file JAR rời, build phải tự chịu trách nhiệm mô tả tọa độ và metadata liên quan; dễ thiếu thông tin dependency.

### 4.1. Tùy chỉnh tọa độ publication

Có thể đặt các thuộc tính trực tiếp:

~~~kotlin
publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])

            groupId = "com.acme.libs"
            artifactId = "vector-core"
            version = "1.0.0"
        }
    }
}
~~~

Nếu `group` và `version` đã được khai báo ở project thì không cần lặp lại trừ khi publication có chủ đích dùng tọa độ khác. Việc override cần được ghi nhận vì tọa độ trong POM sẽ theo publication. Không nên để group/version của project và publication khác nhau mà không có lý do rõ ràng.

## 5. Publication tạo POM và Gradle Module Metadata

Khi xuất bản lên Maven repository, Gradle có thể tạo hai dạng metadata:

| Tệp | Công cụ tiêu thụ chính | Nội dung |
| --- | --- | --- |
| `vector-core-1.0.0.pom` | Maven và các công cụ hiểu Maven POM | GAV, dependencies, scope và metadata Maven |
| `vector-core-1.0.0.module` | Gradle | Variants, attributes, capabilities, dependency constraints và dependency theo variant |

POM giúp tương thích với hệ sinh thái Maven. Gradle Module Metadata (GMM) thể hiện tốt hơn mô hình dependency của Gradle, nhất là khi component có nhiều variant hoặc dùng các khái niệm không ánh xạ hoàn toàn sang POM.

Khi dùng `maven-publish`, Gradle tự động xuất bản Gradle Module Metadata cùng POM. POM có marker để Gradle nhận biết rằng metadata `.module` tồn tại và có thể sử dụng nó. Maven không cần đọc GMM; Maven tiếp tục dùng POM theo chuẩn của nó.

**Không coi POM và `.module` là hai bản sao hoàn toàn giống nhau.** POM là định dạng tương thích rộng nhưng có giới hạn biểu diễn; GMM có thể giữ thêm thông tin về variant và dependency constraints. Khi kiểm tra publication, hãy xem cả hai tệp nếu dự án cần hỗ trợ Gradle và Maven.

## 6. Metadata POM: mô tả dự án và nguồn gốc

POM không chỉ là nơi ghi GAV. Với thư viện công khai, metadata giúp người dùng nhận diện dự án, license, người duy trì và repository mã nguồn. `MavenPublication.pom { ... }` cung cấp DSL có kiểu dữ liệu để cấu hình những trường này.

~~~kotlin
publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
            artifactId = "vector-core"

            pom {
                name.set("Vector Core")
                description.set("Core vector operations for JVM applications.")
                url.set("https://example.org/vector-core")

                licenses {
                    license {
                        name.set("Apache License, Version 2.0")
                        url.set("https://www.apache.org/licenses/LICENSE-2.0.txt")
                        distribution.set("repo")
                    }
                }

                developers {
                    developer {
                        id.set("release-maintainer")
                        name.set("Example Release Maintainer")
                        organization.set("Example Engineering")
                        organizationUrl.set("https://example.org")
                        roles.set(listOf("maintainer", "release-manager"))
                    }
                }

                scm {
                    connection.set("scm:git:https://github.com/acme-example/vector-core.git")
                    developerConnection.set("scm:git:ssh://git@github.com/acme-example/vector-core.git")
                    url.set("https://github.com/acme-example/vector-core")
                    tag.set("vector-core-1.0.0")
                }
            }
        }
    }
}
~~~

Các domain và danh tính trong ví dụ là placeholder, cần thay bằng thông tin thật đã được tổ chức phê duyệt. Không công bố email cá nhân, credential hoặc thông tin riêng trong POM. `scm.tag` nên trỏ tới tag release cụ thể tương ứng với source tạo artifact.

Một số metadata POM thường được review:

- `name`, `description`, `url`: nhận diện và mô tả dự án.
- `licenses`: license áp dụng cho source và artifact.
- `developers`: người hoặc nhóm chịu trách nhiệm phát triển.
- `scm`: URL repository, cách kết nối và tag release.
- `issueManagement`, `ciManagement`: thông tin theo dõi lỗi và hệ thống CI nếu dự án muốn công bố.

`pom { }` nên là lựa chọn đầu tiên. `pom.withXml { ... }` cho phép can thiệp trực tiếp XML nhưng là cách cấp thấp hơn; chỉ dùng khi DSL chưa hỗ trợ trường hợp cần thiết. Chỉnh XML thủ công có thể tạo phần tử trùng, sai thứ tự hoặc sai namespace nếu không kiểm tra POM sinh ra.

## 7. Metadata dependency: api, implementation và Maven scope

Với plugin `java-library`, cách khai báo dependency ảnh hưởng đến metadata mà publication công bố.

~~~kotlin
dependencies {
    api("org.slf4j:slf4j-api:2.0.13")
    implementation("com.google.guava:guava:33.2.1-jre")
    runtimeOnly("org.example:runtime-adapter:1.0.0")
}
~~~

Các tọa độ trong ví dụ minh họa cách khai báo; chọn phiên bản thực tế theo chính sách dependency của dự án.

| Gradle configuration | Ý nghĩa khi phát triển | Ánh xạ phổ biến trong POM |
| --- | --- | --- |
| `api` | Dependency xuất hiện trong public API, cần cho consumer biên dịch khi dùng API đó | `compile` |
| `implementation` | Dependency cần cho phần triển khai và runtime, không được phơi ra như public compile API | `runtime` |
| `runtimeOnly` | Chỉ cần khi chạy | `runtime` |
| `compileOnly` | Chỉ cần khi biên dịch project, không phải runtime dependency của consumer | Không được công bố như dependency runtime thông thường |
| `compileOnlyApi` | Cần trên compile classpath của consumer nhưng không cần lúc runtime | Không có scope Maven tương đương hoàn toàn; kiểm tra POM và GMM đã sinh |

Maven POM không có mô hình `api`/`implementation` giống Gradle. Với publication từ `java-library`, Gradle ánh xạ `api` dependencies sang scope `compile` và `implementation` dependencies sang scope `runtime`. Gradle Module Metadata giữ được mô hình variant chi tiết hơn.

`compileOnlyApi` là trường hợp cần chú ý: dependency phải có mặt khi consumer biên dịch public API nhưng không cần ở runtime. Maven không có scope bắc cầu tương đương hoàn toàn cho semantics này. Vì vậy, nếu dùng configuration này, hãy đọc cảnh báo tương thích metadata của Gradle và kiểm tra cả POM lẫn GMM thay vì giả định hai định dạng thể hiện giống nhau.

Hãy dùng `api` khi kiểu dữ liệu của dependency xuất hiện trong chữ ký public API, superclass/interface công khai hoặc contract mà consumer phải nhìn thấy lúc biên dịch. Dùng `implementation` khi dependency chỉ phục vụ nội bộ. Nếu đưa mọi dependency vào `api`, consumer có thể nhận một compile classpath lớn và phụ thuộc vào implementation detail. Nếu khai báo một dependency cần cho public API thành `implementation`, consumer Maven có thể không biên dịch được khi gọi API có kiểu từ dependency đó.

### 7.1. Version được ghi trong metadata

Mặc định, Gradle công bố version được khai báo trong dependency declaration. Nếu build dùng dynamic version, resolution rule, dependency locking hoặc conflict resolution, version đã resolve có thể khác version khai báo. `versionMapping` cho phép publication dùng version đã resolve cho một số usage/variant.

Vì vậy, cần quyết định có chủ đích metadata sẽ phản ánh version khai báo hay version thực tế đã được kiểm thử. Với release thư viện, tránh để dependency version động khiến người tiêu thụ có thể nhận kết quả khác nhau theo thời điểm.

## 8. Artifact phụ và classifier trong publication

Publication có thể gồm artifact chính và artifact phụ. Khi dùng Java plugin, `withSourcesJar()` và `withJavadocJar()` tạo các artifact phụ chuẩn:

| Tên file ví dụ | Classifier | Mục đích |
| --- | --- | --- |
| `vector-core-1.0.0.jar` | Không có | Binary chính |
| `vector-core-1.0.0-sources.jar` | `sources` | Mã nguồn |
| `vector-core-1.0.0-javadoc.jar` | `javadoc` | Tài liệu API |

Với artifact tùy chỉnh, có thể dùng `artifact(...)`:

~~~kotlin
val testFixturesJar = tasks.register<Jar>("testFixturesJar") {
    archiveClassifier.set("test-fixtures")
    from(sourceSets["testFixtures"].output)
}

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
            artifact(testFixturesJar)
        }
    }
}
~~~

Ví dụ trên cần có source set `testFixtures` được tạo bởi cấu hình/plugin tương ứng; không thể dùng `sourceSets["testFixtures"]` nếu project chưa định nghĩa source set đó. Mỗi artifact tùy chỉnh cần classifier/extension duy nhất trong publication.

Có một khác biệt quan trọng: artifact được đính kèm trực tiếp bằng `artifact(...)` có thể được xuất bản **ngoài ngữ cảnh variant**. POM Maven không mô tả đầy đủ thông tin variant cho artifact phụ này; consumer thường phải yêu cầu nó bằng classifier. Nếu artifact là một variant mà Gradle consumer cần chọn tự động, hãy cân nhắc bổ sung variant vào software component bằng API phù hợp thay vì chỉ đính kèm file rời.

## 9. Tạo nhiều publication và chọn đúng component

Một build có thể có nhiều component. Ví dụ:

- `java` từ `java` hoặc `java-library`: thư viện JAR.
- `javaPlatform` từ `java-platform`: platform/BOM quản lý dependency version.
- Component tùy chỉnh: sản phẩm do plugin hoặc build logic tự định nghĩa.

Ví dụ publication BOM:

~~~kotlin
plugins {
    id("java-platform")
    id("maven-publish")
}

group = "com.acme.libs"
version = "1.0.0"

javaPlatform {
    allowDependencies()
}

dependencies {
    constraints {
        api("org.slf4j:slf4j-api:2.0.13")
        api("com.google.guava:guava:33.2.1-jre")
    }
}

publishing {
    publications {
        create<MavenPublication>("platformBom") {
            from(components["javaPlatform"])
            artifactId = "platform-bom"
        }
    }
}
~~~

Publication này xuất bản metadata platform dưới dạng POM packaging phù hợp BOM; nó không phải một JAR thư viện chứa class. Consumer Maven có thể import BOM trong `dependencyManagement`, còn Gradle có thể dùng `platform(...)`.

Không dùng `from(components["java"])` cho BOM chỉ vì muốn tạo một POM. Chọn đúng component sẽ giúp Gradle sinh metadata phản ánh đúng vai trò của sản phẩm.

## 10. Repository đích và các task được tạo

Repository dùng để **tải dependency vào build** và repository dùng để **nhận publication** là hai cấu hình khác nhau. Trong `maven-publish`, repository đích được khai báo bên trong `publishing.repositories`.

Ví dụ tạo repository Maven dạng file để thử nghiệm cục bộ:

~~~kotlin
publishing {
    repositories {
        maven {
            name = "localTest"
            url = uri(layout.buildDirectory.dir("test-repo"))
        }
    }
}
~~~

Với publication tên `mavenJava` và repository tên `localTest`, Gradle tạo các task tương ứng:

| Task | Vai trò |
| --- | --- |
| `generatePomFileForMavenJavaPublication` | Sinh POM cho publication |
| `generateMetadataFileForMavenJavaPublication` | Sinh Gradle Module Metadata |
| `publishMavenJavaPublicationToLocalTestRepository` | Publish publication tới repository `localTest` |
| `publishMavenJavaPublicationToMavenLocal` | Đưa publication vào Maven Local |
| `publishToMavenLocal` | Task tổng hợp cho các publication tới Maven Local |
| `publish` | Task tổng hợp publish tới các repository được khai báo trong `publishing.repositories` |

Task cụ thể được sinh từ tên publication và repository. Dùng `./gradlew tasks --all` để xem task của build thực tế; không đoán tên nếu publication/repository được đặt tên khác.

## 11. Kiểm tra publication trước khi phát hành

Không cần gửi artifact lên repository công khai để xem POM. Có thể sinh và review metadata trước:

~~~bash
./gradlew generatePomFileForMavenJavaPublication
./gradlew generateMetadataFileForMavenJavaPublication
~~~

POM mặc định thường nằm tại:

~~~text
build/publications/mavenJava/pom-default.xml
~~~

Kiểm tra:

- GAV có đúng namespace, artifactId và release version không?
- `name`, `description`, `url`, license, developers và SCM có chính xác không?
- Dependencies có đúng scope và version không?
- Sources/Javadoc có được đính kèm nếu publication cần không?
- `.module` có các variant/attributes phù hợp không?
- Artifact tùy chỉnh có classifier/extension đúng không?
- Có metadata hoặc file không mong muốn bị đưa vào publication không?

Tiếp theo, publish vào Maven Local để thử:

~~~bash
./gradlew publishToMavenLocal
~~~

Maven Local thường nằm trong `~/.m2/repository`. Có thể tạo một consumer Maven/Gradle riêng, khai báo dependency bằng đúng GAV và kiểm tra phân giải, biên dịch, runtime. Điều này giúp phát hiện POM thiếu dependency hoặc artifact/classifier không đúng trước khi phát hành công khai.

Hoặc publish vào repository file `build/test-repo` đã khai báo, sau đó dùng một consumer trỏ tới repository đó. Cách này hữu ích khi cần kiểm tra nội dung layout mà không làm bẩn Maven Local mặc định.

## 12. maven-publish và Maven Central Publisher Portal

Cần phân biệt hai việc:

1. `maven-publish` tạo publication và publish tới một Maven-compatible repository theo giao thức/repository configuration của Gradle.
2. Maven Central hiện dùng Central Publisher Portal để nhận deployment bundle, validation và publish release.

Theo tài liệu Sonatype hiện hành, **chưa có Gradle plugin chính thức của Sonatype cho Central Publisher Portal**. Sonatype liệt kê một số plugin cộng đồng như JReleaser và các lựa chọn khác, đồng thời nêu rõ các plugin đó không được Sonatype hỗ trợ chính thức. Xem [Sonatype — Publishing by Using a Gradle Plugin](https://central.sonatype.org/publish/publish-portal-gradle/).

Do đó, không coi khối `publishing.repositories { maven { url = ... } }` thông thường là toàn bộ cấu hình phát hành lên Central Portal. Dự án có thể dùng `maven-publish` để tạo component, POM và artifact, sau đó dùng một tích hợp Portal phù hợp (plugin cộng đồng, JReleaser hoặc Publisher API) để tạo/upload bundle và theo dõi validation theo tài liệu của công cụ đó.

Từ ngày 30/06/2025, Maven Central không còn hỗ trợ legacy deployment protocol dùng bởi Maven Deploy Plugin. Vì vậy, một cấu hình Gradle chỉ trỏ tới endpoint OSSRH cũ không phải cách phát hành Central hiện hành. Xác nhận quy trình Portal, namespace, token, chữ ký và validation trước khi release.

`maven-publish` cũng không tự đảm bảo mọi prerequisite của Central. Dự án vẫn cần cấu hình sources/Javadoc, POM metadata bắt buộc, chữ ký PGP và checksum theo yêu cầu; tích hợp Portal có thể hỗ trợ tạo bundle/checksum nhưng không thay thế việc kiểm tra đầu ra. Xem [Sonatype — Publishing Requirements](https://central.sonatype.org/publish/requirements/).

## 13. Các nhầm lẫn thường gặp

| Nhầm lẫn | Thực tế | Cách xử lý |
| --- | --- | --- |
| Tên publication là artifactId | Publication name là tên nội bộ; artifactId là tọa độ Maven | Đặt `artifactId` rõ ràng trong `MavenPublication` |
| Chỉ cần `from(components["java"])` là đủ cho Central | Component tạo artifact/metadata nhưng không tự hoàn tất mọi yêu cầu Central | Kiểm tra POM, sources/Javadoc, chữ ký và bundle |
| POM và `.module` giống nhau | POM có giới hạn; GMM giữ variant/attribute của Gradle | Kiểm tra cả hai nếu hỗ trợ cả Maven và Gradle |
| Thêm `artifact(file)` sẽ tự tạo variant | Artifact gắn trực tiếp có thể ở ngoài variant context | Dùng component variant khi consumer cần lựa chọn variant |
| `repositories { }` và `publishing.repositories { }` là một | Một khối phục vụ resolve dependency, khối còn lại là đích publish | Đặt repository ở đúng phạm vi |
| `publishToMavenLocal` đã phát hành lên Central | Task chỉ cài publication vào Maven Local | Dùng Portal publishing workflow riêng |
| `maven-publish` tự ký artifact | Plugin publication không tự thay thế cấu hình Signing/PGP | Tích hợp Signing Plugin hoặc công cụ ký phù hợp |
| Publish thành công tới repository nội bộ nghĩa là Central chấp nhận | Repository nội bộ không nhất thiết áp dụng validation của Central | Kiểm tra bundle với Portal trước release |

## 14. Bài tập thực hành và câu hỏi tự kiểm tra

**Bài tập.** Một nhóm có thư viện Java tên `vector-core`, namespace `com.acme.libs`, version `1.0.0`. Nhóm muốn publish binary, sources, Javadoc và POM có license, developers, SCM. Hãy:

1. Áp dụng `java-library` và `maven-publish`.
2. Đặt `group`, `version` và `artifactId` đúng GAV dự kiến.
3. Bật `withSourcesJar()` và `withJavadocJar()`.
4. Tạo `MavenPublication` từ `components["java"]`.
5. Khai báo POM metadata gồm `name`, `description`, `url`, `licenses`, `developers` và `scm`.
6. Cấu hình repository file `localTest` để thử publish.
7. Chạy các task generate POM/Module Metadata, đọc nội dung và xác nhận dependencies.
8. Chạy `publishToMavenLocal` hoặc publish vào repository file, sau đó kiểm tra bằng một consumer độc lập.
9. Viết ghi chú chỉ rõ phần nào do `maven-publish` tạo, phần nào cần Signing/Portal integration riêng.

**Câu 1.** `from(components["java"])` đóng vai trò gì trong một `MavenPublication`?

**Đáp án:** Nó chọn software component Java làm nguồn publication. Gradle dùng component để xác định artifact và dependency/variant metadata cần công bố.

**Câu 2.** Nếu project tên `core` nhưng artifactId cần là `vector-core`, nên cấu hình ở đâu?

**Đáp án:** Đặt `artifactId = "vector-core"` trong `MavenPublication`. Mặc định artifactId lấy từ `project.name`, nên cần override khi tên module khác tọa độ phát hành.

**Câu 3.** Vì sao phải xem cả POM và Gradle Module Metadata?

**Đáp án:** POM phục vụ Maven và công cụ tương thích Maven; GMM lưu thêm thông tin variant/attributes và dependency model của Gradle. Hai định dạng không biểu diễn cùng mức thông tin.

**Câu 4.** `implementation` được ánh xạ thế nào vào POM khi xuất bản Java library?

**Đáp án:** Thông thường thành dependency scope `runtime`; `api` được ánh xạ thành `compile`. Điều này giúp consumer nhận dependency đúng ở compile/runtime classpath.

**Câu 5.** `publishToMavenLocal` có đưa artifact lên Maven Central không?

**Đáp án:** Không. Nó cài publication vào Maven Local trên máy đang chạy. Central Publisher Portal cần quy trình upload/validation riêng.

**Câu 6.** Tại sao `maven-publish` chưa đủ để phát hành lên Central Portal?

**Đáp án:** Plugin tạo publication và hỗ trợ Maven-compatible repository, nhưng không tự cung cấp toàn bộ quy trình Portal, xác minh namespace, token, chữ ký và validation. Sonatype hiện chưa có Gradle plugin Portal chính thức; cần tích hợp được hỗ trợ theo chính sách dự án hoặc dùng giải pháp cộng đồng/API.

---

## Tài liệu tham khảo chính thức

- [Gradle — The Maven Publish Plugin](https://docs.gradle.org/current/userguide/publishing_maven.html)
- [Gradle — Customizing Publishing](https://docs.gradle.org/current/userguide/publishing_customization.html)
- [Gradle — Gradle Module Metadata](https://docs.gradle.org/current/userguide/publishing_gradle_module_metadata.html)
- [Gradle — The Java Library Plugin](https://docs.gradle.org/current/userguide/java_library_plugin.html)
- [Gradle — MavenPublication API](https://docs.gradle.org/current/dsl/org.gradle.api.publish.maven.MavenPublication.html)
- [Sonatype — Publishing by Using a Gradle Plugin](https://central.sonatype.org/publish/publish-portal-gradle/)
- [Sonatype — Publishing Requirements](https://central.sonatype.org/publish/requirements/)

Các API DSL và quy trình Portal có thể thay đổi theo phiên bản Gradle/Sonatype. Hãy dùng Gradle Wrapper của dự án, đọc tài liệu tương ứng với phiên bản đang chạy và kiểm tra publication output trước mỗi release.

**Nguyên tắc áp dụng:** Hãy dùng `maven-publish` để mô tả rõ component, publication, GAV, artifact và metadata. Sinh POM/GMM, kiểm tra dependency model và thử bằng consumer độc lập trước khi giao publication cho bước ký và tích hợp Central Publisher Portal.

