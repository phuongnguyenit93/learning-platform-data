# Thay đổi nội dung lệnh sau khi đã có người phê duyệt

Phê duyệt giao dịch ngân hàng phải gắn với nội dung cụ thể của lệnh tại thời điểm người có thẩm quyền xem và chấp thuận. Nếu sau đó khách hàng hoặc nhân viên sửa số tiền, tài khoản nguồn, người thụ hưởng, đồng tiền, ngày giá trị hoặc điều kiện thanh toán, ngân hàng phải xác định phê duyệt cũ còn hiệu lực hay cần phê duyệt lại.

Nguyên tắc nghiệp vụ là người duyệt phải chấp thuận đúng lệnh sẽ được thực hiện. Một lệnh được duyệt với số tiền 80 triệu VND không thể tự động chuyển thành lệnh 120 triệu VND mà vẫn giữ nguyên phê duyệt cũ. Tương tự, thay số tài khoản nhận sau khi duyệt có thể làm tiền chuyển đến một chủ thể khác, nên phải kiểm tra lại thông tin người thụ hưởng và quyền phê duyệt.

Thay đổi nội dung lệnh cần được quản lý theo phiên bản. Mỗi phiên bản lưu đầy đủ tài khoản nguồn, người nhận, số tiền, đồng tiền, ngày giá trị, phí, nội dung thanh toán và các điều kiện liên quan. Phê duyệt phải tham chiếu đúng phiên bản; mọi thay đổi trọng yếu tạo phiên bản mới và đưa lệnh về trạng thái cần kiểm tra/phê duyệt lại theo chính sách.

## 1. Phân biệt lệnh, phiên bản lệnh và phê duyệt

Ba đối tượng phải được theo dõi riêng:

- **Lệnh thanh toán:** chỉ thị gốc của khách hàng/doanh nghiệp, có mã lệnh ổn định trong suốt vòng đời.
- **Phiên bản lệnh:** ảnh chụp nội dung lệnh tại một thời điểm, có số phiên bản và thời điểm hiệu lực.
- **Bản ghi phê duyệt:** quyết định của người duyệt đối với một phiên bản cụ thể, gồm người duyệt, vai trò, hạn mức, thời điểm, kết quả và căn cứ.

Ví dụ:

| Đối tượng | Giá trị |
|---|---|
| Mã lệnh | PAY-2026-00125 |
| Phiên bản 1 | Chuyển 80 triệu VND từ tài khoản A đến tài khoản B |
| Phê duyệt | Người duyệt cấp 1 và cấp 2 chấp thuận phiên bản 1 |
| Phiên bản 2 | Sửa số tiền thành 120 triệu VND |
| Trạng thái sau sửa | Chờ kiểm tra/phê duyệt lại theo ma trận áp dụng |

Mã lệnh có thể giữ nguyên để liên kết lịch sử, nhưng phiên bản 2 phải có dấu vết riêng. Không ghi đè phiên bản 1 khiến ngân hàng không thể chứng minh người duyệt đã xem nội dung nào.

### 1.1. Nội dung phải gắn với phê duyệt

Tùy loại thanh toán, dữ liệu được phê duyệt có thể gồm:

- Pháp nhân/chủ tài khoản và tài khoản nguồn.
- Tên người thụ hưởng, số tài khoản nhận, ngân hàng nhận và mã định tuyến.
- Số tiền, đồng tiền và quy tắc quy đổi ngoại tệ.
- Ngày lập, ngày giá trị, ngày thực hiện và thời hạn hiệu lực.
- Phí, bên chịu phí và phương thức tính phí.
- Nội dung chuyển tiền, mã hóa đơn/hợp đồng và mục đích thanh toán.
- Kênh thanh toán, loại giao dịch, ngân hàng trung gian hoặc quốc gia nhận.
- Lịch thanh toán định kỳ, số lần thực hiện và giới hạn tổng.
- Chứng từ đính kèm và điều kiện giải ngân/thanh toán.

Phê duyệt không chỉ là một trạng thái “đã duyệt”. Cần lưu phiên bản và nội dung mà người duyệt đã chấp thuận để tra soát khi có tranh chấp hoặc phát sinh giao dịch sai.

### 1.2. Phê duyệt theo phiên bản

Một bản ghi phê duyệt chỉ hợp lệ cho phiên bản được duyệt và trong phạm vi quyền của người duyệt. Khi nội dung trọng yếu thay đổi, ngân hàng phải đánh giá lại các phê duyệt đã có. Có thể giữ lại một số phê duyệt nếu chính sách cho phép và thay đổi không ảnh hưởng phạm vi của người duyệt; tuy nhiên, quyết định giữ hay vô hiệu phải được xác định rõ theo từng loại thay đổi.

Không được suy ra phê duyệt của phiên bản cũ tự động bao phủ phiên bản mới chỉ vì mã lệnh không đổi.

## 2. Phân loại thay đổi nội dung lệnh

Không phải thay đổi nào cũng có mức ảnh hưởng giống nhau. Cần đánh giá thay đổi có làm đổi nghĩa vụ thanh toán, rủi ro, quyền, hạn mức, số dư hoặc kết quả kiểm soát hay không.

### 2.1. Thay đổi trọng yếu

Các thay đổi sau thường làm thay đổi bản chất hoặc rủi ro của giao dịch và cần đánh giá/phê duyệt lại:

| Trường thay đổi | Tác động nghiệp vụ |
|---|---|
| Tài khoản nguồn | Đổi chủ thể trả tiền, số dư, quyền ký, hạn mức và tài khoản bị ghi Nợ |
| Người thụ hưởng | Có thể đổi chủ thể nhận tiền |
| Số tài khoản/IBAN nhận | Đổi đích thanh toán |
| Ngân hàng nhận/mã định tuyến | Đổi tuyến thanh toán và khả năng xử lý |
| Số tiền | Đổi số tiền ghi Nợ, hạn mức và số dư khả dụng |
| Đồng tiền | Có thể phát sinh FX, tỷ giá, phí và rủi ro ngoại hối |
| Ngày giá trị/ngày thực hiện | Ảnh hưởng lãi, thanh khoản, tỷ giá, giờ cắt và thời điểm ghi sổ |
| Loại giao dịch/kênh | Có thể đổi hạn mức, phí và điều kiện xử lý |
| Phí và bên chịu phí | Đổi tổng số tiền bị trích hoặc số tiền người nhận nhận được |
| Mục đích/nội dung có ý nghĩa tuân thủ | Có thể ảnh hưởng kiểm tra AML, hạn chế, chứng từ hoặc điều kiện thanh toán |
| Ngân hàng trung gian/quốc gia nhận | Đổi tuyến và các kiểm soát áp dụng |
| Số dòng hoặc tổng tiền lô | Đổi tổng nghĩa vụ và hạn mức của lệnh batch |

### 2.2. Thay đổi có thể không trọng yếu

