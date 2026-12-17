# Thay thế thẻ hết hạn, mất hoặc bị nghi lộ thông tin

## 1. Mục tiêu và phạm vi nghiệp vụ

Thay thế thẻ là nghiệp vụ chấm dứt hoặc hạn chế khả năng sử dụng bộ thông tin thẻ cũ và cấp một thẻ mới cho đúng chủ thể, đúng sản phẩm và đúng quan hệ tài khoản. Nhu cầu thay thế có thể phát sinh do thẻ sắp hết hạn, đã hết hạn, bị mất/đánh cắp, hư hỏng hoặc có dấu hiệu thông tin thẻ bị lộ.

Các trường hợp này không có cùng mức độ rủi ro:

- **Sắp hết hạn/hết hạn:** chủ yếu là duy trì dịch vụ liên tục và thay thông tin thẻ theo chu kỳ.
- **Mất/đánh cắp:** cần khóa phương tiện thanh toán cũ ngay khi xác minh yêu cầu hợp lệ, sau đó cấp lại thẻ.
- **Nghi lộ thông tin:** cần ngăn việc sử dụng thông tin xác thực bị nghi xâm phạm, rà soát giao dịch đáng ngờ và quyết định thay số thẻ/token theo mức độ rủi ro.
- **Hư hỏng:** thay phương tiện vật lý khi thông tin thẻ chưa bị xâm phạm; không mặc nhiên phải thay toàn bộ thông tin thanh toán.

Ngân hàng phải quản lý riêng trạng thái thẻ, tài khoản liên kết, hạn mức, số dư, giao dịch đã được cấp phép, giao dịch chờ ghi sổ, token ví điện tử và thông tin thẻ lưu tại đơn vị chấp nhận thanh toán. Thay thẻ không tự động đóng tài khoản tiền gửi, tất toán dư nợ thẻ tín dụng hoặc xóa các giao dịch đã phát sinh.

Bài này tập trung vào hồ sơ, điều kiện thay thế, khóa thẻ cũ, cấp và kích hoạt thẻ mới, tác động đến số dư/hạn mức, phí, giao dịch đang xử lý, token và đối soát. Không trình bày lại kiến thức BA cơ bản hoặc kỹ thuật hệ thống chung.

## 2. Mô hình nghiệp vụ: thẻ, chủ thẻ và tài khoản

### 2.1. Thẻ không đồng nhất với tài khoản

Một thẻ là phương tiện truy cập dịch vụ thanh toán gắn với một hoặc nhiều quan hệ tài khoản/sản phẩm. Với thẻ ghi nợ, giao dịch thường tác động đến tài khoản thanh toán liên kết. Với thẻ tín dụng, giao dịch sử dụng hạn mức tín dụng và làm phát sinh dư nợ thẻ. Với thẻ trả trước, giao dịch sử dụng số dư đã nạp vào sản phẩm.

| Đối tượng | Thông tin nghiệp vụ | Ý nghĩa khi thay thẻ |
|---|---|---|
| Hồ sơ khách hàng | CIF, định danh, trạng thái KYC và thông tin liên hệ | Xác minh người yêu cầu và điều kiện tiếp tục cung cấp sản phẩm |
| Chủ thẻ chính | Người đứng tên hợp đồng/thẻ chính | Có quyền yêu cầu thay thẻ theo hợp đồng và quy tắc sản phẩm |
| Chủ thẻ phụ | Người được cấp thẻ phụ trên quan hệ của chủ thẻ chính | Quyền yêu cầu thay thẻ phụ theo phân quyền; không mặc nhiên được thay thẻ chính |
| Hồ sơ thẻ | Card ID, loại thẻ, số thẻ được che, ngày hiệu lực/hết hạn, trạng thái | Định danh thẻ cũ và thẻ mới |
| Tài khoản liên kết | Tài khoản tiền gửi, tài khoản thẻ tín dụng hoặc ví trả trước | Nơi phản ánh số dư, dư nợ, khoản giữ và phí |
| Hạn mức | Hạn mức giao dịch, rút tiền, thanh toán hoặc hạn mức tín dụng | Xác định quyền sử dụng sau khi thay thẻ |
| Token thanh toán | Token ví điện tử/thiết bị hoặc token mạng lưới | Có thể cần cập nhật, tạm ngưng hoặc thu hồi khi thay thẻ |
| Thông tin thẻ lưu tại đơn vị chấp nhận | Thẻ dùng cho thanh toán định kỳ/card-on-file | Có thể cần cập nhật qua dịch vụ cập nhật thông tin thẻ hoặc người dùng tự cập nhật |

Một khách hàng có thể có nhiều thẻ trên cùng một tài khoản; một tài khoản có thể liên kết thẻ chính và thẻ phụ. Khóa một thẻ không đồng nghĩa khóa tất cả thẻ hoặc phong tỏa tài khoản. Nếu phát hiện tài khoản ngân hàng số, thông tin đăng nhập hoặc tài khoản tiền gửi bị xâm phạm, phải mở xử lý riêng theo phạm vi rủi ro đó.

### 2.2. Dữ liệu hồ sơ thẻ cần quản lý

Hồ sơ trước và sau thay thế cần có tối thiểu:

- Mã khách hàng và chủ thẻ; quan hệ chủ thẻ chính/phụ nếu có.
- Card ID cũ và Card ID mới.
- Số thẻ được che theo chính sách; không lưu CVV/PIN trong hồ sơ nghiệp vụ thông thường.
- Loại thẻ: ghi nợ, tín dụng, trả trước, nội địa/quốc tế và hạng thẻ.
- Tài khoản/sản phẩm liên kết và đồng tiền thanh toán.
- Ngày phát hành, ngày hiệu lực, ngày hết hạn và thời điểm khóa thẻ cũ.
- Lý do thay: gia hạn, mất, đánh cắp, nghi lộ thông tin, hư hỏng hoặc lý do khác.
- Trạng thái thẻ, trạng thái token và trạng thái giao hàng/kích hoạt.
- Hạn mức và các kiểm soát đã áp dụng.
- Phí thay thế, miễn/giảm phí, người phê duyệt và căn cứ.
- Giao dịch chờ, tranh chấp, hoàn tiền và khoản giữ cần tiếp tục theo dõi.

## 3. Phân loại yêu cầu thay thẻ

### 3.1. Ma trận tình huống

