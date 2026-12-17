# Hai bên cùng có giao dịch nhưng khác số tiền hoặc trạng thái

Đối soát giao dịch ngân hàng phải xác định được một chỉ thị thanh toán đã đi qua các bên liên quan như thế nào: ngân hàng gửi đã ghi Nợ bao nhiêu, hệ thống thanh toán đã quyết toán bao nhiêu, ngân hàng nhận đã ghi Có bao nhiêu và khoản phí/hoàn trả/điều chỉnh nào giải thích phần chênh lệch. Hai bên cùng nhìn thấy một giao dịch nhưng khác số tiền hoặc trạng thái chưa đủ để kết luận bên nào sai. Có thể có khác biệt do phí, thanh toán một phần, ngày giá trị, thời điểm chốt sổ, hoàn trả, chuyển đổi ngoại tệ hoặc cập nhật trạng thái chậm.

Mục tiêu là xác định đúng nghĩa vụ và dòng tiền cuối cùng, bảo vệ số dư khách hàng, ghi nhận đúng phí và khoản chờ, đồng thời giải quyết ngoại lệ có bằng chứng. Không tự điều chỉnh số tiền hoặc trạng thái chỉ để hai báo cáo khớp nhau.

Phạm vi bài gồm đối soát giữa ngân hàng gửi và ngân hàng nhận, giữa ngân hàng với hệ thống thanh toán/đối tác, và giữa giao dịch thanh toán với sổ chi tiết, sổ cái, sổ phụ. Trọng tâm là trường hợp hai bên đều có dấu vết giao dịch nhưng không thống nhất về số tiền hoặc trạng thái.

## 1. Đối soát đang so sánh những gì

Một giao dịch chuyển tiền có thể xuất hiện trong nhiều nguồn dữ liệu:

| Nguồn | Nội dung thể hiện | Ý nghĩa khi đối soát |
|---|---|---|
| Lệnh của khách hàng | Số tiền, đồng tiền, tài khoản nguồn, người nhận, mục đích, phí và ngày yêu cầu. | Chứng minh khách hàng đã chỉ thị điều gì và ai có quyền duyệt. |
| Core banking/sổ chi tiết | Ghi Nợ/Ghi Có tài khoản khách hàng, hold, phí, số dư và ngày giá trị. | Xác định ngân hàng đã tác động đến số dư khách hàng như thế nào. |
| Journal/GL | Các dòng Nợ/Có, tài khoản kế toán, kỳ và ngày ghi sổ. | Xác định giao dịch đã được hạch toán và phân loại ra sao. |
| Hệ thống thanh toán | Mã giao dịch, thông điệp gửi/nhận, trạng thái, số tiền, phí và thời điểm. | Xác định lệnh đã được tiếp nhận, từ chối, quyết toán hay trả lại theo tuyến. |
| Sổ phụ tài khoản thanh toán/Nostro | Khoản ghi Nợ/Ghi Có thực tế tại tài khoản thanh toán hoặc ngân hàng đại lý. | Xác nhận dòng tiền thanh toán thực tế và ngày giá trị. |
| Ngân hàng nhận | Lệnh đến, khoản clearing nhận được, ghi Có người thụ hưởng, phí hoặc trả lại. | Xác định tiền đã được phân bổ cho người nhận cuối cùng hay còn chờ. |
| Đối tác/cổng thanh toán | Mã tham chiếu, batch, số tiền gộp, phí, settlement report. | Đối chiếu các giao dịch được xử lý qua đơn vị trung gian. |

Không giả định trạng thái ở một màn hình đại diện cho toàn bộ vòng đời. Ví dụ “đã gửi” có thể chỉ nghĩa là ngân hàng đã đẩy thông điệp đi; “accepted” có thể là hệ thống nhận đã nhận lệnh; “settled” mới phản ánh bước quyết toán theo định nghĩa của tuyến. Ngân hàng phải thống nhất từ điển trạng thái cho từng sản phẩm và đối tác.

## 2. Phân biệt các số tiền cần đối chiếu

Không phải mọi trường tiền đều phải bằng nhau. Cần tách ít nhất:

- **Số tiền chỉ thị:** số tiền khách hàng yêu cầu chuyển.
- **Số tiền ghi Nợ tài khoản nguồn:** số tiền thực tế ngân hàng ghi giảm tiền gửi khách hàng.
- **Số tiền gửi qua tuyến:** số tiền trong thông điệp thanh toán hoặc lệnh settlement.
- **Số tiền quyết toán:** số tiền thực tế được thanh toán qua tài khoản clearing/Nostro hoặc cơ chế quyết toán tương ứng.
- **Số tiền ghi Có người thụ hưởng:** số tiền ngân hàng nhận ghi tăng tài khoản người nhận.
- **Phí của ngân hàng gửi:** phí thu từ người chuyển theo biểu phí/thỏa thuận.
- **Phí của ngân hàng nhận/trung gian:** phí được khấu trừ hoặc thu riêng theo tuyến và thỏa thuận.
- **Số tiền hoàn trả:** số tiền thực tế quay lại sau return/refund/recall thành công.

Ví dụ khách hàng chỉ thị chuyển 100.000.000 đồng. Ngân hàng gửi ghi Nợ 100 triệu và gửi thông điệp 100 triệu. Ngân hàng nhận ghi Có 98 triệu, phần 2 triệu được thể hiện là phí ngân hàng trung gian/ngân hàng nhận theo điều khoản phí của tuyến. Đây chỉ là khớp hợp lệ nếu loại phí, cách phân bổ phí và số tiền người thụ hưởng nhận đã được quy định rõ. Nếu chỉ thị yêu cầu người nhận nhận đủ 100 triệu, chênh lệch 2 triệu phải được điều tra.

Khi đối soát, không so sánh số tiền ghi Nợ khách hàng với số tiền ghi Có người thụ hưởng rồi tự động kết luận thiếu tiền. Trước hết phải xác định phí được thu ngoài, trừ vào số tiền chuyển hay khấu trừ ở ngân hàng trung gian.

## 3. Bộ khóa nhận diện và dữ liệu đối chiếu

Một giao dịch cần được nhận diện bằng mã tham chiếu xuyên suốt, không chỉ bằng số tiền và ngày giao dịch.

| Nhóm | Trường dữ liệu cần lưu/đối chiếu |
|---|---|
| Nhận diện chỉ thị | transaction_id, instruction_id, client_reference, batch_id, line_id, idempotency_key. |
| Nhận diện tuyến | payment_reference, end_to_end_reference, clearing_reference, UETR nếu tuyến quốc tế có sử dụng. |
| Tài khoản | Tài khoản nguồn, tài khoản thụ hưởng, ngân hàng gửi/nhận, tài khoản settlement liên quan. |
| Tiền | Số tiền chỉ thị, số tiền ghi Nợ, số tiền gửi, số tiền quyết toán, số tiền ghi Có, phí và số tiền hoàn. |
| Đồng tiền | Đồng tiền chỉ thị, đồng tiền quyết toán, đồng tiền người nhận và tỷ giá/nguồn tỷ giá nếu có quy đổi. |
| Thời gian | Thời điểm tạo, duyệt, gửi, nhận, chấp nhận, quyết toán, ghi sổ, ghi Có, trả lại và ngày giá trị. |
| Trạng thái | Trạng thái nội bộ, trạng thái tuyến, trạng thái ngân hàng nhận và trạng thái cuối. |
| Chứng từ | Lệnh khách hàng, phê duyệt, statement, thông điệp thanh toán, báo cáo đối tác và chứng từ phí. |

