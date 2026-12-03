# Quantitative risk assessment

Trong quản trị rủi ro an toàn thông tin, tổ chức cần biết một rủi ro có thể gây ra tổn thất bao nhiêu, khả năng hoặc tần suất xảy ra ở mức nào, và biện pháp xử lý có đáng để đầu tư hay không. Đánh giá định tính giúp xếp hạng và trao đổi rủi ro bằng các mức như thấp, trung bình, cao. Đánh giá định lượng bổ sung các ước lượng bằng số, thường biểu diễn bằng tiền, xác suất, số lần xảy ra hoặc khoảng thời gian gián đoạn.

Đánh giá rủi ro định lượng (*quantitative risk assessment*) sử dụng dữ liệu, mô hình và giả định để ước tính khả năng xảy ra và quy mô tổn thất. Kết quả có thể hỗ trợ so sánh phương án kiểm soát, lập ngân sách, xác định mức dự phòng, trình bày rủi ro với lãnh đạo và theo dõi rủi ro còn lại. Con số định lượng chỉ hữu ích khi người đọc hiểu nguồn dữ liệu, khoảng bất định và giới hạn của mô hình.

Bài học này trình bày các khái niệm xác suất, tần suất và mức tổn thất; cách ước tính tổn thất đơn lẻ và tổn thất kỳ vọng hằng năm; các phương pháp phân tích kịch bản, phân phối tổn thất và mô phỏng; quy trình thu thập dữ liệu; ví dụ tính toán; cùng cách diễn giải kết quả để hỗ trợ quyết định quản trị rủi ro an toàn thông tin.

## 1. Đánh giá định lượng là gì?

Đánh giá định lượng là quá trình ước lượng rủi ro bằng giá trị số. Một mô hình đơn giản có thể kết hợp:

- **Khả năng hoặc tần suất:** Sự kiện có thể xảy ra với xác suất bao nhiêu trong một khoảng thời gian, hoặc trung bình xảy ra bao nhiêu lần trong một năm.
- **Mức tổn thất:** Nếu sự kiện xảy ra, tổ chức có thể chịu thiệt hại bao nhiêu.
- **Thời gian và phạm vi:** Ước lượng áp dụng cho một sự kiện, một dịch vụ, một tài sản hay toàn tổ chức trong khoảng thời gian nào.

Một cách biểu diễn cơ bản là tổn thất kỳ vọng:

\[
\text{Tổn thất kỳ vọng} = \text{Xác suất xảy ra} \times \text{Tổn thất khi xảy ra}
\]

Nếu xác suất được tính cho một năm và tổn thất được tính theo tiền, kết quả là tổn thất kỳ vọng trong một năm. Đây là giá trị trung bình dài hạn của mô hình, không phải số tiền chắc chắn sẽ mất trong năm tới. Một năm thực tế có thể không xảy ra sự kiện nào; một năm khác có thể xảy ra một sự kiện rất lớn hoặc nhiều sự kiện.

Trong quản trị rủi ro an toàn thông tin, tổn thất không chỉ là chi phí thay thiết bị hoặc khôi phục máy chủ. Nó có thể gồm chi phí ứng phó, điều tra, khôi phục, gián đoạn hoạt động, mất doanh thu, hỗ trợ khách hàng, nghĩa vụ pháp lý, yêu cầu của hợp đồng và ảnh hưởng danh tiếng. Cần xác định rõ thành phần tổn thất để tránh bỏ sót hoặc tính trùng.

## 2. Khi nào nên dùng phương pháp định lượng?

Phương pháp định lượng đặc biệt hữu ích khi tổ chức cần:

- So sánh nhiều phương án xử lý bằng chi phí và mức giảm tổn thất dự kiến.
- Ước tính ngân sách cho kiểm soát, bảo hiểm, dự phòng và năng lực ứng phó.
- Đánh giá tác động tài chính của gián đoạn dịch vụ hoặc sự cố dữ liệu.
- Xem xét mức độ tập trung rủi ro giữa nhiều dịch vụ, nhà cung cấp hoặc tài sản.
- Trình bày mức rủi ro với lãnh đạo theo cách có thể so sánh với mục tiêu tài chính và khẩu vị rủi ro.
- Theo dõi hiệu quả của biện pháp kiểm soát theo thời gian.

Không phải mọi rủi ro đều có đủ dữ liệu để tạo ra một con số đáng tin cậy. Với rủi ro mới, hiếm gặp, có hậu quả rất lớn hoặc phụ thuộc vào nhiều yếu tố khó quan sát, tổ chức có thể kết hợp ước lượng định lượng với đánh giá định tính, phân tích kịch bản và ý kiến chuyên gia. Một khoảng giá trị có giải thích thường có ích hơn một con số đơn lẻ tạo cảm giác chính xác giả tạo.

