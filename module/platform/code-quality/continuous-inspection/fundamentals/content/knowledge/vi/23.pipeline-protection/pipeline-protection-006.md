# Kiểm soát nguồn plugin, scanner và phiên bản dependency

Pipeline đánh giá chất lượng mã liên tục không chỉ chạy source code của dự án. Trong quá trình build và phân tích, pipeline còn tải và thực thi build plugin, scanner, thư viện, action, container image và nhiều dependency bắc cầu. Mỗi thành phần bổ sung đều có thể ảnh hưởng tới kết quả kiểm tra, tính tái lập của build và mức độ an toàn của chuỗi cung ứng phần mềm.

Nếu pipeline tải plugin từ nguồn không rõ ràng, dùng phiên bản trôi nổi hoặc không xác minh tính toàn vẹn của artifact, một thay đổi bên ngoài repository có thể làm kết quả CI thay đổi mà không có commit tương ứng. Trường hợp xấu hơn, artifact độc hại có thể thực thi trong runner với quyền truy cập source, token hoặc hệ thống nội bộ.

Vì vậy, kiểm soát nguồn plugin, scanner và phiên bản dependency là một phần của bảo vệ pipeline. Nhóm cần biết **artifact đến từ đâu, ai phát hành, phiên bản nào được sử dụng, cách xác minh artifact và cách cập nhật khi có bản vá**. Mục tiêu là tạo build có thể tái hiện, có thể truy vết và giảm rủi ro từ thành phần bên ngoài.

## 1. Phạm vi cần kiểm soát trong pipeline

Một pipeline Java hoặc đa ngôn ngữ thường tiêu thụ nhiều loại thành phần. Cần lập danh mục để không bỏ sót nguồn tải và cơ chế cập nhật.

| Thành phần | Ví dụ | Rủi ro nếu không kiểm soát |
|---|---|---|
| Build tool | Maven, Gradle | Phiên bản khác nhau làm thay đổi lifecycle hoặc hành vi resolve |
| Build plugin | Maven Compiler, Surefire, Checkstyle, JaCoCo, Gradle plugin | Plugin có thể thực thi mã trong quá trình build và tạo kết quả khác nhau |
| Scanner/analyzer | SonarScanner, SAST scanner, dependency scanner | Scanner sai phiên bản hoặc bị thay thế có thể bỏ sót hoặc tạo finding sai |
| Dependency trực tiếp | Thư viện được khai báo trong POM hoặc Gradle | Lỗi, lỗ hổng hoặc hành vi không tương thích |
| Dependency bắc cầu | Thư viện do dependency khác kéo vào | Rủi ro khó nhìn thấy nếu chỉ kiểm tra dependency trực tiếp |
| Plugin dependency | Thư viện mà build plugin cần để chạy | Có thể ảnh hưởng môi trường build dù không xuất hiện trong runtime application |
| Container image | Image của JDK, build agent, scanner hoặc service test | Tag có thể trỏ tới nội dung khác theo thời gian |
| CI action/task | Action hoặc reusable workflow từ bên ngoài | Script bên ngoài có thể truy cập source, artifact và secret của job |
| Script tải từ mạng | Shell script, installer, bootstrap script | Nội dung có thể thay đổi hoặc bị chèn mã độc |
| Repository/mirror | Maven repository, Gradle repository, package registry | Nguồn không tin cậy hoặc cấu hình fallback không kiểm soát |

Danh mục cần bao gồm cả thành phần chạy trong pipeline lẫn dependency của ứng dụng. Một plugin chỉ chạy lúc build vẫn có thể đọc source, sửa file, gọi mạng hoặc truy cập biến môi trường của runner; không nên coi build plugin là thành phần vô hại.

## 2. Xác định nguồn artifact đáng tin cậy

Nguồn tải quyết định nhóm đang nhận artifact từ đâu và có thể kiểm soát ai được phép phát hành hoặc thay thế artifact đó hay không.

Các nguồn thường gặp:

- Repository chính thức của hệ sinh thái hoặc nhà cung cấp.
- Repository nội bộ được tổ chức quản trị.
- Proxy/cache repository do nền tảng quản lý.
- Registry container có xác thực.
- Kho artifact đã được phê duyệt và kiểm tra trước khi đưa vào sử dụng.

### Ưu tiên nguồn đã được quản trị

Với tổ chức có repository manager, có thể cấu hình Maven/Gradle chỉ truy cập các repository nội bộ đã phê duyệt. Repository manager đóng vai trò proxy/cache tới upstream, áp dụng chính sách allowlist, quét thành phần và lưu metadata nguồn.

Lợi ích gồm:

- Tập trung kiểm soát nguồn và quyền publish.
- Giảm phụ thuộc trực tiếp vào nhiều registry bên ngoài.
- Có thể chặn group/artifact hoặc phiên bản không được phép.
- Giữ artifact đã dùng để tái hiện build khi upstream không còn khả dụng.
- Theo dõi lịch sử tải, publisher và metadata phục vụ điều tra.

Repository manager không tự động làm artifact an toàn. Cần cấu hình quyền ghi chặt, kiểm soát ai được publish, xác minh nguồn upstream và tránh cho phép người dùng không tin cậy ghi đè artifact đã phát hành.

### Không dùng nguồn tùy tiện trong build file

Không nên thêm repository lạ chỉ để tải được một dependency đang thiếu. Trước khi thêm nguồn mới, cần xác minh nhà cung cấp, domain, giao thức, chính sách xác thực, quyền publish và cơ chế kiểm tra artifact. URL HTTPS bảo vệ kênh truyền nhưng không tự chứng minh publisher hoặc nội dung artifact đáng tin cậy.

### Tránh cấu hình fallback không rõ ràng

Nếu một artifact không có trong repository nội bộ, công cụ có thể tiếp tục tìm ở repository công khai hoặc repository khác theo thứ tự cấu hình. Điều này có thể tạo rủi ro dependency confusion hoặc khiến cùng tọa độ artifact được lấy từ nguồn khác nhau.

Nhóm nên:

- Đặt repository nội bộ và chính sách proxy rõ ràng.
- Giới hạn namespace/group nội bộ để tránh bị thay thế bởi package cùng tên từ public registry.
- Không cấu hình repository tùy ý từ project không được tin cậy.
- Kiểm tra log resolve để biết artifact thực sự được tải từ đâu.
- Chỉ cho phép fallback tới nguồn đã được phê duyệt.

## 3. Pin phiên bản thay vì dùng phiên bản trôi nổi

**Pin version** nghĩa là khai báo phiên bản cụ thể cho build tool, plugin, scanner và dependency quan trọng. Khi version được cố định, cùng một commit sẽ có cơ hội tạo kết quả nhất quán hơn giữa các lần chạy.

Ví dụ phiên bản không ổn định:

```xml
<version>LATEST</version>
```

Hoặc trong Gradle:

```kotlin
dependencies {
    implementation("org.example:library:1.+")
}
```

Các cách khai báo này cho phép phiên bản được chọn thay đổi theo thời điểm resolve hoặc metadata repository. Một build hôm nay có thể nhận phiên bản khác với build của tuần trước dù source không thay đổi.

Nên khai báo phiên bản cụ thể đã được đánh giá:

```xml
<dependency>
    <groupId>org.example</groupId>
    <artifactId>library</artifactId>
    <version>2.4.1</version>
</dependency>
```

```kotlin
dependencies {
    implementation("org.example:library:2.4.1")
}
```

Ví dụ chỉ minh họa cách pin version; phiên bản thực tế cần được chọn từ nguồn đã phê duyệt và kiểm tra tương thích, bảo mật.

### Pin cả plugin và build extension

Không chỉ dependency của ứng dụng mới cần pin. Plugin build, formatter, scanner, compiler plugin, test runner và code generator cũng cần phiên bản rõ ràng.

