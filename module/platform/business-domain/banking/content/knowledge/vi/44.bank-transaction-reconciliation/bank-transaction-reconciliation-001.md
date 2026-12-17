# Phạm vi đối soát giữa lệnh, bút toán và kết quả thanh toán

Đối soát giao dịch ngân hàng là việc xác nhận một chỉ thị nghiệp vụ đã được tiếp nhận và xử lý như thế nào, các bút toán liên quan đã được ghi nhận ra sao, và tiền thực tế đã được chuyển/nhận hoặc còn ở trạng thái nào. Ba lớp dữ liệu phải liên kết được với nhau:

1. **Lệnh giao dịch (instruction/order):** khách hàng hoặc đơn vị nội bộ yêu cầu ngân hàng thực hiện điều gì, trên tài khoản nào, số tiền/đồng tiền bao nhiêu, ai đã xác thực/phê duyệt và lệnh đang ở trạng thái nào.
2. **Bút toán (journal/ledger):** tài khoản nào đã bị ghi Nợ/Có, số tiền nguyên tệ và giá trị kế toán là bao nhiêu, ngày hạch toán/ngày giá trị nào được áp dụng, bút toán nào là gốc/đảo/điều chỉnh.
3. **Kết quả thanh toán (payment/settlement):** lệnh đã được gửi qua kênh nào, đối tác/clearing đã tiếp nhận hay chưa, tiền đã settlement, bị từ chối, trả lại, hoàn hoặc chưa rõ kết quả.

Đối soát không chỉ là so sánh tổng tiền cuối ngày. Một giao dịch có thể có lệnh hợp lệ nhưng chưa tạo bút toán; có bút toán ghi Nợ nhưng payment chưa settlement; payment đã settlement nhưng bút toán đối ứng còn thiếu; hoặc cùng một lệnh bị gửi lại nhiều lần nhưng chỉ được phép có một tác động tài chính. Ngược lại, hai lệnh độc lập cùng trừ một tài khoản có thể là hai giao dịch hợp lệ và phải được đối soát riêng.

Mục tiêu là xác định trạng thái cuối cùng của từng nghĩa vụ, phát hiện thiếu/thừa/sai lệch, giữ số dư và tài khoản treo chính xác, xử lý ngoại lệ có thẩm quyền và cung cấp dấu vết đủ để giải thích số tiền đã biến động. Đối soát phải dựa trên mã định danh và quan hệ nghiệp vụ, không chỉ dựa vào số tiền hoặc thời điểm gần nhau.

## 1. Phạm vi đối soát và các lớp dữ liệu

Một giao dịch thường đi qua nhiều hệ thống: kênh tiếp nhận, hệ thống quản lý lệnh, core banking, payment hub, switch/clearing, ngân hàng đối tác, GL và hệ thống sao kê. Mỗi hệ thống có thể có mã và trạng thái riêng. Phạm vi đối soát cần chỉ rõ dữ liệu nào được so với dữ liệu nào, tại thời điểm nào và ai chịu trách nhiệm giải quyết chênh lệch.

| Lớp | Câu hỏi cần trả lời | Dữ liệu tối thiểu |
|---|---|---|
| Lệnh nghiệp vụ | Khách hàng/đơn vị đã yêu cầu gì? | Instruction ID, loại giao dịch, tài khoản nguồn/đích, amount, currency, beneficiary, ngày giá trị, trạng thái, người tạo |
| Quyền và phê duyệt | Lệnh có được phép thực hiện không? | User/role, approval ID, version, quorum, thời điểm, kết quả xác thực |
| Kiểm tra số dư/hạn mức | Lệnh đã giữ hoặc sử dụng nguồn lực nào? | Available balance, reservation ID, amount held, limit reserved/consumed |
| Nhật ký xử lý | Lệnh đã qua những bước nào? | Event ID, timestamp, trạng thái trước/sau, reason code, channel/message reference |
| Bút toán | Tiền đã được ghi Nợ/Có ở đâu? | Journal ID/line ID, GL/subledger account, debit/credit, amount, currency, posting date, value date |
| Thanh toán | Tiền đã được gửi/nhận qua tuyến nào? | Payment ID, rail, clearing reference, bank reference, amount, currency, status |
| Đối tác | Đối tác xác nhận hoặc trả lại gì? | ACK/NAK, statement line, settlement/return reference, value date, fee |
| Kết quả cuối | Lệnh đã hoàn tất hay còn nghĩa vụ? | Reconciled status, outstanding amount, exception owner, resolution reference |

### 1.1. Đối soát theo giao dịch và theo tổng hợp

Đối soát cấp giao dịch kiểm tra từng instruction/payment/journal có liên kết đúng và số tiền có khớp hay không. Đối soát tổng hợp kiểm tra tổng Nợ/Có, tổng payment, tổng clearing và số dư cuối theo tài khoản, đồng tiền, kênh, đối tác hoặc ngày giá trị.

Hai cấp bổ trợ nhau. Tổng tiền có thể khớp dù hai giao dịch bị ghép nhầm; ngược lại, từng giao dịch có thể đúng nhưng tổng hợp lệch do thiếu một dòng phí hoặc statement chưa về. Vì vậy, cần kiểm tra chi tiết trước khi kết luận tổng hợp đã khớp.

### 1.2. Đối soát nội bộ và liên ngân hàng

Đối soát nội bộ thường nối instruction với journal/subledger và tài khoản đích trong cùng ngân hàng. Đối soát liên ngân hàng còn phải nối payment với clearing/switch, Nostro/Vostro, ngân hàng nhận và statement đối tác. Thời điểm ghi Nợ khách hàng, thời điểm gửi payment, thời điểm clearing chấp nhận và thời điểm settlement có thể khác nhau.

### 1.3. Đối soát nghiệp vụ không thay thế phê duyệt

Đối soát xác định dữ liệu và dòng tiền có khớp với giao dịch được phép hay không. Nếu phát hiện cần sửa số dư, giải phóng khoản giữ, ghi bút toán điều chỉnh hoặc hoàn tiền, hành động tài chính đó vẫn phải theo thẩm quyền và quy trình kế toán/ops. Người đối soát không tự ý sửa journal gốc chỉ để làm cho báo cáo hết chênh lệch.

### 1.4. Phạm vi thời gian

Một batch cuối ngày có thể chứa lệnh tạo trong ngày nhưng settlement ngày sau; hoặc payment hôm nay tham chiếu lệnh và bút toán ngày trước. Phải xác định rõ cutoff theo posting date, value date, settlement date và ngày làm việc của từng rail. Không ép một giao dịch đang trên đường thanh toán thành lỗi chỉ vì ba hệ thống chốt ngày khác nhau.

## 2. Mô hình vòng đời lệnh, bút toán và payment

Lệnh, bút toán và payment có vòng đời riêng. Trạng thái của một lớp không tự động chứng minh trạng thái của lớp còn lại.

| Đối tượng | Trạng thái ví dụ | Ý nghĩa |
|---|---|---|
| Instruction | Draft | Chưa gửi để xử lý |
| Instruction | Submitted | Đã gửi vào quy trình tiếp nhận/kiểm tra |
| Instruction | Pending approval | Chờ đủ phê duyệt theo ma trận |
| Instruction | Approved/Ready | Đã đủ phê duyệt, còn chờ thực hiện/kiểm tra cuối nếu có |
| Instruction | Executing | Đã chuyển sang bước thực hiện |
| Instruction | Rejected/Cancelled/Expired | Không tiếp tục xử lý theo kết quả cuối tương ứng |
| Instruction | Unknown | Chưa xác định được kết quả xử lý cuối |
| Journal | Pending/Unposted | Bút toán dự kiến hoặc đang chờ ghi sổ |
| Journal | Posted | Bút toán đã ghi sổ |
| Journal | Reversed | Đã có bút toán đảo tham chiếu |
| Journal | Adjusted | Đã có bút toán điều chỉnh riêng |
| Payment | Created | Đã tạo yêu cầu thanh toán |
| Payment | Sent | Đã gửi qua rail/đối tác |
| Payment | Accepted | Đối tác/clearing đã tiếp nhận; chưa chắc đã settlement |
| Payment | Settled | Đã hoàn tất thanh toán theo xác nhận của rail/đối tác |
| Payment | Rejected | Bị từ chối cuối cùng |
| Payment | Returned | Tiền đã bị trả lại theo thông điệp/statement |
| Payment | Unknown | Chưa xác định được kết quả cuối |

### 2.1. Quan hệ thường gặp giữa ba lớp

Với chuyển tiền đi, một instruction đã được phê duyệt có thể tạo reservation; sau đó ghi Nợ tài khoản khách hàng và tạo khoản phải trả clearing; payment được gửi đi; khi settlement xác nhận, khoản clearing được tất toán bằng Nostro/settlement account. Một số ngân hàng ghi Nợ khách hàng trước khi gửi payment; một số sản phẩm có thời điểm ghi sổ khác. Quy tắc phải nêu rõ thời điểm.

Với chuyển khoản nội bộ, instruction có thể tạo một cặp bút toán Nợ tài khoản nguồn/Có tài khoản đích trong cùng ngân hàng. Không có payment liên ngân hàng, nhưng vẫn phải đối chiếu cả hai phía của journal và số dư tài khoản.

Với lệnh bị từ chối trước khi ghi Nợ, instruction có thể có kết quả Rejected nhưng không có debit/settlement. Nếu đã giữ chỗ, cần có sự kiện giải phóng reservation. Không tạo bút toán hoàn tiền nếu chưa có bút toán ghi Nợ thực tế.

### 2.2. Không đồng nhất Accepted với Settled