Một số thay đổi chỉ phục vụ hiển thị hoặc đối chiếu, ví dụ:

- Sửa ghi chú nội bộ không gửi cho ngân hàng nhận.
- Sửa nhãn hiển thị trên danh sách lệnh.
- Bổ sung tham chiếu nội bộ không ảnh hưởng đến định tuyến, kiểm tra tuân thủ hoặc nội dung người nhận.

Chỉ được coi là không trọng yếu nếu chính sách sản phẩm đã định nghĩa rõ và thay đổi không làm thay đổi thông tin được người duyệt xem xét. Nếu nội dung chuyển tiền được gửi cho người nhận hoặc được dùng trong kiểm soát hóa đơn/tuân thủ, thay đổi nội dung đó có thể là trọng yếu.

### 2.3. Nguyên tắc phân loại

Ngân hàng cần xác định cho từng trường:

- Có làm thay đổi chủ thể trả hoặc nhận tiền không?
- Có làm thay đổi số tiền, đồng tiền hoặc ngày giá trị không?
- Có ảnh hưởng số dư khả dụng, khoản giữ hoặc hạn mức không?
- Có làm thay đổi quyền ký/phê duyệt hoặc cấp duyệt cần thiết không?
- Có ảnh hưởng phí, tỷ giá, tuyến thanh toán hoặc nghĩa vụ pháp lý không?
- Có làm thay đổi nội dung mà người duyệt đã dùng để ra quyết định không?

Nếu có một ảnh hưởng trọng yếu, lệnh phải được đánh giá lại. Không chỉ so sánh tổng số tiền; thay người nhận với cùng số tiền vẫn là thay đổi trọng yếu.

## 3. Trạng thái lệnh và thời điểm thay đổi

Khả năng sửa phụ thuộc trạng thái hiện tại của lệnh. Lệnh càng gần hoặc đã đi vào hệ thống thanh toán thì phạm vi sửa càng hạn chế.

| Trạng thái lệnh | Có thể sửa trực tiếp? | Cách xử lý |
|---|---|---|
| Nháp | Có | Sửa nội dung trước khi gửi duyệt |
| Chờ phê duyệt | Có thể | Tạo phiên bản mới; thu hồi yêu cầu duyệt cũ và gửi duyệt lại nếu thay đổi trọng yếu |
| Đã có một phần phê duyệt | Có thể theo chính sách | Khóa phiên bản cũ; đánh giá lại các phê duyệt đã có |
| Đã phê duyệt đủ, chưa thực hiện | Chỉ trong phạm vi cho phép | Thay đổi trọng yếu phải vô hiệu/đánh giá lại phê duyệt; kiểm tra lại số dư và hạn mức |
| Đã giữ tiền, chưa gửi đi | Có thể yêu cầu sửa/hủy | Điều chỉnh khoản giữ và yêu cầu phê duyệt lại theo phiên bản mới |
| Đã gửi sang hệ thống thanh toán | Không sửa trực tiếp nội dung gốc | Yêu cầu hủy/thu hồi/sửa đổi theo khả năng kênh và theo dõi kết quả |
| Đã ghi Nợ, đang xử lý | Không sửa trực tiếp | Tra soát/thu hồi riêng; không đổi đích của lệnh cũ |
| Đã quyết toán/thành công | Không sửa | Chỉ xử lý giao dịch hoàn trả, tra soát hoặc bồi hoàn theo quy trình riêng |
| Thất bại/đã hoàn | Không sửa lịch sử lệnh cũ | Tạo lệnh mới nếu khách hàng vẫn muốn thanh toán |

Một lệnh “đã phê duyệt” chưa chắc đã ghi Nợ. Phê duyệt là quyết định cho phép thực hiện; ghi Nợ và quyết toán là các sự kiện riêng. Ngân hàng cần hiển thị rõ trạng thái phê duyệt, trạng thái giữ tiền và trạng thái thanh toán.

## 4. Quy trình thay đổi sau khi đã có phê duyệt

Quy trình cần bảo đảm không có khoảng thời gian mà phiên bản mới được thực hiện bằng phê duyệt của phiên bản cũ.

1. Người có quyền gửi yêu cầu thay đổi và nêu lý do.
2. Hệ thống xác định trạng thái lệnh và trường thay đổi.
3. Nếu lệnh chưa gửi đi, tạo phiên bản mới; giữ nguyên phiên bản cũ và lịch sử phê duyệt.
4. Đánh giá thay đổi có trọng yếu không và xác định phê duyệt nào cần làm lại.
5. Tính lại số tiền, phí, tỷ giá, số dư khả dụng và hạn mức theo nội dung mới.
6. Xử lý khoản giữ tiền của phiên bản cũ: duy trì, điều chỉnh hoặc giải phóng theo chính sách; không để giữ trùng.
7. Chạy lại các kiểm tra người thụ hưởng, tuân thủ, hạn chế và điều kiện thanh toán bị ảnh hưởng.
8. Đưa phiên bản mới về trạng thái chờ duyệt phù hợp với ma trận thẩm quyền.
9. Người duyệt xem đầy đủ nội dung mới và phần thay đổi so với phiên bản trước.
10. Khi đủ phê duyệt, thực hiện lệnh theo đúng phiên bản mới và ghi nhận kết quả.

Nếu khách hàng hủy yêu cầu thay đổi trước khi phiên bản mới được duyệt, hệ thống có thể khôi phục phiên bản cũ nếu phiên bản đó vẫn còn hiệu lực, chưa hết hạn và chưa bị hủy. Việc khôi phục phải là một sự kiện có dấu vết, không xóa phiên bản thay đổi đã bị từ chối/hủy.

### 4.1. Nội dung người duyệt cần nhìn thấy

Người duyệt cần được xem:

- Nội dung đầy đủ của phiên bản mới.
- Phiên bản trước và các trường thay đổi.
- Người yêu cầu thay đổi, thời điểm và lý do.
- Tác động đến số dư khả dụng, hạn mức và phí.
- Kết quả xác minh người thụ hưởng/tuyến thanh toán.
- Phê duyệt trước đó còn hiệu lực phần nào và phần nào bị vô hiệu.
- Chứng từ mới hoặc thay đổi so với hồ sơ cũ.

Không chỉ hiển thị thông báo “lệnh đã thay đổi”. Người duyệt phải đủ thông tin để đánh giá lại quyết định.

## 5. Ví dụ thay đổi số tiền sau khi đã duyệt

Giả định tài khoản nguồn có số dư sổ cái 200.000.000 VND. Có một khoản giữ khác 20.000.000 VND. Lệnh chuyển tiền phiên bản 1 là 80.000.000 VND và đã được phê duyệt, ngân hàng đã giữ tiền theo quy tắc sản phẩm.

| Thành phần | Số tiền |
|---|---:|
| Số dư sổ cái | 200.000.000 |
| Khoản giữ khác | 20.000.000 |
| Khoản giữ của lệnh phiên bản 1 | 80.000.000 |
| Số dư khả dụng | 100.000.000 |

