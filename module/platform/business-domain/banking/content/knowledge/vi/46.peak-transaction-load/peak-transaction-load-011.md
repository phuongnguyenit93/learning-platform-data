# Đo kết quả bằng bút toán, số dư và nghĩa vụ còn tồn

Trong giờ cao điểm, số giao dịch tiếp nhận mỗi giây chỉ cho biết hệ thống đang nhận tải. Nó không chứng minh tiền đã được ghi sổ đúng, người hưởng đã nhận tiền, số dư khách hàng còn chính xác hoặc nghĩa vụ thanh toán giữa các ngân hàng đã được tất toán. Đánh giá kết quả xử lý tải cao phải nối được ba lớp: trạng thái nghiệp vụ của từng giao dịch, biến động sổ phụ/GL và các nghĩa vụ tiền còn đang chờ.

Một giao dịch chuyển tiền có thể được tiếp nhận và phê duyệt nhưng chưa ghi Nợ; đã ghi Nợ khách hàng nhưng còn chờ clearing; đã quyết toán nhưng phản hồi về kênh bị timeout; hoặc có trạng thái UNKNOWN vì chưa xác định được kết quả ghi sổ. Các trường hợp này có tác động khác nhau đến số dư sổ cái, số dư khả dụng, hạn mức và nghĩa vụ phải trả. Nếu chỉ đếm phản hồi thành công, ngân hàng có thể báo cáo thông lượng cao trong khi vẫn tồn tại khoản tiền chưa đối soát, bút toán thiếu hoặc giao dịch bị ghi Nợ hai lần.

Bài này tập trung vào cách đo kết quả của tải giao dịch cao bằng số giao dịch duy nhất, thông lượng, độ trễ p95/p99, trạng thái cuối, bút toán Nợ/Có, số dư sổ cái/khả dụng, clearing/Nostro, reservation, khoản UNKNOWN và nghĩa vụ còn tồn. Trọng tâm là nghiệp vụ ngân hàng: một lệnh retry phải giữ nguyên một tác động tiền; hai lệnh hợp lệ độc lập phải được ghi nhận riêng; các khoản pending phải được giữ và đối soát đến khi có kết quả.

Các số liệu, ngưỡng hiệu năng, tài khoản và thời gian trong ví dụ là giả định để thực hành. Mục tiêu p95/p99 thực tế phải được xác định theo sản phẩm, kênh, tuyến thanh toán, hợp đồng dịch vụ và năng lực vận hành của ngân hàng.

## 1. Ba lớp kết quả phải đo cùng nhau

### 1.1. Kết quả nghiệp vụ

Mỗi Transaction ID phải có trạng thái có ý nghĩa đối với khách hàng và vận hành, ví dụ:
- RECEIVED: ngân hàng đã nhận yêu cầu.
- VALIDATED: dữ liệu và điều kiện đầu vào đã qua kiểm tra.
- PENDING_APPROVAL: chờ cấp phê duyệt.
- APPROVED: đủ phê duyệt, chờ bước thực hiện.
- RESERVED: đã giữ tiền/hạn mức theo chính sách.
- POSTING: đang thực hiện ghi sổ.
- POSTED: bút toán đã được ghi nhận.
- SENT: đã gửi yêu cầu sang hệ thống thanh toán/đối tác.
- SETTLED: nghĩa vụ thanh toán đã được xác nhận quyết toán.
- RETURNED: giao dịch bị trả lại và đã được xử lý theo quy tắc.
- REJECTED: bị từ chối trước khi tạo tác động tiền.
- FAILED: thất bại đã được xác minh.
- UNKNOWN: chưa xác định được kết quả cuối cùng.

Tên trạng thái có thể khác theo ngân hàng. Điều cần giữ là sự khác biệt giữa đã nhận, đã duyệt, đã giữ chỗ, đã ghi sổ, đã gửi, đã quyết toán và chưa rõ kết quả.

### 1.2. Kết quả kế toán và số dư

Với mỗi giao dịch, phải xác định:
- Có Journal ID hay chưa.
- Bút toán đã cân bằng Nợ/Có hay chưa.
- Sổ phụ khách hàng đã thay đổi hay chưa.
- GL đã nhận đúng bút toán hay chưa.
- Số dư sổ cái trước/sau.
- Số dư khả dụng trước/sau.
- Reservation/hold còn hoạt động hay đã được tiêu thụ/giải phóng.
- Ngày giao dịch, ngày ghi sổ và ngày giá trị.
- Tài khoản clearing, Nostro hoặc suspense liên quan.

Trạng thái POSTED phải có bằng chứng ghi sổ. Một phản hồi HTTP/API thành công, thông báo đã nhận lệnh hoặc Message ID được cấp không thay thế Journal ID và kết quả ghi sổ.

### 1.3. Nghĩa vụ còn tồn

Nghĩa vụ còn tồn là khoản tiền hoặc trách nhiệm xử lý đã phát sinh nhưng chưa hoàn tất. Tùy nghiệp vụ, có thể gồm:
- Khoản phải trả clearing cho lệnh chuyển đã ghi Nợ khách hàng nhưng chưa quyết toán.
- Khoản phải thu từ hệ thống thanh toán hoặc ngân hàng đối tác.
- Số tiền đang chờ xác nhận tại Nostro/correspondent.
- Khoản tiền vào chưa xác định được tài khoản hưởng, đang ở suspense.
- Reservation/hold cho lệnh đã duyệt nhưng chưa ghi sổ.
- Giao dịch UNKNOWN chưa xác định đã ghi sổ hay chưa.
- Lệnh trả lại/hoàn tiền chưa hoàn tất.
- Khoản thu nợ, phí hoặc lãi đã ghi nhận nhưng chưa phân bổ đúng cấu phần.
- Chênh lệch giữa GL và sổ phụ chưa được giải thích.

Không được gộp tất cả nghĩa vụ còn tồn thành một số pending chung. Mỗi loại có bản chất kế toán, thời hạn xử lý và điều kiện đóng khác nhau.

Không phải mọi khoản còn tồn đều là nợ phải trả đã ghi sổ GL. Reservation/hold thường là khoản giữ khả dụng ở lớp vận hành, chưa tự tạo bút toán tiền gửi hoặc clearing. Clearing payable là nghĩa vụ đã được hạch toán; suspense là khoản chờ phân loại theo sơ đồ tài khoản; UNKNOWN là trạng thái cần tra soát, chưa mặc định là một khoản phải trả. Báo cáo phải tách giá trị đã ghi sổ khỏi giá trị chỉ đang giữ hoặc chưa xác định.

## 2. Bộ chỉ số đo tải giao dịch

### 2.1. Số lệnh duy nhất và số lần truyền thông điệp

Phải tách:
- **Unique Transaction ID:** số chỉ thị nghiệp vụ riêng do khách hàng/đơn vị gửi tạo.
- **Message/Attempt Count:** tổng số lần thông điệp được gửi, bao gồm retry.
- **Posted Transaction Count:** số giao dịch duy nhất đã có bút toán tiền hợp lệ.
- **Settled Transaction Count:** số giao dịch duy nhất đã được xác nhận quyết toán.
- **Outstanding Transaction Count:** số giao dịch còn pending, UNKNOWN, clearing chưa tất toán hoặc đang giữ reservation.

Một lệnh được gửi lại ba lần vẫn là một Transaction ID. Nếu cộng ba lần truyền vào số giao dịch thành công, báo cáo thông lượng sẽ phóng đại. Ngược lại, hai Transaction ID độc lập cùng số tiền và cùng người hưởng vẫn là hai giao dịch riêng.

### 2.2. Throughput

Có thể đo nhiều loại throughput:
- Lệnh duy nhất được tiếp nhận mỗi giây.
- Lệnh duy nhất được kiểm tra hợp lệ mỗi giây.
- Lệnh duy nhất được phê duyệt mỗi giây.
- Lệnh duy nhất được ghi sổ mỗi giây.
- Lệnh duy nhất được quyết toán mỗi giây.
- Số bút toán được ghi mỗi giây.
- Giá trị tiền được xử lý theo đồng tiền trong một khoảng thời gian.

Không dùng một con số TPS duy nhất để đại diện toàn bộ quy trình. Ví dụ hệ thống có thể tiếp nhận 500 lệnh/giây nhưng chỉ ghi sổ 300 lệnh/giây; hàng đợi sẽ tăng. Hệ thống có thể ghi sổ 500 lệnh/giây nhưng đối tác chỉ quyết toán 200 lệnh/giây; khoản clearing chưa tất toán sẽ tích lũy.

### 2.3. Độ trễ theo chặng