Thông điệp ACK hoặc trạng thái Accepted có thể chỉ xác nhận rail/đối tác đã tiếp nhận lệnh. Settlement có thể diễn ra sau đó, theo batch hoặc theo chu kỳ. Đối soát phải xác định trạng thái nào là bằng chứng cuối cho từng tuyến thanh toán.

### 2.3. Không đồng nhất Posted với Settled

Ngân hàng có thể ghi Nợ khách hàng và Có tài khoản phải trả clearing trước khi tiền rời Nostro. Khi đó journal đã Posted nhưng payment chưa Settled. Khoản phải trả clearing là nghĩa vụ còn mở, không phải chênh lệch cần xóa bằng bút toán điều chỉnh tùy tiện.

### 2.4. Không đồng nhất Reversed với Returned

Reversed thường mô tả bút toán được đảo trong sổ ngân hàng; Returned mô tả kết quả thanh toán bị trả lại qua rail/đối tác. Một payment return có thể dẫn đến bút toán hoàn/đảo, nhưng hai sự kiện không phải cùng một bản ghi. Cần liên kết return reference với journal reversal/credit.

## 3. Định danh và khóa liên kết

Đối soát chính xác phụ thuộc việc liên kết được các bản ghi dù mỗi hệ thống sử dụng mã khác nhau. Một mã duy nhất có thể không đủ cho mọi lớp; cần mô hình quan hệ giữa ID nội bộ, ID payment và reference đối tác.

| Định danh | Phạm vi sử dụng | Quy tắc |
|---|---|---|
| Instruction ID | Lệnh khách hàng/đơn vị | Ổn định trong toàn bộ vòng đời lệnh |
| Instruction version | Phiên bản nội dung lệnh | Approval phải tham chiếu đúng version |
| Idempotency key | Nhận diện retry cùng ý định gửi | Cùng key và payload tương thích trả trạng thái gốc; payload khác phải báo xung đột |
| Payment ID | Lệnh thanh toán phát sinh từ instruction | Một instruction có thể sinh một hoặc nhiều payment theo nghiệp vụ cho phép |
| Message ID | Một thông điệp gửi qua rail | Nhiều attempt có thể cùng liên kết một payment gốc |
| Clearing reference | Mã do switch/clearing cấp | Dùng để tra cứu trạng thái và đối chiếu statement |
| Bank reference/RRN/STAN | Reference đối tác hoặc mạng thẻ | Dùng theo chuẩn của rail; không giả định duy nhất trên mọi hệ thống |
| Journal ID | Bút toán/sự kiện ghi sổ | Một instruction có thể có nhiều journal/line |
| Reversal reference | Liên kết bút toán đảo với bút toán gốc | Không ghi đè hoặc xóa journal gốc |
| Statement line ID | Dòng sao kê Nostro/clearing/đối tác | Định danh dòng tiền đối tác |
| Case/exception ID | Vụ việc đối soát | Nối nguyên nhân, owner, deadline và quyết định xử lý |

### 3.1. Khóa nghiệp vụ chính

Tối thiểu cần liên kết instruction_id, payment_id, journal_id, account_id, currency, amount và reference đối tác. Với lệnh nhiều phần, cần thêm installment/sequence/partial number. Với lệnh có nhiều bút toán phí, cần transaction component hoặc fee reference để phân biệt principal và fee.

### 3.2. Không dùng amount + ngày làm khóa duy nhất

Hai lệnh hợp lệ có thể cùng số tiền, cùng tài khoản nguồn, cùng beneficiary và cùng ngày. Nếu ghép chỉ theo amount/date, hệ thống có thể ghép nhầm payment của lệnh A vào lệnh B hoặc kết luận duplicate sai. Amount, currency, thời gian và tài khoản chỉ là thuộc tính hỗ trợ khi reference chính thiếu; không thay thế khóa nghiệp vụ.

### 3.3. Xung đột cùng ID nhưng payload khác

Nếu cùng instruction ID/idempotency key nhưng amount, currency, tài khoản nguồn hoặc beneficiary khác, phải đánh dấu conflict. Không ghi đè payload cũ và không tự xem đó là giao dịch mới. Nếu khách hàng muốn thay đổi, cần version mới hoặc instruction mới theo quy tắc sản phẩm và phê duyệt.

### 3.4. Quan hệ một-nhiều và nhiều-một

Một instruction có thể tạo nhiều journal lines: debit principal, fee, tax, clearing payable, FX difference. Một instruction cũng có thể sinh nhiều payment hợp lệ nếu chia đợt hoặc partial settlement. Ngược lại, một dòng statement tổng hợp có thể đại diện nhiều payment trong batch. Đối soát cần mô tả cardinality cho từng loại giao dịch; không ép mọi quan hệ thành một-một.

## 4. Quy tắc matching giữa lệnh, journal và payment

Matching là việc xác định các bản ghi thuộc cùng một giao dịch/nghĩa vụ và kiểm tra các thuộc tính phải khớp. Có thể tự động match khi reference mạnh và các trường bắt buộc tương thích; trường hợp chỉ khớp một phần phải đưa vào ngoại lệ.

### 4.1. Thứ tự ưu tiên matching

1. Reference gốc có tính duy nhất theo rail/hệ thống: instruction ID, payment ID, clearing reference hoặc bank reference.
2. Liên kết trực tiếp được lưu khi tạo journal/payment: source instruction ID, journal ID, payment ID.
3. Các thuộc tính bắt buộc: tài khoản, currency, amount, beneficiary, value date và loại giao dịch.
4. Thời gian và cửa sổ xử lý theo rail để giải quyết trường hợp reference không đầy đủ.
5. Kiểm tra thủ công có bằng chứng khi không thể match tự động.

Không nên dùng fuzzy matching chỉ dựa vào số tiền và timestamp để tự động hạch toán hoặc đóng exception. Fuzzy match có thể tạo ứng viên để người có thẩm quyền xem xét, nhưng không đủ căn cứ tự động ghi Nợ/Có.

### 4.2. Trường bắt buộc phải khớp

| Trường | Kiểm tra |
|---|---|
| Reference | Có liên kết đến cùng instruction/payment/journal hoặc mapping được xác nhận |
| Currency | Đồng tiền nguyên tệ phải đúng; quy đổi khác currency cần có rate và amount tương ứng |
| Amount | So sánh gross/net theo phí, partial, FX, rounding và quy tắc tuyến |
| Debit/Credit direction | Đúng chiều tiền đi/tiền đến và đúng tài khoản |
| Source/destination | Đúng tài khoản nguồn, beneficiary hoặc clearing account |
| Value date | Khớp hoặc nằm trong cửa sổ ngày được phép theo rail/hợp đồng |
| Transaction type | Không ghép payment transfer với fee/interest/chargeback không cùng loại |
| Status | Trạng thái của ba lớp tương thích theo mapping trạng thái |

### 4.3. Amount gross, net và phí

Payment có thể là số tiền gross của khách hàng, số tiền net sau phí, hoặc amount gửi qua clearing. Phải biết phí được thu riêng, khấu trừ từ beneficiary hay thu bởi ngân hàng trung gian. Ví dụ khách hàng bị ghi Nợ 10.010.000 VND, trong đó principal tương đương 10.000.000 VND và phí 10.000 VND; payment principal chỉ là 10.000.000 VND. Không báo lệch 10.000 VND nếu hai thành phần đã được định nghĩa và hạch toán riêng.

### 4.4. Tolerance

Tolerance là sai số cho phép khi so sánh một số trường, ví dụ do làm tròn, phí đối tác hoặc chênh lệch thời điểm. Không đặt một ngưỡng tolerance chung cho mọi đồng tiền/loại giao dịch. Mỗi tolerance phải nêu:

- Trường nào được phép lệch.
- Nguyên nhân hợp lệ của sai lệch.
- Đơn vị tiền và mức tối đa.
- Ai phê duyệt cấu hình.
- Khi vượt ngưỡng thì tạo exception nào.
- Có được tự động ghi nhận chênh lệch hay chỉ đánh dấu để điều tra.

Không dùng tolerance để che thiếu tiền, ghi Nợ trùng hoặc sai beneficiary. Chênh lệch principal không được bỏ qua chỉ vì nhỏ nếu nó làm sai nghĩa vụ hoặc quyền của khách hàng.

### 4.5. Cửa sổ thời gian

Thời gian tạo instruction, posting, gửi payment, settlement và statement có thể khác nhau. Matching phải dùng cửa sổ theo từng rail và cutoff. Một payment đến statement ngày D+1 có thể khớp instruction ngày D nếu value date/reference tương ứng. Không ghép hai giao dịch gần nhau chỉ vì cùng số tiền và cùng tài khoản.

## 5. Đối soát lệnh chuyển tiền với bút toán

Đối với chuyển tiền, cần xác nhận lệnh được phép thực hiện, số tiền khách hàng bị ghi Nợ, tài khoản clearing/Nostro được ghi nhận và payment có kết quả tương ứng.

### 5.1. Chuyển khoản nội bộ

Khách hàng chuyển 20.000.000 VND từ tài khoản A sang tài khoản B cùng ngân hàng. Khi thực hiện thành công, journal minh họa:

| Tài khoản | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Tiền gửi khách hàng A | 20.000.000 | |
| Tiền gửi khách hàng B | | 20.000.000 |
| **Tổng** | **20.000.000** | **20.000.000** |

Đối soát phải xác nhận instruction có đúng tài khoản A/B, amount/currency; journal có đủ debit và credit; hai số dư thay đổi đúng; payment rail bên ngoài không bị tạo nhầm. Nếu chỉ có debit A mà thiếu credit B, đây là exception cần xử lý ngay, không được đóng vì tổng GL toàn ngân hàng vẫn cân bằng nhờ giao dịch khác.

