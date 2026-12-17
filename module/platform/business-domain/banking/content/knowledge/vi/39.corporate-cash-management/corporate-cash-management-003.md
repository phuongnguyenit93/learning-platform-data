# Tài khoản định danh phục vụ phân bổ khoản thu

Tài khoản định danh (Virtual Account - VA) là số tài khoản hoặc mã nhận diện thanh toán do ngân hàng cấp để nhận biết khách hàng, hợp đồng, hóa đơn, đơn hàng hoặc mục đích thu tiền của doanh nghiệp. Khi người trả tiền chuyển khoản đến VA, ngân hàng dùng thông tin định danh để định tuyến khoản tiền vào tài khoản thanh toán/tài khoản tổng của doanh nghiệp và gắn khoản thu với đối tượng phải thu tương ứng.

VA giúp doanh nghiệp đối chiếu khoản phải thu tự động hơn, đặc biệt khi một tài khoản ngân hàng nhận tiền từ nhiều khách hàng và nhiều hóa đơn. Mỗi VA có thể được cấp cố định cho một khách hàng hoặc tạo riêng cho từng hóa đơn/đơn hàng. Nhiều VA có thể cùng ánh xạ về một tài khoản nhận tiền của doanh nghiệp; VA vì vậy không mặc nhiên là một tài khoản tiền gửi độc lập có quyền rút tiền riêng.

Trong phân tích nghiệp vụ phải xác định rõ mô hình VA mà ngân hàng cung cấp. Có mô hình VA chỉ là bí danh định tuyến và khóa phân bổ; tiền được ghi Có vào tài khoản tổng của doanh nghiệp, còn số tiền theo VA là dữ liệu sổ phụ phục vụ đối soát. Có mô hình sản phẩm duy trì sổ phụ/tiểu khoản ảo với số dư được theo dõi riêng. Dù mô hình nào, phải xác định chủ thể có quyền đối với tiền, tài khoản tiền gửi thực nhận, cách tính số dư và liệu số dư VA có phải một nghĩa vụ tiền gửi độc lập hay chỉ là số liệu phân bổ công nợ.

Bài này tập trung vào cấp phát, ánh xạ, nhận tiền, phân bổ khoản thu, biến động số dư, ngoại lệ, hoàn trả, quyền phê duyệt và đối soát tài khoản định danh trong quản lý dòng tiền doanh nghiệp. Cần phân biệt một thông điệp chuyển tiền bị gửi lại với hai lệnh chuyển tiền hợp lệ độc lập cùng trừ tiền từ một tài khoản người trả. Khi tải cao, yêu cầu độ trễ, tính đúng của số dư tài khoản tổng và số phân bổ theo VA, đồng thời phải truy vết được khoản tiền chưa rõ kết quả.

Các mã VA, số tài khoản, phí, giới hạn và thời gian trong ví dụ là giả định. Quy tắc thực tế phụ thuộc hợp đồng dịch vụ ngân hàng, cấu hình sản phẩm, thỏa thuận với doanh nghiệp, quy định thanh toán và sơ đồ kế toán của ngân hàng.

## 1. Mục đích và bản chất của tài khoản định danh

### 1.1. Vấn đề doanh nghiệp cần giải quyết

Một doanh nghiệp có thể nhận hàng nghìn khoản chuyển tiền mỗi ngày vào một tài khoản ngân hàng. Nội dung chuyển khoản do người trả tự nhập thường thiếu hoặc sai mã hóa đơn, viết tắt tên khách hàng, nhập sai số hợp đồng hoặc không ghi mục đích thanh toán. Bộ phận kế toán phải tra cứu thủ công sao kê, hóa đơn và công nợ để xác định tiền thuộc về ai.

VA tạo một mã nhận diện duy nhất hoặc có quy tắc cho từng đối tượng thu. Khi người trả dùng đúng VA, ngân hàng có thể cung cấp dữ liệu nhận diện kèm giao dịch, giúp doanh nghiệp:
- Nhận biết khoản tiền thuộc khách hàng hoặc hóa đơn nào.
- Phân bổ tiền vào đúng khoản phải thu.
- Giảm tra cứu thủ công nội dung chuyển khoản.
- Phát hiện khoản thu thiếu, thừa hoặc đến sai thời hạn.
- Đối chiếu tiền thực nhận với công nợ phải thu.
- Theo dõi dòng tiền theo chi nhánh, cửa hàng, hợp đồng hoặc kênh bán hàng.
- Tự động thông báo kết quả thu tiền cho hệ thống kế toán/ERP.

### 1.2. VA là định danh nhận tiền, không mặc nhiên là tài khoản tiền gửi riêng

Trong mô hình bí danh, VA không có số dư pháp lý độc lập và không có chủ tài khoản tiền gửi riêng. VA chỉ ánh xạ về tài khoản tổng của doanh nghiệp. Ngân hàng nhận tiền và ghi Có tài khoản tổng; dữ liệu VA cho biết khoản tiền gắn với khách hàng/hóa đơn nào.

Ví dụ Công ty Nam Phương có tài khoản tổng 001-889900. Ngân hàng cấp VA NP-INV-042 cho hóa đơn 42. Người mua chuyển 48 triệu VND vào VA này. Tiền được ghi Có tài khoản tổng của Nam Phương; hệ thống phân bổ 48 triệu vào công nợ hóa đơn 42. Không được cộng 48 triệu ở tài khoản tổng và thêm 48 triệu ở VA như hai khoản tiền gửi độc lập.

Một số ngân hàng cung cấp sổ phụ theo VA để doanh nghiệp xem số tiền đã thu theo từng định danh. Số dư sổ phụ này có thể là số tiền đã được phân bổ theo VA, số tiền đang chờ đối chiếu hoặc số liệu quản trị công nợ. Cần đọc đúng hợp đồng và mô tả sản phẩm để xác định bản chất.

### 1.3. Mục tiêu nghiệp vụ của ngân hàng

Ngân hàng cần:
- Cấp VA không trùng trong phạm vi quản lý.
- Liên kết VA với đúng tài khoản tổng và đúng doanh nghiệp.
- Định tuyến tiền vào tài khoản nhận theo cấu hình có hiệu lực.
- Trả dữ liệu giao dịch kèm VA cho doanh nghiệp.
- Không ghi Có tài khoản tổng hai lần do retry.
- Không bỏ sót hai khoản chuyển độc lập chỉ vì cùng số tiền hoặc nội dung.
- Hỗ trợ khoản thu không xác định, sai số tiền, quá hạn và hoàn trả.
- Đối soát được dòng tiền, bút toán và dữ liệu phân bổ.

## 2. Các mô hình tài khoản định danh

### 2.1. VA tĩnh theo khách hàng

Mỗi khách hàng hoặc đối tác thanh toán được gán một VA ổn định. Ví dụ:
- VA-CUS-000101 ánh xạ đến khách hàng Đại lý A.
- VA-CUS-000102 ánh xạ đến khách hàng Đại lý B.
- VA-CUS-000103 ánh xạ đến khách hàng Đại lý C.

Khi nhận tiền vào VA, doanh nghiệp xác định được khách hàng trả tiền. Tuy nhiên, nếu một khách hàng có nhiều hóa đơn, VA tĩnh chưa đủ để xác định khoản tiền dùng thanh toán hóa đơn nào. Doanh nghiệp có thể cần thêm mã hóa đơn trong nội dung chuyển tiền hoặc quy tắc tự phân bổ đã thỏa thuận.

### 2.2. VA động theo hóa đơn hoặc đơn hàng

Mỗi hóa đơn, đơn hàng hoặc yêu cầu thu được cấp một VA riêng, thường có thời hạn hiệu lực và số tiền kỳ vọng. Ví dụ:
- VA-INV-2026-042 gắn hóa đơn INV-042.
- VA-INV-2026-043 gắn hóa đơn INV-043.

Khi tiền vào VA, doanh nghiệp có thể tự động đối chiếu với hóa đơn tương ứng. VA động hữu ích khi cần kiểm soát số tiền, hạn thanh toán, chi nhánh và trạng thái đơn hàng. Cần xử lý trường hợp khách hàng chuyển sau ngày hết hiệu lực hoặc chuyển thiếu/thừa.

### 2.3. Một VA cho một khách hàng, nhiều VA cùng một tài khoản tổng

