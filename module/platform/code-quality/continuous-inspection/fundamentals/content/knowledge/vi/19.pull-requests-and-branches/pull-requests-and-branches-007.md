# Phân biệt kiểm tra đạt, bị bỏ qua, chưa chạy và không có kết quả

Trong module **CODE_QUALITY_CONTINUOUS_INSPECTION_FUNDAMENTALS**, nhóm tích hợp đánh giá chất lượng mã liên tục vào commit, pull request (PR) và CI bằng rule, quality profile, quality gate cùng các chỉ số coverage, duplication và complexity. Trên PR, trạng thái của từng check giúp reviewer biết kiểm tra nào đã chạy, kiểm tra nào đạt và còn điều kiện nào chưa được xác minh. Tuy nhiên, các trạng thái **Passed**, **Skipped**, **Not run** và **No result** mang ý nghĩa khác nhau.

Một PR có thể hiển thị màu xanh dù một job không được kích hoạt theo điều kiện; một job có thể bị skip có chủ đích vì loại thay đổi không cần kiểm tra; một job có thể đã chạy nhưng không gửi status về nền tảng; hoặc check Passed có thể thuộc commit cũ trước lần push mới nhất. Nếu nhóm gom tất cả các tình huống này thành “không lỗi”, merge policy có thể cho phép thay đổi đi qua mà không có đủ bằng chứng.

Bài học này giúp đọc đúng trạng thái kiểm tra trên PR và nhánh, phân biệt trạng thái thực thi với kết quả chất lượng, hiểu cách required checks ảnh hưởng đến merge, xử lý check bị skip hoặc không có kết quả, và thiết kế thông báo cùng quy trình điều tra có thể truy vết.

## 1. Vì sao trạng thái check cần được hiểu chính xác?

Một check trên PR có thể đại diện cho nhiều loại công việc:

- Build và compile.
- Unit test hoặc integration test.
- Lint và static analysis.
- Coverage report.
- Security và dependency scan.
- Continuous inspection và Quality Gate.
- Kiểm tra migration, API compatibility hoặc policy.
- Các bước xác minh thủ công hoặc phê duyệt.

Mỗi check có thể có vòng đời riêng. Một job được đưa vào hàng đợi chưa chạy; một job đang chạy chưa có kết luận; một job hoàn tất nhưng bị skip do điều kiện; một job chạy xong nhưng không publish status; một check có kết quả nhưng thuộc revision khác.

Trạng thái check là tín hiệu về quy trình. Để kết luận mã đạt chất lượng, cần biết check nào đã thực hiện, bằng chứng nào được tạo và kết quả có thuộc commit đang được review không.

### 1.1. Bốn câu hỏi cần tách biệt

Khi nhìn vào một PR, hãy trả lời riêng:

1. **Có được lên lịch không?** Workflow hoặc job có được kích hoạt cho sự kiện và nhánh này không?
2. **Có thực sự chạy không?** Job có được thực thi hay bị skip, cancel hoặc chưa được runner nhận?
3. **Có kết quả không?** Nền tảng có nhận được conclusion/status cuối cùng không?
4. **Kết quả có đạt không?** Bằng chứng hợp lệ có đáp ứng policy và quality gate không?

Một câu trả lời “xanh” chỉ có ý nghĩa khi biết nó phản ánh đúng check, revision và điều kiện bắt buộc. Đừng suy ra “đã kiểm tra” chỉ từ việc không nhìn thấy lỗi màu đỏ.

### 1.2. Execution status khác quality result

Nhiều hệ thống CI tách trạng thái thực thi khỏi kết luận cuối cùng. Tên trường có thể khác nhau, nhưng thường có hai khái niệm:

- **Status:** check đang queued, in progress hoặc completed.
- **Conclusion/result:** khi hoàn tất, check success, failure, skipped, cancelled, neutral hoặc trạng thái tương đương.

Ví dụ, một job có status completed nhưng conclusion là skipped. Điều đó có nghĩa hệ thống đã kết thúc xử lý job mà không thực hiện các lệnh kiểm tra của job. Nó không đồng nghĩa với một lần kiểm tra thành công.

## 2. Các trạng thái thường gặp

Tên hiển thị và cách xử lý merge có thể khác giữa Git hosting và CI provider. Bảng dưới đây mô tả ý nghĩa vận hành chung; cần đối chiếu với nền tảng đang dùng.

