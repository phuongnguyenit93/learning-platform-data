# Liên kết tác vụ kiểm tra với Gradle check hoặc Maven verify

Trong module **CODE_QUALITY_CONTINUOUS_INSPECTION_FUNDAMENTALS**, nhóm tích hợp đánh giá chất lượng mã vào commit, pull request (PR) và CI bằng rule, quality profile, quality gate cùng các chỉ số coverage, duplication và complexity. Với dự án Java, Gradle và Maven cung cấp các lifecycle task hoặc phase để gom build, test và những bước xác minh khác thành một quy trình có thể gọi nhất quán.

Gradle có task lifecycle thường dùng là **check**; Maven có lifecycle phase **verify**. Đây là các điểm tích hợp phù hợp để yêu cầu kiểm tra chất lượng chạy cùng quy trình xác minh dự án. Tuy nhiên, cần phân biệt kiểm tra chạy trong build với phân tích gửi lên nền tảng chất lượng mã. Check hoặc verify có thể chạy test, kiểm tra style, static analysis và tạo report. Scanner như SonarScanner thường cần được gọi rõ ràng sau khi các đầu vào đã sẵn sàng; phía server có thể tiếp tục xử lý bất đồng bộ trước khi trả Quality Gate.

Bài học này trình bày cách liên kết các tác vụ kiểm tra với Gradle check và Maven verify, tạo và nhập report, cấu hình thứ tự phụ thuộc, phân biệt lỗi build với lỗi quality gate, xử lý multi-module và bảo đảm kết quả gắn với đúng commit trong CI.

## 1. Vai trò của Gradle check và Maven verify

### 1.1. Gradle check là lifecycle task

Với Java plugin, Gradle cung cấp task check để gom các bước xác minh dự án. Task test là một phần của quy trình kiểm tra; các plugin như Checkstyle, PMD hoặc những plugin kiểm tra khác có thể bổ sung task tương ứng vào lifecycle check theo cách tích hợp của plugin.

Khi developer hoặc CI chạy:

~~~bash
./gradlew check
~~~

Gradle thực thi task check cùng các task phụ thuộc đã được cấu hình. Mục tiêu là có một điểm gọi chung để kiểm tra dự án trước khi merge hoặc phát hành.

Task check không tự động có nghĩa mọi công cụ chất lượng đều đã được tích hợp. Nhóm cần xác định plugin nào được áp dụng, task nào được tạo và dependency graph có thực sự đưa chúng vào check hay không.

### 1.2. Maven verify là lifecycle phase

Maven có một chuỗi lifecycle phase. Phase verify nằm sau test, package, integration-test và các phase trước đó trong default lifecycle. Khi chạy:

~~~bash
mvn -B clean verify
~~~

Maven thực hiện các phase trước verify theo thứ tự lifecycle. Những plugin goal được bind vào các phase tương ứng sẽ chạy tại thời điểm đã cấu hình.

Verify là điểm phù hợp để yêu cầu build, test và các bước xác minh đã được khai báo. Tuy nhiên, plugin chỉ chạy nếu goal của nó được bind vào lifecycle hoặc được gọi trực tiếp. Việc có file pom.xml không tự động có nghĩa Checkstyle, JaCoCo, SpotBugs hoặc scanner đều đã chạy.

### 1.3. So sánh hai điểm tích hợp

| Khía cạnh | Gradle | Maven |
|---|---|---|
| Điểm xác minh thường dùng | Task check | Lifecycle phase verify |
| Cách tổ chức | Task graph và dependency | Lifecycle phase và plugin goal execution |
| Kiểm tra unit test | Task test thường được đưa vào check | Surefire thường chạy ở phase test |
| Integration test | Có thể dùng task/plugin riêng | Failsafe thường gắn với integration-test và verify |
| Static analysis | Plugin tạo task và có thể nối vào check | Plugin goal được bind vào phase hoặc gọi trực tiếp |
| Coverage report | Task JaCoCo report | JaCoCo report goal |
| Phân tích server | Thường là task scanner riêng | Thường gọi sonar:sonar riêng hoặc sau verify |
| Điều khiển thứ tự | dependsOn, finalizedBy, task graph | Phase binding và execution order |

Cả hai đều có thể tạo một điểm kiểm tra thống nhất. Sự khác biệt nằm ở mô hình thực thi: Gradle điều phối task graph, còn Maven điều phối plugin goal theo lifecycle phase.

## 2. Phân biệt local verification và server-side inspection

Một pipeline Java thường có ít nhất hai lớp kiểm tra.

**Local verification** chạy trong build tool và thường có thể thất bại ngay khi phát hiện lỗi:

- Biên dịch source.
- Chạy unit test và integration test.
- Kiểm tra định dạng hoặc coding convention.
- Static analysis bằng Checkstyle, PMD, SpotBugs hoặc công cụ tương tự.
- Tạo coverage report.
- Kiểm tra ngưỡng cục bộ nếu plugin hỗ trợ.

**Server-side inspection** gửi source và report đến nền tảng chất lượng để tổng hợp:

