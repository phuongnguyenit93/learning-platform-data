# Thực hành kiểm tra một hồ sơ đủ điều kiện giải ngân từng phần

Giải ngân từng phần là việc ngân hàng giải ngân nhiều lần trong phạm vi một khoản vay hoặc hạn mức đã được phê duyệt, theo tiến độ và điều kiện của hợp đồng. Mỗi lần giải ngân phải có số tiền, chứng từ, người thụ hưởng, ngày giá trị, phê duyệt và trạng thái hạch toán riêng. Tổng số tiền đã giải ngân và các khoản đang được giữ/chờ không được vượt phần hạn mức còn được phép sử dụng.

Trong nghiệp vụ này cần phân biệt năm con số: hạn mức được phê duyệt; phần hạn mức còn hiệu lực; số tiền đủ điều kiện giải ngân tại thời điểm kiểm tra; số tiền của yêu cầu giải ngân hiện tại; và dư nợ gốc đã ghi nhận. Hạn mức được duyệt không đồng nghĩa khách hàng có thể rút toàn bộ ngay lập tức. Một đợt giải ngân chỉ được thực hiện khi các điều kiện chung của khoản vay và điều kiện riêng của đợt đó đã được đáp ứng.

Bài thực hành sử dụng một khoản vay tài trợ mua máy móc có tổng chi phí hợp lệ 1,5 tỷ VND, ngân hàng tài trợ tối đa 80%, tương ứng hạn mức 1,2 tỷ VND; khách hàng phải góp vốn tự có 300 triệu VND. Khoản vay được rút thành hai đợt 700 triệu và 500 triệu theo hai bộ chứng từ riêng. Người học sẽ kiểm tra hồ sơ, tính số tiền từng đợt, xác định điều kiện giải ngân, theo dõi hạn mức và dư nợ, đọc bút toán và xử lý trường hợp gửi lại yêu cầu do timeout.

Các số liệu và điều kiện trong ví dụ là giả định để luyện tập. Hạn mức, tỷ lệ tài trợ, thứ tự sử dụng vốn tự có, điều kiện tài sản bảo đảm, ngày tính lãi, thẩm quyền và biểu phí thực tế phải theo quyết định tín dụng, hợp đồng, phụ lục giải ngân và chính sách có hiệu lực của ngân hàng.

## 1. Phân biệt hạn mức, giải ngân và dư nợ

### 1.1. Hạn mức được phê duyệt

Hạn mức hoặc số tiền cho vay được phê duyệt là mức tối đa ngân hàng chấp thuận theo quyết định tín dụng. Hạn mức gắn với khách hàng, sản phẩm, mục đích, đồng tiền, thời hạn, tài sản bảo đảm và điều kiện sử dụng.

Ví dụ ngân hàng phê duyệt 1.200.000.000 VND. Đây là giới hạn cấp tín dụng, không phải số tiền đã chuyển cho khách hàng hoặc nhà cung cấp. Nếu chưa giải ngân, dư nợ gốc có thể bằng 0.

### 1.2. Phần hạn mức còn được phép giải ngân

Phần hạn mức còn được phép giải ngân được tính sau khi xét số đã giải ngân, số đã được giữ cho các yêu cầu đang xử lý, các phần bị khóa và các điều kiện còn hiệu lực.

Cách tính khái quát:

\[
\text{Hạn mức còn có thể giải ngân}
=
\text{Hạn mức có hiệu lực}
-
\text{Số đã giải ngân}
-
\text{Số đang giữ/chờ ghi nhận}
-
\text{Phần bị khóa hoặc không còn đủ điều kiện}
\]

Cần tránh trừ hai lần. Nếu một yêu cầu đang chờ đã được tính vào số đã giải ngân hoặc dư nợ, không tiếp tục trừ nó như một khoản giữ riêng.

### 1.3. Số tiền đủ điều kiện giải ngân

Đây là số tiền được phép giải ngân sau khi kiểm tra đồng thời:

- Hạn mức còn hiệu lực và còn đủ.
- Mục đích, hạng mục và chi phí nằm trong phạm vi được duyệt.
- Điều kiện chung trước giải ngân đã hoàn tất.
- Điều kiện riêng của đợt giải ngân đã hoàn tất.
- Vốn tự có và nguồn tài trợ khác đã được chứng minh theo quy định.
- Chứng từ thanh toán hợp lệ, chưa bị tài trợ trùng.
- Người thụ hưởng và tài khoản nhận tiền đã được xác minh.
- Quyền phê duyệt cho số tiền và phương thức giải ngân đã đầy đủ.
- Không có sự kiện làm dừng hoặc hạn chế giải ngân.

Số tiền đủ điều kiện có thể thấp hơn số tiền khách hàng yêu cầu hoặc thấp hơn hạn mức còn lại.

### 1.4. Số tiền đã giải ngân và dư nợ gốc

Số tiền đã giải ngân là tổng số tiền ngân hàng đã thực hiện theo các lần giải ngân. Dư nợ gốc là phần gốc đã giải ngân và chưa được thu hồi theo hạch toán.

Hai con số có thể khác nhau nếu đã có thu nợ gốc, điều chỉnh, đảo bút toán hoặc các cấu phần được theo dõi riêng. Phí và lãi không tự động làm giảm dư nợ gốc.

### 1.5. Một khoản vay có nhiều lần giải ngân

Một khoản vay có thể có một Loan ID/Facility ID và nhiều Disbursement ID. Mỗi Disbursement ID đại diện một lần rút vốn hợp lệ, có chứng từ, số tiền, ngày giá trị, người thụ hưởng và trạng thái riêng.

- Cùng một Disbursement ID được gửi lại do timeout là retry của một lần giải ngân.
- Disbursement ID mới với chứng từ và nhu cầu hợp lệ là một lần giải ngân độc lập trong cùng khoản vay.
- Hai khoản vay/Facility ID riêng là hai cam kết riêng, dù cùng khách hàng hoặc cùng nhà cung cấp.

Không tạo dư nợ hai lần cho một lần giải ngân bị gửi lại. Cũng không gộp hai lần rút vốn hợp lệ chỉ vì cùng thuộc một khoản vay.

## 2. Đề bài thực hành: hồ sơ Công ty Minh An

### 2.1. Quyết định tín dụng

Ngân hàng phê duyệt khoản vay cho Công ty Minh An với dữ liệu:

| Trường thông tin | Giá trị |
|---|---|
| Customer ID | CUS-2048 |
| Application ID | APP-2026-118 |
| Loan ID | LN-2026-075 |
| Facility ID | FAC-2026-075 |
| Decision ID | DEC-2026-118 |
| Sản phẩm | Vay đầu tư máy móc, giải ngân theo tiến độ |
| Mục đích | Mua và lắp đặt dây chuyền đóng gói theo hợp đồng SUP-55 |
| Tổng chi phí dự án hợp lệ | 1.500.000.000 VND |
| Tỷ lệ tài trợ tối đa | 80% chi phí hợp lệ |
| Hạn mức được duyệt | 1.200.000.000 VND |
| Vốn tự có khách hàng phải tham gia | 300.000.000 VND |
| Thời hạn rút vốn | Từ 15/12/2026 đến hết 31/03/2027 |
| Đồng tiền | VND |
| Phương thức giải ngân | Chuyển trực tiếp cho nhà cung cấp theo chứng từ |
| Thời hạn khoản vay | 36 tháng theo hợp đồng |
| Lãi suất | Theo biểu lãi suất và điều khoản hợp đồng |
| Tài sản bảo đảm | Bất động sản của Công ty Minh An, đã được phê duyệt và hoàn tất đăng ký theo điều kiện khoản vay |

Quyết định nêu ngân hàng tài trợ tối đa 80% chi phí hợp lệ. Khách hàng phải chứng minh phần vốn tự có tương ứng trước hoặc theo từng đợt theo phụ lục giải ngân. Ngân hàng chỉ thanh toán trực tiếp cho nhà cung cấp có tên trong hợp đồng SUP-55. Việc thay đổi nhà cung cấp hoặc tài khoản nhận tiền cần được kiểm tra và phê duyệt lại theo thẩm quyền.

### 2.2. Điều kiện chung trước lần giải ngân đầu tiên

Hồ sơ hiện có các chứng từ:

- Quyết định tín dụng DEC-2026-118 còn hiệu lực.
- Hợp đồng tín dụng LN-2026-075 đã ký hợp lệ.
- Phụ lục giải ngân quy định hai đợt, tỷ lệ tài trợ, chứng từ và lịch trả nợ.
- Hợp đồng mua máy móc SUP-55 đã được xác minh.
- Hồ sơ pháp lý và quyền đại diện của Công ty Minh An còn hiệu lực.
- Tài sản bảo đảm đã hoàn tất điều kiện đăng ký theo quyết định tín dụng.
- Bảo hiểm tài sản theo yêu cầu đã có hiệu lực.
- Tài khoản thanh toán của khách hàng và tài khoản nhà cung cấp đã được xác minh.
- Không có lệnh phong tỏa, sự kiện vi phạm hoặc quyết định dừng giải ngân.
- Thẩm quyền ký lệnh giải ngân và người duyệt được xác định.

