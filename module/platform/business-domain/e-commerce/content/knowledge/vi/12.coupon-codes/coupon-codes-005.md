# Xử lý cùng một mã được dùng đồng thời trên nhiều phiên mua

> **Trọng tâm bài học:** Phân tích quyền dùng mã khi nhiều phiên cùng tranh lượt, ngân sách hoặc tồn kho, đồng thời phân biệt một lần mua gửi lại với hai lần mua độc lập. **Nguyên tắc cốt lõi:** Chỉ cam kết ưu đãi khi bảo vệ đủ các quyền bắt buộc cho đúng chủ thể và ý định mua; mọi lần gửi lại, hết hạn hoặc hoàn tiền phải nối về đúng giao dịch, không tạo tác động lần hai.

## Mục tiêu học tập

- Phân biệt chuỗi mã, chủ thể hưởng quyền, phiên mua, phiên bản giỏ và ý định đặt hàng bằng các kết quả chấp nhận hoặc từ chối khác nhau.
- Xác định khả năng cấp mới từ phần đã dùng và đang giữ của lượt, quỹ và tồn kho tại điểm cam kết.
- Thiết kế vòng đời giữ, tiêu dùng, hết hạn và đối soát quyền mà không cấp vượt giới hạn khi hai phiên hoạt động đồng thời.
- Tính tiền phải trả và hoàn từng phần theo phân bổ giảm giá lịch sử, tách nghĩa vụ tiền khỏi việc khôi phục lượt mã.
- Viết bảng quyết định và tiêu chí nghiệm thu cho gửi lại, đổi nội dung, tranh lượt cuối và tiền đến sau hết hạn.

## 1. Bài toán nằm ở quyền dùng mã, không nằm ở số ô nhập mã

Khách mở cửa hàng trên điện thoại, giữ một giỏ trên máy tính rồi bấm đặt hàng ở cả hai nơi. Cả hai giỏ đều đủ ngưỡng và cùng hiện giảm 100.000đ. Nếu chương trình giới hạn một lần cho mỗi khách, cửa hàng không thể thực hiện cả hai lời hứa chỉ vì mỗi phiên đã kiểm tra hợp lệ trước đó. Ngược lại, nếu một yêu cầu đặt hàng đã thành công nhưng phản hồi bị mất, lần bấm lại không nên bị coi là khách dùng mã lần thứ hai.

Hai hiện tượng có hình thức gần giống nhau nhưng cần kết quả khác nhau:

- **Hai ý định mua độc lập:** hai lần tạo đơn thật sự cùng tranh một quyền dùng mã. Chỉ số giao dịch nằm trong giới hạn được nhận ưu đãi; giao dịch còn lại phải có kết quả rõ ràng, không âm thầm bị thu nhiều hơn.
- **Một ý định được gửi lại:** cùng yêu cầu mua đã được nhận nhưng người dùng hoặc kết nối gửi lại. Hệ thống trả về đúng giao dịch đã có, không tạo thêm đơn, không giữ thêm hàng và không trừ thêm lượt mã.

Bài học tập trung vào việc đặc tả quyền dùng mã từ xem giỏ đến giữ quyền, trả tiền, hết hạn và hoàn từng phần. Không coi đây là bài toán chống gian lận nói chung, cũng không dùng việc chặn mở nhiều cửa sổ làm giải pháp nghiệp vụ. Khách có lý do hợp lệ để đổi thiết bị, quay lại giỏ hoặc kiểm tra một giao dịch chưa rõ kết quả.

Một quy tắc đủ để bàn giao phải trả lời được: **quyền thuộc về ai, được giữ cho ý định mua nào, tiêu dùng ở sự kiện nào, hết hạn lúc nào và sự kiện nào được khôi phục phần quyền nào**. Thông báo trên giao diện chỉ thể hiện kết quả đó; nó không tự tạo hoặc thu hồi quyền.

## 2. Xác định đúng những thứ có thể “cùng một”

### 2.1. Chuỗi mã không đồng nghĩa với một quyền duy nhất

Mã công khai `CHAO100` có thể được nhiều người nhập. Giới hạn của nó có thể là 1.000 đơn toàn chương trình và một đơn cho mỗi khách. Mã cá nhân `LAN-7K9` lại có thể gắn với một người nhận hoặc một phiếu phát hành cụ thể. Hai mã khác chuỗi cũng có thể cùng tiêu dùng quyền “khách mới một lần” của một chiến dịch. Vì vậy, chỉ so chuỗi được nhập sẽ không đủ để bảo vệ giới hạn.

| Đối tượng | Câu hỏi cần trả lời | Không được đồng nhất với |
|---|---|---|
| Chuỗi mã đã chuẩn hóa | Khách đang yêu cầu mã nào? | Quyền lợi đã chắc chắn được cấp |
| Phiếu phát hành mã | Đây là mã công khai hay một phiếu riêng? | Phiên trình duyệt nhận liên kết |
| Chương trình/quỹ | Những mã nào dùng chung giới hạn và tiền tài trợ? | Một banner hoặc một ô nhập |
| Chủ thể hưởng quyền | Một lần cho mỗi tài khoản, người mua hay đối tượng đã xác thực nào? | Cookie, cửa sổ hoặc địa chỉ IP |
| Phiên mua | Khách đang thao tác trong ngữ cảnh nào? | Một người mua độc lập |
| Giỏ và phiên bản giỏ | Những dòng, lượng, địa chỉ, nguồn trả tiền nào đang được xét? | Giao dịch đã được chấp nhận |
| Ý định/yêu cầu đặt hàng | Đây là lần mua mới hay gửi lại lần trước? | Mỗi lần gọi hoặc mỗi lần bấm |
| Đơn và quyền giữ | Quyền đã gắn vào giao dịch nào, còn hiệu lực không? | Một nhãn “đã áp mã” |
| Nghĩa vụ thu/hoàn | Khoản tiền nào thực sự phải được xử lý? | Số lượt mã hoặc số phiên đang mở |

Với mã không phân biệt hoa thường và cho phép bỏ khoảng trắng ở hai đầu, ` chao100 ` và `CHAO100` có cùng định danh mã. Điều đó không cho phép tự sửa ký tự bên trong, đổi một mã không tồn tại sang mã gần giống hoặc hợp nhất các phiếu cá nhân khác nhau. Quy tắc chuẩn hóa phải được xác định trước khi đếm lượt và trước khi ghi nhận yêu cầu.

### 2.2. Giới hạn theo khách phải có chủ thể có thẩm quyền

Nếu điều kiện là một lần cho mỗi tài khoản thành viên, mọi phiên đã xác thực của cùng tài khoản dùng chung một hạn mức. Đổi trình duyệt không tạo thêm quyền. Ngược lại, không nên từ chối hai người mua hợp lệ chỉ vì họ dùng chung mạng công ty.

Nếu chương trình yêu cầu xác thực người hưởng mà khách chưa đăng nhập, kết quả là **chưa đủ dữ kiện để xác nhận quyền**, không phải “khách chưa dùng nên được giảm”. Giao diện có thể giới thiệu lợi ích dự kiến kèm điều kiện đăng nhập; không được biến dự kiến đó thành tổng chắc chắn sẽ thu.

Chuyển từ mua vãng lai sang tài khoản, đổi tài khoản hoặc hợp nhất giỏ đều làm thay đổi chủ thể/ngữ cảnh xét quyền. Cần đánh giá lại trước cam kết và giữ đúng liên kết của giao dịch đã có. Không nhập hai giỏ rồi cộng cả hai phần giảm chỉ vì mỗi giỏ từng được xem trước riêng lẻ.

## 3. Viết hợp đồng giới hạn trước khi xử lý đồng thời

### 3.1. “Một lượt” phải gắn với một đơn vị đếm

Các giới hạn sau có thể cùng tồn tại và không thay thế nhau:

1. Tổng số đơn được hưởng của mã hoặc chiến dịch.
2. Số lần cho mỗi chủ thể hưởng quyền.
3. Số lượng hàng hoặc số bộ được hưởng trong một lần mua.
4. Số tiền tài trợ từ từng quỹ hoặc nhà bán.
5. Giới hạn theo ngày, kênh, vùng hoặc nhóm khách.
6. Số mã được kết hợp trong một kế hoạch ưu đãi.

Một đơn có hai áo không tự tiêu dùng hai lượt nếu hợp đồng đếm một lượt theo đơn. Nhưng nếu chương trình chỉ giảm cho một chiếc, hai áo không được cùng nhận giảm chỉ vì còn một lượt đơn. Quyền dùng mã và phạm vi tiền hàng hưởng mã phải được kiểm tra ở các cấp khác nhau.

Đặc tả phải xác định cả **sự kiện tiêu dùng**. Có cửa hàng tính lượt ngay khi nhận đơn; có cửa hàng giữ tạm khi nhận đơn chờ tiền và chuyển sang đã dùng khi xác nhận thanh toán hợp lệ. Hai chính sách đều cần được trình bày rõ; không lấy mặc định của giao diện hoặc phương thức thanh toán làm quy tắc ngầm.

### 3.2. Lượng đang giữ cũng chiếm khả năng cấp quyền

Với mỗi giới hạn bắt buộc, dùng một hệ đơn vị nhất quán:

```text
Khả năng cấp mới = Giới hạn được cấp - Đã tiêu dùng theo chính sách - Đang giữ còn hiệu lực
```

