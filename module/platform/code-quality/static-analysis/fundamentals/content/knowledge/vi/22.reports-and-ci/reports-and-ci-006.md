# Lưu báo cáo khi tác vụ kiểm tra thất bại

Một lần chạy kiểm tra Java thất bại thường là lúc nhóm cần **báo cáo nhất**. Unit test vừa chỉ ra một hồi quy, analyzer vừa tìm thấy đường dữ liệu nguy hiểm, hoặc build vừa dừng vì lỗi biên dịch. Nếu pipeline chỉ lưu report khi mọi bước thành công, nhóm có thể mất chính những bằng chứng giúp tìm nguyên nhân. Ngược lại, nếu pipeline cố làm cho job xanh bằng cách bỏ qua exit code, kết quả sẽ gây hiểu nhầm rằng mã đã đạt chất lượng.

Bài học **“Lưu báo cáo khi tác vụ kiểm tra thất bại”** thuộc chương **Báo cáo và CI** của module `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS`. Module tập trung vào nguyên lý phân tích tĩnh mã nguồn và bytecode Java, luồng điều khiển, luồng dữ liệu, diễn giải trừu tượng, các quy tắc phát hiện lỗi và nguy cơ bảo mật, cách đọc cảnh báo và tích hợp công cụ vào IDE, build, CI.

Mục tiêu của bài là thiết kế một quy trình trong đó **kết quả kiểm tra, trạng thái tác vụ và việc lưu bằng chứng là ba việc riêng biệt**. Khi một task thất bại, pipeline vẫn cố thu thập log và báo cáo đã tạo; trạng thái thất bại vẫn được giữ lại; báo cáo thiếu hoặc phân tích chưa hoàn tất được ghi nhận rõ là **partial/incomplete**, không bị diễn giải thành “không có finding”.

Sau bài này, bạn có thể:

- Phân biệt lỗi mã nguồn, lỗi kiểm tra theo policy, lỗi cấu hình analyzer, lỗi hạ tầng, timeout và lỗi lưu báo cáo.
- Xác định report nào được tạo trước/sau mỗi bước build và report nào có thể không tồn tại nếu bước phụ thuộc chưa chạy.
- Cấu hình Gradle/Maven để tiếp tục những tác vụ độc lập khi phù hợp và giữ exit code thật.
- Thiết kế bước thu thập artifact chạy cả khi bước kiểm tra thất bại.
- Dùng GitHub Actions hoặc GitLab CI để lưu test results, static-analysis reports, log và metadata sau failure.
- Phân biệt **job failed**, **analysis failed**, **report missing**, **scan incomplete** và **policy gate failed**.
- Bảo vệ báo cáo khỏi bị ghi đè, thiếu module, upload sai commit hoặc lộ thông tin nhạy cảm.
- Kiểm chứng pipeline bằng những ca cố ý làm test/analyzer thất bại.

## 1. Nguyên tắc: thất bại không phải lý do để vứt bỏ bằng chứng

Một task phân tích tĩnh có thể tạo báo cáo rồi trả exit code khác 0 vì phát hiện vi phạm policy. Một task khác có thể dừng trước khi tạo report vì không khởi tạo được engine. Hai tình huống đều có thể khiến build đỏ, nhưng **bằng chứng còn lại khác nhau**.

Ví dụ:

```text
Run A:
  Checkstyle parsed the source
  Findings were written to checkstyle-report.xml
  The configured violation threshold was exceeded
  Task outcome: FAILED_BY_POLICY

Run B:
  Checkstyle could not load its configuration
  No source analysis was completed
  Task outcome: FAILED_TO_EXECUTE
  Report: NOT_PRODUCED
```

Nếu chỉ lưu dòng “Checkstyle failed”, người review không biết phải sửa code hay sửa cấu hình. Nếu chỉ nhìn thấy không có XML, họ cũng không biết task không tìm thấy vấn đề hay chưa hề chạy.

**Nguyên tắc vận hành:** thu thập mọi bằng chứng đã có, giữ trạng thái thất bại gốc, và mô tả rõ phần nào chưa được kiểm tra.

Một pipeline đáng tin phải làm được cả ba:

1. **Giữ kết quả:** lưu report, log, test result và metadata đã được tạo.
2. **Giữ sự thật:** build/analyzer vẫn trả trạng thái thất bại theo policy; bước upload không biến failure thành success.
3. **Giữ giới hạn:** ghi nhận module/task chưa chạy, timeout, report thiếu hoặc scan dở dang.

## 2. Bốn trạng thái cần tách riêng

Đừng dùng một trường `status` duy nhất để mô tả toàn bộ lần chạy. Nên tách ít nhất bốn chiều:

| Chiều | Câu hỏi | Ví dụ trạng thái |
| --- | --- | --- |
| **Build/test execution** | Build và test đã chạy tới đâu? | `PASSED`, `FAILED`, `PARTIAL`, `CANCELLED`, `SKIPPED` |
| **Analysis execution** | Analyzer có thực sự hoàn thành trên scope yêu cầu không? | `COMPLETED`, `COMPLETED_WITH_FINDINGS`, `FAILED_TO_EXECUTE`, `PARTIAL`, `NOT_RUN` |
| **Report persistence** | Bằng chứng có được ghi và lưu lại không? | `STORED`, `PARTIAL`, `MISSING`, `UPLOAD_FAILED` |
| **Policy gate** | Commit có đạt điều kiện hợp nhất/phát hành không? | `PASS`, `FAIL`, `REVIEW_REQUIRED`, `INCOMPLETE` |

Ví dụ một lần chạy có thể có:

```yaml
build:
  outcome: FAILED
  reason: TEST_FAILURE

analysis:
  checkstyle: COMPLETED_WITH_FINDINGS
  spotbugs: NOT_RUN
  reason_spotbugs: REQUIRED_COMPILE_TASK_FAILED

reports:
  junit_xml: STORED
  checkstyle_xml: STORED
  spotbugs_report: NOT_PRODUCED
  build_log: STORED

policy_gate: FAIL
scope_complete: false
```

Đây là **manifest minh họa**, không phải schema bắt buộc của Gradle hay CI. Nó cho thấy test có thể thất bại, Checkstyle vẫn hoàn thành, SpotBugs không thể chạy vì thiếu bytecode, còn report đã tạo vẫn được lưu.

### Không có report không đồng nghĩa không có lỗi

Các trạng thái sau khác nhau:

- `NO_FINDINGS`: analyzer đã chạy đầy đủ, report hợp lệ và không có finding theo rule/scope đã bật.
- `REPORT_NOT_PRODUCED`: analyzer chưa tạo được report hoặc dừng trước bước ghi.
- `REPORT_NOT_UPLOADED`: report có trên runner nhưng bước lưu artifact thất bại.
- `ANALYSIS_PARTIAL`: chỉ một phần source/module/path được phân tích.
- `ANALYSIS_SKIPPED`: task không chạy do dependency hoặc điều kiện.
- `UNKNOWN`: không đủ thông tin để kết luận.

Chỉ trạng thái đầu tiên mới có thể được hiểu là “không có finding” trong phạm vi quét được xác nhận. **Một thư mục report rỗng không phải bằng chứng sạch.**

## 3. Phân loại nguyên nhân thất bại trước khi thiết kế cách lưu