### 5.2. Chuyển khoản liên ngân hàng

Ví dụ ngân hàng ghi Nợ khách hàng 50.000.000 VND và ghi Có phải trả clearing:

| Tài khoản | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Tiền gửi khách hàng | 50.000.000 | |
| Phải trả chuyển tiền/clearing | | 50.000.000 |
| **Tổng** | **50.000.000** | **50.000.000** |

Khi thanh toán qua tài khoản clearing/Nostro, ghi giảm payable và giảm tài sản tiền thanh toán theo sơ đồ kế toán. Đối soát cần chứng minh:

- Instruction đã được xác thực/phê duyệt và đủ điều kiện.
- Debit khách hàng đúng số tiền/đồng tiền/phí.
- Payment gửi đúng beneficiary và đúng rail.
- Clearing/đối tác đã accepted/settled hay trả lại.
- Clearing payable đã được tất toán đúng khi tiền rời tài khoản thanh toán.

### 5.3. Lệnh bị từ chối trước khi ghi Nợ

Nếu lệnh bị từ chối trước posting, không được có debit customer hoặc payment settlement. Nếu đã tạo reservation, phải có release event. Nếu có debit tạm/clearing pending do thiết kế sản phẩm, phải xác định bút toán nào được đảo khi từ chối cuối cùng.

### 5.4. Lệnh bị từ chối sau khi ghi Nợ

Nếu debit đã posted nhưng payment bị NAK/rejected cuối, ngân hàng phải ghi nhận khoản phải trả/tiền hoàn và thực hiện credit customer theo quy trình. Cần đối chiếu số tiền hoàn với debit gốc, phí có được hoàn không, ngày giá trị và trạng thái clearing. Không chỉ đổi instruction thành Rejected mà bỏ lại debit trong tài khoản khách hàng.

### 5.5. Lệnh đã gửi nhưng chưa có kết quả

Nếu payment đã gửi nhưng chưa có ACK/settlement cuối, giữ trạng thái pending/unknown theo mapping. Debit customer và clearing payable có thể vẫn tồn tại. Không gửi payment mới bằng reference khác và không giải phóng hold/ghi Có khách hàng khi chưa xác minh tiền đã đi hay chưa.

## 6. Đối soát trạng thái phê duyệt với ghi sổ

Phê duyệt là điều kiện cho phép thực hiện, còn journal là bằng chứng ghi nhận tác động tài chính. Đối soát phải bảo đảm không có debit/settlement cho lệnh chưa đủ phê duyệt, trừ trường hợp sản phẩm được thiết kế có quyền tự động thực hiện và rule quyết định đã được lưu.

### 6.1. Lệnh chưa đủ quorum nhưng đã có debit

Đây là ngoại lệ nghiêm trọng nếu ma trận yêu cầu đủ chữ ký trước khi thực hiện. Kiểm tra approval log, instruction version, user role tại thời điểm ký, rule decision và journal timestamp. Không sửa approval history để làm như lệnh đã được duyệt từ trước.

### 6.2. Lệnh đã approved nhưng không có journal/payment

Có thể lệnh còn chờ thực hiện, hết điều kiện số dư/hạn mức hoặc bị hold. Không phải mọi lệnh approved đều phải có journal ngay lập tức. Đối soát cần xác định SLA và trạng thái trung gian, sau đó phân biệt chậm xử lý với thiếu posting.

### 6.3. Phê duyệt gắn sai version

Nếu beneficiary hoặc amount thay đổi sau khi duyệt, approval cũ có thể không còn áp dụng. Đối soát cần so sánh version/hash nội dung đã duyệt với version được ghi sổ và gửi payment. Nếu khác trường trọng yếu, mở exception và đánh giá liệu có cần hold/recall/điều chỉnh.

### 6.4. Người phê duyệt bị thu hồi quyền

Đánh giá quyền tại thời điểm phê duyệt và quy tắc hiệu lực sau khi thu hồi. Không chỉ nhìn trạng thái user hiện tại để kết luận mọi approval trước đó không hợp lệ. Nếu có dấu hiệu compromise, cần rà soát các lệnh liên quan và chuyển đơn vị có thẩm quyền.

## 7. Phân biệt retry cùng lệnh và hai lệnh độc lập

Đây là kiểm soát trọng yếu của đối soát. Retry là một lần gửi lại cùng ý định giao dịch do timeout, mất ACK hoặc lỗi kết nối. Hai lệnh độc lập là hai chỉ thị riêng, dù có thể cùng tài khoản nguồn, cùng beneficiary, cùng số tiền và thời điểm gần nhau.

| Tình huống | Dấu hiệu nhận diện | Kết quả đối soát |
|---|---|---|
| Retry cùng instruction | Cùng instruction ID/idempotency key, cùng payload/version | Liên kết attempt vào lệnh gốc; chỉ một tác động tài chính |
| Retry cùng payment | Cùng payment ID/reference, cùng amount/currency/beneficiary | Tra cứu payment gốc; không tạo debit/settlement thứ hai |
| Cùng ID nhưng payload khác | Amount, currency, account hoặc beneficiary thay đổi | Conflict; không ghi đè, không tự tạo giao dịch mới |
| Hai lệnh độc lập | Hai instruction ID và hai chỉ thị riêng, mỗi lệnh có approval/rule record riêng | Đối soát từng lệnh; có thể có hai debit hợp lệ |
| Hai lệnh cùng beneficiary/cùng amount | ID riêng, hai invoice/mandate hoặc chỉ thị riêng | Không tự gộp; xác minh tính độc lập và xử lý riêng |
| Một lệnh chia thành nhiều installment | Một instruction/contract, installment sequence riêng | Đối soát từng phần và tổng nghĩa vụ |
| Một lệnh có nhiều message attempt | Nhiều message ID nhưng cùng payment gốc | Một payment; nhiều attempt chỉ là dấu vết kỹ thuật |

### 7.1. Ví dụ retry cùng lệnh

Khách hàng tạo TRF-7001 chuyển 30.000.000 VND. Ngân hàng đã gửi payment nhưng ứng dụng timeout trước khi hiển thị kết quả. Kênh gửi lại yêu cầu với cùng instruction ID và idempotency key. Hệ thống phải tra cứu TRF-7001, liên kết attempt mới vào lệnh cũ và trả trạng thái hiện tại. Nếu payment đã settled, chỉ có một debit 30 triệu và một settlement; nếu đang UNKNOWN, giữ UNKNOWN và tra soát cùng reference.

Đối soát phải phát hiện nếu journal có hai debit 30 triệu cùng tham chiếu một instruction/payment gốc. Khi đó mở exception duplicate posting, giữ cả hai dòng gốc để điều tra và chỉ thực hiện reversal/credit sau phê duyệt.

### 7.2. Ví dụ hai lệnh độc lập cùng trừ tiền

Doanh nghiệp tạo TRF-7001 chuyển 30.000.000 VND cho nhà cung cấp A và TRF-7002 chuyển 30.000.000 VND cho nhà cung cấp B. Hai lệnh có ID riêng, nội dung riêng và đủ phê duyệt. Nếu tài khoản có đủ số dư/hạn mức, hai khoản debit tổng 60.000.000 VND là hợp lệ. Đối soát phải ghép từng debit/payment với đúng instruction; không đánh dấu khoản thứ hai là duplicate chỉ vì amount và tài khoản nguồn giống nhau.

### 7.3. Hai lệnh độc lập cùng beneficiary và cùng amount

Một doanh nghiệp có thể thanh toán hai hóa đơn cùng giá trị cho cùng nhà cung cấp. Nếu hai instruction ID riêng và có hai invoice/reference riêng, đây có thể là hai nghĩa vụ hợp lệ. Hệ thống có thể cảnh báo giao dịch tương tự, nhưng không được tự gộp hoặc bỏ một payment chỉ dựa trên amount, beneficiary và timestamp.

### 7.4. Retry có payload thay đổi

Nếu cùng idempotency key nhưng amount hoặc beneficiary thay đổi, không được xem là retry hợp lệ. Đây là xung đột dữ liệu hoặc hành động sửa lệnh. Cần từ chối request xung đột, lưu cả payload nhận được và yêu cầu sửa theo version/lệnh mới có phê duyệt phù hợp.

### 7.5. Một instruction sinh nhiều payment hợp lệ

Một nghĩa vụ có thể được thanh toán từng phần hoặc qua nhiều đợt nếu hợp đồng/sản phẩm cho phép. Khi đó phải có installment/partial sequence và tổng số tiền đã thanh toán không vượt nghĩa vụ. Không coi mọi trường hợp một instruction có nhiều payment là duplicate; cần kiểm tra cardinality được phép.

## 8. Các kiểu lệch giữa lệnh, journal và payment

Mỗi kiểu lệch cần có mã exception, mức độ ưu tiên, owner và điều kiện đóng. Không nên gom tất cả vào một trạng thái mismatch.

