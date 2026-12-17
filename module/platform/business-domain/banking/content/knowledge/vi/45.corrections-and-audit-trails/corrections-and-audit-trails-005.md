# Điều chỉnh từng phần và giới hạn số tiền còn có thể điều chỉnh

Một giao dịch đã ghi sổ có thể cần điều chỉnh một phần vì ngân hàng thu thừa, chuyển thiếu, phân bổ sai cấu phần, thu phí chưa đúng hoặc chỉ nhận được một phần tiền hoàn trả. Điều chỉnh từng phần cho phép sửa đúng phần giá trị có căn cứ trong khi giữ nguyên lịch sử giao dịch gốc. Tổng số tiền đã điều chỉnh và các yêu cầu đang chờ phải được kiểm soát để ngân hàng không hoàn vượt số tiền ban đầu, không ghi giảm hai lần và không làm mất dấu vết kế toán.

Mỗi điều chỉnh phải gắn với một giao dịch gốc và xác định rõ cấu phần được điều chỉnh. Với giao dịch gồm tiền gốc, phí, lãi và thuế, hạn mức điều chỉnh của từng cấu phần phải được theo dõi riêng. Một khoản phí đã thu 5.000 VND không thể được hoàn 7.000 VND chỉ vì tổng giao dịch gốc lớn hơn; một khoản trả nợ gồm 42 triệu gốc, 7 triệu lãi và 1 triệu phí cũng không thể được coi toàn bộ 50 triệu là tiền gốc có thể điều chỉnh.

Giới hạn còn có thể điều chỉnh phải tính đến các điều chỉnh đã ghi sổ và các yêu cầu đã giữ chỗ nhưng chưa có kết quả cuối. Nếu một yêu cầu bị timeout và trạng thái chưa rõ, phần giá trị đó phải tiếp tục được giữ trong hạn mức điều chỉnh cho đến khi tra soát xong. Retry cùng Adjustment ID là lần gửi lại của cùng yêu cầu; hai Adjustment ID riêng với hai căn cứ hợp lệ là hai yêu cầu độc lập, nhưng tổng giá trị vẫn không được vượt giới hạn của giao dịch gốc.

Bài này tập trung vào quy tắc điều chỉnh một phần, công thức giới hạn còn lại, kiểm soát đồng thời, trạng thái pending/UNKNOWN, bút toán theo từng cấu phần, quyền phê duyệt, xử lý ngoại tệ và truy vết. Các số tiền và tài khoản kế toán trong ví dụ là giả định; sơ đồ tài khoản và điều kiện hoàn tiền thực tế phải theo chính sách kế toán, hợp đồng và quy định áp dụng.

## 1. Phân biệt giao dịch gốc và giao dịch điều chỉnh

### 1.1. Giao dịch gốc

Giao dịch gốc là nghiệp vụ đã phát sinh và có hồ sơ nhận diện riêng, ví dụ:
- Lệnh chuyển tiền đã ghi Nợ tài khoản người chuyển.
- Khoản thu phí đã ghi sổ.
- Khoản thu nợ đã được phân bổ vào gốc, lãi và phí.
- Khoản trả lãi tiền gửi đã ghi Có tài khoản khách hàng.
- Giao dịch thẻ đã được ghi sổ.
- Giao dịch ngoại tệ đã được quy đổi và ghi nhận.

Giao dịch gốc có Transaction ID, Journal ID, số tiền, đồng tiền, tài khoản, ngày giao dịch, ngày ghi sổ, ngày giá trị, trạng thái và chứng từ. Một giao dịch có thể tạo nhiều Journal ID cho các tài khoản đối ứng hoặc các chặng thanh toán; các bút toán đó phải cùng truy ngược về Transaction ID gốc.

Chỉ điều chỉnh trên một giao dịch gốc đã được xác định. Nếu giao dịch đang PENDING hoặc UNKNOWN, phải tra cứu kết quả trước khi quyết định điều chỉnh. Không hoàn tiền chỉ vì giao diện chưa nhận được phản hồi.

### 1.2. Giao dịch điều chỉnh

Điều chỉnh là một nghiệp vụ mới, có mã riêng, tham chiếu giao dịch gốc và mô tả phần giá trị được thay đổi. Điều chỉnh không sửa trực tiếp số tiền hoặc bút toán gốc đã ghi sổ.

Một giao dịch điều chỉnh cần tối thiểu:
- Adjustment ID.
- Transaction ID gốc.
- Journal ID gốc hoặc danh sách Journal ID liên quan.
- Loại điều chỉnh và lý do.
- Số tiền, đồng tiền và cấu phần.
- Chứng từ/căn cứ.
- Tài khoản được ghi Nợ/Có.
- Ngày yêu cầu, ngày phê duyệt, ngày ghi sổ và ngày giá trị.
- Người lập, người duyệt và người thực hiện.
- Trạng thái và lịch sử thay đổi.
- Số tiền tối đa còn có thể điều chỉnh trước và sau yêu cầu.

Adjustment ID phân biệt từng yêu cầu điều chỉnh. Message ID hoặc attempt chỉ phân biệt từng lần gửi một yêu cầu. Không dùng Message ID mới làm căn cứ tạo một điều chỉnh tiền mới.

### 1.3. Điều chỉnh một phần và điều chỉnh toàn bộ

Giả sử giao dịch gốc đã ghi Nợ khách hàng 100.000.000 VND:
- Điều chỉnh 30.000.000 VND là điều chỉnh một phần.
- Điều chỉnh thêm 50.000.000 VND là điều chỉnh một phần tiếp theo nếu còn đủ hạn mức.
- Điều chỉnh phần còn lại 20.000.000 VND đưa tổng giá trị điều chỉnh lên 100.000.000 VND; khi đó giao dịch gốc đã được điều chỉnh toàn bộ theo cấu phần đang xét.
- Yêu cầu thêm 1 VND sau khi đã điều chỉnh đủ 100.000.000 VND phải bị từ chối hoặc đưa vào xử lý ngoại lệ có căn cứ riêng; không được tự tăng giới hạn.

Điều chỉnh một phần không làm giao dịch gốc biến mất. Hồ sơ gốc giữ số tiền và trạng thái lịch sử; hệ thống hiển thị tổng điều chỉnh lũy kế và số tiền còn có thể điều chỉnh.

### 1.4. Không nhầm điều chỉnh với hủy lệnh

Hủy lệnh trước khi ghi sổ có thể chỉ làm lệnh chuyển sang CANCELLED và giải phóng reservation. Nếu giao dịch đã ghi Nợ hoặc đã gửi mạng thanh toán, yêu cầu hủy phải được xử lý theo trạng thái thực tế:
- Chưa gửi đi: có thể hủy theo quyền và quy tắc sản phẩm.
- Đã gửi nhưng chưa quyết toán: có thể yêu cầu dừng/recall nếu kênh hỗ trợ.
- Đã quyết toán: cần hoàn trả hoặc reversal có căn cứ.
- Chưa rõ kết quả: giữ UNKNOWN và tra soát, không tạo bút toán hoàn giả định.

Điều chỉnh từng phần thường phát sinh sau khi giao dịch gốc đã ghi sổ. Vì vậy phải có bút toán điều chỉnh mới, tham chiếu giao dịch gốc.

## 2. Các loại điều chỉnh thường gặp

### 2.1. Hoàn trả một phần khoản chuyển tiền

Khách hàng đã bị ghi Nợ 100 triệu cho một lệnh chuyển. Ngân hàng nhận xác nhận chỉ 30 triệu bị trả lại hoặc có căn cứ hoàn một phần:
- Ghi nhận số tiền hoàn thực tế hoặc nghĩa vụ hoàn có căn cứ.
- Ghi Có lại tài khoản khách hàng tối đa 30 triệu.
- Liên kết khoản hoàn với giao dịch chuyển gốc.
- Giữ 70 triệu còn lại theo trạng thái giao dịch gốc.
- Cập nhật số tiền đã điều chỉnh và số tiền còn có thể điều chỉnh.

Nếu khoản chuyển gốc đã quyết toán, phải xác định nguồn tiền hoàn trả đã về hoặc khoản phải thu được ghi nhận theo chính sách. Không ghi Có khách hàng dựa trên một thông điệp chưa xác minh.

### 2.2. Hoàn phí một phần

Ngân hàng đã thu phí 5.000 VND, sau tra soát xác định chỉ 2.000 VND được hoàn:
- Số phí gốc: 5.000 VND.
- Đã hoàn: 2.000 VND.
- Còn có thể hoàn: 3.000 VND.
- Yêu cầu hoàn thêm 4.000 VND vượt giới hạn phí còn lại và phải bị từ chối hoặc điều chỉnh lại theo chứng từ.

Hạn mức hoàn phí dựa trên phí thực tế đã thu, không dựa trên tổng giá trị giao dịch chuyển tiền.

### 2.3. Điều chỉnh lãi tiền gửi

Ngân hàng ghi Có 1.200.000 VND tiền lãi, sau rà soát xác định 200.000 VND tính thừa:
- Điều chỉnh giảm 200.000 VND theo căn cứ và quyền thu hồi hợp lệ.
- Phần lãi 1.000.000 VND còn lại không bị ảnh hưởng.
- Lưu kỳ tính lãi, lãi suất, số ngày, cơ sở tính lãi và phép tính điều chỉnh.
- Nếu chỉ sửa ngày giá trị hoặc công thức, phải tính lại phần chênh lệch, không ghi đảo toàn bộ khoản lãi nếu không cần thiết.

