# Ngày đến hạn rơi vào ngày nghỉ theo thỏa thuận

Ngày đến hạn trả nợ rơi vào ngày nghỉ phải được xử lý theo đúng quy ước ngày làm việc trong hợp đồng tín dụng. Ngân hàng cần xác định ngày đến hạn theo lịch hợp đồng, ngày thu nợ được điều chỉnh, ngày giá trị của khoản thanh toán và ngày hạch toán thực tế. Bốn mốc này có thể trùng nhau nhưng không mặc định là một.

Không có một quy ước ngày nghỉ áp dụng cho mọi khoản vay. Hợp đồng có thể quy định Following Business Day, Preceding Business Day hoặc Modified Following Business Day; cũng có thể định nghĩa ngày làm việc theo lịch của ngân hàng, địa điểm thanh toán hoặc trung tâm tiền tệ. Chỉ áp dụng quy ước đã được thỏa thuận và có hiệu lực. Không tự chọn quy ước thuận tiện cho hệ thống hoặc tự coi ngày nghỉ là ngày quá hạn.

Bài này tập trung vào lịch trả nợ, cách điều chỉnh ngày thu nợ, tính lãi theo số ngày thực tế, phân bổ tiền trả vào lãi và gốc, số dư khoản vay, khoản thu tự động, trạng thái quá hạn, bút toán và đối soát. Các mức lãi suất, thời gian ân hạn, thời điểm cutoff và quy tắc trong case study là dữ kiện minh họa; điều khoản đã ký mới là căn cứ thực hiện.

## 1. Bốn mốc ngày phải phân biệt

Khi ngày đến hạn rơi vào ngày nghỉ, hồ sơ khoản vay cần giữ ít nhất bốn mốc:

| Mốc ngày | Ý nghĩa | Ví dụ trong bài |
|---|---|---|
| Contractual due date | Ngày đến hạn ghi trong lịch trả nợ đã ký | 30/04/2026 |
| Adjusted collection date | Ngày ngân hàng được phép thực hiện thu nợ sau khi áp dụng quy ước ngày nghỉ | 04/05/2026 theo Following |
| Value date | Ngày khoản thanh toán có hiệu lực đối với dư nợ và tính lãi | 04/05/2026 nếu hợp đồng/rail cho phép |
| Posting/booking date | Ngày bút toán thực tế được ghi vào sổ | 04/05/2026 trong case nội bộ |

Ngày yêu cầu thu nợ, ngày gửi lệnh qua kênh, ngày clearing/settlement và ngày khách hàng nhận thông báo cũng cần được lưu riêng khi chúng khác nhau.

### 1.1. Contractual due date không bị ghi đè

Ngày 30/04/2026 vẫn là ngày đến hạn theo lịch hợp đồng. Nếu điều khoản quy định ngày nghỉ được chuyển sang ngày làm việc kế tiếp, hồ sơ cần giữ ngày gốc 30/04 và lưu ngày điều chỉnh 04/05. Không sửa lịch gốc thành 04/05 rồi làm mất dấu vết vì sao ngày thu nợ thay đổi.

### 1.2. Adjusted collection date

Đây là ngày được dùng để lên lịch thu nợ hoặc cho phép khách hàng thanh toán theo quy ước đã thỏa thuận. Ngày này có thể sớm hơn hoặc muộn hơn contractual due date tùy convention.

### 1.3. Value date

Value date quyết định thời điểm khoản thanh toán được tính vào dư nợ và thời điểm ngừng tính lãi trên phần gốc đã thu, theo hợp đồng. Không mặc định value date bằng ngày khách hàng bấm nút, ngày ngân hàng nhận yêu cầu hoặc ngày hiển thị trên biên nhận.

### 1.4. Posting/booking date

Posting date là ngày bút toán được ghi nhận trong sổ. Trong giao dịch nội bộ xử lý ngay, posting date và value date có thể trùng. Với payment qua clearing hoặc nhận file đối tác trễ, posting date có thể khác value date nếu hợp đồng, rail và chính sách kế toán cho phép. Phải lưu cả hai, không dùng posting date thay cho value date để tính lãi nếu quy tắc quy định khác.

## 2. Chỉ áp dụng quy ước ngày nghỉ đã thỏa thuận

Các quy ước phổ biến có cách điều chỉnh khác nhau. Chỉ dùng quy ước được ghi trong hợp đồng hoặc tài liệu sửa đổi có hiệu lực.

| Quy ước | Cách xác định | Khi nào có thể chuyển sang ngày trước? |
|---|---|---|
| Following Business Day | Chuyển đến ngày làm việc kế tiếp | Không, tiếp tục tìm ngày làm việc sau |
| Preceding Business Day | Chuyển về ngày làm việc liền trước | Có, luôn tìm về trước |
| Modified Following Business Day | Trước tiên tìm ngày làm việc kế tiếp; nếu ngày đó nằm ở tháng khác thì chuyển về ngày làm việc liền trước trong tháng cũ | Có, khi Following vượt sang tháng kế tiếp |

Tên gọi và cách định nghĩa có thể khác giữa các hợp đồng. Nếu hợp đồng định nghĩa riêng, phải áp dụng đúng định nghĩa đó.

### 2.1. Following Business Day

Nếu ngày đến hạn không phải ngày làm việc, chuyển sang ngày làm việc kế tiếp. Ví dụ ngày đến hạn là thứ Năm 30/04/2026; các ngày 30/04 và 01/05 là ngày nghỉ, 02/05 và 03/05 là cuối tuần. Ngày làm việc tiếp theo theo lịch minh họa là thứ Hai 04/05/2026.

### 2.2. Preceding Business Day

Nếu ngày đến hạn không phải ngày làm việc, chuyển về ngày làm việc liền trước. Với ngày 30/04/2026, ngày làm việc trước đó trong lịch minh họa là thứ Tư 29/04/2026.

### 2.3. Modified Following Business Day

Tìm ngày làm việc kế tiếp như Following. Nếu ngày đó thuộc tháng khác với tháng của ngày đến hạn gốc, chuyển về ngày làm việc liền trước trong tháng gốc. Với ngày 30/04/2026, Following sẽ ra 04/05/2026 và vượt sang tháng 5; Modified Following vì vậy chuyển về 29/04/2026.

### 2.4. Không tự suy diễn convention

Nếu hợp đồng chỉ ghi “ngày làm việc tiếp theo” thì áp dụng định nghĩa trong phần giải thích thuật ngữ của hợp đồng. Nếu không có định nghĩa rõ, phải yêu cầu đơn vị pháp chế/tín dụng có thẩm quyền xác nhận. Không tự chọn Modified Following vì muốn giữ ngày trong tháng hoặc chọn Following vì thuận tiện thu nợ.

## 3. Lịch ngày làm việc phải có phiên bản và đúng phạm vi

Ngày làm việc không chỉ phụ thuộc thứ trong tuần. Lịch còn phụ thuộc quốc gia, địa điểm, đồng tiền, loại giao dịch, chi nhánh và hệ thống thanh toán mà hợp đồng viện dẫn.

### 3.1. Thành phần của một business calendar

Một phiên bản lịch nên lưu:

- Calendar ID và tên lịch.
- Jurisdiction/quốc gia hoặc khu vực áp dụng.
- Currency hoặc trung tâm thanh toán liên quan.
- Bank/business center/branch nếu điều khoản viện dẫn một địa điểm cụ thể.
- Rail/clearing calendar nếu giao dịch cần qua hệ thống thanh toán.
- Weekend pattern và danh sách ngày nghỉ.
- Ngày bắt đầu và kết thúc hiệu lực của phiên bản.
- Ngày công bố, ngày cập nhật và nguồn xác nhận.
- Time zone, cutoff và quy tắc ngày làm việc.
- Người phê duyệt hoặc nguồn dữ liệu đã được chấp nhận.

Ví dụ mã lịch minh họa: VN-VND-BANKING-2026-V1, áp dụng cho ngày làm việc ngân hàng tại Việt Nam và giao dịch VND theo phạm vi được định nghĩa. Không được dùng mã lịch này cho giao dịch USD tại một trung tâm thanh toán nước ngoài nếu hợp đồng quy định lịch khác.

### 3.2. Lịch theo jurisdiction

Nếu hợp đồng quy định ngày làm việc tại Việt Nam, phải dùng lịch nghỉ lễ/nghỉ bù áp dụng cho địa điểm đó. Nếu khoản vay hoặc tài khoản liên quan nhiều quốc gia, xác định lịch nào được hợp đồng chọn và lịch nào chỉ ảnh hưởng khả năng thanh toán của rail.

### 3.3. Lịch theo currency

Đồng tiền có thể có lịch thanh toán riêng. Một ngày ngân hàng tại Việt Nam mở cửa không có nghĩa hệ thống clearing của đồng tiền ngoại tệ cũng hoạt động. Với giao dịch ngoại tệ, có thể cần lịch của trung tâm tiền tệ hoặc hệ thống thanh toán tương ứng.

### 3.4. Lịch của ngân hàng và lịch của rail