Các điều kiện này cần được kiểm tra tại thời điểm giải ngân. Việc đã kiểm tra khi phê duyệt không có nghĩa mọi điều kiện luôn còn hiệu lực đến các đợt sau.

### 2.3. Đợt giải ngân thứ nhất

Ngày 18/12/2026, Công ty Minh An đề nghị giải ngân đợt 1 với dữ liệu:

| Trường thông tin | Giá trị |
|---|---|
| Disbursement ID | DISB-001 |
| Draw Request ID | DRQ-001 |
| Hạng mục | Máy đóng gói số 1 |
| Giá trị chứng từ đủ điều kiện | 875.000.000 VND |
| Tỷ lệ tài trợ tối đa | 80% |
| Vốn tự có phải tham gia | 175.000.000 VND |
| Vốn tự có đã thanh toán và chứng minh | 175.000.000 VND |
| Số tiền đề nghị ngân hàng giải ngân | 700.000.000 VND |
| Người thụ hưởng | Nhà cung cấp theo hợp đồng SUP-55 |
| Tài khoản thụ hưởng | Tài khoản đã xác minh trong hồ sơ nhà cung cấp |
| Chứng từ | Hóa đơn, biên bản giao nhận, đề nghị thanh toán và chứng từ vốn tự có |

Ngân hàng kiểm tra chứng từ, xác nhận phần vốn tự có đã được khách hàng thanh toán, đối chiếu nhà cung cấp và phê duyệt giải ngân 700.000.000 VND.

### 2.4. Đợt giải ngân thứ hai

Ngày 22/12/2026, Công ty Minh An đề nghị giải ngân đợt 2 với dữ liệu:

| Trường thông tin | Giá trị |
|---|---|
| Disbursement ID | DISB-002 |
| Draw Request ID | DRQ-002 |
| Hạng mục | Máy đóng gói số 2 và chi phí lắp đặt hợp lệ |
| Giá trị chứng từ đủ điều kiện | 625.000.000 VND |
| Tỷ lệ tài trợ tối đa | 80% |
| Vốn tự có phải tham gia | 125.000.000 VND |
| Vốn tự có đã thanh toán và chứng minh | 125.000.000 VND |
| Số tiền đề nghị ngân hàng giải ngân | 500.000.000 VND |
| Người thụ hưởng | Nhà cung cấp theo hợp đồng SUP-55 |
| Tài khoản thụ hưởng | Tài khoản đã xác minh |
| Chứng từ | Hóa đơn, biên bản nghiệm thu/lắp đặt, đề nghị thanh toán và chứng từ vốn tự có |

Đợt 2 có mã yêu cầu và bộ chứng từ riêng. Ngân hàng phải kiểm tra lại hạn mức còn lại, hiệu lực hợp đồng, điều kiện của hạng mục, chứng từ vốn tự có, tài khoản nhà cung cấp và quyền phê duyệt trước khi giải ngân.

### 2.5. Sự cố gửi lại yêu cầu

Sau khi ngân hàng đã ghi nhận và thực hiện thanh toán DISB-001, kênh giao dịch bị timeout trước khi trả kết quả cho người dùng. Kênh gửi lại cùng Draw Request ID DRQ-001, cùng số tiền, cùng nhà cung cấp và cùng chứng từ.

Đây là retry của yêu cầu giải ngân đợt 1. Ngân hàng phải tra cứu trạng thái gốc và trả lại kết quả đã có; không ghi tăng dư nợ, không chuyển tiền và không thu phí lần thứ hai.

Yêu cầu DRQ-002 có mã khác, hạng mục khác và chứng từ riêng. Nếu đáp ứng đủ điều kiện, đây là lần giải ngân thứ hai hợp lệ trong cùng Facility ID.

### 2.6. Câu hỏi người học cần tự kiểm tra

1. Hạn mức 1,2 tỷ VND có phải là số tiền được giải ngân ngay khi hợp đồng được ký không?
2. Đợt 1 có đủ điều kiện giải ngân 700 triệu VND không? Chứng từ nào chứng minh phần vốn tự có?
3. Sau khi DISB-001 được ghi nhận, hạn mức còn lại và dư nợ gốc thay đổi thế nào?
4. Retry DRQ-001 có tạo lần giải ngân mới không?
5. DRQ-002 có phải là retry của DRQ-001 không? Vì sao?
6. Điều kiện nào cần kiểm tra lại trước đợt 2?
7. Nếu khách hàng mới chứng minh được 100 triệu VND vốn tự có cho đợt 2, số tiền ngân hàng được giải ngân tối đa là bao nhiêu theo tỷ lệ 80%?
8. Nếu hóa đơn đợt 2 đã được dùng để thanh toán ở khoản vay khác, ngân hàng xử lý thế nào?
9. Nếu ngân hàng thanh toán trực tiếp nhà cung cấp, tài khoản tiền gửi của khách hàng có tăng 500 triệu VND không?
10. Nếu yêu cầu giải ngân timeout nhưng chưa rõ đã ghi sổ hay chưa, ngân hàng cần kiểm tra dữ liệu nào trước khi gửi lại?

## 3. Kiểm tra điều kiện chung của khoản vay

### 3.1. Quyết định và hạn mức còn hiệu lực

Đối chiếu Decision ID, ngày phê duyệt, hạn mức, đồng tiền, sản phẩm, mục đích, thời hạn rút vốn, thời hạn khoản vay và các điều kiện. Kiểm tra quyết định có bị thay thế, sửa đổi, đình chỉ hoặc thu hồi không.

Nếu thời hạn rút vốn đã hết, không tiếp tục giải ngân chỉ vì hợp đồng còn tồn tại hoặc khách hàng đã từng được rút vốn. Nếu quyết định được sửa đổi tăng/giảm hạn mức, phải dùng phiên bản có hiệu lực tại thời điểm giải ngân.

### 3.2. Hợp đồng và phụ lục

Hợp đồng tín dụng cần xác định:
- Bên vay, bên cho vay và người ký hợp lệ.
- Hạn mức/số tiền vay, đồng tiền và mục đích.
- Thời hạn rút vốn và thời hạn trả nợ.
- Điều kiện giải ngân chung và riêng từng đợt.
- Phương thức giải ngân và người thụ hưởng.
- Lãi suất, phí, ngày bắt đầu tính lãi và cách điều chỉnh.
- Lịch trả gốc/lãi và cách xử lý khoản giải ngân từng phần.
- Tài sản bảo đảm và phạm vi nghĩa vụ được bảo đảm.
- Sự kiện vi phạm, quyền dừng giải ngân và nghĩa vụ thông báo.
- Điều kiện sửa đổi, hủy và tất toán.

Nếu phụ lục giải ngân mâu thuẫn với hợp đồng hoặc quyết định tín dụng, phải xử lý theo thứ tự hiệu lực tài liệu và thẩm quyền; không tự chọn điều khoản có lợi cho việc giải ngân.

### 3.3. Điều kiện tiên quyết và điều kiện từng đợt

Điều kiện tiên quyết thường phải hoàn tất trước lần giải ngân đầu tiên, ví dụ hợp đồng có hiệu lực, tài sản bảo đảm hoàn thiện, bảo hiểm có hiệu lực và hồ sơ pháp lý hợp lệ.

Điều kiện từng đợt có thể gồm hóa đơn, biên bản giao hàng, nghiệm thu, tiến độ, chứng từ vốn tự có, xác nhận tài khoản nhà cung cấp và hạn mức còn lại. Một điều kiện đã hoàn tất ở đợt 1 không mặc nhiên chứng minh chứng từ của đợt 2 hợp lệ.

### 3.4. Tình trạng khách hàng và tài khoản

Kiểm tra trạng thái khách hàng, tài khoản thanh toán, hạn chế ghi Nợ, phong tỏa, tình trạng quá hạn và các sự kiện vi phạm theo hợp đồng/chính sách. Nếu có sự kiện dừng giải ngân, cần xác định phạm vi áp dụng: dừng toàn facility, dừng một draw hoặc chỉ giữ phần tiền chưa sử dụng.

Không tự giải ngân chỉ vì số dư tài khoản hoặc hạn mức còn đủ.

### 3.5. Tài sản bảo đảm và bảo hiểm

Đối chiếu trạng thái tài sản bảo đảm với điều kiện trong quyết định. Kiểm tra đăng ký, phạm vi nghĩa vụ, thứ tự ưu tiên, giá trị được chấp nhận, bảo hiểm, ngày hiệu lực và điều kiện duy trì. Nếu giá trị tài sản giảm hoặc bảo hiểm hết hạn, xử lý theo hợp đồng và thẩm quyền trước khi cho rút vốn tiếp.

Không dùng một bản ghi tài sản đã được chấp nhận trước đây để bỏ qua thay đổi pháp lý hoặc trạng thái mới.

## 4. Kiểm tra điều kiện riêng của từng lần giải ngân

### 4.1. Mục đích và hạng mục chi

Mỗi yêu cầu phải thuộc mục đích và hạng mục đã được phê duyệt. Đối chiếu mô tả máy móc, số lượng, hợp đồng, hóa đơn, đơn giá và tiến độ. Nếu khách hàng muốn chuyển vốn sang hạng mục khác, cần xác định có phải thay đổi mục đích hoặc cơ cấu vốn và có cần phê duyệt lại không.

