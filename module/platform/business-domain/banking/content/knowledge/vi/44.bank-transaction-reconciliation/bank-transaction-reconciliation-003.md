# Mã tham chiếu dùng để ghép giao dịch qua các bên

Một giao dịch ngân hàng thường đi qua nhiều hệ thống và tổ chức: kênh tiếp nhận chỉ thị, core banking, hệ thống thanh toán, ngân hàng gửi, hệ thống chuyển mạch/clearing, ngân hàng nhận và sao kê tài khoản. Mỗi bên có thể tạo một hoặc nhiều mã để nhận diện chỉ thị, thông điệp, giao dịch, bút toán hoặc dòng tiền. Đối soát phải liên kết được các mã này để chứng minh **một chỉ thị của khách hàng đã tạo ra đúng giao dịch, đúng bút toán và đúng kết quả ở các bên liên quan**.

Không có một mã duy nhất luôn xuất hiện ở mọi hệ thống và mọi loại thanh toán. Mã tham chiếu end-to-end có thể được truyền xuyên suốt nếu chuẩn thanh toán hỗ trợ; ngân hàng vẫn cần lưu bảng ánh xạ giữa mã kênh, mã core, mã thông điệp, mã clearing, mã ngân hàng nhận và mã sao kê. Một mã thông điệp không đồng nghĩa một giao dịch tài chính; một giao dịch tài chính có thể có nhiều thông điệp, nhiều bút toán hoặc nhiều dòng clearing.

Phải phân biệt một lệnh chuyển tiền được gửi lại sau timeout với hai lệnh hợp lệ cùng trừ tiền trên một tài khoản. Retry là nhiều lần truyền của cùng một chỉ thị gốc; hai lệnh độc lập là hai ý chí giao dịch riêng, có mã nghiệp vụ và xác nhận riêng. Ghép theo số tiền, tài khoản và thời gian đơn thuần không đủ để kết luận hai bản ghi là trùng.

## 1. Mã tham chiếu phục vụ điều gì?

Mã tham chiếu giúp các bên tìm đúng giao dịch, nối các sự kiện trong vòng đời thanh toán, tra soát chênh lệch và chứng minh biến động số dư. Một mã có thể dùng cho một mục đích cụ thể, không nhất thiết thay thế được các mã khác.

### Nhận diện chỉ thị của khách hàng

Mã chỉ thị nghiệp vụ nhận diện yêu cầu mà khách hàng đã xác nhận, ví dụ lệnh chuyển tiền, phiếu rút tiền, yêu cầu tất toán hoặc một dòng lệnh trong file trả lương. Đây là điểm neo để phân biệt một chỉ thị gốc với các lần gửi lại.

### Nhận diện một lần truyền thông điệp

Mã thông điệp nhận diện một bản tin được gửi từ hệ thống này sang hệ thống khác. Một chỉ thị có thể được gửi qua nhiều thông điệp do retry, bổ sung dữ liệu hoặc nhận phản hồi. Không lấy số thông điệp làm số lượng giao dịch tài chính.

### Nhận diện giao dịch trong ngân hàng

Mã giao dịch core hoặc mã giao dịch ngân hàng nhận diện giao dịch đã được hệ thống nghiệp vụ tiếp nhận/xử lý. Mã bút toán hoặc mã journal nhận diện lần ghi sổ; một giao dịch có thể sinh nhiều dòng Nợ/Có, nhiều tài khoản hoặc nhiều bút toán liên quan.

### Nhận diện giao dịch trong mạng thanh toán

Mã clearing, mã giao dịch của switch hoặc mã tham chiếu do mạng thanh toán cấp giúp ngân hàng gửi và ngân hàng nhận đối chiếu cùng một khoản thanh toán. Phạm vi duy nhất của mã phụ thuộc hệ thống phát hành, ngày nghiệp vụ, thành viên tham gia và quy tắc của mạng.

### Nhận diện dòng sao kê

Ngân hàng có thể tạo mã tham chiếu riêng cho dòng ghi Nợ/Ghi Có trên sao kê. Mã này có thể khác mã chỉ thị hoặc mã clearing. Đối soát phải lưu liên kết đến dòng sao kê, ngày hạch toán, ngày giá trị và số tiền.

## 2. Các loại mã thường gặp

| Loại mã | Bên thường tạo | Dùng để nhận diện | Lưu ý khi ghép |
|---|---|---|---|
| Customer reference | Khách hàng hoặc bên khởi tạo | Hóa đơn, hợp đồng, nội dung thanh toán hoặc tham chiếu do khách hàng nhập | Có thể tự do, lặp lại hoặc bị cắt; không mặc định là duy nhất |
| Channel request ID | Mobile/Internet Banking, quầy, ATM hoặc kênh khác | Yêu cầu tiếp nhận tại kênh | Phải liên kết với mã chỉ thị gốc; có thể có nhiều request do retry |
| Business instruction ID | Hệ thống ngân hàng khởi tạo hoặc quản lý nghiệp vụ | Một chỉ thị tài chính cụ thể | Nên ổn định trong toàn bộ vòng đời chỉ thị |
| Idempotency key | Kênh hoặc hệ thống gửi lệnh | Nhận diện cùng một yêu cầu được gửi lại | Phải có phạm vi/namespace; cùng key nhưng payload khác phải bị chặn hoặc xử lý theo quy tắc |
| EndToEndId | Bên khởi tạo thanh toán, nếu chuẩn hỗ trợ | Tham chiếu xuyên suốt từ bên khởi tạo đến bên nhận | Cần giữ nguyên theo quy tắc chuẩn; không mặc định toàn cầu duy nhất nếu thiếu namespace |
| UETR | Hệ thống khởi tạo thanh toán SWIFT trong luồng áp dụng | Theo dõi thanh toán quốc tế qua chuỗi ngân hàng | Thường là UUID 36 ký tự; dùng khi luồng SWIFT hỗ trợ UETR, không áp dụng cho mọi giao dịch nội địa |
| Message ID | Hệ thống gửi thông điệp | Một bản tin yêu cầu/phản hồi | Retry có thể tạo Message ID mới; lưu cả mã gốc và mã gửi lại |
| Instruction ID trong thông điệp | Bên gửi theo cấu trúc thông điệp | Một chỉ thị thanh toán trong thông điệp | Phạm vi duy nhất phụ thuộc bên gửi và lô/ngày nghiệp vụ |
| Core transaction ID | Core banking/hệ thống thanh toán nội bộ | Giao dịch đã được hệ thống ngân hàng ghi nhận | Dùng để tra cứu trạng thái nghiệp vụ và các bút toán |
| Journal/Posting ID | Hệ thống kế toán/core | Một lần ghi sổ hoặc nhóm bút toán | Một giao dịch có thể có nhiều dòng bút toán; không đồng nhất Journal ID với EndToEndId |
| Clearing/Network reference | Switch, clearing house hoặc mạng thanh toán | Giao dịch được mạng tiếp nhận/xử lý | Có thể có mã riêng cho từng chặng hoặc từng lô quyết toán |
| Receiving bank reference | Ngân hàng nhận | Giao dịch nhận/ghi Có tại ngân hàng thụ hưởng | Có thể chỉ xuất hiện trong phản hồi hoặc sao kê phía nhận |
| Statement entry reference | Hệ thống sao kê ngân hàng | Một dòng ghi Nợ/Ghi Có trên tài khoản | Cần liên kết với ngày hạch toán/ngày giá trị và mã giao dịch |
| ARN | Acquirer/card scheme/issuer trong luồng thẻ phù hợp | Tra cứu giao dịch thẻ qua các bên | Phạm vi và thời điểm xuất hiện phụ thuộc mạng thẻ/loại giao dịch |
| RRN | Hệ thống thẻ/đơn vị tham gia | Tham chiếu truy xuất giao dịch thẻ | Có thể không duy nhất toàn cục; phải ghép với các trường phạm vi |
| STAN | Hệ thống tạo thông điệp giao dịch thẻ | Số truy vết giao dịch trong phạm vi hệ thống/ngày | Có thể quay vòng; không dùng một mình làm khóa toàn cục |
| Authorization code | Bên cấp phép thẻ | Mã kết quả cấp phép | Không thay thế mã giao dịch đã quyết toán hoặc ARN |
| Batch/File ID | Hệ thống tạo lô | Một file/lô chứa nhiều chỉ thị | Không đủ để ghép từng dòng; cần thêm item/EndToEndId |
| Settlement ID | Hệ thống clearing/quyết toán | Một phiên hoặc lô quyết toán | Có thể tổng hợp nhiều giao dịch thành một khoản thanh toán ròng |
| Original transaction reference | Hệ thống tạo giao dịch gốc hoặc giao dịch đảo/hoàn | Liên kết reversal/refund với giao dịch ban đầu | Giao dịch đảo/hoàn có mã riêng và tham chiếu giao dịch gốc |

