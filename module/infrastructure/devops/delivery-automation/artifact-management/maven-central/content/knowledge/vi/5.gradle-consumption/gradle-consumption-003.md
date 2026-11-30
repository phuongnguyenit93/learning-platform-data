# Quản lý kho tập trung qua `dependencyResolutionManagement` trong Gradle

Khi một dự án JVM gồm nhiều module, việc mỗi `build.gradle(.kts)` tự khai báo `repositories { ... }` dễ gây sai lệch: module A lấy thư viện từ Maven Central, module B ưu tiên repository nội bộ, còn một plugin có thể thêm repository khác. Kết quả là cùng một tọa độ `groupId:artifactId:version` (GAV) có thể được tra cứu theo những quy tắc khác nhau, khiến build khó tái lập và khó kiểm toán nguồn gốc.

Trong Gradle, `dependencyResolutionManagement` của **settings script** cho phép quản lý tập trung các repository phục vụ **phân giải dependency của dự án** và thiết lập cách xử lý khi một project tự khai báo repository. Đây là kiến thức thuộc chương **Sử dụng với Gradle** của module **DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL**, hướng tới việc tiêu thụ và xuất bản thư viện JVM qua Maven Central, hiểu GAV, metadata POM, nguồn gốc artifact và tích hợp CI/CD đáng tin cậy.

Mục tiêu sau bài học: cấu hình repository một lần cho toàn bộ multi-project build, hiểu ba `repositoriesMode`, phân biệt các phạm vi repository, giới hạn kho được phép cung cấp dependency, xử lý thông tin xác thực an toàn và kiểm tra dependency thực tế đã resolve.

## 1. Vì sao phải quản lý repository ở cấp settings?

Một Gradle multi-project build thường có cấu trúc:

~~~text
jvm-application/
├── settings.gradle.kts
├── build.gradle.kts
├── gradle/
│   └── wrapper/
├── app/
│   └── build.gradle.kts
└── core/
    └── build.gradle.kts
~~~

Với kiểu cấu hình cũ, mỗi module có thể chứa:

~~~kotlin
// app/build.gradle.kts
repositories {
    mavenCentral()
}
~~~

Nếu `core/build.gradle.kts` quên khai báo `mavenCentral()`, việc phân giải dependency có thể thất bại. Nếu một project thêm kho nội bộ đứng trước Maven Central, nguồn tải thực tế có thể khác với kỳ vọng của nhóm phụ trách build. Khi số module tăng, việc rà soát từng nơi trở nên tốn công.

`dependencyResolutionManagement` giải quyết vấn đề quản trị này bằng cách đặt chính sách chung trong `settings.gradle.kts` hoặc `settings.gradle`, nơi Gradle đọc khi khởi tạo build.

Các lợi ích chính:

- Mọi project thuộc cùng một build dùng cùng danh sách repository cho dependency thông thường khi chính sách được áp dụng.
- Đội kỹ thuật có thể xác định rõ repository công khai, mirror và kho nội bộ được chấp nhận.
- Quy tắc ưu tiên và giới hạn nhóm artifact được nhìn thấy ở một nơi.
- CI và máy phát triển dễ đối chiếu cấu hình hơn; thay đổi nguồn phân phối có thể được review trong một tệp.
- `RepositoriesMode.FAIL_ON_PROJECT_REPOS` có thể phát hiện project hoặc plugin thêm repository ngoài nơi được quản lý.

**Giới hạn phạm vi:** chính sách trong một settings script áp dụng cho các project của **build đó**. Một included build trong composite build có settings riêng, vì vậy không được mặc nhiên cho rằng nó kế thừa chính sách repository từ build chứa nó.

## 2. Cấu hình tối thiểu với Maven Central

### 2.1. Kotlin DSL: `settings.gradle.kts`

~~~kotlin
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

rootProject.name = "jvm-application"
include(":app", ":core")
~~~

Ý nghĩa từng thành phần:

| Cấu hình | Tác dụng |
| --- | --- |
| `pluginManagement.repositories` | Tìm các plugin được yêu cầu qua cơ chế Plugin DSL; là phạm vi repository riêng |
| `dependencyResolutionManagement.repositories` | Tìm dependency của các project như thư viện Java/Kotlin từ Maven Central |
| `repositoriesMode.set(...)` | Quyết định Gradle phản ứng ra sao nếu project khai báo repository riêng |
| `rootProject.name`, `include(...)` | Định danh root project và đăng ký các subproject trong build |

