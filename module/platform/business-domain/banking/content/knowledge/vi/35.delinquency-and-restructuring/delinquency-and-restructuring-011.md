# Thực hành dựng lại diễn biến khoản vay trả thiếu qua nhiều kỳ

Khi khách hàng trả thiếu trong nhiều kỳ liên tiếp, số tiền nhận ở kỳ hiện tại có thể được dùng để thanh toán phần còn thiếu của kỳ cũ trước khi chạm đến nghĩa vụ mới. Vì vậy, chỉ nhìn tổng tiền khách hàng đã chuyển trong tháng hoặc số dư gốc cuối ngày sẽ không đủ để kết luận khoản vay đã trả được bao nhiêu, còn thiếu khoản nào và đang quá hạn bao lâu.

Ngân hàng cần dựng lại diễn biến theo từng **kỳ gốc**, **kỳ lãi**, **payment**, **dòng phân bổ** và **bút toán**. Mỗi khoản thanh toán phải được nối với mã giao dịch gốc, ngày giá trị, số tiền thực nhận và thứ tự phân bổ có hiệu lực. Sau khi phân bổ, phải tính lại dư nợ gốc, lãi còn phải thu, phần nghĩa vụ còn thiếu và DPD của từng kỳ. Một lần gửi lại cùng payment ID chỉ có một tác động tài chính; hai lệnh thanh toán độc lập có thể cùng làm giảm dư nợ nếu mỗi lệnh được khách hàng xác nhận và xử lý hợp lệ.

Bài thực hành này dùng một khoản vay trả gốc hằng tháng, lãi tính theo dư nợ gốc thực tế và một waterfall giả định rõ ràng. Mục tiêu là dựng lại toàn bộ diễn biến từ kỳ đầu đến nhiều kỳ trả thiếu, xác định số dư sau từng lần thu và đối chiếu với sổ khoản vay, tài khoản thanh toán và sổ cái.

## 1. Dữ liệu cần thu thập trước khi dựng lại khoản vay

Không bắt đầu từ số tổng hợp cuối ngày. Trước hết phải có hồ sơ hợp đồng, lịch trả nợ có hiệu lực và lịch sử giao dịch chi tiết. Nếu thiếu ngày giá trị, mã payment hoặc dòng phân bổ, cần ghi rõ phần nào chưa thể kết luận.

| Nhóm dữ liệu | Trường cần có | Mục đích |
|---|---|---|
| Hồ sơ khoản vay | Loan ID, CIF, tài khoản vay, đồng tiền, sản phẩm, trạng thái | Xác định đúng khoản vay và phạm vi nghĩa vụ |
| Hợp đồng | Số tiền, ngày giải ngân, thời hạn, lãi suất, cơ sở ngày, điều khoản trả nợ | Xác định nghĩa vụ pháp lý và cách tính gốc/lãi |
| Lịch gốc | Installment ID, ngày đến hạn, gốc dự kiến, gốc đã trả, gốc còn thiếu | Theo dõi từng kỳ gốc riêng biệt |
| Lịch lãi | Interest period ID, khoảng tính lãi, ngày đến hạn, dư nợ và lãi suất tính lãi | Tái lập lãi phát sinh và lãi đến hạn |
| Payment | Payment ID, idempotency key, số tiền, đồng tiền, tài khoản nguồn, trạng thái | Phân biệt giao dịch gốc, retry và giao dịch độc lập |
| Ngày giao dịch | Thời điểm tạo lệnh, thời điểm ngân hàng nhận, ngày quyết toán, ngày giá trị | Xác định lệnh có được thực hiện đúng hạn và ngày bắt đầu giảm dư nợ |
| Allocation | Allocation ID, kỳ, thành phần gốc/lãi/phí, số tiền phân bổ | Xác định chính xác tiền đã trả vào đâu |
| Bút toán | Journal ID, tài khoản Nợ/Có, ngày hạch toán, ngày giá trị, tham chiếu payment | Đối chiếu tiền, khoản phải thu và dư nợ |
| Ngoại lệ | Pending, UNKNOWN, reversed, refunded, miễn/giảm, cơ cấu | Tránh tính giao dịch chưa hoàn tất hoặc đã đảo như khoản thu bình thường |

### 1.1. Phân biệt các mốc thời gian

Một lệnh có thể có nhiều thời điểm:

- `initiated_at`: khách hàng tạo lệnh.
- `received_at`: ngân hàng tiếp nhận lệnh.
- `accepted_at`: ngân hàng chấp nhận lệnh theo điều kiện sản phẩm.
- `settled_at`: tiền đã được quyết toán/nhận theo xác nhận hợp lệ.
- `value_date`: ngày giá trị dùng ghi nhận nghĩa vụ và tính lãi theo hợp đồng.
- `posted_at`: thời điểm bút toán được ghi sổ.
- `due_date`: ngày nghĩa vụ gốc/lãi đến hạn.

Không dùng `initiated_at` thay cho `settled_at` để kết luận đã thu tiền. Không dùng ngày ghi sổ muộn hơn để tự ý thay ngày giá trị nếu quy tắc thanh toán quy định ngày giá trị khác. Khi dựng lại lịch sử, phải giữ cả thời điểm thực tế lẫn ngày giá trị.

### 1.2. Phân biệt bốn số tiền

| Số tiền | Cách hiểu |
|---|---|
| Due amount | Nghĩa vụ đã đến hạn theo hợp đồng/lịch có hiệu lực |
| Received amount | Tiền ngân hàng đã nhận hoặc được xác nhận quyết toán |
| Allocated amount | Phần tiền nhận đã phân bổ hợp lệ vào gốc, lãi, phí hoặc nghĩa vụ khác |
| Shortfall | Nghĩa vụ đến hạn còn thiếu sau phân bổ |

Tiền đã nhận nhưng chưa xác định được khoản vay/kỳ phải trả được giữ ở trạng thái chờ phân bổ. Nó không tự động làm giảm gốc hoặc lãi. Lệnh đang `PENDING` hoặc `UNKNOWN` cũng chưa được coi là tiền đã thu cho đến khi có kết quả xác minh.

## 2. Quy tắc nghiệp vụ dùng trong tình huống thực hành

Một bài dựng lại chỉ có kết quả duy nhất khi quy tắc phân bổ, ngày giá trị và cách tính lãi được xác định. Tình huống dưới đây sử dụng các giả định cụ thể để người học có thể kiểm tra từng phép tính.

| Quy tắc | Giả định của tình huống |
|---|---|
| Số tiền giải ngân | 120.000.000 VND ngày 15/01/2025 |
| Thời hạn | 6 kỳ tháng; gốc dự kiến 20.000.000 VND mỗi kỳ |
| Ngày đến hạn | Ngày 15 hằng tháng, kỳ đầu 15/02/2025 |
| Lãi suất | 1% cho mỗi kỳ tháng trong ví dụ |
| Cơ sở tính lãi | Tính trên dư nợ gốc thực tế đầu kỳ; đây là quy ước đơn giản riêng của tình huống, không phải quy tắc chung cho mọi khoản vay |
| Lịch lãi | Lãi đến hạn cùng ngày với kỳ gốc mỗi tháng |
| Waterfall giữa các kỳ | Kỳ có ngày đến hạn cũ nhất được xử lý trước |
| Waterfall trong một kỳ | Lãi đến hạn trước, sau đó đến gốc của kỳ đó |
| Phí | Không có phí trong tình huống chính |
| Ngày giá trị | Các khoản thanh toán đã settled có ngày giá trị bằng ngày ghi trong bảng |
| Ngày nghỉ/cutoff | Bỏ qua điều chỉnh ngày nghỉ và giờ cắt để tập trung vào phân bổ |
| Quá hạn | Nghĩa vụ chưa trả sau ngày đến hạn chuyển sang quá hạn từ ngày kế tiếp; DPD tính theo ngày lịch, không có thời gian ân hạn trong ví dụ |
| Lãi quá hạn | Không tính thêm lãi quá hạn trong phép dựng số chính; chỉ theo dõi lãi hợp đồng đến hạn để tránh trộn thêm giả định |