Đây là mô hình phổ biến khi doanh nghiệp dùng một tài khoản nhận tiền nhưng muốn phân biệt nhiều người trả hoặc nhiều hóa đơn. Nhiều VA có thể cùng ánh xạ đến một tài khoản tổng, nhưng mỗi VA có khóa phân bổ riêng.

Không được suy luận rằng VA có cùng tài khoản tổng thì có thể dùng thay thế cho nhau. Một khoản chuyển vào VA của khách hàng A không tự động được ghi nhận là thanh toán công nợ của khách hàng B.

### 2.4. Một khách hàng có nhiều VA

Một khách hàng có thể được cấp:
- Một VA cho từng hóa đơn.
- Một VA cho từng cửa hàng/chi nhánh.
- Một VA cho từng hợp đồng.
- Một VA theo từng đồng tiền hoặc loại sản phẩm thu.
- Một VA tĩnh chung và nhiều VA động cho các khoản phải thu đặc biệt.

Cần lưu rõ phạm vi định danh, thời hạn, trạng thái và quy tắc phân bổ của từng VA.

### 2.5. VA theo cấu trúc mã định danh

VA có thể được tạo từ một dãy số hoặc chuỗi ký tự theo cấu trúc do ngân hàng quy định. Thành phần có thể biểu diễn mã doanh nghiệp, mã khách hàng, mã hóa đơn hoặc chữ số kiểm tra. Không nên nhúng thông tin nhạy cảm trực tiếp vào số VA nếu không cần thiết. Việc tạo mã phải đảm bảo không trùng, không tái sử dụng sai thời hạn và có thể tra cứu ngược về bản ghi cấu hình.

### 2.6. VA gắn với tài khoản tổng và đồng tiền

Một VA cần xác định rõ:
- Tài khoản tổng nhận tiền.
- Chủ tài khoản doanh nghiệp.
- Đồng tiền được phép nhận.
- Kênh thanh toán.
- Ngân hàng/chi nhánh hoặc mạng thanh toán.
- Quy tắc phí.
- Trạng thái VA.
- Ngày bắt đầu và hết hiệu lực.
- Phiên bản ánh xạ.

Không dùng một VA VND cho khoản thu USD nếu sản phẩm không hỗ trợ quy đổi hoặc định tuyến ngoại tệ. Nếu có quy đổi, phải xác định tỷ giá, thời điểm chốt, phí và số tiền ròng.

## 3. Dữ liệu và hồ sơ quản lý VA

### 3.1. Hồ sơ doanh nghiệp

Hồ sơ doanh nghiệp cần có:
- Corporate Customer ID.
- Tên pháp lý và mã số doanh nghiệp.
- Tài khoản tổng nhận tiền.
- Đồng tiền và trạng thái tài khoản.
- Hợp đồng dịch vụ VA.
- Người đại diện và người được ủy quyền.
- Danh sách người dùng được cấp quyền quản lý VA.
- Biểu phí và hạn mức dịch vụ.
- Ngày hiệu lực và điều kiện chấm dứt dịch vụ.

### 3.2. Hồ sơ từng VA

Mỗi VA cần có tối thiểu:
- Virtual Account ID hoặc mã VA.
- Số VA được người trả dùng để chuyển tiền.
- Corporate Customer ID.
- Tài khoản tổng nhận tiền.
- Mã khách hàng/hóa đơn/hợp đồng/đơn hàng được ánh xạ.
- Đồng tiền.
- Số tiền kỳ vọng hoặc quy tắc cho phép linh hoạt.
- Ngày hiệu lực và ngày hết hạn.
- Trạng thái ACTIVE, SUSPENDED, EXPIRED hoặc CLOSED.
- Phiên bản ánh xạ và thời điểm cập nhật.
- Kênh nhận tiền.
- Giới hạn giao dịch nếu có.
- Người tạo, người kiểm tra và người phê duyệt.

### 3.3. Hồ sơ khoản phải thu

Doanh nghiệp hoặc hệ thống ngân hàng được tích hợp có thể lưu:
- Invoice ID.
- Customer ID.
- Số hóa đơn và hợp đồng.
- Số tiền phải thu.
- Đồng tiền.
- Ngày phát hành và hạn thanh toán.
- Số đã thu.
- Số còn phải thu.
- Trạng thái OPEN, PARTIALLY_PAID, PAID, OVERPAID, DISPUTED hoặc CANCELLED.
- Quy tắc phân bổ khoản thu.

Không dùng số tiền kỳ vọng của VA thay thế số tiền công nợ hiện tại nếu hóa đơn đã được điều chỉnh, giảm giá hoặc có khoản thanh toán khác.

### 3.4. Hồ sơ giao dịch nhận tiền

Mỗi giao dịch nhận tiền cần lưu:
- Payment Transaction ID của ngân hàng/nguồn gửi nếu có.
- Mã tham chiếu thanh toán.
- VA nhận tiền.
- Tài khoản tổng.
- Tài khoản người trả và tên người trả nếu dữ liệu được cung cấp.
- Ngân hàng gửi và kênh thanh toán.
- Số tiền, đồng tiền, phí và số tiền ròng.
- Thời điểm nhận thông điệp, ngày giá trị và ngày ghi sổ.
- Trạng thái thanh toán/clearing.
- Journal ID.
- Số attempt và liên kết retry.
- Kết quả phân bổ công nợ.
- Trạng thái thông báo doanh nghiệp.

### 3.5. Không dùng một trường làm tất cả định danh

Cần phân biệt:
- VA: định danh tài khoản nhận tiền.
- Payment Transaction ID: định danh giao dịch thanh toán thực tế.
- Message ID: định danh thông điệp truyền nhận.
- End-to-End Reference: tham chiếu xuyên suốt từ bên khởi tạo đến bên nhận nếu có.
- Invoice ID: định danh hóa đơn.
- Customer ID: định danh khách hàng.
- Journal ID: định danh bút toán.

Một Message ID mới có thể mang lại cùng Payment Transaction ID do gửi lại thông điệp. Ngược lại, hai Payment Transaction ID khác nhau có thể cùng dùng một VA và cùng thanh toán một hóa đơn. Không dùng riêng nội dung chuyển khoản hoặc số tiền làm khóa chống trùng.

## 4. Cấp phát và quản lý vòng đời VA

### 4.1. Điều kiện cấp phát

Trước khi cấp VA, ngân hàng xác minh:
- Doanh nghiệp có tài khoản tổng hợp lệ.
- Hợp đồng dịch vụ VA còn hiệu lực.
- Người yêu cầu có quyền tạo VA.
- Mục đích thu tiền và đối tượng được ánh xạ rõ.
- Đồng tiền và kênh nhận phù hợp.
- VA chưa được cấp cho đối tượng khác trong phạm vi duy nhất.
- Không vi phạm hạn mức số lượng hoặc điều kiện sản phẩm.

### 4.2. Tạo VA

Quy trình tạo:
1. Nhận yêu cầu tạo VA từ người dùng doanh nghiệp hoặc kênh tích hợp.
2. Xác thực doanh nghiệp và người yêu cầu.
3. Kiểm tra tài khoản tổng và trạng thái dịch vụ.
4. Xác định loại VA tĩnh/động và đối tượng ánh xạ.
5. Kiểm tra mã VA và phạm vi không trùng.
6. Xác định đồng tiền, số tiền kỳ vọng và thời hạn.
7. Ghi nhận phiên bản cấu hình.
8. Phê duyệt nếu thuộc trường hợp cần maker-checker.
9. Kích hoạt VA và trả kết quả cho doanh nghiệp.

### 4.3. Thay đổi ánh xạ

Thay đổi VA từ hóa đơn này sang hóa đơn khác hoặc chuyển từ tài khoản tổng này sang tài khoản tổng khác có thể làm khoản tiền đang trên đường chuyển bị phân bổ sai. Cần:
- Lưu ánh xạ cũ và mới.
- Ngày giờ hiệu lực.
- Người yêu cầu và người phê duyệt.
- Danh sách giao dịch đã nhận nhưng chưa phân bổ.
- Quy tắc áp dụng cho thông điệp đến muộn.
- Xác nhận doanh nghiệp đã đồng bộ cấu hình.

Không sửa đè lịch sử giao dịch đã ghi nhận. Giao dịch phải lưu phiên bản ánh xạ được dùng tại thời điểm xử lý.

### 4.4. Tạm khóa, hết hạn và đóng VA

