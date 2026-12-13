# Vai trò của phân tích pull request trong quyết định tích hợp

Pull request (PR) là điểm mà một thay đổi được đề xuất để đưa vào nhánh dùng chung. Trước khi tích hợp, nhóm cần hiểu thay đổi làm gì, có ảnh hưởng đến chức năng hiện tại không, có test phù hợp không và có làm giảm chất lượng mã hay tăng rủi ro bảo mật không. Phân tích PR trong quy trình kiểm tra chất lượng liên tục cung cấp bằng chứng kỹ thuật cho quyết định đó: build có thành công không, test có đạt không, mã mới có issue không, coverage và duplication thay đổi ra sao, scanner có phân tích đầy đủ không và quality gate có đáp ứng chính sách không.

Phân tích PR không thay thế code review của con người. Nó tự động kiểm tra những điều có thể đo hoặc xác định bằng rule, test và cấu hình; reviewer vẫn cần đánh giá mục tiêu nghiệp vụ, thiết kế, khả năng đọc hiểu, tính tương thích và các rủi ro mà công cụ không nhận diện được. Khi kết hợp hai nguồn đánh giá, nhóm có thể đưa ra quyết định tích hợp dựa trên bằng chứng thay vì chỉ dựa vào việc code “trông có vẻ ổn” hoặc pipeline có màu xanh.

## PR là ranh giới kiểm soát trước khi thay đổi đi vào nhánh dùng chung

Trong mô hình làm việc theo nhánh, developer thường tạo một nhánh ngắn hạn để phát triển tính năng, sửa lỗi hoặc refactor. Khi thay đổi sẵn sàng, họ mở PR để yêu cầu review và tích hợp vào nhánh đích, thường là `main`, `develop` hoặc nhánh phát hành.

PR tạo ra một thời điểm thuận lợi để kiểm tra thay đổi trong bối cảnh cụ thể:

- Phần mã nào được thêm, sửa, xóa hoặc đổi tên?
- Thay đổi có build được với dependency và cấu hình của dự án không?
- Test hiện có và test mới có xác minh hành vi quan trọng không?
- Mã mới có bug, code smell, vulnerability hoặc hotspot cần review không?
- Coverage, duplication và complexity thay đổi như thế nào?
- Các module phụ thuộc hoặc API liên quan có bị ảnh hưởng không?
- Các kiểm tra bắt buộc đã hoàn tất trên đúng commit chưa?

Nếu đợi đến sau khi merge mới phát hiện vấn đề, chi phí sửa thường cao hơn. Thay đổi đã có thể được các nhánh khác lấy về, được tích hợp vào release hoặc trở thành nền tảng cho công việc tiếp theo. Phân tích PR đưa phản hồi đến gần thời điểm người viết còn nhớ rõ ngữ cảnh và có thể sửa nhanh.

### PR giúp kiểm soát thay đổi gia tăng

Một repository lâu năm có thể đã có nhiều issue tồn đọng. Nếu mọi PR đều bị đánh giá dựa trên toàn bộ nợ lịch sử, nhóm có thể bị chặn bởi vấn đề không liên quan đến thay đổi hiện tại. Ngược lại, nếu chỉ kiểm tra build và không đánh giá mã mới, chất lượng có thể suy giảm qua từng lần tích hợp.

Phân tích PR thường tập trung vào phần mã mới hoặc phần thay đổi theo baseline được cấu hình. Cách tiếp cận này giúp nhóm đặt nguyên tắc: thay đổi mới phải đáp ứng tiêu chí chất lượng đã thống nhất, đồng thời nợ cũ tiếp tục được theo dõi và xử lý theo rủi ro trong backlog hoặc các chiến dịch cải thiện riêng.

Điều này không có nghĩa mã cũ nằm ngoài trách nhiệm review. Nếu PR thay đổi một hàm cũ có vulnerability, mở rộng đường gọi tới module rủi ro hoặc sửa một khu vực có nhiều lỗi lịch sử, reviewer cần xem xét cả ngữ cảnh liên quan. Phạm vi new code là cách đo và áp gate; phạm vi review cần đủ rộng để hiểu tác động của thay đổi.

## Phân tích PR cung cấp bằng chứng gì cho quyết định merge?

