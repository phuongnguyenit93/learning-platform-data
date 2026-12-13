# Đánh giá mã mới và theo dõi sức khỏe toàn bộ hệ thống

## 1. Hai góc nhìn cần có trong continuous inspection

Đánh giá chất lượng mã liên tục cần phục vụ hai mục tiêu song song:

- **Đánh giá mã mới:** xác định thay đổi trong commit hoặc pull request (PR) có đáp ứng tiêu chuẩn chất lượng trước khi được tích hợp hay không.
- **Theo dõi sức khỏe toàn bộ hệ thống:** hiểu chất lượng hiện tại của repository và các module đang vận hành, nhận diện nợ kỹ thuật tích lũy và theo dõi việc giảm rủi ro theo thời gian.

Hai mục tiêu có liên hệ nhưng trả lời những câu hỏi khác nhau. PR thường có phạm vi nhỏ, có tác giả và thời điểm rõ ràng; kết quả cần đủ nhanh để hỗ trợ quyết định review và merge. Báo cáo toàn hệ thống có phạm vi rộng hơn, cần cho thấy xu hướng giữa các module, các nhóm và nhiều lần phát hành.

Nếu chỉ đánh giá mã mới, nhóm có thể ngăn nợ chất lượng tăng nhưng bỏ quên các vấn đề cũ trong module quan trọng. Nếu chỉ nhìn chỉ số tổng thể, những cải thiện hoặc suy giảm do một PR cụ thể có thể bị chìm trong khối lượng mã lịch sử. Một quy trình tốt kết hợp kiểm soát theo từng thay đổi với việc theo dõi dài hạn toàn bộ tài sản phần mềm.

## 2. Đánh giá mã mới trong commit và pull request

### 2.1. Mục tiêu của đánh giá mã mới

Đánh giá mã mới giúp trả lời:

- Thay đổi có tạo thêm bug, vulnerability hoặc code smell đáng kể không?
- Logic mới có được kiểm thử ở mức phù hợp không?
- Thay đổi có làm tăng duplication hoặc complexity ngoài mức chấp nhận không?
- Các cảnh báo mới đã được phân loại và có người xử lý chưa?
- Kết quả phân tích có thuộc đúng commit và đúng phạm vi PR không?

Mục tiêu không phải làm cho mọi con số trong PR đều đẹp. Mục tiêu là phát hiện sớm những vấn đề do thay đổi hiện tại đưa vào, cung cấp bằng chứng để reviewer quyết định và ngăn chất lượng suy giảm qua từng lần merge.

### 2.2. Đánh giá theo đúng phạm vi thay đổi

Một PR có thể sửa một vài dòng trong module cũ, thêm file mới hoặc thay đổi cấu hình build. Cần xác định đúng phần được xem là mã mới theo baseline và cách nền tảng tính diff.

Trước khi đọc kết quả, kiểm tra:

- Project, branch, pull request và commit SHA có đúng không?
- Nhánh đích hoặc reference branch có được xác định chính xác không?
- CI có đủ lịch sử Git để tính merge base không?
- File cần kiểm tra có bị loại trừ ngoài chủ đích không?
- Test report và coverage có được tạo từ đúng commit không?
- Kết quả phân tích có phải của lần chạy hiện tại không?

Nếu baseline sai, số liệu new-code có thể không phản ánh PR. Không nên yêu cầu tác giả sửa mã dựa trên kết quả mà phạm vi phân tích chưa đáng tin cậy.

### 2.3. Các bằng chứng cần xem trong PR

