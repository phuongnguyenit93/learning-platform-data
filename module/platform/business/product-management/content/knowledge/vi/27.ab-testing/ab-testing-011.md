# Quyết định triển khai, chạy lại hoặc loại bỏ biến thể

> **Trọng tâm bài học:** Chuyển kết quả A/B thành quyết định triển khai, chạy lại hoặc loại bỏ có căn cứ và có người chịu trách nhiệm. **Nguyên tắc cốt lõi:** Kiểm tra tính hợp lệ trước, rồi đối chiếu tác động cùng độ bất định với ngưỡng giá trị, hàng rào bảo vệ và chi phí cơ hội; không chọn hành động chỉ vì một giá trị p đẹp.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt kết luận thống kê với quyết định sản phẩm và phân biệt ngưỡng đáng làm với MDE.
- Kiểm tra tính hợp lệ, độ chín và phạm vi áp dụng của kết quả trước khi dùng để quyết định.
- Đối chiếu khoảng bất định với ngưỡng lợi ích và biên hàng rào để đề xuất hành động phù hợp.
- Thiết kế đề xuất chạy lại có câu hỏi, nguồn lực, phương pháp và điểm dừng xác định trước.
- Hoàn thiện biên bản quyết định kèm chủ sở hữu, cổng triển khai và điều kiện đảo ngược.

Một thử nghiệm A/B không kết thúc khi bảng kết quả xuất hiện màu xanh. Nó kết thúc khi đội sản phẩm đưa ra được một quyết định có thể giải thích: thay đổi nào sẽ đến với người dùng, còn điều gì chưa biết, rủi ro nào được chấp nhận và khi nào cần đảo ngược quyết định.

Trong quản lý sản phẩm, thử nghiệm là công cụ kiểm chứng giả thuyết nhằm giải quyết vấn đề của người dùng. Một biến thể làm tăng lượt bấm nhưng khiến người dùng khó hoàn thành công việc không tự động trở thành một sản phẩm tốt hơn. Ngược lại, kết quả chưa rõ không đồng nghĩa với việc ý tưởng chắc chắn không có giá trị. Product Manager cần nối bằng chứng thực nghiệm với giá trị sản phẩm, chi phí cơ hội, lộ trình và khả năng vận hành.

Bài học này tập trung vào ba hướng xử lý một biến thể:

- **Triển khai:** đưa biến thể vào sản phẩm theo phạm vi và mức độ rủi ro đã chấp nhận.
- **Chạy lại:** thực hiện một thử nghiệm mới để giải quyết câu hỏi còn mở, có lý do và thiết kế cụ thể.
- **Loại bỏ:** không triển khai phiên bản hiện tại và giải phóng nguồn lực cho lựa chọn khác.

Ba hướng trên không loại trừ các hành động tạm thời như tiếp tục đúng kế hoạch thử nghiệm đã phê duyệt, tạm dừng vì sự cố hoặc giới hạn phạm vi triển khai. Đừng gọi mọi kết quả chưa đủ bằng chứng là “cần chạy lại”.

## 1. Quyết định sản phẩm khác với kết luận thống kê

Kết luận thống kê trả lời một câu hỏi có điều kiện: dữ liệu thu được phù hợp đến đâu với giả thuyết, mô hình và cách phân tích đã dùng? Quyết định sản phẩm trả lời câu hỏi rộng hơn: với bằng chứng hiện tại, hành động nào tạo giá trị tốt nhất trong giới hạn nguồn lực và rủi ro?

| Điều quan sát được | Điều có thể kết luận | Điều chưa được phép suy ra |
|---|---|---|
| Chỉ số chính tăng và vượt ngưỡng kiểm định đã định | Có bằng chứng về tác động theo thiết kế và giả định phân tích | Tác động chắc chắn đủ lớn để bù chi phí hoặc bền vững mãi mãi |
| Kết quả không có ý nghĩa thống kê | Chưa có đủ bằng chứng để bác bỏ giả thuyết không theo phép kiểm định đó | Hai phương án tương đương hoặc biến thể không thể gây hại |
| Ước lượng gần bằng không với khoảng bất định hẹp | Có thể loại trừ một số mức tác động lớn | Mọi nhóm người dùng đều không bị ảnh hưởng |
| Một nhóm nhỏ có kết quả rất tốt | Có một tín hiệu để xem xét | Nhóm đó chắc chắn là đối tượng nên triển khai nếu chỉ được phát hiện sau khi xem nhiều phân nhóm |
| Chỉ số chính tốt nhưng hàng rào bảo vệ xấu đi | Có đánh đổi cần xử lý | Có thể bỏ qua tác hại vì chỉ số chính đã thắng |

Giá trị p không phải là xác suất biến thể tốt hơn đối chứng. Khoảng tin cậy 95% theo cách tiếp cận tần suất cũng không có nghĩa là sau khi đã quan sát dữ liệu, có 95% xác suất tham số cố định nằm trong khoảng đó. Trong thực hành ra quyết định, khoảng tin cậy giúp biểu diễn độ bất định của ước lượng theo phương pháp đã chọn; cần đọc cả vị trí và độ rộng của khoảng, không chỉ nhìn việc nó có cắt qua số không hay không.

Nếu dùng mô hình Bayes, có thể đọc xác suất hậu nghiệm hoặc tổn thất kỳ vọng, nhưng phải nêu rõ mô hình, tiên nghiệm và quy tắc quyết định. Không đổi từ phương pháp này sang phương pháp khác chỉ để tìm một cách tuyên bố thắng.

## 2. Viết quy tắc quyết định trước khi xem kết quả

Quy tắc được viết trước giúp tránh việc đội sản phẩm vô thức chọn câu chuyện phù hợp với phương án mình thích. Một hợp đồng quyết định ngắn nên có các thành phần sau.

### 2.1. Giả thuyết và phạm vi áp dụng

Nêu người dùng nào gặp vấn đề gì, biến thể thay đổi cơ chế nào và vì sao cơ chế đó có thể cải thiện kết quả. Xác định rõ:

- Đối tượng đủ điều kiện và các trường hợp bị loại trước khi phân bổ.
- Đơn vị phân bổ: tài khoản, người dùng, doanh nghiệp hay một đơn vị khác.
- Thời điểm bắt đầu theo dõi và cửa sổ quan sát kết quả.
- Kênh, nền tảng, quốc gia hoặc nhóm khách hàng thuộc phạm vi thử nghiệm.

Nếu chỉ thử trên người dùng mới sử dụng ứng dụng, kết luận không tự động áp dụng cho khách hàng doanh nghiệp đã sử dụng nhiều năm.

### 2.2. Thước đo giá trị và ngưỡng đáng làm

Chọn chỉ số chính gắn với giả thuyết. Đồng thời xác định mức thay đổi nhỏ nhất đủ đáng triển khai xét trên giá trị người dùng, kinh tế và công sức duy trì. Trong bài này, gọi ngưỡng đó là **mức cải thiện tối thiểu đáng làm**.

Ví dụ, tăng tỷ lệ hoàn thành tác vụ thêm 0,8 điểm phần trăm có thể đủ đáng làm cho một thay đổi ít chi phí, nhưng không đủ cho một tính năng cần vận hành thủ công liên tục. Ngưỡng này phải được lập luận từ bài toán sản phẩm, không chọn bằng cách nhìn kết quả rồi đặt ngưỡng thấp hơn một chút.

Phân biệt:

- **Mức cải thiện tối thiểu đáng làm:** ranh giới về giá trị sản phẩm hoặc kinh tế.
- **MDE, mức tác động tối thiểu có thể phát hiện trong thiết kế:** mức tác động được dùng để tính cỡ mẫu với mức ý nghĩa và lực kiểm định đã chọn.

