# Giới hạn của định lượng

Định lượng rủi ro giúp tổ chức diễn đạt khả năng xảy ra và hậu quả bằng số liệu để so sánh phương án, phân bổ nguồn lực và giải thích quyết định. Tuy nhiên, một con số không tự động làm cho đánh giá trở nên chính xác. Dữ liệu có thể thiếu, sự kiện hiếm khó quan sát, tác động gián tiếp khó quy đổi thành tiền, mô hình có thể bỏ qua phụ thuộc và các giả định có thể không còn đúng khi môi trường thay đổi. Nếu trình bày một ước tính như một sự thật chắc chắn, tổ chức có thể tạo cảm giác an toàn giả hoặc ưu tiên sai.

Trong module **SECURITY_GOVERNANCE_RISK**, người học tiếp cận quản trị rủi ro an toàn thông tin từ nhận diện tài sản, xác định khẩu vị rủi ro, đánh giá tác động, lựa chọn biện pháp ứng phó đến theo dõi rủi ro còn lại. Hiểu giới hạn của định lượng giúp sử dụng kết quả có trách nhiệm: biết con số dựa trên dữ liệu và giả định nào, phần nào chưa thể đo, mức độ không chắc chắn ra sao và khi nào cần kết hợp đánh giá định tính, kịch bản chuyên gia hoặc quyết định quản trị.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích vì sao kết quả định lượng luôn có giới hạn và không phải dự báo chắc chắn.
- Phân biệt độ chính xác của phép tính với độ tin cậy của dữ liệu, giả định và mô hình.
- Nhận diện giới hạn do dữ liệu thiếu, sự kiện hiếm, sai lệch báo cáo và thay đổi môi trường.
- Phân tích khó khăn khi quy đổi tác động phi tài chính hoặc tác động dây chuyền thành tiền.
- Nhận diện rủi ro từ giả định độc lập, tương quan, tổng hợp và mô hình hóa.
- Sử dụng khoảng giá trị, phân tích độ nhạy, kịch bản và đánh giá định tính để thể hiện bất định.
- Trình bày kết quả định lượng kèm giả định, giới hạn, mức tin cậy và hệ quả đối với quyết định.

## 1. Định lượng rủi ro và điều nó có thể cho biết

**Định lượng rủi ro (quantitative risk analysis)** sử dụng số liệu, xác suất, tần suất, mức tổn thất hoặc phân phối kết quả để ước tính rủi ro. Trong an toàn thông tin, tổ chức có thể ước tính số sự cố trong một khoảng thời gian, chi phí trung bình của một sự cố, tổn thất kỳ vọng hằng năm, thời gian gián đoạn hoặc tác động tài chính của một kịch bản.

Ví dụ, một tổ chức ước tính một sự cố gián đoạn dịch vụ có thể gây tổn thất trực tiếp 400 triệu đồng và có tần suất trung bình 0,5 lần mỗi năm. Phép nhân cho kết quả tổn thất kỳ vọng hằng năm là 200 triệu đồng. Con số này có thể giúp so sánh phương án kiểm soát, nhưng không có nghĩa tổ chức chắc chắn mất 200 triệu đồng mỗi năm. Thực tế có thể không xảy ra sự cố trong nhiều năm, hoặc một sự cố đơn lẻ có thể gây tổn thất lớn hơn nhiều.

Định lượng hữu ích khi:

- Có dữ liệu đủ phù hợp để ước tính tần suất, khả năng hoặc hậu quả.
- Các phương án cần được so sánh trên cùng phạm vi và giả định.
- Tổ chức cần hiểu khoảng tổn thất có thể xảy ra hoặc phân bổ nguồn lực.
- Kết quả có thể hỗ trợ quyết định ngân sách, mức dự phòng, bảo hiểm hoặc ưu tiên xử lý.
- Các giả định và giới hạn có thể được công bố và kiểm tra.

Định lượng thường kém đáng tin cậy khi dữ liệu quá ít, sự kiện thay đổi nhanh, phạm vi chưa rõ, hậu quả phi tài chính chiếm phần lớn hoặc mô hình không thể mô tả các phụ thuộc quan trọng. Khi đó, kết quả vẫn có thể cung cấp góc nhìn, nhưng cần thể hiện rõ tính bất định và bổ sung phương pháp khác.

## 2. Phép tính chính xác không đồng nghĩa với kết quả đáng tin cậy

Một bảng tính có thể nhân, chia và cộng số liệu chính xác đến nhiều chữ số thập phân. Nhưng nếu đầu vào chỉ là phỏng đoán, phạm vi không thống nhất hoặc giả định sai, kết quả vẫn không đáng tin. Cần phân biệt ít nhất bốn khía cạnh:

| Khía cạnh | Câu hỏi | Ví dụ giới hạn |
|---|---|---|
| Độ chính xác tính toán | Công thức và phép tính có được thực hiện đúng không? | Công thức sai, đơn vị tiền tệ không thống nhất hoặc cộng trùng khoản tổn thất |
| Chất lượng dữ liệu | Dữ liệu có đầy đủ, đúng phạm vi, đáng tin và đại diện không? | Chỉ có báo cáo sự cố được ghi nhận, bỏ sót sự kiện nhỏ hoặc tổn thất gián tiếp |
| Tính phù hợp của mô hình | Mô hình có mô tả đúng cơ chế rủi ro không? | Giả định các sự cố độc lập trong khi chúng cùng phụ thuộc một nhà cung cấp |
| Mức độ bất định | Kết quả có thể thay đổi bao nhiêu khi giả định hoặc bối cảnh thay đổi? | Tần suất và chi phí tổn thất chỉ có thể ước tính trong một khoảng rộng |

Một kết quả có nhiều chữ số thập phân không nhất thiết có độ chính xác cao. Nếu dữ liệu chỉ cho phép ước tính tổn thất trong khoảng 100 đến 300 triệu đồng, trình bày 197.438.215 đồng có thể tạo cảm giác chính xác giả. Cách trình bày nên phản ánh chất lượng dữ liệu, chẳng hạn dùng khoảng giá trị, mức làm tròn hoặc các kịch bản.

