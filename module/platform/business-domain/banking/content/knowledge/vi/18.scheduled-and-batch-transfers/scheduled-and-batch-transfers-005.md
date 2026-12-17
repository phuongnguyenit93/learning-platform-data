# Tài khoản không đủ tiền tại kỳ thanh toán

Lệnh chuyển theo lịch hoặc theo lô chỉ được thực hiện khi tài khoản nguồn đáp ứng điều kiện thanh toán tại thời điểm xử lý. Số dư đã có khi khách hàng tạo lịch không bảo đảm tài khoản vẫn đủ tiền ở ngày đến hạn. Trước khi ghi nợ, ngân hàng phải kiểm tra số dư khả dụng, khoản giữ chỗ, phong tỏa, hạn mức được phép sử dụng, phí và các lệnh khác đang cạnh tranh cùng nguồn tiền.

Khi thiếu tiền, ngân hàng phải áp dụng đúng chính sách đã thỏa thuận: từ chối kỳ thanh toán, chờ tiền bổ sung trong một khoảng thời gian, thử lại theo lịch, sử dụng hạn mức thấu chi nếu được phép hoặc xử lý một phần nếu sản phẩm có quy định rõ. Không mặc định được ghi nợ một phần, không tự tạo khoản vay và không tiếp tục thử vô hạn. Khách hàng cần biết kỳ nào chưa thanh toán, số tiền còn thiếu, thời điểm thử lại và cách xử lý nếu hết thời hạn.

## 1. Phân biệt số dư sổ và số dư khả dụng tại kỳ thanh toán

Số dư sổ là số tiền đã được ghi nhận trên tài khoản. Số dư khả dụng là số tiền có thể dùng cho giao dịch mới sau khi tính các khoản phong tỏa, giữ chỗ, giao dịch đã được chấp nhận và hạn mức được phép sử dụng.

Một cách tính tham khảo:

**Số dư khả dụng = Số dư sổ − Khoản phong tỏa − Khoản giữ chỗ − Khoản ghi nợ đang chờ được tính vào khả năng sử dụng + Hạn mức được phép sử dụng.**

Ngân hàng phải xác định chính xác khoản nào đã bị trừ khỏi số dư khả dụng để tránh tính hai lần. Hạn mức thấu chi chỉ được cộng khi hợp đồng cho phép sử dụng cho loại giao dịch đang xét và còn hạn mức.

Ví dụ, tại thời điểm xử lý lệnh định kỳ:

| Thành phần | Số tiền |
|---|---:|
| Số dư sổ | 8.000.000 đồng |
| Khoản phong tỏa | 1.000.000 đồng |
| Khoản giữ cho giao dịch thẻ | 2.000.000 đồng |
| Hạn mức thấu chi được phép dùng | 0 đồng |
| Số dư khả dụng | 5.000.000 đồng |

Nếu lệnh chuyển theo lịch cần 5.002.000 đồng gồm 5.000.000 đồng tiền chuyển và 2.000 đồng phí, tài khoản thiếu 2.000 đồng. Không được kết luận đủ tiền chỉ vì số dư sổ lớn hơn số tiền chuyển.

### 1.1. Số tiền cần có để thực hiện lệnh

Trước khi xử lý, ngân hàng phải xác định tổng nghĩa vụ ghi nợ từ tài khoản nguồn:

- Số tiền chuyển.
- Phí chuyển tiền và thuế trên phí nếu có.
- Khoản quy đổi ngoại tệ hoặc phí liên quan theo điều kiện sản phẩm.
- Khoản thu khác được phép thu cùng giao dịch.
- Số dư tối thiểu phải duy trì nếu sản phẩm quy định.

Nếu phí do người nhận chịu hoặc được trừ khỏi số tiền nhận, cách tính khác với trường hợp phí thu riêng từ tài khoản nguồn. Màn hình xác nhận lệnh và hồ sơ lịch phải lưu cách thu phí để tác vụ ngày đến hạn không tự thay đổi số tiền cần có.

## 2. Xác định thời điểm kiểm tra tiền

Lệnh theo lịch có thể được tạo trước ngày thực hiện nhiều ngày hoặc nhiều tháng. Ngân hàng cần quy định thời điểm kiểm tra số dư và thời điểm ghi nợ.

| Mốc | Nội dung kiểm tra |
|---|---|
| Khi tạo lịch | Kiểm tra tài khoản có thể đăng ký lệnh, quyền khởi tạo, thông tin người nhận và hạn mức đăng ký nếu có. Không coi đây là xác nhận đủ tiền cho mọi kỳ sau. |
| Trước ngày thực hiện | Có thể kiểm tra sơ bộ trạng thái tài khoản, lịch nghỉ và hạn mức; kết quả chỉ mang tính dự báo nếu số dư chưa được giữ. |
| Tại thời điểm chạy kỳ | Kiểm tra lại số dư khả dụng, trạng thái tài khoản, quyền, phong tỏa, hạn mức, phí và điều kiện người nhận. |
| Trước khi ghi nợ | Xác nhận tiền đã được giữ hoặc vẫn đủ khả dụng; áp dụng kiểm soát chống ghi nợ trùng. |
| Sau khi ghi nợ | Đối chiếu bút toán nguồn, trạng thái thanh toán và kết quả ghi có/hoàn trả. |

Nếu ngân hàng không giữ tiền trước ngày thực hiện, khách hàng có thể sử dụng số tiền đó cho giao dịch khác. Vì vậy, thông báo khi tạo lịch phải nói rõ ngân hàng sẽ kiểm tra lại số dư tại kỳ thanh toán và lệnh có thể thất bại nếu thiếu tiền.

Nếu sản phẩm có cơ chế giữ tiền trước, phải công bố thời điểm bắt đầu giữ, số tiền giữ, thời hạn giữ và điều kiện giải phóng. Không giữ toàn bộ số tiền từ lúc đăng ký lịch kéo dài nhiều tháng nếu khách hàng chưa chấp thuận và sản phẩm không quy định.

## 3. Phân loại nguyên nhân thiếu tiền

