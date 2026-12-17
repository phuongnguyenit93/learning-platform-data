# Dữ liệu đối soát trùng, thiếu hoặc đến khác thứ tự

## 1. Mục tiêu nghiệp vụ

Trong ngân hàng, một giao dịch có thể để lại nhiều dấu vết: chỉ thị trên kênh, giao dịch tại core banking, bút toán sổ phụ, bút toán sổ cái, thông điệp clearing, kết quả settlement, sao kê nostro, callback đối tác và thông báo khách hàng. Các bản ghi không nhất thiết xuất hiện cùng thời điểm hoặc theo cùng thứ tự. Đối soát phải xác định chúng có cùng mô tả một sự kiện tài chính hay không, sự kiện đã đi đến bước nào và số dư thực tế đã thay đổi bao nhiêu.

Ba nhóm sai lệch trọng tâm:

- **Dữ liệu trùng:** một bản tin được gửi/nhận nhiều lần, một chỉ thị tạo nhiều bản ghi, một journal bị ghi lặp hoặc hai giao dịch độc lập bị nhận diện nhầm là một.
- **Dữ liệu thiếu:** một nguồn có bản ghi nhưng nguồn đối chiếu chưa có; có thể do độ trễ, cutoff, lỗi truyền, từ chối, chưa ghi sổ hoặc thất lạc dữ liệu.
- **Dữ liệu đến khác thứ tự:** sự kiện sau đến trước sự kiện trước, callback bị trễ, settlement đến trước báo cáo giao dịch, reversal đến sau capture hoặc batch và giao dịch trực tuyến cập nhật cùng một nghĩa vụ.

Đối soát không chỉ so tổng tiền. Phải xác định được giao dịch gốc, mã tham chiếu, bút toán Nợ/Có, trạng thái thanh toán, số dư sổ cái, số dư khả dụng, khoản giữ, phí, ngày hạch toán và ngày giá trị.

Các câu hỏi nghiệp vụ cần trả lời:

- Bản ghi nào thuộc cùng một chỉ thị và cùng một hiệu ứng tài chính?
- Một bản tin bị gửi lại có tạo thêm journal hoặc lệnh thanh toán không?
- Hai lệnh hợp lệ cùng số tiền trên một tài khoản có bị gộp nhầm không?
- Bản ghi thiếu là đang chờ trong SLA hay đã quá hạn cần tra soát?
- Sự kiện đến muộn có làm thay đổi trạng thái cuối cùng hoặc ngày hạch toán không?
- Bút toán đã ghi có khớp với dòng tiền clearing/settlement và sao kê đối tác không?
- Khi có bản ghi trùng, phải đảo phần nào và tài khoản trung gian còn số dư bao nhiêu?
- Khi dữ liệu chưa đủ để kết luận, tiền được giữ, ghi nhận qua tài khoản trung gian hay tiếp tục chờ?
- Trong tải cao, độ trễ đối soát, tính đúng số dư và cách xử lý giao dịch chưa rõ kết quả được kiểm soát thế nào?

Nội dung tập trung vào đối soát nghiệp vụ ngân hàng. Khóa đối chiếu, thời hạn chờ, cutoff, ngày giá trị và phương pháp xử lý phải theo sản phẩm, hợp đồng, quy tắc mạng thanh toán và chính sách kế toán của ngân hàng. Số tiền và SLA trong ví dụ là giả định minh họa.

## 2. Đối soát giữa những lớp dữ liệu nào?

| Cặp dữ liệu | Mục đích đối soát | Sai lệch thường gặp |
|---|---|---|
| Kênh giao dịch ↔ Core banking | Xác nhận chỉ thị đã được ngân hàng tiếp nhận và xử lý đúng | Kênh báo thành công nhưng core chưa có giao dịch |
| Core banking ↔ Sổ phụ khách hàng | Kiểm tra giao dịch và số dư chi tiết của khách | Trạng thái giao dịch khác bút toán/số dư |
| Sổ phụ ↔ Sổ cái GL | Đảm bảo tổng số dư khách khớp nghĩa vụ tiền gửi trên GL | Thiếu journal tổng hợp, mapping sai, ghi trùng |
| Core/payment hub ↔ Switch/mạng thanh toán | Xác nhận lệnh gửi/nhận và kết quả mạng | Thiếu ACK, duplicate message, trạng thái không khớp |
| Clearing ↔ Settlement | Kiểm tra nghĩa vụ đã được quyết toán | Clearing báo hoàn tất nhưng tiền chưa vào/ra |
| Settlement ↔ Sao kê nostro/vostro | Xác nhận dòng tiền thực tế tại ngân hàng đối tác | Chênh lệch ngày giá trị, phí, thiếu dòng sao kê |
| Batch ↔ Giao dịch trực tuyến | Tránh thu/trừ cùng nghĩa vụ hai lần | Batch và lệnh khách cùng thu một kỳ trả nợ |
| Bút toán ↔ Thông báo khách hàng | Đảm bảo nội dung thông báo đúng trạng thái tài chính | Thông báo ghi Nợ nhưng không có journal |
| Hold ↔ Capture/Release | Đảm bảo khoản giữ được chuyển đổi đúng | Hold còn nguyên sau posting hoặc release hai lần |

Một giao dịch có thể khớp ở một cặp nhưng chưa khớp ở cặp khác. Ví dụ core đã ghi Nợ và tạo payable clearing, nhưng settlement chưa xảy ra. Đây là khoản phải trả đang chờ, không nhất thiết là lỗi. Đối soát phải phân loại theo trạng thái và thời hạn thay vì gắn mọi khoản chưa khớp là thất bại.

## 3. Các mã nhận diện phải phân biệt

Một luồng thanh toán thường có nhiều mã, mỗi mã có phạm vi riêng:

| Mã | Ý nghĩa |
|---|---|
| Customer Request ID | Mã chỉ thị do kênh/khách hàng tạo |
| Idempotency Key | Khóa nhận diện một chỉ thị khi gửi lại |
| Bank Transaction ID | Mã giao dịch do ngân hàng tạo |
| Event/Message ID | Mã một sự kiện hoặc một bản tin truyền đi |
| Journal/Posting ID | Mã bút toán ghi sổ |
| Network/Clearing Reference | Mã tham chiếu trên mạng thanh toán |
| Settlement Reference | Mã dòng tiền/đợt quyết toán |
| Original Transaction ID | Mã giao dịch gốc được dẫn chiếu bởi reversal/return/refund |
| Batch ID/Sequence | Mã batch và số thứ tự từng dòng |
| Notice ID | Mã thông báo gửi khách/đối tác |

Không dùng một mã duy nhất thay cho tất cả. Một chỉ thị có thể tạo nhiều sự kiện và nhiều journal hợp lệ; một message có thể được truyền lại nhiều lần nhưng chỉ được tạo một hiệu ứng nghiệp vụ.

Khi đối soát, ưu tiên khóa định danh chính thức từ luồng nghiệp vụ và mạng thanh toán. Các trường như tài khoản, số tiền, đồng tiền, người thụ hưởng và thời điểm chỉ là tiêu chí hỗ trợ hoặc phát hiện ứng viên; không tự thay thế mã tham chiếu.

