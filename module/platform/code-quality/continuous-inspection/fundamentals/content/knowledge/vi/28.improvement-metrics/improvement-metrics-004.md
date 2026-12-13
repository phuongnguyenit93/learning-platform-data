# Theo dõi vấn đề mới, vấn đề tồn đọng và lỗi tái xuất hiện

Đánh giá chất lượng mã liên tục chỉ tạo ra giá trị khi nhóm theo dõi được vấn đề nào vừa xuất hiện, vấn đề nào đã tồn tại và lỗi nào đã quay lại sau khi được sửa. Ba nhóm này phản ánh những trạng thái khác nhau của chất lượng phần mềm. Nếu gộp tất cả vào một con số tổng, nhóm khó biết thay đổi mới có làm chất lượng xấu đi hay không, nợ kỹ thuật cũ đang giảm hay tăng và một bản sửa trước đó có thực sự bền vững.

Trong quy trình có rule, quality profile và quality gate, mỗi lần phân tích cần được gắn với đúng commit, nhánh, pull request (PR), baseline và phiên bản cấu hình. Finding mới cần được phát hiện trên phạm vi thay đổi; finding tồn đọng cần được theo dõi qua thời gian; lỗi tái xuất hiện cần được liên kết với finding hoặc defect đã xử lý trước đó. Các chỉ số phải có định nghĩa rõ, có thể truy vết về bằng chứng và được dùng để cải tiến quy trình thay vì xếp hạng cá nhân.

## 1. Phân biệt ba nhóm vấn đề

Trước khi đo lường, nhóm cần thống nhất cách gọi và điều kiện phân loại.

### Vấn đề mới (new issue)

Vấn đề mới là finding được phát hiện lần đầu trong phạm vi theo dõi hiện tại, hoặc được công cụ xác định là phát sinh từ thay đổi mới so với baseline. Ví dụ:

- Một PR thêm nhánh điều kiện có thể gây null dereference.
- Một đoạn mã mới tạo truy vấn không tham số hóa.
- Một phương thức mới có complexity vượt ngưỡng.
- Một dòng mã mới không có test thực thi theo điều kiện coverage của dự án.
- Một thay đổi mới tạo thêm đoạn mã trùng lặp.

Cần phân biệt “mới được phát hiện” với “mới được tạo ra”. Một finding có thể xuất hiện lần đầu trong dashboard hôm nay nhưng đã tồn tại từ lâu vì trước đây rule chưa được bật hoặc analyzer chưa hỗ trợ file đó. Khi có thể, hãy dùng thời điểm introduced hoặc first-seen cùng lịch sử cấu hình để tránh gán nhầm nguyên nhân.

### Vấn đề tồn đọng (existing/backlog issue)

Vấn đề tồn đọng là finding đã tồn tại trước phạm vi thay đổi hoặc trước kỳ đo hiện tại và chưa được xử lý dứt điểm. Ví dụ:

- Một phương thức phức tạp từ nhiều tháng trước vẫn chưa được refactor.
- Một cảnh báo xử lý exception chưa được sửa.
- Một đoạn code trùng lặp vẫn còn ở hai module.
- Một finding bảo mật đã được xác nhận nhưng đang chờ kế hoạch khắc phục.

Backlog không đồng nghĩa với finding vô hại. Nó là tập công việc cần được đánh giá, ưu tiên và quản lý. Một finding cũ có thể trở thành rủi ro nghiêm trọng khi bối cảnh sử dụng thay đổi hoặc khi một lỗ hổng được khai thác rộng hơn.

### Lỗi tái xuất hiện (reintroduced/regressed issue)

Lỗi tái xuất hiện xảy ra khi một vấn đề đã được sửa hoặc đóng lại xuất hiện trở lại. Có hai trường hợp cần phân biệt:

- **Cùng một finding được mở lại:** hệ thống theo dõi nhận diện cùng issue identity và chuyển trạng thái từ resolved/closed sang reopened.
- **Finding tương đương xuất hiện lại:** công cụ không nhận diện được cùng identity, nhưng phân tích hoặc review xác định cùng nguyên nhân hay mẫu lỗi đã quay lại sau một thay đổi.

Ví dụ, một PR sửa kiểm tra null ở phương thức xử lý đơn hàng. Một PR sau đó thay thế logic và vô tình bỏ kiểm tra đó. Nếu hệ thống nhận diện cùng issue, finding được reopened; nếu vị trí hoặc cấu trúc thay đổi khiến identity khác, nhóm cần liên kết finding mới với defect cũ để theo dõi recurrence.

| Nhóm | Thời điểm hình thành | Trạng thái thường gặp | Câu hỏi quản lý |
|---|---|---|---|
| Vấn đề mới | Được giới thiệu trong thay đổi mới hoặc phát hiện lần đầu theo baseline | New/Open | Thay đổi nào đưa vấn đề vào? |
| Vấn đề tồn đọng | Đã có từ trước và chưa được giải quyết | Open/Existing | Rủi ro và tuổi của vấn đề là gì? |
| Lỗi tái xuất hiện | Đã được sửa/đóng rồi xuất hiện lại | Reopened/Regressed hoặc finding mới được liên kết | Vì sao bản sửa không được duy trì? |