- SUSPENDED: tạm ngừng nhận hoặc xử lý theo chính sách; khoản tiền đến trong thời gian khóa phải có quy tắc rõ.
- EXPIRED: hết thời hạn nhận tiền theo cấu hình; khoản tiền đến muộn được đưa vào chờ xử lý, trả lại hoặc xử lý theo thỏa thuận.
- CLOSED: chấm dứt định danh; không tái sử dụng ngay cho khách hàng/hóa đơn khác nếu còn giao dịch đang đi trên đường hoặc thời hạn tra soát.

Không tái sử dụng VA cũ cho hóa đơn mới khi khoản chuyển tiền cũ có thể đến muộn. Nếu phải tái sử dụng, cần quy tắc cách ly thời gian, mã phiên bản hoặc định danh bổ sung để tránh phân bổ nhầm.

### 4.5. Xử lý lô VA

Doanh nghiệp có thể yêu cầu tạo hàng trăm hoặc hàng nghìn VA theo file/API. Cần kiểm tra:
- Số dòng hợp lệ.
- Mã trùng trong lô và với dữ liệu đang hoạt động.
- Tài khoản tổng và đồng tiền.
- Ngày hiệu lực.
- Đối tượng ánh xạ.
- Quyền người gửi lô.
- Kết quả từng dòng và tổng kết lô.

Một lô có lỗi một số dòng không nên được báo thành công toàn bộ nếu chỉ một phần được tạo. Trả trạng thái từng VA và mã lỗi để doanh nghiệp đối chiếu.

## 5. Luồng nhận tiền và phân bổ khoản thu

### 5.1. Tiếp nhận giao dịch

Khi có tiền chuyển đến, ngân hàng nhận dữ liệu thanh toán từ hệ thống thanh toán hoặc nội bộ. Xác định tài khoản/VA đích, số tiền, đồng tiền, tài khoản người trả, mã tham chiếu và trạng thái quyết toán.

Thông điệp báo đã gửi hoặc đã khởi tạo không đồng nghĩa tiền đã được nhận. Chỉ ghi nhận tiền theo trạng thái có hiệu lực của kênh và quy tắc ngày giá trị.

### 5.2. Tra cứu VA

Ngân hàng tra cứu VA và kiểm tra:
- VA có tồn tại không.
- Trạng thái tại thời điểm giao dịch.
- Tài khoản tổng ánh xạ.
- Đồng tiền được phép.
- Hạn mức và số tiền kỳ vọng.
- Thời hạn hiệu lực.
- Phiên bản ánh xạ.
- Điều kiện đặc biệt như chỉ nhận từ một nhóm người trả.

Nếu VA không tồn tại hoặc không hoạt động, xử lý theo quy tắc tài khoản nhận sai/không hợp lệ. Không tự chuyển tiền sang một VA gần giống.

### 5.3. Ghi nhận tiền vào tài khoản tổng

Sau khi giao dịch hợp lệ và tiền có hiệu lực, ngân hàng ghi Có tài khoản tổng của doanh nghiệp theo sơ đồ kế toán. Đồng thời lưu VA để phân bổ giao dịch vào sổ phụ tương ứng.

Trong mô hình VA bí danh, việc ghi Có tài khoản tổng là ghi nhận nghĩa vụ tiền gửi của ngân hàng đối với doanh nghiệp. Dữ liệu phân bổ VA là thông tin quản trị khoản phải thu. Nếu hệ thống có sổ phụ VA, phải bảo đảm tổng các khoản đã phân bổ, chưa phân bổ và điều chỉnh khớp với tiền thực nhận, không tạo thêm một khoản tiền gửi thứ hai.

### 5.4. Phân bổ khoản thu vào hóa đơn

Quy tắc có thể là:
- VA tĩnh ánh xạ Customer ID; doanh nghiệp tự phân bổ hóa đơn.
- VA động ánh xạ trực tiếp Invoice ID; ngân hàng gửi dữ liệu đối chiếu cho doanh nghiệp.
- Một VA ánh xạ nhiều hóa đơn theo thứ tự ưu tiên đã thỏa thuận.
- Một khoản tiền được chia cho nhiều hóa đơn nếu doanh nghiệp cung cấp chỉ thị phân bổ hợp lệ.
- Nhiều khoản tiền được cộng dồn cho một hóa đơn.

Không tự chọn hóa đơn có số dư lớn nhất hoặc gần đến hạn nhất nếu quy tắc phân bổ không cho phép.

### 5.5. Thông báo kết quả

Thông báo cho doanh nghiệp có thể gồm:
- Payment Transaction ID.
- VA nhận tiền.
- Tài khoản tổng.
- Số tiền và đồng tiền.
- Người trả và ngân hàng gửi.
- Ngày giá trị.
- Trạng thái ghi Có.
- Trạng thái phân bổ.
- Invoice ID/Customer ID được ánh xạ.
- Số tiền còn phải thu.
- Mã lỗi hoặc lý do chờ xác minh.

Thông báo nhận tiền không được diễn đạt là hóa đơn đã thanh toán đủ nếu khoản thu mới chỉ một phần hoặc đang chờ phân bổ.

## 6. Số dư tài khoản tổng và số liệu theo VA

### 6.1. Số dư tài khoản tổng

Số dư tài khoản tổng là số dư tiền gửi thực tế của doanh nghiệp tại ngân hàng. Đây là số dư dùng cho rút tiền, chuyển tiền, thanh toán và các quyền tài khoản theo hợp đồng. Số dư kế toán và số dư khả dụng có thể khác nhau do phong tỏa, giữ tiền, giao dịch đang chờ hoặc hạn chế.

### 6.2. Số tiền theo VA

Số tiền theo VA có thể là:
- Tổng tiền nhận vào VA.
- Tổng tiền đã phân bổ cho hóa đơn.
- Tiền nhận nhưng chưa xác định hóa đơn.
- Tiền đã hoàn/đảo.
- Số liệu công nợ đã thanh toán theo định danh.

Đây là số liệu phân tích khoản thu, không mặc nhiên là số dư tiền gửi được rút riêng. Nếu hợp đồng quy định sổ phụ VA có quyền sử dụng riêng, phải phân tích theo sản phẩm cụ thể.

### 6.3. Không cộng trùng số dư

Ví dụ tài khoản tổng tăng 48 triệu VND khi nhận tiền vào VA-INV-042. Báo cáo VA có thể hiển thị 48 triệu đã phân bổ cho hóa đơn 42. Tổng số dư tiền gửi vẫn là 48 triệu tăng thêm; số liệu VA chỉ giải thích 48 triệu đó thuộc công nợ nào.

Nếu báo cáo cộng tài khoản tổng 48 triệu và số dư VA 48 triệu thành 96 triệu, đó là đếm trùng cùng một dòng tiền.

### 6.4. Số dư khả dụng và khoản thu chưa phân bổ

Tiền đã ghi Có tài khoản tổng có thể khả dụng theo điều kiện tài khoản, ngay cả khi doanh nghiệp chưa xác định được hóa đơn. Việc khoản thu chưa phân bổ không tự động làm tiền bị phong tỏa. Nếu ngân hàng cung cấp chức năng giữ tiền chờ đối soát, phải có điều khoản, quyền và trạng thái riêng.

### 6.5. Hạn mức tài khoản và hạn mức VA

Hạn mức có thể áp dụng ở các lớp:
- Hạn mức ghi Có/nhận tiền của tài khoản tổng.
- Hạn mức nhận theo VA hoặc theo ngày.
- Hạn mức số lượng VA được tạo.
- Hạn mức số tiền cho một giao dịch.
- Hạn mức thanh toán/chi tiền từ tài khoản tổng.
- Hạn mức giao dịch của người dùng doanh nghiệp.
- Hạn mức của tài khoản người trả tại ngân hàng gửi.

Không nhầm hạn mức nhận tiền với số dư. Khi vượt hạn mức, xử lý theo hợp đồng và kênh thanh toán; có thể từ chối, giữ chờ hoặc yêu cầu phê duyệt. Không tự ghi Có vượt giới hạn rồi sửa số dư sau.

## 7. Quy tắc đối chiếu số tiền và công nợ

### 7.1. Thu đúng số tiền hóa đơn

