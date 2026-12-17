# Hoàn thiện bộ chứng cứ đối soát từ lệnh gốc đến kết quả cuối cùng

Một bộ chứng cứ đối soát chuyển tiền phải nối được chỉ thị khách hàng với quyết định phê duyệt, biến động số dư, journal kế toán, lệnh thanh toán, settlement và xác nhận ghi Có tại ngân hàng nhận. Mỗi kết luận phải dựa trên bằng chứng của đúng chặng. Việc ứng dụng báo thành công không chứng minh tiền đã đến người thụ hưởng; việc tài khoản bị ghi Nợ cũng không chứng minh lệnh đã settlement.

Case study này đặt hai lệnh chuyển tiền có cùng số tiền, cùng tài khoản nguồn và cùng người thụ hưởng cạnh nhau. Lệnh thứ nhất bị timeout và được gửi lại bằng cùng Request ID/Idempotency Key. Lệnh thứ hai là chỉ thị độc lập để thanh toán hóa đơn khác. Người học cần hoàn thiện bộ chứng cứ để chứng minh lệnh nào là retry, lệnh nào là giao dịch hợp lệ độc lập, tiền đã đi qua những chặng nào và số dư cuối phải là bao nhiêu.

Các mã, số tiền và tài khoản kế toán trong tình huống là dữ liệu học tập. Phí được giả định bằng 0 để tập trung vào tiền gốc. Quyền phê duyệt, thời gian xử lý và tài khoản GL thực tế phải theo mandate, sản phẩm, scheme và chính sách ngân hàng.

## 1. Mục tiêu của case study

Sau khi hoàn thành, người học phải tạo được một hồ sơ có thể kiểm tra độc lập, trả lời được:

- Khách hàng đã tạo bao nhiêu chỉ thị chuyển tiền độc lập?
- Lần gửi lại nào chỉ là retry của yêu cầu gốc?
- Người lập và người duyệt có đúng quyền tại thời điểm giao dịch không?
- Người duyệt đã xác nhận đúng phiên bản số tiền, tài khoản nhận và nội dung chuyển tiền nào?
- Tài khoản nguồn đã bị giữ chỗ và ghi Nợ bao nhiêu lần?
- Mỗi journal GL liên kết với giao dịch và payment instruction nào?
- Tiền đã được payment rail chấp nhận và settlement ra sao?
- Ngân hàng nhận đã ghi Có cho người thụ hưởng bao nhiêu lần?
- Số dư trước/sau và số dư khả dụng có khớp không?
- Có khoản clearing, hold hoặc suspense nào còn treo không?
- Bằng chứng nào cho phép đóng từng lệnh và toàn bộ case?

Không được kết luận giao dịch trùng chỉ vì hai lệnh có cùng số tiền và cùng người nhận. Cũng không được coi lần gửi lại là giao dịch độc lập chỉ vì hệ thống tạo thêm một log nhận yêu cầu.

## 2. Bối cảnh và dữ kiện đầu vào

Công ty An Phát sử dụng tài khoản thanh toán tại Ngân hàng A để thanh toán hai hóa đơn cho Công ty Sao Mai tại Ngân hàng B. Hai hóa đơn có cùng giá trị và cùng tài khoản thụ hưởng, nhưng là hai nghĩa vụ riêng.

| Dữ kiện | Giá trị |
|---|---|
| Khách hàng | Công ty An Phát |
| Tài khoản nguồn | 001-889900 |
| Số dư sổ cái đầu ngày | 120.000.000 VND |
| Số dư khả dụng đầu ngày | 120.000.000 VND |
| Người thụ hưởng | Công ty Sao Mai |
| Ngân hàng nhận | Ngân hàng B |
| Tài khoản thụ hưởng | 009-778811 |
| Hóa đơn thứ nhất | INV-SM-801 |
| Hóa đơn thứ hai | INV-SM-802 |
| Số tiền mỗi lệnh | 24.500.000 VND |
| Phí chuyển tiền | 0 VND theo giả định case |
| Quy tắc phê duyệt | Một maker và một checker độc lập |
| Hạn mức giao dịch | Đủ cho từng lệnh và tổng số dư khả dụng |

