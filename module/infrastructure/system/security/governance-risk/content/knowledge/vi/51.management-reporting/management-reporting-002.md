# Executive risk dashboard

## Thiết kế dashboard rủi ro dành cho lãnh đạo

**Executive risk dashboard (dashboard rủi ro cấp điều hành)** là công cụ tổng hợp và trình bày thông tin rủi ro trọng yếu để ban điều hành, hội đồng quản trị hoặc ủy ban rủi ro hiểu mức độ phơi nhiễm, nhận biết thay đổi, giám sát giới hạn và đưa ra quyết định. Dashboard kết nối mục tiêu kinh doanh, risk appetite, risk register, chỉ số rủi ro, sự cố, kiểm soát và hành động xử lý thành một bức tranh có thể sử dụng trong quản trị.

Một dashboard tốt giúp người xem trả lời nhanh: điều gì có thể cản trở mục tiêu, rủi ro nào đang vượt ngưỡng, xu hướng nào đang xấu đi, kiểm soát nào suy yếu, ai chịu trách nhiệm và quyết định nào cần được đưa ra. Nó không chỉ là tập hợp biểu đồ hoặc bảng màu. Mỗi chỉ số cần có định nghĩa, nguồn dữ liệu, owner, ngưỡng, tần suất, mức tin cậy và hành động khi vượt ngưỡng.

Trong module **SECURITY_GOVERNANCE_RISK**, dashboard rủi ro cấp điều hành hỗ trợ lãnh đạo giám sát rủi ro an toàn thông tin, rủi ro vận hành, nhà cung cấp, quyền riêng tư, tuân thủ và khả năng liên tục. Dashboard cần phản ánh mức rủi ro còn lại so với khẩu vị đã phê duyệt, đồng thời cho phép truy ngược từ thông tin tổng hợp đến rủi ro, kiểm soát, bằng chứng và người chịu trách nhiệm.

Dashboard chỉ hỗ trợ quyết định; nó không thay thế risk assessment, phân tích nguyên nhân, thảo luận của lãnh đạo hoặc phán đoán chuyên môn. Một chỉ số xanh không bảo đảm tổ chức an toàn nếu dữ liệu thiếu, phạm vi bị bỏ sót hoặc có một sự kiện nghiêm trọng chưa được phản ánh.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích mục đích, người dùng và quyết định mà executive risk dashboard cần hỗ trợ.
- Phân biệt dashboard rủi ro với dashboard hiệu suất, báo cáo tuân thủ và risk register.
- Chọn KPI, KRI và chỉ số assurance phù hợp với mục tiêu quản trị.
- Xây dựng ngưỡng, xu hướng và trạng thái so với risk appetite.
- Tổng hợp rủi ro mà không che khuất điểm nóng hoặc tạo cảm giác chính xác giả.
- Đánh giá chất lượng, độ mới, độ đầy đủ và mức tin cậy của dữ liệu.
- Thiết kế cấu trúc, biểu đồ, drill-down và nội dung báo cáo theo cấp lãnh đạo.
- Xác định owner, cadence, escalation và hành động cần ghi nhận.
- Đánh giá dashboard bằng ví dụ và cải tiến theo phản hồi của người dùng.

## 1. Dashboard rủi ro cấp điều hành giải quyết vấn đề gì?

Tổ chức thường có nhiều nguồn thông tin: risk register, báo cáo SOC, vulnerability management, incident management, compliance, vendor management, business continuity và kết quả kiểm toán. Mỗi nguồn có cách đo, chu kỳ và mức chi tiết khác nhau. Lãnh đạo khó đưa ra quyết định nếu phải tự ghép nhiều bảng tính hoặc đọc các báo cáo kỹ thuật rời rạc.

Executive risk dashboard tạo một lớp thông tin tổng hợp có cấu trúc, cho phép:

- Nhìn thấy các rủi ro có thể ảnh hưởng đến mục tiêu chiến lược và vận hành.
- So sánh mức rủi ro còn lại với appetite, tolerance và limit.
- Nhận diện xu hướng tăng, giảm hoặc không thay đổi.
- Phát hiện kiểm soát suy yếu, sự cố lặp lại và hành động quá hạn.
- Theo dõi rủi ro tập trung ở hệ thống, nhà cung cấp, khu vực hoặc nền tảng dùng chung.
- Ưu tiên nguồn lực và quyết định treatment.
- Chuyển cấp các vấn đề vượt thẩm quyền của đơn vị.
- Theo dõi hiệu quả của quyết định ở các kỳ tiếp theo.

Dashboard cần bắt đầu từ các quyết định mà người dùng phải đưa ra, sau đó mới chọn chỉ số. Nếu một biểu đồ không hỗ trợ câu hỏi hoặc quyết định nào, cần xem xét bỏ khỏi trang điều hành.

### Những câu hỏi điều hành điển hình

| Câu hỏi | Thông tin cần hiển thị | Quyết định có thể phát sinh |
|---|---|---|
| Rủi ro nào có thể làm gián đoạn mục tiêu trọng yếu? | Top risks, impact, residual risk, trend | Ưu tiên treatment, chấp nhận hoặc chuyển cấp |
| Rủi ro có nằm trong khẩu vị không? | Appetite, tolerance, limit, breach duration | Giảm phơi nhiễm, hạn chế hoạt động hoặc xin phê duyệt |
| Rủi ro đang xấu đi ở đâu? | KRI trend, incident trend, control failure | Điều tra nguyên nhân và tăng giám sát |
| Kiểm soát trọng yếu có hoạt động không? | Control status, testing results, exceptions | Yêu cầu remediation hoặc assurance bổ sung |
| Nhà cung cấp nào tạo phụ thuộc lớn? | Critical vendors, concentration, SLA, findings | Đàm phán, giảm phụ thuộc hoặc kích hoạt exit plan |
| Hành động nào đang chậm? | Overdue actions, severity, owner, due date | Gỡ vướng, bổ sung nguồn lực hoặc escalation |
| Thông tin nào chưa đủ tin cậy? | Data freshness, coverage, confidence, gaps | Yêu cầu cải thiện dữ liệu trước khi kết luận |

## 2. Phân biệt dashboard, risk register và báo cáo khác

Các công cụ có quan hệ với nhau nhưng phục vụ các mục đích khác nhau.

| Công cụ | Mục đích chính | Mức chi tiết | Câu hỏi được trả lời |
|---|---|---|---|
| Risk register | Ghi nhận từng rủi ro, nguyên nhân, tác động, owner và treatment | Chi tiết theo từng risk record | Rủi ro cụ thể là gì và ai quản lý? |
| Control register | Ghi nhận kiểm soát, mục tiêu, owner, phạm vi và bằng chứng | Chi tiết theo kiểm soát | Kiểm soát nào xử lý rủi ro? |
| Executive risk dashboard | Tổng hợp tình trạng, xu hướng, ngoại lệ và quyết định cần thiết | Cô đọng, có drill-down | Lãnh đạo cần chú ý hoặc quyết định điều gì? |
| Operational dashboard | Theo dõi hoạt động kỹ thuật hoặc nghiệp vụ hằng ngày | Chi tiết vận hành, gần thời gian thực | Hệ thống hoặc quy trình đang hoạt động ra sao? |
| Compliance dashboard | Theo dõi nghĩa vụ, mức đáp ứng và phát hiện | Theo nghĩa vụ hoặc đơn vị | Tổ chức đang đáp ứng yêu cầu nào? |
| Performance dashboard | Theo dõi kết quả và hiệu suất | Theo mục tiêu và KPI | Hoạt động có đạt mục tiêu hiệu suất không? |
| Assurance report | Trình bày kết luận và bằng chứng đánh giá | Theo phạm vi, tiêu chí và phát hiện | Có đủ cơ sở để tin rằng kiểm soát hoạt động không? |

