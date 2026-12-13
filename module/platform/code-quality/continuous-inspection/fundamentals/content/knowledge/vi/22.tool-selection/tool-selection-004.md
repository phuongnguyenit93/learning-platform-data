# Vai trò của JaCoCo trong cung cấp dữ liệu độ bao phủ

Trong module **CODE_QUALITY_CONTINUOUS_INSPECTION_FUNDAMENTALS**, nhóm tích hợp đánh giá chất lượng mã liên tục vào commit, pull request (PR) và CI bằng rule, quality profile, quality gate cùng các chỉ số coverage, duplication và complexity. Để quality gate đánh giá coverage, pipeline cần một nguồn dữ liệu cho biết những phần mã nào đã được thực thi trong quá trình kiểm thử. Với các dự án Java chạy trên JVM, **JaCoCo** là công cụ phổ biến để thu thập và xuất dữ liệu độ bao phủ đó.

JaCoCo không tự tạo test và cũng không quyết định chất lượng của test. Nó instrument bytecode trong JVM, ghi nhận các probe được thực thi khi chương trình chạy, rồi dùng dữ liệu thực thi cùng class files để tạo báo cáo coverage. Báo cáo có thể được developer đọc trực tiếp hoặc được nền tảng phân tích chất lượng nhập vào để tính metric và đánh giá Quality Gate.

Muốn sử dụng JaCoCo đúng cách, cần hiểu ba thành phần cốt lõi: **execution data** được thu trong lúc test chạy, **class files** tương ứng với lần chạy đó và **source files** dùng để ánh xạ kết quả về dòng mã. Nếu report thiếu dữ liệu, dùng nhầm class files hoặc thuộc revision khác, coverage có thể sai hoặc không thể tạo. Bài học này giải thích vai trò của JaCoCo, các loại coverage counter, cách tích hợp với Gradle và Maven, cách đưa XML report vào CI, những giới hạn cần hiểu và tiêu chí lựa chọn công cụ.

## 1. JaCoCo đảm nhiệm phần nào trong continuous inspection?

JaCoCo là thư viện và bộ công cụ đo Java Code Coverage. Nó cung cấp dữ liệu về phần bytecode hoặc mã nguồn được thực thi trong các lần chạy chương trình. Trong quy trình continuous inspection, JaCoCo thường đảm nhiệm ba việc:

1. Thu thập dữ liệu thực thi khi test chạy trên JVM.
2. Tạo report từ execution data và class files.
3. Cung cấp report cho developer, CI hoặc nền tảng phân tích chất lượng.

JaCoCo thường được tích hợp với build tool thay vì được developer gọi thủ công trong từng lần chạy test. Gradle và Maven có plugin giúp gắn Java agent, thu thập dữ liệu, tạo report và có thể kiểm tra ngưỡng coverage cục bộ.

### 1.1. Vị trí của JaCoCo trong chuỗi kiểm tra

~~~mermaid
flowchart TD
    A["Source code và test"] --> B["Gradle / Maven build"]
    B --> C["JVM chạy test với JaCoCo agent"]
    C --> D["Execution data"]
    B --> E["Compiled class files"]
    A --> F["Source files"]
    D --> G["JaCoCo report generation"]
    E --> G
    F --> G
    G --> H["HTML / XML / CSV report"]
    H --> I["Developer review và CI artifact"]
    H --> J["Scanner nhập coverage"]
    J --> K["Quality metrics và Quality Gate"]
~~~

JaCoCo cung cấp dữ liệu coverage; scanner hoặc nền tảng chất lượng chịu trách nhiệm phân tích các rule khác và đánh giá policy tổng thể. Không nên nhầm JaCoCo với một static analyzer hay quality gate engine.

### 1.2. JaCoCo không thay thế các công cụ khác

| Nhu cầu | JaCoCo có đảm nhiệm không? | Công cụ hoặc bước thường cần thêm |
|---|---|---|
| Đo phần mã được thực thi khi test chạy | Có | JaCoCo agent và report |
| Tạo unit test | Không | JUnit, TestNG hoặc framework test phù hợp |
| Kiểm tra assertion có đúng nghiệp vụ | Không | Test design, review và acceptance tests |
| Phát hiện code smell hoặc bug tiềm ẩn | Không phải mục tiêu chính | Static analysis như SonarQube, SpotBugs, PMD |
| Phát hiện duplication | Không phải mục tiêu chính | Duplication analyzer |
| Đánh giá Quality Gate tổng thể | Không | Nền tảng quản lý quality profile và quality gate |
| Đo coverage của test chạy trên JVM | Có | Cấu hình agent và test task phù hợp |
| Kiểm tra mã native hoặc hệ thống ngoài JVM | Không trực tiếp | Công cụ coverage tương ứng với nền tảng |

JaCoCo là một nguồn dữ liệu trong hệ thống inspection. Coverage là một góc nhìn về kiểm thử, không phải kết luận rằng mã không có bug.

## 2. Cách JaCoCo thu thập dữ liệu coverage

JaCoCo hoạt động dựa trên bytecode đã biên dịch. Trong chế độ phổ biến, JaCoCo Java agent được nạp vào JVM khi test hoặc ứng dụng chạy. Agent instrument class bytecode bằng cách thêm các probe để ghi nhận luồng thực thi.

### 2.1. Từ source code đến execution data

Quy trình khái quát:

1. Java source được compiler biên dịch thành file .class.
2. JVM khởi chạy test với JaCoCo agent.
3. Khi class được nạp, agent instrument bytecode theo cơ chế của JaCoCo.
4. Test gọi các hàm và đi qua các nhánh; probe tương ứng được đánh dấu đã thực thi.
5. JaCoCo lưu execution data, thường vào file .exec.
6. Report task đọc execution data, class files và source files.
7. JaCoCo tạo báo cáo HTML, XML hoặc CSV theo cấu hình.

