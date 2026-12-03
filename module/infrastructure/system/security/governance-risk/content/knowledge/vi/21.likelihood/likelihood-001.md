# Likelihood trong risk

Trong quản trị rủi ro an toàn thông tin, một kịch bản có thể gây hậu quả rất lớn nhưng ít có cơ hội xảy ra; một kịch bản khác có thể xảy ra thường xuyên nhưng mỗi lần chỉ gây gián đoạn nhỏ. Để ưu tiên xử lý, tổ chức cần đánh giá cả mức độ hậu quả lẫn khả năng sự kiện xảy ra. **Likelihood (khả năng xảy ra)** mô tả mức độ có thể xảy ra của một sự kiện rủi ro trong bối cảnh và khoảng thời gian xác định.

Likelihood giúp trả lời câu hỏi: **Với điều kiện hiện tại và trong khoảng thời gian đang xem xét, sự kiện trong kịch bản có khả năng xảy ra đến mức nào?** Câu trả lời cần dựa trên mô tả kịch bản, mức phơi nhiễm, dữ liệu lịch sử, mối đe dọa, điểm yếu, hiệu lực kiểm soát và các giả định. Một nhãn như “cao” hoặc “thấp” chỉ có ý nghĩa khi tổ chức đã định nghĩa rõ tiêu chí và cách áp dụng.

Bài học này giải thích cách hiểu likelihood, phân biệt với tần suất và impact, xây dựng thang định tính, ước lượng dựa trên bằng chứng, xử lý bất định và đưa kết quả vào hồ sơ đánh giá rủi ro an toàn thông tin.

## 1. Likelihood là gì?

**Likelihood** là mức độ có thể xảy ra của một sự kiện hoặc kịch bản trong những điều kiện và khoảng thời gian được xác định. Trong thực hành quản trị rủi ro, likelihood có thể được thể hiện bằng mô tả định tính như “hiếm”, “có thể”, “gần như chắc chắn”; bằng xác suất; hoặc bằng tần suất dự kiến khi phương pháp và dữ liệu phù hợp.

Một đánh giá likelihood phải gắn với ba yếu tố:

1. **Sự kiện/kịch bản cụ thể:** Điều gì được xem là đã xảy ra? Ví dụ, tài khoản nhân viên bị chiếm quyền và được sử dụng để truy cập kho dữ liệu khách hàng.
2. **Khoảng thời gian:** Đánh giá trong 30 ngày, một quý, một năm hay vòng đời dự án? Không nêu thời gian sẽ khiến các điểm số khó so sánh.
3. **Bối cảnh và điều kiện:** Hệ thống nào, mức phơi nhiễm nào, kiểm soát nào, loại tác nhân nào và giả định nào đang được áp dụng?

Ví dụ, “khả năng bị tấn công phishing cao” là mô tả quá rộng. “Trong 12 tháng tới, khả năng một tài khoản nhân viên thuộc nhóm hỗ trợ bị chiếm quyền qua email giả mạo và được dùng để truy cập hệ thống hỗ trợ” là kịch bản cụ thể hơn. Kịch bản này xác định nhóm tài khoản, con đường tấn công, kết quả cần đánh giá và khoảng thời gian.

Likelihood không phải lời khẳng định rằng sự kiện chắc chắn xảy ra hoặc chắc chắn không xảy ra. Đây là ước lượng dựa trên thông tin sẵn có tại thời điểm đánh giá. Khi bối cảnh, dữ liệu hoặc kiểm soát thay đổi, likelihood có thể cần được xem xét lại.

## 2. Phân biệt likelihood, frequency, probability và impact

Các thuật ngữ này liên quan nhưng không hoàn toàn đồng nghĩa.

| Khái niệm | Ý nghĩa | Ví dụ/câu hỏi |
|---|---|---|
| Likelihood | Mức độ có thể xảy ra của kịch bản trong bối cảnh và thời gian xác định | Sự kiện có khả năng xảy ra đến mức nào trong 12 tháng tới? |
| Probability (xác suất) | Cách biểu diễn định lượng khả năng một sự kiện xảy ra, thường trong một khoảng từ 0 đến 1 hoặc 0% đến 100% | Ước lượng xác suất có ít nhất một lần sự kiện xảy ra trong năm là bao nhiêu? |
| Frequency (tần suất) | Số lần sự kiện xảy ra trong một đơn vị thời gian hoặc số cơ hội phơi nhiễm | Trong năm qua, có bao nhiêu sự cố cùng loại? |
| Impact (tác động) | Mức độ hậu quả ảnh hưởng đến mục tiêu nếu sự kiện xảy ra | Nếu tài khoản bị chiếm quyền, hậu quả nghiêm trọng đến đâu? |
| Risk level (mức rủi ro) | Mức ưu tiên được xác định từ likelihood, impact và quy tắc đánh giá đã phê duyệt | Kịch bản cần được ưu tiên xử lý ở mức nào? |

Frequency là dữ liệu có thể hỗ trợ ước lượng likelihood, nhưng số lần xảy ra trong quá khứ không tự động bằng xác suất trong tương lai. Cần biết phạm vi quan sát, thời gian, số lượng cơ hội phơi nhiễm, thay đổi về hệ thống và cách ghi nhận sự cố. Một tổ chức có nhiều sự cố phishing được báo cáo có thể đồng thời có chương trình phát hiện tốt hơn; số sự cố ghi nhận tăng chưa chắc đồng nghĩa nguy cơ thực tế tăng cùng tỷ lệ.

