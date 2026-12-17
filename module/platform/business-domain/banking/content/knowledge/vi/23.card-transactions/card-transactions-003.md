# Giao dịch bị từ chối và lý do nghiệp vụ

Giao dịch thẻ bị từ chối khi ngân hàng phát hành hoặc đơn vị có thẩm quyền không chấp thuận yêu cầu thanh toán tại thời điểm xử lý. Quyết định có thể xuất phát từ số dư khả dụng, hạn mức, trạng thái thẻ/tài khoản, quyền sử dụng, loại giao dịch, thông tin xác thực, kiểm soát gian lận hoặc yêu cầu tuân thủ. Khách hàng thường chỉ thấy thông báo ngắn như “giao dịch không thành công”, nhưng ngân hàng phải lưu được nguyên nhân nghiệp vụ, trạng thái tiền và hành động tiếp theo.

Không phải mọi giao dịch không thành công đều là giao dịch bị từ chối. Một yêu cầu có thể bị lỗi trước khi ngân hàng đưa ra quyết định; phản hồi có thể bị mất sau khi giao dịch đã được chấp thuận; giao dịch đã được ủy quyền có thể bị hủy/reversal hoặc bị merchant không gửi clearing. Các tình huống này có tác động khác nhau đến số dư và hạn mức. Nếu nhầm timeout với decline, khách hàng có thể gửi lại và bị ghi Nợ hai lần; nếu nhầm decline với trạng thái chưa rõ, ngân hàng có thể giữ tiền hoặc tính phí sai.

Bài này tập trung vào lý do nghiệp vụ khiến giao dịch thẻ bị từ chối, tác động của quyết định lên tài khoản ghi nợ, hạn mức tín dụng và số dư trả trước, cùng cách xử lý ngoại lệ. Cần phân biệt một giao dịch bị gửi lại với hai giao dịch độc lập cùng số tiền/merchant; khi tải cao phải bảo đảm độ trễ phản hồi, tính đúng của hold/số dư và đối soát giao dịch chưa rõ kết quả. Mã phản hồi cụ thể và thứ tự ưu tiên nguyên nhân phụ thuộc mạng thẻ, kênh, sản phẩm và chính sách ngân hàng phát hành.

## 1. Bản chất của một giao dịch thẻ bị từ chối

### 1.1. Từ chối là một quyết định nghiệp vụ

Trong giao dịch trực tuyến, merchant/ATM gửi yêu cầu ủy quyền (authorization) qua đơn vị chấp nhận thẻ và mạng thẻ tới ngân hàng phát hành hoặc bên xử lý được ủy quyền. Ngân hàng kiểm tra thẻ, chủ thể, tài khoản/hạn mức, số tiền, loại giao dịch và các kiểm soát áp dụng. Kết quả có thể là chấp thuận, từ chối hoặc không có kết quả xác định được do lỗi/timeout.

Một quyết định từ chối cần trả lời được:

- Yêu cầu nào bị từ chối, thuộc thẻ/token nào và tài khoản hoặc hạn mức nào bị kiểm tra?
- Nguyên nhân chính là gì: thiếu khả dụng, vượt hạn mức, thẻ/tài khoản không hợp lệ, xác thực không đạt hay kiểm soát rủi ro?
- Quyết định áp dụng cho giao dịch hiện tại hay cho trạng thái thẻ/tài khoản rộng hơn?
- Có phát sinh hold, bút toán, phí hoặc tiêu thụ hạn mức không?
- Khách hàng có thể sửa thông tin/thử lại, phải liên hệ ngân hàng hay không được tiếp tục?

Không chỉ lưu một cờ `FAILED`. Một giao dịch bị từ chối vì không đủ số dư khác với giao dịch bị từ chối vì thẻ hết hạn, bị khóa, sai PIN, vi phạm hạn mức hoặc bị chặn theo kiểm soát tuân thủ.

### 1.2. Phân biệt authorization decline, lỗi kỹ thuật và trạng thái chưa rõ

| Kết quả | Ý nghĩa | Tác động tiền thường gặp |
|---|---|---|
| `DECLINED` | Có quyết định không chấp thuận | Không tạo hold mới; nếu có hold trước đó phải xử lý theo giao dịch gốc |
| `APPROVED` | Đã chấp thuận ủy quyền | Có thể tạo hold/giảm hạn mức khả dụng; chưa nhất thiết là bút toán cuối |
| `TIMEOUT/UNKNOWN` | Chưa biết yêu cầu đã được xử lý hay chưa | Không tự kết luận thất bại; tra cứu mã gốc trước retry |
| `FORMAT_ERROR` | Yêu cầu không hợp lệ về cấu trúc/dữ liệu | Thông thường không có hold; cần sửa dữ liệu theo quy tắc |
| `REVERSAL/VOID` | Hủy hoặc đảo một ủy quyền đã được chấp thuận | Giải phóng hold/điều chỉnh hạn mức theo xác nhận và trạng thái gốc |
| `CLEARING_ADJUSTMENT` | Merchant gửi số tiền quyết toán khác số tiền ủy quyền hoặc gửi điều chỉnh | Đối chiếu với giao dịch gốc; không mặc định là giao dịch mua mới |
| `SETTLEMENT/POSTED` | Giao dịch được ghi sổ/quyết toán theo quy trình | Ghi Nợ tài khoản ghi nợ, tăng dư nợ thẻ hoặc giảm số dư trả trước |

`DECLINED` là kết quả nghiệp vụ xác định. `TIMEOUT/UNKNOWN` là kết quả chưa xác định. Nếu ngân hàng đã chấp thuận nhưng phản hồi bị mất trên đường về merchant, giao dịch không trở thành decline chỉ vì khách hàng nhìn thấy màn hình lỗi.

### 1.3. Phân biệt từ chối tại các chặng

Giao dịch có thể bị chặn ở nhiều điểm:

- **Tại merchant/ATM:** thiết bị không chấp nhận thẻ, loại giao dịch hoặc dữ liệu nhập.
- **Tại đơn vị chấp nhận thẻ/acquirer:** kiểm tra thiết bị, merchant, kênh hoặc quy tắc tiếp nhận.
- **Tại mạng thẻ:** kiểm tra định tuyến, trạng thái thông điệp hoặc quy tắc mạng.
- **Tại ngân hàng phát hành:** kiểm tra thẻ, tài khoản, hạn mức, xác thực và rủi ro của khách hàng.
- **Tại bộ phận kiểm soát chuyên trách:** giao dịch cần kiểm tra bổ sung hoặc bị chặn theo quyết định có thẩm quyền.

Ngân hàng phát hành chỉ nên thông báo nguyên nhân mà mình biết và được phép tiết lộ. Không quy kết mọi thông báo “declined” của merchant là do ngân hàng phát hành nếu yêu cầu chưa tới ngân hàng hoặc bị từ chối ở chặng khác.

## 2. Dữ liệu cần xem khi xác định nguyên nhân

### 2.1. Thông tin giao dịch

Tối thiểu cần xác định:

- Mã giao dịch nội bộ, mã ủy quyền, mã tham chiếu mạng thẻ và mã attempt.
- Thẻ hoặc token được sử dụng; chỉ hiển thị số thẻ đã che theo chính sách.
- Merchant/ATM, quốc gia, ngành hàng (MCC), kênh và loại giao dịch.
- Số tiền, loại tiền giao dịch, số tiền quy đổi/ước tính và phí liên quan.
- Thời điểm giao dịch, múi giờ, thời điểm ngân hàng nhận yêu cầu và thời điểm phản hồi.
- Phương thức xác thực: chip/contactless, PIN, 3-D Secure, xác thực ứng dụng hoặc phương thức khác theo kênh.
- Trạng thái authorization, hold, reversal, clearing và settlement.

### 2.2. Thông tin thẻ và người sử dụng

Kiểm tra thẻ có được phát hành, giao, kích hoạt và còn hiệu lực không; người dùng có quyền sử dụng không; thẻ chính/phụ hoặc token có bị khóa riêng không; thẻ có bị báo mất/đánh cắp, thay thế hoặc đóng không. Nếu giao dịch dùng token, phải xác định token và thiết bị có hiệu lực tại thời điểm giao dịch, không chỉ nhìn trạng thái thẻ vật lý.

### 2.3. Thông tin tài khoản hoặc hạn mức