Người lập lệnh là user U-101. Người duyệt là user U-201. Cả hai có quyền phù hợp với tài khoản và loại giao dịch tại thời điểm phát sinh. Người lập không được tự duyệt giao dịch của mình.

## 3. Hai yêu cầu cần phân biệt

### Yêu cầu A – bị timeout và gửi lại

| Trường | Giá trị |
|---|---|
| Channel Request ID | REQ-801 |
| Idempotency Key | IDEM-801 |
| Transaction ID gốc | TX-801 |
| Journal ID ghi Nợ | J-801 |
| Hold ID | HOLD-801 |
| Payment Instruction ID | PI-801 |
| Settlement Reference | SET-801 |
| Beneficiary Credit Reference | BCR-801 |
| Hóa đơn | INV-SM-801 |
| Số tiền | 24.500.000 VND |

Kênh gửi REQ-801 và nhận timeout sau khi core banking đã ghi nhận giao dịch. Kênh gửi lại cùng REQ-801, cùng IDEM-801 và cùng payload. Gateway tra cứu thấy TX-801 đã tồn tại và trả lại trạng thái gốc. Không tạo Transaction ID, journal ghi Nợ hoặc payment instruction mới.

### Yêu cầu B – giao dịch độc lập

| Trường | Giá trị |
|---|---|
| Channel Request ID | REQ-802 |
| Idempotency Key | IDEM-802 |
| Transaction ID | TX-802 |
| Journal ID ghi Nợ | J-802 |
| Hold ID | HOLD-802 |
| Payment Instruction ID | PI-802 |
| Settlement Reference | SET-802 |
| Beneficiary Credit Reference | BCR-802 |
| Hóa đơn | INV-SM-802 |
| Số tiền | 24.500.000 VND |

REQ-802 được tạo từ một chỉ thị riêng, có Request ID và Idempotency Key khác, tham chiếu hóa đơn INV-SM-802. Đây là giao dịch độc lập dù cùng tài khoản nguồn, cùng tài khoản nhận và cùng số tiền với REQ-801.

## 4. Dòng thời gian sự kiện

| Thời điểm | Sự kiện | Mã/bằng chứng cần có |
|---|---|---|
| 08:55 | Xác định số dư đầu ngày 120 triệu VND | Balance snapshot BS-0855 |
| 09:01:00 | U-101 tạo lệnh A cho INV-SM-801 | REQ-801, IDEM-801, phiên bản payload 1 |
| 09:01:05 | Khách hàng xác thực chỉ thị A | Authentication Event AUTH-801 |
| 09:01:10 | Hệ thống kiểm tra số dư, hạn mức và mandate | Check Result CHK-801 |
| 09:01:15 | Tạo hold cho lệnh A | HOLD-801 |
| 09:01:20 | U-201 phê duyệt đúng nội dung lệnh A | Approval APR-801 |
| 09:01:30 | Core banking tạo TX-801 và ghi Nợ | TX-801, J-801 |
| 09:01:35 | Kênh không nhận được phản hồi và timeout | Timeout Event TMO-801 |
| 09:02:00 | Kênh gửi lại cùng REQ-801/IDEM-801 | Retry Event RETRY-801 |
| 09:02:02 | Gateway trả trạng thái TX-801 gốc | Idempotency Lookup IDEM-801 |
| 09:05:00 | U-101 tạo lệnh B cho INV-SM-802 | REQ-802, IDEM-802 |
| 09:05:05 | Khách hàng xác thực chỉ thị B | AUTH-802 |
| 09:05:10 | Hệ thống kiểm tra điều kiện lệnh B | CHK-802 |
| 09:05:15 | Tạo hold cho lệnh B | HOLD-802 |
| 09:05:20 | U-201 phê duyệt lệnh B | APR-802 |
| 09:05:30 | Core banking tạo TX-802 và ghi Nợ | TX-802, J-802 |
| 09:06:00 | Gửi lệnh thanh toán A | PI-801 |
| 09:06:05 | Gửi lệnh thanh toán B | PI-802 |
| 09:07:00 | Payment rail chấp nhận lệnh A | ACK-801 |
| 09:07:05 | Payment rail chấp nhận lệnh B | ACK-802 |
| 09:09:00 | Lệnh A settlement hoàn tất | SET-801 |
| 09:09:10 | Lệnh B settlement hoàn tất | SET-802 |
| 09:12:00 | Ngân hàng B xác nhận ghi Có lệnh A | BCR-801 |
| 09:13:00 | Ngân hàng B xác nhận ghi Có lệnh B | BCR-802 |
| 09:15:00 | Đối soát sổ phụ, GL, nostro và xác nhận nhận tiền | Recon Case RC-801-802 |