Ưu tiên ghép theo mã tham chiếu duy nhất và các trường cốt lõi. Nếu thiếu mã tham chiếu, có thể dùng tổ hợp tài khoản, số tiền, đồng tiền, ngày giá trị, người nhận và nội dung để tìm ứng viên, nhưng kết quả ghép gần đúng phải được xác minh trước khi ghi sổ hoặc đóng ngoại lệ.

Không tự động ghép hai giao dịch chỉ vì cùng số tiền, cùng người nhận và thời điểm gần nhau. Một khách hàng có thể trả hai hóa đơn khác nhau cho cùng nhà cung cấp với số tiền giống hệt nhau.

## 4. Mức độ khớp và phân loại kết quả

| Kết quả đối soát | Điều kiện | Hướng xử lý |
|---|---|---|
| Exact match | Mã tham chiếu, tài khoản, đồng tiền, số tiền và trạng thái cuối khớp theo quy tắc. | Đánh dấu matched và lưu bằng chứng. |
| Matched with fee difference | Số tiền khác đúng bằng phí được phép và có căn cứ phân bổ phí. | Ghi nhận phí riêng; đóng khi tổng số tiền được giải thích đầy đủ. |
| Timing difference | Một bên đã ghi nhận, bên kia chưa cập nhật do thời điểm xử lý/cut-off khác nhau. | Giữ trạng thái timing/pending, chờ chu kỳ tiếp theo và theo dõi tuổi tồn. |
| Partial settlement | Chỉ một phần số tiền đã quyết toán/ghi Có và phần còn lại có trạng thái riêng. | Tách số đã hoàn tất, số còn chờ và nghĩa vụ còn lại. |
| Amount mismatch unexplained | Số tiền khác nhưng chưa có phí, return, FX hoặc căn cứ khác giải thích. | Mở exception; không tự điều chỉnh số dư. |
| Status mismatch | Một bên success/settled, bên kia pending/rejected/unknown. | Tra cứu thông điệp và statement; chưa đóng theo một phía. |
| Duplicate candidate | Có nhiều bản ghi có vẻ cùng chỉ thị. | So sánh khóa nhận diện và căn cứ; phân biệt retry với hai lệnh hợp lệ. |
| Missing on one side | Chỉ tìm thấy giao dịch ở một bên. | Kiểm tra cut-off, batch, tuyến, lỗi file và khả năng lệnh chưa đến bên kia. |
| Returned/reversed | Có thông điệp trả lại hoặc bút toán đảo. | Ghép với giao dịch gốc, số tiền trả, ngày giá trị và bút toán liên quan. |

Một giao dịch chỉ được đóng khi mọi khác biệt đã được giải thích, số dư/bút toán liên quan đúng và bằng chứng đủ để người khác tái kiểm tra.

## 5. Vì sao hai bên có số tiền khác nhau

### 5.1. Phí được thu ở các bên khác nhau

Một tuyến có thể thu phí từ người chuyển, người nhận hoặc khấu trừ ở ngân hàng trung gian tùy sản phẩm và điều khoản phí. Các cấu hình phí thường được mô tả bằng OUR/SHA/BEN trong một số giao dịch quốc tế; cách áp dụng cụ thể phải theo hợp đồng, tuyến và quy tắc hiện hành.

Khi số tiền nhận nhỏ hơn số tiền gửi, cần xác định:

- Phí được thu riêng từ tài khoản nguồn hay trừ vào tiền chuyển.
- Ngân hàng gửi có ghi nhận toàn bộ số tiền chuyển không.
- Ngân hàng trung gian có khấu trừ phí không.
- Ngân hàng nhận có thu phí người thụ hưởng không.
- Người chuyển đã chọn loại phí nào và người nhận được cam kết nhận bao nhiêu.
- Phí có được thông báo và hạch toán riêng hay không.

Chỉ đóng chênh lệch là phí khi có mã phí, biểu phí/thỏa thuận, chứng từ thu và phép tính khớp. Không tự tạo khoản phí giả để làm khớp hai số tiền.

### 5.2. Thanh toán một phần

Một lệnh 100 triệu có thể được xử lý thành hai phần 60 triệu và 40 triệu nếu hợp đồng/tuyến cho phép partial settlement hoặc khách hàng có chỉ thị chia đợt. Cần có tham chiếu cho từng phần và tổng số tiền không vượt lệnh gốc.

Nếu ngân hàng nhận mới ghi Có 60 triệu, không được đánh dấu toàn bộ lệnh 100 triệu đã hoàn tất. Số 40 triệu còn lại phải có trạng thái: chưa gửi, đang chờ, bị từ chối, sẽ thanh toán đợt sau hoặc đã hủy theo chỉ thị.

### 5.3. Quy đổi ngoại tệ

Hai bên có thể ghi số tiền khác nhau vì một bên ghi theo đồng tiền nguồn và bên kia ghi theo đồng tiền người thụ hưởng. Phải so sánh số tiền nguyên tệ, tỷ giá, thời điểm chốt, phí và số tiền quy đổi; không so sánh hai con số khác đồng tiền như cùng một đại lượng.

Ví dụ lệnh chuyển 10.000 USD, ngân hàng nhận ghi Có 9.850 EUR sau khi quy đổi và khấu trừ phí. Việc đối soát phải kiểm tra tỷ giá áp dụng, phí, đồng tiền trung gian và ngày giá trị. Không thể kết luận thiếu 150 chỉ từ phép trừ 10.000 - 9.850.

### 5.4. Khác ngày giá trị hoặc thời điểm cut-off

Một bên ghi sổ vào cuối ngày làm việc, bên kia ghi Có vào ngày làm việc kế tiếp. Nếu chỉ đối chiếu theo ngày lịch, giao dịch có thể bị báo lệch dù đang nằm trong thời gian xử lý bình thường.

Cần so sánh:

- Ngày giờ theo múi giờ của từng hệ thống.
- Ngày làm việc và giờ cut-off của tuyến.
- Ngày ghi sổ và ngày giá trị.
- Ngày nghỉ tại ngân hàng gửi, ngân hàng nhận và trung tâm thanh toán.
- Thời điểm batch được nhận và thời điểm batch được quyết toán.

Không đổi ngày giá trị hoặc ghi lùi ngày để làm cho hai bên trùng nhau. Nếu ngày giá trị sai, phải mở sai lệch riêng và xử lý theo quy tắc sản phẩm.

### 5.5. Làm tròn và quy tắc tiền tệ

Chênh lệch nhỏ có thể do quy tắc làm tròn tỷ giá, số chữ số thập phân hoặc cách tính phí. Ngân hàng phải xác định quy tắc áp dụng cho đồng tiền và tuyến cụ thể. Không dùng ngưỡng dung sai chung cho mọi đồng tiền.