Dashboard không nên trở thành bản sao của risk register. Nó cần chọn thông tin trọng yếu, giải thích biến động và đưa người xem đến hồ sơ gốc khi cần.

## 3. Xác định người dùng và cấp độ thông tin

Không phải mọi lãnh đạo đều cần cùng một mức chi tiết. Thiết kế nên phân biệt nhu cầu của board, executive committee, risk committee và lãnh đạo đơn vị.

| Người dùng | Trọng tâm | Mức chi tiết phù hợp |
|---|---|---|
| Board/Governing body | Mức phơi nhiễm tổng thể, rủi ro chiến lược, vượt appetite, vấn đề cần giám sát | Xu hướng, top risks, quyết định và ngoại lệ trọng yếu |
| Risk committee | Risk appetite, concentration, thay đổi đáng kể, treatment và assurance | Phân tích theo nhóm rủi ro, đơn vị và kiểm soát trọng yếu |
| Executive leadership | Tác động đến mục tiêu, nguồn lực, trách nhiệm và hành động liên đơn vị | Rủi ro theo mục tiêu, owner, hạn và quyết định |
| Business/service owner | Rủi ro của dịch vụ, hệ thống, nhà cung cấp và kế hoạch khắc phục | Chi tiết risk record, control, KRI và action |
| Risk/security function | Chất lượng dữ liệu, phương pháp, xu hướng và challenge | Drill-down đến nguồn, công thức, bằng chứng và lịch sử |

Board không cần xem hàng nghìn cảnh báo kỹ thuật. Tuy nhiên, dashboard cấp cao phải có đường dẫn hoặc cơ chế truy vấn để người được phép kiểm tra chi tiết và yêu cầu giải thích.

### Nguyên tắc phân tầng

- Trang đầu chỉ hiển thị thông tin có ý nghĩa đối với quyết định cấp đó.
- Drill-down theo nhóm rủi ro, đơn vị, dịch vụ, nhà cung cấp hoặc control owner.
- Không hiển thị dữ liệu cá nhân hoặc chi tiết khai thác kỹ thuật nếu không cần.
- Phân biệt thông tin dành cho board với ghi chú vận hành nội bộ.
- Mọi cấp sử dụng cùng định nghĩa và nguồn dữ liệu chuẩn.

## 4. Từ mục tiêu đến cấu trúc dashboard

Trước khi thiết kế giao diện, cần xác định:

1. Mục tiêu quản trị mà dashboard hỗ trợ.
2. Người dùng và quyền truy cập.
3. Quyết định hoặc hành động có thể phát sinh.
4. Nhóm rủi ro và phạm vi được bao phủ.
5. Chỉ số, ngưỡng và kỳ cập nhật.
6. Nguồn dữ liệu và owner.
7. Mức độ chi tiết và cách drill-down.
8. Cách xử lý ngoại lệ, dữ liệu thiếu và thông tin chưa xác minh.

Một cấu trúc phổ biến có thể gồm:

- **Executive summary:** trạng thái tổng thể, thay đổi đáng chú ý và quyết định cần đưa ra.
- **Risk appetite view:** rủi ro vượt ngưỡng, sát ngưỡng và thời gian vượt.
- **Top risks:** rủi ro trọng yếu, tác động, xu hướng, owner và treatment.
- **Risk themes:** nhóm rủi ro theo dữ liệu, truy cập, cloud, nhà cung cấp, privacy, resilience và compliance.
- **Control and assurance:** kiểm soát trọng yếu, kết quả kiểm tra, deficiency và assurance.
- **Incidents and emerging risks:** sự cố, tín hiệu mới và thay đổi môi trường.
- **Actions and decisions:** hành động quá hạn, quyết định chờ phê duyệt và vấn đề cần escalation.
- **Data quality:** độ mới, độ bao phủ và giới hạn dữ liệu.

Không nhất thiết phải đặt tất cả trên một màn hình. Có thể dùng một trang tổng quan và các trang chi tiết theo chủ đề.

## 5. KPI, KRI và chỉ số assurance

Dashboard cần phân biệt loại chỉ số để tránh diễn giải sai.

### KPI — Key Performance Indicator

KPI đo mức độ đạt mục tiêu hoặc hiệu suất của hoạt động. Ví dụ:

- Tỷ lệ hành động khắc phục hoàn thành đúng hạn.
- Thời gian trung bình xử lý sự cố.
- Tỷ lệ hệ thống hoàn tất rà soát quyền đúng kỳ.
- Tỷ lệ nhà cung cấp trọng yếu có đánh giá còn hiệu lực.

KPI thường cho biết tổ chức đang thực hiện công việc tốt đến đâu. KPI tốt không tự động chứng minh rủi ro thấp.

### KRI — Key Risk Indicator

KRI là chỉ số cảnh báo mức độ phơi nhiễm hoặc thay đổi của rủi ro. Ví dụ:

- Số tài khoản đặc quyền không có MFA.
- Số lỗ hổng nghiêm trọng quá hạn trên hệ thống trọng yếu.
- Thời gian dịch vụ thiết yếu gián đoạn.
- Tỷ lệ dữ liệu nhạy cảm lưu ở vị trí chưa được phê duyệt.
- Số nhà cung cấp trọng yếu có finding assurance chưa khắc phục.

KRI cần có ngưỡng, xu hướng và hành động khi vượt ngưỡng. KRI không phải lúc nào cũng dự báo chính xác sự cố; nó là tín hiệu cần được diễn giải trong bối cảnh.

### Chỉ số assurance/control effectiveness

Nhóm này cho biết tổ chức có cơ sở nào để tin rằng kiểm soát được thiết kế và vận hành phù hợp:

- Tỷ lệ kiểm soát trọng yếu được kiểm tra trong kỳ.
- Số deficiency nghiêm trọng chưa đóng.
- Tỷ lệ kiểm soát có bằng chứng đầy đủ và đúng kỳ.
- Số phát hiện lặp lại.
- Tỷ lệ remediation đã được xác minh độc lập.

### Ví dụ phân biệt

| Chỉ số | Loại | Cách diễn giải |
|---|---|---|
| 96% ticket lỗ hổng được đóng đúng SLA | KPI | Đo hiệu suất xử lý |
| 18 lỗ hổng nghiêm trọng quá hạn trên hệ thống trọng yếu | KRI | Báo hiệu phơi nhiễm còn mở |
| 85% kiểm soát trọng yếu đã được kiểm tra | Assurance metric | Cho biết mức bao phủ kiểm tra, không chứng minh tất cả kiểm soát hiệu quả |
| 4 finding lặp lại qua ba kỳ | KRI/assurance signal | Gợi ý nguyên nhân gốc hoặc remediation chưa hiệu quả |

