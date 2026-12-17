# Khách hàng chủ động nộp tiền trả khoản vay

Khách hàng chủ động nộp tiền trả khoản vay là nghiệp vụ ngân hàng tiếp nhận khoản tiền do khách hàng khởi tạo hoặc trực tiếp nộp, xác định đúng người trả và khoản vay, kiểm tra số tiền thực nhận, áp dụng chỉ thị phân bổ theo hợp đồng/chính sách, ghi giảm nghĩa vụ tương ứng và cập nhật lịch trả nợ. Việc tiền đã vào tài khoản thu hộ hoặc tài khoản ngân hàng chưa đủ để kết luận dư nợ gốc đã giảm. Khoản thu phải được nhận diện, phân bổ và hạch toán đúng cấu phần.

Khi xử lý một khoản trả nợ, ngân hàng cần phân biệt số tiền khách hàng gửi, số tiền ngân hàng đã nhận chắc chắn, số tiền đang chờ xác định khoản vay, số tiền đã phân bổ vào gốc/lãi/phí và số dư nghĩa vụ còn lại. Thứ tự phân bổ phụ thuộc hợp đồng, điều khoản sản phẩm, chỉ thị hợp lệ của khách hàng và quy định áp dụng. Không mặc định toàn bộ tiền nhận được đều làm giảm gốc.

Bài này tập trung vào nghiệp vụ khách hàng tự trả khoản vay qua quầy, chuyển khoản, kênh số hoặc tài khoản thanh toán tại ngân hàng. Nội dung làm rõ nhận diện khoản thu, chỉ thị phân bổ, trả đúng kỳ, trả thiếu, trả trước hạn, tất toán, tiền nộp thừa, nhiều khoản vay, bút toán và biến động số dư. Cần phân biệt một Payment ID bị gửi lại với hai khoản trả nợ độc lập cùng làm giảm nghĩa vụ trên một khoản vay. Khi tải cao, hệ thống phải bảo đảm một khoản tiền chỉ được phân bổ một lần, dư nợ và lịch trả nợ nhất quán, đồng thời đối soát được khoản thu chưa rõ kết quả.

Các tỷ lệ, thứ tự thu gốc/lãi/phí, phí trả trước hạn, cách tính lãi, ngày giá trị và điều kiện tất toán trong ví dụ là giả định để giải thích nghiệp vụ. Hồ sơ thực tế phải tuân theo hợp đồng, lịch trả nợ, biểu phí và chính sách có hiệu lực.

## 1. Phân biệt khoản tiền nhận, khoản thu và khoản trả nợ đã hạch toán

### 1.1. Tiền khách hàng gửi

Đây là số tiền khách hàng yêu cầu chuyển hoặc nộp để trả khoản vay. Số tiền trên lệnh chuyển khoản, biên lai hoặc màn hình xác nhận ban đầu chưa chắc bằng số tiền ngân hàng thực nhận cuối cùng. Có thể phát sinh phí chuyển tiền, chênh lệch đồng tiền, giao dịch bị trả lại hoặc khoản tiền bị giữ để xác minh.

### 1.2. Tiền ngân hàng đã nhận

Tiền đã nhận là khoản tiền đã được ghi Có vào tài khoản ngân hàng hoặc tài khoản thanh toán/thu hộ theo trạng thái có hiệu lực. Với chuyển khoản liên ngân hàng, thông điệp báo đã gửi chưa đủ để kết luận tiền đã vào; cần căn cứ trạng thái thanh toán và dữ liệu quyết toán. Với tiền mặt tại quầy, biên lai và xác nhận thu quỹ là chứng cứ tiếp nhận theo quy trình.

Tiền đã nhận có thể vẫn chưa được gắn với khoản vay cụ thể. Ví dụ khách hàng chuyển 10 triệu VND nhưng bỏ trống mã khoản vay; tiền có thể nằm trong tài khoản chờ phân bổ cho đến khi xác minh được nghĩa vụ.

### 1.3. Khoản thu chờ phân bổ

Khoản thu chờ phân bổ là tiền ngân hàng đã nhận nhưng chưa đủ dữ liệu hoặc chưa hoàn tất kiểm tra để ghi giảm gốc/lãi/phí của khoản vay. Các lý do thường gặp:

- Thiếu Loan ID hoặc mã thanh toán.
- Một khách hàng có nhiều khoản vay và chỉ thị không rõ.
- Người chuyển tiền khác người vay, chưa xác minh quan hệ hoặc mục đích.
- Số tiền khác số phải trả hoặc khác báo giá tất toán.
- Khoản tiền đến sau cut-off hoặc đang chờ xác nhận quyết toán.
- Giao dịch có dấu hiệu trùng, hoàn trả hoặc tranh chấp.
- Khách hàng yêu cầu trả trước hạn nhưng chưa hoàn tất điều kiện/chi phí liên quan.

Không coi khoản thu chờ phân bổ là đã trả nợ gốc. Đồng thời không để tiền chờ không có chủ sở hữu, mã giao dịch, thời điểm và người phụ trách.

### 1.4. Khoản thu đã phân bổ

Khoản thu đã phân bổ là phần tiền đã được gắn vào một hay nhiều nghĩa vụ cụ thể theo thứ tự hợp lệ. Phần tiền này có thể được chia thành gốc, lãi, phí, phạt chậm trả hoặc khoản phải thu khác. Mỗi cấu phần phải có số tiền và bút toán riêng.

### 1.5. Khoản trả nợ đã hạch toán

Khoản trả nợ đã hạch toán là khoản phân bổ đã tạo bút toán giảm nghĩa vụ theo sổ khoản vay/sổ cái. Khi đã ghi sổ, dư nợ gốc, lãi phải thu, phí phải thu và lịch trả nợ được cập nhật theo cấu phần thực tế.

Trạng thái “đã nhận tiền”, “đã phân bổ” và “đã hạch toán” có thể xuất hiện ở các thời điểm khác nhau. Giao diện và báo cáo phải thể hiện rõ để tránh thông báo cho khách hàng rằng khoản vay đã giảm gốc trong khi tiền vẫn đang chờ phân bổ.

## 2. Dữ liệu cần có để nhận diện khoản trả nợ

### 2.1. Thông tin khoản vay

Mỗi khoản thu cần xác định tối thiểu:

- Customer ID và thông tin người vay.
- Loan ID/Facility ID.
- Hợp đồng tín dụng và đồng tiền khoản vay.
- Lịch trả nợ hoặc kỳ phải trả.
- Dư nợ gốc, lãi phải thu, phí và khoản quá hạn tại thời điểm phân bổ.
- Trạng thái khoản vay: bình thường, quá hạn, cơ cấu, tất toán, khóa thu hoặc trạng thái đặc biệt.
- Chỉ thị trả nợ: trả kỳ đến hạn, trả một phần, trả trước gốc, tất toán hoặc trả nghĩa vụ cụ thể.

Một khách hàng có thể có nhiều Loan ID. Không tự chọn khoản vay có dư nợ lớn nhất hoặc kỳ đến hạn gần nhất nếu khách hàng chưa chỉ định và chính sách không cho phép tự phân bổ theo quy tắc đó.

### 2.2. Thông tin khoản tiền

Lưu:
- Payment ID duy nhất.
- Kênh nhận tiền: quầy, tài khoản nội bộ, chuyển khoản liên ngân hàng, cổng thanh toán hoặc kênh số.
- Số tiền và đồng tiền thực nhận.
- Tài khoản nguồn, người chuyển và ngân hàng gửi nếu có.
- Thời điểm khởi tạo, thời điểm ngân hàng nhận, ngày giá trị và thời điểm ghi sổ.
- Mã tham chiếu của ngân hàng gửi/đối tác.
- Nội dung chuyển tiền và mã khoản vay khách hàng nhập.
- Phí bị trừ, số tiền ròng vào ngân hàng và tỷ giá nếu có.
- Trạng thái giao dịch, trạng thái quyết toán và lịch sử retry.

### 2.3. Chỉ thị phân bổ của khách hàng

Chỉ thị có thể là:
- Thanh toán kỳ đến hạn.
- Thanh toán toàn bộ khoản quá hạn.
- Trả trước một phần gốc.
- Tất toán toàn bộ khoản vay.
- Trả một cấu phần cụ thể nếu hợp đồng cho phép.
- Phân bổ một khoản tiền cho nhiều khoản vay theo số tiền chỉ định.

Chỉ thị cần được xác thực theo kênh, người có quyền và điều khoản. Nội dung chuyển khoản như “tra no” không phải lúc nào cũng đủ để xác định một khoản vay hoặc ý định trả trước hạn.

### 2.4. Dữ liệu thời điểm và ngày giá trị