Nếu chính sách cho phép dung sai, phải lưu số tiền gốc, số tiền tính toán, mức dung sai, lý do và người phê duyệt. Dung sai chỉ dùng cho sai số được quy định; không dùng để bỏ qua chênh lệch trọng yếu.

### 5.6. Return, refund hoặc điều chỉnh sau quyết toán

Ngân hàng gửi có thể đã ghi Nợ khách hàng và quyết toán thành công, sau đó ngân hàng nhận trả lại một phần hoặc toàn bộ. Hai bên sẽ có trạng thái và số tiền khác nhau trong thời gian hoàn trả.

Phải ghép thông điệp return với giao dịch gốc, xác định số tiền trả lại, lý do, phí có hoàn hay không, ngày giá trị và số tiền thực tế về tài khoản settlement. Chỉ tăng số dư khả dụng của khách hàng khi ngân hàng có căn cứ tiền về hoặc nghĩa vụ hoàn trả được ghi nhận hợp lệ theo chính sách.

## 6. Vì sao hai bên có trạng thái khác nhau

Các hệ thống có thể dùng từ trạng thái giống nhau nhưng định nghĩa khác nhau. Cần có bảng ánh xạ trạng thái theo từng tuyến thanh toán.

| Trạng thái phía gửi | Trạng thái phía nhận | Khả năng giải thích | Hành động |
|---|---|---|---|
| Submitted | Không tìm thấy | Thông điệp chưa tới hoặc chưa vào batch nhận. | Tra cứu outbound queue, ACK, batch và cut-off; chưa gửi lại bằng mã mới. |
| Accepted | Pending | Bên nhận đã nhận lệnh nhưng chưa ghi Có/hoàn tất kiểm tra. | Theo dõi trạng thái và thời hạn xử lý; không báo khách hàng đã nhận tiền. |
| Settled | Pending | Tiền đã quyết toán ở tầng liên ngân hàng nhưng ngân hàng nhận chưa phân bổ vào tài khoản người thụ hưởng. | Đối chiếu settlement statement, clearing và hàng đợi phân bổ của ngân hàng nhận. |
| Settled | Rejected | Có thể có lỗi phân bổ, từ chối sau nhận, trạng thái sai hoặc một thông điệp return chưa được ghép. | Kiểm tra return, tài khoản người nhận, mã tham chiếu và dòng tiền; không tự đảo theo trạng thái đơn lẻ. |
| Pending | Settled | Bên gửi chưa cập nhật phản hồi cuối dù tiền đã quyết toán. | Cập nhật trạng thái theo bằng chứng quyết toán; ngăn gửi lệnh lần hai. |
| Rejected | Settled | Hai bên mâu thuẫn hoặc trạng thái rejected thuộc một bước khác. | Kiểm tra định nghĩa trạng thái, message sequence và statement; mở exception trọng yếu. |
| Returned | Credited | Bên gửi ghi nhận return nhưng phía nhận vẫn còn bản ghi ghi Có ban đầu; return chưa được phản ánh đồng nhất ở cả hai phía. | Ghép return với original credit, theo dõi dòng tiền hoàn và tránh ghi Có/hoàn tiền hai lần. |
| Cancelled | Settled | Hủy nội bộ xảy ra sau khi lệnh đã rời hệ thống hoặc trạng thái hủy chưa được truyền tới tuyến. | Xác minh settlement và yêu cầu recall; xử lý theo trạng thái thực tế. |

Không suy ra “success” chỉ từ ACK tiếp nhận. Cần xác định mỗi trạng thái là xác nhận kỹ thuật, chấp nhận nghiệp vụ, quyết toán hay ghi Có người thụ hưởng.

## 7. Thứ tự kiểm tra khi phát hiện amount mismatch

Khi hai bên đều có giao dịch nhưng số tiền khác nhau, xử lý theo trình tự:

1. Xác nhận hai bản ghi có thực sự cùng một chỉ thị bằng transaction/reference và thông tin tài khoản.
2. Xác định đồng tiền của từng trường tiền; quy đổi về cùng đồng tiền chỉ khi có tỷ giá và quy tắc hợp lệ.
3. Đối chiếu số tiền chỉ thị với số tiền ghi Nợ khách hàng.
4. Đối chiếu số tiền gửi qua tuyến với số tiền quyết toán.
5. Đối chiếu số tiền quyết toán với số tiền ngân hàng nhận ghi Có.
6. Tách phí ngân hàng gửi, phí trung gian và phí ngân hàng nhận.
7. Kiểm tra thanh toán một phần, return, refund, chargeback hoặc adjustment.
8. Kiểm tra cut-off, ngày giá trị, múi giờ và batch.
9. Đối chiếu statement, journal, subledger và GL.
10. Nếu chưa giải thích được, mở exception và giữ nguyên dữ liệu gốc; không tự sửa số tiền.

Kết quả cần ghi rõ số tiền nào là đúng theo chỉ thị, số tiền nào đã thực sự di chuyển, khoản phí nào được phép, phần còn thiếu ở đâu và bên nào chịu trách nhiệm xử lý.

## 8. Thứ tự kiểm tra khi phát hiện status mismatch

1. Chuẩn hóa trạng thái theo từ điển của tuyến: submitted, accepted, settled, credited, rejected, returned, cancelled, pending/unknown.
2. Lấy chuỗi thông điệp theo thời gian, gồm ACK, response, return và settlement confirmation.
3. Đối chiếu statement hoặc báo cáo quyết toán của tài khoản thanh toán.
4. Kiểm tra tài khoản khách hàng đã ghi Nợ/Ghi Có và khoản hold còn tồn.
5. Kiểm tra ngân hàng nhận đã phân bổ tiền cho người thụ hưởng hay đang treo ở clearing/suspense.
6. Kiểm tra trạng thái có thuộc cùng giao dịch gốc hay thuộc retry/phiên bản khác.
7. Xác định kết quả cuối theo bằng chứng của tuyến và dòng tiền thực tế.
8. Cập nhật trạng thái nội bộ và thông báo theo sự thật đã xác minh.

Nếu hai bên không thống nhất được trạng thái cuối, giữ exception mở với người chịu trách nhiệm và thời hạn tra soát. Không đóng chỉ vì một hệ thống đã chuyển trạng thái sang success.

## 9. Bằng chứng và độ tin cậy của nguồn dữ liệu

Không có một thứ tự ưu tiên tuyệt đối cho mọi sản phẩm; nguồn quyết định phải phù hợp loại giao dịch và quy tắc thanh toán. Một bộ hồ sơ thường cần:

- Chỉ thị gốc đã được phê duyệt.
- Bút toán sổ chi tiết và journal.
- Thông điệp gửi/nhận cùng mã tham chiếu.
- Xác nhận settlement hoặc báo cáo của trung tâm thanh toán.
- Sổ phụ tài khoản thanh toán/Nostro.
- Statement hoặc báo cáo giao dịch của ngân hàng nhận.
- Bằng chứng ghi Có người thụ hưởng nếu tuyến cung cấp.
- Bằng chứng phí, tỷ giá, return hoặc điều chỉnh.