## 3. Giới hạn do dữ liệu không đầy đủ hoặc không đại diện

### Thiếu dữ liệu lịch sử

Nhiều tổ chức không có lịch sử sự cố đủ dài hoặc đủ chi tiết để ước tính xác suất và tổn thất. Nhật ký có thể chỉ lưu trong thời gian ngắn; sự cố nhỏ không được báo cáo; chi phí ứng phó bị ghi ở nhiều bộ phận; hoặc cách phân loại sự cố thay đổi theo thời gian.

Nếu một tổ chức chưa từng ghi nhận sự cố ransomware, không thể kết luận xác suất bằng không. Có thể sự kiện chưa xảy ra, chưa được phát hiện, chưa được phân loại hoặc chưa được báo cáo. Dữ liệu bằng không trong mẫu quan sát không đồng nghĩa rủi ro bằng không.

### Dữ liệu từ tổ chức khác khó áp dụng trực tiếp

Dữ liệu ngành hoặc dữ liệu từ bên thứ ba có thể bổ sung thông tin, nhưng tổ chức khác nhau về quy mô, ngành, kiến trúc, mức trưởng thành, phạm vi dữ liệu và cách ghi nhận tổn thất. Một tỷ lệ sự cố của ngành không tự động là xác suất của tổ chức cụ thể.

Khi dùng dữ liệu bên ngoài, cần kiểm tra:

- Đối tượng khảo sát và cách chọn mẫu.
- Khoảng thời gian, khu vực và ngành được quan sát.
- Định nghĩa sự cố và cách tính tần suất.
- Phạm vi tổn thất được tính vào dữ liệu.
- Mức tương đồng với tài sản, công nghệ và quy trình của tổ chức.
- Nguồn, phương pháp và giới hạn công bố của dữ liệu.

### Sai lệch do báo cáo thiếu hoặc chọn mẫu

Sự cố gây tổn thất lớn thường dễ được báo cáo hơn sự cố nhỏ; sự cố liên quan danh tiếng có thể không được chia sẻ; các tổ chức có năng lực giám sát tốt có thể phát hiện nhiều sự kiện hơn tổ chức giám sát yếu. Vì vậy, số lượng sự cố quan sát được chịu ảnh hưởng bởi khả năng phát hiện và văn hóa báo cáo, không chỉ bởi mức rủi ro thực tế.

Ví dụ, sau khi triển khai giám sát tốt hơn, số cảnh báo và sự kiện được ghi nhận tăng lên. Điều đó không nhất thiết có nghĩa rủi ro đã tăng; có thể tổ chức đang nhìn thấy nhiều hơn những gì trước đây bị bỏ sót.

### Dữ liệu không đồng nhất

Các bộ phận có thể dùng cách phân loại và đơn vị đo khác nhau. Một nơi tính thời gian gián đoạn từ lúc khách hàng không truy cập được; nơi khác tính từ lúc đội kỹ thuật xác nhận sự cố. Một bộ phận tính chi phí nhân sự nội bộ, bộ phận khác chỉ tính chi phí thuê ngoài. Nếu không chuẩn hóa định nghĩa, việc so sánh có thể sai.

### Dữ liệu cũ và thay đổi công nghệ

Mô hình tấn công, cấu hình hệ thống, mức phụ thuộc nhà cung cấp và giá trị dữ liệu thay đổi theo thời gian. Dữ liệu của giai đoạn trước khi tổ chức chuyển lên đám mây hoặc triển khai xác thực mạnh có thể không còn đại diện cho môi trường hiện tại. Ngược lại, một thay đổi mới có thể làm rủi ro tăng nhanh dù lịch sử trước đó rất ít sự cố.

### Cách xử lý giới hạn dữ liệu

- Ghi nguồn, thời điểm, phạm vi, định nghĩa và cách thu thập dữ liệu.
- Phân biệt dữ liệu quan sát, dữ liệu ước tính và giả định chuyên gia.
- Chuẩn hóa cách phân loại và tính tổn thất trước khi so sánh.
- Ghi rõ sự kiện chưa được phát hiện hoặc báo cáo có thể bị thiếu.
- Dùng nhiều nguồn độc lập để đối chiếu khi có thể.
- Trình bày khoảng giá trị và mức tin cậy thay vì một điểm ước tính duy nhất.
- Lập kế hoạch cải thiện dữ liệu và rà soát lại mô hình khi môi trường thay đổi.

## 4. Giới hạn khi ước tính tần suất và xác suất

### Sự kiện hiếm khó ước tính

Các sự kiện như phá hoại có chủ đích, gián đoạn diện rộng, mất khóa mã hóa hoặc sự cố đồng thời tại nhiều nhà cung cấp có thể rất hiếm nhưng gây hậu quả nghiêm trọng. Mẫu dữ liệu ngắn thường không đủ để ước tính xác suất của sự kiện hiếm. Nếu một sự kiện chưa xảy ra trong mười năm quan sát, không thể suy ra chắc chắn rằng nó sẽ không xảy ra trong mười năm tiếp theo.

### Tần suất lịch sử không bảo đảm tần suất tương lai

Tần suất quá khứ có thể thay đổi khi kẻ tấn công điều chỉnh chiến thuật, tổ chức triển khai kiểm soát mới, hệ thống mở rộng hoặc nhà cung cấp thay đổi dịch vụ. Một ước tính tần suất cần nêu khoảng thời gian và điều kiện áp dụng.

### Khó xác định mẫu số

Để tính tỷ lệ, cần biết tổng số cơ hội hoặc đối tượng có thể xảy ra sự kiện. Ví dụ, số sự cố tài khoản cần được đặt trong bối cảnh số tài khoản, số lần đăng nhập, số phiên đặc quyền hoặc số người dùng. Nếu mẫu số thay đổi mà không được ghi nhận, xu hướng có thể gây hiểu nhầm.

### Xác suất chủ quan

Khi thiếu dữ liệu, chuyên gia có thể ước tính xác suất dựa trên kinh nghiệm. Đây là nguồn thông tin hữu ích nhưng chịu ảnh hưởng của thiên kiến, mức độ lạc quan hoặc bi quan, sự kiện gần đây và áp lực tổ chức. Cần ghi người đưa ra ước tính, căn cứ, phạm vi, khoảng giá trị và mức độ bất đồng giữa chuyên gia.

