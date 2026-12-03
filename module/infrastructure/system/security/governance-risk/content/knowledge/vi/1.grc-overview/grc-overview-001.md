# Security governance là gì

## Mở đầu: an toàn thông tin cần được định hướng và giám sát

Một tổ chức có thể mua công cụ bảo vệ hiện đại, thuê chuyên gia giỏi và triển khai nhiều quy trình kỹ thuật nhưng vẫn gặp rủi ro nghiêm trọng nếu không ai quyết định thông tin nào cần được bảo vệ ưu tiên, mức rủi ro nào có thể chấp nhận, ai chịu trách nhiệm khi có ngoại lệ và lãnh đạo sẽ theo dõi kết quả bằng cách nào.

Ví dụ, một doanh nghiệp lưu dữ liệu khách hàng trên nền tảng đám mây. Bộ phận kinh doanh muốn mở quyền truy cập cho đối tác để rút ngắn thời gian xử lý đơn hàng. Bộ phận công nghệ thông tin lo ngại dữ liệu bị chia sẻ quá rộng. Bộ phận pháp chế cần xác định nghĩa vụ bảo vệ dữ liệu. Nếu mỗi bộ phận tự quyết theo mục tiêu riêng, tổ chức có thể vừa làm chậm hoạt động kinh doanh vừa để lộ dữ liệu. Tổ chức cần một cơ chế xác định mục tiêu chung, quyền quyết định, trách nhiệm và cách giám sát.

Đó là vai trò của **security governance (quản trị an toàn thông tin)**. Quản trị giúp lãnh đạo định hướng cách tổ chức bảo vệ thông tin, phân định trách nhiệm, đưa ra quyết định về rủi ro và kiểm tra xem các quyết định đó có được thực hiện hiệu quả hay không.

Trong module **SECURITY_GOVERNANCE_RISK**, nội dung này đặt nền tảng cho việc nhận diện tài sản, xác định khẩu vị rủi ro, đánh giá tác động, lựa chọn biện pháp ứng phó và theo dõi rủi ro còn lại. Những hoạt động đó cần gắn với chính sách, trách nhiệm rõ ràng và bằng chứng đủ tin cậy để hỗ trợ quyết định quản lý và kiểm toán.

## 1. Khái niệm security governance

Security governance là hệ thống các nguyên tắc, cơ cấu, vai trò, quyền quyết định, chính sách và hoạt động giám sát mà tổ chức sử dụng để định hướng và kiểm soát an toàn thông tin.

Hệ thống này giúp tổ chức trả lời những câu hỏi căn bản:

- **Mục tiêu nào cần đạt?** An toàn thông tin phải hỗ trợ sứ mệnh, dịch vụ, khách hàng và chiến lược của tổ chức như thế nào?
- **Điều gì cần được bảo vệ?** Tài sản thông tin, hệ thống, quy trình và quan hệ với bên thứ ba nào quan trọng đối với hoạt động?
- **Mức rủi ro nào có thể chấp nhận?** Tổ chức sẵn sàng chịu mức gián đoạn, tổn thất tài chính, ảnh hưởng danh tiếng hoặc tác động pháp lý đến đâu?
- **Ai có quyền và trách nhiệm?** Ai phê duyệt chính sách, ai sở hữu rủi ro, ai triển khai biện pháp và ai giám sát độc lập?
- **Làm sao biết việc bảo vệ có hiệu quả?** Lãnh đạo cần nhận báo cáo, chỉ số, kết quả đánh giá và bằng chứng nào để điều chỉnh quyết định?

Quản trị an toàn thông tin không phải một cuộc họp hay một tài liệu chính sách riêng lẻ. Đó là cách tổ chức thiết lập định hướng, giao trách nhiệm, ra quyết định và giám sát xuyên suốt hoạt động.

### Quản trị, quản lý và vận hành khác nhau như thế nào?

