# Hồ sơ mở tra soát và bằng chứng cần thu thập

## 1. Mục đích và phạm vi hồ sơ tra soát chuyển tiền

Tra soát chuyển tiền là việc ngân hàng tiếp nhận yêu cầu về một giao dịch có kết quả bị nghi ngờ, chưa rõ, sai lệch hoặc cần xác minh với các bên tham gia thanh toán. Hồ sơ tra soát phải giúp ngân hàng xác định giao dịch nào đang được hỏi, điều gì đã xảy ra ở từng chặng, số tiền đang nằm ở đâu, tài khoản nào đã bị ghi Nợ/Ghi Có và cần xử lý tiếp theo theo quy tắc nào.

Một hồ sơ tốt không chỉ ghi “khách hàng chưa nhận được tiền”. Nó phải liên kết được:

- Chỉ thị chuyển tiền gốc và người có quyền đưa ra chỉ thị.
- Tài khoản nguồn, người thụ hưởng và ngân hàng nhận.
- Mã giao dịch nội bộ, mã tham chiếu khách hàng và mã thanh toán bên ngoài nếu có.
- Các mốc tiếp nhận, xác thực, phê duyệt, giữ tiền, ghi sổ, gửi, tiếp nhận, quyết toán và hoàn trả.
- Bút toán đã phát sinh và biến động số dư của các tài khoản liên quan.
- Bằng chứng từ hệ thống nội bộ, hệ thống thanh toán, ngân hàng trung gian/ngân hàng nhận và khách hàng.
- Kết quả cần xác minh, người chịu trách nhiệm và thời hạn xử lý.

Tra soát có thể phát sinh từ chuyển tiền trong nước, liên ngân hàng, chuyển tiền quốc tế, chuyển tiền theo lô hoặc giao dịch nhận tiền. Phạm vi thu thập bằng chứng khác nhau theo kênh, nhưng nguyên tắc chung là không kết luận từ một màn hình hoặc một thông điệp riêng lẻ khi chưa đối chiếu toàn bộ chuỗi giao dịch.

Các mã, tên khách hàng, số tiền và thời điểm trong ví dụ của bài là dữ liệu minh họa. Mốc thời gian xử lý, biểu mẫu, thời hạn phản hồi và thẩm quyền thực tế phải theo quy định, hợp đồng và quy trình của ngân hàng.

## 2. Khi nào cần mở hồ sơ tra soát?

Hồ sơ được mở khi có yêu cầu hợp lệ hoặc khi ngân hàng tự phát hiện ngoại lệ cần xác minh. Một số tình huống thường gặp:

| Tình huống | Dấu hiệu | Vấn đề cần xác minh |
|---|---|---|
| Người hưởng chưa nhận tiền | Tài khoản nguồn đã Ghi Nợ nhưng người hưởng báo chưa có tiền | Lệnh đã gửi chưa, ngân hàng nhận đã tiếp nhận/ghi Có chưa? |
| Chuyển tiền bị treo | Trạng thái chờ quá thời gian dự kiến | Tiền đang ở tài khoản nguồn, tài khoản chờ, clearing hay ngân hàng trung gian? |
| Ghi Nợ hai lần | Hai dòng sao kê có cùng số tiền hoặc cùng tham chiếu | Là retry cùng lệnh, hai lệnh độc lập hay ghi sổ trùng? |
| Chuyển nhầm người hưởng | Tên/tài khoản nhận khác chỉ thị | Sai ở lệnh gốc, dữ liệu phát hành hay khâu ghi Có? |
| Sai số tiền | Người hưởng nhận thiếu/thừa hoặc tài khoản nguồn bị trừ sai | Phí, tỷ giá, sửa lệnh hay sai bút toán? |
| Phí không rõ | Có khoản phí ngoài dự kiến | Phí do ngân hàng gửi, trung gian, ngân hàng nhận hay khoản thu riêng? |
| Giao dịch bị trả lại | Tiền quay về hoặc có thông báo return | Lý do trả, số tiền thực nhận, phí và tỷ giá hoàn trả? |
| Ghi Có nhầm hoặc thiếu | Người nhận thấy tiền không đúng hoặc không thấy khoản ghi Có | Ngân hàng nhận đã nhận thông điệp và xử lý ra sao? |
| Hủy/thu hồi không rõ | Khách hàng yêu cầu hủy nhưng không biết lệnh đã đi chưa | Lệnh còn ở nội bộ hay đã phát hành ra ngoài? |
| Thanh toán theo lô có ngoại lệ | Một số khoản thành công, một số bị từ chối/chưa rõ | Kết quả của từng khoản và tổng lô có khớp không? |

Không phải mọi câu hỏi đều cần tra soát liên ngân hàng. Nếu khách hàng chỉ cần giải thích một dòng sao kê đã rõ, ngân hàng có thể cung cấp thông tin theo quyền truy cập. Nếu có sai lệch, chưa rõ kết quả hoặc cần xác nhận từ bên ngoài, cần mở hồ sơ và theo dõi riêng.

### 2.1. Yêu cầu từ khách hàng và phát hiện nội bộ

Hồ sơ có thể được khởi tạo bởi:

- Chủ tài khoản nguồn hoặc người đại diện được ủy quyền.
- Người thụ hưởng, theo phạm vi ngân hàng có thể xác minh và tiếp nhận.
- Bộ phận chăm sóc khách hàng/chi nhánh khi tiếp nhận khiếu nại.
- Bộ phận vận hành thanh toán khi phát hiện lệnh treo, sai lệch hoặc thông điệp không đối chiếu được.
- Bộ phận kế toán/đối soát khi phát hiện bút toán và trạng thái thanh toán không khớp.
- Bộ phận tuân thủ/rủi ro khi có dấu hiệu cần rà soát theo thẩm quyền.

Ngân hàng cần ghi rõ ai yêu cầu, người đó có quyền với tài khoản/giao dịch nào và phạm vi thông tin có thể cung cấp. Người thụ hưởng không tự động có quyền yêu cầu ngân hàng gửi cung cấp toàn bộ hồ sơ của người chuyển.

### 2.2. Không mở hồ sơ chỉ dựa trên phỏng đoán

Một dòng ghi Nợ và một cuộc gọi “người nhận chưa thấy tiền” là căn cứ tiếp nhận phản ánh, nhưng chưa đủ để kết luận giao dịch thất bại hoặc ngân hàng phải ghi Có lại tiền. Cần xác minh mã lệnh, trạng thái phát hành, phản hồi thanh toán và bút toán.

Ngược lại, ngân hàng không được trì hoãn tiếp nhận yêu cầu hợp lệ chỉ vì khách hàng chưa có chứng từ từ ngân hàng nhận. Nhiều bằng chứng nằm trong hệ thống nội bộ hoặc đối tác thanh toán mà ngân hàng gửi phải tự tra cứu.

## 3. Định danh giao dịch trong hồ sơ

### 3.1. Thông tin bắt buộc để tìm đúng lệnh

Tối thiểu cần thu thập các trường phù hợp với loại giao dịch:

| Nhóm | Thông tin |
|---|---|
| Khách hàng | Tên chủ tài khoản, CIF hoặc mã khách hàng theo quyền |
| Tài khoản nguồn | Số tài khoản được che theo quy định, loại tiền, ngân hàng |
| Người thụ hưởng | Tên, số tài khoản/IBAN, ngân hàng nhận |
| Giao dịch | Mã tham chiếu, ngày giờ, số tiền, loại tiền, nội dung |
| Loại chuyển | Nội bộ, liên ngân hàng, quốc tế, theo lô hoặc giao dịch nhận |
| Trạng thái được khách hàng thấy | Chờ, thành công, thất bại, hoàn trả hoặc không rõ |
| Nội dung yêu cầu | Chưa nhận, ghi Nợ trùng, sai người, sai tiền, phí hoặc yêu cầu hủy |
| Kết quả mong muốn | Xác nhận trạng thái, thu hồi, hoàn trả, điều chỉnh hoặc giải thích |

Nếu khách hàng không nhớ mã tham chiếu, có thể tìm theo tài khoản, ngày, khoảng thời gian, số tiền và người hưởng. Tuy nhiên, các trường này chỉ giúp khoanh vùng; cần xác nhận đúng lệnh bằng mã nội bộ hoặc bằng chứng tương ứng trước khi xử lý.

### 3.2. Mã tham chiếu và mã theo dõi bên ngoài

Một giao dịch có thể có nhiều mã:

- Mã lệnh do kênh khách hàng tạo.
- Mã giao dịch nội bộ của ngân hàng gửi.
- Mã bút toán trên sổ tài khoản.
- Mã thông điệp hoặc mã lô gửi ra ngoài.
- Mã tham chiếu do hệ thống thanh toán/ngân hàng nhận trả về.
- Mã theo dõi quốc tế như UETR nếu tuyến và thông điệp hỗ trợ.
- Mã hồ sơ tra soát.