Một khoản thu nợ có thể yêu cầu cả ngân hàng cho vay và hệ thống thanh toán của ngân hàng nguồn tiền hoạt động. Nếu hợp đồng định nghĩa Business Day theo lịch ngân hàng cho vay, lịch đó quyết định adjusted due date; nếu hợp đồng định nghĩa theo ngày mà payment system mở cửa, cần kiểm tra thêm lịch rail. Không tự lấy giao của các lịch nếu hợp đồng không yêu cầu.

### 3.5. Phiên bản lịch phải được lưu theo từng lần tính

Khi tạo lịch trả nợ hoặc điều chỉnh ngày, lưu calendar ID và version đã sử dụng. Nếu lịch được cập nhật sau đó, không ghi đè lịch sử tính toán. Cần có event ghi nhận phiên bản mới, ngày hiệu lực và các khoản vay bị ảnh hưởng.

## 4. Case study: kỳ trả nợ rơi vào kỳ nghỉ lễ cuối tháng

### 4.1. Dữ kiện khoản vay

Khách hàng doanh nghiệp có khoản vay trả gốc định kỳ và lãi theo dư nợ thực tế. Hợp đồng ký quy định ngày đến hạn được chuyển sang ngày làm việc kế tiếp nếu rơi vào ngày nghỉ; lãi tiếp tục phát sinh trên dư nợ gốc đến ngày value date của khoản thanh toán. Việc điều chỉnh ngày trả một kỳ không tự động kéo dài ngày đáo hạn cuối cùng của khoản vay.

| Thuộc tính | Dữ kiện minh họa |
|---|---|
| Loan account | LN-AP-2026-001 |
| Customer | CUST-AP-026 |
| Currency | VND |
| Dư nợ gốc ngay sau kỳ trước | 600.000.000 VND |
| Ngày value date kỳ trước | 31/03/2026 |
| Ngày đến hạn theo hợp đồng | 30/04/2026 |
| Gốc phải trả kỳ này | 20.000.000 VND |
| Lãi suất trong kỳ | 12,00%/năm, cố định trong ví dụ |
| Day-count basis | Actual/365 |
| Quy tắc đếm ngày | Tính từ ngày sau value date kỳ trước đến hết value date thanh toán |
| Holiday convention | Following Business Day |
| Grace period | 2 ngày làm việc sau adjusted collection date |
| Default interest trên gốc quá hạn | 150% lãi suất trong hạn, theo điều khoản giả định |
| Allocation order | Phí/chi phí hợp lệ, lãi đến hạn, gốc đến hạn |
| Phương thức thu | Auto-debit từ tài khoản thanh toán cùng ngân hàng |
| Cutoff thu tự động | 16:00 giờ địa phương trong ví dụ |
| Ngày đáo hạn cuối khoản vay | Theo lịch hợp đồng riêng; không thay đổi chỉ vì kỳ 30/04 được điều chỉnh |

Các con số và điều khoản trên chỉ dùng cho case study. Hợp đồng đã ký và phiên bản biểu lãi suất có hiệu lực là nguồn quyết định thực tế.

### 4.2. Lịch nghỉ được chọn

Trong case, lịch phiên bản VN-VND-BANKING-2026-V1 ghi nhận:

| Ngày | Thứ | Trạng thái theo lịch case |
|---|---|---|
| 29/04/2026 | Thứ Tư | Ngày làm việc |
| 30/04/2026 | Thứ Năm | Ngày nghỉ lễ |
| 01/05/2026 | Thứ Sáu | Ngày nghỉ lễ |
| 02/05/2026 | Thứ Bảy | Cuối tuần |
| 03/05/2026 | Chủ Nhật | Cuối tuần |
| 04/05/2026 | Thứ Hai | Ngày làm việc kế tiếp |

Ngày 30/04/2026 là ngày đến hạn theo lịch hợp đồng nhưng không phải ngày làm việc trong lịch case. Theo Following, adjusted collection date là 04/05/2026.

### 4.3. Quy tắc lãi của case

Lãi tính trên dư nợ gốc 600.000.000 VND theo Actual/365, lãi đơn. Khoảng tính lãi từ 31/03/2026 đến value date thanh toán được tính số ngày thực tế theo quy tắc: không tính ngày value date kỳ trước, tính ngày value date kỳ này. Do đó:

- Đến contractual due date 30/04: 30 ngày.
- Đến adjusted value date 04/05: 34 ngày.
- Nếu áp dụng Preceding/Modified Following và thanh toán value date 29/04: 29 ngày.

Hợp đồng trong case nói rõ lãi tiếp tục phát sinh đến adjusted value date. Nếu một hợp đồng khác nói lãi chỉ tính đến contractual due date bất kể ngày thu được chuyển sang ngày làm việc kế tiếp, phải áp dụng đúng điều khoản đó. Không suy ra việc dời ngày thu luôn làm tăng hoặc không làm tăng lãi.

### 4.4. Timeline sự kiện

| Ngày | Sự kiện | Trạng thái khoản vay | Lãi lũy kế theo case |
|---|---|---|---:|
| 31/03/2026 | Value date kỳ trả trước | Dư nợ gốc 600.000.000 | Bắt đầu kỳ tính mới |
| 30/04/2026 | Contractual due date, ngày nghỉ | Chưa thu; không coi là quá hạn | 30 ngày: 5.917.808 VND |
| 01/05/2026 | Ngày nghỉ | Chưa thu; tiếp tục accrual | 31 ngày: 6.115.068 VND |
| 02/05/2026 | Cuối tuần | Chưa thu; tiếp tục accrual | 32 ngày: 6.312.329 VND |
| 03/05/2026 | Cuối tuần | Chưa thu; tiếp tục accrual | 33 ngày: 6.509.589 VND |
| 04/05/2026 | Adjusted collection/value date theo Following | Thu nợ theo mandate | 34 ngày: 6.706.849 VND |
| 05/05/2026 | Ngày làm việc thứ nhất sau adjusted date | Ngày grace 1 nếu còn thiếu | Tiếp tục theo dư nợ thực tế |
| 06/05/2026 | Ngày làm việc thứ hai sau adjusted date | Ngày grace 2 nếu còn thiếu | Tiếp tục theo dư nợ thực tế |
| 07/05/2026 | Sau khi hết grace trong giả định | Phần chưa trả chuyển overdue theo hợp đồng | Áp dụng default interest nếu đủ điều kiện |

Nếu thu đủ vào ngày 04/05, không phát sinh overdue hoặc late charge do ngày nghỉ. Nếu không thu đủ, thời điểm overdue được xác định theo adjusted date và grace period của hợp đồng, không lấy 30/04 làm ngày quá hạn chỉ vì lịch hệ thống chưa được điều chỉnh.

## 5. So sánh Following, Preceding và Modified Following

Với cùng ngày đến hạn 30/04/2026 và lịch case:

| Convention đã thỏa thuận | Adjusted date | Tháng của adjusted date | Số ngày lãi đến value date | Lãi trên 600 triệu | Gốc kỳ này | Tổng kỳ phải thu |
|---|---|---|---:|---:|---:|---:|
| Following | 04/05/2026 | Tháng 5 | 34 | 6.706.849 | 20.000.000 | 26.706.849 |
| Preceding | 29/04/2026 | Tháng 4 | 29 | 5.720.548 | 20.000.000 | 25.720.548 |
| Modified Following | 29/04/2026 | Tháng 4 | 29 | 5.720.548 | 20.000.000 | 25.720.548 |

Modified Following cho kết quả giống Preceding trong case này vì ngày làm việc kế tiếp theo Following là 04/05, thuộc tháng 5, khác tháng của ngày đến hạn gốc. Đây là kết quả của dữ kiện ngày cụ thể, không có nghĩa hai convention luôn giống nhau.

### 5.1. Nếu Following nhưng hợp đồng không kéo dài accrual

Một hợp đồng có thể quy định ngày thanh toán được chuyển sang ngày làm việc kế tiếp nhưng lãi kỳ này vẫn được tính đến contractual due date. Nếu điều khoản nói rõ như vậy, số ngày lãi là 30:

\[
I_{30} = 600.000.000 \times 12\% \times \frac{30}{365}
= 5.917.808,22\ \text{VND}
\]

Tổng kỳ phải thu khi đó là 25.917.808 VND sau làm tròn theo giả định. Không cộng thêm 4 ngày lãi chỉ vì collection date là 04/05 nếu hợp đồng đã quy định rõ không kéo dài accrual.

### 5.2. Chênh lệch nếu accrual kéo dài đến 04/05

Theo điều khoản của case:

\[
I_{34} = 600.000.000 \times 12\% \times \frac{34}{365}
= 6.706.849,32\ \text{VND}
\]

Phần lãi thêm so với 30 ngày:

\[
\Delta I = 600.000.000 \times 12\% \times \frac{4}{365}
= 789.041,10\ \text{VND}
\]

Phần chênh lệch này phát sinh do điều khoản case quy định lãi đến adjusted value date. Không tự động thu thêm nếu hợp đồng không cho phép.

### 5.3. Maturity không tự động được gia hạn

Điều chỉnh ngày thu một kỳ không tự động kéo dài thời hạn cuối cùng của khoản vay. Trong case, kỳ trả nợ tháng 4 được thu ngày 04/05 nhưng final maturity giữ nguyên theo hợp đồng. Nếu ngày đáo hạn cuối cùng cũng rơi vào ngày nghỉ, phải kiểm tra điều khoản điều chỉnh maturity riêng; không mặc định áp quy tắc của kỳ trả góp giữa kỳ cho ngày đáo hạn cuối.