| Trạng thái | Ý nghĩa | Có bằng chứng kiểm tra hoàn tất không? |
|---|---|---|
| **Passed / Success** | Check đã chạy hoặc được xác nhận theo cơ chế hợp lệ và đạt điều kiện | Có, nếu report và revision hợp lệ |
| **Failed / Failure** | Check hoàn tất nhưng kiểm tra không đạt hoặc job thất bại | Có kết quả thất bại |
| **Skipped** | Job/check được nhận diện nhưng không thực thi do điều kiện hoặc chính sách skip | Không có bằng chứng từ phần kiểm tra bị skip |
| **Not run** | Không có lần thực thi được lên lịch hoặc không có job tương ứng cho sự kiện đó | Không |
| **Pending / Queued** | Check đang chờ runner hoặc chờ bắt đầu | Chưa |
| **In progress** | Job đang thực thi | Chưa có kết quả cuối |
| **No result / Missing status** | Không có conclusion/status cuối cùng mà PR cần nhận | Chưa thể kết luận |
| **Cancelled** | Lần chạy bị hủy trước khi hoàn tất | Không có kết quả hoàn chỉnh |
| **Timed out** | Job hoặc bước chờ vượt thời gian giới hạn | Không có kết quả hoàn chỉnh |
| **Neutral / Neutralized** | Nền tảng ghi nhận kết quả không mang tính pass/fail theo cách thông thường | Phải đọc chính sách và lý do |
| **Not applicable** | Check không áp dụng cho phạm vi đã xác minh | Chỉ hợp lệ khi có lý do và policy rõ |

Không nên áp dụng màu sắc hoặc tên trạng thái của một nền tảng cho nền tảng khác mà không kiểm tra semantics. Một provider có thể hiển thị neutral như một conclusion không chặn merge; provider khác có thể xử lý skipped check theo cấu hình required checks riêng.

## 3. Passed: kiểm tra đã hoàn tất và đạt

Passed hoặc Success thường có nghĩa check hoàn tất và không phát hiện điều kiện thất bại theo logic của check. Tuy nhiên, trạng thái này chỉ đáng tin khi check đã thực hiện đúng công việc và kiểm tra đúng revision.

### 3.1. Một check Passed cần có gì?

Tùy loại kiểm tra, bằng chứng có thể gồm:

- Build output được tạo từ commit hiện tại.
- Test report có các test suite bắt buộc và kết quả hợp lệ.
- Coverage report được tạo từ test của cùng revision.
- Scanner phân tích đúng project, branch và commit.
- Analysis server đã hoàn tất và công bố metric.
- Quality Gate result thuộc analysis hiện tại.
- Policy check sử dụng đúng cấu hình và dữ liệu.

Một job chỉ chạy lệnh echo success rồi trả exit code 0 không chứng minh build, test hay inspection đã chạy. CI có thể đánh dấu job Passed, nhưng nội dung job không đáp ứng mục tiêu kiểm soát.

### 3.2. Passed của build không phải Passed của Quality Gate

Ví dụ:

- **Gradle check Passed:** các task được nối vào check đã đạt theo cấu hình build.
- **Maven verify Passed:** các plugin goal đã bind vào lifecycle và không làm build thất bại.
- **Scanner upload Passed:** dữ liệu đã được gửi thành công.
- **Server Quality Gate Passed:** analysis hoàn tất và điều kiện quality gate đạt.

Đây là các kết quả khác nhau. Một PR có thể có build xanh nhưng Quality Gate chưa chạy; hoặc build thành công nhưng Quality Gate Failed vì New Code coverage thấp.

### 3.3. Check Passed nhưng report thiếu

Một job có thể được cấu hình không fail khi report không tồn tại, hoặc lệnh tạo report bị bỏ qua. Khi đó job vẫn có thể trả success nếu script không kiểm tra file.

Với report bắt buộc, cần thêm bước xác minh:
- File tồn tại.
- File không rỗng.
- Định dạng đọc được.
- Có dữ liệu tối thiểu.
- Report gắn với commit và pipeline run hiện tại.

Nếu không xác minh, trạng thái Passed chỉ phản ánh script kết thúc thành công, không chứng minh dữ liệu kiểm tra đã sẵn sàng.

## 4. Skipped: job đã bị bỏ qua theo điều kiện

Skipped thường có nghĩa job hoặc bước đã được nhận diện trong workflow nhưng không thực thi vì điều kiện không thỏa, dependency bị skip hoặc một chính sách điều khiển luồng yêu cầu bỏ qua.

Ví dụ:

- Job chỉ chạy khi thay đổi thư mục backend/, nhưng PR chỉ sửa tài liệu.
- Integration test chỉ chạy trên nhánh chính hoặc theo lịch.
- Job deploy chỉ chạy sau khi merge vào nhánh release.
- Một bước không chạy vì job phụ thuộc đã bị skip.
- Một nhánh điều kiện của workflow không được chọn.

Skipped có thể hoàn toàn hợp lệ nếu điều kiện skip đúng với chính sách. Nhưng nó không phải bằng chứng rằng phép kiểm tra đã chạy và đạt.