| Nhóm bằng chứng | Câu hỏi khi review |
|---|---|
| Bug và reliability findings | Có mẫu mã có thể gây hành vi sai hoặc lỗi khi chạy không? |
| Security findings | Có luồng dữ liệu, quyền hoặc thao tác nhạy cảm cần xác minh không? |
| Coverage và test report | Phần logic mới có được thực thi và kiểm tra bằng assertion phù hợp không? |
| Duplication | PR có thêm đoạn mã lặp mà có thể tránh được không? |
| Complexity | Có nhánh hoặc trách nhiệm mới khiến logic khó hiểu, khó kiểm thử không? |
| Build và dependency | Thay đổi có làm phát sinh dependency, cấu hình hoặc tương thích rủi ro không? |
| Review context | Cảnh báo có liên quan đến thay đổi và yêu cầu nghiệp vụ không? |

Mỗi nguồn bằng chứng có giới hạn. Coverage cao không chứng minh assertion tốt; duplication thấp không chứng minh abstraction hợp lý; không có finding không chứng minh không có lỗi. Cần kết hợp các tín hiệu với review và test theo mức ảnh hưởng của thay đổi.

## 3. Theo dõi sức khỏe toàn bộ hệ thống

### 3.1. Sức khỏe hệ thống là bức tranh tổng hợp

Sức khỏe toàn hệ thống phản ánh trạng thái của mã nguồn và các thành phần liên quan trong phạm vi repository hoặc danh mục dự án được theo dõi. Nó có thể bao gồm:

- Độ tin cậy: bug, lỗi tiềm ẩn và vấn đề có thể gây gián đoạn.
- Bảo mật: vulnerability, security hotspot, dependency rủi ro và secret exposure.
- Khả năng bảo trì: code smell, complexity, duplication và technical debt.
- Khả năng kiểm thử: coverage, độ ổn định của test và các vùng chưa được kiểm tra.
- Tính cập nhật: dependency, runtime, framework và công cụ đã hết hỗ trợ.
- Khả năng sở hữu: module có người chịu trách nhiệm, tài liệu và quy trình xử lý rõ ràng hay không.

Không có một chỉ số đơn lẻ nào đại diện đầy đủ cho sức khỏe hệ thống. Nhóm cần kết hợp measures kỹ thuật với bối cảnh kiến trúc, mức quan trọng nghiệp vụ, tần suất thay đổi và dữ liệu vận hành.

### 3.2. Nhìn theo project, module và thành phần

Tổng số issue toàn repository có thể che giấu nơi tập trung rủi ro. Nên phân tích theo nhiều chiều:

- Project hoặc repository.
- Module, package hoặc service.
- Ngôn ngữ và loại thành phần.
- Nhóm sở hữu hoặc team phụ trách.
- Môi trường hoặc mức độ quan trọng của dịch vụ.
- Branch chính, phiên bản phát hành hoặc artifact.

Ví dụ, một repository có 10.000 issue nhưng phần lớn nằm trong module ít sử dụng đã được cô lập có thể có bức tranh rủi ro khác với repository chỉ có 100 issue tập trung trong thành phần xác thực và thanh toán. Số lượng cần được đọc cùng mức độ ảnh hưởng.

### 3.3. Phân biệt trạng thái hiện tại và xu hướng

Một dashboard nên cho thấy cả:

- **Snapshot:** trạng thái tại thời điểm hiện tại, ví dụ số vulnerability đang mở hoặc coverage tổng thể.
- **Trend:** thay đổi qua nhiều lần phân tích, ví dụ số issue giảm trong quý hoặc coverage tăng qua các phiên bản.
- **Flow:** vấn đề mới xuất hiện, được xác nhận, khắc phục và đóng trong một khoảng thời gian.
- **Aging:** thời gian finding đã tồn tại và số finding quá hạn xử lý.

Snapshot giúp biết hệ thống đang ở đâu. Trend cho biết hướng cải thiện hoặc suy giảm. Flow cho thấy nhóm có đang xử lý nhanh hơn tốc độ phát sinh vấn đề không. Aging giúp nhận diện nợ cũ bị bỏ quên.

## 4. Chọn nhóm chỉ số để theo dõi