Ví dụ, test gọi một hàm tính phí và đi qua nhánh khu vực nội thành. JaCoCo có thể ghi nhận probe của đường đi đó đã được thực thi. Nếu nhánh khu vực xa chưa được test chạy qua, nhánh tương ứng có thể được báo là chưa được cover.

### 2.2. Instrumentation không sửa source code

JaCoCo thường instrument bytecode lúc class được nạp vào JVM, vì vậy developer không cần chèn lệnh đếm coverage vào từng hàm. Agent quan sát quá trình thực thi và ghi nhận dữ liệu theo class.

Điều này có một số hệ quả:

- Source code vẫn được giữ nguyên.
- Build cần tạo class files tương ứng với source revision.
- JVM chạy test phải được cấu hình để nạp agent.
- Classloader hoặc cách đóng gói đặc biệt có thể ảnh hưởng việc instrument.
- Dữ liệu coverage cần được ghi ra và được report task đọc lại.

JaCoCo cũng có chế độ offline instrumentation cho những môi trường không thuận tiện dùng Java agent. Cách này cần bước instrument trước khi chạy và quản lý class files phù hợp; phần lớn dự án thông thường có thể bắt đầu với agent mode.

### 2.3. Execution data không phải report hoàn chỉnh

File .exec lưu dữ liệu thực thi theo class và probe. Nó không phải báo cáo HTML có thể đọc trực tiếp, cũng không chứa toàn bộ thông tin source cần thiết để hiển thị dòng mã.

Để tạo report, JaCoCo cần:

- Execution data từ lần chạy.
- Class files nguyên bản được biên dịch từ cùng source revision và tương ứng với bytecode đã chạy. Nếu dùng offline instrumentation, cần giữ class files gốc theo quy trình JaCoCo để tạo report; không dùng nhầm bản đã instrument làm đầu vào phân tích.
- Source files phù hợp để ánh xạ line number.
- Cấu hình package, module và filter nếu có.

Nếu class files đã thay đổi sau test, class ID có thể không còn khớp execution data. Report khi đó có thể bỏ qua dữ liệu hoặc báo mismatch. Vì vậy, hãy tạo report trước khi build lại hoặc thay class files bằng một revision khác.

### 2.4. Debug information và ánh xạ dòng mã

JaCoCo đo trên bytecode nhưng report source line cần metadata line number được compiler ghi vào class files. Nếu biên dịch không có debug information phù hợp, báo cáo ở cấp dòng có thể thiếu hoặc không đầy đủ.

Cần bảo đảm build tạo class files có line number metadata theo cấu hình compiler. Source files được đưa vào report cũng phải đúng phiên bản với class files. Không nên ghép class output của commit mới với source checkout của commit cũ.

## 3. Các loại coverage counter của JaCoCo

JaCoCo cung cấp nhiều counter để mô tả các khía cạnh khác nhau của mức độ thực thi. Mỗi counter có số phần tử **covered** và **missed**. Tỷ lệ coverage được tính theo phần tử tương ứng, không phải tất cả counter đều có cùng đơn vị.

### 3.1. Instruction coverage (C0)

Instruction coverage đo các bytecode instruction đã được thực thi. Đây là mức đo gần bytecode hơn so với dòng mã nguồn.

Ví dụ, một dòng Java có thể được biên dịch thành nhiều bytecode instruction. Một phần instruction có thể được thực thi trong khi phần khác chưa được chạy, nên instruction coverage và line coverage có thể khác nhau.

Instruction coverage hữu ích để xem mức thực thi ở mức thấp, nhưng developer thường dùng line và branch coverage để định vị vùng mã cần test.

### 3.2. Branch coverage (C1)

Branch coverage đo các nhánh điều khiển của cấu trúc if và switch theo cách JaCoCo định nghĩa. Nó giúp nhận biết test đã đi qua các hướng quyết định hay chưa.

Ví dụ:

~~~java
public String shippingZone(boolean remote) {
    if (remote) {
        return "REMOTE";
    }
    return "LOCAL";
}
~~~

Có hai nhánh logic:
- remote == true.
- remote == false.

Nếu test chỉ gọi với true, một nhánh được cover và nhánh còn lại chưa được cover. Line coverage có thể trông khá cao vì các dòng trong nhánh đã chạy một phần, nhưng branch coverage vẫn cho thấy một hướng quyết định chưa được kiểm tra.

JaCoCo không tính việc xử lý exception như một branch trong branch counter. Do đó, branch coverage không phải tổng số mọi đường đi có thể xảy ra trong chương trình.

### 3.3. Line coverage

Line coverage đo dòng source có ít nhất một instruction được thực thi hay chưa, dựa trên line number metadata trong class files.

Một dòng có thể chứa nhiều biểu thức hoặc nhiều instruction. Nếu một instruction trên dòng được thực thi, dòng có thể được tính covered dù một phần biểu thức trên cùng dòng chưa được kiểm tra theo mọi trường hợp.

Line coverage dễ đọc và hữu ích khi xác định vị trí mã chưa được chạy. Tuy nhiên, nó không thể hiện đầy đủ nhánh hoặc điều kiện biên.

### 3.4. Method coverage

Method coverage theo dõi phương thức có được thực thi hay không. Một method được coi là covered khi có ít nhất một instruction trong method được thực thi theo cách JaCoCo xác định.

Method coverage giúp nhận biết các hàm chưa được test gọi tới. Nhưng một method có thể được cover chỉ bằng một lần gọi với một bộ dữ liệu đơn giản, trong khi các nhánh quan trọng khác vẫn chưa được kiểm tra.

### 3.5. Class coverage

Class coverage cho biết class có được thực thi hay không theo counter của JaCoCo. Một class có thể được coi là covered khi ít nhất một method trong class được thực thi.

