# Thu thập dữ liệu bằng công cụ như JaCoCo

Coverage cho biết phần mã đủ điều kiện nào đã được thực thi trong các lần chạy kiểm thử. Để dùng chỉ số này trong kiểm tra chất lượng liên tục, nhóm cần thu thập dữ liệu từ đúng phiên bản mã, tạo báo cáo có thể đọc được và chuyển báo cáo vào hệ thống phân tích hoặc quality gate. Với dự án Java, JaCoCo là một công cụ phổ biến để ghi nhận việc thực thi bytecode và tạo báo cáo coverage.

JaCoCo không tự tạo ra kiểm thử và cũng không chứng minh rằng các kiểm thử xác nhận đúng hành vi. Công cụ thu thập dấu vết thực thi khi test chạy, sau đó đối chiếu dữ liệu đó với bytecode và mã nguồn để tính các chỉ số như instruction, line, branch, complexity, method và class coverage. Vì vậy, quy trình cần có đủ các đầu vào: mã đã biên dịch, JVM chạy test với JaCoCo agent, execution data, file class tương ứng và source để tạo báo cáo dễ đọc.

## Luồng dữ liệu coverage từ test đến quality gate

Một luồng thu thập điển hình gồm các bước:

1. Checkout đúng commit cần đánh giá.
2. Build mã Java và tạo bytecode cho các module cần kiểm tra.
3. Gắn JaCoCo agent vào JVM thực thi test.
4. Chạy unit test, integration test hoặc các nhóm test được chọn.
5. JaCoCo ghi dữ liệu thực thi vào file execution data, thường có phần mở rộng `.exec`.
6. Dùng file `.exec`, bytecode và source để tạo báo cáo XML/HTML.
7. Xác minh báo cáo được tạo đầy đủ và thuộc đúng commit.
8. Chuyển báo cáo XML vào scanner hoặc hệ thống quality gate để đọc coverage.

```mermaid
flowchart TD
    A[Checkout đúng commit] --> B[Compile Java thành bytecode]
    B --> C[Khởi chạy test JVM cùng JaCoCo agent]
    C --> D[Chạy unit và integration tests]
    D --> E[JaCoCo ghi execution data .exec]
    E --> F[Tạo report từ .exec, class và source]
    F --> G[Kiểm tra report XML và phạm vi]
    G --> H[Scanner nhập coverage]
    H --> I[Quality gate đánh giá mã mới hoặc toàn mã]
```

Các bước build và test có thể khác nhau theo Maven, Gradle hoặc cấu hình CI. Nguyên tắc quan trọng là dữ liệu thực thi, bytecode và source phải tương ứng với cùng một phiên bản mã. Báo cáo được tạo từ file class cũ hoặc artifact của commit khác có thể không phản ánh chính xác thay đổi hiện tại.

## JaCoCo thu thập dữ liệu như thế nào?

JaCoCo đo coverage ở mức bytecode Java. Cách dùng phổ biến là on-the-fly instrumentation: Java agent được nạp vào JVM, theo dõi các lớp khi chúng được nạp và chèn probe để ghi nhận những đoạn bytecode đã được thực thi. Có thể dùng chế độ offline instrumentation trong một số môi trường đặc biệt, nhưng pipeline thông thường thường sử dụng agent.

Trong lúc test chạy, agent ghi nhận probe đã được thực thi cho các lớp được instrument. Dữ liệu này được lưu thành execution data, thường là file `jacoco.exec`. File đó chứa thông tin về lớp và các probe đã chạy; nó không phải báo cáo coverage hoàn chỉnh dành cho người đọc.

Để tạo báo cáo, JaCoCo cần đối chiếu execution data với file `.class` của đúng lần build. Khi có source tương ứng và thông tin debug cần thiết, công cụ có thể ánh xạ kết quả về dòng mã và hiển thị các dòng được bao phủ hoặc bị bỏ sót.

### Các đầu vào cần có