## 6. Tính lãi và lịch trả nợ

### 6.1. Công thức Actual/365

Với lãi đơn theo dư nợ:

\[
Interest = Principal \times Annual\ Rate \times \frac{Actual\ Days}{365}
\]

Trong case:

\[
Daily\ Interest = 600.000.000 \times 12\% / 365
= 197.260,27\ \text{VND/ngày}
\]

Lãi theo mốc ngày:

| Mốc tính đến | Số ngày | Lãi chưa làm tròn |
|---|---:|---:|
| 30/04/2026 | 30 | 5.917.808,22 |
| 01/05/2026 | 31 | 6.115.068,49 |
| 02/05/2026 | 32 | 6.312.328,77 |
| 03/05/2026 | 33 | 6.509.589,04 |
| 04/05/2026 | 34 | 6.706.849,32 |

Các giá trị trong bảng làm tròn hai chữ số để trình bày. Hệ thống phải lưu precision và rounding mode thực tế; nếu làm tròn từng ngày thay vì cuối kỳ, tổng có thể khác vài đồng.

### 6.2. Khoản phải trả ngày 04/05

Theo waterfall của case, không có phí; lãi đến hạn được phân bổ trước gốc:

| Thành phần | Số tiền |
|---|---:|
| Gốc đến hạn | 20.000.000 |
| Lãi 34 ngày | 6.706.849 |
| Phí hợp lệ | 0 |
| Late charge | 0 |
| **Tổng thu** | **26.706.849** |

### 6.3. Dư nợ trước và sau thu đủ

| Chỉ tiêu | Trước thu ngày 04/05 | Sau thu đủ |
|---|---:|---:|
| Dư nợ gốc | 600.000.000 | 580.000.000 |
| Gốc kỳ này còn phải trả | 20.000.000 | 0 |
| Lãi phải thu của kỳ | 6.706.849 | 0 |
| Tổng kỳ đến hạn còn phải thu | 26.706.849 | 0 |
| Tài khoản thanh toán của khách hàng | 100.000.000 | 73.293.151 |
| Reservation thu nợ | 0 trước khi giữ chỗ | 0 sau khi hạch toán |

Trong case, ngân hàng giữ chỗ 26.706.849 VND trước khi thực hiện debit. Khi giữ chỗ, ledger balance của tài khoản thanh toán vẫn 100 triệu nhưng available balance giảm còn 73.293.151. Khi debit posted, reservation được tiêu thụ đúng một lần; ledger và available balance đều còn 73.293.151.

### 6.4. Kỳ tiếp theo

Giả sử kỳ tiếp theo có contractual due date 31/05/2026, rơi vào Chủ Nhật. Theo Following, ngày thu dự kiến là 01/06/2026 nếu đó là ngày làm việc theo lịch được chọn. Nếu principal sau kỳ 04/05 là 580 triệu và lãi tiếp tục tính 28 ngày từ 04/05 đến 01/06 theo cùng convention, lãi minh họa:

\[
I_{next} = 580.000.000 \times 12\% \times \frac{28}{365}
= 5.339.178,08\ \text{VND}
\]

Nếu gốc kỳ tiếp theo vẫn là 20 triệu, tổng thu dự kiến là 25.339.178 VND. Đây là dự báo theo giả định rate, principal và ngày hiệu lực không thay đổi; hệ thống phải tính lại khi phát sinh payment, điều chỉnh rate hoặc sự kiện khác.

## 7. Phân bổ tiền thu vào lãi và gốc

Thứ tự phân bổ phải theo hợp đồng và chính sách sản phẩm. Một khoản tiền thu có thể được phân bổ vào phí hợp lệ, lãi quá hạn, lãi trong hạn, gốc quá hạn và gốc trong hạn theo một thứ tự cụ thể. Không tự chọn thứ tự vì thuận tiện hạch toán.

### 7.1. Waterfall trong case

Case giả định quy định:

1. Phí/chi phí hợp lệ đã đến hạn.
2. Lãi đến hạn.
3. Gốc đến hạn.
4. Phần thừa, nếu có, xử lý theo chỉ thị/điều khoản trả trước.

Không có phí trong ví dụ chính. Vì vậy 6.706.849 VND được phân bổ vào lãi và 20.000.000 VND vào gốc.

### 7.2. Thu thiếu một phần

Nếu ngày 04/05 khách hàng chỉ có 10.000.000 VND được thu và hợp đồng ưu tiên lãi trước gốc:

| Thành phần | Đến hạn | Đã thu | Còn thiếu |
|---|---:|---:|---:|
| Lãi | 6.706.849 | 6.706.849 | 0 |
| Gốc | 20.000.000 | 3.293.151 | 16.706.849 |
| **Tổng** | **26.706.849** | **10.000.000** | **16.706.849** |

Dư nợ gốc sau thu một phần là 596.706.849 VND. Phần gốc 16.706.849 VND còn thiếu được theo dõi là phần gốc kỳ này chưa trả; nếu đến hết grace period vẫn chưa thu được, xử lý overdue theo hợp đồng.

Nếu hợp đồng quy định phân bổ gốc trước lãi hoặc một thứ tự khác, kết quả dư nợ và lãi còn thiếu sẽ khác. Hệ thống phải lưu allocation rule version đã áp dụng.

### 7.3. Thu vượt số tiền kỳ

Nếu khách hàng trả 30 triệu trong khi kỳ phải thu 26.706.849 VND, phần vượt 3.293.151 VND không tự động được coi là giảm gốc. Kiểm tra chỉ thị trả trước, phí trả trước, điều kiện giảm kỳ hạn/giảm số tiền kỳ sau và cách hạch toán khoản tiền thừa.

## 8. Grace period, overdue và late charges

Ngày nghỉ được điều chỉnh theo hợp đồng không tự tạo ra tình trạng quá hạn. Cần xác định adjusted due date, grace period và ngày bắt đầu overdue theo đúng điều khoản.

### 8.1. Không đánh dấu overdue chỉ vì 30/04 là ngày nghỉ

Trong case, hợp đồng cho phép thanh toán vào ngày làm việc kế tiếp 04/05. Nếu khách hàng trả đủ vào ngày 04/05, khoản trả được coi là đúng hạn theo điều khoản. Không đánh dấu overdue từ 01/05 và không thu late charge cho các ngày nghỉ.

### 8.2. Grace period trong case

Grace period là 2 ngày làm việc sau adjusted collection date:

- 05/05: ngày grace thứ nhất.
- 06/05: ngày grace thứ hai.
- Nếu vẫn còn phần đến hạn chưa trả sau khi hết ngày 06/05, phần đó chuyển overdue từ 07/05 theo giả định hợp đồng.

Grace period có thể được tính theo ngày lịch hoặc ngày làm việc tùy hợp đồng. Không tự chuyển một loại sang loại kia.

### 8.3. Default interest trên gốc quá hạn

Case giả định lãi suất trong hạn 12%/năm và lãi suất áp dụng trên gốc quá hạn là 150% lãi suất trong hạn, tức 18%/năm. Nếu còn 16.706.849 VND gốc quá hạn trong một ngày từ 07/05, lãi quá hạn minh họa:

\[
Overdue\ Interest =
16.706.849 \times 18\% \times \frac{1}{365}
\approx 8.239\ \text{VND}
\]

Chỉ áp dụng từ ngày overdue theo điều khoản. Không tính default interest trên khoản lãi chưa trả trừ khi hợp đồng và quy định áp dụng cho phép. Phí chậm trả, nếu có, phải là khoản riêng có căn cứ và cách tính rõ.

### 8.4. Trường hợp hợp đồng không có grace period

Nếu hợp đồng quy định không có grace period, overdue có thể bắt đầu từ ngày sau adjusted due date hoặc mốc khác được định nghĩa. Tuy nhiên, không được coi ngày 01/05 là quá hạn trong case Following chỉ vì ngày contractual due date 30/04 rơi vào kỳ nghỉ; ngày điều chỉnh theo hợp đồng phải được tôn trọng.

### 8.5. Tách các trạng thái

| Trạng thái | Ý nghĩa |
|---|---|
| SCHEDULED | Đến kỳ theo lịch gốc, chưa đến adjusted collection date |
| HOLIDAY_ADJUSTED | Ngày thu đã được điều chỉnh theo calendar/convention |
| COLLECTION_PENDING | Đã đến thời điểm thu, đang chờ kết quả |
| PARTIALLY_PAID | Đã thu một phần, còn nghĩa vụ đến hạn |
| PAID | Đã thu đủ nghĩa vụ kỳ |
| GRACE | Còn thiếu nhưng đang trong grace period |
| OVERDUE | Đã quá mốc theo hợp đồng |
| UNKNOWN | Chưa xác định kết quả thu/ghi sổ/settlement |
| WAIVED/RESCHEDULED | Có quyết định miễn/điều chỉnh hợp lệ |

Không chuyển từ SCHEDULED sang OVERDUE chỉ dựa trên ngày hệ thống mà không xét holiday convention và calendar version.

## 9. Auto-debit và lịch thu nợ

Auto-debit phải sử dụng ngày điều chỉnh đúng hợp đồng, mandate còn hiệu lực, tài khoản nguồn hợp lệ và số tiền phải thu đã được tính lại theo value date.