### 4.1. Skipped có thể hợp lệ khi nào?

Một job có thể được skip nếu:

- PR chỉ thay đổi tài liệu và policy đã xác định rõ không cần build ứng dụng.
- Một module không bị tác động và hệ thống có dependency analysis đáng tin cậy để chứng minh.
- Job chỉ áp dụng cho một loại branch hoặc release cụ thể.
- Kiểm tra đã được thay thế bởi một check khác có phạm vi tương đương và liên kết rõ.
- Một bước tùy chọn không liên quan đến loại thay đổi hiện tại.

Điều kiện skip cần có lý do có thể kiểm tra. Nếu chỉ dựa trên tên file hoặc path filter quá rộng, nhóm có thể bỏ sót thay đổi ảnh hưởng gián tiếp đến mã.

### 4.2. Skipped nguy hiểm khi check đó là bắt buộc

Giả sử PR sửa một thư viện dùng chung trong shared/, nhưng path filter chỉ kích hoạt backend test khi backend/ thay đổi. Các dịch vụ backend phụ thuộc thư viện có thể bị ảnh hưởng dù thư mục backend không thay đổi.

Nếu job test bị skip mà merge policy xem skipped là không chặn, PR có thể được merge mà không chạy regression test cần thiết.

Trước khi dùng path filter, cần xác định:
- Dependency graph giữa các module.
- Những tệp cấu hình ảnh hưởng build.
- Shared library và generated source.
- Build logic hoặc plugin chung.
- Tệp schema/API được nhiều module tiêu thụ.

### 4.3. Skipped khác Not applicable

Skipped mô tả một lần chạy không thực hiện job do điều kiện workflow. Not applicable là kết luận theo policy rằng phép kiểm tra không có ý nghĩa đối với phạm vi đó.

Ví dụ:
- Job coverage bị skip vì workflow không được kích hoạt: Skipped.
- Repository chỉ chứa tài liệu, policy xác định coverage không áp dụng: Not applicable.

Để ghi nhận N/A, hệ thống cần có căn cứ về loại project hoặc scope. Không nên biến một job bị skip do lỗi cấu hình thành N/A.

### 4.4. Skipped khác Passed

Một check Skipped không chứng minh các assertion hoặc rule đã được đánh giá. Nếu check là required, cần xác định provider xử lý trạng thái skipped như thế nào và có bước thay thế hay không.

Nếu policy yêu cầu kiểm tra phải chạy trên mọi PR, cách an toàn là thiết kế workflow để required check luôn phát ra kết quả cuối cùng. Khi không áp dụng, job có thể kết thúc với một trạng thái được policy cho phép kèm lý do N/A rõ ràng.

## 5. Not run: chưa có lần thực thi

Not run thường mô tả một kiểm tra chưa được lên lịch hoặc chưa được tạo cho sự kiện hiện tại. Khác với Skipped, có thể không có job instance nào để hiển thị conclusion.

Nguyên nhân thường gặp:

- Workflow trigger không bao gồm loại sự kiện PR hiện tại.
- Branch filter không khớp.
- Path filter loại sự kiện.
- Workflow file không tồn tại hoặc không hợp lệ ở revision được nền tảng dùng để xác định workflow.
- Job được đặt trong một workflow khác chưa được kích hoạt.
- CI integration hoặc webhook không gửi sự kiện.
- Quyền hoặc cấu hình repository ngăn workflow chạy.
- Một check được mong đợi trong branch protection nhưng nguồn check chưa được cấu hình.

### 5.1. Ví dụ workflow không được kích hoạt

Giả sử workflow chỉ lắng nghe push vào nhánh chính:

~~~yaml
on:
  push:
    branches:
      - main
~~~

Khi developer mở PR từ feature/refund, workflow này có thể không chạy vì không có trigger pull_request. Vì vậy, check không xuất hiện hoặc ở trạng thái expected/waiting tùy nền tảng và cấu hình bảo vệ nhánh.

Đây là vấn đề trigger, không phải kết quả test Passed hay Skipped.

### 5.2. Not run có thể làm required check bị chặn

Nếu branch protection yêu cầu một check name nhưng workflow không chạy hoặc không publish check đó, PR có thể bị giữ ở trạng thái chờ hoặc không đủ điều kiện merge. Điều này thường được biểu hiện như một check expected hoặc status chưa có, tùy provider.

Đừng giải quyết bằng cách bỏ required check ngay lập tức. Trước tiên xác minh:
- Tên check có đúng không?
- Workflow có trigger trên PR event không?
- Branch filter có khớp không?
- Check có chạy trên đúng commit SHA không?
- Có job nào được cấu hình để publish status tương ứng không?