Tên trường và độ dài thực tế khác nhau theo chuẩn thông điệp, hệ thống và sản phẩm. Không được giả định mọi ngân hàng đều có đủ các trường trên hoặc cùng đặt tên.

## 3. Phân biệt mã chỉ thị, mã thông điệp, mã giao dịch và mã bút toán

Đây là bốn lớp thường bị nhầm khi đối soát.

### Mã chỉ thị nghiệp vụ

Đại diện cho ý chí giao dịch đã được khách hàng xác nhận. Ví dụ một lệnh chuyển 120 triệu đồng từ tài khoản A đến tài khoản B. Chỉ thị có thể có mã INS-2026-00081.

### Mã thông điệp

Đại diện cho lần gửi yêu cầu hoặc phản hồi. Chỉ thị trên có thể được gửi bằng MSG-0001; khi timeout, hệ thống gửi lại bằng MSG-0002. Hai mã thông điệp khác nhau vẫn có thể thuộc cùng INS-2026-00081.

### Mã giao dịch core

Đại diện cho giao dịch được core banking tiếp nhận và xử lý, ví dụ CORE-782910. Nếu chỉ thị được thực hiện thành công, các lần gửi lại cùng chỉ thị phải trả về hoặc liên kết đến kết quả giao dịch core đã có, không tạo thêm một mã giao dịch tài chính mới.

### Mã bút toán

Đại diện cho bút toán ghi Nợ/Ghi Có được sinh ra. Giao dịch chuyển tiền có thể tạo một journal gồm nhiều dòng: giảm tiền gửi khách hàng, tăng tài khoản clearing, ghi nhận phí. Mã journal có thể là JRN-00921, trong khi mỗi dòng có line ID riêng.

### Quan hệ một-nhiều

Một chỉ thị có thể tạo nhiều thông điệp do retry; một giao dịch có thể tạo nhiều dòng bút toán; một lệnh có thể tạo nhiều giao dịch clearing nếu được phép chia đợt hoặc có nhiều chặng. Vì vậy, không dùng số lượng bản ghi ở một lớp để suy ra số lượng giao dịch ở lớp khác.

## 4. Mã end-to-end và phạm vi duy nhất

### EndToEndId

Trong các luồng thanh toán sử dụng chuẩn ISO 20022, trường EndToEndId được bên khởi tạo cung cấp để tham chiếu giao dịch xuyên suốt và được truyền theo quy tắc của thông điệp/rail. Nếu bên khởi tạo không cung cấp, một số thông điệp có giá trị quy ước như NOTPROVIDED; không tự tạo nội dung giả để thay thế. Qua gateway hoặc cầu nối legacy, trường có thể bị cắt hay ánh xạ khác nếu triển khai không bảo toàn đầy đủ; cần kiểm tra đặc tả từng rail và lưu cả giá trị gốc lẫn mã ánh xạ nội bộ.

### UETR

Trong các luồng thanh toán SWIFT áp dụng UETR, mã này hỗ trợ theo dõi một khoản thanh toán qua các ngân hàng tham gia. UETR thường có định dạng UUID 36 ký tự. UETR giúp truy vết thanh toán quốc tế nhưng không thay thế mã giao dịch core, mã bút toán hoặc tham chiếu sao kê của từng ngân hàng.

### Không mặc định mã là duy nhất toàn hệ thống

Một mã có thể chỉ duy nhất trong phạm vi:

- Một ngân hàng hoặc một thành viên mạng.
- Một hệ thống nguồn.
- Một loại thông điệp hoặc một kênh.
- Một ngày nghiệp vụ hoặc một phiên xử lý.
- Một file/lô.
- Một tài khoản hoặc một khách hàng.
- Một mạng thẻ hoặc một hệ thống clearing.

Khóa ghép nên bao gồm mã tham chiếu, loại mã, bên phát hành và phạm vi. Ví dụ reference_type + issuer + scheme + business_date + reference_value có thể cần thiết nếu hệ thống nguồn không bảo đảm duy nhất toàn cục.

### Bảo toàn giá trị gốc

Lưu giá trị tham chiếu nguyên gốc đúng như nhận được. Có thể tạo thêm trường chuẩn hóa để tìm kiếm, nhưng không ghi đè giá trị gốc. Không tự bỏ số 0 đầu, dấu gạch, ký tự phân biệt hoa/thường hoặc khoảng trắng nếu đặc tả của nguồn không cho phép.

## 5. Bản đồ tham chiếu giữa các bên

Đối soát liên ngân hàng cần một bảng ánh xạ để nối mã do từng bên phát hành.

### Luồng chuyển tiền liên ngân hàng minh họa

Khách hàng → Kênh ngân hàng gửi → Hệ thống thanh toán/Core ngân hàng gửi → Switch/Clearing/Mạng thanh toán → Ngân hàng nhận → Tài khoản người thụ hưởng → Sao kê và đối soát.

Ở từng chặng có thể phát sinh mã mới:

- Khách hàng: customer reference hoặc mã hóa đơn.
- Kênh: Channel Request ID và idempotency key.
- Hệ thống thanh toán: Business Instruction ID, Core Transaction ID, EndToEndId/UETR nếu có và Message ID.
- Switch/clearing: Clearing Reference và Settlement ID.
- Ngân hàng nhận: Receiving Bank Reference và Core Credit ID.
- Sao kê: Statement Entry Reference.

Mỗi mũi tên có thể tạo thêm mã phản hồi, mã từ chối, mã tra soát hoặc mã đảo. Bảng ánh xạ phải ghi rõ mã nào được tạo ở đâu và mã nào tham chiếu đến mã nào.

### Bảng cross-reference

| Trường | Ví dụ | Nguồn tạo | Mục đích |
|---|---|---|---|
| origin_instruction_id | INS-2026-00081 | Kênh/nghiệp vụ ngân hàng gửi | Neo chỉ thị gốc |
| channel_request_id | CH-00981 | Mobile Banking | Tra cứu yêu cầu tại kênh |
| idempotency_key | IDEM-A91F | Kênh hoặc gateway | Nhận diện lần gửi lại cùng yêu cầu |
| end_to_end_id | E2E-INV-0081 | Bên khởi tạo | Ghép xuyên suốt nếu được bảo toàn |
| uetr | UUID ví dụ | SWIFT payment flow | Theo dõi luồng quốc tế khi áp dụng |
| message_id | MSG-0001 | Hệ thống gửi | Truy vết từng thông điệp |
| core_transaction_id | CORE-782910 | Core banking | Tra cứu giao dịch ngân hàng |
| journal_id | JRN-00921 | Hệ thống kế toán | Tra cứu nhóm bút toán |
| clearing_reference | CLR-55108 | Switch/clearing | Ghép với dữ liệu mạng thanh toán |
| receiving_bank_reference | RCV-22170 | Ngân hàng nhận | Tra cứu phía nhận |
| statement_entry_reference | STMT-88301 | Hệ thống sao kê | Ghép với dòng sao kê |

Giá trị trên chỉ là ví dụ. Không dùng các mã mẫu này như định dạng bắt buộc.

