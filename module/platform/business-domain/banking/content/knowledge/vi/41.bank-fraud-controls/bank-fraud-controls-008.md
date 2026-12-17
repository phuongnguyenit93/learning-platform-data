# Khách hàng báo giao dịch không do mình thực hiện

Khi khách hàng báo một giao dịch không do mình thực hiện, ngân hàng phải tiếp nhận yêu cầu như một vụ việc cần bảo vệ tài khoản và xác minh giao dịch. Mục tiêu trước mắt là hạn chế giao dịch trái phép tiếp diễn, bảo toàn chứng cứ, xác định tiền đang ở trạng thái nào và bảo đảm khách hàng được cập nhật kết quả theo quy trình. Việc khách hàng phủ nhận giao dịch là căn cứ mở tra soát; chưa tự động chứng minh gian lận đã xảy ra hoặc giao dịch đã được hoàn tiền.

Phải phân biệt **giao dịch không được khách hàng cho phép** với **giao dịch khách hàng đã tự xác nhận nhưng bị lừa**, **tranh chấp hàng hóa/dịch vụ**, **giao dịch bị ghi nhận trùng** và **giao dịch đang chờ xử lý chưa rõ kết quả**. Các nhóm này có thể có cùng biểu hiện trên sao kê nhưng căn cứ xử lý, trách nhiệm các bên, quyền yêu cầu hoàn trả và đường đi tra soát khác nhau.

Trong mọi trường hợp, ngân hàng cần nối được lời khai của khách hàng với mã giao dịch, trạng thái xác thực, thiết bị/kênh, tài khoản nguồn, bút toán, ngân hàng nhận/đơn vị chấp nhận thẻ và các thông điệp thanh toán. Không kết luận một giao dịch là hợp lệ chỉ vì có OTP, PIN, sinh trắc học hoặc 3-D Secure; các yếu tố này là chứng cứ cần đánh giá cùng bối cảnh, không phải kết luận duy nhất về ý chí của khách hàng. Cũng không đảo bút toán chỉ vì giao dịch bị khiếu nại khi chưa xác định trạng thái tiền và căn cứ điều chỉnh.

## 1. Phân biệt các loại khiếu nại giao dịch

Khách hàng có thể nói “tôi không thực hiện giao dịch” trong nhiều tình huống khác nhau. Nhân viên tiếp nhận cần hỏi theo cách trung lập để xác định khách hàng phủ nhận việc khởi tạo/cho phép giao dịch, hay chỉ không đồng ý với kết quả mua bán hoặc cách ghi nhận.

| Nhóm vụ việc | Bản chất | Ví dụ | Hướng xử lý chính |
|---|---|---|---|
| Unauthorized transaction | Khách hàng phủ nhận đã khởi tạo hoặc cho phép giao dịch | Thẻ bị dùng tại cửa hàng trực tuyến mà khách hàng không biết; tài khoản bị chiếm đoạt chuyển tiền | Khóa phương thức bị lộ, điều tra xác thực/kênh, tra soát và xác định trách nhiệm |
| Account takeover | Người khác chiếm quyền tài khoản/thiết bị và tự tạo lệnh | Kẻ gian chiếm SIM, email hoặc ứng dụng ngân hàng rồi đổi thông tin nhận tiền | Bảo vệ toàn bộ thông tin xác thực, kiểm tra thay đổi hồ sơ và giao dịch liên quan |
| Authorized push payment scam (APP scam) | Khách hàng tự xác nhận chuyển tiền nhưng bị lừa về người nhận/mục đích | Khách hàng bị giả danh công an/ngân hàng và tự chuyển tiền cho tài khoản lừa đảo | Hỗ trợ dừng/thu hồi tiền ngay, điều tra dấu hiệu lừa đảo; phân loại riêng với giao dịch hoàn toàn không có sự cho phép |
| Merchant dispute | Khách hàng có thực hiện thanh toán nhưng tranh chấp hàng hóa/dịch vụ | Không nhận hàng, hàng không đúng mô tả, bị tính sai giá | Quy trình tranh chấp với merchant/acquirer/scheme theo lý do phù hợp |
| Duplicate processing | Một ý định thanh toán bị xử lý hoặc ghi nợ lặp | Cùng một hóa đơn nhưng sao kê có hai khoản giống nhau do gửi lại | Đối chiếu transaction reference, authorization, clearing và idempotency; xác định một hay hai giao dịch |
| Recurring/standing instruction dispute | Khách hàng không nhận ra khoản định kỳ hoặc cho rằng đã hủy ủy quyền | Phí thuê bao tiếp tục bị thu sau khi yêu cầu hủy | Kiểm tra mandate, thông báo hủy, ngày hiệu lực và lần thu cụ thể |
| Pending/unknown transaction | Giao dịch chưa có kết quả cuối hoặc chỉ là khoản giữ | Thẻ hiển thị khoản giữ tiền khách sạn; chuyển tiền timeout | Tra cứu trạng thái gốc; chưa kết luận đã ghi Nợ cuối hoặc đã thất bại |
| Cash/ATM dispute | Khách hàng phủ nhận rút tiền hoặc máy không nhả đủ tiền | ATM ghi nợ 5 triệu nhưng không trả tiền; khách hàng phủ nhận lần rút | Kiểm tra nhật ký ATM, cassette, dispense/retract, camera theo quy định và bút toán |
| Bank error | Sai sót vận hành hoặc hạch toán của ngân hàng | Ghi Nợ nhầm tài khoản, nhập sai số tiền | Điều chỉnh nghiệp vụ theo chứng cứ và phê duyệt; không gán nhầm thành gian lận khách hàng |

### 1.1. Không được đánh đồng “không nhận hàng” với “không cho phép thanh toán”

Nếu khách hàng tự nhập thông tin thẻ, xác nhận thanh toán và sau đó không nhận hàng, đây thường là tranh chấp merchant. Nếu khách hàng chưa từng thực hiện hoặc cho phép giao dịch và thông tin thẻ bị sử dụng trái phép, đây có thể là unauthorized transaction. Việc phân loại ban đầu có thể thay đổi khi điều tra có thêm bằng chứng; cần lưu lý do đổi loại và người quyết định.

### 1.2. Giao dịch do khách hàng tự chuyển vì bị lừa

Khách hàng có thể chủ động đăng nhập, xác thực và chuyển tiền nhưng bị người khác lừa về danh tính người nhận, mục đích hoặc tính cấp bách. Đây là tình huống APP scam. Ngân hàng vẫn cần tiếp nhận khẩn cấp, liên hệ ngân hàng nhận để đề nghị giữ/thu hồi tiền theo quy trình và cung cấp hướng dẫn bảo vệ tài khoản. Tuy nhiên, phân loại trách nhiệm không thể tự động giống giao dịch bị chiếm quyền hoàn toàn; phải xét cách khách hàng xác nhận, cảnh báo đã hiển thị, dấu hiệu lừa đảo, quy định và hợp đồng áp dụng.

### 1.3. Giao dịch hợp lệ nhưng khách hàng không nhận ra

Một giao dịch có thể có tên merchant trên sao kê khác tên thương hiệu, tên pháp nhân thanh toán hoặc đơn vị xử lý. Nhân viên cần giúp khách hàng nhận diện bằng ngày, số tiền, địa điểm/kênh, mã tham chiếu và merchant descriptor. Nếu khách hàng sau khi đối chiếu xác nhận giao dịch của mình, cập nhật kết quả và đóng vụ việc theo quy trình; không tiếp tục gắn nhãn fraud.

## 2. Tiếp nhận yêu cầu và bảo vệ khách hàng ngay lập tức

Thời điểm tiếp nhận là quan trọng vì tiền có thể vẫn đang chờ, lệnh có thể chưa quyết toán hoặc kẻ gian còn quyền truy cập. Nhân viên phải ghi nhận tối thiểu dữ liệu để tìm đúng giao dịch, đồng thời thực hiện biện pháp bảo vệ phù hợp với kênh bị nghi ngờ.

### 2.1. Thông tin cần hỏi

- Khách hàng xác nhận giao dịch nào không do mình thực hiện: ngày/giờ, số tiền, đồng tiền, tài khoản/thẻ và nội dung hiển thị.
- Khách hàng phủ nhận toàn bộ giao dịch hay chỉ một phần số tiền/số lần.
- Khách hàng có đang giữ thẻ, điện thoại, SIM và thiết bị đăng nhập không.
- Có mất thiết bị, lộ mật khẩu/PIN/OTP, chia sẻ màn hình, cài ứng dụng lạ hoặc cung cấp thông tin cho người gọi đến không.
- Có nhận thông báo đăng nhập, đổi mật khẩu, thêm thiết bị, thay người thụ hưởng hoặc cấp lại token mà khách hàng không thực hiện không.
- Có giao dịch thử nhỏ, giao dịch lạ khác hoặc thay đổi hồ sơ gần thời điểm sự việc không.
- Khách hàng có liên hệ merchant, ngân hàng nhận hoặc cơ quan chức năng chưa; có mã tham chiếu/tài liệu nào không.
- Thời điểm khách hàng phát hiện và thời điểm báo ngân hàng.

Không yêu cầu khách hàng cung cấp lại mật khẩu, PIN, OTP hoặc mã xác thực bí mật. Không yêu cầu gửi ảnh đầy đủ mặt trước/mặt sau thẻ qua kênh không được phê duyệt. Chỉ thu thập dữ liệu cần thiết qua kênh xác minh chính thức.

### 2.2. Hành động bảo vệ khẩn cấp

Tùy dấu hiệu và phạm vi rủi ro, ngân hàng có thể:

- Khóa thẻ hoặc tạm dừng chức năng thanh toán của thẻ bị nghi lộ.
- Thu hồi token thiết bị/ví điện tử, chấm dứt phiên đăng nhập và yêu cầu xác thực lại.
- Khóa/đặt hạn chế kênh số hoặc tài khoản đăng nhập nếu có dấu hiệu account takeover.
- Tạm dừng thay đổi thông tin người thụ hưởng, hạn mức hoặc phương thức xác thực đang chờ xác minh.
- Đề nghị ngân hàng nhận giữ/tra soát khoản tiền chuyển đi càng sớm càng tốt theo cơ chế liên ngân hàng.
- Chặn giao dịch tiếp theo theo rule fraud đã được phê duyệt.
- Cấp lại thẻ/thiết bị/token sau khi xác minh danh tính và thu hồi thông tin cũ.

Biện pháp phải có phạm vi, lý do, người thực hiện và thời điểm hiệu lực. Khóa thẻ không nhất thiết phải khóa mọi tài khoản của khách hàng nếu rủi ro chỉ liên quan một thẻ; ngược lại, nếu thông tin đăng nhập bị chiếm đoạt, chỉ khóa một giao dịch có thể chưa đủ.

### 2.3. Không trì hoãn tiếp nhận vì chưa đủ chứng cứ

Khách hàng không cần tự chứng minh toàn bộ vụ việc mới được mở tra soát. Ngân hàng tiếp nhận thông tin ban đầu, xác minh danh tính, tra cứu giao dịch và hướng dẫn bổ sung chứng cứ cần thiết. Nếu chưa có mã giao dịch, có thể tìm theo tài khoản/thẻ, ngày giờ và số tiền; không từ chối tiếp nhận chỉ vì khách hàng không nhớ merchant descriptor chính xác.

### 2.4. Mã vụ việc và phạm vi

Mỗi yêu cầu cần có case ID riêng, liên kết một hoặc nhiều transaction ID. Nếu khách hàng báo nhiều giao dịch, ghi từng giao dịch, số tiền, trạng thái và mức độ phủ nhận. Một case không nên chỉ lưu tổng số tiền mà không có danh sách giao dịch thành phần.

## 3. Dựng lại trạng thái giao dịch trước khi kết luận

Một giao dịch có thể đi qua nhiều hệ thống và trạng thái. Việc khách hàng thấy một dòng “đang xử lý” hoặc số dư khả dụng giảm không đủ để kết luận tiền đã được quyết toán cho người nhận.

| Trạng thái | Ý nghĩa | Tác động tài chính thường gặp |
|---|---|---|
| Initiated | Khách hàng/kênh vừa tạo yêu cầu | Chưa chắc đã giữ tiền hoặc ghi Nợ |
| Authenticated | Phương thức xác thực đã được chấp nhận | Là bằng chứng về bước xác thực; chưa chứng minh độc lập ý chí của chủ tài khoản |
| Authorized (card) | Issuer chấp thuận cấp phép thẻ | Thường tạo khoản giữ/giảm available; chưa nhất thiết ghi Nợ ledger cuối |
| Reserved/Held | Tiền bị giữ theo lệnh/giao dịch | Available giảm; ledger balance có thể chưa đổi |
| Submitted | Lệnh đã gửi sang clearing/đối tác | Chưa chắc đã settlement |
| Pending | Đang chờ phản hồi hoặc quyết toán | Theo dõi khoản giữ và trạng thái; không tự kết luận thành công/thất bại |
| Unknown | Không xác định được kết quả cuối | Tra cứu mã gốc; không gửi lại bằng mã mới |
| Posted | Bút toán đã ghi sổ | Ledger balance thay đổi theo bút toán |
| Settled | Nghĩa vụ thanh toán đã hoàn tất theo xác nhận | Đối chiếu tiền đi/đến và sổ cái |
| Reversed | Giao dịch được đảo theo tham chiếu gốc | Khôi phục/điều chỉnh số dư bằng bút toán đối ứng |
| Returned/Refunded | Tiền bị trả lại hoặc hoàn theo quy trình | Ghi nhận dòng tiền hoàn riêng, có reference gốc |

### 3.1. Thẻ: authorization khác clearing và settlement

Khi thanh toán thẻ, issuer có thể cấp phép và giữ số tiền trên hạn mức/số dư khả dụng. Merchant/acquirer gửi clearing sau đó; số tiền cuối có thể khác do tip, tỷ giá, điều chỉnh hoặc partial capture. Ngân hàng phải xác định khoản khách hàng đang thấy là authorization hold, clearing đã nhận hay giao dịch đã posted. Một authorization hết hạn không tự động chứng minh giao dịch đã bị hủy nếu clearing vẫn có thể đến theo quy tắc scheme; cần kiểm tra trạng thái mạng thẻ.

### 3.2. Chuyển khoản: tiếp nhận khác ghi Nợ và khác settlement

Lệnh chuyển khoản có thể được tạo, xác thực, kiểm tra hạn mức, giữ chỗ, ghi Nợ và gửi sang hệ thống thanh toán ở các thời điểm khác nhau. Một phản hồi timeout không cho biết chắc tiền đã đi hay chưa. Cần kiểm tra transaction journal, debit entry, clearing reference, trạng thái ngân hàng nhận và return/reversal.

### 3.3. ATM: yêu cầu rút tiền khác số tiền máy thực trả

Máy ATM có thể ghi nhận yêu cầu, gửi authorization, thực hiện dispense, retract tiền không được nhận và gửi thông điệp hoàn tất. Nếu máy ghi Nợ 5.000.000 đồng nhưng chỉ nhả 3.000.000 đồng hoặc không nhả tiền, cần kiểm tra nhật ký dispense, cassette, retract, cân quỹ và trạng thái bút toán. Không mặc định số tiền authorization là số tiền khách hàng thực nhận.

### 3.4. Không dùng trạng thái giao diện thay cho sổ giao dịch

Giao diện mobile, SMS hoặc thông báo push có thể đến chậm, trùng hoặc thiếu. Nguồn kết luận phải là dữ liệu giao dịch có thẩm quyền, thông điệp thanh toán, sổ tài khoản và chứng cứ liên quan. Thông báo khách hàng là bằng chứng hỗ trợ thời điểm nhận tin, không thay thế ledger/clearing.

## 4. Xác định kênh và loại giao dịch bị khiếu nại

Kênh quyết định loại bằng chứng cần thu thập và đối tác cần liên hệ. Cùng một số tiền có thể là giao dịch thẻ, chuyển khoản nhanh, lệnh định kỳ, ví tokenized hoặc rút tiền mặt.

| Kênh/loại | Dữ liệu chính cần lấy | Đối tác/nguồn cần đối chiếu |
|---|---|---|
| Card-present POS | PAN token/masked, terminal ID, merchant ID, entry mode, EMV data, CVM, authorization/clearing reference | Acquirer, merchant, card scheme, terminal log |
| Contactless | Token/card reference, terminal, CVM/CDCVM, giới hạn không xác thực nếu áp dụng | Acquirer, scheme, wallet/device record |
| E-commerce/card-not-present | Merchant descriptor, order/reference, 3DS result, ECI/CAVV hoặc dữ liệu scheme tương ứng, IP/device indicators | Merchant, gateway, acquirer, scheme |
| Digital wallet/tokenized card | Token requestor, device binding, provisioning event, token status, wallet authentication | Token service provider, wallet provider, issuer |
| Mobile/internet banking transfer | Login/session, device, beneficiary, instruction ID, approval, payment reference, clearing | Kênh số, core banking, NAPAS/clearing/đối tác theo tuyến |
| QR payment | QR payload/reference, merchant, acquiring bank, account/wallet used, payer confirmation | QR switch, acquirer, merchant, payment rail |
| ATM | ATM ID, location, sequence number, dispense/retract, cassette totals, journal, camera theo quy định | ATM operator, cash operations, switch |
| Branch/counter | Hồ sơ nhận diện, chữ ký, giấy tờ, teller ID, voucher và phê duyệt | Chi nhánh, teller journal, hồ sơ giao dịch |
| Direct debit/standing order | Mandate, ngày hiệu lực, bên thu, lần thu, yêu cầu hủy và xác nhận | Bên thụ hưởng, clearing, mandate register |
| Internal book transfer | Instruction ID, source/destination account, user, approval, journal ID | Core banking, access/approval log |

### 4.1. Thẻ vật lý bị mất hoặc bị sao chép

Kiểm tra thẻ có còn trong tay khách hàng, thời điểm mất, thời điểm khóa và các giao dịch trước/sau. Với chip EMV, kiểm tra dữ liệu chip/cryptogram và entry mode theo dữ liệu scheme; với magstripe hoặc fallback, xác định lý do và thông điệp liên quan. Không kết luận giao dịch do khách hàng thực hiện chỉ vì thẻ vật lý chưa được báo mất; thẻ có thể bị sao chép hoặc thông tin bị lộ.

### 4.2. Giao dịch không xuất hiện trên thiết bị khách hàng

Kiểm tra token, thiết bị đã đăng ký, thiết bị mới, lịch sử cấp lại token, thay đổi SIM/email và phiên đăng nhập. Một giao dịch có thể được khởi tạo trên thiết bị khác hoặc qua merchant token mà khách hàng không nhận diện được. Cần đánh giá thời điểm thêm thiết bị và cách xác thực provisioning.

### 4.3. Giao dịch chuyển tiền đến tài khoản lạ

Kiểm tra người thụ hưởng được thêm lúc nào, ai tạo, có xác minh/OTP/biometric hay không, lệnh có qua maker-checker không, có thay đổi hạn mức hoặc thiết bị gần thời điểm chuyển không. Nếu là APP scam, khách hàng có thể đã tự thêm người nhận và xác nhận; cần lưu bằng chứng về nội dung cảnh báo và tương tác, nhưng không dùng một thao tác xác nhận đơn lẻ để kết luận khách hàng chịu toàn bộ trách nhiệm.