| Lý do | Xử lý thẻ cũ | Thông tin thẻ mới | Kiểm soát chính |
|---|---|---|---|
| Sắp hết hạn | Duy trì sử dụng đến mốc hết hiệu lực theo chính sách; xác định thời điểm ngừng thẻ cũ | Gia hạn hoặc cấp thẻ mới theo chính sách phát hành | Điều kiện gia hạn, địa chỉ nhận, tình trạng tài khoản/sản phẩm |
| Đã hết hạn | Từ chối giao dịch mới theo quy tắc hiệu lực thẻ | Cấp thẻ có thời hạn mới | Không cho phép sử dụng thẻ đã hết hạn; xử lý giao dịch đến muộn riêng |
| Mất thẻ | Khóa/hotlist ngay sau xác minh yêu cầu hợp lệ | Thông thường cấp thông tin thẻ mới | Ngăn giao dịch trái phép, xác minh người yêu cầu |
| Bị đánh cắp | Khóa/hotlist và xem xét khóa token liên quan | Cấp thông tin thẻ mới; có thể thay token | Rủi ro sử dụng thẻ và thiết bị bị mất |
| Nghi lộ số thẻ/CVV hoặc dữ liệu xác thực | Khóa hoặc hạn chế thẻ theo mức độ nghi ngờ; không chờ thẻ vật lý | Cấp số thẻ mới khi cần loại bỏ thông tin bị lộ | Rà soát giao dịch, token, thanh toán định kỳ và thông tin lưu |
| Hư hỏng vật lý | Khóa thẻ cũ khi thẻ mới sẵn sàng hoặc theo quy trình thu hồi | Có thể giữ PAN hoặc cấp PAN mới tùy chính sách | Xác nhận thẻ cũ không bị mất và không có dấu hiệu xâm phạm |
| Thẻ bị nuốt tại ATM | Xác minh ATM, chủ thẻ và khả năng thu hồi an toàn | Trả lại thẻ hoặc thay thẻ theo quy tắc | Không giao thẻ cho người không chứng minh được quyền nhận |

### 3.2. Gia hạn định kỳ

Trước ngày hết hạn, ngân hàng xác định thẻ có đủ điều kiện gia hạn hay không. Các điều kiện có thể gồm:

- Hồ sơ khách hàng còn hợp lệ và đáp ứng yêu cầu cập nhật thông tin.
- Tài khoản liên kết còn hoạt động và không có căn cứ chấm dứt sản phẩm.
- Hợp đồng thẻ chưa bị chấm dứt; không có yêu cầu đóng thẻ đang chờ.
- Thẻ không bị khóa do gian lận, vi phạm điều kiện hoặc yêu cầu của cơ quan có thẩm quyền.
- Chủ thẻ vẫn đủ điều kiện theo chính sách sản phẩm.

Nếu không đủ điều kiện gia hạn, ngân hàng phải thông báo lý do trong phạm vi được phép và hướng dẫn khách xử lý tài khoản/dư nợ/giao dịch còn tồn. Không phát hành thẻ mới chỉ dựa trên việc thẻ cũ sắp hết hạn.

Thời điểm thẻ mới có hiệu lực và thẻ cũ hết hiệu lực phải được xác định rõ. Tùy sản phẩm, hai thẻ có thể có khoảng thời gian chuyển tiếp hoặc thẻ cũ hết hiệu lực ngay khi thẻ mới được kích hoạt. Không để hai thẻ cùng có quyền giao dịch ngoài chính sách đã phê duyệt.

### 3.3. Mất hoặc bị đánh cắp

Khi khách báo mất/đánh cắp, mục tiêu đầu tiên là ngăn thẻ cũ tiếp tục tạo giao dịch trái phép. Sau khi xác minh người báo mất, ngân hàng cần khóa thẻ trên các kênh chấp nhận theo phạm vi sản phẩm và lưu thời điểm hiệu lực của lệnh khóa.

Ngân hàng phải làm rõ:

- Thẻ vật lý mất hay thiết bị có ví điện tử cũng mất?
- Chủ thẻ còn giữ điện thoại/thiết bị đã đăng ký không?
- Có giao dịch không nhận diện được trước hoặc sau thời điểm báo mất không?
- Thẻ phụ hoặc token khác có bị ảnh hưởng không?
- Có cần thay PAN hay chỉ thay phương tiện vật lý?
- Khách có yêu cầu cấp thẻ khẩn cấp hoặc đổi địa chỉ giao nhận không?

Không chờ cấp thẻ mới xong mới khóa thẻ đã mất. Nếu thẻ được tìm thấy sau khi đã hotlist, không tự mở lại; chỉ xử lý mở khóa nếu quy tắc cho phép và xác minh được thẻ chưa bị xâm phạm. Với thẻ bị đánh cắp hoặc nghi lộ thông tin, thông thường phải giữ trạng thái chặn và phát hành thông tin mới.

### 3.4. Nghi lộ thông tin thẻ

Nghi lộ thông tin có thể xuất phát từ giao dịch bất thường, cảnh báo của tổ chức thẻ, đơn vị chấp nhận, thiết bị thanh toán, lộ dữ liệu tại bên thứ ba hoặc thông báo của khách hàng.

Ngân hàng cần phân loại dữ liệu có thể bị lộ:

- Số thẻ và ngày hết hạn.
- Mã xác thực giao dịch trực tuyến.
- PIN hoặc dữ liệu xác thực tại ATM/POS.
- Token ví điện tử hoặc thông tin thiết bị.
- Tài khoản ngân hàng số, mật khẩu hoặc phương thức xác thực khác.

Nếu chỉ phương tiện vật lý hư hỏng nhưng không có dấu hiệu lộ dữ liệu, có thể thay thẻ vật lý theo quy trình. Nếu PAN hoặc dữ liệu xác thực bị nghi lộ, cần đánh giá việc thay PAN và thu hồi token liên quan. Nếu tài khoản ngân hàng số bị xâm phạm, khóa thẻ đơn lẻ là chưa đủ; phải xử lý thêm quyền truy cập và các phương tiện xác thực liên quan.

## 4. Xác minh yêu cầu và thẩm quyền

### 4.1. Xác minh người yêu cầu

Yêu cầu thay thẻ có thể đến từ quầy, tổng đài, ngân hàng số hoặc kênh hỗ trợ được phê duyệt. Ngân hàng phải xác minh người yêu cầu có quyền quản lý thẻ:

- Chủ thẻ chính yêu cầu thay thẻ chính.
- Chủ thẻ phụ yêu cầu thay thẻ phụ trong phạm vi quyền được cấp.
- Người đại diện hợp pháp thực hiện theo hồ sơ và phạm vi đại diện.
- Với thẻ doanh nghiệp, người yêu cầu phải có quyền theo danh sách người được ủy quyền/quy chế doanh nghiệp.
- Yêu cầu do ngân hàng chủ động gia hạn phải có căn cứ sản phẩm và thông báo theo quy định.

Không coi người đang giữ thẻ hoặc biết một số thông tin in trên thẻ là người có quyền yêu cầu thay. Khi yêu cầu đến từ kênh có dấu hiệu bị chiếm quyền, phải áp dụng bước xác minh tăng cường trước khi thay đổi địa chỉ nhận hoặc cấp lại thông tin thẻ.

### 4.2. Phê duyệt theo loại thay thế

| Tình huống | Quyền xử lý thường lệ | Trường hợp cần cấp duyệt |
|---|---|---|
| Gia hạn tự động | Theo quy tắc phát hành định kỳ | Hồ sơ thiếu điều kiện, ngoại lệ sản phẩm hoặc miễn phí |
| Mất thẻ | Nhân viên/kênh có quyền khóa khẩn cấp sau xác thực | Hoàn phí, cấp khẩn cấp hoặc yêu cầu ngoại lệ |
| Nghi lộ thông tin | Bộ phận kiểm soát có quyền khóa ngay theo cảnh báo | Mở lại thẻ, bỏ cảnh báo hoặc xử lý giao dịch nghi gian lận |
| Thay thẻ hư hỏng | Theo biểu phí và điều kiện sản phẩm | Miễn phí ngoài chính sách hoặc cấp lại nhiều lần |
| Thẻ doanh nghiệp/thẻ phụ | Theo người đại diện và phân quyền | Thay đổi chủ thẻ, tài khoản liên kết hoặc hạn mức |