Công thức chỉ dùng được khi ba số nói về cùng chương trình, chủ thể, kỳ hạn và đơn vị. Nếu số “đã dùng” đã bao gồm phần đang giữ thì phải đổi định nghĩa, không trừ giữ lần hai. Khi một quyền chuyển từ đang giữ sang đã dùng, tổng phần chiếm dụng không tăng chỉ vì đổi trạng thái.

Ví dụ một chiến dịch có giới hạn 100 lượt, đã dùng 99, còn một lượt đang giữ cho đơn O1. Khả năng cấp mới bằng không. Một phản hồi thống kê chậm còn hiện “còn 1 lượt” không được phép cấp quyền thứ hai. Nếu hai phiên cùng yêu cầu phần cuối, phải có một thứ tự quyết định có thẩm quyền, với kết quả quan sát được là không vượt giới hạn.

Các bất biến cần chứng minh bao gồm:

- Tổng quyền đang giữ còn hiệu lực và quyền đã dùng không vượt giới hạn của phạm vi tương ứng.
- Một ý định mua không sở hữu hai quyền giữ cho cùng lợi ích chỉ vì được gửi lại.
- Một khách không vượt hạn mức dùng chung bằng cách đổi phiên hoặc đổi sang mã khác của cùng phạm vi hạn chế.
- Tiền tài trợ đang giữ và đã tiêu dùng không vượt từng quỹ bắt buộc; không chỉ kiểm tổng gộp.
- Một yêu cầu bị từ chối không để lại hàng, lượt hoặc ngân sách treo ngoài trạng thái xử lý được quản lý.

### 3.3. Đủ điều kiện chưa phải đã giữ được quyền

Giỏ hợp lệ về hàng, người mua, thời gian và ngưỡng chỉ là **ứng viên đủ điều kiện**. Tại điểm chấp nhận, vẫn phải giữ được mã, hạn mức cá nhân, ngân sách và tồn cần thiết. Kiểm tra xong từng phần rồi hứa toàn đơn mà không bảo vệ sự thay đổi giữa các kiểm tra có thể tạo ra hai người cùng được nhận phần cuối.

Không cần đặc tả một loại khóa cơ sở dữ liệu để diễn đạt yêu cầu này. Đầu ra nghiệp vụ là: quyết định thành công chỉ được công bố khi toàn bộ quyền bắt buộc đã được bảo vệ; nếu một phần thất bại thì không có đơn thành công giả, không có khoản thu theo ưu đãi không còn quyền và các phần giữ tạm được kết thúc có kiểm soát. Nếu đang hoàn tác hoặc chưa rõ kết quả, phản hồi phải nói đang xử lý và có tham chiếu để tra cứu, không nói chắc đã thất bại rồi cho tạo tác động mới.

## 4. Thiết kế vòng đời quyền dùng mã

### 4.1. Các trạng thái cần phân biệt

| Trạng thái nghiệp vụ | Ý nghĩa | Tác động cần kiểm soát |
|---|---|---|
| Xem trước | Bản tính cho một phiên bản giỏ; chưa cấp quyền | Không tiêu dùng lượt, không giữ tồn chỉ vì xem |
| Đang xác định kết quả | Yêu cầu đã gửi nhưng chưa biết quyết định cuối | Tra cùng tham chiếu; không tạo lại giao dịch |
| Đang giữ | Một quyền còn hiệu lực đã gắn với ý định/đơn | Chiếm phần hạn mức/quỹ theo hợp đồng |
| Đã dùng | Sự kiện tiêu dùng được chấp nhận đã xảy ra | Chuyển từ giữ sang dùng đúng một lần |
| Đã giải phóng | Giữ chấm dứt theo một lý do hợp lệ | Trả đúng phần tài nguyên, không cấp thêm vô căn cứ |
| Hết hạn | Quyền giữ không còn được sử dụng tiếp | Không tự sống lại khi thông báo cũ đến muộn |
| Đang đối soát | Tiền hoặc quyết định chưa có bằng chứng kết luận | Giữ dấu vết và nghĩa vụ liên quan tới khi rõ kết quả |

Trạng thái quyền mã không thay thế trạng thái đơn, giữ tồn hoặc tiền. Một đơn đang chờ thanh toán có thể giữ mã; một đơn đã hủy có thể còn nghĩa vụ hoàn; một khoản hoàn thành công không tự biến lượt đã dùng thành chưa dùng.

### 4.2. Hạn giữ không tự gia hạn theo thao tác đọc

Quyền giữ cần có thời điểm bắt đầu, thời điểm kết thúc, múi giờ/chuẩn thời gian và ý nghĩa dấu bằng. Nếu hợp đồng dùng khoảng nửa mở `[bắt đầu, kết thúc)`, tại đúng thời điểm kết thúc quyền đã hết hạn. Làm mới trang, xem lại đơn hoặc gửi lại cùng yêu cầu không gia hạn mốc kết thúc.

Phải tách cửa sổ **tạo quyền mới** của chiến dịch khỏi hạn **sử dụng quyền đã được giữ**. Một quyền nhận trước giờ đóng có thể được tiếp tục đến hạn riêng nếu chính sách cho phép. Không phải mọi quyền đều mất ngay lúc banner kết thúc, và không phải việc có quyền cũ cho phép tạo đơn mới sau giờ đóng.

Quyết định gia hạn, nếu có, là một nghiệp vụ có điều kiện và dấu vết riêng. Nó không nên xuất hiện như tác dụng phụ của lần thử trả tiền thứ hai. Cần kiểm tra lại những tài nguyên bắt buộc và nêu rõ quyền nào được kéo dài; giữ giá, giữ mã và giữ tồn không mặc nhiên có cùng hạn.

### 4.3. Giải phóng phải nối với đúng quyền giữ

Tác vụ hết hạn và kết quả thanh toán có thể đến gần nhau. Một thông báo hết hạn cũ không được giải phóng quyền đã chuyển hợp lệ sang đã dùng. Một thông báo thành công muộn không được phục hồi quyền đã kết thúc và đã cấp cho giao dịch khác.

Yêu cầu cần nêu kết quả cho cả hai thứ tự quyết định. Nguồn thời gian để phân xử phải có thẩm quyền; không lấy giờ trên máy khách hoặc thứ tự màn hình hiển thị làm chuẩn. Nếu bên thanh toán cho biết đã thu nhưng quyền cũ không còn đủ điều kiện thực hiện, cửa hàng vẫn ghi nhận tiền thật và xử lý nghĩa vụ đối soát/hoàn. Không được xóa tiền chỉ vì mã hết hạn.

## 5. Phân biệt gửi lại với hai lần mua thật sự

### 5.1. Cùng ý định, cùng nội dung

Một yêu cầu có định danh ổn định được gắn với người mua và nội dung đã xác nhận: phiên bản giỏ, dòng/biến thể/chào bán, lượng, mã, địa chỉ, kế hoạch tiền và các thông tin ảnh hưởng quyền. Khi gửi lại cùng ý định và cùng nội dung, kết quả phải liên kết tới đúng giao dịch đã có.

Nếu giao dịch đang chờ tiền, trả đúng đơn và hạn đang còn, không giữ thêm một lượt. Nếu đã trả tiền, trả trạng thái hiện tại, không thu lần nữa. Nếu đã hết hạn hoặc hủy, trả kết quả hiện tại của giao dịch cũ, không tự tạo đơn thay thế theo giá hoặc quyền hôm nay.

Như vậy, “trả lại kết quả cũ” không có nghĩa mãi hiển thị trạng thái thành công ban đầu. Nó có nghĩa không sinh một giao dịch mới cho cùng ý định; trạng thái trả về phải phản ánh vòng đời hiện tại của giao dịch đó.

### 5.2. Cùng mã yêu cầu nhưng nội dung đã đổi

Nếu khách dùng cùng định danh yêu cầu nhưng tăng lượng, đổi nhà bán, đổi tài khoản hoặc thay mã, đây là xung đột nội dung. Không được dùng kết quả cũ để hợp thức hóa phần thay đổi. Cũng không âm thầm tạo giao dịch mới dưới cùng định danh.

Phản hồi cần nêu rằng nội dung yêu cầu không khớp lần đã nhận, cho phép khách mở giao dịch hiện có hoặc bắt đầu lần mua mới có xác nhận phù hợp. Việc bắt đầu mới không bảo đảm còn lượt mã; phải xét quyền hiện hành và các giữ còn hiệu lực.

### 5.3. Hai ý định độc lập cùng một khách

Hai phiên có hai giỏ và hai yêu cầu mới khác nhau không phải gửi lại chỉ vì dùng cùng mã. Với giới hạn một lần, chúng cạnh tranh cùng một quyền khách hàng. Cửa hàng có thể ưu tiên quyết định được chấp nhận trước; không suy người thắng từ thứ tự bấm trên hai thiết bị.

Đơn thua không được tự nhận mức tổng không giảm rồi thu tiền. Có thể giữ giỏ để khách chọn tiếp tục không mã, dùng chương trình khác hoặc quay lại đơn đã giữ mã. Mỗi lựa chọn làm thay đổi tổng hoặc quyền lợi phải được trình bày rõ và xác nhận lại trước giao dịch tương ứng.

## 6. Điều phối phiên mua, đổi giỏ và hợp nhất giỏ

### 6.1. Không cần cấm mở nhiều phiên

Hai phiên có thể cùng được xem giá dự kiến. Việc một phiên nhận quyền không nhất thiết làm phiên kia mất toàn bộ giỏ. Phiên còn lại cần được cập nhật hoặc kiểm lại ở lần hành động kế tiếp: mã đang được giữ cho một giao dịch khác, đã được dùng, không còn suất hoặc chưa xác định kết quả.