Một kết quả PR hữu ích không chỉ hiển thị trạng thái đạt hoặc không đạt. Nó cần cho biết kiểm tra nào đã chạy, phạm vi nào được phân tích, bằng chứng nào được tạo và điều kiện nào chưa thể kết luận.

| Nhóm bằng chứng | Câu hỏi được trả lời | Ví dụ kết quả |
|---|---|---|
| Build | Thay đổi có biên dịch và đóng gói được không? | Build thành công hoặc lỗi compiler ở module cụ thể |
| Automated tests | Hành vi được kiểm tra có còn đúng không? | Test đạt, thất bại, bị bỏ qua hoặc chưa chạy |
| Static analysis | Có mẫu bug, smell hoặc rủi ro bảo mật mới không? | Danh sách finding, rule, vị trí và severity |
| Coverage | Test có thực thi phần mã mới đủ theo chính sách không? | Coverage mã mới và ngưỡng yêu cầu |
| Duplication | PR có thêm đoạn mã trùng lặp đáng kể không? | Duplication mới theo phạm vi analyzer |
| Complexity | Thay đổi có làm luồng điều khiển phức tạp hơn không? | Complexity theo hàm/lớp hoặc số hàm vượt ngưỡng |
| Dependency/security checks | Dependency, secret hoặc cấu hình có rủi ro không? | Cảnh báo dependency, secret scan hoặc cấu hình |
| Scope and reliability | Phân tích có chạy đủ trên đúng commit không? | Module đã quét, report được nhập, scanner hoàn tất |
| Quality gate | Các điều kiện bắt buộc đã đạt chưa? | Passed, failed, pending hoặc error theo nền tảng |

Các bằng chứng này có quan hệ với nhau nhưng không thay thế nhau. Build thành công không chứng minh test tốt. Coverage cao không chứng minh assertion đúng. Không có finding không chứng minh scanner đã quét đầy đủ nếu một module bị bỏ qua. Quality gate đạt chỉ có ý nghĩa trong phạm vi, metric và cấu hình mà gate đang kiểm tra.

## Phân tích PR khác với phân tích toàn nhánh như thế nào?

Phân tích PR thường so sánh nhánh nguồn với nhánh đích để xác định phần thay đổi và báo cáo kết quả gắn với PR. Phân tích nhánh dài hạn hoặc nhánh chính thường đánh giá trạng thái tổng thể của nhánh theo cấu hình dự án.

| Khía cạnh | Phân tích PR | Phân tích nhánh dài hạn |
|---|---|---|
| Mục tiêu | Đánh giá thay đổi trước khi tích hợp | Theo dõi sức khỏe của nhánh theo thời gian |
| Phạm vi nổi bật | Diff, mã mới và tác động liên quan | Toàn bộ mã trong phạm vi phân tích |
| Baseline | Nhánh đích, merge base hoặc định nghĩa new code của công cụ | Nhánh chính, baseline hoặc lịch sử của nhánh |
| Người dùng chính | Author, reviewer và maintainer | Nhóm phát triển, owner chất lượng và quản lý kỹ thuật |
| Hành động | Sửa PR, yêu cầu review thêm, chấp nhận hoặc chặn merge | Lập backlog, xử lý nợ cũ, điều chỉnh profile và theo dõi xu hướng |
| Giới hạn | Có thể không phản ánh toàn bộ nợ tồn đọng | Có thể không chỉ ra chính xác thay đổi nào vừa tạo vấn đề |

Hai kiểu phân tích cần được duy trì song song. PR bảo vệ từng thay đổi; phân tích nhánh chính cho thấy tình trạng tổng thể sau tích hợp. Một PR đạt gate không có nghĩa toàn repository đã sạch, và một nhánh có nhiều issue tồn đọng không tự động chứng minh PR hiện tại đã tạo thêm issue.

## Baseline và merge base quyết định cách xác định mã mới

Để phân biệt issue mới với issue cũ, công cụ cần một mốc so sánh. Trong PR, mốc đó thường liên quan đến nhánh đích hoặc commit chung gần nhất giữa nhánh nguồn và nhánh đích (merge base). Cách xác định chính xác phụ thuộc nền tảng phân tích và cấu hình repository.