Với thẻ ghi nợ, kiểm tra số dư sổ cái, số dư khả dụng, hold khác, phong tỏa, số dư tối thiểu, quyền ghi Nợ và hạn mức thấu chi nếu có. Với thẻ tín dụng, kiểm tra hạn mức tổng, dư nợ, ủy quyền đang chờ, hạn mức còn lại, hạn mức phụ và trạng thái tài khoản thẻ. Với thẻ trả trước, kiểm tra số dư giá trị đã nạp, hold và điều kiện sử dụng.

Không dùng số dư sổ cái để kết luận khách hàng đủ tiền nếu số dư khả dụng đã bị giảm bởi các khoản hold/phong tỏa. Không dùng số dư tài khoản thanh toán để đánh giá giao dịch mua hàng bằng thẻ tín dụng nếu giao dịch được cấp từ hạn mức tín dụng.

### 2.4. Thông tin kiểm soát

Kiểm tra hạn mức theo giao dịch/ngày/kênh/quốc gia/MCC, trạng thái xác thực, kết quả kiểm soát gian lận, sàng lọc tuân thủ và các hạn chế sản phẩm. Kết quả kiểm soát cần gắn với phiên bản quy tắc và thời điểm áp dụng để giải thích vì sao cùng loại giao dịch có thể được xử lý khác nhau ở thời điểm khác.

## 3. Nhóm nguyên nhân từ số dư và khả năng tài chính

### 3.1. Không đủ số dư khả dụng của thẻ ghi nợ

Đây là nguyên nhân phổ biến khi tài khoản thanh toán không còn đủ số dư khả dụng cho số tiền giao dịch cộng phí/dự phòng theo quy tắc. Khách hàng có thể nhìn thấy số dư sổ cái vẫn còn nhưng số dư khả dụng thấp hơn do:

- Giao dịch thẻ khác đã được ủy quyền và đang giữ tiền.
- Lệnh chuyển khoản hoặc thanh toán định kỳ đang giữ tiền.
- Khoản phong tỏa, ký quỹ hoặc hạn chế sử dụng.
- Số dư tối thiểu phải duy trì.
- Giao dịch ngoại tệ cần phần dự phòng tỷ giá/phí theo chính sách.
- Một giao dịch trước đó đã ghi Nợ nhưng ứng dụng chưa cập nhật kịp.

Ví dụ tài khoản A có số dư sổ cái 10.000.000 VND, đang có hold 7.000.000 VND và phong tỏa 1.000.000 VND. Nếu không có hạn mức thấu chi và số dư tối thiểu khác, khả dụng chỉ còn 2.000.000 VND. Giao dịch 3.000.000 VND bị từ chối vì không đủ khả dụng dù màn hình chỉ hiển thị số dư sổ cái 10.000.000 VND.

Khi từ chối do thiếu khả dụng, ngân hàng không tạo hold cho khoản bị từ chối. Các hold của giao dịch trước vẫn còn hiệu lực cho đến khi được clearing, reversal hoặc hết hạn theo quy tắc; không tự giải phóng hold khác để làm giao dịch mới được chấp thuận.

### 3.2. Không đủ hạn mức thấu chi hoặc không được phép thấu chi

Một số tài khoản có hạn mức thấu chi, một số không. Nếu giao dịch vượt số dư khả dụng và tài khoản không có hạn mức thấu chi hợp lệ hoặc hạn mức còn lại không đủ, giao dịch bị từ chối. Không tự động tạo thấu chi chỉ vì thẻ vẫn active.

Nếu có hạn mức thấu chi, phải kiểm tra hạn mức còn lại, thời hạn hiệu lực, điều kiện sử dụng và loại giao dịch được phép. Một tài khoản có hạn mức thấu chi cho chuyển khoản không nhất thiết cho phép rút tiền ATM hoặc giao dịch quốc tế bằng thẻ.

### 3.3. Vượt hạn mức giao dịch thẻ

Giao dịch có thể đủ tiền nhưng vượt giới hạn theo:

- Số tiền tối đa mỗi giao dịch.
- Tổng giá trị giao dịch trong ngày/kỳ.
- Số lần giao dịch trong ngày.
- Hạn mức ATM, POS, contactless, thương mại điện tử hoặc giao dịch quốc tế.
- Hạn mức theo quốc gia, loại tiền hoặc nhóm merchant.
- Hạn mức riêng của thẻ phụ so với hạn mức chung.

Ví dụ thẻ phụ có hạn mức mua sắm 5.000.000 VND/ngày. Khách hàng đã sử dụng 4.000.000 VND; giao dịch tiếp theo 1.500.000 VND bị từ chối dù tài khoản nguồn còn đủ tiền. Ngân hàng phải chỉ ra giới hạn bị vượt theo cách không tiết lộ thông tin kiểm soát nhạy cảm.

### 3.4. Hạn mức tín dụng không đủ

Với thẻ tín dụng, giao dịch bị từ chối khi số tiền giao dịch cộng các khoản ủy quyền đang chờ vượt hạn mức khả dụng. Hạn mức khả dụng có thể thấp hơn hạn mức tổng do dư nợ đã ghi nhận, hold chưa clearing, phí/lãi và các khoản điều chỉnh.

Ví dụ hạn mức thẻ 30.000.000 VND, dư nợ đã ghi nhận 18.000.000 VND và giao dịch đang chờ 5.000.000 VND. Hạn mức khả dụng chỉ còn 7.000.000 VND. Giao dịch mới 8.000.000 VND bị từ chối dù hạn mức tổng là 30.000.000 VND.

Không giải phóng hold cũ chỉ vì khách hàng nói merchant đã hủy. Cần có reversal/void hợp lệ hoặc hết thời hạn hold theo quy tắc. Nếu clearing đến với số tiền thấp hơn, giải phóng phần dư theo quy trình.

### 3.5. Số dư trả trước không đủ

Thẻ trả trước chỉ sử dụng giá trị còn lại đủ điều kiện. Tiền đã nạp nhưng đang bị giữ, hết hạn, bị giới hạn theo loại giao dịch hoặc không đúng loại tiền có thể không được sử dụng. Tài khoản thanh toán dùng để nạp thẻ không nhất thiết là nguồn tiền trực tiếp khi mua hàng; không tự ghi Nợ tài khoản nạp tiền để bù cho giao dịch bị từ chối.

## 4. Nhóm nguyên nhân từ trạng thái thẻ, tài khoản và quyền sử dụng

### 4.1. Thẻ chưa kích hoạt, hết hạn hoặc đã đóng

Giao dịch bị từ chối nếu thẻ chưa kích hoạt, đã hết hạn, đã bị thay thế hoặc quan hệ thẻ đã đóng. Nếu khách hàng vừa nhận thẻ mới, cần kiểm tra đúng thẻ đang dùng và trạng thái kích hoạt; thẻ cũ có thể đã bị vô hiệu khi phát hành thẻ thay thế.

Không nhầm thẻ hết hạn với tài khoản đóng. Tài khoản thanh toán có thể vẫn hoạt động và khách hàng vẫn chuyển khoản được dù thẻ đã hết hạn.

### 4.2. Thẻ bị khóa hoặc báo mất/đánh cắp

Thẻ có thể bị khóa do khách hàng chủ động, ngân hàng khóa để bảo vệ, nghi ngờ gian lận hoặc yêu cầu có thẩm quyền. Phạm vi khóa có thể là toàn bộ thẻ, giao dịch trực tuyến, giao dịch quốc tế, ATM, contactless hoặc một token.

Nếu chỉ token trên một thiết bị bị khóa, giao dịch bằng thẻ vật lý hoặc token khác có thể vẫn hoạt động theo chính sách. Nếu thẻ gốc bị khóa toàn bộ, token liên quan có thể bị vô hiệu. Cần xác định đúng đối tượng bị khóa và thời điểm hiệu lực.

### 4.3. Tài khoản nguồn bị hạn chế

Thẻ ghi nợ có thể active nhưng tài khoản thanh toán bị khóa ghi Nợ, đóng, phong tỏa hoặc hạn chế giao dịch. Khi đó giao dịch thẻ cần bị từ chối theo phạm vi hạn chế. Việc tài khoản bị hạn chế ghi Có không nhất thiết ngăn mọi giao dịch ghi Nợ; cần đọc đúng phạm vi lệnh và quy tắc tài khoản.