Ba lớp hoạt động có liên hệ chặt chẽ nhưng trả lời những câu hỏi khác nhau:

| Lớp hoạt động | Câu hỏi chính | Ví dụ |
| --- | --- | --- |
| Quản trị (governance) | Tổ chức cần đạt kết quả gì, chấp nhận rủi ro nào và ai chịu trách nhiệm giải trình? | Lãnh đạo phê duyệt khẩu vị rủi ro, chính sách an toàn thông tin và cơ chế báo cáo. |
| Quản lý (management) | Làm thế nào chuyển định hướng thành chương trình, ngân sách và kế hoạch? | CISO cùng các bộ phận lập kế hoạch xử lý rủi ro, phân bổ nguồn lực và theo dõi tiến độ. |
| Vận hành (operations) | Công việc hằng ngày được thực hiện ra sao? | Nhóm kỹ thuật cấu hình quyền truy cập, giám sát cảnh báo, vá lỗ hổng và xử lý sự cố. |

Ví dụ, lãnh đạo quyết định dữ liệu khách hàng là tài sản quan trọng và yêu cầu mọi quyền truy cập phải có chủ sở hữu phê duyệt. Đó là định hướng quản trị. Bộ phận quản lý thiết kế quy trình cấp quyền và đặt mục tiêu thời gian xử lý. Nhóm vận hành cấu hình hệ thống, cấp quyền theo phê duyệt và lưu nhật ký. Nếu chỉ có cấu hình kỹ thuật mà không có định hướng và người chịu trách nhiệm, tổ chức khó chứng minh rằng cách làm đó phù hợp với mức rủi ro đã chấp nhận.

## 2. Vì sao tổ chức cần security governance?

**Gắn an toàn thông tin với mục tiêu tổ chức.** Biện pháp bảo vệ cần phù hợp với dịch vụ, dữ liệu, khách hàng và mức độ quan trọng của từng hoạt động. Quản trị giúp tránh đầu tư dàn trải vào những kiểm soát ít tác động trong khi tài sản trọng yếu chưa được bảo vệ đúng mức.

**Làm rõ trách nhiệm và quyền quyết định.** Khi có rủi ro, tổ chức cần biết ai đánh giá, ai đề xuất xử lý, ai có thẩm quyền chấp nhận rủi ro còn lại và ai theo dõi cam kết. Trách nhiệm rõ ràng giúp quyết định được đưa ra đúng cấp và đúng thời điểm.

**Ưu tiên nguồn lực theo rủi ro.** Ngân sách, nhân lực và thời gian luôn có giới hạn. Quản trị tạo cơ sở để so sánh tác động, mức độ cấp thiết và chi phí xử lý, từ đó lựa chọn thứ tự đầu tư hợp lý.

**Tạo sự nhất quán giữa các bộ phận.** Chính sách và nguyên tắc chung giúp các đơn vị áp dụng cách bảo vệ tương thích, đồng thời cho phép ngoại lệ được xem xét và phê duyệt có kiểm soát.

**Hỗ trợ tuân thủ và xây dựng niềm tin.** Tổ chức cần chứng minh rằng mình hiểu nghĩa vụ, đã phân công người chịu trách nhiệm và đang kiểm soát các rủi ro liên quan. Khách hàng, đối tác, cơ quan quản lý và kiểm toán có thể cần bằng chứng cho những cam kết này.

**Tăng khả năng thích ứng và phục hồi.** Công nghệ, mối đe dọa, nhà cung cấp và mô hình kinh doanh thay đổi liên tục. Cơ chế giám sát giúp phát hiện khi giả định cũ không còn đúng và điều chỉnh chính sách hoặc mức đầu tư kịp thời.

## 3. Những nguyên tắc nền tảng

Một cơ chế quản trị tốt thường thể hiện các nguyên tắc sau:

1. **Phù hợp chiến lược:** mục tiêu an toàn thông tin xuất phát từ mục tiêu kinh doanh, dịch vụ và nghĩa vụ của tổ chức.
2. **Dựa trên rủi ro:** mức độ bảo vệ và ưu tiên xử lý phản ánh khả năng xảy ra cùng hậu quả đối với tổ chức.
3. **Có người chịu trách nhiệm:** mỗi quyết định và rủi ro quan trọng đều có chủ thể chịu trách nhiệm giải trình.
4. **Tương xứng:** kiểm soát phải phù hợp với giá trị tài sản, tác động tiềm tàng, yêu cầu pháp lý và khả năng thực hiện.
5. **Có thể kiểm chứng:** quyết định, phê duyệt, ngoại lệ và kết quả giám sát cần để lại bằng chứng phù hợp.
6. **Liên tục cải tiến:** chính sách và kiểm soát được xem xét khi tổ chức, công nghệ, rủi ro hoặc nghĩa vụ thay đổi.

Các nguyên tắc này giúp tránh hai thái cực: bảo vệ quá mức khiến hoạt động bị cản trở, hoặc chấp nhận rủi ro mà không hiểu rõ hậu quả và trách nhiệm.

## 4. Các thành phần chính của hệ thống quản trị

### 4.1. Định hướng, mục tiêu và chiến lược

Lãnh đạo xác định kết quả an toàn thông tin cần hỗ trợ. Mục tiêu nên gắn với điều tổ chức muốn duy trì hoặc bảo vệ, chẳng hạn tính liên tục của dịch vụ, tính chính xác của dữ liệu, bảo mật thông tin khách hàng, khả năng đáp ứng nghĩa vụ hoặc độ tin cậy của chuỗi cung ứng.

Mục tiêu cần đủ rõ để có thể chuyển thành kế hoạch và theo dõi. Chẳng hạn, mục tiêu “bảo vệ dữ liệu quan trọng” cần được cụ thể hóa bằng phạm vi dữ liệu, chủ sở hữu, yêu cầu truy cập, thời hạn lưu giữ, phương thức sao lưu và cách kiểm tra.

### 4.2. Cơ cấu tổ chức và vai trò

Quản trị cần xác định ai đề xuất, ai phê duyệt, ai thực hiện, ai giám sát và ai được thông báo. Tùy quy mô, các vai trò có thể do một người hoặc một nhóm đảm nhiệm, nhưng trách nhiệm phải được phân định.

| Vai trò | Trách nhiệm thường gặp |
| --- | --- |
| Hội đồng quản trị hoặc cấp lãnh đạo cao nhất | Định hướng, giám sát rủi ro trọng yếu, xem xét mức độ phù hợp của chương trình an toàn thông tin và yêu cầu giải trình. |
| Ban điều hành | Chuyển định hướng thành ưu tiên, ngân sách, mục tiêu và quyết định liên chức năng. |
| Ủy ban an toàn thông tin hoặc hội đồng rủi ro | Điều phối các vấn đề liên phòng ban, xem xét báo cáo, tháo gỡ xung đột và đề xuất quyết định đúng thẩm quyền. |
| CISO hoặc người phụ trách an toàn thông tin | Tư vấn chuyên môn, xây dựng chương trình, tổng hợp tình hình và đề xuất biện pháp quản lý rủi ro. |
| Chủ sở hữu tài sản hoặc quy trình | Xác định giá trị, yêu cầu bảo vệ và người được phép sử dụng tài sản. |
| Chủ sở hữu rủi ro | Chịu trách nhiệm theo dõi một rủi ro, lựa chọn hoặc đề xuất phương án ứng phó và báo cáo rủi ro còn lại. |
| Bộ phận công nghệ và vận hành | Triển khai, duy trì và ghi nhận hoạt động của các biện pháp kiểm soát được giao. |
| Pháp chế, quyền riêng tư, tuân thủ | Tư vấn nghĩa vụ và đánh giá ảnh hưởng của yêu cầu pháp lý, hợp đồng hoặc quy định nội bộ. |
| Kiểm toán nội bộ hoặc chức năng bảo đảm độc lập | Đánh giá độc lập về thiết kế và hiệu lực của quản trị, quản lý rủi ro và kiểm soát. |
| Nhân viên và bên thứ ba | Tuân thủ yêu cầu áp dụng, bảo vệ thông tin trong phạm vi công việc và báo cáo vấn đề theo quy định. |