Đánh giá định lượng cũng không thay thế quyết định quản trị. Một rủi ro có tổn thất kỳ vọng thấp vẫn có thể không được chấp nhận nếu liên quan đến nghĩa vụ bắt buộc, an toàn con người, dữ liệu đặc biệt nhạy cảm hoặc giới hạn rủi ro đã được phê duyệt.

## 3. Các khái niệm và đại lượng cơ bản

### 3.1. Xác suất và tần suất

**Xác suất xảy ra** là khả năng một sự kiện xảy ra trong một khoảng thời gian xác định. Ví dụ, xác suất một dịch vụ gặp sự cố nghiêm trọng trong 12 tháng tới được ước lượng là 10%.

**Tần suất xảy ra** là số lần sự kiện xảy ra trong một đơn vị thời gian, thường là số lần mỗi năm. Ví dụ, một loại sự cố được ước tính xảy ra trung bình 0,2 lần mỗi năm. Tần suất 0,2 lần/năm không có nghĩa sự kiện xảy ra đúng 0,2 lần trong từng năm; nó là mức trung bình dài hạn.

Hai cách biểu diễn có liên hệ nhưng không hoàn toàn giống nhau. Nếu mô hình giả định các sự kiện xảy ra độc lập theo quá trình Poisson với tần suất trung bình \(\lambda\), xác suất có ít nhất một sự kiện trong khoảng thời gian \(t\) là:

\[
P(N \geq 1) = 1 - e^{-\lambda t}
\]

Ví dụ, tần suất 0,2 lần/năm tương ứng xác suất có ít nhất một sự kiện trong một năm khoảng \(1-e^{-0,2}\), tức xấp xỉ 18,1%, theo giả định mô hình trên. Nếu sự kiện có tính mùa vụ, phụ thuộc nhau hoặc xảy ra theo chiến dịch, giả định Poisson có thể không phù hợp.

Khi ghi xác suất hoặc tần suất, luôn nêu khoảng thời gian, phạm vi và định nghĩa sự kiện. “Xác suất 20%” thiếu thông tin nếu không biết đó là 20% trong một tháng, một năm hay trong toàn bộ vòng đời hệ thống.

### 3.2. Mức tổn thất khi một sự kiện xảy ra

Mức tổn thất (*loss magnitude*) là giá trị thiệt hại gắn với một sự kiện. Nó có thể là một giá trị ước tính, một khoảng giá trị hoặc một phân phối xác suất.

Tổn thất trực tiếp có thể gồm điều tra kỹ thuật, thuê chuyên gia ứng cứu, khôi phục dữ liệu, thay thế thiết bị và sửa chữa hệ thống. Tổn thất gián tiếp có thể gồm doanh thu mất đi, năng suất giảm, chi phí hỗ trợ khách hàng, chậm giao hàng, phạt hợp đồng hoặc chi phí pháp lý. Một sự kiện có thể tạo ra nhiều khoản tổn thất ở nhiều đơn vị.

Nên phân biệt:

- **Tổn thất sơ cấp:** Phát sinh trực tiếp từ sự kiện, chẳng hạn chi phí điều tra, khôi phục và vận hành ứng cứu.
- **Tổn thất thứ cấp:** Phát sinh do phản ứng của khách hàng, đối tác, cơ quan quản lý hoặc các bên khác, chẳng hạn mất hợp đồng, yêu cầu bồi thường hoặc chi phí xử lý khiếu nại.
- **Tổn thất hữu hình:** Có thể quy đổi tương đối trực tiếp thành tiền, như chi phí nhân sự ứng cứu hoặc doanh thu bị mất.
- **Tổn thất khó định giá:** Ảnh hưởng niềm tin, uy tín, cơ hội kinh doanh hoặc hậu quả dài hạn. Có thể cần khoảng ước lượng, chỉ số đại diện hoặc mô tả riêng.

Không nên mặc định giá trị sổ sách của một tài sản là giới hạn trên của tổn thất. Một cơ sở dữ liệu có thể có giá trị ghi sổ thấp nhưng sự cố liên quan đến dữ liệu đó gây chi phí pháp lý, hỗ trợ khách hàng và gián đoạn lớn hơn nhiều.

### 3.3. Giá trị tài sản và hệ số phơi nhiễm

Trong mô hình tổn thất đơn giản, có thể sử dụng:

- \(AV\) (*Asset Value*): Giá trị tài sản hoặc giá trị cơ sở dùng trong ước tính.
- \(EF\) (*Exposure Factor*): Tỷ lệ giá trị bị mất hoặc bị ảnh hưởng khi sự kiện xảy ra.
- \(SLE\) (*Single Loss Expectancy*): Tổn thất ước tính cho một lần xảy ra.

\[
SLE = AV \times EF
\]

Ví dụ, nếu giá trị cơ sở được xác định là 4 tỷ đồng và hệ số phơi nhiễm là 30%, tổn thất ước tính cho một sự kiện là 1,2 tỷ đồng. Giá trị cơ sở và hệ số phải có căn cứ; với sự cố dữ liệu, AV có thể là một cơ sở ước lượng tổng hợp chứ không nhất thiết là giá mua hoặc giá trị kế toán của máy chủ.