Khóa khẩn cấp để bảo vệ khách hàng cần có quyền thực hiện nhanh và ghi lại lý do, người thao tác, thời điểm. Mở lại thẻ, điều chỉnh hạn mức hoặc ghi nhận hoàn phí là các hành động riêng có thể cần cấp phê duyệt khác.

### 4.3. Thông tin phải xác nhận trước khi phát hành

- Lý do thay và tình trạng thẻ cũ.
- Loại thẻ, hạng thẻ, đồng tiền và tài khoản liên kết.
- Địa chỉ/kênh nhận thẻ đã được xác thực.
- Có giữ nguyên PAN hay phát hành PAN mới theo chính sách.
- Phí phát hành lại và điều kiện miễn/giảm.
- Hạn mức và quyền giao dịch sau thay thế.
- Tình trạng token, thiết bị và thanh toán định kỳ.
- Giao dịch đang chờ, khoản giữ, tranh chấp hoặc hoàn tiền.

## 5. Khóa thẻ cũ và quản lý thẻ mới

### 5.1. Trạng thái thẻ

Một bộ trạng thái tham khảo:

| Trạng thái | Ý nghĩa | Quyền giao dịch |
|---|---|---|
| **ACTIVE** | Thẻ đang hoạt động | Được phép theo hạn mức/kiểm soát |
| **EXPIRING** | Sắp đến hạn hết hiệu lực | Hoạt động đến mốc đã cấu hình |
| **EXPIRED** | Đã hết hạn | Không chấp nhận giao dịch mới theo quy tắc |
| **TEMP_BLOCKED** | Tạm khóa có thể xem xét mở lại | Không cho phép giao dịch trong phạm vi khóa |
| **HOTLISTED** | Báo mất/đánh cắp hoặc chặn vĩnh viễn | Từ chối giao dịch mới |
| **COMPROMISED** | Nghi lộ dữ liệu thẻ | Chặn hoặc hạn chế theo quyết định rủi ro |
| **REISSUE_PENDING** | Đang xử lý cấp lại | Không sử dụng thẻ cũ nếu đã khóa |
| **ISSUED** | Thẻ mới đã được phát hành | Chưa được sử dụng nếu cần kích hoạt |
| **IN_DELIVERY** | Đang giao | Chưa kích hoạt |
| **DELIVERED** | Đã giao cho người nhận | Chờ kích hoạt nếu sản phẩm yêu cầu |
| **ACTIVATION_PENDING** | Đã xác minh yêu cầu kích hoạt | Chưa có quyền giao dịch cho tới khi hoàn tất |
| **ACTIVE_NEW** | Thẻ mới đã kích hoạt | Được phép theo hạn mức và kiểm soát |
| **CLOSED** | Thẻ đã chấm dứt | Không được sử dụng |

Trạng thái HOTLISTED hoặc COMPROMISED không được chuyển về ACTIVE chỉ vì khách tìm lại thẻ hoặc cảnh báo tạm thời không còn xuất hiện. Việc mở lại phải tuân thủ quy tắc sản phẩm, kiểm tra rủi ro và thẩm quyền.

### 5.2. Thời điểm khóa thẻ cũ

- Mất/đánh cắp: khóa ngay sau xác minh yêu cầu hợp lệ; không chờ thẻ mới.
- Nghi lộ dữ liệu: khóa/hạn chế theo mức độ và chính sách ứng phó; nếu rủi ro cao thì chặn ngay.
- Hết hạn: thẻ cũ tự hết hiệu lực tại mốc quy định; không gia hạn quyền sử dụng chỉ vì thẻ mới giao chậm.
- Hư hỏng: xác định có thể tiếp tục sử dụng thẻ cũ hay cần khóa khi cấp thẻ mới; thu hồi/thanh lý thẻ cũ theo quy trình.

Lưu thời điểm khóa chính xác để phân biệt giao dịch được cấp phép trước khi khóa, giao dịch phát sinh sau khi khóa và giao dịch được gửi đến muộn. Một giao dịch có thể được cấp phép trước thời điểm khóa nhưng clearing đến sau; không được từ chối hạch toán chỉ vì thẻ đã bị khóa sau đó.

### 5.3. Thẻ mới và quan hệ với thẻ cũ

Hồ sơ thẻ mới phải liên kết với thẻ cũ bằng mã yêu cầu thay thế và lý do. Ngân hàng cần xác định rõ:

- Thẻ mới giữ nguyên hay thay PAN.
- Ngày hiệu lực và ngày hết hạn mới.
- Thời điểm thẻ mới được kích hoạt.
- Thời điểm thẻ cũ bị đóng/hotlist.
- Tài khoản và sản phẩm liên kết.
- Hạn mức và kiểm soát được kế thừa hay phải thiết lập lại.
- Token nào được cập nhật, token nào bị thu hồi.

Không tự động sao chép mọi quyền từ thẻ cũ nếu lý do thay là gian lận hoặc nghi lộ thông tin. Hạn mức đặc biệt, quyền thanh toán trực tuyến, giao dịch quốc tế, rút tiền mặt và các kiểm soát rủi ro phải được đánh giá theo chính sách.

## 6. Tác động đến số dư, dư nợ và hạn mức

### 6.1. Thay thẻ không làm thay đổi số dư tài khoản

Việc khóa thẻ cũ và phát hành thẻ mới tự thân không tạo bút toán ghi Nợ hoặc ghi Có vào tài khoản tiền gửi. Nếu tài khoản A có 30.000.000 VND, việc thay thẻ không làm số dư thành 0, không chuyển tiền sang tài khoản mới và không giải phóng các khoản giữ đang tồn tại.

Với thẻ ghi nợ:

- Tài khoản thanh toán liên kết tiếp tục là nơi ghi nhận giao dịch mua hàng/rút tiền.
- Thay thẻ không đổi chủ tài khoản, số dư ghi sổ hoặc số dư khả dụng, trừ phí và giao dịch độc lập.
- Khoản giữ từ giao dịch đã được cấp phép vẫn phải được theo dõi đến khi giải phóng hoặc ghi sổ.

Với thẻ tín dụng:

- Dư nợ đã phát sinh vẫn thuộc hợp đồng/tài khoản thẻ tín dụng.
- Hạn mức tín dụng không tự được khôi phục khi thay thẻ.
- Giao dịch trả góp, lãi, phí, thanh toán tối thiểu và lịch sao kê tiếp tục theo hợp đồng.
- Thẻ mới truy cập cùng quan hệ tín dụng nếu được cấp lại trên cùng tài khoản thẻ.

Với thẻ trả trước, số dư còn lại tiếp tục thuộc sản phẩm trả trước; thay phương tiện thẻ không tự tạo số dư nạp mới.

### 6.2. Giao dịch được cấp phép nhưng chưa ghi sổ

Một giao dịch thẻ thường có bước cấp phép (authorization) và bước ghi sổ/clearing (presentment). Khi thay thẻ, cần phân biệt:

- **Đã cấp phép, chưa ghi sổ:** khoản giữ có thể vẫn làm giảm số dư khả dụng hoặc hạn mức còn lại.
- **Đã ghi sổ:** giao dịch đã làm thay đổi số dư tài khoản hoặc dư nợ thẻ.
- **Đã đảo/giải phóng:** khoản giữ hoặc giao dịch được điều chỉnh theo thông điệp đảo.
- **Giao dịch đến muộn:** đơn vị chấp nhận gửi presentment sau khi thẻ đã bị khóa/thay; phải đối chiếu với mã cấp phép gốc và quy tắc hệ thống.

Khóa thẻ không tự động hủy mọi authorization còn mở. Ngân hàng phải tiếp tục xử lý presentment/void/reversal theo giao dịch gốc. Không xóa khoản giữ chỉ vì PAN cũ đã bị hotlist.

### 6.3. Ví dụ thẻ ghi nợ

Tài khoản thanh toán A có số dư ghi sổ 30.000.000 VND. Trước khi báo mất thẻ, khách đã được cấp phép một giao dịch mua hàng 2.000.000 VND nhưng giao dịch chưa ghi sổ. Giả sử khoản giữ đã làm số dư khả dụng giảm:

| Sự kiện | Số dư ghi sổ | Số dư khả dụng (giản lược) |
|---|---:|---:|
| Ban đầu | 30.000.000 | 30.000.000 |
| Authorization 2.000.000 | 30.000.000 | 28.000.000 |
| Khóa thẻ cũ và yêu cầu thay | 30.000.000 | 28.000.000 |
| Phát hành/kích hoạt thẻ mới | 30.000.000 | 28.000.000 |
| Presentment được ghi sổ | 28.000.000 | 28.000.000 sau khi tất toán khoản giữ |

Ví dụ giả định không có giao dịch khác. Thay thẻ không tạo thêm khoản trừ 2 triệu. Khi presentment được ghi sổ, khoản giữ tương ứng được tất toán; không trừ 2 triệu lần thứ hai ngoài bút toán ghi sổ đúng của giao dịch.

### 6.4. Ví dụ thẻ tín dụng

Thẻ tín dụng có hạn mức 50.000.000 VND, dư nợ hiện tại 12.000.000 VND và giao dịch đã cấp phép nhưng chưa ghi sổ 3.000.000 VND. Theo cách tính giản lược, hạn mức khả dụng còn 35.000.000 VND. Khi thay thẻ do nghi lộ thông tin:

- Dư nợ 12 triệu vẫn còn.
- Khoản authorization 3 triệu vẫn được theo dõi theo giao dịch gốc.
- Hạn mức khả dụng không tự tăng về 50 triệu.
- Thẻ mới được liên kết với cùng tài khoản tín dụng nếu hồ sơ cấp lại quy định như vậy.
- Presentment hợp lệ sau đó tiếp tục làm tăng dư nợ theo quy trình.

Thay thẻ không phải là điều chỉnh dư nợ hoặc tăng hạn mức tín dụng.

## 7. Phí thay thế và bút toán

### 7.1. Điều kiện thu phí

Phí có thể khác theo lý do:

- Gia hạn định kỳ: thường theo chính sách phát hành/gia hạn của sản phẩm.
- Mất/đánh cắp: có thể thu phí thay thế; một số trường hợp được miễn theo chính sách.
- Nghi lộ thông tin do sự cố tại ngân hàng/đối tác: có thể miễn phí theo quyết định xử lý rủi ro.
- Hư hỏng: có thể thu phí nếu lỗi do khách hoặc miễn phí theo điều kiện bảo hành/sản phẩm.
- Thay nhiều lần trong thời gian ngắn: có thể yêu cầu phê duyệt ngoại lệ.

Phải xác định bên chịu phí, biểu phí, thời điểm thu và tài khoản thu. Không thu phí thay thẻ hai lần khi khách gửi lại cùng yêu cầu do lỗi kênh.

### 7.2. Bút toán phí thay thẻ ghi nợ

Ví dụ ngân hàng thu phí thay thẻ 50.000 VND từ tài khoản tiền gửi của khách:

| Tài khoản kế toán | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Tiền gửi khách hàng | 50.000 | |
| Thu nhập phí dịch vụ | | 50.000 |

Nếu phí được miễn, không phát sinh bút toán thu phí. Nếu thu phí nhưng sau đó được duyệt hoàn, phải có bút toán hoàn phí riêng tham chiếu yêu cầu thay thẻ.

### 7.3. Bút toán phí thẻ tín dụng

Nếu phí thay thẻ được ghi vào tài khoản thẻ tín dụng theo hợp đồng, ví dụ 50.000 VND:

| Tài khoản kế toán | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Phải thu thẻ tín dụng/dư nợ khách hàng | 50.000 | |
| Thu nhập phí dịch vụ | | 50.000 |

Dư nợ tăng 50.000 VND và hạn mức khả dụng giảm tương ứng theo cách tính của sản phẩm. Không ghi nhận phí thay thẻ như một giao dịch mua hàng của chủ thẻ.

### 7.4. Không phát sinh bút toán gốc khi chỉ thay phương tiện

Các hành động khóa thẻ, tạo Card ID mới, cá thể hóa, gửi thẻ và kích hoạt không tự làm tăng/giảm số dư tài khoản tiền gửi hoặc dư nợ gốc. Chỉ các giao dịch tài chính độc lập như phí, authorization/presentment, hoàn tiền, điều chỉnh hoặc thanh toán dư nợ mới tạo biến động số dư.

## 8. Giao dịch đang chờ, hoàn tiền và ghi sổ đến muộn

### 8.1. Authorization trước khi khóa

Giao dịch được cấp phép trước thời điểm khóa có thể được đơn vị chấp nhận gửi ghi sổ sau đó. Ngân hàng phải đối chiếu:

- Mã cấp phép, số tiền, đồng tiền và thời điểm.
- PAN/token đã được dùng tại thời điểm cấp phép.
- Thời điểm khóa thẻ cũ.
- Mã giao dịch/đơn vị chấp nhận và loại giao dịch.
- Có thông điệp đảo/void hoặc điều chỉnh số tiền hay không.

Nếu giao dịch hợp lệ theo authorization gốc, việc thẻ bị khóa sau đó không tự động làm giao dịch vô hiệu. Nếu khách không nhận diện giao dịch, xử lý tranh chấp/gian lận theo quy trình riêng; không tự ghi Có lại tiền chỉ dựa trên lời báo mất thẻ.

### 8.2. Giao dịch không tiếp xúc/offline

Một số giao dịch có thể được chấp nhận theo quy tắc ngoại tuyến hoặc được chuyển đến hệ thống phát hành chậm. Ngân hàng cần áp dụng quy tắc rủi ro và trách nhiệm của tổ chức thanh toán tương ứng. Thời điểm nhận presentment muộn không thay đổi sự kiện khách đã báo mất; tuy nhiên, không được tự kết luận mọi giao dịch sau thời điểm khóa đều không có nghĩa vụ thanh toán.

Hồ sơ phải lưu thời điểm báo mất, thời điểm hotlist có hiệu lực theo hệ thống, thời điểm giao dịch tại đơn vị chấp nhận (nếu có) và thời điểm nhận clearing.

### 8.3. Hoàn tiền về thẻ cũ