Hai mức có liên hệ khi lập kế hoạch nhưng không phải là một khái niệm. Nếu thiết kế chỉ đủ khả năng phát hiện tác động lớn hơn nhiều so với mức đáng làm, kết quả không rõ là điều có thể dự đoán trước.

### 2.3. Hàng rào bảo vệ

Hàng rào bảo vệ là các thước đo hoặc điều kiện không được xấu đi quá mức cho phép, chẳng hạn:

- Tỷ lệ lỗi khi hoàn thành tác vụ.
- Số người dùng cần liên hệ hỗ trợ trên tổng số người được phân bổ.
- Độ trễ hoặc độ ổn định của trải nghiệm.
- Tỷ lệ khiếu nại hoặc tác hại với một nhóm người dùng cần bảo vệ.
- Lợi nhuận đóng góp trên mỗi người đủ điều kiện.

Đặt biên chấp nhận được cho từng hàng rào quan trọng. “Không thấy giảm có ý nghĩa thống kê” chưa chứng minh được an toàn: khoảng bất định có thể vẫn chứa một mức suy giảm không thể chấp nhận.

Đối với tỷ lệ, ghi rõ mẫu số. Chẳng hạn, tỷ lệ hoàn tiền trên đơn đã mua và số người hoàn tiền trên toàn bộ người được phân bổ là hai đại lượng khác nhau. Nếu biến thể làm thay đổi xác suất mua, phân tích riêng người đã mua có thể so sánh hai nhóm có thành phần khác nhau. Chỉ số theo toàn bộ người được phân bổ thường cần thiết để đánh giá tác động tổng thể, dù các tỷ lệ có điều kiện vẫn có thể hữu ích để chẩn đoán.

### 2.4. Kế hoạch phân tích và thời điểm dừng

Thống nhất trước các nội dung:

- Cỡ mẫu, thời lượng tối thiểu, cửa sổ kết quả phải trưởng thành và thời lượng tối đa.
- Kiểm định một phía hay hai phía, mức ý nghĩa, phương pháp ước lượng bất định.
- Cách xử lý nhiều biến thể, nhiều chỉ số chính hoặc nhiều lần xem kết quả để ra quyết định.
- Quy tắc xử lý dữ liệu thiếu, bất thường và người dùng xuất hiện trên nhiều thiết bị.
- Điều kiện dừng khẩn cấp vì an toàn, bảo mật hoặc vận hành.
- Người đề xuất và người phê duyệt quyết định cuối cùng.

Với thử nghiệm cỡ mẫu cố định, không dừng ngay khi một lần đọc giữa kỳ cho kết quả đẹp rồi áp dụng ngưỡng kiểm định cuối kỳ như thể chỉ kiểm định một lần. Nếu cần ra quyết định sớm, dùng thiết kế tuần tự phù hợp và thực hiện đúng ranh giới dừng đã định. Dừng khẩn cấp vì tác hại nghiêm trọng là một nghĩa vụ bảo vệ người dùng, không phải lý do hợp thức hóa một tuyên bố thắng thiếu căn cứ.

## 3. Cổng đầu tiên: kết quả có đủ tin cậy để dùng không?

Trước khi chọn triển khai, chạy lại hay loại bỏ, phải kiểm tra tính hợp lệ của thử nghiệm. Một phép đo sai không trở nên đúng nhờ có nhiều người dùng hơn.

### 3.1. Kiểm tra phân bổ và phơi nhiễm

- Tỷ lệ phân bổ thực tế có phù hợp tỷ lệ dự kiến không? Sai lệch tỷ lệ mẫu, thường gọi là SRM, là tín hiệu cần điều tra chứ không phải một kết quả sản phẩm.
- Một tài khoản có được giữ nguyên nhánh qua các phiên và thiết bị theo thiết kế không?
- Có người dùng ở đối chứng nhưng vẫn nhận tính năng của biến thể không?
- Điều kiện nhận tính năng có được kiểm tra sau khi đã bị chính tính năng tác động không?
- Có hiệu ứng lan truyền giữa người dùng, nhóm hoặc doanh nghiệp khiến giả định độc lập không phù hợp không?

Nếu phân bổ theo doanh nghiệp mà phân tích coi mỗi nhân viên là một quan sát độc lập, khoảng bất định có thể bị thu hẹp sai. Đơn vị phân bổ và cấu trúc phụ thuộc phải được phản ánh trong phân tích.

### 3.2. Kiểm tra đo lường

Đối chiếu định nghĩa sự kiện, mẫu số, cách khử trùng lặp, múi giờ và phiên bản hệ thống ghi nhận giữa hai nhánh. Phân biệt giảm thao tác thật với sự kiện bị mất do thay đổi giao diện hoặc lỗi theo dõi.

Nếu phân tích chính theo ý định phân bổ, giữ người dùng trong nhánh đã được phân bổ theo quy tắc ban đầu. Không tự loại những người không bấm, không mở tính năng hoặc bỏ dở sau phân bổ để làm kết quả đẹp hơn. Phân tích người thực sự sử dụng có thể giúp hiểu cơ chế, nhưng không thay thế được ước lượng nhân quả của việc cung cấp biến thể nếu không có thêm thiết kế và giả định phù hợp.

### 3.3. Kiểm tra độ chín và bối cảnh

Một chỉ số “quay lại trong bảy ngày” cần đủ thời gian quan sát cho từng nhóm người dùng được đưa vào phân tích. Ngừng nhận người mới không có nghĩa là mọi kết quả đã trưởng thành. Đợt khuyến mại, sự cố thanh toán, thay đổi giá hoặc thử nghiệm khác có thể tạo tương tác cần hiểu rõ.

Phân bổ đồng thời thường giúp hai nhánh cùng chịu biến động thị trường, nhưng không bảo đảm mọi tương tác đều vô hại. Kết quả trong một chiến dịch đặc biệt có thể không đại diện cho giai đoạn vận hành bình thường.

Nếu một lỗi làm mất khả năng diễn giải nhân quả, ghi kết quả là **không hợp lệ hoặc không đủ tin cậy để quyết định**, sửa lỗi rồi cân nhắc thử lại. Không ghi biến thể “thua” chỉ vì thử nghiệm hỏng và cũng không tuyên bố “thắng tạm thời”.

## 4. Đọc mức tác động cùng với độ bất định

Giả sử chỉ số chính càng cao càng tốt. Ký hiệu:

- `Δ`: tác động thật của biến thể so với đối chứng trên chỉ số đang xét.
- `ước lượng Δ`: chênh lệch quan sát được.
- `[L; U]`: khoảng tin cậy cho chênh lệch theo phương pháp đã chọn.
- `m`: mức cải thiện tối thiểu đáng làm.

Nếu ngưỡng kinh tế là `m > 0`, có thể đọc các tình huống như sau:

| Hình dạng bằng chứng | Ý nghĩa cho quyết định |
|---|---|
| `L ≥ m` | Bằng chứng mạnh hơn cho việc tác động đạt mức đáng làm, nếu thiết kế và các điều kiện khác đều đạt |
| `0 < L < m ≤ U` | Có bằng chứng tích cực nhưng chưa loại trừ lợi ích nhỏ hơn mức đáng làm |
| `L ≤ 0` và `U ≥ m` | Dữ liệu còn tương thích với cả không cải thiện và một lợi ích đáng làm; thường chưa đủ phân giải |
| `U < m` | Chưa chắc tác động bằng không hoặc âm, nhưng đã có cơ sở loại trừ mức lợi ích đáng làm theo khoảng đã dùng |
| `U < 0` | Có bằng chứng tác động âm theo hướng chỉ số đã định; thường không nên triển khai phiên bản hiện tại |

Bảng này là cách đọc bằng chứng, không phải một luật triển khai chung cho mọi công ty. Một thay đổi nhỏ, dễ đảo ngược và không có rủi ro có thể chấp nhận tiêu chuẩn khác với thay đổi liên quan đến tiền, dữ liệu nhạy cảm hoặc quyền lợi người dùng. Tiêu chuẩn nào cũng cần được chọn trước và ghi rõ.

