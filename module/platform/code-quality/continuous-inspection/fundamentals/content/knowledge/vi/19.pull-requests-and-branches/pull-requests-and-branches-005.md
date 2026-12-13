# Status check, commit status và phản hồi gắn vào dòng mã

Khi một pull request (PR) được tạo, người viết cần biết build và kiểm tra chất lượng đã chạy đến đâu, có điều kiện nào không đạt và đoạn mã nào cần sửa. Một trạng thái màu xanh hoặc đỏ ở đầu PR giúp biết kết quả tổng thể, nhưng thường chưa đủ để giải thích nguyên nhân. Reviewer cần có thể mở đúng log, xem finding của quality gate và đọc nhận xét ngay tại dòng mã liên quan.

Trong quy trình này có ba cơ chế thường gặp: **commit status** ghi nhận kết quả của một kiểm tra gắn với commit; **status check/check run** trình bày trạng thái và kết quả của một job hoặc workflow; **inline review comment/annotation** đưa phản hồi vào file và dòng mã cụ thể. Chúng bổ sung cho nhau nhưng có ý nghĩa và vòng đời khác nhau. Bài học này thuộc phạm vi **CODE_QUALITY_CONTINUOUS_INSPECTION_FUNDAMENTALS**, hướng dẫn cách phân biệt, liên kết và sử dụng chúng trong continuous inspection, PR review và CI.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt commit status, status check/check run, pipeline/job status và inline review comment.
- Giải thích vì sao trạng thái cần gắn với đúng commit SHA và PR revision.
- Hiểu các trạng thái queued, in progress, success, failure, error, cancelled và skipped.
- Thiết kế required checks để bảo vệ nhánh chính và quality gate.
- Đưa finding từ static analysis, test và coverage vào summary hoặc annotation phù hợp.
- Gắn phản hồi với đúng file, dòng và phiên bản diff.
- Quản lý comment lỗi thời khi PR được cập nhật hoặc rebase.
- Tránh các lỗi thường gặp như status cũ, check trùng tên, report thiếu hoặc annotation không đúng vị trí.
- Thiết kế phản hồi có thể hành động, truy vết được và hữu ích cho developer.

## 2. Ba cơ chế phản hồi cần phân biệt

| Cơ chế | Mục đích | Phạm vi gắn kết | Ví dụ |
|---|---|---|---|
| **Commit status** | Ghi nhận kết quả của một kiểm tra trên một commit. | Commit SHA và một context/name do hệ thống kiểm tra cung cấp. | `code-quality / success` cho một commit. |
| **Status check / check run** | Hiển thị trạng thái thực thi, kết quả và thông tin chi tiết của một lần kiểm tra. | Commit hoặc PR revision; có thể gồm workflow/job, log và annotations. | Job `static-analysis` đang chạy, sau đó hoàn tất với kết quả failure. |
| **Inline review comment / annotation** | Đưa nhận xét vào vị trí mã cụ thể để người viết và reviewer hiểu vấn đề ở đúng ngữ cảnh. | File, dòng hoặc vùng diff của một revision. | Nhận xét tại dòng gọi API không an toàn hoặc nhánh chưa được test. |

Commit status thường là một tín hiệu gọn về kết quả. Check run có thể cung cấp vòng đời chi tiết hơn, log, summary và annotations. Inline comment tập trung vào vị trí và lý do cần xem xét. Một finding có thể xuất hiện trong report scanner, được tổng hợp thành check result và đồng thời được hiển thị như annotation ở dòng mã.

### Không đồng nhất trạng thái với nhận xét

Một check có thể fail vì quality gate không đạt dù không có inline comment nào được tạo, ví dụ coverage mã mới thấp hơn ngưỡng. Ngược lại, một inline comment có thể chỉ là advisory và không làm check fail. Cần công bố rõ comment nào mang tính tham khảo, comment nào liên quan đến điều kiện blocking.

## 3. Commit status – kết quả gắn với commit

Commit status là tín hiệu cho biết một kiểm tra cụ thể đã thành công, thất bại hoặc đang chờ trên một commit. Trong nhiều hệ thống quản lý mã, status được nhận diện bằng context hoặc tên kiểm tra để phân biệt các job khác nhau.

Ví dụ các context:

- `build / compile`
- `tests / unit`
- `quality / static-analysis`
- `quality / gate`