`mavenCentral()` trỏ đến Maven Central qua HTTPS theo cấu hình tích hợp của Gradle. Đoạn trên chỉ là phần cấu hình kho; để tải được một dependency cụ thể, project vẫn phải khai báo tọa độ và configuration tương ứng.

Ví dụ `app/build.gradle.kts`:

~~~kotlin
plugins {
    application
}

dependencies {
    implementation("org.apache.commons:commons-lang3:3.14.0")
}

application {
    mainClass.set("com.example.app.Main")
}
~~~

Đây là **phiên bản dependency minh họa**, không phải đề xuất rằng `3.14.0` luôn là phiên bản phù hợp hoặc mới nhất. Trong ví dụ này, dependency sẽ được tìm từ Maven Central theo cấu hình settings, miễn là network và repository hoạt động. Project không cần lặp lại `repositories { mavenCentral() }`.

Nếu ví dụ chỉ nhằm kiểm tra resolution và chưa có lớp `com.example.app.Main`, có thể dùng plugin `java-library` thay cho `application`, và bỏ khối `application { ... }` để tránh yêu cầu chạy ứng dụng chưa tồn tại.

### 2.2. Groovy DSL: `settings.gradle`

Hai DSL thực hiện cùng một chủ đích; chọn dạng đúng với project hiện có:

~~~groovy
dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)

    repositories {
        mavenCentral()
    }
}

rootProject.name = 'jvm-application'
include 'app', 'core'
~~~

Trong `app/build.gradle`, một dependency Groovy tương ứng là:

~~~groovy
plugins {
    id 'java-library'
}

dependencies {
    implementation 'org.apache.commons:commons-lang3:3.14.0'
}
~~~

Mẫu này phù hợp với các phiên bản Gradle hiện đại hỗ trợ `dependencyResolutionManagement`. Khi dùng Gradle quá cũ, cần kiểm tra khả năng hỗ trợ của phiên bản Wrapper thực tế và lên kế hoạch nâng cấp thay vì sao chép cú pháp mà chưa thử.

## 3. Ba chế độ `repositoriesMode`: chọn quy tắc quản trị

Thuộc tính `repositoriesMode` trả lời câu hỏi: **Nếu một project tự khai báo repository, Gradle sẽ làm gì?**

| Chế độ | Hành vi chính | Khi nên cân nhắc |
| --- | --- | --- |
| `RepositoriesMode.PREFER_PROJECT` | Repository của project được ưu tiên; nếu project có khai báo repositories, danh sách từ settings không được dùng cho project đó | Tương thích khi chuyển đổi một build cũ có nhiều cấu hình tại project |
| `RepositoriesMode.PREFER_SETTINGS` | Repository từ settings được ưu tiên; repository mà project thêm sẽ bị bỏ qua, thường kèm cảnh báo | Giai đoạn chuyển đổi hoặc cần giữ build hoạt động nhưng chưa dọn hết cấu hình cũ |
| `RepositoriesMode.FAIL_ON_PROJECT_REPOS` | Phát sinh lỗi khi có project hoặc plugin cố thêm repository ở cấp project | Muốn thực thi chính sách tập trung chặt chẽ và phát hiện sai lệch sớm |

Nếu không thiết lập, hành vi mặc định là `PREFER_PROJECT`. Vì vậy, chỉ thêm `repositories { mavenCentral() }` vào settings **chưa đủ để cấm** một subproject khai báo repository khác.

### 3.1. Ví dụ khi gặp khai báo trùng

Giả sử settings đã có:

~~~kotlin
dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
    repositories {
        mavenCentral()
    }
}
~~~

Một subproject sau đó khai báo:

~~~kotlin
repositories {
    mavenLocal()
}
~~~

Build sẽ báo lỗi do project đã khai báo repository, ngay cả khi repository thêm vào có vẻ hợp lệ. Cách sửa đúng trong phạm vi quy tắc này là **loại bỏ khối `repositories` khỏi project**, rồi khai báo kho thực sự cần dùng trong settings sau khi đã được chấp thuận. Việc đổi chế độ sang `PREFER_PROJECT` chỉ để làm mất lỗi có thể khiến chính sách tập trung không còn hiệu lực.

