# Khai báo mavenCentral trong repositories

Khi một dự án JVM dùng Gradle cần tải thư viện đã phát hành lên Maven Central, khai báo `repositories { mavenCentral() }` cho Gradle biết **nơi tra cứu metadata POM, Gradle Module Metadata (nếu có) và các artifact như JAR**. Khai báo dependency bằng tọa độ `groupId:artifactId:version` chỉ trả lời **tải cái gì**; khai báo repository trả lời **tải từ đâu**. Cả hai cần phối hợp để Gradle giải quyết phụ thuộc thành công.

Bài này thuộc chương **Sử dụng với Gradle** trong quy trình phân phối và tiêu thụ thư viện JVM qua Maven Central. Từ định danh GAV và nguồn gốc artifact, người học thực hành dùng Gradle để tải thư viện, kiểm tra kết quả và đặt cấu hình repository nhất quán khi đưa dự án vào CI/CD.

Sau bài học, bạn có thể:

- Khai báo Maven Central trong `build.gradle.kts` (Kotlin DSL) và `build.gradle` (Groovy DSL).
- Đặt repository tập trung trong `settings.gradle(.kts)`, hiểu cách cấu hình này tương tác với repository ở từng project.
- Phân biệt repository phục vụ dependency của ứng dụng, plugin Gradle và nơi **xuất bản** artifact.
- Kiểm tra thư viện đã tải từ repository phù hợp và xử lý những lỗi thường gặp khi phân giải dependency.

## 1. Vì sao phải khai báo Maven Central?

**Maven Central** là kho công khai phân phối nhiều thư viện JVM, lưu artifact theo tọa độ Maven. Ví dụ dependency:

```text
groupId    = org.slf4j
artifactId = slf4j-api
version    = 2.0.16

GAV = org.slf4j:slf4j-api:2.0.16
```

Thông thường Gradle cần thực hiện chuỗi công việc:

```mermaid
flowchart TD
    A["Mã build: dependencies { implementation(GAV) }"] --> B["Đọc repositories đã cấu hình"]
    B --> C["Tra cứu metadata của GAV trên Maven Central"]
    C --> D["Phân giải phụ thuộc trực tiếp và bắc cầu"]
    D --> E["Tải artifact cần thiết vào Gradle cache"]
    E --> F["Đưa dependency vào compile/runtime classpath"]
```

Nếu dự án có `dependencies` mà không cấu hình repository cho các dependency bên ngoài, Gradle không biết cần tra cứu artifact ở đâu. **Gradle không mặc định thêm Maven Central vào mọi dự án**. Việc một plugin hay IDE đã tải thư viện thành công trong một tình huống khác không chứng minh project đang có repository phù hợp.

Gradle cung cấp hàm dựng sẵn `mavenCentral()` để khai báo repository Maven Central bằng HTTPS, tương ứng với endpoint thông dụng `https://repo.maven.apache.org/maven2/`. Với trường hợp thông thường, không cần tự nhập URL này hoặc thêm thông tin xác thực để tải artifact công khai.

## 2. Cách đơn giản: khai báo trong build.gradle.kts

Với một dự án Java hoặc JVM sử dụng **Kotlin DSL**, đặt repository ngay trong tệp `build.gradle.kts` ở cấp project:

```kotlin
plugins {
    java
}

repositories {
    mavenCentral()
}

dependencies {
    implementation("org.slf4j:slf4j-api:2.0.16")
}
```

Đọc từ trên xuống:

1. `plugins { java }` kích hoạt Java plugin, tạo các configuration quen thuộc như `implementation`, `compileClasspath` và `runtimeClasspath`.
2. `repositories { mavenCentral() }` cung cấp nơi Gradle tra cứu **external module dependencies**.
3. `implementation("org.slf4j:slf4j-api:2.0.16")` yêu cầu dependency cụ thể theo GAV.
4. Khi một tác vụ cần `compileClasspath` hoặc `runtimeClasspath`, Gradle dùng repository đã cấu hình để phân giải metadata và các artifact.

`mavenCentral()` không phải dependency và không tự thêm thư viện nào. Ngược lại, `implementation(...)` không phải địa chỉ repository. Hai khai báo có thể nằm ở những phần khác nhau của cấu hình build nhưng cần được sử dụng cùng nhau.