### Mỗi ánh xạ phải có nguồn và thời điểm

Không chỉ lưu cặp mã. Cần biết mã do bên nào tạo, nhận từ thông điệp nào, thời điểm nhận, trạng thái xác minh, mã cha/mã gốc và phạm vi duy nhất. Khi một bên trả mã mới, thêm liên kết mới thay vì ghi đè mã cũ.

## 6. Quy tắc tạo, truyền và lưu mã tham chiếu

### Tạo mã chỉ thị

Khi khách hàng xác nhận lệnh, hệ thống phải tạo hoặc nhận một mã nghiệp vụ gốc có thể tra cứu ổn định. Mã phải được gắn với đúng nội dung chỉ thị, khách hàng, tài khoản nguồn, người thụ hưởng, số tiền, đồng tiền và thời điểm.

### Tạo idempotency key

Idempotency key được dùng để nhận diện cùng một yêu cầu khi kênh gửi lại do timeout hoặc không nhận được phản hồi. Phạm vi của key phải rõ, ví dụ theo kênh/khách hàng/loại dịch vụ và khoảng thời gian lưu. Nếu cùng key được gửi với payload khác, hệ thống phải từ chối hoặc yêu cầu tạo chỉ thị mới theo quy tắc; không âm thầm coi nội dung mới là cùng giao dịch.

### Tạo Message ID

Mỗi thông điệp cần có mã theo đặc tả của hệ thống/rail. Khi retry tạo Message ID mới, phải giữ liên kết với chỉ thị gốc và thông điệp trước. Nếu chuẩn yêu cầu retransmission giữ nguyên Message ID, tuân thủ đặc tả đó; không áp dụng một quy tắc chung cho mọi rail.

### Truyền EndToEndId/UETR

Nếu chuẩn thanh toán yêu cầu hoặc hỗ trợ trường end-to-end, truyền đúng trường và giữ giá trị theo quy tắc. Với UETR, không tự sinh lại mã mới cho cùng một khoản thanh toán khi retry. Nếu phải tạo một khoản thanh toán độc lập mới, tạo mã mới theo chuẩn.

### Nhận mã từ đối tác

Khi switch, clearing hoặc ngân hàng nhận trả mã mới, lưu cả mã của bên gửi và mã do đối tác cấp. Kiểm tra quan hệ với chỉ thị gốc qua trường tham chiếu trong phản hồi hoặc bảng mapping đã xác thực.

### Lưu mã trên bút toán và sao kê

Bút toán phải mang đủ khóa tra cứu để nối đến giao dịch nghiệp vụ và thông điệp thanh toán. Dòng sao kê cần tham chiếu mã giao dịch hoặc mã posting phù hợp. Nếu sao kê chỉ hiển thị một chuỗi rút gọn, lưu mapping từ chuỗi hiển thị về mã đầy đủ.

## 7. Ghép giao dịch theo thứ tự ưu tiên

Ghép giao dịch cần thực hiện theo mức độ tin cậy của tham chiếu và dữ liệu nghiệp vụ.

### Ưu tiên 1: mã chung được xác nhận

Ưu tiên mã end-to-end, UETR, clearing reference hoặc mã mạng có mặt ở cả hai nguồn và được đặc tả xác định rõ. Ghép theo khóa đầy đủ gồm loại mã, issuer/namespace, scheme và giá trị. Nếu cùng một khóa xuất hiện nhiều bản ghi không phù hợp, không tự chọn một bản ghi.

### Ưu tiên 2: bảng ánh xạ đã được xác thực

Nếu mã phía nhận khác mã phía gửi, dùng cross-reference được lưu từ thông điệp yêu cầu/phản hồi. Ví dụ core_transaction_id liên kết với clearing_reference, rồi clearing_reference liên kết với receiving_bank_reference.

### Ưu tiên 3: tổ hợp thuộc tính giao dịch

Khi thiếu mã chung, có thể tạo ứng viên ghép dựa trên nhiều thuộc tính:

- Tài khoản nguồn/đích hoặc định danh tài khoản đã token hóa.
- Số tiền và đồng tiền ở từng chặng.
- Hướng giao dịch (Nợ/Ghi Có).
- Ngày giờ tạo, ngày hạch toán và ngày giá trị.
- Người thụ hưởng/ngân hàng nhận.
- Nội dung thanh toán hoặc customer reference.
- Kênh, loại giao dịch và batch ID.
- Phí, tỷ giá, số tiền ròng và trạng thái.

Một thuộc tính đơn lẻ như số tiền hoặc ngày giờ không đủ để tự động ghép.

### Ưu tiên 4: xử lý thủ công

Nếu có nhiều ứng viên, thiếu dữ liệu hoặc thuộc tính mâu thuẫn, chuyển hàng đợi ngoại lệ. Nhân viên phải xem chứng từ, thông điệp, sao kê và lịch sử trạng thái; quyết định ghép cần có lý do và người thực hiện.

### Không tái sử dụng một bản ghi đã ghép

Mỗi giao dịch chỉ được ghép theo cardinality được phép. Không dùng một dòng Ghi Có của người thụ hưởng để khớp với hai lệnh chuyển độc lập, trừ khi có quan hệ tổng hợp/đối soát lô được xác định rõ.

## 8. Ghép một-một, một-nhiều và nhiều-một

### Một-một

Một chỉ thị tạo một giao dịch thanh toán và một dòng đối ứng chính ở nguồn kia. Đây là trường hợp dễ ghép nhất, nhưng vẫn có thể có phí và nhiều dòng bút toán nội bộ.

### Một-nhiều

Một chỉ thị có thể tạo nhiều dòng:

- Một lệnh chuyển tiền được thanh toán thành nhiều đợt nếu sản phẩm/rail cho phép.
- Một lệnh tạo một khoản ghi Nợ tiền gốc và một khoản ghi Nợ phí.
- Một giao dịch tạo nhiều dòng journal Nợ/Có.
- Một chỉ thị thanh toán được chia ra nhiều ngân hàng nhận hoặc nhiều chặng theo thỏa thuận.

Phải lưu tổng số tiền, từng phần, trạng thái từng phần và số dư còn lại. Không đánh dấu chỉ thị hoàn tất nếu còn phần chưa thực hiện.

### Nhiều-một

Nhiều chỉ thị có thể được tổng hợp thành một dòng thanh toán ròng hoặc một lệnh quyết toán giữa các thành viên. Khi đó, dòng settlement tổng không thể ghép một-một với từng chỉ thị. Cần dữ liệu thành phần, settlement batch ID, danh sách giao dịch, tổng Nợ/Có, phí và số ròng.

### Một-nhiều-nhiều

Trong thanh toán batch, một file chứa nhiều chỉ thị; mỗi chỉ thị có thể tạo nhiều thông điệp và nhiều bút toán; nhiều chỉ thị có thể được quyết toán chung. Mô hình mapping phải cho phép liên kết theo cấp file, item, chỉ thị, giao dịch, clearing và settlement.

### Đối chiếu tổng

Khi ghép theo lô, phải đối chiếu tổng số lượng, tổng giá trị gốc, tổng phí, tổng số tiền ròng, số lượng thành công/thất bại/pending và số dư còn lại. Không chỉ kiểm tra tổng tiền nếu các dòng riêng có thể sai người thụ hưởng hoặc sai trạng thái.

## 9. Phân biệt retry cùng lệnh với hai lệnh hợp lệ

### Một lệnh bị gửi lại sau timeout

Khách hàng tạo một lệnh chuyển 50.000.000 đồng. Kênh đã gửi lệnh và core đã ghi Nợ, nhưng phản hồi bị timeout. Kênh gửi lại yêu cầu với Message ID mới.

Đối soát cần kiểm tra:

- Cùng mã chỉ thị nghiệp vụ gốc.
- Cùng idempotency key trong phạm vi được quy định.
- Cùng EndToEndId nếu luồng có sử dụng.
- Cùng tài khoản nguồn, người thụ hưởng, số tiền, đồng tiền và nội dung lệnh.
- Mã core transaction và mã bút toán gốc đã tồn tại.
- Trạng thái clearing/ngân hàng nhận của giao dịch gốc.