Lỗi cũng có thể xuất hiện khi một plugin áp dụng cho project thêm repository gián tiếp. Khi đó cần xác định plugin và lý do nó thêm kho; tùy plugin, có thể cấu hình để plugin ngừng thêm repository hoặc điều chỉnh kiến trúc build. Không nên tự động xóa cấu hình mà plugin thật sự cần cho một cơ chế khác, chẳng hạn kho phục vụ plugin hoặc buildscript.

### 3.2. Chọn chế độ khi di chuyển hệ thống

Một chiến lược chuyển đổi có thể là:

1. Thu thập các repository đang được khai báo trong build scripts và plugin áp dụng.
2. Chuyển các repository cần thiết sang settings; quyết định thứ tự, phạm vi nhóm artifact và thông tin xác thực.
3. Dùng `PREFER_SETTINGS` tạm thời nếu muốn nhận diện nơi còn khai báo project repository qua cảnh báo mà không chặn toàn bộ quy trình ngay lập tức.
4. Loại bỏ các khai báo trùng lặp ở project, chạy thử CI và build trên môi trường sạch.
5. Chuyển sang `FAIL_ON_PROJECT_REPOS` để khóa chính sách.

Đối với dự án mới hoặc một build đã kiểm soát hết repository, `FAIL_ON_PROJECT_REPOS` thường giúp phát hiện thay đổi ngoài ý muốn sớm nhất.

## 4. Ba phạm vi repository dễ bị nhầm lẫn

Việc quản lý tập trung hiệu quả đòi hỏi phân biệt **repository dùng để tìm cái gì**.

| Nơi khai báo | Thứ được phân giải | Ví dụ |
| --- | --- | --- |
| `pluginManagement { repositories { ... } }` trong settings | Plugin áp dụng bằng Plugin DSL như `plugins { id("...") }` | Gradle Plugin Portal, Maven repo chứa plugin marker/artifact |
| `dependencyResolutionManagement { repositories { ... } }` trong settings | Dependency của project trên các configuration như `implementation`, `api`, `runtimeOnly` | Maven Central, Maven repository nội bộ |
| `buildscript { repositories { ... } }` | Dependency dùng trên classpath của chính buildscript theo cơ chế `buildscript` | Repository chứa plugin hoặc thư viện cho build logic kiểu cũ |
| `publishing { repositories { ... } }` | **Đích đẩy artifact** của nhiệm vụ publish, không phải nguồn tải library cho project | Kho staging hoặc endpoint publish do nhà cung cấp cấu hình |

Đặc biệt:

- `dependencyResolutionManagement` không tự cấu hình repository cho `pluginManagement`. Nếu plugin không được tìm thấy, kiểm tra đúng nơi Gradle tra cứu plugin.
- Thêm Maven Central vào dependency repositories không cấu hình được **đích xuất bản** thư viện. Quy trình publish lên Maven Central cần publication, metadata, ký artifact, quyền namespace và endpoint/phương thức phát hành theo hệ thống đang sử dụng.
- `buildscript.repositories` phục vụ lớp buildscript; đây không phải khối `repositories` của project dependency thông thường.
- Các plugin có thể có logic riêng về nơi tìm compiler, toolchain hoặc tài nguyên bên ngoài. Không nên mặc định mọi request mạng của build đều đi qua `dependencyResolutionManagement`.

Một cách nhớ: **`pluginManagement` tìm công cụ build; `dependencyResolutionManagement` tìm dependency ứng dụng/thư viện; `publishing` gửi sản phẩm build tới nơi phát hành.**

## 5. Repository order, metadata và nguồn gốc artifact

Khi khai báo nhiều repository trong settings, **thứ tự khai báo có ý nghĩa**. Gradle tìm metadata module theo repository phù hợp trong danh sách, và sau khi một module được chọn từ một repository, nó cố gắng lấy artifact của module đó từ chính repository đã xác định. Điều này giúp tránh trộn metadata từ một kho với JAR từ kho khác, nhưng cũng có thể làm lộ lỗi repository không đầy đủ.

Ví dụ:

~~~kotlin
dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
    repositories {
        maven {
            url = uri("https://repo.example.org/public-proxy")
        }
        mavenCentral()
    }
}
~~~