### Ví dụ về điểm phần trăm và phần trăm tương đối

Nếu tỷ lệ hoàn thành tác vụ tăng từ 20% lên 21% thì:

- Mức tăng tuyệt đối là **1 điểm phần trăm**.
- Mức tăng tương đối là **5%**, tính bằng `(21% − 20%) / 20%`.

Viết “tăng 1%” mà không nêu cách tính có thể dẫn đến hai quyết định khác nhau. Báo cáo nên ưu tiên mức tuyệt đối kèm mẫu số và thêm mức tương đối khi nó giúp hiểu quy mô.

### Khi mục tiêu không phải là tăng chỉ số

Một dự án thay hạ tầng có thể cần giữ chất lượng trải nghiệm trong khi giảm chi phí. Khi đó, đội có thể dùng thiết kế không kém hơn với biên suy giảm chấp nhận được. Nếu chênh lệch được định nghĩa là biến thể trừ đối chứng và chỉ số càng cao càng tốt, cần có bằng chứng phù hợp rằng tác động không thấp hơn biên âm đã đặt.

Tương tự, để kết luận hai phương án tương đương trong một khoảng dung sai, cần thiết kế và phép kiểm định tương đương thích hợp. Không thể biến kết quả “không có khác biệt có ý nghĩa” của một kiểm định ưu thế thành chứng minh tương đương.

## 5. Khi nào nên triển khai?

Triển khai là hợp lý khi bằng chứng và khả năng thực thi cùng đáp ứng hợp đồng quyết định. Một danh sách kiểm tra hữu ích gồm:

1. **Thử nghiệm hợp lệ:** không còn lỗi phân bổ hoặc đo lường đủ lớn để đảo ngược cách hiểu kết quả.
2. **Giá trị đủ rõ:** chỉ số chính và độ bất định đạt tiêu chí giá trị đã chọn, không chỉ đạt một ngưỡng thống kê.
3. **Rủi ro được kiểm soát:** hàng rào bảo vệ đạt yêu cầu và các tác hại nghiêm trọng đã được xử lý.
4. **Tác động có ý nghĩa với người dùng:** thay đổi hỗ trợ công việc thực sự, không chỉ đẩy hành vi dễ đo.
5. **Kinh tế và vận hành phù hợp:** lợi ích dự kiến bù được chi phí xây dựng còn lại, vận hành, hỗ trợ và bảo trì.
6. **Phạm vi kết luận phù hợp:** đối tượng triển khai tương thích với đối tượng đã thử hoặc có kế hoạch xác nhận khi mở rộng.
7. **Có cơ chế phục hồi:** xác định người trực, ngưỡng cảnh báo, cách tắt biến thể và xử lý dữ liệu hoặc giao dịch đang dở.

Không bắt buộc mọi chỉ số thứ cấp đều tăng. Các chỉ số chẩn đoán có thể giúp giải thích cơ chế, nhưng không được tùy tiện nâng một chỉ số đẹp thành chỉ số chính sau khi chỉ số chính thất bại.

### Triển khai toàn bộ hay theo từng bước?

Bằng chứng hiệu quả tốt không tự kiểm tra được sức chịu tải ở quy mô đầy đủ. Có thể mở dần cho các nhóm đủ điều kiện, kiểm tra độ ổn định và dừng ở các cổng vận hành đã định. Tỷ lệ mở rộng phụ thuộc vào mức rủi ro và kiến trúc, không có một chuỗi phần trăm bắt buộc cho mọi sản phẩm.

Trong mỗi bước cần biết:

- Chỉ số sức khỏe nào phải được theo dõi ngay?
- Bao lâu thì dữ liệu đủ chín để đánh giá tiếp?
- Ai được phép tắt tính năng khi có sự cố?
- Có thay đổi nào khó đảo ngược, như chuyển dữ liệu hoặc thay đổi cam kết với khách hàng, cần cổng riêng không?

Theo dõi sau triển khai không mặc nhiên là một thử nghiệm đối chứng. Nếu đã bỏ đối chứng, việc số liệu đi xuống tuần sau chưa đủ chứng minh biến thể gây ra. Khi cần đo tác động dài hạn, có thể duy trì một nhóm đối chứng được phân bổ hợp lệ nếu phù hợp với rủi ro, đạo đức, cỡ mẫu và yêu cầu kinh doanh.

## 6. Khi nào nên chạy lại?

Chạy lại tiêu tốn lưu lượng, thời gian học hỏi và cơ hội kiểm chứng ý tưởng khác. Chỉ nên làm khi có một câu hỏi cụ thể mà dữ liệu mới có thể giải quyết và giá trị của câu trả lời đủ lớn.

### 6.1. Các lý do có thể hợp lý

**Thử nghiệm đầu bị lỗi.** Ví dụ, sự kiện hoàn thành không được ghi nhận ở một nền tảng. Thử nghiệm mới phải sửa và kiểm tra phép đo trước khi nhận người dùng.

**Kết quả hợp lệ nhưng chưa đủ chính xác.** Khoảng bất định còn chứa cả tác động không đáng làm và lợi ích đáng kể. Cần tính xem cỡ mẫu hoặc thời gian khả thi có đủ thu hẹp khoảng này không. Nếu phải chờ quá lâu so với giá trị quyết định, chạy lại chưa chắc hợp lý.

**Có thay đổi thiết kế dựa trên cơ chế rõ ràng.** Chẳng hạn, dữ liệu và nghiên cứu người dùng cùng chỉ ra bước xác nhận mới gây hiểu nhầm. Phiên bản đã sửa là một biến thể mới, với giả thuyết mới hoặc được thu hẹp, không phải cùng biến thể được thử lại cho tới khi thắng.

**Cần xác nhận một tín hiệu khám phá.** Một phân nhóm được phát hiện sau phân tích có thể đáng kiểm chứng bằng thử nghiệm mới, nhắm đúng nhóm đó và định trước tiêu chí đánh giá.

**Cần xác nhận khả năng khái quát.** Tác động trong giai đoạn đặc biệt hoặc một thị trường có thể cần được kiểm chứng trước khi áp dụng sang bối cảnh khác.

### 6.2. Điều phải thay đổi trong đề xuất chạy lại

Một đề xuất tốt trả lời được:

- Câu hỏi chưa biết là gì?
- Vì sao thử nghiệm vừa rồi không giải quyết được?
- Thiết kế hoặc bối cảnh mới sẽ thay đổi điều gì?
- Dữ liệu mới nào có thể làm đội thay đổi hành động?
- Cần bao nhiêu lưu lượng, thời gian và nguồn lực?
- Đến thời điểm nào sẽ dừng đầu tư nếu vẫn không rõ?

Nếu thử nghiệm hiện tại chưa kết thúc theo kế hoạch, “tiếp tục đúng kế hoạch” khác với “chạy lại”. Nếu đã kết thúc, không được kéo dài tùy hứng chỉ vì kết quả gần đạt ngưỡng. Bổ sung mẫu hoặc gộp với thử nghiệm sau cần có phương pháp phân tích phù hợp với quy tắc lựa chọn và việc đã quan sát dữ liệu; không cộng dồn tùy tiện rồi dùng lại phép kiểm định như chưa hề ra quyết định trung gian.

### 6.3. Những lý do không đủ tốt

- “Giá trị p gần đạt, thêm vài ngày chắc sẽ qua.”
- “Lãnh đạo thích thiết kế này.”
- “Lần trước xui, cứ chạy lại cùng cách cho tới khi thắng.”
- “Trong rất nhiều phân nhóm có một nhóm tốt, nên chắc chắn toàn bộ sản phẩm có cơ hội.”
- “Chưa biết làm gì khác nên giữ thử nghiệm chạy tiếp.”

