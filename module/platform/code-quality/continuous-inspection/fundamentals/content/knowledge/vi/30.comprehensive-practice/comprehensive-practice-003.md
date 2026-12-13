# Tạo và nhập báo cáo độ bao phủ từ JaCoCo

Coverage (độ bao phủ kiểm thử) cho biết test đã thực thi phần nào của mã nguồn trong một lần chạy. Với dự án Java, JaCoCo là công cụ phổ biến để thu thập dữ liệu thực thi từ JVM và tạo báo cáo line coverage, branch coverage cùng các chỉ số liên quan. Khi tích hợp với nền tảng phân tích chất lượng như SonarQube, nhóm cần tạo báo cáo JaCoCo ở định dạng XML rồi cấu hình scanner đọc đúng file đó.

Quy trình có hai công việc riêng: **JaCoCo đo dữ liệu thực thi và tạo report; scanner nhập report để hiển thị coverage cùng các metric chất lượng**. Scanner không tự chạy unit test hoặc tự suy ra coverage nếu report không được tạo và cung cấp đúng cách. Vì vậy, một pipeline có thể chạy test thành công nhưng dashboard vẫn hiển thị coverage bằng 0 hoặc không có dữ liệu nếu thiếu bước tạo XML, sai đường dẫn hoặc report không khớp với source đang phân tích.

Bài thực hành này hướng dẫn cấu hình JaCoCo với Maven và Gradle, tạo XML report, nhập report vào SonarQube, xử lý dự án nhiều module và chẩn đoán các lỗi thường gặp trong CI.

## 1. Hiểu luồng dữ liệu coverage

JaCoCo thu thập dữ liệu trong lúc JVM chạy test. Agent của JaCoCo được gắn vào tiến trình test để ghi lại class, method, line và branch đã được thực thi. Dữ liệu thô thường được ghi vào file `.exec`. Sau khi test hoàn tất, JaCoCo dùng dữ liệu thực thi cùng bytecode và source tương ứng để tạo báo cáo.

Các thành phần trong luồng:

1. **Test runner:** chạy unit test hoặc integration test.
2. **JaCoCo agent:** ghi nhận dữ liệu thực thi của JVM.
3. **Execution data:** dữ liệu thô, thường có đuôi `.exec`.
4. **JaCoCo report task/goal:** kết hợp execution data, class files và source files để tính coverage.
5. **XML report:** dữ liệu máy đọc được để công cụ phân tích nhập.
6. **HTML report:** báo cáo trực quan để developer xem chi tiết theo package/class/line.
7. **SonarScanner:** đọc XML report và gửi dữ liệu phân tích lên SonarQube.

```mermaid
flowchart TD
    A[Source code và test] --> B[Build tool chạy test]
    B --> C[JaCoCo agent gắn vào JVM]
    C --> D[Execution data .exec]
    D --> E[JaCoCo report goal/task]
    F[Bytecode và source files] --> E
    E --> G[JaCoCo XML report]
    E --> H[JaCoCo HTML report]
    G --> I[SonarScanner import XML]
    I --> J[SonarQube measures và Quality Gate]
    H --> K[Developer xem chi tiết coverage]
```

### Phân biệt các file JaCoCo

| File/định dạng | Vai trò | Dùng để nhập vào SonarQube? |
|---|---|---|
| `.exec` | Dữ liệu thực thi thô do agent ghi | Không trực tiếp bằng thuộc tính XML report |
| `jacoco.xml` | Báo cáo coverage có cấu trúc XML | Có, đây là file thường được cấu hình để scanner nhập |
| `index.html` và các trang HTML | Báo cáo trực quan cho người đọc | Không dùng làm nguồn import coverage |
| CSV | Báo cáo dạng bảng nếu được bật | Không thay thế XML report cho tích hợp này |

Không nên nhầm việc có file `.exec` với việc đã có XML report. File `.exec` chứng minh agent đã ghi dữ liệu, nhưng cần chạy report goal/task để tạo XML.

## 2. Coverage đo điều gì?

JaCoCo cung cấp nhiều counter. Các chỉ số phổ biến gồm:

- **Instruction coverage:** tỷ lệ bytecode instruction đã được thực thi.
- **Line coverage:** tỷ lệ dòng mã có ít nhất một instruction được thực thi.
- **Branch coverage:** tỷ lệ nhánh điều khiển được thực thi, thường liên quan tới `if`, `switch` và biểu thức điều kiện.
- **Method coverage:** tỷ lệ method được gọi.
- **Class coverage:** tỷ lệ class được thực thi.
- **Complexity:** thông tin độ phức tạp được tính từ cấu trúc bytecode; cần hiểu cách JaCoCo định nghĩa counter này.

Ví dụ, một method có điều kiện `if/else` có thể được test đi qua nhánh `if` nhưng chưa đi qua nhánh `else`. Line coverage có thể cao trong khi branch coverage vẫn thấp.

### Công thức khái quát

Với một counter, coverage thường được tính từ số phần tử được cover so với tổng số phần tử có thể đo:

\[
\text{Coverage} = \frac{\text{Covered}}{\text{Covered} + \text{Missed}} \times 100\%
\]

Ví dụ: 80 dòng được cover trên tổng 100 dòng có thể đo thì line coverage là 80%. Đây là ví dụ số học; cách tổng hợp giữa package, module và project do công cụ report quyết định.

Coverage là bằng chứng về việc mã đã được thực thi, không phải bằng chứng rằng test kiểm tra đúng kết quả. Một test có thể gọi method nhưng không có assertion hữu ích. Vì vậy, cần kết hợp coverage với chất lượng assertion, review test, test case theo rủi ro và defect thực tế.

## 3. Cấu hình JaCoCo với Maven

Với Maven, `jacoco-maven-plugin` thường được cấu hình trong `pom.xml`. Goal `prepare-agent` thêm JaCoCo agent vào JVM dùng để chạy test; goal `report` tạo báo cáo sau khi test đã sinh execution data.

### Ví dụ cấu hình trong `pom.xml`

```xml
<build>
    <plugins>
        <plugin>
            <groupId>org.jacoco</groupId>
            <artifactId>jacoco-maven-plugin</artifactId>
            <version>0.8.12</version>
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
                    <configuration>
                        <formats>
                            <format>XML</format>
                            <format>HTML</format>
                        </formats>
                    </configuration>
                </execution>
            </executions>
        </plugin>
    </plugins>
</build>
```

Phiên bản `0.8.12` chỉ là ví dụ minh họa. Hãy chọn phiên bản JaCoCo tương thích với JDK, Maven và chính sách dependency của dự án; pin phiên bản cụ thể và cập nhật có kiểm soát.

Với cấu hình trên, Maven chạy `prepare-agent` trong lifecycle trước test, sau đó goal `report` chạy ở phase `verify`. Đường dẫn mặc định thường là:

```text
target/site/jacoco/jacoco.xml
target/site/jacoco/index.html
```

Hãy kiểm tra cấu hình thực tế vì `destFile`, `outputDirectory`, execution ID hoặc profile có thể làm thay đổi đường dẫn.

### Chạy build và tạo report

```bash
./mvnw -B clean verify
```

Sau khi lệnh hoàn tất, kiểm tra file XML:

```bash
test -s target/site/jacoco/jacoco.xml
```

Trên Windows PowerShell có thể dùng:

```powershell
Test-Path -LiteralPath 'target/site/jacoco/jacoco.xml'
Get-Item -LiteralPath 'target/site/jacoco/jacoco.xml' | Select-Object Length, LastWriteTime
```

Nếu dùng Maven Wrapper, `./mvnw` giúp pipeline sử dụng phiên bản Maven đã khai báo trong repository. Trên Windows có thể gọi `mvnw.cmd`.

### Lưu ý với Surefire/Failsafe và `argLine`

JaCoCo `prepare-agent` thường truyền tham số agent vào thuộc tính `argLine` của Maven Surefire. Nếu dự án tự cấu hình `argLine` để thêm JVM option, cần kết hợp đúng với giá trị JaCoCo đã thiết lập. Ghi đè hoàn toàn `argLine` có thể làm agent không được nạp và file `.exec` không được tạo.

Với integration test dùng Maven Failsafe, cần cấu hình agent/execution data riêng phù hợp, chẳng hạn các goal `prepare-agent-integration` và report tương ứng. Không nên giả định cấu hình unit test tự động thu thập mọi integration test nếu test chạy ở JVM hoặc phase khác.

