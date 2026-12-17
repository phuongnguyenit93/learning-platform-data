# Đối soát số lượng, tổng tiền và từng giao dịch

Đối soát giao dịch ngân hàng phải trả lời đồng thời ba câu hỏi: có đủ đúng số lượng giao dịch không, tổng số tiền có khớp không, và từng giao dịch cụ thể có được xử lý đúng trạng thái, đúng tài khoản và đúng bút toán không. Hai bên có thể cùng báo cáo một tổng tiền nhưng vẫn sai từng dòng; số lượng và tổng tiền khớp không đủ để kết luận đối soát thành công.

Đối soát phải nối được chỉ thị giao dịch, thông điệp gửi/nhận, trạng thái xử lý, bút toán tài khoản khách hàng, tài khoản clearing và sổ cái. Với mỗi chênh lệch, cần xác định bên nào đang giữ thông tin, số tiền đang ở đâu, số dư nào đã thay đổi và ai chịu trách nhiệm xử lý. Đặc biệt, một lệnh gửi lại do timeout chỉ được tính một lần; hai lệnh độc lập cùng ghi nợ một tài khoản phải được giữ thành hai giao dịch riêng nếu có hai chỉ thị hợp lệ.

## 1. Mục tiêu và ba lớp đối soát

Đối soát số lượng, tổng tiền và từng giao dịch là ba lớp kiểm soát bổ trợ nhau.

| Lớp đối soát | Câu hỏi chính | Ví dụ kết quả |
|---|---|---|
| Số lượng (count/control count) | Có nhận đủ số dòng/lệnh theo file, batch hoặc chu kỳ không? Có dòng trùng, thiếu hoặc phát sinh ngoài phạm vi không? | Đối tác gửi 100 lệnh; ngân hàng ghi nhận 100 mã chỉ thị duy nhất. |
| Tổng tiền (amount/control total) | Tổng giá trị theo đồng tiền và trạng thái có khớp không? Phí, hoàn trả và FX được tách đúng chưa? | Tổng lệnh gốc 2,5 tỷ VND; tổng các nhóm trạng thái tại cut-off cũng bằng 2,5 tỷ VND. |
| Từng giao dịch (transaction-level matching) | Mỗi mã có đúng người trả/nhận, số tiền, đồng tiền, ngày, trạng thái và bút toán không? | Lệnh P-001 40 triệu được ghi nợ đúng một lần và có trạng thái settlement phù hợp. |

Ba lớp phải được thực hiện theo cùng phạm vi, ngày nghiệp vụ, cut-off, đồng tiền và phiên bản dữ liệu. Nếu một bên chốt tại 17:00 còn bên kia chốt tại 18:00, chênh lệch có thể do phạm vi thời gian chứ không phải sai tiền; cần xác định và giải thích trước khi so sánh.

## 2. Phân biệt đối soát giao dịch với đối chiếu số dư kế toán

Đối soát giao dịch kiểm tra các chỉ thị và kết quả xử lý giữa các bên. Đối chiếu số dư kế toán kiểm tra tổng biến động tài khoản khách hàng/sổ phụ với tài khoản GL, clearing hoặc sao kê ngân hàng đại lý. Hai hoạt động liên quan nhưng không thay thế nhau.

| Hoạt động | Đối tượng so sánh | Mục đích |
|---|---|---|
| Đối soát file giao dịch | File gửi ↔ file nhận/acknowledgement ↔ kết quả từng lệnh | Đảm bảo không thiếu, trùng hoặc xử lý sai dòng. |
| Đối soát thanh toán | Ngân hàng gửi ↔ clearing/network ↔ ngân hàng nhận | Xác định tiền đã được chấp nhận, quyết toán, trả về hay còn chờ. |
| Đối chiếu tài khoản khách hàng | Giao dịch ↔ sổ phụ tài khoản | Xác nhận số dư và lịch sử của khách hàng. |
| Đối chiếu GL | Tổng sổ phụ/subledger ↔ tài khoản GL kiểm soát | Xác nhận tổng kế toán khớp theo đồng tiền và ngày nghiệp vụ. |
| Đối chiếu sao kê nostro | Sổ nostro nội bộ ↔ sao kê ngân hàng đại lý | Xác định khoản tiền đã/đang chuyển qua ngân hàng đại lý. |

Ví dụ, file chuyển tiền có đủ 100 dòng và tổng tiền khớp với file đối tác, nhưng một dòng đã ghi nợ khách hàng mà thiếu bút toán clearing. Đối soát file có thể khớp về số lượng/tổng lệnh; đối soát bút toán vẫn thất bại. Ngược lại, tổng GL có thể khớp nhưng một lệnh bị ghi có nhầm tài khoản khách hàng; đối chiếu tổng không phát hiện được sai lệch từng giao dịch.

## 3. Xác định phạm vi và mốc đối soát

Trước khi so sánh dữ liệu, phải xác định cùng phạm vi nghiệp vụ.

| Thành phần phạm vi | Cần thống nhất |
|---|---|
| Ngày nghiệp vụ | Ngày ngân hàng xử lý batch/chu kỳ. |
| Ngày giao dịch | Ngày/giờ khách hàng hoặc đối tác khởi tạo lệnh. |
| Ngày hạch toán | Ngày bút toán được ghi vào sổ. |
| Ngày giá trị | Ngày có hiệu lực kinh tế/tính lãi theo sản phẩm. |
| Ngày settlement | Ngày nghĩa vụ thanh toán được quyết toán. |
| Cut-off | Mốc kết thúc nhận dữ liệu hoặc đưa giao dịch vào chu kỳ. |
| Múi giờ | Múi giờ dùng để xác định ngày và thời điểm. |
| Kênh/sản phẩm | Chuyển nội bộ, liên ngân hàng, thẻ, ATM, thu hộ/chi hộ, lương, FX hoặc dịch vụ khác. |
| Đồng tiền | Đối soát riêng từng đồng tiền; không cộng trực tiếp các đồng tiền khác nhau. |
| Phiên bản file/batch | Mã batch, phiên bản, lần gửi và bản điều chỉnh. |
| Trạng thái được tính | Đã settlement, đã ghi sổ, đang chờ, bị trả về, bị từ chối hoặc đã đảo. |

Không trộn giao dịch của hai ngày nghiệp vụ chỉ vì file được nhận cùng ngày lịch. Giao dịch nhận sau cut-off có thể thuộc ngày kế tiếp; cần lưu thời điểm nhận và quy tắc gán ngày.

## 4. Định danh file, batch và từng chỉ thị

Đối soát cần phân biệt mã file/batch với mã từng giao dịch. Một file có nhiều chỉ thị; một chỉ thị có thể sinh nhiều thông điệp kỹ thuật, nhiều dòng clearing hoặc nhiều bút toán.

