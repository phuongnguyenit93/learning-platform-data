# Dựng, kiểm thử và đóng gói theo vòng đời của công cụ

Bài học thuộc chương **Dựng ứng dụng Java** của mô-đun `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI`. Mô-đun hướng dẫn thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Người học cũng thực hành quản lý artifact, cache, secrets, merge request và môi trường phát hành để tự động hóa quy trình giao phần mềm an toàn.

Một ứng dụng Java thường trải qua các bước lấy dependency, biên dịch mã nguồn, biên dịch test, chạy kiểm thử, đóng gói JAR/WAR và kiểm tra đầu ra trước khi phát hành. Maven và Gradle đều tự động hóa các bước này, nhưng cách tổ chức công việc khác nhau: Maven dùng các lifecycle với phase theo thứ tự, còn Gradle xây dựng task graph từ các task và quan hệ phụ thuộc. Khi đưa quy trình vào GitLab CI/CD, cần gọi đúng lệnh của công cụ, hiểu lệnh đó kéo theo những bước nào và lưu đúng đầu ra sau khi build.

## 1. Một vòng đời build Java gồm những gì?

Dù dùng Maven hay Gradle, một quy trình build Java thường có các công việc sau:

1. **Chuẩn bị:** xác định phiên bản JDK, công cụ build, cấu hình project và dependency.
2. **Kiểm tra đầu vào:** kiểm tra cấu trúc project, cấu hình và các điều kiện cần trước khi biên dịch.
3. **Biên dịch:** biên dịch mã nguồn chính và mã nguồn kiểm thử.
4. **Kiểm thử:** chạy unit test và các kiểm tra tích hợp đã được cấu hình.
5. **Đóng gói:** tạo JAR, WAR hoặc loại archive phù hợp với ứng dụng.
6. **Xác minh:** chạy các bước kiểm tra bổ sung, kiểm tra nội dung gói và báo cáo.
7. **Lưu hoặc phát hành:** lưu gói build làm artifact của pipeline hoặc đưa gói lên kho lưu trữ package.

Không phải mọi lệnh build đều chạy toàn bộ các bước trên. Ví dụ, một lệnh chỉ biên dịch có thể không chạy test; lệnh đóng gói có thể chưa chạy các kiểm tra được gắn sau phase package. Cần biết lệnh đang gọi và cấu hình plugin/task của project để xác định chính xác công việc nào sẽ thực thi.

## 2. Maven: lifecycle và phase

Maven tổ chức quá trình build theo các lifecycle. Lifecycle là chuỗi phase được thực hiện theo thứ tự. Khi gọi một phase, Maven chạy phase đó cùng tất cả phase đứng trước nó trong cùng lifecycle.

Ba lifecycle chuẩn thường gặp:

| Lifecycle | Mục đích | Một số phase |
| --- | --- | --- |
| `clean` | Xóa đầu ra từ lần build trước | `pre-clean`, `clean`, `post-clean` |
| `default` | Xác minh, biên dịch, kiểm thử, đóng gói và cài đặt/phát hành artifact | `validate`, `compile`, `test`, `package`, `verify`, `install`, `deploy` |
| `site` | Tạo và triển khai site tài liệu dự án | `pre-site`, `site`, `post-site`, `site-deploy` |

Trong lifecycle `default`, một số phase quan trọng là:

| Phase | Công việc thường gắn với phase |
| --- | --- |
| `validate` | Kiểm tra project có hợp lệ và đủ thông tin cần thiết không |
| `compile` | Biên dịch mã nguồn chính |
| `test-compile` | Biên dịch mã nguồn kiểm thử |
| `test` | Chạy unit test bằng plugin kiểm thử đã cấu hình, thường là Maven Surefire Plugin |
| `package` | Đóng gói đầu ra như JAR hoặc WAR theo packaging của project |
| `verify` | Chạy các kiểm tra bổ sung để xác minh gói đạt yêu cầu; integration test có thể được cấu hình ở các phase liên quan |
| `install` | Cài artifact vào local Maven repository để project khác trên cùng môi trường build có thể sử dụng |
| `deploy` | Đẩy artifact lên remote Maven repository theo cấu hình |

Ví dụ:

```bash
mvn clean verify
```

