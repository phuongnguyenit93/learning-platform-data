# Đo lường hiệu lực chương trình

## Mở đầu: làm sao biết chương trình an toàn thông tin đang có tác dụng?

Một tổ chức có thể ban hành chính sách an toàn thông tin, tổ chức đào tạo, mua công cụ giám sát và đóng nhiều yêu cầu khắc phục. Những hoạt động đó cho thấy chương trình đang được triển khai, nhưng chưa đủ để kết luận rủi ro đã giảm hoặc mục tiêu bảo vệ đã đạt được. Lãnh đạo cần biết các nguồn lực đang tạo ra kết quả gì, kiểm soát có vận hành đúng như dự kiến không và những rủi ro quan trọng nào vẫn nằm ngoài mức chấp nhận.

Hãy xét một doanh nghiệp có hệ thống bán hàng trực tuyến cần hoạt động liên tục. Bộ phận an toàn thông tin báo cáo rằng 95% máy chủ đã cài công cụ bảo vệ và 100% nhân viên đã hoàn thành khóa học. Đây là thông tin về mức độ triển khai. Tuy nhiên, lãnh đạo vẫn cần biết các máy chủ trọng yếu có được khôi phục trong thời gian cho phép không, các lỗ hổng nghiêm trọng có được xử lý đúng hạn không, tài khoản đặc quyền có được kiểm soát không và các sự cố có giảm tác động hay không. Nếu chưa có những thông tin đó, tổ chức chưa thể đánh giá đầy đủ hiệu lực của chương trình.

**Đo lường hiệu lực chương trình an toàn thông tin** là hoạt động xác định mục tiêu, thu thập và phân tích bằng chứng, so sánh kết quả với tiêu chí đã thống nhất, rồi sử dụng kết quả để điều chỉnh quyết định, nguồn lực và biện pháp kiểm soát. Đo lường cần kết nối mục tiêu governance với rủi ro thực tế và hoạt động quản lý hằng ngày.

Trong module **SECURITY_GOVERNANCE_RISK**, việc đo lường giúp tổ chức kiểm tra xem các quyết định về tài sản, khẩu vị rủi ro, đánh giá tác động và phương án ứng phó có tạo ra kết quả mong muốn hay không. Kết quả phải đủ rõ để người chịu trách nhiệm hành động và đủ tin cậy để hỗ trợ quyết định quản lý, giám sát và kiểm toán.

## 1. Hiệu lực chương trình nghĩa là gì?

Một chương trình an toàn thông tin thường gồm mục tiêu, chính sách, cơ cấu trách nhiệm, quy trình quản lý rủi ro, con người, công nghệ, kiểm soát, hoạt động giám sát và cơ chế cải tiến. Chương trình có hiệu lực khi những thành phần đó phối hợp để giảm rủi ro đến mức tổ chức đã xác định là có thể chấp nhận, đồng thời hỗ trợ hoạt động và nghĩa vụ của tổ chức.

Khi đánh giá hiệu lực, cần phân biệt bốn câu hỏi:

1. **Có làm đúng những gì đã cam kết không?** Chính sách đã được triển khai, trách nhiệm đã được giao, kiểm soát đã được thực hiện và hành động đã hoàn tất chưa?
2. **Kiểm soát có hoạt động như thiết kế không?** Kiểm soát có được thực hiện đầy đủ, đúng thời điểm, đúng phạm vi và có thể phát hiện hoặc ngăn chặn tình huống cần kiểm soát không?
3. **Rủi ro có thay đổi theo hướng mong muốn không?** Khả năng xảy ra, mức độ tác động, mức phơi nhiễm hoặc thời gian gián đoạn có giảm hay nằm trong ngưỡng đã phê duyệt không?
4. **Chương trình có hỗ trợ mục tiêu của tổ chức không?** Dịch vụ có duy trì được, dữ liệu có được bảo vệ phù hợp, nghĩa vụ có được đáp ứng và các quyết định có được đưa ra kịp thời không?

Không một chỉ số đơn lẻ nào trả lời được tất cả các câu hỏi. Tổ chức cần kết hợp dữ liệu về hoạt động, kiểm soát, rủi ro và kết quả kinh doanh để có bức tranh cân bằng.

### Đầu vào, hoạt động, đầu ra và kết quả

Một cách hữu ích để thiết kế phép đo là lần theo chuỗi tạo ra giá trị của chương trình:

| Tầng kết quả | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Đầu vào (input) | Nguồn lực được cấp | Ngân sách, nhân sự, giờ đào tạo, công cụ. |
| Hoạt động (activity) | Công việc được thực hiện | Đánh giá rủi ro, kiểm tra cấu hình, diễn tập khôi phục. |
| Đầu ra (output) | Sản phẩm trực tiếp của hoạt động | Báo cáo đánh giá, chính sách được ban hành, lỗ hổng được xử lý. |
| Kết quả (outcome) | Thay đổi về năng lực hoặc mức phơi nhiễm | Ít tài khoản đặc quyền không được kiểm soát hơn; khả năng khôi phục được cải thiện. |
| Tác động (impact) | Ảnh hưởng đến mục tiêu của tổ chức | Giảm tổn thất, duy trì dịch vụ trọng yếu và củng cố niềm tin. |

Ví dụ, số buổi diễn tập là một chỉ số hoạt động; tỷ lệ kịch bản đạt yêu cầu là kết quả gần; khả năng khôi phục dịch vụ trong giới hạn đã cam kết là kết quả có ý nghĩa đối với tổ chức. Đếm hoạt động dễ thực hiện nhưng không thể thay thế phép đo kết quả.