Nếu cho mở đơn đang giữ, chỉ cung cấp liên kết và thông tin cho đúng người có quyền xem. Không tiết lộ tên, số tiền hoặc mã đơn của khách khác khi mã công khai hết suất. Cùng một lý do nội bộ có thể cần hai mức diễn đạt: người sở hữu biết “mã đang gắn với đơn của bạn”; người khác chỉ biết “ưu đãi hiện không còn lượt để nhận mới”.

### 6.2. Thay giỏ trước nhận đơn

Thay lượng, bỏ dòng đủ điều kiện, thêm dòng thuộc nhà bán khác hoặc đổi vùng giao có thể đổi tiền giảm. Phải tính lại theo phiên bản mới và xác nhận lại khi cần. Một quyền đang giữ chỉ được chuyển hoặc điều chỉnh sang giỏ mới nếu hợp đồng cho phép và toàn bộ giới hạn liên quan vẫn được bảo vệ.

Đặc biệt, nếu số tiền giảm tăng từ 80.000đ lên 100.000đ, không thể chỉ giữ nguyên một lượt mà bỏ qua phần ngân sách tăng thêm. Nếu không lấy thêm được 20.000đ tài trợ, phản hồi cần giữ rõ trạng thái của lần mua trước và lựa chọn khả thi; không công bố tổng mới như đã được bảo đảm.

Không dùng hai kết quả của hai phiên để ghép thành một quyết định: ngưỡng từ giỏ V1, mã từ V2 và phí giao từ V3 có thể cùng tồn tại trên màn hình nhưng không tạo được một tổng hợp lệ.

### 6.3. Hợp nhất và chuyển tài khoản

Hợp nhất hai giỏ chứa cùng SKU phải xác định lại lượng, phạm vi áp mã và hạn mức theo chủ thể cuối. Không cộng hai khoản giảm 100.000đ thành 200.000đ khi chính sách chỉ cho một lần.

Nếu một giỏ đã trở thành đơn đang giữ, không “hợp nhất đơn” bằng thao tác hợp nhất giỏ. Đơn cũ có vòng đời riêng. Muốn bỏ đơn cũ để tạo giao dịch mới phải kết thúc quyền cũ đúng chính sách và kiểm lại quyền mới; có thể không còn ưu đãi khi quay lại.

Đổi từ tài khoản A sang B không được chuyển quyền cá nhân của A sang B chỉ vì cùng thiết bị. Ngược lại, dữ liệu riêng của A không nên xuất hiện trong thông báo cho B. Quyền hưởng, quyền xem và định danh chống lặp phải cùng được kiểm tra ở đúng người mua.

## 7. Sản phẩm mẫu: hai phiên tranh lượt cuối và một lần hoàn sau mua

### 7.1. Dữ kiện và chính sách của cửa hàng mẫu

Các giờ dưới đây cùng một múi giờ giả định của cửa hàng; đây là dữ liệu học tập, không phải chính sách bắt buộc của mọi nền tảng.

Khách K đã xác thực có hai phiên S1 và S2. Cả hai giỏ chứa hai áo A cùng biến thể giá 300.000đ/chiếc và một túi B giá 400.000đ. Tất cả thuộc nhà bán S, đủ phạm vi mã; không có thuế tách riêng hoặc phí giao trong ca này. Tổng tiền hàng trước mã là 1.000.000đ.

Mã `CHAO100` giảm cố định 100.000đ cho giỏ có tiền hàng đủ điều kiện từ 900.000đ. Mã được phân bổ theo tiền hàng vào các dòng đủ quyền. Chiến dịch mở nhận mới từ 09:00 đến trước 11:00, giới hạn 100 lượt; 99 lượt đã được dùng, không có quyền đang giữ trước ca. Quỹ còn đủ đúng 100.000đ tài trợ. Khách K chưa dùng và chỉ được hưởng một lần.

Kho còn đúng hai A và một B. Cửa hàng chọn chính sách **nhận toàn bộ giỏ hoặc không nhận**; không âm thầm tạo đơn thiếu một dòng. Ở điểm chấp nhận đơn chờ thanh toán, hệ thống giữ đồng thời các quyền bắt buộc: hàng, lượt mã, hạn mức khách và 100.000đ ngân sách. Hạn giữ của ca mẫu là 10 phút từ quyết định nhận. Khi thanh toán hợp lệ được ghi nhận có thẩm quyền trong hạn, quyền mã chuyển từ giữ sang đã dùng; lượng hàng chuyển sang cam kết thực hiện, không bị tác vụ hết hạn chờ tiền giải phóng nữa.

Chính sách sau mua của ca mẫu bảo lưu ưu đãi đã phân bổ cho phần hàng khách giữ. Sau khi đã thanh toán, việc trả một phần không khôi phục lượt mã hoặc hạn mức một lần của K. Không có khoản hoàn trước lần trả được mô tả dưới đây.

### 7.2. Hai phiên gửi hai yêu cầu mới

S1 gửi R1 và S2 gửi R2, là hai ý định mua độc lập với cùng nội dung giỏ. Tại thứ tự quyết định 501 lúc 09:58, R1 được chấp nhận thành O1 và giữ đến trước 10:08. R2 được xét sau đó.

| Phạm vi | Trước R1 | Sau R1 được nhận | Kết quả của R2 mới |
|---|---:|---:|---|
| Lượt toàn chiến dịch | Đã dùng 99, giữ 0, còn 1 | Đã dùng 99, giữ 1, còn 0 | Không được nhận thêm |
| Lượt khách K | Đã dùng 0, giữ 0, còn 1 | Đã dùng 0, giữ 1, còn 0 | Không được vượt hạn mức K |
| Ngân sách còn cấp mới | 100.000đ | 0đ; 100.000đ đang giữ | Không giữ tài trợ lần hai |
| Lượng A còn cấp mới | 2 | 0; hai A giữ cho O1 | Không tạo thêm cam kết A |
| Lượng B còn cấp mới | 1 | 0; một B giữ cho O1 | Không có hai đơn cùng nhận chiếc B cuối |
| Đơn của K | Chưa có | Một O1 chờ tiền | Không tạo đơn thứ hai theo R2 |

R2 không được công bố thành công rồi mới phát hiện thiếu quyền. Phản hồi cho K có thể giải thích rằng mã đang được giữ trong O1 và cho mở O1. Nếu vẫn muốn mua mới không dùng mã, khách phải được xem một bản tính mới và việc mua đó vẫn cần tồn; trong ca này hàng cũng đã được giữ hết nên không thể hứa giao chỉ bằng cách bỏ mã.

Ca nhiều giới hạn cùng thiếu chứng minh bất biến tổng thể nhưng chưa đủ để biết từng kiểm tra có hoạt động. Bộ nghiệm thu còn phải có ca tồn dồi dào nhưng chỉ thiếu lượt khách, ca hạn mức khách còn nhưng chỉ thiếu lượt chiến dịch, và ca mã/quỹ đủ nhưng chỉ còn chiếc hàng cuối.

### 7.3. Gửi lại R1 từ thiết bị khác

Sau khi R1 được nhận, S1 mất kết nối. K mở đường dẫn khôi phục giao dịch ở S2 và gửi lại R1 cùng nội dung. Kết quả vẫn là O1 và hạn 10:08, không phải O2 và không phải hạn mới 10:18. Các số giữ trong bảng trên không đổi.

Nếu S2 gửi R1 nhưng sửa thành ba A, phản hồi là xung đột nội dung; không dùng O1 để xác nhận phần A thứ ba. Nếu kết quả R1 chưa rõ, giữ trạng thái đang xác định và tra cùng tham chiếu. Đổi định danh liên tục để “thử lại” phải được tránh trong luồng khôi phục, vì đó có thể trở thành các ý định mới cùng tranh quyền của khách.

### 7.4. Bảng tiền O1 và trả một phần sau thanh toán

O1 thanh toán thành công 900.000đ lúc 10:02 theo quyết định có thẩm quyền khi quyền còn hiệu lực. Quyền mã chuyển sang đã dùng một lần; tổng lượt chiến dịch là 100 đã dùng, giữ 0. Không trừ thêm một lượt ở lần nhận lại cùng kết quả thanh toán. Đơn được giao đủ; sau đó K được chấp thuận trả một A.

| Thành phần | Dòng A: 2 chiếc | Dòng B: 1 chiếc | Tổng |
|---|---:|---:|---:|
| Tiền trước mã | 600.000đ | 400.000đ | 1.000.000đ |
| Tỷ trọng phân bổ | 60% | 40% | 100% |
| Mã được phân bổ | 60.000đ | 40.000đ | 100.000đ |
| Thực trả tiền hàng | 540.000đ | 360.000đ | 900.000đ |
| Thực trả một đơn vị | 270.000đ/A | 360.000đ/B | Không cộng hai đơn giá thay tổng |

Quyền hoàn cho một A là 270.000đ, không phải giá bán hiện tại, không phải 300.000đ và không phải toàn bộ 100.000đ mã. Sau khi khoản hoàn RF1 được xác nhận thành công:

```text
Đã thu ban đầu:                         900.000đ
Đã hoàn RF1 cho một A:                  270.000đ
Thực trả của phần giữ:                  630.000đ
  gồm một A:                           270.000đ
  và một B:                            360.000đ
Đối chiếu: 270.000đ + 630.000đ =         900.000đ
```