- Issues theo rule và quality profile.
- Coverage, duplication và complexity.
- Phân loại New Code và Overall Code.
- Quality Gate theo chính sách của project.
- Kết quả phân tích có thể được hiển thị trên PR.

Hai lớp này bổ sung cho nhau. Một build có thể chạy Checkstyle và unit test thành công nhưng chưa có kết quả Quality Gate vì scanner chưa chạy hoặc server vẫn đang phân tích. Ngược lại, scanner có thể phân tích xong nhưng build đã thất bại ở một test bắt buộc.

### 2.1. Chuỗi thực thi tham khảo

~~~mermaid
flowchart TD
    A["Commit / Pull Request"] --> B["Gradle check hoặc Maven verify"]
    B --> C["Compile và test"]
    C --> D["Static analysis tasks"]
    C --> E["Coverage report"]
    D --> F["Kiểm tra local verification"]
    E --> G["Validate report và source mapping"]
    F --> H["Chuẩn bị scanner"]
    G --> H
    H --> I["Submit server analysis"]
    I --> J["Chờ analysis hoàn tất"]
    J --> K["Đọc Quality Gate"]
    K --> L["Cập nhật PR status"]
~~~

Sơ đồ là luồng logic. Một số tác vụ static analysis có thể chạy song song với test nếu không phụ thuộc output của test. Scanner chỉ nên bắt đầu khi các report mà nó cần đã được tạo và xác minh.

### 2.2. Vì sao không nên gộp mọi thứ thành một lệnh không có kiểm soát?

Có thể tạo một lệnh CI duy nhất để chạy build và scanner, nhưng pipeline vẫn cần phân biệt:

- Build tool có hoàn tất không?
- Test report có được tạo không?
- Coverage report có hợp lệ không?
- Scanner có gửi dữ liệu không?
- Server analysis có hoàn tất không?
- Quality Gate đạt hay không?

Nếu chỉ nhìn exit code cuối cùng, nhóm có thể không biết lỗi đến từ compile, test, scanner, network hay gate. Nên giữ các bước và trạng thái đủ rõ để điều tra.

## 3. Liên kết kiểm tra với Gradle check

Gradle cho phép các plugin tạo task và liên kết chúng vào task graph. Mục tiêu là khi chạy check, các kiểm tra bắt buộc của dự án cũng được lên lịch.

### 3.1. Áp dụng plugin cần thiết

Một dự án Java có thể dùng Java plugin cùng các plugin kiểm tra và coverage:

~~~kotlin
plugins {
    java
    jacoco
    checkstyle
    pmd
}
~~~

Các plugin trên minh họa các khả năng phổ biến:

- Java plugin cung cấp compile, test, check và các task build liên quan.
- JaCoCo tạo task thu thập và xuất coverage.
- Checkstyle kiểm tra coding convention.
- PMD phân tích một số vấn đề về cấu trúc và chất lượng mã.

Nếu dùng SpotBugs hoặc plugin khác, hãy kiểm tra task name, cấu hình và cách plugin nối vào lifecycle theo phiên bản đang dùng.

### 3.2. Đưa coverage report vào check

Ví dụ Kotlin DSL:

~~~kotlin
tasks.test {
    useJUnitPlatform()
    finalizedBy(tasks.jacocoTestReport)
}

tasks.jacocoTestReport {
    dependsOn(tasks.test)
}

tasks.check {
    dependsOn(tasks.jacocoTestReport)
}
~~~

Ý nghĩa:

- test chạy bộ unit test.
- jacocoTestReport tạo report từ dữ liệu thực thi.
- check phụ thuộc report task nên report được lên lịch khi chạy check.
- finalizedBy có thể dùng để yêu cầu tác vụ report chạy sau test, kể cả khi test task kết thúc với lỗi; hành vi cụ thể cần được xác minh theo cấu hình và plugin.

Trong ví dụ, dependency được khai báo rõ để người đọc biết report cần test output. Khi dự án có nhiều test task hoặc source set, cần cấu hình report tương ứng thay vì giả định một task test duy nhất bao phủ tất cả.

Nếu chỉ cần report sau test và không muốn check trực tiếp phụ thuộc report, có thể chọn cách wiring khác. Điều quan trọng là CI phải có report trước khi scanner tiêu thụ nó.

### 3.3. Đưa static analysis task vào check

Checkstyle và PMD có task theo source set. Plugin có thể đã tích hợp các task này với check; cần xác minh task graph của dự án để tránh khai báo trùng hoặc bỏ sót.

Có thể xem task graph bằng:

~~~bash
./gradlew check --dry-run
~~~

Lệnh này giúp xem task nào được lên lịch mà không thực thi chúng. Khi task bắt buộc không xuất hiện, cần xem plugin đã được áp dụng chưa, task name có đúng không và dependency có được cấu hình không.

Nếu dự án tự tạo task kiểm tra riêng, có thể nối vào check:

~~~kotlin
tasks.named("check") {
    dependsOn("verifyArchitectureRules")
}
~~~