### 4.2. Giá trị chứng từ và tỷ lệ tài trợ

Với tỷ lệ tài trợ tối đa 80%:

\[
\text{Số tiền ngân hàng tối đa theo chứng từ}
=
\text{Chi phí hợp lệ được xác minh}
\times 80\%
\]

\[
\text{Vốn tự có tối thiểu}
=
\text{Chi phí hợp lệ được xác minh}
-
\text{Số tiền ngân hàng tài trợ}
\]

Đợt 1:

\[
875.000.000 \times 80\% = 700.000.000\ \text{VND}
\]

Phần vốn tự có:

\[
875.000.000 - 700.000.000 = 175.000.000\ \text{VND}
\]

Đợt 2:

\[
625.000.000 \times 80\% = 500.000.000\ \text{VND}
\]

Phần vốn tự có:

\[
625.000.000 - 500.000.000 = 125.000.000\ \text{VND}
\]

Tổng chi phí:

\[
875.000.000 + 625.000.000 = 1.500.000.000\ \text{VND}
\]

Tổng ngân hàng tài trợ:

\[
700.000.000 + 500.000.000 = 1.200.000.000\ \text{VND}
\]

Tổng vốn tự có:

\[
175.000.000 + 125.000.000 = 300.000.000\ \text{VND}
\]

Các phép tính chỉ đúng khi toàn bộ chứng từ được xác minh là chi phí hợp lệ, không bị tài trợ trùng và tỷ lệ 80% áp dụng đúng cho hạng mục đó.

### 4.3. Chứng minh vốn tự có

Cần kiểm tra tiền tự có đã được thanh toán hoặc được sử dụng đúng theo điều kiện hợp đồng. Chứng từ có thể gồm sao kê, ủy nhiệm chi, xác nhận thanh toán của nhà cung cấp hoặc chứng từ hợp lệ khác.

Không chỉ dựa vào cam kết khách hàng sẽ góp vốn. Nếu vốn tự có được chuyển qua nhiều tài khoản hoặc bên liên quan, cần chứng minh nguồn, người thanh toán, mục đích và việc khoản tiền thực sự được dùng cho dự án.

### 4.4. Kiểm tra hóa đơn và nguy cơ tài trợ trùng

Đối chiếu số hóa đơn, ngày, nhà cung cấp, hàng hóa, giá trị, mã đơn hàng, số hợp đồng và trạng thái thanh toán. Kiểm tra hóa đơn đã được dùng trong đợt khác, facility khác hoặc nguồn tài trợ khác chưa.

Nếu cùng một hóa đơn xuất hiện trong hai yêu cầu, không tự kết luận là retry hoặc giao dịch độc lập. Phải xác định hóa đơn được chia thanh toán hợp lệ hay bị sử dụng trùng; số tiền đã được ngân hàng/nguồn khác tài trợ và phần còn phải trả.

### 4.5. Người thụ hưởng và tài khoản nhận tiền

Tên người thụ hưởng phải khớp hợp đồng, hóa đơn và chứng từ. Kiểm tra tài khoản nhận tiền, ngân hàng nhận, đồng tiền, trạng thái tài khoản và yêu cầu xác minh độc lập khi thay đổi thông tin.

Yêu cầu đổi tài khoản nhà cung cấp sát thời điểm giải ngân là ngoại lệ cần kiểm tra. Không chấp nhận thay đổi chỉ dựa trên email hoặc chỉ thị chưa được xác minh theo quy trình.

### 4.6. Chứng từ tiến độ và nghiệm thu

Tùy hạng mục, cần có hợp đồng, đề nghị thanh toán, hóa đơn, phiếu giao hàng, biên bản giao nhận, nghiệm thu lắp đặt hoặc chứng từ hoàn thành. Nếu hợp đồng cho phép tạm ứng, phải kiểm tra điều kiện tạm ứng và bảo lãnh/biện pháp bảo vệ khoản ứng nếu có yêu cầu.

Không yêu cầu chứng từ nghiệm thu cuối cùng cho một khoản tạm ứng nếu hợp đồng cho phép giải ngân trước nghiệm thu; cũng không bỏ qua nghiệm thu khi đây là điều kiện bắt buộc của đợt đó.

## 5. Xác định số tiền được giải ngân

### 5.1. Nguyên tắc lấy mức thấp nhất

Số tiền được giải ngân cho một đợt thường không vượt mức thấp nhất trong các giới hạn áp dụng:

- Số tiền khách hàng yêu cầu hợp lệ.
- Số tiền được chứng từ chứng minh.
- Tỷ lệ tài trợ tối đa theo chi phí hợp lệ.
- Hạn mức còn được phép giải ngân.
- Số tiền được duyệt theo thẩm quyền cho đợt.
- Số tiền còn phải thanh toán cho người thụ hưởng.
- Mức được phép theo mục đích và điều kiện hợp đồng.

Cách biểu diễn khái quát:

\[
\text{Số tiền giải ngân được phép}
=
\min(
\text{Yêu cầu hợp lệ},
\text{Giới hạn theo chứng từ},
\text{Hạn mức còn lại},
\text{Giới hạn phê duyệt},
\text{Số còn phải trả}
)
\]

Các giới hạn có thể được áp dụng theo thứ tự khác nhau trong chính sách, nhưng kết quả cuối không được vượt bất kỳ giới hạn bắt buộc nào.

### 5.2. Hạn mức sau đợt 1

Hạn mức được duyệt là 1.200.000.000 VND. Sau khi DISB-001 ghi nhận 700.000.000 VND:

\[
\text{Hạn mức chưa giải ngân}
=
1.200.000.000 - 700.000.000
=
500.000.000\ \text{VND}
\]

Nếu không có yêu cầu đang giữ, phần bị khóa hoặc điều chỉnh khác, hạn mức còn có thể giải ngân là 500.000.000 VND.

Dư nợ gốc sau đợt 1 là 700.000.000 VND nếu chưa có thu nợ gốc hoặc bút toán điều chỉnh. Không được hiển thị 1,2 tỷ là dư nợ chỉ vì đó là hạn mức được phê duyệt.

### 5.3. Hạn mức sau đợt 2

Sau khi DISB-002 ghi nhận 500.000.000 VND:

\[
\text{Tổng đã giải ngân}
=
700.000.000 + 500.000.000
=
1.200.000.000\ \text{VND}
\]

Hạn mức chưa giải ngân bằng 0 nếu không có phần hạn mức được bổ sung. Dư nợ gốc là 1.200.000.000 VND trước khi trừ các khoản thu gốc có hiệu lực.

### 5.4. Khi chứng từ đủ nhưng vốn tự có thiếu

Giả sử đợt 2 có chi phí hợp lệ 625 triệu VND nhưng khách hàng chỉ chứng minh đã góp 100 triệu VND, trong khi điều kiện yêu cầu 20% vốn tự có là 125 triệu VND. Nếu hợp đồng yêu cầu đủ vốn tự có theo tỷ lệ trước giải ngân, phần thiếu 25 triệu VND phải được bổ sung trước khi giải ngân.

Không tự nâng phần tài trợ ngân hàng lên 525 triệu VND vì hạn mức còn đủ; tỷ lệ tài trợ tối đa vẫn là 80%. Nếu chính sách cho phép điều chỉnh cơ cấu vốn, cần quyết định sửa đổi/phê duyệt mới theo thẩm quyền.

### 5.5. Khi yêu cầu thấp hơn giới hạn

Nếu khách hàng chỉ yêu cầu 450 triệu VND cho đợt có giới hạn 500 triệu, ngân hàng chỉ giải ngân tối đa 450 triệu nếu chứng từ và điều kiện phù hợp. Phần 50 triệu chưa rút tiếp tục nằm trong hạn mức chưa sử dụng, có hiệu lực đến hết thời hạn rút vốn và chịu các điều kiện hợp đồng.

Không tự giải ngân đủ 500 triệu chỉ vì hạn mức và chứng từ cho phép nếu khách hàng chỉ yêu cầu 450 triệu hoặc nhà cung cấp chỉ còn phải nhận 450 triệu.

### 5.6. Khi yêu cầu vượt giới hạn

Nếu yêu cầu đợt 2 là 550 triệu VND trong khi hạn mức còn lại là 500 triệu, ngân hàng không được giải ngân 550 triệu. Phần vượt cần bị từ chối, yêu cầu sửa hoặc trình phê duyệt tăng hạn mức nếu có cơ sở và đúng thẩm quyền. Không chia một yêu cầu vượt hạn mức thành hai lệnh để né giới hạn.

## 6. Quy trình nghiệp vụ của một lần giải ngân

### 6.1. Tiếp nhận yêu cầu

Ghi nhận Draw Request ID, Disbursement ID, Loan ID, Facility ID, ngày yêu cầu, số tiền, đồng tiền, hạng mục, người thụ hưởng, tài khoản nhận tiền và bộ chứng từ. Mã yêu cầu phải được dùng nhất quán khi retry và tra cứu.

### 6.2. Kiểm tra khoản vay và điều kiện

Tra cứu quyết định, hợp đồng, phụ lục, thời hạn rút vốn, hạn mức còn lại, điều kiện chung, điều kiện từng đợt, trạng thái tài sản bảo đảm, bảo hiểm và tình trạng khách hàng.