Một dashboard cân bằng cần cả chỉ số kết quả, tín hiệu rủi ro và bằng chứng về hiệu quả kiểm soát.

## 6. Lựa chọn KRI có giá trị

KRI cần phản ánh một cơ chế rủi ro cụ thể. Trước khi đưa vào dashboard, cần trả lời:

- Chỉ số liên quan đến mục tiêu hoặc kịch bản rủi ro nào?
- Nó đo yếu tố dẫn dắt, sự kiện đã xảy ra hay hậu quả?
- Dữ liệu có thể thu thập ổn định và đúng kỳ không?
- Có thể phân biệt thay đổi thực với thay đổi do cách đo không?
- Ngưỡng được xác định dựa trên appetite, tolerance, lịch sử hay chuyên môn nào?
- Khi vượt ngưỡng, ai phải hành động và trong thời hạn nào?
- Chỉ số có thể bị thao túng hoặc tạo động cơ báo cáo sai không?

### Chỉ số dẫn dắt và chỉ số kết quả

- **Leading indicator:** tín hiệu sớm về điều kiện có thể làm tăng rủi ro, ví dụ số tài khoản đặc quyền không có owner hoặc tỷ lệ cấu hình cloud drift.
- **Lagging indicator:** phản ánh sự kiện hoặc hậu quả đã xảy ra, ví dụ số sự cố dữ liệu, tổng thời gian gián đoạn hoặc thiệt hại ghi nhận.

Leading indicator giúp chủ động hành động nhưng có thể tạo cảnh báo giả. Lagging indicator phản ánh hậu quả thực nhưng thường đến muộn. Kết hợp cả hai giúp lãnh đạo nhìn được điều kiện dẫn đến rủi ro và kết quả đã xảy ra.

### Chỉ số có thể kiểm chứng

Một chỉ số tốt cần có định nghĩa, tử số, mẫu số nếu có, nguồn, chu kỳ, phạm vi, owner, ngưỡng và cách xử lý dữ liệu thiếu. Tránh dùng tên chỉ số mơ hồ như “mức độ an toàn cloud” mà không định nghĩa cách đo.

## 7. Risk appetite, tolerance và ngưỡng cảnh báo

Risk appetite thể hiện mức và loại rủi ro tổ chức sẵn sàng chấp nhận để theo đuổi mục tiêu. Tolerance và limit cụ thể hóa giới hạn có thể áp dụng cho hoạt động hoặc chỉ số. Dashboard cần liên kết trạng thái thực tế với các giới hạn đã được phê duyệt.

### Phân biệt ngưỡng

| Khái niệm | Ý nghĩa | Ví dụ minh họa |
|---|---|---|
| Appetite | Định hướng mức rủi ro chấp nhận ở cấp tổ chức | Không chấp nhận rủi ro mất dữ liệu khách hàng do truy cập trái phép |
| Tolerance | Mức dao động có thể chấp nhận trong một mục tiêu hoặc hoạt động | Thời gian gián đoạn tối đa của một dịch vụ trong kỳ |
| Limit | Giới hạn cụ thể để kiểm soát hoạt động | Số lượng tài khoản đặc quyền ngoại lệ tối đa |
| Warning threshold | Ngưỡng cảnh báo sớm trước khi vượt limit | KRI đạt 80% limit |
| Breach threshold | Điều kiện được xem là vượt giới hạn | KRI vượt limit đã phê duyệt |

Các con số trong ví dụ cần được xác định theo bối cảnh, không phải ngưỡng mặc định cho mọi tổ chức.

### Thiết kế trạng thái

Một cách hiển thị đơn giản có thể dùng:

- **Trong ngưỡng:** chỉ số nằm trong giới hạn được phê duyệt.
- **Cảnh báo:** chỉ số tiến gần ngưỡng hoặc có xu hướng xấu cần theo dõi.
- **Vượt ngưỡng:** chỉ số vượt tolerance/limit và cần hành động hoặc chuyển cấp.
- **Không đủ dữ liệu:** dữ liệu thiếu, cũ hoặc không đáng tin để kết luận.

Không nên tự động gán màu xanh khi không có dữ liệu. Trạng thái “không biết” phải khác trạng thái “đạt”.

### Thời gian vượt ngưỡng

Dashboard nên thể hiện:

- Ngày bắt đầu vượt ngưỡng.
- Thời gian duy trì trạng thái.
- Số kỳ liên tiếp vượt.
- Hành động đã thực hiện.
- Ngày dự kiến khắc phục.
- Người có thẩm quyền chấp nhận hoặc xử lý.

Một breach ngắn đã được kiểm soát có thể khác với breach kéo dài nhiều tháng. Cả hai vẫn cần được ghi nhận, nhưng thời gian và hậu quả giúp lãnh đạo ưu tiên đúng.

## 8. Đánh giá mức rủi ro và xu hướng

Dashboard có thể trình bày inherent risk, residual risk và target risk, nhưng phải định nghĩa nhất quán.

- **Inherent risk:** mức rủi ro trước khi tính hiệu quả kiểm soát.
- **Residual risk:** mức rủi ro còn lại sau khi xem xét kiểm soát hiện có và hiệu quả của chúng.
- **Target risk:** mức rủi ro mục tiêu sau khi hoàn thành treatment dự kiến.

Không nên tính residual risk bằng cách trừ cơ học số lượng kiểm soát khỏi điểm inherent risk. Hiệu quả kiểm soát phụ thuộc thiết kế, phạm vi, vận hành, bằng chứng và các phụ thuộc chung.

### Hiển thị xu hướng

Xu hướng có thể được thể hiện bằng:

- Điểm hoặc mức rủi ro qua các kỳ.
- Thay đổi likelihood và impact.
- Số lượng sự cố, near miss và ngoại lệ.
- Tỷ lệ kiểm soát thất bại hoặc quá hạn.
- Thời gian khắc phục.
- Mức độ tập trung và phụ thuộc.
- Thay đổi bối cảnh như luật, threat landscape, kiến trúc hoặc nhà cung cấp.

Dashboard cần ghi rõ khi nào điểm rủi ro thay đổi do sự kiện thực, khi nào do phương pháp đánh giá hoặc thay đổi dữ liệu. Nếu thang đo hoặc tiêu chí thay đổi, không nên nối các điểm theo thời gian như thể chúng hoàn toàn tương đương.

## 9. Tổng hợp rủi ro cấp tổ chức

Lãnh đạo cần nhìn rủi ro theo nhiều góc: từng kịch bản, mục tiêu, đơn vị, tài sản, nhà cung cấp và nguyên nhân chung. Việc tổng hợp (risk aggregation) giúp phát hiện mối liên hệ và mức phơi nhiễm chung.

### Các cách nhìn tổng hợp

- Theo nhóm: cyber, privacy, compliance, operational resilience, third-party.
- Theo mục tiêu: bảo vệ dữ liệu, duy trì dịch vụ, tuân thủ, tăng trưởng.
- Theo đơn vị: business unit, geography, legal entity.
- Theo tài sản: ứng dụng, nền tảng, dữ liệu, danh tính.
- Theo nhà cung cấp: CSP, SaaS, subprocessor, dịch vụ dùng chung.
- Theo nguyên nhân: danh tính, cấu hình, nhân sự, quy trình, công nghệ.
- Theo kiểm soát dùng chung: IAM, logging, backup, vulnerability management.