Tên verifyArchitectureRules chỉ là task minh họa do dự án tự định nghĩa. Cần bảo đảm task thực sự tồn tại trước khi dùng trong build.

### 3.4. dependsOn, mustRunAfter và finalizedBy

Ba cơ chế này có vai trò khác nhau:

| Cơ chế | Tác dụng | Có tự đưa task phụ vào graph không? |
|---|---|---|
| dependsOn | Task hiện tại phụ thuộc task khác | Có |
| mustRunAfter | Nếu cả hai task được lên lịch, quy định thứ tự | Không |
| finalizedBy | Lên lịch task hoàn tất sau task được chỉ định | Có, như finalizer |

Một lỗi cấu hình thường gặp là dùng mustRunAfter với kỳ vọng task kiểm tra sẽ tự chạy khi gọi check. Điều đó không đúng: mustRunAfter chỉ điều chỉnh thứ tự nếu cả hai task đã nằm trong graph.

Dùng dependsOn khi check phải yêu cầu một task bắt buộc. Dùng mustRunAfter khi hai task đã được lên lịch nhưng cần thứ tự. Dùng finalizedBy khi cần một tác vụ hậu xử lý, ví dụ tạo report hoặc thu thập dữ liệu sau task chính.

### 3.5. Kiểm tra task graph và kết quả thực thi

Sau khi cấu hình, hãy chạy:

~~~bash
./gradlew clean check
~~~

Kiểm tra:

- Test task có chạy không.
- Checkstyle và PMD có chạy theo source set cần thiết không.
- Coverage report có được tạo không.
- Task nào bị skipped và vì sao.
- Một task vi phạm rule có làm check thất bại theo chính sách không.
- Report có được ghi vào đường dẫn mà scanner mong đợi không.

Không chỉ dựa vào log cuối cùng kiểu BUILD SUCCESSFUL. Hãy xác nhận các task bắt buộc thực sự được thực thi hoặc được skip hợp lệ do up-to-date/cache.

## 4. Liên kết kiểm tra với Maven verify

Maven dùng plugin goal được bind vào lifecycle phase. Một cấu hình tốt giúp lệnh verify chạy các bước kiểm tra bắt buộc theo cùng một quy ước trong máy developer và CI.

### 4.1. Surefire và Failsafe

Maven Surefire thường chạy unit test ở phase test. Maven Failsafe được dùng cho integration test và thường gắn với integration-test cùng verify để có thể chạy các bước post-integration-test trước khi xác định kết quả cuối.

Lệnh:

~~~bash
mvn -B clean verify
~~~

sẽ chạy qua các phase trước verify trong default lifecycle. Nếu dự án cần integration test, hãy kiểm tra cấu hình Failsafe và quy ước đặt tên test để chắc chắn chúng được phát hiện.

Một lệnh chỉ chạy mvn test không thực hiện toàn bộ phase sau test như package, integration-test và verify. Vì vậy, dùng verify trong CI khi chính sách yêu cầu toàn bộ lifecycle verification.

### 4.2. Bind Checkstyle vào verify

Ví dụ cấu hình Maven minh họa:

~~~xml
<plugin>
  <groupId>org.apache.maven.plugins</groupId>
  <artifactId>maven-checkstyle-plugin</artifactId>
  <version>VERSION_DUOC_QUAN_LY</version>
  <executions>
    <execution>
      <id>checkstyle-verification</id>
      <phase>verify</phase>
      <goals>
        <goal>check</goal>
      </goals>
    </execution>
  </executions>
</plugin>
~~~

Goal check có thể làm build thất bại khi vi phạm theo cấu hình. Cần quản lý version trong POM hoặc parent POM, thống nhất configuration và không để mỗi module dùng một phiên bản khác nhau nếu muốn kết quả nhất quán.

### 4.3. Tạo JaCoCo report trong lifecycle

Một cấu hình minh họa:

~~~xml
<plugin>
  <groupId>org.jacoco</groupId>
  <artifactId>jacoco-maven-plugin</artifactId>
  <version>VERSION_DUOC_QUAN_LY</version>
  <executions>
    <execution>
      <id>prepare-agent</id>
      <goals>
        <goal>prepare-agent</goal>
      </goals>
    </execution>
    <execution>
      <id>generate-report</id>
      <phase>verify</phase>
      <goals>
        <goal>report</goal>
      </goals>
    </execution>
    <execution>
      <id>check-coverage</id>
      <phase>verify</phase>
      <goals>
        <goal>check</goal>
      </goals>
    </execution>
  </executions>
</plugin>
~~~

prepare-agent cấu hình agent để thu thập dữ liệu khi test chạy. report tạo báo cáo sau khi có dữ liệu thực thi. check có thể áp dụng rule coverage đã cấu hình.

Các phiên bản và chi tiết cấu hình cần được chọn theo phiên bản Maven, JDK và JaCoCo của dự án. Nếu goal check được bật, hãy xác định rõ ngưỡng và phạm vi áp dụng; không copy một ngưỡng mẫu vào mọi module mà chưa xem baseline.