Cần tách:
- Thời điểm khách hàng khởi tạo thanh toán.
- Thời điểm ngân hàng nhận tiền.
- Ngày giá trị được áp dụng.
- Thời điểm phân bổ.
- Ngày ghi sổ.
- Ngày bắt đầu/kết thúc tính lãi liên quan.

Một khoản tiền nhận sau giờ cut-off có thể có ngày giá trị theo quy tắc sản phẩm hoặc hệ thống thanh toán. Không dùng ngày khách hàng chụp màn hình lệnh chuyển tiền làm ngày trả nợ nếu tiền chưa đến hoặc chưa đủ điều kiện ghi nhận.

## 3. Quy trình tiếp nhận và phân bổ khoản tiền

### 3.1. Tiếp nhận tiền

Ngân hàng tiếp nhận tiền từ kênh tương ứng và kiểm tra trạng thái. Với chuyển khoản, đối chiếu số tiền thực nhận, mã tham chiếu, người chuyển và tài khoản đích. Với tiền mặt, xác nhận giao dịch thu quỹ và cấp chứng từ. Với trích nợ từ tài khoản thanh toán tại ngân hàng, kiểm tra số dư khả dụng, quyền trích nợ và trạng thái tài khoản.

### 3.2. Xác định người trả và người vay

Người chuyển tiền có thể là chính người vay, đồng vay, người bảo lãnh hoặc bên thứ ba. Cần kiểm tra quy tắc chấp nhận bên trả, quyền của người gửi và thông tin cần thiết để gắn khoản tiền. Không tự từ chối khoản tiền chỉ vì tên người chuyển khác tên người vay; cũng không tự động ghi giảm khoản vay nếu nguồn tiền hoặc mục đích chưa rõ theo yêu cầu kiểm soát.

### 3.3. Xác định Loan ID và nghĩa vụ

Ưu tiên mã khoản vay hoặc chỉ thị đã được xác thực. Nếu thiếu hoặc sai mã, tra cứu theo thông tin khách hàng và nội dung giao dịch; nếu còn nhiều khả năng, đưa vào hàng chờ xác minh. Không tự phân bổ sang khoản vay khác chỉ vì khoản đó đang quá hạn.

### 3.4. Tính nghĩa vụ tại ngày giá trị

Tính các cấu phần đến ngày giá trị theo hợp đồng:
- Gốc đến hạn.
- Gốc quá hạn.
- Lãi trong hạn.
- Lãi quá hạn.
- Phí đến hạn.
- Phạt chậm trả hoặc khoản phải thu khác.
- Phí trả trước hạn nếu có.
- Các khoản miễn/giảm đã được phê duyệt.

Phải xác định lãi đã được tính đến ngày nào. Nếu lãi tiếp tục phát sinh giữa thời điểm báo số tiền và thời điểm tiền có hiệu lực, số phải thu có thể thay đổi.

### 3.5. Áp dụng thứ tự phân bổ

Thứ tự thu có thể được quy định trong hợp đồng hoặc chính sách, ví dụ phí đến hạn, lãi quá hạn, gốc quá hạn, lãi trong hạn rồi gốc đến hạn. Đây chỉ là ví dụ; ngân hàng phải dùng thứ tự được phê duyệt cho sản phẩm và phù hợp quy định.

Không tự thay đổi thứ tự để đạt kết quả thuận tiện. Nếu khách hàng chỉ thị trả trước gốc nhưng còn nghĩa vụ đến hạn phải thu trước, cần áp dụng điều khoản và xác định phần tiền có thể dùng trả trước.

### 3.6. Hạch toán và cập nhật lịch

Sau khi xác định phân bổ, ghi nhận từng cấu phần, cập nhật dư nợ gốc, lãi/phí còn phải thu, trạng thái quá hạn và lịch trả nợ. Nếu trả trước gốc, xác định cách điều chỉnh lịch theo hợp đồng: giảm số tiền kỳ sau, rút ngắn thời hạn hoặc phương án khác đã được chấp thuận.

### 3.7. Trả kết quả cho khách hàng

Thông báo số tiền đã nhận, số đã phân bổ vào từng cấu phần, số còn chờ, dư nợ gốc sau ghi sổ, lãi/phí còn lại, kỳ đã thanh toán và trạng thái khoản vay. Không thông báo tất toán khi còn nghĩa vụ chưa thu hoặc giao dịch chưa được xác nhận.

## 4. Quy tắc phân bổ gốc, lãi và phí

### 4.1. Thứ tự phân bổ theo hợp đồng

Ngân hàng phải cấu hình thứ tự phân bổ theo từng sản phẩm/hợp đồng. Một cấu hình có thể phân bổ lần lượt:
1. Phí đến hạn.
2. Lãi quá hạn.
3. Gốc quá hạn.
4. Lãi trong hạn đến kỳ.
5. Gốc đến hạn.
6. Phần còn lại theo chỉ thị trả trước gốc hoặc giữ chờ xử lý.

Một số hợp đồng hoặc quy định có thứ tự khác. Cần lưu phiên bản quy tắc và ngày hiệu lực; không thay đổi thứ tự hồi tố cho khoản thu đã ghi sổ nếu không có căn cứ điều chỉnh.

### 4.2. Phân biệt gốc đến hạn và gốc quá hạn

Gốc đến hạn là khoản phải trả theo lịch trong kỳ. Gốc quá hạn là phần gốc đã đến hạn nhưng chưa trả đủ sau khi áp dụng các khoản thu hợp lệ. Hai cấu phần có thể có cách tính lãi và cách xử lý khác nhau.

Nếu khách hàng nộp một khoản tiền không đủ trả toàn bộ nghĩa vụ, hệ thống phải phân bổ theo thứ tự và cập nhật phần còn thiếu. Không đánh dấu kỳ đã thanh toán đầy đủ nếu còn bất kỳ cấu phần bắt buộc nào chưa được trả.

### 4.3. Lãi trong hạn và lãi quá hạn

Lãi trong hạn được tính theo dư nợ và lãi suất trong hạn theo hợp đồng. Lãi quá hạn áp dụng khi nghĩa vụ gốc/lãi chuyển quá hạn theo quy tắc. Cần xác định:
- Ngày bắt đầu tính lãi.
- Cơ sở dư nợ và số ngày.
- Lãi suất tương ứng.
- Ngày giá trị của khoản trả.
- Cách làm tròn.
- Quy tắc thu lãi phát sinh trong ngày.
- Cách xử lý ngày nghỉ/cut-off.

Không giảm lãi phải thu chỉ vì khách hàng đã khởi tạo lệnh chuyển tiền; cần xác định ngày giá trị có hiệu lực và trạng thái tiền.

### 4.4. Phí và phạt

Phí quản lý, phí trả nợ trước hạn, phí chậm trả và khoản phạt (nếu có) phải theo hợp đồng, biểu phí và quy định áp dụng. Phải lưu mã loại phí, căn cứ, số tiền, đồng tiền, ngày hiệu lực và phê duyệt miễn/giảm.

Không cộng mọi khoản phí vào dư nợ gốc. Nếu hợp đồng cho phép vốn hóa hoặc tài trợ một khoản phí, phải ghi đúng cấu phần và kiểm tra thẩm quyền.

### 4.5. Làm tròn và phân bổ phần lẻ

Khi phân bổ qua nhiều cấu phần, tổng số tiền phân bổ phải khớp số tiền được phép sử dụng. Quy tắc làm tròn lãi, tỷ giá và đơn vị tiền phải nhất quán. Phần chênh do làm tròn cần được đưa vào cấu phần được quy định, không tự tạo một khoản dư/thiếu không có mã lý do.

## 5. Các hình thức khách hàng chủ động trả nợ

### 5.1. Nộp tiền mặt tại quầy

Giao dịch viên nhận tiền, xác minh khách hàng/khoản vay, lập chứng từ thu và cấp biên lai. Cần kiểm tra đồng tiền, mệnh giá, số tiền thực nhận và quy trình kiểm đếm. Nếu khách hàng trả cho nhiều khoản vay, phải ghi rõ số tiền phân bổ từng khoản.

Tiền mặt được nhận tại quầy có thể được ghi nhận vào tài khoản quỹ/thu nợ theo sơ đồ kế toán. Nếu thiếu mã khoản vay hoặc có chênh lệch, tiền được giữ ở trạng thái chờ phân bổ theo quy trình.

### 5.2. Chuyển khoản từ tài khoản tại cùng ngân hàng

Ngân hàng kiểm tra tài khoản nguồn, số dư khả dụng, quyền trích nợ, trạng thái phong tỏa và xác thực của khách hàng. Nếu khoản tiền được trích trực tiếp từ tài khoản thanh toán, số dư khả dụng của tài khoản nguồn giảm theo số tiền và phí hợp lệ.