Lệnh trên chạy lifecycle `clean` để xóa đầu ra cũ, sau đó chạy lifecycle `default` đến phase `verify`. Các phase trước `verify` trong lifecycle mặc định cũng được thực hiện, bao gồm biên dịch, test và package theo cấu hình plugin của project.

Một số lệnh thường dùng:

```bash
mvn validate
mvn test
mvn package
mvn verify
mvn install
mvn deploy
```

Hãy chọn phase theo mục tiêu. `mvn package` tạo gói sau các phase trước đó, trong khi `mvn verify` còn chạy các bước xác minh được cấu hình sau package. `mvn install` đưa artifact vào local repository. `mvn deploy` đưa artifact lên remote repository; nó không tự động triển khai ứng dụng lên máy chủ production hoặc Kubernetes.

### Phase và plugin goal

Phase là điểm trong lifecycle; plugin goal là thao tác cụ thể mà plugin thực hiện. Maven liên kết các goal với phase thông qua cấu hình plugin và packaging. Ví dụ, Maven Compiler Plugin có goal biên dịch được liên kết với phase `compile`, còn Maven Surefire Plugin thực hiện test ở phase `test`.

Vì goal phụ thuộc vào plugin và cấu hình project, hai project cùng chạy `mvn verify` có thể thực hiện các bước chi tiết khác nhau. Khi cần biết chính xác, hãy kiểm tra `pom.xml`, profile đang bật và log Maven để xem goal nào được gọi.

## 3. Chuẩn hóa cấu hình Maven cho CI

Project Maven khai báo cấu hình trong `pom.xml`. Để build ổn định giữa máy phát triển và GitLab Runner, nên xác định rõ phiên bản Java và encoding. Ví dụ phần cấu hình properties:

```xml
<properties>
    <maven.compiler.release>21</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    <project.reporting.outputEncoding>UTF-8</project.reporting.outputEncoding>
</properties>
```

`maven.compiler.release` yêu cầu compiler tạo bytecode và kiểm tra API theo phiên bản Java đã chọn. Phiên bản Maven Compiler Plugin phải hỗ trợ thuộc tính này. Phiên bản JDK trong Runner cũng cần tương thích với release mà project yêu cầu.

Nên commit Maven Wrapper vào repository (`mvnw`, `mvnw.cmd` và thư mục `.mvn/wrapper`). Wrapper cố định phiên bản Maven theo cấu hình của project, giúp máy phát triển và CI sử dụng cùng một phiên bản mà không phụ thuộc Maven cài sẵn trên host.

Trong GitLab CI, gọi wrapper:

```bash
./mvnw --batch-mode --no-transfer-progress clean verify
```

Trên Windows, script tương ứng là `mvnw.cmd`. Trong Runner Linux, bảo đảm file `mvnw` có quyền thực thi. Nếu repository không dùng wrapper, có thể gọi `mvn`, nhưng cần kiểm soát phiên bản Maven trong image hoặc Runner.

### Vị trí đầu ra Maven

Với project Maven thông thường:

- Mã nguồn chính ở `src/main/java/`.
- Mã nguồn test ở `src/test/java/`.
- Tài nguyên chính ở `src/main/resources/`.
- Tài nguyên test ở `src/test/resources/`.
- Đầu ra build nằm trong `target/`.
- Gói JAR thường nằm ở `target/<artifactId>-<version>.jar`.
- Báo cáo JUnit của Surefire thường nằm ở `target/surefire-reports/`.

Project nhiều module có thể tạo thư mục `target/` riêng trong từng module. Khi cấu hình artifact cho pipeline, hãy chọn đúng các đường dẫn đầu ra thực tế thay vì giả định chỉ có một thư mục `target/` ở root.

## 4. Gradle: build lifecycle và task graph

Gradle tổ chức một lần build qua ba giai đoạn chính:

1. **Initialization:** xác định build nào tham gia, nạp settings và tạo project tương ứng.
2. **Configuration:** đọc build script, cấu hình project và xác định các task cần chạy.
3. **Execution:** thực thi task graph đã được xây dựng, theo quan hệ phụ thuộc giữa các task.