### 3.4. Tần suất tổn thất hằng năm và ALE

**ARO** (*Annualized Rate of Occurrence*) là số lần xảy ra trung bình trong một năm theo mô hình. **ALE** (*Annualized Loss Expectancy*) là tổn thất kỳ vọng hằng năm:

\[
ALE = SLE \times ARO
\]

Ví dụ, SLE là 1,2 tỷ đồng và ARO là 0,25 lần/năm thì ALE bằng 300 triệu đồng/năm. Đây là kỳ vọng trung bình theo giả định, không phải dự báo chắc chắn tổ chức sẽ chi đúng 300 triệu đồng trong năm.

Nếu tổ chức có nhiều loại kịch bản tổn thất không trùng nhau, có thể tính tổn thất kỳ vọng cho từng kịch bản rồi cộng lại. Phải kiểm tra sự kiện có bị tính ở nhiều kịch bản hay không, nếu không tổng số sẽ bị phóng đại.

### 3.5. Tổn thất kỳ vọng và phân phối tổn thất

Giá trị kỳ vọng là trung bình có trọng số theo xác suất. Nó không cho biết toàn bộ mức độ biến động. Hai rủi ro có cùng tổn thất kỳ vọng có thể có đặc điểm rất khác nhau:

- Rủi ro A có thể gây tổn thất khoảng 100 triệu đồng gần như mỗi năm.
- Rủi ro B có thể hiếm khi xảy ra nhưng khi xảy ra có thể gây tổn thất hàng chục tỷ đồng.

Vì vậy, ngoài giá trị kỳ vọng, cần xem xét phân phối tổn thất, mức tổn thất ở các phân vị, xác suất vượt một ngưỡng và khả năng xảy ra kịch bản nghiêm trọng.

## 4. Nguồn dữ liệu và cách hình thành ước lượng

Ước lượng định lượng nên dựa trên nhiều nguồn dữ liệu, được đánh giá theo độ tin cậy và mức độ phù hợp:

| Nguồn dữ liệu | Có thể cung cấp | Điểm cần xem xét |
|---|---|---|
| Nhật ký sự cố nội bộ | Số lần, loại sự kiện, thời gian gián đoạn, hệ thống bị ảnh hưởng | Sự cố nhỏ có thể không được báo cáo; cách ghi nhận có thể thay đổi |
| Hồ sơ tổn thất và kế toán | Chi phí ứng cứu, khôi phục, bồi thường, doanh thu bị mất | Có thể thiếu chi phí cơ hội hoặc tổn thất khó định giá |
| Dữ liệu vận hành | Thời gian ngừng dịch vụ, lỗi, tải, độ trễ, thời gian khôi phục | Cần liên kết chỉ số kỹ thuật với tác động nghiệp vụ |
| Kết quả kiểm thử và kiểm toán | Lỗ hổng, điểm yếu kiểm soát, tỷ lệ khắc phục | Phát hiện không tự động tương đương với xác suất sự cố |
| Thông tin nhà cung cấp và bảo hiểm | Lịch sử tổn thất, điều khoản, giới hạn bồi thường | Phạm vi và điều kiện hợp đồng có thể khác nhau |
| Dữ liệu ngành và bên ngoài | Xu hướng tấn công, sự cố công khai, thống kê thị trường | Có thể khác quy mô, năng lực phòng thủ và bối cảnh của tổ chức |
| Ý kiến chuyên gia | Ước lượng khi dữ liệu ít hoặc sự kiện hiếm | Cần ghi nhận người đánh giá, giả định và mức tự tin |

Khi dùng dữ liệu lịch sử, cần kiểm tra:

- Sự kiện được định nghĩa có nhất quán qua các năm không?
- Có thay đổi về kiến trúc, quy mô, số lượng người dùng hoặc mức độ phụ thuộc không?
- Có sự kiện nào bị bỏ sót do chưa có cơ chế báo cáo?
- Dữ liệu có đại diện cho dịch vụ hoặc nhóm rủi ro đang đánh giá không?
- Các khoản tổn thất có bị ghi trùng giữa nhiều bộ phận không?
- Có yếu tố bất thường nào khiến dữ liệu lịch sử không còn phù hợp để ngoại suy?

Nếu dữ liệu ít, có thể dùng khoảng thấp – cơ sở – cao. Ví dụ, nhóm chuyên gia ước lượng số giờ gián đoạn trong kịch bản từ 4 đến 12 giờ, với giá trị cơ sở 7 giờ. Cần ghi rõ vì sao chọn các mức và yếu tố nào có thể làm ước lượng thay đổi.

## 5. Các phương pháp định lượng thường dùng

### 5.1. Ước tính theo kịch bản

