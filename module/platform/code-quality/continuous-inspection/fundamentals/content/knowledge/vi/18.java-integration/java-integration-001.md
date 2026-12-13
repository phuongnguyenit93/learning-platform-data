# Vai trò của Gradle, Maven và vòng đời xác minh dự án

Trong dự án Java, Gradle và Maven điều phối quá trình biến mã nguồn thành artifact có thể kiểm thử, đóng gói và triển khai. Chúng quản lý dependency, plugin, cấu hình compiler, test task, báo cáo coverage và các bước kiểm tra chất lượng. Nhờ một vòng đời build được khai báo rõ, cùng một lệnh có thể chạy trên máy lập trình viên và trong CI để tạo kết quả có thể lặp lại.

Trong continuous inspection, build tool là điểm nối giữa mã nguồn và các bằng chứng chất lượng. Một pipeline chỉ biên dịch thành công chưa chứng minh dự án đã được xác minh: unit test có thể chưa chạy, integration test có thể bị bỏ qua, coverage report có thể chưa được tạo và static analysis có thể chưa được thực thi. Nhóm cần hiểu lệnh nào chạy những bước nào, task hoặc goal nào được kích hoạt, artifact nào được sinh ra và điều kiện nào làm build thất bại.

Bài học này giải thích vai trò của Gradle và Maven, cách chúng tổ chức dependency và plugin, sự khác nhau giữa lifecycle theo phase và task graph, cách tích hợp test, coverage và static analysis, cùng cách chuẩn hóa vòng đời xác minh trong commit, pull request (PR) và CI.

## 1. Build tool giải quyết những việc gì?

Build tool tự động hóa các bước cần thiết để tạo và xác minh phần mềm. Với một dự án Java, các công việc thường gồm:

- Đọc cấu trúc source set và cấu hình dự án.
- Tải dependency và plugin từ repository.
- Biên dịch mã nguồn theo phiên bản Java đã chọn.
- Chạy unit test và integration test.
- Tạo JAR, WAR hoặc artifact khác.
- Sinh báo cáo test và coverage.
- Chạy kiểm tra style, bug pattern và security rule.
- Đóng gói artifact kèm metadata cần thiết.
- Xuất artifact vào local repository hoặc publish lên repository từ xa.

Build tool giúp nhóm định nghĩa những công việc này bằng cấu hình có thể review và lưu trong version control. Một developer mới có thể dùng wrapper để chạy đúng phiên bản build tool của repository thay vì tự cài một phiên bản tùy ý.

### 1.1. Phân biệt build với verification

**Build** thường bao gồm biên dịch và tạo artifact. **Verification** kiểm tra artifact và mã nguồn có đáp ứng các điều kiện chất lượng đã khai báo hay không.

Một lệnh compile có thể thành công dù test thất bại vì test chưa chạy. Một lệnh test có thể thành công nhưng không tạo coverage report. Một lệnh package có thể tạo JAR mà chưa chạy integration test hoặc static analysis.

Vì vậy, khi đọc pipeline, cần trả lời cụ thể:

1. Có biên dịch main source không?
2. Có biên dịch test source không?
3. Có chạy unit test không?
4. Có chạy integration test không?
5. Có sinh coverage report không?
6. Có kiểm tra ngưỡng coverage không?
7. Có chạy static analysis và các quality rule không?
8. Có tạo artifact cuối cùng không?
9. Có lưu report và artifact để review không?

Tên lệnh như build, verify hoặc check không tự bảo đảm mọi bước trên đã được cấu hình. Phải kiểm tra lifecycle, task graph và plugin thực tế của repository.

## 2. Gradle và Maven: hai cách tổ chức quá trình build

Gradle và Maven đều hỗ trợ dependency management, compilation, test, packaging và plugin. Điểm khác biệt lớn nằm ở cách mô hình hóa quy trình.

- Maven tổ chức công việc theo các **lifecycle** gồm những **phase** có thứ tự. Plugin goals được gắn vào phase để thực thi.
- Gradle tổ chức công việc thành **tasks** và xây dựng **task graph** theo quan hệ phụ thuộc. Các task có thể được cấu hình và kết nối linh hoạt.

| Khía cạnh | Maven | Gradle |
|---|---|---|
| Cấu hình chính | XML trong pom.xml | Groovy DSL hoặc Kotlin DSL |
| Mô hình thực thi | Lifecycle, phase và plugin goal | Task graph và task dependency |
| Quy ước | Cấu trúc và lifecycle chuẩn hóa mạnh | Quy ước kết hợp khả năng tùy biến |
| Dependency | Khai báo trong POM, scope | Configuration như implementation, testImplementation |
| Plugin | Plugin goal gắn vào phase | Plugin áp dụng task và convention |
| Multi-module | Parent POM và reactor | Root project và subprojects |
| Wrapper | Maven Wrapper | Gradle Wrapper |
| Phù hợp | Dự án cần convention rõ, POM chuẩn và hệ sinh thái Maven | Dự án cần task graph linh hoạt, build logic tùy chỉnh hoặc convention plugin |

Không có công cụ nào luôn tốt hơn. Chọn công cụ dựa trên cấu trúc dự án, hệ sinh thái hiện có, năng lực vận hành và nhu cầu build. Điều quan trọng là cấu hình phải minh bạch, tái lập và chạy được trong CI.