**Chủ sở hữu tài sản và chủ sở hữu rủi ro không nhất thiết là cùng một người.** Chủ sở hữu tài sản tập trung vào giá trị và yêu cầu bảo vệ của tài sản. Chủ sở hữu rủi ro chịu trách nhiệm về một tình huống có thể ảnh hưởng đến mục tiêu. Trong thực tế, hai vai trò có thể được giao cho cùng một người nếu phù hợp với cơ cấu và thẩm quyền.

Một nguyên tắc quan trọng là trách nhiệm quản lý rủi ro thường thuộc về đơn vị sở hữu hoạt động chịu tác động. Bộ phận an toàn thông tin hỗ trợ bằng chuyên môn và giám sát chương trình; bộ phận này không thể tự thay thế trách nhiệm của lãnh đạo hoặc chủ sở hữu hoạt động.

### 4.3. Chính sách và hệ thống quy định

Chính sách chuyển định hướng của lãnh đạo thành các yêu cầu mà tổ chức có thể áp dụng. Một hệ thống tài liệu thường có các cấp:

| Loại tài liệu | Mục đích | Ví dụ |
| --- | --- | --- |
| Chính sách (policy) | Nêu cam kết, nguyên tắc, phạm vi và yêu cầu bắt buộc ở cấp tổ chức. | Chính sách an toàn thông tin, chính sách phân loại thông tin. |
| Tiêu chuẩn (standard) | Đặt yêu cầu cụ thể và thống nhất để thực hiện chính sách. | Tiêu chuẩn mật khẩu, mã hóa, cấu hình máy chủ. |
| Quy trình (procedure) | Mô tả trình tự, vai trò và điểm kiểm soát khi thực hiện công việc. | Quy trình cấp, thay đổi và thu hồi quyền truy cập. |
| Hướng dẫn (guideline) | Đưa ra khuyến nghị hoặc cách thực hiện phù hợp trong từng tình huống. | Hướng dẫn làm việc an toàn từ xa. |

Một chính sách hữu ích cần xác định phạm vi áp dụng, người chịu trách nhiệm, yêu cầu chính, thẩm quyền phê duyệt, cách xử lý ngoại lệ, cơ chế kiểm tra và chu kỳ xem xét. Tài liệu phải được truyền đạt đến những người cần thực hiện và được cập nhật khi bối cảnh thay đổi.

### 4.4. Quản trị rủi ro

Quản trị đặt ra cách tổ chức ra quyết định về rủi ro. Hoạt động đánh giá và xử lý rủi ro cung cấp thông tin để các quyết định đó có căn cứ.

Một luồng công việc cơ bản gồm:

1. Nhận diện tài sản, quy trình, dữ liệu và mục tiêu cần bảo vệ.
2. Xác định mối đe dọa, điểm yếu và tình huống có thể gây tổn hại.
3. Phân tích khả năng xảy ra và mức độ tác động theo phương pháp đã thống nhất.
4. So sánh kết quả với tiêu chí và khẩu vị rủi ro của tổ chức.
5. Chọn phương án xử lý: giảm thiểu, tránh, chuyển giao hoặc chấp nhận rủi ro.
6. Giao chủ sở hữu, nguồn lực, thời hạn và chỉ số theo dõi.
7. Đánh giá rủi ro còn lại sau khi áp dụng biện pháp và báo cáo theo thẩm quyền.

