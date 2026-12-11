# Đọc test report XML, HTML và mã thoát của lệnh chạy

Sau khi chạy test bằng Maven hoặc Gradle, nhóm thường nhận được nhiều tín hiệu: mã thoát của lệnh, log trên terminal, báo cáo XML và báo cáo HTML. Các tín hiệu này trả lời những câu hỏi khác nhau. Mã thoát cho biết lệnh hoặc build có hoàn thành theo chính sách hay không; XML cung cấp kết quả có cấu trúc để CI/CD và công cụ khác xử lý; HTML giúp người đọc xem tổng quan, từng test và stack trace. Muốn đánh giá đúng một lần chạy, cần đọc các nguồn này cùng nhau.

Một pipeline có thể trả mã thoát khác 0 dù report vẫn được tạo đầy đủ, chẳng hạn khi có test thất bại. Ngược lại, lệnh có thể trả mã 0 nhưng suite không chạy test nào do filter, cấu hình skip hoặc module không có test. Vì vậy, không nên chỉ nhìn màu xanh/đỏ của job hoặc chỉ đọc dòng tổng kết trong terminal. Cần xác minh **lệnh nào đã chạy, suite nào được kỳ vọng, test nào thực sự được phát hiện và thực thi, kết quả từng test, report có thuộc đúng lần chạy và mã thoát có phản ánh chính sách mong muốn hay không**.

## 1. Ba nguồn thông tin và vai trò của chúng

| Nguồn | Mục đích | Câu hỏi được trả lời |
| --- | --- | --- |
| Exit code | Tín hiệu thành công/thất bại cho shell, CI hoặc script gọi | Lệnh/build có hoàn thành theo quy tắc của công cụ không? |
| XML report | Dữ liệu có cấu trúc cho máy đọc và tổng hợp | Có bao nhiêu test, test nào fail/skip/error và chi tiết lỗi là gì? |
| HTML report | Báo cáo trực quan cho người đọc | Suite nào chạy, test nào thất bại và stack trace/ngữ cảnh ra sao? |

Log console bổ sung thông tin về cấu hình, task/goal, discovery, compilation và lỗi xảy ra trước khi test bắt đầu. Một kết luận đáng tin cậy thường cần cả bốn: exit code, log, XML và HTML nếu HTML được cấu hình tạo ra.

### Phân biệt kết quả build với kết quả test

Build có thể thất bại trước khi test chạy, ví dụ compile lỗi, dependency không tải được hoặc task không khởi động. Khi đó không có test failure nào để đọc, dù job có mã thoát khác 0. Một lần chạy cũng có thể hoàn thành nhưng có test bị skip hoặc không được chọn. Báo cáo cần phân biệt:

- **Build/command failure:** lệnh hoặc một bước build thất bại.
- **Test failure:** assertion không đạt hoặc test ném exception.
- **Test error:** lỗi ngoài kỳ vọng của test, ví dụ lỗi runtime, setup hoặc hạ tầng.
- **Skipped/aborted:** test được nhận diện nhưng không hoàn thành như một lần kiểm tra bình thường.
- **Zero tests:** không có test được phát hiện/chọn/thực thi, tùy số liệu report.
- **Not run:** test không được chạy vì build dừng trước đó, task bị bỏ qua hoặc pipeline không gọi suite.

Không đồng nhất các trạng thái này. Ví dụ compile failure không phải là “tất cả test pass”, còn skipped không phải là pass.

## 2. Đọc cấu trúc XML report

XML report thường được dùng làm đầu vào cho CI, dashboard, test management tool và bước tổng hợp kết quả. Định dạng cụ thể có thể khác nhau giữa Surefire, Failsafe, Gradle và các plugin; nhiều công cụ dùng cấu trúc tương tự JUnit XML nhưng không nên giả định mọi field mở rộng đều giống nhau.

Một report thường có một hoặc nhiều `testsuite`. Mỗi suite mô tả nhóm test và các bộ đếm tổng hợp. Bên trong là các `testcase` đại diện cho test method hoặc invocation. Các node con có thể biểu thị `failure`, `error`, `skipped` hoặc dữ liệu mở rộng của plugin.