### 5.3. Not run khác Skipped

- Not run: không có lần thực thi được tạo hoặc kích hoạt.
- Skipped: workflow/job đã được đánh giá nhưng điều kiện khiến phần việc không thực thi.
- Missing result: job có thể đã chạy, nhưng status cuối không được ghi nhận hoặc truyền về PR.

Cần xem event, workflow run, job history và check record để phân biệt. Chỉ nhìn trang tổng quan PR có thể không đủ.

## 6. No result hoặc Missing status: đã chờ kết quả nhưng không có kết luận

No result mô tả tình huống PR hoặc nền tảng CI không có kết quả cuối cùng cho một check được mong đợi. Đây là nhóm trạng thái cần điều tra kỹ vì nguyên nhân có thể nằm ở runner, integration, scanner, server hoặc logic publish status.

Một số nguyên nhân:

- Job bắt đầu nhưng runner bị mất kết nối.
- Process bị kill trước khi publish kết quả.
- Workflow kết thúc nhưng bước cập nhật status không chạy.
- Scanner upload dữ liệu nhưng không trả hoặc không lưu task ID.
- Server analysis vẫn Pending.
- Webhook từ hệ thống phân tích không đến PR.
- Token thiếu quyền cập nhật check.
- Job bị timeout hoặc cancel.
- Tên check hoặc commit SHA được gửi sai.
- Artifact bị thiếu khiến bước tổng hợp không thể đưa ra quyết định.

### 6.1. Phân biệt Missing status với Missing artifact

Hai tình huống có liên quan nhưng không giống nhau:

- **Missing artifact:** job cần report nhưng file không được tạo, publish hoặc tải về.
- **Missing status:** nền tảng PR không nhận được conclusion của check.

Một job có thể có artifact nhưng không publish status do lỗi integration. Ngược lại, job có thể publish trạng thái Failed vì report thiếu. Cần kiểm tra cả lịch sử job và artifact store.

### 6.2. Không dùng status cũ để thay thế

Nếu lần phân tích mới không có kết quả, PR không nên lấy Quality Gate Passed của commit trước. Status cũ có thể thuộc revision khác hoặc cấu hình policy khác.

Cần liên kết:
- Check run ID.
- Commit SHA.
- Pipeline run ID.
- Analysis task ID.
- Project và branch.
- Thời điểm bắt đầu/kết thúc.

Nếu không thể xác nhận các định danh khớp, không dùng kết quả đó làm bằng chứng cho PR hiện tại.

### 6.3. Xử lý Missing status

Một quy trình điều tra:

1. Xác nhận PR head SHA hiện tại.
2. Tìm workflow run được kích hoạt bởi sự kiện đó.
3. Kiểm tra job đã được tạo, chạy, skip hay cancel.
4. Xem log và exit code.
5. Kiểm tra artifact bắt buộc.
6. Kiểm tra bước publish status hoặc check result.
7. Đối chiếu check name, repository, branch và commit SHA.
8. Kiểm tra quyền token, webhook hoặc kết nối server.
9. Retry hoặc chạy lại theo quy trình, giữ định danh run mới.
10. Xác nhận PR nhận được conclusion của lần chạy mới.

## 7. Pending, In progress, Cancelled và Timed out

Các trạng thái này cũng cần được phân biệt để không đưa ra kết luận quá sớm.

### 7.1. Pending hoặc Queued

Check đã được tạo nhưng đang chờ runner, concurrency slot hoặc dependency. Chưa có kết quả cuối cùng. PR không nên coi check này là Passed.

### 7.2. In progress

Job đang chạy. Có thể đã hoàn tất một số bước nhưng chưa có conclusion. Một test suite đang chạy hoặc analysis server đang xử lý vẫn chưa tạo kết quả cuối.

### 7.3. Cancelled

Lần chạy bị hủy bởi người dùng, hệ thống hoặc một lần chạy mới thay thế. Cancelled không chứng minh check đạt. Nếu check là required, cần có lần chạy khác hoàn tất hoặc policy xác định rõ cách xử lý.

### 7.4. Timed out

Job hoặc bước chờ vượt giới hạn thời gian. Đây là kết quả không hoàn chỉnh. Cần phân biệt timeout do test treo, runner thiếu tài nguyên, network, scanner server hoặc polling quá ngắn.

### 7.5. Retry và rerun

Khi chạy lại, cần xác nhận check mới thuộc commit hiện tại. Một rerun có thể tạo run ID hoặc check run ID khác. Không nên trộn artifact từ lần chạy trước và lần chạy sau nếu chưa xác minh cùng revision và cùng cấu hình.

## 8. Required checks và quy tắc merge