Nếu khách hàng chuyển vào tài khoản thu nợ chung, cần xác định Loan ID qua mã tham chiếu hoặc chỉ thị. Không giả định mọi khoản chuyển vào tài khoản thu nợ đều thuộc khoản vay đang mở trên cùng Customer ID.

### 5.3. Chuyển khoản từ ngân hàng khác

Ngân hàng nhận phải xác nhận tiền đến và đối chiếu thông tin thanh toán. Mã tham chiếu có thể bị cắt ngắn hoặc nội dung chuyển khoản không đủ; cần cơ chế tra cứu và hàng chờ khoản thu chưa định danh.

Không ghi giảm dư nợ theo ảnh chụp lệnh chuyển hoặc thông báo từ ngân hàng gửi nếu chưa có xác nhận nhận tiền theo quy trình.

### 5.4. Thanh toán qua kênh số/đối tác

Nếu khách hàng dùng ví, cổng thanh toán hoặc đối tác thu hộ, cần đối chiếu Payment ID của đối tác, mã khoản vay, số tiền, phí, thời điểm và trạng thái quyết toán. Thông điệp thành công từ giao diện đối tác có thể khác thời điểm ngân hàng nhận quyết toán; phải định nghĩa trạng thái trung gian và trách nhiệm đối soát.

### 5.5. Trích nợ chủ động từ tài khoản tiền gửi

Khách hàng có thể xác nhận một lệnh trích nợ riêng để trả khoản vay. Kiểm tra người có quyền trên tài khoản, xác thực, số dư khả dụng, hạn chế ghi Nợ và số tiền. Nếu trích nợ được thực hiện, ghi nhận giảm tiền gửi phải trả khách hàng và giảm nghĩa vụ khoản vay theo phân bổ.

Không tự coi một lệnh trích nợ định kỳ/ủy quyền cũ là chỉ thị mới cho mọi khoản trả trước hạn nếu phạm vi ủy quyền không bao gồm.

## 6. Ví dụ phân bổ khoản trả nợ

### 6.1. Dữ kiện ví dụ

Giả sử tại ngày giá trị 20/12/2026, khoản vay LN-001 có nghĩa vụ:

| Cấu phần | Số tiền |
|---|---:|
| Phí đến hạn | 200.000 VND |
| Lãi quá hạn | 1.000.000 VND |
| Gốc quá hạn | 3.000.000 VND |
| Lãi trong hạn kỳ này | 800.000 VND |
| Gốc đến hạn kỳ này | 7.000.000 VND |
| Tổng nghĩa vụ đang đến hạn/quá hạn | 12.000.000 VND |

Khách hàng chủ động chuyển 12.000.000 VND. Giả định hợp đồng quy định thứ tự phân bổ là phí đến hạn, lãi quá hạn, gốc quá hạn, lãi trong hạn, rồi gốc đến hạn.

### 6.2. Kết quả phân bổ

| Thứ tự | Cấu phần | Số phải thu | Số phân bổ | Còn lại |
|---:|---|---:|---:|---:|
| 1 | Phí đến hạn | 200.000 | 200.000 | 0 |
| 2 | Lãi quá hạn | 1.000.000 | 1.000.000 | 0 |
| 3 | Gốc quá hạn | 3.000.000 | 3.000.000 | 0 |
| 4 | Lãi trong hạn | 800.000 | 800.000 | 0 |
| 5 | Gốc đến hạn | 7.000.000 | 7.000.000 | 0 |
| | **Tổng** | **12.000.000** | **12.000.000** | **0** |

Khoản thu được phân bổ hết. Gốc giảm 10.000.000 VND; lãi và phí được thu 2.000.000 VND. Nếu dư nợ gốc trước thu là 120.000.000 VND và không có điều chỉnh khác, dư nợ gốc sau thu là 110.000.000 VND. Không được giảm gốc 12.000.000 VND vì 2.000.000 VND đã được dùng thu lãi/phí.

### 6.3. Khách hàng chỉ trả 5.000.000 VND

Vẫn theo thứ tự giả định trên:
- Thu phí đến hạn 200.000 VND.
- Thu lãi quá hạn 1.000.000 VND.
- Còn 3.800.000 VND để phân bổ vào gốc quá hạn 3.000.000 VND.
- Còn 800.000 VND để phân bổ vào lãi trong hạn.
- Gốc đến hạn 7.000.000 VND chưa được thanh toán.

Kết quả:
- Phí, lãi quá hạn, gốc quá hạn và lãi trong hạn được thanh toán đủ.
- Gốc đến hạn còn thiếu 7.000.000 VND.
- Dư nợ gốc giảm 3.000.000 VND.
- Kỳ trả nợ không được đánh dấu hoàn tất vì còn gốc đến hạn chưa thu.

Việc đánh dấu trạng thái quá hạn sau phân bổ phải theo lịch và quy tắc sản phẩm; không tự xóa trạng thái quá hạn chỉ vì khách hàng đã nộp một phần tiền.

### 6.4. Khách hàng nộp nhiều hơn nghĩa vụ đến hạn

Nếu khách hàng nộp 15.000.000 VND trong khi nghĩa vụ theo ví dụ là 12.000.000 VND, phần 3.000.000 VND dư cần xử lý theo chỉ thị và hợp đồng:
- Nếu khách hàng đã chỉ thị trả trước gốc và điều kiện được đáp ứng, phân bổ phần dư vào gốc theo quy tắc.
- Nếu cần báo phí trả trước hạn hoặc phê duyệt, giữ phần tiền dư chờ hoàn tất.
- Nếu khách hàng chưa chỉ thị rõ, ghi nhận khoản tiền chưa phân bổ hoặc chờ xác minh.
- Nếu hợp đồng yêu cầu hoàn trả phần dư, thực hiện hoàn tiền đúng người và tài khoản sau kiểm soát.

Không tự ghi phần dư vào gốc nếu việc đó làm phát sinh phí, thay đổi lịch hoặc vượt quyền của khách hàng.

## 7. Trả nợ trước hạn và tất toán

### 7.1. Trả trước một phần gốc

Khách hàng có thể yêu cầu trả thêm gốc trước ngày đến hạn. Cần xác định:
- Hợp đồng có cho phép trả trước một phần không.
- Số tiền tối thiểu/tối đa và thời điểm được trả.
- Phí trả trước hạn và cách tính.
- Lãi phát sinh đến ngày giá trị.
- Thứ tự thu các nghĩa vụ đến hạn trước.
- Phần tiền còn lại được phân bổ vào gốc.
- Cách điều chỉnh lịch trả nợ sau trả trước.

Nếu khách hàng gửi 20 triệu VND để giảm gốc nhưng còn 1 triệu lãi và 0,5 triệu phí phải thu theo thứ tự hợp đồng, chỉ phần còn lại sau khi thu nghĩa vụ bắt buộc mới làm giảm gốc, trừ khi hợp đồng quy định khác.

### 7.2. Lựa chọn giảm kỳ trả hoặc rút ngắn thời hạn

Một số sản phẩm cho khách hàng lựa chọn:
- Giữ thời hạn, giảm số tiền phải trả mỗi kỳ.
- Giữ số tiền kỳ, rút ngắn thời hạn.
- Điều chỉnh theo lịch mới do ngân hàng tính toán.

Cần lưu lựa chọn của khách hàng, phương án tính, phê duyệt nếu cần và ngày hiệu lực. Không tự thay đổi lịch trả nợ chỉ từ việc ghi giảm gốc.

### 7.3. Báo số tiền tất toán

Số tiền tất toán thường gồm:
- Dư nợ gốc còn lại.
- Lãi đã phát sinh đến ngày tất toán dự kiến.
- Phí trả trước hạn nếu có.
- Phí và khoản phải thu khác thuộc phạm vi hợp đồng.
- Khoản điều chỉnh hoặc hoàn trả (nếu có).

Báo giá tất toán phải nêu ngày hiệu lực và thời hạn giá trị. Nếu khách hàng thanh toán sau ngày báo giá, cần tính lại lãi và phí. Không xác nhận tất toán nếu số tiền nhận thiếu so với nghĩa vụ tại ngày giá trị.

### 7.4. Tất toán thiếu tiền

Nếu khách hàng chuyển thấp hơn số tiền tất toán:
- Phân bổ khoản đã nhận theo quy tắc.
- Giảm các nghĩa vụ tương ứng.
- Giữ khoản vay ở trạng thái còn dư nợ.
- Thông báo số tiền còn phải trả và cách tính đến ngày mới.
- Không giải chấp tài sản bảo đảm hoặc đóng khoản vay khi còn nghĩa vụ.

