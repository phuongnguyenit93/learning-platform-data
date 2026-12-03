# Control health

Control health (sức khỏe kiểm soát) là đánh giá có cấu trúc về việc các kiểm soát được thiết kế, triển khai và vận hành như thế nào để xử lý rủi ro đã xác định. Báo cáo control health giúp lãnh đạo và chủ sở hữu rủi ro hiểu kiểm soát nào đang hoạt động hiệu quả, kiểm soát nào suy giảm, bằng chứng nào còn thiếu, rủi ro nào đang vượt ngưỡng và hành động nào cần ưu tiên.

Trong quản trị rủi ro an toàn thông tin, kiểm soát có thể là chính sách, quy trình, phê duyệt, cấu hình kỹ thuật, giám sát tự động, kiểm tra định kỳ hoặc biện pháp ứng phó. Ví dụ gồm MFA cho tài khoản đặc quyền, rà soát quyền truy cập, quản lý bản vá, sao lưu, giám sát log, phê duyệt thay đổi và đánh giá nhà cung cấp.

Control health không chỉ trả lời kiểm soát có tồn tại hay không. Cần xem kiểm soát có phù hợp với rủi ro, có được triển khai trên đúng phạm vi, có vận hành đúng tần suất, có tạo ra kết quả mong muốn và có bằng chứng đáng tin cậy hay không. Một chính sách được phê duyệt nhưng không được thực thi, một công cụ được cài đặt nhưng không bao phủ tài sản, hoặc một quy trình được đánh dấu hoàn tất nhưng thiếu bằng chứng đều có thể tạo ra trạng thái sức khỏe yếu.

## Mục đích của báo cáo control health

Báo cáo control health chuyển dữ liệu kiểm soát thành thông tin phục vụ quyết định. Báo cáo cần giúp tổ chức:

- hiểu mức độ bao phủ kiểm soát đối với rủi ro trọng yếu;
- nhận diện kiểm soát không được thiết kế phù hợp hoặc không vận hành đúng;
- phát hiện suy giảm trước khi sự cố xảy ra;
- phân biệt thiếu bằng chứng với kiểm soát thực sự thất bại;
- theo dõi phát hiện, ngoại lệ, hành động khắc phục và thời hạn;
- ưu tiên nguồn lực theo mức rủi ro và tác động;
- đánh giá xu hướng qua nhiều kỳ;
- xác định vấn đề cần chuyển cấp hoặc chấp nhận rủi ro;
- cung cấp bằng chứng cho governance, assurance, kiểm toán và tuân thủ.

Một báo cáo tốt không chỉ liệt kê số lượng kiểm soát đạt hoặc không đạt. Nó giải thích kết quả có ý nghĩa gì đối với rủi ro, dịch vụ, dữ liệu và mục tiêu của tổ chức. Lãnh đạo cần biết vấn đề nào có thể ảnh hưởng lớn, ai chịu trách nhiệm, hành động nào đang chậm và quyết định nào cần được đưa ra.

## Control health khác gì với control testing và risk reporting?

Các hoạt động có liên quan nhưng khác nhau:

| Hoạt động | Câu hỏi chính | Kết quả |
|---|---|---|
| Control health reporting | Kiểm soát đang ở trạng thái nào và xu hướng ra sao? | Bức tranh tổng thể về thiết kế, vận hành, bằng chứng, ngoại lệ và hành động |
| Control testing | Kiểm soát có được thiết kế và vận hành đúng trong phạm vi mẫu hoặc kỳ kiểm tra không? | Kết quả kiểm tra, phát hiện và bằng chứng |
| Risk reporting | Rủi ro hiện tại và rủi ro còn lại ảnh hưởng mục tiêu như thế nào? | Mức rủi ro, xu hướng, khẩu vị, chủ sở hữu và quyết định xử lý |
| Compliance reporting | Nghĩa vụ và yêu cầu áp dụng đang được đáp ứng đến đâu? | Trạng thái nghĩa vụ, khoảng trống và hành động tuân thủ |
| Audit reporting | Bằng chứng độc lập cho thấy governance và kiểm soát có hiệu lực đến mức nào? | Kết luận, phát hiện, nguyên nhân và khuyến nghị |

Control testing là một nguồn dữ liệu quan trọng cho control health, nhưng không phải nguồn duy nhất. Có thể sử dụng dữ liệu vận hành, cấu hình, ticket, log, sự cố, rà soát quyền, báo cáo nhà cung cấp và kết quả kiểm toán. Ngược lại, một chỉ số dashboard xanh không thay thế được kiểm tra khi cần bằng chứng trực tiếp.

## Đối tượng và phạm vi báo cáo

Trước khi đo sức khỏe kiểm soát, tổ chức cần xác định báo cáo đang bao phủ những gì. Phạm vi có thể theo:

- đơn vị, phòng ban hoặc địa điểm;
- data domain, quy trình nghiệp vụ hoặc dịch vụ;
- hệ thống, ứng dụng, cloud account, subscription hoặc môi trường;
- nhóm rủi ro như IAM, dữ liệu, vận hành, nhà cung cấp hoặc phát triển phần mềm;
- bộ kiểm soát theo chính sách, tiêu chuẩn hoặc nghĩa vụ;
- chương trình, dự án hoặc kỳ đánh giá.

Mỗi báo cáo cần nêu rõ kỳ dữ liệu, ngày chốt, phạm vi bao phủ, nguồn, các giới hạn và trường hợp bị loại trừ. Nếu một dashboard chỉ lấy dữ liệu từ các hệ thống đã tích hợp, không nên mô tả nó là toàn bộ tổ chức khi còn tài sản hoặc đơn vị nằm ngoài nguồn dữ liệu.

### Inventory và quan hệ giữa rủi ro với kiểm soát

