# Luồng xử lý từ mã nguồn đến phát hiện, chỉ số và trạng thái cổng

Continuous inspection là một hệ thống gồm nhiều thành phần phối hợp. Mã nguồn được quản lý trong hệ thống version control; CI nhận sự kiện commit hoặc pull request; runner chuẩn bị môi trường, build và chạy kiểm thử; scanner thu thập mã cùng báo cáo; máy chủ phân tích áp dụng rule và quality profile; kết quả được lưu thành issue và các chỉ số; cuối cùng quality gate đánh giá thay đổi và trả trạng thái về pull request.

Hiểu kiến trúc này giúp nhóm biết dữ liệu đi qua những thành phần nào, kết quả được tạo ở đâu và vì sao một pull request có thể đang chạy CI nhưng chưa có kết luận quality gate. Khi có lỗi, nhóm cũng có thể xác định đúng ranh giới cần điều tra: checkout, build, báo cáo coverage, phân tích, xử lý kết quả hay tích hợp trạng thái.

## 1. Mục tiêu và ranh giới của kiến trúc

Kiến trúc continuous inspection cần chuyển một revision mã nguồn cụ thể thành kết quả chất lượng có thể truy vết và dùng trong quyết định tích hợp. Mỗi kết quả phải gắn với đúng dự án, nhánh, pull request và commit. Nếu dữ liệu coverage thuộc commit trước, scanner dùng profile khác với cấu hình đã thống nhất hoặc trạng thái được gửi nhầm pull request, hệ thống có thể đưa ra quyết định sai dù từng thành phần vẫn báo chạy thành công.

Một kiến trúc điển hình có năm trách nhiệm chính:

1. **Tiếp nhận thay đổi:** nhận commit, push hoặc pull request từ hệ thống quản lý mã nguồn.
2. **Tạo bằng chứng:** build, chạy test, tạo báo cáo coverage và chuẩn bị workspace của revision cần phân tích.
3. **Phân tích:** nhận diện source/test, áp dụng rule trong quality profile, phát hiện issue và tính các chỉ số.
4. **Đánh giá chính sách:** áp dụng quality gate cho kết quả phân tích, đặc biệt là chất lượng mã mới.
5. **Phản hồi và lưu vết:** lưu kết quả, hiển thị báo cáo, cập nhật trạng thái check trên pull request và giữ dữ liệu phục vụ theo dõi xu hướng.

Các thành phần có thể nằm trong cùng một sản phẩm hoặc được cung cấp bởi nhiều dịch vụ. Một số công cụ phân tích chạy ngay trong CI runner; một số gửi báo cáo tới máy chủ xử lý tập trung. Dù cách triển khai khác nhau, luồng dữ liệu và trách nhiệm logic vẫn tương tự.

## 2. Các thành phần trong hệ thống

| Thành phần | Trách nhiệm | Dữ liệu đầu vào hoặc đầu ra quan trọng |
| --- | --- | --- |
| Repository và hệ thống SCM | Lưu lịch sử mã, nhánh, commit và pull request; phát sự kiện khi có thay đổi. | Commit SHA, base branch, pull request ID, diff và metadata tác giả. |
| CI orchestrator | Điều phối pipeline, cấp runner, truyền biến môi trường và tổng hợp kết quả job. | Pipeline run ID, revision, job status, log và artifact. |
| CI runner/workspace | Checkout đúng mã, cài dependency và thực thi lệnh build, test, scanner. | Source tree, toolchain, test output và báo cáo phân tích. |
| Build và test tools | Biên dịch hoặc đóng gói mã, chạy kiểm thử, tạo coverage report. | Build result, test result, coverage report và artifact. |
| Scanner | Khám phá tệp, xác định source/test, phân tích ngôn ngữ, thu thập issue và metrics. | Source, test metadata, report, cấu hình scanner và thông tin revision. |
| Analysis service/engine | Áp dụng rule, quality profile, baseline mã mới, tổng hợp issue và chỉ số. | Analysis task, profile/rule version, issue, metrics và analysis ID. |
| Result store và dashboard | Lưu kết quả, lịch sử, cấu hình và cung cấp giao diện tra cứu. | Project, branch, analysis, issue, metric history và quality gate result. |
| Quality gate evaluator | So sánh kết quả với điều kiện chất lượng đã cấu hình. | Metric values, issue conditions, new-code definition và gate status. |
| SCM integration/notifier | Gắn trạng thái và nhận xét vào commit hoặc pull request. | Check status, summary, link báo cáo và callback/webhook. |

