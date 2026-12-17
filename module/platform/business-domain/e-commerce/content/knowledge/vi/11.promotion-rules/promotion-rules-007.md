# Lựa chọn cách giải quyết khi nhiều phương án giảm giá cùng hợp lệ

> **Trọng tâm:** Lựa chọn một phương án ưu đãi hoàn chỉnh theo đúng quyền kết hợp, tổng phải trả và lựa chọn chủ động của khách. **Nguyên tắc cốt lõi:** Chỉ so các phương án cùng phạm vi và đủ dữ kiện; quyết định đã chấp nhận phải bảo toàn tiền từng dòng khi gửi lại hoặc trả một phần.

## Mục tiêu học tập

- Phân biệt luật ứng viên, tổ hợp được phép, phương án tính được và phương án có thể cam kết.
- Thiết kế chính sách ưu tiên, tối thiểu tổng phải trả hoặc cho khách chọn, kèm quy tắc đồng hạng ổn định.
- Tính các phương án có giảm dòng, giảm giỏ và điều kiện miễn phí giao mà không cộng sai quyền lợi.
- Đặc tả xác nhận lại khi suất, ngữ cảnh hoặc quyền ngoài tiền thay đổi; kiểm chứng chống lặp tại điểm nhận đơn.
- Đối chiếu phân bổ dòng/lượng và nghĩa vụ hoàn lịch sử để việc chọn lại ưu đãi không sửa tiền của giao dịch cũ.

## 1. Bài toán là chọn một phương án giao dịch, không phải chọn con số giảm lớn nhất

Một giỏ có thể đồng thời đủ điều kiện giảm riêng cho áo, dùng mã giảm toàn giỏ, tham gia một đợt giảm phần trăm và được miễn phí giao. Mỗi chương trình đều “hợp lệ” nếu xét riêng, nhưng không có nghĩa khách được dùng tất cả cùng lúc. Hai chương trình có thể loại trừ nhau, dùng chung một phần số lượng, cần cùng một suất cuối hoặc làm cơ sở xét ngưỡng của nhau thay đổi.

Người phân tích nghiệp vụ phải biến tình huống ấy thành một quyết định giải thích được: **những phương án nào thực sự được phép, phương án nào được chọn, vì sao được chọn và quyền lợi nào được lưu lại cho từng dòng đơn**. Kết quả không chỉ là tổng giảm. Nó còn gồm số phải trả, quà hoặc phí được hưởng, lượt sử dụng bị tiêu thụ, thời hạn giữ quyền và căn cứ xử lý khi khách trả một phần.

Bài học tập trung vào việc phân xử phương án khuyến mãi trong thương mại điện tử. Các chính sách và số liệu dưới đây là giả định học tập, không phải quy định mặc định của một nền tảng hay kết luận pháp lý. Thuế không được tách riêng trong ca chính; khi một thị trường có quy tắc thuế khác, hợp đồng so sánh phải bổ sung đúng thành phần đó.

### 1.1. Những câu hỏi phải trả lời được

- “Hợp lệ” đang có nghĩa là đủ điều kiện của một luật hay toàn bộ tổ hợp đã được phép dùng cùng nhau?
- Chọn theo ưu tiên của cửa hàng, theo số phải trả thấp nhất hay để khách quyết định?
- So sánh tiền hàng, tổng thanh toán hay một tập quyền lợi không thể quy đổi hết thành tiền?
- Nếu khách đã nhập một mã, hệ thống có được bỏ mã ấy để thay bằng phương án khác không?
- Khi suất ưu đãi cuối không còn, có được tự chuyển sang phương án khiến khách trả thêm không?
- Khi nhận đơn xong rồi, một phương án mới tốt hơn có được dùng để tính lại tiền hoàn của đơn cũ không?

### 1.2. Đầu ra chuyên môn cần có

Gói phân tích cần chứa hợp đồng từng chương trình, bảng quan hệ kết hợp, chính sách chọn phương án, bộ tính mẫu, tình huống đồng hạng, đường xử lý khi dữ kiện chưa rõ và các tiêu chí nghiệm thu ở điểm chấp nhận. Cùng một bộ đầu vào phải giải thích được cả kết quả trên giỏ lẫn giá trị lưu ở dòng đơn. Không dùng một câu “hệ thống tự chọn tốt nhất” thay cho các quyết định này.

## 2. Phân biệt luật ứng viên, tổ hợp được phép và phương án có thể cam kết

Các lớp dưới đây thường bị gọi chung là “ưu đãi hợp lệ”, làm đặc tả mơ hồ ngay từ đầu.

| Lớp | Câu hỏi cần trả lời | Ví dụ | Điều chưa được bảo đảm |
|---|---|---|---|
| Luật ứng viên | Chương trình này có thể được xét cho khách và giỏ hiện tại không? | Mã V còn hạn, khách thuộc nhóm được tham gia | Chưa biết V có đi cùng giảm dòng L được không |
| Tổ hợp được phép | Các luật trong tập có tương thích về phạm vi, thứ tự và quyền kết hợp không? | L và V được đi cùng, nhưng X loại trừ cả hai | Chưa chắc đủ ngân sách hoặc suất để chấp nhận ngay |
| Phương án tính được | Tổ hợp đã cho ra tiền của từng dòng, phí và tổng trong một ngữ cảnh đủ dữ kiện chưa? | L + V cho tiền hàng 840.000đ, phí 30.000đ | Kết quả có thể chỉ là xem trước |
| Phương án có thể cam kết | Điểm nhận đơn có thể cấp đồng thời tồn, quyền chương trình và bộ tiền khách xác nhận không? | Giữ đủ hàng và một suất V cho đúng yêu cầu đặt | Chưa đồng nghĩa tiền đã thu hoặc hàng đã giao |

Một luật đủ điều kiện riêng lẻ nhưng không thuộc tổ hợp nào được phép không được cộng vào số tiền khách được giảm. Một tổ hợp tính được nhưng thiếu dữ kiện xác minh quyền cũng chưa thể được coi là có thể cam kết.

### 2.1. Đúng cấp dòng và phần số lượng

Một dòng giỏ phải nhận diện được ít nhất biến thể, nhà bán hoặc chào bán, đơn vị bán, số lượng, đơn giá và quyền mua liên quan. Hai dòng cùng sản phẩm cha nhưng khác nhà bán không tự được gộp để hưởng giảm nhóm. Ba chiếc trong một dòng cũng không mặc nhiên được dùng đồng thời làm ba chiếc góp điều kiện và ba quà được nhận, nếu chương trình không cho phép trùng vai.

Khi một tổ hợp sử dụng các phần lượng khác nhau, phương án phải lưu cách gán vai trò. Ví dụ, “mua hai A, giảm 50% một B” cần biết hai đơn vị A nào góp điều kiện và đơn vị B nào nhận giảm. Không thể chỉ lưu tên chương trình rồi đến lúc trả hàng mới suy ra lại từ danh mục hiện hành.

### 2.2. Có luật không áp dụng cũng là một kết quả hợp lệ

Nếu mọi chương trình đều không đủ quyền, phương án không giảm có thể vẫn cho khách mua với giá thông thường, sau khi tổng đúng được xác nhận. Ngược lại, khi nguồn kiểm tra quyền bị lỗi, không được ghi rằng khách chắc chắn không đủ điều kiện rồi âm thầm loại ưu đãi. Hai trạng thái **không đạt** và **chưa xác định được** cần có thông điệp và đường tiếp tục riêng.

## 3. Chốt hợp đồng của từng chương trình trước khi phân xử

Không thể so sánh những chương trình chưa được định nghĩa đủ. Mỗi luật nên có hồ sơ nghiệp vụ để nhóm phát triển và kiểm thử cùng hiểu một lời hứa.

| Nhóm thông tin | Nội dung cần chốt | Hệ quả nếu bỏ trống |
|---|---|---|
| Nhận diện và phiên bản | Mã luật, phiên bản, hiệu lực, sự kiện dùng để xét thời hạn | Hai lượt tính dùng các bản luật khác nhau nhưng cùng tên |
| Quyền tham gia | Khách, kênh, vùng giao, phương thức trả và nguồn xác minh | Người không đủ quyền nhận giá của nhóm khác |
| Phạm vi góp điều kiện | Dòng/lượng được tính ngưỡng, lớp tiền, cách gộp | Dòng bị loại vẫn giúp đạt ngưỡng |
| Phạm vi nhận lợi ích | Dòng/lượng, phí giao hoặc quà cụ thể được hưởng | Giảm sai nhà bán hoặc làm dòng quà âm tiền |
| Công thức | Giảm cố định, tỷ lệ, trần, số lần lặp, làm tròn | Cùng tên ưu đãi nhưng các bước cho tổng khác nhau |
| Kết hợp | Luật nào đi cùng, thứ tự, cách chia vai trò số lượng | Chồng hai lần trên một phần lượng không được phép |
| Tài nguyên giới hạn | Suất, ngân sách, lượt theo khách, tồn quà; thời điểm giữ và tiêu thụ | Xem trước bị hiểu thành đã giữ suất |
| Sau mua | Bảo lưu hay điều chỉnh quyền lợi khi hủy/trả; căn cứ và giới hạn hoàn | Tính lại giỏ hiện tại làm mất quyền của đơn cũ |
| Công bố | Nội dung khách cần thấy trước xác nhận; lý do bị loại được phép nêu | Khách không biết hệ thống đã thay mã mình chọn |

