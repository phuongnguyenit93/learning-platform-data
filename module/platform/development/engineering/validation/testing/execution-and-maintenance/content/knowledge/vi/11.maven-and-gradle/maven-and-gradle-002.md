# Maven Surefire, Failsafe và vòng đời unit test, integration test

Trong một dự án Java, unit test và integration test kiểm tra những phạm vi khác nhau nên cần được tổ chức ở những thời điểm phù hợp trong quy trình build. Maven cung cấp hai plugin thường dùng cho việc này: **Maven Surefire** thực thi test trong phase test, còn **Maven Failsafe** thực thi integration test ở phase integration-test và tổng hợp kết quả ở verify.

Sự phân chia này giúp pipeline chạy unit test sớm để phản hồi nhanh, sau đó khởi động các dependency cần thiết, chạy integration test và thu dọn môi trường trước khi quyết định build có thành công hay không. Nếu gọi nhầm phase hoặc đặt sai tên test, pipeline có thể bỏ qua integration test mà vẫn trả về mã thành công.

Gradle cũng hỗ trợ cùng mục tiêu nhưng dùng mô hình task và source set riêng, không sử dụng Surefire hoặc Failsafe. Bài viết trình bày cách tổ chức hai loại test trong Maven, cách đối chiếu với Gradle và các điểm cần kiểm soát để kết quả có thể tái lập, truy vết và bảo trì trong CI/CD.

## 1. Phân biệt unit test và integration test

Unit test kiểm tra một đơn vị nhỏ của chương trình, thường là một class hoặc một hàm, trong điều kiện dependency được kiểm soát. Test thường chạy nhanh, không cần database, network hoặc dịch vụ bên ngoài. Dependency có thể được thay bằng mock, stub hoặc fake.

Integration test kiểm tra cách nhiều thành phần làm việc cùng nhau qua ranh giới thực tế hơn, chẳng hạn:

- Repository tương tác với database.
- Service gọi HTTP API hoặc message broker.
- Ứng dụng đọc cấu hình và khởi tạo dependency.
- Nhiều module phối hợp trong một luồng nghiệp vụ.
- Ứng dụng khởi động trong môi trường gần với môi trường triển khai.

Không phải cứ dùng database là integration test, cũng không phải mọi test có mock đều là unit test. Cách phân loại nên dựa trên ranh giới mà test muốn xác minh và dependency thực sự được sử dụng.

| Tiêu chí | Unit test | Integration test |
|---|---|---|
| Phạm vi | Một đơn vị logic nhỏ. | Tương tác giữa nhiều thành phần hoặc dịch vụ. |
| Dependency | Thường được thay bằng mock, stub hoặc fake. | Dùng dependency thật hoặc môi trường tích hợp được kiểm soát. |
| Thời gian | Thường ngắn. | Thường dài hơn do khởi tạo và I/O. |
| Dữ liệu | Nhỏ, tạo trong bộ nhớ hoặc fixture tối thiểu. | Cần schema, seed, namespace hoặc dữ liệu tích hợp. |
| Môi trường | Ít phụ thuộc môi trường ngoài. | Cần endpoint, database, container hoặc dịch vụ. |
| Mục tiêu | Xác minh logic cục bộ. | Xác minh hợp đồng và tương tác giữa các thành phần. |
| Vị trí trong pipeline | Chạy sớm ở mỗi thay đổi. | Chạy sau khi unit test và môi trường cần thiết đã sẵn sàng. |

Một test nên có mục tiêu rõ. Nếu test được gọi là integration test nhưng mọi dependency đều bị mock, nó có thể chưa xác minh tích hợp thật. Ngược lại, unit test không nên khởi động cả stack dịch vụ nếu logic cần kiểm tra có thể được cô lập.

## 2. Maven lifecycle và vị trí của các plugin

Maven thực thi build theo các lifecycle. Với dự án Java dùng packaging thông thường, default lifecycle có các phase quan trọng như sau:

~~~text
validate
   |
   v
compile
   |
   v
test-compile
   |
   v
test
   |   Maven Surefire
   v
package
   |
   v
pre-integration-test
   |   Khởi động môi trường tích hợp
   v
integration-test
   |   Maven Failsafe: chạy integration test
   v
post-integration-test
   |   Thu thập bằng chứng, dừng môi trường
   v
verify
       Maven Failsafe: kiểm tra kết quả integration test
   |
   v
install
   |
   v
deploy
~~~

Mỗi phase được gọi sẽ kéo theo các phase đứng trước nó trong cùng lifecycle. Ví dụ, lệnh **mvn verify** chạy từ các phase đầu cho tới verify. Do đó, lệnh này có thể chạy compile, test-compile, unit test, package, integration test, cleanup và xác minh kết quả.

### 2.1. Surefire gắn với phase test

Maven Surefire Plugin thực thi unit test ở phase **test**. Với dự án Java dùng lifecycle mặc định, Surefire thường được gọi thông qua binding của Maven cho phase này.