### Không nhầm xác suất với mức độ chắc chắn

Một xác suất như 10% là kết quả của một mô hình hoặc nhận định trong điều kiện nhất định. Nó không có nghĩa người đánh giá biết chính xác sự kiện sẽ xảy ra với tỷ lệ đó. Khi cơ sở ước tính yếu, nên diễn đạt đây là ước lượng có độ bất định cao.

## 5. Giới hạn khi định lượng tác động và tổn thất

### Khó quy đổi mọi hậu quả thành tiền

Một số tác động có thể ước tính tương đối trực tiếp như doanh thu mất đi, chi phí thuê chuyên gia ứng phó, thay thế thiết bị hoặc khôi phục dữ liệu. Tuy nhiên, nhiều hậu quả khó quy đổi thành tiền một cách đáng tin cậy:

- Mất niềm tin của khách hàng và đối tác.
- Ảnh hưởng đến quyền riêng tư, danh dự hoặc quyền lợi cá nhân.
- Mất bí mật kinh doanh hoặc lợi thế cạnh tranh trong tương lai.
- Gián đoạn dịch vụ thiết yếu hoặc ảnh hưởng đến an toàn con người.
- Tác động dài hạn đến thương hiệu và khả năng thu hút nhân lực.
- Hệ quả pháp lý, xã hội hoặc uy tín khó xác định ngay sau sự cố.

Việc không thể quy đổi chính xác không có nghĩa tác động đó không quan trọng. Có thể sử dụng thang định tính, chỉ số riêng, ngưỡng không chấp nhận hoặc mô tả kịch bản bổ sung bên cạnh số tiền ước tính.

### Tổn thất trực tiếp và gián tiếp

Tổn thất trực tiếp có thể gồm chi phí điều tra, khôi phục, thay thế, thuê tư vấn và hoàn tiền. Tổn thất gián tiếp có thể gồm doanh thu mất trong tương lai, khách hàng rời bỏ, chậm ra mắt sản phẩm, chi phí cơ hội và thời gian quản lý. Tổn thất gián tiếp thường khó xác định quan hệ nhân quả và thời gian ảnh hưởng.

Nếu tính cả doanh thu bị mất và lợi nhuận bị mất mà không phân biệt, tổ chức có thể đếm trùng. Nếu chỉ tính doanh thu mà bỏ qua chi phí biến đổi không còn phát sinh, ước tính cũng có thể sai. Cần định nghĩa rõ khoản mục và phương pháp tính.

### Phân biệt chi phí, tổn thất và giá trị tài sản

Giá trị thay thế một tài sản không nhất thiết bằng tổn thất khi tài sản bị mất. Chi phí mua máy chủ mới khác với tổn thất do dịch vụ ngừng hoạt động. Giá trị dữ liệu không chỉ là chi phí nhập lại; dữ liệu có thể không thể tái tạo hoặc có giá trị cạnh tranh. Cần tránh dùng một đại lượng thay cho đại lượng khác mà không giải thích.

### Tác động có thể kéo dài và tích lũy

Một sự cố có thể gây tổn thất ngay lập tức và tác động kéo dài nhiều tháng. Chi phí điều tra, kiện tụng, khắc phục, giám sát bổ sung và mất khách hàng có thể xuất hiện ở các thời điểm khác nhau. Ước tính cần xác định khoảng thời gian, phạm vi và cách xử lý chi phí tương lai.

### Khác biệt giữa tổn thất gộp và tổn thất ròng

Tổn thất gộp là mức thiệt hại trước khi tính các khoản bù đắp phù hợp. Tổn thất ròng có thể xem xét khoản bảo hiểm, bồi thường hoặc thu hồi, nhưng khả năng nhận được khoản bù đắp phụ thuộc điều kiện hợp đồng, giới hạn bảo hiểm, loại trừ và khả năng thanh toán. Không nên trừ toàn bộ giá trị bảo hiểm khỏi ước tính nếu chưa xác minh điều kiện và thời điểm chi trả.

## 6. Giới hạn của các chỉ số tổn thất kỳ vọng

Một cách định lượng đơn giản thường sử dụng:

- **SLE (Single Loss Expectancy):** tổn thất ước tính cho một lần xảy ra sự kiện.
- **ARO (Annualized Rate of Occurrence):** tần suất xảy ra ước tính trong một năm.
- **ALE (Annualized Loss Expectancy):** tổn thất kỳ vọng hằng năm, thường tính bằng SLE nhân ARO.

Ví dụ, nếu SLE được ước tính là 300 triệu đồng và ARO là 0,4 lần mỗi năm thì ALE là 120 triệu đồng mỗi năm. Đây là giá trị kỳ vọng theo các giả định đã chọn, không phải số tiền chắc chắn sẽ mất trong từng năm.

### Giá trị kỳ vọng che khuất phân phối tổn thất

Hai kịch bản có cùng ALE có thể có cấu trúc tổn thất rất khác nhau:

| Kịch bản | Tần suất trung bình | Tổn thất mỗi lần | ALE minh họa |
|---|---:|---:|---:|
| A: Sự cố nhỏ, lặp lại | 4 lần/năm | 30 triệu đồng | 120 triệu đồng/năm |
| B: Sự cố nghiêm trọng, hiếm | 0,1 lần/năm | 1,2 tỷ đồng | 120 triệu đồng/năm |

Mặc dù ALE bằng nhau, kịch bản B có thể gây khủng hoảng thanh khoản, gián đoạn dài hoặc tác động pháp lý lớn hơn. Chỉ so sánh giá trị kỳ vọng có thể bỏ qua mức độ nghiêm trọng của một sự kiện đơn lẻ và nhu cầu dự phòng.

### Giả định tần suất ổn định

ALE đơn giản thường giả định tần suất và tổn thất trung bình đủ ổn định trong khoảng phân tích. Điều đó có thể không đúng khi công nghệ, số lượng giao dịch, mức phơi nhiễm hoặc mối đe dọa thay đổi. Cần ghi rõ kỳ phân tích và điều kiện để ước tính có ý nghĩa.

