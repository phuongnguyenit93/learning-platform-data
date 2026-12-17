# Xử lý mã hết hạn khi khách đang chốt đơn hoặc chờ thanh toán

> **Trọng tâm:** Phân tích cách mã ưu đãi hết hạn tác động khác nhau tới giỏ chưa được nhận, đơn đã cam kết và tiền đã thu. Nguyên tắc cốt lõi là tách quyền tạo lần dùng mới khỏi quyền đang được bảo lưu, rồi xử lý thanh toán và hoàn tiền bằng bằng chứng cùng phân bổ lịch sử, không bằng giờ trên màn hình khách.

## Mục tiêu học tập

- Xác định cửa sổ cấp quyền mới, hạn báo giá, hạn trả tiền và hạn đối soát cho cùng một lần mua.
- Lập bảng quyết định khi mã đóng trước hoặc sau điểm nhận đơn, kể cả đúng biên thời gian.
- Đặc tả việc giữ và giải phóng đồng thời lượt mã, quỹ và tồn kho khi hai khách tranh tài nguyên cuối.
- Phân xử kết quả thanh toán đến muộn và yêu cầu gửi lại mà không tạo thêm đơn, khoản thu hay quyền ưu đãi.
- Tính khoản hoàn một phần từ phân bổ giảm giá từng dòng và xây dựng tiêu chí nghiệm thu quan sát được.

## 1. Mã hết hạn là hết quyền nào, tại quyết định nào?

Khách nhập một mã còn hạn, xem thấy được giảm 100.000đ, rồi bấm đặt hàng khi chương trình vừa kết thúc. Một khách khác đã nhận được mã đơn trước giờ kết thúc nhưng chưa trả tiền. Nếu cả hai cùng bị xử lý bằng thao tác “xóa mã hết hạn”, cửa hàng có thể thu nhiều hơn tổng khách đã xác nhận hoặc hủy một quyền đã cam kết. Nếu cả hai cùng được giữ ưu đãi vô thời hạn, cửa hàng lại tạo ra quyền dùng mã sau khi chương trình đã đóng.

Bài toán của người phân tích nghiệp vụ là xác định **quyền tạo lần dùng mới**, **quyền đã giữ cho giao dịch**, **quyền nhận thanh toán** và **nghĩa vụ tiền sau giao dịch**. Những quyền đó có thể có mốc kết thúc khác nhau.

Bài học chỉ tập trung vào nghiệp vụ mã ưu đãi trong thương mại điện tử. Các mốc, số tiền và chính sách dưới đây là giả định của cửa hàng mẫu để đặc tả và nghiệm thu, không phải quy định mặc định của mọi nền tảng hay kết luận pháp lý về quyền hủy đơn.

Sau bài này, người học cần bàn giao được:

- Hợp đồng thời gian của mã và của quyền được giữ cho từng lần mua.
- Bảng quyết định cho giỏ chưa được nhận, đơn chờ trả tiền và đơn đã có tiền.
- Kết quả xử lý tại biên hết hạn, khi có tranh tồn, gửi lại hoặc thông báo tiền đến muộn.
- Bằng chứng khách đã xác nhận tổng nào và cách hoàn đúng một phần đơn sau mua.

### 1.1. Một thông báo “mã hợp lệ” có thể chưa tạo cam kết

Ở trang giỏ, “hợp lệ” có thể chỉ nghĩa mã tồn tại và điều kiện hiện tại đang đạt. Nó không tự chứng minh cửa hàng đã dành một lượt, đã trừ quỹ, đã giữ hàng hoặc đã chấp nhận tổng đó cho một đơn.

Cần dùng các diễn đạt nghiệp vụ riêng:

| Kết luận | Điều đã được chứng minh | Điều chưa được phép suy ra |
|---|---|---|
| Đã nhận chuỗi mã | Đầu vào được tiếp nhận | Khách có quyền dùng mã |
| Đủ điều kiện xem trước | Mã, khách và giỏ hiện tại khớp luật tại thời điểm xét | Đã có lượt hoặc giữ tồn |
| Đã giữ quyền cho lần mua | Có một quyền giữ có chủ, phạm vi và hạn rõ | Đã thu tiền hoặc giữ mã vĩnh viễn |
| Đơn đã được chấp nhận | Cửa hàng đã nhận đúng dòng, lượng, tổng và điều kiện | Thanh toán đã thành công |
| Đã trả tiền | Có bằng chứng thu thành công cho đúng nghĩa vụ | Đã giao hàng hoặc không thể phát sinh hoàn |

## 2. Thiết kế các đồng hồ độc lập nhưng có liên hệ

Một trường `expires_at` duy nhất không đủ mô tả toàn bộ hành trình. Cần đặt tên cho từng loại thời hạn trước khi quyết định sự kiện nào được phép làm gì.

### 2.1. Cửa sổ tạo quyền sử dụng mới

Ví dụ chương trình MOC100 nhận lần dùng mới trong khoảng từ 09:00 đến trước 10:00, múi giờ Asia/Ho_Chi_Minh. Khoảng được viết là `[09:00, 10:00)`: đúng 09:00 được xét, đúng 10:00 không còn tạo quyền mới.

Đây là thời gian của **quyết định có thẩm quyền**, không phải giờ thiết bị khách, thời điểm mở trang hay lúc bấm nút ở giao diện. Nếu khách bấm lúc 09:59:59 nhưng yêu cầu chỉ được phân xử lúc 10:00:01, kết quả theo chính sách mẫu là không tạo quyền mới.

Nếu cửa hàng muốn dùng chính sách khác, chẳng hạn quyền được cấp từ lúc giữ ở giỏ, phải mô tả rõ sự kiện giữ đã xảy ra, mã quyền, giới hạn và hạn giữ. Không thể gọi một bản xem trước là quyền giữ sau khi sự cố đã xảy ra.

### 2.2. Hạn của báo giá hoặc phiên bản giỏ

Bản xem trước có thể chỉ được dùng trong một khoảng ngắn hơn chương trình. Hạn này bảo vệ sự nhất quán của giá, điều kiện khách và địa chỉ. Một báo giá hết hạn không nhất thiết khiến mã hết hạn; mã còn hạn cũng không làm báo giá cũ sống lại.

Khi báo giá không còn dùng được, cửa hàng cần tính lại giỏ theo dữ kiện hiện hành và trình bày phần thay đổi. Việc chỉ làm mới nhãn ngày giờ mà giữ nguyên tổng cũ là sai nếu quyền giảm đã thay đổi.

### 2.3. Hạn của quyền đã giữ cho đơn

Một đơn được nhận trước 10:00 có thể giữ tổng đã chốt tới 10:06. Đây là **quyền cũ có giới hạn**, không phải chương trình vẫn tiếp tục mở cho mọi người tới 10:06.

Hợp đồng cần trả lời:

- Quyền gắn với khách, giỏ, mã đơn hay ý định mua nào?
- Cho phép đổi địa chỉ, đổi phương thức trả hoặc sửa lượng tới mức nào?
- Hạn tính từ lúc nào? Có phải đúng 7 phút sau điểm nhận đơn không?
- Đúng tại hạn cuối có được trả tiền không?
- Gửi lại yêu cầu hoặc mở lại trang có làm dời hạn không?
- Chương trình kết thúc có cho giữ quyền cũ tới hạn riêng không?

### 2.4. Hạn khởi tạo, hoàn tất và đối soát thanh toán

Ba mốc này không đồng nghĩa:

1. **Khởi tạo:** cửa hàng cho mở một lần trả tiền cho đúng đơn.
2. **Hoàn tất có bằng chứng:** nguồn thanh toán xác nhận tiền thực đã được thu vào thời điểm nào.
3. **Nhận biết kết quả:** cửa hàng nhận hoặc tra được bằng chứng đó lúc nào.

Đang mở trang trả tiền không phải đã trả. Ngược lại, thông báo đến sau hạn không tự chứng minh tiền cũng được thu sau hạn. Bài toán cần cả thời điểm nghiệp vụ được nguồn có thẩm quyền xác nhận và trạng thái đơn đang cho phép tiếp nhận kết quả.

Khoảng đối soát không được biến thành gia hạn mua. Trong khoảng đó cửa hàng chỉ làm rõ lần thanh toán đã phát sinh hợp lệ trước mốc, không mở thêm quyền mới cho giỏ đã mất hạn.

## 3. Chốt hợp đồng mã hết hạn trước khi vẽ luồng

