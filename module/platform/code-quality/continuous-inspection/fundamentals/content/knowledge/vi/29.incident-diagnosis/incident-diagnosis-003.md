# Không có độ bao phủ do sai đường dẫn hoặc thiếu báo cáo

Trong module **CODE_QUALITY_CONTINUOUS_INSPECTION_FUNDAMENTALS**, nhóm tích hợp đánh giá chất lượng mã liên tục vào commit, pull request (PR) và CI bằng rule, quality profile, quality gate cùng các chỉ số coverage, duplication và complexity. Coverage giúp nhận biết phần mã đã được thực thi trong các lần kiểm thử. Để scanner hoặc nền tảng phân tích chất lượng sử dụng được metric này, pipeline phải tạo đúng báo cáo, lưu báo cáo ở vị trí có thể truy cập và cấu hình scanner đọc đúng file.

Một tình huống thường gặp là build và test đều thành công nhưng trang phân tích không hiển thị coverage, hoặc coverage bị báo là không có dữ liệu. Nguyên nhân có thể là report chưa được tạo, định dạng report không phù hợp, đường dẫn sai, task tạo report chưa chạy, artifact không được chuyển giữa các job, scanner chạy ở thư mục khác, hoặc report không thuộc revision đang phân tích.

Cần tách hai chặng chẩn đoán: **tạo báo cáo coverage** và **nhập báo cáo vào scanner**. Nếu report chưa được tạo, hãy điều tra test task, JaCoCo agent và report task. Nếu report đã tồn tại, hãy kiểm tra định dạng, nội dung, đường dẫn, quyền truy cập, project base directory và log import. Không nên kết luận coverage bằng 0 chỉ vì scanner không tìm thấy report: không có dữ liệu là trạng thái Missing, khác với một phép đo hợp lệ có số dòng được cover bằng 0.

Bài học này hướng dẫn xác định đúng triệu chứng, lần theo luồng dữ liệu từ test đến Quality Gate, kiểm tra Gradle/Maven, cấu hình JaCoCo XML, xử lý CI nhiều job và multi-module, đọc log scanner, phân biệt Missing với Measured Zero và xây dựng checklist để khôi phục coverage report đáng tin cậy.

## 1. Hiểu luồng dữ liệu coverage

Với dự án Java chạy trên JVM, JaCoCo thường được dùng để thu thập dữ liệu độ bao phủ. JaCoCo agent quan sát bytecode trong lúc JVM chạy test và ghi execution data. Report task kết hợp dữ liệu đó với class files và source files tương ứng để tạo báo cáo.

Trong pipeline inspection, luồng thường có các bước:

1. Build biên dịch source thành class files.
2. Test chạy trên JVM có nạp JaCoCo agent.
3. JaCoCo ghi execution data, thường là file có đuôi .exec.
4. Report task đọc execution data, class files và source files.
5. Report task tạo HTML/XML/CSV theo cấu hình.
6. CI lưu hoặc chuyển XML report đến job phân tích.
7. Scanner đọc XML report và gắn coverage vào đúng project, branch và commit.
8. Nền tảng cập nhật metric và đánh giá Quality Gate.

~~~mermaid
flowchart TD
    A["Checkout source đúng commit"] --> B["Build và compile"]
    B --> C["JVM chạy test với JaCoCo agent"]
    C --> D["Execution data (.exec)"]
    B --> E["Class files"]
    A --> F["Source files"]
    D --> G["JaCoCo report task"]
    E --> G
    F --> G
    G --> H["JaCoCo XML report"]
    H --> I["CI artifact / workspace"]
    I --> J["Scanner đọc XML"]
    J --> K["Coverage metric"]
    K --> L["Quality Gate"]
~~~

Nếu coverage không xuất hiện, hãy xác định bước đầu tiên trong chuỗi không tạo ra đầu vào mong đợi. Đừng bắt đầu bằng cách thay ngưỡng Quality Gate, vì gate chỉ đánh giá metric sau khi dữ liệu được nhập.

### 1.1. Phân biệt các loại file JaCoCo

| File hoặc định dạng | Vai trò | Có thể dùng trực tiếp để nhập coverage XML không? |
|---|---|---|
| Execution data, thường là .exec | Ghi nhận probe đã thực thi trong JVM | Không |
| HTML report | Báo cáo để developer đọc trong trình duyệt | Thường không |
| XML report | Dữ liệu có cấu trúc để scanner nhập | Có, nếu scanner hỗ trợ JaCoCo XML |
| CSV report | Dữ liệu dạng bảng cho xử lý tùy chỉnh | Không thay thế XML nếu scanner yêu cầu XML |

Một lỗi phổ biến là thấy file .exec hoặc HTML đã tồn tại rồi cho rằng scanner sẽ tự có coverage. Scanner thường cần đúng định dạng được hỗ trợ, chẳng hạn JaCoCo XML đối với Java analyzer của SonarQube.

### 1.2. Coverage report không phải test report

Test report thường cho biết test nào chạy, test nào pass/fail hoặc bị skip. Coverage report cho biết mã nào được thực thi trong quá trình test. Hai loại report có liên quan nhưng không thay thế nhau.

Build xanh chỉ chứng minh các task được cấu hình đã hoàn tất theo kết quả của chúng. Nó không chứng minh:
- JaCoCo agent đã được nạp vào đúng JVM.
- Execution data đã được ghi.
- XML report đã được tạo.
- Scanner đã nhập report.
- Report thuộc đúng commit.

### 1.3. Ba đầu vào phải tương ứng

Để report ánh xạ chính xác, cần dùng:
- Execution data từ lần chạy test cần đo.
- Class files nguyên bản được biên dịch từ cùng source revision.
- Source files tương ứng với class files.