| Loại thất bại | Ví dụ Java/CI | Báo cáo có thể còn lại | Cách diễn giải |
| --- | --- | --- | --- |
| **Compilation failure** | Sai kiểu, thiếu dependency, lỗi annotation processor | Compiler log; có thể không có bytecode mới hoặc test report | Các analyzer phụ thuộc bytecode có thể chưa chạy |
| **Test failure** | Assertion thất bại, exception ngoài dự kiến | JUnit XML, HTML test report, log; static checks độc lập có thể vẫn chạy | Test đã chạy và phát hiện hành vi không đạt |
| **Policy violation** | Checkstyle/PMD/SpotBugs gate vượt ngưỡng | Report thường có thể đã được ghi trước khi task trả failure | Finding cần triage; không phải engine crash |
| **Analyzer startup/config failure** | XML ruleset sai, không nạp được plugin, classpath thiếu | Log và có thể có diagnostic report | Không có kết quả phân tích hợp lệ |
| **Analyzer internal failure** | Exception trong engine, lỗi parser hoặc OOM | Log, stack trace, report dở dang nếu có | Phân tích chưa hoàn tất; không coi là zero findings |
| **Timeout/cancellation** | Runner hết thời gian hoặc người dùng hủy job | Một phần report/log tùy thời điểm | Ghi rõ phần đã quét và phần còn thiếu |
| **Report generation failure** | Không ghi được file, hết dung lượng, lỗi serialize | Log và có thể có file tạm | Có thể đã phân tích nhưng không lưu được kết quả đầy đủ |
| **Artifact upload failure** | Mất mạng, quyền lưu trữ sai, artifact quá giới hạn | File vẫn có thể tồn tại trên runner đến khi job kết thúc | Kết quả local có nhưng không được lưu bền vững |
| **Infrastructure failure** | Dependency repository không truy cập được, runner mất kết nối | Log và một số report đã có | Không gán nhãn lỗi mã nguồn nếu chưa có bằng chứng |

### Hai loại “task failed” thường bị nhầm

**Analyzer tìm thấy finding và fail theo ngưỡng**: đây có thể là một lần phân tích hoàn tất thành công về mặt kỹ thuật nhưng policy không đạt.

**Analyzer không thể chạy**: đây là lỗi thực thi, không phải một lần scan có kết quả sạch hay bẩn.

Hãy xem **exit code, log, report và trạng thái scope** cùng nhau. Không suy luận chỉ từ màu đỏ/xanh của job.

## 4. Thứ tự pipeline quyết định report nào có thể tồn tại

Một build Java có quan hệ phụ thuộc:

```mermaid
flowchart TD
    A["Checkout + JDK + dependencies"] --> B["Compile main / generated source"]
    B --> C["Compile tests"]
    C --> D["Run unit and integration tests"]
    B --> E["Source analysis"]
    B --> F["Bytecode analysis"]
    D --> G["Test reports"]
    E --> H["Static-analysis reports"]
    F --> H
    G --> I["Collect logs and reports"]
    H --> I
    I --> J["Upload artifacts"]
    J --> K["Apply final quality gate"]
```

Sơ đồ cho thấy các task độc lập có thể chạy song song. Nhưng analyzer bytecode phụ thuộc vào **class files hợp lệ**; nếu compile thất bại thì không được giả vờ rằng bytecode scanner đã kiểm tra source mới.

Ví dụ:
- Compile thành công, test thất bại: JUnit report có thể có; source checks và bytecode checks độc lập vẫn có thể chạy.
- Compile thất bại: compiler log có; bytecode mới không đầy đủ; một số source-only checks vẫn có thể chạy.
- SpotBugs thất bại vì rule violation: report có thể được tạo; task vẫn trả non-zero.
- Runner bị hủy trước khi upload: report có thể còn trên máy runner nhưng không được lưu artifact.

**Thiết kế đúng không bắt mọi task chạy bất chấp dependency.** Nó cho phép task độc lập tiếp tục khi có thể, nhưng đánh dấu task phụ thuộc chưa chạy là `NOT_RUN` hoặc `SKIPPED`.

## 5. Xác định nơi mỗi công cụ ghi báo cáo

Trước khi thêm bước upload, phải biết **đường dẫn thực tế** mà tool sử dụng. Không nên đoán tên report chỉ từ tên plugin.

| Thành phần Java | Vị trí thường gặp hoặc cần cấu hình | Điều kiện |
| --- | --- | --- |
| Gradle test results | `build/test-results/test/` | Test task đã thực sự chạy |
| Gradle HTML test report | `build/reports/tests/test/` | Test report được bật và task tạo report |
| Gradle Checkstyle | `build/reports/checkstyle/` hoặc đường dẫn đã cấu hình | Checkstyle task chạy; report format được bật |
| Gradle PMD | `build/reports/pmd/` hoặc đường dẫn đã cấu hình | PMD task chạy; report format được bật |
| SpotBugs Gradle plugin | Đường dẫn report theo plugin/task/config | Đúng plugin version và task đã chạy |
| Maven Surefire | `target/surefire-reports/` | Unit tests đã được thực thi |
| Maven Failsafe | `target/failsafe-reports/` | Integration-test goals đã chạy |
| Maven Checkstyle | Theo goal và `outputFile`/report configuration | Không phải mọi goal đều ghi cùng một file |
| SAST/taint analyzer | Đường dẫn output được cấu hình trong tool | Tùy engine và định dạng |
| Compiler/build | Console log hoặc file log được lưu riêng | Build runner cần giữ stdout/stderr |

Các đường dẫn là **vị trí phổ biến hoặc ví dụ**, không phải cam kết của mọi plugin. Hãy chạy thử một lần, kiểm tra file thực tế, rồi đưa path ấy vào artifact configuration.

### Bảo đảm report được bật trước khi task thất bại

Một số plugin có tùy chọn chỉ tạo HTML khi chạy report goal; một số task tạo XML trước khi ném lỗi policy. Nếu chỉ bật gate mà không bật report output, CI có thể biết task thất bại nhưng không có danh sách finding dễ đọc.

Cần xác nhận:
- Report format được bật (`XML`, `HTML`, `SARIF` hoặc định dạng engine hỗ trợ).
- Output path ổn định và nằm trong workspace/artifact directory.
- Report được flush/đóng file trước khi task kết thúc.
- File không bị bước `clean` hoặc cleanup xóa trước upload.
- Nếu task fail sớm, log vẫn lưu được để giải thích report không được tạo.

## 6. Gradle: tiếp tục các task độc lập và giữ báo cáo

Gradle có option `--continue`. Khi một task thất bại, Gradle cố tiếp tục những task **không phụ thuộc vào task đã thất bại**, rồi báo lỗi sau khi hoàn thành những việc còn có thể chạy.

Ví dụ:

```bash
./gradlew --no-daemon --continue check --console=plain
```

Nếu `test` thất bại nhưng Checkstyle là task độc lập, Gradle có thể tiếp tục chạy Checkstyle. Nếu `compileJava` thất bại, SpotBugs phụ thuộc bytecode của module ấy không thể phân tích đúng artifact mới và có thể bị bỏ qua.

`--continue` **không biến failure thành success**. Lệnh vẫn trả exit code khác 0 khi có task thất bại. Nó chỉ giúp thu thập thêm kết quả từ các task không phụ thuộc.