Thời gian là ví dụ theo cùng múi giờ. Khi lập hồ sơ thật, phải lưu timestamp gốc, múi giờ, nguồn thời gian và thời điểm ngân hàng nhận thông điệp nếu khác nhau.

## 5. Bộ chứng cứ cần thu thập

Người học được cung cấp danh mục bằng chứng sau để kiểm tra tính đầy đủ và liên kết:

| Nhóm | Mã bằng chứng | Nội dung |
|---|---|---|
| Chỉ thị A | DOC-801 | Lệnh chuyển tiền và hóa đơn INV-SM-801 |
| Chỉ thị B | DOC-802 | Lệnh chuyển tiền và hóa đơn INV-SM-802 |
| Định danh/xác thực | AUTH-801, AUTH-802 | Kết quả xác thực người đại diện |
| Quyền tài khoản | MAND-ANPHAT-01 | Mandate và quy tắc maker-checker có hiệu lực |
| Kiểm tra điều kiện | CHK-801, CHK-802 | Số dư, hạn mức, trạng thái tài khoản và kết quả kiểm tra |
| Phê duyệt | APR-801, APR-802 | Actor, vai trò, phiên bản nội dung, thời điểm và kết quả |
| Hold | HOLD-801, HOLD-802 | Số tiền, trạng thái tạo/tiêu thụ/giải phóng |
| Core banking | TX-801, TX-802 | Bản ghi giao dịch và trạng thái |
| Sổ phụ | STMT-801, STMT-802 | Hai dòng ghi Nợ trên tài khoản nguồn |
| Kế toán | J-801, J-802 | Journal ghi Nợ tiền gửi và ghi Có clearing |
| Retry | TMO-801, RETRY-801, IDEM-801 | Timeout, lần gửi lại và kết quả tra cứu idempotency |
| Payment rail | PI-801, PI-802, ACK-801, ACK-802 | Hai lệnh thanh toán và phản hồi chấp nhận |
| Settlement | SET-801, SET-802 | Kết quả quyết toán từng lệnh |
| Nostro | NST-0701 | Sao kê thể hiện hai khoản tiền đi, tổng 49 triệu VND |
| Ngân hàng nhận | BCR-801, BCR-802 | Hai xác nhận ghi Có riêng biệt cho người thụ hưởng |
| Đối soát | RC-801-802 | Báo cáo nối các mã và kết quả sau đối soát |

Danh mục này là chỉ mục chứng cứ của case. Khi thực hiện tại ngân hàng, phải lấy nội dung thực từ hệ thống phát hành, xác nhận nguồn và quyền truy cập; không dùng tên mã trong bài thay cho chứng từ thật.

## 6. Yêu cầu người học

Hoàn thiện hồ sơ đối soát cho cả hai lệnh. Bài làm cần có các phần:

1. **Lập bảng định danh:** nối Case ID, Request ID, Idempotency Key, Transaction ID, Journal ID, Hold ID, Payment Instruction ID, Settlement Reference và Beneficiary Credit Reference.
2. **Dựng decision trail:** chứng minh ai lập, ai xác thực, ai duyệt, quyền có hiệu lực và phiên bản nội dung được duyệt.
3. **Dựng money trail:** chứng minh hold, ghi Nợ, clearing, payment rail, settlement, nostro và ghi Có người thụ hưởng.
4. **Phân loại retry:** giải thích vì sao RETRY-801 là lần gửi lại REQ-801 và không tạo giao dịch tài chính thứ hai.
5. **Phân loại giao dịch độc lập:** giải thích vì sao REQ-802 là lệnh riêng dù cùng số tiền và người nhận với REQ-801.
6. **Tính số dư:** lập số dư chạy sau từng hold, journal và settlement; xác định số dư cuối.
7. **Đối chiếu GL:** kiểm tra journal cân bằng, clearing được tất toán và nostro khớp sao kê.
8. **Xác nhận kết quả cuối:** xác định có đủ bằng chứng ngân hàng nhận đã ghi Có cả hai lệnh hay chưa.
9. **Đánh giá ngoại lệ:** liệt kê bằng chứng thiếu hoặc mâu thuẫn nếu phát hiện; không tự suy đoán kết quả.
10. **Đề xuất đóng hồ sơ:** nêu điều kiện đóng cho từng lệnh và cho case tổng hợp.

