# Phân biệt kiểm tra thực thi trong build và bước tổng hợp sau build

Một pipeline đánh giá chất lượng mã liên tục thường có hai nhóm công việc nối tiếp nhau: **các bước thực thi kiểm tra trong quá trình build** và **bước tổng hợp kết quả sau khi các bước kiểm tra hoàn tất**. Nhóm thứ nhất thực sự biên dịch, chạy test, phân tích mã hoặc tạo báo cáo. Nhóm thứ hai thu nhận các kết quả đã tạo, xác minh chúng thuộc cùng revision, chuẩn hóa dữ liệu, cập nhật nền tảng chất lượng và đánh giá quality gate.

Phân biệt hai nhóm công việc giúp pipeline dễ vận hành và dễ chẩn đoán. Khi unit test thất bại, nhóm cần xử lý mã hoặc test. Khi test đã pass nhưng báo cáo coverage không được tổng hợp, nhóm cần kiểm tra artifact, đường dẫn hoặc bước nhập báo cáo. Nếu hai loại công việc bị trộn lẫn, CI có thể báo một trạng thái chung khó hiểu, bỏ qua dữ liệu thiếu hoặc chạy lại các bước tốn kém không cần thiết.

## 1. Hai nhóm công việc trong pipeline

### Kiểm tra thực thi trong build

Đây là các job hoặc step thực sự chạy công cụ trên source code và môi trường build của một revision cụ thể. Chúng có thể bao gồm:

- Checkout mã nguồn và xác định commit SHA, branch, PR cùng nhánh đích.
- Khôi phục dependency và chuẩn bị runtime, compiler, SDK hoặc toolchain.
- Biên dịch hoặc đóng gói ứng dụng.
- Chạy unit test, integration test hoặc các test tự động khác.
- Chạy formatter ở chế độ check, linter, type checker và các rule kiểm tra mã.
- Chạy scanner/analyzer hoặc công cụ kiểm tra bảo mật, dependency và cấu hình.
- Thu thập dữ liệu thực thi và tạo báo cáo coverage.
- Tạo các báo cáo test, lint, static analysis hoặc kiểm tra thành phần.

Các bước này tạo ra kết quả trực tiếp: mã thoát của job, log, test result, coverage data, finding, artifact và metadata. Chúng có thể chạy tuần tự hoặc song song tùy quan hệ phụ thuộc.

### Tổng hợp sau build

Đây là bước hoặc nhóm dịch vụ nhận kết quả từ các job trước, kiểm tra tính đầy đủ và kết nối dữ liệu thành một kết quả thống nhất. Công việc thường gồm:

- Thu thập artifact và báo cáo từ các job build, test, scanner và kiểm tra bổ sung.
- Xác minh báo cáo có đúng project, commit SHA, branch và PR không.
- Kiểm tra định dạng, schema, phiên bản công cụ và trạng thái tạo báo cáo.
- Chuẩn hóa đường dẫn file, mức độ finding và các trường dữ liệu khác nhau.
- Hợp nhất hoặc liên kết test result, coverage, finding và metadata CI.
- Gửi dữ liệu tới nền tảng chất lượng hoặc cập nhật báo cáo PR.
- Đợi phân tích phía máy chủ hoàn tất nếu có xử lý bất đồng bộ.
- Đánh giá quality gate và trả trạng thái tổng hợp về pipeline.

Giai đoạn này thường không biên dịch lại ứng dụng hoặc chạy lại toàn bộ test. Nó sử dụng các kết quả đã tạo để tổng hợp, kiểm tra và ra quyết định theo chính sách. Một số sản phẩm tích hợp bước upload vào scanner hoặc có collector ở phía máy chủ; ranh giới triển khai có thể khác nhau, nhưng trách nhiệm logic vẫn cần được phân biệt.

## 2. So sánh mục đích và đầu ra