Đặc tả cần một bộ lựa chọn được phê duyệt, không để nhóm phát triển tự ghép những câu rời rạc.

| Thành phần hợp đồng | Câu hỏi cần chốt | Ví dụ chính sách mẫu |
|---|---|---|
| Đơn vị dùng mã | Một lần dùng tính cho gì? | Một lần mua được chấp nhận, không phải một lần bấm |
| Cửa sổ mới | Sự kiện nào phải xảy ra trước giờ kết thúc? | Quyết định nhận đơn có mã trước 10:00 |
| Hạn báo giá | Tổng xem trước còn dùng tới khi nào? | 60 giây hoặc tới khi giỏ/điều kiện đổi, lấy mốc sớm hơn |
| Điểm giữ quyền | Khi nào giữ lượt, quỹ và hàng? | Cùng quyết định nhận đơn, tất cả cùng thành công |
| Bảo lưu sau đóng | Mã hết giờ có xóa quyền của đơn cũ không? | Không; quyền cũ còn tới hạn thanh toán riêng |
| Hạn trả tiền | Kết quả nào là kịp hạn? | Thu thành công trước D và đơn chưa bị kết thúc cuối cùng |
| Sửa đơn | Thay đổi nào được hưởng quyền cũ? | Chỉ giữ nguyên tập dòng, lượng, chủ thể bán và tổng đã nhận |
| Kết thúc giữ | Hết D xử lý tài nguyên thế nào? | Chặn lần trả mới; phân xử kết quả đang mở trước khi kết thúc giữ |
| Tiền sau hủy | Tiền đến với đơn đã kết thúc thì sao? | Ghi tiền thực; không phục hồi đơn; theo dõi nghĩa vụ hoàn |
| Trả sau mua | Có xét lại giờ mã không? | Không; dùng phân bổ tiền gốc và chính sách sau mua |

### 3.1. Không lấy gia hạn chương trình để tự sửa mọi giao dịch

Nếu cửa hàng gia hạn từ 10:00 tới 10:30, đó là một phiên bản chính sách mới. Nó có thể cho yêu cầu mua mới được xét sau lúc công bố. Nó không tự dời hạn D của đơn cũ, không phục hồi đơn đã hủy và không thay một khoản hoàn đang xử lý bằng đơn mới.

Ngược lại, đóng sớm hoặc thu hồi một mã là quyết định khác với hết hạn theo lịch. Phải chỉ rõ quyết định tác động tới lần dùng mới hay cả quyền cũ, ai được phê duyệt và xử lý những nghĩa vụ đã nhận ra sao. Không dùng trạng thái “hết hạn” để che một quyết định thu hồi có hệ quả khác.

### 3.2. Giữ giá, giữ lượt mã và giữ tồn không phải một quyền

Khách có thể có giá được bảo lưu nhưng hàng đã hết; hoặc có quyền dùng mã cá nhân nhưng quỹ chiến dịch không còn. Nếu chỉ cấp một phần rồi báo đơn thành công, khách nhận lời hứa không thể thực hiện.

Tại điểm nhận đơn, phải chứng minh đồng thời các ràng buộc bắt buộc theo chính sách. Nếu bất kỳ điều kiện nào không đạt, không để lại đơn được nhận với tổng giảm mà không có đủ quyền hoặc hàng. Nếu có giữ tạm nội bộ trước quyết định cuối, phải có đường giải phóng đúng một lần khi không nhận được đơn.

## 4. Giỏ chưa được chấp nhận: tính lại và để khách lựa chọn

### 4.1. Đang nhập thông tin khi mã kết thúc

Giỏ có thể hiển thị tổng 900.000đ trước giờ đóng. Nếu chưa có quyền giữ và yêu cầu nhận đơn được phân xử sau 10:00, cửa hàng không được tạo đơn giá 900.000đ chỉ vì màn hình vẫn còn mã.

Kết quả đúng theo hợp đồng mẫu:

1. Giữ nguyên các dòng khách chọn để họ không phải nhập lại.
2. Ghi rõ MOC100 không còn áp dụng cho lần mua mới.
3. Tính lại tổng theo điều kiện hiện hành, gồm ngưỡng phí hoặc ưu đãi khác có phụ thuộc.
4. Cho khách xem chênh lệch theo thành phần và chọn tiếp tục hoặc dừng.
5. Chỉ tạo đơn, giữ tài nguyên và yêu cầu thu theo tổng mới sau lần xác nhận phù hợp.

Không tự thu 1.000.000đ vì đó là tổng “đúng hiện tại” khi khách vừa xác nhận 900.000đ. Không tự thay bằng một mã khác nếu việc thay mã làm đổi quyền riêng của khách ngoài lựa chọn đã cho phép.

### 4.2. Đang chốt nhưng yêu cầu chưa rõ kết quả

Khi cửa hàng không trả lời kịp, khách có thể bấm lại sau 10:00. Trước khi kết luận mã hết hạn, phải xác định yêu cầu cũ đã được chấp nhận trước giờ đóng hay chưa.

- Nếu đã nhận: trả lại cùng mã đơn và quyền cũ; không tạo thêm lần dùng.
- Nếu chưa được nhận và có kết quả từ chối cuối cùng: lần mua mới phải dùng điều kiện hiện hành.
- Nếu chưa rõ: hiển thị đang xác minh, giữ cùng tham chiếu, không đồng thời tạo đơn mới và phát sinh hai khoản thu.

Thông báo hết hạn của mã mới không được ghi đè kết quả thành công đã tồn tại của đúng ý định mua.

### 4.3. Có quyền giữ ở giỏ trong một mô hình khác

Nếu cửa hàng thực sự chọn giữ ưu đãi từ giỏ, hợp đồng phải ghi rõ giới hạn quyền giữ và thời điểm chuyển sang đơn. Ví dụ quyền R8 còn tới 10:02, chỉ cho đúng khách K8 và phiên bản giỏ V3. Khi khách tăng lượng, không thể dùng R8 để giảm cho phần thêm chưa được giữ.

Bài mẫu chính dùng giữ tại nhận đơn, không dùng giữ từ giỏ. Hai mô hình là hai lựa chọn độc lập, không cộng thêm thời gian của mô hình này vào mô hình kia.

## 5. Đơn chờ thanh toán: bảo vệ cam kết cũ nhưng không gia hạn ngầm

Đơn đã được nhận có thể tiếp tục trả tổng cũ trong hạn riêng dù chương trình đã đóng. Cần hiển thị rõ đơn nào có quyền này và tới mốc nào.

### 5.1. Sau khi nhận đơn, không chạy lại giỏ như một lần mua mới

Đơn O1 đã chấp nhận hai A và một B với tổng 900.000đ. Lúc 10:01 mã trên danh mục đã hết hạn, nhưng O1 còn hạn trả tới D. Khi khách mở lại O1, cửa hàng dùng tiền và phân bổ của O1, không xóa khoản giảm rồi đòi thêm 100.000đ.

Nếu có thay đổi cần khách đồng ý, phải tách thành một quyết định sửa/hủy hay một giao dịch mới theo chính sách đã chốt. Không sửa tại chỗ số tiền mà nguồn thanh toán đang xử lý.

### 5.2. Những thao tác không tự tạo hạn mới

Các hành động sau không được tự dời D trong chính sách mẫu:

- Tải lại trang đơn hoặc chuyển thiết bị.
- Gửi lại cùng mã yêu cầu đặt hàng.
- Mở lại liên kết thanh toán của cùng đơn.
- Nguồn thanh toán gửi lại cùng kết quả.
- Khách đổi màn hình từ giỏ sang đơn rồi quay lại.

Nếu cửa hàng cho phép gia hạn thủ công, cần lưu quyết định riêng, người duyệt, hạn mới và khả năng tiếp tục bảo đảm cả tồn lẫn tài nguyên mã. Một lời nhắc “thử lại” từ giao diện không phải quyền gia hạn.

### 5.3. Đổi phương thức trả tiền

Nếu mã không ràng buộc phương thức và hợp đồng cho đổi trong cùng D, có thể giữ tổng nhưng vẫn cần kiểm soát chỉ một nghĩa vụ thanh toán được thực hiện thành công đúng số phải thu. Không để hai đường trả tiền song song cùng thu đủ cả đơn.

Nếu quyền mã phụ thuộc một phương thức cụ thể, chuyển sang phương thức khác là thay đổi điều kiện. Phải đánh giá và xác nhận lại theo chính sách sửa đơn, không giữ ưu đãi cũ chỉ vì đơn đã tồn tại. Với một mã đã đóng, không thể tự cấp quyền mới cho phương thức mới trừ khi quyền đã được cam kết có bao gồm sự thay đổi đó.