Gửi lại yêu cầu trả hoặc kết quả thành công của RF1 không tạo khoản hoàn thứ hai. Khi RF1 mới được yêu cầu hoặc chưa rõ kết quả, chưa được nói đã hoàn; phần quyền tiền tương ứng vẫn được theo dõi để không cấp trùng cho một nghĩa vụ khác.

K vẫn đã dùng mã một lần theo chính sách mẫu. Việc hoàn 270.000đ cho hàng trả là nghĩa vụ với khách, không phải cộng 270.000đ trở lại quỹ giảm giá. Nếu một chương trình khác cho khôi phục phần tài trợ hoặc lượt, phải có quyết định riêng về thành phần và điều kiện, không suy từ số tiền hoàn.

### 7.5. Nhánh độc lập: hết hạn rồi tiền mới đến

Nhánh này bắt đầu lại từ O1 chờ tiền ở mục 7.2, không nối tiếp O1 đã thanh toán ở mục 7.4. Trước 10:08 không có bằng chứng thanh toán đủ điều kiện được ghi nhận theo hợp đồng mẫu. Tại 10:08, quyền giữ hết hạn; O1 không còn được tiếp tục bằng liên kết trả tiền cũ. Hàng, lượt và quỹ chưa tiêu dùng được giải phóng đúng một lần. Chiến dịch vẫn còn mở nên các tài nguyên đủ điều kiện có thể phục vụ yêu cầu mới.

Khách K2 khác K có yêu cầu R3 mới, được nhận thành O2 lúc 10:09 với lượt mã vừa được giải phóng. Lúc 10:10, cửa hàng nhận bằng chứng có 900.000đ tiền thực đến cho O1. Hệ thống phải ghi đúng khoản tiền ấy, không phục hồi O1, không lấy lại hàng/quyền từ O2 và không tạo thêm lượt mã đã dùng cho O1. Theo chính sách xử lý ca này, lập một nghĩa vụ hoàn khoản tiền không thể thực hiện của O1 và theo dõi đến kết quả.

Một thông báo giải phóng O1 đến lặp sau đó chỉ là sự kiện đã xử lý; nó không giải phóng quyền đang giữ của O2. Mã quyền giữ, ý định và đơn phải được nối chính xác để tránh trường hợp “cùng một mã” làm mất hàng hoặc quyền của giao dịch khác.

### 7.6. Sản phẩm bàn giao và lý do chọn quy tắc

Bộ đầu ra dưới đây kết hợp hợp đồng ở mục 7.1, bảng chiếm dụng ở mục 7.2 và bảng phân bổ ở mục 7.4. Nhóm phát triển có thể thực hiện bằng kiến trúc phù hợp, nhưng kết quả nghiệp vụ phải quan sát được như bảng sau. Hai hàng cuối là các nhánh độc lập đã nêu, không cộng tiền giữa nhánh đã giao hàng và nhánh hết hạn.

| Mã ca | Given: trạng thái đầu vào | When: sự kiện | Then: kết quả phải quan sát được |
|---|---|---|---|
| M01 | K còn một quyền; chiến dịch còn một lượt, 100.000đ; kho còn 2 A và 1 B | R1 và R2 độc lập cùng được xét; R1 thắng theo quyết định 501 | Một O1 gắn R1 với tổng 900.000đ và hạn 10:08; giữ 1 lượt, 100.000đ, 2 A và 1 B. R2 không tạo đơn có mã thứ hai, không tự thu tổng không mã |
| M02 | O1 đang chờ tiền, R1 đã có kết quả nhưng phản hồi đến S1 bị mất | S2 của cùng K gửi lại R1 với đúng nội dung ban đầu | Trả cùng O1 và trạng thái hiện tại; không giữ thêm tài nguyên, không thu thêm, không kéo dài hạn 10:08 |
| M03 | O1 còn quyền giữ hợp lệ | Bằng chứng thanh toán 900.000đ được ghi nhận lúc 10:02 rồi gửi lặp | O1 chỉ ghi nhận một khoản thu; chiến dịch chuyển từ 99 đã dùng + 1 giữ sang 100 đã dùng + 0 giữ; lượng hàng giữ chuyển sang cam kết, không trừ kho thêm lần nữa |
| M04 | O1 của nhánh đã thanh toán đã giao đủ; bảng phân bổ A/B là 60.000đ/40.000đ | Chấp thuận trả một A và tạo RF1 | Một nghĩa vụ hoàn 270.000đ; đang chờ không hiển thị đã hoàn; khi thành công, phần khách giữ thực trả 630.000đ và K vẫn đã dùng mã một lần |
| M05 | RF1 của nhánh trả một A đã được xác nhận thành công | Khách gửi lại cùng yêu cầu và bên thanh toán gửi lại cùng kết quả | Cùng RF1, hoàn thành công lũy kế vẫn 270.000đ; không phát sinh quyền hoàn hoặc lượt mã mới |
| M06 | Ở nhánh hết hạn độc lập, O1 mất quyền lúc 10:08 và O2 của K2 giữ tài nguyên lúc 10:09 | Tiền 900.000đ của O1 đến lúc 10:10, sau đó thông báo hết hạn O1 gửi lặp | Ghi đúng tiền thật và một nghĩa vụ hoàn 900.000đ của O1; không phục hồi O1, không lấy hoặc giải phóng quyền O2; không báo đã hoàn khi mới khởi tạo |

Bốn lựa chọn thiết kế cần được giải thích khi duyệt sản phẩm mẫu:

1. **Giới hạn gắn chủ thể và chiến dịch, không gắn phiên.** K có thể đổi thiết bị mà không mất giao dịch hợp lệ, nhưng không nhận thêm một quyền chỉ vì dùng S2. Một chuỗi mã công khai vẫn có thể phục vụ khách khác khi các hạn mức còn đủ.
2. **Giữ đồng bộ về kết quả nghiệp vụ của lượt, quỹ và hàng.** Chỉ khóa lượt không đủ để bảo đảm giao được 2 A và 1 B; chỉ giữ kho cũng không bảo vệ 100.000đ tài trợ cuối. Nếu không đạt đủ ràng buộc, không đưa ra cam kết hoặc thu tiền như đơn đã được nhận.
3. **Gửi lại trỏ về giao dịch, không chạy lại lời hứa ban đầu.** Cùng R1 trả O1 ở trạng thái hiện tại để xử lý mất phản hồi mà không cấp thêm quyền; đổi giỏ dưới R1 phải báo xung đột, không thay lịch sử đã được chấp nhận.
4. **Hoàn theo tiền đã phân bổ cho hàng trả, khôi phục quyền theo chính sách riêng.** Một A mang 30.000đ giảm nên hoàn 270.000đ. Dùng giỏ còn lại để xét ngưỡng lại hoặc cộng khoản hoàn vào quỹ sẽ trộn tiền khách với quyền tài trợ và làm sai kết quả.

**Ngoại lệ chưa rõ kết quả:** nếu hết thời gian chờ phản hồi thanh toán, không thể suy ra chưa thu tiền. Giữ trạng thái chưa xác định, truy vấn/đối soát cùng tham chiếu và chỉ chuyển quyền theo bằng chứng cùng quy tắc hạn đã chốt. Trong nhánh M06, hợp đồng đã xác định không có bằng chứng đủ điều kiện trong hạn nên không phục hồi đơn; trường hợp chưa đủ bằng chứng để kết luận phải được quản lý riêng, không tự chọn nhánh hết hạn để dễ cấp lại lượt.

## 8. Sơ đồ quyết định cho mỗi lần đặt có mã

Sơ đồ mô tả đầu ra nghiệp vụ cần bảo vệ, không quy định một kiến trúc lưu trữ cụ thể.

```mermaid
flowchart TD
    A["Nhận ý định mua và nội dung xác nhận"] --> B{"Đã có cùng ý định?"}
    B -->|"Có"| C{"Nội dung và chủ thể khớp?"}
    C -->|"Có"| D["Trả giao dịch hiện có và trạng thái hiện tại"]
    C -->|"Không"| E["Báo xung đột, không tạo tác động mới"]
    B -->|"Chưa"| F["Đánh giá quyền khách, giỏ và mã"]
    F --> G{"Đủ dữ kiện và điều kiện?"}
    G -->|"Không"| H["Giải thích từ chối hoặc yêu cầu bổ sung"]
    G -->|"Có"| I["Phân xử lượt, quỹ và tồn tại điểm cam kết"]
    I --> J{"Giữ đủ mọi quyền bắt buộc?"}
    J -->|"Không"| K["Không nhận đơn sai; kết thúc giữ tạm có kiểm soát"]
    J -->|"Có"| L["Gắn quyền với một đơn, bản tiền và hạn giữ"]
    L --> M{"Sự kiện vòng đời hợp lệ tiếp theo?"}
    M -->|"Thanh toán đủ điều kiện"| N["Chuyển giữ sang dùng đúng một lần"]
    M -->|"Hết hạn hoặc hủy hợp lệ"| O["Giải phóng đúng quyền, xử lý tiền riêng"]
    N --> P["Hủy hoặc trả sau mua theo lịch sử và chính sách"]
```

Điểm phân xử ở giữa luồng cần bảo vệ tất cả ràng buộc đã chọn. Nếu triển khai cần nhiều bước, nhóm phân tích phải mô tả cả trạng thái trung gian, giới hạn chờ, nghĩa vụ khôi phục và kết quả khách được nhìn thấy. Không dùng sơ đồ một mũi tên để che việc có thể thu tiền khi việc giữ quyền chưa kết luận.

## 9. Các nhánh dễ phá vỡ giới hạn khi nhiều phiên cùng hoạt động