### 3.1. Không trộn quyền kết hợp với thứ tự tính

“L và V được kết hợp” chỉ nói chúng có thể cùng hiện diện. Cần thêm “V xét ngưỡng và tính phần được giảm sau giảm dòng L” hoặc một thứ tự khác được chủ chương trình chốt. Giảm 10% rồi trừ 100.000đ không bằng trừ 100.000đ rồi giảm 10%. Một phương án chỉ có nghĩa khi thứ tự và cơ sở tiền đã rõ.

### 3.2. Một quyền đã dùng ở đâu?

Luật “mỗi khách một lần” cần chỉ rõ lúc nào lượt được giữ, lúc nào trở thành đã dùng và sự kiện nào có thể khôi phục. Không được coi vào giỏ là đã dùng nếu chính sách chỉ tính khi đơn được nhận; cũng không để hai yêu cầu song song cùng nhìn thấy lượt còn lại rồi cùng tiêu thụ nó.

Việc trả một phần và việc hoàn tiền không mặc nhiên khôi phục lượt ưu đãi. Đây là hai vòng đời riêng. Nếu chính sách có khôi phục, phải nêu phạm vi, điều kiện, thời điểm và khả năng áp dụng cho lần mua mới.

## 4. Thiết kế chính sách giải quyết xung đột một cách tường minh

Không có một cách chọn đúng cho mọi cửa hàng. Điều quan trọng là cửa hàng chọn trước một chính sách có thể thi hành và công bố đúng mức cho khách, thay vì để thứ tự phản hồi của các dịch vụ quyết định.

### 4.1. Chọn theo thứ tự ưu tiên cố định

Cửa hàng có thể quy định giá hợp đồng hoặc chương trình đối tác được ưu tiên trước mã thông thường. Các ứng viên được lọc quyền trước, sau đó mới xét độ ưu tiên. Một luật ưu tiên cao nhưng khách không được dùng không thể thắng chỉ vì thứ tự cao.

Ưu điểm là dễ giải thích và dễ kiểm soát ngân sách. Đổi lại, phương án được chọn có thể không làm tổng phải trả thấp nhất. Giao diện phải tránh tuyên bố “ưu đãi tốt nhất” nếu thực tế chỉ đang dùng “chương trình được ưu tiên”. Nếu cho khách đổi sang phương án khác, cần bảo đảm quyền ấy thật sự tồn tại.

### 4.2. Tự chọn số phải trả thấp nhất

Cửa hàng có thể cam kết tự tìm phương án có **tổng phải trả nhỏ nhất trong tập phương án hợp lệ và đủ căn cứ**. Khi ấy phải định nghĩa phạm vi tổng: tiền hàng sau giảm, thuế cần cộng, phí giao ròng và các khoản bắt buộc khác của cùng lựa chọn mua.

Số dư ví, thẻ quà tặng hoặc tiền đã nộp không phải khoản giảm giá. Trừ các nguồn đó trước rồi gọi phần còn trả thẻ là “giá tốt nhất” sẽ làm sai phép so sánh. Hai phương án cần được so trên cùng nghĩa vụ giao dịch trước khi phân nguồn thanh toán.

Nếu chỉ tìm tốt nhất trong một nhóm chương trình được hỗ trợ, thông điệp phải nêu đúng phạm vi. Không nói đã tìm phương án tốt nhất toàn cục khi một phần phương án chưa được xét hoặc chưa thể tính phí giao.

### 4.3. Cho khách chọn giữa các phương án khác quyền lợi

Một mã giảm ngay, một quà tặng và điểm được cộng sau giao hàng không có cùng bản chất. Giá trị niêm yết của quà không đương nhiên bằng mức khách sẵn lòng trả cho quà. Điểm dự kiến cũng không phải tiền đã giảm ngay ở đơn hiện tại.

Có thể trình bày một số phương án so sánh được: tổng phải trả, quà, lượt mã bị dùng, điều kiện sau mua và hạn xác nhận. Khách chọn phương án nào thì lưu đúng lựa chọn đó. Không ép quy đổi tất cả thành một số “lợi ích” do hệ thống tự gán mà không có chính sách được chấp thuận.

### 4.4. Chính sách lai cần có thứ tự rõ

Một chính sách lai có thể giữ mã khách chủ động chọn, tìm cách kết hợp hợp lệ tốt nhất trong phạm vi mã ấy, rồi đưa phương án thay thế để khách cân nhắc. Nó khác với việc tự xóa mã đang nhập để dùng mã khác. Nếu lựa chọn chủ động của khách là ràng buộc cứng, phương án không chứa mã đó nằm ngoài tập được tự chọn.

Đặc tả nên nói rõ quy tắc khi mã chủ động không còn dùng được: thông báo, làm mới phương án và xin xác nhận tổng mới khi cần. Không để một giá trị mặc định trên giao diện đóng vai trò đồng ý thay khách.

## 5. Xây tập phương án được phép thay vì cộng dồn mọi mức giảm

Có thể mô tả quá trình tạo phương án bằng nghiệp vụ mà không cần ấn định một công nghệ triển khai. Trước hết xác định tập ứng viên đủ quyền, sau đó tạo các tổ hợp được cho phép, tính từng tổ hợp theo đúng thứ tự và loại phương án vi phạm bất biến.

### 5.1. Những ràng buộc phải kiểm cho cả tập

- Loại trừ theo nhóm, như chỉ một mã đối tác hoặc chỉ một ưu đãi cấp đơn.
- Cho phép kết hợp theo cặp nhưng vẫn giới hạn tổng số chương trình trong cả phương án.
- Một phần lượng không được nhận hai lợi ích loại trừ hoặc làm hai vai trò không được phép trùng.
- Tổng giảm của một phần hàng không vượt giá trị được phép giảm; ưu đãi dư không tự thành tiền khách được nhận.
- Ngân sách, suất, số lượt và tồn quà đáp ứng được tổng nhu cầu của phương án, không chỉ từng luật riêng.
- Ngưỡng và phí giao được tính trên lớp tiền mà chính sách quy định sau khi các bước phụ thuộc đã hoàn tất.
- Mọi thành phần có cùng phiên bản giỏ và ngữ cảnh; không ghép giá cũ với địa chỉ mới để tạo tổng thấp giả.

Một bảng chỉ đánh dấu “L đi với V”, “V đi với S”, “L đi với S” chưa chứng minh L + V + S luôn hợp lệ. Cả tập có thể bị giới hạn tối đa hai chương trình, hoặc tổng giảm làm ngưỡng S không còn đạt. Quan hệ kết hợp là điều kiện cần chứ chưa luôn là điều kiện đủ.

### 5.2. Không lựa chọn tham lam chỉ theo mức giảm riêng lẻ

Một ưu đãi giảm 140.000đ đứng riêng có thể chặn hai ưu đãi giảm 60.000đ và 100.000đ được kết hợp. Nếu lấy ứng viên có mức giảm lớn nhất trước rồi loại phần còn lại, kết quả có thể khiến khách trả nhiều hơn. Ca chính ở mục 8 minh họa chính xác chênh lệch này, có cả ảnh hưởng phí giao.

Ngược lại, không được lấy kết quả của từng chương trình khi tính riêng rồi cộng lại. Một mã phần trăm áp sau giảm dòng phải được tính lại trên cơ sở đã giảm; một mã miễn phí giao có thể mất quyền sau khi tiền hàng thấp hơn ngưỡng.

### 5.3. Bảng kết quả cần có cả phương án bị loại

Hồ sơ quyết định nên lưu hoặc tái hiện được mã phương án, các luật tham gia, số tiền theo dòng, tổng, quyền tài nguyên và lý do loại. Không cần công bố mọi thông tin ngân sách nội bộ cho khách, nhưng vận hành phải phân biệt được “không cho kết hợp”, “chưa đủ dữ kiện” và “hết suất tại điểm chấp nhận”.

Khi tập luật lớn, nhóm cần chốt giới hạn thời gian ra kết quả và cách xử lý khi chưa tính xong. Kết quả tạm thời không được gắn nhãn bảo đảm tối ưu. Có thể yêu cầu tính lại, hiển thị chưa xác định hoặc dùng một phương án chắc chắn với cách công bố phù hợp, nhưng không âm thầm biến lỗi tính thành mất quyền của khách.

