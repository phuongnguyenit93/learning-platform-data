# Thực hành chấp nhận hai khoản chi hợp lệ có thông tin giống nhau

Trong nghiệp vụ ngân hàng, hai lệnh chi có cùng tài khoản nguồn, người thụ hưởng, số tiền, đồng tiền và nội dung chuyển tiền vẫn có thể là hai chỉ thị hợp lệ riêng biệt. Ví dụ, khách hàng chủ động thanh toán hai lần cùng một hóa đơn, chuyển hai khoản đặt cọc bằng nhau hoặc gửi hai khoản tiền giống nhau cho cùng một người nhận theo hai nghĩa vụ khác nhau. Ngân hàng phải chấp nhận cả hai khi có bằng chứng về hai ý định thanh toán riêng, mỗi lệnh được xác nhận và phê duyệt hợp lệ, đồng thời tài khoản đáp ứng số dư và hạn mức.

Ngược lại, khi một chỉ thị duy nhất được gửi lại do timeout, mất phản hồi hoặc khách hàng bấm thử lại, ngân hàng chỉ được thực hiện một lần ghi nợ. Lần gửi lại phải tra cứu và trả kết quả của lệnh gốc. Hai trường hợp có thể có dữ liệu giao dịch giống hệt nhau, vì vậy không thể chỉ so tài khoản, người nhận, số tiền hoặc nội dung để quyết định lệnh nào bị coi là trùng.

## 1. Phân biệt dữ liệu giống nhau và chỉ thị giống nhau

Một giao dịch có hai lớp thông tin:

- **Dữ liệu thanh toán:** tài khoản nguồn, người thụ hưởng, ngân hàng nhận, số tiền, đồng tiền, nội dung, ngày thực hiện và phí.
- **Danh tính chỉ thị:** mã yêu cầu gốc, lần khách hàng xác nhận, người khởi tạo, người phê duyệt, thời điểm, kênh và quan hệ với giao dịch trước đó.

Hai lệnh có thể giống nhau hoàn toàn ở lớp dữ liệu thanh toán nhưng khác nhau ở danh tính chỉ thị. Khi khách hàng thực sự tạo và xác nhận hai khoản chi riêng, ngân hàng phải quản lý hai nghĩa vụ thanh toán riêng.

| Tiêu chí | Gửi lại cùng một chỉ thị | Hai chỉ thị độc lập |
|---|---|---|
| Ý định của khách hàng | Một khoản chi, được gửi lại để hỏi hoặc tiếp tục xử lý. | Hai khoản chi mà khách hàng chủ động xác nhận riêng. |
| Mã yêu cầu gốc | Cùng mã chỉ thị/khóa chống lặp. | Mỗi chỉ thị có mã riêng. |
| Dữ liệu thanh toán | Thường giống nhau. | Có thể giống nhau hoàn toàn. |
| Phê duyệt | Kế thừa trạng thái của chỉ thị gốc; không tạo phê duyệt mới cho lần gửi lại. | Mỗi chỉ thị đáp ứng quy tắc xác thực/phê duyệt của chính nó. |
| Ghi nợ | Tối đa một lần cho chỉ thị gốc. | Mỗi chỉ thị ghi nợ một lần nếu được chấp nhận và thực hiện. |
| Phí và hạn mức | Không phát sinh lần nữa chỉ vì gửi lại. | Tính riêng cho từng lệnh theo biểu phí và hạn mức. |
| Đối soát | Mọi lần gửi lại liên kết với một giao dịch gốc. | Có hai mã giao dịch và hai bộ bút toán riêng. |

Không được kết luận hai lệnh là trùng chỉ vì chúng được tạo gần nhau hoặc có cùng nội dung. Cũng không được kết luận chúng độc lập chỉ vì có hai mã kỹ thuật khác nhau; ngân hàng phải xác định mã nào đại diện cho một chỉ thị khách hàng thực sự được xác nhận.

## 2. Ví dụ trọng tâm: chấp nhận hai khoản chi giống nhau

Khách hàng A có tài khoản thanh toán với số dư khả dụng 20.000.000 đồng. Khách hàng tạo hai lệnh riêng để chuyển cho cùng người thụ hưởng B:

| Thuộc tính | Lệnh 1 | Lệnh 2 |
|---|---|---|
| Tài khoản nguồn | A | A |
| Người thụ hưởng | B | B |
| Số tài khoản nhận | 123456789 | 123456789 |
| Số tiền | 4.000.000 đồng | 4.000.000 đồng |
| Đồng tiền | VND | VND |
| Nội dung | Thanh toán tiền hàng | Thanh toán tiền hàng |
| Mã chỉ thị | PAY-001 | PAY-002 |
| Xác nhận của khách hàng | Xác nhận riêng lần 1 | Xác nhận riêng lần 2 |

Khách hàng đã xem và xác nhận từng lệnh. Cả hai lệnh có quyền phê duyệt hợp lệ, tài khoản nguồn không bị hạn chế và tổng số tiền cần ghi nợ nằm trong số dư khả dụng. Ngân hàng phải chấp nhận hai lệnh riêng.

Nếu không thu phí, sau khi cả hai lệnh ghi nợ thành công:

- Tài khoản A giảm tổng cộng 8.000.000 đồng, còn 12.000.000 đồng.
- Tài khoản B nhận tổng cộng 8.000.000 đồng nếu cả hai lệnh được ghi có thành công.
- Sổ giao dịch có hai mã thanh toán riêng.
- Mỗi lệnh có một lần ghi nợ và một lần ghi có/đối ứng tương ứng.