| Tiêu chí | Kiểm tra thực thi trong build | Tổng hợp sau build |
|---|---|---|
| Mục đích | Tạo bằng chứng bằng cách chạy công cụ trên mã | Kết hợp và đánh giá bằng chứng đã tạo |
| Đầu vào | Source code, dependency, cấu hình, môi trường build | Artifact, report, metadata CI và trạng thái các job |
| Hoạt động chính | Compile, test, lint, scan, instrument và đo | Collect, validate, normalize, correlate, publish và evaluate |
| Đầu ra | Job status, log, test result, coverage report, findings | Báo cáo tổng hợp, trạng thái quality gate và liên kết PR |
| Lỗi thường gặp | Build fail, test fail, analyzer crash, thiếu runtime | Artifact thiếu, schema sai, revision mismatch, ingestion fail |
| Cách khắc phục | Sửa mã, test, cấu hình build hoặc môi trường chạy | Sửa đường dẫn, artifact transfer, metadata hoặc tích hợp nền tảng |
| Câu hỏi cần trả lời | Công cụ đã chạy thành công và tạo kết quả gì? | Các kết quả có đầy đủ, đúng revision và đạt chính sách không? |

Hai giai đoạn phụ thuộc nhau. Bước tổng hợp không thể đánh giá coverage chính xác nếu test job chưa tạo report. Ngược lại, việc tất cả job build đều pass chưa có nghĩa quality gate đã đạt nếu finding hoặc metric chưa được tổng hợp.

## 3. Luồng dữ liệu từ checkout đến kết quả quality gate

Một pipeline tham khảo có thể được chia thành các lớp sau:

```mermaid
flowchart TD
    A[Checkout revision và metadata PR] --> B[Build / Compile]
    B --> C[Unit và Integration Tests]
    B --> D[Lint / Type Check]
    B --> E[Static Analysis / Security Scan]
    C --> F[Test result và coverage report]
    D --> G[Lint report]
    E --> H[Finding và analysis report]
    F --> I[Artifact collection]
    G --> I
    H --> I
    I --> J[Validate revision, schema và completeness]
    J --> K[Normalize và correlate reports]
    K --> L[Publish / Ingest vào nền tảng]
    L --> M[Evaluate Quality Gate]
    M --> N[Trạng thái tổng hợp cho CI / PR]
```

Build, test, lint và scan có thể chạy song song sau khi các dependency cần thiết đã sẵn sàng. Các report sau đó được lưu thành artifact để collector hoặc job tổng hợp đọc. Nếu một job không tạo báo cáo bắt buộc, bước tổng hợp phải biết đó là dữ liệu thiếu thay vì giả định không có finding hoặc coverage bằng 0.

## 4. Thiết kế các bước kiểm tra thực thi trong build

### 4.1. Checkout đúng revision

Mọi bằng chứng phải gắn với cùng một revision. Pipeline cần xác định:

- Project/repository và đường dẫn gốc.
- Commit SHA thực tế đang được build.
- Source branch và target branch nếu là PR.
- Merge base hoặc baseline dùng để xác định mã mới.
- Metadata cần cho analyzer nhận diện SCM và PR.

Nếu test chạy trên commit `A` nhưng scanner phân tích commit `B`, coverage report và finding có thể không khớp. Hãy truyền commit SHA xuyên suốt pipeline và lưu nó cùng artifact.

### 4.2. Build và test

Build xác nhận mã có thể được biên dịch hoặc đóng gói theo cấu hình dự án. Test thực thi các trường hợp kiểm tra hành vi. Với coverage, test runner hoặc công cụ đo phải được cấu hình để instrument mã và tạo báo cáo ở định dạng mà bước tổng hợp có thể đọc.

Không nên coi build thành công là bằng chứng rằng test đã chạy. Pipeline cần phân biệt job build, job test bị bỏ qua, job test không có test case và job test thất bại. Nếu test là bắt buộc, trạng thái skipped hoặc không tạo report không nên âm thầm được xem là pass.

### 4.3. Lint, type check và phân tích tĩnh

