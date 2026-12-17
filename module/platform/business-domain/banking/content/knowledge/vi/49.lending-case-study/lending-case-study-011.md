# Viết tiêu chí nghiệm thu từ hợp đồng, bút toán và dư nợ cuối ngày

Một khoản vay được phê duyệt chưa đồng nghĩa ngân hàng đã giải ngân. Để xác nhận một đợt giải ngân hợp lệ, phải nối được hồ sơ tín dụng và điều kiện tiên quyết với quyết định phê duyệt, yêu cầu rút vốn, biến động dư nợ gốc, bút toán GL, lệnh thanh toán và bằng chứng tiền đến đúng người thụ hưởng. Nếu một yêu cầu bị timeout rồi gửi lại, ngân hàng phải chứng minh lần gửi lại chỉ trả trạng thái của yêu cầu gốc. Nếu khách hàng có hai đợt rút vốn độc lập, cả hai phải được ghi nhận riêng, dù cùng khoản vay và có thể cùng chuyển cho một nhà cung cấp.

Case study này sử dụng một hạn mức vay 1.200.000.000 VND, được giải ngân thành hai đợt cho hai hóa đơn thiết bị. Đợt thứ nhất bị timeout và gửi lại cùng khóa idempotency. Đợt thứ hai là yêu cầu rút vốn độc lập. Người học sẽ chuyển điều khoản hợp đồng và quyết định tín dụng thành quy tắc kiểm tra, đối chiếu các bút toán loan subledger/GL với dòng tiền clearing/nostro, xác định dư nợ và hạn mức cuối ngày, rồi viết tiêu chí nghiệm thu có thể kiểm chứng bằng hồ sơ và số liệu.

Số liệu, tài khoản GL và tên chứng từ trong bài là dữ liệu học tập. Điều kiện giải ngân, tỷ lệ vốn tự có, tài sản bảo đảm, lãi suất, ngày giá trị, cấp duyệt và cách hạch toán thực tế phải theo hợp đồng, phê duyệt tín dụng, quy định pháp lý và chính sách có hiệu lực tại ngân hàng.

## 1. Mục tiêu của case study

Hồ sơ hoàn chỉnh phải chứng minh được:

- Khoản vay và hạn mức nào đã được phê duyệt, còn hiệu lực và chưa bị hủy/giảm.
- Điều kiện tiên quyết nào phải hoàn thành trước mỗi lần rút vốn.
- Khách hàng đã gửi bao nhiêu yêu cầu rút vốn độc lập.
- Yêu cầu nào là retry của cùng một đợt giải ngân.
- Người lập, người kiểm tra và người phê duyệt có đúng thẩm quyền không.
- Người duyệt đã chấp thuận đúng số tiền, mục đích, tài khoản nhận và bộ chứng từ nào.
- Dư nợ gốc tăng bao nhiêu và vào ngày giá trị nào.
- Journal GL và loan subledger phản ánh cùng một nghĩa vụ cho vay.
- Tiền đã chuyển đến tài khoản nhà cung cấp/người thụ hưởng nào.
- Clearing/nostro đã được tất toán hay còn khoản chờ.
- Hạn mức cam kết, hạn mức đã sử dụng và hạn mức còn lại được tính đúng.
- Lãi vay bắt đầu tính từ ngày nào và dựa trên dư nợ thực tế nào.
- Nếu có sai lệch, bút toán điều chỉnh/đảo có tham chiếu đúng đợt giải ngân gốc không.

Không dùng riêng trạng thái “đã phê duyệt” để kết luận đã giải ngân. Không cộng lần retry vào dư nợ. Không gộp hai đợt rút vốn độc lập thành một khoản chỉ vì cùng khoản vay.

## 2. Bối cảnh khoản vay

Công ty Minh Thành vay vốn tại Ngân hàng A để mua thiết bị sản xuất. Ngân hàng phê duyệt hạn mức trung hạn, giải ngân trực tiếp cho nhà cung cấp theo từng đợt sau khi kiểm tra hóa đơn và phần vốn tự có của khách hàng.

| Dữ kiện | Giá trị |
|---|---|
| Khách hàng vay | Công ty Minh Thành |
| Mã khách hàng | CUS-2408 |
| Mã khoản vay | LN-2026-017 |
| Hạn mức được phê duyệt | 1.200.000.000 VND |
| Mục đích vay | Mua dây chuyền và thiết bị sản xuất |
| Thời hạn vay | 24 tháng |
| Lãi suất giả định | 9,5%/năm |
| Cơ sở tính lãi | Actual/365 |
| Phương thức giải ngân | Chuyển trực tiếp cho nhà cung cấp |
| Tài khoản vay/loan subledger | LN-2026-017 |
| Tài khoản thanh toán khách hàng | 001-220045 |
| Ngày phê duyệt | 25/09/2026 |
| Ngày hợp đồng có hiệu lực | 28/09/2026 |
| Tài sản bảo đảm | Máy móc hiện hữu và quyền tài sản theo hồ sơ |
| Giá trị định giá giả định | 1.800.000.000 VND |

Phê duyệt tín dụng cho phép giải ngân tối đa 1,2 tỷ VND trong thời hạn hiệu lực, nhưng từng lần rút vốn vẫn phải đáp ứng điều kiện trong hợp đồng và quyết định tín dụng. Hạn mức còn lại chỉ giảm khi ngân hàng ghi nhận khoản giải ngân theo quy tắc sản phẩm; một yêu cầu mới ở trạng thái nháp hoặc bị từ chối không làm tăng dư nợ.

## 3. Điều kiện giải ngân đã được phê duyệt

Quyết định tín dụng và hợp đồng quy định các điều kiện chính:

1. Hợp đồng tín dụng và khế ước nhận nợ đã ký đúng thẩm quyền.
2. Hồ sơ tài sản bảo đảm hoàn tất đăng ký/biện pháp bảo đảm theo yêu cầu.
3. Ngân hàng tài trợ tối đa 80% giá trị hóa đơn đủ điều kiện; khách hàng phải góp 20% vốn tự có và chứng minh khoản tiền đã thanh toán theo chứng từ được chấp thuận.
4. Hóa đơn/hợp đồng mua thiết bị đúng mục đích vay.
5. Nhà cung cấp và tài khoản thụ hưởng đã được xác minh.
6. Không có sự kiện vi phạm hoặc điều kiện dừng giải ngân tại ngày rút vốn.
7. Số tiền rút vốn nằm trong hạn mức còn lại và lịch giải ngân.
8. Hồ sơ rút vốn được kiểm tra, phê duyệt theo maker-checker.

### Chứng từ của hai đợt

| Chứng từ | Đợt 1 | Đợt 2 |
|---|---|---|
| Hóa đơn nhà cung cấp | INV-MT-801 | INV-MT-802 |
| Giá trị hóa đơn | 500.000.000 VND | 375.000.000 VND |
| Tỷ lệ tài trợ giả định | 80% | 80% |
| Vốn tự có khách hàng | 100.000.000 VND | 75.000.000 VND |
| Số tiền đề nghị giải ngân | 400.000.000 VND | 300.000.000 VND |
| Nhà cung cấp | Công ty Thiết bị Đông Á | Công ty Cơ khí Nam Việt |
| Tài khoản nhận | 020-801100 | 020-802200 |