### Giả định tổn thất mỗi lần đại diện

SLE trung bình có thể che khuất sự khác biệt giữa sự cố nhỏ và sự cố rất lớn. Nếu phân phối tổn thất lệch mạnh, giá trị trung bình có thể không mô tả tốt trải nghiệm thường gặp hoặc kịch bản cực đoan. Khi dữ liệu cho phép, nên xem xét phân phối, phân vị, kịch bản thấp/cơ sở/cao và mức tổn thất tối đa có thể hợp lý.

### Không dùng ALE như một ngân sách chắc chắn

ALE có thể hỗ trợ so sánh nhưng không tự động xác định ngân sách tối ưu. Quyết định còn phụ thuộc khẩu vị rủi ro, dòng tiền, khả năng chịu đựng tổn thất, nghĩa vụ bắt buộc, hiệu quả kiểm soát và chi phí triển khai. Một rủi ro có ALE thấp vẫn có thể không được chấp nhận nếu hậu quả vi phạm nghĩa vụ hoặc ảnh hưởng nghiêm trọng đến con người.

## 7. Giới hạn của mô hình và giả định

Mô hình định lượng đơn giản hóa thực tế để có thể tính toán. Mọi mô hình đều lựa chọn biến đầu vào, mối quan hệ, phạm vi và giả định; phần bị lược bỏ có thể ảnh hưởng đáng kể đến kết quả.

### Mô hình không bao phủ mọi cơ chế gây rủi ro

Một mô hình có thể tập trung vào sự cố mất dữ liệu nhưng bỏ qua lạm dụng quyền hợp lệ, gian lận nội bộ, sai sót quy trình hoặc rủi ro từ nhà thầu phụ. Nếu danh mục kịch bản đầu vào không đầy đủ, phép tính dù đúng vẫn không thể phản ánh toàn bộ mức phơi nhiễm.

### Giả định độc lập có thể sai

Nhiều phép tính giả định các sự kiện độc lập. Trong thực tế, một sự cố có thể làm tăng khả năng xảy ra các sự cố khác. Ví dụ, tài khoản định danh trung tâm bị chiếm quyền có thể ảnh hưởng đồng thời email, hệ thống quản trị, kho mã nguồn và nền tảng đám mây. Nếu xem từng hệ thống là rủi ro độc lập, tổng mức rủi ro có thể bị đánh giá thấp.

### Tương quan thay đổi theo tình huống

Hai sự kiện có thể ít tương quan trong hoạt động bình thường nhưng trở nên phụ thuộc mạnh trong khủng hoảng. Một nhà cung cấp có thể đồng thời cung cấp hạ tầng, sao lưu và giám sát; khi nhà cung cấp gặp sự cố diện rộng, nhiều lớp bảo vệ cùng suy giảm. Mô hình cần xem xét phụ thuộc chung và tình huống cực đoan.

### Mô hình có thể không phản ánh thay đổi hành vi

Kẻ tấn công và người dùng điều chỉnh hành vi khi kiểm soát thay đổi. Một biện pháp mới có thể làm giảm một loại sự kiện nhưng đẩy hoạt động sang điểm yếu khác. Mô hình dựa trên hành vi lịch sử có thể không dự đoán được phản ứng này.

### Sai số mô hình

Sai số mô hình xuất hiện khi cấu trúc, quan hệ hoặc giả định không mô tả tốt hiện tượng. Ví dụ, dùng phân phối chuẩn cho tổn thất có đuôi dài có thể đánh giá thấp xác suất tổn thất rất lớn. Việc thêm nhiều biến hoặc chạy mô phỏng phức tạp không tự động giải quyết sai cấu trúc mô hình.

### Rủi ro từ mô hình và bảng tính

Lỗi công thức, đơn vị, tham chiếu ô, phiên bản dữ liệu, quyền sửa và sao chép bảng tính có thể làm sai kết quả. Mô hình tự xây dựng cần có người sở hữu, tài liệu phương pháp, kiểm tra độc lập, quản lý phiên bản và kiểm soát thay đổi.

## 8. Bất định: điều không thể loại bỏ bằng một con số

Định lượng cần phân biệt các nguồn bất định để chọn cách xử lý phù hợp.

### Bất định ngẫu nhiên

Bất định ngẫu nhiên (aleatory uncertainty) đến từ tính biến động vốn có của sự kiện. Ví dụ, số lượng yêu cầu độc hại mỗi ngày có thể thay đổi ngay cả khi hệ thống và biện pháp không đổi. Loại bất định này thường được mô tả bằng phân phối hoặc khoảng biến thiên.

### Bất định do thiếu hiểu biết

Bất định do thiếu hiểu biết (epistemic uncertainty) xuất phát từ dữ liệu, kiến thức hoặc mô hình chưa đầy đủ. Ví dụ, tổ chức chưa biết rõ nhà cung cấp lưu bản sao dữ liệu ở đâu hoặc chưa có dữ liệu đủ dài về thời gian khôi phục. Bất định này có thể giảm khi thu thập thêm bằng chứng, cải thiện giám sát hoặc kiểm thử.

### Bất định về phạm vi và định nghĩa

Các bên có thể chưa thống nhất “sự cố”, “gián đoạn”, “tổn thất” hoặc “dịch vụ trọng yếu” nghĩa là gì. Nếu phạm vi và định nghĩa không thống nhất, kết quả định lượng sẽ không thể so sánh đáng tin cậy.

### Bất định về tương lai

Thay đổi công nghệ, luật, thị trường, hành vi tấn công và quan hệ nhà cung cấp tạo ra bất định mà dữ liệu quá khứ không thể giải quyết hoàn toàn. Cần xem xét kịch bản tương lai và điều kiện kích hoạt đánh giá lại.

### Cách thể hiện bất định

