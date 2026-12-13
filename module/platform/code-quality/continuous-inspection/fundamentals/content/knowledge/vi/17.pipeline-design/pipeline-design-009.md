# Chạy lại có thể lặp an toàn và tránh cập nhật trạng thái nhầm phiên bản

Pipeline Continuous Inspection có thể được chạy nhiều lần cho cùng một thay đổi. Việc chạy lại xảy ra khi runner mất kết nối, người phát triển bấm retry, cấu hình được sửa, nhánh đích cập nhật hoặc một bước publish gặp timeout. Nếu mỗi lần chạy đều tạo dữ liệu mới, ghi đè kết quả cũ hoặc cập nhật trạng thái nhánh mà không kiểm tra phiên bản mã, hệ thống có thể tạo báo cáo trùng, hiển thị kết quả lỗi thời hoặc đánh dấu nhầm commit là đạt.

Để chạy lại an toàn, cần thiết kế pipeline theo hai nguyên tắc:

- **Idempotency:** lặp lại cùng một thao tác logic không tạo thêm tác động ngoài dự kiến.
- **Version-aware update:** kết quả chỉ được cập nhật vào trạng thái hiện hành khi nó vẫn thuộc đúng commit, nhánh, pull request và cấu hình đang được đánh giá.

Một lần chạy có thể thất bại vì hạ tầng dù mã không có lỗi. Ngược lại, một Quality Gate có thể thất bại dù build và scanner đã chạy hoàn tất. Vì vậy, cần tách trạng thái của lần chạy, kết quả phân tích và quyết định Quality Gate, đồng thời giữ liên kết giữa chúng.

## 1. Phân biệt retry, rerun và chạy một phân tích mới

Các thao tác này thường được gọi chung là “chạy lại”, nhưng mục đích có thể khác nhau:

| Thao tác | Ý nghĩa | Ví dụ |
|---|---|---|
| Retry một bước | Thực hiện lại bước thất bại trong cùng lần chạy hoặc cùng ngữ cảnh | Upload artifact gặp lỗi mạng và được thử lại |
| Rerun pipeline | Tạo một lần thực thi mới cho cùng thay đổi | Chạy lại toàn bộ workflow trên cùng commit SHA |
| Rebuild | Tạo lại build từ mã và đầu vào đã xác định | Build lại sau khi runner bị gián đoạn |
| Re-analysis | Phân tích lại mã, có thể với scanner, rule profile hoặc gate mới | Cùng commit nhưng cập nhật Quality Profile |
| New commit run | Phân tích phiên bản mã mới | Tác giả push commit mới lên pull request |

Retry một bước không nhất thiết tạo một pipeline run mới. Rerun thường có run ID hoặc attempt mới. Re-analysis có thể dùng cùng commit nhưng cấu hình phân tích khác. New commit run có mã nguồn khác và phải được xem là một phiên bản đánh giá khác.

Trước khi chạy lại, cần xác định đang muốn khôi phục bước bị lỗi, tái tạo kết quả cho cùng đầu vào hay đánh giá một phiên bản mới. Phân biệt này giúp chọn đúng khóa định danh và tránh ghi kết quả vào sai trạng thái.

## 2. Idempotency là gì?

Một thao tác được gọi là idempotent khi thực hiện nhiều lần với cùng đầu vào logic cho kết quả trạng thái cuối tương đương với thực hiện một lần.

Có thể hình dung:

`apply(apply(state, request), request) = apply(state, request)`

Ví dụ, thao tác “đặt trạng thái check của commit X thành Passed” có thể idempotent nếu hệ thống cập nhật cùng một bản ghi gắn với commit X. Nếu mỗi lần gọi lại đều tạo một check mới hoặc gửi một thông báo mới, thao tác đó chưa idempotent.

Idempotency không đồng nghĩa với deterministic:

- **Idempotency** nói về tác động của việc lặp lại một thao tác.
- **Determinism** nói về việc cùng đầu vào có tạo ra cùng kết quả tính toán hay không.