**Khẩu vị rủi ro (risk appetite)** thể hiện loại và mức rủi ro mà tổ chức sẵn sàng chấp nhận để theo đuổi mục tiêu. **Ngưỡng chấp nhận hoặc dung sai rủi ro (risk tolerance)** cụ thể hóa giới hạn có thể dùng để theo dõi và kích hoạt hành động. Hai khái niệm cần được diễn giải phù hợp với bối cảnh; một con số chung cho mọi loại rủi ro thường không đủ hữu ích.

Ví dụ, tổ chức có thể chấp nhận gián đoạn ngắn của một hệ thống thử nghiệm nhưng đặt giới hạn rất thấp đối với việc lộ dữ liệu định danh khách hàng. Khi rủi ro vượt ngưỡng, cần có cơ chế nâng cấp báo cáo và người có thẩm quyền quyết định. Việc chấp nhận rủi ro phải ghi rõ lý do, phạm vi, người phê duyệt, thời hạn xem xét và điều kiện khiến quyết định phải được đánh giá lại.

### 4.5. Nguồn lực và năng lực

Định hướng sẽ không có tác dụng nếu thiếu nhân lực, ngân sách, kiến thức và công cụ. Lãnh đạo cần xem xét năng lực chuyên môn, đào tạo, phân công công việc, phụ thuộc nhà cung cấp và khả năng duy trì các kiểm soát. Việc phân bổ nguồn lực nên dựa trên mức độ quan trọng của mục tiêu và rủi ro cần xử lý.

### 4.6. Đo lường, giám sát và bảo đảm

Quản trị cần thông tin đáng tin cậy để biết chương trình có đạt mục tiêu hay không. Tổ chức có thể kết hợp:

- **KPI (chỉ số hiệu suất):** cho biết hoạt động hoặc kiểm soát được thực hiện đến mức nào, ví dụ tỷ lệ nhân viên hoàn thành đào tạo bắt buộc.
- **KRI (chỉ số rủi ro):** cho biết mức phơi nhiễm hoặc xu hướng rủi ro, ví dụ số hệ thống trọng yếu còn lỗ hổng nghiêm trọng quá hạn xử lý.
- **Báo cáo sự cố và tổn thất:** cho thấy sự kiện đã xảy ra, mức ảnh hưởng, nguyên nhân và bài học.
- **Đánh giá và kiểm toán:** cung cấp bằng chứng về thiết kế, việc triển khai và hiệu lực của kiểm soát.

Chỉ số cần gắn với quyết định. Nếu một chỉ số tăng hoặc vượt ngưỡng, báo cáo phải cho biết ai cần hành động, thời hạn và cấp nào cần được thông báo. Đếm số chính sách hoặc số công cụ đã mua không đủ để chứng minh rủi ro đã giảm.

### 4.7. Văn hóa và truyền thông

Chính sách chỉ có hiệu lực khi người liên quan hiểu và áp dụng. Lãnh đạo cần truyền đạt kỳ vọng, khuyến khích báo cáo vấn đề sớm, tạo điều kiện cho nhân viên đặt câu hỏi và bảo đảm các bộ phận phối hợp khi xảy ra xung đột giữa mục tiêu kinh doanh với yêu cầu bảo vệ. Văn hóa an toàn thông tin được hình thành qua quyết định và hành vi hằng ngày, không chỉ qua khóa đào tạo định kỳ.

## 5. Quyền quyết định và trách nhiệm giải trình

Một hệ thống quản trị cần xác định rõ loại quyết định nào được đưa ra ở cấp nào. Chẳng hạn:

- Lãnh đạo phê duyệt chiến lược, chính sách cấp tổ chức, khẩu vị rủi ro và các trường hợp chấp nhận rủi ro vượt thẩm quyền thông thường.
- Chủ sở hữu hoạt động hoặc rủi ro quyết định phương án trong phạm vi ngân sách và thẩm quyền được giao.
- CISO hoặc bộ phận chuyên môn đề xuất tiêu chuẩn, đánh giá mức độ phù hợp và báo cáo các vấn đề cần chú ý.
- Nhóm vận hành thực hiện biện pháp đã được phê duyệt và lưu lại kết quả.
- Chức năng kiểm toán hoặc bảo đảm độc lập đánh giá liệu cơ chế có được thiết kế và vận hành như dự kiến hay không.