### 2.4. Điều chỉnh khoản thu nợ

Một khoản thu nợ 50.000.000 VND được phân bổ:
- Gốc: 42.000.000 VND.
- Lãi: 7.000.000 VND.
- Phí: 1.000.000 VND.

Nếu xác định thu thừa 5.000.000 VND ở cấu phần gốc, chỉ được điều chỉnh tối đa phần gốc đã thu và còn đủ điều kiện điều chỉnh. Không tự coi 50 triệu là hạn mức hoàn gốc. Nếu sửa sai phân bổ từ gốc sang lãi, đó có thể là bút toán tái phân loại, không phải hoàn tiền cho khách hàng; hai nghiệp vụ có tác động khác nhau đến dư nợ và tiền gửi.

### 2.5. Điều chỉnh một phần giao dịch thẻ

Giao dịch thẻ có thể được hoàn một phần do trả lại một phần hàng hóa hoặc điều chỉnh một phần dịch vụ:
- Giao dịch gốc được giữ nguyên.
- Mỗi khoản refund có mã tham chiếu riêng.
- Tổng refund không vượt số tiền đủ điều kiện của giao dịch gốc.
- Phải đối chiếu authorization, clearing, merchant reference và khoản tiền quyết toán.
- Nếu giao dịch gốc có ngoại tệ, áp dụng quy tắc tỷ giá và ngày giá trị của mạng thẻ/issuer.

### 2.6. Sửa sai bút toán và hoàn tiền là hai mục đích khác nhau

Ví dụ ngân hàng ghi Nợ nhầm 10 triệu vào tài khoản A thay vì tài khoản B:
- Sửa sai tài khoản có thể cần đảo bút toán nhầm và ghi đúng tài khoản.
- Hoàn tiền cho A là một cách xử lý kết quả trên tài khoản khách hàng, nhưng phải xác định đồng thời nghĩa vụ ghi nhận ở tài khoản B.
- Không tạo một khoản refund độc lập rồi để nguyên sai lệch ở tài khoản B.
- Bút toán sửa phải liên kết cả giao dịch gốc và bút toán điều chỉnh.

Điều chỉnh để sửa phân loại kế toán không nhất thiết làm thay đổi tổng tiền của khách hàng. Điều chỉnh để hoàn tiền làm thay đổi số dư khách hàng và cần kiểm tra nguồn tiền, quyền và hạn mức.

## 3. Cấu phần và giới hạn điều chỉnh

### 3.1. Tách cấu phần giá trị

Giao dịch có thể gồm nhiều cấu phần:

| Cấu phần | Ví dụ | Giới hạn điều chỉnh |
|---|---|---|
| Tiền gốc/chính | Số tiền chuyển, gốc khoản vay, tiền mua hàng | Không vượt phần gốc đủ điều kiện |
| Phí | Phí chuyển tiền, phí quản lý, phí dịch vụ | Không vượt phí thực tế đã thu |
| Lãi | Lãi tiền gửi, lãi vay đã thu/trả | Không vượt phần lãi đã ghi nhận đủ điều kiện |
| Thuế | Thuế/phần thuế liên quan phí | Theo chứng từ và quy tắc thuế |
| Chênh lệch tỷ giá | Khoản điều chỉnh do quy đổi | Theo chính sách FX, không gộp tùy tiện vào gốc |
| Phí ngân hàng trung gian | Phí correspondent/clearing | Theo khoản thực tế và thỏa thuận phân bổ |

Mỗi cấu phần cần số tiền gốc, số tiền đã điều chỉnh, số tiền đang giữ cho yêu cầu pending và số tiền còn khả dụng. Không chỉ lưu một con số tổng nếu điều chỉnh có thể ảnh hưởng các tài khoản kế toán khác nhau.

### 3.2. Công thức giới hạn còn có thể điều chỉnh

Với một cấu phần cụ thể:

\[
\text{Còn có thể điều chỉnh}
=
\text{Giá trị gốc đủ điều kiện}
-
\text{Điều chỉnh ròng đã ghi sổ}
-
\text{Giá trị đang được giữ cho yêu cầu mở}
\]

Trong đó:
- Giá trị gốc đủ điều kiện là phần tiền được phép điều chỉnh theo hợp đồng/chính sách.
- Điều chỉnh ròng đã ghi sổ là tổng các điều chỉnh có hiệu lực làm giảm giá trị gốc, sau khi tính các bút toán đảo điều chỉnh đã hoàn tất và có căn cứ.
- Giá trị đang được giữ là tổng các yêu cầu đã reserve nhưng chưa kết thúc bằng POSTED, FAILED, REJECTED hoặc CANCELLED hợp lệ.

Yêu cầu UNKNOWN sau timeout vẫn được tính vào phần đang giữ cho đến khi tra soát được kết quả. Không giải phóng phần giữ chỉ vì hết thời gian chờ giao diện.

### 3.3. Ví dụ tính phần còn lại

Giao dịch gốc đủ điều kiện điều chỉnh 100.000.000 VND:
- Điều chỉnh ADJ-001 đã POSTED: 30.000.000 VND.
- Điều chỉnh ADJ-002 đang chờ xử lý và đã reserve: 20.000.000 VND.

\[
100.000.000 - 30.000.000 - 20.000.000
= 50.000.000\ \text{VND}
\]

Ngân hàng chỉ còn 50 triệu có thể cấp cho yêu cầu mới tại thời điểm này. Nếu ADJ-002 bị từ chối sau khi xác minh, reservation 20 triệu được giải phóng và phần còn có thể điều chỉnh tăng lên 70 triệu. Nếu ADJ-002 được POSTED, phần còn có thể điều chỉnh vẫn là 50 triệu vì khoản 20 triệu chuyển từ đang giữ sang đã điều chỉnh.

### 3.4. Tính giới hạn theo từng cấu phần

Giả sử giao dịch thanh toán có:
- Tiền hàng: 100.000.000 VND.
- Phí dịch vụ: 5.000 VND.
- Thuế trên phí: 500 VND.

Nếu đã hoàn 20 triệu tiền hàng và 2.000 VND phí:
- Còn điều chỉnh tiền hàng: 80.000.000 VND.
- Còn điều chỉnh phí: 3.000 VND.
- Còn điều chỉnh thuế: tối đa 500 VND, nhưng phải theo điều kiện điều chỉnh thuế.
- Không được lấy phần tiền hàng chưa hoàn để bù vào yêu cầu hoàn phí vượt 3.000 VND.

### 3.5. Phân biệt số tiền yêu cầu, số tiền được duyệt và số tiền đã ghi sổ

Ba số tiền có thể khác nhau:
- **Requested Amount:** số tiền người lập yêu cầu.
- **Approved Amount:** số tiền người có quyền chấp thuận.
- **Posted Amount:** số tiền thực tế đã ghi sổ.

Chỉ số tiền POSTED mới được cộng vào điều chỉnh ròng đã ghi sổ. Số tiền được duyệt nhưng chưa thực hiện phải tiếp tục giữ chỗ. Nếu thực hiện một phần, phần đã ghi sổ được tính vào điều chỉnh ròng; phần chưa thực hiện phải được giữ hoặc giải phóng theo trạng thái cụ thể.

Không tự động cắt yêu cầu vượt giới hạn xuống phần còn lại nếu khách hàng/người duyệt chưa xác nhận số tiền mới. Hệ thống có thể đề xuất mức tối đa còn lại, nhưng phải ghi nhận người có quyền chấp thuận.

## 4. Vòng đời yêu cầu điều chỉnh

### 4.1. Trạng thái đề xuất

| Trạng thái | Ý nghĩa | Ảnh hưởng đến giới hạn |
|---|---|---|
| DRAFT | Mới lập, chưa gửi | Chưa giữ giới hạn |
| SUBMITTED | Đã gửi kiểm tra | Theo chính sách, có thể chưa giữ hoặc đã giữ |
| VALIDATING | Đang kiểm tra giao dịch gốc, cấu phần và số tiền | Chưa được ghi sổ |
| RESERVED | Đã giữ phần giá trị có thể điều chỉnh | Trừ khỏi phần còn có thể cấp |
| PENDING_APPROVAL | Chờ người có quyền duyệt | Giữ phần giá trị đã reserve |
| APPROVED | Đã duyệt, chờ ghi sổ/thực hiện | Tiếp tục giữ phần giá trị |
| POSTING | Đang tạo bút toán | Giữ cho đến khi có kết quả ghi sổ xác định |
| POSTED | Đã ghi sổ thành công | Chuyển phần giữ sang điều chỉnh ròng |
| PARTIALLY_POSTED | Chỉ một phần yêu cầu được ghi sổ | Phần đã post tính vào điều chỉnh ròng; phần còn lại giữ hoặc giải phóng theo quyết định |
| FAILED | Thực hiện thất bại đã xác minh | Giải phóng phần giữ |
| REJECTED | Bị từ chối | Giải phóng phần giữ |
| CANCELLED | Được hủy hợp lệ trước khi ghi sổ | Giải phóng phần giữ |
| UNKNOWN | Chưa xác định kết quả gửi/ghi sổ | Tiếp tục giữ giới hạn đến khi tra soát |
| PARTIALLY_REVERSED | Một phần điều chỉnh đã được đảo bằng bút toán có hiệu lực | Chỉ phần đảo đã POSTED và đủ căn cứ được trừ khỏi điều chỉnh ròng |
| REVERSED | Điều chỉnh đã được đảo bằng bút toán bù trừ có căn cứ | Cập nhật điều chỉnh ròng theo kết quả đảo, giữ nguyên lịch sử |