## 5. Điều tra bằng chứng và đánh giá tính xác thực

Điều tra phải dựa trên tổng hợp chứng cứ có thể kiểm chứng, có mốc thời gian và liên kết đến transaction ID. Một trường dữ liệu đơn lẻ thường không đủ kết luận.

| Nhóm bằng chứng | Trường cần xem | Giá trị và giới hạn |
|---|---|---|
| Customer statement | Giao dịch phủ nhận, thời điểm phát hiện, thiết bị/thẻ còn giữ, hoàn cảnh | Ghi nhận lời khai ban đầu; cần làm rõ mâu thuẫn nhưng không mặc định lời khai sai |
| Authentication | OTP, PIN, biometric, password, 3DS, push approval, CVM | Cho biết phương thức nào được sử dụng; không tự chứng minh chủ tài khoản là người thực hiện hoặc hiểu nội dung |
| Device/session | Device ID, token, session, IP, user agent, thời gian đăng nhập | Có thể phát hiện thiết bị mới/địa điểm bất thường; IP/vị trí không luôn chính xác và có thể dùng chung |
| Account changes | Thay đổi số điện thoại/email, thêm beneficiary, reset password, cấp lại token | Có thể chỉ ra chuỗi account takeover; phải đối chiếu người yêu cầu và xác minh |
| Transaction message | Instruction ID, payment reference, authorization code, RRN/STAN, clearing ID | Nối giao dịch giữa các hệ thống; giúp phát hiện retry/duplicate |
| Card data | Entry mode, EMV/chip, CVM, 3DS, token, merchant/terminal | Đánh giá cách giao dịch được khởi tạo; cần hiểu chuẩn scheme và dữ liệu đầy đủ |
| Merchant evidence | Order, delivery, service usage, refund, cancellation, customer contact | Phù hợp với merchant dispute; không luôn chứng minh ai đã sử dụng tài khoản |
| ATM evidence | ATM journal, dispense/retract, cassette balance, cash reconciliation | Xác minh tiền máy thực trả và sai lệch quỹ; camera phải dùng đúng quyền và thời hạn lưu |
| Bank/clearing evidence | Debit/credit entry, settlement, return, Nostro/clearing statement | Xác định tiền đã đi/đến và số dư thực tế |
| Fraud indicators | Velocity, beneficiary risk, device change, unusual pattern, mule account alert | Chỉ báo để điều tra và áp dụng biện pháp kiểm soát; không phải kết luận độc lập |

### 5.1. OTP thành công không đồng nghĩa khách hàng đã cho phép giao dịch

OTP có thể được nhập bởi khách hàng, kẻ gian đã chiếm quyền SIM/thiết bị hoặc khách hàng bị lừa cung cấp mã. Cần xem OTP được gửi đến số/thiết bị nào, nội dung SMS/push hiển thị gì, thời điểm gửi/nhập, có đổi SIM hoặc thiết bị trước đó không, và giao dịch có bất thường không. Không yêu cầu khách hàng tiết lộ OTP cũ để “xác minh”.

### 5.2. Sinh trắc học thành công không tự kết luận ý chí

Sinh trắc học có thể xác minh người đang thao tác trên thiết bị, nhưng cần xem thiết bị thuộc ai, có bị mở khóa/cưỡng ép/đăng ký lại hay không, dữ liệu có xác minh cục bộ hay qua nhà cung cấp và giao dịch nào được hiển thị khi xác nhận. Bằng chứng sinh trắc học là một phần của hồ sơ, không thay thế đánh giá bối cảnh.

### 5.3. 3-D Secure không tự loại trừ gian lận

3DS có thể cung cấp dữ liệu xác thực hoặc chuyển trách nhiệm theo quy tắc scheme trong một số trường hợp. Ngân hàng phải kiểm tra kết quả challenge/frictionless, ECI/CAVV hoặc dữ liệu tương đương, merchant/acquirer và lý do dispute. Không kết luận mọi giao dịch có 3DS đều do chủ thẻ cho phép; cũng không bỏ qua quy tắc liability shift khi xác định trách nhiệm.

### 5.4. Địa chỉ IP và vị trí thiết bị chỉ là chỉ báo

IP có thể là VPN, mạng di động hoặc NAT dùng chung; vị trí thiết bị có sai số; thiết bị có thể được người khác sử dụng. Cần đối chiếu với lịch sử thiết bị, hành vi, thay đổi bảo mật và thời gian. Không kết luận gian lận chỉ vì IP ở một tỉnh/quốc gia khác hoặc vị trí không trùng địa chỉ đăng ký.

### 5.5. Bảo toàn chứng cứ

Giữ nguyên bản ghi gốc, thời điểm hệ thống, nguồn trích xuất, người truy cập và lịch sử thay đổi. Khi trích xuất dữ liệu, ghi nhận người thực hiện, thời gian, hệ thống nguồn, bộ lọc và mã tham chiếu. Không sửa/xóa log để “làm sạch” hồ sơ; mọi ghi chú bổ sung phải là bản ghi mới có người tạo và timestamp.

## 6. Quy trình xử lý vụ việc từ tiếp nhận đến kết luận

Một quy trình chuẩn cần tách hoạt động bảo vệ tức thời, phân loại, điều tra, quyết định tài chính và đóng vụ việc.

```mermaid
flowchart TD
    A[Khách hàng báo giao dịch không do mình thực hiện] --> B[Xác minh danh tính và tạo case ID]
    B --> C[Tra cứu transaction ID và trạng thái tiền]
    C --> D[Containment: khóa thẻ/token/phiên phù hợp]
    D --> E[Phân loại: unauthorized / APP scam / merchant dispute / duplicate / unknown]
    E --> F[Thu thập lời khai và bằng chứng]
    F --> G[Đối chiếu auth, device, clearing, ledger và đối tác]
    G --> H{Đủ căn cứ kết luận?}
    H -- Chưa --> I[Tiếp tục tra soát / giữ UNKNOWN / escalations]
    I --> G
    H -- Có --> J[Quyết định trách nhiệm và phương án tài chính]
    J --> K{Có căn cứ hoàn/đảo/chargeback?}
    K -- Có --> L[Thực hiện bút toán/claim có tham chiếu]
    K -- Không --> M[Thông báo kết quả và quyền khiếu nại tiếp]
    L --> N[Đối soát số dư và các bên]
    N --> O[Thông báo kết quả, đóng case]
    M --> O
```

### 6.1. Mở case

Tạo case ID, ghi thông tin khách hàng đã xác minh, giao dịch bị khiếu nại, thời điểm báo, kênh tiếp nhận, loại phủ nhận và mức độ khẩn cấp. Một case có thể liên kết nhiều transaction ID nhưng mỗi giao dịch phải có số tiền và trạng thái riêng.

### 6.2. Containment

Đánh giá nguy cơ còn tiếp diễn. Khóa thẻ, token, session, phương thức xác thực hoặc kênh theo phạm vi phù hợp. Với chuyển tiền đã gửi, liên hệ đầu mối ngân hàng nhận để đề nghị giữ/thu hồi ngay nếu cơ chế cho phép. Ghi lại hành động nào đã thực hiện và hành động nào khách hàng từ chối/không thể thực hiện.

### 6.3. Phân loại sơ bộ

Chọn loại vụ việc dựa trên lời khai ban đầu và dữ liệu có sẵn. Phân loại sơ bộ không phải kết luận cuối. Nếu có dấu hiệu khách hàng tự chuyển tiền theo hướng dẫn lừa đảo, ghi APP scam; nếu khách hàng phủ nhận hoàn toàn thao tác, ghi unauthorized/ATO; nếu khách hàng đã mua hàng nhưng tranh chấp giao hàng, ghi merchant dispute.

### 6.4. Điều tra

Thu thập dữ liệu từ kênh, core banking, card switch, clearing, merchant/acquirer, ngân hàng nhận, ATM operator hoặc đơn vị cung cấp token. Kiểm tra timeline và tính nhất quán giữa log, trạng thái tài khoản, bút toán và thông báo. Nếu dữ liệu thiếu hoặc đối tác chưa phản hồi, ghi rõ nguồn còn thiếu và ngày dự kiến nhận.

### 6.5. Quyết định

Đánh giá theo hợp đồng, quy định áp dụng, quy tắc scheme/clearing, chứng cứ và thẩm quyền nội bộ. Quyết định phải nêu giao dịch nào được xác nhận trái phép, giao dịch nào hợp lệ, số tiền được hoàn/không hoàn, căn cứ, người phê duyệt và quyền yêu cầu xem xét lại. Không dùng một kết luận chung cho toàn bộ case nếu các giao dịch có bằng chứng khác nhau.

### 6.6. Thực hiện tài chính và đóng case

Nếu được hoàn/đảo/chargeback, thực hiện bút toán có tham chiếu giao dịch gốc, đối chiếu sổ tiền và thông báo. Nếu không hoàn, giải thích căn cứ và cung cấp đường khiếu nại tiếp theo. Đóng case chỉ khi đã cập nhật trạng thái giao dịch, tiền, hạn mức, thẻ/token, thông báo và các action còn mở.

## 7. Trách nhiệm, thời hạn và phương án hoàn tiền

Trách nhiệm không thể xác định chỉ từ việc khách hàng có nhập OTP/PIN hay không. Cần xét phương thức xác thực, bảo mật kênh, nghĩa vụ của khách hàng/ngân hàng/merchant, quy tắc scheme, nội dung hợp đồng, thời điểm báo và bằng chứng. Thời hạn thông báo, phản hồi và chargeback khác nhau theo sản phẩm, kênh, luật và scheme; nhân viên phải dùng lịch/biểu thời hạn hiện hành của đúng tuyến giao dịch.