### 7.5. Tất toán thừa tiền

Nếu khách hàng chuyển nhiều hơn số tiền tất toán, phần dư được xử lý theo chỉ thị và chính sách hoàn tiền. Cần kiểm tra nguồn tiền, tài khoản hoàn, quyền nhận và các khoản phí/điều chỉnh còn pending. Không giữ tiền thừa vô thời hạn hoặc tự chuyển sang khoản vay khác khi chưa có căn cứ.

### 7.6. Tất toán và giải phóng tài sản bảo đảm

Ghi nhận khoản vay đã tất toán khi toàn bộ nghĩa vụ thuộc phạm vi được thu đủ và hạch toán đúng. Việc giải chấp tài sản là quy trình riêng: cần kiểm tra tài sản có còn bảo đảm cho nghĩa vụ khác không, phê duyệt giải chấp và hoàn tất thủ tục giải đăng ký/giải phóng kiểm soát. Không tự động đánh dấu tài sản đã giải chấp chỉ vì dư nợ một khoản vay về 0.

## 8. Trả một khoản tiền cho nhiều khoản vay

### 8.1. Có chỉ thị phân bổ rõ

Nếu khách hàng chỉ định 5 triệu trả Loan A và 7 triệu trả Loan B, hệ thống phải kiểm tra tổng chỉ thị bằng số tiền nhận, mỗi khoản vay thuộc cùng khách hàng hoặc quan hệ được phép, và các cấu phần phải thu của từng khoản.

Mỗi phân bổ con cần có Loan ID, số tiền, cấu phần, ngày giá trị và liên kết với cùng Payment ID gốc. Tổng số phân bổ không vượt số tiền thực nhận.

### 8.2. Không có chỉ thị rõ

Nếu khách hàng chỉ ghi mã Customer ID trong khi có ba khoản vay, ngân hàng áp dụng quy tắc tự phân bổ đã được công bố nếu hợp đồng/chính sách cho phép. Nếu không có quy tắc đủ rõ, giữ khoản thu chờ xác minh. Không tự chọn khoản vay quá hạn hoặc khoản có dư nợ cao nhất mà không có căn cứ.

### 8.3. Khoản vay đồng nghĩa vụ hoặc đồng vay

Nếu nhiều người cùng có nghĩa vụ trả một khoản vay, xác định người chuyển tiền, Loan ID và phạm vi nghĩa vụ. Một khoản tiền được ghi nhận một lần cho khoản vay; không ghi giảm dư nợ ở cả hai hồ sơ người đồng vay như hai khoản riêng nếu chỉ có một nghĩa vụ chung.

### 8.4. Khoản vay khác đồng tiền

Nếu tiền nộp khác đồng tiền khoản vay, cần có cơ chế đổi tiền, tỷ giá áp dụng, thời điểm chốt tỷ giá, phí và số tiền quy đổi. Xác định ai chịu rủi ro tỷ giá và số tiền ròng được dùng trả nợ. Không dùng tỷ giá hiển thị ở thời điểm khách hàng tạo lệnh nếu tỷ giá thực tế tại ngày giá trị khác.

## 9. Bút toán và biến động số dư

### 9.1. Tiền vào tài khoản thu nợ trước khi phân bổ

Khi ngân hàng nhận 12 triệu VND nhưng chưa xác định khoản vay, bút toán khái niệm có thể là:

| Tài khoản khái niệm | Nợ | Có |
|---|---:|---:|
| Tiền/clearing nhận về | 12.000.000 | |
| Khoản thu chưa phân bổ | | 12.000.000 |

Khoản thu chưa phân bổ được theo dõi như một khoản chờ xử lý theo sơ đồ kế toán của ngân hàng. Dư nợ gốc và lãi/phí khoản vay chưa thay đổi chỉ vì tiền đã vào tài khoản chờ.

### 9.2. Phân bổ khoản thu vào khoản vay

Sau khi xác định đúng khoản vay và phân bổ 12 triệu theo ví dụ:

| Tài khoản khái niệm | Nợ | Có |
|---|---:|---:|
| Khoản thu chưa phân bổ | 12.000.000 | |
| Phải thu phí | | 200.000 |
| Phải thu lãi | | 1.800.000 |
| Cho vay khách hàng - gốc | | 10.000.000 |

Bút toán trên giả định lãi và phí đã được ghi nhận phải thu trước đó. Nếu khoản thu là doanh thu lãi/phí chưa ghi nhận, tài khoản Có tương ứng có thể là thu nhập theo sơ đồ kế toán được duyệt. Số dư khoản thu chưa phân bổ giảm 12 triệu và dư nợ gốc giảm 10 triệu.

### 9.3. Trích nợ từ tài khoản tiền gửi tại cùng ngân hàng

Nếu khách hàng chủ động xác nhận trích 12 triệu từ tài khoản thanh toán, bút toán khái niệm:

| Tài khoản khái niệm | Nợ | Có |
|---|---:|---:|
| Tiền gửi phải trả khách hàng | 12.000.000 | |
| Phải thu phí | | 200.000 |
| Phải thu lãi | | 1.800.000 |
| Cho vay khách hàng - gốc | | 10.000.000 |

Tiền gửi phải trả khách hàng giảm 12 triệu. Khoản vay giảm gốc 10 triệu; lãi/phí được tất toán 2 triệu. Nếu tài khoản nguồn bị phong tỏa hoặc số dư khả dụng không đủ, không thực hiện trích nợ vượt quyền.

### 9.4. Thu nợ qua tài khoản thu hộ/đối tác

Khi đối tác thu tiền thay ngân hàng, bút toán có thể đi qua tài khoản phải thu/clearing với đối tác. Cần đối chiếu tổng tiền nhận, phí đối tác, khoản trả lại và số tiền ròng được quyết toán. Không ghi giảm dư nợ theo báo cáo giao dịch của đối tác nếu chưa có căn cứ quyết toán theo hợp đồng tích hợp.

### 9.5. Reversal và hoàn trả

Nếu khoản thu đã ghi sổ nhưng sau đó bị trả lại hoặc phát hiện giao dịch không hợp lệ, phải có bút toán đảo/điều chỉnh liên kết với bút toán gốc. Cần xác định phần tiền thực tế đã hoàn ra, phần gốc/lãi/phí đã được ghi giảm và ảnh hưởng đến lịch trả nợ.

Không xóa lịch sử khoản thu cũ. Nếu đảo phần gốc, dư nợ tăng lại theo bút toán điều chỉnh hợp lệ; lãi phải thu và trạng thái quá hạn cần được tính lại theo ngày giá trị và hợp đồng.

### 9.6. Không nhầm giảm dư nợ với giảm hạn mức

Với khoản vay từng lần không quay vòng, trả gốc làm giảm dư nợ nhưng không tự khôi phục quyền rút lại số tiền đã trả. Với facility quay vòng, hạn mức khả dụng có thể được khôi phục theo hợp đồng sau khi thu nợ được ghi nhận. Phải xác định loại sản phẩm trước khi cập nhật hạn mức.

## 10. Ngày giá trị, lãi và lịch trả nợ sau khi thu

### 10.1. Ngày giá trị của khoản trả

Ngày giá trị là mốc dùng để xác định thời điểm khoản tiền được tính vào nghĩa vụ theo hợp đồng và quy tắc thanh toán. Có thể khác thời điểm khách hàng tạo lệnh hoặc thời điểm ngân hàng nhận thông điệp.

Cần quy định rõ với:
- Nộp tiền mặt trong giờ làm việc.
- Chuyển nội bộ cùng ngân hàng.
- Chuyển liên ngân hàng.
- Giao dịch cuối ngày.
- Ngày nghỉ/lễ.
- Kênh đối tác thu hộ.
- Khoản tiền bị treo do thiếu thông tin.

Không lùi ngày giá trị chỉ để tránh lãi quá hạn nếu không có căn cứ.

### 10.2. Tính lãi đến ngày trả

Lãi phải được tính đến ngày giá trị được chấp nhận. Nếu khoản tiền được nhận sau cut-off hoặc có ngày giá trị ngày làm việc tiếp theo, lãi có thể tiếp tục phát sinh theo hợp đồng. Giao diện cần hiển thị số tiền tạm tính và số tiền cuối cùng khi có thay đổi.

### 10.3. Cập nhật lịch trả nợ

Sau khi thu gốc, hệ thống phải xác định lịch mới:
- Kỳ hiện tại đã trả đủ hay còn thiếu.
- Kỳ tiếp theo và ngày đến hạn.
- Số tiền gốc/lãi mới.
- Số kỳ còn lại.
- Phương pháp điều chỉnh khi trả trước.
- Lãi phát sinh từ dư nợ mới.

