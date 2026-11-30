# Khai báo MavenPublication từ thành phần Java phù hợp

Gradle không yêu cầu nhà phát hành tự ghép JAR và danh sách dependency vào POM bằng tay. Khi áp dụng plugin `maven-publish`, bạn có thể tạo một `MavenPublication` và nối nó với thành phần phần mềm mà plugin Java đã cung cấp bằng `from(components["java"])`. Gradle lấy artifact, các biến thể và dependency từ component đó để tạo publication Maven.

Lựa chọn đúng component là bước quan trọng. Với thư viện Java thông thường, component `java` thường là lựa chọn phù hợp. Nếu thư viện có API công khai và dependency nội bộ, plugin `java-library` giúp mô hình hóa ranh giới `api`/`implementation` để POM phản ánh đúng dependency mà consumer cần. Nếu dự án tạo BOM, component cần publish là `javaPlatform`, không phải `java`.

Bài học thuộc chương **Xuất bản với Gradle** trong quy trình phân phối thư viện JVM lên Maven Central. Mục tiêu là tạo một publication có GAV ổn định, chứa đúng artifact và dependency, sinh POM có thể kiểm tra, rồi xác nhận kết quả trước khi đưa vào quy trình Central publishing.

Sau bài học, bạn có thể:

- Giải thích quan hệ giữa `SoftwareComponent` và `MavenPublication`.
- Chọn `components["java"]` cho library Java và phân biệt với component của BOM hoặc ứng dụng web.
- Cấu hình publication bằng Kotlin DSL và Groovy DSL.
- Đặt GAV, thêm metadata POM và khai báo artifact nguồn/Javadoc đúng cách.
- Hiểu cách dependency `api` và `implementation` được ánh xạ vào POM Maven.
- Sinh POM, kiểm tra publication và thử tiêu thụ artifact trước khi phát hành.

## 1. MavenPublication là gì?

`MavenPublication` là mô hình mô tả **một component sẽ được xuất bản theo định dạng Maven**. Nó nằm trong container `publishing.publications` do plugin `maven-publish` cung cấp.

Một publication thường xác định bốn nhóm thông tin:

1. **Component nguồn:** thành phần phần mềm mà Gradle sẽ xuất bản, ví dụ `components["java"]`.
2. **Định danh:** `groupId`, `artifactId` và `version`.
3. **Artifact bổ sung:** file có classifier hoặc artifact tùy chỉnh nếu consumer thực sự cần.
4. **POM metadata:** tên, mô tả, URL dự án, license, developer, SCM và nội dung POM liên quan.

Ví dụ tối giản:

~~~kotlin
plugins {
    id("java-library")
    id("maven-publish")
}

group = "com.acme.codec"
version = "1.4.0"

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
        }
    }
}
~~~

Ở đây:

- `java-library` tạo thành phần Java tên `java` cùng các variant của thư viện.
- `maven-publish` tạo DSL và task để đóng gói publication theo Maven.
- `create<MavenPublication>("mavenJava")` đăng ký một publication tên `mavenJava`.
- `from(components["java"])` đưa component Java vào publication; Gradle xác định artifact và dependency từ component đó.

**Tên publication không phải artifactId.** `mavenJava` là tên đối tượng cấu hình trong build; nó thường xuất hiện trong tên task. ArtifactId mặc định lấy từ tên project, trừ khi được đặt lại trong publication.

## 2. Chọn plugin Java phù hợp trước khi tạo publication

Gradle có nhiều plugin cho dự án JVM. Component được tạo ra phụ thuộc plugin áp dụng.

| Plugin | Component thường dùng | Phù hợp với |
| --- | --- | --- |
| `java` | `components["java"]` | Dự án Java tạo JAR; mô hình dependency cơ bản |
| `java-library` | `components["java"]` | Thư viện Java có API công khai và cần phân biệt API với implementation dependency |
| `java-platform` | `components["javaPlatform"]` | BOM/platform quản lý version dependency; không chứa mã nguồn hoặc JAR thư viện |
| `war` | `components["web"]` | Ứng dụng web đóng gói WAR |