Class coverage hữu ích ở mức tổng quan, nhưng không đủ để kết luận mọi hành vi của class đã được kiểm thử.

### 3.6. Complexity counter

JaCoCo có thể báo cáo cyclomatic complexity ở cấp method, class hoặc package. Metric này được suy ra từ cấu trúc điều khiển và số nhánh theo mô hình của JaCoCo.

Cyclomatic complexity có thể giúp nhận diện phương thức có nhiều đường đi độc lập cần xem xét trong test. Nó không phải cognitive complexity và không đo trực tiếp mức khó đọc của con người.

### 3.7. Tóm tắt counter

| Counter | Đo điều gì? | Câu hỏi hỗ trợ kiểm thử |
|---|---|---|
| Instructions | Bytecode instruction được thực thi | Có phần instruction nào chưa chạy? |
| Branches | Nhánh if và switch được đi qua | Các hướng quyết định đã được kiểm tra chưa? |
| Lines | Dòng source có instruction được thực thi | Dòng nào chưa được chạy? |
| Methods | Phương thức được thực thi | Có method nào chưa được gọi trong test? |
| Classes | Class được thực thi | Có class nào chưa xuất hiện trong luồng test? |
| Complexity | Cyclomatic complexity theo cấu trúc điều khiển | Method có bao nhiêu đường đi cần cân nhắc? |

Không phải mọi counter đều có ý nghĩa với mọi loại bytecode hoặc ngôn ngữ JVM. Hãy đọc report theo đúng metric và phiên bản JaCoCo đang dùng.

## 4. Coverage được tính như thế nào?

Với một counter, JaCoCo có thể biểu diễn số phần tử covered và missed. Tỷ lệ coverage thường được tính:

\[
\text{Coverage} =
\frac{\text{Covered items}}
{\text{Covered items} + \text{Missed items}}
\times 100\%
\]

Ví dụ, một module có 800 line được cover và 200 line chưa được cover:

\[
\frac{800}{800 + 200} \times 100\% = 80\%
\]

Đây là tỷ lệ line coverage nếu tử số và mẫu số là line counter. Nếu dùng instruction hoặc branch counter, đơn vị và kết quả có thể khác.

### 4.1. Coverage không phải số lượng test

Một bộ test có 200 test case không nhất thiết có coverage cao hơn bộ test 20 case. Một test có thể thực thi nhiều đường đi; nhiều test khác có thể cùng chạy một đường đi.

Coverage đo phần mã được thực thi, không đếm số lượng test để xếp hạng.

### 4.2. Coverage cao không chứng minh assertion tốt

Ví dụ:

~~~java
@Test
void calculatesRefund() {
    refundService.calculate(100, 20);
}
~~~

Test có thể gọi hàm và làm các dòng được cover, nhưng không xác minh kết quả trả về có đúng không. Một assertion cụ thể mới kiểm tra hành vi mong muốn:

~~~java
@Test
void calculatesRemainingRefundAmount() {
    assertEquals(80, refundService.calculate(100, 20));
}
~~~

Ngay cả khi có assertion, test vẫn cần kiểm tra trường hợp biên, dữ liệu không hợp lệ và các nhánh quan trọng. Coverage là tín hiệu giúp tìm phần chưa chạy, không phải bằng chứng đầy đủ về tính đúng đắn.

### 4.3. Branch coverage bổ sung cho line coverage

Giả sử một method có điều kiện if/else. Một test có thể đi qua nhánh true và làm hầu hết dòng trong method được thực thi. Nhưng nhánh false vẫn chưa được kiểm tra. Line coverage có thể không làm rõ thiếu sót này bằng branch coverage.

Với logic nghiệp vụ quan trọng, nên xem cả line và branch coverage nếu công cụ và report hỗ trợ.

### 4.4. Coverage không thể đạt 100% trong mọi trường hợp một cách có ý nghĩa

Một số dòng hoặc nhánh có thể khó thực thi trong test thông thường, chẳng hạn:
- Defensive code chỉ chạy khi môi trường lỗi đặc biệt.
- Tích hợp phụ thuộc hệ thống bên ngoài.
- Mã khởi động hoặc shutdown.
- Generated hoặc framework code.
- Nhánh không thể xảy ra theo invariant đã được chứng minh.

Cần xác minh trường hợp cụ thể và có lý do cho exclusion hoặc thiết kế test phù hợp. Không nên loại trừ hàng loạt chỉ để đạt một tỷ lệ mong muốn.

## 5. Ba thành phần cần có để tạo JaCoCo report

Một report đáng tin cậy cần sự nhất quán giữa execution data, class files và source files.

### 5.1. Execution data

Execution data thường được ghi trong file .exec. Nó chứa thông tin các probe đã được thực thi cho các class tương ứng.

Các nguồn có thể gồm:
- Unit test.
- Integration test.
- Functional test chạy trên JVM.
- Một lần chạy ứng dụng được cấu hình với JaCoCo agent.

Nếu cần gộp coverage từ nhiều test task, cần bảo đảm mỗi task tạo execution data riêng hoặc dữ liệu được hợp nhất theo cách hỗ trợ.

### 5.2. Class files

Class files phải tương ứng với bytecode được chạy trong lúc thu thập execution data. Nếu build lại sau test và class files thay đổi, report có thể không khớp.

Không nên:
- Chạy test trên commit A rồi lấy class files của commit B.
- Dùng cache chứa class files không tương ứng với source hiện tại.
- Thay build output giữa lúc test và lúc report.
- Trộn execution data từ các phiên bản class không tương thích.

### 5.3. Source files

Source files cho phép report hiển thị tên file, package và dòng mã. Source phải tương ứng với class files và có line number metadata.

