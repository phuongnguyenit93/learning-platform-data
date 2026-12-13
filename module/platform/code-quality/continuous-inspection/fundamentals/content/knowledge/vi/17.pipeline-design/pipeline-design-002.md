# Xác định đầu vào, đầu ra và điều kiện thành công của từng bước

Một pipeline continuous inspection có thể gồm checkout mã nguồn, build, test, thu thập coverage, phân tích tĩnh, kiểm tra duplication, complexity và đánh giá quality gate. Nếu mỗi bước chỉ được cấu hình bằng một lệnh chạy, nhóm sẽ khó biết bước đó cần dữ liệu gì, tạo ra kết quả nào và khi nào kết quả được xem là hợp lệ. Pipeline có thể xanh dù report cũ được dùng lại, hoặc đỏ vì một bước không nhận được artifact từ bước trước mà không ai biết nguyên nhân.

Để pipeline đáng tin cậy, mỗi bước cần có một contract rõ ràng: **đầu vào (input), đầu ra (output) và điều kiện thành công (success criteria)**. Contract cũng cần mô tả cách xử lý lỗi, trạng thái bỏ qua, artifact được lưu, thời gian chạy và mối liên hệ với commit đang kiểm tra. Bài học này thuộc phạm vi **CODE_QUALITY_CONTINUOUS_INSPECTION_FUNDAMENTALS**, hướng dẫn thiết kế contract cho từng bước trong pipeline đánh giá chất lượng mã, từ commit và pull request (PR) đến nhánh chính.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Xác định input, output và success criteria cho một bước pipeline.
- Phân biệt kết quả kỹ thuật của bước với quyết định quality gate.
- Mô tả artifact, metadata và cách truyền dữ liệu giữa các bước.
- Thiết kế điều kiện pass, fail, error, skipped và unknown.
- Bảo đảm report gắn với đúng commit, branch, PR và cấu hình analyzer.
- Thiết kế bước có thể tái chạy, có log dễ điều tra và không tạo side effect ngoài ý muốn.
- Xác định dependency giữa các bước, điều kiện chạy song song và điều kiện dừng.
- Áp dụng contract vào pipeline kiểm tra build, test, coverage, static analysis, duplication, complexity và quality gate.

## 2. Contract của một bước pipeline

Một bước pipeline là một đơn vị công việc có mục đích cụ thể. Ví dụ: checkout source, compile, chạy unit test, tạo coverage report, chạy scanner hoặc đánh giá quality gate.

Mỗi bước nên mô tả tối thiểu sáu phần:

| Thành phần | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| **Mục đích** | Bước này kiểm tra hoặc tạo ra điều gì? | Chạy unit test cho production module. |
| **Input** | Cần dữ liệu, cấu hình và điều kiện tiên quyết nào? | Source tại commit SHA, dependency lockfile, runtime version và test configuration. |
| **Output** | Bước tạo ra kết quả hoặc artifact nào? | Test report, exit status, log và metadata. |
| **Success criteria** | Điều kiện nào chứng minh bước hoàn tất đúng? | Test suite đã chạy đủ, report hợp lệ và không có test failure. |
| **Failure behavior** | Nếu không đạt hoặc không thể chạy thì trạng thái và hành động là gì? | Test fail làm bước fail; dependency download lỗi làm bước error. |
| **Traceability** | Làm sao biết kết quả thuộc lần chạy nào và source nào? | Run ID, commit SHA, branch, tool version và timestamp. |

Contract giúp người viết pipeline, developer và reviewer hiểu cùng một ý nghĩa của kết quả. Một bước không nên chỉ được xem là thành công vì process trả exit code 0 nếu report bắt buộc không được tạo hoặc dữ liệu đầu vào không đúng revision.

## 3. Phân biệt input, output và success criteria

### Input: điều kiện để bước có thể chạy đúng

Input không chỉ là file nguồn. Tùy bước, nó có thể gồm:

- Source code và commit SHA.
- Branch, PR metadata, merge base hoặc reference branch.
- Compiler, runtime, SDK và dependency versions.
- Build configuration, environment variables và feature flags.
- Test fixtures, test data và service giả lập.
- Quality profile, rule parameters và exclusion patterns.
- Coverage report hoặc artifact từ bước trước.
- Credentials có phạm vi tối thiểu để truy cập registry hoặc dịch vụ phân tích.

