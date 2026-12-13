# Liên kết kết quả với đúng commit, nhánh và lần chạy

Trong kiểm tra chất lượng mã liên tục, một kết quả phân tích chỉ có ý nghĩa khi biết chính xác nó được tạo từ mã nguồn nào và thuộc lần chạy CI nào. Nếu scanner phân tích commit cũ nhưng CI gắn trạng thái vào commit mới, hoặc một lần chạy lại ghi đè kết quả của lần chạy khác, pull request (PR) có thể hiển thị trạng thái sai. Nhóm cũng khó điều tra vì sao issue, coverage, duplication, complexity hoặc quality gate thay đổi.

Nguyên tắc nền tảng là **dùng commit SHA để nhận diện phiên bản mã bất biến, dùng tên nhánh và metadata PR để mô tả ngữ cảnh, và dùng ID lần chạy/tác vụ để truy vết quá trình xử lý**. Những thông tin này cần được truyền xuyên suốt từ checkout, build, test, scanner, artifact, server phân tích đến check trạng thái trên PR.

Trong module **Continuous Inspection Fundamentals**, pipeline cần bảo đảm mỗi kết quả chất lượng được gắn với đúng source revision, reference/target branch, baseline, profile và lần chạy. Nhờ đó, nhóm có thể phân biệt thay đổi do mã nguồn với thay đổi do cấu hình, tránh dùng kết quả cũ cho commit mới và đưa ra quyết định merge dựa trên bằng chứng chính xác.

## 1. Vì sao phải liên kết kết quả với đúng revision?

Một pipeline có thể tạo ra nhiều loại dữ liệu: build artifact, test report, coverage report, scanner analysis, server task và quality gate status. Mỗi dữ liệu có thể được tạo ở một job hoặc thời điểm khác nhau. Nếu không có định danh chung, hệ thống dễ ghép nhầm dữ liệu.

Ví dụ, PR có hai commit liên tiếp:

```text
Commit A: 7f3a91c  -- CI build/test/analysis bắt đầu
Commit B: c82d440  -- người phát triển push thêm thay đổi
```

Pipeline của commit A chạy chậm. Pipeline của commit B hoàn tất trước và quality gate đạt. Sau đó pipeline A mới hoàn tất. Nếu integration chỉ gắn kết quả theo tên nhánh `feature/payment`, trạng thái của A có thể ghi đè trạng thái mới hơn của B. PR khi đó hiển thị kết quả không đại diện cho source hiện tại.

Liên kết đúng revision giúp:

- Xác định commit nào đã được build và test.
- Bảo đảm coverage report thuộc đúng source được scanner phân tích.
- Gắn issue và measures với đúng branch/PR context.
- Chờ và đọc đúng analysis task trên server.
- Ngăn kết quả cũ ghi đè trạng thái mới.
- Tái hiện được một lần chạy khi điều tra lỗi hoặc audit.
- Phân biệt thay đổi source với thay đổi baseline, rule, profile hoặc scanner.

## 2. Các định danh cần phân biệt

Không nên dùng một mã duy nhất cho tất cả khái niệm. Mỗi định danh trả lời một câu hỏi khác nhau.

| Định danh | Trả lời câu hỏi | Đặc tính |
|---|---|---|
| Commit SHA | Mã nguồn chính xác nào được phân tích? | Định danh revision bất biến trong repository |
| Branch name | Revision thuộc dòng phát triển nào? | Tên có thể di chuyển khi có commit mới |
| PR/MR ID | Thay đổi đang được review ở yêu cầu nào? | Định danh yêu cầu review trong nền tảng SCM |
| Source/head SHA | Commit đầu nhánh PR là commit nào? | Thay đổi khi PR được cập nhật |
| Target/base SHA | PR đang hướng tới phiên bản nào của nhánh đích? | Có thể thay đổi khi nhánh đích cập nhật |
| Pipeline/run ID | Lần thực thi CI cụ thể nào tạo dữ liệu? | Duy nhất theo nền tảng hoặc project |
| Attempt/retry number | Đây là lần chạy lại thứ mấy của cùng workflow? | Phân biệt retry với lần chạy đầu |
| Job ID | Job cụ thể nào tạo artifact hoặc report? | Hữu ích khi pipeline có nhiều job |
| Analysis task ID | Server đang xử lý yêu cầu phân tích nào? | Dùng để truy vấn kết quả cuối cùng |
| Artifact ID/digest | Tệp đầu ra chính xác nào được chuyển giữa các job? | Giúp xác minh provenance và tính toàn vẹn |