Một commit có thể có nhiều status từ các hệ thống khác nhau. Repository dùng các status này để hiển thị kết quả và, nếu cấu hình bảo vệ nhánh yêu cầu, dùng chúng làm điều kiện trước khi merge.

### Vì sao phải gắn với commit SHA?

SHA xác định nội dung commit cụ thể. Khi developer thêm commit mới, sửa code hoặc rebase branch, PR có thể chuyển sang một SHA khác. Kết quả của SHA cũ không chứng minh SHA mới đã được kiểm tra.

Ví dụ:

1. PR revision A có SHA `abc123`; CI chạy test và trả success.
2. Developer push thêm commit tạo revision B với SHA `def456`.
3. Status success của `abc123` vẫn mô tả kết quả trên revision A.
4. CI cần chạy lại trên `def456`; PR chỉ nên được xem là đủ điều kiện khi các required checks tương ứng revision hiện tại đạt.

Không nên gắn status của một run cũ vào SHA mới chỉ để làm PR xanh. Nếu một hệ thống dùng synthetic merge commit hoặc merge ref, cần hiểu provider đang đánh giá SHA nào và hiển thị đúng revision trong log/report.

### Context/name phải ổn định và duy nhất

Tên check cần phân biệt được mục đích. Nếu hai workflow độc lập cùng gửi status với một context giống nhau, kết quả có thể bị ghi đè hoặc gây nhầm lẫn tùy nền tảng. Nên dùng tên có namespace hoặc tên job rõ ràng, ví dụ `quality / unit-tests` và `quality / gate`.

Khi đổi tên check, cần cập nhật branch protection hoặc required-check policy. Nếu policy vẫn yêu cầu tên cũ, PR có thể chờ vô hạn một check không còn được phát ra.

## 4. Status check và check run

Status check là cách repository hiển thị kết quả của một kiểm tra. Trên một số nền tảng, check run là đối tượng chi tiết hơn commit status, có thể chứa trạng thái thực thi, kết luận, summary, log và annotations. Các nền tảng khác dùng pipeline/job status hoặc commit status với cấu trúc riêng.

Một check run thường có các phần:

- **Name:** tên job hoặc loại kiểm tra.
- **Head SHA:** commit mà kết quả áp dụng.
- **Status:** trạng thái đang chạy hay đã kết thúc.
- **Conclusion/result:** kết luận cuối cùng khi hoàn tất.
- **Started/completed time:** thời điểm bắt đầu và kết thúc.
- **Summary/details URL:** giải thích và liên kết đến report hoặc log.
- **Annotations:** finding có vị trí cụ thể trong file.

Tên field và tập trạng thái cụ thể tùy API/provider. Thiết kế pipeline cần dùng đúng khái niệm của nền tảng thay vì giả định mọi provider có cùng schema.

### Status và conclusion là hai chiều khác nhau

Ở các API có check-run lifecycle, `status` mô tả job đang ở giai đoạn nào, còn `conclusion` mô tả kết quả sau khi hoàn tất. Ví dụ, một check có thể có status `completed` và conclusion `success`, `failure`, `cancelled`, `timed_out` hoặc một kết luận tương đương tùy nền tảng. Không nên gán conclusion cuối cùng khi job vẫn đang chạy.

## 5. Các trạng thái thường gặp

| Trạng thái | Ý nghĩa | Cách diễn giải trong PR |
|---|---|---|
| **Queued / Pending** | Đã được lên lịch hoặc đang chờ runner/hệ thống xử lý. | Chưa có kết quả cuối; PR tiếp tục chờ required check. |
| **In progress / Running** | Job đang thực thi. | Chưa được xem là pass. |
| **Success / Passed** | Job hoàn tất và đạt điều kiện đã định nghĩa. | Có thể thỏa required check tương ứng. |
| **Failure / Failed** | Job chạy được nhưng kiểm tra không đạt. | Cần sửa test, finding hoặc điều kiện quality gate. |
| **Error** | Không thể hoàn tất do lỗi runner, dịch vụ, cấu hình hoặc giao tiếp. | Chưa có kết quả chất lượng đáng tin cậy; điều tra hoặc retry theo policy. |
| **Cancelled** | Job bị hủy trước khi hoàn tất. | Không được coi là pass; cần xác định có run thay thế hay không. |
| **Skipped / Not applicable** | Job không chạy do điều kiện skip hoặc không áp dụng. | Cần xác minh skip đúng policy; required check có thể vẫn chưa được thỏa. |
| **Neutral / Advisory** | Hoàn tất nhưng không đưa ra pass/fail bắt buộc hoặc chỉ mang tính thông tin. | Hiển thị kết quả và ý nghĩa theo chính sách repository. |