Phân tích kịch bản mô tả một tình huống cụ thể, sau đó ước tính tần suất và mức tổn thất. Mỗi kịch bản cần nêu:

1. Điều kiện hoặc nguyên nhân khởi phát.
2. Sự kiện có thể xảy ra.
3. Tài sản, dịch vụ và đơn vị chịu ảnh hưởng.
4. Các khoản tổn thất trực tiếp và gián tiếp.
5. Tần suất hoặc xác suất trong khoảng thời gian xác định.
6. Các giả định, kiểm soát hiện có và mức độ tự tin.

Kịch bản có thể là tài khoản quản trị bị chiếm đoạt, dữ liệu khách hàng bị tiết lộ, ransomware làm gián đoạn hoạt động, nhà cung cấp đám mây ngừng dịch vụ hoặc bản sao lưu không thể khôi phục. Phân tích kịch bản đặc biệt hữu ích khi dữ liệu sự cố còn ít nhưng tổ chức hiểu được cơ chế gây tổn thất.

### 5.2. Mô hình tần suất và mức tổn thất

Một mô hình có thể tách hai câu hỏi:

- Sự kiện tổn thất xảy ra bao nhiêu lần trong một khoảng thời gian?
- Mỗi sự kiện gây tổn thất ở mức nào?

Tần suất có thể được ước lượng từ lịch sử sự cố, số lần tiếp xúc với mối đe dọa, kết quả kiểm thử hoặc ý kiến chuyên gia. Mức tổn thất có thể được ước lượng bằng các khoản chi phí, thời gian gián đoạn, quy mô dữ liệu, số khách hàng ảnh hưởng và nghĩa vụ liên quan.

Mô hình FAIR (*Factor Analysis of Information Risk*) là một cách tiếp cận phân tích rủi ro thông tin theo các yếu tố tần suất sự kiện tổn thất và mức tổn thất. Ở mức khái quát, cách tiếp cận này giúp tách tần suất sự kiện đe dọa, khả năng sự kiện dẫn đến tổn thất và các thành phần tổn thất sơ cấp, thứ cấp. Khi áp dụng một mô hình cụ thể, tổ chức cần dùng định nghĩa và phương pháp của mô hình đó nhất quán, tránh ghép công thức từ nhiều phương pháp mà không kiểm tra giả định.

### 5.3. Phân tích phân phối tổn thất

Thay vì gán một giá trị duy nhất cho mỗi sự kiện, có thể mô tả mức tổn thất bằng phân phối. Ví dụ:

- Tổn thất thấp có thể xảy ra thường xuyên khi sự cố được phát hiện sớm.
- Tổn thất trung bình có thể xảy ra khi cần điều tra, khôi phục và hỗ trợ khách hàng.
- Tổn thất rất lớn có thể xảy ra khi dữ liệu nhạy cảm bị lộ trên diện rộng hoặc dịch vụ trọng yếu ngừng hoạt động lâu.

Phân phối giúp thể hiện cả các trường hợp thường gặp và đuôi phân phối có hậu quả lớn. Cần tránh giả định rằng tổn thất luôn tuân theo phân phối chuẩn; dữ liệu tổn thất an toàn thông tin thường lệch, có nhiều giá trị nhỏ và một số ít giá trị rất lớn.

### 5.4. Mô phỏng Monte Carlo

Mô phỏng Monte Carlo dùng nhiều lần lấy mẫu từ các phân phối đầu vào để tạo ra một phân phối kết quả. Ví dụ, tổ chức có thể mô hình hóa:

- Tần suất sự cố mỗi năm.
- Số giờ gián đoạn nếu sự cố xảy ra.
- Chi phí ứng cứu theo quy mô sự cố.
- Số lượng khách hàng bị ảnh hưởng.
- Chi phí hỗ trợ, pháp lý hoặc bồi thường.

Ở mỗi lần mô phỏng, mô hình lấy một giá trị từ từng phân phối đầu vào, tính tổng tổn thất, rồi lặp lại nhiều lần. Kết quả có thể cho biết tổn thất trung bình, trung vị, phân vị 90% hoặc xác suất vượt một ngưỡng ngân sách.

Monte Carlo không tự làm cho mô hình chính xác. Kết quả phụ thuộc vào chất lượng phân phối đầu vào, giả định về quan hệ giữa các biến, cách xử lý sự kiện hiếm và số lượng mô phỏng. Nếu các biến có tương quan nhưng mô hình coi chúng độc lập, kết quả có thể đánh giá thấp rủi ro tập trung hoặc rủi ro dây chuyền.

### 5.5. Phân tích độ nhạy và điểm hòa vốn

Phân tích độ nhạy xem kết quả thay đổi thế nào khi thay đổi một hoặc nhiều giả định. Ví dụ, tổn thất kỳ vọng có thể nhạy với tần suất sự cố, thời gian gián đoạn, chi phí mỗi giờ hoặc tỷ lệ dữ liệu bị ảnh hưởng.