Waterfall giả định là **kỳ cũ nhất trước; trong mỗi kỳ, lãi trước rồi gốc**. Đây không phải waterfall áp dụng cho mọi ngân hàng. Khi làm nghiệp vụ thực tế, phải dùng điều khoản hợp đồng và chính sách được phê duyệt. Nếu chính sách quy định thứ tự khác, cùng một số tiền nhận có thể làm thay đổi phần gốc/lãi còn thiếu và DPD của từng thành phần.

## 3. Tình huống: khách hàng trả thiếu liên tiếp qua bốn kỳ

Khách hàng vay 120.000.000 đồng. Khoản vay có sáu kỳ gốc, mỗi kỳ dự kiến 20.000.000 đồng. Lãi mỗi kỳ bằng 1% dư nợ gốc thực tế đầu kỳ. Khách hàng không trả đủ số tiền đến hạn ở bốn kỳ đầu mà có các khoản thanh toán sau:

| Payment ID | Ngày giá trị | Số tiền nhận | Ghi chú |
|---|---|---:|---|
| PAY-001 | 15/02/2025 | 10.000.000 | Thanh toán một phần kỳ 1 |
| PAY-002 | 15/03/2025 | 15.000.000 | Thanh toán khi kỳ 2 đến hạn; còn thiếu kỳ 1 |
| PAY-003 | 15/04/2025 | 25.000.000 | Thanh toán khi kỳ 3 đến hạn; còn thiếu kỳ 2 |
| PAY-004 | 15/05/2025 | 5.000.000 | Thanh toán khi kỳ 4 đến hạn; còn thiếu kỳ 3 |

Tất cả bốn payment trong bảng đã được xác nhận nhận tiền và có ngày giá trị như trên. Không có khoản hoàn tiền, đảo giao dịch, miễn/giảm, trả trước được chỉ định hoặc cơ cấu nợ. Không có khoản thu nào khác ngoài bốn payment này.

### 3.1. Lịch nghĩa vụ ban đầu

Lịch gốc theo hợp đồng là 20.000.000 đồng mỗi tháng. Lãi được tính lại theo dư nợ thực tế đầu kỳ sau các khoản trả gốc đã được phân bổ. Vì khách hàng trả thiếu, lãi kỳ sau không được tính trên dư nợ giả định nếu khách hàng đã thực trả một phần gốc.

| Kỳ | Ngày đến hạn | Gốc theo lịch | Công thức lãi | Lãi dự kiến ban đầu nếu gốc chưa giảm |
|---|---|---:|---|---:|
| 1 | 15/02/2025 | 20.000.000 | 120.000.000 × 1% | 1.200.000 |
| 2 | 15/03/2025 | 20.000.000 | Dư nợ thực tế đầu kỳ × 1% | Cần tính lại |
| 3 | 15/04/2025 | 20.000.000 | Dư nợ thực tế đầu kỳ × 1% | Cần tính lại |
| 4 | 15/05/2025 | 20.000.000 | Dư nợ thực tế đầu kỳ × 1% | Cần tính lại |
| 5 | 15/06/2025 | 20.000.000 | Dư nợ thực tế đầu kỳ × 1% | Chưa đến hạn tại ngày báo cáo |
| 6 | 15/07/2025 | 20.000.000 | Dư nợ thực tế đầu kỳ × 1% | Chưa đến hạn tại ngày báo cáo |

### 3.2. Kỳ 1: nhận 10 triệu trên nghĩa vụ 21,2 triệu

Ngày 15/02/2025, dư nợ gốc đầu kỳ là 120.000.000 đồng. Lãi kỳ 1:

\[
I_1 = 120.000.000 \times 1\% = 1.200.000
\]

Tổng nghĩa vụ kỳ 1:

\[
Due_1 = 20.000.000 + 1.200.000 = 21.200.000
\]

Khách hàng trả 10.000.000 đồng. Theo thứ tự lãi trước rồi gốc:

| Thành phần kỳ 1 | Đến hạn | Phân bổ PAY-001 | Còn thiếu |
|---|---:|---:|---:|
| Lãi | 1.200.000 | 1.200.000 | 0 |
| Gốc | 20.000.000 | 8.800.000 | 11.200.000 |
| **Tổng** | **21.200.000** | **10.000.000** | **11.200.000** |

Dư nợ gốc sau phân bổ:

\[
P_1 = 120.000.000 - 8.800.000 = 111.200.000
\]

Kết luận kỳ 1: lãi đã thanh toán đủ; gốc còn thiếu 11.200.000 đồng. Dư nợ gốc chỉ giảm 8.800.000 đồng, không giảm toàn bộ 10.000.000 đồng tiền nhận. Phần gốc thiếu giữ ngày đến hạn 15/02/2025.

### 3.3. Kỳ 2: khoản thu mới phải xử lý phần gốc kỳ 1 trước

Ngày 15/03/2025, lãi kỳ 2 được tính trên dư nợ thực tế đầu kỳ sau khoản gốc đã thu ở kỳ 1:

\[
I_2 = 111.200.000 \times 1\% = 1.112.000
\]

Kỳ 2 có 20.000.000 đồng gốc đến hạn và 1.112.000 đồng lãi đến hạn. Tuy nhiên, kỳ 1 còn thiếu 11.200.000 đồng gốc. Theo waterfall kỳ cũ nhất trước, PAY-002 được phân bổ như sau:

| Thứ tự | Nghĩa vụ | Số tiền phân bổ PAY-002 |
|---:|---|---:|
| 1 | Gốc còn thiếu kỳ 1 | 11.200.000 |
| 2 | Lãi kỳ 2 | 1.112.000 |
| 3 | Gốc kỳ 2 | 2.688.000 |
|  | **Tổng** | **15.000.000** |

Gốc kỳ 2 còn thiếu:

\[
20.000.000 - 2.688.000 = 17.312.000
\]

Dư nợ gốc sau PAY-002:

\[
P_2 = 111.200.000 - 11.200.000 - 2.688.000 = 97.312.000
\]

Kết luận kỳ 2: kỳ 1 được tất toán phần gốc còn thiếu vào ngày 15/03; kỳ 2 đã trả đủ lãi nhưng mới trả 2.688.000 đồng gốc. Số tiền 15.000.000 đồng không được phân bổ toàn bộ vào kỳ 2. Nếu chỉ xem tổng tiền thu trong tháng 3, người đối soát có thể nhầm rằng kỳ 2 đã được trả 15 triệu vào gốc; chi tiết allocation chứng minh 11,2 triệu đã dùng để đóng gốc kỳ 1.

### 3.4. Kỳ 3: tiếp tục phân bổ kỳ 2 trước khi trả kỳ hiện tại

Ngày 15/04/2025, lãi kỳ 3 tính trên dư nợ gốc thực tế đầu kỳ là 97.312.000 đồng:

\[
I_3 = 97.312.000 \times 1\% = 973.120
\]

Kỳ 2 còn thiếu 17.312.000 đồng gốc; kỳ 3 có 973.120 đồng lãi và 20.000.000 đồng gốc đến hạn. PAY-003 là 25.000.000 đồng, được phân bổ:

| Thứ tự | Nghĩa vụ | Số tiền phân bổ PAY-003 |
|---:|---|---:|
| 1 | Gốc còn thiếu kỳ 2 | 17.312.000 |
| 2 | Lãi kỳ 3 | 973.120 |
| 3 | Gốc kỳ 3 | 6.714.880 |
|  | **Tổng** | **25.000.000** |

Gốc kỳ 3 còn thiếu:

\[
20.000.000 - 6.714.880 = 13.285.120
\]

Dư nợ gốc sau PAY-003:

\[
P_3 = 97.312.000 - 17.312.000 - 6.714.880 = 73.285.120
\]

Kết luận kỳ 3: kỳ 2 được tất toán gốc vào ngày 15/04; kỳ 3 đã trả đủ lãi nhưng mới trả 6.714.880 đồng gốc. Phần gốc 13.285.120 đồng còn thiếu vẫn mang ngày đến hạn 15/04/2025.

### 3.5. Kỳ 4: khoản thu 5 triệu vẫn chưa chạm đến lãi/gốc kỳ hiện tại

Ngày 15/05/2025, lãi kỳ 4 tính trên dư nợ thực tế đầu kỳ 73.285.120 đồng:

\[
I_4 = 73.285.120 \times 1\% = 732.851,2
\]

Theo quy tắc làm tròn đến đồng gần nhất, lãi kỳ 4 là 732.851 đồng. Nghĩa vụ kỳ 4 gồm 20.000.000 đồng gốc và 732.851 đồng lãi. Tuy nhiên, kỳ 3 còn thiếu 13.285.120 đồng gốc. PAY-004 chỉ có 5.000.000 đồng nên toàn bộ khoản thu được phân bổ vào gốc còn thiếu kỳ 3.

| Nghĩa vụ | Đến hạn kỳ này/còn thiếu trước PAY-004 | Phân bổ PAY-004 | Còn thiếu sau PAY-004 |
|---|---:|---:|---:|
| Gốc còn thiếu kỳ 3 | 13.285.120 | 5.000.000 | 8.285.120 |
| Lãi kỳ 4 | 732.851 | 0 | 732.851 |
| Gốc kỳ 4 | 20.000.000 | 0 | 20.000.000 |
| **Tổng** | **34.017.971** | **5.000.000** | **29.017.971** |

Dư nợ gốc sau PAY-004:

\[
P_4 = 73.285.120 - 5.000.000 = 68.285.120
\]

Kết luận kỳ 4: khoản thu ngày 15/05 không trả được lãi hoặc gốc kỳ 4 vì phải xử lý gốc kỳ 3 cũ hơn trước. Tại ngày 16/05/2025, gốc kỳ 3 còn thiếu 8.285.120 đồng; lãi kỳ 4 còn thiếu 732.851 đồng; gốc kỳ 4 còn thiếu 20.000.000 đồng.

## 4. Bảng phân bổ toàn bộ bốn payment

Bảng này là chi tiết quan trọng nhất để dựng lại dòng tiền. Mỗi payment có thể được chia thành nhiều dòng phân bổ, nhưng tổng các dòng phải bằng đúng số tiền đã nhận.

| Payment ID | Kỳ/thành phần | Số tiền phân bổ | Ý nghĩa |
|---|---|---:|---|
| PAY-001 | Lãi kỳ 1 | 1.200.000 | Thanh toán đủ lãi kỳ 1 |
| PAY-001 | Gốc kỳ 1 | 8.800.000 | Trả một phần gốc kỳ 1 |
| **PAY-001** | **Tổng phân bổ** | **10.000.000** | **Khớp tiền nhận** |
| PAY-002 | Gốc kỳ 1 còn thiếu | 11.200.000 | Tất toán gốc kỳ 1 |
| PAY-002 | Lãi kỳ 2 | 1.112.000 | Thanh toán đủ lãi kỳ 2 |
| PAY-002 | Gốc kỳ 2 | 2.688.000 | Trả một phần gốc kỳ 2 |
| **PAY-002** | **Tổng phân bổ** | **15.000.000** | **Khớp tiền nhận** |
| PAY-003 | Gốc kỳ 2 còn thiếu | 17.312.000 | Tất toán gốc kỳ 2 |
| PAY-003 | Lãi kỳ 3 | 973.120 | Thanh toán đủ lãi kỳ 3 |
| PAY-003 | Gốc kỳ 3 | 6.714.880 | Trả một phần gốc kỳ 3 |
| **PAY-003** | **Tổng phân bổ** | **25.000.000** | **Khớp tiền nhận** |
| PAY-004 | Gốc kỳ 3 còn thiếu | 5.000.000 | Trả thêm một phần gốc kỳ 3 |
| **PAY-004** | **Tổng phân bổ** | **5.000.000** | **Khớp tiền nhận** |
| **Tổng bốn payment** |  | **55.000.000** | **Tổng tiền thực nhận và tổng phân bổ** |

### 4.1. Kiểm tra tổng tiền theo thành phần

| Thành phần | Tổng tiền nhận đã phân bổ | Cách kiểm tra |
|---|---:|---|
| Gốc | 51.714.880 | 8.800.000 + 11.200.000 + 2.688.000 + 17.312.000 + 6.714.880 + 5.000.000 |
| Lãi | 3.285.120 | 1.200.000 + 1.112.000 + 973.120 |
| Phí | 0 | Không có phí trong tình huống |
| **Tổng** | **55.000.000** | **51.714.880 + 3.285.120** |

Tổng tiền nhận là 10 + 15 + 25 + 5 = 55 triệu đồng. Tổng gốc đã thu 51.714.880 đồng và lãi đã thu 3.285.120 đồng; tổng phân bổ đúng 55.000.000 đồng. Không có tiền chờ phân bổ trong tình huống chính.

## 5. Dựng lại dư nợ gốc qua từng mốc

Không lấy tổng tiền nhận trừ thẳng vào dư nợ gốc. Chỉ phần được phân bổ vào gốc mới làm giảm dư nợ gốc.

| Mốc | Gốc đầu mốc | Giải ngân | Gốc được phân bổ | Gốc cuối mốc |
|---|---:|---:|---:|---:|
| 15/01/2025 | 0 | 120.000.000 | 0 | 120.000.000 |
| 15/02/2025 | 120.000.000 | 0 | 8.800.000 | 111.200.000 |
| 15/03/2025 | 111.200.000 | 0 | 13.888.000 | 97.312.000 |
| 15/04/2025 | 97.312.000 | 0 | 24.026.880 | 73.285.120 |
| 15/05/2025 | 73.285.120 | 0 | 5.000.000 | 68.285.120 |

Kiểm tra tổng:

\[
ClosingPrincipal = 120.000.000 - 51.714.880 = 68.285.120
\]

Tại ngày 16/05/2025, dư nợ gốc 68.285.120 đồng gồm:

- Gốc kỳ 3 còn thiếu: 8.285.120 đồng.
- Gốc kỳ 4 đến hạn nhưng chưa trả: 20.000.000 đồng.
- Gốc kỳ 5 chưa đến hạn: 20.000.000 đồng.
- Gốc kỳ 6 chưa đến hạn: 20.000.000 đồng.

Tổng: 8.285.120 + 20.000.000 + 20.000.000 + 20.000.000 = 68.285.120 đồng. Cách phân tách này giúp nhận diện phần gốc quá hạn, phần gốc đến hạn hiện tại và phần gốc tương lai.

## 6. Dựng lại lãi phải thu và lãi còn thiếu

Lãi phải được tính lại theo dư nợ thực tế đầu từng kỳ, không dùng lịch lãi ban đầu giả định khách hàng đã trả đủ gốc.

| Kỳ | Dư nợ đầu kỳ thực tế | Lãi suất giả định | Lãi kỳ | Phân bổ vào lãi | Lãi còn thiếu |
|---|---:|---:|---:|---:|---:|
| 1 | 120.000.000 | 1% | 1.200.000 | 1.200.000 | 0 |
| 2 | 111.200.000 | 1% | 1.112.000 | 1.112.000 | 0 |
| 3 | 97.312.000 | 1% | 973.120 | 973.120 | 0 |
| 4 | 73.285.120 | 1% | 732.851 | 0 | 732.851 |
| **Tổng đến hạn qua kỳ 4** |  |  | **4.017.971** | **3.285.120** | **732.851** |