Không phải mọi trường hợp số dư khả dụng thấp hơn số tiền lệnh đều là khách hàng không nộp đủ tiền. Ngân hàng cần xác định nguyên nhân để chọn cách xử lý và thông báo đúng.

| Nguyên nhân | Ví dụ | Hướng xử lý |
|---|---|---|
| Số dư sổ thực sự không đủ | Khách hàng có 3 triệu đồng, lệnh cần 5 triệu đồng. | Từ chối/chờ/thử lại theo chính sách; thông báo số tiền thiếu. |
| Có khoản phong tỏa | Có 2 triệu đồng bị phong tỏa nên không thể sử dụng. | Tính theo số dư khả dụng; không tự gỡ phong tỏa. |
| Có giao dịch giữ chỗ | Giao dịch thẻ hoặc lệnh chuyển khác đã giữ tiền. | Tính khoản giữ; không sử dụng trùng cùng một phần số dư. |
| Có lệnh ghi nợ khác cùng thời điểm | Thu nợ, phí hoặc lệnh theo lịch khác chạy đồng thời. | Áp dụng thứ tự ưu tiên/giữ tiền đã công bố; không để các lệnh cùng sử dụng một số dư. |
| Vượt hạn mức | Số dư cộng thấu chi vẫn không đủ hoặc hạn mức đã dùng hết. | Từ chối hoặc chờ theo chính sách; không tự cấp tăng hạn mức. |
| Tài khoản bị hạn chế | Chặn ghi nợ, tài khoản đóng hoặc tạm khóa. | Xử lý theo trạng thái tài khoản; không chỉ dựa trên số dư. |
| Phí làm tổng ghi nợ vượt tiền | Tiền chuyển vừa đủ nhưng thiếu phí. | Thông báo số tiền cần có gồm phí; không tự giảm tiền chuyển trừ khi sản phẩm cho phép. |
| Khác đồng tiền | Số dư quy đổi không đủ do tỷ giá hoặc phí thay đổi. | Dùng tỷ giá/chi phí được chấp thuận; yêu cầu xác nhận lại nếu điều kiện đã hết hiệu lực. |

Trạng thái “không đủ tiền” cần có nguyên nhân và thời điểm kiểm tra. Nếu nguyên nhân là tài khoản bị phong tỏa hoặc hạn chế, không nên thông báo đơn giản rằng khách hàng cần nộp thêm tiền vì việc nộp thêm có thể không làm lệnh được phép thực hiện.

## 4. Chính sách xử lý khi thiếu tiền

Ngân hàng cần lựa chọn và công bố chính sách theo từng sản phẩm lệnh theo lịch. Có thể áp dụng một trong các cách hoặc kết hợp có điều kiện.

| Chính sách | Cách xử lý | Điều kiện phải công bố |
|---|---|---|
| Từ chối kỳ thanh toán | Kỳ hiện tại thất bại; lịch kỳ sau vẫn tiếp tục hoặc bị dừng theo lựa chọn. | Có tiếp tục lịch hay không, cách khách hàng tạo lại lệnh và phí nếu có. |
| Chờ tiền bổ sung | Đánh dấu kỳ đang chờ và kiểm tra lại trong một cửa sổ thời gian. | Thời hạn chờ, số lần kiểm tra, thời điểm thử và cách hủy. |
| Thử lại theo lịch cố định | Tự động thử lại một số lần tại các mốc đã quy định. | Số lần, khoảng cách, thời hạn cuối và thông báo. |
| Thử lại khi có tiền vào | Chờ sự kiện ghi có rồi kiểm tra lại trong thời hạn cho phép. | Loại tiền vào được tính, thời gian chờ và cách tránh chạy lặp. |
| Dùng thấu chi | Sử dụng phần hạn mức đã cấp và còn hiệu lực. | Hợp đồng, hạn mức còn lại, lãi/phí thấu chi và loại giao dịch được phép. |
| Thanh toán một phần | Ghi nợ số tiền có thể thanh toán nếu sản phẩm/đối tác cho phép. | Số tiền tối thiểu, cách tính phần còn lại, số lần thu và cách đối soát. |
| Dừng lịch | Dừng kỳ hiện tại và các kỳ sau theo điều kiện. | Phạm vi dừng, cách kích hoạt lại và thông báo cho khách hàng. |

Không có một chính sách đúng cho mọi loại lệnh. Lệnh chuyển định kỳ tiền thuê nhà, lệnh trả nợ khoản vay, lệnh nộp tiền vào tài khoản tiết kiệm và dòng thanh toán trong file doanh nghiệp có thể có cách xử lý khác nhau. Quy tắc phải gắn với điều khoản sản phẩm và thỏa thuận với khách hàng.

### 4.1. Từ chối kỳ hiện tại nhưng giữ lịch cho kỳ sau

Nếu chính sách quy định thiếu tiền chỉ làm thất bại kỳ hiện tại, ngân hàng phải đóng đúng kỳ đó và giữ nguyên lịch các kỳ tương lai. Không tự xóa toàn bộ lịch sau một lần thiếu tiền nếu khách hàng chưa chọn dừng.

Ví dụ, lịch chuyển 5.000.000 đồng vào ngày 5 hằng tháng. Kỳ tháng 4 thiếu tiền và bị từ chối. Kỳ tháng 5 vẫn đến hạn theo lịch nếu lịch còn hiệu lực. Không tự động cộng 5.000.000 đồng tháng 4 vào lệnh tháng 5 trừ khi khách hàng đã chọn cơ chế cộng dồn.

### 4.2. Chờ tiền bổ sung và thử lại

Nếu sản phẩm cho phép chờ tiền bổ sung, hồ sơ kỳ thanh toán phải ghi rõ ngày bắt đầu chờ, ngày hết hạn, số tiền còn thiếu, các lần thử và trạng thái mỗi lần thử. Khi tiền vào tài khoản, hệ thống chỉ được thử lại nếu kỳ đó vẫn còn hiệu lực và chưa có lệnh thanh toán thành công.

Không để mỗi giao dịch ghi có đều tạo một lệnh thanh toán mới. Sự kiện tiền vào chỉ kích hoạt kiểm tra lại kỳ gốc; mã kỳ và mã giao dịch thanh toán không thay đổi.