Gradle không dùng một chuỗi phase tuyến tính giống Maven. Khi gọi một task, Gradle xác định các task phụ thuộc cần thực hiện rồi chạy task graph. Plugin Java bổ sung các task phổ biến:

| Task | Mục đích |
| --- | --- |
| `clean` | Xóa thư mục đầu ra build |
| `compileJava` | Biên dịch mã nguồn chính |
| `compileTestJava` | Biên dịch mã nguồn kiểm thử |
| `test` | Chạy test task đã cấu hình |
| `jar` | Tạo JAR từ đầu ra của source set chính |
| `assemble` | Tạo các artifact của project |
| `check` | Chạy các task kiểm tra, thường bao gồm `test` |
| `build` | Task tổng hợp, phụ thuộc vào `check` và `assemble` |

Ví dụ:

```bash
./gradlew clean build
```

Lệnh này chạy task `clean`, sau đó task `build`. Với Java plugin mặc định, `build` kéo theo `check` và `assemble`; `check` bao gồm test và `assemble` tạo đầu ra đóng gói. Các plugin khác có thể bổ sung task và quan hệ phụ thuộc vào graph.

Một số lệnh hữu ích:

```bash
./gradlew tasks
./gradlew test
./gradlew jar
./gradlew assemble
./gradlew check
./gradlew build
./gradlew clean build
```

`tasks` liệt kê các task có thể gọi. `test` chỉ chạy nhánh kiểm thử liên quan; `jar` tạo JAR; `build` là lựa chọn tổng hợp thường dùng trong CI vì kết hợp kiểm tra và đóng gói theo task graph của project.

### Gradle Wrapper và Java toolchain

Nên commit Gradle Wrapper (`gradlew`, `gradlew.bat`, `gradle/wrapper/gradle-wrapper.jar` và `gradle-wrapper.properties`) để mọi môi trường dùng cùng phiên bản Gradle. Trong CI, gọi `./gradlew` thay vì phụ thuộc Gradle cài toàn cục.

Có thể khai báo Java toolchain trong `build.gradle`:

```groovy
plugins {
    id 'java'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(21)
    }
}
```

Toolchain giúp Gradle chọn JDK phù hợp để biên dịch và chạy task. Runner vẫn cần có khả năng tải hoặc cung cấp toolchain theo cấu hình mạng và chính sách môi trường. Không nên giả định chỉ vì container dùng một JDK nào đó thì project đã cấu hình toolchain tương ứng.

### Vị trí đầu ra Gradle

Với Java plugin thông thường:

- Mã nguồn chính ở `src/main/java/`.
- Mã nguồn test ở `src/test/java/`.
- Đầu ra biên dịch và báo cáo nằm dưới `build/`.
- JAR thường ở `build/libs/`.
- Báo cáo test HTML thường ở `build/reports/tests/test/`.
- Kết quả test dạng XML thường ở `build/test-results/test/`.

Với project nhiều module, mỗi subproject có thể có thư mục `build/` riêng. Điều chỉnh artifact path theo cấu trúc thực tế, ví dụ `app/build/libs/` thay vì chỉ `build/libs/`.

## 5. Maven và Gradle khác nhau ở cách chọn điểm kết thúc

| Nhu cầu | Maven | Gradle |
| --- | --- | --- |
| Xóa đầu ra cũ | `mvn clean` | `./gradlew clean` |
| Chỉ chạy unit test | `mvn test` | `./gradlew test` |
| Tạo gói | `mvn package` | `./gradlew assemble` hoặc task đóng gói cụ thể như `jar` |
| Chạy kiểm tra trước khi lưu/publish | `mvn verify` | `./gradlew check` |
| Kiểm tra và đóng gói tổng hợp | Thường dùng `mvn verify` | Thường dùng `./gradlew build` |
| Cài artifact vào kho local | `mvn install` | Không có phase tương đương trực tiếp; dùng publication/repository configuration nếu cần |
| Publish artifact lên repository | `mvn deploy` theo cấu hình Maven | Thường cấu hình `publishing` và gọi task publish tương ứng |

Không nên dịch máy móc mọi phase Maven thành một task Gradle có tên tương tự. Maven phase là các mốc trong lifecycle; Gradle task là các nút trong đồ thị công việc. Plugin của từng công cụ quyết định quan hệ phụ thuộc và hành vi thực tế.

