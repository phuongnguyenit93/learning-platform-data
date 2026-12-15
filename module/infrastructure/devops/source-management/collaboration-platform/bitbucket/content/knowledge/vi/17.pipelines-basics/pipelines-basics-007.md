# Xây dựng pipeline Java với JDK, Gradle hoặc Maven

## 1. Mục tiêu bài học

Trong Bitbucket Cloud, nhóm phát triển Java thường làm việc qua repository Git, branch, pull request (PR), code review và merge checks. **Bitbucket Pipelines** giúp tự động biên dịch, chạy kiểm thử và đóng gói mỗi khi có commit hoặc sự kiện PR phù hợp. Nhờ đó, reviewer có bằng chứng rằng mã đang đề xuất có thể được xây dựng trong môi trường lặp lại được, thay vì phụ thuộc vào máy cá nhân của tác giả.

Bài thuộc chương **Pipelines cơ bản** trong module cộng tác Bitbucket. Sau bài học, bạn có thể:

- Giải thích vai trò **Docker image**, **JDK**, **Maven/Gradle**, **step**, **script**, **cache**, **artifact** và **trigger**.
- Chuẩn bị repository Java phù hợp và bật Pipelines trước khi thêm cấu hình.
- Viết `bitbucket-pipelines.yml` để chạy **Maven** trên một image có Maven và JDK tương thích.
- Viết cấu hình thay thế cho **Gradle Wrapper**, dùng image JDK phù hợp và giữ phiên bản Gradle ổn định.
- Phân biệt `mvn test`/`mvn verify` và `gradlew test`/`gradlew build`; biết cách xem báo cáo JUnit.
- Cấu hình cache phụ thuộc mà không nhầm cache với build artifact hoặc tự bỏ qua test.
- Chọn `default`, `branches` và `pull-requests` đúng mục đích; tránh pipeline trùng.
- Xử lý các lỗi thường gặp như sai Java version, wrapper không chạy, thiếu dependency, test fail, artifact không xuất hiện, thiếu secret.
- Liên hệ trạng thái build với PR review và merge checks, nhưng không coi pipeline xanh là bảo đảm mã không có lỗi.

> **Phạm vi:** Bitbucket **Cloud Pipelines** với bước build chạy trên **Linux Docker container**. Một số runner tự quản lý (Linux shell, Windows, macOS) có cách cung cấp môi trường khác. Các version/tag Docker trong ví dụ là lựa chọn minh họa; trước khi áp dụng cho dự án thật, kiểm tra tag còn tồn tại, tương thích và phù hợp chính sách bảo mật. Không thay đổi dự án hay branch production chỉ để làm thực hành.

## 2. Một pipeline Java hoạt động như thế nào?

```text
Developer push commit lên feature/API-142
                    |
                    v
             Bitbucket Cloud
            bitbucket-pipelines.yml
                    |
                    v
       Chọn pipeline theo trigger
          default / branches / PR
                    |
                    v
     Tạo step trong Linux Docker image
       JDK + Maven hoặc JDK + Gradle
                    |
               clone source
                    |
         restore dependency cache
                    |
                    v
        Compile -> Test -> Package
                    |
        +-----------+-----------+
        |                       |
      SUCCESS                 FAILED
        |                       |
   Upload artifact         Log/test report
   JAR/test report         để điều tra lỗi
        |                       |
        +-----------+-----------+
                    |
                    v
         Build status gắn với commit
         Reviewer xem kết quả ở PR
         Merge checks có thể sử dụng
```

Pipelines được định nghĩa trong **`bitbucket-pipelines.yml` tại gốc repository**, cùng cấp với `pom.xml` hoặc `settings.gradle`. File YAML mô tả **khi nào chạy** và **chạy lệnh gì**; mã Java, test và build tool vẫn được cấu hình theo chuẩn Maven/Gradle của chính dự án.

| Thành phần | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `image` | Môi trường container dùng cho step | `maven:3.9-eclipse-temurin-21` |
| JDK | Compiler/runtime Java cần cho build | Java 17 hoặc Java 21 |
| Maven | Tool đọc `pom.xml` | `mvn -B -ntp verify` |
| Gradle | Tool đọc `build.gradle`/`build.gradle.kts` | `./gradlew build` |
| `pipelines` | Cấu hình các luồng chạy | `default`, `branches`, `pull-requests` |
| `step` | Đơn vị công việc có môi trường/script/log | Build and test |
| `script` | Chuỗi lệnh shell thực thi theo thứ tự | `java -version`, `mvn verify` |
| `caches` | Lưu phụ thuộc để các lần sau đỡ tải lại | `maven`, `gradle` |
| `artifacts` | Lưu JAR/report hoặc chuyển file sang step sau | `target/*.jar` |
| Build status | Thể hiện kết quả chạy trên commit | Thành công, đang chạy, lỗi |

**Cần phân biệt:** `bitbucket-pipelines.yml` không phải `pom.xml` hay `build.gradle`. YAML chọn môi trường và lệnh CI; Maven/Gradle thực hiện đồ thị tác vụ, tải dependencies, kiểm thử và đóng gói.

