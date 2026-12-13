# Không dùng kết quả của commit cũ để kết luận cho thay đổi mới

Trong quy trình kiểm tra chất lượng mã liên tục, mỗi kết quả build, test, coverage, scanner và quality gate chỉ chứng minh điều gì đã được kiểm tra ở một phiên bản mã và cấu hình cụ thể. Khi pull request (PR) nhận thêm commit, phiên bản được review đã thay đổi. Kết quả của commit trước vẫn có giá trị lịch sử, nhưng không tự động chứng minh commit mới build được, test đạt hoặc quality gate đã pass.

Nguyên tắc cần giữ là **trạng thái kiểm tra phải gắn với đúng commit đang được xem xét**. Khi PR có commit mới, CI phải tạo hoặc xác nhận lại các kết quả bắt buộc cho revision mới. Có thể tái sử dụng cache hoặc artifact chỉ khi hệ thống chứng minh đầu vào hoàn toàn tương thích và vẫn tạo được bằng chứng gắn với revision hiện tại; không được lấy trạng thái pass cũ rồi gắn sang commit mới chỉ vì nó thuộc cùng PR hoặc cùng tên nhánh.

Trong module **Continuous Inspection Fundamentals**, nguyên tắc này bảo vệ độ tin cậy của rule, quality profile, quality gate và các measures như coverage, duplication, complexity. Nó giúp reviewer biết chính xác thay đổi nào đã được kiểm tra, ngăn kết quả cũ làm PR xanh sai và giữ cho quyết định merge dựa trên bằng chứng của source revision hiện tại.

## 1. Kết quả kiểm tra luôn gắn với một phiên bản mã

Một lần chạy CI thường tạo ra nhiều kết quả:

- Build output và artifact đã biên dịch.
- Unit test, integration test và test report.
- Coverage report và execution data.
- Kết quả scanner, issue và measures.
- Analysis task trên server.
- Quality gate status và trạng thái check trên PR.

Những kết quả này chỉ có thể được diễn giải khi biết source revision, branch/PR context, cấu hình và lần chạy tạo ra chúng. Một kết quả pass không phải là nhãn chung cho toàn bộ PR trong suốt vòng đời của nó.

### 1.1. Ví dụ PR nhận thêm commit

Giả sử PR `#142` có hai lần cập nhật:

```text
Lần chạy A
  PR: #142
  commit: 7f3a91c
  build: PASS
  tests: PASS
  scanner: COMPLETE
  quality gate: PASS

Sau đó người phát triển push commit mới

Lần chạy B
  PR: #142
  commit: c82d440
  build: PENDING
  tests: PENDING
  scanner: PENDING
  quality gate: PENDING
```

Kết quả của `7f3a91c` chứng minh revision A đã đạt các check tại thời điểm chạy. Nó không chứng minh `c82d440` đạt các check đó. PR vẫn là `#142`, nhưng head SHA đã đổi.

Nếu commit mới sửa logic thanh toán, thêm nhánh điều kiện hoặc thay đổi dependency, test cũ không thể xác nhận hành vi mới. Ngay cả khi commit mới chỉ thay đổi một file nhỏ, nhóm vẫn cần áp dụng chính sách kiểm tra cho revision mới.

### 1.2. Cùng PR không có nghĩa cùng source

PR ID là định danh yêu cầu review. Trong suốt vòng đời PR, nó có thể chứa nhiều commit, được rebase, merge target branch hoặc force-push. Vì vậy:

- PR ID xác định luồng review.
- Commit SHA xác định source revision.
- Pipeline/run ID xác định lần thực thi.
- Analysis task ID xác định tác vụ server xử lý.

Không dùng PR ID hoặc branch name thay cho commit SHA khi quyết định kết quả nào được phép đại diện cho source hiện tại.

## 2. Phân biệt commit cũ, commit mới và rerun

Không phải mọi lần chạy mới đều có source mới. Cần phân biệt ba trường hợp:

| Trường hợp | Source SHA | Run/attempt | Cách hiểu |
|---|---|---|---|
| Push commit mới | Thay đổi | Thường có run mới | Cần kiểm tra revision mới |
| Rerun cùng commit | Giữ nguyên | Thay đổi | Có thể tạo bằng chứng mới cho cùng source, nhưng phải lưu run/attempt mới |
| Retry một job | Có thể giữ nguyên | Job attempt thay đổi | Chỉ dùng artifact phù hợp với cùng revision và cùng phạm vi |