Nếu giao dịch gốc đã thành công, thông điệp retry phải nhận lại kết quả gốc; không tạo thêm lần ghi Nợ hoặc thanh toán. Nếu giao dịch đang unknown, giữ trạng thái và tra soát mã gốc trước khi quyết định bước tiếp theo.

### Hai lệnh độc lập cùng trừ tiền một tài khoản

Khách hàng xác nhận hai lệnh riêng, mỗi lệnh 50.000.000 đồng: một lệnh thanh toán hóa đơn A, một lệnh chuyển cho người thụ hưởng B. Hai lệnh có hai mã chỉ thị gốc, hai xác nhận và hai mục đích riêng. Nếu cả hai hợp lệ, tài khoản bị ghi Nợ tổng 100 triệu đồng.

### Bảng phân biệt

| Dấu hiệu | Retry cùng lệnh | Hai lệnh hợp lệ |
|---|---|---|
| Chỉ thị gốc | Một | Hai |
| Ý chí khách hàng | Một lần xác nhận, gửi lại do chưa rõ kết quả | Hai lần xác nhận riêng |
| Idempotency key | Cùng key trong cùng phạm vi | Key khác hoặc chỉ thị mới |
| EndToEndId | Cùng mã nếu được sử dụng đúng chuẩn | Mã riêng cho từng chỉ thị |
| Message ID | Có thể khác qua các lần gửi | Mỗi lệnh có thông điệp riêng |
| Core transaction | Một giao dịch gốc | Hai giao dịch |
| Ghi Nợ | Một lần | Hai lần nếu cả hai thành công |
| Clearing | Một khoản thanh toán gốc | Hai khoản thanh toán độc lập |
| Đối soát | Nhiều thông điệp liên kết một giao dịch | Hai giao dịch, hai chuỗi tham chiếu riêng |

Không kết luận trùng chỉ vì hai lệnh có cùng số tiền, tài khoản nguồn, người thụ hưởng hoặc thời gian gần nhau. Ngược lại, Message ID khác nhau không chứng minh đó là hai giao dịch độc lập.

### Cùng key nhưng payload khác

Nếu cùng idempotency key nhưng số tiền, tài khoản đích hoặc đồng tiền khác, hệ thống phải phát hiện xung đột payload. Không trả kết quả cũ cho một nội dung mới và cũng không tự động tạo giao dịch mới dưới key cũ. Khách hàng phải xác nhận chỉ thị mới với mã mới theo quy tắc.

## 10. Ghép giao dịch nội bộ giữa kênh, core và sổ cái

### Kênh với core

Ghép Channel Request ID/business instruction ID với Core Transaction ID. Đối chiếu số tiền, đồng tiền, tài khoản nguồn, người thụ hưởng, trạng thái và thời điểm. Nếu kênh báo timeout nhưng core đã ghi sổ, cập nhật kênh bằng kết quả core thay vì tạo lệnh mới.

### Core với journal

Một Core Transaction ID có thể liên kết nhiều Journal ID hoặc nhiều dòng posting. Cần đối chiếu tổng Nợ/Có và loại tài khoản:

- Tiền gửi khách hàng bị ghi Nợ.
- Tài khoản clearing hoặc tài khoản trung gian được ghi Có.
- Phí được ghi nhận riêng theo chính sách.
- Thuế hoặc khoản khấu trừ được theo dõi riêng nếu có.

### Journal với sao kê

Ghép dòng tiền gửi trên sao kê với posting ID hoặc mã tham chiếu giao dịch. Một journal có thể tạo nhiều dòng sao kê nếu có nhiều tài khoản hoặc nhiều giao dịch; không ghép chỉ bằng ngày hạch toán và số tiền.

### Ví dụ chuyển tiền 120 triệu và phí 11.000 đồng

Giả định khách hàng chuyển 120.000.000 đồng và chịu phí 11.000 đồng; phí được thu cùng lúc. Bút toán minh họa:

| Tài khoản mô tả | Nợ | Có |
|---|---:|---:|
| Tiền gửi khách hàng | 120.011.000 | |
| Clearing/chuyển tiền đi | | 120.000.000 |
| Thu nhập phí (nếu ghi nhận cùng lúc thu) hoặc Phí phải thu (nếu đã ghi nhận trước) | | 11.000 |

Đối soát không được so số tiền ghi Nợ 120.011.000 với số tiền người thụ hưởng nhận 120.000.000 rồi kết luận sai lệch 11.000 đồng. Phải tách tiền gốc và phí theo mã/loại bút toán. Nếu phí được thu bằng giao dịch riêng, ghép riêng giao dịch phí.

## 11. Ghép qua switch, clearing và ngân hàng nhận

### Ngân hàng gửi

Lưu mã chỉ thị, mã giao dịch core, Message ID, EndToEndId/UETR nếu có, số tiền, đồng tiền, tài khoản nguồn, ngân hàng nhận và trạng thái gửi.

### Switch/clearing

Lưu mã clearing/network, mã thành viên gửi/nhận, ngày nghiệp vụ, settlement cycle, trạng thái tiếp nhận, từ chối, quyết toán hoặc trả lại. Một giao dịch có thể có mã riêng khi qua từng hệ thống; giữ nguyên mapping.

### Ngân hàng nhận

Lưu mã giao dịch nhận, tài khoản thụ hưởng, số tiền thực ghi Có, ngày hạch toán, ngày giá trị, phí bị khấu trừ nếu có và mã sao kê. Nếu ngân hàng nhận không trả lại EndToEndId, dùng mã clearing hoặc cross-reference trong phản hồi để nối.

### Trường hợp ngân hàng nhận ghi Có nhưng ngân hàng gửi chưa nhận phản hồi

Không gửi lại chỉ thị như giao dịch mới. Dùng clearing reference, EndToEndId/UETR và dữ liệu ngân hàng nhận để xác minh. Khi có xác nhận ghi Có, cập nhật trạng thái giao dịch gốc và đối soát khoản clearing.

### Trường hợp clearing trả lại

Giao dịch trả lại có thể có mã sự kiện/mã thông điệp riêng và tham chiếu giao dịch gốc. Phải ghi nhận tiền trả về, bút toán hoàn/đảo và trạng thái gốc. Không xóa giao dịch ban đầu khỏi lịch sử.

## 12. Mã tham chiếu trong thanh toán quốc tế và ngoại tệ

### UETR và thông tin SWIFT

Trong luồng SWIFT có UETR, dùng UETR làm khóa truy vết thanh toán giữa các bên tham gia. Đồng thời lưu mã thông điệp SWIFT, mã giao dịch ngân hàng gửi, mã tham chiếu ngân hàng trung gian và mã ngân hàng nhận. UETR không thay thế dữ liệu tài khoản, số tiền, đồng tiền và trạng thái.

### EndToEndId và tham chiếu hóa đơn

EndToEndId có thể do bên khởi tạo cung cấp và truyền theo chuẩn; remittance information/customer reference có thể chứa số hóa đơn hoặc nội dung thanh toán. Không trộn hai trường nếu chúng có mục đích khác nhau.

### Số tiền và đồng tiền thay đổi qua chặng

Ví dụ khách hàng gửi 10.000 USD, ngân hàng trung gian/nhận chuyển đổi để người thụ hưởng nhận 9.200 EUR. Các số tiền khác nhau không có nghĩa giao dịch bị lệch nếu tỷ giá, phí và điều khoản cho phép. Ghép theo UETR hoặc tham chiếu xuyên suốt, sau đó đối chiếu:

- Số tiền gốc và đồng tiền gửi.
- Tỷ giá và thời điểm áp dụng.
- Phí ngân hàng gửi/trung gian/nhận.
- Số tiền sau quy đổi.
- Số tiền thực ghi Có.
- Ngày giá trị từng chặng.