Hai lệnh không được gộp thành một lệnh 8.000.000 đồng vì khách hàng đã xác nhận hai chỉ thị và ngân hàng cần giữ nguyên dấu vết của từng nghĩa vụ. Ngân hàng cũng không được tự loại lệnh thứ hai chỉ vì dữ liệu giống lệnh thứ nhất.

### 2.1. Nếu khách hàng chỉ gửi lại lệnh 1

Giả sử lệnh PAY-001 đã được ghi nợ và gửi đi nhưng ứng dụng không nhận được phản hồi. Ứng dụng gửi lại cùng mã PAY-001 với cùng nội dung. Đây vẫn là một chỉ thị.

Ngân hàng tra cứu PAY-001 và trả lại trạng thái, mã tham chiếu cùng kết quả hiện có. Tài khoản A chỉ giảm 4.000.000 đồng một lần. Không tạo thêm lệnh chi, không ghi có B lần hai và không thu phí lần hai.

### 2.2. Nếu hai lệnh có mã khác nhau nhưng chỉ có một lần xác nhận

Nếu kênh vô tình tạo PAY-001 và PAY-002 từ một thao tác duy nhất do lỗi gửi lại, hai mã khác nhau chưa đủ chứng minh có hai ý định riêng. Ngân hàng cần kiểm tra dấu vết xác nhận, phiên giao dịch và quan hệ giữa yêu cầu gốc với yêu cầu phát sinh. Nếu chỉ có một xác nhận của khách hàng, lệnh thứ hai phải được đưa vào kiểm tra trùng/ngoại lệ, không tự động ghi nợ.

## 3. Bằng chứng để xác định hai khoản chi độc lập

Ngân hàng cần có bằng chứng rằng khách hàng đã đưa ra hai chỉ thị riêng. Tùy kênh và loại khách hàng, hồ sơ nên lưu:

- Mã chỉ thị do kênh cấp cho mỗi lần khách hàng xác nhận.
- Thời điểm tạo, xem lại và xác nhận từng lệnh.
- Nội dung xác nhận cuối cùng gồm người nhận, số tiền, đồng tiền và tài khoản nguồn.
- Kết quả xác thực của từng lần xác nhận.
- Người khởi tạo và người phê duyệt của từng lệnh.
- Mã phiên/kênh và thông tin liên kết với yêu cầu trước nếu có.
- Mã tham chiếu giao dịch sau khi ngân hàng tiếp nhận.
- Bằng chứng khách hàng chủ động tạo lệnh thứ hai nếu dữ liệu có dấu hiệu lặp bất thường.

Đối với khách hàng cá nhân, hai thao tác xác nhận riêng qua phương thức xác thực được ngân hàng chấp nhận có thể là bằng chứng quan trọng. Đối với khách hàng doanh nghiệp, cần lưu người lập, người duyệt và kết quả chữ ký theo ma trận quyền. Nếu chính sách yêu cầu hai cấp duyệt cho từng lệnh, không dùng một lần phê duyệt để mặc nhiên bao phủ hai lệnh có mã riêng, trừ khi thỏa thuận cho phép phê duyệt theo lô.

Bằng chứng phải thể hiện đúng nội dung khách hàng đã xác nhận. Nếu sau khi xác nhận, ngân hàng hoặc kênh thay đổi số tiền, người nhận, tài khoản nguồn hay đồng tiền, cần xác định có phải lấy lại xác nhận/phê duyệt hay không.

## 4. Mã chỉ thị và quy tắc chống xử lý lặp

Mỗi chỉ thị thanh toán cần có một mã nhận diện ổn định trong suốt vòng đời xử lý. Khi kênh gửi lại do không nhận được phản hồi, kênh phải sử dụng lại mã của chỉ thị ban đầu.

Quy tắc nghiệp vụ cốt lõi:

1. **Cùng mã chỉ thị, cùng nội dung:** tra cứu giao dịch gốc và trả trạng thái hiện có; không tạo thêm nghĩa vụ ghi nợ.
2. **Cùng mã chỉ thị, nội dung khác:** từ chối hoặc đưa vào trạng thái xung đột; không âm thầm sửa lệnh gốc và không xử lý như lệnh mới.
3. **Mã chỉ thị mới, nội dung giống:** có thể là lệnh độc lập nếu có bằng chứng về ý định và xác nhận riêng; vẫn phải kiểm tra dấu hiệu gửi lặp ngoài ý muốn.
4. **Mã mới nhưng không có xác nhận riêng:** chưa đủ căn cứ chấp nhận như khoản chi thứ hai; đưa vào kiểm tra theo quy tắc kênh và hồ sơ.
5. **Không có mã chỉ thị ổn định:** phải dựa vào mã tham chiếu kênh, hồ sơ xác nhận và tra soát; không dùng riêng tổ hợp số tiền/người nhận làm khóa chống lặp.

Mã chỉ thị phải được ràng buộc với khách hàng, loại nghiệp vụ và phạm vi ngân hàng/kênh phù hợp để tránh xung đột giữa hai khách hàng hoặc hai loại giao dịch. Mã đã dùng không được tái sử dụng cho một khoản chi mới sau khi giao dịch cũ hoàn tất.

Nếu cùng mã được gửi lại sau khi giao dịch đã thành công, ngân hàng trả kết quả cũ. Nếu lệnh gốc đang chờ, ngân hàng trả trạng thái đang xử lý. Nếu lệnh gốc đã bị từ chối, ngân hàng trả kết quả từ chối; khách hàng muốn thanh toán lại phải tạo chỉ thị mới sau khi biết kết quả và đáp ứng điều kiện.

