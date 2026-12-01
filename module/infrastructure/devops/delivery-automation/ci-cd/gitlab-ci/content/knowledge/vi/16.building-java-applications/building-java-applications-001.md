# Chọn JDK và image CI phù hợp với dự án

Bài học này thuộc module `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI`. Module hướng dẫn thực hành thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Người học cũng thực hành quản lý artifact, cache, secrets, merge request và môi trường phát hành để tự động hóa quy trình giao phần mềm an toàn.

Một pipeline Java ổn định bắt đầu từ việc chọn đúng JDK và môi trường CI. Nếu image dùng JDK không tương thích với dự án, Maven/Gradle hoặc plugin có thể không chạy; nếu chỉ có JRE, job có thể thiếu compiler và công cụ phát triển; nếu image dùng hệ điều hành hoặc kiến trúc khác với môi trường đích, build có thể thất bại hoặc tạo ra gói không chạy được khi triển khai.

Việc chọn image không chỉ dựa vào số phiên bản Java. Cần đối chiếu phiên bản Java mà mã nguồn yêu cầu, phiên bản JDK dùng để chạy build tool, phiên bản bytecode/API mục tiêu, phiên bản Maven/Gradle, thư viện native, hệ điều hành, kiến trúc CPU và yêu cầu bảo mật của runner.

Sau bài học, người học có thể xác định phiên bản JDK phù hợp từ cấu hình dự án, phân biệt JDK với JRE, chọn image cho Maven hoặc Gradle, cấu hình GitLab job theo executor, và làm cho môi trường build có thể lặp lại giữa máy phát triển và CI.

## 1. Bắt đầu từ yêu cầu Java của dự án

Trước khi chọn image, hãy xác định dự án đang yêu cầu Java phiên bản nào và yêu cầu đó áp dụng cho phần nào của quy trình. Một dự án có thể dùng JDK mới để chạy Maven/Gradle nhưng vẫn biên dịch mã nguồn về phiên bản Java thấp hơn để tương thích với môi trường runtime cũ.

Những nơi thường chứa thông tin phiên bản:

| Nơi khai báo | Cần kiểm tra | Ý nghĩa |
| --- | --- | --- |
| `pom.xml` | `maven.compiler.release`, `maven.compiler.source`, `maven.compiler.target` hoặc cấu hình `maven-compiler-plugin` | Phiên bản ngôn ngữ, API và bytecode mục tiêu của Maven build |
| `build.gradle` / `build.gradle.kts` | Java toolchain, `sourceCompatibility`, `targetCompatibility` | JDK được dùng để compile/test và mức tương thích đầu ra |
| `gradle/wrapper/gradle-wrapper.properties` | `distributionUrl` | Phiên bản Gradle Wrapper mà pipeline tải và sử dụng |
| `mvnw`, `.mvn/wrapper/` | Maven Wrapper configuration | Phiên bản Maven mà dự án chuẩn hóa |
| `.java-version`, `.tool-versions` hoặc file cấu hình tương đương | Phiên bản JDK mà nhóm thống nhất | Gợi ý môi trường phát triển và CI |
| Dockerfile hoặc manifest triển khai | Base image runtime | Phiên bản Java mà ứng dụng thực sự cần khi chạy |

Không phải dự án nào cũng có tất cả các file trên. Hãy coi cấu hình build đang được project sử dụng là nguồn quyết định, rồi đối chiếu với runtime target và tài liệu tương thích của build tool/plugin.

### Phân biệt ba phiên bản Java

Khi đọc cấu hình, hãy tách ba khái niệm:

1. **JDK chạy build:** JDK cài trong CI image và dùng để chạy compiler, Maven/Gradle, plugin và test.
2. **Phiên bản compile target:** phiên bản Java mà compiler tạo bytecode và giới hạn API được phép sử dụng.
3. **JDK/JRE runtime:** phiên bản Java trên máy hoặc image chạy ứng dụng sau khi triển khai.