Probability và frequency cũng cần được dùng đúng đơn vị. “Có 4 sự cố trong năm” là tần suất quan sát; “xác suất có ít nhất một sự cố trong năm là 60%” là một ước lượng xác suất. Không thể chuyển trực tiếp từ con số thứ nhất sang con số thứ hai nếu chưa có mô hình và giả định phù hợp.

Impact trả lời câu hỏi khác với likelihood. Một sự kiện hiếm vẫn có thể có impact rất lớn. Một sự kiện thường xuyên có thể có impact nhỏ. Không nên nâng hoặc hạ likelihood chỉ vì hậu quả được đánh giá là nghiêm trọng; hai chiều cần được chấm riêng rồi kết hợp theo ma trận rủi ro.

## 3. Vì sao cần xác định khoảng thời gian đánh giá?

Khả năng xảy ra phụ thuộc vào thời gian quan sát. Một sự kiện có xác suất 10% trong một năm có thể có xác suất tích lũy lớn hơn nếu xem xét trong nhiều năm, với điều kiện các giả định về cơ hội xảy ra và tính ổn định của bối cảnh được duy trì.

Ví dụ, một kịch bản được đánh giá là có xác suất 5% trong 12 tháng tới không có nghĩa xác suất đó cũng là 5% trong 5 năm. Tương tự, xác suất trong 30 ngày không thể so sánh trực tiếp với xác suất trong một năm nếu không chuẩn hóa khoảng thời gian.

Khi chọn thời gian đánh giá, cần cân nhắc:

- Chu kỳ quản trị rủi ro của tổ chức, chẳng hạn kế hoạch năm hoặc chu kỳ ngân sách.
- Thời gian tồn tại của dự án, hợp đồng, dịch vụ hoặc tài sản.
- Tốc độ thay đổi của mối đe dọa và công nghệ.
- Tần suất hoạt động hoặc số lần hệ thống được sử dụng.
- Thời gian cần thiết để triển khai biện pháp xử lý.
- Khoảng thời gian mà người ra quyết định cần dùng để so sánh các rủi ro.

Nên sử dụng cùng một khung thời gian cho các kịch bản được so sánh trong cùng một đợt đánh giá, trừ khi có lý do rõ ràng để dùng khoảng thời gian khác. Nếu một kịch bản được đánh giá theo năm và một kịch bản khác theo vòng đời hợp đồng, hồ sơ phải ghi rõ để người đọc không so sánh trực tiếp các mức likelihood.

## 4. Những yếu tố ảnh hưởng đến likelihood

Likelihood không chỉ phụ thuộc vào việc có mối đe dọa hay không. Cần xem xét khả năng tác nhân hoặc điều kiện tạo ra sự kiện, mức phơi nhiễm của tài sản và các kiểm soát đang vận hành.

| Yếu tố | Câu hỏi cần xem xét | Ví dụ trong an toàn thông tin |
|---|---|---|
| Mối đe dọa (threat) | Có tác nhân hoặc điều kiện nào có khả năng tạo ra sự kiện không? | Chiến dịch phishing nhắm vào nhân viên; ransomware đang hoạt động trong ngành |
| Năng lực và động cơ tác nhân | Tác nhân có nguồn lực, kỹ năng, động cơ và cơ hội thực hiện không? | Nhóm tấn công có công cụ khai thác lỗ hổng công khai |
| Mức phơi nhiễm | Tài sản có thể bị tiếp cận hoặc tác động qua những con đường nào? | Cổng quản trị mở Internet; API đối tác; tài khoản truy cập từ xa |
| Điểm yếu (vulnerability) | Điều kiện nào làm sự kiện dễ xảy ra hoặc dễ bị khai thác hơn? | Phần mềm chưa vá, mật khẩu yếu, phân quyền quá rộng |
| Tần suất cơ hội | Có bao nhiêu giao dịch, phiên đăng nhập, thay đổi hoặc lần tương tác tạo cơ hội cho sự kiện? | Hàng nghìn lần đăng nhập mỗi ngày; nhiều đợt triển khai phần mềm |
| Kiểm soát phòng ngừa | Kiểm soát có ngăn chặn hoặc làm giảm cơ hội xảy ra không? | MFA, lọc email, vá lỗi, phân đoạn mạng, phê duyệt thay đổi |
| Kiểm soát phát hiện | Tổ chức có phát hiện kịp thời dấu hiệu hoặc sự kiện không? | EDR, SIEM, cảnh báo đăng nhập bất thường, rà soát nhật ký |
| Thay đổi môi trường | Hệ thống, quy trình, nhà cung cấp hoặc mối đe dọa có thay đổi không? | Chuyển lên đám mây, thêm API, thay nhà cung cấp định danh |
| Lịch sử và xu hướng | Sự kiện đã từng xảy ra ở tổ chức hoặc môi trường tương tự chưa? | Sự cố lặp lại, near miss, cảnh báo ngành |
| Phụ thuộc và nguyên nhân chung | Nhiều hệ thống có cùng chịu một điều kiện hoặc thành phần lỗi không? | Nhiều dịch vụ cùng dùng một IdP hoặc một nhà cung cấp mạng |

