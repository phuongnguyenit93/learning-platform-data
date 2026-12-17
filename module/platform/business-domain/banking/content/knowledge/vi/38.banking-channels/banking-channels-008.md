# Xử lý yêu cầu dịch vụ tại chi nhánh khác nơi mở tài khoản

Khách hàng có thể đến một chi nhánh bất kỳ trong mạng lưới ngân hàng để yêu cầu tra cứu, cập nhật thông tin hoặc thực hiện giao dịch trên tài khoản được mở tại chi nhánh khác. Chi nhánh tiếp nhận được gọi là **chi nhánh phục vụ**; chi nhánh quản lý quan hệ/hồ sơ mở ban đầu được gọi là **chi nhánh quản lý tài khoản**. Hai vai trò này có thể khác nhau, nhưng số dư và trạng thái tài khoản phải được quản lý thống nhất trên sổ cái/core banking của ngân hàng.

Việc khách hàng đến đúng một chi nhánh của cùng ngân hàng không có nghĩa mọi yêu cầu đều được xử lý ngay tại quầy. Quyền phục vụ phụ thuộc loại sản phẩm, trạng thái tài khoản, hồ sơ nhận diện, quyền của người yêu cầu, hạn mức giao dịch, thẩm quyền của chi nhánh và yêu cầu lưu giữ chứng từ gốc. Có yêu cầu được xử lý ngay; có yêu cầu chỉ được tiếp nhận rồi chuyển chi nhánh quản lý tài khoản hoặc bộ phận chuyên trách; có yêu cầu phải từ chối khi không đáp ứng điều kiện.

Phân tích nghiệp vụ cần làm rõ **ai có quyền yêu cầu, chi nhánh nào được làm gì, dữ liệu nào là căn cứ, giao dịch tác động thế nào đến số dư và hạn mức, và làm sao chứng minh yêu cầu chỉ được thực hiện đúng một lần**. Một lệnh rút tiền bị gửi lại do timeout là một chỉ thị; hai phiếu rút tiền riêng, được khách hàng xác nhận riêng, là hai chỉ thị hợp lệ và có thể cùng làm giảm số dư.

## 1. Phân biệt chi nhánh quản lý tài khoản và chi nhánh phục vụ

### Chi nhánh quản lý tài khoản

Chi nhánh quản lý tài khoản thường là nơi tiếp nhận hồ sơ mở tài khoản hoặc quản lý quan hệ khách hàng theo phân công nội bộ. Đơn vị này có thể lưu hồ sơ giấy, bản gốc hợp đồng, mẫu chữ ký, hồ sơ tín dụng, hồ sơ tài sản bảo đảm hoặc thông tin quan hệ cần xác minh. Việc lưu giữ hồ sơ và quyền xử lý cụ thể tùy mô hình vận hành của ngân hàng.

### Chi nhánh phục vụ

Chi nhánh phục vụ là nơi khách hàng trực tiếp yêu cầu dịch vụ. Đơn vị này xác thực khách hàng, kiểm tra trạng thái và quyền giao dịch trên hệ thống, xác định yêu cầu có nằm trong phạm vi được phép hay không, sau đó thực hiện hoặc chuyển xử lý.

### Nguyên tắc dữ liệu và trách nhiệm

- Một tài khoản có một mã định danh thống nhất trong toàn ngân hàng.
- Chi nhánh phục vụ không tạo một bản sao số dư độc lập để xử lý giao dịch.
- Số dư, phong tỏa, hạn mức và giao dịch đang xử lý phải được tra cứu từ nguồn dữ liệu được ngân hàng chỉ định.
- Chi nhánh quản lý tài khoản có thể xác minh hồ sơ gốc hoặc xử lý nghiệp vụ được phân quyền riêng.
- Chi nhánh phục vụ chịu trách nhiệm về việc xác thực, tiếp nhận, kiểm tra và giao dịch do chính mình thực hiện.
- Đơn vị nhận chuyển xử lý chịu trách nhiệm phản hồi, phê duyệt hoặc hoàn tất phần việc thuộc phạm vi của mình.
- Khách hàng cần nhận được mã tham chiếu để tra cứu tiến độ, kể cả khi yêu cầu chưa thể hoàn tất tại quầy.

Không được hiểu chi nhánh mở tài khoản là nơi duy nhất có thể phục vụ khách hàng. Cũng không được hiểu mọi chi nhánh đều có toàn quyền thay đổi mọi hồ sơ hoặc thực hiện mọi giao dịch.

## 2. Phân loại yêu cầu dịch vụ

Trước khi xử lý, phải phân loại yêu cầu vì mỗi loại có điều kiện, thẩm quyền và tác động đến sổ khác nhau.

| Nhóm yêu cầu | Ví dụ | Kết quả nghiệp vụ |
|---|---|---|
| Tra cứu thông tin | Số dư, sao kê, lịch sử giao dịch, thông tin tài khoản | Cung cấp thông tin sau khi xác thực và kiểm tra quyền truy cập |
| Nộp/rút tiền | Nộp tiền mặt, rút tiền mặt, đổi tiền theo sản phẩm | Ghi nhận biến động tiền mặt và tài khoản khách hàng |
| Chuyển tiền/thanh toán | Lệnh chuyển khoản, thanh toán hóa đơn, chuyển nội bộ | Ghi Nợ/Ghi Có theo chỉ thị và trạng thái thanh toán |
| Cập nhật thông tin | Địa chỉ, số điện thoại, email, giấy tờ định danh | Cập nhật hồ sơ khách hàng theo bằng chứng và quyền |
| Dịch vụ tài khoản | Đổi mẫu chữ ký, đăng ký/hủy dịch vụ, thay đổi phương thức nhận thông báo | Cập nhật quyền và cấu hình dịch vụ |
| Thẻ và kênh số | Khóa thẻ, cấp lại thẻ, hỗ trợ kích hoạt hoặc khóa truy cập | Cập nhật trạng thái thẻ/kênh theo quyền được cấp |
| Tiền gửi có kỳ hạn | Tất toán, tái tục, thay đổi chỉ định đáo hạn | Thay đổi hợp đồng tiền gửi và ghi nhận lãi/gốc |
| Hồ sơ tín dụng | Xin xác nhận dư nợ, nộp hồ sơ trả nợ, yêu cầu tra soát | Tra cứu hoặc chuyển đơn vị quản lý khoản vay |
| Chứng từ/hồ sơ gốc | Nhận bản sao chứng thực, nhận lại giấy tờ, xác minh hợp đồng | Kiểm tra nơi lưu và quy trình bàn giao |
| Khiếu nại/tra soát | Giao dịch chưa rõ kết quả, sai lệch số dư, giao dịch không nhận diện | Lập hồ sơ tra soát, theo dõi và phản hồi |

### Tra cứu khác với thay đổi dữ liệu

Tra cứu chỉ đọc dữ liệu; cập nhật hồ sơ làm thay đổi thông tin định danh/liên hệ; giao dịch tài chính làm thay đổi số dư, nghĩa vụ hoặc hạn mức. Không dùng một quyền truy cập để mặc nhiên cho phép cả ba loại.

### Tiếp nhận khác với hoàn tất

Chi nhánh phục vụ có thể nhận hồ sơ, cấp mã tiếp nhận và chuyển xử lý, dù không có quyền phê duyệt hoặc thực hiện cuối cùng. Biên nhận phải ghi rõ trạng thái là đã tiếp nhận/chờ xử lý, không diễn đạt như thể tài khoản hoặc giao dịch đã được thay đổi.

## 3. Xác thực khách hàng tại chi nhánh khác

Xác thực phải đủ để xác định người đang yêu cầu là chủ tài khoản hoặc người có quyền hợp pháp. Thông tin hiển thị trên màn hình không thay thế việc kiểm tra giấy tờ và bằng chứng theo chính sách.