## 5. Không dùng riêng dữ liệu thanh toán để tự động loại lệnh

Các thuộc tính như tài khoản nguồn, tài khoản nhận, số tiền, đồng tiền, nội dung và thời gian gần nhau có thể giúp nhận diện dấu hiệu nghi ngờ trùng. Chúng không đủ để chứng minh khách hàng chỉ có một ý định thanh toán.

Ví dụ khách hàng có thể trả hai hóa đơn cùng số tiền cho cùng một nhà cung cấp trong cùng ngày. Nội dung chuyển khoản có thể giống nhau vì mẫu thanh toán của nhà cung cấp không yêu cầu mã hóa đơn. Hai khoản này vẫn có thể là hai nghĩa vụ riêng.

Ngân hàng có thể dùng quy tắc cảnh báo trùng để yêu cầu khách hàng xác nhận thêm, đặc biệt khi hai lệnh giống nhau được tạo trong khoảng thời gian ngắn. Tuy nhiên, cảnh báo không được tự động biến thành từ chối nếu khách hàng đã xác nhận hai chỉ thị riêng và lệnh đáp ứng điều kiện.

| Dấu hiệu | Ý nghĩa | Cách xử lý |
|---|---|---|
| Cùng mã chỉ thị và cùng nội dung | Bằng chứng mạnh của gửi lại cùng yêu cầu. | Trả trạng thái lệnh gốc; không ghi nợ lần nữa. |
| Cùng mã nhưng số tiền hoặc người nhận khác | Xung đột nội dung của một mã. | Từ chối/tra soát; không ghi đè lệnh gốc. |
| Mã khác, hai lần xác nhận riêng | Có thể là hai chỉ thị độc lập. | Kiểm tra quyền, số dư, hạn mức và chấp nhận từng lệnh. |
| Mã khác, chỉ một lần xác nhận | Có dấu hiệu kênh tạo mã mới khi retry. | Kiểm tra quan hệ gửi lại; chưa tự động ghi nợ lần hai. |
| Cùng nguồn, người nhận, số tiền, nội dung và thời gian gần nhau | Dấu hiệu tương đồng, chưa kết luận trùng. | Có thể yêu cầu xác nhận bổ sung theo chính sách. |
| Hai dòng giống nhau trong file lô | Có thể là hai khoản chi riêng hoặc một dòng bị nhân đôi. | Kiểm tra mã dòng, chứng từ, chỉ thị file và quy tắc phê duyệt theo lô. |

## 6. Kiểm tra số dư và hạn mức cho hai lệnh riêng

Khi hai lệnh độc lập cùng trừ một tài khoản, ngân hàng phải kiểm tra khả năng thanh toán trên tổng các nghĩa vụ đã ghi sổ, đã giữ và đang được chấp nhận. Không được để mỗi lệnh kiểm tra riêng trên cùng một số dư ban đầu rồi cả hai cùng vượt khả năng chi trả.

Ví dụ tài khoản A có 10.000.000 đồng khả dụng, hai lệnh độc lập mỗi lệnh 4.000.000 đồng và phí 1.000 đồng/lệnh. Tổng cần ghi nợ là 8.002.000 đồng. Nếu không có giao dịch khác và hạn mức đủ, cả hai có thể được chấp nhận; số dư khả dụng còn lại là 1.998.000 đồng.

Nếu tài khoản chỉ có 7.000.000 đồng khả dụng, tổng hai lệnh vượt số dư. Ngân hàng phải áp dụng thứ tự xử lý/giữ tiền đã công bố. Ví dụ lệnh 1 được chấp nhận và giữ 4.001.000 đồng, phần khả dụng còn lại là 2.999.000 đồng; lệnh 2 không đủ điều kiện nếu không có hạn mức khác. Không được ghi nợ 8.002.000 đồng chỉ vì hai lệnh đã được khách hàng xác nhận.

Cần kiểm tra:
- Số dư sổ và số dư khả dụng tại thời điểm chấp nhận/thực hiện.
- Các khoản phong tỏa, giữ chỗ và giao dịch ghi nợ đang chờ.
- Hạn mức theo tài khoản, khách hàng, kênh, ngày và loại giao dịch.
- Hạn mức thấu chi còn lại và điều kiện được sử dụng.
- Tổng số tiền đã dùng bởi các lệnh khác được chấp nhận cùng thời điểm.
- Phí, thuế trên phí và số tiền quy đổi nếu có.
- Quy tắc ưu tiên khi nhiều lệnh cạnh tranh cùng số dư.

Mỗi lệnh có mã riêng nhưng hạn mức theo khách hàng hoặc tài khoản có thể là hạn mức chung. Khi lệnh thứ nhất được chấp nhận, số tiền và hạn mức tương ứng phải được tính vào phần còn lại trước khi đánh giá lệnh thứ hai.

## 7. Phê duyệt theo từng lệnh và trường hợp doanh nghiệp

Hai lệnh độc lập phải đáp ứng quy tắc phê duyệt theo từng chỉ thị, trừ khi hợp đồng doanh nghiệp quy định một cơ chế phê duyệt theo lô bao phủ rõ ràng các dòng thanh toán.