Đơn vị chấp nhận có thể gửi hoàn tiền tham chiếu giao dịch mua hàng ban đầu và thông tin thẻ đã dùng lúc thanh toán. Khi thẻ cũ đã thay:

- Ngân hàng cần tra cứu giao dịch gốc, tài khoản/sản phẩm liên kết và quan hệ thẻ cũ-thẻ mới.
- Khoản hoàn phải được ghi nhận theo đúng tài khoản hoặc dư nợ của giao dịch gốc.
- Nếu PAN cũ được thay bằng PAN mới, việc định tuyến hoàn tiền phụ thuộc cơ chế của tổ chức thẻ, đơn vị xử lý và hệ thống phát hành; không giả định mọi khoản hoàn tự động đến đúng thẻ mới.
- Nếu không tự động khớp được, đưa vào tài khoản chờ/tra soát và xác minh trước khi phân phối.

Với thẻ tín dụng, khoản hoàn thường điều chỉnh dư nợ/số dư có của tài khoản thẻ theo quy tắc sản phẩm. Với thẻ ghi nợ, khoản hoàn được ghi nhận vào tài khoản liên kết khi giao dịch hoàn hợp lệ. Không ghi Có hai lần vì vừa nhận hoàn theo PAN cũ vừa nhận thông báo cập nhật theo PAN mới.

### 8.4. Tranh chấp giao dịch không được nhận diện

Khi khách báo mất thẻ hoặc nghi lộ thông tin, có thể đồng thời phát sinh yêu cầu tra soát giao dịch. Ngân hàng cần phân loại từng giao dịch:

- Khách xác nhận đã thực hiện.
- Khách không nhận diện và yêu cầu tra soát.
- Giao dịch cấp phép trước khi báo mất nhưng ghi sổ sau.
- Giao dịch phát sinh sau thời điểm hotlist.
- Giao dịch định kỳ hoặc giao dịch do merchant-initiated transaction.

Không gộp toàn bộ giao dịch sau ngày báo mất thành một khoản tranh chấp. Mỗi giao dịch phải có mã, số tiền, thời điểm, chứng từ và kết quả riêng. Khoản hoàn/chargeback chỉ được ghi nhận theo trạng thái và quy tắc của quy trình tranh chấp.

## 9. Token, ví điện tử và thanh toán định kỳ

### 9.1. Token thiết bị

Thẻ có thể được liên kết với ví điện tử hoặc thiết bị thông qua token thay cho PAN. Khi thay thẻ:

- Token có thể được cập nhật thông tin thẻ mới qua dịch vụ quản lý token nếu chính sách cho phép.
- Token trên thiết bị bị mất/đánh cắp hoặc có dấu hiệu bị chiếm quyền phải được tạm ngưng/thu hồi.
- Token không bị ảnh hưởng có thể tiếp tục hoạt động nếu ngân hàng và tổ chức token xác nhận an toàn.
- Cần lưu token reference, thiết bị, trạng thái, thời điểm suspend/resume/delete và kết quả từ đơn vị cung cấp token.

Không mặc định khóa PAN sẽ tự động thu hồi mọi token; cũng không mặc định mọi token phải được giữ lại khi nghi lộ thông tin. Quyết định phụ thuộc loại sự cố và chính sách quản trị token.

### 9.2. Thẻ lưu tại đơn vị chấp nhận và thanh toán định kỳ

Một số đơn vị chấp nhận lưu thông tin thẻ để thu phí định kỳ, đăng ký dịch vụ hoặc thanh toán một chạm. Sau khi thay PAN/ngày hết hạn, giao dịch tiếp theo có thể thất bại nếu thông tin lưu không được cập nhật.

Ngân hàng cần xác định:

- Dịch vụ cập nhật thông tin thẻ tự động có áp dụng cho sản phẩm và lý do thay thế không.
- Giao dịch recurring/card-on-file có tiếp tục được phép theo sự đồng ý và trạng thái của khách không.
- Thẻ mất/nghi lộ thông tin có cần chặn merchant token hoặc credential-on-file cũ không.
- Khách cần tự cập nhật thông tin tại đơn vị chấp nhận nào.
- Giao dịch định kỳ đến trong giai đoạn chuyển đổi được xử lý theo mã tham chiếu và chính sách nào.

Việc cập nhật thông tin cho merchant không thay thế xác minh sự đồng ý của khách và không được dùng để tiếp tục giao dịch khi thẻ bị chặn do gian lận.

### 9.3. Phạm vi ảnh hưởng của khóa

| Hành động | Thẻ vật lý | Token thiết bị | Tài khoản liên kết |
|---|---|---|---|
| Khóa riêng PAN do mất thẻ | Chặn giao dịch theo PAN | Kiểm tra và xử lý token liên quan | Vẫn hoạt động nếu không có căn cứ khóa tài khoản |
| Thu hồi token thiết bị mất | Thẻ vật lý có thể vẫn hoạt động nếu an toàn | Token bị chặn | Không tự thay đổi số dư/tài khoản |
| Thay PAN do nghi lộ thông tin | PAN cũ bị chặn | Cập nhật/thu hồi theo đánh giá rủi ro | Giữ quan hệ tài khoản nếu sản phẩm cho phép |
| Phong tỏa tài khoản do nghi tài khoản bị chiếm quyền | Có thể phải khóa mọi thẻ liên quan | Có thể thu hồi nhiều token | Hạn chế tài khoản theo căn cứ riêng |

## 10. Quy trình thay thế từ tiếp nhận đến kích hoạt

### 10.1. Tiếp nhận và xác minh

1. Nhận yêu cầu hoặc cảnh báo gia hạn/thay thế.
2. Xác thực chủ thẻ/người đại diện và quyền yêu cầu.
3. Tra cứu đúng hồ sơ thẻ, loại thẻ, tài khoản/sản phẩm liên kết và trạng thái hiện tại.
4. Xác định lý do thay, mức độ rủi ro và phạm vi thẻ/token bị ảnh hưởng.
5. Kiểm tra điều kiện gia hạn, tình trạng tài khoản, dư nợ và các hạn chế sản phẩm.
6. Kiểm tra giao dịch chờ, tranh chấp, khoản giữ và thanh toán định kỳ.
7. Xác định có giữ PAN hay cấp PAN mới, phí và cấp phê duyệt.

### 10.2. Khóa hoặc chấm dứt thẻ cũ

Với mất/đánh cắp/nghi lộ thông tin, khóa thẻ ngay theo quyền khẩn cấp sau xác minh. Với gia hạn/hư hỏng, áp dụng thời điểm khóa theo chính sách chuyển tiếp. Ghi nhận:

- Mã yêu cầu và lý do khóa.
- Người/kênh yêu cầu hoặc nguồn cảnh báo.
- Thời điểm tiếp nhận, thời điểm hotlist có hiệu lực và xác nhận từ hệ thống phát hành.
- Phạm vi khóa PAN, token, giao dịch trực tuyến, ATM/POS và các kênh liên quan.
- Các giao dịch đang chờ và khoản giữ phải tiếp tục xử lý.

### 10.3. Phát hành và giao thẻ mới