- Dùng khoảng thấp – cơ sở – cao khi có thể giải thích căn cứ.
- Ghi mức tin cậy hoặc chất lượng dữ liệu theo tiêu chí nhất quán.
- Nêu rõ giả định chính và biến có ảnh hưởng lớn.
- Tách dữ liệu quan sát khỏi ước tính chuyên gia.
- Chỉ ra phần chưa biết và kế hoạch xác minh.
- Tránh dùng một điểm số duy nhất khi khoảng kết quả rộng hoặc phụ thuộc mạnh vào giả định.

## 9. Phân tích độ nhạy và kịch bản

Phân tích độ nhạy giúp xem kết quả thay đổi thế nào khi một hoặc nhiều đầu vào thay đổi. Nó không loại bỏ bất định, nhưng chỉ ra giả định nào ảnh hưởng lớn và nơi cần cải thiện dữ liệu.

### Phân tích độ nhạy một biến

Giữ các biến khác cố định và thay đổi một đầu vào, chẳng hạn tần suất sự cố, thời gian gián đoạn hoặc chi phí mỗi giờ. Nếu kết quả thay đổi rất lớn, biến đó cần được xác minh cẩn thận.

Ví dụ, tổn thất do gián đoạn dịch vụ phụ thuộc vào doanh thu hoặc lợi nhuận bị ảnh hưởng mỗi giờ và số giờ ngừng hoạt động. Nếu thời gian khôi phục ước tính thay đổi từ 2 giờ lên 12 giờ, kết quả tổn thất có thể tăng đáng kể. Tổ chức cần kiểm thử khả năng khôi phục để cải thiện căn cứ thay vì chỉ chọn một thời gian thuận tiện.

### Kịch bản thấp, cơ sở và cao

Kịch bản giúp mô tả các điều kiện khác nhau:

| Kịch bản | Điều kiện minh họa | Cách sử dụng |
|---|---|---|
| Thấp | Phạm vi ảnh hưởng hẹp, phát hiện sớm, khôi phục nhanh | Xem xét trường hợp thuận lợi nhưng vẫn hợp lý |
| Cơ sở | Điều kiện thường được kỳ vọng dựa trên bằng chứng hiện có | Hỗ trợ lập kế hoạch chính và so sánh phương án |
| Cao | Phạm vi lan rộng, phát hiện chậm hoặc phụ thuộc cùng lúc thất bại | Kiểm tra khả năng chịu đựng và nhu cầu dự phòng |

Kịch bản cao không nên là tình huống tưởng tượng không có cơ sở; cần nêu điều kiện khiến nó có thể xảy ra. Tương tự, kịch bản thấp không được giả định mọi kiểm soát luôn hoạt động hoàn hảo.

### Mô phỏng Monte Carlo

Khi có phân phối đầu vào đủ hợp lý, mô phỏng Monte Carlo có thể lấy mẫu nhiều lần để ước tính phân phối kết quả thay vì chỉ một giá trị trung bình. Phương pháp này hữu ích để xem xác suất vượt ngưỡng hoặc phạm vi kết quả, nhưng phụ thuộc mạnh vào cách chọn phân phối, tham số và quan hệ giữa biến. Mô phỏng nhiều lần không làm cho giả định sai trở nên đúng.

### Phân tích kịch bản cực đoan hợp lý

Tổ chức nên xem xét các tình huống hiếm nhưng có tác động lớn, như mất vùng hạ tầng, nhà cung cấp trọng yếu ngừng dịch vụ, tài khoản đặc quyền bị chiếm quyền hoặc dữ liệu sao lưu không thể khôi phục. Mục tiêu là kiểm tra khả năng chịu đựng và kế hoạch ứng phó, không nhất thiết phải gán một xác suất chính xác khi không có dữ liệu.

## 10. Giới hạn khi tổng hợp nhiều rủi ro

Lãnh đạo thường muốn biết tổng mức rủi ro của tổ chức hoặc danh mục rủi ro. Việc cộng các con số có thể tạo cảm giác dễ so sánh, nhưng tổng hợp có thể che khuất mối quan hệ và tác động đặc biệt.

### Rủi ro trùng lặp

Một sự cố có thể xuất hiện trong nhiều hồ sơ rủi ro, ví dụ rủi ro gián đoạn dịch vụ, rủi ro mất dữ liệu và rủi ro nhà cung cấp. Nếu mỗi hồ sơ đều tính toàn bộ cùng một khoản tổn thất, tổng số sẽ bị đếm trùng. Cần xác định sự kiện chung, hậu quả riêng và quy tắc phân bổ.

### Rủi ro phụ thuộc và tương quan

Không thể luôn cộng các giá trị kỳ vọng như thể các sự kiện độc lập. Một nguyên nhân chung có thể kích hoạt nhiều hậu quả cùng lúc. Khi dữ liệu không đủ để mô hình hóa tương quan, cần ghi rõ giới hạn và dùng kịch bản tập trung hoặc phân tích phụ thuộc.

### Trung bình che khuất rủi ro cực đoan

Tổng tổn thất kỳ vọng có thể thấp nhưng một kịch bản duy nhất có thể vượt khả năng chịu đựng của tổ chức. Cần xem xét thêm mức tổn thất lớn, phân vị, giới hạn thanh khoản, thời gian phục hồi và ngưỡng khẩu vị.

### Không thể cộng trực tiếp mọi loại tác động

Tổn thất tài chính, thời gian gián đoạn, số cá nhân bị ảnh hưởng và mức độ suy giảm uy tín không cùng đơn vị. Không nên cộng chúng thành một điểm số tùy ý nếu không có phương pháp quy đổi được phê duyệt. Có thể trình bày các chiều song song để người ra quyết định nhìn thấy toàn bộ tác động.

### Thứ hạng không phải thứ tự ưu tiên tuyệt đối

Một rủi ro có điểm định lượng cao không nhất thiết luôn được ưu tiên trước rủi ro khác. Nghĩa vụ bắt buộc, tác động đến con người, rủi ro vượt khẩu vị hoặc khả năng gây gián đoạn nghiêm trọng có thể cần ưu tiên cao dù giá trị kỳ vọng thấp hơn.

## 11. Giới hạn khi so sánh chi phí và lợi ích kiểm soát