Ảnh chụp màn hình của người dùng hoặc trạng thái trên giao diện có thể hỗ trợ điều tra nhưng không thay thế statement/thông điệp gốc khi cần chứng minh dòng tiền. Mỗi bằng chứng phải có nguồn, thời điểm nhận, mã giao dịch, đồng tiền, số tiền và khả năng truy xuất.

## 10. Vòng đời exception đối soát

| Trạng thái exception | Ý nghĩa | Điều kiện chuyển trạng thái |
|---|---|---|
| Detected | Hệ thống phát hiện khác biệt. | Tạo mã exception và lưu hai bản ghi gốc. |
| Classified | Đã phân loại amount/status/timing/fee/partial/return/duplicate. | Có mã nguyên nhân sơ bộ và bên chịu trách nhiệm. |
| Investigating | Đang lấy statement, message, chứng từ hoặc xác nhận đối tác. | Ghi nhận từng yêu cầu tra soát và hạn phản hồi. |
| Pending counterparty | Chờ ngân hàng nhận/đối tác/trung tâm thanh toán. | Có mã tra soát, thời điểm gửi và ngày hẹn phản hồi. |
| Resolved | Đã xác định nguyên nhân và xử lý nghiệp vụ. | Có bằng chứng, bút toán/điều chỉnh nếu cần và kết quả khớp. |
| Closed | Đã được người có thẩm quyền kiểm tra, đóng ngoại lệ. | Số dư, GL, clearing, statement và báo cáo đã đối chiếu. |
| Reopened | Có bằng chứng mới hoặc phát hiện sai khi đóng. | Liên kết lần đóng trước và lý do mở lại. |

Mỗi exception cần có mã duy nhất, transaction ID, hai bên liên quan, số tiền chênh, đồng tiền, trạng thái hai phía, tuổi tồn, mức độ trọng yếu, người xử lý, đơn vị đối tác và thời hạn. Không ghi đè kết quả điều tra cũ khi mở lại.

## 11. Xử lý chênh lệch phí

Ví dụ ngân hàng gửi ghi Nợ khách hàng 100.000.000 đồng, ghi nhận phí 20.000 đồng riêng; thông điệp thanh toán là 100.000.000 đồng; ngân hàng nhận ghi Có 100.000.000 đồng. Hai bên khớp số tiền chuyển, còn phí là khoản riêng của ngân hàng gửi.

Một trường hợp khác, ngân hàng gửi chỉ thị chuyển 100 triệu, ngân hàng nhận ghi Có 98 triệu và báo phí 2 triệu theo tuyến cho phép khấu trừ phí. Cần đối chiếu thông điệp phí, điều khoản phí và số tiền người thụ hưởng được cam kết nhận. Nếu hợp lệ, phân loại matched with fee difference; nếu không có bằng chứng phí, mở exception 2 triệu.

Không ghi nhận phí vào tài khoản thu nhập chỉ để cân bằng số tiền. Phí phải có sản phẩm, biểu phí, đối tượng chịu phí, đồng tiền, ngày ghi nhận và chứng từ.

## 12. Xử lý thanh toán một phần

Giả sử lệnh gốc 100.000.000 đồng cho phép thanh toán hai đợt:

- Đợt 1: 60.000.000 đồng đã quyết toán và ghi Có người nhận.
- Đợt 2: 40.000.000 đồng đang pending.

Đối soát phải thể hiện:

| Thành phần | Số tiền | Trạng thái |
|---|---:|---|
| Lệnh gốc | 100.000.000 | Partially settled |
| Đợt 1 | 60.000.000 | Settled/credited |
| Đợt 2 | 40.000.000 | Pending |
| Tổng đã quyết toán | 60.000.000 |  |
| Còn phải xử lý | 40.000.000 |  |

Không tạo một lệnh mới 40 triệu nếu đợt 2 vẫn đang pending. Nếu đợt 2 bị từ chối cuối cùng, phải xác định lệnh gốc có cho phép gửi lại phần còn lại không và khách hàng có cần xác nhận/phê duyệt lại hay không.

## 13. Xử lý chênh lệch do ngoại tệ

Với giao dịch FX, đối chiếu theo từng đồng tiền và từng bước quy đổi:

1. Số tiền và đồng tiền chỉ thị.
2. Tỷ giá được khách hàng chấp thuận và thời điểm chốt.
3. Số tiền ngân hàng gửi theo đồng tiền thanh toán.
4. Phí và khoản khấu trừ ở các ngân hàng trung gian.
5. Tỷ giá/đồng tiền ghi Có ở ngân hàng nhận nếu có quy đổi tiếp.
6. Chênh lệch tỷ giá được hạch toán theo chính sách.

Không cộng/trừ trực tiếp số tiền ở hai đồng tiền khác nhau. Nếu giao dịch dùng hai lần quy đổi, phải lưu cả hai tỷ giá và nguồn dữ liệu. Chênh lệch do FX cần được tách khỏi chênh lệch do phí hoặc do ghi sổ sai.

## 14. Xử lý status mismatch sau khi đã quyết toán

Nếu statement settlement cho thấy tiền đã quyết toán nhưng ngân hàng nhận vẫn báo pending, cần phân biệt:

- Tiền đã tới tài khoản settlement của ngân hàng nhận nhưng chưa phân bổ cho tài khoản khách hàng.
- Ngân hàng nhận đã ghi Có nhưng kênh báo cáo chưa cập nhật.
- Khoản tiền đang nằm ở suspense do sai thông tin người thụ hưởng.
- Ngân hàng nhận đã từ chối/return sau bước settlement.

Ngân hàng gửi phải giữ mã tham chiếu, xác nhận settlement và mở tra soát với ngân hàng nhận. Không gửi lệnh thanh toán lần hai. Ngân hàng nhận phải xác định khoản tiền nằm ở clearing, suspense hay đã ghi Có khách hàng; nếu từ chối thì phải phát hành thông điệp return và thực hiện hoàn trả theo tuyến.

## 15. Xử lý giao dịch trả lại và hoàn tiền

Return phải được đối soát với giao dịch gốc:

- Mã giao dịch gốc và mã return.
- Số tiền trả lại và đồng tiền.
- Lý do trả lại.
- Phí được hoàn/không hoàn.
- Ngày giá trị của khoản return.
- Thời điểm ngân hàng gửi nhận được tiền.
- Bút toán ghi nhận return và hoàn lại khách hàng.

Nếu chỉ một phần tiền quay lại, giữ phần còn lại ở trạng thái chưa giải quyết và mở exception riêng. Không đánh dấu giao dịch gốc returned toàn bộ khi mới nhận một phần.

Nếu thông điệp return đến nhưng tiền chưa về tài khoản settlement, có thể ghi nhận trạng thái return initiated/awaiting funds; chưa được tăng số dư khả dụng khách hàng nếu chưa có căn cứ ghi Có theo chính sách.

## 16. Phân biệt retry với hai giao dịch hợp lệ cùng tài khoản

Đây là điểm kiểm soát quan trọng vì đối soát thường tìm các bản ghi có cùng số tiền, người nhận và thời điểm gần nhau.

### 16.1. Một lệnh bị gửi lại