### Mẫu bảng tổng hợp cần hoàn thiện

| Trường | Lệnh A | Lệnh B |
|---|---|---|
| Request ID | REQ-801 | REQ-802 |
| Idempotency Key | IDEM-801 | IDEM-802 |
| Transaction ID | TX-801 | TX-802 |
| Số tiền | 24.500.000 VND | 24.500.000 VND |
| Chỉ thị/hóa đơn | INV-SM-801 | INV-SM-802 |
| Approval ID | APR-801 | APR-802 |
| Journal ID | J-801 | J-802 |
| Payment Instruction | PI-801 | PI-802 |
| Settlement Reference | SET-801 | SET-802 |
| Beneficiary Credit | BCR-801 | BCR-802 |
| Kết luận retry/độc lập | ... | ... |
| Trạng thái cuối | ... | ... |

### Câu hỏi phân tích

- Nếu chỉ nhìn hai dòng ghi Nợ cùng 24,5 triệu, có đủ căn cứ kết luận một dòng bị trùng không? Vì sao?
- Nếu lần retry tạo thêm một log nhận yêu cầu nhưng không tạo Transaction ID/Journ­al ID mới, phải diễn giải thế nào?
- Nếu có TX-801 và TX-802 nhưng chỉ có một phiếu/chỉ thị, cần kiểm tra những liên kết nào trước khi kết luận?
- Nếu có hai chỉ thị và hai hóa đơn riêng nhưng chỉ một Payment Instruction, trạng thái lệnh còn lại là gì và cần tra soát ở đâu?
- Nếu clearing đã được ghi Có nhưng sao kê nostro chưa có dòng tiền đi, có thể kết luận settlement không?
- Nếu ngân hàng B xác nhận đã nhận settlement nhưng chưa xác nhận ghi Có người hưởng, kết luận cuối cùng được phép nói đến đâu?
- Nếu hold chưa được giải phóng sau khi J-801/J-802 đã ghi Nợ, số dư khả dụng sai theo hướng nào?
- Nếu callback ACK đến sau callback settlement, hệ thống phải giữ trạng thái nào?

## 7. Kiểm tra decision trail

Với từng lệnh, hồ sơ phải chứng minh:

- U-101 là người lập, không phải người duyệt.
- AUTH-801/AUTH-802 xác nhận đúng người đại diện theo phương thức hợp lệ.
- MAND-ANPHAT-01 có hiệu lực tại thời điểm giao dịch.
- APR-801 gắn với phiên bản payload của REQ-801, gồm số tiền 24.500.000 VND, tài khoản nguồn và tài khoản nhận.
- APR-802 gắn với phiên bản payload của REQ-802 và hóa đơn INV-SM-802.
- U-201 có quyền checker và không phải chính U-101.
- Không có thay đổi tài khoản nhận/số tiền sau phê duyệt mà thiếu phê duyệt lại.
- Mọi thời điểm được lưu với múi giờ và nguồn.

Không chỉ ghi “đã duyệt”. Phải chỉ ra ai duyệt, duyệt nội dung nào, phiên bản nào, theo mandate nào và kết quả kiểm tra quyền tại thời điểm đó.

## 8. Kiểm tra money trail

Với mỗi lệnh, cần nối được:

1. HOLD ID với Transaction ID.
2. Transaction ID với sổ phụ và Journal ID.
3. Journal ghi Nợ tiền gửi với journal ghi Có clearing.
4. Payment Instruction ID với Transaction ID.
5. ACK và Settlement Reference với Payment Instruction ID.
6. Dòng ghi Nợ nostro với Settlement Reference.
7. Beneficiary Credit Reference với Payment Instruction ID và người thụ hưởng.

Nếu một mắt xích không có mã tham chiếu trực tiếp, hồ sơ phải ghi rõ quy tắc ghép thay thế và bằng chứng hỗ trợ. Không ghép chỉ theo số tiền và ngày.