Formatter check, linter, type checker và static analyzer thường chạy như các step riêng. Một số analyzer cần bytecode hoặc metadata do build tạo ra; khi đó job phân tích phụ thuộc vào job build. Các công cụ khác có thể chạy trực tiếp trên source và song song với build.

Nên lưu:

- Mã thoát và log của từng công cụ.
- Báo cáo finding với rule ID, severity, file path và vị trí.
- Phiên bản scanner, analyzer, plugin và quality profile.
- Phạm vi source được phân tích và các exclusion.
- Commit SHA và thông tin branch/PR.

### 4.4. Tạo artifact có thể chuyển giao

Khi các job chạy trên runner hoặc container riêng, file trong workspace của job này có thể không tồn tại ở job khác. Pipeline cần cơ chế artifact hoặc cache phù hợp để chuyển báo cáo qua giai đoạn tổng hợp.

Artifact nên có tên và đường dẫn ổn định, thời hạn lưu phù hợp và metadata xác định nguồn tạo. Không nên dùng cache như nơi lưu báo cáo bắt buộc nếu cơ chế cache có thể bỏ qua hoặc tái sử dụng dữ liệu cũ. Báo cáo cần gắn với run ID hoặc commit SHA để tránh nhầm lẫn giữa các lần chạy.

## 5. Thiết kế bước tổng hợp sau build

### 5.1. Thu thập kết quả từ mọi job cần thiết

Collector cần biết job nào là bắt buộc, job nào tùy chọn và artifact nào phải xuất hiện. Ví dụ:

| Nguồn | Artifact hoặc trạng thái cần thu | Bắt buộc? |
|---|---|---|
| Build | Build status, compiler log hoặc package metadata | Theo loại dự án |
| Unit test | Test result và coverage report | Theo chính sách dự án |
| Integration test | Test result hoặc báo cáo kiểm thử tích hợp | Theo phạm vi kiểm tra |
| Linter/type checker | Kết quả check và report nếu có | Theo quality policy |
| Static analyzer | Findings và analysis metadata | Khi phân tích tĩnh là required check |
| Security/dependency scan | Findings và trạng thái scanner | Theo mức rủi ro của dự án |

Một artifact không xuất hiện có thể do job chưa chạy, job thất bại trước khi tạo file, sai đường dẫn hoặc lỗi chuyển giao. Collector cần báo chính xác nguồn nào thiếu.

### 5.2. Xác thực báo cáo

Trước khi nhập, kiểm tra:

- File có tồn tại, không rỗng và có định dạng hợp lệ không?
- Schema hoặc phiên bản report có được hỗ trợ không?
- Project key và repository có đúng không?
- Commit SHA, branch và PR có trùng với run hiện tại không?
- Đường dẫn file có ánh xạ được tới source root không?
- Report có bị gửi lặp hoặc thuộc một run cũ không?
- Tool version và cấu hình có được ghi nhận không?

Nếu report sai revision, không nên hợp nhất nó với các báo cáo còn lại. Nếu schema không hợp lệ, cần báo lỗi ingestion có thể hành động để nhóm sửa công cụ hoặc định dạng.

### 5.3. Chuẩn hóa và liên kết dữ liệu

Các công cụ có thể dùng tên trường và cách phân loại khác nhau. Collector hoặc nền tảng cần chuẩn hóa severity, category, file path và metadata để dashboard có thể so sánh. Khi kết hợp dữ liệu, cần giữ lại nguồn gốc để có thể truy về report ban đầu.

Ví dụ, một báo cáo coverage dùng đường dẫn `/workspace/app/src/Order.ts`, trong khi analyzer nhận source root `D:\agent\_work\1\s\src`. Nếu không có path mapping, nền tảng có thể không liên kết coverage với đúng file hoặc không tính được new-code coverage.

### 5.4. Publish và đánh giá quality gate