## 4. Nhập JaCoCo XML vào SonarQube với Maven

Sau khi JaCoCo tạo XML, cấu hình scanner để đọc đúng file. Với Java, thuộc tính thường dùng là:

```properties
sonar.coverage.jacoco.xmlReportPaths=target/site/jacoco/jacoco.xml
```

Có thể đặt thuộc tính trong `pom.xml`:

```xml
<properties>
    <sonar.coverage.jacoco.xmlReportPaths>
        ${project.build.directory}/site/jacoco/jacoco.xml
    </sonar.coverage.jacoco.xmlReportPaths>
</properties>
```

Hoặc truyền trong lệnh scanner:

```bash
./mvnw -B verify sonar:sonar \
  -Dsonar.coverage.jacoco.xmlReportPaths=target/site/jacoco/jacoco.xml
```

Tên thuộc tính cần được xác minh theo phiên bản SonarQube/analyzer Java đang dùng. Với dự án Maven, đường dẫn tương đối thường được giải quyết từ thư mục làm việc/base directory của project/module tương ứng. Nếu dùng multi-module hoặc scanner chạy ở thư mục khác, cần cấu hình đường dẫn đúng cho từng module hoặc report aggregate.

### Thứ tự chạy rất quan trọng

Pipeline cần tạo report trước khi scanner phân tích. Một luồng đúng:

```text
clean
  -> compile
  -> test (JaCoCo agent thu execution data)
  -> JaCoCo report (tạo jacoco.xml)
  -> SonarScanner (nhập jacoco.xml)
  -> server processing và Quality Gate
```

Nếu scanner chạy trước goal `report`, XML có thể chưa tồn tại hoặc vẫn là file cũ từ lần chạy trước. Khi đó coverage không phản ánh test vừa chạy.

## 5. Cấu hình JaCoCo với Gradle

Với Gradle, plugin JaCoCo cung cấp agent cho task test và task tạo báo cáo. Ví dụ Kotlin DSL trong `build.gradle.kts`:

```kotlin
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
        csv.required.set(false)
    }
}
```

Ví dụ Groovy DSL trong `build.gradle`:

```groovy
plugins {
    id 'java'
    id 'jacoco'
}

test {
    useJUnitPlatform()
    finalizedBy jacocoTestReport
}

jacocoTestReport {
    dependsOn test
    reports {
        xml.required = true
        html.required = true
        csv.required = false
    }
}
```

Đường dẫn mặc định của XML report cho task `test` thường là:

```text
build/reports/jacoco/test/jacocoTestReport.xml
```

Chạy:

```bash
./gradlew clean test jacocoTestReport
```

Sau đó xác nhận XML report tồn tại và không rỗng. Tên task, report destination và cấu hình có thể thay đổi theo project.

### Nhập XML vào SonarScanner for Gradle

Cấu hình property:

```kotlin
sonar {
    properties {
        property(
            "sonar.coverage.jacoco.xmlReportPaths",
            layout.buildDirectory.file("reports/jacoco/test/jacocoTestReport.xml").get().asFile.absolutePath
        )
    }
}
```

Đoạn cấu hình minh họa cách cung cấp đường dẫn tuyệt đối trong build script. API của SonarScanner for Gradle thay đổi theo plugin version; hãy dùng cú pháp đúng với phiên bản đang cài và bảo đảm task tạo report hoàn tất trước task phân tích.

## 6. Dự án nhiều module

Trong dự án nhiều module, mỗi module có thể chạy test và tạo execution data riêng. Nếu chỉ cấu hình report ở root nhưng execution data nằm rải rác trong các module, report có thể thiếu dữ liệu hoặc chỉ phản ánh một phần codebase.

Có hai hướng thường gặp:

1. Tạo report riêng cho từng module và cấu hình scanner đọc đúng XML của từng module.
2. Tạo report aggregate kết hợp execution data của các module rồi nhập report tổng hợp.

### Maven `report-aggregate`

JaCoCo Maven Plugin có goal `report-aggregate` để tạo báo cáo tổng hợp từ project và các module liên quan. Thường cần một module aggregator/reporting có dependency tới các module muốn đưa vào báo cáo.

