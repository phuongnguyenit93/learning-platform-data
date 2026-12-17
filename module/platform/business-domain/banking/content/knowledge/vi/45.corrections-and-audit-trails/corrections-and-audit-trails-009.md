# Chứng minh ai quyết định và tiền đã đi đâu trong một vụ việc

Khi khách hàng khiếu nại một khoản tiền bị trừ, một giao dịch bị gửi hai lần hoặc người nhận nói chưa nhận được tiền, ngân hàng phải dựng lại được toàn bộ vụ việc bằng bằng chứng có thể kiểm tra. Hồ sơ cần trả lời hai câu hỏi song song: **ai đã đưa ra quyết định nào, dựa trên quyền và thông tin gì; và mỗi biến động tiền đã được ghi nhận, chuyển qua tài khoản trung gian, quyết toán hoặc hoàn trả ra sao?**

Hai câu hỏi này có liên hệ nhưng không thể thay thế nhau. Nhật ký cho thấy một nhân viên đã bấm phê duyệt không chứng minh tiền đã được thanh toán. Một dòng ghi Nợ trên sổ phụ không chứng minh ngân hàng nhận đã ghi Có cho người thụ hưởng. Một thông điệp thanh toán thành công cũng không tự chứng minh người nhận cuối cùng đã sử dụng được tiền. Muốn kết luận, phải nối hồ sơ quyết định với sổ phụ, journal GL, lệnh thanh toán, clearing/nostro và xác nhận từ bên nhận theo đúng trạng thái thực tế.

Bài tập trung vào truy vết trong nghiệp vụ ngân hàng: chuyển tiền, ghi sổ, thu/chi, giải ngân, hoàn trả và điều chỉnh. Ví dụ số tiền và tên tài khoản là giả định; tài khoản GL, thời hạn lưu hồ sơ, cấp phê duyệt và cách công bố thông tin phải theo chính sách và quy định có hiệu lực tại ngân hàng.

## 1. Mục tiêu của hồ sơ vụ việc

Một hồ sơ vụ việc (case file) phải giúp người kiểm tra độc lập tái dựng được:

- Khách hàng đã yêu cầu giao dịch gì, qua kênh nào và vào thời điểm nào.
- Ai tạo lệnh, ai xác thực, ai kiểm tra, ai phê duyệt và ai cho phép thực hiện.
- Những người đó có quyền gì trên tài khoản, loại giao dịch và hạn mức tại thời điểm quyết định.
- Nội dung nào đã được xem và phê duyệt; có thay đổi nào sau đó không.
- Tài khoản khách hàng bị ghi Nợ/Có bao nhiêu, vào ngày nào và theo journal nào.
- Tiền được ghi vào clearing, nostro, tài khoản nhận hoặc suspense nào.
- Bên thanh toán đã chấp nhận, quyết toán, từ chối hay trả lại lệnh.
- Có bằng chứng cho thấy ngân hàng nhận đã ghi Có người thụ hưởng cuối cùng hay không.
- Nếu có sai sót, ai quyết định sửa, bút toán nào được tạo và số dư sau xử lý ra sao.
- Vụ việc đã được đối soát và đóng bởi ai, trên cơ sở bằng chứng nào.

Hồ sơ không chỉ là tập ảnh chụp màn hình. Nó là tập hợp các chứng từ nguồn, sự kiện có dấu thời gian, mã tham chiếu liên kết, bút toán và kết quả đối chiếu. Người đọc phải có thể lần từ kết luận ngược về giao dịch gốc và bằng chứng ban đầu.

## 2. Hai chuỗi bằng chứng phải nối được với nhau

Trong một vụ việc có hai chuỗi chính:

| Chuỗi | Câu hỏi cần trả lời | Bằng chứng trọng tâm |
|---|---|---|
| Decision trail – chuỗi quyết định | Ai yêu cầu, xác thực, kiểm tra, phê duyệt, từ chối, sửa hoặc cho phép ngoại lệ? | Chỉ thị khách hàng, hồ sơ mandate, quyền người dùng, nhật ký phê duyệt, lý do và phiên bản nội dung |
| Money trail – chuỗi dòng tiền | Tiền bị giữ, ghi Nợ/Có, chuyển vào clearing, quyết toán, ghi Có người nhận hoặc hoàn trả thế nào? | Sổ phụ, journal GL, hold, payment reference, clearing, nostro, sao kê và bút toán hoàn/đảo |

Hai chuỗi cần chung các khóa liên kết như Case ID, Transaction ID, Journal ID, Payment Instruction ID và Discrepancy ID. Một quyết định có thể áp dụng cho một giao dịch hoặc một lô; một giao dịch có thể có nhiều journal (gốc, phí, settlement, hoàn). Phải giữ quan hệ một-nhiều này thay vì ép tất cả thành một mã duy nhất.

### Ví dụ

Một giao dịch chuyển tiền có thể có:

1. Yêu cầu khách hàng được tạo tại ứng dụng.
2. Xác thực khách hàng và kiểm tra hạn mức.
3. Một hoặc nhiều người phê duyệt theo mandate.
4. Giao dịch được ghi Nợ trên sổ phụ.
5. Journal GL ghi Nợ tiền gửi khách hàng/Có phải trả clearing.
6. Lệnh thanh toán được gửi và có mã tham chiếu.
7. Clearing được tất toán qua tài khoản nostro.
8. Ngân hàng nhận phản hồi đã nhận/ghi Có hoặc trả lại tiền.

Nếu bước 7 hoàn tất nhưng bước 8 chưa có bằng chứng, hồ sơ có thể chứng minh tiền đã được quyết toán giữa các ngân hàng, nhưng chưa đủ căn cứ kết luận người thụ hưởng cuối cùng đã được ghi Có.

## 3. Mã hồ sơ và mã tham chiếu xuyên hệ thống

Một vụ việc cần mã hồ sơ riêng, không thay thế mã giao dịch gốc. Các mã thường gặp:

| Mã | Vai trò |
|---|---|
| Case ID | Nhận diện vụ việc khiếu nại/tra soát/điều tra |
| Channel Request ID | Nhận diện yêu cầu từ quầy, ứng dụng, API hoặc file |
| Transaction ID | Nhận diện giao dịch nghiệp vụ trong core banking |
| Approval ID | Nhận diện quyết định phê duyệt hoặc từ chối |
| Journal ID | Nhận diện bộ bút toán sổ phụ/GL |
| Payment Instruction ID | Nhận diện lệnh thanh toán gửi ra hoặc nhận vào |
| Clearing/Settlement Reference | Nối với thông điệp và kết quả quyết toán |
| Statement Reference | Nối với dòng trên sao kê nostro hoặc sao kê đối tác |
| Reversal/Refund ID | Nhận diện bút toán đảo hoặc giao dịch hoàn |
| Evidence ID | Nhận diện chứng từ, bản ghi hoặc tệp bằng chứng |

Mỗi mã phải có nguồn phát hành và phạm vi duy nhất. Không ghép giao dịch chỉ bằng số tiền, ngày và tài khoản vì hai lệnh hợp lệ có thể giống nhau. Không tự thay Transaction ID hoặc Journal ID gốc khi sửa hồ sơ; tạo mã sự kiện/bút toán mới và liên kết đến mã cũ.

