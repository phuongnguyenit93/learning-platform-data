# Kiểm tra Gradle hoặc Maven vẫn truy cập kho ngoài Nexus

Khi Sonatype Nexus Repository được chọn làm điểm truy cập artifact tập trung, các lệnh build Maven và Gradle cần lấy dependency, plugin và metadata thông qua repository nội bộ đã được phê duyệt. Nếu một build vẫn kết nối trực tiếp đến Maven Central, Gradle Plugin Portal hoặc một kho công cộng khác, nguyên nhân thường nằm ở một điểm khai báo repository chưa được chuyển, một cấu hình người dùng/CI ghi đè cấu hình chung, hoặc một luồng tải riêng như Gradle Wrapper.

Việc kiểm tra cần phân biệt hai câu hỏi: công cụ build đang lấy dependency từ URL nào, và máy build có còn khả năng kết nối trực tiếp ra Internet hay không. Chỉ thay URL trong một file cấu hình không chứng minh rằng mọi luồng tải đã đi qua Nexus. Bài này trình bày cách truy vết Maven và Gradle, kiểm soát các điểm cấu hình thường bị bỏ sót và xác minh bằng một build sạch.

## 1. Hiểu các luồng tải cần được kiểm soát

Một build Java có thể tạo nhiều kết nối độc lập:

- Maven tải dependency và metadata từ các mục `repositories`, tải plugin từ `pluginRepositories`, hoặc lấy repository từ POM cha và profile đang hoạt động.
- Maven Deploy Plugin đẩy artifact đến URL khai báo trong `distributionManagement`. Đây là luồng publish riêng với luồng tải dependency.
- Maven Wrapper có thể tải bản phân phối Maven theo `distributionUrl` trong `.mvn/wrapper/maven-wrapper.properties` trước khi Maven chạy.
- Gradle tải plugin theo `pluginManagement.repositories`, plugin kiểu cũ qua `buildscript.repositories`, và dependency của project qua `repositories` hoặc `dependencyResolutionManagement.repositories`.
- Gradle Wrapper tải bản phân phối Gradle theo `distributionUrl` trong `gradle/wrapper/gradle-wrapper.properties` trước khi chạy build.
- Build script, plugin hoặc tác vụ tùy chỉnh có thể tự tải file qua HTTP client, `curl`, `wget` hay thư viện riêng.

Do đó, một build có thể lấy dependency qua Nexus nhưng vẫn tải Gradle distribution từ Internet; hoặc plugin đã qua Nexus nhưng dependency của project vẫn lấy từ một repository khai báo trong `build.gradle`. Cần kiểm tra từng luồng thay vì chỉ tìm một URL trong project.

```mermaid
flowchart TD
    A[CI worker] --> B{Loại yêu cầu}
    B --> C[Maven hoặc Gradle dependency/plugin]
    B --> D[Maven hoặc Gradle Wrapper distribution]
    B --> E[Script hoặc công cụ tải riêng]
    C --> F[Repository URL hiệu lực]
    F --> G[Nexus group/proxy]
    F -. cấu hình bỏ sót .-> H[Kho ngoài Nexus]
    D --> I[distributionUrl]
    E --> J[URL do script/plugin quyết định]
```

## 2. Kiểm tra Maven

### Những nơi Maven lấy repository

Maven có thể nhận repository từ nhiều nguồn, theo cấu hình của project và môi trường chạy:

1. `repositories` và `pluginRepositories` trong `pom.xml` của project.
2. POM cha: repository được khai báo ở parent có thể được kế thừa và không xuất hiện trực tiếp trong file POM hiện tại. BOM được import bổ sung thông tin quản lý dependency, vì vậy vẫn cần kiểm tra repository nguồn ở các cấu hình khác.
3. Profile trong POM hoặc trong `settings.xml`, kể cả profile được kích hoạt theo môi trường.
4. Global settings của Maven (`${maven.home}/conf/settings.xml`) và user settings (`~/.m2/settings.xml`).
5. Tham số dòng lệnh như `-s`, `-gs`, `-P`, cùng cấu hình được truyền từ job CI hoặc Maven Wrapper.