Ví dụ, nhánh `feature/search-filter` được tạo từ `main` tại commit A. Trong lúc phát triển, `main` tiếp tục nhận commit B và C. PR sau đó được cập nhật để tích hợp các thay đổi mới từ `main`. Công cụ cần biết phần thay đổi thuộc nhánh PR và phần đã có trong nhánh đích để không báo nhầm issue tồn tại ở cả hai phía thành issue do PR tạo ra.

Nhóm cần bảo đảm:

- Scanner nhận đúng nhánh nguồn, nhánh đích và commit đang được kiểm tra.
- Lịch sử Git cần thiết có sẵn để xác định merge base hoặc blame nếu công cụ yêu cầu.
- Nhánh đích được cập nhật khi có thay đổi ảnh hưởng đến diff.
- Báo cáo được gắn với đúng commit SHA, không chỉ với tên nhánh có thể thay đổi.
- Định nghĩa new code được ghi nhận và giữ nhất quán giữa các lần chạy.

Một số analyzer cần lịch sử Git đầy đủ hoặc thông tin SCM để gán issue cho dòng mã và xác định thay đổi. Nếu CI checkout nông (shallow clone), dữ liệu lịch sử có thể không đủ. Khi công cụ yêu cầu, cấu hình checkout lấy thêm lịch sử hoặc toàn bộ history, đồng thời xác minh log phân tích không báo thiếu SCM blame.

### Khi baseline thay đổi

Baseline có thể thay đổi khi PR được rebase, nhánh đích có commit mới, nhóm đổi định nghĩa new code hoặc pipeline chạy trên một commit khác. Số issue mới và coverage mã mới có thể thay đổi theo. Đây không nhất thiết là chất lượng mã vừa thay đổi; đôi khi phạm vi so sánh đã khác.

Vì vậy, báo cáo cần gắn với commit cụ thể và thông tin nhánh đích/baseline. Nếu PR cập nhật, CI cần chạy lại các kiểm tra liên quan trước khi merge. Không nên thay baseline chỉ để làm gate đạt hoặc làm số issue mới giảm.

## Luồng phân tích PR trong CI

Một pipeline PR phổ biến gồm các bước sau:

1. **Nhận sự kiện PR:** nền tảng CI nhận yêu cầu mở PR, cập nhật commit, đồng bộ nhánh hoặc thay đổi trạng thái.
2. **Checkout đúng mã:** lấy commit nguồn và thông tin nhánh đích cần thiết để xác định diff.
3. **Build:** biên dịch và chuẩn bị artifact, bytecode hoặc classpath mà analyzer cần.
4. **Chạy test:** unit test, integration test hoặc nhóm test theo chính sách.
5. **Tạo report:** coverage, test report, dependency report hoặc các dữ liệu cần thiết.
6. **Phân tích mã:** chạy rule theo quality profile và nhận diện issue trong phạm vi PR.
7. **Đối chiếu baseline:** xác định finding mới, issue cũ và metric của mã mới.
8. **Đánh giá quality gate:** so sánh kết quả với các điều kiện bắt buộc.
9. **Cập nhật PR:** hiển thị trạng thái, finding, metric và liên kết tới báo cáo.
10. **Review và quyết định:** author sửa, reviewer yêu cầu thay đổi hoặc maintainer cho phép merge khi các điều kiện đã đáp ứng.
11. **Phân tích sau merge:** cập nhật trạng thái nhánh đích và dashboard tổng thể.

```mermaid
flowchart TD
    A[Developer mở hoặc cập nhật PR] --> B[CI nhận sự kiện]
    B --> C[Checkout commit nguồn và lấy baseline]
    C --> D[Build và chạy test]
    D --> E[Tạo coverage/test/dependency reports]
    E --> F[Static analysis trên PR]
    F --> G[Đối chiếu mã mới và baseline]
    G --> H[Đánh giá Quality Gate]
    H --> I{Kiểm tra bắt buộc đạt?}
    I -->|Không| J[Hiển thị finding và lý do]
    J --> K[Author sửa và cập nhật PR]
    K --> B
    I -->|Có| L[Reviewer hoàn tất đánh giá]
    L --> M{Được phép tích hợp?}
    M -->|Chưa| K
    M -->|Có| N[Merge vào nhánh đích]
    N --> O[Phân tích nhánh chính và cập nhật dashboard]
```