Đo riêng thời gian từ mốc bắt đầu đến mốc kết thúc đã xác định:
- Nhận yêu cầu đến xác thực xong.
- Xác thực đến hoàn tất phê duyệt.
- Phê duyệt đến tạo reservation.
- Reservation đến ghi sổ.
- Ghi sổ đến gửi thanh toán.
- Gửi thanh toán đến xác nhận đối tác.
- Xác nhận đối tác đến tất toán clearing/Nostro.
- Nhận thông điệp đến ghi Có tài khoản người hưởng.
- UNKNOWN đến khi tra soát có kết quả.
- EOD bắt đầu đến khi đối chiếu và tạo snapshot hoàn tất.

Mỗi SLA phải ghi rõ đo theo Transaction ID duy nhất hay theo từng attempt. Thời gian chờ ngân hàng đại lý hoặc hệ thống thanh toán bên ngoài phải báo riêng; không gộp vào thời gian phản hồi nội bộ rồi che mất nguyên nhân.

### 2.4. p50, p95 và p99

- p50 thể hiện trải nghiệm ở mức trung vị.
- p95 cho biết 95% giao dịch có độ trễ bằng hoặc thấp hơn ngưỡng đó.
- p99 cho thấy phần đuôi chậm, thường quan trọng trong giờ cao điểm.
- Giá trị tối đa giúp tìm sự cố hiếm nhưng không thay thế phân vị.

Nếu p50 tốt nhưng p99 tăng mạnh, một nhóm khách hàng vẫn có thể gặp timeout, lệnh pending hoặc gửi retry. Không chỉ lấy trung bình vì vài giao dịch rất chậm có thể bị che khuất.

### 2.5. Tỷ lệ thành công phải có mẫu số rõ

Có thể báo cáo riêng:
- Tỷ lệ tiếp nhận hợp lệ / tổng Transaction ID gửi đến.
- Tỷ lệ được phê duyệt / số lệnh cần phê duyệt.
- Tỷ lệ POSTED / số lệnh đủ điều kiện ghi sổ.
- Tỷ lệ SETTLED / số lệnh đã gửi thanh toán.
- Tỷ lệ UNKNOWN / tổng lệnh duy nhất.
- Tỷ lệ trả lại / số lệnh đã gửi hoặc đã quyết toán theo định nghĩa.
- Tỷ lệ mismatch / số giao dịch được đối soát.

Không gọi tất cả lệnh POSTED là thành công cuối cùng nếu clearing chưa quyết toán. Không tính REJECTED là lỗi hệ thống nếu ngân hàng từ chối đúng quy tắc nghiệp vụ.

### 2.6. Độ tuổi nghĩa vụ còn tồn

Theo dõi tuổi khoản từ thời điểm phát sinh đến hiện tại, ví dụ:
- Dưới 5 phút.
- 5–30 phút.
- 30 phút–4 giờ.
- 4–24 giờ.
- 1–3 ngày làm việc.
- Trên 3 ngày làm việc.

Ngưỡng phân loại phải theo SLA từng loại nghĩa vụ. Một giao dịch clearing chưa quyết toán trong phiên có thể bình thường; một giao dịch suspense không rõ chủ tài khoản kéo dài nhiều ngày có thể cần escalated. Báo cáo phải nêu số lượng, tổng giá trị, đồng tiền, tuổi khoản, trạng thái, chủ sở hữu xử lý và hạn hoàn tất.

## 3. Các phương trình kiểm tra tài chính

### 3.1. Số dư sổ cái tài khoản tiền gửi

Theo góc nhìn ngân hàng, tiền gửi khách hàng là nợ phải trả. Khi ngân hàng ghi Nợ tài khoản tiền gửi, nghĩa vụ tiền gửi giảm; khi ghi Có, nghĩa vụ tiền gửi tăng.

Với một tài khoản trong một đồng tiền:

\[
\text{Closing Ledger}
=
\text{Opening Ledger}
+
\text{Posted Credits}
-
\text{Posted Debits}
\]

Chỉ đưa vào tổng các bút toán đã POSTED. Không cộng reservation, lệnh mới nhận hoặc thông điệp UNKNOWN chưa xác định kết quả ghi sổ vào số dư sổ cái.

Nếu có reversal/adjustment, phải đưa từng bút toán điều chỉnh đã ghi sổ vào đúng phía Nợ/Có và giữ tham chiếu giao dịch gốc.

### 3.2. Số dư khả dụng

Theo mô hình đơn giản của tài khoản thanh toán:

\[
\text{Available Balance}
=
\text{Ledger Balance}
-
\text{Active Holds}
-
\text{Active Outgoing Reservations}
-
\text{Other Restrictions}
+
\text{Available Credit}
\]

Available Credit chỉ cộng phần thấu chi/hạn mức được phép sử dụng theo hợp đồng và trạng thái hiện tại. Một hạn mức được phê duyệt nhưng đang bị khóa hoặc chưa có hiệu lực không tự động làm tăng khả dụng.

Khi reservation chuyển thành ghi Nợ:
- Ledger giảm theo bút toán.
- Reservation tương ứng phải được tiêu thụ/giải phóng.
- Không trừ cùng số tiền một lần ở ledger và thêm lần nữa ở reservation sau khi giao dịch đã POSTED.

### 3.3. Bút toán kép

Mỗi Journal ID phải cân bằng trong cùng đồng tiền hoặc có tài khoản quy đổi/đối ứng FX theo sơ đồ được phê duyệt:

\[
\sum \text{Debit} = \sum \text{Credit}
\]

Với giao dịch chuyển liên ngân hàng đã ghi Nợ khách hàng, bút toán khái niệm thường gồm:
- Nợ: Tiền gửi phải trả khách hàng.
- Có: Phải trả thanh toán/clearing.

Khi nghĩa vụ được quyết toán:
- Nợ: Phải trả thanh toán/clearing.
- Có: Nostro/tiền tại ngân hàng thanh toán.

Bút toán settlement không ghi Nợ khách hàng lần thứ hai.

Với chuyển nội bộ, bút toán khái niệm gồm:
- Nợ: Tiền gửi phải trả tài khoản nguồn.
- Có: Tiền gửi phải trả tài khoản đích.

Hai chân bút toán phải được ghi nhận nhất quán. Không để tài khoản nguồn bị đổi số dư mà tài khoản còn lại không được xử lý và không có khoản treo hợp lệ.

### 3.4. Nghĩa vụ clearing còn mở

Với lệnh chuyển đi đã POSTED:

\[
\text{Clearing Payable Outstanding}
=
\text{Posted Outgoing Payable}
-
\text{Settled Amount}
-
\text{Validly Cancelled/Returned Amount}
\]

Công thức chi tiết phụ thuộc cách hạch toán trả lại và các tài khoản clearing. Mỗi khoản phải được đối chiếu theo Transaction ID, clearing reference, số tiền, đồng tiền và ngày giá trị. Không lấy tổng lệnh đã gửi trừ tổng lệnh đã nhận phản hồi nếu phản hồi không phải xác nhận settlement.

### 3.5. Nghĩa vụ nhận tiền và suspense

Với tiền chuyển đến:
- Khi ngân hàng có xác nhận tiền đã về và xác định được người hưởng, ghi Có tài khoản khách hàng theo quy tắc.
- Nếu tiền đã về nhưng chưa xác định được người hưởng, theo dõi khoản phải trả/suspense theo chính sách.
- Nếu chưa xác nhận tiền đã về, không tự ghi Có khách hàng.
- Nếu đã ghi Có nhưng phản hồi bị timeout, tra cứu Journal ID và sao kê trước khi ghi lại.

Số dư suspense phải có mã tham chiếu, chủ sở hữu xử lý, tuổi khoản và tiêu chí đóng. Không dùng suspense như tài khoản cân bằng vô thời hạn cho chênh lệch không rõ nguyên nhân.

### 3.6. Đối chiếu GL với sổ phụ

Tổng số dư chi tiết của sổ phụ thuộc cùng phạm vi phải khớp tài khoản GL kiểm soát tương ứng, xét theo:
- Đồng tiền.
- Ngày ghi sổ.
- Chi nhánh/đơn vị.
- Loại sản phẩm.
- Trạng thái bút toán.
- Tài khoản kiểm soát.
- Các khoản đang chuyển tiếp được quy định.

Không so số dư một khách hàng với toàn bộ GL control của ngân hàng. Phải tổng hợp đúng phạm vi và giải thích các tài khoản treo hợp lệ.

## 4. Phân loại trạng thái và tác động đến tiền