Kiểm tra file thực tế mà job sử dụng. Một máy developer có thể đọc `~/.m2/settings.xml`, trong khi CI truyền một file settings riêng qua `-s`. Cũng cần xem `MAVEN_HOME`, `M2_HOME`, `HOME`/profile người dùng và working directory của runner vì chúng quyết định các file cấu hình được nạp.

### Dùng mirror để chuyển mọi repository tải về Nexus

Trong môi trường cần tập trung toàn bộ yêu cầu repository từ xa, cấu hình một mirror có `mirrorOf` là `*` trong `settings.xml`. Ví dụ dưới đây đưa mọi repository từ xa mà Maven dùng để phân giải dependency và plugin về một Nexus group:

```xml
<settings>
  <mirrors>
    <mirror>
      <id>nexus-all</id>
      <name>Approved Nexus group</name>
      <url>https://nexus.example.com/repository/maven-public/</url>
      <mirrorOf>*</mirrorOf>
    </mirror>
  </mirrors>

  <servers>
    <server>
      <id>nexus-all</id>
      <username>${env.NEXUS_USER}</username>
      <password>${env.NEXUS_PASSWORD}</password>
    </server>
  </servers>
</settings>
```

Thay URL bằng endpoint group phù hợp với repository Maven đã được quản trị trên Nexus. `id` trong phần tử `server` phải khớp với `id` của mirror để Maven chọn đúng thông tin xác thực khi truy cập mirror. Cấp credential qua secret của CI và bảo vệ file settings; không lưu mật khẩu thật trong source control.

Một số điểm cần hiểu rõ:

- `mirrorOf=*` áp dụng cho repository từ xa dùng để tải, bao gồm repository khai báo trong POM và `pluginRepositories`. Đây là cách bắt các repository có tên khác nhau cùng đi qua một endpoint.
- Maven chọn một mirror phù hợp cho mỗi repository. Mirror không hợp nhất nhiều URL thành một danh sách failover. Nếu cần nhiều nguồn, cấu hình các thành viên và hành vi phục vụ ở Nexus.
- `mirrorOf=external:*` chỉ khớp các repository bên ngoài, loại trừ một số địa chỉ nội bộ như `localhost` và repository dùng `file:`. Chọn mẫu phù hợp với chính sách của tổ chức.
- Nếu có nhiều mirror cùng khớp một repository, thứ tự khai báo và quy tắc chọn mirror có thể ảnh hưởng kết quả. Tránh cấu hình chồng lấn khó dự đoán.
- `mirrorOf` không chuyển đích deploy của Maven. Publish vẫn dùng URL và `id` trong `distributionManagement`; cần kiểm tra đích hosted repository và quyền deploy riêng.

Nếu project dùng `distributionManagement`, ví dụ cấu hình publish có thể trông như sau:

```xml
<distributionManagement>
  <repository>
    <id>nexus-releases</id>
    <url>https://nexus.example.com/repository/maven-releases/</url>
  </repository>
  <snapshotRepository>
    <id>nexus-snapshots</id>
    <url>https://nexus.example.com/repository/maven-snapshots/</url>
  </snapshotRepository>
</distributionManagement>
```

Trong trường hợp này, `settings.xml` cần các phần tử `server` có `id` lần lượt là `nexus-releases` và `nexus-snapshots` với quyền phù hợp. Không cấp quyền deploy trên group repository chỉ để sửa lỗi publish; đích deploy thường là hosted repository được chỉ định.

### Xác định URL Maven thực sự sử dụng

Các lệnh sau giúp kiểm tra cấu hình hiệu lực:

```bash
mvn help:effective-settings -Doutput=effective-settings.xml
mvn help:effective-pom -Doutput=effective-pom.xml
```

