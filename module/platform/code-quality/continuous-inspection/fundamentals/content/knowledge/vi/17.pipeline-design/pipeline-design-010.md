# Lưu báo cáo chẩn đoán khi bước kiểm tra thất bại

Khi một bước trong CI thất bại, điều nhóm cần nhất là bằng chứng để biết chuyện gì đã xảy ra: compiler báo lỗi nào, test nào fail, analyzer có đọc đủ source không, quality gate không đạt điều kiện gì hay runner gặp sự cố. Nếu pipeline dừng ngay tại bước lỗi và không lưu log hoặc report, developer chỉ thấy một dấu X màu đỏ mà không có dữ liệu để điều tra. Họ phải chạy lại job, tái hiện lỗi hoặc hỏi người vận hành, làm tăng thời gian khắc phục và chi phí CI.

Thiết kế pipeline cần coi việc thu thập và lưu báo cáo chẩn đoán là một phần của luồng xử lý lỗi. Khi build, test hoặc static analysis thất bại, các bước hậu xử lý phù hợp vẫn phải có cơ hội thu thập log, test results, coverage, scanner reports và metadata của lần chạy. Việc lưu report cần gắn với đúng commit và run, giữ nguyên kết quả thất bại ban đầu, đồng thời bảo vệ dữ liệu nhạy cảm trong log và artifact.

Bài học này thuộc phạm vi **CODE_QUALITY_CONTINUOUS_INSPECTION_FUNDAMENTALS**. Nội dung tập trung vào cách thiết kế bước diagnostic collection, upload artifact sau failure, xác minh report, xử lý timeout/cancel, quản lý retention và sử dụng bằng chứng để điều tra mà không biến một lần kiểm tra thất bại thành kết quả pass giả.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích vì sao pipeline cần lưu báo cáo chẩn đoán kể cả khi một bước kiểm tra thất bại.
- Phân biệt kết quả kiểm tra với kết quả thu thập và upload diagnostics.
- Xác định log, test report, coverage report, static analysis report và metadata cần lưu.
- Thiết kế bước hậu xử lý vẫn chạy sau khi build/test/analyzer fail.
- Bảo toàn exit code và nguyên nhân lỗi ban đầu khi thu thập diagnostics.
- Gắn artifact với đúng repository, commit SHA, workflow run, job và attempt.
- Xử lý report thiếu, report rỗng, upload lỗi, retry, timeout và cancellation.
- Bảo vệ secret, source snippets và vulnerability details trong log/artifact.
- Thiết lập retention, quyền truy cập và quy trình điều tra có thể truy vết.
- Kiểm tra pipeline bằng các tình huống lỗi có chủ đích.

## 2. Vì sao phải lưu diagnostics khi kiểm tra thất bại?

Một bước kiểm tra thất bại thường tạo ra dữ liệu có giá trị nhất cho việc điều tra. Ví dụ:

- Compiler tạo diagnostics chỉ ra file, dòng và loại lỗi.
- Unit test tạo XML/HTML report chứa test case fail, assertion và stack trace.
- Coverage tool tạo report một phần trước khi task kết thúc với lỗi.
- Static analyzer ghi log cho biết module nào đã được phân tích và module nào bị bỏ qua.
- Quality gate trả về các điều kiện không đạt cùng actual value và threshold.
- Runner ghi nhận timeout, out-of-memory, mất kết nối hoặc lỗi tải dependency.

Nếu pipeline chỉ lưu artifact khi job thành công, các dữ liệu này có thể biến mất đúng lúc nhóm cần chúng nhất.

### Diagnostics giúp trả lời những câu hỏi nào?

| Câu hỏi điều tra | Bằng chứng cần xem |
|---|---|
| Build thất bại do source hay môi trường? | Compiler log, dependency resolution, JDK/build tool versions và exit code. |
| Test nào thất bại và vì sao? | JUnit/TestNG report, stack trace, test logs và test execution metadata. |
| Coverage không được tạo? | Test result, JaCoCo execution data, coverage task log và class/source mapping. |
| Static analysis có hoàn tất không? | Scanner log, analysis ID, file/module count, report và missing-class/parser warnings. |
| Quality gate fail vì điều kiện nào? | Gate response, policy revision, actual values, thresholds và findings liên quan. |
| Runner bị lỗi hay job bị hủy? | Runner/system log, timestamps, timeout/cancel reason và job attempt. |
| Kết quả có thuộc đúng commit? | Commit SHA, branch/PR, workflow run ID, job ID và artifact metadata. |

Diagnostics không chỉ giúp sửa lỗi. Chúng còn giúp phân biệt regression trong source với lỗi hạ tầng, lỗi cấu hình hoặc lỗi của chính công cụ phân tích.

## 3. Phân biệt kết quả kiểm tra và kết quả lưu diagnostics

Pipeline cần theo dõi ít nhất hai kết quả độc lập:

1. **Inspection result:** build, test, analyzer hoặc quality gate có đạt yêu cầu hay không.
2. **Diagnostic collection result:** log/report đã được tạo, xác minh và lưu thành công hay chưa.

Ví dụ, unit tests có thể fail nhưng JUnit report và log vẫn upload thành công. Khi đó inspection result là `FAIL`, diagnostic collection là `SUCCESS`. Ngược lại, test có thể fail và artifact upload cũng lỗi; inspection vẫn là `FAIL`, diagnostic collection là `ERROR`.

| Inspection | Diagnostic collection | Diễn giải |
|---|---|---|
| PASS | SUCCESS | Kiểm tra đạt và bằng chứng đã được lưu. |
| FAIL | SUCCESS | Kiểm tra không đạt; diagnostics sẵn sàng để điều tra. |
| ERROR | SUCCESS | Công cụ không hoàn tất; log lỗi vẫn được lưu để điều tra. |
| FAIL | ERROR | Kiểm tra không đạt và bước lưu diagnostics cũng gặp lỗi. |
| CANCELLED | PARTIAL/UNKNOWN | Job bị hủy; chỉ những dữ liệu đã được ghi hoặc upload trước đó có thể còn. |
| UNKNOWN | MISSING | Không đủ dữ liệu để kết luận; cần điều tra pipeline/runner. |

Không được biến `FAIL` thành `PASS` chỉ vì upload report thành công. Tương tự, upload thất bại không được làm mất thông tin về lỗi kiểm tra ban đầu. Summary cuối cùng cần thể hiện cả hai trạng thái.

## 4. Những loại báo cáo chẩn đoán nên lưu

Không phải pipeline nào cũng cần mọi loại report. Hãy chọn theo các bước thực tế và khả năng tạo dữ liệu của công cụ.

| Loại dữ liệu | Nội dung | Khi nào có ích |
|---|---|---|
| **Job/step logs** | stdout, stderr, command output, error messages và timestamps. | Điều tra lỗi build, test, scanner, dependency hoặc runner. |
| **Build/compiler diagnostics** | Compiler errors/warnings, build scan hoặc dependency resolution logs. | Xác định source error, toolchain mismatch hoặc dependency failure. |
| **Test reports** | JUnit/TestNG XML, HTML report, failed test names, assertion và stack trace. | Điều tra regression, flaky test và lỗi test environment. |
| **Coverage reports** | JaCoCo XML/HTML, execution data và source mapping. | Xác định coverage task có chạy, report có đầy đủ và phần mã chưa được cover. |
| **Static analysis reports** | SARIF, JSON, XML hoặc report riêng của analyzer. | Xem finding, rule ID, severity, source location và trạng thái scan. |
| **Quality gate response** | Điều kiện fail, actual value, threshold và policy revision. | Giải thích vì sao PR không đạt gate. |
| **Dependency/security reports** | Dependency tree, vulnerability scan, SBOM hoặc policy violations. | Điều tra package, version và rủi ro supply chain. |
| **Environment metadata** | Commit SHA, run ID, JDK, build tool, analyzer version, runner image. | Tái lập và phân biệt source issue với environment drift. |
| **Crash/diagnostic dumps** | Heap dump, thread dump hoặc core dump nếu công cụ tạo. | Điều tra crash, deadlock hoặc out-of-memory; thường rất nhạy cảm. |

### Chọn định dạng phù hợp

- XML như JUnit XML thường phù hợp để CI đọc test results.
- HTML thuận tiện cho con người xem chi tiết.
- SARIF có thể dùng để trao đổi static analysis findings giữa công cụ và nền tảng hỗ trợ.
- JSON phù hợp cho metadata hoặc API integration.
- Log text hữu ích cho output tuần tự và stack trace.
- Binary dump chỉ thu thập khi có nhu cầu điều tra cụ thể và có quyền lưu trữ phù hợp.

Giữ report gốc khi cần audit hoặc import vào hệ thống khác. Summary có thể được tạo thêm để đọc nhanh, nhưng không nên thay thế bằng chứng gốc nếu summary làm mất context cần thiết.

## 5. Thiết kế đường đi của diagnostics trong pipeline

Một pipeline nên tạo thư mục diagnostics rõ ràng, ghi log vào vị trí đã biết và có bước upload hậu xử lý.

Luồng tham chiếu:

```mermaid
flowchart TD
    A[Checkout exact commit] --> B[Prepare diagnostics directory]
    B --> C[Build / compile]
    C --> D[Tests]
    D --> E[Static analysis / quality gate]
    C --> F[Write build diagnostics]
    D --> G[Write test and coverage reports]
    E --> H[Write scanner and gate reports]
    F --> I[Collect diagnostics]
    G --> I
    H --> I
    I --> J[Sanitize and validate files]
    J --> K[Upload artifacts even after failure]
    K --> L[Publish final status and artifact links]
```