| Đầu vào | Vai trò | Nếu thiếu hoặc không khớp |
|---|---|---|
| Mã nguồn Java | Cung cấp nội dung và vị trí dòng để hiển thị báo cáo | Có thể thiếu tên file hoặc thông tin line coverage dễ đọc |
| Bytecode `.class` | Cho biết cấu trúc lớp và lệnh đã được biên dịch | Không thể tạo báo cáo đúng nếu thiếu class hoặc dùng class khác phiên bản |
| JaCoCo agent | Ghi nhận probe trong JVM chạy test | Không có dữ liệu thực thi coverage từ JVM đó |
| Execution data `.exec` | Lưu các probe được thực thi | Không có dữ liệu để tạo report; file rỗng hoặc không đúng build cũng không hữu ích |
| Metadata build | Liên kết module, source root, output directory và dependency | Có thể bỏ sót module hoặc ánh xạ sai đầu vào |
| Test report | Cho biết test nào chạy, thất bại hoặc bị bỏ qua | Khó phân biệt coverage thấp do test chưa chạy hay do test không bao phủ mã |

JaCoCo cần đúng bytecode để đối chiếu dữ liệu thực thi. Khi class được biên dịch lại với nội dung khác, ID của class có thể thay đổi và execution data cũ không còn khớp. Vì vậy, không nên tái sử dụng file `.exec` của một build trước rồi tạo report với class mới.

### Vì sao test phải chạy trong JVM có agent?

Việc chỉ thêm JaCoCo vào build file chưa bảo đảm mọi test đều được đo. Agent phải được gắn vào JVM thực sự thực thi test. Với Maven Surefire hoặc Failsafe, plugin JaCoCo thường cấu hình tham số JVM thông qua `argLine`. Với Gradle, JaCoCo plugin tích hợp với các task kiểu `Test`.

Nếu test được chạy trong một JVM khác, container khác hoặc một task tùy chỉnh không nhận agent, các test đó có thể không tạo execution data. Khi pipeline chạy song song nhiều task hoặc nhiều fork, cần kiểm tra cách mỗi JVM ghi dữ liệu để tránh ghi đè hoặc bỏ sót kết quả.

## Hiểu các counter của JaCoCo

JaCoCo cung cấp nhiều counter. Chúng mô tả những khía cạnh khác nhau của việc thực thi, không phải các cách gọi khác nhau của cùng một tỷ lệ.

| Counter | Ý nghĩa | Cách diễn giải |
|---|---|---|
| Instruction | Số lệnh bytecode được thực thi so với tổng số lệnh được đo | Cung cấp góc nhìn chi tiết ở mức bytecode; có thể thay đổi khi compiler tạo bytecode khác |
| Line | Số dòng source có lệnh được thực thi so với tổng số dòng có thể được ánh xạ | Dễ đọc trong review, phụ thuộc thông tin debug của class |
| Branch | Số nhánh điều khiển được thực thi so với tổng nhánh được JaCoCo nhận diện | Hữu ích với `if` và `switch`; xử lý exception không được tính là branch trong counter này |
| Complexity | Độ phức tạp chu trình được bao phủ so với tổng độ phức tạp theo cách tính của JaCoCo | Cho biết các đường quyết định nào còn chưa được thực thi; không phải thước đo đầy đủ về khả năng bảo trì |
| Method | Số phương thức có ít nhất một lệnh được thực thi so với số phương thức được đo | Một method được gọi chưa có nghĩa mọi nhánh trong method đã được kiểm tra |
| Class | Số lớp có ít nhất một method được thực thi so với số lớp được đo | Cho biết lớp có được chạm tới hay không, không cho biết chất lượng test của lớp |

JaCoCo tính các counter dựa trên bytecode và metadata có sẵn. Ví dụ, line coverage cần thông tin số dòng từ compiler; nếu thiếu debug information, báo cáo theo dòng có thể không đầy đủ. Branch coverage chủ yếu xét nhánh của cấu trúc `if` và `switch`, không phải mọi đường đi có thể xảy ra trong chương trình.

### Line coverage

