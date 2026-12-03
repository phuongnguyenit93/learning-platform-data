# Giám sát control

Một kiểm soát an ninh thông tin có thể được thiết kế đúng nhưng dần mất hiệu lực khi hệ thống thay đổi, nhân sự không thực hiện đúng quy trình, dữ liệu đầu vào sai hoặc cảnh báo không được xử lý. Vì vậy, tổ chức cần theo dõi hoạt động kiểm soát trong suốt thời gian vận hành để biết kiểm soát có đang thực hiện như dự kiến và có còn giúp quản lý rủi ro hay không.

**Giám sát kiểm soát (control monitoring)** là hoạt động thu thập, xem xét và đánh giá thông tin về việc thiết kế, triển khai và vận hành kiểm soát, nhằm xác định sai lệch, xu hướng suy giảm hiệu quả và nhu cầu khắc phục. Giám sát giúp chủ sở hữu kiểm soát phát hiện vấn đề kịp thời, cung cấp thông tin cho chủ sở hữu rủi ro và tạo bằng chứng cho lãnh đạo, quản trị rủi ro và kiểm toán.

Trong module SECURITY_GOVERNANCE_RISK, giám sát kiểm soát kết nối mục tiêu kiểm soát với vận hành thực tế: tổ chức xác định tài sản và rủi ro, lựa chọn biện pháp ứng phó, chỉ định người chịu trách nhiệm, theo dõi kết quả và đánh giá rủi ro còn lại. Bài học trình bày cách thiết kế hoạt động giám sát có mục tiêu, chỉ số, bằng chứng, ngưỡng cảnh báo và quy trình xử lý sai lệch.

## 1. Giám sát kiểm soát là gì?

Giám sát kiểm soát là quá trình xác định xem kiểm soát có:

- Được triển khai trên đúng hệ thống, dữ liệu, quy trình và phạm vi đã xác định hay không.
- Được thực hiện đúng thiết kế, đúng người, đúng tần suất và đúng điều kiện hay không.
- Đạt mục tiêu kiểm soát và xử lý được kịch bản rủi ro liên quan hay không.
- Có bằng chứng đầy đủ, đáng tin cậy và có thể truy xuất hay không.
- Còn phù hợp khi tài sản, công nghệ, quy trình, nhà cung cấp hoặc mối đe dọa thay đổi hay không.
- Có sai lệch, ngoại lệ, điểm yếu hoặc xu hướng làm tăng rủi ro còn lại hay không.

Ví dụ, kiểm soát sao lưu có thể được mô tả là “dữ liệu giao dịch phải được sao lưu theo lịch và có thể khôi phục trong giới hạn đã phê duyệt”. Việc giám sát không chỉ kiểm tra hệ thống có chạy tác vụ sao lưu hay không. Cần xem phạm vi dữ liệu có đầy đủ, tác vụ có thành công, bản sao có được bảo vệ, kiểm thử khôi phục có đạt yêu cầu và lỗi có được xử lý đúng hạn hay không.

Giám sát thường diễn ra trong hoạt động hằng ngày hoặc theo chu kỳ. Nó có thể sử dụng cảnh báo tự động, báo cáo, rà soát thủ công, kiểm tra mẫu, kiểm thử hoặc đánh giá độc lập. Cách thực hiện phụ thuộc vào mức rủi ro, tính chất kiểm soát và khả năng thu thập dữ liệu.

Giám sát không phải là việc thu thập càng nhiều chỉ số càng tốt. Mỗi hoạt động giám sát cần trả lời một câu hỏi quản trị: thông tin nào cho biết kiểm soát đang đạt hay không đạt mục tiêu, ai cần hành động và khi nào phải chuyển cấp?

## 2. Phân biệt giám sát kiểm soát với giám sát an ninh và kiểm toán

Các hoạt động này có thể sử dụng chung nguồn dữ liệu nhưng có mục đích và phạm vi khác nhau.

| Hoạt động | Trọng tâm | Ví dụ |
|---|---|---|
| Giám sát kiểm soát (control monitoring) | Kiểm soát có được thiết kế và vận hành để đạt mục tiêu không? | Theo dõi tỷ lệ rà soát quyền hoàn thành đúng hạn và các quyền sai lệch chưa được xử lý |
| Giám sát an ninh (security monitoring) | Hệ thống có dấu hiệu sự kiện hoặc hành vi đáng ngờ không? | Phân tích cảnh báo đăng nhập bất thường và dấu hiệu mã độc |
| Kiểm thử kiểm soát (control testing) | Kiểm soát có đáp ứng tiêu chí trong một phạm vi và thời kỳ kiểm tra không? | Lấy mẫu hồ sơ cấp quyền để xác minh có phê duyệt trước khi cấp |
| Đánh giá rủi ro (risk assessment) | Rủi ro hiện tại hoặc rủi ro còn lại có thay đổi như thế nào? | Đánh giá lại khả năng và tác động sau khi kiểm soát thất bại |
| Kiểm toán nội bộ (internal audit) | Quản trị, rủi ro và kiểm soát có được thiết lập, vận hành phù hợp theo phạm vi kiểm toán không? | Đánh giá độc lập quy trình quản lý quyền và chất lượng bằng chứng |

Giám sát an ninh có thể tạo cảnh báo đầu vào cho giám sát kiểm soát. Chẳng hạn, nhiều cảnh báo về tài khoản đặc quyền có thể cho thấy kiểm soát quản lý quyền hoặc giám sát truy cập cần được đánh giá lại. Ngược lại, giám sát kiểm soát có thể phát hiện một hệ thống không gửi đủ nhật ký, làm giảm khả năng giám sát an ninh.

Kiểm thử kiểm soát thường có phạm vi, phương pháp, thời kỳ và tiêu chí cụ thể hơn. Kết quả kiểm thử có thể được dùng trong giám sát liên tục hoặc đánh giá định kỳ. Kiểm toán nội bộ cần duy trì tính độc lập theo quy định tổ chức; control owner không thể thay thế đánh giá độc lập bằng việc tự xác nhận rằng kiểm soát hiệu quả.

## 3. Giám sát những khía cạnh nào?

Một chương trình giám sát đầy đủ nên xem xét cả thiết kế, triển khai, vận hành và kết quả.

### 3.1. Tính phù hợp của thiết kế

Kiểm tra kiểm soát có còn xử lý đúng kịch bản rủi ro không. Những câu hỏi cần đặt ra:

- Mục tiêu kiểm soát có còn phù hợp với tài sản và mục tiêu kinh doanh?
- Phạm vi có bao phủ hệ thống, môi trường và dữ liệu trọng yếu?
- Tần suất và cách thực hiện có đủ để giảm rủi ro?
- Trách nhiệm, quyền hạn và cơ chế chuyển cấp có rõ?
- Kiểm soát có phụ thuộc vào giả định hoặc dữ liệu nào đã thay đổi?

Ví dụ, quy trình rà soát quyền được thiết kế cho một ứng dụng nội bộ có thể không còn đủ khi ứng dụng được mở rộng cho nhà cung cấp và người dùng bên ngoài. Mục tiêu kiểm soát vẫn có thể đúng, nhưng phạm vi và tiêu chí giám sát cần cập nhật.

### 3.2. Tình trạng triển khai

Xác minh kiểm soát có được triển khai trên toàn bộ phạm vi dự kiến hay không. Cần xem:

- Hệ thống nào đã bật kiểm soát?
- Có tài sản nào bị bỏ sót?
- Cấu hình thực tế có khớp thiết kế?
- Nhân sự vận hành đã được đào tạo và được cấp quyền cần thiết?
- Các phụ thuộc kỹ thuật và nhà cung cấp đã sẵn sàng?

Một chính sách có thể yêu cầu MFA cho toàn bộ tài khoản quản trị, nhưng nếu một số hệ thống cũ chưa tích hợp thì mục tiêu chưa được triển khai đầy đủ. Báo cáo cần thể hiện rõ phạm vi chưa bao phủ.

### 3.3. Hiệu quả vận hành

Kiểm tra kiểm soát có được thực hiện đúng lịch và tạo kết quả như thiết kế không. Ví dụ:

- Yêu cầu cấp quyền có được phê duyệt trước khi thực hiện?
- Báo cáo rà soát quyền có được quản lý xác nhận và xử lý quyền sai?
- Tác vụ sao lưu có chạy đúng lịch và lỗi có được khắc phục?
- Cảnh báo có được phân loại và xử lý trong thời hạn?
- Thay đổi cấu hình có được kiểm tra và lưu dấu vết?

Cần xem bằng chứng từ nhiều thời điểm hoặc nhiều mẫu phù hợp với tần suất kiểm soát. Một lần thực hiện tốt không chứng minh kiểm soát luôn hiệu quả.

### 3.4. Kết quả đối với rủi ro

Kiểm soát có thể được thực hiện đúng quy trình nhưng vẫn không đạt kết quả nếu thiết kế chưa đủ hoặc môi trường đã thay đổi. Do đó, giám sát cần xem tác động đến khả năng xảy ra, mức độ hậu quả và rủi ro còn lại.

Ví dụ, tỷ lệ sao lưu thành công cao nhưng kiểm thử khôi phục liên tục thất bại cho thấy mục tiêu phục hồi chưa đạt. Tương tự, tỷ lệ rà soát quyền hoàn thành đúng hạn không có ý nghĩa đầy đủ nếu các quyền không phù hợp được xác nhận nhưng không thu hồi.

## 4. Các hình thức giám sát

Có thể kết hợp nhiều hình thức để phù hợp với mức rủi ro và đặc điểm kiểm soát.

| Hình thức | Cách thực hiện | Phù hợp khi |
|---|---|---|
| Giám sát liên tục hoặc gần thời gian thực | Hệ thống thu thập sự kiện, kiểm tra điều kiện và phát cảnh báo | Kiểm soát có dữ liệu máy đọc được và cần phát hiện nhanh |
| Giám sát thường xuyên | Người vận hành xem báo cáo, hàng đợi, trạng thái hoặc ngoại lệ theo lịch ngắn | Hoạt động diễn ra hằng ngày hoặc có nhiều biến động |
| Rà soát định kỳ | Chủ sở hữu kiểm soát hoặc quản lý xem xét kết quả theo tuần, tháng, quý | Kiểm soát có chu kỳ rõ hoặc cần đánh giá xu hướng |
| Tự đánh giá kiểm soát (control self-assessment) | Đơn vị tự đánh giá thiết kế, vận hành và bằng chứng theo bộ câu hỏi hoặc tiêu chí | Cần thu thập nhận định từ đơn vị sở hữu hoạt động |
| Kiểm thử theo mẫu | Chọn mẫu hồ sơ hoặc giao dịch và kiểm tra theo tiêu chí | Cần xác minh chất lượng thực hiện trong một kỳ |
| Đánh giá độc lập | Bộ phận có chức năng bảo đảm độc lập kiểm tra theo phạm vi được giao | Kiểm soát trọng yếu, có yêu cầu bảo đảm hoặc cần đánh giá khách quan |

Giám sát tự động giúp tăng độ bao phủ và tốc độ phát hiện, nhưng chất lượng phụ thuộc vào nguồn dữ liệu, cấu hình, quy tắc và việc xử lý cảnh báo. Giám sát thủ công có thể hiểu được bối cảnh tốt hơn nhưng dễ chịu ảnh hưởng bởi khối lượng công việc, sai sót và tính không nhất quán.

Không nên dùng một hình thức duy nhất cho mọi kiểm soát. Một kiểm soát phê duyệt giao dịch có thể cần giám sát tự động và kiểm tra mẫu; một kiểm soát đánh giá nhà cung cấp có thể cần rà soát hồ sơ theo kỳ và khi có thay đổi hợp đồng.

## 5. Thiết kế kế hoạch giám sát cho từng kiểm soát

Trước khi chọn công cụ hoặc chỉ số, cần xác định câu hỏi giám sát và bằng chứng cần thiết. Một kế hoạch tối thiểu nên có các thành phần sau:

| Thành phần | Nội dung cần xác định |
|---|---|
| Mã và tên kiểm soát | Định danh duy nhất và mô tả ngắn |
| Mục tiêu kiểm soát | Kết quả cần đạt |
| Rủi ro liên quan | Kịch bản và tài sản chịu ảnh hưởng |
| Chủ sở hữu kiểm soát | Người chịu trách nhiệm giải trình |
| Người thực hiện giám sát | Người hoặc nhóm thu thập và xem xét dữ liệu |
| Phạm vi | Hệ thống, dữ liệu, đơn vị, môi trường và kỳ đánh giá |
| Tiêu chí | Điều kiện đạt, không đạt và ngoại lệ được phép |
| Nguồn dữ liệu | Nhật ký, báo cáo, hệ thống nhân sự, ticket, cấu hình hoặc hồ sơ |
| Phương pháp | Tự động, rà soát, lấy mẫu, kiểm thử hoặc kết hợp |
| Tần suất | Liên tục, theo sự kiện, hằng ngày, hằng tuần, hằng tháng hoặc theo kỳ |
| Chỉ số và ngưỡng | Công thức, mức cảnh báo và hành động tương ứng |
| Bằng chứng | Kết quả, thời điểm, người xác nhận và nơi lưu |
| Chuyển cấp | Người nhận thông báo, thời hạn phản hồi và cấp quyết định |
| Rà soát kế hoạch | Thời điểm hoặc sự kiện khiến kế hoạch giám sát phải cập nhật |