Tên trạng thái có thể khác theo hệ thống, nhưng phải phân biệt rõ yêu cầu chưa ghi sổ, đã ghi sổ, đang chờ kết quả và đã bị đảo.

### 4.2. Điều kiện trước khi cho phép điều chỉnh

Hệ thống phải xác nhận:
1. Transaction ID gốc tồn tại.
2. Giao dịch gốc có trạng thái đủ điều kiện, thường là POSTED hoặc trạng thái được chính sách cho phép.
3. Tài khoản, đồng tiền, số tiền và cấu phần khớp hồ sơ gốc.
4. Mọi yêu cầu UNKNOWN đã được tính vào phần đang giữ; nếu số tiền đang giữ hoặc kết quả ghi sổ chưa xác định được thì khóa yêu cầu mới trên phần giới hạn liên quan cho đến khi tra soát xong.
5. Tổng điều chỉnh ròng và phần đang giữ không vượt giá trị đủ điều kiện.
6. Lý do và chứng từ phù hợp loại điều chỉnh.
7. Người lập có quyền tạo yêu cầu.
8. Người duyệt đáp ứng ma trận phê duyệt.
9. Tình trạng settlement/nguồn tiền cho phép thực hiện hoàn trả.
10. Ngày ghi sổ và ngày giá trị được xác định.

Nếu giao dịch gốc đang UNKNOWN, phải tra soát giao dịch gốc trước. Nếu giao dịch gốc chưa ghi Nợ/Ghi Có, xem xét hủy lệnh theo vòng đời lệnh thay vì tạo điều chỉnh sau ghi sổ.

### 4.3. Giữ giới hạn tại thời điểm nào

Chính sách phải xác định mốc tạo reservation. Có thể giữ khi:
- Yêu cầu được gửi hợp lệ.
- Yêu cầu vượt qua kiểm tra sơ bộ.
- Yêu cầu được phê duyệt.
- Yêu cầu chuyển sang POSTING.

Với yêu cầu có rủi ro hai người gửi đồng thời, phải giữ giới hạn trước khi cho phép cả hai yêu cầu tiếp tục đến bước ghi sổ. Nếu chờ đến khi post mới kiểm tra, hai yêu cầu có thể cùng đọc một số dư giới hạn cũ và cùng vượt mức.

Một yêu cầu DRAFT chưa gửi không cần giữ giới hạn. Khi gửi, hệ thống kiểm tra lại giá trị còn lại theo trạng thái mới nhất.

### 4.4. Hủy yêu cầu điều chỉnh

Nếu yêu cầu chưa ghi sổ:
- Xác minh quyền hủy.
- Chuyển trạng thái CANCELLED.
- Giải phóng reservation đúng một lần.
- Lưu người hủy, thời điểm và lý do.
- Không tạo bút toán tiền gửi nếu chưa có bút toán gốc của điều chỉnh.

Nếu yêu cầu đã POSTED, không thể đổi trạng thái thành CANCELLED để xóa tác động. Muốn sửa phải tạo yêu cầu đảo/điều chỉnh mới, tham chiếu Adjustment ID và Journal ID đã ghi sổ.

### 4.5. Một phần yêu cầu được ghi sổ

Nếu yêu cầu 30 triệu nhưng chỉ có 20 triệu được xác nhận/ghi sổ:
- 20 triệu chuyển sang POSTED.
- 10 triệu còn lại phải có trạng thái rõ: giữ chờ, hủy, từ chối hoặc tiếp tục xử lý.
- Không coi toàn bộ 30 triệu đã hoàn tất.
- Không giải phóng 10 triệu khi trạng thái thực hiện vẫn UNKNOWN.
- Số điều chỉnh ròng tăng 20 triệu; phần giữ còn lại phụ thuộc trạng thái 10 triệu.

## 5. Bút toán điều chỉnh từng phần

### 5.1. Nguyên tắc chung

Bút toán điều chỉnh phải:
- Có Journal ID riêng.
- Tham chiếu Transaction ID và Journal ID gốc.
- Ghi đúng số tiền được duyệt và thực tế thực hiện.
- Ghi đúng đồng tiền và tài khoản.
- Cân bằng Nợ/Có.
- Không xóa hoặc sửa bút toán gốc.
- Có ngày ghi sổ, ngày giá trị và mã lý do.
- Có người lập, người duyệt và người thực hiện.

Tài khoản đối ứng phụ thuộc bản chất điều chỉnh và tình trạng settlement. Không dùng một tài khoản clearing chung cho mọi trường hợp.

### 5.2. Hoàn một phần chuyển tiền khi khoản phải trả clearing còn mở

Giao dịch gốc 100.000.000 VND đã ghi Nợ tài khoản khách hàng và ghi Có khoản phải trả thanh toán. Sau đó ngân hàng có căn cứ hủy/hoàn 30.000.000 VND trước khi khoản clearing được quyết toán.

Bút toán khái niệm:

| Tài khoản ngân hàng | Nợ | Có |
|---|---:|---:|
| Phải trả thanh toán/clearing | 30.000.000 | |
| Tiền gửi phải trả khách hàng | | 30.000.000 |

Tác động:
- Số dư tiền gửi khách hàng tăng lại 30 triệu.
- Khoản phải trả clearing giảm 30 triệu.
- 70 triệu còn lại vẫn thuộc giao dịch gốc.
- Điều chỉnh ròng theo cấu phần tiền chuyển tăng 30 triệu.
- Giới hạn còn có thể điều chỉnh giảm 30 triệu.

Chỉ áp dụng khi khoản phải trả clearing thực sự còn mở và ngân hàng có căn cứ dừng/hoàn phần tiền đó.

### 5.3. Hoàn một phần sau khi đã quyết toán

Nếu 100 triệu đã quyết toán ra ngoài và ngân hàng nhận lại 30 triệu:
- Xác minh tiền hoàn đã về Nostro/clearing hoặc có căn cứ ghi nhận khoản phải thu theo chính sách.
- Ghi nhận tiền về và ghi Có tài khoản khách hàng theo quy trình.
- Liên kết khoản tiền về với giao dịch gốc và tham chiếu trả lại.
- Không dùng bút toán đảo giả định khi tiền chưa về.

Bút toán khái niệm khi đã nhận tiền hoàn:

| Tài khoản ngân hàng | Nợ | Có |
|---|---:|---:|
| Nostro/tiền thanh toán nhận về | 30.000.000 | |
| Tiền gửi phải trả khách hàng | | 30.000.000 |

Nếu ngân hàng có nghĩa vụ hoàn trước khi tiền về, việc ghi nhận khoản phải thu và ghi Có khách hàng phải theo chính sách được phê duyệt; không mặc định ghi như trên khi chưa có căn cứ.

### 5.4. Hoàn phí một phần

Ngân hàng đã thu phí 5.000 VND và duyệt hoàn 2.000 VND:

| Tài khoản ngân hàng | Nợ | Có |
|---|---:|---:|
| Giảm thu nhập phí/chi phí hoàn phí theo chính sách | 2.000 | |
| Tiền gửi phải trả khách hàng | | 2.000 |

Nếu phí đã được ghi nhận phải thu thay vì thu ngay, bút toán hoàn/điều chỉnh có thể ghi giảm khoản phải thu. Phải xác định đúng tài khoản đã dùng khi ghi nhận phí gốc.

### 5.5. Điều chỉnh lãi tiền gửi

Ngân hàng đã trả thừa 200.000 VND lãi tiền gửi và có căn cứ thu hồi:
- Xác định kỳ tính lãi và khoản đã trả.
- Xác định quyền thu hồi theo hợp đồng/quy định.
- Nếu khách hàng hoàn trả tiền, ghi nhận khoản tiền thu và giảm khoản phải thu/điều chỉnh chi phí lãi theo chính sách.
- Nếu chỉ sửa sai phân bổ giữa các kỳ, tạo bút toán điều chỉnh lãi, không thu hồi tiền nếu khách hàng thực nhận không thay đổi.

Không tự ghi Nợ tài khoản khách hàng nếu chưa có quyền trích nợ hoặc sự đồng ý/căn cứ hợp lệ.

### 5.6. Điều chỉnh thu nợ theo cấu phần

Khoản thu nợ gốc 42 triệu, lãi 7 triệu và phí 1 triệu. Nếu cần hoàn 5 triệu gốc cho khách hàng do thu thừa và có căn cứ:
- Giảm khoản gốc đã thu 5 triệu.
- Khôi phục dư nợ gốc theo quy tắc khoản vay.
- Ghi Có tiền gửi khách hàng hoặc tài khoản hoàn trả.
- Giữ nguyên phần lãi 7 triệu và phí 1 triệu nếu không bị điều chỉnh.

Bút toán khái niệm khi hoàn 5 triệu gốc:

| Tài khoản ngân hàng | Nợ | Có |
|---|---:|---:|
| Cho vay khách hàng - dư nợ gốc | 5.000.000 | |
| Tiền gửi phải trả khách hàng | | 5.000.000 |

Dư nợ gốc tăng lại 5 triệu theo hồ sơ khoản vay. Hạn mức quay vòng chỉ được khôi phục theo điều kiện hợp đồng; không tự khôi phục cho khoản vay từng lần.

### 5.7. Điều chỉnh phân bổ nhưng không hoàn tiền