## 6. Kiểm thử và đóng gói phải được liên kết rõ ràng

Trong CI, một pipeline màu xanh chỉ có ý nghĩa nếu job đã chạy các bước cần thiết. Một số sai sót thường gặp:

- Chạy `compile` hoặc `compileJava` rồi coi như đã kiểm thử. Biên dịch thành công không chứng minh unit test đã chạy.
- Chạy Maven `package` nhưng kỳ vọng các kiểm tra được cấu hình ở phase `verify` cũng đã chạy.
- Chạy Gradle `jar` rồi nghĩ task `check` cũng được thực thi. `jar` không đồng nghĩa với `build`.
- Dùng tùy chọn bỏ qua test để giảm thời gian CI mà không có job kiểm thử thay thế.
- Lưu artifact từ đường dẫn sai hoặc lưu file cũ còn sót từ lần chạy trước.

Với Maven, `mvn verify` thường là điểm kết thúc phù hợp cho job CI kiểm tra project vì nó chạy các phase trước đó trong lifecycle mặc định và các kiểm tra được gắn đến `verify`. Với Gradle Java plugin, `./gradlew build` thường phù hợp vì task này phụ thuộc cả `check` và `assemble`.

Nếu pipeline tách test và package thành các job riêng, hãy cân nhắc thời gian build lại, cách truyền artifact và việc hai job có dùng cùng commit/cấu hình hay không. Với nhiều project, một job chạy `clean verify` hoặc `clean build` rồi lưu đầu ra thường đơn giản và dễ truy vết; có thể tách job khi cần chạy song song hoặc dùng môi trường khác nhau.

## 7. Ví dụ GitLab CI cho project Maven

Ví dụ sau giả định project có Maven Wrapper, JDK 21, Maven Surefire tạo JUnit XML và đầu ra đóng gói là JAR trong `target/`:

```yaml
stages:
  - verify

maven_verify:
  stage: verify
  image: eclipse-temurin:21-jdk
  variables:
    MAVEN_REPO_LOCAL: "$CI_PROJECT_DIR/.m2/repository"
  cache:
    key:
      files:
        - pom.xml
    paths:
      - .m2/repository/
  script:
    - chmod +x mvnw
    - ./mvnw --batch-mode --no-transfer-progress -Dmaven.repo.local="$MAVEN_REPO_LOCAL" clean verify
  artifacts:
    when: always
    reports:
      junit: target/surefire-reports/TEST-*.xml
    paths:
      - target/*.jar
      - target/surefire-reports/
    expire_in: 1 week
```

Giải thích:

1. Job chạy trong image có JDK 21; Maven được tải theo phiên bản trong Wrapper.
2. Local Maven repository được đặt trong `.m2/repository/` của workspace để GitLab có thể cache dependency.
3. Cache key dựa trên `pom.xml`; khi dependency thay đổi, cache có thể được tạo lại theo key mới.
4. `clean verify` xóa đầu ra cũ, chạy build, test, package và các bước verify đã cấu hình.
5. JUnit XML được khai báo qua `reports:junit` để GitLab hiển thị kết quả test.
6. JAR và thư mục Surefire reports được lưu dưới dạng artifact để tải hoặc điều tra. `when: always` giúp giữ file paths khi job thất bại nếu Runner vẫn đến được bước upload.

Với project Maven nhiều module, điều chỉnh report và JAR path cho các module, ví dụ `module-a/target/surefire-reports/TEST-*.xml` hoặc `module-a/target/*.jar`. Nếu project dùng Maven Failsafe cho integration test, bổ sung đường dẫn report tương ứng như `target/failsafe-reports/TEST-*.xml`.

## 8. Ví dụ GitLab CI cho project Gradle

Ví dụ sau giả định project có Gradle Wrapper, Java plugin và JDK 21:

```yaml
stages:
  - verify

gradle_build:
  stage: verify
  image: eclipse-temurin:21-jdk
  variables:
    GRADLE_USER_HOME: "$CI_PROJECT_DIR/.gradle"
  cache:
    key:
      files:
        - gradle/wrapper/gradle-wrapper.properties
    paths:
      - .gradle/caches/
      - .gradle/wrapper/
  script:
    - chmod +x gradlew
    - ./gradlew --no-daemon clean build
  artifacts:
    when: always
    reports:
      junit: build/test-results/test/*.xml
    paths:
      - build/libs/*.jar
      - build/reports/tests/test/
    expire_in: 1 week
```