## 6. Hết hạn thanh toán: xử lý kết quả chưa rõ trước khi kết thúc giữ

### 6.1. Trạng thái cần có ngoài “chưa trả” và “đã trả”

Một mô hình nghiệp vụ tối thiểu có thể gồm:

| Trạng thái đơn/quyết định | Ý nghĩa | Hành động được phép |
|---|---|---|
| Chờ thanh toán trong hạn | Quyền và giữ tài nguyên còn hiệu lực | Khởi tạo/thực hiện trả theo tổng đã nhận |
| Hết cửa sổ, đang xác minh | Không nhận lần trả mới; có lần cũ cần làm rõ | Tra kết quả, giữ bằng chứng và xử lý theo hạn đối soát |
| Đã xác nhận thanh toán hợp lệ | Tiền đã được phân xử chấp nhận cho đơn | Chuyển cam kết tồn sang thực hiện đơn, không giải phóng do hạn chờ cũ |
| Đã kết thúc do không trả | Quyền giữ đã đóng và được giải phóng theo chính sách | Không phục hồi tự động; theo dõi tiền phát hiện về sau |
| Tiền đến/được phát hiện sau kết thúc | Có khoản thu thực nhưng đơn không được thực hiện | Lập/đối soát nghĩa vụ hoàn, không thu hay hoàn lặp |

Hạn đối soát cần hữu hạn, có đầu mối và kết quả phải đi tới trạng thái rõ. Nếu nguồn tiền chưa thể kết luận trong hạn vận hành, áp chính sách rủi ro đã được chốt thay vì giữ khách và hàng vô thời hạn. Mọi thông báo phải nêu đúng mức chắc chắn, không gọi “chưa rõ” là “thanh toán thất bại”.

### 6.2. Phân biệt thời điểm thu với thời điểm nhận thông báo

Với D là 10:06:58:

- Nguồn có thẩm quyền xác nhận thu lúc 10:06:57; thông báo tới 10:07:20; đơn còn đang xác minh và tài nguyên chưa giải phóng: có thể ghi nhận là kịp hạn theo hợp đồng mẫu.
- Nguồn xác nhận thu lúc 10:07:01; thông báo tới 10:07:02: tiền được thu sau D, không đủ quyền nhận theo tổng cũ.
- Thông báo mang thời gian trước D nhưng không xác minh được tham chiếu, số tiền hoặc nguồn: chưa đủ bằng chứng để đánh dấu đã trả.
- Tiền được phát hiện khi đơn đã kết thúc cuối cùng và tài nguyên đã giải phóng: không phục hồi tự động, kể cả có dấu thời gian thu trước D. Cần xử lý khoản tiền ngoài đơn còn thực hiện được theo chính sách khắc phục đã chốt.

Trường hợp cuối không có nghĩa cửa hàng được giữ tiền mà không thực hiện nghĩa vụ. Nó có nghĩa phải tách khắc phục tiền khỏi việc cấp lại hàng và ưu đãi đã thuộc về giao dịch khác.

### 6.3. Thu thiếu, thu thừa và nhiều khoản thu

Đúng thời gian nhưng sai số tiền vẫn chưa đủ để hoàn tất đơn. Đặc tả cần nêu rõ có cho cộng nhiều khoản thu hợp lệ, bổ sung phần thiếu hoặc ghi nhận thu thừa không. Bài mẫu yêu cầu một khoản thu đủ 900.000đ cho O1; không tự coi 800.000đ là thành công.

Nếu nhận thêm một khoản thu thực sự khác, cần đối soát riêng. Khác với thông báo lặp của cùng một khoản thu, khoản tiền thứ hai có thể cần nghĩa vụ hoàn riêng. Không đơn giản bỏ qua mọi thứ có cùng mã đơn.

## 7. Cuộc đua, gửi lại và quyền tài nguyên ở biên hết hạn

### 7.1. Một điểm phân xử cho hai hướng thanh toán và kết thúc

Tại D, tác vụ hết hạn và kết quả thanh toán có thể cùng tới. Kết quả nghiệp vụ phải có thứ tự quyết định rõ:

- Nếu thanh toán hợp lệ đã thắng trước quyết định kết thúc, tác vụ hết hạn đến sau không được hủy đơn hoặc trả quyền lần nữa.
- Nếu quyết định kết thúc cuối cùng đã thắng và giải phóng quyền, kết quả tiền về sau không được tự dựng lại O1.
- Nếu đang xác minh, không được đồng thời bán lại lượng giữ và hứa tiếp tục thực hiện O1.

Một trường trạng thái chung “đã xử lý” không đủ để biết đã xử lý điều gì. Cần theo dõi riêng quyết định đơn, giữ tồn, quyền mã và nghĩa vụ tiền, cùng liên kết để đối chiếu.

### 7.2. Hai khách cùng tranh chiếc cuối và lượt cuối

Giả sử còn một đơn vị A hợp lệ và một lượt mã. Hai giỏ cùng hiện đủ điều kiện trước 10:00. Tại quyết định nhận đơn, tối đa một yêu cầu được giữ đồng thời cả hai quyền.

Yêu cầu thua không được có đơn đã nhận với mã nhưng không có A. Nếu chính sách cho mua phần còn lại không mã, phải báo lại tổng và chỉ nhận sau xác nhận mới. Không tự chốt thay khách phương án khác.

Nếu yêu cầu thắng sau đó hết hạn mà chương trình đã đóng, giải phóng tài nguyên không có nghĩa cho người thua tự dùng lại mã đã hết hạn. Hàng có thể quay về khả dụng cho lần mua thường; lượt mã được trả về sổ tài nguyên nhưng cửa sổ cấp mới vẫn đã đóng.

### 7.3. Gửi lại phải giữ cùng ý nghĩa mua

Cần phân biệt:

- Cùng mã yêu cầu, cùng nội dung: trả kết quả của lần đó; không tạo thêm đơn, giữ lượt, trừ quỹ hoặc thu tiền.
- Cùng mã yêu cầu nhưng đổi dòng/lượng/tổng: xung đột nội dung; không coi phần đổi là cam kết cũ.
- Mã yêu cầu mới cho lần mua mới: xét điều kiện hiện hành, không kế thừa quyền O1.
- Cùng thông báo tiền/cùng tham chiếu: không tăng tiền thu hoặc tiền hoàn lũy kế.
- Một khoản thu khác thật sự: đối soát như tiền khác, không coi là bản sao chỉ vì cùng O1.

## 8. Sản phẩm mẫu hoàn chỉnh: chốt sát giờ, bảo lưu tới hạn và trả một phần

### 8.1. Dữ kiện và chính sách cố định

Cửa hàng Mộc bán A với giá 300.000đ/chiếc và B với giá 400.000đ/chiếc. Giỏ G1 của K1 có hai A và một B, tổng tiền hàng 1.000.000đ. Không có phí giao hoặc khoản thuế tách thêm trong ca này. MOC100 giảm 100.000đ cho tiền hàng đủ điều kiện từ 900.000đ; cả A và B đều thuộc phạm vi. Không có chương trình kết hợp khác và không có nguồn trả tiền khác ngoài một khoản trả trước.

Chương trình tạo quyền mới trong `[09:00,10:00)`, giờ Việt Nam. Mã chỉ giữ lượt, quỹ và tồn tại lúc nhận đơn thành công; bản xem trước không giữ gì. Một đơn được nhận trong cửa sổ giữ đúng tổng trong bảy phút kể từ điểm nhận, không được sửa dòng/lượng để dùng lại quyền cũ. Khoảng hợp lệ của thanh toán là trước D, không gồm đúng D.

Tồn khả dụng trước quyết định là hai A và B đủ. Tài nguyên chiến dịch còn đúng một lượt và 100.000đ quỹ. Khi đơn đã trả đủ, quyền mã chuyển từ đang giữ sang đã dùng; không trừ thêm một lượt hoặc thêm 100.000đ. Quy tắc sau mua của ca này bảo lưu khoản giảm đã phân bổ cho phần hàng giữ lại. Hoàn tiền không khôi phục lượt/quỹ của mã. Các chính sách này là giả định rõ ràng của ca, không suy từ tên MOC100.

Tại 09:59:58, quyết định R1 nhận G1 thành O1, giữ hai A, một B, một lượt và 100.000đ quỹ tới D = 10:06:58. Hai nhánh thanh toán dưới đây độc lập; không cộng tiền hoặc kết quả của nhánh này sang nhánh kia.

