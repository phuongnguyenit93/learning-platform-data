# Xử lý nhiều mức giá cùng có hiệu lực theo thứ tự ưu tiên đã chọn

> **Trọng tâm:** Chọn đúng một giá bán nền từ các ứng viên đang cùng có hiệu lực cho một lựa chọn mua cụ thể. **Nguyên tắc cốt lõi:** Xác minh quyền và ngữ cảnh trước khi phân xử ưu tiên, tách giá thắng khỏi ưu đãi kết hợp và bảo toàn phân bổ tiền đã chấp nhận khi hủy hoặc hoàn từng phần.

## Mục tiêu học tập

- Phân loại giá bán thay thế, ưu đãi kết hợp và giá dùng để tham chiếu để không trừ tiền nhiều lần.
- Thiết kế hồ sơ ứng viên và bảng ưu tiên có phạm vi, điều kiện lượng, thời hạn và cách xử lý đồng hạng kiểm chứng được.
- Xác định kết quả khi quyền dùng giá chưa rõ, ứng viên lỗi hoặc phản hồi đến từ phiên bản giỏ cũ.
- Tính giá từng dòng, phân bổ voucher và nghĩa vụ hoàn một phần theo căn cứ của đúng giao dịch.
- Viết ca nghiệm thu cho mốc đổi giá, tranh chiếc cuối và yêu cầu gửi lại mà không tạo thêm giữ tồn hoặc khoản thu/hoàn.

Một biến thể có thể đồng thời có giá niêm yết, giá trên website, giá thành viên, giá theo hợp đồng và giá của một đợt bán ngắn. “Cùng có hiệu lực” chưa có nghĩa là cùng được dùng để tính tiền. Cửa hàng phải chọn được một giá bán nền cho đúng người mua, số lượng và thời điểm, rồi mới xét các ưu đãi được phép áp tiếp. Nếu mỗi màn hình tự chọn một mức khác nhau, khách có thể thấy đúng từng bảng giá nhưng vẫn nhận một giao dịch sai.

Bài học tập trung vào cách phân xử giữa các **ứng viên giá bán thay thế nhau** trong thương mại điện tử. Thứ tự ưu tiên là một quyết định nghiệp vụ cần được công bố và kiểm chứng, không phải phép tìm giá thấp nhất mặc định. Các mức giá, mã, mốc thời gian và chính sách trong bài là dữ kiện giả định để thực hành; không mô tả mặc định của một nền tảng hay kết luận về nghĩa vụ pháp lý của cửa hàng.

## 1. Chốt chính xác thứ đang được ưu tiên

### 1.1. Một giá bán nền không đồng nghĩa một số tiền cuối cùng

Cần phân biệt ít nhất bốn con số:

| Khái niệm | Vai trò | Ví dụ với một đơn vị A |
|---|---|---:|
| Giá tham chiếu | Thông tin so sánh nếu được phép công bố; không tự là giá phải thu | 320.000đ |
| Giá bán nền được chọn | Giá thắng sau phân xử giữa các bảng giá thay thế | 290.000đ |
| Tiền hàng sau ưu đãi | Giá bán nền trừ phần ưu đãi được phép phân bổ cho đơn vị đó | 261.000đ |
| Tổng phải thanh toán | Tiền hàng của mọi dòng cộng/trừ các cấu phần khác được xác định riêng | Tính ở cấp giỏ/đơn |

Không gọi toàn bộ bốn số này là “giá cuối”. Một mức 280.000đ có thể là ứng viên giá bán đang thua ưu tiên, không phải khoản giảm 10.000đ được phép trừ tiếp từ mức 290.000đ. Ngược lại, một voucher hợp lệ có thể được áp lên giá đã chọn nếu chính sách cho phép. Hai thao tác thuộc hai nhóm quy tắc khác nhau.

### 1.2. Đơn vị phân xử là một lựa chọn mua cụ thể

Tối thiểu phải biết:

- Mã sản phẩm, mã biến thể và nhà bán/đề xuất bán nếu cùng biến thể có nhiều nhà bán.
- Đơn vị bán, quy cách, số lượng được dùng xét bậc giá và tiền tệ.
- Kênh bán, thị trường hoặc vùng giá đã xác định, người mua và quyền nhóm khách liên quan.
- Thời điểm quyết định, phiên bản chính sách và các điều kiện đi kèm giá.

Giá của A màu đen không được dùng cho A màu trắng chỉ vì cùng sản phẩm cha. Giá một thùng không được so trực tiếp với giá một chai. Giá của nhà bán S1 không làm giảm số tiền phải trả cho đề xuất của S2. Phải chuẩn hóa đúng đối tượng trước khi hỏi quy tắc nào đứng trước.

### 1.3. Không trộn ưu tiên giá với quyền được mua

Một quy tắc giá khớp không chứng minh khách được đặt hàng. Điều kiện mở bán, khả năng giao, tồn được bán và hạn mức mua vẫn là các cửa kiểm tra độc lập. Giá hợp đồng thắng không cho phép vượt một lệnh chặn giao. Khách nhìn thấy mức 290.000đ trên giỏ không đồng nghĩa đã được giữ chiếc cuối ở mức đó.

Trong bài, **giá chấp nhận** là giá đã được cửa hàng dùng tại điểm tiếp nhận đơn và lưu cùng dòng đơn. Giá xem trước trong tìm kiếm, trang chi tiết hoặc giỏ chỉ là kết quả tạm theo dữ kiện ở lần tính đó, trừ khi có một cam kết giữ giá riêng được định nghĩa rõ.

## 2. Thiết kế hồ sơ ứng viên giá để có thể phân xử

Một bản ghi chỉ có `SKU + số tiền + ngày hiệu lực` là chưa đủ. Khi nhiều nguồn cùng tác động, mỗi ứng viên cần một hợp đồng áp dụng đủ rõ.

| Nhóm thông tin | Nội dung phải chốt | Sai lệch cần ngăn |
|---|---|---|
| Định danh | Mã quy tắc, phiên bản bất biến, trạng thái công bố | Ghi đè quy tắc cũ rồi không giải thích được đơn đã nhận |
| Đối tượng bán | Biến thể, nhà bán, đơn vị, tiền tệ, vùng giá | Chọn mức rẻ của một lựa chọn khác |
| Đối tượng mua | Khách cụ thể, nhóm khách và nguồn chứng minh quyền | Khách tự gửi nhãn Gold rồi được hưởng giá |
| Điều kiện lượng | Lượng gộp, ngưỡng, cách tính toàn bộ hay lũy tiến | Tách cùng SKU thành hai dòng để đổi kết quả |
| Thời gian | Bắt đầu, kết thúc, múi giờ và điểm xét | Hai nguồn dùng hai đồng hồ hoặc hiểu khác dấu bằng |
| Vị trí ưu tiên | Nhóm giá, số ưu tiên, chính sách phân xử đồng hạng | Mỗi lần phản hồi chọn một nguồn khác nhau |
| Kết quả tiền | Đơn giá được chọn, cách làm tròn, phạm vi thuế/phí | Có số tiền nhưng không biết bao gồm những gì |
| Quyền kết hợp | Được/không được dùng ưu đãi dòng, voucher, ưu đãi giỏ | Vô tình giảm tiếp một giá đã loại trừ khuyến mãi |
| Kiểm soát | Điều kiện công bố, giới hạn hợp lệ, người phê duyệt | Một lỗi nhập liệu trở thành giá được thu |

Điều kiện nhóm khách là dữ liệu của lần quyết định, không phải kết luận vĩnh viễn về tài khoản. Nếu quyền thành viên chỉ có hiệu lực đến một thời điểm, cần lưu phiên bản hoặc bằng chứng quyền dùng khi đơn được chấp nhận. Việc quyền đó đổi sau mua không đủ để tự tính lại đơn cũ.

Quy tắc giá có thể chọn một số tiền cố định hoặc dùng công thức được cho phép. Với công thức, cần nêu rõ cơ sở tính. “Giảm 5% theo giá chuẩn” khác với “giá hợp đồng bằng 95% giá kênh đang có hiệu lực”. Dạng phụ thuộc thứ hai còn phải kiểm soát vòng lặp; không được để giá kênh lại tham chiếu ngược giá hợp đồng.

## 3. Chính sách ưu tiên: chọn trước, rồi áp nhất quán

### 3.1. Bảng giả định dùng xuyên suốt

Cửa hàng Mộc bán biến thể bình A500 trên website, đơn vị chiếc, tiền tệ VND. Các giá dưới đây cùng có thể khớp vào buổi sáng ngày 20/12/2026. Toàn bộ con số tiền hàng trong bài được hiểu là số khách phải trả trước voucher; không có khoản thuế hoặc phí nào được cộng riêng trong các ca tính.

Quy ước của cửa hàng: **số ưu tiên nhỏ hơn đứng trước**. Mỗi dòng giỏ chọn đúng một ứng viên giá bán nền. Giá thắng áp cho toàn bộ lượng chuẩn hóa của dòng, không chia lũy tiến. Quy tắc lượng lấy tổng số A500 cùng nhà bán, cùng đơn vị và cùng ngữ cảnh mua trong giỏ; không tính hàng tặng. Không cho phép khách tách hai dòng giống nhau để tạo hai nhóm lượng độc lập.