Đọc kết quả để tìm profile đang hoạt động, mirror, repository và plugin repository. Hai goal trợ giúp cũng cần được tải và có thể bị ảnh hưởng bởi chính sự cố đang điều tra; nếu không chạy được, kiểm tra trực tiếp các file settings/POM và tham số của job.

Để xem Maven đang tải từ đâu, chạy lại đúng goal trong môi trường chẩn đoán với log chi tiết:

```bash
mvn -X -U verify
```

Tìm các dòng `Downloading from` và `Downloaded from`, rồi đối chiếu hostname với Nexus. `-U` yêu cầu Maven kiểm tra các bản phát hành còn thiếu và snapshot được cập nhật trên repository từ xa; chỉ dùng khi cần tái hiện hành vi kiểm tra từ xa, vì nó có thể tạo thêm request. Log debug và file effective settings có thể chứa đường dẫn nội bộ hoặc thông tin nhạy cảm; rà soát trước khi chia sẻ.

Nếu Maven vẫn kết nối trực tiếp, kiểm tra mirror có thực sự nằm trong settings được nạp hay không, mirror ID có sai, job có truyền file settings khác, profile có kích hoạt repository riêng, hoặc một Maven invocation khác được gọi bên trong build script.

## 3. Kiểm tra Gradle

Gradle có các nhóm repository riêng. Chuyển `repositories` trong `build.gradle` chưa đủ nếu plugin hoặc buildscript classpath vẫn dùng nguồn khác.

| Luồng | Nơi khai báo thường gặp | Mục đích |
|---|---|---|
| Plugin DSL | `pluginManagement.repositories` trong `settings.gradle` hoặc `settings.gradle.kts` | Tìm plugin marker và artifact của plugin dùng trong khối `plugins {}`. |
| Legacy buildscript | `buildscript.repositories` trong `build.gradle` hoặc `build.gradle.kts` | Tải classpath của build script và plugin kiểu cũ. |
| Dependency của project | `repositories` trong project build file hoặc `dependencyResolutionManagement.repositories` trong settings | Tải thư viện mà source code và các configuration của project phụ thuộc. |
| Repository được thêm tự động | Gradle init script, convention plugin hoặc plugin bên thứ ba | Có thể thêm repository khi build bắt đầu hoặc trong quá trình cấu hình. |
| Gradle distribution | `distributionUrl` trong `gradle-wrapper.properties` | Tải bộ Gradle trước khi thực thi build. |

### Tập trung repository dependency trong settings

Với Gradle hỗ trợ dependency resolution management, có thể khai báo repository chung trong `settings.gradle.kts`:

```kotlin
pluginManagement {
    repositories {
        maven {
            url = uri("https://nexus.example.com/repository/gradle-plugins/")
        }
    }
}

dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
    repositories {
        maven {
            url = uri("https://nexus.example.com/repository/maven-public/")
        }
    }
}
```

Trong ví dụ này, `gradle-plugins` cần được cấu hình trên Nexus để proxy nguồn plugin được phê duyệt; `maven-public` là group phục vụ dependency Maven thông thường. Nếu dùng Groovy DSL (`settings.gradle`), cú pháp sẽ khác nhưng nguyên tắc cấu hình giống nhau.

`RepositoriesMode.FAIL_ON_PROJECT_REPOS` làm build thất bại khi project hoặc plugin cố thêm repository cấp project ngoài danh sách được quản lý trong settings. Đây là cơ chế phát hiện cấu hình phân tán hữu ích trong môi trường cần quản trị tập trung. `pluginManagement.repositories` vẫn là cấu hình riêng cho việc phân giải plugin và phải được kiểm tra độc lập.

### Kiểm tra buildscript và init script

Nếu log cho thấy Gradle vẫn truy cập một kho ngoài Nexus, tìm các khai báo:

- `mavenCentral()`, `gradlePluginPortal()`, `google()` hoặc `maven { url = ... }` trong tất cả `settings.gradle*` và `build.gradle*`.
- `buildscript { repositories { ... } }` ở root project hoặc subproject.
- `pluginManagement.repositories` và các plugin marker repository.
- Init script trong `GRADLE_USER_HOME/init.gradle`, `init.gradle.kts` hoặc thư mục `init.d`; runner có thể đặt `GRADLE_USER_HOME` khác với tài khoản developer.
- Convention plugin, plugin nội bộ hoặc script áp dụng động repository trong lúc cấu hình build.

Không chỉ tìm trong repository mã nguồn. Một init script do image CI hoặc đội nền tảng cung cấp có thể chèn repository cho mọi build trên runner. Kiểm tra biến môi trường `GRADLE_USER_HOME`, tham số `-I/--init-script`, `-Dorg.gradle.project...` và lệnh Gradle thực tế trong job.

Nếu cần quản lý cả dependency của `buildscript`, cấu hình repository tương ứng trong `buildscript.repositories` hoặc dùng init script được quản trị để áp dụng chính sách chung. Không giả định `dependencyResolutionManagement.repositories` tự động thay thế mọi repository handler khác.

### Theo dõi repository Gradle được dùng

Chạy lại task thất bại với log `--info`:

```bash
./gradlew --info build
```

Trên Windows, dùng `gradlew.bat --info build`. Tìm URL hoặc hostname trong các dòng tải tài nguyên và đối chiếu với Nexus. Có thể kết hợp `--stacktrace` để tìm plugin hoặc task khởi tạo yêu cầu. Hạn chế dùng `--debug` trong log CI dùng chung vì log chi tiết có thể làm lộ thông tin nhạy cảm.

Khi cần tái hiện trên môi trường sạch, dùng một `GRADLE_USER_HOME` tạm thời để tránh cache cũ làm che khuất request. Lưu ý Gradle Wrapper có thể phải tải distribution vào vùng này; luồng đó được điều khiển bởi `distributionUrl`, không phải repository dependency.

## 4. Kiểm tra Maven Wrapper và Gradle Wrapper

Wrapper tải chính bộ công cụ build trước khi các repository dependency được xử lý. Vì thế, build có thể thất bại hoặc đi ra Internet trước khi log Maven/Gradle xuất hiện.

Với Maven Wrapper, kiểm tra `.mvn/wrapper/maven-wrapper.properties`: `wrapperUrl` (nếu được cấu hình) có thể tải Maven Wrapper JAR, còn `distributionUrl` tải bản phân phối Maven. Kiểm tra cả checksum nếu cấu hình có dùng. Với Gradle Wrapper, kiểm tra `gradle/wrapper/gradle-wrapper.properties`, ví dụ:

```properties
distributionUrl=https\://services.gradle.org/distributions/gradle-8.10.2-bin.zip
distributionSha256Sum=<sha256-da-duoc-xac-minh>
```

Thay giá trị placeholder bằng checksum SHA-256 thực tế lấy từ nguồn phát hành đáng tin cậy; không sao chép nguyên placeholder vào file cấu hình. Nếu chính sách yêu cầu worker chỉ tải qua Nexus, chuyển `distributionUrl` sang endpoint nội bộ đã được chuẩn bị để lưu trữ hoặc proxy đúng bản phân phối. Xác minh checksum của file phân phối và duy trì giá trị checksum trong cấu hình. Không bỏ kiểm tra checksum để xử lý lỗi kết nối.

Không nhầm `distributionUrl` với repository dependency. Maven mirror và Gradle dependency repositories không tự động thay URL của Wrapper. Cũng cần kiểm tra các bước cài đặt JDK, tải Node, tải Docker image hoặc công cụ phụ trợ trong pipeline vì chúng có thể tạo luồng Internet riêng.

## 5. Xác minh bằng mạng và log

