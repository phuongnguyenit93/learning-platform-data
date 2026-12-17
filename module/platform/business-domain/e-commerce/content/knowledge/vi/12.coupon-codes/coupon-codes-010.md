# Thực hành nghiệm thu mã chỉ còn một lượt với hai yêu cầu đặt hàng đồng thời

> **Trọng tâm bài học:** Thiết kế bộ nghiệm thu chứng minh hai ý định mua độc lập không cùng sở hữu lượt mã cuối, đồng thời mỗi đơn được nhận có đủ hàng và đúng tổng khách xác nhận. **Nguyên tắc cốt lõi:** Tách xem trước, giữ quyền, dùng lượt và tiền thực tế; gửi lại, hết hạn hoặc trả một phần không được nhân thêm đơn, quyền hay khoản thu/hoàn.

## Mục tiêu học tập

- Thiết lập hợp đồng mã với điểm giữ, điểm dùng, hạn giữ và điều kiện giải phóng đủ rõ để kết luận từng ca.
- Thiết kế các ca đối chứng tách tranh lượt cuối khỏi tranh tồn cuối và hạn mức riêng của khách.
- Kiểm chứng hai ý định độc lập và yêu cầu gửi lại bằng số đơn, chủ sở hữu lượt, lượng giữ và các bất biến C/H/U.
- Phân xử hủy, hết hạn và tiền đến muộn theo nguồn sự kiện có thẩm quyền, không dựa vào thứ tự phản hồi trên máy khách.
- Tính thực trả từng dòng và quyền hoàn một phần từ phân bổ lịch sử; lập hồ sơ đạt, không đạt hoặc chưa kết luận có bằng chứng.

## 1. Đầu ra của buổi thực hành: chứng minh một quyền không được hứa hai lần

Hai khách đều có thể nhập cùng mã, nhìn thấy cùng một khoản giảm và bấm đặt gần như cùng lúc. Nếu mã chỉ còn một lượt, hai màn hình xem trước hợp lệ không cho phép cửa hàng nhận cả hai đơn có giảm. Ngược lại, chỉ thấy một màn hình báo thành công cũng chưa chứng minh hệ thống đúng: yêu cầu còn lại có thể đã tạo một đơn không được trả về, hoặc một lần gửi lại có thể giữ thêm tồn và trừ lượt lần nữa.

Bài thực hành này xây một bộ nghiệm thu từ **hợp đồng mã, dữ liệu độc lập, trình tự sự kiện, kết quả từng yêu cầu và đối soát tiền/quyền**. Đích đến không phải chứng minh giao diện khóa nút nhanh, mà là chứng minh chỉ một ý định mua được cam kết hưởng lượt cuối, còn các nhánh không thành công không để lại tác động ngoài chính sách.

Kết thúc bài, người học cần bàn giao được:

1. Hồ sơ chương trình xác định thế nào là một lượt, lúc nào giữ, lúc nào dùng và lúc nào được trả quyền.
2. Bộ dữ liệu đủ để tách lỗi tranh mã khỏi lỗi tranh tồn, thiếu ngân sách hoặc thay đổi giỏ.
3. Bảng kỳ vọng cho hai yêu cầu độc lập, một yêu cầu gửi lại và một yêu cầu đổi nội dung với cùng mã tham chiếu.
4. Bằng chứng liên kết từ yêu cầu đến đơn, quyền mã, lượng giữ và khoản tiền, không dựa riêng vào ảnh chụp thông báo.
5. Kết quả kiểm tra hết hạn, hủy, tiền đến muộn và trả một phần mà không nhân lượt hoặc hoàn sai thực trả.

Đây là bài nghiệm thu nghiệp vụ thương mại điện tử. Việc chọn cơ chế khóa hay thiết kế xử lý đồng thời thuộc nhóm triển khai; người phân tích phải nêu **kết quả được phép và không được phép**, không dùng một giải pháp kỹ thuật thay cho tiêu chí kiểm chứng.

## 2. Khóa hợp đồng mã trước khi chạy hai yêu cầu

### 2.1. Chính sách mẫu của cửa hàng Mộc

Mọi thời gian, hạn mức và chính sách dưới đây là dữ liệu giả định phục vụ thực hành. Mỗi ca kiểm thử được dựng lại độc lập từ bộ đầu vào đã nêu, trừ những bước được ghi rõ là cùng một chuỗi tiếp nối.

| Thuộc tính | Giá trị dùng cho bộ nghiệm thu |
|---|---|
| Nhà bán, kênh và đồng tiền | Nhà bán S1, website, VND; không trộn chào bán của nhà bán khác |
| Mã và chương trình | Mã công khai `MOC100`, thuộc chương trình `CT-MOC` |
| Lợi ích | Giảm cố định 100.000đ tiền hàng cho một lần mua hợp lệ |
| Ngưỡng | Tiền hàng của A và B thuộc S1, sau giảm trực tiếp ở dòng và trước chính mã này, từ 900.000đ trở lên |
| Hàng được nhận giảm | A và B trong bộ mẫu; phân bổ theo tỷ trọng tiền hàng đủ quyền |
| Kết hợp | Không có ưu đãi khác trong ca cơ sở; không tự đổi sang mã khác |
| Cửa sổ tạo quyền mới | Từ 09:00 đến trước 10:00 ngày thực hành, múi giờ `Asia/Ho_Chi_Minh` |
| Lượt còn lại | Toàn mã còn đúng một lượt; giới hạn chiến dịch và ngân sách còn đủ, không là nguyên nhân chặn trong ca cơ sở |
| Giới hạn khách | Tối đa một lần dùng mã cho mỗi tài khoản khách đủ điều kiện; K1 và K2 đều chưa giữ hoặc dùng lượt nào |
| Đơn vị đếm | Một ý định mua được nhận với mã là một lần sử dụng; hai áo trong một dòng không được đếm thành hai lượt |
| Điểm giữ lượt | Khi cửa hàng chấp nhận yêu cầu đặt hàng có mã và cùng bảo vệ đủ tồn cho giỏ đã xác nhận |
| Điểm dùng lượt | Khi kết quả thu tiền thành công được ghi nhận có thẩm quyền trong hạn của quyền đang giữ |
| Hạn giữ | Mười phút từ lúc nhận đơn chờ trả; khoảng còn hiệu lực gồm mốc đầu và không gồm mốc hết hạn |
| Qua giờ đóng chương trình | Quyền đã được giữ hợp lệ trước 10:00 được thanh toán tới hạn riêng; không tạo quyền mới từ 10:00 |
| Hủy trước thu | Nếu hủy được chấp nhận trước khi lượt chuyển sang đã dùng, giải phóng quyền đang giữ đúng một lần |
| Sau thu thành công | Hủy hoặc trả hàng xử lý tiền theo dòng gốc; trong chính sách mẫu, không khôi phục lượt mã đã dùng |
| Tiền đến sau quyền kết thúc | Ghi nhận tiền thực đến, không tự phục hồi đơn/quyền; đối soát và hoàn tiền không được phép giữ theo chính sách mẫu |
| Hành vi khi mất mã | Yêu cầu đang xác nhận 900.000đ bắt buộc có `MOC100`; không nhận đơn giá đầy đủ thay khách |

Cần có bằng chứng đã chốt những dòng này trước buổi kiểm thử. Nếu nhóm chưa chọn điểm dùng lượt, không thể quyết định đúng một đơn chờ thanh toán phải hiện ở bộ đếm “đang giữ” hay “đã dùng”. Nếu chưa chốt chính sách hủy, không thể lấy việc lượt chưa được khôi phục làm lỗi một cách tự động.

### 2.2. “Còn một lượt” là một ảnh chụp có phạm vi

Ảnh chụp đầu vào phải chỉ rõ đó là số còn lại của **mã MOC100**, không phải một số đếm bất kỳ trên banner. Một chiến dịch có thể có nhiều mã dùng chung giới hạn; một khách có thể đã giữ lượt ở giỏ khác; ngân sách có thể không đủ 100.000đ dù bộ đếm mã vẫn còn một.

Trong ca cơ sở, những điều kiện ngoài mã được đặt đủ rộng để xác định nguyên nhân duy nhất. Sau đó mới thu hẹp tồn hoặc hạn khách trong các ca độc lập. Không kết luận “chặn được hai người” là đạt nếu thực tế cả hai đều bị chặn do ngân sách bằng không.

### 2.3. Không biến giờ trên máy khách thành điểm phân xử

Nút đặt được bấm lúc nào chỉ là dữ kiện hành trình. Điểm quyết định là sự kiện có thẩm quyền của cửa hàng theo chính sách đã chốt. Màn hình K1 có thể bấm trước nhưng phản hồi về sau K2; điều đó không đủ để xác định K1 phải thắng.

Bộ nghiệm thu không bắt buộc K1 luôn thắng. Nó bắt buộc **khi còn đủ đầu vào và không có lỗi ngoài ca, chỉ một bên được chấp nhận với mã; bên nào thắng cũng để lại một chuỗi bằng chứng nhất quán**. Muốn thử riêng nhánh K1 thắng hoặc K2 thắng, điều khiển thứ tự tiếp cận điểm quyết định trong dữ liệu thử, không sửa kỳ vọng dựa trên thứ tự ảnh chụp sau chạy.