| Mã/phiên bản | Ứng viên cho A500 | Điều kiện thêm ngoài đúng SKU/đơn vị/VND | Hiệu lực, UTC+07:00 | Ưu tiên | Đơn giá |
|---|---|---|---|---:|---:|
| P-CONTRACT/v1 | Giá hợp đồng | Khách C-018, kênh website | [00:00 20/12; 00:00 21/12) | 10 | 290.000đ |
| P-FLASH/v1 | Giá đợt bán ngắn | Website, mọi người mua đã được phép đặt | [09:00 20/12; 12:00 20/12) | 20 | 280.000đ |
| P-QTY/v1 | Giá lượng lớn | Website, tổng A500 từ 3 chiếc | [00:00 20/12; 00:00 21/12) | 25 | 270.000đ |
| P-GOLD/v1 | Giá Gold | Quyền Gold còn hiệu lực tại điểm xét | [00:00 20/12; 00:00 21/12) | 30 | 295.000đ |
| P-WEB/v1 | Giá kênh | Website | [00:00 20/12; 00:00 21/12) | 40 | 310.000đ |
| P-BASE/v1 | Giá chuẩn | Không có điều kiện khách riêng | [00:00 20/12; 00:00 21/12) | 90 | 320.000đ |

Giá P-BASE là phương án dự phòng đã được công bố cho đúng đối tượng, không phải quyền tự lấy một giá bất kỳ khi nguồn giá khác lỗi. Biến thể khác, tiền tệ khác hoặc ngoài thời gian của bảng phải có quy tắc hợp lệ riêng; không tìm thấy ứng viên thì chưa xác định được giá để nhận đơn.

Trong dữ kiện này, cả sáu giá đều cho phép voucher GIAM78 ở mục 8 nếu các điều kiện voucher thỏa. Điều đó là một chính sách riêng, không suy ra từ thứ tự ưu tiên. Thay đổi quyền kết hợp cũng phải tạo phiên bản mới của quy tắc hoặc chính sách liên quan.

### 3.2. “Ưu tiên hợp đồng” có thể cho ra số tiền cao hơn

Lúc 10:00, C-018 có quyền Gold và mua hai A500. Các ứng viên khớp là P-CONTRACT, P-FLASH, P-GOLD, P-WEB và P-BASE. P-QTY không khớp vì lượng bằng hai. Kết quả là P-CONTRACT/v1, 290.000đ/chiếc, dù P-FLASH thấp hơn.

Nếu C-018 mua ba chiếc lúc 10:00, P-QTY cũng khớp nhưng vẫn thua P-CONTRACT. Tiền hàng A là 870.000đ, không phải 810.000đ. Nếu cửa hàng muốn bảo đảm khách hợp đồng luôn nhận giá thấp nhất, phải chọn một chính sách khác, chẳng hạn “lấy thấp nhất trong tập được phép” hoặc sửa quan hệ ưu tiên trước khi công bố. Không để ứng dụng tự đoán ý định đó.

Một thứ tự dễ giải thích không nhất thiết là chính sách tốt nhất về thương mại. Bài học không khẳng định hợp đồng luôn phải đứng trước đợt bán ngắn. Yêu cầu là chính sách đã chọn phải nhất quán giữa giao diện, phép tính, chứng từ và các ca nghiệm thu; người mua cần được thông báo phù hợp về điều kiện thực sự áp dụng.

### 3.3. Định nghĩa “không cộng dồn” đủ chính xác

“Không cộng dồn giá” trong bảng nghĩa là không lấy 320.000đ rồi lần lượt trừ chênh lệch để đạt 290.000đ, 280.000đ và 270.000đ. Chỉ đơn giá của ứng viên thắng đi vào tiền hàng. Các ứng viên thua vẫn có thể được giữ trong dấu vết để giải thích, nhưng không tạo thêm quyền giảm tiền.

Một giá thắng nhưng cấm voucher không được bỏ đi để chọn một ứng viên vốn thua ưu tiên chỉ vì cách đó có tổng thanh toán hấp dẫn hơn. Nếu nghiệp vụ cho phép “chọn phương án có lợi nhất gồm cả giá và ưu đãi”, đó là một bài toán tối ưu theo tổ hợp cần đặc tả riêng: tập tổ hợp hợp lệ, căn cứ so sánh, giới hạn và cách giải thích. Không lén thay chính sách ưu tiên tuần tự bằng tối ưu tổng tiền.

## 4. Từ tập quy tắc đến kết quả có thẩm quyền

### 4.1. Bốn bước cần tách được trong kết quả

1. **Xác định ngữ cảnh:** gom đúng lượng, xác minh khách/quyền, lấy cùng phiên bản giá và thời điểm xét.
2. **Đánh giá ứng viên:** mỗi quy tắc có kết luận khớp, không khớp, chưa đủ dữ kiện hoặc lỗi dữ liệu; kèm lý do.
3. **Phân xử:** lấy ứng viên khớp có ưu tiên cao nhất theo chính sách, kiểm tra đồng hạng và điều kiện kiểm soát.
4. **Tính và trình bày:** nhân lượng, áp ưu đãi hợp lệ ở bước riêng, phân bổ, hiển thị chênh lệch và chốt cùng quyết định nhận đơn.

Có thể tối ưu cách thực hiện nội bộ nhưng không làm thay đổi hợp đồng kết quả. Nếu dừng sau ứng viên chắc chắn thắng, các quy tắc chưa xét phải được ghi là **chưa đánh giá**, không phải “không khớp”. Khi cần giải thích đầy đủ, phải đánh giá theo cùng ảnh chụp dữ kiện để tránh ghép kết quả từ nhiều thời điểm.

### 4.2. Phân biệt không khớp, không có giá và không biết

| Trường hợp | Ý nghĩa | Kết quả cho phép |
|---|---|---|
| Khách được xác minh không phải C-018 | P-CONTRACT không khớp | Xét các ứng viên còn lại |
| Tài khoản đã đăng nhập nhưng nguồn xác minh khách chưa trả lời | Chưa biết P-CONTRACT có khớp không | Không được coi là khách thường chỉ để tính tiếp |
| P-CONTRACT khớp nhưng đơn giá sai tiền tệ hoặc thiếu giá trị | Dữ liệu ứng viên lỗi | Chặn quyết định giá theo chính sách lỗi; không che bằng P-BASE |
| Không có ứng viên hợp lệ cho SKU và thời điểm | Không có giá để bán | Chưa nhận dòng; báo không xác định được giá hiện hành |
| Có giá chắc chắn thắng và chỉ một ứng viên ưu tiên thấp hơn chưa rõ | Ứng viên chưa rõ không thể đổi người thắng | Có thể chọn giá thắng nếu mọi phụ thuộc khác đã đủ và chính sách cho phép |
| Có ứng viên ưu tiên cao hơn hoặc đồng hạng chưa rõ | Chưa bảo đảm kết quả phân xử | Chưa nhận đơn với một giá suy đoán |

Ví dụ P-FLASH ưu tiên 20 đã khớp; quyền Gold ưu tiên 30 chưa rõ và không ảnh hưởng voucher hay điều kiện mua khác. Quyền Gold không thể làm P-FLASH thua trong bảng này, nên chỉ thiếu dữ kiện đó không bắt buộc chặn chọn P-FLASH. Tuy nhiên, nếu chính khách có thể là C-018 mà chưa xác minh được, ứng viên ưu tiên 10 có thể thắng; không được thu theo P-FLASH rồi mong đối soát sau.

Không sử dụng giá trị tiền 0 thay cho trạng thái chưa xác định. “Hàng tặng” cần loại dòng và chính sách riêng. Trong mô hình bán hàng của bài, giá đơn vị phải dương; giá âm, thiếu đơn vị hoặc không đúng tiền tệ là dữ liệu không hợp lệ, không phải một ưu đãi tốt hơn.

### 4.3. Đồng hạng phải có chính sách, không dựa thứ tự phản hồi

Nếu hai quy tắc cùng khớp, cùng ưu tiên nhưng cho kết quả khác, có ba hướng cần lựa chọn trước khi triển khai:

- Chặn công bố cấu hình chồng lấn khi không có quy tắc phân xử thứ hai.
- Dùng một khóa phụ có ý nghĩa đã thống nhất, ví dụ mức ưu tiên phụ được khai báo trong chính sách.
- Cho phép so sánh một thuộc tính cụ thể như “thấp nhất” nhưng chỉ trong đúng nhóm đồng hạng đã được phê duyệt.

**Chính sách của ca Mộc:** không cho phép hai ứng viên cùng ưu tiên cùng khớp mà khác kết quả. Kiểm tra trước công bố; nếu vẫn phát sinh lúc chạy thì trả `PRICE_CONFLICT`, không nhận dòng với giá tự chọn. Thứ tự tải file, mã tăng dần, bản ghi mới hơn hoặc nguồn trả lời nhanh hơn không được dùng làm khóa phụ bí mật.

Cùng số tiền cũng chưa chứng minh hai quy tắc tương đương. Một quy tắc 280.000đ cho phép GIAM78 còn một quy tắc 280.000đ cấm voucher sẽ cho tổng tiền và quyền hoàn khác nhau. Phải so cả kết quả nghiệp vụ, không chỉ so đơn giá. Bản sao kỹ thuật của đúng cùng mã/phiên bản có thể khử trùng; hai chính sách riêng không được tùy tiện gộp.

## 5. Thời gian, lượng và phạm vi: ba nguồn xung đột thường gặp

### 5.1. Dùng khoảng thời gian nửa mở và một điểm xét rõ

Bảng ví dụ dùng khoảng `[bắt đầu; kết thúc)`: đúng 09:00 được áp P-FLASH; đúng 12:00 thì P-FLASH hết hiệu lực. Thời gian đều là UTC+07:00. Một lần chấp nhận giỏ dùng một thời điểm quyết định có thẩm quyền và một ảnh chụp chính sách nhất quán, không để A xét trước 12:00 còn B xét sau 12:00 vì hai lời gọi tuần tự.