Khách hàng yêu cầu tăng số tiền lên 120.000.000 VND sau khi đã duyệt.

Nếu thay đổi được chấp nhận và chính sách yêu cầu giữ đủ số tiền mới, hệ thống phải thay khoản giữ 80 triệu bằng khoản giữ 120 triệu theo cách kiểm soát nhất quán:

| Thành phần | Trước thay đổi | Sau thay đổi |
|---|---:|---:|
| Số dư sổ cái | 200.000.000 | 200.000.000 |
| Khoản giữ khác | 20.000.000 | 20.000.000 |
| Khoản giữ của lệnh | 80.000.000 | 120.000.000 |
| Số dư khả dụng | 100.000.000 | 60.000.000 |

Số dư sổ cái không đổi chỉ vì sửa lệnh. Số dư khả dụng giảm thêm 40 triệu do khoản giữ tăng. Phiên bản 1 không còn được thực hiện; phiên bản 2 phải qua kiểm tra hạn mức và phê duyệt theo mức 120 triệu. Nếu tài khoản không đủ số dư khả dụng để giữ khoản mới, lệnh không được chuyển sang trạng thái sẵn sàng thực hiện.

Không được giữ đồng thời 80 triệu của phiên bản 1 và 120 triệu của phiên bản 2 cho cùng một chỉ thị, vì như vậy sẽ giữ 200 triệu và làm sai số dư khả dụng. Việc giải phóng khoản giữ cũ và tạo khoản giữ mới phải có liên kết và kết quả đối soát.

### 5.1. Nếu giảm số tiền

Nếu khách hàng giảm từ 80 triệu xuống 50 triệu:

- Phê duyệt cũ vẫn phải được đánh giá theo chính sách vì số tiền là trường được duyệt.
- Nếu chính sách cho phép giữ các phê duyệt đã có khi giảm tiền, phải ghi rõ phạm vi và lý do.
- Khoản giữ có thể điều chỉnh từ 80 triệu xuống 50 triệu sau khi phiên bản mới hợp lệ.
- 30 triệu được giải phóng khỏi khoản giữ và làm tăng số dư khả dụng.
- Phải tính lại phí nếu phí phụ thuộc số tiền.

Không mặc định giảm tiền luôn được miễn phê duyệt lại. Một số ma trận phê duyệt yêu cầu phê duyệt chính xác số tiền hoặc nội dung cuối cùng.

## 6. Thay đổi người thụ hưởng sau phê duyệt

Đổi người thụ hưởng hoặc số tài khoản nhận là thay đổi trọng yếu ngay cả khi số tiền không đổi. Phê duyệt cũ đã được đưa ra cho người nhận cũ, nên không thể dùng để cho phép chuyển đến người nhận mới nếu không có quy trình đánh giá lại.

Ngân hàng cần:

- Xác minh người yêu cầu thay đổi có quyền trên lệnh.
- Kiểm tra người thụ hưởng mới và tài khoản nhận.
- Xác định thay đổi có ảnh hưởng kiểm soát AML, danh sách hạn chế, quốc gia hoặc ngân hàng nhận không.
- Giữ nguyên snapshot người nhận của phiên bản cũ.
- Tạo phiên bản mới và yêu cầu phê duyệt lại theo ma trận.
- Kiểm tra lại hạn mức người thụ hưởng mới và các giới hạn liên quan.
- Thông báo kết quả và lưu lịch sử.

Nếu lệnh cũ đã gửi sang ngân hàng nhận, việc đổi hồ sơ người thụ hưởng không làm thay đổi người nhận của lệnh đó. Nếu muốn đổi người nhận, khách hàng phải yêu cầu thu hồi/hủy lệnh theo quy trình của kênh rồi lập lệnh mới khi đủ điều kiện.

## 7. Thay đổi tài khoản nguồn, ngày giá trị và đồng tiền

### 7.1. Đổi tài khoản nguồn

Đổi tài khoản nguồn làm thay đổi chủ thể bị ghi Nợ, số dư khả dụng, quyền giao dịch, hạn mức và có thể cả phí. Cần kiểm tra:

- Tài khoản mới có thuộc đúng pháp nhân/người trả tiền không.
- Người lập và người duyệt có quyền trên tài khoản mới không.
- Số dư khả dụng và khoản giữ hiện tại.
- Hạn mức theo tài khoản, pháp nhân, người duyệt và kênh.
- Quyền trích tiền/ủy quyền đối với tài khoản mới.

Khoản giữ trên tài khoản nguồn cũ phải được giải phóng theo trạng thái lệnh; khoản giữ trên tài khoản mới chỉ được tạo sau khi kiểm tra đủ điều kiện. Không ghi Nợ tài khoản cũ rồi ghi Nợ tài khoản mới cho cùng một phiên bản lệnh.

### 7.2. Đổi ngày giá trị hoặc ngày thực hiện

Ngày giá trị có thể ảnh hưởng:

- Số dư khả dụng và kế hoạch thanh khoản.
- Ngày tính lãi hoặc phí.
- Giờ cắt và ngày làm việc.
- Tỷ giá áp dụng cho giao dịch ngoại tệ.
- Hạn mức ngày và thời điểm người duyệt có quyền.
- Ngày đến hạn của hóa đơn/hợp đồng.

Nếu ngày mới làm thay đổi tỷ giá hoặc phí, cần báo số tiền mới và yêu cầu phê duyệt/xác nhận lại theo quy định. Lệnh đã gửi không được đổi ngày bằng cách sửa trường trên hồ sơ; cần yêu cầu sửa/hủy theo kênh.

### 7.3. Đổi đồng tiền

Đổi từ VND sang USD hoặc ngược lại có thể làm phát sinh giao dịch FX, tỷ giá, phí và yêu cầu kiểm soát ngoại hối. Phải tính lại:

- Số tiền nguồn và số tiền người nhận.
- Tỷ giá, chiều mua/bán và thời hạn báo giá.
- Phí và bên chịu phí.
- Hạn mức theo đồng tiền/quốc gia.
- Số dư khả dụng của tài khoản nguồn.

Phê duyệt cho một lệnh VND không tự động bao phủ lệnh USD cùng giá trị quy đổi.

## 8. Thay đổi phí, nội dung và tuyến thanh toán

### 8.1. Phí và bên chịu phí

Đổi phí hoặc lựa chọn người trả phí có thể làm thay đổi tổng số tiền bị trích và số tiền người nhận thực nhận. Nếu tổng số tiền khách hàng phải trả tăng, phải kiểm tra lại số dư và hạn mức. Nếu phí được khấu trừ từ số tiền người nhận, cần hiển thị lại số tiền ròng.

### 8.2. Nội dung chuyển tiền/tham chiếu

