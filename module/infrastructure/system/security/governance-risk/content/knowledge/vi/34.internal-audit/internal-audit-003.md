# Audit risk assessment

## Mở đầu: kiểm toán nội bộ cần chọn đúng nơi để tạo giá trị

Một tổ chức đang mở rộng dịch vụ số, chuyển nhiều hệ thống lên đám mây và sử dụng thêm nhà cung cấp xử lý dữ liệu khách hàng. Bộ phận kiểm toán nội bộ chỉ có nguồn lực để thực hiện một số cuộc kiểm toán trong năm. Nếu lập kế hoạch bằng cách lặp lại danh sách năm trước hoặc chia đều số cuộc kiểm toán cho từng đơn vị, những thay đổi có ảnh hưởng lớn đến mục tiêu tổ chức có thể không được xem xét kịp thời. Ngược lại, nếu chỉ chọn các vấn đề đang gây chú ý, kế hoạch có thể bỏ qua những rủi ro âm thầm nhưng có tác động nghiêm trọng như quyền truy cập đặc quyền, khả năng phục hồi, phụ thuộc nhà cung cấp hoặc chất lượng dữ liệu.

**Audit risk assessment (đánh giá rủi ro kiểm toán)** là quá trình kiểm toán nội bộ thu thập và phân tích thông tin về mục tiêu, hoạt động, rủi ro, kiểm soát và thay đổi của tổ chức để xác định nơi cần ưu tiên hoạt động bảo đảm và tư vấn. Kết quả giúp xây dựng kế hoạch kiểm toán dựa trên rủi ro, xác định phạm vi từng cuộc kiểm toán, lựa chọn mục tiêu và phân bổ nguồn lực phù hợp.

Trong module **SECURITY_GOVERNANCE_RISK**, đánh giá rủi ro kiểm toán nội bộ giúp kiểm tra độc lập cách tổ chức quản trị rủi ro an toàn thông tin: từ nhận diện tài sản, khẩu vị rủi ro, chính sách, kiểm soát, quản lý ngoại lệ đến bằng chứng và giám sát. Kiểm toán nội bộ cần hiểu các rủi ro có thể ảnh hưởng đến mục tiêu của tổ chức, đánh giá mức độ quan trọng và xem xét những hoạt động bảo đảm đã có để xác định khoảng trống cần kiểm toán.

Đánh giá rủi ro kiểm toán không phải là việc kiểm toán viên tự quản lý rủi ro thay cho ban điều hành. Ban quản lý chịu trách nhiệm nhận diện và xử lý rủi ro; kiểm toán nội bộ đánh giá độc lập cách các trách nhiệm đó được thực hiện. Kiểm toán viên sử dụng đánh giá rủi ro để quyết định ưu tiên, phạm vi và phương pháp kiểm toán, đồng thời duy trì thái độ hoài nghi nghề nghiệp khi thông tin do đơn vị được kiểm toán cung cấp chưa đầy đủ hoặc chưa được xác minh.

## 1. Audit risk assessment là gì?

Audit risk assessment là quá trình có hệ thống nhằm hiểu bối cảnh, xác định các đối tượng có thể kiểm toán, đánh giá rủi ro liên quan và xếp thứ tự ưu tiên cho hoạt động kiểm toán nội bộ. Quá trình có thể được thực hiện ở hai cấp độ liên kết với nhau:

1. **Đánh giá rủi ro ở cấp tổ chức hoặc audit universe:** xác định lĩnh vực, quy trình, đơn vị, hệ thống và chủ đề nào cần được đưa vào kế hoạch kiểm toán.
2. **Đánh giá rủi ro ở cấp cuộc kiểm toán (engagement risk assessment):** khi đã chọn một cuộc kiểm toán, xác định rủi ro cụ thể, mục tiêu, phạm vi, tiêu chí và thủ tục cần thực hiện.

Ví dụ, đánh giá cấp tổ chức có thể xếp quản lý truy cập đặc quyền vào nhóm ưu tiên cao vì hệ thống chứa dữ liệu nhạy cảm và có nhiều thay đổi. Khi triển khai cuộc kiểm toán về quản lý truy cập, nhóm kiểm toán đánh giá chi tiết các rủi ro như cấp quyền không được phê duyệt, tài khoản nghỉ việc chưa bị thu hồi, rà soát quyền không đầy đủ và nhật ký không đủ để phát hiện lạm dụng.

### 1.1. Phân biệt rủi ro tổ chức và rủi ro kiểm toán

Hai khái niệm có liên hệ nhưng không đồng nghĩa:

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Organizational risk | Rủi ro có thể ảnh hưởng đến mục tiêu, hoạt động, tài sản hoặc nghĩa vụ của tổ chức | Tài khoản đặc quyền bị chiếm đoạt làm lộ dữ liệu khách hàng |
| Audit universe risk assessment | Đánh giá lĩnh vực nào có mức phơi nhiễm hoặc tầm quan trọng cao để ưu tiên kiểm toán | Quản lý danh tính được xếp ưu tiên cao trong kế hoạch năm |
| Engagement risk assessment | Đánh giá các rủi ro cụ thể cần xem xét trong một cuộc kiểm toán | Quy trình cấp quyền có thể thiếu phê duyệt và không được rà soát đúng hạn |
| Audit engagement risk | Rủi ro cuộc kiểm toán không đạt mục tiêu, đưa ra kết luận không phù hợp hoặc không phát hiện vấn đề trọng yếu | Phạm vi lấy mẫu bỏ sót tài khoản dịch vụ có quyền cao |

Khi nói về audit risk assessment trong lập kế hoạch kiểm toán nội bộ, trọng tâm thường là đánh giá rủi ro của audit universe để quyết định ưu tiên. Khi chuẩn bị một engagement, kiểm toán viên tiếp tục đánh giá rủi ro cụ thể và rủi ro rằng thủ tục kiểm toán có thể không cung cấp đủ bằng chứng.

### 1.2. Mục tiêu của đánh giá

Đánh giá rủi ro kiểm toán cần giúp trả lời:

- Những mục tiêu và hoạt động nào quan trọng nhất đối với tổ chức?
- Rủi ro nào có thể cản trở việc đạt mục tiêu hoặc gây tổn thất đáng kể?
- Những thay đổi nào làm mức phơi nhiễm tăng lên?
- Kiểm soát và hoạt động bảo đảm hiện có có đáng tin cậy không?
- Lĩnh vực nào chưa được kiểm toán trong thời gian phù hợp?
- Cuộc kiểm toán nào cần ưu tiên và vì sao?
- Cần kỹ năng, thời gian và nguồn lực nào để thực hiện?
- Có vấn đề nào cần báo cáo ngay cho lãnh đạo hoặc ủy ban kiểm toán không?

## 2. Vai trò của đánh giá rủi ro trong kiểm toán nội bộ