Chứng từ vốn tự có cho thấy khách hàng đã thanh toán 100 triệu cho hóa đơn INV-MT-801 và 75 triệu cho hóa đơn INV-MT-802 từ nguồn vốn của mình. Trong case, hai khoản vốn tự có đã được xác minh trước khi giải ngân tương ứng.

## 4. Hai yêu cầu giải ngân cần phân biệt

### Đợt 1 – cùng yêu cầu bị gửi lại

| Trường | Giá trị |
|---|---|
| Drawdown Request ID | DRQ-801 |
| Idempotency Key | IDEM-DRQ-801 |
| Loan Drawdown ID | LD-801 |
| Loan subledger transaction | LST-801 |
| Journal GL | J-801 |
| Payment Instruction ID | PI-801 |
| Settlement Reference | SET-801 |
| Beneficiary Confirmation | BCR-801 |
| Hóa đơn | INV-MT-801 |
| Số tiền | 400.000.000 VND |

Khách hàng gửi DRQ-801. Core banking tiếp nhận, kiểm tra điều kiện và tạo LD-801, LST-801, J-801. Phản hồi về kênh bị timeout. Kênh gửi lại cùng DRQ-801, cùng IDEM-DRQ-801 và cùng nội dung. Hệ thống tra cứu yêu cầu gốc và trả trạng thái LD-801; không tạo khoản giải ngân thứ hai.

### Đợt 2 – yêu cầu rút vốn độc lập

| Trường | Giá trị |
|---|---|
| Drawdown Request ID | DRQ-802 |
| Idempotency Key | IDEM-DRQ-802 |
| Loan Drawdown ID | LD-802 |
| Loan subledger transaction | LST-802 |
| Journal GL | J-802 |
| Payment Instruction ID | PI-802 |
| Settlement Reference | SET-802 |
| Beneficiary Confirmation | BCR-802 |
| Hóa đơn | INV-MT-802 |
| Số tiền | 300.000.000 VND |

DRQ-802 có chỉ thị, hóa đơn, Request ID và Idempotency Key riêng. Đây là đợt giải ngân độc lập thuộc cùng khoản vay LN-2026-017.

## 5. Dòng thời gian sự kiện

| Thời điểm | Sự kiện | Mã/bằng chứng |
|---|---|---|
| 25/09/2026 | Hội đồng/cấp có thẩm quyền phê duyệt hạn mức 1,2 tỷ | CR-APP-017 |
| 28/09/2026 | Hợp đồng tín dụng có hiệu lực | FAC-017 |
| 29/09/2026 | Hoàn tất đăng ký tài sản bảo đảm | SEC-017 |
| 30/09/2026 | Xác minh vốn tự có cho hóa đơn đợt 1 | EQUITY-801 |
| 01/10/2026 08:55 | Kiểm tra điều kiện giải ngân đợt 1 | PRE-801 |
| 01/10/2026 09:00 | Khách hàng gửi DRQ-801 | DRQ-801/IDEM-DRQ-801 |
| 01/10/2026 09:02 | Người có thẩm quyền duyệt đợt 1 | APR-801 |
| 01/10/2026 09:05 | Tạo LD-801, LST-801 và J-801 | LD-801/LST-801/J-801 |
| 01/10/2026 09:06 | Kênh timeout sau khi giao dịch đã được tạo | TMO-801 |
| 01/10/2026 09:07 | Kênh gửi lại cùng DRQ-801/IDEM-DRQ-801 | RETRY-801 |
| 01/10/2026 09:07:05 | Hệ thống trả trạng thái LD-801 gốc | LOOKUP-801 |
| 01/10/2026 09:10 | Gửi PI-801 đến Ngân hàng B | PI-801 |
| 01/10/2026 09:15 | Payment rail chấp nhận PI-801 | ACK-801 |
| 01/10/2026 09:25 | PI-801 settlement hoàn tất | SET-801 |
| 01/10/2026 09:30 | Nhà cung cấp xác nhận nhận 400 triệu | BCR-801 |
| 02/10/2026 | Xác minh vốn tự có cho hóa đơn đợt 2 | EQUITY-802 |
| 03/10/2026 08:50 | Kiểm tra điều kiện giải ngân đợt 2 | PRE-802 |
| 03/10/2026 09:00 | Khách hàng gửi DRQ-802 | DRQ-802/IDEM-DRQ-802 |
| 03/10/2026 09:02 | Người có thẩm quyền duyệt đợt 2 | APR-802 |
| 03/10/2026 09:05 | Tạo LD-802, LST-802 và J-802 | LD-802/LST-802/J-802 |
| 03/10/2026 09:10 | Gửi PI-802 | PI-802 |
| 03/10/2026 09:15 | Payment rail chấp nhận PI-802 | ACK-802 |
| 03/10/2026 09:25 | PI-802 settlement hoàn tất | SET-802 |
| 03/10/2026 09:30 | Nhà cung cấp xác nhận nhận 300 triệu | BCR-802 |
| 11/10/2026 | Đối chiếu dư nợ, GL, clearing và lãi | RECON-LN-017 |

Thời gian là dữ liệu giả định theo cùng múi giờ. Hồ sơ thực tế phải lưu timestamp gốc, múi giờ, nguồn thời gian và thời điểm nhận thông điệp nếu khác với thời điểm sự kiện.

## 6. Bộ chứng cứ cần thu thập

| Nhóm | Mã bằng chứng | Nội dung |
|---|---|---|
| Phê duyệt tín dụng | CR-APP-017 | Hạn mức, mục đích, thời hạn, lãi suất và điều kiện |
| Hợp đồng | FAC-017 | Hợp đồng tín dụng và điều khoản rút vốn |
| Tài sản bảo đảm | SEC-017 | Hồ sơ đăng ký và phạm vi tài sản |
| Vốn tự có | EQUITY-801, EQUITY-802 | Chứng từ khách hàng đã góp vốn |
| Hóa đơn | INV-MT-801, INV-MT-802 | Hóa đơn và hợp đồng mua thiết bị |
| Kiểm tra điều kiện | PRE-801, PRE-802 | Checklist điều kiện trước giải ngân |
| Yêu cầu rút vốn | DRQ-801, DRQ-802 | Nội dung, số tiền, người nhận, ngày yêu cầu |
| Retry | TMO-801, RETRY-801, LOOKUP-801 | Timeout, lần gửi lại và kết quả tra cứu |
| Phê duyệt | APR-801, APR-802 | Người duyệt, vai trò, phiên bản nội dung |
| Loan subledger | LD-801, LST-801, LD-802, LST-802 | Hai lần tăng dư nợ gốc |
| GL | J-801, J-802 | Journal ghi Nợ khoản cho vay/Có clearing |
| Thanh toán | PI-801, PI-802, ACK-801, ACK-802 | Lệnh thanh toán và phản hồi |
| Settlement | SET-801, SET-802 | Bằng chứng quyết toán |
| Ngân hàng nhận | BCR-801, BCR-802 | Xác nhận nhà cung cấp được ghi Có |
| Đối soát | RECON-LN-017 | Bảng nối hồ sơ, dư nợ, GL, clearing và tiền đến |