Với thẻ tín dụng, tài khoản thanh toán dùng trả dư nợ và tài khoản thẻ tín dụng là hai quan hệ khác nhau. Tài khoản thanh toán bị đóng có thể làm lệnh trích nợ tự động thất bại nhưng không tự động chứng minh thẻ tín dụng đã bị khóa. Ngược lại, quan hệ thẻ tín dụng bị hạn chế có thể từ chối giao dịch mua hàng dù tài khoản thanh toán vẫn có tiền.

### 4.4. Người sử dụng không có quyền hoặc thẻ phụ bị thu hồi

Giao dịch có thể bị từ chối khi thẻ phụ đã bị khóa, người sử dụng không còn quyền, thẻ doanh nghiệp đã bị thu hồi do nhân viên nghỉ việc hoặc phạm vi ủy quyền không bao gồm loại giao dịch. Không mặc định chủ thẻ chính, chủ tài khoản và người cầm thẻ là cùng một người.

Nếu quyền bị thu hồi sau khi giao dịch đã được ủy quyền, clearing của giao dịch gốc vẫn cần được xử lý theo quy tắc. Mốc thời gian thu hồi quyền phải được đối chiếu với thời điểm authorization.

### 4.5. Tài khoản/thẻ không tương thích với giao dịch

Một số loại tài khoản/thẻ không hỗ trợ rút tiền mặt, giao dịch ngoại tệ, giao dịch trực tuyến, giao dịch định kỳ hoặc nhóm merchant nhất định. Thẻ doanh nghiệp có thể chỉ cho phép chi tiêu trong nhóm ngành hàng được phê duyệt. Nếu loại giao dịch không thuộc phạm vi sản phẩm, ngân hàng từ chối dù số dư/hạn mức còn đủ.

## 5. Nhóm nguyên nhân từ dữ liệu và xác thực

### 5.1. Sai PIN hoặc vượt số lần nhập sai

Giao dịch ATM/POS có thể bị từ chối khi PIN không đúng hoặc thẻ bị khóa PIN sau số lần sai theo quy tắc. Cần phân biệt sai PIN của một giao dịch với trạng thái khóa PIN/thẻ sau nhiều lần thử. Hướng xử lý có thể là nhập lại nếu còn lượt, đổi PIN hoặc liên hệ ngân hàng theo quy trình.

Không lưu PIN hoặc dữ liệu xác thực bí mật trong hồ sơ tra soát. Chỉ lưu kết quả xác thực, mã phản hồi và số lần thử ở mức được phép.

### 5.2. Thông tin thẻ hoặc ngày hết hạn không hợp lệ

Giao dịch trực tuyến có thể bị từ chối do thông tin thẻ nhập sai, thẻ hết hạn, dữ liệu token không hợp lệ hoặc merchant dùng thông tin thẻ cũ sau khi thay thế. Ngân hàng chỉ thông báo trường cần khách hàng kiểm tra; không yêu cầu khách hàng gửi toàn bộ số thẻ, mã bảo mật hoặc OTP qua kênh không an toàn.

### 5.3. Xác thực giao dịch trực tuyến không đạt

Giao dịch thương mại điện tử có thể cần xác thực tăng cường như 3-D Secure, OTP, ứng dụng ngân hàng hoặc phương thức được sản phẩm hỗ trợ. Giao dịch có thể bị từ chối khi khách hàng không hoàn tất xác thực, xác thực sai/hết hạn hoặc kết quả xác thực không đáp ứng yêu cầu của giao dịch.

Không gộp lỗi xác thực với thiếu số dư. Nếu xác thực không đạt trước khi authorization được chấp thuận, không tạo hold tiền. Nếu authorization đã chấp thuận nhưng phản hồi xác thực/merchant bị lỗi ở chặng khác, phải tra cứu trạng thái trước khi thử lại.

### 5.4. Địa chỉ thanh toán, CVV và dữ liệu kiểm tra merchant

Merchant có thể gửi dữ liệu xác minh như CVV, địa chỉ thanh toán hoặc thông tin người mua. Sai khác có thể làm merchant/acquirer từ chối trước khi yêu cầu đến ngân hàng phát hành, hoặc làm ngân hàng áp dụng kiểm soát theo sản phẩm. Cần phân biệt mã phản hồi từ merchant/acquirer với quyết định decline của issuer.

Không yêu cầu khách hàng cung cấp mã bảo mật thẻ qua tổng đài/chat. Hướng dẫn khách hàng kiểm tra trực tiếp trên trang thanh toán an toàn và chỉ nhập dữ liệu tại merchant đáng tin cậy.

### 5.5. Loại tiền hoặc thông tin giao dịch không được hỗ trợ

Thẻ có thể không hỗ trợ loại tiền, quốc gia, kênh hoặc loại giao dịch được yêu cầu. Tài khoản có thể không cho phép ghi Nợ bằng loại tiền đó; sản phẩm có thể cần quy đổi hoặc không hỗ trợ giao dịch ngoại tệ. Ngân hàng cần xác định lỗi thuộc cấu hình thẻ, sản phẩm, tài khoản hay tuyến thanh toán.

## 6. Nhóm nguyên nhân từ merchant, kênh và loại giao dịch

### 6.1. Merchant hoặc ATM không được phép

Giao dịch có thể bị từ chối khi merchant/ATM thuộc nhóm bị hạn chế, không đáp ứng điều kiện chấp nhận thẻ, bị khóa theo kiểm soát rủi ro hoặc loại hình kinh doanh không được sản phẩm hỗ trợ. Với thẻ doanh nghiệp, giao dịch ngoài nhóm chi tiêu được phép có thể bị chặn.

Ngân hàng cần lưu MCC, quốc gia, định danh merchant/ATM và quy tắc áp dụng. Không kết luận merchant gian lận chỉ vì một giao dịch bị từ chối; có thể là merchant gửi dữ liệu sai hoặc sản phẩm không hỗ trợ.

### 6.2. Giao dịch ATM

ATM có thể từ chối do số dư khả dụng không đủ, vượt hạn mức rút tiền/ngày, số tiền không phù hợp mệnh giá, ATM hết tiền, lỗi thiết bị, thẻ/PIN không hợp lệ hoặc giao dịch không được ngân hàng phát hành chấp thuận. Cần phân biệt ATM không xuất tiền sau khi issuer đã approve với issuer decline. Trường hợp ATM không xuất tiền nhưng tài khoản đã bị giữ/ghi Nợ cần tra soát riêng, không yêu cầu khách hàng thực hiện lại nhiều lần.

### 6.3. Giao dịch POS/contactless

Giao dịch POS có thể bị từ chối do chip/PIN không hợp lệ, thẻ bị khóa, merchant không hỗ trợ loại thẻ, vượt hạn mức contactless hoặc yêu cầu xác thực khác. Một giao dịch contactless bị từ chối có thể yêu cầu khách hàng dùng chip/PIN theo quy tắc, nhưng không được khuyên khách hàng lặp lại liên tục khi trạng thái tiền chưa rõ.

### 6.4. Giao dịch thương mại điện tử

Giao dịch trực tuyến có thể bị từ chối do xác thực không đạt, dữ liệu thẻ không hợp lệ, merchant/địa bàn bị hạn chế, kiểm soát gian lận, giao dịch định kỳ không còn token hợp lệ hoặc sản phẩm không bật thanh toán trực tuyến/quốc tế. Thông báo cho khách hàng cần nêu hành động phù hợp mà không tiết lộ logic phát hiện gian lận.

### 6.5. Giao dịch định kỳ và giao dịch lưu thẻ

Merchant có thể gửi giao dịch định kỳ khi thẻ đã hết hạn, token bị vô hiệu, thẻ bị thay thế hoặc khách hàng đã hủy dịch vụ. Giao dịch có thể bị từ chối vì thông tin credential không còn hợp lệ hoặc thẻ không cho phép loại giao dịch đó. Việc từ chối không tự động hủy hợp đồng dịch vụ giữa khách hàng và merchant; khách hàng cần liên hệ merchant để cập nhật phương thức thanh toán hoặc chấm dứt dịch vụ.

## 7. Nhóm nguyên nhân từ gian lận, tuân thủ và bảo vệ khách hàng

### 7.1. Quy tắc phát hiện giao dịch bất thường