Khi chạy:

~~~bash
mvn test
~~~

Maven thực hiện các phase trước đó, biên dịch mã nguồn và test source, rồi gọi Surefire để chạy test được phát hiện. Lệnh này không tự chạy Failsafe integration test được cấu hình ở phase integration-test.

### 2.2. Failsafe gắn với integration-test và verify

Maven Failsafe Plugin thường được cấu hình với hai goal:

- **failsafe:integration-test**: phát hiện và thực thi integration test.
- **failsafe:verify**: đọc kết quả đã ghi nhận và làm build thất bại nếu có integration test không đạt.

Failsafe tách việc thực thi test khỏi việc quyết định build thất bại. Cách này cho Maven cơ hội tiếp tục tới post-integration-test để dừng dịch vụ, giải phóng container hoặc thu thập artifact trước khi verify kết luận.

### 2.3. Vì sao cần chạy verify?

Nếu chỉ gọi:

~~~bash
mvn integration-test
~~~

Maven dừng ở phase integration-test. Phase post-integration-test và verify chưa được chạy. Điều này có thể khiến cleanup không diễn ra và kết quả Failsafe chưa được tổng hợp thành trạng thái build cuối cùng.

Trong CI, khi muốn chạy đầy đủ integration test đã cấu hình, thường dùng:

~~~bash
mvn clean verify
~~~

Lệnh này chạy qua cả post-integration-test và verify. Không nên thay bằng mvn integration-test rồi kết luận pipeline đã kiểm tra đầy đủ.

## 3. Maven Surefire: thực thi unit test

Surefire chịu trách nhiệm tìm và chạy test thuộc phạm vi của module Maven. Nó tích hợp với các test provider như JUnit Platform, JUnit 4 hoặc TestNG tùy dependency và phiên bản plugin.

### 3.1. Quy ước đặt tên test mặc định

Surefire có các quy ước discovery mặc định phổ biến cho class test, chẳng hạn:

- Test*.java
- *Test.java
- *Tests.java
- *TestCase.java

Ví dụ:

~~~text
src/test/java/
  com/example/
    PriceCalculatorTest.java
    CustomerValidatorTest.java
    TestAddressParser.java
~~~

Tên file là một phần quan trọng của discovery. Một class test có annotation hợp lệ nhưng không khớp include pattern hoặc nằm ngoài test source set vẫn có thể không được chạy.

Có thể cấu hình include/exclude riêng trong plugin. Khi thay đổi quy ước, kiểm tra report để xác nhận số test được phát hiện thay vì chỉ dựa vào mã thoát của Maven.

### 3.2. Khai báo JUnit Jupiter

Ví dụ dependency trong pom.xml:

~~~xml
<properties>
    <junit.version>PINNED_JUNIT_VERSION</junit.version>
    <maven.test.plugin.version>PINNED_MAVEN_TEST_PLUGIN_VERSION</maven.test.plugin.version>
</properties>

<dependencies>
    <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter</artifactId>
        <version>${junit.version}</version>
        <scope>test</scope>
    </dependency>
</dependencies>
~~~

Các property PINNED_JUNIT_VERSION và PINNED_MAVEN_TEST_PLUGIN_VERSION là chỗ giữ chỗ trong ví dụ. Dự án cần thay bằng phiên bản cụ thể đã được phê duyệt trong parent POM hoặc properties của dự án. Không nên để build phụ thuộc vào phiên bản plugin ngầm do môi trường cung cấp.

Với JUnit Jupiter, dùng Surefire phiên bản tương thích với JUnit Platform. Trong cấu hình hiện đại, plugin có thể tự chọn provider phù hợp từ dependency. Chỉ thêm provider riêng khi tài liệu của phiên bản plugin đang dùng yêu cầu.

### 3.3. Cấu hình plugin rõ ràng

Ví dụ cấu hình Surefire:

~~~xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-surefire-plugin</artifactId>
            <version>${maven.test.plugin.version}</version>
            <configuration>
                <failIfNoTests>true</failIfNoTests>
            </configuration>
        </plugin>
    </plugins>
</build>
~~~

failIfNoTests hữu ích khi module được kỳ vọng phải có unit test. Với aggregator POM hoặc module chỉ chứa tài nguyên, bật tùy chọn này một cách máy móc có thể làm build thất bại dù module đó không có test theo thiết kế. Cần đặt theo vai trò của từng module.

### 3.4. Báo cáo Surefire

Surefire thường ghi báo cáo dưới:

~~~text
target/surefire-reports/
~~~

Các file thường gặp gồm XML report cho từng class và file text tóm tắt. Báo cáo cho biết test nào chạy, test nào Pass/Fail/Error/Skipped, thời lượng và thông tin exception.

CI nên lưu thư mục report như artifact, kể cả khi test thất bại. Khi không có report, cần xác định Surefire có được gọi không, test discovery có tìm thấy test không, hay quá trình bị dừng trước khi ghi kết quả.