Khi source được generated, transformed hoặc compile qua nhiều bước, cần xác định source path mà report task sử dụng. Nếu mapping sai, report có thể chỉ hiển thị class hoặc dòng không đúng như mong muốn.

### 5.4. Kiểm tra sự nhất quán

Trước khi publish report, hãy xác nhận:
- Execution data được tạo từ pipeline run hiện tại.
- Class files thuộc đúng commit.
- Source files thuộc cùng revision.
- Report task dùng đúng class directories.
- Không có dữ liệu cũ bị trộn vào.
- Report có nội dung và các counter hợp lệ.

## 6. Định dạng report và cách sử dụng

JaCoCo hỗ trợ các định dạng report phổ biến:

- **HTML:** phù hợp để developer mở và xem trực tiếp package, class, method, line và branch.
- **XML:** phù hợp để CI hoặc nền tảng phân tích nhập tự động.
- **CSV:** thuận tiện cho xử lý hoặc tổng hợp dữ liệu dạng bảng.

Một dự án thường nên tạo HTML để review và XML để tích hợp máy. Không nên giả định mọi nền tảng đều hỗ trợ CSV hoặc dùng cùng property report path.

### 6.1. HTML report

HTML report giúp developer:
- Xem package và class.
- Xác định dòng được cover hoặc chưa cover.
- Xem branch được thực thi.
- Drill down vào method có coverage thấp.
- Điều tra phần code chưa được test chạy tới.

HTML thường được lưu thành CI artifact để reviewer có thể mở sau khi pipeline kết thúc.

### 6.2. XML report

XML là định dạng thường được dùng để tích hợp với công cụ khác. Scanner có thể đọc report để nhập coverage thay vì tự chạy test.

Cần kiểm tra:
- Định dạng XML mà nền tảng hỗ trợ.
- Property path tương ứng với scanner version.
- Report có được tạo trước scanner không.
- Source mapping có khớp không.
- Report có thuộc đúng project và commit không.

### 6.3. CSV report

CSV có thể hữu ích cho phân tích tùy chỉnh, ví dụ tổng hợp coverage theo package hoặc module. Tuy nhiên, nếu cần import vào nền tảng chất lượng, hãy dùng định dạng được hỗ trợ chính thức. Không tự chuyển CSV thành số liệu khác rồi coi đó là report gốc.

## 7. Tích hợp JaCoCo với Gradle

Gradle cung cấp JaCoCo plugin. Plugin này có thể gắn agent vào task kiểu Test và cung cấp task tạo report hoặc xác minh coverage.

### 7.1. Áp dụng plugin

Ví dụ Kotlin DSL:

~~~kotlin
plugins {
    java
    jacoco
}

repositories {
    mavenCentral()
}

tasks.test {
    useJUnitPlatform()
}
~~~

Khi plugin JaCoCo được áp dụng, Gradle cung cấp cấu hình extension và task liên quan. Hãy quản lý version plugin/tool trong build logic theo chính sách dự án, đồng thời kiểm tra compatibility với JDK và Gradle Wrapper.

### 7.2. Tạo XML và HTML report

Ví dụ:

~~~kotlin
tasks.jacocoTestReport {
    dependsOn(tasks.test)

    reports {
        xml.required.set(true)
        html.required.set(true)
        csv.required.set(false)
    }
}
~~~

jacocoTestReport tạo report từ execution data và class/source inputs. Trong nhiều cấu hình Gradle, report task không tự phụ thuộc vào test task; khai báo dependsOn(tasks.test) giúp bảo đảm test được lên lịch khi gọi report.

Đường dẫn report mặc định thường nằm trong build/reports/jacoco/, nhưng có thể thay đổi theo project, task hoặc cấu hình. Hãy kiểm tra file thật sau khi chạy.

### 7.3. Gắn report vào check

Có thể yêu cầu check phụ thuộc report:

~~~kotlin
tasks.check {
    dependsOn(tasks.jacocoTestReport)
}
~~~

Sau đó chạy:

~~~bash
./gradlew clean check
~~~

Task graph cần thể hiện test và report được thực thi theo thứ tự phù hợp. Nếu dự án có nhiều test task, chẳng hạn unit và integration, hãy xác định report cần dữ liệu từ task nào.

### 7.4. Xác minh ngưỡng coverage cục bộ

Gradle JaCoCo plugin cung cấp task jacocoTestCoverageVerification để kiểm tra rule coverage đã cấu hình.

Ví dụ minh họa:

~~~kotlin
tasks.jacocoTestCoverageVerification {
    dependsOn(tasks.test)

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

Ngưỡng 80% trong ví dụ chỉ để minh họa cấu hình. Nhóm cần chọn ngưỡng theo baseline, loại module và rủi ro. Cũng cần xác minh coverage verification task dùng cùng execution data và class files với report.

### 7.5. Chạy report và kiểm tra task graph

Các lệnh hữu ích:

~~~bash
./gradlew test
./gradlew jacocoTestReport
./gradlew jacocoTestCoverageVerification
./gradlew check --dry-run
~~~

dry-run giúp xem task nào được lên lịch mà không thực thi chúng. Sau khi thực thi, kiểm tra report path và nội dung XML. Đừng coi task có trong build file là bằng chứng nó đã chạy trong CI.

## 8. Tích hợp JaCoCo với Maven

JaCoCo cung cấp Maven plugin với các goal phục vụ thu thập execution data, tạo report, kiểm tra coverage và tổng hợp report.

### 8.1. prepare-agent

Goal prepare-agent cấu hình JaCoCo Java agent cho test process thông qua thuộc tính JVM argument, thường được Maven Surefire sử dụng.

Ví dụ cấu hình rút gọn:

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
  </executions>
</plugin>
~~~

Cần lưu ý nếu POM đã cấu hình argLine cho một agent hoặc JVM option khác. Cấu hình cần giữ lại các tham số cần thiết để không ghi đè JaCoCo agent hoặc ngược lại.

### 8.2. Tạo report ở verify

Có thể bind report goal vào phase verify:

~~~xml
<plugin>
  <groupId>org.jacoco</groupId>
  <artifactId>jacoco-maven-plugin</artifactId>
  <version>VERSION_DUOC_QUAN_LY</version>
  <executions>
    <execution>
      <id>report</id>
      <phase>verify</phase>
      <goals>
        <goal>report</goal>
      </goals>
    </execution>
  </executions>
</plugin>
~~~

Khi chạy:

~~~bash
mvn -B clean verify
~~~

Maven chạy qua các phase trước verify, trong đó test được thực thi và report được tạo ở phase đã bind. Cần kiểm tra effective POM và log để chắc chắn plugin execution được áp dụng cho module mong muốn.

### 8.3. Kiểm tra ngưỡng bằng goal check

JaCoCo Maven plugin có goal check để so sánh counter với rule đã cấu hình. Có thể bind goal này vào verify để làm build thất bại khi coverage không đạt chính sách.

Ví dụ khái niệm:

~~~xml
<execution>
  <id>coverage-check</id>
  <phase>verify</phase>
  <goals>
    <goal>check</goal>
  </goals>
  <configuration>
    <rules>
      <rule>
        <element>BUNDLE</element>
        <limits>
          <limit>
            <counter>LINE</counter>
            <value>COVEREDRATIO</value>
            <minimum>0.80</minimum>
          </limit>
        </limits>
      </rule>
    </rules>
  </configuration>
</execution>
~~~

Ngưỡng 0.80 chỉ minh họa. Trước khi áp dụng, cần xác định phạm vi element, counter và cách tính cho từng module. Không nên áp một ngưỡng tổng duy nhất nếu module có baseline hoặc trách nhiệm khác nhau mà không có lý do.

### 8.4. Integration test và nhiều execution data

Nếu dự án dùng Maven Failsafe cho integration test, có thể cấu hình JaCoCo agent cho integration-test process và tạo report phù hợp. Plugin cung cấp các goal riêng như prepare-agent-integration và report-integration.

Nếu unit test và integration test tạo hai file execution data khác nhau, có thể cần merge trước khi tạo report tổng hợp. Hãy xác định report muốn biểu diễn:
- Chỉ unit test coverage.
- Chỉ integration test coverage.
- Tổng coverage từ cả hai loại test.

Không nên gộp các report mà không ghi rõ phạm vi, vì người đọc có thể hiểu nhầm test nào đã thực thi mã.

## 9. Multi-module và report tổng hợp

Dự án Java thường có nhiều module. Mỗi module có thể có test, class files và execution data riêng. Báo cáo project cần tổng hợp đúng các nguồn.

### 9.1. Vì sao cần aggregation?

Giả sử project có domain, application, infrastructure và api. Nếu chỉ tạo report ở module root mà không cấu hình aggregation, report có thể không bao gồm tất cả class và execution data của các module con. Coverage tổng sẽ không phản ánh toàn project.

### 9.2. Gradle multi-project

Gradle có JaCoCo Report Aggregation plugin để tổng hợp dữ liệu từ các project phụ thuộc theo cấu hình phù hợp. Tùy cách tổ chức, task report tổng hợp có thể được tạo ở project báo cáo.

Cần xác định:
- Module nào tạo test execution data.
- Module nào cung cấp class files.
- Module nào chứa source.
- Test suite nào được đưa vào aggregation.
- Các module có dùng cùng tool version không.
- Có module không có source hoặc không áp dụng coverage không.

Không nên lấy trung bình phần trăm coverage của các module để tạo coverage tổng. Nếu có numerator và denominator, hãy cộng các thành phần rồi tính lại tỷ lệ.

### 9.3. Maven multi-module

Maven JaCoCo plugin có goal report-aggregate để tạo report tổng hợp cho project nhiều module theo cấu hình reactor và dependency phù hợp.

Cần kiểm tra:
- Parent POM và module list.
- Module có tham gia reactor build không.
- Execution data có được thu ở đúng module không.
- Class/source directories có được tìm thấy không.
- Module nào cần loại trừ và vì sao.
- Report aggregate được tạo trước khi scanner chạy không.

### 9.4. Ví dụ tổng hợp có trọng số

| Module | Lines to cover | Covered lines | Coverage |
|---|---:|---:|---:|
| domain | 100 | 90 | 90% |
| application | 300 | 240 | 80% |
| infrastructure | 600 | 420 | 70% |
| Tổng | 1.000 | 750 | 75% |

Coverage tổng là:

\[
\frac{90 + 240 + 420}{100 + 300 + 600}
\times 100\% = 75\%
\]

Trung bình cộng 90%, 80% và 70% là 80%, nhưng đó không phải tỷ lệ trên tổng số dòng. Report aggregate giúp tổng hợp dựa trên các phần tử thực tế thay vì trung bình phần trăm không có trọng số.

## 10. Đưa JaCoCo XML vào continuous inspection

Nền tảng phân tích chất lượng thường cần report XML để nhập coverage. Scanner không nhất thiết tự chạy test hoặc instrument code; nó có thể đọc report đã được tạo từ bước build.

Một pipeline tham khảo:

1. Checkout đúng commit.
2. Thiết lập JDK và Gradle/Maven Wrapper.
3. Chạy test với JaCoCo agent.
4. Tạo XML report.
5. Xác minh report tồn tại và hợp lệ.
6. Publish report như artifact nếu scanner chạy ở job khác.
7. Chạy scanner với property chỉ đúng report path.
8. Chờ analysis hoàn tất.
9. Đọc coverage và Quality Gate của đúng analysis.
10. Publish trạng thái PR.

### 10.1. Đường dẫn report thường gặp

Với Gradle, đường dẫn mặc định thường có dạng:

~~~text
build/reports/jacoco/test/jacocoTestReport.xml
~~~

Với Maven, đường dẫn mặc định thường có dạng:

~~~text
target/site/jacoco/jacoco.xml
~~~

Đây chỉ là đường dẫn phổ biến. Multi-module, task name, report output configuration hoặc aggregation có thể làm đường dẫn khác. Luôn kiểm tra file thực tế trong CI.

### 10.2. Cấu hình scanner

Ví dụ property cho scanner có thể trỏ đến JaCoCo XML report. Tên property phụ thuộc nền tảng và phiên bản scanner. Với SonarQube Java analyzer, property thường dùng là sonar.coverage.jacoco.xmlReportPaths.

Ví dụ minh họa:

~~~properties
sonar.coverage.jacoco.xmlReportPaths=build/reports/jacoco/test/jacocoTestReport.xml
~~~

Với Maven, đường dẫn có thể là:

~~~properties
sonar.coverage.jacoco.xmlReportPaths=target/site/jacoco/jacoco.xml
~~~

Không nên cấu hình đường dẫn theo ví dụ mà chưa xác nhận report task tạo file ở đó. Nếu report không được tìm thấy, scanner có thể hoàn tất phân tích source nhưng không có coverage data; cần kiểm tra log import report và không coi coverage thiếu là 0% hoặc Passed.

### 10.3. XML report phải thuộc đúng revision

Report được tạo từ class files và source của một revision cụ thể. Nếu scanner phân tích revision khác, coverage mapping có thể sai hoặc không khớp.

Trong CI nhiều job:
- Gắn artifact với pipeline run ID và commit SHA.
- Publish XML report từ job test.
- Tải đúng artifact ở job scanner.
- Không lấy artifact latest của branch.
- Không build lại source theo cách làm thay đổi class files giữa hai bước mà không tạo lại report.

### 10.4. Thiếu report phải được xử lý như thiếu bằng chứng

Nếu coverage là điều kiện bắt buộc:
- Report không tồn tại → Missing.
- Report rỗng hoặc parse lỗi → Invalid.
- Report thuộc commit khác → Invalid.
- Analysis đang xử lý → Pending.
- Coverage đo được nhưng thấp hơn ngưỡng → Failed.
- Coverage đo được và đạt ngưỡng → Passed.

Không nên tự đặt coverage thành 0 hoặc N/A chỉ vì scanner không tìm thấy report. N/A chỉ hợp lệ khi metric thực sự không áp dụng theo policy.

## 11. JaCoCo trong PR và New Code

JaCoCo thu thập coverage theo lần chạy test. Việc xác định New Code thuộc về nền tảng phân tích và baseline, không phải JaCoCo tự quyết định dòng nào mới.

Một PR có thể:
- Chạy test trên toàn module và tạo Overall coverage report.
- Gửi report cho scanner.
- Scanner so sánh source với baseline và tính coverage trên New Code nếu nền tảng hỗ trợ.

JaCoCo cung cấp dữ liệu coverage đầu vào; nền tảng quyết định cách ánh xạ metric vào New Code hoặc Overall Code.

### 11.1. Không nhầm report coverage với New Code coverage

Một XML report JaCoCo có thể chứa coverage cho toàn bộ class scope trong lần chạy. Scanner dùng source diff và baseline để tính metric theo New Code theo khả năng hỗ trợ của nền tảng.

Do đó:
- Không tự cắt XML report theo diff nếu scanner đã xử lý New Code.
- Không lấy tỷ lệ Overall rồi gọi đó là New Code coverage.
- Ghi rõ baseline và scope.
- Kiểm tra scanner có nhận đúng PR metadata và SCM history không.

### 11.2. Test cho dòng được sửa

Một dòng legacy được chỉnh sửa có thể thuộc New Code theo cách nền tảng xác định. Test cần bao phủ logic mới hoặc thay đổi để New Code coverage phản ánh đúng phần sửa.

Nếu PR chỉ sửa một điều kiện nhưng không có test cho nhánh mới, coverage New Code có thể thấp dù Overall coverage vẫn cao. Đây là tín hiệu để bổ sung test cho thay đổi.

### 11.3. New Code gate và Overall trend

Quality Gate của PR có thể tập trung vào New Code coverage, trong khi dashboard theo dõi Overall coverage. Hai con số có thể khác nhau và cần được trình bày riêng.

Ví dụ:
- New Code coverage: 92%.
- Overall coverage: 68%.

PR có thể đạt gate theo policy trong khi codebase vẫn còn nợ test cũ. Nhóm cần giữ kế hoạch cải thiện Overall coverage thay vì kết luận toàn dự án đã đạt 92%.

## 12. Những giới hạn cần hiểu khi đọc JaCoCo report

### 12.1. Coverage không chứng minh tính đúng đắn

JaCoCo chỉ cho biết phần mã được thực thi. Nó không biết kết quả nghiệp vụ có đúng hay không, assertion có đủ mạnh không hoặc test có phát hiện lỗi hay không.

Một test có thể chạy qua mọi dòng nhưng không kiểm tra kết quả. Vì vậy, coverage phải đi cùng chất lượng test và review.

### 12.2. Coverage không đảm bảo mọi tổ hợp đầu vào

Một hàm có nhiều điều kiện có thể có nhiều tổ hợp dữ liệu. Branch coverage cho biết các nhánh điều khiển được đi qua theo counter, nhưng không chứng minh mọi tổ hợp đầu vào, trạng thái hoặc tương tác đã được test.

Với logic quan trọng, cần thiết kế test theo equivalence partitions, boundary values, state transitions hoặc property-based testing khi phù hợp.

### 12.3. Branch coverage không bao gồm mọi loại luồng

JaCoCo branch counter tập trung vào nhánh if và switch theo định nghĩa của công cụ; xử lý exception không được tính như branch. Vì vậy, không nên diễn giải branch coverage là tỷ lệ mọi đường đi có thể xảy ra.

### 12.4. Code sinh tự động và mã framework

Bytecode có thể chứa class, method hoặc instruction do compiler, framework hoặc generator tạo ra. JaCoCo có một số bộ lọc cho cấu trúc compiler-generated, nhưng phạm vi filter phụ thuộc phiên bản và loại bytecode.

Nếu cần loại mã sinh tự động khỏi báo cáo, hãy dùng cấu hình exclusions có phạm vi rõ và kiểm tra tác động đến source scope. Không nên loại toàn bộ package chỉ vì report khó đọc.

### 12.5. Mã không chạy trong JVM test

JaCoCo không đo trực tiếp:
- Native code.
- JavaScript chạy trong browser.
- Mã chạy trên runtime không tương thích.
- Hành vi hệ thống bên ngoài không được instrument.

Nếu ứng dụng có nhiều ngôn ngữ hoặc runtime, cần công cụ coverage riêng cho từng phần và quy tắc tổng hợp rõ ràng.

### 12.6. Forked JVM và process riêng

Nếu test runner khởi chạy JVM riêng hoặc ứng dụng được test chạy trong process khác, cần bảo đảm JaCoCo agent được truyền vào đúng JVM. Nếu agent chỉ được cấu hình cho process test chính, coverage từ process con có thể không xuất hiện.

Kiểm tra:
- JVM arguments.
- Surefire/Failsafe fork configuration.
- Test container hoặc integration environment.
- File execution data được tạo ở process nào.
- Cách hợp nhất nhiều .exec file.

## 13. Các lỗi thường gặp và cách điều tra

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Không có .exec file | Agent không được nạp hoặc test không chạy | Kiểm tra JVM args, test task và log |
| .exec có nhưng report không có coverage | Class files không khớp execution data | So sánh class output và revision |
| HTML report có nhưng XML không có | XML report chưa được bật | Kiểm tra report configuration |
| Coverage bằng 0 bất thường | Test không chạy qua code, class mismatch hoặc source scope sai | Kiểm tra execution data, class files và test |
| Line coverage thiếu | Debug line information hoặc source mapping không đầy đủ | Kiểm tra compiler debug metadata và source path |
| Branch coverage thấp | Chưa chạy đủ nhánh if/switch | Mở report và bổ sung test nhánh |
| Unit coverage có nhưng integration coverage thiếu | Agent chưa được truyền vào Failsafe hoặc JVM con | Kiểm tra integration test process |
| Module con không có trong report | Report aggregation chưa cấu hình | Kiểm tra module list và execution data |
| Scanner không nhập coverage | XML path hoặc property sai | Kiểm tra file, scanner log và property |
| Coverage thay đổi giữa retry | Artifact hoặc class files từ run khác bị trộn | Đối chiếu commit SHA và pipeline run ID |
| Build xanh nhưng coverage report thiếu | Report task không nằm trong task graph hoặc goal không bind | Kiểm tra Gradle task graph/Maven effective POM |

### 13.1. Kiểm tra Gradle

Các lệnh có thể dùng:

~~~bash
./gradlew clean test
./gradlew jacocoTestReport
./gradlew check --dry-run
~~~

Sau khi chạy, kiểm tra:
- build/jacoco/ hoặc đường dẫn execution data đã cấu hình.
- build/reports/jacoco/.
- Nội dung XML.
- Task có bị skipped không.
- Class files và source có cùng revision không.

### 13.2. Kiểm tra Maven

Các lệnh có thể dùng:

~~~bash
mvn -B clean test
mvn -B verify
mvn help:effective-pom
~~~

Sau khi chạy, kiểm tra:
- File .exec theo cấu hình.
- target/site/jacoco/.
- Plugin execution trong effective POM.
- Surefire/Failsafe có nhận agent arguments không.
- Report XML có dữ liệu không.

## 14. Tiêu chí lựa chọn và triển khai JaCoCo

JaCoCo phù hợp khi dự án cần đo coverage cho mã chạy trên JVM và build/test process có thể tích hợp Java agent hoặc cơ chế instrumentation tương ứng.

Trước khi chọn hoặc chuẩn hóa, hãy xem xét:

### 14.1. Runtime và ngôn ngữ

- Mã có chạy trên JVM không?
- Bytecode version có được JaCoCo version hỗ trợ không?
- Có Java, Kotlin, Scala hoặc ngôn ngữ JVM khác không?
- Source mapping có hoạt động đúng với compiler và plugin hiện tại không?
- Có native code hoặc runtime khác cần công cụ riêng không?

JaCoCo phân tích bytecode JVM, nhưng chất lượng source mapping và cách xử lý cấu trúc sinh ra bởi compiler có thể khác giữa ngôn ngữ và phiên bản.

### 14.2. Build tool và test framework

- Dự án dùng Gradle hay Maven?
- Test chạy bằng JUnit, TestNG hay framework khác?
- Có unit test và integration test không?
- Test có fork JVM hoặc chạy container không?
- Có thể truyền Java agent vào tất cả process cần đo không?
- Plugin version có tương thích JDK và build tool không?

### 14.3. Report và tích hợp CI

- Có cần HTML cho developer và XML cho scanner không?
- Report path có ổn định không?
- Multi-module có cần aggregate không?
- CI có publish và tải artifact giữa job không?
- Report có gắn với đúng commit không?
- Nền tảng chất lượng có hỗ trợ JaCoCo XML không?

### 14.4. Chính sách coverage

- Đo line, branch hay cả hai?
- Quality Gate áp dụng trên New Code hay Overall Code?
- Ngưỡng có dựa trên baseline và rủi ro không?
- Generated code hoặc package nào cần exclusion?
- Ai phê duyệt ngoại lệ?
- Làm sao phân biệt Missing report với coverage thấp?

Không nên chọn JaCoCo chỉ vì một tỷ lệ coverage đẹp. Hãy chọn vì nó cung cấp dữ liệu phù hợp với runtime, test workflow và nền tảng inspection của dự án.

## 15. Ví dụ xuyên suốt: đo coverage cho service hoàn tiền

Một service Java có phương thức tính số tiền hoàn:

~~~java
public BigDecimal refundableAmount(
        BigDecimal paid,
        BigDecimal refunded,
        boolean disputed) {

    if (paid == null || refunded == null) {
        throw new IllegalArgumentException("Amounts are required");
    }

    if (paid.signum() < 0 || refunded.signum() < 0) {
        throw new IllegalArgumentException("Amounts must be non-negative");
    }

    if (disputed || refunded.compareTo(paid) >= 0) {
        return BigDecimal.ZERO;
    }

    return paid.subtract(refunded);
}
~~~

Một bộ test nên kiểm tra:
- Trường hợp còn số tiền có thể hoàn.
- Giao dịch đang tranh chấp.
- Số tiền đã hoàn bằng hoặc vượt số tiền đã thanh toán.
- Dữ liệu null.
- Giá trị âm.

### 15.1. Test có assertion

~~~java
@Test
void returnsRemainingRefundableAmount() {
    assertEquals(
        new BigDecimal("70"),
        service.refundableAmount(
            new BigDecimal("100"),
            new BigDecimal("30"),
            false
        )
    );
}

@Test
void returnsZeroWhenDisputed() {
    assertEquals(
        BigDecimal.ZERO,
        service.refundableAmount(
            new BigDecimal("100"),
            new BigDecimal("30"),
            true
        )
    );
}

@Test
void rejectsMissingAmounts() {
    assertThrows(
        IllegalArgumentException.class,
        () -> service.refundableAmount(null, BigDecimal.ZERO, false)
    );
}
~~~

Đây là ví dụ minh họa; test thực tế cần kiểm tra đầy đủ cả hai giá trị null, các trường hợp âm và quy tắc tiền tệ của nghiệp vụ.

### 15.2. JaCoCo đóng góp dữ liệu gì?

Khi test chạy với agent:
- Các instruction của method được thực thi sẽ được ghi nhận.
- Các nhánh if/switch được đi qua được ghi nhận.
- Line counter cho biết dòng có instruction được chạy.
- Method và class counter cho biết method/class có được thực thi.
- Complexity counter cung cấp cyclomatic complexity theo cấu trúc bytecode.

Developer mở HTML report để xem nhánh hoặc dòng chưa được cover. Scanner có thể nhập XML report để tính New Code coverage và kiểm tra Quality Gate.

### 15.3. Đọc kết quả một cách có trách nhiệm

Nếu line coverage đạt 95% nhưng branch coverage chỉ 60%, cần xem những nhánh nào chưa được test. Nếu cả hai cao nhưng test không có assertion đủ mạnh, coverage vẫn chưa chứng minh hành vi đúng.

Sau khi bổ sung test, chạy lại đúng revision, tạo report mới và xác nhận scanner nhập report đó. Không lấy HTML report của lần chạy cũ để kết luận cho commit mới.

## 16. Checklist triển khai JaCoCo

Trước khi đưa JaCoCo vào CI, hãy kiểm tra:

- [ ] Dự án chạy trên JVM và bytecode được JaCoCo version hỗ trợ.
- [ ] JaCoCo plugin hoặc agent đã được cấu hình.
- [ ] Agent được nạp vào đúng JVM chạy unit/integration test.
- [ ] Execution data được tạo từ test run hiện tại.
- [ ] Class files khớp execution data.
- [ ] Source files khớp class files và có line number metadata.
- [ ] HTML report được bật cho developer review nếu cần.
- [ ] XML report được bật cho scanner integration.
- [ ] Report task được đưa vào Gradle task graph hoặc Maven lifecycle.
- [ ] Multi-module aggregation bao phủ đúng module.
- [ ] Integration test và forked JVM được instrument nếu cần.
- [ ] Report path đúng với scanner configuration.
- [ ] Artifact được publish/tải theo đúng pipeline run.
- [ ] Report thuộc đúng commit SHA và branch.
- [ ] Missing, Invalid, N/A và coverage thấp được phân biệt.
- [ ] New Code và Overall coverage được đọc riêng.
- [ ] Ngưỡng coverage được chọn theo baseline và rủi ro.
- [ ] Exclusions có phạm vi cụ thể và lý do.
- [ ] Test có assertion và kiểm tra nhánh quan trọng.
- [ ] Quality Gate được đọc sau khi server analysis hoàn tất.

## Kết luận

JaCoCo cung cấp dữ liệu coverage cho mã chạy trên JVM bằng cách instrument bytecode và ghi nhận các probe được thực thi. Report được tạo từ execution data, class files và source files tương ứng; các counter như instruction, branch, line, method, class và cyclomatic complexity giúp nhìn các khía cạnh khác nhau của mức độ kiểm thử. Gradle và Maven cung cấp plugin để thu thập dữ liệu, tạo report và kiểm tra ngưỡng, còn scanner có thể nhập XML để đánh giá New Code hoặc Overall Code theo baseline. Coverage không chứng minh test assertions đúng hoặc mọi trường hợp nghiệp vụ đã được kiểm tra. Khi giữ đúng revision, instrument đầy đủ các test process, xác minh report và diễn giải metric trong bối cảnh, JaCoCo trở thành nguồn bằng chứng hữu ích cho continuous inspection và Quality Gate.