Không phải yếu tố nào cũng tác động theo cùng một cách. Mối đe dọa đang hoạt động và điểm yếu có thể làm tăng khả năng xảy ra. Kiểm soát phòng ngừa có thể làm giảm khả năng. Kiểm soát phát hiện chủ yếu ảnh hưởng đến khả năng phát hiện và thời gian tồn tại của sự kiện; trong một số kịch bản, phát hiện sớm cũng có thể làm giảm khả năng sự kiện leo thang thành kết quả nghiêm trọng hơn. Cần mô tả rõ sự kiện đang chấm để tránh gộp xác suất khởi phát với khả năng phát hiện hoặc mức độ hậu quả.

## 5. Thang likelihood định tính 5 mức

Thang định tính giúp các nhóm sử dụng ngôn ngữ thống nhất khi dữ liệu không đủ để ước lượng xác suất chính xác. Bảng sau là ví dụ cho một kịch bản cụ thể trong khoảng thời gian 12 tháng. Các ngưỡng phần trăm chỉ mang tính minh họa; tổ chức cần hiệu chỉnh theo bối cảnh và phương pháp của mình.

| Điểm | Nhãn mức | Mô tả định tính | Ví dụ cách diễn giải theo xác suất 12 tháng |
|---:|---|---|---|
| 1 | Rất hiếm | Chỉ có thể xảy ra trong điều kiện bất thường; chưa có dấu hiệu đáng kể và có nhiều rào cản hiệu quả | Dưới 5% |
| 2 | Hiếm | Có thể xảy ra nhưng không thường gặp; cần một số điều kiện hoặc sai sót kết hợp | Từ 5% đến dưới 20% |
| 3 | Có thể | Có cơ hội thực tế để xảy ra; đã có tiền lệ hoặc điều kiện tương tự trong môi trường liên quan | Từ 20% đến dưới 50% |
| 4 | Có khả năng cao | Có nhiều điều kiện thuận lợi; sự kiện có thể xảy ra trong hoạt động thông thường nếu không có thay đổi | Từ 50% đến dưới 80% |
| 5 | Gần như chắc chắn | Sự kiện được kỳ vọng sẽ xảy ra hoặc có dấu hiệu cho thấy sẽ xảy ra trong khoảng thời gian đánh giá | Từ 80% đến 100% |

Các mức cần được định nghĩa theo loại kịch bản. Với một sự kiện hiếm nhưng có dữ liệu tốt, xác suất có thể ước lượng tương đối rõ. Với một mối đe dọa mới hoặc phụ thuộc chưa từng xảy ra, nhóm đánh giá có thể phải dựa nhiều hơn vào ý kiến chuyên gia và đánh dấu độ tin cậy thấp.

Nếu tổ chức không dùng phần trăm, vẫn cần mô tả các mức bằng dấu hiệu có thể quan sát, chẳng hạn tiền lệ, số cơ hội, trạng thái kiểm soát, mức độ phơi nhiễm và xu hướng. Không nên đưa ra khoảng xác suất chỉ để tạo cảm giác định lượng khi dữ liệu không hỗ trợ.

### 5.1. Ví dụ mô tả không dùng phần trăm

| Điểm | Mô tả bằng dấu hiệu quan sát |
|---:|---|
| 1 | Không có tiền lệ phù hợp trong phạm vi quan sát; đường dẫn xảy ra khó hình thành; các kiểm soát trọng yếu đã được kiểm thử hiệu quả |
| 2 | Có thể hình dung đường dẫn xảy ra nhưng cần nhiều điều kiện cùng xuất hiện; tiền lệ ít và kiểm soát thường xuyên hoạt động đúng |
| 3 | Có đường dẫn khả thi; đã có tiền lệ trong tổ chức hoặc môi trường tương tự; một số kiểm soát có ngoại lệ hoặc chưa được kiểm thử đầy đủ |
| 4 | Có dấu hiệu hoặc tiền lệ thường xuyên; tài sản phơi nhiễm đáng kể; kiểm soát có khoảng trống hoặc không ổn định |
| 5 | Sự kiện đang diễn ra, đã có dấu hiệu trực tiếp hoặc điều kiện gần như chắc chắn dẫn đến sự kiện trong kỳ đánh giá |

Mô tả định tính phải phù hợp với dữ liệu của tổ chức. “Chưa từng xảy ra” không tự động tương đương mức 1 nếu hệ thống mới triển khai, thiếu giám sát hoặc chưa có đủ thời gian quan sát. Thiếu bằng chứng không đồng nghĩa với bằng chứng rằng rủi ro thấp.

## 6. Cách ước lượng likelihood

Có ba cách tiếp cận phổ biến. Tổ chức có thể kết hợp chúng tùy theo dữ liệu và độ phức tạp của kịch bản.

### 6.1. Dựa trên dữ liệu lịch sử

Sử dụng hồ sơ sự cố, near miss, cảnh báo, kết quả kiểm thử, dữ liệu vận hành và số cơ hội phơi nhiễm. Cách này phù hợp khi có dữ liệu đủ dài, nhất quán và đại diện cho bối cảnh hiện tại.

Khi sử dụng dữ liệu lịch sử, cần kiểm tra:

- Phạm vi hệ thống, quy trình và loại sự kiện có giống kịch bản đang đánh giá không?
- Thời gian quan sát có đủ dài để bao phủ biến động theo mùa hoặc chu kỳ hoạt động không?
- Cách ghi nhận sự cố có nhất quán qua các kỳ không?
- Có sự cố không được phát hiện hoặc không được báo cáo không?
- Hệ thống, mức phơi nhiễm, mối đe dọa và kiểm soát có thay đổi đáng kể không?
- Dữ liệu có bị ảnh hưởng bởi một sự cố bất thường hoặc chiến dịch tấn công tập trung không?

Ví dụ, nếu trong 12 tháng có 8 lần một dịch vụ nội bộ bị gián đoạn do lỗi cấu hình, dữ liệu này cho thấy sự kiện có tiền lệ lặp lại. Tuy nhiên, nếu tổ chức vừa triển khai quy trình kiểm tra thay đổi mới, cần đánh giá hiệu lực kiểm soát mới trước khi dùng số liệu cũ để dự báo kỳ tiếp theo.

### 6.2. Dựa trên mô hình hoặc phân tích định lượng

Khi có dữ liệu phù hợp, có thể sử dụng thống kê, mô phỏng, phân tích độ tin cậy hoặc mô hình xác suất để ước lượng. Mô hình cần công khai dữ liệu đầu vào, giả định, phạm vi áp dụng và giới hạn.

Với các cơ hội lặp lại có xác suất xảy ra độc lập và bằng nhau là (p), xác suất có ít nhất một lần xảy ra sau (n) cơ hội có thể được tính bằng:

\[
P(\text{ít nhất một lần}) = 1 - (1-p)^n
\]

Công thức này chỉ phù hợp khi giả định các cơ hội độc lập và xác suất mỗi cơ hội không đổi. Trong thực tế an toàn thông tin, các lần thử có thể phụ thuộc nhau: một lần tấn công thành công có thể làm thay đổi trạng thái hệ thống; một chiến dịch có thể tạo nhiều lần thử liên quan; kiểm soát có thể được điều chỉnh sau sự cố. Vì vậy, không áp dụng công thức nếu giả định không phù hợp.

Không nên tạo ra xác suất chính xác đến nhiều chữ số thập phân khi dữ liệu chỉ hỗ trợ một khoảng ước lượng. Kết quả mô hình cần được kiểm tra với chuyên gia và dữ liệu thực tế.

### 6.3. Dựa trên ý kiến chuyên gia

Khi thiếu dữ liệu hoặc kịch bản mới xuất hiện, có thể thu thập nhận định từ chuyên gia an toàn thông tin, vận hành, kiến trúc, quản lý nhà cung cấp, chủ sở hữu quy trình và các nhóm có hiểu biết liên quan.

Để giảm thiên lệch:

- Cung cấp cùng một mô tả kịch bản, phạm vi và khoảng thời gian cho người tham gia.
- Yêu cầu từng người nêu căn cứ, giả định và mức độ tin cậy.
- Thu thập đánh giá độc lập trước khi thảo luận tập thể để hạn chế ảnh hưởng từ ý kiến có thẩm quyền cao.
- Làm rõ khác biệt về bối cảnh hoặc thông tin mà từng người sử dụng.
- Ghi nhận ý kiến thiểu số nếu có lý do đáng kể.
- Chọn người điều phối không có lợi ích trực tiếp trong việc làm tăng hoặc giảm điểm.

Ý kiến chuyên gia không phải dữ liệu tuyệt đối. Cần lưu người cung cấp, vai trò, ngày đánh giá, thông tin họ sử dụng và mức độ bất định.

## 7. Quy trình đánh giá likelihood gồm 9 bước

### Bước 1: Mô tả kịch bản rủi ro

Nêu nguồn rủi ro, sự kiện, tài sản, điểm yếu hoặc điều kiện liên quan và mục tiêu có thể bị ảnh hưởng. Kịch bản phải đủ cụ thể để các chuyên gia hiểu cùng một sự kiện.

### Bước 2: Xác định khoảng thời gian và phạm vi

Chọn kỳ đánh giá, chẳng hạn 12 tháng tới, đồng thời xác định hệ thống, đơn vị, nhóm người dùng, địa điểm, nhà cung cấp và điều kiện hoạt động thuộc phạm vi.

### Bước 3: Xác định đường dẫn xảy ra

Mô tả cách nguồn rủi ro có thể dẫn đến sự kiện. Xác định mối đe dọa, năng lực tác nhân, điểm yếu, mức phơi nhiễm, cơ hội và các điều kiện cần thiết. Với kịch bản phức tạp, có thể tách thành các nhánh hoặc chuỗi sự kiện.

### Bước 4: Thu thập dữ liệu và bằng chứng

Xem xét lịch sử sự cố, near miss, kết quả kiểm thử, cảnh báo, số cơ hội phơi nhiễm, dữ liệu cấu hình, trạng thái kiểm soát và thông tin mối đe dọa. Kiểm tra chất lượng và tính đại diện của dữ liệu.

### Bước 5: Đánh giá kiểm soát hiện có

Xác định kiểm soát phòng ngừa, phát hiện và ứng phó có liên quan. Đánh giá thiết kế, mức độ triển khai, phạm vi bao phủ và hiệu lực vận hành. Không giả định kiểm soát có hiệu lực chỉ vì nó được ghi trong chính sách hoặc thiết kế.