| Loại khách hàng | Quy tắc cần xác định |
|---|---|
| Cá nhân | Mỗi lệnh có xác nhận của chủ tài khoản theo phương thức và hạn mức kênh. Hai khoản chi riêng phải có hai bằng chứng chỉ thị riêng. |
| Đồng sở hữu | Kiểm tra chế độ chữ ký áp dụng cho từng khoản chi; không mặc định một đồng chủ có thể tạo cả hai lệnh. |
| Doanh nghiệp một cấp duyệt | Xác định người có quyền duyệt từng lệnh và giới hạn theo tài khoản/ngày. |
| Doanh nghiệp nhiều cấp duyệt | Mỗi lệnh phải có đủ người duyệt theo ma trận; phê duyệt một lệnh không tự động phê duyệt lệnh thứ hai. |
| Lệnh theo file/lô | Xác định chữ ký bao phủ toàn file hay từng dòng, cách xác nhận tổng tiền và cách xử lý dòng giống nhau. |
| Người được ủy quyền | Kiểm tra phạm vi tài khoản, người thụ hưởng, số tiền, loại giao dịch và thời hạn ủy quyền. |

Nếu một file doanh nghiệp có hai dòng giống nhau và người ký đã phê duyệt toàn file với tổng số tiền, ngân hàng có thể xử lý hai dòng như hai khoản chi nếu quy tắc sản phẩm và hồ sơ file xác định mỗi dòng là một chỉ thị riêng. Nếu hệ thống tự nhân đôi một dòng trong quá trình nhận file, không được coi là hai khoản chi chỉ vì xuất hiện hai bản ghi.

## 8. Phí, tỷ giá và quyền lợi khách hàng

Gửi lại cùng chỉ thị không được tính là một giao dịch mới để thu thêm phí hoặc tiêu hao thêm lượt miễn phí. Hai chỉ thị độc lập có thể phát sinh hai khoản phí theo biểu phí, ngay cả khi dữ liệu thanh toán giống nhau.

Ví dụ phí 1.000 đồng cho mỗi lệnh:
- PAY-001 và PAY-002 là hai lệnh riêng được khách hàng xác nhận: phí tổng cộng 2.000 đồng nếu biểu phí tính theo lệnh.
- PAY-001 được gửi ba lần do timeout: chỉ một khoản phí 1.000 đồng nếu lệnh gốc được thực hiện và biểu phí không quy định phí tra soát riêng.

Với giao dịch ngoại tệ, mỗi lệnh độc lập có thể có báo giá/tỷ giá riêng theo thời điểm chấp nhận. Nếu hai lệnh được xác nhận ở hai thời điểm khác nhau, số tiền quy đổi có thể khác dù số tiền ngoại tệ giống nhau. Retry cùng lệnh phải giữ nguyên điều kiện tỷ giá đã chấp thuận nếu báo giá còn hiệu lực; nếu hết hiệu lực, xử lý theo điều khoản và yêu cầu khách hàng xác nhận lại khi cần.

Thông báo giao dịch cần hiển thị từng mã lệnh, số tiền, phí, tỷ giá và kết quả. Không gộp hai lệnh độc lập thành một dòng lịch sử khiến khách hàng không thể nhận biết hai lần ghi nợ.

## 9. Bút toán khi chấp nhận hai khoản chi hợp lệ

Giả sử khách hàng A có 20.000.000 đồng và tạo hai lệnh riêng PAY-001, PAY-002, mỗi lệnh chuyển 4.000.000 đồng tới B. Ngân hàng thu phí riêng 1.000 đồng cho mỗi lệnh. Cả hai lệnh đã được xác nhận, phê duyệt và đủ số dư.

Ở mức sơ đồ kế toán minh họa cho từng lệnh chuyển ra ngoài:

| Bút toán cho mỗi lệnh | Nợ | Có |
|---|---:|---:|
| Ghi nợ tài khoản tiền gửi khách hàng A | 4.000.000 đồng | |
| Ghi nhận khoản phải trả/đối ứng thanh toán | | 4.000.000 đồng |
| Thu phí riêng | 1.000 đồng | |
| Ghi nhận doanh thu phí | | 1.000 đồng |

Hai lệnh tạo hai bộ bút toán có mã tham chiếu riêng. Tổng cộng:
- Ghi nợ tài khoản A: 8.002.000 đồng.
- Ghi nhận nghĩa vụ thanh toán: 8.000.000 đồng.
- Ghi nhận doanh thu phí: 2.000 đồng, chưa xét thuế trên phí.
- Số dư tài khoản A còn 11.998.000 đồng, giả định số dư đầu kỳ 20.000.000 đồng và không có giao dịch khác.

Nếu chuyển nội bộ giữa hai tài khoản trong cùng ngân hàng, mỗi lệnh ghi nợ tài khoản nguồn và ghi có tài khoản đích cùng số tiền; phí được hạch toán riêng nếu có. Không ghi nhận hai lệnh độc lập thành một bút toán tổng duy nhất nếu việc đó làm mất liên kết tới từng chỉ thị và từng lần xác nhận.

Nếu một lệnh thất bại trước khi ghi sổ, chỉ lệnh còn lại được ghi nợ. Nếu lệnh đã ghi nợ nhưng phản hồi bị mất, tra cứu bút toán gốc trước khi thử lại; không tạo bút toán thứ hai.

## 10. Bút toán giữ tiền, ghi nợ và giải phóng

Một số ngân hàng đặt giữ tiền ngay khi chấp nhận lệnh. Khoản giữ làm giảm số dư khả dụng nhưng không phải bút toán ghi nợ tiền gửi. Khi hai lệnh riêng được chấp nhận, mỗi khoản giữ phải có mã lệnh riêng.