Commit SHA là định danh chính cho source revision. Branch name và PR ID bổ sung ngữ cảnh. Run ID và task ID giúp truy vết thực thi. Không dùng branch name thay cho commit SHA vì tên nhánh có thể trỏ tới commit khác trong khi pipeline đang chạy.

### 2.1. Commit SHA và branch name không giống nhau

Một nhánh như `feature/payment` là con trỏ di chuyển. Khi có commit mới, cùng tên nhánh trỏ sang revision mới. Trong lúc pipeline chạy, nhánh có thể đã tiến thêm một hoặc nhiều commit.

Ví dụ:

```text
feature/payment -> 7f3a91c   (khi pipeline A checkout)
feature/payment -> c82d440   (sau khi push commit mới)
```

Pipeline A vẫn phải báo kết quả cho `7f3a91c`, không được đọc lại branch head rồi gắn kết quả A cho `c82d440`. Lúc khởi động, hãy chụp lại commit SHA đã checkout và truyền giá trị đó xuyên suốt job.

### 2.2. PR ID không thay thế source SHA

Một PR có thể chứa nhiều commit theo thời gian. PR ID cho biết yêu cầu review nào đang được cập nhật, nhưng không xác định chính xác phiên bản mã ở từng lần chạy.

Mỗi lần pipeline chạy cần ghi PR ID cùng source/head SHA và target/base SHA. Khi PR nhận commit mới, kết quả cũ vẫn thuộc PR đó nhưng không đại diện cho head mới.

### 2.3. Run ID và analysis task ID cũng khác nhau

Một pipeline run có thể có nhiều job, trong đó một job chạy scanner và tạo một analysis task. Một run có thể khởi chạy nhiều phân tích cho các module hoặc ngôn ngữ khác nhau. Ngược lại, một task có thể được server xử lý sau khi job scanner đã kết thúc.

Do đó, cần lưu quan hệ giữa run ID, job ID, analysis task ID và commit SHA. Không giả định run ID bằng task ID hoặc chỉ có một task cho mỗi pipeline.

## 3. Xác định đúng commit trong các loại pipeline

Giá trị SHA cần dùng phụ thuộc loại sự kiện CI và cách nền tảng checkout source. Với PR pipeline, source có thể được checkout trực tiếp từ head branch hoặc một merge ref tạm thời.

### 3.1. Push pipeline trên branch

Với sự kiện push, commit SHA của sự kiện thường là revision cần build, test và phân tích. Nên lấy SHA từ event/context của CI rồi xác minh `git rev-parse HEAD` khớp với SHA đó.

Không nên lấy branch head tại một thời điểm sau đó để thay thế SHA sự kiện. Nếu branch có push mới trong lúc pipeline chờ runner, branch head có thể đã thay đổi.

### 3.2. Pull request pipeline: head commit và merge commit

Một số nền tảng chạy PR pipeline trên head commit của nhánh nguồn. Nền tảng khác tạo merge ref hoặc merged-result commit để kiểm tra kết quả khi ghép source với target branch hiện tại.

Hai kiểu này trả lời hai câu hỏi khác nhau:

- **Head analysis:** chất lượng của phần mã ở commit nguồn PR.
- **Merge-result analysis:** build/test/analysis của trạng thái dự kiến sau khi ghép PR với target branch tại thời điểm chạy.

Nếu dùng merge commit tạm thời, cần lưu cả merge SHA, source/head SHA và target/base SHA. Khi hiển thị kết quả, ghi rõ check đang đánh giá head hay merge result. Không gắn task phân tích merge commit vào head SHA nếu hệ thống không hỗ trợ mapping đó.

### 3.3. Ví dụ với GitHub Actions

Trong workflow `pull_request`, `GITHUB_SHA` thường đại diện cho merge commit được tạo cho PR; head SHA thực của PR có thể lấy từ payload sự kiện. Cần kiểm tra event type và checkout ref trước khi quyết định SHA nào là analysis revision.

Ví dụ minh họa cách ghi metadata:

```yaml
steps:
  - name: Checkout event revision
    uses: actions/checkout@v4
    with:
      ref: ${{ github.sha }}
      fetch-depth: 0

  - name: Capture source identity
    shell: bash
    run: |
      echo "CHECKED_OUT_SHA=$(git rev-parse HEAD)" >> "$GITHUB_ENV"
      echo "EVENT_SHA=${GITHUB_SHA}" >> "$GITHUB_ENV"
      echo "PR_NUMBER=${{ github.event.pull_request.number }}" >> "$GITHUB_ENV"
      echo "PR_HEAD_SHA=${{ github.event.pull_request.head.sha }}" >> "$GITHUB_ENV"
      echo "PR_BASE_SHA=${{ github.event.pull_request.base.sha }}" >> "$GITHUB_ENV"
```

Đây là ví dụ cho GitHub Actions và cần điều chỉnh theo loại event. Nếu workflow chạy `push` thay vì `pull_request`, các trường `github.event.pull_request.*` không tồn tại. Hãy kiểm tra `CHECKED_OUT_SHA` có khớp revision dự kiến hay không.

### 3.4. Ví dụ với GitLab CI

GitLab cung cấp các biến như `CI_COMMIT_SHA`, `CI_COMMIT_REF_NAME`, `CI_PIPELINE_ID`, `CI_JOB_ID`, cùng metadata merge request khi chạy trong ngữ cảnh MR. Loại pipeline (branch, detached merge request hoặc merged results) ảnh hưởng revision được checkout.

Ví dụ ghi metadata dạng artifact:

```yaml
capture-analysis-context:
  script:
    - echo "checked_out_sha=$(git rev-parse HEAD)" > analysis-context.txt
    - echo "event_sha=$CI_COMMIT_SHA" >> analysis-context.txt
    - echo "branch=$CI_COMMIT_REF_NAME" >> analysis-context.txt
    - echo "pipeline_id=$CI_PIPELINE_ID" >> analysis-context.txt
    - echo "job_id=$CI_JOB_ID" >> analysis-context.txt
    - echo "mr_iid=${CI_MERGE_REQUEST_IID:-}" >> analysis-context.txt
    - echo "mr_source_branch=${CI_MERGE_REQUEST_SOURCE_BRANCH_NAME:-}" >> analysis-context.txt
    - echo "mr_target_branch=${CI_MERGE_REQUEST_TARGET_BRANCH_NAME:-}" >> analysis-context.txt
  artifacts:
    paths:
      - analysis-context.txt
```

Đây là ví dụ minh họa. Cần xác minh các biến có mặt trong loại pipeline cụ thể và không mặc định `CI_COMMIT_SHA` luôn là head SHA của source branch trong mọi chế độ MR.

## 4. Lưu metadata của target branch và baseline

Với PR, source SHA và target SHA đều quan trọng. Target branch có thể nhận commit mới trong khi PR đang mở. Khi đó merge base và phạm vi mã mới có thể thay đổi dù source SHA không đổi.

Metadata tối thiểu nên ghi:

- Repository/project key.
- Source branch và source/head SHA.
- Target branch và target/base SHA.
- Analysis revision thực tế đã checkout.
- Merge-result SHA nếu pipeline dùng merge ref.
- Merge base nếu công cụ hoặc quy trình cần lưu.
- New-code definition và reference branch được dùng.

### 4.1. Vì sao lưu target SHA?

Chỉ lưu tên target branch chưa đủ để tái hiện kết quả. `main` có thể đã tiến thêm commit sau khi pipeline bắt đầu. Lưu target SHA cho biết phiên bản nhánh đích được dùng khi tạo merge result hoặc tính diff.

### 4.2. Baseline có thể đổi giữa các lần chạy

Nếu reference branch cập nhật hoặc project đổi new-code definition, tập mã được xem là mới có thể thay đổi. Khi số issue mới, coverage hoặc duplication thay đổi mà source SHA giữ nguyên, hãy đối chiếu target SHA, merge base, reference branch và cấu hình baseline trước khi kết luận mã đã tốt lên hoặc xấu đi.

## 5. Liên kết build, test và coverage report với cùng commit

Scanner chỉ có thể đưa ra kết quả đáng tin nếu source, binary, test report và coverage report thuộc cùng revision hoặc có mapping được xác nhận.

Một pipeline nhiều job có thể tạo dữ liệu như sau:

```text
Pipeline run 5812
  commit: c82d440...
  branch: feature/payment
  PR: 142
  |
  +-- build job 9101
  |     -> artifact: app-build-c82d440
  |
  +-- unit-test job 9102
  |     -> coverage-unit-c82d440.xml
  |     -> junit-unit-c82d440.xml
  |
  +-- integration-test job 9103
        -> coverage-it-c82d440.xml
        -> junit-it-c82d440.xml
  |
  +-- aggregate/scanner job 9104
        -> merged-coverage-c82d440.xml
        -> analysis task: AQ-7781
```

Tên và ID ở đây chỉ là ví dụ. Điểm quan trọng là mỗi artifact cần gắn với commit và run tạo ra nó.

### 5.1. Kiểm tra metadata trước khi hợp nhất artifact

Trước khi merge coverage hoặc nhập report, bước aggregate nên xác minh:

- Tất cả artifact bắt buộc có mặt.
- Commit SHA trong metadata khớp analysis revision.
- Module và test suite được nhận diện đúng.
- Report không được lấy từ một pipeline run cũ.
- Source paths ánh xạ tới checkout hiện tại.
- Phiên bản công cụ và định nghĩa coverage tương thích.

Nếu một report thiếu metadata hoặc không khớp revision, nên dừng aggregate hoặc đánh dấu dữ liệu không đầy đủ theo chính sách. Không ghép report chỉ vì tên file giống nhau.

### 5.2. Đặt tên artifact có thể truy vết

Tên artifact có thể chứa project/module, commit prefix, run ID và loại report. Ví dụ:

```text
order-service-c82d440-run5812-unit-coverage.xml
order-service-c82d440-run5812-integration-coverage.xml
order-service-c82d440-run5812-test-results.xml
```

Tên tệp hỗ trợ quan sát nhưng không thay thế metadata bên trong. Tốt hơn là lưu manifest JSON/YAML cùng artifact với commit SHA đầy đủ, job ID, run ID, module, loại report và tool version. Không đưa token, password hoặc secret vào manifest.

## 6. Liên kết scanner với analysis task trên server

Trong nhiều hệ thống, scanner tạo gói phân tích và gửi lên server. Server xử lý bất đồng bộ, sau đó lưu measures/issues và tính quality gate. Pipeline cần liên kết phản hồi scanner với đúng task ID.

Luồng khái niệm:

```mermaid
sequenceDiagram
    participant CI as CI runner
    participant SC as Scanner
    participant SV as Analysis server
    participant SCM as PR status/checks
    CI->>CI: Checkout commit SHA
    CI->>SC: Source + build/test/coverage metadata
    SC->>SV: Submit analysis package
    SV-->>SC: Accepted + task ID
    SC-->>CI: Exit status + task ID
    CI->>SV: Wait/query using exact task ID
    SV-->>CI: Processing complete + gate result
    CI->>SCM: Publish result for exact commit/PR
```

Không nên chỉ kiểm tra scanner exit code rồi kết thúc pipeline nếu quality gate là điều kiện merge. Upload accepted chưa chắc server đã xử lý xong.

### 6.1. Lưu task ID cùng run và commit

Sau khi scanner trả task ID, ghi lại quan hệ:

```text
repository       = commerce/order-service
commit_sha       = c82d440...
source_branch    = feature/payment
target_branch    = main
pull_request     = 142
pipeline_run_id  = 5812
scanner_job_id   = 9104
analysis_task_id = AQ-7781
```

Đây là ví dụ manifest. Bước chờ kết quả phải truy vấn `AQ-7781` của run 5812, không truy vấn task mới nhất của project hoặc branch một cách mơ hồ.

### 6.2. Không lấy “latest analysis” thay cho task hiện tại

Nếu nhiều pipeline cùng phân tích một project, “latest analysis” có thể thuộc một commit khác hoặc một branch khác. Truy vấn kết quả mới nhất chỉ an toàn khi API có bộ lọc rõ theo project, branch, PR và revision, hoặc khi hệ thống đảm bảo chỉ một phân tích có thể chạy.

Ưu tiên task ID được trả về từ chính lần scanner submit. Nếu công cụ không cung cấp task ID, cần dùng cơ chế correlation chính thức như analysis ID, build ID hoặc commit-scoped status theo tài liệu sản phẩm.

## 7. Xử lý retry, rerun và pipeline đồng thời

Pipeline có thể chạy lại do lỗi runner, timeout hoặc người dùng chọn rerun. Nhiều lần chạy có thể cùng một commit nhưng có run ID và attempt khác nhau.