| Định danh | Vai trò |
|---|---|
| Batch ID/file ID | Nhận diện một lần gửi file hoặc một lô chỉ thị. |
| File version | Phân biệt file gốc, file sửa và file bổ sung. |
| Instruction ID | Mã duy nhất của chỉ thị thanh toán trong batch. |
| Request ID/idempotency key | Nhận diện ý định nghiệp vụ để phân biệt retry với lệnh mới. |
| Transaction ID | Mã giao dịch được ngân hàng tạo khi xử lý. |
| Clearing/network reference | Mã tham chiếu giữa các bên thanh toán. |
| Posting/journal ID | Mã bút toán hoặc nhóm bút toán đã ghi sổ. |
| Return/reversal reference | Mã liên kết giao dịch trả về/đảo với giao dịch gốc. |

Không dùng số dòng trong file làm định danh duy nhất vì file sửa có thể đổi thứ tự. Không dùng riêng số tiền, tài khoản nguồn và người nhận để ghép giao dịch; hai lệnh hợp lệ có thể giống các trường đó.

## 5. Dữ liệu tối thiểu để đối soát từng giao dịch

| Nhóm dữ liệu | Trường cần đối chiếu |
|---|---|
| Nhận diện | Batch ID, Instruction ID, Request ID, Transaction ID, mã tham chiếu clearing. |
| Chủ thể | Mã khách hàng, tài khoản nguồn, người nhận, ngân hàng gửi/nhận. |
| Giá trị | Số tiền gốc, đồng tiền, phí, tỷ giá, số tiền thực ghi nợ/ghi có. |
| Thời gian | Thời điểm tạo, tiếp nhận, phê duyệt, ghi sổ, ngày giá trị, settlement và cut-off. |
| Quyền | Người lập/người duyệt, phạm vi tài khoản, hạn mức và kết quả kiểm tra. |
| Trạng thái | Đã tiếp nhận, chấp nhận, từ chối, chờ, ghi nợ, clearing, settlement, return, reversal. |
| Kế toán | Tài khoản Nợ/Có, Journal ID, tài khoản clearing/nostro, ngày hạch toán. |
| Đối tác | Ack/Nack, trạng thái ngân hàng nhận, mã lỗi và phản hồi cuối. |
| Xử lý ngoại lệ | Mã sai lệch, người phụ trách, SLA, ghi chú và kết quả điều chỉnh. |

Thông tin nhạy cảm chỉ được trao đổi trong phạm vi được phép. Báo cáo cho khách hàng có thể che dữ liệu người nhận khác nhưng vẫn phải giữ đủ khóa đối soát nội bộ.

## 6. Đối soát số lượng giao dịch

Số lượng phải được tính theo chỉ thị nghiệp vụ duy nhất, không theo số lần thông điệp được gửi hoặc số dòng bút toán kế toán.

Một công thức kiểm soát theo trạng thái tại thời điểm chụp:

\[
N_{received} = N_{settled} + N_{pending} + N_{rejected} + N_{returned} + N_{cancelled}
\]

Các nhóm trạng thái trong công thức phải được định nghĩa là loại trừ lẫn nhau tại cùng một snapshot. Nếu một giao dịch đã settlement rồi bị return, tại snapshot cuối có thể được xếp vào nhóm `returned`; lịch sử vẫn lưu cả sự kiện settlement ban đầu và sự kiện return. Không cộng giao dịch đó hai lần trong số lượng chỉ thị gốc.

Ví dụ, một batch nhận 500 chỉ thị duy nhất. Tại cut-off có 470 giao dịch settlement hoàn tất và chưa bị trả về, 12 giao dịch pending, 8 bị từ chối và 10 đã return. Tổng số lượng là 500. Các lần retry cùng Instruction ID không làm tăng số lượng chỉ thị.

### 6.1. Phân biệt số lượng chỉ thị, thông điệp và bút toán

| Đối tượng đếm | Có thể nhiều hơn số chỉ thị? | Lý do |
|---|---|---|
| Chỉ thị nghiệp vụ | Mốc chuẩn để đối soát số lệnh khách hàng/đối tác yêu cầu. | Mỗi ý định độc lập có một định danh gốc. |
| Thông điệp gửi/nhận | Có | Một chỉ thị có thể được retry, nhận ack, status inquiry và return message. |
| Bút toán | Có | Một giao dịch có thể tạo nhiều dòng Nợ/Có, phí, clearing và thuế. |
| Dòng settlement | Có | Một chỉ thị có thể được chia thành nhiều đợt hoặc nhiều leg theo mạng lưới. |
| Dòng báo cáo | Có hoặc ít hơn | Báo cáo có thể tổng hợp nhiều chỉ thị hoặc chỉ hiển thị trạng thái cuối. |

Không yêu cầu số dòng bút toán bằng số chỉ thị. Thay vào đó, cần xác nhận mỗi chỉ thị có đủ tập bút toán theo sơ đồ tài khoản và không có bút toán trùng.

## 7. Đối soát tổng tiền theo trạng thái

Tổng tiền phải được phân nhóm theo trạng thái, đồng tiền và bản chất số tiền. Không so sánh một tổng gross ở phía gửi với một tổng net đã trừ phí ở phía nhận mà không điều chỉnh.

| Tổng tiền | Ý nghĩa |
|---|---|
| Gross instructed amount | Tổng số tiền theo chỉ thị gốc, trước phí/hoàn/điều chỉnh. |
| Accepted amount | Tổng số tiền được chấp nhận xử lý; chưa nhất thiết đã settlement. |
| Settled amount | Tổng số tiền đã quyết toán thành công theo định nghĩa hệ thống thanh toán. |
| Pending amount | Tổng số tiền còn chờ; có thể đang reserve ở tài khoản nguồn. |
| Rejected amount | Tổng số tiền bị từ chối; không mặc nhiên đã ghi nợ. |
| Returned amount | Tổng số tiền được trả lại sau khi đã gửi/ghi nợ/settlement, theo trạng thái return. |
| Gross debit/credit posting | Tổng bút toán ghi nợ/ghi có thực tế trên tài khoản liên quan. |
| Fee amount | Phí thu riêng hoặc khấu trừ, cần tách khỏi tiền gốc. |
| Net settlement amount | Số tiền thanh toán ròng sau các khoản khấu trừ hợp lệ. |

Ví dụ với một lô chuyển tiền, tổng chỉ thị gốc có thể bằng tổng các nhóm trạng thái cuối tại snapshot. Tuy nhiên, tổng ghi nợ tài khoản khách hàng có thể bao gồm khoản đã gửi rồi bị trả; tổng ghi có có thể có khoản return. Do đó, cần đối chiếu cả gross debit và return credit, không chỉ so tổng net.

## 8. Phí, thuế, tỷ giá và làm tròn

Phí và FX là nguồn chênh lệch phổ biến. Cần biết bên nào chịu phí, phí thu riêng hay trừ vào số tiền chuyển, tỷ giá nào được dùng và quy tắc làm tròn.