## 3. Chuẩn bị dữ liệu để mỗi nguyên nhân đều có đối chứng

### 3.1. Sản phẩm và hai giỏ cơ sở

| Mã hàng/biến thể | Đơn vị mua | Giá bán nền | Lượng mỗi giỏ | Tiền hàng mỗi giỏ | Tồn khả dụng đầu ca cơ sở |
|---|---|---:|---:|---:|---:|
| A-DO-M | Một áo A đỏ, cỡ M | 300.000đ/chiếc | 2 | 600.000đ | 4 chiếc |
| B-DEN | Một túi B đen | 400.000đ/chiếc | 1 | 400.000đ | 2 chiếc |
| **Tổng** | | | **3 đơn vị** | **1.000.000đ** | Đủ cho cả hai giỏ nếu không có giới hạn mã |

Cả hai sản phẩm đang mở bán cho đúng kênh, địa chỉ và khách. Giá mẫu không có thuế cộng riêng, không có phí giao, điểm thưởng, thẻ quà tặng hoặc nguồn thanh toán thứ hai. Những thành phần bằng không này là **đã biết bằng không theo dữ liệu mẫu**, không phải dữ kiện chưa tính được.

Giỏ G1 của K1 có phiên bản V7; giỏ G2 của K2 có phiên bản V3. Mỗi giỏ gồm hai A-DO-M và một B-DEN, đủ ngưỡng và hiện mã xem trước giảm 100.000đ. Khách đều xác nhận tổng phải trả 900.000đ và yêu cầu chỉ đặt nếu được áp mã.

| Yêu cầu logic | Người mua | Giỏ/phiên bản | Mã ý định mua | Nội dung được xác nhận |
|---|---|---|---|---|
| R1 | K1 | G1/V7 | I1 | 2 A, 1 B, S1, MOC100, tổng 900.000đ |
| R2 | K2 | G2/V3 | I2 | 2 A, 1 B, S1, MOC100, tổng 900.000đ |
| R1 gửi lại | K1 | G1/V7 | I1 | Giữ nguyên toàn bộ nội dung của R1 |
| R1 đổi nội dung | K1 | G1/V8 | I1 | Đổi số lượng hoặc mã nhưng cố dùng lại I1 |

I1 và I2 là hai ý định mua khác nhau. Việc G1 và G2 có các dòng giống hệt không làm chúng trở thành một yêu cầu. Ngược lại, gửi lại R1 qua một kết nối khác không tự tạo ý định mới nếu vẫn cùng chủ thể, cùng I1 và cùng nội dung.

### 3.2. Ba biến thể độc lập để tránh nghiệm thu “đúng nhờ chặn nhầm”

| Ca | Lượt MOC100 | Tồn A/B khả dụng | Điều cần chứng minh |
|---|---:|---|---|
| C-MA | 1 | A = 4, B = 2 | Hai giỏ đều có thể được đáp ứng về hàng, nhưng chỉ một giỏ được nhận có mã |
| C-TON | 2 | A = 2, B = 2 | Mã đủ cho hai, nhưng chỉ một giỏ đủ hai A; nhánh thua không làm mất thêm lượt |
| C-CAHAI | 1 | A = 2, B = 2 | Chỉ một bên giữ được cả hàng và mã; không có bên giữ mã mà mất hàng hoặc giữ hàng nhưng đơn đã bị từ chối |

Mỗi ca bắt đầu bằng dữ liệu mới. Không chạy C-TON trên quyền đã dùng của C-MA rồi gọi đó là “mã còn hai lượt”. Không đổi tồn bằng tay giữa hai yêu cầu đang chạy để ép một kết quả mong muốn.

### 3.3. Phiếu đầu vào và phạm vi bằng chứng

Phiếu chạy cần có mã ca, thời điểm dựng dữ liệu, phiên bản chính sách, hai mã giỏ và ý định, lượng khả dụng, trạng thái quyền mã, ngân sách liên quan, địa chỉ và số tiền xác nhận. Chỉ lưu dữ liệu thử cần thiết; không đưa mã cá nhân thật hay dữ liệu thanh toán thật vào ảnh chụp lớp học.

Nếu không chứng minh được cả hai yêu cầu đã đi vào cùng khoảng tranh chấp, một kết quả một-thành-công-một-thất-bại có thể chỉ là hai lần mua nối tiếp. Ca đó vẫn kiểm được giới hạn thông thường, nhưng chưa đủ bằng chứng cho yêu cầu đồng thời.

## 4. Định nghĩa trạng thái và các bất biến cần đối soát

### 4.1. Ba nhóm số không được trộn

Trong phạm vi một lượt MOC100 còn lại, đặt:

- `C`: lượt đang khả dụng về mặt bộ đếm.
- `H`: lượt đang giữ cho các ý định đã được nhận nhưng chưa dùng/kết thúc quyền.
- `U`: lượt đã dùng theo chính sách mẫu, chưa có sự kiện khôi phục hợp lệ.

Khi không có thay đổi cấu hình hoặc khôi phục sau dùng, cần bảo toàn:

```text
C + H + U = 1
C >= 0; H >= 0; U >= 0
H + U <= 1
```

Việc chuyển một lượt từ H sang U không được làm C giảm lần nữa. Hủy trước thu chuyển H về C đúng một lần. Trả một phần sau dùng không thay đổi U trong chính sách mẫu.

C bằng một sau 10:00 không có nghĩa có thể nhận đơn mới. **Bộ đếm còn khả dụng và điều kiện thời gian đều phải đạt**. Báo cáo phải phân biệt “còn một lượt chưa dùng” với “hiện được phép tạo một quyền mới”.

### 4.2. Lượng hàng giữ, lượng phân bổ và lượng thực xuất

Giữ hai A cho đơn chưa trả làm lượng A được hứa cho giỏ mới giảm hai. Khi đơn trả tiền, chuyển lượng đó từ giữ chờ trả sang phân bổ cho đơn đã trả, không trừ thêm hai A khỏi khả dụng. Hàng chỉ thực xuất theo sự kiện kho/giao có thẩm quyền riêng.

Một bộ đếm “tồn = 2” không đủ nếu không biết nó là tồn vật lý, khả dụng hay đang giữ. Trong C-MA, sau khi nhận một đơn, kết quả mong đợi là hai A và một B đã được giữ; A khả dụng cho yêu cầu khác còn hai, B còn một. Bên thua vì mã không được để lại một giữ tạm treo ngoài cơ chế xử lý đã chốt.

### 4.3. Tiền là một vòng đời riêng

| Giai đoạn | Có thể khẳng định | Chưa được khẳng định |
|---|---|---|
| Giỏ xem trước | Đang đủ điều kiện hiển thị giảm 100.000đ | Đã giữ mã, giữ hàng hoặc thu tiền |
| Đơn chờ trả được nhận | Một đơn, một quyền giữ mã, đủ lượng giữ; nghĩa vụ dự kiến 900.000đ | Đã thu 900.000đ |
| Gửi yêu cầu trả | Đã yêu cầu xử lý khoản tiền theo tổng xác nhận | Tiền chắc chắn đã thu hoặc đã thất bại |
| Có bằng chứng thu thành công trong hạn | Một khoản thu 900.000đ, lượt chuyển H sang U | Callback lặp là khoản thu mới |
| Trả một phần được chấp thuận | Phát sinh quyền/nghĩa vụ hoàn theo lượng và thực trả gốc | Đã hoàn tiền chỉ vì vừa tạo yêu cầu |
| Hoàn được xác nhận thành công | Ghi khoản hoàn thực tế đúng một lần | Tự khôi phục lượt mã hoặc tồn bán được |

Nếu một yêu cầu thất bại vì mã nhưng khách vẫn bị thu tiền, bài toán không được đóng bằng cách sửa thông báo. Phải chỉ ra giao dịch tiền thực tế và kết quả khắc phục theo chính sách; đó là lỗi cần báo trong nghiệm thu.

## 5. Thiết kế cách chạy để tạo tranh chấp thật và thu bằng chứng đúng

### 5.1. Tách chuẩn bị, phát yêu cầu và quan sát

1. Dựng lại một ca độc lập, xác minh hai giỏ, trạng thái mã và tồn bằng nguồn có thẩm quyền của môi trường thử.
2. Mở hai phiên của K1 và K2. Kiểm tra mỗi phiên đang xác nhận đúng giỏ, phiên bản, mã và 900.000đ; không dùng chung một tài khoản để vô tình biến ca thành tranh hạn khách.
3. Chuẩn bị hai yêu cầu khác I1/I2 và một điểm phối hợp để chúng cùng đang chờ vào bước chấp nhận. Đội kỹ thuật cung cấp phương tiện chạy được kiểm soát; người nghiệm thu lưu bằng chứng khoảng xử lý giao nhau.
4. Phát hai yêu cầu, ghi nhận cả kết quả phản hồi và mã tham chiếu. Không bấm đặt thêm với ý định mới chỉ vì chờ phản hồi lâu.
5. Đọc trạng thái đơn, giữ mã, lượng hàng và tiền của cả I1/I2. Chờ tác vụ ngắn hạn kết thúc theo điều kiện quan sát đã thống nhất trước khi kết luận không còn giữ treo.
6. Đối chiếu các bất biến và số tiền, không chỉ đánh dấu hai thông báo trên giao diện.