## 3. Maven lifecycle và các phase xác minh

Maven có các lifecycle độc lập, trong đó thường gặp nhất là default lifecycle, clean lifecycle và site lifecycle. Default lifecycle điều phối các bước từ xác thực dự án đến triển khai artifact.

Một số phase quan trọng:

| Phase | Vai trò thường gặp |
|---|---|
| validate | Kiểm tra cấu trúc và tính hợp lệ của dự án |
| initialize | Khởi tạo trạng thái build |
| generate-sources | Sinh mã nguồn nếu có |
| process-sources | Xử lý source trước compilation |
| compile | Biên dịch main source |
| process-classes | Xử lý bytecode sau compilation |
| generate-test-sources | Sinh test source nếu có |
| test-compile | Biên dịch test source |
| test | Chạy unit test qua plugin được cấu hình |
| prepare-package | Chuẩn bị trước khi đóng gói |
| package | Tạo JAR, WAR hoặc artifact tương ứng |
| pre-integration-test | Chuẩn bị môi trường integration test |
| integration-test | Chạy integration test nếu plugin được cấu hình |
| post-integration-test | Dọn hoặc kết thúc môi trường kiểm thử |
| verify | Chạy các kiểm tra bổ sung và xác minh artifact |
| install | Cài artifact vào local Maven repository |
| deploy | Đưa artifact lên repository từ xa |

Maven thực thi các phase theo thứ tự khi người dùng gọi một phase. Ví dụ, gọi verify sẽ chạy các phase trước đó trong default lifecycle cho đến verify. Gọi package không tự chạy các phase phía sau như integration-test và verify.

### 3.1. Maven goal và phase

Phase là điểm trong lifecycle. Goal là một thao tác cụ thể do plugin cung cấp. Một plugin goal có thể được gắn vào phase trong POM hoặc được gọi trực tiếp.

Ví dụ:
- Compiler plugin cung cấp goal biên dịch.
- Surefire plugin cung cấp goal chạy unit test.
- Failsafe plugin cung cấp goal chạy integration test.
- JaCoCo plugin cung cấp goal thu thập và tạo báo cáo coverage.
- Checkstyle hoặc SpotBugs plugin cung cấp goal phân tích mã.

Khi đọc POM, cần xem plugin goal được bind vào phase nào. Chỉ thấy plugin được khai báo chưa đủ để kết luận goal sẽ chạy trong mọi lệnh Maven.

### 3.2. Lệnh Maven thường dùng

~~~bash
./mvnw validate
./mvnw compile
./mvnw test
./mvnw package
./mvnw verify
./mvnw install
~~~

Ý nghĩa thực tế:

- validate chỉ chạy đến phase validate.
- compile chạy các phase trước đó và biên dịch main source.
- test chạy đến phase test, gồm compilation và unit test đã được bind.
- package chạy qua test rồi tạo artifact.
- verify chạy đến phase verify, phù hợp làm điểm kiểm tra tổng hợp nếu các plugin được cấu hình đúng.
- install tiếp tục đến install và đưa artifact vào local repository.

Trong CI kiểm tra PR, lệnh verify thường phù hợp hơn compile hoặc package vì nó có thể bao gồm các bước xác minh được bind trước phase verify. Tuy nhiên, nhóm phải xác nhận integration test, coverage và quality plugin thực sự được gắn vào lifecycle.

### 3.3. Clean lifecycle là độc lập

Maven clean là một lifecycle riêng. Lệnh clean xóa output build cũ, thường là thư mục target. Khi gọi:

~~~bash
./mvnw clean verify
~~~

Maven chạy clean lifecycle rồi chạy default lifecycle đến verify. Điều này giúp tránh dùng output cũ trong một lần xác minh sạch, nhưng làm tăng thời gian build so với incremental build.

Không phải mọi lần chạy local đều cần clean. Trong CI tạo workspace mới, output cũ thường không tồn tại; với cache hoặc workspace tái sử dụng, cần hiểu rõ cách cô lập artifact.

## 4. Maven Wrapper và cấu hình dự án

Maven Wrapper cho phép repository chỉ định phiên bản Maven mà dự án sử dụng. Developer và CI chạy wrapper thay vì phụ thuộc vào Maven cài toàn cục.

Các file thường gặp:
- mvnw và mvnw.cmd: script wrapper cho Unix-like và Windows.
- .mvn/wrapper/maven-wrapper.properties: thông tin phân phối Maven.
- pom.xml: cấu hình dự án, dependency và plugin.

Ví dụ lệnh:

~~~bash
./mvnw -B clean verify
~~~

Tùy repository, wrapper có thể tải Maven distribution trong lần chạy đầu. CI cần cache hợp lý và kiểm soát nguồn tải.

### 4.1. POM và dependency

Một POM có thể khai báo:
- Coordinates: groupId, artifactId, version.
- Packaging: jar, war hoặc loại khác.
- Properties như Java release.
- Dependencies và scopes.
- Dependency management.
- Build plugins.
- Profiles và repositories.

Ví dụ cấu hình rút gọn:

~~~xml
<project>
  <modelVersion>4.0.0</modelVersion>

  <groupId>com.example</groupId>
  <artifactId>order-service</artifactId>
  <version>1.0.0</version>

  <properties>
    <maven.compiler.release>21</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
  </properties>

  <dependencies>
    <dependency>
      <groupId>org.junit.jupiter</groupId>
      <artifactId>junit-jupiter</artifactId>
      <version>5.11.0</version>
      <scope>test</scope>
    </dependency>
  </dependencies>
</project>
~~~

Ví dụ minh họa cách khai báo, không phải khuyến nghị cố định phiên bản cho mọi dự án. Trong dự án thật, nên quản lý phiên bản dependency tập trung, xem xét cập nhật bảo mật và khóa dependency khi yêu cầu tái lập build.

### 4.2. Dependency scope

Các scope ảnh hưởng đến classpath và nơi dependency được dùng. Những scope thường gặp gồm:
- compile: dùng khi biên dịch và thường có mặt ở runtime.
- provided: cần khi compile nhưng runtime được môi trường cung cấp.
- runtime: cần khi chạy nhưng không cần để biên dịch main source.
- test: chỉ dùng cho compilation và thực thi test.
- system: dùng đường dẫn local cụ thể, thường khó tái lập và nên tránh nếu có lựa chọn khác.

Scope không chỉ là cách phân nhóm. Khai báo sai có thể khiến dependency thiếu ở runtime, vô tình đóng gói thư viện không cần thiết hoặc làm test compile được nhưng artifact không chạy.

## 5. Maven plugin cho test và integration test

Maven thường dùng Surefire để chạy unit test trong phase test và Failsafe để chạy integration test trong các phase integration-test và verify.

### 5.1. Surefire cho unit test

Surefire thực thi test class theo quy ước hoặc cấu hình provider. Cần kiểm tra:
- Pattern tên test được nhận diện.
- Test engine tương thích với JUnit/TestNG đang dùng.
- Test failure làm build thất bại.
- Test skip có được bật ngoài ý muốn không.
- Báo cáo XML và text được lưu để CI thu thập.

Một cấu hình plugin tối giản có thể như sau:

~~~xml
<plugin>
  <groupId>org.apache.maven.plugins</groupId>
  <artifactId>maven-surefire-plugin</artifactId>
  <version>3.5.2</version>
</plugin>
~~~

### 5.2. Failsafe cho integration test

Failsafe thường chạy integration test ở phase integration-test và đánh giá kết quả ở phase verify. Cách này cho phép thực hiện post-integration-test để dọn môi trường trước khi quyết định build thành công hay thất bại.

Ví dụ cấu hình:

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

Failsafe cần được cấu hình naming convention, test framework và môi trường phù hợp. Nếu nhóm chỉ gọi mvn test, integration test được bind ở phase integration-test sẽ không chạy.

### 5.3. Tránh bỏ qua test ngoài ý muốn

Các tùy chọn như skipTests hoặc maven.test.skip có thể bỏ qua một phần hoặc toàn bộ test compilation/execution tùy tùy chọn. Chúng có thể hữu ích trong một số tác vụ đóng gói có chủ đích, nhưng không nên xuất hiện trong lệnh quality gate của PR nếu không có lý do được phê duyệt.

CI nên ghi rõ test nào đã chạy, test nào bị skip và lý do. Một build xanh do test bị bỏ qua không phải bằng chứng test pass.

## 6. Gradle task graph và lifecycle

Gradle dùng task graph. Mỗi task đại diện một công việc; quan hệ dependsOn, finalizedBy và mustRunAfter ảnh hưởng đến cách các task được đưa vào và sắp xếp trong graph.

Các task thường gặp khi dùng Java plugin:

| Task | Vai trò thường gặp |
|---|---|
| clean | Xóa output build |
| compileJava | Biên dịch main Java source |
| processResources | Xử lý tài nguyên |
| classes | Tổng hợp các bước tạo main classes |
| compileTestJava | Biên dịch test source |
| test | Chạy unit test |
| check | Tổng hợp các tác vụ verification |
| jar | Tạo JAR |
| assemble | Tạo artifact của dự án |
| build | Tổng hợp assemble và check |

Java plugin cung cấp các task và convention này. Plugin khác có thể thêm task riêng hoặc gắn task vào check.

### 6.1. Task graph được tạo theo yêu cầu

Khi chạy:

~~~bash
./gradlew test
~~~

Gradle xây graph chứa test và các prerequisite cần thiết như compileTestJava, classes hoặc processTestResources. Nó không tự động chạy mọi task trong dự án.

Khi chạy:

~~~bash
./gradlew check
~~~

Gradle chạy các task verification được cấu hình làm dependency của check, thường bao gồm test và các kiểm tra do plugin khác thêm vào.

Khi chạy:

~~~bash
./gradlew build
~~~

Task build thường phụ thuộc vào assemble và check, nên vừa tạo artifact vừa chạy các bước verification được gắn trong graph.

Không nên giả định task check đã bao gồm coverage threshold hoặc mọi security scan. Cần xem plugin đã gắn task nào vào graph và kiểm tra graph thực tế.

### 6.2. Xem task graph

Một số lệnh hữu ích:

~~~bash
./gradlew tasks
./gradlew tasks --all
./gradlew test --dry-run
./gradlew check --dry-run
./gradlew build --dry-run
~~~