| Trường hợp | Cách đối soát |
|---|---|
| Phí thu riêng từ tài khoản nguồn | Tiền chuyển gốc và bút toán phí là hai cấu phần; đối chiếu riêng. |
| Phí khấu trừ từ số tiền người nhận | So sánh gross debit với net credit và khoản phí được phép khấu trừ. |
| Phí chia sẻ giữa các bên | Đối chiếu mã phí, bên chịu và quy tắc OUR/SHA/BEN nếu áp dụng. |
| Thuế trên phí | Tách phí trước thuế, thuế và tổng thu; dùng biểu phí có hiệu lực. |
| FX | Đối chiếu số tiền/đồng tiền nguồn, tỷ giá, số tiền/đồng tiền đích, thời điểm khóa tỷ giá và phí. |
| Làm tròn | Chỉ chấp nhận chênh lệch theo quy tắc làm tròn được quy định trước. |

Không dùng một ngưỡng sai số tùy ý để bỏ qua chênh lệch. Nếu có dung sai FX/làm tròn, phải xác định theo đồng tiền, số chữ số thập phân, phương pháp làm tròn và quy tắc sản phẩm. Tổng nhiều giao dịch không được che một sai lệch lớn bằng các sai lệch ngược chiều khác.

## 9. Ghép cặp giao dịch: từ khóa chính đến khóa dự phòng

Ưu tiên ghép bằng định danh gốc và tham chiếu thanh toán. Chỉ dùng các trường mô tả như số tiền/thời gian/tài khoản để hỗ trợ điều tra khi thiếu khóa chính.

Thứ tự ghép gợi ý:

1. Instruction ID hoặc Request ID/idempotency key đã được hai bên thống nhất.
2. Transaction ID và clearing/network reference.
3. Batch ID + file version + instruction sequence/reference.
4. Tài khoản nguồn/đích, đồng tiền, số tiền, ngày giá trị và cửa sổ thời gian.
5. Nội dung thanh toán/merchant/reference bổ sung.

Nếu chỉ ghép theo số tiền và thời gian, hai giao dịch giống nhau có thể bị ghép nhầm. Trường hợp không đủ khóa phải được gắn trạng thái `unmatched/needs investigation`, không tự động kết luận trùng hoặc tự động tạo bút toán bù.

## 10. Các kiểu quan hệ 1:1, 1:n và n:1

Không phải lúc nào một chỉ thị cũng tương ứng đúng một dòng ở phía đối tác. Phải xác định quan hệ nghiệp vụ trước khi so số lượng.

| Quan hệ | Ví dụ | Quy tắc đối soát |
|---|---|---|
| 1:1 | Một lệnh chuyển tiền tạo một giao dịch thanh toán. | Ghép đúng một chỉ thị với một kết quả và tập bút toán. |
| 1:n | Một lệnh được chia thành nhiều leg/đợt thanh toán. | Tổng các leg phải khớp số tiền gốc sau điều chỉnh được phép; từng leg có tham chiếu. |
| n:1 | Nhiều chỉ thị được đối tác gom thành một settlement tổng. | Tổng settlement phải được phân bổ lại đúng từng chỉ thị; không mất dấu từng lệnh. |
| n:m | File/đợt clearing gom và chia giao dịch theo nhiều nhóm. | Cần bảng phân bổ hoặc reference map để truy vết hai chiều. |

Ví dụ 1:n: chỉ thị 100 triệu được xử lý thành hai leg 60 triệu và 40 triệu. Số lượng settlement leg là 2 nhưng số chỉ thị vẫn là 1; tổng tiền hai leg phải bằng 100 triệu nếu không có phí/FX khác.

Ví dụ n:1: hai chỉ thị 40 triệu và 60 triệu được settlement thành một dòng tổng 100 triệu. Tổng tiền khớp nhưng phải có bảng phân bổ chứng minh 40 triệu thuộc lệnh thứ nhất và 60 triệu thuộc lệnh thứ hai.

## 11. Đối soát file/batch theo control total

File đối tác thường có header, detail và trailer/control total. Cần so số dòng, tổng tiền, đồng tiền, số batch và checksum nếu giao thức có quy định.

| Thành phần | Nội dung |
|---|---|
| Header | Mã đối tác, loại file, batch ID, ngày nghiệp vụ, đồng tiền, phiên bản. |
| Detail | Mỗi chỉ thị, tài khoản, số tiền, người nhận, mã tham chiếu và trường nghiệp vụ. |
| Trailer | Tổng số dòng, tổng tiền, số lượng theo loại giao dịch/trạng thái nếu có. |
| Ack/Nack | Xác nhận file/dòng được tiếp nhận hay từ chối, cùng mã lỗi. |
| Result file | Trạng thái cuối của từng chỉ thị hoặc kết quả xử lý theo batch. |

Kiểm soát file:

- Batch ID và phiên bản file phải duy nhất theo quy tắc giao nhận.
- Tổng số detail phải khớp trailer.
- Tổng tiền detail phải khớp control total theo từng đồng tiền.
- Dòng bị từ chối phải có mã lỗi và không được tính như dòng đã xử lý thành công.
- File gửi lại phải được nhận diện là retry của batch cũ; không xử lý lại các dòng đã ghi sổ.
- File sửa phải có phiên bản/tham chiếu và quy tắc chỉ rõ dòng thay thế, dòng bổ sung hoặc dòng hủy.

## 12. Đối soát trạng thái theo vòng đời giao dịch

Các trạng thái là sự kiện theo thời gian. Một giao dịch có thể chuyển từ accepted sang submitted, settled rồi returned. Báo cáo snapshot cần chọn một trạng thái hiện tại cho mỗi chỉ thị nhưng vẫn lưu lịch sử sự kiện.

| Trạng thái | Ý nghĩa | Ảnh hưởng số dư thường gặp |
|---|---|---|
| Received | Ngân hàng nhận yêu cầu. | Chưa tự tạo bút toán. |
| Validated/accepted | Đã qua kiểm tra đầu vào. | Có thể giữ hạn mức/tiền theo chính sách; chưa chắc ghi sổ. |
| Rejected | Bị từ chối trước hoặc trong xử lý. | Không ghi nợ nếu chưa thực hiện; giải phóng hold nếu có. |
| Pending/queued | Đang chờ bước tiếp theo. | Có thể có khoản giữ; cần theo dõi riêng. |
| Submitted to clearing | Đã gửi sang hệ thống thanh toán. | Tài khoản khách hàng có thể đã ghi nợ; clearing còn chờ. |
| Settled | Đã quyết toán theo xác nhận. | Hoàn tất nghĩa vụ thanh toán tương ứng. |
| Returned | Bị trả lại sau khi đã gửi/settlement. | Có bút toán ghi có/đảo nếu tiền thực về; tham chiếu giao dịch gốc. |
| Reversed | Giao dịch bị đảo theo quy trình. | Có bút toán đối ứng; không xóa bút toán gốc. |
| Cancelled | Hủy hợp lệ trước giai đoạn không thể hủy. | Giải phóng khoản giữ; không ghi nợ nếu chưa ghi sổ. |
| Unknown | Chưa xác định kết quả do timeout/mất phản hồi. | Không kết luận thất bại; phải tra cứu mã gốc và clearing. |