Trong thực tế, bước `Collect diagnostics` cần được cấu hình để chạy sau failure của các bước trước. Nó không được phụ thuộc vào điều kiện “job thành công” nếu mục tiêu là thu thập bằng chứng sau lỗi.

### Tách bước kiểm tra và bước hậu xử lý

Nên chia pipeline thành:

- **Execution steps:** build, tests, scanner, gate. Các bước này giữ nguyên success/failure semantics.
- **Post-processing steps:** gom file, tạo manifest, làm sạch dữ liệu, upload artifacts và publish link.
- **Finalization:** tổng hợp trạng thái kiểm tra và trạng thái diagnostics.

Không đặt toàn bộ việc upload report trong cùng script có thể dừng ngay khi một command fail mà không có trap/finally phù hợp. CI provider thường có cơ chế `always`, `after_script`, `post` hoặc `finalizer`; dùng đúng semantics của nền tảng.

## 6. Chuẩn bị thư mục và đường dẫn report

Trước khi chạy kiểm tra, tạo thư mục output ổn định để các bước biết nơi ghi diagnostics.

Ví dụ cấu trúc:

```text
artifacts/
  diagnostics/
    manifest.txt
    logs/
      build.log
      tests.log
      analyzer.log
    test-results/
      junit.xml
    coverage/
      jacoco.xml
      html/
    static-analysis/
      findings.sarif
      report.json
    quality-gate/
      gate-result.json
```

Đây là cấu trúc minh họa. Tên và đường dẫn thật cần khớp cấu hình Maven/Gradle, test framework, analyzer và CI provider.

### Nguyên tắc tổ chức

- Dùng một thư mục gốc dành riêng cho diagnostics của lần chạy.
- Không trộn report mới với file cũ từ workspace tái sử dụng.
- Tạo thư mục trước khi chạy để log có thể được ghi ngay cả khi bước fail sớm.
- Dùng đường dẫn cụ thể khi upload, tránh upload toàn bộ workspace.
- Tách report công khai/summary khỏi raw report nhạy cảm.
- Ghi manifest để phân biệt file nào đã được tạo và file nào dự kiến nhưng thiếu.

Nếu runner tái sử dụng workspace, hãy xóa hoặc tạo namespace mới cho diagnostics trước mỗi run. Nếu không, artifact của lần chạy trước có thể bị upload nhầm như kết quả của commit hiện tại.

## 7. Giữ nguyên exit code và nguyên nhân thất bại

Một lỗi thường gặp là dùng lệnh upload hoặc `continue-on-error` theo cách vô tình làm job thành công dù bước kiểm tra đã fail.

### Không che lỗi chính

Ví dụ, script chạy test, ghi log rồi upload. Nếu script không lưu exit code của test và cuối cùng trả về exit code của lệnh upload, pipeline có thể báo success khi test fail.

Với shell script, cần bảo toàn mã thoát của command kiểm tra. Ví dụ Bash:

```bash
mkdir -p artifacts/diagnostics/logs

set -o pipefail
./gradlew test --stacktrace 2>&1 \
  | tee artifacts/diagnostics/logs/tests.log
test_exit_code=${PIPESTATUS[0]}

printf 'test_exit_code=%s\n' "$test_exit_code" \
  >> artifacts/diagnostics/manifest.txt

exit "$test_exit_code"
```

Ví dụ này ghi log và trả lại exit code của pipeline test. `PIPESTATUS` là tính năng của Bash; nếu dùng PowerShell, `cmd.exe` hoặc shell khác, cần dùng cơ chế tương ứng. Trong CI, cách đơn giản hơn thường là để step test thất bại tự nhiên rồi khai báo step upload chạy sau failure.

### Không dùng `continue-on-error` để làm xanh bước kiểm tra

Một số nền tảng cho phép một step lỗi nhưng job tiếp tục. Điều đó có thể hữu ích để thu thập diagnostics, nhưng cần phân biệt “tiếp tục để upload” với “bỏ qua kết quả lỗi”. Nếu dùng tùy chọn này, phải lưu exit status và tạo final gate/status phản ánh đúng lỗi ban đầu.

## 8. Cấu hình bước upload chạy sau failure

CI provider có cú pháp khác nhau. Nguyên tắc chung là bước upload phải được chạy ngay cả khi bước build/test/analyzer trước đó thất bại.

### Ví dụ GitHub Actions

```yaml
steps:
  - name: Run tests
    run: ./gradlew test --stacktrace

  - name: Upload diagnostics
    if: ${{ always() }}
    uses: actions/upload-artifact@v4
    with:
      name: diagnostics-${{ github.run_id }}-${{ github.run_attempt }}
      path: |
        artifacts/diagnostics/**
        build/test-results/test/**
        build/reports/tests/test/**
      if-no-files-found: warn
      retention-days: 14
```