Maven có thể khai báo phiên bản plugin trong `pom.xml` hoặc parent POM. Gradle có thể khai báo phiên bản plugin trong `plugins` hoặc `pluginManagement`. Nếu CI dùng scanner CLI riêng, cần pin phiên bản scanner hoặc pin image theo digest thay vì tải bản mới nhất ở mỗi lần chạy.

### Phiên bản gián tiếp và dependency bắc cầu

Pin dependency trực tiếp chưa chắc khóa toàn bộ dependency graph. Một dependency có thể kéo theo các thư viện khác với version được chọn theo quy tắc mediation hoặc resolution của build tool.

Cần xem dependency tree/graph, quản lý constraints và dùng cơ chế lock/verification phù hợp để biết chính xác những phiên bản được resolve. Khi dependency graph thay đổi, review diff của lockfile hoặc report trước khi hợp nhất.

## 4. Maven: quản lý plugin, dependency và wrapper

### Khai báo plugin version rõ ràng

Ví dụ trong POM:

```xml
<build>
    <pluginManagement>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.5.2</version>
            </plugin>
        </plugins>
    </pluginManagement>
</build>
```

`pluginManagement` quản lý cấu hình/phiên bản để các module sử dụng nhất quán; plugin chỉ chạy khi được khai báo hoặc kích hoạt phù hợp trong build. Dự án cần kiểm tra lifecycle và module inheritance để bảo đảm plugin thực sự được áp dụng ở nơi mong muốn.

### Quản lý repository

Maven phân biệt `repositories` cho dependency và `pluginRepositories` cho plugin. Có thể cấu hình repository trong POM hoặc, với chính sách dùng chung, trong `settings.xml`/repository manager do tổ chức quản lý.

Ví dụ cấu hình repository nội bộ trong POM:

```xml
<repositories>
    <repository>
        <id>company-releases</id>
        <url>https://repo.example.org/maven/releases</url>
    </repository>
</repositories>

<pluginRepositories>
    <pluginRepository>
        <id>company-plugins</id>
        <url>https://repo.example.org/maven/plugins</url>
    </pluginRepository>
</pluginRepositories>
```

URL là placeholder minh họa. Trong triển khai thực tế, nên dùng mirror/repository manager theo chính sách tổ chức, tránh nhúng credential trong POM. Cần xác minh thứ tự resolve và chính sách fallback để artifact không bị lấy từ nguồn ngoài dự kiến.

### Pin Maven Wrapper distribution

Repository nên commit Maven Wrapper và khai báo distribution cụ thể trong `.mvn/wrapper/maven-wrapper.properties`. Một số phiên bản wrapper hỗ trợ `distributionSha256Sum` để kiểm tra checksum của distribution được tải.

Ví dụ:

```properties
distributionUrl=https://repo.example.org/maven/apache-maven-3.9.9-bin.zip
distributionSha256Sum=REPLACE_WITH_VERIFIED_SHA256
```

Checksum phải lấy từ nguồn đáng tin cậy và được xác minh độc lập trước khi đưa vào repository. Không sao chép một digest chưa kiểm chứng từ cùng một nguồn đang tải file rồi coi đó là bằng chứng publisher hợp lệ.

### Dependency management và Enforcer

Với dự án nhiều module, `dependencyManagement` trong parent POM có thể tập trung phiên bản dependency. Maven Enforcer Plugin có thể kiểm tra một số quy tắc như phiên bản Maven/JDK, dependency convergence hoặc cấm dependency không mong muốn. Cần cấu hình plugin version cụ thể và lựa chọn rule phù hợp; Enforcer không thay thế việc xem xét nguồn và tính toàn vẹn artifact.

## 5. Gradle: quản lý plugin, repository và dependency graph

### Plugin management

Gradle có thể quản lý nguồn và phiên bản plugin tập trung trong `settings.gradle.kts`:

```kotlin
pluginManagement {
    repositories {
        maven {
            url = uri("https://repo.example.org/gradle-plugins")
        }
        gradlePluginPortal()
    }
    plugins {
        id("com.example.quality") version "1.8.0"
    }
}
```

