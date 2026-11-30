# Phân biệt mavenLocal với Maven Central khi kiểm chứng bản phát hành

Một thư viện JVM có thể được Gradle tải và sử dụng thành công trên máy của người phát triển, nhưng khi đồng nghiệp hoặc CI khai báo đúng `groupId:artifactId:version` thì lại gặp lỗi `Could not find ...`. Một nguyên nhân thường gặp là máy phát triển đang đọc bản thư viện từ **Maven Local**, trong khi bản phát hành tương ứng **chưa có trên Maven Central**. Khi kiểm chứng thư viện trước và sau phát hành, phải phân biệt rõ hai nguồn này.

Trong quy trình sử dụng và xuất bản thư viện JVM lên Maven Central, mục tiêu không chỉ là tạo được JAR. Cần xác nhận đúng tọa độ GAV, namespace đã được xác minh, metadata POM, chữ ký và các artifact đi kèm, sau đó chứng minh **một ứng dụng độc lập có thể tải bản phát hành công khai từ Central và sử dụng nó**. Bài này tập trung vào điểm dễ nhầm nhất trong bước kiểm chứng: `mavenLocal()` so với `mavenCentral()` của Gradle.

Sau bài học, bạn có thể:

- Giải thích `mavenLocal()` và `mavenCentral()` trỏ đến những loại kho nào, liên quan gì đến Gradle cache và thứ tự repository.
- Phân biệt `publishToMavenLocal`, publish đến một repository từ xa, và bản phát hành đã thực sự có trên Maven Central.
- Thiết lập dự án Gradle tiêu thụ độc lập chỉ dùng Maven Central để kiểm chứng một phiên bản thư viện.
- Đọc kết quả dependency resolution, kiểm tra POM/JAR và nhận diện các tình huống bản local che khuất bản remote.
- Thiết kế phép kiểm tra sau phát hành trong CI/CD để bắt lỗi trước khi thông báo cho người dùng.

## 1. Maven Local và Maven Central khác nhau ở đâu?

| Tiêu chí | `mavenLocal()` | `mavenCentral()` |
| --- | --- | --- |
| Loại kho | Maven repository **cục bộ** trên máy thực hiện build | Maven repository **từ xa, công khai** |
| Vị trí phổ biến | `~/.m2/repository`; có thể thay đổi qua cấu hình Maven/hệ thống | `https://repo.maven.apache.org/maven2/` |
| Artifact xuất hiện khi nào? | Khi đã cài/publish artifact vào Maven Local (ví dụ `mvn install` hoặc Gradle `publishToMavenLocal`) | Sau khi bản phát hành đã được xuất bản và khả dụng trên Maven Central |
| Phạm vi truy cập | Tùy máy, người dùng hệ điều hành và đường dẫn local repository | Có thể truy cập qua mạng đối với artifact công khai |
| Định danh artifact | Theo GAV và cấu trúc Maven repository | Cũng theo GAV và cấu trúc Maven repository |
| Điểm mạnh | Thử nhanh bản đang phát triển, kiểm tra tích hợp trước khi phát hành | Chứng minh người dùng bên ngoài có thể lấy bản phát hành công khai |
| Rủi ro khi kiểm chứng | Dùng nhầm JAR cũ, bản chưa phát hành, hoặc bản local có cùng GAV với bản chính thức | Phụ thuộc kết nối và cấu hình repository, có thể bị cache/mirror che khuất nếu phép thử chưa cô lập |
| Phù hợp để xác nhận “đã có trên Central”? | **Không** | **Có**, nếu dự án thực sự phân giải từ Central và kiểm tra đúng phiên bản |

Cả hai đều được khai báo trong block `repositories` của Gradle:

```kotlin
repositories {
    mavenLocal()
    mavenCentral()
}
```

Đoạn cấu hình này có nghĩa Gradle được phép tìm thư viện từ **hai nguồn**. Nó không có nghĩa Gradle sẽ so sánh hai bản với nhau, cũng không bảo đảm một artifact được lấy từ Maven Central. Nếu muốn kiểm chứng việc phát hành công khai, cấu hình này có thể tạo ra kết quả đánh lừa.

### Maven Local không đồng nghĩa Gradle cache

Có hai khái niệm cần tách riêng:

- **Maven Local:** một repository Maven trên đĩa, mặc định ở `~/.m2/repository`, chứa POM/JAR mà Maven hoặc Gradle có thể cài/publish vào theo GAV. Vị trí thực tế có thể được tùy chỉnh trong cấu hình Maven.
- **Gradle dependency cache:** bộ nhớ đệm Gradle quản lý trong Gradle User Home, mặc định thường ở `~/.gradle/caches`, chứa metadata và artifact mà Gradle đã phân giải từ các repository. Cache có cơ chế gắn dữ liệu với repository nguồn.

Khai báo `mavenCentral()` **không tự động thêm `mavenLocal()`**. Ngược lại, dù dự án chỉ khai báo `mavenCentral()`, Gradle vẫn có thể tận dụng cache hợp lệ cho các lần phân giải trước đó. Vì vậy, “lệnh chạy không tải qua mạng” chưa đủ để kết luận nó đang dùng Maven Local.

## 2. Hai quy trình: thử bản local và phát hành bản công khai

Giả sử nhóm phát triển thư viện Java có GAV giả định:

```text
groupId    = com.acme.libs
artifactId = text-codec
version    = 1.4.0

com.acme.libs:text-codec:1.4.0
```

Các tọa độ `com.acme.libs:text-codec:1.4.0` trong ví dụ là **minh họa**, không khẳng định artifact này đang tồn tại trên Maven Central.

Nếu dự án thư viện dùng Gradle `maven-publish`:

```kotlin
// build.gradle.kts của dự án THƯ VIỆN
plugins {
    `java-library`
    `maven-publish`
}

group = "com.acme.libs"
version = "1.4.0"

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
            artifactId = "text-codec"
        }
    }
}
```

Chạy:

```bash
./gradlew publishToMavenLocal
```

Gradle sẽ thực hiện publication phù hợp để **cài artifact vào Maven Local**. Với đường dẫn mặc định, có thể thấy các file tương tự:

```text
~/.m2/repository/
└── com/
    └── acme/
        └── libs/
            └── text-codec/
                └── 1.4.0/
                    ├── text-codec-1.4.0.pom
                    ├── text-codec-1.4.0.jar
                    └── ...
```

Các artifact phụ và metadata có thể khác tùy cấu hình publication. **Thành công của `publishToMavenLocal` chỉ chứng minh bản build đã được cài vào kho local**, không chứng minh namespace của nhà phát hành đã được xác minh hoặc Central đã nhận bản đó.

Đối với Maven, `mvn install` cũng đặt artifact vào Maven Local. Cả hai đều hữu ích để kiểm thử thư viện đang phát triển.

Để phát hành lên Maven Central, quy trình riêng còn phải xử lý thông tin tài khoản và namespace, metadata POM theo yêu cầu, artifact source/Javadoc, chữ ký, việc chuyển/upload bản phát hành và trạng thái chấp nhận/phát hành trong hệ thống của Sonatype. Một số dự án dùng plugin Gradle phục vụ Central Portal, một số dùng quy trình đóng gói và upload khác; **không nên giả định một tác vụ Gradle chung như `publishToMavenLocal` sẽ tự thực hiện các bước đó**.

### Cùng một tọa độ, hai nơi lưu độc lập

```mermaid
flowchart LR
    B["Gradle build thư viện<br/>com.acme.libs:text-codec:1.4.0"] --> L["publishToMavenLocal"]
    B --> P["Quy trình publish lên Central"]
    L --> LM["Maven Local<br/>~/.m2/repository"]
    P --> V["Sonatype: kiểm tra, xác minh và phát hành"]
    V --> C["Maven Central<br/>repo.maven.apache.org"]
    LM --> T["Ứng dụng test có mavenLocal()"]
    C --> U["Ứng dụng tiêu thụ có mavenCentral()"]
```

Khi kiểm thử bản công khai, bằng chứng cần lấy từ nhánh **Maven Central → ứng dụng tiêu thụ độc lập**.

## 3. Vì sao cấu hình cả hai kho có thể gây hiểu nhầm?

Xét cấu hình Kotlin DSL:

```kotlin
repositories {
    mavenLocal()
    mavenCentral()
}

dependencies {
    implementation("com.acme.libs:text-codec:1.4.0")
}
```