Ma trận RACI có thể giúp mô tả trách nhiệm:

- **R (Responsible):** người trực tiếp thực hiện công việc.
- **A (Accountable):** người chịu trách nhiệm cuối cùng và có quyền phê duyệt kết quả.
- **C (Consulted):** người cần được tham vấn.
- **I (Informed):** người cần được thông báo.

Ví dụ minh họa cho việc phê duyệt ngoại lệ truy cập dữ liệu:

| Công việc | Chủ sở hữu dữ liệu | CISO / an toàn thông tin | Quản lý đơn vị | Nhóm vận hành |
| --- | --- | --- | --- | --- |
| Nêu nhu cầu và phạm vi ngoại lệ | R | C | A | I |
| Đánh giá rủi ro và biện pháp bổ sung | C | R | A | C |
| Phê duyệt ngoại lệ trong thẩm quyền | C | C | A | I |
| Cấu hình và ghi nhận thay đổi | I | C | A | R |
| Theo dõi, rà soát và đóng ngoại lệ | R | C | A | R |

Ma trận chỉ là ví dụ. Tổ chức phải điều chỉnh theo cơ cấu, phân quyền và mức độ rủi ro. Với quyết định có tác động lớn hoặc vượt ngưỡng, thẩm quyền phê duyệt cần được nâng lên cấp phù hợp; người đề xuất và người phê duyệt cũng cần được phân tách khi điều đó giúp giảm xung đột lợi ích.

## 6. Chu trình vận hành quản trị

Quản trị an toàn thông tin là một chu trình liên tục:

1. **Hiểu bối cảnh:** xác định mục tiêu, tài sản, bên liên quan, nghĩa vụ và những thay đổi có thể ảnh hưởng đến rủi ro.
2. **Thiết lập định hướng:** phê duyệt mục tiêu, chính sách, khẩu vị rủi ro, tiêu chí đánh giá và thẩm quyền.
3. **Phân công và cấp nguồn lực:** giao chủ sở hữu, ngân sách, nhân lực, thời hạn và yêu cầu báo cáo.
4. **Triển khai và quản lý:** các đơn vị thực hiện đánh giá rủi ro, áp dụng kiểm soát và vận hành quy trình.
5. **Theo dõi và chất vấn:** lãnh đạo xem xét chỉ số, sự cố, ngoại lệ, kết quả đánh giá và rủi ro còn lại; yêu cầu giải thích khi kết quả lệch mục tiêu.
6. **Điều chỉnh và cải tiến:** cập nhật chính sách, ưu tiên, nguồn lực hoặc khẩu vị rủi ro khi bằng chứng cho thấy cần thay đổi.

Chu trình này cần diễn ra ở nhiều nhịp khác nhau. Một số chỉ số vận hành được theo dõi hằng ngày hoặc hằng tuần; rủi ro trọng yếu có thể được xem xét trong các cuộc họp định kỳ; chính sách và chiến lược được rà soát theo chu kỳ hoặc khi có thay đổi lớn. Tần suất phải phù hợp với tốc độ thay đổi và mức độ tác động của rủi ro.

## 7. Tình huống thực tế: cấp quyền cho đối tác truy cập dữ liệu khách hàng

Một doanh nghiệp muốn cho đối tác vận chuyển truy cập một phần dữ liệu đơn hàng để giảm thời gian xử lý. Dữ liệu có thể bao gồm tên, số điện thoại, địa chỉ giao hàng và trạng thái đơn. Các bước quản trị có thể được áp dụng như sau:

**Bước 1 — Xác định mục tiêu và tài sản.** Đơn vị kinh doanh mô tả lợi ích mong muốn; chủ sở hữu dữ liệu xác định trường dữ liệu cần chia sẻ, mục đích sử dụng và mức độ nhạy cảm.

**Bước 2 — Nhận diện rủi ro và nghĩa vụ.** Nhóm liên quan xem xét khả năng đối tác truy cập quá phạm vi, tài khoản bị chiếm đoạt, dữ liệu bị lưu giữ ngoài mục đích hoặc sự cố không được thông báo kịp thời. Pháp chế và chức năng quyền riêng tư tư vấn các nghĩa vụ áp dụng.

**Bước 3 — So sánh với khẩu vị rủi ro.** Nếu việc chia sẻ dữ liệu định danh có tác động lớn, quyết định phải đáp ứng ngưỡng phê duyệt tương ứng. Tổ chức không nên coi lợi ích tiết kiệm thời gian là lý do tự động chấp nhận mọi mức rủi ro.

**Bước 4 — Chọn phương án và giao trách nhiệm.** Có thể giới hạn trường dữ liệu, chỉ cấp quyền trong thời gian cần thiết, dùng tài khoản riêng, yêu cầu xác thực mạnh, ghi nhật ký và quy định nghĩa vụ của đối tác trong hợp đồng. Chủ sở hữu rủi ro được chỉ định để theo dõi việc thực hiện.

**Bước 5 — Phê duyệt và lưu bằng chứng.** Hồ sơ cần ghi lại mục đích, phạm vi dữ liệu, kết quả đánh giá, biện pháp, người phê duyệt, thời hạn và điều kiện thu hồi quyền.

**Bước 6 — Giám sát và xem xét lại.** Tổ chức theo dõi hoạt động truy cập, sự cố, vi phạm điều kiện và thời hạn của ngoại lệ. Khi hợp đồng kết thúc hoặc mục đích xử lý thay đổi, quyền truy cập phải được rà soát và thu hồi phù hợp.

Tình huống cho thấy quản trị giúp các bộ phận đưa ra một quyết định có căn cứ. Bộ phận an toàn thông tin cung cấp đánh giá và giải pháp; chủ sở hữu hoạt động cùng cấp có thẩm quyền chịu trách nhiệm cho quyết định kinh doanh và rủi ro được chấp nhận.

## 8. Bằng chứng cho hoạt động quản trị

Quản trị cần để lại dấu vết đủ để người có thẩm quyền, kiểm toán hoặc bên liên quan có thể hiểu quyết định được đưa ra như thế nào và kết quả ra sao. Các loại bằng chứng thường gặp gồm:

| Bằng chứng | Có thể chứng minh điều gì? |
| --- | --- |
| Điều lệ hoặc quyết định thành lập hội đồng/ủy ban | Cơ cấu giám sát, thành viên, phạm vi và thẩm quyền. |
| Chính sách đã phê duyệt và lịch sử phiên bản | Yêu cầu được thông qua, người phê duyệt và thời điểm hiệu lực. |
| Biên bản họp và quyết định | Vấn đề đã được xem xét, lựa chọn được đưa ra và người chịu trách nhiệm. |
| Danh mục tài sản và sổ đăng ký rủi ro | Phạm vi tài sản, rủi ro, chủ sở hữu, mức độ và trạng thái xử lý. |
| Hồ sơ chấp nhận rủi ro và ngoại lệ | Lý do, phạm vi, thẩm quyền, thời hạn và điều kiện rà soát. |
| Kế hoạch xử lý rủi ro | Biện pháp, nguồn lực, người phụ trách, mốc thời gian và kết quả mong đợi. |
| Báo cáo KPI, KRI và sự cố | Xu hướng, mức độ đạt mục tiêu, vấn đề vượt ngưỡng và hành động cần thiết. |
| Kết quả kiểm toán và theo dõi khắc phục | Phát hiện, mức độ ảnh hưởng, người xử lý và bằng chứng đóng vấn đề. |
| Hồ sơ đào tạo và truyền thông | Yêu cầu đã được phổ biến và nhóm liên quan đã được hướng dẫn. |