Trong ví dụ, khoản thanh toán kỳ 4 ngày 15/05 đã được dùng để trả gốc kỳ 3 còn thiếu. Vì vậy lãi kỳ 4 chưa được thanh toán. Nếu hệ thống chỉ lưu một trường `total_paid = 55.000.000` và một trường `total_due`, người kiểm tra sẽ không biết 732.851 đồng lãi kỳ 4 còn thiếu.

Lãi cho kỳ tiếp theo, nếu tính từ sau ngày 15/05, phải dựa trên dư nợ gốc sau khi ghi nhận 5.000.000 đồng trả vào gốc kỳ 3, tức 68.285.120 đồng, theo ngày giá trị và công thức hợp đồng. Không tính lại lãi kỳ 4 trên dư nợ 68.285.120 đồng vì kỳ 4 đã được tính trên dư nợ đầu kỳ 73.285.120 đồng.

## 7. Dựng lại DPD theo từng kỳ và thành phần

DPD phải gắn với khoản nghĩa vụ còn thiếu và ngày đến hạn của khoản đó. Trong ví dụ, giả định báo cáo tại ngày 16/05/2025, ngày đến hạn không được điều chỉnh và DPD bằng số ngày lịch từ ngày đến hạn đến ngày báo cáo đối với phần chưa thanh toán.

| Kỳ/thành phần | Ngày đến hạn | Đã trả đến ngày 16/05 | Còn thiếu | Trạng thái tại 16/05 | DPD tại ngày tất toán/báo cáo |
|---|---|---:|---:|---|---:|
| Lãi kỳ 1 | 15/02/2025 | 1.200.000 | 0 | Paid | 0 |
| Gốc kỳ 1 | 15/02/2025 | 20.000.000 | 0 | Paid ngày 15/03 | 28 tại ngày tất toán |
| Lãi kỳ 2 | 15/03/2025 | 1.112.000 | 0 | Paid | 0 |
| Gốc kỳ 2 | 15/03/2025 | 20.000.000 | 0 | Paid ngày 15/04 | 31 tại ngày tất toán |
| Lãi kỳ 3 | 15/04/2025 | 973.120 | 0 | Paid | 0 |
| Gốc kỳ 3 | 15/04/2025 | 11.714.880 | 8.285.120 | Partially paid / Overdue | 31 |
| Lãi kỳ 4 | 15/05/2025 | 0 | 732.851 | Due / Overdue từ 16/05 | 1 |
| Gốc kỳ 4 | 15/05/2025 | 0 | 20.000.000 | Due / Overdue từ 16/05 | 1 |

Gốc kỳ 1 và kỳ 2 từng quá hạn trước khi được trả đủ. Tại ngày báo cáo, các kỳ này đã được tất toán; lịch sử vẫn phải lưu ngày đến hạn ban đầu, ngày trả đủ và DPD tại thời điểm trả. Không xóa lịch sử quá hạn chỉ vì số dư hiện tại bằng 0.

### 7.1. Không reset DPD khi nhận một khoản tiền bất kỳ

PAY-004 ngày 15/05 có 5.000.000 đồng nhưng được phân bổ vào gốc kỳ 3. Khoản này làm giảm phần gốc quá hạn kỳ 3 từ 13.285.120 xuống 8.285.120 đồng; nó không làm kỳ 3 hết quá hạn. DPD của phần còn thiếu vẫn tính từ ngày đến hạn 15/04 theo quy tắc giả định.

### 7.2. Không gắn DPD của gốc cho lãi chưa đến hạn

Trước ngày 15/05, lãi kỳ 4 đang phát sinh nhưng chưa đến hạn thanh toán. Nó không phải khoản lãi quá hạn của kỳ 3. Sau ngày 15/05, nếu chưa trả, lãi kỳ 4 chuyển sang trạng thái quá hạn theo quy tắc giả định. Phải lưu riêng loại nghĩa vụ và ngày đến hạn.

### 7.3. Phân biệt DPD theo thành phần và trạng thái khoản vay tổng thể

Một khoản vay có thể có gốc kỳ 3 DPD 31 ngày, lãi kỳ 4 DPD 1 ngày và gốc kỳ 4 DPD 1 ngày. Trạng thái tổng thể của khoản vay có thể được xác định theo khoản quá hạn lâu nhất hoặc quy tắc phân loại khác, nhưng không được thay thế chi tiết từng kỳ. Báo cáo quản trị phải giữ được cả hai cấp nhìn.

## 8. Bút toán minh họa cho các khoản thu một phần

Bút toán thực tế phụ thuộc hệ thống tài khoản và chính sách kế toán của ngân hàng. Ví dụ dưới đây giả định lãi đã được ghi nhận phải thu; các khoản thu sau đó ghi giảm đúng tài khoản phải thu và dư nợ gốc.

### 8.1. PAY-001: nhận 10 triệu, thu 1,2 triệu lãi và 8,8 triệu gốc

| Tài khoản | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Tiền gửi thanh toán/tiền thu | 10.000.000 |  |
| Lãi phải thu cho vay |  | 1.200.000 |
| Cho vay khách hàng - dư nợ gốc |  | 8.800.000 |
| **Tổng** | **10.000.000** | **10.000.000** |

Sau bút toán: lãi kỳ 1 đã thu đủ; dư nợ gốc giảm 8.800.000 đồng; gốc kỳ 1 còn thiếu 11.200.000 đồng.

### 8.2. PAY-002: nhận 15 triệu, tất toán gốc kỳ 1 rồi trả một phần kỳ 2

| Tài khoản | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Tiền gửi thanh toán/tiền thu | 15.000.000 |  |
| Cho vay khách hàng - dư nợ gốc kỳ 1 |  | 11.200.000 |
| Lãi phải thu kỳ 2 |  | 1.112.000 |
| Cho vay khách hàng - dư nợ gốc kỳ 2 |  | 2.688.000 |
| **Tổng** | **15.000.000** | **15.000.000** |

Một payment có ba dòng phân bổ. Không tạo ba lần ghi Nợ tài khoản nguồn; cũng không ghi Có dư nợ gốc 15.000.000 đồng toàn bộ vì 1.112.000 đồng đã thu lãi.

### 8.3. PAY-003: nhận 25 triệu, tất toán kỳ 2 rồi trả một phần kỳ 3

| Tài khoản | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Tiền gửi thanh toán/tiền thu | 25.000.000 |  |
| Cho vay khách hàng - dư nợ gốc kỳ 2 |  | 17.312.000 |
| Lãi phải thu kỳ 3 |  | 973.120 |
| Cho vay khách hàng - dư nợ gốc kỳ 3 |  | 6.714.880 |
| **Tổng** | **25.000.000** | **25.000.000** |

### 8.4. PAY-004: nhận 5 triệu, trả gốc kỳ 3 còn thiếu

| Tài khoản | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Tiền gửi thanh toán/tiền thu | 5.000.000 |  |
| Cho vay khách hàng - dư nợ gốc kỳ 3 |  | 5.000.000 |
| **Tổng** | **5.000.000** | **5.000.000** |

Không ghi giảm lãi kỳ 4 hoặc gốc kỳ 4. Những khoản đó vẫn còn phải thu tại ngày báo cáo.

### 8.5. Tiền nhận nhưng chưa xác định được kỳ nợ

Nếu ngân hàng nhận được 5.000.000 đồng nhưng chưa xác định được khoản vay hoặc chưa có căn cứ phân bổ, bút toán minh họa:

| Tài khoản | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Tiền gửi/tiền thu/clearing | 5.000.000 |  |
| Tiền thu nợ chờ phân bổ |  | 5.000.000 |
| **Tổng** | **5.000.000** | **5.000.000** |

Khi tra cứu và xác định đúng kỳ nợ, giảm tài khoản chờ và ghi giảm khoản phải thu tương ứng. Không vừa giữ nguyên khoản chờ vừa ghi giảm dư nợ như thể hai khoản tiền khác nhau.