Ví dụ minh họa cú pháp GitHub Actions. `always()` cho phép bước hậu xử lý được đánh giá sau khi step trước thất bại; tuy nhiên, việc runner bị mất, job bị hard-cancel hoặc workflow bị dừng ở cấp nền tảng vẫn có thể ngăn upload. Cần đọc semantics cancellation của provider và kiểm thử trường hợp thực tế. `if-no-files-found: warn` tránh làm mất thông tin lỗi chính chỉ vì một loại report không được tạo; nếu một report bắt buộc bị thiếu, cần phát trạng thái diagnostics incomplete riêng.

### Ví dụ GitLab CI

```yaml
test:
  script:
    - mkdir -p artifacts/diagnostics
    - ./gradlew test --stacktrace
  artifacts:
    when: always
    expire_in: 14 days
    paths:
      - artifacts/diagnostics/
      - build/test-results/test/
      - build/reports/tests/test/
    reports:
      junit: build/test-results/test/*.xml
```

Đây là ví dụ cho GitLab CI; `when: always` và artifact/report behavior cần được kiểm tra theo phiên bản GitLab Runner và cấu hình project. Đường dẫn phải khớp output thực tế. Nếu job bị runner mất đột ngột trước khi artifact được thu thập, không thể giả định file vẫn được upload.

### Provider-neutral pattern

Với bất kỳ CI nào, hãy xác định:

- Điều kiện để bước upload chạy sau `failure`.
- Cách xử lý khi job `cancelled` hoặc `timed out`.
- Cách upload khi một số report không tồn tại.
- Giới hạn dung lượng và số lượng file.
- Cách đặt tên artifact duy nhất theo run/attempt.
- Trạng thái cuối cùng khi upload diagnostics thất bại.

## 9. Thu thập log của từng bước

Log cần đủ thông tin để xác định command, môi trường, thời điểm và lỗi, nhưng không nên chứa secret hoặc payload nhạy cảm.

### Những log nên giữ

- Build/compile output và dependency resolution errors.
- Test runner output và stack traces.
- Scanner startup, scope, rule execution summary và upload response.
- Quality gate evaluation và điều kiện không đạt.
- Runner resource warnings, timeout và process termination.
- Thông tin phiên bản toolchain và build configuration cần thiết.

### Ghi log có cấu trúc

Mỗi log nên có hoặc liên kết được với:

- Timestamp và timezone.
- Workflow/run ID, job ID và attempt.
- Commit SHA, branch và PR ID nếu có.
- Tên step/tool và version.
- Exit code hoặc trạng thái.
- Correlation ID hoặc analysis ID.

Không nên chỉ lưu một file log tổng hợp nếu nó khiến việc tìm step lỗi khó khăn. Có thể giữ stdout/stderr riêng hoặc log tổng hợp kèm tên step và timestamps.

### Không dump toàn bộ environment

Environment variables có thể chứa scanner token, cloud credentials hoặc password. Ghi một danh sách biến đã chọn và đã làm sạch thay vì chạy `env`, `printenv` hoặc lệnh tương đương trong job có secret. Nếu cần debug cấu hình, ghi tên biến và trạng thái “đã được cấp” mà không in giá trị.

## 10. Lưu test report khi test fail

Test report thường là bằng chứng quan trọng nhất khi unit/integration tests không đạt.

Nên lưu:

- JUnit/TestNG XML để CI parse kết quả.
- HTML report để developer xem chi tiết.
- Failed test names và stack traces.
- Test logs hoặc output đã làm sạch.
- Metadata về test suite, shard, retry/attempt và runtime.
- Container/service logs nếu integration test dùng database, queue hoặc service sandbox.

### Report có thể được tạo một phần

Nếu test process bị kill hoặc runner hết thời gian, một số XML report có thể chưa được flush. Khi đó:

- Giữ log runner và test process.
- Đánh dấu report thiếu hoặc incomplete.
- Không coi report rỗng là “không có test fail”.
- Nếu cần, chạy lại test có kiểm soát sau khi lưu dữ liệu của attempt đầu.
- Phân biệt assertion failure với infrastructure error.

### Test retry cần giữ lịch sử

Nếu một test fail ở lần đầu nhưng pass ở lần retry, lưu cả hai kết quả hoặc summary của từng attempt. Không chỉ upload report cuối cùng vì sẽ che dấu flaky behavior. Gate policy cần định nghĩa liệu flaky retry có làm check fail, warning hay yêu cầu xử lý riêng.

## 11. Lưu coverage report khi bước kiểm tra thất bại

Coverage thường được tạo sau khi test chạy và thu thập execution data. Nếu test fail giữa chừng, coverage report có thể vẫn hữu ích nhưng chưa đại diện cho toàn bộ suite.

Hãy ghi rõ:

- Test nào đã chạy và test nào chưa chạy.
- Execution data có được flush đầy đủ không.
- Report là complete hay partial.
- Class files và source mapping thuộc commit/build nào.
- Coverage metric là line, branch hay loại khác.
- Report được tạo trước hay sau test failure.