“Gửi đồng thời” ở đây yêu cầu có khả năng tranh cùng quyền còn lại, không phải hai người phải bấm chính xác cùng một phần nghìn giây. Bằng chứng thời gian cần đủ để chứng minh tình huống đã đi qua nhánh tranh chấp. Không lấy việc hai nút được bấm trong cùng một giây làm bằng chứng duy nhất.

### 5.2. Hồ sơ quan sát cho mỗi ý định

| Nhóm bằng chứng | Trường cần đối chiếu |
|---|---|
| Yêu cầu | Người mua, ý định, phiên bản giỏ, nội dung xác nhận, điều kiện bắt buộc có mã |
| Quyết định | Được nhận/từ chối/chưa xác định; lý do và thứ tự quyết định có thẩm quyền |
| Đơn | Mã đơn, dòng/biến thể/nhà bán, lượng, tổng và căn cứ giảm |
| Mã ưu đãi | Quyền giữ/dùng, ý định sở hữu, hạn, phạm vi giới hạn và lịch sử chuyển |
| Hàng | Lượng giữ hoặc phân bổ của từng dòng; không tính trùng các giai đoạn |
| Tiền | Nghĩa vụ, yêu cầu xử lý, tham chiếu thu/hoàn và kết quả xác nhận |
| Phản hồi | Thông điệp cho khách có đúng với trạng thái thực tế và đúng giỏ hiện hành không |

Đặt một khoảng chờ quan sát phù hợp với môi trường không có nghĩa tự hứa mọi hệ thống hoàn tất trong một thời gian cố định. Nếu kết quả tiền đang chưa rõ, ghi “chưa rõ” và giữ ca ở trạng thái cần đối soát, thay vì chờ hết một con số giây rồi tự ghi thất bại.

## 6. Sản phẩm mẫu: hồ sơ nghiệm thu từ tranh lượt đến hoàn một phần

### 6.1. Nhánh minh họa K1 được nhận trước

Ca này dùng C-MA: A khả dụng bốn, B khả dụng hai, mã còn một. Hai yêu cầu bắt đầu trong khoảng tranh chấp lúc trước 10:00. Giả sử quyết định có thẩm quyền của R1 được chấp nhận trước R2. Đây là **một kết quả hợp lệ minh họa**, không phải quy tắc ưu tiên tên K1.

| Bước | Sự kiện | Kết quả nghiệp vụ cần có |
|---|---|---|
| 0 | Hai giỏ đều xem trước có mã | C = 1, H = 0, U = 0; chưa có giữ do chỉ xem trước |
| 1 | Cửa hàng nhận R1/I1 | Tạo D1 với 2 A, 1 B, tổng 900.000đ; giữ một lượt cho I1 và giữ đúng hàng |
| 2 | R2/I2 được phân xử với cùng lượt cuối | Từ chối nhận đơn có MOC100 vì lượt không còn khả dụng; không tạo đơn 1.000.000đ thay khách |
| 3 | Phản hồi thành công của R1 bị mất ở phía khách | D1 và quyền giữ vẫn có thật; không hủy chúng chỉ do khách chưa thấy phản hồi |
| 4 | K1 gửi lại I1 cùng nội dung | Trả cùng kết quả D1, kèm trạng thái hiện tại; không tạo D2 hay gia hạn quyền giữ |
| 5 | K1 gửi I1 nhưng đổi lượng | Nhận diện nội dung không khớp ý định đã nhận; không coi phần tăng là giao dịch cũ |
| 6 | K2 xem lại sau từ chối | Báo mã không còn sẵn cho lần đặt này; có thể đề nghị xem giá không mã, nhưng chỉ đặt sau một xác nhận mới |

Sau bước 2, các tổng đối soát của C-MA phải là:

```text
Mã MOC100: C = 0; H = 1; U = 0
Số đơn đã nhận theo I1/I2: 1
Lượng A đang giữ cho hai ý định: 2
Lượng B đang giữ cho hai ý định: 1
A còn khả dụng: 2; B còn khả dụng: 1
Tiền đã thu của cả hai: 0đ
```

Một bản ghi yêu cầu bị từ chối hoặc một sự kiện kiểm tra không đồng nghĩa một đơn hàng được nhận. Nếu cửa hàng có hồ sơ nháp cho ý định thua, phải chứng minh hồ sơ đó không giữ hàng, không giữ mã, không sinh yêu cầu thu và không bị hiển thị như một đơn đã xác nhận.

### 6.2. Nhánh K2 thắng là ca chạy khác

Dựng lại dữ liệu ban đầu rồi điều khiển R2 được phân xử trước. Kỳ vọng đảo tên người sở hữu nhưng không đổi tổng: chỉ một đơn 900.000đ, một quyền giữ, hai A và một B được giữ.

Nếu K1 luôn thắng chỉ vì dùng chung một mã ý định do lỗi dữ liệu thử, ca chưa chứng minh hai người cạnh tranh. Nếu K2 thắng thì R1 nhận thông báo chung chung “lỗi mạng”, nhưng hồ sơ cho thấy đã bị từ chối vì mã, cần phân biệt lỗi phản hồi với lỗi giới hạn. Không xóa lỗi trải nghiệm chỉ vì bộ đếm cuối đúng.

### 6.3. Ca cả hai bị từ chối có được coi là đạt?

Với đầy đủ dữ liệu hợp lệ của C-MA và không có lỗi ngoài ca, kỳ vọng là một bên được nhận. Hai bên đều bị từ chối không làm vượt lượt, nhưng cũng không đáp ứng quyền mua của một bên đủ điều kiện. Nếu lỗi nguồn ngoài khiến kết quả thực sự chưa xác định, đánh dấu ca chưa kết luận, thu nguyên nhân và chạy lại sau khi khôi phục điều kiện; không đổi kỳ vọng thành “tối đa một” để hợp thức hóa mọi thất bại.

### 6.4. Hồ sơ kết quả mẫu đầu-cuối

Đây là **kết quả kỳ vọng minh họa**, không phải tuyên bố đã chạy trên một hệ thống thật. Đầu vào là C-MA của cửa hàng Mộc: hai tài khoản, hai ý định I1/I2, mỗi giỏ 2 A × 300.000đ + 1 B × 400.000đ; MOC100 giảm 100.000đ, tồn A/B = 4/2 và còn một lượt. Hai khách cùng xác nhận 900.000đ, không có phí hoặc thuế cộng riêng. D1 được nhận lúc 09:40, hạn giữ tới trước 09:50; chương trình tạo quyền mới tới trước 10:00.

Sản phẩm bàn giao là bảng kết quả sau, đi cùng liên kết bằng chứng thực tế khi chạy. Ký hiệu lượng ở đây luôn theo thứ tự A/B; tiền là tổng thực tế của cả I1/I2 trong đúng chuỗi này.

| Mốc/sự kiện | Đơn, quyền mã và lượng hàng | Thu / hoàn thành công lũy kế | Bằng chứng phải gắn khi chạy |
|---|---|---|---|
| Hai yêu cầu vào khoảng tranh chấp | Chưa cam kết; C/H/U = 1/0/0; A/B khả dụng = 4/2 | 0đ / 0đ | Phiếu đầu ca, nội dung hai giỏ và khoảng xử lý giao nhau |
| 09:40, nhận I1; I2 thua vì mã | Một D1 tổng 900.000đ; C/H/U = 0/1/0; D1 giữ A/B = 2/1, khả dụng = 2/1 | 0đ / 0đ | Quyết định nhận I1, từ chối I2, chủ sở hữu quyền và hạn 09:50 |
| K1 gửi lại I1 sau mất phản hồi | Vẫn D1, cùng lượng và hạn; không có đơn giá đầy đủ cho I2 | 0đ / 0đ | Liên kết lần gửi lại với D1 và đối chiếu không có tác động tăng |
| 09:42, xác nhận thu D1 rồi lặp thông báo | C/H/U = 0/0/1; lượng giữ chờ trả chuyển sang phân bổ, A/B khả dụng vẫn 2/1 | 900.000đ / 0đ | Một tham chiếu thu; lịch sử H sang U và lịch sử lượng hàng |
| D1 giao đủ 2 A và 1 B | Lượng đã phân bổ chuyển thành thực xuất, không giảm khả dụng thêm lần nữa | 900.000đ / 0đ | Dòng xuất/giao nối D1-A, D1-B; phân bổ giảm A/B = 60.000đ/40.000đ |
| Chấp thuận trả một A; khoản hoàn đang xử lý | Một nghĩa vụ 270.000đ; U vẫn 1, chưa ghi hoàn thành công; hàng trả chưa được kết luận bán lại | 900.000đ / 0đ | Lượng trả một, thực trả 270.000đ/chiếc và một tham chiếu RF1 |
| RF1 được xác nhận thành công rồi thông báo lặp | Không phát sinh hoàn thứ hai; U vẫn 1; không tự tăng tồn bán được | 900.000đ / 270.000đ | Một kết quả hoàn; thu ròng 630.000đ = một A 270.000đ + B 360.000đ |