Pipeline có thể chia thành nhiều job hoặc stage chạy song song. Ví dụ, dependency scan và secret scan có thể chạy độc lập với unit test. Tuy nhiên, bước tổng hợp phải chờ các kiểm tra bắt buộc và biết rõ job nào thành công, thất bại, pending hoặc không áp dụng.

## Quality gate là một phần của quyết định tích hợp

Quality gate tập hợp các điều kiện mà thay đổi cần đáp ứng trước khi được tích hợp. Tùy chính sách, gate có thể kiểm tra:

- Không có bug hoặc vulnerability mới vượt mức severity được phép.
- Coverage trên mã mới đạt ngưỡng tối thiểu.
- Duplication mới nằm trong giới hạn.
- Không có issue mới thuộc nhóm bị chặn.
- Các kiểm tra bắt buộc đã chạy đầy đủ và report hợp lệ.
- Các điều kiện khác liên quan đến maintainability hoặc bảo mật.

Gate cần được thiết kế theo rủi ro và khả năng đo của dự án. Không nên thêm nhiều điều kiện chỉ để tạo cảm giác kiểm soát. Mỗi điều kiện cần có định nghĩa, nguồn dữ liệu, phạm vi, ngưỡng, hành vi khi thiếu dữ liệu và người chịu trách nhiệm.

### Phân biệt trạng thái đạt, không đạt và chưa đánh giá

| Trạng thái | Ý nghĩa | Hành động trong PR |
|---|---|---|
| Passed | Phân tích hoàn tất, dữ liệu hợp lệ và các điều kiện gate đạt | Có thể tiếp tục các bước review và kiểm tra branch protection |
| Failed | Phân tích hoàn tất nhưng ít nhất một điều kiện không đạt | Xem điều kiện thất bại, sửa mã/test hoặc xử lý theo chính sách |
| Pending | Kiểm tra chưa hoàn tất hoặc đang chờ dịch vụ/bước khác | Chờ kết quả; không coi là đã đạt |
| Error | Scanner, build hoặc bước nhập report gặp lỗi nên không thể đánh giá | Điều tra pipeline/công cụ và chạy lại trên đúng commit |
| Skipped/N/A | Điều kiện được bỏ qua theo chính sách hoặc không áp dụng có căn cứ | Xem lý do và phạm vi miễn trừ; các kiểm tra bắt buộc khác vẫn phải hoàn tất |

Không nên chuyển `Pending` hoặc `Error` thành `Passed` chỉ vì không có finding. Khi dữ liệu thiếu, hệ thống chưa có bằng chứng để kết luận điều kiện chất lượng đã đạt. Với kiểm tra quan trọng, nhóm thường cần fail closed hoặc giữ trạng thái chờ cho đến khi có kết quả hợp lệ.

### Branch protection và required checks

Nền tảng quản lý Git có thể yêu cầu một số trạng thái kiểm tra phải đạt trước khi merge. Những kiểm tra này thường được gọi là required status checks hoặc branch protection rules. Chúng biến chính sách chất lượng thành điều kiện thực thi ở nhánh đích.

Khi cấu hình, cần:

- Chọn đúng job/check có tên ổn định và được tạo bởi pipeline tin cậy.
- Yêu cầu tất cả kiểm tra bắt buộc hoàn tất trên commit mới nhất của PR.
- Quy định cách xử lý khi PR được cập nhật hoặc nhánh đích thay đổi.
- Tránh dùng check tên chung có thể bị một workflow không liên quan ghi trạng thái.
- Hạn chế quyền bypass và lưu lịch sử khi có người dùng quyền đặc biệt vượt qua gate.
- Xác định điều kiện nào được phép bỏ qua theo quy trình ngoại lệ.

Một required check đạt chỉ cho biết check tương ứng đã báo thành công. Nếu pipeline có nhiều job, phải bảo đảm check tổng hợp không báo đạt khi một job bắt buộc chưa chạy hoặc bị bỏ qua ngoài ý muốn.

## Phân tích PR và code review của con người bổ sung cho nhau