### Khách hàng cá nhân

Kiểm tra giấy tờ định danh còn hiệu lực theo quy định, ảnh/chân dung và thông tin đối chiếu với hồ sơ đã lưu. Kiểm tra tình trạng giấy tờ, tên, ngày sinh và các thuộc tính được yêu cầu cho giao dịch. Nếu giấy tờ mới khác dữ liệu cũ, xác định đó là yêu cầu cập nhật hồ sơ hay chỉ là xác thực tại quầy; không tự thay đổi hồ sơ khách hàng khi chưa có thủ tục cập nhật.

### Khách hàng tổ chức

Kiểm tra tư cách pháp nhân, người đại diện, người được ủy quyền, phạm vi ủy quyền, thời hạn và quy tắc ký. Với tài khoản tổ chức, người đến quầy không đương nhiên có quyền rút tiền hoặc thay đổi thông tin chỉ vì là nhân viên của doanh nghiệp.

### Đồng chủ tài khoản và tài khoản chung

Đọc điều khoản tài khoản để xác định cần một hay nhiều chữ ký, có cho phép từng chủ tài khoản giao dịch độc lập hay không, và loại giao dịch nào cần đồng thuận. Không áp dụng mặc định quy tắc một chữ ký cho mọi tài khoản chung.

### Người được ủy quyền

Kiểm tra văn bản ủy quyền hoặc căn cứ đại diện, chủ thể ủy quyền, người nhận ủy quyền, phạm vi công việc, thời hạn, điều kiện chấm dứt và yêu cầu công chứng/chứng thực nếu có. Một ủy quyền nhận sao kê không tự động bao gồm quyền rút tiền, đóng tài khoản hoặc thay đổi người thụ hưởng.

### Người giám hộ/đại diện theo pháp luật

Đối với người chưa thành niên hoặc người cần đại diện theo pháp luật, xác định căn cứ đại diện, phạm vi giao dịch được phép và các hạn chế liên quan. Không xử lý giao dịch vượt phạm vi đại diện.

### Mẫu chữ ký và xác thực bổ sung

Đối chiếu mẫu chữ ký, chữ ký số hoặc phương thức xác thực theo sản phẩm và chính sách. Nếu chữ ký khác mẫu, thiết bị xác thực không hoạt động hoặc hồ sơ không đủ, dừng giao dịch và chuyển xác minh. Không hạ chuẩn xác thực chỉ vì khách hàng đến chi nhánh quen thuộc hoặc chi nhánh quản lý tài khoản không ở gần.

## 4. Kiểm tra quyền và trạng thái tài khoản

Sau xác thực danh tính, kiểm tra tài khoản và quyền giao dịch trước khi thực hiện.

### Trạng thái tài khoản

Kiểm tra tài khoản đang hoạt động, tạm khóa, phong tỏa, đóng, hạn chế giao dịch hoặc có cảnh báo. Trạng thái có thể khác nhau theo loại giao dịch: tài khoản có thể được phép nhận tiền nhưng không được rút; có thể được tra cứu nhưng không được thay đổi thông tin; hoặc chỉ cho phép giao dịch theo phê duyệt.

### Quyền của chủ tài khoản

Kiểm tra người yêu cầu có quyền:

- Xem số dư/sao kê.
- Nộp hoặc rút tiền.
- Chuyển tiền và đăng ký người thụ hưởng.
- Thay đổi thông tin liên hệ/định danh.
- Đăng ký hoặc hủy dịch vụ.
- Đóng tài khoản hoặc thay đổi quyền đồng chủ tài khoản.
- Yêu cầu tất toán tiền gửi hoặc khoản vay.

Quyền phải được kiểm tra theo hồ sơ và điều khoản, không suy ra từ việc người yêu cầu biết số tài khoản hoặc thông tin cá nhân.

### Phong tỏa và hạn chế

Kiểm tra số tiền bị phong tỏa, lệnh của cơ quan có thẩm quyền, tranh chấp, khoản giữ chỗ, tài sản bảo đảm, giới hạn giao dịch và các hạn chế khác. Chỉ phần số dư khả dụng mới có thể được dùng theo điều kiện sản phẩm; không lấy số dư kế toán làm số tiền có thể rút.

### Hạn mức và ngưỡng phê duyệt

Kiểm tra hạn mức theo khách hàng, tài khoản, loại giao dịch, đồng tiền, kênh, ngày, chi nhánh và thẩm quyền nhân viên. Giao dịch tại chi nhánh khác vẫn phải chịu các hạn mức hiện hành; không tự tăng hạn mức vì khách hàng giao dịch trực tiếp.

### Số dư tại thời điểm xử lý

Tra cứu số dư khả dụng và các giao dịch đang chờ ghi nhận ngay trước khi cam kết thực hiện. Nếu dữ liệu cũ, hệ thống mất kết nối hoặc không xác nhận được trạng thái, không dựa trên ảnh chụp số dư cũ để cho phép rút/chuyển.

## 5. Ma trận phạm vi phục vụ

Ngân hàng nên công bố ma trận cho biết dịch vụ nào được thực hiện tại mọi chi nhánh, dịch vụ nào chỉ được tiếp nhận và dịch vụ nào cần đơn vị quản lý tài khoản xử lý. Ma trận phải gắn với sản phẩm, trạng thái tài khoản và cấp thẩm quyền.

| Dịch vụ | Chi nhánh phục vụ có thể thực hiện | Điều kiện cần chuyển xử lý |
|---|---|---|
| Tra cứu số dư/sao kê | Nếu khách hàng đã xác thực và có quyền xem | Dữ liệu không đồng bộ, hồ sơ quyền truy cập chưa rõ |
| Nộp tiền mặt | Theo chính sách nhận tiền, đồng tiền và kiểm soát tiền mặt | Giao dịch cần xác minh nguồn tiền hoặc hồ sơ bổ sung |
| Rút tiền mặt | Khi tài khoản, số dư, chữ ký, hạn mức và tiền mặt đáp ứng | Vượt hạn mức, tài khoản hạn chế, cần phê duyệt cấp cao |
| Chuyển khoản | Khi chi nhánh được phép nhận lệnh và hệ thống xác nhận đủ điều kiện | Người thụ hưởng, mục đích hoặc trạng thái giao dịch cần tra soát |
| Cập nhật liên hệ | Nếu có bằng chứng và quyền cập nhật tại mọi chi nhánh | Thay đổi định danh phức tạp hoặc cần hồ sơ gốc |
| Đổi mẫu chữ ký | Theo quy trình xác thực và lưu mẫu được phép | Cần đối chiếu bản gốc hoặc xác minh chi nhánh quản lý |
| Đóng tài khoản | Nếu chính sách cho phép và không còn nghĩa vụ/ràng buộc | Có phong tỏa, tài sản bảo đảm, khoản chờ hoặc sản phẩm liên kết |
| Tất toán tiền gửi | Nếu chi nhánh được phân quyền và hồ sơ hợp lệ | Có đồng chủ, cầm cố, tranh chấp hoặc điều kiện đặc biệt |
| Hồ sơ tín dụng/tài sản bảo đảm | Tiếp nhận yêu cầu và cấp biên nhận | Phê duyệt/giải ngân/giải chấp do đơn vị chuyên trách thực hiện |
| Giải quyết khiếu nại | Tiếp nhận, lập hồ sơ và tra cứu theo quyền | Cần bộ phận vận hành, thanh toán hoặc đơn vị phát sinh giao dịch xử lý |

Ma trận là quy tắc vận hành nội bộ; nội dung thực tế phải theo phân quyền của ngân hàng. Không biến bảng minh họa thành cam kết rằng mọi chi nhánh đều có đủ quyền và nguồn lực.