Giỏ mở lúc 11:59:59 chưa đủ để giữ giá 280.000đ. Nếu điểm chấp nhận là 12:00:00 và không có cam kết giữ giá, phải tính lại. Với khách Gold mua hai A500, P-GOLD/v1 thắng 295.000đ/chiếc. Thông điệp nên nêu giá thay đổi và yêu cầu xác nhận tổng mới, không tự tạo đơn với 590.000đ khi khách vừa đồng ý 560.000đ.

Giá có hiệu lực không tự chứa đầy đủ chính sách giữ giá. Cần chọn một trong hai hợp đồng, hoặc định nghĩa rõ phạm vi cho từng loại:

| Hợp đồng | Quyền của kết quả xem trước | Điều phải kiểm tra tại nhận đơn |
|---|---|---|
| Tính lại tại chấp nhận, dùng trong ca Mộc | Không bảo đảm giữ giá; thời hạn hiển thị chỉ giúp kiểm soát dữ liệu cũ | Tính giá hiện hành, nếu thay tiền/quyền thì cho khách xác nhận lại |
| Báo giá có cam kết giữ giá | Có mã báo giá, phạm vi, hạn dùng, điều kiện sửa giỏ và quyền dùng rõ ràng | Kiểm tính hợp lệ của báo giá, chưa dùng/hết hạn, nội dung khớp; tồn vẫn kiểm riêng |

Không trộn hai hợp đồng bằng thông báo “giữ giá 5 phút” nhưng lại tính lại mỗi khi bảng giá đổi. Ngược lại, một mã báo giá chỉ để tham chiếu lỗi không mặc nhiên là cam kết thương mại có thể vượt thời gian chương trình.

### 5.2. Lượng dùng xét bậc phải có một định nghĩa

P-QTY áp cho từ ba chiếc A500 cùng đề xuất bán trong giỏ. Khi khách tạo hai dòng giống nhau, một dòng một chiếc và một dòng hai chiếc, lượng xét vẫn là ba. Nếu cùng SKU nhưng khác nhà bán hoặc đơn vị bán không tương đương, không gộp.

Chọn “giá cả lượng” hay “giá lũy tiến” cho ra số khác nhau:

- Chính sách trong bài: khi P-QTY thắng, ba chiếc đều có giá 270.000đ, tiền hàng 810.000đ.
- Một chính sách lũy tiến có thể tính hai chiếc đầu 310.000đ và chiếc thứ ba 270.000đ, tổng 890.000đ. Đó **không** phải chính sách của P-QTY trong bảng.

Lượng xét bậc cũng không mặc định là lượng có sẵn. Nếu khách đòi ba nhưng chỉ còn hai, không được chọn giá bậc ba rồi bán hai ở giá ấy khi chưa có quy tắc cho phép. Trong ca Mộc, giỏ được chấp nhận nguyên lượng đã xác nhận; nếu không đủ thì chưa chấp nhận. Khi khách chủ động đổi xuống hai, phải tính lại cả giá và voucher trước lần xác nhận mới.

### 5.3. Nhiều nguồn giá không được tạo thành ảnh chụp lai

Giả sử hợp đồng vừa đổi v1 sang v2, trong khi giá kênh vẫn ở ảnh chụp cũ. Cần biết mỗi lần quyết định dùng bộ nào và điều gì xảy ra trong khoảng chuyển tiếp. Không chọn v2 ở trang chi tiết, v1 ở thanh toán, rồi lưu đơn chỉ có mã hợp đồng chung.

Một bản cấu hình mới nên được kiểm tra đủ phạm vi, chồng lấn, đơn vị và quyền kết hợp trước khi công bố có hiệu lực. “Bản sửa mới nhất” không phải thứ tự ưu tiên so với giá của nguồn khác. Phiên bản xác định nội dung nào đang có hiệu lực của cùng chính sách; ưu tiên xác định chính sách nào thắng giữa các ứng viên.

## 6. Bảng quyết định để kiểm thử thứ tự đã chọn

Các ca dưới đây độc lập, cùng bảng giá ở mục 3, đều đã xác minh dữ kiện khách, còn hàng và được phép mua. Chưa áp voucher. “Khách thường” nghĩa là đã xác định không thuộc C-018 và không có quyền Gold, không phải nguồn quyền đang lỗi.

| Ca | Người mua | Thời điểm 20/12/2026, UTC+07 | Số A500 | Các ứng viên khớp chính | Người thắng | Tiền hàng A |
|---|---|---|---:|---|---|---:|
| D01 | C-018, Gold | 10:00 | 2 | Hợp đồng, Flash, Gold, Web, Base | P-CONTRACT/v1 | 580.000đ |
| D02 | C-018, Gold | 10:00 | 3 | Cả sáu | P-CONTRACT/v1 | 870.000đ |
| D03 | Gold, không C-018 | 10:00 | 2 | Flash, Gold, Web, Base | P-FLASH/v1 | 560.000đ |
| D04 | Gold, không C-018 | 10:00 | 3 | Flash, Qty, Gold, Web, Base | P-FLASH/v1 | 840.000đ |
| D05 | Gold, không C-018 | 12:00 | 2 | Gold, Web, Base | P-GOLD/v1 | 590.000đ |
| D06 | Gold, không C-018 | 12:00 | 3 | Qty, Gold, Web, Base | P-QTY/v1 | 810.000đ |
| D07 | Khách thường | 08:59:59 | 2 | Web, Base | P-WEB/v1 | 620.000đ |
| D08 | Khách thường | 09:00 | 2 | Flash, Web, Base | P-FLASH/v1 | 560.000đ |
| D09 | Khách thường | 12:00 | 3 | Qty, Web, Base | P-QTY/v1 | 810.000đ |
| D10 | Khách thường | 12:00 | 2 | Web, Base | P-WEB/v1 | 620.000đ |

D04 là ca đối chứng quan trọng: giá lượng 270.000đ thấp hơn giá Flash 280.000đ nhưng không thắng. D06 cho thấy cùng số lượng, chỉ thay thời điểm đã làm người thắng thay đổi. D01 và D03 có cùng thời điểm/lượng nhưng khác quyền hợp đồng, vì vậy không thể dùng một bộ nhớ giá chung chỉ theo SKU.

Bộ nhớ đệm hoặc kết quả tạm phải phân biệt các chiều có thể đổi kết quả. Không nhất thiết đưa mọi thông tin cá nhân vào khóa; có thể dùng dấu vết ngữ cảnh an toàn, nhưng người kiểm thử phải chứng minh khách không có quyền không nhận nhầm giá hợp đồng của người khác. Kết quả công khai cũng không nên tiết lộ điều kiện hợp đồng riêng chỉ để giải thích tại sao một giá không áp dụng.

## 7. Từ giỏ xem trước đến đơn được chấp nhận

### 7.1. Dòng giỏ cần giữ kết quả và mức chắc chắn

Một dòng giỏ nên biểu diễn được: ngữ cảnh đã tính, mã/phiên bản giá thắng, đơn giá, lượng xét, thời điểm tính, tiền hàng, quyền kết hợp ưu đãi và trạng thái cần xác nhận lại. Thông tin này giúp trình bày thay đổi; nó không thay thế việc kiểm tra có thẩm quyền.

Nếu khách tăng A500 từ hai lên ba sau 12:00, giá Gold có thể nhường cho giá lượng. Nếu khách đổi tài khoản C-018 sang tài khoản khác, quyền hợp đồng không đi theo nội dung giỏ. Nếu khách đổi kênh bằng một liên kết ngoài, không được giữ nhầm giá chỉ dành cho website mà chưa đánh giá lại. Mỗi thay đổi phải tạo ngữ cảnh tính mới, đồng thời phản hồi muộn của giỏ cũ không được ghi đè giỏ hiện tại.

### 7.2. Ràng buộc việc nhận đơn với quyết định giá và giữ tồn

Trong ca Mộc, một lần chấp nhận giỏ cần bảo đảm đồng thời các bất biến nghiệp vụ sau:

- Dòng đã được chấp nhận có giá và lượng xác định; không tồn tại đơn bán thành công với `PRICE_CONFLICT` hoặc chưa xác minh quyền có thể đổi giá.
- Tổng tiền mà khách xác nhận khớp kết quả được chấp nhận; nếu có thay đổi cần xác nhận thì chưa thu/nhận đơn theo tổng mới.
- Lượng được cam kết không vượt lượng còn được bán; quyền giữ tạm và đơn đã nhận không bị tính trùng.
- Sự kiện yêu cầu gửi lại không tạo lần nhận đơn, giữ tồn hoặc thu tiền thứ hai.

Đây là yêu cầu về kết quả nghiệp vụ, không bắt buộc một kỹ thuật cơ sở dữ liệu cụ thể. Nếu giữ tồn thành công nhưng bước chấp nhận giá thất bại, phải có kết quả khôi phục/giải phóng rõ ràng; không để lượng bị giữ vô hạn cho một đơn chưa từng được nhận. Nếu nhận giá thành công nhưng không đủ tồn, không được chỉ báo giá tốt rồi vẫn báo đặt thành công.

```mermaid
flowchart TD
    A["Nhận giỏ và mã yêu cầu"] --> B{"Đã có kết quả cho cùng mã?"}
    B -->|"Có, nội dung khớp"| C["Trả đơn hoặc kết quả cũ; không giữ hay thu thêm"]
    B -->|"Có, nội dung khác"| D["Báo xung đột; không tạo giao dịch mới"]
    B -->|"Chưa có"| E["Chốt ngữ cảnh, thời điểm và phiên bản giá"]
    E --> F["Đánh giá ứng viên và phân xử ưu tiên"]
    F --> G{"Chọn được một giá thắng hợp lệ, đủ dữ kiện?"}
    G -->|"Không"| H["Chưa nhận; giải thích giá chưa xác định hoặc xung đột"]
    G -->|"Có"| I["Tính ưu đãi hợp lệ và tổng theo từng dòng"]
    I --> J{"Khớp tổng và nội dung khách đã xác nhận?"}
    J -->|"Không"| K["Hiển thị thay đổi; chờ xác nhận mới"]
    J -->|"Có"| L{"Đủ quyền mua và giữ được lượng?"}
    L -->|"Không"| M["Không chấp nhận; kết thúc giữ tạm nếu có"]
    L -->|"Có"| N["Lưu đơn, giá đã nhận, phân bổ và mã chống lặp"]
    N --> O["Thực hiện thanh toán theo đơn đã nhận"]
```