| Trạng thái | Sổ cái khách hàng | Số dư khả dụng | Nghĩa vụ cần theo dõi |
|---|---|---|---|
| RECEIVED, chưa reserve | Chưa đổi | Chưa đổi | Lệnh nhận, thời hạn xử lý |
| APPROVED, chưa reserve | Chưa đổi | Theo chính sách | Nghĩa vụ thực hiện/phê duyệt |
| RESERVED | Chưa đổi | Giảm theo reservation | Reservation và hạn mức đang giữ |
| POSTED, chưa settlement | Đã đổi | Reservation được tiêu thụ; tính theo ledger mới | Clearing payable/receivable |
| SETTLED | Đã đổi | Theo ledger và hold còn lại | Đóng nghĩa vụ settlement khi đối chiếu khớp |
| UNKNOWN khi posting chưa rõ | Chưa được giả định đã đổi | Giữ khoản liên quan khỏi khả dụng đến khi rõ | Tra cứu Journal ID, sổ phụ, GL và clearing |
| REJECTED trước ghi sổ | Chưa đổi | Không giữ hoặc giải phóng hold hợp lệ | Lưu lý do từ chối |
| FAILED đã xác minh | Theo bút toán thực tế; không mặc định bằng 0 | Điều chỉnh theo kết quả và reservation | Điều tra nếu đã có một chân bút toán |
| RETURNED | Theo bút toán hoàn/trả thực tế | Tăng/giảm theo bút toán và hạn chế | Đối chiếu khoản tiền trả lại |
| PARTIALLY_POSTED | Chỉ phần đã post làm đổi ledger | Phần đã post và phần còn giữ tách riêng | Phần chưa hoàn tất phải có trạng thái |

Một trạng thái nghiệp vụ tổng quát không thay thế được trạng thái của từng chặng. Ví dụ giao dịch có thể POSTED ở sổ phụ khách hàng nhưng UNKNOWN ở mạng thanh toán. Báo cáo phải thể hiện cả hai chiều.

## 5. Thiết kế phép đo cho giờ cao điểm

### 5.1. Xác định cửa sổ đo

Một phép đo cần ghi:
- Ngày nghiệp vụ và múi giờ.
- Thời điểm bắt đầu/kết thúc nhận lệnh.
- Cửa sổ đo thông lượng.
- Thời điểm chốt trạng thái.
- Thời điểm chạy đối soát sau cửa sổ.
- Kênh, sản phẩm, đồng tiền và loại thanh toán.
- Phiên bản lịch/cut-off áp dụng.

Không chốt số liệu ngay khi kết thúc cửa sổ nhận lệnh nếu giao dịch còn đang được ghi sổ hoặc quyết toán. Báo cáo nên có snapshot tức thời và snapshot sau thời gian hoàn tất đối soát.

### 5.2. Tách tải tiếp nhận và tải hoàn tất

Ví dụ hệ thống nhận 200 lệnh duy nhất/giây nhưng chỉ ghi sổ được 150 lệnh/giây trong cùng khoảng thời gian:
- Hàng đợi chờ ghi sổ tăng 50 lệnh/giây.
- Thời gian chờ có thể tăng dù thời gian xử lý từng lệnh trong core banking vẫn ổn định.
- Reservation có thể tăng vì nhiều lệnh đã được duyệt nhưng chưa ghi sổ.
- Số dư khả dụng bị chiếm dụng lâu hơn.
- Hạn mức ngày có thể bị giữ lâu hơn.

Cần đo tốc độ tăng/giảm backlog, tuổi giao dịch lâu nhất, thời gian drain queue sau peak và tỷ lệ giao dịch quá SLA. Throughput cao nhưng backlog tiếp tục tăng là dấu hiệu năng lực hoàn tất chưa đáp ứng tải đến.

### 5.3. Phân đoạn theo tuyến

Không gộp tất cả loại giao dịch:
- Chuyển nội bộ.
- Chuyển liên ngân hàng theo phiên.
- Chuyển nhanh.
- Chuyển quốc tế.
- Giao dịch thẻ.
- Thu nợ tự động.
- Thu phí.
- Giao dịch tiền mặt.
- Lệnh theo lô doanh nghiệp.

Mỗi tuyến có bước phê duyệt, cut-off, đối tác, clearing và SLA khác nhau. Một tuyến đối tác chậm không nên làm sai lệch chỉ số hiệu năng nội bộ của tuyến khác.

### 5.4. Phân đoạn theo tài khoản và đồng tiền

Báo cáo cần xác định:
- Số tài khoản có giao dịch đồng thời cao.
- Số lệnh trung bình và tối đa trên một tài khoản.
- Tổng số tiền ghi Nợ/Có theo tài khoản.
- Số lần bị từ chối do không đủ khả dụng.
- Số lần reservation cạnh tranh.
- Số giao dịch ngoại tệ và tỷ giá.
- Số giao dịch qua Nostro/correspondent.
- Chênh lệch theo ngày giá trị và ngày ghi sổ.

Tổng số dư toàn ngân hàng có thể vẫn cân bằng trong khi một tài khoản cá nhân bị ghi Nợ trùng và tài khoản khác bị ghi Có thiếu. Cần kiểm tra cả tổng hợp và chi tiết.

## 6. Ví dụ thực hành: một đợt cao điểm chuyển tiền

### 6.1. Bối cảnh giả định

Ngân hàng X xử lý một đợt cao điểm chuyển liên ngân hàng VND. Trong cửa sổ 60 giây, hệ thống nhận 12.000 Transaction ID duy nhất. Do timeout và retry, tổng số thông điệp truyền là 12.600; có 600 attempt bổ sung tham chiếu các Transaction ID đã có.

Mỗi giao dịch trong ví dụ có số tiền trung bình 8.000.000 VND. Tổng giá trị của 12.000 chỉ thị là 96.000.000.000 VND.

Giả định cả 12.000 lệnh chuyển trong ví dụ đều trích từ cùng một tài khoản doanh nghiệp tổng hợp. Tài khoản dùng để minh họa có:
- Số dư sổ cái đầu kỳ: 150.000.000.000 VND.
- Không có biến động khác ngoài các giao dịch trong ví dụ.
- Không có hold cũ.
- 150 lệnh RESERVED có tổng 1.200.000.000 VND.
- 100 lệnh UNKNOWN có tổng 800.000.000 VND; reservation của chúng vẫn được giữ cho đến khi xác định kết quả.
- Hạn mức, phí và các tài khoản khác không được tính vào ví dụ số dư này.

### 6.2. Trạng thái tại snapshot sau cửa sổ nhận lệnh

| Nhóm Transaction ID duy nhất | Số lệnh | Tổng giá trị | Trạng thái tại snapshot |
|---|---:|---:|---|
| Đã POSTED và SETTLED | 11.350 | 90.800.000.000 | Đã ghi sổ, đã quyết toán |
| Đã POSTED, chờ settlement | 250 | 2.000.000.000 | Đã ghi Nợ, clearing còn mở |
| RESERVED, chưa POSTED | 150 | 1.200.000.000 | Giảm khả dụng, chưa giảm ledger |
| Posting UNKNOWN | 100 | 800.000.000 | Chưa xác định có Journal ID/đã ghi sổ hay chưa |
| REJECTED trước POSTED | 150 | 1.200.000.000 | Không tạo tác động tiền |
| **Tổng** | **12.000** | **96.000.000.000** | |

Kiểm tra tổng:
- Số lệnh: 11.350 + 250 + 150 + 100 + 150 = 12.000.
- Giá trị: 90,8 + 2,0 + 1,2 + 0,8 + 1,2 = 96,0 tỷ VND.

600 attempt bổ sung không làm tăng số Transaction ID duy nhất hoặc tổng giá trị chỉ thị. Chúng phải được nối với giao dịch gốc.

### 6.3. Tính throughput và tỷ lệ theo snapshot

Trong cửa sổ 60 giây:
- Tốc độ nhận lệnh duy nhất: 12.000 / 60 = 200 Transaction ID/giây.
- Tốc độ thông điệp: 12.600 / 60 = 210 attempt/giây.
- Tỷ lệ attempt bổ sung trên số Transaction ID duy nhất: 600 / 12.000 = 5%.
- Tỷ lệ đã POSTED: (11.350 + 250) / 12.000 = 96,67%.
- Tỷ lệ đã SETTLED trên số Transaction ID duy nhất: 11.350 / 12.000 = 94,58%.
- Tỷ lệ settlement trên các lệnh đã POSTED: 11.350 / 11.600 = 97,84%.
- Tỷ lệ RESERVED: 150 / 12.000 = 1,25%.
- Tỷ lệ UNKNOWN: 100 / 12.000 = 0,83%.
- Tỷ lệ REJECTED: 150 / 12.000 = 1,25%.

Tỷ lệ POSTED 96,67% không đồng nghĩa tỷ lệ hoàn tất thanh toán 96,67%; 250 lệnh đã ghi sổ nhưng clearing còn mở. 100 lệnh UNKNOWN phải được báo riêng, không đưa vào thành công hoặc thất bại khi chưa có kết quả.