**Hướng nguồn lực vào vấn đề quan trọng.** Kiểm toán nội bộ thường có nguồn lực hữu hạn. Đánh giá rủi ro giúp ưu tiên các lĩnh vực có thể gây ảnh hưởng lớn đến mục tiêu, khách hàng, dữ liệu, hoạt động hoặc nghĩa vụ.

**Duy trì tính phù hợp của kế hoạch.** Công nghệ, chiến lược, nhân sự, nhà cung cấp và mối đe dọa thay đổi liên tục. Đánh giá rủi ro giúp kế hoạch phản ánh bối cảnh hiện tại.

**Tạo căn cứ giải thích lựa chọn kiểm toán.** Người đứng đầu kiểm toán nội bộ có thể trình bày vì sao một chủ đề được chọn, chủ đề khác được hoãn và rủi ro nào đang chưa được bao phủ.

**Xác định khoảng trống bảo đảm.** Tổ chức có thể đã có quản lý rủi ro, tuân thủ, kiểm soát chất lượng hoặc kiểm toán bên ngoài. Đánh giá rủi ro giúp xác định nơi còn thiếu đánh giá độc lập.

**Hỗ trợ xác định phạm vi và mục tiêu.** Đánh giá ở cấp engagement giúp tập trung thủ tục vào những rủi ro có khả năng làm thất bại mục tiêu kiểm toán.

**Cải thiện trao đổi với lãnh đạo.** Kết quả giúp thảo luận về khẩu vị rủi ro, vấn đề mới, mức độ chấp nhận, ưu tiên đầu tư và nhu cầu bảo đảm.

Đánh giá rủi ro không phải phép tính tạo ra một thứ hạng tuyệt đối. Nó là cơ sở để đưa ra quyết định chuyên môn, cần được cập nhật khi xuất hiện thông tin mới và cần giải thích rõ những giả định hoặc giới hạn.

## 3. Audit universe — phạm vi các đối tượng có thể kiểm toán

Audit universe là tập hợp các đơn vị, quy trình, chương trình, hệ thống, hoạt động, địa điểm, chủ đề hoặc mối quan hệ có thể được xem xét bởi kiểm toán nội bộ. Một audit universe hữu ích phải phản ánh cách tổ chức tạo giá trị và quản lý rủi ro, không chỉ là sơ đồ phòng ban.

### 3.1. Các cách cấu trúc audit universe

Tổ chức có thể phân nhóm theo:

- **Đơn vị tổ chức:** phòng ban, công ty con, chi nhánh hoặc đơn vị kinh doanh.
- **Quy trình:** quản lý truy cập, mua sắm, phát triển phần mềm, vận hành, xử lý dữ liệu và quản lý nhà cung cấp.
- **Hệ thống và công nghệ:** nền tảng định danh, hạ tầng đám mây, mạng, cơ sở dữ liệu, ứng dụng và hệ thống sao lưu.
- **Chủ đề rủi ro:** an ninh mạng, quyền riêng tư, gian lận, liên tục kinh doanh, tuân thủ và quản lý thay đổi.
- **Chương trình hoặc dự án:** chuyển đổi số, triển khai ERP, di chuyển đám mây hoặc sáp nhập.
- **Quan hệ bên thứ ba:** nhà cung cấp dịch vụ, đối tác xử lý dữ liệu và đơn vị thuê ngoài.
- **Địa điểm hoặc pháp nhân:** quốc gia, vùng, trung tâm dữ liệu và công ty thành viên.

Một đối tượng có thể xuất hiện trong nhiều góc nhìn. Ví dụ, quản lý danh tính vừa là quy trình, vừa là chủ đề an ninh mạng, vừa là dịch vụ công nghệ dùng chung. Cần định danh và liên kết để tránh đánh giá trùng hoặc bỏ sót.

### 3.2. Xây dựng audit universe

Một cách tiếp cận thực hành:

1. Thu thập chiến lược, mục tiêu, mô hình hoạt động và sơ đồ tổ chức.
2. Xác định quy trình, hệ thống, chương trình, tài sản và nhà cung cấp trọng yếu.
3. Đối chiếu với risk register, danh mục tài sản, bản đồ quy trình và thông tin tuân thủ.
4. Phỏng vấn lãnh đạo, chủ sở hữu quy trình, CISO, GRC và các chức năng bảo đảm.
5. Xác định đối tượng có thể kiểm toán và mối liên hệ giữa chúng.
6. Gán mã, mô tả, owner và phạm vi sơ bộ.
7. Xác nhận tính đầy đủ với các bên liên quan.
8. Thiết lập cơ chế cập nhật khi tổ chức thay đổi.

### 3.3. Audit universe không phải risk register

Risk register ghi nhận các rủi ro đã được tổ chức nhận diện và quản lý. Audit universe mô tả các đối tượng hoặc chủ đề mà kiểm toán nội bộ có thể xem xét. Một đối tượng trong audit universe có thể chứa nhiều rủi ro; một rủi ro có thể liên quan nhiều đối tượng. Kiểm toán nội bộ không nên chỉ dựa vào risk register vì sổ rủi ro có thể chưa đầy đủ, chưa cập nhật hoặc phản ánh nhận định của quản lý chưa được xác minh.

## 4. Thu thập thông tin để đánh giá rủi ro kiểm toán

Đánh giá cần kết hợp dữ liệu định lượng, thông tin định tính và trao đổi với các bên liên quan.

### 4.1. Nguồn thông tin nội bộ

- Chiến lược, mục tiêu và kế hoạch kinh doanh.
- Risk register, risk appetite và báo cáo rủi ro.
- Báo cáo sự cố, near miss và tổn thất.
- Kết quả kiểm toán trước, phát hiện chưa đóng và kế hoạch khắc phục.
- Báo cáo tuân thủ, pháp chế và quản lý chất lượng.
- Danh mục tài sản, dữ liệu, ứng dụng và nhà cung cấp.
- Kết quả kiểm thử xâm nhập, quét lỗ hổng và đánh giá bảo mật.
- Chỉ số vận hành, SLA, downtime và kết quả khôi phục.
- Thay đổi tổ chức, nhân sự chủ chốt và phân quyền.
- Báo cáo của SOC, incident response và threat intelligence.
- Khiếu nại khách hàng, phản ánh nhân viên và kết quả điều tra.
- Kế hoạch dự án, ngân sách và các sáng kiến chuyển đổi.

### 4.2. Nguồn thông tin bên ngoài

- Thay đổi pháp luật, quy định và yêu cầu ngành.
- Xu hướng tấn công và thông tin mối đe dọa.
- Sự cố công khai của các tổ chức tương tự.
- Thay đổi công nghệ và phụ thuộc nhà cung cấp.
- Rủi ro chuỗi cung ứng và địa chính trị có liên quan.
- Báo cáo ngành và thông tin từ hiệp hội chuyên môn.
- Ý kiến hoặc phát hiện từ cơ quan quản lý và đối tác.

Thông tin bên ngoài cần được kiểm tra nguồn, thời điểm và mức liên quan. Một sự cố của tổ chức khác không tự động chứng minh tổ chức đang chịu cùng mức rủi ro, nhưng có thể gợi ý kịch bản cần đánh giá.