Tên trạng thái có thể khác nhau giữa GitHub, GitLab, Bitbucket hoặc hệ thống CI khác. Điều quan trọng là phân biệt “đang chạy”, “đã chạy và không đạt”, “không chạy được” và “không áp dụng”. Không nên tự chuyển error, cancelled hoặc unknown thành success.

## 6. Required checks và bảo vệ nhánh

Branch protection hoặc merge policy có thể yêu cầu một tập check phải hoàn tất thành công trước khi cho phép merge. Những check này thường được gọi là required checks hoặc required status checks.

Ví dụ chính sách:

- Build phải thành công.
- Unit test bắt buộc phải pass.
- Static analysis phải hoàn tất và quality gate không có blocking finding mới.
- Coverage report phải hợp lệ và coverage mã mới đạt ngưỡng đã thống nhất.
- Approval review phải đạt yêu cầu của repository.

### Chọn check nào là required?

Chỉ đưa check có ý nghĩa bảo vệ chất lượng và có vận hành ổn định vào required set. Một check required cần:

- Có owner và mục đích rõ.
- Được phát ra nhất quán trên mọi loại PR áp dụng.
- Gắn với đúng commit SHA.
- Có trạng thái kết thúc rõ và không pass khi thiếu dữ liệu.
- Có log/report giúp developer khắc phục.
- Có quy trình khi runner hoặc dịch vụ ngoài gặp sự cố.

Nếu một check chỉ chạy cho một số đường dẫn, cần bảo đảm policy xử lý skip phù hợp. Nếu required check không được phát ra vì path filter, PR có thể bị treo. Có thể dùng một orchestration check luôn chạy để tổng hợp kết quả các job có điều kiện.

### Required check không thay thế review

Check tự động có thể phát hiện nhiều lỗi nhưng không hiểu đầy đủ ý nghĩa nghiệp vụ, trade-off thiết kế hoặc yêu cầu sản phẩm. Reviewer vẫn cần đánh giá kiến trúc, contract, khả năng bảo trì và các quyết định không thể tự động hóa.

## 7. Inline review comment và annotation

Inline comment là nhận xét được gắn với file và dòng mã cụ thể. Nó giúp người đọc xem vấn đề ngay tại nơi xảy ra, giảm thời gian tìm kiếm trong log tổng quát.

Có thể dùng inline feedback cho:

- Finding từ static analysis có vị trí chính xác.
- Nhánh logic quan trọng chưa được test.
- Rủi ro bảo mật tại một lời gọi API hoặc luồng dữ liệu.
- Vi phạm contract hoặc điều kiện nullability.
- Gợi ý cải thiện maintainability có liên quan trực tiếp đến dòng mã.
- Câu hỏi reviewer cần tác giả giải thích ngay tại đoạn code.

### Annotation tự động và review comment của con người

Hai loại này có thể hiển thị tương tự nhưng khác nguồn và mục đích:

| Loại | Nguồn | Mục đích | Vòng đời |
|---|---|---|---|
| **Automated annotation** | Scanner, linter, test/coverage tool hoặc CI. | Hiển thị finding theo rule và vị trí. | Được tạo/cập nhật theo mỗi lần phân tích; có thể biến mất khi finding được xử lý. |
| **Review comment** | Reviewer hoặc người tham gia PR. | Trao đổi, hỏi đáp, yêu cầu thay đổi hoặc ghi nhận quyết định. | Có thể có thread, reply, resolve và lịch sử trao đổi. |
| **General PR comment** | Người hoặc bot. | Tóm tắt kết quả, hướng dẫn hoặc trao đổi tổng thể. | Gắn với PR thay vì một dòng cụ thể. |

Không nên dùng automated annotation để giả danh reviewer hoặc tạo ra hàng loạt thread lặp lại trên mỗi lần CI chạy. Bot cần được nhận diện rõ, có link đến rule và report nguồn.

## 8. Gắn annotation đúng vào diff

Để comment xuất hiện đúng chỗ, hệ thống thường cần biết:

- Đường dẫn file trong repository.
- Dòng bắt đầu và có thể cả dòng kết thúc.
- Phiên bản diff hoặc commit mà vị trí đó thuộc về.
- Phía của diff (file cũ hay file mới) nếu API yêu cầu.
- Nội dung finding, severity hoặc category.
- Rule ID và link giải thích khi phù hợp.

### Vì sao comment có thể trở thành outdated?

Khi developer sửa file, thêm commit, rebase hoặc đổi diff, dòng được comment có thể không còn tồn tại hoặc đã chuyển vị trí. Nền tảng có thể đánh dấu thread là outdated, hiển thị vị trí cũ hoặc không cho tạo annotation mới trên dòng không thuộc diff hiện tại.

Bot nên dùng vị trí từ report của đúng revision và xác minh line nằm trong diff mà provider hỗ trợ. Không nên lấy line number từ report cũ rồi gửi vào PR mới. Nếu finding vẫn tồn tại nhưng dòng đã di chuyển, cần phân tích lại và tạo annotation mới theo vị trí hiện tại; không tạo comment trùng chỉ vì số dòng thay đổi.

### Comment trên dòng mới và dòng cũ

Một số API chỉ cho phép tạo review comment trên dòng thuộc diff. Finding nằm ở dòng không thay đổi có thể cần hiển thị trong summary hoặc report, thay vì inline comment. Một số nền tảng hỗ trợ discussion trên file hoặc vị trí ngoài diff với semantics khác. Hãy tuân theo giới hạn API và không ép annotation vào vị trí không hợp lệ.

## 9. Nội dung của một inline comment hữu ích

Một comment tốt cần giúp người viết hiểu vấn đề và hành động tiếp theo.

Nên có:

1. **Vấn đề cụ thể:** điều gì đáng lo và biểu hiện ở dòng này.
2. **Tác động:** vì sao nó quan trọng trong ngữ cảnh hiện tại.
3. **Điều kiện xảy ra:** khi nào lỗi hoặc rủi ro có thể xuất hiện.
4. **Hướng xử lý:** gợi ý sửa hoặc tài liệu để tìm hiểu thêm.
5. **Nguồn:** rule ID, analyzer và link report nếu cần.

Ví dụ:

> **Possible SQL injection – High**
>
> Giá trị `customerId` đến từ request đang được nối trực tiếp vào câu truy vấn. Hãy dùng parameter binding để dữ liệu đầu vào không bị diễn giải như một phần của SQL. Xem rule `java:S3649` và report của lần phân tích này để biết thêm ngữ cảnh.

Ví dụ trên chỉ minh họa cấu trúc comment; rule ID cần được xác minh theo analyzer đang dùng. Comment tự động nên tránh khẳng định exploit chắc chắn nếu analyzer mới chỉ phát hiện một pattern chưa được xác minh.

### Tránh comment gây nhiễu

- Không lặp lại cùng một finding ở mỗi job nếu cùng report đã có annotation.
- Không viết nhận xét chung chung như “code chưa tốt” hoặc “hãy refactor”.
- Không đưa toàn bộ stack trace hoặc report dài vào inline comment.
- Không tạo comment cho từng dòng nếu một finding thuộc cùng một nguyên nhân gốc.
- Không dùng comment advisory với giọng điệu bắt buộc nếu policy không chặn.
- Không để bot và reviewer tạo nhiều thread trùng nhau.

## 10. Kết nối finding, check result và inline feedback

Một luồng hợp lý có thể hoạt động như sau:

```mermaid
flowchart TD
    A[PR revision / commit SHA] --> B[CI build và test]
    B --> C[Static analysis và coverage]
    C --> D[Validate report và line mapping]
    D --> E[Quality gate]
    E --> F[Publish status/check result]
    D --> G[Publish annotations hoặc inline feedback]
    F --> H[Branch protection]
    G --> I[Developer sửa tại vị trí]
    I --> J[Commit mới và chạy lại CI]
    J --> A
```

Trong luồng này:

- Status/check result cho biết trạng thái tổng thể và có thể chặn merge.
- Summary cung cấp số lượng finding, metric và điều kiện gate.
- Inline annotations đưa người viết đến đúng dòng cần xem.
- Link report cho phép mở chi tiết đầy đủ và truy vết analysis ID.