### Cấu hình report Checkstyle trong Gradle

Ví dụ Groovy DSL:

```groovy
plugins {
    id 'java'
    id 'checkstyle'
}

tasks.withType(org.gradle.api.plugins.quality.Checkstyle).configureEach {
    reports {
        xml.required = true
        html.required = true

        xml.outputLocation =
            layout.buildDirectory.file("reports/checkstyle/" + name + ".xml")
        html.outputLocation =
            layout.buildDirectory.file("reports/checkstyle/" + name + ".html")
    }
}
```

Đây là ví dụ cấu hình cho Gradle có Checkstyle plugin tương thích. API report và cú pháp có thể khác giữa các phiên bản; kiểm tra Gradle version của dự án. Điều quan trọng là **bật report trước khi chạy task** và xác minh output thực tế.

### Test reports khi test thất bại

Gradle test task thường tạo:
- XML kết quả dưới `build/test-results/test/`.
- HTML report dưới `build/reports/tests/test/`.

Khi một test assertion thất bại, report vẫn có thể chứa test case, stack trace và thời lượng. Khi compile test thất bại trước khi test runner khởi chạy, sẽ không có JUnit result cho những test chưa chạy; compiler log mới là bằng chứng phù hợp.

### Tránh chạy analyzer trên bytecode cũ

Nếu compile thất bại nhưng `build/classes/java/main` còn class files từ lần build trước, bytecode analyzer có thể vô tình đọc artifact cũ nếu task/config không bảo đảm dependency và output sạch. Khi đó report không đại diện cho source commit hiện tại.

Dùng build directory được làm sạch ở **đầu lần chạy** hoặc xác minh timestamp/identity của artifact. Không chạy `clean` sau khi failure xảy ra trước khi report được upload.

## 7. Maven: lưu test reports và giữ kết quả reactor

Maven thường ghi unit test reports của Surefire dưới:

```text
module-a/target/surefire-reports/
```

Integration test reports của Failsafe thường nằm dưới:

```text
module-a/target/failsafe-reports/
```

Các report này có thể được tạo khi test có assertion failure hoặc exception. Nếu compile thất bại trước test phase, test report có thể không tồn tại vì test chưa chạy.

### Tiếp tục module độc lập trong multi-module build

Maven có tùy chọn `--fail-at-end` (`-fae`) để cố gắng xây các project trong reactor không bị ảnh hưởng trực tiếp, rồi kết thúc với failure nếu có lỗi.

Ví dụ:

```bash
mvn -B --fail-at-end verify
```

Tùy chọn này **không bảo đảm mọi phase phía sau vẫn chạy trong chính module đã thất bại**. Nếu Surefire làm `test` phase thất bại, các phase sau trong lifecycle của module đó có thể không chạy. Các module phụ thuộc cũng có thể không build được. Hãy đọc reactor summary và report theo module.

### Không dùng `--fail-never` để giả vờ pipeline đạt

```bash
mvn -B --fail-never verify
```

`--fail-never` (`-fn`) có thể khiến Maven không trả failure theo cách phù hợp với quality gate. Không dùng nó để “giữ report rồi cho build xanh” nếu policy yêu cầu lỗi phải chặn merge.

Tốt hơn là tách **bước thực thi**, **bước lưu artifact** và **bước khôi phục gate**. Có thể dùng `--fail-at-end` để thu kết quả từ module độc lập, nhưng cuối cùng vẫn giữ kết luận thất bại nếu build/test không đạt.

### Checkstyle và các plugin báo cáo

Maven Checkstyle plugin có các goal kiểm tra và goal tạo report. Goal `check` có thể làm build thất bại khi vượt ngưỡng; goal tạo report có output theo cấu hình plugin. Không nên mặc định chỉ khai báo plugin trong `pom.xml` là report đã được tạo.

Đối với mỗi plugin:
1. Xác định goal nào được bind vào phase nào.
2. Bật định dạng report cần giữ.
3. Xác nhận đường dẫn output của từng module.
4. Xem hành vi khi có violation và khi engine lỗi.
5. Kiểm tra goal report có thể chạy độc lập hay phụ thuộc lifecycle đã thất bại.

## 8. GitHub Actions: upload report kể cả khi bước kiểm tra thất bại

Trong GitHub Actions, một step thông thường chỉ chạy sau khi step trước thành công. Để upload report sau failure, cần **điều kiện chạy rõ ràng**, ví dụ `if: always()`.

Ví dụ dưới đây giả định:
- Repository có Gradle Wrapper.
- Checkstyle/PMD và các task khác đã được cấu hình vào `check`.
- Report nằm trong các đường dẫn liệt kê.
- Runner dùng Ubuntu và shell Bash.

```yaml
name: Java verification

on:
  pull_request:
  push:

permissions:
  contents: read

jobs:
  verify:
    runs-on: ubuntu-latest

    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: Set up JDK
        uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '21'

      - name: Run checks and preserve console log
        id: checks
        continue-on-error: true
        run: |
          mkdir -p ci-reports/logs
          set -o pipefail
          ./gradlew --no-daemon --continue check --console=plain 2>&1 \
            | tee ci-reports/logs/gradle-check.log

      - name: Upload reports even after check failure
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: java-reports
          path: |
            ci-reports/**
            **/build/reports/**
            **/build/test-results/**
          if-no-files-found: warn
          retention-days: 14

      - name: Restore the verification failure
        if: always() && steps.checks.outcome == 'failure'
        run: exit 1
```

### Đọc đúng hành vi của workflow

- `continue-on-error: true` cho phép workflow đi tiếp sau step kiểm tra thất bại để upload report.
- `steps.checks.outcome` vẫn phản ánh step có outcome `failure`; `conclusion` có thể là `success` do `continue-on-error`.
- `if: always()` cho phép bước upload được xét chạy sau failure.
- `actions/upload-artifact` lưu các file đã được tạo trên runner.
- `if-no-files-found: warn` giúp upload step không tự thất bại chỉ vì một glob không có file; **nó không chứng minh scan hoàn tất**.
- Bước cuối khôi phục trạng thái thất bại nếu step kiểm tra thất bại, nên pipeline không được pass chỉ nhờ upload thành công.
- `set -o pipefail` giữ exit code lỗi của Gradle khi output được pipe qua `tee`; nếu thiếu `pipefail`, shell có thể chỉ trả exit code của `tee`.

Ví dụ này dùng `actions/checkout@v4`, `actions/setup-java@v4`, `actions/upload-artifact@v4` để minh họa cách nối step. Dự án nên pin action theo chính sách supply-chain của tổ chức, chẳng hạn commit SHA đã được duyệt, và chọn JDK đúng với toolchain thực tế thay vì mặc định mọi dự án dùng Java 21. Với matrix job, đặt tên artifact riêng theo module/JDK/OS để tránh nhầm kết quả.

### Khi nào dùng `always()` và khi nào dùng `!cancelled()`?

`always()` có thể chạy bước thu thập ngay cả khi job bị hủy; đôi khi điều này hữu ích để cố lưu dữ liệu, nhưng có thể kéo dài job đang bị cancel nếu bước thu thập bị treo. `!cancelled()` cho phép bước chạy sau failure thông thường nhưng không cố chạy sau cancellation. Chọn theo yêu cầu lưu bằng chứng và giới hạn thời gian của runner.