### 4.3. Phỏng vấn và trao đổi với quản lý

Trao đổi có thể giúp hiểu mục tiêu, thay đổi, điểm nghẽn và nhận thức về rủi ro. Cần hỏi cả điều gì đang hoạt động tốt, điều gì có thể thất bại, các vấn đề chưa được báo cáo và những thay đổi dự kiến.

Không nên xem ý kiến của lãnh đạo hoặc chủ sở hữu rủi ro là bằng chứng duy nhất. Cần đối chiếu với dữ liệu, hồ sơ, quan sát và nguồn độc lập khi phù hợp.

### 4.4. Đánh giá chất lượng thông tin

Khi sử dụng dữ liệu, cần xem:

- Nguồn và người chịu trách nhiệm.
- Kỳ dữ liệu và mức độ mới.
- Phạm vi bao phủ và các bản ghi bị loại.
- Định nghĩa chỉ số và cách tính.
- Tính nhất quán giữa các nguồn.
- Khả năng sai lệch hoặc thiên kiến.
- Mức độ xác minh độc lập.

Nếu dữ liệu thiếu hoặc không đáng tin, cần ghi giới hạn và điều chỉnh mức tự tin. Không nên tạo thứ hạng có vẻ chính xác chỉ từ dữ liệu không đầy đủ.

## 5. Các yếu tố đánh giá rủi ro

Một mô hình đánh giá thường xem xét mức độ ảnh hưởng, khả năng xảy ra, chất lượng kiểm soát, tốc độ thay đổi và các yếu tố quản trị khác. Trọng số và tiêu chí cần được điều chỉnh theo bối cảnh.

### 5.1. Tác động (impact)

Tác động tiềm tàng có thể được xem xét qua:

- Tài chính và tổn thất trực tiếp/gián tiếp.
- Gián đoạn dịch vụ hoặc quy trình trọng yếu.
- Bảo mật, toàn vẹn và sẵn sàng của thông tin.
- Quyền riêng tư và ảnh hưởng đến khách hàng, nhân viên.
- Nghĩa vụ pháp lý, quy định và hợp đồng.
- Danh tiếng, niềm tin và quan hệ đối tác.
- Mục tiêu chiến lược và khả năng cạnh tranh.
- An toàn con người hoặc môi trường nếu có liên quan.

Không nên chỉ dùng giá trị tài chính. Một sự cố dữ liệu cá nhân có thể gây hậu quả pháp lý, niềm tin và hoạt động ngay cả khi tổn thất trực tiếp chưa xác định.

### 5.2. Khả năng xảy ra (likelihood)

Các yếu tố có thể gồm:

- Tần suất sự kiện hoặc tổn thất trong lịch sử.
- Mức phơi nhiễm và quy mô hoạt động.
- Mức độ dễ khai thác điểm yếu.
- Hoạt động và năng lực của tác nhân.
- Mức độ phụ thuộc vào công nghệ hoặc bên thứ ba.
- Tốc độ thay đổi và độ phức tạp.
- Hiệu lực kiểm soát và khả năng phát hiện.

Thiếu sự cố được ghi nhận không đồng nghĩa khả năng xảy ra thấp. Có thể tổ chức chưa phát hiện hoặc chưa báo cáo đầy đủ.

### 5.3. Mức độ thay đổi (change)

Thay đổi lớn thường làm tăng nhu cầu kiểm toán:

- Triển khai hệ thống hoặc công nghệ mới.
- Mua bán, sáp nhập hoặc tái cấu trúc.
- Thay đổi nhà cung cấp hoặc mô hình thuê ngoài.
- Thay đổi quy trình và quyền hạn.
- Tăng trưởng nhanh hoặc mở rộng địa lý.
- Thay đổi nhân sự quản lý và đội ngũ chuyên môn.
- Thay đổi quy định hoặc chiến lược.

Một lĩnh vực có điểm rủi ro trước đây thấp có thể trở thành ưu tiên cao sau khi thay đổi đáng kể.

### 5.4. Hiệu lực kiểm soát và mức trưởng thành

Kiểm toán nội bộ có thể xem xét thiết kế, triển khai và vận hành kiểm soát, nhưng cần tránh tin hoàn toàn vào điểm tự đánh giá của quản lý. Yếu tố cần xem:

- Kiểm soát có liên quan đến kịch bản không?
- Phạm vi bao phủ có đầy đủ không?
- Có bằng chứng vận hành trong kỳ không?
- Ngoại lệ có được xử lý không?
- Phát hiện trước đây có lặp lại không?
- Giám sát của quản lý có hiệu quả không?

Kiểm soát yếu có thể làm tăng mức ưu tiên kiểm toán. Tuy nhiên, kiểm soát được đánh giá mạnh cũng không tự động loại bỏ nhu cầu kiểm toán nếu tác động tiềm tàng rất lớn, thay đổi nhanh hoặc chưa có bảo đảm độc lập.

### 5.5. Kết quả kiểm toán và vấn đề tồn đọng

Các yếu tố quan trọng:

- Phát hiện nghiêm trọng chưa khắc phục.
- Hành động quá hạn hoặc gia hạn nhiều lần.
- Vấn đề lặp lại qua nhiều kỳ.
- Ban quản lý chấp nhận rủi ro vượt khẩu vị.
- Thiếu owner hoặc bằng chứng đóng hành động.
- Bất đồng về mức độ nghiêm trọng hoặc phạm vi.

### 5.6. Mức độ quan trọng chiến lược

Một quy trình có thể có số lượng giao dịch thấp nhưng hỗ trợ mục tiêu chiến lược hoặc chứa tài sản trọng yếu. Mức ưu tiên cần phản ánh vai trò của nó trong việc duy trì hoạt động, niềm tin và khả năng thực hiện chiến lược.

## 6. Mô hình chấm điểm rủi ro kiểm toán

Tổ chức có thể sử dụng mô hình định tính, bán định lượng hoặc định lượng. Mục tiêu là tạo cách đánh giá nhất quán và có thể giải thích, không phải biến nhận định chuyên môn thành một con số tuyệt đối.

### 6.1. Thang điểm minh họa

Ví dụ dùng thang 1–5:

| Điểm | Impact | Likelihood |
| --- | --- | --- |
| 1 - Rất thấp | Ảnh hưởng nhỏ, phạm vi hạn chế | Hiếm khi xảy ra |
| 2 - Thấp | Ảnh hưởng có thể xử lý trong hoạt động thông thường | Ít khả năng |
| 3 - Trung bình | Ảnh hưởng đáng kể đến một quy trình hoặc nhóm khách hàng | Có thể xảy ra |
| 4 - Cao | Ảnh hưởng lớn đến dịch vụ, dữ liệu hoặc nghĩa vụ | Có khả năng cao |
| 5 - Rất cao | Đe dọa mục tiêu trọng yếu hoặc gây hậu quả nghiêm trọng | Rất có khả năng hoặc đã có dấu hiệu mạnh |