Nên chọn một bộ chỉ số cân bằng, gắn với mục tiêu và có định nghĩa rõ. Không nên thu thập mọi measure chỉ vì công cụ có thể cung cấp.

### 4.1. Bug và reliability

Có thể theo dõi:

- Số bug đang mở theo severity.
- Số bug mới phát sinh theo tuần hoặc sprint.
- Thời gian trung bình từ phát hiện đến xác nhận và khắc phục.
- Số bug quá hạn theo chính sách.
- Tỷ lệ bug tái xuất hiện sau khi đã sửa.

Số bug giảm có thể là dấu hiệu tốt, nhưng cũng có thể do profile thay đổi, scanner không còn quét một số file hoặc finding được đóng mà chưa xác minh. Cần theo dõi lý do đóng và tính nhất quán của phạm vi phân tích.

### 4.2. Security và dependency

Các chỉ số hữu ích gồm:

- Vulnerability đang mở theo mức rủi ro.
- Dependency có phiên bản đã hết hỗ trợ hoặc có advisory mới.
- Thời gian từ khi advisory được công bố đến khi dependency được nâng cấp.
- Số secret đã xác nhận và thời gian thu hồi credential.
- Finding bảo mật mới so với finding lịch sử.
- Tỷ lệ artifact/repository được quét thành công.

SCA cần được chạy lại định kỳ vì một package đang dùng có thể được công bố lỗ hổng sau khi commit đã merge. Secret scanning cần phạm vi phù hợp với chính sách, có thể gồm diff, repository, lịch sử hoặc artifact. SAST cần ghi nhận profile, rule và phạm vi mã được phân tích.

### 4.3. Coverage và chất lượng kiểm thử

Nên xem xét:

- Overall line coverage hoặc branch coverage theo định nghĩa công cụ.
- New-code coverage trên PR.
- Số module có coverage thấp hoặc không có báo cáo test.
- Tỷ lệ test thất bại, test flaky và thời gian chạy test.
- Mức độ bao phủ của test đối với luồng nghiệp vụ quan trọng.

Coverage cần được diễn giải cùng assertion, test design và độ ổn định. Một module có coverage cao nhưng test thường xuyên flaky hoặc thiếu kiểm tra kết quả vẫn có thể có rủi ro.

### 4.4. Duplication và complexity

Có thể theo dõi:

- Overall duplication và duplication trên mã mới.
- Số module có duplication vượt ngưỡng.
- Số hàm/phương thức vượt ngưỡng complexity.
- Các vùng có complexity cao và tần suất thay đổi lớn.
- Xu hướng technical debt hoặc maintainability rating.

Những chỉ số này giúp tìm vùng cần review hoặc refactor. Chúng không nên trở thành mục tiêu tối ưu máy móc. Một đoạn mã lặp có thể có lý do; một phương thức nhiều nhánh có thể phản ánh quy tắc nghiệp vụ rõ ràng. Review cần xác định thay đổi có làm mã dễ hiểu và dễ bảo trì hơn không.

### 4.5. Technical debt và khả năng xử lý

Technical debt có thể được biểu diễn bằng thời gian ước tính sửa các vấn đề hoặc một mô hình rating của công cụ. Cần biết cách công cụ tính, loại issue được đưa vào và liệu mô hình có thay đổi giữa các phiên bản hay không.

Nên kết hợp debt với:

- Tuổi của finding.
- Module và owner.
- Tần suất thay đổi.
- Mức rủi ro nghiệp vụ.
- Chi phí khắc phục và khả năng chia nhỏ công việc.
- Tỷ lệ debt mới phát sinh so với debt được xử lý.

Debt tăng không nhất thiết đồng nghĩa nhóm làm việc kém; một lần bật rule mới có thể làm phát hiện thêm vấn đề vốn đã tồn tại. Ngược lại, debt giảm không chứng minh chất lượng cải thiện nếu phạm vi quét bị thu hẹp hoặc finding bị loại trừ.