### 8.2. Tiền phải lưu ngay khi nhận O1

| Dòng | Lượng | Giá trị trước mã | Tỷ trọng | Giảm phân bổ | Thực trả tiền hàng |
|---|---:|---:|---:|---:|---:|
| A | 2 | 600.000đ | 60% | 60.000đ | 540.000đ |
| B | 1 | 400.000đ | 40% | 40.000đ | 360.000đ |
| Tổng | 3 | 1.000.000đ | 100% | 100.000đ | 900.000đ |

Mỗi A có thực trả 270.000đ trong ca không có phần dư này. Dòng đơn phải giữ được mã quyền, phiên bản luật, giá đã chấp nhận, lượng và phân bổ gốc. Chỉ giữ số tổng 900.000đ sẽ không đủ để hoàn đúng một A.

### 8.3. Nhánh H: trả kịp hạn, thông báo tới sau hạn

Lúc 10:00 chương trình đóng. O1 không bị xóa mã vì quyền cũ còn trong hạn riêng. Lúc 10:06:55 K1 khởi tạo lần trả P1. Nguồn có thẩm quyền xác nhận thu đủ 900.000đ lúc 10:06:57. Thông báo chưa đến khi D xuất hiện.

Chính sách đối soát của ca: tại D chặn lần trả mới, đặt O1 vào đang xác minh, giữ các tài nguyên đã cam kết thêm tối đa hai phút để làm rõ P1; việc này không cho khởi tạo lần trả mới. Mốc vận hành kết thúc xác minh là 10:08:58. Nếu có bằng chứng hợp lệ trước mốc đó và đơn chưa kết thúc cuối cùng, có thể chấp nhận P1 có thời điểm thu trước D.

Thông báo P1 tới lúc 10:07:20 và được đối chiếu đúng số tiền, đơn, nguồn, tham chiếu. Kết quả:

- O1 chuyển đã trả đủ 900.000đ; không cộng thêm 100.000đ vì mã ngoài danh mục đã hết hạn.
- Lượt/quỹ chuyển giữ sang dùng, không trừ kép.
- Lượng giữ chuyển sang phục vụ đơn đã trả; tác vụ dọn giữ chờ thanh toán không được giải phóng hai A.
- Kết quả P1 gửi lại lúc 10:07:25 không tạo khoản thu mới.
- Mở lại O1 lúc 10:09 không yêu cầu đặt lại hay dùng mã lần nữa.

Sau khi giao đủ, khách được chấp thuận trả một A. Nghĩa vụ hoàn RF1 là 270.000đ. Khi nguồn thanh toán xác nhận RF1 thành công, tiền thu ròng còn 630.000đ: A còn giữ 270.000đ và B 360.000đ. Tổng đã hoàn cộng tiền hàng giữ lại bằng 900.000đ. Không xét lại ngưỡng 900.000đ trên giỏ còn một A và một B; không thu hồi mã trên B; không hoàn theo giá A hiện tại.

### 8.4. Nhánh L độc lập: đơn kết thúc rồi mới phát hiện tiền

Giữ nguyên O1 và D nhưng giả sử P1 không có bằng chứng thu thành công trong khoảng xác minh. Theo chính sách ca, lúc 10:08:58 cửa hàng quyết định kết thúc O1 do không xác định được khoản trả hợp lệ, giải phóng tài nguyên đúng một lần và thông báo kết quả đang xử lý tiền nếu còn nghi vấn với P1.

Lúc 10:09:10 nguồn xác nhận có khoản thu thực 900.000đ cho P1. Dù dấu thời gian nguồn cho biết thu sau D hoặc bằng chứng cũ chỉ được phát hiện lúc này, **không tự phục hồi O1**: tài nguyên đã được giải phóng, A có thể đã thuộc về giao dịch khác và mã không tạo quyền mới nữa.

Cửa hàng ghi một khoản thu thực 900.000đ cần xử lý ngoài đơn còn thực hiện được, tạo một nghĩa vụ hoàn đủ 900.000đ theo chính sách khắc phục của ca và theo dõi cùng tham chiếu tới kết quả. Trước khi có xác nhận thành công, thông báo “đang xử lý hoàn”, không “đã hoàn”. Khi kết quả hoàn gửi lại, không hoàn thêm. Nhánh L không có khoản hoàn một A 270.000đ vì chưa thực hiện O1 như nhánh H.

### 8.5. Các ca độc lập sát giờ kết thúc chương trình

| Ca | Dữ kiện khác biệt | Kết quả cần quan sát |
|---|---|---|
| C1 | G2 chỉ xem trước lúc 09:59:30; nhận yêu cầu mới lúc 10:00:00 | Không tạo quyền mới; báo tổng không MOC100 và chờ xác nhận |
| C2 | R1 cùng nội dung được gửi lại lúc 10:00:05, O1 đã tồn tại | Trả O1 cùng D, không tăng lượt, quỹ hay lượng giữ |
| C3 | R1 gửi lại nhưng tăng A từ hai lên ba | Xung đột nội dung; không dùng R1 để giảm cho chiếc thêm |
| C4 | Có đơn khác giữ lượt cuối trước G2 | G2 không được nhận mã dù đồng hồ chưa 10:00 |
| C5 | O1 nhận trước đóng, không có lần trả đang mở và được xác minh chưa thu | Theo chính sách kết thúc đã chốt; không tự kéo D khi tải lại trang |
| C6 | Thu đủ đúng D = 10:06:58, chưa có khoản kịp trước D | Không thuộc khoảng hợp lệ; xử lý tiền và kết thúc theo chính sách, không gọi là kịp hạn |
| C7 | Chương trình được mở lại cho mua mới sau khi O1 đã hủy | O1 không tự sống lại; mua mới phải có lựa chọn và xác nhận mới |

### 8.6. Bản đặc tả bàn giao theo Given–When–Then

Bảng sau là phần đầu ra có thể chuyển trực tiếp thành ca nghiệm thu cho chính dữ kiện Mộc ở trên. H1–H5 cùng nhánh H; L1 thuộc nhánh L độc lập, không tiếp nối H5. Given là điều kiện đã có, When là sự kiện cần phân xử và Then là kết quả phải quan sát được.

| Mã | Given: điều kiện | When: sự kiện | Then: kết quả đơn, quyền và tiền |
|---|---|---|---|
| H1 | G1 có hai A và một B; còn đủ hai A, một lượt và 100.000đ quỹ | R1 được phân xử nhận lúc 09:59:58 | Có đúng O1 tổng 900.000đ và D 10:06:58; giữ hai A, một B, một lượt, 100.000đ; lưu phân bổ A 60.000đ, B 40.000đ |
| H2 | O1 của R1 đã tồn tại, chương trình đã đóng lúc 10:00 | Gửi lại R1 cùng nội dung lúc 10:00:05 | Trả đúng O1 và D cũ; lượng giữ, lượt và quỹ không tăng; không mở lần mua mới |
| H3 | Đến D, P1 khởi tạo 10:06:55 còn chưa rõ kết quả | Quyết định hết cửa sổ trả tiền được xử lý | O1 đang xác minh tới tối đa 10:08:58; chặn khởi tạo mới; chưa giải phóng tài nguyên đang cần để phân xử P1 |
| H4 | O1 đang xác minh, chưa kết thúc; bằng chứng nguồn xác nhận P1 thu đủ 900.000đ lúc 10:06:57 | Nhận và đối chiếu bằng chứng lúc 10:07:20 | O1 đã trả; chuyển giữ sang thực hiện, một lượt/quỹ chuyển sang dùng; thông báo P1 lặp không đổi lũy kế |
| H5 | O1 giao đủ và có phân bổ lịch sử; chấp thuận trả một A, chưa hoàn | Hoàn RF1 được nguồn xác nhận thành công | Đã hoàn 270.000đ một lần; thực thu ròng 630.000đ; phần A còn giữ 270.000đ, B 360.000đ; không xét lại ngưỡng hoặc khôi phục mã |
| L1 | Nhánh độc lập: O1 kết thúc cuối cùng 10:08:58, tài nguyên đã giải phóng | Phát hiện P1 thu thực 900.000đ lúc 10:09:10 | Không phục hồi O1; ghi tiền và nghĩa vụ hoàn đủ 900.000đ; chỉ báo đã hoàn khi có kết quả thành công, không hoàn thêm khi thông báo lặp |