### 9.1. Kiểm tra mandate

Trước khi thu, xác nhận:

- Mandate ID và trạng thái còn hiệu lực.
- Tài khoản nguồn đúng khách hàng và đúng currency.
- Phạm vi mandate cho phép thu khoản vay/kỳ trả nợ này.
- Số tiền, ngày thu và frequency phù hợp.
- Mandate chưa bị thu hồi, hết hạn hoặc hạn chế.
- Thông báo trước thu nợ đã gửi nếu điều khoản yêu cầu.

### 9.2. Kiểm tra số dư khả dụng

Số dư ledger không đồng nghĩa số dư khả dụng. Cần kiểm tra khoản phong tỏa, reservation khác, giao dịch đang chờ và các khoản ghi nợ ưu tiên. Nếu thu nợ tạo reservation, reservation phải gắn collection instruction ID và chỉ được tiêu thụ hoặc giải phóng một lần.

### 9.3. Lịch retry

Retry phải theo chính sách thu nợ và điều khoản. Có thể có nhiều attempt trong cùng ngày hoặc các ngày làm việc tiếp theo, nhưng mỗi attempt thuộc cùng một collection instruction nếu đó là cùng nghĩa vụ. Attempt ID có thể khác nhau; collection instruction ID và idempotency key của nghĩa vụ phải được giữ nhất quán.

### 9.4. Cutoff

Trong case, cutoff thu tự động là 16:00 giờ địa phương. Nếu yêu cầu hợp lệ được đưa vào trước cutoff ngày 04/05, ngân hàng xử lý trong ngày theo lịch và SLA. Yêu cầu sau cutoff được xử lý theo ngày làm việc kế tiếp nếu điều khoản/rail quy định như vậy. Không tự coi ngày gửi sau cutoff là ngày thanh toán đúng hạn nếu hợp đồng yêu cầu tiền phải có value date trước một mốc cụ thể.

### 9.5. Clearing delay

Nếu thu từ tài khoản cùng ngân hàng, debit có thể được ghi nhận tức thời. Nếu thu qua ngân hàng khác, ngày gửi lệnh, ngày clearing, ngày settlement, value date và posting date có thể khác nhau. Cần áp dụng quy tắc của rail và hợp đồng; lưu bằng chứng lệnh đã gửi đúng hạn và trạng thái đối tác.

Nếu khách hàng đã cung cấp đủ tiền và lệnh hợp lệ được gửi trước cutoff nhưng clearing chậm do hệ thống ngân hàng/đối tác, không tự quy lỗi chậm trả cho khách hàng. Cách xác định ngày thanh toán và phí phát sinh phải theo hợp đồng và trách nhiệm của từng bên.

## 10. Retry cùng collection và hai kỳ thu độc lập

Đây là kiểm soát quan trọng để không thu nợ hai lần hoặc bỏ sót kỳ trả nợ hợp lệ.

| Tình huống | Định danh | Kết quả đúng |
|---|---|---|
| Retry cùng collection instruction | Cùng collection ID và idempotency key; attempt ID có thể khác | Chỉ một debit effect cho nghĩa vụ đó |
| Retry do timeout/không nhận ACK | Tra cứu cùng ID trước khi gửi lại | Không tạo debit mới nếu attempt trước đã thành công |
| Cùng ID nhưng payload khác | ID giống nhưng amount/value date/account thay đổi | Báo conflict; không ghi đè instruction gốc |
| Hai kỳ trả nợ độc lập | Hai installment ID/collection ID khác nhau | Mỗi kỳ có amount, due date và debit effect riêng |
| Một kỳ trả nhiều lần | Cùng installment, nhiều partial collection hợp lệ | Cộng các khoản thu theo allocation; không vượt nghĩa vụ |
| Hai khoản vay cùng một tài khoản trả nợ | Loan/collection ID riêng | Tách nghĩa vụ và kiểm tra tổng số tiền thu |

### 10.1. Ví dụ retry cùng lệnh

Kỳ 30/04 có collection instruction COL-APR-2026-001. Attempt đầu gửi lúc 09:00 ngày 04/05; hệ thống đã debit tài khoản khách hàng nhưng phản hồi về kênh bị timeout. Nhân viên gửi lại cùng collection ID và idempotency key lúc 09:05.

Hệ thống phải tra cứu trạng thái COL-APR-2026-001 và trả lại kết quả thành công của attempt đầu. Không được tạo debit lần hai. Attempt ID thứ hai có thể được lưu là retry attempt, nhưng không phải một collection nghĩa vụ mới.

### 10.2. Ví dụ hai kỳ độc lập

Kỳ tháng 4 dùng COL-APR-2026-001; kỳ tháng 5 dùng COL-MAY-2026-002. Hai ID khác nhau, hai installment khác nhau và có thể cùng trích từ một tài khoản thanh toán. Nếu cả hai kỳ đều đến hạn và được thu theo hợp đồng, hai debit là hai tác động hợp lệ riêng biệt.

### 10.3. Hai lần thu một phần

Nếu hợp đồng cho phép thu nhiều phần, các partial collection phải tham chiếu cùng installment nhưng có payment/attempt reference riêng. Tổng amount đã phân bổ không vượt nghĩa vụ kỳ; số còn thiếu được theo dõi và áp dụng grace/overdue theo điều khoản.

## 11. Xử lý thu một phần, thất bại và UNKNOWN

Kết quả thu nợ có thể là đủ, một phần, thất bại hoặc chưa xác định. Mỗi trạng thái có tác động khác nhau đến principal, interest payable, available balance và overdue.

### 11.1. Thu đủ

Khi thu đủ, ghi nhận tiền, phân bổ vào lãi/gốc theo waterfall, giảm dư nợ gốc đúng phần principal đã thu, đóng nghĩa vụ kỳ và cập nhật kỳ tiếp theo.

### 11.2. Thu một phần

Ghi nhận đúng số tiền thực thu và allocation. Phần còn thiếu giữ trạng thái outstanding. Không đánh dấu PAID chỉ vì đã có một debit thành công. Grace/overdue được tính trên phần còn thiếu theo điều khoản.

### 11.3. Thất bại do không đủ tiền

Nếu debit bị từ chối do số dư không đủ:

- Không giảm principal nếu không có tiền thực thu.
- Giải phóng reservation chưa được tiêu thụ.
- Lưu mã lý do và thời điểm attempt.
- Thực hiện retry theo chính sách, không tạo nghĩa vụ mới.
- Thông báo khách hàng theo kênh đã thỏa thuận.
- Chỉ chuyển overdue khi đến mốc theo hợp đồng.

### 11.4. Thất bại do mandate/tài khoản

Mandate hết hiệu lực, tài khoản đóng, phong tỏa hoặc không cho phép debit cần được phân loại riêng. Không retry vô hạn cùng một lỗi; chuyển owner xử lý, yêu cầu phương thức thanh toán khác hoặc cập nhật mandate hợp lệ.

### 11.5. UNKNOWN sau timeout

Timeout không chứng minh debit thất bại. Tra cứu collection ID, attempt ID, bank reference, journal và statement. Nếu debit đã posted, trả lại trạng thái đó. Nếu chưa có kết quả cuối, giữ UNKNOWN và không gửi lệnh mới bằng ID khác.

### 11.6. Collection sent nhưng clearing chưa settled

Nếu lệnh đã được gửi sang rail nhưng settlement chưa xác nhận, giữ trạng thái pending/UNKNOWN. Không giảm principal theo một khoản thu chưa có value date theo quy tắc, trừ khi hợp đồng cho phép ghi nhận theo ngày chấp nhận lệnh. Không gửi payment thứ hai chỉ để giải quyết trạng thái chưa rõ.

## 12. Bút toán và biến động số dư

Bút toán phụ thuộc mô hình tài khoản và chart of accounts. Ví dụ dưới đây giả định ngân hàng trích nợ tài khoản tiền gửi thanh toán của khách hàng để thu khoản vay.

### 12.1. Accrual lãi đến 30/04

Lãi 30 ngày là 5.917.808 VND sau làm tròn đến đồng:

| Tài khoản minh họa | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Lãi phải thu cho vay | 5.917.808 | |
| Thu nhập lãi cho vay | | 5.917.808 |
| **Tổng** | **5.917.808** | **5.917.808** |

### 12.2. Accrual bổ sung từ 01/05 đến 04/05

Theo case, lãi phát sinh thêm 4 ngày là 789.041 VND:

| Tài khoản minh họa | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Lãi phải thu cho vay | 789.041 | |
| Thu nhập lãi cho vay | | 789.041 |
| **Tổng** | **789.041** | **789.041** |

Tổng lãi phải thu đến value date 04/05 là 6.706.849 VND. Nếu hệ thống ghi accrual hàng ngày, có thể có nhiều journal nhỏ; tổng theo kỳ phải khớp phép tính và quy tắc làm tròn đã cấu hình.

### 12.3. Debit tài khoản khách hàng và phân bổ kỳ trả nợ

Thu đủ 26.706.849 VND:

| Tài khoản minh họa | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Tiền gửi thanh toán khách hàng | 26.706.849 | |
| Cho vay khách hàng – gốc | | 20.000.000 |
| Lãi phải thu cho vay | | 6.706.849 |
| **Tổng** | **26.706.849** | **26.706.849** |

