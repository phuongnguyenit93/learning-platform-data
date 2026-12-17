# Đối chiếu khoản hoàn một phần với phí và tiền gốc còn lại

## 1. Mục tiêu nghiệp vụ

Một lệnh chuyển tiền đã được ghi Nợ và thanh toán ra ngoài có thể chỉ được hoàn lại một phần. Ngân hàng nhận lệnh có thể trả lại một phần tiền gốc do một phần thông tin thụ hưởng sai, một phần khoản thanh toán không được chấp nhận, hoặc chỉ một phần nghĩa vụ bị hủy. Số tiền thực tế về tài khoản thanh toán của ngân hàng nguồn có thể thấp hơn số tiền gốc được trả lại vì ngân hàng trung gian hoặc ngân hàng nhận khấu trừ phí. Phí chuyển ban đầu, phí hoàn và phí trung gian có thể do các bên khác nhau chịu.

Nếu chỉ nhìn một dòng tiền vào, ngân hàng dễ nhầm số tiền hoàn ròng với tiền gốc được trả lại; nhầm phí bị khấu trừ thành phần gốc còn thiếu; hoặc ghi Có cho khách hàng sai số tiền. Nếu chỉ nhìn số tiền gốc ban đầu trừ số tiền hoàn, ngân hàng có thể bỏ sót phần gốc chưa settlement, phí chưa được hoàn và khoản phải thu/phải trả còn mở.

Bài học tập trung vào việc tách bạch:

- Tiền gốc khách yêu cầu chuyển.
- Tiền gốc ngân hàng thực sự đã gửi/settlement.
- Tiền gốc được đối tác trả lại từng phần.
- Tiền gốc còn được giữ ở phía người hưởng hoặc đã thanh toán ròng.
- Phí chuyển ban đầu.
- Phí ngân hàng trung gian/ngân hàng nhận.
- Phí phát sinh khi hoàn.
- Số tiền thực tế về tài khoản nostro/vostro.
- Số tiền thực tế được ghi Có lại cho khách hàng.

Các câu hỏi nghiệp vụ cần trả lời:

- Khoản hoàn có tham chiếu đúng giao dịch gốc không?
- Đây là partial return, partial settlement, refund hay reversal?
- Số tiền trên thông điệp hoàn là gross principal hay net proceeds sau phí?
- Phí nào bị trừ khỏi tiền gốc, phí nào thu riêng và ai chịu?
- Ngân hàng đã nhận được tiền hoàn hay mới chỉ nhận thông điệp thông báo?
- Phần gốc còn lại đang được người hưởng giữ, đang chờ settlement hay đang được tra soát?
- Phí chuyển ban đầu có được hoàn theo hợp đồng không?
- Khách hàng được ghi Có gross hay net?
- Một thông điệp hoàn bị gửi lại có tạo khoản hoàn lần hai không?
- Hai khoản hoàn từng phần độc lập có bị gộp hoặc loại nhầm không?
- Số dư khách hàng, payable/receivable, nostro và phí thay đổi thế nào?
- Cuối ngày còn khoản gốc, phí hoặc dòng tiền nào chưa đối soát?

Quy tắc phí, ngày giá trị, thời hạn settlement và điều kiện ghi Có phụ thuộc sản phẩm, chỉ thị chuyển tiền, thỏa thuận phân bổ phí, quy tắc mạng thanh toán và chính sách ngân hàng. Các số liệu trong ví dụ là giả định để minh họa cách đối chiếu, không phải biểu phí hay chuẩn bắt buộc.

## 2. Thuật ngữ và phạm vi

### 2.1. Tiền gốc chuyển (principal)

Là số tiền khách chỉ thị chuyển cho người thụ hưởng, không bao gồm phí ngân hàng nếu phí được thu riêng. Đây là cơ sở để xác định số tiền đã gửi, số tiền bị trả lại và số tiền còn được thanh toán ròng.

### 2.2. Khoản hoàn (return)

Khoản tiền được ngân hàng nhận/đối tác trả lại theo luồng thanh toán gốc, thường có tham chiếu giao dịch ban đầu và lý do trả lại. Khoản hoàn có thể là toàn bộ hoặc một phần tiền gốc. Một khoản hoàn một phần không tự động làm toàn bộ giao dịch gốc thất bại.

### 2.3. Hoàn tiền (refund)

Là một giao dịch hoàn tiền mới do người bán/người nhận hoặc bên có thẩm quyền khởi tạo sau giao dịch ban đầu. Refund có thể là một phần, nhưng có chỉ thị và tham chiếu riêng. Không mặc định refund là return của hệ thống thanh toán.

### 2.4. Đảo giao dịch (reversal)

Là bút toán hoặc sự kiện đảo tác động của giao dịch gốc do giao dịch bị hủy, ghi sai hoặc cần sửa theo quy tắc. Reversal phải liên kết với giao dịch/journal gốc và chỉ đảo phần tác động tương ứng. Không dùng reversal để ghi nhận một khoản hoàn thương mại mới.

### 2.5. Thanh toán một phần (partial settlement)

Là trường hợp chỉ một phần tiền gốc ban đầu được settlement ra ngoài; phần còn lại chưa được thanh toán. Đây là trạng thái của khoản tiền gốc chưa đi hết luồng thanh toán. Nó khác với partial return, xảy ra sau khi một phần tiền đã được gửi/settlement và sau đó được trả lại.

### 2.6. Phí

Phí có thể phát sinh ở nhiều điểm:

- Phí chuyển tiền ban đầu do ngân hàng nguồn thu.
- Phí ngân hàng gửi/đại lý hoặc ngân hàng trung gian.
- Phí ngân hàng nhận/người thụ hưởng chịu.
- Phí xử lý return.
- Phí tra soát/recall nếu có căn cứ thu.
- Phí quy đổi ngoại tệ hoặc chênh lệch tỷ giá.

Phải xác định từng khoản phí có nằm trong số tiền gốc, bị khấu trừ khỏi dòng tiền, được thu riêng hay được hoàn riêng. Không gộp tất cả thành một trường “số tiền hoàn”.

## 3. Phân biệt các số tiền phải theo dõi