Một scanner có thể cho kết quả khác nếu dependency, thời gian, dữ liệu ngoài hoặc phiên bản rule thay đổi. Dù vậy, bước lưu kết quả vẫn có thể idempotent nếu mỗi kết quả được gắn với đúng đầu vào và không tạo bản ghi trùng khi retry.

### Ví dụ thao tác chưa idempotent

Một bước upload báo cáo thực hiện:

1. Tạo một artifact mới với tên ngẫu nhiên.
2. Tạo một comment trên pull request.
3. Gửi thông báo cho nhóm.

Nếu server đã nhận request nhưng client timeout trước khi nhận phản hồi, pipeline có thể gửi lại. Kết quả là hai artifact, hai comment và hai thông báo dù chỉ có một kết quả phân tích.

### Ví dụ thao tác idempotent hơn

Một thiết kế có thể:

- Dùng khóa định danh ổn định cho kết quả phân tích.
- Upsert bản ghi theo khóa đó thay vì luôn insert bản ghi mới.
- Gắn artifact với commit và cấu hình cụ thể.
- Cập nhật cùng một check hoặc trạng thái của commit.
- Dùng idempotency key cho API bên ngoài nếu API hỗ trợ.
- Kiểm tra trạng thái hiện tại trước khi gửi thông báo hoặc tạo công việc.

Khi retry, hệ thống nhận ra đây là cùng một yêu cầu logic và không nhân đôi tác động.

## 3. Định danh chính xác phiên bản được phân tích

Tên branch không đủ để định danh một phiên bản mã vì branch là con trỏ có thể di chuyển. Mỗi kết quả cần gắn với commit SHA bất biến và các đầu vào ảnh hưởng đến phép phân tích.

Một bộ thông tin định danh hữu ích gồm:

| Trường | Mục đích |
|---|---|
| Repository / project ID | Xác định dự án |
| Branch | Ghi nhận ngữ cảnh nhánh, nhưng không dùng làm định danh mã duy nhất |
| Commit SHA | Xác định chính xác snapshot mã được phân tích |
| Pull request ID | Xác định yêu cầu hợp nhất nếu có |
| Target/base commit SHA | Xác định phiên bản nhánh đích dùng để tính diff PR |
| Pipeline run ID | Xác định một lần thực thi cụ thể |
| Attempt number | Phân biệt các lần thử trong một run nếu nền tảng hỗ trợ |
| Scanner / plugin version | Xác định công cụ tạo kết quả |
| Quality Profile version | Xác định rule và tham số áp dụng |
| Quality Gate version | Xác định chính sách và ngưỡng đánh giá |
| Baseline / reference ID | Xác định mốc dùng để tính mã mới |
| Input artifact digest | Xác định test report, coverage report và đầu vào khác |

Đối với branch analysis, baseline hoặc reference branch có thể ảnh hưởng tới phạm vi mã mới. Đối với PR analysis, target commit có thể ảnh hưởng tới diff. Vì vậy, chỉ có commit SHA của source branch đôi khi chưa đủ để tái tạo cùng phép phân tích.

### Khóa định danh cho một lần đánh giá logic

Có thể tạo một evaluation key từ các trường ổn định:

`EvaluationKey = hash(project, commit, target, analyzer, profile, gate, baseline, inputs)`

Khóa này là ví dụ khái niệm. Nhóm cần chuẩn hóa cách tuần tự hóa trường trước khi hash để cùng một tập đầu vào luôn tạo cùng khóa. Không đưa run ID hoặc attempt number vào khóa logic nếu mục tiêu là nhận diện cùng một phép đánh giá được retry; hai trường này vẫn được lưu riêng để truy vết lần thực thi.

Nếu scanner hoặc cấu hình thay đổi, evaluation key cũng cần thay đổi để kết quả mới không ghi đè kết quả được tạo bằng chính sách cũ.

## 4. Phân biệt Evaluation Key, Run ID và Attempt

Ba định danh này phục vụ các câu hỏi khác nhau:

- **Evaluation Key:** “Đây có phải cùng một phép đánh giá logic trên cùng đầu vào không?”
- **Run ID:** “Đây là lần pipeline thực thi nào?”
- **Attempt:** “Đây là lần thử thứ mấy của run đó?”