Input phải có nguồn rõ ràng. Ví dụ, scanner phải phân tích artifact vừa build từ commit hiện tại; không nên lấy một file binary cũ từ cache mà không xác minh revision.

### Output: kết quả mà bước cam kết tạo ra

Output có thể là:

- Artifact: binary, test report, coverage XML/JSON, scanner report hoặc package.
- Metadata: commit SHA, tool version, profile version, branch và thời điểm.
- Trạng thái: pass, fail, error hoặc skipped.
- Thông tin chẩn đoán: log, finding list, warning và nguyên nhân lỗi.
- Dữ liệu cho bước tiếp theo: report path, artifact identifier hoặc summary.

Output cần có tên, định dạng, vị trí và quy tắc lưu trữ. Nếu một bước tạo ra report nhưng bước sau không biết report nằm ở đâu hoặc thuộc commit nào, luồng dữ liệu chưa được thiết kế đầy đủ.

### Success criteria: bằng chứng hoàn thành đúng

Success criteria cần cụ thể và có thể kiểm tra tự động hoặc xác minh được. Ví dụ:

- Build tạo được artifact mong đợi cho đúng commit và đúng target.
- Unit test đã chạy đủ test được chỉ định, không có failure và report hợp lệ.
- Coverage report có mặt, đọc được, thuộc đúng build và chứa metric cần thiết.
- Static analyzer hoàn tất, phân tích đúng source scope và xuất report.
- Quality gate đã đánh giá đủ điều kiện và trả pass.

Không nên dùng câu mơ hồ như “scanner chạy ổn” hoặc “coverage tốt”. Hãy nêu rõ file/report nào cần có, metadata nào cần khớp và ngưỡng nào được áp dụng.

## 4. Mô tả contract bằng một mẫu thống nhất

Nhóm có thể dùng mẫu sau cho từng bước trong tài liệu pipeline:

| Trường | Nội dung mẫu |
|---|---|
| Step ID / name | `unit-tests` |
| Purpose | Xác minh hành vi của các module trong phạm vi test. |
| Trigger | Commit hoặc PR có thay đổi source/test. |
| Inputs | Source revision, test configuration, runtime, dependency artifacts. |
| Preconditions | Checkout hoàn tất; dependency được resolve; test environment sẵn sàng. |
| Command / action | Lệnh test hoặc action đã được pin version. |
| Outputs | Test report, log, exit status, run metadata. |
| Success criteria | Test đã chạy theo phạm vi yêu cầu, không có failure, report parse được. |
| Failure handling | Test failure là fail; runner/dependency outage là error và có hướng retry. |
| Timeout / retry | Thời gian tối đa và số lần retry được định nghĩa theo loại lỗi. |
| Artifacts / retention | Lưu report và log theo chính sách. |
| Owner | Nhóm sở hữu pipeline hoặc module. |

Đây là mẫu quản trị, không phải cú pháp bắt buộc của một CI provider. Có thể biểu diễn contract trong YAML, pipeline documentation hoặc metadata của workflow, miễn là các trường quan trọng được quản lý và review.

## 5. Phân biệt trạng thái của một bước

Một bước có thể kết thúc theo nhiều trạng thái. Nếu gộp tất cả thành pass/fail, nhóm sẽ khó phân biệt vi phạm chất lượng với lỗi hạ tầng hoặc kiểm tra không áp dụng.

| Trạng thái | Ý nghĩa | Ví dụ | Hành động tiếp theo |
|---|---|---|---|
| **Pass** | Bước chạy đủ và thỏa success criteria. | Build thành công; report được tạo và xác minh. | Cho phép bước phụ thuộc chạy. |
| **Fail** | Bước chạy được nhưng kết quả vi phạm điều kiện đã định nghĩa. | Unit test thất bại hoặc quality gate không đạt. | Sửa nguyên nhân; không coi đây là lỗi runner. |
| **Error** | Bước không thể hoàn tất vì lỗi kỹ thuật hoặc môi trường. | Scanner service không truy cập được, dependency registry outage. | Điều tra, retry theo policy hoặc báo lỗi vận hành. |
| **Skipped** | Bước không chạy vì điều kiện không áp dụng hoặc được cấu hình bỏ qua. | Mobile checks không áp dụng cho thay đổi chỉ ở tài liệu. | Ghi lý do và xác minh điều kiện skip đúng. |
| **Unknown / Incomplete** | Không đủ dữ liệu để kết luận. | Coverage report thiếu hoặc scanner không xác nhận đã phân tích đủ source. | Không tự chuyển thành pass; bổ sung dữ liệu hoặc chạy lại. |