Analyzer có thể phát hiện pattern theo rule, đo metric và đối chiếu dữ liệu. Reviewer con người cần đánh giá điều mà công cụ khó hiểu đầy đủ: mục tiêu sản phẩm, tính đúng đắn của quy tắc nghiệp vụ, ranh giới kiến trúc, tính tương thích ngược, trải nghiệm người dùng và chi phí vận hành.

| Phân tích tự động hỗ trợ tốt | Reviewer cần đánh giá thêm |
|---|---|
| Rule phát hiện pattern lỗi hoặc smell đã định nghĩa | Logic có đáp ứng đúng yêu cầu nghiệp vụ không? |
| Coverage và branch coverage | Test có assertion phù hợp, dữ liệu có đại diện và trường hợp biên có đủ không? |
| Duplication metric | Hai đoạn mã có thực sự cùng trách nhiệm và nên dùng chung không? |
| Complexity metric | Luồng xử lý có dễ hiểu, ranh giới hàm có hợp lý và trách nhiệm có rõ không? |
| Dependency scan | Phiên bản mới có tương thích với runtime, license và kiến trúc không? |
| Secret scan | Credential có bị lộ ở log, artifact, lịch sử Git hoặc môi trường khác không? |
| Gate status | Có rủi ro đặc thù hoặc lý do ngoại lệ cần người có thẩm quyền đánh giá không? |

Reviewer không nên chỉ nhìn biểu tượng xanh/đỏ. Họ cần mở báo cáo khi có finding quan trọng, xác minh phạm vi phân tích và đọc diff trong ngữ cảnh. Tương tự, author không nên coi cảnh báo của scanner là kết luận tuyệt đối; cần hiểu rule và cung cấp bằng chứng nếu cho rằng cảnh báo không áp dụng.

## Phản hồi trong PR cần cụ thể và có thể hành động

Kết quả phân tích chỉ hữu ích khi người nhận biết phải làm gì tiếp theo. Một comment như “Quality Gate failed” không đủ nếu không chỉ ra điều kiện nào thất bại và vị trí liên quan.

Phản hồi tốt nên nêu:

- Tên rule hoặc điều kiện gate.
- File và vị trí mã liên quan.
- Loại finding và severity.
- Lý do cảnh báo được tạo và ngữ cảnh cần kiểm tra.
- Metric thực tế, ngưỡng và phạm vi đo nếu là điều kiện định lượng.
- Hướng khắc phục hoặc liên kết đến tài liệu.
- Trạng thái report và commit được phân tích.

Ví dụ, thay vì ghi “Coverage failed”, hệ thống nên hiển thị coverage mã mới là 68%, ngưỡng yêu cầu là 80%, report được tạo từ commit hiện tại và các file chưa được bao phủ. Developer có thể bổ sung test đúng phạm vi thay vì phải đoán.

Tránh tạo quá nhiều comment trùng lặp trên cùng một dòng ở mỗi lần push. Công cụ tích hợp PR nên cập nhật hoặc liên kết finding đã tồn tại khi có thể, giữ lịch sử thay đổi trạng thái và tránh làm reviewer bị quá tải thông báo.

## Khi PR được cập nhật, phải đánh giá lại đúng commit

PR không phải một snapshot bất biến. Author có thể push commit mới, rebase nhánh, sửa conflict hoặc thay đổi mô tả. Nhánh đích cũng có thể tiếp tục tiến lên. Kết quả phân tích cũ không tự động đại diện cho nội dung mới.

CI nên chạy lại các kiểm tra cần thiết khi:

- Có commit mới được push lên nhánh PR.
- PR được rebase hoặc đồng bộ với nhánh đích.
- Nhánh đích thay đổi theo cách ảnh hưởng merge base hoặc trạng thái tích hợp.
- Cấu hình build, rule, quality profile hoặc baseline thay đổi.
- Một report bắt buộc được tạo lại hoặc scanner được khôi phục sau lỗi.
- Kết quả trước đó hết hạn theo chính sách của nền tảng.

Kết quả phải gắn với SHA được kiểm tra. Nếu một commit mới xuất hiện sau khi check đạt, branch protection cần yêu cầu check trên commit mới nhất trước khi merge. Điều này tránh tình huống reviewer chấp thuận một diff nhưng hệ thống lại tích hợp một trạng thái mã khác.

### Kiểm tra merge commit hoặc merge queue