### Phân biệt truy cập qua Nexus với truy cập trực tiếp

Thực hiện phép thử trong cùng runner, cùng user, cùng biến môi trường và cùng lệnh build gặp lỗi. So sánh:

1. URL xuất hiện trong log của Maven/Gradle.
2. Request tương ứng trong request log của Nexus, gồm thời điểm, path và repository.
3. Log proxy mạng, firewall hoặc DNS của CI để biết runner đã mở kết nối đến hostname bên ngoài nào.
4. Log của Nexus khi Nexus truy cập upstream. Kết nối từ Nexus đến upstream là hành vi dự kiến của proxy repository; kết nối từ runner đến upstream có thể cho thấy client đang bỏ qua Nexus.

Nếu build log chỉ hiển thị URL Nexus nhưng firewall ghi nhận runner kết nối trực tiếp đến một domain khác trong cùng thời gian, kiểm tra Wrapper, script tùy chỉnh, plugin tải riêng và các bước khác trong pipeline. Không kết luận rằng Nexus đã proxy một request nếu request đó không xuất hiện trong log Nexus hoặc không có bằng chứng tương quan khác.

### Dùng egress policy làm lớp kiểm soát cuối

Khi mục tiêu là bảo đảm máy build không truy cập repository công cộng trực tiếp, cấu hình network policy/firewall để runner chỉ được kết nối đến Nexus và các dịch vụ hạ tầng được phê duyệt. Cho phép máy chủ Nexus truy cập các upstream cần thiết theo danh sách kiểm soát riêng. Hai luồng mạng này khác nhau:

- **CI worker → Nexus:** tải dependency và publish vào hosted repository được cấp quyền.
- **Nexus → upstream:** proxy repository lấy nội dung từ nguồn từ xa.

Nếu chỉ thay cấu hình build mà runner vẫn có egress Internet không giới hạn, một project hoặc plugin mới có thể thêm repository ngoài Nexus. Ngược lại, nếu chặn egress trước khi chuẩn bị Nexus proxy và Wrapper distribution, build sẽ thất bại vì các tài nguyên chưa được cung cấp qua nguồn nội bộ.

Áp dụng policy theo từng môi trường, thử trong staging, ghi nhận danh sách endpoint được phép và có quy trình cập nhật khi thêm upstream hợp lệ. Tránh chặn toàn bộ mạng mà không xác định các dịch vụ cần thiết như DNS, identity, source control hoặc hệ thống cấp secret.

## 6. Quy trình điều tra khi phát hiện kết nối ngoài Nexus

1. **Thu thập bằng chứng.** Lưu lệnh build, thời điểm, hostname, URL đầy đủ đã loại bỏ thông tin nhạy cảm, task/goal đang chạy và đoạn log liên quan.
2. **Xác định loại request.** Phân loại là dependency, plugin, buildscript classpath, Wrapper distribution hay tải tùy chỉnh.
3. **Tìm nguồn khai báo.** Với Maven, xem effective settings/POM, profile, file settings và tham số CI. Với Gradle, xem settings, project build files, init scripts, plugin và Wrapper properties.
4. **Chọn repository Nexus phù hợp.** Xác minh proxy/group có đúng format, upstream, quyền đọc và nội dung cần thiết. Đối với publish, dùng hosted repository đích và quyền deploy riêng.
5. **Sửa tại nguồn cấu hình.** Thay URL ngoài bằng Nexus endpoint được phê duyệt hoặc loại bỏ khai báo thừa; cập nhật Wrapper distribution riêng nếu đó là nguồn request.
6. **Chạy lại với cache sạch.** Dùng local Maven repository hoặc `GRADLE_USER_HOME` tạm thời để buộc công cụ phân giải lại. Ví dụ Maven: `mvn -Dmaven.repo.local=/tmp/m2-nexus-check verify`; ví dụ Gradle trên shell POSIX: `GRADLE_USER_HOME=/tmp/gradle-nexus-check ./gradlew --info build`. Trên Windows, đặt biến môi trường theo cú pháp PowerShell hoặc tạo một user home tạm riêng cho tiến trình. Không dùng kết quả từ cache cũ làm bằng chứng duy nhất.
7. **Đối chiếu log.** Xác nhận request tải dependency/plugin xuất hiện tại Nexus và runner không mở kết nối trực tiếp đến repository ngoài trong lúc build.
8. **Bật kiểm soát egress phù hợp.** Sau khi mọi luồng hợp lệ đã có endpoint nội bộ, áp dụng network policy và xác minh lại pipeline.