Nếu class files bị build lại từ commit khác, execution data có thể không khớp class ID. Nếu source path không đúng, report có thể thiếu thông tin dòng mã. Hãy giữ các đầu vào cùng revision trong suốt bước tạo report.

## 2. Nhận diện triệu chứng trước khi sửa

Hãy xác định pipeline đang ở tình huống nào. Mỗi triệu chứng dẫn đến một nhánh điều tra khác nhau.

| Triệu chứng | Điều cần kiểm tra đầu tiên |
|---|---|
| Không có file .exec | JaCoCo agent, test task, JVM arguments |
| Có .exec nhưng không có XML | Report task và cấu hình XML |
| Có HTML nhưng thiếu XML | XML report chưa được bật hoặc report task chưa tạo |
| XML tồn tại nhưng scanner báo không tìm thấy | Path, working directory, project base directory, artifact transfer |
| Scanner tìm thấy XML nhưng không nhập metric | Định dạng, nội dung, source mapping, log import |
| Scanner analysis hoàn tất nhưng coverage trống | Import warning, module scope, property path và revision |
| Coverage hiển thị 0% | Kiểm tra covered/ missed counters và denominator trong XML |
| Local có coverage nhưng CI không có | Khác biệt workspace, task graph, JDK, profile hoặc artifact |
| Module này có coverage, module khác không | Multi-module report aggregation và path từng module |
| Rerun có coverage cũ hoặc khác thường | Artifact cache, commit SHA và pipeline run ID |

### 2.1. Kiểm tra theo thứ tự từ nguồn đến nơi tiêu thụ

Nên lần theo thứ tự:
1. Test task có chạy không?
2. JaCoCo agent có được nạp không?
3. Execution data có được tạo không?
4. Report task có chạy không?
5. XML report có tồn tại và có nội dung không?
6. XML có được chuyển đến đúng job không?
7. Scanner có tìm đúng path không?
8. Scanner log có xác nhận import không?
9. Analysis có gắn với đúng commit không?

Cách này tránh thay đổi nhiều cấu hình cùng lúc và làm mất dấu nguyên nhân ban đầu.

## 3. Bước đầu tiên: kiểm tra test có thực sự chạy

JaCoCo chỉ ghi nhận code được thực thi trong JVM có agent. Nếu test task không chạy, bị skip, không tìm thấy test hoặc chỉ chạy một phần suite, execution data có thể không được tạo hoặc không phản ánh phạm vi mong muốn.

### 3.1. Kiểm tra log của test task

Tìm trong log:
- Task test có được đưa vào execution graph không?
- Có test case được phát hiện không?
- Có test bị skip do điều kiện không?
- Test có chạy trong forked JVM không?
- Có lỗi khởi tạo test engine không?
- Test task có bị up-to-date hoặc skipped không?

Một task test được đánh dấu UP-TO-DATE có thể hợp lệ nếu output tương ứng đã được xác minh và cache key đúng. Tuy nhiên, nếu đang điều tra lỗi report, hãy chạy một lần clean có kiểm soát để loại trừ output cũ.

### 3.2. Xác nhận test suite mong đợi

Một project có thể có:
- Unit test.
- Integration test.
- Functional test.
- Test task riêng cho từng source set.
- Test chạy trong container hoặc process con.

Nếu policy yêu cầu coverage từ unit test nhưng pipeline chỉ chạy integration test, hoặc ngược lại, report có thể thiếu phần mã mong đợi. Hãy ghi rõ report đại diện cho suite nào.

### 3.3. Test chạy trong JVM khác

Nếu test runner tạo forked JVM hoặc khởi chạy ứng dụng trong process riêng, agent phải được truyền vào đúng JVM đó. Cấu hình agent cho JVM của Maven/Gradle không đảm bảo mọi process con đều được instrument.

Kiểm tra:
- JVM arguments của test runner.
- Surefire/Failsafe fork configuration.
- Gradle Test task configuration.
- Container hoặc integration environment.
- Nơi execution data được ghi.
- Việc hợp nhất nhiều file .exec nếu có.

### 3.4. Chạy lại test có chủ đích

Gradle:

~~~bash
./gradlew clean test --info
~~~

Maven:

~~~bash
mvn -B clean test
~~~

Sau khi chạy, xác nhận test count và log không cho thấy toàn bộ suite bị bỏ qua. Lệnh clean hữu ích khi cần loại trừ execution data hoặc class files cũ; không nên dùng clean một cách mù quáng nếu pipeline dựa vào artifact đã được lưu ở job trước.

## 4. Kiểm tra JaCoCo agent và execution data

Khi test chạy nhưng không có execution data, hãy điều tra agent.

### 4.1. Gradle

Khi áp dụng JaCoCo plugin, Gradle có thể gắn agent vào các task kiểu Test. Cấu hình cơ bản:

~~~kotlin
plugins {
    java
    jacoco
}

tasks.test {
    useJUnitPlatform()
}
~~~

Plugin tạo execution data cho Test task theo cấu hình mặc định hoặc đường dẫn đã tùy chỉnh. Kiểm tra:
- JaCoCo plugin có được áp dụng trong đúng project không?
- Test task có phải task được instrument không?
- Agent có bị ghi đè bởi JVM arguments khác không?
- Test có chạy trong forked process khác không?
- Output destination có bị thay đổi không?

Với task test tùy chỉnh, cần xác minh task đó nhận JaCoCo extension/destination phù hợp. Không giả định mọi task test tự động dùng cùng cấu hình.

### 4.2. Maven

JaCoCo Maven plugin thường dùng goal prepare-agent để cấu hình Java agent cho test process. Ví dụ rút gọn:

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

Goal prepare-agent thường đặt JVM argument vào property được Surefire sử dụng. Nếu POM tùy chỉnh argLine, hãy kiểm tra cấu hình có giữ lại giá trị JaCoCo hay vô tình ghi đè nó.