### 7.1. Không hứa hoàn tiền ngay khi mở case

Mở case hoặc khóa thẻ không tự tạo quyền hoàn tiền. Ngân hàng có thể có chính sách cấp tín dụng tạm thời/provisional credit trong một số sản phẩm hoặc khu vực, nhưng điều kiện, thời điểm và cách thu hồi khoản tạm ghi có phải được xác định rõ. Không hứa chắc chắn sẽ hoàn trước khi có căn cứ và quyết định.

### 7.2. Hoàn tiền tạm thời

Nếu chính sách cho phép provisional credit trong lúc điều tra, phải lưu số tiền, ngày ghi Có, lý do, điều kiện, thông báo khách hàng và cách xử lý nếu kết quả cuối khác. Khoản ghi Có tạm thời cần được theo dõi riêng với khoản hoàn tiền cuối cùng để tránh ghi Có hai lần.

### 7.3. Chargeback thẻ

Chargeback là cơ chế tranh chấp giữa issuer, acquirer và merchant theo quy tắc scheme, có reason code, thời hạn và yêu cầu chứng từ riêng. Issuer cần xác định đúng lý do: fraud, duplicate, goods/services not received, incorrect amount hoặc lý do khác. Không dùng reason code “unauthorized” nếu bản chất là tranh chấp chất lượng hàng hóa. Merchant/acquirer có thể phản hồi bằng chứng; kết quả phụ thuộc quy tắc và chứng cứ.

### 7.4. Recall/return chuyển khoản

Với chuyển khoản, ngân hàng gửi yêu cầu recall/tra soát đến ngân hàng nhận hoặc hệ thống thanh toán. Việc gửi recall không đảm bảo tiền được trả; tiền có thể đã được rút/chuyển tiếp hoặc tài khoản nhận không đủ. Cần theo dõi trạng thái yêu cầu, phản hồi ngân hàng nhận, số tiền thu hồi được và phần còn thiếu. Không ghi Có khách hàng như tiền đã thu hồi nếu mới chỉ gửi yêu cầu.

### 7.5. APP scam

Nếu khách hàng tự xác nhận chuyển tiền sau khi bị lừa, ngân hàng cần hành động nhanh để liên hệ ngân hàng nhận và cơ quan/đầu mối phù hợp theo quy trình. Việc thu hồi phụ thuộc tiền còn ở tài khoản nhận, phản hồi đối tác và quy định. Phân loại APP scam riêng để phân tích cảnh báo, xác minh người thụ hưởng, nội dung cảnh báo trước chuyển và khả năng can thiệp.

### 7.6. Merchant refund

Nếu merchant đồng ý hoàn tiền, khoản hoàn có thể đi qua clearing thẻ hoặc chuyển khoản riêng. Kiểm tra merchant refund reference, amount/currency, ngày và giao dịch gốc. Không vừa ghi nhận refund từ merchant vừa ghi chargeback hoàn tiền cho cùng số tiền nếu không có cơ chế netting/đảo phù hợp.

## 8. Tác động đến số dư, khoản giữ và hạn mức

Khi tiếp nhận khiếu nại, ngân hàng phải xác định tiền đang ở đâu và đã ảnh hưởng đến số dư nào. Việc khách hàng phủ nhận giao dịch không tự đảo bút toán; biện pháp khóa tài khoản cũng không tự hoàn lại số tiền đã ghi Nợ.

### 8.1. Authorization hold chưa phải debit cuối

Ví dụ thẻ được cấp phép 2.000.000 đồng nhưng merchant chưa gửi clearing. Nếu khoản authorization hold đang hiệu lực:

| Chỉ tiêu | Trước authorization | Sau authorization hold |
|---|---:|---:|
| Ledger balance | 10.000.000 | 10.000.000 |
| Active card hold | 0 | 2.000.000 |
| Available balance | 10.000.000 | 8.000.000 |
| Posted debit | 0 | 0 |

Nếu điều tra xác định authorization trái phép và có thể hủy/giải phóng theo quy tắc, ngân hàng xử lý hold và theo dõi clearing đến hết thời hạn liên quan. Không ghi nhận refund 2 triệu nếu chưa từng có debit posted.

### 8.2. Card clearing đã ghi Nợ

Nếu giao dịch 2.000.000 đồng đã posted, số dư ledger và available giảm theo bút toán. Khi có căn cứ hoàn tiền, ghi Có/đảo riêng tham chiếu transaction gốc. Không xóa dòng ghi Nợ ban đầu vì cần giữ dấu vết sao kê và audit.

### 8.3. Chuyển khoản đã ghi Nợ nhưng chưa rõ settlement

Nếu tài khoản khách hàng đã ghi Nợ 30.000.000 đồng và payment đang `UNKNOWN`, không ghi Có ngay chỉ vì khách hàng báo không thực hiện. Tra cứu clearing/ngân hàng nhận. Nếu payment chưa được gửi hoặc bị từ chối cuối và tiền được hoàn, thực hiện bút toán hoàn theo reference. Nếu tiền đã chuyển thành công, tiếp tục tra soát/recall và đánh giá trách nhiệm; không tự giả định đã thu hồi.

### 8.4. Tiền đã bị giữ nhưng chưa ghi Nợ

Nếu lệnh bị hold trước khi ghi Nợ, available balance có thể giảm nhưng ledger chưa đổi. Tùy kết quả điều tra, ngân hàng có thể duy trì, điều chỉnh hoặc giải phóng hold. Nếu payment đã được gửi ra ngoài và kết quả chưa rõ, không giải phóng khoản giữ khi điều đó có thể cho phép khách hàng sử dụng tiền hai lần hoặc tạo thiếu hụt thanh toán.

### 8.5. Hạn mức thẻ và hạn mức giao dịch

Authorization hold làm giảm hạn mức khả dụng của thẻ; clearing/posted debit chuyển thành dư nợ thẻ hoặc giảm tiền gửi. Khi hold được giải phóng, hạn mức khả dụng được khôi phục theo quy tắc. Khi hoàn tiền, hạn mức có thể được cập nhật sau khi nhận thông điệp refund/credit và ghi sổ. Không khôi phục hạn mức hai lần do cả hold release và refund cùng được xử lý như hai khoản hoàn cho cùng giao dịch.

## 9. Bút toán minh họa theo trạng thái

Sơ đồ tài khoản dưới đây chỉ minh họa nguyên tắc nghiệp vụ; tài khoản GL/subledger cụ thể phụ thuộc hệ thống và chính sách kế toán ngân hàng.

### 9.1. Chỉ có authorization hold

Với giao dịch thẻ 2.000.000 đồng chưa clearing, có thể chỉ ghi nhận reservation ở subledger/quản lý hạn mức. Không ghi Nợ tiền gửi/ghi Có clearing như một khoản thanh toán cuối. Nếu hold bị giải phóng, cập nhật reservation; không tạo bút toán refund.

### 9.2. Giao dịch thẻ được clearing và posted

Ví dụ giao dịch thẻ 2.000.000 đồng:

| Tài khoản | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Tiền gửi thanh toán khách hàng / khoản phải thu chủ thẻ | 2.000.000 |  |
| Phải trả tổ chức thẻ/clearing |  | 2.000.000 |
| **Tổng** | **2.000.000** | **2.000.000** |

Với thẻ tín dụng, bút toán Nợ/Có sẽ phản ánh khoản phải thu chủ thẻ và nghĩa vụ clearing theo sơ đồ riêng. Không áp dụng cùng một tài khoản GL cho thẻ ghi nợ và thẻ tín dụng.

### 9.3. Hoàn tiền sau khi giao dịch đã posted

Nếu ngân hàng quyết định hoàn 2.000.000 đồng hoặc nhận refund/chargeback hợp lệ:

| Tài khoản | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Phải trả tổ chức thẻ/clearing hoặc tài khoản hoàn theo quy trình | 2.000.000 |  |
| Tiền gửi khách hàng / giảm khoản phải thu chủ thẻ |  | 2.000.000 |
| **Tổng** | **2.000.000** | **2.000.000** |

Phải gắn refund/chargeback với transaction gốc và cập nhật trạng thái khi khoản hoàn được xác nhận. Nếu ngân hàng cấp provisional credit trước, theo dõi riêng khoản tạm cấp và điều chỉnh sau quyết định cuối.

### 9.4. Chuyển khoản bị từ chối trước settlement

Nếu lệnh 30.000.000 đồng đã giữ chỗ nhưng bị từ chối cuối cùng trước ghi Nợ:

- Giải phóng reservation 30.000.000 đồng.
- Không tạo bút toán thanh toán đi.
- Giữ transaction record và lý do từ chối.

Nếu đã ghi Nợ vào tài khoản chờ/clearing rồi nhận return, ghi bút toán hoàn theo đúng tài khoản clearing và tham chiếu giao dịch gốc.

### 9.5. Chuyển khoản đã đi và thu hồi được một phần

Khách hàng khiếu nại giao dịch 30.000.000 đồng; ngân hàng nhận chỉ thu hồi được 12.000.000 đồng. Khi tiền 12.000.000 đồng thực sự về và được xác nhận:

| Thành phần | Số tiền |
|---|---:|
| Giao dịch gốc đã ghi Nợ | 30.000.000 |
| Tiền thực thu hồi | 12.000.000 |
| Phần chưa thu hồi | 18.000.000 |

Chỉ ghi Có 12.000.000 đồng khi có bằng chứng tiền đã về/được ghi nhận theo cơ chế thanh toán. Phần 18.000.000 đồng còn lại tiếp tục tra soát và xử lý trách nhiệm; không ghi Có toàn bộ 30 triệu chỉ vì đã gửi recall.

### 9.6. Giao dịch duplicate