### 4.4. Bind SpotBugs hoặc PMD

Các plugin static analysis khác cũng có thể được bind vào verify hoặc được gọi trong phase riêng. Ví dụ khái niệm:

~~~xml
<plugin>
  <groupId>com.github.spotbugs</groupId>
  <artifactId>spotbugs-maven-plugin</artifactId>
  <version>VERSION_DUOC_QUAN_LY</version>
  <executions>
    <execution>
      <id>spotbugs-verification</id>
      <phase>verify</phase>
      <goals>
        <goal>check</goal>
      </goals>
    </execution>
  </executions>
</plugin>
~~~

Tên goal và cấu hình chi tiết phụ thuộc phiên bản plugin. Trước khi áp dụng, cần đọc tài liệu của phiên bản đang dùng và xác nhận goal đó có tạo báo cáo, có làm build fail theo rule hay không.

### 4.5. Xác minh plugin goal đã được bind

Chạy:

~~~bash
mvn -B clean verify
~~~

Sau đó kiểm tra log để xác nhận goal đã chạy ở phase dự kiến. Với plugin quản lý qua parent POM, kiểm tra effective POM để biết cấu hình thực sự áp dụng cho module.

Nếu plugin chỉ được khai báo trong pluginManagement, việc khai báo version và configuration chưa chắc đã kích hoạt plugin trong build. Cần xác minh plugin đã được khai báo trong build hoặc được kích hoạt theo cơ chế dự án.

## 5. Đưa report vào nền tảng phân tích chất lượng mã

Gradle check hoặc Maven verify có thể tạo report. Scanner cần biết vị trí report và source tương ứng để nhập kết quả.

Các loại report thường dùng:

| Report | Nguồn tạo | Mục đích |
|---|---|---|
| Unit test report | Surefire, Gradle Test hoặc runner tương ứng | Hiển thị kết quả test |
| Integration test report | Failsafe hoặc task/plugin integration test | Kết quả kiểm thử tích hợp |
| Coverage XML | JaCoCo hoặc công cụ coverage | Nhập coverage vào analysis |
| Static analysis report | Checkstyle, PMD, SpotBugs hoặc scanner chuyên dụng | Nhập issue hoặc xem kết quả kiểm tra |
| Dependency report | Dependency scanner hoặc plugin tương ứng | Kiểm tra thành phần phụ thuộc |
| Analysis metadata | Scanner/CI | Gắn kết quả với project, branch và commit |

Không phải nền tảng nào cũng nhập được mọi định dạng report. Cần kiểm tra định dạng được hỗ trợ và property tương ứng trong scanner.

### 5.1. JaCoCo report với Gradle

JaCoCo Gradle plugin thường tạo XML report dưới thư mục build reports của project. Đường dẫn mặc định có thể thay đổi theo cấu hình, source set hoặc task.

Một đường dẫn thường gặp là:

~~~text
build/reports/jacoco/test/jacocoTestReport.xml
~~~

Nếu scanner cần đường dẫn cụ thể, hãy cấu hình property coverage XML report path phù hợp với plugin và phiên bản scanner đang dùng. Không nên giả định report đã được tạo chỉ vì task jacocoTestReport xuất hiện trong build file.

### 5.2. JaCoCo report với Maven

Maven JaCoCo report thường được tạo dưới:

~~~text
target/site/jacoco/jacoco.xml
~~~

Nếu multi-module hoặc cấu hình report khác mặc định, đường dẫn có thể khác. Scanner phải nhận đúng file của module hoặc report tổng hợp theo cách nền tảng hỗ trợ.

### 5.3. Static analysis report và scanner

Một số scanner tự phân tích source bằng rule engine riêng; một số có thể nhập report từ công cụ khác. Không nên mặc định chạy Checkstyle hoặc PMD sẽ tự làm các finding đó xuất hiện trong mọi nền tảng.

Hãy xác định rõ:

- Công cụ nào là nguồn phát hiện.
- Report có định dạng được hỗ trợ không.
- Scanner cần property nào để nhập report.
- Rule được quản lý ở quality profile hay ở plugin local.
- Cùng một vấn đề có thể bị đếm trùng giữa các nguồn không.
- Kết quả local và server-side được hợp nhất như thế nào.

## 6. Gọi scanner sau khi các đầu vào đã sẵn sàng

Scanner thường cần source, build context và report. Vì vậy, hãy gọi nó sau khi các bước bắt buộc đã tạo đầu vào.

### 6.1. Gradle

Với SonarScanner for Gradle, task phân tích thường được gọi rõ ràng sau các bước build và report. Một lệnh CI minh họa:

~~~bash
./gradlew clean check sonar
~~~

Tên task và cách cấu hình phụ thuộc phiên bản plugin. Trong nhiều cấu hình, task sonar không tự động là dependency của check; gọi cả hai trong cùng command đảm bảo cả hai được lên lịch, nhưng nhóm vẫn cần xác nhận task graph và thứ tự phụ thuộc giữa chúng.