Nếu lặp lại đến khi xuất hiện một kết quả thuận lợi và bỏ qua các lần trước, độ tin cậy của kết luận sẽ không còn như báo cáo một lần kiểm định độc lập.

## 7. Khi nào nên loại bỏ biến thể?

Loại bỏ là quyết định về phiên bản hoặc giả thuyết cụ thể, không phải phán xét năng lực của người đề xuất. Một thử nghiệm giúp tránh xây dựng sai có thể tạo giá trị lớn dù biến thể không được triển khai.

Các tình huống nên cân nhắc loại bỏ:

- Có bằng chứng đáng tin cậy về tác hại không thể chấp nhận.
- Khoảng bất định đã đủ hẹp để loại trừ mức cải thiện tối thiểu đáng làm.
- Lợi ích có thật nhưng quá nhỏ so với chi phí vận hành hoặc độ phức tạp lâu dài.
- Tác động chỉ xuất hiện trên chỉ số trung gian, trong khi kết quả người dùng thực sự không cải thiện hoặc xấu đi.
- Cơ chế giả thuyết không được dữ liệu và nghiên cứu bổ trợ ủng hộ, không có sửa đổi cụ thể đáng kiểm chứng.
- Dù vẫn còn bất định, giá trị học thêm thấp hơn chi phí chờ đợi và cơ hội của lựa chọn khác.

Trường hợp cuối là quyết định phân bổ nguồn lực trong điều kiện chưa biết đủ. Hãy ghi đúng: “không tiếp tục đầu tư với bằng chứng hiện tại”, thay vì “đã chứng minh biến thể không có tác dụng”.

Phân biệt **loại bỏ phiên bản** với **từ bỏ vấn đề người dùng**. Nếu phiên bản rút ngắn biểu mẫu làm giảm chất lượng dữ liệu, nhu cầu giảm công sức nhập liệu vẫn có thể đúng. Đội có thể thử điền sẵn, nhập theo ngữ cảnh hoặc một giải pháp khác sau này. Lưu lại điều đã học để không lặp lại thiết kế thất bại mà không có lý do mới.

## 8. Ma trận quyết định thực hành

Đọc lần lượt từ trên xuống; một vấn đề ở cổng trước có thể khiến các cổng sau chưa có ý nghĩa.

| Điều kiện chính | Hướng hành động ưu tiên | Điều cần ghi rõ |
|---|---|---|
| Phát hiện tác hại nghiêm trọng đang diễn ra | Tạm dừng hoặc tắt biến thể theo quy trình an toàn | Phạm vi tác động, cách bảo vệ người dùng, điều kiện mở lại |
| Lỗi phân bổ hoặc đo lường làm mất khả năng diễn giải | Không dùng kết quả để tuyên bố thắng/thua; sửa rồi đánh giá thử lại | Lỗi, dữ liệu bị ảnh hưởng, thay đổi kiểm soát chất lượng |
| Chưa đến điểm dừng hợp lệ và không có sự cố | Tiếp tục đúng kế hoạch | Mốc đủ mẫu, mốc trưởng thành kết quả |
| Lợi ích đạt tiêu chí, hàng rào đạt, kinh tế phù hợp | Triển khai trong phạm vi được hỗ trợ | Kế hoạch mở rộng, theo dõi và phục hồi |
| Lợi ích có thể đáng làm nhưng độ bất định còn lớn | Cân nhắc thử lại nếu thông tin bổ sung đáng giá | Câu hỏi, thiết kế mới, chi phí và điểm dừng |
| Lợi ích đáng làm đã được loại trừ hoặc rủi ro vượt biên | Loại bỏ phiên bản hiện tại | Bằng chứng và điều kiện đủ khác để xem xét lại |
| Kết quả tốt chỉ ở một phân nhóm khám phá | Không tự động triển khai nhắm nhóm; xác nhận nếu đáng đầu tư | Cách tìm ra nhóm, giả thuyết và kế hoạch xác nhận |

Một ngoại lệ kinh doanh có thể tồn tại, nhưng cần được gọi đúng là ngoại lệ, chỉ ra người chấp nhận rủi ro và không biến thành tuyên bố khoa học mà dữ liệu không hỗ trợ.

### Luồng ra quyết định qua các cổng

```mermaid
flowchart TD
    A["Kết quả thử nghiệm và hợp đồng đã chốt"] --> B{"Có tác hại nghiêm trọng đang diễn ra?"}
    B -->|Có| C["Tắt hoặc tạm dừng để bảo vệ người dùng"]
    B -->|Không| D{"Phân bổ, đo lường và phân tích hợp lệ?"}
    D -->|Không| E["Ghi nhận thử nghiệm không hợp lệ và sửa lỗi"]
    E --> M["Đề xuất thử mới với câu hỏi và điểm dừng rõ"]
    D -->|Có| F{"Đã đến điểm dừng và dữ liệu đủ chín?"}
    F -->|Chưa| G["Tiếp tục đúng kế hoạch đã phê duyệt"]
    F -->|Rồi| H{"Đạt giá trị, hàng rào và kinh tế?"}
    H -->|Có| I["Triển khai đúng phạm vi kèm cơ chế phục hồi"]
    H -->|Không| J{"Bằng chứng mới khả thi có thể đổi quyết định?"}
    J -->|Có và đáng đầu tư| M
    J -->|Không hoặc không đáng đầu tư| K["Loại bỏ phiên bản và lưu điều đã học"]
```

Luồng này là quy trình quản trị, không thay thế phép kiểm định đã đăng ký. Nếu hàng rào bị vi phạm, chỉ đi sang đề xuất thử mới khi đã có cách sửa rủi ro cụ thể; không tiếp tục phơi nhiễm người dùng với phiên bản gây hại để thu thêm mẫu.

## 9. Sản phẩm mẫu: rút gọn quy trình tạo dự án đầu tiên

### 9.1. Bối cảnh và hợp đồng quyết định

Đây là dữ liệu giả định phục vụ học tập. Một sản phẩm quản lý công việc muốn giúp người dùng mới tạo được dự án hữu ích đầu tiên. Đối chứng giữ quy trình hiện tại; biến thể cho phép chọn một mẫu có sẵn thay cho nhiều bước nhập ban đầu.

Đội thống nhất trước:

- Phân bổ theo tài khoản mới, giữ nguyên nhánh trong toàn bộ cửa sổ theo dõi.
- Chỉ số chính: tỷ lệ tài khoản tạo một dự án đạt định nghĩa hoàn thành trong bảy ngày sau phân bổ.
- Ngưỡng cải thiện tối thiểu đáng làm: **+0,8 điểm phần trăm**.
- Vì việc duy trì bộ mẫu tốn đáng kể nguồn lực, chỉ triển khai khi **cận dưới khoảng tin cậy cho tác động đạt ít nhất +0,8 điểm phần trăm**.
- Hàng rào: mức tăng tỷ lệ tài khoản cần hỗ trợ trong bảy ngày không được quá **+0,2 điểm phần trăm**; chỉ chấp nhận khi cận trên khoảng tương ứng không vượt biên này.
- Phương pháp phân tích, điều chỉnh cần thiết cho các cổng quyết định, thời lượng và quy tắc dừng đã được thống nhất. Các khoảng trong bảng dưới là kết quả phân tích theo kế hoạch đó, không phải kết quả do người học phải tính lại từ cỡ mẫu không được cung cấp.
- Lỗi nghiêm trọng, vi phạm quyền riêng tư hoặc mất dữ liệu là điều kiện dừng riêng, không được bù bằng tăng trưởng.

Giả sử tất cả cửa sổ kết quả đã trưởng thành, kiểm tra phân bổ và phép đo đều đạt. Bốn dòng sau là **bốn kịch bản độc lập**, không phải bốn lần chạy nối tiếp hoặc bốn nhánh để cộng dồn.