Không dùng `accepted` như đồng nghĩa `settled`. Không dùng `return requested` như đồng nghĩa `returned`. Trạng thái trả về phải có bằng chứng tiền đã quay lại hoặc thông điệp cuối theo quy tắc thanh toán.

## 13. Đối soát từng giao dịch với bút toán

Mỗi chỉ thị cần được nối với toàn bộ bút toán liên quan. Một giao dịch có thể tạo nhiều dòng kế toán nhưng phải cân đối theo quy tắc và tham chiếu.

### 13.1. Chuyển tiền nội bộ

Ví dụ khách hàng A chuyển 80 triệu VND cho B:

```text
Nợ: Tiền gửi thanh toán khách hàng A       80.000.000
  Có: Tiền gửi thanh toán khách hàng B     80.000.000
```

Đối soát cần xác nhận một chỉ thị có một lần ghi nợ A và một lần ghi có B, cùng đồng tiền, số tiền và tham chiếu. Nếu có phí, bút toán phí được tách riêng.

### 13.2. Chuyển tiền liên ngân hàng

Ví dụ lệnh chuyển 50 triệu VND ra ngân hàng khác:

```text
Nợ: Tiền gửi thanh toán khách hàng         50.000.000
  Có: Tài khoản clearing phải trả          50.000.000
```

Khi settlement hoàn tất, tài khoản clearing được tất toán theo sơ đồ tài khoản/nostro của ngân hàng. Tài khoản khách hàng đã bị ghi nợ không chứng minh ngân hàng nhận đã ghi có cho người hưởng; cần đối chiếu clearing và phản hồi đối tác.

### 13.3. Return/hoàn trả

Nếu 50 triệu bị trả về và tiền thực nhận lại:

```text
Nợ: Tài khoản clearing/tiền nhận hoàn      50.000.000
  Có: Tiền gửi thanh toán khách hàng        50.000.000
```

Định khoản cụ thể tùy sơ đồ tài khoản; điều bắt buộc là giao dịch hoàn có tham chiếu đến lệnh gốc, đúng số tiền/đồng tiền và chỉ ghi có khi đủ điều kiện.

## 14. Đối chiếu biến động số dư và tổng sổ phụ

Đối soát từng giao dịch phải giải thích được biến động số dư. Đối với tài khoản tiền gửi, phép kiểm tra cơ bản:

\[
Closing\ Ledger = Opening\ Ledger + Posted\ Credits - Posted\ Debits + Adjustments
\]

Số dư khả dụng cần tính thêm khoản giữ/phong tỏa và hạn mức thấu chi theo quy tắc sản phẩm:

\[
Available = Ledger - Holds - Blocks - Reserved\ Debits + Available\ Overdraft
\]

Chỉ trừ một khoản giữ nếu nó chưa được tính trong số dư khả dụng do hệ thống cung cấp. Không cộng khoản hold vào số dư sổ cái; không coi lệnh pending là bút toán nếu chưa ghi sổ.

| Cấp đối chiếu | Kiểm tra |
|---|---|
| Giao dịch | Mỗi chỉ thị có đúng bút toán/trạng thái. |
| Tài khoản khách hàng | Số dư đầu + biến động = số dư cuối; available khớp hold. |
| Sổ phụ | Tổng số dư tài khoản theo sản phẩm/đồng tiền. |
| GL | Tổng sổ phụ khớp tài khoản kiểm soát. |
| Clearing/nostro | Số tiền đang đi/đến khớp thông điệp và sao kê. |
| Suspense/unallocated | Khoản treo có mã, tuổi khoản và người xử lý. |

## 15. Phân biệt gross, net và số dư thực tế

Đối soát cần giữ riêng số tiền gốc, phí, khoản hoàn và tiền settlement. Không so sánh net amount của một bên với gross amount của bên kia.

Ví dụ lệnh chuyển 10 triệu, phí 10.000 VND thu riêng từ tài khoản nguồn:

```text
Nợ: Tiền gửi khách hàng - tiền chuyển       10.000.000
  Có: Clearing/tiền chuyển                  10.000.000

Nợ: Tiền gửi khách hàng - phí                    10.000
  Có: Thu phí dịch vụ                            10.000
```

Tổng ghi nợ khách hàng là 10.010.000 VND; số tiền chuyển là 10.000.000 VND. Nếu báo cáo đối tác chỉ hiển thị số tiền chuyển, chênh 10.000 VND là phí thu riêng có căn cứ, không phải thiếu tiền chuyển. Nếu phí được trừ từ số tiền người nhận, số tiền người nhận phải khớp net theo điều khoản.

## 16. Đối soát giao dịch trùng và retry

Một chỉ thị có thể được gửi lại vì không nhận được phản hồi. Đối soát phải xác định retry theo mã ý định gốc và trạng thái xử lý, không chỉ dựa trên dữ liệu giống nhau.

| Tiêu chí | Retry cùng lệnh | Hai lệnh hợp lệ độc lập |
|---|---|---|
| Ý định | Một lần chuyển tiền được gửi lại. | Hai chỉ thị chuyển tiền riêng. |
| Request/Idempotency key | Cùng mã gốc và cùng nội dung nghiệp vụ. | Hai mã gốc khác nhau, có xác nhận riêng. |
| Instruction/transaction | Các lần gửi lại trỏ về một chỉ thị/giao dịch gốc. | Mỗi chỉ thị có mã và trạng thái riêng. |
| Số lượng đối soát | Tính một chỉ thị. | Tính hai chỉ thị. |
| Ghi nợ | Một lần cho cùng ý định. | Có thể hai lần nếu cả hai hợp lệ, đủ số dư/hạn mức. |
| Bút toán | Một bộ bút toán gốc; retry không sinh bộ thứ hai. | Mỗi lệnh có bộ bút toán riêng. |
| Hạn mức | Không tiêu thụ thêm do retry. | Mỗi lệnh tiêu thụ hạn mức theo quy tắc. |

Ví dụ: khách hàng tạo `TRF-5001` chuyển 25 triệu. Ngân hàng đã ghi nợ nhưng kênh timeout. Kênh gửi lại cùng `TRF-5001`; đối soát phải có một chỉ thị và một lần ghi nợ. Nếu khách hàng chủ động tạo `TRF-5002` chuyển thêm 25 triệu với xác nhận riêng, đó là lệnh độc lập. Cả hai có thể cùng tài khoản nguồn, cùng người nhận và cùng số tiền; đối soát phải giữ hai dòng.

Không gộp hai lệnh độc lập thành giao dịch trùng chỉ vì cùng số tiền/người nhận. Cũng không coi retry là lệnh mới chỉ vì hệ thống vận chuyển tạo một message ID khác. Phải kiểm tra request gốc, idempotency key, instruction ID, bằng chứng khách hàng, trạng thái ghi nợ và tham chiếu clearing.