### 8.7. Vì sao chọn bốn quyết định thiết kế này?

1. **Dùng điểm nhận đơn làm điểm cấp quyền:** bản xem trước có thể cũ và không giữ tài nguyên. Gắn R1, O1, phạm vi giỏ và thời điểm phân xử làm một quyết định giúp chứng minh vì sao O1 được bảo lưu trong khi G2 chốt sau 10:00 không được cấp mới.
2. **Giữ đủ mã, quỹ và hàng cùng một cam kết:** giảm 100.000đ không có ý nghĩa nếu hai A đã thuộc đơn khác. Điều kiện tất cả cùng thành công ngăn kết quả có đơn giảm giá nhưng không có hàng, và làm rõ tài nguyên nào phải giải phóng khi không nhận được đơn.
3. **Đặt hạn xác minh riêng, không kéo D:** P1 đã khởi tạo có thể thu kịp nhưng báo muộn. Giữ quyền thêm tối đa hai phút để làm rõ P1 giảm nguy cơ bán trùng hàng, trong khi cấm lần trả mới bảo đảm khoảng xác minh không trở thành gia hạn ưu đãi ngầm.
4. **Lưu giảm từng dòng thay vì chỉ lưu tổng:** quyền của O1 đã được chấp nhận trước khi mã đóng. Phân bổ A 60.000đ và B 40.000đ cho phép hoàn đúng một A 270.000đ mà không thay đổi quyền của phần hàng giữ lại hoặc dùng lại điều kiện giỏ hôm nay.

**Ngoại lệ phải nghiệm thu:** khi tiền chỉ được phát hiện sau kết thúc cuối cùng, bằng chứng tiền không đủ để tự cấp lại hàng và mã. Bảng L1 giữ nghĩa vụ hoàn nhưng không mở lại O1. Với yêu cầu cùng R1 nhưng khác lượng, phải báo xung đột và giữ O1 nguyên vẹn; không dùng quyền cũ cho chiếc A thứ ba chưa được cam kết.

## 9. Dùng sơ đồ và bảng quyết định để nối thời gian với quyền

```mermaid
flowchart TD
    A["Nhận yêu cầu có mã và nhận diện ý định mua"] --> B{"Đã có kết quả của cùng ý định?"}
    B -->|"Có, cùng nội dung"| C["Trả kết quả cũ và trạng thái hiện tại, không lặp tác động"]
    B -->|"Cùng mã, khác nội dung"| D["Báo xung đột, không mở rộng quyền cũ"]
    B -->|"Chưa"| E{"Có quyền cũ hợp lệ cho đúng phạm vi?"}
    E -->|"Không"| F{"Cửa sổ mới còn mở và đủ mọi điều kiện?"}
    F -->|"Không"| G["Tính lại và trình bày, chờ xác nhận phương án mới"]
    F -->|"Có"| H{"Giữ đủ mã, quỹ và hàng cùng quyết định nhận?"}
    H -->|"Không"| G
    H -->|"Có"| I["Lưu đơn, phân bổ tiền và hạn riêng D"]
    E -->|"Có"| I
    I --> J{"Bằng chứng trả hợp lệ trước D và chưa kết thúc cuối?"}
    J -->|"Có"| K["Xác nhận tiền, chuyển giữ sang thực hiện đơn"]
    J -->|"Chưa rõ, tới D"| L["Chặn lần trả mới, xác minh trong hạn vận hành"]
    L --> J
    L -->|"Đủ căn cứ kết thúc hoặc tới mốc xử lý cuối"| M["Kết thúc quyền, giải phóng đúng một lần, theo dõi tiền còn mở"]
    M -->|"Phát hiện tiền thực"| N["Không phục hồi tự động, đối soát và hoàn theo nghĩa vụ"]
    K -->|"Trả một phần được chấp thuận"| O["Hoàn từ phân bổ lịch sử, không xét lại mã như giỏ mới"]
```

Vòng xác minh trong sơ đồ bị chặn bởi mốc vận hành đã chốt; không phải một vòng chờ vô hạn. Nhánh kết thúc cần ghi được bằng chứng quyết định và xử lý rủi ro nguồn tiền chưa rõ. Sơ đồ không thay thế các điều kiện số tiền, nguồn, tham chiếu và thứ tự phân xử đã mô tả.

| Quy tắc | Trạng thái/điều kiện | Quyết định | Không được làm |
|---|---|---|---|
| D01 | Giỏ chưa nhận, cửa sổ mới hết | Tính lại, báo mất mã, chờ xác nhận | Thu tổng cao hơn khách vừa chấp thuận |
| D02 | Yêu cầu cũ đã nhận trước đóng | Trả cùng đơn và hạn riêng | Tạo lần dùng mới vì bấm lại |
| D03 | Đơn cũ còn hạn, không đổi phạm vi | Giữ tổng lịch sử | Xóa mã do ngày hiện tại đã qua giờ chương trình |
| D04 | Đổi dòng/lượng ngoài quyền cũ | Áp chính sách sửa hoặc mua mới | Tự giảm phần thêm bằng quyền hết cấp mới |
| D05 | Trả đúng số, đúng nguồn, thu trước D, đơn chưa kết thúc | Nhận bằng chứng và thực hiện đơn | Ghi lần thông báo tới là lúc thu |
| D06 | Đã tới D, kết quả cũ chưa rõ | Chặn khởi tạo mới; đối soát có hạn | Giải phóng rồi vẫn hứa giữ hàng cho cùng O1 |
| D07 | Kết thúc cuối cùng đã thắng | Đóng quyền và giải phóng đúng lần | Tự phục hồi khi một callback tới sau |
| D08 | Có tiền thực sau kết thúc | Ghi tiền, theo dõi khắc phục/hoàn | Bỏ qua tiền vì đơn đã hủy |
| D09 | Cùng kết quả thu/hoàn gửi lại | Giữ nguyên lũy kế | Thu/hoàn hoặc trả tài nguyên lần hai |
| D10 | Khoản thu thứ hai thật sự | Đối soát riêng theo nguồn và tham chiếu | Xóa dấu vết như thông báo lặp |
| D11 | Trả một phần sau giao | Tính từ thực trả gốc và lượng được trả | Dùng giờ mã hiện tại để giảm khoản hoàn |
| D12 | Trả lượt khi chương trình đã đóng | Cập nhật tài nguyên theo luật khôi phục | Cấp mới chỉ vì bộ đếm vừa tăng |

## 10. Hồ sơ bàn giao và thông báo cho khách

### 10.1. Dữ liệu phải giải thích được một quyết định

Không cần biến tài liệu nghiệp vụ thành thiết kế cơ sở dữ liệu, nhưng đầu ra phải chỉ rõ những sự thật cần lưu:

- Chương trình/mã/quyền được cấp và phiên bản điều kiện.
- Khách có quyền, ý định mua, phiên bản giỏ và nội dung đã được nhận.
- Cửa sổ cấp mới, múi giờ, dấu bằng và thời điểm phân xử.
- Mã đơn, các dòng/biến thể/chào bán, lượng, giá, giảm phân bổ và tổng đã xác nhận.
- Hạn D, hạn xác minh vận hành, tình trạng giữ mã/quỹ/tồn và sự kiện chuyển giữ sang dùng.
- Lần thanh toán, nguồn, số tiền, nguyên tệ, thời điểm thu có bằng chứng, thời điểm nhận biết và trạng thái đối soát.
- Quyết định kết thúc cuối cùng, lý do, thứ tự quyết định và tài nguyên đã giải phóng.
- Nghĩa vụ hoàn, phần dòng/lượng, số còn được hoàn, tham chiếu thực hiện và kết quả thành công.

Không lưu thừa chi tiết nhạy cảm của phương thức trả tiền để giải thích thời hạn. Tham chiếu giao dịch và nguồn có thẩm quyền phù hợp thường hữu ích hơn việc sao chép dữ liệu tài khoản không cần thiết.

### 10.2. Thông báo phải khớp quyền và tiền thật