## 4. Phân loại dữ liệu trùng

### 4.1. Bản tin truyền lại (duplicate message)

Một message được gửi lại do timeout, retry, callback lặp hoặc cơ chế truyền tin. Nếu message mang cùng ID/sự kiện gốc, ngân hàng ghi nhận lần nhận bổ sung nhưng không tạo lại hiệu ứng tài chính.

Ví dụ ngân hàng đã xử lý message thanh toán MSG-100, gửi ACK nhưng ACK bị mất. Đối tác gửi lại MSG-100. Ngân hàng trả lại kết quả đã lưu của message gốc, không ghi Nợ khách hàng lần nữa.

### 4.2. Bản ghi kỹ thuật trùng

Một bản ghi bị nạp hai lần vào bảng dữ liệu/báo cáo nhưng chỉ có một journal và một dòng tiền. Cần sửa dữ liệu đối soát hoặc pipeline báo cáo; không tạo bút toán tài chính nếu sổ cái không bị ghi trùng.

### 4.3. Chỉ thị nghiệp vụ bị xử lý trùng

Một ý định của khách tạo ra hai giao dịch ngân hàng hoặc hai lệnh thanh toán. Đây là lỗi có tác động tài chính:

- Khách có thể bị ghi Nợ hai lần.
- Payable clearing có thể tăng hai lần.
- Đối tác có thể settlement hai lần.
- Người nhận có thể được ghi Có hai lần.

Phải xác định giao dịch nào là bản gốc, giao dịch nào là bản ghi trùng và trạng thái tiền đã đi đến đâu trước khi đảo/thu hồi.

### 4.4. Hai giao dịch độc lập giống nhau

Hai lệnh hợp lệ có thể cùng tài khoản nguồn, người thụ hưởng, số tiền, đồng tiền, nội dung thanh toán tương tự và thời điểm cách nhau rất ngắn. Nếu khách có hai chỉ thị riêng, xác thực riêng và hai mã giao dịch độc lập, đó có thể là hai giao dịch hợp lệ. Không tự động gộp hoặc chặn chỉ vì các trường giống nhau.

### 4.5. Bản ghi trùng do nhiều nguồn tổng hợp

Một báo cáo có thể chứa cả bản tin từ switch và bản ghi từ core cho cùng giao dịch. Trước khi cộng tổng, phải xác định hai dòng là hai góc nhìn của một giao dịch hay hai hiệu ứng tài chính khác nhau. Không cộng tất cả bản ghi kỹ thuật thành tổng giao dịch.

## 5. Phân biệt retry với hai lệnh hợp lệ cùng trừ tiền

### 5.1. Một chỉ thị bị gửi lại

Khách A tạo lệnh TR-501 chuyển 5.000.000 VND. Ngân hàng đã ghi Nợ A và gửi lệnh clearing nhưng kênh timeout. Ứng dụng gửi lại cùng idempotency key hoặc cùng chỉ thị gốc.

Kết quả đúng:

- Tra cứu chỉ thị TR-501.
- Trả trạng thái hiện tại của giao dịch gốc.
- Không tạo thêm Bank Transaction ID cho một hiệu ứng tài chính mới.
- Không ghi Nợ A lần hai.
- Không tạo thêm payable clearing.
- Không gửi lệnh thanh toán mới.
- Không thu phí lần hai cho cùng sự kiện nếu biểu phí không quy định.

### 5.2. Hai lệnh độc lập

Khách A xác nhận hai lệnh riêng:

- TR-502: chuyển 5.000.000 VND cho nhà cung cấp X.
- TR-503: chuyển 5.000.000 VND cho nhà cung cấp Y.

Hai chỉ thị có xác thực riêng và hai tham chiếu riêng. Nếu đủ số dư/hạn mức và được chấp nhận, ngân hàng ghi Nợ tổng cộng 10.000.000 VND và theo dõi hai nghĩa vụ thanh toán riêng.

### 5.3. Hai mã khác nhau nhưng cùng một ý định

Một kênh có thể tạo mã mới khi retry hoặc khách có thể chuyển sang kênh khác sau timeout. Hai mã khác nhau không tự chứng minh hai chỉ thị độc lập. Cần đối chiếu mã chỉ thị/idempotency gốc, nội dung xác nhận của khách, OTP/chữ ký/sinh trắc học hoặc bằng chứng ủy quyền, thời điểm và kênh khởi tạo, người thụ hưởng, tài khoản, số tiền, đồng tiền, mã giao dịch core và mã clearing, các journal Nợ/Có và dòng tiền settlement.

Nếu không đủ bằng chứng để kết luận, giữ trạng thái tra soát và không tạo thêm hiệu ứng tài chính.

### 5.4. Bảng phân biệt

| Tiêu chí | Retry cùng chỉ thị | Hai lệnh hợp lệ |
|---|---|---|
| Ý định khách hàng | Một chỉ thị | Hai chỉ thị riêng |
| Xác thực | Một lần xác nhận gốc | Hai lần xác nhận riêng |
| Khóa gốc | Cùng idempotency key hoặc liên kết cùng chỉ thị | Mỗi lệnh có khóa riêng |
| Message | Có thể nhiều lần truyền | Mỗi lệnh có message/transaction reference riêng |
| Journal Nợ | Một hiệu ứng tài chính | Hai hiệu ứng nếu cả hai hợp lệ |
| Clearing | Một nghĩa vụ thanh toán | Hai nghĩa vụ thanh toán |
| Kết quả retry | Trả trạng thái gốc | Không gộp hai lệnh |

Không phân loại bằng riêng số tiền, tài khoản hoặc khoảng cách thời gian. Phải chứng minh quan hệ giữa chỉ thị, xác thực, journal và dòng tiền.

## 6. Phân loại dữ liệu thiếu

### 6.1. Thiếu tạm thời do độ trễ

Một nguồn đã ghi nhận giao dịch nhưng nguồn đối chiếu chưa cập nhật do thời gian truyền, xử lý batch, clearing hoặc sao kê. Trường hợp này vẫn trong SLA/expected window và được theo dõi ở trạng thái pending.

### 6.2. Thiếu do bị từ chối

Kênh đã gửi yêu cầu nhưng core/payment hub từ chối. Phải có kết quả reject hoặc lý do từ chối. Không tìm thấy journal là đúng nếu giao dịch bị từ chối trước khi ghi sổ.

### 6.3. Thiếu do giao dịch chưa đến bước ghi sổ

Yêu cầu đã tiếp nhận nhưng đang chờ xác thực, phê duyệt, đủ số dư hoặc cutoff. Không kết luận thiếu bút toán khi điều kiện ghi sổ chưa đạt.

### 6.4. Thiếu bản ghi tài chính

Một hệ thống báo giao dịch đã ghi Nợ/ghi Có nhưng sổ phụ hoặc GL không có journal tương ứng. Đây là ngoại lệ cần ưu tiên vì có thể làm sai số dư hoặc mất dấu vết kế toán.

### 6.5. Thiếu bản ghi thanh toán

Core đã ghi Nợ khách và tạo payable nhưng không có message/clearing reference, hoặc clearing báo đã gửi nhưng đối tác không nhận được. Cần tra cứu mã lệnh gốc, hàng đợi gửi, ACK và sao kê.