### 8.6. Đảo khoản thu đã phân bổ

Nếu PAY-004 bị hoàn toàn bộ sau khi đã phân bổ, ngân hàng phải đảo đúng dòng phân bổ gốc kỳ 3 5.000.000 đồng, tham chiếu payment gốc và khôi phục số gốc còn thiếu kỳ 3 lên 13.285.120 đồng. Không tạo một khoản thu âm không liên kết hoặc sửa trực tiếp số dư cuối ngày mà không có bút toán đảo.

## 9. Phân biệt retry cùng payment với hai khoản thanh toán độc lập

Đây là điểm kiểm soát quan trọng khi dựng lại khoản vay trả thiếu. Hai khoản thanh toán có thể cùng số tiền, cùng tài khoản nguồn và cùng khoản vay nhưng vẫn là hai ý định độc lập nếu khách hàng tạo và xác nhận hai lệnh riêng. Ngược lại, một lệnh được gửi lại do timeout vẫn chỉ là một giao dịch tài chính.

| Tình huống | Định danh | Cách xử lý | Tác động số dư |
|---|---|---|---|
| Retry PAY-004 | Cùng payment ID, idempotency key và payload | Trả trạng thái lệnh gốc, không tạo allocation mới | Chỉ giảm gốc kỳ 3 5 triệu một lần |
| Hai lệnh 5 triệu độc lập | Hai payment ID, hai chỉ thị riêng và đủ điều kiện | Xử lý mỗi lệnh riêng theo waterfall | Có thể giảm gốc kỳ 3 tổng cộng 10 triệu |
| Cùng ID nhưng đổi số tiền | Khóa trùng, payload khác | Báo xung đột; yêu cầu tạo lệnh mới nếu khách hàng thực sự muốn trả thêm | Không ghi nhận lần hai bằng ID cũ |
| Một lệnh đã ghi Nợ nhưng phân bổ chưa xong | Có debit/clearing, thiếu allocation | Đối soát và hoàn tất phân bổ từ khoản tiền gốc | Không ghi Nợ tài khoản khách hàng lần nữa |
| Lệnh `UNKNOWN` | Chưa có kết quả cuối | Tra cứu cùng mã gốc, giữ trạng thái chờ | Không coi thất bại và không tạo payment mới bằng mã khác |

### 9.1. Nếu PAY-004 bị gửi lại

Giả sử PAY-004 đã nhận và phân bổ 5.000.000 đồng vào gốc kỳ 3. Ứng dụng không nhận được phản hồi nên gửi lại cùng payment ID `PAY-004` và cùng nội dung. Ngân hàng tra cứu giao dịch gốc, trả trạng thái đã xử lý và không tạo thêm bút toán. Gốc kỳ 3 còn thiếu vẫn là 8.285.120 đồng; dư nợ gốc vẫn là 68.285.120 đồng.

Nếu hệ thống coi retry là payment mới, gốc kỳ 3 có thể bị giảm sai thêm 5.000.000 đồng, làm dư nợ còn 63.285.120 đồng dù khách hàng chỉ chuyển một lần. Đây là ghi nhận trùng và phải được ngăn chặn bằng định danh idempotency cùng đối soát sổ tiền.

### 9.2. Nếu khách hàng thực sự gửi hai lệnh riêng

Giả sử khách hàng tạo thêm `PAY-005` với số tiền 5.000.000 đồng, có xác nhận riêng và tài khoản nguồn đủ tiền. Đây là lệnh độc lập. Nếu PAY-004 đã được xử lý và PAY-005 cũng được nhận, tổng tiền thu tăng thêm 5.000.000 đồng. Theo waterfall, PAY-005 tiếp tục trả gốc kỳ 3 còn thiếu; gốc kỳ 3 còn thiếu giảm từ 8.285.120 xuống 3.285.120 đồng; dư nợ gốc giảm từ 68.285.120 xuống 63.285.120 đồng.

Không gộp PAY-005 thành retry chỉ vì số tiền, tài khoản và khoản vay giống PAY-004. Cần căn cứ payment ID, idempotency key, xác nhận của khách hàng và dấu vết giao dịch nguồn.

### 9.3. Hai lệnh độc lập cùng lúc trên tài khoản nguồn

Nếu hai payment độc lập cùng được gửi từ một tài khoản, tổng số tiền phải được kiểm tra trên số dư khả dụng lũy kế. Không để cả hai cùng đọc một số dư cũ rồi cùng ghi Nợ vượt số dư. Nếu một lệnh được chấp nhận và lệnh còn lại không đủ tiền, kết quả phải phản ánh từng lệnh riêng; không đổi hai lệnh thành một giao dịch gộp.

## 10. Cách dựng lại khoản vay từ log đến sổ cái

Trình tự dựng lại phải đi theo ngày giá trị và trạng thái cuối của từng giao dịch. Không sắp xếp chỉ theo thời điểm người dùng bấm nút nếu giao dịch được quyết toán/ghi nhận ở một ngày khác theo quy tắc.

### 10.1. Bước 1: chốt mốc báo cáo

Ghi rõ ngày giờ chốt, múi giờ, ngày giá trị và quy tắc DPD. Trong tình huống này, mốc báo cáo là ngày 16/05/2025; bốn payment đã settled; kỳ 4 đến hạn 15/05. Lãi phát sinh sau ngày 15/05 không nằm trong tổng lãi đến hạn của bốn kỳ đang đối chiếu.

### 10.2. Bước 2: dựng nghĩa vụ theo hợp đồng

Tạo danh sách kỳ gốc và kỳ lãi theo đúng phiên bản lịch có hiệu lực. Với mỗi kỳ, xác định gốc dự kiến, lãi dự kiến theo dư nợ thực tế, ngày đến hạn và trạng thái ban đầu. Nếu có cơ cấu hoặc thay đổi lãi suất, phải dùng lịch/điều khoản có hiệu lực tại từng giai đoạn.

### 10.3. Bước 3: lọc giao dịch tài chính hợp lệ

Chỉ đưa vào phép dựng số các giao dịch đã nhận/settled theo bằng chứng. Tách riêng `PENDING`, `UNKNOWN`, `REJECTED`, `REVERSED`, `REFUNDED` và khoản chờ phân bổ. Nếu một giao dịch đã ghi Nợ tài khoản nhưng chưa cập nhật khoản vay, cần nối payment ID với clearing và sổ cái để xử lý đúng một lần.

### 10.4. Bước 4: chống trùng retry

Nhóm các bản ghi có cùng payment ID/idempotency key và cùng payload thành một giao dịch gốc. Nếu cùng khóa nhưng nội dung khác, mở ngoại lệ. Hai payment ID độc lập không được gộp chỉ vì cùng số tiền và cùng tài khoản.

### 10.5. Bước 5: áp dụng waterfall theo thứ tự

Sắp các nghĩa vụ theo ngày đến hạn và quy tắc ưu tiên giữa kỳ. Trong mỗi kỳ, phân bổ theo thứ tự thành phần đã được cấu hình/hợp đồng quy định. Lưu từng allocation line gồm payment ID, installment ID, component, amount, value date và trạng thái.

### 10.6. Bước 6: cập nhật dư nợ và lãi

Chỉ phần gốc được phân bổ mới làm giảm dư nợ gốc. Lãi được tính theo dư nợ thực tế và khoảng thời gian; khi khoản gốc được trả, áp dụng ngày giá trị để xác định thời điểm dư nợ mới có hiệu lực. Lãi chưa trả tiếp tục là khoản phải thu/quá hạn theo điều khoản, không tự cộng vào gốc.

### 10.7. Bước 7: tính số còn thiếu và DPD

Với mỗi kỳ và thành phần, tính `due - allocated - valid waiver/adjustment`. Phần còn thiếu giữ ngày đến hạn gốc để tính DPD. Nếu kỳ được cơ cấu hợp lệ, dùng lịch mới từ ngày hiệu lực và giữ lịch cũ để truy vết.