dry-run cho biết các task dự kiến được thực thi mà không chạy công việc thực tế. Có thể dùng để kiểm tra cấu hình, nhưng nó không chứng minh task sẽ pass hoặc report được sinh đúng.

### 6.3. Wrapper của Gradle

Gradle Wrapper gồm script và cấu hình phân phối, thường có:
- gradlew và gradlew.bat.
- gradle/wrapper/gradle-wrapper.properties.
- Wrapper JAR trong repository theo cấu hình dự án.

CI nên dùng wrapper để đảm bảo cùng phiên bản Gradle. Cần review thay đổi wrapper distribution URL, checksum verification nếu được cấu hình và phiên bản JDK tương thích.

## 7. Cấu hình Gradle cho Java và test

Ví dụ dưới đây dùng Kotlin DSL trong build.gradle.kts:

~~~kotlin
plugins {
    java
}

group = "com.example"
version = "1.0.0"

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(21))
    }
}

repositories {
    mavenCentral()
}

dependencies {
    testImplementation("org.junit.jupiter:junit-jupiter:5.11.0")
}

tasks.test {
    useJUnitPlatform()
}
~~~

Java toolchain giúp Gradle chọn JDK phù hợp theo cấu hình thay vì phụ thuộc hoàn toàn vào JDK mặc định trên máy. CI vẫn cần cung cấp hoặc cho phép Gradle tải toolchain theo chính sách mạng và cache của tổ chức.

### 7.1. Dependency configurations

Các configuration thường gặp:

- implementation: dependency cần cho implementation của module.
- api: dependency được công khai qua API của thư viện khi dùng Java Library plugin.
- compileOnly: cần khi compile nhưng không đưa vào runtime classpath.
- runtimeOnly: chỉ cần khi chạy.
- testImplementation: dependency cho test source.
- testRuntimeOnly: dependency chỉ cần lúc chạy test.

Dùng implementation thay vì api khi dependency không thuộc public API có thể giảm việc lan truyền dependency sang consumer. Đây là quyết định về encapsulation và build graph, không chỉ là tối ưu thời gian build.

### 7.2. Gradle integration test

Gradle không có một phase integration-test mặc định giống Maven Failsafe. Nhóm thường tạo source set và task riêng, sau đó gắn task vào check.

Ví dụ khái niệm với Kotlin DSL:

~~~kotlin
val integrationTest by sourceSets.creating {
    compileClasspath += sourceSets.main.get().output
    runtimeClasspath += sourceSets.main.get().output
}

configurations[integrationTest.implementationConfigurationName]
    .extendsFrom(configurations.testImplementation.get())

val integrationTestTask by tasks.registering(Test::class) {
    description = "Runs integration tests."
    group = LifecycleBasePlugin.VERIFICATION_GROUP
    testClassesDirs = integrationTest.output.classesDirs
    classpath = integrationTest.runtimeClasspath
    shouldRunAfter(tasks.test)
}

tasks.check {
    dependsOn(integrationTestTask)
}
~~~

Cấu hình thực tế có thể cần thêm dependency configuration, resource handling, test framework và môi trường chạy. Tên source set và task cần thống nhất với convention của repository.

Điểm quan trọng là integration test chỉ chạy trong check khi task được gắn đúng vào graph. Nếu task chỉ được khai báo mà không được yêu cầu hoặc phụ thuộc bởi task CI gọi, nó có thể không bao giờ thực thi.

## 8. Tích hợp coverage với Maven và Gradle

Coverage đo phần mã được thực thi trong test. JaCoCo là công cụ phổ biến trong hệ sinh thái Java để thu thập và báo cáo coverage. Cần phân biệt ba bước:

1. Agent hoặc instrumentation thu thập dữ liệu khi test chạy.
2. Report task/goal tạo báo cáo từ execution data.
3. Verification task/goal so sánh kết quả với ngưỡng chính sách.

Chỉ sinh report không có nghĩa quality gate đã kiểm tra ngưỡng.

### 8.1. JaCoCo trong Maven

JaCoCo Maven plugin thường dùng prepare-agent để cấu hình agent cho test process, report để sinh báo cáo và check để kiểm tra ngưỡng.

Ví dụ rút gọn:

~~~xml
<plugin>
  <groupId>org.jacoco</groupId>
  <artifactId>jacoco-maven-plugin</artifactId>
  <version>0.8.12</version>
  <executions>
    <execution>
      <goals>
        <goal>prepare-agent</goal>
      </goals>
    </execution>
    <execution>
      <id>report-and-check</id>
      <phase>verify</phase>
      <goals>
        <goal>report</goal>
        <goal>check</goal>
      </goals>
    </execution>
  </executions>
</plugin>
~~~

Ví dụ này minh họa vị trí gắn goal. Trong dự án thật cần cấu hình rule, bundle/package scope, counter, exclusion và ngưỡng phù hợp. Cũng cần xác nhận test provider và plugin tương thích với JDK đang dùng.

Nếu Failsafe chạy integration test riêng, cần cấu hình execution data và report sao cho dữ liệu từ các test process được hợp nhất đúng cách.

### 8.2. JaCoCo trong Gradle

Gradle có JaCoCo plugin. Ví dụ:

~~~kotlin
plugins {
    java
    jacoco
}

tasks.test {
    useJUnitPlatform()
    finalizedBy(tasks.jacocoTestReport)
}