Các mã này không thay thế lẫn nhau. Hồ sơ phải có bảng liên kết để từ mã khách hàng tra được mã nội bộ, mã thông điệp và mã hồ sơ. Không tự tạo mã theo dõi bên ngoài nếu tuyến không cung cấp.

### 3.3. Một hồ sơ có thể liên kết nhiều giao dịch, nhưng không được gộp kết quả

Một khách hàng có thể khiếu nại nhiều lệnh trong cùng một hồ sơ tiếp nhận, ví dụ nhiều khoản trả lương bị chậm. Tuy nhiên, mỗi lệnh vẫn cần một dòng theo dõi riêng với trạng thái, số tiền, bằng chứng và kết luận riêng. Không kết luận toàn bộ nhóm giao dịch thành công chỉ vì phần lớn khoản đã hoàn tất.

## 4. Nội dung hồ sơ mở tra soát

### 4.1. Phần thông tin chung

Hồ sơ cần có:

- Mã hồ sơ tra soát duy nhất.
- Ngày giờ tiếp nhận và kênh tiếp nhận.
- Chi nhánh/bộ phận tiếp nhận.
- Người yêu cầu và tư cách/ủy quyền.
- Khách hàng, CIF và tài khoản liên quan.
- Loại giao dịch và kênh thanh toán.
- Mã giao dịch nội bộ và mã tham chiếu bên ngoài nếu có.
- Ngày giờ giao dịch, ngày hạch toán và ngày giá trị.
- Số tiền, loại tiền và lựa chọn phí.
- Ngân hàng gửi, ngân hàng trung gian và ngân hàng nhận nếu đã biết.
- Phân loại vấn đề và mức độ ưu tiên theo chính sách.
- Mô tả sự việc theo lời khách hàng, ghi rõ đâu là thông tin chưa xác minh.
- Yêu cầu xử lý của khách hàng.
- Người/bộ phận phụ trách và thời hạn cập nhật tiếp theo.

### 4.2. Nội dung yêu cầu cần diễn đạt cụ thể

Không nên chỉ ghi “tra soát giao dịch”. Cần nêu câu hỏi cần trả lời, ví dụ:

- Xác nhận ngân hàng đã gửi lệnh FT-001 ra ngoài vào thời điểm nào.
- Xác nhận ngân hàng nhận đã tiếp nhận hoặc ghi Có cho người hưởng chưa.
- Xác định vì sao tài khoản nguồn có hai bút toán Ghi Nợ cùng số tiền.
- Xác định khoản 15 USD bị khấu trừ tại ngân hàng trung gian thuộc lựa chọn phí nào.
- Xác nhận tiền hoàn trả 980 USD đã về ngân hàng gửi và cần ghi Có lại bao nhiêu.
- Xác minh lệnh có bị gửi lặp do timeout hay là hai chỉ thị độc lập.

Một hồ sơ có thể có nhiều câu hỏi, nhưng mỗi câu hỏi phải có kết quả và bằng chứng riêng.

### 4.3. Phân loại yêu cầu

Nên phân loại tối thiểu:

- Tra cứu trạng thái/chứng minh đã gửi.
- Người hưởng chưa nhận tiền.
- Ghi Nợ/Ghi Có trùng.
- Sai người hưởng/tài khoản.
- Sai số tiền/loại tiền.
- Phí và tỷ giá.
- Hủy/thu hồi.
- Hoàn trả.
- Lệnh theo lô có khoản ngoại lệ.
- Sai lệch bút toán hoặc số dư.
- Yêu cầu chứng từ/xác nhận thanh toán.

Phân loại giúp chọn đúng bộ bằng chứng và đơn vị xử lý. Không dùng một mã nguyên nhân chung cho mọi trường hợp vì sẽ khó thống kê lỗi, thời gian xử lý và trách nhiệm.

## 5. Bằng chứng cần thu thập từ khách hàng

### 5.1. Chứng từ chỉ thị giao dịch

Tùy kênh, có thể thu thập:

- Biên nhận/lệnh chuyển tiền do ngân hàng phát hành.
- Xác nhận giao dịch trên ngân hàng điện tử.
- Nội dung chỉ thị và thông tin người hưởng khách hàng đã xác nhận.
- Mã tham chiếu và thời điểm gửi.
- Chứng từ thể hiện số tiền, loại tiền và lựa chọn phí.
- Tệp lô và báo cáo kết quả nếu là chi lương/chuyển theo lô.

Ngân hàng nên ưu tiên tra cứu dữ liệu gốc trong hệ thống nội bộ. Bản chụp màn hình khách hàng cung cấp chỉ là nguồn hỗ trợ, có thể bị cắt mất trạng thái hoặc không phản ánh dữ liệu mới nhất.

### 5.2. Bằng chứng từ người thụ hưởng

Khi cần xác minh người hưởng chưa nhận tiền hoặc nhận thiếu, có thể yêu cầu:

- Sao kê tài khoản người hưởng trong khoảng thời gian liên quan.
- Giấy báo Có hoặc xác nhận từ ngân hàng nhận.
- Số tiền, loại tiền và ngày ghi Có thực tế.
- Mã tham chiếu xuất hiện trên tài khoản người hưởng.
- Thông tin phí hoặc tỷ giá do ngân hàng nhận áp dụng.
- Xác nhận người hưởng đã kiểm tra đúng tài khoản nhận.

Chỉ yêu cầu dữ liệu cần thiết. Có thể cho phép che các giao dịch không liên quan và số dư không cần thiết. Không yêu cầu khách hàng cung cấp toàn bộ sao kê dài kỳ nếu chỉ cần xác minh một khoản trong một khoảng thời gian ngắn.

### 5.3. Chứng từ mục đích thanh toán

Với trường hợp cần xác minh mục đích hoặc người hưởng:

- Hóa đơn, hợp đồng, phiếu đề nghị thanh toán.
- Bảng kê chi lương ở mức cần thiết.
- Xác nhận nghĩa vụ thanh toán hoặc mã đơn hàng.
- Chứng từ chứng minh quan hệ giữa người chuyển và người nhận nếu quy trình yêu cầu.

Không phải mọi tra soát đều cần hóa đơn hoặc hợp đồng. Nếu vấn đề chỉ là xác nhận ngân hàng đã gửi lệnh, trước hết phải tra cứu thông điệp và trạng thái thanh toán; không yêu cầu chứng từ mục đích không liên quan để trì hoãn xử lý.

### 5.4. Xác nhận về yêu cầu hủy hoặc thu hồi

Nếu khách hàng yêu cầu hủy:

- Xác nhận mã lệnh cần hủy.
- Người yêu cầu có quyền trên tài khoản không.
- Thời điểm khách hàng yêu cầu hủy.
- Lý do và phạm vi hủy.
- Khách hàng đã được thông báo lệnh có thể đã gửi hay chưa.
- Xác nhận khách hàng hiểu rằng recall sau khi gửi không bảo đảm thành công.

Yêu cầu hủy cần được lưu như một sự kiện riêng; không thay thế hoặc ghi đè chỉ thị gốc.

## 6. Bằng chứng nội bộ ngân hàng phải tự thu thập

Không nên chuyển trách nhiệm chứng minh toàn bộ giao dịch sang khách hàng. Ngân hàng có quyền truy cập vào nhiều bằng chứng quan trọng hơn bản chụp màn hình bên ngoài.

### 6.1. Hồ sơ khách hàng và quyền giao dịch

Tra cứu:

- CIF và trạng thái hồ sơ tại thời điểm giao dịch.
- Chủ sở hữu tài khoản nguồn.
- Người khởi tạo, người được ủy quyền và vai trò.
- Ma trận chữ ký/phê duyệt có hiệu lực.
- Hạn mức theo lệnh, ngày, kênh và loại tiền.
- Trạng thái tài khoản, hạn chế và phong tỏa tại thời điểm chốt.
- Lịch sử thay đổi quyền nếu có liên quan.

Mục đích là xác định lệnh có được tạo và phê duyệt đúng thẩm quyền không. Không dùng quyền hiện tại để suy ngược mà bỏ qua quyền có hiệu lực tại thời điểm giao dịch.

### 6.2. Lệnh gốc và nhật ký thao tác

Thu thập:

- Bản ghi lệnh gốc và các phiên bản sửa.
- Thời điểm tạo, xác thực, phê duyệt và gửi.
- Người dùng/kênh thực hiện.
- Nội dung người hưởng, số tiền, loại tiền, phí và ngày giá trị.
- Mã tham chiếu.
- Kết quả kiểm tra số dư, hạn mức và kiểm soát.
- Nhật ký retry, timeout, sửa, hủy và phê duyệt lại.