Nếu gate fail do coverage, không nhất thiết có một dòng code cụ thể để comment. Hãy hiển thị summary với metric hiện tại, ngưỡng và link đến file/nhánh chưa được cover. Nếu gate fail do vulnerability ở một dòng cụ thể, có thể vừa tạo blocking check vừa tạo annotation tương ứng.

## 11. Thiết kế check name, context và trạng thái ổn định

Một repository có thể có nhiều workflow, job và analyzer. Tên check cần dễ hiểu, ổn định và không xung đột.

Ví dụ cấu trúc tên:

| Tên check | Phạm vi |
|---|---|
| `ci / build` | Biên dịch/đóng gói. |
| `ci / unit-tests` | Unit tests bắt buộc. |
| `quality / static-analysis` | Phân tích rule và findings. |
| `quality / coverage` | Xác minh coverage report và metric. |
| `quality / gate` | Quyết định pass/fail theo policy. |

### Các quy tắc vận hành

- Không đổi tên check thường xuyên nếu chưa cập nhật required-check configuration.
- Không để nhiều workflow cùng ghi một context nhưng mang ý nghĩa khác nhau.
- Dùng một check tổng hợp nếu nhiều job có điều kiện chạy khác nhau.
- Phát trạng thái pending/in progress sớm để PR thể hiện công việc đang chạy.
- Chỉ phát success sau khi report bắt buộc được xác minh và policy hoàn tất.
- Nếu run cũ bị thay thế, bảo đảm PR nhận kết quả của revision mới nhất.
- Khi job bị cancel do push commit mới, hiển thị trạng thái cancelled và chờ run mới.

## 12. Xử lý PR cập nhật, rebase và nhiều lần chạy

PR là đối tượng thay đổi theo thời gian. Một PR có thể có nhiều commit, nhiều lần CI chạy và nhiều review thread.

### Push commit mới

Khi tác giả push commit mới:

- CI cần chạy lại các check áp dụng cho SHA mới.
- Status cũ vẫn thuộc SHA cũ; không được dùng thay cho kết quả mới.
- Annotation cần được tính lại từ report mới.
- Comment cũ có thể được đánh dấu outdated hoặc vẫn tồn tại như lịch sử trao đổi.

### Rebase

Rebase có thể tạo SHA mới ngay cả khi thay đổi nội dung tương đương. Các required checks cần hoàn tất trên revision mà nền tảng dùng để quyết định merge. Không tái sử dụng status cũ nếu provider yêu cầu check trên SHA mới.

### Rerun job

Rerun cùng một workflow có thể tạo attempt mới cho cùng commit. Report nên ghi run ID/attempt và tool version để phân biệt. Nếu rerun thành công sau một lỗi hạ tầng, cần giữ lịch sử attempt để reviewer hiểu kết quả cuối cùng.

### Nhiều lần phân tích scanner

Một PR có thể có scanner chạy khi push, khi mở PR và khi merge queue. Hãy định nghĩa run nào là nguồn có thẩm quyền, cách thay thế status cũ và cách tránh annotation trùng. Summary cần nêu commit SHA và analysis ID.

## 13. Phân biệt comment, review request và resolve thread

Một inline review comment có thể là câu hỏi, đề xuất hoặc yêu cầu thay đổi. Tùy nền tảng, thread có thể được reply, resolve hoặc reopen. Resolve thread không nhất thiết có nghĩa finding từ analyzer đã biến mất.

Ví dụ:

- Reviewer resolve một thread sau khi tác giả giải thích quyết định thiết kế. Đây là trạng thái trao đổi của review.
- Scanner vẫn phát hiện cùng vulnerability ở commit mới. Required check vẫn phải fail theo policy.
- Tác giả sửa code và scanner không còn phát hiện finding. Bot có thể cập nhật summary/check; thread cũ được giữ như lịch sử hoặc được xử lý theo quy tắc của nhóm.

Không nên xem việc resolve comment là bằng chứng remediation. Việc đóng finding cần được xác minh qua source revision và lần phân tích mới.

## 14. Phản hồi từ các công cụ continuous inspection