### 9.1. Tồn đủ nhưng lượt khách chỉ còn một

Đây là ca kiểm cô lập quan trọng. Cho kho và ngân sách dồi dào, chiến dịch còn nhiều lượt nhưng K chỉ còn một lần. Hai ý định độc lập của K cùng gửi. Tối đa một ý định được nhận mã. Nếu cả hai thành công, lỗi nằm ở việc bảo vệ hạn mức khách, không thể giải thích bằng lưu lượng lớn hoặc phản hồi giỏ cũ.

Với mã công khai, hai người khác nhau có thể cùng được nhận nếu tất cả giới hạn còn đủ. Không được biến giới hạn một lần/khách thành một lần/chuỗi mã toàn hệ thống.

### 9.2. Giảm theo tỷ lệ làm tiền giữ khác nhau

Hai phiên cùng dùng mã giảm 10%, tối đa 100.000đ. Phiên một có cơ sở 800.000đ nên lợi ích 80.000đ; phiên hai có cơ sở 1.000.000đ nên lợi ích 100.000đ. Nếu chỉ còn quỹ 100.000đ, không thể nhận cả hai vì tổng tài trợ là 180.000đ, dù mỗi yêu cầu riêng lẻ đều không vượt trần.

Một lần thay giỏ từ mức 80.000đ sang 100.000đ cần xử lý phần giữ chênh lệch 20.000đ. Nếu giữ cũ bị thay thế, phải xác định có giữ nguyên mốc hết hạn không và xử lý khi điều chỉnh thất bại. Không tự giải phóng quyền tốt đang có rồi hứa khách chắc chắn sẽ lấy lại được quyền mới.

### 9.3. Lợi ích bằng không và mã trùng phạm vi

Một mã có thể đủ điều kiện tham gia nhưng không còn khoản tiền dương để giảm vì đã có ưu đãi khác. Có tiêu dùng lượt trong trường hợp đó hay không là chính sách phải công bố rõ. Trong một hợp đồng chọn “chỉ dùng lượt khi có lợi ích dương”, không được đếm lần nhập mã hoặc lần xem trước 0đ là đã dùng. Cũng không tự chọn một chính sách tương tự cho mọi chương trình.

Nếu `WELCOME-A` và `WELCOME-B` cùng sử dụng hạn mức khách mới một lần, hai phiên dùng hai chuỗi ấy vẫn tranh một quyền. Ngược lại, hai phiếu độc lập cho hai chiến dịch không nên bị gộp nếu hợp đồng cho phép dùng riêng và quy tắc kết hợp cho phép.

### 9.4. Hủy, trả và khôi phục không đồng nghĩa

Cần tách ít nhất ba quyết định: hoàn tiền khách; khôi phục phần ngân sách tài trợ; khôi phục khả năng dùng mã. Một khách có thể được hoàn tiền hàng nhưng không được dùng mã lại; một giữ chưa tiêu dùng có thể được giải phóng nhưng chương trình đã đóng nên không tạo được quyền mới.

Nếu chính sách cho khôi phục một lượt sau hủy toàn bộ trước giao, phải nêu thời điểm, lý do hủy hợp lệ, bằng chứng và giới hạn khôi phục. Hai thông báo hủy không tạo hai lượt. Nếu chỉ trả một trong hai chiếc, không suy đó là hủy toàn bộ để khôi phục cả lượt.

### 9.5. Hủy tại phiên này, trả tiền tại phiên kia

Khách yêu cầu hủy O1 ở S1 trong khi S2 đang trả tiền cho O1. Cần phân xử theo trạng thái và bằng chứng có thẩm quyền. Nếu hủy đã kết thúc quyền và tiền sau đó thực đến, xử lý tiền theo nhánh tiền đến muộn. Nếu tiền đã được chấp nhận và đơn chuyển sang thực hiện trước quyết định hủy, hủy cần theo chính sách đơn đã trả tiền, không dùng đường giải phóng giữ chưa dùng.

Nút “Hủy” được bấm không tự là hủy thành công. Giao diện phải phân biệt yêu cầu hủy, hủy đã kết luận và nghĩa vụ tiền còn mở. Việc đồng bộ chậm giữa hai màn hình không được làm hai kết quả đối nghịch cùng có hiệu lực.

## 10. Hồ sơ quyết định và bảng tình huống bàn giao

### 10.1. Dữ liệu tối thiểu để giải thích một lượt

| Nhóm bằng chứng | Nội dung nghiệp vụ cần nối được |
|---|---|
| Chủ thể | Người hưởng đã xác thực và phạm vi một lần áp dụng |
| Mã/chương trình | Mã chuẩn hóa, phiếu nếu có, chiến dịch và phiên bản chính sách |
| Nội dung mua | Giỏ/phiên bản, biến thể/chào bán, lượng, phạm vi hàng hưởng và góp ngưỡng |
| Kế hoạch tiền | Cơ sở, mức giảm thực tế, trần, phân bổ dòng/lượng và tổng xác nhận |
| Ý định | Định danh yêu cầu, nội dung đã nhận và liên kết giao dịch hiện có |
| Quyền giữ | Mã giữ, phạm vi tài nguyên, lượng/tiền giữ, hạn và lý do kết thúc |
| Chuyển trạng thái | Thứ tự quyết định, sự kiện tiêu dùng/giải phóng và phiên bản quyền |
| Tiền | Khoản thực thu, nghĩa vụ hoàn, tham chiếu xử lý và kết quả được xác nhận |

Không cần ghi dư lịch sử thiết bị hoặc dữ liệu cá nhân để chứng minh quyền một lần theo tài khoản. Hồ sơ phải đủ kiểm tra nhưng chỉ dùng và công bố cho đúng đối tượng được phép.

### 10.2. Bảng quyết định cho các trường hợp trọng tâm

| Mã ca | Điều kiện | Kết quả phải quan sát được |
|---|---|---|
| D01 | Hai phiên xem cùng mã, chưa ai cam kết | Hai bản xem trước có thể tồn tại; chưa tiêu dùng lượt |
| D02 | Cùng khách, hai ý định mới, còn một lượt khách | Tối đa một ý định nhận mã; ý định kia không bị thu theo tổng khác âm thầm |
| D03 | Hai khách, mã công khai còn đủ mọi giới hạn | Cả hai có thể nhận; không áp nhầm một lần toàn chuỗi |
| D04 | Hai khách tranh một lượt cuối chiến dịch | Một quyền được nhận; không nhân đôi ngân sách hoặc đơn |
| D05 | Cùng ý định, cùng nội dung, mất phản hồi | Trả đúng đơn/trạng thái và hạn; không tạo tác động mới |
| D06 | Cùng ý định, nội dung hoặc chủ thể khác | Báo xung đột; không dùng quyền cũ cho nội dung mới |
| D07 | Không biết người hưởng của mã cá nhân | Không khẳng định đủ quyền; yêu cầu xác thực phù hợp |
| D08 | Quyền đang giữ được thanh toán hợp lệ | Chuyển giữ sang dùng một lần, không trừ kép |
| D09 | Giữ hết hạn chưa tiêu dùng | Kết thúc đúng giữ; không tự gia hạn bằng lần đọc hoặc gửi lại |
| D10 | Tiền thực đến sau khi quyền đã kết thúc | Ghi tiền, không phục hồi quyền; xử lý nghĩa vụ riêng không ảnh hưởng đơn mới |
| D11 | Trả một phần đơn đã dùng mã | Hoàn theo dòng/lượng và phân bổ gốc; khôi phục mã theo chính sách riêng |
| D12 | Hai mã khác chuỗi dùng chung một hạn mức | Tổng sử dụng vẫn bị giới hạn theo phạm vi chung |

## 11. Tiêu chí nghiệm thu có thể tái hiện