Nếu lệnh có hai phiên bản, phải xác định phiên bản nào đã được khách hàng xác nhận và phiên bản nào đã được phát hành. Không chỉ đọc bản ghi cuối cùng nếu lịch sử sửa cho thấy thông tin từng thay đổi.

### 6.3. Bút toán và số dư

Thu thập:

- Mã bút toán Ghi Nợ/Ghi Có.
- Tài khoản kế toán đối ứng.
- Ngày hạch toán và ngày giá trị.
- Số dư sổ cái trước/sau.
- Số dư khả dụng trước/sau.
- Khoản giữ chỗ và thời điểm tạo/giải phóng.
- Tài khoản chuyển tiền chờ, clearing, Nostro hoặc tài khoản trung gian liên quan.
- Bút toán đảo, hoàn trả hoặc điều chỉnh.
- Phí/thuế đã thu, đang giữ hoặc chờ điều chỉnh.

Mỗi biến động số dư cần nối với mã giao dịch. Nếu sao kê có dòng Ghi Nợ nhưng không tìm được bút toán, đó là ngoại lệ cần điều tra. Nếu bút toán đã có nhưng trạng thái gửi chưa rõ, không được kết luận giao dịch đã hoàn tất.

### 6.4. Nhật ký hệ thống và bằng chứng phát hành

Thu thập:

- Sự kiện đưa lệnh vào hàng đợi.
- Mã thông điệp được tạo.
- Thời điểm gửi ra ngoài.
- Kết quả gửi ở tầng kết nối/gateway.
- Phản hồi tiếp nhận/từ chối từ hệ thống thanh toán.
- Mã phiên, mã lô và số thứ tự thông điệp.
- Nhật ký retry và kết quả của từng lần thử.
- Lỗi kỹ thuật, timeout và thời điểm phục hồi.

Phải phân biệt “đã tạo thông điệp”, “đã gửi khỏi hệ thống nội bộ”, “đã được gateway chấp nhận” và “bên ngoài đã tiếp nhận”. Một bản ghi ứng dụng báo thành công không thay thế bằng chứng của hệ thống thanh toán nếu hai tầng có thể thất bại độc lập.

## 7. Bằng chứng từ hệ thống thanh toán và ngân hàng khác

### 7.1. Dữ liệu clearing/thanh toán

Tra cứu:

- Mã giao dịch và mã tham chiếu của mạng thanh toán.
- Thông điệp phát hành và thời điểm.
- Trạng thái tiếp nhận, từ chối, quyết toán hoặc trả lại.
- Ngân hàng gửi, ngân hàng nhận và ngân hàng trung gian.
- Số tiền, loại tiền và ngày giá trị.
- Mã lý do từ chối/hoàn trả.
- Mã lô hoặc mã phiên thanh toán.
- Kết quả đối chiếu của ngân hàng gửi với hệ thống thanh toán.

Nếu kênh không cung cấp trạng thái người hưởng đã được ghi Có, phải ghi rõ giới hạn này. “Đã quyết toán giữa các ngân hàng” không phải lúc nào cũng đồng nghĩa “người hưởng đã nhìn thấy tiền trong tài khoản”.

### 7.2. Điện tra soát và phản hồi ngân hàng nhận

Khi cần, ngân hàng gửi yêu cầu xác minh tới ngân hàng nhận hoặc ngân hàng trung gian theo kênh và quy tắc áp dụng. Hồ sơ cần lưu:

- Nội dung yêu cầu gửi đi.
- Mã tham chiếu và mã thông điệp.
- Thời điểm gửi, bên nhận và kênh.
- Câu hỏi cụ thể cần xác minh.
- Phản hồi nhận được và thời điểm.
- Tệp/chứng từ đính kèm.
- Các lần nhắc lại và lý do.

Không coi trạng thái “đã gửi yêu cầu tra soát” là kết quả tra soát. Chỉ khi có phản hồi đủ căn cứ hoặc bằng chứng độc lập mới kết luận được câu hỏi.

### 7.3. Mã theo dõi quốc tế

Với giao dịch quốc tế sử dụng mạng SWIFT và có mã UETR, mã này có thể hỗ trợ theo dõi trạng thái qua các ngân hàng tham gia. Cần lưu UETR đúng từ thông điệp và liên kết với mã lệnh nội bộ.

Không phải mọi chuyển tiền quốc tế đều có cùng loại mã hoặc cùng mức độ tracking. Nếu tuyến không hỗ trợ UETR hoặc khách hàng không được cung cấp mã này, sử dụng mã tham chiếu thực tế và thông điệp của tuyến; không tự tạo mã thay thế.

### 7.4. Chứng từ ngân hàng nhận

Nếu vấn đề là người hưởng chưa nhận hoặc nhận thiếu, bằng chứng mạnh có thể gồm:

- Xác nhận ngân hàng nhận đã ghi Có tài khoản người hưởng.
- Ngày, loại tiền và số tiền ghi Có.
- Phí bị khấu trừ trước/sau ghi Có.
- Tỷ giá quy đổi nếu khác loại tiền.
- Mã tham chiếu hiển thị trên tài khoản nhận.
- Thông báo từ chối/hoàn trả nếu tài khoản không nhận được tiền.

Nếu ngân hàng nhận xác nhận đã ghi Có nhưng người hưởng không thấy, cần kiểm tra tài khoản cụ thể, giao dịch bị giữ tại ngân hàng nhận, quy tắc hiển thị sao kê và quyền tra cứu. Không yêu cầu ngân hàng gửi ghi Có lại lần nữa chỉ vì người hưởng chưa nhận ra dòng giao dịch.

## 8. Bằng chứng theo từng loại sự cố

### 8.1. Người hưởng chưa nhận tiền

Hồ sơ cần:

- Lệnh gốc và xác nhận khách hàng.
- Bút toán Ghi Nợ tài khoản nguồn.
- Trạng thái gửi, mã thông điệp và phản hồi clearing.
- Tracking hoặc phản hồi ngân hàng trung gian/ngân hàng nhận.
- Sao kê/giấy báo Có của người hưởng nếu có thể thu thập.
- Ngày giá trị và thời gian xử lý dự kiến.

Câu hỏi phải trả lời:

1. Ngân hàng đã chấp nhận lệnh chưa?
2. Tiền đã bị giữ hay ghi Nợ?
3. Thông điệp đã rời ngân hàng gửi chưa?
4. Ngân hàng nhận đã tiếp nhận, quyết toán hoặc ghi Có chưa?
5. Có thông báo từ chối/hoàn trả không?
6. Nếu chưa rõ, khoản tiền đang ở tài khoản nào hoặc trạng thái nào?

### 8.2. Ghi Nợ hai lần hoặc nghi trùng giao dịch

Thu thập:

- Hai dòng sao kê và hai mã bút toán.
- Mã lệnh khách hàng, mã nội bộ và mã thông điệp.
- Nội dung, người hưởng, số tiền và thời điểm của từng lệnh.
- Nhật ký retry/timeout.
- Hai chỉ thị và hai bộ phê duyệt nếu có.
- Kết quả thanh toán của từng mã.

Phải phân biệt:

- **Một lệnh retry:** cùng mã tham chiếu và cùng nội dung, được gửi lại do mất phản hồi; chỉ được có một hiệu ứng ghi sổ/thanh toán.
- **Hai lệnh độc lập:** hai chỉ thị có mã riêng, được khách hàng tạo và phê duyệt riêng; có thể cùng số tiền và cùng người hưởng.
- **Ghi sổ lặp:** một chỉ thị nhưng có hai bút toán Ghi Nợ hoặc hai thông điệp thanh toán cùng nghĩa vụ; cần điều tra và điều chỉnh.

Không kết luận trùng chỉ dựa vào hai số tiền giống nhau. Cũng không kết luận hai giao dịch độc lập chỉ vì mã tham chiếu khác nhau; cần kiểm tra chỉ thị và căn cứ kinh tế.

### 8.3. Chuyển nhầm người hưởng

Thu thập:

- Thông tin người hưởng khách hàng nhập ban đầu.
- Phiên bản lệnh cuối đã được xác nhận.
- Nhật ký sửa lệnh và phê duyệt lại.
- Thông điệp thực tế phát hành.
- Tài khoản người hưởng và ngân hàng nhận.
- Phản hồi ngân hàng nhận về tình trạng tiền.
- Yêu cầu recall và phản hồi nếu đã gửi.

Phải xác định lỗi phát sinh ở đâu:

- Khách hàng nhập sai nhưng xác nhận đúng dữ liệu hiển thị.
- Ngân hàng thay đổi sai dữ liệu khi xử lý.
- Dữ liệu đúng nhưng định tuyến sai.
- Ngân hàng nhận ghi Có sai tài khoản.

Biện pháp thu hồi phụ thuộc trạng thái và sự hợp tác của ngân hàng nhận/người hưởng. Không cam kết chắc chắn thu hồi nếu tiền đã được ghi Có và không còn nằm trong quyền kiểm soát của ngân hàng.

### 8.4. Sai số tiền hoặc sai loại tiền

Thu thập:

- Số tiền/loại tiền trên lệnh gốc.
- Số tiền/loại tiền trên thông điệp phát hành.
- Tỷ giá đã báo và đã chốt.
- Phí và cách chịu phí.
- Bút toán tài khoản nguồn.
- Số tiền ngân hàng nhận ghi Có.
- Chứng từ quy đổi/điều chỉnh nếu có.

Phải tách chênh lệch do tỷ giá, phí, thay đổi lệnh, quy đổi ở ngân hàng nhận và lỗi nhập liệu. Không dùng một phép trừ số học giữa hai loại tiền khác nhau để kết luận thiếu tiền.

### 8.5. Phí bị khấu trừ không rõ

Thu thập:

- Lựa chọn OUR/SHA/BEN trên lệnh gốc.
- Biểu phí và phiên bản có hiệu lực.
- Phí ngân hàng gửi đã thu.
- Debit advice hoặc thông báo phí của ngân hàng trung gian.
- Phí ngân hàng nhận.
- Số tiền phát hành và số tiền người hưởng nhận.
- Thỏa thuận bên chịu phí.

Không tự gán toàn bộ chênh lệch là phí trung gian nếu chưa có chứng từ. Nếu khách hàng chọn OUR nhưng người hưởng nhận thiếu, cần xác định khoản phí có nằm trong phạm vi ngân hàng đã cam kết bao phủ không.

### 8.6. Giao dịch bị trả lại

Thu thập:

- Mã lệnh gốc và thông điệp trả lại.
- Mã lý do return/reject.
- Số tiền và loại tiền thực tế quay về.
- Ngày ngân hàng gửi nhận tiền hoàn.
- Phí không hoàn/được hoàn.
- Tỷ giá áp dụng khi hoàn trả.
- Bút toán ghi Có lại tài khoản khách hàng.

Không mặc định số tiền hoàn trả bằng số tiền Ghi Nợ ban đầu. Nếu phí không được hoàn hoặc có chênh lệch tỷ giá, số tiền ròng ghi Có lại có thể khác. Cần giải thích từng cấu phần.

### 8.7. Hủy hoặc thu hồi lệnh

Thu thập:

- Yêu cầu hủy của khách hàng và thời điểm.
- Trạng thái lệnh tại thời điểm nhận yêu cầu.
- Bằng chứng lệnh chưa gửi hoặc mã thông điệp đã phát hành.
- Yêu cầu recall gửi ra ngoài và phản hồi.
- Tiền đã bị giữ/ghi Nợ hay chưa.
- Bút toán giải phóng/đảo/hoàn trả.

Nếu lệnh chưa gửi, có thể xử lý hủy nội bộ theo quyền. Nếu đã gửi, phải phân biệt yêu cầu recall với kết quả thu hồi thành công. Chỉ ghi Có lại khách hàng khi có căn cứ tiền đã được trả về hoặc bút toán điều chỉnh hợp lệ.

### 8.8. Lô chuyển tiền/chi lương có khoản ngoại lệ

Thu thập:

- Phần đầu lô và phiên bản được phê duyệt.
- Danh sách từng khoản và mã tham chiếu.
- Tổng số lượng/tổng tiền cấp lô.
- Trạng thái gửi và kết quả từng khoản.
- Khoản nào đã Ghi Nợ, khoản nào còn giữ.
- Báo cáo clearing/return của từng thành viên.
- Lịch sử retry cấp lô và cấp khoản.

Không tra soát chỉ theo tổng lô. Phải xác định chính xác khoản nào thành công, khoản nào bị từ chối và khoản nào chưa rõ kết quả.

## 9. Phân biệt bằng chứng và mức độ kết luận

Không phải mọi nguồn bằng chứng đều có giá trị như nhau. Cần xem nguồn, thời điểm, tính toàn vẹn và mối liên hệ với giao dịch.

| Nguồn bằng chứng | Có thể chứng minh | Không tự chứng minh |
|---|---|---|
| Ảnh chụp màn hình khách hàng | Thông tin khách hàng nhìn thấy tại thời điểm chụp | Trạng thái backend hoặc kết quả bên ngoài hiện tại |
| Biên nhận tiếp nhận | Ngân hàng/kênh đã nhận yêu cầu | Lệnh đã được chấp nhận, gửi hoặc người hưởng đã nhận |
| Nhật ký xác thực/phê duyệt | Người dùng và kết quả xác thực/phê duyệt được ghi nhận | Thanh toán đã được bên ngoài tiếp nhận |
| Bản ghi lệnh gốc | Chỉ thị và nội dung khách hàng xác nhận | Lệnh đã được phát hành đúng |
| Bút toán sổ tài khoản | Tài khoản khách hàng đã bị Ghi Nợ/Ghi Có theo bút toán | Tiền đã được ngân hàng nhận ghi Có |
| Nhật ký phát hành | Thông điệp đã được tạo/gửi ở tầng được ghi nhận | Bên ngoài đã quyết toán nếu chưa có phản hồi |
| Xác nhận clearing | Trạng thái theo phạm vi hệ thống thanh toán | Người hưởng chắc chắn đã nhìn thấy tiền trong tài khoản |
| Xác nhận ngân hàng nhận | Kết quả tiếp nhận/ghi Có theo thông tin được xác nhận | Mọi khoản phí hoặc giao dịch sau đó trên tài khoản người hưởng |
| Sao kê người hưởng | Dòng tiền ghi Có/khấu trừ hiển thị trên tài khoản đó | Nguyên nhân nội bộ ở ngân hàng gửi |
| Debit advice ngân hàng đại lý | Khoản phí/ghi nợ đã được ngân hàng đại lý thông báo | Tự động xác định bên chịu phí theo hợp đồng |

### 9.1. Mức độ kết luận

Hồ sơ có thể được kết luận theo các mức:

- **Đã xác minh bằng dữ liệu nội bộ:** xác nhận được lệnh, quyền, bút toán và trạng thái nội bộ.
- **Đã xác minh gửi ra ngoài:** có bằng chứng phát hành và mã tham chiếu bên ngoài.
- **Đã xác minh bên ngoài tiếp nhận/quyết toán:** có phản hồi tương ứng từ hệ thống thanh toán.
- **Đã xác minh người hưởng được ghi Có:** có xác nhận đáng tin cậy từ ngân hàng nhận hoặc chứng từ tài khoản người hưởng.
- **Chưa đủ bằng chứng:** còn thiếu phản hồi hoặc chứng từ cần thiết; phải nêu rõ điều gì chưa thể kết luận.

Không nâng mức kết luận vượt quá phạm vi bằng chứng. Nếu chỉ có xác nhận clearing, không viết “người hưởng đã nhận đủ” khi chưa có dữ liệu ghi Có.

## 10. Dòng thời gian và chuỗi bảo toàn bằng chứng

### 10.1. Lập timeline

Hồ sơ cần ghi các mốc:

- Khách hàng tạo lệnh.
- Khách hàng xác thực và hoàn tất phê duyệt.
- Ngân hàng tiếp nhận và chấp nhận.
- Khoản giữ được tạo hoặc bút toán Ghi Nợ phát sinh.
- Thông điệp được tạo.
- Thông điệp được gửi.
- Hệ thống thanh toán/ngân hàng nhận tiếp nhận.
- Quyết toán hoặc ghi Có người hưởng.
- Phản hồi từ chối/hoàn trả.
- Khách hàng yêu cầu tra soát/hủy.
- Ngân hàng gửi yêu cầu tra soát và nhận phản hồi.
- Bút toán điều chỉnh/hoàn trả.
- Hồ sơ được kết luận và đóng.

Mỗi mốc cần có timestamp, múi giờ, nguồn dữ liệu, mã tham chiếu và trạng thái. Với giao dịch xuyên múi giờ, phải lưu múi giờ hoặc chuẩn thời gian gốc; không so sánh thời điểm chỉ bằng chuỗi giờ địa phương.

### 10.2. Bảo toàn bản gốc

Khi thu thập chứng từ:

- Giữ nguyên bản ghi gốc và phiên bản tại thời điểm phát sinh.
- Lưu bản sao phục vụ tra soát, ghi nguồn và thời điểm thu thập.
- Không sửa nội dung thông điệp hoặc ảnh chụp để “làm rõ”.
- Ghi nhận người tải, người xem, người trích xuất và nơi lưu.
- Nếu có điều chỉnh, tạo bản ghi bổ sung, không ghi đè bằng chứng cũ.
- Hạn chế quyền truy cập theo nhiệm vụ.

Với tệp lô, thông điệp thanh toán hoặc sao kê, cần giữ được mối liên hệ giữa bản gốc, phiên bản đã phê duyệt và dữ liệu thực tế được phát hành. Nếu chuyển đổi định dạng để xem, lưu thông tin về nguồn và cách chuyển đổi theo quy trình của ngân hàng.

### 10.3. Bằng chứng và dữ liệu nhạy cảm

Hồ sơ có thể chứa số tài khoản, tên người hưởng, thông tin lương, mục đích thanh toán và dữ liệu định danh. Chỉ thu thập phần cần thiết cho vụ việc. Khi gửi yêu cầu cho ngân hàng khác, không đưa thông tin nhân sự hoặc giao dịch không liên quan.

Bản sao cung cấp cho khách hàng cần che thông tin của bên thứ ba theo quy định. Người được ủy quyền xem giao dịch của doanh nghiệp chỉ được nhận dữ liệu trong phạm vi ủy quyền.

## 11. Quy trình mở và xử lý hồ sơ tra soát

### 11.1. Tiếp nhận

1. Xác định người yêu cầu và quyền yêu cầu.
2. Ghi nhận nội dung phản ánh, kết quả khách hàng mong muốn và thời điểm.
3. Thu thập thông tin tối thiểu để định danh giao dịch.
4. Cấp mã hồ sơ tra soát và xác nhận đã tiếp nhận.
5. Thông báo phạm vi kiểm tra, kênh cập nhật và thời hạn dự kiến theo quy trình.

### 11.2. Phân loại và ưu tiên

Xác định:

- Loại giao dịch và tuyến thanh toán.
- Lệnh đang chờ, đã gửi, đã quyết toán hay bị trả lại.
- Có nguy cơ tiếp tục phát sinh giao dịch trùng không.
- Tiền đã bị Ghi Nợ/Ghi Có hay mới giữ chỗ.
- Có yêu cầu recall khẩn cấp không.
- Có dấu hiệu gian lận, chuyển nhầm hoặc tài khoản bị chiếm quyền không.
- Có nhiều khoản trong lô bị ảnh hưởng không.

Các dấu hiệu có nguy cơ mất tiền hoặc thu hồi giảm dần theo thời gian cần được chuyển cấp theo chính sách. Không tự áp dụng thời hạn hay mức ưu tiên chung cho mọi ngân hàng.

### 11.3. Thu thập bằng chứng nội bộ

Tra cứu lệnh gốc, quyền, hạn mức, số dư, bút toán, khoản giữ, nhật ký phát hành và lịch sử retry. Đối chiếu dữ liệu giữa kênh khách hàng, hệ thống thanh toán và sổ kế toán.

### 11.4. Gửi yêu cầu ra bên ngoài

Nếu cần xác nhận từ ngân hàng nhận, ngân hàng trung gian hoặc hệ thống thanh toán:

- Dùng mã tham chiếu đúng.
- Đặt câu hỏi cụ thể, không chỉ gửi mô tả chung.
- Cung cấp số tiền, loại tiền, ngày giá trị và mã theo dõi cần thiết.
- Đính kèm bằng chứng phù hợp và được phép chia sẻ.
- Ghi nhận thời điểm gửi và thời hạn phản hồi theo quy tắc tuyến.
- Theo dõi các lần nhắc lại và phản hồi.

### 11.5. Đánh giá kết quả

Đối chiếu câu trả lời bên ngoài với dữ liệu nội bộ. Nếu mâu thuẫn, không chọn một nguồn tùy ý; phải xác định khác biệt do thời điểm, múi giờ, mã tham chiếu, tài khoản nhận hay trạng thái trung gian.

### 11.6. Xử lý tài chính

Chỉ thực hiện ghi Có lại, ghi Nợ bổ sung, giải phóng giữ chỗ, thu hồi hoặc điều chỉnh phí khi có căn cứ. Mỗi bút toán phải liên kết với lệnh gốc, mã hồ sơ và phê duyệt theo thẩm quyền.

### 11.7. Trả lời và đóng hồ sơ

Kết luận cần nêu:

- Điều đã xác minh.
- Bằng chứng chính và phạm vi của bằng chứng.
- Trạng thái cuối của lệnh.
- Số tiền đã ghi Nợ/Ghi Có và khoản phí/hoàn trả.
- Biến động số dư liên quan.
- Hành động đã thực hiện hoặc việc còn chờ.
- Lý do đóng hồ sơ hoặc điều kiện mở lại.

Không đóng hồ sơ chỉ vì đã gửi điện tra soát. Nếu chưa có phản hồi cần thiết, trạng thái phải là đang chờ/đang tra soát theo chính sách.

## 12. Đối chiếu bút toán và số dư trong hồ sơ

### 12.1. Lệnh đã giữ chỗ nhưng chưa ghi sổ

Ví dụ tài khoản nguồn có số dư sổ cái 40.000.000 đồng. Lệnh chuyển 12.000.000 đồng và phí dự kiến 5.500 đồng được chấp nhận và giữ chỗ:

~~~text
Số dư sổ cái:       40.000.000
Khoản giữ:          12.005.500
Số dư khả dụng:     27.994.500
~~~

Nếu khách hàng tra soát vì chưa nhận tiền, hồ sơ phải xác nhận lệnh chưa ghi Nợ và chưa gửi ra ngoài. Nếu lệnh bị hủy hợp lệ, giải phóng 12.005.500 đồng; số dư sổ cái vẫn 40.000.000 đồng.

Không ghi Có lại 12.000.000 đồng vì chưa có bút toán Ghi Nợ. Làm vậy sẽ tăng số dư khách hàng sai.

### 12.2. Đã Ghi Nợ nhưng chưa rõ đã gửi chưa

Giả sử ngân hàng ghi Nợ 12.000.000 đồng và phí 5.500 đồng, đối ứng vào tài khoản chuyển tiền chờ xử lý:

~~~text
Nợ  Tiền gửi khách hàng                 12.000.000
Có  Tài khoản chuyển tiền chờ gửi        12.000.000

Nợ  Tiền gửi khách hàng                      5.500
Có  Thu nhập phí/thuế theo quy định           5.500
~~~

Số dư sổ cái giảm 12.005.500 đồng. Nếu chưa có bằng chứng gửi, tiền chuyển vẫn cần được đối chiếu với tài khoản chờ. Không tự ghi Có khách hàng chỉ vì gateway timeout; trước hết phải xác định thông điệp đã rời ngân hàng chưa.

### 12.3. Đã gửi và được bên ngoài tiếp nhận

Khi lệnh được phát hành, khoản chờ có thể được tái phân loại sang clearing:

~~~text
Nợ  Tài khoản chuyển tiền chờ gửi
Có  Tài khoản thanh toán/clearing phải trả
~~~

Đây là thay đổi phân loại nghĩa vụ nội bộ, không phải ghi Nợ khách hàng lần thứ hai. Khi clearing được quyết toán, ghi giảm tài khoản phải trả và ghi giảm tài khoản thanh toán tương ứng theo mô hình kế toán.

### 12.4. Giao dịch bị trả lại

Khi ngân hàng nhận trả lại tiền và ngân hàng gửi đã thực nhận:

~~~text
Nợ  Tài khoản thanh toán/clearing nhận hoàn
Có  Tiền gửi khách hàng hoặc tài khoản hoàn trả chờ xử lý
~~~

Tài khoản thực tế phụ thuộc thời điểm và quy tắc hạch toán. Nếu phí hoặc chênh lệch tỷ giá không được hoàn, phải ghi nhận riêng. Không ghi Có khách hàng trước khi có căn cứ tiền hoàn về hoặc quyết định điều chỉnh hợp lệ.

### 12.5. Bút toán bị ghi trùng

Nếu một lệnh duy nhất có hai bút toán Ghi Nợ, cần xác định bút toán nào là đúng, khoản nào đã được chuyển ra ngoài và khoản nào còn ở tài khoản chờ. Bút toán điều chỉnh phải đảo đúng phần ghi thừa; không đảo cả giao dịch gốc nếu một lần thanh toán đã thực sự hoàn tất.

## 13. Phân biệt retry cùng lệnh với hai lệnh hợp lệ

### 13.1. Dấu hiệu của một lệnh retry

Một lần gửi lại thường có:

- Cùng mã tham chiếu khách hàng hoặc khóa idempotency theo quy tắc kênh.
- Cùng tài khoản nguồn.
- Cùng người thụ hưởng và ngân hàng nhận.
- Cùng số tiền, loại tiền, ngày giá trị và nội dung.
- Có nhật ký timeout/mất phản hồi hoặc retry.
- Không có chỉ thị và phê duyệt độc lập thứ hai.

Khi các dữ kiện này khớp, cần tra cứu lệnh gốc và trả trạng thái hiện tại. Không tạo thêm khoản giữ, bút toán Ghi Nợ hoặc thông điệp thanh toán.

### 13.2. Dấu hiệu của hai lệnh độc lập

Hai lệnh có thể cùng tài khoản, cùng số tiền và cùng người hưởng nhưng là hai nghĩa vụ riêng nếu:

- Có hai chỉ thị được tạo riêng.
- Có mã tham chiếu riêng.
- Có xác thực/phê duyệt riêng theo ma trận.
- Có mục đích, hóa đơn hoặc kỳ thanh toán riêng khi phù hợp.
- Cả hai đều vượt qua kiểm tra số dư và hạn mức tại thời điểm chấp nhận.

Ví dụ doanh nghiệp trả hai hóa đơn khác nhau, mỗi hóa đơn 8.000.000 đồng cho cùng nhà cung cấp. Hai dòng Ghi Nợ là hợp lệ nếu có hai lệnh riêng được phê duyệt.

### 13.3. Bảng so sánh

| Tiêu chí | Retry cùng lệnh | Hai lệnh độc lập |
|---|---|---|
| Chỉ thị | Một chỉ thị, truyền lại | Hai chỉ thị riêng |
| Mã tham chiếu | Cùng mã theo quy tắc | Mã riêng |
| Nội dung | Cùng dữ liệu | Có thể giống hoặc khác, nhưng phải có căn cứ riêng |
| Phê duyệt | Một bộ phê duyệt của lệnh gốc | Phê duyệt riêng cho từng lệnh nếu yêu cầu |
| Tác động số dư | Chỉ một lần | Mỗi lệnh tạo một tác động nếu được chấp nhận |
| Thông điệp gửi | Không phát hành lặp cùng nghĩa vụ | Mỗi lệnh có thông điệp/kết quả riêng |
| Xử lý tra soát | Tra cứu và trả trạng thái lệnh gốc | Đối chiếu từng lệnh độc lập |

Không kết luận hai lệnh là retry chỉ vì số tiền và người hưởng giống nhau. Cũng không kết luận độc lập chỉ vì mã khác nếu một lệnh mới được tạo do kênh tự động tạo lại sau timeout mà không có chỉ thị thứ hai của khách hàng.

## 14. Bằng chứng về phí, tỷ giá và số tiền người hưởng

Khi khách hàng cho rằng người hưởng nhận thiếu, hồ sơ cần tách:

- Số tiền lệnh gốc.
- Số tiền bị Ghi Nợ tài khoản nguồn.
- Số tiền ngân hàng phát hành.
- Phí ngân hàng gửi.
- Phí ngân hàng trung gian.
- Phí ngân hàng nhận.
- Tỷ giá ngân hàng gửi và tỷ giá ngân hàng nhận nếu có quy đổi.
- Số tiền thực tế người hưởng được Ghi Có.

### 14.1. OUR/SHA/BEN

Lựa chọn OUR/SHA/BEN phải được lấy từ lệnh gốc đã xác nhận và đối chiếu với thông điệp phát hành. Không dùng lựa chọn trên màn hình hiện tại nếu lệnh đã được sửa.

- OUR: kiểm tra phạm vi phí người gửi đã đồng ý chịu, phí đã thu trước và khoản phí thực tế trên tuyến.
- SHA: xác định phí ngân hàng gửi và các khoản bị khấu trừ từ số tiền chuyển.
- BEN: xác định khoản phí bị khấu trừ từ tiền người hưởng và cách sản phẩm định nghĩa số tiền nhập.

### 14.2. Chứng cứ phí

Có thể gồm biểu phí, chứng từ thu phí, debit advice của ngân hàng đại lý, thông báo phí ngân hàng nhận, dữ liệu tài khoản Nostro và giấy báo Có của người hưởng.

Không lấy chênh lệch giữa số tiền gửi và số tiền người hưởng nhận rồi tự gán cho phí trung gian. Nếu thiếu chứng từ, kết luận phải nêu “chưa xác định được cấu phần chênh lệch”.

### 14.3. Chênh lệch tỷ giá

Nếu lệnh phát hành USD nhưng tài khoản người hưởng là EUR, phải có dữ liệu:

- Số USD phát hành.
- Số USD ngân hàng nhận thực nhận.
- Tỷ giá quy đổi sang EUR.
- Phí quy đổi/ghi Có.
- Số EUR thực tế được ghi Có.

Không dùng tỷ giá VND/USD của ngân hàng gửi để suy ra số EUR cuối cùng. Nếu không có sao kê người hưởng hoặc xác nhận ngân hàng nhận, chỉ kết luận được số tiền phát hành và trạng thái tuyến đã biết.

## 15. Thời hạn, SLA và quản lý hồ sơ tồn

Mỗi loại tra soát có thể có thời hạn khác nhau theo kênh thanh toán, hợp đồng và quy định. Ngân hàng cần cấu hình thời hạn tiếp nhận, thời gian phản hồi nội bộ, thời hạn gửi yêu cầu đối tác, nhắc lại và kết luận.

Hồ sơ cần theo dõi:

- Ngày giờ tiếp nhận.
- Ngày giờ phân công.
- Hạn hoàn tất bước xác minh nội bộ.
- Hạn gửi yêu cầu bên ngoài.
- Hạn nhắc lại.
- Hạn cập nhật khách hàng.
- Ngày nhận phản hồi.
- Ngày quyết định điều chỉnh tài chính.
- Ngày đóng hồ sơ.

Không dùng một SLA chung cho mọi tuyến hoặc mọi nguyên nhân. Hồ sơ liên ngân hàng trong nước, quốc tế, thẻ, chuyển theo lô và yêu cầu recall có thể có lịch xử lý khác nhau.

### 15.1. Cập nhật khách hàng

Khi chưa có kết quả cuối, cần thông báo:

- Ngân hàng đã xác minh được điều gì.
- Phần nào đang chờ hệ thống/ngân hàng khác phản hồi.
- Tiền đang ở trạng thái giữ, đã Ghi Nợ, đã gửi hay đang hoàn trả.
- Thời điểm cập nhật tiếp theo dự kiến.
- Thông tin khách hàng cần bổ sung nếu có.

Không hứa một ngày hoàn tiền nếu chưa xác nhận ngân hàng nhận đã trả tiền hoặc quy trình cho phép ngân hàng chủ động ứng trước.

### 15.2. Quản lý hồ sơ quá hạn

Hồ sơ quá hạn cần có:

- Lý do chưa kết luận.
- Bên đang giữ bước xử lý.
- Lần liên hệ gần nhất.
- Hành động tiếp theo và người chịu trách nhiệm.
- Mức độ ảnh hưởng đến khách hàng và số dư.
- Quyết định chuyển cấp.

Không đóng hồ sơ để làm giảm số lượng tồn khi chưa có kết quả hoặc chưa thông báo rõ giới hạn kết luận.

## 16. Tải cao, độ trễ và tính đúng của bằng chứng

Khi số lượng giao dịch và yêu cầu tra soát tăng cao, ngân hàng cần bảo đảm có thể tìm đúng hồ sơ nhanh mà không nhầm giao dịch, đồng thời giữ được bằng chứng và trạng thái tài chính nhất quán.

### 16.1. Chỉ số cần theo dõi

Theo dõi riêng:

- Thời gian tra cứu giao dịch theo mã tham chiếu.
- Thời gian truy xuất lệnh gốc và lịch sử phê duyệt.
- Thời gian lấy bút toán và lịch sử số dư.
- Thời gian tra cứu thông điệp gửi/nhận.
- Thời gian tạo hồ sơ và phân công.
- Thời gian gửi yêu cầu tra soát ra ngoài.
- Thời gian nhận phản hồi và cập nhật trạng thái.
- Thời gian đối soát và đóng hồ sơ.
- Tỷ lệ timeout, hồ sơ thiếu dữ liệu và hồ sơ quá SLA.

Theo dõi p50, p95, p99 theo kênh, loại giao dịch, ngân hàng đối tác, loại tiền và mức độ phức tạp. Mục tiêu cụ thể phải theo SLA của ngân hàng. Ví dụ minh họa: p95 tra cứu giao dịch nội bộ dưới 2 giây và p95 tạo hồ sơ tra soát dưới 5 giây; đây không phải chuẩn chung cho mọi ngân hàng.