Danh mục kiểm soát là nguồn quản lý tập trung. Một bản ghi kiểm soát nên liên kết đến:

- mã và tên kiểm soát;
- mục tiêu kiểm soát (control objective);
- rủi ro hoặc kịch bản mà kiểm soát xử lý;
- chính sách, tiêu chuẩn hoặc nghĩa vụ liên quan;
- tài sản, dịch vụ, quy trình và phạm vi áp dụng;
- chủ sở hữu kiểm soát và người vận hành;
- loại kiểm soát và cách thức thực hiện;
- tần suất và tiêu chí vận hành;
- bằng chứng cần tạo và nơi lưu;
- phương pháp kiểm tra và kết quả gần nhất;
- phát hiện, ngoại lệ và hành động khắc phục;
- trạng thái, ngày rà soát và lịch sử thay đổi.

Một rủi ro có thể cần nhiều kiểm soát; một kiểm soát có thể hỗ trợ nhiều rủi ro. Tổ chức cần duy trì quan hệ này để hiểu tác động khi một kiểm soát thất bại hoặc một kiểm soát được thay đổi.

## Thiết kế kiểm soát và hiệu lực vận hành

Control health cần đánh giá ít nhất hai khía cạnh: hiệu lực thiết kế (design effectiveness) và hiệu lực vận hành (operating effectiveness).

### Hiệu lực thiết kế

Kiểm soát có thiết kế hiệu quả khi nó phù hợp để xử lý rủi ro hoặc đạt mục tiêu kiểm soát trong điều kiện đã xác định. Cần xem xét:

- rủi ro và nguyên nhân mà kiểm soát hướng đến;
- mục tiêu và kết quả cần đạt;
- phạm vi tài sản, người dùng, giao dịch hoặc quy trình;
- cách thức và tần suất thực hiện;
- vai trò, thẩm quyền và phân tách nhiệm vụ;
- điều kiện ngoại lệ và cách xử lý thất bại;
- khả năng phát hiện hoặc ngăn chặn sai lệch;
- khả năng tạo bằng chứng;
- mức phù hợp với chính sách và nghĩa vụ áp dụng.

Ví dụ, quy trình rà soát quyền truy cập mỗi quý có thể được thiết kế chưa đầy đủ nếu không xác định tài khoản dịch vụ, tài khoản đặc quyền, người phê duyệt hoặc cách xử lý quyền không còn cần thiết. Dù nhóm thực hiện rà soát đúng lịch, kiểm soát vẫn có thể không bao phủ rủi ro quan trọng.

### Hiệu lực vận hành

Kiểm soát có hiệu lực vận hành khi được thực hiện đúng thiết kế, đúng phạm vi, đúng tần suất và có kết quả phù hợp trong kỳ đánh giá. Cần kiểm tra:

- kiểm soát có thực sự được thực hiện không;
- có bao phủ toàn bộ phạm vi cần thiết không;
- người thực hiện có đúng vai trò và thẩm quyền không;
- thời điểm và tần suất có đáp ứng yêu cầu không;
- kết quả có được xem xét và xử lý không;
- bằng chứng có đầy đủ, chính xác và truy xuất được không;
- sai lệch có được ghi nhận, chuyển cấp và khắc phục không;
- kiểm soát có hoạt động khi có ngoại lệ hoặc sự cố không.

Một kiểm soát có thiết kế tốt vẫn có thể vận hành yếu do thiếu nhân sự, lỗi tự động hóa, dữ liệu đầu vào không đầy đủ, thay đổi cấu hình hoặc không xử lý cảnh báo. Vì vậy, hai khía cạnh cần được đánh giá riêng.

## Các chiều đánh giá control health

Tùy loại kiểm soát, tổ chức có thể đánh giá theo các chiều sau:

| Chiều đánh giá | Câu hỏi cần trả lời | Ví dụ bằng chứng |
|---|---|---|
| Design adequacy | Kiểm soát có xử lý đúng rủi ro và mục tiêu không? | Control narrative, policy, risk mapping, thiết kế và phê duyệt |
| Coverage | Kiểm soát có bao phủ đúng tài sản, người dùng và giao dịch không? | Inventory, cấu hình, danh sách tài sản và phạm vi áp dụng |
| Execution | Kiểm soát có được thực hiện đúng cách và đúng thời điểm không? | Log, workflow, ticket, kết quả job và biên bản |
| Timeliness | Kiểm soát có đáp ứng tần suất hoặc thời hạn không? | Timestamp, lịch chạy, SLA và báo cáo quá hạn |
| Evidence quality | Bằng chứng có đầy đủ, đáng tin cậy và truy xuất được không? | Hồ sơ gốc, log có kiểm soát, chữ ký và lịch sử thay đổi |
| Exception handling | Ngoại lệ có được đánh giá, phê duyệt và giới hạn không? | Exception register, risk acceptance và ngày hết hạn |
| Remediation | Phát hiện có được xử lý và xác minh không? | Action plan, ticket, kết quả retest và người đóng |
| Sustainability | Kiểm soát có duy trì được khi thay đổi hoặc tăng quy mô không? | Theo dõi xu hướng, năng lực, automation và kiểm thử định kỳ |

Không phải mọi chiều đều có trọng số như nhau cho mọi kiểm soát. Ví dụ, với kiểm soát sao lưu, khả năng phục hồi và kết quả restore test có thể quan trọng hơn việc chỉ có tài liệu chính sách. Với phê duyệt truy cập, phạm vi tài khoản, người phê duyệt và bằng chứng thu hồi quyền có thể là các chiều trọng yếu.

## Trạng thái sức khỏe kiểm soát

Tổ chức cần định nghĩa trạng thái rõ ràng và nhất quán. Một mô hình tham khảo:

| Trạng thái | Ý nghĩa | Hành động quản trị |
|---|---|---|
| Effective / Healthy | Thiết kế phù hợp, vận hành đạt yêu cầu và bằng chứng đầy đủ trong kỳ | Duy trì giám sát và kiểm tra theo lịch |
| Needs improvement | Có thiếu sót nhưng chưa cho thấy kiểm soát thất bại nghiêm trọng; cần cải thiện trong thời hạn | Giao hành động, theo dõi và xác minh |
| Partially effective | Chỉ bao phủ một phần phạm vi hoặc vận hành không nhất quán | Đánh giá tác động, kiểm soát bù trừ và kế hoạch khắc phục ưu tiên |
| Ineffective / Failed | Thiết kế không phù hợp hoặc kiểm soát không đạt mục tiêu trọng yếu | Chuyển cấp, đánh giá rủi ro và xử lý khẩn theo mức độ |
| Not assessed | Chưa có đánh giá đủ căn cứ trong kỳ | Xác định nguyên nhân, người đánh giá và hạn hoàn tất |
| Not applicable | Kiểm soát không áp dụng cho phạm vi được đánh giá, có căn cứ | Lưu lý do và người phê duyệt việc loại trừ |
| Evidence pending | Chưa nhận đủ bằng chứng để kết luận | Theo dõi yêu cầu bằng chứng; không tự coi là đạt |

Trạng thái cần phân biệt giữa chưa đánh giá, không áp dụng và thiếu bằng chứng. Nếu gộp các trường hợp này vào trạng thái xanh, dashboard có thể che giấu khoảng trống thực tế. Việc đánh giá not applicable phải có căn cứ theo phạm vi, không dùng để loại bỏ một kiểm soát khó đáp ứng.

### Không đồng nhất trạng thái với mức rủi ro

Một kiểm soát có thể ở trạng thái ineffective nhưng rủi ro còn lại vẫn được giảm nhờ kiểm soát khác. Ngược lại, một kiểm soát được đánh giá effective vẫn có thể bảo vệ một rủi ro vốn có rất cao, khiến rủi ro còn lại vượt khẩu vị. Báo cáo nên hiển thị riêng:

- trạng thái kiểm soát;
- mức độ nghiêm trọng của phát hiện;
- rủi ro còn lại;
- trạng thái ngoại lệ;
- mức độ khẩn cấp và thời hạn khắc phục.

Điểm sức khỏe không thay thế đánh giá rủi ro. Cần giải thích mối quan hệ giữa kiểm soát và kịch bản rủi ro mà nó xử lý.

## Xây dựng thang điểm và quy tắc xếp hạng

Một số tổ chức dùng trạng thái định tính; tổ chức khác dùng điểm số để theo dõi xu hướng và tổng hợp. Dù chọn cách nào, định nghĩa phải được công bố trước, có thể lặp lại và phù hợp với loại kiểm soát.

Ví dụ về thang điểm định tính:

| Mức | Mô tả | Hướng xử lý |
|---|---|---|
| 4 – Strong | Thiết kế phù hợp, phạm vi đầy đủ, vận hành nhất quán, bằng chứng đáng tin cậy | Duy trì và theo dõi định kỳ |
| 3 – Adequate | Đạt mục tiêu chính, còn thiếu sót nhỏ có kế hoạch xử lý | Theo dõi hành động cải thiện |
| 2 – Weak | Thiếu sót đáng kể về phạm vi, tần suất hoặc bằng chứng | Khắc phục ưu tiên và xem xét kiểm soát bù trừ |
| 1 – Ineffective | Không đạt mục tiêu trọng yếu hoặc thất bại có hệ thống | Chuyển cấp và đánh giá lại rủi ro |
| N/A | Không áp dụng có căn cứ | Lưu lý do và phê duyệt |
| N/E | Chưa đủ bằng chứng đánh giá | Thu thập bằng chứng, không tính là đạt |

Không nên tự động gán điểm trung bình cho N/A hoặc N/E. Các trường hợp này cần được trình bày riêng để tránh làm sai lệch mẫu số và tạo cảm giác hiệu quả giả. Nếu cần tính tỷ lệ, phải nêu rõ cách loại trừ và số lượng đối tượng chưa đánh giá.

### Trọng số và điểm tổng hợp

Nếu dùng điểm tổng hợp, tổ chức cần xác định trọng số dựa trên mức quan trọng của mục tiêu và rủi ro. Không nên cho rằng mọi kiểm soát có mức quan trọng như nhau. Một kiểm soát MFA cho tài khoản quản trị hoặc backup cho hệ thống trọng yếu có thể có ảnh hưởng lớn hơn một kiểm soát tài liệu ít tác động.

Một công thức tham khảo:

\[
\text{Control health score} =
\frac{\sum (w_i \times s_i)}{\sum w_i}
\]

Trong đó \(w_i\) là trọng số của chiều đánh giá hoặc kiểm soát, \(s_i\) là điểm được chuẩn hóa. Công thức chỉ có ý nghĩa khi tổ chức định nghĩa cách gán điểm, trọng số, phạm vi và cách xử lý N/A/N/E. Không nên dùng điểm trung bình để che một kiểm soát trọng yếu đang thất bại; cần đặt quy tắc chặn hoặc cảnh báo riêng cho các phát hiện nghiêm trọng.

## Chỉ số và bằng chứng cho control health

Chỉ số nên phản ánh mức bao phủ, hiệu lực, sự kịp thời, chất lượng bằng chứng và khả năng xử lý vấn đề. Ví dụ:

| Chỉ số | Cách hiểu | Nguồn dữ liệu |
|---|---|---|
| Control coverage | Tỷ lệ tài sản hoặc phạm vi cần kiểm soát đã được bao phủ | Asset inventory, control mapping, cấu hình |
| Test pass rate | Tỷ lệ mẫu kiểm tra đạt tiêu chí | Kết quả control testing |
| Evidence completeness | Tỷ lệ lần thực hiện có đủ bằng chứng | GRC workflow, evidence repository |
| Overdue control activities | Số hoạt động kiểm soát quá hạn | Lịch kiểm soát, ticket và workflow |
| Open control findings | Số phát hiện chưa đóng theo mức độ | Finding register |
| Repeat findings | Phát hiện lặp lại qua các kỳ | Lịch sử kiểm tra và audit |
| Exception aging | Thời gian ngoại lệ tồn tại và số ngoại lệ quá hạn | Exception register |
| Remediation on-time rate | Tỷ lệ hành động khắc phục hoàn tất đúng hạn và được xác minh | Action tracker, retest evidence |
| Automation success rate | Tỷ lệ lần chạy kiểm soát tự động thành công và hợp lệ | Pipeline, job logs, monitoring |
| Control owner attestation | Tỷ lệ xác nhận của chủ sở hữu đúng kỳ và có căn cứ | Attestation workflow |

Chỉ số cần có định nghĩa, công thức, mẫu số, phạm vi, kỳ đo, chủ sở hữu dữ liệu và nguồn bằng chứng. Ví dụ, test pass rate chỉ có ý nghĩa khi biết tổng số mẫu, phương pháp chọn mẫu, tiêu chí đạt và mức độ đại diện. Tỷ lệ 100% trên một mẫu nhỏ hoặc chỉ gồm các tài sản dễ kiểm tra không chứng minh toàn bộ phạm vi được kiểm soát.

## Chất lượng và độ tin cậy của bằng chứng

Bằng chứng là cơ sở để kết luận kiểm soát đã được thiết kế hoặc vận hành như thế nào. Bằng chứng cần liên quan đến mục tiêu kiểm soát, bao phủ đúng kỳ và phạm vi, có nguồn gốc rõ, đầy đủ, chính xác và được bảo vệ khỏi sửa đổi trái phép.

Ví dụ bằng chứng theo loại kiểm soát:

- IAM: danh sách tài khoản, cấu hình MFA, quyền hiện tại, phê duyệt, lịch sử cấp/thu hồi và kết quả rà soát.
- Vulnerability management: inventory, kết quả quét, phân loại, ticket xử lý, ngày khắc phục và kết quả quét lại.
- Backup: lịch chạy, log job, cảnh báo lỗi, kết quả restore test, phạm vi dữ liệu và phê duyệt ngoại lệ.
- Change management: yêu cầu thay đổi, đánh giá rủi ro, phê duyệt, kết quả kiểm thử, log triển khai và PIR.
- Logging: danh sách nguồn log, cấu hình thu thập, trạng thái pipeline, thời hạn lưu, cảnh báo và kiểm tra truy xuất.
- Third-party risk: thẩm định, hợp đồng, báo cáo assurance, phát hiện, kế hoạch khắc phục và đánh giá lại.

### Tiêu chí chất lượng bằng chứng

Một bộ bằng chứng có chất lượng cần đáp ứng:

1. **Relevance:** liên quan trực tiếp đến mục tiêu và tiêu chí kiểm soát.
2. **Completeness:** bao phủ đủ phạm vi, thời kỳ, mẫu và các trường bắt buộc.
3. **Accuracy:** dữ liệu phản ánh đúng trạng thái thực tế và không bị diễn giải sai.
4. **Authenticity:** xác định được nguồn, người tạo hoặc hệ thống tạo bằng chứng.
5. **Integrity:** có cơ chế bảo vệ khỏi sửa đổi hoặc xóa trái phép.
6. **Timeliness:** được tạo trong kỳ đánh giá hoặc có lý do rõ nếu trích xuất sau đó.
7. **Traceability:** liên kết được với control ID, tài sản, kỳ đánh giá, người kiểm tra và kết luận.

Ảnh chụp màn hình có thể hữu ích nhưng thường không đủ nếu thiếu thời điểm, phạm vi, nguồn, định danh tài khoản hoặc ngữ cảnh. Báo cáo xuất từ công cụ cũng cần xác minh cấu hình truy vấn, bộ lọc và phạm vi dữ liệu. Bằng chứng do người vận hành tự khai báo có thể cần đối chiếu với log hệ thống hoặc kiểm tra độc lập.

### Lưu trữ và quản lý bằng chứng

Tổ chức cần quy định:

- nơi lưu trữ được phê duyệt;
- quyền truy cập theo vai trò và nguyên tắc tối thiểu;
- thời hạn lưu giữ và yêu cầu xóa;
- cách đánh dấu phiên bản và ngày chốt;
- liên kết giữa bằng chứng và control record;
- cách xử lý dữ liệu nhạy cảm trong bằng chứng;
- cơ chế bảo toàn khi có điều tra hoặc kiểm toán;
- người chịu trách nhiệm cung cấp và cập nhật.

Không nên đưa mật khẩu, khóa riêng, token, dữ liệu cá nhân vượt mức cần thiết hoặc thông tin nhạy cảm của khách hàng vào báo cáo. Có thể dùng bản trích xuất đã che dữ liệu, tham chiếu đến kho kiểm soát hoặc cung cấp bằng chứng theo quyền truy cập.

## Quy trình đánh giá và cập nhật control health

Một quy trình định kỳ có thể gồm:

1. **Xác định phạm vi:** chốt control inventory, tài sản, dịch vụ, kỳ và tiêu chí.
2. **Thu thập dữ liệu:** lấy kết quả tự động, bằng chứng, ticket, log, phát hiện và attestation.
3. **Kiểm tra chất lượng dữ liệu:** loại bản ghi trùng, kiểm tra thiếu, ngày cũ, nguồn và phạm vi.
4. **Đánh giá thiết kế:** xác minh kiểm soát có phù hợp với rủi ro và mục tiêu.
5. **Đánh giá vận hành:** kiểm tra tần suất, mẫu, phạm vi, kết quả và xử lý sai lệch.
6. **Xác định trạng thái:** áp dụng tiêu chí đã phê duyệt; tách riêng N/A, chưa đánh giá và thiếu bằng chứng.
7. **Đánh giá tác động:** liên kết phát hiện với rủi ro, tài sản, dịch vụ và nghĩa vụ.
8. **Xác định hành động:** giao owner, người thực hiện, thời hạn, ưu tiên và bằng chứng đóng.
9. **Rà soát và xác nhận:** chủ sở hữu kiểm soát xác nhận dữ liệu; chức năng assurance xem xét theo yêu cầu.
10. **Báo cáo và chuyển cấp:** trình bày xu hướng, vấn đề trọng yếu, quyết định cần thiết và trạng thái hành động.

~~~mermaid
flowchart TD
    A[Control inventory và phạm vi] --> B[Thu thập bằng chứng và dữ liệu]
    B --> C[Kiểm tra chất lượng và độ bao phủ]
    C --> D[Đánh giá thiết kế]
    D --> E[Đánh giá vận hành]
    E --> F[Xếp hạng control health]
    F --> G[Liên kết phát hiện với rủi ro]
    G --> H[Hành động, owner và thời hạn]
    H --> I[Dashboard và báo cáo quản trị]
    I --> J[Theo dõi, retest và cập nhật]
    J --> B
~~~

Tần suất đánh giá cần dựa trên mức rủi ro, tốc độ thay đổi và khả năng tự động hóa. Kiểm soát trọng yếu hoặc có kết quả bất thường có thể cần giám sát liên tục hoặc kiểm tra thường xuyên hơn; kiểm soát ổn định, rủi ro thấp có thể đánh giá theo chu kỳ dài hơn nếu chính sách cho phép.

## Thiết kế dashboard control health

Dashboard cần trả lời các câu hỏi quản trị nhanh và cho phép đi sâu đến bằng chứng. Một cấu trúc có thể gồm:

### Góc nhìn điều hành

- số lượng kiểm soát trong phạm vi;
- tỷ lệ effective, needs improvement, partially effective và ineffective;
- số kiểm soát trọng yếu thất bại;
- số kiểm soát chưa đánh giá hoặc thiếu bằng chứng;
- rủi ro còn lại vượt khẩu vị;
- ngoại lệ quá hạn;
- hành động khắc phục quá hạn;
- xu hướng qua các kỳ;
- các quyết định cần lãnh đạo hỗ trợ.

### Góc nhìn theo đơn vị hoặc domain

Cho phép so sánh theo đơn vị, dịch vụ, data domain, hệ thống, nhà cung cấp và nhóm kiểm soát. Khi so sánh, cần dùng cùng định nghĩa, kỳ dữ liệu và quy tắc phạm vi. Không nên xếp hạng các đơn vị chỉ dựa trên điểm trung bình nếu mức độ rủi ro và độ phức tạp khác nhau.

### Góc nhìn theo rủi ro và kiểm soát

Hiển thị quan hệ từ risk ID đến control ID, tài sản, phát hiện, ngoại lệ và hành động. Người xem cần biết một kiểm soát thất bại ảnh hưởng đến rủi ro nào, còn kiểm soát thay thế nào, ai là risk owner và khi nào cần quyết định.

### Góc nhìn xu hướng và hành động

Theo dõi:

- kiểm soát suy giảm hoặc cải thiện qua kỳ;
- phát hiện mới, lặp lại và quá hạn;
- ngoại lệ sắp hết hạn và gia hạn;
- hành động đã hoàn tất nhưng chưa retest;
- kiểm soát có bằng chứng cũ hoặc thiếu;
- vấn đề tập trung ở một nhà cung cấp hoặc nền tảng;
- sự cố có liên quan đến kiểm soát thất bại.

Dashboard cần cung cấp ngày cập nhật cuối cùng, trạng thái làm mới dữ liệu và cảnh báo khi nguồn dữ liệu không sẵn sàng. Dữ liệu cũ không nên được trình bày như trạng thái hiện tại.

## Tổng hợp kết quả và tránh sai lệch khi báo cáo

Khi tổng hợp nhiều kiểm soát, tổ chức cần tránh để các phép tính làm mất đi thông tin quan trọng.

### Chọn mẫu số phù hợp

Tỷ lệ kiểm soát đạt phải nêu rõ mẫu số. Ví dụ:

\[
\text{Effective rate} =
\frac{\text{Số kiểm soát được đánh giá effective}}
{\text{Tổng số kiểm soát thuộc phạm vi và đủ điều kiện đánh giá}}
\times 100\%
\]

Nếu loại N/A, chưa đánh giá hoặc thiếu bằng chứng khỏi mẫu số, cần báo cáo số lượng và tỷ lệ của từng nhóm riêng. Nếu không, tổ chức có thể làm đẹp tỷ lệ bằng cách không đánh giá các kiểm soát khó hoặc loại trừ quá nhiều phạm vi.

### Không cộng gộp khác biệt về trọng yếu

Một kiểm soát trọng yếu thất bại không nên bị che bởi hàng trăm kiểm soát ít tác động đang đạt. Báo cáo nên có quy tắc cảnh báo riêng cho:

- kiểm soát trọng yếu hoặc liên quan nghĩa vụ bắt buộc;
- phát hiện nghiêm trọng;
- rủi ro còn lại vượt khẩu vị;
- ngoại lệ quá hạn;
- thiếu kiểm soát bù trừ;
- bằng chứng không đáng tin cậy;
- phát hiện lặp lại hoặc hành động quá hạn kéo dài.

### Phân biệt số lượng với mức độ tác động