Phân tích định lượng thường được dùng để so sánh chi phí triển khai kiểm soát với mức tổn thất kỳ vọng được giảm. Cách tiếp cận này hữu ích nhưng có một số giới hạn.

### Hiệu quả kiểm soát khó đo chính xác

Một giải pháp có thể giảm xác suất, giảm tác động, tăng khả năng phát hiện hoặc rút ngắn thời gian khôi phục. Các hiệu ứng này khó quy đổi thành một tỷ lệ giảm rủi ro duy nhất nếu chưa có dữ liệu hoặc kiểm thử. Không nên mặc định một công cụ giảm 80% rủi ro chỉ dựa trên tuyên bố của nhà cung cấp.

### Chi phí không chỉ là giá mua

Chi phí kiểm soát có thể gồm mua sắm, triển khai, tích hợp, đào tạo, vận hành, giám sát, nâng cấp, gián đoạn chuyển đổi và chi phí cơ hội. Nếu chỉ so sánh giá giấy phép với ALE, kết luận có thể thiếu.

### Lợi ích có thể nằm ngoài tổn thất kỳ vọng

Kiểm soát có thể hỗ trợ tuân thủ, tăng niềm tin khách hàng, cải thiện khả năng kiểm toán, giảm thời gian xử lý và hỗ trợ nhiều quy trình. Một phần lợi ích không thể đo chính xác bằng tiền nhưng vẫn có ý nghĩa.

### Rủi ro tồn tại dù kiểm soát được triển khai

Kiểm soát hiếm khi loại bỏ hoàn toàn rủi ro. Cần ước tính rủi ro còn lại và kiểm tra liệu nó có nằm trong khẩu vị hoặc ngưỡng đã phê duyệt. So sánh trước và sau cần dùng cùng phạm vi, định nghĩa và giả định để tránh kết luận sai.

### Tuân thủ bắt buộc không chỉ là bài toán ROI

Một số yêu cầu pháp lý, hợp đồng hoặc chính sách bắt buộc phải đáp ứng. Tổ chức không thể tự động từ chối kiểm soát chỉ vì lợi ích tài chính ước tính thấp hơn chi phí. Quyết định cần xét nghĩa vụ và thẩm quyền, không chỉ phép tính hoàn vốn.

## 12. Kết hợp định lượng với định tính

Định lượng và định tính trả lời những câu hỏi khác nhau và có thể bổ sung cho nhau.

| Phương pháp | Điểm mạnh | Giới hạn |
|---|---|---|
| Định lượng | Hỗ trợ so sánh bằng số, ước tính tổn thất và phân tích biến động | Phụ thuộc dữ liệu, mô hình và giả định; khó lượng hóa tác động phi tài chính |
| Định tính | Dùng được khi dữ liệu hạn chế; diễn đạt tác động, bối cảnh và đánh giá chuyên gia | Có thể chịu thiên kiến; thang điểm dễ bị hiểu khác nhau |
| Kịch bản | Làm rõ điều kiện, chuỗi sự kiện và hậu quả | Phụ thuộc chất lượng xây dựng kịch bản; không tự cung cấp xác suất chính xác |
| Đánh giá hỗn hợp | Kết hợp số liệu với bối cảnh, giả định và phán đoán | Cần quy tắc nhất quán để tránh chọn phương pháp có lợi cho kết luận mong muốn |

### Khi nào nên ưu tiên định tính?

- Dữ liệu quá ít hoặc không đáng tin để tính xác suất.
- Sự kiện mới, hiếm hoặc chưa từng xảy ra trong phạm vi quan sát.
- Tác động chính liên quan đến con người, quyền riêng tư, uy tín hoặc nghĩa vụ khó quy đổi thành tiền.
- Mô hình không thể mô tả phụ thuộc và điều kiện lan truyền.
- Cần quyết định nhanh trong sự cố hoặc khi dữ liệu chưa đầy đủ.

### Khi nào định lượng có giá trị cao?

- Có dữ liệu lịch sử và định nghĩa nhất quán.
- Các phương án có thể so sánh trên cùng phạm vi.
- Đầu vào và giả định có thể kiểm tra hoặc kiểm thử.
- Kết quả nhạy cảm với biến số có thể được phân tích.
- Người ra quyết định cần ước tính chi phí, tổn thất hoặc nhu cầu nguồn lực.

### Không ép mọi rủi ro thành một con số

Nếu một tác động không thể quy đổi đáng tin cậy, hãy trình bày nó riêng thay vì tạo ra một con số tùy ý. Một báo cáo có thể nêu tổn thất tài chính ước tính, thời gian gián đoạn, số lượng người bị ảnh hưởng và nghĩa vụ liên quan ở các cột riêng. Cách trình bày này giữ được thông tin quan trọng mà không che giấu khác biệt giữa các loại tác động.

## 13. Kiểm soát chất lượng mô hình định lượng

Mô hình cần được quản trị như một công cụ hỗ trợ quyết định. Tổ chức nên xác định ai xây dựng, ai rà soát, ai phê duyệt và khi nào cần kiểm định lại.

### Tài liệu hóa mô hình

Tài liệu cần mô tả:

- Mục đích, phạm vi và loại quyết định mô hình hỗ trợ.
- Định nghĩa sự kiện, tổn thất, tần suất và khoảng thời gian.
- Nguồn dữ liệu, ngày thu thập và cách xử lý dữ liệu thiếu.
- Các giả định, phân phối, tham số và quan hệ giữa biến.
- Công thức, phương pháp tính và đơn vị đo.
- Giới hạn, điều kiện không áp dụng và mức độ bất định.
- Kết quả kiểm tra, người rà soát và phiên bản mô hình.

### Kiểm tra dữ liệu đầu vào

Kiểm tra tính đầy đủ, chính xác, nhất quán, đại diện và khả năng truy xuất. Xác định dữ liệu có bị đếm trùng, thiếu sự kiện, thay đổi định nghĩa hoặc chịu ảnh hưởng của một giai đoạn bất thường không.

### Kiểm tra công thức và triển khai

Đối chiếu công thức với tài liệu phương pháp, kiểm tra đơn vị, tham chiếu, điều kiện biên và các trường hợp đặc biệt. Với bảng tính, nên bảo vệ vùng công thức, giới hạn quyền sửa, quản lý phiên bản và có người kiểm tra độc lập.