Ví dụ cấu trúc khái quát:

```text
root-project/
  pom.xml
  service-a/
    pom.xml
  service-b/
    pom.xml
  coverage-report/
    pom.xml
```

Trong module `coverage-report`, có thể cấu hình:

```xml
<plugin>
    <groupId>org.jacoco</groupId>
    <artifactId>jacoco-maven-plugin</artifactId>
    <version>0.8.12</version>
    <executions>
        <execution>
            <id>aggregate-report</id>
            <phase>verify</phase>
            <goals>
                <goal>report-aggregate</goal>
            </goals>
            <configuration>
                <formats>
                    <format>XML</format>
                    <format>HTML</format>
                </formats>
            </configuration>
        </execution>
    </executions>
</plugin>
```

Đường dẫn mặc định thường nằm dưới `target/site/jacoco-aggregate/`, ví dụ `jacoco.xml`. Cấu hình dependency giữa aggregator và module, thứ tự reactor và source/class mapping quyết định nội dung report. Cần kiểm tra output thực tế thay vì giả định report đã bao phủ toàn bộ module.

### Gradle multi-project

Với Gradle, có thể dùng cơ chế JaCoCo report aggregation phù hợp với phiên bản Gradle và cấu trúc project. Cần bảo đảm:

- Các test task cần thiết đã chạy.
- Execution data của từng module được thu thập.
- Report aggregation task phụ thuộc vào đúng test task.
- Class và source directories của các module được đưa vào report.
- Scanner đọc XML aggregate hoặc các XML module theo cách đã cấu hình.

Không nên tạo một file XML thủ công bằng cách nối các XML report của module. Hãy dùng task aggregation được hỗ trợ để tổng hợp execution data và metadata đúng cấu trúc.

## 7. Unit test và integration test

Unit test thường chạy trong một JVM/task riêng. Integration test có thể chạy trong JVM khác, container hoặc forked process. Nếu JaCoCo agent không được gắn vào đúng tiến trình, dữ liệu của nhóm test đó sẽ không xuất hiện trong execution data.

Hãy xác định rõ mục tiêu coverage:

- Chỉ unit test.
- Unit và integration test.
- Một số test contract hoặc component test.

Nếu cần kết hợp nhiều lần chạy, cấu hình JaCoCo để các task ghi execution data vào các file phù hợp và tạo report tổng hợp sau khi tất cả test hoàn tất. Tránh để nhiều JVM ghi đè cùng một file execution data nếu cấu hình fork/parallel không hỗ trợ cách ghi đó.

### Kiểm tra agent có hoạt động không

- Xem log test JVM có nhận tham số JaCoCo agent không.
- Kiểm tra file `.exec` có được tạo/cập nhật sau test không.
- Kiểm tra test có thực sự chạy hay bị skip.
- Kiểm tra cấu hình fork của Surefire/Failsafe hoặc Gradle test task.
- Kiểm tra custom JVM args có ghi đè agent argument không.

Nếu file `.exec` tồn tại nhưng report XML không có coverage, vấn đề có thể nằm ở bước report, class/source mapping hoặc việc XML không được tạo từ execution data hiện tại.

## 8. Loại trừ mã không thuộc phạm vi đo

Không phải mọi class trong repository đều cần nằm trong coverage denominator. Generated code, code vendor hoặc adapter được sinh tự động có thể được loại theo chính sách. Tuy nhiên, loại trừ quá rộng có thể làm coverage tăng giả tạo.

Nên xác định:

- Source directories nào là mã sản phẩm.
- Generated source được lưu ở đâu và có thể nhận diện bằng pattern nào.
- Test utility và fixture có được tính hay không.
- Vendor/third-party source có nằm trong repository không.
- Exclusion áp dụng cho JaCoCo report, Sonar analysis hay cả hai.

Exclusion của JaCoCo ảnh hưởng tới dữ liệu/report được tạo. Exclusion của scanner ảnh hưởng tới phạm vi source phân tích. Hai cấu hình này cần nhất quán; nếu loại một class khỏi report nhưng scanner vẫn phân tích nó, kết quả coverage có thể không có dữ liệu cho class đó.