Ví dụ minh họa:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<testsuite name="com.example.orders.OrderServiceTest"
           tests="4" failures="1" errors="0" skipped="1" time="1.842">
    <testcase classname="com.example.orders.OrderServiceTest"
              name="createsOrder" time="0.214" />
    <testcase classname="com.example.orders.OrderServiceTest"
              name="rejectsEmptyCart" time="0.108">
        <failure message="Expected 400 but was 201" type="AssertionError">
            org.opentest4j.AssertionFailedError: expected: 400 but was: 201
        </failure>
    </testcase>
    <testcase classname="com.example.orders.OrderServiceTest"
              name="handlesUnavailableInventory" time="0.002">
        <skipped message="Requires inventory sandbox" />
    </testcase>
    <testcase classname="com.example.orders.OrderServiceTest"
              name="updatesOrderStatus" time="0.518" />
</testsuite>
```

Trong ví dụ này có bốn test case, một failure, không có error và một skipped. Hai test còn lại hoàn thành mà không có node failure/error/skipped. Đây là ví dụ giản lược; report thực tế có thể thêm hostname, timestamp, properties, stdout/stderr, rerun metadata hoặc cấu trúc `testsuites` bao ngoài.

### Các thuộc tính thường gặp

| Thuộc tính/node | Ý nghĩa thường gặp | Cách đọc |
| --- | --- | --- |
| `tests` | Số test case/invocation trong suite | Xác định mẫu số của kết quả |
| `failures` | Số test thất bại do assertion hoặc failure được phân loại tương ứng | Xem các node `failure` để biết kỳ vọng và thực tế |
| `errors` | Số test gặp lỗi thực thi hoặc exception được phân loại là error | Kiểm tra exception và stack trace |
| `skipped` | Số test bị bỏ qua | Đọc lý do và xác định có được phép bỏ qua không |
| `time` | Thời gian thực thi, thường tính bằng giây | Dùng theo dõi test chậm; cần biết cách công cụ tính |
| `testcase@classname` | Lớp chứa test | Giúp định vị class và module |
| `testcase@name` | Tên test hoặc invocation | Xác định test cụ thể |
| `failure` | Kết quả assertion/failure | Đọc message, type và nội dung stack trace |
| `error` | Exception hoặc lỗi runtime | Tìm nguyên nhân thực thi, setup hoặc dependency |
| `skipped` | Test không chạy hoặc bị bỏ qua | Đọc message để biết lý do |

Tên field và cách phân loại có thể phụ thuộc provider. Một số report không có đủ mọi thuộc tính hoặc dùng node mở rộng. Khi viết parser, cần xử lý field thiếu, report rỗng, XML lỗi định dạng và các biến thể do công cụ tạo ra.

### Không cộng trùng số liệu tổng hợp

Một file có thể có root `testsuites` chứa tổng số và nhiều node `testsuite` con. Nếu parser cộng cả bộ đếm ở root và từng suite, số test sẽ bị nhân đôi. Hãy xác định cấu trúc của report cụ thể và chỉ tổng hợp ở một cấp phù hợp. Nếu có nhiều file XML, tổng hợp từng suite/file một lần và kiểm tra xem một test có được ghi ở nhiều report do retry hoặc shard hay không.

## 3. Phân biệt failure, error, skipped và retry

Một con số tổng không đủ để hiểu chất lượng suite. Cần đọc từng trạng thái và message.

| Trạng thái | Ý nghĩa vận hành | Việc cần làm |
| --- | --- | --- |
| Pass | Test đã chạy và không ghi nhận failure/error | Kiểm tra có đúng test và đúng điều kiện cần xác minh |
| Failure | Kết quả thực tế khác assertion/expected result | Đọc assertion message, input và trạng thái thực tế |
| Error | Test không hoàn thành do exception hoặc lỗi runtime/setup theo cách công cụ phân loại | Đọc stack trace, fixture, dependency và môi trường |
| Skipped | Test được bỏ qua hoặc bị disable/assumption | Xác minh lý do có hợp lệ và có thời hạn không |
| Aborted | Test dừng theo cơ chế abort/assumption hoặc điều kiện | Xác định đây có phải hành vi dự kiến không |
| Retried/flaky | Test thất bại ở attempt trước nhưng có attempt sau thành công | Giữ lịch sử các attempt; không chỉ ghi kết quả cuối là pass |
| Not discovered | Engine/build tool không tìm thấy test | Kiểm tra source set, naming, engine và filter |
| Not run | Test không được thực thi vì task không chạy hoặc build dừng sớm | Xác định stage nào ngăn test bắt đầu |

Một số report ghi retry hoặc flaky failure bằng extension riêng, ví dụ node bổ sung do Surefire/provider tạo ra. Không nên giả định `failure` count luôn phản ánh đầy đủ mọi attempt. Khi có retry, cần lấy log của plugin, report và CI attempt để biết test đã fail rồi pass hay chỉ pass ngay từ đầu.

## 4. Đọc HTML report

HTML report trình bày kết quả theo cách thuận tiện cho người kiểm thử và developer. Nó thường có trang tổng quan, danh sách package/class, số test, thời gian chạy và trang chi tiết từng class/test.

Khi đọc HTML, đi theo thứ tự:

1. Xác nhận tên task/suite và thời điểm tạo report.
2. Xem tổng số test, pass, failure, error và skipped.
3. Mở class hoặc nhóm có failure/error.
4. Đọc tên test, message, stack trace và thời gian.
5. Đối chiếu test với XML để lấy dữ liệu máy đọc hoặc tích hợp defect tracker.
6. Kiểm tra skipped và test chậm, không chỉ xem failure.

HTML phù hợp để điều tra thủ công, nhưng không phải nguồn lý tưởng duy nhất cho tự động hóa. Cấu trúc HTML có thể thay đổi theo plugin và phiên bản. CI nên dùng XML hoặc API/report format được công cụ hỗ trợ, còn HTML nên được lưu làm artifact cho người đọc.

### Đọc chi tiết failure

Một trang failure tốt cần giúp trả lời:

- Test nào thất bại và thuộc class/module nào?
- Assertion hoặc exception nào gây thất bại?
- Expected và actual là gì?
- Stack trace chỉ tới dòng code hoặc test nào?
- Có thông tin môi trường, dữ liệu hoặc log liên quan không?
- Test đã chạy bao lâu và có retry hay không?

Nếu HTML report chỉ có message ngắn, mở XML để kiểm tra stack trace và output được đính kèm. Sau đó đối chiếu console log, application log và artifact của cùng run ID.

## 5. Maven Surefire: chạy unit test và đọc report

Maven Surefire Plugin thường chạy unit test trong lifecycle phase `test`. Lệnh phổ biến:

```bash
mvn test
```

Hoặc dùng Maven Wrapper của dự án:

```bash
./mvnw test
```

Surefire thường ghi XML report vào:

```text
target/surefire-reports/TEST-*.xml
```

Các file `.txt` trong cùng thư mục thường chứa phần tổng kết hoặc output của từng class/test tùy cấu hình. Report HTML không phải lúc nào cũng được tạo tự động bởi `mvn test`; có thể dùng Maven Surefire Report Plugin để tạo trang HTML từ report đã có.

Ví dụ chạy goal tạo HTML report:

```bash
mvn surefire-report:report
```

Goal và vị trí output có thể được tùy chỉnh trong POM. Hãy xem cấu hình plugin của dự án thay vì giả định mọi module đều dùng cùng đường dẫn.

### Ý nghĩa mã thoát của Maven Surefire

Mặc định, nếu test thất bại, Surefire làm build thất bại và Maven thường trả mã thoát khác 0. Nếu test pass và các phase khác thành công, lệnh thường trả 0. Tuy nhiên, mã thoát khác 0 cũng có thể do compile, dependency resolution, plugin hoặc cấu hình, nên cần xem log để biết lỗi xảy ra ở phase nào.

Các cấu hình như `testFailureIgnore` có thể khiến Maven tiếp tục và không làm build thất bại chỉ vì test failure. Dùng cấu hình này cần có lý do rõ ràng; nếu bật mà pipeline không kiểm tra XML report, job có thể xanh dù test fail. `skipTests` và `maven.test.skip` cũng có hành vi khác nhau: một cấu hình có thể bỏ thực thi test nhưng vẫn biên dịch test source, cấu hình kia có thể bỏ cả compile test. Hãy kiểm tra property thực tế của plugin và phiên bản dự án.

Nếu task bắt buộc phải có test, xem xét cấu hình fail khi không tìm thấy test, chẳng hạn các tùy chọn `failIfNoTests` hoặc `failIfNoSpecifiedTests` phù hợp với Surefire version. Không bật một cách máy móc cho module được thiết kế không có test.

## 6. Maven Failsafe: đọc integration test đúng lifecycle

Failsafe Plugin thường được dùng cho integration test. Khác với Surefire, Failsafe thường ghi nhận lỗi ở phase `integration-test` nhưng trì hoãn quyết định làm build thất bại đến phase `verify`. Vì vậy, luồng phổ biến là:

```bash
mvn verify
```

Chỉ chạy:

```bash
mvn integration-test
```

có thể chưa thực hiện bước `failsafe:verify` để kết luận cuối cùng về integration test. Khi kiểm tra pipeline, cần xác minh goal `integration-test` và `verify` đều được chạy theo cấu hình dự án.

Failsafe thường lưu XML report tại:

```text
target/failsafe-reports/TEST-*.xml
```

Surefire và Failsafe có thể cùng tạo report trong một build. Không trộn hai thư mục thành một nhóm mà mất thông tin suite. Báo cáo cần cho biết file thuộc unit test hay integration test, module nào và goal/task nào tạo ra.

Nếu integration test fail nhưng pipeline vẫn xanh, kiểm tra lệnh có dừng ở `integration-test` hay không, goal `verify` có được bind không và cấu hình ignore failure có đang bật không.

## 7. Tạo HTML report với Maven

Maven Surefire Report Plugin có thể đọc XML report và tạo HTML. Trong dự án, plugin có thể được khai báo trong `reporting` hoặc gọi goal trực tiếp theo cấu hình.

Ví dụ cấu hình plugin ở mức minh họa:

```xml
<reporting>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-surefire-report-plugin</artifactId>
            <version>${surefire-report.version}</version>
        </plugin>
    </plugins>