Mã trong bảng là chỉ mục chứng cứ của case. Khi xử lý thực tế, phải lấy bản ghi/chứng từ từ hệ thống phát hành, kiểm tra nguồn và lưu theo quyền; không coi mã tham chiếu giả định là bằng chứng thật.

## 7. Yêu cầu người học

Hoàn thiện hồ sơ khoản vay và đối chiếu kết quả giải ngân theo các đầu việc:

1. Nối quyết định tín dụng, hợp đồng, tài sản bảo đảm, vốn tự có và điều kiện giải ngân.
2. Xác định từng yêu cầu rút vốn có đủ điều kiện và còn trong hạn mức hay không.
3. Dựng decision trail: ai lập, ai kiểm tra, ai phê duyệt, quyền và phiên bản được duyệt.
4. Phân loại RETRY-801 là lần gửi lại DRQ-801, không phải đợt giải ngân mới.
5. Chứng minh DRQ-802 là yêu cầu độc lập dù cùng khoản vay.
6. Nối LD/LST với journal GL, payment instruction, settlement và xác nhận nhà cung cấp.
7. Tính dư nợ gốc, hạn mức đã sử dụng và hạn mức còn lại.
8. Xác định ngày giá trị và lãi phát sinh trên từng đợt giải ngân.
9. Đối chiếu clearing/nostro và xác định có khoản tiền nào còn treo.
10. Đưa ra kết luận đóng từng đợt và toàn bộ hồ sơ giải ngân.

### Bảng tổng hợp cần hoàn thiện

| Trường | Đợt 1 | Đợt 2 |
|---|---|---|
| Drawdown Request ID | DRQ-801 | DRQ-802 |
| Idempotency Key | IDEM-DRQ-801 | IDEM-DRQ-802 |
| Hóa đơn | INV-MT-801 | INV-MT-802 |
| Số tiền đề nghị | 400.000.000 | 300.000.000 |
| Loan Drawdown ID | LD-801 | LD-802 |
| Loan subledger transaction | LST-801 | LST-802 |
| Journal GL | J-801 | J-802 |
| Payment Instruction | PI-801 | PI-802 |
| Settlement | SET-801 | SET-802 |
| Xác nhận nhà cung cấp | BCR-801 | BCR-802 |
| Kết luận retry/độc lập | ... | ... |
| Trạng thái cuối | ... | ... |

### Câu hỏi phân tích

- Vì sao hai lần gửi DRQ-801 không được tính thành 800 triệu dư nợ?
- Hai lệnh có cùng khoản vay và cùng người nhận có thể là hai đợt giải ngân độc lập trong trường hợp nào?
- Nếu có J-801 nhưng chưa có PI-801, dư nợ và clearing đang ở trạng thái nào?
- Nếu PI-801 đã settlement nhưng chưa có BCR-801, có thể kết luận nhà cung cấp đã nhận tiền đến đâu?
- Nếu loan subledger ghi nợ 700 triệu nhưng GL chỉ ghi 400 triệu, cần điều tra journal nào?
- Nếu đợt 2 chưa đủ chứng từ vốn tự có, hạn mức còn lại có bị giảm không?
- Nếu ngày giá trị của đợt 2 thay đổi từ 03/10 sang 05/10, lãi tính lại như thế nào?
- Nếu một đợt giải ngân bị hoàn trả, dư nợ gốc có tự động giảm ngay khi gửi yêu cầu recall không?

### Rút tiêu chí nghiệm thu từ hợp đồng, bút toán và dư nợ cuối ngày

Mỗi tiêu chí phải có nguồn quy tắc, sự kiện tài chính cần kiểm tra và kết quả số dư mong đợi. Không viết tiêu chí chung như “giải ngân đúng” nếu chưa chỉ ra điều khoản, journal và chỉ tiêu cuối ngày dùng để xác nhận.

| Nguồn trong hồ sơ | Quy tắc cần kiểm tra | Bút toán/sự kiện liên quan | Kết quả cuối ngày trong case | Tiêu chí tương ứng |
|---|---|---|---|---|
| CR-APP-017 và FAC-017 | Tổng giải ngân không vượt hạn mức cam kết 1,2 tỷ | Hai drawdown LD-801 và LD-802 | Dư nợ gốc 700 triệu; hạn mức chưa giải ngân 500 triệu | LN-01, LN-19, LN-20 |
| Điều khoản tỷ lệ tài trợ 80% và INV-MT-801 | Tài trợ tối đa 80% hóa đơn 500 triệu; vốn tự có 100 triệu phải được chứng minh | PRE-801, EQUITY-801, LD-801 | Giải ngân đợt 1 đúng 400 triệu | LN-04, LN-05, LN-16 |
| Điều khoản tỷ lệ tài trợ 80% và INV-MT-802 | Tài trợ tối đa 80% hóa đơn 375 triệu; vốn tự có 75 triệu phải được chứng minh | PRE-802, EQUITY-802, LD-802 | Giải ngân đợt 2 đúng 300 triệu | LN-06, LN-07, LN-17 |
| Điều khoản rút vốn và kiểm soát chống trùng | Cùng Request ID/Idempotency Key chỉ tạo một đợt giải ngân | DRQ-801, LD-801, LST-801, J-801 | Retry không làm dư nợ vượt 400 triệu ở đợt 1 | LN-08, LN-09, LN-10, LN-18 |
| Điều khoản ghi nhận giải ngân | Mỗi đợt ghi tăng khoản phải thu cho vay đúng một lần | Dr Cho vay/Có clearing trong J-801 và J-802 | GL loan control và loan subledger cùng tăng 700 triệu | LN-21, LN-22, LN-23 |
| Điều khoản thanh toán trực tiếp nhà cung cấp | Tiền phải đến đúng nhà cung cấp/tài khoản đã được duyệt | PI-801/802, SET-801/802, journal clearing/nostro | Clearing của hai đợt bằng 0 sau settlement; nostro giảm tổng 700 triệu | LN-24, LN-25, LN-27, LN-28, LN-29 |
| Điều khoản ngày giá trị và lãi suất 9,5% Actual/365 | Lãi tính trên dư nợ thực tế từ value date của từng đợt | LD-801 ngày 01/10; LD-802 ngày 03/10 | Lãi minh họa đến 11/10 là 1.665.754 VND khi làm tròn riêng từng đợt | LN-31, LN-32, LN-33, LN-34, LN-35 |
| Điều khoản hủy/hoàn trả và nghĩa vụ vay | Chỉ điều chỉnh dư nợ khi có căn cứ hủy/return và tiền thực tế được xử lý | Return reference, clearing, journal đảo/điều chỉnh | Không tự giảm dư nợ chỉ vì gửi recall; khoản pending còn được theo dõi | LN-37 đến LN-45 |

### Mẫu viết một tiêu chí có thể nghiệm thu