Ví dụ:

| Lần thực thi | Commit | Cấu hình | Run ID | Attempt | Evaluation Key |
|---|---|---|---|---:|---|
| Lần đầu | `a1b2c3d` | Profile v3, Gate v2 | run-101 | 1 | key-A |
| Retry upload | `a1b2c3d` | Profile v3, Gate v2 | run-101 | 2 | key-A |
| Rerun pipeline | `a1b2c3d` | Profile v3, Gate v2 | run-102 | 1 | key-A |
| Re-analysis | `a1b2c3d` | Profile v4, Gate v2 | run-103 | 1 | key-B |
| Commit mới | `d4e5f6a` | Profile v4, Gate v2 | run-104 | 1 | key-C |

Các ID trong bảng chỉ minh họa. Retry hoặc rerun cùng đầu vào có thể dùng chung Evaluation Key nhưng phải có Run ID/Attempt riêng. Khi cấu hình hoặc commit thay đổi, cần có Evaluation Key khác.

## 5. Lưu artifact bất biến và tránh ghi đè nhầm

Báo cáo build, test, coverage và scanner nên được lưu như artifact của một lần đánh giá cụ thể. Không nên để nhiều pipeline run cùng ghi vào một đường dẫn chung như `reports/latest/` trước khi xác minh phiên bản.

Một cấu trúc lưu trữ minh họa:

~~~text
inspection-artifacts/
  order-service/
    a1b2c3d/
      eval-key-A/
        run-101/
          test-report.xml
          coverage.xml
          findings.json
          summary.json
        run-102/
          test-report.xml
          coverage.xml
          findings.json
          summary.json
~~~

Lợi ích:

- Báo cáo của các lần chạy có thể được truy nguyên riêng.
- Một run cũ không ghi đè artifact của commit mới.
- Có thể so sánh các attempt cùng evaluation.
- Khi profile hoặc scanner thay đổi, kết quả vẫn tách biệt.
- Reviewer có thể xác định artifact nào được dùng cho quyết định Quality Gate.

Nếu hệ thống muốn có liên kết `latest`, đó nên là một con trỏ metadata được cập nhật có điều kiện sau khi kiểm tra phiên bản, không phải một file báo cáo bị ghi đè vô điều kiện.

### Kiểm tra nội dung khi upload lại

Nếu cùng Evaluation Key được upload lần nữa:

- Nếu digest và nội dung giống nhau, có thể coi là thao tác lặp hợp lệ.
- Nếu nội dung khác nhau, cần xác định đầu vào nào đã thay đổi hoặc scanner có tính không xác định hay không.
- Không âm thầm ghi đè artifact cũ bằng nội dung khác rồi vẫn giữ nguyên evaluation identity.
- Nếu khác biệt có ý nghĩa, tạo evaluation mới với thông tin đầu vào phù hợp.

## 6. Ngăn pipeline cũ ghi đè trạng thái mới

Đây là lỗi cạnh tranh thường gặp khi nhiều run của cùng một branch hoặc pull request chạy song song.

Giả sử:

1. Commit A được push và pipeline A bắt đầu.
2. Commit B được push sau đó và pipeline B bắt đầu.
3. Pipeline B hoàn tất trước và cập nhật trạng thái branch thành Passed cho commit B.
4. Pipeline A hoàn tất muộn hơn và cập nhật trạng thái branch thành Failed cho commit A.

Nếu hệ thống chỉ ghi “trạng thái mới nhất theo thời điểm hoàn tất”, kết quả cũ của A có thể ghi đè kết quả mới của B. Branch khi đó hiển thị trạng thái không còn tương ứng với HEAD hiện tại.

### Nguyên tắc kiểm tra trước khi cập nhật

Trước khi cập nhật trạng thái hiện hành của branch, cần xác minh commit được phân tích vẫn là HEAD của branch:

`publish only if analyzed_commit == current_branch_head`