Nếu 5 triệu bị phân bổ nhầm từ gốc sang lãi nhưng tổng số tiền khách hàng đã trả là đúng:
- Không ghi Có thêm 5 triệu vào tiền gửi khách hàng.
- Đảo/reclassify phần ghi nhận sai giữa khoản vay gốc và tài khoản lãi phải thu/thu nhập lãi theo quy tắc.
- Cập nhật dư nợ gốc và lãi còn phải thu.
- Giữ nguyên tổng tiền thu và số dư tiền gửi đã ghi Nợ.
- Lưu lý do điều chỉnh phân bổ.

Đây là điều chỉnh cấu phần khoản vay, không phải refund 5 triệu.

## 6. Ví dụ tính giới hạn lũy kế

### 6.1. Dữ kiện

Giao dịch TX-900 đã ghi Nợ khách hàng 100.000.000 VND. Có đủ căn cứ cho phép hoàn tiền theo từng phần.

| Thành phần | Giá trị |
|---|---:|
| Giá trị gốc đủ điều kiện điều chỉnh | 100.000.000 |
| ADJ-001 đã POSTED | 30.000.000 |
| ADJ-002 đã POSTED | 20.000.000 |
| ADJ-003 đang RESERVED | 15.000.000 |
| ADJ-004 bị REJECTED | 5.000.000 |

ADJ-004 bị từ chối và đã giải phóng reservation nên không tính vào điều chỉnh ròng hoặc phần đang giữ.

### 6.2. Tính phần còn có thể điều chỉnh

\[
100.000.000 - 30.000.000 - 20.000.000 - 15.000.000
= 35.000.000\ \text{VND}
\]

Số tiền còn có thể cấp cho yêu cầu mới là 35 triệu.

Nếu ADJ-003 được POSTED, số điều chỉnh ròng tăng từ 50 lên 65 triệu và phần đang giữ giảm từ 15 triệu về 0. Phần còn lại vẫn là 35 triệu.

Nếu ADJ-003 bị từ chối, phần đang giữ 15 triệu được giải phóng. Phần còn có thể điều chỉnh tăng lên 50 triệu.

### 6.3. Yêu cầu vượt giới hạn

Người lập gửi ADJ-005 yêu cầu 40 triệu trong khi còn 35 triệu:
- Hệ thống phải báo giới hạn hiện tại là 35 triệu.
- Không tự ghi sổ 40 triệu.
- Có thể từ chối toàn bộ hoặc cho phép người lập sửa yêu cầu thành 35 triệu và gửi lại.
- Nếu chỉ chấp nhận một phần, phải có xác nhận rõ của người có quyền và tạo hồ sơ ghi nhận requested amount 40 triệu, approved amount 35 triệu, posted amount tối đa 35 triệu.
- Không âm thầm thay đổi số tiền đã được khách hàng hoặc người duyệt xác nhận.

### 6.4. Đã điều chỉnh đủ

Sau khi ADJ-005 được điều chỉnh lại và POSTED 35 triệu:
- Điều chỉnh ròng lũy kế: 30 + 20 + 15 + 35 = 100 triệu nếu ADJ-003 cũng POSTED.
- Phần còn có thể điều chỉnh: 0.
- Trạng thái tổng hợp giao dịch gốc theo cấu phần: FULLY_ADJUSTED.
- Yêu cầu tiếp theo phải bị từ chối do hết giới hạn, trừ khi một bút toán đảo điều chỉnh đã được ghi sổ hợp lệ và thực sự khôi phục phần giá trị được phép điều chỉnh.

### 6.5. Bảng theo dõi lũy kế

| Thời điểm | Điều chỉnh đã POSTED | Đang RESERVED | Đã REJECTED/CANCELLED | Còn có thể điều chỉnh |
|---|---:|---:|---:|---:|
| Ban đầu | 0 | 0 | 0 | 100.000.000 |
| Sau ADJ-001 | 30.000.000 | 0 | 0 | 70.000.000 |
| Sau ADJ-002 | 50.000.000 | 0 | 0 | 50.000.000 |
| ADJ-003 được giữ | 50.000.000 | 15.000.000 | 0 | 35.000.000 |
| ADJ-004 bị từ chối | 50.000.000 | 15.000.000 | 5.000.000 | 35.000.000 |
| ADJ-003 POSTED | 65.000.000 | 0 | 5.000.000 | 35.000.000 |
| ADJ-005 POSTED 35 triệu | 100.000.000 | 0 | 5.000.000 | 0 |

ADJ-004 không làm giảm phần còn có thể điều chỉnh vì yêu cầu đã bị từ chối và reservation được giải phóng. Lịch sử từ chối vẫn phải được lưu.

## 7. Kiểm soát hai yêu cầu đồng thời

### 7.1. Rủi ro vượt giới hạn

Giao dịch gốc có 100 triệu còn có thể điều chỉnh. Hai yêu cầu độc lập đến gần như đồng thời:
- ADJ-A yêu cầu 70 triệu.
- ADJ-B yêu cầu 50 triệu.

Nếu cả hai chỉ đọc cùng số dư giới hạn 100 triệu rồi đều được duyệt, tổng 120 triệu sẽ vượt giá trị gốc. Kiểm tra riêng từng yêu cầu là chưa đủ; phải kiểm tra tổng giá trị đã POSTED cộng phần đang RESERVED.

### 7.2. Quy tắc giữ chỗ nguyên tử

Khi ADJ-A được giữ 70 triệu:
- Phần còn có thể giữ cho yêu cầu khác giảm từ 100 xuống 30 triệu.
- ADJ-B yêu cầu 50 triệu phải bị từ chối, chờ hoặc đề xuất sửa thành 30 triệu.
- Không được để hai yêu cầu cùng giữ 70 và 50 triệu.
- Việc giữ chỗ phải được thực hiện như một quyết định nguyên tử trên cùng giao dịch gốc/cấu phần.

Hệ thống cần kiểm tra và cập nhật phiên bản giới hạn trong cùng một thao tác nghiệp vụ. Nếu hai yêu cầu cùng đọc một phiên bản, chỉ một yêu cầu được phép giữ thành công; yêu cầu còn lại phải đọc lại phần còn lại mới nhất.

### 7.3. Nhiều cấu phần cùng lúc

Nếu giao dịch gốc có:
- Gốc 100 triệu.
- Phí 5.000 VND.

Hai yêu cầu có thể cùng điều chỉnh gốc và phí. Hệ thống phải kiểm soát giới hạn theo từng cấu phần, đồng thời kiểm tra tổng số tiền và tổng bút toán. Không được để yêu cầu này tiêu thụ phần phí mà yêu cầu kia đã reserve.

### 7.4. Hủy reservation khi phê duyệt bị từ chối

Nếu ADJ-A được giữ 70 triệu nhưng người duyệt từ chối:
- Chuyển ADJ-A sang REJECTED.
- Giải phóng 70 triệu đúng một lần.
- Phần còn có thể điều chỉnh trở lại 100 triệu nếu chưa có điều chỉnh nào khác.
- Lưu người duyệt, thời điểm và lý do.
- Không tạo bút toán tiền gửi.

### 7.5. Timeout trong lúc giữ chỗ hoặc ghi sổ

Nếu yêu cầu ADJ-A timeout sau khi gửi lệnh ghi sổ:
- Tra cứu Adjustment ID.
- Tra cứu Journal ID và trạng thái ghi sổ.
- Kiểm tra số dư tài khoản và tài khoản đối ứng.
- Giữ phần 70 triệu ở trạng thái UNKNOWN/reserved cho đến khi xác định.
- Không gửi một Adjustment ID mới để thay thế.
- Nếu đã POSTED, cập nhật kết quả gốc và chuyển reservation thành adjusted.
- Nếu thất bại xác định, giải phóng reservation.
- Nếu vẫn chưa rõ, giữ UNKNOWN và chuyển tra soát.

Không giải phóng reservation chỉ vì người dùng không nhận được thông báo phản hồi.

## 8. Retry và nhiều điều chỉnh hợp lệ

### 8.1. Retry cùng Adjustment ID

ADJ-100 yêu cầu hoàn 10 triệu. Gửi đến hệ thống ghi sổ nhưng phản hồi timeout. Người dùng gửi lại cùng ADJ-100 với Message ID mới:
- Đây là retry cùng yêu cầu.
- Hệ thống tra cứu ADJ-100.
- Nếu đã POSTED, trả kết quả và Journal ID cũ.
- Nếu đang UNKNOWN, giữ nguyên reservation và tiếp tục tra soát.
- Nếu FAILED xác định, chỉ cho phép tạo yêu cầu mới sau khi lỗi đã được xử lý theo quy trình.
- Không tạo thêm bút toán hoàn 10 triệu.

### 8.2. Hai Adjustment ID độc lập

Giao dịch gốc đủ điều kiện hoàn 100 triệu. Người dùng lập:
- ADJ-201 hoàn 20 triệu.
- ADJ-202 hoàn 15 triệu.

Hai yêu cầu có chứng từ và phê duyệt riêng. Nếu cả hai được POSTED:
- Điều chỉnh lũy kế tăng 35 triệu.
- Phần còn có thể điều chỉnh còn 65 triệu.
- Mỗi yêu cầu có Journal ID riêng.
- Không gộp hai yêu cầu chỉ vì cùng Transaction ID gốc.
- Không bỏ sót ADJ-202 vì dữ liệu người hưởng/số tiền tương tự ADJ-201.

### 8.3. Cùng Adjustment ID nhưng dữ liệu khác