## 6. Xử lý yêu cầu tra cứu tại chi nhánh khác

Tra cứu thông tin phải bảo đảm đúng người, đúng tài khoản và đúng phạm vi dữ liệu được phép tiết lộ.

### Tra cứu số dư

Sau xác thực, tìm tài khoản theo mã định danh và kiểm tra chủ tài khoản. Hiển thị số dư kế toán, số dư khả dụng, số tiền phong tỏa và giao dịch chờ nếu chính sách cho phép. Giải thích sự khác nhau giữa số dư kế toán và số dư có thể sử dụng.

### Cấp sao kê/xác nhận số dư

Xác định khoảng thời gian, loại sao kê, ngôn ngữ, định dạng, phí và người nhận. Với sao kê có xác nhận của ngân hàng, kiểm tra thẩm quyền ký và mẫu chứng từ. Nếu cần chữ ký số hoặc bản giấy có dấu, thực hiện đúng kênh phát hành.

### Thông tin khoản vay/tiền gửi

Tra cứu theo quyền truy cập và phạm vi dữ liệu. Không cung cấp thông tin khoản vay hoặc tiền gửi của người khác cho người đến quầy nếu không có quyền đại diện. Nếu cần xác nhận chính thức do đơn vị quản lý khoản vay phát hành, chi nhánh phục vụ có thể nhận yêu cầu và chuyển xử lý.

### Lưu vết tra cứu

Ghi nhận người tra cứu, nhân viên, chi nhánh, tài khoản, thời điểm, mục đích và dữ liệu đã cung cấp theo chính sách bảo vệ dữ liệu. Tra cứu không làm thay đổi số dư nhưng vẫn là hành vi truy cập dữ liệu khách hàng cần kiểm soát.

## 7. Nộp tiền mặt vào tài khoản mở tại chi nhánh khác

Chi nhánh phục vụ có thể nhận tiền mặt và ghi Có vào tài khoản khách hàng nếu dịch vụ được phép.

### Kiểm tra trước khi nhận tiền

- Xác định đúng tài khoản nhận và chủ tài khoản.
- Kiểm tra tài khoản còn được phép nhận tiền.
- Kiểm tra đồng tiền và quy tắc nhận ngoại tệ/tiền mặt.
- Kiểm đếm, xác định tiền đủ điều kiện lưu thông và xử lý tiền nghi giả theo quy định.
- Kiểm tra yêu cầu thông tin người nộp, mục đích và nguồn tiền theo chính sách.
- Xác định phí nếu có và thông báo trước.
- Ghi rõ nội dung nộp tiền và mã giao dịch.

### Tác động số dư và bút toán

Ví dụ khách hàng nộp 20.000.000 đồng tiền mặt vào tài khoản thanh toán tại chi nhánh B, trong khi tài khoản được mở ở chi nhánh A:

| Tài khoản kế toán minh họa | Nợ | Có |
|---|---:|---:|
| Tiền mặt tại quỹ chi nhánh B | 20.000.000 | |
| Tiền gửi khách hàng | | 20.000.000 |

Số dư tiền gửi của khách hàng tăng 20 triệu đồng theo ngày giá trị và trạng thái giao dịch. Quỹ tiền mặt của chi nhánh B tăng tương ứng. Chi nhánh A không ghi Có thêm một lần vào tài khoản; tài khoản chỉ có một bút toán trên sổ chung.

### Tiền nộp chưa thể ghi Có

Nếu cần xác minh nguồn tiền, thông tin người nộp hoặc tài khoản đích, ghi nhận trạng thái chờ theo quy trình và cấp chứng từ phù hợp. Không phát hành biên nhận ghi Có thành công khi tiền chỉ mới được nhận nhưng chưa đủ điều kiện hạch toán.

### Nộp tiền nhiều lần

Nếu khách hàng nộp hai khoản riêng, ví dụ 12 triệu buổi sáng và 8 triệu buổi chiều, mỗi khoản có phiếu nộp và xác nhận riêng. Cả hai được ghi Có nếu hợp lệ. Nếu phiếu 12 triệu bị gửi lại do máy in/quầy timeout, tra cứu mã phiếu gốc và không ghi Có lần hai.

## 8. Rút tiền mặt tại chi nhánh khác

Rút tiền là giao dịch ghi Nợ tài khoản tiền gửi và chi tiền từ quỹ của chi nhánh phục vụ. Phải kiểm tra số dư khả dụng, hạn mức, quyền ký và khả năng chi tiền mặt.

### Kiểm tra trước khi chi

- Xác thực đúng chủ tài khoản/người được ủy quyền.
- Kiểm tra trạng thái tài khoản và quyền rút.
- Kiểm tra số dư khả dụng sau phong tỏa và giao dịch chờ.
- Kiểm tra hạn mức rút tiền theo ngày/kênh/sản phẩm.
- Kiểm tra hạn mức phê duyệt của giao dịch và nhân viên.
- Kiểm tra tồn quỹ, mệnh giá và quy trình chi tiền.
- Xác nhận số tiền, đồng tiền và tài khoản bị ghi Nợ.
- Nhận chữ ký/xác nhận của khách hàng theo quy trình.

### Bút toán rút tiền

Ví dụ khách hàng rút 15.000.000 đồng tại chi nhánh B từ tài khoản mở ở chi nhánh A:

| Tài khoản kế toán minh họa | Nợ | Có |
|---|---:|---:|
| Tiền gửi khách hàng | 15.000.000 | |
| Tiền mặt tại quỹ chi nhánh B | | 15.000.000 |

Số dư tiền gửi giảm 15 triệu đồng; quỹ tiền mặt chi nhánh B giảm tương ứng. Không ghi giảm số dư ở A và B thành hai bút toán. Thông tin chi nhánh mở tài khoản vẫn giữ nguyên nếu khách hàng không yêu cầu thay đổi quan hệ quản lý.

### Rút tiền vượt hạn mức hoặc thiếu tiền mặt

Nếu vượt hạn mức, yêu cầu phê duyệt theo ma trận. Nếu quỹ không đủ mệnh giá/số tiền, thông báo phương án hợp lệ như đặt lịch nhận tiền, rút số tiền nhỏ hơn theo chỉ thị mới hoặc chuyển sang chi nhánh có khả năng phục vụ. Không tự chia một lệnh thành nhiều lần rút mà không có sự đồng ý và xác nhận riêng của khách hàng.

### Rút tiền từ tài khoản có hạn chế

Nếu tài khoản bị phong tỏa, có lệnh hạn chế hoặc số dư khả dụng thấp hơn số tiền yêu cầu, không thực hiện giao dịch vượt phần được phép. Chuyển xác minh khi trạng thái hạn chế không rõ; không dùng quyền của chi nhánh phục vụ để tự gỡ phong tỏa.

## 9. Chuyển khoản và thanh toán tại chi nhánh khác

Chi nhánh phục vụ có thể là kênh nhận chỉ thị chuyển tiền. Việc ghi Nợ/Ghi Có và quyết toán vẫn phải theo luồng thanh toán của ngân hàng.

### Kiểm tra lệnh chuyển tiền

Kiểm tra người ra lệnh, tài khoản nguồn, người thụ hưởng, ngân hàng nhận, số tiền, đồng tiền, nội dung, phí và mục đích nếu cần. Xác định số dư khả dụng và hạn mức chuyển tiền. Với lệnh có giá trị lớn hoặc thuộc diện kiểm soát, thực hiện kiểm tra/phê duyệt bổ sung.

### Tác động đến số dư

Khi lệnh được ghi Nợ:

- Số dư tiền gửi của khách hàng giảm theo số tiền chuyển và phí nếu thu riêng/thu cùng theo quy tắc.
- Tiền chuyển đi được ghi nhận vào tài khoản thanh toán/clearing phù hợp.
- Giao dịch nội bộ có thể ghi Nợ tài khoản nguồn và ghi Có tài khoản người thụ hưởng theo cơ chế sổ cái.
- Giao dịch liên ngân hàng cần theo dõi trạng thái clearing/quyết toán và phản hồi ngân hàng nhận.

Không ghi Có người thụ hưởng chỉ vì đã tiếp nhận lệnh nếu trạng thái thanh toán chưa cho phép ghi Có.

### Lệnh chuyển tiền chưa rõ kết quả

Nếu tài khoản nguồn đã bị ghi Nợ nhưng chi nhánh không nhận được phản hồi cuối, tra cứu mã giao dịch gốc, sổ tài khoản, clearing và trạng thái ngân hàng nhận. Không yêu cầu khách hàng ký lệnh mới cho cùng khoản tiền khi chưa biết lệnh gốc đã thành công hay chưa.

### Hai lệnh chuyển tiền độc lập

Khách hàng có thể chủ động lập hai lệnh riêng, mỗi lệnh có người thụ hưởng, số tiền hoặc mục đích riêng và được xác nhận riêng. Nếu cả hai hợp lệ, ngân hàng ghi Nợ cả hai. Không gộp hai lệnh vì cùng chi nhánh, cùng tài khoản nguồn hoặc cùng người thụ hưởng.

## 10. Cập nhật thông tin khách hàng tại chi nhánh khác

Thay đổi thông tin có thể ảnh hưởng xác thực, thông báo, quyền truy cập và khả năng thực hiện giao dịch. Cần phân biệt dữ liệu liên hệ với dữ liệu định danh và thông tin pháp lý.

### Thông tin liên hệ

Ví dụ địa chỉ nhận thư, số điện thoại, email. Kiểm tra bằng chứng và phương thức xác thực theo chính sách. Nếu thay đổi số điện thoại dùng để nhận OTP hoặc xác thực giao dịch, cần quy trình tăng cường để tránh chiếm đoạt tài khoản.

### Thông tin định danh

Thay đổi giấy tờ tùy thân, tên pháp lý, quốc tịch hoặc thông tin pháp nhân cần đối chiếu tài liệu gốc/bản hợp lệ, cập nhật hồ sơ KYC và kiểm tra các sản phẩm liên quan. Chi nhánh phục vụ chỉ cập nhật nếu có quyền; nếu hồ sơ gốc cần xác minh, tiếp nhận và chuyển đơn vị phụ trách.

### Thông tin doanh nghiệp và người đại diện

Thay đổi người đại diện, người ký, con dấu, chủ sở hữu hưởng lợi hoặc danh sách người được ủy quyền có thể ảnh hưởng toàn bộ tài khoản và dịch vụ. Kiểm tra giấy tờ pháp lý, quyết định nội bộ và quyền ký theo điều lệ/ủy quyền. Không chỉ thay một trường tên người liên hệ rồi mặc nhiên cho phép người mới ký lệnh.

### Lưu lịch sử thay đổi

Lưu giá trị trước/sau, tài liệu căn cứ, người yêu cầu, nhân viên nhập, người kiểm tra/phê duyệt, thời điểm hiệu lực và hệ thống đã cập nhật. Nếu thay đổi chưa được duyệt, hồ sơ phải giữ trạng thái chờ và dữ liệu hiện hành vẫn có hiệu lực.

## 11. Thay đổi dịch vụ, thẻ và kênh ngân hàng số

Một số yêu cầu được tiếp nhận tại chi nhánh bất kỳ nhưng chỉ có thể thực hiện sau khi xác minh trạng thái trên hệ thống chuyên trách.

### Khóa thẻ hoặc khóa truy cập

Nếu khách hàng báo mất thẻ hoặc nghi ngờ lộ thông tin, thực hiện khóa khẩn cấp theo quy trình được cấp quyền. Xác thực theo cơ chế dự phòng nếu khách hàng không còn thiết bị/thẻ. Ghi thời điểm yêu cầu, thời điểm khóa có hiệu lực và trạng thái các giao dịch đang chờ.

### Cấp lại thẻ

Kiểm tra chủ thẻ, địa chỉ nhận, tài khoản liên kết, phí, tình trạng thẻ cũ và phương thức giao nhận. Nếu thẻ cũ bị mất, phải khóa trước khi cấp lại theo chính sách. Cấp lại thẻ không tạo tài khoản tiền gửi mới trừ khi sản phẩm yêu cầu riêng.

### Đăng ký/hủy dịch vụ

Kiểm tra chủ tài khoản, quyền đại diện, điều kiện sản phẩm, phí và trạng thái dịch vụ. Hủy dịch vụ không được làm mất dữ liệu giao dịch hoặc thay đổi tài khoản nguồn nếu không có chỉ thị riêng.

### Thay đổi thiết bị hoặc phương thức xác thực

Đây là yêu cầu có rủi ro chiếm đoạt tài khoản. Kiểm tra danh tính và quy trình tăng cường, ghi nhận thiết bị cũ/mới và thời điểm hiệu lực. Không bỏ qua thời gian chờ hoặc hạn chế giao dịch sau thay đổi nếu chính sách có quy định.

## 12. Tiền gửi có kỳ hạn, khoản vay và hồ sơ chuyên biệt

Một số sản phẩm gắn với hợp đồng, hồ sơ gốc hoặc đơn vị quản lý chuyên trách. Chi nhánh phục vụ cần xác định rõ quyền thực hiện và quyền tiếp nhận.

### Tiền gửi có kỳ hạn

Tra cứu số tiền gốc, lãi dự kiến, ngày đáo hạn, phương thức tái tục, tình trạng cầm cố/phong tỏa và quyền của người gửi tiền. Tất toán trước hạn phải tính lãi theo điều khoản; không sử dụng số lãi dự kiến cuối kỳ nếu khách hàng tất toán sớm.

Nếu chứng chỉ tiền gửi/sổ giấy cần xuất trình bản gốc, kiểm tra quy trình xác thực và mất/hỏng chứng từ. Nếu tiền gửi đang cầm cố bảo đảm khoản vay, chi nhánh phục vụ không tự giải tỏa.

### Khoản vay

Yêu cầu tra cứu dư nợ, xin xác nhận, nộp tiền trả nợ hoặc đề nghị tất toán phải được gắn với đúng khoản vay/khế ước. Số tiền tất toán cần ngày giá trị và hạn hiệu lực. Nếu chi nhánh phục vụ nhận tiền trả nợ, phải ghi nhận đúng gốc/lãi/phí và chuyển tiền đến đúng sổ khoản vay; không tự thay đổi lịch trả hoặc miễn phí khi không có quyền.

### Tài sản bảo đảm và hồ sơ gốc

Giấy tờ tài sản, hợp đồng thế chấp, hồ sơ bảo lãnh hoặc chứng từ pháp lý có thể được lưu tại đơn vị chuyên trách. Kiểm tra người có quyền nhận, tình trạng lưu giữ, số lượng bản gốc và biên bản bàn giao. Không hứa trả hồ sơ hoặc giải chấp khi chưa có phê duyệt và xác nhận hết nghĩa vụ.

### Sản phẩm đồng chủ/đồng vay

Kiểm tra điều kiện đồng ý và chữ ký của các bên. Người đồng vay hoặc đồng chủ không tự động có quyền yêu cầu thay đổi mọi thông tin hoặc tất toán toàn bộ nếu hợp đồng yêu cầu sự đồng thuận khác.

## 13. Tiếp nhận và chuyển xử lý liên chi nhánh