| Số tiền | Ý nghĩa | Nguồn xác nhận |
|---|---|---|
| Original Principal | Tiền gốc khách yêu cầu chuyển | Chỉ thị đã xác thực |
| Accepted Principal | Tiền gốc ngân hàng chấp nhận xử lý | Core/payment hub |
| Settled Outbound Principal | Tiền gốc thực tế đã settlement ra ngoài | Clearing/settlement/sao kê |
| Unsettled Principal | Phần gốc còn chờ settlement hoặc bị hủy trước settlement | Trạng thái thanh toán |
| Gross Returned Principal | Tiền gốc được đối tác xác nhận trả lại trước khi trừ phí | Return message/statement |
| Return Fee Deducted | Phí bị khấu trừ khỏi khoản hoàn | Chi tiết phí của đối tác |
| Net Return Proceeds | Tiền thực tế về tài khoản ngân hàng sau khấu trừ | Sao kê nostro/vostro |
| Customer Refund Credit | Số tiền thực tế ngân hàng ghi Có lại cho khách | Journal/sổ phụ |
| Original Transfer Fee | Phí chuyển ban đầu | Biểu phí và journal |
| Return/Recall Fee | Phí xử lý hoàn/thu hồi | Thông báo phí và journal |
| Remaining Net Principal | Gốc đã chuyển ròng và chưa được trả lại | Tính từ settlement và các khoản hoàn hợp lệ |

Số tiền trên return message có thể là gross principal, trong khi sao kê nostro chỉ thể hiện net proceeds. Cần đọc đúng định nghĩa trường và quy tắc của đối tác. Không giả định một trường Amount luôn là số tiền khách sẽ nhận.

## 4. Mô hình tách gốc và phí

### 4.1. Phương trình tiền gốc

Với một lệnh chuyển tiền:

~~~text
Original Principal
= Settled Outbound Principal
  + Unsettled Principal
~~~

Nếu có nhiều khoản hoàn một phần hợp lệ:

~~~text
Settled Outbound Principal
= Total Gross Returned Principal
  + Remaining Net Principal
~~~

Trong đó Total Gross Returned Principal là tổng các khoản hoàn gốc đã xác nhận, sau khi loại trừ message retry hoặc khoản hoàn trùng. Remaining Net Principal là phần gốc đã settlement ra ngoài nhưng chưa được trả lại.

Nếu giao dịch ban đầu chỉ settlement một phần, phần chưa settlement phải theo dõi riêng; không coi đó là tiền đã chuyển ròng cho người hưởng.

### 4.2. Phương trình tiền hoàn ròng

~~~text
Net Return Proceeds
= Gross Returned Principal
  - Fees Deducted from Return
  +/- FX Difference (if applicable)
~~~

Phí bị khấu trừ không làm giảm số tiền gốc được xác nhận trả lại nếu thông điệp đối tác xác nhận gross principal. Nó làm giảm dòng tiền thực tế nhận về.

### 4.3. Phí chuyển ban đầu

Phí chuyển ban đầu được theo dõi riêng với tiền gốc. Nếu giao dịch chỉ được hoàn một phần, phí ban đầu không tự động được hoàn theo cùng tỷ lệ. Việc hoàn phí phụ thuộc biểu phí, nguyên nhân return, hợp đồng và quyết định ngân hàng.

### 4.4. Phí hoàn

Phí xử lý return/recall có thể được:

- Ngân hàng nguồn chịu.
- Khách hàng chịu theo thỏa thuận và thông báo.
- Ngân hàng nhận hoặc bên khác chịu.
- Khấu trừ trực tiếp vào tiền hoàn.
- Thu riêng từ tài khoản khách.

Phải lưu bên chịu phí và căn cứ. Không khấu trừ phí vào tiền gốc nếu chỉ thị hoặc hợp đồng không cho phép.

## 5. Phân biệt partial return, partial settlement, refund và reversal

| Tình huống | Bản chất | Ảnh hưởng tiền gốc | Cách theo dõi |
|---|---|---|---|
| Partial settlement | Chỉ một phần lệnh gốc được thanh toán ra ngoài | Phần chưa settlement vẫn đang chờ/chưa đi | Theo dõi số gốc đã settlement và số chưa settlement |
| Partial return | Một phần tiền đã gửi/settlement được trả lại | Giảm phần gốc đã chuyển ròng | Return tham chiếu giao dịch gốc |
| Refund | Bên nhận chủ động hoàn lại một phần sau giao dịch | Phát sinh dòng tiền hoàn mới | Giao dịch refund riêng, liên kết giao dịch mua/chuyển ban đầu |
| Reversal | Đảo một tác động giao dịch/bút toán theo quy tắc | Đảo đúng phần tác động gốc | Bút toán reversal liên kết journal gốc |
| Fee adjustment | Điều chỉnh phí thu sai/hoàn phí | Không thay đổi gốc chuyển nếu chỉ điều chỉnh phí | Journal phí riêng |
| Recall request | Yêu cầu thu hồi lệnh đã gửi | Chưa làm tiền quay về | Theo dõi yêu cầu và kết quả recall riêng |

Ví dụ lệnh 10 triệu chỉ settlement 7 triệu, còn 3 triệu chưa settlement: đây là partial settlement. Nếu 7 triệu đã settlement rồi ngân hàng nhận trả lại 2 triệu, đây là partial return; phần gốc đã chuyển ròng là 5 triệu và 3 triệu ban đầu vẫn chưa settlement. Không cộng 3 triệu chưa gửi vào số tiền hoàn.

## 6. Xác định bên chịu phí

### 6.1. Phí do khách hàng chịu

Nếu khách hàng chịu phí ngân hàng trung gian hoặc phí hoàn, số tiền khách nhận có thể thấp hơn gross returned principal. Việc khấu trừ phải được cho phép theo chỉ thị/hợp đồng và được thể hiện minh bạch trên sao kê.

### 6.2. Phí do ngân hàng nguồn chịu

Nếu ngân hàng nguồn chịu phí, khách hàng được ghi Có đủ gross returned principal; phần phí khấu trừ là chi phí của ngân hàng. Không làm giảm khoản hoàn gốc của khách.

### 6.3. Phí do người thụ hưởng chịu