### Tránh cộng điểm cơ học

Không nên cộng điểm rủi ro của nhiều risk record như thể chúng độc lập. Một số rủi ro có thể:

- Cùng dựa vào một dịch vụ IAM hoặc nhà cung cấp cloud.
- Có chung nguyên nhân gốc.
- Tác động lên cùng một mục tiêu hoặc tài sản.
- Là các phần khác nhau của cùng một kịch bản.
- Có khả năng khuếch đại lẫn nhau.

Dashboard cần phân biệt số lượng risk record với mức phơi nhiễm thực tế. Có thể dùng nhóm rủi ro, bản đồ phụ thuộc, phân tích kịch bản và nhận định chuyên gia để trình bày mức độ tập trung.

### Top risks không phải danh sách điểm cao nhất đơn giản

Danh sách rủi ro trọng yếu nên xem cả:

- Mức residual risk.
- Mức vượt appetite.
- Tốc độ thay đổi và độ bất định.
- Phạm vi tác động và số mục tiêu bị ảnh hưởng.
- Mức độ phụ thuộc hoặc common cause.
- Khả năng tổ chức kiểm soát và phục hồi.
- Mức độ cần quyết định của lãnh đạo.

Một rủi ro điểm số trung bình nhưng có thể làm gián đoạn dịch vụ thiết yếu hoặc lan qua nhiều đơn vị có thể cần xuất hiện trên dashboard điều hành.

## 10. Thiết kế các nhóm nội dung chính

### 10.1. Executive summary

Trang đầu nên trả lời:

- Trạng thái rủi ro tổng thể so với appetite.
- Số rủi ro trọng yếu đang vượt ngưỡng.
- Các thay đổi lớn từ kỳ trước.
- Sự cố hoặc finding cần lãnh đạo chú ý.
- Hành động quá hạn có mức độ cao.
- Quyết định đang chờ.
- Mức tin cậy và độ mới của dữ liệu.

Tránh hiển thị một điểm số tổng thể duy nhất mà không có giải thích về thành phần và giới hạn.

### 10.2. Top risks

Mỗi rủi ro trọng yếu nên có:

- Risk ID và tên dễ hiểu.
- Mục tiêu hoặc dịch vụ bị ảnh hưởng.
- Kịch bản và hậu quả chính.
- Inherent và residual risk.
- Appetite/limit và trạng thái.
- Xu hướng và thay đổi gần đây.
- Control owner và risk owner.
- Treatment, mốc tiến độ và vấn đề còn mở.
- Quyết định cần lãnh đạo hỗ trợ.

### 10.3. Risk themes

Nhóm rủi ro giúp nhìn điểm nóng xuyên đơn vị, ví dụ:

- Identity and access.
- Vulnerability and exposure.
- Data protection and privacy.
- Cloud and third-party.
- Incident response.
- Business continuity and recovery.
- Compliance and assurance.

Mỗi theme nên có định nghĩa và quy tắc phân loại để tránh một rủi ro bị gán vào nhiều nhóm rồi đếm trùng.

### 10.4. Control and assurance

Hiển thị các kiểm soát trọng yếu đang:

- Hoạt động theo thiết kế và có bằng chứng.
- Có ngoại lệ hoặc deficiency.
- Chưa được kiểm tra trong kỳ.
- Có finding lặp lại.
- Phụ thuộc vào hệ thống hoặc nhà cung cấp có vấn đề.

Phải phân biệt “chưa kiểm tra” với “đạt”. Tỷ lệ kiểm soát đã kiểm tra là chỉ số về coverage của assurance, không phải tỷ lệ kiểm soát hiệu quả.

### 10.5. Incidents and emerging risks

Thông tin nên gồm số lượng theo mức độ, xu hướng, tác động, thời gian khôi phục, nguyên nhân chung và hành động phòng ngừa tái diễn. Tránh chỉ đếm số sự cố mà không xem mức độ và tác động.

### 10.6. Actions and decisions

Mỗi hành động trọng yếu nên có owner, due date, trạng thái, mức độ, phụ thuộc, bằng chứng đóng và quyết định cần thiết. Dashboard nên làm nổi bật hành động quá hạn có tác động đến residual risk hoặc appetite.

## 11. Thiết kế biểu đồ và cách trình bày

Chọn biểu đồ theo câu hỏi, không chọn chỉ vì biểu đồ trông đẹp.

| Nhu cầu | Cách trình bày phù hợp | Lưu ý |
|---|---|---|
| So sánh residual risk với appetite | Thanh ngưỡng hoặc bullet chart | Hiển thị giới hạn và đơn vị |
| Xu hướng theo thời gian | Line chart | Ghi kỳ, thay đổi phương pháp và sự kiện lớn |
| Phân bố rủi ro theo likelihood/impact | Heatmap | Nêu rõ thang đo và số lượng record |
| So sánh nhóm rủi ro | Bar chart | Dùng cùng định nghĩa và mẫu số |
| Theo dõi action theo trạng thái | Stacked bar hoặc bảng ưu tiên | Làm nổi bật action quá hạn nghiêm trọng |
| Phân tích tập trung | Dependency map hoặc bảng theo CSP/region | Không biến sơ đồ phức tạp thành trang trí |
| Trạng thái control testing | Bảng hoặc thanh theo outcome | Tách pass, fail, not tested, blocked |
| Chất lượng dữ liệu | Data freshness/coverage panel | Hiển thị nguồn và thời điểm cập nhật |

### Nguyên tắc trực quan

- Dùng tiêu đề nói rõ thông điệp, ví dụ “Ba rủi ro vượt appetite trong hai kỳ liên tiếp”.
- Ghi đơn vị, kỳ và phạm vi.
- Dùng màu nhất quán và có nhãn chữ để hỗ trợ người khó phân biệt màu.
- Không dùng quá nhiều màu cảnh báo khiến mọi thứ đều có vẻ khẩn cấp.
- Sắp xếp theo mức độ cần chú ý và quyết định.
- Hiển thị xu hướng cùng trạng thái hiện tại.
- Đặt ngoại lệ và giới hạn gần chỉ số liên quan.
- Không cắt trục hoặc thay đổi thang khiến chênh lệch bị phóng đại.
- Hạn chế biểu đồ tròn khi cần so sánh nhiều nhóm hoặc nhiều kỳ.
- Có bảng chi tiết hoặc drill-down cho người cần điều tra.

### Màu không thay thế giải thích

Màu xanh, vàng, đỏ chỉ là cách mã hóa trạng thái. Mỗi trạng thái phải có ngưỡng và định nghĩa. Cần có trạng thái “không đủ dữ liệu” hoặc “chưa xác minh” để tránh coi dữ liệu vắng mặt là tình trạng tốt.

## 12. Định nghĩa chỉ số và từ điển dữ liệu

Mỗi chỉ số cần một metric definition record. Nếu nhiều đơn vị dùng cùng một tên nhưng công thức khác nhau, dashboard tổng hợp sẽ không đáng tin cậy.

### Các trường cần có