Nếu dùng Failsafe cho integration test, cần cấu hình agent tương ứng cho integration test process, thường thông qua goal prepare-agent-integration hoặc cấu hình tương đương.

### 4.3. Kiểm tra file execution data

Đường dẫn mặc định thường gặp:
- Gradle: build/jacoco/test.exec.
- Maven: target/jacoco.exec.

Đường dẫn có thể khác nếu cấu hình destination hoặc tên task khác. Tìm file trong workspace hiện tại và xác nhận timestamp thuộc pipeline run đang điều tra.

PowerShell:

~~~powershell
Get-ChildItem -Path . -Recurse -Filter *.exec |
  Select-Object FullName, Length, LastWriteTime
~~~

Shell kiểu POSIX:

~~~bash
find . -type f -name '*.exec' -print
~~~

Nếu không có file .exec:
- Xác nhận test đã chạy.
- Xác nhận agent được nạp.
- Kiểm tra destination và quyền ghi.
- Kiểm tra JVM process có thoát bình thường và flush dữ liệu.
- Kiểm tra task test có ghi file ở workspace khác.

Nếu file tồn tại nhưng kích thước bằng 0 hoặc không thay đổi, hãy xác minh agent và test execution thay vì chuyển thẳng sang sửa scanner path.

## 5. Kiểm tra report task có tạo XML hay không

Có execution data chưa có nghĩa XML report đã được tạo. Report task là một bước riêng và có thể không tự chạy cùng test task trong mọi build configuration.

### 5.1. Gradle report task

Cấu hình minh họa:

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

Điểm cần xác minh:
- Task jacocoTestReport có được gọi không?
- XML report đã được bật chưa?
- Task có dùng đúng execution data không?
- Class directories và source directories có khớp không?
- Report output location có bị tùy chỉnh không?

Trong Gradle, report task không nhất thiết tự phụ thuộc test task. Khai báo dependsOn(tasks.test) giúp khi gọi report, test được lên lịch theo cấu hình. Nếu task graph được tổ chức riêng, hãy xác minh thứ tự thực tế.

Có thể chạy:

~~~bash
./gradlew clean test jacocoTestReport --info
~~~

Đường dẫn mặc định thường gặp là:

~~~text
build/reports/jacoco/test/jacocoTestReport.xml
~~~

Đường dẫn này không phải bất biến. Task name, project path và report configuration có thể làm vị trí khác đi.

### 5.2. Maven report goal

JaCoCo Maven plugin cung cấp goal report để tạo báo cáo từ execution data và class files. Có thể bind report vào phase verify:

~~~xml
<execution>
  <id>report</id>
  <phase>verify</phase>
  <goals>
    <goal>report</goal>
  </goals>
</execution>
~~~

Chạy:

~~~bash
mvn -B clean verify
~~~

Kiểm tra effective POM và log để chắc chắn execution report thuộc plugin configuration đang được dùng. Nếu goal không được bind hoặc không được gọi, file XML có thể không tồn tại dù test và execution data đã thành công.

Đường dẫn Maven thường gặp:

~~~text
target/site/jacoco/jacoco.xml
~~~

Multi-module hoặc report-aggregate có thể tạo file ở vị trí khác.

### 5.3. Đảm bảo XML format được bật

Một report HTML có thể được tạo trong khi XML chưa được bật. Kiểm tra report configuration của Gradle/Maven và xác nhận file XML thực sự xuất hiện.

Không dùng:
- File HTML thay cho XML nếu scanner yêu cầu XML.
- File .exec thay cho XML report.
- Test result XML thay cho coverage XML.

### 5.4. Kiểm tra nội dung XML

Một file XML có kích thước lớn hơn 0 vẫn có thể không chứa dữ liệu mong đợi. Kiểm tra:
- File có parse được không?
- Có package/class phù hợp không?
- Có counter instruction, line hoặc branch không?
- Có covered và missed counts không?
- Tổng số class/line có hợp lý với module không?
- File có timestamp của run hiện tại không?

PowerShell:

~~~powershell
Get-Content -Path build/reports/jacoco/test/jacocoTestReport.xml -TotalCount 20
~~~

Nếu cần kiểm tra cú pháp XML bằng PowerShell:

~~~powershell
[xml]$report = Get-Content -Raw build/reports/jacoco/test/jacocoTestReport.xml
$report.report.counter
~~~

Hãy thay path bằng đường dẫn thật trong workspace. Không nên kết luận XML hợp lệ chỉ vì lệnh đọc file thành công; cần parse thành công và có counter phù hợp.

## 6. Kiểm tra scanner đang tìm đúng đường dẫn

Nếu XML report tồn tại nhưng scanner không nhập coverage, đường dẫn là một trong những nguyên nhân phổ biến nhất.

### 6.1. Path được tính từ đâu?

Đường dẫn tương đối thường được resolve từ project base directory hoặc scanner base directory theo công cụ. Nó có thể khác current working directory của một step trước đó.

Ví dụ, repository có cấu trúc:

~~~text
repository/
  service-a/
    build/
      reports/
        jacoco/
          test/
            jacocoTestReport.xml
  service-b/
    build/
      reports/
        jacoco/
          test/
            jacocoTestReport.xml
~~~

Nếu scanner chạy ở root repository, path của service-a có thể là:

~~~text
service-a/build/reports/jacoco/test/jacocoTestReport.xml
~~~

Nếu scanner chạy với project base directory là service-a, path tương đối có thể là:

~~~text
build/reports/jacoco/test/jacocoTestReport.xml
~~~

Cùng một file nhưng path tương đối khác nhau tùy base directory. Hãy xác minh thư mục làm việc và project base directory trong chính job scanner.

### 6.2. Đường dẫn tuyệt đối và tương đối