Sơ đồ phân biệt **quyết định giá hợp lệ** với **cam kết giao dịch hoàn tất**. Một bước có thể cần phối hợp nhiều hệ thống; trạng thái trung gian và bù trừ phải theo dõi được, không gọi mọi trạng thái trung gian là “đã đặt hàng thành công”.

### 7.3. Chiếc cuối và yêu cầu gửi lại

Giả sử còn đúng một A500 được bán. C-018 và một khách Gold khác cùng đặt lúc 10:00, mỗi người một chiếc. Giá nền của hai người lần lượt là 290.000đ và 280.000đ. Chính sách giá không trao quyền thắng tồn cho người có ưu tiên giá cao hơn; thứ tự phân bổ tồn là chính sách riêng. Ca này chỉ yêu cầu một đơn vị được chấp nhận tối đa, người không giữ được không bị thu tiền cho một đơn mới chưa nhận.

Khách thắng gửi lại cùng mã yêu cầu và cùng nội dung sau khi Flash kết thúc. Hệ thống trả đơn đã nhận với giá gốc, không xét lại như một giao dịch mới để tăng giá hoặc giữ thêm hàng. Nếu cùng mã nhưng đổi lượng hay thêm dòng, đó là xung đột nội dung, không phải quyền mở rộng đơn cũ. Khi khách thực sự mua mới bằng mã mới, áp điều kiện hiện hành, không mượn giá và quyền giữ cũ.

Giữ đúng một kết quả gửi lại không có nghĩa đóng băng mọi trạng thái hiển thị. Có thể trả cùng định danh đơn với trạng thái thanh toán hiện tại; điều không được thay là nhận thêm một giao dịch hoặc tự tính lại giá đã chấp nhận.

## 8. Sản phẩm mẫu: nhiều giá, một voucher và trả một phần

### 8.1. Dữ kiện độc lập cho ca tiền

Lúc 10:00 ngày 20/12/2026, C-018 có quyền Gold đặt trên website:

| Dòng | Lựa chọn | Số lượng | Giá nền theo bảng hiện hành |
|---|---|---:|---:|
| L-A | A500, nhà bán Mộc, đơn vị chiếc | 2 | P-CONTRACT/v1: 290.000đ/chiếc |
| L-B | Hộp B200, cùng nhà bán, đơn vị chiếc | 1 | P-B-BASE/v1: 200.000đ/chiếc |

B200 có duy nhất giá đã nêu, còn hiệu lực cả ngày. Cả hai dòng đủ quyền mua, đủ tồn, cùng điều kiện giao; phí giao bằng 0 và không có cấu phần thuế/phí cộng riêng. Voucher **GIAM78** giảm cố định 78.000đ khi tổng tiền hàng sau chọn giá nền của các dòng hợp lệ từ 750.000đ. Cả A500 lẫn B200 được tính ngưỡng và được phân bổ voucher; giá hợp đồng trong ca này cho phép voucher. Giảm được phân bổ theo tỷ lệ tiền hàng trước voucher.

Khách được xem lại và xác nhận tổng 702.000đ. Tại điểm chấp nhận 10:02, dữ kiện giá không đổi, toàn bộ giỏ được nhận thành D-501, giữ đủ hai A500 và một B200. Đơn được thu thành công 702.000đ rồi giao đủ. Không cộng dồn ca này với ca chiếc cuối mục 7.3.

Sau giao, cửa hàng chấp thuận khách trả **một** A500. Chính sách tình huống: bảo lưu ưu đãi đã phân bổ của phần hàng giữ lại, hoàn tiền hàng theo thực trả lịch sử của lượng trả; không truy thu voucher do tổng giữ lại xuống dưới ngưỡng. Không có phí trả hàng hoặc khoản điều chỉnh khác. Trước lần trả này chưa hoàn khoản nào. Hàng trả chỉ trở lại lượng được bán sau một quyết định kiểm tra chất lượng riêng, không tự tăng tồn bán ngay khi lập yêu cầu trả.

### 8.2. Tính tiền theo đúng hai tầng

**Tầng 1: chọn giá bán nền.** A500 dùng P-CONTRACT/v1 vì ưu tiên 10 đứng trước Flash 20. Tiền A là `2 × 290.000 = 580.000đ`. B là `1 × 200.000 = 200.000đ`. Tổng tiền hàng bằng 780.000đ, đạt ngưỡng 750.000đ.

**Tầng 2: áp voucher hợp lệ.** Phân bổ 78.000đ theo tiền hàng:

| Dòng | Tiền trước voucher | Tỷ lệ | Giảm phân bổ | Thực trả tiền hàng |
|---|---:|---:|---:|---:|
| L-A | 580.000đ | 580/780 | 58.000đ | 522.000đ |
| L-B | 200.000đ | 200/780 | 20.000đ | 180.000đ |
| Tổng | 780.000đ | 1 | 78.000đ | 702.000đ |

L-A có hai đơn vị tương đương: mỗi A500 thực trả 261.000đ, gồm giá nền 290.000đ trừ 29.000đ voucher phân bổ. Không lấy 280.000đ Flash để phân bổ, không áp thêm chênh lệch 10.000đ và không giảm 78.000đ cho từng dòng.

Nếu thay chính sách để giá hợp đồng cấm GIAM78, không được dùng lại bảng tiền trên. Phải xác định rõ A có được tính ngưỡng hay không và B có đủ nhận voucher không theo điều kiện mới. “Cấm giảm tiếp” và “không tính vào ngưỡng” là hai thuộc tính có thể khác nhau, cần nêu riêng.

### 8.3. Giá mới không viết lại đơn cũ

Sau D-501 đã được chấp nhận, P-CONTRACT/v2 giá 285.000đ có hiệu lực cho giao dịch mới từ 10:04. Điều đó không tự đổi hai A500 trong D-501 thành 285.000đ, cũng không tự tạo khoản chênh lệch cần hoàn. Nếu cửa hàng có chính sách bảo vệ giá sau mua, đó là nghĩa vụ riêng cần điều kiện và tham chiếu riêng; ca này không có.

Khi chấp thuận trả một A500, quyền hoàn tiền hàng là **261.000đ**. Lưu yêu cầu trả R-501, lượng một, dòng L-A, phân bổ gốc và nghĩa vụ hoàn RF-501. Chỉ sau xác nhận RF-501 thành công mới ghi đã hoàn 261.000đ. Nếu kết quả chưa rõ thì vẫn có nghĩa vụ/đang xử lý, không phát sinh khoản hoàn thứ hai chỉ vì quá thời gian chờ.

| Chỉ tiêu sau hoàn thành công | Giá trị |
|---|---:|
| Tiền thu gốc D-501 | 702.000đ |
| Tổng đã hoàn | 261.000đ |
| Thực trả của một A500 giữ lại | 261.000đ |
| Thực trả của B200 giữ lại | 180.000đ |
| Tiền hàng giữ lại | 441.000đ |
| Đối chiếu | 261.000 + 441.000 = 702.000đ |

Không hoàn 290.000đ theo giá hợp đồng trước voucher; không hoàn 280.000đ theo Flash từng cùng hiệu lực; không hoàn 285.000đ theo giá hợp đồng mới; không chia 702.000đ đều cho ba món. Mỗi lựa chọn sai đều tách khoản hoàn khỏi số tiền thực đã trả cho đúng lượng hàng.

Thông báo RF-501 thành công được gửi hai lần vẫn chỉ ghi nhận một khoản hoàn 261.000đ. Nếu sau đó khách trả B200 và được chấp thuận theo cùng chính sách, đó là một nghĩa vụ mới 180.000đ tham chiếu L-B, không tái sử dụng RF-501. Lũy kế hoàn từng dòng phải được giới hạn theo lượng đã chấp thuận và tiền thực trả còn có thể hoàn.

### 8.4. Bỏ dòng trước nhận đơn khác với trả sau mua

Nếu ngay ở giỏ, khách bỏ một A500, giỏ mới là một A500 290.000đ và một B200 200.000đ, tổng 490.000đ. GIAM78 không đạt ngưỡng, tổng mới 490.000đ và cần xác nhận trước nhận đơn. Không giữ tùy tiện 29.000đ giảm của một A và 20.000đ giảm của B từ bản giỏ 780.000đ cũ.

Sau mua, trong nhánh trả một A của D-501, chính sách đã chọn bảo lưu phân bổ cũ của phần giữ lại nên kết quả giữ là 441.000đ. Chênh lệch 49.000đ giữa 490.000đ và 441.000đ không phải lỗi tính; đó là hai giai đoạn có hai hợp đồng đã nêu. Không dùng phép tính giỏ hiện tại để sửa quyền lợi của một đơn được chấp nhận trước đó.

Nếu cửa hàng chủ động hủy một A trước giao thay vì khách trả sau giao, cần chính sách hủy riêng. Có thể cùng dùng 261.000đ trong một tình huống bảo lưu ưu đãi, nhưng không được suy rằng mọi hủy hoặc mọi trả đều giống nhau. Trạng thái lượng, quyền giữ tồn, phí và quyết định hoàn vẫn phải được ghi theo nhánh thực tế.

### 8.5. Gói quyết định đầu-cuối để bàn giao