### Phí OUR/SHA/BEN hoặc thỏa thuận phí tương ứng

Tùy chỉ thị và quy tắc phí, phí có thể do người gửi chịu, chia sẻ hoặc khấu trừ vào tiền người nhận. Không áp dụng máy móc một công thức tổng tiền cho mọi lựa chọn phí. Đối chiếu số tiền gốc, phí từng bên và số ròng đến người thụ hưởng theo chỉ thị.

### Tỷ giá và rounding

Lưu tỷ giá, nguồn, thời điểm, quy tắc làm tròn và giá trị quy đổi ở từng chặng. Chênh lệch làm tròn phải nằm trong ngưỡng được quy định; không tự coi mọi chênh lệch nhỏ là sai lệch được bỏ qua.

## 13. Mã tham chiếu giao dịch thẻ

Giao dịch thẻ có vòng đời cấp phép, bù trừ, quyết toán, hoàn/hủy và tranh chấp. Mỗi giai đoạn có thể tạo mã khác nhau.

### Authorization code

Mã cấp phép thể hiện kết quả cấp phép của giao dịch. Nó không nhất thiết là mã nhận diện duy nhất xuyên suốt vòng đời quyết toán.

### STAN và RRN

STAN thường là số truy vết do hệ thống tạo trong một phạm vi xử lý; RRN hỗ trợ truy xuất giao dịch qua các bên. Phạm vi duy nhất phụ thuộc hệ thống, ngày và mạng. Không ghép toàn cục chỉ bằng STAN hoặc RRN nếu thiếu thông tin issuer/acquirer, ngày và loại giao dịch.

### ARN

ARN được sử dụng trong nhiều luồng thẻ để truy vết giao dịch qua acquirer, mạng thẻ và issuer, thường hữu ích khi tra soát/chargeback. Không phải mọi giao dịch hoặc mọi trạng thái đều có ARN ngay lập tức.

### Ghép cấp phép với quyết toán

Một giao dịch được cấp phép có thể được quyết toán với số tiền khác do tip, điều chỉnh hoặc quy tắc mạng. Cần liên kết mã cấp phép, STAN/RRN, ARN, merchant, terminal, số tiền, đồng tiền, ngày giao dịch và dòng sao kê. Nếu giao dịch bị void hoặc reversal trước quyết toán, không tạo thêm một khoản mua hàng mới.

### Hoàn tiền và chargeback

Refund/chargeback là sự kiện riêng có mã riêng và tham chiếu giao dịch gốc. Đối soát phải theo dõi số tiền hoàn, số tiền tranh chấp, khoản tạm ghi Có nếu có và kết quả cuối; không ghép refund thành một giao dịch mua mới chỉ vì số tiền bằng nhau.

## 14. File batch, thanh toán lô và payroll

### Mã file/lô

Batch ID nhận diện file hoặc lô tổng thể. Mỗi dòng trong file cần item ID hoặc EndToEndId riêng để đối chiếu từng người nhận. Một file được gửi lại không được tự động tạo lại toàn bộ các dòng đã xử lý thành công.

### Trạng thái theo từng dòng

Một batch có thể có dòng thành công, thất bại, pending hoặc bị từ chối. Lưu trạng thái và mã tham chiếu của từng item; tổng trạng thái file chỉ là kết quả tổng hợp.

### Ví dụ payroll

File trả lương có Batch ID PAY-2026-12-15 với ba dòng:

| Item | EndToEndId | Số tiền | Trạng thái |
|---|---|---:|---|
| 001 | PAY-001 | 20.000.000 | Thành công |
| 002 | PAY-002 | 18.000.000 | Thất bại |
| 003 | PAY-003 | 22.000.000 | Pending |

Tổng file là 60 triệu đồng, nhưng chỉ 20 triệu đã được xác nhận thành công. Dòng thất bại có thể được xử lý lại theo quy tắc; dòng pending phải tra cứu mã gốc trước khi gửi lại. Không gửi lại toàn bộ file như batch mới.

### Batch được gửi lại

Khi file được tải lại do người dùng không thấy phản hồi, hệ thống phải kiểm tra Batch ID và từng item. Các dòng đã thành công giữ nguyên mã giao dịch và không ghi Nợ lần hai; dòng chưa xử lý được tiếp tục theo quy tắc; dòng đã thất bại cần chỉ thị xử lý lại phù hợp.

## 15. Net settlement và giao dịch nhiều-một

Trong một số hệ thống, nhiều giao dịch khách hàng được bù trừ và quyết toán thành một số tiền ròng giữa các thành viên.

### Phân biệt giao dịch gốc với dòng settlement

Giao dịch khách hàng có mã chỉ thị và mã thanh toán riêng. Dòng settlement có Settlement ID, cycle, member, tổng Nợ, tổng Có, phí và số ròng. Dòng settlement không thay thế danh sách giao dịch cấu thành.

### Ví dụ

Giả định trong một chu kỳ:

- Tổng giao dịch gửi đi: 500 triệu đồng.
- Tổng giao dịch nhận vào: 420 triệu đồng.
- Phí/điều chỉnh theo quy tắc: 2 triệu đồng.
- Số tiền ròng phải thanh toán: 82 triệu đồng theo chiều ngân hàng gửi phải trả.

Đây là ví dụ số học đơn giản; cách xác định số ròng thực tế phụ thuộc quy tắc clearing. Đối soát phải khớp tổng giao dịch thành phần, khoản điều chỉnh và settlement amount. Không cố ghép một dòng 82 triệu với một lệnh khách hàng 82 triệu nếu đó là số tổng hợp của nhiều lệnh.

### Dữ liệu thành phần

Lưu Settlement ID, cycle, ngày nghiệp vụ, mã thành viên, danh sách clearing reference, tổng số lượng, tổng Nợ/Có, phí, điều chỉnh và mã thanh toán ròng. Nếu thiếu danh sách thành phần, chuyển ngoại lệ và yêu cầu dữ liệu clearing bổ sung.

## 16. Reversal, refund, return và chargeback

Các sự kiện này có mã riêng nhưng liên quan đến giao dịch gốc.

### Reversal

Reversal đảo toàn bộ hoặc một phần giao dịch trước đó theo quy tắc. Có mã reversal riêng và trường tham chiếu giao dịch gốc. Đối soát phải xác nhận số tiền đảo, tài khoản, ngày giá trị và trạng thái gốc.

### Refund

Refund là khoản hoàn do bên bán/đơn vị chấp nhận thẻ hoặc bên có nghĩa vụ hoàn trả khởi tạo. Refund có mã giao dịch riêng, tham chiếu giao dịch mua gốc và có thể khác ngày/số tiền nếu hoàn một phần.

### Return

Return là khoản thanh toán bị trả lại theo quy tắc mạng thanh toán hoặc ngân hàng nhận. Lưu mã return, lý do, mã clearing gốc, số tiền trả về và bút toán hoàn tương ứng.

### Chargeback

Chargeback là quy trình tranh chấp thẻ có các mã tham chiếu và mốc thời gian riêng. Liên kết hồ sơ chargeback với ARN/giao dịch gốc, mã hồ sơ tranh chấp, chứng cứ, khoản ghi Có tạm thời và kết quả cuối.

### Không ghi đè giao dịch gốc

Không thay đổi mã hoặc xóa giao dịch gốc khi có reversal/refund/return. Giữ quan hệ original_reference → adjustment_reference để kiểm toán có thể tái dựng toàn bộ dòng tiền.

## 17. Xử lý mã thiếu, trùng, sai định dạng hoặc bị cắt

### Thiếu mã tham chiếu

Nếu nguồn không cung cấp EndToEndId hoặc clearing reference, dùng tổ hợp thuộc tính và bằng chứng. Gắn trạng thái reference_missing; không tạo mã giả rồi coi đó là mã do đối tác cấp.

### Mã trùng trong cùng nguồn

Kiểm tra phạm vi duy nhất. Hai bản ghi có cùng số tham chiếu nhưng khác issuer, ngày, scheme hoặc batch có thể là hai giao dịch riêng. Nếu trùng trong cùng phạm vi mà nội dung khác, tạo ngoại lệ duplicate reference.