Nếu ADJ-201 đã được gửi với số tiền 20 triệu nhưng attempt tiếp theo cùng ID gửi 25 triệu:
- Phát hiện xung đột nội dung.
- Không ghi đè yêu cầu gốc.
- Không dùng 25 triệu làm giá trị mới.
- Đưa vào lỗi/tra soát và yêu cầu tạo Adjustment ID mới nếu đây thực sự là yêu cầu khác.
- Giữ lại toàn bộ payload/attempt theo chính sách kiểm toán.

### 8.4. Nhiều điều chỉnh độc lập nhưng cùng mục đích

Hai yêu cầu khác Adjustment ID vẫn có thể là cùng một nghĩa vụ hoàn tiền nếu người lập tạo trùng hồ sơ. Hệ thống cần cảnh báo dựa trên tham chiếu chứng từ, lý do, đối tượng và số tiền, nhưng không được tự loại bỏ hai yêu cầu hợp lệ chỉ vì thông tin giống nhau.

Quyết định gộp, hủy hoặc tiếp tục phải có người có quyền và dấu vết. Giới hạn giao dịch gốc vẫn là kiểm soát cuối cùng.

## 9. Đảo một điều chỉnh đã ghi sổ

### 9.1. Không xóa điều chỉnh đã POSTED

Nếu ADJ-001 đã ghi Có khách hàng 30 triệu nhưng sau đó phát hiện ghi sai:
- Giữ ADJ-001 và Journal ID của nó.
- Tạo Adjustment Reversal ID mới.
- Tham chiếu ADJ-001 và Journal ID gốc.
- Nêu lý do, chứng từ và người phê duyệt.
- Ghi bút toán bù trừ nếu có căn cứ và quyền thu hồi.
- Cập nhật điều chỉnh ròng và phần còn có thể điều chỉnh sau khi reversal có hiệu lực.

Không chuyển ADJ-001 về DRAFT hoặc xóa lịch sử để tạo cảm giác chưa từng xảy ra.

### 9.2. Khi nào phần giới hạn được khôi phục

Phần giới hạn chỉ được khôi phục sau khi bút toán đảo điều chỉnh đã POSTED và tác động tiền thực tế được xử lý hợp lệ. Việc chỉ tạo yêu cầu đảo hoặc mới được duyệt chưa khôi phục giới hạn.

Ví dụ:
- Giao dịch gốc: 100 triệu.
- ADJ-001 hoàn 30 triệu đã POSTED.
- Sau đó có bút toán đảo ADJ-001 là 30 triệu đã POSTED và thu hồi/ghi nhận lại khoản tiền theo căn cứ.

Khi đó điều chỉnh ròng theo giá trị gốc có thể trở về 0 và phần giới hạn có thể điều chỉnh lại tối đa 100 triệu, nếu chính sách cho phép. Lịch sử vẫn cho thấy đã có một lần hoàn và một lần đảo.

Nếu ngân hàng không thể thu hồi khoản đã hoàn, không được tự coi giới hạn đã phục hồi chỉ để cho phép hoàn thêm. Phải xử lý khoản phải thu/rủi ro và giới hạn theo quyết định có thẩm quyền.

### 9.3. Đảo một phần điều chỉnh

ADJ-001 hoàn 30 triệu; bút toán đảo chỉ 10 triệu:
- 20 triệu vẫn là điều chỉnh ròng đã có hiệu lực.
- Chỉ 10 triệu được khôi phục vào phần giới hạn nếu việc đảo đã POSTED và đủ căn cứ.
- Phần còn có thể điều chỉnh được tính lại theo công thức.
- Không đánh dấu toàn bộ ADJ-001 là REVERSED nếu chỉ đảo một phần.

### 9.4. Đảo điều chỉnh không giống hoàn trả giao dịch gốc

Đảo ADJ-001 là bù trừ một điều chỉnh đã phát sinh. Hoàn trả giao dịch gốc là một điều chỉnh khác đối với giá trị gốc. Hai nghiệp vụ phải có quan hệ tham chiếu khác nhau để không tính nhầm giới hạn hoặc ghi nhận hai lần.

## 10. Tác động đến số dư và hạn mức

### 10.1. Số dư sổ cái

Khi điều chỉnh được POSTED, số dư sổ cái thay đổi theo tài khoản bị ghi Nợ/Có. Yêu cầu DRAFT, SUBMITTED hoặc PENDING_APPROVAL không tự làm thay đổi số dư sổ cái.

Nếu chính sách giữ chỗ cho khoản hoàn, số dư khả dụng hoặc hạn mức có thể thay đổi trước khi ghi sổ. Cần thể hiện riêng:
- Số dư sổ cái.
- Số dư khả dụng.
- Số tiền điều chỉnh đang reserve.
- Số tiền điều chỉnh đã POSTED.
- Số tiền đang UNKNOWN.

### 10.2. Số dư khả dụng của khách hàng

Nếu ngân hàng hoàn 20 triệu vào tài khoản thanh toán:
- Khi bút toán ghi Có có hiệu lực, số dư sổ cái tăng 20 triệu.
- Số dư khả dụng tăng theo điều kiện tài khoản.
- Nếu tài khoản bị phong tỏa, số tiền Có có thể vẫn bị hạn chế sử dụng.
- Không cộng khoản hoàn đang UNKNOWN vào khả dụng.
- Không cộng reservation của khoản hoàn như tiền đã nhận.

Nếu ngân hàng đang thu hồi một khoản đã hoàn, chỉ ghi Nợ khách hàng khi có quyền và căn cứ hợp lệ.

### 10.3. Hạn mức giao dịch và hạn mức điều chỉnh

Hạn mức điều chỉnh là giới hạn trên giao dịch gốc. Hạn mức giao dịch/ngày của người lập hoặc người duyệt là một kiểm soát riêng. Một yêu cầu có thể:
- Còn trong giới hạn điều chỉnh của giao dịch gốc.
- Nhưng vượt hạn mức phê duyệt của người duyệt.
- Hoặc vượt hạn mức giao dịch/ngày của kênh.
- Hoặc bị chặn do tài khoản không đủ điều kiện ghi Có/ghi Nợ.

Phải kiểm tra tất cả giới hạn liên quan. Không dùng giới hạn điều chỉnh của giao dịch gốc thay cho quyền phê duyệt.

### 10.4. Hạn mức khoản vay

Nếu điều chỉnh một phần khoản thu nợ gốc, dư nợ khoản vay có thể tăng lại phần được hoàn. Hạn mức quay vòng có thể được khôi phục theo hợp đồng; khoản vay từng lần không tự khôi phục hạn mức. Nếu chỉ tái phân bổ gốc/lãi, tổng tiền đã thu không đổi và hạn mức tín dụng không nhất thiết thay đổi.

### 10.5. Hạn mức theo đồng tiền

Với giao dịch ngoại tệ, phần điều chỉnh tối đa phải được kiểm soát bằng đồng tiền giao dịch gốc. Nếu giao dịch gốc 1.000 USD, phần refund USD không vượt 1.000 USD theo cấu phần được phép, dù số VND quy đổi có thay đổi do tỷ giá.

Phải lưu:
- Số tiền gốc theo đồng tiền giao dịch.
- Số tiền điều chỉnh theo đồng tiền giao dịch.
- Tỷ giá gốc và tỷ giá hoàn/điều chỉnh.
- Số tiền hạch toán theo đồng tiền kế toán.
- Phí và chênh lệch tỷ giá.
- Ngày giá trị của khoản hoàn.

Không cộng USD và VND để so với một giới hạn số học duy nhất.

## 11. Quyền phê duyệt và kiểm soát

### 11.1. Maker-checker

Người lập yêu cầu điều chỉnh không nên tự phê duyệt yêu cầu do chính mình tạo nếu chính sách yêu cầu maker-checker. Người duyệt phải kiểm tra:
- Transaction ID và Journal ID gốc.
- Lý do và chứng từ.
- Cấu phần và số tiền còn có thể điều chỉnh.
- Tổng điều chỉnh lũy kế.
- Reservation đang hoạt động.
- Tình trạng settlement.
- Tài khoản nhận tiền.
- Ảnh hưởng đến số dư, hạn mức và khoản vay.
- Mức phê duyệt theo số tiền và loại điều chỉnh.

### 11.2. Ma trận phê duyệt

Ma trận có thể phân theo:
- Loại điều chỉnh: tiền gốc, phí, lãi, thuế, FX.
- Số tiền và đồng tiền.
- Số tiền lũy kế đã điều chỉnh.
- Khách hàng cá nhân/doanh nghiệp.
- Kênh và đơn vị thực hiện.
- Trạng thái settlement.
- Tài khoản nguồn/đích.
- Rủi ro hoặc lý do điều chỉnh.
- Điều chỉnh vượt ngưỡng thông thường.

Ngưỡng phải được cấu hình và có ngày hiệu lực. Không suy ra quyền duyệt chỉ từ chức danh hoặc hạn mức giao dịch ban đầu.

### 11.3. Quyền hủy và quyền đảo

Quyền hủy một yêu cầu chưa POSTED khác với quyền đảo một điều chỉnh đã POSTED. Quyền đảo có thể cần cấp cao hơn vì tác động đến số dư đã thay đổi. Mọi thao tác phải lưu người thực hiện, lý do, thời điểm và tham chiếu.

### 11.4. Ủy quyền

Nếu người duyệt được ủy quyền:
- Kiểm tra phạm vi loại giao dịch.
- Kiểm tra số tiền tối đa được ủy quyền.
- Kiểm tra thời hạn.
- Kiểm tra người ủy quyền có quyền giao quyền.
- Lưu danh tính người duyệt thực tế và căn cứ ủy quyền.
- Không để người lập tự dùng tài khoản người khác để duyệt.