Với pull request, cần xác minh cả source commit và target/base commit vẫn khớp với phiên bản được đánh giá. Nếu một trong hai đã thay đổi, kết quả cũ có thể giữ lại như lịch sử nhưng không được dùng làm trạng thái hiện hành của PR.

### Ví dụ tình huống cạnh tranh

~~~text
Thời gian  ───────────────────────────────────────────────>

Push commit A ── Run A starts ───────────────── Run A ends
                    |
Push commit B ──────└─ Run B starts ── Run B ends
                                        |
Branch HEAD: A ──────────────────────── B ────────────────
Current result:                         B / Passed

Run A hoàn tất sau:
- Giữ kết quả A trong lịch sử.
- Đánh dấu A là stale/superseded nếu phù hợp.
- Không thay trạng thái hiện hành của branch từ B về A.
~~~

Không nên dùng thời gian hoàn tất làm tiêu chí duy nhất để xác định kết quả nào mới nhất. Một job cũ có thể chạy lâu hơn job mới. Hãy so sánh commit SHA hoặc generation/version của branch.

## 7. Dùng compare-and-set hoặc generation để cập nhật có điều kiện

Một cách triển khai là compare-and-set (CAS): chỉ cập nhật bản ghi nếu giá trị hiện tại vẫn bằng giá trị mà job đã đọc trước đó.

Pseudocode minh họa:

~~~text
result_commit = commit_analyzed

published = publish_if_branch_head_matches(
    branch = branch,
    expected_head = result_commit,
    new_result = result
)

if not published:
    save_result_as_historical(result)
    mark_run_as_superseded()
~~~

Hàm `publish_if_branch_head_matches` phải kiểm tra HEAD hiện tại và cập nhật kết quả trong cùng một thao tác nguyên tử, hoặc dùng API commit-bound có ngữ nghĩa tương đương. Nếu chỉ đọc HEAD rồi cập nhật một bản ghi khác sau đó, branch vẫn có thể đổi giữa hai bước. Với pull request, thao tác tương ứng cần xác minh đồng thời source SHA và target SHA.

Một số cách triển khai:

- Transaction với điều kiện `WHERE head_sha = expected_sha`.
- Compare-and-swap trên bản ghi trạng thái.
- Generation counter tăng mỗi khi branch head thay đổi.
- Lock có phạm vi branch/PR, kèm fencing token để job cũ không ghi sau job mới.

CAS thường giúp giảm nhu cầu khóa dài. Nếu dùng lock, cần xử lý lock hết hạn và job cũ vẫn tiếp tục chạy; fencing token hoặc generation giúp ngăn writer cũ cập nhật sau khi quyền lock đã chuyển.

## 8. Tách trạng thái của run, analysis và Quality Gate

Không nên gộp mọi kết quả vào một trường trạng thái duy nhất. Ít nhất nên phân biệt:

| Loại trạng thái | Ví dụ | Ý nghĩa |
|---|---|---|
| Pipeline run | Queued, Running, Succeeded, Failed, Canceled | Lần thực thi có hoàn tất không? |
| Analysis | Pending, Completed, Error, Superseded | Phép phân tích đã tạo kết quả hợp lệ chưa? |
| Quality Gate | Passed, Failed, Not Evaluated | Kết quả có đáp ứng chính sách không? |
| Commit/PR check | Pending, Success, Failure | Trạng thái được công bố cho đúng phiên bản commit/PR |
| Artifact publication | Not Started, Uploaded, Verified, Failed | Báo cáo đã được lưu và xác minh chưa? |

Ví dụ, pipeline có thể Succeeded vì build, test và scanner chạy hoàn tất, nhưng Quality Gate là Failed do coverage thấp. Đây là hai kết quả khác nhau.

Ngược lại, pipeline có thể Failed do runner mất kết nối trước khi scanner hoàn tất; khi đó Quality Gate là Not Evaluated, không nên ghi là Passed hoặc Failed dựa trên metric chưa có.

Tách trạng thái giúp retry đúng bước và tránh cập nhật nhầm kết quả. Một lỗi upload artifact không nhất thiết cần chạy lại toàn bộ test; một Quality Gate Failed do finding thực tế cũng không nên được retry liên tục như lỗi hạ tầng.