Branch protection hoặc merge policy có thể yêu cầu một tập check phải đạt trước khi merge. Mục tiêu là bảo đảm các kiểm soát bắt buộc đã hoàn tất trên commit được merge.

Các check thường được yêu cầu:
- Build.
- Unit/integration tests.
- Lint/static analysis.
- Security scan.
- Quality Gate.
- Policy checks hoặc review approvals.

### 8.1. Required check phải có định danh ổn định

Tên check thường được dùng để liên kết policy với kết quả từ CI. Nếu đổi tên job hoặc workflow mà không cập nhật required check, PR có thể chờ một check cũ không còn được phát ra.

Cần quản lý:
- Check name/context.
- Nguồn phát hành status.
- Repository và branch.
- Event type.
- Commit SHA.
- Cấu hình required check.

Tên check trùng giữa nhiều workflow hoặc job có thể gây nhầm lẫn. Dùng tên rõ ràng, duy nhất và ổn định.

### 8.2. Required không có nghĩa mọi trạng thái đều được chấp nhận

Tùy nền tảng, skipped hoặc neutral có thể được xử lý khác nhau khi check được đặt là required. Có provider coi một số conclusion không phải failure là hoàn tất; có provider giữ check ở trạng thái expected nếu check không xuất hiện. Cần kiểm tra semantics thực tế.

Chính sách nội bộ nên quy định rõ:
- Check nào bắt buộc phải thực thi.
- Khi nào có thể N/A.
- Ai được phép phê duyệt ngoại lệ.
- Skipped có được chấp nhận không và với điều kiện nào.
- Missing hoặc Pending xử lý ra sao.
- Có cần chạy lại sau lần push mới không.

### 8.3. Không dùng continue-on-error để làm required check xanh giả

Một số pipeline cho phép job hoặc step lỗi nhưng workflow vẫn tiếp tục. Điều này có thể phù hợp với kiểm tra advisory hoặc thu thập report bổ sung. Tuy nhiên, nếu check là bắt buộc, continue-on-error có thể làm trạng thái tổng thể thành success trong khi kiểm soát đã thất bại.

Nếu cần tiếp tục để thu thập thêm bằng chứng, hãy lưu failure state và dùng bước tổng hợp cuối cùng để quyết định. Không được biến lỗi required thành Passed chỉ vì pipeline cần hoàn tất các job khác.

### 8.4. Một check tổng hợp có thể ổn định hơn nhiều check tùy chọn

Nếu workflow có nhiều job theo path filter, có thể tạo một check tổng hợp luôn chạy. Check này đọc trạng thái các job con và áp dụng policy:

- Job bắt buộc đã chạy và Passed.
- Job được skip có lý do N/A hợp lệ.
- Job bắt buộc Missing hoặc Failed làm tổng thể không đạt.
- Job Pending giữ trạng thái chờ.
- Không có dữ liệu không được diễn giải thành success.

Cách này giúp branch protection tham chiếu một tên check ổn định, trong khi các job chuyên biệt vẫn có thể chạy theo phạm vi thay đổi. Tuy nhiên, logic tổng hợp phải kiểm tra đầy đủ dependency và không được bỏ qua job con bắt buộc.

## 9. PR và branch: kết quả cần gắn với commit nào?

Một PR có thể chứa nhiều commit và được cập nhật nhiều lần. Check của commit cũ không tự động chứng minh commit mới đã được kiểm tra.

### 9.1. Head SHA và target branch

Khi developer push commit mới, PR head SHA thay đổi. Các check cũ có thể vẫn hiển thị trong lịch sử nhưng không phải bằng chứng cho head hiện tại.

Cần xem:
- Head SHA hiện tại.
- Base/target branch.
- Merge base.
- Check run SHA.
- Analysis task revision.
- Thời điểm check hoàn tất.

### 9.2. Push mới có thể làm kết quả cũ trở nên stale

Ví dụ, PR có commit A và mọi check đều Passed. Developer push commit B sửa thêm logic. Check của A vẫn xanh trong lịch sử, nhưng B cần được kiểm tra lại.

PR status phải phản ánh trạng thái của commit đang được đề xuất merge. Nếu hệ thống dùng merge commit hoặc synthetic merge revision, cần hiểu provider gắn check với head commit hay merge commit để xác định bằng chứng phù hợp.

### 9.3. Base branch thay đổi

Nhánh đích có thể nhận commit mới trong khi PR đang mở. Một số policy hoặc nền tảng yêu cầu cập nhật branch hoặc chạy lại kiểm tra trên merge result mới.

Khi base branch thay đổi, hãy xem:
- Có xung đột merge không?
- Diff và New Code scope có thay đổi không?
- Check có cần chạy lại trên merge commit không?
- Quality Gate dùng baseline nào?
- PR có cần cập nhật branch trước khi merge không?