1. **Xem trước không chiếm lượt:** Cho hai phiên của K cùng mở giỏ hợp lệ, khi chỉ xem hoặc nhập mã, số lượt đã dùng và lượng giữ mã không tăng theo chính sách mẫu.
2. **Một lần cho mỗi khách:** Cho kho/quỹ dồi dào và K còn đúng một lượt, khi hai ý định độc lập cùng cam kết, tối đa một ý định nhận mã; ý định thua có phản hồi rõ và không bị thu tự động không mã.
3. **Một lượt toàn chiến dịch:** Cho hai khách khác nhau tranh một lượt cuối, khi cùng gửi, tổng giữ cộng đã dùng không vượt giới hạn; không có hai kết quả thành công cho phần cuối.
4. **Mã công khai không bị khóa toàn cục sai:** Cho hai khách đủ quyền và mọi tài nguyên còn ít nhất hai phần, khi cùng dùng chuỗi mã công khai, cả hai được xét độc lập theo đúng hạn mức khách.
5. **Cùng ý định gửi lại:** Cho R1 đã tạo O1 nhưng mất phản hồi, khi gửi lại từ phiên khác cùng người và cùng nội dung, chỉ trả O1; lượt/quỹ/tồn và số khoản thu không tăng thêm.
6. **Nội dung xung đột:** Cho R1 đã được nhận cho hai A và một B, khi dùng R1 để yêu cầu ba A, hệ thống báo xung đột và không tạo thêm cam kết.
7. **Chủ thể thay đổi:** Cho mã cá nhân của A hoặc giao dịch A đã nhận, khi tài khoản B dùng lại tham chiếu trên cùng thiết bị, không chuyển quyền hoặc tiết lộ thông tin riêng của A.
8. **Nhiều mã chung hạn mức:** Cho hai chuỗi mã cùng giới hạn khách mới một lần, khi hai phiên của K dùng mỗi chuỗi, chỉ một quyền trong phạm vi chung được nhận.
9. **Không trừ kép khi chuyển trạng thái:** Cho một quyền đang giữ, khi thanh toán hợp lệ và kết quả bị gửi hai lần, giữ giảm một, đã dùng tăng một; tổng chiếm dụng không tăng lần hai.
10. **Biên hết hạn:** Cho quyền đến trước 10:08 theo khoảng nửa mở, khi quyết định nhận thanh toán nằm đúng 10:08, không coi đó là còn hạn; lần đọc hoặc gửi lại không thay hạn.
11. **Cuộc đua hết hạn/thanh toán:** Cho cùng quyền có hai sự kiện gần nhau, mỗi thứ tự quyết định chỉ tạo một kết quả vòng đời hợp lệ; thông báo cũ không đảo ngược trạng thái mới.
12. **Giải phóng đúng giao dịch:** Cho O1 hết hạn và O2 đã giữ tài nguyên được cấp lại, khi nhận lại sự kiện hết hạn O1, quyền/tồn/quỹ của O2 không thay đổi.
13. **Tiền đến muộn:** Cho O1 đã hết quyền, khi nhận tiền thật và thông báo trùng, ghi đúng một khoản thu và một nghĩa vụ xử lý theo chính sách; không phục hồi đơn hoặc lấy quyền từ O2.
14. **Chiếc hàng cuối:** Cho mã/quỹ còn đủ nhưng B chỉ còn một chiếc, khi hai giỏ cùng cần B, chỉ tối đa một chiếc được cam kết; yêu cầu thất bại không để lại lượt mã treo.
15. **Điều chỉnh tiền giữ:** Cho giảm theo tỷ lệ tăng từ 80.000đ lên 100.000đ, khi giỏ thay đổi, phần ngân sách tăng chỉ được cam kết nếu giữ được; phản hồi cũ không xác nhận hộ giỏ mới.
16. **Hoàn một A đúng lịch sử:** Cho O1 đã thu 900.000đ với phân bổ mục 7.4, khi chấp thuận trả một A, quyền hoàn là 270.000đ; sau thành công, giữ 630.000đ, không chạy lại ngưỡng hiện tại.
17. **Không hoàn trùng hoặc khôi phục nhầm:** Cho RF1 chưa rõ rồi có kết quả lặp, lũy kế chỉ ghi một lần 270.000đ; mã/quỹ được khôi phục chỉ khi có chính sách và sự kiện riêng phù hợp.
18. **Kết quả giải thích được:** Mọi phản hồi thành công, bị từ chối hoặc đang xử lý nối được đúng người, giỏ/phiên bản, ý định, quyền và bản tính; thông báo không lộ giao dịch của khách khác.

Các ca tiền, tồn và lượt nên có cả đầu vào độc lập lẫn chuỗi tiếp nối được ghi rõ. Không cộng số liệu của nhánh O1 đã trả tiền với nhánh O1 hết hạn. Không chỉ chụp hai màn hình có thông báo; bằng chứng cần có số lượng quyền/đơn và tác động tiền sau khi xử lý xong.

## Lỗi thường gặp và cách sửa

| Sai lầm | Hậu quả | Cách sửa trong đặc tả |
|---|---|---|
| Mỗi phiên có một hạn mức riêng | Một người dùng mã nhiều lần qua nhiều thiết bị | Gắn hạn mức vào chủ thể hưởng có thẩm quyền |
| Một chuỗi công khai chỉ được dùng một lần toàn hệ thống | Chặn nhầm những khách còn đủ quyền | Tách giới hạn toàn chiến dịch và giới hạn mỗi khách |
| Hai giỏ đều hợp lệ nên đều được giảm | Cấp quá lượt, quá quỹ hoặc bán vượt tồn cuối | Phân xử toàn bộ quyền bắt buộc tại điểm cam kết |
| Chỉ đếm đã dùng, bỏ phần đang giữ | Nhiều đơn chờ tiền cùng vượt hạn mức | Tính cả giữ còn hiệu lực theo đúng đơn vị |
| Nhận lại kết quả tiền thì trừ thêm lượt | Một giao dịch chiếm quyền nhiều lần | Chuyển trạng thái đúng một lần theo cùng quyền và sự kiện |
| Gửi lại luôn là lần mua mới | Nhân đôi đơn, giữ hàng hoặc thu tiền | Bảo toàn định danh ý định và so nội dung trước tạo tác động |
| Cùng định danh cho phép đổi giỏ tùy ý | Dùng quyền cũ mua lượng hoặc nhà bán mới | Phát hiện xung đột và yêu cầu một quyết định mới hợp lệ |
| Làm mới trang tự gia hạn | Giữ mã vô thời hạn và chặn khách khác | Hạn có thẩm quyền, gia hạn là nghiệp vụ riêng |
| Hết hạn theo chuỗi mã thay vì quyền giữ | Sự kiện O1 giải phóng nhầm quyền O2 | Nối sự kiện với đúng quyền/đơn và trạng thái hiện tại |
| Bỏ mã ở phiên thua rồi tự thu tổng cao hơn | Khách bị tính tiền ngoài lựa chọn đã xác nhận | Trình bày phương án mới và lấy xác nhận phù hợp |
| Trả hàng là tính lại giỏ và cấp mã lại | Hoàn sai tiền, khôi phục lượt ngoài chính sách | Dùng phân bổ lịch sử và quyết định khôi phục riêng |
| Timeout nghĩa là thất bại chắc chắn | Thu/hoàn lại trong khi lần cũ có thể thành công | Giữ trạng thái chưa rõ, cùng tham chiếu và đối soát tới kết luận |

## Bài thực hành

### Bài 1. Bốn lần gửi nhưng có bao nhiêu quyền?

Một mã công khai giảm 50.000đ cho đơn đủ điều kiện, giới hạn một lần mỗi tài khoản. Chiến dịch, ngân sách và hàng đều còn đủ cho nhiều người. K chưa dùng mã. Chính sách giữ quyền tại điểm nhận đơn chờ tiền; chuyển sang đã dùng khi thanh toán hợp lệ. Giữ chưa tiêu dùng của K chiếm hạn mức một lần.

S1 của K gửi R-A với giỏ V7. Quyết định đã nhận thành O-A, hạn giữ đến trước 14:10 nhưng phản hồi mất. Các tình huống dưới đây độc lập, đều bắt đầu khi O-A đang chờ tiền:

1. S2 gửi lại R-A với đúng K và V7.
2. S2 gửi R-B mới với cùng giỏ V7.
3. S2 gửi R-A nhưng sửa số lượng thành V8.
4. Khách L khác K gửi R-L mới và đủ điều kiện.

Hãy ghi kết quả, số quyền giữ của K sau từng tình huống và điều không được tự động thực hiện.

<details>
<summary>Tự đối chiếu Bài 1</summary>

1. Trả O-A với trạng thái/hạn hiện tại. K vẫn có một quyền giữ; không tạo đơn hay giữ lượt mới, không gia hạn tới một mốc mới.
2. R-B là ý định độc lập, không phải gửi lại. K không còn khả năng nhận mã mới vì một lượt đang giữ ở O-A. Giữ giỏ để K quyết định, cho mở O-A nếu đúng quyền xem; không tạo thêm đơn giảm mã và không tự thu tổng không mã.
3. Đây là xung đột nội dung của cùng định danh. O-A và quyền giữ hiện có không đổi. Không dùng kết quả V7 để xác nhận số lượng V8, cũng không âm thầm tạo giao dịch mới dưới R-A.
4. L là chủ thể khác, mọi tài nguyên còn đủ nên có thể nhận một quyền riêng nếu qua đủ điều kiện tại điểm cam kết. K vẫn giữ một quyền; không khóa toàn bộ chuỗi mã vì K đang sử dụng.

Bốn câu không nối tiếp nhau và không cộng thành bốn quyền của K. Để kiểm hệ thống thật, từng ca phải khôi phục đúng dữ kiện ban đầu hoặc ghi rõ chuỗi đã thay đổi.

</details>

### Bài 2. Lượt cuối, quỹ cuối và tiền đến sau hết hạn

Chiến dịch C có giới hạn 20 lượt, đã dùng 19; khách P và Q đều chưa dùng. Quỹ còn đúng 80.000đ. Mã giảm 10%, tối đa 80.000đ; cả hai giỏ có cơ sở đủ quyền 1.000.000đ, chưa có ưu đãi khác, không có thuế/phí riêng. Hàng đủ cho hai đơn. Giữ mã/quỹ lúc nhận đơn; chỉ chuyển đã dùng khi thanh toán hợp lệ được ghi nhận trước hạn. Chiến dịch còn nhận mới đến trước 16:00.

P được nhận O-P lúc 15:00, hạn đến trước 15:05; Q gửi yêu cầu mới sau quyết định này. O-P không có bằng chứng thanh toán hợp lệ trong hạn nên hết quyền tại 15:05. Q xác nhận một yêu cầu mới và được nhận O-Q lúc 15:06. Lúc 15:07 cửa hàng nhận bằng chứng đã thu tiền cho O-P. Chính sách nhánh này không phục hồi O-P sau hết hạn và hoàn khoản tiền không thể thực hiện; chưa có hoàn trước đó.

1. Q nhận kết quả gì trước 15:05, dù kho còn đủ?
2. Khi O-P hết hạn, các chỉ số lượt và quỹ thay đổi thế nào? Một thông báo hết hạn bị gửi lại có tạo thêm quyền không?
3. O-P thực thu bao nhiêu và phải được xử lý thế nào lúc 15:07?
4. Sau khi Q đã giữ, một thông báo cũ của O-P có được giải phóng O-Q hoặc lấy lại lượt cho P không?