## 6. Chọn thước đo so sánh, xử lý đồng hạng và giữ ổn định

### 6.1. Cùng một đối tượng mua và cùng một phạm vi tiền

Hai phương án chỉ so trực tiếp được khi cùng tập hàng, lượng, nhà bán, địa chỉ, dịch vụ giao và mức chắc chắn. Phương án giao chậm hơn hoặc đổi sang nhà bán khác không phải cùng một phương án giảm giá. Nếu đề xuất thay đổi đó hữu ích, phải tách thành lựa chọn mua khác với phần thay đổi được nêu rõ.

Một bảng so sánh tối thiểu có các cột: tiền hàng trước ưu đãi, giảm thực áp dụng, tiền hàng sau giảm, phí/thuế phải cộng, tổng phải trả, quyền ngoài tiền và trạng thái dữ kiện. Không cộng giá tham chiếu quà vào tiền giảm, không lấy một giá ước tính để thắng một giá đã đầy đủ mà bỏ nhãn khác biệt.

### 6.2. Đồng tổng không đồng nghĩa đồng quyền

Hai phương án cùng phải trả 870.000đ có thể phân bổ giảm khác nhau giữa A và B; khi trả một A, số được hoàn có thể khác. Một phương án có thể dùng mã chỉ được hưởng một lần trong đời, còn phương án kia dùng ưu đãi tự động. Cũng có thể một phương án tặng quà với nghĩa vụ trả kèm theo chính sách, còn phương án kia không có quà.

Vì vậy, “đồng hạng” cần được kiểm cả theo các thuộc tính chính sách đã chọn. Cửa hàng có thể dùng thứ tự phụ đã công bố, ưu tiên giữ mã hiếm cho khách, hoặc yêu cầu khách chọn khi khác biệt quyền lợi đáng kể. Không tự suy rằng khách luôn thích phương án có giá trị quà tham chiếu cao nhất.

### 6.3. Khóa đồng hạng phải ổn định

Nếu hai phương án tương đương theo toàn bộ tiêu chí được định nghĩa, có thể chọn bằng thứ tự ưu tiên nghiệp vụ và mã ổn định. Cùng đầu vào không được đổi phương án chỉ vì thứ tự mảng, thứ tự phản hồi hoặc cách sắp xếp dòng trên màn hình thay đổi.

Cần lưu phiên bản chính sách giải quyết đồng hạng. Khi chính sách thay đổi, áp dụng cho lần mua mới theo hiệu lực đã chốt; không dùng nó để thay kế hoạch ưu đãi của đơn đã nhận.

### 6.4. Làm tròn trước hay sau so sánh?

Cơ sở so sánh phải là tiền có thể cam kết theo đơn vị giao dịch và quy tắc làm tròn đã định. Nếu hai kết quả chính xác khác nhau ở phần không thể thu nhưng cùng một tổng được thu, chúng có thể đồng hạng về tiền. Tuy nhiên phân bổ dòng vẫn phải nhất quán và bảo toàn tổng. Không chọn một phương án từ tổng chưa làm tròn rồi thu một tổng khác mà không kiểm lại điều kiện đồng hạng.

## 7. Từ phương án xem trước tới quyền được nhận đơn

### 7.1. Gắn một phương án với đúng phiên bản giỏ

Báo giá phương án phải chỉ rõ nó được tính cho giỏ nào, phiên bản nào, địa chỉ và phương thức trả nào, theo phiên bản giá và luật nào. Khi khách đổi lượng, bỏ hàng, đổi nhà bán, đổi địa chỉ hoặc thay phương thức thanh toán, các điều kiện phụ thuộc phải được đánh giá lại.

Phản hồi của lần tính cũ không được ghi đè phương án của giỏ mới. Một tổng không đổi cũng không đủ để tái sử dụng báo giá cũ nếu quà, suất, tập dòng hưởng hoặc phân bổ tiền đã khác. Nhận diện quyết định phải đầy đủ hơn con số cuối màn hình.

### 7.2. Giá tốt không tự giữ chiếc cuối hoặc suất cuối

Tại điểm chấp nhận, cần bảo vệ đồng thời lượng hàng được nhận, quyền sử dụng chương trình và bộ tiền đã xác nhận. Nếu phương án cần một quà cuối, quà cũng là tài nguyên cần được phân xử. Không tạo đơn nhận ưu đãi rồi mới phát hiện các đơn khác đã dùng hết ngân sách của cùng suất.

Nếu không cấp được một quyền bắt buộc, kết quả không được trở thành đơn thiếu quyền nhưng vẫn báo thành công. Các giữ tạm đã tạo cho lần nhận không thành phải được kết thúc đúng chính sách, không treo tồn hoặc tiêu thụ lượt mã của yêu cầu thất bại.

### 7.3. Phương án thay thế làm đổi quyền phải được xác nhận

Nếu phương án khách xác nhận không còn nhận được, hệ thống có thể đề xuất phương án đang khả dụng. Nhưng tăng tổng, mất quà, dùng một mã khác hoặc tiêu thụ một quyền hiếm không tự được coi là khách đã đồng ý. Phải nêu thay đổi và nhận lựa chọn phù hợp trước khi chấp nhận giao dịch khác.

Đặc biệt không tự tăng số được thu chỉ vì thẻ đã có ủy quyền lớn hơn. Hạn mức cho phép xử lý tiền và sự đồng ý mua theo một tổng cụ thể là hai căn cứ khác nhau.

### 7.4. Gửi lại một yêu cầu không phải cơ hội chọn lại ưu đãi

Khi yêu cầu đặt đã có kết quả, gửi lại cùng mã và cùng nội dung phải nối về kết quả đó. Không chạy lại như một đơn mới để lấy ưu đãi hiện hành rồi tạo thêm giữ, lượt dùng hoặc khoản thu. Nếu cùng mã nhưng khác giỏ hay phương án, phải phát hiện xung đột nội dung và yêu cầu xử lý đúng luồng.

Khi kết quả lần đầu chưa rõ, cần truy trạng thái có thẩm quyền trước khi tạo ý định mới. Không yêu cầu khách bấm lại để “thử lấy mã khác” trong khi đơn trước có thể đã được nhận.

```mermaid
flowchart TD
    A["Nhận giỏ và ngữ cảnh hiện hành"] --> B["Xác minh quyền và dữ kiện"]
    B --> C{"Đủ căn cứ tính phương án?"}
    C -- "Chưa" --> D["Báo chưa xác định và yêu cầu bổ sung"]
    C -- "Đủ" --> E["Tạo các tổ hợp được phép"]
    E --> F["Tính dòng, phí và quyền của từng tổ hợp"]
    F --> G["Loại vi phạm phạm vi, ngưỡng hoặc kết hợp"]
    G --> H["Chọn theo chính sách và xử lý đồng hạng"]
    H --> I["Khách xác nhận tổng cùng quyền liên quan"]
    I --> J{"Mã yêu cầu đã có kết quả?"}
    J -- "Có, cùng nội dung" --> K["Trả kết quả cũ, không thêm tác động"]
    J -- "Chưa có" --> L{"Cấp được tồn và quyền ưu đãi?"}
    L -- "Không" --> M["Không nhận; đề xuất lại để khách xác nhận"]
    L -- "Có" --> N["Nhận đơn với phân bổ và căn cứ lịch sử"]
    N --> O["Theo dõi tiền và hoàn từng phần đúng nghĩa vụ"]
```

Nhánh mã cũ khác nội dung phải bị xử lý xung đột, không được đi vào nhánh cấp quyền mới. Sơ đồ thể hiện điểm quyết định nghiệp vụ, không mặc định một lần trả lời thành công là tiền đã được thu.

## 8. Sản phẩm mẫu: chọn phương án từ giỏ đến hoàn một phần

### 8.1. Dữ kiện và chính sách giả định

Cửa hàng Mộc có một chào bán A giá 300.000đ/chiếc và một chào bán B giá 400.000đ/chiếc, cùng nhà bán S1. Giỏ G phiên bản 7 gồm hai A và một B, tiền hàng ban đầu 1.000.000đ. Địa chỉ D thuộc vùng đã biết; phí giao chuẩn là 30.000đ. Không có khoản thuế tách riêng, khoản phí khác, số dư hoặc thẻ quà tặng trong ca chính. Hàng đủ để chấp nhận G trong nhánh thành công.

Bốn chương trình đang có hiệu lực và khách đã được xác minh quyền tham gia:

| Mã | Lợi ích và cơ sở | Quyền kết hợp | Tài nguyên và sau mua |
|---|---|---|---|
| L | Giảm 10% tiền A, tính trên 600.000đ; được giảm 60.000đ | Đi cùng V hoặc S; không đi cùng X | Không giới hạn suất trong ca mẫu |
| V | Giảm 100.000đ cho giỏ có tiền hàng sau giảm dòng từ 900.000đ; phân bổ vào A và B | Đi cùng L hoặc S; không đi cùng X | Khi nhận đơn phải cấp một suất V; nhánh thành công còn suất |
| X | Giảm 15% tiền hàng ban đầu, tối đa 140.000đ; giỏ từ 1.000.000đ | Loại trừ L và V; có thể xét cùng S nếu S còn đủ ngưỡng | Không giới hạn suất trong ca mẫu |
| S | Miễn 30.000đ phí giao nếu tiền hàng **sau mọi giảm tiền hàng** từ 900.000đ | Được kết hợp nếu ngưỡng cuối vẫn đạt | Không tự làm giảm tiền hàng của A hoặc B |

Cửa hàng chọn chính sách tự động tìm **tổng phải trả thấp nhất** trong các phương án tính được cho cùng giỏ và địa chỉ. Phí giao chỉ được giảm khi S đủ điều kiện sau khi tính xong giảm tiền hàng. Tổ hợp không chứa giảm tiền hàng vẫn được xét S. Sau khi đơn đã nhận, ca mẫu bảo lưu ưu đãi của phần giữ lại khi có trả hàng được chấp thuận; phí giao 30.000đ đã thực hiện không được hoàn trong nhánh trả một A. Đây là giả định riêng của ca, không phải quy tắc mặc định cho mọi cửa hàng.

### 8.2. Tính các phương án hoàn chỉnh

| Phương án | Tiền hàng sau giảm | Phí giao ròng | Tổng phải trả | Kết luận |
|---|---:|---:|---:|---|
| Không ưu đãi | 1.000.000đ | 30.000đ | 1.030.000đ | Đối chứng, không phải tối ưu |
| S | 1.000.000đ | 0đ | 1.000.000đ | Đủ ngưỡng S |
| L + S | 940.000đ | 0đ | 940.000đ | S còn đạt sau L |
| V + S | 900.000đ | 0đ | 900.000đ | Dấu bằng 900.000đ được hưởng S |
| X | 860.000đ | 30.000đ | 890.000đ | S không đạt sau X |
| L + V | 840.000đ | 30.000đ | **870.000đ** | Phương án thắng theo chính sách |
| L + V + S | 840.000đ | Không được miễn | Không phải tổ hợp hợp lệ | Ngưỡng S không còn đạt |
| L + X hoặc V + X | Không tính thành ưu đãi được nhận | — | — | Bị loại do quyền kết hợp |

Các phương án không có S nhưng có cùng giảm tiền hàng như L hoặc V vẫn có thể tính, song tốn thêm 30.000đ mà không thêm quyền nào trong ca này. Chúng bị phương án tương ứng có S vượt trội nên không cần đưa vào danh sách ngắn cho khách.

X có mức giảm riêng 140.000đ, lớn hơn L riêng 60.000đ hoặc V riêng 100.000đ. Nhưng chọn X trước theo cách tham lam cho tổng 890.000đ, cao hơn 20.000đ so với L + V. Mặt khác, cộng thêm miễn phí giao vào L + V để báo 840.000đ lại sai, vì S được xét trên tiền hàng cuối 840.000đ, dưới ngưỡng 900.000đ.

### 8.3. Lưu tiền của phương án thắng tới từng chiếc

L giảm A từ 600.000đ xuống 540.000đ; B còn 400.000đ. Tổng làm cơ sở cho V là 940.000đ, nên V đủ ngưỡng. Phân bổ 100.000đ của V theo tỷ trọng tiền hàng sau L:

- A: 100.000 × 540.000 / 940.000 = 57.446,8085…đ, nhận 57.447đ.
- B: 100.000 × 400.000 / 940.000 = 42.553,1914…đ, nhận 42.553đ.

Ca mẫu dùng phần nguyên rồi chia đồng dư cho phần có phần lẻ lớn hơn; khóa ổn định xử lý khi bằng phần lẻ. Tổng phân bổ V đúng 100.000đ. Phân bổ hai chiếc A tiếp theo bằng suất tiền ổn định A-1 và A-2, không theo vị trí hiển thị.

| Thành phần | A, hai chiếc | B, một chiếc | Tổng |
|---|---:|---:|---:|
| Tiền hàng ban đầu | 600.000đ | 400.000đ | 1.000.000đ |
| Giảm L | 60.000đ | 0đ | 60.000đ |
| Cơ sở sau L | 540.000đ | 400.000đ | 940.000đ |
| Giảm V phân bổ | 57.447đ | 42.553đ | 100.000đ |
| Thực trả tiền hàng | 482.553đ | 357.447đ | 840.000đ |

A-1 nhận 28.723đ giảm V trên cơ sở 270.000đ nên thực trả 241.277đ. A-2 nhận 28.724đ giảm V nên thực trả 241.276đ. Chọn suất nào nhận đồng dư phải được định nghĩa và lưu; một lựa chọn khác cũng có thể hợp lệ nếu nhất quán, nhưng không được đổi sau nhận đơn. Tổng hai suất bằng 482.553đ. Phí giao 30.000đ được lưu là thành phần riêng, đưa tổng nghĩa vụ của O1 lên 870.000đ.

### 8.4. Chấp nhận, gửi lại và trả một phần

Khách xác nhận phương án L + V của G phiên bản 7 với tổng 870.000đ. Yêu cầu R1 được chấp nhận thành đơn O1 sau khi cấp đủ hàng và một suất V. Hệ thống lưu L, V, phiên bản chính sách chọn, bộ dữ kiện, phân bổ dòng/lượng và thời điểm cam kết. Sau đó bên thanh toán xác nhận thu thành công đúng 870.000đ.

R1 cùng nội dung được gửi lại hai lần: cả hai lần nối về O1, không sinh thêm đơn, không giữ thêm hai A, không tiêu thụ thêm suất V và không thu thêm tiền. Nếu khách đổi sang ba A nhưng dùng R1, kết quả phải là xung đột nội dung, không ghép lượng tăng vào đơn cũ.

Sau giao đủ, khách trả A-1 và việc trả được chấp thuận theo chính sách mẫu. Nghĩa vụ hoàn tiền hàng là **241.277đ**, không phải giá niêm yết 300.000đ, giá sau L 270.000đ hoặc một nửa làm tròn độc lập của 482.553đ. Không chạy lại ngưỡng V trên phần hàng còn giữ để truy thu giảm giá. Phí giao đã thực hiện không hoàn theo giả định.

Khi mới lập RF1, trạng thái là phải hoàn hoặc đang xử lý, chưa phải đã hoàn. Sau xác nhận thành công RF1 mới ghi đã hoàn 241.277đ. Kết quả thành công gửi lại không tăng hoàn lũy kế. Phần tiền còn giữ là:

- A-2: 241.276đ.
- B: 357.447đ.
- Phí giao: 30.000đ.
- Tổng còn giữ: **628.723đ**.

Đối chiếu: 241.277 + 628.723 = 870.000đ. Việc trả A-1 không tự tạo một suất V mới cho lần mua khác, vì ca này chưa quy định khôi phục lượt.

### 8.5. Nhánh độc lập: suất V cuối bị người khác nhận trước

Nhánh này thay cho nhánh chấp nhận O1, không cộng dồn với khoản thu hoặc hoàn ở trên. G vẫn được xem trước L + V = 870.000đ, nhưng một khách khác nhận suất V cuối trước điểm chấp nhận của R1. R1 không thể được nhận với V.

Nếu X vẫn đủ quyền, phương án khả dụng tốt nhất còn lại trong bộ mẫu là X = 890.000đ. Phải cho khách thấy tổng tăng 20.000đ và phương án ưu đãi đã đổi. Chỉ tạo giao dịch khác sau khi khách xác nhận phù hợp; không âm thầm thu 890.000đ dựa trên sự đồng ý 870.000đ. Nếu yêu cầu cũ đã có kết quả thất bại xác định, lần xác nhận phương án mới phải có nhận diện ý định và phiên bản mới theo hợp đồng chống lặp. Nếu kết quả cũ chưa rõ, phải làm rõ trước, không mở thêm đơn cạnh tranh.

### 8.6. Vì sao cần những quyết định trên?

Thứ nhất, so tổng đầy đủ tránh chọn mã có mức giảm quảng bá lớn nhưng làm mất miễn phí giao. Thứ hai, lưu phân bổ lịch sử giúp trả một chiếc mà không viết lại quyền của phần còn giữ. Thứ ba, cấp quyền ở điểm nhận đơn xử lý được cuộc đua suất cuối mà không hứa quá sớm. Thứ tư, tách lựa chọn phương án mới khỏi gửi lại cùng yêu cầu tránh biến một thao tác khôi phục kết nối thành giao dịch và khoản thu khác.

### 8.7. Sản phẩm bàn giao: hợp đồng chuyển trạng thái của G