| Tình huống | Nội dung cần truyền đạt | Lời hứa cần tránh |
|---|---|---|
| Giỏ mất mã trước nhận | Khoản giảm nào không còn, tổng mới và lựa chọn tiếp tục | “Đơn đã đặt” khi chưa có đơn được nhận |
| Đơn cũ còn hạn riêng | Đơn và tổng còn được trả, hạn rõ ràng | “Chương trình đã gia hạn cho tất cả khách” |
| Đang xác minh | Đang kiểm tra lần trả cũ; không khuyên tạo lần trả mới khi chưa rõ | “Thanh toán thất bại” chỉ vì chưa có callback |
| Đơn kết thúc | Quyền giữ đã đóng; tiền còn nghi vấn được theo dõi riêng | “Không có tiền” khi chưa đối soát được |
| Đang hoàn | Số tiền nghĩa vụ, tham chiếu và trạng thái thực | “Đã hoàn” ngay khi gửi yêu cầu |
| Trả một A sau mua | Căn cứ 270.000đ từ phân bổ đã chốt | “Mã hết hạn nên chỉ hoàn theo giỏ mới” |

Mốc tiền về cho khách chỉ được nêu khi có căn cứ từ phương thức trả tiền và trạng thái thực tế. Không tự đặt một thời hạn tiền về để làm thông báo có vẻ hoàn chỉnh.

## 11. Tiêu chí nghiệm thu có thể quan sát

1. **Biên cấp mới:** yêu cầu mới được phân xử ngay trước 10:00 có thể được nhận nếu đủ điều kiện; đúng 10:00 thì không tạo quyền mới. Giờ thiết bị bị chỉnh không làm đổi kết quả.
2. **Không giữ bằng bản xem trước:** hai giỏ cùng xem tổng có mã nhưng chưa nhận đơn không được làm mất lượt/quỹ theo chính sách mẫu.
3. **Giỏ qua hạn:** giỏ hiển thị 900.000đ trước đóng nhưng chốt sau đóng phải trình bày tổng mới; chưa xác nhận lại thì không tạo đơn hoặc yêu cầu thu tổng cao hơn.
4. **Gửi lại sau đóng:** R1 cùng nội dung sau 10:00 trả đúng O1 đã nhận lúc 09:59:58, cùng D, không có giữ tồn/lượt/quỹ mới.
5. **Xung đột nội dung:** R1 đổi lượng không được dùng lại như kết quả cũ; không thêm lượng giữ hay tăng tổng của O1 âm thầm.
6. **Bảo lưu đơn cũ:** O1 trong hạn riêng vẫn trả 900.000đ khi MOC100 không còn cấp mới; màn hình giỏ mới và màn hình đơn cũ không bị dùng lẫn tiền.
7. **Không gia hạn bằng tải lại:** mở lại O1 hoặc liên kết trả tiền không dời D = 10:06:58.
8. **Tranh tài nguyên cuối:** với một A và một lượt còn lại, hai quyết định nhận đồng thời chỉ cho tối đa một đơn vị và một lượt được cam kết; bên thua không bị thu theo phương án chưa xác nhận.
9. **Tới D có lần trả chưa rõ:** chặn lần trả mới, chuyển xác minh theo hạn; không đồng thời giải phóng và tiếp tục hứa cùng lượng cho O1.
10. **Thông báo muộn nhưng thu kịp:** P1 thu 10:06:57, thông báo 10:07:20, đúng dữ kiện và O1 chưa kết thúc thì nhận tiền theo nhánh H; không xóa giảm vì chương trình đã đóng.
11. **Thu đúng biên:** thu đúng 10:06:58 không được phân loại thu trước D. Cùng nguồn và số tiền nhưng khác mốc phải ra kết quả đúng hợp đồng.
12. **Thứ tự kết thúc và nhận tiền:** khi quyết định nhận thanh toán hợp lệ đã thắng, tác vụ hết hạn tới sau không được hủy O1 hoặc giải phóng thêm tài nguyên.
13. **Tiền sau kết thúc:** O1 đã kết thúc cuối cùng rồi phát hiện thu 900.000đ thì có hồ sơ tiền và nghĩa vụ hoàn theo nhánh L; không phục hồi O1, không bỏ qua khoản thu.
14. **Chuyển giữ sang dùng:** nhận 900.000đ một lần chuyển đúng một lượt và 100.000đ quỹ từ giữ sang dùng, không tính cả hai thành hai lần tiêu hao.
15. **Callback lặp và khoản thu khác:** cùng tham chiếu P1 không tăng thu lũy kế; một tham chiếu thu thực khác được đưa vào đối soát riêng.
16. **Hoàn một phần lịch sử:** nhánh H trả một A được chấp thuận hoàn 270.000đ; phần giữ 630.000đ. Kết quả hoàn gửi lại không tăng số đã hoàn hay khôi phục thêm lượt.
17. **Không cấp mới từ tài nguyên được trả:** chương trình đã đóng, quyền được giải phóng không tự cho giỏ mới nhận MOC100; mở lại chương trình cũng không tự phục hồi đơn đã hủy.
18. **Đối chiếu toàn bộ:** từ một yêu cầu có thể truy được giờ phân xử, phiên bản giỏ, tổng xác nhận, quyền giữ, quyết định tiền và hoàn; các màn hình không báo đã thu/đã hoàn trước bằng chứng kết quả.

## Lỗi thường gặp và cách sửa

| Nhầm lẫn | Hậu quả | Cách đặc tả lại |
|---|---|---|
| Mã có một giờ hết hạn nên mọi thứ cùng kết thúc | Xóa cam kết cũ hoặc giữ quyền mới quá lâu | Tách cửa sổ cấp mới, báo giá, quyền đơn và hạn tiền |
| Giờ bấm nút của khách là bằng chứng kịp hạn | Yêu cầu được nhận sau đóng vẫn dùng mã | Dùng thời điểm phân xử đã chốt, có ca biên |
| Thấy mã hợp lệ là đã giữ lượt | Bán vượt quỹ hoặc khách khác bị mất lượt không có giao dịch | Phân biệt xem trước và giữ thật |
| Đơn đã có thì có thể sửa bao nhiêu cũng được | Mở rộng mã hết hạn cho lượng/chủ thể chưa được cam kết | Định nghĩa phạm vi quyền và xử lý thay đổi riêng |
| Tải lại trang sẽ được thêm thời gian | Giữ hàng và mã vô hạn | Giữ nguyên D trừ quyết định gia hạn có căn cứ |
| Mọi callback tới sau D đều là tiền đến muộn | Từ chối tiền đã thu kịp hoặc thu lại khách | Đối chiếu thời điểm nguồn và trạng thái phân xử của đơn |
| Chưa thấy tiền nghĩa là thất bại | Thu hoặc hoàn lặp khi kết quả cũ đang tới | Có trạng thái chưa rõ, tham chiếu và hạn đối soát |
| Tiền tới làm sống lại đơn đã kết thúc | Bán trùng chiếc cuối và cấp lại mã đã đóng | Khắc phục tiền riêng, không phục hồi tự động |
| Giải phóng lượt nghĩa là chương trình mở lại | Cấp mới sau giờ đóng | Kiểm cả cửa sổ và tài nguyên, không chỉ bộ đếm |
| Một lần thu và một thông báo thu là cùng khái niệm | Nhân đôi tiền hoặc bỏ mất khoản thu khác | Nhận diện nguồn/tham chiếu/nội dung và đối soát từng khoản |
| Hoàn sau mua phải xét mã còn hạn không | Hoàn sai giá trị đã trả hoặc thu hồi ưu đãi phần giữ | Dùng phân bổ lịch sử và chính sách sau mua |
| Gửi lệnh hoàn là đã xong nghĩa vụ | Báo sai tiền khách và tạo hoàn trùng khi chờ | Theo dõi nghĩa vụ, lần xử lý, kết quả và quyền đang chờ |

## Bài thực hành

Các bài sau độc lập với nhau và với nhánh H/L. Khi câu hỏi không nêu, không tự thêm thuế, phí hay chương trình khác. Hãy viết kết quả nghiệp vụ quan sát được trước khi mở phần tự đối chiếu.

### Bài 1. Mã đóng lúc 18:00 và ba loại bằng chứng

Cửa hàng nhận quyền mới trong `[17:00,18:00)`. Bản xem trước không giữ quyền. Đơn được nhận có hạn riêng năm phút; thời điểm thu hợp lệ phải trước hạn riêng, không gồm dấu bằng. Các yêu cầu đều đủ hàng, quỹ và điều kiện khác.

1. K1 xem trước lúc 17:59:40, bấm đặt lúc 17:59:59 nhưng được phân xử 18:00:01. Kết luận gì trước khi được thu tổng không mã?
2. K2 đã được nhận đơn O2 lúc 17:59:58, hạn riêng 18:04:58. K2 mở lại O2 lúc 18:01. Có xóa mã không?
3. Cùng mã yêu cầu của O2 được gửi lại lúc 18:02 với cùng nội dung. Có thêm năm phút không? Nếu đổi lượng thì sao?
4. Nguồn thu đủ tiền lúc đúng 18:04:58. Có thuộc khoảng hợp lệ không?