## 5. Kết hợp chỉ số dẫn dắt và chỉ số kết quả

Để hiểu nhóm đang kiểm soát chất lượng tốt đến đâu, nên kết hợp hai nhóm tín hiệu:

- **Chỉ số dẫn dắt (leading indicators):** cho thấy hoạt động có khả năng ngăn vấn đề trước khi phát sinh, ví dụ tỷ lệ PR được phân tích, tỷ lệ test report hợp lệ, tỷ lệ dependency được quét, số ngoại lệ sắp hết hạn và tỷ lệ module có owner.
- **Chỉ số kết quả (lagging indicators):** cho thấy vấn đề đã xảy ra hoặc đã được xử lý, ví dụ số incident liên quan đến lỗi mã, vulnerability còn mở, thời gian khắc phục và số bug được xác nhận.

| Chỉ số dẫn dắt | Chỉ số kết quả liên quan |
|---|---|
| Tỷ lệ PR được quét thành công | Số lỗi lọt vào nhánh chính hoặc môi trường chạy |
| Tỷ lệ test report hợp lệ | Bug phát sinh sau merge và mức độ hồi quy |
| Dependency được quét định kỳ | Thời gian xử lý advisory mới |
| Finding mới có owner | Finding quá hạn hoặc tồn đọng kéo dài |
| Ngoại lệ được rà soát đúng hạn | Rủi ro cũ tiếp tục tồn tại ngoài kiểm soát |
| Module quan trọng có baseline và gate | Xu hướng chất lượng của module đó |

Chỉ số dẫn dắt giúp nhóm điều chỉnh quy trình trước khi sự cố xảy ra. Chỉ số kết quả cho thấy các biện pháp có thực sự tạo ra thay đổi hay không.

## 6. Xây dựng dashboard sức khỏe hệ thống

Một dashboard hữu ích cần trả lời được câu hỏi của từng đối tượng sử dụng, không chỉ hiển thị nhiều biểu đồ.

### 6.1. Dashboard cho nhóm phát triển

Tập trung vào thông tin có thể hành động trong công việc hằng ngày:

- PR nào đang fail quality gate và điều kiện nào không đạt?
- Finding mới nào cần xác minh?
- Test report có hợp lệ và thuộc đúng commit không?
- Module nào có nhiều cảnh báo mới?
- Finding nào đang chờ owner hoặc sắp quá hạn?

### 6.2. Dashboard cho technical lead hoặc engineering manager

Tập trung vào xu hướng và phân bổ nguồn lực:

- Module nào có rủi ro cao và thường xuyên thay đổi?
- Nợ kỹ thuật đang tăng hay giảm?
- Thời gian xử lý finding có cải thiện không?
- Có nhóm nào có nhiều finding quá hạn?
- Ngoại lệ nào cần gia hạn hoặc loại bỏ?
- Thay đổi profile/gate gần đây ảnh hưởng kết quả thế nào?

### 6.3. Dashboard cho release hoặc quản trị rủi ro

Tập trung vào điều kiện phát hành:

- Artifact nào đã được quét?
- Có vulnerability nghiêm trọng đã xác nhận chưa?
- Dependency có advisory mới hoặc hết hỗ trợ không?
- Các điều kiện quality gate nào chưa đạt?
- Có ngoại lệ rủi ro nào đang có hiệu lực?
- Bằng chứng phân tích có gắn đúng commit và artifact phát hành không?

### 6.4. Ví dụ cấu trúc dashboard

| Khu vực | Nội dung hiển thị | Quyết định hỗ trợ |
|---|---|---|
| PR quality | Gate pass/fail, findings mới, coverage mới | Review, sửa và merge |
| Security posture | Vulnerability, secret, dependency advisory | Ưu tiên khắc phục và quyết định phát hành |
| Maintainability | Duplication, complexity, code smell, debt | Chọn vùng refactor |
| Test health | Coverage, flaky tests, test failures | Cải thiện test và độ tin cậy CI |
| Portfolio trend | Xu hướng theo module/team/thời gian | Phân bổ nguồn lực và đặt mục tiêu |
| Exceptions | Ngoại lệ, owner, hạn rà soát | Gia hạn, đóng hoặc yêu cầu khắc phục |