Ngân hàng tạo hồ sơ thẻ mới gắn với yêu cầu thay thế, áp dụng sản phẩm/hạng thẻ được duyệt, xác định PAN và thời hạn mới, cá thể hóa và chuyển giao theo kênh an toàn. Địa chỉ giao phải được xác minh; yêu cầu đổi địa chỉ ngay sau khi báo mất/nghi lộ thông tin cần kiểm tra tăng cường.

Thẻ mới ở trạng thái chưa kích hoạt cho tới khi đáp ứng điều kiện nhận và xác thực. Nếu giao thất bại, thẻ không được tự chuyển sang trạng thái hoạt động; xử lý hoàn trả, lưu kho hoặc tiêu hủy theo quy trình.

### 10.4. Kích hoạt và xác nhận quyền sử dụng

Khi khách nhận thẻ, ngân hàng xác thực qua kênh được phép và cập nhật trạng thái. Trước khi chuyển sang ACTIVE_NEW, kiểm tra:

- Thẻ mới thuộc đúng chủ thẻ và đúng tài khoản/sản phẩm.
- Thẻ cũ đã được khóa/đóng theo thời điểm chính sách.
- Hạn mức, quyền giao dịch và các kiểm soát đã được áp dụng.
- Token được cập nhật/thu hồi đúng quyết định.
- Không có yêu cầu giữ hoặc cảnh báo rủi ro chưa giải quyết.
- Phí thay thẻ đã thu/miễn đúng chính sách.

Thông báo khách về thời điểm sử dụng, hạn mức, kênh được phép và những thông tin cần cập nhật tại đơn vị chấp nhận. Không gửi PIN/CVV hoặc dữ liệu nhạy cảm qua kênh không được phép.

## 11. Đối soát vòng đời thẻ

### 11.1. Đối soát hồ sơ thẻ

Mỗi yêu cầu thay thế phải có một hồ sơ liên kết:

- Mã yêu cầu thay thế.
- Card ID cũ và Card ID mới.
- Chủ thẻ, loại thẻ, tài khoản liên kết.
- Lý do thay, người yêu cầu và phê duyệt.
- Thời điểm khóa thẻ cũ, phát hành, giao và kích hoạt thẻ mới.
- Trạng thái token và merchant updater nếu có.
- Phí thu/miễn và bút toán.
- Giao dịch chờ, tranh chấp, hoàn tiền và khoản giữ.

### 11.2. Đối soát giữa hệ thống phát hành và hệ thống xử lý giao dịch

Ngân hàng phải đối chiếu danh sách thẻ active/hotlist/expired giữa hệ thống quản lý thẻ và đơn vị xử lý giao dịch. Nếu hệ thống phát hành đã hotlist nhưng hệ thống xử lý vẫn chấp nhận giao dịch mới, phải đưa vào ngoại lệ và xác định giao dịch, thời điểm, kênh và trách nhiệm.

Các chỉ tiêu cần đối chiếu:

- Số thẻ yêu cầu thay, số đã phát hành, số giao thành công và số kích hoạt.
- Thẻ cũ đã hotlist nhưng vẫn có giao dịch authorization/presentment.
- Token được cập nhật, tạm ngưng hoặc thu hồi.
- Giao dịch pending, reversal, presentment muộn và refund về PAN cũ.
- Phí thay thẻ đã thu, miễn, hoàn và các bút toán liên quan.
- Thẻ mới giao không thành công, tồn kho hoặc đã tiêu hủy.

### 11.3. Đối soát số dư và hạn mức

Thay thẻ không được tạo chênh lệch số dư. Cuối ngày cần kiểm tra:

- Tài khoản tiền gửi không có bút toán gốc ngoài phí và giao dịch thẻ thực tế.
- Dư nợ/hạn mức tín dụng không bị reset do phát hành Card ID mới.
- Khoản giữ từ authorization cũ còn đúng số tiền và đúng thời hạn.
- Presentment được khớp với authorization gốc hoặc xử lý theo quy tắc giao dịch đến muộn.
- Hoàn tiền được ghi nhận một lần vào đúng tài khoản/sản phẩm.
- Không có giao dịch được ghi nhận hai lần do PAN cũ và PAN mới cùng tham chiếu một khoản.

## 12. Ngoại lệ thường gặp

| Tình huống | Cách xử lý | Dấu vết cần lưu |
|---|---|---|
| Thẻ sắp hết hạn nhưng khách hàng không còn đủ điều kiện sản phẩm | Dừng gia hạn và thông báo theo quy định; xử lý số dư/dư nợ còn lại | Điều kiện không đạt, thời điểm và người duyệt |
| Thẻ đã hết hạn nhưng thẻ mới chưa giao | Từ chối giao dịch mới bằng thẻ cũ; đẩy nhanh giao thẻ theo cam kết | Ngày hết hạn, trạng thái phát hành và giao nhận |
| Khách báo mất thẻ khi đang có giao dịch pending | Hotlist thẻ; giữ khoản authorization và tra soát giao dịch riêng | Thời điểm cấp phép, báo mất và khóa |
| Thẻ bị tìm lại sau hotlist | Không tự mở; đánh giá có cần phát hành mới | Lý do hotlist, yêu cầu mở lại và phê duyệt |
| Nghi lộ PAN nhưng khách chỉ yêu cầu thay thẻ vật lý | Đánh giá rủi ro; thay PAN nếu dữ liệu có thể bị sử dụng trái phép | Cảnh báo, quyết định và phạm vi khóa |
| Token ví điện tử vẫn active sau khi PAN bị khóa | Tra soát nhà cung cấp token; suspend/revoke theo rủi ro | Token reference, thiết bị và ACK |
| Thẻ mới giao sai người/địa chỉ | Khóa hoặc giữ thẻ chưa kích hoạt; xác minh và phát hành/giao lại | Biên bản giao nhận và người xử lý |
| Giao thẻ thất bại | Giữ trạng thái chưa kích hoạt; xử lý hoàn kho/tiêu hủy | Mã vận đơn, trạng thái và biên bản |
| Presentment đến sau khi thẻ bị khóa | Đối chiếu authorization gốc và thời điểm; xử lý theo quy tắc | Mã cấp phép, thời điểm giao dịch/khóa/clearing |
| Hoàn tiền về PAN cũ | Tra cứu quan hệ thẻ cũ-mới và giao dịch gốc; ghi đúng một lần | ARN/reference, PAN che, mã giao dịch gốc |
| Thanh toán định kỳ thất bại sau thay PAN | Hướng dẫn cập nhật thông tin; kiểm tra updater nếu có | Merchant, token/card-on-file và kết quả |
| Thẻ tín dụng bị thay nhưng dư nợ đang có | Giữ nguyên dư nợ, lịch sao kê và trả góp | Tài khoản tín dụng, dư nợ và kế hoạch trả |
| Phí thay thẻ bị thu hai lần do khách gửi lại yêu cầu | Đối chiếu mã yêu cầu; hoàn khoản thu trùng theo phê duyệt | Hai lần truyền, một yêu cầu và bút toán phí |
| Hai yêu cầu thay thẻ độc lập cho hai thẻ phụ | Xử lý theo từng Card ID và quyền chủ thẻ | Mã yêu cầu, Card ID và phê duyệt riêng |
| Giao dịch trái phép sau thời điểm báo mất | Mở hồ sơ tra soát/gian lận, đối chiếu thời điểm hotlist và quy tắc trách nhiệm | Giao dịch, chứng cứ và kết luận |
| Tài khoản liên kết bị phong tỏa | Đánh giá quyền ghi Nợ/ghi Có; thay thẻ không gỡ phong tỏa | Căn cứ phong tỏa và phạm vi tài khoản |