### 6.6. Thiếu dòng sao kê

Settlement/nostro được đối tác báo đã hoàn tất nhưng sao kê chưa có dòng tương ứng, hoặc ngược lại. Có thể do thời điểm lập sao kê, múi giờ, phí gộp hoặc tham chiếu khác. Không tất toán tài khoản trung gian chỉ từ một tổng số không có căn cứ giao dịch.

### 6.7. Thiếu thông báo

Journal đã ghi nhưng SMS/push/callback chưa được gửi hoặc chưa giao thành công. Đây là lỗi thông báo, không phải lý do ghi sổ lại. Gửi lại thông báo theo cùng sự kiện và mã giao dịch.

## 7. Phân loại dữ liệu đến khác thứ tự

### 7.1. Event time và processing time

- **Event time:** thời điểm nghiệp vụ thực sự xảy ra theo nguồn phát sinh.
- **Processing/received time:** thời điểm hệ thống đối soát nhận hoặc xử lý bản tin.

Một settlement có event time trước nhưng được nhận sau callback; một return có thể đến sau khi giao dịch gốc đã được ghi nhận hoàn tất. Không chỉ sắp xếp theo thời gian hệ thống nhận bản tin để quyết định trạng thái.

### 7.2. Thứ tự nghiệp vụ

Ví dụ luồng chuyển tiền:

~~~text
Instruction -> Validation -> Approval -> Hold (if applicable)
            -> Debit Posting -> Clearing -> Settlement
            -> Credit Confirmation -> Final Status
~~~

Đối với thẻ:

~~~text
Authorization/Hold -> Capture/Presentment -> Posting
                   -> Clearing/Settlement
                   -> Reversal or Refund (if applicable)
~~~

Chuỗi thực tế có thể khác theo mạng và sản phẩm. Một event đến muộn không được làm lùi trạng thái giao dịch nếu nó đã bị thay thế bởi một sự kiện hợp lệ mới hơn.

### 7.3. Reversal đến sau capture

Nếu capture đã được ghi sổ và reversal đến sau:

- Kiểm tra reversal có tham chiếu đúng authorization/capture không.
- Xác định reversal toàn bộ hay một phần.
- Kiểm tra giao dịch đã settlement chưa.
- Tạo bút toán đảo/điều chỉnh phù hợp.
- Không xóa journal capture.

Nếu authorization message đến muộn sau khi hold đã hết hạn hoặc đã được giải phóng, không tự tạo hold mới nếu sự kiện đã hết hiệu lực theo quy tắc. Phải tra cứu chuỗi sự kiện và trạng thái gốc.

### 7.4. Callback đến trước bản tin gốc

Đối tác có thể gửi callback kết quả trước khi hệ thống nội bộ nhận được bản tin yêu cầu do khác thứ tự truyền. Callback phải được lưu ở trạng thái chưa ghép (unmatched/pending correlation), sau đó liên kết khi bản tin gốc đến. Không tạo giao dịch tài chính mới chỉ từ callback không xác định được yêu cầu.

### 7.5. Batch đến sau giao dịch trực tuyến

Batch thu nợ hoặc thanh toán có thể chứa một nghĩa vụ đã được khách thanh toán trực tuyến trước đó. Cần đối chiếu mã nghĩa vụ/kỳ thanh toán, không chỉ số tiền. Nếu nghĩa vụ đã được tất toán, dòng batch phải được loại hoặc xử lý theo quy tắc; không thu lần hai.

## 8. Quy tắc ghép bản ghi (matching)

### 8.1. Ghép chính xác

Ưu tiên ghép bằng mã tham chiếu chính thức: Bank Transaction ID, Original Transaction ID, Network/Clearing Reference, Journal ID, Settlement Reference, Batch ID và sequence.

Nếu hai hệ thống có mã khác nhau, cần bảng liên kết/correlation được tạo tại bước chuyển giao. Không tự suy ra mã bằng cách ghép chuỗi hoặc cắt ký tự nếu không có quy tắc được phê duyệt.

### 8.2. Ghép theo tổ hợp trường

Khi thiếu mã tham chiếu, có thể tạo danh sách ứng viên dựa trên tài khoản nguồn/đích, số tiền và đồng tiền, người thụ hưởng/đối tác, ngày giao dịch/ngày giá trị, khoảng thời gian, nội dung thanh toán, kênh và loại giao dịch.

Ghép theo tổ hợp trường chỉ tạo ứng viên để kiểm tra, không tự động xác nhận cùng giao dịch nếu có nguy cơ nhầm hai lệnh hợp lệ giống nhau.

### 8.3. Mức độ khớp

| Mức | Điều kiện | Hành động |
|---|---|---|
| Exact Match | Mã gốc và các trường tài chính khớp | Tự động ghép nếu quy tắc cho phép |
| Strong Match | Thiếu một mã nhưng tổ hợp tham chiếu/đối tác/số tiền/ngày khớp duy nhất | Ghép theo quy tắc và lưu bằng chứng |
| Candidate Match | Có nhiều ứng viên hoặc thiếu trường trọng yếu | Đưa vào hàng đợi kiểm tra |
| Mismatch | Mâu thuẫn số tiền, đồng tiền, tài khoản hoặc trạng thái | Không ghép; mở ngoại lệ |
| Unmatched | Không tìm thấy bản ghi đối ứng | Chờ trong SLA rồi tra soát |

### 8.4. Sai khác được phép

Một số khác biệt có thể hợp lệ: phí bị khấu trừ ở ngân hàng trung gian, tỷ giá quy đổi, ngày hạch toán khác ngày giá trị, số tiền capture khác authorization, settlement một phần hoặc tên người thụ hưởng được viết tắt theo thông điệp.

Phải có quy tắc dung sai theo từng trường và từng sản phẩm. Không dùng một mức dung sai số tiền chung cho mọi đồng tiền và luồng thanh toán.

## 9. Dữ liệu tối thiểu phục vụ đối soát

| Nhóm | Trường cần có |
|---|---|
| Nhận diện | Request ID, Bank Transaction ID, Event ID, Journal ID |
| Tham chiếu | Original ID, Network Reference, Settlement Reference, Batch ID |
| Tài khoản | Tài khoản nguồn/đích, CIF, tài khoản trung gian |
| Tài chính | Số tiền, đồng tiền, phí, tỷ giá, số tiền settlement |
| Thời gian | Event time, received time, posting time, value date, settlement date |
| Trạng thái | Accepted, Pending, Posted, Settled, Rejected, Returned, Reversed |
| Kênh/đối tác | Channel, switch, ngân hàng gửi/nhận, đơn vị chấp nhận |
| Số dư | Ledger balance, available balance, hold amount trước/sau |
| Kiểm soát | Người lập/duyệt, lý do điều chỉnh, dấu vết phê duyệt |
| Đối soát | Match status, mismatch code, aging, case owner |

Thiếu một trường không phải lúc nào cũng làm giao dịch vô hiệu, nhưng phải xác định trường đó có cần thiết cho việc nhận diện, ghi sổ hoặc kiểm toán không. Với giao dịch tài chính không thể ghép an toàn, không tự động ghi Có/Ghi Nợ tài khoản khách hàng chỉ bằng suy đoán.