### 6.4. Tính số dư sổ cái đã xác nhận

Các lệnh đã POSTED:
- Đã SETTLED: 90,8 tỷ.
- POSTED, chờ settlement: 2,0 tỷ.
- Tổng ghi Nợ đã xác nhận: 92,8 tỷ VND.

Các lệnh RESERVED 1,2 tỷ chưa ghi sổ; 100 lệnh UNKNOWN 0,8 tỷ chưa xác định; REJECTED 1,2 tỷ không ghi sổ.

\[
\text{Closing Ledger Confirmed}
=
150,0 - 90,8 - 2,0
=
57,2\ \text{tỷ VND}
\]

Số dư sổ cái đã xác nhận tại snapshot là 57,2 tỷ VND. Con số này chưa bao gồm tác động có thể có của 100 lệnh UNKNOWN.

### 6.5. Tính số dư khả dụng tạm thời

Theo giả định reservation UNKNOWN 0,8 tỷ vẫn được giữ để tránh chi tiêu vượt trong lúc tra soát:

\[
\text{Available}
=
57,2 - 1,2 - 0,8
=
55,2\ \text{tỷ VND}
\]

Trong đó:
- 57,2 tỷ là ledger từ các bút toán đã xác nhận.
- 1,2 tỷ là reservation đã xác định.
- 0,8 tỷ là phần UNKNOWN được giữ khỏi khả dụng.
- Không trừ thêm 2,0 tỷ clearing pending vì số tiền này đã được ghi Nợ trong ledger.

Nếu tra cứu xác nhận toàn bộ 0,8 tỷ UNKNOWN đã POSTED, ledger sẽ giảm thêm 0,8 tỷ còn 56,4 tỷ và reservation UNKNOWN được tiêu thụ. Khả dụng vẫn là 55,2 tỷ nếu không có biến động khác:

\[
56,4 - 1,2 = 55,2\ \text{tỷ VND}
\]

Nếu xác nhận cả 0,8 tỷ UNKNOWN đều chưa POSTED và lệnh thất bại, ledger vẫn 57,2 tỷ; reservation 0,8 tỷ được giải phóng, khả dụng tăng lên 56,0 tỷ. Chỉ giải phóng sau khi có kết quả thất bại rõ ràng.

### 6.6. Nghĩa vụ clearing còn tồn

Trong 92,8 tỷ đã ghi Nợ và ghi Có khoản phải trả clearing:
- 90,8 tỷ đã được xác nhận SETTLED.
- 2,0 tỷ còn chờ settlement.

Do đó, khoản phải trả clearing đã xác nhận còn mở là 2,0 tỷ VND. 0,8 tỷ UNKNOWN chưa được cộng vào khoản clearing đã xác nhận vì chưa rõ có Journal ID và bút toán phải trả hay chưa; nó được theo dõi ở danh sách ngoại lệ riêng.

Nếu sau tra soát 0,8 tỷ được xác nhận đã POSTED và đã gửi đi nhưng chưa quyết toán, khoản phải trả clearing tăng lên 2,8 tỷ. Nếu không có bút toán và giao dịch thất bại, không phát sinh clearing payable từ nhóm UNKNOWN.

### 6.7. Bảng đối chiếu cuối snapshot

| Chỉ tiêu | Số tiền | Cách hiểu |
|---|---:|---|
| Số dư đầu kỳ | 150,0 tỷ | Ledger trước đợt cao điểm |
| Ghi Nợ đã POSTED | 92,8 tỷ | 90,8 settled + 2,0 chờ settlement |
| Ledger đã xác nhận | 57,2 tỷ | Chưa tính kết quả UNKNOWN |
| Reservation chưa POSTED | 1,2 tỷ | Giảm khả dụng |
| UNKNOWN đang giữ | 0,8 tỷ | Chờ tra cứu posting |
| Available tạm thời | 55,2 tỷ | Ledger xác nhận trừ hai khoản giữ |
| Clearing payable đã xác nhận còn mở | 2,0 tỷ | Đã ghi Nợ khách hàng, chưa settle |
| Giá trị UNKNOWN chưa phân loại | 0,8 tỷ | Không đưa vào ledger/clearing đã xác nhận |
| Giá trị REJECTED | 1,2 tỷ | Không tạo bút toán |

Không lấy tổng 96 tỷ chỉ thị trừ khỏi số dư. Chỉ 92,8 tỷ đã được POSTED tại snapshot; 1,2 tỷ reserved và 0,8 tỷ UNKNOWN được xử lý ở lớp khả dụng; 1,2 tỷ rejected không có tác động tiền.

## 7. Đối chiếu từng loại nghĩa vụ

### 7.1. Clearing payable

Với 250 giao dịch đã POSTED nhưng chờ settlement, hồ sơ từng giao dịch phải có:
- Transaction ID.
- Journal ID ghi Nợ khách hàng.
- Journal ID ghi Có clearing payable.
- Clearing reference/End-to-End ID.
- Ngày gửi, ngày giá trị và phiên thanh toán.
- Số tiền, đồng tiền.
- Trạng thái đối tác.
- Tuổi khoản.
- Người chịu trách nhiệm tra soát.

Tổng 2 tỷ phải khớp tổng các dòng clearing payable tương ứng. Khi đối tác xác nhận settlement, tất toán đúng phần giao dịch đó; không tất toán cả batch nếu chỉ một phần đã được quyết toán.

### 7.2. Reservation

Với 150 lệnh tổng 1,2 tỷ:
- Mỗi lệnh có một Reservation ID.
- Reservation tham chiếu Transaction ID.
- Có ngày tạo, expiry và trạng thái.
- Khi ghi sổ, reservation chuyển thành consumed.
- Khi từ chối/hủy/thất bại đã xác minh, reservation giải phóng.
- Khi UNKNOWN, reservation vẫn giữ cho đến khi tra cứu.
- Retry không tạo reservation thứ hai.

Tổng reservation active phải khớp tổng số dư bị giữ khỏi khả dụng. Không được vừa trừ tiền trên ledger vừa để reservation cùng giao dịch active.

### 7.3. Giao dịch UNKNOWN

Với 100 lệnh tổng 0,8 tỷ:
- Tra cứu Transaction ID gốc.
- Tìm Journal ID trong sổ phụ.
- Tìm bút toán GL tương ứng.
- Kiểm tra tài khoản clearing/Nostro.
- Kiểm tra trạng thái gửi/nhận từ đối tác.
- So sánh số tiền, đồng tiền, tài khoản nguồn/đích và reference.
- Xác định có reservation còn active không.
- Lưu người xử lý và thời hạn xử lý.

Kết quả tra cứu phải đưa mỗi lệnh về một trạng thái xác định:
1. Đã POSTED: giữ bút toán gốc, tiêu thụ reservation và theo dõi settlement.
2. Chưa POSTED, chưa gửi: tiếp tục pending hoặc hủy theo quyền.
3. Đã gửi nhưng chưa rõ đối tác: tiếp tục UNKNOWN, không gửi lệnh mới.
4. Thất bại xác định: giải phóng reservation và ghi lý do.
5. Đã settlement nhưng chưa có Journal ID: xử lý late posting theo quy trình có phê duyệt, kiểm tra không ghi trùng.

### 7.4. Rejected

150 lệnh bị từ chối trước POSTED:
- Không có Journal ID tiền gửi.
- Không có clearing payable.
- Nếu đã tạo reservation sơ bộ, phải giải phóng đúng một lần.
- Lưu mã lý do như không đủ khả dụng, vượt hạn mức, sai thông tin, vi phạm điều kiện sản phẩm hoặc bị từ chối theo kiểm soát.
- Không tính vào số lệnh đã POSTED/SETTLED.
- Không coi từ chối hợp lệ là lỗi ghi sổ.

### 7.5. Tiền đến và suspense

Nếu trong cùng giờ cao điểm có giao dịch nhận tiền:
- Đếm riêng lệnh nhận tiền duy nhất.
- Đối chiếu sao kê clearing/Nostro.
- Ghi Có khách hàng khi thỏa điều kiện xác định người hưởng và ghi sổ.
- Nếu tiền về nhưng chưa xác định tài khoản, theo dõi suspense với mã tham chiếu.
- Nếu chưa có bằng chứng tiền về, không tạo số dư khách hàng.
- Đối chiếu số dư suspense theo tuổi khoản và người phụ trách.

Không bù trừ một khoản tiền đến chưa rõ người hưởng với khoản chuyển đi đang chờ chỉ để tổng GL nhìn cân bằng.

## 8. Phân biệt retry với hai giao dịch hợp lệ

### 8.1. Retry cùng Transaction ID