Dashboard cần có định nghĩa measure, phạm vi, nguồn dữ liệu, thời điểm cập nhật và liên kết đến finding chi tiết. Nếu không có các thông tin này, người xem có thể so sánh những số liệu không cùng cách đo.

## 7. Đọc xu hướng một cách có trách nhiệm

### 7.1. So sánh trên cùng điều kiện đo

Khi so sánh hai khoảng thời gian, cần xác minh:

- Cùng phạm vi repository/module và file exclusions.
- Cùng định nghĩa new code và baseline.
- Phiên bản scanner và quality profile có tương đương không?
- Rule có được bật/tắt hoặc thay severity không?
- Cách tính measure có thay đổi không?
- Test report có đầy đủ và thuộc đúng commit không?
- Có module mới được thêm hoặc module cũ bị loại khỏi báo cáo không?

Nếu điều kiện đo thay đổi, cần đánh dấu mốc thay đổi trên dashboard. Không nên kết luận số issue giảm là do code tốt hơn nếu scanner vừa ngừng phân tích một thư mục.

### 7.2. Tách thay đổi chất lượng khỏi thay đổi phạm vi

Ví dụ, overall coverage tăng từ 58% lên 72%. Có ít nhất ba khả năng:

1. Nhóm bổ sung test cho mã hiện có.
2. Một module có coverage thấp bị loại khỏi phạm vi.
3. Cách tính hoặc dữ liệu coverage thay đổi.

Chỉ trường hợp đầu phản ánh trực tiếp việc tăng test cho mã trong phạm vi ổn định. Cần kiểm tra metadata của lần phân tích và test report trước khi diễn giải.

Tương tự, số vulnerability có thể tăng vì có advisory mới, do bật thêm rule hoặc do thêm một dependency. Không phải mọi mức tăng đều bắt nguồn từ việc nhóm viết mã kém hơn.

### 7.3. Dùng xu hướng thay vì một lần đo

Một lần phân tích có thể chịu ảnh hưởng của dữ liệu thiếu, pipeline lỗi hoặc thay đổi tạm thời. Để đánh giá sức khỏe, nên xem xu hướng qua nhiều lần chạy hoặc nhiều sprint, đồng thời điều tra những biến động bất thường.

Không nên làm mượt dữ liệu đến mức che giấu một finding nghiêm trọng mới. Với vấn đề bảo mật hoặc lỗi có tác động lớn, cần hiển thị cảnh báo ngay cả khi xu hướng tổng thể đang cải thiện.

## 8. Ưu tiên module cần cải thiện

Không phải module nào cũng cần cùng một mức đầu tư. Có thể ưu tiên bằng cách kết hợp:

- **Mức độ quan trọng nghiệp vụ:** module ảnh hưởng đến chức năng cốt lõi, dữ liệu nhạy cảm hoặc hoạt động tạo doanh thu.
- **Mức rủi ro kỹ thuật:** vulnerability, bug, complexity, coverage thấp hoặc dependency hết hỗ trợ.
- **Tần suất thay đổi:** module được sửa thường xuyên có nhiều cơ hội tạo thêm lỗi và chi phí bảo trì.
- **Mức độ phơi nhiễm:** thành phần tiếp xúc với người dùng hoặc hệ thống bên ngoài.
- **Khả năng sở hữu:** có team hiểu và có thể sửa thành phần hay không.
- **Chi phí khắc phục:** có thể sửa từng phần, cần refactor lớn hay cần thay thế kiến trúc.

