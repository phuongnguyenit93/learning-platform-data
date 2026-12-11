# Chạy cùng bộ JUnit bằng IDE, Maven hoặc Gradle và CI

Một bộ JUnit có thể được chạy từ IDE, dòng lệnh Maven hoặc Gradle và pipeline CI. Tuy nhiên, cùng một test source không tự động bảo đảm các lần chạy có cùng kết quả. IDE có thể dùng JDK khác, Maven và Gradle có thể áp dụng cấu hình test khác nhau, còn CI có thể chạy trên Linux với timezone, filesystem, service và biến môi trường khác máy phát triển.

Thực hành tích hợp là tổ chức để các cách chạy cùng sử dụng một bộ test, cùng phiên bản dependency, cùng quy tắc chọn test và cùng điều kiện dữ liệu/cấu hình đã định nghĩa. Mỗi lần chạy phải tạo được report và bằng chứng đủ để so sánh, phân tích failure và tái hiện khi cần.

Trong module **VALIDATION_TESTING_EXECUTION_AND_MAINTENANCE**, bài thực hành này kết nối chuẩn bị môi trường, dữ liệu, cấu hình, thực thi, thu thập evidence, phân tích lỗi, regression và CI/CD. Mục tiêu là developer có thể chạy nhanh một test trong IDE, xác nhận bằng build tool, rồi để CI chạy đúng suite trên đúng commit với kết quả có thể truy vết.

## 1. Mục tiêu và phạm vi bài thực hành

Sau khi hoàn thành, người học có thể:

1. Chuẩn bị JDK, dependency, cấu hình và test data nhất quán.
2. Chạy một test, một class và toàn bộ suite bằng IDE.
3. Chạy cùng suite bằng Maven hoặc Gradle wrapper.
4. Phân biệt unit test với integration test và chọn đúng task/phase.
5. Dùng JUnit tags để phân nhóm test theo mục đích.
6. Cấu hình CI để chạy test và lưu report kể cả khi test fail.
7. So sánh kết quả IDE, local CLI và CI bằng run metadata.
8. Phân loại failure thành product defect, test defect hoặc environment issue.
9. Lưu evidence, tạo defect và chạy regression sau khi sửa.
10. Giữ pipeline deterministic, isolated và dễ bảo trì.

Bài dùng JUnit Jupiter (JUnit 5) và Java làm ví dụ. Có thể áp dụng cùng nguyên tắc cho project dùng JUnit 4 hoặc framework khác, nhưng cấu hình discovery, engine và runner sẽ khác.

## 2. Mô hình thực thi thống nhất

Một project nên có một bộ test source làm nguồn chuẩn. IDE, Maven/Gradle và CI là các cách khởi chạy bộ test đó:

~~~text
                   Shared test source
                 src/test/java + resources
                           |
             +-------------+-------------+
             |             |             |
            IDE          Maven         Gradle
             |             |             |
             +-------------+-------------+
                           |
                    Same JUnit tests
                           |
                 Test results + evidence
                           |
                           CI
                           |
                Gate / defect / regression
~~~

IDE phù hợp để phát triển và debug một scenario. Build tool là cách chạy chuẩn ở local và CI vì nó áp dụng dependency, test discovery, plugin/task và report configuration của project. CI chạy lại trên commit cụ thể, cung cấp bằng chứng độc lập trước khi merge hoặc release.

Không duy trì một bộ test riêng cho IDE và một bộ khác cho CI. Nếu phải viết test khác nhau cho từng môi trường, cần xác định đó là khác biệt có chủ đích hay dấu hiệu cấu hình bị lệch.

## 3. Chuẩn bị cấu trúc project

Một project Java đơn giản có thể dùng cấu trúc:

~~~text
order-service/
  src/
    main/
      java/
    test/
      java/
        com/example/order/
          OrderServiceTest.java
          OrderRepositoryIT.java
      resources/
        application-test.properties
        fixtures/
          order-valid.json
  pom.xml                 # nếu dùng Maven
  build.gradle            # nếu dùng Gradle
  mvnw / mvnw.cmd         # Maven Wrapper
  gradlew / gradlew.bat   # Gradle Wrapper
~~~

Project thường chọn Maven hoặc Gradle làm build tool chính. Không cần có cả hai wrapper trong một project nếu tổ chức chỉ dùng một hệ thống. Cấu trúc trên minh họa hai lựa chọn; các ví dụ Maven và Gradle bên dưới là cấu hình thay thế nhau.

Giữ test code trong src/test/java và test resource trong src/test/resources theo quy ước Java phổ biến. Không đặt fixture phụ thuộc máy cá nhân ở đường dẫn tuyệt đối như C:\Users\....

## 4. Kiểm tra JDK trước khi chạy

IDE, terminal và CI cần dùng JDK tương thích với project:

~~~powershell
java -version
javac -version
~~~

Kiểm tra phiên bản Java mà Maven/Gradle thực sự dùng:

~~~powershell
.\mvnw.cmd -version
.\gradlew.bat --version
~~~

Trên macOS/Linux có thể dùng ./mvnw -version hoặc ./gradlew --version.

So sánh:

- JDK vendor và version.
- Java release/source compatibility trong build.
- JAVA_HOME và PATH.
- Toolchain mà Gradle hoặc Maven compiler plugin chọn.
- JDK được cấu hình trong IDE.
- JDK của CI runner.