</reporting>
```

HTML report chỉ có thể phản ánh những XML report mà plugin tìm thấy. Nếu test chưa chạy, XML không tồn tại hoặc đường dẫn report bị tùy chỉnh, trang HTML có thể rỗng hoặc không cập nhật. Khi cần tạo report sau một lần chạy thất bại, hãy bảo đảm bước tạo HTML vẫn được thực hiện theo chiến lược CI phù hợp và dùng report XML của đúng run.

## 8. Gradle: đọc XML và HTML report

Gradle `Test` task mặc định thường tạo cả XML và HTML report. Với task tên `test`, các đường dẫn mặc định thường là:

```text
build/test-results/test/TEST-*.xml
build/reports/tests/test/index.html
```

Nếu task có tên khác, ví dụ `integrationTest`, thư mục report thường gắn với tên task đó:

```text
build/test-results/integrationTest/
build/reports/tests/integrationTest/index.html
```

Đường dẫn có thể thay đổi nếu build script cấu hình lại `reports.junitXml` hoặc `reports.html`. Trong multi-project build, mỗi subproject có report riêng; pipeline cần thu thập report từ tất cả module cần thiết.

Chạy test:

```bash
./gradlew test
```

Chạy test của một module:

```bash
./gradlew :orders:test
```

Chạy một class cụ thể:

```bash
./gradlew test --tests "com.example.orders.OrderServiceTest"
```

Gradle thường làm task/build thất bại khi test fail, trừ khi cấu hình `ignoreFailures` hoặc cách xử lý task thay đổi. Nếu `ignoreFailures = true`, cần có bước kiểm tra XML/report riêng để bảo đảm failure không bị bỏ qua.

### Đọc trạng thái task Gradle

Ngoài kết quả từng test, log Gradle có thể hiển thị task `SUCCESS`, `FAILED`, `UP-TO-DATE`, `FROM-CACHE` hoặc `SKIPPED`. Đây là trạng thái của task, không phải trạng thái của từng test.

| Trạng thái task | Ý nghĩa khái quát | Cần lưu ý |
| --- | --- | --- |
| `SUCCESS` | Task hoàn thành thành công | Vẫn cần xem report để biết test có thực sự chạy và có bị skip không |
| `FAILED` | Task thất bại | Có thể do test fail hoặc lỗi khác của task |
| `UP-TO-DATE` | Output được xem là còn hợp lệ, task không cần chạy lại | Không đồng nghĩa test vừa được thực thi trong lần build này |
| `FROM-CACHE` | Output được lấy từ build cache | Kiểm tra policy và provenance nếu cần bằng chứng thực thi mới |
| `SKIPPED` | Task không được thực hiện theo điều kiện hoặc cấu hình | Xác định lý do skip và suite có bắt buộc hay không |

Nếu cần bắt buộc chạy lại test để điều tra, có thể dùng tùy chọn phù hợp như `--rerun-tasks` hoặc cấu hình task; không nên dùng thường xuyên mà không hiểu tác động tới cache và thời gian build.

## 9. Mã thoát của lệnh chạy và cách shell truyền trạng thái

Exit code là số nguyên do tiến trình trả về cho shell. Quy ước phổ biến là `0` nghĩa là thành công và giá trị khác `0` nghĩa là có lỗi. Tuy nhiên, ý nghĩa cụ thể phụ thuộc công cụ và script wrapper.

### Ghi nhận exit code trong Bash

Trong Bash, `$?` là mã thoát của lệnh vừa chạy. Nếu chạy lệnh rồi gọi lệnh khác trước khi lưu `$?`, giá trị sẽ bị thay đổi.

```bash
./mvnw verify
test_exit_code=$?