Ngân hàng có thể từ chối hoặc yêu cầu xác thực bổ sung khi giao dịch lệch khỏi hành vi thông thường: quốc gia mới, merchant rủi ro, tần suất bất thường, số tiền cao, nhiều lần thử liên tiếp hoặc dấu hiệu thẻ bị lộ. Một cảnh báo không nhất thiết là kết luận gian lận; quyết định có thể là decline, challenge hoặc tạm khóa theo chính sách.

Thông tin chi tiết về ngưỡng, mô hình và dấu hiệu phát hiện gian lận có thể thuộc dữ liệu bảo mật. Thông báo cho khách hàng cần nói ở mức “giao dịch cần xác minh bảo mật” và hướng dẫn kênh xác thực chính thức, không tiết lộ cách vượt qua kiểm soát.

### 7.2. Sàng lọc tuân thủ và hạn chế pháp lý

Giao dịch có thể bị từ chối hoặc giữ để rà soát theo quy định AML/cấm vận, lệnh phong tỏa hoặc yêu cầu của cơ quan có thẩm quyền. Không tự động bỏ chặn chỉ vì khách hàng xác nhận giao dịch. Quyết định giải tỏa phải do đơn vị có thẩm quyền và theo đúng căn cứ.

Không tiết lộ thông tin thuộc diện cấm thông báo. Hồ sơ cần lưu kết quả, người quyết định, căn cứ và thời điểm theo quy tắc bảo mật. Nhân viên tuyến đầu chỉ cung cấp nội dung được phép.

### 7.3. Bảo vệ khách hàng và hạn chế theo yêu cầu

Khách hàng có thể chủ động tắt giao dịch trực tuyến/quốc tế, khóa ATM, giới hạn số tiền hoặc khóa thẻ khi nghi ngờ mất cắp. Giao dịch ngoài cấu hình sẽ bị từ chối. Nếu khách hàng muốn mở lại, phải xác thực đúng chủ thể và áp dụng quyền theo sản phẩm.

### 7.4. Khách hàng có dấu hiệu bị ép buộc hoặc lừa đảo

Một số giao dịch có thể bị chặn/tạm dừng khi ngân hàng có căn cứ nghi ngờ khách hàng đang bị lừa đảo hoặc bị ép buộc. Cần áp dụng quy trình bảo vệ khách hàng, xác minh và chuyển đơn vị chuyên trách. Không hướng dẫn khách hàng chia nhỏ giao dịch hoặc chuyển qua kênh khác để tránh kiểm soát.

## 8. Mã phản hồi và cách diễn giải nguyên nhân

### 8.1. Mã phản hồi không phải lúc nào cũng có cùng ý nghĩa

Mạng thẻ, bộ xử lý, ngân hàng phát hành, acquirer và merchant có thể dùng bảng mã khác nhau. Một mã chung như “do not honor” có thể bao hàm nhiều nguyên nhân nội bộ; mã “restricted card” hoặc “invalid transaction” cũng cần diễn giải theo tuyến. Ngân hàng phải duy trì bảng ánh xạ từ mã nhận được sang nguyên nhân nghiệp vụ, mức độ tiết lộ và hành động tiếp theo.

Không suy ra chính xác nguyên nhân chỉ từ một mã tổng quát. Cần kết hợp mã phản hồi, kết quả kiểm tra nội bộ, trạng thái tài khoản/thẻ và log giao dịch.

### 8.2. Phân loại nguyên nhân nội bộ

| Nhóm nội bộ | Ví dụ nguyên nhân | Hành động cho khách hàng |
|---|---|---|
| `INSUFFICIENT_FUNDS` | Không đủ số dư khả dụng | Kiểm tra số dư khả dụng/hold, nạp tiền hoặc giảm số tiền giao dịch |
| `LIMIT_EXCEEDED` | Vượt hạn mức giao dịch/ngày/kênh | Kiểm tra hạn mức hoặc yêu cầu điều chỉnh theo quyền |
| `CARD_INACTIVE` | Chưa kích hoạt/hết hạn/đã đóng | Kích hoạt hoặc dùng thẻ còn hiệu lực |
| `CARD_BLOCKED` | Thẻ bị khóa/báo mất | Liên hệ ngân hàng qua kênh xác thực để kiểm tra trạng thái |
| `ACCOUNT_RESTRICTED` | Tài khoản nguồn bị hạn chế ghi Nợ | Liên hệ ngân hàng; không tự đổi nguồn tiền trái quy tắc |
| `AUTHENTICATION_FAILED` | PIN/OTP/3DS hoặc xác thực không đạt | Thực hiện lại theo hướng dẫn an toàn, tránh lặp vô hạn |
| `INVALID_DATA` | Dữ liệu thẻ/giao dịch không hợp lệ | Kiểm tra thông tin tại kênh thanh toán an toàn |
| `TRANSACTION_NOT_ALLOWED` | Loại giao dịch/merchant/quốc gia không được phép | Kiểm tra cấu hình thẻ hoặc sản phẩm |
| `RISK_REVIEW` | Giao dịch cần xác minh rủi ro/tuân thủ | Liên hệ ngân hàng; không cung cấp mã xác thực cho người khác |
| `ISSUER_UNAVAILABLE` | Ngân hàng phát hành không phản hồi/không khả dụng | Tra cứu trạng thái trước khi thử lại |
| `NETWORK_OR_ACQUIRER_ERROR` | Lỗi tuyến hoặc merchant/acquirer | Kiểm tra trạng thái; liên hệ merchant/ngân hàng tùy kết quả |
| `UNKNOWN_STATUS` | Chưa xác định giao dịch đã được chấp thuận hay chưa | Không thử lại bằng lệnh mới; tra cứu mã giao dịch gốc |

Đây là phân loại nội bộ minh họa, không phải bảng mã chính thức của mọi mạng thẻ. Cần giữ mã gốc nhận được để tra soát và đối chiếu với đối tác.

### 8.3. Từ chối cứng và từ chối có thể khắc phục

Một số decline có thể khắc phục sau khi khách hàng sửa điều kiện, ví dụ thiếu số dư, vượt hạn mức, nhập sai dữ liệu hoặc chưa bật thanh toán trực tuyến. Một số decline yêu cầu ngân hàng can thiệp hoặc không được thử lại, ví dụ thẻ đóng, thẻ báo mất, hạn chế pháp lý hoặc kết quả kiểm soát rủi ro.

Không gắn một quy tắc retry chung cho mọi mã. Ngân hàng phải phân loại nguyên nhân thành:

- **Có thể thử lại sau khi điều kiện thay đổi:** nạp tiền, giải phóng hold hợp lệ, giảm số tiền hoặc cập nhật cấu hình.
- **Cần liên hệ ngân hàng/merchant:** trạng thái thẻ, tài khoản, xác thực hoặc lỗi tuyến.
- **Không được thử lại:** thẻ đóng/báo mất, lệnh cấm hoặc trường hợp có chỉ thị từ chối rõ ràng.
- **Chưa rõ kết quả:** phải tra cứu giao dịch gốc trước khi thử lại.

## 9. Tác động của decline đến số dư, hold và hạn mức

### 9.1. Decline trước khi chấp thuận

Nếu giao dịch bị từ chối trước khi authorization được chấp thuận, ngân hàng không tạo hold cho số tiền bị từ chối và không ghi Nợ tài khoản/ghi tăng dư nợ. Nếu khách hàng thấy số dư giảm, cần kiểm tra có hold từ lần thử trước, giao dịch khác hoặc trạng thái chưa rõ hay không.

### 9.2. Giao dịch debit đã approve nhưng phản hồi bị mất

Nếu ngân hàng đã chấp thuận và đặt hold nhưng merchant không nhận được phản hồi, khách hàng có thể thấy giao dịch “không thành công” trong khi khả dụng đã giảm. Đây không phải decline đã xác nhận. Ngân hàng tra cứu mã ủy quyền, đối chiếu reversal/clearing và giải phóng hold khi có căn cứ.

### 9.3. Tài khoản ghi nợ

Ví dụ tài khoản A có số dư sổ cái 12.000.000 VND. Một giao dịch trước đó đã được approve và giữ 4.000.000 VND. Khách hàng thực hiện giao dịch mới 9.000.000 VND và bị từ chối do không đủ khả dụng:

| Chỉ tiêu | Trước giao dịch mới | Sau khi decline |
|---|---:|---:|
| Số dư sổ cái | 12.000.000 VND | 12.000.000 VND |
| Hold giao dịch trước | 4.000.000 VND | 4.000.000 VND |
| Hold giao dịch bị từ chối | 0 VND | 0 VND |
| Số dư khả dụng | 8.000.000 VND | 8.000.000 VND |