Một test thất bại là fail vì đã chạy và phát hiện hành vi không đạt. Một test runner không khởi động được là error vì chưa có kết quả kiểm thử. Một scanner trả report rỗng do không nhận source files có thể là incomplete/error, không phải pass.

### Quy tắc fail-closed và ngoại lệ

Với required check quan trọng, dữ liệu thiếu hoặc trạng thái unknown thường cần giữ merge ở trạng thái chờ hoặc không đạt cho đến khi có kết quả đáng tin cậy. Tổ chức có thể có quy trình khẩn cấp để xử lý sự cố CI, nhưng cần người có thẩm quyền, lý do và audit trail. Không nên âm thầm biến lỗi phân tích thành pass.

## 6. Xác định dependency giữa các bước

Pipeline là một đồ thị phụ thuộc. Một bước chỉ nên chạy khi input của nó đã sẵn sàng.

Ví dụ:

```mermaid
flowchart TD
    A[Checkout source] --> B[Resolve dependencies]
    B --> C[Build]
    C --> D[Unit tests]
    C --> E[Static analysis]
    D --> F[Coverage report]
    E --> G[Normalize analysis results]
    F --> H[Quality gate]
    G --> H
    H --> I[Publish PR status and artifacts]
```

Build có thể là dependency chung của test và một số analyzer. Unit test tạo dữ liệu coverage; static analysis tạo findings; bước normalize hoặc upload report bảo đảm dữ liệu có thể được quality gate sử dụng.

### Chạy song song khi nào?

Hai bước có thể chạy song song nếu:

- Chúng không ghi đè output của nhau.
- Chúng có thể sử dụng cùng một revision và dependency snapshot.
- Không có bước nào cần artifact do bước kia tạo.
- Tài nguyên runner và môi trường không gây xung đột.

Ví dụ, lint và một số static checks có thể chạy song song sau checkout; unit test và một analyzer không cần build artifact cũng có thể chạy song song nếu tool hỗ trợ. Coverage aggregation phải chờ các test task liên quan hoàn tất. Quality gate phải chờ đủ report bắt buộc.

Không nên tạo dependency giả chỉ để pipeline chạy tuần tự. Ngược lại, chạy song song không đúng có thể khiến report bị thiếu hoặc bước phân tích dùng artifact chưa hoàn chỉnh.

## 7. Contract cho bước checkout và chuẩn bị source

Checkout là nền tảng của mọi kết quả sau đó. Nếu revision hoặc SCM metadata sai, build và report đều có thể không đáng tin cậy.

| Thành phần | Contract đề xuất |
|---|---|
| **Input** | Repository, commit/ref, PR metadata, branch đích và quyền truy cập cần thiết. |
| **Output** | Working tree tại revision xác định, Git metadata và thông tin commit. |
| **Success criteria** | `HEAD` đúng commit cần phân tích; source và lịch sử/ref cần thiết đã có. |
| **Failure cases** | Ref không tồn tại, quyền truy cập thất bại, checkout thiếu submodule hoặc shallow history không đáp ứng yêu cầu. |
| **Traceability** | Repository identity, commit SHA, source branch, target branch, merge base nếu có. |

Với PR, cần xác định scanner phân tích head commit, merge commit tổng hợp hay cơ chế PR analysis của công cụ. Cách chọn phụ thuộc CI provider và analyzer. Điều quan trọng là report phải nói rõ revision được phân tích.

### Kiểm tra SCM metadata

Nếu analyzer cần blame, merge base hoặc reference branch, CI phải lấy đủ lịch sử và ref. Shallow clone có thể làm mất metadata. Success criteria nên bao gồm xác minh scanner nhận diện được SCM context cần thiết, thay vì chỉ thấy lệnh checkout trả exit code 0.

## 8. Contract cho bước build và dependency resolution

Build xác minh source có thể được biên dịch hoặc đóng gói theo cấu hình mục tiêu.