Nhánh ngoại lệ thay thế mốc thanh toán: nếu D1 đã được xác nhận hết hạn lúc 09:50 rồi mới ghi nhận thu 900.000đ, không đi tiếp các hàng giao/trả ở trên. D1 kết thúc, quyền giữ và hàng được giải phóng một lần; ghi khoản tiền đến muộn và một nghĩa vụ hoàn 900.000đ, chỉ ghi đã hoàn khi có bằng chứng. Nhánh này **độc lập**, không cộng khoản hoàn 900.000đ vào RF1 của chuỗi thành công.

### 6.5. Vì sao hồ sơ được thiết kế như vậy?

1. **Hai ý định, hai tài khoản nhưng cùng đầu vào tiền hàng:** Loại bỏ việc giới hạn khách hoặc ghép nhầm yêu cầu tạo ra kết quả một đơn giả đạt; chỉ thay thứ tự phân xử khi cần kiểm K2 thắng.
2. **Giữ mã và đủ hàng thuộc cùng cam kết được nhận:** Không chấp nhận một bên chiếm mã, bên kia chiếm hàng mà không có đơn hoàn tất được. Kiểm số lượng cuối và chủ sở hữu thay vì áp đặt cơ chế khóa cụ thể.
3. **Tách lượt, lượng và tiền thành ba chuỗi:** H sang U không đồng nghĩa trừ thêm hàng; một thông báo thu lặp không đồng nghĩa có khoản thu mới. Mỗi chuỗi phải nối cùng D1 rồi mới đối soát tổng.
4. **Khóa phân bổ 60.000đ/40.000đ khi nhận giao dịch:** Quyền hoàn một A là 270.000đ dù giỏ còn giữ xuống ngưỡng; đồng thời không suy từ hoàn tiền sang cấp lại lượt. Nhờ đó hồ sơ kiểm được cả quyền mua lẫn quyền sau mua.

## 7. Mở rộng sang tranh tồn, hủy và cuộc đua hết hạn

### 7.1. Tách ba nguồn giới hạn

Trong C-TON, mã có hai lượt còn lại nhưng chỉ có hai A. Sau hai yêu cầu tranh chấp, một đơn có thể được nhận và dùng một lượt giữ; lượt thứ hai phải vẫn khả dụng nếu không có ý định khác sở hữu. Bên thua vì thiếu A không được làm một lượt mã biến mất.

Trong C-CAHAI, kiểm được bất biến một đơn sở hữu đủ bộ quyền. Không chấp nhận kết quả K1 giữ lượt mã còn K2 giữ hai A nhưng không ai có thể hoàn tất. Nếu có các bước giữ tạm bên trong, kết quả cuối ở điểm quan sát phải giải phóng phần không thuộc giao dịch được nhận hoặc còn có hồ sơ xử lý rõ, không biến thành quyền bị thất lạc.

### 7.2. Hủy trước thanh toán và khách thua thử lại

Dựng một ca trước 10:00, D1 đã nhận và đang giữ mã/hàng, chưa có bằng chứng thu thành công. Khi yêu cầu hủy hợp lệ được chấp nhận:

- D1 chuyển sang trạng thái kết thúc theo chính sách, không còn quyền tiếp tục thu như đơn đang chờ bình thường.
- H giảm một, C tăng một; lượng giữ của D1 được giải phóng đúng một lần.
- Sự kiện hủy gửi lại không tăng C lên hai hoặc tăng tồn thêm lần nữa.
- K2 có thể tạo **ý định mới** để tranh quyền đã được giải phóng nếu mọi điều kiện hiện hành còn đạt. Việc từng thua không tạo hàng đợi ưu tiên ngầm.
- Gửi lại I1 sau hủy trả trạng thái kết thúc của D1, không giữ lại lượt như một đơn mới.

Nếu lúc hủy, kết quả tiền đang chưa rõ, không được nói “chưa thu” chỉ vì giao diện còn chờ. Chính sách quyết định kết thúc quyền phải nêu cách đối soát khoản đến muộn. Một yêu cầu hủy chưa được chấp nhận cũng không phải bằng chứng đã trả lại mã.

### 7.3. Hạn giữ và kết quả tiền tại biên

Giả sử D1 được nhận lúc 09:59:58, hạn là 10:09:58. Quyền này có thể tiếp tục sau 10:00 vì đã được tạo trong cửa sổ chương trình. Trong bộ mẫu, mốc xác định thanh toán đúng hạn là lúc cửa hàng ghi nhận kết quả thu thành công có thẩm quyền; tại đúng 10:09:58, quyền không còn hiệu lực.

Chạy các ca độc lập cho kết quả ghi nhận ngay trước hạn, đúng hạn và sau hạn. Phải có một thứ tự kết thúc rõ ràng để cùng một quyền không vừa chuyển H sang U vừa được giải phóng H về C.

Với tiền đến sau khi đơn đã kết thúc, cửa hàng vẫn phải ghi tiền thực thu và theo dõi nghĩa vụ hoàn theo mẫu. Không phục hồi D1 chỉ để làm bộ đếm dễ đối chiếu; không trừ lượt của khách khác đang dùng quyền đã giải phóng. Khoản hoàn tiền đến muộn thuộc giao dịch tiền của D1, không là một lần cấp lại mã.

## 8. Từ đơn được nhận đến tiền từng dòng và hoàn một phần

### 8.1. Chốt phân bổ của đơn D1

Tiếp tục nhánh D1 thắng ở mục 6. D1 được thu thành công 900.000đ trong hạn và sau đó giao đủ. Lượt mã chuyển từ H sang U một lần; lượng chờ trả chuyển sang phân bổ cho đơn đã trả, không trừ tồn hoặc lượt lần hai.

| Dòng đơn | Tiền hàng trước MOC100 | Tỷ trọng | Phần mã phân bổ | Thực trả tiền hàng |
|---|---:|---:|---:|---:|
| D1-A: 2 A | 600.000đ | 60% | 60.000đ | 540.000đ |
| D1-B: 1 B | 400.000đ | 40% | 40.000đ | 360.000đ |
| **Tổng** | **1.000.000đ** | **100%** | **100.000đ** | **900.000đ** |

Mỗi A trong ca này có thực trả 270.000đ. Phân bổ phải gắn với dòng/biến thể và lượng thực mua, không chỉ lưu một số “tổng giảm 100.000đ” ở đầu đơn.

### 8.2. Trả một A không làm lượt mã sống lại

Chính sách mẫu cho phép trả một A sau giao và bảo lưu ưu đãi của phần khách giữ. Không có khoản hoàn trước đó; phí và thuế tách riêng đều bằng không theo bộ mẫu.

1. Chấp thuận trả một A tạo nghĩa vụ hoàn 270.000đ gắn với D1-A và lượng một.
2. Trước khi bên tiền xác nhận, hiển thị đúng “đang xử lý” hoặc trạng thái tương đương, chưa ghi đã hoàn.
3. Khi hoàn RF1 được xác nhận thành công, ghi lũy kế hoàn 270.000đ đúng một lần.
4. Kết quả RF1 gửi lại không tạo một khoản hoàn thứ hai và không cấp lại MOC100 cho K1 hoặc K2.
5. Khách còn giữ một A thực trả 270.000đ và B thực trả 360.000đ, tổng 630.000đ; `270.000 + 630.000 = 900.000đ`.

Không lấy giá niêm yết 300.000đ để hoàn một A. Không dựng lại giỏ một A + một B rồi kết luận còn 700.000đ, mất ngưỡng nên thu hồi cả 100.000đ. Đó là cách đánh giá giỏ mua mới, không phải chính sách hoàn của giao dịch đã chấp nhận ở đây.

### 8.3. Mã được giải phóng trước trả và mã đã dùng sau trả là hai ca khác

Trong ca hủy trước thu, quyền đang giữ có thể được trả theo mục 7. Trong ca trả một A sau thu/giao, lượt đã dùng giữ nguyên U = 1. Đừng dùng kết quả khôi phục của một ca để kỳ vọng cho ca kia.

Ngay cả khi cửa hàng chọn chính sách khác, “khôi phục lượt” phải là sự kiện có điều kiện và có giới hạn riêng. Nó không thay thế công thức hoàn tiền; hoàn 270.000đ cũng không tự suy ra phải khôi phục 0,3 lượt hay một lượt đầy đủ.

## 9. Lập bảng quyết định cho các tình huống dễ nhập nhằng

### 9.1. Luồng kiểm chứng của một ý định có mã