## 12. Ngoại lệ và cách xử lý

| Tình huống | Rủi ro | Cách xử lý |
|---|---|---|
| Yêu cầu điều chỉnh vượt số tiền gốc | Hoàn vượt | Tính lại giới hạn theo cấu phần và từ chối phần vượt |
| Nhiều điều chỉnh đã POSTED cộng dồn vượt gốc | Sai số dư, thất thoát | Chặn bằng kiểm tra lũy kế và điều tra bút toán |
| Hai yêu cầu cùng giữ một phần giới hạn | Vượt giới hạn khi cùng post | Reservation nguyên tử theo giao dịch gốc/cấu phần |
| Yêu cầu UNKNOWN sau timeout | Có thể ghi trùng | Giữ giới hạn và tra cứu Adjustment ID/Journal ID |
| Retry cùng Adjustment ID | Tạo bút toán lặp | Trả kết quả yêu cầu gốc |
| Hai Adjustment ID độc lập | Có thể gộp nhầm | Xử lý riêng nhưng dùng chung giới hạn gốc |
| Cùng ID nhưng số tiền thay đổi | Ghi đè yêu cầu gốc | Báo xung đột payload, không ghi đè |
| Phí hoàn vượt phí đã thu | Hoàn sai cấu phần | Áp giới hạn riêng của phí |
| Thu nợ gồm gốc/lãi/phí | Hoàn sai dư nợ | Theo dõi giới hạn từng cấu phần và bút toán đối ứng |
| Điều chỉnh phân bổ khoản vay | Làm sai tổng tiền khách trả | Tái phân loại, không tạo refund nếu không hoàn tiền |
| Giao dịch gốc chưa POSTED | Điều chỉnh sai vòng đời | Xử lý hủy/điều chỉnh lệnh gốc theo trạng thái |
| Giao dịch gốc UNKNOWN | Hoàn tiền không có căn cứ | Tra soát giao dịch gốc trước |
| Giao dịch gốc đã settlement nhưng tiền chưa về | Ghi Có trước nguồn tiền | Chờ xác nhận hoặc xử lý khoản phải thu theo chính sách |
| Khách hàng bị phong tỏa | Hoàn tiền không khả dụng | Ghi Có theo quy tắc và giữ hạn chế hợp lệ |
| Yêu cầu bị từ chối | Reservation bị treo | Giải phóng đúng một lần và lưu lý do |
| Yêu cầu bị hủy sau POSTED | Xóa lịch sử | Tạo bút toán đảo mới có phê duyệt |
| Đảo một phần điều chỉnh | Khôi phục giới hạn sai | Chỉ khôi phục phần đảo đã POSTED và đủ căn cứ |
| Điều chỉnh bằng ngoại tệ | Sai hạn mức do tỷ giá | So giới hạn bằng đồng tiền giao dịch gốc |
| Làm tròn số tiền | Vượt vài đơn vị nhỏ | Dùng đơn vị tiền tệ nhỏ nhất và quy tắc làm tròn |
| Thuế/phí tách riêng | Hoàn thuế sai | Kiểm tra chứng từ và giới hạn từng cấu phần |
| Thiếu Journal ID gốc | Không truy ngược được | Tra cứu GL/sổ phụ; không tự tạo liên kết giả |
| Sai tài khoản nhận hoàn | Ghi Có nhầm khách hàng | Kiểm tra chủ tài khoản và quyền nhận tiền |
| Bút toán điều chỉnh không cân bằng | GL sai | Không POSTED; xử lý lỗi trước |
| Một phần yêu cầu được post | Tổng trạng thái không rõ | Tách posted amount và remaining pending amount |
| Reservation hết hạn | Giải phóng khi đang UNKNOWN | Tra soát trước; không tự giải phóng nếu kết quả chưa rõ |
| Giao dịch gốc đã điều chỉnh đủ | Hoàn thêm vượt mức | Khóa điều chỉnh theo cấu phần đã hết giới hạn |
| Thay đổi chính sách giới hạn | Hồi tố giao dịch cũ | Áp phiên bản chính sách theo thời điểm và quy tắc chuyển tiếp |
| Chênh lệch GL/sổ phụ | Sai số dư | Đối soát theo Journal ID và tạo điều chỉnh có căn cứ |
| Chứng từ trùng | Hoàn hai lần cùng căn cứ | Cảnh báo trùng, yêu cầu xác minh người duyệt |
| Người lập tự duyệt | Vi phạm phân quyền | Chặn theo maker-checker |
| Người duyệt vượt ngưỡng | Phê duyệt không hợp lệ | Kiểm tra ma trận và yêu cầu cấp có quyền |
| Hoàn một phần sau khi đã trả tiền | Không có nguồn hoàn | Tra soát settlement/receivable trước khi ghi Có |
| Hai lần thu hồi cùng một khoản hoàn | Trừ tiền khách hàng hai lần | Idempotency và giới hạn thu hồi riêng |
| Batch điều chỉnh chạy lại | Ghi bút toán trùng | Batch ID, Adjustment ID và Journal ID duy nhất |
| Giao dịch qua nhiều ngày | Lệch ngày giá trị | Lưu Posting Date/Value Date và đối soát theo kỳ |
| Chênh lệch tỷ giá | Số tiền VND không bằng hoàn gốc | Tách FX gain/loss và số tiền gốc theo currency |
| Điều chỉnh phí nhưng không sửa thuế | Nghĩa vụ thuế sai | Xác định phần thuế phải điều chỉnh riêng |
| Số tiền điều chỉnh nhỏ hơn mức tối thiểu | Ghi sổ không hợp lệ | Áp quy tắc đơn vị tiền tệ và làm tròn |
| Khách hàng yêu cầu hoàn nhiều lần | Vượt tổng giới hạn | Tính lũy kế tất cả Adjustment ID cùng giao dịch gốc |

## 13. Đối soát và truy vết

### 13.1. Hồ sơ theo giao dịch gốc

Màn hình/hồ sơ giao dịch gốc cần hiển thị:
- Giá trị gốc đủ điều kiện theo từng cấu phần.
- Tổng điều chỉnh đã POSTED.
- Tổng điều chỉnh đã đảo có hiệu lực.
- Tổng đang RESERVED.
- Tổng UNKNOWN.
- Số tiền còn có thể điều chỉnh.
- Danh sách Adjustment ID và trạng thái.
- Journal ID của giao dịch gốc và từng điều chỉnh.
- Số dư trước/sau từng bút toán.
- Ngày giao dịch, ngày ghi sổ và ngày giá trị.
- Chứng từ và người phê duyệt.

Người vận hành phải có thể giải thích vì sao phần còn có thể điều chỉnh là một con số cụ thể.

### 13.2. Đối soát theo Adjustment ID

Mỗi yêu cầu điều chỉnh phải đối chiếu:
- Requested Amount.
- Approved Amount.
- Reserved Amount.
- Posted Amount.
- Released Amount.
- Reversed Amount.
- Remaining Amount.
- Journal ID.
- Tài khoản Nợ/Có.
- Trạng thái clearing/settlement nếu có.
- Bằng chứng và người phê duyệt.

Nếu số tiền yêu cầu là 30 triệu nhưng chỉ post 20 triệu, đối soát phải giải thích 10 triệu còn lại đang chờ, bị hủy hay thất bại.

### 13.3. Đối soát GL và sổ phụ

Đối chiếu từng Journal ID của điều chỉnh:
- Tài khoản Nợ/Có cân bằng.
- Sổ phụ khách hàng phản ánh đúng số tiền.
- GL phản ánh đúng tài khoản đối ứng.
- Tài khoản clearing/receivable/payable có trạng thái phù hợp.
- Số dư trước/sau khớp với các bút toán liên quan.
- Tổng điều chỉnh theo giao dịch gốc khớp danh sách Adjustment ID.

Không dùng thao tác sửa số dư trực tiếp để làm khớp báo cáo.

### 13.4. Đối soát số tiền còn có thể điều chỉnh

Báo cáo cần có:
- Giá trị gốc đủ điều kiện.
- Điều chỉnh ròng đã POSTED.
- Reservation còn hiệu lực.
- Điều chỉnh UNKNOWN.
- Phần còn có thể điều chỉnh.
- Các điều chỉnh đã REJECTED/CANCELLED/FAILED.
- Các bút toán đảo điều chỉnh.
- Trạng thái khóa giới hạn.

UNKNOWN phải được tính vào phần đang giữ cho đến khi kết quả xác định. REJECTED/FAILED/CANCELLED hợp lệ không còn giữ giới hạn. POSTED chuyển từ reservation sang điều chỉnh ròng.

### 13.5. Đối soát cuối ngày

Cuối ngày cần tổng hợp:
- Số yêu cầu mới.
- Số được duyệt/từ chối/hủy.
- Số POSTED và PARTIALLY_POSTED.
- Số UNKNOWN.
- Tổng số tiền đã điều chỉnh theo cấu phần.
- Tổng reservation đang mở.
- Tổng tiền đã đảo điều chỉnh.
- Số giao dịch gốc hết giới hạn.
- Số yêu cầu vượt giới hạn bị chặn.
- Chênh lệch GL/sổ phụ.
- Tuổi khoản UNKNOWN và người xử lý.

## 14. Yêu cầu khi tải cao

### 14.1. Độ trễ cần đo