### 2.1. Commit mới

Khi source SHA thay đổi, build/test/analysis trước đó không còn mặc nhiên là kết quả của revision hiện tại. Pipeline mới phải checkout đúng SHA, tạo hoặc xác minh các đầu vào và chạy các check bắt buộc.

### 2.2. Rerun cùng commit

Nếu source SHA không đổi và cấu hình, dependency, môi trường cùng các đầu vào liên quan cũng không đổi, kết quả của lần chạy trước có thể hữu ích để so sánh. Tuy nhiên, nếu rerun được yêu cầu để xác minh lại do runner lỗi, server gián đoạn hoặc dữ liệu thiếu, cần thực hiện lại bước bị ảnh hưởng và lưu run/task ID mới.

Rerun cùng SHA không tự động làm kết quả cũ trở thành kết quả của lần chạy mới. Hãy ghi rõ check đang tham chiếu đến run nào và vì sao được tái sử dụng.

### 2.3. Retry một job

Retry có thể tạo lại artifact hoặc report. Trước khi dùng, kiểm tra commit SHA, run ID, attempt, job ID, module và loại report. Không ghép report từ attempt cũ và mới nếu chưa xác nhận chúng thuộc cùng source và cùng cách đo.

## 3. Vì sao commit mới cần được kiểm tra lại?

Một commit mới có thể ảnh hưởng tới nhiều phần của pipeline, kể cả khi diff nhỏ.

### 3.1. Build output có thể thay đổi

Thay đổi source, dependency, compiler option, generated source hoặc build configuration có thể làm bytecode và artifact thay đổi. Artifact cũ không chứng minh commit mới biên dịch thành công.

### 3.2. Test behavior có thể thay đổi

Một dòng điều kiện mới có thể tạo nhánh chưa được kiểm thử. Thay đổi hàm dùng chung có thể ảnh hưởng module khác. Test pass trên commit trước không xác nhận test pass trên commit sau.

### 3.3. Coverage report phải phản ánh source mới

Coverage report chứa thông tin về file, dòng, nhánh và dữ liệu thực thi. Nếu source thay đổi, mapping giữa report và mã có thể không còn khớp. Dùng report cũ có thể tạo tỷ lệ coverage sai hoặc làm scanner bỏ qua dữ liệu không tương thích.

### 3.4. Scanner findings và measures có thể thay đổi

Commit mới có thể thêm issue, sửa issue, thay đổi complexity, duplication hoặc vị trí mã. Scanner cần phân tích revision mới theo profile/rule và baseline phù hợp.

### 3.5. Quality gate cần đánh giá đúng task

Quality gate được tính từ kết quả phân tích cụ thể. Nếu lấy gate của analysis task cũ, PR có thể hiển thị pass dù task mới chưa hoàn tất hoặc chưa được chạy.

## 4. Gắn check với commit SHA thay vì chỉ với nhánh

Branch name là con trỏ di chuyển. Ví dụ, `feature/payment` hôm nay trỏ tới `7f3a91c`, sau khi push lại trỏ tới `c82d440`. Một pipeline cũ có thể hoàn tất sau pipeline mới. Nếu cập nhật trạng thái chỉ theo tên nhánh, kết quả cũ có thể ghi đè kết quả mới.

### 4.1. Check theo revision

Nếu nền tảng SCM hỗ trợ check/status gắn với commit SHA, hãy publish kết quả cho SHA mà pipeline thực sự checkout và phân tích. Khi PR có head SHA mới, các check bắt buộc phải hiện diện cho SHA mới.

### 4.2. Kiểm tra head SHA trước khi cập nhật PR summary

Một số integration đăng trạng thái tổng hợp ở cấp PR. Trước khi cập nhật, cần đọc head SHA hiện tại của PR và so sánh với SHA của kết quả:

```text
analysis_result.commit_sha = 7f3a91c
current_pr.head_sha         = c82d440

Nếu hai giá trị khác nhau:
  - lưu kết quả cho commit 7f3a91c trong lịch sử;
  - không dùng nó làm trạng thái của head c82d440;
  - chờ hoặc khởi chạy phân tích cho c82d440.
```