Dù chọn điều kiện nào, không thể bảo đảm upload hoàn tất nếu runner bị terminate đột ngột hoặc mất hạ tầng. Với pipeline quan trọng, nên dùng cả log/telemetry được lưu ở nền tảng và artifact upload, đồng thời ghi nhận những trường hợp không thể thu thập.

## 9. GitLab CI: dùng `artifacts: when: always`

GitLab CI hỗ trợ khai báo artifact được lưu ngay cả khi job thất bại:

```yaml
stages:
  - verify

java-checks:
  stage: verify
  image: gradle:8-jdk21
  script:
    - ./gradlew --no-daemon --continue check --console=plain
  artifacts:
    when: always
    expire_in: 14 days
    paths:
      - "**/build/reports/"
      - "**/build/test-results/"
```

Đây là **mẫu khái niệm**; image Gradle/JDK phải được chọn phù hợp và nên pin theo chính sách dự án. `artifacts: when: always` yêu cầu GitLab lưu các path đã khai báo ngay cả khi job có kết quả thất bại.

Một số lưu ý:
- `artifacts:reports:junit` có thể dùng để GitLab đọc kết quả JUnit và hiển thị trong giao diện test; cấu hình path phải khớp file thực tế.
- `artifacts:paths` lưu file để tải xuống; hai mục đích này có thể cùng tồn tại.
- Artifact `when: always` vẫn có giới hạn trong trường hợp job timeout hoặc runner bị mất đột ngột; không dựa vào nó như một bảo đảm tuyệt đối.
- Nếu path không tồn tại vì compile/test chưa chạy, report tương ứng không được tạo. Hãy giữ log và trạng thái task.
- `expire_in` phải phù hợp chính sách lưu giữ, audit và quyền truy cập.

Không nên dùng `allow_failure: true` cho cả job chỉ để report được lưu, nếu downstream pipeline hiểu job đó là đạt. Nếu cần tiếp tục pipeline để thu thập dữ liệu, phải có **quality gate riêng** giữ nguyên kết luận thất bại hoặc trạng thái cần review.

## 10. Không làm mất exit code khi thu log

Một lỗi thường gặp trong shell:

```bash
./gradlew check | tee gradle.log
```

Trong một số shell, exit code của pipeline là exit code của lệnh cuối (`tee`), nên failure từ Gradle có thể bị che. Bash có `pipefail` để trả lỗi từ pipeline:

```bash
set -o pipefail
./gradlew check --console=plain 2>&1 | tee gradle.log
```

Trong GitHub Actions, Bash shell mặc định của runner đã sử dụng `-e -o pipefail` cho script nhiều dòng theo cấu hình shell mặc định, nhưng ghi rõ `set -o pipefail` giúp ý định dễ đọc và tránh lệ thuộc khi chuyển script sang môi trường khác.

### Tránh `|| true`

```bash
./gradlew check || true
```

Lệnh này cố ý biến failure thành thành công của shell expression. Nếu không có bước khôi phục gate độc lập, pipeline có thể pass dù test hoặc analyzer thất bại.

Nếu cần tiếp tục để upload report:
- Dùng cơ chế `continue-on-error` có lưu outcome trong CI, hoặc
- Dùng script ghi lại exit code vào file/biến và **trả lại mã thất bại sau khi thu thập**.

Không bỏ qua exit code mà không lưu lại. Exit code là một phần của bằng chứng, nhưng cần đọc cùng report để biết nguyên nhân.

## 11. Thu thập log và report theo từng lớp

Một artifact hữu ích thường gồm nhiều nhóm:

| Nhóm artifact | Nội dung | Dùng để trả lời |
| --- | --- | --- |
| **Build logs** | Compiler output, Gradle/Maven log, task summary | Bước nào lỗi và vì sao? |
| **Test reports** | JUnit XML, HTML report, test log, stack trace | Test nào chạy, test nào fail, stack trace nào? |
| **Static-analysis reports** | Checkstyle/PMD/SpotBugs/SAST XML, JSON, SARIF | Rule nào phát hiện, vị trí và trace ra sao? |
| **Scan metadata** | Commit, JDK, tool/rule versions, source sets, modules, exit codes | Kết quả có tái hiện được và scope có đủ không? |
| **Environment diagnostics** | Phiên bản tool, dependency resolution, classpath summary | Có lệch môi trường hoặc thiếu dependency không? |
| **Partial output** | Report tạm, log trước timeout, module đã xong | Phần nào đã được kiểm tra trước khi dừng? |

### Console log không thay thế structured report

Log có thể chứa message hữu ích, nhưng parser khó phân biệt rule ID, file/line, fingerprint, severity và trace một cách ổn định. Structured report giúp CI tổng hợp và hiển thị finding.

Ngược lại, structured report có thể không ghi lý do engine crash hoặc dependency resolution thất bại. Vì vậy **giữ cả report lẫn log**, không chỉ một trong hai.

### Không gộp report từ nhiều lần chạy

Nếu report từ commit A còn trong workspace rồi job commit B chỉ tạo một phần output, upload glob có thể đính kèm cả file cũ. Dùng workspace sạch ở đầu job, output directory riêng cho từng run/module, hoặc xác minh report gắn đúng commit.

Không chạy lệnh `clean` **sau failure trước upload**. Dọn output cũ ở đầu run; sau khi task hoàn tất hoặc thất bại, giữ nguyên artifact cho đến khi upload xong.

## 12. Báo cáo một phần: ghi rõ những gì đã và chưa được phân tích

Giả sử dự án có ba module:

```text
api       : Checkstyle completed; no findings
service   : compile completed; SpotBugs report created with findings
worker    : compilation failed; bytecode analysis not run
```

Không nên tổng kết “toàn dự án có 5 finding và scan thành công”. Cách diễn đạt phù hợp:

```text
Overall analysis: PARTIAL
Modules requested: 3
Modules analyzed: 2 (with different analyzer coverage)
Modules incomplete: worker
Reports stored:
  api/checkstyle.xml
  service/spotbugs.xml
Failure:
  worker compile task failed
Gate:
  FAIL / INCOMPLETE according to project policy
```

Một báo cáo tổng hợp nên phân biệt:
- **Requested scope:** module, source set, artifact, rule cần quét.
- **Completed scope:** phần analyzer thực sự xử lý.
- **Skipped scope:** task không chạy do dependency/condition.
- **Failed scope:** engine chạy nhưng gặp lỗi.
- **Missing report:** đáng lẽ phải có nhưng không tìm thấy.
- **Upload status:** file đã được lưu trên nền tảng chưa.

### Không biến partial thành clean

Nếu analyzer timeout sau 8 trong 10 module, kết quả 8 module vẫn có thể hữu ích. Nhưng **2 module còn lại chưa được kiểm tra**. Gate có thể yêu cầu chạy lại hoặc review, chứ không thể kết luận toàn repository sạch.

## 13. Xử lý khi compile thất bại

Compile failure là trường hợp quan trọng vì nhiều analyzer cần class files mới.

Ví dụ:

```text
compileJava: FAILED
checkstyleMain: COMPLETED
test: SKIPPED (depends on compiled classes)
spotbugsMain: SKIPPED (no valid fresh bytecode)
```