Ví dụ dùng URL và plugin giả định. Repository thực tế cần được phê duyệt. Nếu tổ chức muốn chỉ dùng proxy nội bộ, cần cấu hình repository policy để tránh vô tình truy cập thêm nguồn công khai ngoài chính sách.

### Dependency repositories

Có thể tập trung repository dependency trong `dependencyResolutionManagement`:

```kotlin
dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
    repositories {
        maven {
            url = uri("https://repo.example.org/maven/public")
        }
    }
}
```

Chế độ `FAIL_ON_PROJECT_REPOS` giúp ngăn module tự thêm repository riêng, nếu phù hợp với cấu trúc dự án. Nhóm cần hiểu chính sách resolution của Gradle và các plugin trước khi áp dụng để không làm hỏng build hợp lệ.

### Dependency locking

Gradle dependency locking ghi lại phiên bản được resolve cho các configuration đã bật locking. Ví dụ:

```kotlin
dependencyLocking {
    lockAllConfigurations()
}
```

Sau khi bật locking, nhóm có thể tạo/cập nhật lock state bằng task phù hợp, ví dụ chạy build với `--write-locks`. Lockfile giúp các lần resolve sau dùng lại phiên bản đã khóa theo phạm vi được quản lý. Cần commit lockfile và review thay đổi khi dependency được cập nhật.

### Dependency verification

Gradle hỗ trợ dependency verification metadata để kiểm tra checksum hoặc chữ ký của artifact đã cấu hình. Có thể khởi tạo metadata bằng lệnh như:

```bash
./gradlew --write-verification-metadata sha256 help
```

Lệnh tạo metadata ban đầu không tự xác minh rằng mọi artifact đều an toàn. Nhóm cần kiểm tra nguồn và digest/chữ ký, review file verification metadata, và bảo vệ file đó như một phần cấu hình bảo mật. Khi cập nhật dependency hợp lệ, cập nhật metadata qua quy trình review có kiểm soát.

## 6. Kiểm tra tính toàn vẹn: checksum và chữ ký

Hai cơ chế thường dùng để kiểm tra artifact:

- **Checksum/digest:** tính giá trị băm của file và so sánh với giá trị tham chiếu đáng tin cậy để phát hiện nội dung bị thay đổi.
- **Digital signature:** xác minh artifact hoặc metadata được ký bởi khóa tương ứng, giúp kiểm tra tính xác thực của publisher và tính toàn vẹn nếu chuỗi tin cậy được thiết lập đúng.

Checksum và chữ ký giải quyết các câu hỏi khác nhau. Checksum chỉ có ý nghĩa khi digest tham chiếu được lấy từ nguồn đáng tin cậy và được bảo vệ. Nếu kẻ tấn công có thể thay cả artifact lẫn file checksum cùng nơi, so sánh checksum không bảo vệ được nguồn gốc.

Chữ ký cần xác minh chứng thư/khóa, danh tính publisher, chuỗi tin cậy và trạng thái khóa. Một file có chữ ký hợp lệ nhưng ký bởi publisher không được tin cậy vẫn không nên được chấp nhận.

### Khi nào cần xác minh?

- Maven/Gradle Wrapper distribution.
- Scanner binary hoặc installer tải trong CI.
- Container image dùng làm build agent hoặc scanner.
- Artifact phát hành nội bộ hoặc bên ngoài.
- Plugin và dependency quan trọng theo chính sách supply chain.

Không phải mọi hệ sinh thái đều cung cấp cùng cơ chế chữ ký. Hãy dùng cơ chế được nhà cung cấp và repository manager hỗ trợ, kết hợp allowlist nguồn, version pinning và theo dõi provenance.

## 7. Pin scanner và container image

Scanner thường được tải hoặc chạy trong pipeline. Nếu script luôn tải `latest`, một lần chạy mới có thể dùng scanner khác dù repository không thay đổi.

Nên:

- Chọn phiên bản scanner tương thích với server và ngôn ngữ.
- Pin phiên bản trong cấu hình pipeline hoặc build plugin.
- Xác minh checksum/chữ ký nếu nhà cung cấp cung cấp.
- Theo dõi thông báo bảo mật và lịch hỗ trợ phiên bản.
- Cập nhật có kiểm soát và chạy thử trên project đại diện.
- Ghi phiên bản scanner vào log/metadata của analysis.

Với container image, tag như `scanner:stable` hoặc `jdk:21` có thể được cập nhật để trỏ tới digest mới. Khi cần tính tái lập, pin image bằng digest:

```yaml
image: registry.example.org/ci/java-scanner@sha256:REPLACE_WITH_VERIFIED_DIGEST
```

Digest phải được lấy từ registry đáng tin cậy và được xác minh. Pin digest tăng khả năng tái hiện, nhưng cũng khiến nhóm cần chủ động cập nhật digest khi có bản vá bảo mật.

## 8. Quản lý dependency bắc cầu và SBOM

Dependency bắc cầu có thể đưa vào các thư viện mà lập trình viên không khai báo trực tiếp. Một thư viện nhỏ có thể kéo theo nhiều thành phần khác, mỗi thành phần có phiên bản, license và lịch sử lỗ hổng riêng.

Nhóm nên:

1. Xuất dependency tree hoặc graph cho ứng dụng và build plugin.
2. Phân biệt dependency compile/runtime/test/build tool.
3. Dùng lockfile hoặc constraints để kiểm soát phiên bản được resolve.
4. Quét vulnerability và license theo chính sách tổ chức.
5. Tạo Software Bill of Materials (SBOM) khi cần kiểm kê thành phần.
6. Lưu SBOM gắn với release hoặc artifact đã phát hành.
7. Theo dõi advisory để biết thành phần nào cần nâng cấp.

SBOM là danh mục thành phần phần mềm và quan hệ liên quan theo định dạng được chọn; nó không chứng minh các thành phần an toàn. SBOM có giá trị khi gắn với đúng artifact/revision, được tạo từ build có thể truy vết và được cập nhật khi dependency thay đổi.

### Phân biệt dependency ứng dụng và dependency build

Dependency ứng dụng được đóng gói hoặc dùng khi chạy. Dependency build gồm plugin, compiler extension, task và thư viện phục vụ quá trình tạo artifact. Cả hai đều cần kiểm soát vì build plugin có thể thực thi mã trong môi trường CI với quyền đáng kể.

## 9. Kiểm soát cache để tránh dùng artifact cũ hoặc sai nguồn

Cache giúp giảm thời gian tải dependency và tăng tốc pipeline, nhưng cache không phải nguồn chân lý cho phiên bản.

Các rủi ro gồm:

- Cache được chia sẻ giữa nhánh hoặc project không tin cậy.
- Artifact cũ còn tồn tại sau khi repository hoặc version policy thay đổi.
- Cache key không bao gồm lockfile, wrapper hoặc cấu hình quan trọng.
- Một job có quyền ghi cache được job đặc quyền khác sử dụng.
- Cache chứa file thực thi hoặc metadata bị thay đổi.

Thực hành tốt:

- Tạo cache key dựa trên build tool, JDK, lockfile và cấu hình có ảnh hưởng.
- Tách cache theo trust boundary, project hoặc nhóm runner khi cần.
- Không cho pipeline từ fork không tin cậy ghi vào cache dùng cho pipeline phát hành.
- Có cơ chế invalidate/refresh cache khi nghi ngờ bị nhiễm hoặc stale.
- Xác minh dependency bằng checksum/signature dù file được lấy từ cache nếu công cụ hỗ trợ.
- Không lưu secret trong cache.

Nếu cache bị xóa, build phải có khả năng tải lại artifact từ nguồn được phê duyệt và vẫn tái hiện được phiên bản theo cấu hình.

## 10. Bảo vệ credential và quyền truy cập repository

CI thường cần token để đọc repository riêng, tải package hoặc publish artifact. Credential cần được bảo vệ như quyền truy cập vào chuỗi cung ứng.

Nguyên tắc:

- Lưu secret trong secret manager hoặc cơ chế secret của CI.
- Cấp quyền đọc dependency riêng với quyền publish artifact.
- Dùng token có phạm vi nhỏ và thời hạn phù hợp.
- Không truyền credential qua command line nếu có thể tránh để không lộ trong process list hoặc log.
- Không ghi secret vào POM, Gradle script, Dockerfile hoặc file cấu hình được commit.
- Mask log và tránh bật debug có thể in header/token.
- Luân chuyển credential và thu hồi token không còn sử dụng.
- Tách quyền giữa pipeline PR thông thường và pipeline phát hành.

Với Maven, credential repository thường được đặt trong `settings.xml` hoặc secret injection theo runner. Với Gradle, có thể dùng environment variables hoặc Gradle properties được cung cấp an toàn. Không commit `settings.xml` cá nhân, `gradle.properties` chứa secret hoặc file key vào repository.

### PR từ fork hoặc nguồn không tin cậy

Pipeline chạy mã do contributor bên ngoài cung cấp không nên nhận quyền publish hoặc secret phát hành. Build script và plugin có thể thực thi mã tùy ý; vì vậy cần phân tách job kiểm tra không có secret khỏi job phát hành có quyền cao hơn. Chỉ chuyển artifact giữa các trust boundary sau khi xác minh nguồn và nội dung.

## 11. Cập nhật plugin, scanner và dependency có kiểm soát

Pin version giúp ổn định nhưng không có nghĩa giữ phiên bản cũ mãi mãi. Thành phần có thể xuất hiện lỗ hổng, hết hỗ trợ hoặc không tương thích với JDK/server mới.

Một quy trình cập nhật nên gồm:

1. **Theo dõi:** nhận thông báo release, advisory bảo mật và end-of-life của build tool/plugin/scanner.
2. **Đánh giá:** xác định thành phần bị ảnh hưởng, mức độ, đường sử dụng và phiên bản khắc phục.
3. **Lập thay đổi:** cập nhật version, lockfile, checksum/signature metadata và container digest trong một PR có thể review.
4. **Kiểm tra tương thích:** xem yêu cầu JDK, build tool, server scanner và plugin liên quan.
5. **Chạy xác minh:** clean build, test, static analysis, coverage và quality gate trên môi trường đại diện.
6. **Review supply chain:** xác minh nguồn, digest/chữ ký và diff dependency graph.
7. **Phát hành:** hợp nhất và triển khai theo quy trình chuẩn.
8. **Theo dõi:** kiểm tra lỗi pipeline, finding mới, runtime issue và khả năng rollback.

### Ưu tiên bản vá bảo mật

Không phải mọi bản cập nhật đều có mức khẩn cấp giống nhau. Có thể ưu tiên theo:

- Mức độ nghiêm trọng của advisory.
- Thành phần có thực sự được sử dụng trong build/runtime không.
- Khả năng khai thác trong môi trường của dự án.
- Quyền mà plugin/scanner có trong CI.
- Có bản vá hoặc biện pháp giảm thiểu chính thức không.
- Khả năng cập nhật và rủi ro tương thích.

Nếu cần ngoại lệ tạm thời, ghi owner, lý do, biện pháp giảm thiểu và ngày xem xét lại. Không để pin version trở thành lý do bỏ qua cảnh báo bảo mật đã xác nhận.

## 12. Theo dõi thay đổi dependency trong Pull Request

Một PR cập nhật dependency nên hiển thị những gì đã thay đổi và vì sao. Reviewer có thể kiểm tra:

- Dependency trực tiếp nào được thêm, bỏ hoặc nâng cấp?
- Dependency bắc cầu nào thay đổi theo?
- Có thay đổi repository hoặc nguồn tải không?
- Plugin/scanner có thay đổi quyền hoặc hành vi build không?
- Lockfile và verification metadata có được cập nhật nhất quán không?
- Có advisory hoặc breaking change liên quan không?
- Test và quality analysis đã chạy trên dependency graph mới chưa?