Đây là logic khái niệm. Khi triển khai, dùng API chính thức của SCM để đọc head SHA và cập nhật check gắn với đúng revision.

### 4.3. Required status checks

Branch protection hoặc merge rules nên yêu cầu các check bắt buộc của head/merge result hiện tại theo chính sách repository. Không nên coi một check xanh của commit cũ là đủ chỉ vì nó nằm trong cùng PR.

## 5. PR pipeline có thể phân tích head commit hoặc merge result

Một số nền tảng chạy pipeline trên source/head commit; nền tảng khác tạo merge ref hoặc merged-result commit kết hợp PR với target branch tại thời điểm chạy.

Hai cách có ý nghĩa khác nhau:

- **Head analysis:** kiểm tra source revision của PR.
- **Merge-result analysis:** kiểm tra trạng thái dự kiến sau khi ghép source với target branch.

Nếu dùng merge result, phải lưu cả source/head SHA, target/base SHA và merge SHA. Khi target branch cập nhật, merge result có thể thay đổi dù source branch không có commit mới. Kết quả của merge result cũ không tự động áp dụng cho merge result mới.

### 5.1. Target branch cập nhật khi PR đang mở

Giả sử PR head vẫn là `c82d440`, nhưng `main` nhận thêm commit `e51b702`. Nếu CI tạo merge result mới, SHA merge và nội dung được kiểm tra có thể khác lần trước. Nhóm cần chạy lại các check mà chính sách yêu cầu trên merge result mới.

### 5.2. Rebase và force-push

Rebase hoặc force-push có thể tạo commit SHA mới dù thay đổi logic tương tự. Kết quả cũ vẫn thuộc revision trước. Sau khi lịch sử được viết lại, CI cần kiểm tra revision mới và không gắn kết quả cũ vào SHA mới chỉ vì diff nhìn có vẻ tương tự.

## 6. Không tái sử dụng test report và coverage report một cách mù quáng

Test result và coverage report là artifact phụ thuộc vào đầu vào cụ thể. Nếu report được tạo từ commit A rồi dùng cho scanner của commit B, kết quả có thể không chính xác.

Trước khi tái sử dụng artifact, xác minh:

- Source SHA và tree content tương ứng.
- Build configuration và dependency lock state.
- Compiler/JDK và phiên bản công cụ coverage.
- Test suite, test configuration và môi trường liên quan.
- Source path mapping và module scope.
- Baseline/new-code definition nếu report được dùng cho measures trên mã mới.
- Artifact provenance, run ID và attempt.

Nếu không thể chứng minh tính tương thích, tạo report mới cho commit hiện tại.

### 6.1. Cache dependency khác với kết quả kiểm thử

Có thể tái sử dụng dependency cache hoặc build cache khi cơ chế cache dựa trên input và key phù hợp. Ví dụ, Gradle build cache có thể tái sử dụng output task nếu input/output được khai báo chính xác và cache key đại diện đầy đủ các đầu vào.

Điều này khác với việc copy trạng thái `tests: PASS` hoặc `quality-gate: PASS` từ commit cũ. Cache có thể giúp thực thi nhanh hơn; bằng chứng cuối cùng vẫn phải được xác định cho revision hiện tại và pipeline phải chứng minh task output tương thích.

### 6.2. Report còn sót trong workspace

Runner có thể tái sử dụng workspace. Nếu report của commit trước vẫn nằm trong `build/reports`, scanner có thể đọc nhầm khi report mới không được tạo. Nên:

- Ghi report trong output directory được quản lý bởi build tool.
- Khai báo input/output task đúng.
- Dọn hoặc cô lập report trước khi tạo dữ liệu mới khi cần.
- Kiểm tra timestamp, run metadata và commit SHA.
- Dừng pipeline nếu report bắt buộc thiếu hoặc không khớp.

Không coi sự tồn tại của file là bằng chứng file thuộc lần chạy hiện tại.

## 7. Scanner và quality gate phải dùng đúng analysis task

Trong nhiều nền tảng, scanner gửi gói phân tích lên server và nhận task ID. Server xử lý bất đồng bộ rồi mới tính issue, measures và quality gate.

Pipeline cần lưu mối liên hệ:

```text
commit SHA -> pipeline run -> scanner job -> analysis task -> gate result
```

Ví dụ:

```text
Commit B: c82d440
Pipeline run: 5812
Scanner job: 9104
Analysis task: AQ-7781
Gate result: FAILED
```

Khi truy vấn gate, dùng task ID được trả về từ lần scanner submit cho commit B. Không truy vấn “latest analysis” theo project một cách mơ hồ vì một branch hoặc pipeline khác có thể đã tạo task mới hơn.

### 7.1. Upload accepted không phải gate passed

Scanner có thể kết thúc sau khi server tiếp nhận yêu cầu. CI cần chờ task đúng đến trạng thái cuối, sau đó lấy gate result. Nếu server vẫn xử lý, trạng thái phải là pending. Nếu không có kết quả, giữ unknown/failed theo chính sách; không tự chuyển thành pass.

### 7.2. Task cũ hoàn tất muộn

Pipeline A cho commit cũ có thể chạy lâu hơn pipeline B cho commit mới. Khi A hoàn tất sau B, integration không được dùng thời điểm hoàn tất để quyết định A là kết quả mới nhất. Phải so sánh commit SHA và run/task identity.

### 7.3. Một PR có nhiều analysis task

PR có thể có task riêng cho nhiều module, branch mode, PR mode hoặc lần retry. Cần xác định task nào thuộc revision và phạm vi bắt buộc. Nếu quality gate tổng hợp nhiều module, chỉ publish pass khi tất cả task bắt buộc đã hoàn tất và kết quả được liên kết đúng.

## 8. Xử lý pipeline chạy đồng thời và race condition

Race condition có thể xảy ra khi nhiều pipeline cùng cập nhật trạng thái của một PR hoặc cùng ghi artifact vào workspace dùng chung.

Ví dụ:

```mermaid
sequenceDiagram
    participant PR as Pull Request
    participant A as Pipeline commit A
    participant B as Pipeline commit B
    participant SCM as SCM checks
    PR->>A: Push commit A
    PR->>B: Push commit B
    B->>SCM: Publish checks for B (PASS)
    A->>SCM: Publish late result for A (FAIL)
    Note over SCM: Check A phải gắn với SHA A,
    Note over SCM: không được ghi đè trạng thái head B
```

### 8.1. Cô lập workspace và artifact

Mỗi run nên có workspace hoặc output path riêng khi pipeline chạy song song. Artifact name nên bao gồm commit prefix, run ID hoặc attempt để tránh job tải nhầm file của lần chạy khác.

### 8.2. Kiểm tra trước khi publish

Trước khi ghi PR summary hoặc trạng thái tổng hợp:

1. Đọc commit SHA đã được phân tích.
2. Đọc head SHA hiện tại của PR.
3. Nếu không khớp, không gắn kết quả cũ vào head hiện tại.
4. Publish check vào đúng SHA nếu nền tảng cho phép.
5. Giữ lịch sử task cũ để audit.

### 8.3. Hủy pipeline cũ khi có commit mới

Một số nền tảng cho phép tự động cancel pipeline cũ khi có push mới vào cùng branch/PR. Đây là cách giảm tài nguyên và hạn chế cập nhật muộn. Tuy nhiên, cancel không thay thế việc gắn check theo SHA: pipeline cũ có thể đã gửi task lên server trước khi bị hủy.

Nếu task server vẫn tiếp tục, không để callback hoặc polling của task cũ cập nhật PR head mới. Dùng correlation ID và kiểm tra SHA trước khi publish.

## 9. Ví dụ cấu hình GitHub Actions

Ví dụ đơn giản dưới đây minh họa việc chạy các check trên sự kiện PR và lưu source SHA trong output. Cần điều chỉnh theo loại PR workflow và cách scanner tích hợp:

```yaml
name: code-quality

on:
  pull_request:
    branches: [main]

concurrency:
  group: quality-pr-${{ github.event.pull_request.number }}
  cancel-in-progress: true

jobs:
  quality:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout event revision
        uses: actions/checkout@v4
        with:
          ref: ${{ github.sha }}
          fetch-depth: 0

      - name: Capture revision
        id: revision
        shell: bash
        run: |
          echo "checked_out_sha=$(git rev-parse HEAD)" >> "$GITHUB_OUTPUT"
          echo "event_sha=${GITHUB_SHA}" >> "$GITHUB_OUTPUT"
          echo "head_sha=${{ github.event.pull_request.head.sha }}" >> "$GITHUB_OUTPUT"

      - name: Build and test current revision
        run: ./gradlew clean test

      - name: Generate current coverage report
        run: ./gradlew jacocoTestReport

      - name: Run analysis for current revision
        run: ./gradlew sonar
```

