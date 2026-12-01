# Sử dụng Gradle Wrapper hoặc Maven Wrapper trong pipeline

Một pipeline Java cần dùng đúng phiên bản JDK, build tool và dependency để kết quả có thể tái lập giữa máy phát triển và GitLab Runner. Cài Gradle hoặc Maven toàn cục trên runner khiến pipeline phụ thuộc vào cấu hình của máy chạy. **Gradle Wrapper** (`./gradlew`) và **Maven Wrapper** (`./mvnw`) giải quyết vấn đề này bằng cách lưu cấu hình phiên bản build tool cùng project và tự tải bản phân phối tương ứng khi cần.

Trong module thực hành GitLab CI/CD này, wrapper là điểm bắt đầu để chuẩn hóa bước build và test Java. Job chọn image JDK phù hợp, gọi wrapper đã commit trong repository, cache dependency để tăng tốc, xuất JUnit report để GitLab hiển thị kết quả kiểm thử và lưu JAR/WAR thành artifact cho các bước sau.

## 1. Vì sao nên dùng Wrapper trong CI?

Nếu pipeline chạy lệnh `gradle build` hoặc `mvn package`, runner phải có đúng phiên bản Gradle/Maven được cài sẵn. Hai runner khác nhau có thể cài phiên bản khác nhau, khiến build hoạt động trên máy này nhưng lỗi trên máy khác.

Wrapper chuyển thông tin phiên bản build tool vào repository:

- Gradle Wrapper dùng script `gradlew`/`gradlew.bat` cùng cấu hình trong `gradle/wrapper/gradle-wrapper.properties` và các file wrapper cần thiết.
- Maven Wrapper dùng script `mvnw`/`mvnw.cmd` cùng cấu hình trong `.mvn/wrapper/`; các file đi kèm phụ thuộc loại wrapper được tạo.
- Người phát triển và CI gọi cùng script wrapper, do đó dùng cùng phiên bản build tool được project chỉ định.

```mermaid
flowchart TD
    A["GitLab job được Runner khởi chạy"] --> B["Chọn image có JDK phù hợp"]
    B --> C["Checkout repository và wrapper files"]
    C --> D["Khôi phục dependency cache"]
    D --> E["Chạy ./gradlew hoặc ./mvnw"]
    E --> F["Wrapper kiểm tra cấu hình và tải build tool nếu cần"]
    F --> G["Compile và chạy tests"]
    G --> H["JUnit reports và JAR/WAR artifacts"]
```

Wrapper không thay thế JDK. Nó quản lý phiên bản Gradle hoặc Maven; image của job vẫn phải cung cấp Java runtime/JDK phù hợp với phiên bản build tool và project.

## 2. Chuẩn bị Gradle Wrapper trong repository

Một project Gradle thường commit các thành phần sau:

```text
project/
├── build.gradle hoặc build.gradle.kts
├── settings.gradle hoặc settings.gradle.kts
├── gradlew
├── gradlew.bat
└── gradle/
    └── wrapper/
        ├── gradle-wrapper.jar
        └── gradle-wrapper.properties
```

File `gradle-wrapper.properties` chỉ định phiên bản phân phối Gradle:

```properties
distributionBase=GRADLE_USER_HOME
distributionPath=wrapper/dists
distributionUrl=https\://services.gradle.org/distributions/gradle-8.10.2-bin.zip
distributionSha256Sum=<SHA256_OF_DISTRIBUTION>
zipStoreBase=GRADLE_USER_HOME
zipStorePath=wrapper/dists
```

Thay `<SHA256_OF_DISTRIBUTION>` bằng checksum SHA-256 chính xác của gói phân phối được chọn. `distributionSha256Sum` cho phép wrapper xác minh file tải về trước khi sử dụng. Nếu bỏ qua thuộc tính này, wrapper vẫn tải distribution theo URL nhưng không có bước kiểm tra checksum do thuộc tính này cung cấp.

Các bước chuẩn bị:

1. Chọn phiên bản Gradle tương thích với JDK và plugin của project.
2. Tạo hoặc cập nhật wrapper bằng Gradle trên máy phát triển.
3. Commit cả script wrapper và các file cấu hình/binary wrapper được project tạo ra.
4. Đảm bảo script `gradlew` có executable bit trong Git.
5. Kiểm tra `distributionUrl` dùng HTTPS và phiên bản được ghim rõ ràng.