| Thành phần | Contract đề xuất |
|---|---|
| **Input** | Source revision, compiler/SDK, build scripts, dependency manifests/lockfiles, build configuration và secrets cần thiết. |
| **Output** | Binary/package, build log, testable classes hoặc metadata build. |
| **Success criteria** | Build hoàn tất cho target yêu cầu; artifact tồn tại, có thể đọc và gắn với đúng revision. |
| **Failure cases** | Compile error, dependency resolution failure, thiếu SDK hoặc build script error. |
| **Traceability** | Toolchain version, dependency lock state, target, artifact checksum và commit SHA. |

Build pass không chứng minh chất lượng mã đã đạt. Nó chỉ chứng minh bước build hoàn tất theo cấu hình. Test, static analysis và gate vẫn cần chạy.

### Quản lý dependency

Dependency resolution nên sử dụng lockfile hoặc quy tắc version được kiểm soát để tránh cùng một commit nhưng build ra kết quả khác do dependency trôi nổi. Nếu dependency registry tạm thời không sẵn sàng, phân biệt lỗi môi trường với compile failure. Cache cần được xác minh theo key có chứa các yếu tố ảnh hưởng như lockfile, toolchain và platform.

## 9. Contract cho test và coverage

Test step cần chỉ rõ loại test, phạm vi và dữ liệu đầu ra.

| Thành phần | Contract đề xuất |
|---|---|
| **Input** | Artifact đã build, test source, test configuration, fixtures, runtime và dependency/service cần thiết. |
| **Output** | Test results, logs, coverage raw data và thông tin test suite. |
| **Success criteria** | Các test bắt buộc đã chạy; không có failure; report hợp lệ và thuộc đúng build. |
| **Failure cases** | Assertion failure, test crash, timeout, flaky test hoặc test environment unavailable. |
| **Traceability** | Commit SHA, suite name, runtime, test count, passed/failed/skipped và report path. |

### Không đánh đồng test pass với report đầy đủ

Một test task có thể pass nhưng không tạo coverage report do cấu hình plugin hoặc task bị tắt. Nếu quality gate cần coverage, report là output bắt buộc và cần được xác minh riêng.

### Coverage aggregation

Nếu project có nhiều module hoặc test task, bước tổng hợp cần:

- Chỉ nhận report từ các task thuộc cùng commit/build.
- Kiểm tra tất cả report bắt buộc đã có.
- Dùng đúng source scope và loại metric (line, branch hoặc loại khác).
- Tránh tính trùng hoặc ghi đè report giữa module.
- Công bố file và phạm vi được loại trừ.

Success criteria có thể yêu cầu report parse được, có số liệu cho các module cần đo và metadata khớp revision. Không nên coi file rỗng hoặc report thiếu module là coverage bằng 100%.

## 10. Contract cho static analysis

Static analysis kiểm tra source hoặc artifact theo rule trong quality profile.

| Thành phần | Contract đề xuất |
|---|---|
| **Input** | Source revision, build metadata/classpath nếu cần, analyzer version, quality profile, rule parameters và exclusions. |
| **Output** | Findings, issue metadata, metrics, scanner log và analysis ID. |
| **Success criteria** | Analyzer hoàn tất; đã phân tích đúng source scope; report được tạo và gắn với đúng project/revision. |
| **Failure cases** | Scanner crash, rule/profile invalid, thiếu source, timeout hoặc server upload failure. |
| **Traceability** | Analyzer/plugin version, profile version, project key, commit SHA, branch/PR và analysis ID. |

Một analyzer chạy xong không có finding chưa chắc đã pass về mặt kỹ thuật. Cần kiểm tra số file được phân tích, exclusions và warning về source scope. Nếu scanner không tìm thấy file nào do cấu hình sai, kết quả rỗng không thể được hiểu là code không có vấn đề.

### Profile và rule phải có version

Để kết quả có thể tái lập, nên lưu version hoặc revision của quality profile và tham số rule. Khi profile thay đổi, ghi nhận mốc thay đổi để so sánh xu hướng không bị hiểu nhầm là mã nguồn tốt lên hoặc xấu đi.

## 11. Contract cho duplication và complexity metrics

Duplication và complexity có thể được tính trong static analysis hoặc bởi bước riêng.