Đây là ví dụ minh họa, không phải workflow hoàn chỉnh cho mọi SonarScanner/PR mode. Nếu gọi `sonar` cần bảo đảm task graph đã phụ thuộc vào test và report; không nên chạy `clean test`, `jacocoTestReport` và `sonar` với cấu hình làm mất report giữa các bước. Với PR merge ref, cần hiểu `github.sha` là revision nào và lưu cả PR head SHA để phân biệt.

`cancel-in-progress` giúp hủy run cũ của cùng nhóm concurrency, nhưng task đã gửi lên server vẫn có thể hoàn tất. Integration phải tiếp tục bảo vệ bằng commit SHA và task ID.

## 10. Ví dụ với GitLab CI

GitLab có thể dùng `workflow:auto_cancel` hoặc `interruptible` để dừng pipeline cũ theo cấu hình dự án. Dù vậy, mỗi job vẫn cần lưu `CI_COMMIT_SHA`, `CI_PIPELINE_ID`, `CI_JOB_ID` và metadata MR khi có.

```yaml
workflow:
  auto_cancel:
    on_new_commit: interruptible

quality:
  interruptible: true
  script:
    - test "$(git rev-parse HEAD)" = "$CI_COMMIT_SHA"
    - ./gradlew clean test jacocoTestReport sonar
  artifacts:
    when: always
    paths:
      - build/reports/jacoco/
    expire_in: 7 days
```

Đây là ví dụ cấu hình cần đối chiếu với phiên bản GitLab và loại pipeline đang dùng. Với multi-project Gradle, report có thể nằm trong thư mục build của từng subproject. `when: always` chỉ lưu artifact sau job; nó không làm report hợp lệ nếu task tạo report chưa chạy hoặc thất bại.

## 11. Khi nào có thể tái sử dụng kết quả?

Nguyên tắc mặc định là không dùng kết quả của commit cũ để kết luận cho commit mới. Một số hệ thống có thể tái sử dụng task output hoặc cache theo input, nhưng phải đáp ứng điều kiện chặt chẽ.

Có thể cân nhắc tái sử dụng một output kỹ thuật nếu:

- Công cụ cache dùng key dựa trên đầy đủ source inputs và build configuration.
- Dependency, compiler, JDK, plugin và môi trường liên quan khớp.
- Output được xác minh bằng provenance/digest và ánh xạ đúng source.
- Task được công cụ đánh dấu up-to-date hoặc cache hit theo cơ chế được hỗ trợ.
- Pipeline vẫn tạo check/result gắn với revision hiện tại theo cách chính thức.

Không tái sử dụng trạng thái pass/fail cũ chỉ vì hai commit có vẻ tương tự, cùng branch, cùng PR hoặc cùng danh sách file thay đổi.

### 11.1. Trường hợp chỉ thay đổi tài liệu

Nhóm có thể có chính sách bỏ qua một số job nặng khi commit chỉ thay đổi tài liệu. Đây là quyết định tối ưu pipeline, không phải lấy kết quả cũ rồi giả vờ đã chạy. Nếu skip được cho phép, check phải hiển thị rõ `skipped` hoặc trạng thái tương ứng và merge policy phải quy định cách xử lý. Với check bắt buộc, chỉ skip khi chính sách repository cho phép và điều kiện skip được xác minh tự động.

### 11.2. Trường hợp commit chỉ thay đổi comment hoặc formatting

Diff nhỏ không tự chứng minh không ảnh hưởng. Formatting có thể thay đổi source mapping, annotation hoặc generated code; comment có thể ảnh hưởng cấu hình nếu nằm trong file đặc biệt. Dùng path filter hoặc rule skip cần được kiểm soát, review và kiểm tra đúng phạm vi.

## 12. Baseline và profile cũng phải được xem xét

Ngay cả khi source SHA không đổi, kết quả có thể thay đổi do target branch, reference branch, new-code definition, quality profile, rule parameters hoặc analyzer version thay đổi.