Nếu hóa đơn 48 triệu VND và nhận đúng 48 triệu, hệ thống có thể đánh dấu PAID sau khi tiền có hiệu lực và phân bổ thành công. Cần xác định có khoản phí bị trừ khỏi số tiền chuyển hay không. Nếu người trả chuyển 48 triệu nhưng ngân hàng thu phí riêng từ tài khoản người trả, số tiền nhận vẫn là 48 triệu; nếu phí bị khấu trừ khỏi khoản chuyển, tiền ròng có thể thấp hơn.

### 7.2. Thu thiếu

Nếu hóa đơn 48 triệu nhưng chỉ nhận 30 triệu:
- Ghi nhận 30 triệu tiền thực nhận.
- Phân bổ 30 triệu vào hóa đơn theo quy tắc.
- Cập nhật trạng thái PARTIALLY_PAID.
- Số còn phải thu là 18 triệu.
- Không đánh dấu hóa đơn PAID.
- Không tự tạo một khoản phí hoặc điều chỉnh 18 triệu còn thiếu.

### 7.3. Thu thừa

Nếu hóa đơn 48 triệu nhưng nhận 50 triệu:
- Phân bổ 48 triệu vào hóa đơn nếu quy tắc cho phép.
- Ghi nhận 2 triệu dư chờ xử lý hoặc phân bổ theo chỉ thị.
- Có thể chuyển sang hóa đơn khác nếu doanh nghiệp/người trả đã chỉ thị và được phép.
- Có thể hoàn lại theo quy trình xác thực.
- Không tự ghi 2 triệu dư thành doanh thu hoặc phí.

### 7.4. Một khoản tiền trả nhiều hóa đơn

Nếu khách hàng chỉ thị 60 triệu thanh toán 40 triệu cho INV-042 và 20 triệu cho INV-043, tổng phân bổ phải bằng hoặc thấp hơn tiền thực nhận và có căn cứ chỉ thị. Mỗi dòng phân bổ cần Invoice ID, số tiền, thời điểm, người/nguồn chỉ thị và trạng thái.

### 7.5. Nhiều khoản tiền trả một hóa đơn

Một hóa đơn có thể nhận nhiều khoản thanh toán theo tiến độ. Mỗi Payment Transaction ID là một giao dịch độc lập. Tổng số tiền phân bổ vào hóa đơn không vượt số phải thu, trừ khi phần dư được ghi nhận riêng.

### 7.6. Khoản thu không có mã hóa đơn

Nếu VA tĩnh chỉ nhận diện khách hàng mà không xác định hóa đơn, doanh nghiệp áp dụng quy tắc tự phân bổ đã công bố hoặc đưa vào danh sách chưa phân bổ. Không tự suy đoán hóa đơn từ số tiền nếu nhiều hóa đơn có cùng giá trị.

## 8. Các trường hợp ngoại lệ khi nhận tiền

### 8.1. VA không tồn tại

Giao dịch đến một VA không có trong danh mục có thể do nhập sai, VA bị đóng hoặc dữ liệu đồng bộ chưa kịp. Xử lý theo quy tắc thanh toán đến tài khoản không hợp lệ, tài khoản chờ hoặc trả lại. Không tự chuyển đến tài khoản tổng chỉ dựa trên tiền tố mã VA.

### 8.2. VA hết hạn hoặc bị khóa

Nếu VA đã EXPIRED hoặc SUSPENDED nhưng tiền đến sau đó, cần tra cứu ngày khởi tạo lệnh, ngày ngân hàng nhận, ngày giá trị và quy tắc hiệu lực. Nếu tiền đã vào hệ thống thanh toán và có nghĩa vụ nhận, xử lý khoản tiền theo quy tắc chờ/hoàn trả; không tự phân bổ vào hóa đơn mới.

### 8.3. Sai đồng tiền

VA chỉ nhận VND nhưng người trả chuyển USD, hoặc ngược lại. Kiểm tra khả năng nhận và quy tắc ngoại tệ. Nếu cần quy đổi, phải có tỷ giá và sự đồng ý/ủy quyền phù hợp. Nếu không hỗ trợ, xử lý trả lại hoặc khoản chờ theo quy trình.

### 8.4. Người trả không khớp khách hàng

Người chuyển có thể là công ty mẹ, đại lý, bên bảo lãnh hoặc người thân. Không mặc định từ chối chỉ vì tên người chuyển khác khách hàng trên VA. Cần xác định chính sách chấp nhận bên thứ ba, thông tin nguồn tiền, chỉ thị phân bổ và các kiểm tra tuân thủ.

### 8.5. Nội dung chuyển khoản mâu thuẫn với VA

Nếu VA ánh xạ hóa đơn INV-042 nhưng nội dung chuyển khoản ghi INV-043, ưu tiên quy tắc định danh đã thỏa thuận và đưa vào ngoại lệ khi có mâu thuẫn. Không âm thầm phân bổ theo một trong hai trường nếu điều đó có thể làm sai công nợ.

### 8.6. VA bị ánh xạ nhầm

Nếu VA trỏ nhầm tài khoản tổng hoặc hóa đơn, dừng xử lý tự động với VA bị ảnh hưởng, xác định các giao dịch đã phát sinh, lập danh sách tác động và xin phê duyệt điều chỉnh. Không sửa ánh xạ rồi để hệ thống tự áp dụng lại cho lịch sử.

### 8.7. Tiền đến sau khi hóa đơn đã hủy

Nếu hóa đơn đã hủy nhưng tiền đến, ghi nhận tiền vào tài khoản tổng theo trạng thái thực nhận và đưa vào khoản thu chờ/hoàn trả theo chính sách. Không tự mở lại hóa đơn đã hủy hoặc áp tiền sang hóa đơn mới.

### 8.8. Hoàn tiền

Hoàn tiền cần xác minh:
- Payment Transaction ID gốc.
- Số tiền thực nhận và đã phân bổ.
- Số tiền đã hoàn trước đó.
- Tài khoản nhận hoàn và chủ tài khoản.
- Người có quyền yêu cầu.
- Lý do hoàn.
- Quyền ghi Nợ tài khoản tổng.
- Phê duyệt và phí hoàn nếu có.

Không hoàn hai lần cho cùng khoản thu do retry. Nếu tiền đã được doanh nghiệp chuyển đi hoặc sử dụng, ngân hàng cần quyền trích nợ/ủy quyền hợp lệ trước khi thực hiện hoàn.

## 9. Bút toán và biến động số dư

### 9.1. Nhận tiền vào tài khoản tổng qua VA

Giả sử người mua chuyển 48 triệu VND vào VA-INV-042, ánh xạ đến tài khoản tổng của Công ty Nam Phương. Bút toán khái niệm khi tiền vào ngân hàng:

| Tài khoản khái niệm | Nợ | Có |
|---|---:|---:|
| Nostro/clearing hoặc tài khoản thanh toán nhận tiền | 48.000.000 | |
| Tiền gửi phải trả Công ty Nam Phương | | 48.000.000 |

Bút toán thực tế phụ thuộc kênh nhận và sơ đồ kế toán. VA là thông tin định danh giúp gắn giao dịch vào INV-042; không tự tạo một bút toán Có tiền gửi độc lập thứ hai cho VA.

### 9.2. Phân bổ vào sổ phụ VA/công nợ

Trong mô hình VA bí danh, phân bổ có thể chỉ là cập nhật sổ phụ khoản thu:
- Payment Transaction ID liên kết VA-INV-042.
- Invoice INV-042 tăng số đã thu 48 triệu.
- Số còn phải thu giảm 48 triệu.
- Trạng thái hóa đơn chuyển PAID nếu đã đủ nghĩa vụ.

Không phát sinh thêm bút toán GL nếu việc phân bổ chỉ là phân loại khoản thu đã ghi Có tài khoản tổng. Nếu ngân hàng có sổ phụ VA với tài khoản kiểm soát riêng, phải bảo đảm bút toán sổ phụ đối ứng với tài khoản tổng và không nhân đôi nghĩa vụ tiền gửi.

### 9.3. Thu phí dịch vụ VA

Nếu ngân hàng thu phí dịch vụ 10.000 VND từ tài khoản tổng của doanh nghiệp theo hợp đồng, bút toán khái niệm:

| Tài khoản khái niệm | Nợ | Có |
|---|---:|---:|
| Tiền gửi phải trả Công ty Nam Phương | 10.000 | |
| Thu nhập phí dịch vụ ngân hàng | | 10.000 |