Nếu Maven Local đang có phiên bản `1.4.0`, Gradle có thể phân giải nó tại nguồn local trước khi cần đọc bản ở Central. Kể cả khi Central chưa có artifact này, bài kiểm tra trên máy phát triển vẫn có thể thành công.

Thứ tự repository và metadata rất quan trọng. Gradle thường tìm theo **thứ tự repository được khai báo**; khi xác định được một module từ một repository, Gradle có cơ chế gắn artifact và metadata vào nguồn đó, thay vì tự động ghép nội dung từ mọi repository. Hành vi cache và repository stickiness cũng ảnh hưởng kết quả. Do đó, chỉ đảo thứ tự repository không phải phép chứng minh mạnh rằng bản phát hành trên Central đúng và đầy đủ.

### Ba tình huống cụ thể

| Tình huống | Máy phát triển có `mavenLocal()` | Ứng dụng chỉ dùng Central | Kết luận |
| --- | --- | --- | --- |
| Đã `publishToMavenLocal`, chưa phát hành Central | Có thể tải thành công | Báo không tìm thấy GAV | Bản local **chưa phải** bản công khai |
| Central có `1.4.0`, local cũng có `1.4.0` nhưng JAR khác nội dung | Có thể tải bản local | Tải bản công khai (nếu không có mirror/cache khác thay thế) | Kiểm thử local chưa xác nhận bytecode công khai |
| Local có `1.5.0-SNAPSHOT`, Central chỉ có `1.4.0` | Thử được bản mới ở local | Không thể tải đúng `1.5.0-SNAPSHOT` từ Central nếu Central không có tọa độ đó | Không được đổi nhận xét “build local thành công” thành “release đã khả dụng” |

Đối với Maven Central, một bản release theo GAV phải được coi là bất biến. Tránh tái sử dụng cùng một phiên bản để phát hành nhiều nội dung khác nhau. Nếu cần sửa sau khi phát hành, chọn **version mới**, rồi kiểm chứng lại.

## 4. Cấu hình Gradle chỉ lấy dependency từ Maven Central

Cách đáng tin cậy để kiểm chứng một bản phát hành là dùng **dự án tiêu thụ mới, độc lập với repository của thư viện**. Trong phép thử ấy, chỉ cho phép repository ứng dụng là Maven Central.

### Cách 1: Cấu hình đơn giản ở build.gradle.kts

```kotlin
// build.gradle.kts của dự án TIÊU THỤ
plugins {
    java
}

repositories {
    mavenCentral()
}

dependencies {
    implementation("com.acme.libs:text-codec:1.4.0")
}
```

Đoạn trên dùng tọa độ giả định. Chỉ chạy khi thư viện này thực sự đã được phát hành, hoặc thay bằng GAV của bản phát hành cần kiểm chứng.

Nếu dự án dùng Groovy DSL (`build.gradle`), phần tương đương là:

```groovy
plugins {
    id 'java'
}

repositories {
    mavenCentral()
}

dependencies {
    implementation 'com.acme.libs:text-codec:1.4.0'
}
```

Điểm cần xác minh: file tiêu thụ **không chứa `mavenLocal()`** trong danh sách repositories được áp dụng, cũng không trỏ tới repository nội bộ có thể thay thế Central.

### Cách 2: Khóa nguồn repository trong settings.gradle.kts

Đối với multi-module hoặc CI, có thể kiểm soát repository tại settings:

```kotlin
// settings.gradle.kts của dự án tiêu thụ độc lập
rootProject.name = "verify-public-release"

dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
    repositories {
        mavenCentral()
    }
}
```

Và ở `build.gradle.kts`:

```kotlin
plugins {
    java
}

dependencies {
    implementation("com.acme.libs:text-codec:1.4.0")
}
```

`RepositoriesMode.FAIL_ON_PROJECT_REPOS` khiến Gradle báo lỗi nếu project hoặc plugin cố thêm repository ở cấp project. Nhờ đó, phép thử tránh vô tình dùng một `repositories { mavenLocal() }` được thêm trong build script của module. Tuy nhiên, cấu hình này không thay thế việc rà soát các init script hoặc chính sách Gradle cấp tổ chức có thể sửa hành vi build.