tasks.jacocoTestReport {
    dependsOn(tasks.test)
    reports {
        xml.required.set(true)
        html.required.set(true)
    }
}

tasks.jacocoTestCoverageVerification {
    violationRules {
        rule {
            limit {
                counter = "LINE"
                value = "COVEREDRATIO"
                minimum = "0.80".toBigDecimal()
            }
        }
    }
}

tasks.check {
    dependsOn(tasks.jacocoTestCoverageVerification)
}
~~~

Cấu hình trên minh họa một ngưỡng line coverage 80%. Đây không phải mức chuẩn cho mọi dự án. Nhóm nên chọn phạm vi và ngưỡng theo rủi ro, baseline và chất lượng test. Nếu cần coverage mã mới, phải có cơ chế xác định diff hoặc phạm vi source phù hợp; báo cáo toàn repository không tự đại diện cho coverage của mã mới.

### 8.3. Báo cáo XML và artifact

CI thường cần XML để công cụ khác đọc và HTML để developer điều tra. Cần:
- Lưu đúng đường dẫn report.
- Thu thập report kể cả khi test thất bại nếu công cụ tạo được.
- Không nhầm report cũ trong workspace với report của commit hiện tại.
- Gắn report với commit SHA, build ID và tool version.
- Hợp nhất execution data từ nhiều test task nếu cấu hình yêu cầu.
- Giữ nguyên source path để dashboard ánh xạ đúng file.

Nếu coverage report không tồn tại, pipeline cần báo lỗi dữ liệu hoặc bước thu thập thất bại. Không được coi thiếu report là coverage đạt.

## 9. Tích hợp static analysis và quality rules

Build tool có thể điều phối nhiều analyzer. Tùy dự án, các bước thường gồm:

- Checkstyle: quy ước format và style.
- PMD: một số mẫu code có vấn đề hoặc khó bảo trì.
- SpotBugs: phân tích bytecode để tìm bug pattern.
- Error Prone: kiểm tra một số lỗi và cách dùng Java API ở compile time.
- JaCoCo: coverage.
- SCA: dependency và vulnerability analysis.
- SonarScanner hoặc plugin tích hợp nền tảng quality: tổng hợp rule, metric và quality gate.

### 9.1. Chọn đúng nơi chạy analyzer

Không phải mọi analyzer đều cần chạy trong cùng một phase hoặc task:
- Kiểm tra nhanh như format/lint có thể chạy sớm.
- Static analysis cần compile classpath có thể chạy sau compilation.
- Bytecode analysis chạy sau khi có class files.
- Coverage report cần test execution data.
- Integration scan có thể cần môi trường và artifact đã đóng gói.

Việc đặt sai thứ tự có thể khiến analyzer không có dữ liệu, chạy lại không cần thiết hoặc tạo báo cáo thiếu.

### 9.2. Fail build hay chỉ publish report?

Mỗi kiểm tra cần chính sách rõ:
- Blocker: làm build thất bại khi có vấn đề mới thuộc loại bắt buộc.
- Advisory: tạo report để nhóm theo dõi nhưng không chặn.
- Baseline: chỉ chặn finding mới hoặc phần thay đổi.
- Manual review: yêu cầu người có trách nhiệm xem xét.

Không nên mặc định mọi warning đều phải fail build. Cũng không nên chỉ publish report cho một vulnerability nghiêm trọng mà không có cơ chế gate phù hợp.

### 9.3. Giữ cấu hình quality trong version control

Profile, plugin version, threshold và exclusion cần được review như mã. Nếu cấu hình chỉ nằm trên máy hoặc UI bên ngoài mà không có lịch sử, kết quả build có thể thay đổi mà không ai biết lý do.

Nên ghi nhận:
- Analyzer và phiên bản.
- Rule set/profile revision.
- Plugin version.
- Scope và exclusions.
- Threshold.
- Đường dẫn report.
- Chính sách failure.
- Người sở hữu cấu hình.

## 10. Vòng đời xác minh chuẩn trong CI

Một pipeline Java có thể tổ chức thành các bước sau:

~~~mermaid
flowchart TD
    A[Checkout commit] --> B[Chọn JDK và build wrapper]
    B --> C[Resolve dependencies]
    C --> D[Compile main và test]
    D --> E[Unit tests]
    E --> F[Integration tests]
    F --> G[Coverage report và threshold]
    G --> H[Static analysis và dependency scan]
    H --> I[Quality gate]
    I --> J[Package artifact]
    J --> K[Publish reports và artifacts]
~~~

Đây là thứ tự khái niệm. Trong thực tế, một số bước có thể chạy song song hoặc được gắn vào phase/task khác. Ví dụ, Maven package xảy ra trước integration-test và verify trong default lifecycle, còn Gradle task graph có thể chạy compile, test và analyzer theo dependency đã khai báo.

Điều cần giữ là CI phải có một điểm xác minh cuối cùng mà tại đó các kiểm tra bắt buộc đã hoàn tất và kết quả được gắn với đúng revision.

### 10.1. Một lệnh CI thống nhất

Với Maven, có thể chọn:

~~~bash
./mvnw -B clean verify
~~~

Với Gradle, có thể chọn:

~~~bash
./gradlew --no-daemon clean check
~~~