**Nguồn:** FAC-017 quy định tổng số tiền giải ngân không vượt 1.200.000.000 VND.

**Dữ kiện:** LD-801 đã ghi nhận 400.000.000 VND; DRQ-801 được gửi lại cùng IDEM-DRQ-801; sau đó LD-802 độc lập được ghi nhận 300.000.000 VND.

**Thao tác:** Tra cứu lần retry DRQ-801, đối chiếu loan subledger, GL và tổng hợp dư nợ cuối ngày.

**Kết quả mong đợi:** Retry không tạo LD/LST/journal mới; dư nợ gốc là 700.000.000 VND; hạn mức còn lại là 500.000.000 VND; loan subledger khớp GL control account.

**Bằng chứng đạt:** Request/Idempotency Key, LD-801/LD-802, J-801/J-802 và báo cáo dư nợ cuối ngày được liên kết trong cùng hồ sơ.

## 8. Kiểm tra điều kiện tiên quyết và hạn mức

Trước mỗi lần giải ngân, người kiểm tra phải đối chiếu:

- CR-APP-017 còn hiệu lực và chưa bị thu hồi/giảm hạn mức.
- FAC-017 đã ký, đúng pháp nhân và đúng người đại diện.
- SEC-017 hoàn tất theo điều kiện được phê duyệt.
- Chứng từ vốn tự có tương ứng hóa đơn đã xác minh.
- Hóa đơn/nhà cung cấp/tài khoản thụ hưởng đúng mục đích.
- Không có điều kiện dừng giải ngân hoặc vi phạm nghĩa vụ.
- Số tiền rút vốn không vượt hạn mức cam kết còn lại.
- Tổng giải ngân không vượt tỷ lệ tài trợ và lịch rút vốn.
- Người lập/duyệt đúng thẩm quyền.

### Hạn mức trước và sau từng đợt

| Mốc | Hạn mức cam kết | Giải ngân đã ghi nhận | Hạn mức còn lại |
|---|---:|---:|---:|
| Trước đợt 1 | 1.200.000.000 | 0 | 1.200.000.000 |
| Sau LD-801 | 1.200.000.000 | 400.000.000 | 800.000.000 |
| Sau retry DRQ-801 | 1.200.000.000 | 400.000.000 | 800.000.000 |
| Sau LD-802 | 1.200.000.000 | 700.000.000 | 500.000.000 |

Retry không làm giảm hạn mức thêm lần nữa. Một yêu cầu rút vốn mới chỉ được coi là đợt độc lập khi có chỉ thị riêng, đủ điều kiện và được ghi nhận thành công.

Trong case này, ngân hàng earmark phần hạn mức cho yêu cầu rút vốn đã được tiếp nhận và đang chờ xử lý. Hạn mức khả dụng để nhận yêu cầu mới được tính:

\[
\text{Hạn mức khả dụng} =
\text{Hạn mức cam kết} -
\text{Dư nợ đã giải ngân} -
\text{Hạn mức đang earmark}
\]

| Mốc | Dư nợ đã giải ngân | Hạn mức đang earmark | Hạn mức khả dụng |
|---|---:|---:|---:|
| Trước DRQ-801 | 0 | 0 | 1.200.000.000 |
| DRQ-801 được tiếp nhận và earmark | 0 | 400.000.000 | 800.000.000 |
| LD-801 đã ghi nhận, earmark được tiêu thụ | 400.000.000 | 0 | 800.000.000 |
| Retry DRQ-801 | 400.000.000 | 0 | 800.000.000 |
| DRQ-802 được tiếp nhận và earmark | 400.000.000 | 300.000.000 | 500.000.000 |
| LD-802 đã ghi nhận, earmark được tiêu thụ | 700.000.000 | 0 | 500.000.000 |

Nếu chính sách sản phẩm không earmark hạn mức khi tiếp nhận yêu cầu, chỉ tiêu hạn mức khả dụng sẽ được tính theo quy tắc khác. Dù áp dụng cách nào, retry cùng yêu cầu không được giữ thêm 400 triệu lần thứ hai.

## 9. Kiểm tra hồ sơ vốn tự có và tỷ lệ tài trợ

Đợt 1 có hóa đơn 500 triệu, tỷ lệ tài trợ 80%, vốn tự có 100 triệu. Đợt 2 có hóa đơn 375 triệu, tỷ lệ tài trợ 80%, vốn tự có 75 triệu.

| Hạng mục | Đợt 1 | Đợt 2 | Tổng |
|---|---:|---:|---:|
| Giá trị hóa đơn | 500.000.000 | 375.000.000 | 875.000.000 |
| Vốn tự có | 100.000.000 | 75.000.000 | 175.000.000 |
| Tài trợ từ khoản vay | 400.000.000 | 300.000.000 | 700.000.000 |

Phải xác định chứng từ vốn tự có phản ánh tiền đã thanh toán thật cho nhà cung cấp hay chỉ là cam kết góp vốn. Nếu hợp đồng yêu cầu khách hàng góp vốn trước, chỉ ghi nhận điều kiện đạt khi có sao kê/phiếu chi/chứng từ phù hợp.

Không tính vốn tự có vào dư nợ gốc. Không giảm hạn mức vay bởi phần vốn tự có của khách hàng.

## 10. Kiểm tra decision trail

Với từng đợt, hồ sơ phải chứng minh:

- Người lập yêu cầu rút vốn.
- Người kiểm tra điều kiện tín dụng và chứng từ.
- Người phê duyệt theo thẩm quyền và hạn mức.
- Mandate/ủy quyền có hiệu lực tại thời điểm phê duyệt.
- Phiên bản nội dung được duyệt gồm số tiền, người thụ hưởng, mục đích và ngày giải ngân.
- Không có thay đổi số tiền/tài khoản nhận sau phê duyệt mà thiếu duyệt lại.
- Phê duyệt của ngân hàng không thay thế chứng từ/ủy quyền của khách hàng.

Một trạng thái “approved” không đủ nếu không xác định được ai duyệt, quyền nào và phiên bản dữ liệu nào. Nếu U-201 duyệt DRQ-801 nhưng tài khoản nhận bị thay sau đó, cần kiểm tra chính sách có yêu cầu phê duyệt lại hay không.

## 11. Kiểm tra loan subledger và dư nợ gốc

Loan subledger phải ghi nhận từng đợt giải ngân theo khoản vay, ngày giá trị, số tiền và lịch trả nợ. Trong case:

| Đợt | Loan Drawdown ID | Ngày giá trị | Tăng dư nợ gốc |
|---|---|---|---:|
| 1 | LD-801 | 01/10/2026 | 400.000.000 |
| 2 | LD-802 | 03/10/2026 | 300.000.000 |
| Retry đợt 1 | Không tạo mới | Không phát sinh | 0 |
| **Tổng** | | | **700.000.000** |

Dư nợ gốc sau hai đợt là 700 triệu VND. Không cộng lãi dự thu vào dư nợ gốc nếu hợp đồng và chính sách không quy định vốn hóa lãi.