Không nên loại file chỉ vì file có coverage thấp hoặc làm Quality Gate fail. Mọi exclusion cần có lý do, phạm vi hẹp và được review.

## 9. Đưa report vào CI pipeline

Pipeline cần chạy test, tạo XML report và chạy scanner theo đúng thứ tự. Artifact có thể được lưu để chẩn đoán hoặc chuyển giữa các job.

### Ví dụ GitHub Actions với Maven

```yaml
name: verify-and-analyze

on:
  pull_request:
  push:
    branches: [main]

jobs:
  quality:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout
        uses: actions/checkout@v4
        with:
          fetch-depth: 0

      - name: Set up JDK
        uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '21'
          cache: maven

      - name: Build, test and create JaCoCo XML
        run: ./mvnw -B clean verify

      - name: Verify JaCoCo report
        run: test -s target/site/jacoco/jacoco.xml

      - name: Analyze with SonarQube
        env:
          SONAR_TOKEN: ${{ secrets.SONAR_TOKEN }}
        run: >-
          ./mvnw -B sonar:sonar
          -Dsonar.coverage.jacoco.xmlReportPaths=target/site/jacoco/jacoco.xml
```

Đây là ví dụ minh họa. Action version, JDK, scanner plugin, server URL và token phải được cấu hình theo chính sách dự án. Có thể pin action theo commit SHA trong môi trường yêu cầu supply-chain control. Không ghi token vào command hoặc file được commit; dùng secret store. Nếu dùng SonarScanner for Maven, tránh vô tình chạy build/test lần thứ hai nếu pipeline đã tạo report ở một job trước.

### Nếu test và scanner ở hai job khác nhau

Khi tách job, cần chuyển report XML (và các file cần thiết khác theo cấu hình) qua artifact store. Scanner job phải tải đúng artifact từ cùng pipeline/run và commit SHA. Không dùng report coverage được tạo từ một commit khác hoặc artifact “latest” không gắn định danh.

Ví dụ luồng:

```text
Job test:
  checkout commit SHA
  -> build/test với JaCoCo agent
  -> tạo jacoco.xml
  -> upload artifact gắn với run ID và SHA

Job analysis:
  checkout cùng commit SHA
  -> download artifact từ đúng run
  -> xác minh file XML tồn tại
  -> chạy scanner với sonar.coverage.jacoco.xmlReportPaths
```

## 10. Xác minh XML report trước khi nhập

Trước khi chạy scanner, kiểm tra tối thiểu:

1. File XML tồn tại ở đường dẫn được cấu hình.
2. File có kích thước lớn hơn 0 byte.
3. Thời gian sửa file thuộc lần chạy hiện tại.
4. XML có cấu trúc hợp lệ và có counter phù hợp.
5. Report có source/class tương ứng với revision đang phân tích.
6. Report không phải artifact cũ được phục hồi từ cache.

Ví dụ kiểm tra nhanh trên shell:

```bash
REPORT="target/site/jacoco/jacoco.xml"

if [ ! -s "$REPORT" ]; then
  echo "JaCoCo XML report is missing or empty: $REPORT" >&2
  exit 1
fi

grep -m 1 '<report ' "$REPORT"
```

`grep` chỉ là kiểm tra nhanh để xác nhận có report element, không thay thế XML parser hoặc validation đầy đủ. Trong pipeline production, có thể dùng công cụ XML parser để kiểm tra well-formedness và xác minh report có counter cần thiết.

### Kiểm tra report bằng HTML

Mở `index.html` do JaCoCo tạo ra để xem package/class/line. HTML report giúp developer hiểu dòng nào chưa được test; XML report dành cho máy nhập. Nếu HTML có dữ liệu nhưng SonarQube không hiển thị coverage, hãy tập trung kiểm tra property path, scanner log và mapping source.