Sau khi dữ liệu được xác thực và chuẩn hóa, collector gửi dữ liệu tới nền tảng hoặc cập nhật kết quả đã có. Nếu nền tảng xử lý bất đồng bộ, pipeline cần đợi trạng thái phân tích cuối cùng theo API, webhook hoặc cơ chế chính thức.

Quality gate có thể đánh giá:

- Finding mới theo loại và mức độ.
- Coverage trên mã mới.
- Duplication trên mã mới.
- Các metric maintainability hoặc security được cấu hình.
- Tính đầy đủ của báo cáo bắt buộc nếu nền tảng hỗ trợ điều kiện này.

Kết quả tổng hợp cần được gắn với đúng commit SHA và trả về CI/PR. Không dùng trạng thái passed của commit cũ để đại diện cho HEAD mới.

## 6. Phân biệt lỗi thực thi với lỗi tổng hợp

Đây là điểm quan trọng khi chẩn đoán pipeline.

| Tình huống | Giai đoạn | Dấu hiệu | Hướng xử lý |
|---|---|---|---|
| Compiler báo lỗi | Build execution | Build job thất bại, không tạo package | Sửa mã hoặc cấu hình build |
| Unit test thất bại | Build execution | Test report có test fail hoặc job trả mã lỗi | Điều tra assertion, regression và môi trường test |
| Linter tìm thấy vi phạm | Build execution | Linter chạy xong nhưng rule check không đạt | Sửa mã hoặc xử lý rule theo quy trình |
| Analyzer không khởi chạy | Build execution | Scanner/analyzer crash hoặc thiếu runtime | Sửa phiên bản, dependency, cấu hình hoặc runner |
| Coverage report không được tạo | Build execution | Test job hoàn tất nhưng artifact thiếu | Kiểm tra test command và cấu hình coverage |
| Artifact không được truyền | Post-build aggregation | File có ở job nguồn nhưng không có ở job tổng hợp | Sửa artifact path, dependency hoặc retention |
| Report sai schema | Post-build aggregation | Collector từ chối định dạng hoặc version | Cập nhật exporter/parser tương thích |
| Report không khớp commit | Post-build aggregation | SHA trong metadata khác revision pipeline | Tạo lại report trên đúng revision |
| Upload/ingestion thất bại | Post-build aggregation | Scanner gửi lỗi, nền tảng không nhận dữ liệu | Kiểm tra quyền, mạng, endpoint và trạng thái dịch vụ |
| Quality gate failed | Gate evaluation | Phân tích hoàn tất nhưng metric/finding vi phạm | Xử lý điều kiện chất lượng không đạt |

Không nên gộp tất cả tình huống trên thành “quality failed”. Một job có thể thất bại vì mã không đạt rule; một job khác có thể thất bại vì hạ tầng không tạo được báo cáo. Trạng thái và thông báo cần chỉ ra chính xác giai đoạn, nguồn lỗi và hành động tiếp theo.

### Phân biệt ba loại kết quả tổng quát

- **Execution failure:** một công cụ trong build không chạy thành công hoặc kiểm tra thực thi không đạt.
- **Aggregation/ingestion failure:** các bước tạo kết quả có thể đã hoàn tất nhưng dữ liệu không được thu thập, xác thực hoặc nhập thành công.
- **Quality gate failure:** dữ liệu đã được xử lý và gate đã tính, nhưng một hay nhiều điều kiện chất lượng không đạt.

Pending hoặc đang xử lý là trạng thái chưa có kết luận cuối, không phải pass. Analysis error cũng cần được phân biệt với gate failed vì hệ thống không thể xác nhận kết quả đáng tin cậy.

## 7. Ví dụ pipeline với các job tách biệt

Đoạn YAML sau minh họa cấu trúc pipeline theo kiểu khai báo job. Tên trường và cú pháp cần điều chỉnh theo nền tảng CI cụ thể:

```yaml
stages:
  - build
  - verify
  - analyze
  - aggregate

build:
  stage: build
  script:
    - ./build-command
  artifacts:
    paths:
      - build/output/

unit_tests:
  stage: verify
  script:
    - ./test-command-with-coverage
  artifacts:
    when: always
    paths:
      - build/test-results/
      - build/reports/coverage.xml

lint:
  stage: verify
  script:
    - ./lint-check-command
  artifacts:
    when: always
    paths:
      - build/reports/lint.json

static_analysis:
  stage: analyze
  needs:
    - build
  script:
    - ./quality-scanner
  artifacts:
    when: always
    paths:
      - build/reports/analysis.json

aggregate_quality:
  stage: aggregate
  needs:
    - unit_tests
    - lint
    - static_analysis
  script:
    - ./collect-validate-and-publish-reports
    - ./wait-for-quality-gate
```

Ví dụ cho thấy test và lint có thể chạy song song; static analysis phụ thuộc build nếu cần artifact biên dịch; bước tổng hợp phụ thuộc các job tạo report. `when: always` là ý tưởng thu artifact chẩn đoán ngay cả khi job thất bại, nhưng hành vi thực tế phụ thuộc CI. Bước tổng hợp vẫn phải kiểm tra trạng thái job và quyết định report nào hợp lệ; việc artifact tồn tại không có nghĩa job đã pass.

Nếu cần bước tổng hợp chạy để thu thập chẩn đoán ngay cả khi một job upstream thất bại, hãy dùng cơ chế `always` hoặc bước `finally` tương ứng của nền tảng CI. Bước này phải đọc cả trạng thái job lẫn report; sau khi tổng hợp, pipeline vẫn phải thất bại nếu một kiểm tra bắt buộc không đạt hoặc dữ liệu bắt buộc bị thiếu. Cơ chế chạy luôn chỉ bảo đảm thu thập kết quả, không được dùng để bỏ qua điều kiện chất lượng.

Nếu scanner tự upload report và chờ gate, có thể kết hợp một phần công việc publish vào scanner. Dù vậy, cần giữ rõ trách nhiệm: chạy analyzer tạo finding; collector kiểm tra và liên kết báo cáo; gate đánh giá điều kiện.

## 8. Thiết kế dependency và chạy song song

Pipeline nên chạy song song các kiểm tra độc lập để giảm thời gian chờ, nhưng không được làm mất quan hệ phụ thuộc.

Ví dụ:

- Formatter và linter có thể chạy song song nếu không cần build artifact.
- Unit test cần build output hoặc runtime tương ứng.
- Analyzer cho ngôn ngữ biên dịch có thể cần bytecode/class files.
- Integration test có thể cần database hoặc dịch vụ phụ trợ.
- Aggregation cần đợi tất cả job bắt buộc hoàn tất hoặc phải ghi rõ nguồn dữ liệu nào chưa sẵn sàng.

Nên dùng dependency graph để biểu diễn điều kiện chạy. Tránh cấu hình bước tổng hợp chạy ngay khi một job bất kỳ kết thúc nếu nó cần báo cáo từ tất cả job bắt buộc.

### Thu thập artifact kể cả khi job lỗi

Một số CI cho phép lưu artifact khi job thất bại. Điều này hữu ích để lấy test report hoặc log chẩn đoán. Tuy nhiên, bước tổng hợp phải phân biệt:

- Job pass và report hợp lệ.
- Job fail nhưng có report một phần.
- Job fail trước khi tạo report.
- Job bị skip hoặc cancel.

Không nên coi report một phần từ job fail là kết quả đầy đủ. Có thể đưa chúng vào chẩn đoán nhưng cần đánh dấu rõ trạng thái nguồn.

## 9. Định danh, artifact và tính nhất quán của dữ liệu

Để tổng hợp đúng, mỗi lần chạy cần có định danh xuyên suốt. Có thể dùng run ID của CI kết hợp project ID, commit SHA, branch và PR ID.

Metadata khuyến nghị:

| Trường | Mục đích |
|---|---|
| Project/repository ID | Xác định codebase |
| Pipeline/run ID | Nhận diện một lần chạy CI |
| Commit SHA | Gắn mọi kết quả với cùng revision |
| Source/target branch | Xác định ngữ cảnh PR |
| PR/MR ID | Liên kết báo cáo với thay đổi đang review |
| Tool và version | Biết công cụ tạo kết quả |
| Report type/schema | Xác định parser và quy tắc nhập |
| Artifact path/checksum | Truy vết file đã thu thập và phát hiện dữ liệu bị thay đổi |
| Timestamp | Biết thời điểm tạo và tổng hợp |

Nếu pipeline chạy lại trên cùng commit, cần xác định đó là lần chạy mới hay retry của cùng một lần chạy. Collector nên tránh tạo finding trùng do nhận cùng báo cáo nhiều lần. Nếu dùng idempotency key hoặc run identifier, cần tuân theo cơ chế mà nền tảng hỗ trợ.

Artifact cần được bảo vệ theo chính sách của tổ chức. Báo cáo có thể chứa đường dẫn nội bộ, tên người dùng, dữ liệu test hoặc đoạn mã. Giới hạn quyền truy cập, thời hạn lưu và nội dung log; không đưa token hoặc bí mật vào artifact.

## 10. Quản lý lỗi, timeout và retry

### Timeout trong bước thực thi

Build, test và analyzer cần timeout phù hợp với quy mô dự án. Khi timeout, pipeline phải chỉ rõ job nào bị dừng và có thể lưu log/artifact một phần để chẩn đoán.

### Timeout trong bước tổng hợp

Nền tảng chất lượng có thể xử lý báo cáo bất đồng bộ. Bước tổng hợp cần đợi trạng thái cuối trong giới hạn cấu hình. Nếu hết thời gian, kết quả là chưa xác định hoặc analysis error theo chính sách, không tự chuyển thành passed.

### Retry có kiểm soát

- Lỗi mạng tạm thời có thể retry với giới hạn và backoff.
- Token hết hạn hoặc thiếu quyền cần sửa cấu hình trước khi retry.
- Report sai schema cần sửa exporter hoặc parser, không gửi lại nguyên trạng vô hạn.
- Artifact không tồn tại cần chạy lại job tạo artifact.
- Quality gate failed không phải lỗi transient để retry; cần xử lý điều kiện chất lượng hoặc xem xét cấu hình qua quy trình được phê duyệt.

Retry cần tránh tạo dữ liệu trùng. Nếu một lần upload đã được nền tảng nhận nhưng phản hồi bị mất, pipeline nên kiểm tra trạng thái bằng run ID hoặc analysis ID trước khi gửi lại nếu API hỗ trợ.

## 11. Chính sách quyết định trạng thái pipeline

Một pipeline rõ ràng nên giữ riêng trạng thái của từng lớp:

| Lớp | Ví dụ trạng thái | Ý nghĩa |
|---|---|---|
| Build/test/lint/scan | Passed / Failed / Skipped / Canceled | Công cụ thực thi đã chạy và đạt hay không |
| Artifact collection | Complete / Missing / Invalid | Báo cáo đã được thu đủ và hợp lệ chưa |
| Ingestion/analysis | Pending / Completed / Error | Nền tảng đã xử lý xong chưa |
| Quality gate | Passed / Failed / Not computed | Điều kiện chất lượng có đạt không |
| Pipeline tổng thể | Success / Failed / Unresolved | Quyết định cuối theo chính sách required checks |

Các nguyên tắc:

- Job bắt buộc bị fail thì pipeline phải phản ánh failure theo chính sách.
- Report bắt buộc bị thiếu hoặc sai định dạng thì không được xem như không có finding.
- Pending, skipped, canceled hoặc not computed không được tự động coi là pass.
- Quality gate chỉ được tính khi dữ liệu bắt buộc đã được xử lý.
- Gate passed không thay thế yêu cầu build, test, review hoặc các required checks khác.
- Nếu tổ chức cho phép fail-open trong trường hợp khẩn cấp, cần có người phê duyệt, lý do, phạm vi, thời hạn và kế hoạch chạy bù.