Bảng dưới nối các phép tính với kết quả được phép ghi nhận. Mỗi hàng giữ cùng dữ kiện ở mục 8; PA-04 là nhánh độc lập thay PA-02, không phải một bước xảy ra sau đơn O1.

| Quy tắc | Cho trước | Khi | Kết quả và bằng chứng nghiệm thu |
|---|---|---|---|
| PA-01 — Chọn | G v7, địa chỉ D, đủ quyền L/V/X/S, đủ dữ kiện phí | Tính tập phương án theo chính sách tối thiểu nghĩa vụ | Bảng so sánh có L + V = 870.000đ thắng X = 890.000đ; L + V + S bị loại vì ngưỡng S; lưu phiên bản chính sách và lý do loại |
| PA-02 — Nhận | Khách xác nhận đúng L + V, G v7 và 870.000đ | R1 được phân xử với tồn và suất V còn đủ | Chỉ một O1; hai A và một B cùng một suất V được cấp; lưu phân bổ A-1 241.277đ, A-2 241.276đ, B 357.447đ và phí 30.000đ; thu tiền theo O1, chưa coi yêu cầu thu là đã thu |
| PA-03 — Gửi lại | R1 đã liên kết O1 | Nhận R1 cùng nội dung hoặc R1 đổi lượng/phương án | Cùng nội dung nối O1 và trạng thái thực hiện của nó, không cấp/thu thêm; khác nội dung trả xung đột, không chọn lại chương trình dưới mã cũ |
| PA-04 — Mất suất | Nhánh độc lập, V đã hết trước chấp nhận và R1 chưa có đơn | Đánh giá lại các phương án | Không nhận L + V thiếu suất; X 890.000đ chỉ là đề xuất tăng 20.000đ. Kết thúc giữ tạm không thành theo chính sách; chờ xác nhận mới, không tự tăng thu |
| PA-05 — Trả một chiếc | O1 đã thu và giao đủ; A-1 được chấp thuận trả, chưa có hoàn | Lập RF1 | Một nghĩa vụ 241.277đ gắn A-1; không chạy lại ngưỡng V, không hoàn phí; phần giữ 628.723đ, tổng đối chiếu 870.000đ |
| PA-06 — Kết quả tiền | RF1 có tham chiếu đang xử lý | Nhận thành công rồi nhận lại cùng kết quả | Chỉ ghi đã hoàn khi có bằng chứng; lũy kế vẫn 241.277đ. Timeout trước đó không giải phóng quyền đang xử lý để phát một khoản hoàn độc lập |

Bộ giao gồm bảng chương trình ở mục 8.1, mọi phương án và lý do loại ở 8.2, phân bổ ở 8.3 và bảng PA-01–PA-06 này. Nhóm kiểm thử có thể dùng cùng dữ liệu để đối chiếu kết quả xem trước, cam kết tồn/suất, tổng được thu và tiền lịch sử của phần trả, thay vì chỉ kiểm một ảnh chụp tổng giỏ.

## 9. Các nhánh khó: chưa rõ dữ kiện, đồng tổng và hậu quả sau mua

### 9.1. Chưa biết phí giao thì chưa biết tổng nào nhỏ nhất

Một phương án giảm tiền hàng nhiều hơn có thể mất quyền miễn phí giao. Nếu địa chỉ chưa được nhập, chỉ có thể so phần tiền hàng đã biết hoặc trình bày tổng ước tính với phạm vi rõ. Không kết luận chắc chắn “phương án tốt nhất cho tổng thanh toán” nếu chưa đủ dữ kiện cho thành phần làm đổi thứ tự.

Khi có địa chỉ, đánh giá lại các phương án bị ảnh hưởng và cho khách xác nhận bộ tiền đầy đủ. Không giữ phương án cũ chỉ vì khách đã thấy nó trên trang sản phẩm.

### 9.2. Các điều kiện tương thích có thể thay đổi trong lúc tính

Giá nguồn đổi, phiên bản vùng đổi hoặc một chương trình bị dừng có thể làm kết quả của các nhánh không còn cùng căn cứ. Phải chọn một ngữ cảnh nhất quán hoặc yêu cầu tính lại trước xác nhận. Không lấy giảm L từ lần trước, V từ lần sau và phí S từ một lần địa chỉ khác để tạo ra phương án chưa từng thật sự tồn tại.

### 9.3. Tổng thấp hơn nhưng quà khác không luôn là thay thế tương đương

Giả sử một phương án giảm thêm 10.000đ nhưng mất quà khách đã chọn; không thể gọi đó là cải thiện tương đương nếu quyền lựa chọn quà là một phần cam kết. Cần chốt có cho khách ưu tiên giữ quà không, phạm vi tự chọn của hệ thống là gì và thông tin nào cần xác nhận lại.

Tương tự, một phương án làm mất quyền mã mới của lần mua sau hoặc dùng điểm có hạn khác có thể cần lựa chọn của khách. Không đổi thứ tự mục tiêu giữa các lần tính mà không công bố.

### 9.4. Chương trình mới tốt hơn không sửa đơn cũ

Sau khi O1 đã được nhận, một mã mới giảm sâu hơn không tự thay kế hoạch L + V hoặc phân bổ của O1. Nếu cửa hàng có chính sách bảo vệ giá hoặc bù ưu đãi, đó là nghiệp vụ điều chỉnh riêng, có phạm vi, thẩm quyền và giới hạn tiền rõ. Không lấy nó làm lý do ghi đè dữ liệu gốc.

Khi có đồng thời bù chênh và trả hàng, cần điều phối cùng quyền tiền của dòng/lượng để không hoàn vượt khoản đã thu. Nghĩa vụ đang xử lý cũng phải được tính khi xác định phần còn có thể hoàn; timeout không đồng nghĩa quyền ấy chưa được dùng.

## 10. Bảng quyết định và tiêu chí nghiệm thu có thể kiểm chứng

### 10.1. Bảng phân xử rút gọn

| Mã | Điều kiện | Kết quả phải có |
|---|---|---|
| D01 | Một luật không đủ quyền khách/kênh/vùng | Loại khỏi tập ứng viên; không dùng ưu tiên cao để vượt quyền |
| D02 | Quyền bắt buộc chưa xác minh được | Đánh dấu chưa xác định, không khẳng định khách không đạt |
| D03 | Từng luật riêng đủ quyền nhưng cả tổ hợp vi phạm kết hợp | Loại tổ hợp, lưu lý do; không cộng lợi ích riêng lẻ |
| D04 | Giảm trước làm ngưỡng bước sau mất quyền | Tính lại bước sau theo cơ sở đã định, không giữ số cũ |
| D05 | Chính sách chọn ưu tiên cố định | Chọn theo ưu tiên trong tập hợp lệ; nhãn không hứa tối ưu tiền |
| D06 | Chính sách chọn tổng thấp nhất, đầy đủ dữ kiện | So toàn bộ nghĩa vụ cùng phạm vi, xử lý đồng hạng ổn định |
| D07 | Khách chủ động giữ một mã như ràng buộc | Chỉ tự tối ưu trong tập giữ mã; phương án thay mã là đề xuất riêng |
| D08 | Tổng bằng nhau nhưng quyền khác có ý nghĩa | Áp chính sách đồng hạng được chốt hoặc cho khách chọn |
| D09 | Giỏ/ngữ cảnh đổi, phản hồi cũ tới muộn | Không ghi đè phương án hiện hành; tính lại phần phụ thuộc |
| D10 | Điểm chấp nhận không cấp được suất/tồn | Không nhận phương án thiếu quyền; giải thích và đề xuất lại |
| D11 | Cùng mã yêu cầu và cùng nội dung đã có kết quả | Nối kết quả cũ, không thêm đơn/giữ/lượt/thu |
| D12 | Trả một phần sau mua hoặc kết quả hoàn lặp | Dùng phân bổ lịch sử và cùng nghĩa vụ, không chọn lại mã như giỏ mới |

### 10.2. Bộ tiêu chí nghiệm thu trọng tâm