## 11. Chẩn đoán các lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra và xử lý |
|---|---|---|
| Không có `.exec` | Agent không được nạp, test không chạy hoặc `argLine` bị ghi đè | Kiểm tra test JVM args, Surefire/Failsafe và log |
| Có `.exec` nhưng không có XML | Chưa chạy report goal/task hoặc report task không phụ thuộc test | Chạy `report`/`jacocoTestReport` sau test |
| XML tồn tại nhưng rỗng/không có counter | Không có test execution data hoặc class mapping không khớp | Kiểm tra test, class files và JaCoCo execution data |
| HTML có coverage nhưng SonarQube không có | Scanner không tìm thấy XML hoặc property sai | Kiểm tra `sonar.coverage.jacoco.xmlReportPaths` và scanner log |
| Scanner báo không tìm thấy report | Đường dẫn tương đối tính từ base directory khác dự kiến | Dùng đường dẫn đúng hoặc absolute path; kiểm tra working directory |
| Coverage bằng 0 sau khi đổi CI job | XML không được chuyển qua artifact hoặc tải nhầm run | Kiểm tra artifact name, run ID và commit SHA |
| Một số module có coverage, module khác không | Chỉ report một module hoặc aggregate thiếu dependency/module | Kiểm tra module report và cấu hình aggregation |
| Coverage giảm đột ngột | Test bị skip, source scope đổi, report stale hoặc module bị thêm vào | So sánh test count, source scope, report timestamp và baseline |
| Report không khớp file source | Source path/class mapping không tương ứng workspace scanner | Đồng bộ checkout, module path và revision |
| Integration test không được tính | JaCoCo agent không gắn vào JVM integration test | Cấu hình agent/task riêng và hợp nhất execution data |
| Build báo JaCoCo version không tương thích | JDK/bytecode mới hơn mức JaCoCo hỗ trợ | Nâng JaCoCo lên phiên bản tương thích và chạy lại |

### Chẩn đoán theo thứ tự

- Bước 1: xác nhận test task thực sự chạy và không bị skip.
- Bước 2: xác nhận agent được nạp vào đúng JVM.
- Bước 3: kiểm tra file `.exec` được tạo/cập nhật.
- Bước 4: chạy report goal/task và kiểm tra `jacoco.xml`.
- Bước 5: mở HTML report để xác nhận dữ liệu coverage.
- Bước 6: kiểm tra scanner property và đường dẫn thực tế.
- Bước 7: đọc scanner log để xem XML có được import không.
- Bước 8: xác minh source path, module, commit SHA và report artifact.
- Bước 9: chạy lại analysis và so sánh kết quả với cùng revision.

## 12. Đọc log scanner khi import coverage

Khi XML không được nhập, scanner log thường cho biết property đã được đọc và report path có được tìm thấy hay không. Hãy tìm thông báo liên quan đến JaCoCo XML report, coverage report path, file not found hoặc parse error.

Các câu hỏi cần trả lời:

- Scanner đang chạy ở base directory nào?
- Giá trị `sonar.coverage.jacoco.xmlReportPaths` cuối cùng là gì?
- File có tồn tại trong chính workspace scanner không?
- XML có được parse thành công không?
- Source file trong XML có map tới source file scanner đang phân tích không?
- Report có thuộc đúng commit không?
- Có nhiều report path và một report bị lỗi không?

Không nên chỉ kiểm tra file ở job test rồi kết luận scanner job cũng nhìn thấy file. Nếu hai job dùng workspace khác nhau, report cần được truyền qua artifact và xác minh sau khi download.

## 13. Coverage trên New Code và Quality Gate

Sau khi import thành công, nền tảng chất lượng có thể hiển thị coverage tổng thể và coverage trên New Code tùy cấu hình. Quality Gate có thể đặt điều kiện coverage tối thiểu cho mã mới để khuyến khích test cho phần thay đổi.

Trước khi dùng coverage làm điều kiện chặn merge, hãy xác minh:

- XML report được nhập ổn định cho mọi module cần đo.
- New Code definition và SCM metadata chính xác.
- Coverage được tính trên đúng source scope.
- Test chạy trên cùng commit với scanner.
- Generated code/exclusion được áp dụng nhất quán.
- Nhóm hiểu rằng coverage không đo chất lượng assertion hoặc mức độ phù hợp của test.

Không nên đặt ngưỡng cao tùy ý để làm dashboard đẹp. Hãy dùng baseline, rủi ro nghiệp vụ và năng lực bổ sung test để chọn ngưỡng. Với legacy code, có thể ưu tiên coverage của New Code trong khi lập kế hoạch cải thiện coverage tổng thể theo module.