### Bước 6: Ước lượng likelihood

Sử dụng dữ liệu, mô hình hoặc ý kiến chuyên gia. Đối chiếu kết quả với thang likelihood đã phê duyệt. Nếu dùng nhiều nguồn, giải thích cách kết hợp và ưu tiên nguồn nào khi kết quả khác nhau.

### Bước 7: Ghi mức độ tin cậy và bất định

Đánh dấu chất lượng dữ liệu, giả định, yếu tố chưa biết và mức tin cậy của ước lượng. Nếu khoảng đánh giá có thể trải qua nhiều mức, ghi khoảng điểm hoặc mức tạm thời theo quy định, đồng thời xác định thông tin cần bổ sung.

### Bước 8: Rà soát và thống nhất

Chủ sở hữu rủi ro, bộ phận an toàn thông tin và các chuyên gia liên quan xem xét cách diễn giải. Kiểm tra xem likelihood có nhất quán với khung thời gian, kịch bản, dữ liệu và hiệu lực kiểm soát không. Ghi lại bất đồng quan trọng và cách giải quyết.

### Bước 9: Lưu kết quả và xác định thời điểm xem xét lại

Ghi điểm likelihood, căn cứ, người đánh giá, ngày đánh giá và phiên bản thang điểm. Xác định sự kiện hoặc thay đổi nào sẽ kích hoạt đánh giá lại, chẳng hạn sự cố mới, lỗ hổng nghiêm trọng, thay đổi kiến trúc hoặc thay đổi nhà cung cấp.

## 8. Đánh giá likelihood vốn có và likelihood còn lại

Tổ chức có thể đánh giá likelihood trước và sau khi xem xét các kiểm soát. Cần nêu rõ phương pháp đang dùng và kiểm soát nào được tính đến.

- **Likelihood vốn có (inherent likelihood):** khả năng xảy ra của kịch bản khi chưa xét đến các kiểm soát đang được đánh giá, theo định nghĩa phương pháp của tổ chức.
- **Likelihood còn lại (residual likelihood):** khả năng xảy ra sau khi xem xét các kiểm soát hiện có và bằng chứng về hiệu lực của chúng.

Ví dụ, kịch bản tài khoản nhân viên bị chiếm quyền qua phishing có thể có likelihood vốn có tương đối cao do nhân viên thường xuyên nhận email bên ngoài. MFA, lọc email, huấn luyện, phát hiện đăng nhập bất thường và quy trình khóa tài khoản có thể làm giảm khả năng chiếm quyền thành công hoặc làm giảm khả năng sự kiện leo thang, tùy sự kiện đang được định nghĩa.

Phải xác định chính xác sự kiện đang chấm. Nếu sự kiện là “người dùng nhận email phishing”, lọc email có thể làm giảm khả năng email đến hộp thư. Nếu sự kiện là “tài khoản bị chiếm quyền và được dùng để truy cập dữ liệu”, MFA và kiểm soát truy cập có thể tác động mạnh hơn. Nếu sự kiện là “dữ liệu bị tải xuống và phát tán”, giám sát và phản ứng nhanh có thể giới hạn khả năng sự kiện tiến triển đến giai đoạn đó.

Không nên giảm likelihood chỉ vì có kiểm soát trên giấy. Cần bằng chứng về phạm vi triển khai, tỷ lệ bao phủ, kết quả kiểm thử, ngoại lệ và khả năng vận hành liên tục. Kiểm soát phát hiện có thể không ngăn sự kiện khởi phát nhưng có thể giúp ngăn sự kiện mở rộng; vì vậy, ranh giới kịch bản phải rõ ràng.

## 9. Ví dụ thực hành: khả năng tài khoản bị chiếm quyền qua phishing

Một doanh nghiệp có 600 nhân viên sử dụng email và hệ thống quản lý tài liệu trên nền tảng đám mây. Tất cả nhân viên đều nhận email bên ngoài; nhóm hỗ trợ có quyền truy cập một số hồ sơ khách hàng. Tổ chức muốn đánh giá likelihood của kịch bản trong 12 tháng tới:

> Một nhân viên thuộc nhóm hỗ trợ bị lừa cung cấp thông tin đăng nhập qua email giả mạo; kẻ tấn công sử dụng tài khoản đó để truy cập trái phép kho hồ sơ khách hàng.

### 9.1. Thông tin đầu vào

- Trong 12 tháng trước, hệ thống email ghi nhận nhiều chiến dịch phishing; có 18 báo cáo từ người dùng về email đáng ngờ.
- Hai nhân viên từng nhập thông tin vào trang giả mạo trong các đợt mô phỏng hoặc điều tra; không có trường hợp nào xác nhận đã dẫn đến truy cập trái phép dữ liệu.
- MFA đã bật cho phần lớn tài khoản, nhưng còn một số tài khoản dịch vụ và tài khoản ngoại lệ cần xác minh phạm vi.
- Bộ lọc email chặn phần lớn thư đã nhận diện; một số thư mới vẫn có thể vượt qua.
- Cảnh báo đăng nhập bất thường được bật nhưng nhóm trực giám sát không bao phủ toàn bộ thời gian.

Các số liệu trên chỉ là dữ kiện giả định của ví dụ. Trước khi sử dụng trong thực tế, cần kiểm tra cách đếm báo cáo, phạm vi mô phỏng, tài khoản được bao phủ và mức độ tương đồng giữa chiến dịch trước với kịch bản đang đánh giá.