Đường dẫn tuyệt đối hữu ích khi chẩn đoán trong runner, nhưng thường kém di động giữa local và CI. Đường dẫn tương đối theo project base directory thường dễ duy trì hơn nếu cấu trúc repository ổn định.

Nên:
- Ghi rõ scanner base directory.
- Dùng path theo cấu trúc workspace thực tế.
- Dùng dấu gạch chéo xuôi trong scanner properties khi công cụ hỗ trợ.
- Tránh path phụ thuộc ổ đĩa hoặc username trên máy developer.
- Không ghép path bằng cách giả định job đang ở repository root.

### 6.3. Kiểm tra file trước khi gọi scanner

PowerShell:

~~~powershell
$coveragePath = "build/reports/jacoco/test/jacocoTestReport.xml"
Test-Path -LiteralPath $coveragePath
if (Test-Path -LiteralPath $coveragePath) {
    Get-Item -LiteralPath $coveragePath |
      Select-Object FullName, Length, LastWriteTime
}
~~~

Shell kiểu POSIX:

~~~bash
test -s build/reports/jacoco/test/jacocoTestReport.xml
printf 'coverage report exit code: %s\n' "$?"
~~~

Chạy kiểm tra này ngay trước scanner trong cùng job. Nếu lệnh kiểm tra file thành công ở job test nhưng thất bại ở job scanner, vấn đề nằm ở artifact transfer hoặc workspace path.

### 6.4. Phân biệt lỗi path với lỗi permission

Một số runner hoặc container có thể thấy path nhưng không đọc được file. Kiểm tra:
- File owner và permissions.
- User chạy scanner.
- Volume mount.
- Workspace mapping.
- Symlink.
- Container path khác host path.
- Artifact download permissions.

File tồn tại không đồng nghĩa process scanner có quyền đọc.

### 6.5. Phân biệt chữ hoa/chữ thường

Windows thường dùng filesystem không phân biệt hoa thường theo mặc định, trong khi Linux thường phân biệt. Một path hoạt động trên máy developer Windows có thể thất bại trên Linux runner nếu tên thư mục hoặc file khác chữ hoa/chữ thường.

Ví dụ, **JacocoTestReport.xml** và **jacocoTestReport.xml** có thể được xem là khác nhau trên Linux. Hãy lấy chính xác tên file từ filesystem của runner.

## 7. Cấu hình JaCoCo XML cho scanner

Scanner cần được cấu hình để biết vị trí report. Với SonarQube Java analyzer, property phổ biến để khai báo JaCoCo XML là:

~~~properties
sonar.coverage.jacoco.xmlReportPaths=build/reports/jacoco/test/jacocoTestReport.xml
~~~

Đây là ví dụ cho Gradle khi scanner chạy ở project base directory tương ứng. Với Maven, path thường có dạng:

~~~properties
sonar.coverage.jacoco.xmlReportPaths=target/site/jacoco/jacoco.xml
~~~

Hãy xác minh tài liệu của scanner/analyzer version đang sử dụng vì tên property và cách resolve path có thể phụ thuộc sản phẩm hoặc phiên bản.

### 7.1. Không nhầm property report path

Một số công cụ có property cho:
- Coverage report.
- Test execution report.
- Source directories.
- Binary/class directories.
- Exclusions.
- Generic coverage format.

Property dùng để nhập test result không nhất thiết là property dùng để nhập coverage. Hãy kiểm tra đúng loại dữ liệu.

### 7.2. Nhiều report hoặc nhiều module

Một số scanner cho phép khai báo nhiều XML report path, thường theo cú pháp danh sách được tài liệu sản phẩm quy định. Không tự ý dùng wildcard hoặc delimiter nếu phiên bản scanner không hỗ trợ.

Với multi-module:
- Xác định scanner chạy ở root hay từng module.
- Xác định report path tương đối từ base directory nào.
- Xác định scanner có tự nhận report theo module không.
- Dùng aggregate report nếu kiến trúc và scanner yêu cầu.
- Kiểm tra log import cho từng report.

### 7.3. Cấu hình tại đúng nơi

Property có thể được đặt trong:
- File scanner properties.
- Build plugin configuration.
- Command-line argument.
- CI environment hoặc pipeline variable.

Nếu cùng một key được đặt ở nhiều nơi, cần biết precedence của scanner. Khi điều tra, hãy in effective configuration đã loại bỏ secret hoặc kiểm tra command line và log debug an toàn.

Không nên thêm một property mới mà không tìm hiểu property cũ đang được nạp từ đâu. Hai path khác nhau có thể khiến người vận hành nghĩ scanner đã đọc file đúng trong khi giá trị cuối cùng vẫn trỏ đến file cũ.

## 8. CI nhiều job: report không tự đi theo giữa các workspace

Một nguyên nhân rất thường gặp là test và scanner chạy ở hai job hoặc hai runner khác nhau.

Ví dụ:
- Job A checkout source, chạy test và tạo XML report.
- Job B chạy scanner nhưng có workspace mới.
- XML report vẫn ở workspace của Job A và chưa được publish/download.

Job B sẽ không nhìn thấy file chỉ vì hai job thuộc cùng một pipeline.

### 8.1. Luồng artifact đúng

~~~mermaid
flowchart LR
    A["Test job<br/>Checkout commit"] --> B["Generate JaCoCo XML"]
    B --> C["Validate file and metadata"]
    C --> D["Publish artifact"]
    D --> E["Scanner job<br/>Download same artifact"]
    E --> F["Verify path and commit SHA"]
    F --> G["Run scanner"]
    G --> H["Read analysis result"]
~~~

Artifact phải được gắn với đúng pipeline run và commit SHA. Tránh tải artifact latest của branch vì có thể lấy report từ commit khác.

### 8.2. Kiểm tra artifact publish