## 2. Phân biệt KPI, KRI và chỉ số kiểm soát

Các loại chỉ số khác nhau giúp trả lời những câu hỏi khác nhau. Tên gọi có thể được tổ chức quy ước khác nhau, vì vậy điều quan trọng là mô tả rõ mục đích, cách tính và quyết định mà chỉ số hỗ trợ.

| Loại chỉ số | Câu hỏi | Ví dụ |
| --- | --- | --- |
| KPI (Key Performance Indicator — chỉ số hiệu suất chính) | Hoạt động hoặc chương trình có đạt mục tiêu thực hiện đã đặt ra không? | Tỷ lệ hành động xử lý rủi ro hoàn thành đúng hạn. |
| KRI (Key Risk Indicator — chỉ số rủi ro chính) | Mức phơi nhiễm hoặc xu hướng rủi ro đang ở mức nào? | Số rủi ro nghiêm trọng vượt khẩu vị rủi ro; số lỗ hổng nghiêm trọng quá hạn trên tài sản trọng yếu. |
| KCI (Key Control Indicator — chỉ số kiểm soát chính) | Một kiểm soát cụ thể có được triển khai và vận hành đúng không? | Tỷ lệ tài khoản đặc quyền được bảo vệ bằng xác thực đa yếu tố. |

KPI có thể phản ánh tiến độ và chất lượng thực hiện. KRI tập trung vào nguy cơ ảnh hưởng đến mục tiêu. KCI quan sát tình trạng của một kiểm soát cụ thể. Một chỉ số có thể mang nhiều ý nghĩa tùy cách sử dụng, nhưng khi báo cáo cần xác định rõ nó đang đại diện cho điều gì.

Ví dụ, tỷ lệ máy chủ đã cài công cụ bảo vệ có thể là KCI về phạm vi triển khai. Chỉ số này không trực tiếp chứng minh công cụ phát hiện được mọi cuộc tấn công hoặc rủi ro tổng thể đã giảm. Để đánh giá hiệu lực, cần xem thêm mức bao phủ tài sản trọng yếu, chất lượng cảnh báo, thời gian xử lý, kết quả kiểm thử và tác động của sự cố.

### Chỉ số dẫn dắt và chỉ số kết quả

**Chỉ số dẫn dắt (leading indicator)** cung cấp tín hiệu sớm về khả năng một kết quả sẽ xảy ra. Ví dụ: tỷ lệ bản vá trọng yếu được triển khai trong thời hạn, tỷ lệ nhân viên có quyền đặc biệt được rà soát đúng kỳ hoặc tỷ lệ bài kiểm tra khôi phục đạt yêu cầu.

**Chỉ số kết quả (lagging indicator)** ghi nhận sự kiện hoặc tổn thất đã xảy ra. Ví dụ: số sự cố làm gián đoạn dịch vụ, tổng thời gian gián đoạn, số hồ sơ dữ liệu bị ảnh hưởng hoặc chi phí xử lý sự cố.

Chỉ số dẫn dắt giúp hành động trước khi tổn thất xảy ra nhưng đôi khi chỉ phản ánh một giả định. Chỉ số kết quả cho thấy tác động thực tế nhưng thường xuất hiện sau khi tổ chức đã chịu ảnh hưởng. Một hệ thống đo lường tốt kết hợp cả hai và giải thích mối liên hệ giữa chúng.

## 3. Bắt đầu từ mục tiêu governance

Không nên chọn chỉ số chỉ vì dữ liệu sẵn có. Trước tiên, tổ chức cần xác định mục tiêu nào quan trọng và quyết định nào sẽ được hỗ trợ bởi phép đo.

Một mục tiêu có thể được cụ thể hóa qua các bước:

1. Xác định mục tiêu hoạt động hoặc nghĩa vụ cần bảo vệ, chẳng hạn duy trì dịch vụ thanh toán hoặc bảo vệ dữ liệu khách hàng.
2. Xác định tài sản, quy trình và bên liên quan có ảnh hưởng đến mục tiêu.
3. Nhận diện tình huống rủi ro và hậu quả nếu mục tiêu không đạt.
4. Xác định khẩu vị rủi ro, ngưỡng cảnh báo và thẩm quyền ra quyết định.
5. Chọn kết quả mong muốn và kiểm soát cần theo dõi.
6. Định nghĩa chỉ số, nguồn dữ liệu, người sở hữu, tần suất và hành động khi kết quả lệch ngưỡng.

Mục tiêu nên cụ thể, có thể đo lường, phù hợp nguồn lực, gắn với trách nhiệm và có thời hạn xem xét. Chẳng hạn, mục tiêu “tăng cường khả năng khôi phục” còn mơ hồ. Một mục tiêu rõ hơn có thể là: “Các hệ thống trọng yếu phải có kịch bản khôi phục đã được kiểm thử và đạt yêu cầu thời gian khôi phục, điểm khôi phục dữ liệu theo mức độ quan trọng đã phê duyệt trong chu kỳ đánh giá.”

Mục tiêu cần phản ánh khẩu vị rủi ro. Tổ chức có thể chấp nhận thời gian gián đoạn dài hơn đối với hệ thống thử nghiệm, nhưng yêu cầu nghiêm ngặt hơn đối với hệ thống phục vụ giao dịch hoặc dữ liệu nhạy cảm. Vì vậy, không nên áp dụng một ngưỡng giống nhau cho mọi tài sản.