### 16.2. Không đánh đổi tính đúng để tăng tốc

Ngân hàng cần bảo đảm:

- Một mã giao dịch tra cứu ra đúng một lệnh gốc hoặc danh sách xung đột được giải thích.
- Mỗi bút toán liên kết được với lệnh và tài khoản.
- Retry không tạo thêm bút toán hoặc thông điệp.
- Hai lệnh độc lập được giữ riêng.
- Bằng chứng không bị ghi đè bởi dữ liệu cập nhật sau đó.
- Trạng thái “đã gửi” có bằng chứng gửi; trạng thái “đã ghi Có” có bằng chứng phù hợp.
- Bút toán hoàn trả chỉ phát sinh theo số tiền thực nhận hoặc quyết định điều chỉnh hợp lệ.
- Hồ sơ chưa rõ kết quả không bị tự động đóng.

### 16.3. Giao dịch chưa rõ kết quả

Nếu timeout xảy ra tại bất kỳ chặng nào:

1. Giữ nguyên mã lệnh gốc và mã hồ sơ.
2. Tra cứu nhật ký ở tầng tiếp nhận, ghi sổ, gateway và hệ thống thanh toán.
3. Đối chiếu khoản giữ, bút toán và số dư.
4. Tra cứu mã thông điệp và phản hồi bên ngoài nếu đã phát hành.
5. Không gửi lại lệnh mới khi chưa xác định lệnh cũ đã được tiếp nhận hay chưa.
6. Không ghi Có lại khách hàng khi chưa có căn cứ hoàn trả.
7. Ghi nhận trạng thái chưa rõ và người chịu trách nhiệm.
8. Cập nhật hồ sơ khi có bằng chứng mới, giữ lại các phiên bản trước.

### 16.4. Đối soát cuối ngày

Các báo cáo cần phát hiện:

- Lệnh đã Ghi Nợ nhưng không có bằng chứng gửi.
- Thông điệp đã gửi nhưng không có bút toán tương ứng.
- Bên ngoài đã tiếp nhận nhưng trạng thái nội bộ vẫn là chờ gửi.
- Một mã có nhiều bút toán Ghi Nợ.
- Một lệnh retry tạo nhiều thông điệp.
- Hai lệnh độc lập bị gộp hoặc bị nhận nhầm là retry.
- Tiền hoàn đã về nhưng chưa Ghi Có lại khách hàng.
- Khách hàng đã được Ghi Có nhưng tiền chưa về và chưa có căn cứ ứng/điều chỉnh.
- Phí hoặc tỷ giá chưa đối chiếu được.
- Hồ sơ tra soát quá hạn hoặc không có người phụ trách.

Mỗi ngoại lệ phải có mã giao dịch, số tiền, loại tiền, trạng thái, tài khoản liên quan, mã hồ sơ, người phụ trách và hạn xử lý. Không sửa số dư trực tiếp để làm khớp báo cáo.

## 17. Ví dụ hồ sơ tra soát hoàn chỉnh

### 17.1. Tình huống

Công ty Sao Mai yêu cầu chuyển 18.500.000 đồng cho Nhà cung cấp An Phú theo hóa đơn AP-1287. Tài khoản nguồn bị Ghi Nợ ngày 10/12/2026. Người hưởng báo chưa nhận tiền vào ngày 11/12/2026.

Dữ liệu ban đầu:

| Trường | Giá trị minh họa |
|---|---|
| Mã lệnh nội bộ | FT261210001 |
| Tài khoản nguồn | 0123****678 |
| Người chuyển | Công ty Sao Mai |
| Người hưởng | Nhà cung cấp An Phú |
| Ngân hàng nhận | Ngân hàng B |
| Số tiền | 18.500.000 VND |
| Ngày giao dịch | 10/12/2026 |
| Ngày hạch toán | 10/12/2026 |
| Mã bút toán | JE-261210-8871 |
| Phản ánh khách hàng | Tài khoản nguồn đã Ghi Nợ, người hưởng chưa thấy tiền |
| Kết quả ban đầu | Chưa xác định trạng thái ghi Có tại ngân hàng nhận |

### 17.2. Hồ sơ mở

- Mã hồ sơ: INV-261211-0042.
- Người yêu cầu: đại diện Công ty Sao Mai có quyền tra soát.
- Nội dung: xác minh lệnh FT261210001 đã được ngân hàng gửi và ngân hàng B đã tiếp nhận/ghi Có chưa.
- Kết quả mong muốn: xác nhận trạng thái; nếu bị trả lại thì xác định số tiền hoàn và thời điểm ghi Có lại.
- Mức ưu tiên: theo chính sách đối với giao dịch doanh nghiệp và số tiền liên quan.
- Người phụ trách: bộ phận vận hành thanh toán.

### 17.3. Bằng chứng thu thập

| Bằng chứng | Nguồn | Kết quả minh họa |
|---|---|---|
| Lệnh gốc | Hệ thống ngân hàng điện tử | Đúng tài khoản, người hưởng, số tiền và nội dung AP-1287 |
| Phê duyệt | Nhật ký quyền doanh nghiệp | Người lập và người duyệt đúng ma trận |
| Bút toán | Sổ tài khoản/sổ cái | Có một bút toán Ghi Nợ 18.500.000 đồng |
| Số dư | Hệ thống tài khoản | Số dư giảm đúng số tiền |
| Thông điệp gửi | Gateway thanh toán | Có mã tham chiếu ngoài và thời điểm phát hành |
| Clearing | Hệ thống thanh toán | Đã tiếp nhận, chưa có trạng thái cuối tại thời điểm tra cứu |
| Ngân hàng nhận | Điện tra soát | Đang xác minh tài khoản thụ hưởng |
| Khách hàng | Sao kê người hưởng đã che dữ liệu không liên quan | Chưa thấy dòng Ghi Có trong khoảng thời gian cung cấp |

### 17.4. Kết luận tạm thời

Ngân hàng có thể xác nhận:

- Lệnh gốc hợp lệ theo hồ sơ và quyền đã tra cứu.
- Tài khoản nguồn đã bị Ghi Nợ một lần.
- Thông điệp đã được phát hành và hệ thống thanh toán đã tiếp nhận.
- Chưa có bằng chứng xác nhận ngân hàng B đã Ghi Có tài khoản người hưởng.

Không được kết luận giao dịch thất bại hoặc tiền đã mất. Hồ sơ tiếp tục chờ phản hồi ngân hàng B. Không gửi lại lệnh và không ghi Có lại tài khoản nguồn ở thời điểm này.

### 17.5. Kết luận sau khi có phản hồi

Giả sử ngân hàng B xác nhận tài khoản người hưởng không hợp lệ và đã trả lại 18.500.000 đồng. Ngân hàng gửi nhận đủ tiền hoàn ngày 12/12/2026, không có phí bị khấu trừ.

Sau khi đối chiếu tiền thực nhận và bút toán hoàn:

~~~text
Nợ  Tài khoản thanh toán/clearing nhận hoàn       18.500.000
Có  Tiền gửi khách hàng - Công ty Sao Mai         18.500.000
~~~

Số dư tài khoản nguồn được khôi phục 18.500.000 đồng. Hồ sơ ghi nhận lý do hoàn trả, phản hồi ngân hàng B, ngày tiền về và mã bút toán Ghi Có. Nếu có phí không được hoàn, phải ghi nhận và giải thích riêng.

## 18. Mẫu cấu trúc bản ghi hồ sơ tra soát

Ví dụ dưới đây minh họa các nhóm trường; ngân hàng có thể điều chỉnh tên trường theo hệ thống và chính sách:

~~~yaml
case:
  case_id: INV-261211-0042
  received_at: "2026-12-11T09:30:00+07:00"
  channel: corporate_banking
  requester:
    customer_name: "Cong ty Sao Mai"
    cif: "CIF-MOCK-001"
    authority_verified: true
  issue:
    category: beneficiary_not_received
    description: "Nguoi huong chua thay tien"
    requested_outcome: "Xac nhan trang thai va xu ly neu bi tra lai"
  transaction:
    internal_reference: FT261210001
    source_account_masked: "0123****678"
    beneficiary_name: "Nha cung cap An Phu"
    beneficiary_bank: "Ngan hang B"
    amount: 18500000
    currency: VND
    booking_date: "2026-12-10"
    value_date: "2026-12-10"
  evidence:
    - type: original_instruction
      source: corporate_banking
      status: verified
    - type: debit_posting
      source: core_banking
      status: verified
    - type: external_message
      source: payment_gateway
      status: sent
    - type: clearing_status
      source: payment_network
      status: accepted_pending_final
  investigation:
    owner: payment_operations
    next_action: "Await beneficiary_bank response"
    next_update_due: "2026-12-12T15:00:00+07:00"
    conclusion: pending