## 17. Đối soát số lượng/tổng tiền khi có return và reversal

Return/reversal là sự kiện sau giao dịch gốc; cần đối soát cả luồng đi và luồng về. Không chỉ lấy tổng net rồi bỏ mất giao dịch ban đầu.

| Thành phần | Ví dụ | Cách cộng/trừ |
|---|---|---|
| Lệnh gốc | Ghi nợ 100 triệu | Tính vào gross debit của lệnh gốc. |
| Return toàn phần | Hoàn 100 triệu | Ghi nhận return credit 100 triệu, tham chiếu lệnh gốc. |
| Return một phần | Hoàn 40 triệu | Ghi nhận return credit 40 triệu; 60 triệu còn lại tiếp tục tra soát. |
| Reversal trước settlement | Đảo lệnh theo cơ chế mạng lưới | Theo dõi reversal riêng; không đồng nhất với refund sau settlement. |
| Refund thương mại | Đơn vị bán hàng hoàn tiền | Đối soát theo giao dịch mua và mã refund; không tự coi là return của chuyển tiền. |

Nếu lệnh gốc 100 triệu đã ghi nợ và 40 triệu được hoàn về, số tiền hoàn không làm biến mất giao dịch gốc. Báo cáo phải thể hiện gross debit 100 triệu, return credit 40 triệu và net impact 60 triệu (chưa tính phí). Số lượng chỉ thị gốc vẫn là một; số lượng sự kiện thanh toán có thể lớn hơn một.

## 18. Phân biệt sai lệch số lượng, sai lệch tổng tiền và sai lệch từng dòng

| Loại sai lệch | Dấu hiệu | Ví dụ |
|---|---|---|
| Thiếu giao dịch | Count phía ngân hàng thấp hơn phía gửi. | Đối tác gửi 100 lệnh, ngân hàng chỉ nhận 99. |
| Thừa/trùng giao dịch | Count phía ngân hàng cao hơn do một chỉ thị bị xử lý hai lần. | Một Request ID có hai lần ghi nợ. |
| Lệch tổng tiền | Count bằng nhưng tổng tiền khác. | Hai bên cùng 100 lệnh nhưng lệch 30 triệu. |
| Sai số tiền từng dòng | Tổng chung có thể khớp nhưng số tiền bị hoán đổi giữa hai mã. | Lệnh A 40 triệu thành 60; lệnh B 60 thành 40. |
| Sai tài khoản | Tổng tiền/count khớp nhưng ghi nợ/ghi có sai tài khoản. | Ghi có nhầm người nhận. |
| Sai ngày | Giao dịch đúng tiền nhưng thuộc ngày nghiệp vụ/value date khác. | Giao dịch sau cut-off bị hạch toán vào ngày cũ. |
| Sai trạng thái | Một bên báo settled, bên kia pending/returned. | Chưa có xác nhận settlement nhưng đã báo hoàn tất. |
| Sai bút toán | Có chỉ thị nhưng thiếu/sai vế Nợ/Có. | Ghi nợ khách hàng nhưng không có tài khoản clearing. |
| Sai phí/FX | Số tiền gốc đúng nhưng phí/tỷ giá không đúng thỏa thuận. | Khấu trừ phí hai lần. |

## 19. Ví dụ: số lượng và tổng tiền khớp nhưng từng giao dịch sai

Đối tác gửi hai chỉ thị:

| Instruction ID | Số tiền đối tác |
|---|---:|
| P-001 | 40.000.000 VND |
| P-002 | 60.000.000 VND |
| **Tổng** | **100.000.000 VND** |

Ngân hàng báo hai giao dịch, tổng 100 triệu nhưng chi tiết:

| Instruction ID | Số tiền ngân hàng ghi nhận |
|---|---:|
| P-001 | 60.000.000 VND |
| P-002 | 40.000.000 VND |
| **Tổng** | **100.000.000 VND** |

Count khớp 2/2; tổng tiền khớp 100/100 triệu; nhưng từng giao dịch sai. Không được đánh dấu đối soát thành công. Cần kiểm tra mapping mã, file gốc, bút toán và người nhận; xác định đây là lỗi gán nhầm số tiền, lỗi mapping hay lỗi từ phía đối tác. Mọi điều chỉnh phải tham chiếu hai mã gốc và có phê duyệt.

## 20. Ví dụ: thiếu một giao dịch trong batch

Đối tác gửi batch có 100 chỉ thị, tổng 2,5 tỷ VND. Dữ liệu ngân hàng chỉ có 99 chỉ thị, tổng 2,47 tỷ VND. Chênh lệch là một chỉ thị và 30 triệu VND.

| Chỉ tiêu | Đối tác | Ngân hàng | Chênh lệch |
|---|---:|---:|---:|
| Số lượng chỉ thị | 100 | 99 | 1 |
| Tổng tiền | 2.500.000.000 | 2.470.000.000 | 30.000.000 |

Hành động: xác định Instruction ID 30 triệu bị thiếu; kiểm tra file nhận, acknowledgement, log tiếp nhận và batch version. Nếu ngân hàng chưa nhận lệnh, không tự tạo bút toán chỉ để khớp tổng. Yêu cầu đối tác gửi lại đúng chỉ thị theo cùng mã gốc hoặc cung cấp kết quả chính thức; xử lý retry theo quy tắc chống trùng.

## 21. Ví dụ tổng hợp: đối soát 8 chỉ thị và biến động số dư

Giả định một tài khoản nguồn có số dư sổ cái đầu ngày 500 triệu VND. Một batch có 8 chỉ thị, tổng số tiền gốc 355 triệu VND. Tại snapshot cuối ngày, các chỉ thị được phân loại loại trừ lẫn nhau như sau:

| Nhóm trạng thái tại snapshot | Số lượng | Tổng tiền gốc | Tác động bút toán/khả dụng |
|---|---:|---:|---|
| Settled và không bị return | 5 | 300.000.000 | Đã ghi nợ tổng 300 triệu. |
| Pending | 1 | 30.000.000 | Chưa ghi sổ; đang giữ 30 triệu theo chính sách. |
| Rejected | 1 | 10.000.000 | Không ghi nợ; không còn hold. |
| Returned | 1 | 15.000.000 | Đã ghi nợ ban đầu 15 triệu, sau đó ghi có hoàn 15 triệu. |
| **Tổng** | **8** | **355.000.000** | **Khớp số lượng và tổng chỉ thị gốc.** |

### 21.1. Kiểm tra số lượng và tổng tiền

\[
8 = 5 + 1 + 1 + 1
\]

\[
355 = 300 + 30 + 10 + 15\text{ triệu VND}
\]

Hai phương trình khớp tại snapshot. Tuy nhiên vẫn phải kiểm tra từng mã chỉ thị, không chỉ dựa vào tổng.

### 21.2. Tính biến động sổ cái