Khi so sánh hai kết quả, cần đối chiếu:

- Source/head SHA.
- Target/base SHA và merge SHA nếu có.
- Reference branch và merge base.
- Project version/new-code definition.
- Quality profile và rule revision.
- Scanner/analyzer/plugin version.
- Exclusions và source scope.
- Coverage/test report và build configuration.

Nếu baseline hoặc profile thay đổi, cần chạy phân tích theo cấu hình mới và ghi nhận mốc thay đổi. Không kết luận issue đã được sửa chỉ vì nó không còn được tính là new code sau khi baseline dịch chuyển.

## 13. Chính sách merge cần dựa trên check của revision hiện tại

Một PR có thể cần nhiều điều kiện:

| Check | Bằng chứng cần có cho revision hiện tại |
|---|---|
| Build | Build thành công trên head/merge result theo chính sách |
| Unit tests | Test suite bắt buộc chạy hoặc có kết quả hợp lệ cho revision |
| Integration tests | Test và môi trường tích hợp hoàn tất theo phạm vi yêu cầu |
| Coverage | Report khớp source revision và được scanner nhập thành công |
| Scanner | Phân tích task của revision hiện tại hoàn tất |
| Quality gate | Gate result lấy từ đúng analysis task/branch/PR/revision |
| Review approval | Phê duyệt áp dụng cho thay đổi hiện tại theo quy tắc SCM |

### 13.1. Pending, skipped và unknown không phải pass

Nếu commit mới vừa được push, check có thể pending. Nếu scanner chưa gửi report, server chưa xử lý hoặc trạng thái chưa xác định, không được coi là pass. Nếu job được skip theo policy, cần trạng thái và lý do rõ ràng.

### 13.2. Build pass và gate pass là hai check riêng

Build pass của commit mới không chứng minh quality gate pass. Tương tự, gate pass của commit cũ không chứng minh build mới thành công. Merge policy cần yêu cầu riêng các check bắt buộc.

### 13.3. Merge queue và merged-result checks

Nếu repository dùng merge queue, hệ thống có thể tạo revision tổng hợp để kiểm tra trước khi merge. Kết quả của source head trước đó không thay thế check của merge-group revision. Khi queue cập nhật do target branch thay đổi, cần chạy hoặc xác nhận lại các check trên merge result mới theo chính sách nền tảng.

## 14. Quy trình xử lý khi PR nhận commit mới

Khi PR được cập nhật, một quy trình an toàn có thể thực hiện:

1. Nhận event push/PR update và chụp source/head SHA mới.
2. Xác định target/base SHA và loại pipeline (head hay merge result).
3. Tạo run mới hoặc attempt phù hợp, gắn với SHA hiện tại.
4. Checkout đúng revision và xác minh `git rev-parse HEAD`.
5. Build và chạy các test bắt buộc trên revision đó.
6. Tạo test/coverage report mới hoặc tái sử dụng output đã được xác minh bằng cache provenance.
7. Chạy scanner với project, branch/PR và baseline đúng.
8. Lưu analysis task ID và chờ server xử lý xong.
9. Lấy quality gate từ task chính xác.
10. Publish check gắn với SHA đã phân tích.
11. Trước khi cập nhật PR summary, xác minh head SHA chưa đổi lần nữa.
12. Giữ kết quả commit cũ trong lịch sử nhưng không dùng nó làm bằng chứng cho head mới.

Nếu PR tiếp tục nhận commit mới trong lúc pipeline chạy, pipeline hiện tại vẫn gắn kết quả với SHA đã checkout. Pipeline mới sẽ xử lý revision mới; không đổi nhãn source của run đang chạy.

## 15. Troubleshooting kết quả cũ bị dùng nhầm