Bộ đầu ra của ca tiền gồm bảng giá v1 ở mục 3, bảng phân bổ tại mục 8.2, hồ sơ dòng đơn ở mục 9.2 và sáu quy tắc sau. Mỗi quy tắc nêu rõ đầu vào, sự kiện và bằng chứng kết quả; không chỉ kiểm việc giao diện hiện một con số.

| Mã | Cho trước | Khi | Thì và bằng chứng cần giữ |
|---|---|---|---|
| PR-01 — Chọn giá | C-018 Gold, website, hai A và một B lúc 10:00; dữ kiện đủ | Tính giỏ | A thắng P-CONTRACT/v1, 290.000đ/chiếc; B 200.000đ. Lưu bộ chính sách và lý do Flash thua dù rẻ hơn; tổng trước voucher 780.000đ |
| PR-02 — Chấp nhận | Khách đã xác nhận 702.000đ; giá và tồn vẫn hợp lệ lúc 10:02 | Nhận yêu cầu K-501 lần đầu | Một D-501, giữ hai A và một B, lưu phân bổ 522.000/180.000đ. Chỉ thực hiện thu theo đơn này; giữ không bị tính trùng khi chuyển thành cam kết đơn |
| PR-03 — Gửi lại | D-501 đã nhận với K-501 | Nhận K-501 cùng nội dung sau khi giá hiện hành đổi | Trả cùng D-501 và trạng thái hiện tại; giá/phân bổ gốc không đổi; không tạo thêm đơn, giữ tồn hoặc khoản thu. K-501 khác nội dung phải báo xung đột |
| PR-04 — Thu và giao | D-501 có đúng giá đã chấp nhận | Xác nhận thu 702.000đ rồi giao đủ | Ghi một kết quả thu theo tham chiếu thực tế, lượng đã giao đúng từng dòng. Giá v2 cho giao dịch mới không sửa tiền D-501 |
| PR-05 — Trả một phần | D-501 đã giao, chưa hoàn; chấp thuận trả một A theo chính sách ca | Ghi nhận R-501 | Một nghĩa vụ RF-501 cho L-A, lượng một, 261.000đ. Phần giữ là một A 261.000đ và B 180.000đ; không đánh giá lại ngưỡng voucher |
| PR-06 — Hoàn có kết quả | RF-501 đang xử lý | Nhận kết quả thành công 261.000đ, kể cả bản tin bị gửi lại | Một khoản hoàn thành công; lũy kế 261.000đ, thu ròng 441.000đ. Giữ tham chiếu để đối chiếu; hàng trả không tự thành tồn được bán |

**Vì sao chọn bốn quyết định thiết kế này?**

1. **Lọc quyền rồi mới so ưu tiên:** một giá chỉ được cạnh tranh sau khi đủ phạm vi và quyền. Cách này ngăn việc dùng giá hợp đồng của khách khác, đồng thời giữ được ca đối chứng giá thắng không thấp nhất.
2. **Một ảnh chụp cho quyết định giỏ:** bộ quy tắc, thời điểm và phiên bản giỏ cùng nhau giải thích số 702.000đ. Nếu chỉ giữ mã SKU và tổng tiền, không chứng minh được lựa chọn giá giữa hai lần cập nhật.
3. **Giữ kết quả giao dịch tách khỏi bảng giá hiện hành:** lịch giá v2 phục vụ mua mới, còn D-501 giữ phân bổ gốc. Nhờ đó trả một A luôn truy được quyền 261.000đ, không bị dao động theo giá đang bán.
4. **Tách nghĩa vụ hoàn khỏi kết quả hoàn:** việc chấp thuận trả tạo nghĩa vụ, còn kết quả tiền cần bằng chứng riêng. Cùng tham chiếu đi qua phản hồi lặp mà không tạo hai khoản hoàn hoặc báo tiền đã về khi chưa có kết quả.

**Nhánh ngoại lệ — nguồn giá ưu tiên cao chưa xác định:** xét một lần mua mới độc lập trước khi nhận đơn, lúc 10:00, P-FLASH đã khớp nhưng nguồn xác minh C-018 chưa trả lời. Chưa thể chọn Flash vì hợp đồng ưu tiên 10 có thể thắng; không tạo D-501, không thu, và giải phóng mọi giữ tạm đã tạo cho lần thử theo kết quả khôi phục được theo dõi. Khi nguồn phục hồi, tính lại theo ngữ cảnh và thời điểm mới; nếu tiền/quyền khác bản khách từng xác nhận thì yêu cầu xác nhận lại. Không cộng lần thử này vào ca D-501 đã thành công và không dùng P-BASE để che việc chưa biết.

## 9. Làm tròn, bảo toàn tổng và dấu vết quyết định

### 9.1. Chốt nơi làm tròn thay vì để mỗi màn hình chọn

VND trong bài dùng số nguyên đồng. Ca chính phân bổ không có số lẻ; thực tế bài toán tỷ lệ có thể sinh phần dư. Cần chỉ rõ làm tròn ở cấp dòng hay đơn vị, quy tắc phân phần dư và cách lưu để lần hoàn sau dùng cùng căn cứ.

Ví dụ độc lập: ba dòng có tiền nền lần lượt 399.000đ, 301.000đ và 299.000đ; voucher 100.000đ phân bổ trên tổng 999.000đ. Chính sách mẫu là lấy phần nguyên từng dòng rồi phân các đồng còn lại theo phần lẻ lớn nhất; nếu phần lẻ bằng nhau thì mã dòng tăng dần. Kết quả:

| Dòng | Phân bổ tỷ lệ chưa làm tròn | Phần nguyên | Phần bù | Giảm cuối |
|---|---:|---:|---:|---:|
| L01 | 39.939,9399…đ | 39.939đ | 1đ | 39.940đ |
| L02 | 30.130,1301…đ | 30.130đ | 0đ | 30.130đ |
| L03 | 29.929,9299…đ | 29.929đ | 1đ | 29.930đ |
| Tổng | 100.000đ | 99.998đ | 2đ | 100.000đ |

Không để tổng giảm dòng bằng 99.999đ trong khi tổng đơn trừ 100.000đ. Nếu một dòng có nhiều đơn vị và phần giảm không chia hết, phải có quy tắc phân bổ đơn vị hoặc quyền hoàn theo lượng đã lưu. Hoàn một phần không được làm tròn lại theo cách khiến cộng các lần hoàn vượt tiền của dòng. Chính sách mẫu trên là một lựa chọn học tập, không phải chuẩn duy nhất mọi cửa hàng phải dùng.

### 9.2. Hồ sơ quyết định không chỉ lưu người thắng

Đối với một dòng được chấp nhận, nên truy được:

- Mã dòng, SKU/biến thể/đề xuất, đơn vị, lượng và tiền tệ.
- Ngữ cảnh khách/quyền ở mức cần thiết, nguồn chứng minh và phiên bản liên quan.
- Thời điểm quyết định, bộ chính sách và thứ tự ưu tiên đã áp dụng.
- Ứng viên thắng, lý do thắng và các ứng viên cạnh tranh cần thiết cho giải thích; phân biệt không khớp với chưa xét.
- Đơn giá nền, quyền kết hợp, tiền ưu đãi phân bổ và thực trả theo lượng.
- Mã xác nhận giỏ, mã yêu cầu chống lặp, mã giữ tồn và định danh đơn.
- Các điều chỉnh/hủy/trả/hoàn sau nhận đơn cùng tham chiếu riêng, không sửa số gốc để làm mất lịch sử.

Không cần đưa toàn bộ hợp đồng riêng hoặc dữ liệu cá nhân vào phản hồi cho khách. Phản hồi công khai tập trung vào giá áp dụng và điều kiện cần biết; dấu vết nội bộ có quyền truy cập phù hợp. Một mã khách hoặc nhóm nhạy cảm không nên bị đưa vào thông báo lỗi hoặc URL chỉ để người vận hành dễ tra cứu.

Các số gốc cần đủ để tái hiện phép tính mà không chạy lại bảng giá hiện tại. “Tra lại P-CONTRACT lúc cần hoàn” là chưa đủ khi nội dung quy tắc có thể đã đổi; phải giữ phiên bản/bằng chứng giá và phân bổ của giao dịch đã chấp nhận.

## 10. Công bố, tạm ngừng và sửa một bảng ưu tiên

### 10.1. Kiểm tra trước khi hiệu lực

Trước công bố, tập giá mới phải được đối chiếu ít nhất các dạng chồng lấn có chủ ý và ngoài ý muốn: cùng SKU/đề xuất, cùng thời gian, cùng khách/nhóm, cùng bậc lượng và cùng tiền tệ. Không cấm mọi chồng lấn vì chính sách ưu tiên được thiết kế để xử lý một phần chồng lấn; chỉ cần biết cái nào được phép và có kết quả duy nhất.

Các ràng buộc kiểm soát có thể gồm đơn vị hợp lệ, giá dương, tiền tệ đúng, quyền phê duyệt hoặc giới hạn bất thường do doanh nghiệp định nghĩa. Nếu giá thắng vi phạm một ràng buộc bắt buộc, thứ tự ưu tiên không miễn kiểm soát. Trong chính sách mẫu, một ứng viên thắng lỗi được báo để xử lý; không tự lấy ứng viên kế tiếp như thể quy tắc lỗi không tồn tại.

Cũng phải kiểm việc bỏ một quy tắc có làm xuất hiện tập khách không có giá hay không. Kết thúc hợp đồng đúng 00:00 nhưng bảng giá dự phòng bắt đầu muộn có thể tạo khoảng trống dù mỗi bản ghi riêng đều “hợp lệ”.

### 10.2. Phân biệt ba hành động sau công bố