Ví dụ A có 10.000.000 đồng khả dụng, PAY-001 giữ 4.001.000 đồng và PAY-002 giữ 4.001.000 đồng:
- Số dư sổ vẫn giữ nguyên trong giai đoạn giữ tiền.
- Tổng khoản giữ là 8.002.000 đồng.
- Số dư khả dụng còn 1.998.000 đồng.
- Khi mỗi lệnh ghi sổ, khoản giữ tương ứng được chuyển thành ghi nợ và giải phóng đúng một lần.
- Nếu PAY-002 bị từ chối, chỉ giải phóng khoản giữ của PAY-002; PAY-001 vẫn tiếp tục.

Không tạo thêm một khoản giữ khi cùng mã chỉ thị được gửi lại. Nếu ngân hàng ghi nhận giữ tiền cho PAY-001 rồi nhận lại PAY-001, phải trả trạng thái giữ hiện có. Nếu hai lệnh có mã riêng và bằng chứng xác nhận riêng, mỗi lệnh có thể có khoản giữ riêng sau khi kiểm tra tổng số dư.

## 11. Trạng thái giao dịch và xử lý retry

Ngân hàng cần quản lý trạng thái riêng cho từng chỉ thị. Một lệnh gửi lại phải tra cứu trạng thái gốc, không tạo chuỗi trạng thái mới làm phát sinh khoản chi khác.

| Trạng thái | Ý nghĩa | Xử lý khi nhận lại cùng mã |
|---|---|---|
| Mới tạo | Chưa gửi xác nhận cuối. | Tiếp tục cùng hồ sơ hoặc hủy theo yêu cầu. |
| Đã tiếp nhận | Ngân hàng nhận được chỉ thị. | Trả mã tiếp nhận và trạng thái kiểm tra. |
| Chờ xác thực/phê duyệt | Chưa đủ điều kiện chấp nhận. | Tiếp tục chờ trên cùng chỉ thị; không tạo lệnh khác. |
| Đã chấp nhận/đã giữ tiền | Đã qua kiểm tra và có thể đã giữ tiền. | Trả trạng thái hiện tại; không giữ thêm. |
| Đang gửi/đang xử lý | Đã bắt đầu thực hiện. | Tra cứu kết quả của lệnh gốc; không ghi nợ hoặc gửi thanh toán lần hai. |
| Đã ghi sổ/đã gửi tuyến | Bút toán gốc đã được ghi nhận hoặc lệnh đã ra tuyến. | Trả mã giao dịch và tham chiếu gốc. |
| Đã quyết toán/đã ghi có | Giao dịch đã hoàn tất theo trạng thái được xác nhận. | Trả kết quả cuối; không thực hiện lại. |
| Bị từ chối | Lệnh không được chấp nhận/thực hiện. | Trả lý do gốc; lệnh mới phải có mã mới và xác nhận riêng. |
| Đang tra soát/chưa rõ kết quả | Chưa xác định được trạng thái cuối. | Tiếp tục tra soát cùng mã; không gửi lệnh thay thế. |
| Đã trả lại/đã hoàn | Tiền đã được trả theo luồng hoàn. | Trả trạng thái hoàn; muốn thanh toán lại cần chỉ thị mới. |

Một trạng thái “đang xử lý” có thể tồn tại sau timeout. Timeout chỉ có nghĩa kênh chưa nhận được phản hồi trong thời hạn; nó không chứng minh giao dịch thất bại. Ngân hàng phải kiểm tra bút toán, khoản giữ và phản hồi từ tuyến thanh toán trước khi quyết định thử lại.

## 12. Cùng mã nhưng nội dung thay đổi

Nếu một yêu cầu dùng lại cùng mã nhưng thay đổi số tiền, người thụ hưởng, tài khoản nhận, đồng tiền hoặc tài khoản nguồn, ngân hàng không được coi đó là lần gửi lại hợp lệ của cùng chỉ thị.

Ví dụ PAY-001 ban đầu chuyển 4.000.000 đồng cho B. Lần gửi sau vẫn dùng PAY-001 nhưng đổi thành 6.000.000 đồng hoặc đổi người nhận sang C. Đây là xung đột dữ liệu. Ngân hàng phải:
- Giữ nguyên hồ sơ gốc và nội dung khách hàng đã xác nhận.
- Từ chối nội dung khác gắn với cùng mã hoặc đưa vào trạng thái xung đột.
- Không ghi nợ theo nội dung mới.
- Yêu cầu khách hàng tạo chỉ thị mới và xác nhận/phê duyệt lại.
- Lưu cả hai bộ dữ liệu để tra soát nếu cần.

Không ghi đè dữ liệu lệnh cũ vì có thể làm sai bằng chứng về khoản tiền khách hàng đã chấp thuận. Nếu khách hàng muốn sửa lệnh trước khi ghi sổ, cần thực hiện chức năng sửa đổi có kiểm soát hoặc hủy lệnh cũ và tạo lệnh mới theo quy tắc sản phẩm.

## 13. Hai lệnh giống nhau trong file thanh toán theo lô

File doanh nghiệp có thể chứa hai dòng giống nhau vì hai hóa đơn có cùng số tiền, hoặc do người lập vô tình sao chép một dòng. Ngân hàng phải phân biệt theo định danh dòng và bằng chứng phê duyệt.