<details>
<summary>Tự đối chiếu bài 1</summary>

1. K1 chưa có quyền cũ và quyết định nhận mới sau đóng, nên không được nhận ưu đãi. Phải tính lại, nêu tổng và chờ K1 xác nhận phương án mới trước khi tạo đơn/thu tổng cao hơn.
2. Không xóa chỉ vì giờ chương trình đã qua. O2 còn quyền tới hạn riêng cho đúng phạm vi đã nhận; mở lại đơn không phải tạo lần dùng mới.
3. Không thêm thời gian; trả cùng O2 và hạn 18:04:58. Đổi lượng với cùng mã yêu cầu là xung đột nội dung, không được mở rộng quyền cũ.
4. Không. Khoảng được định nghĩa là trước 18:04:58. Việc có tiền thực vẫn phải được ghi nhận và xử lý theo chính sách khắc phục, không biến thành một khoản tiền bị bỏ qua.

</details>

### Bài 2. Hoàn một phần sau khi chương trình đã kết thúc

Giỏ độc lập có hai A giá 250.000đ/chiếc và một B giá 500.000đ. Mã giảm cố định 100.000đ cho giỏ đủ 900.000đ tiền hàng, phân bổ theo giá trị. Không phí và không thuế cộng thêm. Đơn O3 được nhận, trả đủ và giao đủ; chính sách bảo lưu phân bổ của phần giữ lại. Khi mã đã hết hạn từ nhiều ngày trước, khách được chấp thuận trả một A. Chưa có hoàn nào.

1. Tính giảm và thực trả của từng dòng, rồi số tiền của một A.
2. Nếu giỏ chưa được nhận mà bỏ một A, mã còn mở và không có ưu đãi khác, tổng mới là bao nhiêu?
3. Với O3 đã mua, hoàn một A bao nhiêu? Tiền còn giữ bao nhiêu? Có chạy lại ngưỡng không?
4. Khi yêu cầu hoàn đang chờ, khách gửi lại cùng yêu cầu; sau đó nguồn gửi thành công hai lần. Cần giữ những kết quả nào?

<details>
<summary>Tự đối chiếu bài 2</summary>

1. A có giá trị dòng 500.000đ và B 500.000đ, mỗi dòng nhận giảm 50.000đ. A thực trả 450.000đ cho hai chiếc, một A 225.000đ; B thực trả 450.000đ. Tổng 900.000đ.
2. Giỏ mới còn một A và một B, tiền hàng 750.000đ, dưới 900.000đ nên không có mã. Tổng mới 750.000đ cần được khách xác nhận cho giao dịch mới. Đây là nhánh độc lập, không phải công thức hoàn O3.
3. O3 hoàn 225.000đ; phần giữ 675.000đ gồm A 225.000đ và B 450.000đ. Không chạy lại ngưỡng hay giá hiện hành cho đơn lịch sử. 225.000đ + 675.000đ = 900.000đ.
4. Một nghĩa vụ hoàn gắn lượng một A, một tham chiếu thực hiện cho nghĩa vụ đó và một kết quả thành công 225.000đ. Lúc chưa rõ không tạo thêm hoàn; thông báo thành công lặp không tăng lũy kế hoặc lượng đã trả. Khôi phục lượt mã, nếu có, phải theo luật riêng; đề không cho phép nên không tự khôi phục.

</details>

### Bài 3. Tới hạn, tranh chiếc cuối và một kết quả tiền đến muộn

O4 đã được nhận trước giờ đóng chương trình, giữ một A cuối cùng và tổng 600.000đ tới D = 11:05:00. Tại D không mở lần trả mới; nếu có lần cũ chưa rõ thì giữ tài nguyên để xác minh tới 11:07:00. Nếu chưa có kết quả đủ căn cứ, chính sách cửa hàng là kết thúc cuối cùng O4 tại mốc đó, không phục hồi tự động; tiền phát hiện sau kết thúc được ghi nhận và theo dõi hoàn đủ. Chỉ chấp nhận tiền thu trước D trong khi O4 chưa kết thúc cuối cùng. Các nhánh sau độc lập.

1. P4 thu đủ lúc 11:04:59, thông báo tới 11:05:30. O4 đang xác minh. Kết quả đơn và tồn thế nào?
2. Nhánh khác: lúc 11:07:00 O4 đã kết thúc, A được bán cho O5. Lúc 11:07:10 mới phát hiện thu đủ 600.000đ của P4. Có lấy lại A hoặc phục hồi O4 không? Tiền xử lý thế nào?
3. Cùng kết quả P4 gửi thêm hai lần. Bằng chứng tối thiểu nào ngăn ghi thêm tiền? Nếu là tham chiếu thu khác thật sự thì sao?
4. Một yêu cầu mới muốn dùng mã vì quyền O4 vừa được giải phóng, nhưng chương trình đã đóng. Có được dùng không?

<details>
<summary>Tự đối chiếu bài 3</summary>

1. Khi đối chiếu đúng nguồn, đơn, số tiền và tham chiếu, P4 có thời điểm thu trước D và O4 chưa kết thúc nên được nhận. Chuyển giữ A sang thực hiện O4; tác vụ dọn hạn cũ không được giải phóng A sau đó.
2. Không lấy lại A của O5 và không tự phục hồi O4. Ghi khoản thu thực 600.000đ, một nghĩa vụ hoàn đủ theo chính sách nhánh và theo dõi tới xác nhận. Chưa có xác nhận hoàn thì không báo đã hoàn. Đây không phải hoàn một phần của đơn đã giao.
3. Cần nguồn/tham chiếu của khoản tiền, liên kết nghĩa vụ và kết quả đã ghi. Cùng khoản không tăng thu; tham chiếu thu thực khác phải được đối soát riêng chứ không bị bỏ như bản sao chỉ vì cùng O4.
4. Không. Tài nguyên sẵn lại và cửa sổ cấp mới còn mở là hai điều kiện độc lập. Hàng có thể được bán theo giao dịch khác nhưng mã đã đóng không tự mở lại.

</details>

### Bài 4. Sổ tài nguyên sau cuộc đua và sau giờ đóng

Cửa hàng bán X giá 600.000đ/chiếc, không phí, không thuế cộng thêm và không ưu đãi khác. Mã SHOP50 giảm cố định 50.000đ cho tiền hàng từ 500.000đ, chỉ cấp mới trong [20:00,21:00), giờ Việt Nam. Chỉ giữ quyền khi nhận đơn thành công; phải giữ đồng thời hàng, một lượt và 50.000đ quỹ. Ban đầu còn đúng một X, một lượt và 50.000đ quỹ. Hai khách K6, K7 đều có giỏ một X. Yêu cầu R7 thắng điểm phân xử lúc 20:59:59 và được nhận thành O7; R6 cùng đến nhưng thua do không đủ tài nguyên. Hạn trả của O7 là D7 = 21:04:59, không nhận tiền đúng D7. O7 không khởi tạo lần trả nào; nguồn xác minh không có khoản thu. Chính sách kết thúc cuối cùng O7 ngay D7, giải phóng tất cả quyền giữ đúng một lần; giải phóng không mở lại cửa sổ cấp mới. Các thông tin này đủ cho cả bốn yêu cầu, không cần dùng dữ kiện O1.

1. Lập sổ ngay sau điểm phân xử, nêu đơn được nhận, tổng phải trả, X khả dụng/đang giữ, lượt khả dụng/đang giữ và quỹ khả dụng/đang giữ. R6 có được nhận đơn 550.000đ không?
2. Lúc 21:00:05, R7 gửi lại cùng nội dung; một lần khác R7 bị đổi thành hai X. Nêu hai kết quả và D7 tương ứng; có được cộng thêm thời gian không?
3. O7 kết thúc tại D7, tác vụ kết thúc gửi lại thêm hai lần. Lập sổ sau kết thúc và chỉ ra một chỉ báo phát hiện giải phóng lặp.
4. Lúc 21:05:00, K6 gửi yêu cầu mới R8 cho một X khi hàng chưa ai khác lấy. Được giảm bao nhiêu, tổng bao nhiêu và điều kiện nào phải có trước khi nhận đơn hoặc thu tiền? Vì sao lượt/quỹ được trả không đủ để dùng SHOP50?

<details>
<summary>Tự đối chiếu bài 4</summary>