Nếu người thụ hưởng chịu phí, khoản phí thường được khấu trừ ở phía nhận hoặc theo cơ chế thanh toán. Ngân hàng nguồn cần đối chiếu đúng số tiền gross/net và không tự thu thêm phí từ khách gửi.

### 6.4. Phí OUR/SHA/BEN hoặc thỏa thuận tương đương

Với một số luồng chuyển tiền quốc tế, chỉ thị phân bổ phí có thể quy định bên gửi chịu toàn bộ phí, chia sẻ phí hoặc người hưởng chịu phí. Cần đọc đúng lựa chọn phí và điều kiện áp dụng cho cả khoản hoàn. Không suy ra bên chịu phí của return chỉ từ cách phí ban đầu được thu; một return có thể chịu biểu phí/điều kiện khác.

### 6.5. Phí phải được tách theo nguồn

Một bảng phí cần có tối thiểu:

| Trường | Nội dung |
|---|---|
| Fee ID | Mã khoản phí |
| Fee Type | Phí chuyển, phí trung gian, phí return, phí recall, phí FX |
| Fee Amount/Currency | Số tiền và đồng tiền |
| Fee Payer | Khách gửi, ngân hàng nguồn, người hưởng, ngân hàng nhận hoặc bên khác |
| Deduction Point | Trừ khi gửi, khi settlement, khi return hoặc thu riêng |
| Evidence | Biểu phí, hợp đồng, thông điệp đối tác |
| Refundable | Có được hoàn không |
| Journal Reference | Mã bút toán phí |

## 7. Dữ liệu cần có để đối chiếu khoản hoàn một phần

| Nhóm | Trường dữ liệu |
|---|---|
| Giao dịch gốc | Original Transaction ID, Request ID, Bank Transaction ID |
| Khoản hoàn | Return ID, Original Reference, Return Message ID, Return Reason Code |
| Chỉ thị | Tài khoản nguồn, người thụ hưởng, số tiền gốc, đồng tiền |
| Gốc thanh toán | Accepted Amount, Settled Amount, Unsettled Amount |
| Gốc hoàn | Gross Return Amount, Return Currency, Return Value Date |
| Phí | Original Fee, Intermediary Fee, Return Fee, Fee Payer |
| Dòng tiền | Net Return Proceeds, Nostro Statement Reference, Settlement Reference |
| Số dư | Ledger Balance, Available Balance, Hold, Payable/Receivable |
| Thời gian | Instruction Time, Posting Time, Return Event Time, Received Time, Value Date |
| Trạng thái | Posted, Settled, Partially Returned, Pending, Rejected, Unknown Outcome |
| Đối soát | Match Status, Mismatch Code, Aging, Case Owner |

Một khoản hoàn phải liên kết được với giao dịch gốc và có mã riêng. Nếu một giao dịch có nhiều khoản hoàn từng phần, mỗi khoản cần một Return ID riêng và số thứ tự/sequence nếu đối tác cung cấp.

## 8. Quy trình xử lý khoản hoàn một phần

1. Nhận return message hoặc dòng tiền hoàn từ đối tác.
2. Xác minh nguồn gửi, chữ ký/tham chiếu và tính hợp lệ của thông điệp.
3. Ghép với Original Transaction ID và giao dịch thanh toán gốc.
4. Kiểm tra giao dịch gốc đã settlement bao nhiêu.
5. Xác định Return Amount là gross principal hay net proceeds.
6. Tách từng loại phí và xác định bên chịu.
7. Kiểm tra các khoản return trước đó để tính tổng gốc đã trả.
8. Phát hiện retry/duplicate message và loại trừ khoản trùng.
9. Kiểm tra số tiền gốc hoàn lũy kế không vượt gốc đã settlement.
10. Xác nhận tiền thực tế về nostro hoặc căn cứ cho phép ghi Có sớm.
11. Ghi nhận khoản phải trả hoàn khách hoặc tài khoản trung gian phù hợp.
12. Ghi Có khách hàng theo gross/net được phép.
13. Hạch toán phí riêng, không trộn vào tiền gốc.
14. Cập nhật gốc còn chuyển ròng và số dư payable/receivable.
15. Gửi thông báo thể hiện tiền gốc, phí, số tiền thực nhận và gốc còn lại.
16. Đối soát sổ phụ, GL, clearing, settlement và sao kê.
17. Chuyển phần chưa rõ sang hàng đợi tra soát với người phụ trách và thời hạn.

Nếu chỉ có thông điệp thông báo return mà tiền chưa về, không tự động kết luận đã nhận được tiền. Nếu ngân hàng cho phép ghi Có khách trước khi nhận tiền, phải có quyết định chấp nhận rủi ro, tài khoản phải thu và cơ chế xử lý khi tiền không về.

## 9. Ví dụ tổng hợp: Chuyển 10 triệu, hoàn một phần và bị khấu trừ phí

### 9.1. Dữ kiện

Khách A chuyển 10.000.000 VND cho người hưởng B qua ngân hàng khác. Ngân hàng nguồn thu phí chuyển ban đầu 20.000 VND riêng từ tài khoản A. Giao dịch gốc đã settlement đủ 10 triệu. Sau đó ngân hàng nguồn nhận thông báo hoàn một phần gross principal 3.000.000 VND. Ngân hàng trung gian khấu trừ phí 30.000 VND khỏi khoản hoàn nên số tiền thực tế về tài khoản nostro là 2.970.000 VND.

Giả định:

- Phí chuyển ban đầu 20.000 VND không được hoàn theo biểu phí.
- Phí trung gian 30.000 VND được ngân hàng nguồn chịu trong trường hợp A.
- Không có chênh lệch tỷ giá.
- Khoản hoàn 3 triệu đã được xác nhận và tiền đã về tài khoản thanh toán.

### 9.2. Khi ghi nhận giao dịch gốc

Ngân hàng ghi Nợ khách hàng cả gốc và phí:

~~~text
Nợ  Tiền gửi khách hàng A                 10.020.000
Có  Phải trả thanh toán liên ngân hàng     10.000.000
Có  Thu nhập phí chuyển tiền                   20.000
~~~

Khi settlement:

~~~text
Nợ  Phải trả thanh toán liên ngân hàng     10.000.000
Có  Tài khoản thanh toán/nostro            10.000.000
~~~