Nếu scanner cần coverage report, cần bảo đảm report task hoàn tất trước khi sonar đọc report. Có thể cấu hình dependency/order phù hợp với task graph, nhưng không dùng mustRunAfter một cách đơn lẻ nếu task report chưa được đưa vào graph.

### 6.2. Maven

Với SonarScanner for Maven, một cách gọi phổ biến là chạy lifecycle verification rồi gọi goal sonar:

~~~bash
mvn -B clean verify sonar:sonar
~~~

Goal sonar:sonar được gọi tường minh sau verify trong command. Nó không mặc nhiên là một phần của default lifecycle phase verify. Điều này giúp bảo đảm test và report đã được tạo trước khi scanner gửi dữ liệu.

Cần quản lý phiên bản scanner plugin, server URL, project key và credential qua cơ chế CI secret. Không ghi token vào POM hoặc log.

### 6.3. Chờ server-side analysis và Quality Gate

Scanner có thể gửi dữ liệu thành công rồi trả về task ID trong khi server tiếp tục xử lý. Pipeline cần đợi kết quả cuối cùng bằng cơ chế tích hợp được nền tảng hỗ trợ.

Không nên coi “scanner command exit code 0” là bằng chứng Quality Gate đã Passed. Phải xác minh:

- Analysis thuộc đúng project và commit.
- Server đã xử lý xong task.
- Report coverage được nhập.
- Quality Gate result thuộc analysis hiện tại.
- Trạng thái cuối cùng là Passed hoặc Failed.

Nếu server Pending hoặc Error, CI cần hiển thị trạng thái tương ứng và không dùng gate cũ.

## 7. Ví dụ Gradle hoàn chỉnh ở mức dự án

Ví dụ Kotlin DSL sau minh họa cách gom test, coverage và local checks vào check. Các phiên bản plugin và property scanner cần được quản lý theo hệ thống thực tế.

~~~kotlin
plugins {
    java
    jacoco
    checkstyle
    pmd
    id("org.sonarqube") version "VERSION_DUOC_QUAN_LY"
}

repositories {
    mavenCentral()
}

tasks.test {
    useJUnitPlatform()
}

tasks.jacocoTestReport {
    dependsOn(tasks.test)
    reports {
        xml.required.set(true)
        html.required.set(true)
    }
}

tasks.check {
    dependsOn(tasks.jacocoTestReport)
}

checkstyle {
    toolVersion = "VERSION_DUOC_QUAN_LY"
}

pmd {
    toolVersion = "VERSION_DUOC_QUAN_LY"
    isConsoleOutput = true
}
~~~

Khi cấu hình này được áp dụng, chạy:

~~~bash
./gradlew clean check
~~~

sẽ yêu cầu check và các task dependency. Tuy nhiên, cần xác minh Checkstyle và PMD task có được plugin đưa vào check theo phiên bản đang dùng; nếu không, bổ sung dependency rõ ràng.

Khi cần phân tích server-side, gọi task scanner sau khi các report bắt buộc đã sẵn sàng:

~~~bash
./gradlew clean check sonar
~~~

Trong dự án multi-module, task scanner và report có thể có phạm vi cấu hình khác nhau. Hãy kiểm tra task graph và property của từng module để tránh chỉ phân tích module root hoặc bỏ sót source set.

## 8. Ví dụ Maven hoàn chỉnh ở mức dự án

Một POM có thể quản lý plugin version và bind các bước kiểm tra vào lifecycle. Ví dụ rút gọn:

~~~xml
<build>
  <plugins>
    <plugin>
      <groupId>org.apache.maven.plugins</groupId>
      <artifactId>maven-surefire-plugin</artifactId>
      <version>VERSION_DUOC_QUAN_LY</version>
    </plugin>

    <plugin>
      <groupId>org.jacoco</groupId>
      <artifactId>jacoco-maven-plugin</artifactId>
      <version>VERSION_DUOC_QUAN_LY</version>
      <executions>
        <execution>
          <id>prepare-agent</id>
          <goals>
            <goal>prepare-agent</goal>
          </goals>
        </execution>
        <execution>
          <id>report</id>
          <phase>verify</phase>
          <goals>
            <goal>report</goal>
          </goals>
        </execution>
      </executions>
    </plugin>

    <plugin>
      <groupId>org.apache.maven.plugins</groupId>
      <artifactId>maven-checkstyle-plugin</artifactId>
      <version>VERSION_DUOC_QUAN_LY</version>
      <executions>
        <execution>
          <id>checkstyle</id>
          <phase>verify</phase>
          <goals>
            <goal>check</goal>
          </goals>
        </execution>
      </executions>
    </plugin>
  </plugins>
</build>
~~~

Chạy local verification:

~~~bash
mvn -B clean verify
~~~

Chạy thêm server-side analysis:

~~~bash
mvn -B clean verify sonar:sonar
~~~

POM ví dụ chưa thể hiện mọi cấu hình cần thiết như JaCoCo check rules, integration test, SpotBugs, multi-module aggregation hoặc scanner properties. Cần bổ sung theo cấu trúc và phiên bản của dự án.