| Thành phần | Duplication | Complexity |
|---|---|---|
| **Input** | Source scope, language settings, analyzer/rule version và exclusions. | Source hoặc compiled representation, loại complexity và ngưỡng cấu hình. |
| **Output** | Clone groups, duplicated lines/blocks hoặc tỷ lệ theo công cụ. | Giá trị theo function/class/module và metric type. |
| **Success criteria** | Phân tích đủ source scope; metric được tính theo định nghĩa công cụ và report hợp lệ. | Metric type, đơn vị và phạm vi được ghi rõ; không thiếu module bắt buộc. |
| **Failure cases** | Parser không hỗ trợ file, source bị loại trừ sai hoặc report thiếu. | Không phân giải được source/class, metric type không được hỗ trợ hoặc report không đầy đủ. |
| **Traceability** | Tool/profile version, source revision, exclusions và metric definition. | Tool/version, metric definition, thresholds và source revision. |

Không nên tự đặt success criteria là “duplication phải bằng 0” hoặc “complexity phải dưới một ngưỡng cho mọi hàm” nếu chưa có chính sách phù hợp. Bước tính metric có thể pass dù metric vượt ngưỡng; quyết định đó thuộc quality gate.

## 12. Contract cho quality gate

Quality gate tổng hợp các kết quả đã có và áp dụng chính sách pass/fail.

| Thành phần | Contract đề xuất |
|---|---|
| **Input** | Findings, severity/confidence nếu có, coverage, duplication, complexity, new-code baseline và policy version. |
| **Output** | Gate status, điều kiện đạt/không đạt, giá trị thực tế, ngưỡng và lý do. |
| **Success criteria** | Tất cả dữ liệu bắt buộc đã được xác minh; mọi điều kiện blocking được đánh giá; trạng thái pass/fail rõ ràng. |
| **Failure cases** | Điều kiện policy không đạt; report thiếu; baseline không xác định; dịch vụ gate không sẵn sàng. |
| **Traceability** | Gate/policy version, analysis ID, commit SHA, metric snapshot và timestamp. |

Phân biệt:

- **Gate pass:** dữ liệu đầy đủ và các điều kiện bắt buộc đều đạt.
- **Gate fail:** dữ liệu đầy đủ nhưng ít nhất một điều kiện bắt buộc không đạt.
- **Gate error/unknown:** không đủ dữ liệu hoặc không thể đánh giá. Không được tự đổi thành pass.

Advisory warning có thể được hiển thị mà không làm gate fail. Blocking condition cần được định nghĩa rõ, có lý do và gắn với rủi ro. Gate nên tập trung vào mã mới khi phù hợp, trong khi full scan vẫn theo dõi nợ kỹ thuật cũ.

## 13. Artifact và metadata giữa các bước

Pipeline đáng tin cậy khi output của bước trước trở thành input được xác minh của bước sau.

| Artifact | Được tạo bởi | Bước sử dụng | Metadata tối thiểu |
|---|---|---|---|
| Build artifact | Build | Test, package validation, scanner nếu cần binary. | Commit SHA, build ID, toolchain, checksum. |
| Test report | Unit/integration test | Test summary, PR status, quality gate. | Commit SHA, suite, test counts, timestamp. |
| Coverage report | Test/coverage aggregation | Coverage metric và quality gate. | Commit SHA, source scope, metric type, tool version. |
| Static analysis report | Scanner | Issue triage, dashboard, quality gate. | Commit SHA, analysis ID, profile/tool version. |
| Duplication/complexity report | Analyzer hoặc metric task | Dashboard, hotspot analysis, gate. | Commit SHA, scope, metric definition. |
| Gate result | Quality gate | Required check và branch protection. | Policy version, analysis ID, status, conditions. |

### Nguyên tắc artifact

- Tên và định dạng report cần ổn định để bước sau có thể đọc.
- Mỗi report cần gắn với commit hoặc build identity.
- Không dùng artifact của run khác nếu chưa xác minh cùng revision và cấu hình.
- Lưu report và log đủ lâu để review, triage và audit theo chính sách.
- Tránh đưa secret, token hoặc dữ liệu nhạy cảm vào artifact và log.
- Có checksum hoặc immutable artifact reference khi cần bảo đảm tính toàn vẹn.

## 14. Retry, timeout và tính lặp lại

Không phải lỗi nào cũng nên retry. Retry có ích với lỗi tạm thời như network timeout hoặc dịch vụ registry gián đoạn; retry không sửa được test assertion failure hay compile error.