| Trường | Nội dung |
|---|---|
| Metric ID/name | Mã và tên duy nhất |
| Type | KPI, KRI, control/assurance metric hoặc context metric |
| Purpose | Câu hỏi hoặc quyết định mà chỉ số hỗ trợ |
| Linked risk/objective | Rủi ro hoặc mục tiêu liên quan |
| Definition | Định nghĩa chính xác |
| Formula | Công thức, tử số, mẫu số và quy tắc làm tròn |
| Unit | %, số lượng, thời gian, tiền tệ hoặc mức phân loại |
| Scope/population | Đối tượng và phạm vi |
| Source system | Nguồn dữ liệu có thẩm quyền |
| Data owner | Người chịu trách nhiệm dữ liệu |
| Metric owner | Người chịu trách nhiệm diễn giải và hành động |
| Frequency | Chu kỳ đo và cập nhật |
| Thresholds | Warning, tolerance và limit |
| Direction | Tăng hay giảm là tốt/xấu và trong điều kiện nào |
| Exclusions | Bản ghi bị loại và lý do |
| Quality rules | Kiểm tra đầy đủ, hợp lệ và trùng lặp |
| Confidence/limitations | Mức tin cậy và giới hạn |
| Version/effective date | Phiên bản và ngày hiệu lực |

### Ví dụ định nghĩa

**Tên:** Tài khoản đặc quyền không có MFA  
**Loại:** KRI  
**Định nghĩa:** Số tài khoản đặc quyền đang hoạt động thuộc phạm vi nhưng chưa đáp ứng phương thức MFA được phê duyệt tại thời điểm chụp dữ liệu.  
**Tử số:** Số tài khoản đặc quyền trong phạm vi không đáp ứng MFA.  
**Mẫu số tham chiếu:** Tổng số tài khoản đặc quyền đang hoạt động thuộc phạm vi.  
**Nguồn:** IAM inventory và báo cáo cấu hình MFA.  
**Owner:** IAM control owner.  
**Tần suất:** Hằng ngày hoặc theo mức độ trọng yếu.  
**Ngưỡng:** Theo appetite và chính sách tổ chức; ví dụ minh họa là không cho phép tài khoản đặc quyền không có MFA, trừ ngoại lệ được phê duyệt.  
**Hành động:** Điều tra, chặn hoặc khắc phục; ghi ngoại lệ và chuyển cấp nếu vượt giới hạn.

Tỷ lệ phần trăm cần được trình bày cùng số lượng tuyệt đối. Ví dụ 1% của 100 tài khoản khác với 1% của 100.000 tài khoản; mức trọng yếu của các tài khoản cũng có thể khác nhau.

## 13. Chất lượng dữ liệu và độ tin cậy

Dashboard chỉ đáng tin khi dữ liệu đủ tốt cho quyết định. Chất lượng dữ liệu cần được xem là một phần của dashboard, không phải việc kỹ thuật ẩn phía sau.

### Các chiều chất lượng

- **Completeness:** có đủ bản ghi và trường cần thiết không?
- **Accuracy:** dữ liệu có phản ánh đúng thực tế không?
- **Consistency:** các nguồn có dùng cùng định nghĩa và phạm vi không?
- **Timeliness:** dữ liệu có đủ mới cho quyết định không?
- **Validity:** giá trị có tuân thủ định dạng và miền hợp lệ không?
- **Uniqueness:** có bản ghi trùng lặp không?
- **Traceability:** có thể lần từ chỉ số về nguồn và cách biến đổi không?

### Hiển thị độ mới

Mỗi chỉ số nên có:

- Thời điểm dữ liệu được tạo.
- Thời điểm dữ liệu được tải vào dashboard.
- Khoảng thời gian mà dữ liệu phản ánh.
- Chu kỳ cập nhật dự kiến.
- Trạng thái đồng bộ hoặc lỗi nguồn.

Ví dụ, dashboard cập nhật lúc 09:00 nhưng dữ liệu vulnerability mới nhất từ ba ngày trước. Người xem cần biết độ trễ đó trước khi kết luận rằng số lỗ hổng hiện tại đang ổn định.

### Mức tin cậy

Có thể sử dụng nhãn định tính như cao, trung bình, thấp hoặc chưa xác minh, dựa trên tiêu chí nội bộ:

| Mức | Điều kiện minh họa |
|---|---|
| Cao | Nguồn có thẩm quyền, phạm vi đầy đủ, quy trình kiểm tra và đối soát đã vận hành |
| Trung bình | Nguồn đáng tin nhưng còn giới hạn về phạm vi, độ mới hoặc kiểm tra |
| Thấp | Dữ liệu tổng hợp thủ công, thiếu một phần hoặc chưa được xác minh |
| Chưa xác minh | Chưa có đủ căn cứ để đánh giá chất lượng |

Đây là nhãn quản trị, không phải xác suất thống kê. Tổ chức cần định nghĩa tiêu chí cụ thể và không nên gán mức tin cậy chỉ theo cảm nhận.

## 14. Tích hợp dữ liệu từ nhiều hệ thống

Executive risk dashboard thường cần dữ liệu từ nhiều nền tảng:

- Risk register và control register.
- GRC platform hoặc hệ thống quản lý tuân thủ.
- SIEM/SOC và incident management.
- Vulnerability management và asset inventory.
- IAM/PAM và cloud security posture.
- Vendor management và supplier assurance.
- BCP/DR, availability và service management.
- Audit findings và remediation tracking.
- Finance/Procurement cho chi phí và hợp đồng.

### Kiến trúc dữ liệu tham khảo

~~~mermaid
flowchart LR
    A[Risk register] --> D[Data integration and validation]
    B[Control and assurance] --> D
    C[SOC, incidents and vulnerabilities] --> D
    E[Vendor and cloud data] --> D
    F[Compliance and audit findings] --> D
    G[BCP, SLA and service metrics] --> D
    D --> H[Metric definitions and aggregation]
    H --> I[Executive risk dashboard]
    I --> J[Decision and action register]
    J --> A
~~~

Luồng dữ liệu cần có kiểm soát về quyền truy cập, chất lượng, mapping ID, xử lý bản ghi trùng, thời gian cập nhật và lịch sử thay đổi. Không nên tích hợp dữ liệu bằng cách ghép tên tự do nếu có thể dùng mã định danh ổn định cho risk, control, asset, vendor và action.

### Quản lý dữ liệu tổng hợp

Khi tổng hợp, cần:

- Duy trì nguồn dữ liệu gốc và lineage.
- Ghi công thức biến đổi và quy tắc mapping.
- Kiểm tra số lượng bản ghi trước và sau tích hợp.
- Đối chiếu tổng hợp với báo cáo nguồn.
- Ghi nhận nguồn lỗi hoặc chưa đồng bộ.
- Tránh ghi đè dữ liệu lịch sử mà không có version.
- Có quy trình xử lý metric bị thay đổi định nghĩa.

## 15. Quản trị dashboard và trách nhiệm

Dashboard cần có owner và quy trình quản trị như một sản phẩm thông tin quan trọng.