Bot cập nhật dependency có thể tự mở PR, nhưng nhóm vẫn cần review nguồn, phiên bản, changelog và kết quả CI. Không auto-merge chỉ dựa trên việc version number tăng hoặc bot báo không có vulnerability.

### Dùng allowlist và policy

Tổ chức có thể định nghĩa policy cho:

- Repository được phép truy cập.
- Namespace hoặc group artifact được phép.
- Phiên bản tối thiểu/tối đa hoặc phiên bản bị cấm.
- License không được chấp nhận.
- Severity vulnerability cần chặn.
- Plugin/action/container image được phép dùng.
- Nguồn publish và chữ ký/provenance bắt buộc.

Policy cần có quy trình exception rõ ràng và tránh tạo allowlist quá rộng. Mọi ngoại lệ nên có phạm vi, owner, lý do và thời hạn.

## 13. Provenance và khả năng tái hiện build

**Provenance** mô tả nguồn gốc và cách một artifact được tạo ra: source revision, build process, builder, dependency và thông tin liên quan. Provenance giúp điều tra khi artifact được phát hành có vấn đề hoặc cần xác minh build đến từ pipeline đáng tin cậy.

Để tăng khả năng tái hiện:

- Ghi commit SHA và trạng thái working tree của source.
- Pin build tool, plugin, scanner, dependency và container image.
- Lưu lockfile và verification metadata.
- Ghi JDK, OS/runner image và các biến môi trường có ảnh hưởng.
- Giữ build script và pipeline definition trong Git.
- Gắn report, SBOM và artifact với run ID/release ID.
- Lưu log đủ để biết lệnh và phiên bản đã chạy.

Build có thể tái hiện không chỉ phụ thuộc version. Thời gian, locale, timezone, thứ tự file, dependency bên ngoài và dữ liệu sinh ngẫu nhiên cũng có thể ảnh hưởng kết quả. Với build cần tính tái lập cao, nhóm nên kiểm soát các yếu tố này và xác minh bằng cách build lại trong môi trường độc lập.

## 14. Phân biệt lỗi nguồn, lỗi resolve và lỗi bảo mật

Khi dependency hoặc scanner không tải được, cần phân loại đúng để không xử lý sai nguyên nhân.

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Không tìm thấy artifact | Sai tọa độ/version, repository chưa đồng bộ hoặc thiếu quyền | Kiểm tra group/artifact/version, repository ID và access policy |
| Cùng version nhưng nội dung khác | Repository cho phép ghi đè hoặc artifact không bất biến | Kiểm tra checksum, repository audit log và nguồn publish |
| Build local khác CI | Wrapper/JDK/repository/profile/cache khác nhau | So sánh phiên bản, settings, lockfile và dependency graph |
| Scanner tự đổi phiên bản | Dùng latest hoặc script tải động | Pin version và xác minh nguồn tải |
| Checksum mismatch | Artifact bị thay đổi, mirror lỗi hoặc digest sai | Dừng sử dụng artifact, xác minh nguồn và điều tra repository/cache |
| Signature verification fail | Chữ ký không hợp lệ, khóa sai hoặc artifact bị thay đổi | Kiểm tra publisher, certificate/key và release metadata |
| Dependency có vulnerability | Phiên bản bị advisory ảnh hưởng | Xác định đường dependency và nâng cấp/giảm thiểu |
| Pipeline bị chậm do resolve | Nguồn xa, cache miss hoặc repository không ổn định | Kiểm tra repository manager và cache key |
| PR từ fork đọc được secret | Job không tách trust boundary | Thu hồi secret nếu cần, sửa quyền và pipeline trigger |

Checksum/signature mismatch hoặc nghi ngờ artifact bị thay thế cần được xử lý như sự kiện chuỗi cung ứng: dừng dùng artifact, giữ log cần thiết, kiểm tra cache và repository, xác minh nguồn đáng tin cậy rồi mới tiếp tục.

## 15. Ví dụ cấu hình pipeline có kiểm soát phiên bản

Ví dụ khái quát:

```yaml
variables:
  JAVA_VERSION: "21"
  MAVEN_WRAPPER_REQUIRED: "true"

stages:
  - verify
  - analyze

verify:
  stage: verify
  image: registry.example.org/ci/maven-jdk@sha256:REPLACE_WITH_VERIFIED_DIGEST
  script:
    - java -version
    - ./mvnw -B -C clean verify
  artifacts:
    when: always
    paths:
      - target/surefire-reports/
      - target/site/jacoco/jacoco.xml

analyze:
  stage: analyze
  needs:
    - verify
  script:
    - ./quality-scanner-pinned-version
  variables:
    QUALITY_TOKEN: $QUALITY_TOKEN
```

Đây là ví dụ cấu trúc, không phải cấu hình CI hoàn chỉnh. `image` phải dùng digest thật đã xác minh; `quality-scanner-pinned-version` đại diện cho lệnh hoặc binary đã được pin trong dự án; cách khai báo secret phụ thuộc nền tảng CI. Với Maven, `-C` yêu cầu kiểm tra checksum của dependency theo cơ chế Maven hỗ trợ, nhưng không thay thế việc xác minh publisher, repository và nguồn checksum. Cần kiểm tra chính xác hành vi checksum theo phiên bản Maven và repository đang sử dụng.

Không nên khai báo token thật trong YAML. Biến `QUALITY_TOKEN` phải được cấp từ secret store của CI và chỉ cho job cần thiết. Nếu PR từ fork không được tin cậy, không cung cấp token này cho job chạy mã bên ngoài.

## 16. Checklist bảo vệ nguồn plugin, scanner và dependency

- [ ] Có danh mục build tool, plugin, scanner, dependency trực tiếp/bắc cầu, action và container image.
- [ ] Repository/registry được phê duyệt và có owner quản lý.
- [ ] Không dùng repository tùy tiện hoặc fallback không kiểm soát.
- [ ] Maven/Gradle Wrapper và phiên bản build tool được pin.
- [ ] Plugin và scanner có phiên bản cụ thể, tương thích với môi trường.
- [ ] Dependency version và dependency graph được quản lý bằng constraints/lockfile khi phù hợp.
- [ ] Có xác minh checksum/chữ ký cho artifact quan trọng theo khả năng hệ sinh thái.
- [ ] Digest tham chiếu đến từ nguồn tin cậy và được review.
- [ ] Container image được pin bằng digest khi cần tái lập.
- [ ] Cache key bao gồm các file cấu hình quan trọng và được tách theo trust boundary.
- [ ] Secret được lưu trong cơ chế bảo mật của CI và cấp quyền tối thiểu.
- [ ] Pipeline từ fork hoặc nguồn không tin cậy không có quyền publish/secret phát hành.
- [ ] Có dependency scanning, SBOM hoặc inventory theo nhu cầu dự án.
- [ ] Có quy trình theo dõi advisory, cập nhật và xử lý ngoại lệ.
- [ ] PR nâng cấp dependency thể hiện rõ diff, nguồn, phiên bản và kết quả test.
- [ ] Build ghi nhận commit SHA, tool version, image digest và dependency metadata.
- [ ] Có quy trình xử lý checksum/signature mismatch hoặc nghi ngờ artifact bị thay thế.

## Kết luận

Kiểm soát nguồn plugin, scanner và phiên bản dependency giúp pipeline tránh thay đổi ngoài ý muốn, giảm rủi ro từ thành phần bên ngoài và tạo kết quả có thể tái hiện. Nhóm cần dùng nguồn đã được quản trị, pin build tool/plugin/scanner, kiểm soát dependency bắc cầu, xác minh checksum hoặc chữ ký khi phù hợp, quản lý cache và secret theo trust boundary, đồng thời cập nhật phiên bản theo quy trình có review. Khi metadata về source, toolchain, dependency và artifact được lưu cùng CI run, nhóm có thể truy vết vì sao một kết quả phân tích được tạo ra, điều tra sự cố chuỗi cung ứng và duy trì Quality Gate đáng tin cậy qua các commit và lần phát hành.