| Hành động | Tác động đến yêu cầu mua mới | Tác động đến đơn đã nhận |
|---|---|---|
| Thay phiên bản giá từ một mốc mới | Lần quyết định mới dùng phiên bản hiện hành | Giữ giá/phân bổ đã nhận, trừ quy trình điều chỉnh riêng |
| Tạm ngừng một quy tắc giá | Xét lại tập ứng viên theo chính sách còn hiệu lực; nếu thiếu giá thì không nhận | Không tự hủy đơn hoặc xóa quyền hoàn |
| Phát hiện một cấu hình giá lỗi | Chặn nhận theo phạm vi ảnh hưởng và xử lý quyết định hiện tại | Cần quyết định nghiệp vụ riêng; không sửa thầm giá đã thu |

Phát hiện giá lỗi không tự cho phép trừ thêm tiền trên phương thức đã lưu. Khi cần điều chỉnh một giao dịch đã nhận, phải có căn cứ, quyền phê duyệt, thông báo/xác nhận phù hợp và dấu vết riêng. Bài này không đặt ra một kết luận pháp lý chung về quyền hủy đơn; tiêu chí là không để thay bảng giá trở thành thao tác tự động viết lại cam kết.

### 10.3. Quan sát vấn đề theo kết quả, không chỉ số lần lỗi

Các tín hiệu cần theo dõi gồm tỷ lệ giỏ phải xác nhận lại do đổi giá, số lần `PRICE_CONFLICT`, số trường hợp thiếu dữ kiện ưu tiên cao, giá bị hiển thị cho sai nhóm, giữ tồn bị treo sau lỗi giá và đối soát hoàn tiền không khớp phân bổ gốc. Tăng lỗi giá có thể do cấu hình chồng lấn, nguồn quyền khách chậm hoặc một phiên bản mới chưa đủ dữ liệu; không nên phản ứng bằng cách bỏ qua nguồn ưu tiên cao cho tất cả khách.

Một thông báo vận hành có ích cần trỏ tới phạm vi SKU/đề xuất, phiên bản, khoảng hiệu lực và loại quyết định bị ảnh hưởng. Không cần tràn toàn bộ giỏ hoặc thông tin cá nhân vào cảnh báo để hiểu một lỗi ưu tiên.

## 11. Tiêu chí nghiệm thu có thể quan sát

Bộ ca cần xác minh cả người thắng lẫn tiền và tác động phụ. Một ca chỉ kiểm “P-CONTRACT xuất hiện trong phản hồi” chưa chứng minh hệ thống đã không áp thêm P-FLASH hoặc giữ tồn hai lần.

| Mã | Cho trước và hành động | Kết quả cần chứng minh |
|---|---|---|
| AC-01 | C-018 Gold mua hai A500 lúc 10:00 | Giá nền 290.000đ; A 580.000đ, P-FLASH thua ưu tiên dù rẻ hơn |
| AC-02 | Khách Gold không C-018 mua ba A500 lúc 10:00 | P-FLASH thắng 280.000đ, A 840.000đ; không chọn P-QTY chỉ vì 270.000đ |
| AC-03 | Cùng khách/lượng AC-02 nhưng chấp nhận đúng 12:00 | P-FLASH hết hiệu lực; P-QTY thắng, A 810.000đ |
| AC-04 | Khách thường xem giá trước 09:00 rồi chấp nhận đúng 09:00 | Kết quả giá dùng mốc chấp nhận; tổng thay đổi được xác nhận lại theo hợp đồng tính lại |
| AC-05 | Khách Gold chia ba A500 thành hai dòng giống hệt lúc 12:00 | Gom lượng thành ba; P-QTY thắng cho cả lượng theo chính sách đã chọn |
| AC-06 | Ba chiếc cùng SKU nhưng thuộc hai nhà bán | Không cộng chéo để kích P-QTY của một đề xuất; từng đề xuất có giá riêng |
| AC-07 | Có thêm quy tắc ưu tiên 20 cùng khớp P-FLASH nhưng khác giá/quyền kết hợp | Cấu hình bị chặn trước công bố; nếu lọt đến runtime thì `PRICE_CONFLICT`, không tự nhận một giá |
| AC-08 | Nguồn quyền có thể xác định khách là C-018 đang chưa rõ, P-FLASH đã khớp | Chưa nhận bằng giá suy đoán; không dùng P-BASE để che lỗi nguồn |
| AC-09 | P-FLASH khớp chắc chắn; chỉ quyền Gold ưu tiên thấp hơn chưa rõ, không có phụ thuộc khác | Theo chính sách cho phép, P-FLASH có thể thắng; không ghi Gold là không khớp nếu chưa biết |
| AC-10 | Giỏ C-018 lúc 10:00 có hai A và một B, dùng GIAM78 | Giá nền 780.000đ, giảm 78.000đ, phân bổ 58.000/20.000đ, phải trả 702.000đ |
| AC-11 | Trước nhận đơn, khách bỏ một A của AC-10 | Tính lại thành 490.000đ, voucher không đạt ngưỡng; chưa nhận theo tổng cũ |
| AC-12 | Hai khách cùng đặt một A cuối với các mức giá khác nhau | Tối đa một đơn vị được chấp nhận; chính sách ưu tiên giá không tự quyết định người thắng tồn |
| AC-13 | Khách thắng gửi lại cùng mã/nội dung sau 12:00 | Trả cùng đơn với giá đã nhận, không tạo giữ/đơn/thu mới; đổi nội dung với mã cũ báo xung đột |
| AC-14 | Đơn D-501 đã thu/giao, P-CONTRACT đổi v2, chấp thuận trả một A | Nghĩa vụ hoàn 261.000đ từ phân bổ gốc; giữ lại 441.000đ, không chạy lại giá hiện tại |
| AC-15 | Kết quả RF-501 thành công đến hai lần hoặc lần đầu chưa rõ | Một nghĩa vụ và tối đa một khoản hoàn thành công cho lượng đó; không báo đã hoàn trước bằng chứng |
| AC-16 | Ca ba dòng 399.000/301.000/299.000đ, giảm 100.000đ | Phân bổ 39.940/30.130/29.930đ theo quy tắc phần dư; tổng đúng 100.000đ |
| AC-17 | P-CONTRACT có ưu tiên cao nhưng số tiền sai đơn vị/tiền tệ | Kết quả lỗi giá theo chính sách, chưa nhận/thu; không chuyển lặng sang một ứng viên vốn thua ưu tiên |
| AC-18 | Cập nhật giỏ mới rồi nhận phản hồi giá của giỏ cũ | Phản hồi cũ không ghi đè lượng, giá hoặc tổng của phiên bản giỏ mới |

Khi chạy ca thời gian, cần điều khiển hoặc ghi nhận được đúng điểm xét, thay vì bấm thủ công gần mốc rồi suy ra từ đồng hồ màn hình. Khi chạy ca gửi lại, kiểm cả mã đơn, số lượng giữ, tổng thu và lịch sử quyết định; không chỉ so hai thông báo giống nhau.

## Lỗi thường gặp và cách sửa

| Nhầm lẫn | Hậu quả nghiệp vụ | Cách sửa đặc tả |
|---|---|---|
| “Có nhiều giá thì cứ lấy thấp nhất” | Bỏ qua thứ tự hợp đồng đã chọn; sai cả tiền và giải thích | Viết bảng ưu tiên và ca cố ý để người thắng không rẻ nhất |
| Quy tắc trả lời trước được chọn | Cùng ngữ cảnh có nhiều kết quả tùy độ trễ | Định nghĩa phân xử trên ảnh chụp nhất quán, không dựa thứ tự phản hồi |
| Cùng đơn giá thì coi hai quy tắc tương đương | Khác quyền voucher tạo tổng và khoản hoàn khác | So cả kết quả tiền/quyền; xử lý đồng hạng theo chính sách công bố |
| Dùng giá chuẩn khi nguồn hợp đồng lỗi | Thu sai giá hoặc tiết lộ quyền không đúng | Tách không khớp với chưa biết/lỗi; chỉ dự phòng theo quyền đã phê duyệt |
| Cộng chênh lệch của mọi ứng viên thành giảm giá | Giảm nhiều lần cho cùng một quyền bán | Chọn một giá nền rồi áp nhóm ưu đãi riêng có kiểm soát kết hợp |
| Bậc lượng xét từng dòng vật lý | Tách/gộp giao diện làm đổi tiền dù cùng nhu cầu | Chốt lượng chuẩn hóa theo SKU/đề xuất/đơn vị và xử lý biên |
| Dùng thời điểm thêm giỏ mà không có cam kết giữ giá | Giữ giá vô hạn hoặc đổi giá bất ngờ lúc thu | Chọn hợp đồng xem trước/giữ giá và mốc chấp nhận rõ ràng |
| Giá trên thẻ là giá của mọi biến thể | Khách đặt tổ hợp khác nhưng nhận mức không thuộc quyền | Lưu và trình bày giá theo đúng lựa chọn mua |
| Đơn đã nhận vẫn chạy lại bảng hiện hành | Giá thu, tiền hoàn và chứng từ không còn khớp | Giữ giá/phân bổ gốc; điều chỉnh sau mua là sự kiện riêng |
| Trả một A thì hoàn giá nền 290.000đ | Hoàn vượt thực trả 261.000đ của đơn vị đó | Dùng thực trả phân bổ theo dòng/lượng và lũy kế hoàn |
| Báo đã hoàn khi vừa gửi yêu cầu | Khách hiểu sai tiền đã về, dễ tạo hoàn lặp | Tách nghĩa vụ, yêu cầu và bằng chứng kết quả thực |

Một đặc tả hữu ích phải gắn được mỗi sai lầm với dữ liệu đối chứng. Nếu chỉ viết “bảo đảm nhất quán”, nhóm phát triển và kiểm thử vẫn chưa biết nhất quán theo mức giá nào, trên lượng nào và trước hay sau thời điểm chấp nhận.