| Vai trò | Trách nhiệm |
|---|---|
| Executive sponsor | Xác định mục tiêu sử dụng, quyết định và mức thông tin cần nhận |
| Dashboard owner | Chịu trách nhiệm tổng thể về nội dung, lịch phát hành và cải tiến |
| CRO/Head of Risk hoặc risk function | Định nghĩa phương pháp, taxonomy, appetite và quy tắc tổng hợp |
| CISO/Security leadership | Cung cấp thông tin rủi ro an toàn thông tin và diễn giải chuyên môn |
| Metric owner | Xác nhận định nghĩa, ngưỡng, diễn giải và hành động |
| Data owner | Chịu trách nhiệm nguồn, chất lượng và quyền sử dụng dữ liệu |
| Data/BI team | Tích hợp, mô hình hóa, hiển thị và vận hành nền tảng |
| Risk owner | Xác nhận rủi ro, xu hướng, treatment và residual risk |
| Control owner | Cung cấp trạng thái, bằng chứng và ngoại lệ kiểm soát |
| Assurance/Internal Audit | Cung cấp kết quả độc lập theo phạm vi và mandate |
| Executive committee/Board | Xem xét, challenge và đưa ra quyết định theo thẩm quyền |

### RACI tham khảo

| Hoạt động | Dashboard owner | Risk function | Data/BI | Metric owner | Executive |
|---|---|---|---|---|---|
| Xác định mục tiêu dashboard | R | C | I | C | A |
| Chọn chỉ số và ngưỡng | C | A/R | C | R/C | I hoặc A theo thẩm quyền |
| Định nghĩa nguồn và dữ liệu | C | C | R | A/R | I |
| Xác nhận risk narrative | C | R | I | A/R | I |
| Kiểm tra chất lượng dữ liệu | A | C | R | R | I |
| Phát hành dashboard | A/R | C | R | C | I |
| Xem xét và quyết định | C | C | I | C | A/R |
| Theo dõi action | C | R/C | I | A/R | I hoặc A theo mức |

RACI phải được điều chỉnh theo cơ cấu tổ chức. Người quản lý chỉ số không nên tự thay đổi định nghĩa hoặc ngưỡng mà không có quy trình phê duyệt và lịch sử phiên bản.

## 16. Nhịp báo cáo và escalation

Tần suất dashboard phụ thuộc vào tốc độ thay đổi của rủi ro và nhu cầu quyết định.

| Nhịp | Nội dung điển hình | Người dùng |
|---|---|---|
| Liên tục/hằng ngày | Sự cố nghiêm trọng, breach, cảnh báo quan trọng | SOC, CISO, service owner |
| Hằng tuần | Rủi ro mới, action quá hạn, chỉ số vượt ngưỡng | Risk/security leadership, business owner |
| Hằng tháng | Top risks, KRI trend, control status, vendor issues | Executive leadership |
| Hằng quý | Appetite, concentration, residual risk, assurance, chiến lược treatment | Risk committee/Board |
| Theo sự kiện | Sự cố lớn, thay đổi luật, nhà cung cấp hoặc kiến trúc | Cấp quản lý có thẩm quyền |

### Quy tắc escalation

Một chỉ số vượt ngưỡng cần dẫn đến quy trình rõ ràng:

1. Xác minh dữ liệu và phạm vi.
2. Thông báo metric owner và risk owner.
3. Đánh giá tác động và thời gian vượt ngưỡng.
4. Kích hoạt biện pháp tạm thời nếu cần.
5. Chuyển cấp theo severity và appetite.
6. Ghi quyết định, owner và deadline.
7. Theo dõi đến khi xử lý hoặc được chấp nhận đúng thẩm quyền.

Dashboard không nên chỉ tô đỏ một ô mà không cho biết ai phải làm gì. Mỗi breach trọng yếu cần có hành động, thời hạn và cấp quyết định.

## 17. Decision log và theo dõi hành động

Dashboard cần kết nối với decision log hoặc action register để quyết định của lãnh đạo có thể theo dõi qua thời gian.

Một decision record nên có:

- Decision ID và ngày quyết định.
- Cuộc họp hoặc cấp phê duyệt.
- Risk ID hoặc vấn đề liên quan.
- Bối cảnh và bằng chứng đã xem xét.
- Các lựa chọn được cân nhắc.
- Quyết định và lý do.
- Người phê duyệt và thẩm quyền.
- Owner thực hiện và deadline.
- Điều kiện hoặc giả định.
- Ngày xem xét lại và kết quả.

### Ví dụ

Dashboard cho thấy rủi ro từ một CSP trọng yếu vượt appetite do có hai finding nghiêm trọng quá hạn và chưa kiểm thử exit. Executive committee quyết định:

- Giới hạn mở rộng workload mới trên CSP đó.
- Yêu cầu vendor owner có kế hoạch khắc phục trong 30 ngày.
- Yêu cầu kiến trúc đánh giá phương án giảm phụ thuộc.
- Bổ sung kiểm thử export/restore.
- Xem xét lại residual risk tại kỳ họp tiếp theo.

Dashboard ở kỳ sau cần hiển thị tiến độ từng quyết định, bằng chứng hoàn thành và việc rủi ro đã giảm hay chưa.

## 18. Bảo mật và quyền truy cập dashboard

Dashboard có thể chứa thông tin nhạy cảm về điểm yếu, nhà cung cấp, sự cố, dữ liệu khách hàng, mức độ phơi nhiễm và kế hoạch khắc phục. Cần bảo vệ như một tài sản thông tin.

Kiểm soát cần xem xét:

- Phân quyền theo vai trò và nhu cầu công việc.
- Tách dashboard board-level khỏi dashboard vận hành chi tiết.
- MFA/SSO và quản lý vòng đời người dùng.
- Log truy cập, tải xuống và thay đổi cấu hình.
- Hạn chế export và chia sẻ link.
- Che hoặc tổng hợp dữ liệu cá nhân khi không cần nhận diện.
- Phân loại và gắn nhãn tài liệu.
- Bảo vệ dữ liệu khi lưu và truyền.
- Quy định retention và xử lý bản xuất.
- Rà soát quyền truy cập theo chu kỳ.

Không nên đưa thông tin có thể hỗ trợ tấn công, bí mật truy cập hoặc chi tiết lỗ hổng khai thác lên dashboard phân phối rộng. Lãnh đạo có thể nhận thông tin về mức độ, phạm vi và hành động mà không cần xem chi tiết kỹ thuật nhạy cảm.

## 19. Thiết kế cho tính dễ hiểu và khả năng tiếp cận

Người xem dashboard có thể không phải chuyên gia an ninh thông tin. Ngôn ngữ cần tập trung vào tác động và quyết định.

### Cách viết risk narrative

Một risk narrative ngắn có thể gồm:

- **Sự kiện:** điều gì có thể xảy ra hoặc đã xảy ra?
- **Nguyên nhân:** điều kiện nào làm tăng khả năng?
- **Tác động:** mục tiêu, khách hàng hoặc dịch vụ nào bị ảnh hưởng?
- **Trạng thái:** residual risk so với appetite và xu hướng.
- **Hành động:** đang làm gì, ai chịu trách nhiệm và khi nào?
- **Quyết định:** lãnh đạo cần phê duyệt hoặc hỗ trợ điều gì?

Ví dụ diễn đạt:

“Rủi ro truy cập đặc quyền trên nền tảng cloud đang tăng do một số tài khoản dịch vụ chưa có owner và quyền chưa được rà soát. Rủi ro hiện vượt ngưỡng nội bộ ở hai môi trường production. IAM owner đang giới hạn quyền và xác định chủ sở hữu; cần phê duyệt nguồn lực để hoàn tất rà soát và kiểm thử trong kỳ này.”

Cách viết này giúp người đọc hiểu nguyên nhân, ảnh hưởng và quyết định. Tránh dùng thuật ngữ kỹ thuật không giải thích hoặc chỉ nêu “risk score 16”.

### Khả năng tiếp cận

- Không dựa hoàn toàn vào màu sắc.
- Dùng nhãn, biểu tượng và mô tả rõ.
- Bảo đảm độ tương phản và cỡ chữ phù hợp.
- Cung cấp bảng dữ liệu tương đương cho biểu đồ.
- Dùng định dạng ngày, giờ và đơn vị nhất quán.
- Giải thích từ viết tắt và thuật ngữ chuyên môn.

## 20. Sai lệch và giới hạn khi diễn giải dashboard

Dashboard có thể tạo cảm giác chắc chắn hơn thực tế nếu không quản lý giới hạn.

### Các nguy cơ thường gặp

- **False precision:** điểm số có nhiều chữ số nhưng đầu vào chủ yếu là ước lượng.
- **Aggregation masking:** điểm tổng hợp che khuất một rủi ro nghiêm trọng.
- **Survivorship bias:** chỉ báo cáo hệ thống có dữ liệu, bỏ qua hệ thống chưa kết nối.
- **Metric gaming:** đơn vị tối ưu chỉ số thay vì giảm rủi ro.
- **Stale data:** dữ liệu cũ vẫn được hiển thị như trạng thái hiện tại.
- **Inconsistent definitions:** các đơn vị tính cùng chỉ số theo cách khác nhau.
- **Color bias:** người xem chú ý màu hơn nội dung và bối cảnh.
- **Overloaded dashboard:** quá nhiều chỉ số làm giảm khả năng nhận biết vấn đề.
- **Correlation confusion:** hai chỉ số cùng thay đổi không chứng minh quan hệ nhân quả.
- **Control-count bias:** nhiều kiểm soát không đồng nghĩa kiểm soát hiệu quả.

### Cách giảm sai lệch

- Ghi định nghĩa, phạm vi và nguồn cho mỗi chỉ số.
- Hiển thị độ mới, độ bao phủ và mức tin cậy.
- Cho phép drill-down đến risk record và bằng chứng.
- Kết hợp số lượng tuyệt đối, tỷ lệ và mức trọng yếu.
- Dùng narrative để giải thích biến động.
- Kiểm tra dashboard với người dùng và quyết định thực tế.
- Ghi nhận các hệ thống hoặc nguồn dữ liệu chưa được bao phủ.
- Rà soát chỉ số có thể bị thao túng hoặc tạo hành vi không mong muốn.

## 21. Quy trình xây dựng executive risk dashboard

Một quy trình triển khai có thể gồm:

1. **Xác định quyết định:** phỏng vấn board, executive và risk committee về câu hỏi họ cần trả lời.
2. **Xác định phạm vi:** rủi ro, mục tiêu, đơn vị, dịch vụ và thời gian.
3. **Chọn risk taxonomy:** thống nhất cách phân nhóm và liên kết.
4. **Xây metric catalogue:** chọn KPI, KRI, assurance metric và định nghĩa.
5. **Xác định appetite và thresholds:** phê duyệt warning, tolerance và limit.
6. **Lập bản đồ nguồn:** xác định system of record, data owner và lineage.
7. **Đánh giá chất lượng dữ liệu:** kiểm tra completeness, accuracy, consistency và timeliness.
8. **Thiết kế mô hình tổng hợp:** xử lý quan hệ, trùng lặp, common cause và concentration.
9. **Thiết kế giao diện:** chọn biểu đồ, narrative, drill-down và quyền truy cập.
10. **Kiểm thử:** đối chiếu số liệu với nguồn và thử các tình huống vượt ngưỡng.
11. **Thí điểm:** sử dụng trong một số kỳ họp và thu thập phản hồi.
12. **Phê duyệt và vận hành:** ban hành owner, cadence, escalation và decision log.
13. **Cải tiến:** rà soát chỉ số, định nghĩa và giá trị ra quyết định.

~~~mermaid
flowchart TD
    A[Quyết định cần hỗ trợ] --> B[Phạm vi và risk taxonomy]
    B --> C[Metric catalogue và appetite]
    C --> D[Data sources và ownership]
    D --> E[Data quality và lineage]
    E --> F[Aggregation và analysis]
    F --> G[Dashboard design và access]
    G --> H[Validation và pilot]
    H --> I[Governance, cadence và escalation]
    I --> J[Decision log và continuous improvement]
    J --> C
~~~

## 22. Ví dụ thực hành: dashboard rủi ro an toàn thông tin cấp điều hành

Một doanh nghiệp cung cấp dịch vụ số có ba nhóm hệ thống trọng yếu: nền tảng thanh toán, CRM cloud và hệ thống dữ liệu phân tích. Ban điều hành cần xem tình trạng rủi ro mỗi tháng và quyết định nguồn lực xử lý.

### Phạm vi

Dashboard bao gồm:

- Rủi ro truy cập đặc quyền và danh tính.
- Lỗ hổng nghiêm trọng trên hệ thống production.
- Sự cố dữ liệu và quyền riêng tư.
- Availability của dịch vụ thanh toán.
- Rủi ro CSP và nhà cung cấp trọng yếu.
- Finding assurance và action quá hạn.

### Metric catalogue minh họa

| Chỉ số | Loại | Ngưỡng minh họa | Owner | Hành động |
|---|---|---|---|---|
| Tài khoản đặc quyền không có MFA | KRI | Không cho phép ngoại lệ chưa phê duyệt | IAM owner | Khắc phục hoặc chuyển cấp |
| Lỗ hổng nghiêm trọng quá SLA trên production | KRI | Ngưỡng theo vulnerability policy | Vulnerability owner | Ưu tiên patch/mitigation |
| Availability của thanh toán | KPI/KRI | Theo SLA và tolerance dịch vụ | Service owner | Kích hoạt incident/continuity review |
| Finding CSP trọng yếu quá hạn | KRI | Không để quá hạn nếu chưa có quyết định | Vendor owner | Escalate và yêu cầu remediation |
| Control testing coverage | Assurance metric | Theo kế hoạch assurance | Control assurance owner | Bổ sung kiểm tra phạm vi thiếu |
| Action rủi ro cao quá hạn | KRI | Theo ngưỡng đã phê duyệt | Risk owner | Escalate và đánh giá residual risk |

Các ngưỡng cụ thể phải được phê duyệt theo appetite, nghĩa vụ và mức độ trọng yếu. Bảng trên chỉ minh họa cách liên kết chỉ số với owner và hành động.

### Tóm tắt kỳ báo cáo