| Kịch bản | Tác động ước lượng lên tỷ lệ hoàn thành | Khoảng tin cậy cho tác động chính | Khoảng cho thay đổi tỷ lệ cần hỗ trợ |
|---|---:|---:|---:|
| A | +1,8 điểm phần trăm | [+1,0; +2,6] điểm phần trăm | [−0,05; +0,12] điểm phần trăm |
| B | +1,2 điểm phần trăm | [−0,2; +2,6] điểm phần trăm | [−0,04; +0,16] điểm phần trăm |
| C | +0,1 điểm phần trăm | [−0,3; +0,5] điểm phần trăm | [−0,06; +0,10] điểm phần trăm |
| D | +1,9 điểm phần trăm | [+1,1; +2,7] điểm phần trăm | [+0,35; +0,65] điểm phần trăm |

### 9.2. Tự quyết định trước khi đọc phần đối chiếu

Với từng kịch bản:

1. Đã đạt tiêu chí giá trị tối thiểu theo hợp đồng chưa?
2. Đã đạt hàng rào hỗ trợ chưa?
3. Nên triển khai, xem xét chạy lại hay loại bỏ phiên bản?
4. Nếu đề nghị chạy lại, cần thêm điều kiện nào ngoài mong muốn có kết quả đẹp?
5. Có thể tuyên bố chính xác điều gì, và điều gì vẫn chưa được chứng minh?

### 9.3. Phần tự đối chiếu

<details>
<summary>Đối chiếu bốn kịch bản A, B, C và D</summary>

**A: đủ điều kiện xem xét triển khai.** Cận dưới +1,0 vượt ngưỡng +0,8; cận trên của hàng rào +0,12 thấp hơn biên +0,2. Đội vẫn cần xác nhận các điều kiện còn lại như chi phí bộ mẫu, năng lực hỗ trợ và khả năng phục hồi. Nếu đều đạt, mở rộng theo kế hoạch là hợp lý.

**B: chưa đạt tiêu chí triển khai.** Khoảng cho chỉ số chính chứa cả tác động âm nhẹ và lợi ích lớn hơn ngưỡng đáng làm. Hàng rào hỗ trợ đạt nhưng không thể bù cho độ bất định của chỉ số chính. Chỉ chạy lại nếu thiết kế khả thi có thể giải quyết bất định với chi phí hợp lý. Không được nói “B không hiệu quả”, cũng không được nói “ước lượng +1,2 lớn hơn +0,8 nên đã thắng”.

**C: loại bỏ phiên bản hiện tại là hợp lý theo tiêu chí đã đặt.** Cận trên +0,5 thấp hơn mức đáng làm +0,8. Điều này không chứng minh tác động đúng bằng không; nó cho thấy ngay cả mức lợi ích phía trên của khoảng đã báo cáo cũng chưa đủ cho quyết định này. Tiếp tục đầu tư cần một lý do mới, chẳng hạn thay đổi cơ chế, chứ không chỉ thêm thời gian cho cùng thiết kế.

**D: không triển khai phiên bản hiện tại.** Chỉ số chính đạt nhưng ngay cả cận dưới của tác hại hỗ trợ cũng vượt biên chấp nhận. Nếu sửa được nguyên nhân gây hỗ trợ tăng, phiên bản sửa phải được đánh giá lại. Không bỏ qua hàng rào chỉ vì lợi ích chính lớn.

Nếu mức cải thiện tối thiểu đáng làm của A về sau thay đổi vì chi phí vận hành mới được xác nhận, đội có thể thay đổi quyết định kinh doanh. Tuy nhiên, phải ghi đây là giả định kinh tế mới, không sửa âm thầm hợp đồng cũ để làm như thử nghiệm đã đạt một tiêu chí khác từ đầu.

</details>

### 9.4. Sản phẩm đầu ra hoàn chỉnh: biên bản và kế hoạch cho A

Bộ hồ sơ dưới đây hoàn thiện riêng **kịch bản A**, không gộp dữ liệu với B, C hoặc D. Để có thể thực thi kế hoạch trong ví dụ học tập, bổ sung giả định minh bạch: PM đã xác nhận lợi ích dự kiến bù chi phí bộ mẫu; đội kỹ thuật có cờ bật/tắt tính năng và đã diễn tập phục hồi mà không xóa dự án đã tạo. Các cổng vận hành dưới đây là lựa chọn minh họa, không phải tỷ lệ hay lịch bắt buộc cho mọi sản phẩm.

| Trường quyết định | Nội dung đã chốt trong hồ sơ A |
|---|---|
| Vấn đề và giả thuyết | Người dùng mới tốn công tạo dự án; chọn mẫu giúp tăng tỷ lệ có dự án hoàn thành trong bảy ngày |
| Phạm vi | Tài khoản mới, giữ nguyên đơn vị phân bổ; không suy rộng sang khách hàng doanh nghiệp lâu năm |
| Độ tin cậy | Phân bổ và phép đo đạt; mọi cửa sổ bảy ngày đã trưởng thành; dùng phân tích theo kế hoạch, không đổi chỉ số sau khi xem |
| Bằng chứng giá trị | Ước lượng +1,8 điểm phần trăm; khoảng [+1,0; +2,6]; cận dưới +1,0 ≥ ngưỡng +0,8 nên đạt cổng giá trị |
| Bằng chứng hàng rào | Khoảng hỗ trợ [−0,05; +0,12] điểm phần trăm; cận trên +0,12 ≤ biên +0,2 nên đạt cổng hỗ trợ |
| Quyết định và giới hạn | PM phê duyệt triển khai có kiểm soát trong phạm vi trên; chưa khẳng định hiệu quả dài hạn hoặc hiệu quả cho đối tượng ngoài mẫu |
| Dữ kiện không suy diễn | Không có mức nền trong bảng đầu vào nên không báo mức tăng tương đối; không suy ra số tài khoản tăng thêm khi chưa có quy mô lưu lượng |
| Chủ sở hữu | PM giữ biên bản và quyết định mở rộng; nhà phân tích lưu báo cáo; trưởng kỹ thuật vận hành cờ tính năng; trưởng hỗ trợ theo dõi phản hồi |
| Đầu ra bàn giao | Báo cáo đã chốt cùng phiên bản hợp đồng, quyết định A, kế hoạch mở rộng và quy trình phục hồi dưới đây |

**Kế hoạch thực thi:** Gọi D0 là ngày phê duyệt trong tình huống giả định. Trước D0, trưởng kỹ thuật xác nhận cờ tắt, khả năng quay về luồng cũ và kiểm thử dữ liệu dự án. Tại D0, mở cho 10% tài khoản mới đủ điều kiện. Sớm nhất sau khi nhóm theo dõi có đủ cửa sổ bảy ngày, PM cùng kỹ thuật và hỗ trợ xem xét mở 50%; sau một cửa sổ bảy ngày trưởng thành ở mức đó mới xem xét mở 100%. Thiếu dữ liệu hoặc còn sự cố chưa giải quyết thì giữ mức hiện tại, không tự mở theo lịch.

Để duyệt mỗi cổng vận hành, cần đối soát không mất dữ liệu dự án, không có sự cố nghiêm trọng còn mở, luồng tạo dự án vượt qua kiểm thử đầu-cuối và các ca hỗ trợ liên quan đã được phân loại, xử lý theo năng lực đội đã xác nhận. Thời điểm bảy ngày là mốc sớm nhất để rà soát, không bảo đảm đủ độ chính xác cho mọi phân tích. Số liệu mở rộng không được gọi là tác động nhân quả mới nếu không còn đối chứng hợp lệ; không tái dùng ngưỡng kiểm định cuối kỳ để tuyên bố thắng qua nhiều cổng.

**Tiêu chí nghiệm thu Given–When–Then:**