Nếu cùng một nghĩa vụ bị ghi Nợ hai lần, cần xác định khoản nào là bản ghi trùng. Giao dịch hợp lệ giữ nguyên; khoản ghi trùng được hoàn/đảo theo tham chiếu gốc. Không đảo cả hai khoản nếu thực tế có hai chỉ thị độc lập hợp lệ.

## 10. Retry cùng lệnh và hai giao dịch độc lập

Khi khách hàng phủ nhận giao dịch, ngân hàng cần kiểm tra liệu sao kê có một lệnh bị ghi nhận nhiều lần hay khách hàng thực sự tạo hai lệnh riêng. Cùng số tiền, cùng tài khoản và cùng người thụ hưởng không đủ để kết luận duplicate.

| Tình huống | Dấu hiệu | Xử lý | Tác động số dư |
|---|---|---|---|
| Retry cùng payment | Cùng instruction/payment ID hoặc idempotency key, cùng payload | Tra cứu lệnh gốc, trả trạng thái; không tạo debit thứ hai | Chỉ một lần ghi Nợ/hold |
| Hai lệnh độc lập | Hai ID riêng, hai chỉ thị riêng, có thể có hai approval set | Xử lý và kiểm tra từng lệnh | Có thể có hai lần ghi Nợ nếu hợp lệ và đủ số dư/hạn mức |
| Cùng ID nhưng payload khác | ID/key trùng nhưng amount/beneficiary/currency thay đổi | Từ chối xung đột, mở điều tra | Không ghi đè lệnh gốc |
| Một lệnh nhiều thông điệp kỹ thuật | Một instruction ID, nhiều retry/message attempt | Liên kết mọi attempt về một transaction gốc | Không nhân số tiền theo số attempt |
| Một giao dịch có authorization và clearing | Cùng card transaction reference, hai giai đoạn khác nhau | Ghép authorization với clearing, điều chỉnh hold thành posted | Không tính thành hai giao dịch |
| Hai giao dịch thẻ cùng merchant | Hai authorization/clearing reference riêng | Kiểm tra hai lần mua, partial capture hoặc duplicate | Có thể là hai giao dịch hợp lệ hoặc một khoản trùng cần tra soát |

### 10.1. Ví dụ retry cùng lệnh chuyển tiền

Khách hàng tạo `TRF-5501` chuyển 30.000.000 đồng. Kênh ngân hàng đã tiếp nhận và hệ thống thanh toán có thể đã gửi lệnh, nhưng ứng dụng timeout. Khách hàng bấm gửi lại cùng `TRF-5501` và cùng nội dung. Ngân hàng phải trả trạng thái của lệnh gốc, tra cứu clearing và không tạo thêm debit/hold. Nếu trạng thái chưa rõ, giữ `UNKNOWN`.

### 10.2. Ví dụ hai lệnh chuyển tiền độc lập

Khách hàng tạo `TRF-5501` chuyển 30.000.000 đồng cho nhà cung cấp A và `TRF-5502` chuyển 30.000.000 đồng cho nhà cung cấp B. Đây là hai chỉ thị riêng. Nếu cả hai được xác thực/ủy quyền hợp lệ và tài khoản có đủ số dư, hai khoản 30 triệu có thể cùng được ghi Nợ. Không gộp thành một retry chỉ vì cùng ngày và số tiền.

### 10.3. Ví dụ giao dịch thẻ có authorization và clearing

Một giao dịch thẻ 1.500.000 đồng tạo authorization hold 1.500.000 đồng, sau đó clearing đến đúng 1.500.000 đồng. Đây là hai giai đoạn của cùng giao dịch, không phải hai khoản mua. Nếu clearing đến 1.650.000 đồng do tip/điều chỉnh hợp lệ theo scheme, phải đối chiếu quy tắc và dữ liệu merchant; không tự coi phần chênh lệch là giao dịch thứ hai.

### 10.4. Hai giao dịch thẻ độc lập cùng merchant và số tiền

Khách hàng thực hiện hai lần mua hàng, mỗi lần 1.500.000 đồng, có hai transaction reference riêng. Dù merchant descriptor và số tiền giống nhau, đây có thể là hai giao dịch độc lập. Cần kiểm tra hai đơn hàng, thời điểm, authorization code, RRN và clearing. Nếu một reference xuất hiện lặp do retry, mới xử lý như duplicate.

### 10.5. Kiểm tra duplicate trên cùng tài khoản nguồn

Với hai lệnh độc lập cùng tài khoản, kiểm tra số dư khả dụng lũy kế và khoản giữ. Không để hai lệnh cùng dùng một số dư cũ rồi cùng ghi Nợ vượt số dư. Ngược lại, không tự hủy lệnh thứ hai chỉ vì nó giống lệnh thứ nhất nếu có hai chỉ thị hợp lệ.

## 11. Giao dịch chuyển khoản bị khiếu nại

Chuyển khoản thường có thể được xử lý nội bộ hoặc liên ngân hàng. Ngân hàng cần xác định người tạo lệnh, phương thức xác thực, approver (nếu là tài khoản doanh nghiệp), tài khoản nguồn, beneficiary, payment rail và trạng thái cuối.

### 11.1. Các dữ liệu cần kiểm tra

- Instruction ID, payment ID, idempotency key và phiên bản payload.
- Tài khoản nguồn, số tiền, đồng tiền, phí, ngày giá trị và nội dung chuyển.
- Người dùng tạo lệnh, user role, thiết bị, session, IP và phương thức xác thực.
- Người thụ hưởng được thêm từ khi nào, ai tạo, có thay đổi gần thời điểm giao dịch không.
- Maker-checker/approval records, quorum và thời điểm phê duyệt.
- Hạn mức giao dịch/ngày, cảnh báo fraud/AML và kết quả kiểm tra.
- Thời điểm ghi Nợ, reservation, clearing reference, ACK/NAK, settlement và return.
- Ngân hàng nhận, tài khoản nhận, phản hồi tra soát và số tiền thu hồi được.

### 11.2. Nếu lệnh chưa được thực hiện

Nếu lệnh mới ở draft/pending approval và chưa gửi ra payment rail, ngân hàng có thể hủy/hold theo quyền và chính sách. Nếu có reservation, giải phóng đúng một lần khi hủy hợp lệ. Nếu lệnh đã được phê duyệt nhưng chưa thực hiện, phải kiểm tra quyền hủy và các điều kiện còn lại.

### 11.3. Nếu lệnh đã settlement

Không thể chỉ bấm “cancel” để đảo một khoản chuyển đã hoàn tất. Ngân hàng gửi recall/tra soát đến ngân hàng nhận, theo dõi phản hồi và số tiền thực thu hồi. Nếu khách hàng báo unauthorized, điều tra song song việc chiếm quyền và khả năng thu hồi; không chờ kết quả điều tra mới thực hiện bước khẩn cấp bảo vệ tài khoản.

### 11.4. Tài khoản nhận là tài khoản mule nghi vấn

Nếu hệ thống phát hiện beneficiary liên quan nhiều khiếu nại, nhận tiền nhanh rồi chuyển tiếp hoặc có cảnh báo rủi ro, chuyển đơn vị fraud/AML và đầu mối ngân hàng nhận theo quy trình. Việc giữ/đóng băng tài khoản nhận phải theo thẩm quyền và quy định; nhân viên xử lý khiếu nại không tự ý phong tỏa tài khoản tại ngân hàng khác.

## 12. Giao dịch thẻ bị khiếu nại

Với thẻ, ngân hàng cần xác định giao dịch có mặt thẻ hay không, entry mode, phương thức xác thực, merchant, acquirer, scheme và giai đoạn authorization/clearing.

### 12.1. Card-present

Kiểm tra EMV/chip, fallback, contactless, CVM, terminal ID, merchant ID, thời gian và địa điểm. Nếu có chip cryptogram hợp lệ, đây là bằng chứng kỹ thuật về cách thẻ được dùng nhưng vẫn cần xem xét khả năng thẻ/thiết bị bị đánh cắp, giao dịch cưỡng ép hoặc dữ liệu khác. Không suy luận chủ thẻ có mặt tại terminal chỉ từ entry mode.

### 12.2. Card-not-present

Kiểm tra merchant order, địa chỉ giao hàng, tài khoản merchant, device/IP indicators, 3DS, kết quả challenge, token, email/điện thoại liên hệ và lịch sử mua. Nếu merchant có bằng chứng giao hàng, cần đánh giá bằng chứng đó gắn với khách hàng/địa chỉ nào và có dấu hiệu account takeover không.

### 12.3. Tokenized wallet

Kiểm tra thời điểm provisioning token, thiết bị đăng ký, phương thức xác minh khi thêm thẻ vào ví, token requestor, trạng thái token và các giao dịch sau provisioning. Nếu khách hàng báo chưa từng thêm thẻ vào ví, ưu tiên khóa token và xác minh sự kiện provisioning.

### 12.4. Giao dịch định kỳ

Kiểm tra merchant mandate, ngày khách hàng đăng ký, thông tin thông báo, lần thu đầu, lần thu bị khiếu nại và yêu cầu hủy. Nếu khách hàng đã hủy dịch vụ nhưng merchant vẫn thu, xác định ngày hiệu lực hủy và quy tắc recurring transaction. Nếu khách hàng phủ nhận từng đăng ký, điều tra như khả năng sử dụng trái phép.

### 12.5. Chargeback và representment

Issuer phải gửi dispute đúng reason code, thời hạn và tài liệu. Acquirer/merchant có thể gửi representment; issuer đánh giá bằng chứng và có thể tiếp tục pre-arbitration/arbitration theo scheme nếu đủ điều kiện. Không hứa trước kết quả chargeback; ghi nhận deadline và trạng thái từng vòng.

## 13. ATM, quầy và giao dịch tiền mặt