Nếu khoản thu chỉ trả lãi/phí mà không đủ gốc đến hạn, lịch và trạng thái quá hạn phải phản ánh đúng phần gốc còn thiếu.

### 10.4. Điều chỉnh sau reversal

Nếu khoản thu bị đảo, lịch trả nợ phải được tính lại theo dư nợ và ngày giá trị của giao dịch gốc/đảo theo quy tắc. Không giữ lịch đã giảm gốc nếu bút toán trả gốc đã bị đảo hợp lệ.

## 11. Quyền, phê duyệt và kiểm soát

### 11.1. Xác thực người trả và người chỉ thị

Người chuyển tiền không nhất thiết là người có quyền yêu cầu thay đổi lịch, miễn phí hoặc tất toán khoản vay. Cần phân biệt quyền gửi tiền với quyền chỉ thị cách phân bổ, trả trước hạn hoặc yêu cầu hoàn tiền.

### 11.2. Trả nợ thông thường

Khoản trả theo kỳ có thể được xử lý tự động theo hợp đồng sau khi xác định đúng Loan ID. Tuy nhiên, thay đổi cách phân bổ, miễn/giảm phí hoặc sửa ngày giá trị cần đúng thẩm quyền.

### 11.3. Trả trước hạn và tất toán

Yêu cầu trả trước hạn có thể cần xác thực bổ sung, báo phí, xác nhận số tiền và phê duyệt theo sản phẩm. Nhân viên không tự miễn phí hoặc đổi phương án giảm kỳ/rút ngắn thời hạn ngoài quyền.

### 11.4. Maker-checker và điều chỉnh thủ công

Người nhập chỉ thị phân bổ thủ công không tự phê duyệt điều chỉnh nếu chính sách yêu cầu tách vai trò. Mọi thay đổi cấu phần gốc/lãi/phí, miễn/giảm, backdate hoặc reversal phải có căn cứ, người duyệt và dấu vết.

### 11.5. Bên thứ ba trả thay

Nếu bên thứ ba nộp tiền, cần xác định thông tin người trả, người vay, Loan ID, mục đích và các kiểm tra theo chính sách. Việc bên thứ ba thanh toán không tự trao quyền cho họ sửa hợp đồng hoặc yêu cầu giải chấp tài sản.

## 12. Retry và hai khoản trả nợ độc lập

### 12.1. Một khoản trả nợ bị gửi lại

Khách hàng chuyển 12 triệu VND với Payment ID PAY-001. Ngân hàng nhận tiền, phân bổ và ghi sổ thành công nhưng phản hồi về ứng dụng bị timeout. Ứng dụng gửi lại PAY-001 với cùng số tiền, cùng tài khoản nguồn và cùng Loan ID.

Ngân hàng phải tra cứu giao dịch gốc và trả trạng thái hiện tại. Retry không được:
- Nhận thêm 12 triệu từ cùng một lệnh thanh toán.
- Tạo thêm một khoản thu chưa phân bổ.
- Phân bổ lại 12 triệu vào gốc/lãi/phí.
- Giảm dư nợ gốc thêm lần nữa.
- Đánh dấu thêm một kỳ đã thanh toán.
- Thu phí thanh toán hoặc phí trả nợ lần thứ hai.

### 12.2. Hai khoản trả nợ độc lập

Khách hàng có thể chủ động thực hiện hai khoản trả nợ riêng, mỗi khoản có Payment ID khác nhau, số tiền và chỉ thị riêng. Ví dụ PAY-001 trả kỳ đến hạn 12 triệu; PAY-002 trả trước gốc 20 triệu vào ngày khác theo phê duyệt. Đây là hai khoản tiền độc lập và cả hai đều có thể làm giảm nghĩa vụ nếu được nhận, phân bổ và hạch toán hợp lệ.

Không gộp hai khoản chỉ vì cùng người vay, cùng tài khoản nguồn và cùng Loan ID. Cũng không coi hai khoản độc lập là retry chỉ vì số tiền giống nhau.

### 12.3. Cùng Payment ID nhưng nội dung thay đổi

Nếu cùng Payment ID nhưng số tiền, đồng tiền, tài khoản nguồn, Loan ID hoặc chỉ thị phân bổ thay đổi, hệ thống phải báo xung đột. Không ghi đè giao dịch đã xác nhận. Khách hàng phải lập giao dịch mới hoặc thực hiện yêu cầu điều chỉnh theo quy trình.

### 12.4. Một khoản tiền được phân bổ cho nhiều khoản vay

Một Payment ID có thể có nhiều dòng phân bổ con nếu khách hàng chỉ thị rõ và chính sách cho phép. Tổng các dòng phân bổ không vượt số tiền thực nhận. Retry Payment ID không được tạo lại các dòng con hoặc ghi giảm các khoản vay lần thứ hai.

### 12.5. Hai lệnh cùng lúc trên một khoản vay

Nếu hai Payment ID độc lập được nhận gần nhau, mỗi khoản phải được ghi nhận đúng một lần. Hệ thống phải cập nhật dư nợ theo thứ tự hiệu lực và không để cả hai cùng đọc một số dư cũ rồi ghi giảm vượt dư nợ. Nếu khoản thứ hai là khoản trả trước gốc, kiểm tra khoản thứ nhất đã phân bổ và lịch mới trước khi tính số tiền còn có thể trả trước.

## 13. Ngoại lệ nghiệp vụ

| Tình huống | Rủi ro | Cách xử lý |
|---|---|---|
| Tiền đã vào nhưng thiếu Loan ID | Phân bổ sai khoản vay | Đưa vào khoản thu chờ phân bổ; tra cứu người trả và chỉ thị |
| Một khách hàng có nhiều khoản vay | Ghi giảm nhầm khoản | Yêu cầu chỉ thị hoặc áp dụng quy tắc đã công bố |
| Nội dung chuyển khoản sai mã khoản vay | Ghi nhận sai nghĩa vụ | Xác minh trước phân bổ; lưu sửa mã và căn cứ |
| Người chuyển khác người vay | Sai người trả hoặc sai quyền chỉ thị | Xác minh bên trả và liên kết với nghĩa vụ |
| Tiền đến thiếu so với kỳ | Kỳ bị đánh dấu đã trả đủ sai | Phân bổ theo thứ tự; giữ phần nghĩa vụ còn thiếu |
| Tiền đến nhiều hơn nghĩa vụ đến hạn | Phân bổ thừa không có chỉ thị | Giữ phần dư hoặc trả trước gốc theo điều kiện/chỉ thị |
| Trả trước hạn nhưng chưa báo phí | Thu thiếu phí hoặc phân bổ sai | Tính phí theo hợp đồng và xác nhận trước khi hoàn tất |
| Báo giá tất toán đã hết hiệu lực | Số tiền nhận không đủ | Tính lại lãi/phí; giữ khoản thiếu và thông báo |
| Tiền vào sau cut-off | Dùng sai ngày giá trị | Áp dụng quy tắc cut-off và tính lãi đúng ngày |
| Chuyển khoản bị trả lại | Ghi giảm dư nợ dù tiền không còn | Đối chiếu tiền về và reversal; khôi phục cấu phần theo căn cứ |
| Đối tác báo thành công nhưng chưa quyết toán | Ghi giảm khoản vay quá sớm | Theo dõi clearing/settlement và trạng thái chờ |
| Một Payment ID gửi lại sau timeout | Thu và phân bổ hai lần | Tra cứu Payment ID gốc, trả trạng thái đã có |
| Hai Payment ID độc lập cùng số tiền | Gộp nhầm hai khoản | Xử lý riêng, đối chiếu số dư sau khoản thứ nhất |
| Hai khoản thu đồng thời vượt dư nợ còn lại | Ghi giảm vượt nghĩa vụ | Khóa/cập nhật số dư tuần tự; phần dư chờ xử lý/hoàn |
| Trả nợ vào khoản vay đã tất toán | Thu thừa hoặc gắn sai khoản | Xác minh trạng thái, xử lý tiền dư theo chỉ thị |
| Khoản vay đang cơ cấu | Áp dụng sai lịch cũ | Dùng lịch và điều khoản cơ cấu có hiệu lực |
| Khoản vay đang tranh chấp/thi hành | Phân bổ trái lệnh hoặc thỏa thuận | Kiểm tra hạn chế và thẩm quyền trước xử lý |
| Khách hàng trả bằng ngoại tệ khác đồng tiền vay | Sai tỷ giá và số tiền giảm nợ | Chốt tỷ giá/ngày giá trị/phí theo hợp đồng |
| Trả thay bởi bên thứ ba | Thiếu dữ liệu nguồn tiền/quyền | Xác minh và lưu thông tin bên trả |
| Miễn/giảm phí không có phê duyệt | Thu sai hoặc thất thoát | Yêu cầu cấp duyệt và lưu căn cứ |
| Reversal không liên kết giao dịch gốc | Sai lịch sử và dư nợ | Liên kết Payment ID/Journal ID gốc; đảo đúng cấu phần |
| Khoản thu đã phân bổ nhưng lịch chưa cập nhật | Khách hàng thấy còn nợ dù đã trả | Đối soát posting và lịch; cập nhật đúng một lần |
| Khoản thu chờ không có người xử lý | Tiền bị treo kéo dài | Gán tuổi khoản, chủ sở hữu và SLA xử lý |