Phân tích điểm hòa vốn giúp xác định điều kiện để một biện pháp kiểm soát có lợi về mặt tài chính. Nếu chi phí kiểm soát là cố định, tổ chức có thể tính mức giảm tổn thất kỳ vọng tối thiểu cần đạt để chi phí được bù đắp. Tuy nhiên, các nghĩa vụ bắt buộc, yêu cầu hợp đồng hoặc tác động không thể chấp nhận vẫn cần được xem xét độc lập với phép tính tài chính.

### 5.6. Cây quyết định và phân tích phương án

Cây quyết định mô tả các lựa chọn, sự kiện có thể xảy ra và kết quả tương ứng. Phương pháp này hữu ích khi tổ chức cần so sánh phương án xử lý, chẳng hạn tiếp tục vận hành hệ thống cũ, nâng cấp, chuyển sang dịch vụ mới hoặc thuê ngoài.

Mỗi nhánh cần ghi xác suất, chi phí và kết quả. Giá trị kỳ vọng của một phương án được tính từ tổng giá trị của các kết quả nhân với xác suất tương ứng. Cần tính cả chi phí chuyển đổi, thời gian triển khai, rủi ro phát sinh trong chuyển đổi và chi phí duy trì lâu dài.

## 6. Quy trình thực hiện đánh giá định lượng

Một quy trình thực tế có thể gồm các bước sau:

1. **Xác định mục tiêu và phạm vi:** Nêu quyết định cần hỗ trợ, dịch vụ hoặc tài sản được đánh giá, thời hạn phân tích, đơn vị tiền tệ và phạm vi tổn thất.
2. **Mô tả kịch bản rủi ro:** Viết rõ nguyên nhân, sự kiện, hậu quả và các điều kiện khiến sự kiện có thể xảy ra.
3. **Xác định đại lượng cần ước lượng:** Chọn xác suất hay tần suất, mức tổn thất, thời gian gián đoạn, số lần sự kiện hoặc các chỉ số khác.
4. **Thu thập và kiểm tra dữ liệu:** Kết hợp dữ liệu nội bộ, dữ liệu bên ngoài và ý kiến chuyên gia; kiểm tra tính đầy đủ, nhất quán và khả năng đại diện.
5. **Chọn phương pháp và mô hình:** Dùng công thức đơn giản, phân tích kịch bản, phân phối tổn thất, mô phỏng hoặc cây quyết định tùy mức độ phức tạp và dữ liệu.
6. **Ghi nhận giả định và khoảng bất định:** Nêu rõ giả định, khoảng thấp – cơ sở – cao, mức tự tin và các yếu tố chưa biết.
7. **Tính toán và kiểm tra:** Tính kết quả, kiểm tra đơn vị, thời gian, phép cộng, nguy cơ đếm trùng và độ nhạy với giả định.
8. **So sánh với tiêu chí và khẩu vị rủi ro:** Đánh giá mức phơi nhiễm, ngưỡng được phê duyệt và giới hạn thẩm quyền.
9. **So sánh phương án xử lý:** Ước tính mức giảm tổn thất, chi phí triển khai, chi phí vận hành và rủi ro còn lại.
10. **Trình bày, phê duyệt và theo dõi:** Ghi người đánh giá, người chịu trách nhiệm rủi ro, người phê duyệt, quyết định, ngày rà soát và chỉ số theo dõi.

Kết quả phải gắn với một quyết định cụ thể. Ví dụ, “ALE 300 triệu đồng/năm” chỉ là thông tin đầu vào; quyết định có thể là đầu tư kiểm soát, chấp nhận rủi ro trong thẩm quyền, yêu cầu đánh giá thêm hoặc chuyển cấp.

## 7. Ví dụ tính toán: Rủi ro lộ dữ liệu trên dịch vụ trực tuyến

Một doanh nghiệp vận hành dịch vụ trực tuyến lưu dữ liệu khách hàng trên nền tảng đám mây. Nhóm quản trị rủi ro cần ước tính tổn thất hằng năm từ kịch bản dữ liệu bị truy cập trái phép để so sánh một biện pháp cải thiện quản lý quyền.

Để minh họa, nhóm sử dụng mô hình đơn giản:

- Giá trị cơ sở dùng trong tính toán: 4 tỷ đồng.
- Hệ số phơi nhiễm: 30%.
- Tần suất sự kiện tổn thất ước tính: 0,25 lần/năm.

**Bước 1: Tính tổn thất cho một sự kiện.**

\[
SLE = AV \times EF = 4.000.000.000 \times 30\% = 1.200.000.000
\]

SLE là 1,2 tỷ đồng cho một sự kiện theo các giả định đã chọn.

**Bước 2: Tính tổn thất kỳ vọng hằng năm.**

\[
ALE = SLE \times ARO = 1.200.000.000 \times 0,25 = 300.000.000
\]