Nếu kho proxy phía trước có metadata của một module nhưng thiếu tệp cần tải, Gradle không nhất thiết chuyển sang tải tệp còn thiếu từ Maven Central như một phương án dự phòng đơn giản. Cần kiểm tra tính đầy đủ của mirror/proxy và nguồn metadata được nhận diện. URL trên là **địa chỉ minh họa**, không phải endpoint thực để sử dụng.

Kho Maven có thể cung cấp POM (`.pom`), Gradle Module Metadata (`.module`) và các artifact `.jar`, `.aar`, `.zip`... Gradle có thể dùng thông tin variant và dependency của Gradle Module Metadata khi có và phù hợp. Việc thay đổi repository hoặc metadata sử dụng có thể ảnh hưởng đến dependency graph và biến thể được chọn. Vì vậy, cần lưu ý rằng “GAV không đổi” chưa đủ để khẳng định mọi thông tin phân giải đều giống nhau giữa các kho/môi trường.

Không dùng repository HTTP không mã hóa cho artifact của pipeline phát hành. Nếu tổ chức bắt buộc đi qua mirror, cần xác nhận mirror có chính sách đồng bộ, kiểm soát truy cập, kiểm tra tính toàn vẹn và nhật ký thay đổi phù hợp.

## 6. Giới hạn repository theo nhóm artifact

Việc thêm `mavenCentral()` và một kho nội bộ không có nghĩa Gradle biết group nào **được phép** xuất hiện ở kho nào. Cần cấu hình phạm vi để tránh sự cố tên gói trùng nhau và giảm nguy cơ dependency confusion.

### 6.1. `content` filter: giới hạn những gì một repository phục vụ

~~~kotlin
dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)

    repositories {
        maven {
            url = uri("https://repo.example.org/internal")
            content {
                includeGroup("com.acme.internal")
            }
        }
        mavenCentral()
    }
}
~~~

Trong ví dụ, repository nội bộ chỉ được tra cứu cho group `com.acme.internal`. Tuy nhiên, `content { includeGroup(...) }` **chỉ giới hạn repository đang khai báo**; nó không tự cấm Gradle tìm cùng group đó trong các repository còn lại, ví dụ Maven Central.

Nếu mục tiêu là bắt buộc các tọa độ nội bộ chỉ đến từ kho nội bộ, dùng **exclusive content**.

### 6.2. `exclusiveContent`: ràng buộc nguồn cho một group

~~~kotlin
dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)

    repositories {
        exclusiveContent {
            forRepository {
                maven {
                    url = uri("https://repo.example.org/internal")
                }
            }
            filter {
                includeGroup("com.acme.internal")
            }
        }

        mavenCentral()
    }
}
~~~

Với cấu hình này, Gradle ràng buộc group `com.acme.internal` với repository nội bộ trong phạm vi các repository chịu sự quản lý tương ứng, đồng thời loại trừ group đó khỏi các repository khác trong tập được cấu hình. Điều này hữu ích khi cùng một tọa độ có nguy cơ tồn tại ở cả kho công khai lẫn kho riêng.

Nếu group nội bộ cần nhiều repository được phép cung cấp artifact, hãy thiết kế `exclusiveContent` với danh sách repository tương ứng và kiểm tra hành vi phân giải theo thực tế. Cấu hình quá chặt có thể khiến build không tìm thấy dependency hợp lệ; điều đó tốt hơn việc tự động lấy nhầm một tệp mang cùng tên nhưng từ nguồn không mong muốn.

**Lưu ý về group:** `includeGroup("com.acme.internal")` khớp với group được chỉ định. Nếu tổ chức còn có các group con như `com.acme.internal.tools`, cần chọn quy tắc bao phủ phù hợp (ví dụ `includeGroupByRegex` với biểu thức đã kiểm thử), không tự giả định group con luôn được bao gồm.

## 7. Cấu hình kho có xác thực mà không lộ bí mật

Đối với Maven Central, tải thư viện công khai qua `mavenCentral()` thông thường không yêu cầu thông tin xác thực. Repository nội bộ có thể cần user/token. Không nên đặt password hoặc token trực tiếp trong `settings.gradle.kts` vì tệp này thường được commit.