| Given — Điều kiện | When — Sự kiện | Then — Hành động phải kiểm chứng được |
|---|---|---|
| A đạt hợp đồng, chi phí được duyệt và phục hồi đã diễn tập | PM cho phép mở bước đầu | Chỉ tài khoản đủ điều kiện nhận luồng mẫu; hệ thống lưu phạm vi cờ và người phê duyệt |
| Đang ở một mức mở rộng và dữ liệu bảy ngày chưa trưởng thành | Đến mốc rà soát lịch | Giữ mức mở hiện tại; ghi phần dữ liệu còn thiếu và mốc xem lại, không gọi là chạy lại A/B |
| Phát hiện mất dữ liệu dự án ở bất kỳ mức nào | Kỹ thuật xác nhận sự cố | Người trực tắt luồng mới ngay, giữ dữ liệu đã tạo để phục hồi, chuyển luồng cũ và mở xử lý sự cố; không đợi chỉ số chính |
| Có đề xuất mở cho khách hàng doanh nghiệp lâu năm | Nhóm kinh doanh yêu cầu thêm phạm vi | PM tách yêu cầu xác nhận khả năng áp dụng; không dùng phê duyệt A để tự động mở nhóm chưa có bằng chứng |

### 9.5. Vì sao thiết kế hồ sơ như vậy?

1. **Tách ba cổng giá trị, an toàn và vận hành:** A đạt lợi ích không làm mất nghĩa của hàng rào; bằng chứng A/B cũng không thay được kiểm thử khả năng phục hồi ở quy mô lớn.
2. **Ghi khoảng và đơn vị thay vì chỉ ghi “thắng”:** người duyệt có thể kiểm lại +1,0 so với +0,8 và +0,12 so với +0,2, tránh nhầm phần trăm với điểm phần trăm.
3. **Gắn phạm vi với bằng chứng:** chỉ mở tài khoản mới để không biến một kết quả đúng trong mẫu thành cam kết sai cho toàn bộ thị trường.
4. **Tách quyết định khỏi lịch mở:** chủ sở hữu có quyền giữ hoặc đảo ngược khi có ngoại lệ; một sự cố mất dữ liệu được xử lý ngay cả khi kết quả hiệu quả trước đó tốt.

## 10. Đưa kết quả vào lộ trình và kế hoạch ra mắt

Sau quyết định, cần xử lý cả phần sản phẩm lẫn phần tổ chức.

### Khi triển khai

- Ghi rõ phạm vi ra mắt và những nhóm chưa có bằng chứng áp dụng.
- Phân bổ công việc hoàn thiện, tài liệu, hỗ trợ, khả năng tiếp cận và vận hành.
- Đặt chủ sở hữu chỉ số sau triển khai và mốc kiểm tra tương ứng với độ chín của chỉ số.
- Nêu ngưỡng tắt, người quyết định và cách xử lý tác động khó đảo ngược.
- Cập nhật dự báo lợi ích với độ bất định, không đưa toàn bộ ước lượng điểm vào cam kết doanh thu như một con số chắc chắn.

### Khi chạy lại

Đưa công việc mới vào ưu tiên cùng các cơ hội khác. Một lần thử chưa rõ không tự động tạo quyền ưu tiên vô hạn cho ý tưởng cũ. Ghi rõ câu hỏi, thiết kế, thời hạn và dữ liệu có thể thay đổi quyết định. Nếu không có dữ liệu khả thi nào sẽ khiến đội đổi hành động, thử nghiệm mới khó có giá trị quyết định.

### Khi loại bỏ

Tắt hoặc dọn biến thể theo quy trình kỹ thuật, ghi lại phát hiện và giải phóng nguồn lực. Không để mã thử nghiệm, thông điệp hỗ trợ hoặc cam kết ra mắt tồn tại như thể tính năng vẫn đang tiến tới triển khai. Cập nhật lộ trình bằng một kết luận có lý do thay vì âm thầm bỏ mục công việc.

## 11. Mẫu biên bản quyết định

Một biên bản ngắn có thể dùng cấu trúc sau:

```text
Tên thử nghiệm và phiên bản:
Vấn đề người dùng, giả thuyết:
Đối tượng, đơn vị phân bổ, phạm vi:
Thời gian nhận mẫu và cửa sổ kết quả:

Hợp đồng quyết định:
- Chỉ số chính, mức cải thiện tối thiểu đáng làm:
- Hàng rào và biên chấp nhận:
- Phương pháp phân tích, quy tắc dừng:

Chất lượng bằng chứng:
- Phân bổ, đo lường, độ chín:
- Sai lệch so với kế hoạch và ảnh hưởng:

Kết quả:
- Mức nền của đối chứng:
- Chênh lệch tuyệt đối, tương đối nếu cần, khoảng bất định:
- Kết quả hàng rào:
- Phân tích xác nhận và phát hiện khám phá được tách riêng:

Quyết định: triển khai / chạy lại / loại bỏ / tạm dừng xử lý sự cố
Lý do và đánh đổi:
Điều chưa biết, giới hạn áp dụng:

Hành động tiếp theo, người phụ trách, mốc hoàn thành:
Kế hoạch theo dõi và điều kiện đảo ngược nếu triển khai:
Thiết kế, chi phí và điểm dừng nếu chạy lại:
Điều kiện đủ mới để xem xét lại nếu loại bỏ:
Người phê duyệt và ngày quyết định:
```

Không nên chỉ lưu ảnh chụp bảng kiểm định. Người đọc sau này cần hiểu tại sao đội chọn hành động đó và giả định nào có thể làm quyết định không còn phù hợp.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Đổi đích sau khi bắn: chỉ số chính không tốt nên chuyển sang chỉ số phụ tăng đẹp | Chọn chỉ số sau khi xem dữ liệu khiến kết luận xác nhận bị sai lệch và che giấu giả thuyết ban đầu | Báo cáo kết quả chỉ số chính theo hợp đồng; ghi chỉ số phụ là khám phá và đăng ký phép xác nhận mới nếu đáng đầu tư |
| Nhầm im lặng với an toàn: hàng rào có p lớn nên ghi “không suy giảm” | Không bác bỏ khác biệt có thể chỉ do thiếu độ chính xác; khoảng vẫn có thể chứa tác hại vượt biên | So cận bất lợi của khoảng với biên tác hại đã đặt; nếu chưa loại trừ tác hại thì ghi chưa đủ bằng chứng an toàn |
| Chạy lại để mua một lần thắng, chỉ lưu lần tốt nhất | Việc lựa chọn lần chạy thuận lợi làm độ tin cậy khác với một kiểm định độc lập và lãng phí lưu lượng | Giữ toàn bộ lịch sử; nêu câu hỏi và thay đổi thiết kế, xác định điểm dừng; nếu tổng hợp nhiều lần thì dùng phương pháp xử lý việc lựa chọn phù hợp |
| Triển khai vì đã đầu tư nhiều | Chi phí chìm gây áp lực bảo vệ ý tưởng nhưng không làm tăng giá trị tương lai | So lợi ích kỳ vọng với chi phí còn lại và cơ hội khác; loại bỏ nếu chi phí duy trì vượt lợi ích dù đã xây gần xong |
| Lấy một phân nhóm đẹp để cứu kết quả chung; cho rằng nhóm có ý nghĩa thống kê khác nhóm không có | Dò nhiều nhóm tăng cơ hội thấy tín hiệu ngẫu nhiên; khác trạng thái ý nghĩa không chứng minh tác động giữa nhóm khác nhau | Đánh dấu phân nhóm khám phá; phân tích tương tác đúng phương pháp và xác nhận trên nhóm định trước trước khi triển khai nhắm nhóm |
| Tin tuyệt đối vào ước lượng phương án thắng và nhân thẳng ra toàn bộ người dùng | Chọn mức tăng cao nhất giữa nhiều biến thể có thể phóng đại lợi ích; bỏ qua nhiều so sánh khiến cam kết lộ trình lạc quan | Áp dụng kiểm soát nhiều so sánh theo kế hoạch, báo cả khoảng bất định và cân nhắc xác nhận trước quyết định lớn |
| Quên tác động theo thời gian, coi mức tăng lúc mới ra mắt là lợi ích vĩnh viễn | Tò mò ban đầu, học cách dùng hoặc thay đổi thành phần người dùng có thể khiến tác động ngắn hạn khác dài hạn | Chọn cửa sổ phù hợp, đợi dữ liệu trưởng thành, ghi giới hạn; thiết kế đối chứng dài hạn nếu thật sự cần đo nhân quả lâu dài |
| Xem loại bỏ là thất bại và giữ biến thể tồn tại vô hạn | Tối đa tỷ lệ “thắng” thay vì chất lượng quyết định khiến đội giữ mã thử nghiệm và chi phí bảo trì không đáng có | Ghi giá trị học được, dọn biến thể và điều kiện xem xét lại; giữ vấn đề người dùng trong khám phá nhưng không giữ nguyên giải pháp đã bị loại |