Repository dùng để tải **Gradle plugin** (tại `pluginManagement.repositories`) là cơ chế khác. Trong ví dụ dùng built-in `java` plugin, phép thử tập trung vào phụ thuộc JVM của ứng dụng.

## 5. Kiểm chứng bản phát hành theo hai lớp

Cần kiểm tra cả **repository** lẫn **hành vi sử dụng được của thư viện**.

### Lớp A: Central thật sự có POM và JAR của đúng GAV

Với GAV giả định `com.acme.libs:text-codec:1.4.0`, đường dẫn Maven repository chuẩn có dạng:

```text
groupId:artifactId:version
com.acme.libs:text-codec:1.4.0

POM:
https://repo.maven.apache.org/maven2/com/acme/libs/text-codec/1.4.0/text-codec-1.4.0.pom

JAR:
https://repo.maven.apache.org/maven2/com/acme/libs/text-codec/1.4.0/text-codec-1.4.0.jar
```

Dùng `curl` để kiểm tra phản hồi HTTP từ Central (thay GAV trong URL bằng bản phát hành thật):

```bash
curl -fIL \
  https://repo.maven.apache.org/maven2/com/acme/libs/text-codec/1.4.0/text-codec-1.4.0.pom

curl -fIL \
  https://repo.maven.apache.org/maven2/com/acme/libs/text-codec/1.4.0/text-codec-1.4.0.jar
```

Lệnh `-I` chỉ lấy header; mã HTTP thành công chỉ chứng minh URL có thể truy cập, **không kiểm chứng nội dung bên trong**. Nếu cần đọc POM thực tế, tải về bằng `curl -fL -o text-codec-1.4.0.pom URL` hoặc mở trực tiếp URL trên trình duyệt.

Với những artifact có `packaging=pom` như BOM, **không kỳ vọng có JAR**. Với JAR thông thường, hãy xác định POM và JAR tương ứng. Tùy loại phát hành, còn cần đối chiếu source/Javadoc JAR, chữ ký và metadata bắt buộc.

Nếu Central chưa có version mới ngay sau khi vừa thao tác publish, cần kiểm tra **trạng thái phát hành** ở Central Portal. Việc bản nháp/đợt upload được chấp nhận chưa nhất thiết đồng nghĩa mọi artifact đã được công bố cho người tiêu thụ.

### Lớp B: Ứng dụng độc lập tải và dùng được dependency

Sau khi Central công bố bản phát hành, từ dự án chỉ có `mavenCentral()`, chạy Gradle Wrapper:

```bash
./gradlew dependencies --configuration compileClasspath

./gradlew dependencies --configuration runtimeClasspath

./gradlew dependencyInsight \
  --dependency text-codec \
  --configuration runtimeClasspath

./gradlew compileJava
./gradlew test
```

Trên Windows PowerShell, thay `./gradlew` bằng `.\gradlew.bat`, chạy lệnh trên một dòng hoặc dùng ký tự nối dòng theo PowerShell.

Điểm cần quan sát:

1. `dependencies` hiển thị đúng GAV và version đã được chọn trên configuration phù hợp.
2. `dependencyInsight` cho biết đường đi và lý do chọn phiên bản, nhất là khi có dependency bắc cầu hoặc constraint/BOM.
3. `compileJava` chứng minh ứng dụng có thể tham chiếu các lớp công khai dự kiến.
4. `test` có thể chứng minh hành vi nghiệp vụ cơ bản hoạt động cùng các dependency runtime cần thiết.

**Báo cáo dependency không chứng minh chất lượng chức năng.** Ngược lại, một bài test ứng dụng thành công trên máy cá nhân cũng chưa chứng minh nó tải artifact từ Central nếu repository hoặc cache chưa được cô lập.

### Phép thử tải thực tế với Gradle User Home mới

Trong một lần kiểm chứng độc lập, có thể dùng một Gradle User Home tách biệt để loại ảnh hưởng của dependency cache đã được tích lũy trong môi trường phát triển:

```bash
./gradlew \
  --gradle-user-home .gradle-central-verification \
  dependencies --configuration runtimeClasspath
```