Tiêu chí cần được cụ thể hóa bằng ngưỡng phù hợp với tổ chức. Ví dụ, mức tác động tài chính có thể được gắn với ngưỡng ngân sách; mức tác động dịch vụ có thể gắn với thời gian gián đoạn; mức tác động dữ liệu có thể gắn với loại và quy mô hồ sơ.

### 6.2. Điểm rủi ro vốn có

Một cách đơn giản để sàng lọc:

\[
\text{Inherent risk score} = \text{Impact} \times \text{Likelihood}
\]

Ví dụ, tác động 5 và khả năng 4 tạo điểm 20 trên thang 25. Điểm này thể hiện mức phơi nhiễm trước khi xét hiệu lực kiểm soát theo mô hình được chọn.

### 6.3. Xem xét kiểm soát và rủi ro còn lại

Có thể đánh giá kiểm soát theo các mức như mạnh, phù hợp, một phần hoặc yếu. Nếu dùng điểm số, cần có tiêu chí rõ và bằng chứng. Không nên trừ trực tiếp một số điểm kiểm soát khỏi điểm inherent risk nếu mô hình chưa được hiệu chuẩn.

Một cách tiếp cận là đánh giá lại likelihood và impact sau khi xét kiểm soát, rồi xác định residual risk. Trong lập kế hoạch kiểm toán, residual risk có thể là một yếu tố quan trọng, nhưng cần xem thêm tác động vốn có, độ không chắc chắn và nhu cầu bảo đảm độc lập.

### 6.4. Các yếu tố bổ sung và trọng số

Mô hình có thể thêm:

- Mức độ thay đổi.
- Phát hiện kiểm toán cũ.
- Mức độ quan trọng chiến lược.
- Mức phụ thuộc bên thứ ba.
- Chất lượng dữ liệu và báo cáo.
- Mức trưởng thành của quản trị.
- Thời gian từ lần kiểm toán gần nhất.
- Mức độ bao phủ của các chức năng bảo đảm khác.

Nếu dùng trọng số, cần giải thích vì sao yếu tố nào quan trọng hơn và kiểm tra xem mô hình có tạo kết quả hợp lý hay không. Không nên điều chỉnh trọng số chỉ để một chủ đề được xếp hạng như mong muốn.

### 6.5. Không để điểm tổng che khuất yếu tố nghiêm trọng

Một lĩnh vực có điểm trung bình nhưng liên quan đến nghĩa vụ không thể miễn trừ, dữ liệu nhạy cảm hoặc rủi ro an toàn con người có thể cần ưu tiên riêng. Nên có điều kiện kích hoạt ưu tiên hoặc quy tắc bắt buộc xem xét ngoài điểm tổng.

## 7. Ví dụ mô hình xếp hạng audit universe

Giả sử tổ chức đánh giá ba lĩnh vực: quản lý truy cập, sao lưu và quản lý nhà cung cấp. Bảng dưới chỉ minh họa cách áp dụng:

| Lĩnh vực | Impact | Likelihood | Thay đổi/phát hiện | Mức kiểm soát | Nhận định ưu tiên |
| --- | ---: | ---: | --- | --- | --- |
| Quản lý truy cập đặc quyền | 5 | 4 | Nhiều thay đổi nền tảng, có phát hiện cũ | Một phần | Rất cao |
| Sao lưu và phục hồi | 5 | 2 | Chưa có thay đổi lớn, thiếu kiểm thử phục hồi gần đây | Một phần | Cao |
| Quản lý nhà cung cấp | 4 | 3 | Mở rộng thuê ngoài, có nhà cung cấp mới | Phù hợp | Cao |

Quản lý truy cập có ưu tiên cao nhất do tác động lớn, khả năng đáng kể và phát hiện tồn đọng. Sao lưu có likelihood thấp hơn nhưng tác động tiềm tàng lớn và thiếu bằng chứng kiểm thử phục hồi. Quản lý nhà cung cấp tăng ưu tiên vì phạm vi thuê ngoài đang mở rộng.

Kết quả không nên được dùng như quyết định tự động. Người đứng đầu kiểm toán nội bộ cần xem dữ liệu, phạm vi, mức độ tin cậy, chiến lược, yêu cầu lãnh đạo và nguồn lực trước khi phê duyệt kế hoạch.

## 8. Từ đánh giá rủi ro đến kế hoạch kiểm toán dựa trên rủi ro

Kế hoạch kiểm toán dựa trên rủi ro (risk-based audit plan) xác định các cuộc kiểm toán và hoạt động bảo đảm cần thực hiện trong một giai đoạn, dựa trên đánh giá rủi ro và mục tiêu của tổ chức.

### 8.1. Xác định chủ đề ưu tiên

Chủ đề ưu tiên có thể gồm:

- Rủi ro rất cao hoặc vượt khẩu vị.
- Thay đổi lớn hoặc dự án trọng yếu.
- Vấn đề lặp lại hoặc phát hiện chưa đóng.
- Lĩnh vực chưa được kiểm toán trong thời gian dài.
- Khu vực có nghĩa vụ hoặc yêu cầu quản lý quan trọng.
- Nơi có thiếu hụt hoạt động bảo đảm độc lập.
- Vấn đề lãnh đạo hoặc ủy ban kiểm toán yêu cầu xem xét.

Yêu cầu từ lãnh đạo cần được xem xét, nhưng kế hoạch vẫn phải dựa trên đánh giá độc lập của kiểm toán nội bộ. Không nên bỏ qua rủi ro trọng yếu chỉ vì một đơn vị không muốn được kiểm toán.

### 8.2. Xem xét nguồn lực và năng lực

Đánh giá rủi ro giúp xác định ưu tiên; kế hoạch cần xem thêm:

- Số lượng và năng lực kiểm toán viên.
- Chuyên môn về công nghệ, dữ liệu, an ninh mạng, pháp lý và vận hành.
- Khả năng sử dụng chuyên gia hoặc nhà cung cấp bên ngoài.
- Thời gian cho từng cuộc kiểm toán.
- Ngân sách, công cụ và quyền truy cập.
- Thời gian dành cho điều tra, tư vấn và phát sinh ngoài kế hoạch.

Nếu thiếu kỹ năng chuyên môn cho một chủ đề trọng yếu, cần có phương án phát triển năng lực hoặc sử dụng chuyên gia phù hợp. Không nên giảm mức ưu tiên chỉ vì hiện tại nhóm chưa có kỹ năng.

### 8.3. Xem xét hoạt động bảo đảm khác

Trước khi lập kế hoạch, cần hiểu hoạt động của:

- Quản lý rủi ro và GRC.
- Tuân thủ và pháp chế.
- An toàn thông tin và SOC.
- Quản lý chất lượng.
- Kiểm toán bên ngoài.
- Cơ quan quản lý hoặc đánh giá độc lập.
- Đánh giá và chứng nhận của bên thứ ba.