## 9. Xử lý thứ tự và dependency đúng cách

### 9.1. Gradle task graph

Trong Gradle, task có thể được lên lịch bởi dependsOn. Nếu chỉ cần sắp xếp hai task đã được gọi, dùng mustRunAfter. Nếu cần chạy hậu xử lý sau task chính, dùng finalizedBy.

Ví dụ, scanner cần report coverage. Cần bảo đảm report task được lên lịch và hoàn tất trước scanner. Có thể dùng dependsOn để đảm bảo report task có trong graph, sau đó dùng quan hệ task phù hợp để điều khiển thứ tự.

Không nên cấu hình một task bằng mustRunAfter rồi giả định nó tự chạy. Hãy kiểm tra bằng --dry-run và thực thi build trên môi trường CI.

### 9.2. Maven lifecycle binding

Trong Maven, plugin goal được bind vào phase. Khi chạy verify, Maven chạy các goal đã được bind vào các phase trước hoặc tại verify theo thứ tự lifecycle.

Nếu hai plugin đều bind vào verify, thứ tự thực thi chịu ảnh hưởng bởi thứ tự khai báo execution trong effective POM và cấu hình Maven. Không nên dựa vào thứ tự tình cờ nếu một goal cần report từ goal khác; hãy xác nhận effective POM và log thực tế.

### 9.3. Tách local gate và remote gate

Local checks có thể fail nhanh và giúp developer sửa lỗi trước khi gửi PR. Remote gate tổng hợp metric, New Code, profile và chính sách của nền tảng. Hai loại gate có thể khác nhau nhưng cần được mô tả rõ.

Ví dụ:

- Checkstyle fail làm Gradle check hoặc Maven verify fail.
- Unit test fail làm build fail.
- Coverage thấp có thể làm local JaCoCo check fail nếu được cấu hình.
- Scanner upload thành công nhưng server analysis đang Pending.
- Quality Gate fail sau khi server hoàn tất phân tích.

Thông báo CI cần chỉ rõ kiểm tra nào thất bại, để developer không nhầm lỗi build với lỗi policy server.

## 10. Multi-module và project lớn

Dự án Java thường có nhiều module. Mỗi module có thể tạo report riêng và có dependency giữa các module.

Cần xác định:

- Module nào chứa production code.
- Module nào chứa test.
- Module nào tạo coverage report.
- Có cần report tổng hợp cho toàn project không.
- Scanner phân tích từng module hay một project tổng.
- Source path và binary path có khớp không.
- Có module chỉ chứa parent POM hoặc build logic không.
- Module nào không áp dụng một số rule hoặc metric.

### 10.1. Gradle multi-project

Gradle có root project và subprojects. Plugin có thể được áp dụng ở root hoặc từng subproject. Nếu chỉ áp dụng plugin ở root mà không cấu hình subprojects phù hợp, task report có thể không bao phủ mọi module.

Một số dự án dùng convention plugin để chuẩn hóa:

- Java toolchain.
- Test framework.
- JaCoCo.
- Checkstyle/PMD.
- Task check.
- Report path.
- Scanner properties.

Convention plugin giúp tránh sao chép cấu hình và giữ các module nhất quán.

### 10.2. Maven multi-module

Maven reactor build chạy các module theo dependency graph. Parent POM có thể quản lý plugin version và configuration, còn mỗi module khai báo plugin execution theo quy ước.

Coverage report tổng hợp có thể cần cấu hình riêng. Không nên cộng phần trăm coverage của các module bằng trung bình cộng đơn giản nếu muốn tính tổng theo số dòng đủ điều kiện. Cần dùng report aggregation hoặc công thức có trọng số phù hợp.

### 10.3. Không để module không có mã làm sai metric

Module chỉ chứa POM, tài liệu hoặc cấu hình có thể không có source code đủ điều kiện cho coverage. Trạng thái N/A có thể phù hợp nếu được xác minh. Không nên tạo report giả hoặc gán 0% cho module không có mã thực thi.

## 11. Quản lý phiên bản JDK, build tool và plugin

Kết quả inspection có thể thay đổi khi toolchain hoặc plugin version thay đổi. Cần quản lý version nhất quán.

### 11.1. JDK và toolchain

Gradle có Java toolchains để chọn JDK dùng biên dịch và chạy test. Maven có thể dùng compiler plugin, toolchains hoặc cấu hình môi trường CI. Hãy bảo đảm JDK local và CI tương thích với dự án.

Nếu scanner chạy với JDK khác với build, cần kiểm tra yêu cầu của scanner và bytecode target. Không nên nâng JDK chỉ trong CI mà không cập nhật build configuration và kiểm thử tương thích.

### 11.2. Gradle wrapper và Maven wrapper

Dùng Gradle Wrapper hoặc Maven Wrapper để cố định phiên bản build tool theo repository. Điều này giúp developer và CI sử dụng cùng phiên bản.

Ví dụ:

~~~bash
./gradlew --version
./mvnw --version
~~~