```mermaid
flowchart TD
    A["Nhận ý định và nội dung xác nhận"] --> B{"Đã có cùng ý định?"}
    B -->|"Có"| C{"Cùng nội dung?"}
    C -->|"Có"| D["Trả kết quả hoặc trạng thái hiện tại"]
    C -->|"Không"| E["Báo xung đột, không tạo tác động mới"]
    B -->|"Chưa"| F{"Đủ quyền, thời gian và giỏ hiện hành?"}
    F -->|"Không hoặc chưa rõ"| G["Không cam kết, giải thích đúng bằng chứng"]
    F -->|"Có"| H{"Đủ cả lượt và lượng hàng?"}
    H -->|"Không"| I["Từ chối phương án có mã, không thu thay"]
    H -->|"Có"| J["Nhận một đơn, giữ mã và hàng đúng hạn"]
    J --> K{"Kết quả trong hạn giữ?"}
    K -->|"Thu thành công"| L["Chuyển giữ sang dùng đúng một lần"]
    K -->|"Hủy hoặc hết hạn được xác nhận"| M["Kết thúc quyền, giải phóng đúng một lần"]
    M --> N["Tiền đến muộn được đối soát riêng, không phục hồi"]
    L --> O["Trả một phần theo phân bổ lịch sử, không tự cấp lại mã"]
```

Sơ đồ mô tả hợp đồng kết quả, không yêu cầu kỹ thuật phải triển khai thành từng thao tác tách rời theo đúng hình. Nút “đủ cả lượt và lượng” không được biến thành hai lời hứa độc lập có thể giao cho hai bên khác nhau.

### 9.2. Bảng phân xử dùng khi đọc kết quả

| Quy tắc | Đầu vào/sự kiện | Kết quả cần có | Tác động bị cấm |
|---|---|---|---|
| Q01 | Hai ý định độc lập, một lượt, hàng đủ cả hai | Một đơn có mã, bên kia bị từ chối đúng lý do | Hai đơn cùng sở hữu lượt cuối |
| Q02 | Một ý định đã nhận, gửi lại cùng nội dung | Cùng đơn và quyền, trả trạng thái có thật | Đơn mới, giữ thêm, thu thêm hoặc gia hạn ngầm |
| Q03 | Cùng ý định nhưng thay nội dung | Phản hồi xung đột; muốn đổi cần luồng được xác nhận | Gán phần tăng vào cam kết cũ |
| Q04 | Phản hồi ban đầu mất nhưng quyết định đã có | Tra cứu và nối đúng kết quả cũ | Dựa vào timeout để tạo ý định mới tự động |
| Q05 | Hàng không đủ nhưng mã còn | Không nhận phương án này; không mất lượt không có chủ | Giữ mã treo hoặc thu khi chưa đủ hàng |
| Q06 | Mã hết nhưng hàng còn, yêu cầu bắt buộc có mã | Không nhận tổng cao hơn thay khách | Tạo đơn 1.000.000đ từ xác nhận 900.000đ |
| Q07 | Hủy trước thu được chấp nhận | Giải phóng quyền giữ một lần | Hủy lặp làm tăng hai lượt |
| Q08 | Chuyển thu đúng hạn thành công | H sang U; lưu một khoản thu thực tế | Trừ mã và hàng lần hai |
| Q09 | Kết thúc giữ rồi nhận tiền | Ghi nhận/đối soát tiền, không phục hồi quyền | Tranh lại hoặc chiếm lượt của ý định khác |
| Q10 | Mã đã dùng, trả một A theo ca mẫu | Nghĩa vụ 270.000đ, U giữ nguyên | Hoàn 300.000đ hoặc cấp lại nguyên mã |
| Q11 | Kết quả hoàn gửi lại/chưa rõ | Nối cùng nghĩa vụ và tham chiếu | Phát sinh quyền hoàn trùng |
| Q12 | Lượt được giải phóng sau 10:00 | Bộ đếm có thể còn, nhưng không tạo quyền mới | Dùng C > 0 để bỏ qua giờ đóng |

## 10. Bộ tiêu chí nghiệm thu và cách ghi kết luận

Các ca dưới đây dùng dữ liệu của bài hoặc ca độc lập được ghi rõ. Cần ghi cả kết quả quan sát và mã bằng chứng; “đạt” không thay cho số đơn, số lượt hoặc số tiền cụ thể.

| Mã AC | Cho dữ kiện | Khi thực hiện | Thì phải quan sát được |
|---|---|---|---|
| AC01 | C-MA, mỗi giỏ đã xác nhận 900.000đ, mã còn một | Hai ý định khác nhau tranh chấp ở điểm chấp nhận | Một bên được nhận với mã; một bên không được nhận phương án đó; không có hai quyền sở hữu |
| AC02 | Kết quả AC01 | Đối chiếu toàn bộ I1/I2 | Một đơn, H = 1, U = 0, C = 0; giữ hai A và một B; chưa thu tiền |
| AC03 | Dựng lại C-MA và đảo thứ tự được phân xử | Cho R2 vào trước | Chủ sở hữu đổi được sang K2, nhưng mọi tổng quyền/hàng không đổi |
| AC04 | Một yêu cầu thắng đã tạo D1 nhưng mất phản hồi | Gửi lại cùng chủ thể/I1/nội dung | Trả D1 hoặc trạng thái hiện tại của D1; số đơn/giữ/hạn giữ không tăng |
| AC05 | I1 đã nhận mua hai A | Gửi I1 đổi thành ba A | Phát hiện xung đột; không ghi thêm A hay thu thêm bằng ý định cũ |
| AC06 | R2 thua vì mã; khách chỉ xác nhận 900.000đ | Hệ thống trả kết quả | Không có đơn giá đầy đủ, không gửi thu 1.000.000đ; lựa chọn khác cần xác nhận mới |
| AC07 | C-TON độc lập: mã hai lượt, A chỉ đủ một giỏ | Hai ý định tranh chấp | Một quyền giữ hợp lệ; lượt còn lại không bị mất do ý định thiếu hàng |
| AC08 | C-CAHAI độc lập: mã một lượt, A đủ một giỏ | Hai ý định tranh chấp | Một đơn sở hữu cả lượt và hàng; không chia hai tài nguyên cho hai ý định không hoàn tất |
| AC09 | D1 giữ mã chưa thu; chương trình còn mở | Chấp nhận hủy rồi nhận lại cùng sự kiện hủy | H về 0, C về 1 đúng một lần; lượng giữ giải phóng một lần |
| AC10 | I1 của D1 đã hủy | Khách gửi lại I1 | Trả trạng thái đã kết thúc, không tự tạo đơn và giữ mã lại |
| AC11 | D1 còn hạn giữ, chưa dùng lượt | Nhận xác nhận thu 900.000đ hợp lệ rồi nhận lại thông báo | H = 0, U = 1; một khoản thu; không trừ hai lượt hoặc hai lần lượng khả dụng |
| AC12 | D1 giữ từ 09:59:58 đến trước 10:09:58 | Kết quả thu có thẩm quyền tới trước hạn sau 10:00 | Quyền được giữ từ trước tiếp tục đúng chính sách; giờ đóng không tự làm mất nó |
| AC13 | Một ca độc lập tại đúng mốc hết hạn | Phân xử hết hạn và kết quả tiền | Chỉ có một kết quả quyền cuối theo hợp đồng; không vừa dùng vừa giải phóng cùng lượt |
| AC14 | D1 đã kết thúc rồi mới có tiền | Nhận kết quả thu và thông báo lặp | Ghi một khoản tiền thực tế, không phục hồi D1; theo dõi một nghĩa vụ hoàn theo mẫu |
| AC15 | Quyền được giải phóng sau giờ đóng | Ý định mới xin dùng | Từ chối tạo quyền mới vì thời gian, dù bộ đếm còn một |
| AC16 | D1 đã thu/giao đủ theo mục 8 | Chấp thuận trả một A | Quyền hoàn 270.000đ; một A và B còn giữ thực trả 630.000đ; lượt mã vẫn đã dùng |
| AC17 | RF1 chưa rõ rồi nhận thành công hai lần | Đối chiếu tiền và lượt | Chỉ một khoản hoàn 270.000đ; không tăng quyền hoàn, không cấp lại mã |
| AC18 | Kết quả xem trước cũ hoặc phản hồi đến muộn | Khách đổi phiên bản giỏ/ý định rồi nhận phản hồi cũ | Không áp thành công/giảm của bản cũ vào bản mới; không đổi lịch sử D1 |

### 10.1. Phân loại kết quả thử

- **Đạt:** Đầu vào đúng, đã tạo được khoảng tranh chấp và mọi kết quả/bất biến của ca đều có bằng chứng.
- **Không đạt:** Có đầu vào đúng nhưng một điều kiện bị vi phạm, ví dụ hai quyền giữ hoặc một khoản thu sai người.
- **Chưa kết luận:** Không chứng minh được tranh chấp, dữ liệu nguồn không đúng, hoặc kết quả tiền chưa rõ; nêu việc cần đối soát rồi chạy lại/hoàn tất bằng chứng.

Không ghi đạt AC01 chỉ vì không có đơn nào. Không ghi không đạt do K2 thắng thay K1 khi đề không quy định thứ tự ưu tiên khách. Không ghi đạt cả bộ nếu giới hạn đúng nhưng khách thua bị tự đặt không mã.