Nếu CI cần artifact production, Gradle build thường bao gồm assemble và check; hoặc có thể chạy build trực tiếp. Maven verify tạo và xác minh artifact trong target nhưng chưa cài vào local repository hay deploy lên remote repository.

Lệnh cụ thể cần theo cấu hình dự án. Đừng đổi từ verify sang package hoặc từ check sang test chỉ để giảm thời gian mà không kiểm tra những bước chất lượng nào bị bỏ qua.

### 10.2. CI cần lưu bằng chứng

Một build xác minh nên lưu:
- Log của build tool.
- Test report và số test pass/fail/skip.
- Coverage XML/HTML.
- Static analysis report.
- Dependency/SCA report nếu có.
- Quality gate status và điều kiện không đạt.
- Artifact được tạo.
- Commit SHA, branch và build ID.
- JDK, build tool, plugin và profile version.

Nếu build thất bại giữa chừng, vẫn nên lưu các report đã được tạo để hỗ trợ điều tra.

## 11. Multi-module project

Dự án Java lớn thường chia thành nhiều module. Maven và Gradle đều hỗ trợ build nhiều module nhưng cách điều phối khác nhau.

### 11.1. Maven reactor

Maven dùng reactor để xây các module trong một dự án multi-module theo thứ tự dependency. Parent POM có thể quản lý phiên bản, plugin và dependency chung.

Các lệnh thường dùng:

~~~bash
./mvnw -pl orders -am verify
./mvnw -pl orders -DskipTests package
~~~

- -pl chọn project/module.
- -am cũng build các module mà module được chọn phụ thuộc vào.
- -DskipTests bỏ qua thực thi test theo cấu hình plugin thông dụng; cần xem xét kỹ khi dùng trong quality gate.

Cần tránh hiểu nhầm rằng build một module đơn lẻ sẽ luôn bao gồm mọi module consumer hoặc mọi integration test của hệ thống.

### 11.2. Gradle multi-project

Gradle dùng root project và subprojects, thường khai báo trong settings.gradle.kts hoặc settings.gradle. Task có path như:

~~~bash
./gradlew :orders:test
./gradlew :orders:check
./gradlew build
~~~

Task của module có thể phụ thuộc task ở module khác theo graph. Root task có thể tổng hợp các task con tùy cấu hình.

### 11.3. Coverage và quality gate trong multi-module

Cần xác định:
- Coverage tính theo từng module hay tổng hợp.
- Module nào thuộc gate bắt buộc.
- Test nào cần chạy khi module thay đổi.
- Report có hợp nhất đúng execution data không.
- Dependency graph có làm một module không được build trong CI không.
- Module generated hoặc integration fixture có bị tính nhầm vào scope không.

Tổng coverage toàn repository có thể che khuất một module mới có coverage thấp. Nên hiển thị cả kết quả theo module và tổng thể khi điều đó giúp quyết định.

## 12. Build reproducibility và dependency hygiene

Một kết quả inspection chỉ đáng tin nếu build có thể tái lập tương đối giữa máy developer và CI.

### 12.1. Khóa phiên bản và toolchain

Nên quản lý:
- Phiên bản Maven/Gradle qua wrapper.
- JDK qua toolchain hoặc cấu hình CI.
- Plugin version.
- Dependency version và dependency constraints.
- Lockfile hoặc dependency verification khi phù hợp.
- Repository và nguồn artifact được tin cậy.

Không dùng phiên bản plugin động như latest trong pipeline quan trọng nếu cần kết quả ổn định. Phiên bản động có thể làm build thay đổi dù commit không đổi.

### 12.2. Dependency locking và verification

Gradle hỗ trợ dependency locking và dependency verification. Maven có dependency management và các cách kiểm soát dependency thông qua POM, repository policy và plugin phù hợp. Cách triển khai cụ thể tùy công cụ và tổ chức.

Mục tiêu:
- Biết chính xác dependency nào được resolve.
- Phát hiện thay đổi artifact ngoài dự kiến.
- Giảm rủi ro dependency bị thay thế.
- Giữ khả năng tái tạo build khi điều tra sự cố.

### 12.3. Cache không được làm sai kết quả

Build cache và dependency cache giúp tăng tốc nhưng cần key và invalidation đúng. Nếu cache không phản ánh input của task, build có thể tái sử dụng output cũ.

Khi CI báo kết quả khác thường:
- Thử build sạch trong workspace mới.
- Kiểm tra cache key và input/output declaration.
- Xác nhận report thuộc đúng commit.
- So sánh với một lần chạy không dùng cache nếu có bằng chứng nghi ngờ.

Không nên tắt toàn bộ cache lâu dài chỉ vì một lần build lỗi; hãy tìm nguyên nhân và giữ lại tối ưu có thể kiểm chứng.

## 13. Xử lý lỗi và đọc kết quả build

Khi build thất bại, cần xác định failure thuộc bước nào thay vì chỉ nhìn dòng cuối.