### 9.4. Merge queue hoặc merge train

Một số nền tảng tạo revision kiểm tra riêng để mô phỏng hoặc xác minh trạng thái sau khi xếp hàng merge. Check trên head branch có thể chưa đủ nếu merge queue yêu cầu check trên merge group hoặc candidate commit.

Cần cấu hình workflow nhận đúng event và publish status cho revision mà merge queue kiểm tra. Không nên giả định kết quả PR head tự động áp dụng cho mọi merge candidate.

## 10. Ví dụ workflow với job bị skip

Giả sử pipeline có unit test cho backend và một job documentation lint chỉ chạy khi PR thay đổi docs/.

~~~yaml
jobs:
  backend-tests:
    if: contains(github.event.pull_request.changed_files, 'backend/')
    runs-on: ubuntu-latest
    steps:
      - run: ./gradlew check

  docs-lint:
    if: contains(github.event.pull_request.changed_files, 'docs/')
    runs-on: ubuntu-latest
    steps:
      - run: markdownlint docs/
~~~

Đây là ví dụ minh họa logic điều kiện; cách lấy changed files và cú pháp expression cần dùng đúng theo CI provider. Không nên dùng nguyên đoạn trên mà chưa kiểm tra API hoặc context được hỗ trợ.

Nếu PR chỉ sửa docs/, backend-tests có thể bị skip. Nếu PR chỉ sửa backend, docs-lint có thể bị skip. Điều này hợp lý khi các path filter phản ánh đúng dependency và policy.

Tuy nhiên, nếu một file schema trong contracts/ ảnh hưởng cả backend và docs, hai điều kiện trên có thể bỏ sót kiểm tra cần thiết. Cần mở rộng dependency map hoặc dùng job tổng hợp để xác định các nhóm bị tác động.

### 10.1. Job tổng hợp required check

Có thể thiết kế một job luôn chạy sau các job con để tổng hợp:

~~~yaml
jobs:
  quality-summary:
    if: always()
    needs:
      - backend-tests
      - docs-lint
    runs-on: ubuntu-latest
    steps:
      - name: Evaluate required checks
        run: ./ci/evaluate-checks
~~~

Đây là phác thảo khái niệm, không phải cấu hình merge policy hoàn chỉnh. Script evaluate-checks cần đọc conclusion thực tế của từng job, hiểu trường hợp skip hợp lệ và thất bại, rồi trả kết quả đúng. Chỉ dùng if always() không tự bảo đảm logic tổng hợp an toàn.

### 10.2. Không biến mọi skipped thành Passed

Một summary job không nên làm:

~~~text
if job_status != failure:
    overall = success
~~~

Vì điều kiện này có thể coi skipped, cancelled, missing hoặc pending như success.

Thay vào đó, cần policy tường minh:

~~~text
for each required_check:
    if state == passed:
        accept
    else if state == skipped and policy_allows_skip_with_evidence:
        accept_as_not_applicable
    else:
        do_not_pass
~~~

Nếu check chưa có kết quả hoặc đang chờ, summary cần giữ trạng thái chờ hoặc báo thiếu bằng chứng theo semantics của CI provider.

## 11. Ví dụ trạng thái trong một PR thực tế

Một PR thay đổi luồng hoàn tiền có các check:

| Check | Trạng thái | Diễn giải | Hành động |
|---|---|---|---|
| Compile | Passed | Source biên dịch thành công | Không cần xử lý |
| Unit tests | Passed | Test report hợp lệ và đạt | Không cần xử lý |
| Integration tests | Skipped | Điều kiện path filter không khớp | Xác minh PR có ảnh hưởng tích hợp không |
| Coverage | No result | Job test không publish report | Điều tra artifact và bước publish |
| Static analysis | Pending | Server đang xử lý analysis | Chờ kết quả cuối |
| Security scan | Failed | Phát hiện vi phạm policy | Điều tra finding và xử lý |
| Quality Gate | Not evaluated | Chưa đủ bằng chứng hoặc analysis chưa xong | Không kết luận Passed |

PR này chưa đủ điều kiện merge nếu integration test là required và chưa có căn cứ N/A, coverage là required nhưng không có report, hoặc security scan đã Failed. Việc compile và unit tests Passed không thể bù cho các kiểm soát bắt buộc còn thiếu.

### 11.1. Khi nào có thể merge?

Chỉ khi các required checks của revision được merge đều có kết quả được policy chấp nhận. Một check tùy chọn có thể bị skip mà không chặn merge nếu policy đã định nghĩa rõ. Check required đang Pending, Missing hoặc No result cần được giải quyết theo quy trình; không được xem như Passed.

## 12. Cách điều tra từng tình huống

### 12.1. PR hiển thị Skipped