Gradle User Home mới thường cần tải Gradle distribution và metadata/dependency từ mạng, nên môi trường CI phải có quyền truy cập các endpoint tương ứng. Cách này tách cache Gradle, **không tự loại Maven Local**; điều kiện tiên quyết vẫn là build chỉ khai báo Maven Central cho dependency tiêu thụ.

Tạo môi trường mới không nhất thiết phải lặp lại mỗi lần build CI. Khi đã xác nhận nguồn, cache Gradle có thể giúp CI chạy nhanh; phép smoke test độc lập có thể thực hiện ở bước xác minh release hoặc khi điều tra sự cố.

## 6. Vì sao --refresh-dependencies và --offline không thay thế phép thử Central-only?

Hai tham số thường bị hiểu sai:

| Lệnh/chế độ | Nó làm gì? | Nó không chứng minh điều gì? |
| --- | --- | --- |
| `--refresh-dependencies` | Buộc Gradle kiểm tra lại trạng thái resolution/metadata/artifact theo quy tắc cache và repository; có thể dùng cơ chế HTTP kiểm tra thay đổi | Không buộc Gradle bỏ qua `mavenLocal()`; cũng không nhất thiết tải lại toàn bộ byte nếu dữ liệu không đổi |
| `--offline` | Chỉ dùng dữ liệu phù hợp đã có trong cache, không truy cập repository từ xa trong lần build đó | Không chứng minh một bản mới hiện có trên Maven Central |
| Gradle User Home mới | Giảm ảnh hưởng của cache dependency Gradle từ build trước | Không tự tắt init script, Maven Local hay repository khác trong cấu hình |
| `mavenCentral()` là repository duy nhất cho project | Giới hạn repository mục tiêu của dependency ứng dụng | Không tự kiểm tra giấy phép, chữ ký, tính tương thích hoặc API |

Nếu muốn biết artifact **thật sự có trên Central**, có thể kết hợp URL trực tiếp từ `repo.maven.apache.org` với phép build tiêu thụ **Central-only** trên môi trường độc lập. Không cần xóa toàn bộ thư mục `~/.gradle` hoặc `~/.m2` trên máy phát triển; các hành động đó có thể ảnh hưởng dự án khác và chưa chắc giải quyết đúng nguyên nhân.

Một kiểm tra minh họa không đáng tin:

```kotlin
repositories {
    mavenLocal()
    mavenCentral()
}
```

```bash
./gradlew --refresh-dependencies test
```

Lệnh có thể chạy thành công nhờ artifact trên Maven Local. Kết luận “bản release đã xuất hiện trên Maven Central” từ kết quả đó là **không có cơ sở**.

## 7. POM, artifact và nguồn gốc: phải kiểm tra gì sau khi phân giải?

Thành công của dependency resolution chỉ là một phần của quy trình phát hành đáng tin cậy. Hãy kiểm tra thêm:

| Hạng mục | Dấu hiệu cần xác nhận | Công cụ/bằng chứng |
| --- | --- | --- |
| GAV | `groupId`, `artifactId`, `version` khớp thông báo release và dependency Gradle | Trang Central, URL repository, báo cáo `dependencies` |
| POM | Metadata về dự án, license, developers, SCM và dependency phù hợp | File `.pom` của đúng version |
| JAR chính | Chứa các lớp/API dự kiến, không phải bản biên dịch nhầm từ nhánh khác | Tải JAR từ Central, `jar tf`, compile test |
| Sources/Javadoc | Các artifact bổ sung có mặt khi bản phát hành yêu cầu | URL repository và danh sách asset |
| Chữ ký, checksum | File và thông tin xác minh phù hợp quy trình của Central; khóa ký đáng tin | Kiểm tra chữ ký với khóa công khai đã được xác minh; đối chiếu checksum từ nguồn đáng tin |
| Dependency bắc cầu | Không mất dependency runtime hoặc chọn sai version | `dependencies`, `dependencyInsight`, chạy test |
| Khả năng tái lập | Một môi trường không có artifact local vẫn lấy được cùng version | Consumer project Central-only, CI độc lập |

Checksum so sánh với giá trị cùng nguồn có thể phát hiện dữ liệu truyền tải bị lỗi, nhưng **không tự chứng minh danh tính nhà phát hành**. Với chữ ký, cần xác nhận cả tính hợp lệ của chữ ký lẫn việc khóa ký thực sự thuộc nhà phát hành đáng tin. Nếu yêu cầu cung cấp provenance/SBOM, cần xem các bằng chứng đó riêng theo chính sách dự án.