### Liên kết mục tiêu, rủi ro và phép đo

Ví dụ với mục tiêu duy trì dịch vụ trực tuyến:

| Thành phần | Nội dung |
| --- | --- |
| Mục tiêu tổ chức | Duy trì dịch vụ trực tuyến trọng yếu trong giới hạn gián đoạn được phê duyệt. |
| Tài sản và quy trình | Hệ thống ứng dụng, cơ sở dữ liệu, hạ tầng mạng, quy trình sao lưu và khôi phục. |
| Tình huống rủi ro | Mã độc hoặc lỗi vận hành làm gián đoạn hệ thống và ảnh hưởng dữ liệu. |
| Kết quả mong muốn | Dịch vụ được khôi phục trong thời gian và với mức mất dữ liệu cho phép. |
| Kiểm soát chính | Sao lưu, phân tách bản sao, giám sát, quản lý thay đổi và diễn tập khôi phục. |
| Phép đo | Tỷ lệ kiểm thử khôi phục đạt cả yêu cầu thời gian và tính toàn vẹn dữ liệu; thời gian khôi phục thực tế; số phát hiện quá hạn. |
| Quyết định được hỗ trợ | Ưu tiên đầu tư, chấp nhận rủi ro còn lại, yêu cầu khắc phục hoặc thay đổi phương án dự phòng. |

Chuỗi liên kết này giúp lãnh đạo hiểu vì sao một chỉ số được theo dõi và kết quả xấu sẽ ảnh hưởng đến quyết định nào.

## 4. Thiết kế một chỉ số có thể sử dụng

Mỗi chỉ số cần có định nghĩa thống nhất để các bộ phận tính và diễn giải theo cùng một cách. Một thẻ chỉ số nên có các trường sau:

| Trường | Nội dung cần xác định |
| --- | --- |
| Tên và mục đích | Chỉ số đo điều gì và hỗ trợ quyết định nào? |
| Phạm vi | Tài sản, đơn vị, hệ thống, nhà cung cấp hoặc nhóm người dùng nào nằm trong phép đo? |
| Định nghĩa | Điều kiện nào được tính là đạt, không đạt, quá hạn hoặc ngoại lệ? |
| Công thức | Tử số, mẫu số, đơn vị đo và cách xử lý dữ liệu thiếu. |
| Nguồn dữ liệu | Hệ thống, hồ sơ, nhật ký, khảo sát hoặc kết quả kiểm tra nào cung cấp dữ liệu? |
| Chủ sở hữu dữ liệu | Ai chịu trách nhiệm về tính đầy đủ và chính xác của dữ liệu? |
| Chủ sở hữu chỉ số | Ai phân tích, giải thích và đề xuất hành động? |
| Đường cơ sở (baseline) | Giá trị tại thời điểm bắt đầu hoặc giai đoạn tham chiếu là bao nhiêu? |
| Mục tiêu và ngưỡng | Kết quả mong muốn, ngưỡng cảnh báo và ngưỡng cần báo cáo cấp cao là gì? |
| Tần suất | Thu thập, xác nhận và báo cáo theo ngày, tuần, tháng hay quý? |
| Hành động | Ai cần làm gì khi chỉ số lệch mục tiêu hoặc vượt ngưỡng? |

### Công thức và ví dụ tính

**Tỷ lệ tài khoản đặc quyền được bảo vệ bằng xác thực đa yếu tố:**

\[
\text{Tỷ lệ} =
\frac{\text{Số tài khoản đặc quyền đang hoạt động có MFA}}
{\text{Tổng số tài khoản đặc quyền đang hoạt động thuộc phạm vi}}
\times 100\%
\]

Giả sử có 180 tài khoản đặc quyền đang hoạt động và 171 tài khoản đã bật MFA. Tỷ lệ là \(171/180 \times 100\% = 95\%\). Con số 95% cho biết còn 9 tài khoản chưa được bảo vệ theo tiêu chí này. Tổ chức cần xác định các tài khoản đó thuộc hệ thống nào, có ngoại lệ được phê duyệt không và ai chịu trách nhiệm khắc phục.

**Tỷ lệ hành động xử lý rủi ro hoàn thành đúng hạn:**

\[
\text{Tỷ lệ đúng hạn} =
\frac{\text{Số hành động đến hạn đã hoàn thành và được xác nhận đúng hạn}}
{\text{Tổng số hành động đến hạn trong kỳ}}
\times 100\%
\]

Nếu 36 trong 45 hành động đến hạn đã hoàn thành và được xác nhận đúng hạn, tỷ lệ là 80%. Không nên đưa hành động chưa đến hạn vào mẫu số hoặc coi việc chuyển trạng thái sang “hoàn tất” là đủ nếu chưa có xác nhận kết quả.

**Tỷ lệ kiểm thử khôi phục đạt yêu cầu:**

\[
\text{Tỷ lệ đạt} =
\frac{\text{Số lần kiểm thử đạt cả RTO, RPO và tiêu chí toàn vẹn dữ liệu}}
{\text{Tổng số lần kiểm thử hoàn tất trong phạm vi}}
\times 100\%
\]