## 14. Bài thực hành: tạo report và nhập vào SonarQube

Thực hiện trên một dự án Java có unit test và quyền chạy scanner tới một project SonarQube thử nghiệm.

### Phần A: Cấu hình JaCoCo

1. Thêm `jacoco-maven-plugin` vào `pom.xml`.
2. Cấu hình `prepare-agent` để instrument JVM chạy test.
3. Cấu hình goal `report` chạy sau test, ví dụ ở phase `verify`.
4. Bật XML report; có thể bật HTML để kiểm tra trực quan.
5. Chạy `./mvnw clean verify`.
6. Xác nhận `.exec`, `jacoco.xml` và `index.html` được tạo ở vị trí dự kiến.

### Phần B: Kiểm tra report

1. Mở JaCoCo HTML report.
2. Chọn một class có test.
3. Kiểm tra dòng đã cover và chưa cover.
4. Kiểm tra branch coverage nếu class có điều kiện.
5. Đối chiếu test case để xem test có assertion cho hành vi quan trọng không.

### Phần C: Nhập XML

1. Cấu hình `sonar.coverage.jacoco.xmlReportPaths` trỏ tới XML.
2. Chạy scanner sau khi report đã được tạo.
3. Đọc scanner log để xác nhận report được phát hiện và nhập.
4. Đợi server hoàn tất analysis.
5. Mở project dashboard và xem coverage.
6. Nếu không có dữ liệu, kiểm tra path, source mapping và commit SHA.

### Phần D: Thử nghiệm lỗi có kiểm soát

1. Đổi property sang một đường dẫn không tồn tại trong môi trường thử nghiệm.
2. Chạy scanner và quan sát log.
3. Khôi phục đường dẫn đúng.
4. Chạy lại pipeline từ bước tạo report.
5. So sánh kết quả để hiểu khác biệt giữa report missing và coverage thực sự bằng 0.

Không đưa cấu hình đường dẫn sai vào nhánh phát hành hoặc môi trường production. Mục đích là hiểu chẩn đoán trong một thử nghiệm có thể khôi phục.

## 15. Checklist hoàn thành tích hợp JaCoCo

- [ ] JaCoCo version tương thích với JDK và build tool.
- [ ] JaCoCo agent được nạp vào đúng JVM chạy test.
- [ ] Test task thực sự chạy và có kết quả.
- [ ] File execution data `.exec` được tạo/cập nhật.
- [ ] Report goal/task chạy sau test.
- [ ] XML report được bật và tạo ở đường dẫn xác định.
- [ ] HTML report có thể mở để kiểm tra trực quan.
- [ ] Multi-module report bao gồm đúng module cần phân tích.
- [ ] Unit/integration test được tính theo mục tiêu đã xác định.
- [ ] Exclusion không loại bỏ mã nghiệp vụ ngoài ý muốn.
- [ ] `sonar.coverage.jacoco.xmlReportPaths` trỏ tới đúng XML.
- [ ] Scanner chạy sau khi XML report sẵn sàng.
- [ ] Nếu tách job, report được chuyển từ đúng pipeline/run và commit SHA.
- [ ] Scanner log xác nhận report được tìm thấy và nhập.
- [ ] Coverage trên dashboard khớp với report JaCoCo trong phạm vi tương ứng.
- [ ] Quality Gate chỉ dùng coverage sau khi dữ liệu và baseline đã được xác minh.

## Kết luận

Để tích hợp coverage từ JaCoCo, trước tiên cần gắn agent vào JVM chạy test để thu execution data, sau đó tạo XML report từ dữ liệu thực thi, bytecode và source tương ứng. SonarScanner đọc XML thông qua `sonar.coverage.jacoco.xmlReportPaths` sau khi report đã sẵn sàng; HTML report hỗ trợ developer xem chi tiết nhưng không thay XML cho bước import. Với dự án nhiều module hoặc pipeline tách job, cần tổng hợp/chuyển report đúng module, run ID và commit SHA. Khi kiểm tra được agent, `.exec`, XML, đường dẫn scanner và source mapping, nhóm có thể dùng coverage làm bằng chứng cho review và Quality Gate mà không nhầm report thiếu với coverage thực sự thấp.