Một lỗi POM điển hình: JAR chính đã upload nhưng POM khai báo sai dependency runtime. Gradle vẫn có thể phân giải JAR và compile được một số lớp, nhưng ứng dụng gặp `NoClassDefFoundError` hoặc `ClassNotFoundException` khi chạy. Vì thế, bước kiểm tra runtime hoặc integration test là cần thiết đối với API có dependency bắc cầu.

## 8. Bài thực hành: nhìn thấy lỗi do bản local che khuất bản Central

Bài thực hành giả định bạn đang có quyền làm việc với một thư viện JVM thử nghiệm. Không dùng tọa độ của bên thứ ba để thử publish.

### Bước 1: Tạo bản local của thư viện

Trong dự án thư viện có cấu hình `maven-publish`, đặt version thử nghiệm chưa được công bố lên Central, chẳng hạn `0.1.0-localtest`:

```kotlin
group = "com.acme.training"
version = "0.1.0-localtest"
```

Đảm bảo đã khai báo một `MavenPublication` (như ví dụ `mavenJava` ở mục 2), rồi chạy:

```bash
./gradlew publishToMavenLocal
```

GAV thực tế sẽ phụ thuộc `group`, `artifactId` trong publication và `version`. Ví dụ này chỉ minh họa cách tạo một artifact local để thử nghiệm, không phải phiên bản release nên công bố rộng rãi.

### Bước 2: Dự án consumer dùng cả local và Central

Tạo một consumer project khác có `build.gradle.kts`:

```kotlin
plugins {
    java
}

repositories {
    mavenLocal()
    mavenCentral()
}

dependencies {
    implementation("com.acme.training:training-lib:0.1.0-localtest")
}
```

Giả sử `artifactId` của publication là `training-lib`. Chạy:

```bash
./gradlew dependencies --configuration runtimeClasspath
```

Khi bản local được xuất bản thành công và cấu hình trùng GAV, Gradle có thể phân giải dependency. Nếu dependency thực tế không tồn tại hoặc publication đặt `artifactId` khác, cần điều chỉnh GAV cho khớp.

### Bước 3: Loại Maven Local rồi thử lại

Thay cấu hình:

```kotlin
repositories {
    mavenCentral()
}
```

Chạy:

```bash
./gradlew --refresh-dependencies \
  dependencies --configuration runtimeClasspath
```

Để giảm tác động của cache, có thể chạy thêm trên một Gradle User Home độc lập:

```bash
./gradlew --gradle-user-home .gradle-central-verification \
  dependencies --configuration runtimeClasspath
```

Nếu version `0.1.0-localtest` chưa hề xuất bản lên Central, lần kiểm tra Central-only sẽ không tìm thấy artifact. **Đây là kết quả mong đợi**, giúp phát hiện phép thử ban đầu chỉ thành công vì Maven Local.

### Bước 4: Kiểm chứng một artifact công khai có thật

Thay GAV bằng một artifact đã công bố trên Maven Central, ví dụ:

```kotlin
dependencies {
    implementation("org.slf4j:slf4j-api:2.0.16")
}
```

Với `mavenCentral()` là repository tiêu thụ duy nhất, Gradle có thể phân giải artifact công khai nếu kết nối mạng và môi trường build bình thường. So sánh sự khác biệt về kết quả với GAV `0.1.0-localtest` chỉ tồn tại trong Maven Local.

### Bước 5: Trả lời câu hỏi

1. Vì sao cùng một `implementation(GAV)` chạy được khi có `mavenLocal()` và thất bại khi chỉ có `mavenCentral()`?
2. `--refresh-dependencies` có đủ để bỏ qua một bản local đang được ưu tiên không?
3. Nếu hai nguồn có cùng GAV nhưng JAR khác nhau, tại sao kiểm tra Central-only cần thực hiện riêng?
4. Cần những bằng chứng nào để thông báo rằng một release đã có thể được tải và sử dụng từ Central?

## 9. Quy trình kiểm chứng phát hành trong CI/CD

Một pipeline phân phối thư viện có thể chia thành các giai đoạn độc lập:

```mermaid
flowchart TD
    B["Build thư viện và chạy unit tests"] --> L["Tùy chọn: publishToMavenLocal và test tích hợp"]
    L --> P["Tạo publication: POM, JAR, sources, Javadoc, chữ ký"]
    P --> R["Publish và xác nhận trạng thái release trên Central"]
    R --> W["Kiểm tra URL POM/JAR công khai theo GAV"]
    W --> C["Consumer project mới: chỉ mavenCentral()"]
    C --> T["Resolve dependency, compile và integration tests"]
    T --> D{"Toàn bộ kiểm tra đạt?"}
    D -->|Có| A["Công bố GAV và hướng dẫn dùng cho người dùng"]
    D -->|Không| F["Điều tra version, POM, dependency và đường phát hành"]
```

**Các điểm cần áp dụng cho CI:**

- **GAV bất biến:** ấn định version phát hành, không kiểm thử một tọa độ rồi công bố tọa độ khác.
- **Test local riêng:** sử dụng `publishToMavenLocal` để bắt lỗi đóng gói trước khi công bố, nhưng ghi nhãn rõ đó chỉ là kiểm thử bản local.
- **Bước xác nhận Central:** chờ quy trình publish được xác nhận hoàn tất; kiểm tra artifact qua URL Central theo đúng GAV.
- **Consumer độc lập:** dùng build sample ở mục 4, dependency repository Central-only, không dùng `mavenLocal()` và không dùng các bản JAR được khai báo qua `files(...)`/`flatDir`.
- **Kết quả có thể tái hiện:** lưu thông tin phiên bản Gradle Wrapper, GAV, lệnh chạy, kết quả cây phụ thuộc, kiểm thử compile/runtime và thời điểm kiểm tra.
- **Mạng và quyền truy cập:** nếu runner chỉ dùng repository mirror do chính sách mạng, ghi rõ phép kiểm tra đó xác minh mirror. Muốn kết luận nguồn công khai Central trực tiếp thì cần thêm bằng chứng từ Central hoặc môi trường có khả năng truy cập Central.
- **Khôi phục khi lỗi:** nếu bản công khai không sử dụng được, tránh ghi đè cùng version; sửa và phát hành version mới, cập nhật chỉ dẫn cho người dùng.

Một ví dụ tối giản về tác vụ kiểm tra ở bước hậu phát hành (chạy trong **consumer project** riêng đã cấu hình chỉ `mavenCentral()`):

```bash
./gradlew --gradle-user-home .gradle-release-smoke \
  --no-daemon \
  dependencies --configuration runtimeClasspath

./gradlew --gradle-user-home .gradle-release-smoke \
  --no-daemon \
  test
```

Đây là mẫu các lệnh kiểm tra, chưa phải một pipeline CI đầy đủ. Hãy dùng đúng GAV vừa phát hành trong `dependencies`, bảo đảm bản thử nghiệm có test phù hợp và cấu hình build thực sự chỉ tiêu thụ từ Maven Central. Nếu phép thử phụ thuộc vào cache hoặc mirror, ghi lại nguồn và giới hạn của kết quả.

## 10. Những lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| “Máy tôi build được, CI báo `Could not find ...`” | Máy có artifact từ `mavenLocal()`, CI không có; hoặc version chưa phát hành | Kiểm tra danh sách repository, GAV và file POM/JAR trực tiếp trên Central |
| `publishToMavenLocal` thành công nhưng Central Search không có artifact | Chỉ mới cài artifact cục bộ; quy trình publish Central chưa hoàn tất | Kiểm tra quy trình publish, trạng thái deployment và quyền namespace |
| Dùng cả `mavenLocal()` và `mavenCentral()` nhưng class API khác bản Central | JAR local cùng GAV có nội dung khác | Thử consumer Central-only, so sánh JAR công khai và phát hành version mới nếu cần |
| `--offline` chạy được nhưng CI online thiếu dependency | Artifact có trong cache local, remote đã khác hoặc CI bị hạn chế mạng | Kiểm tra online trên môi trường mới, kiểm tra cấu hình repository/network |
| `--refresh-dependencies` vẫn lấy bản không mong muốn | Repository local/mirror vẫn có hiệu lực hoặc Gradle chọn module theo metadata/rule khác | Kiểm tra nguồn repository, các init script, dependency graph và consumer Central-only |
| POM/JAR có trên Central nhưng Gradle không tìm thấy | Sai GAV, sai URL, bộ lọc repository, proxy/SSL hoặc config project | Đối chiếu đường dẫn Central và `dependencyResolutionManagement`, xem log phân giải |
| Dependency resolve được nhưng chạy lỗi `ClassNotFoundException` | POM/dependency runtime không đủ, scope sai hoặc binary không tương thích | Xem runtimeClasspath, POM, chạy integration test |
| Thấy `mavenLocal()` nhưng không tìm thấy JAR ở `~/.m2/repository` | Maven Local được đổi đường dẫn hoặc publication có GAV khác | Kiểm tra cấu hình Maven local repository, tên artifact và kết quả publication |