Nội dung có thể chỉ là ghi chú hoặc là thông tin bắt buộc để đối chiếu hóa đơn, hợp đồng, thuế hoặc mục đích thanh toán. Cần xác định:

- Nội dung có được gửi đến ngân hàng nhận/người thụ hưởng không.
- Có được dùng trong kiểm soát tuân thủ không.
- Có phải mã hóa đơn hoặc tham chiếu bắt buộc không.
- Sửa nội dung có làm thay đổi căn cứ thanh toán không.

Nếu chỉ là ghi chú nội bộ, chính sách có thể cho sửa mà không yêu cầu phê duyệt lại, nhưng vẫn lưu lịch sử. Nếu là mục đích thanh toán hoặc thông tin tuân thủ, thay đổi có thể cần kiểm tra và phê duyệt lại.

### 8.3. Ngân hàng trung gian và tuyến thanh toán

Đổi ngân hàng trung gian, mã định tuyến, quốc gia nhận hoặc loại dịch vụ có thể làm thay đổi phí, thời gian xử lý, kiểm tra hạn chế và rủi ro. Phải chạy lại các kiểm soát liên quan trước khi lệnh được gửi. Không dùng phê duyệt cũ nếu tuyến mới nằm ngoài phạm vi người duyệt đã chấp thuận.

## 9. Ma trận phê duyệt và thẩm quyền

Phê duyệt lại phải dựa trên nội dung mới và ma trận quyền có hiệu lực tại thời điểm duyệt.

Các chiều thường dùng:

- Số tiền từng giao dịch.
- Tổng tiền trong ngày hoặc tổng batch.
- Tài khoản nguồn và pháp nhân.
- Loại giao dịch/kênh/đồng tiền.
- Người thụ hưởng mới hoặc người nhận rủi ro cao.
- Người lập, người duyệt và vai trò ký.
- Hạn mức ủy quyền và thời hạn ủy quyền.

Ví dụ ma trận:

| Giá trị lệnh | Người duyệt cấp 1 | Người duyệt cấp 2 |
|---|---|---|
| Đến 100 triệu VND | Có quyền duyệt | Không bắt buộc theo giả định |
| Trên 100 đến 500 triệu VND | Duyệt bước 1 | Duyệt bước 2 |
| Trên 500 triệu VND | Có thể tham gia bước 1 nếu được ủy quyền | Cấp có thẩm quyền cao hơn theo chính sách |

Nếu lệnh được duyệt 90 triệu rồi tăng lên 150 triệu, cấp duyệt mới phải đáp ứng ngưỡng 150 triệu. Không giữ trạng thái “đã đủ duyệt” dựa trên ngưỡng cũ.

### 9.1. Phê duyệt theo nhiều cấp

Nếu lệnh đã được cấp 1 duyệt nhưng chưa cấp 2 duyệt, thay đổi trọng yếu có thể làm mất hiệu lực phê duyệt cấp 1. Nếu chính sách cho phép giữ phê duyệt của cấp 1 đối với một số trường không ảnh hưởng phạm vi, hệ thống phải ghi rõ phê duyệt nào còn hiệu lực và lý do. Không được tự động giữ toàn bộ chỉ vì còn một bước chưa hoàn tất.

### 9.2. Người duyệt thay đổi quyền

Nếu người duyệt bị thu hồi quyền hoặc ủy quyền hết hạn trước khi phê duyệt phiên bản mới, quyền cũ không được dùng. Phải kiểm tra hiệu lực quyền tại thời điểm phê duyệt, không chỉ tại lúc tạo lệnh.

### 9.3. Tách người lập và người duyệt

Với maker-checker, người sửa lệnh có thể là maker mới. Người duyệt phải xem phiên bản mới; không được lấy chữ ký trên phiên bản cũ để coi như đã duyệt thay đổi. Nếu người sửa đồng thời là người có quyền duyệt, vẫn phải tuân thủ nguyên tắc tách biệt nếu chính sách yêu cầu.

## 10. Tác động đến số dư, khoản giữ và hạn mức

Sửa nội dung lệnh không phải lúc nào cũng làm thay đổi số dư sổ cái. Cần phân biệt:

- **Số dư sổ cái:** chỉ thay đổi khi bút toán ghi sổ thực sự phát sinh.
- **Số dư khả dụng:** có thể thay đổi khi ngân hàng tạo, điều chỉnh hoặc giải phóng khoản giữ.
- **Hạn mức đã sử dụng:** có thể bị chiếm dụng khi lệnh được duyệt/giữ hạn mức theo chính sách; phải điều chỉnh theo phiên bản mới.
- **Số tiền đã quyết toán:** không thể sửa bằng cách cập nhật nội dung lệnh.

### 10.1. Ví dụ giữ tiền khi thay đổi số tiền

Tài khoản có 200 triệu VND, khoản giữ khác 20 triệu. Lệnh cũ 80 triệu đã giữ tiền. Khi tăng lên 120 triệu:

| Chỉ tiêu | Trước | Sau |
|---|---:|---:|
| Số dư sổ cái | 200 triệu | 200 triệu |
| Khoản giữ khác | 20 triệu | 20 triệu |
| Khoản giữ lệnh | 80 triệu | 120 triệu |
| Số dư khả dụng | 100 triệu | 60 triệu |
| Hạn mức giao dịch đã dùng | Theo phiên bản 1 | Tính lại theo phiên bản 2 |

Không ghi Nợ sổ cái 40 triệu chỉ vì khoản giữ tăng. Không tạo thêm khoản giữ 120 triệu mà vẫn giữ 80 triệu cũ. Phải có một kết quả thay thế khoản giữ được đối soát.

### 10.2. Khi không đủ số dư

Nếu sau các khoản giữ khác và khoản giữ 80 triệu của lệnh cũ, số dư khả dụng còn lại chỉ là 30 triệu, phần tăng thêm cần giữ là 40 triệu. Ngân hàng thiếu 10 triệu để thay khoản giữ cũ bằng khoản giữ 120 triệu. Lệnh phải ở trạng thái chờ xử lý/không đủ số dư hoặc bị từ chối theo chính sách; không được thực hiện bằng khoản giữ 80 triệu cũ như thể số tiền mới đã được bảo đảm.

### 10.3. Hạn mức theo ngày

Nếu lệnh tăng tiền, tổng hạn mức ngày đã dùng phải được tính lại theo chính sách. Nếu lệnh giảm tiền hoặc bị hủy, phần hạn mức có thể được giải phóng sau khi xác định giao dịch chưa thực hiện và khoản giữ đã được điều chỉnh. Nếu lệnh đã gửi/đã quyết toán, không hoàn lại hạn mức chỉ vì sửa ghi chú hoặc gửi yêu cầu thu hồi.

## 11. Bút toán theo vòng đời lệnh

Ví dụ dưới đây dùng chuyển khoản VND trong cùng ngân hàng. Tài khoản kế toán cụ thể tùy hệ thống và chính sách ngân hàng.