Một số nền tảng có thể kiểm tra PR trên merge commit tạm thời hoặc dùng merge queue để xác nhận thay đổi kết hợp với trạng thái mới nhất của nhánh đích. Cách này giúp phát hiện xung đột tích hợp mà phân tích riêng nhánh nguồn không thấy.

Nếu dự án dùng merge queue, pipeline cần hỗ trợ loại sự kiện và commit tổng hợp tương ứng. Không nên giả định kết quả phân tích trên head commit luôn giống kết quả trên merge commit, vì code ở nhánh đích có thể đã thay đổi và làm phát sinh tương tác mới.

## Xử lý khi phân tích PR thất bại hoặc không đầy đủ

Một PR có thể có trạng thái đỏ vì nhiều lý do khác nhau. Cần phân biệt:

- **Quality gate failed:** phân tích hoàn tất và tìm thấy điều kiện không đạt.
- **Build/test failed:** mã không build hoặc test thất bại.
- **Scanner error:** công cụ phân tích không hoàn tất hoặc không đọc được đầu vào.
- **Missing report:** coverage hoặc test report bắt buộc không được tạo.
- **Partial analysis:** một số module không được phân tích.
- **Pending/canceled:** pipeline chưa hoàn tất hoặc bị hủy.

Nếu scanner lỗi hoặc report thiếu, không thể kết luận PR không có issue. Hệ thống cần hiển thị trạng thái chưa đánh giá hoặc lỗi, lưu log và report chẩn đoán đã tạo được, rồi chạy lại sau khi sửa pipeline. Với điều kiện bảo mật hoặc kiểm tra bắt buộc, nhóm nên quy định hành vi fail closed hoặc cơ chế ngoại lệ có phê duyệt, owner và thời hạn.

Nếu một job tùy chọn không chạy, kết quả tổng hợp không nên nhầm nó với kiểm tra bắt buộc. Danh sách required checks phải phản ánh rõ chính sách và không được đánh dấu đạt khi một kiểm tra bắt buộc bị skip ngoài dự kiến.

## Phân tích PR trong các tình huống thường gặp

### PR chỉ sửa tài liệu

Nếu PR chỉ thay đổi tài liệu, coverage mã mới có thể không áp dụng nếu scanner xác nhận không có mã nguồn đủ điều kiện. Tuy nhiên, các kiểm tra khác như secret scan hoặc kiểm tra liên kết vẫn có thể áp dụng. Không nên đánh dấu N/A chỉ vì report coverage bị thiếu khi PR thực sự có thay đổi mã nguồn.

### PR sửa code cũ có nhiều issue tồn đọng

Gate mã mới có thể đạt nhưng reviewer vẫn cần xem các issue liên quan trong khu vực được sửa. Nếu thay đổi chạm tới hàm có vulnerability hoặc bug đã biết, cần đánh giá rủi ro và có thể xử lý issue trong cùng PR hoặc tạo kế hoạch khắc phục có owner.

### PR thêm dependency mới

Ngoài build và test, cần kiểm tra phiên bản, lỗ hổng đã biết, license theo chính sách, nguồn tải và ảnh hưởng đến kích thước hoặc thời gian khởi động. Dependency scan cần được gắn với lockfile hoặc kết quả resolve đúng commit.

### PR thay đổi API công khai

Analyzer có thể tìm một số vấn đề mã, nhưng reviewer cần đánh giá tương thích ngược, versioning, schema, tài liệu và caller bên ngoài. Test nên kiểm tra cả hành vi mới và các luồng cũ có thể bị ảnh hưởng.

### PR refactor lớn

Coverage và test hồi quy giúp xác nhận hành vi được giữ, nhưng reviewer cần kiểm tra ranh giới trách nhiệm, độ phức tạp, duplication và khả năng đọc hiểu. Nếu diff quá lớn, có thể chia nhỏ để review và điều tra khi có regression dễ hơn.

## Ví dụ tích hợp kiểm tra PR bằng GitHub Actions

Ví dụ dưới đây minh họa workflow chạy khi PR được mở hoặc cập nhật. Tên task và đường dẫn report cần được điều chỉnh theo dự án.