Giao dịch bị từ chối không làm số dư khả dụng giảm thêm. Hold 4.000.000 VND của giao dịch trước vẫn tồn tại đến khi được xử lý theo mã gốc.

### 9.4. Thẻ tín dụng

Decline trước khi approve không làm tăng dư nợ hoặc giảm hạn mức khả dụng. Nếu giao dịch đã approve, hold làm giảm hạn mức khả dụng; khi clearing, hold chuyển thành dư nợ theo số tiền quyết toán. Nếu giao dịch bị reversal hợp lệ trước clearing, hold được giải phóng. Không tạo dư nợ chỉ vì merchant gửi lại request bị từ chối.

### 9.5. Thẻ trả trước

Decline không làm giảm số dư trả trước. Nếu đã có hold từ một authorization trước, số dư khả dụng trả trước vẫn giảm cho đến khi hold được giải phóng hoặc chuyển thành giao dịch ghi sổ. Không ghi Nợ tài khoản nguồn nạp tiền để bù cho một giao dịch trả trước bị decline.

### 9.6. Phí khi giao dịch bị từ chối

Phí giao dịch bị từ chối, phí ATM hoặc phí tra cứu chỉ được thu nếu biểu phí và điều khoản cho phép. Không thu phí chuyển đổi/chi tiêu như giao dịch thành công khi authorization bị decline, trừ khoản phí riêng được công bố. Nếu một lần retry cùng mã tạo nhiều request nhưng chỉ một giao dịch, không thu phí giao dịch nhiều lần.

## 10. Xử lý sau khi khách hàng thấy giao dịch bị từ chối

### 10.1. Thông báo cần rõ và có hành động tiếp theo

Thông báo nên nêu nguyên nhân ở mức khách hàng có thể hành động, ví dụ:

- “Số dư khả dụng không đủ. Vui lòng kiểm tra các khoản đang giữ tiền.”
- “Giao dịch vượt hạn mức ngày. Bạn có thể kiểm tra hạn mức trong ứng dụng hoặc liên hệ ngân hàng.”
- “Thẻ đang bị khóa. Vui lòng xác thực với ngân hàng để kiểm tra trạng thái.”
- “Giao dịch cần xác minh bảo mật. Hãy liên hệ ngân hàng qua số điện thoại/kênh chính thức.”
- “Chưa xác định được kết quả giao dịch. Vui lòng kiểm tra trạng thái trước khi thanh toán lại.”

Không tiết lộ ngưỡng chống gian lận, quy tắc giám sát, thông tin cảnh báo mật hoặc dữ liệu của bên thứ ba. Không hiển thị “thiếu tiền” nếu nguyên nhân thực tế là lỗi tuyến hoặc chưa rõ kết quả.

### 10.2. Kiểm tra lại trạng thái trước khi hướng dẫn thử lại

Trước khi yêu cầu khách hàng thanh toán lại, kiểm tra giao dịch có được approve hay không, có hold/bút toán hay không, có reversal hoặc clearing hay không. Nếu có trạng thái unknown, tra cứu mã gốc. Chỉ hướng dẫn lập giao dịch mới khi xác định lệnh cũ không được thực hiện hoặc khách hàng chủ ý thanh toán một nghĩa vụ độc lập khác.

### 10.3. Khi cần đổi số tiền hoặc phương thức

Nếu decline do hạn mức/số dư, khách hàng có thể giảm số tiền hoặc chọn phương thức khác nếu sản phẩm cho phép. Lệnh mới có mã mới và phải được xác thực như một chỉ thị mới. Không sửa âm thầm số tiền của một lệnh đã được khách hàng xác nhận.

### 10.4. Khi cần liên hệ merchant

Nếu ngân hàng không nhận được yêu cầu authorization hoặc merchant/acquirer từ chối trước issuer, khách hàng có thể cần liên hệ merchant để kiểm tra dữ liệu chấp nhận thẻ, hóa đơn hoặc thiết bị. Ngân hàng không được khẳng định thẻ bị khóa nếu hồ sơ issuer cho thấy không có quyết định khóa.

### 10.5. Khi nghi ngờ gian lận hoặc mất thẻ

Hướng dẫn khách hàng khóa thẻ/token qua kênh chính thức nếu nghi ngờ lộ thông tin; xác thực danh tính trước khi mở khóa hoặc phát hành lại. Nếu đã phát sinh giao dịch không nhận diện, tiếp nhận tra soát theo quy trình tranh chấp. Không yêu cầu khách hàng chia sẻ OTP/PIN/CVV với nhân viên.

## 11. Retry, bản tin lặp và hai giao dịch độc lập

### 11.1. Một giao dịch bị gửi lại sau decline

Nếu ngân hàng đã trả decline xác định cho cùng mã giao dịch, việc gửi lại nguyên request với cùng mã thường phải trả lại kết quả gốc hoặc được xử lý theo quy tắc mạng thẻ. Không tạo giao dịch thứ hai, không đặt hold và không ghi Nợ chỉ vì cùng request được gửi nhiều lần.

Nếu nguyên nhân có thể khắc phục, khách hàng/merchant có thể khởi tạo giao dịch mới sau khi điều kiện thay đổi. Giao dịch mới phải có mã mới, thời điểm mới và được kiểm tra lại; không tái sử dụng mã gốc để thay đổi số tiền hoặc người hưởng.

### 11.2. Timeout không được coi là decline

Nếu merchant không nhận được phản hồi, có thể ngân hàng đã approve nhưng thông điệp trả lời bị mất. Merchant gửi retry cùng mã tham chiếu hoặc tra cứu trạng thái theo quy tắc. Ngân hàng phải xác định giao dịch gốc, tránh tạo hold hoặc ghi Nợ lần hai.

Nếu không thể xác định trạng thái, đưa vào `UNKNOWN_STATUS` và tra soát. Không khuyên khách hàng thử lại bằng cách tạo lệnh mới khi có khả năng giao dịch đầu đã được chấp thuận.

### 11.3. Hai giao dịch độc lập cùng số tiền và merchant

Khách hàng có thể mua hai sản phẩm cùng giá, thanh toán hai hóa đơn hoặc thực hiện hai lần rút tiền riêng. Nếu có hai mã giao dịch/ủy quyền riêng và hai ý định hợp lệ, ngân hàng xử lý độc lập. Không tự gộp hoặc từ chối giao dịch thứ hai chỉ vì cùng thẻ, merchant, số tiền và thời gian gần nhau.

Ví dụ thẻ ghi nợ C1 thực hiện hai lần mua hàng 500.000 VND tại cùng cửa hàng, hai lần xác nhận riêng. Nếu cả hai được approve, tài khoản nguồn có thể giữ tổng 1.000.000 VND. Nếu request thứ hai chỉ là retry cùng mã của lần đầu, chỉ có một hold 500.000 VND.

### 11.4. Cùng một hóa đơn bị thanh toán hai lần

Nếu hai giao dịch độc lập tham chiếu cùng một hóa đơn, cần kiểm tra hóa đơn cho phép thanh toán nhiều lần hay không, tổng đã thanh toán/đang chờ và xác nhận của khách hàng. Nếu hóa đơn chỉ được thanh toán một lần, có thể cảnh báo hoặc yêu cầu xác nhận bổ sung theo chính sách. Nếu hai hóa đơn khác nhau có cùng số tiền và người nhận, không được gộp chỉ vì dữ liệu bề mặt giống nhau.

### 11.5. Bảng phân biệt

| Trường hợp | Nhận diện | Xử lý |
|---|---|---|
| Cùng mã, cùng request được gửi lại | Một giao dịch/attempt retry | Trả kết quả gốc; không hold/ghi Nợ lần hai |
| Cùng mã nhưng số tiền hoặc merchant thay đổi | Xung đột nội dung | Không ghi đè; yêu cầu giao dịch mới hoặc xử lý amendment hợp lệ |
| Timeout sau khi gửi request | Chưa rõ kết quả | Tra cứu authorization/hold/clearing; không kết luận decline |
| Hai mã riêng, hai lần mua độc lập | Hai giao dịch | Kiểm tra từng lần; có thể phát sinh hai hold/ghi Nợ |
| Hai mã riêng, cùng hóa đơn chỉ trả một lần | Có nguy cơ thanh toán trùng nghĩa vụ | Cảnh báo/xác minh theo quy tắc; không tự động gộp |
| Decline gốc, sau đó khách hàng sửa điều kiện và thử lại | Chỉ thị mới nếu có mã mới | Kiểm tra lại số dư/hạn mức và ghi nhận mã giao dịch mới |