Một source analyzer có thể parse một phần source nếu nó không cần compiler output; một compiler plugin hoặc bytecode scanner có thể không chạy được. Phải mô tả theo đúng công cụ.

**Các nguyên tắc:**

1. Lưu compiler output và lỗi annotation processor.
2. Lưu report của các source-only tasks đã hoàn thành.
3. Đánh dấu bytecode analyzer là `NOT_RUN` hoặc `SKIPPED`, không phải `PASS`.
4. Không dùng class files cũ nếu chúng không khớp commit hiện tại.
5. Sửa compile failure rồi chạy lại toàn bộ các bước phụ thuộc.
6. Nếu compile failure làm một source set không được biên dịch, ghi rõ source set đó.

Không chạy analyzer bytecode trên một artifact không xác định chỉ để có thêm một report. **Report sai commit còn nguy hiểm hơn report thiếu**, vì nó tạo cảm giác đã kiểm tra.

## 14. Xử lý khi test thất bại

Một test thất bại có thể vẫn tạo report hữu ích:

```text
Test: UserServiceTest.nullNameIsRejected
Result: FAILED
Expected: IllegalArgumentException
Actual: NullPointerException
Stack trace: ...
Duration: ...
```

Khi test task trả failure:
- Lưu JUnit XML và HTML report đã tạo.
- Lưu log test runner, stack trace và thông tin test được retry nếu có.
- Cho phép static analysis độc lập tiếp tục nếu build tool hỗ trợ.
- Giữ job ở trạng thái failure theo policy.
- Không sửa kết quả thành pass bằng `ignoreFailures` hoặc `testFailureIgnore` chỉ để bước upload chạy.

### Test không chạy khác test thất bại

| Trạng thái | Nghĩa |
| --- | --- |
| `FAILED` | Test đã chạy và assertion/exception không đạt |
| `SKIPPED` | Test được bỏ qua do cấu hình hoặc dependency |
| `NOT_RUN` | Test runner chưa khởi động |
| `ABORTED` | Test bị dừng do môi trường/hủy |
| `NO_REPORT` | Không có report được ghi hoặc lưu |

Một file JUnit XML không tồn tại khi compile test thất bại không có nghĩa test suite có 0 failure; nó có nghĩa **chưa có test result**.

## 15. Xử lý khi analyzer thất bại

Cần phân biệt ít nhất ba trường hợp:

### A. Analyzer hoàn tất và phát hiện vi phạm

Ví dụ Checkstyle ghi XML rồi task fail vì vượt ngưỡng. Lưu XML, log và trạng thái `COMPLETED_WITH_FINDINGS`. Đây là kết quả phân tích có thể triage.

### B. Analyzer không khởi động hoặc cấu hình lỗi

Ví dụ parser không đọc được ruleset. Lưu log và config identity; trạng thái là `FAILED_TO_EXECUTE`. Không ghi report rỗng như thể không có finding.

### C. Analyzer dừng giữa chừng

Ví dụ timeout hoặc OOM sau khi đã phân tích một số class. Nếu report tạm có thể đọc, lưu nó như **partial output**; ghi module/path đã hoàn tất nếu tool cung cấp; đánh dấu `PARTIAL`. Không so số finding của lần quét dở dang với một lần quét đầy đủ như hai số liệu tương đương.

### Exit code cần đi cùng trạng thái analyzer

Một số tool dùng non-zero khi:
- Có violation vượt threshold.
- Lỗi cấu hình.
- Lỗi nội bộ.
- Không tìm thấy input.
- Không ghi được report.

Mapping cụ thể phụ thuộc tool/version. **Không giả định mọi non-zero là “có bug” hoặc mọi zero là “đã scan đầy đủ”.** Lưu exit code, task outcome và report parser status.

## 16. Report chưa được upload: phân biệt lưu local và lưu bền vững

Một file tồn tại trên runner không đồng nghĩa nhóm có thể tải lại sau khi job kết thúc. Nên ghi hai trạng thái:

- **Produced:** tool đã tạo file ở workspace.
- **Persisted:** CI platform hoặc storage đã nhận và lưu artifact thành công.

Ví dụ:

```text
checkstyle.xml:
  produced: true
  size_bytes: 18422
  upload: success
  artifact: java-reports-12345-1

spotbugs.xml:
  produced: false
  reason: compile task failed before analysis

gradle-check.log:
  produced: true
  upload: failed
  reason: artifact service unavailable
```

Đây là mẫu mô tả. Nếu upload lỗi, phải báo **report persistence failure** riêng; không ghi “report đã được lưu” chỉ vì file từng tồn tại ở runner.

Với pipeline quan trọng, cân nhắc:
- Upload report vào artifact store của CI.
- Giữ log trong hệ thống log của runner/platform.
- Có đường dẫn/ID artifact trong PR hoặc build summary.
- Dùng storage thứ hai chỉ khi chính sách yêu cầu và đã được phê duyệt.
- Ghi lại trạng thái upload để biết bằng chứng nào còn thiếu.

Không nên đưa report vào một nơi không kiểm soát quyền truy cập chỉ để tránh mất file.

## 17. Đặt tên artifact và tổ chức thư mục

Tên artifact nên nhận diện được **run, commit, module và loại báo cáo**. Ví dụ:

```text
java-quality/
  run-<run-id>/
    <commit-short>/
      module-api/
        logs/
        test-results/
        checkstyle/
      module-service/
        logs/
        spotbugs/
        sast/
      manifest.yml
```

Cấu trúc này là ví dụ. Một số nền tảng CI tự tách artifact theo job; khi ấy tên artifact nên chứa matrix dimension để tránh ghi đè.

Một số quy tắc:
- **Không dùng một tên artifact giống nhau cho nhiều matrix jobs** nếu platform không hỗ trợ append/merge theo ý định.
- Không dùng một report path chung cho các module chạy song song.
- Ghi commit SHA đầy đủ trong metadata, không chỉ tên branch.
- Ghi attempt/run ID để phân biệt retry.
- Tách raw report khỏi normalized/aggregated report.
- Giữ log gốc, không chỉ bản tóm tắt đã parse.
- Nếu retry, không trộn report lần chạy thất bại với lần chạy sau nếu chưa có định danh rõ.

### Report tạm và report hoàn chỉnh

Nếu tool ghi file dần trong khi chạy, có thể có file dở dang sau crash. Nếu tool hỗ trợ, ghi vào tên `.partial` rồi chỉ đổi tên thành file hoàn chỉnh khi serialize thành công. Nếu không hỗ trợ, manifest phải đánh dấu `PARTIAL` và parser phải xác minh report có hợp lệ trước khi đọc.

Không đổi tên file JSON/XML hỏng thành report “final” mà không có kiểm tra cấu trúc.

## 18. Kiểm tra report trước khi lưu và hiển thị

Một artifact có thể tồn tại nhưng không dùng được. Trước khi aggregator đọc report, cần xác minh tối thiểu:

1. **File tồn tại:** đúng output path của task.
2. **Kích thước hợp lý:** không phải file rỗng khi tool tuyên bố có kết quả.
3. **Parse được:** XML/JSON/SARIF hợp lệ theo format/version.
4. **Gắn đúng run:** commit, module và analyzer version khớp.
5. **Trạng thái đầy đủ:** report ghi complete hay partial nếu tool có metadata.
6. **Đường dẫn đúng:** vị trí trong repository, không phải đường tuyệt đối của runner bị dùng như path source.
7. **Không chứa dữ liệu ngoài ý muốn:** secrets, token, request payload hoặc source fragment nhạy cảm.
8. **Không bị trộn cũ/mới:** timestamp hoặc run identity khớp.

Nếu report parse thất bại, giữ raw file và ghi `REPORT_INVALID`; đừng xóa bằng chứng chỉ vì parser không hiểu.

## 19. SARIF và các báo cáo chuẩn hóa

SARIF là định dạng trao đổi kết quả phân tích tĩnh dựa trên JSON. Khi analyzer hỗ trợ SARIF, report có thể mang:
- Thông tin tool và phiên bản.
- Rule ID và mô tả.
- Mức độ (`level`) và message.
- Vị trí file/line/region.
- Fingerprint để nhận diện finding qua lần chạy.
- Code flow hoặc các location liên quan, nếu engine xuất.

Khi tác vụ thất bại, SARIF có thể:
- Chứa findings đã được phát hiện trước khi task dừng.
- Chỉ có một phần kết quả.
- Không được tạo nếu engine lỗi trước khi serialize.
- Tồn tại nhưng không upload được.

**Không tự suy ra SARIF đầy đủ chỉ từ việc file tồn tại.** Kiểm tra schema/version, số run, tool identity và trạng thái hoàn tất do engine cung cấp. Một file JSON tùy ý không trở thành SARIF hợp lệ chỉ vì có đuôi `.sarif`.

### Lưu raw và normalized report

Nếu CI chuyển XML của tool thành SARIF hoặc một định dạng nội bộ, nên lưu:
- **Raw report** từ analyzer để điều tra khi converter có lỗi.
- **Normalized report** cho dashboard và PR annotations.
- **Conversion log** cùng version của converter.
- **Mapping rule ID** nếu có đổi tên/nhóm rule.

Nếu converter fail, raw report vẫn có thể giữ được; trạng thái upload và chuyển đổi cần tách riêng.

## 20. Không làm rò rỉ thông tin qua artifact

Report SAST và log có thể chứa:
- Đường dẫn nội bộ và tên package.
- Source snippets hoặc code flow.
- Tên bảng/cột, endpoint, cấu hình.
- Request sample hoặc dữ liệu test.
- Token, mật khẩu hoặc biến môi trường vô tình được in ra.
- Stack trace và thông tin hệ thống runner.

Trước khi lưu hoặc chia sẻ:
1. Không in secrets vào log ngay từ đầu.
2. Redact token/password nếu tool có thể xuất dữ liệu nhạy cảm.
3. Hạn chế quyền tải artifact theo repository/project/team.
4. Chọn retention phù hợp, không giữ vô hạn nếu không có lý do.
5. Tách artifact public của PR khỏi artifact bảo mật nội bộ.
6. Không upload toàn bộ workspace nếu chỉ cần thư mục report.
7. Xem xét dữ liệu từ pull request không đáng tin trước khi đưa vào dashboard dùng chung.

**Giữ report khi failure không có nghĩa lưu mọi file bằng mọi giá.** Cần giữ đúng bằng chứng phục vụ điều tra trong phạm vi quyền truy cập và retention đã phê duyệt.

## 21. Thời hạn lưu và khả năng tái hiện

Thời hạn lưu phụ thuộc:
- Thời gian review PR và xử lý defect.
- Chu kỳ phát hành/hotfix.
- Yêu cầu audit hoặc điều tra sự cố.
- Quy định nội bộ về dữ liệu và source code.
- Chi phí lưu artifact.
- Khả năng tái chạy build từ commit và dependency đã pin.

Một policy có thể quy định:
- Log build thường: thời hạn ngắn hơn.
- Report SAST liên quan finding bảo mật: giữ theo chu kỳ triage.
- Artifact phát hành: theo chính sách release/provenance.
- Partial report của run thất bại: giữ đủ lâu để điều tra và tái hiện.
- Artifact chứa dữ liệu nhạy cảm: quyền truy cập hạn chế và retention riêng.

Các con số như 7, 14 hoặc 30 ngày trong ví dụ CI chỉ là **giá trị minh họa**, không thay thế policy của tổ chức.

### Ghi đủ metadata để tái chạy

Ít nhất cần:
- Commit SHA và branch/PR.
- JDK và toolchain.
- Gradle Wrapper/Maven version.
- Analyzer/plugin version và ruleset hash.
- Dependency lockfile hoặc dependency identity.
- Module/source set/bytecode artifact.
- CI run ID, attempt và runner image.
- Exit code, task outcome, timeout/cancel state.
- Report path, size, parse status và artifact ID.

Không cần ghi toàn bộ environment variables; chỉ ghi thông tin không nhạy cảm có liên quan đến tái hiện.

## 22. Ma trận: failure nào nên có report nào?

| Tình huống | Bằng chứng nên lưu | Điều không nên kết luận |
| --- | --- | --- |
| Compile thất bại | Compiler log, build scan/diagnostic, source/module identity | Bytecode analyzer đã kiểm tra thành công |
| Test thất bại | JUnit XML, HTML, test log, stack trace | Toàn bộ test suite pass |
| Checkstyle vượt ngưỡng | Checkstyle XML/HTML, rule config, task log | Analyzer crash |
| PMD/SpotBugs tìm finding | Raw report, module/classpath, analyzer version | Mọi finding đều là bug đã xác minh |
| SAST timeout | Partial report, timeout log, scope đã hoàn tất | Phần chưa quét không có finding |
| Config analyzer lỗi | Config file identity, parser/engine log, version | Scan sạch |
| Upload artifact thất bại | Local path/size, upload log, retry status | Report đã được lưu bền vững |
| Job bị cancel | Artifact đã upload trước đó, log/runner state còn lại | Các task chưa hoàn tất đã pass |
| Không có file report | Log và trạng thái task/dependency | Zero findings |
| Report parse lỗi | Raw report, parser error, converter version | Report hợp lệ chỉ vì file tồn tại |

Ma trận giúp reviewer biết **report nào cần đòi hỏi**, và report nào không thể tồn tại vì task chưa đạt điều kiện chạy.

## 23. Tổng hợp kết quả nhiều module hoặc matrix jobs

Trong dự án Gradle/Maven multi-module, mỗi module có thể thất bại ở bước khác nhau. Không nên chỉ lưu một report tổng không có nguồn gốc.

Một summary nên cho biết:

```text
Module       Compile   Tests     Static analysis   Report storage
api          PASS      PASS      COMPLETED         STORED
service      PASS      FAILED    COMPLETED         STORED
worker       FAILED    NOT_RUN   NOT_RUN           LOG_ONLY
integration  PASS      PARTIAL   PARTIAL           STORED_PARTIAL

Overall:
  build: FAILED
  analysis_scope: PARTIAL
  artifacts: STORED
  policy_gate: FAIL
```