### 4.3. Dùng thấu chi

Ngân hàng chỉ được sử dụng thấu chi khi khách hàng đã có hạn mức hợp lệ, hạn mức còn lại đủ và loại giao dịch được phép sử dụng. Cần tính cả lãi, phí và các giao dịch đã dùng hạn mức.

Ví dụ tài khoản có số dư khả dụng 3.000.000 đồng và hạn mức thấu chi còn được phép sử dụng 3.000.000 đồng. Lệnh cần ghi nợ 5.002.000 đồng có thể thực hiện nếu hợp đồng cho phép dùng thấu chi cho lệnh này và không có hạn chế khác. Sau ghi nợ, tài khoản sử dụng 2.002.000 đồng hạn mức; nghĩa vụ lãi thấu chi được tính theo hợp đồng.

Không tự động biến phần thiếu thành khoản vay mới hoặc sử dụng hạn mức của một sản phẩm khác nếu chưa có thỏa thuận.

### 4.4. Thanh toán một phần

Chỉ thanh toán một phần khi hợp đồng lệnh, sản phẩm hoặc thỏa thuận với bên thụ hưởng cho phép. Một số khoản thanh toán như tiền thuê, hóa đơn hoặc nghĩa vụ định kỳ yêu cầu đủ toàn bộ số tiền; ghi nợ một phần có thể không làm nghĩa vụ được xem là hoàn tất.

Nếu được phép thanh toán một phần, cần xác định:
- Số tiền tối thiểu mỗi lần thanh toán.
- Phần đã thanh toán và phần còn thiếu.
- Phí tính theo lần hay theo tổng nghĩa vụ.
- Phần còn lại có được thử lại không.
- Khi nào kỳ được coi là hoàn tất.
- Bên nhận có chấp nhận nhiều lần ghi có cho một kỳ không.

Không mặc định chia một lệnh 10.000.000 đồng thành hai lệnh 5.000.000 đồng. Việc chia nhỏ có thể làm thay đổi phí, nghĩa vụ, ngày thanh toán và trạng thái đối với bên nhận.

## 5. Số tiền thiếu và ví dụ tính toán

Giả sử khách hàng có lịch chuyển 5.000.000 đồng vào ngày 10. Phí thu riêng từ tài khoản nguồn là 2.000 đồng. Tại thời điểm xử lý, số dư sổ là 4.500.000 đồng, khoản giữ chỗ khác là 500.000 đồng và không có hạn mức thấu chi.

| Thành phần | Số tiền |
|---|---:|
| Số dư sổ | 4.500.000 đồng |
| Khoản giữ chỗ khác | 500.000 đồng |
| Số dư khả dụng | 4.000.000 đồng |
| Tiền chuyển cần có | 5.000.000 đồng |
| Phí cần có | 2.000 đồng |
| Tổng cần ghi nợ | 5.002.000 đồng |
| Số tiền thiếu | 1.002.000 đồng |

Nếu chính sách là từ chối khi thiếu tiền, ngân hàng không ghi nợ 4.000.000 đồng và không gửi một phần tiền sang người nhận. Kỳ thanh toán được đánh dấu thiếu tiền; số dư tài khoản không thay đổi bởi lệnh này.

Nếu chính sách cho phép chờ bổ sung trong ngày đến 17:00 và khách hàng nhận thêm 1.500.000 đồng lúc 14:00, ngân hàng kiểm tra lại số dư khả dụng. Nếu khoản giữ chỗ 500.000 đồng vẫn tồn tại, số dư khả dụng sau ghi có là 5.500.000 đồng. Lệnh có thể được thực hiện nếu vẫn trong thời hạn, hạn mức và điều kiện khác còn hợp lệ. Số tiền ghi nợ là 5.002.000 đồng; số dư khả dụng còn lại sau ghi nợ là 498.000 đồng, giả định không có giao dịch khác.

Nếu tiền bổ sung chỉ đến sau 17:00, lệnh xử lý theo chính sách hết cửa sổ chờ: thất bại kỳ hiện tại, chuyển sang ngày sau nếu được công bố hoặc yêu cầu khách hàng tạo lệnh mới. Không tự ý ghi nợ ngày hôm sau nếu lệnh đã hết hạn.

### 5.1. Bút toán và biến động số dư theo kết quả kỳ thanh toán

Giả sử lệnh cần chuyển 5.000.000 đồng và thu phí riêng 2.000 đồng từ tài khoản nguồn.

**Kỳ bị từ chối do thiếu tiền:** nếu số dư khả dụng không đủ và chính sách không cho phép thanh toán một phần, ngân hàng không ghi nợ 5.000.000 đồng hoặc 2.000 đồng phí nếu phí chỉ phát sinh khi giao dịch thành công. Số dư sổ và số dư khả dụng không đổi do lệnh này. Hồ sơ kỳ được cập nhật trạng thái thiếu tiền và lưu số tiền còn thiếu.

**Kỳ được giữ tiền để thử lại:** nếu ngân hàng giữ 5.002.000 đồng trong thời gian chờ, số dư sổ không đổi nhưng số dư khả dụng giảm 5.002.000 đồng. Việc giữ được theo dõi trong sổ phụ giữ chỗ/hạn chế; không ghi nợ nghĩa vụ tiền gửi khách hàng như thể tiền đã chuyển đi. Nếu kỳ hết hạn hoặc bị hủy, giải phóng khoản giữ và số dư khả dụng tăng lại tương ứng.

**Kỳ thanh toán thành công:** khi ghi sổ lệnh chuyển:

| Bút toán minh họa | Nợ | Có |
|---|---:|---:|
| Ghi nợ tiền gửi khách hàng | Tiền gửi khách hàng: 5.000.000 đồng | |
| Ghi nhận khoản phải trả/đối ứng thanh toán | | Phải trả hệ thống thanh toán/ngân hàng nhận: 5.000.000 đồng |
| Thu phí riêng | Tiền gửi khách hàng: 2.000 đồng | |
| Ghi nhận phí | | Doanh thu phí: 2.000 đồng |