Với thư viện mà ứng dụng khác sẽ import API, thường nên dùng `java-library`. Plugin này mở rộng plugin `java` và bổ sung cấu hình `api` để biểu diễn dependency được lộ ra qua public API.

Ví dụ:

~~~kotlin
plugins {
    id("java-library")
    id("maven-publish")
}

dependencies {
    api("com.fasterxml.jackson.core:jackson-databind:2.18.2")
    implementation("org.apache.commons:commons-lang3:3.17.0")
}
~~~

Trong ví dụ, consumer có thể cần Jackson khi biên dịch với API của thư viện, còn Commons Lang chỉ được dùng bên trong implementation. Chọn `api` hay `implementation` dựa trên việc kiểu của dependency có xuất hiện trong public API hay không, không dựa vào việc thư viện có gọi dependency đó trong source code.

Nếu dự án chỉ tạo ứng dụng thực thi, không có ý định cung cấp API để module khác phụ thuộc, việc publish component Java như một thư viện có thể không phải kênh phân phối phù hợp. Hãy xác định đối tượng tiêu thụ trước khi tạo publication.

### Khi nào chọn java-platform?

Một BOM được mô hình hóa bằng plugin `java-platform`:

~~~kotlin
plugins {
    id("java-platform")
    id("maven-publish")
}

group = "com.acme.codec"
version = "1.4.0"

dependencies {
    constraints {
        api("com.acme.codec:codec-api:1.4.0")
        api("com.acme.codec:codec-core:1.4.0")
    }
}

publishing {
    publications {
        create<MavenPublication>("mavenBom") {
            from(components["javaPlatform"])
            artifactId = "codec-bom"
        }
    }
}
~~~

`java-platform` tạo component `javaPlatform` và xuất bản BOM dạng POM với `dependencyManagement`. Nó không phải JAR chứa bytecode. Một project không kết hợp `java-platform` với `java` hoặc `java-library`; hãy đặt BOM trong module riêng.

## 3. Cấu hình MavenPublication bằng Kotlin DSL

Với dự án thư viện Java, ví dụ đầy đủ hơn:

~~~kotlin
// build.gradle.kts
plugins {
    id("java-library")
    id("maven-publish")
}

group = "com.acme.codec"
version = "1.4.0"

java {
    withSourcesJar()
    withJavadocJar()
}

dependencies {
    api("com.fasterxml.jackson.core:jackson-databind:2.18.2")
    implementation("org.apache.commons:commons-lang3:3.17.0")
    runtimeOnly("org.slf4j:slf4j-simple:2.0.16")
    testImplementation("org.junit.jupiter:junit-jupiter:5.11.4")
}

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
            artifactId = "codec-core"

            pom {
                name = "Acme Codec Core"
                description = "Thư viện mã hóa và giải mã dữ liệu cho JVM."
                url = "https://github.com/acme/codec"

                licenses {
                    license {
                        name = "Apache License, Version 2.0"
                        url = "https://www.apache.org/licenses/LICENSE-2.0"
                    }
                }

                developers {
                    developer {
                        id = "acme-platform"
                        name = "Acme Platform Team"
                        email = "platform-maintainers@example.org"
                    }
                }

                scm {
                    connection = "scm:git:https://github.com/acme/codec.git"
                    developerConnection = "scm:git:ssh://git@github.com/acme/codec.git"
                    url = "https://github.com/acme/codec"
                }
            }
        }
    }
}
~~~

Các giá trị `com.acme`, version, URL và thông tin liên hệ chỉ là ví dụ; thay bằng dữ liệu thật đã được phép công bố.

Giải thích cấu hình:

- `group` và `version` đặt giá trị mặc định cho project.
- `artifactId = "codec-core"` đặt tên component trong tọa độ Maven.
- `from(components["java"])` lấy JAR và dependency từ component Java.
- `withSourcesJar()` và `withJavadocJar()` thêm các variant artifact tương ứng vào component Java.
- `pom { ... }` bổ sung metadata hiển thị cho consumer và Central.

Không cần tự viết một task JAR khác chỉ để tạo publication thư viện Java thông thường. Component đã kết nối với task và configuration do Java plugin quản lý.

## 4. Cấu hình tương đương bằng Groovy DSL

Nếu dự án dùng `build.gradle`:

~~~groovy
plugins {
    id 'java-library'
    id 'maven-publish'
}

group = 'com.acme.codec'
version = '1.4.0'

java {
    withSourcesJar()
    withJavadocJar()
}

dependencies {
    api 'com.fasterxml.jackson.core:jackson-databind:2.18.2'
    implementation 'org.apache.commons:commons-lang3:3.17.0'
    runtimeOnly 'org.slf4j:slf4j-simple:2.0.16'
    testImplementation 'org.junit.jupiter:junit-jupiter:5.11.4'
}

publishing {
    publications {
        mavenJava(MavenPublication) {
            from components.java
            artifactId = 'codec-core'

            pom {
                name = 'Acme Codec Core'
                description = 'Thư viện mã hóa và giải mã dữ liệu cho JVM.'
                url = 'https://github.com/acme/codec'

                licenses {
                    license {
                        name = 'Apache License, Version 2.0'
                        url = 'https://www.apache.org/licenses/LICENSE-2.0'
                    }
                }

                developers {
                    developer {
                        id = 'acme-platform'
                        name = 'Acme Platform Team'
                        email = 'platform-maintainers@example.org'
                    }
                }

                scm {
                    connection = 'scm:git:https://github.com/acme/codec.git'
                    developerConnection = 'scm:git:ssh://git@github.com/acme/codec.git'
                    url = 'https://github.com/acme/codec'
                }
            }
        }
    }
}
~~~

Hai DSL biểu đạt cùng mô hình publication. Hãy dùng cú pháp đúng với loại file build đang có; không trộn cú pháp Kotlin như `create<MavenPublication>()` vào Groovy DSL hoặc cú pháp Groovy closure vào Kotlin DSL.

## 5. Hiểu tọa độ Maven được tạo từ publication

Nếu không ghi đè, các thuộc tính định danh trong POM được lấy từ project:

| Trường Maven | Giá trị mặc định |
| --- | --- |
| `groupId` | `project.group` |
| `artifactId` | `project.name` |
| `version` | `project.version` |

Có thể đặt lại từng giá trị ngay trong publication:

~~~kotlin
publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])

            groupId = "com.acme.platform"
            artifactId = "codec-core"
            version = "1.4.0"
        }
    }
}
~~~

Trong dự án nhiều module, `project.name` có thể là tên thư mục/module như `core` hoặc `library-impl`. Nếu tên đó không phù hợp làm artifactId công khai, hãy đặt artifactId rõ ràng trong publication.

Cần phân biệt:

- **Tên publication:** `mavenJava`; dùng trong cấu hình và task.
- **GAV:** `com.acme.platform:codec-core:1.4.0`; định danh component mà consumer khai báo.
- **Tên file:** Gradle tạo tên artifact theo định danh publication và classifier, ví dụ `codec-core-1.4.0.jar`.

Không đổi GAV tùy tiện sau khi phát hành. Nếu đổi groupId hoặc artifactId của thư viện đã có consumer, cần có kế hoạch migration và metadata relocation phù hợp, không chỉ đổi một dòng trong build script.

## 6. Component quyết định artifact và dependency nào được đưa vào

`from(components["java"])` có ý nghĩa lớn hơn việc thêm file JAR. Component Java mô tả những gì Gradle cung cấp cho consumer:

- Artifact chính của main feature, thường là JAR.
- Các variant và artifact phụ đã đăng ký, ví dụ sources hoặc Javadoc.
- Các dependency gắn với từng variant.
- Các thuộc tính và thông tin cần thiết để Gradle tạo metadata publication.

Vì vậy, khi tạo publication, nên bắt đầu từ component phù hợp. Nếu tự thêm một file JAR bằng `artifact(...)` mà bỏ qua component, POM có thể thiếu dependency và metadata cần thiết.

Một `MavenPublication` chỉ nhận **một SoftwareComponent** qua `from(...)`. Có thể thêm các artifact tùy chỉnh bằng `artifact(...)`, nhưng không thể gọi `from(components["java"])` rồi tiếp tục gọi `from(components["javaPlatform"])` trong cùng publication để gộp hai component thành một. Nếu cần xuất bản thư viện và BOM, tạo các publication hoặc module riêng phù hợp với từng component.

## 7. API và implementation dependency được đưa vào POM ra sao?

Đây là một lý do quan trọng để dùng `java-library` cho thư viện.

| Gradle configuration | Ý nghĩa | Cách xuất hiện thường thấy trong POM Maven |
| --- | --- | --- |
| `api` | Dependency có kiểu được sử dụng trong public API và cần có trên compile classpath của consumer | `scope=compile` |
| `implementation` | Dependency nội bộ của thư viện nhưng vẫn cần khi chạy | `scope=runtime` |
| `runtimeOnly` | Chỉ cần ở runtime | `scope=runtime` |
| `testImplementation` | Chỉ phục vụ compile/test của chính project | Không được xuất bản như dependency runtime của library |

Ví dụ:

~~~kotlin
dependencies {
    api("com.fasterxml.jackson.core:jackson-databind:2.18.2")
    implementation("org.apache.commons:commons-lang3:3.17.0")
}
~~~

POM sinh ra sẽ có dependency Jackson trong compile scope và Commons Lang trong runtime scope. Điều đó cho phép consumer biên dịch với API mà thư viện công khai, đồng thời nhận dependency implementation khi chạy ứng dụng.

Quy tắc thực tế:

- Nếu public method trả về hoặc nhận một kiểu của dependency, hoặc lớp công khai kế thừa/triển khai kiểu của dependency, dependency đó thường cần là `api`.
- Nếu dependency chỉ xuất hiện trong method body hoặc class nội bộ, thường nên là `implementation`.
- Ưu tiên `implementation` khi có thể để tránh làm phình compile classpath của consumer.
- Không khai báo test framework, mock library hoặc công cụ build trong dependency công khai của thư viện.

Nếu dùng plugin `java` thay vì `java-library`, project không có cùng mô hình tách API/implementation. Khi component cần biểu đạt một thư viện có API công khai, `java-library` giúp mô tả rõ hợp đồng đó hơn.

## 8. Thêm Sources JAR và Javadoc JAR vào component Java

Với yêu cầu phát hành thư viện JVM, source và Javadoc thường là artifact bổ trợ quan trọng. Java plugin cung cấp hai cấu hình:

~~~kotlin
java {
    withSourcesJar()
    withJavadocJar()
}
~~~

Khi bật hai phương thức này, Gradle tạo:

- `sourcesJar`: đóng gói source của main source set, classifier `sources`.
- `javadocJar`: đóng gói output của task Javadoc, classifier `javadoc`.

Các artifact được đăng ký thành variant trên component `java`. Vì publication dùng `from(components["java"])`, các variant tương ứng được đưa vào publication mà không cần gọi `artifact(...)` thêm lần nữa.

Tên file thường có dạng:

~~~text
codec-core-1.4.0.jar
codec-core-1.4.0-sources.jar
codec-core-1.4.0-javadoc.jar
~~~