| Mã/loại lệch | Biểu hiện | Nguyên nhân có thể | Hành động đầu tiên |
|---|---|---|---|
| Missing journal | Có instruction hợp lệ nhưng không có journal tương ứng | Chưa đến bước posting, lỗi ghi sổ, batch trễ | Kiểm tra trạng thái, SLA, posting event và GL |
| Orphan journal | Có journal nhưng không tìm thấy instruction | Bút toán hệ thống, điều chỉnh hợp lệ, mapping lỗi hoặc posting trái phép | Xác định loại journal và reference nguồn; không tự xóa |
| Missing payment | Có debit/clearing payable nhưng không có payment | Chưa gửi, lỗi tạo payment, message bị giữ | Kiểm tra payment hub và message log |
| Orphan payment | Có payment/statement line nhưng không tìm thấy journal/instruction | Dữ liệu đối tác về trước, mapping thiếu hoặc giao dịch ngoài hệ thống | Tra cứu bank reference và tài khoản clearing |
| Amount mismatch | Amount journal khác instruction/payment | Fee, partial, FX, rounding, sai dữ liệu | Tách principal/fee/partial/FX; kiểm tra tolerance |
| Currency mismatch | Currency không khớp | Sai mapping, quy đổi chưa khai báo, sai tài khoản | Xác định currency gốc/đích/settlement và rate |
| Direction mismatch | Debit/credit ngược chiều | Mapping GL sai hoặc lỗi posting | Kiểm tra journal lines và payment direction |
| Status mismatch | Instruction settled nhưng payment pending hoặc ngược lại | Đồng bộ trễ, trạng thái mapping sai, thiếu message | Tra cứu trạng thái nguồn có thẩm quyền |
| Duplicate debit | Một instruction có nhiều debit không hợp lệ | Retry tạo bút toán mới, xử lý lặp | Xác minh ID/attempt và mở case duplicate |
| Duplicate payment | Nhiều payment thực hiện cùng một nghĩa vụ | Retry bằng ID mới hoặc gửi lại message sai | Tra cứu bank reference/clearing và chặn thanh toán tiếp |
| Missing credit | Có debit nguồn nhưng thiếu credit đích/clearing đối ứng | Lỗi posting hoặc settlement chưa hoàn tất | Xác định bút toán đối ứng còn pending hay thiếu |
| Timing difference | Các lớp ghi nhận ở ngày khác nhau | Cutoff, batch settlement, value date | Áp dụng cửa sổ thời gian theo rail |
| Unmatched fee | Statement có phí không gắn được payment | Phí ngân hàng trung gian hoặc phí batch | Tra cứu fee schedule, advice và phân bổ |
| Suspense aging | Khoản treo chưa được giải quyết | Thiếu reference, chờ đối tác hoặc owner | Gán owner, deadline và bước tra soát |

### 8.1. Missing journal không phải lúc nào cũng là lỗi

Nếu instruction còn Pending approval, Approved/Ready hoặc chưa đến thời điểm thực hiện, không có journal có thể là đúng. Nếu instruction đã Settled nhưng không có debit/credit bắt buộc, đây là lệch cần điều tra. Phải đối chiếu trạng thái dự kiến với SLA và quy tắc ghi sổ.

### 8.2. Orphan journal cần phân loại

Journal có thể là phí định kỳ, lãi, bút toán revaluation, điều chỉnh, reversal hoặc giao dịch hệ thống không có customer instruction trực tiếp. Trước khi kết luận orphan, xác định nguồn nghiệp vụ hợp lệ và reference batch/contract. Nếu không có căn cứ, giữ exception và escalation.

### 8.3. Amount mismatch cần phân rã

So sánh gross debit, principal payment, fee, tax, FX conversion, rounding và amount thực nhận. Một chênh lệch có giải thích hợp lệ cần được liên kết thành các thành phần. Không tự điều chỉnh principal để khớp net amount khi phí được ghi riêng.

### 8.4. Status mismatch cần xác định nguồn trạng thái cuối

Kênh có thể hiển thị Processing, core banking có Posted, payment hub có Sent và clearing chưa Settled. Đây có thể là trạng thái trung gian hợp lệ. Mapping trạng thái phải xác định nguồn nào có quyền kết luận accepted, settled, returned hoặc failed cho từng rail.

## 9. Đối soát bút toán kép và số dư tài khoản

Đối soát không chỉ kiểm tra journal có tồn tại mà còn xác nhận bút toán cân bằng, đúng tài khoản, đúng chiều, đúng đồng tiền và đúng tác động đến số dư.

### 9.1. Cân bằng journal

Với journal đơn tệ:

\[
\sum Debit = \sum Credit
\]

Với journal đa tiền tệ, kiểm tra cân bằng theo đồng tiền chức năng và quy tắc journal; đồng thời đối chiếu số tiền nguyên tệ theo từng currency. Không cộng trực tiếp các amount nguyên tệ khác nhau.

### 9.2. Kiểm tra tài khoản nguồn và đích

Với chuyển khoản nội bộ, debit source phải có credit destination tương ứng. Với chuyển khoản liên ngân hàng, debit customer thường nối với clearing payable/settlement account, sau đó payable được tất toán bằng dòng tiền Nostro/clearing. Với thu nợ, debit tiền gửi khách hàng phải phân bổ đúng vào gốc, lãi, phí hoặc khoản quá hạn theo waterfall.

### 9.3. Số dư sổ cái và số dư khả dụng

Số dư khả dụng có thể giảm bởi reservation trước khi có debit posted. Đối soát phải tách:

- Ledger balance: số dư đã ghi sổ.
- Active holds/reservations: khoản đang giữ nhưng chưa ghi Nợ cuối.
- Restricted/frozen amount: số tiền bị hạn chế theo trạng thái tài khoản/pháp lý.
- Available balance: số tiền được phép sử dụng theo quy tắc sản phẩm.

Không cộng reservation vào ledger debit nếu reservation chỉ nằm ngoài sổ cái. Khi reservation chuyển thành debit, phải loại bỏ reservation tương ứng để không giảm available hai lần.

### 9.4. Hạn mức

Hạn mức giao dịch/ngày có thể được quản lý theo reserved và consumed. Khi lệnh pending giữ hạn mức, phần đó phải được trừ khỏi available limit. Khi lệnh settled, chuyển reserved sang consumed; khi lệnh hủy/expire hợp lệ, release reserved. Không tính một giao dịch vừa reserved vừa consumed thành hai lần sử dụng.

### 9.5. Bút toán đảo và điều chỉnh

Bút toán đảo phải tham chiếu journal gốc, số tiền, currency, reason code và người phê duyệt. Điều chỉnh khác với reversal: adjustment có thể chỉ sửa một thành phần hoặc ghi nhận khoản chênh lệch được phê duyệt. Không xóa journal gốc hoặc sửa lịch sử để làm báo cáo khớp.

## 10. Đối soát theo kết quả payment và clearing

Kết quả payment phải được đối chiếu theo rail, trạng thái, message reference, amount/currency và statement. Một lệnh có thể đã được gửi nhưng chưa accepted; accepted nhưng chưa settled; settled nhưng statement về chậm; hoặc returned sau khi đã ghi nhận ban đầu.

### 10.1. Sent

Sent chỉ cho biết thông điệp đã được gửi từ hệ thống ngân hàng. Cần kiểm tra ACK/NAK và phản hồi đối tác. Nếu không có ACK, không tự kết luận đối tác chưa nhận; tra cứu message status và dùng cơ chế query/trace phù hợp.

### 10.2. Accepted

Accepted thường là đối tác/clearing đã tiếp nhận lệnh ở bước quy định. Tùy rail, trạng thái này có thể vẫn chờ settlement hoặc xác nhận người thụ hưởng. Không chuyển thành Settled chỉ dựa trên ACK tiếp nhận.

### 10.3. Settled

Settled phải có bằng chứng phù hợp với rail: settlement report, clearing statement, Nostro movement, bank confirmation hoặc trạng thái cuối có thẩm quyền. Cần đối chiếu số tiền gộp/ròng, phí, ngày giá trị và currency.

### 10.4. Rejected/NAK

Nếu payment bị từ chối cuối cùng, xác định debit customer đã posted chưa. Nếu chưa posted, không cần refund; nếu đã posted, cần bút toán hoàn/đảo theo quy trình và kiểm tra clearing payable. Lý do từ chối cần được mapping sang mã nghiệp vụ có thể giải thích.

### 10.5. Returned

Payment có thể settled ban đầu rồi bị return. Return là sự kiện mới có reference gốc, số tiền, currency, reason và ngày giá trị. Nếu trả một phần, chỉ phần được trả làm giảm nghĩa vụ đã thanh toán; phần còn lại vẫn giữ trạng thái đã settlement.

### 10.6. Partial settlement

Nếu payment 100 triệu chỉ settlement 60 triệu, outstanding còn 40 triệu hoặc được xử lý theo quy tắc partial của rail. Không đóng toàn bộ instruction như đã hoàn tất nếu chưa có căn cứ. Nếu một payment được tách thành hai settlement lines, phải liên kết cả hai với cùng payment/instruction.

## 11. Khoản treo và suspense account

Khoản treo được sử dụng khi ngân hàng đã có dòng tiền/bút toán nhưng chưa đủ thông tin để phân loại hoặc ghép với nghĩa vụ cuối cùng. Suspense không phải nơi chứa chênh lệch vô thời hạn.

### 11.1. Khi nào cần suspense

- Nostro có dòng tiền về nhưng thiếu payment reference.
- Clearing statement có amount tổng hợp chưa phân bổ được cho từng instruction.
- Debit/credit đã ghi nhận nhưng đối tác trả về thiếu thông tin.
- Khoản tiền nhận không xác định được beneficiary/account.
- Chênh lệch statement cần tra soát trước khi phân bổ.

### 11.2. Quy tắc quản lý suspense

Mỗi khoản treo cần có:

- Suspense ID và journal/statement reference gốc.
- Amount, currency, debit/credit direction và value date.
- Nguồn tiền, đối tác, rail và dữ liệu còn thiếu.
- Owner chịu trách nhiệm và đơn vị hỗ trợ.
- Ngày tạo, tuổi khoản treo, SLA và escalation date.
- Hành động tra soát đã thực hiện và phản hồi nhận được.
- Căn cứ phân bổ/hoàn/điều chỉnh và người phê duyệt.