| Dấu hiệu | Nguyên nhân có thể | Cách điều tra |
|---|---|---|
| Dependency resolution failed | Repository, credential, version hoặc network | Kiểm tra repository và dependency coordinates |
| Compilation failed | JDK/API/type error hoặc source compatibility | Đọc compiler diagnostics và toolchain |
| Test failed | Regression hoặc môi trường test | Xem test report, stack trace và fixture |
| No tests found | Pattern, source set hoặc test engine sai | Kiểm tra discovery configuration |
| Coverage report missing | Agent/report task không chạy hoặc sai path | Kiểm tra execution data và task/goal binding |
| Coverage threshold failed | Coverage thực tế dưới chính sách | Xem report, scope và rule threshold |
| Static analysis failed | Finding gate hoặc analyzer error | Phân biệt violation với lỗi hạ tầng |
| Integration test timeout | Service phụ thuộc hoặc môi trường chưa sẵn sàng | Xem setup, health check và log |
| Packaging failed | Resource, manifest hoặc plugin configuration | Kiểm tra phase/task và output |
| Build xanh nhưng thiếu report | Verification task không nằm trong lifecycle/graph | Kiểm tra lệnh CI và task/goal dependency |

Một lỗi analyzer có thể là lỗi kỹ thuật của công cụ, không phải finding chất lượng mã. CI nên phân biệt:
- Quality violation: mã không đáp ứng rule.
- Test failure: hành vi không đúng.
- Infrastructure/tool failure: analyzer hoặc môi trường không thể hoàn thành.
- Missing evidence: report bắt buộc không được tạo.

Không nên map tất cả các trường hợp thành PASSED. Cũng không nên mô tả lỗi hạ tầng như thể mã chắc chắn vi phạm quality rule.

## 14. Tối ưu thời gian build mà vẫn giữ độ tin cậy

CI nhanh giúp feedback sớm, nhưng bỏ kiểm tra bắt buộc sẽ làm kết quả kém tin cậy.

Có thể tối ưu bằng cách:
- Dùng wrapper và cache dependency.
- Chạy task độc lập song song khi an toàn.
- Chia unit test nhanh và integration test tốn thời gian.
- Chỉ chạy test liên quan cho feedback cục bộ, nhưng giữ full verification ở điểm gate phù hợp.
- Dùng build cache với input/output declaration chính xác.
- Tránh resolve dependency không cần thiết.
- Dùng test fixture và môi trường dùng chung có kiểm soát.
- Phân tích diff cho PR nếu công cụ hỗ trợ mà vẫn giữ scan toàn repository theo lịch.

### 14.1. Fast feedback và full verification

Một chiến lược có thể gồm:

| Thời điểm | Kiểm tra |
|---|---|
| Local khi sửa | Compile/test mục tiêu, lint nhanh |
| Commit hoặc pre-push | Unit test và static check nhanh |
| PR | Full unit test, integration test cần thiết, coverage và quality gate |
| Main branch/nightly | Full repository analysis, security/dependency scan sâu và báo cáo xu hướng |
| Release | Full verification, artifact integrity và kiểm tra tương thích |

Cấu trúc này cần phù hợp với rủi ro dự án. Một thay đổi trong authentication hoặc payment có thể cần test tích hợp ngay trên PR, không chờ nightly.

## 15. Ví dụ cấu hình một vòng xác minh Maven

Một POM thực tế có thể phối hợp compiler, Surefire, Failsafe, JaCoCo và Checkstyle. Ví dụ khái niệm dưới đây chỉ thể hiện vị trí plugin và phase; cần điều chỉnh phiên bản, rule và threshold theo repository.

~~~xml
<build>
  <plugins>
    <plugin>
      <groupId>org.apache.maven.plugins</groupId>
      <artifactId>maven-compiler-plugin</artifactId>
      <version>3.13.0</version>
      <configuration>
        <release>21</release>
      </configuration>
    </plugin>

    <plugin>
      <groupId>org.apache.maven.plugins</groupId>
      <artifactId>maven-surefire-plugin</artifactId>
      <version>3.5.2</version>
    </plugin>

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

    <plugin>
      <groupId>org.jacoco</groupId>
      <artifactId>jacoco-maven-plugin</artifactId>
      <version>0.8.12</version>
      <executions>
        <execution>
          <goals>
            <goal>prepare-agent</goal>
          </goals>
        </execution>
        <execution>
          <id>coverage-report</id>
          <phase>verify</phase>
          <goals>
            <goal>report</goal>
            <goal>check</goal>
          </goals>
        </execution>
      </executions>
    </plugin>
  </plugins>
</build>
~~~

Để đây thực sự là vòng xác minh, nhóm còn phải:
- Cấu hình test naming và test engine.
- Cấu hình Failsafe chọn integration test đúng.
- Thiết lập JaCoCo rule và phạm vi.
- Thêm static analysis plugin hoặc gọi scanner ở bước phù hợp.
- Thu thập report trong CI.
- Kiểm tra lệnh CI gọi verify thay vì chỉ compile hoặc package.

## 16. Ví dụ cấu hình một vòng xác minh Gradle

Ví dụ Kotlin DSL kết hợp Java, JaCoCo và Checkstyle:

~~~kotlin
plugins {
    java
    jacoco
    checkstyle
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(21))
    }
}

dependencies {
    testImplementation("org.junit.jupiter:junit-jupiter:5.11.0")
}

tasks.test {
    useJUnitPlatform()
    finalizedBy(tasks.jacocoTestReport)
}

tasks.jacocoTestReport {
    dependsOn(tasks.test)
    reports {
        xml.required.set(true)
        html.required.set(true)
    }
}