1. Chỉ có O7 được nhận, phải trả 550.000đ. X khả dụng 0/giữ 1; lượt khả dụng 0/giữ 1; quỹ khả dụng 0đ/giữ 50.000đ. R6 không có đơn được nhận 550.000đ vì không thể bảo đảm đủ tài nguyên. Không tự nhận một phương án giá khác thay K6.
2. Cùng nội dung trả đúng O7, D7 vẫn 21:04:59; không giữ thêm hoặc tạo thêm đơn. Cùng R7 nhưng hai X là xung đột nội dung, không mở rộng O7. Việc phát hiện xung đột không làm mất quyền O7 đã có và không dời D7.
3. O7 kết thúc; X khả dụng 1/giữ 0; lượt được giải phóng về sổ khả dụng 1/giữ 0; quỹ khả dụng 50.000đ/giữ 0đ. Cửa sổ cấp mới vẫn đóng. Tác vụ lặp không đổi sổ; nếu X khả dụng lên 2, lượt lên 2 hoặc quỹ lên 100.000đ là bằng chứng giải phóng lặp. Không có khoản thu nên không phát sinh nghĩa vụ hoàn giả định.
4. SHOP50 không được áp dụng; tiền hàng và tổng mới đều 600.000đ. Phải trình bày việc mất khoản giảm 50.000đ, chờ K6 xác nhận 600.000đ, kiểm lại tồn hiện hành và nhận lần mua mới trước khi yêu cầu thu theo tổng đó. Lượt/quỹ còn lại không thỏa điều kiện thời gian; không lấy quyền của O7 đã kết thúc để cấp cho R8.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao mã còn hợp lệ khi xem giỏ không chứng minh khách đã có quyền dùng sau giờ đóng?
2. Hạn chương trình, hạn báo giá và hạn thanh toán đơn khác nhau ở quyết định nào?
3. Vì sao thông báo thu tới sau D vẫn có thể được chấp nhận, còn thu đúng D lại không kịp trong chính sách mẫu?
4. Sau kết thúc cuối cùng, cần xử lý gì nếu phát hiện khoản thu thực cho đúng đơn cũ?
5. Cần phân biệt những gì giữa gửi lại yêu cầu cùng nội dung, đổi nội dung và một khoản thu thực khác?
6. Vì sao trả một A ở O1 được hoàn 270.000đ thay vì chạy lại ngưỡng mã trên phần giỏ còn lại?

<details>
<summary>Đáp án và giải thích câu hỏi tự kiểm tra</summary>

1. Xem giỏ chỉ chứng minh điều kiện tại lúc xem. Trong chính sách giữ tại nhận đơn, chưa có mã quyền gắn phạm vi, hạn giữ, lượt, quỹ và hàng thì chưa có cam kết để bảo lưu sau giờ đóng.
2. Hạn chương trình đóng việc tạo quyền mới; hạn báo giá đóng việc dùng bản tính cũ; hạn thanh toán đóng cửa sổ trả của đơn đã nhận. Hết một mốc không tự thay đổi hai mốc kia, nên cần căn cứ riêng cho tính lại, từ chối cấp mới hoặc kết thúc giữ.
3. Phải so thời điểm thu được nguồn có thẩm quyền xác nhận với khoảng hợp lệ, rồi kiểm đơn chưa kết thúc cuối cùng. P1 thu trước D nhưng báo trong khoảng xác minh đáp ứng hai điều kiện; thu đúng D không thuộc khoảng trước D. Giờ tới của callback không thay thế giờ thu.
4. Ghi nhận khoản tiền thật, liên kết tham chiếu và lập/đối soát nghĩa vụ hoàn theo chính sách khắc phục; theo dõi tới kết quả. Không tự phục hồi đơn, lấy lại hàng đã cấp cho người khác hay báo đã hoàn khi mới gửi yêu cầu.
5. Cùng yêu cầu và nội dung trả kết quả cũ, không lặp tác động; cùng yêu cầu khác nội dung là xung đột; khoản thu có nguồn/tham chiếu khác thực sự là tiền cần đối soát riêng. Mã đơn giống nhau không đủ kết luận mọi thông báo đều là một khoản tiền.
6. O1 đã chốt phân bổ 60.000đ cho hai A, mỗi A thực trả 270.000đ; chính sách bảo lưu ưu đãi phần giữ lại. Đơn lịch sử không phải giỏ mua mới nên không xét lại ngưỡng; hoàn 270.000đ cộng phần giữ 630.000đ đúng 900.000đ đã trả.

</details>

## Checklist nghiệm thu

- [ ] Ghi múi giờ, sự kiện có thẩm quyền và dấu bằng cho cửa sổ cấp mới cùng từng hạn riêng.
- [ ] Phân biệt xem trước và giữ thật; chỉ ra khách/giỏ/đơn và phạm vi được quyền bảo lưu.
- [ ] Có ca sát trước, đúng và sát sau giờ đóng; không dùng giờ thiết bị khách để quyết định.
- [ ] Giỏ mất mã phải hiện tổng mới và chờ xác nhận, không tự thu phần tăng.
- [ ] Hai khách tranh tài nguyên cuối không thể cùng được nhận đủ hàng, lượt hoặc quỹ cuối.
- [ ] Yêu cầu cùng nội dung trả cùng đơn/hạn; yêu cầu khác nội dung bị xử lý xung đột, không lặp tác động.
- [ ] Đơn cũ không bị xóa giảm vì mã đóng; tải lại và đổi màn hình không dời hạn thanh toán.
- [ ] Định nghĩa hữu hạn khoảng xác minh, chặn lần trả mới và không giải phóng hàng trước quyết định cuối cần giữ hàng.
- [ ] Phân biệt thời điểm thu với lúc nhận biết; kiểm nguồn, tham chiếu, số tiền và thứ tự quyết định.
- [ ] Tiền phát hiện sau kết thúc có hồ sơ nghĩa vụ khắc phục/hoàn, không tự phục hồi đơn hoặc bỏ qua tiền.
- [ ] Hoàn một phần truy được phân bổ lịch sử, lượng được trả và lũy kế; thông báo lặp không tăng số hoàn.
- [ ] Sổ tài nguyên không vượt lượng/quỹ ban đầu sau giải phóng lặp, và trả tài nguyên không tự mở mã đã đóng.

### Kết luận và gói bàn giao

Một đặc tả tốt không hỏi riêng “mã đã hết hạn chưa” mà hỏi quyền nào đã kết thúc, quyền nào đã được cam kết và nghĩa vụ tiền nào vẫn còn. Bộ bàn giao cần hợp đồng thời gian, các trạng thái có ý nghĩa, dữ liệu biên, bảng quyết định, căn cứ phân bổ tiền từng dòng và bằng chứng thứ tự giữa nhận tiền với kết thúc quyền. Khi nối được những phần đó, cửa hàng mới vừa chặn lần dùng mới sau đóng, vừa không làm mất quyền hợp lệ của đơn cũ và không hoàn sai tiền của một phần đơn.

## Tài liệu tham khảo

Các nguồn chính thức dưới đây giúp đối chiếu khái niệm với một nền tảng thanh toán cụ thể, không quy định thay hợp đồng nghiệp vụ của cửa hàng Mộc. Các mốc bảy phút, hai phút xác minh, cách giữ tài nguyên và bảo lưu phân bổ trong bài là chính sách mẫu cần được phê duyệt riêng.

1. [Stripe — Add discounts](https://docs.stripe.com/payments/checkout/discounts.md?ui=full-page): mô tả coupon, promotion code, phạm vi sản phẩm, giới hạn số lần và hạn áp dụng; dùng để đối chiếu điều kiện tạo quyền ưu đãi mới.
2. [Stripe — Receive Stripe events in your webhook endpoint](https://docs.stripe.com/webhooks): mô tả thông báo bất đồng bộ, giao lại và không bảo đảm thứ tự; làm căn cứ tách kết quả nghiệp vụ khỏi thứ tự callback tới.
3. [Stripe — Idempotent requests](https://docs.stripe.com/api/idempotent_requests): giải thích gửi lại an toàn và so khớp tham số; tham khảo để phân biệt gửi lại cùng ý nghĩa với nội dung thay đổi, không thay sổ quyền cấp đơn của cửa hàng.
4. [Stripe — Refund and cancel payments](https://docs.stripe.com/refunds): mô tả hoàn toàn phần/một phần cùng trạng thái hoàn; hỗ trợ phân biệt nghĩa vụ hoàn, yêu cầu đã gửi và kết quả thành công.