Ví dụ lấy thông tin xác thực từ biến môi trường CI (Kotlin DSL):

~~~kotlin
dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)

    repositories {
        maven {
            url = uri("https://repo.example.org/releases")
            credentials {
                username = providers.environmentVariable("MAVEN_REPO_USER").orNull
                password = providers.environmentVariable("MAVEN_REPO_TOKEN").orNull
            }
            content {
                includeGroup("com.acme.internal")
            }
        }
        mavenCentral()
    }
}
~~~

URL, group và tên biến môi trường trong ví dụ chỉ để minh họa. Biến môi trường được cấp bằng secret manager của CI hoặc bằng cơ chế cục bộ có kiểm soát. Nếu kho yêu cầu bearer token hoặc một kiểu authentication khác, cần cấu hình theo giao thức xác thực mà máy chủ thực sự hỗ trợ; ví dụ trên giả định cơ chế username/password cơ bản.

Các nguyên tắc cần kiểm tra:

- Không commit credential, access token, khóa ký hoặc `gradle.properties` có bí mật vào repository mã nguồn.
- Không in bí mật ra log, kể cả khi chạy Gradle với mức debug.
- Dùng HTTPS và quyền truy cập tối thiểu, phân biệt tài khoản chỉ đọc dependency với tài khoản publish artifact.
- Đối với CI, xét trường hợp secret không có ở pull request từ nguồn không tin cậy; thiết kế job không vô tình dùng quyền publish khi chỉ cần kiểm thử.
- Với nhóm artifact nội bộ, kết hợp giới hạn repository và chính sách xác thực để giảm khả năng nhầm nguồn.

## 8. Version catalog và dependency management có quan hệ gì?

`dependencyResolutionManagement` cũng có thể chứa cấu hình **version catalogs**. Tên gọi giống nhau nhưng hai việc cần phân biệt:

- `repositories`: Gradle sẽ tìm artifact từ **đâu**?
- `versionCatalogs`: tên alias trong build được ánh xạ tới **tọa độ và phiên bản nào**?

Một cấu hình Kotlin DSL minh họa:

~~~kotlin
dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
    repositories {
        mavenCentral()
    }

    versionCatalogs {
        create("dependenciesLibs") {
            library("commonsLang", "org.apache.commons", "commons-lang3")
                .version("3.14.0")
        }
    }
}
~~~

Trong `app/build.gradle.kts`:

~~~kotlin
dependencies {
    implementation(dependenciesLibs.commonsLang)
}
~~~

Cấu hình catalog giúp nhiều project dùng nhất quán alias và phiên bản khai báo. Tuy nhiên, **catalog không tự cài đặt repository, không khóa toàn bộ dependency graph và không đảm bảo phiên bản cuối cùng luôn đúng theo alias**: resolution rules, constraints, platforms và dependency bắc cầu vẫn có thể ảnh hưởng đến kết quả.

Gradle còn hỗ trợ khai báo catalog từ `gradle/libs.versions.toml` theo cơ chế mặc định. Không nên định nghĩa trùng catalog cùng tên nếu đã được Gradle nhập tự động. Chọn một cấu trúc quản lý version catalog phù hợp dự án và kiểm tra cách build đang nạp nó.

Muốn tăng khả năng tái lập, cần xem thêm **dependency locking** để kiểm soát phiên bản được giải quyết và **dependency verification** để kiểm tra checksum hoặc chữ ký của artifact khi tải. Đây là những cơ chế bổ trợ; `repositoriesMode` chỉ kiểm soát việc khai báo repository ở phạm vi project.

## 9. Cách kiểm tra cấu hình bằng Gradle

Giả sử module `:app` tồn tại, Gradle Wrapper có thể chạy được và `commons-lang3` đã được khai báo trong dependencies. Trên Linux/macOS:

~~~bash
./gradlew :app:dependencies --configuration runtimeClasspath
./gradlew :app:dependencyInsight --dependency commons-lang3 --configuration runtimeClasspath
./gradlew :app:compileJava
~~~

Trên Windows PowerShell, gọi `.\gradlew.bat` thay cho `./gradlew` nếu dự án có Wrapper dạng `.bat`.