Debit tài khoản tiền gửi làm giảm nghĩa vụ tiền gửi của ngân hàng; credit khoản cho vay làm giảm tài sản cho vay; credit lãi phải thu tất toán khoản lãi đã ghi nhận.

### 12.4. Số dư sau hạch toán

| Chỉ tiêu | Trước thu | Sau thu đủ |
|---|---:|---:|
| Loan principal | 600.000.000 | 580.000.000 |
| Interest receivable của kỳ | 6.706.849 | 0 |
| Principal installment due | 20.000.000 | 0 |
| Customer deposit ledger | 100.000.000 | 73.293.151 |
| Customer deposit available | 100.000.000 | 73.293.151 |
| Collection reservation | 0 | 0 |

### 12.5. Bút toán khi thu một phần 10 triệu

Theo allocation interest-first của case:

| Tài khoản minh họa | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Tiền gửi thanh toán khách hàng | 10.000.000 | |
| Lãi phải thu cho vay | | 6.706.849 |
| Cho vay khách hàng – gốc | | 3.293.151 |
| **Tổng** | **10.000.000** | **10.000.000** |

Sau bút toán, loan principal còn 596.706.849 VND; phần gốc kỳ này chưa thu là 16.706.849 VND. Lãi kỳ đã được thu đủ. Nếu waterfall khác, phải lập bút toán theo allocation thực tế đã được phê duyệt.

### 12.6. Bút toán khi collection thất bại

Nếu debit bị từ chối trước khi tiền được trích, không ghi bút toán giảm tiền gửi, giảm principal hoặc tất toán interest receivable. Nếu đã tạo reservation, giải phóng reservation theo trạng thái thất bại. Lãi tiếp tục accrual theo hợp đồng và overdue chỉ phát sinh tại mốc quy định.

### 12.7. Reservation và available balance

Reservation là khoản giữ chỗ trên số dư khả dụng, không phải debit đã posted. Khi reservation 26.706.849 VND được tạo:

- Ledger balance vẫn 100.000.000 VND.
- Available balance giảm còn 73.293.151 VND.
- Khi debit posted, reservation được consume; không giảm available lần thứ hai.
- Nếu debit thất bại, reservation được release; ledger vẫn 100.000.000 VND.

## 13. Cutoff, clearing và ngày giá trị

Ngày đến hạn được điều chỉnh không giải quyết hết mọi vấn đề về thời điểm thanh toán. Phải xác định thời điểm nhận lệnh, cutoff, lịch rail, thời điểm gửi, acceptance, settlement và value date.

### 13.1. Thu nội bộ

Nếu tài khoản trả nợ và khoản vay cùng ngân hàng, ngân hàng có thể xử lý debit và phân bổ nội bộ trong ngày làm việc. Trong case, collection thành công ngày 04/05, value date và posting date đều là 04/05.

### 13.2. Thu qua ngân hàng khác

Nếu khách hàng trả từ ngân hàng khác, lệnh có thể được gửi ngày 04/05 nhưng settlement đến sau. Phải xác định hợp đồng lấy ngày khách hàng khởi tạo, ngày ngân hàng nhận lệnh hợp lệ, ngày clearing hay ngày value date làm mốc hoàn thành nghĩa vụ.

### 13.3. Lệnh sau cutoff

Nếu lệnh đến sau cutoff, có thể được xử lý vào ngày làm việc tiếp theo. Hệ thống cần lưu timestamp nhận lệnh và cutoff version để giải thích vì sao ngày xử lý thay đổi. Không thay đổi ngày đến hạn hợp đồng chỉ vì kênh nhận lệnh muộn.

### 13.4. Clearing delay ngoài khả năng khách hàng

Nếu khách hàng đã khởi tạo đúng hạn và ngân hàng/rail nhận lệnh hợp lệ nhưng clearing chậm do hệ thống, cần áp dụng điều khoản về deemed payment và trách nhiệm của ngân hàng. Không tự tính phí chậm trả khi khách hàng đã hoàn thành hành động mà hợp đồng quy định là đủ.

### 13.5. Payment return sau khi đã ghi nhận

Nếu payment bị trả lại sau khi đã tạm ghi nhận, cần reversal/adjustment tham chiếu collection gốc, cập nhật principal/interest và đánh giá lại trạng thái kỳ. Không xóa collection gốc hoặc tạo một nghĩa vụ mới không liên kết.

## 14. Calendar correction và thay đổi lịch nghỉ

Lịch nghỉ có thể được cập nhật do công bố chính thức, nghỉ bù, thay đổi lịch làm việc hoặc sửa lỗi dữ liệu. Một thay đổi lịch có thể ảnh hưởng adjusted date, accrual, grace, late charge và thông báo khách hàng.

### 14.1. Không ghi đè lịch đã dùng

Lưu calendar version cũ, version mới, nguồn thay đổi, ngày công bố, ngày hiệu lực và người phê duyệt. Với mỗi installment đã tính, lưu version lịch đã dùng để có thể tái hiện kết quả trước khi sửa.

### 14.2. Phân tích ảnh hưởng

Khi lịch được sửa:

- Tìm các installment có contractual due date nằm trong ngày bị thay đổi.
- Tính lại adjusted collection date theo convention trong hợp đồng.
- Xác định payment đã gửi/đã posted hay chưa.
- Tính lại accrual, grace và overdue nếu bị ảnh hưởng.
- Xác định late charge đã tính có cần đảo/hoàn không.
- Xác định thông báo nào cần gửi lại.
- Tạo correction event và reconciliation case nếu có tác động tài chính.

### 14.3. Calendar correction sau khi đã thu nợ

Nếu khoản thu đã hoàn tất theo lịch cũ nhưng lịch mới xác định ngày đó là ngày nghỉ, không tự động thu lại hoặc tự đảo debit. Kiểm tra hợp đồng, ngày payment thực tế, value date và tác động quyền lợi khách hàng; điều chỉnh chỉ khi có căn cứ và phê duyệt.

### 14.4. Calendar correction làm thay đổi overdue

Nếu một ngày trước đây được coi là ngày làm việc nhưng sau đó được xác nhận là ngày nghỉ, phải xem xét lại overdue/late charge. Không để khách hàng chịu phí chỉ do lịch nội bộ sai nếu điều khoản cho phép thanh toán vào ngày làm việc tiếp theo. Mọi khoản hoàn/điều chỉnh phải có reference đến late charge gốc.

## 15. Time zone, DST và thời điểm cutoff

Ngày đến hạn trong hợp đồng thường là ngày địa phương của địa điểm được định nghĩa. Không chuyển timestamp UTC sang ngày địa phương một cách tùy tiện rồi làm đổi contractual due date.

### 15.1. Lưu ngày và thời điểm riêng

Lưu:

- Contractual due date dưới dạng ngày địa phương.
- Adjusted collection date dưới dạng ngày địa phương.
- Event timestamp có timezone/offset.
- UTC instant để đối chiếu hệ thống nếu cần.
- Calendar ID/version và timezone được sử dụng.
- Cutoff time và timezone của kênh/rail.

### 15.2. Việt Nam trong case

Case dùng timezone Asia/Ho_Chi_Minh, UTC+07:00. Không có chuyển đổi DST trong lịch minh họa này. Dù vậy, vẫn phải lưu timezone rõ ràng thay vì chỉ lưu giờ địa phương không có offset.

### 15.3. Giao dịch ngoại tệ hoặc trung tâm nước ngoài

Nếu lịch thanh toán gắn với trung tâm tiền tệ có DST, cutoff địa phương có thể đổi offset so với UTC theo mùa. Cần dùng timezone database và lịch của trung tâm đó; không hard-code một offset cố định quanh năm.

### 15.4. Mốc cutoff qua nửa đêm

Một yêu cầu đến trước cutoff của trung tâm nước ngoài nhưng sau cutoff tại Việt Nam có thể được xử lý khác nhau tùy hợp đồng/rail. Lưu timezone của từng cutoff và xác định quy tắc ưu tiên trong hợp đồng.

## 16. Cuối tháng, cuối năm và ngày nhuận

Ngày nghỉ gần cuối tháng/năm có thể làm adjusted date chuyển sang kỳ kế toán khác. Cần tách lịch trả nợ, ngày giá trị, ngày hạch toán và kỳ ghi nhận lãi.

| Tình huống | Rủi ro nghiệp vụ | Kiểm tra |
|---|---|---|
| Due date 30/04, Following sang 04/05 | Ngày thu sang tháng sau | Giữ contractual due date tháng 4 và adjusted date tháng 5; tính accrual theo điều khoản |
| Due date 31/12, Following sang tháng 1 | Chuyển kỳ kế toán/năm tài chính | Xác định value date, posting date, accrual cut-off và báo cáo |
| Modified Following vào cuối tháng | Có thể lùi về ngày làm việc cuối tháng cũ | Chỉ áp dụng nếu hợp đồng định nghĩa Modified Following |
| Ngày 29/02 | Năm nhuận và day-count basis | Dùng Actual/365, Actual/366 hoặc convention hợp đồng |
| Due date ngày 31 | Tháng sau không có ngày 31 | Áp dụng quy tắc ngày cuối tháng trong hợp đồng, không tự chuyển sang ngày 30 |
| Ngày nghỉ bù được công bố muộn | Calendar version thay đổi | Giữ version cũ, tính impact và audit correction |
| Posting date khác value date qua năm | Báo cáo GL và dư nợ có thể lệch kỳ | Ghi cả hai và đối chiếu policy kế toán |