1. **Lọc quyền trước ưu tiên:** Cho một chương trình ưu tiên cao nhưng khách không đủ quyền. Khi tính phương án, chương trình không được thắng và số tiền khách xác nhận không chứa lợi ích của nó.
2. **Không đạt khác chưa xác định:** Cho nguồn nhóm khách tạm chưa trả được kết quả. Hệ thống không ghi “không phải thành viên” như một kết luận đã xác minh và không tự nhận đơn với quyền chưa rõ.
3. **Tổ hợp toàn cục:** Cho ba luật tương thích theo cặp nhưng cấu hình chỉ cho tối đa hai luật. Khi tạo phương án, không có phương án cả ba được chấp nhận.
4. **Không dùng lượng hai lần:** Cho một chiếc thuộc hai vai trò loại trừ trong một tổ hợp. Khi phân vai, chiếc ấy không đồng thời tạo hai quyền lợi không được phép; có bằng chứng lượng được gán.
5. **Đúng thứ tự:** Với L và V của ca G, V xét ngưỡng trên 940.000đ, không phải tổng sau V 840.000đ; phân bổ thực tế bằng đúng bảng mục 8.3.
6. **Phí giao ở đúng cơ sở:** G dùng L + V có tiền hàng 840.000đ nên không nhận S; tổng là 870.000đ, không phải 840.000đ.
7. **Không chọn tham lam:** Với các ứng viên ca G và đủ suất, kết quả tự chọn là L + V = 870.000đ, không phải X = 890.000đ.
8. **Đúng dấu bằng:** Với V đơn lẻ, tiền hàng cuối đúng 900.000đ nên S được áp dụng; tổng V + S là 900.000đ.
9. **Không coi nguồn trả là giảm:** Cho cùng một phương án và khách dùng thêm số dư. Tổng nghĩa vụ không đổi; chỉ số còn cần thanh toán bằng nguồn khác thay đổi, không làm phương án được gọi là giảm sâu hơn.
10. **Đồng hạng có căn cứ:** Cho hai phương án đồng tiền và đồng quyền theo chính sách. Hoán vị thứ tự ứng viên hoặc dòng hiển thị không làm thay đổi phương án thắng.
11. **Khác quyền không bị giấu:** Cho hai phương án đồng tổng nhưng khác quà hoặc lượt mã hiếm. Thông tin so sánh và cách chọn tuân đúng hợp đồng, không tự bỏ quyền khách đã chọn.
12. **Thiếu địa chỉ không hứa tổng tối ưu:** Khi chưa tính được phí giao, giao diện nêu phạm vi tiền đã biết; sau nhập địa chỉ, bộ tiền được làm mới trước xác nhận.
13. **Phản hồi cũ:** Cho giỏ phiên bản 8 đã đổi số lượng. Phản hồi phương án của phiên bản 7 đến sau không ghi đè phương án hoặc nút xác nhận của phiên bản 8.
14. **Tranh tài nguyên cuối:** Hai khách cùng xác nhận phương án cần một suất V cuối hoặc một quà cuối. Tối đa lượng tài nguyên thực có được cấp; bên không được cấp không có đơn báo thành công với quyền thiếu.
15. **Không đổi giao dịch âm thầm:** Nhánh mất suất V của G chỉ đề xuất X 890.000đ. Không thu tăng 20.000đ hoặc tự nhận X khi khách mới xác nhận L + V 870.000đ.
16. **Gửi lại và xung đột:** R1 cùng nội dung trả về O1 không tăng đơn, giữ, lượt hoặc tiền; R1 với số lượng hay phương án khác bị nhận diện xung đột, không tạo tác động mới.
17. **Hoàn đúng chiếc:** O1 đã thu/giao đủ, A-1 được chấp thuận trả. Nghĩa vụ RF1 là 241.277đ; giữ lại 628.723đ gồm phí, không chạy lại ngưỡng V để thu hồi ưu đãi.
18. **Kết quả hoàn và chính sách mới:** Khi RF1 chưa rõ kết quả rồi nhận thành công lặp, lũy kế chỉ tăng một lần 241.277đ. Việc luật hoặc chính sách chọn thay đổi sau nhận O1 không sửa căn cứ tiền lịch sử của RF1.

## Lỗi thường gặp và cách sửa

| Nhầm lẫn | Hậu quả | Hướng sửa |
|---|---|---|
| Mọi chương trình riêng lẻ hợp lệ đều cộng được | Khách hưởng tổ hợp bị cấm hoặc vượt số chương trình cho phép | Xác minh cả tổ hợp và phân vai lượng |
| Cứ chọn mức giảm tuyệt đối lớn nhất trước | Bỏ lỡ tổ hợp có tổng phải trả thấp hơn | So các phương án hoàn chỉnh theo chính sách |
| Chọn tổng giảm hàng lớn nhất là tối ưu tổng thanh toán | Mất miễn phí giao khiến tổng cao hơn | So nghĩa vụ đầy đủ cùng ngữ cảnh |
| Dùng giá tham chiếu quà như tiền giảm ngay | Thổi phồng lợi ích và làm sai quyền hoàn | Tách tiền giảm, quà, điểm và nguồn thanh toán |
| Tương thích theo cặp là đủ cho cả tập | Vượt trần chung hoặc dùng một phần lượng hai lần | Thêm ràng buộc toàn phương án |
| “Kết hợp được” đã đủ để viết công thức | Hai nhóm chọn thứ tự khác và tính tiền khác | Chốt cơ sở, thứ tự và phân bổ |
| Lấy giảm của từng luật tính riêng rồi cộng | Áp sai ngưỡng và tỷ lệ sau giảm trước | Tính lại mỗi phương án như một chuỗi nhất quán |
| Đồng tổng thì có thể thay mã tùy ý | Dùng quyền hiếm hoặc đổi tiền hoàn của từng dòng | So quyền phụ, có chính sách đồng hạng và xác nhận phù hợp |
| Bỏ mã khách nhập để dùng mã khác mà không báo | Thay lựa chọn và hậu quả sau mua của khách | Chốt ràng buộc chủ động và nêu phương án thay thế |
| Xem trước đồng nghĩa đã giữ suất | Hai đơn cùng tiêu thụ suất cuối | Cấp quyền ở điểm chấp nhận, tách trạng thái xem trước |
| Gửi lại thì chạy chọn ưu đãi như một đơn mới | Nhân đôi đơn, giữ, lượt và khoản thu | Nối kết quả theo ý định/nội dung và làm rõ kết quả chưa biết |
| Trả hàng thì chọn lại mã tốt nhất hôm nay | Hoàn sai thực trả hoặc thu hồi quyền ngoài chính sách | Dùng phân bổ gốc, nghĩa vụ và hoàn lũy kế của đúng dòng/lượng |

## Bài thực hành

Mỗi bài dưới đây có dữ kiện riêng. Không dùng lượng, suất, tiền thu hoặc khoản hoàn của ca G để cộng vào các bài độc lập.

### Bài 1. Chọn tổng thấp nhất khi phí giao đổi theo kết quả giảm

Giỏ H có một C giá 500.000đ và một D giá 300.000đ, cùng nhà bán; phí giao chuẩn 40.000đ. Không có thuế tách riêng hay nguồn tiền khác. Khách đủ quyền, hàng và suất đều đủ. Chương trình U giảm cố định 80.000đ toàn giỏ, W giảm 12% toàn giỏ và không có trần trong bài này; U và W loại trừ nhau. Chương trình F miễn toàn bộ phí giao nếu tiền hàng sau giảm từ 720.000đ, được đi cùng U hoặc W khi ngưỡng còn đạt. Hệ thống tự chọn tổng phải trả thấp nhất.

1. Tính tổng của U + F và của W sau khi xét đúng ngưỡng F.
2. Phương án nào thắng, và vì sao không thể chỉ so mức giảm tiền hàng?
3. Nếu nguồn tính vùng giao chưa có kết quả, trước khi có đủ dữ kiện hệ thống được kết luận chắc điều gì và chưa được kết luận điều gì?

<details>
<summary>Tự đối chiếu bài 1</summary>

1. U giảm 80.000đ, tiền hàng còn 720.000đ. Dấu bằng được hưởng F, phí ròng 0đ, tổng **720.000đ**. W giảm 96.000đ, tiền hàng còn 704.000đ, dưới ngưỡng F nên phí 40.000đ; tổng **744.000đ**.
2. U + F thắng dù giảm tiền hàng ít hơn 16.000đ. Tổng phải trả thấp hơn W 24.000đ nhờ đủ ngưỡng miễn phí giao. Không được cho W hưởng F dựa trên tổng trước giảm 800.000đ.
3. Có thể tính phần tiền hàng U = 720.000đ và W = 704.000đ theo dữ kiện đã biết. Nếu phí/quyền F phụ thuộc vùng chưa rõ, chưa được bảo đảm tổng cuối hoặc tuyên bố phương án tối ưu tổng thanh toán. Cần bổ sung ngữ cảnh, tính lại và xác nhận trước nhận đơn; trạng thái thiếu dữ kiện không phải phí bằng 0đ.

</details>

### Bài 2. Đồng tổng, khác phân bổ và khác quyền dùng mã

Giỏ J có hai E giá 200.000đ/chiếc và một F giá 600.000đ, không thu phí hay thuế tách riêng. Hai phương án đều đủ quyền và loại trừ nhau:

- A: giảm cố định 100.000đ toàn giỏ, phân bổ theo tiền hàng gốc; dùng một mã chỉ được hưởng một lần, không khôi phục trong chính sách mẫu.
- B: giảm 25% trên riêng dòng hai E, không dùng mã hiếm; F không được giảm.

Cả hai đã được tính đúng và đều cho tổng 900.000đ. Chính sách cửa hàng cho khách chọn khi đồng tổng nhưng khác quyền. Sau nhận đơn và thu đủ, trả một E được chấp thuận; ưu đãi của phần giữ lại được bảo lưu. Chưa có khoản hoàn nào.