Khi chi nhánh phục vụ không có quyền hoàn tất yêu cầu, phải tiếp nhận có kiểm soát và chuyển đúng đơn vị.

### Hồ sơ tiếp nhận

Ghi nhận:

- Mã yêu cầu dịch vụ duy nhất.
- Mã khách hàng và tài khoản/khoản vay/sản phẩm liên quan.
- Loại yêu cầu và kết quả khách hàng mong muốn.
- Thông tin người yêu cầu và căn cứ đại diện.
- Danh sách chứng từ đã nhận, bản gốc/bản sao và số lượng.
- Chi nhánh tiếp nhận, nhân viên và thời điểm.
- Đơn vị nhận xử lý và thời hạn phản hồi.
- Phí đã thu/miễn nếu có.
- Trạng thái hiện tại, lý do chưa hoàn tất và kênh liên hệ.

### Chuyển hồ sơ

Chuyển qua kênh nội bộ được phê duyệt, bảo đảm bảo mật và toàn vẹn chứng từ. Nếu gửi bản gốc, phải có biên bản bàn giao, người giao/nhận, số lượng, tình trạng và dấu thời gian. Không gửi tài liệu khách hàng qua kênh cá nhân hoặc nơi lưu trữ không được phép.

### Theo dõi trạng thái

Trạng thái nên phân biệt: mới tiếp nhận, đang kiểm tra, chờ bổ sung, đã chuyển đơn vị, đang phê duyệt, đã chấp thuận, đã từ chối, đã thực hiện, chờ đối soát và đã hoàn tất. Trạng thái "đã chuyển" không đồng nghĩa "đã duyệt"; "đã duyệt" cũng chưa đồng nghĩa "đã hạch toán".

### Yêu cầu bổ sung

Nếu hồ sơ thiếu, nêu rõ tài liệu/thông tin cần bổ sung, lý do, cách nộp và hạn xử lý nếu có. Không yêu cầu lại giấy tờ đã có trong hồ sơ dùng chung nếu nhân viên có quyền truy cập và có thể xác minh bản hợp lệ.

### Từ chối tiếp nhận

Chỉ từ chối khi có căn cứ, ví dụ không xác thực được người yêu cầu, yêu cầu vượt quyền, hồ sơ không hợp lệ hoặc dịch vụ không được cung cấp tại chi nhánh. Ghi lý do và hướng dẫn khách hàng đến đúng kênh/đơn vị nếu phù hợp. Không từ chối chung chung chỉ vì tài khoản mở ở chi nhánh khác.

## 14. Phí và phân bổ doanh thu giữa chi nhánh

Phí dịch vụ phải được tính theo biểu phí và loại giao dịch, không phụ thuộc tùy tiện vào việc khách hàng đến chi nhánh nào.

### Xác định phí

Kiểm tra loại dịch vụ, gói tài khoản, phân khúc khách hàng, miễn giảm, số tiền và kênh. Nếu có phí liên chi nhánh, phải có quy định rõ và thông báo trước. Không tự thu thêm phí chỉ vì chi nhánh phục vụ khác nơi mở tài khoản.

### Thu phí

Nếu phí được trích từ tài khoản khách hàng, kiểm tra số dư khả dụng và quyền thu. Nếu thu tiền mặt, cấp chứng từ. Nếu phí được miễn/giảm, lưu căn cứ và cấp phê duyệt.

### Hạch toán phí minh họa

Giả định thu phí dịch vụ 22.000 đồng từ tài khoản tiền gửi:

| Tài khoản kế toán minh họa | Nợ | Có |
|---|---:|---:|
| Tiền gửi khách hàng | 22.000 | |
| Thu nhập phí dịch vụ (nếu ghi nhận cùng thời điểm thu) | | 22.000 |

Nếu phí đã ghi phải thu trước, bút toán thu phải ghi giảm khoản phải thu; không ghi nhận doanh thu lần thứ hai.

### Phân bổ doanh thu nội bộ

Việc ghi nhận doanh thu cho chi nhánh phục vụ hay chi nhánh quản lý tài khoản là quy tắc quản trị nội bộ. Không tạo hai khoản thu phí trên sổ khách hàng để phản ánh phân bổ doanh thu nội bộ. Phân bổ nội bộ không làm thay đổi số tiền khách hàng phải trả.

## 15. Bút toán và biến động số dư khi phục vụ liên chi nhánh

Chi nhánh là nơi tiếp nhận/thực hiện giao dịch; tài khoản khách hàng vẫn được ghi nhận trên sổ thống nhất. Bút toán dưới đây minh họa góc nhìn kế toán, tài khoản thực tế tùy hệ thống.

### Nộp tiền mặt

Khách hàng nộp 20 triệu tại chi nhánh B vào tài khoản mở tại A:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Tiền mặt tại quỹ B | 20.000.000 | |
| Tiền gửi khách hàng | | 20.000.000 |

### Rút tiền mặt

Khách hàng rút 15 triệu tại chi nhánh B:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Tiền gửi khách hàng | 15.000.000 | |
| Tiền mặt tại quỹ B | | 15.000.000 |

### Chuyển tiền nội bộ

Khách hàng X chuyển 10 triệu từ tài khoản A sang tài khoản Y tại cùng ngân hàng:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Tiền gửi khách hàng X | 10.000.000 | |
| Tiền gửi khách hàng Y | | 10.000.000 |

Nếu thu phí 22.000 đồng, hạch toán phí riêng theo quy tắc. Không ghi thêm một bút toán liên chi nhánh làm tăng/giảm tổng tiền gửi khách hàng lần nữa.

### Tài khoản nguồn thiếu tiền hoặc bị hạn chế

Nếu số dư khả dụng không đủ, từ chối hoặc xử lý theo cơ chế thấu chi/hạn mức đã được phê duyệt. Không cho chi nhánh phục vụ ghi âm số dư để hoàn tất yêu cầu.

### Giao dịch chưa rõ kết quả

Nếu đã ghi Nợ nhưng chi nhánh không nhận phản hồi, giữ mã giao dịch gốc và đối soát sổ tài khoản, nhật ký quầy, quỹ tiền mặt/clearing. Không ghi Nợ lần hai. Nếu chưa có bút toán thành công, không cấp xác nhận đã hoàn tất.

## 16. Phân biệt retry một yêu cầu với hai yêu cầu hợp lệ

Một khách hàng có thể gửi lại yêu cầu do quầy mất kết nối, máy in lỗi hoặc không nhận được thông báo. Hệ thống phải phân biệt việc gửi lại cùng một chỉ thị với hai lần khách hàng chủ động yêu cầu.

### Một lệnh rút tiền bị gửi lại

Khách hàng yêu cầu rút 15.000.000 đồng tại chi nhánh B. Core banking đã ghi Nợ tài khoản và quỹ B đã chi tiền, nhưng màn hình quầy timeout trước khi hiển thị kết quả. Nhân viên gửi lại cùng yêu cầu với mã thông điệp mới.

Tra cứu mã yêu cầu gốc, khách hàng, tài khoản, số tiền, thời điểm, chi nhánh, nhân viên và bút toán. Nếu lệnh gốc thành công, lần gửi lại phải trả trạng thái và mã giao dịch cũ; không ghi Nợ thêm 15 triệu và không chi tiền lần hai.

### Hai lệnh rút tiền hợp lệ

Khách hàng chủ động yêu cầu rút 10 triệu buổi sáng và 5 triệu buổi chiều bằng hai phiếu riêng, xác nhận riêng. Nếu mỗi giao dịch đáp ứng số dư, hạn mức và xác thực, ngân hàng ghi Nợ tổng 15 triệu và chi tiền hai lần. Hai lệnh phải có mã giao dịch và chứng từ riêng.