Ví dụ, module xác thực có coverage thấp và nhiều thay đổi có thể cần ưu tiên hơn một thư viện nội bộ ít được sử dụng có duplication cao. Một dependency có vulnerability nghiêm trọng trong dịch vụ công khai có thể cần xử lý ngay dù module đó ít thay đổi.

Có thể dùng ma trận định hướng:

| Mức quan trọng nghiệp vụ | Rủi ro kỹ thuật | Hướng hành động |
|---|---|---|
| Cao | Cao | Ưu tiên khắc phục, tăng test và theo dõi sát |
| Cao | Thấp | Duy trì kiểm soát, tránh suy giảm và rà soát định kỳ |
| Thấp | Cao | Đánh giá cô lập, giảm phạm vi hoặc lập kế hoạch thay thế |
| Thấp | Thấp | Theo dõi và xử lý theo năng lực còn lại |

Ma trận là công cụ sắp xếp thảo luận, không phải phép tính rủi ro tuyệt đối. Những finding bảo mật đã xác nhận hoặc secret có khả năng bị lộ vẫn cần xử lý theo quy trình sự cố tương ứng.

## 9. Quản lý nợ kỹ thuật toàn hệ thống

### 9.1. Chuyển finding thành công việc có thể theo dõi

Một finding chỉ có giá trị quản lý khi được phân loại và gắn trách nhiệm. Với mỗi vấn đề cần xử lý, nên ghi:

- Finding ID và nguồn scanner.
- Project, module, file hoặc dependency liên quan.
- Mức độ rủi ro và bằng chứng.
- Owner hoặc team chịu trách nhiệm.
- Trạng thái: mới, cần điều tra, đã xác nhận, đang sửa, chấp nhận rủi ro hoặc đã xác minh đóng.
- Hạn xử lý hoặc thời điểm xem xét lại.
- Liên kết PR, test và kết quả quét lại.

Không nên chỉ dùng tổng số issue làm backlog. Một finding trùng lặp hoặc false positive không có cùng ý nghĩa với một vulnerability đã xác nhận.

### 9.2. Chọn chiến lược xử lý nợ

Có thể chia công việc thành:

- **Fix when touched:** xử lý vấn đề liên quan khi module được thay đổi.
- **Dedicated remediation:** dành một phần capacity cho các vấn đề cũ có rủi ro cao.
- **Refactoring initiative:** gom các vùng có complexity hoặc duplication lớn thành mục tiêu cải thiện riêng.
- **Upgrade/replace:** nâng cấp hoặc thay thế dependency, framework hay module đã hết hỗ trợ.
- **Retire:** ngừng sử dụng và loại bỏ thành phần không còn cần thiết sau khi xác minh phụ thuộc.

Mỗi chiến lược cần có tiêu chí chọn, owner và kết quả mong đợi. Không nên để finding tồn tại vô thời hạn chỉ vì nó thuộc mã cũ.

### 9.3. Đo tiến độ nợ kỹ thuật

Có thể theo dõi:

- Tổng debt ước tính và debt mới phát sinh.
- Debt đã xử lý trong kỳ.
- Số finding quá hạn theo mức rủi ro.
- Tuổi trung vị của finding đang mở.
- Số module chưa có owner.
- Tỷ lệ finding được xác minh sau khi sửa.
- Tỷ lệ ngoại lệ còn hiệu lực và ngoại lệ đã hết hạn.

Khi công cụ thay đổi mô hình tính debt, cần đánh dấu phiên bản để tránh so sánh trực tiếp các giá trị không tương đương.

## 10. Kết hợp PR gate với mục tiêu toàn hệ thống

Một chính sách cân bằng thường gồm hai lớp:

**Ở PR:**

- Đánh giá finding mới và phần mã thay đổi.
- Đặt điều kiện coverage, duplication hoặc issue trên mã mới.
- Chặn các vấn đề mới thuộc nhóm rủi ro đã xác định.
- Yêu cầu ngoại lệ có lý do, owner và thời hạn.