Kiểm tra:
1. Job nào bị skip: toàn workflow, job hay step?
2. Điều kiện if, path filter hoặc branch filter nào quyết định?
3. Dependency trước đó có bị skip hoặc fail không?
4. Thay đổi hiện tại có ảnh hưởng gián tiếp đến job không?
5. Policy có cho phép skip trong trường hợp này không?
6. Có check thay thế hoặc summary check không?

Nếu điều kiện không đúng, sửa workflow và chạy lại trên commit hiện tại. Nếu skip là đúng, ghi nhận N/A theo policy.

### 12.2. PR hiển thị Not run

Kiểm tra:
1. Sự kiện push hoặc pull_request có đến CI không?
2. Workflow trigger có bao gồm event đó không?
3. Branch filter có khớp không?
4. Path filter có loại sự kiện không?
5. Workflow file có hợp lệ và nằm ở revision được provider sử dụng không?
6. Check name có đúng với required check không?
7. Token hoặc integration có quyền tạo check không?

Nếu workflow không được kích hoạt, việc bấm rerun một job không tồn tại có thể không giải quyết được nguyên nhân. Cần sửa trigger hoặc cấu hình nguồn check.

### 12.3. PR hiển thị No result

Kiểm tra:
1. Có workflow run hoặc check run không?
2. Job đã bắt đầu và kết thúc chưa?
3. Có bị timeout hoặc cancel không?
4. Bước publish status đã chạy chưa?
5. Check run có đúng SHA và check name không?
6. Artifact và analysis task có sẵn không?
7. Webhook, API token hoặc integration có lỗi không?

Nếu job chạy thành công nhưng không publish status, sửa bước tích hợp hoặc quyền cập nhật check rồi chạy lại. Không tự đánh dấu Passed bằng tay nếu chưa có bằng chứng tương đương.

### 12.4. PR hiển thị Passed nhưng nghi ngờ chưa chạy

Kiểm tra:
- Log có cho thấy lệnh kiểm tra thực sự được gọi không?
- Test report có test case không?
- Coverage report có số liệu không?
- Scanner có task ID và analysis hoàn tất không?
- Check có thuộc head SHA hiện tại không?
- Job có dùng continue-on-error hoặc script luôn trả exit code 0 không?
- Check tổng hợp có coi Skipped/Missing là success không?

Nếu phát hiện Passed giả, sửa workflow và xem xét lại merge policy. Cần bảo đảm các PR đang mở có được đánh giá lại khi thay đổi required check.

## 13. Trạng thái check và Quality Gate

Quality Gate là một quyết định chất lượng dựa trên metric và điều kiện đã cấu hình. Trạng thái check CI chỉ là phương tiện công bố quyết định đó lên PR.

Có thể gặp các tình huống:

| Scanner / analysis | Quality Gate | PR check |
|---|---|---|
| Scanner chưa chạy | Chưa có | Not run hoặc Missing |
| Scanner đã gửi dữ liệu, server đang xử lý | Chưa có kết quả cuối | Pending |
| Analysis hoàn tất, gate Passed | Passed | Passed |
| Analysis hoàn tất, gate Failed | Failed | Failed |
| Scanner lỗi hoặc report không hợp lệ | Không thể đánh giá | Error hoặc Failed theo policy |
| Job scanner bị skip | Chưa được đánh giá | Skipped |

Không được tạo PR check Passed chỉ vì scanner command trả exit code 0 nếu server analysis chưa hoàn tất. Cần lấy kết quả Quality Gate từ đúng analysis task và commit.

### 13.1. Quality Gate không có kết quả

Nếu gate không có kết quả, hãy phân biệt:
- Scanner chưa được kích hoạt.
- Scanner không gửi dữ liệu.
- Server analysis đang Pending.
- Analysis lỗi.
- Report bắt buộc bị thiếu.
- Project/branch/PR metadata sai.
- Integration không publish được kết quả.

No result không tương đương với gate Passed hay Failed. Nó là thiếu quyết định, cần xử lý theo policy fail-closed đối với kiểm tra bắt buộc.

### 13.2. Metric N/A và check Skipped

Metric N/A có thể là kết quả hợp lệ khi phạm vi không có mã phù hợp hoặc metric không áp dụng. Check Skipped chỉ mô tả job không chạy. Nếu job coverage bị skip vì PR chỉ sửa tài liệu, có thể policy xác định coverage N/A; nhưng phải có logic xác minh phạm vi thay đổi, không suy luận chỉ từ skipped.

## 14. Thiết kế status check ổn định và có thể truy vết