ALE ước tính là 300 triệu đồng/năm. Tần suất 0,25 lần/năm là mức trung bình theo mô hình, không có nghĩa cứ bốn năm sẽ xảy ra đúng một lần.

**Bước 3: Ước tính sau khi triển khai biện pháp.**

Doanh nghiệp xem xét kiểm soát quyền truy cập, rà soát định kỳ và cảnh báo truy cập bất thường. Nhóm ước tính sau kiểm soát:

- Giá trị cơ sở vẫn là 4 tỷ đồng.
- Hệ số phơi nhiễm giảm còn 22,5%.
- Tần suất sự kiện tổn thất giảm còn 0,10 lần/năm.

\[
SLE_{\text{sau}} = 4.000.000.000 \times 22,5\% = 900.000.000
\]

\[
ALE_{\text{sau}} = 900.000.000 \times 0,10 = 90.000.000
\]

Tổn thất kỳ vọng giảm từ 300 triệu xuống 90 triệu đồng/năm, tức giảm 210 triệu đồng/năm theo mô hình.

**Bước 4: So sánh với chi phí kiểm soát.**

Giả sử chi phí thường niên để vận hành và duy trì biện pháp là 120 triệu đồng. Mức giảm tổn thất kỳ vọng lớn hơn chi phí thường niên 90 triệu đồng. Xét riêng mô hình tài chính đơn giản, phương án có lợi ích kỳ vọng ròng dương.

| Chỉ tiêu | Trước kiểm soát | Sau kiểm soát |
|---|---:|---:|
| AV | 4 tỷ đồng | 4 tỷ đồng |
| EF | 30% | 22,5% |
| SLE | 1,2 tỷ đồng | 900 triệu đồng |
| ARO | 0,25 lần/năm | 0,10 lần/năm |
| ALE | 300 triệu đồng/năm | 90 triệu đồng/năm |

Phép tính trên chỉ là ví dụ minh họa. Giá trị cơ sở, hệ số phơi nhiễm, tần suất và chi phí kiểm soát phải được xác minh theo bối cảnh thực tế. Nhóm đánh giá cũng cần xem xét liệu kiểm soát có làm giảm đồng thời cả tần suất và mức tổn thất hay không, tránh ghi nhận lợi ích hai lần cho cùng một tác động.

Ngoài lợi ích tài chính, doanh nghiệp cần xem xét nghĩa vụ bảo vệ dữ liệu, yêu cầu hợp đồng, tác động đến khách hàng và khẩu vị rủi ro. Nếu mức rủi ro còn lại vượt giới hạn được phê duyệt, người chịu trách nhiệm phải chuyển cấp theo quy trình ngay cả khi phép tính chi phí – lợi ích có vẻ thuận lợi.

## 8. Đánh giá rủi ro vốn có và rủi ro còn lại

Đánh giá định lượng có thể được thực hiện trước và sau khi tính đến các biện pháp kiểm soát:

- **Rủi ro vốn có (*inherent risk*):** Ước lượng mức rủi ro trước khi tính hiệu quả của kiểm soát hiện có.
- **Rủi ro hiện tại:** Ước lượng mức phơi nhiễm với các kiểm soát đang được triển khai và có bằng chứng vận hành.
- **Rủi ro còn lại (*residual risk*):** Mức rủi ro vẫn tồn tại sau khi áp dụng các biện pháp xử lý đã chọn.
- **Rủi ro dự kiến sau xử lý:** Ước lượng tương lai dựa trên giả định rằng biện pháp mới sẽ được triển khai và hoạt động như thiết kế.

Không nên coi rủi ro dự kiến sau xử lý là rủi ro còn lại đã được xác nhận. Sau khi kiểm soát được triển khai, cần kiểm tra thiết kế, phạm vi bao phủ và hiệu quả vận hành, sau đó cập nhật dữ liệu và ước lượng. Nếu kiểm soát không hoạt động như kỳ vọng, mức rủi ro còn lại phải được điều chỉnh.

Khi so sánh trước và sau kiểm soát, cần dùng cùng định nghĩa kịch bản, phạm vi, đơn vị tiền tệ và khoảng thời gian. Nếu phạm vi hoặc giả định thay đổi, báo cáo phải giải thích để người đọc không nhầm sự thay đổi mô hình với hiệu quả của kiểm soát.

## 9. Bất định, giới hạn và cách diễn giải

Ước lượng định lượng luôn chứa bất định. Một số nguồn bất định thường gặp:

- **Thiếu dữ liệu:** Sự cố hiếm gặp hoặc chưa từng xảy ra trong tổ chức.
- **Thiếu báo cáo:** Sự cố nhỏ, gần xảy ra hoặc lỗi nội bộ không được ghi nhận đầy đủ.
- **Thay đổi bối cảnh:** Công nghệ, nhà cung cấp, số lượng người dùng và chiến thuật tấn công thay đổi.
- **Giả định mô hình:** Mối quan hệ giữa các biến, phân phối đầu vào và cách tính tổn thất có thể không phản ánh đúng thực tế.
- **Tổn thất khó định giá:** Uy tín, niềm tin, cơ hội kinh doanh và hậu quả pháp lý có thể khó quy đổi thành tiền.
- **Tương quan và phụ thuộc:** Một sự kiện có thể kích hoạt nhiều sự kiện khác hoặc ảnh hưởng nhiều dịch vụ cùng lúc.