### 13.1. Khoản tiền không xác định được người vay

Nếu thông tin người chuyển và nội dung không đủ, tiền được giữ ở tài khoản chờ theo quy định. Nhân viên tra cứu tham chiếu, liên hệ theo kênh hợp lệ và lưu kết quả. Không phân bổ dựa trên suy đoán từ số tiền hoặc thời điểm.

### 13.2. Tiền đến sau khi khoản vay đã tất toán

Nếu khoản vay đã tất toán nhưng một khoản chuyển tiền cũ đến muộn, cần xác minh Payment ID, ngày khởi tạo, nghĩa vụ và trạng thái khoản vay. Nếu không còn nghĩa vụ, xử lý tiền thừa theo quy trình hoàn trả hoặc chỉ thị hợp lệ; không tự chuyển sang khoản vay khác.

### 13.3. Trả tiền nhưng yêu cầu hủy sau đó

Sau khi tiền đã nhận và phân bổ, khách hàng có thể yêu cầu hoàn/hủy. Cần xác định giao dịch có thể đảo theo quy định không, tiền đã được quyết toán chưa, có ảnh hưởng đến lãi/quá hạn và có cần phê duyệt. Không xóa bút toán chỉ vì khách hàng đổi ý.

## 14. Đối soát khoản thu và dư nợ

### 14.1. Đối soát theo Payment ID

Mỗi Payment ID cần có:
- Số tiền khách hàng gửi.
- Số tiền ngân hàng thực nhận.
- Phí và chênh lệch nếu có.
- Số tiền được phân bổ.
- Các dòng phân bổ vào từng Loan ID/cấu phần.
- Số tiền chưa phân bổ hoặc hoàn lại.
- Journal ID và trạng thái hạch toán.
- Mã tham chiếu kênh/đối tác.
- Lịch sử retry và trạng thái cuối.

Tổng phân bổ + tiền chờ/hoàn phải đối chiếu được với số tiền thực nhận theo quy tắc phí và tỷ giá. Không để số tiền biến mất giữa tài khoản thu hộ, khoản thu chờ và sổ khoản vay.

### 14.2. Đối soát theo khoản vay

Đối chiếu dư nợ gốc đầu kỳ, khoản giải ngân, khoản trả gốc, điều chỉnh hợp lệ và dư nợ cuối kỳ. Đối chiếu lãi/phí phải thu, đã thu, miễn/giảm và còn lại. Lịch trả nợ phải khớp các khoản đã hạch toán và ngày giá trị.

Công thức khái quát:

\[
\text{Dư nợ gốc cuối kỳ}
=
\text{Dư nợ gốc đầu kỳ}
+
\text{Giải ngân đã ghi sổ}
-
\text{Gốc đã thu}
+
\text{Điều chỉnh gốc hợp lệ}
\]

Không trừ tổng số tiền khách hàng nộp khỏi dư nợ gốc nếu khoản thu có phần lãi, phí hoặc khoản chờ phân bổ.

### 14.3. Đối soát tài khoản tiền gửi và nguồn tiền

Nếu khách hàng trả từ tài khoản tiền gửi tại ngân hàng, đối chiếu số tiền ghi Nợ tài khoản nguồn với khoản thu khoản vay. Nếu trả từ ngân hàng khác/đối tác, đối chiếu clearing, quyết toán và khoản tiền vào. Nếu thu tiền mặt, đối chiếu chứng từ quầy và tài khoản quỹ.

### 14.4. Đối soát cuối ngày

Báo cáo cần thể hiện:
- Tổng khoản thu theo kênh và đồng tiền.
- Tổng tiền nhận, tiền chờ phân bổ, tiền đã phân bổ, tiền hoàn và khoản bị trả lại.
- Số tiền phân bổ vào gốc, lãi trong hạn, lãi quá hạn, phí và phạt.
- Số lượng Payment ID, số lần retry và số giao dịch bị xung đột.
- Các khoản thu không xác định Loan ID.
- Các khoản thu đã nhận nhưng chưa hạch toán.
- Các khoản hạch toán nhưng chưa có xác nhận quyết toán nếu áp dụng.
- Reversal/return và các khoản cần khôi phục dư nợ.
- Dư nợ, lịch trả nợ và trạng thái quá hạn trước/sau phân bổ.
- Chênh lệch giữa tài khoản thu hộ, clearing, sổ khoản vay và sổ cái.
- Tuổi khoản unknown và người phụ trách xử lý.

### 14.5. Xử lý giao dịch UNKNOWN

Khi kênh bị timeout, tra cứu Payment ID, mã tham chiếu, tài khoản nguồn/đích, trạng thái clearing, tài khoản thu nợ, dòng phân bổ và Journal ID. Phân loại:
- Chưa nhận tiền: không ghi giảm nghĩa vụ.
- Đã nhận nhưng chưa định danh: giữ khoản thu chờ.
- Đã định danh nhưng chưa phân bổ: tiếp tục xác minh/chờ phê duyệt.
- Đã phân bổ và hạch toán: trả trạng thái gốc, không phân bổ lại.
- Đã trả lại/reversal: cập nhật theo bút toán và dòng tiền thực tế.
- Không đủ dữ liệu: giữ unknown, gán người xử lý và không tạo lệnh thu mới thay thế.

Không hướng dẫn khách hàng gửi lại khoản tiền chỉ vì ứng dụng chưa hiện kết quả nếu chưa xác định khoản gốc đã được nhận hay chưa.

## 15. Yêu cầu khi tải cao

### 15.1. Độ trễ theo từng chặng

Theo dõi thời gian từ khi khách hàng khởi tạo đến khi ngân hàng nhận tiền, định danh khoản vay, tính nghĩa vụ, phân bổ, ghi sổ và cập nhật lịch. Đo thông lượng đỉnh, p95/p99, tỷ lệ timeout, tỷ lệ khoản thu chờ, tuổi khoản unknown và tỷ lệ sai lệch đối soát.

Mục tiêu thời gian phải theo SLA của từng kênh. Không dùng một con số chung cho tiền mặt, chuyển khoản liên ngân hàng và đối tác thu hộ vì thời điểm quyết toán khác nhau.

### 15.2. Không phân bổ một Payment ID hai lần

Khi nhiều retry đến đồng thời, chỉ một lần được ghi nhận khoản thu và tạo dòng phân bổ. Các lần sau phải trả trạng thái đã có. Nếu giao dịch đã nhận tiền nhưng phân bổ chưa xong, retry chỉ tiếp tục cùng trạng thái chờ; không tạo thêm khoản thu.

### 15.3. Tính đúng số dư khi nhiều khoản trả cùng lúc

Hai Payment ID độc lập trên cùng Loan ID có thể cùng làm giảm nghĩa vụ. Hệ thống phải cập nhật theo thứ tự hiệu lực và tính lại số phải thu sau mỗi khoản. Tổng gốc được thu không vượt dư nợ gốc có thể thu; phần tiền dư phải được xử lý theo chỉ thị, không tạo số dư âm giả.

### 15.4. Không dùng lại một khoản tiền cho nhiều khoản vay

Một Payment ID có thể được chia cho nhiều khoản vay nếu có chỉ thị hợp lệ, nhưng tổng các dòng phân bổ không vượt số tiền nhận. Hai yêu cầu phân bổ đồng thời không được cùng sử dụng toàn bộ một khoản tiền chờ.

### 15.5. Cập nhật lịch và lãi nhất quán

Khi khoản thu gốc được ghi sổ, lịch trả nợ và số dư tính lãi phải phản ánh cùng ngày giá trị. Không để sổ khoản vay giảm gốc nhưng hệ thống tính lãi vẫn dùng dư nợ cũ quá thời gian SLA đã cam kết.

### 15.6. Hàng đợi khoản thu chưa rõ

Mỗi khoản unknown phải có Payment ID, số tiền, đồng tiền, khách hàng/người trả đã biết, Loan ID nếu có, kênh, thời điểm, trạng thái cuối đã biết, tuổi khoản và người xử lý. Cảnh báo theo giá trị và thời gian tồn; ưu tiên khoản lớn, khoản gần ngày đến hạn hoặc có nguy cơ làm khách hàng bị ghi nhận quá hạn sai.