```yaml
name: Pull request quality

on:
  pull_request:
    branches: [main]

permissions:
  contents: read
  pull-requests: read

jobs:
  verify:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
        with:
          fetch-depth: 0

      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '21'
          cache: maven

      - name: Build and test
        run: ./mvnw -B clean verify

      - name: Verify coverage report exists
        run: test -s target/site/jacoco/jacoco.xml

      - name: Upload test and coverage reports
        if: ${{ always() }}
        uses: actions/upload-artifact@v4
        with:
          name: pr-reports-${{ github.run_id }}-${{ github.run_attempt }}
          path: |
            **/target/surefire-reports/**
            **/target/failsafe-reports/**
            **/target/site/jacoco/**
          if-no-files-found: warn
          retention-days: 14
```

Workflow này minh họa việc build/test, kiểm tra report và lưu report kể cả khi bước trước thất bại. Nó chưa tự cấu hình một nền tảng phân tích cụ thể hoặc quality gate; scanner cần được thêm với đúng thông tin PR, baseline và đường dẫn report. `fetch-depth: 0` cung cấp lịch sử Git đầy đủ cho những công cụ cần SCM history; nếu công cụ không yêu cầu, có thể chọn cấu hình checkout phù hợp hơn.

Khi tích hợp vào repository thật, cần xác minh:

- Workflow chạy đúng trên sự kiện PR và commit mới nhất.
- Quyền token của workflow chỉ đủ cho các thao tác cần thiết.
- Build và report được tạo từ đúng commit.
- Scanner nhận được thông tin nhánh nguồn, nhánh đích và PR ID theo integration được dùng.
- Required check phản ánh trạng thái cuối của tất cả job bắt buộc.
- Artifact không chứa secret hoặc dữ liệu test nhạy cảm.

## Ví dụ quyết định tích hợp dựa trên bằng chứng

Giả sử một PR thêm chức năng xuất hóa đơn. CI chạy thành công build và unit test. Static analysis tìm thấy một code smell mới trong phương thức tạo file, coverage mã mới là 86% trong khi ngưỡng gate là 80%, duplication không tăng và không có vulnerability mới. Quality gate vẫn không đạt vì rule yêu cầu xử lý code smell thuộc mức bị chặn.

Reviewer mở finding, xác nhận cảnh báo phản ánh một phương thức đang đảm nhiệm cả việc định dạng dữ liệu và ghi file. Author tách trách nhiệm, bổ sung test cho định dạng và lỗi ghi file rồi push commit mới. CI chạy lại trên SHA mới; finding không còn, coverage đạt 88%, các test đều thành công và scanner xác nhận phân tích đầy đủ.

Lúc này quality gate đạt. Reviewer vẫn kiểm tra xem định dạng hóa đơn có đúng nghiệp vụ, file có được tạo trong vị trí cho phép, quyền truy cập có phù hợp và thay đổi có tương thích với luồng hiện tại không. Sau khi review hoàn tất và branch protection xác nhận mọi required check trên commit mới nhất đều đạt, maintainer có thể tích hợp PR.

Ví dụ cho thấy quyết định merge có nhiều lớp bằng chứng. Gate đạt là điều kiện cần theo chính sách, còn review xác nhận thay đổi phù hợp với yêu cầu và bối cảnh sản phẩm.

## Những anti-pattern cần tránh khi dùng phân tích PR

- **Merge chỉ vì pipeline xanh:** một số kiểm tra có thể chưa được cấu hình hoặc bị bỏ qua; reviewer vẫn cần xác nhận phạm vi.
- **Chỉ chạy scanner sau merge:** phản hồi đến quá muộn và issue đã vào nhánh dùng chung.
- **Dùng kết quả của commit cũ:** trạng thái check không còn đại diện cho diff hiện tại.
- **Không lấy đủ lịch sử Git khi công cụ cần:** SCM blame hoặc merge base có thể sai hoặc thiếu.
- **Chỉ xem tổng issue của repository:** không phân biệt vấn đề PR tạo ra với nợ tồn đọng.
- **Bỏ qua issue cũ khi PR chạm vào khu vực rủi ro:** thay đổi mới có thể mở rộng đường khai thác hoặc tác động lỗi.
- **Coi missing report là coverage bằng 0 hoặc N/A:** làm sai ý nghĩa của dữ liệu và gate.
- **Để required check báo đạt khi job bắt buộc bị skip:** tạo khoảng trống kiểm soát.
- **Cho phép bypass không có lịch sử:** không thể giải thích ai đã vượt gate và dựa trên quyết định nào.
- **Tạo quá nhiều comment tự động:** làm reviewer quá tải và bỏ qua cảnh báo quan trọng.
- **Đặt gate quá nghiêm mà không có baseline hoặc lộ trình:** khiến nhóm tìm cách né kiểm tra thay vì cải thiện chất lượng.
- **Dùng gate thay cho review:** bỏ sót yêu cầu nghiệp vụ, kiến trúc và trải nghiệm người dùng.
- **Không phân tích nhánh chính sau merge:** mất góc nhìn tổng thể và không phát hiện sai lệch sau tích hợp.