### Mã bị cắt hoặc biến đổi

Một số sao kê hoặc thông điệp có thể chỉ hiển thị một phần tham chiếu. Lưu chuỗi gốc từ nguồn, chuỗi hiển thị, độ dài và quy tắc cắt nếu biết. Không tự ghép theo hậu tố nếu nhiều giao dịch có cùng phần hậu tố.

### Sai định dạng

Kiểm tra độ dài, ký tự, checksum hoặc pattern theo đặc tả từng loại mã. Mã sai định dạng không được sửa bằng suy đoán; giữ raw value và chuyển ngoại lệ nếu ảnh hưởng ghép.

### Mã thay thế

Nếu đối tác thay mã hoặc cấp mã mới, cần lưu quan hệ mã cũ/mới, lý do, thời điểm và bằng chứng. Không ghi đè làm mất khả năng tìm kiếm bằng mã đã trao đổi với khách hàng.

### Mã khách hàng nhập tự do

Customer reference/remittance information có thể chứa số hóa đơn, nội dung hoặc ký tự tự do. Không dùng làm khóa duy nhất nếu không có quy tắc uniqueness. Có thể dùng như một thuộc tính bổ trợ để tìm ứng viên.

## 18. Xử lý giao dịch chưa rõ kết quả

Unknown xuất hiện khi hệ thống gửi giao dịch nhưng không nhận được phản hồi cuối, hoặc các bên đang có trạng thái không nhất quán.

### Hồ sơ cần lưu

- Mã chỉ thị nghiệp vụ gốc.
- Idempotency key và namespace.
- Tất cả Message ID và quan hệ retry.
- EndToEndId/UETR nếu có.
- Core Transaction ID và Journal/Posting ID.
- Clearing/Network Reference.
- Receiving Bank Reference và Statement Entry Reference.
- Số tiền, đồng tiền, phí, tỷ giá và ngày giá trị.
- Trạng thái từng bên và thời điểm cập nhật cuối.
- Tài khoản nguồn/đích và biến động số dư đã xác nhận.
- Người phụ trách, đơn vị phối hợp và hạn xử lý.

### Nguyên tắc xử lý

- Tra cứu mã chỉ thị gốc và toàn bộ mã liên quan trước khi gửi lại.
- Không tạo chỉ thị mới chỉ vì Message ID không nhận được phản hồi.
- Không ghi Nợ/Ghi Có lần hai khi chưa xác định giao dịch gốc.
- Không giải phóng hold nếu giao dịch có thể đã thành công, trừ khi quy tắc và bằng chứng cho phép.
- Nếu một bên xác nhận thành công và bên kia chưa phản hồi, mở tra soát liên bên.
- Nếu thất bại chắc chắn, ghi nhận trạng thái và giải phóng khoản giữ theo đúng mã.
- Nếu có return/reversal, liên kết với giao dịch gốc và đối chiếu dòng tiền thực tế.

### Phân biệt timeout với thất bại

Timeout chỉ cho biết bên gửi chưa nhận được phản hồi đúng hạn. Nó không chứng minh bên nhận chưa xử lý. Chỉ đánh dấu thất bại khi có phản hồi hoặc bằng chứng đủ tin cậy theo quy tắc rail.

## 19. Đối soát theo các cặp hệ thống

### Kênh với core banking

Đối chiếu Channel Request ID, business instruction ID, idempotency key, Core Transaction ID, số tiền, tài khoản nguồn và trạng thái. Mỗi chỉ thị thành công chỉ tạo số lần ghi Nợ theo đúng nghiệp vụ; các lần retry phải tham chiếu cùng kết quả.

### Core với hệ thống thanh toán

Đối chiếu Core Transaction ID với Message ID, Instruction ID, EndToEndId/UETR và clearing reference. Kiểm tra số tiền gốc, đồng tiền, phí, trạng thái gửi, nhận, từ chối, return và ngày giá trị.

### Hệ thống thanh toán với clearing

Đối chiếu clearing reference, batch/cycle, member ID, số lượng, tổng giá trị và phí. Xác nhận giao dịch được chấp nhận, từ chối, quyết toán hay trả lại.

### Clearing với ngân hàng nhận

Đối chiếu mã clearing, mã giao dịch nhận, tài khoản thụ hưởng, số tiền thực ghi Có, ngày hạch toán và mã sao kê. Chênh lệch phí/tỷ giá phải được phân loại, không gộp vào sai lệch gốc.

### Core với sổ cái

Đối chiếu Core Transaction ID, Journal ID, posting line, tài khoản kế toán, số tiền Nợ/Có và ngày giá trị. Tổng Nợ phải bằng tổng Có theo từng journal/đơn vị tiền tệ theo quy tắc kế toán.

### Sổ cái với sao kê

Đối chiếu mã posting/journal với Statement Entry Reference, số tiền, hướng Nợ/Có, ngày hạch toán, ngày giá trị và số dư sau giao dịch. Nếu sao kê tổng hợp nhiều bút toán, phải có bảng chi tiết thành phần.

## 20. Bảng dữ liệu tham chiếu và trạng thái ghép

Một bảng ánh xạ tham chiếu nên lưu ít nhất các trường sau:

| Nhóm | Trường gợi ý | Ý nghĩa |
|---|---|---|
| Định danh chuẩn | Canonical transaction ID | Mã nội bộ đại diện cho giao dịch nghiệp vụ đã xác định |
| Chỉ thị | Instruction ID, customer reference | Nhận diện yêu cầu gốc và nội dung khách hàng |
| Chống retry | Idempotency key, namespace | Nhận diện cùng yêu cầu gửi lại |
| Thông điệp | Message ID, original message ID | Truy vết từng lần gửi/nhận |
| End-to-end | EndToEndId, UETR | Tham chiếu xuyên suốt khi có |
| Nội bộ | Core transaction ID, journal ID, posting ID | Nối giao dịch với bút toán |
| Liên ngân hàng | Clearing reference, receiving bank reference | Nối các bên thanh toán |
| Sao kê | Statement entry reference, statement ID | Nối với dòng sao kê |
| Thẻ | ARN, RRN, STAN, authorization code | Nối cấp phép, clearing, quyết toán và tranh chấp |
| Lô | Batch ID, item ID, settlement ID | Nối cấp file, từng dòng và quyết toán |
| Quan hệ | Original reference, parent reference | Nối reversal/refund/return với giao dịch gốc |
| Thuộc tính | Amount, currency, direction, value date | Dữ liệu kiểm chứng ghép |
| Nguồn | Issuer, source system, scheme, namespace | Xác định phạm vi của mã |
| Chất lượng | Raw value, normalized value, validation status | Giữ nguyên dữ liệu và kết quả kiểm tra |
| Trạng thái | Match status, confidence, exception reason | Theo dõi kết quả ghép |
| Kiểm toán | Received at, updated at, actor, evidence ID | Truy vết thay đổi và bằng chứng |

### Trạng thái ghép gợi ý

| Trạng thái | Ý nghĩa |
|---|---|
| Unmatched | Chưa tìm được bản ghi đối ứng |
| Candidate | Có ứng viên nhưng chưa đủ căn cứ tự động ghép |
| Matched | Ghép thành công theo quy tắc |
| Partially matched | Chỉ khớp một phần số tiền/số dòng |
| Matched with variance | Đã ghép nhưng còn chênh lệch cần phân loại |
| Duplicate reference | Tham chiếu bị trùng trong cùng phạm vi |
| Ambiguous | Có nhiều ứng viên phù hợp |
| Unknown | Chưa xác định kết quả giao dịch |
| Reversed/Returned | Có sự kiện đảo/trả liên kết với giao dịch gốc |
| Manually resolved | Được xử lý thủ công, có bằng chứng và người duyệt |

Không dùng Matched để biểu thị giao dịch đã thanh toán nếu mới chỉ ghép được mã. Trạng thái đối soát và trạng thái thanh toán phải là hai thuộc tính riêng.