### 6.3. Kiểm tra chứng từ và tính toán

Xác minh hóa đơn, hợp đồng mua bán, tiến độ, nghiệm thu, vốn tự có, số tiền còn phải thanh toán và tỷ lệ tài trợ. Tính số tiền được phép và ghi rõ các khoản bị loại khỏi chi phí hợp lệ.

### 6.4. Kiểm tra quyền và phê duyệt

Xác định người lập, người kiểm tra, người phê duyệt và cấp phê duyệt theo số tiền, sản phẩm và ngoại lệ. Người lập lệnh không tự phê duyệt nếu quy tắc maker-checker yêu cầu tách vai trò.

Nếu số tiền hoặc điều kiện vượt thẩm quyền, chuyển đúng cấp. Không chia nhỏ yêu cầu để né ngưỡng phê duyệt.

### 6.5. Giữ hạn mức hoặc khoản tiền nếu quy trình yêu cầu

Khi yêu cầu đã được duyệt nhưng chưa thanh toán, có thể cần giữ phần hạn mức tương ứng để ngăn yêu cầu khác sử dụng cùng phần hạn mức. Phần giữ phải gắn với Draw Request ID và có trạng thái, thời hạn, điều kiện giải phóng.

Nếu một yêu cầu đang chờ 500 triệu đã được giữ, yêu cầu mới không được coi toàn bộ 500 triệu là còn khả dụng. Khi yêu cầu bị hủy hợp lệ, phần giữ được giải phóng theo quy tắc; nếu trạng thái unknown thì phải tra cứu trước khi giải phóng.

### 6.6. Thực hiện thanh toán

Chuyển tiền đúng người thụ hưởng, tài khoản, đồng tiền, số tiền và nội dung. Với phương thức trả trực tiếp nhà cung cấp, tiền không nhất thiết đi qua tài khoản tiền gửi của khách hàng. Ghi nhận mã thanh toán, ngày giá trị, tham chiếu ngân hàng nhận và trạng thái.

### 6.7. Ghi nhận khoản vay

Khi điều kiện ghi sổ được đáp ứng, ghi nhận khoản giải ngân vào dư nợ. Cập nhật số đã giải ngân, dư nợ, hạn mức còn lại, lịch trả nợ, ngày bắt đầu tính lãi và các khoản phí theo hợp đồng.

Không cập nhật dư nợ chỉ từ trạng thái “đã duyệt” nếu chưa có sự kiện giải ngân/ghi sổ. Cũng không bỏ qua dư nợ khi thanh toán đã hoàn tất nhưng phản hồi cho kênh bị mất.

### 6.8. Thông báo và lưu hồ sơ

Trả trạng thái cho khách hàng/đơn vị kinh doanh, lưu chứng từ, phê duyệt, bút toán, xác nhận thanh toán và lịch sử thay đổi. Trạng thái hiển thị phải phân biệt đã duyệt, đang thanh toán, đã ghi sổ, đã hoàn tất hoặc chưa rõ kết quả.

## 7. Trạng thái nghiệp vụ cần theo dõi

Có thể sử dụng các trạng thái sau; tên cụ thể tùy hệ thống ngân hàng:

| Trạng thái | Ý nghĩa | Tác động chính |
|---|---|---|
| REQUESTED | Đã nhận yêu cầu giải ngân | Chưa tăng dư nợ |
| VALIDATING | Đang kiểm tra hồ sơ và điều kiện | Chưa tăng dư nợ |
| INCOMPLETE | Thiếu chứng từ/điều kiện | Chưa được giải ngân |
| PENDING_APPROVAL | Chờ cấp có thẩm quyền | Chưa tăng dư nợ |
| APPROVED | Đã duyệt số tiền của đợt | Có thể giữ hạn mức; chưa nhất thiết tăng dư nợ |
| RESERVED | Phần hạn mức đã được giữ | Giảm hạn mức khả dụng theo quy tắc |
| PAYMENT_PENDING | Đã gửi thanh toán, chờ kết quả | Phải tra cứu trước retry |
| POSTED | Khoản giải ngân đã được ghi nhận vào dư nợ | Dư nợ tăng |
| SETTLED | Thanh toán đã hoàn tất theo xác nhận | Đối chiếu thanh toán và bút toán |
| REJECTED | Yêu cầu bị từ chối | Không phát sinh giải ngân |
| CANCELLED | Yêu cầu được hủy hợp lệ | Giải phóng reservation nếu không còn nghĩa vụ |
| UNKNOWN | Chưa xác định được kết quả | Không gửi lệnh mới/giải phóng giữ tiền tùy tiện |
| REVERSED | Bút toán/giao dịch được đảo theo căn cứ | Cập nhật dư nợ và thanh toán theo reversal |

APPROVED, POSTED và SETTLED không đồng nghĩa. Phê duyệt cho phép thực hiện; ghi sổ làm phát sinh dư nợ; thanh toán hoàn tất xác nhận dòng tiền đến đúng nơi theo quy trình. Có ngân hàng ghi sổ và thanh toán theo một sự kiện tích hợp, nhưng vẫn cần dữ liệu đủ để xác định kết quả.

## 8. Bút toán và biến động số dư

### 8.1. Giải ngân trực tiếp cho nhà cung cấp

Giả sử ngân hàng giải ngân 700 triệu VND trực tiếp cho nhà cung cấp. Bút toán khái niệm:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Cho vay khách hàng | 700.000.000 VND | |
| Tiền thanh toán/clearing hoặc tài khoản quyết toán | | 700.000.000 VND |

Tài khoản cụ thể phụ thuộc sơ đồ kế toán và phương thức thanh toán. Điểm quan trọng là dư nợ cho vay tăng 700 triệu VND. Tài khoản tiền gửi của khách hàng không tự tăng 700 triệu nếu tiền được chuyển trực tiếp cho nhà cung cấp.

Khi thanh toán liên ngân hàng hoàn tất, các tài khoản clearing/quyết toán được xử lý theo quy trình. Không ghi dư nợ lần hai chỉ vì clearing và phản hồi thanh toán đến ở hai thời điểm khác nhau.

### 8.2. Giải ngân vào tài khoản khách hàng

Nếu hợp đồng cho phép chuyển khoản vay vào tài khoản thanh toán của khách hàng, bút toán khái niệm có thể là:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Cho vay khách hàng | 500.000.000 VND | |
| Tiền gửi phải trả khách hàng | | 500.000.000 VND |

Số dư tiền gửi tăng 500 triệu VND và dư nợ tăng 500 triệu VND. Đây là phương thức khác với trả trực tiếp nhà cung cấp; không áp dụng nếu hợp đồng bắt buộc thanh toán trực tiếp.

### 8.3. Vốn tự có của khách hàng

Trong ví dụ, khách hàng tự thanh toán 175 triệu VND cho nhà cung cấp ở đợt 1 và 125 triệu VND ở đợt 2. Các khoản này là vốn của khách hàng, không phải khoản ngân hàng giải ngân.

Ngân hàng cần chứng minh phần vốn tự có đã được dùng đúng mục đích. Không ghi tăng dư nợ ngân hàng bằng 300 triệu VND vốn tự có. Nếu khách hàng chuyển vốn tự có qua tài khoản tại ngân hàng, bút toán tiền gửi/thanh toán thuộc giao dịch của khách hàng và được theo dõi riêng với bút toán khoản vay.

### 8.4. Phí giải ngân và chi phí

Phí cam kết, phí giải ngân, phí chuyển tiền hoặc chi phí khác chỉ được thu theo hợp đồng và biểu phí. Ghi nhận riêng khoản phí, thuế và dư nợ gốc. Không cộng phí vào số tiền giải ngân nếu không có căn cứ vốn hóa hoặc tài trợ phí theo hợp đồng.

### 8.5. Thu nợ gốc sau giải ngân

Khi khách hàng trả gốc, dư nợ giảm theo số tiền gốc đã thu có hiệu lực. Hạn mức có được khôi phục hay không phụ thuộc khoản vay quay vòng hay khoản vay từng lần. Với khoản vay đầu tư từng lần trong ví dụ, thu gốc không tự tạo quyền rút lại số tiền đã trả.

### 8.6. Ngày giá trị và bắt đầu tính lãi

Lãi được tính theo điều khoản hợp đồng, thường dựa trên dư nợ gốc thực tế, lãi suất, ngày giá trị và phương pháp tính. Không mặc định tính lãi từ ngày phê duyệt hoặc ngày khách hàng nộp yêu cầu nếu khoản vay chưa được giải ngân theo điều khoản.

Nếu ngày ghi sổ khác ngày giá trị do cut-off hoặc lịch thanh toán, phải áp dụng quy tắc hợp đồng và lưu cả hai mốc. Với nhiều đợt giải ngân, mỗi phần dư nợ có ngày giá trị riêng; không tính lãi trên toàn bộ hạn mức từ ngày ký hợp đồng nếu chưa sử dụng.

## 9. Kiểm tra thẩm quyền và kiểm soát giải ngân

### 9.1. Quyền lập, kiểm tra và phê duyệt