Một finding có thể thay đổi nhóm theo thời gian. Vấn đề mới hôm nay sẽ trở thành backlog nếu chưa xử lý trong kỳ tiếp theo. Khi nó được sửa rồi quay lại, nó được theo dõi như lỗi tái xuất hiện.

## 2. Xác định đơn vị theo dõi và identity của finding

Muốn đo xu hướng đáng tin cậy, nhóm phải biết khi nào hai lần phát hiện là cùng một vấn đề. Không thể chỉ dựa vào số dòng hoặc vị trí file vì refactor, rename và di chuyển mã có thể làm vị trí thay đổi.

Một finding thường có các thuộc tính:

- Project hoặc repository.
- Rule ID và loại vấn đề.
- File, module và vị trí code.
- Message hoặc mô tả kỹ thuật.
- Severity/priority theo quy ước công cụ.
- First-seen hoặc introduced date nếu có.
- Commit SHA, branch, PR và baseline liên quan.
- Trạng thái hiện tại và lịch sử chuyển trạng thái.
- Assignee, nhóm sở hữu và hạn xử lý nếu được quản lý.
- Fingerprint hoặc issue key do công cụ tạo.

### Fingerprint và issue key

Analyzer có thể tạo fingerprint dựa trên rule, vị trí, cấu trúc mã hoặc thông tin nội bộ. Một số nền tảng cung cấp issue key ổn định để liên kết finding qua nhiều lần phân tích. Cách tạo identity khác nhau theo công cụ và phiên bản.

Khi finding di chuyển do refactor, identity có thể được giữ hoặc thay đổi. Vì vậy:

- Ưu tiên issue key/fingerprint chính thức nếu công cụ hỗ trợ.
- Kiểm tra hành vi khi rename, move hoặc split file.
- Không tự ghép hai finding chỉ vì cùng tên rule.
- Khi công cụ tạo issue mới sau refactor, lưu liên kết tới finding trước nếu nhóm xác nhận cùng nguyên nhân.
- Ghi nhận thay đổi rule hoặc analyzer có thể làm identity thay đổi.

### Đếm finding hay đếm defect?

Một defect có thể tạo nhiều finding ở nhiều vị trí; một finding cũng có thể phản ánh một vấn đề có phạm vi rộng. Ví dụ, cùng một lỗi thiết kế có thể bị báo ở nhiều call site. Nhóm nên thống nhất đơn vị báo cáo:

- **Finding count:** số issue/finding do công cụ quản lý.
- **Defect count:** số nguyên nhân lỗi đã được con người xác nhận, có thể liên kết nhiều finding.
- **Affected file count:** số file có ít nhất một finding.
- **Affected change count:** số PR/commit có đưa vào hoặc làm tái xuất hiện vấn đề.

Không trộn các đơn vị này trong cùng một biểu đồ mà không ghi nhãn. Nếu thay đổi cách đếm, phải cập nhật định nghĩa metric và đánh dấu mốc thời gian để tránh tạo xu hướng giả.

## 3. Xác định baseline để phân loại vấn đề mới

Baseline là mốc so sánh dùng để xác định phạm vi mã mới hoặc trạng thái trước đó. Tùy công cụ, baseline có thể là nhánh chính, phiên bản phát hành, merge base của PR, một mốc thời gian hoặc một lần phân tích đã chọn.

Một baseline phù hợp cần:

- Xác định được commit hoặc revision cụ thể.
- Nhất quán giữa các lần phân tích cần so sánh.
- Phù hợp với loại phân tích: branch, PR hay toàn project.
- Được cập nhật theo quy trình có chủ đích.
- Có thể truy vết khi kết quả thay đổi.

### PR baseline

Với PR, phạm vi thay đổi thường được xác định bằng source commit và target/base commit. Scanner cần đủ Git history để tìm merge base và tính đúng diff. Nếu checkout nông hoặc target branch chưa được fetch, công cụ có thể không xác định đúng mã mới. Khi đó, finding cũ có thể bị phân loại nhầm thành mới hoặc ngược lại.

### Main branch baseline

Với phân tích nhánh chính, công cụ có thể theo dõi vấn đề mới so với một mốc New Code Period hoặc baseline đã cấu hình. Nhóm cần biết baseline thay đổi khi nào và theo quy tắc nào. Nếu baseline được tự động chuyển theo thời gian, dashboard cần thể hiện rõ kỳ đo để so sánh công bằng.

### Không thay baseline để làm đẹp số liệu

Thay baseline có thể làm số vấn đề mới giảm hoặc tăng mà source code không thay đổi. Mọi thay đổi baseline cần có lý do, người phê duyệt, thời điểm hiệu lực và ghi chú trong báo cáo. Không reset baseline chỉ để làm quality gate chuyển sang xanh.

## 4. Vòng đời của finding

Theo dõi vấn đề cần một vòng đời trạng thái thống nhất. Tên trạng thái cụ thể phụ thuộc nền tảng, nhưng nhóm có thể chuẩn hóa ý nghĩa.