Một nguyên tắc quan trọng: **đừng tự xóa toàn bộ cache Maven/Gradle để “sửa” phép kiểm tra**. Nên kiểm tra đúng repository và tọa độ trước, dùng dự án tiêu thụ mới hoặc Gradle User Home riêng khi cần bằng chứng độc lập.

## 11. Checklist xác nhận release trước khi thông báo cho người dùng

| Câu hỏi | Bằng chứng cần có |
| --- | --- |
| Namespace đã được xác minh và release được công bố chưa? | Trạng thái phát hành từ Central Portal hoặc quy trình publishing được sử dụng |
| Có đúng GAV và version đã hứa không? | `groupId:artifactId:version` trong POM, Central và consumer |
| POM và artifact công khai có tồn tại không? | URL `repo.maven.apache.org` đúng version (tùy packaging) |
| Consumer có thực sự chỉ dùng Central không? | `repositories` hoặc `dependencyResolutionManagement`, không có Maven Local trong phép thử |
| Artifact có giải quyết dependency thành công không? | Báo cáo `dependencies` và `dependencyInsight` |
| API và runtime sử dụng được không? | `compileJava`, `test`, bài thử tích hợp trên consumer độc lập |
| Có đủ nguồn gốc và thông tin phát hành không? | POM, license, SCM, sources/Javadoc, chữ ký và bằng chứng tương ứng yêu cầu Central |
| CI có thể tái lập kết quả không? | Log pipeline, version Gradle Wrapper, GAV, cấu hình repository và kết quả kiểm tra |

Khi hoàn thành các bước trên, bạn có cơ sở để phát biểu cụ thể: **“Bản `GAV` này đã có thể được ứng dụng độc lập tải từ Maven Central và sử dụng qua Gradle trong môi trường kiểm chứng được mô tả.”** Đây là bằng chứng mạnh hơn việc bản thư viện chỉ xây dựng và cài thành công trên máy tác giả.

## Tài liệu tham khảo chính thức

- [Gradle — Declaring Repositories Basics](https://docs.gradle.org/current/userguide/declaring_repositories_basics.html): khai báo repository và `mavenLocal()`, `mavenCentral()`.
- [Gradle — Repository Types](https://docs.gradle.org/current/userguide/supported_repository_types.html): các loại repository và cách Gradle phân giải artifact.
- [Gradle — Centralizing Repository Declarations](https://docs.gradle.org/current/userguide/centralizing_repositories.html): quản lý repository bằng `dependencyResolutionManagement`.
- [Gradle — Maven Publish Plugin](https://docs.gradle.org/current/userguide/publishing_maven.html): publication Maven và tác vụ `publishToMavenLocal`.
- [Gradle — Dependency Caching](https://docs.gradle.org/current/userguide/dependency_caching.html): cache, refresh và offline resolution.
- [Gradle — Viewing and Debugging Dependencies](https://docs.gradle.org/current/userguide/viewing_debugging_dependencies.html): `dependencies` và `dependencyInsight`.
- [Sonatype Central — Publishing](https://central.sonatype.org/publish/): quy trình phát hành và trạng thái xuất bản.
- [Sonatype Central — Publishing Requirements](https://central.sonatype.org/publish/requirements/): metadata và artifact yêu cầu khi phát hành.
- [Sonatype Central — Search](https://central.sonatype.org/search/): kiểm tra artifact công khai theo GAV.