Cần xác định vai trò của:
- Người tiếp nhận yêu cầu.
- Người kiểm tra hồ sơ/chứng từ.
- Người kiểm tra điều kiện tài sản bảo đảm và hợp đồng.
- Người phê duyệt số tiền giải ngân.
- Người thực hiện thanh toán.
- Người đối soát sau giải ngân.

Quyền lập hồ sơ không đồng nghĩa quyền phê duyệt hoặc quyền thực hiện thanh toán. Phân quyền theo hạn mức, sản phẩm, khách hàng, chi nhánh và loại ngoại lệ.

### 9.2. Maker-checker

Người lập không tự xác nhận hoàn tất mọi kiểm tra nếu chính sách yêu cầu người kiểm tra độc lập. Người duyệt phải nhìn thấy số tiền, hạn mức còn lại, chứng từ, nguồn vốn tự có, người thụ hưởng và các điều kiện còn tồn tại.

### 9.3. Thay đổi người thụ hưởng hoặc số tiền

Nếu khách hàng yêu cầu đổi tài khoản nhà cung cấp, thay đổi số tiền, đồng tiền hoặc mục đích sau khi đã phê duyệt, phải xác định có cần hủy yêu cầu cũ và tạo yêu cầu mới, sửa đổi hợp đồng hay phê duyệt lại. Không sửa trực tiếp nội dung lệnh đã được duyệt mà không lưu dấu vết.

### 9.4. Ngoại lệ và phê duyệt vượt thẩm quyền

Ngoại lệ có thể gồm thiếu một chứng từ, thay đổi tiến độ, thay nhà cung cấp hoặc điều chỉnh tỷ lệ tài trợ. Phải có lý do, chứng cứ, đánh giá ảnh hưởng, cấp phê duyệt và điều kiện kiểm soát. Không dùng phê duyệt ngoại lệ để bỏ qua điều kiện pháp lý bắt buộc hoặc giải ngân vượt giới hạn không được phép.

## 10. Xử lý retry và các lần giải ngân độc lập

### 10.1. Retry cùng Draw Request ID

Nếu DRQ-001 đã được ghi nhận nhưng phản hồi timeout, retry cùng mã và cùng dữ liệu phải tra cứu yêu cầu gốc. Kết quả có thể là:
- Đã ghi sổ và thanh toán: trả trạng thái thành công của DRQ-001.
- Đã duyệt, đang thanh toán: trả trạng thái đang xử lý; không gửi thanh toán lần hai.
- Đang giữ hạn mức: trả reservation hiện tại; không giữ thêm.
- Bị từ chối: trả kết quả từ chối đã lưu.
- Chưa được tiếp nhận: xử lý tiếp theo quy tắc với cùng mã nếu xác định chắc chắn chưa có tác động.

Retry không được tạo thêm Disbursement ID, dư nợ, bút toán, chuyển tiền hoặc phí cho cùng một yêu cầu.

### 10.2. Cùng mã nhưng payload thay đổi

Nếu cùng Draw Request ID nhưng số tiền, đồng tiền, tài khoản người thụ hưởng, hóa đơn hoặc nội dung thay đổi, hệ thống phải phát hiện xung đột. Không ghi đè dữ liệu yêu cầu đã xác nhận. Khách hàng phải thực hiện sửa đổi/hủy và lập yêu cầu mới theo quy trình.

### 10.3. Đợt giải ngân mới trong cùng khoản vay

DRQ-002 là yêu cầu mới vì có mã riêng, hạng mục/chứng từ riêng và được lập theo tiến độ. Nó dùng chung Facility ID với DRQ-001 nhưng phải kiểm tra hạn mức còn lại sau lần giải ngân đầu. Đây là một sự kiện tài chính độc lập và được ghi nhận một lần nếu được phê duyệt.

### 10.4. Hai khoản vay độc lập

Nếu khách hàng có Loan ID/Facility ID khác cho một dự án hoặc nhu cầu khác, phải thẩm định và phê duyệt theo khoản vay đó. Không dùng hạn mức còn lại của FAC-2026-075 cho facility khác nếu quyết định không cho phép. Cũng không tính cùng một hóa đơn hoặc vốn tự có cho cả hai khoản.

### 10.5. Một yêu cầu được thanh toán nhiều phần

Nếu hợp đồng cho phép một Draw Request ID được thanh toán nhiều lần, phải quản lý số tiền đã thanh toán, số còn phải trả và các Payment ID riêng. Tổng các payment không vượt số tiền được duyệt. Nếu hợp đồng không cho thanh toán một phần, phải xin xác nhận/sửa yêu cầu trước khi thực hiện.

## 11. Ngoại lệ cần xử lý

| Tình huống | Rủi ro | Xử lý nghiệp vụ |
|---|---|---|
| Hợp đồng đã ký nhưng điều kiện tài sản bảo đảm chưa hoàn tất | Giải ngân khi chưa đủ điều kiện | Chờ hoàn thiện hoặc có phê duyệt ngoại lệ hợp lệ |
| Quyết định tín dụng hết thời hạn rút vốn | Sử dụng hạn mức hết hiệu lực | Dừng giải ngân mới; xử lý gia hạn theo thẩm quyền |
| Chứng từ có giá trị lớn hơn chi phí hợp lệ | Tài trợ phần không được duyệt | Loại phần không hợp lệ khỏi cơ sở tính |
| Vốn tự có chưa góp đủ | Ngân hàng tài trợ vượt tỷ lệ | Yêu cầu bổ sung vốn tự có hoặc phê duyệt thay đổi hợp lệ |
| Hóa đơn đã dùng ở đợt trước | Tài trợ trùng | Đối chiếu số đã thanh toán và phần còn lại |
| Nhà cung cấp đổi tài khoản nhận tiền | Chuyển sai người nhận | Xác minh độc lập và phê duyệt thay đổi |
| Hàng hóa chưa giao nhưng yêu cầu thanh toán cuối | Giải ngân sai tiến độ | Kiểm tra điều khoản tạm ứng và chứng từ bảo vệ khoản ứng |
| Nghiệm thu chưa đạt | Thanh toán khi chưa đủ điều kiện | Chờ khắc phục hoặc áp dụng cơ chế thanh toán theo hợp đồng |
| Yêu cầu vượt hạn mức còn lại | Dư nợ vượt cam kết | Từ chối phần vượt; không chia nhỏ để né giới hạn |
| Nhiều yêu cầu đồng thời | Cùng sử dụng một phần hạn mức | Tính cả số đã giữ/chờ và phân bổ nhất quán |
| Timeout sau khi đã ghi sổ | Ghi nợ hai lần khi retry | Tra cứu Draw Request ID/Disbursement ID và bút toán gốc |
| Timeout trước khi xác định có thanh toán hay chưa | Thanh toán trùng hoặc bỏ sót | Giữ UNKNOWN, tra cứu payment/clearing/đối tác |
| Thanh toán thành công nhưng bút toán khoản vay chưa đồng bộ | Thiếu dư nợ | Đối chiếu thanh toán và hoàn tất ghi sổ đúng một lần |
| Bút toán đã ghi nhưng thanh toán bị trả lại | Dư nợ không phản ánh dòng tiền cuối | Xử lý reversal/điều chỉnh theo căn cứ, không xóa lịch sử |
| Tài khoản khách hàng bị phong tỏa | Ghi Có/ghi Nợ sai tài khoản | Kiểm tra phương thức giải ngân và phạm vi phong tỏa |
| Khách hàng thay đổi mục đích | Dùng vốn sai mục đích | Thẩm định và phê duyệt sửa đổi trước khi giải ngân |
| Nhà cung cấp không còn phải thu đủ số tiền | Chuyển thừa | Xác minh công nợ và giới hạn theo số còn phải trả |
| Khoản phí bị thu lặp khi retry | Thu phí hai lần | Liên kết phí với yêu cầu gốc và điều chỉnh khoản trùng |
| Facility có dư nợ quá hạn hoặc vi phạm điều kiện | Tiếp tục giải ngân trái điều kiện | Áp dụng quyền dừng theo hợp đồng và quyết định |
| Hạn mức bị giảm giữa hai đợt | Đợt sau vượt giới hạn mới | Tính theo hạn mức có hiệu lực tại thời điểm giải ngân |
| Chứng từ vốn tự có do bên thứ ba thanh toán | Không rõ nguồn và quyền lợi | Xác minh người trả, mục đích và điều kiện chấp nhận |
| Một máy móc được ghi nhận ở hai hồ sơ tài trợ | Tài trợ trùng tài sản/chi phí | Đối chiếu serial, hóa đơn và phần giá trị đã tài trợ |

### 11.1. Thanh toán bị trả lại sau khi đã ghi nhận

Nếu ngân hàng đã ghi nhận dư nợ và chuyển tiền nhưng khoản thanh toán bị trả lại, phải xác định tiền đã quay về tài khoản quyết toán chưa, có reversal hợp lệ không và nghĩa vụ khoản vay được xử lý thế nào theo hợp đồng. Không tự giảm dư nợ chỉ từ thông báo trả lại nếu dòng tiền chưa về hoặc bút toán chưa được xác nhận.

### 11.2. Hủy một đợt nhưng giữ khoản vay