Kế hoạch cần gắn với mục tiêu kiểm soát. Nếu mục tiêu là phát hiện truy cập đặc quyền bất thường trong thời gian ngắn, chỉ kiểm tra báo cáo hằng quý sẽ không đáp ứng yêu cầu. Nếu mục tiêu là xác nhận đánh giá nhà cung cấp trước khi gia hạn hợp đồng, theo dõi liên tục mọi giao dịch có thể không cần thiết.

### Ví dụ kế hoạch giám sát kiểm soát cấp quyền

| Nội dung | Thiết kế minh họa |
|---|---|
| Control ID | AC-PRIV-01 |
| Mục tiêu | Chỉ người có nhu cầu công việc và phê duyệt hợp lệ được cấp quyền đặc quyền |
| Phạm vi | Tài khoản quản trị trên hệ thống sản xuất |
| Chủ sở hữu | Quản lý IAM |
| Nguồn dữ liệu | Hệ thống yêu cầu quyền, danh sách tài khoản và nhật ký IAM |
| Chỉ số | Tỷ lệ yêu cầu có phê duyệt trước khi cấp; số tài khoản đặc quyền không có chủ sở hữu |
| Phương pháp | Đối chiếu dữ liệu tự động và kiểm tra mẫu hồ sơ |
| Tần suất | Cảnh báo theo sự kiện; rà soát chính thức hằng tháng |
| Bằng chứng | Yêu cầu, phê duyệt, kết quả đối chiếu, danh sách sai lệch và hành động |
| Chuyển cấp | Sai lệch nghiêm trọng hoặc quyền không rõ chủ sở hữu được chuyển cho chủ sở hữu rủi ro và quản lý có thẩm quyền |

Tần suất và ngưỡng trong ví dụ chỉ mang tính minh họa. Tổ chức cần đặt chúng theo khẩu vị rủi ro, độ trọng yếu và yêu cầu nội bộ.

## 6. Chỉ số dùng trong giám sát kiểm soát

Chỉ số giúp biến mục tiêu kiểm soát thành thông tin có thể theo dõi. Cần phân biệt các nhóm chỉ số.

**KPI (Key Performance Indicator)** đo mức độ thực hiện hoặc kết quả của hoạt động. Ví dụ: tỷ lệ yêu cầu cấp quyền được xử lý đúng thời hạn.

**KRI (Key Risk Indicator)** phản ánh mức phơi lộ hoặc xu hướng rủi ro. Ví dụ: số tài khoản đặc quyền không có người sở hữu hoặc số quyền truy cập quá hạn chưa thu hồi.

**KCI (Key Control Indicator)** phản ánh tình trạng hoặc hiệu quả của kiểm soát. Ví dụ: tỷ lệ lần kiểm tra kiểm soát đạt yêu cầu, tỷ lệ tác vụ sao lưu thành công hoặc tỷ lệ cảnh báo được xử lý đúng hạn.

Cách gọi và phân nhóm chỉ số có thể khác nhau giữa các tổ chức. Điều quan trọng là định nghĩa rõ mục đích, công thức, phạm vi, nguồn dữ liệu và hành động khi chỉ số thay đổi.

### 6.1. Xây dựng chỉ số có thể kiểm chứng

Một chỉ số cần có:

- Tên và mục đích đo.
- Tử số, mẫu số hoặc quy tắc tính.
- Đơn vị và phạm vi.
- Nguồn dữ liệu và thời điểm chốt.
- Tần suất cập nhật.
- Chủ sở hữu chỉ số và người xác nhận.
- Ngưỡng bình thường, cảnh báo và hành động.

Ví dụ, “tỷ lệ rà soát quyền hoàn thành” có thể tính:

\`\`\`text
Tỷ lệ hoàn thành =
(Số hệ thống trong phạm vi đã hoàn tất rà soát đúng hạn
 / Tổng số hệ thống đến hạn rà soát) x 100%
\`\`\`

Cần xác định “hoàn tất” nghĩa là gì. Chỉ gửi báo cáo cho quản lý chưa đủ; có thể cần quản lý xác nhận, sai lệch được giao xử lý và bằng chứng đóng hành động. Nếu mẫu số không bao gồm hệ thống chưa được đưa vào danh mục, chỉ số có thể tạo cảm giác tốt giả tạo.

### 6.2. Không diễn giải chỉ số tách rời bối cảnh

Một tỷ lệ 99% có thể tốt với hoạt động ít trọng yếu nhưng chưa đủ với kiểm soát bảo vệ tài sản có tác động nghiêm trọng. Số cảnh báo giảm có thể cho thấy môi trường ổn định, nhưng cũng có thể do nguồn nhật ký bị mất hoặc quy tắc phát hiện bị tắt.

Cần xem xét:

- Xu hướng qua nhiều kỳ.
- Phạm vi và độ đầy đủ của dữ liệu.
- Mức độ nghiêm trọng của các ngoại lệ còn lại.
- Nguyên nhân thay đổi.
- Chất lượng và độ tin cậy của nguồn đo.
- Tác động đến mục tiêu và rủi ro.

## 7. Ngưỡng, cảnh báo và chuyển cấp

Chỉ số chỉ hữu ích khi có ngưỡng và hành động rõ. Có thể thiết kế ba mức:

- **Bình thường:** kiểm soát hoạt động trong giới hạn; tiếp tục theo dõi theo lịch.
- **Cảnh báo:** chỉ số tiến gần giới hạn, có dấu hiệu suy giảm hoặc phát sinh sai lệch cần điều tra.
- **Nghiêm trọng:** kiểm soát trọng yếu thất bại, điều kiện phê duyệt bị vi phạm hoặc rủi ro vượt giới hạn; cần hành động và chuyển cấp kịp thời.

Ví dụ với kiểm soát thu hồi quyền khi nhân viên nghỉ việc:

| Mức | Điều kiện minh họa | Hành động |
|---|---|---|
| Bình thường | Quyền bị thu hồi trong thời hạn quy định và có bằng chứng | Lưu kết quả và tiếp tục theo dõi |
| Cảnh báo | Một số yêu cầu gần quá hạn hoặc dữ liệu nhân sự chưa đồng bộ | Chủ sở hữu kiểm soát xác minh và yêu cầu xử lý |
| Nghiêm trọng | Tài khoản của nhân viên đã nghỉ vẫn truy cập được hệ thống trọng yếu | Hạn chế hoặc thu hồi quyền ngay theo quy trình, đánh giá ảnh hưởng và chuyển cấp |

Ngưỡng phải phản ánh mục tiêu và mức rủi ro. Không nên đặt ngưỡng chỉ vì hệ thống có sẵn cấu hình mặc định. Khi có sự kiện nghiêm trọng, cần kích hoạt quy trình ứng phó sự cố nếu phù hợp; giám sát kiểm soát không thay thế ứng phó.

### Quy tắc chuyển cấp

Quy trình chuyển cấp nên quy định:

1. Ai nhận cảnh báo đầu tiên?
2. Ai xác minh tính chính xác và mức độ?
3. Thời gian phản hồi tối đa là bao lâu?
4. Khi nào phải thông báo chủ sở hữu rủi ro hoặc lãnh đạo?
5. Ai có quyền dừng hoạt động, hạn chế quyền hoặc chấp nhận rủi ro còn lại?
6. Bằng chứng và quyết định được lưu ở đâu?

Cần có cơ chế dự phòng khi người nhận chính không phản hồi. Với kiểm soát trọng yếu, việc không có người trực hoặc không có người thay thế cũng là một rủi ro vận hành cần được xem xét.

## 8. Thu thập và đánh giá chất lượng bằng chứng

Giám sát cần dựa trên bằng chứng có thể xác minh. Một báo cáo trạng thái hoặc lời xác nhận có thể là đầu vào, nhưng mức tin cậy phụ thuộc nguồn, cách tạo và khả năng kiểm tra.

### 8.1. Các nguồn bằng chứng

| Nguồn | Ví dụ | Điều cần kiểm tra |
|---|---|---|
| Nhật ký hệ thống | Nhật ký đăng nhập, thay đổi cấu hình, tác vụ sao lưu | Phạm vi ghi nhận, thời gian, tính toàn vẹn và khả năng truy xuất |
| Hệ thống quy trình | Yêu cầu, phê duyệt, ticket và hành động khắc phục | Người thực hiện, thời điểm, trạng thái và lịch sử thay đổi |
| Báo cáo tự động | Báo cáo tuân thủ cấu hình, trạng thái endpoint hoặc IAM | Quy tắc tạo báo cáo, độ bao phủ và dữ liệu bị loại trừ |
| Hồ sơ thủ công | Biên bản rà soát, danh sách xác nhận, checklist | Người lập, người duyệt, ngày và căn cứ |
| Kết quả kiểm thử | Kiểm thử khôi phục, kiểm tra cấu hình hoặc lấy mẫu giao dịch | Phương pháp, phạm vi, tiêu chí và kết quả |
| Nguồn bên thứ ba | Báo cáo bảo đảm, thông báo sự cố và hồ sơ dịch vụ | Phạm vi báo cáo, kỳ áp dụng và các giới hạn |

### 8.2. Đánh giá độ tin cậy

Khi sử dụng bằng chứng, cần xem:

- **Tính liên quan:** bằng chứng có trực tiếp hỗ trợ kết luận về mục tiêu kiểm soát không?
- **Tính đầy đủ:** có bao phủ toàn bộ phạm vi và kỳ đánh giá không?
- **Tính chính xác:** dữ liệu có được đối chiếu hoặc kiểm tra hợp lý không?
- **Tính kịp thời:** bằng chứng có phản ánh trạng thái trong kỳ cần đánh giá không?
- **Tính toàn vẹn:** có thể nhận biết dữ liệu bị sửa đổi hoặc thiếu hụt không?
- **Khả năng truy xuất:** có thể xác định nguồn, người tạo, thời điểm và lịch sử không?

Một ảnh chụp màn hình có thể minh họa cấu hình tại một thời điểm nhưng chưa chắc chứng minh cấu hình duy trì suốt kỳ. Với kết luận về hoạt động liên tục, cần nguồn dữ liệu và lịch sử đủ để xác minh.

### 8.3. Lưu bằng chứng

Hồ sơ nên có mã kiểm soát, kỳ giám sát, phạm vi, nguồn dữ liệu, người thực hiện, người rà soát, kết quả, sai lệch, hành động và ngày hoàn tất. Quyền truy cập vào bằng chứng cần được giới hạn theo nhu cầu công việc và quy định lưu trữ.

Không nên lưu dữ liệu nhạy cảm nhiều hơn mức cần thiết. Có thể sử dụng mã tham chiếu, dữ liệu đã giảm định danh hoặc bản trích xuất giới hạn để hỗ trợ kiểm tra, tùy yêu cầu và chính sách.

## 9. Lấy mẫu trong hoạt động giám sát

Không phải lúc nào cũng có thể kiểm tra toàn bộ giao dịch hoặc hồ sơ. Lấy mẫu giúp đánh giá một phần hoạt động với chi phí hợp lý, nhưng kết luận phải phản ánh giới hạn của mẫu.

Có thể dùng:

- **Lấy mẫu ngẫu nhiên:** mỗi phần tử trong tổng thể có cơ hội được chọn theo phương pháp đã xác định.
- **Lấy mẫu theo rủi ro:** ưu tiên giao dịch, hệ thống, tài khoản hoặc thời điểm có mức rủi ro cao.
- **Lấy mẫu phân tầng:** chia tổng thể theo nhóm như hệ thống trọng yếu, loại quyền hoặc đơn vị, rồi chọn mẫu trong từng nhóm.
- **Kiểm tra toàn bộ:** phù hợp khi tổng thể nhỏ hoặc kiểm soát tự động có thể đối chiếu đầy đủ.

Khi lập kế hoạch lấy mẫu, cần xác định:

1. Tổng thể cần kiểm tra và nguồn tạo tổng thể.
2. Kỳ thời gian và đơn vị lấy mẫu.
3. Phương pháp chọn và cỡ mẫu.
4. Tiêu chí đạt/không đạt.
5. Cách xử lý ngoại lệ và mở rộng mẫu.
6. Giới hạn của kết luận.

Ví dụ, kiểm tra 25 hồ sơ cấp quyền trong một quý có thể giúp phát hiện sai lệch, nhưng không tự động chứng minh toàn bộ hồ sơ đều tuân thủ. Nếu phát hiện nhiều lỗi hoặc lỗi có mức độ nghiêm trọng cao, cần xem xét mở rộng mẫu, phân tích nguyên nhân và đánh giá lại phạm vi kiểm soát.

Không nên chọn mẫu chỉ từ các hồ sơ dễ truy cập hoặc do người vận hành tự chọn mà không có quy tắc, vì mẫu có thể thiên lệch. Nếu tổng thể đầu vào không đầy đủ, kết quả lấy mẫu cũng không đáng tin cậy.

## 10. Phân tích sai lệch và quản lý vấn đề kiểm soát

Giám sát không kết thúc khi phát hiện sai lệch. Cần xác định nguyên nhân, mức ảnh hưởng, trách nhiệm và cách khắc phục.

### 10.1. Phân loại sai lệch

Có thể phân loại theo bản chất:

- **Thiếu triển khai:** kiểm soát chưa được áp dụng trên một phần phạm vi.
- **Không thực hiện:** hoạt động đáng lẽ phải diễn ra nhưng bị bỏ qua.
- **Thực hiện không đúng:** có thao tác nhưng không theo tiêu chí hoặc quy trình.
- **Bằng chứng không đầy đủ:** không thể xác minh hoạt động đã diễn ra.
- **Thiết kế không phù hợp:** kiểm soát không xử lý được rủi ro hoặc không còn phù hợp.
- **Kiểm soát phụ thuộc thất bại:** nguồn dữ liệu, nhà cung cấp hoặc hệ thống hỗ trợ không hoạt động.
- **Ngoại lệ vượt giới hạn:** hoạt động sai khác ngoài phạm vi hoặc thời hạn được phê duyệt.

Phân loại giúp chọn hành động phù hợp. Thiếu bằng chứng có thể cần kiểm tra nguồn dữ liệu và lưu trữ; thiết kế không phù hợp có thể cần thay đổi kiểm soát; kiểm soát thất bại trong tình huống có tác động lớn có thể cần xử lý khẩn cấp.

### 10.2. Đánh giá nguyên nhân gốc

Không nên chỉ ghi “nhân viên quên”. Cần xem nguyên nhân sâu hơn:

- Quy trình có quá phức tạp hoặc không rõ trách nhiệm?
- Nhân sự có đủ thời gian, kỹ năng và quyền hạn?
- Công cụ có gửi cảnh báo đúng người?
- Dữ liệu đầu vào có đầy đủ và chính xác?
- Có xung đột ưu tiên hoặc thiếu nguồn lực?
- Thiết kế kiểm soát có tạo ra bước thủ công dễ sai?
- Thay đổi hệ thống có làm kiểm soát bị bỏ qua?

Phân tích nguyên nhân giúp ngăn lỗi tái diễn và tránh đổ lỗi cho cá nhân khi vấn đề xuất phát từ thiết kế hoặc quản trị.

### 10.3. Kế hoạch khắc phục

Một hành động khắc phục nên có:

| Trường | Nội dung |
|---|---|
| Mã vấn đề | Mã duy nhất liên kết với kiểm soát |
| Mô tả sai lệch | Điều gì không đạt và phạm vi bị ảnh hưởng |
| Mức độ | Tác động, mức rủi ro và tính khẩn cấp |
| Nguyên nhân | Nguyên nhân trực tiếp và nguyên nhân gốc |
| Hành động tức thời | Cách hạn chế rủi ro trong khi chờ khắc phục |
| Hành động dài hạn | Thay đổi thiết kế, quy trình, công cụ hoặc nguồn lực |
| Chủ sở hữu | Người chịu trách nhiệm hoàn thành |
| Thời hạn | Mốc thực hiện và ngày hoàn thành |
| Bằng chứng đóng | Kết quả kiểm tra xác nhận hành động có hiệu lực |
| Người xác minh | Người kiểm tra kết quả sau khắc phục |

Đóng ticket không đồng nghĩa vấn đề đã được khắc phục. Cần kiểm tra rằng hành động đã triển khai, kiểm soát hoạt động lại và rủi ro đã được đánh giá.

## 11. Liên kết kết quả giám sát với rủi ro còn lại

Giám sát kiểm soát cung cấp dữ liệu đầu vào cho việc đánh giá rủi ro. Khi kiểm soát hoạt động tốt, khả năng xảy ra hoặc tác động có thể giảm theo giả định đã xác định. Khi kiểm soát thất bại, rủi ro hiện tại có thể tăng.

Ví dụ:

- Kiểm soát thu hồi quyền hoạt động chậm làm tăng thời gian tài khoản không phù hợp có thể truy cập.
- Kiểm soát sao lưu thất bại làm tăng nguy cơ không thể khôi phục dữ liệu.
- Kiểm soát giám sát nhật ký thiếu phạm vi làm giảm khả năng phát hiện và điều tra.
- Kiểm soát quản lý thay đổi yếu làm tăng nguy cơ cấu hình sai hoặc thay đổi trái phép.

Khi có sai lệch, chủ sở hữu rủi ro cần xem xét lại khả năng, tác động và mức rủi ro theo phương pháp của tổ chức. Không nên tự động giữ nguyên điểm rủi ro trước đó nếu bằng chứng cho thấy kiểm soát không còn hoạt động.

Nếu rủi ro vượt khẩu vị hoặc giới hạn, cần chuyển cấp và xem xét biện pháp ứng phó: giảm thiểu, tránh, chuyển giao hoặc chấp nhận theo thẩm quyền. Quyết định phải có căn cứ, thời hạn và người chịu trách nhiệm. Việc có kế hoạch khắc phục trong tương lai không làm cho rủi ro hiện tại tự động giảm.

## 12. Vai trò trong hoạt động giám sát

Giám sát hiệu quả cần phân định trách nhiệm giữa người sở hữu, người thực hiện, người đánh giá và người quyết định.

| Vai trò | Trách nhiệm |
|---|---|
| Chủ sở hữu kiểm soát (control owner) | Xác định kế hoạch giám sát, bảo đảm nguồn lực, xem xét kết quả và xử lý sai lệch |
| Người vận hành kiểm soát | Thực hiện hoạt động, lưu bằng chứng và báo cáo lỗi |
| Người thực hiện giám sát | Thu thập, đối chiếu dữ liệu, chạy kiểm tra và lập báo cáo |
| Chủ sở hữu rủi ro (risk owner) | Đánh giá ảnh hưởng tổng thể, quyết định hoặc đề xuất xử lý rủi ro còn lại |
| Bộ phận GRC/rủi ro | Xây dựng phương pháp, tổng hợp chỉ báo, theo dõi ngoại lệ và chuyển cấp |
| An ninh vận hành (SOC) | Theo dõi sự kiện an ninh và cung cấp cảnh báo liên quan |
| Kiểm thử/đảm bảo độc lập | Đánh giá theo phạm vi và phương pháp độc lập phù hợp |
| Lãnh đạo có thẩm quyền | Quyết định nguồn lực, chấp nhận rủi ro vượt ngưỡng hoặc xử lý vấn đề trọng yếu |

Một người có thể đảm nhiệm nhiều vai trò trong tổ chức nhỏ, nhưng cần ghi rõ trách nhiệm và xử lý xung đột lợi ích. Người vận hành không nên tự xác nhận độc lập hiệu quả của chính công việc mình khi yêu cầu đánh giá đòi hỏi tính độc lập.

### RACI minh họa cho giám sát kiểm soát

| Hoạt động | Control owner | Operator | GRC | Risk owner | Đánh giá độc lập |
|---|---|---|---|---|---|
| Xây dựng kế hoạch giám sát | A/R | C | C | C | I |
| Thực hiện kiểm soát | A | R | I | I | I |
| Thu thập dữ liệu và bằng chứng | A | R | C | I | I |
| Rà soát chỉ số và sai lệch | A/R | C | C | I | I |
| Đánh giá ảnh hưởng đến rủi ro | C | I | C | A/R | I |
| Theo dõi khắc phục | A | R | C | C | I |
| Kiểm tra độc lập | I | I | C | I | A/R |

RACI phải được điều chỉnh theo mô hình quản trị và phân quyền thực tế. Một hoạt động cần có vai trò chịu trách nhiệm giải trình rõ ràng; bảng không thay thế quy định thẩm quyền và quy trình xử lý.

## 13. Tự động hóa giám sát và các giới hạn

Tự động hóa có thể giúp tăng độ bao phủ, giảm thao tác lặp lại và phát hiện sai lệch nhanh hơn. Các ví dụ gồm:

- Đối chiếu tài khoản với dữ liệu nhân sự để phát hiện tài khoản không còn hợp lệ.
- Kiểm tra cấu hình hệ thống theo tiêu chuẩn đã phê duyệt.
- Thu thập trạng thái sao lưu và phát cảnh báo khi tác vụ thất bại.
- Theo dõi thời hạn bản vá và ngoại lệ.
- Đối chiếu thay đổi trên môi trường sản xuất với yêu cầu đã phê duyệt.
- Tổng hợp chỉ số từ hệ thống ticket, IAM, SIEM và nền tảng quản lý tài sản.

Tuy nhiên, tự động hóa cũng có giới hạn:

- Dữ liệu nguồn thiếu hoặc sai có thể tạo ra kết quả sai.
- Quy tắc giám sát không được cập nhật khi hệ thống thay đổi.
- Cảnh báo quá nhiều gây mệt mỏi và làm chậm xử lý.
- Tài khoản dịch vụ hoặc tích hợp có thể bị lỗi quyền.
- Một số tiêu chí cần đánh giá bối cảnh và phán đoán của con người.
- Công cụ giám sát có thể trở thành điểm phụ thuộc hoặc nguồn rủi ro mới.

Vì vậy, cần quản lý chính công cụ giám sát: kiểm soát quyền truy cập, thay đổi cấu hình, kiểm tra nguồn dữ liệu, theo dõi tình trạng thu thập và xác minh cảnh báo. Tổ chức nên định kỳ kiểm tra xem hệ thống giám sát có bỏ sót sự kiện hoặc tạo cảnh báo sai hay không.

## 14. Giám sát kiểm soát của nhà cung cấp và bên thứ ba

Khi một phần kiểm soát do nhà cung cấp vận hành, tổ chức vẫn cần theo dõi xem dịch vụ có đáp ứng mục tiêu và cam kết liên quan hay không.

Cần xem xét:

- Phạm vi dịch vụ và trách nhiệm được phân định trong hợp đồng.
- Kiểm soát nào do nhà cung cấp thực hiện, kiểm soát nào tổ chức phải tự thực hiện.
- Báo cáo bảo đảm của nhà cung cấp bao phủ dịch vụ và thời kỳ nào.
- Các ngoại lệ, phát hiện và hành động khắc phục trong báo cáo.
- Cơ chế thông báo sự cố, thay đổi và suy giảm dịch vụ.
- Chỉ số SLA, thời gian phản hồi và kết quả xử lý.
- Quyền kiểm tra, yêu cầu bằng chứng và cơ chế chuyển cấp.
- Rủi ro phụ thuộc, nhà thầu phụ và khả năng chấm dứt dịch vụ.

Một báo cáo chứng nhận hoặc báo cáo bảo đảm không tự động chứng minh mọi kiểm soát của tổ chức đã hiệu quả. Cần kiểm tra phạm vi, kỳ báo cáo, ngoại lệ, trách nhiệm của khách hàng và những kiểm soát tổ chức phải tự triển khai.

Ví dụ, nhà cung cấp đám mây có thể chịu trách nhiệm bảo vệ hạ tầng vật lý, trong khi khách hàng vẫn chịu trách nhiệm cấu hình quyền, phân loại dữ liệu, quản lý khóa và giám sát hoạt động trên tài khoản của mình. Kế hoạch giám sát cần phản ánh ranh giới trách nhiệm này.

## 15. Báo cáo giám sát cho quản lý và kiểm toán

Báo cáo nên giúp người nhận hiểu trạng thái kiểm soát, xu hướng rủi ro và quyết định cần đưa ra. Một báo cáo định kỳ có thể gồm:

| Nội dung | Câu hỏi cần trả lời |
|---|---|
| Phạm vi giám sát | Đã bao phủ bao nhiêu hệ thống, đơn vị và kiểm soát trọng yếu? |
| Tình trạng kiểm soát | Kiểm soát nào đạt, không đạt, chưa triển khai hoặc thiếu bằng chứng? |
| Chỉ số và xu hướng | Chỉ số thay đổi ra sao qua các kỳ? |
| Sai lệch và phát hiện | Sai lệch nào có mức độ nghiêm trọng hoặc tái diễn? |
| Rủi ro còn lại | Có rủi ro nào tăng hoặc vượt khẩu vị/giới hạn không? |
| Hành động khắc phục | Ai phụ trách, thời hạn và tiến độ hiện tại? |
| Ngoại lệ | Ngoại lệ nào sắp hết hạn, quá hạn hoặc vi phạm điều kiện? |
| Quyết định cần hỗ trợ | Cần ngân sách, thay đổi kiểm soát, chuyển cấp hoặc chấp nhận rủi ro nào? |

Báo cáo cho lãnh đạo cần tập trung vào rủi ro, xu hướng, tác động và quyết định. Báo cáo cho người vận hành cần chi tiết hơn về lỗi, ticket, nguồn dữ liệu và hành động. Hồ sơ cho kiểm toán cần có khả năng truy ngược từ kết luận đến tiêu chí, nguồn dữ liệu, mẫu kiểm tra, bằng chứng và người xác nhận.

Không nên chỉ trình bày tỷ lệ tổng hợp mà bỏ qua ngoại lệ nghiêm trọng. Một kiểm soát có tỷ lệ đạt 99% vẫn có thể có một sai lệch rất nghiêm trọng liên quan đến tài khoản quản trị hoặc dữ liệu nhạy cảm. Cần trình bày cả số liệu tổng thể và ngoại lệ trọng yếu.

## 16. Ví dụ thực hành: Giám sát kiểm soát sao lưu và khôi phục

Một doanh nghiệp cung cấp dịch vụ trực tuyến cần bảo vệ dữ liệu giao dịch và hồ sơ khách hàng. Mục tiêu kiểm soát là bảo đảm dữ liệu trọng yếu được sao lưu, bảo vệ và khôi phục trong giới hạn RTO/RPO đã phê duyệt.

### 16.1. Xác định câu hỏi giám sát

Chỉ số “tác vụ sao lưu thành công” chưa đủ. Kế hoạch cần trả lời:

- Có bao nhiêu hệ thống trọng yếu nằm trong phạm vi?
- Dữ liệu được sao lưu có đầy đủ và đúng lịch không?
- Bản sao có được bảo vệ và tách biệt phù hợp không?
- Kiểm thử khôi phục có đạt RTO/RPO không?
- Lỗi sao lưu và lỗi khôi phục được xử lý thế nào?
- Có thay đổi hệ thống nào làm phạm vi sao lưu bị thiếu không?

### 16.2. Chỉ số và bằng chứng

| Chỉ số | Nguồn | Tần suất | Bằng chứng |
|---|---|---|---|
| Tỷ lệ tác vụ sao lưu thành công | Nền tảng sao lưu | Hằng ngày | Nhật ký tác vụ và danh sách lỗi |
| Tỷ lệ hệ thống trọng yếu có bản sao hợp lệ | Danh mục tài sản và nền tảng sao lưu | Hằng tuần | Báo cáo đối chiếu phạm vi |
| Tỷ lệ kiểm thử khôi phục đạt yêu cầu | Hồ sơ kiểm thử | Theo lịch đã phê duyệt | Biên bản kiểm thử, thời gian và kết quả |
| Thời gian khôi phục thực tế so với RTO | Hồ sơ khôi phục | Mỗi lần kiểm thử hoặc sự cố | Dấu thời gian và kết quả xác nhận |
| Mức mất dữ liệu so với RPO | Bản ghi dữ liệu và kết quả khôi phục | Mỗi lần kiểm thử hoặc sự cố | Biên bản đối chiếu |
| Số lỗi chưa xử lý đúng hạn | Ticket và hệ thống cảnh báo | Hằng ngày | Danh sách ticket và lịch sử xử lý |

### 16.3. Xử lý kết quả không đạt

Giả sử báo cáo cho thấy 98% tác vụ sao lưu thành công, nhưng một cơ sở dữ liệu giao dịch trọng yếu nằm trong 2% còn lại và chưa có bản sao hợp lệ. Không thể kết luận kiểm soát đạt chỉ dựa trên tỷ lệ tổng thể.

Chủ sở hữu kiểm soát cần xác minh dữ liệu bị ảnh hưởng, thời gian từ lần sao lưu thành công gần nhất, khả năng khôi phục và nguyên nhân lỗi. Chủ sở hữu rủi ro cần đánh giá tác động đến hoạt động, xác định có cần biện pháp tạm thời hoặc chuyển cấp và quyết định cách xử lý rủi ro còn lại theo thẩm quyền.

Sau khi khắc phục, cần kiểm tra tác vụ hoạt động lại và thực hiện kiểm thử khôi phục phù hợp. Chỉ đóng vấn đề khi có bằng chứng xác nhận kết quả, không chỉ dựa trên việc ticket đã được chuyển sang trạng thái hoàn thành.

## 17. Những sai lầm thường gặp

**Chỉ theo dõi số lượng hoạt động.** Số lần kiểm tra hoặc số báo cáo được tạo không chứng minh kiểm soát đạt mục tiêu. Cần đánh giá kết quả và chất lượng bằng chứng.

**Chỉ dựa vào một chỉ số tổng hợp.** Tỷ lệ tốt có thể che giấu một sai lệch nghiêm trọng. Cần phân tích theo mức trọng yếu và ngoại lệ.

**Không xác định mẫu số.** Tỷ lệ hoàn thành có thể sai nếu danh mục tài sản hoặc tổng thể giao dịch không đầy đủ.

**Coi cảnh báo là kết quả xử lý.** Cảnh báo chỉ là tín hiệu. Cần người xác minh, hành động và bằng chứng đóng.

**Đặt tần suất giống nhau cho mọi kiểm soát.** Tần suất cần dựa trên mức rủi ro, tốc độ thay đổi và mục tiêu kiểm soát.

**Chỉ dựa vào tự xác nhận.** Lời xác nhận cần được hỗ trợ bằng dữ liệu và kiểm tra phù hợp; kiểm soát trọng yếu có thể cần đánh giá độc lập.

**Không quản lý chất lượng dữ liệu giám sát.** Nguồn dữ liệu thiếu hoặc sai làm kết quả giám sát không đáng tin cậy.

**Không liên kết phát hiện với rủi ro.** Sai lệch cần được đánh giá ảnh hưởng đến khả năng, tác động và rủi ro còn lại.

**Đóng vấn đề khi hoàn tất ticket.** Cần xác minh hành động khắc phục có hiệu lực và kiểm soát đạt lại mục tiêu.

**Không rà soát kế hoạch giám sát.** Hệ thống, tài sản, nhà cung cấp và mối đe dọa thay đổi có thể làm chỉ số hoặc phương pháp cũ không còn phù hợp.

## 18. Bài tập tình huống

Một công ty thương mại điện tử có kiểm soát rà soát quyền truy cập vào dữ liệu khách hàng. Quản lý đơn vị phải xác nhận quyền của nhân viên mỗi tháng; nhóm IAM thực hiện thay đổi; nhóm SOC theo dõi cảnh báo truy cập. Báo cáo tháng cho thấy 100% đơn vị đã gửi xác nhận, nhưng kiểm tra mẫu phát hiện một số tài khoản nhân viên đã chuyển bộ phận vẫn còn quyền cũ. Một số yêu cầu thu hồi quyền đã được tạo nhưng chưa hoàn thành.

### Nhiệm vụ

1. Xác định mục tiêu kiểm soát và rủi ro liên quan.
2. Giải thích vì sao chỉ số “100% đơn vị đã gửi xác nhận” chưa chứng minh kiểm soát hiệu quả.
3. Đề xuất ít nhất ba chỉ số giám sát có công thức hoặc định nghĩa rõ.
4. Xác định nguồn dữ liệu và bằng chứng cần đối chiếu.
5. Phân loại sai lệch và xác định hành động tức thời.
6. Xác định vai trò của control owner, control operator, risk owner và GRC.
7. Đề xuất ngưỡng cảnh báo và điều kiện chuyển cấp.
8. Nêu điều kiện cần kiểm tra trước khi đóng hành động khắc phục.

### Gợi ý phân tích

Mục tiêu kiểm soát có thể là: quyền truy cập dữ liệu khách hàng phải phù hợp với vai trò và nhu cầu công việc hiện tại; quyền không còn phù hợp phải được phát hiện và thu hồi trong thời hạn quy định.

Chỉ số 100% đơn vị gửi xác nhận chỉ đo việc gửi biểu mẫu. Nó chưa chứng minh nội dung rà soát chính xác, sai lệch được phát hiện hoặc quyền được thu hồi. Cần bổ sung:

- Tỷ lệ tài khoản trong phạm vi có người quản lý xác nhận đúng hạn.
- Số quyền không phù hợp được phát hiện và tỷ lệ đã thu hồi đúng hạn.
- Thời gian từ khi có thay đổi nhân sự đến khi quyền được cập nhật.
- Số yêu cầu thu hồi quá hạn.
- Tỷ lệ hồ sơ mẫu có bằng chứng phê duyệt và xử lý đầy đủ.

Nguồn dữ liệu cần đối chiếu gồm hệ thống nhân sự, danh sách tài khoản và quyền thực tế, hồ sơ rà soát, ticket IAM và nhật ký truy cập. Control owner chịu trách nhiệm về thiết kế và hiệu quả kiểm soát; IAM vận hành thu hồi; risk owner đánh giá ảnh hưởng tổng thể; GRC theo dõi chỉ báo và chuyển cấp.

Với tài khoản có quyền truy cập dữ liệu nhạy cảm và không còn nhu cầu công việc, cần ưu tiên xác minh và thu hồi hoặc hạn chế quyền theo quy trình. Sau đó đánh giá liệu tài khoản đã sử dụng quyền trong khoảng thời gian không phù hợp hay chưa, lưu bằng chứng và xác nhận biện pháp khắc phục. Không đóng vấn đề chỉ vì ticket đã hoàn thành nếu quyền thực tế chưa được kiểm tra.

## 19. Tự kiểm tra kiến thức

**Câu 1.** Giám sát kiểm soát nhằm mục đích gì?

- A. Chỉ đếm số lượng cảnh báo an ninh.
- B. Xác định kiểm soát có được thiết kế, triển khai và vận hành để đạt mục tiêu hay không.
- C. Thay thế toàn bộ hoạt động kiểm toán.
- D. Chỉ xác nhận người vận hành đã hoàn thành biểu mẫu.

Đáp án: **B**. Giám sát cần đánh giá cả thiết kế, phạm vi, vận hành, bằng chứng và ảnh hưởng đến rủi ro.

**Câu 2.** Vì sao tỷ lệ sao lưu thành công cao chưa đủ chứng minh khả năng khôi phục?

Đáp án gợi ý: Tác vụ thành công không bảo đảm bản sao đầy đủ, toàn vẹn hoặc có thể khôi phục trong giới hạn RTO/RPO. Cần kiểm thử khôi phục và xác minh phạm vi.

**Câu 3.** KRI khác KPI như thế nào trong hoạt động giám sát?

Đáp án gợi ý: KPI đo mức độ thực hiện hoặc kết quả hoạt động; KRI phản ánh mức phơi lộ hoặc xu hướng rủi ro. Một chỉ số có thể được phân loại khác nhau tùy mục đích sử dụng và định nghĩa của tổ chức.

**Câu 4.** Khi kiểm soát trọng yếu thất bại, có nên chờ đến kỳ báo cáo tiếp theo không?

Đáp án: **Không**. Cần xác minh, hạn chế tác động, chuyển cấp và kích hoạt quy trình xử lý phù hợp ngay theo mức độ và thời hạn đã quy định.

**Câu 5.** Vì sao cần xác định tổng thể trước khi lấy mẫu?

Đáp án gợi ý: Nếu tổng thể thiếu hoặc sai, mẫu sẽ không đại diện cho phạm vi cần đánh giá và kết luận có thể gây hiểu nhầm.

**Câu 6.** Điều kiện nào cần có trước khi đóng một vấn đề kiểm soát?

Đáp án gợi ý: Hành động đã được triển khai, nguyên nhân được xử lý, kiểm soát hoạt động lại, bằng chứng được xác minh và rủi ro còn lại được đánh giá.

---

Giám sát kiểm soát giúp tổ chức biết các biện pháp đã thiết kế có thực sự hoạt động trong điều kiện vận hành hay không. Khi kế hoạch giám sát gắn với mục tiêu, rủi ro, chỉ số, bằng chứng, ngưỡng và trách nhiệm xử lý, tổ chức có thể phát hiện suy giảm hiệu quả sớm, khắc phục sai lệch có căn cứ và cung cấp thông tin đáng tin cậy cho quyết định về rủi ro còn lại.