Nên trình bày khoảng ước lượng và mức tự tin. Ví dụ: “Tổn thất cho một sự kiện được ước lượng trong khoảng 0,8–2,0 tỷ đồng; giá trị cơ sở 1,2 tỷ đồng; độ tin cậy trung bình do dữ liệu nội bộ còn hạn chế.” Cách trình bày này cho người ra quyết định thấy cả quy mô lẫn chất lượng của thông tin.

Một số chỉ số phân phối có thể hữu ích:

- **Giá trị trung bình:** Kỳ vọng của phân phối tổn thất; khi dùng dữ liệu lịch sử, có thể ước lượng bằng trung bình số học của các quan sát phù hợp.
- **Trung vị (P50):** Mức mà 50% kết quả mô phỏng không vượt quá.
- **Phân vị P90:** Mức mà 90% kết quả không vượt quá theo mô hình.
- **Xác suất vượt ngưỡng:** Khả năng tổn thất vượt một mức ngân sách hoặc giới hạn được chọn.

P90 không có nghĩa chắc chắn tổn thất sẽ thấp hơn giá trị đó trong 90% mọi hoàn cảnh. Nó chỉ có ý nghĩa theo dữ liệu, phân phối và giả định của mô hình đang sử dụng. Với rủi ro đuôi phân phối lớn, cần xem thêm kịch bản cực đoan và khả năng tổ chức hấp thụ tổn thất.

Không nên trình bày kết quả như thể mọi giá trị đều chính xác đến từng đồng. Làm tròn phù hợp với chất lượng dữ liệu, ghi rõ đơn vị và tránh dùng nhiều chữ số thập phân khi ước lượng đầu vào chỉ ở mức sơ bộ.

## 10. So sánh phương án xử lý và hiệu quả kiểm soát

Khi so sánh phương án, cần xem xét ít nhất:

- Mức giảm xác suất hoặc tần suất sự kiện.
- Mức giảm tổn thất nếu sự kiện xảy ra.
- Chi phí đầu tư ban đầu và chi phí vận hành định kỳ.
- Thời gian triển khai và rủi ro trong quá trình chuyển đổi.
- Tác động đến hiệu năng, trải nghiệm người dùng và hoạt động nghiệp vụ.
- Nghĩa vụ pháp lý, hợp đồng và yêu cầu bắt buộc.
- Mức rủi ro còn lại và thẩm quyền chấp nhận.

Một phép tính đơn giản về lợi ích tài chính kỳ vọng:

\[
\text{Lợi ích ròng hằng năm} =
\text{Mức giảm ALE} - \text{Chi phí kiểm soát hằng năm}
\]

Nếu cần so sánh trong nhiều năm, có thể tính dòng tiền theo thời gian và chiết khấu về hiện tại. Phải thống nhất cách xử lý lạm phát, tỷ lệ chiết khấu, chi phí triển khai một lần, chi phí vận hành và thời gian sử dụng kiểm soát.

Kết quả tài chính không phải tiêu chí duy nhất. Một biện pháp có thể cần triển khai vì nghĩa vụ bắt buộc, điều kiện hợp đồng hoặc mức rủi ro vượt khẩu vị, dù lợi ích tài chính kỳ vọng khó chứng minh. Ngược lại, một kiểm soát có lợi ích kỳ vọng dương trên giấy vẫn cần được kiểm tra về tính khả thi và hiệu quả thực tế.

## 11. Hồ sơ, bằng chứng và báo cáo

Một hồ sơ đánh giá định lượng có thể lưu các thông tin sau:

- Mã rủi ro, tên kịch bản, mục tiêu, tài sản, dịch vụ và phạm vi đánh giá.
- Người chịu trách nhiệm rủi ro, người đánh giá, người cung cấp dữ liệu và người phê duyệt.
- Định nghĩa sự kiện, khoảng thời gian, đơn vị tiền tệ và cơ sở tính toán.
- Nguồn dữ liệu, thời điểm thu thập, cách làm sạch và cách xử lý dữ liệu thiếu.
- Công thức hoặc mô hình, phiên bản công cụ và cấu hình mô phỏng nếu có.
- Giá trị đầu vào, khoảng thấp – cơ sở – cao, phân phối và giả định.
- Kết quả chính, phân vị, xác suất vượt ngưỡng và phân tích độ nhạy.
- Mức rủi ro vốn có, hiện tại, dự kiến sau xử lý và rủi ro còn lại đã xác nhận.
- Phương án xử lý, chi phí, lợi ích kỳ vọng, quyết định và lý do.
- Bằng chứng như nhật ký sự cố, hóa đơn, hồ sơ khôi phục, kết quả kiểm thử, hợp đồng và biên bản phê duyệt.
- Ngày đánh giá, ngày rà soát tiếp theo và sự kiện kích hoạt đánh giá lại.