Tên tài khoản đối ứng và thời điểm ghi nhận thực tế phụ thuộc tuyến thanh toán và sơ đồ kế toán của ngân hàng. Nếu có thuế trên phí, ghi nhận riêng khoản thuế phải nộp theo quy định. Nếu trước đó đã giữ 5.002.000 đồng, khi ghi nợ phải chuyển khoản giữ thành bút toán một lần, không giảm số dư khả dụng thêm lần thứ hai.

**Kỳ được phép thanh toán một phần:** nếu thỏa thuận cho phép ghi nợ 2.000.000 đồng trong khi nghĩa vụ là 5.000.000 đồng, ngân hàng ghi nhận 2.000.000 đồng đã thanh toán và theo dõi 3.000.000 đồng còn lại. Chỉ đóng kỳ khi phần còn lại được xử lý theo điều khoản; không đánh dấu đã thanh toán đủ.

**Kỳ đã ghi nợ nhưng bị trả lại:** khi nhận được tiền hoàn, ngân hàng ghi nhận tiền thực nhận và lập bút toán hoàn có liên kết với mã giao dịch gốc. Không xóa bút toán ghi nợ ban đầu. Nếu tiền hoàn về thiếu do phí của tuyến, ghi nhận riêng số thực nhận, khoản phí và phần chênh lệch đang tra soát.

## 6. Thứ tự ưu tiên khi nhiều lệnh cùng cần tiền

Một tài khoản có thể đồng thời có lệnh chuyển định kỳ, lệnh trả nợ, phí dịch vụ, lệnh theo lô và giao dịch thanh toán khác. Nếu tổng nghĩa vụ vượt số dư khả dụng, ngân hàng cần có quy tắc ưu tiên được công bố trong hợp đồng/chính sách và phù hợp quy định áp dụng.

Các yếu tố có thể được dùng để xác định thứ tự:
- Nghĩa vụ pháp lý hoặc lệnh có thẩm quyền.
- Thỏa thuận sản phẩm và quyền ưu tiên đã được khách hàng chấp thuận.
- Thời điểm lệnh được chấp nhận hoặc khoản tiền được giữ.
- Mức độ ưu tiên của loại giao dịch theo quy định.
- Cơ chế phân bổ khi nhiều lệnh cùng thời điểm.
- Quy tắc xử lý giao dịch thiết yếu hoặc nghĩa vụ trả nợ nếu hợp đồng quy định.

Không tự chọn lệnh nào được thanh toán chỉ vì lệnh đó có số tiền nhỏ hơn hoặc đến từ một kênh thuận tiện hơn. Không thay đổi thứ tự giữa các lần chạy lại nếu không có căn cứ, vì điều đó có thể làm một lệnh đã chờ lâu bị bỏ qua.

Ví dụ tài khoản có 6.000.000 đồng khả dụng và ba lệnh cùng ngày:
- Lệnh A chuyển 4.000.000 đồng.
- Lệnh B trả nợ 3.000.000 đồng.
- Lệnh C thanh toán hóa đơn 2.000.000 đồng.

Tổng nghĩa vụ là 9.000.000 đồng. Nếu chính sách quy định B được ưu tiên trước, A đứng thứ hai và C đứng thứ ba, ngân hàng phải xử lý B 3.000.000 đồng, sau đó A chỉ có thể thực hiện nếu còn đủ tiền theo quy tắc giữ/kiểm tra. Nếu A cần đủ 4.000.000 đồng mà số còn lại chỉ 3.000.000 đồng, A bị xử lý theo chính sách thiếu tiền; không tự thanh toán một phần nếu không được phép. C cũng được xử lý theo kết quả và chính sách của nó.

## 7. Nhiều lệnh cùng thời điểm và giữ tiền

Khi nhiều lệnh cùng sử dụng một tài khoản, ngân hàng cần tránh tình trạng từng lệnh đọc cùng một số dư khả dụng rồi tất cả đều được chấp nhận. Số tiền đã giữ cho lệnh được chấp nhận phải được tính vào số dư còn lại cho lệnh sau.

Ví dụ tài khoản có 10.000.000 đồng khả dụng. Hai lệnh định kỳ cùng chạy: A cần 7.000.000 đồng, B cần 5.000.000 đồng. Nếu cả hai cùng kiểm tra trên số dư ban đầu mà không giữ tiền, tổng 12.000.000 đồng có thể được chấp nhận dù tài khoản chỉ có 10.000.000 đồng.

Ngân hàng phải áp dụng quy tắc xử lý tuần tự hoặc giữ tiền theo thứ tự đã công bố. Nếu A được chấp nhận và giữ 7.000.000 đồng, số dư còn khả dụng cho B là 3.000.000 đồng; B không được ghi nợ 5.000.000 đồng nếu không có hạn mức hoặc chính sách khác cho phép.

Khoản giữ phải liên kết với đúng kỳ thanh toán. Nếu lệnh bị hủy hoặc hết thời hạn, ngân hàng giải phóng đúng khoản giữ của kỳ đó. Khi ghi nợ thành công, khoản giữ được chuyển thành bút toán ghi nợ một lần, không vừa giữ tiền vừa trừ thêm lần nữa.

## 8. Lệnh theo lịch và lệnh theo lô khi thiếu tiền

Lệnh định kỳ và lệnh theo lô có cách xác định phạm vi thất bại khác nhau.

### 8.1. Lệnh định kỳ

Mỗi kỳ thực hiện là một nghĩa vụ riêng của lịch. Nếu kỳ tháng này thiếu tiền, ngân hàng phải xác định lịch tiếp tục, tạm dừng hay chấm dứt theo thỏa thuận. Không để kỳ thất bại tự biến thành khoản nợ mới nếu sản phẩm không có cơ chế đó.