Khách hàng tạo lệnh T-001 chuyển 50.000.000 đồng tới nhà cung cấp A theo hóa đơn INV-01. Kênh gửi timeout, hệ thống gửi lại cùng mã chỉ thị và khóa nhận diện. Hai bên có thể ghi nhận hai lần tiếp nhận kỹ thuật, nhưng chỉ có một giao dịch nghiệp vụ và một lần quyết toán.

Khi đối soát:

- Ghép các lần truyền theo instruction ID/idempotency key.
- Giữ một kết quả nghiệp vụ gốc.
- Không cộng hai lần số tiền ghi Nợ hoặc settlement.
- Nếu phát sinh hai posting ghi Nợ cho cùng chỉ thị, xác định posting hợp lệ và đảo posting trùng theo quy trình.
- Nếu có hai lần settlement thực tế, mở exception khẩn cấp vì tiền đã ra ngoài hai lần; yêu cầu thu hồi phần trùng và phản ánh dòng tiền thực tế.

### 16.2. Hai lệnh hợp lệ

Khách hàng lập hai lệnh độc lập:

- T-101: 50.000.000 đồng cho hóa đơn INV-01.
- T-102: 50.000.000 đồng cho hóa đơn INV-02.

Hai lệnh có chỉ thị, tham chiếu hóa đơn và phê duyệt riêng. Nếu cả hai được quyết toán, tài khoản khách hàng bị ghi Nợ hai lần, tổng 100 triệu. Đối soát phải ghép từng lệnh với từng giao dịch bên nhận; không coi T-102 là retry của T-101 chỉ vì cùng tài khoản, người nhận và số tiền.

### 16.3. Bảng phân biệt

| Tiêu chí | Retry cùng lệnh | Hai lệnh hợp lệ |
|---|---|---|
| Mã chỉ thị | Một mã gốc, nhiều lần truyền. | Hai mã riêng. |
| Căn cứ nghiệp vụ | Cùng hóa đơn/chỉ thị. | Hai hóa đơn hoặc hai nghĩa vụ riêng. |
| Số lần ghi Nợ đúng | Một lần. | Hai lần nếu cả hai lệnh thành công. |
| Số lần settlement đúng | Một lần. | Hai lần. |
| Xử lý chênh lệch | Điều tra posting/settlement trùng. | Ghép và đối soát độc lập từng lệnh. |

Không tự động đảo lệnh thứ hai chỉ vì hệ thống phát hiện cùng số tiền/người nhận. Cần căn cứ mã chỉ thị, nghĩa vụ, phê duyệt và khóa nhận diện.

## 17. Tác động đến số dư và bút toán kế toán

Đối soát không tự tạo bút toán. Bút toán chỉ được ghi khi đã xác định bản chất sai lệch, có căn cứ và đủ thẩm quyền.

### 17.1. Ngân hàng gửi ghi Nợ khách hàng và ghi Có clearing

Ví dụ lệnh chuyển 100 triệu:

| Tài khoản kế toán minh họa tại ngân hàng gửi | Nợ | Có |
|---|---:|---:|
| Tiền gửi thanh toán khách hàng | 100.000.000 |  |
| Clearing chuyển tiền phải trả |  | 100.000.000 |

Khi quyết toán:

| Tài khoản kế toán minh họa tại ngân hàng gửi | Nợ | Có |
|---|---:|---:|
| Clearing chuyển tiền phải trả | 100.000.000 |  |
| Tiền gửi tại NHNN/Nostro/tài khoản settlement |  | 100.000.000 |

### 17.2. Ngân hàng nhận ghi Có người thụ hưởng

Khi ngân hàng nhận được tiền và đủ điều kiện ghi Có:

| Tài khoản kế toán minh họa tại ngân hàng nhận | Nợ | Có |
|---|---:|---:|
| Tiền gửi tại NHNN/Nostro/tài khoản settlement | 100.000.000 |  |
| Tiền gửi thanh toán người thụ hưởng |  | 100.000.000 |

Nếu có phí thu riêng, ghi nhận phí theo biểu phí và tài khoản phù hợp; không gộp vào số tiền người nhận nếu thỏa thuận yêu cầu nhận đủ.

Nếu ngân hàng nhận được 100 triệu, thu phí của chính ngân hàng là 2 triệu từ số tiền người nhận chịu và ghi Có ròng 98 triệu, bút toán minh họa có thể là:

| Tài khoản kế toán minh họa tại ngân hàng nhận | Nợ | Có |
|---|---:|---:|
| Tiền gửi tại NHNN/Nostro/tài khoản settlement | 100.000.000 |  |
| Tiền gửi thanh toán người thụ hưởng |  | 98.000.000 |
| Thu phí dịch vụ thanh toán |  | 2.000.000 |

Nếu 2 triệu thuộc ngân hàng trung gian hoặc được thu hộ, không ghi thẳng vào thu phí của ngân hàng nhận; phải hạch toán theo quyền hưởng phí và chứng từ của tuyến.

### 17.3. Chênh lệch chưa xác định

Nếu ngân hàng gửi ghi Nợ khách hàng 100 triệu nhưng settlement statement mới xác nhận 98 triệu và chưa có chứng từ phí/partial, không tự ghi nhận 2 triệu vào thu nhập hoặc suspense để đóng đối soát. Giữ khoản chênh lệch ở trạng thái exception; nếu quy trình yêu cầu ghi nhận tạm thời, dùng tài khoản chờ phù hợp, có mã giao dịch, chủ sở hữu và thời hạn xử lý.

### 17.4. Bút toán điều chỉnh

Khi đã chứng minh ngân hàng ghi Nợ khách hàng thừa 2 triệu và giao dịch thanh toán chỉ có nghĩa vụ 98 triệu, có thể cần bút toán hoàn khách hàng hoặc điều chỉnh clearing theo nguyên nhân thực tế. Nếu 2 triệu là phí hợp lệ, ghi nhận phí riêng; nếu là ghi Nợ nhầm, đảo/điều chỉnh theo quy trình. Không dùng cùng một bút toán cho hai nguyên nhân khác nhau.

## 18. Tài khoản suspense và khoản chờ đối soát

Suspense dùng cho khoản tiền đã xuất hiện trong sổ hoặc statement nhưng chưa xác định được giao dịch/chủ sở hữu hoặc chưa thể phân bổ. Suspense không phải nơi để treo mọi sai lệch cho đến cuối tháng.

Mỗi khoản suspense cần có:

- Mã exception và mã giao dịch/statement.
- Số tiền, đồng tiền và ngày giá trị.
- Bên gửi/bên nhận hoặc tài khoản settlement.
- Lý do chưa xác định.
- Chứng từ đã có và chứng từ còn thiếu.
- Đơn vị chịu trách nhiệm và người xử lý.
- Thời hạn tra soát, tuổi tồn và mức trọng yếu.
- Bút toán chuyển ra khỏi suspense khi đã xác định đúng tài khoản.

Các khoản suspense quá hạn phải được phân tích theo tuổi tồn và số tiền. Không ghi Có tài khoản khách hàng khi chưa biết đúng chủ thể, trừ khi có căn cứ và quy trình được phê duyệt.