tasks.jacocoTestCoverageVerification {
    violationRules {
        rule {
            limit {
                counter = "LINE"
                value = "COVEREDRATIO"
                minimum = "0.80".toBigDecimal()
            }
        }
    }
}

tasks.check {
    dependsOn(tasks.jacocoTestCoverageVerification)
}
~~~

Khi chạy check, Gradle sẽ đưa test, Checkstyle và coverage verification vào graph theo các dependency đã cấu hình. Cần xem task graph thực tế nếu repository có custom source set, nhiều test task hoặc plugin khác.

Để thêm integration test, cần khai báo source set/task riêng và gắn vào check như đã trình bày. Không nên cho rằng Java plugin tự tạo integration test task.

## 17. Review build configuration như một phần của code review

Thay đổi POM, build.gradle hoặc settings file có thể thay đổi chất lượng kiểm tra của toàn repository. Reviewer nên xem:

- Có đổi JDK, compiler release hoặc toolchain không?
- Có thêm, bỏ hoặc nâng plugin không?
- Có thay dependency scope hoặc version không?
- Có bỏ qua test hoặc tắt rule không?
- Coverage threshold có bị giảm hoặc exclusion mở rộng không?
- Integration test có còn nằm trong verify/check không?
- Report path có đổi làm CI không thu được dữ liệu không?
- Multi-module dependency graph có thay đổi không?
- Build có còn chạy bằng wrapper trong môi trường sạch không?

Một thay đổi build script có thể khiến quality gate xanh hơn chỉ vì một task không còn được thực thi. Vì vậy, cần xem diff cấu hình cùng với output task graph và report.

## 18. Các lỗi thường gặp khi tích hợp Gradle/Maven

| Lỗi | Hậu quả | Cách cải thiện |
|---|---|---|
| Chỉ chạy compile | Không có bằng chứng test | Dùng phase/task verification phù hợp |
| Gọi Maven package và nghĩ integration test đã chạy | Failsafe thường chạy ở phase sau package | Gọi verify và kiểm tra binding |
| Khai báo Gradle integrationTest nhưng không gắn vào check | Task không chạy trong CI | Thêm dependency và xác minh task graph |
| Chỉ tạo JaCoCo report | Không kiểm tra threshold | Cấu hình check/verification goal |
| Bỏ qua test để build nhanh | Gate không phản ánh test | Tách fast feedback khỏi required verification |
| Dùng plugin version động | Kết quả thay đổi ngoài commit | Pin phiên bản plugin |
| Dùng JDK local tùy ý | Khác biệt giữa local và CI | Dùng wrapper và toolchain |
| Không lưu XML report | Dashboard không nhận dữ liệu | Cấu hình report và artifact path |
| Report cũ được dùng lại | Kết quả không thuộc commit hiện tại | Làm sạch hoặc gắn report với build ID |
| Exclude quá rộng | Coverage/analysis đẹp giả tạo | Review exclusion và lưu lý do |
| Coi analyzer error là quality pass | Thiếu bằng chứng nhưng gate xanh | Phân biệt tool failure và quality result |
| Chỉ nhìn root summary | Module yếu bị che | Hiển thị report theo module |

## 19. Checklist vòng đời xác minh dự án Java

- [ ] Dự án dùng Gradle Wrapper hoặc Maven Wrapper được lưu trong repository.
- [ ] Phiên bản build tool và JDK được xác định rõ.
- [ ] Compiler release/toolchain phù hợp với môi trường CI.
- [ ] Dependency và plugin version được quản lý có chủ đích.
- [ ] Repository và nguồn artifact được kiểm soát.
- [ ] Unit test được phát hiện và chạy trong lệnh verification.
- [ ] Integration test được cấu hình và thực sự nằm trong lifecycle/task graph.
- [ ] Test skip có chính sách và không được bật ngoài ý muốn.
- [ ] JaCoCo thu thập dữ liệu từ đúng test process.
- [ ] Coverage report được tạo và lưu ở định dạng CI cần.
- [ ] Coverage threshold được kiểm tra riêng với report generation.
- [ ] Static analysis chạy sau khi có input cần thiết.
- [ ] Rule, profile, threshold và exclusion được version hóa.
- [ ] Quality gate phân biệt violation, test failure, tool failure và missing evidence.
- [ ] Multi-module report có cả phạm vi từng module và tổng hợp phù hợp.
- [ ] CI chạy lệnh verify/check/build đã được thống nhất.
- [ ] Log, test report, coverage, analysis report và artifact gắn với đúng commit.
- [ ] Build configuration được review như mã nguồn.
- [ ] Cache không làm tái sử dụng output sai revision.
- [ ] Một lần build sạch có thể tái lập kết quả trong môi trường CI.

Gradle và Maven cung cấp hai mô hình điều phối build khác nhau: Maven dùng lifecycle và phase, còn Gradle dùng task graph. Hiểu mô hình đó giúp nhóm biết chính xác lệnh CI đang thực thi điều gì, test nào đã chạy, coverage được tạo và kiểm tra ra sao, analyzer nào tham gia quality gate và artifact nào được xác minh. Khi dùng wrapper, cố định toolchain và plugin, gắn các bước verification đúng vào lifecycle/task graph và lưu report theo commit, nhóm có thể biến mỗi lần build thành một vòng kiểm tra chất lượng có thể lặp lại và truy nguyên.