### 9.3. Khi nhận khoản hoàn gross 3 triệu, net về 2,97 triệu

Do ngân hàng nguồn chịu phí trung gian:

~~~text
Nợ  Tài khoản thanh toán/nostro             2.970.000
Nợ  Chi phí ngân hàng đại lý                   30.000
Có  Phải trả khoản hoàn cho khách hàng      3.000.000
~~~

Khi ghi Có lại khách hàng:

~~~text
Nợ  Phải trả khoản hoàn cho khách hàng      3.000.000
Có  Tiền gửi khách hàng A                  3.000.000
~~~

Khoản 30.000 VND là chi phí ngân hàng nguồn. Khách được ghi Có đủ 3 triệu tiền gốc hoàn. Phí chuyển ban đầu 20.000 VND vẫn được giữ theo giả định.

### 9.4. Đối chiếu tiền gốc

| Thành phần | Số tiền |
|---|---:|
| Gốc ban đầu đã settlement | 10.000.000 |
| Gốc hoàn một phần | 3.000.000 |
| Gốc còn chuyển ròng | 7.000.000 |

### 9.5. Đối chiếu dòng tiền và phí

| Thành phần | Số tiền |
|---|---:|
| Tiền gốc đã chuyển ra | 10.000.000 |
| Tiền hoàn thực nhận về nostro | 2.970.000 |
| Phí trung gian khấu trừ từ khoản hoàn | 30.000 |
| Dòng tiền ròng đã ra ngoài | 7.030.000 |
| Phí chuyển ban đầu khách đã trả | 20.000 |
| Khách được ghi Có lại | 3.000.000 |

Không kết luận gốc còn chuyển ròng là 7.030.000 VND. Con số 7.030.000 gồm 7 triệu gốc và 30.000 phí trung gian do ngân hàng nguồn chịu; gốc còn chuyển ròng là 7 triệu.

## 10. Trường hợp khách hàng chịu phí trung gian khấu trừ từ khoản hoàn

Giữ nguyên dữ kiện ví dụ trên, nhưng thỏa thuận cho phép khách hàng chịu phí trung gian 30.000 VND và ngân hàng thông báo rõ số tiền hoàn ròng.

Khi nhận tiền:

~~~text
Nợ  Tài khoản thanh toán/nostro             2.970.000
Nợ  Chi phí ngân hàng đại lý                   30.000
Có  Phải trả khoản hoàn gross cho khách      3.000.000
~~~

Khi phân bổ gross return cho khách, khấu trừ phí theo thỏa thuận:

~~~text
Nợ  Phải trả khoản hoàn gross cho khách      3.000.000
Có  Tiền gửi khách hàng A                  2.970.000
Có  Thu hồi phí ngân hàng đại lý               30.000
~~~

Việc ghi nhận chi phí và khoản thu hồi phí phải theo sơ đồ kế toán của ngân hàng. Có thể sử dụng tài khoản phải thu/phải trả phí trung gian thay cho bút toán thu hồi trực tiếp, tùy thời điểm ghi nhận và chính sách. Kết quả nghiệp vụ cần bảo đảm:

- Gross principal returned: 3.000.000 VND.
- Intermediary fee borne by customer: 30.000 VND.
- Customer credit: 2.970.000 VND.
- Remaining net principal: 7.000.000 VND.
- Original transfer fee: 20.000 VND, xử lý riêng theo điều kiện hoàn phí.

Không ghi nhận phí trung gian vừa là chi phí ngân hàng chịu vừa là khoản khách chịu mà không có bút toán thu hồi/đối ứng rõ ràng.

## 11. Trường hợp phí chuyển ban đầu được hoàn riêng

Nếu chính sách quy định phí chuyển ban đầu 20.000 VND được hoàn khi có return đủ điều kiện, khoản phí này là một điều chỉnh phí riêng, không làm thay đổi gross principal returned.

Bút toán minh họa hoàn phí:

~~~text
Nợ  Thu nhập phí chuyển tiền                  20.000
Có  Tiền gửi khách hàng A                     20.000
~~~

Nếu phí đã ghi nhận ở kỳ kế toán trước hoặc được phân loại vào tài khoản khác, dùng tài khoản điều chỉnh phù hợp. Phải liên kết journal phí gốc và journal hoàn phí. Không cộng 20.000 VND vào tiền gốc hoàn 3 triệu.

## 12. Phân biệt khoản hoàn một phần với khoản hoàn nhiều lần

Một giao dịch gốc có thể có nhiều khoản hoàn từng phần. Ví dụ:

| Return ID | Gross principal returned | Phí bị khấu trừ | Net proceeds |
|---|---:|---:|---:|
| RET-01 | 2.000.000 | 20.000 | 1.980.000 |
| RET-02 | 1.000.000 | 10.000 | 990.000 |
| Tổng | 3.000.000 | 30.000 | 2.970.000 |

Nếu hai khoản return là hai sự kiện độc lập và đã xác nhận, tổng gốc hoàn là 3 triệu. Không loại RET-02 chỉ vì số tiền, phí và ngày gần giống RET-01. Ngược lại, nếu RET-01 bị gửi lại cùng Return Message ID, đó là retry/duplicate message và không được cộng thêm 2 triệu.

Tổng gross return hợp lệ lũy kế không được vượt số gốc đã settlement, trừ trường hợp có khoản điều chỉnh riêng có căn cứ. Nếu vượt, đưa vào ngoại lệ; không tự giới hạn số tiền rồi đóng đối soát.

## 13. Trường hợp giao dịch gốc chỉ settlement một phần

Giả định lệnh gốc 10.000.000 VND nhưng ngày đầu chỉ settlement 7.000.000 VND; 3.000.000 VND còn lại chưa settlement. Sau đó ngân hàng nhận return 2.000.000 VND từ phần đã settlement.

| Thành phần | Số tiền |
|---|---:|
| Original principal | 10.000.000 |
| Đã settlement ra ngoài | 7.000.000 |
| Chưa settlement | 3.000.000 |
| Gross principal returned | 2.000.000 |
| Gốc đã chuyển ròng | 5.000.000 |

Phương trình:

~~~text
10.000.000
= 3.000.000 chưa settlement
  + 2.000.000 đã trả lại
  + 5.000.000 đã chuyển ròng
~~~

Không coi 3 triệu chưa settlement là tiền hoàn. Không ghi Có khách 5 triệu chỉ vì 2 triệu được trả lại; số tiền hoàn khách nhận còn phụ thuộc phí và bên chịu phí.

## 14. Phân biệt khoản hoàn gốc với phí bị khấu trừ

### 14.1. Gross return và net proceeds

Nếu return message xác nhận gross principal 3 triệu và sao kê nostro có dòng tiền 2,97 triệu, chênh lệch 30.000 VND phải được giải thích bằng phí hoặc khoản khấu trừ có căn cứ.

### 14.2. Không bù phí vào gốc

Không ghi nhận gross return 2,97 triệu chỉ vì tiền về nostro là 2,97 triệu nếu đối tác xác nhận 3 triệu gốc và 30.000 phí. Cách ghi này làm sai remaining net principal từ 7 triệu thành 7,03 triệu.

### 14.3. Phí không có căn cứ

Nếu đối tác khấu trừ 30.000 VND nhưng không cung cấp fee code, thông báo phí hoặc căn cứ hợp đồng:

- Ghi nhận sai lệch giữa gross return và net proceeds.
- Giữ phần chênh ở tài khoản chờ/receivable theo chính sách.
- Tra soát đối tác.
- Không tự gán phí cho khách.
- Chỉ tất toán khi có căn cứ hoặc quyết định xử lý.

### 14.4. Phí tính bằng đồng tiền khác

Nếu tiền gốc và phí khác đồng tiền, lưu nguyên số tiền/đồng tiền từng khoản, tỷ giá và thời điểm quy đổi. Không cộng trực tiếp hai số tiền khác đồng tiền. Chênh lệch tỷ giá được theo dõi riêng.

## 15. Bút toán tại ngân hàng nguồn

### 15.1. Khi ghi Nợ giao dịch gốc

~~~text
Nợ  Tiền gửi khách hàng nguồn
Có  Phải trả thanh toán liên ngân hàng
~~~

Phí chuyển ban đầu được hạch toán riêng theo biểu phí:

~~~text
Nợ  Tiền gửi khách hàng nguồn
Có  Thu nhập phí dịch vụ
~~~

### 15.2. Khi settlement gốc

~~~text
Nợ  Phải trả thanh toán liên ngân hàng
Có  Tài khoản thanh toán/nostro
~~~

### 15.3. Khi nhận thông báo return nhưng chưa nhận tiền

Thông điệp return chưa chứng minh tiền đã về. Ngân hàng cập nhật trạng thái và theo dõi khoản chờ theo quy tắc; không tự ghi tăng nostro hoặc ghi Có khách nếu chưa có căn cứ ghi nhận.

### 15.4. Khi nhận gross return và net proceeds

Nếu ngân hàng chịu phí:

~~~text
Nợ  Nostro                                  Net Return Proceeds
Nợ  Chi phí ngân hàng đại lý                Fee Deducted
Có  Phải trả khoản hoàn cho khách           Gross Returned Principal
~~~

Nếu khách chịu phí, phần phải trả khách được phân bổ thành net credit và khoản phí thu hồi/được khấu trừ theo sơ đồ kế toán được phê duyệt. Không tự suy ra bút toán từ riêng số tiền net.

### 15.5. Khi ghi Có khách

~~~text
Nợ  Phải trả khoản hoàn cho khách
Có  Tiền gửi khách hàng
~~~

Số tiền Có khách bằng gross hoặc net theo thỏa thuận chịu phí. Mã journal phải liên kết Return ID và Original Transaction ID.

## 16. Bút toán tại ngân hàng nhận

Nếu ngân hàng nhận đã ghi Có người hưởng và sau đó trả lại một phần tiền:

Khi ghi Có ban đầu:

~~~text
Nợ  Tài khoản thanh toán/nostro
Có  Tiền gửi khách hàng người hưởng
~~~

Khi xác nhận khoản return 3 triệu:

~~~text
Nợ  Tiền gửi khách hàng người hưởng
Có  Phải trả khoản return
~~~

Khi settlement tiền trả lại:

~~~text
Nợ  Phải trả khoản return
Có  Tài khoản thanh toán/nostro
~~~

Nếu số dư người hưởng không đủ hoặc tiền đã được sử dụng, ngân hàng nhận phải xử lý theo quyền thu hồi, thỏa thuận tài khoản và quy định áp dụng. Không tự động ghi Nợ làm tài khoản âm nếu không có căn cứ. Khoản return chưa thu được phải được theo dõi riêng, có chủ sở hữu và thời hạn.

## 17. Xử lý phí hoàn và phí thu hồi

Phí hoàn có thể được thu riêng từ khách, khấu trừ khỏi gross return hoặc do ngân hàng chịu. Trước khi hạch toán cần xác định:

- Phí có nằm trong biểu phí áp dụng tại thời điểm giao dịch không?
- Khách đã được thông báo và chấp thuận chưa?
- Phí áp dụng cho return một phần hay chỉ return toàn bộ?
- Phí tính theo lần, theo tỷ lệ hay theo số tiền?
- Có mức tối thiểu/tối đa không?
- Phí có bị đối tác khấu trừ trước khi tiền về không?
- Phí có hoàn nếu yêu cầu recall thất bại không?

Phí xử lý return và phí chuyển ban đầu là hai khoản khác nhau. Nếu khách được hoàn gốc nhưng bị thu phí return, sao kê cần thể hiện riêng tiền gốc được hoàn và phí bị thu. Không làm khách hiểu rằng phần phí là tiền gốc chưa được trả lại.

## 18. Ngoại tệ và chênh lệch tỷ giá

Nếu chuyển tiền gốc bằng USD nhưng tài khoản nguồn bằng VND, khoản return có thể về USD và được quy đổi sang VND ở thời điểm khác:

- Lưu gross returned principal bằng USD.
- Lưu phí khấu trừ bằng USD hoặc đồng tiền phí.
- Lưu net USD về nostro.
- Lưu tỷ giá ban đầu và tỷ giá khi nhận return.
- Xác định số VND ghi Có khách theo điều khoản.
- Hạch toán lãi/lỗ tỷ giá riêng.