Trong test job:
- Report file có tồn tại trước bước publish không?
- Artifact pattern có bao gồm XML không?
- Có dùng nhầm thư mục output không?
- Job có publish sau khi report task hoàn tất không?
- Artifact upload có báo thành công không?

Nếu report path đúng nhưng artifact pattern sai, job scanner sẽ không có file.

### 8.3. Kiểm tra artifact download

Trong scanner job:
- Có bước download artifact không?
- Artifact ID/run ID có khớp không?
- Download destination có đúng không?
- Có giải nén vào một thư mục con không?
- Scanner base directory có tính đến thư mục con đó không?
- File có bị đổi tên hoặc đặt trong nested folder không?

Một artifact có thể được tải thành:

~~~text
workspace/
  coverage-artifact/
    reports/
      jacoco.xml
~~~

Trong trường hợp đó, path không còn là đường dẫn build mặc định. Hãy kiểm tra cấu trúc thật sau khi download.

### 8.4. Ví dụ pipeline khái niệm

~~~yaml
jobs:
  test:
    steps:
      - checkout_source
      - run_tests_and_jacoco_report
      - verify_coverage_xml
      - upload_artifact:
          name: coverage-report
          path: build/reports/jacoco/test/jacocoTestReport.xml

  analysis:
    needs: test
    steps:
      - checkout_same_commit
      - download_artifact:
          name: coverage-report
          path: artifacts/coverage
      - verify_file:
          path: artifacts/coverage/jacocoTestReport.xml
      - run_scanner:
          coverage_report: artifacts/coverage/jacocoTestReport.xml
~~~

Đây là pseudoconfiguration, không phải cú pháp chạy được trên mọi CI platform. Điều quan trọng là test và scanner job dùng cùng commit và artifact cụ thể của cùng run.

### 8.5. Workspace reuse không được giả định

Một số CI platform có thể chạy các job trên cùng runner nhưng workspace vẫn được dọn hoặc checkout lại. Một số platform dùng runner riêng. Luôn dùng artifact mechanism được CI hỗ trợ thay vì phụ thuộc vào file còn sót lại trên máy.

## 9. Chẩn đoán multi-module

Với project nhiều module, coverage có thể xuất hiện ở một số module nhưng thiếu ở module khác. Điều này thường liên quan đến report aggregation hoặc path resolution.

### 9.1. Gradle multi-project

Mỗi subproject có thể tạo report riêng. Ví dụ:

~~~text
payment-domain/build/reports/jacoco/test/jacocoTestReport.xml
payment-application/build/reports/jacoco/test/jacocoTestReport.xml
payment-api/build/reports/jacoco/test/jacocoTestReport.xml
~~~

Nếu scanner chạy ở root và chỉ được cấu hình một path, các report khác có thể không được nhập. Cần xem kiến trúc project và cách scanner xử lý multi-module.

Gradle có JaCoCo Report Aggregation plugin cho các trường hợp cần report tổng hợp. Khi dùng aggregation, kiểm tra:
- Test suites được đưa vào aggregation.
- Các project phụ thuộc có được chọn đúng.
- Class và source directories đầy đủ.
- Report task tổng hợp có chạy trước scanner.
- XML output path thực tế.

### 9.2. Maven multi-module

Maven JaCoCo plugin có goal report-aggregate để tổng hợp dữ liệu từ nhiều module trong reactor theo cấu hình phù hợp.

Nếu chỉ gọi report trong từng module, mỗi module có thể có XML riêng. Nếu scanner mong đợi aggregate report, cần tạo report tổng hợp và cấu hình đúng path.

Kiểm tra:
- Parent POM và module list.
- Execution data của các module.
- Reactor build.
- Report-aggregate execution.
- Output directory.
- Scanner module/base directory behavior.

### 9.3. Không lấy trung bình phần trăm module

Coverage tổng phải được tính từ tổng covered items và tổng eligible items, không phải trung bình cộng phần trăm từng module.

Nếu aggregate report thiếu một module, coverage tổng có thể sai. Hãy đối chiếu module list dự kiến với nội dung XML và source scope thực tế.

### 9.4. Phân biệt module không có source với module thiếu report

Một module có thể chỉ chứa tài liệu hoặc cấu hình và không có mã đủ điều kiện coverage. Đó có thể là Not Applicable nếu policy xác nhận.

Một module Java có source nhưng không có XML report là Missing hoặc Partial. Không tự đánh dấu N/A chỉ vì report không xuất hiện.

## 10. Đọc log scanner để xác nhận import

Sau khi xác nhận XML tồn tại và path đúng, bước tiếp theo là kiểm tra scanner log.

### 10.1. Tìm thông điệp liên quan coverage

Tùy scanner version, log có thể cho biết:
- Report path được cấu hình.
- Report được tìm thấy hay không.
- File được parse thành công hay bị bỏ qua.
- Có package/class/counter nào được đọc.
- Source file nào được ánh xạ.
- Có class mismatch hoặc report parsing warning không.

Tìm các từ khóa như **JaCoCo**, **coverage**, **report**, **XML**, **import**, **not found**, **cannot read**, **parse** hoặc **ignored**.

### 10.2. Phân biệt scanner upload và analysis completion

Scanner có thể upload dữ liệu thành công nhưng server analysis còn đang xử lý. Cần chờ analysis task hoàn tất rồi mới đọc metric và Quality Gate.

Không dùng exit code của lệnh scanner làm bằng chứng duy nhất rằng coverage đã được nhập. Hãy kiểm tra kết quả analysis cuối cùng của đúng project, branch, PR và commit.

### 10.3. Tăng log verbosity có kiểm soát

Có thể bật log chi tiết tạm thời để xác định:
- Working directory.
- Project base directory.
- Property cuối cùng.
- Report path được resolve.
- Import warnings.