### 10.8. Bước 8: đối chiếu tiền và bút toán

Tổng tiền nhận phải bằng tổng phân bổ cộng tiền chờ phân bổ, sau khi xét hoàn/đảo hợp lệ. Dư nợ gốc phải bằng dư đầu kỳ cộng giải ngân trừ gốc đã thu và điều chỉnh hợp lệ. Lãi phải thu phải bằng lãi đầu kỳ cộng lãi phát sinh trừ lãi đã thu/điều chỉnh hợp lệ.

## 11. Bảng đối soát cuối ngày của tình huống

Tại ngày 16/05/2025, bảng tổng hợp nghĩa vụ đến hạn qua kỳ 4 như sau:

| Thành phần | Tổng đến hạn kỳ 1–4 | Đã phân bổ | Còn thiếu |
|---|---:|---:|---:|
| Gốc | 80.000.000 | 51.714.880 | 28.285.120 |
| Lãi | 4.017.971 | 3.285.120 | 732.851 |
| Phí | 0 | 0 | 0 |
| **Tổng** | **84.017.971** | **55.000.000** | **29.017.971** |

Phần gốc còn thiếu 28.285.120 đồng gồm 8.285.120 đồng gốc kỳ 3 quá hạn và 20.000.000 đồng gốc kỳ 4 vừa đến hạn/quá hạn theo ngày báo cáo. Phần lãi còn thiếu 732.851 đồng là lãi kỳ 4. Hai kỳ 5 và 6 chưa đến hạn, mỗi kỳ còn 20.000.000 đồng gốc dự kiến; không cộng vào nghĩa vụ đến hạn kỳ 1–4.

### 11.1. Đối chiếu tiền nhận

| Payment | Tiền nhận | Phân bổ gốc | Phân bổ lãi | Chờ phân bổ |
|---|---:|---:|---:|---:|
| PAY-001 | 10.000.000 | 8.800.000 | 1.200.000 | 0 |
| PAY-002 | 15.000.000 | 13.888.000 | 1.112.000 | 0 |
| PAY-003 | 25.000.000 | 24.026.880 | 973.120 | 0 |
| PAY-004 | 5.000.000 | 5.000.000 | 0 | 0 |
| **Tổng** | **55.000.000** | **51.714.880** | **3.285.120** | **0** |

### 11.2. Đối chiếu sổ khoản vay

| Chỉ tiêu | Số tiền |
|---|---:|
| Dư nợ gốc đầu sau giải ngân | 120.000.000 |
| Gốc đã thu | 51.714.880 |
| **Dư nợ gốc cuối ngày** | **68.285.120** |
| Lãi kỳ 1–4 đã phát sinh | 4.017.971 |
| Lãi đã thu | 3.285.120 |
| **Lãi kỳ 1–4 còn phải thu** | **732.851** |
| Tổng gốc/lãi đến hạn còn thiếu | 29.017.971 |

### 11.3. Những điều không được kết luận từ số tổng

- Không kết luận khách hàng đã trả 55 triệu vào gốc; chỉ 51.714.880 đồng đã được phân bổ vào gốc.
- Không kết luận kỳ 4 đã trả được 5 triệu; khoản PAY-004 đã dùng để trả gốc kỳ 3 cũ.
- Không kết luận toàn bộ khoản vay có DPD 1 ngày; gốc kỳ 3 còn thiếu có DPD 31 ngày theo giả định.
- Không kết luận kỳ 1 và kỳ 2 chưa từng quá hạn; chúng đã được thanh toán muộn và lịch sử phải được giữ.
- Không kết luận lãi kỳ 4 đã thu vì khách hàng có một khoản tiền vào ngày 15/05; allocation cho thấy khoản tiền được dùng hết vào gốc kỳ 3.
- Không kết luận giao dịch thất bại chỉ vì kênh báo timeout; phải kiểm tra trạng thái settlement và payment ID.

## 12. Ngoại lệ cần xử lý khi dựng lại diễn biến

| Ngoại lệ | Dấu hiệu | Cách xử lý |
|---|---|---|
| Payment đã ghi Nợ nhưng chưa có allocation | Tài khoản nguồn giảm, sổ khoản vay chưa giảm | Tra cứu payment ID/clearing, hoàn tất phân bổ từ khoản tiền gốc; không ghi Nợ lần hai |
| Payment đang UNKNOWN | Không có phản hồi cuối từ kênh/đối tác | Giữ trạng thái, tra cứu cùng mã, không tạo lệnh mới để thử lại |
| Retry tạo hai allocation | Cùng payment ID xuất hiện hai lần trong sổ phân bổ | Đối chiếu idempotency, xác định dòng trùng và điều chỉnh bằng bút toán tham chiếu |
| Hai lệnh độc lập bị gộp | Hai payment ID khác nhau nhưng chỉ một dòng thu | Khôi phục từng giao dịch và phân bổ theo chỉ thị riêng |
| Ngày giá trị khác ngày ghi sổ | Tiền được ghi sổ muộn hơn ngày giá trị | Dùng ngày giá trị theo quy tắc để tính lãi/DPD; lưu cả ngày hạch toán |
| Phân bổ sai kỳ | Tiền kỳ hiện tại được dùng cho kỳ mới trong khi kỳ cũ chưa xử lý theo waterfall | Tính lại allocation, dư nợ, số thiếu và DPD; ghi nhật ký điều chỉnh |
| Phân bổ sai thành phần | Tiền lãi bị ghi giảm gốc hoặc ngược lại | Đảo/điều chỉnh đúng tài khoản phải thu và sổ khoản vay |
| Lãi tính trên dư nợ lịch thay vì dư nợ thực tế | Không phản ánh các khoản gốc đã thu một phần | Tính lại lãi theo dư nợ và ngày giá trị từng đoạn |
| Tiền chờ phân bổ bị tính là đã trả | Tổng tiền nhận có nhưng kỳ nợ được đánh dấu paid | Đưa khoản tiền về trạng thái unapplied cho đến khi có căn cứ phân bổ |
| Khoản thu bị hoàn sau phân bổ | Có reversal/refund tham chiếu payment gốc | Đảo đúng allocation lines, khôi phục gốc/lãi còn thiếu và tính lại DPD |
| Miễn/giảm chưa được phê duyệt | Số còn thiếu bị giảm mà không có quyết định | Khôi phục nghĩa vụ hoặc xin xác minh; chỉ điều chỉnh khi có căn cứ |
| Cơ cấu đang chờ duyệt | Khách hàng đề nghị dời kỳ nhưng chưa có quyết định hiệu lực | Tiếp tục dùng lịch hiện hành; không tự dời ngày đến hạn |
| Lãi chưa trả bị nhập gốc tự động | Dư nợ gốc tăng mà không có bút toán/điều khoản vốn hóa | Tách lãi phải thu khỏi gốc; kiểm tra quyết định vốn hóa |
| DPD bị reset khi trả một phần | Có tiền thu nhưng kỳ vẫn còn thiếu | Tính lại DPD trên phần còn thiếu theo ngày đến hạn gốc |
| Tổng allocation vượt tiền nhận | Tổng dòng phân bổ lớn hơn settlement | Kiểm tra duplicate, đảo giao dịch và lỗi phân bổ; không sửa số dư tổng trực tiếp |

## 13. Tải cao, độ trễ và tính đúng số dư

Trong ngày cao điểm, nhiều payment có thể cùng đến một khoản vay; các payment có thể đến từ tài khoản nội bộ, chuyển khoản liên ngân hàng hoặc kênh thu hộ. Cùng một payment có thể bị gửi lại sau timeout; hai payment độc lập có thể có cùng số tiền. Ngân hàng cần xử lý nhanh nhưng vẫn bảo đảm một khoản tiền chỉ được ghi nhận và phân bổ đúng một lần.