### 11.3. Không tự phân bổ theo số tiền giống nhau

Nếu có hai lệnh cùng amount, một dòng Nostro không có reference không thể tự động gán cho một trong hai chỉ vì số tiền bằng nhau. Cần bank reference, value date, counterparty, statement detail hoặc xác nhận đối tác. Nếu chưa đủ bằng chứng, giữ suspense và tiếp tục tra soát.

### 11.4. Aging và escalation

Phân nhóm khoản treo theo tuổi và mức độ ảnh hưởng: trong ngày, quá cutoff, qua ngày, quá SLA rail, hoặc ảnh hưởng số dư khách hàng. Khoản treo liên quan tiền khách hàng, ghi Nợ không có đối ứng hoặc nguy cơ duplicate phải được ưu tiên. Quy định thời hạn cụ thể theo chính sách và tuyến thanh toán; không dùng một số ngày chung cho mọi loại.

### 11.5. Đóng suspense

Chỉ đóng khi có căn cứ phân bổ vào tài khoản đúng, trả lại tiền, ghi nhận phí/chênh lệch hợp lệ hoặc điều chỉnh được phê duyệt. Sau khi đóng, phải đối chiếu số dư suspense và liên kết journal gốc với journal giải quyết. Không đóng bằng bút toán chuyển sang một tài khoản treo khác mà không thay đổi owner/deadline.

## 12. Đối soát phí, thuế và chênh lệch

Một số tiền bị lệch giữa instruction và statement có thể do phí, thuế, FX hoặc rounding. Cần tách từng thành phần và đối chiếu với biểu phí/hợp đồng.

| Thành phần | Cần đối chiếu | Cách hạch toán/giải thích |
|---|---|---|
| Transfer fee | Biểu phí, amount, currency, người chịu phí | Dòng phí riêng hoặc component theo thiết kế |
| Intermediary fee | Statement/advice ngân hàng trung gian | Chi phí ngân hàng hoặc khoản thu khách hàng theo điều khoản |
| Beneficiary bank fee | Số tiền beneficiary thực nhận và phí bị khấu trừ | Không nhầm net received với principal gửi |
| Tax/withholding | Căn cứ thuế, rate, currency, ngày áp dụng | Tách nghĩa vụ thuế và doanh thu phí |
| FX difference | Currency pair, rate type, timestamp, carrying amount | Tài khoản FX gain/loss theo chính sách |
| Rounding | Currency precision, cách làm tròn và residual | Tài khoản rounding hoặc phân bổ theo quy tắc |
| Value-date difference | Posting/value/settlement date | Xác định chênh lệch thời gian, lãi hoặc cut-off |

### 12.1. Phí bị khấu trừ khỏi beneficiary

Khách hàng có thể bị ghi Nợ 1.000 USD nhưng beneficiary chỉ nhận 985 USD do phí 15 USD theo chỉ thị BEN hoặc phí ngân hàng trung gian. Đối soát cần biết 1.000 USD là principal gửi, 15 USD là fee, và 985 USD là net received. Không tự coi thiếu 15 USD là payment thất bại nếu quy tắc phí cho phép khấu trừ.

### 12.2. Phí ghi riêng

Nếu khách hàng bị ghi Nợ 1.010.000 VND, trong đó principal 1.000.000 và fee 10.000, journal phải có hai thành phần hoặc có cách phân loại tương đương. Payment ra ngoài chỉ là principal theo lệnh. Đối soát tổng cần cộng principal và fee đúng tài khoản, không so gross debit với payment amount mà không phân rã.

### 12.3. Chênh lệch tỷ giá

Với giao dịch đa tiền tệ, amount nguyên tệ và functional amount có thể khác nhau do rate type/date. Đối soát phải kiểm tra quote/deal rate, accounting rate, settlement rate và closing rate theo mục đích. Không dùng FX gain/loss để che sai currency, sai amount hoặc debit trùng.

### 12.4. Rounding

Sai lệch nhỏ do làm tròn chỉ được chấp nhận nếu tolerance đã được phê duyệt cho currency/product. Lưu amount trước/sau rounding và cách tính. Không dùng tolerance để bỏ qua khoản thiếu tiền có tính chất trọng yếu hoặc sai beneficiary.

## 13. Đối soát giao dịch thẻ, ATM và giao dịch theo batch

Không phải mọi payment đều có một instruction chuyển khoản đơn lẻ. Giao dịch thẻ có authorization, clearing, presentment, settlement, refund/chargeback; ATM có authorization, dispense/retract và cash balancing; batch có thể gộp nhiều giao dịch.

### 13.1. Thẻ: authorization và clearing

Authorization có thể tạo hold trên available balance/credit limit nhưng chưa tạo debit cuối. Clearing/presentment mới xác định amount được quyết toán theo quy tắc scheme. Đối soát phải nối authorization reference với clearing reference, merchant, terminal, currency, amount và trạng thái capture.

Nếu authorization 2.000.000 VND và clearing 2.000.000 VND, đây là hai giai đoạn của cùng một giao dịch. Không tính hai lần debit. Nếu clearing khác amount, kiểm tra partial capture, incremental authorization, tip, currency conversion và rule scheme.

### 13.2. Thẻ: refund và chargeback

Refund từ merchant và chargeback là các sự kiện khác nhau. Cần đối chiếu transaction gốc, refund reference, dispute case, reason code, amount, currency và kết quả scheme. Không ghi Có khách hàng hai lần nếu merchant refund và chargeback cùng hoàn một nghĩa vụ.

### 13.3. ATM

Đối soát ATM nối instruction/authorization, switch message, ATM journal, dispense/retract, cassette totals, cash balancing và debit customer. Nếu hệ thống ghi Nợ 5 triệu nhưng máy chỉ nhả 3 triệu, phải xác minh số tiền thực dispense và retract; khi xác nhận thiếu 2 triệu, ghi điều chỉnh/credit theo phê duyệt và tham chiếu giao dịch gốc.

### 13.4. Batch payment

Một file/batch có thể chứa nhiều instruction. Cần đối chiếu batch ID, file hash/control total, số lượng record, tổng debit/credit, từng item status và reject list. Một batch được accepted không có nghĩa mọi item đều settled. Item reject phải được xử lý riêng; không retry toàn batch nếu một số item đã thành công.

### 13.5. Net settlement

Một rail có thể quyết toán theo net amount tổng hợp nhiều giao dịch. Khi đó statement line tổng hợp không bằng từng instruction. Cần đối chiếu danh sách constituent transactions, tổng gross, fee, return và net settlement. Không phân bổ net settlement bằng cách tùy ý chia theo amount nếu thiếu file chi tiết.

## 14. Đối soát giao dịch định kỳ, thu nợ và phân bổ

Giao dịch định kỳ và thu nợ có thể phát sinh theo lịch mà không có thao tác người dùng tại từng kỳ. Đối soát cần nối mandate/schedule với từng lần thực hiện và cách phân bổ số tiền.

### 14.1. Standing order

Standing order là chỉ thị định kỳ của khách hàng. Mỗi kỳ tạo một execution instance với ngày đến hạn, amount và trạng thái riêng, liên kết mandate gốc. Retry của cùng kỳ không được tạo thêm lần ghi Nợ; kỳ kế tiếp là giao dịch độc lập dù amount giống nhau.

### 14.2. Direct debit

Đối chiếu mandate, creditor ID, collection reference, amount, ngày thu, debit account, clearing result và return reason. Nếu mandate đã bị hủy có hiệu lực trước kỳ thu, kiểm tra tính hợp lệ của lần thu. Return của direct debit phải liên kết với collection gốc và điều chỉnh số dư theo quy tắc.

### 14.3. Thu nợ khoản vay

Một khoản thu có thể được phân bổ vào phí, lãi trong hạn, lãi quá hạn, gốc đến hạn và gốc quá hạn theo waterfall. Đối soát phải xác nhận tổng tiền ghi Nợ khách hàng bằng tổng các allocation lines cộng/trừ thành phần hợp lệ. Không chỉ đối chiếu tổng debit với tổng dư nợ giảm; cần kiểm tra từng bucket và ngày giá trị.

### 14.4. Thu một phần

Nếu khách hàng chỉ có đủ tiền trả một phần, hệ thống phải ghi nhận số tiền thực thu, allocation theo waterfall và dư nợ còn lại. Retry cùng collection ID không được phân bổ lần hai. Hai kỳ thu riêng có collection ID khác nhau là hai nghĩa vụ độc lập.

### 14.5. Reversal thu nợ

Nếu khoản thu bị trả lại hoặc ghi nhầm, reversal phải đảo đúng các allocation lines gốc theo chính sách. Nếu dư nợ đã giảm và lãi đã được tính lại, cần cập nhật lại lịch trả nợ, DPD và số tiền đến hạn theo ngày hiệu lực. Không chỉ ghi Có tài khoản khách hàng mà bỏ qua điều chỉnh loan subledger.

## 15. Đối soát giao dịch đa tiền tệ

Với giao dịch đa tiền tệ, đối soát phải giữ amount nguyên tệ và functional amount riêng. Một giao dịch có thể ghi Nợ VND, gửi USD và ghi Có Nostro USD; tỷ giá và phí phải được lưu để giải thích sự khác nhau.

### 15.1. Đối chiếu nguyên tệ

So sánh amount/currency của instruction, payment và statement theo từng chặng. Nếu beneficiary nhận net amount khác principal, phân tích fee/FX/partial. Không cộng các amount VND và USD trực tiếp.

### 15.2. Đối chiếu functional amount

Kiểm tra accounting rate, rate source, timestamp, value date và rounding. Tổng functional debit/credit phải cân bằng theo journal và chính sách kế toán. Nếu settlement diễn ra ngày khác booking, phần realized FX difference phải được xác định riêng.