Không chia sẻ log chứa token hoặc secret. Sau khi tìm được nguyên nhân, đưa log về mức bình thường nếu debug mode tạo quá nhiều thông tin hoặc có nguy cơ lộ dữ liệu.

## 11. Phân biệt Missing, Invalid, Partial và Measured Zero

Đây là bước quan trọng để không chẩn đoán sai.

| Trạng thái | Ý nghĩa | Cách xử lý |
|---|---|---|
| Missing | Không tìm thấy report hoặc không có metric bắt buộc | Sửa generation/path/artifact transfer |
| Invalid | File rỗng, parse lỗi, sai định dạng hoặc sai revision | Tạo lại report và xác minh đầu vào |
| Partial | Chỉ có một phần module/suite/phạm vi bắt buộc | Bổ sung report hoặc xác minh N/A theo policy |
| Pending | Analysis chưa hoàn tất | Chờ đúng task hiện tại |
| Stale | Report thuộc commit/run cũ | Tạo hoặc tải report đúng revision |
| Measured Zero | Report hợp lệ, denominator có ý nghĩa, covered items bằng 0 | Điều tra test scope và bổ sung test |
| Measured | Report hợp lệ và có số liệu | Đánh giá metric theo policy |
| Not applicable | Metric không áp dụng có căn cứ | Ghi lý do và phạm vi |

### 11.1. Ví dụ coverage bằng 0 thật

Report hợp lệ cho thấy:
- Eligible lines: 120.
- Covered lines: 0.
- Missed lines: 120.

Coverage là 0%. Dữ liệu đã được đo; Quality Gate có thể Failed vì không đạt ngưỡng.

### 11.2. Ví dụ report bị thiếu

Không có XML report, hoặc scanner không tìm thấy file. Không biết số dòng đủ điều kiện, số dòng được cover hoặc test có chạy hay không. Coverage không phải 0%; trạng thái là Missing.

### 11.3. Denominator bằng 0

Nếu report hợp lệ nhưng không có dòng đủ điều kiện, tỷ lệ có thể không xác định. Cần xác minh source scope và loại project. Không tự gán 0% hoặc 100% nếu policy không định nghĩa cách xử lý.

### 11.4. Không che lỗi bằng N/A

N/A chỉ phù hợp khi metric thực sự không áp dụng, chẳng hạn repository không có mã thuộc ngôn ngữ đo coverage. Nếu project có Java source nhưng XML không được tạo, đó là Missing/Invalid chứ không phải N/A.

## 12. Những nguyên nhân thường gặp và cách sửa

| Nguyên nhân | Dấu hiệu | Cách khắc phục |
|---|---|---|
| XML report chưa bật | Có HTML nhưng không có XML | Bật XML trong report configuration |
| Report task chưa chạy | Có .exec nhưng thiếu XML | Gọi report task và kiểm tra task graph |
| Test không chạy | Không có execution data | Sửa test discovery/skip condition |
| Agent không được nạp | Test chạy nhưng không có .exec | Kiểm tra JVM arguments và plugin |
| Scanner path sai | File có ở workspace nhưng scanner báo not found | Sửa path theo base directory |
| Working directory khác | Local chạy được, CI không | In working directory và kiểm tra relative path |
| Artifact không được chuyển | Test job có file, scanner job không có | Publish/download đúng artifact |
| Path khác chữ hoa/thường | Windows pass, Linux fail | Sửa đúng casing |
| Permission không đủ | File tồn tại nhưng không đọc được | Sửa quyền hoặc volume mount |
| Dùng HTML hoặc .exec | Scanner không nhận coverage | Cung cấp XML đúng định dạng |
| Report sai revision | Class mismatch hoặc số liệu bất thường | Tạo report từ đúng commit |
| Module report thiếu | Chỉ một phần project có coverage | Cấu hình aggregate hoặc nhiều report path |
| Source mapping sai | XML có nhưng line coverage thiếu | Kiểm tra class/source inputs và base directory |
| Custom argLine ghi đè agent | Test chạy nhưng execution data không có | Hợp nhất JVM arguments đúng cách |
| Analysis chưa hoàn tất | Scanner upload xong nhưng metric chưa cập nhật | Chờ analysis task hoàn thành |

## 13. Quy trình điều tra từng bước

Dùng quy trình sau để thu hẹp nguyên nhân mà không thay nhiều cấu hình cùng lúc.

### Bước 1: Xác nhận revision và workspace

Ghi lại:
- Commit SHA.
- Branch hoặc PR.
- Pipeline run ID.
- Job tạo report.
- Job chạy scanner.
- Working directory của mỗi job.

Đảm bảo hai job dùng cùng commit và report không đến từ run khác.

### Bước 2: Kiểm tra test

Xác nhận test task được thực thi, test suite mong đợi được phát hiện và không bị skip toàn bộ.

### Bước 3: Kiểm tra execution data

Tìm file .exec, kích thước và timestamp. Nếu không có, điều tra agent và test process.

### Bước 4: Kiểm tra report task

Xác nhận Gradle jacocoTestReport hoặc Maven report goal đã chạy. Kiểm tra XML report được bật.

### Bước 5: Tìm XML trên filesystem

Tìm file report trong workspace của job test. Xác nhận đường dẫn tuyệt đối, kích thước, timestamp và nội dung.

### Bước 6: Validate XML

Parse XML, kiểm tra package/class/counter và đối chiếu số liệu với phạm vi project.

### Bước 7: Kiểm tra artifact transfer

Nếu scanner chạy job khác, xác nhận artifact đã upload/download và giữ đúng cấu trúc thư mục.

### Bước 8: Kiểm tra scanner base directory và property

Xác định project base directory và path mà scanner thực sự resolve. Kiểm tra property cuối cùng sau khi hợp nhất cấu hình.

### Bước 9: Đọc scanner log