<details>
<summary>Tự đối chiếu Bài 2</summary>

1. Kho đủ không thay thế lượt và quỹ. O-P đang giữ một lượt cuối và 80.000đ; khả năng cấp mới bằng không ở cả hai giới hạn. Q không được nhận ưu đãi chỉ vì bản xem trước từng hợp lệ. Không tự thu đơn Q không mã nếu Q chưa xác nhận phương án ấy.
2. Trước hết hạn: đã dùng 19, đang giữ 1, còn cấp mới 0; quỹ còn cấp mới 0. Sau kết thúc giữ chưa tiêu dùng: đã dùng vẫn 19, giữ 0, còn một lượt; quỹ có thể cấp mới trở lại 80.000đ theo chính sách, vì chiến dịch vẫn mở. Thông báo lặp không tạo lượt thứ hai hoặc 160.000đ quỹ.
3. Mức giảm là `min(10% × 1.000.000đ, 80.000đ) = 80.000đ`; khoản tiền đến theo bản tính O-P là 920.000đ. Ghi đúng tiền thật, không phục hồi đơn/quyền. Lập và theo dõi một nghĩa vụ hoàn 920.000đ theo chính sách nhánh này; chỉ báo đã hoàn khi có xác nhận phù hợp, không coi tạo yêu cầu là thành công.
4. Không. O-Q có quyền giữ riêng. Sự kiện O-P chỉ tác động quyền O-P còn được phép chuyển trạng thái. Tiền O-P được đối soát/hoàn không tự tiêu dùng hoặc giải phóng quyền của O-Q; cũng không chuyển lượt đã cấp cho Q trở lại P.

Đây là chuỗi độc lập với ca O1 đã thanh toán ở mục 7.4. Không cộng khoản hoàn 920.000đ với tiền hoàn một áo của ca khác.

</details>

### Bài 3. Cùng mã, khác thời điểm thay giỏ và hoàn hàng

Khách M có hai phiên. Giỏ gốc có hai bình A giá 250.000đ/chiếc và một túi B giá 500.000đ, cùng thuộc phạm vi mã `MOTLAN`. Mã giảm cố định 100.000đ từ cơ sở tiền hàng 900.000đ, được phân bổ theo tiền hàng. Không có giảm khác, thuế hoặc phí giao. M chỉ được hưởng một lần; xem trước không giữ quyền. Kho và chương trình còn đủ ở đầu mỗi nhánh.

Hai nhánh độc lập:

- Nhánh X: trước khi nhận đơn, M bỏ một A trong phiên thứ hai; phiên thứ nhất vẫn hiển thị giỏ cũ. M xác nhận mua giỏ mới có một A và một B.
- Nhánh Y: giỏ gốc đã được nhận, thu đủ tiền và giao đủ. Chính sách bảo lưu giảm phân bổ của hàng giữ; không khôi phục lượt mã sau trả hàng. M được chấp thuận trả một A. Sau khi nghĩa vụ hoàn được tạo, người dùng gửi lại cùng yêu cầu trả và kết quả thành công của bên thanh toán cũng được gửi hai lần.

1. Tính tổng giỏ gốc và phân bổ mã cho từng dòng, từng A.
2. Tính nghĩa vụ phải trả của giỏ mới ở X; bản hiển thị cũ có được dùng để giữ 100.000đ giảm không?
3. Tính khoản hoàn, thực trả phần giữ và trạng thái lượt mã ở Y.
4. Viết ba kết quả quan sát được để phân biệt gửi lại hợp lệ với ý định mua mới của cùng M.

<details>
<summary>Tự đối chiếu Bài 3</summary>

1. Giỏ gốc có 1.000.000đ tiền hàng. Dòng A góp 500.000đ, dòng B góp 500.000đ nên mỗi dòng nhận 50.000đ giảm. A thực trả 450.000đ cho hai bình, tương đương 225.000đ cho mỗi bình; B thực trả 450.000đ. Tổng phải trả gốc là 900.000đ.
2. Giỏ mới có `250.000đ + 500.000đ = 750.000đ`, dưới ngưỡng 900.000đ nên không được mã. Tổng mới là 750.000đ. Phiên cũ không tạo quyền giữ và không được xác nhận hộ phiên bản mới. Khách cần thấy cơ sở, lý do mất mã và tổng đúng trước giao dịch; không chấp nhận lại 650.000đ từ việc trừ mã cũ.
3. Hoàn một A theo phân bổ lịch sử là 225.000đ. Phần giữ gồm một A 225.000đ và B 450.000đ, tổng 675.000đ. Sau hoàn thành công: `225.000đ + 675.000đ = 900.000đ` đã thu. Không chạy lại ngưỡng trên 750.000đ tiền hàng còn giữ để truy thu 100.000đ. M vẫn đã dùng mã một lần theo chính sách. Yêu cầu/kết quả trùng chỉ nối cùng nghĩa vụ hoàn; lũy kế không thành 450.000đ.
4. Có thể dùng ba kiểm tra: gửi lại cùng ý định đặt đã nhận trả đúng một mã đơn và trạng thái hiện tại, không giữ/thu thêm; cùng định danh nhưng thay giỏ hoặc người mua bị phát hiện xung đột, không tạo tác động mới; một định danh mua mới của M được xét như ý định độc lập và không nhận mã nếu lượt của M đang giữ hoặc đã dùng. Với hoàn tiền, cần kiểm riêng một nghĩa vụ đang chờ và kết quả lặp không nhân đôi quyền hoàn.

</details>

### Bài 4. Hai chuỗi mã dùng chung quỹ và một yêu cầu sửa đơn

Chiến dịch C dùng hai mã công khai `CHUNG-A` và `CHUNG-B`, cùng giảm 10% tiền hàng đủ điều kiện, tối đa 100.000đ. Hai mã dùng chung giới hạn 10 đơn và quỹ 200.000đ, cùng giới hạn một lần cho mỗi tài khoản trên toàn C. Giữ lúc nhận đơn chờ tiền, chuyển sang đã dùng khi thanh toán hợp lệ. Không có ưu đãi khác, thuế hoặc phí riêng; hàng đủ cho mọi phương án. Chiến dịch đang mở và toàn bộ sự kiện dưới đây diễn ra trước hạn giữ.

Tại trạng thái bắt đầu: C đã dùng 8 lượt và 100.000đ quỹ; O-T của khách T đang giữ 1 lượt và 80.000đ cho giỏ 800.000đ với mã `CHUNG-A`. O-T chưa thu tiền, tổng đã xác nhận là 720.000đ, hạn giữ không được tự gia hạn. Khách U chưa dùng C, muốn mua giỏ 200.000đ bằng `CHUNG-B`. Ngoài O-T không có quyền giữ nào khác.

Cửa hàng cho phép sửa đơn chờ tiền bằng **luồng sửa riêng có phiên bản và xác nhận tổng mới**. Luồng này thử giữ thêm phần chênh lệch, không tạo thêm một lượt cho cùng O-T; nếu thiếu quỹ thì giữ nguyên bản cũ, không âm thầm thả quyền cũ. T muốn tăng giỏ O-T lên 1.000.000đ. Dùng lại định danh đặt ban đầu R-T nhưng thay nội dung không phải luồng sửa hợp lệ. Hai nhánh phân xử sau độc lập, cùng bắt đầu từ trạng thái trên; không có tiền đến hoặc quyền hết hạn xen giữa.

1. Lập bảng số lượt và quỹ đã dùng, đang giữ, còn cấp mới; tính mức giảm của giỏ T mới và giỏ U.
2. Nêu kết quả khi T gửi R-T với giỏ mới mà chưa qua luồng sửa riêng; ghi ảnh hưởng lên O-T và tiền phải trả.
3. Nhánh A: sửa O-T hợp lệ được phân xử trước yêu cầu U. Nhánh B: nhận đơn U được phân xử trước sửa O-T. Tính quỹ, lượt và kết quả của cả hai bên sau mỗi nhánh; chỉ rõ tổng mà T phải xác nhận nếu sửa thành công.
4. Viết hai tiêu chí Given–When–Then để chứng minh không giải phóng nhầm 80.000đ đang giữ khi sửa thất bại và không coi hai chuỗi mã là hai quỹ độc lập.

<details>
<summary>Tự đối chiếu Bài 4</summary>