Trong một số nền tảng, scanner vừa phân tích cú pháp vừa gửi dữ liệu lên máy chủ; máy chủ tiếp tục xử lý bất đồng bộ. Ở nền tảng khác, engine có thể chạy toàn bộ trong CI. Cần xem tài liệu của sản phẩm cụ thể để biết thành phần nào giữ dữ liệu, thành phần nào tính gate và cách callback hoạt động.

## 3. Sơ đồ kiến trúc logic

```mermaid
flowchart LR
    A[Repository / SCM] -->|Commit, push, pull request| B[CI orchestrator]
    B --> C[CI runner và workspace]
    C --> D[Build và test]
    D --> E[Coverage report và test artifacts]
    C --> F[Scanner]
    E --> F
    F -->|Analysis payload / task| G[Analysis service]
    H[Rules và quality profile] --> G
    G --> I[Issue và metrics]
    I --> J[Result store / dashboard]
    I --> K[Quality gate evaluator]
    L[Gate policy và new-code baseline] --> K
    K --> M[Gate result]
    M --> J
    M --> N[SCM integration]
    N --> O[Pull request check / status]
    O -->|Sửa và push commit mới| A
```

Sơ đồ thể hiện các luồng dữ liệu chính. Repository tạo revision; CI cung cấp môi trường thực thi; build/test tạo bằng chứng; scanner đóng gói thông tin cần phân tích; engine phát hiện issue và tính metrics; gate evaluator đưa ra quyết định; kết quả quay lại pull request. Khi lập trình viên sửa lỗi và push commit mới, một vòng phân tích mới được khởi tạo.

## 4. Dữ liệu đi qua hệ thống như thế nào?

### 4.1. Sự kiện từ repository khởi chạy pipeline

Khi lập trình viên push commit hoặc tạo/cập nhật pull request, SCM phát webhook hoặc sự kiện cho CI. CI tạo một pipeline run và xác định revision cần kiểm tra. Với pull request, hệ thống thường cần thêm nhánh đích, commit gốc dùng để so sánh và pull request ID.

Các định danh này rất quan trọng. Commit SHA xác định chính xác nội dung mã; pull request ID xác định nơi hiển thị kết quả; base branch hoặc baseline xác định phần mã được coi là mới. Tên nhánh có thể thay đổi hoặc được tái sử dụng, vì vậy không nên chỉ dựa vào tên nhánh để liên kết dữ liệu.

CI checkout revision cần phân tích. Nếu công cụ cần so sánh lịch sử hoặc tính mã mới, checkout phải cung cấp đủ lịch sử Git và thông tin nhánh theo yêu cầu. Checkout thiếu commit gốc hoặc thiếu metadata pull request có thể khiến kết quả không gắn đúng phạm vi thay đổi.

### 4.2. Build và test tạo bằng chứng

Runner chuẩn bị toolchain, cài dependency theo lockfile và chạy các bước xác thực. Build xác nhận mã có thể được biên dịch hoặc đóng gói; test xác minh hành vi; coverage tool ghi nhận dòng, câu lệnh hoặc nhánh được thực thi.

Kết quả thường được tạo thành nhiều artifact riêng:

- Log build và test để điều tra lỗi.
- Test report để biết ca kiểm thử nào thành công hoặc thất bại.
- Coverage report ở định dạng scanner hỗ trợ.
- Artifact build hoặc package nếu pipeline cần sử dụng ở bước sau.