## 3. Chuẩn bị repository và xác nhận lựa chọn build tool

### 3.1. Nhận diện dự án Maven hay Gradle

| Dấu hiệu trong repository | Maven | Gradle |
| --- | --- | --- |
| File khai báo chính | `pom.xml` | `build.gradle` hoặc `build.gradle.kts` |
| Wrapper | `mvnw`, `.mvn/wrapper/` | `gradlew`, `gradle/wrapper/` |
| Lệnh kiểm thử | `mvn test` hoặc `./mvnw test` | `./gradlew test` |
| Lệnh build đủ vòng | `mvn verify` | `./gradlew build` |
| Thư mục output thông thường | `target/` | `build/` |
| XML unit test thường gặp | `target/surefire-reports/` | `build/test-results/test/` |

Kiểm tra file build đang dùng và lệnh tương thích trên máy phát triển trước. Không **tự thêm đồng thời Maven và Gradle** chỉ vì một template CI có cả hai: repo sử dụng công cụ nào thì chọn pipeline phù hợp với công cụ đó.

### 3.2. Các yêu cầu tối thiểu

1. Có Bitbucket Cloud repository và quyền chỉnh sửa branch tính năng được giao.
2. Pipelines được bật trong repository theo chính sách và giới hạn build minutes của workspace.
3. Repository có dự án Java build được bằng Maven hoặc Gradle; các test cần thiết đã khai báo.
4. Biết phiên bản Java dự án yêu cầu: Java 17, 21 hay phiên bản khác.
5. Image chạy CI có **JDK** phù hợp với `maven-compiler-plugin`, Gradle toolchain hoặc Java source/target release.
6. Nếu dùng dependency repository private, credential phải được quản lý bằng **secured variables**; không commit mật khẩu vào `pom.xml` hoặc YAML.

Ví dụ cấu trúc Maven:

```text
api-service/
├── bitbucket-pipelines.yml
├── pom.xml
├── src/
│   ├── main/java/...
│   └── test/java/...
└── .gitignore
```

Ví dụ cấu trúc Gradle:

```text
api-service/
├── bitbucket-pipelines.yml
├── build.gradle.kts
├── settings.gradle.kts
├── gradlew
├── gradlew.bat
├── gradle/wrapper/
│   ├── gradle-wrapper.jar
│   └── gradle-wrapper.properties
└── src/
    ├── main/java/...
    └── test/java/...
```

Hai sơ đồ **chỉ là lựa chọn thay thế**. Nếu repository là multi-module, file root và đường dẫn output/test có thể khác; cần điều chỉnh commands và artifact patterns tương ứng.

### 3.3. Kiểm tra phiên bản Java và tính lặp lại

Không chọn JDK bằng cách đoán từ máy cá nhân. Đọc yêu cầu trong `pom.xml`, cấu hình Maven Compiler Plugin/Toolchains, hoặc Gradle Java toolchains. Ví dụ dự án yêu cầu Java 21:

```xml
<!-- Trích đoạn pom.xml minh họa: không phải file đầy đủ -->
<properties>
    <maven.compiler.release>21</maven.compiler.release>
</properties>
```

Với Gradle Java plugin:

```kotlin
// Trích đoạn build.gradle.kts minh họa
java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(21))
    }
}
```

Gradle Wrapper phải thuộc phiên bản **hỗ trợ chạy trên JDK được chọn**; tương thích Java language/toolchain và tương thích JVM chạy Gradle là hai câu hỏi khác nhau. Nên xác nhận bằng bảng tương thích chính thức Gradle và chạy test CI thử nghiệm.

## 4. Bật Pipelines và tạo file cấu hình

### 4.1. Các bước trên Bitbucket Cloud

1. Đăng nhập đúng workspace và mở repository.
2. Chọn **Pipelines** ở thanh điều hướng.
3. Nếu chưa bật, chọn **Create your first pipeline** hoặc yêu cầu quản trị viên bật Pipelines trong **Repository settings → Pipelines → Settings** tùy giao diện/quyền.
4. Chọn template Java hoặc **Start from scratch** để chỉnh YAML.
5. Tạo `bitbucket-pipelines.yml` tại **gốc repository** trên một **feature branch**.
6. Sử dụng trình **YAML validator** do Bitbucket cung cấp để kiểm tra cấu trúc trước khi commit.
7. Commit/push branch và mở **Pipelines** để xem run, step, logs và trạng thái.
8. Chỉ tạo PR vào nhánh được bảo vệ sau khi build thử đạt yêu cầu.

Không sửa `bitbucket-pipelines.yml` trên `main` nếu branch có chính sách chỉ merge qua PR. File CI cũng cần được code review, vì sửa lệnh shell hoặc image có thể làm mã không tin cậy chạy với quyền/secret nhạy cảm.

### 4.2. Cấu trúc YAML tối giản

```yaml
image: eclipse-temurin:21-jdk

pipelines:
  default:
    - step:
        name: Check Java environment
        script:
          - java -version
          - echo "Checking build environment"
```

Lưu ý:

- Dùng **khoảng trắng** để thụt dòng, không dùng tab.
- `pipelines` chỉ khai báo **một lần ở root**.
- `default` là pipeline thông thường cho các branch không khớp cấu hình `branches` riêng.
- `script` là danh sách lệnh; step thường **fail khi command trả exit code khác 0**.
- Image dùng trên Linux Docker step có thể được đặt chung hoặc override cho từng step.
- Lệnh `java -version` chỉ xác nhận JDK, **chưa** build/test ứng dụng.

## 5. Pipeline Maven: biên dịch, test và đóng gói JAR

### 5.1. Cấu hình hoàn chỉnh cho dự án Maven cơ bản

Đây là **một** phương án `bitbucket-pipelines.yml`, dùng khi repository có `pom.xml` tại root và đóng gói JAR ở `target/`:

```yaml
image: maven:3.9-eclipse-temurin-21

pipelines:
  default:
    - step:
        name: Maven - verify Java 21
        caches:
          - maven
        script:
          - java -version
          - mvn -version
          - mvn -B -ntp -V clean verify
        artifacts:
          - "target/*.jar"
          - "target/surefire-reports/**"
```

**Ý nghĩa từng phần:**

- `image: maven:3.9-eclipse-temurin-21` chọn image Docker có Maven 3.9 và JDK 21 theo tag được chỉ định; xác minh tag có trên registry trước khi áp dụng.
- `mvn -version` hiển thị đúng Maven và Java mà step đang dùng, hữu ích khi điều tra version mismatch.
- `-B` bật batch mode, phù hợp CI không có terminal tương tác.
- `-ntp` giảm log tiến độ download và `-V` in thông tin phiên bản Maven.
- `clean verify` xóa output cũ rồi chạy các phase Maven tới `verify`: compile, test, package và các kiểm tra bổ sung **nếu project cấu hình plugin tương ứng**.
- `caches: - maven` sử dụng cache Maven mặc định ở `~/.m2/repository` để đỡ tải lại dependency.
- `artifacts` lưu JAR và test report đã có trong thư mục build tương ứng, hữu ích khi tải từ Pipelines hoặc chuyển sang step sau.

**Không nhầm `verify` với “mọi chất lượng đã được kiểm chứng”.** Maven chỉ chạy các test, plugin và rule mà `pom.xml` thực sự khai báo. Integration test có thể không chạy nếu chưa cấu hình Failsafe hoặc profile phù hợp.

### 5.2. Maven lifecycle liên quan tới CI

| Lệnh | Mục tiêu | Ghi chú |
| --- | --- | --- |
| `mvn -B test` | Compile và chạy unit tests thông thường | Thường tạo Surefire XML. |
| `mvn -B package` | Test và đóng gói artifact | Với packaging `jar` tạo JAR trong `target/`. |
| `mvn -B verify` | Kiểm tra qua phase verify | Có thể chạy integration tests nếu đã cấu hình plugin phù hợp. |
| `mvn -B clean verify` | Xóa output cũ rồi build/check | Phù hợp CI để tránh output cũ tạo kết quả giả. |
| `mvn -B -ntp -V clean verify` | Cùng tác vụ, log thân thiện CI | Dùng trong ví dụ chính. |

Không nên thêm `-DskipTests` hoặc `-Dmaven.test.skip=true` vào pipeline kiểm tra PR chỉ để cho job xanh. Nếu có tình huống cần build không test, phải định nghĩa **một job riêng có mục đích rõ** và giữ job test bắt buộc theo chính sách.

### 5.3. Maven Wrapper nếu dự án sử dụng

Khi repository đã có Maven Wrapper, có thể thay command `mvn` bằng `./mvnw`:

```bash
# Trên môi trường Linux:
chmod +x mvnw
./mvnw -B -ntp clean verify
```

Wrapper giúp dự án chốt phiên bản Maven, nhưng vẫn yêu cầu JDK và có thể tải bản phân phối Maven khi chưa có cache. Kiểm tra file wrapper và nguồn download, không dùng script tải runtime không tin cậy chỉ để sửa lỗi CI.

### 5.4. Maven multi-module và artifact path

Nếu cấu trúc:

```text
repo/
├── pom.xml
├── common/pom.xml
└── api-service/pom.xml
```

thì output có thể nằm ở `api-service/target/*.jar` chứ không phải root `target/*.jar`. Có thể dùng đường dẫn xác định:

```yaml
artifacts:
  - "api-service/target/*.jar"
  - "api-service/target/surefire-reports/**"
```

Hoặc dùng glob có kiểm soát cho nhiều module. Kiểm tra artifact thực tế trong build logs, không mặc định tất cả dự án Maven đều tạo một JAR có thể chạy.

## 6. Pipeline Gradle: JDK và Gradle Wrapper

### 6.1. Vì sao ưu tiên Gradle Wrapper?

`gradlew` và `gradle/wrapper/` là cơ chế chuẩn để dự án tự chốt phiên bản Gradle. Build không cần cài sẵn Gradle trong image, miễn image có **JDK**, các lệnh hệ thống cần thiết và quyền tải distribution đúng chính sách.

Dự án nên commit:

- `gradlew` và `gradlew.bat`.
- `gradle/wrapper/gradle-wrapper.properties`.
- `gradle/wrapper/gradle-wrapper.jar` từ nguồn tin cậy.

Trước khi commit, kiểm tra script wrapper và distribution URL/checksum; wrapper là mã được thực thi trong CI nên cũng phải được review.

### 6.2. Cấu hình Gradle sử dụng JDK 21

Đây là **cấu hình thay thế** Maven ở mục 5, dùng khi dự án có Gradle Wrapper:

```yaml
image: eclipse-temurin:21-jdk

pipelines:
  default:
    - step:
        name: Gradle - build Java 21
        caches:
          - gradle
        script:
          - java -version
          - chmod +x gradlew
          - ./gradlew --version
          - ./gradlew --no-daemon --console=plain clean build
        artifacts:
          - "build/libs/**"
          - "build/test-results/**"
```

Trong đó:

- `eclipse-temurin:21-jdk` cung cấp JDK 21, **không giả định đã cài Gradle**.
- `chmod +x gradlew` bảo đảm script có quyền thực thi trong container; về lâu dài nên lưu executable bit đúng trong Git.
- `./gradlew --version` ghi phiên bản Gradle và JVM, phát hiện wrapper/version mismatch.
- `--no-daemon` thường phù hợp với môi trường CI tạm thời; `--console=plain` cho log dễ đọc.
- `clean build` chạy các task mà project Java/Gradle khai báo, thường bao gồm `test` và `jar` trong plugin Java.
- `caches: - gradle` cache `~/.gradle/caches`, giúp Gradle tái sử dụng dependencies.
- `build/libs/` thường chứa JAR; `build/test-results/` thường chứa XML test khi Java test task được bật.

**Đừng cam kết mọi Gradle build đều có cùng các task/file**: Kotlin, Android, Spring Boot, multi-project hoặc build có custom plugins có output khác. Hãy dựa vào `./gradlew tasks` và logs của repository thực tế.

### 6.3. Các lệnh Gradle nên biết

```bash
./gradlew --version
./gradlew --no-daemon test
./gradlew --no-daemon clean build
./gradlew --no-daemon tasks
```

| Lệnh | Khi dùng |
| --- | --- |
| `test` | Chạy test task theo cấu hình. |
| `build` | Build theo lifecycle, thường bao gồm compile/test/package với Java plugin. |
| `clean build` | Xóa output rồi chạy build lại. |
| `tasks` | Xem task khả dụng nếu nghi lệnh `build` hoặc `test` không tồn tại. |

Nếu container báo `Permission denied` cho `./gradlew`, kiểm tra executable bit và line endings; có thể thử `bash ./gradlew` để chẩn đoán, nhưng nên sửa quyền thực thi đúng trong repository. Nếu báo `Unsupported class file major version`, xem tương thích **Gradle Wrapper, JDK đang chạy, compiler target và plugin**.

### 6.4. Gradle Wrapper cache khác Gradle dependency cache

Cache `gradle` mặc định trỏ tới `~/.gradle/caches`. Phần phân phối Gradle Wrapper thường nằm trong `~/.gradle/wrapper/dists` và **không nhất thiết được bao phủ bởi cache mặc định**. Nếu tải wrapper gây chậm, có thể cân nhắc custom cache cho distribution theo hướng dẫn Bitbucket, nhưng phải kiểm soát version/checksum, dung lượng và nguy cơ cache stale.

## 7. Cache, artifact và báo cáo test: ba loại dữ liệu khác nhau

| Loại | Được dùng khi nào? | Maven | Gradle |
| --- | --- | --- | --- |
| **Dependency cache** | Tăng tốc lần chạy sau, không bảo đảm giữ mã build | `~/.m2/repository` | `~/.gradle/caches` |
| **Build artifact** | Tải file từ CI hoặc truyền sang step sau | `target/*.jar` | `build/libs/*.jar` |
| **Test report** | Reviewer xem test fail/pass và stack trace | `target/surefire-reports/*.xml` | `build/test-results/test/*.xml` |

### 7.1. Cache chỉ tăng tốc, không thay thế kiểm thử

Atlassian cung cấp cache định nghĩa sẵn:

```yaml
# Chọn đúng loại theo công cụ:
caches:
  - maven
```

Hoặc:

```yaml
caches:
  - gradle
```

Cache có thể không tồn tại trong lần chạy đầu, hết hạn, bị làm mới hoặc không hợp với version dependency mới. Build phải **đúng ngay cả khi cache trống**. Không cache thư mục chứa credentials hoặc output cũ chỉ để build xanh; cache không phải nơi lưu release artifact.

Khi muốn tách cache theo lockfiles/build files, dùng custom cache với file-based key và kiểm tra hướng dẫn hiện hành. Không gắn ngẫu nhiên cả `maven` và `gradle` nếu project chỉ dùng một tool.

### 7.2. Artifact dùng để chuyển JAR giữa các step

Ví dụ riêng dành cho Maven sau khi đã test thành công, step sau sử dụng artifact thay vì build lại từ đầu:

```yaml
image: maven:3.9-eclipse-temurin-21

pipelines:
  branches:
    main:
      - step:
          name: Verify and package
          caches:
            - maven
          script:
            - mvn -B -ntp clean verify
          artifacts:
            - "target/*.jar"
      - step:
          name: Inspect built artifacts
          script:
            - ls -la target
            - test -n "$(find target -maxdepth 1 -name '*.jar' -print -quit)"
```

Mỗi step có môi trường riêng; file sinh ra từ step trước **không tự tồn tại** nếu chưa chuyển qua artifact theo cấu hình. Artifact paths cần nằm trong thư mục clone (đường dẫn tương đối với `BITBUCKET_CLONE_DIR`); file phải được tạo trước khi step kết thúc. Artifact có thời hạn lưu theo chính sách Bitbucket, không phải kho lưu trữ dài hạn cho production.

### 7.3. JUnit và Maven Surefire trong giao diện Pipelines

Bitbucket Pipelines có khả năng nhận diện **JUnit XML/Maven Surefire XML** ở các đường dẫn mặc định (trong phạm vi độ sâu hỗ trợ), ví dụ:

```text
target/surefire-reports/TEST-*.xml
build/test-results/test/TEST-*.xml
module-a/target/surefire-reports/TEST-*.xml
```

Khi step có test thất bại, giao diện test reporting có thể hiển thị tên test, lỗi và stack trace. Tùy tính năng/gói và phiên bản giao diện, tab **Tests** dành cho test thất bại có thể không hiện nếu tất cả test pass; nên đọc log và XML khi cần kiểm chứng chính xác. Không hiểu “không thấy tab Tests” là “test không chạy”.

Nếu report nằm ngoài đường dẫn được quét, có thể khai báo artifact có `type: test-reports` và `paths` theo tài liệu hiện hành. **Test reporting của Pipelines không tự động là Code Insights report** trong PR; muốn có Code Insights/annotations cần integration riêng.

## 8. Trigger cho branch, pull request và build trên main

### 8.1. Chọn trigger đúng mục tiêu

| Trigger | Khi chạy | Ví dụ |
| --- | --- | --- |
| `pipelines.default` | Push tới branch **không khớp** selector `branches` riêng | Build/verify mọi feature branch theo fallback. |
| `pipelines.branches` | Push tới branch/pattern cụ thể | Kiểm tra `main` hoặc `release/*`. |
| `pipelines.pull-requests` | PR được tạo/cập nhật với source branch khớp selector | Chạy test trên ngữ cảnh PR trước merge. |
| `pipelines.tags` | Git tag được tạo | Đóng gói bản phát hành theo tag. |
| `pipelines.custom` | Chạy thủ công hoặc theo lịch khi cấu hình | Chạy kiểm thử nặng khi được yêu cầu. |

PR pipeline chạy theo ngữ cảnh **source branch**, có thể thử merge code của destination vào working branch trước khi test. PR từ fork không kích hoạt PR pipeline theo cơ chế tiêu chuẩn được Atlassian mô tả. Nếu đồng thời có `default`/`branches` và `pull-requests` cùng áp dụng, **một commit có thể làm hai pipeline chạy**; phải chấp nhận chi phí hoặc thiết kế để tránh trùng không cần thiết.

### 8.2. Ví dụ chỉ chạy khi có PR

Đây là **cấu hình thay thế** cho cách `default`, nếu tổ chức chỉ muốn CI tự động cho PR nội bộ:

```yaml
image: maven:3.9-eclipse-temurin-21

pipelines:
  pull-requests:
    "**":
      - step:
          name: Maven PR verification
          caches:
            - maven
          script:
            - mvn -B -ntp clean verify
```

`"**"` là pattern khớp nhiều tên **source branch**. Nếu muốn chỉ định branch đích hoặc điều kiện nâng cao, cần dùng tính năng/trigger hỗ trợ riêng, không suy rằng khóa YAML `"**"` có nghĩa “mọi PR vào main”.

### 8.3. Ví dụ tách riêng main và branch khác

```yaml
image: maven:3.9-eclipse-temurin-21

pipelines:
  default:
    - step:
        name: Verify feature branches
        caches:
          - maven
        script:
          - mvn -B -ntp clean verify
  branches:
    main:
      - step:
          name: Verify main
          caches:
            - maven
          script:
            - mvn -B -ntp clean verify
          artifacts:
            - "target/*.jar"
```

Với `main`, branch selector riêng được dùng; với branch khác không khớp, `default` chạy. Cấu hình này **không tự deploy production**. Một nhánh bảo vệ vẫn cần branch permissions và merge checks tùy chính sách.

## 9. Kiểm tra kết quả trên Bitbucket và liên kết PR

Sau khi đẩy file YAML lên feature branch được cấp quyền:

1. Mở **Repository → Pipelines**; tìm run tương ứng với branch và commit vừa push.
2. Mở run và chọn **step**; xem `java -version`, `mvn -version` hoặc `./gradlew --version`.
3. Đọc log theo thứ tự **dependency resolution → compile → tests → package**.
4. Xem exit code/step status và các lỗi test, tìm JUnit/Surefire XML khi có.
5. Nếu có artifact, mở tab **Artifacts** và xác nhận file JAR/report thật được lưu.
6. Mở PR; đối chiếu **source commit** đang review với **Builds** và pipeline run đã thực hiện.
7. Nếu tác giả push commit mới, yêu cầu test lại trên commit/diff mới thay vì dùng kết quả xanh của commit cũ.
8. Khi có merge checks, đọc từng điều kiện: số build cần thành công, approvals, tasks, trạng thái đang chạy.

Một build **SUCCESSFUL** chỉ có nghĩa các lệnh/check **đã cấu hình** hoàn thành thành công. Nếu `mvn verify` không hề chạy integration test hoặc `gradlew build` bị cấu hình bỏ test, biểu tượng xanh không chứng minh mọi chức năng đã được kiểm thử.

### 9.1. Cách nhận biết Maven/Gradle test thực sự chạy

Maven:
- Xem `Tests run`, `Failures` và `Errors` ở Surefire/Failsafe logs.
- Xác nhận `target/surefire-reports` hoặc `target/failsafe-reports` có XML tương ứng.
- Nếu báo `No tests to run`, kiểm tra tên/đường dẫn test và cấu hình plugin.

Gradle:
- Xem output task `:test` hoặc các task test tương ứng.
- Đọc báo cáo trong `build/test-results/test/` hoặc thư mục do project cấu hình.
- Nếu task `UP-TO-DATE` hoặc `NO-SOURCE`, giải thích rõ đó là hành vi hợp lệ theo Gradle nhưng **không tương đương việc test vừa được thực thi lại**.

## 10. Dự án cần dependency private hoặc dịch vụ ngoài

### 10.1. Maven repositories private

Dự án có thể tải dependency từ một artifact registry nội bộ. Khi đó:

- Lưu `MAVEN_REPO_USER`/`MAVEN_REPO_TOKEN` làm **secured repository variables** hoặc secret qua cơ chế được quản lý.
- Sử dụng Maven `settings.xml` được tạo an toàn tại runtime hoặc file cấu hình **không có credential thật**.
- Nếu dùng file `settings.xml` trong repository, chỉ chứa cấu trúc/repository ID và tham chiếu biến môi trường, không chứa token.
- Truyền đúng `-s` khi chạy `mvn` nếu cần.
- Không in nội dung `settings.xml` sau khi điền password, không đẩy file credential vào artifact.

Ví dụ minh họa cách gọi Maven khi `settings-ci.xml` đã được chuẩn bị đúng, không chứa secret tĩnh:

```bash
mvn -B -ntp -s settings-ci.xml clean verify
```

### 10.2. Gradle repositories private

Trong Gradle có thể đọc user/token từ environment variables trong quá trình cấu hình repository, nhưng không chèn mật khẩu trực tiếp vào `build.gradle.kts` hoặc upload nguyên project logs chứa credential.

Đặc biệt, **pull request đến từ mã không đáng tin cậy** cần hạn chế quyền truy cập secured variables và runner đặc quyền. File `bitbucket-pipelines.yml` và build scripts là **mã có thể thực thi**, không phải metadata an toàn. Không để step CI tự động có quyền deploy chỉ vì test được chạy trên branch tính năng.

### 10.3. Test integration cần database hoặc service

Nếu bài test cần PostgreSQL, Redis hoặc service khác, phải cấu hình **service containers** trong Pipelines (hoặc cung cấp endpoint thử nghiệm được duyệt). Không thay production DB host vào test CI. Gắn image/version của service và data fixture phù hợp, đảm bảo không lưu dữ liệu nhạy cảm vào artifacts hoặc logs.

## 11. Lỗi thường gặp và hướng khắc phục