Ví dụ, dự án có thể chạy build bằng JDK 21 nhưng biên dịch với `--release 17`, sau đó triển khai trên runtime Java 17. Đây là cấu hình hợp lệ nếu Maven/Gradle và plugin hỗ trợ JDK 21, mã nguồn không dùng API mới hơn Java 17, và các dependency tương thích với runtime mục tiêu.

Nếu chỉ đặt `source` và `target`, compiler có thể vẫn cho phép truy cập API mới hơn trong JDK đang dùng. Với Maven, `maven.compiler.release` thường là lựa chọn rõ ràng hơn vì kết hợp kiểm soát cú pháp, bytecode và API theo phiên bản đích.

## 2. JDK và JRE khác nhau thế nào?

**JDK (Java Development Kit)** chứa runtime cùng các công cụ phát triển như `javac`, `javadoc`, `jlink` và những công cụ cần thiết để biên dịch, đóng gói hoặc phân tích ứng dụng. **JRE (Java Runtime Environment)** tập trung vào việc chạy ứng dụng Java; các image runtime tối giản có thể không chứa compiler và công cụ build.

| Nhu cầu trong CI | Môi trường phù hợp | Lý do |
| --- | --- | --- |
| Compile mã nguồn Java | JDK | Cần `javac` và thư viện phát triển |
| Chạy Maven/Gradle build và test | JDK tương thích với build tool | Plugin có thể cần compiler, toolchain và công cụ JDK |
| Chạy ứng dụng đã được đóng gói | JRE hoặc runtime image có Java runtime | Không cần compiler trong môi trường chạy ứng dụng |
| Tạo runtime tối giản bằng `jlink` | JDK ở bước build, runtime image ở bước chạy | `jlink` là công cụ của JDK; image cuối có thể chỉ chứa module runtime cần thiết |

Đối với job build/test thông thường, hãy bắt đầu bằng JDK image. Dùng JRE image cho job compile thường gây lỗi thiếu `javac` hoặc công cụ phát triển. Với job chỉ kiểm tra hoặc chạy binary đã build, runtime image có thể nhẹ hơn nếu đủ công cụ cần thiết.

## 3. Chọn phiên bản JDK phù hợp

Chọn phiên bản dựa trên mức tương thích của cả chuỗi công cụ, không chỉ dựa vào việc mã nguồn biên dịch được trên máy cá nhân.

### Kiểm tra tương thích

Trước khi nâng JDK, kiểm tra:

- Mã nguồn và thư viện có hỗ trợ phiên bản Java dự kiến không.
- Phiên bản Maven/Gradle Wrapper có chạy được trên JDK đó không.
- Các plugin compiler, test, coverage, packaging và static analysis có tương thích không.
- Framework hoặc annotation processor có hỗ trợ JDK đó không.
- Runtime production có phiên bản Java đủ mới để chạy bytecode và API mà build tạo ra không.
- Các thư viện native hoặc JNI có binary phù hợp với hệ điều hành và kiến trúc của image không.

Một số phiên bản Java được dùng rộng rãi trong các dự án doanh nghiệp là 8, 11, 17, 21 và các LTS mới hơn. Dự án legacy có thể cần JDK cũ; dự án mới nên chọn phiên bản còn được tổ chức hỗ trợ và tương thích với framework/build tool. Không tự nâng JDK trong pipeline chỉ bằng cách đổi image nếu chưa kiểm tra các plugin và runtime liên quan.

### Kiểm tra JDK trong job

Ngay đầu pipeline, in thông tin phiên bản không nhạy cảm:

```yaml
inspect-java:
  image: eclipse-temurin:21-jdk
  script:
    - java -version
    - javac -version
    - echo "JAVA_HOME=$JAVA_HOME"
```

`java -version` cho biết runtime được gọi; `javac -version` xác nhận compiler có mặt. `JAVA_HOME` nên trỏ đến JDK phù hợp với image. Nếu `java` và `javac` đến từ hai cài đặt khác nhau trong `PATH`, build có thể dùng phiên bản không nhất quán.