Không dùng coverage partial làm kết quả gate pass. Có thể upload để điều tra, nhưng phải gắn nhãn `partial` hoặc `incomplete` và không so sánh trực tiếp với report đầy đủ.

Với JaCoCo, cần giữ execution data và XML/HTML report nếu đã được tạo. Khi report task không chạy do test task fail, hãy cấu hình task graph/finalizer phù hợp với build tool, nhưng không làm sai semantics của test result.

## 12. Lưu static analysis và quality gate reports

Analyzer có thể fail vì finding vượt threshold hoặc vì chính quá trình phân tích lỗi. Hai trường hợp này cần diagnostics khác nhau.

### Finding khiến policy fail

Lưu:

- Raw report như SARIF/JSON/XML.
- Rule ID, severity, file/dòng và finding identity.
- Quality profile/ruleset revision.
- Gate response, actual value và threshold.
- Commit SHA, branch/PR, analysis ID.
- Link đến dashboard hoặc report chi tiết có quyền truy cập.

### Analyzer gặp lỗi kỹ thuật

Lưu thêm:

- Scanner log và error stack trace.
- Tool/plugin/server versions.
- Source/class count đã phân tích.
- Missing classes, parser warnings và skipped modules.
- Upload/communication error và request ID.
- Thông tin runner, JDK và memory/timeout khi cần.

Nếu analyzer không hoàn tất hoặc report thiếu, không được kết luận “0 findings”. Gate cần ở trạng thái error/unknown hoặc fail theo policy, đồng thời lưu phần diagnostics đã có.

## 13. Tạo manifest để gắn report với đúng lần chạy

Artifact cần có metadata để người nhận biết nó đến từ đâu. Tên file như `test-report.xml` không đủ nếu nhiều run cùng upload vào một nơi.

Manifest nên ghi:

- Repository/project identity.
- Commit SHA và branch/PR.
- Workflow run ID, job ID và attempt.
- Pipeline start/end time.
- Toolchain: JDK, build tool, analyzer và plugin versions.
- Step name và exit code.
- Report files dự kiến, file đã tạo và trạng thái completeness.
- Analysis ID, test suite/shard hoặc correlation ID.
- Artifact name/ID và retention policy.

### Ví dụ manifest

```yaml
run:
  repository: orders-service
  commit_sha: 7a91c2d
  branch: feature/new-pricing
  workflow_run_id: "4821"
  job_id: "test-and-analysis"
  attempt: 2
  started_at: "2026-12-13T10:15:00Z"
steps:
  - name: unit-tests
    status: failure
    exit_code: 1
    reports:
      - path: build/test-results/test/TEST-PricingTest.xml
        state: present
      - path: build/reports/tests/test/index.html
        state: present
  - name: coverage
    status: incomplete
    reports:
      - path: build/reports/jacoco/test/jacoco.xml
        state: missing
diagnostics:
  collection_status: success
  artifact_name: diagnostics-4821-attempt-2
```

Manifest trên chỉ minh họa cấu trúc. Giá trị thật nên được tạo tự động từ CI context và file system; không nhập tay. Không đưa secret, token hoặc toàn bộ environment vào manifest.

## 14. Xác minh report trước khi upload

Không phải cứ có file là report hợp lệ. Có thể file rỗng, bị cắt giữa chừng, thuộc commit khác hoặc là output cũ.

Trước khi upload, kiểm tra:

- File tồn tại và có kích thước hợp lý.
- XML/JSON/SARIF có parse được khi cần.
- Report chứa metadata hoặc có manifest liên kết với đúng SHA/run.
- Timestamp nằm trong khoảng của lần chạy hiện tại.
- Không có file cũ từ workspace trước.
- Report partial/incomplete được đánh dấu đúng.
- Secret và dữ liệu nhạy cảm đã được làm sạch hoặc đặt trong artifact có quyền hẹp.

### Phân loại trạng thái report

| Trạng thái | Ý nghĩa | Hành động |
|---|---|---|
| **Present/complete** | Report được tạo đầy đủ và xác minh hợp lệ. | Upload và liên kết với run. |
| **Present/partial** | Có dữ liệu nhưng quá trình bị ngắt hoặc chưa đủ phạm vi. | Upload với nhãn partial; không dùng làm gate evidence hoàn chỉnh. |
| **Missing/expected** | Report lẽ ra phải có nhưng không được tạo. | Ghi diagnostics incomplete và điều tra task/runner. |
| **Not applicable** | Bước chưa chạy hoặc report không áp dụng theo thiết kế. | Ghi lý do skip rõ ràng. |
| **Invalid/stale** | File lỗi định dạng, cũ hoặc không khớp revision. | Không dùng làm bằng chứng; lưu thông tin lỗi nếu an toàn. |

Nếu không có report do build fail trước khi analyzer chạy, đó có thể là `not applicable` cho analyzer report, nhưng build log vẫn cần được giữ. Tránh gộp mọi trường hợp thiếu file thành cùng một trạng thái.