Có thể dựa vào công việc của bên khác khi đánh giá được năng lực, tính khách quan, phạm vi và chất lượng. Trách nhiệm cuối cùng về kết luận của kiểm toán nội bộ vẫn thuộc chức năng kiểm toán nội bộ khi họ sử dụng công việc đó.

### 8.4. Cân bằng kế hoạch

Kế hoạch cần cân bằng giữa:

- Các rủi ro chiến lược và rủi ro vận hành.
- Công nghệ và quy trình nghiệp vụ.
- Kiểm toán định kỳ và chủ đề mới nổi.
- Đảm bảo theo đơn vị và theo chủ đề xuyên suốt.
- Công việc đã lên kế hoạch và năng lực dự phòng.
- Kiểm toán toàn diện và kiểm toán tập trung.

## 9. Đánh giá rủi ro ở cấp cuộc kiểm toán

Sau khi một chủ đề được đưa vào kế hoạch, nhóm kiểm toán cần đánh giá chi tiết để xác định mục tiêu và phạm vi engagement.

### 9.1. Hiểu mục tiêu và quy trình

Kiểm toán viên cần hiểu:

- Mục tiêu của quy trình hoặc hệ thống.
- Các bên tham gia và trách nhiệm.
- Đầu vào, đầu ra và phụ thuộc.
- Tài sản, dữ liệu và hệ thống liên quan.
- Yêu cầu pháp lý, chính sách và tiêu chuẩn.
- Các thay đổi gần đây.
- Các chỉ số và tiêu chí thành công.

### 9.2. Xác định rủi ro cụ thể

Rủi ro nên được mô tả theo nguyên nhân, sự kiện và tác động. Ví dụ:

> Do quy trình cấp quyền đặc quyền không yêu cầu xác nhận độc lập và không đối chiếu thường xuyên với danh sách nhân sự, tài khoản không còn cần thiết có thể tiếp tục truy cập hệ thống trọng yếu, dẫn đến thay đổi trái phép hoặc lộ dữ liệu.

Mô tả cụ thể giúp kiểm toán viên xác định kiểm soát cần kiểm tra và bằng chứng cần thu thập.

### 9.3. Xác định mục tiêu kiểm toán

Mục tiêu kiểm toán mô tả điều mà cuộc kiểm toán cần kết luận. Ví dụ:

- Đánh giá liệu quyền đặc quyền được cấp, thay đổi và thu hồi theo thẩm quyền.
- Đánh giá liệu hoạt động rà soát quyền có bao phủ đầy đủ tài khoản và được thực hiện đúng kỳ.
- Đánh giá liệu nhật ký và cảnh báo có hỗ trợ phát hiện việc lạm dụng quyền.
- Đánh giá liệu ngoại lệ được phê duyệt, có thời hạn và được theo dõi.

Mục tiêu kiểm toán cần rõ, khả thi và gắn với rủi ro đã xác định.

### 9.4. Xác định phạm vi

Phạm vi cần nêu:

- Đơn vị, hệ thống, quy trình và địa điểm.
- Kỳ được kiểm tra.
- Loại tài khoản, dữ liệu hoặc giao dịch.
- Các kiểm soát và hoạt động liên quan.
- Các nội dung loại trừ và lý do.
- Phụ thuộc vào bên thứ ba hoặc hệ thống dùng chung.

Nếu phạm vi bị giới hạn, cần đánh giá ảnh hưởng đến khả năng đạt mục tiêu và thông báo phù hợp. Không nên đưa ra kết luận rộng hơn phạm vi bằng chứng hỗ trợ.

## 10. Rủi ro của chính cuộc kiểm toán

Ngoài rủi ro của lĩnh vực được kiểm toán, nhóm kiểm toán cần xem xét rủi ro rằng cuộc kiểm toán có thể không phát hiện vấn đề quan trọng hoặc đưa ra kết luận không phù hợp.

Các yếu tố có thể gồm:

- Phạm vi quá hẹp hoặc tiêu chí không đầy đủ.
- Tổng thể dữ liệu không đầy đủ hoặc sai.
- Lấy mẫu không phù hợp.
- Thiếu kỹ năng chuyên môn.
- Phụ thuộc quá nhiều vào lời giải thích của đơn vị.
- Bằng chứng không đáng tin hoặc không đúng kỳ.
- Thiếu quyền truy cập hoặc bị giới hạn thông tin.
- Xung đột lợi ích hoặc suy giảm tính độc lập.
- Thời gian và nguồn lực không đủ.
- Kết luận bị ảnh hưởng bởi thiên kiến xác nhận.

Nhóm kiểm toán cần thiết kế thủ tục để giảm các rủi ro này, chẳng hạn xác minh dữ liệu nguồn, mở rộng mẫu, tham vấn chuyên gia, dùng phương pháp độc lập và trao đổi với người đứng đầu kiểm toán nội bộ khi có giới hạn phạm vi.

### 10.1. Phân biệt audit risk trong kiểm toán nội bộ và mô hình kiểm toán báo cáo tài chính

Trong kiểm toán báo cáo tài chính, thuật ngữ audit risk thường được dùng cho nguy cơ đưa ra ý kiến không phù hợp khi báo cáo tài chính có sai sót trọng yếu. Mô hình thường xem xét inherent risk, control risk và detection risk.

Trong lập kế hoạch kiểm toán nội bộ, audit risk assessment thường rộng hơn: nó đánh giá rủi ro của tổ chức và các đối tượng trong audit universe để xác định ưu tiên. Khi thực hiện engagement, nhóm vẫn cần quản lý rủi ro kiểm toán của chính mình, nhưng không nên máy móc áp dụng mô hình kiểm toán báo cáo tài chính cho mọi cuộc kiểm toán nội bộ. Phương pháp cần phù hợp mục tiêu, tiêu chí và loại hoạt động được kiểm toán.

## 11. Ví dụ thực hành: đánh giá rủi ro kiểm toán trong GRC và an toàn thông tin

Một doanh nghiệp cung cấp dịch vụ số đang tăng số lượng khách hàng, chuyển hệ thống CRM lên đám mây và thuê nhà cung cấp hỗ trợ vận hành. Bộ phận kiểm toán nội bộ xây dựng kế hoạch cho năm tiếp theo.

### 11.1. Xác định audit universe

Nhóm lập danh sách các chủ đề:

- Quản trị an toàn thông tin và khẩu vị rủi ro.
- Quản lý danh tính và truy cập đặc quyền.
- Quản lý lỗ hổng và cấu hình.
- Phát hiện, ứng phó sự cố và threat intelligence.
- Bảo vệ dữ liệu khách hàng và quyền riêng tư.
- Sao lưu, phục hồi và liên tục kinh doanh.
- Quản lý nhà cung cấp và dịch vụ đám mây.
- Quản lý chính sách, ngoại lệ và bằng chứng kiểm soát.

### 11.2. Thu thập dữ liệu

