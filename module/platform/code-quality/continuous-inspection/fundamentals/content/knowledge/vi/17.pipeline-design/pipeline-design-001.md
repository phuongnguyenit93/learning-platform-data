# Chọn sự kiện kích hoạt: commit, pull request, nhánh chính hoặc lịch kiểm tra

Pipeline kiểm tra chất lượng liên tục cần chạy đúng lúc để phát hiện vấn đề sớm, cung cấp phản hồi cho người viết và bảo vệ nhánh chính. Nếu chỉ chạy khi phát hành, bug hoặc lỗ hổng có thể tồn tại qua nhiều PR trước khi được phát hiện. Nếu chạy toàn bộ bộ kiểm tra nặng cho mọi sự kiện, thời gian CI và chi phí runner có thể tăng đến mức nhóm bắt đầu bỏ qua kết quả.

Thiết kế tốt thường kết hợp nhiều sự kiện: commit trên nhánh làm việc để phản hồi nhanh, pull request (PR) để đánh giá thay đổi trước khi hợp nhất, push lên nhánh chính để xác minh trạng thái sau hợp nhất và lịch định kỳ để quét toàn diện các khu vực ít thay đổi. Mỗi sự kiện có mục tiêu, phạm vi và độ sâu kiểm tra khác nhau. Cần gắn kết quả với đúng commit, dùng đúng baseline và bảo đảm Quality Gate được đánh giá trên dữ liệu đầy đủ.

## Bốn loại sự kiện chính

| Sự kiện | Thời điểm kích hoạt | Mục tiêu chính | Kiểm tra thường chạy |
|---|---|---|---|
| **Commit/push trên nhánh làm việc** | Developer đẩy commit mới lên feature branch. | Phản hồi nhanh để người viết sửa sớm. | Build, unit test phù hợp, lint, phân tích nhanh và kiểm tra các file bị ảnh hưởng. |
| **Pull request** | PR được mở, cập nhật commit, mở lại hoặc chuyển sang trạng thái sẵn sàng review. | Đánh giá toàn bộ thay đổi trước khi hợp nhất và cung cấp trạng thái bắt buộc cho PR. | Test theo phạm vi thay đổi, coverage, phân tích mã, findings mới và Quality Gate. |
| **Push lên nhánh chính** | Commit được hợp nhất hoặc push trực tiếp vào main/develop theo chính sách. | Xác minh snapshot đã tích hợp và kiểm tra tương tác với phần còn lại của hệ thống. | Build đầy đủ, test tích hợp/hồi quy, phân tích nhánh chính và cập nhật chất lượng toàn nhánh. |
| **Lịch định kỳ** | Theo giờ/ngày/tuần đã cấu hình. | Phát hiện vấn đề trong mã ít thay đổi, kiểm tra đầy đủ và theo dõi xu hướng. | Quét toàn repository, test dài, kiểm tra cấu hình/dependency và rà soát findings tồn đọng. |

Không có một sự kiện duy nhất thay thế được tất cả các loại còn lại. Commit tạo phản hồi sớm; PR tạo điểm kiểm soát trước khi hợp nhất; nhánh chính xác nhận trạng thái tích hợp; lịch định kỳ tìm vấn đề mà luồng thay đổi hằng ngày có thể không chạm tới.

## Chọn sự kiện theo mục tiêu và độ sâu kiểm tra

Trước khi cấu hình trigger, hãy xác định câu hỏi mà mỗi lần chạy cần trả lời:

- Developer có nhận được lỗi build hoặc test ngay sau khi push không?
- PR có tạo thêm bug, vulnerability hoặc code smell nghiêm trọng không?
- Test và coverage report có thuộc đúng commit đang review không?
- Commit sau hợp nhất có hoạt động cùng các thay đổi khác trên nhánh chính không?
- Những module không được sửa trong nhiều tuần có còn vượt qua phân tích đầy đủ không?
- Các rule, dependency hoặc cấu hình scanner có thay đổi khiến kết quả cần được đánh giá lại không?