Giả định 5 lệnh settled đã ghi nợ 300 triệu; lệnh returned đã ghi nợ 15 triệu rồi được ghi có hoàn 15 triệu; pending chưa ghi sổ; rejected không có bút toán; không có phí hoặc giao dịch khác.

\[
Closing\ Ledger = 500 - 300 - 15 + 15 = 200\text{ triệu VND}
\]

### 21.3. Tính số dư khả dụng

Giả định khoản pending 30 triệu được reserve và chưa bị trừ trong số dư khả dụng nguồn; không có khoản giữ khác:

\[
Available = 200 - 30 = 170\text{ triệu VND}
\]

Kết quả phải thể hiện: 300 triệu là tiền chuyển đã settlement; 30 triệu đang chờ và bị giữ; 10 triệu bị từ chối không làm thay đổi sổ cái; 15 triệu đã đi và được hoàn, nên có hai sự kiện bút toán nhưng chỉ một chỉ thị gốc. Không tính khoản pending vào ghi nợ sổ cái và không ghi nhận 15 triệu return như một lệnh chuyển mới.

### 21.4. Danh sách chi tiết phải đối chiếu

| Chỉ thị | Số tiền | Trạng thái | Ghi nợ gốc | Ghi có hoàn | Kết quả |
|---|---:|---|---:|---:|---|
| P-101 | 100.000.000 | Settled | 100.000.000 | 0 | Khớp |
| P-102 | 80.000.000 | Settled | 80.000.000 | 0 | Khớp |
| P-103 | 60.000.000 | Settled | 60.000.000 | 0 | Khớp |
| P-104 | 40.000.000 | Settled | 40.000.000 | 0 | Khớp |
| P-105 | 20.000.000 | Settled | 20.000.000 | 0 | Khớp |
| P-106 | 30.000.000 | Pending | 0 | 0 | Giữ 30 triệu; chưa ghi sổ |
| P-107 | 10.000.000 | Rejected | 0 | 0 | Không ghi nợ |
| P-108 | 15.000.000 | Returned | 15.000.000 | 15.000.000 | Có tham chiếu return; net bằng 0 |
| **Tổng** | **355.000.000** |  | **315.000.000** | **15.000.000** | **Net ghi nợ 300 triệu** |

## 22. Đối soát giao dịch đến muộn và dữ liệu cập nhật sau snapshot

Hai bên có thể nhận trạng thái vào thời điểm khác nhau. Phải ghi nhận thời điểm snapshot và phân loại chênh lệch tạm thời với sai lệch cuối cùng.

| Tình huống | Cách xử lý |
|---|---|
| Ack đến sau cut-off | Đối chiếu timestamp gửi/nhận, batch ID và quy tắc ngày nghiệp vụ. |
| Settlement ngày sau | Mang khoản clearing qua ngày với mã tham chiếu và trạng thái pending settlement. |
| Return đến muộn | Ghi nhận sự kiện return vào ngày nhận/hạch toán theo quy tắc; liên kết lệnh gốc. |
| File sửa sau snapshot | Lưu phiên bản mới, so sánh delta; không ghi đè file gốc. |
| Ngân hàng nhận cập nhật trạng thái trễ | Để trạng thái chưa xác nhận; không tự đổi pending thành settled. |
| Điều chỉnh back-value | Cần căn cứ, phê duyệt và đánh giá ảnh hưởng lãi, phí, báo cáo. |

Không thay số liệu snapshot cũ mà không lưu dấu vết. Báo cáo ngày cần cho thấy số liệu tại thời điểm chốt và các sự kiện cập nhật sau đó.

## 23. Đối soát theo từng kênh/sản phẩm

Mỗi kênh có đặc điểm trạng thái và bộ khóa riêng.

| Kênh/sản phẩm | Dữ liệu cần đối chiếu |
|---|---|
| Chuyển tiền nội bộ | Instruction ID, tài khoản nguồn/đích, bút toán Nợ/Có, phí và trạng thái. |
| Chuyển tiền liên ngân hàng | Mã thanh toán, clearing reference, settlement, return và tài khoản clearing/nostro. |
| Thẻ/POS | Authorization, clearing record, settlement, merchant, fee, refund/reversal/chargeback. |
| ATM | Transaction ID, terminal ID, số tiền thực chi, nhật ký thiết bị, clearing và bút toán tài khoản. |
| Nộp tiền/CDM | Mã thiết bị, số tiền thực nhận, kiểm đếm, tài khoản ghi có và chênh lệch quỹ. |
| Lương/chi hộ | Batch ID, số dòng, tổng tiền, từng người nhận, kết quả và dòng trả về. |
| Thu hộ/thu nợ | Mã hóa đơn/khoản vay, số tiền phải thu/thực thu, phân bổ gốc/lãi/phí và ngày giá trị. |
| Tiền gửi/đáo hạn | Hợp đồng, gốc, lãi, thuế/phí, chỉ thị tái tục/tất toán và bút toán. |
| FX | Đồng tiền nguồn/đích, tỷ giá, thời điểm khóa tỷ giá, số tiền quy đổi và phí. |

Không áp dụng cùng một định nghĩa “thành công” cho mọi kênh. Ví dụ, thẻ authorization thành công chỉ có thể là khoản giữ; chuyển tiền liên ngân hàng submitted chưa chắc đã settlement; ATM báo dispense thành công cần đối chiếu tiền thực chi và quyết toán thiết bị.

## 24. Xử lý chênh lệch và phân công trách nhiệm

Mỗi chênh lệch phải được tạo thành một mục ngoại lệ có người chịu trách nhiệm, thời hạn và kết quả cần đạt.

| Loại ngoại lệ | Đơn vị thường phối hợp | Hướng xử lý |
|---|---|---|
| Thiếu file/dòng | Vận hành kênh, đối tác | Yêu cầu gửi lại/tra soát cùng mã gốc; kiểm tra batch version. |
| Trùng lệnh/ghi nợ | Vận hành thanh toán, tài khoản, fraud nếu liên quan | Xác minh retry hay hai chỉ thị; đảo/hoàn nếu ghi nợ trùng có căn cứ. |
| Lệch số tiền | Thanh toán, kế toán, đối tác | So sánh từng dòng, phí, FX và bút toán. |
| Sai tài khoản | Vận hành tài khoản, thanh toán, pháp chế theo trường hợp | Tra soát người nhận; xử lý thu hồi/điều chỉnh theo thẩm quyền. |
| Clearing chưa khớp | Thanh toán, ngân hàng đại lý | Tra cứu network reference và settlement statement. |
| Subledger lệch GL | Kế toán, vận hành hệ thống sổ phụ | Xác định bút toán thiếu/trùng, tài khoản sai và kỳ ghi sổ. |
| Return chưa phân bổ | Thanh toán, kế toán, chăm sóc khách hàng | Ghép return với giao dịch gốc và ghi có đúng đối tượng. |
| Sai ngày giá trị | Sản phẩm, kế toán, vận hành | Kiểm tra quy tắc value date, tính lại lãi/phí nếu cần. |