Giải thích:

1. `GRADLE_USER_HOME` đặt cache Gradle trong workspace để Runner lưu được dependency và distribution đã tải.
2. Cache key dựa trên `gradle-wrapper.properties`, giúp phân biệt cache theo phiên bản Wrapper.
3. `./gradlew clean build` xóa đầu ra cũ, sau đó chạy task graph của `build`, thường gồm `check` và `assemble` với Java plugin.
4. JUnit XML được gửi cho GitLab để hiển thị test result.
5. JAR và HTML test report được lưu thành artifact để tải xuống hoặc điều tra.

Với project nhiều module, điều chỉnh report và JAR path theo từng subproject. Nếu project dùng Kotlin DSL (`build.gradle.kts`) hoặc plugin test khác, kiểm tra đường dẫn báo cáo thực tế trước khi khai báo artifact.

## 9. Cache, artifact và đầu ra build

Cache và artifact đều có thể chứa file được tạo trong quá trình build, nhưng phục vụ mục đích khác nhau:

| Cơ chế | Dùng cho | Ví dụ |
| --- | --- | --- |
| Cache | Tăng tốc lần chạy sau bằng cách tái sử dụng dữ liệu có thể tải/tạo lại | Maven local repository `.m2/repository/`, Gradle caches |
| Artifact | Lưu đầu ra cần truy xuất, kiểm thử hoặc chuyển cho job sau | JAR/WAR, test report, file metadata build |

Không dùng cache làm kênh duy nhất để chuyển JAR giữa các job. Cache có thể không được khôi phục, có thể thay đổi theo key hoặc bị xóa. Nếu job deploy cần đúng gói được tạo bởi job build, hãy dùng artifact và khai báo `needs:artifacts` hoặc cơ chế phụ thuộc tương ứng.

Một gói nên được build một lần rồi promote qua các môi trường. Không nên build lại ở job production nếu mục tiêu là triển khai đúng binary đã được test ở job trước; hãy chuyển artifact cùng checksum/metadata để truy vết commit và phiên bản.

## 10. Publish package và deploy ứng dụng là hai công việc khác nhau

Trong Maven, phase `deploy` thường publish artifact lên remote Maven repository. Với Gradle, các task trong plugin `maven-publish` có thể publish publication tới repository đã cấu hình. Đây là việc đưa gói build vào kho phân phối để project hoặc hệ thống khác tải xuống.

Triển khai ứng dụng là bước đưa gói đó đến môi trường chạy, chẳng hạn staging, production, máy chủ hoặc Kubernetes. Hai công việc có thể nằm ở các stage khác nhau trong GitLab CI/CD:

```mermaid
flowchart TD
    A[Build và test] --> B[Đóng gói JAR/WAR]
    B --> C[Lưu GitLab artifact]
    C --> D[Publish package vào repository]
    D --> E[Deploy artifact lên staging]
    E --> F[Kiểm tra staging và phê duyệt]
    F --> G[Deploy cùng artifact lên production]
```

Thông tin đăng nhập repository hoặc môi trường deploy phải được lưu trong CI/CD variables/secret manager, giới hạn quyền và không ghi ra log. Với Maven, cấu hình credential trong `settings.xml` và truyền qua biến được bảo vệ; với Gradle, dùng repository credentials từ biến môi trường hoặc secret store. Không commit password hoặc token vào `pom.xml`, `build.gradle` hay repository.