**Ở cấp hệ thống:**

- Chạy full scan định kỳ trên toàn repository, dependency và artifact.
- Theo dõi overall measures theo module và team.
- Duy trì backlog cho finding cũ.
- Đặt mục tiêu giảm nợ kỹ thuật và xử lý rủi ro theo thời hạn.
- Rà soát profile, gate, baseline và exclusions.

Ví dụ, PR có thể đạt new-code gate với coverage 85% và không có vulnerability mới, trong khi overall coverage của repository chỉ đạt 55%. Hai kết quả không mâu thuẫn: PR đáp ứng tiêu chuẩn phần thay đổi nhưng hệ thống vẫn còn nợ kiểm thử. Dashboard cần thể hiện cả hai để nhóm không hiểu nhầm gate pass là toàn bộ repository đã khỏe mạnh.

## 11. Ví dụ thực tế: phát hiện module cần ưu tiên

Giả sử một tổ chức có ba module:

| Module | Tình trạng | Bối cảnh |
|---|---|---|
| Identity | Coverage thấp, có finding bảo mật, thay đổi thường xuyên | Xử lý đăng nhập và quyền truy cập |
| Reporting | Duplication cao, complexity cao, ít thay đổi | Tạo báo cáo nội bộ |
| Catalog | Coverage khá, ít finding, thay đổi thường xuyên | Phục vụ tra cứu sản phẩm |

Cách đánh giá:

1. **Identity:** ưu tiên xác minh và xử lý finding bảo mật, bổ sung test cho luồng xác thực và phân quyền. Tăng giám sát vì module quan trọng và thường xuyên thay đổi.
2. **Reporting:** lập kế hoạch refactor theo phần có thay đổi hoặc chi phí bảo trì cao. Xác định module còn được sử dụng và người sở hữu.
3. **Catalog:** duy trì new-code gate và theo dõi regression. Không cần refactor lớn nếu bằng chứng chưa cho thấy lợi ích.

Ở cấp PR, cả ba module vẫn tuân theo tiêu chuẩn kiểm tra mã mới. Ở cấp toàn hệ thống, nguồn lực được phân bổ theo rủi ro và bối cảnh thay vì chỉ theo số finding.

## 12. Quy trình vận hành theo chu kỳ

Một chu kỳ continuous inspection có thể gồm:

~~~mermaid
flowchart TD
    A[Commit và pull request] --> B[Build, test và scan]
    B --> C[Đánh giá finding và measures của mã mới]
    C --> D{New-code gate đạt?}
    D -->|Không| E[Sửa hoặc xử lý ngoại lệ có kiểm soát]
    E --> B
    D -->|Có| F[Review và merge theo quy trình]
    F --> G[Full scan và cập nhật dashboard]
    G --> H[Phân tích xu hướng theo module]
    H --> I[Ưu tiên nợ kỹ thuật và rủi ro]
    I --> J[Đưa công việc cải thiện vào backlog]
    J --> A
~~~

Có thể tổ chức nhịp vận hành như sau:

- **Mỗi commit/PR:** kiểm tra mã mới, test report, finding mới và gate.
- **Mỗi ngày hoặc mỗi lần build chính:** cập nhật kết quả branch chính và artifact nếu cần.
- **Mỗi tuần/sprint:** review finding mới, finding quá hạn, module rủi ro và tiến độ remediation.
- **Mỗi tháng/quý:** xem xu hướng tổng thể, rà soát baseline, profile, gate và mục tiêu chất lượng.

Tần suất thực tế phụ thuộc tốc độ thay đổi, khả năng công cụ và mức rủi ro. Quét dependency và advisory có thể cần lịch riêng vì thông tin lỗ hổng có thể thay đổi mà source không đổi.