## 13. Tải cao, độ trễ và tính đúng của số dư

Trong các đợt gia hạn thẻ hàng loạt, sự cố lộ dữ liệu hoặc chiến dịch thay thẻ, lượng yêu cầu có thể tăng nhanh. Ngân hàng cần đặt SLA riêng cho:

- Tiếp nhận và xác thực yêu cầu.
- Khóa/hotlist thẻ mất hoặc nghi lộ thông tin.
- Đồng bộ trạng thái chặn tới hệ thống xử lý giao dịch và tổ chức token.
- Phát hành, cá thể hóa, giao và kích hoạt thẻ mới.
- Tra cứu giao dịch pending, presentment muộn và hoàn tiền.
- Xử lý tranh chấp và sai lệch giữa thẻ cũ/thẻ mới.

Có thể đặt mục tiêu tham chiếu p95 không quá 1 giây cho tra cứu trạng thái thẻ nội bộ và p95 không quá 5 giây cho xác nhận yêu cầu khóa trên các hệ thống nội bộ sau khi đã xác thực. Đây chỉ là giả định xây dựng SLA; mốc chính thức phụ thuộc tuyến kết nối, tổ chức xử lý và mức độ khẩn cấp. Thời gian giao thẻ vật lý cần SLA riêng theo địa bàn/kênh.

Khi tải cao:

- Ưu tiên xử lý khóa thẻ mất/nghi lộ thông tin theo quy trình khẩn cấp.
- Không trì hoãn hotlist chỉ vì chưa phát hành được thẻ mới.
- Không để nhiều yêu cầu retry cùng mã tạo nhiều Card ID hoặc thu phí nhiều lần.
- Hai yêu cầu thay thẻ riêng cho hai Card ID phải được xử lý độc lập.
- Không reset số dư, dư nợ, hạn mức hoặc khoản giữ khi đổi Card ID/PAN.
- Không bỏ qua đồng bộ token và cập nhật trạng thái thẻ cũ.
- Giao dịch chưa rõ kết quả phải được đối chiếu authorization, presentment và sổ phụ trước khi điều chỉnh.

Các chỉ tiêu vận hành cần theo dõi gồm số thẻ hotlist chưa được đồng bộ, số thẻ mới chưa giao/kích hoạt, số token chưa xử lý, giá trị authorization pending, presentment muộn, khoản hoàn về PAN cũ và tuổi hồ sơ tra soát.

## 14. Ví dụ nghiệp vụ tổng hợp

### Ví dụ 1: Gia hạn thẻ ghi nợ

Khách hàng A có tài khoản thanh toán số dư 30.000.000 VND và thẻ ghi nợ sắp hết hạn. Ngân hàng xác minh A đủ điều kiện gia hạn, phát hành thẻ mới liên kết cùng tài khoản và khóa thẻ cũ tại thời điểm đã công bố. Không có phí và không có giao dịch pending.

Sau khi thẻ mới được kích hoạt:

- Số dư tài khoản vẫn là 30.000.000 VND.
- Tài khoản liên kết không thay đổi.
- Thẻ cũ không được sử dụng sau mốc hết hiệu lực.
- Thẻ mới sử dụng số dư tài khoản theo hạn mức đã cấu hình.

### Ví dụ 2: Báo mất thẻ khi có authorization pending

Tài khoản A có số dư ghi sổ 30.000.000 VND. Trước khi báo mất, thẻ được cấp phép giao dịch 2.000.000 VND; số dư ghi sổ vẫn 30 triệu nhưng khả dụng còn 28 triệu. Khách báo mất và ngân hàng hotlist thẻ. Khoản giữ 2 triệu tiếp tục được theo dõi. Khi presentment hợp lệ đến, ngân hàng ghi sổ giao dịch và tất toán khoản giữ. Việc phát hành thẻ mới không tạo thêm khoản trừ 2 triệu.

### Ví dụ 3: Nghi lộ thông tin thẻ tín dụng

Thẻ tín dụng có hạn mức 50 triệu, dư nợ 12 triệu và authorization pending 3 triệu. Ngân hàng phát hiện dấu hiệu lộ PAN và khóa thẻ cũ, thu hồi token bị nghi xâm phạm, phát hành PAN mới. Dư nợ 12 triệu và khoản pending 3 triệu tiếp tục được theo dõi. Hạn mức khả dụng không tự quay về 50 triệu. Các giao dịch không nhận diện được được mở hồ sơ tra soát riêng.

### Ví dụ 4: Hoàn tiền về thẻ cũ sau khi thay PAN

Khách đã mua hàng 1.500.000 VND bằng thẻ cũ, sau đó thẻ bị thay do mất. Đơn vị chấp nhận gửi refund tham chiếu giao dịch gốc vào PAN cũ. Ngân hàng tra cứu mã hoàn và quan hệ Card ID cũ-mới, xác minh giao dịch chưa được hoàn trước đó rồi ghi nhận một lần vào tài khoản/sản phẩm đúng. Không ghi Có thêm lần nữa nếu hệ thống cập nhật thẻ mới cũng gửi thông báo cho cùng refund.

### Ví dụ 5: Retry yêu cầu thay thẻ

Khách gửi yêu cầu thay thẻ mất với mã CR-1001. Hệ thống đã hotlist thẻ cũ và tạo hồ sơ phát hành mới nhưng phản hồi về kênh bị timeout. Khách gửi lại cùng mã CR-1001. Ngân hàng trả trạng thái hồ sơ gốc, không tạo thêm Card ID, không thu phí lần hai và không hotlist một thẻ mới khác. Nếu khách chủ động yêu cầu thay một thẻ phụ khác bằng mã CR-1002, đó là yêu cầu độc lập.

## 15. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí dưới đây xác nhận việc thay thẻ đúng người, đúng lý do, giữ nguyên quan hệ tài khoản và xử lý đúng giao dịch đang tồn. Biểu phí, thời hạn, thời điểm khóa, quyền hạn mức và quy tắc token thực tế phải theo hợp đồng và chính sách của ngân hàng.