## 9. Thiết kế bước publish trạng thái an toàn

Bước publish kết quả thường có side effect: cập nhật check của commit, ghi trạng thái branch, comment PR hoặc gửi thông báo. Các thao tác này cần có khóa chống lặp và kiểm tra phiên bản.

Một quy trình gợi ý:

1. Đọc Evaluation Key, Run ID, commit SHA và cấu hình của kết quả.
2. Xác minh artifact đã được upload và digest hợp lệ.
3. Xác định branch/PR hiện đang trỏ tới commit nào.
4. Kiểm tra kết quả có thuộc đúng source/target commit và policy version không.
5. Ghi kết quả phân tích theo Evaluation Key bằng thao tác upsert.
6. Cập nhật trạng thái commit check gắn với đúng SHA.
7. Chỉ cập nhật pointer trạng thái hiện hành của branch/PR nếu commit vẫn là phiên bản mới nhất.
8. Ghi nhận kết quả cũ là historical hoặc superseded nếu phiên bản đã thay đổi.
9. Gửi thông báo theo idempotency key để tránh gửi trùng.

### Không cập nhật trạng thái chỉ dựa vào branch name

Một branch như `feature/order-search` có thể trỏ tới commit A lúc job bắt đầu và commit B lúc job kết thúc. Nếu publish chỉ dựa vào tên branch, job A có thể cập nhật trạng thái cho B dù kết quả được tạo từ A.

Luôn gắn kết quả với commit SHA. Branch name là metadata để tìm ngữ cảnh; commit SHA là định danh phiên bản mã.

## 10. Xử lý retry sau timeout hoặc lỗi mạng

Timeout tạo ra tình huống không rõ: server có thể đã xử lý request nhưng phản hồi không tới client. Nếu pipeline gửi lại mà không có idempotency key, side effect có thể bị lặp.

Một mẫu xử lý an toàn:

- Tạo idempotency key ổn định cho thao tác publish, ví dụ dựa trên Evaluation Key và loại artifact/check.
- Gửi request cùng key khi retry.
- Nếu server đã xử lý key đó, trả lại kết quả đã ghi nhận hoặc xác nhận thao tác trước.
- Nếu request chưa được xử lý, thực hiện một lần.
- Lưu response hoặc receipt để pipeline có thể xác minh.

Nếu API bên ngoài không hỗ trợ idempotency key, có thể dùng cơ chế tra cứu theo định danh tự nhiên, upsert hoặc kiểm tra trạng thái trước khi tạo. Tuy nhiên, thao tác “kiểm tra rồi tạo” không an toàn khi có nhiều writer nếu không có unique constraint hoặc transaction.

### Retry có giới hạn

Retry nên có:

- Số lần thử tối đa.
- Backoff tăng dần và jitter để tránh nhiều job retry đồng thời.
- Phân loại lỗi có thể retry và lỗi không nên retry.
- Timeout rõ ràng.
- Log chứa run ID, attempt và idempotency key.
- Cơ chế dừng khi đầu vào đã stale hoặc policy không còn đúng.

Không retry vô hạn một Quality Gate Failed do vấn đề thực tế. Retry phù hợp hơn với lỗi tạm thời như network timeout, service unavailable hoặc runner interruption.

## 11. Phân loại bước theo khả năng chạy lặp

Không phải mọi bước trong pipeline đều có mức an toàn giống nhau.

| Loại bước | Ví dụ | Cách chạy lại |
|---|---|---|
| Pure/read-only | Checkout commit cụ thể, parse report, tính summary từ artifact bất biến | Thường có thể lặp an toàn nếu đầu vào cố định |
| Build/test | Compile và chạy test | Có thể lặp, nhưng cần kiểm soát dependency, seed, thời gian và service phụ thuộc |
| Artifact write | Upload report | Dùng key ổn định, digest và quy tắc không ghi đè khác nội dung |
| State update | Cập nhật check hoặc trạng thái branch | Upsert/CAS và xác minh commit trước khi ghi |
| Notification | Comment PR, gửi chat/email | Deduplicate bằng key hoặc cập nhật comment đã có |
| External side effect | Tạo release, deploy, migration, tạo ticket | Cần idempotency token, kiểm tra trạng thái và cơ chế phục hồi riêng |