## 16. Hồ sơ và dấu vết kiểm toán

Mỗi khoản trả nợ cần đủ dữ liệu để tái dựng nguồn tiền, chỉ thị, thứ tự phân bổ, bút toán và số dư trước/sau.

| Nhóm dữ liệu | Nội dung |
|---|---|
| Người trả | Customer ID, người chuyển, quan hệ với người vay và dữ liệu xác minh |
| Khoản vay | Loan ID, Facility ID, hợp đồng, đồng tiền, trạng thái và lịch |
| Khoản thu | Payment ID, kênh, số tiền, đồng tiền, tài khoản nguồn/đích |
| Tham chiếu | Mã ngân hàng gửi/đối tác, nội dung chuyển khoản và mã khách hàng nhập |
| Thời điểm | Khởi tạo, nhận tiền, ngày giá trị, phân bổ, ghi sổ và quyết toán |
| Chỉ thị | Trả kỳ, trả quá hạn, trả trước gốc, tất toán hoặc chia nhiều khoản vay |
| Nghĩa vụ | Gốc, lãi trong hạn/quá hạn, phí, phạt và số phải thu tại ngày giá trị |
| Phân bổ | Thứ tự, số tiền từng cấu phần, số còn lại và tiền chờ |
| Phê duyệt | Người lập, người kiểm tra, người duyệt, miễn/giảm phí và ngoại lệ |
| Hạch toán | Journal ID, tài khoản khái niệm, ngày ghi sổ và trạng thái |
| Lịch trả nợ | Kỳ đã trả, kỳ còn lại, số tiền mới và phương án điều chỉnh |
| Hậu xử lý | Return, reversal, hoàn tiền, điều chỉnh và lý do |
| Đối soát | Chênh lệch, kết quả tra cứu, người xử lý và thời điểm đóng |

Không ghi đè Payment ID, chỉ thị hoặc bút toán đã xác nhận. Mọi điều chỉnh phải liên kết giao dịch gốc và lưu phiên bản, người thực hiện, người duyệt, thời điểm và căn cứ.

## 17. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí dưới đây kiểm tra nhận tiền, định danh, phân bổ, bút toán, lịch trả nợ, retry, trả trước hạn và đối soát. Thứ tự phân bổ, phí, ngày giá trị và cách xử lý cụ thể phải theo hợp đồng và chính sách sản phẩm.

| Mã | Điều kiện kiểm tra | Kết quả mong đợi |
|---|---|---|
| BANK-REPAY-ALLOC-01 | Khách hàng nộp đúng số tiền kỳ đến hạn | Phân bổ đủ các cấu phần theo thứ tự hợp đồng; cập nhật kỳ đã trả |
| BANK-REPAY-ALLOC-02 | Khách hàng nộp thiếu nghĩa vụ | Phân bổ theo thứ tự; giữ phần nghĩa vụ còn thiếu và trạng thái quá hạn phù hợp |
| BANK-REPAY-ALLOC-03 | Khách hàng nộp nhiều hơn nghĩa vụ đến hạn | Phần dư được xử lý theo chỉ thị/hợp đồng; không tự phân bổ sai |
| BANK-REPAY-ALLOC-04 | Khoản tiền đã nhận nhưng thiếu Loan ID | Đưa vào khoản thu chờ; chưa giảm dư nợ |
| BANK-REPAY-ALLOC-05 | Khách hàng có nhiều khoản vay, không chỉ định khoản | Áp dụng quy tắc tự phân bổ đã công bố hoặc giữ chờ xác minh |
| BANK-REPAY-ALLOC-06 | Người chuyển khác người vay | Xác minh người trả và nghĩa vụ; không tự gán quyền sửa hợp đồng |
| BANK-REPAY-ALLOC-07 | Payment ID có đủ mã khoản vay và chỉ thị hợp lệ | Liên kết đúng Loan ID và nội dung trả |
| BANK-REPAY-ALLOC-08 | Nội dung chuyển khoản sai hoặc thiếu mã | Tra cứu/xác minh; không tự chọn khoản vay |
| BANK-REPAY-ALLOC-09 | Tiền gửi đã vào nhưng chưa phân bổ | Dư nợ gốc/lãi/phí không đổi; khoản thu chờ được theo dõi |
| BANK-REPAY-ALLOC-10 | Khoản thu được phân bổ vào nhiều cấu phần | Tổng phân bổ khớp số tiền được sử dụng; từng cấu phần có số riêng |
| BANK-REPAY-ALLOC-11 | Thứ tự phân bổ theo hợp đồng | Phân bổ đúng thứ tự và phiên bản quy tắc có hiệu lực |
| BANK-REPAY-ALLOC-12 | Khoản thu 12 triệu theo ví dụ | Thu 200 nghìn phí, 1 triệu lãi quá hạn, 3 triệu gốc quá hạn, 800 nghìn lãi trong hạn và 7 triệu gốc đến hạn |
| BANK-REPAY-ALLOC-13 | Khách hàng nộp 5 triệu theo ví dụ | Phân bổ đúng thứ tự; gốc đến hạn còn thiếu 7 triệu; không đánh dấu kỳ hoàn tất |
| BANK-REPAY-ALLOC-14 | Khách hàng trả trước một phần gốc | Kiểm tra điều kiện, phí, lãi và phê duyệt; chỉ phần hợp lệ làm giảm gốc |
| BANK-REPAY-ALLOC-15 | Trả trước làm thay đổi lịch | Cập nhật lịch theo phương án khách hàng chọn và hợp đồng |
| BANK-REPAY-ALLOC-16 | Khách hàng yêu cầu báo số tiền tất toán | Tính gốc, lãi đến ngày, phí và thời hạn hiệu lực của báo giá |
| BANK-REPAY-ALLOC-17 | Tiền tất toán nhận thiếu | Phân bổ phần nhận; khoản vay chưa tất toán; thông báo số còn thiếu |
| BANK-REPAY-ALLOC-18 | Tiền tất toán nhận thừa | Xử lý phần dư theo chỉ thị và quy trình hoàn trả; không tự chuyển khoản vay khác |
| BANK-REPAY-ALLOC-19 | Khoản vay tất toán nhưng còn khoản thu đến muộn | Xác minh giao dịch gốc; xử lý tiền dư theo quy trình |
| BANK-REPAY-ALLOC-20 | Một Payment ID chia cho hai Loan ID theo chỉ thị | Tạo dòng phân bổ con riêng; tổng không vượt tiền thực nhận |
| BANK-REPAY-ALLOC-21 | Không có chỉ thị chia khoản thu nhiều Loan ID | Không tự phân bổ nếu chính sách không cho phép |
| BANK-REPAY-ALLOC-22 | Khoản vay đồng nghĩa vụ có một khoản trả | Ghi nhận một lần vào nghĩa vụ chung, không giảm trùng ở hai hồ sơ |
| BANK-REPAY-ALLOC-23 | Khoản trả bằng đồng tiền khác khoản vay | Áp dụng tỷ giá, phí và ngày giá trị theo hợp đồng |
| BANK-REPAY-ALLOC-24 | Trích nợ tài khoản thanh toán tại cùng ngân hàng | Giảm số dư tiền gửi đúng số tiền và ghi nhận phân bổ khoản vay |
| BANK-REPAY-ALLOC-25 | Tài khoản nguồn bị phong tỏa hoặc không đủ khả dụng | Không trích nợ vượt quyền/số dư khả dụng |
| BANK-REPAY-ALLOC-26 | Chuyển khoản liên ngân hàng mới ở trạng thái gửi đi | Chưa giảm dư nợ trước khi xác nhận nhận tiền theo quy tắc |
| BANK-REPAY-ALLOC-27 | Đối tác thu hộ báo thành công nhưng chưa quyết toán | Giữ trạng thái chờ phù hợp; đối soát clearing trước posting nếu cần |
| BANK-REPAY-ALLOC-28 | Cùng Payment ID gửi lại sau timeout | Trả trạng thái gốc; không nhận, phân bổ hoặc hạch toán lần hai |
| BANK-REPAY-ALLOC-29 | Cùng Payment ID nhưng số tiền/Loan ID thay đổi | Báo xung đột; không ghi đè khoản thu đã xác nhận |
| BANK-REPAY-ALLOC-30 | Hai Payment ID độc lập cùng số tiền trên một Loan ID | Xử lý riêng; mỗi khoản được hạch toán một lần |
| BANK-REPAY-ALLOC-31 | Hai khoản thu độc lập đồng thời | Cập nhật dư nợ tuần tự; tổng gốc thu không vượt dư nợ có thể thu |
| BANK-REPAY-ALLOC-32 | Retry của Payment ID đã phân bổ nhưng chưa trả phản hồi | Tra cứu dòng phân bổ và trả trạng thái; không tạo dòng con mới |
| BANK-REPAY-ALLOC-33 | Khoản thu bị trả lại sau khi ghi sổ | Đảo/điều chỉnh đúng cấu phần theo dòng tiền và căn cứ |
| BANK-REPAY-ALLOC-34 | Reversal của khoản thu gốc | Liên kết Journal ID/Payment ID gốc; khôi phục dư nợ và lịch đúng |
| BANK-REPAY-ALLOC-35 | Ngày nhận tiền khác ngày giá trị | Tính lãi và trạng thái kỳ theo ngày giá trị hợp lệ |
| BANK-REPAY-ALLOC-36 | Khoản thu sau cut-off | Áp dụng quy tắc ngày làm việc/ngày giá trị; không backdate tùy tiện |
| BANK-REPAY-ALLOC-37 | Phí trả trước hạn được miễn/giảm | Có phê duyệt đúng thẩm quyền và dấu vết |
| BANK-REPAY-ALLOC-38 | Thu phí và lãi | Không ghi giảm gốc bằng phần tiền đã dùng thu phí/lãi |
| BANK-REPAY-ALLOC-39 | Khoản vay từng lần nhận tiền gốc | Không tự khôi phục hạn mức rút vốn nếu hợp đồng không cho phép |
| BANK-REPAY-ALLOC-40 | Facility quay vòng nhận tiền gốc | Khôi phục hạn mức theo điều khoản sau khi khoản thu được ghi nhận |
| BANK-REPAY-ALLOC-41 | Đối soát Payment ID với tài khoản thu hộ | Tổng tiền nhận, phân bổ, chờ và hoàn trả khớp |
| BANK-REPAY-ALLOC-42 | Đối soát dư nợ khoản vay cuối ngày | Dư nợ đầu kỳ + giải ngân - gốc đã thu +/- điều chỉnh khớp dư nợ cuối kỳ |
| BANK-REPAY-ALLOC-43 | Đối soát lãi/phí | Số phải thu, đã thu, miễn/giảm và còn lại khớp |
| BANK-REPAY-ALLOC-44 | Khoản thu UNKNOWN | Giữ trạng thái unknown, tra cứu mã gốc trước retry/hoàn tiền |
| BANK-REPAY-ALLOC-45 | Khoản thu chưa phân bổ tồn quá SLA | Có tuổi khoản, lý do, người xử lý và cảnh báo |
| BANK-REPAY-ALLOC-46 | Tải cao với nhiều retry cùng Payment ID | Chỉ một khoản thu và một bộ phân bổ được ghi nhận |
| BANK-REPAY-ALLOC-47 | Tải cao với hai Payment ID độc lập | Cả hai được xử lý đúng một lần; số dư không giảm vượt nghĩa vụ |
| BANK-REPAY-ALLOC-48 | Cập nhật dư nợ và lịch trả nợ | Hai cấu phần phản ánh cùng ngày giá trị trong SLA |
| BANK-REPAY-ALLOC-49 | Tra cứu khoản trả nợ đã hoàn tất | Tái dựng được người trả, Payment ID, Loan ID, chỉ thị, phân bổ, bút toán và số dư |
| BANK-REPAY-ALLOC-50 | Điều chỉnh thủ công cấu phần gốc/lãi/phí | Có căn cứ, maker-checker, phê duyệt và liên kết giao dịch gốc |