Không bù trừ một chênh lệch với giao dịch không liên quan chỉ để tổng về 0. Không sửa trực tiếp số dư; mọi điều chỉnh phải qua bút toán có tham chiếu, lý do và phê duyệt.

## 25. Trạng thái đối soát và điều kiện đóng ngoại lệ

| Trạng thái | Ý nghĩa |
|---|---|
| Matched | Số lượng, số tiền và chi tiết giao dịch khớp theo phạm vi. |
| Matched with explained difference | Có chênh lệch được giải thích bằng phí/FX/rounding/settlement timing theo quy tắc và có bằng chứng. |
| Unmatched | Chưa ghép được giao dịch hoặc thiếu dữ liệu. |
| Amount mismatch | Ghép được mã nhưng số tiền/đồng tiền/phí không khớp. |
| Count mismatch | Số lượng chỉ thị khác nhau. |
| Status mismatch | Hai bên có trạng thái khác nhau. |
| Duplicate suspected | Có dấu hiệu trùng nhưng chưa kết luận retry hay lệnh độc lập. |
| Pending partner response | Đang chờ phản hồi đối tác/ngân hàng nhận. |
| Adjusted | Đã có bút toán điều chỉnh hợp lệ và tham chiếu. |
| Closed | Đã có kết luận, bằng chứng và phê duyệt đóng. |

Một ngoại lệ chỉ được đóng khi có kết luận, bằng chứng, bút toán/điều chỉnh nếu cần, người phê duyệt và thông báo phù hợp. “Đã gửi email cho đối tác” hoặc “đã tạo ticket” chưa phải điều kiện đóng.

## 26. Đối soát khi tải cao và nhiều giao dịch đồng thời

Cuối ngày hoặc lúc chạy file lương/thu hộ, số lượng giao dịch lớn và nhiều trạng thái cập nhật đồng thời. Đối soát phải có độ trễ mục tiêu nhưng không được đánh đổi tính đúng của số dư hoặc làm mất dấu giao dịch.

Yêu cầu nghiệp vụ cần bảo đảm:

- Mỗi chỉ thị có định danh gốc ổn định; mọi retry, thông điệp, bút toán và phản hồi liên kết về chỉ thị đó.
- Control count và control amount được chốt theo batch ID, đồng tiền, ngày nghiệp vụ, cut-off và phiên bản file.
- Các trạng thái pending/settled/returned/rejected được tính theo cùng snapshot và quy tắc phân loại loại trừ lẫn nhau.
- Đối soát từng giao dịch có thể chạy tăng dần khi nhận sự kiện mới, nhưng phải tái lập được kết quả tại snapshot trước đó.
- Giao dịch ghi nợ và ghi có phải được kiểm soát để không có một vế bị nhân đôi hoặc mất vế đối ứng.
- Hai lệnh độc lập cùng tài khoản phải kiểm tra số dư/hạn mức sau giao dịch trước; không dùng snapshot cũ để chấp nhận vượt số dư.
- Retry cùng mã không làm tăng count, gross amount, số bút toán, phí hoặc số tiền giữ lần thứ hai.
- Khi file được gửi lại, hệ thống phải nhận diện batch/file version và chỉ xử lý phần mới được phép.
- Return/adjustment đến muộn phải cập nhật trạng thái mới nhưng vẫn giữ lịch sử settlement ban đầu.
- Mục tiêu p95/p99 cần quy định cho nhận file, xác nhận count/amount, ghép giao dịch, cập nhật trạng thái, truy vấn ngoại lệ và xuất báo cáo.
- Khi trạng thái chưa rõ do timeout, không tự chuyển thành rejected hoặc settled; phải truy vấn mã gốc và phản hồi đối tác.
- Báo cáo phải phân biệt số liệu đã xác nhận với số liệu tạm thời đang chờ clearing/đối tác.
- Tổng sổ phụ, GL, clearing và nostro phải đối chiếu được sau mỗi chu kỳ; sai lệch được đưa vào suspense/exception có owner.

Ví dụ: batch 10.000 lệnh được nhận trong 20 giây. Mục tiêu p95 xác nhận tiếp nhận có thể được quy định riêng với mục tiêu p95 đối soát settlement. Nếu 3 lệnh timeout sau khi ghi nợ, hệ thống phải giữ chúng ở trạng thái unknown và truy vấn mã gốc; không gửi lại bằng mã mới để đạt đủ 10.000 dòng thành công.

## 27. Giao dịch chưa rõ kết quả và đối soát cuối ngày

Giao dịch chưa rõ kết quả thường xuất hiện khi ngân hàng đã gửi thông điệp nhưng mất phản hồi, file đối tác chưa về hoặc trạng thái giữa hệ thống tài khoản và clearing chưa đồng bộ.

Đối chiếu tối thiểu:

1. Batch ID/file version, ngày nghiệp vụ, đồng tiền và control total.
2. Instruction ID, Request ID/idempotency key và Transaction ID gốc.
3. Số lượng thông điệp gửi/nhận và các lần retry.
4. Số tiền gốc, phí, tỷ giá, số tiền ghi nợ/ghi có và return.
5. Tài khoản nguồn/đích, số dư trước/sau và khoản hold/reservation.
6. Trạng thái ở ngân hàng gửi, clearing/network, ngân hàng nhận và tài khoản khách hàng.
7. Posting/Journal ID, tài khoản Nợ/Có, clearing/nostro và ngày giá trị.
8. Sự kiện settlement, return, reversal hoặc refund có tham chiếu gốc.
9. Số lượng và tổng tiền theo trạng thái tại cùng snapshot.
10. Các lệnh độc lập khác trên cùng tài khoản và thứ tự ghi nhận số dư.
11. Mã ngoại lệ, đơn vị xử lý, phản hồi đối tác và thời hạn tiếp theo.

Sai lệch cần phát hiện:

- File control total khớp nhưng thiếu một chỉ thị và thừa một chỉ thị khác.
- Count và amount khớp nhưng số tiền bị gán nhầm giữa hai Instruction ID.
- Retry tạo thêm chỉ thị/bút toán/hold.
- Hai lệnh hợp lệ độc lập bị gộp do cùng tài khoản, người nhận và số tiền.
- Một giao dịch được tính hai lần trong nhóm settled và returned ở cùng snapshot.
- Tổng gross bị so với net sau phí hoặc sau return mà không có điều chỉnh.
- Một leg trong quan hệ 1:n bị thiếu hoặc tổng leg không bằng chỉ thị gốc.
- Nhiều chỉ thị trong quan hệ n:1 không được phân bổ về từng mã gốc.
- Giao dịch ghi nợ khách hàng nhưng thiếu clearing/settlement reference.
- Return được chấp thuận nhưng tiền chưa thực nhận/ghi có.
- Số dư khả dụng trừ hold hai lần hoặc không giải phóng hold hết hạn.
- Subledger/GL/nostro không khớp nhưng bị bù trừ bằng giao dịch không liên quan.