Một bước đọc dữ liệu thường dễ retry hơn bước tạo tài nguyên hoặc gửi thông báo. Khi thiết kế pipeline, hãy liệt kê side effect của từng job và xác định cách chống lặp cho từng loại.

### Build và test có thể không deterministic

Cùng commit nhưng kết quả test có thể khác nếu test phụ thuộc thời gian, random seed, thứ tự chạy, dịch vụ ngoài hoặc dữ liệu dùng chung. Để kết quả có thể so sánh:

- Pin phiên bản runtime, compiler, scanner và dependency.
- Dùng lockfile hoặc dependency cache có key phù hợp.
- Ghi nhận random seed khi test hỗ trợ.
- Cô lập dữ liệu và tài nguyên giữa các lần chạy.
- Tránh phụ thuộc vào đồng hồ hoặc dịch vụ ngoài không được kiểm soát.
- Ghi lại phiên bản image và môi trường runner.

Nếu đầu vào không giống nhau, không nên coi hai kết quả là cùng một phép đánh giá chỉ vì commit SHA giống nhau.

## 12. Cache không phải là baseline hay kết quả phân tích

Cache giúp giảm thời gian pipeline bằng cách tái sử dụng dependency hoặc kết quả trung gian. Cache key cần chứa những đầu vào làm nội dung cache thay đổi, chẳng hạn:

- Hệ điều hành hoặc runner image.
- Phiên bản runtime/compiler.
- Lockfile hoặc dependency manifest.
- Phiên bản scanner.
- Cấu hình build hoặc profile có ảnh hưởng tới kết quả cache.

Không nên dùng một cache key quá rộng khiến job mới lấy dữ liệu được tạo từ dependency hoặc cấu hình cũ. Cũng không nên coi cache hit là bằng chứng rằng phân tích mới đã hoàn tất.

Artifact kết quả cần gắn với evaluation identity riêng. Cache có thể bị xóa hoặc làm mới mà không thay đổi lịch sử phân tích đã lưu.

## 13. Ví dụ pipeline khái niệm có kiểm tra phiên bản

Pseudocode dưới đây minh họa luồng thực hiện, không phải cú pháp của một hệ thống CI cụ thể:

~~~text
on commit or pull_request:
    source_sha = immutable_commit_sha()
    target_sha = target_commit_sha_if_pr()
    config_digest = digest(scanner, profile, gate, baseline, exclusions)
    input_digest = digest(test_report, coverage_report, build_metadata)

    evaluation_key = hash(
        repository,
        source_sha,
        target_sha,
        config_digest,
        input_digest
    )

    run_id = new_execution_id()

    checkout_exact(source_sha)
    build_and_test()
    generate_reports()
    run_inspection()

    store_immutable_artifacts(
        evaluation_key,
        run_id,
        source_sha,
        reports
    )

    verify_artifacts()

    if pull_request:
        published = publish_if_pull_request_refs_match(
            pull_request_id,
            expected_source_sha = source_sha,
            expected_target_sha = target_sha,
            result = evaluation_key
        )
    else:
        published = publish_if_branch_head_matches(
            branch,
            expected_head = source_sha,
            result = evaluation_key
        )

    if not published:
        mark_result_superseded()
        keep_result_as_historical()
~~~

Các bước quan trọng là checkout đúng SHA, gắn cấu hình và input vào evaluation identity, lưu artifact riêng, rồi dùng thao tác publish nguyên tử để xác minh đúng source/target SHA của PR hoặc HEAD của branch trước khi cập nhật trạng thái hiện hành.

Trong triển khai thật, cần xử lý thêm việc nhánh đổi trong khoảng giữa bước kiểm tra và bước publish bằng transaction, CAS hoặc API commit-bound. Kiểm tra ở đầu job thôi chưa đủ.

## 14. Xử lý pipeline chạy đồng thời

Có thể có nhiều run đồng thời cho:

- Nhiều commit trên cùng branch.
- Nhiều cập nhật của cùng pull request.
- Một branch analysis và một PR analysis.
- Một run dùng profile cũ và một run dùng profile mới.
- Retry của cùng evaluation trong khi attempt trước chưa kết thúc.

Một số nguyên tắc:

1. Phân biệt lịch sử từng run với trạng thái hiện hành của branch/PR.
2. Dùng khóa riêng theo evaluation identity để tránh tạo bản ghi trùng.
3. Dùng CAS hoặc generation để ngăn writer cũ cập nhật sau writer mới.
4. Không dùng timestamp đơn lẻ làm thứ tự đáng tin cậy nếu đồng hồ runner có thể lệch.
5. Chỉ dùng concurrency cancellation khi có thể xác định run cũ không còn cần thiết; hủy job không thay thế kiểm tra stale result.
6. Giữ artifact của run đã hoàn tất để phục vụ audit, kể cả khi run đó không còn là trạng thái hiện hành.

Nếu dùng lock, khóa nên có phạm vi phù hợp như branch hoặc PR thay vì khóa toàn repository. Cần tránh deadlock và xử lý trường hợp worker chết khi giữ lock.

## 15. Kiểm tra tính idempotent bằng các tình huống cụ thể

Trước khi đưa pipeline vào sử dụng, nên kiểm tra các tình huống:

| Tình huống | Kết quả mong đợi |
|---|---|
| Upload cùng report hai lần | Không tạo artifact logic trùng hoặc ghi đè khác nội dung |
| Publish cùng evaluation hai lần | Một kết quả logic, có thể truy nguyên các lần thực thi |
| Retry sau timeout nhưng server đã nhận request | Không tạo comment, ticket hoặc notification trùng |
| Run A cũ kết thúc sau run B mới | A không ghi đè trạng thái hiện hành của B |
| PR source SHA thay đổi khi job đang chạy | Kết quả cũ được lưu lịch sử nhưng không cập nhật check hiện hành cho SHA mới |
| Target branch thay đổi khi job đang chạy | PR result được đánh dấu stale hoặc yêu cầu phân tích lại theo base mới |
| Quality Profile thay đổi trên cùng commit | Tạo evaluation identity mới |
| Scanner version thay đổi | Kết quả mới tách khỏi kết quả cũ và có thể so sánh có kiểm soát |
| Runner bị hủy sau khi lưu artifact nhưng trước publish | Retry có thể tiếp tục publish từ artifact đã xác minh |
| Gate Failed nhưng pipeline hoàn tất | Run Succeeded, gate Failed; không retry như lỗi hạ tầng |

Kiểm thử cạnh tranh nên mô phỏng hai run hoàn tất theo thứ tự ngược với thứ tự bắt đầu. Đây là cách dễ phát hiện lỗi stale update.

## 16. Quan sát và truy vết lần chạy

Log và metadata nên giúp người điều tra trả lời:

- Run nào đang xử lý commit nào?
- Attempt hiện tại là bao nhiêu?
- Evaluation Key nào được dùng?
- Scanner, profile, gate và baseline version nào đã áp dụng?
- Artifact nằm ở đâu và digest có khớp không?
- Trạng thái branch/PR lúc publish là gì?
- Vì sao kết quả được publish, bỏ qua hay đánh dấu superseded?
- Retry có lặp lại side effect không?

Các trường log hữu ích:

| Trường | Mục đích |
|---|---|
| repository_id | Nhận diện dự án |
| branch / pull_request_id | Ngữ cảnh CI |
| source_sha / target_sha | Phiên bản mã được đánh giá |
| run_id / attempt | Truy vết lần thực thi |
| evaluation_key | Nhận diện phép đánh giá logic |
| config_digest | Nhận diện cấu hình |
| artifact_digest | Xác minh nội dung báo cáo |
| publish_decision | Published, skipped, stale hoặc superseded |
| idempotency_key | Truy vết thao tác có side effect |