Nếu có hai Loan Drawdown ID cho cùng DRQ-801, cần xác minh đó là hai lần ghi nợ thật hay một bản ghi kỹ thuật bị tạo trùng. Đối chiếu loan subledger, GL, payment instruction và tiền thực chuyển trước khi lập bút toán đảo.

## 12. Bút toán GL khi giải ngân

Khi giải ngân trực tiếp cho nhà cung cấp, bút toán minh họa cho từng đợt:

### J-801 – giải ngân 400 triệu

| Tài khoản GL minh họa | Nợ/Có | Số tiền |
|---|---|---:|
| Cho vay khách hàng – dư nợ gốc | Nợ | 400.000.000 |
| Phải trả thanh toán/clearing | Có | 400.000.000 |

### J-802 – giải ngân 300 triệu

| Tài khoản GL minh họa | Nợ/Có | Số tiền |
|---|---|---:|
| Cho vay khách hàng – dư nợ gốc | Nợ | 300.000.000 |
| Phải trả thanh toán/clearing | Có | 300.000.000 |

Tổng dư nợ cho vay trên GL tăng 700 triệu; clearing phải trả tăng 700 triệu trước khi settlement. Loan subledger và GL control account phải khớp theo khoản vay/sản phẩm/đồng tiền/pháp nhân và thời điểm.

## 13. Bút toán khi settlement

Khi ngân hàng thanh toán cho nhà cung cấp:

| Tài khoản GL minh họa | Nợ/Có | Số tiền |
|---|---|---:|
| Phải trả thanh toán/clearing | Nợ | 700.000.000 |
| Tiền gửi thanh toán tại ngân hàng khác/nostro | Có | 700.000.000 |

Nếu settlement theo từng đợt, phải có journal 400 triệu tham chiếu SET-801 và journal 300 triệu tham chiếu SET-802. Sau khi cả hai settlement hoàn tất, clearing của hai đợt về 0. Không ghi Nợ dư nợ gốc lần thứ hai ở bước settlement; dư nợ đã tăng tại thời điểm ghi nhận giải ngân theo chính sách.

Nếu clearing còn treo, phải xác định lệnh đã gửi, được chấp nhận, bị trả lại hay đang chờ. Không ép clearing về 0 bằng bút toán không có bằng chứng.

## 14. Đối chiếu tiền đến nhà cung cấp

Mỗi payment instruction phải khớp:

- Nhà cung cấp đúng với hóa đơn.
- Tài khoản nhận đúng với xác minh người thụ hưởng.
- Số tiền và đồng tiền đúng.
- Payment reference nối với LD/LST và journal.
- Sao kê nostro có dòng tiền ra phù hợp settlement.
- Xác nhận ngân hàng nhận/nhà cung cấp phù hợp từng đợt.

| Đợt | Payment Instruction | Settlement | Số tiền | Xác nhận nhận tiền |
|---|---|---|---:|---|
| 1 | PI-801 | SET-801 | 400.000.000 | BCR-801 |
| 2 | PI-802 | SET-802 | 300.000.000 | BCR-802 |
| **Tổng** | | | **700.000.000** | Hai xác nhận riêng |

Settlement chứng minh nghĩa vụ giữa các bên thanh toán đã hoàn tất theo scheme. Nếu không có xác nhận từ ngân hàng nhận hoặc nhà cung cấp, phải ghi rõ giới hạn bằng chứng về việc người thụ hưởng cuối cùng đã được ghi Có.

## 15. Tính lãi trên từng đợt giải ngân

Giả định lãi suất 9,5%/năm, Actual/365, lãi tính từ ngày giá trị giải ngân. Tính đến hết ngày 11/10/2026:

- LD-801: 400.000.000 VND từ 01/10 đến 11/10, 10 ngày.
- LD-802: 300.000.000 VND từ 03/10 đến 11/10, 8 ngày.

Công thức minh họa:

\[
I = P \times r \times \frac{d}{365}
\]

| Đợt | Dư nợ | Lãi suất | Số ngày | Lãi minh họa |
|---|---:|---:|---:|---:|
| LD-801 | 400.000.000 | 9,5% | 10 | 1.041.096 VND |
| LD-802 | 300.000.000 | 9,5% | 8 | 624.658 VND |
| **Tổng** | | | | **1.665.754 VND** |

Giá trị lãi được làm tròn riêng cho từng đợt đến VND gần nhất rồi cộng thành 1.665.754 VND. Hệ thống thực tế có thể áp dụng quy tắc làm tròn, ngày bắt đầu/kết thúc và cơ sở ngày khác theo hợp đồng. Không tính lãi cho lần retry DRQ-801 vì không có đợt giải ngân thứ hai.

Nếu ngày giá trị LD-802 bị sửa từ 03/10 thành 05/10 theo phê duyệt hợp lệ, số ngày tính đến 11/10 giảm từ 8 còn 6; lãi giảm theo 2 ngày trên 300 triệu. Phải giữ posting date và value date riêng, không tự sửa ngày gốc.

## 16. Kiểm tra lịch trả nợ và hạn mức

Sau giải ngân:

- Dư nợ gốc là 700 triệu VND.
- Hạn mức cam kết là 1,2 tỷ VND.
- Hạn mức chưa giải ngân là 500 triệu VND.
- Lịch trả nợ phải ghi nhận từng ngày giá trị giải ngân.
- Lãi dự thu phải tính theo dư nợ thực tế từng ngày.
- Các khoản phí/thuế được theo dõi riêng, không tự cộng vào gốc.

Nếu hợp đồng có lịch trả nợ riêng theo từng đợt hoặc ngày giải ngân, phải giữ đúng ngày bắt đầu kỳ lãi và lịch đến hạn. Không lấy ngày phê duyệt 25/09 làm ngày bắt đầu tính lãi cho cả hạn mức nếu tiền chỉ được giải ngân tháng 10.

## 17. Phân biệt retry với hai đợt giải ngân hợp lệ

| Tiêu chí | Retry đợt 1 | Đợt giải ngân độc lập |
|---|---|---|
| Request ID | Cùng DRQ-801 | DRQ-802 riêng |
| Idempotency Key | IDEM-DRQ-801 | IDEM-DRQ-802 |
| Chỉ thị/hóa đơn | Một chỉ thị INV-MT-801 | Chỉ thị INV-MT-802 riêng |
| Loan Drawdown ID | Trả về LD-801 gốc | LD-802 mới |
| Loan subledger | Không tăng thêm | Tăng thêm 300 triệu |
| Journal GL | Không tạo J mới | Có J-802 riêng |
| Payment Instruction | Không tạo PI mới | Có PI-802 riêng |
| Dư nợ | Không thay đổi | Tăng 300 triệu |

Không kết luận retry chỉ vì số tiền bằng nhau. Không kết luận độc lập chỉ vì hệ thống sinh ID mới. Phải kiểm tra chỉ thị khách hàng, khóa idempotency, hóa đơn, nội dung, journal và tiền thực tế.

## 18. Xử lý giải ngân bị từ chối, pending hoặc trả lại