## 9. Tự đối chiếu số dư

Số dư đầu ngày là 120.000.000 VND. Không có phí trong case.

| Sự kiện | Số dư sổ cái | Hold còn hiệu lực | Số dư khả dụng |
|---|---:|---:|---:|
| Đầu ngày | 120.000.000 | 0 | 120.000.000 |
| Tạo HOLD-801 | 120.000.000 | 24.500.000 | 95.500.000 |
| Ghi Nợ TX-801, tiêu thụ HOLD-801 | 95.500.000 | 0 | 95.500.000 |
| Tạo HOLD-802 | 95.500.000 | 24.500.000 | 71.000.000 |
| Ghi Nợ TX-802, tiêu thụ HOLD-802 | 71.000.000 | 0 | 71.000.000 |
| Settlement A và B | 71.000.000 | 0 | 71.000.000 |

Số dư cuối:

120.000.000 - 24.500.000 - 24.500.000 = 71.000.000 VND.

Retry REQ-801 không làm thay đổi số dư. Không có hold thứ hai, journal ghi Nợ thứ hai hoặc payment instruction thứ hai cho cùng IDEM-801.

## 10. Tự đối chiếu bút toán GL

Khi ghi Nợ từng lệnh, bút toán minh họa:

| Tài khoản GL | Nợ/Có | Số tiền |
|---|---|---:|
| Tiền gửi khách hàng – control account | Nợ | 24.500.000 |
| Phải trả thanh toán/clearing | Có | 24.500.000 |

J-801 và J-802 là hai bộ journal riêng. Tổng phát sinh:

- Nợ tiền gửi khách hàng: 49.000.000 VND.
- Có clearing: 49.000.000 VND.

Khi hai lệnh settlement:

| Tài khoản GL | Nợ/Có | Số tiền |
|---|---|---:|
| Phải trả thanh toán/clearing | Nợ | 49.000.000 |
| Nostro | Có | 49.000.000 |

Nếu settlement được hạch toán riêng theo từng lệnh, phải có hai journal 24.500.000 VND cùng tham chiếu SET-801 và SET-802. Sau settlement, clearing liên quan hai lệnh về 0.

Không ghi Nợ tiền gửi khách hàng lần nữa khi settlement. Settlement chỉ tất toán nghĩa vụ clearing và giảm tài sản nostro.

## 11. Tự đối chiếu sao kê nostro và ngân hàng nhận

Sao kê NST-0701 phải có hai dòng ghi Nợ riêng:

| Statement Reference | Payment Reference | Ghi Nợ | Kết quả |
|---|---|---:|---|
| NST-801 | SET-801 | 24.500.000 VND | Khớp lệnh A |
| NST-802 | SET-802 | 24.500.000 VND | Khớp lệnh B |
| **Tổng** | | **49.000.000 VND** | Hai lệnh đã settlement |

Ngân hàng B cung cấp hai xác nhận:

- BCR-801 xác nhận ghi Có 24.500.000 VND vào tài khoản 009-778811, tham chiếu PI-801.
- BCR-802 xác nhận ghi Có 24.500.000 VND vào tài khoản 009-778811, tham chiếu PI-802.

Hai xác nhận phải độc lập và nối đúng từng Payment Instruction. Một xác nhận tổng 49 triệu không đủ nếu không thể phân bổ về hai lệnh gốc theo quy tắc đối soát.

## 12. Kết quả tự đối chiếu dự kiến

Đây là phần kiểm tra sau khi người học đã hoàn thành bảng hồ sơ:

- REQ-801 và RETRY-801 là cùng một yêu cầu vì cùng Request ID, Idempotency Key và payload.
- TX-801/J-801/PI-801 chỉ có một bộ tác động tài chính cho lệnh A.
- REQ-802 là chỉ thị độc lập do có Request ID, Idempotency Key, hóa đơn và phê duyệt riêng.
- TX-802/J-802/PI-802 là bộ tác động tài chính riêng của lệnh B.
- Có hai lần ghi Nợ khách hàng, mỗi lần 24.500.000 VND.
- Có hai payment instruction và hai settlement reference riêng.
- Nostro ghi Nợ tổng 49.000.000 VND.
- Ngân hàng nhận xác nhận hai khoản ghi Có riêng, tổng 49.000.000 VND.
- Hold của cả hai lệnh đã được tiêu thụ/giải phóng; không còn hold treo.
- Clearing của hai lệnh đã được tất toán; không còn số dư treo thuộc case.
- Số dư tài khoản nguồn cuối cùng là 71.000.000 VND.