Thông tin cần lưu cho mỗi kỳ:
- Mã lịch gốc và mã kỳ thực hiện.
- Ngày đến hạn, ngày chạy và cửa sổ thử lại.
- Số tiền, đồng tiền, phí và tổng cần có.
- Số dư khả dụng tại mỗi lần thử.
- Kết quả thử, nguyên nhân thiếu và số tiền còn thiếu.
- Trạng thái kỳ: chờ tiền, thành công, thất bại, hết hạn, hủy hoặc đang tra soát.
- Ảnh hưởng tới các kỳ sau theo chính sách.

### 8.2. Lệnh theo lô

File thanh toán có thể có nhiều dòng và một tài khoản nguồn tổng hoặc nhiều tài khoản nguồn. Khi thiếu tiền, ngân hàng cần xác định lô được xử lý theo cơ chế nào:

| Cơ chế | Kết quả khi thiếu tiền |
|---|---|
| Toàn bộ lô hoặc không lô nào | Nếu tổng số tiền và phí không đủ, không ghi nợ dòng nào; trả trạng thái lô thất bại/chờ. |
| Xử lý từng dòng độc lập | Dòng đủ tiền và đủ điều kiện có thể thành công; dòng thiếu tiền thất bại hoặc chờ. |
| Ưu tiên theo thứ tự dòng | Xử lý lần lượt theo thứ tự đã thỏa thuận cho đến khi không đủ tiền; các dòng sau có trạng thái thiếu tiền. |
| Nhóm theo tài khoản nguồn | Mỗi tài khoản được kiểm tra và phân bổ riêng; thiếu tiền ở một tài khoản không nhất thiết làm hỏng nhóm khác. |

Cần công bố cách xử lý phí theo dòng hay theo lô, cách hoàn/giải phóng tiền và liệu dòng thất bại có được tự động thử lại không. Không báo toàn bộ lô thành công nếu chỉ một số dòng đã được ghi sổ.

Ví dụ file có ba dòng 2.000.000, 3.000.000 và 4.000.000 đồng từ cùng tài khoản, số dư khả dụng 6.000.000 đồng. Nếu xử lý từng dòng theo thứ tự và không cho phép thanh toán một phần, hai dòng đầu có thể được thực hiện, dòng thứ ba thất bại do thiếu tiền. Nếu lô được quy định toàn bộ hoặc không lô nào, cả ba dòng phải ở trạng thái chưa thực hiện. Không tự chọn cơ chế khi hợp đồng chưa quy định.

## 9. Ngày nghỉ, thời điểm chạy và cửa sổ thử lại

Nếu ngày đến hạn rơi vào ngày nghỉ, ngân hàng cần áp dụng quy tắc lịch đã công bố: chạy trước, chạy vào ngày nghỉ qua tuyến hỗ trợ hay chuyển sang ngày làm việc tiếp theo. Thời điểm kiểm tra tiền phải tương ứng với ngày chạy thực tế.

Khi có cửa sổ thử lại, cần xác định:
- Bắt đầu thử lại từ thời điểm nào sau lần thiếu đầu tiên.
- Thử lại theo giờ cố định hay khi có tiền vào.
- Số lần tối đa và khoảng cách giữa các lần.
- Giờ cut-off cuối cùng trong ngày.
- Cách xử lý ngày nghỉ và múi giờ.
- Thời điểm kỳ chuyển từ chờ sang hết hạn/thất bại.
- Thông báo cho khách hàng trước và sau lần thử.
- Quy tắc có tiếp tục lịch ở kỳ sau hay không.

Ví dụ lịch đến hạn ngày Chủ nhật, chính sách quy định chuyển sang ngày làm việc tiếp theo và thử một lần lúc 09:00 thứ Hai. Ngân hàng phải kiểm tra số dư vào thời điểm chạy thứ Hai, không lấy số dư cuối ngày thứ Sáu làm căn cứ. Nếu khách hàng đã dùng tiền vào cuối tuần, lệnh có thể thiếu tiền tại thời điểm thực hiện.

Nếu sản phẩm quy định thử lại lúc 09:00, 13:00 và 16:00, mỗi lần thử phải thuộc cùng một kỳ thanh toán và dùng cùng mã kỳ. Không tạo ba kỳ mới hoặc ba lệnh ghi nợ độc lập.

## 10. Phí, tỷ giá và số tiền cần có khi thử lại

Nếu lệnh được thử lại, ngân hàng phải xác định phí và tỷ giá được chốt ở thời điểm nào. Không thu phí nhiều lần chỉ vì có nhiều lần kiểm tra thiếu tiền, trừ khi biểu phí quy định rõ phí thử lại và khách hàng đã được thông báo.

Với lệnh cùng đồng tiền, số tiền chuyển thường không đổi; phí có thể được chốt khi chấp nhận hoặc khi thực hiện theo điều khoản. Với lệnh ngoại tệ, tỷ giá có thể hết hiệu lực trước lần thử lại. Nếu phải báo tỷ giá mới, khách hàng cần chấp thuận khi điều kiện dịch vụ yêu cầu.

Ví dụ lệnh chuyển 100 USD, tài khoản nguồn VND. Tại lần thử đầu, ngân hàng báo tổng số tiền quy đổi và phí là 2.502.000 đồng nhưng tài khoản chỉ có 2.400.000 đồng khả dụng. Lần thử sau, tỷ giá thay đổi làm tổng cần có thành 2.510.000 đồng. Nếu khách hàng chưa chấp thuận cơ chế tự động dùng tỷ giá tại ngày xử lý, ngân hàng phải yêu cầu xác nhận lại hoặc xử lý theo lựa chọn đã công bố; không âm thầm ghi nợ số tiền mới.

## 11. Quyền phê duyệt và thay đổi lệnh trong thời gian chờ

Lệnh có thể được tạo và phê duyệt trước ngày đến hạn. Nếu thiếu tiền, ngân hàng cần xác định phê duyệt cũ còn hiệu lực đến khi nào và trường thông tin nào được phép thay đổi trong thời gian chờ.

Các thay đổi cần được xem xét riêng:
- Tăng/giảm số tiền.
- Thay đổi tài khoản nguồn.
- Thay đổi tài khoản hoặc người thụ hưởng.
- Thay đổi đồng tiền.
- Thay đổi ngày thực hiện.
- Thay đổi phí hoặc lựa chọn tuyến.
- Thay đổi người lập/người duyệt hoặc quyền ủy quyền.