Line coverage là tỷ lệ dòng mã có ít nhất một lệnh được thực thi. Công thức khái quát:

\[
\text{Line coverage} = \frac{\text{Số dòng được bao phủ}}{\text{Tổng số dòng đủ điều kiện}} \times 100\%
\]

Ví dụ, báo cáo có 200 dòng đủ điều kiện và 160 dòng được bao phủ thì line coverage là 80%. Con số này không cho biết các dòng đó được kiểm tra với bao nhiêu loại đầu vào hoặc assertion có xác nhận kết quả đúng hay không.

Một dòng có thể chứa nhiều lệnh bytecode. Nếu một số lệnh trên dòng đã chạy nhưng một số lệnh khác chưa chạy, JaCoCo có thể biểu diễn dòng đó ở trạng thái một phần được bao phủ. Vì vậy, màu sắc hiển thị trong HTML report có thể cung cấp thêm thông tin so với một tỷ lệ tổng hợp.

### Branch coverage

Branch coverage phản ánh số nhánh điều khiển được thực thi. Với một điều kiện `if`, test cần đi qua cả nhánh đúng và nhánh sai nếu cả hai đều khả thi. Với `switch`, các nhánh được nhận diện cần được xem xét tương ứng.

Ví dụ:

```java
int calculateFee(boolean isPremium, int amount) {
    if (isPremium) {
        return 0;
    }
    if (amount > 1000) {
        return 20;
    }
    return 10;
}
```

Chỉ kiểm thử trường hợp `isPremium = true` chưa bao phủ các nhánh còn lại. Test nên bao gồm khách hàng premium, khách hàng thường với amount lớn hơn ngưỡng và khách hàng thường với amount bằng hoặc thấp hơn ngưỡng. Việc đạt branch coverage vẫn chưa chứng minh tất cả giá trị biên và quy tắc nghiệp vụ đều được xác minh.

### Instruction và complexity coverage

Instruction coverage có thể thay đổi khi compiler hoặc cấu trúc bytecode thay đổi, ngay cả khi source nhìn gần như giống nhau. Đây là counter chi tiết, nhưng line và branch thường dễ liên hệ hơn với thiết kế test.

Complexity counter của JaCoCo dựa trên độ phức tạp chu trình (cyclomatic complexity) được suy ra từ cấu trúc bytecode. Phần complexity chưa được bao phủ có thể gợi ý các đường quyết định chưa được test. Không nên diễn giải nó như một phép đo trực tiếp độ khó bảo trì hoặc chất lượng thiết kế tổng thể.

## Phân biệt execution data, XML report và HTML report

JaCoCo có thể tạo nhiều loại đầu ra với mục đích khác nhau:

| Đầu ra | Mục đích | Đối tượng sử dụng |
|---|---|---|
| `.exec` execution data | Lưu dữ liệu probe được thực thi trong JVM | JaCoCo report task hoặc bước merge dữ liệu |
| XML report | Cung cấp dữ liệu có cấu trúc cho công cụ khác nhập | Scanner, CI và hệ thống phân tích |
| HTML report | Hiển thị lớp, phương thức, dòng và nhánh được bao phủ | Developer và reviewer điều tra chi tiết |
| CSV report | Cung cấp số liệu dạng bảng cho xử lý hoặc tổng hợp | Công cụ báo cáo tùy chỉnh khi cần |

Execution data là dữ liệu thô để tạo report. XML report thường là đầu vào thích hợp cho scanner. HTML report hỗ trợ người đọc tìm vùng chưa được test. Việc có file `.exec` không tự động có nghĩa scanner đã nhận được coverage; pipeline vẫn cần tạo đúng định dạng report và khai báo đường dẫn.

## Cấu hình JaCoCo với Maven

Với Maven, `jacoco-maven-plugin` thường được cấu hình để gắn agent trước khi test chạy và tạo report sau khi build hoàn tất. Ví dụ dưới đây minh họa một cấu hình cơ bản trong `pom.xml`:

```xml
<properties>
    <jacoco.version>0.8.13</jacoco.version>
</properties>

<build>
    <plugins>
        <plugin>
            <groupId>org.jacoco</groupId>
            <artifactId>jacoco-maven-plugin</artifactId>
            <version>${jacoco.version}</version>
            <executions>
                <execution>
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
    </plugins>
</build>
```

`prepare-agent` cấu hình Java agent cho JVM test được Maven plugin hỗ trợ. Goal `report` tạo báo cáo từ execution data và class files sau khi build. Với cấu hình Maven thông dụng, XML report nằm tại `target/site/jacoco/jacoco.xml`, HTML report nằm trong cùng thư mục. Đường dẫn có thể thay đổi nếu dự án tùy chỉnh output directory hoặc report configuration.

Chạy build và test:

```bash
./mvnw clean verify
```

Sau khi `verify` hoàn tất, kiểm tra file report tồn tại và không rỗng. Nếu chạy SonarScanner for Maven trong cùng pipeline, có thể chạy bước phân tích sau khi `verify` đã tạo XML report:

```bash
./mvnw clean verify sonar:sonar
```

Với SonarScanner, thuộc tính thường dùng để chỉ đường dẫn XML là:

```properties
sonar.coverage.jacoco.xmlReportPaths=target/site/jacoco/jacoco.xml
```

Scanner nhập dữ liệu từ XML; nó không thay thế bước chạy test hoặc tạo report của JaCoCo. Hãy dùng tên thuộc tính phù hợp với phiên bản SonarQube/SonarScanner của dự án và kiểm tra log để xác nhận report đã được nhập.

### Lưu ý khi dùng Maven Surefire và Failsafe

Maven Surefire chạy unit test; Failsafe thường chạy integration test. JaCoCo cần được gắn vào JVM của từng nhóm test mà nhóm muốn đo. Nếu cấu hình `argLine` của Surefire/Failsafe bị ghi đè bởi plugin khác, agent có thể không được nạp. Khi đó build vẫn có thể chạy test thành công nhưng không tạo coverage như mong đợi.

Nếu dự án đặt `forkCount=0`, test chạy trong cùng JVM Maven và tham số agent được truyền qua forked JVM có thể không có hiệu lực theo cách cấu hình mặc định. Cần dùng cách tích hợp phù hợp với môi trường chạy test và xác minh execution data thực sự được tạo.

### Kiểm tra ngưỡng bằng JaCoCo Maven Check

JaCoCo có goal `check` để đánh giá các giới hạn trên bundle hoặc phạm vi được cấu hình. Ví dụ sau minh họa ngưỡng line coverage tối thiểu 80% ở cấp bundle:

```xml
<execution>
    <id>coverage-check</id>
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
```

Đây là kiểm tra ngưỡng trên phạm vi JaCoCo được cấu hình. Nó không mặc nhiên giống quality gate chỉ áp dụng cho mã mới trong nền tảng phân tích. Nếu muốn bảo vệ mã mới, cần chọn cơ chế xác định new code phù hợp và cấu hình điều kiện tương ứng ở công cụ quality gate.

## Cấu hình JaCoCo với Gradle

Gradle có JaCoCo plugin tích hợp với các task kiểm thử. Ví dụ Kotlin DSL:

```kotlin
plugins {
    java
    jacoco
}

jacoco {
    toolVersion = "0.8.13"
}

tasks.test {
    finalizedBy(tasks.jacocoTestReport)
}

tasks.jacocoTestReport {
    dependsOn(tasks.test)
    reports {
        xml.required.set(true)
        html.required.set(true)
    }
}
```

Sau khi chạy:

```bash
./gradlew clean test
```

Gradle thường lưu execution data của task test tại `build/jacoco/test.exec`, XML report tại `build/reports/jacoco/test/jacocoTestReport.xml` và HTML report trong `build/reports/jacoco/test/html`. Các đường dẫn có thể khác nếu dự án tùy chỉnh task hoặc source set.