| Dấu hiệu | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| PR head mới vẫn hiển thị check xanh cũ | Check gắn ở cấp PR/branch, không gắn SHA | Đối chiếu commit SHA của check và PR head hiện tại |
| Scanner báo coverage cũ | Report còn sót trong workspace hoặc artifact tải nhầm | Kiểm tra report manifest, run ID và source SHA |
| Gate status không đổi sau commit mới | Pipeline mới chưa chạy hoặc integration truy vấn task cũ | Kiểm tra event trigger, analysis task ID và commit metadata |
| Pipeline cũ hoàn tất sau pipeline mới và ghi đè trạng thái | Race condition khi publish PR summary | Kiểm tra SHA trước publish và gắn check theo revision |
| Build/test không chạy lại | Cache/task up-to-date hoặc workflow skip sai điều kiện | Kiểm tra input key, task graph và skip policy |
| Rerun tạo nhiều task analysis | Retry upload sau timeout hoặc thiếu correlation | Ghi mọi task ID và chọn đúng task của attempt hiện tại |
| PR merge result đổi nhưng check vẫn xanh | Target branch cập nhật, merge SHA mới chưa được kiểm tra | So sánh source, target và merge SHA |
| Check pending bị coi là pass | Integration xử lý trạng thái unknown sai | Áp dụng fail-closed cho check bắt buộc theo policy |
| Commit cũ được publish sau force-push | Pipeline cũ không kiểm tra current head | So sánh SHA trước khi publish PR-level status |
| Report không khớp source dù cùng branch | Branch đã di chuyển sau khi artifact được tạo | Dùng commit SHA và artifact provenance thay cho branch name |

Khi điều tra, bắt đầu từ SHA của source được checkout và SHA mà SCM check đang đại diện. Sau đó lần theo run ID, artifact, scanner task và gate result. Không sửa thủ công trạng thái issue/gate để che mất việc pipeline đã gắn nhầm revision.

## 16. Checklist trước khi cho phép merge

- [ ] PR head SHA hiện tại đã được xác định.
- [ ] Mọi check bắt buộc đều gắn với đúng head hoặc merge-result revision theo policy.
- [ ] Build và test không lấy trạng thái pass từ commit cũ.
- [ ] Coverage/test reports thuộc đúng source và build hiện tại.
- [ ] Artifact được kiểm tra run ID, attempt và provenance.
- [ ] Scanner chạy cho revision mới và đúng branch/PR context.
- [ ] Analysis task ID được lưu và quality gate lấy từ đúng task.
- [ ] Target SHA, merge SHA và baseline được cập nhật khi cần.
- [ ] Pipeline cũ không thể ghi đè trạng thái của head mới.
- [ ] Retry/rerun được phân biệt với commit mới.
- [ ] Cache chỉ tái sử dụng output khi input/provenance khớp.
- [ ] Workspace không chứa report cũ bị nhập nhầm.
- [ ] Pending, skipped hoặc unknown được xử lý theo chính sách rõ ràng.
- [ ] Merge queue/merged-result revision có check riêng nếu repository yêu cầu.
- [ ] PR summary được cập nhật sau khi xác minh head SHA vẫn khớp.

## 17. Thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa |
|---|---|
| Source revision | Phiên bản mã nguồn cụ thể được kiểm tra |
| Commit SHA | Định danh commit bất biến trong repository |
| PR head SHA | Commit mới nhất trên nhánh nguồn của PR tại một thời điểm |
| Target/base SHA | Commit nhánh đích được dùng làm nền |
| Merge-result SHA | Revision kết hợp source và target để kiểm tra |
| Stale result | Kết quả cũ không còn đại diện cho revision hiện tại |
| Pipeline run/attempt | Lần chạy và lần thử lại của workflow |
| Analysis task ID | Định danh tác vụ phân tích trên server |
| Artifact provenance | Metadata truy vết source và lần chạy tạo artifact |
| Cache hit | Output được tái sử dụng theo cơ chế cache dựa trên input |
| Required status check | Check bắt buộc phải đạt trước khi merge |
| Race condition | Tình huống các pipeline cập nhật trạng thái không đúng thứ tự mong muốn |
| Merge queue | Cơ chế xếp hàng và kiểm tra revision trước khi tích hợp |

Kết quả của commit cũ là bằng chứng lịch sử cho commit đó, không phải giấy thông hành cho thay đổi mới. Khi PR head, target hoặc merge result thay đổi, CI cần kiểm tra đúng revision, gắn artifact và analysis task với SHA/run tương ứng, rồi publish trạng thái cho đúng commit. Cache có thể tăng tốc nếu input được xác minh, nhưng trạng thái build, test, scanner và quality gate phải phản ánh bằng chứng hợp lệ của revision đang được review. Đây là điều kiện để quality gate thực sự bảo vệ nhánh và giúp nhóm tin cậy vào quyết định merge.