| Tình huống | Dư nợ và xử lý |
|---|---|
| Bị từ chối trước khi tạo loan drawdown | Không tăng dư nợ; giải phóng hold nếu có |
| Đã tạo hold nhưng chưa ghi nhận giải ngân | Hạn mức có thể bị earmark theo chính sách; chưa tăng dư nợ |
| Đã ghi nhận dư nợ và tạo clearing, payment chưa gửi | Dư nợ đã tăng theo ngày ghi nhận; xử lý tiếp hoặc hủy theo quy trình |
| Payment rail pending | Không tạo drawdown mới; tra soát payment instruction gốc |
| Settlement hoàn tất | Không ghi tăng dư nợ lần nữa |
| Bị từ chối sau khi đã tăng dư nợ nhưng chưa chuyển tiền | Cần bút toán đảo/điều chỉnh dư nợ và clearing theo căn cứ |
| Tiền bị trả lại sau settlement | Xác minh tiền thực về; xử lý hoàn/đảo dư nợ theo hợp đồng và chính sách |

Không giảm dư nợ chỉ vì đã gửi recall. Nếu tiền chưa về hoặc nghĩa vụ vay vẫn còn theo hợp đồng, phải giữ khoản phải thu/tra soát và xử lý đúng thẩm quyền. Việc có giảm dư nợ khi giải ngân bị hủy phụ thuộc việc giao dịch giải ngân có bị hủy hợp lệ và nghĩa vụ của khách hàng đã phát sinh hay chưa.

## 19. Các biến thể để kiểm tra ngoại lệ

### Biến thể A – retry tạo thêm loan drawdown

Nếu retry DRQ-801 tạo LD-801B và LST-801B:

- Kiểm tra cùng Request ID/Idempotency Key và nội dung.
- Xác định có hai journal tăng dư nợ hay không.
- Kiểm tra có một hay hai payment instruction và tiền đi một hay hai lần.
- Nếu chỉ có một lần giải ngân thực tế, xác định bản ghi dư nợ/journal trùng.
- Chỉ đảo phần trùng sau khi xác định nghĩa vụ tiền và có phê duyệt.

### Biến thể B – loan subledger và GL không khớp

Nếu loan subledger tăng 700 triệu nhưng GL loan control account chỉ tăng 400 triệu:

- Tìm journal của LD-802.
- Kiểm tra journal đang pending, rejected hay đã post.
- Không ghi tăng dư nợ khách hàng lần nữa nếu subledger đã đúng.
- Bổ sung/sửa GL theo quy trình và đối chiếu lại control account.

### Biến thể C – đã tăng dư nợ nhưng settlement chưa hoàn tất

Nếu LD-802 và J-802 đã post nhưng PI-802 chưa settlement:

- Dư nợ gốc có thể đã tăng theo quy tắc ghi nhận giải ngân.
- Clearing phản ánh khoản phải trả chưa hoàn tất.
- Không tạo LD-802B hoặc ghi tăng dư nợ lần hai.
- Tra soát PI-802 và giữ trạng thái pending.

### Biến thể D – sai tài khoản nhà cung cấp

Nếu PI-802 gửi đến tài khoản khác với tài khoản đã duyệt:

- Dừng/recall nếu còn khả năng và theo quyền.
- Giữ nguyên audit trail của tài khoản được duyệt và tài khoản thực gửi.
- Xác minh tiền đã đi/được trả lại chưa.
- Không tự sửa beneficiary trên giao dịch đã gửi.
- Chỉ giải ngân lại khi có phương án, chứng từ và phê duyệt mới.

### Biến thể E – điều kiện vốn tự có chưa đạt

Nếu EQUITY-802 chưa chứng minh khách hàng đã góp 75 triệu:

- PRE-802 phải ở trạng thái chưa đạt.
- Không được phê duyệt/ghi nhận giải ngân theo điều kiện case.
- Không giảm hạn mức đã cam kết chỉ vì yêu cầu nháp.
- Nếu đã giải ngân do lỗi kiểm soát, mở hồ sơ vi phạm điều kiện và đánh giá biện pháp xử lý.

### Biến thể F – ngày giá trị thay đổi

Nếu LD-802 được ghi sổ ngày 03/10 nhưng value date hợp lệ là 05/10:

- Lưu posting date và value date riêng.
- Tính lại lãi theo ngày giá trị được duyệt.
- Đánh giá ảnh hưởng lịch trả nợ và sao kê.
- Không xóa journal gốc hoặc tự backdate vào kỳ đã đóng.

## 20. Hồ sơ điều chỉnh và bút toán đảo

Nếu phát hiện ghi tăng dư nợ trùng, hồ sơ điều chỉnh phải có:

- Case/Discrepancy ID.
- DRQ, Idempotency Key, Loan Drawdown ID và Loan subledger transaction.
- Journal GL gốc và journal bị nghi trùng.
- Payment Instruction, settlement và sao kê nostro.
- Chứng từ chứng minh chỉ thị và số tiền thực giải ngân.
- Tác động đến dư nợ, hạn mức, lãi và lịch trả nợ.
- Người lập, người kiểm tra và người phê duyệt.
- Journal điều chỉnh/đảo và kết quả đối chiếu sau xử lý.

Ví dụ journal đảo dư nợ trùng 400 triệu, khi chứng minh không có lần giải ngân thứ hai:

| Tài khoản GL minh họa | Nợ/Có | Số tiền |
|---|---|---:|
| Phải trả thanh toán/clearing | Nợ | 400.000.000 |
| Cho vay khách hàng – dư nợ gốc | Có | 400.000.000 |

Đây chỉ là ví dụ khi journal trùng đã ghi Nợ khoản cho vay/Có clearing và chưa phát sinh dòng tiền thực tế lần hai. Nếu tiền đã chuyển hai lần, không thể chỉ đảo clearing; phải tra soát khoản tiền chuyển thừa và xác định khoản phải thu/thu hồi theo thực tế. Không dùng bút toán minh họa này thay cho phân tích từng journal gốc.

## 21. Đối chiếu dư nợ, hạn mức và lãi

Sau hai đợt:

| Chỉ tiêu | Kết quả |
|---|---:|
| Hạn mức được phê duyệt | 1.200.000.000 VND |
| Giải ngân hợp lệ đợt 1 | 400.000.000 VND |
| Retry đợt 1 | 0 VND tăng thêm |
| Giải ngân hợp lệ đợt 2 | 300.000.000 VND |
| Tổng dư nợ gốc | 700.000.000 VND |
| Hạn mức còn lại | 500.000.000 VND |
| Clearing trước settlement | 700.000.000 VND |
| Clearing sau hai settlement | 0 VND |
| Lãi minh họa đến 11/10 | 1.665.754 VND |

Kết quả chỉ đúng khi cả hai đợt đủ điều kiện, đã được ghi nhận hợp lệ và không có khoản giải ngân/thu nợ khác trong kỳ.

## 22. Tiêu chí đóng hồ sơ giải ngân

Mỗi đợt giải ngân chỉ được đóng khi:

- Điều kiện tín dụng và điều kiện tiên quyết được chứng minh.
- Yêu cầu rút vốn có mã riêng và nội dung hợp lệ.
- Người lập/duyệt đúng quyền, phê duyệt gắn với đúng phiên bản.
- Loan Drawdown ID và loan subledger entry tồn tại đúng một lần.
- Journal GL cân bằng và khớp loan subledger.
- Payment Instruction khớp người thụ hưởng, số tiền và mục đích.
- Settlement và nostro khớp.
- Bằng chứng ngân hàng nhận/nhà cung cấp ghi Có phù hợp phạm vi kết luận.
- Clearing không còn số dư liên quan sau settlement.
- Dư nợ, hạn mức còn lại, ngày giá trị và lãi được tính đúng.
- Retry không tạo đợt giải ngân hoặc journal thứ hai.
- Hồ sơ có bằng chứng, người kiểm tra độc lập và người đóng.

Nếu payment rail đã settlement nhưng chưa có xác nhận người thụ hưởng, kết luận phải nêu rõ giới hạn bằng chứng và tiếp tục tra soát; không tuyên bố nhà cung cấp đã nhận tiền nếu chưa có nguồn xác nhận phù hợp.

## 23. Tải cao, độ trễ và tính đúng của dư nợ

Trong đợt giải ngân cao điểm, nhiều yêu cầu rút vốn có thể được gửi đồng thời, retry sau timeout hoặc xử lý theo batch. Kiểm soát nghiệp vụ phải bảo đảm:

- Mỗi yêu cầu rút vốn có Request ID/Idempotency Key và Loan Drawdown ID rõ ràng.
- Retry cùng yêu cầu không tạo dư nợ, journal, hold hoặc payment instruction lần hai.
- Hai đợt giải ngân độc lập được kiểm tra hạn mức và điều kiện riêng.
- Tổng dư nợ không vượt hạn mức cam kết/giới hạn đã phê duyệt.
- Phê duyệt gắn với đúng hóa đơn, người thụ hưởng, số tiền và phiên bản.
- Hold/earmark hạn mức được chuyển sang giải ngân hoặc giải phóng đúng một lần.
- Loan subledger và GL control account đối chiếu được theo khoản vay.
- Clearing/nostro phản ánh đúng tiền đã/chưa settlement.
- Lãi tính từ ngày giá trị của từng đợt, không từ ngày phê duyệt hạn mức.
- Callback trùng hoặc đến sai thứ tự không tạo thêm dư nợ.
- Batch xử lý một phần phải lưu trạng thái từng drawdown.
- Giao dịch pending/unknown có chủ xử lý, tuổi tồn và SLA.

### Ví dụ batch giải ngân

Một batch có 100 yêu cầu rút vốn:

- 70 yêu cầu đã ghi nhận dư nợ và settlement.
- 10 yêu cầu bị từ chối trước ghi nhận dư nợ.
- 8 yêu cầu đã ghi nhận dư nợ, payment đang pending.
- 5 yêu cầu timeout nhưng chưa rõ đã tạo Loan Drawdown ID chưa.
- 4 yêu cầu retry trùng cùng Idempotency Key.
- 3 yêu cầu thiếu chứng từ điều kiện giải ngân.

Tổng 100 yêu cầu. Khi batch chạy lại:

- 70 yêu cầu thành công không tăng dư nợ lần nữa.
- 10 yêu cầu từ chối giữ trạng thái; không tạo dư nợ.
- 8 yêu cầu pending tiếp tục theo Payment Instruction gốc.
- 5 yêu cầu unknown phải tra cứu Request ID/Loan Drawdown ID trước hành động.
- 4 retry trùng không tạo thêm drawdown/journal/payment.
- 3 yêu cầu thiếu chứng từ giữ trạng thái chờ bổ sung, không được giải ngân.

Không chạy lại toàn batch như 100 yêu cầu mới. Phải đối chiếu số dòng, tổng tiền, trạng thái dư nợ, GL, clearing và settlement.

### Độ trễ và SLA

Theo dõi riêng:

1. p95/p99 từ nhận DRQ đến kiểm tra điều kiện.
2. Thời gian từ đủ chứng từ đến phê duyệt.
3. Thời gian từ phê duyệt đến ghi nhận loan subledger/GL.
4. Thời gian từ ghi nhận dư nợ đến gửi payment instruction.
5. Thời gian từ gửi lệnh đến ACK/settlement.
6. Thời gian từ settlement đến xác nhận nhà cung cấp.
7. Thời gian đối chiếu loan subledger với GL.
8. Tỷ lệ retry tạo duplicate drawdown/journal.
9. Tuổi tồn clearing và lệnh giải ngân pending/unknown.
10. Số khoản vay vượt hạn mức hoặc sai ngày bắt đầu tính lãi.

Không đánh giá đạt chỉ bằng tốc độ giải ngân. Dư nợ, hạn mức, tiền đến đúng người thụ hưởng và lãi phải được xác định chính xác; các lệnh chưa rõ kết quả phải được quản lý đến khi có bằng chứng.

## 24. Tiêu chí nghiệm thu nghiệp vụ