### 7.1. Phân biệt retry với commit mới

- **Retry cùng commit:** source SHA giữ nguyên; run ID/attempt thay đổi.
- **Commit mới:** source SHA thay đổi; phải tạo build/test/analysis mới cho revision mới.
- **Rerun một job:** một job được thực thi lại trong cùng workflow hoặc run context; artifact có thể được tạo lại.

Không gắn artifact từ retry vào một commit khác. Nếu retry tạo report mới, thay thế report cũ chỉ khi metadata xác nhận cùng revision và cùng phạm vi.

### 7.2. Idempotency và upload lặp

Khi runner mất kết nối sau khi server đã nhận gói phân tích, job có thể retry và gửi lại. Nếu integration không có cơ chế idempotency hoặc nhận diện task, có thể tạo nhiều task cho cùng source/run.

Hãy dùng request ID hoặc idempotency key nếu API hỗ trợ; nếu không, ghi lại mọi task ID và xác định task nào là kết quả được chọn. Không xóa lịch sử task để che upload lặp.

### 7.3. Hai pipeline của cùng PR chạy song song

Giả sử commit A và B của cùng PR được phân tích đồng thời. Pipeline B hoàn tất trước, pipeline A hoàn tất sau. Kết quả A vẫn phải gắn với A. Không cho phép một job cũ cập nhật check hoặc dashboard “latest head” như thể nó thuộc B.

Một số nền tảng SCM lưu check theo commit SHA nên mỗi kết quả tự gắn đúng revision. Nếu nhóm có một trạng thái tổng hợp ở cấp PR, trước khi cập nhật cần kiểm tra head SHA hiện tại có khớp SHA của kết quả không. Nếu không khớp, lưu kết quả vào revision cũ nhưng không dùng nó để đại diện cho head mới.

### 7.4. Tránh race condition khi cập nhật trạng thái

Một quy trình an toàn có thể:

1. Chụp source SHA và PR head SHA khi pipeline bắt đầu.
2. Lưu task ID và run/attempt ID.
3. Chờ đúng task hoàn tất.
4. Trước khi cập nhật trạng thái tổng hợp ở PR, đọc head SHA hiện tại.
5. Nếu head SHA đã đổi, không gắn kết quả cũ vào head mới.
6. Gắn check với commit SHA đã phân tích và giữ lịch sử run.

Không nên dùng thời điểm hoàn tất làm tiêu chí duy nhất để chọn kết quả mới nhất. Một task cũ có thể kết thúc muộn hơn task mới.

## 8. Xử lý stale result và trạng thái chưa xác định

**Stale result** là kết quả không còn đại diện cho revision hoặc ngữ cảnh hiện tại. Ví dụ:

- Coverage report của commit trước được dùng trong scanner job của commit mới.
- Quality gate của task cũ được hiển thị trên PR head mới.
- Pipeline của branch cũ ghi đè dashboard của branch mới.
- Server đang xử lý nhưng CI đã kết thúc và coi upload accepted là pass.
- Artifact từ retry trước được tải xuống do tên artifact không duy nhất.

### 8.1. Dấu hiệu nhận biết

- Commit SHA trong report khác `git rev-parse HEAD`.
- Task ID không thuộc run hiện tại.
- PR head SHA đã thay đổi sau thời điểm pipeline bắt đầu.
- Artifact có timestamp hoặc run ID cũ.
- Gate status được lấy từ branch/project khác.
- Scanner log cho biết không tìm thấy report rồi vẫn dùng dữ liệu cũ trong workspace.

### 8.2. Xử lý khi metadata không khớp

Nếu commit, branch, run hoặc task ID không khớp, không công bố kết quả như một lần phân tích hợp lệ cho revision hiện tại. Giữ log để điều tra, tạo lại report từ đúng source và chạy scanner mới. Nếu không thể xác định revision, đánh dấu trạng thái chưa xác định hoặc thất bại theo chính sách; không mặc định pass.

### 8.3. Dọn dữ liệu cũ

Workspace CI có thể được tái sử dụng. Trước khi tạo report, xóa hoặc ghi vào thư mục artifact riêng của run hiện tại để tránh scanner đọc file còn sót. Với cache, chỉ cache dependency hoặc dữ liệu có thể tái sử dụng an toàn; không dùng coverage report cũ như dữ liệu của commit mới.

## 9. Liên kết branch và project identity trong scanner