## 12. Reversal, void và clearing đến sau decline

### 12.1. Reversal của giao dịch đã approve

Merchant/acquirer có thể gửi reversal khi giao dịch đã được chấp thuận nhưng không tiếp tục thực hiện. Reversal phải tham chiếu authorization gốc, số tiền và mã liên quan. Khi reversal hợp lệ được nhận, ngân hàng giải phóng hold hoặc điều chỉnh hạn mức theo số tiền reversal.

Không coi reversal là một giao dịch hoàn tiền từ merchant sau khi đã clearing. Nếu giao dịch đã ghi sổ, cần quy trình refund/credit riêng.

### 12.2. Void tại merchant

Void là thao tác hủy giao dịch trước khi hoàn tất clearing theo quy trình của merchant/acquirer. Khách hàng có thể vẫn thấy khoản hold trong một khoảng thời gian cho đến khi reversal được truyền và xử lý. Không hứa hold được giải phóng ngay nếu ngân hàng chưa nhận được thông điệp hợp lệ.

### 12.3. Clearing đến sau decline

Nếu ngân hàng có một authorization decline nhưng sau đó nhận clearing cho cùng giao dịch, cần kiểm tra mã giao dịch, mã authorization, loại giao dịch và quy tắc mạng thẻ. Có thể là clearing đến sai, giao dịch offline/stand-in, merchant gửi dữ liệu không tương ứng hoặc một trường hợp ngoại lệ theo quy tắc. Không tự động ghi Nợ chỉ dựa vào clearing nếu thiếu căn cứ; cũng không bỏ qua nghĩa vụ hợp lệ nếu quy tắc quy định ngân hàng phải xử lý.

Chuyển trường hợp này sang đối soát/thẻ chuyên trách, lưu bằng chứng và xử lý theo trách nhiệm của issuer/acquirer/mạng thẻ. Nếu ghi sổ, phải ghi nhận lý do và liên kết với giao dịch gốc; nếu từ chối clearing, dùng mã và quy trình tranh chấp phù hợp.

### 12.4. Giao dịch offline hoặc stand-in

Trong một số kênh, giao dịch có thể được chấp thuận ngoại tuyến hoặc bởi đơn vị xử lý thay mặt ngân hàng phát hành khi issuer không sẵn sàng, theo quy tắc sản phẩm/mạng thẻ. Vì vậy, không phải mọi giao dịch đều có quyết định trực tuyến tức thời từ issuer. Ngân hàng cần xác định giao dịch có được phép stand-in/offline không, hạn mức áp dụng, rủi ro và trách nhiệm khi clearing đến.

Không tự suy diễn một giao dịch không có log authorization nội bộ là gian lận; kiểm tra dữ liệu mạng thẻ và loại xử lý trước khi kết luận.

## 13. Ngoại lệ thường gặp và hướng xử lý

| Tình huống | Dấu hiệu | Hướng xử lý nghiệp vụ |
|---|---|---|
| Khách hàng báo bị từ chối nhưng tài khoản có hold | Có authorization approve trước đó hoặc timeout | Tra cứu mã gốc, reversal và clearing; giải phóng hold khi có căn cứ |
| Decline do thiếu khả dụng nhưng khách hàng thấy số dư sổ cái đủ | Có hold/phong tỏa/số dư tối thiểu | Giải thích số dư khả dụng và các khoản giữ theo phạm vi được phép |
| Thẻ active nhưng giao dịch bị chặn | Tài khoản hạn chế, hạn mức hoặc kiểm soát khác | Kiểm tra nguyên nhân nội bộ; không kết luận thẻ hỏng |
| Khách hàng thử lại nhiều lần | Nhiều attempts, có thể cùng mã | Nhóm theo mã gốc; không tạo hold/ghi Nợ trùng |
| Hai giao dịch cùng số tiền/merchant | Hai mã riêng | Xác minh hai ý định; không tự gộp |
| Merchant báo decline nhưng issuer không có request | Lỗi tại merchant/acquirer/định tuyến | Hướng khách hàng liên hệ merchant hoặc tra soát tuyến |
| Giao dịch online không qua xác thực | Kết quả 3DS/OTP không đạt | Hướng dẫn xác thực an toàn; không tiết lộ dữ liệu xác thực |
| ATM không nhả tiền nhưng tài khoản bị ghi Nợ/hold | Có authorization và trạng thái ATM không khớp | Tra soát ATM/acquirer; xác định cash dispense và hoàn/đảo đúng mã |
| Giao dịch clearing đến sau khi thẻ khóa | Có authorization trước thời điểm khóa hoặc offline | Đối chiếu thời điểm và quy tắc; không tự động coi là giao dịch mới |
| Giao dịch ngoại tệ bị từ chối | Không hỗ trợ loại tiền, quốc gia hoặc hạn mức | Kiểm tra sản phẩm, tài khoản, tỷ giá và tuyến thanh toán |
| Giao dịch bị chặn do tuân thủ | Có kết quả rà soát/hạn chế | Chuyển đúng đơn vị; không mở lại trái thẩm quyền |
| Hạn mức được tăng nhưng giao dịch vẫn decline | Thay đổi chưa có hiệu lực hoặc hạn mức khác còn bị vượt | Kiểm tra ngày hiệu lực và các giới hạn tổng/con |
| Hold không giải phóng sau reversal | Reversal thiếu/sai tham chiếu hoặc chưa được nhận | Tra soát với acquirer/mạng thẻ; không tự xóa hold khi chưa có căn cứ |
| Merchant gửi clearing hai lần | Hai bản tin có cùng tham chiếu | Chỉ ghi nhận một giao dịch; xử lý bản tin lặp |
| Hai giao dịch độc lập bị hệ thống gộp | Hai mã/ủy quyền riêng nhưng chỉ một bút toán | Khôi phục đối soát và xử lý giao dịch còn thiếu theo bằng chứng |

## 14. Đối soát giao dịch bị từ chối và chưa rõ kết quả

### 14.1. Các nguồn dữ liệu cần liên kết

Đối soát một giao dịch thẻ cần kết nối:

- Yêu cầu authorization ban đầu và mọi lần retry.
- Mã phản hồi gốc từ issuer/network/acquirer.
- Trạng thái thẻ, token, chủ thể và tài khoản/hạn mức tại thời điểm giao dịch.
- Hold, giải phóng hold, bút toán ghi Nợ/Có hoặc dư nợ thẻ.
- Reversal/void, clearing, refund và settlement.
- Thông tin merchant/ATM, số tiền, loại tiền, tỷ giá, phí và ngày giá trị.
- Khiếu nại khách hàng, kết quả xác minh và người xử lý.

Không chỉ đối chiếu số tiền và ngày giao dịch. Cùng một số tiền có thể xuất hiện ở nhiều giao dịch độc lập; mã authorization/transaction reference và ý định khách hàng là căn cứ phân biệt.

### 14.2. Đối soát cuối ngày

Cuối ngày, phân loại tối thiểu:

- Authorization approved có clearing/settlement.
- Authorization approved chưa clearing, hold còn hiệu lực.
- Authorization declined, không có hold/bút toán.
- Authorization timeout/unknown cần tra cứu.
- Reversal/void đã nhận và hold đã được giải phóng.
- Clearing đến nhưng không tìm được authorization tương ứng.
- Clearing/refund/reversal gửi lặp.
- Hai giao dịch độc lập cùng số tiền/merchant.

Đối với thẻ ghi nợ, tổng bút toán ghi Nợ phải khớp với giao dịch được ghi sổ; hold còn hiệu lực phải khớp các authorization chưa clearing/reversal. Với thẻ tín dụng, hold và dư nợ phải khớp hạn mức khả dụng. Với thẻ trả trước, hold và clearing phải khớp số dư giá trị trả trước.

### 14.3. Trạng thái chưa rõ