### Bảng liên kết trong hồ sơ

| Case ID | Transaction ID | Journal ID | Payment Reference | Vai trò trong vụ việc |
|---|---|---|---|---|
| CASE-001 | TX-810 | J-810 | PAY-810 | Giao dịch khách hàng bị khiếu nại |
| CASE-001 | TX-810 | J-810-FEE | Không có | Journal thu phí |
| CASE-001 | TX-810 | J-810-SET | SET-810 | Journal quyết toán clearing |
| CASE-001 | TX-810 | J-810-RET | RET-810 | Journal hoàn trả nếu có |

Các mã trong bảng chỉ là ví dụ. Bảng thật phải lấy trực tiếp từ các hệ thống nguồn và không tạo mã giả để lấp khoảng trống.

## 4. Dựng dòng thời gian của vụ việc

Dòng thời gian phải phân biệt thời điểm sự kiện xảy ra, thời điểm hệ thống nhận được và thời điểm người điều tra thu thập bằng chứng. Không dùng ngày sao kê để thay thế mọi timestamp.

| Mốc | Nội dung cần ghi |
|---|---|
| Khởi tạo | Khách hàng hoặc nhân viên tạo yêu cầu |
| Tiếp nhận | Hệ thống/quầy nhận được yêu cầu hợp lệ |
| Xác thực | Khách hàng/người dùng hoàn tất phương thức xác thực |
| Kiểm tra | Hệ thống hoặc nhân viên kiểm tra tài khoản, hạn mức, chứng từ |
| Phê duyệt | Người có thẩm quyền chấp thuận hoặc từ chối phiên bản giao dịch |
| Giữ chỗ | Hold được tạo hoặc thay đổi số dư khả dụng |
| Ghi sổ | Sổ phụ và GL ghi nhận bút toán |
| Gửi thanh toán | Lệnh được gửi đến hệ thống thanh toán/đối tác |
| Chấp nhận/định tuyến | Lệnh được hệ thống thanh toán chấp nhận hoặc chuyển tiếp |
| Quyết toán | Nghĩa vụ tiền giữa các bên được hoàn tất |
| Ghi Có người nhận | Ngân hàng nhận xác nhận ghi Có tài khoản người thụ hưởng nếu có |
| Trả lại/hoàn | Tiền được trả về hoặc giao dịch được đảo theo căn cứ |
| Điều tra/điều chỉnh | Hồ sơ được mở, xác minh và tạo bút toán điều chỉnh |
| Đóng vụ việc | Người có thẩm quyền xác nhận kết luận và bằng chứng đầy đủ |

Mỗi mốc nên lưu timestamp có múi giờ/offset, nguồn thời gian, actor/system, Event ID và mã tham chiếu. Nếu đối tác gửi thông điệp trễ, lưu cả thời điểm sự kiện theo thông điệp và thời điểm ngân hàng nhận. Không sửa timestamp gốc để làm cho chuỗi thời gian trông liên tục.

## 5. Chứng minh ai đã quyết định

Một quyết định chỉ có thể gắn với cá nhân khi có bằng chứng nhận diện người đó và hành động cụ thể. Nhật ký ghi “user 123” hoặc “branch operator” chưa đủ nếu không có ánh xạ người dùng và vai trò còn hiệu lực.

Với từng hành động, hồ sơ cần thể hiện:

- Danh tính người thực hiện hoặc định danh hệ thống tự động.
- Vai trò/chức danh và đơn vị tại thời điểm hành động.
- Kênh và phiên đăng nhập/phiên giao dịch liên quan.
- Phương thức xác thực đã dùng và kết quả xác thực.
- Hành động: tạo, sửa, xác nhận, duyệt, từ chối, giải phóng hold, post, gửi thanh toán, đảo hoặc đóng.
- Đối tượng và phiên bản nội dung được tác động.
- Thời điểm, địa chỉ/kênh thiết bị nếu chính sách cho phép ghi nhận.
- Lý do, mã ngoại lệ và tài liệu làm căn cứ.
- Kết quả hệ thống: thành công, từ chối, lỗi hoặc timeout.

Không suy ra người thực hiện chỉ từ tên hiển thị trên màn hình. Không lưu OTP, mật khẩu, khóa bí mật hoặc dữ liệu xác thực nhạy cảm vào hồ sơ điều tra; chỉ lưu phương thức, kết quả, mã sự kiện và tham chiếu an toàn theo chính sách.

### Người dùng cá nhân và tài khoản dùng chung

Nếu nhiều nhân viên dùng chung một tài khoản đăng nhập, log chỉ chứng minh tài khoản đó đã thực hiện hành động, không đủ chứng minh cá nhân cụ thể. Hồ sơ phải ghi rõ giới hạn bằng chứng và tìm nguồn xác minh bổ sung theo quy trình. Không gán hành động cho một nhân viên chỉ dựa vào lịch trực hoặc suy đoán.

## 6. Chứng minh thẩm quyền tại thời điểm quyết định

Tên người dùng có trong hệ thống không đồng nghĩa người đó có quyền duyệt giao dịch cụ thể. Cần đối chiếu quyền tại đúng thời điểm:

- Mandate tài khoản và phiên bản có hiệu lực.
- Danh sách người ký/nhóm phê duyệt.
- Hạn mức cá nhân, tổ hợp, tài khoản và kênh.
- Phạm vi tài khoản và loại giao dịch.
- Thời hạn ủy quyền/thay thế.
- Trạng thái khóa/thu hồi quyền.
- Quy tắc maker-checker và tách biệt nhiệm vụ.
- Điều kiện phê duyệt nội bộ ngân hàng nếu có.

Ví dụ doanh nghiệp yêu cầu một người nhóm A và một người nhóm B. Log có hai lần bấm duyệt nhưng cả hai người đều thuộc nhóm A. Không đủ căn cứ nói giao dịch được phê duyệt hợp lệ. Phải lưu mandate, ánh xạ nhóm và kết quả kiểm tra quorum tại thời điểm đó.

Phê duyệt của khách hàng và phê duyệt nội bộ ngân hàng là hai lớp riêng. Quản lý chi nhánh duyệt ngoại lệ phí không thay thế chữ ký khách hàng còn thiếu; hai chữ ký khách hàng cũng không thay thế phê duyệt nội bộ bắt buộc cho một ngoại lệ.

## 7. Chứng minh người duyệt đã xem đúng nội dung

Một chữ ký chỉ có ý nghĩa với nội dung/phiên bản mà người đó được yêu cầu duyệt. Hồ sơ phải nối Approval ID với:

- Transaction ID và phiên bản giao dịch.
- Tài khoản nguồn và người thụ hưởng.
- Số tiền, đồng tiền và phí.
- Ngày thực hiện/ngày giá trị.
- Loại giao dịch và mục đích.
- Chứng từ đính kèm hoặc tham chiếu chứng từ.
- Dữ liệu đã hiển thị cho người duyệt theo kênh.
- Thời điểm và kết quả xác nhận.