### 13.1. Các mốc cần đo độ trễ

- Thời gian từ khi ngân hàng nhận payment đến khi xác minh tài khoản nguồn.
- Thời gian từ settlement đến khi cập nhật sổ khoản vay.
- Thời gian tính waterfall trên nhiều kỳ gốc/lãi đang còn thiếu.
- Thời gian cập nhật dư nợ gốc, lãi phải thu và DPD sau phân bổ.
- Thời gian tra cứu payment `UNKNOWN` và đối soát với clearing.
- Thời gian xử lý hoàn tiền/đảo và khôi phục allocation.
- Thời gian tạo bảng đối soát cuối ngày và danh sách ngoại lệ.

Chỉ tiêu p95/p99 cần được ngân hàng xác định theo kênh, số lượng khoản vay đến hạn và số dòng phân bổ. Cần tách mốc “đã nhận lệnh”, “đã nhận tiền”, “đã phân bổ” và “đã cập nhật số dư”. Phản hồi nhanh ở bước tiếp nhận không thay thế xác nhận tài chính cuối cùng.

### 13.2. Kiểm soát tính đúng khi nhiều payment đồng thời

- Một payment ID/idempotency key chỉ có một tác động ghi Nợ tài khoản.
- Mỗi payment có thể có nhiều allocation lines, nhưng tổng allocation không vượt tiền đã nhận.
- Hai payment ID độc lập phải được xử lý riêng, dù cùng số tiền và cùng khoản vay.
- Các payment đồng thời phải cập nhật số dư khả dụng tài khoản theo tổng lũy kế, không cùng dùng một số dư cũ.
- Waterfall phải đọc số nghĩa vụ còn thiếu mới nhất sau các payment đã được chấp nhận trước đó.
- Gốc chỉ giảm theo số tiền phân bổ vào gốc; lãi/phí được giảm theo dòng phân bổ tương ứng.
- Payment `UNKNOWN` phải được tra cứu theo mã gốc; không giải phóng khoản giữ hoặc tạo payment mới trước khi có kết quả.
- Khoản thu chưa phân bổ phải nằm trong tài khoản/trạng thái chờ và xuất hiện trong báo cáo ngoại lệ.
- Reversal/refund phải đảo đúng payment gốc và các dòng phân bổ liên quan.
- DPD được tính lại theo phần nghĩa vụ còn thiếu, không reset chỉ vì có tiền nhận.

### 13.3. Đối soát cuối ngày khi còn UNKNOWN

Nếu tài khoản nguồn đã bị ghi Nợ nhưng sổ khoản vay chưa có dòng thu, tra cứu payment ID, clearing reference, tài khoản thu và sổ cái. Nếu tiền đã đến, hoàn tất phân bổ từ giao dịch gốc. Nếu chưa có xác nhận cuối, giữ `UNKNOWN`, báo tuổi ngoại lệ và người phụ trách. Không gửi một payment mới bằng mã khác để thử lại; không coi khoản nợ đã thanh toán khi chưa xác minh được tiền.

## 14. Bài tập tự kiểm tra

Các câu hỏi dưới đây sử dụng cùng tình huống ở mục 3. Hãy tự tính trước khi xem đáp án đối chiếu.

1. Sau PAY-001, dư nợ gốc là bao nhiêu và kỳ 1 còn thiếu thành phần nào?
2. Trong PAY-002, bao nhiêu tiền được dùng để tất toán kỳ 1 và bao nhiêu tiền được phân bổ vào kỳ 2?
3. Lãi kỳ 3 phải tính trên dư nợ nào nếu PAY-002 đã được phân bổ đúng?
4. Sau PAY-003, kỳ nào đã được tất toán và gốc kỳ 3 còn thiếu bao nhiêu?
5. PAY-004 có làm giảm lãi kỳ 4 không? Vì sao?
6. Tại ngày 16/05/2025, dư nợ gốc cuối ngày là bao nhiêu?
7. Tại ngày 16/05/2025, tổng gốc và lãi đến hạn còn thiếu là bao nhiêu?
8. Nếu PAY-004 bị retry cùng payment ID sau timeout, dư nợ có được giảm thêm 5 triệu không?
9. Nếu khách hàng tạo PAY-005 độc lập 5 triệu và tiền đã settled, khoản tiền đó được phân bổ thế nào?
10. Nếu PAY-004 đang `UNKNOWN`, có được đánh dấu gốc kỳ 3 đã giảm 5 triệu không?

### 14.1. Đáp án đối chiếu

| Câu | Kết quả |
|---:|---|
| 1 | Dư nợ gốc 111.200.000 đồng; lãi kỳ 1 đã trả đủ, gốc kỳ 1 còn thiếu 11.200.000 đồng |
| 2 | 11.200.000 đồng tất toán gốc kỳ 1; 1.112.000 đồng trả lãi kỳ 2; 2.688.000 đồng trả gốc kỳ 2 |
| 3 | 97.312.000 đồng × 1% = 973.120 đồng |
| 4 | Kỳ 2 được tất toán gốc; kỳ 3 còn thiếu 13.285.120 đồng gốc sau PAY-003 |
| 5 | Không; PAY-004 được phân bổ hết vào gốc kỳ 3 cũ theo waterfall |
| 6 | 68.285.120 đồng |
| 7 | 29.017.971 đồng gồm 28.285.120 đồng gốc và 732.851 đồng lãi |
| 8 | Không; retry cùng ID trả trạng thái lệnh gốc và không tạo thêm tác động tài chính |
| 9 | PAY-005 là lệnh độc lập; theo waterfall, trả tiếp gốc kỳ 3 còn thiếu 5.000.000 đồng nếu không có nghĩa vụ cũ hơn |
| 10 | Không; phải chờ xác nhận settlement và phân bổ hợp lệ hoặc xử lý kết quả cuối |

## 15. Tiêu chí nghiệm thu nghiệp vụ