| Lệnh | Trả lời câu hỏi |
| --- | --- |
| `dependencies --configuration runtimeClasspath` | Graph phụ thuộc runtime đã được Gradle giải quyết như thế nào? |
| `dependencyInsight --dependency commons-lang3` | Vì sao một phiên bản `commons-lang3` được chọn và nó đi vào graph theo đường nào? |
| `compileJava` | Có tải được dependency và biên dịch module Java trong bối cảnh cấu hình hiện tại không? |

Cần nhớ: các lệnh trên phản ánh **graph và kết quả build**, nhưng mặc định không phải một báo cáo chứng thực nguồn gốc và không luôn liệt kê URL của từng tệp đã tải. Nếu phải điều tra repository cụ thể, có thể kiểm tra log resolution với `--info` hoặc `--debug` một cách cẩn thận, cache và kết nối mạng; tránh gửi log nhạy cảm ra bên ngoài.

Gradle có cơ chế cache dependency. Một bản build thành công khi chạy offline hoặc có cache nóng **không chứng minh** repository hiện tại vẫn truy cập được. Để đánh giá khả năng phân giải trong CI, thử từ môi trường sạch có network và cấu hình proxy/chứng chỉ tương ứng. Không dùng `--refresh-dependencies` như cách giải quyết mọi lỗi; lệnh này làm Gradle kiểm tra lại metadata/artifact theo quy tắc cache nhưng không sửa sai tọa độ, quyền truy cập hay cấu hình repository.

### 9.1. Các lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| `Build was configured to prefer settings repositories...` | Project/plugin tự thêm repository khi dùng `PREFER_SETTINGS` | Tìm nguồn khai báo `repositories` còn lại ở project và plugin |
| Build lỗi ngay khi project thêm repo | `FAIL_ON_PROJECT_REPOS` phát hiện khai báo ngoài settings | Chuyển repository cần thiết về settings; loại bỏ khai báo tại project |
| `Could not find group:artifact:version` | Sai GAV, thiếu repository, content filter loại mất group, phiên bản chưa được phát hành | Kiểm tra GAV trên nguồn chính thức, thứ tự repo, `content` và `exclusiveContent` |
| Lỗi `401/403` ở repo nội bộ | Credentials thiếu, hết hạn hoặc không đủ quyền | Kiểm tra secret CI và quyền tải artifact |
| Gradle tìm được POM nhưng tải JAR lỗi | Repository/mirror chưa có artifact cần thiết hoặc metadata không nhất quán | Kiểm tra đúng tệp, loại packaging, classifier và mirror |
| Plugin không resolve dù đã có `mavenCentral()` trong `dependencyResolutionManagement` | Plugin DSL tra cứu ở `pluginManagement.repositories` | Cấu hình nơi chứa plugin/marker tại `pluginManagement` |
| Publish không hoạt động | Thiếu `publishing.repositories` hoặc thông tin publish | Xác định destination và credential cho publication riêng |
| Máy A chạy được, CI lỗi | Cache cục bộ, proxy, quyền mạng, secret, Gradle Wrapper hoặc JDK khác nhau | So sánh môi trường, build sạch và cấu hình repo thực tế |

### 9.2. Hai tình huống chẩn đoán

**Tình huống A: thư viện nội bộ bị lấy nhầm từ kho công khai.** Đội kỹ thuật khai báo Maven Central và kho nội bộ nhưng chỉ thêm `content { includeGroup(...) }` tại kho nội bộ. Họ tưởng group đã bị khóa tại kho này. Cần dùng `exclusiveContent` hoặc chính sách ràng buộc nguồn tương đương và thử resolution từ môi trường không có cache để kiểm chứng.

**Tình huống B: CI lỗi sau khi bật chế độ strict.** Một plugin trong subproject thêm `repositories { maven(...) }` trong lúc project được cấu hình. Với `FAIL_ON_PROJECT_REPOS`, Gradle từ chối khai báo đó. Cần xác định plugin và cập nhật cấu hình để dependency được giải quyết qua settings; đồng thời kiểm tra xem plugin thực ra cần repository cho Plugin DSL, `buildscript` hay project dependency, vì cách sửa khác nhau.

## 10. Bài thực hành: chuẩn hóa một multi-project build