## 12. Ví dụ chẩn đoán hai tình huống dễ nhầm

### Tình huống A: Test pass nhưng coverage không xuất hiện

Unit test job có trạng thái pass. Tuy nhiên, dashboard không có coverage. Nhóm cần kiểm tra theo thứ tự:

1. Test command có bật instrumentation hoặc coverage collection không?
2. Tệp report có được tạo ở đúng đường dẫn không?
3. Artifact có được lưu và truyền sang job tổng hợp không?
4. Scanner có khai báo đúng đường dẫn và định dạng không?
5. File path trong report có khớp source root không?
6. Report có thuộc đúng commit SHA không?

Đây có thể là lỗi tạo report hoặc tổng hợp, không nhất thiết là lỗi test. Pipeline nên thể hiện test pass nhưng coverage report missing, để nhóm biết chính xác phần nào cần xử lý.

### Tình huống B: Analyzer pass nhưng quality gate failed

Scanner và analyzer chạy thành công, báo cáo được nhập và nền tảng tính gate. Kết quả gate failed vì có vulnerability mới hoặc coverage dưới ngưỡng. Đây là kết quả chất lượng không đạt, không phải analysis error.

Nhóm cần xem điều kiện gate thất bại, xác minh finding/metric và sửa mã hoặc test. Không cần chạy lại scanner liên tục trên cùng revision nếu dữ liệu và cấu hình không thay đổi; cần tạo revision mới sau khi khắc phục và phân tích lại.

## 13. Checklist thiết kế pipeline

- [ ] Các job thực thi trong build được tách rõ với bước thu thập và tổng hợp sau build.
- [ ] Checkout, build, test và scanner sử dụng cùng commit SHA.
- [ ] Source branch, target branch và baseline được truyền đúng khi phân tích PR.
- [ ] Quan hệ phụ thuộc giữa build, test, scan và aggregation được khai báo rõ.
- [ ] Các job độc lập có thể chạy song song mà không làm mất artifact.
- [ ] Report có đường dẫn ổn định, định dạng được hỗ trợ và metadata nguồn.
- [ ] Artifact được truyền giữa job/runner với retention phù hợp.
- [ ] Collector xác thực schema, project, revision, path và tính đầy đủ.
- [ ] Thiếu report được phân biệt với report hợp lệ không có finding/coverage.
- [ ] Ingestion bất đồng bộ có cơ chế chờ, timeout và retry có giới hạn.
- [ ] Execution failure, aggregation failure và quality gate failure có thông báo riêng.
- [ ] Pending, skipped, canceled hoặc not computed không được xem là passed.
- [ ] Quality gate được tính trên dữ liệu thuộc đúng revision.
- [ ] Log và artifact không làm lộ token, bí mật hoặc dữ liệu nhạy cảm.
- [ ] Pipeline có liên kết tới report và thông tin chẩn đoán để reviewer xử lý.

## Kết luận

Kiểm tra thực thi trong build tạo ra bằng chứng bằng cách biên dịch, chạy test, lint, scan và đo coverage trên một revision cụ thể. Bước tổng hợp sau build thu thập, xác thực, chuẩn hóa và liên kết các báo cáo đó với project, commit, branch và PR, sau đó publish kết quả và đánh giá quality gate. Tách rõ hai trách nhiệm giúp pipeline phân biệt lỗi mã với lỗi artifact/ingestion và kết quả gate không đạt; đồng thời cho phép chạy song song, truy vết dữ liệu và xử lý sự cố chính xác. Khi mọi báo cáo thuộc cùng revision và trạng thái thiếu dữ liệu được thể hiện rõ, quality gate trở thành phần đáng tin cậy của quy trình commit, PR và CI.