Khi tổng hợp:
- Giữ **module identity** trong report và artifact name.
- Không gộp `NOT_RUN` thành `PASS`.
- Nếu một module thiếu report, hiển thị rõ.
- Nếu hai analyzer báo cùng vị trí, chỉ deduplicate khi chứng minh cùng rule/claim.
- Giữ raw report để truy ngược kết luận của aggregator.
- Nếu matrix job bị hủy, ghi module/job đó là `CANCELLED`, không suy diễn.

## 24. Kiểm tra bước upload độc lập với quality gate

Một pipeline tốt có thể có ba kết quả riêng:

```text
Verification result: FAILED
Artifact upload: SUCCESS
Overall workflow: FAILED
```

Đây là kết quả **đúng**: đã lưu được bằng chứng, nhưng chất lượng vẫn không đạt.

Các trường hợp khác:

```text
Verification result: SUCCESS
Artifact upload: FAILED
Overall workflow: FAILED or REVIEW_REQUIRED
```

Nếu lưu artifact là yêu cầu audit bắt buộc, upload failure phải được xử lý như một lỗi pipeline. Nếu report chỉ là tiện ích không bắt buộc, policy có thể cho phép workflow tiếp tục nhưng phải ghi rõ artifact không tồn tại.

Không nên đặt `continue-on-error: true` cho cả upload và gate mà không có bước kiểm tra cuối. Nếu upload lỗi, job có thể xanh dù report bắt buộc đã mất.

### Một trạng thái tổng hợp rõ ràng

Có thể dùng:

- `PASS`: scan hoàn tất trên scope yêu cầu, policy đạt, artifact lưu theo yêu cầu.
- `FAIL`: scan hợp lệ phát hiện vi phạm vượt gate hoặc test/build thất bại.
- `INCOMPLETE`: thiếu module, timeout, compile failure ngăn analyzer phụ thuộc hoặc report không đủ.
- `INFRA_FAILURE`: runner/dependency/storage không cho phép hoàn tất.
- `REVIEW_REQUIRED`: có finding hoặc ngoại lệ cần quyết định con người.

Một dự án có thể chọn taxonomy khác, nhưng phải công bố ý nghĩa và không nhập nhằng `INCOMPLETE` với `PASS`.

## 25. Các anti-pattern cần tránh

| Anti-pattern | Hậu quả | Cách thay thế |
| --- | --- | --- |
| Chỉ upload artifact khi job success | Mất report đúng lúc cần debug | `always()`/`artifacts: when: always` và kiểm tra giới hạn cancellation |
| Dùng `|| true` để lệnh không fail | Mất exit code, CI xanh giả | Giữ outcome, upload rồi khôi phục gate |
| Coi không có report là zero findings | False negative trong báo cáo | Ghi `NOT_PRODUCED`/`INCOMPLETE` |
| Chạy bytecode scanner trên class cũ | Report không khớp commit | Xác minh artifact freshness và compile dependency |
| Chạy `clean` sau failure trước upload | Xóa test/report/log vừa tạo | Cleanup trước run hoặc sau upload |
| Chỉ lưu HTML, bỏ raw XML/SARIF | Khó tự động tổng hợp và kiểm tra lại | Lưu raw + presentation khi phù hợp |
| Chỉ lưu summary, bỏ log | Không biết analyzer crash hay policy fail | Giữ console/build log |
| Dùng `--fail-never` để tiếp tục Maven | Có thể che failure thật | `--fail-at-end` khi phù hợp và giữ final gate |
| Dùng `allow_failure` không có downstream gate | Pipeline tiếp tục như thể đạt | Tách collection và policy decision |
| Dùng một artifact name cho nhiều matrix jobs | Ghi đè hoặc xung đột artifact | Đặt tên theo module/OS/JDK/run |
| Upload toàn workspace | Rò secrets và file không cần thiết | Chỉ chọn report/log đã xác định |
| Không đặt retention | Artifact giữ quá lâu hoặc biến mất quá sớm | Chính sách lưu theo loại dữ liệu |
| Parse report dở dang như report đầy đủ | Số finding và status sai | Validate format, completeness, run identity |
| Gộp report của nhiều commit | Finding bị gắn nhầm source | Gắn commit SHA/run ID và workspace sạch |
| Xem task skip là pass | Bỏ sót module | Trạng thái `SKIPPED`/`NOT_RUN` và scan validity gate |

## 26. Quy trình xử lý sau khi nhận artifact thất bại

Khi reviewer tải report từ một job đỏ, làm theo thứ tự:

1. **Xác định run và commit.** Kiểm tra SHA, attempt, branch và module.
2. **Đọc trạng thái tổng thể.** Build/test, analyzer, report persistence và gate.
3. **Kiểm tra scope completeness.** Module/source set nào đã chạy? Có task skip/timeout không?
4. **Đọc log trước report.** Xác định lỗi ở compile, test, config, engine, serialize hay upload.
5. **Đọc report phù hợp.** XML/SARIF/JUnit có parse được và đúng commit không?
6. **Phân loại finding.** True positive, false positive, potential issue hoặc unknown theo bằng chứng.
7. **Tái hiện khi cần.** Chạy lại đúng JDK, dependency, ruleset và input liên quan.
8. **Quyết định xử lý.** Sửa code, sửa model, điều chỉnh pipeline hoặc ngoại lệ có chứng cứ.
9. **Kiểm tra report của lần chạy lại.** Không chỉ nhìn màu job; xác minh task đã chạy và output được lưu.
10. **Giữ liên kết bằng chứng.** Gắn report/log với PR hoặc ticket để người khác xem lại.

### Ví dụ: đọc một job thất bại

```text
Job: java-checks
Commit: 9f...c2
Overall: FAILED

Tasks:
  compileJava: SUCCESS
  test: FAILED (2 tests)
  checkstyleMain: SUCCESS (1 violation)
  spotbugsMain: SUCCESS (0 findings)

Artifacts:
  junit-xml: STORED
  checkstyle-xml: STORED
  spotbugs-report: STORED
  gradle-log: STORED

Gate:
  FAIL (test failures and style policy)
Analysis scope:
  COMPLETE for configured source sets
```

Trong ví dụ này, việc task `spotbugsMain` không có finding **không làm cả job pass**. Test và Checkstyle có kết quả không đạt; các report đã được lưu để triage.

## 27. Bài tập thực hành

### Bài 1 — Test thất bại nhưng report còn

Một Gradle `test` task chạy 50 test, có 2 test thất bại và XML đã được ghi. Trạng thái nào phù hợp cho build, test report và upload?

### Bài 2 — Compile thất bại

`compileJava` thất bại vì thiếu dependency. SpotBugs không chạy do không có class mới. Có thể ghi `SpotBugs: PASS, 0 findings` không? Cần lưu gì?

### Bài 3 — Gradle `--continue`

Một task Checkstyle độc lập thất bại do policy, còn task PMD và test không phụ thuộc vào nó. `--continue` giúp gì? Nó có biến build thành success không?

### Bài 4 — Maven `--fail-at-end`

Một module test thất bại trong reactor multi-module. `--fail-at-end` có bảo đảm mọi phase sau trong chính module đó chạy không? Khác biệt nào cần nhớ?

### Bài 5 — GitHub Actions

Tại sao upload step có điều kiện `always()` và verification step có `continue-on-error: true`? Vì sao vẫn cần bước cuối khôi phục failure?

### Bài 6 — Pipe và exit code