### 16.1. Không tự kéo dài maturity

Nếu kỳ trả góp giữa kỳ được chuyển sang ngày làm việc tiếp theo, ngày đáo hạn cuối cùng vẫn theo hợp đồng trừ khi điều khoản điều chỉnh maturity. Nếu maturity rơi vào ngày nghỉ, xử lý riêng theo clause maturity. Không kéo dài toàn bộ tenor chỉ vì một kỳ thu nợ được dời.

### 16.2. Ngày nhuận và mẫu số

Actual/365 có thể dùng mẫu số 365 cố định hoặc quy tắc khác được định nghĩa; một số sản phẩm dùng Actual/Actual hoặc 366 trong năm nhuận. Không tự thay mẫu số vì thấy năm có 366 ngày. Day-count basis phải được lưu theo version hợp đồng/sản phẩm.

## 17. Statement và thông báo khách hàng

Thông báo cần giúp khách hàng biết ngày phải trả, ngày thu đã điều chỉnh, số tiền, cách tính và tình trạng thanh toán.

### 17.1. Thông báo trước kỳ

Thông báo trước kỳ nên nêu:

- Contractual due date.
- Adjusted collection date và convention áp dụng.
- Principal và interest dự kiến.
- Cơ sở tính lãi, rate và số ngày nếu sản phẩm yêu cầu hiển thị.
- Tài khoản nguồn/mandate dùng thu nợ.
- Cutoff, thời gian cần duy trì số dư.
- Cách xử lý nếu khách hàng muốn thanh toán bằng phương thức khác.

### 17.2. Thông báo sau khi thu

Biên nhận/statement nên hiển thị:

- Collection instruction ID và payment reference.
- Contractual due date và adjusted collection date.
- Actual value date và posting date.
- Principal thu, interest thu, phí/late charge nếu có.
- Dư nợ gốc trước/sau.
- Lãi còn phải thu và kỳ tiếp theo.
- Calendar convention nếu cần giải thích việc đổi ngày.

### 17.3. Thông báo khi thu thất bại/thu một phần

Thông báo phải nêu amount đã thu, amount còn thiếu, lý do thất bại nếu được phép cung cấp, thời hạn grace, cách thanh toán tiếp và kênh hỗ trợ. Không gửi thông báo “quá hạn” trước mốc overdue theo hợp đồng.

### 17.4. Lưu bằng chứng thông báo

Lưu message ID, kênh, template version, người nhận, thời điểm gửi, trạng thái giao nhận và nội dung đã gửi. Nếu lịch nghỉ được sửa, lưu thông báo cũ và thông báo cập nhật; không ghi đè lịch sử.

## 18. Đối soát cuối ngày và số dư khả dụng

Ngày nghỉ không có nghĩa accrual dừng lại. Dư nợ gốc, lãi dồn tích, reservation và collection status phải được cập nhật nhất quán mỗi ngày theo quy tắc.

### 18.1. EOD vào ngày contractual due date

Ngày 30/04 trong case:

- Contractual due date đã đến.
- Adjusted collection date là 04/05.
- Không có debit vì ngân hàng không thu trong ngày nghỉ.
- Dư nợ gốc vẫn 600 triệu.
- Lãi accrual đến ngày 30/04 là 5.917.808 VND theo giả định.
- Trạng thái là HOLIDAY_ADJUSTED/SCHEDULED, không phải OVERDUE.
- Không tạo late charge.

### 18.2. EOD trong các ngày nghỉ tiếp theo

Ngày 01/05, 02/05 và 03/05, lãi tiếp tục accrual trên dư nợ gốc theo hợp đồng. Không có principal reduction nếu chưa có payment value date. Không tạo debit giả định chỉ vì ngày contractual due date đã qua.

### 18.3. EOD ngày thu điều chỉnh

Ngày 04/05 nếu debit thành công:

- Collection status chuyển PAID.
- Reservation được consume đúng một lần.
- Loan principal giảm 20 triệu.
- Interest receivable 6.706.849 được tất toán.
- Dư nợ gốc cuối ngày còn 580 triệu.
- Available balance của tài khoản trả nợ được cập nhật đúng.
- Lịch kỳ tiếp theo được tạo/giữ theo hợp đồng.

### 18.4. EOD khi collection UNKNOWN

Nếu không rõ debit đã posted hay chưa, giữ UNKNOWN và đối chiếu bank reference, journal, statement và payment hub. Không tạo debit lần hai. Số dư khả dụng phải phản ánh reservation hoặc debit đã thực sự ghi nhận; không được vừa giữ reservation vừa trừ ledger cho cùng một collection.

### 18.5. Đối chiếu các lớp dữ liệu

| Lớp | Dữ liệu phải khớp |
|---|---|
| Repayment schedule | Installment ID, contractual due, adjusted date, amount |
| Loan subledger | Principal, interest accrued/payable, overdue amount, value date |
| Customer deposit account | Ledger, available, reservation, debit |
| GL | Loan principal, interest receivable, interest income, deposit liability |
| Collection/payment hub | Collection ID, attempt ID, payment ID, result, settlement |
| Statement/notification | Amount, dates, allocation, status và reference |
| Calendar service | Calendar ID/version, holiday, convention, timezone |

## 19. Evidence trail và xử lý exception

Một lần điều chỉnh ngày đến hạn phải có thể giải thích được từ hợp đồng đến kết quả thu nợ.

### 19.1. Dữ liệu bằng chứng tối thiểu

- Loan account ID, installment ID và collection instruction ID.
- Hợp đồng tín dụng, phụ lục, clause ID và contract version.
- Contractual due date, convention và định nghĩa Business Day.
- Calendar ID/version, jurisdiction, currency, rail và timezone.
- Adjusted collection date, lý do điều chỉnh và thuật toán/convention version.
- Principal, rate, day-count basis, số ngày và calculation detail.
- Allocation rule version và số tiền gốc/lãi/phí.
- Mandate ID, tài khoản nguồn và trạng thái xác thực.
- Cutoff, request timestamp, attempt ID, payment ID và bank reference.
- Journal ID/line ID, posting date, value date và số dư trước/sau.
- Notification message ID và trạng thái gửi.
- Exception ID, reason code, owner, SLA và resolution evidence.

### 19.2. Các exception thường gặp

| Exception | Dấu hiệu | Cách xử lý |
|---|---|---|
| Calendar mismatch | Hai hệ thống tính ra adjusted date khác nhau | Kiểm tra contract version và calendar version; chưa thu theo ngày mơ hồ |
| Wrong convention | Hệ thống dùng Following trong khi hợp đồng quy định Preceding | Sửa lịch có audit; đánh giá lãi/late charge và thông báo |
| Holiday omitted | Ngày nghỉ chưa được nạp vào calendar | Tạo calendar correction, tính impact và bảo vệ khách hàng khỏi phí sai |
| Cutoff miss | Lệnh đến sau cutoff | Áp dụng điều khoản cutoff; lưu timestamp và thông báo |
| Insufficient funds | Debit bị từ chối do thiếu tiền | Không giảm principal; retry theo policy; theo dõi grace |
| Mandate invalid | Mandate bị hủy/hết hạn | Dừng retry tự động, yêu cầu phương thức thanh toán hợp lệ |
| Partial collection | Thu được một phần | Phân bổ theo waterfall, giữ amount còn thiếu và tính overdue theo hợp đồng |
| Payment UNKNOWN | Timeout, chưa có ACK | Tra cứu cùng ID/reference; không tạo lệnh mới |
| Duplicate debit | Cùng collection ID tạo hai debit | Mở incident, giữ bằng chứng, xử lý reversal/refund có phê duyệt |
| Posting missing | Tiền đã đi nhưng loan subledger chưa cập nhật | Tạo missing posting exception; không thu lần hai |
| Value date mismatch | Posting date/value date không đúng điều khoản | Xác minh rail và điều chỉnh accrual theo approval |
| Statement mismatch | Thông báo khác số tiền/điều chỉnh ngày | Đối chiếu nguồn dữ liệu và phát hành thông báo sửa có reference |

### 19.3. Không xóa lịch sử

Không ghi đè contractual due date, adjusted date, calendar version, amount hoặc payment status cũ. Khi sửa, tạo correction event với before/after, lý do, actor, approver và reference đến bản ghi trước.

## 20. Tải cao, độ trễ và tính đúng của số dư

Vào ngày sau kỳ nghỉ lễ, nhiều khoản vay có thể cùng được thu. Hệ thống phải xử lý đúng calendar, lãi, reservation và idempotency dù số lượng lệnh tăng mạnh.

### 20.1. Độ trễ cần theo dõi

- Thời gian tính adjusted date cho từng installment.
- Thời gian xác định calendar version và convention.
- Thời gian tính lại interest accrual và amount due.
- Thời gian tạo reservation và collection instruction.
- Thời gian gửi attempt, nhận ACK và settlement.
- Thời gian cập nhật loan subledger, GL và available balance.
- Thời gian gửi statement/notification.
- Thời gian phát hiện UNKNOWN/duplicate và mở exception.