Nếu dùng Java source, mã có thể import API từ thư viện sau khi dependency phân giải thành công:

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public class Example {
    private static final Logger log =
            LoggerFactory.getLogger(Example.class);

    public static void main(String[] args) {
        log.info("Dependency đã có mặt trên classpath");
    }
}
```

Ví dụ này chỉ chứng minh việc sử dụng API của `slf4j-api`. Để có hệ thống logging hoạt động như mong muốn ở runtime, ứng dụng thường phải có thêm một provider SLF4J phù hợp với phiên bản API; riêng API JAR không phải toàn bộ cấu hình logging.

## 3. Cú pháp tương ứng trong build.gradle (Groovy DSL)

Với **Groovy DSL**, tệp `build.gradle` tương đương:

```groovy
plugins {
    id 'java'
}

repositories {
    mavenCentral()
}

dependencies {
    implementation 'org.slf4j:slf4j-api:2.0.16'
}
```

| Mục đích | Kotlin DSL (`build.gradle.kts`) | Groovy DSL (`build.gradle`) |
| --- | --- | --- |
| Khai báo kho | `repositories { mavenCentral() }` | `repositories { mavenCentral() }` |
| Thêm dependency | `implementation("org.slf4j:slf4j-api:2.0.16")` | `implementation 'org.slf4j:slf4j-api:2.0.16'` |
| Thêm plugin Java | `plugins { java }` | `plugins { id 'java' }` |

Trong cả hai DSL, viết `mavenCentral()` **bên trong block `repositories`**; nếu đưa trực tiếp vào block `dependencies` hoặc gọi nó như một dependency, Gradle sẽ báo lỗi cấu hình. Cũng cần dùng đúng cú pháp DSL của tệp đang chỉnh, nhất là dấu ngoặc và chuỗi ký tự.

Một số hướng dẫn cũ dùng `jcenter()` hoặc repository khác. Với dependency có trên Maven Central, hãy khai báo `mavenCentral()` theo tài liệu Gradle thay vì sao chép danh sách repository từ một bài hướng dẫn đã lỗi thời.

## 4. Dự án nhiều module: tập trung repository trong settings.gradle(.kts)

Trong dự án có nhiều module `:app`, `:core`, `:api`, việc mỗi module khai báo repository khác nhau dễ gây kết quả phân giải phụ thuộc khó kiểm soát. Gradle hỗ trợ khai báo tập trung trong `settings.gradle.kts`:

```kotlin
// settings.gradle.kts
rootProject.name = "central-demo"
include(":app", ":core")

dependencyResolutionManagement {
    repositories {
        mavenCentral()
    }
}
```

Phiên bản **Groovy DSL**:

```groovy
// settings.gradle
rootProject.name = 'central-demo'
include ':app', ':core'