Nếu dự án dùng nhiều task test, chẳng hạn `test`, `integrationTest` hoặc test cho từng source set, cần cấu hình report để lấy execution data từ các task tương ứng. Việc chỉ cấu hình task `test` mặc định có thể bỏ sót integration test hoặc module khác.

### Đặt ngưỡng với Gradle

Task `jacocoTestCoverageVerification` có thể kiểm tra ngưỡng coverage. Ví dụ Kotlin DSL:

```kotlin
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
```

Gradle không tự động gắn task xác minh coverage vào lifecycle `check` trong mọi cấu hình, vì vậy ví dụ trên khai báo quan hệ phụ thuộc rõ ràng. Ngưỡng 80% chỉ là giá trị minh họa; cần chọn ngưỡng phù hợp với dự án và phạm vi đo.

## Thu thập coverage trong dự án nhiều module

Một repository Maven hoặc Gradle có thể chứa nhiều module với source, class files và test riêng. Nếu mỗi module tạo execution data riêng, báo cáo tổng hợp cần bao gồm dữ liệu của tất cả module thuộc phạm vi.

Với Maven, có thể dùng goal `report-aggregate` trong một module tổng hợp để tạo báo cáo từ các module liên quan trong reactor. Cấu hình chính xác phụ thuộc quan hệ module và nơi đặt aggregator. Với Gradle, có thể cấu hình `JacocoReport` task để thu thập execution data và class/source directories từ các task hoặc project cần đưa vào báo cáo.

Khi tổng hợp, cần bảo đảm:

- Mỗi module được build và test theo cùng commit hoặc cùng snapshot mã.
- Execution data của module được đưa vào report tổng hợp.
- Class files và source directories khớp với execution data.
- Không đưa hai phiên bản bytecode khác nhau của cùng lớp vào một báo cáo.
- Mã test, mã sinh tự động và thư viện bên thứ ba được phân loại theo chính sách phạm vi.
- Báo cáo thể hiện rõ module nào được tính và module nào bị loại.

Không nên lấy trung bình cộng các tỷ lệ coverage của từng module để tạo tỷ lệ toàn dự án nếu quy mô module khác nhau. Tỷ lệ tổng hợp nên được tính từ tổng số đơn vị được bao phủ chia cho tổng số đơn vị đủ điều kiện theo cùng loại counter. Ví dụ, coverage tổng thể theo dòng dựa trên tổng dòng được bao phủ và tổng dòng đủ điều kiện của các module, không phải trung bình đơn giản các phần trăm module.

## Kết hợp unit test, integration test và dữ liệu thực thi

Unit test thường bao phủ các thành phần nhỏ trong phạm vi hẹp; integration test kiểm tra tương tác giữa các thành phần; end-to-end test kiểm tra luồng người dùng qua nhiều lớp. Mỗi loại test có thể đóng góp execution data cho cùng bộ mã, nếu được instrument và tổng hợp đúng cách.

Nhóm có thể thu thập coverage từ nhiều nhóm test, nhưng cần tránh các lỗi sau:

- Chạy một nhóm test mà không gắn JaCoCo agent.
- Tạo report trước khi tất cả execution data cần thiết được ghi.
- Dùng class files khác phiên bản với những file đã chạy trong test.
- Ghi đè execution data giữa các task hoặc JVM mà không chủ đích.
- Gộp dữ liệu của các commit khác nhau.
- Tính trùng hoặc bỏ sót module trong báo cáo tổng hợp.

Nếu test chạy trên nhiều JVM hoặc nhiều agent, có thể cần giữ file execution data riêng rồi merge chúng bằng công cụ JaCoCo trước khi tạo report. Khi merge, tất cả dữ liệu cần tương ứng với cùng bytecode. Nếu cùng một lớp được biên dịch khác nhau giữa các job, JaCoCo có thể không ghép được probe theo cách mong đợi.

Coverage từ môi trường production hoặc hệ thống kiểm thử bên ngoài cũng cần được đánh giá riêng về tính tương thích, bảo mật và khả năng tái lập. Không nên trộn dữ liệu thực thi không rõ nguồn vào quality gate của commit.