RTO (Recovery Time Objective) là mục tiêu thời gian khôi phục; RPO (Recovery Point Objective) là mục tiêu điểm khôi phục dữ liệu. Một lần khôi phục chỉ được tính là đạt khi thỏa tất cả tiêu chí đã xác định trước. Nếu chỉ đạt thời gian nhưng dữ liệu bị thiếu hoặc sai lệch, phép thử không đạt mục tiêu đầy đủ.

**Tỷ lệ kiểm soát vận hành hiệu quả trong mẫu kiểm tra:**

\[
\text{Tỷ lệ mẫu đạt} =
\frac{\text{Số mẫu đáp ứng đầy đủ tiêu chí kiểm soát}}
{\text{Tổng số mẫu được kiểm tra}}
\times 100\%
\]

Chỉ số này phản ánh kết quả của mẫu kiểm tra, không tự động đại diện cho toàn bộ quần thể. Báo cáo phải nêu phương pháp chọn mẫu, phạm vi, kỳ kiểm tra và hạn chế có thể ảnh hưởng đến kết luận.

### Chọn đường cơ sở, mục tiêu và ngưỡng

Đường cơ sở cho biết trạng thái ban đầu để so sánh xu hướng. Mục tiêu mô tả kết quả tổ chức muốn đạt trong một khoảng thời gian. Ngưỡng cảnh báo hoặc ngưỡng báo cáo quy định khi nào cần điều tra, khắc phục hoặc nâng cấp quyết định.

Ba khái niệm này không nên bị gộp làm một. Ví dụ, đường cơ sở của tỷ lệ rà soát quyền truy cập đúng hạn có thể là 72%; mục tiêu quý tới là 90%; ngưỡng cảnh báo là dưới 85%. Nếu kết quả chỉ đạt 82%, người phụ trách cần tìm nguyên nhân và lập hành động. Nếu kết quả tiếp tục giảm hoặc liên quan đến tài khoản có quyền truy cập dữ liệu đặc biệt nhạy cảm, vấn đề có thể cần được báo cáo cấp cao theo cơ chế đã thống nhất.

Ngưỡng cần dựa trên mức rủi ro, nghĩa vụ và khả năng thực hiện. Với một số rủi ro có tác động rất lớn, tổ chức có thể đặt yêu cầu không chấp nhận ngoại lệ. Với chỉ số khác, mục tiêu có thể được cải thiện theo từng giai đoạn. Mọi ngưỡng phải có người phê duyệt và được xem xét khi bối cảnh thay đổi.

## 5. Bộ chỉ số tham khảo cho chương trình GRC

Không có bộ chỉ số cố định phù hợp với mọi tổ chức. Danh sách sau là gợi ý để lựa chọn theo tài sản, rủi ro, nghĩa vụ và mục tiêu cụ thể.

| Mục tiêu | Chỉ số gợi ý | Cách diễn giải |
| --- | --- | --- |
| Hiểu phạm vi tài sản | Tỷ lệ tài sản trọng yếu có chủ sở hữu và phân loại còn hiệu lực | Cho biết tổ chức có xác định được người chịu trách nhiệm và yêu cầu bảo vệ hay không. |
| Quản lý rủi ro | Tỷ lệ rủi ro trọng yếu có chủ sở hữu, phương án xử lý và thời hạn | Cho biết các rủi ro cần ưu tiên đã có kế hoạch và người chịu trách nhiệm chưa. |
| Giữ rủi ro trong khẩu vị | Số rủi ro vượt ngưỡng chưa có quyết định hoặc hành động được phê duyệt | Là tín hiệu cần xem xét và nâng cấp báo cáo. |
| Thực hiện chính sách | Tỷ lệ ngoại lệ chính sách còn hiệu lực có phê duyệt và ngày rà soát | Giúp phát hiện ngoại lệ hết hạn hoặc thiếu người chịu trách nhiệm. |
| Bảo vệ danh tính | Tỷ lệ tài khoản đặc quyền được rà soát đúng kỳ và có MFA | Phản ánh một phần hiệu lực của quản lý truy cập. |
| Quản lý điểm yếu | Tỷ lệ lỗ hổng nghiêm trọng trên tài sản trọng yếu được xử lý trong thời hạn | Cần phân tích theo mức độ nghiêm trọng, khả năng khai thác và mức phơi nhiễm. |
| Duy trì dịch vụ | Tỷ lệ kiểm thử khôi phục đạt yêu cầu và thời gian khôi phục thực tế | Cho biết năng lực phục hồi so với mục tiêu đã phê duyệt. |
| Nâng cao nhận thức | Tỷ lệ nhân viên báo cáo email đáng ngờ trong diễn tập và tỷ lệ hành vi rủi ro lặp lại | Cần diễn giải cùng thiết kế diễn tập, nhóm đối tượng và xu hướng theo thời gian. |
| Quản lý sự cố | Thời gian phát hiện, thời gian khống chế và mức tác động của sự cố | Giúp đánh giá năng lực ứng phó và ảnh hưởng thực tế. |
| Cải tiến chương trình | Tỷ lệ phát hiện kiểm toán được khắc phục và xác nhận hiệu lực đúng hạn | Cho biết tổ chức xử lý nguyên nhân và duy trì kết quả đến đâu. |

Một bộ chỉ số cân bằng thường có cả chỉ số về quản trị, kiểm soát, rủi ro và kết quả. Không cần thu thập thật nhiều chỉ số. Nên ưu tiên số lượng vừa đủ để lãnh đạo hiểu tình hình, nhận ra xu hướng và đưa ra hành động.