Khách hàng gửi TX-700 chuyển 8.000.000 VND. Ngân hàng đã ghi Nợ và tạo Journal ID, nhưng phản hồi đến ứng dụng bị timeout. Kênh gửi lại TX-700 với Message ID mới.

Kết quả đúng:
- Một Transaction ID: TX-700.
- Nhiều Message ID/attempt có thể tồn tại.
- Một tác động ghi Nợ 8 triệu.
- Một khoản clearing payable tương ứng.
- Một lần tiêu thụ hạn mức.
- Một trạng thái gốc được trả lại cho các attempt sau.
- Không tạo Journal ID ghi Nợ thứ hai.

Nếu phản hồi của attempt đầu bị mất, tra cứu theo Transaction ID gốc và Journal ID. Không kết luận thất bại chỉ từ timeout phía client.

### 8.2. Hai lệnh độc lập cùng trừ một tài khoản

Khách hàng lập:
- TX-701 chuyển 8.000.000 VND cho Nhà cung cấp M.
- TX-702 chuyển 8.000.000 VND cho Nhà cung cấp M.

Hai lệnh có Transaction ID riêng và hai chỉ thị thanh toán riêng. Nếu cả hai hợp lệ:
- Có hai giao dịch duy nhất.
- Có hai Journal ID ghi Nợ.
- Tổng ghi Nợ 16 triệu.
- Có hai khoản clearing payable hoặc hai dòng tham chiếu trong batch.
- Hạn mức bị tiêu thụ 16 triệu.
- Đối soát theo từng giao dịch, dù cùng người hưởng và cùng số tiền.

Không được loại TX-702 chỉ vì dữ liệu giống TX-701. Kiểm soát trùng lặp dựa trên định danh chỉ thị và quy tắc sản phẩm; cảnh báo giao dịch giống nhau chỉ hỗ trợ tra soát, không tự thay thế quyết định nghiệp vụ.

### 8.3. Báo cáo attempt và transaction

Ví dụ:
- 10.000 Transaction ID duy nhất.
- 500 attempt retry bổ sung.
- Tổng thông điệp 10.500.
- 9.800 Transaction ID đã POSTED.

Báo cáo đúng là 9.800 lệnh duy nhất đã POSTED trên 10.000 lệnh duy nhất; không báo 10.300 lệnh thành công bằng cách cộng retry. Tỷ lệ attempt phải được báo riêng.

### 8.4. Hai retry đến đồng thời

Nếu hai attempt của cùng Transaction ID đến gần như đồng thời:
- Chỉ một giao dịch gốc được tạo.
- Attempt còn lại liên kết với giao dịch gốc.
- Chỉ một reservation.
- Chỉ một Journal ID tiền có hiệu lực.
- Cùng một kết quả nghiệp vụ được trả lại.
- Nếu xử lý gốc chưa rõ, cả hai attempt nhận trạng thái pending/UNKNOWN phù hợp.

### 8.5. Hai lệnh độc lập đến đồng thời

Nếu TX-701 và TX-702 cùng đến trên một tài khoản:
- Kiểm tra số dư khả dụng và hạn mức theo tổng tác động.
- Không để cả hai cùng đọc một số dư cũ rồi cùng vượt số dư.
- Mỗi lệnh giữ reservation riêng.
- Một lệnh có thể được chấp nhận, lệnh kia bị từ chối hoặc chờ theo quy tắc.
- Nếu đủ khả dụng và hạn mức cho cả hai, cả hai được ghi sổ riêng.

## 9. Tính đúng của số dư dưới tải cao

### 9.1. Kiểm soát theo tài khoản nguồn

Với từng tài khoản, tại mọi thời điểm phải kiểm tra:

\[
\text{Available}
=
\text{Ledger}
-
\text{Holds}
-
\text{Reservations}
-
\text{Restrictions}
+
\text{Eligible Overdraft}
\]

Mỗi lệnh mới phải dùng số dư khả dụng sau khi tính các reservation của lệnh đã được chấp nhận trước đó. Không dùng snapshot số dư cũ cho nhiều yêu cầu đồng thời mà không kiểm soát tổng số tiền đã giữ.

### 9.2. Tính nguyên tử của bút toán

Với chuyển nội bộ:
- Ghi Nợ tài khoản nguồn.
- Ghi Có tài khoản đích.
- Cả hai chân cùng có kết quả nhất quán theo Journal ID/transaction posting.
- Không để một tài khoản bị đổi số dư mà tài khoản còn lại không được xử lý và không có khoản treo hợp lệ.

Với chuyển liên ngân hàng:
- Ghi Nợ tiền gửi khách hàng.
- Ghi Có clearing payable.
- Khi settlement, giảm payable và giảm Nostro/tiền thanh toán theo sơ đồ.
- Không ghi Nợ khách hàng lần hai khi nhận xác nhận settlement.

### 9.3. Kiểm tra thứ tự và cạnh tranh hạn mức

Nếu hai lệnh cùng tài khoản nguồn được chấp nhận:
- Reservation của lệnh đầu phải được tính khi kiểm tra lệnh sau.
- Hạn mức ngày phải tính cả lệnh đã dùng và đang giữ theo chính sách.
- Retry cùng Transaction ID không tiêu thụ thêm hạn mức.
- Hai Transaction ID độc lập tiêu thụ riêng.
- Hạn mức reset theo ngày nghiệp vụ/múi giờ đã cấu hình, không theo đồng hồ thiết bị.

### 9.4. Số dư âm và thấu chi

Không phải mọi số dư âm đều là lỗi; tài khoản có thấu chi được duyệt có thể có số dư khả dụng hoặc số dư sổ cái âm theo sản phẩm. Đối chiếu phải kiểm tra:
- Hạn mức thấu chi có hiệu lực.
- Phần đã sử dụng.
- Phần còn khả dụng.
- Lãi/phí thấu chi.
- Giao dịch nào đã tiêu thụ hạn mức.
- Giao dịch nào bị chặn do vượt hạn mức.

Không dùng thấu chi để che bút toán ghi Nợ trùng hoặc thiếu ghi Có.

### 9.5. Phí, lãi và khoản vay trong đợt cao điểm

Nếu tải cao gồm thu phí/thu nợ:
- Phí phải có biểu phí và cấu phần riêng.
- Thu nợ phải phân bổ gốc, lãi, phí theo thứ tự sản phẩm.
- Một khoản thu không được phân bổ hai lần khi batch retry.
- Dư nợ gốc chỉ giảm theo phần gốc thực tế đã thu.
- Lãi phải thu và phí phải thu được tất toán riêng.
- Hạn mức khoản vay quay vòng chỉ khôi phục theo điều kiện hợp đồng.
- Ngày ghi sổ và ngày giá trị phải được đối chiếu.

## 10. Đo độ trễ và chất lượng xử lý

### 10.1. Chỉ số theo chặng

| Chặng | Thời điểm bắt đầu | Thời điểm kết thúc | Chỉ số |
|---|---|---|---|
| Tiếp nhận | Ngân hàng nhận yêu cầu | Cấp Transaction ID/trả trạng thái nhận | p50/p95/p99 |
| Kiểm tra | Bắt đầu xác thực nghiệp vụ | Có kết quả đủ/không đủ điều kiện | p95/p99, tỷ lệ lỗi dữ liệu |
| Phê duyệt | Chuyển đến người duyệt | Hoàn tất cấp cuối | Thời gian chờ và thời gian thao tác |
| Reservation | Bắt đầu giữ tiền/hạn mức | Có Reservation ID | p95/p99, tỷ lệ giữ trùng |
| Posting | Đưa vào ghi sổ | Có Journal ID và kết quả rõ | p95/p99, tỷ lệ posting UNKNOWN |
| Gửi thanh toán | Đưa thông điệp ra tuyến | Có mã nhận từ đối tác | p95/p99 nội bộ và queue lag |
| Settlement | Đối tác nhận/tiếp nhận | Có xác nhận quyết toán | Tỷ lệ settle, tuổi clearing |
| Reconciliation | Bắt đầu đối chiếu | Chênh lệch được giải thích/đóng | Thời gian xử lý và tuổi UNKNOWN |
| EOD | Bắt đầu khóa ngày | Snapshot và báo cáo được xác nhận | Thời gian hoàn tất, mismatch |

### 10.2. Ví dụ SLA minh họa

Ngân hàng có thể đặt mục tiêu nội bộ giả định:
- Tiếp nhận và trả mã tham chiếu: p95 không quá 2 giây, p99 không quá 5 giây.
- Kiểm tra số dư/hạn mức và tạo reservation: p95 không quá 1 giây, p99 không quá 3 giây.
- Ghi sổ nội bộ sau khi đủ điều kiện: p95 không quá 3 giây, p99 không quá 8 giây.
- Đưa lệnh vào hàng đợi thanh toán sau POSTED: p95 không quá 2 giây, p99 không quá 5 giây.
- Tra soát UNKNOWN nội bộ: có SLA theo tuổi khoản và loại tuyến, không gộp với thời gian settlement của đối tác.