## 4. Maven Failsafe: thực thi integration test

Failsafe được thiết kế để chạy integration test trong lifecycle của Maven. Điểm khác biệt quan trọng là goal thực thi test không lập tức làm build dừng chỉ vì test thất bại; goal verify mới quyết định kết quả cuối cùng.

### 4.1. Quy ước đặt tên integration test

Failsafe có quy ước discovery mặc định phổ biến:

- IT*.java
- *IT.java
- *ITCase.java

Ví dụ:

~~~text
src/test/java/
  com/example/
    CustomerRepositoryIT.java
    CheckoutFlowIT.java
    ITApplicationStartup.java
~~~

Tách tên unit test và integration test giúp Surefire và Failsafe không chạy trùng cùng một class ngoài ý muốn. Một class tên CheckoutFlowIT thường không khớp các pattern unit test mặc định của Surefire nhưng khớp pattern của Failsafe.

Nếu dự án dùng quy ước khác, khai báo include/exclude rõ ràng và kiểm tra cả hai report directory.

### 4.2. Khai báo hai goal của Failsafe

Ví dụ cấu hình:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-failsafe-plugin</artifactId>
    <version>${maven.test.plugin.version}</version>
    <executions>
        <execution>
            <goals>
                <goal>integration-test</goal>
                <goal>verify</goal>
            </goals>
        </execution>
    </executions>
    <configuration>
        <failIfNoTests>true</failIfNoTests>
    </configuration>
</plugin>
~~~

Ví dụ dùng chung một property để hai plugin Surefire và Failsafe được quản lý cùng phiên bản. Dự án có thể dùng hai property riêng nếu cần nâng cấp hoặc kiểm soát chúng độc lập. Hãy đặt plugin version cụ thể trong parent POM hoặc pluginManagement để các module dùng cấu hình nhất quán.

integration-test chạy test và lưu kết quả. verify kiểm tra kết quả đó. Cần cấu hình cả hai goal; chỉ khai báo goal integration-test sẽ không tạo bước tổng hợp kết quả cuối cùng theo quy trình mong đợi.

### 4.3. Cấu hình môi trường trước và sau integration test

Maven có các phase dành riêng cho integration test:

- **pre-integration-test**: khởi động server, container, database hoặc dependency.
- **integration-test**: chạy Failsafe.
- **post-integration-test**: thu thập log/trace, dừng dịch vụ và cleanup.
- **verify**: Failsafe kiểm tra kết quả và quyết định build có đạt hay không.

Ví dụ, một plugin quản lý container có thể được bind để start ở pre-integration-test và stop ở post-integration-test. Cần xác minh thứ tự goal và ownership của resource để teardown chỉ dừng tài nguyên do build hiện tại tạo.

Không đặt toàn bộ cleanup trong một lệnh shell cuối pipeline nếu Maven có thể quản lý nó trong lifecycle. Khi Maven chạy đầy đủ tới verify, các phase cleanup được thực hiện theo thứ tự lifecycle. Dù vậy, vẫn nên có cleanup dự phòng cho trường hợp process hoặc runner bị kill đột ngột.

### 4.4. Vì sao Failsafe trì hoãn build failure?

Giả sử một integration test thất bại khi container database đang chạy. Nếu build dừng ngay ở integration-test, các goal post-integration-test có thể không được thực hiện. Container và dữ liệu test có thể còn tồn tại.

Failsafe ghi nhận lỗi trong quá trình thực thi, cho Maven tiếp tục qua post-integration-test, rồi mới làm build thất bại ở verify. Nhờ vậy, cleanup có cơ hội hoàn tất và báo cáo vẫn được giữ lại.

Cơ chế này không bảo đảm cleanup trong mọi tình huống. Nếu JVM crash, máy runner mất kết nối hoặc tiến trình bị kill, các callback trong lifecycle có thể không chạy. Resource bên ngoài vẫn cần tag theo run ID và cleanup job có kiểm soát.

### 4.5. Báo cáo Failsafe

Failsafe thường ghi báo cáo dưới:

~~~text
target/failsafe-reports/
~~~

Báo cáo cần được lưu cùng Surefire reports để người vận hành phân biệt lỗi unit test và integration test. File summary cũng hữu ích khi điều tra vì sao goal verify làm build thất bại.

## 5. Ví dụ POM tổ chức hai nhóm test

Một POM có thể quản lý phiên bản và hai plugin riêng. Ví dụ rút gọn:

~~~xml
<properties>
    <junit.version>PINNED_JUNIT_VERSION</junit.version>
    <maven.test.plugin.version>PINNED_MAVEN_TEST_PLUGIN_VERSION</maven.test.plugin.version>
</properties>

<dependencies>
    <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter</artifactId>
        <version>${junit.version}</version>
        <scope>test</scope>
    </dependency>
</dependencies>