## Xác minh báo cáo trước khi scanner nhập dữ liệu

Việc tạo ra file XML không đủ để khẳng định coverage hợp lệ. Trước khi chuyển report cho scanner, CI nên kiểm tra một số điều kiện:

1. Report tồn tại ở đúng đường dẫn cấu hình.
2. File không rỗng và parse được theo định dạng XML.
3. Report được tạo sau khi test hoàn tất.
4. Source và bytecode được dùng để tạo report thuộc đúng commit.
5. Các module bắt buộc đều xuất hiện trong báo cáo.
6. Tổng số class, source file hoặc counter không bất thường so với build trước mà không có giải thích.
7. Log JaCoCo không báo lỗi class ID mismatch hoặc không tìm thấy execution data.
8. Scanner xác nhận đã nhập report, thay vì chỉ kết thúc phân tích mà không có coverage.

Với XML, có thể kiểm tra cấu trúc report và các phần tử `package`, `class`, `sourcefile`, `counter`. Không nên sửa thủ công các giá trị trong report để đạt ngưỡng. Nếu báo cáo sai, cần sửa bước tạo dữ liệu hoặc cấu hình nguồn.

### Ví dụ kiểm tra file trong pipeline

Trong PowerShell, có thể kiểm tra nhanh report có tồn tại và có nội dung:

```powershell
$report = "target/site/jacoco/jacoco.xml"

if (-not (Test-Path -LiteralPath $report)) {
    throw "JaCoCo XML report is missing: $report"
}

if ((Get-Item -LiteralPath $report).Length -eq 0) {
    throw "JaCoCo XML report is empty: $report"
}

[xml]$coverage = Get-Content -LiteralPath $report -Raw
if ($null -eq $coverage.report) {
    throw "JaCoCo XML report has no report root element."
}
```

Đoạn kiểm tra này chỉ xác nhận file tồn tại, có nội dung và có root `report`. Nó chưa chứng minh báo cáo thuộc đúng commit hoặc bao phủ đủ module. CI vẫn cần kiểm tra metadata build, log JaCoCo và phạm vi dự án.

## Nhập coverage vào công cụ phân tích và quality gate

JaCoCo tạo báo cáo coverage; nền tảng phân tích sử dụng báo cáo đó để hiển thị metric, so sánh với baseline và đánh giá quality gate. Hai công việc này cần được cấu hình và kiểm tra riêng.

Với SonarScanner cho dự án Java, thuộc tính thường dùng là:

```properties
sonar.coverage.jacoco.xmlReportPaths=target/site/jacoco/jacoco.xml
```

Với dự án nhiều module, có thể khai báo nhiều đường dẫn XML hoặc đường dẫn report tổng hợp theo cú pháp mà phiên bản scanner hỗ trợ. Nên ưu tiên một report tổng hợp có phạm vi rõ ràng nếu dự án cần coverage toàn repository.

Luồng CI thường chạy build và test trước, tạo XML report, rồi mới gọi scanner. Sau khi phân tích, kiểm tra log để xác nhận report đã được nhập. Nếu scanner báo không tìm thấy report, không nên diễn giải coverage là 0 hoặc N/A khi chưa xác minh nguyên nhân.

### Coverage toàn mã và coverage mã mới

JaCoCo report thường phản ánh dữ liệu thực thi trên các class và source được cấu hình. Nó không tự xác định chính sách new code của dự án. Nền tảng phân tích có thể dùng SCM, baseline hoặc định nghĩa new code để tính coverage cho phần thay đổi.

Vì vậy, nhóm cần phân biệt:

- Coverage toàn mã theo report JaCoCo.
- Coverage của mã mới do nền tảng phân tích tính theo baseline và diff.
- Ngưỡng kiểm tra của JaCoCo Maven/Gradle trên bundle hoặc phạm vi cấu hình.
- Điều kiện coverage trong quality gate của nền tảng phân tích.