1. Xác định tiền thực trả của một E theo mỗi phương án.
2. Cần cho khách thấy những khác biệt nào trước chọn? Có được mặc định A là tốt hơn vì giảm toàn giỏ không?
3. Nếu khách đã chọn B và một E được trả, nghĩa vụ hoàn là bao nhiêu? Có được chạy lại phương án A lúc hoàn không?

<details>
<summary>Tự đối chiếu bài 2</summary>

1. A phân bổ 40.000đ giảm vào dòng E trị giá 400.000đ và 60.000đ vào F. Hai E thực trả 360.000đ, mỗi E **180.000đ**; F 540.000đ. B giảm 100.000đ riêng E, hai E thực trả 300.000đ, mỗi E **150.000đ**; F 600.000đ.
2. Cần nêu tổng đều 900.000đ, dòng hưởng và phân bổ khác nhau, quyền dùng mã một lần của A và chính sách trả từng phần. Không được tự mặc định A tốt hơn. Cửa hàng đã chọn chính sách cho khách quyết định ở loại đồng hạng này, nên phải lưu lựa chọn thực sự của khách.
3. Với B, một E được chấp thuận trả tạo nghĩa vụ hoàn **150.000đ**; phần giữ lại 750.000đ. Không chọn A để hoàn 180.000đ, cũng không lấy giá gốc 200.000đ. Kết quả hoàn chỉ được ghi thành công khi có bằng chứng tiền, và lặp kết quả không hoàn thêm.

</details>

### Bài 3. Suất cuối, gửi lại và quyền tiền của đơn được nhận

Giỏ K gồm hai M giá 300.000đ/chiếc và một N giá 400.000đ, không có phí hoặc thuế tách riêng. Phương án P giảm 100.000đ toàn giỏ, phương án Q giảm 8% toàn giỏ; hai phương án loại trừ nhau. P còn một suất khi xem trước, Q đủ tài nguyên. Mọi khách trong bài đã đủ quyền tham gia. P phân bổ theo giá trị gốc: giảm M 60.000đ, N 40.000đ; mỗi M thực trả 270.000đ. Chính sách sau mua bảo lưu ưu đãi của phần giữ lại.

Hai khách K1 và K2 đồng thời xác nhận P với tổng 900.000đ; tồn chỉ đủ để nhận trọn một giỏ K, không cho nhận một phần. Hệ thống quyết định K1 được cấp đủ tồn và suất P, tạo O-K1 từ yêu cầu RK1; K2 không được cấp. Bên thanh toán xác nhận O-K1 đã thu 900.000đ. K1 gửi lại RK1 cùng nội dung, rồi gửi RK1 với lượng M tăng thành ba. Sau giao đủ, một M của O-K1 được chấp thuận trả. Khoản hoàn RF-K1 chưa rõ kết quả, sau đó nhận xác nhận thành công hai lần.

1. Tổng của Q là bao nhiêu? K2 có được tự chuyển sang Q chỉ vì Q vẫn là một ưu đãi hợp lệ không?
2. Kết quả của hai lần gửi lại RK1 phải thế nào?
3. Nghĩa vụ và lũy kế hoàn RF-K1 là bao nhiêu, phần tiền giữ lại là bao nhiêu?
4. Nếu cửa hàng có hàng bổ sung sau đó, cần làm gì trước khi K2 mua theo Q? Có được dùng phản hồi thất bại cũ như đồng ý mua tổng mới không?

<details>
<summary>Tự đối chiếu bài 3</summary>

1. Q giảm 80.000đ trên 1.000.000đ, tổng **920.000đ**. K2 không được tự chuyển: vừa chưa có tồn đủ, vừa mới xác nhận P 900.000đ chứ chưa đồng ý Q tăng 20.000đ. Không nhận đơn thiếu tồn hoặc thiếu suất và không thu cho yêu cầu thua.
2. RK1 cùng nội dung nối về O-K1, không thêm đơn, tồn giữ, lượt P hoặc tiền. RK1 với ba M xung đột nội dung; không tăng đơn cũ và không nhận giao dịch mới dưới mã RK1.
3. Một M có thực trả lịch sử 270.000đ, nên RF-K1 là **270.000đ**. Khi chưa rõ chỉ theo dõi một nghĩa vụ và cùng tham chiếu, không tạo hoàn mới. Sau hai xác nhận thành công cùng khoản, lũy kế vẫn 270.000đ. Tiền còn giữ là M còn lại 270.000đ + N 360.000đ = **630.000đ**; 270.000 + 630.000 = 900.000đ.
4. Cần đánh giá lại tồn, giá, quyền Q và ngữ cảnh hiện hành, trình bày Q 920.000đ hoặc tổng mới thực sự, nhận xác nhận phù hợp rồi dùng nhận diện ý định/phiên bản mới theo hợp đồng. Nếu yêu cầu cũ chưa rõ kết quả phải làm rõ trước; ở dữ kiện bài này thất bại đã xác định. Phản hồi thất bại cũ không phải đồng ý mua tổng mới.

</details>

### Bài 4. Thiết kế lựa chọn khi mã chủ động và tổng thấp nhất xung đột

Bài độc lập: giỏ Z v1 có hai R giá 200.000đ/chiếc của S1 và một T giá 600.000đ của S2. Không có thuế tách riêng, phí khác hoặc nguồn trả tiền ngoài thẻ. Phí giao chung 30.000đ; được miễn nếu tiền hàng sau mọi giảm từ 920.000đ. Mã K giảm 90.000đ riêng hàng S1 khi tiền S1 trước giảm từ 400.000đ. Ưu đãi A tự động giảm 8% tiền hàng cả giỏ, không trần. K và A loại trừ nhau, mỗi phương án được xét miễn phí giao theo cùng ngưỡng. Các nguồn quyền, hàng và suất ban đầu đều đủ; phân bổ A theo tiền gốc. Sau mua bảo lưu ưu đãi phần giữ và hoàn tiền hàng đúng phân bổ, không chọn lại mã. Chính sách cửa hàng coi mã khách chủ động giữ là ràng buộc cứng; phương án bỏ mã chỉ được đề xuất, không tự áp.

Khách đã chủ động giữ K. Hãy bàn giao bảng phương án và kết quả cho năm yêu cầu sau:

1. Tính tiền hàng, phí và tổng của K, A; xác định phương án được tự áp theo lựa chọn hiện tại và thông tin cần nêu nếu đề xuất phương án kia.
2. Nhánh thành công độc lập: khách đồng ý bỏ K, chọn A cho Z v1, yêu cầu RZ được nhận thành OZ và đã thu/giao đủ. Tính phân bổ A xuống R và T; một R được chấp thuận trả thì nghĩa vụ hoàn và phần giữ là bao nhiêu?
3. Với OZ ở câu 2, nhận lại RZ cùng nội dung rồi nhận lại RZ đổi sang K. Nêu kết quả và các tác động không được lặp.
4. Nhánh trước chấp nhận độc lập: Z v2 chỉ còn một R và một T. Tính lại quyền K, tổng A; phản hồi v1 920.000đ đến sau có được dùng để chốt v2 không?
5. Nhánh khác với Z v1: A mất suất tại điểm nhận trong khi khách đã xác nhận A, kết quả nhận cũ chưa rõ. Có được lập ngay đơn K bằng mã mới và thu 940.000đ không? Viết đường xử lý tối thiểu.

<details>
<summary>Tự đối chiếu bài 4</summary>