### 11.1. Khi lệnh được duyệt nhưng chưa ghi Nợ

Phê duyệt đơn thuần không tạo bút toán ghi Nợ. Nếu sản phẩm giữ tiền, số dư khả dụng giảm nhưng số dư sổ cái vẫn giữ nguyên. Khoản giữ được theo dõi trong hệ thống quản lý số dư/ngoại bảng theo quy định.

### 11.2. Khi lệnh phiên bản 1 được thực hiện

Lệnh chuyển 80 triệu VND được gửi và ghi Nợ:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Tiền gửi thanh toán khách hàng | 80.000.000 | |
| Tài khoản thanh toán/clearing chuyển đi | | 80.000.000 |

Sau khi ghi Nợ, số dư sổ cái giảm 80 triệu. Nếu lệnh đã được quyết toán thành công, không thể sửa số tiền trên lệnh cũ thành 120 triệu; muốn chuyển thêm 40 triệu phải có lệnh mới được xác nhận và phê duyệt riêng.

### 11.3. Khi thay đổi trước khi thực hiện

Nếu lệnh chưa ghi Nợ, thay đổi từ 80 lên 120 triệu:

- Không ghi bút toán thu/chi 40 triệu chỉ vì sửa.
- Điều chỉnh khoản giữ từ 80 lên 120 triệu theo chính sách.
- Tính lại hạn mức và phê duyệt.
- Chỉ khi phiên bản 2 được thực hiện mới ghi Nợ 120 triệu.

### 11.4. Khi hủy lệnh đã giữ tiền

Nếu lệnh bị hủy trước khi ghi Nợ và ngân hàng xác nhận hủy:

- Giải phóng khoản giữ theo mã lệnh.
- Số dư khả dụng tăng tương ứng.
- Không ghi bút toán đảo tiền nếu chưa có bút toán ghi Nợ.
- Lưu trạng thái hủy và người có thẩm quyền.

Nếu lệnh đã ghi Nợ, hoàn tiền phải là giao dịch hoàn/đảo riêng; không chỉ xóa khoản giữ.

## 12. Lệnh batch và thay đổi một dòng sau phê duyệt

Với file trả lương hoặc thanh toán nhà cung cấp hàng loạt, phê duyệt có thể áp dụng cho toàn bộ file, từng dòng hoặc cả hai cấp. Thay đổi một dòng có thể ảnh hưởng tổng tiền, số người nhận, hạn mức và kết quả kiểm soát của toàn batch.

### 12.1. Phê duyệt toàn batch

Nếu người duyệt chấp thuận tổng file và số lượng dòng, thay đổi bất kỳ trường trọng yếu nào của một dòng phải làm batch được đánh giá lại theo chính sách. Ví dụ đổi tài khoản nhận lương của một nhân viên hoặc tăng số tiền một nhà cung cấp làm nội dung đã duyệt thay đổi.

### 12.2. Phê duyệt theo từng dòng

Nếu từng dòng có phê duyệt riêng, thay đổi một dòng phải làm mất hiệu lực phê duyệt của dòng đó. Các dòng không thay đổi có thể giữ phê duyệt nếu chính sách cho phép và batch không có điều kiện phê duyệt tổng bị ảnh hưởng.

### 12.3. Tổng batch và số dư

Ví dụ file có 100 dòng, tổng 2 tỷ VND. Sau phê duyệt, một dòng tăng 20 triệu:

- Tổng batch mới là 2,02 tỷ VND.
- Phải kiểm tra lại hạn mức tổng batch/ngày.
- Kiểm tra số dư khả dụng tài khoản nguồn.
- Xác định người duyệt có thẩm quyền với tổng mới.
- Lưu phiên bản file mới và danh sách dòng thay đổi.
- Không gửi dòng đã thay đổi bằng phê duyệt cũ nếu chính sách yêu cầu duyệt lại.

Không sửa trực tiếp file gốc đã được ký/duyệt rồi tiếp tục dùng cùng mã checksum hoặc mã phiên bản như chưa thay đổi.

## 13. Lệnh định kỳ và lệnh đặt lịch

Với lệnh định kỳ, cần phân biệt mẫu lệnh và từng lần thực hiện:

- Mẫu định kỳ chứa quy tắc, tài khoản nguồn, người nhận, số tiền hoặc công thức, lịch và thời hạn.
- Mỗi lần thực hiện tạo một lệnh con có ngày, số tiền, trạng thái và phê duyệt theo chính sách.

Thay đổi mẫu sau khi đã duyệt phải xác định có cần phê duyệt lại mẫu hay không và ảnh hưởng đến các lệnh con đã tạo:

- Lệnh con chưa tạo: dùng mẫu mới từ ngày hiệu lực.
- Lệnh con đã tạo nhưng chưa xác nhận: cập nhật theo quy tắc và yêu cầu xác nhận lại nếu nội dung thay đổi.
- Lệnh con đã được duyệt: không tự thay đổi nội dung; phải tạo phiên bản mới hoặc yêu cầu sửa/hủy theo trạng thái.
- Lệnh con đã gửi đi: xử lý thu hồi/sửa đổi riêng nếu kênh cho phép.

Nếu khách hàng đổi số tiền định kỳ từ 10 triệu lên 15 triệu, phê duyệt mẫu mới không tự động thay đổi lệnh con 10 triệu đã được duyệt trước đó.

## 14. Lệnh đã gửi hoặc đã quyết toán: sửa đổi, hủy và thu hồi

Sau khi lệnh đã được gửi vào hệ thống thanh toán, thay đổi nội dung không còn là thao tác sửa hồ sơ thông thường. Ngân hàng phải dùng quy trình sửa đổi, hủy hoặc yêu cầu thu hồi tùy kênh và trạng thái.

### 14.1. Đã gửi nhưng chưa quyết toán

Có thể gửi yêu cầu hủy/sửa nếu kênh hỗ trợ và lệnh chưa ở trạng thái không thể thu hồi. Ngân hàng cần lưu mã yêu cầu gốc, mã yêu cầu sửa/hủy, thời điểm, lý do và phản hồi từ hệ thống thanh toán/ngân hàng nhận.

Không đánh dấu lệnh đã hủy chỉ vì yêu cầu hủy đã được gửi. Chỉ cập nhật khi có kết quả cuối phù hợp.

### 14.2. Đã ghi Có người nhận

Nếu tiền đã ghi Có, ngân hàng không thể sửa đích của giao dịch gốc bằng cách cập nhật dữ liệu. Có thể yêu cầu người nhận/ngân hàng nhận hoàn trả theo quy trình, nhưng kết quả không được bảo đảm. Nếu tiền hoàn về, ghi nhận giao dịch hoàn riêng và liên kết với lệnh gốc.

### 14.3. Thay đổi sau quyết toán