Nếu số tiền hoặc tài khoản thụ hưởng thay đổi sau phê duyệt, phải kiểm tra phiên bản mới và yêu cầu duyệt lại theo chính sách. Không dùng log “đã duyệt” của phiên bản cũ để chứng minh người dùng đã chấp thuận nội dung mới.

### Bằng chứng cho hành động xác nhận

Nên lưu mã thử thách/xác nhận, phương thức xác thực, kết quả, thời điểm, nội dung được ký hoặc dấu kiểm soát nội dung. Không lưu bí mật xác thực. Nếu khách hàng xác nhận qua quầy, lưu chứng từ có chữ ký và thông tin kiểm tra chữ ký theo quy trình.

## 8. Hồ sơ nguồn và độ tin cậy của bằng chứng

Mỗi kết luận phải dựa trên bằng chứng phù hợp với câu hỏi cần trả lời. Không có một loại bằng chứng duy nhất chứng minh được toàn bộ vụ việc.

| Câu hỏi | Bằng chứng phù hợp |
|---|---|
| Khách hàng có ra lệnh không? | Chỉ thị điện tử đã xác thực, phiếu giao dịch, chứng từ có chữ ký |
| Người lập/duyệt là ai? | Nhật ký định danh cá nhân, approval event, mandate, phiên đăng nhập |
| Nội dung nào được duyệt? | Snapshot/phiên bản giao dịch, dữ liệu xác nhận và Approval ID |
| Tài khoản khách hàng đã bị ghi Nợ chưa? | Sổ phụ và Journal ID đã post |
| GL đã ghi nhận gì? | Chi tiết journal, tài khoản Nợ/Có, posting date |
| Lệnh đã gửi ra chưa? | Payment instruction, mã tham chiếu và thông điệp gửi |
| Clearing đã quyết toán chưa? | Settlement message, clearing report, sao kê nostro |
| Người nhận cuối cùng đã được ghi Có chưa? | Xác nhận ghi Có từ ngân hàng nhận hoặc bằng chứng tài khoản nhận được phép thu thập |
| Tiền đã hoàn về chưa? | Thông điệp trả lại, sao kê nostro, journal hoàn và sổ phụ người gửi |
| Ai đã điều chỉnh? | Hồ sơ điều chỉnh, maker-checker, journal đảo/bổ sung và audit event |

Ưu tiên chứng từ gốc và bản ghi từ hệ thống chịu trách nhiệm tạo ra sự kiện. Báo cáo tổng hợp và ảnh chụp màn hình có thể hỗ trợ nhưng phải truy ngược được mã nguồn. Nếu hai nguồn mâu thuẫn, ghi nhận mâu thuẫn và xác minh; không tự chọn nguồn thuận tiện.

## 9. Chứng minh tiền đã đi đâu: các chặng tài chính

Với chuyển khoản, dòng tiền cần được truy vết theo các chặng:

1. **Tài khoản nguồn:** số dư trước, hold, ghi Nợ, phí và số dư sau.
2. **Sổ phụ và GL:** journal của tiền gửi khách hàng, clearing, phí và các tài khoản đối ứng.
3. **Lệnh thanh toán:** Payment Instruction ID, ngân hàng nhận, số tiền và trạng thái gửi.
4. **Hệ thống thanh toán/clearing:** chấp nhận, từ chối, đang xử lý, quyết toán hoặc trả lại.
5. **Nostro/tài khoản thanh toán:** dòng tiền ra/vào trên sao kê ngân hàng đại lý.
6. **Ngân hàng nhận:** xác nhận nhận tiền, ghi Có tài khoản thụ hưởng hoặc lý do chưa ghi Có.
7. **Hoàn trả/đảo:** nếu có, xác định tiền quay về đâu và được ghi Có cho khách hàng khi nào.

Không phải mọi mô hình thanh toán đều có đúng cùng số tài khoản trung gian hoặc cùng thứ tự ghi sổ. Nhưng hồ sơ phải chỉ ra tài khoản nào đại diện cho nghĩa vụ ở từng giai đoạn và bằng chứng nào xác nhận chuyển sang giai đoạn tiếp theo.

### Phân biệt trạng thái thanh toán

| Trạng thái | Có thể kết luận gì? | Chưa thể kết luận gì? |
|---|---|---|
| Đã tạo lệnh | Ngân hàng có yêu cầu thanh toán | Chưa chứng minh lệnh đã gửi |
| Đã gửi | Có bằng chứng gửi thông điệp | Chưa chứng minh đối tác chấp nhận |
| Đã chấp nhận/định tuyến | Hệ thống thanh toán đã nhận xử lý | Chưa chắc đã quyết toán |
| Đã quyết toán | Nghĩa vụ giữa các bên đã được quyết toán theo scheme | Chưa chắc tài khoản người hưởng cuối cùng đã ghi Có |
| Ngân hàng nhận xác nhận ghi Có | Có bằng chứng ngân hàng nhận đã ghi Có tài khoản người hưởng | Không nhất thiết chứng minh người nhận đã sử dụng tiền |
| Đã trả lại | Có sự kiện trả tiền về | Phải kiểm tra tiền đã về nostro và đã ghi Có lại khách hàng chưa |

Không dùng nhãn “thành công” nếu không định nghĩa rõ đó là thành công ở chặng nào.

## 10. Nối sổ phụ khách hàng với journal GL

Sổ phụ trả lời tài khoản khách hàng thay đổi bao nhiêu. GL trả lời ngân hàng ghi nhận tài sản, nợ phải trả, thu nhập, chi phí và nghĩa vụ thanh toán như thế nào.

Ví dụ chuyển 12.000.000 VND ra ngân hàng khác, phí 5.000 VND:

**Sổ phụ khách hàng**

| Dòng | Nợ/Có | Số tiền |
|---|---|---:|
| Chuyển tiền | Nợ | 12.000.000 |
| Phí chuyển tiền | Nợ | 5.000 |

**GL khi ghi Nợ khách hàng và tạo nghĩa vụ clearing**

| Tài khoản GL minh họa | Nợ/Có | Số tiền |
|---|---|---:|
| Tiền gửi khách hàng | Nợ | 12.000.000 |
| Phải trả thanh toán liên ngân hàng/clearing | Có | 12.000.000 |
| Tiền gửi khách hàng | Nợ | 5.000 |
| Thu nhập phí/phải thu phí | Có | 5.000 |

**GL khi settlement**

| Tài khoản GL minh họa | Nợ/Có | Số tiền |
|---|---|---:|
| Phải trả thanh toán liên ngân hàng/clearing | Nợ | 12.000.000 |
| Tiền gửi thanh toán tại ngân hàng khác/nostro | Có | 12.000.000 |

Số dư tài khoản khách hàng giảm tổng 12.005.000 VND. Clearing chỉ phản ánh 12.000.000 VND tiền chuyển; phí 5.000 VND được hạch toán riêng. Không lấy tổng ghi Nợ khách hàng làm số tiền phải quyết toán cho người nhận.

## 11. Ví dụ dựng lại một vụ việc chuyển tiền

Giả sử khách hàng có số dư sổ cái 30.000.000 VND và yêu cầu chuyển 12.000.000 VND, phí 5.000 VND. Giao dịch có mã TX-810, Case ID CASE-001.