| Loại lỗi | Retry? | Cách xử lý |
|---|---|---|
| Network/registry transient failure | Có thể, giới hạn số lần và có backoff. | Ghi lần thử, thời gian và lỗi cuối cùng. |
| Scanner service unavailable | Có thể theo policy. | Giữ trạng thái error/unknown đến khi có kết quả. |
| Test assertion failure | Thông thường không retry tự động để che lỗi. | Giữ report, điều tra test và source. |
| Flaky test | Có thể chạy xác minh bổ sung theo policy. | Không coi lần retry pass là bằng chứng xóa failure ban đầu; ghi nhận flaky status. |
| Compile/configuration error | Không có ích nếu input không đổi. | Sửa code hoặc cấu hình rồi chạy lại. |
| Quality gate fail | Không retry cùng dữ liệu để mong pass. | Xử lý finding/metric hoặc xin ngoại lệ đúng quy trình. |

Mỗi bước cần timeout phù hợp với loại công việc. Timeout quá ngắn gây lỗi giả; timeout quá dài giữ runner và trì hoãn feedback. Đặt timeout theo dữ liệu lịch sử, quy mô dự án và loại runner, sau đó theo dõi xu hướng.

### Idempotency

Một bước có thể được chạy lại mà không tạo side effect ngoài ý muốn. Ví dụ, upload report nên dùng định danh analysis/run rõ ràng; bước publish PR status nên cập nhật cùng một check thay vì tạo hàng loạt check trùng. Bước migration hoặc deploy có side effect cần cơ chế riêng và không nên được tự động retry như một bước đọc dữ liệu.

## 15. Điều kiện skip và phạm vi thay đổi

Để tiết kiệm thời gian, pipeline có thể bỏ qua một số bước khi chúng không áp dụng. Tuy nhiên, skip cần có điều kiện xác định và được ghi nhận.

Ví dụ:

- Chỉ thay đổi tài liệu có thể không cần build ứng dụng, nhưng vẫn cần kiểm tra link/format nếu chính sách yêu cầu.
- Thay đổi frontend có thể không cần chạy test của module backend không liên quan, nếu dependency graph chứng minh phạm vi độc lập.
- Thay đổi dependency lockfile cần chạy các kiểm tra build và dependency policy tương ứng.
- Thay đổi quality profile hoặc pipeline config cần chạy kiểm tra pipeline và phân tích phạm vi rộng hơn.

Success criteria của bước điều phối cần xác nhận bước bị skip đúng điều kiện. Không nên dùng điều kiện path filter quá rộng khiến thay đổi ở shared library bỏ qua các test consumer.

## 16. Thiết kế quality gate từ contract của từng bước

Quality gate chỉ đáng tin cậy nếu các bước trước đã cam kết đầu ra đúng và đầy đủ.

Ví dụ:

| Điều kiện gate | Input cần có | Điều kiện thành công |
|---|---|---|
| Build required | Build status và artifact metadata. | Build pass cho đúng commit/target. |
| Tests required | Test reports và test summary. | Test suite bắt buộc hoàn tất, không có failure. |
| Coverage on new code | Coverage report, baseline và source scope. | Report hợp lệ; metric mã mới đạt ngưỡng đã thống nhất. |
| No critical new issues | Static analysis report và new-code definition. | Không có finding mới thuộc nhóm blocking sau khi xác minh theo policy. |
| Duplication threshold | Duplication report và metric definition. | Tỷ lệ hoặc số dòng mới không vượt ngưỡng được phê duyệt. |
| Architecture rules | Architecture test report. | Các dependency/layer rules bắt buộc đều pass. |

Nếu coverage report thiếu, gate không thể kết luận coverage đạt. Nếu static analysis chưa phân tích đủ source, gate không thể kết luận không có issue. Hãy giữ trạng thái unknown/error thay vì dùng giá trị mặc định thuận tiện.

## 17. Ví dụ contract cho một pipeline PR

Giả sử nhóm có pipeline PR gồm sáu bước chính. Bảng dưới đây mô tả contract rút gọn:

| Bước | Input | Output | Success criteria |
|---|---|---|---|
| **1. Checkout** | Repository, PR head SHA, target branch. | Source tree, Git metadata. | HEAD đúng SHA; reference/merge base cần thiết có sẵn. |
| **2. Build** | Source, toolchain, lockfile, build config. | Artifact, build log, metadata. | Build thành công; artifact khớp commit và target. |
| **3. Tests + coverage** | Artifact/source, test suite, fixtures. | Test report, coverage report. | Test bắt buộc pass; report hợp lệ và đủ module. |
| **4. Static analysis** | Source/build metadata, analyzer, profile. | Findings, issue report, analysis ID. | Source scope được phân tích đầy đủ; report gắn đúng commit. |
| **5. Metric validation** | Coverage, duplication, complexity reports. | Metric summary đã kiểm tra. | Metric type, scope, baseline và metadata hợp lệ. |
| **6. Quality gate** | Test status, findings, metrics, policy. | Gate result và lý do. | Tất cả điều kiện bắt buộc được đánh giá; pass/fail/unknown rõ. |