| Tình huống | Cách xử lý |
|---|---|
| Hai dòng có mã dòng riêng, chứng từ/ý định riêng và file được phê duyệt đầy đủ | Có thể chấp nhận cả hai dù thông tin thanh toán giống nhau. |
| Một dòng trong cùng file bị lặp do lỗi tạo file | Đưa vào kiểm tra trùng theo mã dòng/chứng từ và quy tắc doanh nghiệp; không tự ghi nợ hai lần. |
| Cùng file được gửi lại sau timeout với cùng mã file | Tra cứu trạng thái file và từng dòng; không xử lý lại các dòng đã thành công. |
| File mới có mã file mới nhưng chứa lại toàn bộ dòng cũ | Kiểm tra mã lô, mã dòng, kỳ thanh toán và xác nhận của doanh nghiệp; không chỉ dựa vào mã file mới. |
| Một số dòng đã thành công, một số dòng thất bại | Lưu kết quả từng dòng; chỉ gửi lại các dòng thất bại theo mã chỉ thị mới hoặc quy tắc retry được công bố. |

Nếu doanh nghiệp phê duyệt tổng file 8.000.000 đồng gồm hai dòng 4.000.000 đồng, ngân hàng phải giữ được quan hệ giữa phê duyệt tổng và từng dòng. Nếu file bị gửi lại, hai dòng đã thành công không được ghi nợ lần nữa. Nếu doanh nghiệp tạo file mới với hai khoản chi thực sự mới, cần mã lô và xác nhận mới.

## 14. Tải cao và hai lệnh đến đồng thời

Khi hai lệnh độc lập cùng được gửi trong thời gian ngắn, ngân hàng phải kiểm tra số dư và hạn mức theo trạng thái mới nhất của tài khoản. Việc hai lệnh có mã riêng không cho phép cả hai cùng sử dụng toàn bộ số dư ban đầu.

Ví dụ tài khoản A có 6.000.000 đồng khả dụng. Hai lệnh riêng mỗi lệnh 4.000.000 đồng được gửi gần như đồng thời. Kết quả hợp lệ phụ thuộc quy tắc xử lý và thứ tự chấp nhận:
- Một lệnh có thể được chấp nhận và giữ/ghi nợ 4.000.000 đồng.
- Lệnh còn lại chỉ được chấp nhận nếu sau khi tính lệnh thứ nhất, số dư khả dụng hoặc hạn mức vẫn đủ.
- Nếu không đủ, lệnh còn lại bị từ chối/chờ theo chính sách.
- Không được để hai lệnh cùng ghi nợ tổng 8.000.000 đồng khi khả năng chi trả chỉ có 6.000.000 đồng.

Ngân hàng cần theo dõi:
- Độ trễ xác định trạng thái mã chỉ thị.
- Độ trễ kiểm tra số dư khả dụng và hạn mức.
- Độ trễ đặt giữ và ghi sổ từng lệnh.
- Tỷ lệ phản hồi cuối cùng theo p95/p99.
- Số lệnh chờ, timeout và cần tra soát.
- Số giao dịch bị phát hiện gửi lặp hoặc xung đột nội dung.
- Tỷ lệ lệnh độc lập giống dữ liệu được xác nhận và thực hiện đúng.

Ngưỡng độ trễ phải theo cam kết dịch vụ của ngân hàng và kênh. Ví dụ minh họa: 95% yêu cầu tra cứu cùng mã chỉ thị trả trạng thái trong 2 giây; 99% lệnh hợp lệ được chấp nhận hoặc từ chối có lý do trong 5 giây; trạng thái ghi sổ được cập nhật đến kênh trong cửa sổ đã công bố. Đây không phải chuẩn chung cho mọi ngân hàng.

Khi tải cao, phải bảo đảm:
- Cùng mã và cùng nội dung chỉ có một tác động tiền.
- Cùng mã nhưng khác nội dung bị chặn/xử lý xung đột.
- Hai mã riêng có hai bằng chứng chỉ thị nếu được xem là hai khoản chi.
- Số dư và hạn mức được tính trên tổng lệnh đã giữ, đang ghi sổ và đã ghi sổ.
- Không thu phí hoặc tiêu hao hạn mức hai lần do retry.
- Mỗi lệnh độc lập có một bộ bút toán và trạng thái riêng.
- Không mất liên kết giữa lệnh, lần gửi, phê duyệt, bút toán và phản hồi.

## 15. Xử lý giao dịch chưa rõ kết quả

Khi ngân hàng ghi nợ hoặc gửi lệnh ra tuyến nhưng phản hồi bị mất, trạng thái phải là chưa rõ kết quả cho đến khi tra cứu được. Không tự động tạo lệnh mới chỉ vì khách hàng bấm lại.

Quy trình xử lý:
1. Giữ mã chỉ thị gốc, mã giao dịch, số tiền, tài khoản nguồn/đích và thời điểm.
2. Tra cứu trạng thái lệnh trong sổ giao dịch và các bút toán ghi nợ/ghi có.
3. Kiểm tra khoản giữ còn tồn tại hay đã chuyển thành ghi nợ.
4. Tra cứu tham chiếu tuyến thanh toán và phản hồi từ ngân hàng nhận nếu là chuyển liên ngân hàng.
5. Nếu lệnh đã thành công, trả kết quả của lệnh gốc.
6. Nếu lệnh chưa được ghi sổ/gửi đi và thất bại rõ ràng, giải phóng khoản giữ; khách hàng có thể tạo lệnh mới với mã mới.
7. Nếu chỉ ghi nhận một phía hoặc có chênh lệch, chuyển tra soát; không tạo giao dịch thay thế.
8. Nếu lệnh hoàn một phần hoặc bị trả lại, ghi nhận số tiền thực tế và liên kết với lệnh gốc.