### Kiểm định và đối chiếu kết quả

So sánh kết quả với dữ liệu quan sát, kịch bản chuyên gia, mô hình khác hoặc các phép tính độc lập khi phù hợp. Kiểm tra xem kết quả có hợp lý về mặt nghiệp vụ và có thay đổi bất thường khi cập nhật đầu vào không.

### Rà soát định kỳ và theo sự kiện

Rà soát mô hình khi dữ liệu, công nghệ, mối đe dọa, phạm vi hoặc mục tiêu thay đổi. Sự cố lớn, sai lệch dự báo kéo dài hoặc phát hiện lỗi công thức cần kích hoạt đánh giá ngoài chu kỳ.

## 14. Trình bày kết quả định lượng có trách nhiệm

Người đọc cần hiểu kết quả đang nói về điều gì và không nên suy diễn điều gì từ con số.

Một báo cáo tốt nên nêu:

- Câu hỏi và quyết định mà phân tích hỗ trợ.
- Kịch bản, tài sản, phạm vi và khoảng thời gian.
- Nguồn dữ liệu và chất lượng dữ liệu.
- Phương pháp, công thức và giả định chính.
- Ước tính trung tâm, khoảng giá trị hoặc phân phối khi có cơ sở.
- Phân tích độ nhạy và các biến ảnh hưởng lớn.
- Tác động phi tài chính hoặc yếu tố chưa lượng hóa.
- Giới hạn, bất định và thông tin còn thiếu.
- So sánh phương án, rủi ro còn lại và đề xuất quyết định.
- Người sở hữu phân tích, người rà soát và ngày cập nhật.

### Dùng ngôn ngữ phản ánh mức độ chắc chắn

Nên viết “ước tính trong khoảng”, “theo dữ liệu quan sát”, “với giả định tần suất không đổi” hoặc “mức độ tin cậy còn hạn chế” khi phù hợp. Tránh viết “chắc chắn sẽ mất”, “rủi ro bằng không” hoặc “giải pháp loại bỏ hoàn toàn rủi ro” nếu bằng chứng không hỗ trợ.

### Không để số liệu che khuất quyết định quản trị

Kết quả định lượng là đầu vào cho quyết định, không thay thế trách nhiệm của risk owner hoặc người có thẩm quyền. Người ra quyết định cần xem khẩu vị rủi ro, nghĩa vụ, tác động phi tài chính, nguồn lực và khả năng chịu đựng. Nếu chấp nhận rủi ro, cần ghi rõ người phê duyệt, căn cứ, thời hạn và điều kiện xem xét lại.

## 15. Tình huống thực hành: ước tính tổn thất do gián đoạn dịch vụ

Một doanh nghiệp cung cấp dịch vụ giao dịch trực tuyến. Dịch vụ phụ thuộc vào nền tảng đám mây, cơ sở dữ liệu, dịch vụ định danh và cổng thanh toán. Nhóm quản trị rủi ro muốn so sánh chi phí triển khai phương án dự phòng với tổn thất có thể phát sinh khi dịch vụ gián đoạn.

### Xác định phạm vi và dữ liệu

Nhóm xác định thời gian phân tích là một năm, phạm vi gồm dịch vụ giao dịch và các thành phần cần thiết để xử lý thanh toán. Dữ liệu đầu vào gồm lịch sử gián đoạn, thời gian khôi phục, số giao dịch trung bình, biên lợi nhuận, chi phí ứng phó và các khoản bồi hoàn.

Nhóm nhận thấy dữ liệu lịch sử chỉ có một số sự cố nhỏ, chưa có tình huống mất toàn bộ vùng đám mây. Thời gian khôi phục trong báo cáo trước đây được đo từ thời điểm IT xác nhận sự cố, không phải từ lúc khách hàng bị ảnh hưởng. Vì vậy, dữ liệu chưa đủ để ước tính chính xác tần suất và thời gian gián đoạn diện rộng.

### Tạo ước tính minh họa

Giả sử nhóm sử dụng các giả định ban đầu sau để so sánh:

| Đầu vào | Ước tính minh họa | Giới hạn |
|---|---:|---|
| Tần suất gián đoạn đáng kể | 0,5 lần/năm | Dữ liệu ít và định nghĩa sự cố chưa đồng nhất |
| Thời gian gián đoạn mỗi lần | 4 giờ | Chưa có kiểm thử mất toàn bộ vùng |
| Tổn thất ước tính mỗi giờ | 80 triệu đồng | Chưa bao gồm đầy đủ mất niềm tin và chi phí dài hạn |
| Tổn thất mỗi lần | 320 triệu đồng | Dựa trên giả định thời gian và chi phí theo giờ |
| Tổn thất kỳ vọng năm | 160 triệu đồng | Giá trị kỳ vọng, không phải số tiền chắc chắn mất trong năm |

Phép tính 0,5 × 4 × 80 triệu đồng = 160 triệu đồng/năm chỉ minh họa cách xây dựng ước tính. Không nên dùng trực tiếp làm con số ngân sách nếu dữ liệu, giả định và phạm vi chưa được xác minh.

### Phân tích độ nhạy

Nhóm thay đổi thời gian gián đoạn và chi phí theo giờ để xem kết quả biến động:

| Kịch bản | Tần suất/năm | Giờ gián đoạn/lần | Tổn thất/giờ | Tổn thất kỳ vọng/năm |
|---|---:|---:|---:|---:|
| Thấp | 0,2 | 2 | 50 triệu đồng | 20 triệu đồng |
| Cơ sở | 0,5 | 4 | 80 triệu đồng | 160 triệu đồng |
| Cao | 0,8 | 12 | 120 triệu đồng | 1.152 triệu đồng |

Kịch bản cao không phải dự báo chắc chắn. Nó cho thấy kết quả nhạy với thời gian khôi phục và chi phí theo giờ. Nhóm cần kiểm thử khôi phục, xác minh dữ liệu doanh thu và phân tích tình huống mất vùng để cải thiện ước tính.