## 6. Đánh giá hiệu lực kiểm soát và chương trình

Một kiểm soát có thể được thiết kế đúng nhưng vận hành không đều; cũng có thể vận hành đầy đủ nhưng không xử lý được tình huống rủi ro mà nó được tạo ra để kiểm soát. Vì vậy, cần xem xét ít nhất hai khía cạnh:

- **Hiệu lực thiết kế (design effectiveness):** nếu được triển khai như mô tả, kiểm soát có đủ khả năng xử lý nguyên nhân hoặc giảm tác động của rủi ro không?
- **Hiệu lực vận hành (operating effectiveness):** trong giai đoạn được đánh giá, kiểm soát có được thực hiện nhất quán, bởi đúng người, đúng thời điểm và có bằng chứng phù hợp không?

Ví dụ, quy trình rà soát quyền truy cập quy định quản lý hệ thống phải phê duyệt danh sách quyền mỗi quý. Thiết kế cần bảo đảm danh sách đầy đủ, người phê duyệt có hiểu biết về nhiệm vụ, quyền không còn cần thiết được thu hồi và quyết định được lưu bằng chứng. Khi kiểm tra vận hành, người đánh giá chọn mẫu các kỳ rà soát, đối chiếu danh sách với hệ thống, xem bằng chứng phê duyệt và kiểm tra việc thu hồi quyền. Chỉ có biên bản họp mà không có bằng chứng quyền đã được xử lý thì chưa đủ chứng minh kiểm soát hoạt động hiệu quả.

Đánh giá chương trình cần tổng hợp nhiều kiểm soát và rủi ro. Một kiểm soát đạt yêu cầu không bảo đảm rủi ro tổng thể đã được xử lý, vì có thể còn kiểm soát khác yếu, tài sản ngoài phạm vi hoặc mối đe dọa mới. Tổ chức cần kết hợp kết quả kiểm tra kiểm soát với sổ đăng ký rủi ro, sự cố, thay đổi bối cảnh và mức độ đạt mục tiêu.

### Phương pháp thu thập bằng chứng

Tùy loại chỉ số, tổ chức có thể sử dụng:

- Trích xuất dữ liệu từ hệ thống quản lý tài sản, danh tính, lỗ hổng, sự cố hoặc thay đổi.
- Nhật ký hệ thống và báo cáo cấu hình để xác nhận trạng thái kiểm soát.
- Hồ sơ phê duyệt, biên bản rà soát, kế hoạch xử lý và hồ sơ ngoại lệ.
- Kiểm tra mẫu, quan sát quy trình và phỏng vấn người thực hiện.
- Diễn tập, kiểm thử khôi phục hoặc mô phỏng tình huống.
- Kết quả kiểm toán, đánh giá độc lập và xác nhận khắc phục.

Nguồn dữ liệu tự động có thể tăng tốc độ thu thập nhưng vẫn cần kiểm tra phạm vi, cấu hình và tính đầy đủ. Dữ liệu do con người nhập cần có quy tắc xác nhận, dấu thời gian và người chịu trách nhiệm. Khi nhiều hệ thống sử dụng cách định danh tài sản khác nhau, cần chuẩn hóa để tránh đếm thiếu hoặc đếm trùng.

## 7. Chất lượng dữ liệu và giới hạn của phép đo

Một chỉ số chính xác về mặt số học vẫn có thể dẫn đến kết luận sai nếu dữ liệu đầu vào không đầy đủ hoặc định nghĩa không thống nhất. Trước khi sử dụng kết quả, cần xem xét:

**Tính đầy đủ:** mẫu số có bao gồm tất cả tài sản hoặc trường hợp thuộc phạm vi không? Tài sản chưa được phát hiện có làm tỷ lệ trông tốt hơn thực tế không?

**Tính chính xác:** dữ liệu có phản ánh trạng thái thật tại thời điểm đo không? Trạng thái “đã vá” có được xác minh trên hệ thống hay chỉ dựa trên cập nhật thủ công?

**Tính nhất quán:** các đơn vị có dùng cùng định nghĩa, đơn vị đo và kỳ báo cáo không?

**Tính kịp thời:** dữ liệu có đủ mới để hỗ trợ quyết định không? Báo cáo hàng tháng có thể quá chậm đối với rủi ro thay đổi theo giờ.

**Khả năng truy xuất:** có thể xác định nguồn, người cung cấp, thời điểm và cách biến đổi dữ liệu không?

**Tính phù hợp:** chỉ số có đo đúng vấn đề cần quyết định không, hay chỉ đo điều dễ thu thập?

Các tỷ lệ phần trăm có thể che khuất mức độ nghiêm trọng. Chẳng hạn, 99% tài khoản đã được rà soát nghe có vẻ tốt, nhưng 1% còn lại có thể là tài khoản quản trị của hệ thống trọng yếu. Vì vậy, báo cáo nên nêu cả tỷ lệ và số lượng tuyệt đối, đồng thời phân nhóm theo mức độ quan trọng.

Chỉ số tổng hợp cũng có thể che giấu điểm yếu. Một điểm trung bình cao không nên bù trừ cho một rủi ro nghiêm trọng vượt khẩu vị. Những vấn đề có tác động lớn cần được trình bày riêng và nâng cấp theo thẩm quyền.