### Hồ sơ quyết định

| Sự kiện | Bằng chứng cần lưu | Kết luận có thể rút ra |
|---|---|---|
| Khách hàng tạo lệnh | Request ID, timestamp, kênh, nội dung lệnh | Có yêu cầu chuyển 12 triệu |
| Khách hàng xác thực | Authentication event và kết quả | Yêu cầu qua được bước xác thực |
| Kiểm tra mandate/hạn mức | Phiên bản quyền, hạn mức và kết quả kiểm tra | Người lập/người duyệt đủ quyền theo quy tắc |
| Phê duyệt | Approval ID, actor, vai trò, phiên bản TX-810 | Nội dung cụ thể đã được duyệt |
| Cho phép thực hiện | Event chuyển trạng thái và kết quả kiểm tra số dư | Giao dịch đủ điều kiện chuyển sang thực hiện |

### Hồ sơ dòng tiền

| Chặng | Bằng chứng | Tác động/tình trạng |
|---|---|---|
| Hold (nếu sản phẩm áp dụng) | Hold ID và số tiền | Giảm khả dụng, chưa nhất thiết giảm sổ cái |
| Ghi Nợ sổ phụ | TX-810 và entry đã post | Tài khoản khách hàng giảm 12.005.000 |
| GL gốc/phí | J-810 và J-810-FEE | Ghi Nợ tiền gửi, Có clearing và Có phí |
| Gửi thanh toán | PAY-810 | Lệnh 12.000.000 được gửi |
| Settlement | SET-810 và sao kê nostro | Clearing giảm, nostro phản ánh tiền đi |
| Ghi Có người nhận | Xác nhận ngân hàng nhận nếu có | Xác nhận chặng ghi Có cuối cùng |

Số dư sổ cái sau ghi Nợ:

30.000.000 - 12.000.000 - 5.000 = 17.995.000 VND.

Nếu có hold 12.005.000 trước khi ghi sổ, số dư khả dụng giảm trước; khi ghi Nợ, hold phải được giải phóng đúng một lần để không trừ hai lần. Nếu chưa có xác nhận ghi Có người thụ hưởng, kết luận hồ sơ phải nói rõ tiền đã quyết toán giữa các ngân hàng nhưng chặng ghi Có cuối cùng chưa được chứng minh.

## 12. Chứng minh tiền đến người thụ hưởng cuối cùng

Đây thường là câu hỏi khó nhất trong tra soát. Ngân hàng gửi có thể chứng minh đã ghi Nợ tài khoản khách hàng, đã gửi lệnh và đã quyết toán qua hệ thống thanh toán. Nhưng để chứng minh tài khoản người nhận đã được ghi Có, cần bằng chứng từ ngân hàng nhận hoặc nguồn thông tin hợp lệ khác.

Các trạng thái cần tách:

- Ngân hàng nhận đã nhận thông điệp.
- Ngân hàng nhận đã chấp nhận lệnh.
- Ngân hàng nhận đã nhận tiền settlement.
- Ngân hàng nhận đã xác định đúng tài khoản người hưởng.
- Ngân hàng nhận đã ghi Có tài khoản người hưởng.
- Người thụ hưởng xác nhận đã nhận/đã sử dụng tiền.

Không đồng nhất các trạng thái trên. Nếu ngân hàng gửi không có quyền truy cập sổ phụ người nhận, phải ghi rõ giới hạn bằng chứng và yêu cầu ngân hàng nhận xác minh. Không khẳng định người hưởng đã nhận tiền chỉ dựa trên trạng thái “settled” nếu scheme không định nghĩa settled là đã ghi Có tài khoản người hưởng.

## 13. Chứng minh ai đã thay đổi dữ liệu và vì sao

Mọi thay đổi sau khi giao dịch được tạo phải để lại dấu vết:

- Trường dữ liệu thay đổi.
- Giá trị trước và sau.
- Người/tiến trình thực hiện.
- Thời điểm và kênh.
- Lý do và mã yêu cầu điều chỉnh.
- Người phê duyệt nếu thay đổi cần phê duyệt.
- Phiên bản giao dịch trước/sau.
- Ảnh hưởng đến chữ ký, hạn mức, hold, sổ phụ và GL.

Thay đổi số tiền, tài khoản thụ hưởng, đồng tiền, ngày giá trị hoặc phí có thể làm mất hiệu lực phê duyệt cũ theo chính sách. Phải chứng minh giao dịch được duyệt đúng phiên bản được thực hiện.

Không sửa đè bản ghi gốc để thay thế giá trị sai. Lưu sự kiện sửa đổi mới, liên kết với phiên bản trước và giữ người chịu trách nhiệm.

## 14. Retry cùng yêu cầu và hai giao dịch hợp lệ độc lập

Đây là điểm bắt buộc khi điều tra trường hợp tài khoản bị ghi Nợ nhiều lần.

| Tình huống | Bằng chứng nhận diện | Kết quả đúng |
|---|---|---|
| Retry cùng yêu cầu | Cùng idempotency key/Request ID, cùng nội dung và cùng giao dịch gốc | Trả trạng thái giao dịch gốc; chỉ một tác động tài chính |
| Cùng mã nhưng payload thay đổi | Cùng mã yêu cầu nhưng số tiền/tài khoản/ngày khác | Báo xung đột; không ghi đè |
| Hai yêu cầu độc lập | Hai chỉ thị, hai Request ID/Transaction ID và xác nhận riêng | Hai giao dịch riêng nếu đều đủ điều kiện |
| Một giao dịch và journal điều chỉnh | Journal khác nhưng có adjustment reference | Ghi nhận là điều chỉnh của giao dịch gốc |
| Một giao dịch và giao dịch hoàn | Refund/return ID riêng liên kết giao dịch gốc | Ghi nhận dòng hoàn riêng theo tiền thực nhận |

### Ví dụ retry

Khách hàng gửi TX-810 chuyển 12.000.000 VND. Core banking đã ghi Nợ và tạo J-810, nhưng phản hồi về ứng dụng bị timeout. Ứng dụng gửi lại cùng Request ID.

Hồ sơ đúng phải cho thấy:

- Lần gửi lại tham chiếu TX-810 gốc.
- J-810 chỉ được ghi một lần.
- Không tạo thêm hold hoặc ghi Nợ lần hai.
- Không tạo payment instruction thứ hai cho cùng yêu cầu.
- Kết quả trả về cho ứng dụng là trạng thái hiện tại của TX-810.

### Ví dụ hai giao dịch độc lập

Khách hàng tạo TX-810 và TX-811, mỗi lệnh chuyển 12.000.000 VND cho cùng một người nhận nhưng thanh toán hai hóa đơn riêng. Hai chỉ thị và xác nhận độc lập. Hai giao dịch có thể cùng ghi Nợ tài khoản nguồn; tổng tác động là 24.000.000 VND cộng phí theo biểu phí. Không đảo TX-811 chỉ vì TX-810 có cùng số tiền và người nhận.