Không ghi secret, token hoặc dữ liệu nhạy cảm vào log chỉ để tăng khả năng truy vết. Dùng ID đã được làm sạch và liên kết tới nơi lưu trữ có kiểm soát quyền.

## 17. Những lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Cách phòng tránh |
|---|---|---|
| Dùng branch name làm định danh kết quả | Job cũ có thể ghi trạng thái cho commit mới | Gắn kết quả với commit SHA và kiểm tra HEAD |
| Mọi lần chạy ghi vào `latest/` | Artifact bị ghi đè hoặc trộn giữa các commit | Lưu artifact bất biến theo evaluation/run identity |
| Mỗi retry luôn tạo comment mới | Pull request có nhiều thông báo giống nhau | Upsert hoặc deduplicate comment |
| Không tách run ID và evaluation key | Khó phân biệt retry với phép đánh giá mới | Lưu logical identity và execution identity riêng |
| Dùng timestamp để chọn kết quả mới nhất | Run cũ hoàn tất muộn có thể thắng | So sánh SHA hoặc generation của branch |
| Coi pipeline success là Quality Gate pass | Báo cáo trạng thái chất lượng sai | Tách run state và gate state |
| Retry mọi lỗi | Lặp vô hạn finding hoặc tác động bên ngoài | Phân loại lỗi tạm thời và lỗi logic/policy |
| Không pin scanner/profile | Cùng commit nhưng kết quả khác khó giải thích | Ghi version và config digest |
| Kiểm tra HEAD rồi ghi không nguyên tử | Branch có thể đổi giữa hai thao tác | Dùng CAS, transaction hoặc API commit-bound |
| Bỏ artifact khi run stale | Mất bằng chứng lịch sử | Giữ kết quả cũ nhưng không cập nhật trạng thái hiện hành |

## 18. Checklist thiết kế pipeline chạy lại an toàn

- [ ] Phân biệt retry, rerun, rebuild, re-analysis và run cho commit mới.
- [ ] Mỗi evaluation gắn với repository, commit SHA và target/base SHA nếu là PR.
- [ ] Scanner, profile, gate, baseline, scope và input report được định danh.
- [ ] Evaluation Key tách biệt với Run ID và Attempt.
- [ ] Artifact được lưu bất biến và có digest để xác minh.
- [ ] Upload, publish, comment và notification có cơ chế idempotency/deduplication.
- [ ] Trạng thái branch chỉ cập nhật khi commit được phân tích vẫn là HEAD hiện tại.
- [ ] Trạng thái PR kiểm tra cả source SHA và target SHA.
- [ ] Cập nhật trạng thái dùng CAS, transaction hoặc cơ chế tương đương.
- [ ] Run cũ được lưu lịch sử và đánh dấu stale/superseded khi cần.
- [ ] Pipeline run, analysis, Quality Gate và artifact publication có trạng thái riêng.
- [ ] Retry có giới hạn, backoff và phân loại lỗi.
- [ ] Build/test có đầu vào ổn định; cache key bao gồm phiên bản và dependency phù hợp.
- [ ] Có kiểm thử hai run hoàn tất sai thứ tự và retry sau timeout.
- [ ] Log truy vết được run, evaluation, config, artifact và quyết định publish mà không lộ secrets.

## Kết luận

Chạy lại an toàn đòi hỏi pipeline nhận diện được cùng một phép đánh giá logic, lưu kết quả theo phiên bản bất biến và không để một job cũ ghi đè trạng thái của commit mới. Evaluation Key giúp nhận diện đầu vào logic; Run ID và Attempt giúp truy vết từng lần thực thi; commit SHA, target SHA và cấu hình phân tích giúp xác định đúng phiên bản được đánh giá.

Khi kết hợp idempotency key, artifact bất biến, upsert, compare-and-set và kiểm tra HEAD tại thời điểm publish, retry có thể lặp mà không nhân đôi side effect hoặc cập nhật nhầm trạng thái. Tách trạng thái pipeline, analysis và Quality Gate giúp nhóm phân biệt lỗi hạ tầng với vấn đề chất lượng, đồng thời giữ được lịch sử và bằng chứng có thể truy nguyên qua mỗi lần chạy.