## 21. Kiểm soát dữ liệu tham chiếu và quyền truy cập

### Không ghi đè mã gốc

Mọi giá trị tham chiếu nhận từ khách hàng, ngân hàng đối tác, switch, clearing hoặc sao kê phải được lưu bất biến theo chính sách lưu trữ. Khi chuẩn hóa hoặc sửa mapping, lưu phiên bản và người thực hiện.

### Kiểm tra uniqueness

Quy tắc duy nhất phải xác định theo issuer, scheme, loại mã, namespace và khoảng thời gian. Nếu mã trùng, không tự gộp. Tạo cảnh báo để kiểm tra nguồn, retry, lỗi tích hợp hoặc việc tái sử dụng mã.

### Bảo mật

Tham chiếu có thể tiết lộ thông tin giao dịch, khách hàng hoặc tài khoản. Chỉ người có quyền mới được tìm kiếm/xem dữ liệu chi tiết. Khi xuất báo cáo, che thông tin tài khoản và dữ liệu định danh theo chính sách.

### Thời hạn lưu

Giữ mã gốc, mapping, thông điệp, bút toán và bằng chứng trong thời hạn lưu trữ theo quy định, hợp đồng, sản phẩm và chính sách ngân hàng. Không xóa mapping khi giao dịch đã đóng nếu còn yêu cầu tra soát, tranh chấp hoặc kiểm toán.

## 22. Tải cao và hiệu năng ghép giao dịch

Khi khối lượng thanh toán lớn, việc ghép mã phải nhanh nhưng không được làm sai số dư hoặc bỏ qua giao dịch chưa rõ kết quả.

### Mục tiêu độ trễ

Đặt SLA p95/p99 riêng cho:

- Nhận và lưu mã tham chiếu từ kênh.
- Tạo mã nghiệp vụ và idempotency key.
- Lưu Message ID và phản hồi đối tác.
- Cập nhật cross-reference từ clearing/ngân hàng nhận.
- Ghép tự động giao dịch một-một.
- Tổng hợp batch/net settlement.
- Đưa bản ghi thiếu/trùng/ambiguous vào hàng đợi ngoại lệ.
- Cập nhật trạng thái đối soát và thông báo.

### Kiểm soát tính đúng

- Không dùng tham chiếu thiếu namespace làm khóa toàn cục.
- Không ghi Nợ/Ghi Có dựa trên kết quả fuzzy match chưa được xác minh.
- Không ghép một dòng sao kê cho nhiều chỉ thị độc lập.
- Không đánh dấu thành công chỉ vì đã ghép được mã.
- Không gửi lại giao dịch unknown như một chỉ thị mới.
- Không đánh mất mapping khi một bên cấp mã mới.
- Không để retry tạo thêm hold, posting hoặc settlement.

### Hàng đợi ngoại lệ

Ưu tiên bản ghi có tiền đã ghi Nợ nhưng thiếu phản hồi nhận, giao dịch sắp quá hạn tra soát, sai lệch số dư hoặc tham chiếu trùng. Mỗi bản ghi cần người phụ trách, lý do, thời hạn và trạng thái xử lý.

### Chỉ số giám sát

- Tỷ lệ ghép tự động theo từng rail/kênh.
- Tỷ lệ ghép nhầm được phát hiện qua hậu kiểm.
- Số mã tham chiếu thiếu, trùng, sai định dạng hoặc bị cắt.
- Số giao dịch ambiguous và tuổi tồn đọng.
- Số giao dịch unknown theo thời gian.
- Số retry, số posting trùng và số hold trùng.
- Độ trễ p95/p99 của từng bước ghép.
- Tỷ lệ sai lệch do phí, tỷ giá, ngày giá trị và settlement.
- Thời gian xử lý trung bình và lớn nhất của ngoại lệ.

## 23. Ví dụ tổng hợp đối soát chuyển tiền

Giả định khách hàng lập lệnh chuyển 120.000.000 đồng, phí 11.000 đồng. Kênh gửi lệnh một lần nhưng do timeout gửi lại. Core đã ghi Nợ một lần; clearing và ngân hàng nhận xác nhận người thụ hưởng được ghi Có 120 triệu.

### Bản đồ mã

| Lớp | Mã tham chiếu | Kết quả |
|---|---|---|
| Kênh | CH-00981 | Một yêu cầu khách hàng |
| Chỉ thị | INS-2026-00081 | Một chỉ thị gốc |
| Idempotency | IDEM-A91F | Dùng lại khi retry |
| Message | MSG-0001, MSG-0002 | Hai lần gửi liên kết một chỉ thị |
| End-to-end | E2E-INV-0081 | Cùng tham chiếu nếu luồng bảo toàn |
| Core | CORE-782910 | Một giao dịch đã ghi nhận |
| Journal | JRN-00921 | Một nhóm bút toán |
| Clearing | CLR-55108 | Một khoản thanh toán |
| Ngân hàng nhận | RCV-22170 | Một giao dịch ghi Có |
| Sao kê | STMT-88301 | Dòng ghi Nợ của khách hàng |

### Biến động số dư

| Thành phần | Nợ | Có |
|---|---:|---:|
| Tiền gửi khách hàng | 120.011.000 | |
| Clearing/chuyển tiền đi | | 120.000.000 |
| Thu nhập phí (nếu ghi nhận cùng lúc thu) hoặc Phí phải thu (nếu đã ghi nhận trước) | | 11.000 |

Đối soát không được so số tiền ghi Nợ 120.011.000 với số tiền người thụ hưởng nhận 120.000.000 rồi kết luận sai lệch 11.000 đồng. Phải tách tiền gốc và phí theo mã/loại bút toán. Nếu phí được thu bằng giao dịch riêng, ghép riêng giao dịch phí.

### Nếu là hai lệnh độc lập

Nếu khách hàng xác nhận hai lệnh riêng 60 triệu và 60 triệu, mỗi lệnh có mã chỉ thị/EndToEndId riêng, thì hai giao dịch có thể tạo hai lần ghi Nợ, hai clearing reference và hai dòng sao kê. Tổng tiền gốc là 120 triệu nhưng đó là hai giao dịch độc lập; không gộp thành một chỉ thị chỉ vì tổng tiền giống ví dụ trên.

## 24. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí dưới đây kiểm tra việc tạo, truyền, lưu và ghép mã tham chiếu giữa các bên. Định dạng, trường bắt buộc và phạm vi duy nhất phải lấy từ đặc tả kênh, rail, hệ thống đối tác và chính sách ngân hàng.