## 4. Chọn image theo Maven hoặc Gradle

GitLab CI/CD dùng keyword `image` để chọn container image cho job khi executor hỗ trợ container. Có hai cách tổ chức phổ biến:

- Dùng image đã cài sẵn Maven/Gradle và JDK phù hợp.
- Dùng image JDK tổng quát, sau đó chạy Maven Wrapper hoặc Gradle Wrapper được commit trong repository.

### Maven image có sẵn Maven

Image Maven thường thuận tiện khi muốn dùng phiên bản Maven và JDK được xác định ngay trong tag:

```yaml
maven-verify:
  image: maven:3.9-eclipse-temurin-21
  stage: test
  script:
    - java -version
    - mvn -version
    - mvn -B -ntp clean verify
```

Tag trong ví dụ minh họa một image Maven 3.9 chạy trên JDK 21. Hãy chọn tag cụ thể còn được nhà cung cấp hỗ trợ và tương thích với dự án; không dựa vào `latest` vì nội dung tag có thể thay đổi theo thời gian.

### JDK image và Maven Wrapper

Nếu repository đã commit Maven Wrapper, dùng JDK image và để wrapper chọn phiên bản Maven:

```yaml
maven-verify:
  image: eclipse-temurin:21-jdk
  stage: test
  script:
    - java -version
    - ./mvnw --version
    - ./mvnw -B -ntp clean verify
```

Maven Wrapper giúp nhóm thống nhất phiên bản Maven giữa máy phát triển và CI. Repository cần có `mvnw`, `.mvn/wrapper/` và cấu hình wrapper hợp lệ; trên Linux, file `mvnw` cần có quyền thực thi. Wrapper có thể tải Maven distribution khi chạy lần đầu, vì vậy runner cần truy cập nguồn tải hoặc có cơ chế mirror/cache được quản lý.

### Gradle image hoặc Gradle Wrapper

Nếu dùng image Gradle đã cài sẵn:

```yaml
gradle-test:
  image: gradle:8-jdk21
  stage: test
  script:
    - java -version
    - gradle --version
    - gradle clean test
```

Nếu repository có Gradle Wrapper, JDK image là đủ:

```yaml
gradle-test:
  image: eclipse-temurin:21-jdk
  stage: test
  script:
    - java -version
    - ./gradlew --version
    - ./gradlew --no-daemon clean test
```

Gradle Wrapper lấy phiên bản Gradle từ `gradle-wrapper.properties`. Đây thường là cách phù hợp để đảm bảo mọi môi trường dùng cùng phiên bản build tool. Kiểm tra Gradle version có hỗ trợ JDK chạy build hay không; một số phiên bản Gradle cũ không thể chạy trên JDK mới dù dự án có thể biên dịch mã nguồn với target cũ.

Các tag Maven/Gradle ở trên là ví dụ về cấu trúc lựa chọn image. Trước khi dùng, xác minh tag cụ thể trên registry của nhà cung cấp, lịch hỗ trợ và architecture được publish.

## 5. Dùng Java toolchain để tách JDK chạy build và JDK compile

Một build có thể chạy trên JDK mới nhưng yêu cầu compile bằng JDK khác. Java toolchain của Maven/Gradle giúp khai báo JDK compiler/test một cách tường minh thay vì phụ thuộc hoàn toàn vào `JAVA_HOME`.

### Maven compiler release

Ví dụ `pom.xml`:

```xml
<properties>
  <maven.compiler.release>17</maven.compiler.release>
  <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
</properties>
```

Build có thể chạy bằng JDK 21, nhưng compiler tạo bytecode và giới hạn API theo Java 17 nếu Maven Compiler Plugin tương thích và được cấu hình phù hợp. Đặt `release` rõ ràng giúp tránh việc vô tình dùng API chỉ có ở JDK mới hơn.