Thay đổi sau quyết toán phải được ghi nhận là giao dịch mới hoặc sự kiện tra soát/hoàn trả. Lịch sử lệnh gốc giữ nguyên nội dung đã thực hiện. Không chỉnh sửa số tiền, người nhận hoặc ngày giá trị trên chứng từ gốc để làm cho dữ liệu trùng với yêu cầu mới.

## 15. Phân biệt retry yêu cầu sửa lệnh với hai lệnh thanh toán độc lập

Khi khách hàng gửi yêu cầu thay đổi lệnh nhưng không nhận được phản hồi, họ có thể gửi lại. Ngân hàng phải phân biệt retry cùng yêu cầu sửa với một yêu cầu mới hoặc một lệnh thanh toán mới.

**Retry cùng yêu cầu sửa:** cùng mã yêu cầu thay đổi gốc, cùng mã lệnh thanh toán, cùng phiên bản nguồn, cùng nội dung thay đổi và cùng chỉ thị đã xác thực. Lần gửi lại phải tra cứu yêu cầu sửa gốc; không tạo thêm phiên bản thay đổi hoặc phê duyệt trùng.

**Hai lệnh thanh toán độc lập:** khách hàng lập hai chỉ thị thanh toán riêng, mỗi lệnh có mã riêng và được xác nhận/phê duyệt độc lập. Cùng một tài khoản nguồn có thể bị trừ hai lần nếu cả hai lệnh hợp lệ, số dư và hạn mức đủ. Không gộp hai lệnh chỉ vì cùng người thụ hưởng và cùng số tiền.

| Dấu hiệu | Retry cùng yêu cầu sửa | Hai lệnh thanh toán độc lập |
|---|---|---|
| Mã yêu cầu gốc | Cùng mã sửa đổi | Hai mã lệnh riêng |
| Lệnh gốc | Cùng mã lệnh và phiên bản nguồn | Hai mã lệnh khác nhau |
| Chỉ thị khách hàng | Một yêu cầu sửa được gửi lại | Hai chỉ thị thanh toán riêng |
| Phiên bản | Một phiên bản mới cho yêu cầu sửa gốc | Mỗi lệnh có vòng đời riêng |
| Phê duyệt | Không tạo phê duyệt trùng | Mỗi lệnh cần phê duyệt theo quyền |
| Tác động số dư | Không tạo thêm lần giữ/ghi Nợ | Mỗi lệnh giữ/ghi Nợ một lần |
| Đối soát | Nối mọi lần gửi về mã yêu cầu sửa | Đối chiếu từng lệnh và bút toán |

Ví dụ lệnh A chuyển 50 triệu VND đã được duyệt. Khách hàng yêu cầu sửa người nhận, gửi yêu cầu sửa R1 nhưng bị timeout. Gửi lại cùng R1 là retry; ngân hàng chỉ tạo một phiên bản mới và một luồng phê duyệt lại. Nếu khách hàng chủ động tạo lệnh B chuyển thêm 50 triệu VND đến cùng người nhận, B là lệnh riêng nếu có xác nhận độc lập và vượt qua kiểm tra số dư/hạn mức.

Không coi hai lần gửi yêu cầu sửa có cùng nội dung là hai yêu cầu độc lập nếu cùng xuất phát từ một chỉ thị gốc. Cũng không coi hai lệnh thanh toán riêng là retry chỉ vì cùng số tiền và cùng người nhận.

## 16. Timeout và giao dịch chưa rõ kết quả

Timeout có thể xảy ra ở bước gửi yêu cầu sửa, vô hiệu phê duyệt cũ, điều chỉnh khoản giữ, phê duyệt mới hoặc gửi lệnh thanh toán. Cần xác định bước nào đã hoàn thành trước khi thử lại.

Thông tin cần tra cứu:

- Mã lệnh gốc và mã phiên bản.
- Mã yêu cầu sửa và phiên bản nguồn/đích.
- Các trường thay đổi và lý do.
- Bản ghi phê duyệt theo từng phiên bản.
- Trạng thái vô hiệu phê duyệt cũ.
- Số dư sổ cái, số dư khả dụng và khoản giữ theo mã lệnh.
- Hạn mức đã sử dụng trước/sau thay đổi.
- Mã thanh toán/clearing/settlement nếu lệnh đã gửi.
- Bút toán Nợ/Có, trạng thái hoàn/đảo và ngày giá trị.

### 16.1. Các trạng thái yêu cầu sửa

| Trạng thái | Ý nghĩa | Xử lý |
|---|---|---|
| Đã tạo yêu cầu sửa | Nhận chỉ thị thay đổi | Kiểm tra quyền và lệnh gốc |
| Chờ xác minh | Thay đổi cần kiểm tra bổ sung | Chưa áp dụng phiên bản mới |
| Chờ duyệt | Phiên bản mới được lập | Phê duyệt theo ma trận |
| Đã duyệt phiên bản mới | Đủ phê duyệt | Chờ thực hiện |
| Từ chối thay đổi | Không chấp thuận nội dung mới | Giữ trạng thái lệnh cũ nếu còn hiệu lực và chưa thực hiện |
| Đã hủy yêu cầu sửa | Khách hàng/đơn vị hủy trước khi có hiệu lực | Ghi lịch sử và xử lý khoản giữ |
| Đang tra soát | Không rõ thay đổi/ thanh toán đã áp dụng chưa | Tra cứu mã gốc, không gửi lại lệnh mới |
| Đã áp dụng | Phiên bản mới được dùng theo quy tắc | Theo dõi thực hiện |

### 16.2. Nguyên tắc xử lý timeout

- Nếu yêu cầu sửa đã tạo phiên bản mới nhưng phản hồi timeout, tra cứu mã yêu cầu trước khi tạo phiên bản khác.
- Nếu phê duyệt cũ đã bị vô hiệu, không khôi phục chỉ vì giao diện chưa cập nhật.
- Nếu khoản giữ đã điều chỉnh, đối chiếu số dư khả dụng trước khi gửi lại.
- Nếu lệnh thanh toán đã được gửi, tra cứu trạng thái kênh trước khi yêu cầu gửi lại.
- Nếu lệnh đã ghi Nợ nhưng chưa có kết quả, không tạo lệnh mới để thay thế khi chưa có kết luận.

## 17. Ngoại lệ nghiệp vụ