Coverage report phải thuộc đúng revision và đúng tập mã sản phẩm. Runner cần lưu report ở vị trí mà scanner đọc được, đồng thời bảo đảm đường dẫn và định dạng khớp cấu hình. Nếu test thất bại trước khi tạo report, pipeline cần thể hiện rõ việc phân tích có bị bỏ qua hay không; không nên diễn giải một báo cáo thiếu như coverage bằng không nếu nguyên nhân là test job chưa chạy.

### 4.3. Scanner khám phá và phân tích workspace

Scanner đọc source tree, cấu hình dự án và các báo cáo đã tạo. Tùy công cụ, scanner có thể thực hiện một số hoặc toàn bộ bước sau:

1. Xác định project key, ngôn ngữ, source scope và test scope.
2. Áp dụng inclusion/exclusion cho generated code, vendor, build output và fixture theo chính sách.
3. Nạp coverage và test report, ghép chúng với đúng tệp nguồn.
4. Phân tích cú pháp hoặc sử dụng compiler metadata để hiểu cấu trúc chương trình.
5. Chạy các rule được bật trong quality profile.
6. Thu thập issue, vị trí dòng mã, mức độ nghiêm trọng và các chỉ số như coverage, duplication, complexity.
7. Đóng gói kết quả cùng revision, branch, pull request metadata và phiên bản scanner.

Scanner có thể gửi payload trực tiếp tới analysis service hoặc tạo task để máy chủ xử lý. Trong mô hình xử lý bất đồng bộ, lệnh scanner kết thúc sau khi gửi thành công nhưng kết quả phân tích cuối cùng vẫn đang chờ máy chủ. Vì vậy, “scanner upload thành công” chưa đồng nghĩa “analysis hoàn tất” hoặc “quality gate đạt”.

### 4.4. Analysis service áp dụng rule và tạo kết quả

Analysis service nhận dữ liệu, xác thực project và revision, rồi xử lý kết quả. Nó áp dụng rule/profile tương ứng, chuẩn hóa issue, tính hoặc tổng hợp metrics và xác định phạm vi mã mới theo baseline được cấu hình.

Một issue thường cần các thông tin như rule ID, loại vấn đề, severity, message, file path, vị trí dòng, trạng thái xử lý và revision phát hiện. Metrics có thể bao gồm coverage, duplication, complexity, số issue theo loại hoặc mức độ và các chỉ số maintainability. Cách tính chính xác phụ thuộc công cụ và phiên bản.

Quality profile xác định tập rule và tham số dùng để phân tích. Profile cần gắn với ngôn ngữ hoặc phạm vi dự án tương ứng. Khi profile thay đổi, kết quả phân tích sau đó có thể khác dù source không đổi; do đó nên lưu dấu phiên bản hoặc cấu hình profile cùng kết quả để giải thích lịch sử.

### 4.5. Quality gate đánh giá kết quả

Gate evaluator nhận metrics, issue và định nghĩa mã mới, sau đó so sánh với gate policy. Ví dụ, policy có thể yêu cầu không có issue mới ở mức nghiêm trọng, coverage mã mới đạt ngưỡng và duplication mã mới không vượt giới hạn.

Gate đánh giá kết quả phân tích đã hoàn tất. Nó không thay thế trạng thái build hoặc test. Một pull request có thể có build thành công nhưng gate không đạt; cũng có thể analysis chưa hoàn tất nên check đang ở trạng thái pending. Cần giữ riêng các trạng thái để reviewer biết chính xác bước nào đã hoàn tất.

### 4.6. Kết quả quay về pull request

SCM integration cập nhật check/status trên commit hoặc pull request, thường kèm tóm tắt, trạng thái gate và liên kết tới dashboard. Tùy tích hợp, kết quả có thể xuất hiện dưới dạng commit status, required check, nhận xét tổng hợp hoặc issue gắn vào dòng mã.