## Bài thực hành

Các bài dùng dữ liệu giả định, độc lập với nhau và với sản phẩm mẫu. Các khoảng đã được tính bằng phương pháp phù hợp theo kế hoạch; không yêu cầu suy ngược cỡ mẫu hay tự chọn lại mức ý nghĩa.

### Bài 1 — Đọc tác động và chọn hành động

Một công cụ hướng dẫn có tỷ lệ hoàn thành tăng từ 20% ở đối chứng lên 21,2% ở biến thể. Khoảng cho chênh lệch là [+0,9; +1,5] điểm phần trăm. Hợp đồng yêu cầu cận dưới đạt +0,7 điểm phần trăm và cận trên cho thay đổi hỗ trợ không quá +0,15 điểm phần trăm; khoảng hỗ trợ là [−0,03; +0,08]. Phân bổ, đo lường, độ chín, kinh tế và phục hồi đều đạt.

**Đầu ra:** Tính mức tăng tuyệt đối và tương đối; viết quyết định hai đến ba câu, chỉ rõ hai phép so cổng và giới hạn kết luận.

### Bài 2 — Xử lý phép đo hỏng

Thử nghiệm thanh toán đã đến ngày kết thúc và có phân bổ đúng. Biến thể báo tăng +2,0 điểm phần trăm, nhưng kiểm tra cho thấy 22% thiết bị Android ở nhánh biến thể không gửi sự kiện kết quả do phiên bản bộ ghi sự kiện mới. Nhánh đối chứng không có lỗi này; chưa có nguồn dữ liệu giao dịch độc lập đủ tin cậy để tái dựng kết quả.

**Đầu ra:** Ghi nhãn chất lượng bằng chứng; viết ba việc phải làm trước khi cân nhắc một thử nghiệm mới; giải thích vì sao không được xóa nhóm Android rồi coi kết quả còn lại là kết quả xác nhận ban đầu.

### Bài 3 — Thiết kế chạy lại có điểm dừng

Một thử nghiệm đã kết thúc hợp lệ với khoảng tác động [−0,1; +1,1] điểm phần trăm, ngưỡng đáng làm +0,5; hàng rào đạt. Tiêu chí triển khai yêu cầu cận dưới đạt ngưỡng đáng làm. Nhóm phân tích đã xác nhận một thiết kế xác nhận mới đủ lực kiểm định theo mục tiêu hoạch định, cần 21 ngày nhận mẫu và thêm bảy ngày theo dõi sau lượt nhận cuối. Đội có 28 ngày lưu lượng, chi phí học thêm được duyệt vì kết quả có thể đổi ưu tiên lộ trình. Không có lý do thay đổi giao diện; vấn đề đang thiếu độ chính xác.

**Đầu ra:** Viết đề xuất gồm câu hỏi cần giải quyết, lý do chạy lại, thiết kế/thời điểm dừng và hai hướng hành động sau kết quả. Nêu cách xử lý lịch sử thử trước. Nếu ngân sách lưu lượng bị rút xuống chỉ còn 14 ngày và không có nguồn tương đương bổ sung, đề xuất phải thay đổi thế nào?

### Bài 4 — Tổng hợp quyết định và ngoại lệ triển khai

Biến thể tạo báo cáo cho tài khoản cá nhân mới có khoảng tác động chính [+1,0; +1,8] điểm phần trăm; hợp đồng yêu cầu cận dưới ≥ +0,8. Khoảng thay đổi hỗ trợ [−0,02; +0,18], biên tối đa +0,2. Bằng chứng hợp lệ, dữ liệu chín, kinh tế và cờ phục hồi đạt. Nhóm bán hàng muốn mở luôn cho tài khoản doanh nghiệp lâu năm chưa có trong mẫu. Khi mở bước đầu cho nhóm đủ điều kiện, đội phát hiện một sự cố mất báo cáo đã lưu; hợp đồng coi mất dữ liệu là điều kiện tắt ngay.

**Đầu ra:** Viết biên bản sáu trường: bằng chứng, quyết định ban đầu, phạm vi được phép, chủ sở hữu hành động, cách xử lý sự cố và điều kiện xem xét mở lại. Không dùng lợi ích chính để bù sự cố hoặc coi yêu cầu bán hàng là bằng chứng mở rộng.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Tăng tuyệt đối 21,2% − 20% = **1,2 điểm phần trăm**; tăng tương đối 1,2 / 20 = **6%**. Đủ điều kiện triển khai có kiểm soát vì +0,9 ≥ +0,7 và +0,08 ≤ +0,15, các cổng khác đã được xác nhận. Kết luận chỉ áp dụng cho phạm vi và cửa sổ đã thử, không bảo đảm lợi ích dài hạn hoặc tác động đúng bằng 1,2 điểm phần trăm.

**Bài 2.** Ghi **không đủ tin cậy để quyết định hiệu quả**, không ghi biến thể thắng hay thua. Ba việc: (1) khoanh vùng phiên bản/thiết bị và lưu báo cáo sự cố đo lường; (2) sửa bộ ghi, đối soát sự kiện đầu-cuối giữa hai nhánh trên mọi nền tảng, không tự điền phần thiếu bằng giả định có lợi; (3) lập hợp đồng và kiểm thử chất lượng cho thử mới, chốt phân tích và điểm dừng trước khi nhận mẫu. Loại Android sau khi thấy lỗi làm đổi đối tượng ước lượng; kết quả nhóm còn lại không còn là kết luận xác nhận ban đầu. Nếu phân tích nhóm này để chẩn đoán thì phải công khai việc chọn nhóm và giới hạn áp dụng.

**Bài 3.** Câu hỏi là liệu tác động có đủ lớn để đạt tiêu chí +0,5, thay vì chỉ tìm p nhỏ. Thử trước hợp lệ nhưng khoảng chứa cả không cải thiện và mức đáng làm nên cần tăng độ chính xác; thiết kế mới đã được xác nhận khả thi và có giá trị quyết định. Khóa đối tượng, chỉ số, hàng rào, cỡ mẫu và phương pháp; nhận mẫu 21 ngày, đợi thêm bảy ngày cho lượt cuối, áp dụng điểm dừng cố định, chỉ dừng sớm theo quy tắc an toàn hoặc thiết kế đã phê duyệt. Nếu đạt giá trị cùng hàng rào và các cổng khác thì đề xuất triển khai; nếu không đạt thì không tự chạy thêm và quyết định ngừng đầu tư theo hợp đồng. Lưu và công bố thử trước; không cộng tùy tiện hai bộ dữ liệu hoặc chỉ công bố lần đẹp. Khi chỉ còn 14 ngày lưu lượng, thiết kế đã duyệt không còn khả thi: đánh giá lại ưu tiên và phương án thiết kế với nhà phân tích, không cắt ngắn rồi giữ nguyên tuyên bố về lực kiểm định. Nếu không có phương án đủ chất lượng thì không chạy lại, ghi quyết định ngừng đầu tư với bất định còn lại, không tuyên bố đã chứng minh tác động bằng không.