Nếu thay đổi làm thay đổi nội dung đã ký, phải lấy lại phê duyệt theo quy tắc. Không dùng chữ ký cũ để thực hiện lệnh với số tiền hoặc người nhận khác. Nếu quyền người ký bị thu hồi trước ngày thực hiện, áp dụng quy tắc hiệu lực quyền của sản phẩm và chính sách đã công bố.

Khách hàng có thể chọn nộp thêm tiền, đổi ngày hoặc hủy lịch. Mỗi lựa chọn phải được xác thực và lưu thời điểm hiệu lực. Việc khách hàng nộp tiền vào tài khoản không tự động đồng nghĩa họ yêu cầu thay đổi số tiền lệnh hoặc đồng ý thử lại ngoài cửa sổ đã công bố.

## 12. Hủy, dừng lịch và khôi phục sau khi thiếu tiền

Khi một kỳ thiếu tiền, ngân hàng phải phân biệt dừng kỳ hiện tại với dừng toàn bộ lịch.

| Yêu cầu của khách hàng | Cách xử lý |
|---|---|
| Hủy riêng kỳ hiện tại | Dừng kỳ chưa hoàn tất; giải phóng khoản giữ của kỳ nếu có; giữ các kỳ sau theo thỏa thuận. |
| Tạm dừng toàn bộ lịch | Chặn tạo kỳ mới từ ngày hiệu lực; xử lý riêng kỳ đang chờ. |
| Chấm dứt lịch | Đóng lịch theo quyền; không tự hủy giao dịch đã gửi đi hoặc đã ghi sổ. |
| Đổi ngày thực hiện | Cập nhật từ kỳ áp dụng; kiểm tra lại cut-off, lịch nghỉ và quyền phê duyệt. |
| Đổi tài khoản nguồn | Xác minh chủ sở hữu/quyền sử dụng tài khoản mới; phê duyệt lại nếu cần. |
| Nộp thêm tiền và yêu cầu thử lại | Kiểm tra kỳ gốc còn trong cửa sổ; chạy lại cùng mã kỳ, không tạo nghĩa vụ mới. |
| Khôi phục lịch đã dừng | Xác minh yêu cầu, ngày hiệu lực và kỳ tiếp theo; không tự chạy bù các kỳ đã thất bại nếu không có chỉ thị. |

Nếu kỳ đã ghi nợ nhưng chưa rõ kết quả thanh toán, không cho phép tạo lại kỳ hoặc thay thế bằng lệnh mới cho đến khi tra soát giao dịch gốc. Nếu kỳ thất bại rõ ràng và không có bút toán, khách hàng có thể tạo lệnh mới theo điều kiện sản phẩm.

## 13. Phân biệt gửi lại cùng kỳ với hai kỳ/lệnh độc lập

Một kỳ thanh toán có thể được thử lại do thiếu tiền, timeout hoặc tác vụ xử lý lại. Mọi lần thử của cùng kỳ phải được liên kết với một nghĩa vụ gốc. Ngược lại, hai kỳ khác nhau hoặc hai lệnh khách hàng chủ động tạo riêng là hai nghĩa vụ độc lập, kể cả khi số tiền và người nhận giống nhau.

| Tiêu chí | Thử lại cùng kỳ/lệnh | Hai kỳ hoặc hai lệnh độc lập |
|---|---|---|
| Mã lịch/kỳ | Cùng mã lịch và cùng mã kỳ. | Khác mã kỳ hoặc mã lệnh. |
| Ý định | Tiếp tục thực hiện nghĩa vụ đã tạo. | Hai chỉ thị riêng hoặc hai kỳ đến hạn riêng. |
| Số tiền | Cùng nghĩa vụ gốc, trừ thay đổi được phê duyệt. | Có thể cùng số tiền nhưng mỗi nghĩa vụ được xác định riêng. |
| Phí | Không thu trùng do thử lại, trừ phí thử lại có căn cứ. | Tính theo từng giao dịch theo biểu phí. |
| Ghi nợ | Tối đa một lần thành công cho cùng kỳ; lần thử thất bại không tạo ghi nợ mới. | Mỗi kỳ/lệnh ghi nợ một lần nếu đủ điều kiện. |
| Đối soát | Tất cả lần thử liên kết với mã kỳ gốc. | Đối soát riêng từng mã kỳ/lệnh. |

Ví dụ lịch ngày 5 tháng 6 có mã kỳ SCHED-2026-06, lệnh 5.000.000 đồng thiếu tiền lúc 09:00. Ngân hàng thử lại lúc 13:00 sau khi khách hàng nộp tiền. Đây vẫn là cùng kỳ tháng 6; nếu thành công, chỉ ghi nợ 5.000.000 đồng một lần.

Nếu khách hàng chủ động tạo thêm một lệnh riêng 5.000.000 đồng với mã mới, đó là nghĩa vụ độc lập. Nếu cả lệnh mới và kỳ lịch đều còn hiệu lực và đủ tiền, cả hai có thể được thực hiện; ngân hàng phải kiểm tra tổng số dư và hạn mức. Không được coi hai lệnh là trùng chỉ vì cùng tài khoản, số tiền và người nhận.

## 14. Tải cao, độ trễ và tính đúng số dư

Ngày đầu tháng, ngày trả lương, ngày thu nợ hoặc các đợt chạy file doanh nghiệp có thể tạo lượng lớn lệnh cùng kiểm tra một tài khoản. Khi tải cao, ngân hàng cần giữ chính xác thứ tự phân bổ tiền và trạng thái từng kỳ.

Các chỉ tiêu cần theo dõi:
- Thời gian từ giờ chạy đến khi hoàn tất kiểm tra số dư và hạn mức.
- Thời gian xác định nguyên nhân thiếu tiền.
- Thời gian từ khi tiền bổ sung đến lần thử lại theo chính sách.
- Thời gian ghi nhận giữ tiền, ghi nợ, giải phóng và cập nhật số dư.
- Thời gian trả trạng thái cho từng dòng lệnh theo lô.
- Tỷ lệ xử lý trong ngưỡng ở tải bình thường và tải cao; theo dõi p95/p99 thay vì chỉ thời gian trung bình.