| Nguồn | Status/check | Inline feedback phù hợp |
|---|---|---|
| **Build/compiler** | Build pass/fail và link log. | Lỗi compile có thể gắn với file/dòng nếu compiler cung cấp source location. |
| **Unit/integration tests** | Test suite pass/fail/error và summary. | Test failure có thể liên kết đến test file hoặc source location khi có mapping rõ. |
| **Static analysis** | Finding count, quality gate result và analysis link. | Finding có location chính xác và có thể hành động. |
| **Coverage** | Coverage metric và ngưỡng gate. | Có thể annotation vùng mã mới chưa được cover nếu công cụ hỗ trợ; nếu không, dùng summary/file report. |
| **Duplication** | Duplicated lines/blocks và threshold. | Gắn vị trí clone group hoặc link đến các đoạn liên quan. |
| **Complexity** | Metric theo function/class và threshold. | Gắn comment tại hàm có complexity cao khi vị trí nằm trong diff và có gợi ý cụ thể. |
| **Architecture tests** | Pass/fail theo rule dependency. | Thường summary hoặc link đến dependency path; inline chỉ khi có vị trí source rõ. |

Không phải mọi metric đều có vị trí dòng phù hợp. Đừng tạo inline comment giả tạo cho một metric tổng hợp; hãy đưa nó vào check summary hoặc report chi tiết.

## 15. Ví dụ tích hợp CI với status và annotation

Giả sử PR thêm một endpoint tra cứu đơn hàng. CI chạy build, unit tests, static analysis và coverage.

Kết quả:

- `ci / build`: success trên SHA hiện tại.
- `ci / unit-tests`: success; test report có 124 test, không có failure.
- `quality / static-analysis`: completed với 1 vulnerability finding và 2 advisory findings.
- `quality / coverage`: report hợp lệ; coverage mã mới 78%, ngưỡng của repository là 80%.
- `quality / gate`: failure vì có vulnerability blocking và coverage chưa đạt ngưỡng.

PR hiển thị hai inline annotations:

1. Tại dòng tạo truy vấn, bot mô tả nguy cơ injection, điều kiện kích hoạt và hướng parameter binding.
2. Tại một hàm mới, bot chỉ ra nhánh lỗi chưa được cover nếu report hỗ trợ location chính xác.

Phần summary ghi rõ coverage 78% so với ngưỡng 80%, link đến report và commit SHA. Hai advisory findings được hiển thị riêng, không làm tăng số điều kiện blocking. Developer sửa truy vấn, bổ sung test cho nhánh lỗi và push commit mới. CI chạy lại trên SHA mới; check cũ vẫn là lịch sử của revision trước. Gate chỉ pass khi các report mới đầy đủ và tất cả điều kiện bắt buộc đạt.

## 16. Bảo mật và quyền khi publish status/comment

CI bot thường cần quyền đọc repository, ghi status/check và có thể tạo review comments. Hãy cấp quyền tối thiểu theo chức năng.

- Tách quyền đọc source/report khỏi quyền ghi status hoặc comment khi có thể.
- Chỉ cấp quyền tạo review comment cho workflow thực sự cần annotation.
- Không đưa token hoặc secret vào inline comment, summary hay log.
- Với PR từ fork hoặc nguồn không tin cậy, tuân theo cơ chế bảo vệ secret và quyền của nền tảng.
- Không thực thi script do PR không tin cậy cung cấp trong job có quyền ghi repository mà không có kiểm soát phù hợp.
- Ghi nhận bot identity, workflow/run ID và nguồn report để có thể audit.
- Hạn chế nội dung comment chứa dữ liệu nhạy cảm hoặc thông tin nội bộ không nên công khai.

Nếu bot không có quyền tạo inline comment, vẫn có thể publish check summary và link đến report theo quyền được cấp. Không nên mở rộng token thành quyền ghi toàn repository chỉ để hiển thị một annotation.

## 17. Điều tra lỗi status và annotation

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| PR vẫn pending dù CI đã xong | Required check name không khớp, status không gửi lên đúng SHA hoặc check bị skip. | Kiểm tra required-check name, head SHA và event/run metadata. |
| PR xanh dù report có finding blocking | Gate không được nối với required check hoặc lỗi được đổi thành success. | Kiểm tra mapping giữa scanner result, gate và status publisher. |
| Status mới bị kết quả cũ ghi đè | Nhiều workflow dùng cùng context hoặc gửi status không đúng revision. | Kiểm tra check name/context, SHA và run ordering. |
| Inline comment không xuất hiện | Dòng không thuộc diff, path sai hoặc token thiếu quyền. | Kiểm tra diff anchor, API response và permission. |
| Comment xuất hiện ở dòng sai | Report thuộc commit khác hoặc line mapping bị thay đổi. | Đối chiếu analysis SHA, source revision và diff version. |
| Comment cũ vẫn còn sau khi sửa | Thread là lịch sử review hoặc bot không quản lý lifecycle annotation. | Phân biệt thread người dùng với annotation tự động; xem report mới. |
| Có nhiều comment giống nhau | Mỗi rerun tạo annotation mới mà không đối chiếu finding identity. | Dùng rule ID, path, line/range, fingerprint và analysis revision để deduplicate. |
| Check không chạy cho một số PR | Path filter hoặc điều kiện workflow bỏ qua required job. | Kiểm tra điều kiện trigger và orchestration check. |
| Scanner report rỗng nhưng status success | Scanner không nhận source hoặc report không được validate. | Kiểm tra file count, scope, report validity và success criteria. |