Khách hàng có thể hủy một yêu cầu giải ngân mà không hủy toàn bộ khoản vay. Cần xác định phần hạn mức đã giữ, chi phí đã phát sinh, cam kết với nhà cung cấp và điều kiện hợp đồng. Sau khi hủy hợp lệ, giải phóng reservation đúng một lần; các đợt khác vẫn được kiểm tra theo hạn mức và điều kiện còn hiệu lực.

### 11.3. Thay đổi lịch hoặc số tiền các đợt

Nếu tiến độ dự án thay đổi, phụ lục giải ngân có thể cần sửa. Kiểm tra tổng chi phí, vốn tự có, tỷ lệ tài trợ, ngày hết hạn rút vốn, lãi/phí và lịch trả nợ. Không tự chuyển số tiền chưa rút từ đợt này sang đợt khác nếu hợp đồng yêu cầu phê duyệt thay đổi.

## 12. Đối soát sau giải ngân và cuối ngày

### 12.1. Đối soát hồ sơ với quyết định

Đối chiếu Application ID, Decision ID, Loan ID, Facility ID, hợp đồng, phụ lục, hạng mục, số tiền và điều kiện. Đảm bảo đợt giải ngân thuộc đúng quyết định và còn trong thời hạn.

### 12.2. Đối soát chứng từ

Đối chiếu hóa đơn, hợp đồng nhà cung cấp, biên bản giao nhận/nghiệm thu, vốn tự có, số tiền còn phải trả và chứng từ đã dùng ở đợt trước. Phát hiện hóa đơn trùng, số tiền vượt, sai đồng tiền hoặc thay đổi người thụ hưởng.

### 12.3. Đối soát phê duyệt và thanh toán

Mỗi Draw Request ID cần có quyết định duyệt đúng thẩm quyền và Payment ID tương ứng. Kiểm tra người thụ hưởng, tài khoản, số tiền, ngày giá trị, trạng thái ngân hàng nhận và mã tham chiếu. Nếu một yêu cầu có nhiều payment hợp lệ, tổng tiền không vượt số tiền được duyệt.

### 12.4. Đối soát dư nợ và hạn mức

Công thức đối chiếu:

\[
\text{Dư nợ gốc cuối kỳ}
=
\text{Dư nợ gốc đầu kỳ}
+
\text{Giải ngân đã ghi sổ}
-
\text{Thu nợ gốc đã ghi sổ}
\pm
\text{Điều chỉnh hợp lệ}
\]

\[
\text{Hạn mức chưa giải ngân}
=
\text{Hạn mức có hiệu lực}
-
\text{Giải ngân đã ghi nhận}
-
\text{Reservation còn hiệu lực}
-
\text{Phần bị khóa}
\]

Đối chiếu số liệu ở sổ khoản vay với sổ cái và hệ thống thanh toán. Không cộng phí/lãi vào dư nợ gốc nếu hệ thống theo dõi riêng.

### 12.5. Đối soát cuối ngày

Báo cáo cuối ngày cần có:
- Hạn mức được duyệt, điều chỉnh, còn hiệu lực và hết hạn.
- Tổng số tiền yêu cầu, được duyệt, đang giữ, đã thanh toán và đã ghi sổ.
- Dư nợ gốc đầu ngày/cuối ngày, giải ngân mới và thu gốc.
- Các đợt giải ngân theo Loan ID/Facility ID/Disbursement ID.
- Chứng từ và vốn tự có đã xác minh.
- Payment ID, người thụ hưởng, tài khoản, ngày giá trị và trạng thái.
- Phí đã thu, phí chờ thu và khoản điều chỉnh.
- Retry, số lần attempt, mã yêu cầu gốc và kết quả cuối.
- Yêu cầu pending/unknown, tuổi khoản và người xử lý.
- Sai lệch giữa sổ khoản vay, sổ cái, clearing và xác nhận ngân hàng nhận.

### 12.6. Xử lý UNKNOWN

Khi timeout hoặc mất phản hồi, tra cứu theo Draw Request ID, Disbursement ID và Payment ID. Kiểm tra trạng thái phê duyệt, reservation, bút toán cho vay, tài khoản quyết toán, clearing và xác nhận bên nhận.

- Nếu đã ghi sổ và thanh toán: trả trạng thái gốc.
- Nếu đã duyệt nhưng chưa thanh toán: tiếp tục xử lý cùng yêu cầu theo trạng thái.
- Nếu thanh toán chưa rõ: giữ unknown và đối soát với ngân hàng/đối tác.
- Nếu bị từ chối xác định: không tạo bút toán.
- Nếu đã reversal: đối chiếu bút toán đảo và trạng thái tiền thực tế.

Không yêu cầu khách hàng gửi lệnh mới khi chưa xác định yêu cầu cũ đã sử dụng hạn mức hoặc chuyển tiền hay chưa.

## 13. Yêu cầu khi tải cao

### 13.1. Độ trễ theo từng chặng

Theo dõi thời gian riêng cho tiếp nhận yêu cầu, đọc hạn mức, kiểm tra điều kiện, xác minh chứng từ, phê duyệt, giữ hạn mức, gửi thanh toán, nhận xác nhận, ghi sổ và cập nhật trạng thái. Đo thông lượng đỉnh, p95/p99, tỷ lệ timeout, tỷ lệ yêu cầu phải tra cứu lại và tuổi khoản unknown.

Mục tiêu thời gian phải theo SLA đã thống nhất cho từng kênh và loại khoản vay. Không đặt một ngưỡng chung nếu sản phẩm có quy trình chứng từ hoặc thanh toán khác nhau.

### 13.2. Tính đúng của hạn mức khi nhiều yêu cầu đồng thời

Nếu hai yêu cầu cùng Facility ID được xử lý đồng thời, cả hai phải tính số đã giải ngân và reservation của nhau. Không để mỗi yêu cầu cùng đọc 500 triệu còn lại rồi cùng duyệt 500 triệu.

Ví dụ sau đợt 1, hạn mức còn 500 triệu. Hai yêu cầu mới cùng đề nghị 400 triệu và 300 triệu. Tổng 700 triệu vượt phần còn lại; ngân hàng chỉ được chấp nhận theo thứ tự và thẩm quyền trong phạm vi 500 triệu, hoặc giữ cả hai ở trạng thái chờ để xử lý phân bổ theo quy tắc. Không để tổng số đã duyệt/giữ vượt 500 triệu.

### 13.3. Tính đúng của dư nợ

Một Disbursement ID chỉ được ghi nhận dư nợ một lần. Nếu phản hồi timeout sau khi bút toán đã thành công, retry phải trả kết quả gốc. Nếu hai Disbursement ID độc lập được duyệt, mỗi lần được ghi nhận một lần và tổng dư nợ tăng đúng tổng số tiền đã giải ngân.

### 13.4. Không làm mất quyền phê duyệt khi tải tăng

Không bỏ bước maker-checker, không tự chuyển yêu cầu pending thành approved, không tự tăng hạn mức hoặc miễn chứng từ. Hồ sơ chờ cấp duyệt phải giữ nguyên trạng thái và người phụ trách.

### 13.5. Đối soát hàng đợi

Hàng đợi unknown phải có mã yêu cầu, mã giải ngân, mã thanh toán, số tiền, Loan/Facility ID, trạng thái cuối đã biết, thời điểm phát sinh, tuổi khoản và người phụ trách. Ưu tiên đối soát khoản có khả năng đã chuyển tiền hoặc đã ghi tăng dư nợ nhưng kênh chưa nhận được phản hồi.

## 14. Hồ sơ và dấu vết kiểm toán

Mỗi lần giải ngân cần đủ thông tin để tái dựng quyết định, điều kiện, số tiền, nguồn vốn, người thụ hưởng và tác động tài chính.

| Nhóm dữ liệu | Nội dung |
|---|---|
| Khách hàng | Customer ID, tư cách pháp lý, người đại diện và trạng thái |
| Khoản vay | Application ID, Decision ID, Loan ID, Facility ID, sản phẩm và mục đích |
| Hợp đồng | Số hợp đồng, phiên bản, ngày hiệu lực, thời hạn rút vốn và điều khoản |
| Hạn mức | Hạn mức được duyệt, đã giải ngân, đang giữ, còn lại và phần bị khóa |
| Đợt giải ngân | Draw Request ID, Disbursement ID, số tiền, đồng tiền, hạng mục và ngày yêu cầu |
| Chứng từ | Hóa đơn, hợp đồng nhà cung cấp, giao nhận/nghiệm thu, số tiền còn phải trả |
| Vốn tự có | Số tiền, nguồn, người thanh toán, ngày thanh toán và chứng từ |
| Tài sản bảo đảm | Collateral ID, giá trị, trạng thái, đăng ký và điều kiện |
| Người thụ hưởng | Tên, tài khoản, ngân hàng nhận, xác minh và lịch sử thay đổi |
| Quyền phê duyệt | Người lập, người kiểm tra, người duyệt, cấp duyệt và lý do ngoại lệ |
| Thanh toán | Payment ID, mã tham chiếu, ngày gửi, ngày giá trị, trạng thái và xác nhận |
| Hạch toán | Bút toán cho vay, tiền gửi/clearing, dư nợ và ngày ghi sổ |
| Lãi/phí | Lãi suất, ngày bắt đầu tính, phí, số đã thu và khoản phải thu |
| Hậu xử lý | Thu nợ, reversal, return, điều chỉnh và lịch sử trạng thái |
| Đối soát | Chênh lệch, mã gốc, kết quả xử lý và người chịu trách nhiệm |