## 19. Quy trình xử lý một exception

### 19.1. Tiếp nhận và phân loại

Ghi nhận hai bản ghi gốc, mã tham chiếu, số tiền/đồng tiền, trạng thái hai bên, ngày giá trị và loại chênh lệch. Phân loại amount, fee, FX, partial, timing, status, return, duplicate hoặc missing record.

### 19.2. Thu thập bằng chứng

Lấy lệnh gốc, phê duyệt, journal, sổ chi tiết, thông điệp thanh toán, settlement statement, sổ phụ tài khoản thanh toán, báo cáo ngân hàng nhận và chứng từ phí/tỷ giá. Ghi nguồn và thời điểm lấy dữ liệu.

### 19.3. Xác định trách nhiệm

Xác định sai lệch phát sinh ở ngân hàng gửi, ngân hàng nhận, trung tâm thanh toán, ngân hàng đại lý, dữ liệu khách hàng hay quy tắc phí/FX. Không kết luận bên chịu trách nhiệm chỉ từ nơi phát hiện sai lệch.

### 19.4. Quyết định xử lý

Tùy nguyên nhân, có thể:

- Chờ chu kỳ cập nhật tiếp theo nếu chỉ là timing difference còn trong SLA.
- Yêu cầu đối tác xác nhận/tra soát.
- Ghi nhận phí hợp lệ.
- Phân bổ khoản partial theo chỉ thị.
- Ghi nhận return khi tiền thực về.
- Điều chỉnh sổ chi tiết/GL sau phê duyệt.
- Đảo bút toán sai và ghi bút toán thay thế.
- Yêu cầu thu hồi phần chuyển trùng.
- Thông báo khách hàng và cập nhật nghĩa vụ phải trả.

### 19.5. Xác nhận và đóng

Đối chiếu lại số dư khách hàng, số tiền settlement, clearing, GL, statement và trạng thái cuối. Người có thẩm quyền kiểm tra bằng chứng và phê duyệt đóng. Lưu toàn bộ lịch sử xử lý để có thể mở lại nếu nhận được thông tin mới.

## 20. Đối soát cuối ngày

Đối soát cuối ngày cần tổng hợp theo tuyến, đồng tiền, tài khoản settlement, ngân hàng đối tác và trạng thái:

| Nhóm tổng hợp | Số liệu cần kiểm tra |
|---|---|
| Tổng lệnh gửi | Số lượng, tổng số tiền, số lệnh được duyệt và số lệnh bị từ chối. |
| Tổng ghi Nợ khách hàng | Tổng ghi Nợ, phí, hold, hoàn trả và số dư cuối. |
| Tổng thông điệp gửi | Số lượng, số tiền, ACK, reject và thông điệp chưa có phản hồi. |
| Tổng settlement | Tổng Nợ/Có theo statement, số tiền đã quyết toán và khoản đang chờ. |
| Tổng ghi Có người nhận | Số tiền ghi Có, số tiền bị từ chối/return và khoản ở suspense. |
| Tổng phí | Phí ngân hàng gửi, phí trung gian, phí ngân hàng nhận và khoản hoàn phí. |
| Tổng return | Số lượng, số tiền, mã giao dịch gốc và ngày giá trị. |
| Tổng exception | Số lượng, số tiền, loại chênh lệch, tuổi tồn và người xử lý. |

Đối chiếu tổng không thay thế đối chiếu từng giao dịch. Hai tổng có thể bằng nhau nhưng giao dịch cá nhân bị ghép nhầm, ví dụ một khoản thừa bù cho một khoản thiếu. Cần kiểm tra cả tổng hợp và chi tiết.

## 21. Cut-off, ngày giá trị và thời điểm chốt

Một giao dịch có thể xuất hiện ở hai ngày báo cáo khác nhau do:

- Ngân hàng gửi và nhận có múi giờ hoặc lịch ngày làm việc khác nhau.
- Lệnh đến sau giờ cut-off.
- Batch được tiếp nhận cuối ngày nhưng quyết toán ngày làm việc tiếp theo.
- Ngày ghi sổ khác ngày giá trị.
- Thông điệp return hoặc adjustment đến sau ngày giao dịch gốc.
- Statement của đối tác được phát hành theo chu kỳ khác.

Khi đối soát cuối ngày, cần có quy tắc cửa sổ thời gian và ngày giá trị cho từng tuyến. Giao dịch trong cửa sổ hợp lệ được phân loại timing difference và theo dõi sang ngày tiếp theo; không sửa ngày giao dịch gốc để ép khớp.

## 22. Quản lý tuổi tồn và mức độ ưu tiên

Không phải mọi chênh lệch có cùng mức độ rủi ro. Có thể phân loại:

| Mức | Ví dụ | Cách xử lý |
|---|---|---|
| Critical | Hai bên cùng báo settled nhưng khách hàng bị ghi Nợ hai lần; số tiền lớn bị chuyển nhầm; settlement lệch trọng yếu. | Báo ngay đơn vị vận hành/kiểm soát, bảo toàn chứng từ, đánh giá thu hồi và ảnh hưởng khách hàng. |
| High | Bên gửi settled, bên nhận rejected; thiếu tiền hoặc return không rõ. | Tra soát đối tác trong SLA ngắn, giữ trạng thái và số dư phù hợp. |
| Medium | Amount mismatch chưa giải thích, phí chưa có chứng từ, pending quá ngưỡng. | Giao chủ sở hữu, thời hạn và theo dõi tuổi tồn. |
| Low | Timing difference trong cửa sổ xử lý đã thỏa thuận, số tiền nhỏ và không ảnh hưởng khách hàng. | Tự động theo dõi đến chu kỳ kế tiếp; đóng khi khớp. |

Tuổi tồn nên tính từ thời điểm giao dịch vượt thời hạn xử lý kỳ vọng của tuyến, không chỉ từ thời điểm tạo lệnh. Báo cáo phải thể hiện số tiền, đồng tiền, tuổi tồn, đối tác, trạng thái và đơn vị chịu trách nhiệm.

## 23. Yêu cầu khi tải giao dịch cao

Trong giờ cao điểm, cuối ngày hoặc batch liên ngân hàng lớn, đối soát phải xử lý khối lượng lớn mà vẫn giữ đúng liên kết từng giao dịch.

**Độ trễ:** đo riêng thời gian ingest statement, ghép tự động, phân loại sai lệch, tra cứu trạng thái và cập nhật kết quả. Mục tiêu nội bộ tham khảo: ghép tự động p95 không quá 30 giây và p99 không quá 90 giây cho batch 10.000 dòng; tra cứu trạng thái một giao dịch p95 không quá 2 giây và p99 không quá 5 giây ở tải thiết kế. Đây là SLA nội bộ tham khảo, không phải thời hạn pháp định hay cam kết của mạng thanh toán.

**Tính đúng số dư:** không dùng tổng batch để bù chéo sai lệch từng giao dịch. Mỗi transaction phải khớp đúng tài khoản, đồng tiền, số tiền, phí và trạng thái. Không giải phóng hold hoặc ghi Có khách hàng chỉ vì batch tổng đã cân.