## 18. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Nhầm commit status với inline comment. | Một kết quả pass/fail không giải thích được finding tại dòng mã. | Dùng status/check cho kết quả và annotation cho vị trí. |
| Gắn status cũ vào commit mới. | PR có thể merge mà revision mới chưa được kiểm tra. | Gắn mọi kết quả với đúng SHA và chạy lại sau push/rebase. |
| Dùng check name trùng cho nhiều job. | Kết quả bị ghi đè hoặc required check mơ hồ. | Đặt tên/context ổn định và duy nhất. |
| Coi error hoặc skipped là success. | PR có thể merge khi chưa có kết quả bắt buộc. | Phân biệt trạng thái và xác minh điều kiện skip. |
| Tạo annotation từ report cũ. | Comment trỏ sai dòng hoặc ngoài diff. | Tính lại vị trí từ report của revision hiện tại. |
| Comment mọi metric tổng hợp như inline finding. | PR bị nhiễu bởi comment không có vị trí hành động. | Dùng summary/report cho metric không có location rõ. |
| Tạo lại cùng comment ở mỗi lần CI chạy. | Bot spam và reviewer mất niềm tin. | Deduplicate theo finding identity và quản lý lifecycle. |
| Xem resolve thread là finding đã sửa. | Quality gate có thể vẫn còn vi phạm. | Chỉ đóng finding sau khi scan lại revision mới. |
| Cấp token quá rộng cho bot. | Tăng rủi ro khi xử lý PR không tin cậy. | Dùng quyền tối thiểu và tách job có quyền ghi. |

## 19. Checklist thiết kế status check và inline feedback

### Commit status và check run

- [ ] Mỗi check có tên/context rõ ràng và không xung đột.
- [ ] Kết quả gắn với đúng commit SHA và PR revision.
- [ ] Status đang chạy và conclusion cuối được phân biệt.
- [ ] Pass, fail, error, cancelled, skipped và unknown có cách xử lý rõ.
- [ ] Required checks được đồng bộ với branch protection/merge policy.
- [ ] Check summary nêu điều kiện đạt/không đạt và link report.

### Inline feedback

- [ ] Annotation lấy từ report của đúng revision.
- [ ] File path và line/range hợp lệ với diff hiện tại.
- [ ] Comment nêu vấn đề, tác động, điều kiện và hướng xử lý.
- [ ] Advisory và blocking được phân biệt.
- [ ] Finding trùng được deduplicate; comment cũ có lifecycle rõ.
- [ ] Metric không có vị trí cụ thể được hiển thị trong summary/report.

### Vận hành và bảo mật

- [ ] Push mới/rebase làm các check cần thiết chạy lại trên SHA mới.
- [ ] Check bị skip có lý do và không làm required check treo ngoài dự kiến.
- [ ] Rerun và nhiều workflow không ghi đè status sai cách.
- [ ] Bot có quyền tối thiểu; token và dữ liệu nhạy cảm không xuất hiện trong comment/log.
- [ ] Có log, run ID, analysis ID và cách điều tra status/comment sai.
- [ ] Finding chỉ được đóng sau khi có bằng chứng từ report mới.

Commit status và status check cho biết một revision đã được kiểm tra đến đâu và có đạt điều kiện bắt buộc hay không. Inline review comment đưa phản hồi đến đúng vị trí mã để developer hiểu và xử lý. Khi cả hai được gắn với đúng SHA, có vòng đời rõ ràng, không nhầm error với success và có nội dung dễ hành động, PR trở thành nơi tập trung cả quyết định chất lượng lẫn bằng chứng cần thiết để cải thiện mã.