### 15.3. Partial settlement ngoại tệ

Nếu nghĩa vụ 1.000 USD chỉ thanh toán 600 USD, outstanding còn 400 USD. Phần 600 USD được đối soát với Nostro/statement và carrying amount tương ứng; 400 USD còn lại tiếp tục theo dõi. Không đóng obligation chỉ vì đã có một settlement line.

### 15.4. Return ngoại tệ

Nếu 1.000 USD bị return nhưng ngân hàng chỉ nhận 985 USD do phí 15 USD, cần ghi nhận tiền thực nhận 985 USD, phí 15 USD và phần nghĩa vụ/claim còn lại theo hợp đồng. Không ghi nhận 1.000 USD đã về Nostro nếu statement chỉ có 985 USD.

## 16. Đối soát cuối ngày

Đối soát cuối ngày cần xác định những giao dịch đã hoàn tất, những khoản còn trên đường thanh toán, những khoản treo và những sai lệch phải xử lý. Không nhất thiết mọi giao dịch phải settled trong ngày tạo lệnh; nhưng mọi giao dịch chưa hoàn tất phải có trạng thái, owner và deadline.

### 16.1. Các tập dữ liệu cần chốt

- Danh sách instruction được tạo/gửi/phê duyệt/thực hiện trong ngày.
- Danh sách journal posted/reversed/adjusted và số dư đầu/cuối.
- Danh sách payment sent/accepted/settled/rejected/returned/unknown.
- Reservation/hold được tạo, chuyển thành debit hoặc giải phóng.
- Statement clearing/Nostro/Vostro và thông báo đối tác.
- Phí, thuế, FX difference, rounding và các dòng net settlement.
- Danh sách suspense, orphan, unmatched và exception còn mở.

### 16.2. Quy tắc cutoff

Cutoff phải được định nghĩa theo hệ thống và rail: thời điểm tạo lệnh, thời điểm ghi sổ, ngày giá trị và thời điểm settlement. Lệnh tạo trước cutoff nhưng gửi sau cutoff có thể settlement ngày kế tiếp. Statement đối tác có thể đến sau giờ đóng sổ. Báo cáo phải phân biệt timing difference hợp lệ với missing transaction.

### 16.3. Tổng hợp theo tài khoản và đồng tiền

Với từng tài khoản/đồng tiền, đối chiếu:

\[
Closing\ Balance = Opening\ Balance + Posted\ Credits - Posted\ Debits + Valid\ Adjustments
\]

Số dư khả dụng được tính riêng theo hold, restricted amount và hạn mức thấu chi đủ điều kiện. Không đưa giao dịch pending vào ledger balance nếu chưa posted; không bỏ qua reservation khi tính available balance.

### 16.4. Tổng hợp clearing và Nostro

Đối chiếu opening balance, debit, credit, fee, settlement, return và closing balance theo từng đồng tiền/tài khoản. Các dòng statement chưa match phải có reference, amount, value date, counterparty và owner. Các payment đã sent nhưng chưa xuất hiện trên statement phải nằm trong outstanding list.

### 16.5. Báo cáo exception cuối ngày

Mỗi exception tối thiểu cần có:

- Exception ID và loại mismatch.
- Instruction ID/payment ID/journal ID/statement reference.
- Customer/account, amount/currency và value date.
- Trạng thái từng lớp và trường không khớp.
- Số tiền đã ghi Nợ/Có, amount đã settlement và outstanding.
- Hold/reservation/suspense liên quan.
- Nguyên nhân sơ bộ, owner, ngày tạo, tuổi exception và deadline.
- Hành động tiếp theo, escalation và quyết định phê duyệt nếu cần.

### 16.6. Điều kiện đóng ngày

Có thể đóng batch ngày khi các tổng kiểm soát cân bằng, mọi chênh lệch được phân loại, các khoản chưa settlement được carry forward đúng, suspense có owner/deadline, không còn debit/credit trùng chưa xử lý và báo cáo cuối ngày được người có thẩm quyền xác nhận. Đóng ngày không có nghĩa mọi exception đã được giải quyết; exception còn mở phải được chuyển sang kỳ sau với đầy đủ tham chiếu.

## 17. Xử lý giao dịch UNKNOWN

UNKNOWN là trạng thái cần quản lý riêng khi không thể xác định kết quả cuối từ phản hồi hiện có. Timeout không chứng minh payment thất bại; ACK tiếp nhận cũng không chứng minh settlement hoàn tất.

### 17.1. Các tình huống thường gặp

- Payment đã gửi nhưng không nhận ACK/NAK.
- Clearing đã tiếp nhận nhưng chưa có settlement report.
- Nostro có debit nhưng payment hub chưa cập nhật.
- Core banking đã debit khách hàng nhưng journal đối ứng chưa xuất hiện.
- Đối tác báo settled nhưng statement chưa về.
- Payment bị timeout trong khi retry đã tạo thêm message attempt.
- Return được gửi nhưng chưa được ghi nhận vào sổ khách hàng.

### 17.2. Quy tắc xử lý UNKNOWN

1. Giữ nguyên instruction ID, payment ID và reference gốc.
2. Xác định từng lớp đang ở trạng thái nào: instruction, journal, payment, clearing, Nostro.
3. Tra cứu transaction journal, message log, ACK/NAK, clearing report, statement và tài khoản.
4. Kiểm tra amount/currency, beneficiary, value date và debit/credit direction.
5. Không gửi lại payment bằng mã mới khi chưa xác định lệnh gốc chưa thực hiện.
6. Không ghi Có khách hàng hoặc giải phóng hold nếu tiền có thể đã đi và chưa có bằng chứng cuối.
7. Nếu thành công, cập nhật trạng thái gốc và hoàn tất các bút toán còn thiếu theo quy trình.
8. Nếu thất bại cuối, ghi nhận reject/return và hoàn tiền/giải phóng hold đúng một lần.
9. Nếu chưa rõ, giữ UNKNOWN, gán owner, age, SLA và thời điểm tra soát tiếp theo.

### 17.3. Tra soát khác retry

Tra soát là yêu cầu truy vấn trạng thái giao dịch gốc, dùng reference phù hợp với rail. Retry là gửi lại yêu cầu thực hiện. Khi chưa rõ kết quả, ưu tiên trace/query; không dùng payment instruction mới như một cách kiểm tra. Gửi retry chỉ khi quy tắc rail cho phép và trạng thái gốc đã được xác định an toàn.

### 17.4. UNKNOWN và số dư

Nếu khách hàng đã bị ghi Nợ, số tiền có thể đang nằm trong clearing payable hoặc đã rời Nostro. Không ghi Nợ lần hai. Nếu có reservation nhưng chưa debit, giữ hoặc giải phóng theo bằng chứng và chính sách; không giải phóng chỉ vì giao diện timeout. Nếu có payment thành công nhưng journal thiếu, tạo exception posting thiếu và ghi nhận theo quy trình có kiểm soát, không gửi payment mới.

## 18. Quản trị exception và phân quyền xử lý

Đối soát phải có quy trình xử lý ngoại lệ từ phát hiện đến đóng, với quyền rõ ràng cho người phân tích, người điều chỉnh và người phê duyệt.

| Vai trò | Trách nhiệm |
|---|---|
| Reconciliation analyst | Phân loại mismatch, kiểm tra evidence, đề xuất hướng xử lý |
| Payment operations | Tra cứu payment rail, message, clearing, return và đối tác |
| Core banking/ledger operations | Kiểm tra posting, account balance, reservation và journal |
| Treasury/nostro operations | Đối chiếu Nostro, FX, phí và settlement |
| Finance/accounting | Xác nhận GL, suspense, adjustment, reversal và cutoff |
| Fraud/AML/compliance | Xử lý cảnh báo liên quan gian lận/tuân thủ theo thẩm quyền |
| Approver/controller | Phê duyệt điều chỉnh, hoàn tiền, write-off hoặc giải phóng theo ma trận |
| Reconciliation manager | Theo dõi aging, SLA, escalation và xác nhận đóng batch |

### 18.1. Tách người phát hiện và người điều chỉnh

Người phát hiện mismatch có thể đề xuất bút toán nhưng không tự thực hiện điều chỉnh ngoài quyền được cấp. Các điều chỉnh có ảnh hưởng số dư khách hàng, doanh thu, suspense hoặc Nostro cần người phê duyệt theo hạn mức và loại nghiệp vụ.

### 18.2. Bằng chứng đóng exception

Một exception chỉ được đóng khi có bằng chứng như statement đối tác, clearing confirmation, journal reversal/adjustment, xác nhận khách hàng hoặc quyết định có thẩm quyền. Ghi chú đã kiểm tra mà không có reference/bằng chứng không đủ để đóng exception tài chính.

### 18.3. Escalation

Escalation phụ thuộc giá trị, tuổi, tác động khách hàng, rủi ro gian lận, nguy cơ thanh toán trùng và deadline rail. Exception liên quan debit không có payment, payment đã settled nhưng thiếu journal, debit trùng hoặc tiền khách hàng bị treo phải ưu tiên cao. Ngưỡng tiền và SLA phải theo chính sách hiện hành.

### 18.4. Điều chỉnh và reversal

Trước khi ghi bút toán điều chỉnh, xác định transaction gốc, số tiền/currency, tài khoản, nguyên nhân, số tiền đã được ghi nhận và tác động đến các lớp còn lại. Reversal phải có reference journal gốc; adjustment phải có reason code và approval. Sau điều chỉnh, chạy lại đối soát để xác nhận exception đã đóng và không tạo mismatch mới.