Không kết luận hai lệnh độc lập chỉ dựa trên hai Transaction ID khác nhau nếu chưa kiểm tra chỉ thị khách hàng và liên kết retry. Cũng không kết luận retry chỉ vì hai lệnh có cùng số tiền, tài khoản và người nhận.

## 15. Phân biệt hủy, đảo, thu hồi lệnh và hoàn tiền

Các thao tác này xảy ra ở những chặng khác nhau:

| Thao tác | Thời điểm thường áp dụng | Ý nghĩa |
|---|---|---|
| Hủy trước khi ghi sổ/gửi đi | Giao dịch chưa tạo tác động tiền cuối cùng | Dừng lệnh và giải phóng hold nếu có |
| Đảo journal | Journal đã post sai hoặc cần triệt tiêu theo căn cứ | Tạo bút toán ngược, liên kết journal gốc |
| Thu hồi lệnh (recall) | Lệnh đã gửi sang hệ thống/đối tác | Yêu cầu dừng hoặc trả tiền; không bảo đảm thành công |
| Trả lại (return) | Đối tác/ngân hàng nhận trả lệnh hoặc tiền | Có thông điệp trả lại và dòng tiền quay về |
| Hoàn tiền (refund) | Tiền được trả lại khách hàng theo nghiệp vụ | Tạo giao dịch/bút toán hoàn riêng |

Nếu lệnh chưa settlement và tiền còn ở clearing, có thể đảo theo quy trình để ghi Có lại khách hàng. Nếu tiền đã settlement, ngân hàng gửi không thể chỉ ghi Có lại khách hàng và coi như tiền đã quay về; phải có kết quả recall/return hoặc căn cứ ngân hàng chịu trách nhiệm. Không xóa journal gốc.

### Ví dụ tiền được trả lại sau settlement

Giao dịch gốc đã ghi Nợ khách hàng 12.000.000 VND và settlement qua nostro. Sau đó ngân hàng nhận trả 12.000.000 VND về:

| Sự kiện | Tài khoản GL minh họa | Nợ/Có | Số tiền |
|---|---|---|---:|
| Tiền trả về nostro | Nostro | Nợ | 12.000.000 |
| Ghi nhận khoản phải trả/tiền hoàn chờ phân bổ | Return clearing/payable | Có | 12.000.000 |
| Hoàn cho khách hàng | Return clearing/payable | Nợ | 12.000.000 |
| Ghi Có tài khoản khách hàng | Tiền gửi khách hàng | Có | 12.000.000 |

Tài khoản cụ thể tùy mô hình. Phí gốc có được hoàn hay không phải theo biểu phí và nguyên nhân trả lại; không tự động hoàn phí khi tiền gốc quay về.

## 16. Nhật ký kiểm toán phải giữ được lịch sử

Audit trail phải là chuỗi sự kiện có thể kiểm tra, không phải bản tóm tắt có thể sửa tùy ý. Với mỗi sự kiện, nên có:

- Event ID duy nhất.
- Case/Transaction/Journal ID liên quan.
- Actor ID hoặc System ID.
- Vai trò và đơn vị.
- Hành động và đối tượng bị tác động.
- Timestamp và múi giờ/nguồn thời gian.
- Giá trị trước/sau nếu có thay đổi.
- Phiên bản giao dịch/chính sách/mandate.
- Lý do, mã ngoại lệ và Evidence ID.
- Kết quả xử lý và lỗi nếu có.
- Liên kết đến sự kiện trước/sau.

Nhật ký phải chống sửa/xóa trái phép theo cơ chế kiểm soát của ngân hàng. Nếu phát hiện lỗi trong log hoặc dữ liệu nghiệp vụ, tạo sự kiện bổ sung/điều chỉnh; không xóa dấu vết cũ. Quyền quản trị hệ thống cũng phải được ghi nhận, bao gồm thao tác thay đổi quyền, cấu hình, mapping hoặc thời gian hệ thống.

### Audit log không tự chứng minh sự thật bên ngoài

Log có thể chứng minh hệ thống đã nhận một thông điệp hoặc một người dùng đã bấm nút. Nó không tự chứng minh khách hàng thực sự là người thao tác nếu xác thực bị xâm phạm; cũng không chứng minh tiền đã đến ngân hàng nhận nếu thiếu bằng chứng thanh toán. Phải kết hợp log với bằng chứng định danh, mandate và nguồn bên ngoài phù hợp.

## 17. Bảo toàn bằng chứng và chuỗi bàn giao

Khi thu thập bằng chứng, cần biết bản ghi/tệp đến từ đâu, ai lấy, lấy lúc nào, có bị thay đổi không và ai đã được quyền truy cập.

Hồ sơ bằng chứng nên ghi:

- Evidence ID và loại bằng chứng.
- Hệ thống/chủ thể phát hành.
- Đường dẫn hoặc vị trí lưu trong kho được phép.
- Thời điểm trích xuất và người trích xuất.
- Phiên bản, định dạng, số trang/dòng hoặc phạm vi dữ liệu.
- Dấu kiểm tra toàn vẹn (hash/checksum) nếu quy trình áp dụng.
- Lịch sử chuyển giao, truy cập và sao chép.
- Bản gốc/bản sao và quy tắc lưu trữ.

Không chỉnh sửa file nguồn để che dữ liệu không liên quan. Tạo bản trích xuất được phép, giới hạn phạm vi dữ liệu và ghi nhận thao tác che thông tin. Nếu bằng chứng do đối tác cung cấp, lưu thông tin nguồn, người gửi, thời điểm nhận và kênh xác thực.

## 18. Chứng minh quyết định sửa sai

Một bút toán điều chỉnh phải trả lời được:

- Sai lệch gốc là gì và được phát hiện bởi ai?
- Bằng chứng nào chứng minh số liệu đúng cần đạt?
- Tại sao chọn bổ sung, điều chỉnh, đảo, hoàn hoặc chỉ cập nhật trạng thái?
- Tài khoản Nợ/Có nào bị tác động và tại sao?
- Số tiền, đồng tiền, ngày hạch toán và ngày giá trị là gì?
- Ai lập, ai kiểm tra, ai phê duyệt và ai post?
- Journal điều chỉnh liên kết với giao dịch gốc ra sao?
- Số dư trước/sau và clearing/suspense thay đổi thế nào?
- Có cần tính lại lãi, phí, DPD hoặc hạn mức không?
- Kết quả đối soát độc lập sau post là gì?

### Ví dụ thiếu journal settlement

Sổ phụ khách hàng đã ghi Nợ 8.000.000 VND. GL đã ghi Nợ tiền gửi/Có phải trả clearing. Sao kê nostro cho thấy tiền đã đi nhưng GL chưa có journal settlement.

Nếu xác minh đúng payment reference, journal bổ sung minh họa:

| Tài khoản GL | Nợ/Có | Số tiền |
|---|---|---:|
| Phải trả thanh toán liên ngân hàng/clearing | Nợ | 8.000.000 |
| Nostro | Có | 8.000.000 |

Không ghi Nợ tài khoản khách hàng thêm lần nữa. Hồ sơ điều chỉnh phải đính kèm sao kê nostro, payment reference, journal gốc, journal bổ sung và kết quả clearing sau xử lý.