dependencyResolutionManagement {
    repositories {
        mavenCentral()
    }
}
```

Điều này cho phép các project trong build dùng khai báo repository từ settings theo quy tắc Gradle. Tuy nhiên **mặc định là `RepositoriesMode.PREFER_PROJECT`**: nếu một project (hoặc plugin trong project) khai báo repository ở `build.gradle(.kts)`, repository cấp project có thể được ưu tiên thay cho danh sách ở settings.

Vì vậy, với build muốn kiểm soát nguồn phụ thuộc nhất quán, thường cấu hình chế độ repository tường minh:

```kotlin
// settings.gradle.kts
dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
    repositories {
        mavenCentral()
    }
}
```

Trong Groovy DSL, cách viết tương ứng:

```groovy
// settings.gradle
dependencyResolutionManagement {
    repositoriesMode = RepositoriesMode.FAIL_ON_PROJECT_REPOS
    repositories {
        mavenCentral()
    }
}
```

Khi dùng `FAIL_ON_PROJECT_REPOS`, mỗi `build.gradle(.kts)` chỉ cần khai báo plugin, dependency và tác vụ; **không thêm block `repositories` cho project**. Nếu một module hoặc plugin cố đăng ký repository cấp project, Gradle chủ động báo lỗi để lộ sự khác biệt về nguồn tải.

### So sánh các chế độ quản lý repository

| Chế độ | Gradle xử lý repository trong project như thế nào? | Tình huống dùng |
| --- | --- | --- |
| `PREFER_PROJECT` (mặc định) | Repository khai báo ở project được ưu tiên so với repository trong settings | Dự án có nhu cầu riêng ở một số module, chấp nhận việc nguồn phụ thuộc khác nhau |
| `PREFER_SETTINGS` | Ưu tiên repository ở settings; cảnh báo khi project khai báo repository | Muốn quản lý tập trung nhưng chưa buộc mọi module loại bỏ cấu hình cũ |
| `FAIL_ON_PROJECT_REPOS` | Có khai báo repository ở project sẽ gây lỗi cấu hình | Muốn nguồn tải được kiểm soát và xem xét thống nhất |

Chọn một cách quản lý phù hợp trong cùng build: **cấp project** cho ví dụ nhỏ hoặc **cấp settings** cho quản lý tập trung. Tránh đặt cả hai rồi mặc nhiên cho rằng Gradle sẽ gộp chúng theo đúng ý định.

## 5. Phân biệt các loại repositories trong Gradle

Từ `repositories` xuất hiện ở nhiều nơi, nhưng các block này có nhiệm vụ khác nhau:

| Vị trí | Mục đích | `mavenCentral()` tại đây giải quyết gì? |
| --- | --- | --- |
| `repositories` trong `build.gradle(.kts)` | Tải dependencies của project | JAR/POM của thư viện ứng dụng sử dụng |
| `dependencyResolutionManagement.repositories` trong `settings.gradle(.kts)` | Khai báo tập trung repositories cho project dependencies | JAR/POM của các project theo quy tắc repository mode |
| `pluginManagement.repositories` trong `settings.gradle(.kts)` | Tìm plugin được khai báo qua `plugins { ... }` | Chỉ giúp **phân giải plugin** từ Maven Central nếu plugin có metadata và artifact phù hợp ở đó |
| `buildscript.repositories` | Tìm dependency cho classpath của build script theo cơ chế cũ | Dependency phục vụ build script, không đồng nghĩa runtime dependency ứng dụng |
| `publishing.repositories` | Chỉ định nơi **đẩy artifact** khi chạy tác vụ publish | Cơ chế publish riêng, không phải nguồn `implementation` hay nơi tự động đẩy lên Central |

Một cấu hình rõ ràng, tách repository plugin khỏi repository thư viện:

```kotlin
// settings.gradle.kts
pluginManagement {
    repositories {
        gradlePluginPortal()
        // Thêm repository plugin khác nếu dự án thực sự cần.
    }
}

dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
    repositories {
        mavenCentral()
    }
}
```

**Gradle Plugin Portal** là nguồn mặc định phổ biến để phân giải plugin cộng đồng qua `plugins` DSL. Việc một plugin lấy được từ Portal không khiến tất cả dependency của ứng dụng tự động lấy được từ Maven Central. Tương tự, nếu plugin được lưu trên Maven Central thì cần cấu hình repository tương ứng cho **plugin resolution**, không chỉ thêm `mavenCentral()` vào dependencies của project.

Trong module học về Maven Central, cần nhớ thêm: **tải thư viện từ Maven Central** và **xuất bản thư viện lên Maven Central** là hai luồng khác nhau. `mavenCentral()` thuộc khâu tiêu thụ. Để xuất bản, nhà phát triển còn phải đăng ký/xác minh namespace, chuẩn bị POM, source/Javadoc JAR, chữ ký, thông tin xác thực và quy trình publishing phù hợp với Sonatype Central Portal; chỉ viết `mavenCentral()` không làm phát sinh tác vụ upload.

## 6. Khai báo nhiều repository và kiểm soát nguồn tải

Một build có thể cần dependency công khai từ Maven Central và dependency riêng từ repository nội bộ. Ví dụ cấu hình minh họa cho một tổ chức có mirror Maven nội bộ:

```kotlin
// settings.gradle.kts
dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
    repositories {
        maven {
            name = "companyMirror"
            url = uri("https://repo.example.org/maven-public")
        }
        mavenCentral()
    }
}
```

URL `repo.example.org` ở đây là **giả định**; phải thay bằng endpoint thực tế do tổ chức quản lý. Không nên thêm repository lạ, không rõ ai vận hành chỉ vì thấy một artifact chưa tìm được.

Khi có nhiều repository:

- Gradle xét các repository theo thứ tự khai báo khi tìm module, nhưng hành vi cuối cùng còn phụ thuộc metadata và cơ chế ghi nhớ nguồn artifact trong cache; đừng xem việc đảo thứ tự repository là giải pháp chắc chắn cho mọi xung đột.
- Nếu cùng GAV tồn tại ở kho nội bộ và kho công khai, cần làm rõ **nguồn nào được tin cậy**. Một bản nội bộ giả danh GAV công khai hoặc ngược lại có thể dẫn tới kết quả build khác dự kiến.
- Có thể dùng `content { includeGroup(...) }`, `excludeGroup(...)` hoặc các bộ lọc phù hợp để hạn chế nhóm tọa độ mà mỗi repository được phép cung cấp.
- Nếu repository nội bộ cần đăng nhập, dùng cơ chế credentials/properties/biến môi trường phù hợp; không ghi mật khẩu hoặc token trực tiếp vào script rồi commit lên Git.

Ví dụ dự án có nhóm riêng `com.example.internal` chỉ được tải từ kho nội bộ:

```kotlin
dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
    repositories {
        maven {
            name = "internalReleases"
            url = uri("https://repo.example.org/internal")
            content {
                includeGroup("com.example.internal")
            }
        }
        mavenCentral {
            content {
                excludeGroup("com.example.internal")
            }
        }
    }
}
```

Hai quy tắc `includeGroup`/`excludeGroup` trên giới hạn đúng **groupId** `com.example.internal`. Nếu tổ chức dùng thêm nhóm con `com.example.internal.tools`, cần bổ sung quy tắc tương ứng hoặc dùng bộ lọc bao gồm nhóm con khi phiên bản Gradle hỗ trợ. Đối với ranh giới nguồn nghiêm ngặt, tham khảo `exclusiveContent` của Gradle.

Gradle có cơ chế `mavenLocal()` để đọc Maven local repository, nhưng **`mavenCentral()` không mặc định bật `mavenLocal()`**. Thêm local repository chỉ khi thật sự cần dùng artifact xuất bản cục bộ; kết quả build trên máy phát triển có thể khác CI nếu dựa vào các artifact chưa được phát hành ra repository chung.

## 7. Kiểm tra cấu hình bằng Gradle Wrapper

Nên dùng **Gradle Wrapper** đã nằm trong repository để những người cùng dự án và CI dùng phiên bản Gradle được dự án chỉ định. Các lệnh dưới đây được chạy từ thư mục gốc dự án có `gradlew`.

**Linux/macOS:**

```bash
./gradlew dependencies --configuration compileClasspath

./gradlew dependencies --configuration runtimeClasspath

./gradlew dependencyInsight \
  --dependency slf4j-api \
  --configuration runtimeClasspath