## Lỗi thường gặp và cách sửa

| Nhầm lẫn | Hậu quả | Cách sửa trong bộ nghiệm thu |
|---|---|---|
| Dùng một tài khoản cho cả ca tranh hai khách | Giới hạn khách có thể chặn thay giới hạn toàn mã | Tách K1/K2 cho ca mã, rồi có ca độc lập cùng khách nhiều phiên |
| Chỉ để tồn đủ một giỏ trong mọi ca | Không biết bộ đếm mã có bảo vệ đúng hay chỉ tình cờ thiếu hàng | Có C-MA hàng đủ cả hai, C-TON mã đủ hai và C-CAHAI |
| Xem hai lần bấm gần nhau là đã thử đồng thời | Có thể chỉ kiểm được tuần tự | Thu khoảng xử lý giao nhau tại bước tranh quyền |
| Cố định K1 phải thắng | Báo lỗi dù hệ thống chọn một kết quả hợp lệ khác | Chốt bất biến chủ sở hữu duy nhất; kiểm riêng nhánh đảo thứ tự |
| Hai người dùng chung I1 trong dữ liệu thử | Hệ thống có thể nối thành một ý định, không thật sự tranh mã | Dùng I1/I2 cho hai lần mua; giữ I1 riêng cho ca gửi lại |
| Chỉ xem giao diện, không đọc đơn/quyền/tiền | Bỏ sót đơn ẩn, giữ treo hoặc thu trùng | Nối bằng chứng bằng ý định, đơn, giữ mã, lượng hàng và tham chiếu tiền |
| Trừ lượt ở cả lúc giữ và lúc trả tiền | Lượt âm hoặc một lần mua tốn hai quyền | Kiểm riêng H sang U và bảo toàn C + H + U |
| Timeout là thất bại chắc chắn | Tạo đơn hoặc khoản tiền mới khi lần trước đã thành công | Tra cùng ý định/tham chiếu, ghi trạng thái chưa rõ đúng nghĩa |
| Thua mã thì tự đặt giá đầy đủ | Thu quá tổng khách đã xác nhận | Yêu cầu mới và xác nhận mới nếu khách chọn không mã |
| Hủy lặp hoặc hết hạn lặp đều cộng lại lượt | Một quyền ban đầu biến thành hai quyền | Kiểm sự kiện kết thúc cùng quyền và đối chiếu chủ sở hữu |
| Trả hàng là cấp lại nguyên mã và hoàn giá niêm yết | Vượt lượt, hoàn vượt thực trả hoặc sai quyền phần giữ | Tách chính sách khôi phục và công thức hoàn theo phân bổ lịch sử |
| Dùng số bộ đếm còn lại thay cho mọi điều kiện | Nhận quyền mới sau giờ đóng hoặc cho giỏ không đủ ngưỡng | Kiểm đồng thời thời gian, khách, tập hàng, tiền, tài nguyên và xác nhận |

## Bài thực hành

Mỗi bài có đầu vào riêng. Không cộng số tiền hoặc trạng thái của bài trước vào bài sau.

### Bài 1. Chứng minh tranh lượt thay vì tranh hàng

Mã `MOCTEST` còn một lượt, được giữ khi nhận đơn và dùng khi thu thành công. Hai khách P và Q chưa dùng mã, mỗi giỏ mua hai X giá 200.000đ/chiếc. Mã giảm 80.000đ cho tiền hàng từ 400.000đ, không có phí/thuế cộng riêng. Tồn X khả dụng đầu ca là sáu. Mỗi khách chỉ xác nhận mua nếu được mã, tổng 320.000đ. Hai ý định IP và IQ khác nhau và có khoảng xử lý giao nhau.

Trong lần chạy, IP được nhận thành OP, phản hồi bị mất; IQ bị từ chối vì lượt đang giữ. P gửi lại IP cùng nội dung rồi gửi IP với ba X. Chưa có thanh toán.

1. Nêu kỳ vọng cho bốn lần gửi và tổng số đơn được nhận.
2. Tính C/H/U, lượng X đang giữ, X còn khả dụng và tiền đã thu cuối ca.
3. Nêu ít nhất năm bằng chứng phải thu để kết luận đạt.
4. Đề xuất một ca đối chứng độc lập để chứng minh không giữ mã khi hàng không đủ.
5. Nếu Q được tạo đơn 400.000đ không mã nhưng không thu tiền, kết quả có đạt không? Giải thích.

<details>
<summary>Tự đối chiếu Bài 1</summary>

1. IP lần đầu tạo OP với hai X, một quyền giữ, tổng 320.000đ. IQ không được nhận phương án có mã. IP gửi lại cùng nội dung trả OP/trạng thái hiện tại, không tạo tác động mới. IP đổi thành ba X phải bị nhận diện xung đột, không tăng lượng của OP. Chỉ có một đơn được nhận theo hai ý định.
2. C = 0, H = 1, U = 0. X đang giữ hai, còn khả dụng bốn; đã thu 0đ. Không trừ bốn X do một lần gửi lại hoặc chuyển sang ba X vì nội dung sửa.
3. Cần bằng chứng đầu ca mã một lượt/tồn sáu; hai chủ thể và ý định khác nhau; nội dung/phiên bản và tổng xác nhận; khoảng xử lý giao nhau; OP và kết quả IQ; quyền giữ sở hữu IP/hạn giữ; lượng X; không có yêu cầu thu/thu thực tế. Năm nhóm đầu chỉ đủ nếu vẫn có đối soát quyền và tiền cho điều kiện đang kết luận.
4. Dựng ca mới mã còn hai lượt nhưng X chỉ có hai. Hai giỏ đều muốn hai X; một đơn giữ hai X và một lượt, ý định thua không sở hữu thêm lượt hoặc giữ treo. Không dùng ca đã có OP để gọi là dữ liệu mới.
5. Không đạt hợp đồng yêu cầu bắt buộc có mã. Chưa thu tiền không hợp thức hóa việc tự nhận một đơn với giá cao hơn xác nhận. Có thể chỉ tạo đề xuất xem giá đầy đủ, tách khỏi đơn đã nhận, rồi chờ Q xác nhận một ý định mới.

</details>

### Bài 2. Hết hạn trước giờ đóng và tiền của đơn cũ đến muộn

Dữ liệu độc lập: MOC100 còn một lượt, mỗi giỏ có hai A giá 300.000đ và một B giá 400.000đ, giảm 100.000đ; không có phí/thuế cộng riêng. Tồn hàng đủ cả hai. Chương trình tạo quyền mới tới trước 10:00. D1 của K1 được nhận lúc 09:40, giữ tới trước 09:50; chính sách lấy mốc ghi nhận kết quả tiền có thẩm quyền để phân xử hạn. Tại 09:50, D1 được xác nhận kết thúc do hết hạn, chưa có tiền được xác nhận trước đó. Lúc 09:50:01, K2 tạo ý định mới và được nhận D2 với quyền vừa giải phóng. Lúc 09:50:02, tiền 900.000đ của D1 mới được xác nhận tới, kết quả này gửi hai lần. D2 thanh toán thành công 900.000đ lúc 09:52. Khoản hoàn của D1 được xác nhận thành công sau đó; chưa có khoản hoàn nào khác.

1. Viết C/H/U sau nhận D1, sau hết hạn, sau nhận D2 và sau D2 thu thành công.
2. Tiền D1 đến muộn có làm D1 sống lại hoặc chiếm quyền của D2 không? Nêu kết quả cần thông báo cho K1.
3. Đối soát tổng thu, tổng hoàn và thu ròng cuối chuỗi; chỉ rõ chúng thuộc đơn nào.
4. Nêu kết quả nếu một sự kiện hết hạn D1 cũ lại đến sau khi D2 đã được nhận.
5. Dựng nhánh độc lập: D1 chỉ kết thúc lúc 10:01; bộ đếm trở về một. K2 có được tạo quyền mới không?

<details>
<summary>Tự đối chiếu Bài 2</summary>

1. Sau D1: C/H/U = 0/1/0. Sau hết hạn được xác nhận: 1/0/0. Sau nhận D2: 0/1/0. Sau D2 thu thành công: 0/0/1. Một quyền chuyển chủ qua sự kiện giải phóng hợp lệ, không có thời điểm hợp lệ nào cả D1 và D2 cùng sở hữu nó.
2. Không. D1 đã kết thúc và không được tiếp tục thực hiện bằng quyền cũ. Ghi một khoản thu 900.000đ đến muộn, theo dõi một nghĩa vụ hoàn tương ứng; không nói “đã hoàn” trước khi có xác nhận. Callback lặp không tạo thu hoặc hoàn lần hai. Sau hoàn thành công, thông báo đúng khoản hoàn và tham chiếu thực tế.
3. Tổng thu thực 1.800.000đ: 900.000đ của D1 và 900.000đ của D2. Tổng hoàn 900.000đ thuộc D1. Thu ròng 900.000đ thuộc nghĩa vụ của D2. Không bù tiền D1 thành tiền D2 vì khác người mua và giao dịch.
4. Sự kiện D1 đã xử lý không được giải phóng lượt D2 hoặc tăng C. Phải gắn việc kết thúc với đúng quyền/I1/đơn D1 và tính một lần.
5. Không được tạo quyền mới từ 10:01 theo cửa sổ đã chốt. C = 1 chỉ nói còn một lượt chưa dùng, không nói chương trình còn mở. Nhánh này độc lập, không cộng tiền của chuỗi D2 ở trên.