| Ngoại lệ | Rủi ro | Cách xử lý |
|---|---|---|
| Tăng số tiền sau khi duyệt | Vượt hạn mức/phê duyệt cũ | Tạo phiên bản mới, tính lại số dư/hạn mức và duyệt lại |
| Giảm số tiền sau khi duyệt | Phê duyệt không còn khớp nội dung | Áp dụng quy tắc giữ/hủy phê duyệt và điều chỉnh khoản giữ |
| Đổi người thụ hưởng | Tiền đến sai chủ thể | Xác minh người nhận mới và yêu cầu phê duyệt lại |
| Đổi tài khoản nguồn | Ghi Nợ sai pháp nhân hoặc sai quyền | Kiểm tra chủ tài khoản, quyền, số dư và hạn mức |
| Đổi đồng tiền | Thiếu FX, sai tỷ giá/phí | Lấy báo giá mới, kiểm tra ngoại hối và phê duyệt lại |
| Đổi ngày giá trị | Sai lãi, tỷ giá, giờ cắt | Tính lại ngày/chi phí và phê duyệt nếu trọng yếu |
| Sửa nội dung thanh toán | Sai tham chiếu/tuân thủ | Phân loại nội dung; chạy lại kiểm tra nếu có ảnh hưởng |
| Đổi ngân hàng trung gian | Đổi tuyến và rủi ro | Xác minh tuyến, phí, quốc gia và kiểm soát hạn chế |
| Sửa khi batch đã duyệt | Tổng batch và số dòng không khớp | Tạo phiên bản file/batch mới và duyệt theo quy tắc |
| Người duyệt hết quyền | Phê duyệt không hợp lệ | Kiểm tra quyền tại thời điểm duyệt phiên bản mới |
| Lệnh đã gửi nhưng hồ sơ bị sửa | Đích thực tế khác hồ sơ hiển thị | Giữ snapshot lệnh, tra soát/hủy riêng |
| Khoản giữ cũ chưa giải phóng | Giữ tiền trùng | Đối chiếu hold theo mã lệnh trước khi tạo hold mới |
| Hai người sửa đồng thời | Ghi đè nội dung hoặc dùng phê duyệt cũ | Kiểm tra phiên bản nguồn, từ chối cập nhật trên phiên bản đã thay đổi |
| Timeout khi sửa | Tạo phiên bản hoặc phê duyệt trùng | Tra cứu mã yêu cầu sửa gốc trước khi retry |
| Hai lệnh riêng cùng tài khoản | Bị gộp nhầm hoặc trừ vượt | Xác minh hai chỉ thị, kiểm tra số dư/hạn mức từng lệnh |
| Lệnh đã quyết toán | Sửa sai lịch sử | Dùng quy trình hoàn trả/tra soát riêng |

## 18. Đối soát sau khi thay đổi lệnh

Đối soát cần chứng minh phiên bản đã thực hiện đúng là phiên bản được phê duyệt cuối cùng.

### 18.1. Đối soát nội dung và phê duyệt

- Mã lệnh và số phiên bản.
- Nội dung trước/sau thay đổi.
- Người yêu cầu, lý do và thời điểm.
- Trường được phân loại trọng yếu/không trọng yếu.
- Người duyệt, vai trò, hạn mức và thời điểm.
- Phê duyệt nào được giữ, phê duyệt nào bị vô hiệu.
- Kết quả kiểm tra số dư, hạn mức, người nhận và tuân thủ.

### 18.2. Đối soát khoản giữ và số dư

- Số dư sổ cái và khả dụng trước/sau.
- Khoản giữ của phiên bản cũ.
- Khoản giữ của phiên bản mới.
- Kết quả giải phóng/thay thế khoản giữ.
- Hạn mức đã dùng và phần được giải phóng.
- Bút toán Nợ/Có nếu giao dịch đã thực hiện.

### 18.3. Đối soát thanh toán

- Mã lệnh thanh toán và mã tham chiếu kênh.
- Tài khoản nguồn, người nhận và số tiền đã gửi.
- Ngày giá trị, đồng tiền và phí.
- Trạng thái ngân hàng nhận/clearing/settlement.
- Giao dịch hoàn/đảo/thu hồi nếu có.
- Số tiền cuối cùng ghi Nợ và số tiền người nhận nhận được.

### 18.4. Ví dụ đối soát thay đổi số tiền

Lệnh phiên bản 1 là 80 triệu VND, đã được duyệt. Phiên bản 2 tăng lên 120 triệu VND và được duyệt lại. Báo cáo phải chứng minh:

- Phiên bản 1 không được gửi thực hiện sau khi phiên bản 2 có hiệu lực.
- Phê duyệt phiên bản 1 đã được đánh dấu không còn dùng cho giao dịch.
- Khoản giữ 80 triệu được thay bằng 120 triệu, không tồn tại đồng thời hai khoản giữ.
- Hạn mức được tính theo 120 triệu.
- Khi thực hiện, tài khoản nguồn chỉ ghi Nợ 120 triệu một lần.
- Nếu phiên bản 2 thất bại trước khi ghi Nợ, khoản giữ được giải phóng theo kết quả.

Nếu sao kê thể hiện ghi Nợ 80 triệu và sau đó 120 triệu cho cùng một chỉ thị, phải tra soát ngay để xác định có hai lần thực hiện hay một giao dịch đã được hoàn/đảo.

## 19. Yêu cầu khi tải cao

Trong giờ cao điểm, doanh nghiệp có thể sửa hàng nghìn lệnh đã lập hoặc đã duyệt, đặc biệt với file payroll và thanh toán nhà cung cấp. Việc thay đổi phải giữ đúng phiên bản, quyền phê duyệt, số dư và hạn mức.

- **Độ trễ đánh giá thay đổi:** đo thời gian phân loại trường thay đổi, tính lại phí/tỷ giá, số dư và hạn mức; theo dõi SLA, p95/p99.
- **Độ trễ vô hiệu phê duyệt:** sau khi thay đổi trọng yếu được chấp nhận, phê duyệt cũ phải bị chặn trước khi lệnh được thực hiện; không có cửa sổ dùng nhầm phiên bản.
- **Tính đúng số dư:** khoản giữ cũ được thay thế/điều chỉnh một lần; không giữ cả phiên bản cũ và mới cho cùng một chỉ thị.
- **Tính đúng hạn mức:** lệnh mới được tính theo tổng tiền và ma trận mới nhất; không dùng hạn mức của phiên bản cũ.
- **Xử lý đồng thời:** hai người sửa cùng lệnh phải phát hiện phiên bản nguồn đã thay đổi; không cho cả hai phiên bản cùng được phê duyệt/thực hiện.
- **Retry an toàn:** cùng mã yêu cầu sửa không tạo thêm phiên bản hoặc khoản giữ; cùng mã lệnh thanh toán không ghi Nợ lần hai.
- **Hai lệnh độc lập:** hai chỉ thị riêng phải được kiểm tra số dư khả dụng sau khi tính các khoản giữ và lệnh đã chấp nhận trước đó.
- **Kết quả chưa rõ:** tra cứu trạng thái yêu cầu sửa, phê duyệt, khoản giữ, clearing và bút toán trước khi thử lại.
- **Batch:** thay đổi một dòng phải tính lại tổng batch, hạn mức và phê duyệt theo phạm vi toàn file/từng dòng.
- **Đối soát:** tự phát hiện lệnh đã gửi bằng phiên bản không còn hiệu lực, khoản giữ trùng hoặc giao dịch ghi Nợ không khớp phiên bản được duyệt.