Đo riêng:
- Tra cứu giao dịch gốc.
- Tính giới hạn còn lại.
- Giữ reservation.
- Kiểm tra chứng từ và quyền.
- Phê duyệt.
- Ghi sổ điều chỉnh.
- Cập nhật sổ phụ và GL.
- Gửi/nhận thông điệp hoàn trả.
- Đối soát kết quả.
- Giải phóng reservation.
- Cập nhật số tiền còn có thể điều chỉnh.

Theo dõi throughput, tỷ lệ timeout, tỷ lệ UNKNOWN, số yêu cầu vượt giới hạn bị chặn, số reservation treo và p95/p99. SLA phải xác định mốc bắt đầu/kết thúc và phân theo loại điều chỉnh, đồng tiền, kênh.

### 14.2. Tính đúng của giới hạn khi nhiều yêu cầu đồng thời

Nếu giao dịch gốc còn 100 triệu:
- ADJ-A yêu cầu 70 triệu.
- ADJ-B yêu cầu 50 triệu.

Không được để cả hai cùng reserve và cùng post. Sau khi ADJ-A giữ 70 triệu, ADJ-B chỉ còn tối đa 30 triệu để yêu cầu mới, hoặc phải chờ ADJ-A kết thúc. Nếu ADJ-A bị từ chối và reservation được giải phóng, ADJ-B có thể được kiểm tra lại theo giới hạn mới.

### 14.3. Tính đúng của số dư

Hai yêu cầu điều chỉnh cùng một giao dịch gốc có thể làm thay đổi cùng một tài khoản. Cần đảm bảo:
- Mỗi Adjustment ID chỉ tạo tác động tiền một lần.
- Tổng điều chỉnh không vượt cấu phần gốc.
- Bút toán kép cân bằng.
- Reservation không bị trừ hai lần khỏi khả dụng.
- Hai yêu cầu độc lập không bị gộp nhầm.
- Giao dịch UNKNOWN không được giải phóng giới hạn hoặc ghi tiền theo phỏng đoán.

### 14.4. Xử lý UNKNOWN

Khi timeout sau khi gửi yêu cầu:
1. Giữ Adjustment ID và Reservation ID.
2. Tra cứu Journal ID và trạng thái posting.
3. Đối chiếu số dư sổ phụ và GL.
4. Tra cứu clearing/Nostro nếu có.
5. Nếu đã POSTED, chuyển reservation sang adjusted.
6. Nếu FAILED xác định, giải phóng reservation.
7. Nếu chưa rõ, tiếp tục UNKNOWN và giao người xử lý.
8. Không gửi yêu cầu mới để thay thế khi chưa biết kết quả.

### 14.5. Không vượt giới hạn do batch chạy lại

Batch điều chỉnh/hoàn tiền phải dùng Adjustment ID duy nhất cho mỗi yêu cầu và tham chiếu giao dịch gốc. Chạy lại batch không được:
- Tạo Journal ID mới cho cùng Adjustment ID đã POSTED.
- Tiêu thụ giới hạn thêm lần nữa.
- Giải phóng reservation đã giải phóng.
- Bỏ qua các reservation đang UNKNOWN.
- Gộp các Adjustment ID độc lập thành một.
- Vượt giới hạn cấu phần gốc.

## 15. Ví dụ tổng hợp: hoàn từng phần giao dịch chuyển tiền

### 15.1. Dữ kiện

Khách hàng An Bình có lệnh TX-900 đã ghi Nợ 100.000.000 VND. Lệnh đã được quyết toán. Ngân hàng nhận lại các khoản hoàn theo từng phần và được phép ghi Có khách hàng khi tiền hoàn thực tế về.

Giao dịch gốc:
- Tiền chuyển: 100.000.000 VND.
- Phí chuyển tiền: 5.000 VND.
- Thuế trên phí: 500 VND.
- Journal ID ghi Nợ tài khoản khách hàng: JRN-TX900-01.
- Journal ID ghi Có khoản phải trả thanh toán: JRN-TX900-02.

Các điều chỉnh:
- ADJ-001: hoàn 30.000.000 VND tiền chuyển, đã POSTED.
- ADJ-002: hoàn 20.000.000 VND tiền chuyển, đã POSTED.
- ADJ-003: yêu cầu hoàn 15.000.000 VND, đã RESERVED, chưa có kết quả cuối.
- ADJ-004: yêu cầu hoàn phí 2.000 VND, đã POSTED.
- ADJ-005: yêu cầu hoàn 60.000.000 VND tiền chuyển, bị giới hạn do phần còn lại không đủ.

### 15.2. Giới hạn tiền chuyển

Giới hạn tiền chuyển gốc là 100 triệu. Điều chỉnh đã POSTED là 30 + 20 = 50 triệu. Đang giữ cho ADJ-003 là 15 triệu.

\[
100.000.000 - 50.000.000 - 15.000.000
= 35.000.000\ \text{VND}
\]

ADJ-005 yêu cầu 60 triệu nên vượt 25 triệu. Hệ thống phải từ chối hoặc yêu cầu người lập sửa yêu cầu thành tối đa 35 triệu; không tự ghi Có 60 triệu.

Nếu ADJ-003 sau đó bị từ chối, phần còn có thể điều chỉnh tăng lên 50 triệu. Nếu ADJ-003 được POSTED, phần còn lại vẫn là 35 triệu.

### 15.3. Giới hạn phí và thuế

Phí gốc là 5.000 VND; ADJ-004 đã hoàn 2.000 VND. Phần phí còn có thể hoàn là 3.000 VND.

Thuế gốc là 500 VND. Việc hoàn thuế phải theo quy tắc và chứng từ thuế; không tự lấy số phí còn lại để suy ra số thuế được hoàn nếu cách tính thuế có quy định riêng.

### 15.4. Bút toán các phần đã hoàn

ADJ-001 hoàn 30 triệu và ADJ-002 hoàn 20 triệu sau khi tiền đã về:

| Journal | Tài khoản Nợ | Tài khoản Có | Số tiền |
|---|---|---|---:|
| JRN-ADJ001 | Nostro/tiền hoàn nhận về | Tiền gửi phải trả An Bình | 30.000.000 |
| JRN-ADJ002 | Nostro/tiền hoàn nhận về | Tiền gửi phải trả An Bình | 20.000.000 |
| JRN-ADJ004 | Giảm thu nhập phí/chi phí hoàn phí | Tiền gửi phải trả An Bình | 2.000 |

Mỗi Journal ID phải có tham chiếu TX-900 và Adjustment ID tương ứng. Phí và tiền chuyển là hai cấu phần khác nhau.

### 15.5. Số dư khách hàng

Giả sử số dư trước giao dịch TX-900 là 200.000.000 VND và chưa có giao dịch khác:
- Ghi Nợ giao dịch gốc: 100.000.000.
- Ghi Nợ phí: 5.000.
- Ghi Nợ thuế: 500.
- Hoàn ADJ-001: Có 30.000.000.
- Hoàn ADJ-002: Có 20.000.000.
- Hoàn phí ADJ-004: Có 2.000.

Số dư sau các bút toán đã ghi sổ:

\[
200.000.000 - 100.000.000 - 5.000 - 500
+ 30.000.000 + 20.000.000 + 2.000
= 149.996.500\ \text{VND}
\]

ADJ-003 đang RESERVED chưa ghi Có nên chưa làm tăng số dư sổ cái. Nếu tài khoản có hold/phong tỏa khác, số dư khả dụng được tính riêng.

### 15.6. Trạng thái tổng hợp

| Đối tượng | Trạng thái |
|---|---|
| TX-900 | POSTED/SETTLED, PARTIALLY_ADJUSTED |
| ADJ-001 | POSTED |
| ADJ-002 | POSTED |
| ADJ-003 | RESERVED/UNKNOWN nếu timeout |
| ADJ-004 | POSTED trên cấu phần phí |
| ADJ-005 | REJECTED hoặc cần sửa số tiền vượt giới hạn |

Giao dịch TX-900 chỉ FULLY_ADJUSTED đối với cấu phần tiền chuyển khi tổng điều chỉnh ròng tiền chuyển đạt 100 triệu. Cấu phần phí và thuế có trạng thái riêng. Không dùng trạng thái tổng hợp chung để che giấu cấu phần vẫn còn số tiền có thể điều chỉnh.

## 16. Tiêu chí nghiệm thu nghiệp vụ