Trên máy Unix, nếu script chưa có quyền thực thi, có thể sửa quyền trước khi commit:

```bash
chmod +x gradlew
git add gradlew
git update-index --chmod=+x gradlew
```

Không nên xóa `gradle-wrapper.jar` hoặc tự viết lại wrapper script để làm gọn repository. Các file đó thuộc bộ wrapper được Gradle sinh ra và cần được quản lý cùng phiên bản.

## 3. Chuẩn bị Maven Wrapper trong repository

Một project Maven thường có cấu trúc:

```text
project/
├── pom.xml
├── mvnw
├── mvnw.cmd
└── .mvn/
    └── wrapper/
        ├── maven-wrapper.properties
        └── maven-wrapper.jar (nếu loại wrapper đã tạo sử dụng file này)
```

File `.mvn/wrapper/maven-wrapper.properties` chỉ định Maven distribution mà wrapper sẽ sử dụng. Ví dụ:

```properties
distributionUrl=https://repo.maven.apache.org/maven2/org/apache/maven/apache-maven/3.9.9/apache-maven-3.9.9-bin.zip
wrapperUrl=https://repo.maven.apache.org/maven2/org/apache/maven/wrapper/maven-wrapper/3.3.2/maven-wrapper-3.3.2.jar
```

Các thuộc tính và file đi kèm có thể khác nhau theo phiên bản Maven Wrapper và loại wrapper được tạo. Hãy giữ nguyên cấu trúc do lệnh wrapper tạo ra, commit đầy đủ file cần thiết và ghim phiên bản Maven rõ ràng.

Các bước chuẩn bị tương tự Gradle:

1. Chọn Maven version tương thích với project và plugin.
2. Tạo/cập nhật Maven Wrapper bằng công cụ wrapper phù hợp.
3. Commit `mvnw`, `mvnw.cmd` và thư mục `.mvn/wrapper` cần thiết.
4. Đảm bảo `mvnw` có executable bit trong Git.
5. Dùng `./mvnw` trong pipeline thay cho `mvn` cài toàn cục.

```bash
chmod +x mvnw
git add mvnw
git update-index --chmod=+x mvnw
```

Maven Wrapper tải Maven distribution được khai báo trong properties. Nếu môi trường CI bị chặn Internet hoặc Maven Central, cần cấu hình mirror/proxy và quyền truy cập phù hợp; không nên âm thầm chuyển sang Maven version cài sẵn trên runner vì sẽ làm mất tính nhất quán.

## 4. Chọn JDK và tương thích toolchain

Image của job cần chứa JDK phù hợp. Ví dụ dùng Eclipse Temurin:

```yaml
image: eclipse-temurin:21-jdk
```

Chọn JDK theo yêu cầu của source code, plugin và wrapper version. Một project có thể compile target Java 17 nhưng chạy Gradle bằng JDK 21 nếu phiên bản Gradle và plugin hỗ trợ; hai khái niệm này cần được cấu hình rõ ràng.

Với Gradle, có thể khai báo Java toolchain trong `build.gradle`:

```groovy
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}
```

Với Maven, có thể đặt release target trong `pom.xml`:

```xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
</properties>
```

`maven.compiler.release` cần Maven Compiler Plugin có phiên bản hỗ trợ thuộc tính này. Nếu dùng Maven Toolchains Plugin, cần cung cấp toolchain JDK tương ứng trong môi trường CI. Không nên giả định đặt `release` trong POM sẽ tự cài một JDK khác cho runner.

Trước khi chọn image, kiểm tra:

- Phiên bản JDK mà ứng dụng cần để compile và test.
- Phiên bản Gradle/Maven wrapper có hỗ trợ chạy trên JDK đó không.
- Plugin build, test, code generation và annotation processing có tương thích không.
- Image có CA certificates, shell và công cụ hệ thống mà build cần không.

## 5. Chạy Gradle Wrapper trong GitLab CI

Ví dụ job Gradle chạy test và build JAR:

```yaml
stages:
  - verify
  - build

gradle_test:
  stage: verify
  image: eclipse-temurin:21-jdk
  variables:
    GRADLE_USER_HOME: "$CI_PROJECT_DIR/.gradle"
  cache:
    key:
      prefix: gradle
      files:
        - gradle/wrapper/gradle-wrapper.properties
    paths:
      - .gradle/caches/
      - .gradle/wrapper/
  script:
    - ./gradlew --no-daemon --stacktrace test
  artifacts:
    when: always
    reports:
      junit: "**/build/test-results/test/TEST-*.xml"
    expire_in: 1 week

gradle_build:
  stage: build
  image: eclipse-temurin:21-jdk
  variables:
    GRADLE_USER_HOME: "$CI_PROJECT_DIR/.gradle"
  cache:
    key:
      prefix: gradle
      files:
        - gradle/wrapper/gradle-wrapper.properties
    paths:
      - .gradle/caches/
      - .gradle/wrapper/
  script:
    - ./gradlew --no-daemon --stacktrace clean build
  artifacts:
    paths:
      - "**/build/libs/*.jar"
    expire_in: 1 week
```

Giải thích:

- `image` cung cấp JDK cho Gradle và project.
- `GRADLE_USER_HOME` đặt thư mục cache vào workspace để Runner có thể lưu/khôi phục.
- `cache:paths` lưu dependency cache và Gradle wrapper distribution.
- `./gradlew` sử dụng đúng phiên bản được khai báo trong repository.
- `--no-daemon` phù hợp với job CI ngắn hạn; `--stacktrace` cung cấp thêm thông tin khi build lỗi.
- `artifacts:reports:junit` đưa kết quả test XML vào giao diện GitLab.
- `artifacts:paths` lưu JAR từ các module để job sau tải về.

Ví dụ dùng key theo `gradle-wrapper.properties` giúp tách cache khi wrapper version đổi. Với dự án có dependency locking hoặc version catalog, có thể đưa lockfile/version catalog phù hợp vào cache key để cache thay đổi khi dependency thay đổi. Cần điều chỉnh đường dẫn theo cấu trúc thực tế của repository.

Trong project multi-module, glob `**/build/libs/*.jar` thu thập JAR từ nhiều module. Nếu project chỉ tạo một JAR ở module cụ thể, nên dùng đường dẫn cụ thể hơn để tránh upload nhầm file trung gian hoặc JAR không dùng cho phát hành.

## 6. Chạy Maven Wrapper trong GitLab CI

Ví dụ Maven chạy `verify`, thu thập JUnit report và lưu JAR:

```yaml
stages:
  - verify

maven_verify:
  stage: verify
  image: eclipse-temurin:21-jdk
  variables:
    MAVEN_OPTS: "-Dmaven.repo.local=$CI_PROJECT_DIR/.m2/repository"
  cache:
    key:
      prefix: maven
      files:
        - pom.xml
    paths:
      - .m2/repository/
  script:
    - ./mvnw -B -ntp clean verify
  artifacts:
    when: always
    reports:
      junit:
        - "**/target/surefire-reports/TEST-*.xml"
        - "**/target/failsafe-reports/TEST-*.xml"
    paths:
      - "**/target/*.jar"
    expire_in: 1 week
```

Giải thích:

- `./mvnw` dùng Maven version được ghim trong `.mvn/wrapper`.
- `-B` bật batch mode phù hợp với CI; `-ntp` tắt dòng tiến trình tải dependency để log gọn hơn.
- `clean verify` chạy các phase đến `verify`, bao gồm các plugin/test được cấu hình trong lifecycle của project.
- `MAVEN_OPTS` đặt local repository vào workspace để cache có thể lưu thư mục `.m2/repository`.
- Surefire thường ghi unit test XML trong `target/surefire-reports`; Failsafe ghi integration test XML trong `target/failsafe-reports` nếu project cấu hình plugin này.

Nếu project không dùng Failsafe, có thể bỏ pattern tương ứng. Với multi-module Maven, glob giúp thu thập báo cáo và JAR trong các module con. Hãy kiểm tra tên plugin và đường dẫn báo cáo thực tế trong POM; không phải mọi plugin test đều tự tạo JUnit XML ở cùng vị trí.

`pom.xml` gốc có thể không phản ánh toàn bộ dependency của multi-module project nếu các POM con quản lý phiên bản riêng. Khi cần cache key chính xác hơn, có thể dùng lockfile hoặc một file dependency manifest được duy trì ổn định; không đưa file thay đổi không liên quan vào key chỉ để làm cache mới thường xuyên.