Một check hữu ích cần có:
- Tên ổn định và không trùng lẫn.
- Một mục tiêu kiểm tra rõ ràng.
- Revision được đánh giá.
- Trạng thái cuối cùng.
- Liên kết đến log hoặc report.
- Lý do skip hoặc N/A nếu có.
- Quy tắc retry và timeout.
- Owner hoặc team phụ trách khi check lỗi.

### 14.1. Check name

Tên như quality hoặc test quá chung nếu repository có nhiều workflow. Có thể dùng tên theo phạm vi, ví dụ backend / unit-tests, security / dependency-scan, quality / new-code-gate. Tên thực tế cần ổn định để branch protection tham chiếu đúng.

### 14.2. Status publisher

Nếu một công cụ ngoài CI cập nhật check, cần xác định:
- Công cụ nào là nguồn chính thức.
- Check name và context.
- Commit SHA nhận status.
- Quyền API cần có.
- Cách retry khi publish lỗi.
- Cách tránh status từ run cũ ghi đè kết quả mới.

### 14.3. Rerun và stale result

Khi rerun cùng commit, status có thể được cập nhật theo check run mới hoặc một record mới. Khi commit thay đổi, status cũ cần được xem là lịch sử của revision trước. Hệ thống tổng hợp nên ưu tiên kết quả của đúng head SHA hoặc merge candidate mà policy yêu cầu.

## 15. Những anti-pattern cần tránh

1. **Coi Skipped là Passed:** job không chạy không tạo bằng chứng kiểm tra.
2. **Coi Not run là N/A:** workflow chưa kích hoạt không chứng minh check không áp dụng.
3. **Coi No result là không có lỗi:** không có conclusion không phải kết quả sạch.
4. **Dùng check của commit cũ:** không chứng minh head revision hiện tại đã được kiểm tra.
5. **Cho phép required job bị skip không kiểm soát:** có thể tạo đường merge không qua kiểm tra.
6. **Dùng path filter không xét dependency:** thay đổi shared code có thể bỏ qua test liên quan.
7. **Dùng continue-on-error cho kiểm tra bắt buộc:** che giấu failure.
8. **Summary job chỉ kiểm tra failure:** vô tình chấp nhận skipped, missing hoặc pending.
9. **Không ổn định check name:** branch protection chờ status không còn được phát ra.
10. **Tắt required check để xử lý integration lỗi:** làm giảm kiểm soát thay vì sửa nguồn status.
11. **Dùng Quality Gate cũ khi analysis mới Pending:** kết luận sai revision.
12. **Không ghi lý do N/A:** reviewer không thể xác minh vì sao bỏ qua.

## 16. Checklist đọc trạng thái và quyết định merge

Trước khi phê duyệt PR, hãy kiểm tra:

- [ ] Đã xác định head SHA hiện tại và target branch.
- [ ] Mỗi required check có tên và nguồn phát hành rõ.
- [ ] Passed thuộc đúng commit và lần chạy hiện tại.
- [ ] Test và report bắt buộc thực sự được tạo.
- [ ] Skipped có lý do và điều kiện skip phù hợp.
- [ ] Job bị skip không làm bỏ sót dependency hoặc module bị ảnh hưởng.
- [ ] Not run đã được điều tra trigger, branch filter và path filter.
- [ ] No result đã được điều tra status publisher, artifact và integration.
- [ ] Pending/In progress chưa bị coi là Passed.
- [ ] Cancelled/Timed out được chạy lại hoặc xử lý theo policy.
- [ ] N/A có bằng chứng về phạm vi không áp dụng.
- [ ] Quality Gate thuộc analysis ID và revision hiện tại.
- [ ] Không có continue-on-error làm required check xanh giả.
- [ ] Summary check phân biệt Passed, Failed, Skipped, Missing và Pending.
- [ ] Branch protection yêu cầu đúng check name.
- [ ] Kết quả cũ được phân biệt với kết quả của commit mới.
- [ ] PR hiển thị nguyên nhân và hành động tiếp theo khi check chưa đạt.

## Kết luận

Passed cho biết một check đã đạt theo logic của nó, nhưng chỉ đáng tin khi bằng chứng hợp lệ và thuộc đúng revision. Skipped cho biết công việc bị bỏ qua theo điều kiện; Not run cho biết chưa có lần thực thi được lên lịch; No result cho biết PR chưa nhận được kết luận cuối cùng. Pending, Cancelled và Timed out cũng không thể được coi là thành công. Nhóm cần định nghĩa required checks rõ ràng, kiểm soát path và branch filters, phân biệt trạng thái thực thi với Quality Gate, gắn kết quả với head SHA hoặc merge candidate, và không biến dữ liệu thiếu thành Passed. Khi mỗi trạng thái có lý do, owner và hành động tiếp theo, reviewer có thể quyết định merge dựa trên bằng chứng thay vì màu sắc hiển thị trên PR.