Đây là ví dụ để minh họa cách định nghĩa SLA, không phải chuẩn áp dụng cho mọi ngân hàng. Thời gian settlement bên ngoài cần đo theo lịch và cam kết của hệ thống thanh toán/đối tác.

### 10.3. Backlog và thời gian drain

Báo cáo:
- Số lệnh đang chờ theo từng hàng đợi nghiệp vụ.
- Tổng giá trị tiền đang chờ.
- Tuổi lệnh lâu nhất.
- Tốc độ vào hàng đợi.
- Tốc độ xử lý ra.
- Số lệnh vượt SLA.
- Thời gian cần để xử lý hết backlog sau peak.

Nếu tốc độ đến cao hơn tốc độ hoàn tất kéo dài, backlog tăng và reservation có thể giữ tiền khách hàng quá lâu. Cần đánh giá ảnh hưởng đến khả dụng và thông báo khách hàng.

### 10.4. Timeout và retry rate

Theo dõi:
- Tỷ lệ timeout theo kênh và tuyến.
- Số attempt trung bình trên một Transaction ID.
- Số Transaction ID có retry.
- Số retry sau khi giao dịch đã POSTED.
- Số retry trong trạng thái UNKNOWN.
- Số xung đột cùng Transaction ID nhưng payload khác.
- Số giao dịch bị tạo trùng Journal ID hoặc tác động tiền.

Retry tăng có thể làm tăng tải truyền thông điệp mà không tăng số lệnh nghiệp vụ. Báo cáo phải tách hai loại tải này.

### 10.5. Tỷ lệ sai lệch

Các chỉ số quan trọng:
- Số tài khoản có số dư sổ phụ không khớp phép tính.
- Số Journal ID không cân bằng.
- Số Transaction ID có nhiều hơn một tác động tiền ngoài quy tắc.
- Số reservation không có giao dịch gốc.
- Số reservation đã POSTED nhưng chưa consume.
- Số clearing payable không có Transaction ID.
- Số settlement không tìm được bút toán gốc.
- Số khoản suspense vượt SLA.
- Số chênh lệch GL/subledger chưa giải thích.
- Tổng giá trị các khoản UNKNOWN.

Tỷ lệ mismatch nhỏ vẫn có thể đại diện số tiền trọng yếu. Luôn báo cả số lượng và giá trị.

## 11. Xử lý giao dịch UNKNOWN trong đợt cao điểm

### 11.1. Phân loại UNKNOWN

UNKNOWN có thể xuất hiện ở nhiều điểm:
- Không rõ ngân hàng đã nhận lệnh hay chưa.
- Đã nhận nhưng chưa rõ đã tạo reservation.
- Không rõ Journal ID đã được tạo.
- Đã ghi Nợ khách hàng nhưng chưa rõ gửi thanh toán.
- Đã gửi thanh toán nhưng chưa rõ đối tác nhận.
- Đã có xác nhận đối tác nhưng chưa rõ ghi Có người hưởng.
- Đã quyết toán nhưng phản hồi về kênh bị mất.
- Batch chạy timeout nhưng chưa rõ từng dòng đã xử lý đến đâu.

Không dùng một trạng thái UNKNOWN chung để bỏ qua khác biệt. Mỗi UNKNOWN cần ghi rõ chặng chưa rõ và bằng chứng cần tra cứu.

### 11.2. Hồ sơ tra soát tối thiểu

Mỗi khoản cần:
- Transaction ID gốc.
- Message ID/attempt.
- Tài khoản nguồn/đích.
- Số tiền và đồng tiền.
- Thời điểm nhận và ngày nghiệp vụ.
- Journal ID nếu có.
- Reservation ID nếu có.
- Clearing/End-to-End Reference.
- Mã đối tác và kết quả truy vấn.
- Số dư trước/sau liên quan.
- Trạng thái Nợ/Có.
- Tuổi khoản.
- Người xử lý và hạn hoàn tất.

### 11.3. Quy tắc xử lý theo bằng chứng

| Bằng chứng tra cứu | Kết luận | Hành động |
|---|---|---|
| Có Journal ID và bút toán cân bằng | Đã POSTED | Không ghi sổ lại; tiếp tục theo dõi settlement |
| Không có Journal ID, không có bút toán và có xác nhận chưa post | Chưa POSTED | Có thể tiếp tục hoặc hủy theo quyền |
| Có clearing reference và xác nhận settlement | Đã quyết toán | Tất toán nghĩa vụ clearing; không ghi Nợ khách hàng lần nữa |
| Có bút toán ghi Nợ nhưng không có chân clearing | Posting không hoàn chỉnh | Đưa vào xử lý sai lệch; không tự tạo lệnh mới |
| Có tiền vào Nostro nhưng chưa xác định người hưởng | Tiền nhận chưa phân bổ | Theo dõi suspense và tra cứu beneficiary |
| Không có phản hồi và không đủ bằng chứng | Chưa rõ | Giữ UNKNOWN/reservation và tiếp tục tra soát |

### 11.4. Thứ tự ưu tiên

Ưu tiên tra soát theo:
1. Có khả năng gây ghi Nợ/Có trùng.
2. Ảnh hưởng lớn đến số dư khả dụng hoặc hạn mức.
3. Đã ghi Nợ khách hàng nhưng clearing/đối tác chưa rõ.
4. Có tiền vào Nostro nhưng chưa phân bổ người hưởng.
5. Sắp hết SLA hoặc đã quá hạn.
6. Giá trị lớn hoặc khách hàng doanh nghiệp có lịch thanh toán quan trọng.

Không ưu tiên chỉ dựa trên số lượng; một khoản UNKNOWN giá trị lớn có thể quan trọng hơn nhiều khoản nhỏ.

## 12. Đối soát cuối đợt cao điểm và cuối ngày

### 12.1. Đối soát theo Transaction ID

Đối chiếu từng lệnh:
- Một Transaction ID có một hồ sơ gốc.
- Mọi attempt tham chiếu đúng giao dịch gốc.
- Một tác động ghi sổ tiền có hiệu lực, trừ nghiệp vụ điều chỉnh hợp lệ.
- Một hoặc nhiều Journal ID phải được giải thích theo sơ đồ bút toán.
- Settlement/return phải tham chiếu giao dịch gốc.
- Reservation phải được consume hoặc release theo kết quả.

### 12.2. Đối soát sổ phụ khách hàng

Với từng tài khoản:
- Opening ledger.
- Tổng posted credits.
- Tổng posted debits.
- Reversal/adjustments.
- Closing ledger.
- Active holds.
- Active reservations.
- Restrictions.
- Available balance.
- Hạn mức đã dùng/đang giữ/còn lại.

Nếu có nhiều đồng tiền, tính riêng từng đồng tiền; không cộng số dư VND và USD thành một con số đối chiếu.

### 12.3. Đối soát GL

Đối chiếu tổng sổ phụ với tài khoản GL kiểm soát:
- Cùng đồng tiền.
- Cùng ngày ghi sổ.
- Cùng phạm vi tài khoản.
- Cùng trạng thái bút toán.
- Có giải thích cho các tài khoản trung gian.

Từng Journal ID phải cân bằng. Tổng Nợ/Có toàn hệ thống cân bằng không đảm bảo từng tài khoản khách hàng đúng; cần đối chiếu chi tiết theo tài khoản và Transaction ID.

### 12.4. Đối soát clearing và Nostro

Đối chiếu:
- Tổng lệnh đã POSTED.
- Tổng khoản payable đã tạo.
- Tổng settlement được xác nhận.
- Tổng return/refund đã ghi nhận.
- Payable còn mở.
- Chênh lệch ngày giá trị.
- Phí correspondent.
- Khoản chưa nhận được sao kê.
- Giao dịch UNKNOWN.

Settlement một phần phải phân bổ theo từng giao dịch hoặc reference; không đóng cả batch nếu một số lệnh vẫn pending.

### 12.5. Đối soát hạn mức và reservation

Đối chiếu:
- Hạn mức ngày theo ngày nghiệp vụ.
- Số đã sử dụng.
- Số đang giữ.
- Số đã giải phóng.
- Số còn lại.
- Reservation có Transaction ID.
- Reservation của giao dịch đã POSTED phải được consume.
- Reservation của giao dịch REJECTED/FAILED/CANCELLED phải release.
- Reservation UNKNOWN phải giữ đến khi có kết quả.

Không reset hạn mức hoặc xóa reservation để làm báo cáo cuối ngày cân bằng nếu chưa giải thích được trạng thái giao dịch.