Sau đó chọn mức kiểm tra phù hợp. Một pipeline có thể dùng nhiều stage hoặc workflow riêng, nhưng cần thống nhất cách đặt tên, lưu artifact và trả trạng thái để người dùng hiểu kết quả.

## Kích hoạt khi có commit trên nhánh làm việc

Sự kiện push trên feature branch thường phù hợp với các kiểm tra nhanh. Mục tiêu là phát hiện lỗi gần thời điểm thay đổi, khi developer còn nhớ nội dung commit và có thể sửa ngay.

Các bước thường phù hợp:

- Checkout đúng commit vừa được push.
- Cài dependency và build phần cần thiết.
- Chạy lint, format check hoặc static checks nhanh.
- Chạy unit test liên quan hoặc nhóm test có thời gian ngắn.
- Thu thập coverage nếu pipeline này là nguồn báo cáo được dùng ở bước sau.
- Chạy phân tích mã nhanh hoặc kiểm tra rule quan trọng.
- Trả kết quả về commit để developer có thể mở log và sửa.

Không nhất thiết mọi push đều phải chạy toàn bộ integration test hoặc quét sâu nhiều giờ. Có thể dùng cache, test selection và build incremental để giảm thời gian, nhưng lựa chọn test phải đủ tin cậy. Nếu thay đổi ảnh hưởng thư viện dùng chung, build script, cấu hình bảo mật hoặc contract API, phạm vi kiểm tra cần mở rộng tới các thành phần phụ thuộc.

### Những trường hợp cần chú ý

- **Nhiều commit liên tiếp:** có thể hủy lần chạy cũ khi có commit mới hơn, nếu kết quả cũ không còn hữu ích. Tuy nhiên, cần giữ log và trạng thái rõ để không nhầm kết quả của SHA cũ với SHA mới.
- **Push nhiều nhánh:** chỉ kích hoạt nhánh thuộc chính sách, ví dụ feature branch và release branch; không chạy nhầm trên nhánh lưu trữ hoặc thử nghiệm.
- **Commit sửa tài liệu:** có thể bỏ qua một số test tốn kém nếu chỉ thay đổi tài liệu thuần túy và không ảnh hưởng cấu hình, script hoặc nội dung sinh mã. Path filter cần bao gồm các file dùng chung có thể ảnh hưởng build.
- **Commit sửa pipeline hoặc Quality Profile:** phải chạy kiểm tra cấu hình liên quan dù không có thay đổi source code thông thường.

Một pipeline chỉ kiểm tra commit có thể bỏ sót lỗi phát sinh khi nhiều commit được kết hợp. Vì vậy, kết quả push branch không thay thế kết quả PR.

## Kích hoạt khi tạo hoặc cập nhật pull request

PR là điểm kiểm soát quan trọng vì nó tập hợp thay đổi dự kiến và cung cấp bối cảnh nhánh nguồn/nhánh đích. Pipeline nên chạy khi:

- PR được mở lần đầu.
- Có commit mới được push vào nhánh nguồn (synchronize/update).
- PR được mở lại sau khi đóng.
- PR chuyển từ draft sang sẵn sàng review nếu trước đó chưa chạy đầy đủ kiểm tra.
- Nhánh đích thay đổi và nền tảng yêu cầu cập nhật kết quả kiểm tra hoặc mergeability.

Với PR, nên kiểm tra diff so với nhánh đích, chạy test phù hợp, tạo báo cáo coverage, phân tích mã mới và đánh giá Quality Gate. Kết quả cần hiển thị trong PR dưới dạng status check hoặc liên kết dễ truy cập, kèm điều kiện đạt/trượt và findings cần xử lý.

### Phân tích đúng source và target