## 10. Trạng thái đối soát và trạng thái tài chính

Hai loại trạng thái cần được theo dõi riêng:

| Trạng thái đối soát | Ý nghĩa |
|---|---|
| Not Started | Chưa chạy đối soát |
| Matched | Đã ghép đủ bản ghi theo quy tắc |
| Matched with Tolerance | Khớp theo dung sai được phê duyệt |
| Pending Window | Đang chờ nguồn đối chiếu trong SLA |
| Unmatched | Chưa tìm được bản ghi đối ứng |
| Duplicate Candidate | Có dấu hiệu trùng, chưa kết luận |
| Confirmed Duplicate | Đã xác nhận trùng |
| Out of Order | Bản tin đến sai thứ tự dự kiến |
| Amount Mismatch | Sai số tiền |
| Account Mismatch | Sai tài khoản |
| Date/Value Mismatch | Sai ngày hạch toán/ngày giá trị |
| Status Mismatch | Trạng thái hai nguồn không khớp |
| Under Investigation | Đang tra soát |
| Resolved | Đã xử lý và có bằng chứng |

Trạng thái tài chính như Posted, Settled, Returned hoặc Reversed không bị thay bằng trạng thái đối soát. Một giao dịch có thể đã Settled nhưng đang Unmatched do thiếu dòng sao kê; hoặc đã Matched ở cấp message nhưng vẫn Pending Settlement.

## 11. Xử lý dữ liệu trùng theo trạng thái tiền

### 11.1. Trùng message, chưa có journal trùng

Trả lại ACK/kết quả gốc; không tạo bút toán mới. Ghi nhận số lần nhận message và dấu vết để theo dõi.

### 11.2. Trùng journal nhưng chưa gửi clearing lần hai

Nếu hai journal ghi Nợ khách cho cùng một chỉ thị, nhưng chỉ một lệnh clearing đã gửi:

- Xác định journal gốc và journal thừa.
- Kiểm tra số dư khách và tài khoản payable.
- Tạo bút toán đảo journal thừa theo thẩm quyền.
- Giữ nguyên journal gốc.
- Đối chiếu lại số dư sổ phụ và GL.

Ví dụ journal thừa đã ghi:

~~~text
Nợ  Tiền gửi khách hàng A                 5.000.000
Có  Phải trả thanh toán liên ngân hàng     5.000.000
~~~

Nếu khoản payable thừa chưa được thanh toán ra ngoài, bút toán đảo minh họa:

~~~text
Nợ  Phải trả thanh toán liên ngân hàng     5.000.000
Có  Tiền gửi khách hàng A                 5.000.000
~~~

Sau đảo, chỉ còn một hiệu ứng ghi Nợ khách và một khoản payable hợp lệ.

### 11.3. Trùng journal và đã settlement hai lần

Nếu hai lệnh đã đi ra và cả hai đã settlement, không thể chỉ đảo payable nội bộ để xóa khoản tiền đã chuyển. Cần tra cứu hai settlement reference, xác định ngân hàng nhận đã ghi Có một hay hai lần, khởi tạo quy trình recall/return/thu hồi theo quy tắc thanh toán, theo dõi khoản phải thu/tiền chờ thu hồi và chỉ hoàn khách theo quyết định/căn cứ phù hợp. Không ghi nhận thu hồi thành công trước khi tiền thực sự về hoặc có căn cứ kế toán.

### 11.4. Trùng ghi Có người nhận

Nếu người nhận được ghi Có hai lần cho một chỉ thị:

- Xác định khoản ghi Có thừa còn khả dụng hay đã được sử dụng.
- Kiểm tra quyền thu hồi theo hợp đồng/quy định.
- Ghi nhận khoản phải thu/thu hồi theo quy trình.
- Không tự ý ghi Nợ tài khoản người nhận nếu không có căn cứ.
- Lưu liên kết giữa bút toán ghi Có gốc và bút toán điều chỉnh.

## 12. Xử lý dữ liệu thiếu theo cặp nguồn

### 12.1. Có kênh, không có core

Tra cứu thời điểm ngân hàng tiếp nhận, mã yêu cầu, kết quả xác thực, queue và phản hồi. Có thể lệnh chưa tới core, bị từ chối trước khi tạo giao dịch hoặc đang chờ xử lý. Không ghi Nợ chỉ để khớp báo cáo kênh.

### 12.2. Có core, không có journal

Nếu core hiển thị Posted nhưng không có journal, kiểm tra sổ phụ, GL, mã posting và trạng thái commit. Nếu chưa có bút toán thực tế, không thông báo đã ghi sổ. Nếu journal đã commit nhưng báo cáo thiếu, xử lý lỗi dữ liệu báo cáo và giữ nguyên sổ cái.

### 12.3. Có journal, không có clearing

Với giao dịch liên ngân hàng, kiểm tra payable, outbox, message ID, ACK và queue. Nếu chưa gửi, tiếp tục theo cùng chỉ thị. Nếu đã gửi nhưng không có ACK, tra cứu đối tác bằng mã gốc trước khi gửi lại.

### 12.4. Có clearing, không có settlement

Xác định đang trong SLA, bị reject, pending hoặc mất phản hồi. Giữ payable/receivable theo bản chất; không tất toán chỉ vì clearing status đã đổi.

### 12.5. Có settlement, không có journal tất toán

Nếu sao kê/settlement xác nhận tiền đã vào/ra nhưng tài khoản trung gian chưa được tất toán:

- Xác minh đúng đồng tiền, đối tác, ngày giá trị và reference.
- Xác định journal tất toán còn thiếu.
- Lập bút toán theo quy trình có kiểm soát.
- Đối chiếu lại tài khoản nostro/vostro và clearing.

### 12.6. Có tiền vào, không có người hưởng

Ghi nhận vào tài khoản suspense/phải trả chưa xác định người hưởng theo sơ đồ kế toán. Tra soát để xác định chủ sở hữu hoặc trả lại theo quy tắc. Không ghi Có nhầm tài khoản gần giống.

### 12.7. Có journal, không có thông báo

Đây là thiếu thông báo. Gửi lại thông báo theo sự kiện gốc và cùng mã tham chiếu; không tạo journal hoặc giao dịch mới.

## 13. Xử lý dữ liệu đến khác thứ tự

### 13.1. Không chỉ sắp xếp theo thời gian nhận

Mỗi sự kiện nên lưu Event ID, Original transaction ID, event time tại nguồn, received/processing time, sequence/version nếu có, trạng thái trước và sau, tham chiếu đến sự kiện cha.

Khi nhận event muộn, kiểm tra nó có hợp lệ với trạng thái hiện tại không. Không áp dụng một event cũ để ghi đè trạng thái mới hơn.

### 13.2. Quy tắc chuyển trạng thái

Ví dụ giao dịch thẻ:

- Authorization tạo hold.
- Capture xác định số tiền cuối và chuyển hold thành ghi Nợ.
- Reversal hủy authorization hoặc đảo theo phạm vi được phép.
- Refund là giao dịch hoàn mới sau giao dịch mua.