### 12.6. Báo cáo nghĩa vụ còn tồn

Bảng tổng hợp nên có:
- Loại nghĩa vụ.
- Số giao dịch.
- Tổng giá trị.
- Đồng tiền.
- Ngày phát sinh.
- Tuổi khoản.
- Trạng thái.
- Đối tác/hệ thống liên quan.
- Tài khoản GL.
- Người xử lý.
- SLA và hạn hoàn tất.
- Kết quả đối soát gần nhất.

Nghĩa vụ còn tồn phải chuyển sang ngày tiếp theo cùng mã tham chiếu và trạng thái; không tự biến mất khi khóa ngày.

## 13. Các lỗi báo cáo thường gặp

| Cách đo sai | Vì sao sai | Cách đo đúng |
|---|---|---|
| Cộng mọi attempt thành số giao dịch | Retry bị đếm như giao dịch mới | Đếm Transaction ID duy nhất và báo attempt riêng |
| Đếm ACCEPTED là thành công | Chưa chắc đã POSTED | Báo riêng received/approved/posted/settled |
| Đếm POSTED là đã quyết toán | Clearing có thể còn mở | Đối chiếu settlement và payable |
| Không tính reservation vào khả dụng | Có thể cho khách chi vượt | Trừ reservation active theo chính sách |
| Trừ reservation sau khi đã ghi Nợ | Giảm khả dụng hai lần | Consume reservation khi POSTED |
| Bỏ UNKNOWN khỏi báo cáo | Che giấu rủi ro tiền | Báo số lượng, giá trị, tuổi khoản và người xử lý |
| Coi UNKNOWN là FAILED | Có thể gửi lại và ghi trùng | Tra cứu Journal ID/đối tác trước khi retry |
| Cộng tiền đến chưa xác minh vào ledger | Tăng số dư không có căn cứ | Chỉ post khi đủ bằng chứng |
| Bù trừ payable với suspense tùy tiện | Che giấu nghĩa vụ khác bản chất | Đối soát từng tài khoản và reference |
| Chỉ so tổng GL | Một số tài khoản vẫn có thể sai | So GL control với tổng sổ phụ cùng phạm vi và từng Journal ID |
| Đóng batch khi một phần chưa settle | Mất nghĩa vụ còn mở | Settlement theo từng giao dịch/reference |
| Dùng trung bình độ trễ | Che khuất đuôi chậm | Báo p50/p95/p99 và tuổi backlog |
| Chỉ báo TPS | Không biết kết quả tiền | Báo TPS cùng posting, settlement, balances và liabilities |
| Gộp VND/USD | Không có ý nghĩa kế toán trực tiếp | Đối chiếu theo từng đồng tiền |
| Gộp hai lệnh độc lập giống dữ liệu | Bỏ sót giao dịch hợp lệ | Dựa Transaction ID và chỉ thị riêng |
| Tạo Journal ID mới khi retry | Ghi sổ trùng | Tra cứu giao dịch gốc và trả kết quả cũ |
| Release UNKNOWN khi hết timeout | Có thể giải phóng tiền đã thực sự chuyển | Giữ cho đến khi xác minh kết quả |
| Đưa khoản clearing pending vào số dư khả dụng lần nữa | Trừ tiền hai lần | Ledger đã phản ánh debit; payable theo dõi riêng |
| Bỏ phí/lãi khỏi đối chiếu | Tổng số dư có thể lệch | Đối chiếu từng cấu phần và tài khoản đối ứng |
| Chạy lại batch toàn bộ sau lỗi | Ghi trùng dòng đã thành công | Chạy lại theo từng Transaction ID chưa xác định |

## 14. Yêu cầu quản trị khi tải cao

### 14.1. Ngưỡng cảnh báo theo nghiệp vụ

Ngân hàng nên cấu hình ngưỡng theo:
- p95/p99 của từng chặng.
- Tốc độ tăng backlog.
- Số lệnh UNKNOWN.
- Tổng giá trị UNKNOWN.
- Tuổi clearing payable.
- Số reservation vượt thời hạn.
- Tỷ lệ mismatch GL/subledger.
- Số Journal ID không cân bằng.
- Số tài khoản có khả dụng âm ngoài hạn mức.
- Số lần retry trên một Transaction ID.

Ngưỡng cần gắn với hành động cụ thể: cảnh báo, giảm tốc độ nhận lệnh, chuyển tuyến, tăng nhân sự đối soát, tạm dừng một loại giao dịch hoặc escalated theo quy trình. Không tự động từ chối mọi giao dịch chỉ vì một chỉ số tổng hợp vượt ngưỡng nếu chưa xác định phạm vi ảnh hưởng.

### 14.2. Tạm dừng và tiếp tục nhận lệnh

Nếu ngân hàng phải hạn chế một tuyến:
- Xác định loại giao dịch và kênh bị ảnh hưởng.
- Xác định lệnh đã nhận, đã duyệt, đã reserve, đã POSTED và đã gửi.
- Thông báo đúng trạng thái cho khách hàng.
- Giữ nguyên Transaction ID và reservation của lệnh đã nhận.
- Không chuyển lệnh đã POSTED thành REJECTED.
- Khi tiếp tục, tra cứu trạng thái các lệnh UNKNOWN trước khi gửi lại.
- Đối soát backlog và nghĩa vụ clearing.

### 14.3. Tính đúng của số dư quan trọng hơn chỉ số tiếp nhận

Khi có sự cố, ngân hàng phải biết số tiền nào đã ghi sổ, số tiền nào đang giữ, số tiền nào đã quyết toán và số tiền nào chưa rõ. Không dùng bút toán tạm hoặc chỉnh trực tiếp số dư để đạt mục tiêu TPS hay thời gian EOD.

### 14.4. Trách nhiệm xử lý nghĩa vụ

Mỗi loại nghĩa vụ cần:
- Đơn vị sở hữu.
- Người phụ trách.
- SLA xử lý.
- Nguồn dữ liệu đối chiếu.
- Bằng chứng cần có để đóng.
- Quy tắc escalated.
- Cách chuyển tiếp qua ngày nghiệp vụ.

Không để khoản clearing, suspense hoặc UNKNOWN chỉ có mã trạng thái mà không có chủ sở hữu và hạn xử lý.

## 15. Hồ sơ dữ liệu phục vụ đo lường và kiểm toán

| Nhóm | Trường dữ liệu tối thiểu |
|---|---|
| Giao dịch | Transaction ID, loại giao dịch, kênh, số tiền, đồng tiền |
| Attempt | Message ID, attempt number, thời điểm gửi/nhận, mã phản hồi |
| Khách hàng/tài khoản | Customer ID, Account ID, trạng thái tài khoản |
| Thời gian | Received At, Approved At, Reserved At, Posted At, Settled At |
| Ngày nghiệp vụ | Business Date, Posting Date, Value Date, Settlement Date |
| Trạng thái | Trạng thái nghiệp vụ, trạng thái posting, trạng thái settlement |
| Bút toán | Journal ID, tài khoản Nợ/Có, số tiền, đồng tiền |
| Số dư | Opening/Closing Ledger, Available Balance, hold, reservation |
| Hạn mức | Limit, used, reserved, released, remaining |
| Thanh toán | Clearing Reference, End-to-End ID, Nostro, đối tác |
| UNKNOWN | Chặng chưa rõ, tuổi khoản, bằng chứng thiếu, người xử lý |
| Đối soát | Snapshot ID, nguồn dữ liệu, chênh lệch, kết quả |
| Hiệu năng | Queue wait, processing duration, p50/p95/p99, throughput |
| Kiểm toán | Người lập/duyệt, mã lý do, phiên bản quy tắc, lịch sử thay đổi |

Các mốc thời gian phải dùng cùng quy ước múi giờ hoặc lưu rõ múi giờ. Dữ liệu phải đủ để tái dựng trạng thái giao dịch tại thời điểm snapshot và kết quả sau đối soát.

## 16. Tiêu chí nghiệm thu nghiệp vụ