Không ghi đè chứng từ hoặc quyết định đã dùng. Khi hồ sơ được sửa, lưu phiên bản trước/sau, người thực hiện, thời điểm và lý do. Giữ liên kết giữa một Facility ID với các Disbursement ID và Payment ID tương ứng.

## 15. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí dưới đây kiểm tra điều kiện giải ngân từng phần, số tiền, quyền phê duyệt, hạch toán, hạn mức và đối soát. Tỷ lệ tài trợ, hạn mức, thời hạn, lãi suất và điều kiện cụ thể phải theo hợp đồng và quyết định tín dụng.

| Mã | Điều kiện kiểm tra | Kết quả mong đợi |
|---|---|---|
| BANK-DISB-PART-01 | Hạn mức 1,2 tỷ được phê duyệt nhưng chưa giải ngân | Hạn mức được ghi nhận; dư nợ gốc bằng 0 |
| BANK-DISB-PART-02 | Quyết định tín dụng hết thời hạn rút vốn | Không cho giải ngân mới nếu chưa gia hạn hợp lệ |
| BANK-DISB-PART-03 | Hợp đồng chưa ký hoặc chưa có hiệu lực | Không giải ngân |
| BANK-DISB-PART-04 | Điều kiện tài sản bảo đảm bắt buộc chưa hoàn tất | Chặn giải ngân hoặc chuyển phê duyệt ngoại lệ hợp lệ |
| BANK-DISB-PART-05 | Điều kiện chung đã hoàn tất, điều kiện đợt 1 đầy đủ | Cho phép chuyển sang kiểm tra/phê duyệt đợt 1 |
| BANK-DISB-PART-06 | Điều kiện đợt 1 đã đạt nhưng chứng từ đợt 2 chưa có | Chỉ giải ngân đợt 1; đợt 2 giữ trạng thái chờ |
| BANK-DISB-PART-07 | Chi phí hợp lệ 875 triệu, tỷ lệ tài trợ 80% | Số tiền ngân hàng tối đa là 700 triệu |
| BANK-DISB-PART-08 | Vốn tự có phải góp 175 triệu và đã chứng minh đủ | Đáp ứng điều kiện vốn tự có của đợt 1 |
| BANK-DISB-PART-09 | Vốn tự có phải góp 125 triệu nhưng mới chứng minh 100 triệu | Chưa đủ điều kiện nếu hợp đồng yêu cầu đủ 20% trước giải ngân |
| BANK-DISB-PART-10 | Hóa đơn không thuộc mục đích/hạng mục được duyệt | Loại khỏi chi phí hợp lệ hoặc yêu cầu phê duyệt thay đổi |
| BANK-DISB-PART-11 | Hóa đơn đã dùng ở đợt trước | Không tài trợ trùng |
| BANK-DISB-PART-12 | Hóa đơn đã được tài trợ một phần | Chỉ xem xét phần giá trị còn hợp lệ và chưa được tài trợ |
| BANK-DISB-PART-13 | Tài khoản người thụ hưởng khớp hợp đồng và đã xác minh | Cho phép tiếp tục kiểm tra thanh toán |
| BANK-DISB-PART-14 | Nhà cung cấp đổi tài khoản nhận tiền | Yêu cầu xác minh độc lập và phê duyệt thay đổi |
| BANK-DISB-PART-15 | Số tiền yêu cầu thấp hơn số tiền đủ điều kiện | Không giải ngân vượt số khách hàng yêu cầu |
| BANK-DISB-PART-16 | Số tiền yêu cầu vượt hạn mức còn lại | Từ chối phần vượt hoặc yêu cầu sửa/phê duyệt tăng hạn mức |
| BANK-DISB-PART-17 | Số tiền yêu cầu vượt tỷ lệ tài trợ theo chứng từ | Chỉ giải ngân tối đa theo tỷ lệ và chứng từ hợp lệ |
| BANK-DISB-PART-18 | Số tiền ngân hàng tài trợ cộng vốn tự có vượt chi phí hợp lệ | Phát hiện tài trợ vượt chi phí; không giải ngân phần vượt |
| BANK-DISB-PART-19 | Đợt 1 giải ngân 700 triệu từ Facility 1,2 tỷ | Hạn mức chưa giải ngân còn 500 triệu; dư nợ tăng 700 triệu |
| BANK-DISB-PART-20 | Đợt 2 giải ngân 500 triệu sau khi điều kiện đạt | Tổng giải ngân 1,2 tỷ; hạn mức chưa giải ngân bằng 0 |
| BANK-DISB-PART-21 | Hai đợt có Disbursement ID riêng | Theo dõi riêng từng lần; tổng hợp đúng ở Facility ID |
| BANK-DISB-PART-22 | Retry DRQ-001 cùng dữ liệu sau timeout | Trả trạng thái gốc; không tạo lần giải ngân/bút toán/thanh toán thứ hai |
| BANK-DISB-PART-23 | Cùng Draw Request ID nhưng đổi số tiền | Báo xung đột; không ghi đè yêu cầu đã xác nhận |
| BANK-DISB-PART-24 | DRQ-002 có mã, hạng mục và chứng từ riêng | Xử lý như đợt giải ngân độc lập trong cùng facility |
| BANK-DISB-PART-25 | Hai yêu cầu cùng Facility ID đến đồng thời | Tổng số đã duyệt/giữ không vượt hạn mức còn lại |
| BANK-DISB-PART-26 | Một yêu cầu được duyệt nhưng chưa thanh toán | Không tăng dư nợ nếu chưa có sự kiện ghi sổ |
| BANK-DISB-PART-27 | Phần hạn mức đã được giữ cho yêu cầu pending | Giảm hạn mức khả dụng theo quy tắc; không cho yêu cầu khác dùng trùng |
| BANK-DISB-PART-28 | Yêu cầu bị hủy hợp lệ trước thanh toán | Giải phóng reservation đúng một lần |
| BANK-DISB-PART-29 | Yêu cầu đang UNKNOWN | Không giải phóng giữ tiền hoặc gửi lệnh mới khi chưa tra cứu |
| BANK-DISB-PART-30 | Người lập và người duyệt phải tách vai trò | Không cho cùng người hoàn tất trái quy tắc maker-checker |
| BANK-DISB-PART-31 | Số tiền vượt thẩm quyền người duyệt hiện tại | Chuyển cấp có thẩm quyền; không chia nhỏ để né ngưỡng |
| BANK-DISB-PART-32 | Thay đổi mục đích hoặc hạng mục sau phê duyệt | Yêu cầu sửa đổi và phê duyệt theo chính sách |
| BANK-DISB-PART-33 | Thanh toán trực tiếp nhà cung cấp 700 triệu | Dư nợ tăng 700 triệu; không tự tăng tiền gửi khách hàng |
| BANK-DISB-PART-34 | Giải ngân 500 triệu vào tài khoản khách hàng được hợp đồng cho phép | Dư nợ và tiền gửi tăng đúng 500 triệu theo bút toán |
| BANK-DISB-PART-35 | Vốn tự có khách hàng 175 triệu | Không ghi tăng dư nợ ngân hàng bằng phần vốn tự có |
| BANK-DISB-PART-36 | Thanh toán đã thành công nhưng phản hồi timeout | Tra cứu payment/bút toán; retry không chuyển tiền lần hai |
| BANK-DISB-PART-37 | Thanh toán bị trả lại sau khi ghi nhận | Xử lý reversal/điều chỉnh theo dòng tiền thực tế và căn cứ |
| BANK-DISB-PART-38 | Ngày ghi sổ khác ngày giá trị | Lưu cả hai mốc; tính lãi theo hợp đồng |
| BANK-DISB-PART-39 | Lần giải ngân thứ hai có ngày giá trị riêng | Tính lãi trên từng phần dư nợ từ ngày hiệu lực tương ứng |
| BANK-DISB-PART-40 | Thu nợ gốc sau giải ngân | Giảm dư nợ theo số gốc đã thu có hiệu lực |
| BANK-DISB-PART-41 | Khoản vay từng lần thu gốc | Không tự khôi phục quyền rút lại nếu hợp đồng không cho phép |
| BANK-DISB-PART-42 | Phí giải ngân được thu | Ghi nhận phí riêng; không nhầm thành giảm gốc |
| BANK-DISB-PART-43 | Một hóa đơn xuất hiện trong hai hồ sơ/facility | Kiểm tra tài trợ trùng và phần giá trị chưa thanh toán |
| BANK-DISB-PART-44 | Chứng từ nghiệm thu là điều kiện của đợt | Không giải ngân khi chưa có nghiệm thu hợp lệ |
| BANK-DISB-PART-45 | Hợp đồng cho phép tạm ứng trước nghiệm thu | Kiểm tra đúng điều kiện tạm ứng/bảo lãnh; không áp sai điều kiện nghiệm thu cuối |
| BANK-DISB-PART-46 | Facility bị dừng do sự kiện vi phạm | Dừng giải ngân theo phạm vi và quyết định có hiệu lực |
| BANK-DISB-PART-47 | Hạn mức bị giảm giữa hai đợt | Tính theo hạn mức mới có hiệu lực; không dùng hạn mức cũ |
| BANK-DISB-PART-48 | Đối soát cuối ngày khoản vay | Khớp quyết định, hợp đồng, chứng từ, phê duyệt, thanh toán và dư nợ |
| BANK-DISB-PART-49 | Đối soát hạn mức và reservation | Hạn mức còn lại khớp tổng giải ngân, khoản giữ và phần khóa |
| BANK-DISB-PART-50 | Đối soát clearing với sổ khoản vay | Mỗi lần thanh toán/ghi sổ được phản ánh đúng một lần |
| BANK-DISB-PART-51 | Tải cao với nhiều yêu cầu cùng facility | Đạt p95/p99 theo SLA; không vượt hạn mức và không ghi nhận trùng |
| BANK-DISB-PART-52 | Hồ sơ UNKNOWN kéo dài | Có mã gốc, số tiền, tuổi khoản, trạng thái đã biết và người xử lý |
| BANK-DISB-PART-53 | Tra cứu một lần giải ngân đã hoàn tất | Tái dựng được chứng từ, vốn tự có, phê duyệt, Payment ID, bút toán và ngày giá trị |
| BANK-DISB-PART-54 | Thay đổi tài khoản người thụ hưởng sau phê duyệt | Có dấu vết xác minh và phê duyệt lại trước thanh toán |