Tìm log import JaCoCo XML, warning và lỗi parse/mapping. Xác nhận scanner đã đọc report.

### Bước 10: Kiểm tra analysis result

Chờ analysis task hoàn tất. Đối chiếu project key, branch, PR và commit SHA trước khi đọc coverage.

### Bước 11: Phân loại trạng thái

Chọn Missing, Invalid, Partial, Stale, Pending, Measured Zero hoặc Measured. Chỉ sau đó mới đánh giá Quality Gate.

### Bước 12: Ghi lại nguyên nhân gốc

Lưu:
- Triệu chứng.
- Bước đầu tiên thất bại.
- Log hoặc artifact liên quan.
- Nguyên nhân gốc.
- Cấu hình đã sửa.
- Kết quả chạy lại.
- Commit và pipeline run đã xác minh.

## 14. Ví dụ chẩn đoán với Gradle

Một dự án Gradle có test chạy thành công nhưng SonarQube không hiển thị coverage.

### 14.1. Kiểm tra report task

Chạy:

~~~bash
./gradlew clean test jacocoTestReport --info
~~~

Sau đó tìm:

~~~text
build/reports/jacoco/test/jacocoTestReport.xml
~~~

Nếu file không có:
- Xác nhận plugin jacoco được áp dụng.
- Xác nhận XML report được bật.
- Xác nhận report task có chạy.
- Xác nhận task test tạo execution data.

### 14.2. Cấu hình XML

~~~kotlin
tasks.jacocoTestReport {
    dependsOn(tasks.test)
    reports {
        xml.required.set(true)
        html.required.set(true)
    }
}
~~~

Sau khi sửa, chạy lại task và kiểm tra file. Không chuyển sang scanner cho đến khi XML đã được xác minh.

### 14.3. Cấu hình scanner

Nếu scanner chạy ở project root và report nằm trong module service-a:

~~~properties
sonar.coverage.jacoco.xmlReportPaths=service-a/build/reports/jacoco/test/jacocoTestReport.xml
~~~

Nếu scanner chạy bên trong service-a và base directory là thư mục đó:

~~~properties
sonar.coverage.jacoco.xmlReportPaths=build/reports/jacoco/test/jacocoTestReport.xml
~~~

Hai cấu hình không thể thay thế nhau nếu base directory khác. Hãy xác minh vị trí thực tế của scanner.

### 14.4. Nếu scanner chạy ở job khác

Publish file XML thành artifact sau report task. Trong job scanner, tải artifact về một path xác định, kiểm tra file tồn tại rồi mới gọi scanner. Ghi nhận commit SHA của artifact và đối chiếu với commit scanner đang phân tích.

## 15. Ví dụ chẩn đoán với Maven

Một dự án Maven chạy test qua Surefire nhưng không có coverage trong analysis.

### 15.1. Kiểm tra agent

Xác nhận JaCoCo prepare-agent được thực thi và Surefire nhận JVM argument. Nếu POM khai báo argLine riêng, kiểm tra nó không ghi đè property do JaCoCo thiết lập.

Chạy:

~~~bash
mvn -B clean test
~~~

Tìm execution data, thường ở:

~~~text
target/jacoco.exec
~~~

Nếu file không xuất hiện, kiểm tra agent và test process trước.

### 15.2. Kiểm tra report goal

Chạy:

~~~bash
mvn -B verify
~~~

Xác nhận goal report được gọi và XML có ở:

~~~text
target/site/jacoco/jacoco.xml
~~~

Nếu dự án dùng nhiều module, kiểm tra report từng module hoặc report-aggregate theo thiết kế.

### 15.3. Cấu hình scanner

Khi scanner chạy ở module base directory:

~~~properties
sonar.coverage.jacoco.xmlReportPaths=target/site/jacoco/jacoco.xml
~~~

Khi scanner chạy ở parent/root, có thể cần path có prefix module hoặc aggregate report. Đường dẫn phải tương ứng với base directory scanner thực sự sử dụng.

### 15.4. Kiểm tra Failsafe

Nếu coverage mong đợi từ integration test:
- Xác nhận Failsafe thực sự chạy.
- Xác nhận agent được cấu hình cho integration-test JVM.
- Xác nhận execution data được ghi.
- Xác nhận report bao gồm dữ liệu đó hoặc merge đúng cách.
- Ghi rõ report đại diện unit, integration hay cả hai.

## 16. Không có coverage sau khi đổi cấu hình hoặc nâng cấp

Đôi khi report biến mất sau khi đổi build plugin, scanner, analyzer hoặc cấu trúc repository.

### 16.1. Thay đổi build tool/plugin

Kiểm tra:
- Plugin version.
- JDK version.
- Gradle Wrapper hoặc Maven version.
- Test task name.
- Report task name.
- Output path.
- Cấu hình multi-module.
- JVM arguments.

Không giả định output path cũ vẫn giữ nguyên sau khi đổi task hoặc plugin.

### 16.2. Thay đổi scanner/analyzer

Kiểm tra:
- Property có còn được hỗ trợ không.
- Định dạng report có còn tương thích không.
- Scanner base directory có đổi không.
- Log có cảnh báo property deprecated hoặc unknown không.
- Module mapping có thay đổi không.

Nếu nâng cấp scanner, nên chạy trên một revision đại diện và xác minh import coverage trước khi rollout rộng.

### 16.3. Thay đổi source scope

Exclusions hoặc source roots có thể làm report không còn ánh xạ đến source. So sánh scope trước/sau và kiểm tra source file có nằm trong project analysis không.

Không dùng exclusion để che warning do scanner không tìm thấy report. Đây là hai vấn đề khác nhau.

## 17. Thiết kế kiểm tra tự động để ngăn lỗi tái diễn

Một pipeline tốt nên xác minh report trước scanner và công bố trạng thái rõ ràng.