Nếu bằng chứng thực tế khác dữ kiện case, phải giữ kết luận theo bằng chứng thực tế và mở ngoại lệ. Không sửa số liệu chứng từ để ép khớp kết quả dự kiến.

## 13. Các biến thể để kiểm tra khả năng xử lý ngoại lệ

### Biến thể A – retry tạo thêm Transaction ID

Nếu retry REQ-801 tạo TX-801B và J-801B, nhưng chỉ có một chỉ thị khách hàng:

- Kiểm tra Idempotency Key và payload.
- Xác định hai journal có cùng tác động tiền hay không.
- Kiểm tra có một hay hai Payment Instruction được gửi.
- Nếu chỉ một lệnh thanh toán hợp lệ, xác định journal ghi Nợ trùng và xử lý đảo theo thẩm quyền.
- Không đảo trước khi biết tiền đã đi một hay hai lần.

### Biến thể B – hai chỉ thị độc lập nhưng chỉ một settlement

Nếu có REQ-801 và REQ-802 hợp lệ, hai journal ghi Nợ đã post nhưng chỉ SET-801 có trên sao kê nostro:

- Lệnh A đã settlement.
- Lệnh B vẫn cần tra soát; không kết luận thất bại chỉ vì chưa có dòng nostro.
- Kiểm tra PI-802, ACK-802, clearing và trạng thái ngân hàng nhận.
- Giữ số dư tài khoản nguồn đã giảm nếu J-802 hợp lệ; clearing tiếp tục phản ánh nghĩa vụ chưa quyết toán.
- Không gửi PI mới cho B trước khi xác minh lệnh gốc.

### Biến thể C – ngân hàng nhận xác nhận một khoản ghi Có

Nếu sao kê nostro có hai dòng nhưng ngân hàng nhận chỉ xác nhận BCR-801:

- Có bằng chứng tiền đã settlement cho cả hai lệnh nếu hai dòng nostro và settlement references khớp.
- Chỉ có bằng chứng beneficiary credit cho lệnh A.
- Lệnh B chưa đủ căn cứ kết luận người thụ hưởng đã được ghi Có.
- Mở tra soát ngân hàng nhận cho PI-802 và giữ giới hạn kết luận.

### Biến thể D – hold còn tồn sau khi đã ghi Nợ

Nếu HOLD-801 vẫn active sau J-801:

- Số dư sổ cái đã giảm 24,5 triệu.
- Hold 24,5 triệu còn tồn làm số dư khả dụng bị giảm thêm sai.
- Kiểm tra trạng thái tiêu thụ hold và giải phóng đúng một lần.
- Không ghi Có tiền gửi để bù hold treo.

### Biến thể E – hai giao dịch bị ghép nhầm

Nếu hệ thống đối soát ghép PI-801 và PI-802 thành một lệnh 49 triệu chỉ vì cùng người nhận:

- Tách theo Payment Instruction ID và Settlement Reference.
- Kiểm tra hai chỉ thị và hai hóa đơn riêng.
- Giữ hai Transaction ID và hai journal.
- Không sửa số tiền của từng giao dịch thành 49 triệu.

## 14. Cấu trúc bộ chứng cứ hoàn chỉnh

Hồ sơ case nên có các phần sau:

| Phần hồ sơ | Nội dung bắt buộc |
|---|---|
| Tóm tắt vụ việc | Khách hàng, tài khoản, hai lệnh, lý do đối soát và kết luận |
| Chỉ thị gốc | Request ID, payload, hóa đơn, xác thực và timestamp |
| Phê duyệt | Mandate, actor, vai trò, Approval ID, phiên bản được duyệt |
| Retry | Timeout, Idempotency Key, lần gửi lại và kết quả tra cứu giao dịch gốc |
| Sổ phụ | Hai dòng ghi Nợ, ngày, số tiền, số dư chạy và trạng thái hold |
| GL | Journal gốc, tài khoản Nợ/Có, clearing và trạng thái post |
| Thanh toán | Payment Instruction, ACK, Settlement Reference |
| Dòng tiền | Sao kê nostro và đối chiếu từng settlement |
| Ngân hàng nhận | Xác nhận ghi Có theo từng payment reference |
| Đối chiếu | Bảng nối mã, tổng tiền, số dư đầu/cuối và ngoại lệ |
| Kết luận | Retry hay độc lập, trạng thái cuối từng lệnh, giới hạn bằng chứng |
| Phê duyệt đóng | Người kiểm tra độc lập, người đóng, thời điểm và lý do |

Mỗi tài liệu cần Evidence ID, nguồn phát hành, thời điểm thu thập, người trích xuất và vị trí lưu theo quyền. Nếu dữ liệu được che bớt, ghi rõ trường nào đã che và lý do.

## 15. Tiêu chí nghiệm thu nghiệp vụ

| Mã | Dữ kiện và thao tác | Kết quả cần đạt |
|---|---|---|
| FT-01 | Có hai hóa đơn INV-SM-801 và INV-SM-802 | Nhận diện hai nghĩa vụ thanh toán riêng |
| FT-02 | REQ-801 bị timeout và gửi lại cùng IDEM-801 | Phân loại lần gửi lại là retry |
| FT-03 | Retry trả về TX-801 gốc | Không tạo Transaction ID mới |
| FT-04 | Retry cùng REQ/IDEM/payload | Không tạo hold, journal hoặc payment instruction thứ hai |
| FT-05 | REQ-802 có ID và key riêng | Phân loại là yêu cầu độc lập |
| FT-06 | Hai lệnh cùng số tiền và người nhận | Không kết luận trùng chỉ từ số tiền/người nhận |
| FT-07 | Có hai hóa đơn riêng | Liên kết từng hóa đơn với đúng Transaction ID |
| FT-08 | U-101 lập và U-201 duyệt | Maker-checker tách biệt |
| FT-09 | Mandate có hiệu lực tại thời điểm duyệt | Quyền và hạn mức được chứng minh |
| FT-10 | APR-801 và APR-802 | Mỗi phê duyệt gắn đúng phiên bản lệnh |
| FT-11 | Payload thay đổi sau phê duyệt | Yêu cầu phê duyệt lại theo chính sách |
| FT-12 | Có AUTH-801/AUTH-802 | Chứng minh đúng người đại diện đã xác thực |
| FT-13 | HOLD-801 tạo 24,5 triệu | Khả dụng giảm còn 95,5 triệu trước ghi Nợ |
| FT-14 | J-801 ghi Nợ 24,5 triệu | Sổ cái còn 95,5 triệu; hold được tiêu thụ |
| FT-15 | HOLD-802 tạo 24,5 triệu | Khả dụng còn 71 triệu trước ghi Nợ |
| FT-16 | J-802 ghi Nợ 24,5 triệu | Sổ cái còn 71 triệu; hold được tiêu thụ |
| FT-17 | Cả hai hold đã được post | Không còn hold treo cho hai lệnh |
| FT-18 | J-801 và J-802 | Hai journal riêng, mỗi journal cân bằng |
| FT-19 | Hai journal ghi Có clearing | Tổng clearing phải trả là 49 triệu trước settlement |
| FT-20 | PI-801 và PI-802 | Có hai payment instruction riêng |
| FT-21 | ACK-801 và ACK-802 | Xác nhận đúng lệnh đã được payment rail chấp nhận |
| FT-22 | SET-801 và SET-802 | Mỗi settlement nối đúng payment instruction |
| FT-23 | NST-0701 có hai dòng Nợ | Tổng tiền ra 49 triệu và khớp hai settlement |
| FT-24 | BCR-801 và BCR-802 | Hai xác nhận ghi Có riêng, đúng người hưởng và số tiền |
| FT-25 | Chỉ có một callback retry cho REQ-801 | Không tạo tác động tài chính lần hai |
| FT-26 | Callback đến sai thứ tự | Không làm lùi trạng thái đã settlement |
| FT-27 | Số dư đầu 120 triệu, hai lệnh 24,5 triệu | Số dư cuối 71 triệu |
| FT-28 | Phí bằng 0 theo case | Không tự thêm phí vào số dư |
| FT-29 | Clearing sau SET-801/SET-802 | Về 0 đối với hai lệnh |
| FT-30 | GL nostro và sao kê nostro | Khớp tổng tiền 49 triệu theo đúng chiều tài khoản |
| FT-31 | Sổ phụ và GL control account | Khớp cùng tài khoản/sản phẩm/đồng tiền/thời điểm |
| FT-32 | Hai Transaction ID có cùng số tiền | Kiểm tra chỉ thị và key trước khi kết luận retry |
| FT-33 | Một Request ID tạo hai journal | Mở điều tra ghi sổ trùng và xác định journal cần đảo |
| FT-34 | Hai chỉ thị riêng nhưng một payment instruction | Xác định lệnh còn lại đang pending/unknown; không gửi mới ngay |
| FT-35 | Có settlement nhưng thiếu beneficiary credit | Kết luận đúng phạm vi, tiếp tục tra soát ngân hàng nhận |
| FT-36 | Hold còn active sau ghi Nợ | Giải phóng hold đúng một lần; không ghi Có bù |
| FT-37 | Một lệnh chưa settlement | Giữ clearing và theo dõi tuổi tồn; không ghi settlement giả |
| FT-38 | Một lệnh bị trả lại | Có return reference, tiền về và journal hoàn tương ứng |
| FT-39 | Có journal điều chỉnh | Liên kết journal gốc, lý do, người lập và người duyệt |
| FT-40 | Một chứng từ không có nguồn phát hành rõ | Không dùng làm bằng chứng kết luận cuối |
| FT-41 | Timestamp từ nhiều hệ thống | Lưu timestamp gốc, múi giờ và thời điểm nhận |
| FT-42 | Bảng liên kết mã của hai lệnh | Không ghép theo số tiền/ngày đơn thuần |
| FT-43 | Số dư chạy theo từng sự kiện | Không tính hold như ghi Nợ sổ cái |
| FT-44 | Hai settlement hoàn tất | Không ghi Nợ khách hàng lần nữa tại bước settlement |
| FT-45 | Người lập tự phê duyệt | Chặn theo maker-checker |
| FT-46 | Người duyệt không có quyền tại thời điểm | Không coi phê duyệt là hợp lệ |
| FT-47 | Hồ sơ đối soát được lập | Có decision trail, money trail và Evidence ID |
| FT-48 | Case có một chặng chưa xác minh | Ghi giới hạn bằng chứng và trạng thái tra soát |
| FT-49 | Đề nghị đóng case | Sổ phụ, GL, clearing, nostro và xác nhận người nhận đã đối chiếu |
| FT-50 | Đóng case tổng hợp | Có kết luận retry/độc lập, số dư cuối, người xác nhận và thời điểm đóng |