## 13. Các sai lầm khi đánh giá chất lượng

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Chỉ xem new-code gate | Bỏ quên vấn đề cũ trong module quan trọng | Theo dõi overall health và backlog |
| Chỉ xem overall score | Không thấy tác động của PR cụ thể | Hiển thị finding và measures của mã mới |
| Dùng tổng số issue làm thước đo duy nhất | Không phân biệt mức rủi ro và false positive | Phân loại theo loại, severity, confidence và context |
| So sánh số liệu khi profile thay đổi | Nhầm thay đổi cấu hình với cải thiện mã | Ghi phiên bản scanner/profile và đánh dấu mốc |
| Chỉ theo dõi coverage | Có thể bỏ qua chất lượng assertion và các loại rủi ro khác | Kết hợp test review, security và maintainability |
| Đóng finding ngay sau khi sửa | Không có bằng chứng thay đổi đã giải quyết vấn đề | Quét lại và kiểm thử xác minh |
| Không có owner cho module | Nợ kỹ thuật không được xử lý | Gán owner hoặc đầu mối tạm thời |
| Chạy full scan nhưng không hành động | Dashboard chỉ là nơi lưu số liệu | Chuyển xu hướng thành backlog và quyết định cụ thể |

## 14. Checklist đánh giá mã mới và sức khỏe toàn hệ thống

### Đánh giá mã mới

- [ ] Đã xác nhận đúng commit, branch, PR và baseline.
- [ ] Scanner đã phân tích đủ phạm vi source cần thiết.
- [ ] Test report và coverage thuộc đúng lần chạy.
- [ ] Finding mới đã được phân loại và gán owner khi cần.
- [ ] Coverage, duplication và complexity được diễn giải trong ngữ cảnh.
- [ ] Gate được đánh giá trên đúng analysis.
- [ ] Ngoại lệ có lý do, người phê duyệt và thời hạn.

### Theo dõi toàn hệ thống

- [ ] Có snapshot và trend theo project/module.
- [ ] Có dữ liệu bug, security, dependency, coverage, duplication và complexity phù hợp.
- [ ] Phạm vi và định nghĩa measure được ghi rõ.
- [ ] Các thay đổi profile, gate, scanner và exclusions được đánh dấu.
- [ ] Module quan trọng có owner và mức rủi ro được xác định.
- [ ] Finding cũ có backlog, ưu tiên và thời hạn.
- [ ] Ngoại lệ hết hạn được rà soát.
- [ ] Kết quả quét định kỳ bao phủ dependency và artifact cần thiết.

### Cải tiến liên tục

- [ ] Có mục tiêu chất lượng gắn với bằng chứng.
- [ ] Theo dõi cả leading indicators và lagging indicators.
- [ ] Xem xét nguyên nhân gốc của finding tái xuất hiện.
- [ ] Đánh giá hiệu quả sau khi sửa hoặc refactor.
- [ ] Điều chỉnh rule/profile/gate khi dữ liệu cho thấy cần thiết.
- [ ] Không dùng một điểm tổng hợp để thay thế review kỹ thuật.

## 15. Kết luận

Đánh giá mã mới và theo dõi sức khỏe toàn bộ hệ thống là hai hoạt động bổ sung nhau trong continuous inspection. Đánh giá mã mới giúp kiểm soát từng thay đổi trước khi merge; theo dõi toàn hệ thống giúp nhận diện nợ kỹ thuật, rủi ro tập trung và xu hướng dài hạn.

Nhóm cần kết hợp finding, coverage, duplication, complexity, dependency và dữ liệu vận hành; phân tích theo module và mức độ quan trọng; đồng thời giữ ổn định định nghĩa measure để so sánh có ý nghĩa. Khi mỗi phát hiện có bằng chứng, owner và kế hoạch xử lý, dashboard trở thành công cụ ra quyết định và continuous inspection thực sự hỗ trợ cải thiện chất lượng phần mềm qua từng commit, PR và chu kỳ phát hành.