echo "Maven exit code: ${test_exit_code}"
exit "${test_exit_code}"
```

Nếu pipe output qua `tee`, mặc định `$?` thường phản ánh lệnh cuối trong pipeline. Dùng `set -o pipefail` để pipeline trả trạng thái thất bại khi một lệnh trong pipe thất bại:

```bash
set -o pipefail
./gradlew test --info | tee test-run.log
test_exit_code=$?
exit "${test_exit_code}"
```

### Ghi nhận exit code trong PowerShell

Khi gọi chương trình native như `mvn.cmd`, `gradlew.bat` hoặc `java`, dùng `$LASTEXITCODE` để đọc exit code của tiến trình native. `$?` chỉ là trạng thái thành công/thất bại của câu lệnh PowerShell gần nhất và không thay thế được mã thoát chi tiết.

```powershell
& .\mvnw.cmd verify
$testExitCode = $LASTEXITCODE

Write-Host "Maven exit code: $testExitCode"
exit $testExitCode
```

Nếu chạy nhiều lệnh liên tiếp, lưu `$LASTEXITCODE` ngay sau lệnh cần kiểm tra. Một script wrapper cần trả lại mã lỗi của test task để CI nhận đúng trạng thái.

### Mã thoát khi có bước hậu xử lý

Pipeline thường cần upload report dù test fail. Nếu script chạy test, upload report rồi cuối cùng trả exit code của upload thay vì test, job có thể xanh sai. Hãy lưu mã thoát test trước, chạy bước hậu xử lý, sau đó trả lại trạng thái test theo policy.

Ví dụ logic:

```text
run tests
save test exit code
collect XML and HTML artifacts even if tests failed
validate expected report files
return test exit code (or report-validation failure if more severe)
```

Không dùng `|| true`, `continue-on-error` hoặc cấu hình ignore failure một cách vô điều kiện để che lỗi. Nếu cần cho pipeline tiếp tục nhằm thu thập artifact, hãy tách quyết định tiếp tục khỏi quyết định kết quả cuối.

## 10. Đọc kết quả tổng hợp và kiểm tra tính nhất quán

Khi xem một lần chạy, đối chiếu các con số giữa terminal, XML và HTML. Ví dụ:

| Nguồn | Giá trị ví dụ | Diễn giải |
| --- | ---: | --- |
| Exit code | `1` | Build/test task báo thất bại |
| XML `tests` | `120` | Có 120 test case/invocation được ghi nhận |
| XML `failures` | `2` | Hai test có assertion failure |
| XML `errors` | `1` | Một test gặp lỗi runtime/setup |
| XML `skipped` | `5` | Năm test bị bỏ qua |
| HTML summary | 112 pass, 2 fail, 1 error, 5 skipped | Tổng số khớp 120 |

Các số liệu chỉ minh họa. Khi đếm, cần chú ý retry, parameterized test, dynamic test và sharding có thể làm số invocation khác số method hoặc số class. Một số report tính `tests` theo invocation; một số hệ thống tổng hợp theo test case hoặc node. Hãy hiểu định nghĩa của nguồn trước khi so sánh.

Nếu số liệu không khớp, kiểm tra:

- XML có file nào bị thiếu hoặc bị ghi đè không?
- Report có thuộc cùng build/run ID không?
- HTML được tạo từ XML mới hay đang hiển thị report cũ?
- Có nhiều module, task hoặc shard chưa được tổng hợp không?
- Retry có tạo thêm testcase/attempt hoặc node mở rộng không?
- Có test bị filter, skipped hoặc aborted không?
- Parser có cộng trùng root `testsuites` và child `testsuite` không?

## 11. Xử lý trường hợp không có XML hoặc HTML report

Không có report không đồng nghĩa không có lỗi. Có thể test chưa bắt đầu vì compile/dependency failure; task bị skip; report output được tùy chỉnh; thư mục bị xóa; plugin không chạy; hoặc bước upload artifact không thực hiện.

| Quan sát | Nguyên nhân có thể | Cách điều tra |
| --- | --- | --- |
| Không có XML và exit code khác 0 | Build fail trước khi test hoặc test provider không khởi chạy | Đọc log từ đầu, xác định phase/task cuối cùng |
| Không có XML nhưng exit code 0 | Test bị skip, không có test, report tắt hoặc task không chạy | Kiểm tra task outcome, filters, source set và cấu hình report |
| Có XML nhưng không có HTML | HTML plugin/report task chưa chạy hoặc bị cấu hình tắt | Chạy/kiểm tra bước tạo HTML và đường dẫn output |
| HTML có dữ liệu cũ | Workspace không được clean hoặc HTML không được tạo lại | Kiểm tra timestamp, run ID và bước clean/report |
| Report chỉ có một phần test | Test process bị kill, timeout hoặc worker crash | Đối chiếu log, process exit, shard và report từng worker |
| CI không lưu report khi job fail | Artifact upload chỉ chạy khi job thành công | Cấu hình bước upload luôn chạy sau test, nếu runner hỗ trợ |

Với lần chạy cần điều tra, lưu cả log console và trạng thái task. Đừng tạo một HTML report mới từ XML cũ mà không ghi rõ nguồn, vì người đọc có thể tưởng đó là kết quả của lần chạy hiện tại.

## 12. Thu thập report trong CI/CD

CI nên giữ report kể cả khi test fail. Bước upload artifact cần chạy theo cơ chế “always” hoặc “finally” của nền tảng CI, nhưng không được làm mất exit code ban đầu.

Một quy trình gợi ý:

1. Tạo run ID và ghi build/commit/module/task.
2. Chạy Maven/Gradle và lưu console log.
3. Lưu exit code ngay sau tiến trình test.
4. Tìm XML report trong tất cả module/task/shard dự kiến.
5. Tạo hoặc lưu HTML report nếu có.
6. Kiểm tra report thuộc đúng run và có số test phù hợp với suite bắt buộc.
7. Upload XML, HTML, log và artifact evidence dù test task thất bại.
8. Trả trạng thái cuối theo exit code test và policy kiểm tra report.

Artifact nên có tên hoặc metadata chứa project/module, task, run ID, commit và environment. Với report XML, giữ nguyên cấu trúc file thay vì chỉ upload một summary đã rút gọn; công cụ CI có thể cần file gốc để hiển thị từng test.

### Chính sách retention

Giữ report đủ lâu để điều tra regression và so sánh xu hướng. Có thể giữ report chi tiết ngắn hạn và lưu số liệu tổng hợp dài hạn. Không giữ vô thời hạn các artifact có thể chứa dữ liệu nhạy cảm; cần kiểm tra log, HAR và output trước khi chia sẻ.

## 13. Ví dụ Maven: chạy test, tạo report và giữ exit code

Một script Bash có thể chạy `verify`, lưu mã thoát, sau đó vẫn thực hiện bước thu thập report. Đây là minh họa về luồng điều khiển; đường dẫn HTML phụ thuộc cấu hình plugin.

```bash
#!/usr/bin/env bash
set -o pipefail