## 19. Đối chiếu số dư trước và sau vụ việc

Một kết luận tài chính phải định lượng được tác động. Với tài khoản tiền gửi:

Số dư cuối = Số dư đầu + Tổng ghi Có khách hàng - Tổng ghi Nợ khách hàng.

Số dư khả dụng = Số dư sổ phụ đã ghi sổ - Hold - Phong tỏa/hạn chế + Hạn mức được phép sử dụng (nếu có).

Với GL, tính số dư theo bản chất tài khoản: tài sản thường có số dư Nợ; tiền gửi khách hàng thường là nợ phải trả có số dư Có. Không dùng chiều Nợ/Có theo góc nhìn khách hàng để tính mọi tài khoản GL.

### Bảng đối chiếu mẫu

Giả sử số dư đầu 30.000.000 VND, chuyển 12.000.000 VND, phí 5.000 VND:

| Thành phần | Trước | Biến động | Sau |
|---|---:|---:|---:|
| Sổ phụ tiền gửi khách hàng | 30.000.000 | Nợ 12.005.000 | 17.995.000 |
| GL tiền gửi khách hàng | Số dư Có tương ứng | Nợ 12.005.000 | Giảm đúng 12.005.000 |
| GL clearing | 0 | Có 12.000.000 khi ghi Nợ | Có 12.000.000 chờ settlement |
| GL thu nhập phí | Theo số dư đầu | Có 5.000 | Tăng 5.000 |
| Nostro | Theo sao kê đầu | Chưa đổi trước settlement | Giảm 12.000.000 khi tiền đi |

Nếu tiền đã settlement, clearing được ghi Nợ và nostro ghi Có. Nếu tiền bị trả lại, phải có dòng tiền về và journal hoàn riêng. Không kết luận tiền quay lại chỉ vì trạng thái lệnh chuyển sang “returned” nếu sao kê và bút toán chưa xác nhận.

## 20. Khi nào hồ sơ được coi là đủ bằng chứng?

Hồ sơ cần đủ bằng chứng cho từng kết luận, không chỉ đủ số lượng tệp. Ví dụ:

| Kết luận | Tối thiểu cần chứng minh |
|---|---|
| Khách hàng đã yêu cầu | Chỉ thị nguồn, định danh/xác thực và mã giao dịch |
| Người có thẩm quyền đã duyệt | Mandate/quyền tại thời điểm, danh tính, phiên bản và Approval ID |
| Tài khoản đã bị ghi Nợ | Sổ phụ entry đã post và Journal ID |
| Ngân hàng đã ghi nhận nghĩa vụ thanh toán | GL clearing và Payment Instruction ID |
| Tiền đã settlement | Thông điệp settlement và/hoặc sao kê tài khoản thanh toán |
| Người thụ hưởng đã được ghi Có | Xác nhận ngân hàng nhận hoặc bằng chứng hợp lệ tương đương |
| Tiền đã hoàn về khách hàng | Sao kê/settlement tiền về, journal hoàn và sổ phụ ghi Có |
| Sai sót đã được sửa | Căn cứ, phê duyệt, journal điều chỉnh và đối soát sau xử lý |
| Vụ việc đã đóng | Kết luận, giới hạn bằng chứng, người duyệt đóng và hồ sơ đầy đủ |

Nếu thiếu một bằng chứng thiết yếu, kết luận phải ghi rõ điều gì đã xác minh, điều gì chưa xác minh và cần nguồn nào tiếp theo. Không nâng mức kết luận cao hơn mức bằng chứng cho phép.

## 21. Quyền truy cập và bảo vệ dữ liệu trong hồ sơ

Hồ sơ vụ việc có thể chứa dữ liệu định danh, số tài khoản, thông tin giao dịch, chữ ký, nội dung trao đổi và dữ liệu đối tác. Chỉ người có nhiệm vụ mới được xem phần dữ liệu cần thiết.

Kiểm soát:

- Che số tài khoản/định danh trong bản chia sẻ khi không cần toàn bộ.
- Giới hạn quyền xem, tải xuống, in và chuyển tiếp.
- Ghi log ai truy cập, tải, xuất hoặc chia sẻ bằng chứng.
- Không gửi dữ liệu khách hàng qua kênh cá nhân hoặc nơi lưu trữ không được phép.
- Không đưa mật khẩu, OTP, khóa bí mật hoặc dữ liệu xác thực vào hồ sơ.
- Tách bản đầy đủ phục vụ điều tra với bản rút gọn gửi khách hàng/đối tác.
- Thu hồi quyền khi nhân sự đổi vai trò hoặc không còn phụ trách vụ việc.

Khi khách hàng yêu cầu cung cấp hồ sơ, chỉ cung cấp phần được phép theo quy định và chính sách. Không tiết lộ thông tin tài khoản hoặc dữ liệu của người thụ hưởng/người khác ngoài phạm vi được phép.

## 22. Kết luận vụ việc và giới hạn của kết luận

Kết luận nên tách rõ:

1. **Sự kiện đã xác minh:** ví dụ tài khoản khách hàng đã bị ghi Nợ 12.005.000 VND.
2. **Quyết định đã xác minh:** ví dụ hai người có thẩm quyền đã duyệt đúng phiên bản TX-810.
3. **Dòng tiền đã xác minh:** ví dụ lệnh 12.000.000 VND đã settlement theo sao kê nostro.
4. **Sự kiện chưa xác minh:** ví dụ chưa nhận được bằng chứng ngân hàng nhận đã ghi Có người thụ hưởng.
5. **Sai lệch và xử lý:** ví dụ thiếu journal settlement đã được bổ sung và đối soát.
6. **Tác động còn lại:** ví dụ phí 5.000 VND không được hoàn theo biểu phí.
7. **Hành động tiếp theo:** bên cần xác nhận, thời hạn và người phụ trách.

Không kết luận “không có sai sót” chỉ vì không tìm thấy log lỗi. Có thể dữ liệu thiếu hoặc không được lưu. Nếu không đủ bằng chứng, ghi rõ giới hạn và chuyển cấp xử lý.

## 23. Tiêu chí đóng hồ sơ vụ việc

Trước khi đóng, người kiểm tra độc lập cần xác nhận:

- Chỉ thị khách hàng và nội dung giao dịch đã được nhận diện.
- Danh tính, vai trò và thẩm quyền của người quyết định đã được kiểm tra tại thời điểm hành động.
- Phiên bản giao dịch được duyệt khớp phiên bản được thực hiện.
- Chuỗi thời gian có nguồn và múi giờ rõ ràng.
- Sổ phụ, journal GL, payment reference, clearing/nostro được liên kết.
- Trạng thái settlement và ghi Có người thụ hưởng được diễn giải đúng mức bằng chứng.
- Bút toán điều chỉnh/đảo/hoàn đã post và cân bằng.
- Số dư trước/sau, hold, phí, lãi, hạn mức và DPD đã được kiểm tra nếu liên quan.
- Retry và giao dịch độc lập được phân loại đúng.
- Bằng chứng được bảo toàn, quyền truy cập phù hợp.
- Vấn đề còn mở có người phụ trách và thời hạn.
- Kết luận nêu rõ sự kiện đã xác minh và giới hạn bằng chứng.
- Người có thẩm quyền đã xác nhận đóng hồ sơ.