Giao dịch tiền mặt có bằng chứng vận hành riêng. Một khoản ghi Nợ trên tài khoản chưa đủ chứng minh khách hàng đã nhận đủ tiền.

### 13.1. ATM không nhả tiền hoặc nhả thiếu

Kiểm tra ATM journal, transaction sequence, dispense command, số tờ dự kiến, số tờ thực tế, retract bin, cassette reconciliation, cash balancing và thông điệp reversal. Nếu ATM nhả thiếu, xác định số tiền khách hàng thực nhận và số tiền đã ghi Nợ. Điều chỉnh chỉ theo kết quả đối soát, có người kiểm tra và bút toán tham chiếu.

### 13.2. ATM bị can thiệp hoặc skimming

Nếu có dấu hiệu skimming, overlay, camera giả hoặc thiết bị can thiệp, khóa thẻ/credential liên quan, rà soát giao dịch cùng ATM/terminal, bảo toàn dữ liệu và chuyển đội ATM security. Không công bố chi tiết phát hiện có thể giúp đối tượng né kiểm soát.

### 13.3. Giao dịch tại quầy

Đối chiếu chứng từ giao dịch, giấy tờ nhận diện, chữ ký, teller ID, camera theo chính sách, thời điểm và bút toán. Nếu có nghi ngờ giả mạo giấy tờ/chữ ký, chuyển bộ phận điều tra và pháp chế; không chỉ dựa vào chữ ký nhìn giống mẫu để kết luận.

### 13.4. Nộp tiền mặt bị ghi sai

Nếu khách hàng nộp 10.000.000 đồng nhưng tài khoản chỉ được ghi Có 8.000.000 đồng, đối chiếu phiếu nộp, kiểm đếm, quỹ, teller journal và camera theo quy định. Đây có thể là lỗi quầy hoặc sai lệch tiền mặt, không phải giao dịch unauthorized theo nghĩa thông thường.

## 14. Thẻ, token và thông tin xác thực sau sự cố

Khi nghi lộ thẻ hoặc thông tin đăng nhập, cần vô hiệu hóa đúng credential. Việc khóa thẻ vật lý không nhất thiết thu hồi token ví điện tử; việc đổi mật khẩu không tự thu hồi mọi phiên hoặc thiết bị đã đăng ký.

| Đối tượng | Hành động bảo vệ | Kiểm tra sau hành động |
|---|---|---|
| Thẻ vật lý | Block card, phát hành thẻ thay thế | Xác nhận thẻ cũ không thể cấp phép giao dịch mới |
| Token ví | Suspend/revoke token | Xác nhận token requestor và thiết bị không dùng được token cũ |
| Mobile banking | Terminate sessions, reset credential, rebind device | Kiểm tra thiết bị mới và phiên cũ đã bị vô hiệu hóa |
| Internet banking doanh nghiệp | Khóa user hoặc role liên quan, kiểm tra maker/approver | Rà soát lệnh pending và ma trận quyền |
| SIM/OTP | Hướng dẫn liên hệ nhà mạng/khóa SIM theo quy trình; đổi phương thức xác thực sau xác minh | Kiểm tra số điện thoại và sự kiện SIM swap nếu dữ liệu có |
| Email/điện thoại liên hệ | Xác minh và cập nhật theo quy trình | Kiểm tra yêu cầu đổi thông tin gần thời điểm fraud |
| Beneficiary list | Tạm dừng thêm/sửa người thụ hưởng nếu cần | Rà soát beneficiary mới và lệnh đã tạo |

Không yêu cầu khách hàng cài ứng dụng điều khiển từ xa hoặc chia sẻ màn hình để “hỗ trợ khóa gian lận”. Hướng dẫn khách hàng chỉ dùng ứng dụng/đường dây chính thức và không đọc OTP/PIN cho người gọi đến.

## 15. Quyết định trách nhiệm và phê duyệt hoàn/điều chỉnh

Kết luận vụ việc có thể ảnh hưởng số dư, thu nhập phí, khoản phải thu và trách nhiệm với đối tác. Quyết định phải được phân quyền phù hợp, có căn cứ và không để người điều tra tự phê duyệt ngoại lệ tài chính của chính mình nếu chính sách yêu cầu dual control.

### 15.1. Các kết quả có thể có

| Kết quả | Điều kiện điển hình | Hành động tài chính |
|---|---|---|
| Confirmed unauthorized | Bằng chứng cho thấy giao dịch không được khách hàng cho phép và thuộc trách nhiệm hoàn trả theo quy tắc | Hoàn/đảo hoặc cấp tín dụng theo quyết định; xử lý đối tác/chargeback/recall |
| Customer-authorized but deceived | Khách hàng tự xác nhận nhưng bị lừa | Xử lý APP scam, thu hồi nếu có thể; xác định trách nhiệm theo luật/hợp đồng/chính sách |
| Merchant dispute | Khách hàng xác nhận thanh toán nhưng tranh chấp hàng hóa/dịch vụ | Chargeback/refund theo reason code hoặc merchant resolution |
| Duplicate processing | Một ý định bị ghi nhận hai lần | Hoàn/đảo phần ghi trùng; giữ giao dịch hợp lệ |
| Bank processing error | Ngân hàng ghi sai hoặc xử lý sai | Điều chỉnh sổ và bồi hoàn theo căn cứ, lưu lỗi vận hành |
| Unable to substantiate | Chứng cứ chưa đủ hoặc không đáp ứng điều kiện tranh chấp | Thông báo kết quả theo chính sách, lý do và quyền yêu cầu xem xét tiếp |
| Pending partner response | Đang chờ merchant/acquirer/receiving bank/scheme | Giữ case mở, deadline, owner và thông tin cập nhật cho khách hàng |

### 15.2. Tách quyết định gian lận khỏi quyết định hạch toán

Đơn vị fraud có thể kết luận giao dịch có dấu hiệu unauthorized; đơn vị kế toán/ops thực hiện bút toán hoàn theo phê duyệt. Cần liên kết case decision ID với adjustment journal ID. Không để một ghi chú “đồng ý hoàn” trong CRM tự động thay đổi số dư nếu chưa có lệnh tài chính được phê duyệt.

### 15.3. Phê duyệt theo số tiền và loại điều chỉnh

Ngân hàng có thể quy định cấp phê duyệt khác nhau cho provisional credit, goodwill credit, chargeback loss, refund từ merchant, đảo lỗi ngân hàng và write-off. Giao dịch có giá trị lớn, nhiều khách hàng bị ảnh hưởng hoặc nghi ngờ insider fraud cần escalation. Ngưỡng và cấp phê duyệt phải lấy từ chính sách có hiệu lực.

### 15.4. Không thu hồi provisional credit tùy tiện

Nếu đã cấp provisional credit, việc thu hồi sau kết quả điều tra phải theo điều kiện đã thông báo, quy định và thẩm quyền. Cần thông báo lý do, số tiền, ngày hạch toán và quyền khiếu nại. Không tự ghi Nợ lại tài khoản nếu khoản tín dụng tạm thời chưa có căn cứ thu hồi.

## 16. Retry, idempotency và kiểm soát ghi nhận trùng trong điều tra fraud

Trong điều tra, cần phân biệt ba dạng “trùng”: một yêu cầu kỹ thuật được retry, một giao dịch có nhiều giai đoạn authorization/clearing, và hai giao dịch kinh tế độc lập. Việc hai dòng sao kê giống số tiền không đủ để xác định duplicate.

### 16.1. Dấu hiệu nhận diện

- Cùng instruction/payment ID hoặc idempotency key thường chỉ ra một ý định gửi lại.
- Cùng RRN/STAN/authorization reference có thể nối các thông điệp của cùng giao dịch thẻ; cần kiểm tra chuẩn và hệ thống nguồn.
- Authorization và clearing cùng một giao dịch là hai giai đoạn, không phải hai lần mua.
- Hai transaction reference riêng, hai order/mandate riêng hoặc hai xác nhận độc lập có thể là hai giao dịch hợp lệ.
- Cùng reference nhưng payload thay đổi là xung đột cần điều tra; không ghi đè lệnh gốc.
- Một lệnh đã bị hủy cuối cùng rồi tạo lệnh thay thế cần liên kết `replaces` và xác minh lệnh cũ không settlement.

### 16.2. Không tự động gộp theo merchant, amount và timestamp gần nhau

Merchant có thể thu hai hóa đơn riêng cùng số tiền trong vài giây; giao dịch khách sạn có thể có authorization, incremental authorization và final capture; giao dịch chia nhỏ có thể có nhiều clearing hợp lệ. Hệ thống có thể phát cảnh báo tương tự, nhưng quyết định duplicate phải dựa trên định danh giao dịch, dữ liệu merchant và quy tắc kênh.

### 16.3. Một transaction có thể có nhiều amount

Giá trị authorization ban đầu, incremental authorization, partial capture, final clearing và refund có thể khác nhau. Cần tính exposure và số tiền cuối theo quy tắc scheme; không cộng authorization và clearing như hai khoản debit. Nếu clearing vượt authorization, kiểm tra allowance/partial capture/adjustment và quy tắc liên quan trước khi kết luận.

## 17. Đối soát cuối ngày và đóng vụ việc

Đối soát phải nối case management với hệ thống thẻ/chuyển tiền, tài khoản khách hàng, clearing, đối tác và sổ cái. Mỗi số tiền hoàn/đảo cần truy về giao dịch gốc và quyết định được duyệt.