| Mã | Điều kiện kiểm tra | Kết quả mong đợi |
|---|---|---|
| BANK-ADJ-01 | Tra cứu giao dịch gốc | Trả Transaction ID, Journal ID, số tiền, đồng tiền và trạng thái |
| BANK-ADJ-02 | Giao dịch gốc chưa POSTED | Không cho tạo điều chỉnh sau ghi sổ; hướng xử lý theo vòng đời lệnh |
| BANK-ADJ-03 | Giao dịch gốc UNKNOWN | Yêu cầu tra soát giao dịch gốc trước khi hoàn |
| BANK-ADJ-04 | Tạo Adjustment ID mới | Lưu tham chiếu Transaction ID gốc |
| BANK-ADJ-05 | Điều chỉnh một phần 30 triệu trên giao dịch 100 triệu | Ghi nhận 30 triệu và còn 70 triệu trước các reservation khác |
| BANK-ADJ-06 | Điều chỉnh thêm 50 triệu sau đó | Tổng điều chỉnh 80 triệu; còn 20 triệu |
| BANK-ADJ-07 | Điều chỉnh phần còn lại 20 triệu | Tổng đạt 100 triệu; giới hạn cấu phần còn 0 |
| BANK-ADJ-08 | Yêu cầu điều chỉnh vượt giá trị gốc | Từ chối hoặc yêu cầu sửa; không POSTED phần vượt |
| BANK-ADJ-09 | Giao dịch có gốc và phí | Theo dõi giới hạn gốc và phí riêng |
| BANK-ADJ-10 | Hoàn phí 2.000 trên phí đã thu 5.000 | Phần phí còn có thể hoàn là 3.000 |
| BANK-ADJ-11 | Hoàn phí vượt phí gốc | Bị chặn theo giới hạn phí |
| BANK-ADJ-12 | Giao dịch có thuế riêng | Theo dõi giới hạn thuế theo căn cứ/chứng từ |
| BANK-ADJ-13 | Thu nợ có gốc, lãi và phí | Theo dõi điều chỉnh từng cấu phần |
| BANK-ADJ-14 | Hoàn 5 triệu gốc khoản vay | Khôi phục dư nợ gốc đúng 5 triệu theo quy tắc |
| BANK-ADJ-15 | Sửa phân bổ gốc/lãi nhưng không hoàn tiền | Không ghi Có tiền gửi khách hàng |
| BANK-ADJ-16 | Yêu cầu điều chỉnh được gửi | Kiểm tra tổng đã POSTED và đang RESERVED |
| BANK-ADJ-17 | Yêu cầu được RESERVED | Giảm phần còn có thể điều chỉnh đúng số tiền giữ |
| BANK-ADJ-18 | Yêu cầu bị REJECTED | Giải phóng reservation đúng một lần |
| BANK-ADJ-19 | Yêu cầu bị CANCELLED trước POSTED | Giải phóng reservation và không tạo bút toán tiền |
| BANK-ADJ-20 | Yêu cầu UNKNOWN sau timeout | Giữ reservation đến khi tra soát xong |
| BANK-ADJ-21 | Yêu cầu POSTED | Chuyển reservation sang điều chỉnh ròng đã ghi sổ |
| BANK-ADJ-22 | Yêu cầu PARTIALLY_POSTED | Tách số đã post và số còn chờ/được giải phóng |
| BANK-ADJ-23 | Yêu cầu 30 triệu chỉ post 20 triệu | Điều chỉnh ròng tăng 20 triệu; trạng thái 10 triệu còn lại rõ ràng |
| BANK-ADJ-24 | Hai yêu cầu đồng thời 70 và 50 triệu trên giới hạn 100 triệu | Tổng reservation không vượt 100 triệu |
| BANK-ADJ-25 | Hai yêu cầu cùng đọc một phiên bản giới hạn | Chỉ yêu cầu giữ hợp lệ đầu tiên thành công; yêu cầu sau kiểm tra lại |
| BANK-ADJ-26 | Hai cấu phần gốc và phí được điều chỉnh đồng thời | Kiểm soát giới hạn từng cấu phần và tổng bút toán |
| BANK-ADJ-27 | Retry cùng Adjustment ID | Trả kết quả gốc, không tạo Journal ID thứ hai |
| BANK-ADJ-28 | Cùng Adjustment ID nhưng số tiền khác | Báo xung đột; không ghi đè yêu cầu |
| BANK-ADJ-29 | Hai Adjustment ID riêng có chứng từ riêng | Xử lý riêng và cùng tiêu thụ giới hạn giao dịch gốc |
| BANK-ADJ-30 | Hai Adjustment ID độc lập có tổng vượt giới hạn | Chặn yêu cầu vượt theo lũy kế |
| BANK-ADJ-31 | Adjustment đã POSTED cần sửa | Tạo yêu cầu đảo mới, giữ lịch sử gốc |
| BANK-ADJ-32 | Yêu cầu đảo mới chỉ được duyệt | Chưa khôi phục giới hạn trước khi reversal POSTED |
| BANK-ADJ-33 | Đảo một phần 10 triệu của adjustment 30 triệu | Chỉ khôi phục 10 triệu khi đảo có hiệu lực |
| BANK-ADJ-34 | Không thu hồi được tiền đã hoàn | Không tự phục hồi giới hạn; xử lý khoản phải thu/rủi ro |
| BANK-ADJ-35 | Hoàn chuyển tiền khi clearing payable còn mở | Giảm payable và ghi Có khách hàng theo căn cứ |
| BANK-ADJ-36 | Hoàn sau khi đã settlement | Xác minh tiền hoàn về hoặc khoản phải thu hợp lệ |
| BANK-ADJ-37 | Hoàn tiền chưa có xác nhận nguồn | Không ghi Có khách hàng theo phỏng đoán |
| BANK-ADJ-38 | Điều chỉnh phí đã thu | Ghi giảm doanh thu/điều chỉnh theo tài khoản gốc |
| BANK-ADJ-39 | Điều chỉnh lãi đã trả | Có kỳ tính lãi, phép tính và căn cứ thu hồi/điều chỉnh |
| BANK-ADJ-40 | Điều chỉnh tài khoản bị phong tỏa | Tuân thủ hạn chế; không tự làm tiền khả dụng |
| BANK-ADJ-41 | Adjustment Journal được tạo | Có Journal ID riêng và tham chiếu giao dịch gốc |
| BANK-ADJ-42 | Bút toán điều chỉnh | Tổng Nợ bằng tổng Có |
| BANK-ADJ-43 | Giao dịch gốc đã POSTED | Không sửa/xóa bút toán gốc |
| BANK-ADJ-44 | Điều chỉnh đã POSTED | Không chuyển ngược về DRAFT/CANCELLED để xóa lịch sử |
| BANK-ADJ-45 | Đối chiếu sổ phụ và GL | Số tiền, ngày ghi sổ và Journal ID khớp |
| BANK-ADJ-46 | Đối chiếu clearing/Nostro | Tiền hoàn khớp số tiền, đồng tiền và tham chiếu |
| BANK-ADJ-47 | Giao dịch ngoại tệ | Giới hạn được tính theo đồng tiền gốc |
| BANK-ADJ-48 | Điều chỉnh có tỷ giá khác tỷ giá gốc | Tách số tiền gốc và chênh lệch tỷ giá |
| BANK-ADJ-49 | Số tiền có đơn vị nhỏ nhất | Làm tròn theo quy tắc tiền tệ, không vượt giới hạn |
| BANK-ADJ-50 | Maker tạo yêu cầu | Không tự phê duyệt nếu maker-checker áp dụng |
| BANK-ADJ-51 | Người duyệt vượt thẩm quyền | Bị chặn theo ma trận phê duyệt |
| BANK-ADJ-52 | Ủy quyền phê duyệt | Kiểm tra phạm vi, hạn mức và thời hạn ủy quyền |
| BANK-ADJ-53 | Yêu cầu thiếu chứng từ | Chuyển bổ sung/chờ hoặc từ chối theo quy tắc |
| BANK-ADJ-54 | Nhiều yêu cầu cùng chứng từ | Cảnh báo trùng và yêu cầu xác minh |
| BANK-ADJ-55 | Reservation được giải phóng | Không còn tính vào giới hạn và khả dụng |
| BANK-ADJ-56 | Batch điều chỉnh chạy lại | Không post hoặc release trùng |
| BANK-ADJ-57 | Giao dịch gốc đã điều chỉnh đủ | Khóa điều chỉnh thêm trên cấu phần đó |
| BANK-ADJ-58 | Đối soát cuối ngày | Tổng gốc, posted, reserved, reversed và remaining khớp |
| BANK-ADJ-59 | Tải cao nhiều yêu cầu cùng giao dịch gốc | p95/p99 theo SLA; không vượt giới hạn lũy kế |
| BANK-ADJ-60 | Tra cứu một điều chỉnh | Tái dựng được căn cứ, người duyệt, số tiền, Journal ID, số dư và giới hạn còn lại |

## 17. Kết luận kiểm tra

Điều chỉnh từng phần phải được quản lý như một giao dịch mới gắn với giao dịch gốc. Số tiền còn có thể điều chỉnh được tính theo từng cấu phần, trừ điều chỉnh ròng đã POSTED và phần đang RESERVED/UNKNOWN. Yêu cầu bị từ chối, thất bại đã xác minh hoặc hủy hợp lệ được giải phóng khỏi giới hạn; yêu cầu UNKNOWN vẫn phải giữ cho đến khi có kết quả.

Một Adjustment ID được gửi lại là retry của cùng yêu cầu và không tạo bút toán lần hai. Hai Adjustment ID riêng là hai yêu cầu độc lập, nhưng cùng tiêu thụ giới hạn của một giao dịch gốc. Kiểm tra và giữ giới hạn phải nguyên tử để hai yêu cầu đồng thời không cùng vượt mức.

Bút toán điều chỉnh phải phản ánh đúng bản chất: hoàn tiền, giảm phí, điều chỉnh lãi, hoàn gốc khoản vay hay tái phân loại. Không sửa/xóa bút toán gốc; điều chỉnh đã ghi sổ cần được đảo bằng bút toán mới có căn cứ. Phần giới hạn chỉ được khôi phục khi bút toán đảo có hiệu lực và tác động tiền thực tế đã được xử lý hợp lệ.

Khi tải cao, ngân hàng phải giữ đúng số dư, hạn mức và trạng thái UNKNOWN; theo dõi p95/p99, reservation, Journal ID và clearing. Mỗi khoản điều chỉnh phải truy xuất được từ yêu cầu, chứng từ, quyền phê duyệt đến bút toán và số tiền còn có thể điều chỉnh sau cùng.