Không coi chênh lệch VND do tỷ giá là phí trung gian nếu không có fee evidence. Nếu return một phần, phải xác định phần gốc USD còn chuyển ròng; số VND tương ứng có thể thay đổi theo tỷ giá.

## 19. Phân biệt retry khoản hoàn với nhiều khoản hoàn hợp lệ

### 19.1. Retry cùng Return ID

Đối tác gửi Return Message RET-701 gross 3.000.000 VND. Ngân hàng đã ghi nhận và trả ACK nhưng ACK bị mất; đối tác gửi lại RET-701.

Đây là một khoản hoàn, hai lần truyền message:

- Giữ một Return ID.
- Chỉ ghi nhận gross return 3 triệu một lần.
- Chỉ ghi nhận fee deduction một lần.
- Không ghi Có khách hai lần.
- Không tăng nostro/receivable/payable hai lần.
- Trả trạng thái của lần xử lý gốc.

### 19.2. Hai khoản hoàn từng phần độc lập

Đối tác gửi RET-702 gross 2 triệu và RET-703 gross 1 triệu, cả hai có reference riêng và là hai sự kiện hoàn hợp lệ. Tổng gốc hoàn là 3 triệu. Mỗi khoản có fee breakdown, settlement reference và ngày giá trị riêng.

### 19.3. Hai Return ID nhưng cùng một khoản tiền

Nếu hai Return ID khác nhau nhưng cùng dẫn chiếu một dòng settlement/return reference hoặc một sự kiện gốc, không tự động cộng cả hai. Tra soát đối tác để xác định đây là hai khoản hoàn thật hay một khoản được phát lại với mã mới.

### 19.4. Bảng phân biệt

| Tiêu chí | Retry cùng khoản hoàn | Hai khoản hoàn độc lập |
|---|---|---|
| Return ID | Cùng mã hoặc cùng event gốc | Mã riêng, sự kiện riêng |
| Original Transaction ID | Cùng giao dịch gốc | Có thể cùng giao dịch gốc |
| Settlement reference | Một dòng tiền | Hai dòng tiền hoặc hai phần settlement riêng |
| Gross principal | Tính một lần | Cộng từng khoản hợp lệ |
| Fee deduction | Tính một lần | Đối chiếu từng khoản |
| Customer credit | Một lần theo tổng entitlement | Từng lần theo từng entitlement |

Không dùng riêng số tiền và ngày để phát hiện duplicate. Một giao dịch gốc có thể được hoàn nhiều lần với số tiền nhỏ hơn.

## 20. Xử lý giao dịch chưa rõ kết quả

### 20.1. Chỉ có return message

Nếu nhận message báo hoàn nhưng chưa có dòng tiền:

- Lưu trạng thái Return Not Settled/Return Pending.
- Tra cứu Return ID và settlement reference.
- Không tăng số dư nostro.
- Không tự động ghi Có khách nếu chính sách không cho phép ghi Có sớm.
- Theo dõi thời hạn đối tác phải chuyển tiền.

### 20.2. Có dòng tiền nhưng thiếu return message

Nếu nostro có tiền vào nhưng không có thông điệp return:

- Không tự ghép chỉ bằng số tiền.
- Đối chiếu ngày, đồng tiền, đối tác và tham chiếu sao kê.
- Đưa khoản chưa xác định vào tài khoản suspense phù hợp.
- Tra soát ngân hàng đại lý.
- Chỉ phân bổ cho giao dịch gốc khi có đủ bằng chứng.

### 20.3. Timeout khi ghi Có khách

Nếu hệ thống timeout sau khi ghi Có có thể đã commit:

- Tra cứu journal và số dư khách.
- Kiểm tra Return ID đã được xử lý chưa.
- Nếu đã ghi Có, trả kết quả gốc.
- Nếu chưa ghi Có và khoản phải trả còn mở, tiếp tục cùng chỉ thị.
- Không tạo mã hoàn mới để thử lại.

### 20.4. Unknown Outcome

Trong khi chưa rõ:

- Không ghi Có khách lần hai.
- Không kết luận return thất bại chỉ vì thiếu callback.
- Không xóa khoản phải trả hoặc suspense.
- Giao người phụ trách và thời hạn tra soát.
- Cập nhật khách về gross amount, phí đang xác minh và số tiền chưa xác nhận.

## 21. Tác động đến số dư và tài khoản trung gian

### 21.1. Số dư khách hàng

Số dư khách tăng khi ngân hàng ghi Có khoản hoàn. Số tiền tăng là gross hoặc net theo điều kiện chịu phí. Phí hoàn thu riêng làm giảm số dư khách ở bút toán riêng; không gộp âm thầm vào tiền gốc.

### 21.2. Số dư nostro

Nostro tăng theo net proceeds thực tế nhận. Nếu gross return 3 triệu nhưng phí 30.000 bị khấu trừ, nostro chỉ tăng 2,97 triệu. Phần 30.000 phải được giải thích bằng phí, phải thu hoặc sai lệch chờ xử lý.

### 21.3. Payable return

Khi đã xác nhận khoản phải hoàn cho khách nhưng chưa ghi Có, payable return phản ánh nghĩa vụ của ngân hàng với khách. Khi ghi Có khách, payable giảm tương ứng.

### 21.4. Receivable/claim

Nếu ngân hàng đã ghi Có sớm cho khách nhưng tiền chưa về, cần theo dõi khoản phải thu/claim theo chính sách và thẩm quyền. Nếu đối tác không thanh toán, phải xử lý khoản phải thu; không để khoản ghi Có sớm biến thành chênh lệch không chủ.

### 21.5. Suspense

Tiền về chưa xác định giao dịch gốc hoặc người hưởng được theo dõi ở suspense. Khi xác minh, chuyển sang payable return hoặc tài khoản thích hợp. Không ghi Có khách chỉ để làm hết số dư suspense.

## 22. Đối soát cuối ngày

Đối soát cần nối giao dịch gốc, các khoản return, phí và dòng tiền:

### 22.1. Đối soát gốc chuyển