Nếu capture đến trước authorization do khác thứ tự truyền, giữ capture ở trạng thái chờ ghép với reference gốc. Không tạo hold mới chỉ vì authorization chưa tới. Khi authorization đến, ghép theo mã tham chiếu và xử lý theo quy tắc mạng thẻ.

### 13.3. Sự kiện lặp và sự kiện mới

Hai event có nội dung giống nhau nhưng Event ID khác nhau có thể là hai sự kiện nghiệp vụ khác nhau. Hai event cùng Event ID là bản truyền lại nếu nguồn xác nhận cùng sự kiện. Cần dùng cả mã sự kiện, mã giao dịch gốc, loại event và sequence để kết luận.

### 13.4. Return đến sau khi giao dịch đã được đánh dấu hoàn tất

Nếu return hợp lệ đến sau:

- Cập nhật trạng thái tài chính theo sự kiện return mới.
- Giữ lịch sử trạng thái Settled trước đó.
- Tạo bút toán return/hoàn có tham chiếu giao dịch gốc.
- Cập nhật số dư và thông báo khách.
- Đưa vào đối soát ngày nhận return.

Không xóa trạng thái lịch sử hoặc sửa journal settlement cũ.

## 14. Bút toán và tác động số dư khi đối soát

### 14.1. Chuyển tiền ra đã ghi Nợ, chờ settlement

~~~text
Nợ  Tiền gửi khách hàng nguồn             5.000.000
Có  Phải trả thanh toán liên ngân hàng     5.000.000
~~~

Số dư sổ cái khách giảm 5 triệu; số dư khả dụng giảm theo bút toán Nợ. Payable còn 5 triệu cho đến khi settlement hoặc return được xử lý.

### 14.2. Settlement hoàn tất

~~~text
Nợ  Phải trả thanh toán liên ngân hàng     5.000.000
Có  Tài khoản thanh toán/nostro            5.000.000
~~~

Payable giảm; tài sản thanh toán giảm. Không phát sinh thêm một lần ghi Nợ khách.

### 14.3. Tiền đến chưa xác định người hưởng

~~~text
Nợ  Tài khoản thanh toán/nostro            5.000.000
Có  Tiền nhận chưa xác định người hưởng    5.000.000
~~~

Sau khi xác minh:

~~~text
Nợ  Tiền nhận chưa xác định người hưởng    5.000.000
Có  Tiền gửi khách hàng B                  5.000.000
~~~

Số dư khách B chỉ tăng khi đủ căn cứ ghi Có.

### 14.4. Return được nhận và hoàn cho khách nguồn

Khi nhận tiền return:

~~~text
Nợ  Tài khoản thanh toán/nostro            5.000.000
Có  Phải trả khoản return                  5.000.000
~~~

Khi hoàn cho khách:

~~~text
Nợ  Phải trả khoản return                  5.000.000
Có  Tiền gửi khách hàng nguồn              5.000.000
~~~

Nếu return message đến trước dòng sao kê, không mặc nhiên ghi nhận đã nhận tiền. Có thể theo dõi trạng thái return đang chờ hoặc phải thu theo chính sách; chỉ ghi nhận tài sản đã thu khi đủ bằng chứng.

### 14.5. Đảo một journal trùng chưa settlement

Đảo journal thừa theo bút toán đối ứng. Nếu payable đã được tạo nhưng chưa gửi/settle, giảm payable thừa và hoàn lại tiền gửi khách. Nếu đã settlement, phải theo dõi thu hồi tiền bên ngoài.

### 14.6. Hold và posting

Hold làm giảm số dư khả dụng nhưng chưa nhất thiết thay đổi sổ cái. Khi capture, ghi Nợ số tiền cuối và giải phóng phần hold tương ứng. Đối soát phải bảo đảm hold không còn treo sau khi đã capture/release đầy đủ.

## 15. Ví dụ tổng hợp 1: Bản tin chuyển tiền bị gửi lại

### 15.1. Dữ kiện

Khách A chuyển 5.000.000 VND đến ngân hàng Y. Kênh gửi request REQ-901; core tạo TX-901; journal J-901 ghi Nợ A và ghi Có payable; payment hub gửi NET-901. Phản hồi trên kênh timeout nên cùng request được gửi lại.

### 15.2. Dữ liệu nhận được

| Nguồn | Bản ghi |
|---|---|
| Kênh | REQ-901, gửi lần 1 |
| Core | TX-901, Posted |
| GL/sub-ledger | J-901, Nợ A 5.000.000 |
| Payment hub | NET-901, đã gửi |
| Kênh | REQ-901, gửi lại |
| Switch | NET-901, ACK đến chậm |

### 15.3. Kết luận đối soát

Đây là một chỉ thị và một hiệu ứng tài chính. Lần gửi lại là duplicate request/message. Kết quả cần có:

- Một TX-901.
- Một J-901.
- Một nghĩa vụ payable 5 triệu.
- Một lệnh thanh toán NET-901.
- Hai dấu vết gửi request hoặc nhận message nếu có, nhưng không phải hai giao dịch.

Không ghi Nợ A lần hai. Trạng thái được trả lại từ giao dịch gốc.

## 16. Ví dụ tổng hợp 2: Hai lệnh hợp lệ cùng số tiền

### 16.1. Dữ kiện

Khách A có số dư khả dụng 20.000.000 VND và xác nhận hai lệnh riêng:

- REQ-911/TX-911: chuyển 5.000.000 VND cho nhà cung cấp X.
- REQ-912/TX-912: chuyển 5.000.000 VND cho nhà cung cấp Y.

Mỗi lệnh có xác thực riêng và tham chiếu riêng. Không có phí.

### 16.2. Bút toán

~~~text
J-911
Nợ  Tiền gửi khách hàng A                 5.000.000
Có  Phải trả thanh toán liên ngân hàng     5.000.000

J-912
Nợ  Tiền gửi khách hàng A                 5.000.000
Có  Phải trả thanh toán liên ngân hàng     5.000.000
~~~

### 16.3. Số dư

| Chỉ tiêu | Trước | Sau hai lệnh |
|---|---:|---:|
| Số dư sổ cái | 20.000.000 | 10.000.000 |
| Tổng ghi Nợ | 0 | 10.000.000 |
| Payable clearing | 0 | 10.000.000 |

Đây là hai giao dịch độc lập hợp lệ. Không gộp thành một giao dịch 10 triệu nếu cần truy vết hai người hưởng và hai chỉ thị.

## 17. Ví dụ tổng hợp 3: Có journal nhưng thiếu settlement

### 17.1. Dữ kiện

Ngân hàng X ghi Nợ khách A 12.000.000 VND và tạo payable clearing. Báo cáo core cho biết đã gửi lệnh, nhưng cuối ngày chưa có ACK hoặc settlement reference từ mạng.

### 17.2. Phân tích

- Journal Nợ khách có thể đã hợp lệ.
- Payable 12 triệu vẫn còn mở.
- Chưa đủ căn cứ kết luận tiền đã ra khỏi ngân hàng.
- Không tạo lệnh thanh toán mới với mã khác chỉ vì chưa có ACK.
- Tra cứu outbox, message ID, switch và đối tác.

### 17.3. Xử lý