Đừng nhầm việc tạo source/Javadoc artifact với việc ký và tạo checksum cho bundle. `withSourcesJar()` và `withJavadocJar()` chỉ xử lý artifact tương ứng trong Gradle component. Quy trình Central publishing vẫn phải tạo chữ ký, checksum và đáp ứng yêu cầu metadata hiện hành.

Nếu dự án có Javadoc lỗi do doclint hoặc API phụ thuộc module khác, xử lý task Javadoc và cấu hình toolchain phù hợp. Không nên bỏ Javadoc JAR chỉ để build xanh nếu quy trình phát hành yêu cầu artifact đó.

## 9. Khi nào cần thêm artifact tùy chỉnh?

Có thể thêm file bổ sung vào publication bằng `artifact(...)`. Cách này phù hợp khi artifact là một phần hợp lệ của cùng component và có classifier rõ ràng.

Ví dụ minh họa tạo JAR chứa schema:

~~~kotlin
val schemaJar by tasks.registering(Jar::class) {
    archiveClassifier.set("schemas")
    from(layout.projectDirectory.dir("src/main/schema"))
}

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
            artifactId = "codec-core"
            artifact(schemaJar)
        }
    }
}
~~~

Publication sẽ có artifact chính và một artifact phụ classifier `schemas`. Consumer có thể yêu cầu classifier này khi thực sự cần.

Không thêm mọi file trong thư mục `build` vào publication. Mỗi artifact phụ làm tăng số file, kích thước bundle và nghĩa vụ hỗ trợ. Chỉ thêm source, tài liệu, schema, native library hoặc file khác khi đã xác định consumer và quy tắc tương thích.

Nếu một file cần có tọa độ GAV riêng, hãy cân nhắc một component/publication riêng thay vì gắn classifier vào artifact khác. Classifier vẫn thuộc cùng groupId, artifactId và version; nó không tạo ra một artifactId độc lập.

## 10. Tùy chỉnh POM metadata

`from(components["java"])` tạo phần POM từ project/component, nhưng thông tin mô tả dự án cần được cung cấp đầy đủ. Dùng `pom { ... }` thay vì sửa file POM sinh ra sau mỗi build.

Các trường thường được khai báo:

| Trường POM | Ý nghĩa |
| --- | --- |
| `name` | Tên thư viện hiển thị cho người dùng |
| `description` | Mô tả chức năng và phạm vi |
| `url` | Trang dự án hoặc tài liệu |
| `licenses` | License áp dụng cho artifact |
| `developers` | Nhóm/cá nhân duy trì |
| `scm` | Kết nối tới source repository và revision |

Ví dụ:

~~~kotlin
pom {
    name = "Acme Codec Core"
    description = "Thư viện mã hóa và giải mã dữ liệu cho JVM."
    url = "https://github.com/acme/codec"

    licenses {
        license {
            name = "Apache License, Version 2.0"
            url = "https://www.apache.org/licenses/LICENSE-2.0"
            distribution = "repo"
        }
    }

    developers {
        developer {
            id = "acme-platform"
            name = "Acme Platform Team"
            email = "platform-maintainers@example.org"
        }
    }

    scm {
        connection = "scm:git:https://github.com/acme/codec.git"
        developerConnection = "scm:git:ssh://git@github.com/acme/codec.git"
        url = "https://github.com/acme/codec"
    }
}
~~~

Dùng dữ liệu thật và có quyền công bố. Không đưa token, mật khẩu, private key hoặc URL có credential vào POM. Cấu hình `pom { ... }` ở đây giúp tạo metadata; nó không thay thế việc kiểm tra POM cuối cùng theo yêu cầu Maven Central.

## 11. Publication cho BOM khác publication cho JAR

BOM là một platform component. Không nên tạo BOM bằng cách lấy JAR của thư viện rồi đổi packaging trong POM. Dùng plugin `java-platform` để mô hình hóa dependency constraints.

Ví dụ module BOM:

~~~kotlin
// codec-bom/build.gradle.kts
plugins {
    id("java-platform")
    id("maven-publish")
}

group = "com.acme.codec"
version = "1.4.0"

dependencies {
    constraints {
        api("com.acme.codec:codec-api:1.4.0")
        api("com.acme.codec:codec-core:1.4.0")
    }
}

publishing {
    publications {
        create<MavenPublication>("mavenBom") {
            from(components["javaPlatform"])
            artifactId = "codec-bom"
        }
    }
}
~~~

Gradle tạo POM với `dependencyManagement` chứa các constraint được khai báo trong platform. Consumer Maven có thể import BOM bằng `type=pom` và `scope=import`; consumer Gradle có thể dùng `platform(...)`.

BOM không có source JAR hoặc Javadoc JAR như một library chứa mã nguồn. Vì vậy, chọn component đúng ngay từ đầu sẽ tránh phải chỉnh sửa POM thủ công để biến JAR thành BOM.

## 12. Nhiều module trong một Gradle build

Trong multi-project build, mỗi module có thể tạo một publication riêng. Ví dụ:

~~~text
codec-suite/
├── settings.gradle.kts
├── codec-api/
│   └── build.gradle.kts
├── codec-core/
│   └── build.gradle.kts
└── codec-bom/
    └── build.gradle.kts
~~~

Module `codec-api` và `codec-core` dùng `java-library` và `components["java"]`. Module `codec-bom` dùng `java-platform` và `components["javaPlatform"]`.

Ví dụ module core:

~~~kotlin
// codec-core/build.gradle.kts
plugins {
    id("java-library")
    id("maven-publish")
}

group = "com.acme.codec"
version = "1.4.0"

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
            artifactId = "codec-core"
        }
    }
}
~~~

Tên publication có thể giống nhau trong các project khác nhau vì mỗi project có container publication riêng. Task được tạo theo project path và tên publication. Ví dụ root có thể chạy task của module:

~~~bash
./gradlew :codec-core:generatePomFileForMavenJavaPublication
./gradlew :codec-api:generatePomFileForMavenJavaPublication
~~~

Đừng cấu hình một publication từ component Java của module khác bằng cách tham chiếu nhầm project. Mỗi module cần áp dụng plugin phù hợp và xuất bản component mà chính module đó tạo ra.

## 13. Sinh POM và kiểm tra MavenPublication

Trước khi upload, cần kiểm tra **POM được Gradle sinh ra**, không chỉ kiểm tra nội dung build script.

Với publication tên `mavenJava`:

~~~bash
./gradlew generatePomFileForMavenJavaPublication
~~~

POM mặc định được tạo tại:

~~~text
build/publications/mavenJava/pom-default.xml
~~~

Hãy mở file đó và kiểm tra:

1. `groupId`, `artifactId`, `version` đúng GAV dự kiến.
2. `name`, `description`, `url`, `licenses`, `developers` và `scm` có giá trị chính xác.
3. Dependency `api` xuất hiện ở compile scope và dependency `implementation` ở runtime scope khi dùng `java-library`.
4. Dependency test/build-only không xuất hiện như dependency runtime của consumer.
5. Không có repository private hoặc metadata không được phép công bố.
6. POM không tham chiếu parent hoặc BOM chưa phát hành/không thể phân giải.

Có thể xem task của publication:

~~~bash
./gradlew tasks --all
~~~

Các task thường gặp:

| Task | Tác dụng |
| --- | --- |
| `generatePomFileForMavenJavaPublication` | Sinh POM của publication `mavenJava` |
| `publishMavenJavaPublicationToMavenLocal` | Cài publication vào Maven Local |
| `publish` | Task tổng hợp publish các publication tới các repository đã khai báo |
| `publishToMavenLocal` | Publish các publication vào Maven Local |

Tên task phụ thuộc tên publication và repository đã khai báo. Nếu đổi tên publication thành `releaseLibrary`, task tương ứng cũng đổi theo.