SLA cần tách thời gian lưu phiên bản mới, tính lại số dư/hạn mức, vô hiệu phê duyệt cũ, hoàn tất phê duyệt mới, ghi Nợ và xác nhận kết quả thanh toán. Phản hồi đã nhận yêu cầu sửa không chứng minh lệnh đã được thay đổi thành công.

## 20. Tiêu chí nghiệm thu nghiệp vụ

Chức năng thay đổi nội dung lệnh sau khi đã có người phê duyệt được nghiệm thu khi đáp ứng:

1. **Lưu phiên bản:** mỗi lần thay đổi có số phiên bản, thời điểm, người yêu cầu và lý do.
2. **Giữ lịch sử:** phiên bản cũ và phê duyệt cũ không bị ghi đè hoặc xóa.
3. **Phê duyệt đúng phiên bản:** mỗi quyết định phê duyệt tham chiếu rõ mã lệnh và phiên bản.
4. **Phân loại thay đổi:** xác định trường trọng yếu/không trọng yếu theo chính sách được cấu hình.
5. **Đổi người nhận:** thay đổi tên/tài khoản/ngân hàng nhận được xác minh và phê duyệt lại phù hợp.
6. **Đổi tài khoản nguồn:** kiểm tra chủ tài khoản, quyền, số dư và hạn mức mới.
7. **Đổi số tiền:** tính lại phí, số dư khả dụng, khoản giữ và hạn mức.
8. **Đổi đồng tiền/ngày giá trị:** tính lại FX, phí, ngày giá trị và kiểm soát liên quan.
9. **Đổi nội dung/tuyến:** chạy lại kiểm tra nếu nội dung hoặc tuyến ảnh hưởng tuân thủ và định tuyến.
10. **Vô hiệu phê duyệt cũ:** thay đổi trọng yếu không thể thực hiện bằng phê duyệt của phiên bản trước.
11. **Giữ phê duyệt có điều kiện:** nếu chính sách cho giữ một số phê duyệt, hệ thống lưu rõ phạm vi và lý do.
12. **Đúng thẩm quyền:** phiên bản mới được duyệt theo ma trận và quyền có hiệu lực tại thời điểm duyệt.
13. **Maker-checker:** người sửa không tự duyệt nếu quy định yêu cầu tách biệt.
14. **Không giữ tiền trùng:** khoản giữ cũ được giải phóng/thay thế và số dư khả dụng được cập nhật đúng.
15. **Không ghi Nợ khi chỉ sửa:** sửa lệnh hoặc phê duyệt lại không tự tạo bút toán thanh toán.
16. **Batch đúng:** thay đổi dòng làm cập nhật tổng batch và phạm vi phê duyệt tương ứng.
17. **Lệnh định kỳ đúng:** mẫu mới không tự sửa lệnh con đã duyệt hoặc đã gửi.
18. **Lệnh đã gửi:** thay đổi dùng quy trình sửa/hủy/thu hồi riêng; không sửa trực tiếp nội dung gốc.
19. **Retry yêu cầu sửa:** cùng mã yêu cầu sửa chỉ tạo một phiên bản mới và một luồng phê duyệt.
20. **Hai lệnh độc lập:** hai chỉ thị riêng có thể cùng trừ tài khoản nếu đủ số dư/hạn mức; từng lệnh có phê duyệt và bút toán riêng.
21. **Timeout:** tra cứu mã lệnh, phiên bản, yêu cầu sửa, khoản giữ, clearing và bút toán trước khi gửi lại.
22. **Đối soát:** nội dung thực hiện, phê duyệt, khoản giữ, hạn mức, bút toán và kết quả thanh toán khớp.
23. **SLA tải cao:** đo p95/p99 cho đánh giá thay đổi, tính lại hạn mức/số dư, vô hiệu phê duyệt và ghi sổ.
24. **Lịch sử kiểm toán:** truy được người sửa, người duyệt, trường thay đổi, phiên bản được thực hiện và kết quả cuối.

## 21. Bài tập tự kiểm tra

Các tình huống dưới đây độc lập; không cộng dồn dữ kiện giữa các câu:

1. Lệnh chuyển 80 triệu VND đã được hai cấp duyệt. Khách hàng yêu cầu tăng lên 120 triệu trước khi gửi đi. Xác định phê duyệt nào cần làm lại, hạn mức nào cần kiểm tra và cách xử lý khoản giữ.
2. Lệnh đã được duyệt với người thụ hưởng A. Khách hàng đổi số tài khoản sang người nhận B nhưng giữ nguyên số tiền. Nêu kiểm soát và trạng thái cần có trước khi gửi.
3. Tài khoản nguồn có 200 triệu, khoản giữ khác 20 triệu, lệnh cũ đang giữ 80 triệu. Khách hàng tăng lệnh lên 120 triệu. Tính số dư khả dụng sau khi thay khoản giữ đúng cách.
4. File trả lương 100 dòng, tổng 2 tỷ đã được duyệt; một dòng tăng 20 triệu. Xác định tác động lên tổng batch và phạm vi phê duyệt.
5. Một yêu cầu sửa đã timeout sau khi gửi, khách hàng gửi lại cùng mã. Nêu cách tra cứu để không tạo hai phiên bản và hai lần phê duyệt.
6. Một lệnh 50 triệu đã được duyệt; khách hàng chủ động lập thêm một lệnh 50 triệu đến cùng người nhận. Phân biệt hai lệnh hợp lệ với retry và nêu kiểm tra số dư/hạn mức.

Khi giải, cần nêu mã lệnh, phiên bản trước/sau, trường thay đổi, phê duyệt còn hiệu lực/bị vô hiệu, số dư sổ cái/khả dụng, khoản giữ, hạn mức, trạng thái thanh toán, bút toán và mã đối soát. Không dùng phê duyệt cũ cho nội dung mới nếu thay đổi nằm ngoài phạm vi được duyệt.

## 22. Kết luận

Phê duyệt giao dịch phải gắn với đúng phiên bản nội dung. Thay đổi người nhận, tài khoản nguồn, số tiền, đồng tiền, ngày giá trị, phí hoặc tuyến thanh toán có thể làm thay đổi rủi ro và nghĩa vụ nên phải được kiểm tra/phê duyệt lại theo ma trận. Mọi phiên bản cần giữ lịch sử; khoản giữ và hạn mức phải được điều chỉnh nhất quán, không tạo bút toán thanh toán chỉ vì sửa lệnh.

Khi lệnh đã gửi hoặc đã quyết toán, ngân hàng dùng quy trình sửa đổi, hủy, thu hồi hoặc hoàn trả riêng; không sửa nội dung lịch sử. Khi retry, hai lệnh độc lập hoặc timeout, phải tra cứu mã yêu cầu gốc, phiên bản, phê duyệt, khoản giữ, sao kê, clearing và bút toán trước khi gửi lại để bảo đảm đúng người nhận, đúng số tiền và không ghi Nợ hai lần.