</details>

### Bài 3. Một đồng phần dư và ba lần trả hàng

Dữ liệu độc lập: một đơn O3 đã được nhận đúng quyền, thu và giao đủ hai A giá 300.000đ/chiếc cùng một B giá 400.000đ. Mã giảm **100.001đ** trên hai dòng A/B; không có phí, thuế cộng riêng hoặc nguồn tiền khác. Chính sách phân bổ: chia theo tỷ trọng tiền hàng, lấy phần nguyên trước, đồng dư cho phần có phần lẻ lớn hơn; khi chia dòng A xuống hai chiếc, tổng tiền thực trả phải bảo toàn, khóa lượng A-1 nhận phần thực trả cao hơn khi cần chia một đồng. Sau mua giữ ưu đãi của phần còn giữ; không khôi phục lượt mã. Chưa có khoản hoàn trước đó.

Khách được chấp thuận trả A-2 trước. RF-A2 đang chưa rõ kết quả thì khách gửi lại cùng yêu cầu; sau đó RF-A2 thành công và thông báo thành công lặp. Tiếp đến khách được chấp thuận trả A-1, rồi trả B ở hai yêu cầu độc lập tiếp nối.

1. Tính phần giảm và thực trả của dòng A, dòng B và tổng O3.
2. Chia thực trả của dòng A xuống A-1/A-2 theo chính sách.
3. Nêu quyền hoàn A-2, xử lý gửi lại lúc chưa rõ và lũy kế hoàn sau callback thành công lặp.
4. Tính khoản hoàn tiếp theo cho A-1 và B; đối soát hoàn hết với tiền thu ban đầu.
5. Lượt mã và điều kiện ngưỡng có được tính lại sau mỗi lần trả không?

<details>
<summary>Tự đối chiếu Bài 3</summary>

1. Tỷ trọng A/B là 60%/40%. Phần chia chưa chốt là 60.000,6đ và 40.000,4đ. Lấy phần nguyên được 100.000đ, còn một đồng cho A. Giảm A 60.001đ, B 40.000đ; thực trả A 539.999đ, B 360.000đ; tổng O3 là 899.999đ.
2. A-1 thực trả 270.000đ, A-2 thực trả 269.999đ. Tổng hai phần khớp 539.999đ. Không làm tròn mỗi chiếc thành 270.000đ rồi tạo thêm một đồng quyền hoàn.
3. A-2 có quyền hoàn 269.999đ. Gửi lại cùng yêu cầu đang chưa rõ phải nối nghĩa vụ và tham chiếu RF-A2, không tạo khoản hoàn khác. Khi thành công được gửi hai lần, lũy kế hoàn vẫn 269.999đ, phần thực trả còn giữ 630.000đ.
4. Hoàn tiếp A-1 là 270.000đ, lũy kế A = 539.999đ; B còn 360.000đ. Hoàn B 360.000đ làm tổng hoàn 899.999đ, bằng đúng tổng thu. Mỗi yêu cầu tiếp nối gắn với lượng chưa hoàn và không sử dụng lại phần quyền tiền đang chờ xử lý.
5. Không theo chính sách mẫu. Lượt đã dùng giữ nguyên; tiền hoàn bám phân bổ lịch sử và lượng được chấp thuận trả. Giỏ còn giữ xuống ngưỡng không tự tạo quyền thu hồi ưu đãi. Nếu cửa hàng có chính sách khôi phục lượt khác thì phải đặc tả riêng, không suy từ phép chia tiền của bài này.

</details>

### Bài 4. Thiết kế hồ sơ tổng hợp khi quyền đổi chủ và tiền cũ đến muộn

Dữ liệu độc lập: mã CHOT60 còn một lượt, giảm 60.000đ cho tiền hàng từ 600.000đ; mỗi giỏ gồm 2 X giá 180.000đ/chiếc và 1 Y giá 240.000đ. Không có phí, thuế cộng riêng hoặc ưu đãi khác. Tồn khả dụng đầu ca X/Y = 2/2. Mỗi khách N và M chưa dùng mã, dùng ý định IN/IM riêng, chỉ xác nhận mua có mã với tổng 540.000đ. Chương trình nhận quyền mới tới trước 14:20, giữ năm phút khi nhận đơn và dùng lượt khi thu thành công được ghi nhận trong hạn. Hủy trước thu được chấp nhận sẽ trả quyền một lần; sau thu không khôi phục lượt. Phân bổ giảm theo tỷ trọng tiền hàng; trả một phần bảo lưu ưu đãi phần giữ. Hàng trả chưa qua kiểm tra không được tăng tồn bán được.

Hai ý định vào cùng khoảng tranh chấp. IN được nhận thành ON lúc 14:05, giữ tới trước 14:10; IM bị từ chối, không tạo đơn giá đầy đủ. Lúc 14:06, hủy ON được chấp nhận trước khi có thu thành công được ghi nhận; sự kiện hủy lặp một lần. M xác nhận lại bằng **ý định mới IM2**, được nhận thành OM lúc 14:06:10 và thu thành công 540.000đ lúc 14:07. Lúc 14:08 mới ghi nhận một khoản thu 540.000đ của ON; khoản này được hoàn đủ và xác nhận thành công sau đó. Sự kiện hết hạn cũ của ON đến lúc 14:10. OM giao đủ; sau đó M được chấp thuận trả một X. Khoản hoàn của OM đang xử lý thì yêu cầu được gửi lại; cuối cùng hoàn thành công và thông báo lặp. X trả về vẫn chờ kiểm tra chất lượng. Không có giao dịch hay khách khác.

1. Lập bảng kỳ vọng C/H/U và lượng khả dụng X/Y sau nhận ON, sau hủy ON, sau nhận OM và sau OM thu thành công. Chỉ rõ tác động của sự kiện hủy lặp và hết hạn cũ.
2. Viết bốn tiêu chí Cho–Khi–Thì kiểm tranh cả lượt lẫn tồn, IM2, tiền ON đến muộn và gửi lại khoản hoàn OM; mỗi tiêu chí phải có số lượng hoặc số tiền quan sát được.
3. Tính phân bổ giảm từng dòng OM, thực trả một X và khoản hoàn phần trả; đối soát tổng thu, tổng hoàn thành công và thu ròng của toàn chuỗi.
4. Xác định lượt mã và tồn bán được cuối chuỗi; có được lấy tiền ON để thanh toán OM hay cộng ngay X trả vào tồn khả dụng không?
5. Nêu ít nhất sáu nhóm bằng chứng và một điều kiện khiến ca phải ghi chưa kết luận thay vì đạt.

<details>
<summary>Tự đối chiếu Bài 4</summary>

1. Sau nhận ON: C/H/U = 0/1/0, X/Y khả dụng = 0/1. Sau hủy ON: 1/0/0, X/Y = 2/2. Hủy lặp giữ nguyên các số này. Sau nhận OM: 0/1/0, X/Y = 0/1; sau OM thu: 0/0/1, khả dụng vẫn 0/1 vì giữ chuyển thành phân bổ. Sự kiện hết hạn ON đã kết thúc không được giải phóng quyền OM hoặc tăng tồn; phải nối đúng chủ sở hữu của quyền cũ.
2. Có thể viết: (a) Cho hai giỏ đủ tiền/ngưỡng nhưng chỉ đủ một bộ hàng và một lượt, khi IN/IM tranh chấp, thì đúng một ON giữ 2 X/1 Y và một lượt, IM không có đơn/giữ/thu. (b) Cho ON đã hủy và chương trình còn mở, khi M xác nhận IM2 lúc 14:06:10, thì một OM mới tổng 540.000đ được nhận; gửi lại IM cũ không được biến thành OM. (c) Cho ON đã kết thúc, khi ghi nhận thu muộn 540.000đ, thì không phục hồi ON hoặc lấy lượt OM; ghi một nghĩa vụ hoàn 540.000đ. (d) Cho hoàn một X của OM đang xử lý, khi gửi lại rồi nhận thành công lặp, thì chỉ một khoản hoàn 162.000đ và U vẫn 1.
3. Tiền hàng X/Y = 360.000đ/240.000đ, tỷ trọng 60%/40%; giảm X/Y = 36.000đ/24.000đ, thực trả dòng X/Y = 324.000đ/216.000đ. Mỗi X thực trả 162.000đ, nên hoàn một X 162.000đ. Tổng thu 1.080.000đ gồm ON 540.000đ và OM 540.000đ; hoàn thành công 702.000đ gồm ON 540.000đ và OM 162.000đ. Thu ròng 378.000đ bằng một X 162.000đ + một Y 216.000đ khách M còn giữ. Không ghi khoản hoàn đang xử lý là hoàn thành công trước sự kiện xác nhận.
4. C/H/U cuối = 0/0/1, lượt đã dùng bởi OM; X/Y khả dụng = 0/1 khi không có thay đổi khác. Giao đủ chuyển hàng đã phân bổ thành thực xuất, không làm khả dụng giảm thêm. X trả chờ kiểm tra chưa bán được; hoàn tiền không tự chứng minh đủ điều kiện nhập lại tồn khả dụng. Tiền ON phải nối giao dịch N, không dùng để tất toán đơn của M.
5. Cần phiếu dữ liệu/chính sách; hai giỏ, chủ thể và ý định; bằng chứng khoảng tranh chấp; chuỗi nhận/hủy/hết hạn và quyền sở hữu; giữ/phân bổ/xuất/tình trạng hàng trả; phân bổ giảm từng dòng; tham chiếu thu/hoàn và kết quả gửi lại. Nếu chưa xác minh khoản hoàn OM thành công, có thể kết luận từng điều kiện đã đủ bằng chứng nhưng chưa đánh dấu đạt toàn chuỗi đối soát cuối.