| Trạng thái | Ý nghĩa | Hành động tiếp theo |
|---|---|---|
| New | Finding vừa được phát hiện trong phạm vi mới | Xác minh và phân loại |
| Open | Finding đã được xác nhận hoặc chấp nhận xử lý | Giao chủ sở hữu và kế hoạch |
| Confirmed | Đã xác minh là vấn đề thực | Ưu tiên khắc phục |
| In progress | Đang có người xử lý | Theo dõi thay đổi và bằng chứng |
| Resolved/Fixed | Bản sửa đã được xác nhận qua phân tích/test | Theo dõi lần phân tích kế tiếp |
| Closed | Đã xác minh không còn cần theo dõi hoặc quy trình đã hoàn tất | Giữ lịch sử |
| Reopened | Finding đã đóng nhưng xuất hiện lại | Điều tra nguyên nhân tái xuất hiện |
| False positive | Finding không phản ánh vấn đề thực theo bằng chứng | Ghi lý do và người xác nhận |
| Accepted risk | Vấn đề được chấp nhận có chủ đích | Ghi người phê duyệt, phạm vi và thời hạn xem xét |

Một số công cụ dùng trạng thái Resolved cho cả Fixed, Won't Fix hoặc False Positive. Không nên suy luận ý nghĩa chỉ từ tên trạng thái; hãy xem cách sản phẩm lưu resolution và cách dashboard tính số lượng.

### Chuyển trạng thái phải có bằng chứng

- Chuyển sang Fixed khi bản sửa đã có trong source và lần phân tích phù hợp xác nhận finding không còn.
- Chuyển sang False Positive khi đã kiểm tra rule, code path và điều kiện thực tế, có lý do rõ.
- Chuyển sang Accepted Risk khi người có thẩm quyền chấp thuận rủi ro trong phạm vi và thời hạn cụ thể.
- Chuyển sang Reopened khi cùng vấn đề xuất hiện lại hoặc bản sửa không còn hiệu lực.
- Không đóng finding chỉ vì dòng mã bị exclude hoặc rule bị tắt mà không ghi nhận lý do.

Nếu công cụ tự động chuyển trạng thái dựa trên kết quả scan, cần biết điều kiện chuyển và cách xử lý khi file bị xóa, đổi tên hoặc không còn trong phạm vi phân tích.

## 5. Theo dõi vấn đề mới theo commit và pull request

Đối với CI và PR, mục tiêu là phát hiện vấn đề được đưa vào bởi thay đổi hiện tại trước khi merge. Một quy trình có thể thực hiện:

1. Checkout đúng source commit và target/base commit.
2. Fetch đủ Git history để xác định merge base.
3. Chạy build, test và analyzer với rule/profile đã pin.
4. Tạo coverage report từ test run hiện tại.
5. Gửi kết quả phân tích gắn với PR key và commit SHA.
6. So sánh finding với baseline đúng.
7. Phân loại finding mới, finding cũ và finding đã reopened.
8. Đánh giá quality gate trên mã mới theo chính sách dự án.
9. Lưu log, report và metadata để truy vết.

PR nên hiển thị finding mới theo vị trí code nếu nền tảng hỗ trợ. Reviewer có thể xem vấn đề trong ngữ cảnh diff và yêu cầu sửa trước khi merge. Với finding tồn đọng ngoài diff, nhóm có thể hiển thị riêng để không làm nhiễu review.

### Các nguyên nhân phân loại sai

- Thiếu target branch hoặc merge base.
- Checkout shallow không đủ history.
- Scanner chạy trên commit khác với test report.
- Source/test path hoặc exclusion thay đổi.
- Baseline được cập nhật giữa các lần chạy.
- Rule/profile hoặc analyzer version khác.
- PR bị rebase hoặc force push nhưng kết quả cũ chưa được thay thế.
- Một file không được phân tích do lỗi build hoặc thiếu binary.

Khi kết quả PR bất thường, hãy kiểm tra metadata commit và phạm vi diff trước khi kết luận số finding thực sự tăng hoặc giảm.

## 6. Theo dõi backlog theo tuổi, mức độ và phạm vi

Số finding tồn đọng tổng thể cho biết quy mô backlog nhưng chưa đủ để ưu tiên. Nhóm cần biết vấn đề nào nghiêm trọng, đã tồn tại bao lâu, ảnh hưởng khu vực nào và có đang làm chậm thay đổi hay không.

Các chiều phân tích hữu ích:

- **Severity:** mức tác động hoặc độ ưu tiên theo mô hình công cụ.
- **Age:** thời gian từ first-seen/introduced đến hiện tại.
- **Module/component:** khu vực chịu ảnh hưởng.
- **Rule/type:** nhóm lỗi hoặc vấn đề bảo trì.
- **Owner/team:** nhóm có trách nhiệm xử lý.
- **Exposure:** mã có được gọi trong production hoặc nằm trên đường dữ liệu nhạy cảm không.
- **Trend:** backlog đang tăng, giảm hay đứng yên.
- **SLA/target date:** thời hạn xử lý theo chính sách nhóm.