## 7. Cache dependency mà không làm mất tính đúng đắn

Gradle và Maven đều có local repository/cache để tránh tải lại dependency. Cache giúp tăng tốc nhưng không phải dữ liệu bắt buộc để build thành công.

| Build tool | Thư mục thường cache trong CI | Lợi ích |
|---|---|---|
| Gradle | `$GRADLE_USER_HOME/caches/`, `$GRADLE_USER_HOME/wrapper/` | Tái sử dụng dependency, metadata và Gradle distribution đã tải. |
| Maven | `.m2/repository/` khi `maven.repo.local` trỏ vào workspace | Tái sử dụng artifact dependency và plugin đã tải. |

Một số lưu ý:

- Không cache `build/` hoặc `target/` như cách truyền đầu ra giữa job; dùng artifacts.
- Dùng cache key có xét wrapper version, lockfile và môi trường khi cần.
- Không để job không tin cậy ghi vào cache mà job phát hành tin cậy sẽ sử dụng.
- Không cache credential, `settings.xml` chứa mật khẩu, private key hoặc file `.env`.
- Nếu cache miss, wrapper và build tool vẫn phải tải dependency hoặc distribution cần thiết.
- Với runner autoscaling hoặc nhiều runner, cần cấu hình distributed cache backend nếu muốn các runner chia sẻ cache.

### Maven settings và repository riêng

Nếu project dùng Maven repository nội bộ, có thể cung cấp `settings.xml` qua CI/CD variable dạng file hoặc secret manager. Ví dụ lệnh:

```bash
./mvnw -B -ntp -s "$MAVEN_SETTINGS_FILE" clean verify
```

`MAVEN_SETTINGS_FILE` cần trỏ tới file được cấp an toàn cho job. Không commit credential vào `pom.xml`, `.mvn` hoặc cache. Nếu settings chỉ chứa mirror URL công khai, có thể quản lý trong repository; phần xác thực nên được cấp riêng theo môi trường.

## 8. Test reports và build artifacts

GitLab có thể hiển thị JUnit test report nếu job upload XML theo `artifacts:reports:junit`. Đây là báo cáo để giao diện tổng hợp kết quả test; nó không thay thế artifact file đầu ra.

```yaml
artifacts:
  when: always
  reports:
    junit: "**/build/test-results/test/TEST-*.xml"
  paths:
    - "**/build/reports/tests/"
    - "**/build/libs/*.jar"
  expire_in: 1 week
```

`when: always` giúp thu thập report ngay cả khi test thất bại, nếu job tạo được file báo cáo. `reports:junit` cho GitLab biết cách phân tích XML; `paths` giữ thêm HTML report hoặc JAR để tải xuống/chuyển cho job sau.

Với Maven, đường dẫn thường là `target/surefire-reports/TEST-*.xml` và `target/failsafe-reports/TEST-*.xml`. Với Gradle, đường dẫn mặc định của test task là `build/test-results/test/TEST-*.xml`. Nếu project đổi output directory hoặc dùng custom test task, cần cập nhật glob.

Không phải mọi test framework đều tự sinh JUnit XML. Kiểm tra plugin, test task và cấu hình report trước khi khai báo đường dẫn. Nếu glob không khớp file nào, GitLab có thể không hiển thị kết quả test dù lệnh test đã chạy.

## 9. Multi-module và nhiều JDK

Project Java multi-module thường có một wrapper ở repository root. Hãy chạy wrapper tại root để build toàn bộ project theo `settings.gradle` hoặc parent `pom.xml`, trừ khi mục tiêu là build một module cụ thể.

Ví dụ Gradle chỉ build module `service-api`:

```yaml
script:
  - ./gradlew --no-daemon :service-api:clean :service-api:test :service-api:build
```

Ví dụ Maven chỉ build module `service-api` và các dependency module cần thiết:

```yaml
script:
  - ./mvnw -B -ntp -pl service-api -am clean verify
```

`-pl` chọn project/module; `-am` yêu cầu Maven build thêm module phụ thuộc cần thiết. Hãy dùng đúng module path được khai báo trong project.

Nếu một project cần nhiều JDK, có thể dùng matrix hoặc các job riêng với image khác nhau:

```yaml
java_tests:
  stage: test
  parallel:
    matrix:
      - JDK_IMAGE: ["eclipse-temurin:17-jdk", "eclipse-temurin:21-jdk"]
  image: "$JDK_IMAGE"
  script:
    - ./gradlew --no-daemon test
```

Ví dụ này giả định project wrapper, plugins và code tương thích với cả JDK 17 và 21. Nếu Gradle wrapper hoặc plugin chưa hỗ trợ JDK mới, job tương ứng sẽ thất bại; matrix không tự giải quyết tương thích toolchain.

## 10. Xử lý các vấn đề thường gặp

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| `Permission denied: ./gradlew` hoặc `./mvnw` | Script wrapper chưa có executable bit trong Git. | Sửa mode file và commit; kiểm tra bằng `git ls-files --stage`. |
| `Could not find or load main class` khi chạy wrapper | Wrapper JAR/file cấu hình thiếu, sai hoặc không tương thích. | Commit đầy đủ wrapper files được tool tạo và kiểm tra properties. |
| Wrapper không tải được distribution | Runner không có mạng, proxy/mirror sai hoặc URL không truy cập được. | Kiểm tra network, proxy, CA certificates và URL distribution. |
| `Unsupported class file major version` hoặc lỗi Java version | JDK chạy build không tương thích với Gradle/Maven/plugin hoặc bytecode. | Chọn JDK phù hợp và kiểm tra toolchain/plugin versions. |
| Build tải dependency mỗi lần | Cache path sai, key thay đổi liên tục, runner không chia sẻ backend hoặc cache upload thất bại. | Kiểm tra log cache, key, `GRADLE_USER_HOME`, `maven.repo.local` và backend Runner. |
| Test chạy nhưng GitLab không hiển thị report | Glob JUnit sai hoặc plugin không sinh XML. | Kiểm tra file XML thực tế và cập nhật `artifacts:reports:junit`. |
| Job sau không tìm thấy JAR | Job build không khai báo artifact hoặc job sau không tải artifact. | Khai báo `artifacts:paths` và dependency/`needs` phù hợp. |
| Maven không truy cập repository nội bộ | Thiếu mirror, settings hoặc credential. | Cấp `settings.xml` an toàn và kiểm tra quyền truy cập repository. |
| Gradle build treo hoặc log thiếu thông tin | Daemon/process hoặc dependency download gặp vấn đề. | Thử `--no-daemon --stacktrace --info`, kiểm tra network và resource runner. |

Khi điều tra, hãy giữ lại log wrapper, phiên bản JDK/build tool và thông báo lỗi đầy đủ. Tránh xóa cache ngay khi build thất bại; trước tiên xác định lỗi do toolchain, network, dependency, quyền file hay cache backend.

## 11. Checklist trước khi đưa pipeline Java vào sử dụng

- Repository commit wrapper script và toàn bộ file wrapper cần thiết.
- Wrapper version được ghim và URL distribution đáng tin cậy.
- Script wrapper có executable bit trên runner Unix.
- Image job cung cấp JDK tương thích với wrapper, plugin và source.
- Java toolchain hoặc Maven compiler release được khai báo rõ.
- Pipeline gọi `./gradlew` hoặc `./mvnw`, không phụ thuộc build tool toàn cục.
- Cache chỉ chứa dependency/distribution có thể tải lại.
- JUnit report glob khớp file XML thực tế.
- JAR/WAR được lưu bằng artifact và có thời hạn phù hợp.
- Credential repository riêng được cấp qua cơ chế an toàn.
- Build vẫn chạy đúng khi cache trống hoặc runner mới được tạo.

## 12. Ghi nhớ

Gradle Wrapper và Maven Wrapper giúp pipeline Java sử dụng đúng phiên bản build tool mà project khai báo. Runner vẫn cần JDK tương thích, wrapper files đầy đủ và quyền thực thi script. Gọi `./gradlew` hoặc `./mvnw` trong job, cache local dependency để giảm thời gian tải, xuất JUnit XML qua `artifacts:reports:junit` và lưu JAR/WAR bằng `artifacts:paths`. Cache chỉ là tối ưu; artifact mới là đầu ra được chuyển giao cho job sau. Khi tách bạch wrapper, JDK, cache, report và artifact, pipeline Java sẽ dễ tái lập, dễ điều tra và ít phụ thuộc vào cấu hình riêng của runner.