Nhóm xem xét risk register, báo cáo sự cố, danh mục hệ thống, kết quả rà soát quyền, phát hiện kiểm toán trước, báo cáo SOC, kế hoạch dự án và danh sách nhà cung cấp. Phỏng vấn CISO, chủ sở hữu CRM, GRC, quản lý vận hành và bộ phận mua sắm.

### 11.3. Đánh giá và xếp hạng

Kết quả sơ bộ cho thấy:

| Chủ đề | Tác động | Khả năng | Thay đổi/vấn đề | Đánh giá ưu tiên |
| --- | --- | --- | --- | --- |
| Quản lý truy cập đặc quyền | Rất cao | Cao | Có tài khoản ngoại lệ và phát hiện cũ | Rất cao |
| Bảo vệ dữ liệu CRM | Rất cao | Trung bình | Di chuyển đám mây và thay đổi luồng dữ liệu | Rất cao |
| Quản lý nhà cung cấp | Cao | Trung bình | Tăng phụ thuộc và có nhà cung cấp mới | Cao |
| Sao lưu và phục hồi | Rất cao | Thấp đến trung bình | Thiếu kiểm thử khôi phục gần đây | Cao |
| Quản lý chính sách | Trung bình | Trung bình | Có một số chính sách đến hạn rà soát | Trung bình |

### 11.4. Đưa vào kế hoạch

Nhóm đề xuất kiểm toán quản lý truy cập đặc quyền và bảo vệ dữ liệu CRM trong nửa đầu năm; kiểm toán quản lý nhà cung cấp và khả năng phục hồi trong nửa cuối năm. Chủ đề chính sách có thể được xem xét trong một cuộc kiểm toán tích hợp hoặc thông qua hoạt động theo dõi, tùy nguồn lực và mức độ bảo đảm hiện có.

### 11.5. Đánh giá engagement về truy cập đặc quyền

Mục tiêu: đánh giá quyền đặc quyền được cấp, rà soát, giám sát và thu hồi theo yêu cầu.

Rủi ro chính:

- Cấp quyền không có phê duyệt.
- Tài khoản dùng chung làm mất khả năng quy trách nhiệm.
- Tài khoản nghỉ việc hoặc chuyển vị trí chưa bị thu hồi.
- Rà soát định kỳ không bao phủ tài khoản dịch vụ.
- Cảnh báo lạm dụng quyền không được xử lý đúng hạn.
- Ngoại lệ không có ngày hết hạn hoặc không có kiểm soát bù đắp.

Thủ tục có thể gồm đối chiếu danh sách tài khoản từ hệ thống nguồn với danh mục nhân sự, kiểm tra mẫu yêu cầu cấp quyền, rà soát lịch sử thay đổi, chọn mẫu phiên PAM, kiểm tra cảnh báo và xác minh các ngoại lệ.

### 11.6. Kết quả đánh giá và cập nhật kế hoạch

Nếu trong quá trình kiểm toán phát hiện tài khoản đặc quyền không được quản lý trên một hệ thống mới triển khai, nhóm cần đánh giá mức độ ảnh hưởng, trao đổi với quản lý và xem xét liệu phát hiện có làm thay đổi mức ưu tiên của các cuộc kiểm toán khác hay không. Người đứng đầu kiểm toán nội bộ có thể cần điều chỉnh kế hoạch và thông báo với lãnh đạo hoặc ủy ban kiểm toán theo cơ chế quản trị.

## 12. Kết hợp đánh giá rủi ro với hoạt động bảo đảm khác

Nhiều chức năng trong tổ chức cùng cung cấp thông tin hoặc bảo đảm về rủi ro:

- Quản lý rủi ro doanh nghiệp.
- GRC và tuân thủ.
- An toàn thông tin.
- Quản lý chất lượng.
- Quản lý nhà cung cấp.
- Kiểm toán bên ngoài.
- Đánh giá chứng nhận độc lập.

Kiểm toán nội bộ cần hiểu phạm vi, phương pháp, năng lực và tính khách quan của các hoạt động này để xác định nơi có thể dựa vào công việc đã thực hiện và nơi vẫn còn khoảng trống.

### 12.1. Assurance mapping

Bản đồ bảo đảm (assurance map) thể hiện rủi ro trọng yếu, chủ thể đang cung cấp hoạt động giám sát hoặc bảo đảm, phạm vi và tần suất. Nó giúp phát hiện:

- Rủi ro có nhiều bên cùng kiểm tra nhưng trách nhiệm không rõ.
- Rủi ro trọng yếu chưa có hoạt động bảo đảm phù hợp.
- Công việc của các chức năng bị trùng lặp.
- Phụ thuộc quá nhiều vào tự đánh giá của quản lý.
- Khoảng trống giữa kiểm soát tuyến đầu và đánh giá độc lập.

Bản đồ bảo đảm không làm thay đổi trách nhiệm quản lý rủi ro của ban điều hành hoặc trách nhiệm độc lập của kiểm toán nội bộ.

### 12.2. Đánh giá công việc của bên khác

Trước khi sử dụng kết quả của bên khác, kiểm toán nội bộ cần xem:

- Người thực hiện có năng lực và khách quan không?
- Phạm vi có bao phủ rủi ro đang xem xét không?
- Tiêu chí và phương pháp có phù hợp không?
- Bằng chứng có đầy đủ và đáng tin không?
- Các phát hiện và giới hạn có được công bố không?
- Có thể tiếp cận hồ sơ hoặc trao đổi để hiểu công việc không?

Nếu không thể đánh giá đủ chất lượng, kiểm toán nội bộ cần thực hiện thêm thủ tục hoặc không dựa vào kết quả đó.

## 13. Cập nhật đánh giá và quản lý thay đổi kế hoạch

Đánh giá rủi ro kiểm toán không nên chỉ thực hiện một lần vào đầu năm. Cần được xem xét lại khi bối cảnh hoặc thông tin thay đổi.

### 13.1. Trigger cần đánh giá lại

- Sự cố nghiêm trọng hoặc tổn thất đáng kể.
- Thay đổi chiến lược, cơ cấu hoặc lãnh đạo.
- Triển khai hệ thống, sản phẩm hoặc dịch vụ mới.
- Sáp nhập, mua lại hoặc mở rộng địa lý.
- Thay đổi nhà cung cấp trọng yếu.
- Lỗ hổng hoặc chiến dịch tấn công ảnh hưởng rộng.
- Thay đổi pháp lý hoặc nghĩa vụ hợp đồng.
- Phát hiện kiểm toán nghiêm trọng hoặc lặp lại.
- Rủi ro vượt khẩu vị hoặc quyết định chấp nhận thay đổi.
- Nguồn lực kiểm toán hoặc năng lực chuyên môn thay đổi.

### 13.2. Điều chỉnh kế hoạch

Khi có thông tin mới, người đứng đầu kiểm toán nội bộ cần đánh giá tác động đến kế hoạch, nguồn lực, thời gian và mức bảo đảm. Điều chỉnh trọng yếu cần được trình cấp có thẩm quyền theo quy định quản trị và thông báo rõ lý do.