| Hiện tượng | Nguyên nhân khả dĩ | Hướng xử lý |
| --- | --- | --- |
| Pipeline không khởi động | Chưa bật Pipelines, YAML sai vị trí, trigger không khớp | Xem Pipelines settings, root `bitbucket-pipelines.yml` và selector/branch. |
| YAML bị từ chối | Sai thụt dòng/tab, trùng `pipelines`, đặt `script` sai cấp | Dùng YAML validator của Bitbucket; kiểm tra root/step syntax. |
| Docker image không tải được | Tag không tồn tại, registry/network bị chặn | Xác minh image tag/digest và truy cập registry. |
| `mvn: command not found` | Dùng image chỉ có JDK hoặc thiếu Maven | Chọn Maven image hoặc dùng Maven Wrapper hợp lệ. |
| `java: command not found` | Image không có JDK/runtime cần thiết | Dùng image Java/JDK tương thích, log `java -version`. |
| `invalid target release: 21` | JDK quá cũ so với compiler release | Kiểm tra `java -version`, đổi image hoặc điều chỉnh toolchain theo dự án. |
| `Unsupported class file major version` | JDK/Gradle/plugin không tương thích | Kiểm tra Gradle Wrapper, Java runtime và plugin version. |
| `./gradlew: Permission denied` | Script thiếu executable bit | `chmod +x gradlew` và commit đúng file mode. |
| `/bin/sh^M: bad interpreter` | Line endings CRLF trong shell script | Chuyển script sang LF, cấu hình Git phù hợp. |
| Wrapper JAR hoặc properties thiếu | Commit thiếu file `gradle/wrapper` hoặc Maven wrapper | Bổ sung đúng file wrapper từ nguồn tin cậy, review checksum/URL. |
| Maven `Could not resolve dependencies` | Registry không sẵn, proxy, credentials hoặc cache | Xem lỗi mạng/401, kiểm tra settings và secrets; không in token. |
| Gradle download distribution chậm | Wrapper distribution chưa cache | Kiểm tra mạng, cân nhắc custom cache đúng phạm vi. |
| Test fail trong CI nhưng pass trên máy | JDK, timezone, locale, test data hoặc race condition | So phiên bản môi trường, tái hiện bằng image tương tự, sửa test không ổn định. |
| `No tests to run` hoặc `NO-SOURCE` | Không tìm thấy test hoặc cấu hình đã bỏ test | Kiểm tra tên test, plugin và source sets. |
| Artifact JAR không xuất hiện | Không tạo JAR, sai đường dẫn, multi-module output | Xem `target`/`build/libs` và sửa glob path. |
| Có log test nhưng thiếu tab Tests | Test parser không nhận XML hoặc không có test thất bại để hiển thị | Xác minh XML path, giới hạn parser, dùng log/artifact. |
| Cache không được dùng | Lần chạy đầu, cache hết hạn, đường dẫn không khớp | Xem cache logs; build vẫn phải đúng khi cache rỗng. |
| PR có hai pipeline | `default` và `pull-requests` cùng khớp | Kiểm tra selector; quyết định có giữ cả hai hay điều chỉnh. |
| CI xanh nhưng PR không merge được | Thiếu approval/task/build check khác hoặc quyền merge | Xem PR merge checklist, branch restrictions và merge checks. |
| Build chờ/không có worker | Quota, cấu hình runner hoặc capacity | Kiểm tra Pipelines settings, runner online/labels và limits. |

## 12. Thực hành có hướng dẫn

### 12.1. Bối cảnh

Nhóm có repository Java thử nghiệm `nhom-san-pham/java-ci-lab`, branch đích bảo vệ `main`, quyền Write trên feature branch và khả năng xem Pipelines. Chọn **một** trong hai phương án Maven hoặc Gradle tùy project thật; không trộn hai file build để “thử”.

### 12.2. Phần A — Xác định JDK/build tool

1. Xem `pom.xml` hay `build.gradle(.kts)`.
2. Xác định Java release/toolchain: 17, 21 hay giá trị khác.
3. Nếu Gradle, kiểm tra `gradlew` và files wrapper; nếu Maven, kiểm tra `mvnw` khi có.
4. Tại máy phát triển, chạy **một** luồng:

```bash
# Maven project:
java -version
mvn -version
mvn -B -ntp clean verify

# Hoặc Gradle project:
java -version
./gradlew --version
./gradlew --no-daemon clean build
```

Không bắt buộc chạy cả hai trên cùng một repository; những lệnh trên chỉ có ý nghĩa khi file build và môi trường tương ứng tồn tại.

### 12.3. Phần B — Tạo pipeline

1. Tạo feature branch `feature/java-ci` từ nhánh được nhóm cho phép.
2. Thêm `bitbucket-pipelines.yml` chọn Maven **mục 5** hoặc Gradle **mục 6**.
3. Chọn image có JDK phù hợp và kiểm tra lệnh `java -version`.
4. Dùng cache đúng build tool, bật chạy test và artifact path theo thư mục thực tế.
5. Dùng validator kiểm tra YAML, commit và push lên repository thử nghiệm.
6. Mở Pipelines, ghi lại run URL, commit hash, step status và thời gian.
7. Nếu CI thất bại, đọc log và sửa nguyên nhân; không thêm `|| true` hoặc skip tests chỉ để build “xanh”.
8. Tạo PR vào `main`, đính kèm bằng chứng kết quả test từ commit đang được review.

### 12.4. Phần C — Kiểm tra cache, artifact và lỗi có chủ đích

Trên môi trường thử nghiệm được phép:

- Chạy hai build liên tiếp không đổi dependency, so sánh cache restoration và download logs; không giả định lần thứ hai luôn nhanh hơn.
- Xác nhận JAR và XML test ở đúng đường dẫn; nếu dùng multi-module, điều chỉnh artifact glob.
- Thêm **một test thất bại có chủ đích** trên feature branch rồi push; xác nhận step chuyển FAILED và log/test report có lỗi.
- Sửa test, push commit mới và xác nhận build mới SUCCESSFUL.
- Không tắt test, không sửa kết quả log và không tự deploy ứng dụng.

### 12.5. Mẫu biên bản kết quả