1. K giảm 90.000đ trên S1: tiền R còn 310.000đ, T 600.000đ, tiền hàng 910.000đ; chưa đạt 920.000đ nên phí 30.000đ, tổng **940.000đ**. A giảm 80.000đ, tiền hàng **920.000đ** đúng ngưỡng miễn phí, tổng **920.000đ**. Tuy A ít hơn 20.000đ nghĩa vụ, chính sách hiện tại chỉ cho tự chọn trong tập giữ K nên không tự bỏ K. Đề xuất phải nêu bỏ mã K, thay tập hưởng và phân bổ, phí chuyển từ 30.000đ sang 0đ, tổng giảm 20.000đ; nhận lựa chọn mới trước cam kết.
2. A giảm R 32.000đ và T 48.000đ. Dòng hai R thực trả 368.000đ, mỗi R **184.000đ**; T **552.000đ**, phí 0đ. Một R được chấp thuận trả tạo nghĩa vụ **184.000đ**, còn giữ **736.000đ** = R 184.000đ + T 552.000đ; 184.000 + 736.000 = 920.000đ. Không xét lại ngưỡng miễn phí theo giỏ còn lại và không dùng phân bổ K để hoàn. Chỉ ghi hoàn thành công sau bằng chứng tiền.
3. RZ cùng nội dung nối OZ, không thêm đơn, giữ, suất hoặc khoản thu. RZ đổi sang K là xung đột nội dung/phương án; không viết lại OZ và không tạo một lần nhận khác. Khoản hoàn có nghĩa vụ và tham chiếu riêng, kết quả lặp cũng không tăng lũy kế.
4. S1 chỉ còn 200.000đ, K không đạt ngưỡng 400.000đ. Tổng gốc v2 là 800.000đ; A giảm 64.000đ, hàng còn 736.000đ, dưới ngưỡng phí nên cộng 30.000đ, tổng **766.000đ**. Phản hồi 920.000đ thuộc v1 không được ghi đè v2 hoặc trở thành tổng xác nhận cho v2. Phải đánh giá trong ngữ cảnh v2 và trình bày bộ tiền/phương án hiện hành.
5. Không. Trước hết truy kết quả nhận cũ theo cùng ý định để biết đã có đơn hay chưa, tránh hai giao dịch. Nếu đã nhận thì nối đơn đó; nếu thất bại xác định vì thiếu quyền thì kết thúc giữ tạm không thành, tính lại phương án đủ tồn/quyền, đề xuất K 940.000đ với thay đổi so A và chờ xác nhận mới. Chỉ khi hợp đồng cho phép cùng ý định đã kết thúc và khách xác nhận phương án khác mới dùng nhận diện mới; không coi timeout hoặc sự đồng ý A 920.000đ là quyền thu K 940.000đ.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một luật đủ điều kiện riêng lẻ chưa chắc thuộc phương án được phép?
2. “Ưu tiên cao nhất” khác “tổng phải trả thấp nhất” ở điểm nào, và nhãn giao diện cần phản ánh gì?
3. Tại sao không thể dùng số dư trả tiền hoặc giá tham chiếu quà để xác định phương án giảm sâu nhất?
4. Điều gì xảy ra khi các luật tương thích theo cặp nhưng cả tập vượt một ràng buộc chung?
5. Vì sao hai phương án đồng tổng vẫn có thể cần khách chọn hoặc xác nhận lại?
6. Chương trình hôm nay tốt hơn có làm đổi nghĩa vụ hoàn của một chiếc trong đơn đã nhận không?

<details>
<summary>Đáp án câu hỏi tự kiểm tra</summary>

1. Luật riêng chỉ chứng minh quyền của chính nó. Tổ hợp còn phải thỏa quyền kết hợp, số lượng không trùng vai, thứ tự tính và giới hạn chung; ở điểm nhận cần thêm tài nguyên có thể cấp, nên không cộng mọi kết quả riêng.
2. Ưu tiên cố định tối ưu theo thứ tự nghiệp vụ đã chọn, có thể trả nhiều tiền hơn. Tổng thấp nhất so nghĩa vụ đầy đủ cùng phạm vi trong tập hợp lệ; giao diện phải nói đúng chính sách và phạm vi đã xét, không gọi ưu tiên là bảo đảm rẻ nhất.
3. Số dư là nguồn dùng để thanh toán nghĩa vụ chứ không làm giảm nghĩa vụ; giá quà là giá so sánh, không phải tiền giảm hiện tại. Cộng/trừ chúng vào mức giảm sẽ làm so sai bản chất và có thể sai quyền hoàn nguồn.
4. Cả tập bị loại dù từng cặp không xung đột. Ví dụ trần hai chương trình hoặc một lượng không được sử dụng hai vai phải được kiểm trên toàn phương án; bảng tương thích cặp không đủ chứng minh hợp lệ.
5. Phân bổ dòng, quà, lượt mã hiếm hoặc điều kiện sau mua có thể khác. Phải dùng quy tắc đồng hạng đã định hoặc để khách quyết định khi quyền khác có ý nghĩa; cùng tổng không cấp quyền tự thay mã.
6. Không. Nghĩa vụ hoàn bám dòng/lượng và phân bổ đã chấp nhận, trừ các điều chỉnh sau mua có căn cứ riêng. Chọn lại mã hiện tại có thể hoàn vượt thực trả hoặc thu hồi ưu đãi ngoài chính sách; các nghĩa vụ đang chờ cũng cần được điều phối.

</details>

## Checklist nghiệm thu

- [ ] Mỗi luật có phạm vi góp điều kiện, nhận lợi ích, phân bổ và lượng được dùng cho từng vai.
- [ ] Chính sách chọn nêu rõ ưu tiên, tối thiểu nghĩa vụ hay quyền chọn của khách; nhãn không hứa vượt phạm vi thực tính.
- [ ] Ma trận kết hợp đi kèm giới hạn cả tập; có ca tương thích cặp nhưng tổ hợp bị loại.
- [ ] Cơ sở ngưỡng và thứ tự giảm/phí được kiểm bằng dữ liệu đúng tại biên, gồm mất miễn phí sau giảm.
- [ ] Mọi phương án đem so có cùng biến thể, nhà bán, lượng, nơi nhận, dịch vụ và mức chắc chắn.
- [ ] Tiền giảm được tách khỏi quà, điểm, giá tham chiếu và nguồn thanh toán; không chọn bằng tổng bị trộn nghĩa.
- [ ] Đồng tổng được kiểm thêm quyền ngoài tiền và phân bổ; khóa chọn ổn định trước hoán vị đầu vào.
- [ ] Mã khách chủ động giữ được xử lý đúng ràng buộc; đổi tổng/quà/lượt mã cần xác nhận theo hợp đồng.
- [ ] Tồn, suất và quyền ưu đãi được cấp cùng điểm chấp nhận; bên thua không có đơn thành công thiếu quyền.
- [ ] Giỏ hoặc ngữ cảnh đổi khiến báo giá phụ thuộc hết dùng; phản hồi cũ không chốt phiên bản mới.
- [ ] Gửi lại cùng ý định/nội dung nối kết quả cũ; khác nội dung bị phát hiện, kết quả chưa rõ không tạo giao dịch cạnh tranh.
- [ ] Hoàn một phần bám phân bổ lịch sử và lượng cụ thể; nghĩa vụ đang chờ, kết quả lặp và tổng giữ cộng tổng hoàn đều được đối chiếu.

## Kết luận và gói bàn giao

Giải quyết nhiều phương án giảm giá cùng hợp lệ là xác định một **hợp đồng lựa chọn**: lọc đúng quyền, tạo đúng tổ hợp, tính đúng toàn bộ nghĩa vụ, so sánh theo mục tiêu đã chốt, rồi bảo vệ kết quả ở điểm nhận đơn. Một tổng thấp đẹp trên màn hình chưa đủ nếu nó dùng sai lượng, chồng ưu đãi bị cấm hoặc hứa một suất đã thuộc về khách khác.

Gói bàn giao hoàn chỉnh của bài gồm hồ sơ luật có phiên bản; ràng buộc kết hợp ở cấp cặp và cả tập; định nghĩa thước đo và đồng hạng; bộ phương án mẫu có lý do loại; phân bổ tiền tới dòng/lượng; hợp đồng xác nhận khi phương án đổi; bằng chứng chống lặp; cùng các ca trả từng phần từ tiền lịch sử. Khi từng phần đó khớp nhau, khách có thể hiểu mình được hưởng gì, đội triển khai biết phải nhận giao dịch nào và nhóm nghiệm thu có thể chứng minh không phát sinh thêm quyền hoặc tiền ngoài quyết định đã được chấp nhận.


## Tài liệu tham khảo

Các nguồn dưới giúp đối chiếu khái niệm và khả năng nền tảng; chính sách chọn, ngưỡng phí, phân bổ và bảo lưu trong bài là hợp đồng giả định, không suy rằng mọi nền tảng thi hành y hệt.

1. [Shopify Help Center — Combining discounts](https://help.shopify.com/en/manual/discounts/discount-combinations). Tra các lớp ưu đãi, quyền kết hợp và cách nền tảng xử lý nhiều khoản giảm cùng xuất hiện; dùng để đặt câu hỏi về tập phương án được phép.
2. [Shopify Help Center — Amount off discounts](https://help.shopify.com/en/manual/discounts/discount-types/percentage-fixed-amount). Tra giảm cố định, tỷ lệ, cơ sở yêu cầu mua tối thiểu và phân bổ theo hàng; đối chiếu với cơ sở ngưỡng được chọn trong đặc tả riêng.
3. [Stripe Documentation — Refund and cancel payments](https://docs.stripe.com/refunds). Tra hoàn một phần, giới hạn tổng hoàn và trạng thái xử lý để tách nghĩa vụ tiền khỏi kết quả đã xác nhận.
4. [Stripe API Reference — Idempotent requests](https://docs.stripe.com/api/idempotent_requests). Tra nguyên tắc gửi lại một thao tác và nhận diện nội dung; thời hạn kỹ thuật của khóa không thay hợp đồng lưu ý định và lịch sử đơn của cửa hàng.