Một hồ sơ có giá trị khi nội dung đầy đủ, nguồn gốc rõ ràng, có thời điểm, có người chịu trách nhiệm và có thể truy xuất. Tổ chức cũng cần bảo vệ tính toàn vẹn và quyền truy cập đối với chính các bằng chứng này.

## 9. Những sai lầm thường gặp

- **Coi an toàn thông tin là việc riêng của bộ phận IT.** Rủi ro thường bắt nguồn từ quyết định kinh doanh, con người, nhà cung cấp và quy trình; lãnh đạo và chủ sở hữu hoạt động phải tham gia.
- **Có chính sách nhưng không có người thực hiện.** Tài liệu cần đi kèm vai trò, nguồn lực, hướng dẫn, truyền thông và cơ chế kiểm tra.
- **Không xác định khẩu vị rủi ro.** Khi thiếu tiêu chí, các đơn vị dễ đánh giá cùng một tình huống theo cách khác nhau và khó biết khi nào phải báo cáo cấp cao.
- **Chấp nhận rủi ro bằng trao đổi miệng.** Quyết định không có phạm vi, lý do, người phê duyệt và thời hạn sẽ khó theo dõi hoặc kiểm toán.
- **Đo hoạt động thay cho kết quả.** Số lượng khóa đào tạo hoặc công cụ triển khai không tự chứng minh rằng rủi ro đã giảm.
- **Không xem xét lại quyết định.** Rủi ro có thể thay đổi khi hệ thống, nhà cung cấp, dữ liệu hoặc mô hình kinh doanh thay đổi.
- **Thiếu độc lập trong giám sát.** Người thực hiện kiểm soát không nên là nguồn bảo đảm duy nhất về hiệu lực của chính kiểm soát đó.

## 10. Tự kiểm tra một cơ chế security governance

Khi xem xét một tổ chức, hãy thử trả lời các câu hỏi sau:

1. Mục tiêu an toàn thông tin có gắn với mục tiêu hoạt động và tài sản quan trọng của tổ chức không?
2. Ai có thẩm quyền phê duyệt chính sách, khẩu vị rủi ro và việc chấp nhận rủi ro còn lại?
3. Mỗi rủi ro trọng yếu có chủ sở hữu, kế hoạch xử lý, thời hạn và cơ chế báo cáo không?
4. Khi chỉ số vượt ngưỡng hoặc có sự cố, ai phải hành động và quyết định được nâng lên cấp nào?
5. Tổ chức có bằng chứng để truy xuất chính sách, phê duyệt, ngoại lệ, kết quả giám sát và hành động khắc phục không?
6. Các quyết định có được xem xét lại khi bối cảnh hoặc mức rủi ro thay đổi không?

Nếu không thể trả lời rõ một câu hỏi, đó là dấu hiệu cho thấy cơ chế quản trị cần được làm rõ hoặc bổ sung.

## Kết luận

Security governance thiết lập cách tổ chức định hướng, phân quyền, chịu trách nhiệm và giám sát an toàn thông tin. Nó kết nối mục tiêu của lãnh đạo với hoạt động quản lý rủi ro và công việc vận hành hằng ngày. Một cơ chế quản trị có hiệu lực giúp tổ chức biết tài sản nào cần ưu tiên bảo vệ, mức rủi ro nào có thể chấp nhận, ai được quyền quyết định và bằng chứng nào cho thấy các cam kết đang được thực hiện.

Khi những nền tảng này rõ ràng, các hoạt động nhận diện tài sản, đánh giá tác động, lựa chọn biện pháp ứng phó và theo dõi rủi ro còn lại có thể diễn ra nhất quán, có người chịu trách nhiệm và phục vụ được quyết định quản lý cũng như kiểm toán.