Ngưỡng cụ thể phải theo cam kết dịch vụ của ngân hàng. Ví dụ minh họa để thảo luận: 95% kỳ thanh toán có kết quả kiểm tra số dư trong 2 giây; 99% dòng lệnh theo lô được trả trạng thái trong 10 giây sau khi hoàn tất kiểm tra; sự kiện ghi có bổ sung kích hoạt lần thử lại trong 1 phút nếu còn trong cửa sổ đã công bố. Đây không phải chuẩn chung cho mọi ngân hàng.

Khi tải cao, ngân hàng phải bảo đảm:
- Mỗi kỳ chỉ có một lần ghi nợ thành công.
- Các lần thử lại cùng kỳ không tạo lệnh thanh toán mới.
- Hai kỳ/lệnh độc lập được kiểm tra trên cùng số dư còn lại, không sử dụng trùng tiền.
- Khoản giữ được tính vào số dư khả dụng trước khi nhận lệnh khác.
- Lệnh thiếu tiền không bị ghi nợ một phần ngoài chính sách.
- Trạng thái kỳ, trạng thái lô, bút toán và số dư nhất quán.
- Không để lỗi một dòng lô làm mất trạng thái các dòng còn lại nếu lô được xử lý từng dòng.
- Không chạy lại lệnh đã thành công chỉ vì thông báo phản hồi bị mất.

### 14.1. Xử lý kết quả chưa rõ

Nếu tác vụ đã gửi lệnh thanh toán nhưng không nhận được phản hồi, không được kết luận thiếu tiền hoặc thất bại chỉ từ timeout. Có thể lệnh đã ghi nợ hoặc đã được ngân hàng nhận thanh toán xử lý.

Quy trình:
1. Giữ trạng thái kỳ là đang xử lý/chưa rõ kết quả; lưu mã lịch, mã kỳ, mã giao dịch, số tiền và thời điểm.
2. Tra cứu bút toán ghi nợ, khoản giữ và mã tham chiếu thanh toán của kỳ gốc.
3. Nếu đã ghi nợ và lệnh đã được gửi, không chạy lại như một lệnh mới; tra cứu trạng thái tại tuyến thanh toán.
4. Nếu chưa ghi nợ và chưa gửi, kiểm tra lại số dư theo chính sách; chỉ tiếp tục kỳ gốc nếu còn hiệu lực.
5. Nếu đã ghi nợ nhưng lệnh bị từ chối/trả lại, ghi nhận hoàn tiền hoặc giải phóng theo kết quả thực tế; liên kết với mã kỳ gốc.
6. Nếu chưa xác định được, chuyển tra soát có người phụ trách và thời hạn; không tạo lệnh thay thế.

Đối soát cần liên kết mã lịch, mã kỳ, mã giao dịch, tài khoản nguồn, số tiền, phí, số dư trước/sau, lần thử, mã tham chiếu ngoài và trạng thái cuối. Với lệnh theo lô, cần đối chiếu từng dòng cùng tổng số tiền ghi nợ và tổng phí. Không chỉ so tổng số tiền của cả lô vì có thể che khuất một dòng bị ghi nợ trùng và một dòng khác bị bỏ sót.

## 15. Hồ sơ và dấu vết kiểm toán

Mỗi kỳ thanh toán phải cho phép truy vết vì sao lệnh được thực hiện, chờ, thử lại hoặc thất bại.

| Nhóm dữ liệu | Thông tin cần lưu |
|---|---|
| Lịch gốc | Mã lịch, người tạo, ngày hiệu lực, chu kỳ, ngày thực hiện và trạng thái. |
| Kỳ thanh toán | Mã kỳ duy nhất, ngày đến hạn, số tiền, đồng tiền, người nhận và trạng thái. |
| Tài khoản nguồn | Số dư sổ/khả dụng tại từng lần thử, khoản giữ, phong tỏa và hạn mức. |
| Phí/tỷ giá | Biểu phí, số phí, thuế trên phí nếu có, tỷ giá và thời điểm chốt. |
| Chính sách thiếu tiền | Từ chối/chờ/thử lại/thấu chi/thanh toán một phần; số lần và cửa sổ thử. |
| Lần thử | Thời điểm, mã lần thử, kết quả kiểm tra, số tiền thiếu và lý do. |
| Phê duyệt | Người lập, người duyệt, quyền/ủy quyền, thời điểm và nội dung được phê duyệt. |
| Bút toán | Mã giữ tiền, mã ghi nợ, mã ghi có/đối ứng, mã phí và mã đảo/hoàn. |
| Thông báo | Nội dung, kênh, thời điểm gửi và kết quả gửi. |
| Đối soát | Kết quả từng dòng, mã tham chiếu ngoài, chênh lệch và người xử lý. |

Lịch sử lần thử phải được giữ lại ngay cả khi kỳ cuối cùng thành công. Nếu kỳ tháng 6 thiếu tiền hai lần rồi thành công lần thứ ba, hồ sơ phải thể hiện cả ba lần kiểm tra và một lần ghi nợ thành công.

## 16. Tiêu chí nghiệm thu nghiệp vụ