IDE hiển thị Java 21 không có nghĩa build tool cũng dùng Java 21. Build tool có thể chọn toolchain khác hoặc chạy bằng JDK từ JAVA_HOME. Ghi rõ phiên bản được project hỗ trợ trong README/build configuration và dùng wrapper để pin phiên bản Maven/Gradle.

## 5. Đồng bộ IDE với build configuration

Khi import project:

1. Mở đúng thư mục gốc chứa pom.xml hoặc build.gradle.
2. Chọn JDK/project SDK phù hợp.
3. Cho IDE import dependency và source set từ build tool.
4. Kiểm tra src/test/java được nhận diện là test source.
5. Kiểm tra JUnit Jupiter engine nằm trên test runtime classpath.
6. Chọn dùng Maven/Gradle wrapper của project nếu IDE hỗ trợ.
7. Kiểm tra working directory và environment variables của run configuration.

Với IntelliJ IDEA, có thể chạy class hoặc method bằng gutter icon và chọn JUnit run configuration. Với Eclipse, kiểm tra project dùng JUnit 5 support và classpath có Jupiter engine. Tên menu thay đổi theo phiên bản IDE; nguyên tắc là dùng đúng JDK, classpath và test configuration của project.

Khi debug test cần dependency integration, ưu tiên cấu hình IDE delegate execution cho Maven/Gradle hoặc bảo đảm run configuration tái tạo đúng service và profile. Một lần chạy JUnit trực tiếp trong IDE có thể không kích hoạt lifecycle task hoặc resource setup vốn được cấu hình trong build tool.

## 6. Một test JUnit dùng chung

Ví dụ một test nhỏ, deterministic:

~~~java
package com.example.order;

import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class OrderServiceTest {

    @Test
    @Tag("fast")
    void calculatesOrderTotal() {
        OrderService service = new OrderService();

        long total = service.calculateTotal(2, 150_000L);

        assertEquals(300_000L, total);
    }
}
~~~

Ví dụ giả định OrderService có method tương ứng. Test không gọi network, không dùng đồng hồ thật và không phụ thuộc dữ liệu của test khác. Đây là loại test phù hợp để chạy nhanh trong IDE, Maven/Gradle và mỗi pull request.

Với test có dependency thật như database hoặc HTTP service, chuẩn bị test environment rõ ràng và phân loại riêng, không làm unit test phụ thuộc hạ tầng ngoài.

## 7. Dependency JUnit Jupiter trong Maven

Nếu project dùng Maven, khai báo JUnit Jupiter trong pom.xml. Ví dụ tối giản:

~~~xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
</properties>

<dependencies>
    <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter</artifactId>
        <version>5.11.4</version>
        <scope>test</scope>
    </dependency>
</dependencies>

<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-surefire-plugin</artifactId>
            <version>3.5.2</version>
        </plugin>
    </plugins>
</build>
~~~

Các version trên là ví dụ minh họa. Project thực tế nên pin version được tổ chức phê duyệt, quản lý qua BOM hoặc dependency management và cập nhật có kiểm soát. Surefire cần phiên bản hỗ trợ JUnit Platform để discovery Jupiter tests.

Maven Surefire thực thi unit tests trong lifecycle. Khi project có integration tests cần chạy ở phase riêng, cấu hình Maven Failsafe và bind integration-test cùng verify; không giả định mọi class *IT tự chạy chỉ vì gọi mvn test.

## 8. Chạy Maven từ terminal

Từ thư mục gốc project:

~~~powershell
# Chạy test theo lifecycle test
.\mvnw.cmd test

# Chạy một test class
.\mvnw.cmd -Dtest=OrderServiceTest test

# Chạy một method nếu provider/version hỗ trợ method filtering
.\mvnw.cmd "-Dtest=OrderServiceTest#calculatesOrderTotal" test

# Chạy lifecycle verify (bao gồm integration-test/verify nếu đã cấu hình Failsafe)
.\mvnw.cmd verify
~~~

Trên macOS/Linux dùng ./mvnw. Có thể thêm -B -ntp trong CI để chạy batch mode và giảm log transfer progress. Dùng wrapper giúp mọi developer và runner dùng cùng Maven distribution được khai báo trong project.

mvn test và mvn verify không nhất thiết chạy cùng số test. Hãy xem lifecycle/plugin configuration trước khi so sánh kết quả. Với project có integration tests, verify thường là entry point phù hợp cho pipeline kiểm tra đầy đủ.

## 9. Maven Surefire và Failsafe

Maven thường phân chia:

| Plugin | Vai trò | Phase thường dùng |
|---|---|---|
| Surefire | Unit/component tests | test |
| Failsafe | Integration tests | integration-test, verify |

Một cấu hình Failsafe cần bind goals:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-failsafe-plugin</artifactId>
    <version>3.5.2</version>
    <executions>
        <execution>
            <goals>
                <goal>integration-test</goal>
                <goal>verify</goal>
            </goals>
        </execution>
    </executions>
</plugin>
~~~

Quy ước tên integration test như OrderRepositoryIT có thể được cấu hình trong Failsafe includes. Surefire và Failsafe có thể chạy trên cùng JUnit Platform nhưng có scope và phase khác nhau. Đừng để một test quan trọng bị bỏ qua vì tên class không khớp pattern.

## 10. Dependency JUnit Jupiter trong Gradle

Nếu project dùng Gradle với Groovy DSL:

~~~groovy
plugins {
    id 'java'
}