## 16. Lời giải tham chiếu cho hồ sơ Minh An

### 16.1. Kiểm tra điều kiện chung

Quyết định DEC-2026-118 và hợp đồng LN-2026-075 còn hiệu lực trong thời hạn rút vốn. Mục đích mua và lắp đặt máy móc thuộc hợp đồng SUP-55. Hồ sơ pháp lý, tài sản bảo đảm, bảo hiểm, tài khoản và thẩm quyền đã có chứng cứ. Không có sự kiện dừng giải ngân.

Kết luận: điều kiện chung trước lần giải ngân đầu tiên đạt theo dữ kiện đề bài. Vẫn phải xác nhận các điều kiện còn hiệu lực tại thời điểm thực hiện mỗi đợt.

### 16.2. Đợt 1

Chi phí hợp lệ 875 triệu VND, tỷ lệ tài trợ tối đa 80%, nên ngân hàng tài trợ tối đa 700 triệu VND. Vốn tự có tối thiểu 175 triệu VND và đã được chứng minh thanh toán. Yêu cầu 700 triệu không vượt hạn mức và có chứng từ hợp lệ.

Kết luận: DISB-001 đủ điều kiện giải ngân 700 triệu VND nếu kiểm tra cuối về người thụ hưởng, tài khoản, phê duyệt và trạng thái thanh toán vẫn đạt.

Sau khi ghi sổ:

| Chỉ tiêu | Trước đợt 1 | Sau đợt 1 |
|---|---:|---:|
| Hạn mức được duyệt | 1.200 triệu | 1.200 triệu |
| Tổng đã giải ngân | 0 | 700 triệu |
| Dư nợ gốc | 0 | 700 triệu |
| Hạn mức chưa giải ngân | 1.200 triệu | 500 triệu |
| Vốn tự có đã chứng minh | 0 | 175 triệu |

Retry DRQ-001 sau timeout là cùng yêu cầu. Ngân hàng tra cứu DISB-001 và Payment ID gốc; không ghi tăng dư nợ hoặc chuyển tiền lần hai.

### 16.3. Đợt 2

Chi phí hợp lệ 625 triệu VND, tài trợ tối đa 80% tương ứng 500 triệu VND. Vốn tự có tối thiểu 125 triệu VND và đã được chứng minh. Hạn mức còn lại sau đợt 1 là 500 triệu VND. DRQ-002 có chứng từ và hạng mục riêng.

Kết luận: DISB-002 đủ điều kiện giải ngân 500 triệu VND nếu chứng từ nghiệm thu/lắp đặt, người thụ hưởng, điều kiện chung, hiệu lực hạn mức và quyền phê duyệt đều đạt tại thời điểm kiểm tra.

Sau khi ghi sổ:

| Chỉ tiêu | Sau đợt 1 | Sau đợt 2 |
|---|---:|---:|
| Hạn mức được duyệt | 1.200 triệu | 1.200 triệu |
| Tổng đã giải ngân | 700 triệu | 1.200 triệu |
| Dư nợ gốc trước thu nợ | 700 triệu | 1.200 triệu |
| Hạn mức chưa giải ngân | 500 triệu | 0 |
| Vốn tự có đã chứng minh | 175 triệu | 300 triệu |

### 16.4. Ảnh hưởng đến tài khoản và sổ cái

Vì cả hai đợt thanh toán trực tiếp cho nhà cung cấp, tài khoản tiền gửi của Minh An không tự tăng 700 triệu rồi 500 triệu. Sổ khoản vay tăng dư nợ tương ứng với các lần giải ngân đã ghi nhận; hệ thống thanh toán ghi nhận tiền chuyển đến nhà cung cấp; hệ thống tiền gửi chỉ thay đổi nếu có giao dịch riêng trên tài khoản khách hàng.

Vốn tự có 175 triệu và 125 triệu là tiền của khách hàng đã thanh toán cho nhà cung cấp, không phải dư nợ ngân hàng. Tổng chi phí dự án 1,5 tỷ được tài trợ bởi 1,2 tỷ vốn vay và 300 triệu vốn tự có.

### 16.5. Kết quả retry và đối soát

DRQ-001 được gửi lại cùng mã và cùng nội dung nên hệ thống trả trạng thái của DISB-001. DRQ-002 là một lần giải ngân độc lập vì có mã, hạng mục và bộ chứng từ riêng. Đối soát phải thể hiện:
- Một lần giải ngân 700 triệu gắn DISB-001.
- Một attempt retry của DRQ-001 nhưng không có bút toán hoặc payment trùng.
- Một lần giải ngân 500 triệu gắn DISB-002.
- Tổng thanh toán nhà cung cấp 1,2 tỷ VND từ ngân hàng.
- Tổng vốn tự có 300 triệu VND đã chứng minh.
- Dư nợ gốc 1,2 tỷ VND trước thu nợ.
- Hạn mức chưa giải ngân bằng 0.
- Hai ngày giá trị/chi tiết tính lãi theo hợp đồng và chứng từ.
- Không có phí hoặc bút toán bị nhân đôi do retry.

### 16.6. Nếu vốn tự có đợt 2 chỉ có 100 triệu

Khách hàng phải góp 20% của 625 triệu, tức 125 triệu. Nếu mới chứng minh 100 triệu và hợp đồng yêu cầu đủ vốn tự có trước giải ngân, còn thiếu 25 triệu. Ngân hàng chưa được giải ngân 500 triệu theo điều kiện hiện tại.

Nếu chính sách cho phép tỷ lệ vốn tự có được phân bổ lũy kế giữa các đợt, phải kiểm tra tổng vốn tự có đã góp và tổng chi phí được thanh toán; không tự bỏ điều kiện của phụ lục. Mọi thay đổi cách phân bổ phải được xác nhận theo thẩm quyền.

### 16.7. Nếu hóa đơn đợt 2 đã được dùng ở nơi khác

Ngân hàng cần xác minh số tiền hóa đơn đã được thanh toán/tài trợ, bên đã tài trợ và phần nghĩa vụ còn lại. Chỉ phần chi phí chưa được tài trợ và vẫn thuộc phương án được duyệt mới được xem xét. Nếu hóa đơn đã được tài trợ toàn bộ, từ chối sử dụng lại làm căn cứ giải ngân.

### 16.8. Nếu chưa rõ DRQ-001 đã chuyển tiền chưa

Giữ trạng thái UNKNOWN. Tra cứu Draw Request ID, Disbursement ID, Payment ID, reservation, bút toán cho vay, clearing và xác nhận ngân hàng nhận. Khi đã xác định được kết quả, cập nhật một lần theo chứng cứ. Không gửi payment mới chỉ vì kênh chưa nhận được phản hồi.

## 17. Kết luận kiểm tra hồ sơ

Một hồ sơ đủ điều kiện giải ngân từng phần phải chứng minh được đồng thời: khoản vay và hợp đồng còn hiệu lực; điều kiện chung và điều kiện riêng của đợt đã đạt; chi phí và vốn tự có được xác minh; số tiền không vượt tỷ lệ tài trợ và hạn mức còn lại; người thụ hưởng đúng; cấp phê duyệt đúng; và thanh toán/ghi sổ có thể đối soát theo mã duy nhất.

Trong ví dụ Minh An, hai đợt 700 triệu và 500 triệu là hai lần giải ngân độc lập thuộc cùng một facility. Việc gửi lại DRQ-001 sau timeout chỉ là retry của đợt 1 và không tạo thêm dư nợ. Sau khi cả hai đợt được ghi sổ, tổng dư nợ gốc là 1,2 tỷ VND trước thu nợ, hạn mức chưa giải ngân bằng 0 và vốn tự có đã tham gia là 300 triệu VND. Chỉ các sự kiện giải ngân, thu nợ, thu phí và thanh toán thực tế mới tạo biến động tương ứng trên sổ kế toán; quyết định phê duyệt hoặc việc gửi yêu cầu tự nó không làm tăng tiền gửi hay dư nợ.