Phí phải theo biểu phí/hợp đồng và có chứng từ. Không trừ phí vào tiền hóa đơn nếu thỏa thuận yêu cầu ghi Có đủ và thu phí riêng.

### 9.4. Hoàn trả khoản thu

Nếu hoàn 5 triệu VND cho người trả theo yêu cầu hợp lệ, ngân hàng ghi Nợ tài khoản tổng của doanh nghiệp hoặc tài khoản được thỏa thuận, ghi Có tiền thanh toán/clearing để chuyển trả. Nếu ngân hàng đã ghi Có tài khoản tổng và doanh nghiệp không cho phép trích nợ, không tự động hoàn từ tiền của ngân hàng nếu không có nghĩa vụ hoặc cơ chế bồi hoàn riêng.

Nếu hoàn khoản thu đã phân bổ cho hóa đơn, cập nhật số đã thu giảm 5 triệu và số còn phải thu tăng tương ứng, liên kết với giao dịch gốc và bút toán hoàn. Không xóa lịch sử giao dịch nhận tiền.

### 9.5. Giao dịch bị trả lại trước khi ghi Có

Nếu khoản chuyển bị từ chối trước khi ghi Có tài khoản tổng, ngân hàng không ghi nhận tiền gửi tăng. Cần lưu lý do từ chối và thông tin trả lại theo kênh thanh toán. Nếu đã có bút toán nhận tiền tạm thời, phải đảo/điều chỉnh liên kết với bút toán gốc.

### 9.6. Phân biệt tiền gửi và công nợ

Tiền gửi phải trả doanh nghiệp là nghĩa vụ của ngân hàng đối với chủ tài khoản. Công nợ phải thu là nghĩa vụ thanh toán của người mua đối với doanh nghiệp. Khi nhận 48 triệu:
- Tiền gửi của doanh nghiệp tăng 48 triệu.
- Công nợ hóa đơn giảm tối đa 48 triệu theo chỉ thị phân bổ.
- Dư nợ vay của doanh nghiệp không tự tăng/giảm.
- Hạn mức tín dụng không tự thay đổi chỉ vì khoản thu được nhận diện bằng VA.

## 10. Tác động đến hạn mức, phong tỏa và quyền sử dụng tiền

### 10.1. Hạn mức nhận tiền

Nếu tài khoản tổng hoặc dịch vụ VA có giới hạn nhận tiền theo ngày/giao dịch, ngân hàng kiểm tra tổng số tiền đã nhận và reservation/giữ chỗ theo quy tắc. Khi vượt hạn mức, xử lý đúng trạng thái từ chối/chờ/phê duyệt. Không âm thầm bỏ qua giới hạn.

### 10.2. Tài khoản tổng bị phong tỏa hoặc hạn chế

Nếu tài khoản tổng bị phong tỏa, hạn chế ghi Có/ghi Nợ hoặc đóng, phải xử lý khoản tiền đến theo quyết định và quy định áp dụng. VA không tạo ra quyền nhận tiền độc lập để vượt hạn chế của tài khoản tổng. Cần thông báo doanh nghiệp theo phạm vi được phép.

### 10.3. Số dư khả dụng

Tiền ghi Có vào tài khoản tổng có thể chưa khả dụng nếu có giữ tiền, phong tỏa hoặc quy tắc quyết toán. Số liệu VA đã nhận không đồng nghĩa doanh nghiệp có thể rút tiền ngay. Báo cáo phải phân biệt:
- Tiền đã nhận.
- Tiền đã ghi Có.
- Tiền đang chờ quyết toán.
- Tiền bị phong tỏa.
- Tiền khả dụng.
- Tiền đã phân bổ công nợ.

### 10.4. Quyền trên tài khoản tổng

Người có quyền rút/chuyển tiền từ tài khoản tổng phải theo ủy quyền tài khoản. Người được quyền tạo VA không mặc nhiên có quyền chuyển tiền hoặc hoàn tiền. Vai trò quản lý VA và vai trò giao dịch tài khoản cần được phân quyền riêng.

## 11. Quyền phê duyệt và kiểm soát vận hành

### 11.1. Tạo và sửa VA

Tạo VA có thể theo quyền người dùng doanh nghiệp hoặc yêu cầu qua ngân hàng. Thay đổi tài khoản tổng, khách hàng ánh xạ, số tiền kỳ vọng, thời hạn và trạng thái cần kiểm soát theo mức độ ảnh hưởng. Thay đổi ánh xạ đã có giao dịch phải có phê duyệt và lưu lịch sử.

### 11.2. Maker-checker

Người tạo yêu cầu không tự phê duyệt thay đổi nhạy cảm. Các thao tác cần phân quyền có thể gồm:
- Tạo VA hàng loạt.
- Chuyển VA sang tài khoản tổng khác.
- Thay đổi khách hàng/hóa đơn được ánh xạ.
- Tạm khóa hoặc mở lại VA.
- Gia hạn VA đã hết hiệu lực.
- Sửa giao dịch đã phân bổ.
- Hoàn tiền hoặc điều chỉnh bút toán.
- Miễn/giảm phí dịch vụ.

### 11.3. Quyền doanh nghiệp

Doanh nghiệp có thể có các vai trò:
- Quản trị viên dịch vụ VA.
- Người tạo yêu cầu.
- Người phê duyệt.
- Người tra cứu.
- Người tải báo cáo.
- Người xử lý đối soát.
- Người có quyền tài khoản tổng.

Không cấp quyền xem toàn bộ tài khoản tổng cho người dùng chỉ cần xem khoản thu của một chi nhánh nếu chính sách cho phép giới hạn theo VA/đơn vị.

### 11.4. Điều chỉnh thủ công

Khi kế toán yêu cầu chuyển khoản thu từ hóa đơn A sang hóa đơn B, phải có chứng từ, lý do, người yêu cầu, người phê duyệt và liên kết giao dịch gốc. Nếu điều chỉnh chỉ là phân bổ công nợ, không tạo dòng tiền mới. Nếu cần hoàn tiền và thu lại, đó là hai giao dịch tiền riêng, cần bút toán và đối soát riêng.

## 12. Retry và hai khoản chuyển tiền hợp lệ độc lập

### 12.1. Một lệnh chuyển tiền bị gửi lại

Người mua tạo lệnh thanh toán 48 triệu VND, ngân hàng gửi của họ đã trừ tiền và tạo Payment Transaction ID TX-001. Thông điệp báo Có đến ngân hàng nhận bị timeout nên được gửi lại. Lần gửi lại có Message ID mới nhưng vẫn tham chiếu TX-001 và cùng dữ liệu giao dịch.

Đây là một giao dịch tiền, có nhiều attempt truyền thông điệp. Ngân hàng nhận phải:
- Tra cứu TX-001 hoặc định danh thanh toán gốc tương ứng.
- Kiểm tra số tiền, đồng tiền, tài khoản nguồn/đích, ngày giá trị và tham chiếu.
- Gắn attempt mới vào giao dịch gốc.
- Trả trạng thái đã ghi nhận.
- Không ghi Có tài khoản tổng thêm 48 triệu.
- Không tăng số đã thu của hóa đơn thêm 48 triệu.
- Không gửi thông báo thu tiền thành công lần hai như một khoản thu mới.

Message ID mới không biến cùng Payment Transaction ID thành một giao dịch độc lập.

### 12.2. Hai lệnh chuyển tiền hợp lệ cùng trừ một tài khoản người trả

Người mua có thể thực sự tạo hai lệnh riêng:
- TX-101 chuyển 5 triệu VND vào VA của Nam Phương.
- TX-102 chuyển 5 triệu VND vào cùng VA của Nam Phương.

Ngân hàng gửi đã trừ tài khoản người mua hai lần cho hai lệnh được xác nhận. Đây là hai giao dịch tiền hợp lệ độc lập dù cùng tài khoản nguồn, cùng VA, cùng người thụ hưởng và cùng số tiền. Ngân hàng nhận phải ghi Có tổng cộng 10 triệu VND và tạo hai dòng giao dịch/Payment Transaction ID riêng.

Không gộp hai lệnh này thành một giao dịch chỉ vì số tiền, tài khoản nguồn và nội dung chuyển khoản giống nhau. Nếu người mua cho rằng đã chuyển nhầm hai lần, xử lý yêu cầu tra soát/hoàn tiền sau khi xác minh; không tự xóa một khoản tiền đã nhận hợp lệ.

### 12.3. Không dùng nội dung chuyển khoản làm khóa chống trùng duy nhất