Tổ chức cần tránh hành vi tối ưu hóa chỉ số bằng cách làm sai lệch mục tiêu. Ví dụ, nếu chỉ đo số lượng lỗ hổng đã đóng, nhóm vận hành có thể ưu tiên các lỗ hổng dễ xử lý để đạt số lượng, trong khi lỗ hổng nghiêm trọng vẫn tồn tại. Cần kết hợp chỉ số về mức độ nghiêm trọng, thời hạn, phạm vi tài sản và xác nhận hiệu quả sau khắc phục.

## 8. Phân tích xu hướng và tìm nguyên nhân

Một giá trị tại một thời điểm chỉ cho biết trạng thái tại thời điểm đó. Để hiểu chương trình có tiến bộ hay không, cần theo dõi xu hướng qua nhiều kỳ và xem xét các yếu tố làm thay đổi kết quả.

Khi một chỉ số xấu đi, có thể đặt các câu hỏi:

1. Phạm vi tài sản hoặc mẫu số có thay đổi không?
2. Có sự cố, thay đổi hệ thống, nhà cung cấp hoặc quy trình mới không?
3. Nguyên nhân nằm ở thiết kế kiểm soát, nguồn lực, kỹ năng, công cụ hay trách nhiệm?
4. Kết quả xấu có tập trung ở một đơn vị, loại tài sản hoặc nhóm người dùng không?
5. Rủi ro đã tăng thực sự hay chỉ do dữ liệu được thu thập đầy đủ hơn?
6. Biện pháp nào có thể xử lý nguyên nhân và ai có thẩm quyền phê duyệt?

Ví dụ, số lỗ hổng nghiêm trọng được ghi nhận tăng gấp đôi. Điều này có thể phản ánh mức phơi nhiễm tăng, nhưng cũng có thể do tổ chức vừa mở rộng phạm vi quét và phát hiện các tài sản trước đây chưa được kiểm kê. Báo cáo cần giải thích thay đổi phạm vi và kết hợp với số lỗ hổng trên từng nhóm tài sản, thời gian tồn tại và mức độ xử lý để đưa ra kết luận hợp lý.

Không nên suy diễn quan hệ nhân quả chỉ từ hai chỉ số cùng tăng hoặc giảm. Nếu số sự cố giảm sau một chương trình đào tạo, cần xem xét các yếu tố khác như thay đổi cách ghi nhận, mức độ giám sát hoặc môi trường đe dọa trước khi kết luận đào tạo là nguyên nhân duy nhất.

## 9. Báo cáo kết quả cho đúng cấp quản trị

Thông tin cần được trình bày theo nhu cầu của người ra quyết định. Lãnh đạo cấp cao thường cần biết mục tiêu nào đang đạt hoặc lệch, rủi ro trọng yếu nào cần quyết định, tác động đến hoạt động và nguồn lực nào cần bổ sung. Nhóm chuyên môn cần dữ liệu chi tiết hơn để xác định nguyên nhân và thực hiện hành động.

Một báo cáo quản trị có thể gồm:

1. **Mục tiêu và phạm vi:** chương trình hoặc nhóm tài sản nào đang được đánh giá, trong kỳ nào.
2. **Kết quả chính:** chỉ số so với đường cơ sở, mục tiêu, ngưỡng và kỳ trước.
3. **Rủi ro trọng yếu:** vấn đề vượt khẩu vị, xu hướng đáng chú ý và tác động tiềm tàng.
4. **Nguyên nhân và bằng chứng:** lý do kết quả thay đổi, mức độ tin cậy và giới hạn dữ liệu.
5. **Hành động và trách nhiệm:** việc cần làm, chủ sở hữu, thời hạn và nguồn lực.
6. **Quyết định cần lãnh đạo:** chấp nhận rủi ro, thay đổi ưu tiên, cấp ngân sách hoặc nâng cấp vấn đề.

### Ví dụ bảng điểm quản trị

Các giá trị sau chỉ nhằm minh họa cách trình bày, không phải ngưỡng chuẩn áp dụng cho mọi tổ chức.

| Mục tiêu | Chỉ số | Đường cơ sở | Kết quả kỳ này | Mục tiêu | Nhận định và hành động |
| --- | --- | ---: | ---: | ---: | --- |
| Kiểm soát quyền đặc quyền | Tài khoản đặc quyền có MFA | 88% | 95% | 100% | Còn 9 tài khoản chưa đạt; chủ sở hữu hệ thống phải xử lý hoặc trình ngoại lệ có thời hạn. |
| Xử lý rủi ro | Hành động đến hạn hoàn thành đúng hạn | 70% | 80% | 90% | Cải thiện nhưng còn chậm; phân tích các hành động quá hạn có tác động cao. |
| Phục hồi dịch vụ | Kiểm thử khôi phục đạt cả RTO và RPO | 60% | 75% | 90% | Hai hệ thống trọng yếu chưa đạt; cần kế hoạch khắc phục và quyết định về rủi ro còn lại. |
| Tuân thủ chính sách | Ngoại lệ còn hiệu lực có người phê duyệt và ngày rà soát | 92% | 89% | 100% | Kết quả giảm; rà soát ngoại lệ hết hạn và xác định người chịu trách nhiệm. |

Một bảng điểm không nên chỉ tô màu trạng thái. Mỗi dòng cần giúp người đọc hiểu kết quả có ý nghĩa gì, mức rủi ro ra sao và hành động tiếp theo thuộc về ai. Nếu chỉ số đạt mục tiêu nhưng rủi ro vẫn cao, báo cáo phải nêu rõ điểm chưa được phản ánh bởi chỉ số.