Luồng tham chiếu:

```mermaid
flowchart TD
    A[PR event] --> B[Checkout đúng SHA và target]
    B --> C[Build và lưu artifact]
    C --> D[Tests và coverage]
    C --> E[Static analysis]
    D --> F[Validate reports]
    E --> F
    F --> G[Quality gate]
    G --> H[Required check / PR status]
    H --> I[Review và merge theo branch protection]
```

Bước test/coverage và static analysis có thể chạy song song nếu không có dependency artifact bắt buộc giữa chúng. Quality gate phải chờ cả hai và bước validate report. Khi một bước trả error, pipeline phải hiển thị nguyên nhân và giữ trạng thái chưa đủ dữ liệu.

## 18. Ví dụ mô tả một bước bằng YAML minh họa

Một contract có thể được ghi lại theo cấu trúc dễ review:

```yaml
steps:
  - id: unit-tests
    purpose: Verify behavior of required modules
    inputs:
      - source_revision
      - build_artifact
      - test_configuration
    outputs:
      - test_report
      - coverage_report
    success_criteria:
      tests_completed: true
      failed_tests: 0
      reports_valid: true
      revision_matches: true
    on_error: fail_pipeline_as_error

  - id: quality-gate
    purpose: Evaluate required quality policies
    inputs:
      - test_report
      - coverage_report
      - static_analysis_report
      - metric_summary
      - policy_version
    outputs:
      - gate_status
      - failed_conditions
    success_criteria:
      all_required_inputs_present: true
      all_blocking_conditions_pass: true
    on_unknown: do_not_mark_as_pass
```

Đây là YAML giả định để minh họa cách ghi contract, không phải schema chuẩn của GitHub Actions, GitLab CI hay một sản phẩm scanner cụ thể. Khi triển khai, cần chuyển các trường thành cấu hình và script phù hợp với CI provider, đồng thời bảo đảm các điều kiện được kiểm tra thực sự.

## 19. Log, observability và khả năng điều tra

Một pipeline có thể chạy đúng nhưng vẫn khó vận hành nếu log không cho biết bước nào dùng input nào và tạo output ở đâu.

Mỗi bước nên ghi:

- Step ID, run ID và trạng thái cuối.
- Commit SHA, branch và PR identifier nếu có.
- Thời gian bắt đầu, kết thúc và duration.
- Tool/runtime/analyzer version.
- Input artifact identifiers và output artifact paths.
- Số lượng test, findings hoặc file được phân tích khi phù hợp.
- Lý do fail/error/skip và liên kết đến log chi tiết.

Tránh ghi secret, token, dữ liệu cá nhân hoặc nội dung source nhạy cảm vào log. Nếu log được chuyển đến hệ thống tập trung, cần áp dụng quyền truy cập và retention phù hợp.

### Theo dõi sức khỏe pipeline

Các chỉ số hữu ích:

- Thời gian chạy theo từng bước và tổng pipeline.
- Tỷ lệ pass/fail/error/timeout/skip.
- Tỷ lệ retry và flaky test.
- Tỷ lệ report thiếu hoặc metadata không khớp.
- Tần suất cache miss và dependency download failure.
- Thời gian từ PR tạo đến khi có quality result.

Các số liệu này giúp tìm bước chậm, thiếu ổn định hoặc tạo nhiều false failure. Không nên tối ưu tốc độ bằng cách bỏ qua điều kiện bắt buộc hoặc chấp nhận report không đầy đủ.

## 20. Bảo mật và quản lý cấu hình pipeline

Pipeline có quyền truy cập source, registry và đôi khi cả môi trường triển khai. Contract cần xác định quyền cần thiết của từng bước.