### Bảng phân biệt

| Dấu hiệu | Retry cùng yêu cầu | Hai yêu cầu độc lập |
|---|---|---|
| Ý chí khách hàng | Một lần yêu cầu, gửi lại do chưa rõ kết quả | Hai lần yêu cầu riêng |
| Mã nghiệp vụ gốc | Một mã gốc, có thể nhiều mã thông điệp | Hai mã yêu cầu |
| Phiếu/chứng từ | Một phiếu gốc, bản gửi lại liên kết | Hai phiếu riêng |
| Ghi Nợ tài khoản | Một lần | Hai lần |
| Chi tiền mặt | Một lần | Hai lần |
| Hạn mức ngày | Tính một giao dịch | Cộng cả hai giao dịch |
| Đối soát | Một giao dịch, nhiều dấu vết gửi | Hai giao dịch và hai chứng từ |

Không chỉ so sánh số tiền và tài khoản để xác định trùng. Hai giao dịch cùng 5 triệu đồng có thể là hai chỉ thị hợp lệ; hai thông điệp khác mã có thể vẫn là retry của cùng một chỉ thị.

### Hai yêu cầu chuyển tiền độc lập

Tương tự, nếu khách hàng tạo hai lệnh chuyển tiền riêng và xác nhận từng lệnh, cả hai có thể ghi Nợ nếu đủ điều kiện. Nếu lệnh đầu timeout và khách hàng chỉ gửi lại để kiểm tra kết quả, phải truy vấn mã gốc trước khi tạo lệnh mới.

## 17. Xử lý giao dịch chưa rõ kết quả tại quầy

Trạng thái unknown xảy ra khi chi nhánh đã gửi yêu cầu nhưng không nhận được phản hồi cuối, hoặc sổ đã ghi nhận nhưng chứng từ/tiền mặt chưa được xác nhận.

### Dữ liệu cần lưu

- Mã yêu cầu dịch vụ và mã giao dịch gốc.
- Mã khách hàng, tài khoản và sản phẩm.
- Loại giao dịch, số tiền, đồng tiền và ngày giá trị.
- Chi nhánh, quầy, nhân viên và người kiểm tra.
- Thời điểm gửi, phản hồi và trạng thái kênh.
- Số bút toán, mã clearing hoặc mã giao dịch core banking.
- Trạng thái tiền mặt: đã nhận, đã chi, đang giữ hay chưa xác định.
- Chứng từ/biên lai đã in hoặc đã giao.
- Người phụ trách tra soát và thời hạn xử lý.

### Nguyên tắc xử lý

- Không gửi lại như giao dịch mới khi chưa tra cứu mã gốc.
- Không ghi Nợ/Ghi Có lần hai cho cùng chỉ thị.
- Không chi tiền mặt lần hai khi chưa xác định lần chi đầu.
- Không cấp biên lai thành công nếu chưa có trạng thái ghi sổ hợp lệ.
- Nếu giao dịch thành công, trả lại mã và trạng thái của giao dịch gốc.
- Nếu thất bại chắc chắn và chưa có biến động tiền, cho phép xử lý lại theo cùng yêu cầu hoặc tạo yêu cầu mới theo quy tắc.
- Nếu tiền đã nhận/đã chi nhưng sổ chưa khớp, lập tra soát và đối chiếu quỹ, sổ cái, clearing và chứng từ.

### Trường hợp quầy đã chi tiền nhưng core chưa xác nhận

Đây là tình huống rủi ro cao. Nhân viên phải báo quản lý quầy, kiểm tra camera/phiếu chi theo quy trình, kiểm kê quỹ và tra cứu trạng thái giao dịch. Không tự tạo bút toán bù hoặc yêu cầu khách hàng rút lại tiền khi chưa xác định nguyên nhân và trách nhiệm.

### Trường hợp đã ghi Nợ nhưng khách hàng nói chưa nhận tiền

Đối chiếu chứng từ chi, chữ ký/xác nhận, camera và nhật ký quầy. Nếu tiền chưa được giao, xử lý hoàn/đảo theo quy trình; nếu tiền đã giao nhưng khách hàng phủ nhận, lập hồ sơ khiếu nại và bảo toàn chứng cứ. Không ghi Có lại ngay nếu chưa có căn cứ, cũng không bỏ qua khiếu nại.

## 18. Kiểm soát khi nhiều chi nhánh phục vụ cùng lúc

Khách hàng có thể giao dịch tại nhiều chi nhánh trong ngày. Hệ thống phải kiểm soát số dư, hạn mức và quyền trên trạng thái mới nhất.

### Hai chi nhánh cùng xử lý một tài khoản

Ví dụ số dư khả dụng là 30 triệu đồng. Chi nhánh B nhận yêu cầu rút 20 triệu, chi nhánh C đồng thời nhận yêu cầu chuyển 15 triệu. Nếu cả hai chỉ đọc cùng số dư cũ rồi cùng thực hiện, tổng 35 triệu vượt số dư khả dụng.

Ngân hàng phải kiểm tra số dư và dành chỗ/ghi nhận giao dịch theo cách nhất quán. Khi giao dịch đầu đã giữ hoặc ghi Nợ 20 triệu, giao dịch sau chỉ còn tối đa 10 triệu khả dụng, trừ khi có hạn mức thấu chi được duyệt.

### Kiểm soát hạn mức dùng chung

Hạn mức rút tiền/ngày hoặc hạn mức chuyển tiền có thể áp dụng trên toàn khách hàng, tài khoản hoặc kênh. Giao dịch tại chi nhánh khác phải cập nhật cùng hạn mức dùng chung. Không tính riêng từng chi nhánh khiến khách hàng vượt hạn mức toàn ngân hàng.

### Phê duyệt và phân tách nhiệm vụ

Giao dịch vượt ngưỡng cần người có thẩm quyền phê duyệt. Người lập, người kiểm tra và người phê duyệt phải được phân tách theo ma trận. Chi nhánh phục vụ không tự phê duyệt ngoại lệ của chính mình nếu quy định yêu cầu cấp độc lập.

### Độ trễ và tính chính xác

Đặt mục tiêu độ trễ p95/p99 cho tra cứu tài khoản, xác thực quyền, kiểm tra số dư, dành chỗ hạn mức, ghi sổ và trả kết quả. Theo dõi số giao dịch timeout, retry, giao dịch unknown, số dư âm ngoài dự kiến, giao dịch vượt hạn mức và sai lệch quỹ. Khi dữ liệu không đồng bộ, ưu tiên giữ trạng thái chờ/tra soát; không hiển thị thành công dựa trên dữ liệu cũ.

## 19. Bảo mật thông tin và lưu chứng từ liên chi nhánh

Thông tin khách hàng được truy cập theo vai trò và mục đích. Chi nhánh phục vụ chỉ xem dữ liệu cần thiết để thực hiện yêu cầu.

### Quyền truy cập

- Nhân viên quầy chỉ xem dữ liệu trong phạm vi vai trò.
- Thông tin nhạy cảm cần phân quyền riêng và lưu dấu vết.
- Không chia sẻ mật khẩu, OTP hoặc thông tin xác thực cho nhân viên khác.
- Không gửi sao kê/hồ sơ đến địa chỉ chưa được xác minh.
- Không lưu bản chụp giấy tờ trên thiết bị cá nhân hoặc kênh không được phép.
- Truy cập hồ sơ khách hàng phải có mục đích nghiệp vụ.

### Bàn giao chứng từ gốc

Nếu cần gửi hồ sơ giấy đến chi nhánh quản lý, lập danh mục, đánh số trang/tài liệu, niêm phong nếu quy trình yêu cầu và có xác nhận người giao/nhận. Ghi nhận tình trạng tài liệu và thời điểm bàn giao. Nếu hồ sơ thất lạc hoặc thiếu, mở sự cố và thông báo theo quy trình.