./mvnw verify 2>&1 | tee maven-verify.log
test_exit_code=$?

./mvnw surefire-report:report
report_exit_code=$?

echo "Test/build exit code: ${test_exit_code}"
echo "HTML report generation exit code: ${report_exit_code}"

if [ "${test_exit_code}" -ne 0 ]; then
  exit "${test_exit_code}"
fi

exit "${report_exit_code}"
```

Trong pipeline thật, cần bảo đảm bước tạo HTML không chạy lại test ngoài ý muốn và report plugin đọc đúng XML đã tạo. Nếu `verify` thất bại trước khi có XML, HTML có thể không có dữ liệu. Bước thu thập artifact vẫn nên upload log và các report đã tồn tại.

Nếu dự án dùng Failsafe, `verify` là phase quan trọng để áp dụng kết quả integration test. Chạy report goal sau đó cần phân biệt report Surefire và Failsafe; không giả định một report HTML bao gồm cả hai nếu plugin không được cấu hình như vậy.

## 14. Ví dụ Gradle: giữ report khi test fail

Gradle `Test` task có thể cấu hình report XML/HTML và `ignoreFailures`. Mặc định nên giữ hành vi fail build khi test fail. Nếu pipeline cần chạy bước hậu xử lý, dùng cấu trúc CI hoặc task phụ thuộc phù hợp thay vì bật ignore failure chỉ để lấy report.

Ví dụ cấu hình report:

```kotlin
tasks.test {
    reports {
        junitXml.required.set(true)
        html.required.set(true)
    }
}
```

Ví dụ chạy và ghi exit code trong Bash:

```bash
./gradlew test --info 2>&1 | tee gradle-test.log
test_exit_code=$?