## 16. Kết luận cần có trong hồ sơ

Kết luận của case phải nêu riêng từng lệnh:

- **REQ-801:** một chỉ thị gốc bị gửi lại do timeout. Lần retry dùng cùng REQ-801/IDEM-801 và trả về TX-801. Chỉ có một lần ghi Nợ, một payment instruction, một settlement và một xác nhận ghi Có.
- **REQ-802:** một chỉ thị độc lập cho hóa đơn INV-SM-802. Có Request ID, Idempotency Key, Transaction ID, journal, payment instruction, settlement và xác nhận ghi Có riêng.
- **Tổng tiền:** hai lệnh hợp lệ, mỗi lệnh 24.500.000 VND; tổng tiền chuyển là 49.000.000 VND.
- **Số dư:** từ 120.000.000 VND giảm còn 71.000.000 VND; không tính lần retry thành một lần ghi Nợ thứ ba.
- **Đối soát:** clearing được tất toán, nostro khớp hai settlement và ngân hàng nhận xác nhận hai khoản ghi Có.

Chỉ kết luận case đã hoàn tất khi bộ chứng cứ lưu được nguồn, mã liên kết, người quyết định, phiên bản được duyệt, bút toán và kết quả cuối của từng lệnh. Nếu một trong các bằng chứng settlement hoặc beneficiary credit không có trong hồ sơ thực tế, phải hạ mức kết luận tương ứng và tiếp tục tra soát.