Chỉ tiêu p95/p99 phải được xác định theo kênh, số lượng khoản vay, loại rail và thời điểm cao điểm. Độ trễ giao diện không được làm lặp debit hoặc làm thay đổi sai ngày giá trị.

### 20.2. Kiểm soát đồng thời

- Hai collection độc lập cùng một tài khoản phải kiểm tra số dư lũy kế.
- Retry cùng collection ID chỉ có một debit effect.
- Reservation phải được tạo/tiêu thụ/giải phóng đúng một lần.
- Không để hai installment cùng dùng một reservation ID.
- Nếu payment đã UNKNOWN, không tạo collection mới bằng ID khác.
- Nếu batch EOD chạy lại, không tạo thêm accrual hoặc late charge trùng.
- Nếu calendar version thay đổi trong lúc batch đang chạy, mỗi record phải dùng một version nhất quán và có thể truy vết.

### 20.3. Không dùng stale available balance

Nếu hai khoản thu 26,7 triệu và 25,3 triệu cùng trích từ tài khoản có 40 triệu, mỗi lệnh riêng có thể thấy số dư ban đầu đủ. Hệ thống phải kiểm tra/reserve theo thứ tự và tổng nghĩa vụ; không cho cả hai cùng thành công nếu tổng số tiền vượt số dư khả dụng và không có thỏa thuận thấu chi.

### 20.4. Rerun batch

Chạy lại batch tính lãi hoặc collection phải dùng calculation run ID, collection ID và idempotency key. Kết quả đã posted phải được nhận diện; rerun không tạo accrual, debit, late charge hoặc notification tài chính trùng. Nếu cần tính lại do calendar correction, tạo version/adjustment mới có reference.

## 21. Quy trình rà soát ngày đến hạn rơi vào ngày nghỉ

1. Lấy installment ID, loan account và lịch trả nợ đã ký.
2. Xác định contractual due date từ schedule version có hiệu lực.
3. Đọc clause về Business Day, holiday convention, currency và địa điểm.
4. Xác định calendar ID/version và kiểm tra ngày nghỉ/cuối tuần.
5. Tính adjusted collection date đúng convention.
6. Xác định cutoff và lịch hoạt động của bank/rail có liên quan.
7. Xác định value date được phép và cách xử lý clearing delay.
8. Tính số ngày lãi theo day-count basis và ngày hiệu lực.
9. Xác định adjustment có kéo dài accrual hay không theo hợp đồng.
10. Xác định adjustment có ảnh hưởng maturity cuối hay không.
11. Tính principal, interest, fee và total due.
12. Kiểm tra allocation rule và trạng thái mandate.
13. Kiểm tra available balance, reservation và các collection khác.
14. Tạo collection instruction có ID/idempotency key.
15. Gửi thông báo ngày thu và số tiền cho khách hàng.
16. Thực hiện debit/clearing và ghi nhận payment result.
17. Phân bổ tiền vào interest/principal theo waterfall.
18. Cập nhật loan subledger, GL, available balance và next installment.
19. Xử lý partial/failed/UNKNOWN và grace/overdue theo điều khoản.
20. Đối soát cuối ngày và lưu evidence trail.

## 22. Câu hỏi thực hành và hướng dẫn tự đối chiếu

### Câu 1. Vì sao ngày 30/04/2026 được chuyển sang 04/05 trong case?

**Hướng dẫn:** Contractual due date là thứ Năm 30/04 và calendar version của case đánh dấu 30/04, 01/05 là ngày nghỉ; 02/05, 03/05 là cuối tuần. Hợp đồng chọn Following nên ngày làm việc kế tiếp là thứ Hai 04/05. Không sửa ngày gốc trong lịch.

### Câu 2. Nếu hợp đồng chọn Preceding thì ngày điều chỉnh là ngày nào?

**Hướng dẫn:** Ngày làm việc liền trước là 29/04/2026. Chỉ áp dụng nếu Preceding được ghi trong hợp đồng; không tự chuyển sang 29/04 vì muốn giữ kỳ trong tháng.

### Câu 3. Vì sao Modified Following cũng ra 29/04 trong case?

**Hướng dẫn:** Following đưa ngày đến 04/05, thuộc tháng 5 thay vì tháng 4. Theo định nghĩa Modified Following đã giả định, phải lùi về ngày làm việc trước trong tháng 4 là 29/04.

### Câu 4. Tính lãi 34 ngày theo Actual/365.

**Hướng dẫn:** 600.000.000 × 12% × 34/365 = khoảng 6.706.849,32 VND. Nếu hợp đồng chỉ tính đến contractual due date, dùng 30 ngày và lãi khoảng 5.917.808,22 VND.

### Câu 5. Nếu collection thành công ngày 04/05, dư nợ gốc còn bao nhiêu?

**Hướng dẫn:** Thu gốc kỳ này 20.000.000 VND, nên dư nợ từ 600.000.000 giảm còn 580.000.000 VND. Lãi được thu riêng, không giảm principal.

### Câu 6. Nếu chỉ thu được 10 triệu và allocation ưu tiên lãi?

**Hướng dẫn:** Thu 6.706.849 VND lãi trước, phần còn lại 3.293.151 VND giảm gốc. Dư nợ gốc còn 596.706.849 VND; gốc kỳ này còn thiếu 16.706.849 VND.

### Câu 7. Khách hàng trả vào ngày 04/05 có bị overdue từ 01/05 không?

**Hướng dẫn:** Không trong case. Hợp đồng cho phép Following và coi thanh toán ngày điều chỉnh là đúng hạn. Grace period chỉ tính sau adjusted date. Không thu late charge chỉ vì ngày 30/04 là ngày nghỉ.

### Câu 8. Attempt đầu timeout nhưng statement cho thấy đã debit. Có được gửi lệnh thu mới không?

**Hướng dẫn:** Không. Tra cứu cùng collection ID/idempotency key, payment reference và journal. Retry cùng instruction phải trả lại kết quả gốc, không tạo debit thứ hai.

### Câu 9. Kỳ tháng 5 và kỳ tháng 4 cùng trích từ một tài khoản có phải retry không?

**Hướng dẫn:** Không nếu có installment ID và collection ID riêng, nghĩa vụ khác kỳ và có amount/due date riêng. Hai collection hợp lệ tạo hai tác động riêng; cần kiểm tra số dư lũy kế.

### Câu 10. Nếu ngân hàng sửa calendar sau khi đã tính late charge thì làm gì?

**Hướng dẫn:** Giữ version lịch cũ, ghi nhận version mới và nguồn sửa, tính lại adjusted date/grace/overdue, xác định late charge bị ảnh hưởng và hoàn/điều chỉnh có reference nếu đã thu sai. Không xóa lịch sử.

### Câu 11. Ngày thu được điều chỉnh có làm final maturity tự động lùi bốn ngày không?

**Hướng dẫn:** Không trong case. Chỉ điều chỉnh maturity nếu điều khoản maturity quy định rõ. Ngày thu của một installment và ngày đáo hạn cuối là hai trường khác nhau.

### Câu 12. Payment đã gửi trước cutoff nhưng clearing đến ngày sau thì ngày nào được dùng?

**Hướng dẫn:** Xem clause về deemed payment, rail, acceptance, settlement và value date. Lưu toàn bộ timestamp/reference; không tự lấy posting date làm value date và không quy lỗi cho khách hàng nếu hợp đồng bảo vệ lệnh đã gửi hợp lệ đúng hạn.

## 23. Tiêu chí nghiệm thu nghiệp vụ