## 19. Tải cao, độ trễ và tính đúng của số dư

Khi có lượng lớn lệnh cùng lúc, đối soát có thể nhận dữ liệu từ nhiều hệ thống ở các thời điểm khác nhau. Hệ thống phải giữ chính xác liên kết, không tạo debit trùng và không đánh dấu settled trước khi có bằng chứng. Độ trễ hiển thị trạng thái có thể chấp nhận trong giới hạn SLA, nhưng không được làm sai số dư hoặc quyền lợi khách hàng.

### 19.1. Độ trễ cần theo dõi

- Thời gian từ instruction được tiếp nhận đến khi tạo transaction ID.
- Thời gian từ phê duyệt đến khi tạo journal/payment.
- Thời gian ghi Nợ/Có và cập nhật available balance.
- Thời gian gửi payment và nhận ACK/NAK.
- Thời gian clearing/settlement và nhận statement.
- Thời gian đồng bộ trạng thái giữa channel, core banking và payment hub.
- Thời gian phát hiện mismatch sau khi nguồn dữ liệu đến.
- Thời gian tạo exception, gán owner và hoàn tất tra soát.
- Thời gian chạy batch đối soát và xuất báo cáo cuối ngày.

Chỉ tiêu p95/p99 cần được xác định riêng cho luồng nội bộ, từng rail, loại giao dịch và khối lượng. Deadline thanh toán/cutoff của rail là ràng buộc nghiệp vụ; không kéo dài vì batch đối soát chạy chậm. Đối soát có thể chạy tăng dần trong ngày và tổng hợp cuối ngày, nhưng phải có cơ chế phát hiện giao dịch đến muộn.

### 19.2. Tính đúng khi nhiều lệnh cùng tài khoản

- Hai lệnh độc lập phải được kiểm tra số dư/hạn mức lũy kế trước khi ghi Nợ.
- Một retry cùng instruction/payment ID chỉ có một tác động tài chính.
- Reservation phải được tạo, chuyển thành debit hoặc giải phóng đúng một lần.
- Debit và credit của journal phải liên kết đúng instruction và đúng tài khoản.
- Không đánh dấu settled chỉ vì message đã sent/accepted nếu rail còn bước settlement.
- Không giải phóng hold cho payment UNKNOWN nếu có khả năng tiền đã đi.
- Payment settled nhưng thiếu journal phải tạo exception posting, không gửi payment lại.
- Hai payment độc lập phải có hai reference riêng và hai kết quả đối soát riêng.
- Partial settlement chỉ giảm outstanding theo amount thực settlement.
- Return/reversal chỉ tác động đúng phần và đúng giao dịch gốc.

### 19.3. Chống stale balance và ghi Nợ vượt số dư

Nếu nhiều lệnh cùng đọc số dư khả dụng trước khi ghi nhận, tổng debit có thể vượt số dư. Đối soát cuối ngày có thể phát hiện nhưng không được dùng làm biện pháp duy nhất để ngăn lỗi. Trước khi thực hiện, cần bảo đảm số dư/hạn mức được kiểm tra trên dữ liệu cập nhật và reservation được tính lũy kế. Nếu hai lệnh độc lập cùng hợp lệ nhưng tổng không đủ, phải xử lý theo thứ tự/ưu tiên được công bố; không tự chọn một lệnh để hủy mà không theo quy tắc.

### 19.4. Đối soát tăng dần và dữ liệu đến muộn

Có thể chạy matching liên tục khi instruction, journal và payment lần lượt đến. Kết quả match tạm thời phải phân biệt với kết quả final. Khi statement/return đến muộn, hệ thống cập nhật quan hệ và exception theo reference gốc, giữ lịch sử trạng thái. Không tạo exception mới trùng lặp mỗi lần batch chạy lại.

### 19.5. Idempotency của xử lý đối soát

Chạy lại cùng batch hoặc nhận lại cùng statement/message không được tạo thêm adjustment, refund, debit hoặc credit. Mỗi kết quả matching/adjustment cần có định danh xử lý; batch rerun phải nhận diện record đã xử lý, record mới và record thay đổi. Việc rerun không được ghi đè quyết định thủ công hoặc đóng exception đã mở nếu chưa có bằng chứng mới.

## 20. Ví dụ đối soát tổng hợp

### 20.1. Một lệnh, một debit, một payment settled

Instruction TRF-8001 yêu cầu chuyển 50.000.000 VND. Lệnh được phê duyệt, journal ghi Nợ khách hàng 50 triệu và Có clearing payable 50 triệu. Payment PAY-8001 được gửi, clearing xác nhận settled 50 triệu, Nostro bị ghi Nợ 50 triệu. Kết quả đối soát: instruction, journal và payment khớp; clearing payable được tất toán; không còn outstanding.

### 20.2. Lệnh đã ghi Nợ nhưng payment chưa settled

Instruction TRF-8002 chuyển 20.000.000 VND. Journal đã ghi Nợ khách hàng/Có clearing payable. Payment được gửi nhưng chưa có settlement report. Kết quả đối soát: instruction và journal khớp; payment Pending/Unknown; clearing payable còn mở; giao dịch được carry forward, không ghi thêm debit và không đánh dấu settled.

### 20.3. Payment settled nhưng thiếu journal

Instruction TRF-8003 có approval hợp lệ; clearing/Nostro cho thấy payment 15.000.000 VND đã settled nhưng core banking không có debit tương ứng. Đây là exception nghiêm trọng. Tra cứu journal log và tài khoản khách hàng; xác định có debit ở tài khoản khác hay không. Nếu thực sự thiếu posting, xử lý bút toán theo quy trình có phê duyệt và tham chiếu payment gốc; không gửi payment lần nữa.

### 20.4. Hai debit cho cùng một instruction

Instruction TRF-8004 chỉ có một chỉ thị 12.000.000 VND nhưng journal xuất hiện hai debit cùng instruction/payment reference. Đối soát xác định retry đã tạo bút toán trùng. Giữ nguyên hai journal để điều tra, xác định debit hợp lệ và debit thừa; sau phê duyệt, ghi reversal/credit cho khoản thừa. Không hủy payment gốc nếu payment chỉ settled một lần.

### 20.5. Hai instruction độc lập cùng amount

Instruction TRF-8005 và TRF-8006 mỗi lệnh 12.000.000 VND, cùng tài khoản nguồn nhưng beneficiary/invoice khác nhau. Có hai approval set, hai payment ID và hai journal debit. Nếu số dư/hạn mức đủ, hai khoản đều hợp lệ. Đối soát ghép từng payment/journal với đúng instruction; không gộp vì amount giống nhau.

### 20.6. Payment bị return sau settlement

Instruction TRF-8007 chuyển 8.000.000 VND đã được ghi Nợ và payment settled. Ngày sau ngân hàng nhận return 8 triệu với reason code. Đối soát liên kết return với payment gốc, xác nhận tiền về, ghi bút toán hoàn/đảo theo quy trình và cập nhật số dư khách hàng. Không xóa journal debit gốc hoặc sửa trạng thái lịch sử thành chưa từng thanh toán.

### 20.7. Chênh lệch do phí

Instruction TRF-8008 ghi Nợ khách hàng 5.010.000 VND, trong đó principal 5 triệu và phí 10.000. Payment gửi đi 5 triệu; statement có thêm phí đối tác 20.000 do người gửi chịu theo thỏa thuận. Đối soát tách debit khách hàng, fee income, bank charge expense/receivable và clearing principal. Không kết luận payment thiếu 30.000 đồng nếu các phí được hạch toán đúng thành phần.

## 21. Tiêu chí nghiệm thu nghiệp vụ