## Bài thực hành

Các bài độc lập với nhau. Trừ khi có thay đổi được nêu, dùng bảng ưu tiên v1 ở mục 3 và hợp đồng tính lại tại chấp nhận; không mang lần cập nhật v2 trong ca tiền mục 8 sang bài khác. Không cần giả định hành vi của một nền tảng có sẵn.

### Bài 1. Chọn người thắng, không chọn số nhỏ nhất

Lập bảng kết quả cho bốn yêu cầu website ngày 20/12/2026:

1. C-018 có Gold, ba A500, chấp nhận 10:15.
2. Khách Gold không thuộc C-018, ba A500, chấp nhận 11:59:59.
3. Cùng loại khách và lượng như câu 2, chấp nhận đúng 12:00.
4. Khách thường, hai A500, chấp nhận đúng 12:00.

Mỗi câu cần mã/phiên bản thắng, đơn giá, tiền hàng và một ứng viên thua cùng lý do. Chưa áp voucher, không có phí, tất cả dữ kiện đầy đủ và đủ tồn.

<details>
<summary>Hướng tự đối chiếu bài 1</summary>

1. P-CONTRACT/v1, 290.000đ/chiếc, tổng 870.000đ. P-QTY/v1 dù 270.000đ vẫn thua ưu tiên 10 của hợp đồng; Flash cũng không cộng dồn.
2. P-FLASH/v1, 280.000đ/chiếc, tổng 840.000đ. P-QTY ưu tiên 25 thua 20, dù có số tiền thấp hơn.
3. P-QTY/v1, 270.000đ/chiếc, tổng 810.000đ. P-FLASH không còn trong khoảng hiệu lực; P-GOLD vẫn khớp nhưng thua 25.
4. P-WEB/v1, 310.000đ/chiếc, tổng 620.000đ. P-BASE ưu tiên 90 thua 40; Qty không khớp lượng và Flash đã hết hiệu lực.

Không dùng 810.000đ cho câu 1 chỉ vì đó là số tiền thấp nhất trong bảng. Chính sách “ưu tiên đã chọn” chính là dữ kiện quyết định.

</details>

### Bài 2. Dữ kiện thiếu và đồng hạng có được rơi về giá chuẩn không?

Ba tình huống đều lúc 10:00, hai A500, website, đủ tồn và chưa có đơn được nhận:

1. Tài khoản đăng nhập nhưng chưa xác minh được có phải C-018 không. P-FLASH đã khớp. Nhóm vận hành đề nghị lấy 280.000đ để khách không phải chờ. Kết luận nào phù hợp chính sách bài?
2. Đã xác minh không C-018; chỉ quyền Gold chưa rõ, mọi phụ thuộc khác đầy đủ. Có thể chọn P-FLASH không? Phải ghi kết quả Gold thế nào?
3. Một quy tắc mới P-X/v1 cùng ưu tiên 20, cùng thời gian và đối tượng P-FLASH, có đơn giá 280.000đ nhưng cấm GIAM78. Có thể coi hai quy tắc như nhau rồi chọn mã tăng dần không?

Viết kết quả cho khách và dấu vết vận hành cần có, tránh đưa điều kiện hợp đồng riêng của người khác vào thông báo công khai.

<details>
<summary>Hướng tự đối chiếu bài 2</summary>

1. Chưa thể nhận đơn theo P-FLASH vì quyền hợp đồng ưu tiên 10 có thể làm thay người thắng. Trạng thái là chưa đủ dữ kiện quyết định giá, không phải xác minh khách thường. Thông báo rằng chưa xác nhận được giá cho lần đặt, cho phép thử lại/lưu giỏ; dấu vết giữ mã yêu cầu, nguồn quyền chưa rõ, phiên bản chính sách và lý do chưa nhận. Không gọi giá chuẩn để che lỗi.
2. Có thể chọn P-FLASH/v1 theo chính sách cho phép vì Gold ưu tiên 30 không thể thắng ứng viên đã khớp ở 20 và không còn phụ thuộc ảnh hưởng khác. Ghi Gold chưa xác định hoặc chưa đánh giá theo thực tế, không ghi sai là không khớp. Tiền A là 560.000đ trước voucher.
3. Không tương đương: quyền voucher khác nhau. Phải chặn cấu hình chồng lấn chưa có phân xử; nếu phát hiện lúc chạy thì `PRICE_CONFLICT`, chưa nhận/thu mới. Mã tăng dần không phải khóa phụ được chính sách này cho phép. Phản hồi công khai không cần liệt kê điều kiện tài trợ/hợp đồng nhạy cảm; vận hành cần thấy hai mã/phiên bản và điểm khác biệt.

</details>

### Bài 3. Phân biệt giá đang bán, giá đã mua và quyền hoàn

Dữ kiện độc lập cho bài này: D-501 đã được chấp nhận và thu 702.000đ cho hai A500 giá nền 290.000đ/chiếc và một B200 giá nền 200.000đ/chiếc. GIAM78 giảm 78.000đ khi tổng nền từ 750.000đ, phân bổ giảm cho dòng A 58.000đ và B 20.000đ. Sau giao, hợp đồng mới giảm giá A xuống 285.000đ, P-FLASH cũng đã hết hiệu lực. Cửa hàng chấp thuận trả một A, bảo lưu ưu đãi phần giữ, không có phí hoặc khoản hoàn trước đó.

1. Xác định nghĩa vụ hoàn, tiền hàng giữ lại và phép đối chiếu.
2. Giải thích vì sao không hoàn 285.000đ hoặc tính lại ngưỡng voucher trên phần giữ lại.
3. Mô tả kết quả nếu thông báo hoàn thành công đến hai lần.
4. Trong một nhánh độc lập lúc 10:00 ngày 20/12/2026, khi P-CONTRACT/v1 còn hiệu lực và **trước khi nhận đơn**, C-018 chỉ mua một A và một B. Tổng cần xác nhận là bao nhiêu? Vì sao khác tiền giữ lại ở câu 1?

<details>
<summary>Hướng tự đối chiếu bài 3</summary>

1. A thực trả 522.000đ cho hai chiếc nên nghĩa vụ hoàn một chiếc là 261.000đ. Một A giữ lại 261.000đ, B giữ lại 180.000đ, cộng 441.000đ. Tổng đã hoàn sau xác nhận thành công 261.000đ cộng 441.000đ giữ lại bằng 702.000đ thu gốc.
2. Giá 285.000đ là giá cho giao dịch mới, không thay phân bổ gốc. Chính sách ca tiền bảo lưu ưu đãi đã phân bổ của phần giữ lại khi trả nên không xét lại ngưỡng để truy thu. Nếu có một chính sách khác thì phải nêu và kiểm riêng, không ngầm đổi trong lúc hoàn.
3. Một nghĩa vụ RF-501 và một khoản hoàn thành công 261.000đ, không nhân đôi lượng trả hoặc tiền hoàn. Khi thông tin lần đầu chưa rõ, theo dõi/đối soát cùng tham chiếu, không sinh nghĩa vụ thứ hai chỉ vì chưa nhận phản hồi.
4. Trước nhận đơn, một A dùng hợp đồng v1 tại mốc 10:00 của nhánh giả định là 290.000đ, B 200.000đ, tổng 490.000đ. Không đạt ngưỡng 750.000đ nên không giảm 78.000đ. Nhánh này chưa hình thành phân bổ lịch sử, khác việc trả sau mua có chính sách bảo lưu ưu đãi. Không cộng nhánh này vào D-501.

</details>

### Bài 4. Thiết kế phân xử khi lượng gộp, thời hạn và quyền kết hợp giao nhau

Một cửa hàng khác bán X, nhà bán S1, đơn vị chiếc, VND. Tất cả dữ kiện sau thuộc ngày 22/12/2026, UTC+07:00; giá là tiền hàng không cộng thuế/phí riêng. Ba ứng viên áp cho toàn bộ lượng X cùng đề xuất trong giỏ: Q-BASE/v1 ưu tiên 90, 120.000đ/chiếc, cả ngày; Q-MEMBER/v1 ưu tiên 20, 110.000đ/chiếc, thành viên đã xác minh, hiệu lực [09:00; 11:00); Q-BULK/v1 ưu tiên 30, 100.000đ/chiếc, từ ba chiếc, cả ngày. Số ưu tiên nhỏ đứng trước. Cả ba cho phép mã G30 giảm 30.000đ khi tiền hàng của X từ 300.000đ; mã chỉ áp một lần và phân bổ đều cho các đơn vị X đồng giá. Giỏ được nhận nguyên lượng, tính lại tại chấp nhận; chưa nhận thì không thu. Đồng hạng khác tiền hoặc quyền kết hợp là xung đột, không có khóa phụ. Các nhánh dưới độc lập.

1. Khách đã xác minh thành viên có hai dòng cùng đề xuất, lượng một và lượng hai. Chấp nhận lúc 10:59:59, đủ tồn. Lập kết quả giá thắng, lượng xét, tổng trước/sau mã và hai ca đối chứng: tách/gộp dòng; cùng ba chiếc nhưng đúng 11:00.
2. Lúc 10:30, cùng lượng ba nhưng quyền thành viên chưa xác định, trong khi Q-BULK đã khớp. Viết kết quả quyết định và hành động với giữ tạm; vì sao không thể thu theo Q-BULK dù rẻ hơn?
3. Quyền thành viên đã xác minh; có thêm Q-M2/v1 cùng ưu tiên 20, cùng hiệu lực và đơn giá 110.000đ nhưng cấm G30. Viết kiểm tra trước công bố và kết quả nếu xung đột lọt tới lúc nhận đơn.
4. Quay về dữ kiện câu 1 không có Q-M2: đơn đã thu/giao đủ, chấp thuận trả một X, bảo lưu ưu đãi phần giữ. Tính nghĩa vụ hoàn và tổng giữ; nêu hai bất biến cho yêu cầu đặt/hoàn bị gửi lại. Lần này chưa hoàn gì, không có phí hay nghĩa vụ điều chỉnh khác.