Báo cáo cho lãnh đạo nên trả lời được: kịch bản nào đang được đánh giá; tổn thất có thể ở mức nào; con số dựa trên dữ liệu và giả định nào; mức bất định ra sao; phương án nào được đề xuất; và ai có thẩm quyền quyết định. Bảng số liệu cần có đơn vị, thời gian và chú giải, tránh đưa ra một con số tách rời khỏi bối cảnh.

## 12. Những sai lầm thường gặp

- **Nhầm xác suất với tần suất:** Xác suất là khả năng trong khoảng thời gian; tần suất là số lần trung bình trong một đơn vị thời gian.
- **Không xác định kỳ thời gian:** Con số 10% không có ý nghĩa nếu không biết áp dụng cho tháng, năm hay vòng đời dịch vụ.
- **Dùng một giá trị tổn thất duy nhất:** Bỏ qua biến động và các kịch bản có tổn thất lớn.
- **Đánh giá thấp tổn thất gián tiếp:** Chỉ tính chi phí kỹ thuật mà quên gián đoạn, hỗ trợ khách hàng, hợp đồng và pháp lý.
- **Ngoại suy dữ liệu không phù hợp:** Dùng dữ liệu cũ hoặc dữ liệu ngành mà không điều chỉnh theo bối cảnh tổ chức.
- **Tạo độ chính xác giả:** Báo cáo con số quá chi tiết dù đầu vào chỉ là phỏng đoán.
- **Bỏ qua tương quan:** Coi các hệ thống hoặc sự kiện phụ thuộc nhau là độc lập, làm thấp mức tổn thất dây chuyền.
- **Đếm trùng tổn thất:** Cùng một khoản chi phí được ghi ở nhiều kịch bản hoặc nhiều đơn vị.
- **Coi lợi ích kiểm soát là chắc chắn:** Dùng hiệu quả kỳ vọng trước triển khai như kết quả đã được kiểm chứng.
- **Dùng ALE thay cho toàn bộ quyết định:** Chỉ nhìn giá trị trung bình mà bỏ qua nghĩa vụ bắt buộc, mức tổn thất cực đoan và khẩu vị rủi ro.

## 13. Tự kiểm tra

Trước khi trình bày một đánh giá định lượng, hãy tự hỏi:

1. Mục tiêu, phạm vi, khoảng thời gian và đơn vị tiền tệ đã được xác định chưa?
2. Sự kiện rủi ro được mô tả rõ và có thể phân biệt với sự cố đã xảy ra chưa?
3. Xác suất hay tần suất được sử dụng? Định nghĩa và khoảng thời gian có rõ không?
4. Các khoản tổn thất trực tiếp, gián tiếp, sơ cấp và thứ cấp đã được xem xét chưa?
5. Dữ liệu có đại diện, đầy đủ và được kiểm tra khả năng đếm trùng chưa?
6. Các giả định, khoảng ước lượng và mức tự tin có được ghi lại không?
7. Mô hình có tính đến phụ thuộc, kịch bản nghiêm trọng và các giới hạn quan trọng không?
8. Rủi ro sau kiểm soát đã được xác minh bằng bằng chứng vận hành chưa?
9. Kết quả có được so sánh với khẩu vị rủi ro, nghĩa vụ và thẩm quyền phê duyệt không?
10. Người ra quyết định có thể truy vết từ kết quả về dữ liệu, mô hình và người chịu trách nhiệm không?

**Bài tập áp dụng:** Một hệ thống thanh toán trực tuyến có thể bị gián đoạn do lỗi cấu hình hoặc sự cố từ nhà cung cấp. Hãy xây dựng hai kịch bản: gián đoạn ngắn và gián đoạn kéo dài. Với mỗi kịch bản, xác định tần suất hoặc xác suất trong một năm, các khoản tổn thất, khoảng thấp – cơ sở – cao và nguồn dữ liệu cần thu thập. Tính tổn thất kỳ vọng theo giả định của bạn, sau đó đề xuất một biện pháp kiểm soát và ước tính mức giảm tổn thất. Nêu rõ giả định nào có ảnh hưởng lớn nhất đến kết quả và dữ liệu nào cần xác minh trước khi trình phê duyệt.

Đánh giá định lượng có giá trị khi nó làm rõ quy mô và tính bất định của rủi ro, giúp so sánh phương án và hỗ trợ quyết định có trách nhiệm. Mọi kết quả cần gắn với dữ liệu, giả định, phạm vi và người phê duyệt để có thể được kiểm tra, cập nhật và sử dụng trong các kỳ quản trị tiếp theo.