Một vụ việc chưa thể đóng chỉ vì đã phản hồi khách hàng. Phải có kết quả tài chính và bằng chứng xử lý tương ứng, hoặc một quyết định ngoại lệ hợp lệ nếu chính sách cho phép đóng khi còn một chặng ngoài tầm kiểm soát.

## 24. Tải cao, độ trễ và tính toàn vẹn của audit trail

Trong ngày trả lương, cuối tháng hoặc thời điểm có nhiều giao dịch, một vụ việc có thể phát sinh nhiều sự kiện đồng thời từ ứng dụng, core banking, GL và hệ thống thanh toán. Hồ sơ phải giữ đúng thứ tự và quan hệ giữa các sự kiện.

Yêu cầu nghiệp vụ:

- Mỗi case, transaction, journal, approval và payment instruction có mã riêng.
- Sự kiện ghi nhận người dùng phải gắn định danh cá nhân hoặc nêu rõ giới hạn khi dùng tài khoản hệ thống.
- Timestamp có múi giờ/nguồn và không bị ghi đè.
- Mọi thay đổi dữ liệu có giá trị trước/sau, actor, lý do và phiên bản.
- Phê duyệt gắn với đúng phiên bản nội dung.
- Retry cùng request/idempotency key chỉ tạo một tác động tài chính.
- Hai chỉ thị độc lập phải có hai chuỗi quyết định và hai tác động riêng.
- Hai callback/settlement message đến đồng thời không được tạo hai journal.
- Hold chuyển sang posting hoặc giải phóng đúng một lần.
- Bút toán gốc, điều chỉnh và hoàn phải nối được với nhau.
- Trạng thái “đã gửi”, “đã chấp nhận”, “đã settlement” và “đã ghi Có người nhận” phải phân biệt.
- Log không bị mất hoặc sửa trong quá trình batch/đồng bộ.
- Vụ việc pending phải có tuổi tồn, người phụ trách và hạn tra soát.
- Báo cáo phải có thể truy từ tổng hợp về từng transaction/journal/evidence.

### Ví dụ callback trùng trong tải cao

Một lệnh TX-900 đã ghi Nợ khách hàng và tạo J-900. Hệ thống thanh toán gửi hai callback giống nhau do retry thông điệp. Kết quả đúng là hai callback được lưu/nhận diện nhưng chỉ cập nhật trạng thái của TX-900; không tạo journal settlement hoặc ghi Nợ khách hàng lần thứ hai.

Nếu TX-901 là lệnh độc lập cùng số tiền và người nhận, phải giữ hồ sơ riêng. Không gộp callback của TX-900 và TX-901 theo số tiền.

### Độ trễ và SLA

Theo dõi riêng:

1. Thời gian từ tiếp nhận yêu cầu đến ghi nhận audit event.
2. Thời gian từ phê duyệt đến ghi sổ.
3. Thời gian từ ghi Nợ đến gửi payment instruction.
4. Thời gian từ gửi lệnh đến xác nhận/settlement.
5. Thời gian từ settlement đến xác nhận ngân hàng nhận.
6. Thời gian phát hiện đến phân loại vụ việc.
7. Thời gian thu thập bằng chứng và phê duyệt điều chỉnh.
8. Thời gian đối soát sau điều chỉnh và đóng hồ sơ.

SLA nên đo p95/p99 theo kênh và loại giao dịch; tỷ lệ audit event thiếu actor/version, tỷ lệ journal trùng, tỷ lệ vụ việc thiếu bằng chứng, tuổi tồn clearing/suspense, tỷ lệ điều chỉnh chưa đối soát và số vụ việc pending quá hạn. Không đánh giá đạt chỉ bằng thời gian phản hồi khiếu nại nếu chưa chứng minh được dòng tiền.

## 25. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí dưới đây kiểm tra khả năng chứng minh ai quyết định, giao dịch nào được quyết định và tiền đã đi qua những chặng nào. Mã tài khoản, ngưỡng phê duyệt, thời hạn và loại bằng chứng phải theo chính sách có hiệu lực.