### Bản sao điện tử

Lưu bản scan theo chuẩn ngân hàng, gắn với mã yêu cầu, thời điểm, người scan và trạng thái xác thực. Bản scan không tự động thay thế bản gốc nếu quy định sản phẩm yêu cầu đối chiếu bản gốc.

### Nhật ký truy cập

Ghi nhận người dùng, chi nhánh, thiết bị/quầy, khách hàng, tài khoản, mục đích, dữ liệu đã xem và hành động đã thực hiện. Nhật ký phải hỗ trợ tra soát khi có truy cập sai quyền hoặc khiếu nại.

## 20. Đối soát liên chi nhánh cuối ngày

Đối soát bảo đảm yêu cầu tiếp nhận, giao dịch ghi sổ, tiền mặt, clearing, phí và trạng thái hồ sơ khớp nhau.

### Dữ liệu đối chiếu

1. Mã yêu cầu dịch vụ tại chi nhánh phục vụ.
2. Tài khoản/khoản vay/sản phẩm liên quan.
3. Danh tính và quyền người yêu cầu.
4. Phiếu giao dịch và chữ ký/xác nhận.
5. Nhật ký quầy và nhân viên thực hiện.
6. Bút toán core banking và mã giao dịch.
7. Số dư tài khoản và hạn mức trước/sau.
8. Sổ quỹ tiền mặt chi nhánh phục vụ.
9. Clearing/chuyển khoản và phản hồi ngân hàng nhận.
10. Phí đã thu, miễn giảm và chứng từ.
11. Hồ sơ chuyển chi nhánh và xác nhận bàn giao.
12. Trạng thái phê duyệt, tra soát và phản hồi khách hàng.

### Đối chiếu biến động tài khoản

\[
\text{Số dư cuối}
= \text{Số dư đầu}
+ \text{Tổng ghi Có hợp lệ}
- \text{Tổng ghi Nợ hợp lệ}
\pm \text{Điều chỉnh có phê duyệt}
\]

Đối chiếu theo mã tài khoản và ngày giá trị; không cộng bút toán nội bộ của chi nhánh như thể là giao dịch khách hàng thứ hai.

### Đối chiếu quỹ tại chi nhánh phục vụ

\[
\text{Quỹ cuối}
= \text{Quỹ đầu}
+ \text{Tiền nhận}
- \text{Tiền chi}
\pm \text{Điều chuyển/điều chỉnh hợp lệ}
\]

Tiền nộp vào tài khoản tại chi nhánh B làm tăng quỹ B và tăng tiền gửi khách hàng một lần. Rút tiền tại B làm giảm quỹ B và giảm tiền gửi khách hàng một lần. Số liệu quỹ phải khớp phiếu thu/chi và sổ kế toán.

### Đối chiếu hạn mức

Đối chiếu tổng giao dịch trong ngày trên toàn ngân hàng, không chỉ tại một chi nhánh. Hạn mức sử dụng phải bao gồm các giao dịch thành công và các khoản đang giữ chỗ theo chính sách; giao dịch thất bại/đã giải phóng phải được loại khỏi phần giữ.

### Đối chiếu yêu cầu chuyển xử lý

Danh sách yêu cầu đã chuyển phải khớp trạng thái đơn vị nhận, hồ sơ còn thiếu, phê duyệt và kết quả. Không để yêu cầu ở trạng thái "đã chuyển" vô thời hạn mà không có người phụ trách hoặc thời hạn phản hồi.

### Sai lệch cần phát hiện

- Một yêu cầu bị retry tạo hai giao dịch ghi sổ.
- Hai chỉ thị riêng bị gộp thành một.
- Ghi Nợ tài khoản nhưng quỹ chưa chi tiền hoặc ngược lại.
- Tiền đã nhận nhưng chưa ghi Có hoặc đang treo không có mã tra soát.
- Giao dịch tại chi nhánh phục vụ không cập nhật hạn mức dùng chung.
- Chi nhánh quản lý và chi nhánh phục vụ có dữ liệu trạng thái khác nhau.
- Phí bị thu hai lần hoặc thu sai biểu phí.
- Yêu cầu chuyển xử lý không có xác nhận nhận hồ sơ.
- Tài liệu gốc bàn giao thiếu hoặc thất lạc.
- Trạng thái giao dịch unknown bị đóng khi chưa đối soát.

Mỗi sai lệch cần có mã yêu cầu, mã giao dịch, khách hàng/tài khoản, chi nhánh, số tiền, ngày giá trị, trạng thái, bút toán, nguyên nhân, người xử lý và hạn hoàn tất.

## 21. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí dưới đây kiểm tra dịch vụ tại chi nhánh khác nơi mở tài khoản. Phạm vi giao dịch, hạn mức, phí, giấy tờ và thẩm quyền phải lấy từ chính sách và điều khoản sản phẩm có hiệu lực.