- Original Principal.
- Accepted Principal.
- Settled Outbound Principal.
- Unsettled Principal.
- Ngày hạch toán và ngày giá trị.
- Clearing/Settlement Reference.

### 22.2. Đối soát khoản hoàn

- Return ID và Original Transaction ID.
- Gross Returned Principal.
- Return Reason Code.
- Return Message ID.
- Return Settlement Reference.
- Return Value Date.
- Trạng thái đã nhận tiền/chưa nhận tiền.
- Các lần retry và khoản hoàn từng phần trước đó.

### 22.3. Đối soát phí

- Phí chuyển ban đầu.
- Phí ngân hàng trung gian.
- Phí ngân hàng nhận.
- Phí return/recall.
- Bên chịu phí.
- Số tiền/đồng tiền phí.
- Journal và chứng từ phí.
- Khoản phí được hoàn/không được hoàn.

### 22.4. Đối soát tiền và số dư

- Tiền thực nhận trên nostro.
- Payable return còn mở.
- Receivable/claim còn mở.
- Suspense chưa phân bổ.
- Số tiền đã ghi Có khách.
- Số dư sổ cái và số dư khả dụng.
- Gốc còn chuyển ròng.

### 22.5. Ngoại lệ cần đưa vào hàng đợi

- Gross return không khớp net proceeds và không có fee breakdown.
- Tổng return lũy kế vượt gốc đã settlement.
- Return message có nhưng không có dòng tiền quá SLA.
- Dòng tiền về nhưng không có return reference.
- Một Return ID tạo hai journal.
- Hai khoản return độc lập bị gộp.
- Phí bị trừ nhưng chưa xác định bên chịu.
- Khách được ghi Có net trong khi hợp đồng yêu cầu gross.
- Phí chuyển ban đầu bị hoàn sai điều kiện.
- Payable return đã ghi Có khách nhưng chưa giảm.
- Return đã settlement nhưng nostro chưa khớp.
- Chênh lệch tỷ giá bị ghi nhầm thành phí.

Mỗi ngoại lệ cần mã giao dịch gốc, Return ID, số tiền, đồng tiền, fee code, journal, settlement reference, trạng thái, người phụ trách và thời hạn.

## 23. Tải cao, nhiều khoản hoàn và tính đúng số dư

Trong các ngày có nhiều giao dịch, đối tác có thể gửi hàng loạt return, gửi lại message hoặc trả nhiều phần của cùng một lệnh. Ngân hàng phải tránh cộng trùng gross return, phí và tiền ghi Có khách.

### 23.1. Kiểm soát tổng hoàn lũy kế

Với mỗi giao dịch gốc:

~~~text
Total Valid Gross Returns
<= Settled Outbound Principal
~~~

Nếu tổng hoàn vượt số gốc đã settlement, khóa phân bổ tự động và mở ngoại lệ. Không tự cắt phần vượt để làm số liệu khớp.

### 23.2. Kiểm soát số dư

Một Return ID chỉ được ghi Có khách một lần. Nếu hai khoản return độc lập cùng về một tài khoản, mỗi khoản phải có journal riêng hoặc được tổng hợp có tham chiếu đầy đủ; tổng số tiền phải đúng. Không để retry tạo hai lần tăng số dư.

### 23.3. Độ trễ

Theo dõi p50, p95, p99 cho:

- Nhận return message.
- Ghép return với giao dịch gốc.
- Đối chiếu gross/net và phí.
- Nhận tiền về nostro.
- Ghi Có khách.
- Tất toán payable return.
- Đóng ngoại lệ.

Đo tỷ lệ return duplicate, return pending quá SLA, fee mismatch, suspense aging và journal duplicate. SLA cụ thể theo đối tác, sản phẩm và đồng tiền. Ví dụ mục tiêu nội bộ minh họa: p95 ghép return nội bộ dưới 5 giây sau khi nhận đủ reference; p95 ghi Có khách dưới 3 giây sau khi điều kiện ghi Có đã được xác nhận. Đây không phải chuẩn chung.

### 23.4. Xử lý đồng thời

Nếu hai khoản return cùng cập nhật một giao dịch gốc, tổng gross return phải được kiểm tra trên số đã settlement và tổng return trước đó. Nếu hai event đến đồng thời, không để cả hai cùng đọc remaining principal cũ rồi cùng được chấp nhận vượt gốc.

### 23.5. Giao dịch chưa rõ kết quả

Nếu chưa rõ tiền đã về hoặc khách đã được ghi Có:

- Tra cứu Return ID và journal.
- Tra cứu nostro/settlement.
- Kiểm tra payable/receivable.
- Giữ Unknown Outcome.
- Không ghi Có lần hai và không đóng case khi chưa có bằng chứng.

## 24. Mẫu bảng đối chiếu khoản hoàn một phần

| Trường | Nội dung |
|---|---|
| Original Transaction ID | Mã giao dịch chuyển tiền gốc |
| Original Request ID | Mã chỉ thị khách |
| Original Principal | Tiền gốc ban đầu |
| Accepted Principal | Tiền gốc được chấp nhận |
| Settled Outbound Principal | Tiền gốc đã settlement |
| Unsettled Principal | Tiền gốc chưa settlement |
| Return ID | Mã khoản hoàn |
| Return Message ID | Mã thông điệp hoàn |
| Return Reason Code | Lý do hoàn |
| Gross Returned Principal | Tiền gốc hoàn trước phí |
| Return Fee Deducted | Phí khấu trừ |
| Net Return Proceeds | Tiền thực về tài khoản thanh toán |
| Fee Payer | Bên chịu phí |
| Original Transfer Fee | Phí chuyển ban đầu |
| Return/Recall Fee | Phí hoàn/thu hồi |
| Return Settlement Reference | Mã settlement của khoản hoàn |
| Nostro Statement Reference | Dòng sao kê tài khoản thanh toán |
| Customer Credit Amount | Số tiền ghi Có khách |
| Remaining Net Principal | Gốc còn chuyển ròng |
| Posting/Value Date | Ngày hạch toán/ngày giá trị |
| Journal ID | Mã bút toán |
| Match Status | Trạng thái đối soát |
| Case Owner/Aging | Người phụ trách/tuổi khoản |