Các ngưỡng này có thể cùng tồn tại nhưng không nhất thiết đo cùng phạm vi. Một task JaCoCo check đạt không đảm bảo quality gate mã mới đạt, và ngược lại. Cần ghi rõ phạm vi và nguồn dữ liệu của từng điều kiện.

## Coverage cao không đồng nghĩa với kiểm thử tốt

Coverage là bằng chứng về việc mã được thực thi trong các test đã chạy. Nó không đo trực tiếp:

- Assertion có kiểm tra kết quả đúng hay không.
- Test có bao gồm các giá trị biên và trường hợp lỗi hay không.
- Test có phát hiện được regression khi hành vi sai hay không.
- Dữ liệu kiểm thử có đại diện cho dữ liệu thực tế hay không.
- Các yêu cầu bảo mật và nghiệp vụ có được xác minh không.
- Test có ổn định, độc lập và dễ bảo trì không.

Ví dụ, một test có thể gọi phương thức và thực thi toàn bộ dòng mã nhưng không assertion giá trị trả về. JaCoCo ghi nhận coverage cao, trong khi test gần như không bảo vệ hành vi. Một test khác có thể kiểm tra kỹ kết quả nhưng chỉ bao phủ một nhánh; coverage thấp không tự chứng minh test đó kém.

Nhóm nên kết hợp coverage với review test, chất lượng assertion, test hồi quy, mutation testing khi phù hợp và các kiểm tra hành vi khác. Mục tiêu là tạo test có khả năng phát hiện lỗi, không phải chỉ làm cho các dòng mã đổi màu trong HTML report.

## Các nguyên nhân khiến coverage sai hoặc thiếu

| Dấu hiệu | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Không có file `.exec` | Agent không được gắn vào JVM test hoặc test không chạy | Kiểm tra cấu hình agent, `argLine`, task test và log JVM |
| `.exec` tồn tại nhưng report rỗng | Không có probe được ghi, class không khớp hoặc dữ liệu không thuộc phạm vi | Kiểm tra class ID, test JVM và class files |
| XML không được scanner nhập | Đường dẫn sai, report chưa tạo hoặc thuộc tính scanner chưa đúng | Kiểm tra log scanner và `sonar.coverage.jacoco.xmlReportPaths` |
| Line coverage thiếu | Thiếu debug information, source directory sai hoặc class không khớp | Kiểm tra compiler options và source mapping |
| Một số module không có coverage | Module chưa chạy test hoặc execution data chưa được tổng hợp | Kiểm tra task theo module và cấu hình aggregate report |
| Coverage giảm bất thường | Test không chạy, phạm vi tăng, report khác commit hoặc thêm mã chưa test | Đối chiếu commit, test report, danh sách file và baseline |
| Coverage tăng đột ngột | File bị loại khỏi phạm vi, module không được phân tích hoặc mẫu số thay đổi | Kiểm tra exclusions, source roots và số dòng đủ điều kiện |
| Unit test có coverage nhưng integration test không có | Agent chỉ được gắn vào một nhóm JVM | Kiểm tra cấu hình Failsafe hoặc task integration test |
| Kết quả thay đổi giữa local và CI | Khác JDK, build profile, test selection hoặc dependency | So sánh toolchain, task và metadata build |
| Report cũ vẫn được nhập | Artifact cache hoặc đường dẫn không được làm sạch | Chạy clean build và gắn report với commit/build ID |

Không nên khắc phục những lỗi này bằng cách loại trừ toàn bộ module hoặc sửa thủ công report. Trước hết phải xác định bước nào trong chuỗi thu thập không hoạt động.

## Quản lý phạm vi và exclusions

JaCoCo cho phép giới hạn class hoặc package được đưa vào report. Một số mã có thể được loại khỏi phép đo theo chính sách, chẳng hạn mã sinh tự động hoặc mã không thuộc phạm vi ứng dụng. Tuy nhiên, exclusions ảnh hưởng trực tiếp đến mẫu số và có thể làm coverage tăng mà không có test mới.

Khi cấu hình exclusions, cần:

- Nêu rõ lý do loại trừ và loại mã bị ảnh hưởng.
- Dùng pattern hẹp, đúng package hoặc class cần loại.
- Kiểm tra danh sách class thực tế bị loại sau build.
- Không loại mã nghiệp vụ chỉ vì khó viết test.
- Phân biệt loại trừ khỏi coverage với loại trừ khỏi phân tích tĩnh.
- Ghi nhận thay đổi để giải thích vì sao metric trước và sau không còn so sánh trực tiếp.

Nếu một module bị loại khỏi coverage nhưng vẫn được phân tích tĩnh, dashboard cần thể hiện rõ sự khác nhau về phạm vi. N/A chỉ phù hợp khi phép đo thực sự không áp dụng và có bằng chứng; report bị thiếu không phải là lý do hợp lệ để loại trừ.

## Ví dụ: pipeline Java thu thập coverage từ Maven

Giả sử một dịch vụ Java dùng Maven, JUnit và JaCoCo. Mục tiêu là tạo XML report để scanner nhập coverage trong mỗi PR.

Pipeline có thể thực hiện:

1. Checkout commit của PR.
2. Dùng Maven Wrapper và JDK được dự án khai báo.
3. Chạy `clean verify` để compile, chạy test và tạo JaCoCo report.
4. Kiểm tra `target/site/jacoco/jacoco.xml` tồn tại, parse được và có counter.
5. Lưu report như artifact gắn với commit và build ID.
6. Chạy SonarScanner sau khi report được tạo.
7. Kiểm tra log scanner xác nhận coverage report đã được nhập.
8. Đọc coverage mã mới và các điều kiện khác trong quality gate.

Nếu report không tồn tại, pipeline đánh dấu bước thu thập coverage bị lỗi và yêu cầu điều tra. Nếu report hợp lệ nhưng coverage thấp hơn ngưỡng, đây là kết quả chất lượng không đạt. Hai trạng thái cần thông báo riêng để developer biết nên sửa test hay sửa pipeline.

## Checklist triển khai JaCoCo trong CI

- [ ] Pipeline checkout đúng commit và dùng JDK/toolchain phù hợp.
- [ ] Tất cả module cần đo được compile thành công.
- [ ] JaCoCo agent được gắn vào JVM thực thi từng nhóm test cần đo.
- [ ] Unit test và integration test được chạy theo phạm vi đã định nghĩa.
- [ ] Execution data `.exec` được tạo và không bị ghi đè hoặc bỏ sót ngoài ý muốn.
- [ ] Report được tạo từ execution data và đúng class files của cùng build.
- [ ] Source directory và thông tin debug đủ để tạo line report.
- [ ] XML report được bật và có đường dẫn rõ ràng.
- [ ] Report được kiểm tra tồn tại, parse được và bao phủ đủ module bắt buộc.
- [ ] Scanner được cấu hình đúng đường dẫn XML và xác nhận đã nhập dữ liệu.
- [ ] Coverage toàn mã được phân biệt với coverage mã mới.
- [ ] Exclusions có lý do, phạm vi hẹp và được rà soát.
- [ ] Quality gate phân biệt report thiếu với coverage thực sự không đạt.
- [ ] Report và log được gắn với commit/build ID để truy vết.

## Kết luận

Để thu thập coverage đáng tin cậy cho Java, nhóm cần gắn JaCoCo agent vào JVM chạy test, lưu execution data, tạo XML/HTML report từ đúng bytecode và source, rồi chuyển XML vào scanner hoặc quality gate. Các counter instruction, line, branch, complexity, method và class phản ánh những khía cạnh khác nhau của việc thực thi; không counter nào chứng minh test có assertion tốt hoặc kiểm tra đầy đủ nghiệp vụ. Khi CI kiểm tra tính đầy đủ, tính đồng bộ và phạm vi của báo cáo, đồng thời phân biệt lỗi thu thập với coverage thấp, nhóm có thể dùng coverage như một bằng chứng hữu ích để cải thiện chất lượng kiểm thử và kiểm soát mã mới.