## 14. Phân biệt publication với repository đích

Khai báo `MavenPublication` mô tả **sản phẩm cần xuất bản**. Đích nhận artifact được cấu hình riêng trong `publishing.repositories` hoặc qua plugin/integration chuyên biệt.

Ví dụ repository Maven cục bộ để kiểm tra cấu trúc:

~~~kotlin
publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
        }
    }

    repositories {
        maven {
            name = "staging"
            url = uri(layout.buildDirectory.dir("staging-repository"))
        }
    }
}
~~~

Đoạn trên tạo task publish tới repository staging nằm trong thư mục build. Nó **không tự động publish lên Maven Central**. Central Publisher Portal có quy trình xác thực, validation và publish riêng; cần dùng plugin hoặc quy trình tích hợp Central tương ứng để upload bundle.

Tương tự, `publishToMavenLocal` chỉ đưa publication vào Maven Local trên máy chạy build. Nó hữu ích để kiểm tra consumer cục bộ, nhưng không phải bằng chứng artifact đã được phát hành công khai.

## 15. Những lỗi thường gặp khi khai báo MavenPublication

| Triệu chứng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| `SoftwareComponent with name 'java' not found` | Chưa áp dụng plugin `java` hoặc `java-library` ở project hiện tại | Áp dụng plugin Java trước khi tham chiếu component |
| `SoftwareComponent with name 'javaPlatform' not found` | Project chưa áp dụng `java-platform` | Áp dụng `java-platform` cho module BOM |
| POM có GAV sai | `group`, `project.name`, `version` hoặc publication override không đúng | Đặt rõ group/version ở project và artifactId trong publication |
| POM thiếu dependency | Publication không lấy component phù hợp hoặc dependency bị khai báo sai configuration | Dùng `from(components["java"])` và rà soát `api`/`implementation` |
| Dependency implementation bị lộ vào compile scope | Project dùng `java` hoặc metadata không tách API/implementation như dự kiến | Dùng `java-library` và khai báo dependency đúng ranh giới |
| Không có sources/Javadoc JAR | Chưa gọi `withSourcesJar()` hoặc `withJavadocJar()` | Thêm hai cấu hình vào Java extension và kiểm tra task tương ứng |
| Publication chứa nhiều artifact không cần thiết | Dùng `artifact(...)` cho file build không phải deliverable | Chỉ đăng ký classifier có mục đích tiêu thụ rõ |
| Không thấy task publish | Chưa áp dụng `maven-publish` hoặc chưa cấu hình repository đích | Kiểm tra plugin và `publishing.repositories` |
| POM mẫu đúng nhưng POM sinh ra sai | Giá trị project được kế thừa hoặc publication override sau đó | Mở `pom-default.xml` của đúng publication để tìm giá trị cuối |
| Dùng component Java để tạo BOM | Chọn nhầm loại component | Dùng `java-platform` và `components["javaPlatform"]` |

## 16. Bài thực hành: xuất bản một thư viện Java bằng MavenPublication

Tạo module thử nghiệm `codec-core` có cấu trúc:

~~~text
codec-core/
├── build.gradle.kts
└── src/
    ├── main/
    │   ├── java/
    │   └── resources/
    └── test/
        └── java/
~~~

Thực hiện:

1. Áp dụng `java-library` và `maven-publish`.
2. Đặt `group` là `com.acme.training` và `version` là `0.1.0`.
3. Thêm một API public và một dependency chỉ dùng bên trong implementation.
4. Khai báo `publishing.publications` với publication `mavenJava`.
5. Gọi `from(components["java"])` và đặt `artifactId` là `codec-core`.
6. Bật `withSourcesJar()` và `withJavadocJar()`.
7. Bổ sung metadata POM cho name, description, URL, license, developers và SCM.
8. Chạy `generatePomFileForMavenJavaPublication`.
9. Mở `build/publications/mavenJava/pom-default.xml` và đối chiếu GAV, metadata và dependency scope.
10. Chạy `publishMavenJavaPublicationToMavenLocal` rồi tạo consumer project thử resolve đúng GAV từ Maven Local.
11. Kiểm tra consumer compile được API và runtime nhận dependency implementation.
12. Ghi lại những file xuất bản và các điểm còn cần hoàn thiện trước khi đưa publication vào Central publishing.