Khi gate không đạt, lập trình viên mở báo cáo, xử lý issue hoặc bổ sung kiểm thử, rồi push commit mới. CI chạy lại trên revision mới và tạo analysis mới. Kết quả của commit trước vẫn cần được giữ để truy vết, nhưng check bắt buộc trên pull request phải phản ánh revision mới nhất theo cơ chế của SCM.

## 5. Định danh và hợp đồng dữ liệu cần nhất quán

Nhiều lỗi tích hợp bắt nguồn từ việc các thành phần không thống nhất revision hoặc metadata. Một payload phân tích cần đủ thông tin để trả lời: kết quả thuộc dự án nào, mã nào, nhánh nào, pull request nào và được tạo bởi cấu hình nào?

| Trường dữ liệu | Ý nghĩa | Vì sao cần |
| --- | --- | --- |
| Project key/ID | Định danh dự án trong nền tảng phân tích. | Tránh ghi kết quả vào nhầm dự án. |
| Commit SHA | Revision chính xác được phân tích. | Liên kết issue và metrics với nội dung mã cụ thể. |
| Branch name | Nhánh chứa thay đổi. | Hiển thị và theo dõi kết quả theo nhánh. |
| Pull request ID | Định danh yêu cầu tích hợp. | Gắn check và nhận xét đúng pull request. |
| Base revision/branch | Mốc so sánh thay đổi. | Xác định mã mới và tính diff. |
| Analysis/task ID | Định danh lần phân tích. | Theo dõi trạng thái xử lý và tra cứu log. |
| Scanner/tool version | Phiên bản thành phần tạo payload. | Điều tra khác biệt giữa các lần chạy. |
| Profile/rule configuration | Bộ quy tắc và tham số áp dụng. | Giải thích vì sao issue được phát hiện hoặc thay đổi. |
| Coverage report reference | Đường dẫn hoặc artifact chứa báo cáo. | Xác minh coverage gắn với đúng source và commit. |

Không phải công cụ nào cũng yêu cầu tất cả trường theo cùng tên. Hãy sử dụng schema và biến môi trường chính thức của tích hợp đang triển khai. Nguyên tắc chung là không tự suy ra pull request hoặc baseline từ chuỗi tên nhánh khi nền tảng có metadata chính thức.

## 6. Phân biệt các trạng thái trong pipeline

Một trong những điểm dễ gây nhầm lẫn nhất là có nhiều trạng thái độc lập cùng tồn tại. CI job, analysis task và quality gate mô tả các giai đoạn khác nhau.

| Đối tượng trạng thái | Ví dụ trạng thái | Ý nghĩa |
| --- | --- | --- |
| CI pipeline/job | queued, running, success, failed, canceled | Runner và các bước build/test/scanner đang ở đâu. |
| Analysis task | pending, processing, completed, failed | Máy chủ đã nhận và xử lý dữ liệu phân tích đến đâu. |
| Quality gate | OK, ERROR hoặc trạng thái tương đương | Kết quả có đáp ứng điều kiện chất lượng hay không. |
| SCM check | pending, in progress, success, failure | Trạng thái được hiển thị cho reviewer và có thể được dùng làm required check. |

Tên trạng thái thực tế thay đổi theo nền tảng. Bảng trên mô tả ý nghĩa logic, không phải bộ enum bắt buộc.

Ví dụ:

- CI build/test thất bại: pipeline có thể dừng trước khi scanner gửi dữ liệu; không có gate result mới.
- CI thành công và scanner upload thành công: analysis task có thể vẫn pending hoặc processing.
- Analysis completed: issue và metrics đã được tạo; gate evaluator có thể trả OK hoặc ERROR.
- Gate ERROR: pipeline kỹ thuật có thể đã chạy xong, nhưng required check của pull request vẫn thất bại theo chính sách.
- SCM callback bị lỗi: gate đã có kết quả trên dashboard nhưng pull request chưa nhận được trạng thái mới.