### 9.2. Đánh giá đường dẫn và kiểm soát

| Yếu tố | Nhận định |
|---|---|
| Mối đe dọa | Chiến dịch phishing nhắm vào nhân viên vẫn xuất hiện |
| Mức phơi nhiễm | Nhân viên thường xuyên nhận email bên ngoài; nhóm hỗ trợ có quyền truy cập dữ liệu khách hàng |
| Điểm yếu | Người dùng có thể nhầm trang giả mạo; một số tài khoản/ngoại lệ MFA cần xác minh |
| Kiểm soát phòng ngừa | Bộ lọc email, MFA, huấn luyện nhận biết phishing |
| Kiểm soát phát hiện | Báo cáo email, cảnh báo đăng nhập bất thường và giám sát |
| Khoảng trống | Chưa bao phủ toàn bộ thời gian giám sát; dữ liệu về tài khoản ngoại lệ chưa hoàn chỉnh |

### 9.3. Chấm likelihood

Với thang 5 mức minh họa, nhóm đánh giá có thể xếp kịch bản ở mức **3 – Có thể** trong 12 tháng tới. Lý do: chiến dịch phishing có tiền lệ, nhân viên có mức phơi nhiễm thực tế và đã có dấu hiệu người dùng tương tác với nội dung giả mạo; đồng thời MFA và lọc email đang làm giảm cơ hội chiếm quyền thành công. Điểm này cần được xác nhận sau khi kiểm tra đầy đủ tỷ lệ MFA, phạm vi quyền và hiệu lực giám sát.

Độ tin cậy có thể được ghi là trung bình vì có dữ liệu chiến dịch và mô phỏng nhưng thiếu số liệu đầy đủ về số lần email đến người dùng, tỷ lệ tương tác thực tế và phạm vi tài khoản ngoại lệ. Nếu xác minh được tất cả tài khoản hỗ trợ đã bật MFA chống phishing và kiểm soát được kiểm thử hiệu quả, likelihood còn lại có thể thấp hơn. Nếu phát hiện nhiều tài khoản đặc quyền không có MFA hoặc có dấu hiệu truy cập bất thường, likelihood cần được xem xét tăng.

### 9.4. Tách likelihood khỏi impact

Kịch bản trên có thể có impact lớn nếu tài khoản bị chiếm quyền cho phép truy cập nhiều hồ sơ khách hàng. Tuy nhiên, impact lớn không phải lý do để tự động nâng likelihood từ mức 3 lên mức 4. Hai điểm được xác định riêng, sau đó kết hợp theo ma trận rủi ro của tổ chức.

## 10. Xử lý bất định và chất lượng bằng chứng

Trong môi trường an toàn thông tin, dữ liệu thường không đầy đủ. Sự cố có thể không được báo cáo; log có thể hết hạn; nhà cung cấp không chia sẻ toàn bộ thông tin; mối đe dọa mới chưa có lịch sử. Vì vậy, đánh giá likelihood cần ghi nhận mức độ bất định thay vì che giấu bằng một con số duy nhất.

Có thể phân loại độ tin cậy như sau:

| Mức tin cậy | Mô tả | Cách sử dụng |
|---|---|---|
| Cao | Dữ liệu đủ phạm vi, nhất quán, gần thời điểm đánh giá và có thể kiểm chứng | Có thể dùng làm căn cứ chính, vẫn ghi giả định và giới hạn |
| Trung bình | Có dữ liệu hữu ích nhưng còn thiếu phạm vi, thời gian hoặc khả năng đại diện | Nêu rõ khoảng trống; cân nhắc kiểm chứng bổ sung |
| Thấp | Dữ liệu ít, cũ, không nhất quán hoặc chủ yếu dựa trên nhận định | Ghi rõ tính sơ bộ; tránh diễn giải điểm số như kết quả chắc chắn |

Độ tin cậy không phải một phần của likelihood và không nên cộng hoặc nhân trực tiếp với điểm likelihood nếu phương pháp chưa quy định. Hai kịch bản có cùng likelihood nhưng độ tin cậy khác nhau có thể cần cách theo dõi khác nhau. Kịch bản có độ tin cậy thấp có thể cần thu thập thêm dữ liệu hoặc đánh giá thận trọng theo chính sách, trong khi vẫn giữ riêng điểm likelihood.

Khi thông tin không chắc chắn, có thể:

- Ghi một khoảng mức khả năng, ví dụ từ 2 đến 3, nếu phương pháp cho phép.
- Chọn mức tạm thời theo nguyên tắc thận trọng đã được phê duyệt.
- Nêu giả định chi phối điểm và điều kiện có thể làm điểm thay đổi.
- Giao người phụ trách thu thập bằng chứng còn thiếu và đặt thời hạn cập nhật.
- Đánh giá lại ngay khi có sự cố, cảnh báo mới hoặc thay đổi lớn về mức phơi nhiễm.

Không nên tự động coi thiếu dữ liệu là mức thấp nhất. Cũng không nên mặc định mọi điều chưa biết đều là mức cao nhất. Cần đánh giá bản chất của khoảng trống, hậu quả nếu giả định sai và nguyên tắc thận trọng đã được tổ chức thống nhất.