Không nên dựa vào Gradle hoặc Maven cài global trên runner nếu repository đã có wrapper.

### 11.3. Quản lý plugin version

Plugin version nên được khai báo tập trung trong build logic, version catalog, pluginManagement hoặc parent POM theo mô hình dự án. Tránh dùng version động hoặc không rõ nguồn vì kết quả có thể thay đổi giữa các lần chạy.

Khi nâng cấp plugin:

1. Đọc release notes và compatibility.
2. Kiểm tra JDK, Gradle/Maven và scanner version.
3. Chạy local verification.
4. So sánh report trước và sau.
5. Kiểm tra thay đổi rule hoặc metric.
6. Ghi nhận phiên bản trong evidence.

## 12. Bảo đảm report và analysis thuộc đúng commit

Một report có thể tồn tại nhưng được tạo từ source revision khác. Đây là lỗi nghiêm trọng vì scanner có thể kết hợp mã hiện tại với coverage cũ.

Trong CI, hãy giữ:

- Commit SHA.
- Branch và PR identifier.
- Pipeline run ID.
- Gradle/Maven version.
- JDK version.
- Scanner version.
- Source scope và exclusions.
- Đường dẫn report.
- Analysis task ID.

Nếu pipeline chạy nhiều job trên runner khác nhau, publish và tải artifact theo đúng pipeline run. Không lấy report mới nhất của branch vì có thể đó là kết quả của một commit khác.

### 12.1. Kiểm tra report trước scanner

Trước khi gọi scanner, xác nhận:

- Report tồn tại và không rỗng.
- XML parse được.
- Có dữ liệu source và coverage.
- Report path đúng với scanner property.
- Report thuộc commit hiện tại.
- Mọi module bắt buộc đã tạo report.
- Không có report cũ bị chọn nhầm.

Nếu report Missing hoặc Invalid, dừng bước phân tích yêu cầu report và báo nguyên nhân. Không coi thiếu report là coverage 0 hoặc N/A nếu chưa có bằng chứng.

### 12.2. Analysis bất đồng bộ

Sau khi scanner gửi dữ liệu, server có thể tiếp tục xử lý. Pipeline phải chờ task hoàn tất và đọc Quality Gate của đúng analysis ID. Không sử dụng kết quả gate của lần chạy trước nếu task hiện tại đang Pending hoặc Error.

## 13. Tích hợp vào CI và PR

Một pipeline Java tham khảo:

~~~mermaid
flowchart TD
    A["Push / Pull Request"] --> B["Checkout đúng commit"]
    B --> C["Thiết lập JDK và wrapper"]
    C --> D["Gradle check hoặc Maven verify"]
    D --> E["Kiểm tra test và static analysis"]
    E --> F["Xác minh coverage/report artifacts"]
    F --> G["Chạy scanner"]
    G --> H["Chờ server analysis"]
    H --> I["Đọc Quality Gate"]
    I --> J{"Gate Passed?"}
    J -->|Có| K["Publish PR check Passed"]
    J -->|Không| L["Publish PR check Failed"]
    J -->|Chưa có kết quả| M["Pending / Error với nguyên nhân"]
~~~

CI nên có các bước riêng hoặc log có cấu trúc để phân biệt:

- Build failed.
- Unit/integration test failed.
- Local static analysis failed.
- Required report missing.
- Scanner execution error.
- Server analysis pending hoặc error.
- Quality Gate failed.

### 13.1. Ví dụ lệnh CI với Gradle

~~~bash
./gradlew --no-daemon clean check
./gradlew --no-daemon sonar
~~~

Ví dụ tách thành hai bước để có thể publish report sau check và chỉ gọi scanner khi các điều kiện local đã đạt. Nếu scanner cần chạy dù test fail để thu thập một số kết quả, cần cấu hình rõ artifact và failure handling; không nên vô tình bỏ qua test failure.

### 13.2. Ví dụ lệnh CI với Maven

~~~bash
./mvnw -B -ntp clean verify
./mvnw -B -ntp sonar:sonar
~~~

Có thể chạy trong một command:

~~~bash
./mvnw -B -ntp clean verify sonar:sonar
~~~

Tách bước thường giúp phân biệt local verification với server analysis và lưu artifact trung gian. Chạy chung có thể đơn giản hơn nhưng cần bảo đảm scanner chỉ chạy sau các report cần thiết.

### 13.3. Credential và secret

Token scanner hoặc credential repository phải được lưu trong secret store của CI. Truyền vào process theo cơ chế an toàn của nền tảng, tránh ghi giá trị vào command log, POM, build.gradle hoặc artifact.

Không dùng credential cá nhân không có vòng đời quản lý. Nên dùng service account có quyền tối thiểu cần thiết và quy trình xoay vòng token.