Nếu request timeout sau khi gửi, tra cứu theo mã gốc ở hệ thống authorization và mạng thẻ. Nếu đã approve, không tạo giao dịch mới; nếu decline xác định, trả kết quả gốc; nếu không có bản ghi và chưa có hold, xử lý tiếp theo quy tắc retry. Nếu đối tác chưa trả lời, giữ trạng thái unknown với người phụ trách và mốc rà soát.

Không giải phóng hold chỉ vì đã hết thời gian phản hồi của giao diện. Không ghi Nợ lần hai vì merchant gửi lại cùng mã. Không thông báo khách hàng giao dịch thất bại khi chưa xác định kết quả.

### 14.4. Bút toán khái niệm

Với thẻ ghi nợ, authorization decline không tạo bút toán tiền gửi. Khi authorization approve, hold có thể làm giảm khả dụng nhưng chưa làm giảm số dư sổ cái. Khi clearing hợp lệ, bút toán khái niệm:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Tiền gửi phải trả khách hàng | Số tiền clearing | |
| Tài khoản thanh toán thẻ/clearing phải trả | | Số tiền clearing |

Với thẻ tín dụng, giao dịch mua hàng clearing làm tăng dư nợ phải thu khách hàng và giảm hạn mức còn lại; tài khoản thanh toán chỉ bị ghi Nợ khi khách hàng thanh toán dư nợ hoặc có lệnh trích nợ hợp lệ. Với thẻ trả trước, clearing làm giảm nghĩa vụ số dư trả trước tương ứng.

Nếu reversal đến trước clearing, giải phóng hold theo mã gốc; nếu refund đến sau khi đã ghi sổ, ghi nhận khoản hoàn riêng, không xóa giao dịch mua ban đầu.

## 15. Yêu cầu khi tải giao dịch cao

### 15.1. Độ trễ theo từng chặng

Đo riêng thời gian:

- Nhận request và xác định thẻ/token, merchant, loại giao dịch.
- Kiểm tra trạng thái thẻ, tài khoản và quyền sử dụng.
- Kiểm tra số dư khả dụng, hold, hạn mức và phí dự kiến.
- Thực hiện xác thực/risk screening theo quy tắc.
- Ra quyết định approve/decline và trả phản hồi.
- Ghi nhận hold, giải phóng hold hoặc cập nhật hạn mức.
- Nhận reversal/clearing, ghi sổ và đối soát ngoại lệ.

Theo dõi thông lượng đỉnh, độ trễ p95/p99, tỷ lệ timeout, tỷ lệ decline theo nguyên nhân/kênh/MCC, tỷ lệ retry, số hold quá hạn và tuổi giao dịch unknown. Chỉ tiêu cụ thể phải theo cam kết của ATM, POS, thương mại điện tử, token và mạng thẻ; không đặt một ngưỡng chung cho mọi kênh.

### 15.2. Tính đúng số dư khi nhiều giao dịch đồng thời

Nếu nhiều giao dịch cùng dùng một tài khoản ghi nợ hoặc cùng hạn mức tín dụng, ngân hàng phải kiểm tra và giữ trên tổng khả dụng/hạn mức hiện tại. Không để từng request đọc cùng một số dư ban đầu rồi đồng thời chấp thuận tổng tiền vượt khả năng.

Ví dụ tài khoản A có 10.000.000 VND khả dụng. Hai giao dịch độc lập cùng lúc, mỗi giao dịch 6.000.000 VND, cùng được gửi từ hai thẻ liên kết. Không được giữ tổng 12.000.000 VND nếu không có hạn mức hợp lệ. Quy tắc thứ tự chấp nhận/từ chối phải nhất quán và có dấu vết.

### 15.3. Tính đúng khi retry và bản tin lặp

Một mã authorization/transaction reference chỉ tạo một quyết định và một hold tương ứng theo quy tắc. Retry cùng mã không tiêu thụ thêm số dư/hạn mức, không ghi Nợ lần hai và không thu phí lần hai. Hai mã độc lập phải được xử lý riêng dù có cùng số tiền, merchant và thời điểm.

### 15.4. Khi issuer hoặc mạng thẻ không khả dụng

Nếu ngân hàng phát hành không phản hồi, giao dịch có thể được xử lý theo stand-in hoặc bị từ chối do issuer unavailable tùy quy tắc mạng thẻ/sản phẩm. Cần xác định ai ra quyết định, hạn mức stand-in, rủi ro và trách nhiệm clearing. Không chuyển lỗi không khả dụng thành nguyên nhân “không đủ số dư” nếu chưa kiểm tra được số dư.

### 15.5. Đối soát sau timeout hàng loạt

Khi hệ thống chậm, merchant có thể gửi lại nhiều request. Ngân hàng cần nhóm theo mã giao dịch gốc, tra cứu quyết định và hold, sau đó đồng bộ trạng thái. Các giao dịch unknown phải có hàng đợi riêng; không chạy lại toàn bộ request như giao dịch mới. Báo cáo phải thể hiện số lượng unknown, tuổi khoản, giá trị hold và đơn vị xử lý.

## 16. Hồ sơ và dấu vết kiểm toán

Hồ sơ giao dịch bị từ chối phải đủ để giải thích quyết định, tác động tài chính và hướng xử lý mà không lưu dữ liệu xác thực nhạy cảm. Tối thiểu lưu:

| Nhóm dữ liệu | Nội dung |
|---|---|
| Giao dịch | Mã nội bộ, mã authorization, mã tham chiếu mạng, attempt, thời điểm và múi giờ |
| Thẻ/chủ thể | Mã thẻ/token đã che, loại thẻ, người sử dụng, trạng thái và ngày hiệu lực |
| Merchant/kênh | Merchant/ATM, MCC, quốc gia, kênh, loại giao dịch và đơn vị acquirer nếu có |
| Tài chính | Số tiền, loại tiền, tỷ giá, phí, số dư/hạn mức trước và sau, hold và bút toán |
| Quyết định | Approve/decline/unknown, mã phản hồi gốc, nguyên nhân nội bộ, phiên bản quy tắc và thời điểm |
| Xác thực | Phương thức, kết quả và số lần thử ở mức được phép; không lưu PIN/OTP/CVV |
| Kiểm soát | Hạn mức, kết quả rủi ro/tuân thủ và người có thẩm quyền xử lý |
| Hậu xử lý | Reversal, void, clearing, refund, dispute, tra soát và kết quả |
| Khách hàng | Nội dung thông báo, hướng dẫn, khiếu nại và xác nhận liên quan |
| Đối soát | Mã giao dịch gốc, số lần retry, trạng thái cuối, hold còn lại và người xử lý |

Không ghi đầy đủ PAN, PIN, CVV, OTP hoặc bí mật xác thực vào log/hồ sơ không được phép. Giữ mã phản hồi gốc cùng diễn giải nội bộ để khiếu nại và đối soát có thể tái dựng quyết định.

## 17. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí sau xác nhận nguyên nhân decline được phân loại đúng, không làm sai số dư/hạn mức và không tạo giao dịch trùng. Mã phản hồi, thời hạn hold, hạn mức, quyền override và cách thông báo phải theo mạng thẻ/sản phẩm/kênh đã phê duyệt.