## 18. Ví dụ tổng hợp và kết quả đối chiếu

### 18.1. Tình huống

Khách hàng Nguyễn An có khoản vay LN-001. Tại ngày giá trị 20/12/2026, khoản vay có:
- Dư nợ gốc trước thu: 120.000.000 VND.
- Phí đến hạn: 200.000 VND.
- Lãi quá hạn: 1.000.000 VND.
- Gốc quá hạn: 3.000.000 VND.
- Lãi trong hạn: 800.000 VND.
- Gốc đến hạn: 7.000.000 VND.

Hợp đồng quy định thứ tự thu: phí đến hạn, lãi quá hạn, gốc quá hạn, lãi trong hạn, gốc đến hạn. Khách hàng chuyển 12.000.000 VND từ tài khoản tại ngân hàng và chỉ định LN-001. Payment ID là PAY-001.

Sau khi khoản thu được ghi sổ thành công, ứng dụng không nhận được phản hồi và gửi lại PAY-001 cùng dữ liệu. Sau đó khách hàng chủ động tạo PAY-002 trị giá 5.000.000 VND để trả trước một phần gốc, với yêu cầu và phê duyệt trả trước hợp lệ riêng. Giả định PAY-002 được nhận vào ngày giá trị tiếp theo, không có khoản đến hạn mới, phí trả trước đã được thu riêng và toàn bộ 5 triệu được phân bổ vào gốc.

### 18.2. Kết quả PAY-001

PAY-001 được phân bổ:
- 200.000 VND phí.
- 1.000.000 VND lãi quá hạn.
- 3.000.000 VND gốc quá hạn.
- 800.000 VND lãi trong hạn.
- 7.000.000 VND gốc đến hạn.

Tổng phân bổ là 12.000.000 VND. Gốc giảm 10.000.000 VND; dư nợ gốc sau PAY-001 là 110.000.000 VND. Lãi và phí được thu đủ theo dữ kiện.

Retry PAY-001 phải trả lại kết quả của khoản thu đã hạch toán. Không giảm dư nợ thêm 10 triệu, không thu thêm 2 triệu lãi/phí và không đánh dấu kỳ thanh toán lần thứ hai.

### 18.3. Kết quả PAY-002

PAY-002 có Payment ID riêng và chỉ thị trả trước gốc đã được xác nhận. Đây là khoản trả độc lập. Theo giả định, 5.000.000 VND được phân bổ vào gốc.

Dư nợ gốc sau PAY-002 là:

\[
110.000.000 - 5.000.000 = 105.000.000\ \text{VND}
\]

Hệ thống cập nhật lịch trả nợ theo phương án đã được chấp thuận. Nếu hợp đồng yêu cầu giữ nguyên số tiền kỳ và rút ngắn thời hạn, lịch mới phải phản ánh phương án đó; không chỉ cập nhật dư nợ mà bỏ quên lịch.

### 18.4. Đối chiếu cuối ngày

| Chỉ tiêu | Trước PAY-001 | Sau PAY-001 | Sau PAY-002 |
|---|---:|---:|---:|
| Dư nợ gốc | 120.000.000 | 110.000.000 | 105.000.000 |
| Phí đến hạn | 200.000 | 0 | 0 |
| Lãi quá hạn | 1.000.000 | 0 | 0 |
| Gốc quá hạn | 3.000.000 | 0 | 0 |
| Lãi trong hạn kỳ này | 800.000 | 0 | 0 |
| Gốc đến hạn kỳ này | 7.000.000 | 0 | 0 |
| Tiền nhận PAY-001 | 0 | 12.000.000 | 12.000.000 |
| Tiền nhận PAY-002 | 0 | 0 | 5.000.000 |
| Số lần hạch toán PAY-001 | 0 | 1 | 1 |
| Số lần hạch toán PAY-002 | 0 | 0 | 1 |

Đối soát phải thể hiện hai Payment ID độc lập, một attempt retry của PAY-001, tổng tiền nhận 17 triệu VND, tổng gốc giảm 15 triệu VND, tổng lãi/phí thu 2 triệu VND và dư nợ gốc cuối là 105 triệu VND. Không có dòng phân bổ hoặc bút toán trùng do retry.

### 18.5. Kết luận kiểm tra

Nghiệp vụ trả nợ chỉ hoàn tất khi ngân hàng xác định được tiền thực nhận, người trả, khoản vay, chỉ thị và ngày giá trị; áp dụng đúng thứ tự phân bổ; ghi nhận riêng gốc/lãi/phí; cập nhật dư nợ và lịch trả nợ; đồng thời đối soát được Payment ID với dòng tiền và bút toán.

Trong ví dụ, PAY-001 là một khoản trả kỳ đã được ghi sổ và gửi lại do timeout nên chỉ có một lần phân bổ. PAY-002 là khoản trả trước gốc độc lập nên được ghi nhận thêm một lần. Tổng tiền khách hàng nộp là 17 triệu VND, nhưng dư nợ gốc chỉ giảm 15 triệu VND vì 2 triệu VND của PAY-001 được dùng thu lãi và phí. Đây là cách đối chiếu cần giữ nhất quán giữa thông tin khách hàng nhìn thấy, sổ khoản vay và sổ cái ngân hàng.