Scanner thường cần project key, branch name và PR metadata để server gắn kết quả đúng nơi. Tên thuộc tính và khả năng hỗ trợ phụ thuộc sản phẩm.

Những giá trị cần xác định:

- Project/repository key ổn định.
- Branch name chính xác, bao gồm prefix nếu hệ thống phân biệt.
- Pull request number/ID.
- Source branch và target branch.
- Commit SHA hoặc SCM revision mà scanner thực sự phân tích.
- New-code reference branch hoặc baseline.

Không tự tạo tên branch theo quy ước riêng nếu SCM đã cung cấp tên chính thức. Không truyền target branch vào trường source branch. Với fork PR, source repository có thể khác repository đích; cần lưu cả source repository identity và target repository identity nếu công cụ hỗ trợ.

### 9.1. Branch analysis và PR analysis

Branch analysis thường cập nhật kết quả của một branch dài hạn. PR analysis thường tạo kết quả gắn với một yêu cầu review và target branch. Một số hệ thống không lưu PR analysis như branch thông thường hoặc có quy tắc riêng cho PR decoration.

Hãy dùng mode được tích hợp chính thức. Nếu gửi PR metadata vào một branch analysis, kết quả có thể không xuất hiện ở PR; nếu gửi branch metadata không đúng, issue có thể được lưu vào nhánh sai.

### 9.2. Branch name không phải baseline SHA

Reference branch name cho biết nhánh dùng để xác định mã mới, còn commit SHA của nhánh đó cho biết trạng thái nền tại một thời điểm. Khi cần tái hiện phép so sánh, lưu cả tên nhánh và revision nền nếu công cụ cung cấp.

## 10. Liên kết quality gate với đúng PR check

Sau khi server xử lý xong analysis task, CI cần công bố quality gate cho đúng commit/PR. Việc này có hai phần: lấy đúng kết quả từ server và gửi trạng thái vào đúng đối tượng SCM.

### 10.1. Chọn đúng kết quả gate

Kết quả gate cần khớp:

- Project key.
- Analysis task ID.
- Commit SHA được phân tích.
- Branch hoặc PR ID.
- Baseline/profile có hiệu lực tại lần chạy.

Nếu task complete nhưng không có gate status, cần phân biệt lỗi xử lý server, gate chưa được cấu hình, quyền truy cập hoặc integration không đọc được kết quả. Không chuyển `unknown` thành `passed`.

### 10.2. Publish check theo commit

Nếu SCM hỗ trợ check/status gắn trực tiếp với commit SHA, hãy dùng SHA đã phân tích làm subject. Với PR summary, kiểm tra head SHA hiện tại trước khi cập nhật trạng thái tổng hợp.

Tên check nên thể hiện ý nghĩa, ví dụ `code-analysis` cho scanner completion và `quality-gate` cho kết quả chính sách. Điều này giúp reviewer phân biệt scanner chạy thành công với gate đạt.

### 10.3. Commit mới làm kết quả cũ hết hiệu lực như thế nào?

Khi PR nhận commit mới, check của commit cũ vẫn có thể tồn tại trong lịch sử nhưng không được xem là bằng chứng cho commit mới. Pipeline mới phải tạo build/test/analysis và gate status tương ứng. Merge protection cần yêu cầu các check của head hiện tại hoặc merge result hiện tại theo chính sách repository.

## 11. Bảo toàn provenance và tính toàn vẹn artifact

Provenance là thông tin cho biết artifact được tạo từ source, công cụ và quy trình nào. Với báo cáo chất lượng, provenance giúp xác nhận coverage/test report và analysis package không bị trộn hoặc thay thế.

Một manifest có thể chứa:

```json
{
  "repository": "commerce/order-service",
  "commit_sha": "c82d440-full-commit-sha",
  "source_branch": "feature/payment",
  "target_branch": "main",
  "pull_request_id": "142",
  "pipeline_run_id": "5812",
  "run_attempt": "2",
  "job_id": "9104",
  "artifact_type": "coverage-aggregate",
  "tool_version": "coverage-tool-version",
  "created_at": "2026-12-13T10:00:00Z"
}
```

Đây là cấu trúc minh họa. Giá trị thật cần lấy từ CI và công cụ, không điền thủ công bằng dữ liệu phỏng đoán.

### 11.1. Kiểm tra digest khi chuyển artifact