~~~

Không lưu thông tin định danh thật, mật khẩu, mã xác thực hoặc dữ liệu nhạy cảm không cần thiết trong bản ghi ví dụ. Trạng thái và trường cụ thể phải theo từ điển dữ liệu của ngân hàng; ví dụ YAML không phải chuẩn trao đổi bắt buộc.

## 19. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí sau kiểm tra hồ sơ tra soát có đủ thông tin để tìm đúng giao dịch, thu thập đúng bằng chứng, xác định tác động số dư và kết luận trong phạm vi chứng cứ. Thời hạn, thẩm quyền và mẫu chứng từ thực tế phải theo quy định và chính sách ngân hàng.

### 19.1. Mở hồ sơ và định danh

1. **Mã hồ sơ duy nhất:** Mỗi yêu cầu tra soát có mã hồ sơ và thời điểm tiếp nhận.
2. **Đúng người yêu cầu:** Hồ sơ xác minh chủ tài khoản hoặc người đại diện có quyền yêu cầu.
3. **Định danh giao dịch:** Hồ sơ có đủ mã tham chiếu hoặc tổ hợp dữ liệu để tìm đúng lệnh.
4. **Đủ thông tin tiền:** Số tiền, loại tiền, tài khoản nguồn, người hưởng và ngân hàng nhận được lưu.
5. **Phân loại rõ:** Vấn đề được phân loại như chưa nhận, ghi Nợ trùng, sai người, sai tiền, phí, hoàn trả hoặc hủy.
6. **Yêu cầu cụ thể:** Hồ sơ ghi rõ câu hỏi cần xác minh và kết quả khách hàng mong muốn.
7. **Không gộp sai:** Nhiều giao dịch trong một hồ sơ vẫn có trạng thái và kết luận riêng.

### 19.2. Bằng chứng nội bộ và bên ngoài

8. **Lệnh gốc:** Có nội dung lệnh khách hàng đã xác nhận và lịch sử sửa.
9. **Quyền/phê duyệt:** Có người khởi tạo, xác thực, người duyệt và ma trận quyền tại thời điểm giao dịch.
10. **Hạn mức:** Có kết quả kiểm tra hạn mức và số dư tại thời điểm chấp nhận.
11. **Bút toán:** Có mã bút toán, tài khoản đối ứng, ngày hạch toán và biến động số dư.
12. **Giữ chỗ:** Có số tiền, thời điểm tạo và giải phóng khoản giữ.
13. **Bằng chứng gửi:** Trạng thái đã gửi có nhật ký phát hành và mã tham chiếu ngoài phù hợp.
14. **Bằng chứng clearing:** Phản hồi tiếp nhận/từ chối/quyết toán được lưu đúng nguồn.
15. **Bằng chứng ngân hàng nhận:** Nếu kết luận người hưởng đã được Ghi Có, có xác nhận phù hợp từ ngân hàng nhận hoặc chứng từ tài khoản người hưởng.
16. **Phí/tỷ giá:** Phí và tỷ giá có chứng từ hoặc nguồn xác nhận; không suy đoán từ chênh lệch.

### 19.3. Phân biệt giao dịch và xử lý tài chính

17. **Retry cùng lệnh:** Cùng mã và cùng nội dung được gửi lại chỉ tra cứu lệnh gốc; không tạo thêm bút toán hoặc thông điệp.
18. **Hai lệnh độc lập:** Hai chỉ thị có mã và phê duyệt riêng được đối chiếu riêng dù cùng số tiền/người hưởng.
19. **Ghi Nợ trùng:** Hai bút toán cùng một nghĩa vụ được phát hiện và điều tra; điều chỉnh chỉ đảo phần ghi thừa.
20. **Không hoàn tiền mù:** Không ghi Có lại khách hàng khi chưa có căn cứ tiền hoàn về hoặc quyết định điều chỉnh hợp lệ.
21. **Giữ chỗ:** Lệnh chưa ghi sổ bị hủy thì giải phóng giữ; không tạo Ghi Có giả.
22. **Hoàn trả:** Số tiền Ghi Có lại khớp tiền thực nhận và phí/tỷ giá được xử lý riêng.
23. **Liên kết giao dịch:** Mọi bút toán điều chỉnh/hoàn trả liên kết mã lệnh gốc và mã hồ sơ.
24. **Không xóa lịch sử:** Lệnh gốc, bút toán gốc và chứng từ gốc vẫn truy xuất được sau điều chỉnh.

### 19.4. Bảo toàn bằng chứng và quản lý hồ sơ

25. **Timeline:** Các mốc tạo, phê duyệt, ghi sổ, gửi, tiếp nhận, quyết toán và hoàn trả có thời điểm và múi giờ.
26. **Nguồn bằng chứng:** Mỗi chứng từ ghi nguồn, thời điểm thu thập và người truy xuất.
27. **Không ghi đè:** Bản gốc và lịch sử sửa/điều chỉnh được giữ lại.
28. **Bảo mật:** Thông tin cá nhân và tài khoản chỉ được thu thập/hiển thị theo quyền và mục đích.
29. **Phản hồi khách hàng:** Nội dung trả lời phân biệt điều đã xác minh và điều còn chờ.
30. **Đóng hồ sơ:** Chỉ đóng khi có kết luận hoặc lý do kết thúc theo chính sách; gửi điện tra soát chưa được coi là kết quả.

### 19.5. Tải cao, SLA và đối soát

31. **Độ trễ:** Có p50, p95, p99 cho tra cứu, tạo hồ sơ, truy xuất bằng chứng, gửi yêu cầu và cập nhật kết quả.
32. **Hồ sơ quá hạn:** Hồ sơ vượt SLA có người phụ trách, lý do, hành động tiếp theo và thời hạn mới.
33. **Giao dịch chưa rõ:** Timeout không tự động bị coi là thất bại; tra cứu nội bộ và bên ngoài trước retry/hủy/hoàn.
34. **Đối soát số dư:** Số dư sổ cái và khả dụng khớp với bút toán, giữ chỗ và hạn chế.
35. **Đối soát clearing:** Lệnh đã gửi có trạng thái/đối chiếu bên ngoài; lệnh chưa gửi không bị đánh dấu đã tiếp nhận.
36. **Đối soát retry:** Một lệnh retry không tạo hai lần Ghi Nợ hoặc hai lần phát hành.
37. **Đối soát hai lệnh:** Hai chỉ thị độc lập được theo dõi và hạch toán riêng.
38. **Đối soát hoàn trả:** Tiền hoàn về, phí, tỷ giá và Ghi Có lại khách hàng được liên kết đúng.
39. **Danh sách ngoại lệ:** Lệnh thiếu bút toán, bút toán thiếu thông điệp, phí chưa rõ và hồ sơ chờ quá hạn được liệt kê.
40. **Dấu vết:** Mọi thao tác, kết luận, phê duyệt và điều chỉnh có người thực hiện, thời điểm, lý do và mã tham chiếu.

## 20. Nguyên tắc vận hành xuyên suốt

Hồ sơ tra soát phải bắt đầu từ đúng lệnh gốc và theo dõi được toàn bộ tác động tài chính đến khi có kết quả. Cần phân biệt thông tin khách hàng cung cấp, bằng chứng nội bộ, bằng chứng phát hành, phản hồi clearing và xác nhận ngân hàng nhận. Mỗi nguồn chỉ chứng minh một phạm vi nhất định; kết luận không được vượt quá bằng chứng.

Ngân hàng phải tự thu thập nhật ký quyền, phê duyệt, bút toán, số dư, khoản giữ và trạng thái gửi mà mình quản lý. Chỉ yêu cầu khách hàng bổ sung chứng từ cần thiết, đặc biệt khi cần xác minh tài khoản người hưởng hoặc khoản phí/tỷ giá tại ngân hàng nhận. Bằng chứng cần được bảo toàn, có nguồn, thời điểm và quyền truy cập phù hợp.

Một lệnh gửi lại cùng mã không được tạo thêm hiệu ứng ghi sổ; hai lệnh độc lập cần được xác minh và đối chiếu riêng. Khi kết quả chưa rõ, không gửi lại, hủy hoặc hoàn tiền theo phỏng đoán. Phải tra cứu mã lệnh, thông điệp, clearing, bút toán và khoản tiền đang giữ. Trong tải cao, độ trễ xử lý hồ sơ phải đi cùng tính đúng của số dư, khả năng truy xuất bằng chứng và đối soát được từng giao dịch.