| Mã | Điều kiện kiểm tra | Kết quả mong đợi |
|---|---|---|
| BR-01 | Khách hàng đến chi nhánh khác nơi mở tài khoản | Xác định đúng chi nhánh phục vụ và chi nhánh quản lý tài khoản |
| BR-02 | Tra cứu tài khoản tại chi nhánh khác | Dùng đúng mã tài khoản và nguồn số dư thống nhất |
| BR-03 | Yêu cầu thuộc dịch vụ được phục vụ toàn mạng lưới | Cho phép xử lý khi khách hàng và tài khoản đủ điều kiện |
| BR-04 | Yêu cầu chỉ được tiếp nhận tại chi nhánh phục vụ | Cấp mã tiếp nhận và chuyển đúng đơn vị; không báo hoàn tất |
| BR-05 | Yêu cầu ngoài phạm vi phục vụ | Từ chối có căn cứ và hướng dẫn đúng kênh |
| BR-06 | Khách hàng cá nhân xuất trình giấy tờ định danh | Đối chiếu đúng chủ tài khoản và trạng thái giấy tờ |
| BR-07 | Khách hàng tổ chức cử người đến giao dịch | Kiểm tra người đại diện/ủy quyền và phạm vi quyền |
| BR-08 | Tài khoản chung có yêu cầu nhiều chữ ký | Kiểm tra đủ chữ ký theo hợp đồng |
| BR-09 | Người được ủy quyền yêu cầu dịch vụ | Chỉ cho phép trong phạm vi và thời hạn ủy quyền |
| BR-10 | Người giám hộ/đại diện pháp luật giao dịch | Kiểm tra căn cứ đại diện và giới hạn giao dịch |
| BR-11 | Chữ ký/xác thực không khớp | Dừng giao dịch và chuyển xác minh |
| BR-12 | Tài khoản bị phong tỏa/hạn chế | Áp dụng đúng phạm vi hạn chế; không tự gỡ |
| BR-13 | Số dư kế toán khác số dư khả dụng | Hiển thị/kiểm tra số dư khả dụng và khoản giữ trước khi giao dịch |
| BR-14 | Giao dịch vượt hạn mức | Yêu cầu phê duyệt hoặc từ chối theo ma trận |
| BR-15 | Tra cứu sao kê tại chi nhánh khác | Chỉ cung cấp cho người có quyền và lưu vết truy cập |
| BR-16 | Nộp tiền mặt tại chi nhánh khác | Tăng quỹ chi nhánh phục vụ và ghi Có tài khoản đúng một lần |
| BR-17 | Tài khoản không được phép nhận tiền | Từ chối hoặc chuyển xử lý theo quy tắc; không ghi Có sai |
| BR-18 | Tiền mặt cần xác minh | Giữ trạng thái chờ và cấp chứng từ đúng trạng thái |
| BR-19 | Rút tiền mặt tại chi nhánh khác | Kiểm tra số dư, hạn mức, quyền và tồn quỹ trước khi chi |
| BR-20 | Rút tiền vượt số dư khả dụng | Từ chối hoặc áp dụng hạn mức được duyệt; không ghi âm ngoài quyền |
| BR-21 | Quỹ chi nhánh thiếu tiền/mệnh giá | Thông báo phương án và chỉ thực hiện theo chỉ thị được xác nhận |
| BR-22 | Chuyển khoản tại chi nhánh khác | Ghi Nợ/clearing theo đúng trạng thái và không ghi Có người thụ hưởng sớm |
| BR-23 | Hai lệnh chuyển tiền độc lập | Ghi nhận hai lệnh và hai biến động nếu cả hai hợp lệ |
| BR-24 | Retry cùng lệnh chuyển tiền | Tra cứu mã gốc; không ghi Nợ lần hai |
| BR-25 | Cập nhật số điện thoại/email | Xác thực và lưu giá trị trước/sau, người duyệt và ngày hiệu lực |
| BR-26 | Thay đổi số điện thoại dùng xác thực | Áp dụng kiểm tra tăng cường và hạn chế theo chính sách |
| BR-27 | Thay đổi giấy tờ định danh/pháp nhân | Cập nhật KYC theo hồ sơ và quyền; không tự sửa khi thiếu căn cứ |
| BR-28 | Thay đổi người đại diện/người ký tổ chức | Cập nhật quyền ký sau khi kiểm tra hồ sơ pháp lý |
| BR-29 | Yêu cầu khóa thẻ/khóa truy cập | Ghi nhận thời điểm và trạng thái khóa có hiệu lực |
| BR-30 | Cấp lại thẻ | Kiểm tra thẻ cũ, tài khoản liên kết, phí và giao nhận |
| BR-31 | Tất toán tiền gửi có kỳ hạn | Tính gốc/lãi theo ngày giá trị và điều khoản, kiểm tra cầm cố |
| BR-32 | Yêu cầu liên quan khoản vay | Gắn đúng khoản vay/khế ước và chuyển đơn vị có thẩm quyền khi cần |
| BR-33 | Hồ sơ gốc được chuyển giữa chi nhánh | Có danh mục, người giao/nhận, số lượng và thời điểm |
| BR-34 | Thu phí dịch vụ | Dùng đúng biểu phí, không thu thêm chỉ vì khác chi nhánh |
| BR-35 | Phí đã ghi phải thu trước đó | Thu phí làm giảm phải thu, không ghi nhận doanh thu lần hai |
| BR-36 | Một lệnh rút tiền bị gửi lại | Một lần ghi Nợ và một lần chi tiền, trả lại trạng thái gốc |
| BR-37 | Hai lệnh rút tiền riêng được xác nhận | Ghi Nợ và chi tiền hai lần theo hai phiếu riêng |
| BR-38 | Giao dịch tại quầy timeout | Giữ unknown và tra cứu mã gốc trước khi gửi lại |
| BR-39 | Đã ghi Nợ nhưng chưa rõ tiền mặt đã giao | Đối chiếu quỹ/chứng từ/nhật ký trước khi điều chỉnh |
| BR-40 | Hai chi nhánh cùng giao dịch một tài khoản | Kiểm tra số dư và hạn mức mới nhất, không vượt số dư |
| BR-41 | Hạn mức dùng chung theo ngày | Cộng giao dịch trên toàn ngân hàng, không tách theo chi nhánh |
| BR-42 | Yêu cầu được chuyển đơn vị khác | Có xác nhận nhận, trạng thái, người phụ trách và thời hạn |
| BR-43 | Hồ sơ thiếu | Thông báo đúng tài liệu cần bổ sung và giữ trạng thái chờ |
| BR-44 | Tra cứu dữ liệu khách hàng | Lưu nhật ký người dùng, chi nhánh, mục đích và dữ liệu truy cập |
| BR-45 | Đối soát số dư tài khoản | Số dư đầu + ghi Có - ghi Nợ ± điều chỉnh khớp số dư cuối |
| BR-46 | Đối soát quỹ chi nhánh phục vụ | Quỹ đầu + tiền nhận - tiền chi ± điều chuyển khớp quỹ cuối |
| BR-47 | Đối soát phí | Số phí khách hàng bị thu khớp biểu phí và bút toán |
| BR-48 | Đối soát giao dịch unknown | Có mã tra soát, số tiền, trạng thái và người xử lý |
| BR-49 | Tải cao tại nhiều chi nhánh | Độ trễ được theo dõi; số dư/hạn mức không bị cập nhật trùng hoặc sai |
| BR-50 | Hồ sơ giao dịch liên chi nhánh | Truy vết được người yêu cầu, quyền, chi nhánh, chứng từ, bút toán và trạng thái |

Một ca nghiệm thu cần có hồ sơ khách hàng, quyền đại diện, tài khoản, trạng thái/phong tỏa, hạn mức, phiếu giao dịch, mã yêu cầu, mã bút toán, sổ quỹ hoặc clearing, chứng từ và trạng thái trước/sau. Với retry, chứng minh một mã yêu cầu gốc chỉ tạo một lần biến động số dư và một lần chi/nhận tiền. Với hai yêu cầu độc lập, chứng minh có hai chỉ thị được xác nhận và hai biến động tương ứng.

## 22. Những lỗi nghiệp vụ cần tránh

- Từ chối mọi yêu cầu chỉ vì tài khoản mở tại chi nhánh khác.
- Cho rằng chi nhánh phục vụ có toàn quyền thay đổi mọi hồ sơ.
- Nhầm trạng thái tiếp nhận với trạng thái đã hoàn tất.
- Xác thực người yêu cầu chỉ bằng số tài khoản hoặc thông tin dễ biết.
- Bỏ qua quyền đồng chủ, người đại diện hoặc phạm vi ủy quyền.
- Dùng số dư kế toán thay cho số dư khả dụng.
- Không kiểm tra phong tỏa, giao dịch đang chờ và hạn mức toàn ngân hàng.
- Ghi Có tiền nộp hoặc ghi Nợ tiền rút hai lần.
- Tách một lệnh thành nhiều lần mà không có chỉ thị riêng.
- Gộp hai lệnh độc lập vì cùng tài khoản hoặc cùng số tiền.
- Gửi lại giao dịch unknown như giao dịch mới.
- Xác nhận thành công khi tiền mặt chưa nhận/chi hoặc clearing chưa rõ.
- Thu phí liên chi nhánh không có căn cứ.
- Cập nhật thông tin định danh khi hồ sơ chưa hợp lệ.
- Giao hồ sơ gốc không có biên bản bàn giao.
- Chuyển yêu cầu mà không có người phụ trách và hạn phản hồi.
- Giải chấp/tất toán sản phẩm khi còn nghĩa vụ hoặc phong tỏa.
- Cho từng chi nhánh sử dụng hạn mức riêng trong khi hạn mức áp dụng toàn ngân hàng.
- Đóng tra soát unknown mà chưa đối chiếu sổ, quỹ và chứng từ.

Xử lý yêu cầu tại chi nhánh khác nơi mở tài khoản phải dựa trên quyền phục vụ, xác thực khách hàng, trạng thái tài khoản và dữ liệu số dư thống nhất. Chi nhánh tiếp nhận có thể thực hiện, chuyển xử lý hoặc từ chối có căn cứ; mọi giao dịch ghi sổ phải có mã tham chiếu và tác động đúng một lần. Khi kết quả chưa rõ, đối soát mã gốc, sổ tài khoản, quỹ và clearing trước khi gửi lại hoặc xác nhận hoàn tất.