## 15. Xử lý lỗi upload diagnostics

Upload artifact cũng là một bước có thể thất bại vì network, permission, quota, file size hoặc dịch vụ storage.

### Không che lỗi gốc

Giả sử unit test fail và upload cũng fail. Summary cần ghi:

- Inspection: `FAIL` — test assertion không đạt.
- Diagnostics: `ERROR` — artifact storage trả lỗi permission.
- Primary failure: test report/log có thể còn trong CI job log.
- Follow-up: điều tra quyền upload và giữ job log theo retention của provider.

Không ghi đè lỗi test bằng lỗi upload, cũng không báo pipeline pass chỉ vì step upload được đánh dấu `continue-on-error`.

### Retry upload

- Retry lỗi network tạm thời với số lần giới hạn và backoff.
- Không retry vô hạn hoặc tạo nhiều artifact trùng không kiểm soát.
- Dùng artifact name có run ID và attempt để tránh ghi đè.
- Nếu upload lại, ghi nhận attempt và artifact ID mới.
- Nếu hết retry, báo diagnostics collection error và giữ link/log còn khả dụng.

### Kích thước và giới hạn lưu trữ

Log debug, heap dump và core dump có thể rất lớn. Chọn file cần thiết, nén khi phù hợp và đặt giới hạn. Nếu vượt quota, ưu tiên manifest, log lỗi, test report và scanner summary; ghi rõ file nào không upload được. Không tự động bỏ report bắt buộc mà không công bố.

## 16. Timeout, cancellation và runner crash

Bước hậu xử lý chỉ có thể chạy nếu runner còn hoạt động và CI provider vẫn cho phép job tiếp tục. Không có cấu hình `always` nào bảo đảm upload được khi máy runner bị tắt đột ngột hoặc job bị kill cứng.

### Các tình huống cần phân biệt

- **Step failure:** command trả exit code khác 0 nhưng job vẫn có thể chạy step tiếp theo.
- **Job timeout:** provider có thể dừng process và có thể không cho bước hậu xử lý đủ thời gian.
- **Manual cancellation:** hành vi post-step tùy provider và cách cancel.
- **Runner loss/crash:** process và workspace có thể biến mất trước khi upload.
- **Workflow cancellation:** các job downstream có thể bị bỏ qua.

### Biện pháp tăng khả năng giữ bằng chứng

- Ghi log quan trọng ra stdout/stderr để provider lưu theo job log.
- Ghi diagnostics ra file trong lúc thực thi, không chờ đến cuối mới tạo.
- Upload checkpoint hoặc report theo stage nếu kích thước và chi phí cho phép.
- Dùng runner ephemeral nhưng có cơ chế log forwarding được phê duyệt nếu cần.
- Đặt timeout đủ cho bước hậu xử lý, có xét thời gian upload artifact.
- Dùng external log/observability service khi yêu cầu vận hành cần giữ log kể cả khi runner mất.
- Ghi nhận rõ trường hợp không thể thu thập vì runner crash.

Không nên giữ runner lâu dài hoặc mở quyền rộng chỉ để tăng khả năng thu thập log. Giải pháp cần cân bằng độ tin cậy với bảo mật và chi phí.

## 17. Bảo mật log và report chẩn đoán

Diagnostics có thể chứa secret hoặc chi tiết về điểm yếu của ứng dụng. Việc upload thành công không có nghĩa artifact được phép chia sẻ rộng.

### Những dữ liệu cần tránh

- API token, password, private key, authorization header.
- Environment variables chứa credential.
- Request/response body có dữ liệu cá nhân hoặc dữ liệu khách hàng.
- Source snippets hoặc vulnerability details không cần thiết cho audience.
- Heap/core dumps chứa dữ liệu bộ nhớ nhạy cảm.
- URL nội bộ, hostname hoặc thông tin hạ tầng không cần công bố.

### Kiểm soát cần có

- Redact/mask trước khi lưu hoặc upload; masking của CI provider chỉ là lớp bổ sung.
- Dùng quyền truy cập theo repository/team và phân biệt summary với raw report.
- Không publish diagnostics nhạy cảm từ PR fork vào nơi công khai.
- Đặt retention phù hợp và xóa artifact hết mục đích.
- Không upload toàn bộ workspace hoặc thư mục home của runner.
- Ghi audit cho truy cập/tải xuống report nhạy cảm khi hệ thống hỗ trợ.
- Khi nghi ngờ secret lộ, thu hồi/rotate credential; xóa log không làm credential cũ an toàn trở lại.

### Tách summary và raw diagnostics

PR có thể hiển thị trạng thái, số lượng finding và link đến report. Raw scanner report, stack trace hoặc dump nên được lưu trong nơi có xác thực và quyền hẹp hơn. Đừng đưa toàn bộ log lỗi vào comment công khai chỉ để tiện xem.

## 18. Retention và đặt tên artifact