```

**Windows PowerShell:**

```powershell
.\gradlew.bat dependencies --configuration runtimeClasspath
.\gradlew.bat dependencyInsight --dependency slf4j-api --configuration runtimeClasspath
```

Các lệnh này có tác dụng:

1. `dependencies` in ra cây dependency cho một configuration. Dự án Java có thể dùng `compileClasspath` và `runtimeClasspath` để kiểm tra các tập artifact khác nhau.
2. `dependencyInsight` cho thấy vì sao một module và phiên bản được chọn, bao gồm những nhánh phụ thuộc liên quan.
3. `--configuration` xác định phạm vi cần quan sát. Đối với dự án Android, Kotlin Multiplatform hoặc plugin khác, tên configuration có thể khác; chọn configuration thực tế của dự án.

Với dự án nhiều module, chỉ rõ project:

```bash
./gradlew :app:dependencies --configuration runtimeClasspath
./gradlew :app:dependencyInsight --dependency slf4j-api --configuration runtimeClasspath
```

Ví dụ rút gọn minh họa kết quả có thể thấy khi một ứng dụng khai báo `org.slf4j:slf4j-api:2.0.16` (đây **không phải output đã chạy**):

```text
runtimeClasspath - Runtime classpath of source set 'main'.
\--- org.slf4j:slf4j-api:2.0.16
```

Việc xuất hiện dòng dependency chứng minh Gradle đã **phân giải** được module cho configuration đang xem. Nếu muốn chứng minh chương trình thật sự sử dụng được API, cần chạy `compileJava`, `test` hoặc ứng dụng thử nghiệm tương ứng. Báo cáo dependency cũng **không tự chứng minh** bản phát hành đáng tin hay không có lỗ hổng bảo mật.

Trong CI, nên có bước thực thi một tác vụ cần phân giải dependency, chẳng hạn `./gradlew test`, và báo lỗi nếu dependency không tải được. Lưu vết phiên bản Gradle Wrapper, dependency/lockfile (nếu sử dụng) và nguồn repository để dễ tái lập khi có sự cố.

## 8. Xử lý lỗi thường gặp

| Triệu chứng | Nguyên nhân khả dĩ | Cách kiểm tra và sửa |
| --- | --- | --- |
| `Cannot resolve external dependency ... because no repositories are defined` | Chưa khai báo repository có hiệu lực cho project/configuration | Đặt `mavenCentral()` đúng block trong `build.gradle(.kts)` hoặc `dependencyResolutionManagement` của settings |
| `Could not find group:artifact:version` | Sai GAV, phiên bản không tồn tại, repo không chứa artifact hoặc bộ lọc repository loại module | Kiểm tra GAV/POM trên Maven Central, repository có hiệu lực và `content` filter |
| `Build was configured to prefer settings repositories over project repositories` hoặc lỗi do `FAIL_ON_PROJECT_REPOS` | Một module/plugin thêm repository cấp project trái với quy tắc settings | Chuyển repository hợp lệ lên settings và bỏ khai báo gây xung đột |
| `Plugin ... was not found` | Chưa cấu hình repository dành cho plugin hoặc sai plugin ID/version | Kiểm tra `pluginManagement.repositories`; repository trong project chưa chắc giải quyết plugin |
| `Could not resolve ...` kèm lỗi SSL, DNS, proxy, timeout, HTTP 403 | Vấn đề kết nối hoặc chính sách mạng doanh nghiệp | Kiểm tra kết nối HTTPS, proxy, chứng chỉ, mirror, quy tắc firewall và quyền truy cập |
| Phân giải được JAR nhưng biên dịch lỗi `package ... does not exist` | Dependency nằm sai configuration, chọn sai artifact/version, hoặc lớp không thuộc JAR | Kiểm tra `compileClasspath`, nội dung JAR, tên package Java và API phiên bản đang dùng |
| Build thành công ở máy cá nhân nhưng thất bại trên CI | Có artifact chỉ nằm trong local cache, `mavenLocal()`, repository/credential khác hoặc CI chạy offline | Chạy lại trong môi trường sạch, kiểm tra repository thực sự được khai báo và Gradle Wrapper |
| Phiên bản được chọn khác phiên bản mong đợi | Có phụ thuộc bắc cầu, constraint, platform/BOM, quy tắc resolution hoặc version động | Dùng `dependencyInsight` rồi kiểm tra các khai báo điều chỉnh phiên bản |

Một quy trình chẩn đoán ngắn:

1. **Kiểm tra nơi khai báo:** Mở `settings.gradle(.kts)` và `build.gradle(.kts)` của project liên quan; xác định Gradle đang dùng repository cấp nào và chế độ `RepositoriesMode`.
2. **Kiểm tra tọa độ:** Đối chiếu `groupId`, `artifactId`, `version` với artifact tồn tại trong Maven Central; xem phiên bản có đúng và được công bố dưới loại packaging mong muốn không.
3. **Đọc lỗi gốc:** Chạy tác vụ cần dependency với `--info` hoặc `--stacktrace` nếu cần để tách lỗi metadata, truy cập mạng, repository và resolution conflict.
4. **Xác định kết quả phân giải:** Dùng `dependencies` và `dependencyInsight` trên đúng configuration.
5. **Làm mới cache khi có lý do:** `./gradlew --refresh-dependencies test` buộc Gradle kiểm tra lại trạng thái dependency với các repository; không giải quyết được việc ghi sai GAV hoặc thiếu quyền truy cập.

Không vội xóa toàn bộ cache Gradle chỉ vì một artifact chưa tìm thấy. Cache có ích cho tốc độ và tái lập; trước hết phải xác định liệu lỗi xảy ra do repository, GAV hay network. Tương tự, `--offline` chỉ dùng dependency có sẵn trong cache và có thể khiến artifact chưa từng tải bị báo thiếu, dù Maven Central vẫn hoạt động.

## 9. Bài thực hành: từ repository đến dependency đã phân giải

Hãy dùng một dự án Java Gradle nhỏ để hoàn thành các bước sau:

1. Trong `build.gradle.kts` hoặc `build.gradle`, bật Java plugin và khai báo `repositories { mavenCentral() }`. Khai báo `implementation` cho `org.slf4j:slf4j-api:2.0.16`.
2. Chạy `dependencies --configuration compileClasspath` và `dependencies --configuration runtimeClasspath`. Ghi lại phiên bản `slf4j-api` xuất hiện ở mỗi configuration.
3. Chạy `dependencyInsight --dependency slf4j-api --configuration runtimeClasspath` để tìm nguyên nhân chọn phiên bản.
4. Thử chuyển khai báo `mavenCentral()` từ `build.gradle` lên `settings.gradle` trong `dependencyResolutionManagement` và bật `FAIL_ON_PROJECT_REPOS`. Xác nhận rằng không còn khai báo repository cấp project.
5. Thử cố ý thêm `repositories { mavenCentral() }` trở lại `build.gradle` và quan sát lỗi theo `FAIL_ON_PROJECT_REPOS`, sau đó bỏ lại khai báo này.
6. Chạy tác vụ `compileJava` hoặc `test` để kiểm tra ứng dụng thật sự sử dụng được thư viện.

Tự trả lời ba câu hỏi:

- **Nếu đã có `implementation("org.slf4j:slf4j-api:2.0.16")`, vì sao vẫn có thể lỗi “no repositories are defined”?** Vì dependency tọa độ và nơi tra cứu là hai khai báo riêng.
- **Nếu đã thêm `mavenCentral()` vào `pluginManagement`, ứng dụng có tự tải được `slf4j-api` không?** Không; `pluginManagement` dành cho plugin resolution. Dependency của ứng dụng vẫn cần repository có hiệu lực cho project.
- **Nếu đã tải được thư viện, `mavenCentral()` có tự động phát hành thư viện của bạn lên Central không?** Không; publishing có cấu hình riêng cùng các yêu cầu xác minh namespace, metadata và chữ ký.

## 10. Checklist trước khi đưa vào CI/CD

| Kiểm tra | Kết quả mong muốn |
| --- | --- |
| Cú pháp đúng DSL | `mavenCentral()` đặt trong repository block đúng kiểu của `.gradle` hoặc `.gradle.kts` |
| Vị trí repository nhất quán | Project-level hoặc settings-level được thiết kế rõ ràng; repository mode phù hợp |
| Repository plugin tách biệt | Các plugin dùng nguồn được chỉ định trong `pluginManagement` khi cần |
| Dependency có GAV cụ thể | Chọn đúng artifact/version đã xác minh và tránh version động khi cần tái lập |
| Kết quả phân giải được kiểm tra | `dependencies` và `dependencyInsight` cho thấy đúng module/phiên bản trên configuration liên quan |
| Nguồn artifact được kiểm soát | Mirror nội bộ, content filter và thông tin xác thực được quản lý theo chính sách dự án |
| CI tái lập | Dùng Gradle Wrapper, repository được cấp quyền truy cập và có bước compile/test phù hợp |
| Kiểm tra chất lượng thư viện | Đối chiếu POM, giấy phép, nguồn gốc, advisory và bản phát hành trước khi dùng |

## Tài liệu tham khảo

- [Gradle — Declaring Repositories Basics](https://docs.gradle.org/current/userguide/declaring_repositories_basics.html): cú pháp `repositories` và `mavenCentral()`.
- [Gradle — Centralizing Repository Declarations](https://docs.gradle.org/current/userguide/centralizing_repositories.html): `dependencyResolutionManagement` và `RepositoriesMode`.
- [Gradle — Securing Repositories](https://docs.gradle.org/current/userguide/securing_repositories.html): phân tách repository, lọc theo group và bảo vệ nguồn tải.
- [Gradle — Viewing and Debugging Dependencies](https://docs.gradle.org/current/userguide/viewing_debugging_dependencies.html): sử dụng `dependencies`, `dependencyInsight` và giải thích việc chọn phiên bản.
- [Gradle — Working with Plugins](https://docs.gradle.org/current/userguide/plugins_intermediate.html): phạm vi `pluginManagement.repositories`.
- [Sonatype Central — Search](https://central.sonatype.org/search/): tìm và kiểm tra tọa độ artifact trước khi thêm dependency.