Với pipeline nhiều job hoặc môi trường không tin cậy hoàn toàn, có thể lưu SHA-256 của artifact và kiểm tra lại sau khi tải xuống. Digest không chứng minh nội dung đúng về mặt học thuật, nhưng giúp phát hiện file bị thay đổi ngoài dự kiến trong quá trình chuyển giao.

### 11.2. Không đưa secret vào metadata

Manifest và log không được chứa token scanner, access token SCM, mật khẩu, private key hoặc biến môi trường bí mật. Chỉ lưu định danh cần thiết và tham chiếu tới secret store nếu cần truy vết cấu hình.

### 11.3. Fork và mã từ bên ngoài

Với PR từ fork, không nên giả định pipeline có quyền truy cập secret của repository đích. Phải tuân theo chính sách bảo mật CI, tránh chạy mã không tin cậy với quyền ghi status hoặc quyền truy cập dữ liệu nhạy cảm vượt mức cần thiết. Có thể tách job build/test không có secret khỏi job publish status có quyền tối thiểu.

## 12. Ví dụ pipeline tổng hợp theo một revision

Ví dụ pseudocode dưới đây mô tả cách truyền identity xuyên qua các bước:

```yaml
steps:
  - name: Checkout
    run: checkout_event_revision

  - name: Capture identity
    run: |
      SOURCE_SHA = git rev-parse HEAD
      SOURCE_BRANCH = event.source_branch
      TARGET_BRANCH = event.target_branch
      PR_ID = event.pull_request_id
      RUN_ID = ci.pipeline_id
      ATTEMPT = ci.run_attempt
      write_context_manifest

  - name: Build and test
    run: build_and_test
    outputs:
      - build_artifact
      - test_reports
      - coverage_reports

  - name: Validate artifacts
    run: |
      assert_all_artifacts_match(SOURCE_SHA, RUN_ID)
      assert_source_paths_match_checkout

  - name: Run scanner
    run: submit_analysis(SOURCE_SHA, SOURCE_BRANCH, TARGET_BRANCH, PR_ID)
    outputs:
      - ANALYSIS_TASK_ID

  - name: Wait for analysis
    run: wait_for_task(ANALYSIS_TASK_ID)

  - name: Publish quality gate
    run: |
      result = get_gate_result(ANALYSIS_TASK_ID)
      assert result.commit_sha == SOURCE_SHA
      publish_check(commit=SOURCE_SHA, result=result)
```

Đây là pseudocode, không phải cú pháp chạy trực tiếp của một nền tảng CI. Cần dùng API, expression và cách truyền output chính thức của hệ thống đang triển khai.

## 13. Điều tra khi kết quả gắn sai commit hoặc branch

Khi PR hiển thị kết quả bất thường, nên kiểm tra theo thứ tự:

1. Xác nhận commit SHA mà pipeline nhận từ event.
2. Kiểm tra `git rev-parse HEAD` trong runner.
3. Đối chiếu source/head SHA, target/base SHA và merge SHA nếu có.
4. Kiểm tra branch name và PR/MR ID đã truyền cho scanner.
5. Xác minh build/test/coverage artifacts thuộc cùng run và commit.
6. Kiểm tra scanner log, task ID và project key.
7. Xác nhận server task được chờ và gate status lấy từ đúng task.
8. Kiểm tra PR head SHA hiện tại trước khi publish trạng thái tổng hợp.
9. Xem có pipeline retry hoặc pipeline cũ chạy đồng thời không.
10. Kiểm tra workspace có report cũ hoặc artifact bị tải nhầm không.

Không sửa issue status hoặc quality gate bằng tay để khớp với PR. Trước tiên phải xác định sai lệch nằm ở checkout, artifact, scanner metadata, server task hay bước publish.

## 14. Các lỗi thường gặp và cách khắc phục