Một PR có ít nhất hai phiên bản cần phân biệt: commit mới nhất của nhánh nguồn (head/source SHA) và trạng thái nhánh đích (target/base SHA). Một số nền tảng còn tạo merge commit hoặc synthetic merge ref để thử hợp nhất. Scanner có thể cần source SHA, target branch và merge base theo cơ chế tích hợp riêng.

Pipeline cần ghi nhận:

- Repository và PR ID.
- Source branch và source/head SHA.
- Target branch và base SHA.
- Merge base hoặc merge ref nếu được sử dụng.
- Snapshot thực tế được build/test/phân tích.

Không gắn kết quả của merge commit tạm thời với source SHA mà không giải thích. Nếu PR nhận commit mới trong lúc pipeline đang chạy, status của SHA cũ không đủ để chứng minh SHA mới đạt gate. Nền tảng PR cần đánh dấu kết quả cũ là stale hoặc yêu cầu chạy lại.

### Quality Gate trên PR

Điều kiện PR thường tập trung vào mã mới và các yêu cầu bắt buộc trước khi hợp nhất:

| Điều kiện | Ví dụ cách đánh giá |
|---|---|
| Build và test bắt buộc | Build thành công; nhóm test quy định đã chạy và đạt. |
| Bug/vulnerability mới | Không có finding mới ở mức nghiêm trọng theo chính sách. |
| Coverage mã mới | Coverage đạt ngưỡng đã hiệu chỉnh và report khớp commit. |
| Duplication | Mã mới không tạo thêm duplication vượt mức cho phép. |
| Complexity | Hàm mới vượt ngưỡng phải được review hoặc refactor theo quy định. |
| Dữ liệu phân tích | Scanner đọc đúng source, SCM và report cần thiết. |

Gate đạt không thay thế code review. Reviewer vẫn cần đánh giá logic nghiệp vụ, kiến trúc, khả năng bảo trì và các finding cần xác minh thủ công. Gate trượt cũng cần nêu rõ điều kiện thất bại; không nên chỉ hiển thị một thông báo chung.

### PR từ fork hoặc nguồn không tin cậy

PR có thể đến từ fork hoặc contributor không có quyền tin cậy trong repository. Pipeline khi chạy mã do bên ngoài cung cấp phải được xem là đang thực thi nội dung không tin cậy. Không đưa secret có quyền ghi, token triển khai hoặc credential nhạy cảm vào job có thể bị mã PR truy cập. Dùng token quyền tối thiểu, runner cô lập và tách các bước cần quyền cao sang workflow đáng tin cậy có kiểm soát.

Nếu scanner cần token để gửi kết quả, hãy dùng cơ chế tích hợp dành cho PR không tin cậy hoặc giới hạn quyền và phạm vi của credential. Không dùng một bước deploy hoặc publish đặc quyền chỉ vì nó nằm sau bước test trong cùng job. Quyền truy cập cần được quyết định theo nguồn kích hoạt và mức độ tin cậy của mã được chạy.

## Kích hoạt khi có thay đổi trên nhánh chính

Sau khi PR được hợp nhất, nhánh chính chứa snapshot tích hợp mới. Một pipeline trên nhánh chính giúp xác nhận kết quả cuối cùng của merge và phát hiện lỗi chỉ xuất hiện khi thay đổi kết hợp với phần mã khác.

Các bước thường có:

- Build toàn bộ hoặc các thành phần liên quan.
- Chạy unit, integration và regression test theo chính sách nhánh chính.
- Xác nhận artifact và coverage report gắn với commit đã hợp nhất.
- Chạy phân tích nhánh chính với lịch sử SCM đầy đủ.
- Cập nhật findings, metric và Quality Gate của nhánh chính.
- Tạo artifact phát hành hoặc chuyển sang bước triển khai nếu quy trình cho phép.

Pipeline này cần dùng đúng commit trên nhánh chính sau merge. Nếu PR đã có gate xanh nhưng merge tạo ra kết quả khác do conflict resolution, merge strategy hoặc tương tác với commit khác, kiểm tra sau hợp nhất giúp phát hiện vấn đề trước khi phát hành.