### Tuổi của finding

Có thể tính tuổi finding như sau:

\[
AgeDays = CurrentDate - FirstSeenDate
\]

Nếu công cụ có introduced date đáng tin cậy, dùng ngày đó. Nếu chỉ có first-seen date, ghi rõ đây là thời điểm hệ thống phát hiện, không nhất thiết là thời điểm vấn đề được đưa vào source.

Nên theo dõi phân bố tuổi theo nhóm, ví dụ:

- 0–7 ngày.
- 8–30 ngày.
- 31–90 ngày.
- Trên 90 ngày.

Các khoảng này chỉ là ví dụ. Hãy chọn theo nhịp phát hành, mức độ rủi ro và năng lực xử lý của nhóm.

### Không dùng tuổi trung bình một mình

Một số ít finding rất cũ có thể kéo tuổi trung bình lên; nhiều finding mới có thể làm tuổi trung bình giảm dù backlog tổng tăng. Hãy xem median age, phân bố theo nhóm tuổi và số finding quá hạn. Cần giữ định nghĩa nhất quán khi finding được reopen: có thể theo dõi cả tuổi từ first-seen ban đầu và thời gian kể từ lần reopen gần nhất.

## 7. Theo dõi lỗi tái xuất hiện và chất lượng bản sửa

Lỗi tái xuất hiện là tín hiệu cho thấy bản sửa trước đó có thể chưa giải quyết nguyên nhân gốc, test chưa bảo vệ đúng hành vi hoặc thay đổi sau này đã làm mất điều kiện an toàn.

Các tình huống thường gặp:

- Bản sửa chỉ xử lý một call site nhưng cùng lỗi còn ở nơi khác.
- Test kiểm tra happy path nhưng thiếu boundary/error path.
- Refactor thay thế logic cũ và vô tình bỏ validation.
- Một branch bảo trì không nhận bản sửa từ main.
- Cherry-pick thiếu commit phụ thuộc.
- Rule hoặc analyzer thay đổi khiến finding được phát hiện lại.
- File bị exclude trong một kỳ phân tích rồi được đưa lại vào phạm vi.

### Xác nhận recurrence

Trước khi ghi nhận một lỗi tái xuất hiện, hãy kiểm tra:

1. Finding cũ có cùng issue key/fingerprint không?
2. Rule ID và định nghĩa rule có thay đổi không?
3. Vị trí code đã đổi do rename/refactor hay logic thực sự mới?
4. Bản sửa cũ có còn trong lịch sử nhánh đang phân tích không?
5. Finding có bị ẩn bởi exclusion hoặc thay đổi baseline không?
6. Có test regression bảo vệ hành vi đã sửa không?
7. Lỗi mới có cùng nguyên nhân gốc hay chỉ cùng thông báo?

Nếu cùng issue được mở lại, giữ liên kết tới lịch sử cũ. Nếu là finding mới có cùng nguyên nhân, tạo quan hệ recurrence/related issue theo khả năng công cụ hoặc hệ thống quản lý công việc.

### Recurrence rate

Có thể định nghĩa tỷ lệ tái xuất hiện trong một kỳ:

\[
RecurrenceRate =
\frac{ReopenedIssuesDuringPeriod}
{IssuesPreviouslyResolvedAndEligible}
\times 100\%
\]

Mẫu số cần được định nghĩa rõ. Một cách khác là tính số lỗi tái xuất hiện chia cho số issue đã đóng trong cùng kỳ, nhưng hai cách có ý nghĩa khác nhau. Không so sánh tỷ lệ giữa nhóm nếu cách xác định tập issue eligible khác nhau.

Nên phân tích recurrence theo rule, module, loại bản sửa và nhóm nguyên nhân. Mục tiêu là tìm điểm yếu trong test, review hoặc quy trình phát hành, không dùng tỷ lệ này để quy trách nhiệm cá nhân.

## 8. Các chỉ số đo lường vấn đề mới và tồn đọng

Một dashboard hữu ích nên kết hợp số lượng, tỷ lệ, tuổi và xu hướng. Một chỉ số đơn lẻ có thể tạo ấn tượng sai.

| Chỉ số | Cách tính gợi ý | Ý nghĩa |
|---|---|---|
| New issues | Số finding mới trong kỳ hoặc PR | Tác động của thay đổi mới |
| Existing backlog | Số finding Open/Confirmed tại thời điểm đo | Quy mô nợ hiện tại |
| Resolved issues | Số finding được xác nhận Fixed trong kỳ | Khối lượng đã xử lý |
| Reopened issues | Số finding đã đóng nhưng quay lại trong kỳ | Độ bền của bản sửa |
| Net backlog change | New + Reopened - Resolved - các mục đóng hợp lệ | Backlog tăng/giảm ròng |
| Backlog age median | Trung vị tuổi của finding đang mở | Thời gian tồn tại điển hình |
| Overdue issues | Số finding quá hạn theo chính sách | Công việc chưa được xử lý đúng hạn |
| New issue density | Finding mới trên đơn vị thay đổi | Mật độ vấn đề theo khối lượng thay đổi |
| Recurrence rate | Reopened chia tập issue đã xử lý đủ điều kiện | Mức độ lỗi quay lại |
| Fix lead time | Thời gian từ first-seen/open đến fixed | Tốc độ xử lý finding |