## 10. Sử dụng kết quả để cải tiến chương trình

Đo lường chỉ tạo ra giá trị khi dẫn đến quyết định và hành động. Chu trình cải tiến có thể thực hiện như sau:

1. Thu thập và xác nhận dữ liệu theo định nghĩa đã phê duyệt.
2. So sánh kết quả với đường cơ sở, mục tiêu, ngưỡng và khẩu vị rủi ro.
3. Phân tích nguyên nhân của sai lệch và tác động đến tài sản, quy trình hoặc nghĩa vụ.
4. Đề xuất hành động: điều chỉnh kiểm soát, quy trình, chính sách, nguồn lực hoặc cách phân công.
5. Giao người chịu trách nhiệm, thời hạn, nguồn lực và tiêu chí hoàn tất.
6. Xác nhận hành động đã được triển khai và kiểm tra xem kết quả có cải thiện hay không.
7. Cập nhật báo cáo, sổ đăng ký rủi ro và hồ sơ bằng chứng.

Khi hành động khắc phục không đạt kết quả, cần xem xét lại giả định hoặc thiết kế kiểm soát. Nếu rủi ro còn lại vượt khẩu vị, vấn đề phải được chuyển đến cấp có thẩm quyền để quyết định phương án tiếp theo. Không nên tự động coi rủi ro đã được chấp nhận chỉ vì kế hoạch khắc phục đã được lập.

Tần suất đo lường phải phù hợp với tốc độ thay đổi của rủi ro. Chỉ số về cảnh báo hoặc lỗ hổng có thể cần theo dõi thường xuyên; việc rà soát chính sách và mục tiêu có thể theo quý hoặc theo năm; một sự cố nghiêm trọng có thể kích hoạt đánh giá ngay lập tức. Lịch đo lường cần được quy định và điều chỉnh theo bối cảnh.

## 11. Tình huống thực tế: đánh giá khả năng khôi phục hệ thống trọng yếu

Một doanh nghiệp phụ thuộc vào hệ thống xử lý đơn hàng trực tuyến. Lãnh đạo đã phê duyệt yêu cầu dịch vụ phải được khôi phục trong vòng bốn giờ và dữ liệu mất tối đa trong phạm vi 30 phút. Bộ phận công nghệ có sao lưu định kỳ và quy trình khôi phục, nhưng tổ chức chưa biết khả năng thực tế có đáp ứng mục tiêu hay không.

**Bước 1 — Xác định mục tiêu và phạm vi.** Chủ sở hữu dịch vụ xác nhận hệ thống, cơ sở dữ liệu và phụ thuộc cần thiết. RTO là bốn giờ; RPO là 30 phút theo quyết định đã phê duyệt.

**Bước 2 — Chọn phép đo.** Nhóm thống nhất đo tỷ lệ lần kiểm thử đạt cả RTO, RPO và tính toàn vẹn dữ liệu; thời gian khôi phục thực tế; khoảng cách giữa thời điểm sao lưu và điểm dữ liệu khôi phục; cùng số phát hiện chưa khắc phục.

**Bước 3 — Thiết lập bằng chứng.** Mỗi lần kiểm thử lưu kế hoạch, thời điểm bắt đầu và kết thúc, nguồn bản sao lưu, kết quả đối chiếu dữ liệu, người thực hiện và người xác nhận. Phạm vi kiểm thử phải phản ánh các thành phần phụ thuộc của dịch vụ.

**Bước 4 — Đánh giá kết quả.** Trong bốn lần kiểm thử, ba lần đạt đầy đủ yêu cầu. Tỷ lệ đạt là 75%. Lần còn lại mất sáu giờ để khôi phục và dữ liệu bị lùi 50 phút, do đó không đạt cả RTO lẫn RPO.

**Bước 5 — Phân tích nguyên nhân và rủi ro.** Nhóm phát hiện quy trình khôi phục phụ thuộc vào một tài khoản quản trị dùng chung và một bước xác minh dữ liệu thủ công kéo dài. Hai điểm này làm tăng thời gian phục hồi và giảm khả năng truy xuất trách nhiệm.

**Bước 6 — Quyết định và hành động.** Chủ sở hữu rủi ro đề xuất tách tài khoản quản trị, tự động hóa bước kiểm tra dữ liệu và diễn tập lại. Lãnh đạo xem xét ngân sách và mức rủi ro còn lại trong thời gian chờ khắc phục.

**Bước 7 — Xác nhận cải thiện.** Sau khi triển khai, tổ chức thực hiện kiểm thử lại. Chỉ khi kết quả đạt yêu cầu và bằng chứng được xác nhận, hành động mới được đóng. Nếu vẫn không đạt, rủi ro cần được đánh giá và trình quyết định tiếp.

Qua tình huống này, số lượng bản sao lưu hoặc số lần diễn tập không phải bằng chứng đầy đủ về khả năng phục hồi. Phép đo có ý nghĩa là kết quả khôi phục so với yêu cầu đã phê duyệt, kèm theo bằng chứng và hành động xử lý sai lệch.

## 12. Bằng chứng và khả năng kiểm toán

Để kết quả đo lường có thể được kiểm tra, tổ chức nên lưu giữ:

- Mục tiêu, phạm vi và tiêu chí đo lường đã được phê duyệt.
- Từ điển chỉ số, công thức, định nghĩa và lịch sử thay đổi.
- Nguồn dữ liệu, truy vấn hoặc báo cáo trích xuất, thời điểm thu thập và người xác nhận.
- Kết quả kiểm tra mẫu, biên bản thử nghiệm và tài liệu phân tích.
- Báo cáo xu hướng, giải thích sai lệch và quyết định quản lý.
- Kế hoạch hành động, người phụ trách, thời hạn và bằng chứng xác nhận hoàn tất.
- Hồ sơ chấp nhận rủi ro còn lại và phê duyệt theo thẩm quyền.

Bằng chứng cần có nguồn gốc rõ ràng, được bảo vệ khỏi sửa đổi trái phép, giới hạn quyền truy cập và lưu giữ theo quy định của tổ chức. Nếu công thức hoặc phạm vi chỉ số thay đổi, cần ghi nhận phiên bản và giải thích để người đọc hiểu việc so sánh giữa các kỳ có còn hợp lệ hay không.

Kiểm toán viên hoặc người đánh giá độc lập có thể truy ngược từ kết luận trên báo cáo đến chỉ số, dữ liệu nguồn, cách tính, mẫu kiểm tra và quyết định xử lý. Khả năng truy xuất này giúp phân biệt kết quả được xác nhận với nhận định chưa có đủ bằng chứng.

## 13. Những sai lầm thường gặp khi đo lường

- **Đếm hoạt động rồi kết luận chương trình hiệu quả.** Số buổi đào tạo, số chính sách hoặc số công cụ không tự chứng minh rủi ro đã giảm.
- **Chọn chỉ số vì dữ liệu dễ lấy.** Chỉ số cần bắt đầu từ mục tiêu và quyết định cần hỗ trợ; nếu không, tổ chức có thể đo rất nhiều nhưng không hiểu điều quan trọng.
- **Không xác định phạm vi và mẫu số.** Tỷ lệ có thể đẹp hơn thực tế khi bỏ sót tài sản hoặc trường hợp chưa được kiểm kê.
- **Chỉ báo cáo giá trị trung bình.** Giá trị trung bình có thể che khuất nhóm tài sản hoặc rủi ro nghiêm trọng; cần phân nhóm và nêu các trường hợp vượt ngưỡng.
- **Không phân biệt triển khai với hiệu lực.** Một kiểm soát đã bật có thể chưa được cấu hình đúng hoặc chưa được vận hành nhất quán.
- **Đặt mục tiêu thiếu căn cứ.** Mục tiêu cần liên hệ với khẩu vị rủi ro, nghĩa vụ, năng lực và tác động nếu không đạt.
- **Thay đổi công thức mà không lưu phiên bản.** Kết quả giữa các kỳ có thể không còn so sánh được.
- **Không giao chủ sở hữu hành động.** Báo cáo sai lệch mà không có người phụ trách và thời hạn sẽ khó tạo ra cải thiện.
- **Tạo động cơ làm đẹp chỉ số.** Khi chỉ thưởng cho một con số, người thực hiện có thể tối ưu số liệu thay vì giảm rủi ro thật.
- **Coi chỉ số đạt mục tiêu là bảo đảm tuyệt đối.** Chỉ số chỉ phản ánh phạm vi và giả định đã thiết kế; tổ chức vẫn cần xem xét thay đổi bối cảnh, sự cố và rủi ro mới.

## 14. Tự kiểm tra hệ thống đo lường

Khi đánh giá hệ thống đo lường của một chương trình an toàn thông tin, hãy thử trả lời:

1. Mỗi chỉ số có liên kết với mục tiêu tổ chức, tài sản và rủi ro cụ thể không?
2. Có phân biệt chỉ số hoạt động, chỉ số hiệu suất, chỉ số kiểm soát và chỉ số rủi ro không?
3. Công thức, phạm vi, mẫu số, nguồn dữ liệu và người chịu trách nhiệm đã được xác định chưa?
4. Đường cơ sở, mục tiêu, ngưỡng cảnh báo và thẩm quyền phê duyệt có rõ ràng không?
5. Dữ liệu có đầy đủ, chính xác, kịp thời và truy xuất được không?
6. Kết quả có được phân tích theo mức độ quan trọng và xu hướng qua nhiều kỳ không?
7. Sai lệch có dẫn đến hành động, chủ sở hữu, thời hạn và xác nhận hiệu lực không?
8. Lãnh đạo có nhận được thông tin đủ rõ để quyết định về nguồn lực và rủi ro còn lại không?

Nếu câu trả lời chưa rõ, tổ chức nên cải thiện định nghĩa, nguồn dữ liệu hoặc cơ chế trách nhiệm trước khi sử dụng chỉ số đó làm căn cứ quyết định quan trọng.

## Kết luận

Đo lường hiệu lực chương trình giúp tổ chức xác định các chính sách, vai trò, quy trình và kiểm soát có tạo ra kết quả bảo vệ như mong muốn hay không. Một hệ thống đo lường có giá trị bắt đầu từ mục tiêu governance và khẩu vị rủi ro, sử dụng chỉ số phù hợp, dữ liệu có thể kiểm chứng và ngưỡng hành động rõ ràng.

Khi kết quả được phân tích, báo cáo đúng cấp và gắn với trách nhiệm khắc phục, lãnh đạo có thể ưu tiên nguồn lực, điều chỉnh chương trình và quyết định về rủi ro còn lại dựa trên bằng chứng. Đó là cách biến hoạt động giám sát thành một phần thực chất của quản trị an toàn thông tin.