| Mã | Điều kiện và thao tác | Kết quả mong đợi |
|---|---|---|
| AC-01 | Lưu lịch trả nợ có due date 30/04/2026 | Giữ nguyên contractual due date trong schedule |
| AC-02 | Hợp đồng quy định Following | Adjusted collection date là 04/05/2026 theo calendar case |
| AC-03 | Hợp đồng quy định Preceding | Adjusted date là 29/04/2026 |
| AC-04 | Hợp đồng quy định Modified Following | Following vượt tháng nên adjusted date là 29/04/2026 |
| AC-05 | Hợp đồng không nêu convention rõ | Không tự chọn; chuyển xác nhận điều khoản có thẩm quyền |
| AC-06 | Lưu adjusted date | Lưu song song contractual due date và adjusted date, không ghi đè |
| AC-07 | Tính ngày làm việc bằng calendar version | Lưu calendar ID, version, jurisdiction và currency |
| AC-08 | Ngày nghỉ được thêm vào calendar version mới | Không ghi đè version cũ; tạo lịch sử thay đổi |
| AC-09 | Ngày 30/04 là holiday theo lịch case | Không tạo collection attempt vào ngày nghỉ nếu convention yêu cầu dời |
| AC-10 | Ngày 01/05 holiday và 02-03/05 cuối tuần | Following tìm ngày làm việc 04/05 |
| AC-11 | Calendar bank và rail khác nhau | Áp dụng lịch được hợp đồng viện dẫn; lưu lịch rail riêng khi cần |
| AC-12 | Currency calendar khác local calendar | Không suy ra ngày làm việc chỉ từ quốc gia hoặc đồng tiền |
| AC-13 | Hợp đồng chọn lịch tại một jurisdiction | Tính adjusted date theo đúng jurisdiction đã ký |
| AC-14 | Lưu timestamp sự kiện | Có timezone/offset và UTC instant khi cần |
| AC-15 | Case dùng Asia/Ho_Chi_Minh | Hiển thị cutoff theo UTC+07:00 |
| AC-16 | Rail ở nơi có DST | Dùng timezone có DST và offset đúng tại thời điểm giao dịch |
| AC-17 | Ngày thu vượt sang tháng khác | Giữ contractual due date và adjusted date riêng; áp dụng convention đúng |
| AC-18 | Due date cuối năm được điều chỉnh | Xác định posting/value date và kỳ kế toán riêng |
| AC-19 | Ngày 29/02 trong năm nhuận | Áp dụng đúng day-count basis đã ký |
| AC-20 | Due date ngày 31 nhưng tháng sau không có ngày 31 | Áp dụng end-of-month rule trong hợp đồng |
| AC-21 | Hợp đồng kéo dài accrual đến adjusted value date | Tính lãi đến ngày value date theo day-count |
| AC-22 | Hợp đồng chỉ tính lãi đến contractual due date | Không tự cộng thêm lãi cho các ngày dời thu |
| AC-23 | Case Actual/365, principal 600 triệu, rate 12%, 30 ngày | Lãi khoảng 5.917.808,22 VND trước làm tròn |
| AC-24 | Cùng dữ kiện với 34 ngày | Lãi khoảng 6.706.849,32 VND trước làm tròn |
| AC-25 | Cùng dữ kiện với 29 ngày | Lãi khoảng 5.720.547,95 VND trước làm tròn |
| AC-26 | Following làm accrual tăng 4 ngày theo case | Chênh lãi khoảng 789.041,10 VND trước làm tròn |
| AC-27 | Điều chỉnh ngày trả một kỳ | Không tự thay đổi final maturity |
| AC-28 | Final maturity rơi vào ngày nghỉ | Áp dụng maturity clause riêng, không suy diễn từ installment convention |
| AC-29 | Gốc kỳ này là 20 triệu và lãi 34 ngày | Tổng kỳ phải thu khoảng 26.706.849 VND sau làm tròn |
| AC-30 | Thu đủ 26.706.849 VND theo waterfall case | Thu lãi 6.706.849 và gốc 20 triệu |
| AC-31 | Sau thu đủ kỳ | Dư nợ gốc giảm từ 600 triệu xuống 580 triệu |
| AC-32 | Thu một phần 10 triệu, allocation lãi trước | Lãi thu 6.706.849; gốc thu 3.293.151; principal còn 596.706.849 |
| AC-33 | Thu vượt nghĩa vụ kỳ | Phần vượt được xử lý theo điều khoản trả trước, không tự động phân bổ |
| AC-34 | Grace period là 2 ngày làm việc sau 04/05 | Grace là 05/05 và 06/05; overdue từ 07/05 nếu còn thiếu |
| AC-35 | Thu đủ vào adjusted date | Không ghi overdue/late charge chỉ vì contractual date là holiday |
| AC-36 | Thu thiếu trong grace period | Theo dõi phần thiếu; chưa áp overdue trước mốc hợp đồng |
| AC-37 | Sau grace còn gốc 16.706.849 VND | Tính overdue/default interest từ ngày hiệu lực theo clause |
| AC-38 | Default rate case là 150% của 12% | Dùng 18%/năm cho phần gốc quá hạn theo giả định |
| AC-39 | Auto-debit mandate hết hiệu lực | Không tiếp tục retry tự động; tạo exception và yêu cầu phương thức hợp lệ |
| AC-40 | Tài khoản nguồn không đủ tiền | Không giảm principal; ghi reason, release reservation và retry theo policy |
| AC-41 | Tạo reservation thu nợ 26.706.849 VND | Ledger giữ nguyên; available giảm đúng số reservation |
| AC-42 | Reservation chuyển thành debit posted | Consume reservation một lần; không giảm available hai lần |
| AC-43 | Debit thất bại trước posting | Không tạo bút toán giảm deposit/principal/interest |
| AC-44 | Retry cùng collection ID/idempotency key | Chỉ có một debit effect; trả lại trạng thái instruction gốc |
| AC-45 | Retry sau timeout nhưng payment đã posted | Tra cứu và trả kết quả gốc; không tạo debit mới |
| AC-46 | Cùng collection ID nhưng payload khác | Từ chối conflict; không ghi đè amount/account/value date |
| AC-47 | Hai installment có ID khác nhau | Xử lý thành hai nghĩa vụ độc lập và hai collection riêng |
| AC-48 | Hai collection độc lập cùng tài khoản | Kiểm tra available balance lũy kế; không coi là retry |
| AC-49 | Một installment có nhiều partial collection | Cộng đúng amount đã thu; không vượt nghĩa vụ và giữ phần còn thiếu |
| AC-50 | Payment UNKNOWN | Giữ UNKNOWN, tra cứu ID/reference; không tạo instruction mới |
| AC-51 | Payment gửi trước cutoff nhưng clearing chậm | Áp dụng deemed-payment/value-date clause; lưu timestamp và rail evidence |
| AC-52 | Lệnh đến sau cutoff | Áp dụng ngày xử lý theo cutoff đã ký; lưu request timestamp |
| AC-53 | Payment return sau posting | Tạo reversal/adjustment tham chiếu collection gốc; cập nhật principal/interest |
| AC-54 | EOD ngày 30/04 trong case | Principal vẫn 600 triệu; accrual 30 ngày; status holiday-adjusted, không overdue |
| AC-55 | EOD ngày 01-03/05 | Tiếp tục accrual; không giảm principal khi chưa có payment value date |
| AC-56 | EOD ngày 04/05 thu đủ | Principal 580 triệu; interest receivable kỳ bằng 0; collection PAID |
| AC-57 | EOD có UNKNOWN | Đối chiếu journal/payment/statement; không tạo debit trùng hoặc giữ reservation trùng |
| AC-58 | Journal accrual lãi | Tổng Nợ/Có cân bằng và khớp calculation detail |
| AC-59 | Journal thu nợ đủ | Debit deposit liability bằng credit principal plus interest receivable |
| AC-60 | Calendar correction sau khi đã tính late charge | Tính lại ảnh hưởng; điều chỉnh/hoàn charge sai có reference và approval |
| AC-61 | Gửi thông báo trước kỳ | Hiển thị contractual due date, adjusted date, amount và phương thức thu |
| AC-62 | Gửi biên nhận sau thu | Hiển thị principal, interest, value date, posting date, dư nợ sau thu và reference |
| AC-63 | Thu thất bại/partial | Thông báo amount đã thu/còn thiếu, grace và bước tiếp theo; không báo overdue sớm |
| AC-64 | Lịch thay đổi sau thông báo | Gửi thông báo cập nhật; giữ message history và template version |
| AC-65 | Batch EOD chạy lại | Không tạo accrual, late charge, debit hoặc notification tài chính trùng |
| AC-66 | Hai collection đồng thời trên cùng tài khoản | Kiểm tra/reserve theo trạng thái mới nhất; không dùng stale available balance |
| AC-67 | Posting date khác value date | Lưu cả hai; tính lãi theo value date được hợp đồng/rail xác định |
| AC-68 | Đóng exception calendar mismatch | Có contract clause, calendar version, adjusted date, impact và approval |
| AC-69 | Đóng kỳ trả nợ | Schedule, loan subledger, deposit account, GL, payment và statement khớp |
| AC-70 | Rà soát toàn bộ case | Có evidence trail cho due date, convention, calendar, interest, collection, allocation và kết quả cuối |

### Checklist dữ liệu cho kỳ trả nợ có ngày nghỉ

- Loan account ID, installment ID, customer ID và collection instruction ID.
- Contractual due date và schedule version.
- Clause ID/version về Business Day và holiday convention.
- Jurisdiction, currency, bank calendar, rail calendar và calendar version.
- Adjusted collection date, value date, posting date và settlement date.
- Timezone/offset, cutoff và timestamp nhận/gửi lệnh.
- Principal opening, principal installment, interest rate và rate version.
- Day-count basis, số ngày, daily accrual và rounding mode.
- Allocation rule version, principal paid, interest paid, fee và late charge.
- Grace period, overdue start date và default rate.
- Mandate ID, source account, available balance và reservation.
- Collection ID, attempt ID, idempotency key, payment ID và bank reference.
- Journal ID/line ID, ledger balance, available balance và closing principal.
- Statement, notification message ID, delivery status và template version.
- Calendar correction event, exception ID, owner, SLA và resolution evidence.

Kết luận nghiệp vụ phải giữ nguyên ngày đến hạn theo hợp đồng, ghi rõ ngày thu đã điều chỉnh theo convention được ký, dùng đúng lịch có phiên bản và tính lãi theo day-count/value date đã thỏa thuận. Ngày nghỉ không tự tạo quá hạn; việc thu một phần, thất bại hoặc UNKNOWN phải được xử lý theo allocation, grace và trạng thái thanh toán thực tế. Retry cùng collection instruction chỉ tạo một debit effect, còn các kỳ trả nợ độc lập có ID riêng phải được ghi nhận riêng trên dư nợ và tài khoản khách hàng.