Nếu đối tác xác nhận đã nhận và settlement ngày T+1, tất toán payable khi có bằng chứng. Nếu lệnh bị reject/return, ghi nhận return và hoàn khách theo luồng. Nếu vẫn chưa rõ, giữ Unknown Outcome và giao người phụ trách với thời hạn.

## 18. Ví dụ tổng hợp 4: Tiền đến nhưng chưa xác định người hưởng

### 18.1. Dữ kiện

Ngân hàng Y nhận 7.500.000 VND trên tài khoản thanh toán nhưng thông tin tài khoản thụ hưởng thiếu một ký tự. Sao kê settlement có dòng tiền, nhưng core chưa có giao dịch ghi Có khách hàng.

### 18.2. Bút toán và xử lý

~~~text
Nợ  Tài khoản thanh toán/nostro            7.500.000
Có  Tiền nhận chưa xác định người hưởng    7.500.000
~~~

Khoản tiền được theo dõi ở suspense liability. Ngân hàng tra soát ngân hàng gửi và xác minh người hưởng. Khi có căn cứ:

~~~text
Nợ  Tiền nhận chưa xác định người hưởng    7.500.000
Có  Tiền gửi khách hàng B                  7.500.000
~~~

Nếu không xác định được và phải trả lại, ghi nhận luồng return. Không ghi Có tài khoản có số gần giống để làm hết suspense.

## 19. Ví dụ tổng hợp 5: Sự kiện đến khác thứ tự trong giao dịch thẻ

### 19.1. Dữ kiện

Giao dịch POS có authorization 2.000.000 VND tạo hold. Clearing/capture 1.900.000 VND được nhận trước khi bản ghi authorization đến kho đối soát do độ trễ truyền. Sau đó một reversal của authorization đến muộn.

### 19.2. Cách xử lý

- Capture được giữ ở trạng thái chờ ghép nếu chưa xác định authorization gốc.
- Dùng network reference, merchant, thẻ đã che, số tiền và thời điểm để ghép; nếu thiếu khóa chính thức thì không tự động ghi sổ chỉ bằng số tiền.
- Khi ghép được, ghi Nợ 1.900.000 VND theo posting và giải phóng phần hold dư 100.000 VND.
- Reversal đến muộn phải xác định nó đảo authorization hay capture; không đảo thêm 1.900.000 nếu reversal chỉ hủy hold 2 triệu.
- Đối chiếu số dư khả dụng để bảo đảm khách chỉ chịu một khoản chi 1,9 triệu.

### 19.3. Biến động minh họa

Giả định số dư sổ cái ban đầu 10.000.000 VND:

| Giai đoạn | Ledger | Hold | Available |
|---|---:|---:|---:|
| Trước giao dịch | 10.000.000 | 0 | 10.000.000 |
| Authorization | 10.000.000 | 2.000.000 | 8.000.000 |
| Capture 1.900.000 và release 100.000 | 8.100.000 | 0 | 8.100.000 |
| Reversal hold đến muộn, không có capture reversal | 8.100.000 | 0 | 8.100.000 |

Reversal của hold không được tạo thêm khoản ghi Có 2 triệu vào tài khoản khách sau khi hold đã được giải phóng. Nếu capture cũng bị đảo, phải có một sự kiện reversal riêng và bút toán đối ứng đúng số tiền capture.

## 20. Phân loại sai lệch số tiền, phí và ngày

### 20.1. Sai lệch số tiền

Có thể do capture khác authorization, settlement một phần, phí bị khấu trừ, giao dịch ngoại tệ quy đổi hoặc lỗi dữ liệu/ghi sổ trùng. Không tự động coi mọi khác biệt là lỗi. Phải so với số tiền cuối cùng được phép ghi sổ và điều khoản phí.

### 20.2. Sai lệch phí

Tách tiền gốc chuyển, phí ngân hàng gửi, phí ngân hàng trung gian, phí ngân hàng nhận và phí hoàn/return nếu hợp lệ. Nếu khách bị ghi Nợ 5.005.500 VND gồm 5 triệu tiền gốc và 5.500 phí, nhưng settlement chỉ chuyển 5 triệu, không coi 5.500 là thiếu tiền clearing; đó là phí phải đối soát riêng.

### 20.3. Sai lệch ngày

Ngày giao dịch, ngày hạch toán, ngày giá trị, ngày clearing và ngày settlement có thể khác. Chỉ đánh dấu mismatch khi khác biệt vượt quy tắc cutoff, lịch làm việc hoặc điều khoản.

### 20.4. Sai lệch đồng tiền

Không so sánh trực tiếp số tiền khác đồng tiền. Cần kiểm tra tỷ giá, thời điểm quy đổi, phí và các chân bút toán theo từng đồng tiền.

## 21. Batch, giao dịch trực tuyến và nghĩa vụ đến hạn

Đối soát batch phải nhận diện nghĩa vụ nghiệp vụ, không chỉ tổng số tiền. Một kỳ trả nợ, hóa đơn, khoản phí hoặc lệnh chi có thể được thanh toán bởi batch và giao dịch trực tuyến cùng thời điểm.

Ví dụ khoản vay có kỳ đến hạn 6.000.000 VND. Batch tự động thu nợ và khách chủ động trả trên Mobile Banking:

- Cả hai luồng phải tham chiếu cùng mã nghĩa vụ/kỳ thanh toán.
- Nếu batch đã thu đủ và ghi journal, lệnh online retry cho cùng nghĩa vụ trả trạng thái đã thu.
- Nếu khách có chỉ thị trả trước cho kỳ khác, cần mã nghĩa vụ riêng và phân bổ theo hợp đồng.
- Nếu một luồng chỉ mới giữ tiền, luồng kia phải tính hold vào số dư khả dụng và xác định thứ tự thực hiện.
- Nếu batch chỉ thu một phần, số dư nghĩa vụ còn lại phải được tính chính xác.

Không gộp hai giao dịch chỉ vì cùng số tiền. Cũng không để hai luồng cùng thu một nghĩa vụ chỉ vì chúng có hai request ID khác nhau.

## 22. Đối soát số dư sổ cái và số dư khả dụng

### 22.1. Sổ phụ với GL

Tổng số dư sổ phụ khách hàng phải khớp tài khoản tổng hợp tương ứng trên GL theo ngày, đồng tiền, sản phẩm và phạm vi pháp nhân. Tổng phát sinh Nợ/Có và số dư cuối kỳ cần được đối chiếu.

### 22.2. Hold và available balance

Đối soát tổng hold đang hiệu lực, hold đã capture một phần, hold đã release, hold hết hạn nhưng chưa xử lý và số dư khả dụng trước/sau.

Không cộng hold vào số dư sổ cái nếu hold chỉ là reservation. Không bỏ qua hold khi kiểm tra số dư khả dụng.

### 22.3. Tài khoản trung gian

Mỗi số dư clearing payable/receivable, suspense và nostro phải được giải thích bằng chi tiết giao dịch. Tổng chi tiết phải khớp số dư GL theo đồng tiền và ngày hạch toán.

### 22.4. Bất biến kiểm tra

~~~text
Số dư cuối = Số dư đầu + Tổng phát sinh Có - Tổng phát sinh Nợ

Tổng journal Nợ = Tổng journal Có
  (trong cùng đồng tiền và đơn vị hạch toán)