Nếu có hai lệnh độc lập PAY-001 và PAY-002, phải tra soát riêng từng mã. Kết quả PAY-001 thành công không chứng minh PAY-002 thành công. Không dùng tổng tiền chuyển trong ngày để suy ra kết quả từng lệnh.

## 16. Hủy, đảo và hoàn tiền

Hủy trước ghi sổ và đảo sau ghi sổ là hai nghiệp vụ khác nhau.

| Trạng thái | Xử lý |
|---|---|
| Chưa xác nhận | Hủy chỉ thị; không có bút toán tiền. |
| Đã giữ tiền, chưa ghi sổ | Hủy theo quyền và giải phóng khoản giữ của đúng mã lệnh. |
| Đang xử lý/chưa rõ | Tra cứu lệnh gốc trước khi hủy hoặc gửi yêu cầu thu hồi. |
| Đã ghi nợ nhưng chưa gửi tuyến | Xử lý hủy/hoàn nội bộ bằng bút toán liên kết nếu được phép. |
| Đã gửi hoặc quyết toán | Yêu cầu thu hồi/trả lại theo quy tắc tuyến; không xóa giao dịch gốc. |
| Đã ghi có người nhận | Không tự ghi nợ ngược tài khoản người nhận; cần căn cứ theo hợp đồng, sự đồng ý hoặc pháp luật áp dụng. |

Nếu khách hàng muốn hủy một trong hai khoản chi hợp lệ, ngân hàng phải xác định rõ mã lệnh cần hủy. Hủy PAY-002 không làm thay đổi PAY-001. Nếu cả hai đã ghi sổ, mỗi khoản hoàn/đảo cần tham chiếu riêng tới giao dịch gốc và có phê duyệt tương ứng.

Không dùng thao tác xóa hoặc sửa lịch sử để biến hai lệnh đã thực hiện thành một lệnh. Nếu ngân hàng ghi nợ trùng do lỗi xử lý, cần tạo bút toán hoàn/đảo có kiểm soát và lưu nguyên nhân.

## 17. Hồ sơ nghiệp vụ và dấu vết kiểm toán

Để giải thích vì sao hai khoản chi giống nhau được chấp nhận, hồ sơ phải chứng minh hai chỉ thị độc lập và hai lần thực hiện riêng.

| Nhóm dữ liệu | Thông tin cần lưu |
|---|---|
| Danh tính chỉ thị | Mã chỉ thị gốc, phạm vi duy nhất, mã kênh và quan hệ retry nếu có. |
| Dữ liệu thanh toán | Tài khoản nguồn/đích, người thụ hưởng, ngân hàng nhận, số tiền, đồng tiền và nội dung. |
| Ý định khách hàng | Thời điểm tạo, xác nhận từng lệnh, kênh, phương thức xác thực và nội dung đã hiển thị. |
| Phê duyệt | Người lập, người duyệt, số chữ ký, quyền/ủy quyền và thời điểm có hiệu lực. |
| Kiểm tra trùng | Kết quả so sánh mã, nội dung, thời gian, cảnh báo và quyết định xử lý. |
| Số dư/hạn mức | Số dư sổ/khả dụng trước và sau, khoản giữ, hạn mức đã dùng và kết quả kiểm tra từng lệnh. |
| Phí/tỷ giá | Biểu phí, số phí, tỷ giá, thời điểm chốt và cách thu. |
| Bút toán | Mã ghi nợ, ghi có/đối ứng, phí, khoản giữ, mã hoàn/đảo và liên kết lệnh gốc. |
| Trạng thái | Lịch sử trạng thái từng lệnh, thời điểm, phản hồi kênh và tuyến thanh toán. |
| Đối soát | Kết quả khớp từng mã, chênh lệch, người xử lý và thời điểm đóng ngoại lệ. |

Không chỉ lưu một cờ “trùng/không trùng”. Cần lưu căn cứ vì sao ngân hàng xác định cùng mã là retry hoặc hai mã riêng là hai chỉ thị độc lập. Khi khách hàng khiếu nại, ngân hàng phải dựng lại được mỗi lần xác nhận và biến động số dư.

## 18. Tiêu chí nghiệm thu nghiệp vụ