### Net backlog change

Một phép tính đơn giản:

\[
NetBacklogChange = New + Reopened - Resolved
\]

Cần thống nhất cách xử lý false positive, accepted risk, duplicate và finding bị loại khỏi phạm vi. Nếu nhóm chuyển finding sang False Positive, backlog hiển thị có thể giảm nhưng không phải do mã được sửa. Vì vậy, nên báo cáo riêng số mục được sửa và số mục được đóng bằng quyết định quản trị.

### New issue density

Có thể chuẩn hóa theo quy mô thay đổi:

\[
NewIssueDensity =
\frac{NewIssues}
{ChangedLOC} \times 1000
\]

Đơn vị là finding trên 1.000 dòng mã thay đổi. Metric này giúp so sánh thay đổi có quy mô khác nhau, nhưng phụ thuộc cách công cụ tính LOC, cách xử lý file rename/generated code và loại finding được tính. Với một PR rất nhỏ, tỷ lệ có thể biến động mạnh; nên xem cùng số tuyệt đối và xu hướng nhiều kỳ.

### Fix lead time

\[
FixLeadTime = FixedAt - FirstSeenAt
\]

Nếu finding được reopen, có thể lưu nhiều khoảng thời gian: tổng tuổi từ lần đầu phát hiện, thời gian mở của chu kỳ hiện tại và thời gian từ reopen đến fixed lần tiếp theo. Không thay đổi định nghĩa giữa các kỳ mà không ghi chú.

## 9. Đo chất lượng mới cùng coverage, duplication và complexity

Các metric chất lượng thường được dùng trong quality gate, nhưng cần xem chúng cùng finding mới và backlog.

### Coverage trên mã mới

Coverage của mã mới cho biết phần mã thay đổi được test thực thi theo loại coverage đã chọn. Hãy xác định line coverage hay branch coverage, phạm vi source và cách nhập report. Coverage giảm có thể phản ánh test thiếu, nhưng cũng có thể do report không được tạo, đường dẫn sai hoặc file mới chưa được đưa vào báo cáo.

### Duplication mới

Theo dõi duplication được giới thiệu bởi PR giúp tránh tăng mã trùng lặp. Cần phân biệt duplication mới trên diff với tỷ lệ duplication toàn project. Một thay đổi có thể giảm tỷ lệ toàn project chỉ vì thêm nhiều dòng mã mới không trùng, dù số đoạn trùng lặp thực tế vẫn tăng.

### Complexity mới

Theo dõi phương thức hoặc thành phần mới vượt ngưỡng complexity giúp reviewer tập trung vào code dễ bảo trì kém. Metric cần ghi rõ định nghĩa, đơn vị và ngưỡng. Không so sánh điểm từ các analyzer khác nhau nếu định nghĩa complexity khác.

### Kết hợp metric với finding

Một PR có coverage cao nhưng vẫn có finding bảo mật nghiêm trọng; một PR có ít finding nhưng tăng duplication; một PR giảm complexity nhưng vô tình làm mất validation. Không dùng một metric để thay thế việc xem các bằng chứng còn lại.

| Tình huống | Cách diễn giải phù hợp |
|---|---|
| New issues tăng, coverage giảm | Kiểm tra logic mới, test và phạm vi report |
| New issues giảm nhưng exclusions tăng | Kiểm tra finding có bị ẩn do thay đổi phạm vi |
| Backlog giảm, false positives tăng | Tách số sửa thật khỏi số đóng do phân loại |
| Reopened tăng sau refactor | Kiểm tra test regression và việc giữ nguyên hành vi |
| Duplication mới tăng nhưng tổng tỷ lệ giảm | Xem số đoạn trùng và denominator |
| Complexity giảm nhưng lỗi runtime tăng | Metric cấu trúc không thay thế test hành vi |

## 10. Thiết kế dashboard theo nhiều góc nhìn

Một dashboard chỉ hiển thị tổng issue có thể không giúp nhóm quyết định. Nên tổ chức theo các góc nhìn khác nhau.

### Góc nhìn PR

Hiển thị:

- Số finding mới theo severity.
- Finding mới trên diff và vị trí code.
- Coverage của mã mới.
- Duplication và complexity mới.
- Finding được reopen trong PR.
- Quality gate và các điều kiện chưa đạt.

### Góc nhìn backlog

Hiển thị:

- Tổng finding đang mở.
- Phân bố theo severity và tuổi.
- Backlog theo module/team.
- Finding quá hạn.
- Số mục được sửa, accepted risk và false positive.
- Xu hướng backlog tăng/giảm theo tuần hoặc sprint.

### Góc nhìn độ bền bản sửa

Hiển thị:

- Số issue reopened theo kỳ.
- Recurrence rate theo rule/module.
- Thời gian từ reopen đến fixed.
- Nhóm nguyên nhân tái xuất hiện.
- Tỷ lệ issue có test regression tương ứng nếu có thể thu thập.

### Góc nhìn cấu hình và độ tin cậy dữ liệu

Hiển thị:

- Scanner/analyzer version.
- Quality profile và gate revision.
- Baseline, source SHA và base SHA.
- Lần phân tích thành công/thất bại.
- Số báo cáo thiếu hoặc không được nhập.
- Thay đổi exclusions và phạm vi source.

Không tạo dashboard từ nhiều nguồn mà không đồng bộ thời điểm và định nghĩa. Nếu issue tracker, CI và quality platform cập nhật không đồng thời, cần ghi rõ timestamp và nguồn của từng chỉ số.

## 11. Quy trình xử lý finding mới

Một finding mới nên được xử lý theo luồng nhất quán:

1. **Tiếp nhận:** ghi nhận issue key, rule, vị trí, commit và PR.
2. **Xác minh:** đọc code path, hiểu điều kiện kích hoạt và đánh giá finding có thực không.
3. **Phân loại:** severity, tác động, phạm vi, độ tin cậy và khả năng khai thác nếu liên quan bảo mật.
4. **Ưu tiên:** xử lý ngay, trước merge, trong sprint hoặc theo backlog có hạn.
5. **Giao trách nhiệm:** chỉ định owner/team và ngày xem xét.
6. **Khắc phục:** sửa nguyên nhân, không chỉ làm mất cảnh báo.
7. **Bổ sung kiểm chứng:** test regression, test boundary hoặc phân tích bổ sung.
8. **Xác nhận:** chạy lại analyzer trên commit mới và kiểm tra finding đã biến mất.
9. **Theo dõi:** xem các lần phân tích sau để phát hiện recurrence.

Không đóng finding chỉ vì cảnh báo biến mất sau khi file bị loại khỏi phạm vi. Nếu finding không còn hợp lệ do thay đổi kiến trúc hoặc rule, ghi rõ bằng chứng và trạng thái phù hợp.

## 12. Quản lý backlog theo rủi ro và khả năng xử lý

Backlog thường lớn hơn năng lực xử lý trong một sprint. Cần ưu tiên dựa trên tác động và bằng chứng.

Một mô hình ưu tiên có thể xét:

- Severity do analyzer xác định.
- Mức ảnh hưởng đến người dùng hoặc dữ liệu.
- Khả năng khai thác và exposure với finding bảo mật.
- Tần suất code path được sử dụng.
- Phạm vi ảnh hưởng khi lỗi xảy ra.
- Tuổi và việc đã quá hạn.
- Chi phí sửa và rủi ro regression.
- Quan hệ với thay đổi đang thực hiện.

Có thể phân nhóm:

- **Sửa ngay:** vấn đề nghiêm trọng, rủi ro cao hoặc đang chặn release.
- **Sửa trong thay đổi hiện tại:** finding nằm trong code path đang chỉnh sửa và có thể xử lý an toàn.
- **Đưa vào sprint:** vấn đề có tác động đáng kể nhưng cần kế hoạch.
- **Theo dõi có thời hạn:** accepted risk hoặc finding cần thêm bằng chứng.
- **Loại bỏ có căn cứ:** false positive hoặc finding không còn áp dụng.

Không dùng severity một mình làm thứ tự xử lý. Một finding medium trong luồng thanh toán có thể cần ưu tiên hơn finding high trong code không thể truy cập, tùy bằng chứng và mô hình rủi ro của hệ thống.

### Boy Scout Rule và giới hạn phạm vi

Khi sửa một khu vực, nhóm có thể xử lý thêm một số vấn đề cũ gần đó nếu rủi ro thấp và test bảo vệ đủ. Tuy nhiên, không nên biến mọi PR thành dự án refactor lớn. Giữ thay đổi có phạm vi rõ giúp review, kiểm thử và rollback dễ hơn.

## 13. Điều tra lỗi tái xuất hiện theo nguyên nhân gốc

Khi một finding quay lại, chỉ sửa vị trí mới có thể chưa đủ. Cần tìm nguyên nhân khiến bản sửa trước không bền.

Các câu hỏi điều tra:

- Bản sửa trước có xử lý nguyên nhân hay chỉ chặn biểu hiện?
- Có test nào tái hiện lỗi trước khi sửa không?
- Test có assertion cho điều kiện gây lỗi hay chỉ kiểm tra kết quả chung?
- Có nhánh release hoặc module khác chưa nhận bản sửa?
- Refactor có thay đổi control flow hoặc bỏ validation không?
- Review có bỏ qua finding do cảnh báo quá nhiều không?
- Rule/profile có bị thay đổi hoặc tắt giữa hai lần phân tích không?
- Có suppression/exclusion nào che finding trong một khoảng thời gian không?

### Phân loại nguyên nhân recurrence