<details>
<summary>Đáp án gợi ý bài 4</summary>

1. Lượng xét là ba, không phải hai nhóm độc lập. Q-MEMBER/v1 ưu tiên 20 thắng Bulk 30, tiền nền 330.000đ; đạt ngưỡng, giảm 30.000đ, trả 300.000đ, mỗi chiếc thực trả 100.000đ. Tách/gộp không đổi kết quả. Đúng 11:00, Member hết hiệu lực; Bulk thắng 100.000đ/chiếc, nền 300.000đ, sau mã 270.000đ. Bản giỏ 300.000đ trước đó không thay cho xác nhận tổng mới 270.000đ khi ngữ cảnh chấp nhận đã đổi.
2. Chưa bảo đảm người thắng vì Member ưu tiên cao hơn có thể khớp; chưa nhận hoặc thu bằng giá suy đoán. Giữ tạm nếu có phải kết thúc theo kết quả thất bại/khôi phục, có bằng chứng không giữ treo. Chờ nguồn phục hồi rồi tính và xác nhận lại theo hợp đồng; số thấp hơn không được quyền thay chính sách ưu tiên.
3. Chặn công bố hai quy tắc đồng hạng khác quyền kết hợp. Nếu vẫn xuất hiện lúc chạy thì trả xung đột giá, không chọn mã tăng dần và không lùi sang Bulk. Hai đơn giá bằng nhau chưa đủ: khi được dùng G30 tổng là 300.000đ, còn khi cấm mã tổng là 330.000đ, nên kết quả nghiệp vụ khác nhau.
4. Câu 1 đã thu 300.000đ cho ba X, giảm đều 10.000đ/chiếc từ giá nền 110.000đ. Một X được hoàn 100.000đ; hai X giữ 200.000đ, đối chiếu 100.000 + 200.000 = 300.000đ sau hoàn thành công. Gửi lại cùng mã đặt/cùng nội dung trả cùng đơn, không giữ hoặc thu thêm; khác nội dung phải phát hiện xung đột. Gửi lại kết quả cho cùng nghĩa vụ hoàn chỉ ghi một khoản thành công 100.000đ, không nhân lượng trả hay lũy kế hoàn; trước bằng chứng thành công chưa báo đã hoàn.

</details>

## Câu hỏi tự kiểm tra

1. Tại sao một giá thấp hơn vẫn có thể thua phân xử mà không phải lỗi tính tiền?
2. Khi chỉ một ứng viên ưu tiên thấp chưa rõ quyền dùng, có luôn phải dừng quyết định giá không?
3. Hai quy tắc cùng đơn giá và cùng ưu tiên có chắc chắn tương đương không?
4. Vì sao phiên bản mới hơn không tự là ứng viên ưu tiên cao hơn?
5. Tăng lượng có thể làm đơn giá giảm, vậy tại sao không được nhận ít hơn lượng khách yêu cầu ở bậc giá cao hơn?
6. Vì sao tổng tiền phần giữ sau trả hàng có thể khác tổng của một giỏ mới chứa đúng những món còn lại?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Chính sách đã chọn phân xử theo ưu tiên trong tập được phép, không mặc định lấy thấp nhất. Muốn bảo đảm giá có lợi nhất phải đổi hợp đồng và kiểm lại quyền kết hợp, không âm thầm thay cách tính ở màn thanh toán.
2. Không luôn phải dừng: có thể quyết định khi một ứng viên chắc chắn thắng và phần chưa rõ không thể đổi người thắng hoặc bất kỳ điều kiện phụ thuộc nào. Phải giữ trạng thái chưa rõ/chưa xét đúng thực tế; không biến nó thành không khớp.
3. Không; quyền voucher, điều kiện thuế/phí hoặc phạm vi cam kết có thể khác. Cần so kết quả nghiệp vụ đầy đủ và áp chính sách đồng hạng; không khử trùng hai chính sách chỉ vì số tiền bằng nhau.
4. Phiên bản xác định nội dung hiện hành của một quy tắc theo hiệu lực; ưu tiên xác định quan hệ giữa những ứng viên đủ điều kiện. Lấy bản mới nhất toàn hệ thống sẽ bỏ qua các nguồn giá vốn được ưu tiên cao hơn.
5. Bậc lượng dùng lượng chuẩn hóa được chấp nhận, không phải ý định ban đầu hoặc lượng kho tự cắt xuống. Khi không đủ lượng theo ca nguyên giỏ, chưa nhận; khách chọn lượng khác thì cần tính lại giá, ưu đãi và xác nhận tổng phù hợp.
6. Đơn đã nhận có phân bổ lịch sử và chính sách hoàn cụ thể, trong khi giỏ mới chưa hình thành cam kết nên xét lại ngưỡng và điều kiện hiện hành. Chỉ khi chính sách nêu rõ mới được điều chỉnh ưu đãi sau mua, không tự tái tính bằng giỏ mới.

</details>

## Checklist nghiệm thu

- [ ] Mỗi ứng viên có đúng biến thể/đề xuất, đơn vị, tiền tệ, lượng xét, quyền khách, thời hạn và phiên bản.
- [ ] Có ca phân biệt giá bán thay thế với voucher; ứng viên thua không tạo thêm một lần giảm tiền.
- [ ] Quy ước thứ tự và cách phân xử đồng hạng được công bố; bộ ca có người thắng không rẻ nhất.
- [ ] Phân biệt không khớp, chưa rõ, chưa đánh giá và lỗi; không tự dùng giá chuẩn để che nguồn ưu tiên cao chưa xác định.
- [ ] Ca bằng đúng mốc đầu/cuối dùng cùng múi giờ và thời điểm quyết định có thẩm quyền cho cả giỏ.
- [ ] Lượng bậc giá được chuẩn hóa; tách/gộp cùng đề xuất không đổi kết quả, khác nhà bán/đơn vị không bị cộng chéo.
- [ ] Giá, quyền kết hợp và phân bổ dùng ảnh chụp nhất quán; phản hồi giỏ cũ không ghi đè phiên bản hiện tại.
- [ ] Tổng mới do thay lượng/quyền/thời điểm được khách xác nhận theo hợp đồng trước nhận hoặc thu tiền.
- [ ] Hai khách tranh chiếc cuối không tạo cam kết vượt tồn; thất bại nhận đơn có kết quả xử lý giữ tạm rõ ràng.
- [ ] Gửi lại cùng mã/cùng nội dung không tạo đơn, giữ hoặc thu mới; thay nội dung với mã cũ được nhận diện.
- [ ] Phân bổ và phần dư cộng đúng tổng; hoàn một phần bám lượng và thực trả lịch sử, không tính lại giá hiện hành.
- [ ] Hoàn có nghĩa vụ, tham chiếu và kết quả riêng; bản tin lặp không tăng lũy kế, chưa xác nhận thì không báo đã hoàn.

## Kết luận

Khi nhiều mức giá cùng có hiệu lực, kết quả đúng bắt đầu từ một ngữ cảnh mua đầy đủ và một chính sách phân xử đã chọn, không bắt đầu bằng số tiền nhỏ nhất tìm thấy. Cần chọn đúng một giá bán nền cho từng lựa chọn mua, tách nó khỏi ưu đãi kết hợp, dùng thời điểm và phiên bản nhất quán, rồi bảo toàn giá/phân bổ đã chấp nhận trong suốt vòng đời đơn.

Một thiết kế đạt yêu cầu phải giải thích được cả bốn câu hỏi: **vì sao giá này thắng, khách đã xác nhận số tiền nào, quyền giữ và thu có bị nhân đôi không, và mỗi phần hàng được hoàn theo số tiền lịch sử nào**. Nếu thiếu một câu trả lời, một bảng ưu tiên có vẻ hợp lý vẫn có thể dẫn đến đơn sai tiền hoặc sai quyền lợi.

## Tài liệu tham khảo

1. [commercetools — Pricing and discounts overview](https://docs.commercetools.com/api/pricing-and-discounts-overview): Tra phạm vi giá theo biến thể, tiền tệ, nhóm khách, kênh và hiệu lực; đối chiếu ranh giới giữa giá và ưu đãi.
2. [commercetools — Price selection](https://docs.commercetools.com/learning-price-and-discount-your-products/price-calculation/price-selection): Tra cách một nền tảng định nghĩa lựa chọn giá và bậc lượng; dùng để so với hợp đồng giả định, không coi bảng ưu tiên Mộc là mặc định của nền tảng.
3. [Shopify Help Center — Combining discounts](https://help.shopify.com/en/manual/discounts/discount-combinations): Tra các lớp ưu đãi và quyền kết hợp để kiểm riêng bước chọn giá nền với bước giảm tiền.
4. [Stripe — Understanding refund statuses](https://support.stripe.com/questions/understanding-refund-statuses?locale=en-GB): Tra việc phân biệt trạng thái xử lý và kết quả hoàn tiền, hỗ trợ đặc tả theo dõi RF-501 thay vì coi gửi yêu cầu là hoàn tất.

Các nguồn giúp đối chiếu khái niệm và cách một dịch vụ vận hành. Thứ tự ưu tiên, ngưỡng, phân bổ, khoảng hiệu lực và chính sách bảo lưu trong ca Mộc là hợp đồng học tập đã nêu, không được suy thành quy tắc chung của các dịch vụ tham khảo.