| Tình huống kiểm thử | Điều kiện và thao tác | Kết quả phải đạt |
|---|---|---|
| Hai khoản chi độc lập giống hệt dữ liệu | Khách hàng xác nhận riêng hai lệnh, mỗi lệnh có mã chỉ thị riêng; số dư đủ. | Chấp nhận cả hai; tạo hai giao dịch và hai bộ bút toán; ghi nợ tổng đúng hai lần. |
| Cùng lệnh được gửi lại | Cùng mã chỉ thị và cùng nội dung được gửi nhiều lần. | Trả trạng thái/mã giao dịch gốc; chỉ một lần giữ tiền, ghi nợ, ghi có và thu phí. |
| Retry sau khi giao dịch thành công | Lệnh gốc đã ghi sổ nhưng phản hồi bị mất. | Trả kết quả thành công của lệnh gốc; không phát sinh bút toán mới. |
| Retry khi lệnh còn đang xử lý | Cùng mã được gửi lại khi chưa có kết quả cuối. | Trả trạng thái đang xử lý; tiếp tục tra soát cùng mã; không gửi lệnh thanh toán mới. |
| Cùng mã, khác số tiền | Lần gửi sau đổi số tiền nhưng giữ mã cũ. | Báo xung đột nội dung; không ghi nợ theo dữ liệu mới. |
| Cùng mã, khác người nhận | Lần gửi sau đổi tài khoản/người thụ hưởng. | Từ chối/xử lý xung đột; giữ nguyên hồ sơ gốc. |
| Mã khác nhưng chỉ một lần xác nhận | Kênh tạo hai mã từ một thao tác gửi lại. | Không tự coi là hai ý định; đưa vào kiểm tra và không ghi nợ lần hai khi chưa đủ bằng chứng. |
| Mã khác và hai xác nhận riêng | Hai thao tác được khách hàng xác nhận độc lập. | Xử lý riêng từng lệnh nếu quyền, số dư và hạn mức hợp lệ. |
| Hai lệnh giống nhau trong file | Hai dòng có mã dòng và chứng từ riêng, file được phê duyệt. | Chấp nhận hai dòng; đối soát riêng từng dòng. |
| Một dòng file bị nhân đôi | Hai bản ghi cùng mã dòng/chỉ thị do lỗi tạo file. | Nhận diện gửi lặp; chỉ xử lý một lần. |
| File được gửi lại | Cùng mã file và cùng các dòng sau timeout. | Trả kết quả từng dòng của file gốc; không ghi nợ lại dòng đã thành công. |
| File mới có dữ liệu cũ | Mã file khác nhưng chứa lại các dòng đã xử lý. | Kiểm tra mã dòng/chứng từ và xác nhận; không mặc định là giao dịch mới hoặc retry chỉ theo mã file. |
| Hai lệnh độc lập, đủ số dư | Tổng tiền và phí nằm trong số dư khả dụng. | Cả hai có thể được chấp nhận; số dư giảm đúng tổng. |
| Hai lệnh độc lập, thiếu tổng tiền | Mỗi lệnh riêng đủ tiền khi nhìn số dư ban đầu nhưng tổng hai lệnh vượt số dư. | Áp dụng thứ tự/giữ tiền; không chấp nhận cả hai vượt khả năng chi trả. |
| Hai lệnh đồng thời | Hai chỉ thị riêng đến gần như cùng lúc. | Tính số dư/hạn mức nhất quán; không dùng trùng một phần tiền. |
| Một lệnh thành công, một lệnh thất bại | PAY-001 thành công, PAY-002 thiếu tiền hoặc bị từ chối. | Trạng thái và bút toán riêng; không gộp kết quả hai lệnh. |
| Phê duyệt doanh nghiệp | Hai lệnh cần chữ ký theo ma trận nhiều cấp. | Mỗi lệnh đủ phê duyệt hoặc được phê duyệt theo lô đúng thỏa thuận; không kế thừa sai chữ ký. |
| Gửi lại sau khi giữ tiền | Lệnh đã giữ tiền và được gửi lại cùng mã. | Không tạo khoản giữ thứ hai; số dư khả dụng không giảm thêm. |
| Hủy một trong hai lệnh | Hai lệnh độc lập đang chờ; khách hàng hủy PAY-002. | Chỉ hủy/giải phóng PAY-002; PAY-001 giữ nguyên trạng thái. |
| Đảo một lệnh đã ghi sổ | PAY-002 đã ghi nợ, có căn cứ hoàn/đảo. | Tạo bút toán liên kết PAY-002; không ảnh hưởng PAY-001. |
| Phí theo từng lệnh | Biểu phí tính 1.000 đồng mỗi giao dịch. | Hai lệnh độc lập thu hai lần; retry cùng lệnh không thu thêm. |
| Tỷ giá khác thời điểm | Hai lệnh độc lập cùng số tiền ngoại tệ được xác nhận ở hai thời điểm. | Lưu báo giá/chấp thuận riêng; retry cùng lệnh không tự tạo báo giá mới trái điều khoản. |
| Cảnh báo giao dịch tương đồng | Hai lệnh giống tài khoản, người nhận, số tiền và nội dung. | Cảnh báo theo chính sách nhưng không tự loại lệnh đã được xác nhận riêng. |
| Timeout sau ghi nợ | Kênh mất phản hồi sau khi đã ghi nợ. | Tra cứu mã gốc và bút toán; không ghi nợ lần hai. |
| Kết quả một phía chưa rõ | Có ghi nợ nguồn nhưng chưa có xác nhận tuyến/đích. | Chuyển tra soát; không tự tạo lệnh mới hoặc xóa bút toán gốc. |
| Tải cao | Nhiều lệnh giống nhau và retry đồng thời. | Không nhân đôi retry; không gộp lệnh độc lập; p95/p99 theo ngưỡng; số dư và hạn mức chính xác. |
| Đối soát cuối ngày | Có retry, hai lệnh độc lập, một lệnh hoàn và một lệnh chưa rõ. | Khớp từng mã chỉ thị với xác nhận, bút toán, phí, số dư và trạng thái cuối; chênh lệch có người xử lý. |

Nghiệm thu chỉ đạt khi ngân hàng chứng minh được hai khoản chi giống nhau có hai chỉ thị riêng, hai lần xác nhận/phê duyệt hợp lệ và hai bộ bút toán độc lập; đồng thời một chỉ thị gửi lại chỉ tạo tối đa một lần ghi nợ và một lần thanh toán. Số dư, hạn mức, phí, trạng thái và kết quả đối soát phải chính xác cho từng mã lệnh.