### Tránh nhầm lẫn giữa PR pipeline và main pipeline

PR pipeline trả lời: “Thay đổi này có đủ điều kiện để hợp nhất vào target branch không?” Main pipeline trả lời: “Snapshot hiện tại sau khi tích hợp có build/test/phân tích thành công không?”

Hai lần chạy có thể dùng chung cache hoặc artifact nếu nền tảng hỗ trợ và tính toàn vẹn được bảo đảm, nhưng cần giữ đúng SHA và mục đích của từng kết quả. Không tái sử dụng coverage report từ source SHA cũ cho commit merge mới nếu nội dung mã hoặc phạm vi khác nhau.

Nếu chính sách yêu cầu PR phải đạt gate trước merge, nhánh chính vẫn cần chạy kiểm tra tích hợp sau merge. Nếu pipeline main thất bại, cần thông báo cho owner nhánh và có quy trình xử lý nhanh, đặc biệt khi main là nguồn triển khai.

## Kích hoạt theo lịch

Quét định kỳ bổ sung cho các trigger theo thay đổi. Nó có thể tìm vấn đề trong mã ít được sửa, kiểm tra lại toàn bộ repository sau khi rule/profile thay đổi hoặc phát hiện drift ở dependency và cấu hình.

Lịch kiểm tra có thể là hằng đêm, hằng tuần hoặc theo chu kỳ phù hợp với rủi ro và thời gian chạy. Một lịch minh họa:

```yaml
# Pseudocode trung lập nền tảng.
schedule:
  - cron: 0 2 * * 1-5
    timezone: UTC
    branch: main
    checks:
      - full-build
      - full-test-suite
      - full-code-analysis
      - dependency-and-configuration-review
```

Ví dụ chỉ minh họa ý tưởng chạy vào một khung giờ các ngày làm việc; cú pháp cron, timezone và cách chọn branch phụ thuộc nền tảng CI. Cần xác minh timezone mà dịch vụ lập lịch sử dụng vì nhiều hệ thống mặc định UTC.

Các tác vụ định kỳ thường phù hợp với:

- Quét toàn bộ mã và findings lịch sử.
- Chạy test tích hợp hoặc regression dài hơn nhóm test PR.
- Phân tích dependency, license hoặc cấu hình bảo mật theo chính sách.
- Kiểm tra generated source có đồng bộ với schema/template không.
- Đánh giá xu hướng coverage, duplication, complexity và issue backlog.
- Kiểm tra rule/profile mới trên toàn repository.

### Lịch định kỳ không thay thế kiểm tra theo PR

Nếu chỉ quét mỗi đêm, một thay đổi có thể được hợp nhất và triển khai trước khi phát hiện vấn đề. Lịch định kỳ nên là lớp phát hiện bổ sung, không phải điểm kiểm soát duy nhất. Ngược lại, chỉ chạy PR cũng có thể bỏ sót mã cũ chưa được thay đổi hoặc vấn đề do cấu hình/dependency thay đổi bên ngoài.

Khi lịch chạy bị bỏ lỡ, cần có cơ chế phát hiện lần chạy gần nhất quá cũ và chạy bù theo chính sách. Nếu job chạy lâu, tránh khởi tạo nhiều bản quét chồng lấn trên cùng branch và cùng snapshot. Lưu lại commit SHA thực tế để biết lần quét đã đánh giá phiên bản nào.

## Kết hợp các trigger thành một chiến lược

Một thiết kế điển hình phân chia công việc theo thời điểm:

```text
Push commit lên feature branch
  -> Build nhanh + lint + unit test phù hợp
  -> Phản hồi cho developer

Mở/cập nhật pull request
  -> Kiểm tra diff + test + coverage + scanner
  -> Quality Gate cho mã mới
  -> Status check bắt buộc trước merge

Push/merge lên main
  -> Build tích hợp + regression test
  -> Phân tích snapshot nhánh chính
  -> Cập nhật chất lượng và artifact

Lịch định kỳ
  -> Quét toàn repository + test dài + kiểm tra drift
  -> Rà soát legacy findings và xu hướng
```

| Trigger | Độ sâu thường dùng | Phạm vi | Kết quả cần lưu |
|---|---|---|---|
| Commit branch | Nhanh | Thay đổi và dependency liên quan | Build/test log, status theo commit. |
| PR | Đầy đủ cho thay đổi | Diff PR, mã mới, test cần thiết | Coverage report, findings, Quality Gate và status theo PR/SHA. |
| Main push | Tích hợp/toàn nhánh | Snapshot đã hợp nhất | Test tích hợp, phân tích branch, metric và artifact. |
| Scheduled | Toàn diện | Toàn repository hoặc phạm vi được chọn | Snapshot theo lịch, legacy findings, xu hướng và báo cáo drift. |

Các bước có thể được dùng chung dưới dạng reusable workflow hoặc pipeline template để tránh cấu hình lệch nhau. Tuy nhiên, tham số trigger, baseline, quyền truy cập và mức độ test cần được truyền rõ cho từng loại sự kiện.

## Ví dụ cấu hình trigger tổng hợp

Đoạn dưới đây là pseudocode YAML để minh họa mối quan hệ giữa các sự kiện. Tên trường và cú pháp thực tế khác nhau giữa GitHub Actions, GitLab CI, Azure Pipelines, Jenkins và các nền tảng khác.

```yaml
triggers:
  push:
    branches:
      - feature/*
      - main

  pull_request:
    actions:
      - opened
      - synchronize
      - reopened
      - ready_for_review

  schedule:
    - cron: 0 2 * * 1-5
      branch: main

workflows:
  feature_push:
    when: push_on_feature_branch
    steps:
      - checkout_exact_commit
      - build_changed_components
      - run_fast_tests
      - publish_commit_status

  pull_request_quality:
    when: pull_request_event
    steps:
      - checkout_source_and_target_history
      - build_and_run_required_tests
      - export_coverage_report
      - run_code_analysis_for_pull_request
      - evaluate_quality_gate
      - publish_required_pr_status

  main_validation:
    when: push_on_main
    steps:
      - checkout_merged_commit
      - run_integration_and_regression_tests
      - run_main_branch_analysis
      - publish_main_branch_quality

  scheduled_audit:
    when: scheduled_event
    steps:
      - checkout_latest_main
      - run_full_test_suite
      - run_full_repository_analysis
      - publish_legacy_and_trend_report
```

Trong cấu hình thực tế, cần khai báo chính xác cách phân biệt feature branch và main, event payload nào cung cấp PR source/target, cách tải lịch sử Git, quyền của token và nơi lưu artifact. Không sao chép nguyên pseudocode vào pipeline mà chưa đối chiếu tài liệu nền tảng đang dùng.

## Chọn nhánh và lọc đường dẫn an toàn

Branch filter giúp tránh chạy pipeline trên nhánh không liên quan, nhưng cần bảo đảm mọi nhánh có thể đưa mã vào main đều được kiểm tra theo chính sách. Hãy xác định:

- Feature branch nào cần chạy kiểm tra nhanh.
- Nhánh release/hotfix có cần gate tương tự PR hay không.
- Main branch nào là nguồn chính thức cho phân tích và phát hành.
- Các nhánh thử nghiệm hoặc archive có thể bỏ qua loại kiểm tra nào.
- Tag release có cần chạy pipeline xác nhận artifact và scan cuối cùng không.

Path filter có thể giảm số lần chạy khi PR chỉ sửa tài liệu hoặc một khu vực không liên quan. Tuy nhiên, không nên bỏ qua quality checks khi thay đổi các file có ảnh hưởng rộng như:

- Build script, package manifest và lockfile.
- CI workflow, reusable pipeline và scanner configuration.
- Quality Profile, rule set, exclusion pattern và Quality Gate policy.
- Shared library, API schema, generated-code template và code generator.
- Script triển khai, cấu hình bảo mật và dependency management.

Nếu path filter bỏ qua toàn bộ workflow bắt buộc, PR có thể không có status check cần thiết hoặc được hợp nhất mà không qua gate. Cần có một trạng thái rõ ràng cho trường hợp không áp dụng, và kiểm tra branch protection không chấp nhận nhầm trạng thái thiếu.

## Tránh chạy trùng và quản lý nhiều lần chạy

Một commit có thể tạo cả push event và PR update event. Khi đó, hai pipeline có thể chạy cùng lúc. Có thể tối ưu bằng cách:

- Chạy kiểm tra nhanh trên push branch và kiểm tra đầy đủ trên PR.
- Dùng cache dependency/build có khóa theo file lock và môi trường.
- Hủy lần chạy cũ trên cùng PR khi có commit mới, nếu kết quả cũ không còn cần thiết.
- Giới hạn concurrency cho scheduled scan để tránh nhiều lần quét cùng branch chồng lấn.
- Tách job có thể chạy song song như unit test và static analysis khi không phụ thuộc nhau.
- Lưu artifact theo run ID và commit SHA để tránh ghi đè report của lần chạy khác.

Không nên dùng cơ chế hủy để làm mất status check bắt buộc của commit mới nhất. Nếu lần chạy bị hủy, status cần thể hiện cancelled/superseded; kết quả cũ không được hiển thị như kết quả hiện tại.

## Bảo đảm dữ liệu phân tích khớp sự kiện

Một pipeline có thể xanh nhưng kết quả chất lượng không đáng tin nếu scanner phân tích sai commit hoặc thiếu dữ liệu. Với mọi trigger, cần kiểm tra:

- Source SHA đúng với commit mà event yêu cầu.
- PR có đúng target branch và base SHA.
- Git history đủ để xác định merge base và blame nếu scanner cần.
- Build/test/coverage report được tạo trên cùng snapshot hoặc có quan hệ artifact được xác minh.
- Scanner đọc đúng project key, branch, file và Quality Profile.
- Kết quả gate được trả về đúng commit/PR.
- Report cũ không bị dùng lại cho commit mới.

Với scheduled scan, cần ghi lại SHA của branch tại thời điểm job thực sự checkout. Nếu branch tiến lên trong khi job chờ, báo cáo phải chỉ rõ snapshot đã quét, không chỉ ghi tên branch.

## Phân biệt lỗi pipeline và lỗi chất lượng mã

Pipeline cần trả trạng thái đủ chi tiết để người nhận biết phải làm gì:

| Trạng thái | Ý nghĩa | Hành động tiếp theo |
|---|---|---|
| Build/test failed | Mã hoặc môi trường không hoàn thành build/test. | Xem log, xác định lỗi sản phẩm, test hay hạ tầng. |
| Analysis failed | Scanner không chạy hoàn tất hoặc không phân tích đúng phạm vi. | Kiểm tra token, cấu hình, SCM, file và log scanner. |
| Report missing/invalid | Báo cáo test/coverage bắt buộc không có hoặc không đọc được. | Sửa bước tạo, chuyển hoặc nhập report; không diễn giải như metric bằng 0. |
| Quality Gate failed | Dữ liệu hợp lệ nhưng một hay nhiều điều kiện chất lượng không đạt. | Mở findings và metric cụ thể, sửa hoặc xin ngoại lệ theo chính sách. |
| Cancelled/superseded | Lần chạy bị hủy hoặc được thay bởi commit mới. | Dùng kết quả của run mới nhất trên SHA hiện tại. |
| Passed | Các điều kiện bắt buộc của workflow và gate đã đạt. | Tiếp tục review hoặc bước kế tiếp theo quy trình. |