repositories {
    mavenCentral()
}

dependencies {
    testImplementation platform('org.junit:junit-bom:5.11.4')
    testImplementation 'org.junit.jupiter:junit-jupiter'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher'
}

tasks.named('test') {
    useJUnitPlatform()
}
~~~

BOM giúp các module JUnit dùng cùng release. Version trong ví dụ cần được thay bằng version đã được project phê duyệt. useJUnitPlatform() cho Gradle biết task test cần dùng JUnit Platform để tìm và chạy Jupiter tests.

Nếu project dùng Kotlin DSL (build.gradle.kts), cú pháp sẽ khác nhưng mục tiêu cấu hình tương tự.

## 11. Chạy Gradle từ terminal

Trên Windows:

~~~powershell
# Chạy toàn bộ test task
.\gradlew.bat test

# Chạy một test class
.\gradlew.bat test --tests "*OrderServiceTest"

# Chạy một method theo filter được Gradle hỗ trợ
.\gradlew.bat test --tests "*OrderServiceTest.calculatesOrderTotal"

# Chạy các verification tasks đã được project cấu hình
.\gradlew.bat check
~~~

Trên macOS/Linux dùng ./gradlew. test chạy test task; check thường gom các verification task được gắn vào lifecycle, bao gồm test và các check khác theo cấu hình project.

Nếu project định nghĩa riêng integration test task, cần gọi task đó hoặc lifecycle task bao gồm nó. Không mặc định gradlew test sẽ chạy integration test được khai báo ở source set khác.

## 12. Cấu hình test task trong Gradle

Một cấu hình tối thiểu có thể pin timezone và chọn JUnit Platform:

~~~groovy
tasks.withType(Test).configureEach {
    useJUnitPlatform()
    systemProperty 'user.timezone', 'UTC'
    systemProperty 'file.encoding', 'UTF-8'
}
~~~

Nếu cần chọn test theo tag:

~~~groovy
def selectedTags = providers.gradleProperty('includeTags').orNull

tasks.withType(Test).configureEach {
    useJUnitPlatform {
        if (selectedTags) {
            includeTags(*selectedTags.split(','))
        }
    }
}
~~~

Khi đó có thể chạy:

~~~powershell
.\gradlew.bat test -PincludeTags=fast
~~~

Không đặt includeTags 'fast' cố định nếu mặc định cần chạy toàn bộ suite; nếu làm vậy, các test không có tag fast có thể bị loại khỏi task mà người dùng tưởng là full run.

## 13. Phân nhóm test bằng JUnit tags

Tags cho phép tổ chức test theo thời gian chạy, dependency hoặc mục tiêu:

~~~java
@Tag("integration")
class OrderRepositoryIT {
    // tests requiring a real test database
}
~~~

Các nhóm thường dùng:

| Tag | Mục tiêu | Ví dụ |
|---|---|---|
| fast | Phản hồi nhanh | Unit tests |
| component | Kiểm tra một component | Service với adapter test |
| integration | Kiểm tra dependency thật | Database, queue hoặc HTTP service |
| contract | Kiểm tra interface | API/event contract |
| slow | Test tốn thời gian | Large dataset hoặc end-to-end |
| quarantined | Test đang được quản lý riêng | Flaky test có ticket và expiry |

Tag phải có định nghĩa và policy sử dụng. Một test có thể có nhiều tag; tránh dùng tag tùy tiện làm test selection khó hiểu. Tag quarantined không có nghĩa test đã pass hoặc được quên đi: vẫn phải lưu attempt, owner và kế hoạch khôi phục.

## 14. Chọn test theo tag trong Maven

Maven Surefire hỗ trợ lọc JUnit tags qua cấu hình groups và excludedGroups:

~~~powershell
# Ví dụ chọn nhóm fast
.\mvnw.cmd -Dgroups=fast test

# Ví dụ loại nhóm slow khỏi một lượt chạy
.\mvnw.cmd -DexcludedGroups=slow test
~~~

Hành vi chính xác phụ thuộc Surefire version và provider. Xác nhận bằng report rằng test được chọn đúng, đặc biệt khi project có cả JUnit 4, JUnit 5 hoặc nhiều engine. Đừng coi lệnh kết thúc thành công là bằng chứng mọi required tests đã được chạy.

## 15. Chọn test theo class/method trong IDE

Trong IDE, có thể:

- Chạy một method để debug assertion.
- Chạy một class để kiểm tra các case cùng behavior.
- Chạy package hoặc test source set để xác nhận component.
- Chạy suite/configuration có tag để mô phỏng CI selection.

Trước khi kết luận test pass, kiểm tra run configuration có đúng module classpath, JDK, working directory, VM options, environment variables và test filter. Một method chạy trực tiếp có thể không thực thi setup do Maven/Gradle task cung cấp.

Lưu run configuration dùng chung trong repository nếu IDE hỗ trợ và tổ chức muốn chuẩn hóa. Không commit đường dẫn cá nhân, secret hoặc biến môi trường chỉ có trên một máy.

## 16. Đồng bộ cấu hình giữa IDE, Maven/Gradle và CI

Tạo một bảng cấu hình chuẩn:

| Thuộc tính | IDE | Maven/Gradle | CI |
|---|---|---|---|
| JDK | Project SDK | Toolchain/JAVA_HOME | Setup JDK step |
| Test engine | JUnit Platform | Surefire/Gradle test | Build tool wrapper |
| Test profile | Run config/env | System property/profile | CI env/secret |
| Timezone | VM option | Test task property | Runner/test container |
| Locale/encoding | VM option | JVM/system config | Runner/test container |
| Test data | Fixture resource | Test resource/factory | Seed/ephemeral dataset |
| External services | Local container/sandbox | Test task dependency | Service container/ephemeral env |
| Parallelism | IDE setting | Build/test config | Worker/shard config |
| Reports | IDE test view | Surefire/Gradle reports | Uploaded artifacts |

Giữ các giá trị chung trong build configuration hoặc config resource được version hóa. Chỉ để IDE-specific settings cho những thứ phục vụ debug, không làm thay đổi behavior của suite.

## 17. Quản lý test profile và system properties

Test profile xác định cấu hình chạy, ví dụ:

- Database URL hoặc container endpoint.
- External provider sandbox.
- Feature flags.
- Locale/timezone.
- Timeout.
- Retry policy.
- Logging level.
- Test account/tenant.

Không hard-code secret trong application-test.properties, pom.xml, build.gradle hoặc test source. Dùng secret store của môi trường chạy và biến môi trường được cấp quyền. Với local development, dùng secret riêng cho test/sandbox.

Nếu cùng một test cần nhiều cấu hình, đặt tên profile rõ và lưu profile revision trong report. Không để cấu hình ngầm thay đổi theo user đang đăng nhập hoặc file nằm ngoài repository.

## 18. Chuẩn hóa timezone, locale và encoding

Khác biệt timezone có thể làm test ngày tháng pass local nhưng fail CI. Khác biệt locale có thể thay dấu thập phân hoặc định dạng ngày. Khác biệt encoding có thể làm hỏng tiếng Việt hoặc file fixture.

Quy ước thường dùng:

- Dùng UTC cho logic thời gian nếu requirement không yêu cầu timezone địa phương.
- Dùng Clock có thể inject thay vì gọi system clock trực tiếp.
- Chỉ định locale rõ cho format/parse.
- Dùng UTF-8 cho source và test resource.
- Không dựa vào định dạng mặc định của OS.
- Kiểm tra boundary ngày, daylight saving nếu domain có liên quan.

Nếu sản phẩm cần timezone theo người dùng, test cả timezone cụ thể và lưu context đó trong evidence; không ép toàn bộ test sang UTC nếu như vậy bỏ mất behavior cần xác minh.

## 19. Chuẩn bị test data và fixture

Test data cần deterministic và độc lập:

1. Chọn fixture theo scenario.
2. Ghi version/schema của fixture.
3. Tạo dữ liệu với ID/namespace riêng cho run hoặc test.
4. Đảm bảo precondition đúng trước assertion.
5. Thu resource ID và evidence cần thiết.
6. Cleanup theo ownership.

Không dùng chung một account hoặc record mutable giữa các test parallel nếu test có thể thay đổi state. Không dùng production data nhạy cảm làm fixture; tạo dữ liệu giả hoặc đã sanitize.

Test data nên được tạo qua factory/builder hoặc seed có version. Khi fixture thay đổi, chạy lại các test consumer và ghi revision trong report.

## 20. Chuẩn bị external dependencies

Integration test có thể cần database, message broker, HTTP stub hoặc service sandbox. Xác định:

- Dependency nào bắt buộc?
- Version và config nào được dùng?
- Cách khởi động/dừng service.
- Health check trước khi chạy.
- Test namespace và credential.
- Timeout và retry.
- Cách thu log/trace.
- Cleanup và data reset.

Có thể dùng container hoặc test service riêng để tạo môi trường tái lập. Nếu dùng dependency thật, không phụ thuộc một service cá nhân hoặc dữ liệu dùng chung không được kiểm soát.

Unit test nên mock boundary phù hợp; integration test cần xác minh wiring/contract thật. Không mock mọi dependency rồi gọi test đó là integration test.

## 21. Thực thi từ IDE theo quy trình

Một workflow thực hành:

1. Sync project với Maven/Gradle.
2. Xác nhận JDK và test classpath.
3. Chọn test method cần phát triển.
4. Chạy test và xem assertion/report.
5. Nếu fail, debug với breakpoint và kiểm tra input/actual.
6. Chạy lại class để kiểm tra các case liên quan.
7. Chạy tag/group phù hợp.
8. Chạy toàn bộ suite hoặc build tool task trước khi commit.

IDE giúp vòng lặp phát triển nhanh, nhưng kết quả cuối nên được xác nhận bằng wrapper để kiểm tra đúng build lifecycle và test selection.

## 22. Thực thi từ Maven hoặc Gradle

Chạy cùng một test bằng build tool:

~~~powershell
# Maven project
.\mvnw.cmd -Dtest=OrderServiceTest test
.\mvnw.cmd verify

# Gradle project
.\gradlew.bat test --tests "*OrderServiceTest"
.\gradlew.bat check
~~~

Ghi command, working directory, commit, JDK và profile khi điều tra. Nếu local dùng clean, nhớ rằng thao tác này xóa output build; không chạy đồng thời hai process Maven/Gradle trên cùng output directory nếu chúng có thể xóa hoặc ghi đè artifact của nhau.

## 23. Tích hợp vào CI với Maven

Ví dụ GitHub Actions tối giản cho project Maven:

~~~yaml
name: Maven tests

on:
  pull_request:
  push:
    branches: [main]

jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '17'
          cache: maven
      - name: Run verification
        run: ./mvnw -B -ntp verify
      - name: Upload test reports
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: maven-test-reports
          path: |
            target/surefire-reports/**
            target/failsafe-reports/**
          if-no-files-found: warn
~~~

Đây là ví dụ minh họa. Điều chỉnh branch, JDK, action version, permissions, secret và cache theo policy repository. Với production CI, nên pin third-party actions theo commit SHA nếu policy supply-chain yêu cầu. if: always() giúp upload report ngay cả khi test step fail; vẫn cần kiểm tra report có được tạo và upload thành công không.

## 24. Tích hợp vào CI với Gradle

Ví dụ tương ứng cho project Gradle:

~~~yaml
name: Gradle tests

on:
  pull_request:
  push:
    branches: [main]

jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '17'
      - uses: gradle/actions/setup-gradle@v4
      - name: Run verification
        run: ./gradlew check --no-daemon
      - name: Upload test reports
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: gradle-test-reports
          path: |
            build/reports/tests/**
            build/test-results/**
          if-no-files-found: warn
~~~

CI provider khác có cú pháp khác, nhưng yêu cầu chung không đổi: checkout đúng commit, cài JDK, dùng wrapper, chuẩn bị dependency, chạy task chuẩn và lưu report dù task thất bại.

## 25. Chọn test suite phù hợp theo stage CI

Không nhất thiết chạy mọi test ở mỗi push. Có thể phân tầng:

| Stage | Test set | Mục tiêu |
|---|---|---|
| Local/IDE | Method, class hoặc tag đang phát triển | Phản hồi nhanh |
| Pull request | Unit + component + required contract | Ngăn lỗi sớm |
| Merge/protected branch | Regression liên quan và integration | Xác nhận tích hợp |
| Nightly | Full regression, compatibility, slow tests | Phát hiện drift và lỗi rộng |
| Release candidate | Required regression, migration, security/performance theo risk | Đánh giá release |
| Post-deploy | Smoke và health/business metrics | Xác minh môi trường sau triển khai |

Test selection cần dựa trên tags, requirement, changed components và risk. Không để một test critical chỉ chạy nightly nếu release gate yêu cầu nó phải chạy trước promote.

## 26. Bảo đảm CI chạy đúng bộ test

CI có thể xanh dù test bị bỏ qua do:

- Tag filter sai.
- Class name không khớp include/exclude pattern.
- JUnit Platform engine thiếu.
- Test source set chưa được khai báo.
- Test task không nằm trong lifecycle command.
- Profile loại bỏ test không chủ ý.
- Test bị Disabled hoặc condition không thỏa.
- Integration test cần task riêng nhưng pipeline chỉ gọi unit test.

Để xác minh:

1. Kiểm tra tổng số test được phát hiện.
2. So sánh danh sách test expected với report thực tế.
3. Kiểm tra skipped/aborted/not-run.
4. Xác nhận tag/filter và build profile.
5. Kiểm tra test task/phase đã thực thi.
6. Đặt required test inventory hoặc gate check nếu cần.

Exit code 0 không tự chứng minh toàn bộ required scenarios đã chạy. Gate nên kiểm tra cả execution status và coverage.

## 27. Lưu test report và evidence

Vị trí report mặc định thường là:

| Build tool | Report HTML | Test result XML |
|---|---|---|
| Maven Surefire | target/site/surefire-report.html nếu report plugin được cấu hình | target/surefire-reports/ |
| Maven Failsafe | Report phụ thuộc plugin/site configuration | target/failsafe-reports/ |
| Gradle | build/reports/tests/test/index.html | build/test-results/test/ |

Đường dẫn có thể đổi theo cấu hình project. Đọc build output để biết vị trí thực tế; không giả định report HTML luôn được tạo nếu plugin chưa cấu hình.

Evidence nên gồm:

- JUnit XML/HTML report.
- Console output liên quan.
- Stack trace.
- Screenshot/video nếu test UI.
- Request/response hoặc trace ID nếu test API.
- Environment/config manifest.
- Build/commit và test code revision.
- Fixture version, seed và resource ID.
- Run/attempt ID và timestamp.

Không chỉ lưu screenshot cuối cùng. Với failure bất thường, giữ log/trace có liên quan và bảo vệ dữ liệu nhạy cảm bằng redaction.

## 28. Run manifest cho kết quả có thể truy vết

Một manifest tối thiểu:

~~~yaml
test_run:
  run_id: ci-8421
  commit: a1b2c3d4
  build_tool: maven
  wrapper_version: 3.9.9
  java:
    vendor: temurin
    version: 17
  test_engine: junit-jupiter
  suite:
    tags:
      - fast
      - integration
    selected_tests: 142
  environment:
    profile: test
    timezone: UTC
    config_revision: cfg-104
  fixture:
    id: order-fixtures
    version: 3.1.0
  reports:
    junit_xml: target/surefire-reports
  result: FAILED
~~~

Giá trị chỉ minh họa. Manifest thật cần được tạo từ thông tin runtime, không nhập tay nếu pipeline có thể thu thập. Không ghi credential, token hoặc raw PII vào manifest.

## 29. So sánh kết quả giữa IDE, CLI và CI

Khi cùng một test có kết quả khác nhau, so sánh theo thứ tự:

| Thuộc tính | Điều cần đối chiếu |
|---|---|
| Source | Commit và working tree có thay đổi chưa commit |
| JDK | Vendor, version, toolchain |
| Build | Wrapper và plugin version |
| Classpath | JUnit engine, dependency và test resources |
| Selection | Tags, include/exclude, profile |
| Runtime config | System properties, environment variables |
| Locale/time | Timezone, locale, encoding, clock |
| Filesystem | Case sensitivity, path separator, permissions |
| Services | Database, queue, external sandbox, version |
| Data | Fixture, seed, namespace, cleanup |
| Parallelism | Worker count, ordering, shared resources |
| Evidence | Report completeness, run ID, attempt |

Đừng đổi nhiều yếu tố cùng lúc. Chọn một khác biệt, tái hiện và thu evidence để xác định nguyên nhân.

## 30. Phân tích khi IDE pass nhưng CI fail

Nguyên nhân thường gặp:

- CI dùng JDK khác.
- Linux phân biệt chữ hoa/thường trong path, Windows không.
- Thiếu file fixture do không được commit hoặc sai resource path.
- Environment variable hoặc secret chưa được cấp.
- Service dependency chưa sẵn sàng.
- Timezone/locale khác.
- Test chạy song song và dùng shared state.
- Test dựa vào thứ tự thực thi.
- Timeout CI ngắn hơn.
- Network hoặc rate limit khác.

Quy trình:

1. Lấy run ID và test report CI.
2. Xác nhận commit CI bằng commit local.
3. Lấy command và build tool version.
4. So sánh JDK/config/fixture.
5. Chạy lại đúng task/filter trong môi trường tương đương.
6. Nếu fail lặp lại, phân tích product/test; nếu chỉ fail trong môi trường, điều tra dependency/config/isolation.

Không tắt test hoặc tăng timeout vô hạn chỉ để làm CI xanh. Thay đổi phải có evidence về nguyên nhân.

## 31. Phân tích khi Maven pass nhưng Gradle fail (hoặc ngược lại)

Nếu project hỗ trợ cả hai build tool, so sánh:

- JUnit Platform engine/runtime.
- Test include/exclude patterns.
- Test task/phase.
- System properties và environment.
- Working directory.
- Test resource filtering.
- Parallel execution.
- Dependency resolution và version conflict.
- Java toolchain.
- Plugin defaults.

Hai build tool có thể không chạy cùng tập test nếu cấu hình khác. Đầu tiên so sánh danh sách test được phát hiện và report, sau đó mới so sánh actual behavior.

Nếu repository chỉ chính thức hỗ trợ một build tool, tool còn lại chỉ là cách chạy thử nghiệm và không phải nguồn chuẩn cho release gate.

## 32. Phân biệt assertion failure, test error và infrastructure failure

Không phải mọi test đỏ đều là product defect:

| Loại failure | Dấu hiệu | Hướng xử lý |
|---|---|---|
| Assertion failure | Actual khác expected | Kiểm tra requirement, actual và product behavior |
| Test code error | NullPointerException hoặc setup sai trong test | Sửa test/fixture |
| Discovery/config error | Không tìm thấy test hoặc engine | Kiểm tra build config/classpath |
| Infrastructure failure | DB/runner/network không sẵn sàng | Khôi phục dependency và chạy lại có kiểm soát |
| Timeout | Vượt deadline | Phân loại product latency, deadlock hay test timeout |
| Flaky failure | Pass/fail không ổn định | Kiểm tra race, clock, data và isolation |

Ghi source của failure trong report/defect. Không gán lỗi sản phẩm khi chưa xác định test đã chạy đúng điều kiện.

## 33. Xử lý flaky test

Một test có thể flaky do:

- Sleep cố định thay vì chờ condition.
- Shared database record hoặc account.
- Queue/event xử lý bất đồng bộ.
- Clock hoặc random seed không cố định.
- Parallel test dùng chung port/cache/file.
- External service không ổn định.
- Test phụ thuộc thứ tự.
- Cleanup chưa hoàn tất.

Để xử lý:

1. Giữ lại attempt fail và pass.
2. Ghi seed, run/worker ID và environment.
3. Chạy lặp có giới hạn để đo tính không ổn định.
4. Kiểm tra resource ownership và isolation.
5. Thay sleep bằng polling có deadline khi phù hợp.
6. Dùng fake clock/seed deterministic cho unit test.
7. Sửa root cause và thêm regression.
8. Chỉ quarantine tạm nếu có owner, ticket, expiry và risk acceptance.

Không lấy attempt cuối pass để xóa lịch sử failure. Một test critical flaky có thể báo hiệu race condition thật.

## 34. Parallel execution và test isolation

IDE thường chạy một class hoặc method; CI có thể chạy nhiều worker/shard. Khác biệt này làm lộ shared state:

- Cùng account hoặc tenant.
- Cùng database row hoặc schema.
- Cùng queue/topic/consumer group.
- Cùng file path hoặc port.
- Cùng browser profile/session.
- Cùng cache key hoặc feature flag.

Mỗi test/run nên có namespace hoặc resource ID riêng. Cleanup phải xóa đúng resource do test sở hữu. Nếu test phụ thuộc thứ tự, xác định dependency đó rõ và cân nhắc tách khỏi suite chạy parallel.

Không bật parallel execution trước khi kiểm tra isolation. Tăng worker count không phải cách sửa test suite chậm nếu nó làm kết quả không deterministic.

## 35. Test lifecycle và cleanup

JUnit cung cấp lifecycle callbacks như BeforeEach, AfterEach, BeforeAll và AfterAll. Dùng chúng để chuẩn bị và giải phóng tài nguyên:

~~~java
class OrderRepositoryIT {

    @BeforeEach
    void prepareData() {
        // create isolated data for this test
    }

    @AfterEach
    void cleanData() {
        // remove only resources owned by this test
    }
}
~~~

Ví dụ minh họa, phần setup/cleanup cần được triển khai theo resource thực tế. Cleanup không nên xóa dữ liệu dùng chung hoặc che mất evidence cần điều tra. Nếu setup fail, report cần phân biệt test không chạy được với assertion failure.

## 36. Retry và test rerun

Rerun có thể giúp xác định intermittent failure nhưng không được biến fail thành pass mà không lưu attempt:

- Ghi attempt đầu.
- Ghi lý do retry.
- Giữ report của từng attempt.
- Reset fixture/resource nếu policy yêu cầu.
- Dùng cùng seed/context khi tái hiện.
- Xác định final state theo gate policy.

Nếu attempt đầu fail đúng symptom và attempt sau pass, phân loại flaky hoặc intermittent theo policy; không tự động đóng defect. Retry không thay thế việc sửa race condition hoặc môi trường không ổn định.

## 37. Chạy regression sau khi sửa defect

Sau khi developer đưa ra bản sửa:

1. Xác nhận build/commit chứa fix.
2. Chạy test tái hiện defect ban đầu.
3. Chạy test cùng requirement/acceptance criteria.
4. Chạy regression liên quan tới component và caller.
5. Chạy integration/contract tests nếu boundary thay đổi.
6. Kiểm tra test data và environment đúng version.
7. Lưu report và evidence của build mới.
8. Cập nhật defect thành verified/closed hoặc reopen theo kết quả.

Không đóng defect chỉ vì một test method pass nếu các tiêu chí bắt buộc khác chưa được xác minh.

## 38. Thu thập evidence khi test fail

Một failure record nên có:

- Test ID/class/method.
- Build/commit và build tool version.
- JDK/runtime.
- Command/task và test filter.
- Run/attempt ID.
- Expected và actual.
- Stack trace.
- Fixture version/seed/resource ID.
- Environment/config revision.
- Logs, trace, screenshot hoặc response liên quan.
- Thời điểm và timezone.

Evidence phải đủ để một người khác có thể kiểm tra mà không cần hỏi lại người chạy test. Redact token, secret, personal data và payload nhạy cảm trước khi đính kèm vào defect tracker.

## 39. Đặt quality gate cho JUnit suite

Một gate có thể yêu cầu:

- Tất cả required tests được discovery và thực thi.
- Critical tests không fail.
- Không có test bị skip ngoài policy.
- Test run gắn với đúng commit/artifact.
- Report được tạo và upload.
- Không có environment/isolation issue làm invalid run.
- Coverage của changed component đạt điều kiện.
- Flaky test có owner và expiry; critical flaky không bị bỏ qua.

Không chỉ gate theo pass percentage. Một test bảo vệ authorization hoặc data integrity fail phải được xử lý riêng dù phần lớn suite pass.

## 40. Giữ nguyên report khi test fail trong CI

CI nên upload report với điều kiện luôn chạy, ví dụ if: always() trong GitHub Actions. Nếu test task fail, pipeline vẫn cần giữ:

- JUnit XML.
- HTML report nếu có.
- Console log.
- Screenshot/trace nếu UI test.
- Environment manifest.

Đặt retention phù hợp với thời gian điều tra defect và policy của tổ chức. Không lưu artifact nhạy cảm vượt quá thời hạn hoặc quyền truy cập cần thiết.

## 41. Bài thực hành tích hợp từng bước

Thực hiện trên một project JUnit mẫu hoặc project được giao:

**Bước 1 — Chuẩn bị**

- Checkout đúng branch/commit.
- Kiểm tra JDK và wrapper version.
- Sync project trong IDE.
- Xác nhận test source, resource và dependency.

**Bước 2 — Chạy trong IDE**

- Chạy một test method.
- Chạy class chứa test đó.
- Xem expected/actual và report.
- Kiểm tra run configuration.

**Bước 3 — Chạy bằng build tool**

- Maven: .\mvnw.cmd -Dtest=OrderServiceTest test.
- Gradle: .\gradlew.bat test --tests "*OrderServiceTest".
- Chạy full verification task phù hợp với project.
- So sánh số test được phát hiện và kết quả.

**Bước 4 — Chạy theo tag**

- Chạy nhóm fast.
- Chạy integration/contract theo task và profile.
- Kiểm tra test bị skip và test chưa chạy.

**Bước 5 — Chạy trong CI**

- Push branch hoặc tạo pull request.
- Kiểm tra đúng commit, JDK và wrapper.
- Xem pipeline command và test count.
- Tải report dù pipeline pass hay fail.

**Bước 6 — Phân tích khác biệt**

- So sánh run manifest IDE/local/CI.
- Kiểm tra environment, data, timezone và parallelism.
- Phân loại product/test/infrastructure failure.

**Bước 7 — Lưu evidence và regression**

- Tạo defect nếu actual vi phạm expected.
- Lưu run/attempt và evidence.
- Sau fix, chạy test gốc và regression liên quan.
- Cập nhật trạng thái defect theo kết quả.

## 42. Bảng đối chiếu lệnh và kết quả

| Hoạt động | IDE | Maven | Gradle |
|---|---|---|---|
| Một method | Run method | -Dtest=Class#method test | --tests "*Class.method" |
| Một class | Run class | -Dtest=Class test | --tests "*Class" |
| Unit suite | Run tag/suite | test | test |
| Full verification | Run build configuration | verify | check |
| Tag selection | JUnit configuration | -Dgroups=tag | -PincludeTags=tag theo cấu hình |
| Reports | IDE test view | target/surefire-reports | build/reports/tests và build/test-results |

Các lệnh là ví dụ theo cấu hình đã trình bày. Kiểm tra plugin/task thực tế của project trước khi dùng làm runbook.

## 43. Những lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| IDE không tìm thấy JUnit test | JUnit engine hoặc test source chưa được nhận diện | Sync build, kiểm tra JUnit Platform và module classpath |
| Maven chạy 0 test | Surefire include pattern hoặc provider sai | Kiểm tra test naming, plugin version và report |
| Gradle chạy 0 test | useJUnitPlatform() thiếu hoặc task/source set sai | Kiểm tra test task và test runtime |
| IDE pass, CI fail | JDK, timezone, env, filesystem hoặc parallel khác | So sánh manifest và tái hiện trên môi trường tương đương |
| Maven pass, Gradle fail | Filter, dependency hoặc system property khác | So sánh test discovery, classpath và config |
| Integration test không chạy | Failsafe/task riêng chưa được gọi | Kiểm tra lifecycle binding và CI command |
| Report không có sau failure | Artifact upload không chạy hoặc path sai | Dùng always-run upload và kiểm tra path |
| Test fail ngẫu nhiên | Shared data, timing hoặc dependency | Thu attempt history và sửa isolation/determinism |
| Test chỉ fail trên Linux | Path case, permission hoặc line ending | Kiểm tra resource path và filesystem assumptions |
| Test pass nhưng gate vẫn xanh dù thiếu case | Skipped/not-run không được kiểm tra | Đối chiếu required test inventory và report |

## 44. Những anti-pattern cần tránh

- **Chạy test bằng IDE là đủ:** bỏ qua build lifecycle và cấu hình CI.
- **Dùng JDK khác nhau mà không ghi nhận:** kết quả không thể so sánh.
- **Dùng Maven/Gradle global thay wrapper:** version lệch giữa máy.
- **Duy trì test suite riêng cho CI:** logic kiểm thử bị phân nhánh.
- **Chỉ nhìn exit code:** bỏ sót test bị skip hoặc không được discovery.
- **Chỉ lưu report khi pass:** mất evidence quan trọng nhất khi fail.
- **Dùng profile/secret cá nhân:** pipeline không tái lập được.
- **Dùng test data dùng chung:** tạo race và nhiễm chéo.
- **Tăng retry để che flaky:** làm sai lệch tín hiệu quality gate.
- **Gọi test nhưng tưởng đã chạy integration:** bỏ qua task/phase riêng.
- **Chạy parallel khi chưa isolation:** failure phụ thuộc thứ tự.
- **Tắt test để CI xanh:** tạo coverage gap không được quản lý.
- **Debug bằng log quá chi tiết có secret:** làm lộ credential hoặc payload nhạy cảm.
- **Không lưu build/commit:** không biết test đang xác minh artifact nào.

## 45. Checklist trước khi coi pipeline test là đạt

**Môi trường**

- [ ] IDE, build tool và CI dùng JDK tương thích.
- [ ] Maven/Gradle wrapper được pin và sử dụng.
- [ ] Test profile, timezone, locale và encoding được xác định.
- [ ] Dependency và external services sẵn sàng.
- [ ] Secret lấy từ nơi quản lý phù hợp, không nằm trong source.

**Test execution**

- [ ] JUnit Platform/engine được cấu hình đúng.
- [ ] Test discovery và tag selection đúng.
- [ ] Required unit, component, integration/contract tests đã chạy.
- [ ] Test data/fixture có version và isolation.
- [ ] Parallelism, timeout và retry theo policy.

**Evidence và triage**

- [ ] Report XML/HTML được tạo và lưu.
- [ ] Run gắn với commit, build, JDK và config.
- [ ] Failure có expected/actual và stack trace.
- [ ] Artifact được upload kể cả khi test fail.
- [ ] Secret và dữ liệu nhạy cảm được redact.

**Gate và regression**

- [ ] Không có critical test fail.
- [ ] Skipped, blocked và not-run được giải thích.
- [ ] Flaky test có owner và thời hạn.
- [ ] Regression sau fix đã chạy trên build đúng.
- [ ] Defect được verified/reopened theo evidence.

Chạy cùng bộ JUnit bằng IDE, Maven hoặc Gradle và CI giúp nhóm duy trì một nguồn test thống nhất từ lúc phát triển đến khi phát hành. Hãy pin JDK và build wrapper, đồng bộ test discovery, tags, profile và fixture, xác minh cả unit lẫn integration task, rồi lưu report cùng run manifest ở mọi môi trường. Khi kết quả khác nhau, so sánh commit, toolchain, cấu hình, dữ liệu và isolation trước khi kết luận; khi test fail, giữ evidence, phân loại nguyên nhân và chạy regression sau fix. Pipeline chỉ nên được coi là đạt khi required tests thực sự đã chạy trên đúng build và có bằng chứng truy vết được.