## 14. Điều tra khi check hoặc verify không chạy đúng

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Gradle check không chạy Checkstyle | Plugin chưa áp dụng hoặc task không nối vào check | Xem plugin và task graph bằng --dry-run |
| Gradle report không tồn tại | Report task chưa được lên lịch hoặc test chưa tạo dữ liệu | Kiểm tra task graph, test task và report path |
| Gradle dùng task ordering nhưng task không chạy | Dùng mustRunAfter mà không có dependsOn | Xem graph và thêm dependency nếu cần |
| Maven verify không chạy plugin | Goal chưa bind vào lifecycle hoặc plugin chỉ nằm trong pluginManagement | Xem effective POM và log goal |
| Maven test chạy nhưng integration test không chạy | Failsafe chưa cấu hình hoặc chỉ gọi phase test | Kiểm tra plugin execution và chạy verify |
| Scanner không nhận coverage | Report path hoặc format không đúng | Kiểm tra XML và property scanner |
| Gate lấy kết quả cũ | Chưa đợi analysis hiện tại hoặc sai task ID | Đối chiếu commit và analysis ID |
| Local build Passed nhưng PR Failed | Server-side gate có điều kiện khác | Đọc chi tiết gate và New Code metric |
| CI khác máy developer | JDK, wrapper, plugin hoặc dependency không nhất quán | So sánh toolchain và lock/version configuration |
| Một module không có coverage | Module không có source/test hoặc report aggregation thiếu | Xác minh N/A hay Missing và module scope |

## 15. Những sai lầm cần tránh

1. **Giả định check tự chạy mọi plugin:** cần xác minh task graph.
2. **Giả định verify tự chạy mọi plugin goal:** chỉ goal đã bind hoặc được gọi mới thực thi.
3. **Dùng mustRunAfter thay cho dependsOn:** task phụ có thể không được lên lịch.
4. **Đọc coverage trước khi report được tạo:** dẫn đến Missing hoặc dữ liệu cũ.
5. **Coi scanner upload thành công là gate Passed:** server có thể chưa xử lý xong.
6. **Không phân biệt local check và remote gate:** khó xác định nguyên nhân thất bại.
7. **Dùng plugin version không cố định:** kết quả có thể thay đổi không kiểm soát.
8. **Bỏ qua integration test:** gọi mvn test thay vì verify khi policy cần integration-test.
9. **Không kiểm tra multi-module:** một số module có thể bị bỏ sót.
10. **Trộn report giữa các commit:** tạo kết quả coverage sai.
11. **Đưa token vào file build:** có nguy cơ lộ credential.
12. **Dùng một ngưỡng cho mọi module:** không phản ánh baseline và rủi ro.
13. **Coi report thiếu là N/A:** che giấu lỗi pipeline.
14. **Không kiểm tra task/goal thực sự được thực thi:** build xanh không chứng minh mọi kiểm tra bắt buộc đã chạy.

## 16. Checklist tích hợp Java inspection

Trước khi đưa Gradle hoặc Maven vào CI, hãy kiểm tra:

- [ ] Đã chọn đúng điểm lifecycle: Gradle check hoặc Maven verify.
- [ ] Đã xác định plugin và task/goal cần chạy.
- [ ] Task hoặc goal thực sự được nối vào lifecycle.
- [ ] Gradle dependency dùng đúng dependsOn, mustRunAfter hoặc finalizedBy.
- [ ] Maven plugin goal được bind vào phase phù hợp.
- [ ] Unit test và integration test chạy theo chính sách.
- [ ] Coverage agent được kích hoạt khi test chạy.
- [ ] JaCoCo XML report được tạo và có thể đọc.
- [ ] Static analysis report được tạo nếu scanner cần nhập.
- [ ] Report path khớp scanner configuration.
- [ ] Multi-module report bao phủ đúng module.
- [ ] JDK, Gradle/Maven wrapper và plugin version được quản lý.
- [ ] Scanner chạy sau khi đầu vào bắt buộc sẵn sàng.
- [ ] Server analysis được chờ đến trạng thái cuối cùng.
- [ ] Quality Gate result thuộc đúng commit và analysis ID.
- [ ] CI phân biệt build/test failure với Quality Gate failure.
- [ ] Credential được lưu trong secret store.
- [ ] Artifact và log có thể truy vết theo pipeline run.
- [ ] Missing, Invalid, Pending và N/A được xử lý riêng.
- [ ] PR hiển thị nguyên nhân và hành động tiếp theo.

## Kết luận

Gradle check và Maven verify cung cấp điểm tích hợp để gom các bước xác minh Java vào một quy trình thống nhất. Với Gradle, cần hiểu task graph và dùng đúng dependsOn, mustRunAfter hoặc finalizedBy; với Maven, cần bind plugin goal vào lifecycle phase hoặc gọi tường minh. Test, static analysis và JaCoCo report phải được tạo trước khi scanner sử dụng chúng. Phân tích server-side thường là bước riêng và cần chờ hoàn tất trước khi đọc Quality Gate. Khi nhóm xác minh task/goal thực sự chạy, report đúng định dạng và revision, quản lý multi-module cùng phiên bản toolchain, và phân biệt lỗi build với lỗi gate, continuous inspection có thể trở thành một phần ổn định của quy trình Java từ local development đến PR và CI.