Không chạy tác vụ upload Central trong bài thực hành này. Mục tiêu là xác minh component và POM của publication trước khi chuyển sang quy trình xác thực, ký và triển khai.

Câu hỏi tự kiểm tra:

- `MavenPublication` khác `SoftwareComponent` ở điểm nào?
- Vì sao `from(components["java"])` tốt hơn việc chỉ gọi `artifact(tasks.jar)` cho một thư viện Java thông thường?
- Tên publication `mavenJava` có phải artifactId không?
- Khi public API dùng kiểu của một dependency, nên khai báo dependency đó bằng `api` hay `implementation`?
- Vì sao BOM phải dùng `components["javaPlatform"]`?
- `publishToMavenLocal` có chứng minh artifact đã có trên Maven Central không?

## 17. Checklist trước khi đưa publication vào Central publishing

- [ ] Module đã áp dụng đúng plugin: `java-library` cho library hoặc plugin phù hợp cho component khác.
- [ ] `maven-publish` đã được áp dụng.
- [ ] Publication được khai báo trong `publishing.publications` với tên rõ ràng.
- [ ] `from(components["java"])` trỏ tới component Java được tạo bởi module hiện tại.
- [ ] Không gọi nhiều `from(...)` component trong cùng một `MavenPublication`.
- [ ] GAV có groupId, artifactId và version ổn định, đã được xác minh namespace.
- [ ] Dependency API/implementation được khai báo đúng; POM phản ánh đúng compile/runtime.
- [ ] Sources/Javadoc JAR được tạo nếu quy trình phát hành yêu cầu.
- [ ] POM metadata phản ánh đúng license, developer, SCM và trang dự án.
- [ ] POM sinh ra đã được đọc và kiểm tra từ đúng publication.
- [ ] Artifact phụ chỉ được thêm khi có nhu cầu tiêu thụ và classifier phù hợp.
- [ ] BOM dùng `java-platform` và `components["javaPlatform"]`.
- [ ] Publication được thử bằng Maven Local hoặc repository staging và consumer độc lập.
- [ ] Đích Central Publisher Portal được cấu hình qua quy trình publishing phù hợp; không nhầm với repository staging/local.

## Tài liệu tham khảo chính thức

- [Gradle — The Maven Publish Plugin](https://docs.gradle.org/current/userguide/publishing_maven.html): `MavenPublication`, component, POM, task và repository.
- [Gradle — The Java Library Plugin](https://docs.gradle.org/current/userguide/java_library_plugin.html): API/implementation separation và dependency configurations.
- [Gradle — The Java Plugin](https://docs.gradle.org/current/userguide/java_plugin.html): Java component, sources JAR và Javadoc JAR.
- [Gradle — The Java Platform Plugin](https://docs.gradle.org/current/userguide/java_platform_plugin.html): component `javaPlatform` và xuất bản BOM.
- [Gradle — Customizing Publishing](https://docs.gradle.org/current/userguide/publishing_customization.html): bổ sung variant và custom artifact cho component.
- [Gradle API — MavenPublication](https://docs.gradle.org/current/javadoc/org/gradle/api/publish/maven/MavenPublication.html): API của publication, tọa độ mặc định và giới hạn một component trong mỗi publication.
- [Gradle — Variants and Attributes](https://docs.gradle.org/current/userguide/variant_attributes.html): cách Gradle biểu diễn variant khi trao đổi metadata Maven.