Vì vậy, khi nói “CI xanh”, cần xác định đang nói về pipeline, analysis hay gate. Chỉ trạng thái gate mới trả lời trực tiếp liệu các điều kiện chất lượng đã cấu hình có đạt hay không.

### Máy trạng thái khái niệm

```mermaid
stateDiagram-v2
    [*] --> CI_Queued
    CI_Queued --> CI_Running
    CI_Running --> CI_Failed
    CI_Running --> Analysis_Submitted
    Analysis_Submitted --> Analysis_Processing
    Analysis_Processing --> Analysis_Failed
    Analysis_Processing --> Analysis_Completed
    Analysis_Completed --> Gate_OK
    Analysis_Completed --> Gate_Error
    Gate_OK --> SCM_Success
    Gate_Error --> SCM_Failure
    CI_Failed --> SCM_Failure
    Analysis_Failed --> SCM_Failure
```

Sơ đồ rút gọn luồng trạng thái thường gặp. Thực tế có thể có trạng thái retry, canceled, timeout hoặc lỗi callback. Hệ thống nên giữ nguyên nguyên nhân lỗi để người vận hành phân biệt lỗi hạ tầng với lỗi chất lượng.

## 7. Đồng bộ hay xử lý bất đồng bộ?

Có hai kiểu tích hợp thường gặp.

**Phân tích đồng bộ trong CI:** scanner chạy phân tích và trả kết quả trực tiếp trong job. Cách này đơn giản về luồng điều khiển và có thể làm job thất bại ngay khi điều kiện không đạt. Tuy nhiên, thời gian job phụ thuộc thời gian phân tích và khả năng mở rộng của runner.

**Gửi task và chờ xử lý bất đồng bộ:** scanner upload dữ liệu rồi kết thúc; analysis service xếp hàng xử lý, cập nhật task status và gửi kết quả qua webhook hoặc cho CI/SCM integration truy vấn. Cách này giúp tách tải phân tích khỏi runner và mở rộng máy chủ độc lập. Đổi lại, tích hợp phải xử lý pending, timeout, retry và callback trễ.

Trong mô hình bất đồng bộ, pipeline cần có bước chờ kết quả gate hoặc một cơ chế required check được cập nhật khi task hoàn tất. Không được coi việc gửi payload thành công là kết luận cuối cùng. Cần đặt timeout hợp lý, ghi lại task ID và cung cấp liên kết để điều tra khi task bị kẹt.

Webhook có thể được gửi nhiều lần hoặc đến trễ. Thành phần nhận callback nên kiểm tra chữ ký hoặc cơ chế xác thực, xác minh project/task/revision và xử lý idempotent để một sự kiện lặp không tạo ra nhiều trạng thái mâu thuẫn. Khi dùng polling, nên giới hạn tần suất và dừng khi task đã hoàn tất hoặc hết thời gian chờ.

## 8. Ví dụ pipeline và cấu hình tích hợp

Đoạn dưới đây là mô tả pipeline ở mức khái niệm, không phải cú pháp dùng trực tiếp cho GitHub Actions, GitLab CI, Jenkins hay một scanner cụ thể:

```yaml
pipeline:
  source:
    checkout: commit_sha_from_scm_event
    include_history: required_for_branch_analysis
    pull_request_metadata: from_scm_event

  validate:
    - install_locked_dependencies
    - build
    - run_tests_and_export_coverage

  inspect:
    - run_scanner:
        project: configured_project_key
        revision: current_commit_sha
        coverage_report: test_artifact_path
        source_and_test_scope: configured_scope
    - wait_for_analysis_task
    - read_quality_gate_result

  publish:
    - update_pull_request_check
    - link_analysis_dashboard
```

Trong triển khai thật, cần:

- Dùng đúng biến metadata do CI/SCM cung cấp để truyền commit, nhánh và pull request.
- Giữ scanner version và cách cấu hình nhất quán giữa các pipeline.
- Truyền đường dẫn coverage report sau khi test tạo thành công.
- Bảo vệ token phân tích bằng secret store của CI; giới hạn quyền và phạm vi sử dụng.
- Chờ analysis task và gate result nếu server xử lý bất đồng bộ.
- Gửi trạng thái về đúng commit/pull request và lưu task ID trong log.