| Mã | Dữ kiện và thao tác | Kết quả cần đạt |
|---|---|---|
| LN-01 | CR-APP-017 phê duyệt hạn mức 1,2 tỷ | Lưu số tiền, mục đích, thời hạn, lãi suất và điều kiện |
| LN-02 | Hợp đồng FAC-017 chưa ký đủ | Không cho giải ngân |
| LN-03 | SEC-017 chưa hoàn tất điều kiện bảo đảm | PRE phải báo chưa đạt |
| LN-04 | Hóa đơn INV-MT-801 trị giá 500 triệu, tài trợ 80% | Số tiền vay tối đa theo case là 400 triệu |
| LN-05 | Vốn tự có đợt 1 là 100 triệu | Có chứng từ thanh toán thật trước giải ngân |
| LN-06 | Hóa đơn INV-MT-802 trị giá 375 triệu, tài trợ 80% | Số tiền vay theo case là 300 triệu |
| LN-07 | Vốn tự có đợt 2 là 75 triệu chưa được chứng minh | Không phê duyệt/giải ngân đợt 2 |
| LN-08 | DRQ-801 có IDEM-DRQ-801 | Lưu khóa chống trùng và nội dung yêu cầu |
| LN-09 | DRQ-801 timeout sau khi LD-801 đã tạo | Tra cứu và trả trạng thái LD-801 gốc |
| LN-10 | Retry cùng DRQ-801/IDEM-DRQ-801 | Không tạo LD, LST, journal hoặc payment instruction thứ hai |
| LN-11 | DRQ-802 có Idempotency Key riêng và hóa đơn riêng | Nhận diện là đợt giải ngân độc lập |
| LN-12 | Hai đợt cùng khoản vay và cùng nhà cung cấp nhưng có hai hóa đơn | Giữ hai Drawdown ID riêng |
| LN-13 | Người lập tự phê duyệt yêu cầu rút vốn | Chặn theo maker-checker |
| LN-14 | Người duyệt không đủ quyền tại ngày phê duyệt | Không coi phê duyệt hợp lệ |
| LN-15 | Tài khoản nhà cung cấp thay đổi sau phê duyệt | Yêu cầu kiểm tra/phê duyệt lại theo chính sách |
| LN-16 | LD-801 ghi nhận 400 triệu | Loan subledger tăng đúng 400 triệu |
| LN-17 | LD-802 ghi nhận 300 triệu | Loan subledger tăng đúng 300 triệu |
| LN-18 | Retry DRQ-801 | Dư nợ không tăng thêm |
| LN-19 | Hai đợt hợp lệ đã ghi nhận | Tổng dư nợ gốc là 700 triệu |
| LN-20 | Hạn mức 1,2 tỷ, giải ngân 700 triệu | Hạn mức còn lại 500 triệu |
| LN-21 | J-801 | Nợ cho vay/Có clearing 400 triệu, journal cân |
| LN-22 | J-802 | Nợ cho vay/Có clearing 300 triệu, journal cân |
| LN-23 | Loan subledger tăng 700 triệu nhưng GL tăng 400 triệu | Phát hiện thiếu journal 300 triệu, không tăng subledger lần hai |
| LN-24 | Clearing trước settlement | Có số dư phải trả 700 triệu theo hai payment instruction |
| LN-25 | SET-801 và SET-802 hoàn tất | Clearing giảm đúng 700 triệu, nostro phản ánh tiền đi |
| LN-26 | Settlement đã hoàn tất | Không ghi tăng dư nợ lần thứ hai |
| LN-27 | PI-801 gửi đến tài khoản khác với APR-801 | Chặn/tra soát, không coi là giải ngân đúng người thụ hưởng |
| LN-28 | BCR-801 xác nhận nhận 400 triệu | Liên kết đúng PI-801 và nhà cung cấp đợt 1 |
| LN-29 | BCR-802 xác nhận nhận 300 triệu | Liên kết đúng PI-802 và nhà cung cấp đợt 2 |
| LN-30 | Có settlement nhưng thiếu xác nhận người nhận | Nêu giới hạn bằng chứng; tiếp tục tra soát |
| LN-31 | LD-801 value date 01/10, LD-802 value date 03/10 | Lãi bắt đầu theo ngày giá trị từng đợt |
| LN-32 | Lãi 9,5% Actual/365 đến 11/10 | Tính 10 ngày cho 400 triệu và 8 ngày cho 300 triệu |
| LN-33 | Retry DRQ-801 | Không tính lãi cho dư nợ giả định thêm 400 triệu |
| LN-34 | Value date LD-802 đổi hợp lệ sang 05/10 | Tính lại lãi 6 ngày đến 11/10; giữ lịch sử ngày cũ/mới |
| LN-35 | Ngày phê duyệt 25/09 nhưng giải ngân 01/10 | Không tính lãi từ ngày phê duyệt hạn mức |
| LN-36 | Phí giải ngân phát sinh | Theo dõi riêng, không tự cộng vào dư nợ gốc |
| LN-37 | Payment rail pending sau khi dư nợ đã ghi nhận | Không tạo drawdown mới; giữ clearing và tra soát PI gốc |
| LN-38 | Bị từ chối trước khi tạo drawdown | Không tăng dư nợ; giải phóng hold nếu có |
| LN-39 | Bị từ chối sau khi đã ghi nhận dư nợ nhưng chưa chuyển tiền | Xử lý đảo/điều chỉnh dư nợ và clearing theo căn cứ |
| LN-40 | Recall được gửi nhưng tiền chưa về | Không tự giảm dư nợ hoặc coi khoản vay đã được hoàn |
| LN-41 | Tiền trả lại sau settlement | Có bằng chứng tiền về và bút toán xử lý dư nợ/clearing |
| LN-42 | Retry tạo hai Loan Drawdown ID cho cùng yêu cầu | Điều tra duplicate; chỉ đảo phần trùng sau khi kiểm tra tiền thực chuyển |
| LN-43 | Hai đợt giải ngân độc lập cùng số tiền | Không gộp hoặc đảo nếu có hai chỉ thị và hóa đơn hợp lệ |
| LN-44 | Journal đảo dư nợ trùng | Tham chiếu đúng journal gốc, số tiền và tài khoản đối ứng |
| LN-45 | Tiền đã chuyển hai lần do duplicate | Tra soát/thu hồi khoản chuyển thừa; không chỉ đảo clearing giả định |
| LN-46 | Batch 100 yêu cầu có 70 success, 10 rejected, 8 pending, 5 unknown, 4 retry duplicate, 3 thiếu chứng từ | Phân loại đủ 100 dòng; không chạy lại như yêu cầu mới |
| LN-47 | Chạy lại batch có 70 drawdown đã post | Không tăng dư nợ hoặc tạo journal/payment lần hai |
| LN-48 | Đối chiếu cuối ngày | Loan subledger, GL, clearing, nostro và xác nhận nhà cung cấp khớp hoặc có ngoại lệ |
| LN-49 | Hồ sơ đóng một đợt giải ngân | Có điều kiện, phê duyệt, dư nợ, journal, payment và bằng chứng người nhận |
| LN-50 | Tải cao và nhiều retry | Theo dõi p95/p99, tuổi tồn, tỷ lệ duplicate và tính đúng của dư nợ/hạn mức/lãi |

### Những lỗi nghiệp vụ cần tránh

- Coi phê duyệt hạn mức là giải ngân.
- Coi đủ hợp đồng là đủ điều kiện rút vốn cho mọi đợt.
- Bỏ qua chứng từ vốn tự có hoặc hóa đơn.
- Tính retry thành một đợt giải ngân mới.
- Gộp hai đợt độc lập vì cùng khoản vay hoặc cùng số tiền.
- Ghi tăng dư nợ khi mới tạo hold hoặc yêu cầu nháp.
- Ghi tăng dư nợ lần hai khi payment settlement hoàn tất.
- Đối chiếu loan subledger với GL mà bỏ qua tài khoản clearing.
- Coi settlement là bằng chứng chắc chắn nhà cung cấp đã ghi Có nếu thiếu xác nhận.
- Tính lãi từ ngày phê duyệt hạn mức thay vì ngày giá trị giải ngân.
- Cộng phí vào dư nợ gốc khi hợp đồng không quy định.
- Giảm dư nợ ngay khi gửi recall nhưng tiền chưa về.
- Đảo dư nợ mà không xác định tiền đã chuyển một hay hai lần.
- Bỏ qua ảnh hưởng ngày giá trị đến lãi và lịch trả nợ.
- Đóng hồ sơ khi còn chênh lệch loan subledger, GL, clearing hoặc người thụ hưởng.

Hồ sơ giải ngân chỉ hoàn chỉnh khi từng đợt rút vốn có điều kiện và phê duyệt riêng, dư nợ được ghi nhận đúng một lần, journal GL khớp loan subledger, tiền được truy vết đến đúng nhà cung cấp, hạn mức còn lại và lãi được tính theo ngày giá trị. Retry cùng yêu cầu không tạo dư nợ lần hai; hai đợt giải ngân hợp lệ độc lập phải được giữ riêng và có bằng chứng riêng.