**Tính đúng trạng thái:** cập nhật theo message sequence và bằng chứng settlement; không để trạng thái cũ ghi đè trạng thái cuối. Nếu statement đến trễ, giữ pending/unknown có tuổi tồn và mã tra soát.

**Tính đúng retry:** xử lý lặp file/statement hoặc thông điệp không được tạo thêm giao dịch, posting hoặc exception trùng. Retry cùng instruction ID phải trả kết quả gốc; hai lệnh hợp lệ có mã và căn cứ riêng phải được đối soát riêng.

**Khả năng xử lý ngoại lệ:** ưu tiên exception theo số tiền, rủi ro khách hàng, tuổi tồn và trạng thái. Không để các dòng lệch bị bỏ qua khi batch tổng hoàn tất.

**Đối soát sau batch:** kiểm tra tổng số bản ghi nhận, số matched, fee difference, timing, partial, return, status mismatch, duplicate và unmatched; đối chiếu tổng Nợ/Có và số dư clearing/GL.

## 24. Ví dụ tổng hợp: hai bên có giao dịch nhưng khác số tiền và trạng thái

Ngân hàng A gửi lệnh chuyển 100.000.000 đồng từ tài khoản khách hàng AC-01 tới người thụ hưởng tại ngân hàng B. Khách hàng chọn phương thức phí theo thỏa thuận cho phép người nhận chịu phí ngân hàng nhận. Ngân hàng A ghi Nợ AC-01 100 triệu và ghi nhận clearing. Thông điệp thanh toán có mã E2E-7001, số tiền 100 triệu. Statement settlement cho thấy ngân hàng A đã quyết toán 100 triệu.

Ngân hàng B đã nhận khoản settlement 100 triệu. Theo thỏa thuận phí người nhận, 2 triệu là phí của chính ngân hàng B; số tiền dự kiến ghi Có người thụ hưởng là 98 triệu. Tại thời điểm đối soát cuối ngày, batch phân bổ chưa hoàn tất nên ngân hàng B chưa ghi Có tài khoản người thụ hưởng và trạng thái vẫn là pending allocation.

### 24.1. Đối chiếu dữ liệu

| Trường | Ngân hàng A | Ngân hàng B |
|---|---|---|
| Mã tham chiếu | E2E-7001 | E2E-7001 |
| Số tiền thanh toán | 100.000.000 VND | 100.000.000 VND nhận qua settlement |
| Số tiền ghi Có người thụ hưởng | Không quản lý sổ người nhận | Dự kiến 98.000.000 VND; chưa ghi Có |
| Phí | Theo thỏa thuận phía gửi | 2.000.000 VND phí nhận |
| Trạng thái | Settled | Pending allocation |

### 24.2. Kết luận tạm thời

- Mã tham chiếu và số tiền settlement khớp.
- Chênh lệch 2 triệu được giải thích bởi phí nhận nếu biểu phí/thỏa thuận và chứng từ hợp lệ.
- Trạng thái pending của ngân hàng B phản ánh việc chưa hoàn tất phân bổ người thụ hưởng, không phủ nhận việc settlement đã xảy ra.
- Không gửi lại lệnh 100 triệu.
- Không ghi Nợ khách hàng lần hai và không tự hoàn 2 triệu.

### 24.3. Đóng ngoại lệ

Ngân hàng B cung cấp chứng từ phí, sau đó xác nhận đã ghi Có 98 triệu cho người thụ hưởng và ghi nhận 2 triệu phí theo đúng biểu phí. Ngân hàng A lưu statement settlement, đối chiếu mã E2E-7001, phí và trạng thái cuối. Exception được phân loại matched with fee difference, sau đó đóng bởi người kiểm soát.

Nếu ngân hàng B không cung cấp được chứng từ phí hoặc tài khoản người thụ hưởng chưa được ghi Có sau thời hạn tuyến, exception vẫn mở; phải tra soát khoản 2 triệu và trạng thái phân bổ, không tự suy đoán.

## 25. Ví dụ độc lập: trạng thái mâu thuẫn và return một phần

Lệnh T-200 chuyển 120.000.000 đồng. Ngân hàng gửi ghi Nợ đủ 120 triệu và báo settled. Ngân hàng nhận chỉ ghi Có 70 triệu, sau đó phát hành return 50 triệu do thông tin người thụ hưởng của phần còn lại không hợp lệ theo quy tắc xử lý từng phần.

Đối soát phải thể hiện:

| Thành phần | Số tiền | Trạng thái |
|---|---:|---|
| Lệnh gốc | 120.000.000 | Original |
| Đã ghi Có người nhận | 70.000.000 | Credited |
| Return phát hành | 50.000.000 | Return initiated |
| Tiền return đã thực nhận | 0 tại thời điểm kiểm tra | Awaiting funds |

Ngân hàng gửi không được ghi Có lại 50 triệu cho khách hàng chỉ vì nhận thông điệp return initiated. Khi tiền 50 triệu thực về tài khoản settlement, ngân hàng mới ghi nhận return và hoàn số dư khách hàng theo ngày giá trị. Phần 70 triệu đã ghi Có vẫn là thanh toán thành công; không đảo toàn bộ lệnh 120 triệu.

## 26. Tiêu chí nghiệm thu nghiệp vụ