## 11. Bằng chứng và trường dữ liệu trong Risk Register

Để kết quả có thể giải thích và kiểm toán, hồ sơ likelihood cần lưu các thông tin tối thiểu sau:

| Trường | Nội dung cần ghi |
|---|---|
| Mã và tên kịch bản | Mã định danh và mô tả sự kiện cụ thể |
| Phạm vi | Hệ thống, tài sản, đơn vị, nhóm người dùng hoặc nhà cung cấp liên quan |
| Khoảng thời gian | Kỳ dự báo hoặc thời hạn dùng để đánh giá |
| Điểm likelihood | Mức số và nhãn theo thang đã phê duyệt |
| Căn cứ | Dữ liệu lịch sử, số cơ hội, dấu hiệu đe dọa, điểm yếu và kiểm soát |
| Kiểm soát được xét | Kiểm soát phòng ngừa/phát hiện có liên quan và bằng chứng hiệu lực |
| Giả định và bất định | Điều chưa biết, giả định và yếu tố có thể làm thay đổi điểm |
| Độ tin cậy | Cao, trung bình hoặc thấp theo tiêu chí của tổ chức |
| Người đánh giá | Chủ sở hữu rủi ro, chuyên gia tham gia, người rà soát |
| Ngày và phiên bản | Ngày đánh giá, phiên bản thang điểm và lịch sử cập nhật |
| Điều kiện xem xét lại | Sự kiện hoặc thay đổi kích hoạt đánh giá lại |

Nguồn bằng chứng có thể gồm báo cáo sự cố, hệ thống ticket, log, kết quả quét lỗ hổng, threat intelligence, báo cáo kiểm thử xâm nhập, kết quả diễn tập, cấu hình kiểm soát, danh sách tài khoản, dữ liệu nhà cung cấp và biên bản chuyên gia.

Khi sử dụng dữ liệu bên ngoài, cần kiểm tra nguồn, phạm vi ngành, địa lý, thời gian và mức tương đồng với tổ chức. Thống kê ngành có thể giúp hiểu bối cảnh nhưng không tự động đại diện cho xác suất của một hệ thống cụ thể.

## 12. Vai trò và trách nhiệm

| Vai trò | Trách nhiệm trong đánh giá likelihood |
|---|---|
| Chủ sở hữu rủi ro | Xác định kịch bản, phạm vi, thời gian và chịu trách nhiệm về đánh giá trong phạm vi |
| Bộ phận an toàn thông tin | Cung cấp thông tin mối đe dọa, điểm yếu, mức phơi nhiễm, kiểm soát và xu hướng sự cố |
| Chủ sở hữu hệ thống/dữ liệu | Xác nhận kiến trúc, tài sản, quyền truy cập, thay đổi và dữ liệu vận hành |
| Vận hành/SOC | Cung cấp log, cảnh báo, sự cố, thời gian phát hiện và phản ứng |
| Quản trị rủi ro | Duy trì thang điểm, phương pháp, hướng dẫn và tính nhất quán giữa các đơn vị |
| Quản lý nhà cung cấp | Cung cấp thông tin về phụ thuộc, sự cố, SLA, kiểm soát và năng lực nhà cung cấp |
| Chuyên gia liên quan | Thẩm định giả định, mô hình và các kịch bản chuyên môn |
| Cấp phê duyệt theo phân quyền | Xem xét các đánh giá trọng yếu, bất đồng và quyết định cần chuyển cấp |

Người đánh giá không nên tự xác nhận hiệu lực của kiểm soát do chính mình vận hành mà không có bằng chứng hoặc rà soát phù hợp. Với kịch bản trọng yếu, nên có ý kiến độc lập từ bộ phận quản trị rủi ro hoặc chuyên gia liên quan.

## 13. Những sai lầm thường gặp

- **Không nêu khoảng thời gian:** Điểm số không thể so sánh khi kỳ đánh giá khác nhau hoặc không được xác định.
- **Dùng lịch sử như dự báo chắc chắn:** Môi trường, mức phơi nhiễm, tác nhân và kiểm soát có thể đã thay đổi.
- **Đồng nhất số sự cố với xác suất:** Tần suất ghi nhận không phải xác suất nếu thiếu mẫu số, phạm vi và giả định.
- **Chấm điểm quá rộng:** “Tấn công mạng” không phải kịch bản đủ cụ thể để ước lượng likelihood.
- **Nhầm likelihood với impact:** Hậu quả nghiêm trọng không tự làm sự kiện dễ xảy ra hơn.
- **Bỏ qua kiểm soát thực tế:** Chỉ ghi nhận chính sách hoặc công cụ mà không xác minh phạm vi và hiệu lực vận hành.
- **Coi thiếu dữ liệu là rủi ro thấp:** Không quan sát thấy sự cố có thể do thiếu giám sát hoặc báo cáo.
- **Dùng số liệu ngành không phù hợp:** Thống kê của lĩnh vực khác hoặc hệ thống khác có thể không đại diện cho bối cảnh đang đánh giá.
- **Không ghi bất định:** Một điểm duy nhất có thể che giấu khoảng trống dữ liệu và giả định quan trọng.
- **Không đánh giá lại sau thay đổi:** Lỗ hổng mới, thay đổi kiến trúc, chiến dịch tấn công hoặc sự cố có thể làm likelihood thay đổi nhanh.
- **Đếm trùng hoặc bỏ sót cơ hội:** Số lần thử, số sự cố và số tài sản bị ảnh hưởng cần có định nghĩa rõ để tránh sai lệch.
- **Giảm điểm chỉ vì có kiểm soát trên giấy:** Cần bằng chứng cho thấy kiểm soát tác động đến sự kiện đang đánh giá.