| Mã | Điều kiện kiểm tra | Kết quả mong đợi |
|---|---|---|
| RF-01 | Khách hàng xác nhận một chỉ thị chuyển tiền | Có mã chỉ thị nghiệp vụ gốc ổn định |
| RF-02 | Kênh nhận yêu cầu | Có Channel Request ID và liên kết mã chỉ thị |
| RF-03 | Gửi cùng yêu cầu lại sau timeout | Nhận diện bằng idempotency key/mã gốc, không tạo chỉ thị mới |
| RF-04 | Cùng idempotency key nhưng payload thay đổi | Chặn hoặc yêu cầu chỉ thị mới theo quy tắc; không âm thầm đổi nội dung |
| RF-05 | Tạo Message ID | Lưu mã thông điệp và quan hệ với chỉ thị gốc |
| RF-06 | Retry tạo Message ID mới | Các message liên kết cùng một business instruction nếu cùng chỉ thị |
| RF-07 | Rail hỗ trợ EndToEndId | Truyền/lưu giá trị theo đúng đặc tả và giữ raw value |
| RF-08 | Luồng SWIFT áp dụng UETR | Lưu và truy vết UETR xuyên các chặng theo chuẩn |
| RF-09 | Core tiếp nhận giao dịch | Có Core Transaction ID liên kết chỉ thị |
| RF-10 | Ghi sổ giao dịch | Có Journal/Posting ID và dòng bút toán liên quan |
| RF-11 | Switch/clearing trả mã | Lưu Clearing/Network Reference và issuer/scheme |
| RF-12 | Ngân hàng nhận trả mã | Lưu Receiving Bank Reference và liên kết mã gốc |
| RF-13 | Sao kê có mã dòng | Lưu Statement Entry Reference và ngày hạch toán/ngày giá trị |
| RF-14 | Mã tham chiếu có thể lặp giữa issuer | Dùng namespace/issuer/scheme để phân biệt |
| RF-15 | Mã có số 0 đầu hoặc ký tự đặc biệt | Giữ nguyên raw value; chuẩn hóa theo đặc tả, không làm mất dữ liệu |
| RF-16 | Mã bị cắt trên sao kê | Lưu chuỗi hiển thị và mapping đến mã đầy đủ nếu xác minh được |
| RF-17 | Mã sai định dạng | Đưa ngoại lệ; không tự sửa bằng suy đoán |
| RF-18 | Customer reference trùng | Không coi là khóa duy nhất nếu không có quy tắc uniqueness |
| RF-19 | Một chỉ thị tạo nhiều message | Ghép một chỉ thị với các lần truyền, không tạo giao dịch tài chính trùng |
| RF-20 | Một giao dịch tạo nhiều dòng journal | Ghép các posting line về đúng Core Transaction ID |
| RF-21 | Một chỉ thị tạo nhiều phần clearing | Theo dõi từng phần và tổng số tiền còn lại |
| RF-22 | Nhiều chỉ thị được net settlement | Ghép qua Settlement ID và dữ liệu thành phần |
| RF-23 | Batch có nhiều dòng | Có Batch ID và item/reference riêng cho từng dòng |
| RF-24 | Batch được gửi lại | Không xử lý lại các item đã thành công |
| RF-25 | Một item batch pending | Tra cứu mã gốc trước khi gửi lại |
| RF-26 | Chỉ thị chuyển 120 triệu, ghi Nợ 120.011.000 gồm phí | Tách tiền gốc và phí, không báo lệch 11.000 |
| RF-27 | Phí được thu bằng giao dịch riêng | Có mã tham chiếu và bút toán phí riêng |
| RF-28 | Thanh toán ngoại tệ đổi USD sang EUR | Ghép bằng tham chiếu xuyên suốt và đối chiếu từng đồng tiền/tỷ giá/phí |
| RF-29 | Phí OUR/SHA/BEN hoặc thỏa thuận tương ứng | Đối chiếu đúng bên chịu phí và số tiền ròng |
| RF-30 | Giao dịch thẻ có STAN/RRN | Ghép theo phạm vi issuer/acquirer/ngày/rail, không dùng mã đơn lẻ toàn cục |
| RF-31 | Giao dịch thẻ có ARN | Liên kết ARN với giao dịch gốc và hồ sơ tra soát phù hợp |
| RF-32 | Giao dịch thẻ mới cấp phép, chưa quyết toán | Không coi authorization code là mã quyết toán cuối |
| RF-33 | Giao dịch bị reversal | Có mã reversal riêng và original reference |
| RF-34 | Giao dịch refund một phần | Liên kết refund với giao dịch gốc và số tiền hoàn thực tế |
| RF-35 | Clearing trả lại giao dịch | Lưu return reference, lý do và mã giao dịch gốc |
| RF-36 | Chargeback | Liên kết hồ sơ tranh chấp, ARN và giao dịch gốc |
| RF-37 | Một mã tham chiếu trùng trong cùng phạm vi | Tạo ngoại lệ duplicate reference; không tự gộp |
| RF-38 | Nhiều ứng viên cùng phù hợp | Đặt ambiguous và chuyển xử lý, không auto-match tùy tiện |
| RF-39 | Ghép fallback bằng thuộc tính | Dùng nhiều thuộc tính và ngưỡng tin cậy; lưu lý do và bằng chứng |
| RF-40 | Một bản ghi đã được ghép | Không tái sử dụng cho giao dịch khác ngoài quan hệ lô/tổng hợp được định nghĩa |
| RF-41 | Giao dịch đã ghi Nợ nhưng chưa có phản hồi nhận | Giữ unknown và tra soát mã gốc, không ghi Nợ lần hai |
| RF-42 | Một retry của lệnh 50 triệu | Một Core Transaction/clearing/posting gốc và một lần ghi Nợ |
| RF-43 | Hai lệnh riêng cùng số tiền 50 triệu | Hai instruction ID và hai biến động nếu cả hai thành công |
| RF-44 | Hai message ID khác nhau | Không tự kết luận hai giao dịch độc lập |
| RF-45 | Một EndToEndId bị thay bằng mã đối tác | Lưu mapping cũ/mới và bằng chứng nguồn |
| RF-46 | Đối soát core với journal | Tổng Nợ/Có và các dòng posting khớp giao dịch |
| RF-47 | Đối soát clearing với settlement | Tổng thành phần, phí, điều chỉnh và số ròng khớp |
| RF-48 | Đối soát sao kê | Số tiền, hướng Nợ/Có, ngày hạch toán và số dư sau giao dịch khớp |
| RF-49 | Tải cao và độ trễ p95/p99 tăng | Theo dõi SLA; không bỏ qua unknown hoặc làm sai số dư |
| RF-50 | Đóng đối soát | Có đủ mã tham chiếu, mapping, bút toán, trạng thái và bằng chứng xử lý ngoại lệ |

Một ca nghiệm thu phải có chỉ thị khách hàng, mã gốc, mã từng bên, thông điệp, bút toán, clearing/settlement, dòng sao kê và biến động số dư. Với retry, chứng minh nhiều lần truyền chỉ liên kết đến một chỉ thị và một lần ghi Nợ/thanh toán. Với hai lệnh độc lập, chứng minh hai mã chỉ thị, hai xác nhận và hai chuỗi tham chiếu riêng; số tiền có thể giống nhau nhưng không được gộp.

## 25. Những lỗi đối soát cần tránh

- Dùng Message ID làm mã giao dịch tài chính.
- Dùng customer reference tự do làm khóa duy nhất.
- Dùng STAN/RRN đơn lẻ mà không có issuer, scheme, ngày hoặc namespace.
- Nhầm authorization code với mã quyết toán thẻ.
- Coi UETR/EndToEndId thay thế được mã core và mã bút toán.
- Ghi đè mã tham chiếu gốc khi đối tác cấp mã mới.
- Bỏ số 0 đầu hoặc chuẩn hóa chuỗi không theo đặc tả.
- Ghép theo số tiền và thời gian mà không kiểm tra tài khoản/người thụ hưởng.
- Ghép một dòng sao kê với hai lệnh độc lập.
- Coi một dòng settlement ròng là một giao dịch khách hàng.
- Gửi lại cả batch khi một số item đã thành công.
- Đánh dấu thành công chỉ vì tìm được mã tham chiếu.
- Coi timeout là thất bại chắc chắn.
- Ghi Nợ lần hai khi retry.
- Gộp hai lệnh hợp lệ chỉ vì cùng tài khoản và số tiền.
- Xóa giao dịch gốc khi có reversal/refund/return.
- Không tách phí, thuế, tỷ giá và số tiền người thụ hưởng nhận.
- Đóng unknown mà không có phản hồi/đối chiếu đủ căn cứ.
- Không lưu người xử lý, thời điểm và bằng chứng ghép thủ công.

Mã tham chiếu chỉ có ý nghĩa khi biết ai phát hành, thuộc phạm vi nào và liên kết với sự kiện nghiệp vụ nào. Đối soát cần duy trì bản đồ mã từ chỉ thị khách hàng qua kênh, core, thông điệp, clearing, ngân hàng nhận, bút toán và sao kê. Ghép chính xác giúp chứng minh một giao dịch đã được xử lý đúng một lần; các lần retry được nối về chỉ thị gốc, còn hai chỉ thị hợp lệ phải có hai chuỗi tham chiếu và hai biến động số dư riêng.