### 17.1. Pre-scan validation

Trước scanner:
- Kiểm tra file tồn tại.
- Kiểm tra file không rỗng.
- Parse XML.
- Xác nhận có counter cần thiết.
- Xác nhận commit/run metadata.
- Xác nhận report thuộc module/scope mong đợi.
- Kiểm tra scanner property trỏ đến đúng path.

Nếu report là bắt buộc nhưng thiếu, readiness phải Failed hoặc Missing và pipeline cần báo rõ. Không cho scanner tiếp tục như thể coverage đã được đo.

### 17.2. Kiểm tra số liệu hợp lý

Với counter coverage:
- Covered không âm.
- Missed không âm.
- Covered không lớn hơn total.
- Denominator có ý nghĩa nếu cần tính tỷ lệ.
- Số package/class nằm trong phạm vi mong đợi.

Không đặt ngưỡng số dòng cố định cho mọi project. Hãy dùng manifest hoặc kỳ vọng riêng cho module.

### 17.3. Kiểm tra đúng revision

Gắn report với:
- Commit SHA.
- Pipeline run ID.
- Module.
- Report format/version.
- Build task hoặc test suite.
- Timestamp.

Nếu scanner job nhận report không khớp commit, đánh dấu Stale/Invalid và không dùng report đó.

### 17.4. Phân biệt readiness với Quality Gate

Hai kết quả cần được giữ riêng:
- **Coverage readiness:** report có đầy đủ và hợp lệ không?
- **Quality Gate:** coverage đo được có đạt ngưỡng không?

Ví dụ:
- Report Missing → readiness Missing, gate Not evaluated.
- Report hợp lệ, coverage 0% → readiness Passed, gate Failed nếu ngưỡng lớn hơn 0.
- Report hợp lệ, coverage 84% và ngưỡng 80% → readiness Passed, gate có thể Passed nếu các điều kiện khác đạt.

## 18. Anti-pattern cần tránh

1. **Coi không có report là coverage 0%:** biến thiếu bằng chứng thành phép đo giả.
2. **Coi build xanh là coverage đã nhập:** test và report import là các bước khác nhau.
3. **Chỉ kiểm tra HTML:** scanner có thể cần XML.
4. **Dùng file .exec làm report scanner:** execution data không phải XML report.
5. **Chỉ kiểm tra file ở job test:** scanner job có thể dùng workspace khác.
6. **Dùng artifact latest của branch:** có thể lấy dữ liệu của commit cũ.
7. **Hardcode path theo máy developer:** CI runner có working directory khác.
8. **Bỏ qua project base directory:** path tương đối bị resolve sai.
9. **Không kiểm tra chữ hoa/chữ thường:** local Windows pass, Linux CI fail.
10. **Chỉ bật debug scanner:** không sửa lỗi report chưa được tạo.
11. **Tắt coverage condition để pipeline xanh:** làm mất kiểm soát chất lượng.
12. **Gộp report thiếu module thành Overall:** metric không còn đại diện toàn project.
13. **Coi denominator bằng 0 là coverage 0:** tỷ lệ có thể không xác định.
14. **Không lưu commit SHA của artifact:** không thể chứng minh report thuộc revision nào.
15. **Sửa nhiều path và task cùng lúc:** khó xác định nguyên nhân gốc.

## 19. Checklist chẩn đoán coverage report

Khi coverage không xuất hiện, hãy kiểm tra:

- [ ] Đã xác định đúng project, branch, commit và pipeline run.
- [ ] Test task bắt buộc đã thực sự chạy.
- [ ] Test suite mong đợi được phát hiện.
- [ ] JaCoCo agent được nạp vào đúng JVM.
- [ ] Execution data .exec được tạo.
- [ ] Report task được gọi sau test.
- [ ] XML report được bật.
- [ ] XML report tồn tại trong workspace của job tạo report.
- [ ] File không rỗng và parse được.
- [ ] XML có package/class/counter mong đợi.
- [ ] Class files và source files cùng revision với execution data.
- [ ] Path được tính từ đúng scanner project base directory.
- [ ] Scanner process có quyền đọc file.
- [ ] Path casing đúng trên runner.
- [ ] Artifact được publish/download nếu job tách biệt.
- [ ] Artifact gắn với đúng pipeline run và commit SHA.
- [ ] Multi-module report bao gồm đủ module.
- [ ] Scanner property trỏ đến JaCoCo XML đúng định dạng.
- [ ] Scanner log xác nhận report import hoặc giải thích warning.
- [ ] Analysis task đã hoàn tất trước khi đọc metric.
- [ ] Missing, Invalid, Partial, Stale và Measured Zero được phân biệt.
- [ ] Readiness Passed trước khi Quality Gate đánh giá coverage.
- [ ] Nguyên nhân gốc và cách sửa được ghi lại.

## Kết luận

Khi coverage không xuất hiện, cần lần theo luồng từ test execution đến JaCoCo XML rồi đến scanner import. Trước tiên xác nhận test chạy và JaCoCo agent được nạp; tiếp theo kiểm tra execution data, report task và XML output; sau đó xác minh path theo project base directory, quyền đọc, chữ hoa/chữ thường và artifact transfer giữa các CI job. Với multi-module, phải kiểm tra report từng module hoặc aggregate report theo đúng cấu trúc. Scanner log và analysis result của đúng commit mới là bằng chứng report đã được nhập. Một report bị thiếu hoặc sai path là Missing/Invalid, không phải coverage 0%; chỉ khi XML hợp lệ có denominator phù hợp và covered items bằng 0 mới là Measured Zero. Khi pipeline kiểm tra report trước scanner, gắn artifact với commit/run và tách readiness khỏi Quality Gate, nhóm có thể phát hiện sớm nguyên nhân và giữ quyết định chất lượng đáng tin cậy.