Token phân tích thường chỉ cần quyền gửi dữ liệu hoặc đọc kết quả theo yêu cầu của tích hợp. Không ghi token vào file cấu hình được commit, log hoặc artifact công khai. Nên dùng biến secret, xoay vòng thông tin xác thực và giới hạn quyền của service account.

## 9. Bảo đảm độ tin cậy và khả năng vận hành

Kiến trúc chỉ hữu ích khi dữ liệu chính xác, các bước có thể quan sát và lỗi có thể được phục hồi.

### 9.1. Tính nhất quán của revision

Build, test, coverage và analysis phải cùng tham chiếu một commit. Nếu pipeline chạy test trên revision A nhưng scanner phân tích revision B, coverage có thể bị ánh xạ sai. Nên cố định checkout SHA ngay từ đầu và truyền cùng giá trị đó qua mọi job, kể cả khi pipeline có nhiều runner.

### 9.2. Artifact và thời hạn lưu trữ

Giữ test report, coverage report, scanner log và analysis task ID đủ lâu để điều tra lỗi. Artifact nên được gắn với pipeline run và revision. Khi dùng cache, không tái sử dụng báo cáo coverage của commit khác. Cache dependency có thể tăng tốc build, nhưng không được làm mất khả năng tái lập.

### 9.3. Retry và xử lý lỗi

Lỗi mạng khi upload hoặc callback có thể được retry; lỗi cú pháp mã hoặc gate không đạt cần được xử lý theo nội dung. Retry không nên tạo ra nhiều analysis trùng lặp không thể phân biệt. Dùng revision và task ID để đối chiếu, đồng thời tuân theo cơ chế idempotency của nền tảng.

### 9.4. Khả năng quan sát

Dashboard vận hành nên cho biết pipeline run, commit, scanner version, analysis task, thời gian xử lý, gate status và nguyên nhân lỗi. Log cần có đủ correlation ID để nối sự kiện từ CI tới analysis service và SCM callback. Tránh chỉ ghi một thông báo chung như “scan failed” mà không có task ID hoặc bước lỗi.

### 9.5. Quyền truy cập và bảo mật

Runner chỉ nên có quyền cần thiết để checkout mã, tải dependency và gửi kết quả. Analysis service và SCM integration cần dùng tài khoản riêng, quyền tối thiểu và kết nối được bảo vệ. Cấu hình không được làm lộ source hoặc dữ liệu nhạy cảm ra ngoài phạm vi được phép. Webhook cần xác thực nguồn gửi và giới hạn endpoint nhận.

### 9.6. Quản lý thay đổi rule và gate

Rule, quality profile và gate policy là một phần của cấu hình hệ thống. Thay đổi chúng có thể làm kết quả của cùng một commit khác đi. Nên quản lý quyền chỉnh sửa, ghi lại lịch sử thay đổi, review ngưỡng và thông báo cho nhóm. Khi cần so sánh xu hướng, hãy ghi nhận thay đổi cấu hình cùng thời điểm thay đổi số liệu.

## 10. Ví dụ điều tra một pull request chưa có kết luận

Một pull request thêm chức năng thanh toán. Build và test đã thành công, scanner log cho biết dữ liệu được gửi lên analysis service. Tuy nhiên, pull request vẫn hiển thị check đang chờ.

Có thể điều tra theo thứ tự:

1. **Xác minh CI:** job scanner có thực sự hoàn tất bước upload không? Lưu project key, commit SHA và analysis task ID.
2. **Xác minh task:** dashboard hoặc API trạng thái của nền tảng cho biết task đang pending, processing, completed hay failed?
3. **Nếu task đang xử lý:** xem thời gian xếp hàng, lỗi engine và giới hạn tài nguyên; không tạo thêm lần phân tích vô ích.
4. **Nếu task hoàn tất:** xem gate evaluator đã tạo kết quả chưa và điều kiện nào đạt hoặc không đạt.
5. **Nếu dashboard có kết quả nhưng pull request vẫn pending:** kiểm tra SCM integration, quyền token, pull request ID, commit SHA và webhook/callback.
6. **Nếu kết quả thuộc commit cũ:** xác minh pipeline đang phân tích revision nào và required check đang theo dõi revision nào.

Ví dụ này cho thấy cùng một biểu hiện “check chưa xong” có thể bắt nguồn từ nhiều lớp. Việc theo dõi task ID và commit SHA giúp khoanh vùng chính xác hơn.

## 11. Lỗi kiến trúc và tích hợp thường gặp

**Coverage report không được scanner đọc:** kiểm tra test runner có tạo report không, đường dẫn có đúng không, định dạng có được hỗ trợ không và artifact có sẵn trong job scanner không.

**Phân tích gắn nhầm pull request:** xác minh metadata từ sự kiện SCM, project key, pull request ID, branch và commit SHA. Tránh tự ghép ID từ tên nhánh nếu nền tảng đã cung cấp trường chính thức.

**Scanner báo thành công nhưng gate chưa có kết quả:** kiểm tra mô hình xử lý bất đồng bộ, analysis task ID, trạng thái server và bước chờ gate. Upload thành công chỉ xác nhận dữ liệu đã được gửi.

**Quality gate dùng sai baseline:** xác minh base branch hoặc new-code definition. Checkout thiếu lịch sử hoặc truyền sai nhánh đích có thể làm phạm vi mã mới không chính xác.

**Kết quả khác nhau giữa các lần chạy cùng mã:** so sánh scanner version, quality profile, rule parameters, gate policy, dependency và báo cáo coverage. Cùng commit nhưng cấu hình khác vẫn có thể tạo kết quả khác.

**Pull request không nhận trạng thái cuối:** kiểm tra token SCM, quyền cập nhật check, callback URL, webhook authentication và mapping commit/pull request.

**Job chạy quá lâu:** xem thời gian build/test, scanner, thời gian xếp hàng và xử lý server riêng biệt. Dùng cache có kiểm soát, chia pipeline hợp lý và theo dõi năng lực analysis service.

## 12. Checklist kiểm tra kiến trúc trước khi áp dụng bắt buộc

- [ ] Mỗi pipeline run được gắn với commit SHA và metadata pull request chính xác.
- [ ] Checkout có đủ lịch sử Git theo yêu cầu của phân tích nhánh và mã mới.
- [ ] Build và test chạy trên đúng revision đang được scanner phân tích.
- [ ] Coverage report được tạo, lưu và chuyển tới scanner đúng định dạng, đường dẫn.
- [ ] Source scope, test scope và các exclusion được xác nhận bằng kết quả scan.
- [ ] Scanner version, quality profile và gate policy được quản lý có kiểm soát.
- [ ] Analysis task ID được ghi lại và trạng thái xử lý có thể tra cứu.
- [ ] CI status, analysis status và quality gate status được hiển thị riêng, dễ hiểu.
- [ ] Kết quả gate được gắn vào đúng commit hoặc pull request.
- [ ] Token, webhook và service account dùng quyền tối thiểu, không lộ trong log hoặc repository.
- [ ] Retry, timeout, callback trễ và lỗi hạ tầng có cách xử lý rõ ràng.
- [ ] Log và artifact đủ để truy vết từ sự kiện SCM tới kết quả gate.

Khi các thành phần và hợp đồng dữ liệu được kết nối đúng, mỗi revision có thể đi qua một luồng có thể truy vết: CI tạo bằng chứng, scanner gửi dữ liệu, analysis engine tạo issue và metrics, quality gate đánh giá chính sách, rồi SCM hiển thị kết quả cho người review. Đây là nền tảng kỹ thuật để continuous inspection hoạt động ổn định trong commit, pull request và CI.