| Mã | Tình huống kiểm tra | Kết quả mong đợi |
|---|---|---|
| CARD-01 | Chủ thẻ chính yêu cầu gia hạn | Xác minh chủ thẻ và điều kiện sản phẩm trước khi phát hành |
| CARD-02 | Thẻ sắp hết hạn, hồ sơ đủ điều kiện | Tạo hồ sơ gia hạn và xác định rõ thời điểm thẻ mới/cũ có hiệu lực |
| CARD-03 | Khách không còn đủ điều kiện gia hạn | Không phát hành tự động; thông báo và xử lý dư nợ/số dư còn lại |
| CARD-04 | Thẻ đã hết hạn nhưng chưa có thẻ mới | Từ chối giao dịch mới theo quy tắc; không tự kéo dài hiệu lực |
| CARD-05 | Chủ thẻ báo mất qua kênh hợp lệ | Hotlist thẻ cũ ngay sau xác minh; lưu thời điểm khóa |
| CARD-06 | Chủ thẻ báo mất nhưng thẻ mới chưa phát hành | Thẻ cũ vẫn bị khóa; không chờ cấp thẻ mới mới chặn |
| CARD-07 | Thẻ bị đánh cắp cùng thiết bị ví điện tử | Đánh giá và xử lý cả token/thiết bị liên quan |
| CARD-08 | Nghi lộ PAN/CVV | Khóa/hạn chế theo rủi ro; xem xét phát hành PAN mới và tra soát giao dịch |
| CARD-09 | Thẻ chỉ hư hỏng vật lý, không nghi lộ dữ liệu | Áp dụng thay phương tiện theo chính sách; không tự thay tài khoản liên kết |
| CARD-10 | Người không có quyền yêu cầu thay thẻ | Từ chối hoặc xác minh đại diện; không thay đổi hồ sơ |
| CARD-11 | Chủ thẻ phụ yêu cầu thay thẻ phụ | Chỉ xử lý trong phạm vi quyền; không thay thẻ chính |
| CARD-12 | Người đại diện doanh nghiệp yêu cầu thay thẻ công ty | Kiểm tra ủy quyền và phân quyền trước xử lý |
| CARD-13 | Khách báo đã tìm lại thẻ sau hotlist | Không tự mở thẻ; áp dụng quy trình mở lại hoặc tiếp tục cấp mới |
| STATE-01 | Thẻ cũ đã hotlist, thẻ mới chưa kích hoạt | Thẻ cũ bị từ chối; thẻ mới chưa giao dịch được |
| STATE-02 | Thẻ mới giao thành công và xác thực hợp lệ | Cập nhật giao/activation và quyền sử dụng đúng sản phẩm |
| STATE-03 | Giao thẻ mới thất bại | Không kích hoạt; đưa vào xử lý giao lại/thu hồi/tiêu hủy |
| STATE-04 | Thẻ mới được kích hoạt | Thẻ cũ ở trạng thái hết hạn/đóng/hotlist đúng lý do |
| BAL-01 | Thay thẻ ghi nợ không thu phí | Số dư ghi sổ và khả dụng không đổi nếu không có giao dịch khác |
| BAL-02 | Thay thẻ tín dụng | Dư nợ, lịch sao kê và nghĩa vụ trả nợ vẫn được giữ |
| BAL-03 | Thay thẻ trả trước | Số dư sản phẩm trả trước được giữ; không nạp tiền mới |
| BAL-04 | Thay Card ID/PAN | Không reset hạn mức tín dụng hoặc hạn mức giao dịch |
| BAL-05 | Authorization pending trước khi khóa thẻ | Khoản giữ vẫn được theo dõi; không giải phóng chỉ vì hotlist |
| BAL-06 | Presentment hợp lệ đến sau thời điểm khóa | Đối chiếu authorization gốc và ghi sổ theo quy tắc; không tự từ chối chỉ vì thẻ đã khóa sau đó |
| BAL-07 | Authorization được đảo/void hợp lệ | Giải phóng khoản giữ đúng một lần |
| BAL-08 | Hoàn tiền tham chiếu PAN cũ | Tra cứu quan hệ thẻ và giao dịch gốc; ghi nhận đúng một lần vào sản phẩm liên quan |
| BAL-09 | Giao dịch bị khách tranh chấp | Mở hồ sơ riêng; không tự động ghi Có khi chưa có căn cứ |
| FEE-01 | Thu phí thay thẻ ghi nợ | Ghi Nợ tài khoản khách và Có thu nhập phí đúng biểu phí |
| FEE-02 | Thu phí vào thẻ tín dụng | Tăng dư nợ/giảm hạn mức khả dụng đúng sản phẩm |
| FEE-03 | Miễn phí thay thẻ theo chính sách | Không phát sinh bút toán thu phí; lưu căn cứ miễn |
| FEE-04 | Retry cùng yêu cầu thay thẻ | Không tạo Card ID hoặc thu phí lần hai |
| TOKEN-01 | Thay thẻ và token được phép cập nhật | Lưu token reference và xác nhận cập nhật |
| TOKEN-02 | Thiết bị ví bị mất | Suspend/revoke token theo rủi ro; không chỉ khóa PAN |
| TOKEN-03 | PAN cũ bị nghi lộ thông tin | Đánh giá token và credential-on-file; thu hồi/cập nhật theo quyết định |
| TOKEN-04 | Thanh toán định kỳ sau thay PAN | Áp dụng account updater hoặc yêu cầu khách cập nhật theo chính sách; không bỏ qua kiểm soát |
| REC-01 | Thẻ cũ bị hotlist nhưng processor vẫn nhận giao dịch mới | Phát hiện sai lệch đồng bộ, tra soát theo thời điểm và kênh |
| REC-02 | Authorization cũ được presentment sau khóa | Đối chiếu mã cấp phép, thời điểm và bút toán; không ghi trùng |
| REC-03 | Refund về PAN cũ đồng thời có thông báo cập nhật PAN mới | Nhận diện cùng refund; không ghi Có hai lần |
| REC-04 | Đối soát Card ID cũ và mới | Có liên kết yêu cầu thay, trạng thái, tài khoản và token |
| REC-05 | Đối soát phí | Tổng phí thu/miễn/hoàn khớp yêu cầu và bút toán |
| PERF-01 | Nhiều retry cùng mã yêu cầu thay thẻ | Một hồ sơ thay thế, một Card ID mới và một lần thu phí tối đa |
| PERF-02 | Hai yêu cầu riêng cho hai thẻ khác nhau | Xử lý độc lập theo từng Card ID và quyền yêu cầu |
| PERF-03 | Tăng đột biến yêu cầu báo mất | Đạt SLA khóa/hotlist đã thống nhất; không trì hoãn vì phát hành mới |
| PERF-04 | Tải cao làm chậm cập nhật token/trạng thái | Theo dõi trạng thái chờ và đối soát; không tuyên bố hoàn tất khi chưa có xác nhận |

## 16. Những điểm cần nhớ

- Thẻ là phương tiện thanh toán; tài khoản tiền gửi, tài khoản tín dụng và số dư trả trước là các quan hệ tài chính riêng.
- Báo mất/đánh cắp/nghi lộ thông tin cần khóa thẻ cũ theo quy trình khẩn cấp, không chờ thẻ mới.
- Thay thẻ không tự thay đổi số dư, dư nợ, hạn mức hoặc khoản authorization pending.
- Giao dịch đã được cấp phép trước khi khóa có thể được ghi sổ sau; phải đối chiếu mã gốc và thời điểm.
- Hoàn tiền về PAN cũ cần tra cứu quan hệ thẻ cũ-mới và giao dịch gốc; không ghi Có hai lần.
- Token ví điện tử và thông tin thẻ lưu tại merchant cần được đánh giá riêng; khóa PAN không mặc nhiên xử lý hết các token.
- Phí thay thẻ phải theo biểu phí, có bút toán riêng và không thu hai lần do retry.
- Retry cùng mã yêu cầu thay thẻ là một hồ sơ; yêu cầu riêng cho thẻ khác là giao dịch độc lập.
- Khi tải cao, ưu tiên chặn rủi ro, giữ chính xác số dư/hạn mức và đối soát trạng thái thẻ, token, authorization, presentment và refund.