</details>

## Câu hỏi tự kiểm tra

1. Hai giỏ cùng hiển thị giảm giá có chứng minh cả hai đã giữ được lượt không? Điểm phân biệt là gì?
2. Vì sao bảo vệ yêu cầu gửi lại cùng một ý định chưa đủ để bảo vệ lượt cuối giữa hai người mua?
3. Khi C = 1 nhưng chương trình đã đóng, có mâu thuẫn với việc từ chối cấp quyền mới không?
4. Tại sao thứ tự khách nhận phản hồi không thể thay thứ tự quyết định có thẩm quyền? Nêu bằng chứng cần thêm.
5. Khoản hoàn đang chưa rõ khác khoản hoàn thành công ở đâu khi xét quyền hoàn còn lại?
6. Bộ đếm cuối có đúng một lượt đã dùng và chỉ một đơn trả tiền, nhưng người thua bị tạo đơn giá đầy đủ chưa thu. Ca có đạt không? Vì sao?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Không. Xem trước chỉ xác định lợi ích dự kiến cho giỏ hiện hành; quyền giữ phát sinh ở điểm chấp nhận theo hợp đồng, phải có chủ sở hữu và hạn giữ gắn với ý định/đơn.
2. Gửi lại nối các lần truyền của **cùng** một lần mua, còn hai người có hai ý định độc lập. Cả hai có thể tự chống lặp tốt nhưng vẫn cùng chiếm lượt cuối nếu không kiểm giới hạn dùng chung ở điểm cam kết.
3. Không mâu thuẫn. C chỉ là lượng chưa dùng/giữ theo bộ đếm; thời gian, khách, hàng và các điều kiện cấp mới vẫn phải đồng thời thỏa. Quyền cũ được giữ trước giờ đóng có thể theo hạn riêng đã chốt.
4. Đường truyền và hiển thị có thể làm phản hồi đảo thứ tự, nên người thấy thành công trước không nhất thiết được phân xử trước. Cần lịch sử quyết định/quyền có thẩm quyền, mã ý định và bằng chứng khoảng xử lý giao nhau.
5. Chưa rõ nghĩa là chưa thể khẳng định tiền đã hoàn, nhưng nghĩa vụ đang xử lý vẫn phải được bảo vệ khỏi yêu cầu khác dùng trùng phần tiền đó. Tra cùng tham chiếu trước khi xử lý tiếp; chỉ cập nhật lũy kế hoàn thành công khi có kết quả xác nhận.
6. Không đạt theo hợp đồng chỉ mua có mã. Tính đúng bộ đếm không bù được việc nhận một tổng khách chưa xác nhận; cần tách đề xuất không mã khỏi đơn được nhận và lấy xác nhận mới nếu khách chọn mua.

</details>

## Checklist nghiệm thu

- [ ] Chốt được mã, phạm vi giới hạn, đơn vị đếm, điểm giữ/dùng, hạn giữ và chính sách hủy/trả của đúng phiên bản thử.
- [ ] Xác minh số còn lại từ nguồn có thẩm quyền; thời gian, ngân sách và hạn khách không vô tình chặn thay giới hạn đang thử.
- [ ] C-MA có hàng đủ hai giỏ; C-TON và C-CAHAI được dựng riêng với số lượt/tồn đúng đầu vào.
- [ ] Hai phiên có chủ thể và ý định độc lập; có bằng chứng khoảng xử lý giao nhau ở điểm tranh quyền.
- [ ] Ca cơ sở có đúng một đơn được nhận với tổng đã xác nhận, một chủ sở hữu lượt và đủ lượng từng biến thể.
- [ ] Ý định thua không có đơn giá đầy đủ, khoản thu hoặc giữ mã/hàng ngoài kết quả xử lý đã chốt.
- [ ] Gửi lại cùng nội dung trả cùng giao dịch; đổi nội dung phát hiện xung đột, không tăng đơn, lượng, lượt hoặc hạn giữ.
- [ ] Đối soát C/H/U và lượng giữ/phân bổ/thực xuất; không giảm khả dụng thêm khi chỉ chuyển giai đoạn.
- [ ] Hủy/hết hạn lặp giải phóng đúng một lần; kiểm trước, đúng và sau hạn bằng mốc có thẩm quyền, không lấy giờ máy khách.
- [ ] Tiền đến sau kết thúc được nối đúng đơn để đối soát/hoàn; không phục hồi quyền cũ hoặc chiếm quyền người mới.
- [ ] Hoàn một phần bám phân bổ lịch sử, xử lý phần dư đúng chính sách; khoản đang xử lý và thông báo lặp không nhân quyền hoàn hay lượt mã.
- [ ] Mỗi kết luận có liên kết bằng chứng đơn/quyền/lượng/tiền; thiếu bằng chứng hoặc tiền chưa rõ được ghi chưa kết luận kèm việc phải hoàn tất.

## Kết luận và gói bằng chứng bàn giao

Một lượt cuối chỉ được chứng minh an toàn khi nối được **hai ý định độc lập, một quyết định sở hữu, đủ lượng hàng, đúng tổng xác nhận và một lịch sử tiền không lặp**. Chặn nút, trả thông báo đẹp hoặc chỉ đối chiếu tổng lượt cuối đều chưa đủ.

Gói nghiệm thu nên gồm hợp đồng MOC100 đã chốt; dữ liệu C-MA/C-TON/C-CAHAI; bằng chứng khoảng tranh chấp; bảng kết quả từng yêu cầu; liên kết đơn, quyền, lượng và tiền; các ca biên hết hạn/hủy; cùng đối soát phân bổ và hoàn từng phần. Mỗi lỗi ghi rõ kỳ vọng, thực tế, phạm vi bị ảnh hưởng và bằng chứng để đội triển khai tự tái hiện.

Điểm cần giữ xuyên suốt là ranh giới giữa xem trước, cam kết và kết quả tiền. Khách có thể cùng thấy một mã hợp lệ, nhưng cửa hàng chỉ được hứa một lần cho lượt còn lại; khi giao dịch đã nhận, gửi lại hoặc trả một phần phải bảo vệ lịch sử đó thay vì tạo thêm quyền mới.

## Tài liệu tham khảo

Các nguồn sau dùng để đối chiếu khái niệm và hành vi của nền tảng cụ thể, không biến hợp đồng giả định của Mộc thành mặc định chung. Hạn giữ mười phút, điểm dùng lượt, không khôi phục sau thu và cách phân xử tiền đến muộn trong bài đều phải được cửa hàng phê duyệt riêng khi áp dụng thực tế.

1. [Shopify Help Center — Discount codes FAQ](https://help.shopify.com/en/manual/discounts/discounts-faq): Tra sự khác nhau giữa giới hạn tổng và giới hạn mỗi khách, việc checkout chưa hoàn tất giữ lượt, cùng mốc hết hạn theo múi giờ quản trị.
2. [Shopify Help Center — Amount off discounts](https://help.shopify.com/en/manual/discounts/discount-types/percentage-fixed-amount): Tra điều kiện tiền hàng tối thiểu, phạm vi sản phẩm và tùy chọn giới hạn sử dụng; dùng để kiểm hồ sơ điều kiện trước khi dựng ca tranh lượt.
3. [Stripe API Reference — Idempotent requests](https://docs.stripe.com/api/idempotent_requests): Tra xử lý gửi lại và kiểm nội dung với khóa yêu cầu; lưu ý khác biệt phiên bản API và phạm vi bảo vệ, không suy ra khóa tiền tự bảo vệ tồn hoặc lượt mã toàn cửa hàng.
4. [Stripe Documentation — Refund and cancel payments](https://docs.stripe.com/refunds): Tra hủy so với hoàn tiền, hoàn một phần, trạng thái đang xử lý và giới hạn tổng hoàn theo khoản thu; dùng để tách yêu cầu hoàn khỏi kết quả tiền thực tế.