| Nhóm nguyên nhân | Ví dụ | Hành động cải tiến |
|---|---|---|
| Bản sửa chưa đầy đủ | Chỉ sửa một call site | Kiểm tra các call site và abstraction chung |
| Thiếu test regression | Không có test cho điều kiện tái xuất hiện | Bổ sung test tái hiện và boundary |
| Merge/cherry-pick thiếu | Nhánh bảo trì không nhận commit sửa lỗi | Kiểm tra chiến lược đồng bộ nhánh |
| Refactor làm mất bảo vệ | Validation bị bỏ trong thay đổi cấu trúc | Thêm test contract và review checklist |
| Rule/config drift | Rule bị tắt hoặc profile khác | Quản trị cấu hình và audit |
| Identity thay đổi | Công cụ tạo issue key mới sau rename | Liên kết finding cũ/mới bằng bằng chứng |
| False closure | Finding đóng trước khi xác nhận | Siết điều kiện chuyển trạng thái |

Mỗi recurrence nghiêm trọng nên có ghi nhận nguyên nhân và hành động phòng ngừa. Mục tiêu là cải thiện chất lượng test, review, cấu hình hoặc cách sửa, không chỉ giảm số reopened trên dashboard.

## 14. Ví dụ thực tế: finding null handling được sửa rồi quay lại

Giả sử analyzer phát hiện một phương thức có thể dereference một đối tượng null trong luồng tạo đơn hàng.

### Lần đầu phát hiện

- Finding được tạo trên PR 142.
- Issue key là Q-381.
- Rule cảnh báo null dereference.
- Nhóm xác nhận có đường chạy khiến dữ liệu đầu vào thiếu.
- Developer bổ sung validation và test cho input null.
- Analyzer chạy lại trên commit mới, finding không còn.
- Issue Q-381 được đánh dấu Fixed.

### Lần tái xuất hiện

Một PR sau đó refactor phương thức tạo đơn hàng và thay đổi cách lấy thông tin khách hàng. Validation cũ bị bỏ qua trong một nhánh mới. Analyzer phát hiện lại vấn đề.

Nếu công cụ nhận diện cùng identity, Q-381 chuyển sang Reopened. Nếu fingerprint khác vì file hoặc cấu trúc đã đổi, nhóm tạo finding mới Q-527 và liên kết với Q-381 sau khi xác minh cùng nguyên nhân.

### Cách xử lý

1. So sánh diff của bản sửa trước với thay đổi refactor.
2. Xác định điều kiện đầu vào làm validation bị bỏ qua.
3. Bổ sung test cho cả đường gọi cũ và đường gọi mới.
4. Đưa validation về một điểm dùng chung nếu thiết kế phù hợp.
5. Chạy unit test, test module và analyzer.
6. Xác nhận finding không còn trên commit mới.
7. Ghi recurrence và nguyên nhân là thiếu test bảo vệ nhánh refactor.
8. Xem lại checklist review cho thay đổi liên quan luồng tạo đơn hàng.

Trong báo cáo, cần phân biệt số finding reopened với số finding mới. Nếu chỉ đếm tổng số issue mở, nhóm sẽ không biết chất lượng bản sửa trước có vấn đề hay không.

## 15. Diễn giải xu hướng mà không tạo động cơ sai

Metric chất lượng có thể bị thao túng vô ý nếu trở thành chỉ tiêu cá nhân. Ví dụ:

- Giảm finding bằng cách thêm exclusion rộng.
- Tăng resolved count bằng cách đánh dấu false positive hàng loạt.
- Giảm backlog bằng cách thay baseline.
- Tăng coverage bằng test không có assertion hữu ích.
- Giảm complexity bằng cách chia nhỏ phương thức nhưng làm tăng coupling.
- Giảm recurrence bằng cách không liên kết finding mới với finding cũ.

Để giảm các động cơ sai:

- Đo ở cấp nhóm, module hoặc sản phẩm thay vì xếp hạng cá nhân.
- Công bố định nghĩa metric và cách xử lý ngoại lệ.
- Báo cáo cả số tuyệt đối và tỷ lệ.
- Theo dõi thay đổi exclusions, profile và baseline.
- Phân biệt fixed, false positive, accepted risk và duplicate.
- Kiểm tra chất lượng test và code review bên cạnh metric.
- Đọc xu hướng trong nhiều kỳ thay vì kết luận từ một snapshot.

Metric là tín hiệu để đặt câu hỏi và chọn hành động. Nó không tự chứng minh nguyên nhân hoặc chất lượng tổng thể.

## 16. Thiết lập mục tiêu cải tiến và quality gate

Nhóm có thể đặt mục tiêu theo từng giai đoạn:

- Không đưa thêm finding nghiêm trọng vào mã mới.
- Không để coverage mã mới giảm dưới ngưỡng đã thống nhất.
- Giảm backlog quá hạn theo từng module.
- Giảm số finding reopened qua việc bổ sung test regression.
- Rút ngắn thời gian xử lý finding có rủi ro cao.
- Không tăng duplication hoặc complexity mới vượt chính sách.