| Dấu hiệu | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| PR mới hiển thị gate của commit cũ | Kết quả gắn theo branch/PR thay vì SHA hoặc job cũ ghi đè | So sánh task ID, commit SHA và PR head SHA |
| Scanner báo coverage thấp bất thường | Report thuộc commit khác hoặc source mapping sai | Kiểm tra manifest, report path và checkout SHA |
| Gate được publish trước khi server xử lý xong | CI coi upload accepted là complete | Chờ task ID đến trạng thái cuối |
| Kết quả xuất hiện trên branch sai | Branch/PR metadata truyền sai | Đối chiếu event payload và scanner properties |
| PR analysis không hiển thị | Dùng branch mode thay vì PR mode hoặc thiếu PR metadata | Kiểm tra cấu hình tích hợp SCM |
| Artifact bị lấy từ lần chạy trước | Tên artifact không duy nhất hoặc workspace còn dữ liệu cũ | Gắn run ID/SHA và kiểm tra manifest |
| Hai pipeline cùng PR ghi trạng thái lẫn nhau | Race condition khi publish PR summary | Gắn check theo SHA và xác minh current head trước update |
| Retry tạo nhiều analysis task | Upload lặp sau timeout | Ghi task ID, dùng idempotency nếu hỗ trợ |
| Shallow clone làm new code sai | Thiếu target ref hoặc merge base | Kiểm tra fetch depth và branch history |
| Gate pass nhưng build hiện tại fail | Gate lấy từ task/revision khác hoặc job chạy song song không đồng bộ | Kiểm tra commit SHA của từng check và merge policy |
| Không truy vết được ai tạo report | Thiếu run/job/artifact metadata | Bổ sung manifest và correlation IDs |

## 15. Checklist trước khi công bố kết quả phân tích

- [ ] Đã chụp commit SHA chính xác ngay sau checkout.
- [ ] Đã xác minh SHA trong runner khớp revision của event.
- [ ] Branch name được dùng như metadata, không thay thế commit SHA.
- [ ] PR/MR ID, source/head SHA và target/base SHA được lưu riêng.
- [ ] Nếu dùng merge result, đã lưu merge SHA và source/target SHA.
- [ ] Reference branch và baseline được xác định rõ.
- [ ] Run ID, attempt number và job ID được ghi nhận.
- [ ] Build artifact, test report và coverage report thuộc cùng commit/run.
- [ ] Artifact được xác minh metadata và source mapping trước khi aggregate.
- [ ] Scanner submit result trả task/correlation ID được lưu lại.
- [ ] CI chờ đúng analysis task đến trạng thái cuối.
- [ ] Quality gate được lấy từ đúng project, branch/PR, task và commit.
- [ ] Trước khi cập nhật PR summary, đã kiểm tra head SHA hiện tại.
- [ ] Pipeline cũ không ghi đè trạng thái đại diện cho commit mới.
- [ ] Retry/rerun được phân biệt với commit mới và không trộn artifact.
- [ ] Workspace không sử dụng report cũ hoặc cache sai revision.
- [ ] Manifest không chứa token, password hoặc secret.
- [ ] Trạng thái pending/unknown/failed không bị coi là pass.

## 16. Thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa |
|---|---|
| Commit SHA | Định danh revision mã nguồn cụ thể |
| Branch name | Tên nhánh phát triển, có thể trỏ tới commit mới theo thời gian |
| Source/head SHA | Commit đầu nhánh nguồn của PR |
| Target/base SHA | Commit nhánh đích tại thời điểm xác định |
| Merge commit/ref | Revision tạm hoặc kết quả ghép source với target để kiểm tra |
| PR/MR ID | Định danh yêu cầu review trên nền tảng SCM |
| Pipeline/run ID | Định danh lần chạy CI |
| Run attempt | Số lần retry/rerun của workflow hoặc pipeline |
| Job ID | Định danh job cụ thể trong pipeline |
| Analysis task ID | Định danh tác vụ phân tích được server tiếp nhận |
| Artifact provenance | Metadata truy vết source, công cụ và lần chạy tạo artifact |
| Stale result | Kết quả cũ không còn đại diện cho revision/ngữ cảnh hiện tại |
| Idempotency | Khả năng lặp lại thao tác mà không tạo tác động trùng ngoài ý muốn |
| Correlation ID | Mã liên kết các bước của cùng một quy trình |
| Baseline | Mốc dùng để xác định phần mã mới và phạm vi so sánh |

Liên kết kết quả với đúng commit, nhánh và lần chạy là điều kiện để continuous inspection đáng tin cậy. Commit SHA xác định mã nguồn; branch và PR metadata xác định ngữ cảnh; run/job/task ID truy vết quá trình; manifest gắn report và artifact với cùng revision. Khi CI xác minh metadata trước khi hợp nhất, chờ đúng task server, xử lý retry và pipeline đồng thời, rồi publish check theo đúng commit, nhóm tránh được stale result và có thể dùng quality gate làm bằng chứng chính xác cho quyết định review và merge.