Một giao dịch gốc có thể có nhiều dòng Return ID. Không ghi đè dòng hoàn cũ khi có khoản hoàn mới.

## 25. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí dưới đây kiểm tra việc đối chiếu khoản hoàn một phần, phí và tiền gốc còn lại. Cách phân bổ phí và thời hạn xử lý phải theo hợp đồng, chỉ thị phí và quy tắc thanh toán.

### 25.1. Nhận diện và phân loại

1. **Giao dịch gốc:** Mỗi khoản hoàn liên kết được Original Transaction ID.
2. **Return ID:** Mỗi sự kiện hoàn có mã riêng và tra cứu được.
3. **Phân loại:** Phân biệt partial return, partial settlement, refund và reversal.
4. **Gross/net:** Xác định trường tiền hoàn là gross principal hay net proceeds.
5. **Gốc đã settlement:** Không tính phần chưa settlement là tiền đã chuyển.
6. **Nhiều lần hoàn:** Theo dõi từng khoản return độc lập và tổng lũy kế.
7. **Retry:** Cùng Return ID/message gốc không tạo khoản hoàn mới.
8. **Hai khoản hợp lệ:** Hai Return ID độc lập được cộng đúng nếu có bằng chứng riêng.

### 25.2. Phí và tiền gốc

9. **Tách phí:** Phân biệt phí gốc, phí trung gian, phí return và phí recall.
10. **Bên chịu phí:** Có căn cứ khách/ngân hàng/người hưởng chịu.
11. **Khấu trừ:** Phí bị trừ khỏi return được thể hiện riêng với gross principal.
12. **Customer credit:** Ghi Có gross hoặc net đúng theo thỏa thuận.
13. **Phí ban đầu:** Chỉ hoàn khi biểu phí/hợp đồng cho phép.
14. **Phí return:** Không thu khi thiếu căn cứ hoặc thông báo cần thiết.
15. **Ngoại tệ:** Lưu riêng số tiền và đồng tiền từng chân phí/gốc.
16. **FX:** Chênh lệch tỷ giá được tách khỏi phí.

### 25.3. Bút toán và số dư

17. **Nostro:** Số tiền tăng khớp net proceeds thực tế.
18. **Payable return:** Nghĩa vụ hoàn khách được ghi nhận và tất toán đúng.
19. **Receivable/claim:** Ghi nhận riêng nếu ngân hàng ghi Có trước khi thu tiền.
20. **Suspense:** Tiền chưa xác định giao dịch gốc không ghi Có nhầm khách.
21. **Journal:** Bút toán Nợ/Có cân bằng và liên kết Return ID.
22. **Remaining principal:** Gốc còn chuyển ròng bằng gốc đã settlement trừ tổng gross return hợp lệ.
23. **Không double count:** Phí không bị trừ vào gốc hai lần.
24. **Không credit duplicate:** Một khoản hoàn không làm tăng số dư khách hai lần.

### 25.4. Trạng thái và ngoại lệ

25. **Message only:** Return message chưa có tiền không tự được coi là cash received.
26. **Cash only:** Tiền về thiếu reference được đưa vào tra soát/suspense.
27. **Unknown Outcome:** Timeout không tạo khoản hoàn hoặc journal lần hai.
28. **Return vượt gốc:** Tổng hoàn vượt settled principal phải mở ngoại lệ.
29. **Return fee mismatch:** Chênh gross/net thiếu fee evidence không tự gán khách chịu.
30. **Partial settlement:** Phần gốc chưa settlement được theo dõi riêng.
31. **Receiving bank:** Không tự ghi Nợ người hưởng để thu hồi nếu thiếu căn cứ.
32. **Thông báo:** Khách thấy gross principal, phí, net credit và gốc còn lại.

### 25.5. Tải cao và đối soát

33. **Đồng thời:** Nhiều khoản hoàn cùng giao dịch gốc không vượt tổng gốc đã settlement.
34. **Độ trễ:** Có p50, p95, p99 cho matching, nhận tiền, ghi Có và tất toán.
35. **Sao kê:** Nostro/settlement khớp từng return hoặc có ngoại lệ được giải thích.
36. **Phí:** Tổng phí theo từng bên chịu khớp fee ledger và chứng từ.
37. **EOD:** Gốc, gross return, net proceeds, fee và payable còn mở được chốt riêng.
38. **Aging:** Return pending, suspense và receivable có tuổi khoản/người phụ trách.
39. **Audit trail:** Mọi lần ghi Có, điều chỉnh phí và xử lý return có người thực hiện/căn cứ.
40. **Truy vết:** Có thể tái dựng từ giao dịch gốc qua các khoản return đến số tiền khách thực nhận và gốc còn chuyển ròng.

## 26. Nguyên tắc vận hành xuyên suốt

Đối chiếu khoản hoàn một phần phải tách tiền gốc đã settlement, tiền gốc được trả lại, phần gốc còn chuyển ròng, phí chuyển ban đầu, phí trung gian, phí hoàn và số tiền thực tế về tài khoản thanh toán. Gross returned principal không đồng nghĩa net proceeds; phí khấu trừ không được làm sai số gốc còn lại. Khách hàng được ghi Có gross hay net phải theo đúng thỏa thuận chịu phí và có bằng chứng.

Một giao dịch gốc có thể có nhiều khoản hoàn từng phần; mỗi khoản phải có Return ID và settlement reference riêng. Retry cùng Return ID chỉ trả trạng thái đã xử lý, không tạo thêm journal hoặc ghi Có khách lần hai. Partial settlement, partial return, refund và reversal là các sự kiện khác nhau, phải được phân loại trước khi hạch toán.

Khi chưa có tiền về hoặc chưa xác định được giao dịch gốc, giữ trạng thái chờ/Unknown Outcome và tra cứu đối tác, nostro, journal, payable, receivable hoặc suspense. Không tự ghi Có khách, tự gán phí hoặc đóng khoản chênh lệch chỉ để cân số liệu. Trong tải cao, kiểm tra tổng gross return lũy kế không vượt gốc đã settlement, đo p50/p95/p99 và đối soát riêng gốc, phí, dòng tiền ròng, số dư khách và tài khoản trung gian cuối ngày.