Nội dung như INV-042 có thể được dùng lại trong nhiều lần thanh toán cùng hóa đơn. Người trả có thể chia khoản thanh toán thành nhiều lệnh và giữ nguyên nội dung. Vì vậy, nội dung chuyển khoản phù hợp để đối chiếu công nợ nhưng không đủ để xác định retry.

Khóa nhận diện giao dịch cần ưu tiên định danh giao dịch thanh toán do ngân hàng gửi/kênh thanh toán cung cấp. Khi thiếu định danh xuyên suốt, dùng tập thuộc tính đối chiếu theo quy tắc kênh, đồng thời đưa trường hợp mơ hồ vào tra soát; không tự loại bỏ giao dịch hợp lệ.

### 12.4. Cùng Payment Transaction ID nhưng dữ liệu thay đổi

Nếu cùng TX-001 nhưng số tiền, đồng tiền, tài khoản nguồn, tài khoản nhận hoặc ngày giá trị khác, hệ thống phải báo xung đột. Không ghi đè giao dịch gốc hoặc tự tạo bút toán mới. Yêu cầu ngân hàng gửi xác nhận/sửa đổi theo quy trình.

### 12.5. Một khoản tiền chia cho nhiều hóa đơn

Một giao dịch TX-200 có thể được doanh nghiệp chỉ thị phân bổ 30 triệu cho INV-042 và 18 triệu cho INV-043. Đây là một dòng tiền nhưng có hai dòng phân bổ công nợ. Retry TX-200 không được tạo lại hai dòng phân bổ. Hai giao dịch độc lập TX-201 và TX-202 có thể cùng thanh toán một hóa đơn; mỗi giao dịch được ghi nhận một lần.

## 13. Đối soát và xử lý khoản thu chưa rõ

### 13.1. Đối soát ba lớp

Đối soát VA cần kết nối ba lớp dữ liệu:

1. **Dòng tiền ngân hàng:** giao dịch nhận, clearing/Nostro, tài khoản tổng, ngày giá trị và Journal ID.
2. **Sổ phụ VA:** VA, Payment Transaction ID, số tiền, trạng thái định danh, phân bổ và điều chỉnh.
3. **Công nợ doanh nghiệp:** Customer ID, Invoice ID, số phải thu, số đã thu và số còn lại.

Tổng số tiền nhận vào tài khoản tổng phải khớp tổng dòng tiền hợp lệ. Tổng số tiền đã phân bổ theo VA cộng tiền chưa phân bổ, tiền hoàn và điều chỉnh phải giải thích được tổng tiền nhận theo nguyên tắc không đếm trùng.

### 13.2. Đối soát tài khoản tổng

Kiểm tra:
- Số dư đầu kỳ.
- Tổng tiền ghi Có qua các kênh.
- Tổng tiền ghi Nợ chuyển đi/hoàn trả.
- Phí và điều chỉnh.
- Bút toán đảo.
- Số dư cuối kỳ.
- Giao dịch pending/unknown.
- Chênh lệch clearing/Nostro.

### 13.3. Đối soát theo VA

Với từng VA, kiểm tra:
- Trạng thái và phiên bản ánh xạ.
- Số giao dịch nhận.
- Tổng tiền nhận.
- Tổng tiền đã phân bổ.
- Tổng tiền chưa phân bổ.
- Tổng tiền hoàn/đảo.
- Số giao dịch trùng attempt.
- Giao dịch đến sau ngày hết hạn.
- Giao dịch không khớp số tiền kỳ vọng.
- Chênh lệch giữa ngân hàng và ERP.

### 13.4. Đối soát công nợ

Theo hóa đơn:
- Số phải thu ban đầu.
- Điều chỉnh hóa đơn.
- Các Payment Transaction ID được phân bổ.
- Số đã thu theo từng cấu phần.
- Số còn phải thu.
- Khoản thừa/chờ hoàn.
- Trạng thái hóa đơn.
- Người thực hiện điều chỉnh thủ công.

Không dùng số tiền ghi trên VA làm số phải thu cuối cùng nếu hóa đơn đã được giảm giá, hủy hoặc điều chỉnh.

### 13.5. Giao dịch UNKNOWN

Nếu ngân hàng nhận thông điệp nhưng không rõ đã ghi Có hay chưa:
- Tra cứu Payment Transaction ID và Message ID.
- Kiểm tra tài khoản tổng, Journal ID và clearing.
- Kiểm tra sổ phụ VA và thông báo đã gửi.
- Yêu cầu ngân hàng gửi xác nhận trạng thái nếu cần.
- Nếu đã ghi Có, trả trạng thái gốc.
- Nếu chưa ghi Có nhưng tiền đã được quyết toán, tiếp tục xử lý giao dịch gốc.
- Nếu chưa xác định, giữ UNKNOWN và gán người xử lý.
- Không tạo giao dịch nhận tiền mới chỉ để thử lại.

### 13.6. Đối soát cuối ngày

Báo cáo cuối ngày cần có:
- Tổng VA active, suspended, expired và closed.
- Số VA tạo mới, sửa, khóa và mở lại.
- Tổng giao dịch nhận theo kênh và đồng tiền.
- Tổng tiền ghi Có tài khoản tổng.
- Tổng tiền theo VA đã phân bổ và chưa phân bổ.
- Số giao dịch thu thiếu/thừa.
- Số giao dịch không xác định được VA.
- Số giao dịch đến VA hết hạn/khóa.
- Số giao dịch hoàn trả và reversal.
- Số lần retry và xung đột Payment Transaction ID.
- Chênh lệch tài khoản tổng, clearing, sổ phụ VA và ERP.
- Tuổi khoản UNKNOWN và người phụ trách.
- Thời gian xử lý p95/p99 theo từng chặng.

## 14. Yêu cầu khi tải cao

### 14.1. Độ trễ cần đo

Đo thời gian từ:
- Nhận thông điệp thanh toán.
- Xác thực tài khoản/VA.
- Tra cứu ánh xạ.
- Ghi Có tài khoản tổng.
- Ghi nhận sổ phụ VA.
- Phân bổ công nợ.
- Gửi thông báo cho doanh nghiệp.
- Đối soát với clearing và ERP.

Theo dõi throughput, tỷ lệ timeout, tỷ lệ giao dịch vào hàng chờ, tuổi khoản UNKNOWN, tỷ lệ sai lệch và độ trễ p95/p99. SLA cần tách theo kênh nội bộ, chuyển nhanh, chuyển liên ngân hàng và xử lý lô.

### 14.2. Không ghi Có trùng

Nhiều thông điệp retry của cùng Payment Transaction ID có thể đến đồng thời. Chỉ một lần được tạo bút toán Có tài khoản tổng và một lần cập nhật số đã thu. Các attempt còn lại phải nhận kết quả giao dịch gốc.

### 14.3. Không bỏ sót hai giao dịch độc lập

Hai Payment Transaction ID khác nhau, mỗi giao dịch có bằng chứng thanh toán riêng, phải được xử lý riêng dù cùng tài khoản nguồn, cùng VA và cùng số tiền. Không dùng số tiền hoặc nội dung chuyển khoản làm tiêu chí duy nhất để loại trùng.

### 14.4. Cập nhật ánh xạ trong lúc có giao dịch đến

Nếu VA thay đổi mapping trong khi giao dịch đang xử lý, phải xác định phiên bản mapping có hiệu lực theo thời điểm và quy tắc đã công bố. Không để một giao dịch dùng tài khoản tổng mới ở bước ghi Có nhưng dùng hóa đơn cũ ở bước phân bổ. Nếu chưa xác định được phiên bản, đưa giao dịch vào hàng chờ.

### 14.5. Tính nhất quán số dư

Tại mọi thời điểm đối soát, số dư tài khoản tổng, sổ phụ VA, dòng tiền clearing và công nợ phải có thể giải thích bằng giao dịch và điều chỉnh hợp lệ. Không để số liệu VA tăng hai lần khi tài khoản tổng chỉ tăng một lần, hoặc tài khoản tổng tăng mà không có giao dịch/nguồn tiền tương ứng.

### 14.6. Hàng đợi giao dịch chưa rõ