| Mã | Dữ kiện và thao tác | Kết quả cần đạt |
|---|---|---|
| CA-01 | Mở hồ sơ điều tra một giao dịch bị khiếu nại | Có Case ID và liên kết Transaction ID gốc |
| CA-02 | Một giao dịch có nhiều mã ở các hệ thống | Lưu ánh xạ Request, Transaction, Approval, Journal và Payment Reference |
| CA-03 | Thu thập chỉ thị khách hàng | Có nguồn, nội dung, timestamp, kênh và kết quả xác thực |
| CA-04 | Xác định người lập lệnh | Actor ID được ánh xạ đến cá nhân/định danh hệ thống và vai trò tại thời điểm |
| CA-05 | Xác định người phê duyệt | Có Approval ID, danh tính, vai trò, thời điểm và kết quả |
| CA-06 | Người duyệt có tên trong hệ thống nhưng quyền hết hạn | Không kết luận phê duyệt hợp lệ; kiểm tra quyền tại thời điểm hành động |
| CA-07 | Mandate yêu cầu một người nhóm A và một người nhóm B | Chỉ xác nhận đủ quyền khi đúng hai nhóm và cá nhân theo mandate |
| CA-08 | Phê duyệt nội bộ ngân hàng thay cho chữ ký khách hàng | Không chấp nhận thay thế hai lớp phê duyệt |
| CA-09 | Số tiền/tài khoản thụ hưởng đổi sau phê duyệt | Xác định phiên bản mới và kiểm tra phê duyệt lại |
| CA-10 | Người dùng thao tác bằng tài khoản dùng chung | Nêu rõ log chỉ chứng minh tài khoản, không gán cá nhân nếu thiếu bằng chứng |
| CA-11 | Lưu timestamp từ hai hệ thống khác múi giờ | Giữ timestamp gốc và múi giờ; chuẩn hóa để dựng timeline |
| CA-12 | Đối tác gửi phản hồi muộn | Lưu event time và received time riêng; không sửa timestamp gốc |
| CA-13 | Tài khoản nguồn bị ghi Nợ | Có sổ phụ entry đã post, số tiền, ngày và Journal ID |
| CA-14 | Xác nhận journal GL | Có đủ dòng Nợ/Có, tài khoản, đồng tiền và posting date |
| CA-15 | Xác nhận lệnh thanh toán đã gửi | Có Payment Instruction ID và bằng chứng gửi |
| CA-16 | Lệnh đã được hệ thống thanh toán chấp nhận | Ghi đúng trạng thái accepted/routed; không kết luận đã settlement |
| CA-17 | Có xác nhận settlement | Nối được settlement reference, số tiền, đồng tiền và clearing/nostro |
| CA-18 | Muốn kết luận người thụ hưởng đã được ghi Có | Có xác nhận ngân hàng nhận hoặc bằng chứng hợp lệ tương đương |
| CA-19 | Chỉ có trạng thái settled, chưa có xác nhận ghi Có người hưởng | Kết luận rõ chặng settlement đã xác minh, chặng beneficiary credit chưa xác minh |
| CA-20 | Giao dịch 12 triệu và phí 5 nghìn trên số dư 30 triệu | Số dư sau ghi Nợ là 17.995.000 VND |
| CA-21 | Ghi Nợ khách hàng và tạo clearing 12 triệu | GL tiền gửi Nợ 12 triệu/Clearing Có 12 triệu; phí hạch toán riêng |
| CA-22 | Settlement 12 triệu hoàn tất | Clearing Nợ/Nostro Có 12 triệu; không ghi Nợ khách hàng lần hai |
| CA-23 | Retry cùng Request ID sau timeout | Trả trạng thái giao dịch gốc; không tạo hold/journal/payment instruction trùng |
| CA-24 | Cùng Request ID nhưng đổi số tiền hoặc người nhận | Báo xung đột; không ghi đè nội dung đã lưu |
| CA-25 | Hai chỉ thị độc lập cùng số tiền và người nhận | Giữ hai Transaction ID và hai chuỗi phê duyệt/dòng tiền riêng |
| CA-26 | Hai callback giống nhau cho cùng payment reference | Lưu nhận diện callback trùng; chỉ cập nhật trạng thái một lần về tài chính |
| CA-27 | Có journal gốc và journal phí riêng | Liên kết cả hai với cùng Transaction ID nhưng phân biệt tác động |
| CA-28 | Giao dịch đã ghi Nợ nhưng chưa settlement | Theo dõi clearing; không kết luận tiền đã đến người hưởng |
| CA-29 | Tiền nhận chưa xác định người hưởng | Ghi suspense và bằng chứng tra soát; không ghi Có tài khoản suy đoán |
| CA-30 | Tiền được trả về nostro sau settlement | Có sao kê/return reference và journal tiền về |
| CA-31 | Hoàn tiền cho khách hàng sau khi tiền đã về | Có journal hoàn và sổ phụ ghi Có liên kết giao dịch gốc |
| CA-32 | Recall được gửi nhưng đối tác chưa phản hồi | Trạng thái là yêu cầu thu hồi đang chờ; không coi đã thu hồi thành công |
| CA-33 | Giao dịch chưa gửi đi và được hủy | Có sự kiện hủy và giải phóng hold; không tạo journal hoàn nếu chưa ghi Nợ |
| CA-34 | Journal gốc sai cần đảo | Tạo journal ngược liên kết gốc; không xóa journal cũ |
| CA-35 | Chỉ sai phí 1.000 VND | Điều chỉnh phần phí; không đảo toàn bộ 12 triệu |
| CA-36 | Người dùng sửa tài khoản thụ hưởng | Có giá trị trước/sau, actor, lý do, phiên bản và phê duyệt lại nếu cần |
| CA-37 | Điều chỉnh được tạo nhưng journal còn nháp | Không kết luận tiền đã được điều chỉnh |
| CA-38 | Journal điều chỉnh đã post | Có Journal ID, người duyệt, thời điểm và Discrepancy/Case ID |
| CA-39 | Audit event có actor và phiên bản | Có Event ID, actor, role, action, timestamp, object và outcome |
| CA-40 | Có yêu cầu sửa/xóa audit log cũ | Không ghi đè/xóa trái phép; tạo sự kiện bổ sung có liên kết |
| CA-41 | Thu thập bằng chứng từ đối tác | Lưu nguồn, thời điểm nhận, kênh xác thực và Evidence ID |
| CA-42 | Sao chép/chuyển giao bằng chứng | Có lịch sử người trích xuất, truy cập, chuyển giao và kiểm tra toàn vẹn nếu áp dụng |
| CA-43 | Hồ sơ chứa OTP/mật khẩu/khóa bí mật | Không lưu bí mật xác thực; chỉ giữ metadata và kết quả xác thực được phép |
| CA-44 | Chia sẻ hồ sơ cho người không phụ trách | Chặn hoặc giới hạn theo quyền; ghi nhận truy cập/xuất dữ liệu |
| CA-45 | Số dư trước/sau vụ việc | Có phép tính sổ phụ, GL, hold và clearing theo đúng bản chất |
| CA-46 | Giao dịch có tác động đến lãi/phí/DPD/hạn mức | Kiểm tra chỉ tiêu liên quan và lưu kết quả tính lại |
| CA-47 | Người lập điều chỉnh cũng là người duyệt trong quy trình maker-checker | Chặn tự phê duyệt hoặc yêu cầu người có quyền độc lập |
| CA-48 | Hồ sơ thiếu xác nhận ghi Có người hưởng | Kết luận nêu rõ giới hạn bằng chứng và bước tra soát tiếp theo |
| CA-49 | Hồ sơ được đề nghị đóng | Có decision trail, money trail, bút toán, đối soát sau xử lý và người đóng |
| CA-50 | Tải cao có retry/callback đồng thời và hai giao dịch độc lập | Không ghi trùng; timeline, actor, journal và trạng thái tiền vẫn truy vết được; SLA p95/p99 được theo dõi |

### Những lỗi nghiệp vụ cần tránh

- Coi một log phê duyệt là bằng chứng tiền đã chuyển.
- Coi ghi Nợ tài khoản khách hàng là bằng chứng người nhận đã được ghi Có.
- Coi thông điệp đã gửi hoặc đã chấp nhận là đã quyết toán.
- Coi settlement giữa ngân hàng là bằng chứng người thụ hưởng cuối cùng đã nhận tiền.
- Không đối chiếu mandate và quyền tại đúng thời điểm quyết định.
- Dùng tên hiển thị hoặc lịch trực để suy ra cá nhân thao tác.
- Dùng phê duyệt nội bộ ngân hàng thay chữ ký khách hàng.
- Không nối chữ ký với phiên bản giao dịch được thực hiện.
- Ghép giao dịch chỉ theo số tiền/ngày/người nhận.
- Coi retry cùng mã là giao dịch mới hoặc gộp hai lệnh độc lập.
- Xóa journal gốc khi đảo/hoàn.
- Ghi Có lại khách hàng khi tiền chưa quay về và chưa có căn cứ chịu trách nhiệm.
- Coi yêu cầu recall đã gửi là recall thành công.
- Đóng hồ sơ khi journal còn nháp hoặc chưa đối soát sau post.
- Lưu bí mật xác thực hoặc chia sẻ hồ sơ vượt quyền.
- Đánh giá SLA theo tốc độ phản hồi mà bỏ qua tính đúng của số dư và bằng chứng dòng tiền.

Một vụ việc chỉ được kết luận vững chắc khi decision trail chứng minh ai đã quyết định, với quyền nào và trên phiên bản nội dung nào; money trail chứng minh tiền đã được giữ, ghi sổ, chuyển qua clearing/nostro, quyết toán, ghi Có hoặc hoàn trả đến đâu. Mọi điều chỉnh phải có hồ sơ, người duyệt, journal liên kết và kết quả đối soát. Nếu bằng chứng dừng ở một chặng, kết luận phải dừng đúng ở chặng đó; không suy diễn phần dòng tiền chưa được xác minh.