Nếu dự án cần một JDK compiler riêng, Maven Toolchains Plugin có thể chọn toolchain được khai báo trên runner. Khi đó, image phải cài JDK cần thiết và cung cấp toolchain configuration đúng; chỉ khai báo phiên bản trong `pom.xml` không tự tạo ra JDK còn thiếu.

### Gradle Java toolchain

Ví dụ `build.gradle`:

```groovy
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}
```

Gradle dùng toolchain Java 17 cho các task phù hợp, trong khi Gradle daemon có thể chạy bằng JDK khác nếu phiên bản Gradle hỗ trợ. JDK toolchain cần có sẵn hoặc được Gradle provision theo cấu hình và chính sách mạng của tổ chức. Không giả định image JDK 21 tự động chứa JDK 17.

### Ma trận chọn JDK

| Build JDK | Compile target | Runtime production | Đánh giá |
| --- | --- | --- | --- |
| 17 | 17 | 17 | Cấu hình thẳng, dễ đồng nhất |
| 21 | 17 | 17 | Có thể phù hợp nếu build tool/plugin hỗ trợ JDK 21 và compiler dùng `release 17` |
| 17 | 21 | 21 | Không thể compile target 21 bằng JDK 17 thông thường; cần nâng build JDK |
| 21 | 21 | 17 | Không tương thích nếu ứng dụng yêu cầu API/bytecode Java 21 nhưng runtime chỉ có Java 17 |

Hãy bảo đảm runtime có thể chạy bytecode và API mà ứng dụng sử dụng. Việc đặt compile target thấp hơn không tự bảo đảm mọi dependency bên thứ ba cũng tương thích; cần kiểm tra dependency và test trên runtime mục tiêu.

## 6. Chọn biến thể image theo hệ điều hành và kiến trúc

Hai image cùng phiên bản JDK vẫn có thể khác nhau về hệ điều hành nền, thư viện C, package manager, certificate store, shell và kiến trúc CPU. Các khác biệt này ảnh hưởng đến plugin, native library và lệnh trong script CI.

| Biến thể | Đặc điểm | Khi phù hợp |
| --- | --- | --- |
| Debian/Ubuntu-based | Thường dùng glibc, có hệ package phổ biến và tương thích tốt với nhiều công cụ | Build Java tổng quát, plugin native hoặc công cụ hệ thống đa dạng |
| Alpine-based | Image gọn, thường dùng musl libc và BusyBox | Dự án đã xác minh dependency/native tool tương thích với Alpine |
| Slim/minimal | Ít package hệ thống hơn, giảm bề mặt image | Job cần môi trường gọn và đã biết rõ công cụ cần cài |
| Windows-based | Công cụ và filesystem theo Windows | Dự án cần Windows API, công cụ Windows hoặc build đặc thù |

### Alpine và musl

Alpine có thể giảm kích thước image, nhưng dùng musl thay vì glibc. Một số thư viện native, agent giám sát, công cụ kiểm thử hoặc binary được build cho glibc có thể không chạy trực tiếp. Nếu dự án dùng JNI, JavaFX native components hoặc dependency có native classifier, hãy kiểm tra kỹ trước khi chọn Alpine.

Không chọn image chỉ vì dung lượng nhỏ. Tổng thời gian pipeline còn phụ thuộc tải image, cài package, cache, độ tương thích và số lần phải debug lỗi môi trường.

### Kiến trúc CPU

Runner có thể chạy trên `amd64`/`x86_64` hoặc `arm64`/`aarch64`. Image cần hỗ trợ kiến trúc của runner. Với ứng dụng thuần Java, bytecode thường portable giữa kiến trúc nếu runtime và dependency tương thích; nhưng native library, JNI, browser driver và công cụ đóng gói có thể phụ thuộc CPU architecture.

Nếu pipeline chạy trên nhiều loại runner, kiểm tra architecture trong job:

```yaml
inspect-platform:
  image: eclipse-temurin:21-jdk
  script:
    - uname -m
    - cat /etc/os-release
    - java -XshowSettings:properties -version 2>&1 | grep -E 'os.arch|java.version|java.vendor'
```

Với runner Windows hoặc image tối giản không có `uname`, `cat` hoặc `grep`, dùng lệnh tương ứng hoặc một image chẩn đoán phù hợp. Tránh phụ thuộc vào công cụ chỉ có trên một biến thể image nếu job cần chạy trên nhiều hệ điều hành.

## 7. Image build và image runtime có thể khác nhau

Build image cần JDK, Maven/Gradle, compiler và công cụ kiểm thử. Runtime image thường chỉ cần Java runtime cùng file ứng dụng. Dùng cùng một image lớn cho cả build và production có thể làm tăng kích thước, số package và bề mặt tấn công của môi trường chạy.

Ví dụ multi-stage Dockerfile:

```dockerfile
FROM maven:3.9-eclipse-temurin-21 AS build
WORKDIR /workspace
COPY pom.xml .
COPY src ./src
RUN mvn -B -ntp clean package -DskipTests

FROM eclipse-temurin:21-jre
WORKDIR /app
COPY --from=build /workspace/target/app.jar ./app.jar
USER 10001:10001
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

Stage `build` dùng JDK và Maven để tạo JAR; stage runtime dùng image JRE để chạy ứng dụng. Ví dụ giả định artifact được tạo tại `target/app.jar` và runtime Java 21 tương thích với bytecode. Trong pipeline thật, không bỏ test chỉ để rút ngắn build; có thể chạy test ở job CI riêng rồi đóng gói theo chính sách phát hành.

Nếu ứng dụng dùng native library hoặc cần certificate/locale/timezone đặc biệt, runtime image phải chứa những thành phần đó. Kiểm tra ứng dụng thực tế trên runtime image cuối, không chỉ trên build image.

## 8. Cấu hình image trong GitLab CI theo executor

Keyword `image` có ý nghĩa khác nhau tùy executor:

- **Docker executor:** Runner tạo container từ image được khai báo trong job hoặc `default:image`.
- **Kubernetes executor:** image được dùng cho container build trong pod theo cấu hình Runner; service/helper container có cấu hình riêng.
- **Shell executor:** lệnh chạy trực tiếp trên máy host. Keyword `image` không tạo container và không thay đổi JDK đã cài trên host.
- **SSH executor:** job chạy trên máy từ xa qua SSH; cần cài JDK/build tool trên máy đích theo cấu hình Runner.

Ví dụ khai báo image chung và ghi đè cho một job:

```yaml
default:
  image: eclipse-temurin:21-jdk

stages:
  - test
  - package

unit-test:
  stage: test
  script:
    - java -version
    - ./mvnw -B -ntp test