| Mã | Điều kiện và thao tác | Kết quả mong đợi |
|---|---|---|
| AC-01 | Tạo instruction chuyển tiền hợp lệ | Có instruction ID, amount, currency, source, beneficiary, trạng thái và timestamp |
| AC-02 | Instruction cần phê duyệt nhưng chưa đủ quorum | Không có payment/settlement; nếu có reservation thì reservation được ghi nhận riêng |
| AC-03 | Instruction direct đủ điều kiện tự động | Rule decision được lưu; giao dịch đi theo luồng direct và có reference |
| AC-04 | Một instruction được phê duyệt và ghi sổ | Journal tham chiếu đúng instruction ID và version |
| AC-05 | Journal có nhiều dòng principal/fee/tax | Các component được phân loại; tổng Nợ/Có cân bằng theo functional currency |
| AC-06 | Chuyển khoản nội bộ 20 triệu từ A sang B | Debit A và credit B cùng amount/currency; số dư hai tài khoản khớp |
| AC-07 | Chuyển liên ngân hàng 50 triệu đã debit khách hàng nhưng chưa settlement | Clearing payable còn mở; payment pending/unknown; không kết luận settled |
| AC-08 | Payment nhận ACK accepted nhưng chưa settlement | Trạng thái vẫn accepted/pending theo rail; không đóng nghĩa vụ nếu chưa có bằng chứng cuối |
| AC-09 | Payment settled và statement/Nostro xác nhận | Payment chuyển settled; clearing payable được tất toán đúng một lần |
| AC-10 | Instruction rejected trước posting | Không có debit/settlement; reservation được release nếu có |
| AC-11 | Instruction rejected sau khi debit đã posted | Có quy trình hoàn/đảo tham chiếu debit gốc; số dư được cập nhật đúng |
| AC-12 | Instruction approved nhưng chưa executing | Không coi approved là settled; exception/SLA phản ánh trạng thái chờ phù hợp |
| AC-13 | Cùng instruction ID được gửi lại với cùng payload | Liên kết retry vào lệnh gốc; chỉ một debit và một payment effect |
| AC-14 | Cùng idempotency key nhưng amount/beneficiary thay đổi | Đánh dấu conflict; không ghi đè instruction gốc |
| AC-15 | Hai instruction ID riêng cùng amount và tài khoản nguồn | Đối soát riêng; không tự gộp hoặc đánh dấu duplicate |
| AC-16 | Hai instruction độc lập 30 triệu mỗi lệnh, số dư đủ 60 triệu | Hai debit/payment hợp lệ; tổng ghi Nợ 60 triệu |
| AC-17 | Hai instruction độc lập tổng 130 triệu nhưng available chỉ 120 triệu | Kiểm tra lũy kế; không cho thực hiện vượt số dư/hạn mức nếu không có overdraft hợp lệ |
| AC-18 | Một instruction có hai payment partial 40 và 60 triệu | Liên kết cả hai payment với cùng instruction; tổng không vượt nghĩa vụ 100 triệu |
| AC-19 | Một payment có nhiều message attempt cùng reference | Chỉ một payment effect; mọi attempt có thể truy vết về payment gốc |
| AC-20 | Một instruction có nhiều journal lines | Quan hệ một-nhiều được lưu; đối soát đủ component và tổng cân bằng |
| AC-21 | Statement line tổng hợp một batch có nhiều payment | Match theo batch/control total và constituent records; không ép một-một |
| AC-22 | Có journal không tìm thấy instruction | Phân loại orphan; kiểm tra nguồn batch/fee/revaluation/adjustment trước kết luận |
| AC-23 | Có instruction settled nhưng thiếu journal bắt buộc | Mở exception missing journal; không gửi payment mới để xử lý |
| AC-24 | Có journal debit nhưng thiếu payment | Xác định chưa gửi, message lỗi hay payment pending; giữ clearing payable/outstanding đúng |
| AC-25 | Có payment/statement line nhưng thiếu instruction | Tra cứu bank reference, nguồn giao dịch và mapping; giữ suspense nếu chưa đủ căn cứ |
| AC-26 | Amount debit khách hàng gồm principal và fee | Phân rã gross debit/principal/fee; so payment với principal đúng |
| AC-27 | Payment net thấp hơn principal do BEN/intermediary fee hợp lệ | Đối chiếu fee theo thỏa thuận; không tự kết luận thiếu principal |
| AC-28 | Currency instruction khác currency settlement | Có rate, rate source, amount quy đổi và functional amount; không cộng nguyên tệ trực tiếp |
| AC-29 | Journal debit/credit sai chiều | Phát hiện direction mismatch và tạo exception; không tự đổi dấu để đóng |
| AC-30 | Journal đơn tệ có tổng Nợ khác tổng Có | Không cho đóng batch; xác định journal thiếu/thừa dòng |
| AC-31 | Journal đa tiền tệ | Kiểm tra cân bằng theo functional currency và amount nguyên tệ theo từng currency |
| AC-32 | Reservation chuyển thành debit | Reservation được giảm/đóng đúng một lần; available không giảm hai lần |
| AC-33 | Reservation bị release do hủy/expire | Available được khôi phục đúng một lần; không có debit thanh toán nếu chưa thực hiện |
| AC-34 | Payment UNKNOWN sau khi đã debit customer | Giữ reference gốc, không debit lần hai, không tự refund; mở tra soát |
| AC-35 | Payment UNKNOWN nhưng chưa có debit, có reservation | Giữ/release theo kết quả và chính sách; không giải phóng chỉ vì timeout |
| AC-36 | Payment settled nhưng thiếu journal debit | Mở exception posting; điều tra và điều chỉnh có phê duyệt, không gửi payment lại |
| AC-37 | Payment bị reject cuối cùng, debit customer đã posted | Ghi credit/reversal theo quy trình và đối chiếu clearing |
| AC-38 | Payment settled sau đó bị return | Liên kết return với payment gốc; ghi nhận tiền về và adjustment, giữ lịch sử gốc |
| AC-39 | Return chỉ một phần payment | Chỉ giảm outstanding/ghi nhận return theo amount thực tế |
| AC-40 | Hai journal debit cùng tham chiếu một instruction/payment gốc | Phát hiện duplicate debit; xác định khoản thừa và reversal sau phê duyệt |
| AC-41 | Hai payment ID riêng cho hai instruction độc lập | Đối soát riêng; không gộp vì cùng amount/beneficiary |
| AC-42 | Một dòng Nostro thiếu reference nhưng amount trùng hai lệnh | Không auto-match theo amount; giữ suspense và tra soát thêm |
| AC-43 | Suspense item được tạo | Có suspense ID, currency, amount, source, owner, age, SLA và next action |
| AC-44 | Suspense item được phân bổ | Có evidence, target account/journal, approver và closing reference |
| AC-45 | Chạy lại cùng reconciliation batch | Không tạo duplicate exception, journal adjustment, debit hoặc credit |
| AC-46 | Batch payment accepted nhưng một item bị reject | Đối soát item-level; không retry toàn batch nếu các item khác đã thành công |
| AC-47 | Thẻ có authorization hold và clearing cùng reference | Liên kết hai giai đoạn; hold chuyển/release đúng một lần, không debit hai lần |
| AC-48 | ATM ghi Nợ 5 triệu nhưng dispense xác nhận 3 triệu | Đối chiếu journal/cassette/retract; điều chỉnh 2 triệu sau xác nhận và phê duyệt |
| AC-49 | Thu nợ được phân bổ vào phí, lãi và gốc | Tổng allocation khớp amount thu; từng bucket và dư nợ cập nhật đúng |
| AC-50 | Standing order kỳ hiện tại được retry, kỳ sau đến hạn | Retry cùng kỳ chỉ một debit; kỳ sau là instruction độc lập |
| AC-51 | Statement về ngày D+1 cho payment ngày D | Match theo reference/value date/cutoff; phân loại timing difference hợp lệ |
| AC-52 | Payment sent trước cutoff nhưng settlement sau cutoff | Carry forward outstanding; không đánh dấu thiếu settlement chỉ vì khác ngày |
| AC-53 | Clearing payable còn số dư sau khi payment settled | Mở exception; xác minh bút toán tất toán clearing/Nostro còn thiếu |
| AC-54 | Đối soát cuối ngày theo từng tài khoản/currency | Opening + credits - debits + adjustments = closing ledger balance |
| AC-55 | Đối soát available balance | Tách ledger, holds, restricted amount và eligible overdraft; không tính reservation hai lần |
| AC-56 | Hạn mức có reserved và consumed | Chuyển reserved sang consumed hoặc release đúng một lần |
| AC-57 | Nhiều lệnh cùng tài khoản được xử lý đồng thời | Kiểm tra số dư/hạn mức lũy kế; không ghi Nợ vượt số dư do stale balance |
| AC-58 | Đối tác chưa phản hồi payment | Có UNKNOWN owner, age, deadline và trace/query; không gửi payment mới bằng ID khác |
| AC-59 | Có mismatch amount do FX/rounding | Phân loại rate, fee, rounding và partial; không đưa toàn bộ vào FX gain/loss |
| AC-60 | Có mismatch status giữa channel/core/payment hub | Dùng mapping trạng thái có thẩm quyền; không kết luận settled từ trạng thái sent/accepted |
| AC-61 | Người đối soát đề xuất điều chỉnh số dư khách hàng | Yêu cầu quyền/phê duyệt riêng; analyst không tự ghi bút toán ngoài thẩm quyền |
| AC-62 | Bút toán reversal được tạo | Có reversal reference, amount/currency, reason và journal gốc; journal gốc vẫn truy xuất được |
| AC-63 | Exception được đóng | Có bằng chứng, owner, resolution action, journal/payment reference và người xác nhận |
| AC-64 | Đối soát tải cao có nhiều message/statement đến lặp | Xử lý idempotent; không tạo thêm match, debit, credit hoặc exception trùng |
| AC-65 | Đối soát cuối ngày hoàn tất | Tổng GL, subledger, clearing/Nostro, statement và outstanding list khớp; mọi exception còn mở có owner/deadline |

### Checklist dữ liệu cho một lần đối soát

- Ngày nghiệp vụ, cutoff, posting date, value date, settlement date và timezone.
- Instruction ID, version, loại giao dịch, kênh, customer/account và trạng thái.
- User/maker/approver, approval IDs, quorum và rule decision.
- Idempotency key, message IDs, retry attempts và payload fingerprint.
- Payment ID, rail, clearing reference, bank reference, ACK/NAK, settlement/return status.
- Journal ID/line ID, GL/subledger account, debit/credit, amount/currency và functional amount.
- Reservation ID, hold amount, reserved/consumed limit và thời điểm release/convert.
- Beneficiary/source/destination, amount gross/net, fee, tax, FX rate và rounding.
- Statement line ID, Nostro/clearing account, counterparty, value date và closing balance.
- Exception ID/type, mismatch fields, suspense ID, owner, age, SLA và next action.
- Adjustment/reversal journal, reason code, approver và reference gốc.
- Kết quả matching, mức độ tin cậy, evidence, người xác nhận và thời điểm đóng.

Khi ba lớp instruction, journal và payment được nối bằng reference rõ ràng, ngân hàng có thể xác định lệnh nào đã được phép thực hiện, tiền đã được ghi Nợ/Có ở đâu, payment đã accepted hay settled, khoản nào còn trên đường thanh toán và chênh lệch thuộc timing, fee, FX, partial hay lỗi xử lý. Retry cùng instruction/payment ID chỉ tạo một tác động tài chính; hai lệnh độc lập phải được match và hạch toán riêng, ngay cả khi cùng tài khoản nguồn, cùng amount và cùng beneficiary.