Mỗi khoản UNKNOWN cần Payment Transaction ID, Message ID, VA, tài khoản tổng, số tiền, đồng tiền, người trả, thời điểm nhận, trạng thái clearing, trạng thái Journal ID, trạng thái phân bổ và tuổi khoản. Ưu tiên khoản tiền lớn, khoản liên quan hóa đơn đến hạn, VA vừa thay đổi mapping hoặc có dấu hiệu ghi nhận trùng.

## 15. Ví dụ thực hành: phân bổ khoản thu qua VA

### 15.1. Dữ kiện doanh nghiệp

Công ty Nam Phương có tài khoản tổng VND tại ngân hàng. Ngân hàng cấp:
- VA-NP-INV-042 ánh xạ hóa đơn INV-042, số phải thu 48.000.000 VND.
- VA-NP-INV-043 ánh xạ hóa đơn INV-043, số phải thu 32.000.000 VND.
- VA-NP-CUS-101 là VA tĩnh ánh xạ khách hàng Đại lý 101; khoản thu vào VA này cần nội dung hóa đơn để doanh nghiệp phân bổ.

Giả định VA là bí danh định tuyến. Tất cả tiền được ghi Có tài khoản tổng của Nam Phương; sổ phụ VA chỉ phục vụ phân bổ công nợ. Không có phí chuyển tiền bị khấu trừ vào số tiền nhận.

### 15.2. Khoản thu đầu tiên

Ngày 15/12/2026, người mua chuyển 30.000.000 VND vào VA-NP-INV-042 với Payment Transaction ID TX-001. Tiền đã được ngân hàng nhận và ghi Có tài khoản tổng.

Kết quả:
- Tài khoản tổng tăng 30.000.000 VND.
- INV-042 đã thu 30.000.000 VND.
- INV-042 còn phải thu 18.000.000 VND.
- Trạng thái hóa đơn là PARTIALLY_PAID.
- Dư nợ vay của Nam Phương không đổi.
- Số tiền theo VA là số liệu phân bổ, không phải một khoản tiền gửi thứ hai.

### 15.3. Nhận phần còn lại

Ngày 16/12/2026, người mua chuyển tiếp 18.000.000 VND với Payment Transaction ID TX-002 vào cùng VA-NP-INV-042.

Kết quả:
- Tài khoản tổng tăng thêm 18.000.000 VND.
- Tổng tiền đã nhận qua VA-NP-INV-042 là 48.000.000 VND.
- INV-042 chuyển PAID.
- Mỗi giao dịch có Payment Transaction ID và Journal ID riêng.
- Tổng tiền gửi tăng 48 triệu, không phải 96 triệu do cộng thêm sổ phụ VA.

### 15.4. Retry thông điệp TX-002

Do timeout, ngân hàng gửi lại thông điệp cho TX-002 với Message ID mới nhưng cùng Payment Transaction ID, số tiền và tài khoản. Hệ thống tra cứu TX-002, trả trạng thái đã ghi Có và không ghi thêm 18 triệu vào tài khoản tổng hoặc INV-042.

### 15.5. Hai khoản chuyển độc lập cùng trừ tài khoản người trả

Ngày 17/12, Đại lý 101 thực hiện hai lệnh riêng:
- TX-101 chuyển 5.000.000 VND vào VA-NP-CUS-101.
- TX-102 chuyển 5.000.000 VND vào VA-NP-CUS-101.

Ngân hàng gửi xác nhận hai giao dịch riêng và đã trừ tài khoản Đại lý 101 hai lần. Ngân hàng nhận ghi Có tổng cộng 10.000.000 VND vào tài khoản tổng Nam Phương và ghi hai dòng thu riêng. Không loại TX-102 chỉ vì cùng người trả, VA, số tiền và nội dung.

Do VA tĩnh chỉ xác định Đại lý 101, doanh nghiệp tiếp tục phân bổ 10 triệu vào hóa đơn theo chỉ thị/hệ thống công nợ. Nếu không xác định được hóa đơn, ghi nhận là khoản thu chưa phân bổ của Đại lý 101.

### 15.6. Đối chiếu tổng hợp

| Giao dịch | Payment Transaction ID | Số tiền | Tài khoản tổng tăng | Phân bổ công nợ |
|---|---|---:|---:|---|
| Trả một phần INV-042 | TX-001 | 30.000.000 | 30.000.000 | INV-042: 30.000.000 |
| Trả phần còn lại INV-042 | TX-002 | 18.000.000 | 18.000.000 | INV-042: 18.000.000 |
| Retry TX-002 | TX-002, Message ID mới | 18.000.000 trong thông điệp lặp | 0 bổ sung | 0 bổ sung |
| Chuyển độc lập lần 1 | TX-101 | 5.000.000 | 5.000.000 | Chờ phân bổ cho Đại lý 101 |
| Chuyển độc lập lần 2 | TX-102 | 5.000.000 | 5.000.000 | Chờ phân bổ cho Đại lý 101 |
| **Tổng tiền thực nhận** | **4 giao dịch độc lập** | **58.000.000** | **58.000.000** | **INV-042: 48.000.000; Đại lý 101: 10.000.000 chờ phân bổ** |

Retry TX-002 không phải giao dịch thứ năm. Hai khoản TX-101 và TX-102 là hai giao dịch độc lập vì có hai Payment Transaction ID và hai lần trừ tiền được xác nhận.

## 16. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí dưới đây xác nhận cấp phát VA, định tuyến, ghi nhận tiền, phân bổ công nợ, quyền, hoàn trả, retry và đối soát. Mô hình số dư và bút toán cụ thể phải khớp hợp đồng dịch vụ và sơ đồ kế toán của ngân hàng.