~~~

Số dư khả dụng còn phải tính hold, phong tỏa, giao dịch chờ và hạn mức theo quy tắc sản phẩm. Hai công thức trên không thay thế việc kiểm tra từng giao dịch và tài khoản đối ứng.

## 23. Quy trình đối soát cuối ngày

1. Chốt phạm vi ngày nghiệp vụ, cutoff, đồng tiền và nguồn dữ liệu.
2. Nạp danh sách giao dịch từ kênh, core, payment hub, switch, batch và đối tác.
3. Chuẩn hóa mã tham chiếu, timestamp, đồng tiền, số tiền và trạng thái.
4. Ghép theo khóa chính thức trước; tạo ứng viên theo tổ hợp trường nếu thiếu mã.
5. Phân loại exact match, tolerated match, pending, duplicate candidate, unmatched và out of order.
6. Đối chiếu journal sổ phụ với GL.
7. Đối chiếu clearing với settlement và sao kê nostro/vostro.
8. Đối chiếu hold/capture/release và số dư khả dụng.
9. Đối chiếu batch với giao dịch online và mã nghĩa vụ.
10. Đưa các sai lệch quá SLA vào hàng đợi tra soát.
11. Xác định ảnh hưởng đến số dư khách, tài khoản trung gian, phí và hạn mức.
12. Lập bút toán điều chỉnh/đảo có phê duyệt khi đủ căn cứ.
13. Chạy lại đối soát sau điều chỉnh.
14. Chốt báo cáo matched/unmatched và danh sách tồn qua ngày.
15. Chuyển các khoản chưa rõ sang ngày T+1 với người phụ trách, tuổi khoản và thời hạn.

Không coi báo cáo “tổng Nợ bằng tổng Có” là đủ để kết luận đối soát thành công. Cần đối chiếu theo giao dịch, tài khoản, đồng tiền, trạng thái và tham chiếu.

## 24. Quản lý ngoại lệ và tuổi khoản

Mỗi ngoại lệ phải có Case ID, Transaction/Request/Journal/Network Reference, nguồn dữ liệu thiếu hoặc mâu thuẫn, số tiền và đồng tiền, tài khoản khách hàng/tài khoản trung gian, ngày hạch toán/ngày giá trị/event time, trạng thái tài chính hiện tại, nguyên nhân sơ bộ, đơn vị/người phụ trách, mức độ ưu tiên, thời hạn phản hồi/đóng và bằng chứng/quyết định xử lý.

Phân nhóm tuổi:

- Trong thời gian chờ bình thường.
- Gần hết SLA.
- Quá SLA.
- Quá cutoff nhưng còn trong thời hạn settlement.
- Chờ đối tác/ngân hàng khác.
- Chờ xác minh người hưởng.
- Chờ phê duyệt bút toán điều chỉnh.
- Tranh chấp/tra soát pháp lý.

Ngưỡng thời gian phải cấu hình theo loại giao dịch và đối tác. Một giao dịch liên ngân hàng chờ settlement qua đêm có thể bình thường; một giao dịch nội bộ đã được ghi sổ nhưng thiếu journal đối ứng có thể cần xử lý ngay.

## 25. Tải cao, độ trễ và tính đúng của số dư

Cuối ngày, ngày trả lương, kỳ thu nợ hoặc thời điểm thanh toán lớn, số lượng giao dịch và message retry tăng cao. Đối soát phải duy trì tính đúng của số dư và phân biệt độ trễ bình thường với sai lệch thực sự.

### 25.1. Chỉ số độ trễ

Theo dõi riêng thời gian từ tiếp nhận lệnh đến tạo Bank Transaction ID, từ posting đến cập nhật sổ phụ/GL, từ gửi clearing đến ACK, từ settlement đến tất toán payable/receivable, từ nhận return/reversal đến cập nhật số dư, từ phát hiện mismatch đến tạo case và thời gian xử lý case/đóng ngoại lệ.

Đo p50, p95, p99, tỷ lệ timeout, duplicate candidate, unmatched, out-of-order, posting trùng, suspense quá hạn và tỷ lệ case quá SLA. SLA cụ thể do ngân hàng xác định theo kênh/đối tác. Ví dụ mục tiêu minh họa: p95 ghép giao dịch nội bộ dưới 5 giây sau posting; p95 cập nhật trạng thái đối soát clearing dưới 30 giây sau khi nhận đủ dữ liệu đối tác. Đây không phải chuẩn chung cho mọi hệ thống.

### 25.2. Không dùng số dư cũ khi nhiều lệnh đồng thời

Nếu tài khoản A có số dư khả dụng 12.000.000 VND và hai lệnh độc lập 8.000.000 VND cùng đến:

- Không để cả hai cùng kiểm tra số dư cũ rồi cùng ghi Nợ.
- Một lệnh được chấp nhận trước; lệnh còn lại bị từ chối/giữ chờ nếu không có thấu chi.
- Nếu có hạn mức thấu chi, phần sử dụng phải được kiểm tra và ghi nhận.
- Nếu hai request thực ra là retry cùng chỉ thị, chỉ có một hiệu ứng tài chính.

### 25.3. Không để retry làm tăng tổng phát sinh

Khi đối tác gửi lại message, ghi nhận lần nhận message và cùng kết quả xử lý gốc; không tạo journal mới, không tăng payable/receivable, không tạo hold mới và không gửi lại lệnh clearing với tham chiếu mới.

Nếu message ID khác nhưng cùng chỉ thị, tra cứu correlation gốc trước khi tạo hiệu ứng tài chính.

### 25.4. Xử lý dữ liệu đến khác thứ tự

Khi event đến không theo thứ tự, giữ event chưa ghép nếu thiếu sự kiện cha, tra cứu Original Transaction ID và sequence, không áp dụng event cũ làm lùi trạng thái mới, không capture/release/reverse cùng một khoản hai lần và đối chiếu event time với processing time/ngày hạch toán.

### 25.5. Tính đúng của số dư là ưu tiên

Khi chưa đủ dữ liệu để xác định giao dịch đã ghi sổ hay chưa, không tạo thêm journal chỉ để làm khớp nguồn. Tra cứu sổ phụ, GL, hold, clearing và settlement; giữ trạng thái Unknown Outcome; giao người phụ trách và thời hạn. Mọi điều chỉnh phải có căn cứ và bút toán riêng.

## 26. Mẫu bảng đối soát giao dịch

| Trường | Nội dung |
|---|---|
| Reconciliation Run ID | Mã phiên đối soát |
| Business Date | Ngày nghiệp vụ |
| Source A / Source B | Hai nguồn được đối chiếu |
| Request ID | Mã chỉ thị từ kênh |
| Idempotency Key | Khóa nhận diện retry |
| Bank Transaction ID | Mã giao dịch ngân hàng |
| Event/Message ID | Mã sự kiện/bản tin |
| Journal ID | Mã bút toán |
| Network/Clearing Reference | Mã clearing |
| Settlement Reference | Mã settlement/sao kê |
| Original Transaction ID | Mã giao dịch gốc |
| Account/Counterparty | Tài khoản/đối tác |
| Amount/Currency | Số tiền/đồng tiền |
| Fee/FX | Phí/tỷ giá |
| Event Time | Thời điểm nghiệp vụ |
| Received Time | Thời điểm nhận dữ liệu |
| Posting/Value Date | Ngày hạch toán/ngày giá trị |
| Financial Status | Trạng thái tài chính |
| Match Status | Trạng thái đối soát |
| Mismatch Code | Mã sai lệch |
| Ledger/Available Balance | Số dư sổ cái/khả dụng |
| Hold Amount | Số tiền đang giữ |
| Outstanding Intermediary | Số dư tài khoản trung gian còn mở |
| Aging/SLA | Tuổi khoản và thời hạn |
| Case Owner | Người phụ trách |
| Resolution/Journal | Kết quả và mã bút toán điều chỉnh |