| Mã | Điều kiện và thao tác | Kết quả mong đợi |
|---|---|---|
| AC-01 | Giải ngân 120 triệu, lịch 6 kỳ gốc 20 triệu, lãi 1%/kỳ | Tạo đúng 6 kỳ gốc và lãi theo ngày đến hạn; dư nợ ban đầu 120 triệu |
| AC-02 | Kỳ 1 dư nợ đầu kỳ 120 triệu, lãi 1% | Lãi kỳ 1 là 1,2 triệu; tổng nghĩa vụ 21,2 triệu |
| AC-03 | PAY-001 nhận 10 triệu, waterfall lãi trước gốc | Phân bổ 1,2 triệu lãi và 8,8 triệu gốc; gốc kỳ 1 còn thiếu 11,2 triệu |
| AC-04 | Sau PAY-001 dựng dư nợ gốc | Dư nợ còn 111,2 triệu, không phải 110 triệu |
| AC-05 | Kỳ 2 tính lãi sau khi PAY-001 đã giảm gốc | Lãi kỳ 2 là 1,112 triệu trên dư nợ 111,2 triệu |
| AC-06 | PAY-002 nhận 15 triệu, kỳ 1 còn thiếu 11,2 triệu gốc | Ưu tiên 11,2 triệu vào gốc kỳ 1 trước kỳ 2 |
| AC-07 | Phần còn lại PAY-002 sau khi tất toán kỳ 1 | Phân bổ 1,112 triệu lãi kỳ 2 và 2,688 triệu gốc kỳ 2 |
| AC-08 | Sau PAY-002 dựng dư nợ gốc | Dư nợ còn 97,312 triệu; gốc kỳ 2 còn thiếu 17,312 triệu |
| AC-09 | Tính lãi kỳ 3 sau PAY-002 | Lãi kỳ 3 là 973.120 đồng trên dư nợ 97,312 triệu |
| AC-10 | PAY-003 nhận 25 triệu, kỳ 2 còn thiếu 17,312 triệu gốc | Phân bổ 17,312 triệu vào gốc kỳ 2 trước |
| AC-11 | Phần còn lại PAY-003 | Phân bổ 973.120 đồng lãi kỳ 3 và 6.714.880 đồng gốc kỳ 3 |
| AC-12 | Sau PAY-003 dựng dư nợ gốc | Dư nợ còn 73.285.120 đồng; gốc kỳ 3 còn thiếu 13.285.120 đồng |
| AC-13 | Tính lãi kỳ 4 | Lãi là 732.851,2 đồng, làm tròn 732.851 đồng theo giả định |
| AC-14 | PAY-004 nhận 5 triệu khi gốc kỳ 3 còn thiếu 13.285.120 đồng | Phân bổ hết 5 triệu vào gốc kỳ 3; không giảm lãi/gốc kỳ 4 |
| AC-15 | Sau PAY-004 dựng dư nợ gốc | Dư nợ còn 68.285.120 đồng; gốc kỳ 3 còn thiếu 8.285.120 đồng |
| AC-16 | Tổng bốn payment | Tiền nhận và tổng allocation đều bằng 55 triệu đồng |
| AC-17 | Tổng gốc đã thu | Bằng 51.714.880 đồng; tổng lãi đã thu bằng 3.285.120 đồng |
| AC-18 | Đối chiếu dư nợ cuối ngày | 120 triệu gốc ban đầu trừ 51.714.880 đồng gốc đã thu bằng 68.285.120 đồng |
| AC-19 | Đối chiếu nghĩa vụ đến hạn kỳ 1–4 | Gốc 80 triệu; lãi 4.017.971 đồng; tổng 84.017.971 đồng |
| AC-20 | Đối chiếu số còn thiếu kỳ 1–4 | Gốc 28.285.120 đồng và lãi 732.851 đồng; tổng 29.017.971 đồng |
| AC-21 | Báo cáo tại 16/05/2025, kỳ 3 còn thiếu gốc | Giữ ngày đến hạn 15/04 và DPD 31 theo quy tắc giả định |
| AC-22 | Báo cáo tại 16/05/2025, kỳ 4 chưa trả | Gốc và lãi kỳ 4 có DPD 1 theo quy tắc giả định |
| AC-23 | Kỳ 1/2 đã được trả muộn nhưng tất toán | Số dư hiện tại bằng 0; vẫn giữ lịch sử ngày đến hạn, ngày trả và DPD tại thời điểm tất toán |
| AC-24 | PAY-004 được gửi lại cùng payment ID/payload | Trả trạng thái giao dịch gốc; không tạo thêm 5 triệu allocation hoặc bút toán |
| AC-25 | PAY-005 là lệnh độc lập 5 triệu có xác nhận riêng | Xử lý như khoản thu thứ hai; giảm tiếp gốc kỳ 3 nếu không có nghĩa vụ cũ hơn |
| AC-26 | Cùng payment ID nhưng thay số tiền | Báo xung đột; không ghi đè giao dịch gốc hoặc tự tạo payment mới |
| AC-27 | Payment đã ghi Nợ nhưng loan ledger chưa cập nhật | Đối soát và hoàn tất allocation từ payment gốc; không ghi Nợ tài khoản lần hai |
| AC-28 | Payment `UNKNOWN` | Không coi là thất bại, không giảm dư nợ và không retry bằng ID mới trước khi tra cứu |
| AC-29 | Tiền đã nhận nhưng chưa xác định khoản vay | Ghi nhận unapplied/suspense; không giảm gốc/lãi cho đến khi phân bổ hợp lệ |
| AC-30 | Payment bị hoàn sau khi phân bổ | Đảo đúng các allocation lines, khôi phục nghĩa vụ và dư nợ theo tham chiếu gốc |
| AC-31 | Tổng allocation lines lớn hơn tiền received | Phát hiện sai lệch, kiểm tra retry/duplicate và không đóng đối soát |
| AC-32 | Khoản thu chỉ đủ lãi nhưng không đủ gốc | Kỳ lãi paid nếu đủ; gốc vẫn còn thiếu; dư nợ chỉ giảm theo phần gốc thực phân bổ |
| AC-33 | Khoản thu được phân bổ vào kỳ cũ | Cập nhật kỳ cũ; không đánh dấu kỳ hiện tại paid nếu chưa có allocation vào kỳ đó |
| AC-34 | Waterfall cấu hình khác giả định bài tập | Áp dụng waterfall thực tế; lưu phiên bản và giải thích kết quả khác với ví dụ |
| AC-35 | Lãi chưa thu được đề nghị cộng vào gốc | Chỉ vốn hóa khi có căn cứ, quyết định và bút toán hợp lệ |
| AC-36 | Khách hàng xin cơ cấu nhưng chưa được duyệt | Tiếp tục dùng lịch đang hiệu lực; không tự dời ngày đến hạn |
| AC-37 | Hai payment độc lập cùng lúc trên một tài khoản nguồn | Kiểm tra số dư khả dụng lũy kế; không cho tổng ghi Nợ vượt số dư/hạn mức |
| AC-38 | Tải cao có nhiều retry của cùng payment | Một payment ID chỉ có một tác động tài chính; kết quả retry nhất quán |
| AC-39 | Tải cao có nhiều payment độc lập cho cùng khoản vay | Phân bổ tuần tự theo waterfall và số nghĩa vụ còn thiếu mới nhất; không dùng số liệu cũ |
| AC-40 | Đối soát cuối ngày có payment UNKNOWN | Báo mã gốc, số tiền, trạng thái, tuổi ngoại lệ và người phụ trách; không tự kết luận thất bại |
| AC-41 | Đối chiếu tài khoản nguồn, clearing, sổ khoản vay và sổ cái | Số tiền nhận, allocation, khoản chờ và bút toán khớp theo payment ID |
| AC-42 | Đóng kỳ đối soát khoản vay trả thiếu nhiều kỳ | Dư nợ gốc, lãi phải thu, số thiếu từng kỳ và DPD khớp lịch sử giao dịch, hợp đồng và sổ cái |

### Checklist dữ liệu đầu ra sau khi dựng lại

- Mốc báo cáo, múi giờ, ngày giá trị và quy tắc DPD.
- Phiên bản hợp đồng và lịch trả nợ có hiệu lực.
- Bảng nghĩa vụ theo từng kỳ: gốc, lãi, phí, ngày đến hạn và số còn thiếu.
- Bảng payment: payment ID, số tiền nhận, ngày giá trị, trạng thái và tài khoản nguồn.
- Bảng allocation: payment ID, installment ID, thành phần, số tiền và thứ tự phân bổ.
- Dư nợ gốc đầu/cuối mỗi mốc và tổng gốc đã thu.
- Lãi phát sinh, lãi đến hạn, lãi đã thu và lãi còn phải thu.
- DPD theo từng kỳ/thành phần và lịch sử tất toán các khoản quá hạn cũ.
- Bút toán Nợ/Có, clearing reference, tài khoản chờ và bút toán đảo/hoàn.
- Danh sách retry, giao dịch `UNKNOWN`, payment bị trùng hoặc có payload xung đột.
- Danh sách ngoại lệ, số tiền ảnh hưởng, tuổi ngoại lệ và người phụ trách.

Khi hoàn tất, kết quả dựng lại phải giải thích được từng đồng tiền đã đi vào nghĩa vụ nào, dư nợ gốc giảm bao nhiêu, lãi nào còn thiếu và kỳ nào vẫn quá hạn. Tổng tiền nhận phải khớp tổng phân bổ cộng tiền chờ; tổng gốc đã phân bổ phải khớp biến động dư nợ; DPD phải bám ngày đến hạn của phần còn thiếu. Retry cùng payment ID chỉ được tính một lần, còn hai payment độc lập phải được ghi nhận và phân bổ riêng theo waterfall có hiệu lực.