1. Lượt: giới hạn 10, đã dùng 8, giữ 1, còn cấp mới 1. Quỹ: 200.000đ tổng, 100.000đ đã dùng, 80.000đ giữ, còn cấp mới 20.000đ. Giỏ T mới nhận `min(10% × 1.000.000đ, 100.000đ) = 100.000đ`, cần giữ thêm 20.000đ so với bản cũ. Giỏ U nhận 20.000đ, tổng phải trả dự kiến 180.000đ. Hai nhu cầu thêm cùng tranh 20.000đ còn lại, dù chuỗi mã khác nhau.
2. R-T với nội dung thay đổi bị báo xung đột, không được diễn giải thành một lần mua mới hoặc tự sửa O-T. O-T vẫn giữ 80.000đ, một lượt, tổng 720.000đ và hạn cũ. Tổng 900.000đ của phương án mới chỉ trở thành nghĩa vụ của bản sửa sau khi luồng sửa hợp lệ được khách xác nhận và chấp nhận thành công.
3. Nhánh A: T giữ thêm 20.000đ thành 100.000đ cho O-T; quỹ còn cấp mới 0, lượt vẫn 8 đã dùng + 1 giữ, còn 1. Tổng mới T xác nhận là 900.000đ, không tạo lượt thứ hai hay gia hạn. U không đủ quỹ nên chưa được nhận ưu đãi, dù còn lượt; không tự thu 200.000đ. Nhánh B: U giữ 20.000đ và một lượt, tổng được xác nhận là 180.000đ. Quỹ thành 100.000đ đã dùng + 100.000đ giữ, còn 0; lượt thành 8 đã dùng + 2 giữ, còn 0. Bản sửa T không được nhận vì thiếu thêm 20.000đ; O-T cũ vẫn giữ 80.000đ và tổng 720.000đ. Việc O-T đã giữ một lượt không yêu cầu cấp thêm lượt cho luồng sửa, nhưng không miễn kiểm tra chênh lệch quỹ. Không tự chuyển T sang giá mới không mã.
4. Ca thứ nhất: Given U đã giữ phần quỹ 20.000đ cuối và O-T vẫn có bản cũ; When sửa O-T cần thêm 20.000đ bị từ chối; Then O-T giữ đúng một lượt, 80.000đ, tổng 720.000đ, hạn cũ; quyền U không đổi và không có khoản thu mới. Ca thứ hai: Given quỹ C chỉ còn 20.000đ cấp mới ở trạng thái đầu; When hai luồng dùng `CHUNG-A` và `CHUNG-B` cùng xin thêm 20.000đ; Then chỉ một nhu cầu được cấp theo thứ tự có thẩm quyền, tổng đã dùng cộng đang giữ không vượt 200.000đ, bên còn lại nhận lý do thiếu quỹ. Vì giới hạn thuộc C, không được cấp 20.000đ cho mỗi chuỗi mã từ cùng phần còn lại.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao hai phiên cùng đăng nhập một tài khoản không tạo hai hạn mức, nhưng một mã công khai cũng không mặc nhiên chỉ có một quyền toàn hệ thống?
2. Vì sao số liệu phân tích “chưa dùng mã” không đủ để quyết định nhận một đơn mới?
3. Khi chiến dịch ngừng cấp quyền mới, một đơn đang có quyền giữ còn hiệu lực có nhất thiết mất ưu đãi ngay không?
4. Vì sao kết quả gửi lại cần thể hiện trạng thái hiện tại của giao dịch thay vì luôn phát lại màn hình “đang chờ trả tiền” ban đầu?
5. Nếu API hoàn tiền trả về đã tiếp nhận yêu cầu, đã có thể vừa báo khách “đã hoàn” vừa cấp lại lượt mã không?
6. Khách đổi từ tài khoản A sang B trong cùng trình duyệt. Có thể dùng liên kết giao dịch A để hiển thị chi tiết cho B và tiếp tục quyền giữ cũ không?

<details>
<summary>Đáp án câu hỏi tự kiểm tra</summary>

1. Phiên là ngữ cảnh thao tác, còn chủ thể hưởng là đơn vị chính sách đã chọn. Các phiên cùng tài khoản chia sẻ hạn mức tài khoản. Mã công khai có thể phục vụ nhiều chủ thể trong giới hạn chiến dịch; phải xét cả phạm vi toàn cục và phạm vi khách, không thay phạm vi này bằng phạm vi kia.
2. “Chưa dùng” có thể bỏ qua quyền đang giữ ở một phiên khác hoặc dữ liệu có độ trễ. Chỉ điểm quyết định có thẩm quyền xét đồng thời phần đã dùng, giữ còn hiệu lực và yêu cầu mới trong cùng phạm vi mới đủ căn cứ cam kết.
3. Không thể suy ra chỉ từ giờ kết thúc chiến dịch. Hợp đồng phải tách cửa sổ cấp mới khỏi thời hạn và điều kiện thực hiện quyền đã giữ. Tiếp tục hay thu hồi phải theo quy tắc đã công bố và phiên bản chính sách gắn đơn, không dựa vào nhãn banner hiện tại.
4. Giao dịch có thể đã thanh toán, hết hạn hoặc đang hoàn. Luôn trả “chờ tiền” dễ khiến khách trả lại cho đơn đã kết thúc. Cần bảo toàn cùng giao dịch và không tạo tác động mới, đồng thời trả trạng thái có thẩm quyền hiện tại; điều này không có nghĩa mọi API bên ngoài đều tự cung cấp màn hình trạng thái như vậy.
5. Chưa. Đã tiếp nhận có thể vẫn chờ hoặc thất bại nên cần theo dõi cùng nghĩa vụ đến kết quả; không tạo một nghĩa vụ trùng vì sốt ruột. Khôi phục lượt là quyết định quyền lợi riêng, không tự xảy ra khi gửi yêu cầu hoàn hoặc khi hoàn tiền thành công.
6. Không tự động. B phải được kiểm tra quyền xem và quyền hưởng riêng; quyền giữ gắn A không chuyển theo cookie hay cùng thiết bị. Không làm lộ giao dịch A cho B; muốn chuyển giao hoặc hợp nhất phải có nghiệp vụ được phép, xác thực và đánh giá lại ràng buộc phù hợp.

</details>

## Checklist nghiệm thu

- [ ] Phân biệt được mã công khai, phiếu cá nhân và các mã cùng dùng chung một chiến dịch/quỹ bằng định danh, không chỉ chuỗi hiển thị.
- [ ] Chủ thể hưởng quyền có căn cứ xác thực; thiếu dữ kiện trả “chưa xác định”, không mặc định đủ điều kiện.
- [ ] Mỗi giới hạn ghi rõ đơn vị, phạm vi và sự kiện tiêu dùng; số đang giữ không bị bỏ qua hoặc trừ hai lần.
- [ ] Ca tranh lượt cuối chứng minh tổng đã dùng cộng giữ còn hiệu lực không vượt lượt, quỹ và lượng tồn bắt buộc.
- [ ] Bản tiền gắn đúng phiên bản giỏ, từng dòng, người mua và mã; xem trước không được hiểu là đã giữ quyền.
- [ ] Cùng ý định và nội dung trả cùng giao dịch; nội dung hoặc chủ thể khác bị xung đột; không giữ hàng, thu tiền hoặc dùng lượt lần hai.
- [ ] Phiên thua được giải thích rõ và cần xác nhận phương án giá mới; không tự bỏ mã để thu cao hơn.
- [ ] Hạn giữ có ranh giới rõ; làm mới/gửi lại không gia hạn; hết hạn cũ không giải phóng quyền của đơn mới.
- [ ] Sửa đơn chờ tiền kiểm phần quyền tăng thêm và bảo toàn bản cũ khi thất bại theo chính sách; không giải phóng rồi hứa cấp lại vô điều kiện.
- [ ] Tiền chưa rõ kết quả và tiền đến muộn có trạng thái, tham chiếu và đường đối soát riêng; không tự phục hồi đơn hết quyền.
- [ ] Hoàn một phần đối chiếu được tiền đã thu = hoàn thành công + thực trả phần giữ trong ca không phí/thu thêm; dùng phân bổ lịch sử và chống hoàn lặp.
- [ ] Đổi tài khoản hoặc hợp nhất giỏ không chuyển quyền giữ và quyền xem giao dịch ngoài chính sách; các ca kiểm thử không làm lộ dữ liệu khách khác.

## Kết luận

Khi hoàn thành phân tích, gói bàn giao cần có hợp đồng chủ thể/giới hạn, vòng đời quyền giữ, bảng tiền từng dòng, quy tắc hết hạn/khôi phục và bộ ca chứng minh cả gửi lại lẫn hai lần mua độc lập. Mục tiêu không phải làm cho hai phiên luôn hiện cùng một nhãn ngay lập tức. Mục tiêu là mọi phiên cuối cùng cùng phản ánh một tập cam kết không vượt quyền, còn tiền của khách luôn được truy tới đúng giao dịch và phần hàng.

## Tài liệu tham khảo

Các nguồn dưới đây giúp đối chiếu khái niệm và hành vi sản phẩm cụ thể. Các con số, mốc giờ, chính sách giữ/hoàn và giới hạn dùng chung trong sản phẩm mẫu là hợp đồng giả định của bài học, không phải mặc định bắt buộc của Shopify hoặc Stripe.

1. [Shopify Help Center – Discount codes FAQ](https://help.shopify.com/en/manual/discounts/discounts-faq): Tra cứu giới hạn tổng/theo khách và trường hợp checkout chưa hoàn tất vẫn giữ mã trong giới hạn sử dụng.
2. [Shopify Help Center – Discount codes](https://help.shopify.com/en/manual/discounts/discount-methods/discount-codes): Tra cứu cấu hình ngày hiệu lực, ngưỡng, phạm vi hàng và giới hạn theo một discount; dùng để phân biệt với chính sách tự thiết kế dùng chung quyền giữa nhiều mã.
3. [Stripe API – Idempotent requests](https://docs.stripe.com/api/idempotent_requests): Tra cứu gửi lại an toàn và kiểm tra tham số khi dùng cùng khóa; phân biệt hành vi API cụ thể với quy tắc trả trạng thái đơn hiện tại ở tầng nghiệp vụ.
4. [Stripe Docs – Refund and cancel payments](https://docs.stripe.com/refunds): Tra cứu hoàn toàn phần/một phần, giới hạn tổng hoàn và trạng thái chờ; làm rõ khác biệt giữa tạo yêu cầu hoàn với tiền hoàn đã thành công.