Số lượng phát hiện không thể hiện đầy đủ mức rủi ro. Một phát hiện có thể ảnh hưởng nhiều tài sản hoặc dịch vụ; nhiều phát hiện nhỏ có thể cùng xuất phát từ một nguyên nhân hệ thống. Cần phân tích nguyên nhân gốc, mức phơi bày, tài sản, phạm vi và kiểm soát bù trừ.

### Theo dõi xu hướng

So sánh theo kỳ cần dùng cùng định nghĩa và phạm vi. Nếu thay đổi cách chấm điểm, mẫu kiểm tra, inventory hoặc nguồn dữ liệu, cần ghi chú để người đọc không hiểu nhầm thay đổi số liệu là cải thiện hoặc suy giảm thực tế.

## Liên kết control health với risk appetite và risk register

Control health cần giúp người ra quyết định hiểu liệu các kiểm soát có đang đưa rủi ro về mức chấp nhận được hay không. Vì vậy, kết quả cần liên kết với:

- risk ID và kịch bản rủi ro;
- inherent risk và residual risk;
- khẩu vị, ngưỡng và tiêu chí chuyển cấp;
- chủ sở hữu rủi ro;
- kiểm soát chính và kiểm soát bù trừ;
- phát hiện, ngoại lệ và hành động;
- quyết định chấp nhận rủi ro và ngày rà soát.

Khi một kiểm soát thất bại, cần đánh giá xem xác suất hoặc tác động của kịch bản có thay đổi không, các kiểm soát khác có còn hiệu lực không và rủi ro còn lại có vượt khẩu vị không. Nếu có, cần chuyển cấp theo quy trình risk management, thay vì chỉ mở ticket sửa kiểm soát.

Ngược lại, khi kiểm soát cải thiện, không nên tự động hạ rủi ro nếu chưa xác minh hiệu lực và xem xét các yếu tố khác như mối đe dọa, mức phơi bày, dữ liệu và phụ thuộc. Một kiểm soát mới triển khai có thể cần thời gian quan sát hoặc kiểm thử trước khi được tính là hiệu quả.

## Phát hiện, ngoại lệ và hành động khắc phục

Control health reporting cần phân biệt:

- **Finding:** sai lệch hoặc thiếu sót được phát hiện qua kiểm tra, giám sát, sự cố hoặc audit.
- **Exception:** sai khác được chấp nhận theo quy trình, có phạm vi, thời hạn, người phê duyệt và biện pháp bù trừ.
- **Remediation action:** hành động nhằm khắc phục nguyên nhân hoặc giảm rủi ro.
- **Risk acceptance:** quyết định chấp nhận rủi ro còn lại bởi người có thẩm quyền.

Một finding không tự động trở thành exception. Việc chưa thể khắc phục ngay cần được đánh giá và trình quyết định; không nên đổi nhãn phát hiện thành ngoại lệ chỉ để tránh hiển thị thất bại.

Mỗi hành động khắc phục nên có:

- mô tả vấn đề và nguyên nhân;
- rủi ro, tài sản và kiểm soát liên quan;
- kết quả cần đạt;
- người chịu trách nhiệm và người hỗ trợ;
- mức ưu tiên và ngày đến hạn;
- phụ thuộc và nguồn lực;
- bằng chứng hoàn tất;
- người xác minh và kết quả retest;
- trạng thái chuyển cấp nếu quá hạn.

Đóng ticket không đồng nghĩa kiểm soát đã được khôi phục. Cần kiểm tra thay đổi đã triển khai, phạm vi đã bao phủ và kết quả đạt tiêu chí. Với vấn đề lặp lại, nên phân tích nguyên nhân hệ thống như thiếu ownership, quy trình thiết kế kém, công cụ không phù hợp hoặc năng lực chưa đủ.

## Governance và trách nhiệm báo cáo

Control health cần có trách nhiệm rõ từ người vận hành đến lãnh đạo. Một mô hình tham khảo:

| Vai trò | Trách nhiệm |
|---|---|
| Control owner | Chịu trách nhiệm kiểm soát đạt mục tiêu, duy trì thiết kế, nguồn lực và hành động khắc phục |
| Control operator | Thực hiện hoạt động kiểm soát, tạo bằng chứng và báo cáo sai lệch |
| Risk owner | Đánh giá tác động đến rủi ro, quyết định xử lý hoặc chấp nhận trong thẩm quyền |
| Control assessor/tester | Đánh giá thiết kế và vận hành theo phương pháp, mẫu và tiêu chí đã xác định |
| GRC/control office | Duy trì taxonomy, lịch đánh giá, workflow, tổng hợp và báo cáo |
| Information Security | Tư vấn tiêu chuẩn, rủi ro kỹ thuật và giám sát kiểm soát an toàn thông tin |
| Compliance/Legal/Privacy | Diễn giải nghĩa vụ và yêu cầu áp dụng trong phạm vi chuyên môn |
| Senior management/risk committee | Xem xét xu hướng, rủi ro vượt ngưỡng, nguồn lực và quyết định cần chuyển cấp |
| Internal audit | Đánh giá độc lập governance, chất lượng bằng chứng và hiệu lực kiểm soát |

Control owner không nên tự đưa ra kết luận độc lập về hiệu lực của chính kiểm soát mà không có kiểm tra phù hợp. Với kiểm soát tự động, cần xác định ai chịu trách nhiệm về logic, cấu hình, thay đổi, quyền truy cập và giám sát lỗi của công cụ.

### Nhịp báo cáo

Tần suất báo cáo phụ thuộc mức rủi ro và tốc độ thay đổi:

- kiểm soát trọng yếu có thể được theo dõi liên tục hoặc hàng tháng;
- kiểm soát rủi ro trung bình có thể được đánh giá theo quý;
- kiểm soát ổn định, rủi ro thấp có thể được đánh giá theo chu kỳ dài hơn;
- sự cố nghiêm trọng, phát hiện trọng yếu hoặc ngoại lệ quá hạn cần được báo cáo ngay theo ngưỡng chuyển cấp.