Quality gate nên tập trung vào điều kiện có thể đo và có ý nghĩa với thay đổi hiện tại. Ví dụ, gate có thể kiểm tra finding mới theo severity, coverage mã mới và duplication mới nếu nền tảng hỗ trợ. Backlog cũ nên được quản lý bằng mục tiêu và kế hoạch riêng để tránh khiến mọi PR bị chặn bởi nợ kỹ thuật lịch sử.

### Đặt mục tiêu có thể kiểm chứng

Một mục tiêu tốt cần có:

- Metric và định nghĩa cụ thể.
- Baseline hoặc kỳ đo ban đầu.
- Giá trị mục tiêu và thời hạn.
- Phạm vi project/module.
- Nguồn dữ liệu.
- Chủ sở hữu hành động.
- Cách xử lý ngoại lệ.

Ví dụ: “Trong ba sprint tới, giảm số finding mức cao quá hạn trên module order từ 18 xuống dưới 10, không tăng finding nghiêm trọng mới trên PR và bổ sung regression test cho mọi finding reopened đã xác nhận.” Mục tiêu này có phạm vi, kỳ hạn và hành động rõ hơn mục tiêu chung như “cải thiện code quality”.

## 17. Kiểm soát chất lượng dữ liệu và thay đổi công cụ

Xu hướng chỉ có ý nghĩa khi cách thu thập dữ liệu đủ ổn định. Khi analyzer, profile hoặc phạm vi source thay đổi, số finding có thể thay đổi dù source không đổi.

Cần ghi nhận trong mỗi lần phân tích:

- Commit SHA và branch/PR key.
- Base commit hoặc baseline.
- Scanner/analyzer version.
- Quality profile và quality gate revision.
- Source/test scope và exclusions.
- Coverage report identity và thời điểm tạo.
- Analysis task/run ID.
- Trạng thái upload và xử lý báo cáo.

Khi nâng analyzer hoặc bật rule mới, chạy phân tích thử trên cùng commit trước/sau để đo tác động. Nếu finding tăng do công cụ phát hiện tốt hơn, ghi nhận đó là thay đổi khả năng phát hiện thay vì kết luận nhóm vừa tạo thêm lỗi. Tương tự, finding giảm do rule bị bỏ hoặc file bị loại trừ không chứng minh code đã tốt hơn.

### Xử lý dữ liệu thiếu

Nếu scanner không chạy, report coverage thiếu hoặc server không nhận báo cáo, không ghi nhận số finding bằng 0. Giá trị 0 nghĩa là đã phân tích thành công và không có finding theo định nghĩa; dữ liệu thiếu nghĩa là chưa có kết luận. Dashboard cần phân biệt:

- Analysis completed with zero findings.
- Analysis completed with findings.
- Analysis failed or incomplete.
- Report missing or stale.
- Data unavailable for the selected scope.

Không chuyển trạng thái lỗi phân tích thành pass hoặc dùng snapshot cũ để lấp dữ liệu thiếu mà không ghi rõ.

## 18. Checklist theo dõi vấn đề mới, tồn đọng và lỗi tái xuất hiện

- [ ] Đã thống nhất định nghĩa new, existing/backlog, resolved và reopened.
- [ ] Finding có issue key/fingerprint và metadata để truy vết.
- [ ] Đã phân biệt finding count với defect count.
- [ ] Baseline được xác định theo commit hoặc quy tắc rõ ràng.
- [ ] PR analysis dùng đúng source SHA, target/base SHA và merge base.
- [ ] Finding mới được hiển thị theo diff khi công cụ hỗ trợ.
- [ ] Backlog được phân tích theo severity, tuổi, module và owner.
- [ ] Fixed chỉ được xác nhận sau khi có phân tích/test phù hợp.
- [ ] False positive và accepted risk có lý do, người phê duyệt và phạm vi.
- [ ] Reopened issue được liên kết với lịch sử xử lý trước.
- [ ] Có test regression cho lỗi đã tái xuất hiện.
- [ ] Dashboard tách new, backlog, resolved và reopened.
- [ ] Metric có công thức, denominator, thời điểm và nguồn dữ liệu rõ.
- [ ] Coverage, duplication và complexity được đo trên đúng phạm vi mã mới.
- [ ] Thay đổi analyzer/profile/baseline được ghi nhận khi diễn giải xu hướng.
- [ ] Analysis failure hoặc report missing không bị coi là zero findings.
- [ ] Mục tiêu cải tiến có baseline, thời hạn, owner và hành động.
- [ ] Metric được dùng để cải tiến nhóm và quy trình, không xếp hạng cá nhân.

Theo dõi vấn đề mới, vấn đề tồn đọng và lỗi tái xuất hiện giúp nhóm hiểu cả tác động của thay đổi hiện tại lẫn độ bền của những lần sửa trước. Khi finding có identity ổn định, baseline rõ ràng, trạng thái chuyển theo bằng chứng và dashboard tách riêng các nhóm vấn đề, nhóm có thể ưu tiên backlog, bảo vệ mã mới bằng quality gate và tìm nguyên nhân khiến lỗi quay lại. Kết hợp số lượng với tuổi, severity, coverage, duplication, complexity và fix lead time sẽ tạo cơ sở tốt hơn để cải tiến chất lượng mã liên tục.