| Tình huống kiểm thử | Điều kiện và thao tác | Kết quả phải đạt |
|---|---|---|
| Đủ tiền tại kỳ thanh toán | Số dư khả dụng đủ tiền chuyển và phí. | Ghi nợ đúng số tiền, ghi nhận phí đúng một lần và cập nhật trạng thái thành công. |
| Thiếu tiền thực sự | Số dư khả dụng thấp hơn tổng cần ghi nợ. | Áp dụng đúng chính sách thiếu tiền; không ghi nợ vượt số dư/hạn mức. |
| Số dư sổ đủ nhưng khả dụng thiếu | Có phong tỏa/giữ chỗ làm giảm số dư sử dụng. | Từ chối/chờ theo số dư khả dụng; không lấy số dư sổ làm căn cứ duy nhất. |
| Thiếu đúng bằng phí | Tiền chuyển đủ nhưng thiếu phí cần thu riêng. | Không ghi nợ nếu chính sách yêu cầu đủ tổng tiền; thông báo số tiền cần bổ sung. |
| Tài khoản bị phong tỏa | Có hạn chế ghi nợ tại thời điểm chạy. | Chặn theo phạm vi; không tự gỡ phong tỏa hoặc thông báo sai là chỉ thiếu tiền. |
| Tài khoản có thấu chi | Hạn mức còn hiệu lực và cho phép dùng cho giao dịch. | Chỉ dùng phần hạn mức được phép; cập nhật số đã sử dụng và nghĩa vụ lãi/phí. |
| Thử lại trong cửa sổ | Lần đầu thiếu tiền, khách hàng nộp thêm trước hạn. | Thử lại cùng mã kỳ; chỉ một lần ghi nợ thành công. |
| Tiền vào sau khi hết cửa sổ | Khách hàng nộp tiền sau thời hạn thử lại. | Không tự chạy kỳ đã hết hạn; xử lý theo chính sách và thông báo. |
| Từ chối kỳ hiện tại | Chính sách quy định thất bại kỳ nhưng giữ lịch sau. | Kỳ hiện tại đóng đúng trạng thái; kỳ tương lai vẫn giữ nguyên lịch. |
| Dừng toàn bộ lịch | Khách hàng yêu cầu chấm dứt lịch hợp lệ. | Không tạo kỳ mới sau ngày hiệu lực; xử lý riêng kỳ đã gửi/đang chờ. |
| Không cho phép thanh toán một phần | Số dư chỉ đủ một phần nghĩa vụ. | Không ghi nợ một phần; kỳ ở trạng thái thiếu tiền/thất bại theo chính sách. |
| Cho phép thanh toán một phần | Sản phẩm quy định mức tối thiểu và cách xử lý phần còn lại. | Ghi nhận phần đã trả, phần còn thiếu và phí đúng; không coi kỳ hoàn tất trước điều kiện. |
| Nhiều lệnh cùng tài khoản | Hai lệnh đồng thời có tổng lớn hơn số dư khả dụng. | Áp dụng thứ tự/giữ tiền đã công bố; không chấp nhận vượt số dư. |
| Ưu tiên lệnh | Nhiều nghĩa vụ cùng ngày, có thứ tự ưu tiên trong hợp đồng. | Xử lý đúng thứ tự; các lệnh sau phản ánh số dư còn lại. |
| Lịch rơi vào ngày nghỉ | Chính sách chuyển ngày xử lý sang ngày làm việc kế tiếp. | Kiểm tra số dư tại thời điểm chạy thực tế; không dùng số dư ngày trước. |
| Lệnh theo lô xử lý từng dòng | Một số dòng đủ tiền, một số dòng thiếu. | Trả trạng thái từng dòng; chỉ ghi nợ dòng thành công; tổng tiền khớp chi tiết. |
| Lô toàn bộ hoặc không lô nào | Tổng số tiền lô vượt số dư khả dụng. | Không ghi nợ dòng nào; trả trạng thái toàn lô theo chính sách. |
| Lệnh theo lô nhiều tài khoản | Một tài khoản thiếu tiền, tài khoản khác đủ. | Áp dụng độc lập theo nhóm nguồn nếu chính sách quy định; không làm sai trạng thái nhóm khác. |
| Phí khi thử lại | Một kỳ có nhiều lần thử. | Không thu phí trùng; chỉ thu phí thử lại nếu có căn cứ và đã công bố. |
| Tỷ giá thay đổi khi thử lại | Báo giá cũ hết hiệu lực trước lần thử. | Xin chấp thuận tỷ giá mới nếu cần; không tự thay đổi số tiền ghi nợ. |
| Quyền phê duyệt bị thu hồi | Người ký bị thu hồi quyền trước ngày xử lý. | Áp dụng quy tắc hiệu lực quyền; yêu cầu phê duyệt lại nếu cần. |
| Gửi lại cùng kỳ sau timeout | Cùng mã kỳ được tác vụ chạy lại. | Tra cứu kết quả gốc; không tạo lần ghi nợ hoặc lệnh thanh toán thứ hai. |
| Hai kỳ độc lập cùng số tiền | Hai kỳ hoặc hai lệnh riêng cùng trừ một tài khoản. | Kiểm tra tổng nghĩa vụ trên số dư chung; nếu đủ điều kiện, mỗi kỳ ghi nợ đúng một lần. |
| Timeout sau khi ghi nợ | Đã ghi nợ nhưng không nhận phản hồi thanh toán. | Giữ trạng thái chưa rõ; tra cứu mã gốc; không chạy lại như lệnh mới. |
| Hoàn trả sau thất bại | Tuyến thanh toán trả lại khoản đã ghi nợ. | Ghi nhận hoàn/giải phóng theo số thực nhận; liên kết mã kỳ và không xóa bút toán gốc. |
| Tải cao ngày đầu tháng | Nhiều kỳ định kỳ chạy đồng thời. | Số dư/hạn mức chính xác, không giữ hoặc ghi nợ trùng, p95/p99 trong ngưỡng và ngoại lệ được đối soát. |
| Đối soát cuối ngày | Có kỳ thành công, thiếu tiền, chờ thử lại, thất bại và chưa rõ. | Khớp từng mã kỳ với lần thử, số dư, bút toán, phí, mã thanh toán và trạng thái; mọi chênh lệch có người xử lý. |

Nghiệm thu chỉ đạt khi ngân hàng kiểm tra số dư khả dụng tại thời điểm thực hiện, áp dụng đúng chính sách thiếu tiền, không ghi nợ một phần ngoài thỏa thuận, không thử lại vô hạn, không sử dụng trùng số dư cho nhiều lệnh và đối soát được từng kỳ/lần thử đến trạng thái cuối cùng. Một lần thử lại cùng kỳ chỉ được tạo tối đa một lần thanh toán thành công; hai kỳ hoặc hai lệnh độc lập vẫn được xử lý riêng nếu tổng số tiền và hạn mức cho phép.