## Quy ước vận hành để PR analysis hỗ trợ quyết định merge

Nhóm có thể thống nhất các quy ước sau:

1. Mỗi PR được phân tích trên commit SHA cụ thể và có thông tin nhánh đích/baseline.
2. Build, test, scanner và report bắt buộc phải hoàn tất trước khi required check báo đạt.
3. Quality gate tập trung vào tiêu chí đã định nghĩa cho mã mới; overall code tiếp tục được theo dõi riêng.
4. Finding được hiển thị ở vị trí mã phù hợp, có rule, severity và hướng xử lý.
5. Missing, invalid, partial, pending và error không được tự chuyển thành passed.
6. PR cập nhật commit hoặc thay đổi baseline phải chạy lại các kiểm tra liên quan.
7. Reviewer đánh giá logic nghiệp vụ, thiết kế, tương thích và rủi ro ngoài phạm vi analyzer.
8. Ngoại lệ có lý do, phạm vi hẹp, owner, approver và thời hạn; quyền bypass được giới hạn.
9. Sau merge, nhánh đích được phân tích để cập nhật dashboard tổng thể và phát hiện vấn đề tích hợp.
10. Theo dõi thời gian phản hồi, tỷ lệ gate fail, loại finding phổ biến và lỗi pipeline để cải thiện quy trình.

## Checklist trước khi tích hợp PR

- [ ] PR có mục tiêu và phạm vi thay đổi rõ ràng.
- [ ] CI kiểm tra đúng commit nguồn và thông tin nhánh đích.
- [ ] Build và các test bắt buộc đã hoàn tất.
- [ ] Scanner đã phân tích đủ module và nhập các report cần thiết.
- [ ] Finding mới được xem xét theo rule, severity và ngữ cảnh.
- [ ] Coverage, duplication và complexity được đọc đúng phạm vi.
- [ ] Quality gate ở trạng thái Passed trên commit mới nhất.
- [ ] Không có required check bị skip, pending hoặc error ngoài chính sách.
- [ ] Các issue cũ liên quan đến khu vực PR thay đổi đã được đánh giá.
- [ ] Reviewer đã xem xét logic nghiệp vụ, thiết kế, tương thích và rủi ro ngoài công cụ.
- [ ] Ngoại lệ hoặc bypass, nếu có, được phê duyệt và truy vết.
- [ ] Branch protection hoặc merge queue xác nhận đủ điều kiện tích hợp.
- [ ] Sau merge có phân tích nhánh đích và cập nhật báo cáo tổng thể.

## Kết luận

Phân tích pull request tạo ra điểm kiểm soát chất lượng trước khi thay đổi đi vào nhánh dùng chung. Nó kết hợp build, test, static analysis, coverage, duplication, complexity và quality gate để cung cấp bằng chứng về tác động của mã mới. Baseline và commit chính xác giúp phân biệt vấn đề mới với nợ tồn đọng; trạng thái pending, error hoặc thiếu report phải được thể hiện rõ để tránh kết luận sai. Quality gate và branch protection thực thi những điều kiện bắt buộc, còn reviewer đánh giá logic nghiệp vụ, thiết kế và rủi ro mà công cụ không thể hiểu đầy đủ. Khi các kiểm tra được chạy lại trên commit mới nhất, ngoại lệ được quản lý minh bạch và nhánh chính tiếp tục được phân tích sau merge, quyết định tích hợp sẽ nhất quán, có thể giải thích và dựa trên bằng chứng.