Yêu cầu: dự án JVM gồm `:app` và `:core`, tiêu thụ thư viện công khai từ Maven Central và (tùy môi trường) một group nội bộ từ repository của tổ chức. Mục tiêu là đặt chính sách repository tập trung và chứng minh các project không thể âm thầm khai báo một nguồn khác.

Các bước:

1. Trong `settings.gradle.kts`, khai báo `dependencyResolutionManagement`, đặt `repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)` và `mavenCentral()`.
2. Gỡ các khối `repositories` phục vụ project dependencies khỏi `app/build.gradle.kts` và `core/build.gradle.kts`.
3. Thêm một dependency công khai có tọa độ và phiên bản đã xác nhận trong `:app`; chạy `:app:dependencies` và `:app:compileJava`.
4. Cố ý thêm `repositories { mavenLocal() }` vào một project: xác nhận build báo lỗi do chính sách tập trung; sau đó xóa đoạn thử nghiệm.
5. Nếu có kho nội bộ, cấu hình repository HTTPS, credentials qua secret, áp dụng `exclusiveContent` cho group nội bộ; thử tải từ CI với quyền chỉ đọc.
6. Ghi lại Gradle Wrapper, JDK, dependency graph, repository policy và kết quả build để người khác có thể tái hiện.

**Điều kiện hoàn thành:** hai module phân giải dependency qua các repository đã định nghĩa ở settings; khai báo project repository trái quy định bị phát hiện; GAV và phiên bản được kiểm tra; thông tin xác thực không xuất hiện trong source hoặc log; CI chạy được với cấu hình đã kiểm soát.

## 11. Câu hỏi tự kiểm tra

**Câu 1.** Project dùng `repositoriesMode.set(RepositoriesMode.PREFER_PROJECT)`, một subproject khai báo `repositories { mavenLocal() }`. Repository `mavenCentral()` ở settings có chắc chắn được dùng cho subproject này không?

**Đáp án:** Không. Với `PREFER_PROJECT`, repository ở project được ưu tiên; nếu project đã khai báo repository, danh sách từ settings không được dùng cho project đó. Đây là lý do không nên mặc định rằng việc viết `mavenCentral()` trong settings sẽ kiểm soát toàn bộ project.

**Câu 2.** Đặt `mavenCentral()` trong `dependencyResolutionManagement` nhưng lỗi không tìm được Gradle plugin. Nên kiểm tra gì?

**Đáp án:** Kiểm tra plugin được áp dụng qua Plugin DSL hay cơ chế `buildscript`, sau đó cấu hình repository ở đúng phạm vi: `pluginManagement.repositories` cho Plugin DSL hoặc `buildscript.repositories` cho classpath của buildscript.

**Câu 3.** `content { includeGroup("com.acme.internal") }` ở kho nội bộ có đủ để bảo đảm group đó không được tải từ Maven Central không?

**Đáp án:** Không. Filter này giới hạn các tọa độ được tra cứu trong chính repository chứa nó. Dùng `exclusiveContent` nếu muốn ràng buộc group vào một hoặc một nhóm repository cụ thể.

**Câu 4.** Khi Maven Central có đúng GAV, vì sao Gradle vẫn có thể không resolve được?

**Đáp án:** Có thể do proxy/mirror, kết nối mạng, authentication, repository mode, content filters, repository thứ tự ưu tiên, metadata không nhất quán, classifier/extension không tồn tại hoặc dependency constraints. Kiểm tra thông báo lỗi, graph và repository thực tế thay vì suy rằng Central bị lỗi.

**Câu 5.** `versionCatalogs` và `dependencyResolutionManagement.repositories` có thay thế nhau không?

**Đáp án:** Không. Catalog quản lý alias/tọa độ/phiên bản khai báo; repositories xác định nơi Gradle tìm artifact. Cả hai phục vụ quản lý tập trung nhưng giải quyết hai vấn đề khác nhau.

---

Khi phân phối thư viện JVM có nguồn gốc rõ ràng, quản lý repository ở settings là một phần của quy trình kiểm soát dependency. Hãy **đặt nguồn tải ở `dependencyResolutionManagement`, chọn `repositoriesMode` có chủ đích, ràng buộc group với kho phù hợp và kiểm tra graph thực tế trong CI**; các bước này bổ sung cho việc xác minh GAV, metadata POM, chữ ký và lựa chọn thư viện trước khi phát hành sản phẩm.