| Trường | Giá trị cần ghi |
| --- | --- |
| Repository / PR | Workspace, repository, PR ID |
| Source / destination | Branch nguồn và nhánh đích |
| Build tool | Maven hoặc Gradle; version |
| JDK | Java release và image/tag hoặc digest |
| Commit đã kiểm tra | Full commit hash |
| Pipeline config | Trigger, cache, step script |
| Test | Số test chạy, pass/fail, report XML |
| Artifact | Tên/path JAR/report đã xác nhận |
| Kết quả | SUCCESSFUL hoặc FAILED kèm nguyên nhân |
| Bảo mật | Không lộ token, secret hoặc credential |
| Đánh giá | Đã đủ dữ liệu review/merge checks chưa? |

### 12.6. Tiêu chí hoàn thành

Bài thực hành đạt khi người học chứng minh:
- YAML được Pipelines chấp nhận và chạy **đúng Java version**.
- Maven `verify` hoặc Gradle `build` thực sự chạy test theo project.
- CI báo lỗi khi test fail và thành công sau khi sửa.
- Cache không làm sai kết quả; artifact/report xuất hiện đúng nơi.
- Reviewer có thể đối chiếu kết quả với **đúng commit** trong PR.

## 13. Câu hỏi tự kiểm tra

1. File nào kích hoạt cấu hình Bitbucket Pipelines và phải đặt ở đâu?
2. Vì sao phải kiểm tra `java -version` và `mvn/gradlew --version` trong build?
3. Maven `test`, `package` và `verify` khác nhau thế nào?
4. Vì sao Gradle Wrapper thường đáng tin hơn cài Gradle mới nhất mỗi lần chạy?
5. Nếu chạy `./gradlew build` nhưng project không khai báo test, pipeline xanh có ý nghĩa gì?
6. Cache `maven` và `gradle` lưu tại đâu, khác artifacts như thế nào?
7. Nếu JAR thực tế nằm trong `service/target/`, vì sao artifact `target/*.jar` trống?
8. Tại sao `default` cộng `pull-requests` có thể làm chạy hai pipeline?
9. PR pipeline từ fork được Bitbucket Cloud xử lý thế nào theo cơ chế tiêu chuẩn?
10. Không thấy tab Tests có đủ để kết luận test không chạy không?
11. Vì sao secured variables không nên được in ra log hoặc đưa vào PR YAML?
12. Pipeline thành công có tự thay thế approvals, branch permissions và merge checks không?
13. Nếu commit mới đã được push sau lần build xanh, reviewer phải làm gì?
14. Java 21 không tương thích với bản Gradle Wrapper cũ sẽ biểu hiện như thế nào?

## 14. Checklist hoàn thành

- [ ] Tôi xác định được dự án dùng Maven hay Gradle từ file build.
- [ ] Tôi biết chọn image Linux Docker có JDK phù hợp và kiểm tra version trong log.
- [ ] Tôi đặt `bitbucket-pipelines.yml` ở root và hiểu cấu trúc image/pipelines/step/script.
- [ ] Tôi có thể viết pipeline Maven dùng `mvn -B -ntp clean verify`.
- [ ] Tôi có thể viết pipeline Gradle dùng Wrapper và `./gradlew --no-daemon clean build`.
- [ ] Tôi biết lựa chọn `default`, `branches` và `pull-requests`; tránh chạy trùng không cần thiết.
- [ ] Tôi phân biệt cache dependency, JAR artifact và XML test report.
- [ ] Tôi xác minh test thực sự chạy và biết tìm stack trace trên log.
- [ ] Tôi xử lý được lỗi Java version, Gradle Wrapper, dependency, registry, artifact path.
- [ ] Tôi không đưa secrets vào YAML, Git hoặc logs và không dùng quyền Admin quá mức.
- [ ] Tôi đối chiếu pipeline build với commit và merge checklist của PR.
- [ ] Tôi đã thực hành tình huống test fail rồi sửa để build pass trên repository được phép.

**Kết luận:** Một pipeline Java đáng tin cậy trong Bitbucket Cloud không chỉ là lệnh build chạy được. Nó cần **JDK và build tool tương thích**, **cấu hình kích hoạt đúng**, **test có bằng chứng**, **cache/artifact rõ ràng** và **quyền CI an toàn**. Kết hợp với PR review, branch permissions và merge checks, Pipelines giúp nhóm phát hiện lỗi sớm trước khi hợp nhất và phát hành.

## Tài liệu tham khảo chính thức

- [Java with Bitbucket Pipelines — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/java-with-bitbucket-pipelines/)
- [Get started with Bitbucket Pipelines — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/get-started-with-bitbucket-pipelines/)
- [Configure your first pipeline — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/configure-your-first-pipeline/)
- [Pipeline start conditions — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/pipeline-start-conditions/)
- [Caches — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/cache-dependencies/)
- [Pipeline artifacts — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/use-bitbucket-artifacts-in-step/)
- [Test reporting in Pipelines — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/test-reporting-in-pipelines/)
- [Variables and secrets — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/)
- [Docker image options — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/docker-image-options/)
- [Gradle: Compatibility Matrix](https://docs.gradle.org/current/userguide/compatibility.html)
- [Apache Maven: Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html)
- [Gradle Wrapper — Gradle documentation](https://docs.gradle.org/current/userguide/gradle_wrapper.html)