Retention cần phù hợp với mục đích điều tra, audit, chi phí và phân loại dữ liệu.

| Dữ liệu | Cân nhắc retention |
|---|---|
| PR test reports | Giữ đủ lâu cho review và điều tra regression. |
| Build/compiler logs | Theo retention CI và nhu cầu hỗ trợ build. |
| Raw vulnerability reports | Theo chính sách security; giới hạn audience. |
| Coverage/static analysis trend data | Lưu theo chu kỳ phân tích để so sánh lịch sử. |
| Heap/core dumps | Thời hạn ngắn, quyền rất hạn chế và chỉ khi có mục đích rõ. |
| Release diagnostics | Theo yêu cầu audit và release support. |

Không có một số ngày phù hợp cho mọi tổ chức. Hãy xác định owner và policy cho từng loại artifact.

### Tên artifact có thể truy vết

Ví dụ:

```text
diagnostics-orders-service-pr-248-commit-7a91c2d-run-4821-attempt-2
```

Tên nên có project/repository, PR hoặc branch context, commit prefix, run ID và attempt. Tránh đưa dữ liệu nhạy cảm vào tên artifact. Artifact storage cũng cần giữ metadata đầy đủ, vì tên có thể bị rút gọn hoặc trùng theo provider.

## 19. Hiển thị trạng thái diagnostics trong PR và CI summary

Sau khi upload, pipeline nên cung cấp link và trạng thái dễ hiểu.

Ví dụ summary:

```text
Inspection result: FAIL
- Unit tests: 2 failed, 184 passed
- Static analysis: completed; quality gate failed on 1 blocking finding

Diagnostic collection: SUCCESS
- Test report: uploaded
- Build/test log: uploaded
- Coverage report: partial (test process stopped early)
- Analyzer report: uploaded

Revision: 7a91c2d
Run: 4821 / attempt 2
Artifacts: [diagnostics] [test report] [analysis report]
```

Nếu upload lỗi:

```text
Inspection result: FAIL
Diagnostic collection: ERROR
- Test report: created but upload failed (storage permission error)
- Job log: available in CI provider
- Primary failure: PricingServiceTest assertion failed
```

Summary cần giữ lỗi gốc dễ thấy và không để trạng thái upload che mất kết quả kiểm tra. Nếu report chứa dữ liệu nhạy cảm, link phải kiểm tra quyền truy cập.

## 20. Kiểm thử cơ chế thu thập diagnostics

Không nên chỉ kiểm tra pipeline khi mọi bước đều pass. Hãy thử các tình huống lỗi có kiểm soát để xác minh report thực sự được lưu.

| Tình huống thử | Kết quả mong đợi |
|---|---|
| Unit test có assertion failure | Job vẫn fail; JUnit report và test log được upload. |
| Compile failure trước test | Build log được upload; test/coverage được đánh dấu not applicable hoặc missing theo contract. |
| Analyzer fail do rule violation | Raw report và gate response được lưu; inspection vẫn fail. |
| Analyzer crash/timeout | Scanner log và metadata được lưu nếu runner còn hoạt động; trạng thái là error/incomplete. |
| Coverage task không tạo XML | Manifest ghi report missing; không dùng coverage cũ. |
| Upload artifact lỗi permission | Primary failure giữ nguyên; diagnostics status là error và log còn được tham chiếu. |
| Job bị cancel | Ghi nhận cancellation; chỉ report đã checkpoint/upload mới được kỳ vọng tồn tại. |
| Runner mất đột ngột | Xác nhận giới hạn thu thập; kiểm tra job log/remote logs nếu có. |
| Hai lần retry | Artifact có run/attempt riêng; không ghi đè bằng chứng của lần trước. |
| Report từ workspace cũ | Validation phát hiện SHA/run mismatch và loại khỏi bằng chứng hiện tại. |

### Kiểm thử định kỳ

Sau khi thay đổi CI provider, runner image, upload action hoặc retention settings, chạy lại một số tình huống failure. Bước upload có thể bị thay đổi semantics sau khi nâng plugin/action dù pipeline vẫn xanh trong trường hợp bình thường.

## 21. Ví dụ xuyên suốt: test fail nhưng report vẫn được lưu

Một PR thay đổi logic tính giá. Pipeline có các bước compile, unit tests, coverage và static analysis. Một unit test phát hiện kết quả rounding sai nên trả exit code khác 0.

Thiết kế đúng cần:

1. Giữ trạng thái unit test là failure và log nguyên nhân.
2. Thu thập JUnit XML/HTML được tạo trước khi task kết thúc.
3. Thu thập test log và metadata của test attempt.
4. Nếu coverage report chỉ có một phần, gắn nhãn partial; không dùng nó để pass gate.
5. Nếu analyzer đã chạy độc lập, giữ report và analysis ID của cùng commit.
6. Chạy bước upload diagnostics theo điều kiện hậu xử lý sau failure.
7. Publish PR summary cho biết inspection fail nhưng diagnostics đã upload thành công.
8. Developer mở report, sửa logic và push commit mới; lần chạy mới có artifact name và SHA riêng.