| Mã | Điều kiện kiểm tra | Kết quả mong đợi |
|---|---|---|
| BANK-VA-01 | Doanh nghiệp có tài khoản tổng và hợp đồng VA hợp lệ | Được phép yêu cầu cấp VA |
| BANK-VA-02 | Người yêu cầu không có quyền quản lý VA | Từ chối yêu cầu và lưu lý do |
| BANK-VA-03 | Tạo VA tĩnh cho khách hàng | Ánh xạ đúng Customer ID và tài khoản tổng |
| BANK-VA-04 | Tạo VA động cho hóa đơn | Ánh xạ đúng Invoice ID, số tiền và thời hạn |
| BANK-VA-05 | Mã VA trùng trong cùng phạm vi | Không kích hoạt VA trùng |
| BANK-VA-06 | Một tài khoản tổng có nhiều VA | Mỗi VA giữ mapping và lịch sử độc lập |
| BANK-VA-07 | Một khách hàng có nhiều VA | Mỗi VA được phân biệt theo hóa đơn/hợp đồng/đồng tiền |
| BANK-VA-08 | VA được tạo bằng lô | Trả kết quả từng dòng và tổng kết lô chính xác |
| BANK-VA-09 | Một số dòng trong lô bị lỗi | Không báo toàn bộ lô thành công; chỉ rõ dòng lỗi |
| BANK-VA-10 | Thay đổi tài khoản tổng ánh xạ | Có phê duyệt, ngày hiệu lực và lịch sử mapping |
| BANK-VA-11 | VA chuyển sang SUSPENDED | Áp dụng quy tắc nhận/chờ/trả tiền trong thời gian khóa |
| BANK-VA-12 | VA hết hạn | Khoản tiền đến muộn được xử lý theo chính sách; không tự gắn hóa đơn mới |
| BANK-VA-13 | VA đã CLOSED được yêu cầu tái sử dụng | Kiểm tra giao dịch đến muộn và quy tắc cách ly trước khi cấp lại |
| BANK-VA-14 | Nhận tiền vào VA hợp lệ | Định tuyến về đúng tài khoản tổng |
| BANK-VA-15 | Nhận tiền vào VA không tồn tại | Không tự chuyển sang VA gần giống; đưa vào xử lý lỗi/chờ/trả theo quy tắc |
| BANK-VA-16 | Nhận tiền vào VA ánh xạ hóa đơn cụ thể | Liên kết đúng Invoice ID |
| BANK-VA-17 | Nhận tiền vào VA tĩnh chỉ xác định khách hàng | Không tự chọn hóa đơn nếu chưa có quy tắc phân bổ |
| BANK-VA-18 | Nhận tiền đúng số phải thu | Cập nhật số đã thu và PAID sau khi tiền có hiệu lực |
| BANK-VA-19 | Nhận tiền thiếu | Cập nhật PARTIALLY_PAID và số còn phải thu |
| BANK-VA-20 | Nhận tiền thừa | Phần dư được giữ/chờ/hoàn hoặc phân bổ theo chỉ thị; không ghi thành doanh thu tùy tiện |
| BANK-VA-21 | Một khoản tiền phân bổ cho nhiều hóa đơn | Tổng phân bổ không vượt tiền thực nhận; từng dòng có Invoice ID |
| BANK-VA-22 | Nhiều khoản tiền thanh toán một hóa đơn | Mỗi Payment Transaction ID được ghi nhận một lần; tổng công nợ cập nhật đúng |
| BANK-VA-23 | Nội dung chuyển khoản mâu thuẫn với VA | Đưa vào ngoại lệ/xác minh; không âm thầm chọn mapping khác |
| BANK-VA-24 | Người chuyển khác tên khách hàng | Áp dụng quy tắc bên thứ ba; không tự từ chối hoặc tự phân bổ sai |
| BANK-VA-25 | Tiền đến VA bằng đồng tiền không hỗ trợ | Không tự quy đổi; xử lý theo quy tắc ngoại tệ/hoàn trả |
| BANK-VA-26 | Tài khoản tổng bị phong tỏa | VA không vượt qua hạn chế tài khoản tổng |
| BANK-VA-27 | Hạn mức nhận tiền bị vượt | Từ chối/chờ/phê duyệt theo cấu hình; không ghi nhận vượt hạn mức sai |
| BANK-VA-28 | Tiền được ghi Có tài khoản tổng | Số dư tiền gửi tăng đúng một lần theo số tiền thực nhận |
| BANK-VA-29 | Sổ phụ VA cập nhật sau ghi Có | Không tạo thêm nghĩa vụ tiền gửi hoặc bút toán GL trùng |
| BANK-VA-30 | Báo cáo cộng số dư tài khoản tổng và VA | Không đếm hai lần cùng một dòng tiền |
| BANK-VA-31 | Thu phí dịch vụ VA | Ghi Nợ/Có đúng tài khoản và phí theo hợp đồng |
| BANK-VA-32 | Hoàn một phần khoản thu | Có Payment Transaction ID gốc, số đã hoàn và số còn lại |
| BANK-VA-33 | Hoàn toàn bộ khoản thu | Có quyền trích nợ/phê duyệt và bút toán hoàn liên kết giao dịch gốc |
| BANK-VA-34 | Yêu cầu hoàn tiền gửi lại | Tra cứu yêu cầu gốc; không hoàn hai lần |
| BANK-VA-35 | Khoản chuyển bị từ chối trước ghi Có | Không tăng số dư tài khoản tổng |
| BANK-VA-36 | Cùng Payment Transaction ID gửi lại với Message ID mới | Gắn attempt vào giao dịch gốc; không ghi Có hoặc phân bổ lần hai |
| BANK-VA-37 | Cùng Payment Transaction ID nhưng số tiền/tài khoản khác | Báo xung đột; không ghi đè giao dịch gốc |
| BANK-VA-38 | Hai Payment Transaction ID độc lập cùng số tiền, cùng VA | Ghi nhận cả hai nếu có bằng chứng hai lệnh thanh toán hợp lệ |
| BANK-VA-39 | Hai lệnh độc lập cùng trừ một tài khoản người trả | Tài khoản tổng nhận đủ hai khoản; mỗi khoản có Journal ID riêng |
| BANK-VA-40 | Nội dung chuyển khoản giống nhau ở hai giao dịch | Không dùng nội dung giống nhau làm căn cứ loại một giao dịch |
| BANK-VA-41 | Một Payment Transaction ID phân bổ nhiều hóa đơn | Retry không tạo lại các dòng phân bổ con |
| BANK-VA-42 | Mapping VA thay đổi trong khi giao dịch đến | Dùng đúng phiên bản mapping có hiệu lực; trường hợp mơ hồ vào hàng chờ |
| BANK-VA-43 | Giao dịch đến sau ngày VA hết hạn | Tra cứu ngày hiệu lực và xử lý chờ/trả theo chính sách |
| BANK-VA-44 | Đối soát tài khoản tổng cuối ngày | Số dư đầu + ghi Có - ghi Nợ +/- điều chỉnh khớp số dư cuối |
| BANK-VA-45 | Đối soát tổng tiền theo VA | Tiền đã phân bổ + chưa phân bổ + hoàn/đảo và điều chỉnh khớp tiền nhận |
| BANK-VA-46 | Đối soát công nợ hóa đơn | Số phải thu - số đã phân bổ +/- điều chỉnh khớp số còn lại |
| BANK-VA-47 | Giao dịch UNKNOWN sau timeout | Tra cứu Payment Transaction ID, Journal ID và clearing trước khi retry |
| BANK-VA-48 | Một VA có giao dịch chưa phân bổ quá SLA | Có tuổi khoản, lý do, người phụ trách và cảnh báo |
| BANK-VA-49 | Tải cao với retry cùng Payment Transaction ID | Chỉ một lần ghi Có và một lần phân bổ có hiệu lực |
| BANK-VA-50 | Tải cao với nhiều giao dịch độc lập | Không bỏ sót giao dịch; số dư tài khoản tổng và VA khớp |
| BANK-VA-51 | Tải cao với nhiều cập nhật mapping | Không dùng mapping sai phiên bản hoặc ghi đè lịch sử |
| BANK-VA-52 | Độ trễ nhận tiền đến thông báo doanh nghiệp | Đo p95/p99 theo SLA của từng kênh |
| BANK-VA-53 | Tra cứu một khoản thu đã hoàn tất | Tái dựng được người trả, VA, tài khoản tổng, Payment ID, Journal ID và phân bổ |
| BANK-VA-54 | Điều chỉnh phân bổ thủ công | Có chứng từ, lý do, maker-checker và liên kết giao dịch gốc |
| BANK-VA-55 | Người dùng chỉ có quyền xem một chi nhánh/VA | Chỉ xem dữ liệu thuộc phạm vi được cấp |
| BANK-VA-56 | VA bị ánh xạ nhầm | Dừng xử lý tự động, xác định giao dịch ảnh hưởng và điều chỉnh có phê duyệt |
| BANK-VA-57 | Doanh nghiệp chấm dứt dịch vụ VA | Khóa VA theo quy trình và xử lý hết giao dịch đang chờ |
| BANK-VA-58 | Phí bị khấu trừ khỏi khoản thu | Phân biệt số tiền chuyển, phí và số tiền ròng; công nợ cập nhật đúng |
| BANK-VA-59 | Khoản thu vào tài khoản tổng nhưng chưa xác định hóa đơn | Tiền gửi tăng theo thực nhận; công nợ ở trạng thái chưa phân bổ |
| BANK-VA-60 | Báo cáo cuối ngày có retry và giao dịch độc lập cùng VA | Retry không nhân đôi; hai giao dịch độc lập vẫn được tính đủ |

## 17. Kết luận kiểm tra

Tài khoản định danh giúp ngân hàng và doanh nghiệp nhận biết khoản tiền đến từ đâu và thuộc về khách hàng, hóa đơn hoặc mục đích thu nào. Để tránh sai lệch, phải xác định rõ VA là bí danh định tuyến hay có sổ phụ số dư, tài khoản tổng nào nhận tiền, ai có quyền sử dụng tiền và cách phân bổ công nợ.

Khi tiền vào, số dư tài khoản tổng chỉ tăng theo số tiền thực nhận và ghi sổ hợp lệ. Số liệu theo VA giải thích khoản thu được phân bổ cho đối tượng nào; không được cộng trùng với số dư tài khoản tổng. Khoản thu thiếu, thừa, chưa định danh, sai đồng tiền hoặc đến VA hết hạn cần có trạng thái và quy trình xử lý riêng.

Một thông điệp được gửi lại với cùng Payment Transaction ID là retry của cùng khoản tiền, chỉ được ghi Có và phân bổ một lần. Hai Payment Transaction ID độc lập, mỗi lệnh đã trừ tiền hợp lệ ở tài khoản người trả, là hai khoản thu phải được ghi nhận đầy đủ dù cùng số tiền, cùng VA và cùng nội dung. Đối soát cuối ngày phải khớp dòng tiền, tài khoản tổng, sổ phụ VA, công nợ và mọi khoản hoàn/điều chỉnh; khi chưa rõ kết quả, tra cứu giao dịch gốc và giữ trạng thái UNKNOWN cho đến khi có căn cứ xác nhận.