Một giao dịch có thể có nhiều event, journal và dòng clearing. Bảng phải giữ quan hệ cha-con và không ghi đè lịch sử để có thể truy vết từ chỉ thị đến dòng tiền cuối cùng.

## 27. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí dưới đây kiểm tra đối soát dữ liệu trùng, thiếu và đến khác thứ tự. Dung sai, cutoff và SLA phải được cấu hình theo từng luồng ngân hàng.

### 27.1. Nhận diện và ghép bản ghi

1. **Mã chỉ thị:** Lưu Request ID và khóa nhận diện retry.
2. **Mã ngân hàng:** Mỗi giao dịch có Bank Transaction ID truy vết được.
3. **Mã sự kiện:** Phân biệt Event/Message ID với mã giao dịch.
4. **Mã bút toán:** Journal ID liên kết giao dịch gốc.
5. **Mã clearing:** Có tham chiếu mạng/đối tác khi giao dịch đi qua clearing.
6. **Ghép chính xác:** Ưu tiên mã tham chiếu chính thức.
7. **Ghép ứng viên:** Tổ hợp số tiền/tài khoản/ngày chỉ tạo ứng viên khi thiếu khóa chính.
8. **Dung sai:** Sai khác phí, ngày, tỷ giá và partial settlement có quy tắc riêng.

### 27.2. Dữ liệu trùng và giao dịch độc lập

9. **Duplicate message:** Nhận lại cùng message không tạo hiệu ứng tài chính mới.
10. **Duplicate request:** Retry cùng chỉ thị trả trạng thái gốc.
11. **Duplicate posting:** Phát hiện journal trùng và xác định phần thừa.
12. **Duplicate clearing:** Không gửi/thanh toán lặp cho cùng chỉ thị.
13. **Hai lệnh hợp lệ:** Hai chỉ thị được xác thực riêng không bị gộp chỉ vì cùng số tiền.
14. **Hai mã cùng ý định:** Tra cứu correlation trước khi kết luận độc lập.
15. **Đảo trùng:** Bút toán đảo liên kết journal gốc và chỉ đảo phần thừa.
16. **Đã settlement hai lần:** Có quy trình recall/return/thu hồi, không chỉ đảo payable nội bộ.

### 27.3. Dữ liệu thiếu và đến khác thứ tự

17. **Pending window:** Phân biệt thiếu tạm thời trong SLA với unmatched quá hạn.
18. **Thiếu core:** Tra cứu tiếp nhận, reject và queue trước khi kết luận mất giao dịch.
19. **Thiếu journal:** Đối chiếu sổ phụ/GL và trạng thái posting.
20. **Thiếu clearing:** Tra cứu outbox, ACK và đối tác trước retry.
21. **Thiếu settlement:** Giữ payable/receivable theo trạng thái, không tất toán sớm.
22. **Tiền chưa rõ người hưởng:** Ghi nhận suspense phù hợp, không ghi Có nhầm.
23. **Thiếu thông báo:** Gửi lại thông báo từ event gốc, không ghi sổ lại.
24. **Event out of order:** Ghép theo mã gốc/sequence và không làm lùi trạng thái.

### 27.4. Bút toán và số dư

25. **Cân bằng:** Journal Nợ/Có cân bằng theo đồng tiền và đơn vị.
26. **Sổ phụ/GL:** Tổng số dư khớp theo ngày, đồng tiền và sản phẩm.
27. **Available balance:** Hold/phong tỏa được tính đúng.
28. **Capture/release:** Không trừ khả dụng hoặc giải phóng hold hai lần.
29. **Payable/receivable:** Số dư trung gian khớp giao dịch chưa settlement.
30. **Return/reversal:** Có tham chiếu gốc và bút toán đối ứng.
31. **Phí/tỷ giá:** Tách tiền gốc, phí và chênh lệch ngoại tệ.
32. **Ngày:** Phân biệt event time, received time, posting date và value date.

### 27.5. Tải cao và đối soát

33. **Đồng thời:** Không chấp nhận các lệnh vượt số dư do cùng dùng số dư cũ.
34. **Độ trễ:** Có p50, p95, p99 cho nhận dữ liệu, matching, posting và settlement.
35. **Không mất dấu vết:** Giữ lịch sử bản tin, journal và điều chỉnh.
36. **SLA:** Mismatch quá hạn được chuyển thành case có người phụ trách.
37. **Đối tác:** Đối chiếu clearing/settlement với sao kê nostro/vostro.
38. **Batch/online:** Không thu hoặc thanh toán cùng nghĩa vụ hai lần.
39. **Đối soát cuối ngày:** Có báo cáo matched, pending, duplicate, unmatched và out-of-order.
40. **Dấu vết xử lý:** Lưu căn cứ, người duyệt, bút toán điều chỉnh và kết quả đóng case.

## 28. Nguyên tắc vận hành xuyên suốt

Đối soát phải phân biệt bản tin truyền lại, bản ghi kỹ thuật trùng, chỉ thị bị xử lý trùng và hai giao dịch độc lập giống nhau. Một retry cùng chỉ thị chỉ trả trạng thái gốc và không tạo thêm journal, hold, payable hoặc lệnh clearing. Hai chỉ thị độc lập có xác thực riêng vẫn có thể cùng trừ tiền trên một tài khoản nếu từng lệnh đáp ứng số dư, hạn mức và quyền phê duyệt.

Dữ liệu thiếu không phải lúc nào cũng là lỗi: có thể đang trong SLA, chờ cutoff, chờ clearing, chờ settlement hoặc chờ xác minh người hưởng. Dữ liệu đến khác thứ tự phải được ghép bằng mã giao dịch gốc, event ID, sequence và trạng thái nghiệp vụ; không chỉ sắp theo thời gian nhận và không để event cũ ghi đè trạng thái mới. Khi đã ghi sổ, sai lệch phải được xử lý bằng bút toán đảo/điều chỉnh có tham chiếu, không xóa lịch sử.

Trong tải cao, ngân hàng cần đo p50/p95/p99 cho nhận dữ liệu, matching, posting và settlement; bảo vệ số dư khả dụng trước các lệnh đồng thời; theo dõi tuổi clearing/suspense và giao dịch Unknown Outcome. Đối soát cuối ngày phải nối được kênh, core, sổ phụ, GL, batch, switch, clearing, settlement, nostro/vostro, hold và thông báo. Mọi sai lệch chưa rõ phải có mã case, người phụ trách, căn cứ và thời hạn xử lý.