- Chỉ cấp token/credential cho bước cần sử dụng và giới hạn quyền theo mục đích.
- Không đưa secret vào artifact, report hoặc log.
- Pin version của action, plugin, scanner và toolchain theo chính sách tổ chức.
- Quản lý quality profile, threshold và pipeline config bằng version control.
- Review thay đổi làm rộng scope, thêm exclusion hoặc thay đổi required checks.
- Tách quyền phân tích read-only khỏi quyền publish/deploy khi có thể.
- Bảo đảm artifact đến từ đúng repository và revision trước khi dùng trong gate.

Thay đổi pipeline có thể làm suy yếu chất lượng kiểm tra mà không thay đổi source code. Vì vậy, thay đổi workflow, scanner version, rule profile và exclusion cũng cần review và có lịch sử.

## 21. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Chỉ định nghĩa command, không định nghĩa input/output. | Khó biết bước cần gì và tạo ra gì; artifact dễ thiếu. | Viết contract cho từng bước. |
| Coi exit code 0 là đủ. | Report thiếu hoặc sai commit vẫn bị xem là thành công. | Kiểm tra artifact, metadata và success criteria. |
| Gộp fail và error. | Test lỗi bị nhầm với runner/service outage. | Dùng trạng thái pass/fail/error/skip/unknown riêng. |
| Quality gate chạy trước khi report sẵn sàng. | Gate đánh giá dữ liệu thiếu hoặc cũ. | Khai báo dependency và validate report trước gate. |
| Dùng artifact từ run khác mà không kiểm tra revision. | Kết quả không đại diện cho source đang review. | Gắn commit SHA, build ID và checksum. |
| Retry mọi lỗi. | Test fail bị che hoặc side effect lặp lại. | Retry chỉ lỗi tạm thời và yêu cầu idempotency. |
| Skip theo path filter quá rộng. | Shared code thay đổi nhưng test liên quan không chạy. | Xác định dependency graph và kiểm tra điều kiện skip. |
| Cache không có key phù hợp. | Build/analyzer dùng dependency hoặc artifact cũ. | Key cache theo lockfile, toolchain, platform và revision liên quan. |
| Không pin analyzer/profile version. | Kết quả thay đổi khó giải thích. | Version hóa công cụ và policy, lưu metadata. |
| Log thiếu context hoặc chứa secret. | Khó điều tra hoặc tạo rủi ro dữ liệu. | Ghi metadata cần thiết và lọc dữ liệu nhạy cảm. |

## 22. Checklist thiết kế contract cho từng bước

### Input

- [ ] Mục đích và trigger của bước được mô tả rõ.
- [ ] Source revision, branch/PR context và baseline cần thiết được xác định.
- [ ] Toolchain, runtime, dependency và cấu hình được version hóa.
- [ ] Input artifact có nguồn và identity rõ ràng.
- [ ] Credentials có phạm vi tối thiểu và không nằm trong log/artifact.

### Output

- [ ] Output artifact, định dạng và vị trí được công bố.
- [ ] Report có metadata commit/run/tool/profile cần thiết.
- [ ] Bước sau biết cách đọc và xác minh output.
- [ ] Log và report có retention phù hợp để review/triage.

### Success và failure

- [ ] Success criteria cụ thể, đo được và có thể kiểm tra.
- [ ] Pass, fail, error, skipped và unknown được phân biệt.
- [ ] Report thiếu hoặc sai revision không bị xem như pass.
- [ ] Retry, timeout và idempotency được xác định theo loại bước.
- [ ] Điều kiện skip có lý do và không bỏ qua dependency quan trọng.

### Dependency và vận hành

- [ ] Quan hệ phụ thuộc giữa các bước được khai báo.
- [ ] Các bước độc lập có thể chạy song song an toàn.
- [ ] Quality gate chờ đủ report bắt buộc và baseline hợp lệ.
- [ ] Log có run ID, step ID, revision, duration và nguyên nhân lỗi.
- [ ] Pipeline config, analyzer, profile và policy có version/owner.
- [ ] Có cách điều tra khi scanner, runner hoặc dịch vụ ngoài không sẵn sàng.

Một pipeline continuous inspection đáng tin cậy được xây từ những bước có contract rõ ràng. Input xác định dữ liệu và môi trường cần thiết; output cam kết artifact cùng metadata; success criteria xác minh kết quả thực sự đầy đủ và thuộc đúng revision. Khi các bước có dependency, trạng thái lỗi và traceability minh bạch, quality gate có thể đưa ra quyết định dựa trên bằng chứng thay vì dựa vào một lệnh chạy thành công đơn thuần.