Nếu trạng thái chưa rõ, để ngoại lệ ở trạng thái pending investigation; không tự kết luận thành công/thất bại. Tra cứu theo mã gốc, đối chiếu sổ tài khoản và clearing trước khi gửi lại. Nếu phải điều chỉnh, tạo bút toán có tham chiếu, người lập/duyệt và lý do; không sửa trực tiếp số dư.

## 28. Danh sách kiểm tra đối soát

Trước khi xác nhận một batch hoặc chu kỳ đã đối soát, kiểm tra:

1. Hai bên dùng cùng ngày nghiệp vụ, cut-off, múi giờ, đồng tiền và phiên bản file chưa?
2. Batch ID và Instruction ID có duy nhất không?
3. Tổng số dòng detail có khớp trailer/control count không?
4. Tổng tiền theo từng đồng tiền có khớp control amount không?
5. Các trạng thái tại snapshot có loại trừ lẫn nhau và cộng đủ về tổng chỉ thị không?
6. Mọi chỉ thị đã được ghép bằng khóa gốc hoặc có lý do unmatched chưa?
7. Số tiền, tài khoản nguồn/đích, người nhận và ngày giá trị có khớp từng dòng không?
8. Phí, thuế, FX và làm tròn có tách đúng không?
9. Mọi lệnh đã ghi sổ có đủ tập bút toán theo sơ đồ kế toán không?
10. Tổng ghi nợ/ghi có và số dư cuối có khớp phương trình biến động không?
11. Clearing/nostro/settlement có khớp sao kê và phản hồi đối tác không?
12. Retry cùng mã đã được tính một lần chưa; hai lệnh độc lập có được giữ riêng chưa?
13. Return/reversal/refund có tham chiếu giao dịch gốc và được tính đúng gross/net chưa?
14. Các khoản pending/unknown có hold, owner và SLA rõ không?
15. Chênh lệch đã có mã ngoại lệ, nguyên nhân, hành động và phê duyệt chưa?

## 29. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí dưới đây xác nhận đối soát có thể phát hiện sai lệch ở cấp số lượng, tổng tiền, từng giao dịch và số dư kế toán.

| Mã | Điều kiện kiểm tra | Kết quả được chấp nhận |
|---|---|---|
| AC-01 | Nhận file/batch đối tác. | Lưu Batch ID, file version, ngày nghiệp vụ, đồng tiền và timestamp. |
| AC-02 | Kiểm tra control count. | Số detail khớp trailer; chênh lệch được chỉ ra theo mã dòng. |
| AC-03 | Kiểm tra control amount. | Tổng detail khớp control amount theo từng đồng tiền. |
| AC-04 | Phân loại trạng thái tại snapshot. | Count và amount settled/pending/rejected/returned/cancelled cộng đủ về tổng chỉ thị, không đếm trùng. |
| AC-05 | Đối soát từng Instruction ID. | Ghép đúng mã gốc, tài khoản, người nhận, số tiền, đồng tiền và ngày. |
| AC-06 | Khóa ghép chính bị thiếu. | Đưa vào unmatched/điều tra; không tự ghép chỉ bằng số tiền và thời gian. |
| AC-07 | Quan hệ 1:n. | Tổng các leg khớp chỉ thị gốc theo quy tắc; từng leg có tham chiếu. |
| AC-08 | Quan hệ n:1. | Settlement tổng được phân bổ về từng chỉ thị; không mất dấu từng lệnh. |
| AC-09 | Số lượng khớp nhưng số tiền từng dòng hoán đổi. | Phát hiện mismatch ở cấp giao dịch dù tổng chung khớp. |
| AC-10 | Phí/thuế thu riêng. | Tách tiền gốc và phí; tổng ghi nợ khách hàng khớp điều khoản. |
| AC-11 | FX và làm tròn. | Đúng tỷ giá, thời điểm, đồng tiền, phương pháp làm tròn và dung sai đã quy định. |
| AC-12 | Chuyển tiền nội bộ. | Một chỉ thị có đủ vế Nợ/Có đúng tài khoản và số tiền. |
| AC-13 | Chuyển tiền liên ngân hàng. | Đối chiếu customer debit, clearing, settlement và return theo mã tham chiếu. |
| AC-14 | Đối chiếu biến động số dư. | Số dư đầu + ghi có - ghi nợ + điều chỉnh khớp số dư cuối; available balance tính hold đúng một lần. |
| AC-15 | Subledger với GL. | Tổng theo đồng tiền/tài khoản kiểm soát khớp hoặc có ngoại lệ được giao owner. |
| AC-16 | Clearing/nostro. | Khớp thông điệp, sao kê và ngày settlement; khoản chờ có trạng thái/tuổi khoản. |
| AC-17 | Retry cùng chỉ thị. | Chỉ tính một chỉ thị, một lần ghi nợ và một bộ bút toán; trả trạng thái gốc. |
| AC-18 | Hai lệnh hợp lệ độc lập cùng tài khoản. | Hai mã/chỉ thị riêng; kiểm tra số dư/hạn mức sau lệnh trước và đối soát riêng. |
| AC-19 | Return/reversal. | Có tham chiếu giao dịch gốc; gross debit, return credit và net impact được báo riêng. |
| AC-20 | Gửi lại file/batch. | Nhận diện cùng batch/version; không xử lý lặp các chỉ thị đã ghi sổ. |
| AC-21 | Giao dịch pending/unknown. | Không tự kết luận; có truy vấn mã gốc, owner và SLA. |
| AC-22 | Tải cao. | Độ trễ p95/p99 đạt mục tiêu; count/amount và trạng thái vẫn nhất quán. |
| AC-23 | Timeout sau ghi nợ. | Tra cứu sổ tài khoản, clearing và đối tác trước khi retry; không ghi nợ lần hai. |
| AC-24 | Đối soát cuối ngày. | Báo cáo có snapshot, control totals, matched/unmatched, chênh lệch và số dư liên quan. |
| AC-25 | Đóng ngoại lệ. | Có nguyên nhân, bằng chứng, bút toán điều chỉnh nếu cần, người duyệt và kết quả cuối. |

Một batch chỉ được xác nhận đối soát khi số lượng chỉ thị, tổng tiền theo trạng thái và từng giao dịch đều khớp trong cùng phạm vi; các bút toán liên quan giải thích được biến động số dư; clearing/GL/nostro được đối chiếu; các ngoại lệ còn lại có trạng thái và người chịu trách nhiệm. Count và total khớp không thay thế kiểm tra từng dòng. Retry cùng mã chỉ đại diện một ý định và không tạo ghi nợ lần hai; hai chỉ thị độc lập phải được tính và ghi nhận riêng. Khi kết quả chưa rõ, phải truy vấn mã gốc, tài khoản, clearing, ngày giá trị và bút toán trước khi gửi lại hoặc điều chỉnh.