Nhờ vậy, nhóm có đủ bằng chứng để sửa lỗi ngay mà không cần rerun chỉ để lấy log. Lần chạy mới vẫn phải thực hiện required checks trên commit mới; report của commit cũ chỉ phục vụ điều tra lịch sử.

## 22. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Chỉ upload artifact khi job thành công. | Mất test/scanner reports khi cần điều tra nhất. | Cấu hình post-step upload chạy sau failure. |
| Upload step làm job xanh dù test fail. | Quality gate bị vô hiệu hóa hoặc kết quả gây hiểu nhầm. | Giữ riêng inspection status và diagnostics status. |
| Lệnh upload lỗi ghi đè lỗi gốc. | Khó biết nguyên nhân chính của pipeline failure. | Lưu primary exit code và báo secondary upload error riêng. |
| Dùng report từ lần chạy trước. | Điều tra nhầm commit hoặc gate dùng bằng chứng stale. | Namespace output theo run, xóa stale files và xác minh SHA. |
| Report thiếu được hiểu là zero findings. | Kết luận pass khi analyzer chưa hoàn tất. | Dùng missing/incomplete/error và không pass khi thiếu report bắt buộc. |
| Chỉ giữ log tổng hợp không có metadata. | Khó xác định step, version và revision. | Ghi manifest, run ID, job ID, attempt và tool versions. |
| Dump toàn bộ environment để debug. | Secret có thể xuất hiện trong log/artifact. | Dùng metadata allowlist và redaction. |
| Upload toàn bộ workspace. | Lộ `.env`, cache, credential và file không liên quan. | Chọn đường dẫn report cụ thể. |
| Retry upload vô hạn. | Tăng chi phí và có thể tạo artifact trùng. | Retry có giới hạn, backoff và tên artifact theo attempt. |
| Cho rằng `always` bảo đảm upload khi runner crash. | Không có diagnostics khi job bị kill cứng. | Ghi log/checkpoint trong lúc chạy và hiểu giới hạn provider. |
| Không test đường failure. | Pipeline chỉ được xác minh trong trường hợp thành công. | Thử test fail, compile fail, timeout, cancel và upload error. |

## 23. Checklist lưu báo cáo chẩn đoán khi bước kiểm tra thất bại

### Chuẩn bị và thu thập

- [ ] Có thư mục diagnostics riêng cho mỗi run/attempt.
- [ ] Build, test, coverage, scanner và gate có đường dẫn report rõ.
- [ ] Log được ghi trong lúc thực thi, không chờ đến cuối job.
- [ ] Post-step upload chạy sau failure theo semantics của CI provider.
- [ ] Exit code và primary failure được bảo toàn.
- [ ] Report partial, missing, not applicable và invalid được phân biệt.

### Metadata và tính toàn vẹn

- [ ] Artifact gắn với repository, commit SHA, run ID, job ID và attempt.
- [ ] Có toolchain/plugin versions và analysis ID khi phù hợp.
- [ ] Manifest ghi report dự kiến, report đã tạo và completeness.
- [ ] Không upload file cũ từ workspace hoặc cache.
- [ ] Report được kiểm tra tồn tại, kích thước, định dạng và revision.

### Bảo mật và lưu trữ

- [ ] Không có secret hoặc dữ liệu cá nhân trong log/report.
- [ ] Summary và raw diagnostics có quyền truy cập phù hợp.
- [ ] Không upload toàn bộ workspace hoặc file credential.
- [ ] Artifact có retention và owner rõ.
- [ ] Retry upload có giới hạn và không ghi đè bằng chứng cũ.

### Trạng thái và kiểm thử

- [ ] Inspection result và diagnostic collection result được hiển thị riêng.
- [ ] Upload thành công không làm thay đổi kết quả test/analyzer.
- [ ] Upload thất bại không che nguyên nhân lỗi chính.
- [ ] Timeout, cancellation và runner crash có hành vi được ghi rõ.
- [ ] Đã thử nghiệm các tình huống failure và xác nhận artifact thực sự truy cập được.
- [ ] PR summary có link đến report và gắn đúng commit/run.

Lưu báo cáo chẩn đoán khi bước kiểm tra thất bại là một phần của thiết kế CI, không phải thao tác phụ chỉ làm khi có thời gian. Khi pipeline ghi log và report trong lúc chạy, thực hiện bước hậu xử lý sau failure, giữ nguyên exit code, gắn artifact với đúng revision và bảo vệ dữ liệu nhạy cảm, nhóm có thể điều tra nhanh mà vẫn duy trì quality gate đáng tin cậy. Một lần kiểm tra thất bại có thể là kết quả không đạt, nhưng diagnostics được lưu đầy đủ sẽ biến nó thành bằng chứng hữu ích cho lần sửa tiếp theo.