| Mã | Điều kiện kiểm tra | Kết quả mong đợi |
|---|---|---|
| BANK-CARD-DECL-01 | Thẻ ghi nợ có số dư khả dụng thấp hơn số tiền giao dịch | Decline do thiếu khả dụng; không tạo hold mới hoặc ghi Nợ |
| BANK-CARD-DECL-02 | Số dư sổ cái đủ nhưng có hold/phong tỏa làm khả dụng thiếu | Dựa trên khả dụng; thông báo đúng nguyên nhân ở mức được phép |
| BANK-CARD-DECL-03 | Tài khoản không có thấu chi và giao dịch vượt khả dụng | Decline; không tự tạo thấu chi |
| BANK-CARD-DECL-04 | Hạn mức thấu chi có hiệu lực nhưng phần còn lại không đủ | Decline theo hạn mức còn lại; không dùng hạn mức hết hiệu lực |
| BANK-CARD-DECL-05 | Giao dịch vượt hạn mức từng lần | Decline theo giới hạn; lưu hạn mức áp dụng và mã phản hồi |
| BANK-CARD-DECL-06 | Giao dịch vượt tổng hạn mức ngày | Decline; không tiêu thụ thêm hạn mức giao dịch thành công |
| BANK-CARD-DECL-07 | Thẻ tín dụng không đủ hạn mức khả dụng do dư nợ và hold | Decline; không tăng dư nợ hoặc giảm hạn mức thêm lần nữa |
| BANK-CARD-DECL-08 | Thẻ trả trước không đủ số dư khả dụng | Decline; không ghi Nợ tài khoản nạp tiền |
| BANK-CARD-DECL-09 | Thẻ chưa kích hoạt hoặc đã hết hạn | Decline; thông báo hành động phù hợp |
| BANK-CARD-DECL-10 | Thẻ đã đóng/thay thế | Decline thẻ cũ; không làm thay đổi trạng thái tài khoản tiền gửi |
| BANK-CARD-DECL-11 | Thẻ bị khóa/báo mất | Decline giao dịch mới theo phạm vi khóa; lưu thời điểm hiệu lực |
| BANK-CARD-DECL-12 | Token bị khóa nhưng thẻ vật lý còn hiệu lực | Từ chối token bị khóa; đánh giá thẻ vật lý theo trạng thái riêng |
| BANK-CARD-DECL-13 | Thẻ active nhưng tài khoản nguồn bị khóa ghi Nợ | Decline giao dịch ghi Nợ từ tài khoản bị hạn chế |
| BANK-CARD-DECL-14 | Thẻ phụ đã bị thu hồi quyền | Decline giao dịch mới sau thời điểm thu hồi; giao dịch đã approve trước đó vẫn được đối soát |
| BANK-CARD-DECL-15 | Sai PIN trong giới hạn cho phép | Trả kết quả xác thực không đạt; không ghi Nợ/hold nếu chưa approve |
| BANK-CARD-DECL-16 | Vượt số lần PIN sai và thẻ/PIN bị khóa | Áp dụng trạng thái khóa; yêu cầu xác minh/mở khóa theo quy trình |
| BANK-CARD-DECL-17 | Xác thực 3DS/OTP không đạt trước authorization | Decline/không tiếp tục; không tạo hold |
| BANK-CARD-DECL-18 | Merchant/acquirer từ chối trước khi request tới issuer | Không gán sai nguyên nhân issuer decline; lưu nguồn phản hồi |
| BANK-CARD-DECL-19 | Merchant/MCC/quốc gia không được phép theo sản phẩm | Decline theo quy tắc; không tiết lộ ngưỡng kiểm soát nhạy cảm |
| BANK-CARD-DECL-20 | Giao dịch cần rà soát tuân thủ | Chuyển đúng đơn vị có thẩm quyền; không tự mở khóa trái quyết định |
| BANK-CARD-DECL-21 | Authorization decline xác định | Không tạo hold/bút toán mới; giữ nguyên các hold giao dịch khác |
| BANK-CARD-DECL-22 | Authorization timeout sau khi request đã gửi | Trạng thái unknown; tra cứu mã gốc trước khi retry hoặc tạo lệnh mới |
| BANK-CARD-DECL-23 | Issuer đã approve nhưng phản hồi về merchant bị mất | Chỉ một hold/ủy quyền; không chuyển thành decline chỉ do timeout giao diện |
| BANK-CARD-DECL-24 | Reversal hợp lệ cho authorization đã approve | Giải phóng hold/điều chỉnh hạn mức theo số tiền và mã gốc; không tạo refund giả |
| BANK-CARD-DECL-25 | Merchant void nhưng reversal chưa nhận được | Giữ trạng thái chờ; không tự giải phóng hold khi chưa có căn cứ |
| BANK-CARD-DECL-26 | Clearing đến sau decline nhưng không khớp authorization | Đưa vào đối soát ngoại lệ; không tự động ghi Nợ hoặc bỏ qua |
| BANK-CARD-DECL-27 | Giao dịch offline/stand-in đến clearing | Kiểm tra loại xử lý và quy tắc mạng thẻ; lưu quyết định/trách nhiệm |
| BANK-CARD-DECL-28 | Cùng mã giao dịch bị gửi lại nhiều lần | Trả kết quả gốc; không tạo hold, ghi Nợ, dư nợ hoặc phí lần hai |
| BANK-CARD-DECL-29 | Hai mã giao dịch độc lập cùng số tiền và merchant | Xử lý riêng nếu hai ý định/ủy quyền hợp lệ; không tự gộp |
| BANK-CARD-DECL-30 | Giao dịch thứ hai cùng hóa đơn chỉ thanh toán một lần | Cảnh báo/xác minh theo quy tắc nghĩa vụ; không tự động kết luận chỉ từ số tiền/merchant |
| BANK-CARD-DECL-31 | Hai giao dịch đồng thời mỗi giao dịch 6.000.000 VND, khả dụng 10.000.000 VND | Không chấp nhận tổng hold 12.000.000 VND nếu không có hạn mức hợp lệ |
| BANK-CARD-DECL-32 | Decline do thiếu tiền sau khi có hold cũ 4.000.000 VND | Giữ nguyên hold cũ; không tạo hold cho giao dịch mới; khả dụng không giảm thêm |
| BANK-CARD-DECL-33 | ATM không nhả tiền nhưng authorization đã approve | Tra soát dispense/clearing; không yêu cầu khách hàng rút lại nhiều lần trước khi xác định trạng thái |
| BANK-CARD-DECL-34 | Đối soát cuối ngày authorization/hold/clearing/reversal | Khớp từng mã giao dịch; không có hold/bút toán trùng hoặc khoản unknown không người phụ trách |
| BANK-CARD-DECL-35 | Tải đỉnh theo SLA của kênh | Đạt p95/p99; phản hồi đúng trạng thái; không chấp thuận vượt số dư/hạn mức |
| BANK-CARD-DECL-36 | Tra cứu một giao dịch bị từ chối | Tái dựng được mã gốc, nguồn decline, nguyên nhân nội bộ, số dư/hạn mức và hướng xử lý |

### Ví dụ kiểm tra tổng hợp

Tài khoản thanh toán A có số dư sổ cái 12.000.000 VND, đang có hold 4.000.000 VND từ giao dịch thẻ C1 đã được chấp thuận trước đó. Thẻ C1 liên kết với A; khách hàng thực hiện một giao dịch mới 9.000.000 VND tại merchant M và ngân hàng phát hành trả decline do không đủ số dư khả dụng. Sau đó merchant M gửi lại request của giao dịch mới với cùng mã tham chiếu vì không nhận được phản hồi kịp thời ở kênh của merchant. Cuối cùng, khách hàng thực hiện một giao dịch khác độc lập 2.000.000 VND tại cùng merchant, có mã giao dịch mới và xác nhận riêng. Giả định không có hạn mức thấu chi, không có phí và giao dịch độc lập mới đáp ứng điều kiện còn lại.

Kết quả cần quan sát:

1. Trước giao dịch mới, số dư khả dụng là 8.000.000 VND (12.000.000 trừ hold 4.000.000). Giao dịch 9.000.000 VND bị decline; không tạo hold và không ghi Nợ.
2. Request gửi lại cùng mã của giao dịch 9.000.000 VND phải trả kết quả decline gốc; không tạo giao dịch thứ hai, không giữ thêm tiền và không thu phí lần hai.
3. Hold 4.000.000 VND của giao dịch C1 vẫn còn hiệu lực; decline của giao dịch 9.000.000 VND không được giải phóng hold cũ.
4. Giao dịch độc lập 2.000.000 VND có mã mới được kiểm tra trên khả dụng hiện tại 8.000.000 VND và có thể được approve; nếu được hold, khả dụng còn 6.000.000 VND.
5. Khi giao dịch C1 clearing, hold 4.000.000 VND được chuyển hóa thành bút toán ghi Nợ một lần. Khi giao dịch độc lập 2.000.000 VND clearing, ghi Nợ thêm đúng một lần. Giao dịch decline 9.000.000 VND không có bút toán.
6. Đối soát cuối ngày thể hiện một giao dịch decline với hai request cùng mã, một hold cũ 4.000.000 VND, một giao dịch độc lập 2.000.000 VND và không có ghi Nợ trùng.

Khi nghiệm thu, cần kiểm tra mã phản hồi gốc, trạng thái authorization, số dư sổ cái/khả dụng, hold, mã retry, mã giao dịch độc lập, bút toán clearing và thông báo khách hàng. Chỉ nhìn thông báo “giao dịch thất bại” trên merchant hoặc số dư hiển thị chưa đủ để kết luận giao dịch đã bị từ chối và không có tiền bị giữ.