### Xem xét tác động chưa lượng hóa

Nhóm ghi nhận các tác động chưa được tính vào tiền như khiếu nại, mất niềm tin, nghĩa vụ thông báo, ảnh hưởng đến đối tác và nguy cơ không đáp ứng cam kết dịch vụ. Những tác động này được trình bày riêng trong hồ sơ rủi ro và không bị coi là bằng không.

### So sánh phương án và quyết định

Các phương án có thể gồm cải thiện sao lưu, triển khai dự phòng đa vùng, kiểm thử khôi phục thường xuyên, giảm phụ thuộc vào một nhà cung cấp hoặc thay đổi quy trình giao dịch khi dịch vụ lỗi. Nhóm so sánh chi phí đầu tư và vận hành, mức giảm thời gian khôi phục, phụ thuộc kỹ thuật và rủi ro còn lại.

Ủy ban rủi ro xem xét kết quả cùng khẩu vị rủi ro, mục tiêu dịch vụ và khả năng chịu đựng tổn thất. Nếu rủi ro vượt ngưỡng, quyết định cần được chuyển đến đúng cấp có thẩm quyền. Hồ sơ ghi rõ giả định, giới hạn, người phê duyệt và điều kiện đánh giá lại sau khi kiểm thử.

## 16. Những sai lầm thường gặp

**Coi con số là sự thật chắc chắn.** Ước tính phụ thuộc dữ liệu, phạm vi và giả định. Cần nêu rõ mức độ bất định và tránh khẳng định vượt quá bằng chứng.

**Dùng dữ liệu quá khứ như dự báo tương lai.** Công nghệ, mối đe dọa và quy trình thay đổi. Cần xem dữ liệu có còn đại diện cho môi trường hiện tại hay không.

**Xem không có sự cố là xác suất bằng không.** Sự kiện có thể hiếm, chưa được phát hiện hoặc chưa được báo cáo. Cần xem xét giới hạn quan sát và kịch bản hợp lý.

**Dùng dữ liệu ngành mà không kiểm tra tính tương đồng.** Khác biệt về quy mô, kiến trúc và cách báo cáo có thể khiến số liệu bên ngoài không phù hợp. Cần ghi điều kiện áp dụng.

**Quy đổi mọi hậu quả thành tiền bằng giả định tùy ý.** Tác động đến quyền riêng tư, con người, uy tín hoặc nghĩa vụ có thể không thể định giá đáng tin cậy. Nên trình bày riêng thay vì ép thành số.

**Chỉ nhìn ALE hoặc giá trị trung bình.** Giá trị kỳ vọng có thể che khuất sự kiện hiếm nhưng rất nghiêm trọng. Cần xem phân phối, kịch bản cao, khả năng chịu đựng và nhu cầu dự phòng.

**Giả định các rủi ro độc lập.** Một nguyên nhân chung có thể ảnh hưởng nhiều hệ thống. Cần xem phụ thuộc, tương quan và tác động dây chuyền.

**Tạo độ chính xác giả.** Nhiều chữ số thập phân không cải thiện dữ liệu yếu. Hãy làm tròn và trình bày khoảng phù hợp.

**Dùng mô phỏng phức tạp để che giấu giả định yếu.** Số lần mô phỏng lớn không khắc phục mô hình sai hoặc dữ liệu không đại diện. Cần kiểm tra cấu trúc và đầu vào trước.

**Bỏ qua kiểm định mô hình.** Công thức, bảng tính và tham số có thể sai hoặc lỗi thời. Cần quản lý phiên bản, rà soát độc lập và kiểm tra lại khi bối cảnh thay đổi.

**Để kết quả định lượng tự quyết định ưu tiên.** Nghĩa vụ, khẩu vị, tác động phi tài chính và khả năng chịu đựng vẫn cần được xem xét bởi người có thẩm quyền.

## 17. Câu hỏi tự kiểm tra

1. Vì sao phép tính đúng không bảo đảm kết quả định lượng đáng tin cậy?
2. Phân biệt thiếu dữ liệu lịch sử với dữ liệu không đại diện. Hãy nêu ví dụ cho mỗi trường hợp.
3. Vì sao không thể kết luận xác suất một sự kiện bằng không chỉ vì tổ chức chưa từng ghi nhận sự kiện đó?
4. Nêu ba loại tác động khó quy đổi thành tiền và cách trình bày chúng trong báo cáo.
5. Hai kịch bản có cùng ALE nhưng cấu trúc tổn thất khác nhau có thể dẫn đến quyết định khác nhau như thế nào?
6. Vì sao giả định độc lập có thể làm đánh giá thấp rủi ro của các hệ thống cùng phụ thuộc một nhà cung cấp?
7. Phân biệt bất định ngẫu nhiên và bất định do thiếu hiểu biết.
8. Phân tích độ nhạy giúp phát hiện điều gì và không thể giải quyết vấn đề nào?
9. Vì sao mô phỏng Monte Carlo không tự động làm tăng độ tin cậy của mô hình?
10. Một báo cáo định lượng cần công bố những giả định, giới hạn và thông tin nào để lãnh đạo sử dụng có trách nhiệm?

## Kết luận

Định lượng giúp tổ chức so sánh kịch bản và phương án bằng số liệu, nhưng kết quả luôn phụ thuộc vào dữ liệu, định nghĩa, giả định, mô hình và bối cảnh. Sự kiện hiếm, dữ liệu thiếu, tác động phi tài chính, phụ thuộc giữa các hệ thống và thay đổi môi trường có thể làm con số sai lệch hoặc tạo cảm giác chính xác giả. Vì vậy, cần trình bày khoảng giá trị, phân tích độ nhạy, kịch bản, chất lượng dữ liệu và giới hạn mô hình; kết hợp định lượng với đánh giá định tính và phán đoán chuyên gia; đồng thời duy trì kiểm định, quản lý phiên bản và trách nhiệm phê duyệt. Kết quả định lượng có giá trị khi giúp người có thẩm quyền hiểu rõ hơn điều chưa chắc chắn và đưa ra quyết định phù hợp với khẩu vị rủi ro của tổ chức.