Kế hoạch cần lưu phiên bản và lịch sử thay đổi: nội dung được thêm, hoãn hoặc bỏ; lý do; đánh giá rủi ro; người phê duyệt; và tác động đến các rủi ro chưa được bao phủ.

### 13.3. Ghi nhận rủi ro chưa được kiểm toán

Không phải mọi rủi ro đều có thể được kiểm toán trong một kỳ. Cần lưu:

- Rủi ro hoặc chủ đề chưa được kiểm toán.
- Mức độ ưu tiên và lý do hoãn.
- Hoạt động bảo đảm khác đang bao phủ.
- Biện pháp giám sát tạm thời nếu có.
- Thời điểm dự kiến xem xét lại.
- Người nhận thông tin về khoảng trống bảo đảm.

Việc minh bạch rủi ro chưa được bao phủ giúp lãnh đạo hiểu giới hạn của kế hoạch.

## 14. Tính độc lập, khách quan và giới hạn vai trò

Đánh giá rủi ro kiểm toán cần bảo vệ tính độc lập và khách quan của kiểm toán nội bộ.

### 14.1. Quản lý chịu trách nhiệm về rủi ro

Ban điều hành và chủ sở hữu quy trình chịu trách nhiệm nhận diện, đánh giá và xử lý rủi ro. Kiểm toán nội bộ có thể trao đổi, tư vấn và đưa ra khuyến nghị, nhưng không nên nhận quyền quyết định thay cho quản lý về mức rủi ro được chấp nhận hoặc thiết kế/vận hành kiểm soát.

### 14.2. Không để đơn vị được kiểm toán quyết định toàn bộ phạm vi

Ý kiến của đơn vị được kiểm toán là đầu vào quan trọng. Tuy nhiên, kiểm toán nội bộ cần tự đánh giá rủi ro, xác định mục tiêu và phạm vi phù hợp. Nếu đơn vị yêu cầu loại trừ một khu vực trọng yếu, cần đánh giá lý do và xử lý giới hạn phạm vi theo quy trình.

### 14.3. Nhận diện xung đột lợi ích

Kiểm toán viên cần tránh đánh giá công việc mà chính mình từng chịu trách nhiệm quản lý hoặc vận hành trong khoảng thời gian có thể ảnh hưởng đến tính khách quan. Nếu có nguy cơ suy giảm độc lập hoặc khách quan, cần công bố và áp dụng biện pháp bảo vệ phù hợp, chẳng hạn bố trí người khác thực hiện hoặc sử dụng đánh giá độc lập.

### 14.4. Báo cáo giới hạn

Nếu thiếu quyền truy cập, dữ liệu, nguồn lực hoặc chuyên môn làm ảnh hưởng khả năng đánh giá, nhóm cần ghi nhận và trao đổi với người đứng đầu kiểm toán nội bộ. Giới hạn trọng yếu cần được báo cáo theo cơ chế quản trị, không nên che giấu bằng cách thu hẹp kết luận mà không giải thích.

## 15. Vai trò và trách nhiệm trong audit risk assessment

| Vai trò | Trách nhiệm |
| --- | --- |
| Hội đồng quản trị/ủy ban kiểm toán | Giám sát chức năng kiểm toán nội bộ, xem xét kế hoạch và các vấn đề trọng yếu theo thẩm quyền |
| Người đứng đầu kiểm toán nội bộ | Chịu trách nhiệm về phương pháp đánh giá, kế hoạch dựa trên rủi ro, nguồn lực và trao đổi kết quả |
| Trưởng nhóm kiểm toán | Tổ chức đánh giá engagement, xác định mục tiêu, phạm vi và thủ tục |
| Kiểm toán viên | Thu thập thông tin, phân tích rủi ro, kiểm tra bằng chứng và ghi nhận kết luận |
| Ban điều hành | Cung cấp thông tin về mục tiêu, thay đổi, rủi ro và hoạt động kiểm soát |
| Chủ sở hữu rủi ro | Giải thích đánh giá, kiểm soát, mức residual risk và kế hoạch xử lý |
| CISO/GRC | Cung cấp thông tin an toàn thông tin, risk register, kiểm soát và hoạt động bảo đảm |
| Chức năng tuân thủ/pháp chế | Cung cấp yêu cầu, nghĩa vụ và thay đổi quy định |
| Chuyên gia hỗ trợ | Cung cấp kiến thức chuyên môn theo phạm vi được giao |

Trách nhiệm cần được xác định rõ để người cung cấp dữ liệu không đồng thời kiểm soát kết luận kiểm toán. Người đứng đầu kiểm toán nội bộ chịu trách nhiệm duy trì cách tiếp cận độc lập và trình bày các giới hạn có ảnh hưởng.

## 16. Bằng chứng phục vụ đánh giá rủi ro kiểm toán

Để giải trình vì sao một chủ đề được xếp ưu tiên, kiểm toán nội bộ nên lưu:

- Audit universe và quy tắc cập nhật.
- Chiến lược, mục tiêu và thay đổi của tổ chức.
- Risk register và các phiên bản liên quan.
- Tiêu chí, thang điểm, trọng số và giả định đánh giá.
- Dữ liệu sự cố, tổn thất và phát hiện trước đây.
- Kết quả phỏng vấn và biên bản trao đổi.
- Đánh giá chất lượng và giới hạn dữ liệu.
- Assurance map và đánh giá hoạt động bảo đảm khác.
- Kết quả xếp hạng, phân tích độ nhạy và điều chỉnh chuyên môn.
- Biên bản xem xét, phê duyệt kế hoạch và lịch sử thay đổi.
- Danh sách rủi ro chưa được bao phủ và cách thông báo.
- Hồ sơ đánh giá engagement, mục tiêu, phạm vi và chương trình kiểm toán.

Mỗi tài liệu cần có nguồn, thời điểm, phạm vi, người tạo hoặc xác nhận và liên kết đến quyết định. Nếu sử dụng dữ liệu từ risk register, cần ghi rõ phiên bản và ngày trích xuất để người khác có thể tái dựng đánh giá.

### 16.1. Ví dụ hồ sơ xếp hạng

Một hồ sơ cho chủ đề quản lý nhà cung cấp có thể bao gồm:

- Mô tả dịch vụ và nhà cung cấp thuộc phạm vi.
- Mức độ quan trọng của dữ liệu và dịch vụ.
- Risk ID liên quan.
- Sự cố và phát hiện trong kỳ.
- Kết quả đánh giá kiểm soát và hoạt động bảo đảm hiện có.
- Điểm impact, likelihood và các yếu tố bổ sung.
- Mức tự tin và giới hạn thông tin.
- Kết luận ưu tiên và lý do đưa vào hoặc hoãn khỏi kế hoạch.

## 17. Chỉ số đánh giá chất lượng quá trình lập kế hoạch

Chỉ số có thể giúp theo dõi tính phù hợp và khả năng thực hiện của kế hoạch:

| Chỉ số | Ý nghĩa | Câu hỏi quản trị |
| --- | --- | --- |
| High-risk coverage | Tỷ lệ lĩnh vực rủi ro cao được kiểm toán hoặc có bảo đảm phù hợp | Rủi ro trọng yếu nào chưa được bao phủ? |
| Audit plan completion | Tỷ lệ công việc hoàn thành so với kế hoạch đã điều chỉnh | Nguồn lực có đủ để thực hiện ưu tiên không? |
| Plan change rate | Tỷ lệ công việc thêm, hoãn hoặc bỏ | Bối cảnh thay đổi nhiều hay đánh giá ban đầu chưa tốt? |
| Overdue remediation | Số phát hiện trọng yếu chưa khắc phục đúng hạn | Vấn đề nào tiếp tục làm tăng rủi ro? |
| Repeat findings | Số phát hiện lặp lại | Kiểm soát hoặc hành động khắc phục có yếu không? |
| Assurance gap count | Số rủi ro trọng yếu chưa có bảo đảm phù hợp | Khoảng trống bảo đảm tập trung ở đâu? |
| Stakeholder feedback | Phản hồi về tính liên quan và hữu ích của kiểm toán | Công việc có hỗ trợ quyết định không? |
| Specialist coverage | Mức đáp ứng kỹ năng chuyên môn cần thiết | Có thiếu năng lực cho chủ đề trọng yếu không? |
| Risk reassessment timeliness | Thời gian cập nhật kế hoạch sau trigger trọng yếu | Kế hoạch phản ứng với thay đổi nhanh đến đâu? |

Không nên đánh giá chất lượng kiểm toán chỉ bằng số cuộc kiểm toán hoàn thành hoặc tỷ lệ đúng hạn. Cần xem chất lượng bằng chứng, mức độ quan trọng của phát hiện, tác động cải thiện và việc truyền đạt giới hạn bảo đảm.

## 18. Những sai lầm thường gặp

- **Chỉ dùng risk register của quản lý.** Sổ có thể thiếu rủi ro, lỗi thời hoặc phản ánh nhận định chưa được xác minh.
- **Đồng nhất audit universe với sơ đồ tổ chức.** Rủi ro xuyên suốt hệ thống, nhà cung cấp và quy trình có thể bị bỏ sót.
- **Chấm điểm mà không định nghĩa tiêu chí.** Các đơn vị có thể hiểu mức impact và likelihood khác nhau.
- **Dựa vào điểm tổng duy nhất.** Nghĩa vụ bắt buộc hoặc tác động nghiêm trọng có thể bị che khuất.
- **Bỏ qua thay đổi mới.** Kế hoạch không phản ánh hệ thống, nhà cung cấp hoặc chiến lược vừa thay đổi.
- **Tin hoàn toàn vào tự đánh giá kiểm soát.** Điểm kiểm soát cần được xem xét với bằng chứng và phạm vi.
- **Chỉ ưu tiên lĩnh vực có sự cố gần đây.** Rủi ro chưa từng xảy ra vẫn có thể có tác động rất lớn.
- **Không xem xét hoạt động bảo đảm khác.** Có thể trùng lặp hoặc bỏ sót khoảng trống bảo đảm.
- **Để đơn vị được kiểm toán quyết định phạm vi.** Tính độc lập và mục tiêu kiểm toán có thể bị suy giảm.
- **Không xem xét nguồn lực và kỹ năng.** Kế hoạch có thể không khả thi hoặc thiếu chuyên môn cần thiết.
- **Không cập nhật kế hoạch khi có trigger.** Rủi ro mới có thể không được kiểm toán kịp thời.
- **Không lưu lý do hoãn hoặc loại trừ.** Lãnh đạo không thấy được rủi ro chưa được bao phủ.
- **Nhầm rủi ro của tổ chức với rủi ro của cuộc kiểm toán.** Mục tiêu và thủ tục có thể không phù hợp.
- **Không ghi nhận giới hạn dữ liệu.** Kết quả xếp hạng có vẻ chính xác hơn cơ sở thực tế.

## 19. Tự kiểm tra audit risk assessment

Khi rà soát quá trình đánh giá rủi ro kiểm toán, hãy tự hỏi:

1. Audit universe có bao phủ đơn vị, quy trình, hệ thống, chương trình và bên thứ ba trọng yếu không?
2. Đánh giá có liên kết với chiến lược và mục tiêu của tổ chức không?
3. Nguồn dữ liệu có mới, đầy đủ và có thể xác minh không?
4. Có xem xét sự cố, phát hiện cũ, thay đổi và nghĩa vụ không?
5. Tiêu chí impact, likelihood và yếu tố bổ sung có được định nghĩa không?
6. Điểm số có được giải thích bằng bằng chứng và giả định không?
7. Có xem xét yếu tố nghiêm trọng ngoài điểm tổng không?
8. Có phân biệt rủi ro vốn có, rủi ro còn lại và độ tin cậy của kiểm soát không?
9. Hoạt động bảo đảm khác đã được đánh giá về phạm vi và chất lượng chưa?
10. Kế hoạch có ưu tiên đúng rủi ro và phù hợp nguồn lực không?
11. Mỗi engagement có mục tiêu, phạm vi và rủi ro cụ thể không?
12. Có bảo vệ tính độc lập và khách quan của kiểm toán nội bộ không?
13. Có cơ chế cập nhật kế hoạch khi xuất hiện sự kiện trọng yếu không?
14. Rủi ro chưa được kiểm toán có được ghi nhận và thông báo không?
15. Hồ sơ có đủ để giải thích và tái dựng quyết định lập kế hoạch không?

Nếu chưa thể trả lời rõ, cần ghi nhận giới hạn, bổ sung thông tin hoặc điều chỉnh mức tự tin trước khi phê duyệt kế hoạch.

## Kết luận

Audit risk assessment giúp kiểm toán nội bộ xác định những lĩnh vực cần được ưu tiên xem xét để cung cấp bảo đảm phù hợp với mục tiêu và rủi ro của tổ chức. Quá trình bắt đầu bằng việc xây dựng audit universe, thu thập thông tin đáng tin cậy, đánh giá tác động, khả năng, thay đổi, hiệu lực kiểm soát và hoạt động bảo đảm hiện có. Kết quả được sử dụng để lập kế hoạch kiểm toán dựa trên rủi ro và phân bổ nguồn lực.

Khi triển khai từng cuộc kiểm toán, nhóm tiếp tục xác định rủi ro cụ thể, mục tiêu, phạm vi và thủ tục cần thiết, đồng thời quản lý rủi ro của chính cuộc kiểm toán. Đánh giá cần được cập nhật khi có thay đổi hoặc sự kiện trọng yếu, lưu rõ giả định, giới hạn và rủi ro chưa được bao phủ. Duy trì tính độc lập, sử dụng bằng chứng có thể kiểm chứng và giải thích quyết định giúp kiểm toán nội bộ tập trung vào vấn đề quan trọng, hỗ trợ quản trị và cải thiện khả năng kiểm soát rủi ro.