echo "Gradle test exit code: ${test_exit_code}"
find . -path "*/build/test-results/*/*.xml" -type f

exit "${test_exit_code}"
```

`set -o pipefail` cần được bật trước pipeline nếu muốn giữ lỗi từ Gradle khi output được pipe qua `tee`. Với PowerShell, dùng `$LASTEXITCODE` ngay sau `gradlew.bat`.

Nếu build có nhiều subproject, kiểm tra report ở từng module. Một module không có test có thể không sinh XML, trong khi module khác có report bình thường. Chính sách zero-test nên được áp dụng theo suite/task bắt buộc chứ không phải bắt buộc mọi thư mục module đều có XML.

## 15. Ví dụ phân tích một lần chạy thất bại

Giả sử CI chạy `./gradlew :orders:test` và trả exit code `1`. HTML cho thấy một test fail, XML có `tests="48"`, `failures="1"`, `errors="0"`, `skipped="2"`.

Quy trình điều tra:

1. Xác nhận task `:orders:test` thực sự chạy, không phải `UP-TO-DATE` hoặc `SKIPPED`.
2. Xác nhận XML và HTML có cùng timestamp/run ID với job.
3. Mở class/test bị fail trong HTML.
4. Đọc node `failure` trong XML để lấy message và stack trace.
5. Đối chiếu log console, application log và test evidence của cùng run.
6. Kiểm tra hai test skipped có lý do được chấp nhận hay không.
7. Ghi nhận exit code `1` là phù hợp với failure count và chính sách fail-on-test-failure.
8. Lưu XML, HTML, log và commit/build metadata làm artifact cho defect.

Nếu HTML lại cho thấy tất cả pass nhưng exit code vẫn `1`, cần tìm lỗi task khác như report validation, compilation, test worker crash hoặc bước build sau test. Exit code phản ánh toàn bộ lệnh, không chỉ assertion trong test.

## 16. Các lỗi đọc report thường gặp

| Sai lầm | Hệ quả | Cách xử lý |
| --- | --- | --- |
| Chỉ nhìn exit code | Không biết test nào fail hoặc build fail ở phase nào | Đọc log và report XML/HTML cùng nhau |
| Chỉ nhìn HTML | Khó tự động hóa và có thể bỏ sót report file/module | Giữ XML làm artifact máy đọc |
| Coi skipped là pass | Đánh giá quá cao phạm vi đã kiểm thử | Báo cáo skipped riêng và ghi lý do |
| Coi exit code 0 là đã chạy test | Có thể suite rỗng hoặc task bị skip | Kiểm tra discovered/executed count và task outcome |
| Chạy `mvn integration-test` rồi kết luận Failsafe pass | Có thể chưa chạy goal `verify` | Chạy lifecycle `mvn verify` và kiểm tra Failsafe result |
| Bật `ignoreFailures` để job xanh | Che giấu test failure | Giữ failure state và upload report trong bước hậu xử lý |
| Dùng XML cũ trong workspace | Kết luận nhầm kết quả của run hiện tại | Clean workspace hoặc xác minh run ID/timestamp |
| Cộng cả root và child suite count | Đếm test hai lần | Tổng hợp đúng một cấp của XML |
| Upload artifact chỉ khi job pass | Mất bằng chứng khi test fail | Dùng bước upload luôn chạy sau test |
| Không phân biệt retry với pass lần đầu | Che giấu flaky test | Lưu attempt history và metadata retry |

## 17. Checklist đọc và bàn giao test report

Khi kết thúc một lần chạy Maven hoặc Gradle, hãy xác nhận:

- [ ] Đúng module, task/goal, profile và bộ lọc đã được chạy.
- [ ] Exit code được ghi ngay sau tiến trình test và không bị lệnh khác ghi đè.
- [ ] Đã xác định build fail hay test fail.
- [ ] XML report thuộc đúng run ID, commit, build và task.
- [ ] Đã đọc `tests`, `failures`, `errors`, `skipped` và các node chi tiết.
- [ ] Không cộng trùng số liệu root/child suite hoặc giữa retry/shard.
- [ ] HTML report được tạo từ XML hiện tại và mở được.
- [ ] Skipped, aborted, retried và zero-test được phân loại riêng.
- [ ] Với Maven Failsafe, lifecycle đã chạy tới `verify`.
- [ ] Với Gradle, task outcome được phân biệt với trạng thái từng test.
- [ ] Pipeline lưu XML, HTML, console log và evidence kể cả khi test fail.
- [ ] Bước upload artifact không làm mất exit code test ban đầu.
- [ ] Chính sách zero-test và ignore-failure được cấu hình theo từng suite.

Đọc XML, HTML và exit code như ba góc nhìn bổ sung giúp nhóm đánh giá đúng kết quả kiểm thử. XML hỗ trợ tổng hợp và truy vết từng test, HTML hỗ trợ điều tra, còn exit code truyền trạng thái của lệnh cho CI/CD. Khi đối chiếu chúng với log, task/goal và số test thực sự chạy, nhóm có thể phân biệt test failure với build failure, phát hiện suite rỗng hoặc report cũ, và giữ được bằng chứng cần thiết cho defect và regression.