| Nguồn dữ liệu | Nội dung cần đối chiếu |
|---|---|
| Case register | Case ID, loại vụ việc, transaction ID, số tiền, thời điểm báo và trạng thái |
| Customer contact | Lời khai, kênh xác minh, thời điểm phát hiện, thông báo và tài liệu nhận được |
| Card authorization | Authorization code, RRN/STAN, merchant/terminal, amount, currency, entry mode, CVM/3DS |
| Card clearing/scheme | Clearing reference, capture, refund, chargeback, reason code, representment và deadline |
| Digital channel log | User/device/session, login, OTP/push/biometric, beneficiary change và approval |
| Payment/clearing | Instruction/payment ID, message reference, ACK/NAK, settlement, return và UNKNOWN |
| ATM/branch | ATM journal, dispense/retract, teller voucher, cash balancing và bằng chứng theo quy định |
| Account ledger | Debit/credit, hold, available/ledger balance, value date và adjustment journal |
| Fraud/risk platform | Alert, rule/version, risk indicators, analyst decision và escalation |
| Recovery/recall | Đề nghị recall, ngân hàng nhận, số tiền thu hồi, phản hồi và phần chưa thu hồi |
| GL/finance | Provisional credit, refund, chargeback receivable/loss, reversal, fee và journal reference |
| Access/security register | Thẻ/token/session bị khóa, credential thay thế và thời điểm hiệu lực |

### 17.1. Đối chiếu số tiền bị khiếu nại

Với từng transaction ID, xác định amount/currency bị khiếu nại, amount authorized, amount cleared/posted, amount returned/refunded, provisional credit và số tiền còn tranh chấp. Không cộng các giai đoạn của cùng giao dịch thành tổng thiệt hại nếu chúng không phải các debit độc lập.

### 17.2. Đối chiếu số dư khách hàng

Một phép đối chiếu minh họa:

\[
Closing\ Ledger = Opening\ Ledger + Credits - Posted\ Debits + Valid\ Adjustments
\]

\[
Available = Closing\ Ledger - Active\ Holds - Restricted\ Amount + Eligible\ Overdraft
\]

Phải tính provisional credit, refund, reversal và hold release đúng bucket. Nếu khoản authorization hold đã giải phóng, không ghi thêm refund; nếu debit đã posted và được hoàn, phải có credit/adjustment tương ứng.

### 17.3. Đối chiếu thu hồi tiền

\[
Net\ Unrecovered = Confirmed\ Unauthorized/Disputed\ Amount - Confirmed\ Recoveries - Valid\ Credits
\]

Chỉ tính recovery khi tiền thực sự được nhận hoặc được ghi nhận chắc chắn theo cơ chế thanh toán. Yêu cầu recall đã gửi nhưng chưa có tiền về không được tính là recovery.

### 17.4. Điều kiện đóng case

- Đã xác minh danh tính và ghi nhận phạm vi khách hàng phủ nhận.
- Đã khóa/thu hồi credential phù hợp hoặc ghi rõ lý do không cần khóa.
- Đã xác định trạng thái giao dịch và dòng tiền cuối cùng, hoặc case được chuyển sang trạng thái chờ đối tác có deadline.
- Đã lưu chứng cứ, timeline, kết luận, căn cứ và cấp phê duyệt.
- Đã thực hiện refund/reversal/chargeback/recall theo quyết định hoặc nêu rõ vì sao không thực hiện.
- Đã đối chiếu ledger, available balance, hold, hạn mức và sổ cái.
- Đã thông báo kết quả và quyền yêu cầu xem xét tiếp cho khách hàng.
- Không còn payment UNKNOWN không có owner, deadline hoặc action tiếp theo.

## 18. Tải cao, độ trễ và tính đúng số dư

Khi có sự cố diện rộng như rò rỉ thông tin thẻ, chiếm quyền ứng dụng, merchant bị xâm nhập hoặc tài khoản nhận có dấu hiệu mule, số lượng khiếu nại và yêu cầu khóa/tra soát có thể tăng nhanh. Hệ thống phải ưu tiên bảo vệ khách hàng và giữ chính xác số dư, trạng thái payment, khoản giữ và hồ sơ vụ việc.

### 18.1. Độ trễ theo mốc nghiệp vụ

Theo dõi riêng:

- Thời gian từ lúc tiếp nhận đến khi tạo case ID và xác nhận cho khách hàng.
- Thời gian khóa thẻ/token/session hoặc hạn chế kênh sau yêu cầu hợp lệ.
- Thời gian gửi yêu cầu recall/hold đến ngân hàng nhận sau khi có thông tin chuyển khoản.
- Thời gian tra cứu authorization, clearing, settlement và ledger.
- Thời gian nhận phản hồi merchant/acquirer/ATM operator/receiving bank.
- Thời gian đánh giá chứng cứ và phê duyệt provisional credit/refund/adjustment.
- Thời gian cập nhật số dư và thông báo sau bút toán.
- Thời gian giải quyết case theo loại dispute và deadline scheme/quy định.
- Thời gian đối soát cuối ngày và phát hiện case chưa có owner.

Chỉ tiêu p95/p99 cần đặt theo từng hành động và mức độ khẩn cấp. Khóa thẻ/token và gửi yêu cầu recall thường cần ưu tiên nhanh hơn bước kết luận cuối; thời hạn chargeback hoặc phản hồi scheme là deadline cứng theo tuyến áp dụng, không được bỏ lỡ do backlog nội bộ. Không dùng một SLA chung cho mọi loại khiếu nại.

### 18.2. Tính đúng khi nhiều yêu cầu đồng thời

- Một case ID có thể liên kết nhiều transaction ID; mỗi giao dịch có kết quả và số tiền riêng.
- Một transaction/payment ID chỉ có một tác động debit/credit cho mỗi sự kiện tài chính hợp lệ.
- Retry cùng idempotency key không tạo thêm debit, hold, refund hoặc chargeback claim.
- Hai giao dịch độc lập phải được điều tra và hạch toán riêng dù cùng amount/merchant/account.
- Authorization và clearing của cùng giao dịch phải được liên kết, không tính thành hai khoản mua.
- Một hold chỉ được release hoặc chuyển thành posted một lần.
- Refund, provisional credit và chargeback không được ghi Có trùng cho cùng số tiền.
- Recovery chỉ ghi nhận theo tiền thực nhận; recall pending không làm tăng số dư khách hàng.
- Reversal phải tham chiếu journal/payment gốc; không xóa dòng ban đầu.
- Số dư khả dụng phải trừ các hold còn hiệu lực và cộng các credit đã được ghi nhận hợp lệ.
- Hạn mức thẻ/kênh phải cập nhật theo hold, clearing, reversal và refund đúng một lần.
- Mọi thay đổi case/decision/journal phải có actor, timestamp và lý do.

### 18.3. Đối soát giao dịch UNKNOWN trong tải cao

Nếu payment chưa có ACK, giữ reference gốc và phân nhóm theo rail/đối tác. Tra cứu transaction journal, clearing statement, Nostro, tài khoản nguồn và ngân hàng nhận. Không phát lệnh mới bằng reference khác chỉ để thử lại. Nếu khách hàng đã bị ghi Nợ, theo dõi khoản phải trả/clearing cho đến khi có kết quả cuối; nếu chưa ghi Nợ nhưng có hold, chỉ giải phóng theo kết quả và quy tắc của lệnh gốc.

### 18.4. Phát hiện sự cố diện rộng

Khi nhiều case có cùng merchant, ATM, thiết bị, beneficiary, IP range hoặc khoảng thời gian, nhóm fraud có thể mở incident liên kết để phân tích mẫu chung. Incident không thay thế case cá nhân; từng khách hàng vẫn cần transaction ID, số tiền, quyết định và bút toán riêng. Việc khóa diện rộng phải có tiêu chí, phạm vi, người phê duyệt và quy trình gỡ khóa để tránh ảnh hưởng khách hàng không liên quan.

## 19. Tiêu chí nghiệm thu nghiệp vụ