package-app:
  stage: package
  image: maven:3.9-eclipse-temurin-21
  script:
    - mvn -B -ntp package -DskipTests
  artifacts:
    paths:
      - target/*.jar
```

Job `unit-test` dùng JDK image và Maven Wrapper; `package-app` ghi đè image bằng image có Maven cài sẵn. Hai job có thể dùng cùng JDK nhưng cần thống nhất Maven version, cấu hình và dependency để đầu ra nhất quán. Nếu build tool version không được kiểm soát, hãy dùng Wrapper trong cả hai job hoặc cùng một Maven image cố định.

Với Shell executor, cần cài đúng JDK trên host và xác minh `JAVA_HOME`, `PATH`, `java -version`, `javac -version`. Không kỳ vọng thay `image:` trong YAML sẽ đổi môi trường Shell runner.

## 9. Pin image và làm cho môi trường build có thể lặp lại

Tag như `21-jdk` hoặc `latest` có thể được cập nhật theo thời gian. Nếu tag thay đổi nội dung, hai pipeline chạy cùng commit ở hai thời điểm có thể dùng image khác nhau. Để tăng khả năng tái lập:

1. Chọn phiên bản JDK cụ thể thay vì `latest`.
2. Chọn tag image có hệ điều hành và kiến trúc xác định.
3. Khi yêu cầu tính bất biến cao, pin image bằng digest `sha256` đã được xác minh.
4. Dùng Maven Wrapper hoặc Gradle Wrapper để cố định build tool.
5. Khai báo Java toolchain/compile release trong build config.
6. Khóa dependency bằng Maven/Gradle lock hoặc cơ chế dependency verification phù hợp.
7. Dùng image từ registry đáng tin cậy; cập nhật có kiểm soát và quét lỗ hổng theo chính sách.
8. Ghi lại JDK, build tool, commit SHA và image digest trong build metadata.

Ví dụ tham chiếu image bằng digest:

```yaml
build-java:
  image: eclipse-temurin:21-jdk@sha256:<verified-image-digest>
  script:
    - java -version
    - ./mvnw -B -ntp clean verify
```

`<verified-image-digest>` là chỗ giữ chỗ; phải thay bằng digest thực được lấy và xác minh từ registry mà tổ chức tin cậy. Không sao chép một digest không rõ nguồn chỉ để làm cấu hình trông cố định. Khi cập nhật image, review thay đổi như một phần của thay đổi toolchain.

### Certificate, timezone và locale

Một số lỗi CI không liên quan phiên bản Java mà do image thiếu CA certificates, timezone data hoặc locale. Nếu Maven/Gradle tải dependency qua HTTPS, trust store trong image phải tin cậy CA của endpoint. Nếu test phụ thuộc múi giờ hoặc encoding, hãy đặt timezone/locale rõ ràng và bảo đảm image có dữ liệu tương ứng.

Không tắt kiểm tra TLS hoặc import certificate không xác minh chỉ để tải dependency thành công. Với CA nội bộ, lấy certificate từ nguồn tin cậy và quản lý theo quy trình bảo mật của tổ chức.

## 10. Ví dụ pipeline Java có kiểm tra phiên bản và artifact

Ví dụ dưới đây dùng JDK 21 image, Maven Wrapper, cache local repository và lưu JAR/test report:

```yaml
image: eclipse-temurin:21-jdk

stages:
  - verify
  - package

variables:
  MAVEN_OPTS: "-Dmaven.repo.local=$CI_PROJECT_DIR/.m2/repository"

cache:
  key:
    files:
      - pom.xml
  paths:
    - .m2/repository/
  policy: pull-push

verify-java:
  stage: verify
  script:
    - java -version
    - javac -version
    - ./mvnw --version
    - ./mvnw -B -ntp clean verify
  artifacts:
    when: always
    reports:
      junit: target/surefire-reports/TEST-*.xml
    paths:
      - target/*.jar
    expire_in: 1 week

package-java:
  stage: package
  needs:
    - job: verify-java
      artifacts: true
  script:
    - test -n "$(find target -maxdepth 1 -name '*.jar' -print -quit)"
    - sha256sum target/*.jar
```

Ví dụ minh họa một luồng Maven; cần điều chỉnh theo cấu trúc module và tên JAR thực tế. Với dự án multi-module, artifact có thể nằm trong thư mục con như `module-a/target/`. `pom.xml` không nhất thiết bao quát mọi thay đổi dependency ở module con; cache key có thể cần tính cả các POM liên quan hoặc dùng key khác phù hợp. Nếu JUnit report không được tạo khi build thất bại sớm, GitLab có thể ghi nhận không tìm thấy file report; kiểm tra log và đường dẫn thực tế.

Nếu dùng Gradle, có thể thay lệnh Wrapper và đường dẫn report:

```yaml
verify-gradle:
  image: eclipse-temurin:21-jdk
  stage: verify
  script:
    - java -version
    - ./gradlew --version
    - ./gradlew --no-daemon clean test build
  artifacts:
    when: always
    reports:
      junit: build/test-results/test/**/TEST-*.xml
    paths:
      - build/libs/*.jar
    expire_in: 1 week
```

Đường dẫn report và JAR phụ thuộc cấu hình Gradle của dự án. Kiểm tra các task có tạo report trước khi khai báo artifact.

## 11. Chẩn đoán khi JDK hoặc image không phù hợp

| Dấu hiệu | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| `java: command not found` | Image không có Java, `PATH` sai hoặc Shell runner chưa cài JDK | Kiểm tra executor, `PATH`, `JAVA_HOME` và `java -version` |
| `javac: command not found` | Đang dùng JRE/runtime image thay vì JDK | Chuyển sang JDK image cho job compile |
| Maven/Gradle không chạy trên JDK hiện tại | Build tool hoặc plugin quá cũ so với JDK | Kiểm tra Wrapper version và compatibility matrix của tool/plugin |
| `Unsupported class file major version` | Runtime hoặc công cụ phân tích không hiểu bytecode được tạo bởi JDK mới | Đối chiếu JDK build, compile target và runtime/tool đọc bytecode |
| Ứng dụng chạy ở CI nhưng lỗi production | Runtime production cũ hơn target hoặc thiếu native dependency/config | Kiểm tra runtime image, Java API target, OS/architecture và native library |
| Lỗi native library trên Alpine | Binary cần glibc nhưng image dùng musl hoặc thiếu package | Thử image glibc-based hoặc build dependency tương thích Alpine |
| Wrapper tải distribution thất bại | Runner không truy cập được URL, proxy/certificate hoặc mirror sai | Kiểm tra network, CA trust và wrapper distribution URL |
| Pipeline chạy khác nhau giữa runner | Image tag mutable, architecture/OS hoặc JDK host khác nhau | Pin tag/digest và in metadata môi trường trong job |
| `JAVA_HOME` không khớp `java` | Nhiều JDK trong image/host hoặc `PATH` ưu tiên cài đặt khác | In `which java`, `java -version`, `javac -version` và `JAVA_HOME` |

Quy trình kiểm tra ngắn:

1. Xác định executor của runner và image có thực sự được áp dụng hay không.
2. In `java -version`, `javac -version`, Maven/Gradle version và `JAVA_HOME`.
3. Đọc cấu hình compiler/toolchain và runtime target của dự án.
4. Kiểm tra OS, architecture, libc, CA certificates và native dependencies.
5. Xác minh image tag/digest, Wrapper distribution và dependency lock.
6. Chạy lại job trên image đã cố định và so sánh log/build metadata.

## 12. Ghi nhớ khi chọn JDK và image

- Chọn JDK theo yêu cầu mã nguồn, build tool, plugin và runtime target; không chỉ theo phiên bản Java mới nhất.
- Dùng JDK cho compile/test; dùng JRE hoặc runtime image tối giản cho môi trường chạy nếu ứng dụng tương thích.
- Tách JDK chạy build khỏi compile target bằng `maven.compiler.release` hoặc Java toolchain khi cần.
- Dùng Maven/Gradle Wrapper để cố định phiên bản build tool trong repository.
- Chọn image phù hợp executor; `image:` không tạo container cho Shell executor.
- Kiểm tra hệ điều hành, glibc/musl, kiến trúc CPU, certificate, timezone và native libraries.
- Tránh `latest`; pin phiên bản cụ thể hoặc digest đã xác minh.
- Ghi metadata JDK, build tool, commit và image để có thể truy vết lần build.

Image CI phù hợp là image đáp ứng đúng toolchain và có thể tái lập, không nhất thiết là image lớn nhất hoặc mới nhất. Khi JDK, build tool, compile target và runtime được chọn nhất quán, pipeline Java sẽ ít lỗi môi trường hơn và tạo ra artifact có thể kiểm thử, truy vết và triển khai đáng tin cậy.