Lệnh `./gradlew check | tee gradle.log` có thể che lỗi trong một số shell. Dùng gì để bảo toàn exit code?

### Bài 7 — Không tìm thấy report

Upload action ghi “No files were found”, nhưng job verify đã thất bại. Có thể kết luận analyzer không tìm thấy finding không? Nêu ít nhất ba khả năng.

### Bài 8 — Analyzer timeout

SAST đã quét 6/8 module rồi timeout. Có nên dùng số finding của 6 module làm kết quả clean toàn dự án không? Cách báo cáo?

### Bài 9 — Artifact upload thất bại

File XML đã được tạo trên runner nhưng action upload lỗi. Trạng thái report nên ghi thế nào? Job có thể vẫn cần fail không?

### Bài 10 — Maven test reports

Surefire report không tồn tại sau một lỗi compile test. Điều này nói gì về test execution?

### Bài 11 — `clean` sai thời điểm

Pipeline chạy `./gradlew clean` sau khi Checkstyle đã tạo report nhưng trước bước upload. Hậu quả có thể là gì? Nên chuyển `clean` tới đâu?

### Bài 12 — Report cũ

Một matrix job upload `build/reports/**` nhưng workspace tái sử dụng từ lần trước và một module hiện tại không chạy. Làm sao tránh report cũ bị gắn vào commit mới?

### Bài 13 — Hai nguyên nhân khác nhau

Checkstyle tạo XML rồi task fail vì vượt threshold; lần chạy khác Checkstyle crash trước khi parse source. Phân loại hai kết quả và hướng xử lý.

### Bài 14 — Security và artifact

Một SARIF report chứa code snippet và đường dẫn nội bộ. Cần cân nhắc những gì trước khi upload cho mọi người có quyền đọc PR?

### Bài 15 — Gate và lưu báo cáo

Verification thất bại, upload thành công. Overall workflow nên là `PASS` hay `FAIL`? Vì sao?

### Bài 16 — Kiểm tra scan validity

Job xanh, nhưng `spotbugsMain` bị `SKIPPED` vì task dependency không được cấu hình. Có thể nói module đã qua bytecode analysis không?

### Gợi ý đáp án

1. Build/test: `FAILED`; test report: `STORED`/có kết quả failure; upload: `SUCCESS`. Lưu XML, HTML nếu có và log. Không đổi job thành pass chỉ vì report lưu được.
2. Không. SpotBugs phải là `NOT_RUN`/`SKIPPED`, scope `INCOMPLETE`. Lưu compiler log, dependency error, module/commit và report của những task độc lập đã chạy.
3. Gradle cố tiếp tục các task độc lập để tạo thêm report; build vẫn trả failure nếu có task thất bại. Task phụ thuộc vào task lỗi vẫn không thể chạy hợp lệ.
4. `--fail-at-end` cố tiếp tục các project/module trong reactor không bị ảnh hưởng trực tiếp; không bảo đảm chạy các phase sau trong chính module đã fail ở một phase trước.
5. `continue-on-error` cho phép bước sau được thực thi và vẫn giữ `steps.checks.outcome`; `always()` cho phép upload chạy sau failure. Bước cuối trả lại failure để upload thành công không che việc kiểm tra thất bại.
6. Bật `set -o pipefail` trong Bash để pipeline trả failure của lệnh ở giữa, hoặc dùng cơ chế lưu/khôi phục exit code tường minh.
7. Analyzer chưa chạy; task bị skip; compile thất bại; output path sai; engine crash trước serialize; glob không khớp; report ở path khác. Không có report không đồng nghĩa zero findings.
8. Không. Ghi `PARTIAL`, liệt kê 6 module đã quét và 2 module chưa hoàn tất, lưu partial report/log, chạy lại hoặc yêu cầu review theo policy.
9. `produced=true`, `persisted=false`/`UPLOAD_FAILED`. Nếu artifact là bằng chứng bắt buộc, job nên fail hoặc ít nhất `INCOMPLETE/REVIEW_REQUIRED` theo policy.
10. Test runner chưa có kết quả; compile test thất bại trước test phase. Không thể kết luận test pass hoặc có zero failures.
11. `clean` xóa output trong build directory, có thể xóa report vừa tạo. Đặt cleanup ở đầu run trước khi tạo report, không cleanup trước upload.
12. Dùng workspace sạch hoặc thư mục output riêng theo run/module/commit; xác minh timestamp và metadata; không upload artifact cũ.
13. Lần đầu: `COMPLETED_WITH_FINDINGS`/`FAILED_BY_POLICY`, report đã có để triage. Lần sau: `FAILED_TO_EXECUTE`, scan chưa hoàn tất, lưu log/config error và sửa engine/config.
14. Quyền truy cập, retention, redaction secrets/PII, source snippets, đường dẫn nội bộ, artifact visibility và policy bảo mật của repository.
15. `FAIL`. Upload thành công chỉ chứng minh lưu bằng chứng; test/analyzer đã không đạt policy nên overall gate vẫn thất bại.
16. Không. Task bị skip nghĩa chưa phân tích bytecode. Job xanh có thể là lỗi cấu hình quality gate; phải sửa task graph và đánh dấu scope incomplete cho lần chạy đó.

## 28. Checklist trước khi coi một lần chạy thất bại là đã được lưu đầy đủ

- [ ] Exit code gốc của build/test/analyzer được giữ lại.
- [ ] Task nào đã chạy, thất bại, skip, timeout hoặc cancel được ghi rõ.
- [ ] Report path của từng công cụ đã được xác minh trên runner.
- [ ] Test XML/HTML được lưu khi test đã chạy, kể cả có failure.
- [ ] Static-analysis report được lưu khi engine đã tạo, kể cả gate fail.
- [ ] Compiler/analyzer/build logs được giữ cùng run identity.
- [ ] Partial scan không bị ghi thành completed hoặc zero findings.
- [ ] Bytecode report gắn đúng class files của commit hiện tại.
- [ ] Upload step được cấu hình chạy sau failure theo CI platform.
- [ ] Upload failure được báo riêng, không bị nuốt.
- [ ] Artifact name phân biệt run, attempt, module và matrix.
- [ ] Không có `clean`/cleanup xóa report trước upload.
- [ ] Report được parse/validate và gắn đúng commit/version.
- [ ] Secrets và dữ liệu nhạy cảm được bảo vệ.
- [ ] Retention và quyền truy cập theo policy.
- [ ] Quality gate cuối vẫn phản ánh failure thật.

**Ghi nhớ:** Khi tác vụ kiểm tra thất bại, pipeline phải cố **lưu bằng chứng đã có** mà vẫn giữ **kết quả thất bại**. Một test fail nhưng JUnit XML đã lưu, một analyzer tìm finding rồi fail policy, và một engine crash trước khi tạo report là ba tình huống khác nhau. Hãy tách trạng thái **execution, analysis, report persistence và policy gate**; thu thập report/log bằng bước chạy sau failure; giữ exit code; ghi rõ `PARTIAL`, `NOT_RUN` hoặc `UPLOAD_FAILED`; và không bao giờ biến “không có report” thành “không có lỗi”. Giá trị của báo cáo nằm ở khả năng giúp nhóm **tái hiện, xác minh và sửa đúng nguyên nhân**, kể cả khi lần chạy ban đầu đã kết thúc màu đỏ.