| Mã | Điều kiện kiểm tra | Kết quả mong đợi |
|---|---|---|
| BANK-PEAK-01 | Đếm số lệnh trong cửa sổ peak | Đếm Transaction ID duy nhất, attempt báo riêng |
| BANK-PEAK-02 | Một Transaction ID được gửi lại nhiều lần | Chỉ tính một giao dịch nghiệp vụ |
| BANK-PEAK-03 | Hai Transaction ID độc lập cùng số tiền/người hưởng | Đếm hai giao dịch riêng |
| BANK-PEAK-04 | Đo throughput tiếp nhận | Tính theo lệnh duy nhất/giây |
| BANK-PEAK-05 | Đo throughput thông điệp | Tính cả retry và ghi rõ là attempt rate |
| BANK-PEAK-06 | Đo throughput POSTED | Chỉ tính giao dịch có Journal ID và kết quả ghi sổ |
| BANK-PEAK-07 | Đo throughput SETTLED | Chỉ tính giao dịch có xác nhận settlement |
| BANK-PEAK-08 | Báo tỷ lệ thành công | Nêu rõ mẫu số và trạng thái được tính |
| BANK-PEAK-09 | Đo p50/p95/p99 tiếp nhận | Dùng mốc thời gian và cửa sổ đo xác định |
| BANK-PEAK-10 | Đo p95/p99 posting | Tách khỏi thời gian settlement bên ngoài |
| BANK-PEAK-11 | Đo p95/p99 settlement | Dựa trên xác nhận đối tác/hệ thống thanh toán |
| BANK-PEAK-12 | Backlog tăng trong peak | Báo tốc độ tăng, tuổi và thời gian drain |
| BANK-PEAK-13 | Một lệnh RESERVED | Ledger chưa đổi; available giảm đúng reservation |
| BANK-PEAK-14 | Một lệnh POSTED từ reservation | Ledger đổi; reservation được consume, không trừ hai lần |
| BANK-PEAK-15 | Một lệnh REJECTED trước posting | Không tạo bút toán tiền |
| BANK-PEAK-16 | Một lệnh FAILED đã xác minh | Xử lý ledger/reservation theo bằng chứng thực tế |
| BANK-PEAK-17 | Một lệnh UNKNOWN khi posting chưa rõ | Giữ tiền/hạn mức liên quan đến khi tra soát |
| BANK-PEAK-18 | Retry của lệnh UNKNOWN | Không tạo Transaction ID hoặc Journal ID tiền mới |
| BANK-PEAK-19 | Một lệnh POSTED nhưng chờ settlement | Ledger giảm; clearing payable còn mở |
| BANK-PEAK-20 | Settlement của lệnh đã POSTED | Tất toán clearing, không ghi Nợ khách hàng lần hai |
| BANK-PEAK-21 | Hai lệnh độc lập cùng tài khoản nguồn | Kiểm tra tổng reservation/ghi Nợ và hạn mức |
| BANK-PEAK-22 | Hai attempt cùng Transaction ID đến đồng thời | Chỉ một giao dịch gốc và một tác động tiền |
| BANK-PEAK-23 | Hai Transaction ID độc lập đến đồng thời | Mỗi lệnh được đánh giá và ghi nhận riêng |
| BANK-PEAK-24 | Retry cùng ID nhưng payload khác | Báo xung đột, không ghi đè giao dịch gốc |
| BANK-PEAK-25 | Tính closing ledger | Opening + posted credits - posted debits khớp |
| BANK-PEAK-26 | Tính available balance | Trừ đúng hold/reservation/restriction còn active |
| BANK-PEAK-27 | Reservation được giải phóng | Available tăng đúng một lần, ledger không đổi |
| BANK-PEAK-28 | Reservation chuyển thành posting | Không vừa giữ chỗ vừa giảm khả dụng lần hai |
| BANK-PEAK-29 | Bút toán chuyển liên ngân hàng | Nợ tiền gửi, Có clearing payable theo sơ đồ |
| BANK-PEAK-30 | Settlement clearing | Nợ payable, Có Nostro/tiền thanh toán theo sơ đồ |
| BANK-PEAK-31 | Chuyển nội bộ | Nợ tài khoản nguồn và Có tài khoản đích nhất quán |
| BANK-PEAK-32 | Mỗi Journal ID | Tổng Nợ bằng tổng Có theo đồng tiền/quy tắc FX |
| BANK-PEAK-33 | GL control và sổ phụ | Tổng sổ phụ cùng phạm vi khớp GL control |
| BANK-PEAK-34 | Một tài khoản khách hàng | Số dư khớp phép tính theo Transaction ID/Journal ID |
| BANK-PEAK-35 | Clearing payable còn mở | Có danh sách giao dịch, số tiền, tuổi khoản và người xử lý |
| BANK-PEAK-36 | Clearing settlement một phần | Chỉ đóng phần có xác nhận; phần còn lại vẫn mở |
| BANK-PEAK-37 | Tiền vào chưa rõ người hưởng | Theo dõi suspense, không ghi Có sai tài khoản |
| BANK-PEAK-38 | Tiền đến đã xác nhận và đủ thông tin | Ghi Có đúng một lần và có Journal ID |
| BANK-PEAK-39 | UNKNOWN có Journal ID | Không ghi sổ lại; xác minh bút toán gốc |
| BANK-PEAK-40 | UNKNOWN không có Journal ID nhưng chưa có kết luận | Giữ trạng thái và reservation, không retry thành lệnh mới |
| BANK-PEAK-41 | UNKNOWN được xác nhận FAILED | Giải phóng reservation và lưu bằng chứng |
| BANK-PEAK-42 | UNKNOWN được xác nhận POSTED | Consume reservation và theo dõi clearing |
| BANK-PEAK-43 | UNKNOWN được xác nhận SETTLED | Tất toán nghĩa vụ clearing theo giao dịch gốc |
| BANK-PEAK-44 | Đo số tiền UNKNOWN | Báo cả số lượng, tổng giá trị và đồng tiền |
| BANK-PEAK-45 | Đo tuổi nghĩa vụ còn tồn | Phân nhóm theo SLA và ngày làm việc |
| BANK-PEAK-46 | Đối chiếu reservation | Mỗi reservation có Transaction ID và trạng thái |
| BANK-PEAK-47 | Reservation của giao dịch đã POSTED | Không còn ở trạng thái active |
| BANK-PEAK-48 | Reservation của giao dịch bị từ chối | Được release đúng một lần |
| BANK-PEAK-49 | Đối chiếu hạn mức ngày | Used + reserved + remaining khớp hạn mức theo quy tắc |
| BANK-PEAK-50 | Retry của giao dịch đã POSTED | Không tiêu thụ hạn mức hoặc ghi Nợ thêm |
| BANK-PEAK-51 | Thu phí trong peak | Phí có căn cứ, Journal ID và không thu trùng |
| BANK-PEAK-52 | Thu nợ trong peak | Phân bổ gốc/lãi/phí đúng và không chạy batch trùng |
| BANK-PEAK-53 | Giao dịch ngoại tệ | Đối chiếu theo từng đồng tiền, tỷ giá và ngày giá trị |
| BANK-PEAK-54 | Đối chiếu Nostro/correspondent | Khớp reference, số tiền, đồng tiền và settlement |
| BANK-PEAK-55 | Reversal/return một phần | Tham chiếu giao dịch gốc và chỉ điều chỉnh phần có căn cứ |
| BANK-PEAK-56 | Batch chạy lại sau timeout | Không tạo bút toán hoặc settlement trùng |
| BANK-PEAK-57 | Đối soát cuối peak | Tách posted, settled, reserved, rejected, UNKNOWN và clearing pending |
| BANK-PEAK-58 | EOD có nghĩa vụ chưa tất toán | Chuyển tiếp đủ mã tham chiếu, giá trị, tuổi khoản và người xử lý |
| BANK-PEAK-59 | Đạt SLA p95/p99 | Đạt ngưỡng đã thống nhất theo từng chặng, không che thời gian đối tác |
| BANK-PEAK-60 | Tải cao và nhiều retry đồng thời | Không sai số dư, không vượt hạn mức, không mất lệnh độc lập và đối soát được mọi UNKNOWN |

## 17. Kết luận kiểm tra

Kết quả xử lý tải cao chỉ đáng tin khi số lệnh duy nhất, trạng thái nghiệp vụ, bút toán, số dư và nghĩa vụ còn tồn cùng giải thích được một chuỗi sự kiện. TPS và thời gian phản hồi cần được đo theo từng chặng; p95/p99 và backlog cho thấy phần giao dịch chậm mà số trung bình thường che khuất.

Số dư sổ cái chỉ phản ánh bút toán đã POSTED. Số dư khả dụng còn phải trừ các hold, reservation và hạn chế đang hiệu lực. Clearing payable, Nostro, suspense và UNKNOWN phải được theo dõi riêng theo Transaction ID, Journal ID, reference, đồng tiền, tuổi khoản và người phụ trách.

Retry cùng Transaction ID là nhiều lần truyền của một lệnh và chỉ được tạo một tác động tiền. Hai Transaction ID độc lập là hai giao dịch hợp lệ riêng, dù cùng số tiền và người hưởng. Khi tải cao, ngân hàng phải giữ đúng số dư và hạn mức, không giải phóng khoản UNKNOWN theo phỏng đoán, không ghi sổ hoặc quyết toán trùng, và phải đối chiếu được từng nghĩa vụ cho đến khi đóng.