**Bài 4.** (1) Bằng chứng: +1,0 ≥ +0,8 và +0,18 ≤ +0,2, các cổng khác đạt. (2) Ban đầu: triển khai có kiểm soát. (3) Phạm vi: tài khoản cá nhân mới; doanh nghiệp lâu năm phải có xác nhận riêng. (4) Chủ sở hữu: PM chịu quyết định phạm vi, trưởng kỹ thuật/người trực có quyền tắt, nhà phân tích giữ hồ sơ, hỗ trợ xử lý người bị ảnh hưởng. (5) Khi mất báo cáo: tắt luồng mới ngay, chuyển luồng cũ theo quy trình, bảo toàn và phục hồi dữ liệu, lập hồ sơ sự cố; không đợi p hay cửa sổ bảy ngày. (6) Chỉ xem xét mở lại khi nguyên nhân đã sửa, kiểm thử hồi quy và diễn tập phục hồi đạt, đánh giá lại an toàn và bằng chứng liên quan, PM cùng chủ sở hữu kỹ thuật phê duyệt. Lý do là điều kiện an toàn có quyền chặn việc triển khai dù lợi ích chính đã đạt.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao p nhỏ không tự động cho biết một biến thể đáng triển khai?
2. MDE và mức cải thiện tối thiểu đáng làm khác nhau ở vai trò nào?
3. Điều gì xảy ra nếu hàng rào không có ý nghĩa thống kê nhưng khoảng vẫn chứa tác hại vượt biên?
4. Một phân nhóm có ý nghĩa thống kê còn nhóm khác không có: đã đủ để kết luận tác động khác nhau giữa hai nhóm chưa?
5. Sau khi bỏ đối chứng, số liệu toàn sản phẩm giảm có tự chứng minh biến thể gây giảm không? Vì sao?
6. Loại bỏ phiên bản hiện tại khác gì từ bỏ vấn đề người dùng?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **Chưa biết đủ giá trị và rủi ro.** Giá trị p không đo quy mô hay tầm quan trọng của tác động; vẫn phải đọc mức tác động, độ bất định, hàng rào, kinh tế và phạm vi.
2. **Một bên thuộc thiết kế, một bên thuộc quyết định.** MDE gắn với tác động dùng để hoạch định cỡ mẫu ở mức ý nghĩa và lực kiểm định đã chọn; ngưỡng đáng làm gắn với lợi ích đủ bù chi phí/rủi ro. Thiết kế thiếu khả năng phát hiện mức đáng làm dễ tạo kết quả chưa rõ.
3. **Chưa chứng minh an toàn theo biên đã đặt.** Không bác bỏ khác biệt không loại trừ tác hại lớn; phải dùng khoảng và quy tắc hàng rào để xem có đủ bằng chứng cho triển khai hay chưa.
4. **Chưa đủ.** Khác trạng thái ý nghĩa không đồng nghĩa khác tác động. Cần phân tích tương tác phù hợp, xử lý nhiều so sánh và xác nhận tín hiệu nếu phân nhóm được phát hiện sau khi dò dữ liệu.
5. **Không.** Biến động mùa vụ, sự cố hoặc thay đổi thành phần người dùng cũng có thể làm số liệu giảm. Giám sát vận hành vẫn hữu ích, nhưng không thay thế đối chứng hợp lệ khi cần suy luận nhân quả.
6. **Một bên là giải pháp, một bên là nhu cầu.** Phiên bản có thể không đáng làm trong khi vấn đề vẫn thật; lưu bài học và tìm cơ chế khác giúp tránh lặp giải pháp cũ mà không từ bỏ người dùng.

</details>

## Checklist nghiệm thu

- [ ] Hồ sơ nêu rõ vấn đề người dùng, giả thuyết, đối tượng và đơn vị phân bổ.
- [ ] Chỉ số chính, mẫu số, đơn vị tác động và cửa sổ kết quả khớp hợp đồng đã chốt.
- [ ] Ngưỡng đáng làm được ghi riêng với MDE; mọi thay đổi giả định kinh tế sau thử được công khai.
- [ ] Phân bổ, phơi nhiễm, ghi sự kiện và khử trùng lặp đã được kiểm tra; lỗi còn mở có đánh giá ảnh hưởng.
- [ ] Điểm dừng, độ chín dữ liệu và phương pháp xử lý nhiều lần xem/nhiều so sánh được tuân thủ.
- [ ] Mức tác động cùng khoảng bất định được đối chiếu với tiêu chí giá trị, không chỉ đọc p.
- [ ] Từng hàng rào được so với biên đã đặt; có quy trình dừng ngay cho tác hại nghiêm trọng.
- [ ] Quyết định ghi phạm vi áp dụng và tách phát hiện khám phá khỏi bằng chứng xác nhận.
- [ ] Đề xuất chạy lại nêu câu hỏi mới hoặc bất định cần giải quyết, nguồn lực khả thi và điểm dừng; quyết định loại bỏ ghi lý do và điều kiện xem xét lại.
- [ ] Quyết định triển khai có chủ sở hữu, cờ phục hồi, cổng mở rộng và cách bảo toàn dữ liệu khi xảy ra sự cố.
- [ ] Biên bản đã được người có thẩm quyền phê duyệt; lộ trình, tài liệu hỗ trợ và công việc dọn biến thể được cập nhật đúng quyết định.

## Kết luận

Quyết định sau A/B nên đi theo thứ tự: **kiểm tra tính hợp lệ → đọc giá trị cùng độ bất định → kiểm tra hàng rào → cân nhắc kinh tế và phạm vi áp dụng → chọn hành động có chủ sở hữu**.

Triển khai khi bằng chứng đủ cho tiêu chuẩn đã cam kết và rủi ro được kiểm soát. Chạy lại khi có câu hỏi quan trọng mà một thiết kế mới khả thi có thể trả lời. Loại bỏ khi phiên bản không đáng đầu tư hoặc rủi ro vượt mức chấp nhận, đồng thời ghi rõ điều thực sự đã học. Giá trị của thử nghiệm nằm ở quyết định tốt hơn, không nằm ở việc tìm được một con số để bảo vệ ý tưởng ban đầu.

## Tài liệu tham khảo

1. [Microsoft Research — Three Key Checklists and Remedies for Trustworthy Analysis of Online Controlled Experiments at Scale](https://www.microsoft.com/en-us/research/publication/three-key-checklists-and-remedies-for-trustworthy-analysis-of-online-controlled-experiments-at-scale/)
   - Tra cứu các bước kiểm tra chất lượng thiết kế và phân tích thử nghiệm trực tuyến, làm cơ sở kiểm tra bằng chứng trước khi quyết định.
2. [NIST/SEMATECH e-Handbook — Relationship between a test and a confidence interval](https://www.itl.nist.gov/div898/handbook/prc/section1/prc15.htm)
   - Tra cứu mối liên hệ giữa kiểm định và khoảng tin cậy khi dùng phương pháp, giả thuyết tương ứng; không nhầm việc bác bỏ một giá trị với quyết định sản phẩm.
3. [American Statistical Association — Statement on Statistical Significance and P-Values: thông cáo chính thức và sáu nguyên tắc](https://www.amstat.org/asa/files/pdfs/p-valuestatement.pdf)
   - Tra cứu giới hạn diễn giải giá trị p, yêu cầu báo cáo minh bạch và lý do không ra quyết định kinh doanh chỉ bằng một ngưỡng ý nghĩa thống kê.