Không nên biến lỗi scanner hoặc thiếu coverage report thành Quality Gate pass. Trạng thái thiếu dữ liệu cần được thể hiện riêng hoặc làm pipeline thất bại theo chính sách. Điều này ngăn việc một pipeline xanh tạo cảm giác an toàn giả.

## Theo dõi hiệu quả của chiến lược trigger

Sau khi triển khai, nhóm nên xem liệu các sự kiện có tạo phản hồi đúng lúc và đúng mức hay không. Một số chỉ số hữu ích:

- Thời gian từ push đến phản hồi đầu tiên.
- Thời gian chờ Quality Gate trên PR.
- Tỷ lệ PR có đầy đủ status checks và report hợp lệ.
- Tỷ lệ pipeline thất bại do mã, test, scanner, dữ liệu hoặc hạ tầng.
- Số lần chạy trùng, thời gian runner và chi phí CI.
- Số finding mới được phát hiện trước merge so với sau merge.
- Số vấn đề legacy chỉ được phát hiện trong scheduled scan.
- Tuổi của lần quét toàn repository gần nhất.
- Tỷ lệ scheduled run bị bỏ lỡ hoặc chạy không hoàn tất.

Không nên tối ưu thời gian pipeline bằng cách loại bỏ các bước bảo vệ quan trọng. Hãy tìm bước tốn thời gian nhưng ít giá trị, cải thiện cache hoặc phân phối test; sau đó kiểm tra xem tỷ lệ lỗi lọt qua có tăng hay không. Nếu scheduled scan liên tục phát hiện vấn đề nghiêm trọng đã tồn tại từ lâu, có thể cần bổ sung rule phù hợp vào PR pipeline hoặc cải thiện dữ liệu test.

## Checklist thiết kế sự kiện kích hoạt

- [ ] Commit push chạy các kiểm tra nhanh cần thiết và trả kết quả theo đúng SHA.
- [ ] PR chạy khi mở, cập nhật, mở lại và sẵn sàng review theo chính sách.
- [ ] PR analysis có source SHA, target branch, base SHA/merge base phù hợp.
- [ ] Quality Gate được trả về như status check bắt buộc trước merge.
- [ ] Main branch chạy kiểm tra tích hợp sau hợp nhất trên đúng merged commit.
- [ ] Scheduled scan có lịch, timezone, branch và phạm vi rõ ràng.
- [ ] Lịch định kỳ bổ sung cho kiểm tra PR, không thay thế kiểm tra trước merge.
- [ ] Branch/path filters không bỏ qua thay đổi pipeline, dependency hoặc cấu hình chất lượng.
- [ ] PR từ fork được chạy trong môi trường không làm lộ secret hoặc quyền ghi.
- [ ] Artifact test/coverage được chuyển và gắn với đúng run/commit.
- [ ] Lần chạy cũ bị hủy hoặc superseded không được xem là kết quả hiện tại.
- [ ] Trạng thái lỗi test, lỗi scanner, thiếu report và Quality Gate fail được phân biệt.
- [ ] Có người chịu trách nhiệm cho scheduled scan thất bại hoặc quá hạn.
- [ ] Hiệu quả trigger được theo dõi bằng thời gian phản hồi, độ đầy đủ và lỗi lọt qua.

Chọn sự kiện kích hoạt là quyết định về thời điểm và mục tiêu của từng lớp kiểm tra. Commit giúp phản hồi nhanh, PR bảo vệ thay đổi trước hợp nhất, nhánh chính xác nhận snapshot tích hợp và lịch định kỳ rà soát toàn diện. Khi mỗi trigger dùng đúng phạm vi, đúng commit, dữ liệu đầy đủ và trạng thái rõ ràng, pipeline có thể cung cấp phản hồi nhanh mà vẫn duy trì kiểm tra sâu và đáng tin cậy cho toàn bộ repository.