| Mã | Điều kiện và thao tác | Kết quả mong đợi |
|---|---|---|
| AC-01 | Khách hàng báo một giao dịch không do mình thực hiện và đã xác minh danh tính | Tạo case ID, liên kết transaction ID, ghi thời điểm báo và phạm vi phủ nhận |
| AC-02 | Khách hàng báo nhiều giao dịch trong cùng một lần liên hệ | Mỗi giao dịch có amount, currency, trạng thái và kết quả điều tra riêng trong cùng case hoặc case liên kết |
| AC-03 | Khách hàng chưa nhớ transaction reference nhưng cung cấp tài khoản, ngày và số tiền | Nhân viên tra cứu để định danh; không từ chối tiếp nhận chỉ vì thiếu reference |
| AC-04 | Khách hàng báo mất thẻ và có giao dịch lạ | Khóa thẻ theo quy trình, lưu thời điểm hiệu lực và rà soát giao dịch trước/sau khóa |
| AC-05 | Khách hàng nghi lộ thông tin mobile banking | Thu hồi phiên/token phù hợp, xác minh thiết bị và rà soát thay đổi hồ sơ/beneficiary |
| AC-06 | Khách hàng báo mất điện thoại nhưng thẻ vật lý còn giữ | Đánh giá rủi ro token/session riêng; không mặc định chỉ khóa thẻ vật lý là đủ |
| AC-07 | Khách hàng báo giao dịch nhưng chưa đủ chứng cứ | Vẫn mở case và hướng dẫn bổ sung; không yêu cầu khách hàng chứng minh toàn bộ trước khi tiếp nhận |
| AC-08 | Khách hàng nói đã mua hàng nhưng không nhận được hàng | Phân loại merchant dispute nếu có giao dịch được khách hàng cho phép; không tự gán unauthorized |
| AC-09 | Khách hàng tự chuyển tiền sau khi bị giả danh cơ quan chức năng | Phân loại APP scam để điều tra riêng; hỗ trợ recall khẩn cấp và đánh giá cảnh báo/ủy quyền |
| AC-10 | Khách hàng phủ nhận hoàn toàn việc tạo lệnh chuyển tiền | Điều tra unauthorized/ATO, access log, beneficiary change, approval và payment reference |
| AC-11 | Giao dịch thẻ có authorization hold nhưng chưa clearing | Không ghi nhận refund như debit đã posted; theo dõi hold và clearing theo quy tắc |
| AC-12 | Authorization 2 triệu làm giảm available nhưng ledger chưa đổi | Ledger giữ nguyên; active hold 2 triệu; available giảm 2 triệu |
| AC-13 | Giao dịch thẻ đã clearing và posted 2 triệu | Đối chiếu debit với clearing; nếu hoàn thì ghi credit/adjustment có tham chiếu gốc |
| AC-14 | Giao dịch thẻ có 3DS challenge thành công nhưng khách hàng phủ nhận | Xem dữ liệu 3DS cùng thiết bị, merchant, order và bằng chứng khác; không kết luận chỉ từ 3DS |
| AC-15 | Giao dịch thẻ có OTP thành công nhưng có dấu hiệu SIM swap | Điều tra thời điểm đổi SIM/thiết bị và nội dung xác thực; OTP không tự chứng minh chủ thẻ cho phép |
| AC-16 | Giao dịch card-present có chip EMV | Kiểm tra entry mode, cryptogram, CVM và terminal; không mặc định chủ thẻ trực tiếp có mặt |
| AC-17 | Khách hàng báo thẻ được thêm vào ví mà họ không thực hiện | Thu hồi token, kiểm tra provisioning/device verification và các giao dịch sau khi thêm token |
| AC-18 | Merchant gửi hai clearing cho một authorization/transaction reference | Kiểm tra duplicate/partial capture theo scheme; không tự coi mọi dòng cùng merchant là giao dịch riêng |
| AC-19 | Khách hàng phủ nhận giao dịch ATM | Tra cứu ATM journal, dispense/retract, cassette reconciliation và bút toán |
| AC-20 | ATM ghi Nợ 5 triệu nhưng chỉ nhả 3 triệu | Đối chiếu dispense/retract và quỹ; nếu xác nhận chỉ giao 3 triệu thì ghi Có/điều chỉnh 2 triệu theo journal tham chiếu gốc |
| AC-21 | Khách hàng báo chuyển khoản 30 triệu đang UNKNOWN | Tra cứu payment gốc, clearing và ngân hàng nhận; không gửi lệnh mới bằng mã khác |
| AC-22 | Chuyển khoản đã ghi Nợ nhưng chưa rõ settlement | Không ghi Nợ lần hai và không tự hoàn; giữ UNKNOWN và đối soát |
| AC-23 | Recall đã gửi nhưng ngân hàng nhận chưa trả tiền | Không ghi nhận recovery/credit khách hàng như tiền đã thu hồi |
| AC-24 | Recall thu hồi được 12 triệu trên giao dịch 30 triệu | Chỉ ghi nhận 12 triệu đã về; phần 18 triệu tiếp tục theo dõi |
| AC-25 | Một payment ID bị retry với cùng payload | Trả trạng thái gốc; chỉ một debit/hold/settlement |
| AC-26 | Hai payment ID riêng, hai chỉ thị riêng, cùng 30 triệu | Xử lý riêng; có thể có hai debit nếu cả hai hợp lệ và đủ số dư/hạn mức |
| AC-27 | Cùng idempotency key nhưng payload đổi beneficiary/amount | Từ chối xung đột, không ghi đè lệnh gốc |
| AC-28 | Authorization và clearing của cùng giao dịch thẻ xuất hiện thành hai bản ghi | Liên kết thành hai giai đoạn của một giao dịch; không tính thành hai khoản mua |
| AC-29 | Hai giao dịch độc lập cùng merchant và cùng amount, có reference riêng | Không tự gộp; điều tra từng transaction reference/order |
| AC-30 | Khách hàng yêu cầu hủy giao dịch đã settled | Chuyển recall/chargeback/return phù hợp; giữ bút toán gốc, không xóa giao dịch |
| AC-31 | Provisional credit được cấp trong khi điều tra | Lưu số tiền, điều kiện và trạng thái riêng; không ghi trùng với refund/chargeback cuối |
| AC-32 | Vụ việc được xác nhận unauthorized và có phê duyệt hoàn | Ghi Có/đảo theo journal tham chiếu gốc; cập nhật available/ledger và thông báo |
| AC-33 | Kết luận không đủ căn cứ hoàn | Nêu rõ căn cứ, bằng chứng đã xem và quyền yêu cầu xem xét tiếp; không tự ghi Nợ/thu hồi provisional credit ngoài thẩm quyền |
| AC-34 | Khách hàng đã hủy recurring mandate trước lần thu bị khiếu nại | Đối chiếu ngày hiệu lực hủy và lần thu; xử lý theo mandate/merchant/scheme |
| AC-35 | Giao dịch có dấu hiệu account takeover và thêm beneficiary mới | Ghi timeline, khóa credential phù hợp và rà soát toàn bộ lệnh liên quan |
| AC-36 | Một case gồm giao dịch hợp lệ và giao dịch unauthorized | Kết luận và xử lý tiền riêng cho từng transaction; không áp một kết quả cho toàn case |
| AC-37 | Hoàn tiền merchant và chargeback cùng đến cho một giao dịch | Đối chiếu reference và netting; ngăn ghi Có trùng |
| AC-38 | Giao dịch bị đảo/return sau khi đã ghi Nợ | Ghi bút toán hoàn tham chiếu giao dịch gốc; giữ lịch sử debit ban đầu |
| AC-39 | Nhiều case cùng merchant/ATM/beneficiary trong thời gian ngắn | Mở incident liên kết để điều tra mẫu chung nhưng giữ case/transaction riêng |
| AC-40 | Bằng chứng IP/vị trí khác địa chỉ khách hàng | Xem như chỉ báo, đối chiếu thiết bị/session và dữ liệu khác; không kết luận fraud chỉ từ vị trí |
| AC-41 | Khách hàng báo nhưng không cung cấp OTP/PIN bí mật | Nhân viên vẫn xử lý qua dữ liệu nội bộ; không yêu cầu khách hàng tiết lộ bí mật xác thực |
| AC-42 | Đóng case sau khi đã hoàn/đảo | Ledger, available, hold, GL, scheme/clearing và case decision khớp; thông báo khách hàng đã gửi |
| AC-43 | Tải cao có nhiều retry cùng payment ID | Một giao dịch chỉ có một tác động tài chính; trạng thái trả về nhất quán |
| AC-44 | Tải cao có hai lệnh độc lập cùng tài khoản nguồn | Kiểm tra số dư khả dụng lũy kế; không ghi Nợ vượt số dư/hạn mức |
| AC-45 | Tải cao có nhiều payment UNKNOWN | Mỗi reference có owner, tuổi ngoại lệ và bước tra soát; không tạo payment mới để thử lại |
| AC-46 | Đối soát cuối ngày có authorization hold và clearing cùng giao dịch | Hold được chuyển/release đúng một lần; không tính hai debit |
| AC-47 | Đối soát có provisional credit, refund và recovery | Phân loại riêng từng dòng, tránh hoàn/ghi Có trùng và chỉ ghi recovery khi tiền thực nhận |
| AC-48 | Vụ việc chạm deadline chargeback/partner response | Cảnh báo/escalation trước deadline theo scheme/rail cụ thể; không dùng SLA chung thay deadline |
| AC-49 | Nhân viên cập nhật kết luận hoặc thay đổi loại case | Lưu actor, timestamp, lý do, bằng chứng và quyết định phê duyệt; giữ lịch sử cũ |
| AC-50 | Kết thúc vụ việc | Có transaction-level outcome, số tiền cuối, trạng thái credential, bút toán, thông báo và đường khiếu nại tiếp theo |

### Checklist dữ liệu cần có cho một vụ việc khách hàng phủ nhận giao dịch

- Case ID, customer/CIF, tài khoản/thẻ, kênh tiếp nhận và thời điểm báo.
- Transaction ID, instruction/payment reference, RRN/STAN/authorization code nếu có.
- Ngày giờ, amount, currency, merchant/beneficiary, terminal/ATM và trạng thái giao dịch.
- Phạm vi khách hàng phủ nhận: toàn bộ, một phần, một lần hay nhiều lần.
- Lời khai về thẻ/thiết bị/SIM, thời điểm mất hoặc nghi lộ, thay đổi hồ sơ và liên hệ đáng ngờ.
- User/device/session, IP indicators, OTP/PIN/biometric/3DS/CVM và kết quả xác thực.
- Approval record, beneficiary creation/change, limit change và rule decision.
- Authorization, hold, clearing, posting, settlement, return/reversal/refund.
- Merchant/acquirer/receiving bank/ATM operator evidence và deadline theo scheme/rail.
- Recall/chargeback/representment, số tiền đã thu hồi và phần còn tranh chấp.
- Fraud analyst decision, reason code, người phê duyệt và căn cứ.
- Provisional credit/refund/adjustment journal, GL, available/ledger balance và hạn mức.
- Thẻ/token/session bị khóa, thiết bị thay thế và thời điểm hiệu lực.
- Thông báo khách hàng, owner, tuổi ngoại lệ, SLA/deadline và kết quả đối soát.

Khi hồ sơ được liên kết đầy đủ, ngân hàng có thể giải thích giao dịch đã được tạo qua kênh nào, tiền đang bị giữ hay đã ghi Nợ, chứng cứ nào hỗ trợ hoặc bác bỏ lời phủ nhận, khoản nào đã được thu hồi và số tiền cuối cùng cần hoàn/tiếp tục tranh chấp. Một retry cùng transaction/payment ID chỉ có một tác động tài chính; hai giao dịch độc lập phải được đánh giá và ghi nhận riêng, kể cả khi cùng số tiền và cùng tài khoản.