## 11. Chẩn đoán lỗi theo bước của công cụ

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Wrapper không chạy | Thiếu quyền thực thi, thiếu file wrapper hoặc cấu hình wrapper sai | Kiểm tra `mvnw`/`gradlew`, file trong `.mvn/wrapper` hoặc `gradle/wrapper` và quyền executable |
| Không tải được dependency | Mạng, proxy, credential repository hoặc repository mirror | Kiểm tra log tải dependency, settings và biến môi trường; không in secret |
| Maven compile lỗi | JDK/release không tương thích, source hoặc dependency lỗi | Kiểm tra `maven.compiler.release`, Maven Compiler Plugin và JDK thực tế |
| Maven test không chạy | Test provider/plugin, naming pattern hoặc cấu hình skip test | Kiểm tra Surefire/Failsafe, test class và các thuộc tính bỏ qua test |
| Maven package thành công nhưng thiếu kiểm tra | Pipeline dừng ở `package` thay vì `verify` | Chạy phase phù hợp và kiểm tra goal được bind vào lifecycle |
| Gradle `jar` chạy nhưng test không chạy | Chỉ gọi task đóng gói, không gọi `check`/`build` | Gọi `./gradlew build` hoặc task test riêng theo mục tiêu |
| Gradle không chọn đúng JDK | Toolchain không được cấu hình hoặc JDK không có sẵn/tải được | Kiểm tra toolchain, cấu hình repositories và môi trường Runner |
| GitLab không tìm thấy JAR/report | `artifacts:paths` hoặc `reports:junit` sai với cấu trúc project | Xem log build và liệt kê đầu ra thực tế trước khi chỉnh path |
| Job sau dùng nhầm binary | Dùng cache hoặc build lại thay vì nhận artifact đã xác minh | Truyền artifact rõ ràng và gắn metadata commit/checksum |

Khi điều tra, đọc log theo thứ tự: Wrapper/tool version, JDK, dependency resolution, compile, test, package và upload artifact. Điều này giúp xác định lỗi nằm ở cấu hình môi trường, lifecycle/task graph hay bước lưu đầu ra.

## 12. Tình huống tự kiểm tra

**Tình huống 1:** Nhóm chạy `mvn package` và thấy JAR được tạo. Có thể kết luận mọi bước được cấu hình ở phase `verify` đã chạy không?

**Trả lời:** Không. `package` dừng trước các phase sau nó, trong đó có `verify`. Nếu cần các kiểm tra được cấu hình đến phase verify, hãy chạy `mvn verify` hoặc `mvn clean verify`.

**Tình huống 2:** Một job chạy `./gradlew jar` thành công. Điều đó có bảo đảm task `test` đã chạy không?

**Trả lời:** Không. `jar` là task đóng gói; không nên giả định nó kéo theo `check` hoặc `test`. Dùng `./gradlew build` hoặc gọi rõ task test nếu cần kiểm thử.

**Tình huống 3:** Vì sao CI nên dùng `./mvnw` hoặc `./gradlew` thay vì phiên bản Maven/Gradle bất kỳ được cài trên Runner?

**Trả lời:** Wrapper cố định phiên bản công cụ theo repository, giúp build nhất quán giữa máy phát triển và CI, đồng thời giảm phụ thuộc vào cấu hình cài đặt toàn cục của Runner.

**Tình huống 4:** Maven job chạy `mvn deploy` nhưng ứng dụng chưa xuất hiện trên môi trường production. Có phải Maven deploy đã lỗi không?

**Trả lời:** Không nhất thiết. Maven `deploy` publish artifact lên remote Maven repository. Triển khai ứng dụng lên staging/production là công việc riêng, cần job deploy và hạ tầng chạy ứng dụng.

**Tình huống 5:** Job build tạo `target/app.jar`; job deploy chạy sau nhưng không thấy file. Nên kiểm tra điều gì?

**Trả lời:** Mỗi job thường có workspace/container riêng. Cần khai báo `target/*.jar` trong artifact của job build và cấu hình job deploy nhận artifact qua `needs:artifacts` hoặc cơ chế phụ thuộc phù hợp. Cache dependency không thay thế artifact đầu ra.

## Kết luận

Maven dùng lifecycle và phase để xác định chuỗi công việc; Gradle dùng task graph và quan hệ phụ thuộc giữa các task. Với Maven, `clean verify` thường phù hợp cho job CI cần biên dịch, kiểm thử, đóng gói và xác minh. Với Gradle Java plugin, `clean build` thường chạy cả kiểm tra và đóng gói. Hãy dùng Wrapper để cố định phiên bản công cụ, cấu hình JDK tương thích, lưu test report và gói JAR/WAR bằng artifact, đồng thời phân biệt publish package với deploy ứng dụng lên môi trường chạy.