Đây là ví dụ, không phải tần suất bắt buộc cho mọi tổ chức. Chính sách cần xác định lịch, người nhận, ngưỡng báo cáo và điều kiện báo cáo ngoài chu kỳ.

## Chất lượng dữ liệu báo cáo

Dashboard chỉ đáng tin khi dữ liệu nguồn chính xác, đầy đủ, kịp thời và có thể truy xuất. Các vấn đề phổ biến gồm inventory thiếu tài sản, control ID trùng, trạng thái không đồng nhất, bằng chứng không gắn với kỳ, ticket chưa cập nhật hoặc dữ liệu từ công cụ không bao phủ mọi môi trường.

Tổ chức nên áp dụng kiểm tra chất lượng dữ liệu:

- kiểm tra trường bắt buộc và tính hợp lệ của mã;
- đối chiếu phạm vi với asset inventory;
- phát hiện bản ghi trùng hoặc thiếu liên kết;
- kiểm tra timestamp và kỳ dữ liệu;
- đối chiếu trạng thái workflow với bằng chứng;
- kiểm tra tính đầy đủ của mẫu và tiêu chí;
- xác định nguồn chính thức cho từng chỉ số;
- ghi nhận lỗi dữ liệu và người chịu trách nhiệm sửa.

Khi dữ liệu chưa đủ tin cậy, báo cáo cần nêu rõ giới hạn và mức độ bao phủ. Không nên suy luận rằng không có phát hiện nghĩa là kiểm soát đang tốt nếu tổ chức chưa có khả năng kiểm tra.

## Cấu trúc báo cáo quản trị control health

Một báo cáo định kỳ nên bắt đầu bằng thông tin giúp người đọc hiểu phạm vi và kỳ đánh giá, sau đó nêu các vấn đề cần quyết định.

### 1. Tóm tắt điều hành

Nêu số lượng kiểm soát trong phạm vi, tỷ lệ theo trạng thái, thay đổi đáng chú ý so với kỳ trước, kiểm soát trọng yếu thất bại, rủi ro vượt khẩu vị và các quyết định cần lãnh đạo hỗ trợ. Phần này cần trả lời điều gì đang tốt, điều gì đang xấu đi, hậu quả có thể là gì và ai đang xử lý.

### 2. Phạm vi và phương pháp

Nêu đơn vị, dịch vụ, tài sản, nhóm kiểm soát, kỳ dữ liệu, nguồn, phương pháp lấy mẫu, tiêu chí xếp hạng và giới hạn. Nếu có thay đổi về phạm vi hoặc cách tính so với kỳ trước, cần giải thích.

### 3. Kết quả tổng thể và xu hướng

Trình bày số lượng và tỷ lệ theo trạng thái, mức trọng yếu, đơn vị và nhóm rủi ro. Hiển thị xu hướng nhiều kỳ khi dữ liệu đủ nhất quán. Tránh chỉ đưa một điểm tổng hợp mà không có số lượng và mẫu số.

### 4. Vấn đề trọng yếu

Nêu các kiểm soát thất bại, phát hiện nghiêm trọng, ngoại lệ quá hạn, bằng chứng thiếu và rủi ro còn lại vượt ngưỡng. Với mỗi vấn đề, cần mô tả tác động, nguyên nhân, chủ sở hữu, hành động và ngày cần hoàn tất.

### 5. Hành động và quyết định

Tổng hợp hành động quá hạn, nguồn lực cần bổ sung, phụ thuộc, quyết định chấp nhận rủi ro và vấn đề cần chuyển cấp. Phân biệt việc đã hoàn tất về mặt triển khai với việc đã được xác minh độc lập.

### 6. Phụ lục bằng chứng

Liên kết đến control inventory, phương pháp đánh giá, kết quả test, bằng chứng, finding register, exception register và action tracker. Phụ lục nên cho phép truy xuất mà không làm phần điều hành trở nên quá chi tiết.

## Ví dụ: báo cáo sức khỏe kiểm soát IAM

Một tổ chức đánh giá kiểm soát truy cập đặc quyền trên các hệ thống quan trọng. Control objective là chỉ người có nhu cầu hợp lệ mới được cấp quyền quản trị, mọi quyền phải được phê duyệt, rà soát và thu hồi đúng hạn.

Trong kỳ, inventory xác định 240 tài khoản đặc quyền thuộc phạm vi. Báo cáo cho thấy 228 tài khoản có chủ sở hữu và bằng chứng rà soát hợp lệ; 7 tài khoản chưa có xác nhận mới; 3 tài khoản dịch vụ chưa được đưa vào workflow; 2 tài khoản có quyền vượt nhu cầu đã được xác định. Nhóm vận hành đã thu hồi một tài khoản, còn một tài khoản đang chờ chủ sở hữu xác nhận.

Nếu chỉ báo cáo 95% tài khoản có bằng chứng, dashboard có thể làm nhẹ vấn đề. Báo cáo quản trị cần nêu rõ 12 tài khoản còn khoảng trống, trong đó 3 tài khoản dịch vụ chưa được quản lý trong quy trình và 2 tài khoản có quyền vượt nhu cầu. Vì đây là quyền đặc quyền, risk owner cần đánh giá phạm vi, hoạt động gần đây, kiểm soát giám sát và thời hạn khắc phục. Control owner chịu trách nhiệm đưa tài khoản dịch vụ vào inventory và hoàn thành rà soát; security team xác minh quyền sau khi xử lý.