<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-surefire-plugin</artifactId>
            <version>${maven.test.plugin.version}</version>
            <configuration>
                <failIfNoTests>true</failIfNoTests>
            </configuration>
        </plugin>

        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-failsafe-plugin</artifactId>
            <version>${maven.test.plugin.version}</version>
            <executions>
                <execution>
                    <goals>
                        <goal>integration-test</goal>
                        <goal>verify</goal>
                    </goals>
                </execution>
            </executions>
        </plugin>
    </plugins>
</build>
~~~

Trong ví dụ, unit test theo quy ước Surefire chạy ở phase test; integration test theo quy ước Failsafe chạy ở integration-test và được xác minh ở verify. Các property giữ chỗ cần được thay bằng phiên bản cụ thể đã được dự án kiểm tra.

Nếu muốn quản lý việc khởi động môi trường, thêm plugin hoặc execution tương ứng vào pre-integration-test và post-integration-test. Không để integration test tự phụ thuộc vào một server đang chạy trên máy kỹ sư mà pipeline không khởi tạo.

### 5.1. Tách include/exclude khi cần

Nếu dự án có naming convention đặc biệt, cấu hình include riêng cho Surefire:

~~~xml
<configuration>
    <includes>
        <include>**/*UnitTest.java</include>
    </includes>
</configuration>
~~~

Với Failsafe, có thể dùng pattern tương ứng cho integration test. Không cấu hình cùng một class để chạy ở cả hai plugin nếu điều đó không có chủ đích.

Khi thay include/exclude, xác minh số test thực tế được phát hiện. Một cấu hình sai có thể khiến build xanh vì không có test nào chạy.

## 6. Các lệnh Maven và kết quả mong đợi

Các lệnh khác nhau dừng ở phase khác nhau, do đó chạy những nhóm test khác nhau.

| Lệnh | Surefire unit test | Failsafe integration test | Cleanup post-integration-test | Failsafe verify |
|---|---|---|---|---|
| mvn test | Có | Không | Không | Không |
| mvn package | Có | Không | Không | Không |
| mvn integration-test | Có | Có | Không | Không |
| mvn verify | Có | Có | Có | Có |
| mvn clean verify | Có | Có | Có | Có, sau khi clean |

Bảng mô tả lifecycle mặc định khi plugin và execution đã được cấu hình đúng. Profile, skip property hoặc cấu hình module có thể thay đổi kết quả thực tế.

### 6.1. Chạy nhanh unit test

~~~bash
mvn -Dtest=PriceCalculatorTest test
~~~

-Dtest là cách chọn test theo cơ chế của Surefire. Lệnh này phù hợp để chạy nhanh một class hoặc pattern unit test trong lúc phát triển.

### 6.2. Chạy integration test theo filter

~~~bash
mvn -Dit.test=CheckoutFlowIT verify
~~~

-Dit.test là property chọn test của Failsafe. Khi dùng filter integration test, vẫn gọi verify để Failsafe tổng hợp kết quả và lifecycle cleanup được thực hiện.

Cú pháp filter có thể nhận class hoặc pattern theo phiên bản plugin. Kiểm tra tài liệu của phiên bản đã pin nếu cần chọn method, nhiều class hoặc wildcard.

### 6.3. Chạy toàn bộ bộ kiểm thử

~~~bash
mvn clean verify
~~~

Đây thường là lệnh phù hợp cho CI khi mục tiêu là compile, chạy unit test, chạy integration test đã cấu hình, thực hiện cleanup và xác minh kết quả cuối.

### 6.4. Các tùy chọn skip cần kiểm soát

Một số property thường gặp:

- **-DskipTests**: bỏ qua thực thi test theo hỗ trợ của plugin; thông thường phần biên dịch test vẫn diễn ra.
- **-Dmaven.test.skip=true**: bỏ qua cả biên dịch test và thực thi test ở các plugin hỗ trợ property này.
- **-DskipITs**: bỏ qua integration test của Failsafe theo property tương ứng.

Các property này hữu ích cho tác vụ build đặc biệt, nhưng không nên dùng trong quality gate mà không ghi rõ test nào đã bị bỏ qua. Build thành công khi test bị skip không có nghĩa chất lượng đã được xác minh.

## 7. Phân tách test source và test data

Maven Java project thường đặt unit test và integration test trong cùng src/test/java, phân biệt bằng tên class. Cách này đơn giản nhưng có thể làm chung dependency và resource. Dự án lớn có thể chọn source set hoặc module riêng để tách rõ hơn.

Một cấu trúc cơ bản:

~~~text
src/
  main/
    java/
    resources/
  test/
    java/
      com/example/
        PriceCalculatorTest.java
        CheckoutFlowIT.java
    resources/
      fixtures/
      application-test.yml
~~~

Nếu integration test cần tài nguyên nặng hoặc dependency riêng, có thể tách thành module Maven hoặc cấu hình test source riêng bằng plugin. Cần cân nhắc:

- Unit test không nên phụ thuộc container hoặc credential chỉ dành cho integration test.
- Integration test cần fixture, schema và seed có revision.
- Dữ liệu phải được cô lập theo run hoặc test khi chạy song song.
- Artifact cần liên kết với test report và run ID.
- Cleanup phải có ownership và retention rõ ràng.

Tách source không tự động tạo isolation. Vẫn cần cấu hình đúng plugin, classpath, dependency và lifecycle.

## 8. Gradle: mô hình task tương đương

Gradle không sử dụng Maven Surefire hoặc Failsafe. Với Java plugin, Gradle cung cấp task test thuộc loại Test để chạy unit test. Task check là lifecycle task kiểm tra và mặc định phụ thuộc vào test.

Đối với integration test, nhóm thường tạo source set riêng và task integrationTest. Task này cũng dùng loại Test, nhưng có classpath và test classes riêng.

### 8.1. Cấu trúc source set

Một cấu trúc thường dùng:

~~~text
src/
  main/java/
  test/java/
  integrationTest/java/
  integrationTest/resources/
~~~

test chứa unit test; integrationTest chứa các test cần dependency tích hợp. Có thể tạo configuration riêng cho dependency integration test hoặc kế thừa dependency cần thiết từ test configuration.

### 8.2. Ví dụ Gradle Groovy DSL

Ví dụ trong build.gradle:

~~~groovy
plugins {
    id 'java'
}

dependencies {
    testImplementation 'org.junit.jupiter:junit-jupiter:PINNED_JUNIT_VERSION'
}

tasks.named('test', Test) {
    useJUnitPlatform()
}

sourceSets {
    integrationTest {
        compileClasspath += sourceSets.main.output + configurations.testCompileClasspath
        runtimeClasspath += output + compileClasspath + configurations.testRuntimeClasspath
    }
}

configurations {
    integrationTestImplementation.extendsFrom testImplementation
    integrationTestRuntimeOnly.extendsFrom testRuntimeOnly
}

tasks.register('integrationTest', Test) {
    description = 'Runs integration tests.'
    group = 'verification'

    testClassesDirs = sourceSets.integrationTest.output.classesDirs
    classpath = sourceSets.integrationTest.runtimeClasspath

    useJUnitPlatform()
    shouldRunAfter test
}

check.dependsOn integrationTest
~~~

PINNED_JUNIT_VERSION là chỗ giữ chỗ; dự án cần thay bằng phiên bản cụ thể đã được quản lý. Cấu hình trên là mẫu cơ bản; dự án có thể cần thêm dependency riêng, system properties, environment variables hoặc service setup cho integration test.

shouldRunAfter test quy định thứ tự nếu cả hai task cùng nằm trong task graph. Nó không tự làm cho test trở thành dependency của integrationTest. Trong ví dụ, check phụ thuộc vào cả test (theo Java plugin) và integrationTest.

### 8.3. Chạy task Gradle

~~~bash
./gradlew test
./gradlew integrationTest
./gradlew check
~~~

- test chạy unit test.
- integrationTest chạy source set integration test.
- check chạy các verification task đã được gắn vào lifecycle, gồm cả integrationTest trong ví dụ.

Nếu chạy integrationTest trực tiếp, task test không tự chạy chỉ vì có shouldRunAfter. Nếu muốn lệnh đó luôn chạy unit test trước, khai báo dependency phù hợp hoặc dùng check.

### 8.4. So sánh Maven và Gradle

| Nội dung | Maven | Gradle |
|---|---|---|
| Unit test | Surefire ở phase test. | Task test kiểu Test. |
| Integration test | Failsafe ở integration-test và verify. | Task integrationTest do dự án khai báo. |
| Vòng đời | Các phase được thực thi tuần tự theo lifecycle. | Task graph và dependency/order giữa task. |
| Cleanup môi trường | Có thể gắn vào pre/post-integration-test. | Có thể dùng task dependency/finalizer hoặc plugin quản lý resource. |
| Kiểm tra tổng thể | mvn verify. | check sau khi gắn các verification task. |
| Test discovery | Pattern Surefire/Failsafe hoặc cấu hình plugin. | Test source set, framework và filter của task Test. |
| Báo cáo | target/surefire-reports, target/failsafe-reports. | Thường ở build/reports/tests/ theo task. |

Không áp dụng cấu hình Surefire/Failsafe cho Gradle. Hãy dùng mô hình task và source set của Gradle, đồng thời bảo đảm integration test được gắn vào lifecycle task mà CI thực sự gọi.

## 9. Quản lý dependency và môi trường integration test

Integration test thường cần database, message broker, service hoặc container. Việc chuẩn bị môi trường cần được gắn với lifecycle để có thể chạy giống nhau trên local và CI.

### 9.1. Khởi động dependency

Có thể sử dụng test container, Docker Compose, plugin quản lý container hoặc môi trường test được cấp riêng. Dù dùng cách nào, cần:

- Pin image hoặc version dependency.
- Chọn port và namespace không xung đột.
- Chờ readiness condition, không chỉ chờ process khởi động.
- Cấp credential qua secret store hoặc CI environment.
- Seed dữ liệu có version và xác minh sau khi nạp.
- Ghi endpoint, image digest và schema revision cần thiết.

Không phụ thuộc vào dịch vụ do kỹ sư tự chạy trên máy mà pipeline không biết cách khởi động.

### 9.2. Dừng dependency

Sau integration test, thu thập log và trace cần thiết, rồi dừng container hoặc service do run sở hữu. Nếu dùng Maven, đặt thao tác trong post-integration-test khi phù hợp. Nếu dùng Gradle, thiết kế task cleanup hoặc finalizer phù hợp với task graph và bảo đảm thứ tự.

Cleanup nên idempotent và có timeout. Nếu runner bị kill, cần một cơ chế dọn tài nguyên tồn dư dựa trên run ID, owner tag và retention.

### 9.3. Dữ liệu và namespace

Mỗi run hoặc worker nên có namespace riêng khi test ghi dữ liệu. Tránh để integration test song song cùng cập nhật một tài khoản hoặc record dùng chung. Với reference data chỉ đọc, cố định revision trong suốt lần chạy.

Lưu seed, fixture revision, run ID, attempt ID và resource IDs trong manifest để có thể replay lỗi.

## 10. Phân loại lỗi và xử lý kết quả

Không phải mọi build failure đều là test assertion failure. Cần phân loại theo giai đoạn:

| Loại lỗi | Ví dụ | Hướng điều tra |
|---|---|---|
| Compile failure | Test source không biên dịch. | Source, dependency, JDK và compiler config. |
| Discovery failure | Không tìm thấy test mong đợi. | Tên class, include/exclude, source set, provider. |
| Unit test failure | Assertion hoặc exception trong unit test. | Logic cục bộ và fixture. |
| Integration setup failure | Container không sẵn sàng hoặc seed thất bại. | Môi trường, network, credential, readiness. |
| Integration test failure | API, database hoặc message flow sai. | Service logs, trace, data lineage và contract. |
| Teardown failure | Không dừng được resource hoặc cleanup dữ liệu. | Ownership, timeout và cleanup mechanism. |
| Verification failure | Failsafe verify phát hiện integration test không đạt. | Failsafe reports và summary. |

Surefire và Failsafe reports cần được lưu kể cả khi build thất bại. Nếu chỉ lưu console log, nhóm có thể mất cấu trúc test result và khó liên kết lỗi với test case.

### 10.1. Phân biệt skipped với passed

Test bị skip do assumption, tag, filter hoặc skip property không phải là test Pass. CI report cần ghi rõ:

- Test nào đã chạy.
- Test nào bị skip.
- Test nào không được phát hiện.
- Test nào bị chặn vì setup.
- Test nào thất bại.
- Test nào không thể kết luận vì runner bị hủy.

Build xanh nhưng số test bằng 0 hoặc toàn bộ integration test bị skip cần được phát hiện bằng policy phù hợp.

### 10.2. Giữ lại báo cáo khi test thất bại

Cấu hình pipeline để thu thập report directory trong bước luôn chạy sau test, kể cả khi task trước đó trả lỗi. Với Maven, target/surefire-reports và target/failsafe-reports là các artifact quan trọng. Với Gradle, lưu test report theo task trong build/reports/tests/ và XML result theo cấu hình của dự án.

## 11. Chọn profile và điều kiện chạy theo môi trường

Một số integration test chỉ chạy trong môi trường có dependency cụ thể. Maven profile hoặc Gradle property có thể điều khiển cấu hình, nhưng cần tránh việc profile vô tình bỏ qua test trong quality gate.

### 11.1. Maven profile

Có thể dùng profile để bật một nhóm cấu hình integration test, chẳng hạn chọn endpoint hoặc cấu hình container. Nếu profile được dùng để bật plugin execution, cần bảo đảm CI gọi đúng profile.

Ví dụ:

~~~bash
mvn -Pci-integration clean verify
~~~

Profile không thay thế lifecycle. Khi profile được bật, vẫn cần gọi phase đủ xa để chạy integration-test, post-integration-test và verify.

### 11.2. Gradle property

Gradle có thể nhận property để cấu hình endpoint hoặc bật một nhóm task. Tuy nhiên, nếu task integrationTest không được đưa vào task graph của check, CI gọi check sẽ không chạy nó.

Ghi rõ task và property bắt buộc trong pipeline definition. Tránh để local chạy integration test nhưng CI chỉ gọi unit test do task graph khác nhau.

### 11.3. Tránh cấu hình theo máy cá nhân

Không hardcode URL, username, password hoặc đường dẫn cục bộ vào pom.xml hoặc build.gradle. Dùng biến môi trường, secret manager và config profile có kiểm soát. Ghi nguồn cấu hình hiệu lực nhưng không ghi giá trị bí mật vào report.

## 12. Chạy song song, fork và tính ổn định

Surefire, Failsafe và Gradle Test đều có thể chạy test song song theo cấu hình. Tăng concurrency giúp giảm thời gian nhưng có thể tạo cạnh tranh tài nguyên hoặc nhiễm dữ liệu.

### 12.1. Các điểm cần kiểm tra

- Test có dùng chung database record hay tài khoản không?
- Mỗi worker có browser/session riêng không?
- Port, file tạm và namespace có duy nhất không?
- Container hoặc server có chịu được số request đồng thời không?
- Test có phụ thuộc thứ tự hoặc static state không?
- Retry có thể tạo dữ liệu trùng không?
- Báo cáo có liên kết kết quả với worker và attempt không?

### 12.2. Fork process và thread

Fork tạo process JVM riêng cho test; parallel execution có thể dùng thread trong một process hoặc kết hợp nhiều process tùy plugin và framework. Các thiết lập này ảnh hưởng đến bộ nhớ, static state, startup cost và cách chia sẻ tài nguyên.

Không chọn forkCount hoặc parallel thread count chỉ dựa trên số CPU. Benchmark theo loại test, capacity database và dependency. Ghi lại cấu hình worker/fork trong report để replay.

### 12.3. Bắt đầu từ mức song song thấp

Đo baseline với một worker, sau đó tăng dần và theo dõi:

- Wall-clock duration.
- Throughput test.
- Flaky rate.
- CPU/memory của runner.
- Connection pool và queue depth.
- Response time của dependency.
- Cleanup failure và resource leak.

Nếu test chỉ thất bại khi chạy song song, kiểm tra shared state và data isolation trước khi tăng timeout hoặc retry.

## 13. Kiểm soát thời gian và retry

Unit test nên có thời gian thực thi ngắn và ổn định. Integration test có thể cần timeout lớn hơn vì khởi tạo service và I/O, nhưng không nên để một test treo vô hạn.

### 13.1. Timeout theo phạm vi

Có thể phân biệt:

- Timeout khởi động dependency.
- Timeout chờ readiness.
- Timeout request hoặc database operation.
- Timeout test method.
- Timeout toàn integration test suite.
- Timeout cleanup và dừng container.
- Deadline của job CI.

Timeout con cần phù hợp với ngân sách timeout cha. Nếu job deadline hết trước khi cleanup hoàn tất, resource có thể bị bỏ lại.

### 13.2. Retry không che lỗi

Retry chỉ nên dùng cho lỗi tạm thời có lý do rõ ràng. Không retry mọi assertion failure để làm pipeline xanh. Với test có thao tác không idempotent, retry có thể tạo record hoặc giao dịch trùng.

Lưu kết quả từng attempt, không chỉ kết quả cuối. Một test Pass sau retry vẫn cần được nhận diện là có lần thất bại trước đó.

### 13.3. Đo thời lượng theo nhóm

Theo dõi riêng thời lượng Surefire, Failsafe, setup và teardown. Nếu integration test chậm, cần biết thời gian nằm ở khởi động container, seed dữ liệu, request hay cleanup. Tổng thời gian job không đủ để xác định nút thắt.

## 14. Tích hợp vào pipeline CI/CD

Một pipeline kiểm thử có thể chia thành các giai đoạn:

~~~text
Checkout source
      |
      v
Compile + unit tests
      |
      v
Package application
      |
      v
Start integration dependencies
      |
      v
Run integration tests
      |
      v
Collect reports and traces
      |
      v
Stop dependencies and cleanup
      |
      v
Verify test results
      |
      v
Publish build artifacts
~~~

Với Maven, các bước này có thể được gắn vào lifecycle và chạy bằng mvn clean verify. Với Gradle, dùng task test, integrationTest và check được cấu hình đúng.

### 14.1. Quality gate

Quality gate nên xác định rõ:

- Unit test có bắt buộc cho module hay không.
- Integration test nào bắt buộc theo loại thay đổi.
- Ngưỡng test skipped hoặc missing test.
- Cách xử lý flaky test và retry.
- Report nào cần được lưu.
- Điều kiện cho phép bỏ qua test và ai phê duyệt.
- Build có được phép tiếp tục khi dependency tích hợp không sẵn sàng không.

Không xem build thành công khi test bị skip là đạt quality gate. Mọi ngoại lệ cần được ghi rõ trong kết quả pipeline.

### 14.2. Lưu metadata để truy vết

Gắn vào report hoặc manifest:

- Commit SHA và build ID.
- Module và test suite revision.
- Maven/Gradle và JDK version.
- Surefire/Failsafe plugin version hoặc Gradle wrapper version.
- Test filter, profile và skip flags.
- Environment và dependency image/version.
- Run ID, attempt ID và worker/fork configuration.
- Dataset seed, fixture revision và config snapshot.
- Report, log, trace và cleanup result.

Không lưu secret hoặc toàn bộ environment variables vào artifact. Dùng allowlist và redaction theo schema.

## 15. Những lỗi thường gặp và cách khắc phục

**Chạy mvn test rồi cho rằng integration test đã chạy.** Surefire chạy ở phase test; Failsafe cần execution được cấu hình và lifecycle phải đi tới integration-test/verify. Dùng mvn verify khi cần đầy đủ integration test.

**Chỉ bind Failsafe integration-test mà quên verify.** Test result có thể chưa được tổng hợp thành build failure theo quy trình mong đợi. Khai báo cả hai goal integration-test và verify.

**Gọi mvn integration-test trong CI.** Lệnh dừng trước post-integration-test và verify. Dùng mvn verify hoặc mvn clean verify.

**Đặt tên integration test không khớp pattern.** Failsafe không phát hiện class, pipeline vẫn có thể xanh nếu không có chính sách fail khi thiếu test. Dùng quy ước IT và kiểm tra report.

**Surefire và Failsafe chạy trùng một class.** Include/exclude chồng lấn làm test chạy hai lần hoặc ở sai giai đoạn. Tách naming convention và kiểm tra cả hai report directory.

**Không pin plugin version.** Hành vi discovery hoặc provider có thể thay đổi giữa môi trường. Quản lý plugin version trong parent POM/pluginManagement.

**Bật failIfNoTests trên mọi module.** Module aggregator hoặc module không có test bị thất bại ngoài ý muốn. Cấu hình theo vai trò module và quality gate.

**Không cleanup khi test thất bại.** Container hoặc dữ liệu tồn dư làm hỏng lần chạy tiếp theo. Đặt cleanup trong post-integration-test hoặc task finalizer, đồng thời có cleanup dự phòng cho process bị kill.

**Gradle integrationTest không được gắn vào check.** CI gọi check nhưng chỉ chạy unit test. Khai báo check phụ thuộc integrationTest và xác minh task graph.

**Nhầm shouldRunAfter với dependsOn trong Gradle.** shouldRunAfter chỉ sắp thứ tự khi cả hai task đã được đưa vào task graph. Dùng dependsOn nếu cần task khác bắt buộc chạy.

**Dùng skip flags để làm build xanh.** Test bị bỏ qua không chứng minh chất lượng. Ghi rõ skip state và chặn skip ngoài quy trình được phê duyệt.

**Chỉ lưu console log.** Thiếu XML/HTML report làm khó phân tích test case và thời lượng. Lưu report Surefire, Failsafe hoặc Gradle cùng log và trace.

## 16. Checklist vận hành

### Trước khi chạy

- [ ] Phân loại rõ unit test và integration test theo ranh giới cần xác minh.
- [ ] Quy ước tên class khớp discovery của Surefire/Failsafe hoặc source set Gradle.
- [ ] Plugin, framework và JDK version được pin.
- [ ] Dependency và môi trường tích hợp có cách khởi động xác định.
- [ ] Test data, seed, namespace và cleanup đã được chuẩn bị.
- [ ] CI gọi đúng lệnh hoặc task để chạy đủ nhóm test.

### Trong khi chạy

- [ ] Surefire thực thi unit test ở phase test.
- [ ] Failsafe thực thi integration test ở integration-test.
- [ ] Cleanup được đặt trong post-integration-test hoặc cơ chế tương đương.
- [ ] Timeout và concurrency phù hợp capacity.
- [ ] Mỗi test được gắn run ID, attempt ID và resource ID.
- [ ] Không retry hoặc skip ngoài chính sách.

### Sau khi chạy

- [ ] Failsafe verify hoặc Gradle verification task đã chạy.
- [ ] Surefire/Failsafe/Gradle reports được lưu.
- [ ] Test discovery count và skipped count được kiểm tra.
- [ ] Cleanup result và resource tồn dư được ghi nhận.
- [ ] Log, trace và config snapshot được liên kết với test report.
- [ ] Build status phản ánh cả test failure lẫn setup/cleanup failure.
- [ ] Ngoại lệ skip được ghi rõ và có owner.

## Kết luận

Maven Surefire và Failsafe chia trách nhiệm thực thi unit test và integration test theo các phase khác nhau của Maven lifecycle. Surefire chạy unit test ở phase test. Failsafe chạy integration test ở integration-test và xác minh kết quả ở verify, tạo khoảng thời gian để post-integration-test thu thập bằng chứng và cleanup.

Với Gradle, tổ chức tương đương bằng task test, source set và task integrationTest, sau đó gắn integrationTest vào check. Dù dùng build tool nào, nhóm cần kiểm tra test discovery, gọi đúng lifecycle/task, lưu report, phân loại lỗi setup/test/cleanup và ghi metadata đủ để tái lập. Khi đó, build xanh phản ánh các nhóm test đã thực sự được thực thi và xác minh theo chính sách của dự án.