| Mã | Điều kiện kiểm tra | Kết quả mong đợi |
|---|---|---|
| TR-007-01 | Hai bên có cùng mã tham chiếu, tài khoản, đồng tiền, số tiền và trạng thái cuối. | Ghép exact match, lưu bằng chứng và đóng theo quy tắc. |
| TR-007-02 | Ngân hàng gửi ghi Nợ 100 triệu, ngân hàng nhận ghi Có 98 triệu, có chứng từ phí nhận 2 triệu theo thỏa thuận. | Phân loại matched with fee difference; ghi nhận phí riêng, không coi là thiếu tiền. |
| TR-007-03 | Hai bên khác số tiền nhưng chưa có chứng từ phí hoặc partial settlement. | Mở amount mismatch exception; không tự tạo phí hoặc điều chỉnh số dư. |
| TR-007-04 | Lệnh 100 triệu được phép thanh toán hai đợt 60 triệu và 40 triệu; đợt hai pending. | Trạng thái partially settled; còn 40 triệu pending; không đánh dấu toàn bộ thành công. |
| TR-007-05 | Hai bên ghi số tiền bằng hai đồng tiền khác nhau. | Đối chiếu số tiền nguyên tệ, tỷ giá, phí và số tiền quy đổi; không so sánh trực tiếp hai con số. |
| TR-007-06 | Chênh lệch nhỏ do làm tròn tỷ giá. | Áp dụng quy tắc dung sai đúng đồng tiền/tuyến; lưu số tiền gốc, cách tính và căn cứ. |
| TR-007-07 | Ngân hàng gửi settled, ngân hàng nhận pending allocation. | Kiểm tra settlement statement và trạng thái phân bổ; không gửi lệnh lần hai. |
| TR-007-08 | Ngân hàng gửi pending, statement settlement xác nhận đã quyết toán. | Cập nhật trạng thái theo bằng chứng; ngăn retry tạo thêm thanh toán. |
| TR-007-09 | Một bên báo rejected, bên kia báo settled. | Mở status mismatch; kiểm tra message sequence, return và statement trước khi kết luận. |
| TR-007-10 | Giao dịch khác ngày do cut-off hoặc lịch ngày làm việc. | Phân loại timing difference trong cửa sổ xử lý; không sửa ngày gốc để ép khớp. |
| TR-007-11 | Ngân hàng nhận phát hành return 50 triệu nhưng tiền chưa thực về. | Ghi return initiated/awaiting funds; chưa ghi Có khách hàng hoặc tăng số dư khả dụng. |
| TR-007-12 | Return một phần 50 triệu trên lệnh gốc 120 triệu; 70 triệu đã ghi Có. | Giữ 70 triệu thành công; theo dõi 50 triệu riêng; không đảo toàn bộ lệnh. |
| TR-007-13 | Hai bản ghi cùng số tiền/người nhận nhưng khác invoice/reference. | Không tự ghép hoặc kết luận duplicate; xác minh hai chỉ thị độc lập. |
| TR-007-14 | Cùng instruction ID/idempotency key được gửi lại sau timeout. | Nhận diện retry; một giao dịch nghiệp vụ, không tạo settlement/posting lần hai. |
| TR-007-15 | Hai lệnh T-101/T-102 có chỉ thị và hóa đơn riêng, cùng số tiền và người nhận. | Đối soát độc lập; ghi Nợ hai lần nếu cả hai hợp lệ và thành công. |
| TR-007-16 | Statement tổng khớp nhưng hai giao dịch chi tiết bị ghép chéo. | Không đóng theo tổng; phát hiện lệch ở cấp giao dịch và sửa liên kết ghép. |
| TR-007-17 | Ngân hàng gửi ghi Nợ khách hàng nhưng không có settlement/ACK cuối. | Theo dõi clearing/pending; không kết luận tiền đã tới người nhận. |
| TR-007-18 | Settlement đã xảy ra nhưng ngân hàng nhận chưa ghi Có người thụ hưởng. | Xác định tiền đang ở clearing/suspense/phân bổ; tra soát ngân hàng nhận. |
| TR-007-19 | Phí ngân hàng gửi được thu riêng khỏi số tiền chuyển. | Hạch toán phí riêng; số tiền gửi và số tiền người nhận được so theo điều khoản. |
| TR-007-20 | Có chênh lệch 2 triệu chưa xác định. | Mở exception, lưu số tiền/đồng tiền/tuổi tồn/chủ sở hữu; không ghi vào thu nhập để cân sổ. |
| TR-007-21 | Khoản tiền chưa xác định được đưa vào suspense. | Có transaction/statement reference, ngày giá trị, người xử lý và thời hạn; chuyển khỏi suspense khi xác định. |
| TR-007-22 | Một giao dịch bị gửi lại trong file statement hoặc batch. | Deduplicate theo mã tham chiếu; không tạo giao dịch hoặc exception trùng. |
| TR-007-23 | Hai bản ghi có cùng số tiền nhưng khác đồng tiền. | Không ghép exact; yêu cầu quy đổi theo tỷ giá và đồng tiền settlement. |
| TR-007-24 | Giao dịch qua cut-off và được quyết toán ngày làm việc tiếp theo. | Phân loại timing difference; theo dõi qua ngày giá trị đúng. |
| TR-007-25 | Ngân hàng gửi và nhận cùng báo settled nhưng tài khoản khách hàng bị ghi Nợ hai lần do duplicate posting. | Xác định posting trùng, đảo đúng phần trùng; settlement thực tế chỉ ghi nhận đúng số lần đã xảy ra. |
| TR-007-26 | Batch 10.000 dòng ở tải thiết kế. | Ghép tự động và tra cứu trạng thái đạt SLA nội bộ p95/p99; mọi exception giữ được mã gốc. |
| TR-007-27 | Đối soát cuối ngày có exact, fee, timing, partial, return và status mismatch. | Báo cáo phân loại riêng; tổng số tiền khớp statement/GL; ngoại lệ có tuổi tồn và người phụ trách. |
| TR-007-28 | Exception được đóng sau khi đối tác gửi bằng chứng mới. | Lưu bằng chứng, người kiểm tra, kết quả trước/sau và lý do đóng; cho phép mở lại nếu có dữ liệu mâu thuẫn mới. |

Khi nghiệm thu, phải chứng minh được từng giao dịch được ghép theo đúng mã tham chiếu, số tiền và đồng tiền; phí/FX/partial/return được giải thích; trạng thái phản ánh đúng settlement và ghi Có người thụ hưởng; số dư khách hàng, clearing, GL và statement khớp. Không đạt nếu chỉ chứng minh tổng batch cân bằng.

## 27. Thuật ngữ nghiệp vụ

- **Reconciliation/đối soát:** so sánh dữ liệu và dòng tiền giữa hai hoặc nhiều bên để xác định giao dịch đã được ghi nhận đúng.
- **Amount mismatch:** hai bản ghi cùng giao dịch nhưng số tiền không khớp.
- **Status mismatch:** các bên ghi trạng thái khác nhau cho cùng một giao dịch.
- **Timing difference:** khác biệt do thời điểm ghi nhận, cut-off hoặc ngày giá trị.
- **Partial settlement:** một phần số tiền đã quyết toán, phần còn lại chưa hoàn tất.
- **Fee difference:** chênh lệch được giải thích bằng khoản phí hợp lệ.
- **Return:** giao dịch bị trả lại, tiền quay về theo tuyến.
- **Recall:** yêu cầu thu hồi giao dịch; chưa đồng nghĩa tiền đã về.
- **Suspense account:** tài khoản tạm giữ khoản chưa xác định hoặc chưa thể phân bổ.
- **Clearing account:** tài khoản trung gian theo dõi nghĩa vụ thanh toán.
- **Nostro:** tài khoản ngân hàng mở tại một ngân hàng khác để phục vụ thanh toán.
- **Value date:** ngày giá trị có hiệu lực tài chính.
- **Cut-off:** thời điểm cuối nhận lệnh để xử lý trong chu kỳ/ngày thanh toán.
- **Idempotency key:** khóa nhận diện các lần truyền lại cùng một chỉ thị.
- **Exception aging:** tuổi tồn của sai lệch từ thời điểm vượt SLA xử lý kỳ vọng.

## 28. Nguyên tắc vận hành

Hai bên có giao dịch nhưng khác số tiền hoặc trạng thái phải được giải quyết bằng cách truy ngược chỉ thị, tham chiếu, thông điệp, statement, sổ chi tiết và sổ cái. Phí, FX, partial, cut-off và return phải có bằng chứng riêng; trạng thái phải phản ánh đúng bước tiếp nhận, quyết toán và ghi Có người thụ hưởng. Không dùng tổng batch để bù chéo sai lệch từng giao dịch, không tự sửa số dư để làm khớp, không gửi lại lệnh pending/unknown và không gộp hai lệnh hợp lệ thành retry. Chỉ đóng exception khi số tiền, trạng thái, dòng tiền, bút toán và người chịu trách nhiệm đã rõ.