Sau khi cập nhật, nhóm kiểm tra lại toàn bộ danh sách tài khoản, đối chiếu nguồn định danh và xác minh log. Chỉ khi các tài khoản thuộc phạm vi được quản lý, quyền dư thừa được xử lý và bằng chứng đạt tiêu chí thì trạng thái kiểm soát mới được nâng lên.

## Ví dụ: sức khỏe kiểm soát backup

Một dịch vụ xử lý dữ liệu khách hàng có kiểm soát sao lưu hằng ngày và kiểm thử khôi phục định kỳ. Dashboard cho thấy job backup thành công 99,5% trong kỳ. Tuy nhiên, kiểm tra sâu phát hiện một nhóm dữ liệu cấu hình quan trọng không nằm trong chính sách backup và lần restore test gần nhất không bao gồm thành phần này.

Tỷ lệ job thành công cao chỉ phản ánh các job đã được cấu hình, không chứng minh mọi dữ liệu cần bảo vệ đều được sao lưu. Control health cần ghi nhận vấn đề coverage và design effectiveness; đánh giá tác động nếu cấu hình không thể khôi phục; xác định phương án backup bổ sung; kiểm thử restore đầu cuối; và cập nhật inventory cùng tiêu chí kiểm soát.

Sau khắc phục, nhóm không chỉ kiểm tra job thành công mà còn xác minh dữ liệu cấu hình được bao phủ, bản sao được bảo vệ, quyền xóa được giới hạn và quy trình restore đáp ứng mục tiêu phục hồi. Báo cáo cần phản ánh cả kết quả kỹ thuật lẫn khả năng khôi phục dịch vụ.

## Ví dụ: tổng hợp control health cho ban điều hành

Một đơn vị GRC tổng hợp báo cáo quý cho ba nhóm kiểm soát: IAM, vulnerability management và backup. Tỷ lệ effective tổng thể tăng so với quý trước. Tuy nhiên, kiểm soát vá lỗi trên một số máy chủ trọng yếu đang quá hạn, một ngoại lệ MFA sắp hết hạn và bằng chứng restore test của một dịch vụ chưa được cập nhật.

Phần điều hành cần làm rõ mức tăng tổng thể không loại bỏ ba vấn đề cần quyết định. Báo cáo nêu:

- máy chủ trọng yếu chưa vá có rủi ro khai thác và cần kế hoạch xử lý theo mức độ;
- ngoại lệ MFA cần được khắc phục hoặc trình gia hạn với đánh giá rủi ro mới;
- dịch vụ chưa có bằng chứng restore test cần thực hiện kiểm thử và đánh giá khả năng phục hồi;
- các owner, thời hạn và điều kiện xác minh đã được giao;
- rủi ro còn lại nào cần risk committee xem xét.

Ban điều hành có thể ưu tiên nguồn lực, yêu cầu chuyển cấp hoặc quyết định chấp nhận rủi ro trong thẩm quyền. Báo cáo phải cho thấy ai đang chịu trách nhiệm và khi nào vấn đề sẽ được cập nhật.

## Những sai lầm thường gặp

- **Chỉ báo cáo màu xanh/đỏ:** không có phạm vi, mẫu số, căn cứ và ý nghĩa đối với rủi ro.
- **Đánh đồng kiểm soát tồn tại với kiểm soát hiệu quả:** chính sách hoặc công cụ đã có nhưng chưa chứng minh vận hành.
- **Chỉ đo số lần chạy thành công:** bỏ qua phạm vi tài sản, chất lượng kết quả và xử lý ngoại lệ.
- **Gộp chưa đánh giá vào đạt:** làm tăng tỷ lệ hiệu quả một cách sai lệch.
- **Không phân biệt thiết kế và vận hành:** không biết cần sửa control design hay cách thực hiện.
- **Dùng một trọng số cho mọi kiểm soát:** che khuất thất bại ở kiểm soát trọng yếu.
- **Không liên kết với risk register:** không biết kiểm soát yếu ảnh hưởng kịch bản rủi ro nào.
- **Dựa hoàn toàn vào tự xác nhận:** thiếu kiểm tra độc lập và đối chiếu nguồn.
- **Đóng finding khi ticket hoàn tất:** không retest hoặc xác minh hiệu lực.
- **Bỏ qua ngoại lệ và hành động quá hạn:** trạng thái kiểm soát nhìn tốt nhưng rủi ro còn lại tích lũy.
- **So sánh các đơn vị không cùng phạm vi:** kết luận sai do khác mức độ rủi ro, mẫu và nguồn dữ liệu.
- **Không ghi ngày cập nhật:** dữ liệu cũ bị hiểu là trạng thái hiện tại.
- **Chỉ báo cáo số liệu, không nêu quyết định:** lãnh đạo không biết cần hỗ trợ hoặc chấp nhận điều gì.

## Tự kiểm tra một báo cáo control health

Trước khi phát hành báo cáo, hãy xác nhận phạm vi và kỳ dữ liệu rõ; control inventory có owner và liên kết với rủi ro; tiêu chí thiết kế và vận hành được định nghĩa; trạng thái healthy, weak, failed, not assessed, not applicable và evidence pending được phân biệt; chỉ số có công thức, mẫu số và nguồn; bằng chứng bao phủ đúng kỳ và phạm vi; phát hiện được liên kết với rủi ro và tài sản; ngoại lệ có thẩm quyền và thời hạn; hành động khắc phục có owner, mốc và retest; dashboard thể hiện ngày cập nhật và giới hạn dữ liệu; xu hướng dùng định nghĩa nhất quán; kiểm soát trọng yếu không bị che bởi điểm trung bình; và phần điều hành nêu rõ tác động, trách nhiệm cùng quyết định cần thiết. Nếu người đọc không thể truy xuất từ một kết luận đến kiểm soát, rủi ro, bằng chứng và hành động, báo cáo chưa đủ cơ sở để hỗ trợ governance.