## 14. Bài tập tự kiểm tra

Một công ty có cổng quản trị hệ thống mở Internet để nhân viên kỹ thuật truy cập từ xa. Cổng sử dụng mật khẩu và MFA, nhưng báo cáo kiểm tra cho thấy MFA chưa được bật cho tất cả tài khoản dịch vụ. Trong ba tháng gần đây, hệ thống ghi nhận nhiều lần đăng nhập thất bại từ các địa chỉ IP bất thường nhưng chưa có xác nhận truy cập trái phép. Công ty vừa công bố một lỗ hổng nghiêm trọng ảnh hưởng đến phiên bản cổng đang sử dụng.

Hãy đánh giá likelihood của kịch bản sau trong 12 tháng tới:

> Tác nhân bên ngoài khai thác điểm yếu của cổng quản trị hoặc thông tin đăng nhập để chiếm quyền một tài khoản kỹ thuật và truy cập trái phép vào môi trường quản trị.

Trả lời các câu hỏi:

1. Những yếu tố nào làm tăng likelihood?
2. Những kiểm soát nào có thể làm giảm likelihood và cần bằng chứng gì để xác nhận?
3. Có thể sử dụng dữ liệu đăng nhập thất bại như thế nào mà không kết luận quá mức?
4. Chọn mức likelihood theo thang 5 mức minh họa và nêu độ tin cậy.
5. Những thay đổi nào sẽ kích hoạt đánh giá lại?

**Gợi ý trả lời:**

- Yếu tố làm tăng likelihood gồm cổng quản trị mở Internet, phiên bản bị ảnh hưởng bởi lỗ hổng nghiêm trọng, một số tài khoản dịch vụ chưa bật MFA và có dấu hiệu dò đăng nhập từ nguồn bất thường.
- Kiểm soát cần xem gồm vá lỗi, giới hạn truy cập qua VPN hoặc mạng quản trị, MFA cho toàn bộ tài khoản phù hợp, quản lý tài khoản dịch vụ, giới hạn tốc độ, phát hiện bất thường và quy trình khóa tài khoản. Cần kiểm tra cấu hình, phạm vi bao phủ, kết quả quét và kiểm thử, nhật ký và ngoại lệ.
- Đăng nhập thất bại cho thấy có hoạt động thử truy cập nhưng chưa chứng minh đã có xâm nhập. Cần phân tích nguồn, mẫu thời gian, tài khoản bị nhắm đến, phương thức thử, kết quả xác thực và dấu hiệu sau đăng nhập.
- Một đánh giá sơ bộ có thể ở mức 4 – Có khả năng cao nếu lỗ hổng có thể khai thác từ Internet, hệ thống chưa được vá và có nhiều tài khoản chưa được bảo vệ đầy đủ. Độ tin cậy có thể trung bình hoặc thấp tùy chất lượng log và khả năng xác minh khả năng khai thác. Nếu cổng đã được vá, giới hạn mạng hiệu quả và MFA bao phủ đầy đủ, điểm cần được xem xét giảm.
- Đánh giá lại khi có bản vá, khai thác thực tế, thay đổi cấu hình, cảnh báo mới, dấu hiệu truy cập thành công, thay đổi phạm vi Internet hoặc kết quả kiểm thử mới.

Điểm đề xuất trong gợi ý chỉ là minh họa. Người đánh giá phải xác minh khả năng khai thác, phạm vi phơi nhiễm, trạng thái vá lỗi và kiểm soát trước khi chốt mức. Impact của việc chiếm quyền được chấm riêng theo hậu quả đối với môi trường quản trị và tài sản liên quan.

## 15. Kết nối likelihood với chu trình đánh giá rủi ro

Likelihood là một thành phần trong đánh giá rủi ro. Sau khi mô tả kịch bản và đánh giá impact, tổ chức kết hợp hai chiều theo ma trận đã phê duyệt để xác định mức ưu tiên. Kết quả được so sánh với khẩu vị và giới hạn, sau đó lựa chọn xử lý, chấp nhận hoặc chuyển cấp theo thẩm quyền.

```text
Xác định tài sản, mục tiêu và kịch bản
                  ↓
       Chọn khoảng thời gian đánh giá
                  ↓
   Ước lượng likelihood từ bằng chứng
                  ↓
      Đánh giá impact độc lập
                  ↓
 Kết hợp likelihood × impact theo ma trận
                  ↓
 So sánh với appetite và giới hạn rủi ro
                  ↓
 Xử lý → Theo dõi → Đánh giá lại khi thay đổi
```

Một đánh giá likelihood tốt phải cho biết sự kiện nào được xem xét, trong thời gian nào, dựa trên dữ liệu và giả định nào, kiểm soát nào đã được tính đến và mức độ tin cậy ra sao. Khi các yếu tố này được ghi nhận rõ ràng, tổ chức có thể so sánh rủi ro nhất quán hơn, ưu tiên biện pháp phù hợp và giải trình quyết định quản trị an toàn thông tin.