Khi dùng cache sạch, thực hiện trong workspace thử nghiệm và bảo đảm đủ dung lượng. Không xóa cache dùng chung của runner đang phục vụ các pipeline khác chỉ để kiểm tra một build.

## 7. Các tình huống thường gặp

| Dấu hiệu | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Maven tải dependency qua Nexus nhưng plugin đi đến Maven Central | Thiếu mirror, settings CI không được nạp hoặc cấu hình plugin repository khác | Kiểm tra `pluginRepositories`, effective settings và `mirrorOf`; xác minh mirror có áp dụng cho repository plugin. |
| Gradle tải thư viện qua Nexus nhưng plugin DSL gọi Gradle Plugin Portal | `pluginManagement.repositories` vẫn dùng portal mặc định hoặc cấu hình ngoài Nexus | Khai báo plugin repository nội bộ proxy nguồn đã phê duyệt và kiểm tra plugin marker. |
| Gradle vẫn dùng URL khai báo trong subproject | Project build file hoặc plugin thêm repository | Dùng repository tập trung và `FAIL_ON_PROJECT_REPOS`; kiểm tra plugin/init script thêm repository. |
| Build truy cập Internet trước khi có log dependency | Wrapper tải distribution từ `distributionUrl` | Kiểm tra Maven/Gradle Wrapper properties và chuẩn bị distribution nội bộ có checksum. |
| Máy developer đi qua Nexus nhưng CI đi trực tiếp | CI dùng settings/init script, user home hoặc biến môi trường khác | So sánh cấu hình và command line trong chính job CI; kiểm tra `-s`, `GRADLE_USER_HOME` và init script. |
| Build cũ thành công, build trên worker mới thất bại | Cache cục bộ che giấu repository ngoài hoặc artifact chưa có trong Nexus | Chạy build trên cache sạch, xác định request thiếu và đưa nguồn về Nexus. |

## 8. Tiêu chí xác nhận đã khắc phục

Chỉ kết luận build đã đi qua Nexus khi có đủ bằng chứng phù hợp:

- Maven/Gradle log cho thấy dependency và plugin được tải từ endpoint Nexus đã phê duyệt.
- Request log của Nexus ghi nhận các request tương ứng trong cùng khoảng thời gian.
- Wrapper distribution cũng được tải từ nguồn nội bộ nếu chính sách yêu cầu toàn bộ công cụ build đi qua Nexus.
- Build trên cache sạch vẫn thành công, chứng minh kết quả không phụ thuộc vào cache cục bộ có sẵn.
- Network log hoặc egress policy xác nhận runner không truy cập trực tiếp repository công cộng trong quá trình kiểm thử.
- Luồng deploy dùng hosted repository được chỉ định, đúng credential và deployment policy.

Ghi lại các URL hợp lệ, repository Nexus tương ứng, file cấu hình và phiên bản công cụ trong runbook của đội vận hành. Khi nâng cấp plugin, Maven/Gradle hoặc Wrapper, chạy lại bài kiểm chứng vì bản nâng cấp có thể thêm repository hoặc thay đổi cách phân giải plugin. Việc duy trì cấu hình tập trung cùng kiểm soát egress giúp Nexus thực sự trở thành điểm kiểm soát artifact của chuỗi build và phát hành.