- Rủi ro truy cập đặc quyền tăng do một nhóm tài khoản dịch vụ chưa được gán owner.
- Hai lỗ hổng nghiêm trọng trên hệ thống production đã vượt SLA; một hệ thống đã có biện pháp giảm thiểu tạm thời.
- Availability thanh toán đạt mục tiêu trong kỳ nhưng có một sự cố gần ngưỡng tolerance.
- Một finding CSP chưa đóng đúng hạn; nhà cung cấp đã cam kết kế hoạch xử lý.
- Coverage kiểm tra kiểm soát đạt kế hoạch, nhưng một số hệ thống mới chưa có bằng chứng trong kỳ.
- Ba hành động rủi ro cao quá hạn cần lãnh đạo gỡ vướng nguồn lực.

### Quyết định cần đưa ra

1. Phê duyệt nguồn lực xử lý lỗ hổng trên production.
2. Yêu cầu IAM owner hoàn thành danh mục tài khoản dịch vụ và xác định owner.
3. Giới hạn triển khai workload mới trên CSP đang có finding quá hạn cho đến khi có bằng chứng khắc phục.
4. Yêu cầu service owner cập nhật phương án phục hồi thanh toán.
5. Giao risk function rà soát dữ liệu thiếu của hệ thống mới trước kỳ tiếp theo.

Dashboard cần theo dõi các quyết định này qua các kỳ tiếp theo và cập nhật residual risk dựa trên bằng chứng thực tế.

## 23. Mẫu executive risk dashboard specification

Trước khi xây dashboard, có thể lập đặc tả:

| Trường | Nội dung |
|---|---|
| Dashboard name | Tên dashboard |
| Executive sponsor | Người bảo trợ và cấp phê duyệt |
| Audience | Board, committee, executive hoặc business owner |
| Decision objectives | Các quyết định cần hỗ trợ |
| Scope | Rủi ro, đơn vị, hệ thống và kỳ |
| Risk taxonomy | Cách phân nhóm rủi ro |
| Appetite/limits | Appetite, tolerance, warning và breach thresholds |
| Metric catalogue | Danh sách KPI, KRI và assurance metrics |
| Metric definitions | Công thức, đơn vị, phạm vi và hướng diễn giải |
| Data sources | System of record và data lineage |
| Data owners | Người chịu trách nhiệm dữ liệu |
| Metric owners | Người diễn giải và hành động |
| Aggregation rules | Quy tắc tổng hợp và xử lý trùng lặp |
| Data quality | Coverage, freshness, confidence và limitations |
| Visualization | Trang, biểu đồ, narrative và drill-down |
| Access model | Vai trò, quyền xem, export và chia sẻ |
| Cadence | Tần suất cập nhật và báo cáo |
| Escalation | Điều kiện, người nhận và thời hạn |
| Decision/action log | Cách ghi quyết định và theo dõi |
| Review/version | Ngày rà soát và quản lý thay đổi |

## 24. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách cải thiện |
|---|---|---|
| Bắt đầu từ biểu đồ thay vì quyết định | Dashboard đẹp nhưng ít giá trị quản trị | Xác định người dùng và quyết định trước |
| Chỉ hiển thị điểm rủi ro tổng thể | Che khuất rủi ro nghiêm trọng hoặc tập trung | Có top risks, breach và drill-down |
| Trộn KPI và KRI | Nhầm hiệu suất tốt với rủi ro thấp | Gắn loại chỉ số và giải thích |
| Không định nghĩa ngưỡng | Màu trạng thái mang tính chủ quan | Liên kết appetite, tolerance và limit |
| Dùng dữ liệu cũ mà không cảnh báo | Lãnh đạo ra quyết định trên trạng thái lỗi thời | Hiển thị freshness và nguồn |
| Coi dữ liệu thiếu là xanh | Tạo kết luận sai về mức kiểm soát | Dùng trạng thái unknown/not verified |
| Cộng điểm rủi ro cơ học | Tạo tổng điểm sai và đếm trùng | Phân tích dependency, common cause và scenario |
| Quá nhiều chỉ số | Người xem bỏ lỡ tín hiệu quan trọng | Ưu tiên chỉ số theo quyết định |
| Không có owner cho metric | Không ai chịu trách nhiệm khi vượt ngưỡng | Gán metric owner và data owner |
| Không gắn breach với hành động | Dashboard chỉ cảnh báo mà không tạo thay đổi | Ghi action, deadline và escalation |
| Chỉ báo cáo tỷ lệ, không có số tuyệt đối | Che quy mô và mức trọng yếu | Hiển thị cả count, percentage và scope |
| Không quản lý quyền truy cập | Lộ thông tin nhạy cảm về rủi ro và hệ thống | RBAC, logging và hạn chế export |
| Thay đổi công thức mà không version | Xu hướng giữa các kỳ không còn so sánh được | Metric versioning và thông báo thay đổi |
| Không kiểm tra giá trị sử dụng | Dashboard tiếp tục tồn tại dù không hỗ trợ quyết định | Thu phản hồi và đo quyết định/action phát sinh |

## Tự kiểm tra

Trước khi phát hành dashboard cho lãnh đạo, hãy tự hỏi:

- Dashboard có hỗ trợ các quyết định cụ thể đã xác định không?
- Người dùng và cấp độ chi tiết có phù hợp không?
- Rủi ro trọng yếu và breach appetite có được làm nổi bật không?
- KPI, KRI và assurance metric có được phân biệt không?
- Mỗi metric có định nghĩa, nguồn, owner, ngưỡng và tần suất không?
- Dữ liệu có đủ mới, đầy đủ, chính xác và truy xuất được không?
- Có hiển thị nguồn chưa cập nhật hoặc phạm vi chưa bao phủ không?
- Quy tắc aggregation có tránh đếm trùng và che khuất concentration không?
- Xu hướng có thể so sánh giữa các kỳ và giải thích được biến động không?
- Mỗi breach trọng yếu có owner, hành động, deadline và escalation không?
- Dashboard có bảo vệ dữ liệu nhạy cảm và giới hạn quyền truy cập không?
- Quyết định của lãnh đạo có được ghi lại và theo dõi đến kết quả không?

Nếu câu trả lời còn thiếu, cần ghi nhận giới hạn và hoàn thiện trước khi dùng dashboard làm căn cứ cho quyết định trọng yếu. Một dashboard đáng tin phải thể hiện cả điều tổ chức biết, điều chưa biết và hành động cần thực hiện.

## Kết luận

Executive risk dashboard chuyển thông tin từ risk register, kiểm soát, sự cố, assurance, nhà cung cấp và tuân thủ thành bức tranh phục vụ quyết định của lãnh đạo. Thiết kế cần bắt đầu từ câu hỏi quản trị, phân tầng người dùng, chọn KPI/KRI phù hợp, liên kết ngưỡng với risk appetite và trình bày xu hướng, ngoại lệ, hành động cùng người chịu trách nhiệm.

Độ tin cậy của dashboard phụ thuộc vào định nghĩa chỉ số, nguồn dữ liệu, độ mới, độ bao phủ, quy tắc tổng hợp và quản trị quyền truy cập. Không nên để điểm số hoặc màu sắc che khuất bất định, dữ liệu thiếu, rủi ro tập trung hay deficiency trọng yếu. Khi dashboard được nối với escalation, decision log và theo dõi remediation, nó trở thành công cụ giúp ban quản lý giám sát rủi ro và giải trình về các quyết định đã đưa ra.
