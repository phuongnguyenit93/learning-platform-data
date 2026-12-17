# Thực hành lập và đối chiếu lịch trả nợ từ các lần giải ngân

Khi một khoản cấp tín dụng được giải ngân thành nhiều đợt, lịch trả nợ phải phản ánh đúng ngày và số tiền của từng lần giải ngân. Mỗi đợt có thể bắt đầu tính lãi ở ngày khác nhau, có số dư gốc khác nhau và có thể có lịch trả gốc riêng. Lịch tổng hợp của khoản vay phải cộng đúng các nghĩa vụ đến hạn của từng đợt, không được tính lãi cho phần vốn khách hàng chưa nhận và không được giảm gốc chỉ vì khách hàng đã gửi lệnh thanh toán.

Ngân hàng cần quản lý đồng thời ba góc nhìn:

- **Lịch theo từng lần giải ngân:** ngày giải ngân, số tiền gốc, lãi suất, ngày bắt đầu tính lãi, kỳ hạn và lịch trả riêng của tranche.
- **Lịch tổng hợp khoản vay:** tổng gốc, tổng lãi và tổng tiền đến hạn của tất cả tranche tại từng ngày trả nợ.
- **Sổ thực tế:** tiền đã nhận, ngày giá trị, số được phân bổ vào gốc/lãi/phí, dư nợ sau hạch toán và các khoản còn thiếu.

Lịch dự kiến là căn cứ thông báo nghĩa vụ; sổ thực tế là căn cứ xác định khách hàng đã thanh toán bao nhiêu. Hai dữ liệu phải đối chiếu được theo mã khoản vay, mã lần giải ngân, kỳ trả nợ và giao dịch thu tiền. Một khoản thanh toán bị gửi lại không tạo ra lần trả thứ hai; hai khoản thanh toán độc lập cùng phát sinh trên một khoản vay phải được ghi nhận riêng nếu có hai dòng tiền và hai tham chiếu hợp lệ.

Các con số và điều khoản trong bài là giả định học tập. Cách tính ngày, thứ tự phân bổ, quy tắc ngày nghỉ, lãi suất và phí phải theo hợp đồng tín dụng, phụ lục giải ngân và chính sách áp dụng của ngân hàng.

## 1. Vì sao phải lập lịch theo từng lần giải ngân?

### 1.1. Một hạn mức có thể có nhiều lần rút vốn

Khách hàng được duyệt hạn mức 2 tỷ đồng nhưng không nhận toàn bộ cùng một ngày. Ngân hàng giải ngân 1,2 tỷ vào tháng 1 và 600 triệu vào tháng 3. Tổng vốn đã giải ngân là 1,8 tỷ, còn 200 triệu chưa rút.

Nếu hệ thống tính lãi từ ngày giải ngân đầu tiên trên toàn bộ hạn mức 2 tỷ, khách hàng sẽ bị tính lãi trên 800 triệu chưa nhận. Nếu hệ thống chỉ có một ngày giải ngân cuối cùng, lịch có thể bỏ sót phần lãi đã phát sinh trên tranche đầu tiên. Vì vậy, mỗi lần giải ngân cần có ngày giá trị và số dư chịu lãi riêng.

### 1.2. Các thành phần cần theo dõi

| Thành phần | Ý nghĩa nghiệp vụ |
|---|---|
| Hạn mức được duyệt | Trần cấp tín dụng được phê duyệt; không phải dư nợ. |
| Số tiền giải ngân lũy kế | Tổng số tiền đã giải ngân hợp lệ đến thời điểm chốt. |
| Dư nợ gốc | Gốc đã giải ngân còn phải trả sau các khoản thu gốc hợp lệ. |
| Phần chưa giải ngân | Phần cam kết còn có thể rút nếu còn thời hạn và đủ điều kiện. |
| Lãi phát sinh | Lãi tính theo dư nợ chịu lãi, lãi suất và số ngày. |
| Lãi đến hạn | Phần lãi đã đến ngày thanh toán theo lịch. |
| Gốc đến hạn | Phần gốc phải trả tại kỳ theo lịch đã được phê duyệt. |
| Khoản đã thu | Tiền thực nhận và được phân bổ vào từng cấu phần nghĩa vụ. |
| Khoản quá hạn | Phần gốc/lãi đến hạn nhưng chưa được thanh toán đầy đủ theo quy tắc áp dụng. |

Không dùng hạn mức được duyệt làm số dư tính lãi. Lãi thông thường được tính trên dư nợ gốc thực tế chịu lãi theo hợp đồng, không phải trên phần hạn mức chưa giải ngân.

### 1.3. Một lịch chung hay nhiều lịch thành phần?

Nếu các lần giải ngân có cùng lãi suất, cùng kỳ hạn, cùng ngày trả và cùng cách phân bổ gốc, ngân hàng có thể trình bày một lịch tổng hợp nhưng vẫn phải giữ dữ liệu thành phần để truy nguyên lãi từng tranche.

Nếu các tranche có ngày đáo hạn, lãi suất, đồng tiền hoặc phương thức trả nợ khác nhau, cần giữ lịch thành phần riêng. Lịch tổng hợp chỉ là góc nhìn cộng gộp, không được làm mất điều khoản của từng tranche.

## 2. Dữ liệu đầu vào để lập lịch

### 2.1. Thông tin khoản cấp tín dụng

Trước khi tính lịch, cần xác định:

- Mã khách hàng, mã hợp đồng tín dụng và mã khoản vay.
- Hạn mức được duyệt, đồng tiền và mục đích vay.
- Ngày hiệu lực hợp đồng, thời hạn rút vốn và ngày đáo hạn cuối cùng.
- Thời gian ân hạn gốc và ân hạn lãi nếu có.
- Phương thức trả gốc: gốc đều, niên kim, trả cuối kỳ hoặc lịch riêng.
- Phương thức trả lãi và kỳ trả lãi.
- Lãi suất cố định hay thả nổi; ngày điều chỉnh và biên độ.
- Cơ sở tính ngày: Actual/365, Actual/360, 30/360 hoặc quy ước khác.
- Quy tắc ngày nghỉ, ngày làm việc và ngày giá trị.
- Phí, thuế và các khoản thu khác theo hợp đồng.

### 2.2. Thông tin của từng lần giải ngân

Mỗi lần giải ngân phải có tối thiểu:

| Trường | Mục đích |
|---|---|
| Drawdown ID | Nhận diện duy nhất lần giải ngân. |
| Ngày phê duyệt | Ngày khoản rút được cấp thẩm quyền chấp thuận. |
| Ngày giá trị giải ngân | Mốc bắt đầu tính lãi theo hợp đồng. |
| Số tiền giải ngân | Số tiền thực tế được chuyển cho khách hàng/người thụ hưởng. |
| Đồng tiền | Cơ sở tính gốc và lãi. |
| Lãi suất áp dụng | Lãi suất có hiệu lực cho tranche. |
| Ngày bắt đầu tính lãi | Có thể trùng ngày giá trị giải ngân theo hợp đồng. |
| Ngày đáo hạn | Ngày phải hoàn trả hết gốc của tranche hoặc khoản vay. |
| Lịch trả gốc | Số tiền và ngày đến hạn của từng kỳ. |
| Lịch trả lãi | Ngày và kỳ lãi phải thanh toán. |
| Trạng thái | Đã phê duyệt, đã giải ngân, hủy, chờ thanh toán hoặc đã tất toán. |

Lệnh giải ngân đã được phê duyệt nhưng chưa thực hiện không được cộng vào dư nợ chịu lãi. Nếu ngân hàng đã chuyển tiền một phần, chỉ số tiền thực giải ngân và ngày giá trị tương ứng được tính vào dư nợ.

### 2.3. Ngày giá trị và ngày hạch toán

Ngày khách hàng nhìn thấy giao dịch, ngày ngân hàng ghi sổ và ngày giá trị có thể khác nhau. Lãi phải dùng ngày giá trị theo hợp đồng và quy tắc nghiệp vụ. Nếu giao dịch được hạch toán muộn nhưng có ngày giá trị trước đó, phải tính lại phần lãi bị ảnh hưởng và lưu dấu vết điều chỉnh.

Không tự chọn ngày tạo lệnh làm ngày giải ngân nếu tiền chỉ được chuyển đi vào ngày sau. Tương tự, không coi lệnh trả nợ đang chờ là đã làm giảm dư nợ.

## 3. Các phương thức trả gốc và cách áp dụng cho nhiều tranche

### 3.1. Gốc đều

Với gốc đều, số gốc trả mỗi kỳ được chia tương đối bằng nhau trong số kỳ còn lại:

\[
PrincipalInstallment = \frac{OriginalPrincipal}{NumberOfInstallments}
\]

Lãi mỗi kỳ tính trên dư nợ gốc thực tế trong kỳ. Khi gốc giảm, lãi kỳ sau giảm nếu lãi suất và số ngày không đổi.

Nếu từng tranche có số tiền hoặc ngày bắt đầu khác nhau, tính gốc đều cho từng tranche theo số kỳ của tranche đó. Không lấy tổng gốc chia đều nếu hợp đồng quy định mỗi lần giải ngân có lịch riêng.

### 3.2. Trả góp theo niên kim

Với khoản vay có kỳ trả đều tổng tiền gốc và lãi, số tiền thanh toán định kỳ có thể tính theo công thức niên kim trong điều kiện lãi suất và kỳ trả cố định:

\[
Payment = Principal \times \frac{r(1+r)^n}{(1+r)^n-1}
\]

Trong đó r là lãi suất mỗi kỳ và n là số kỳ. Mỗi kỳ, lãi được tính trên dư nợ đầu kỳ; phần còn lại của khoản thanh toán được phân bổ vào gốc.

Nếu giải ngân nhiều lần vào các ngày khác nhau, không tự áp một khoản thanh toán niên kim duy nhất cho toàn bộ dư nợ nếu hợp đồng không quy định cách gộp. Có thể cần tính lại niên kim khi có tranche mới, hoặc lập lịch riêng cho từng tranche rồi tổng hợp theo ngày đến hạn.

### 3.3. Trả gốc cuối kỳ

Với phương thức bullet, khách hàng trả lãi theo kỳ và trả toàn bộ gốc vào ngày đáo hạn. Mỗi tranche có thể có ngày đáo hạn riêng. Nếu các tranche cùng đáo hạn, tổng gốc đến hạn là tổng gốc còn lại của tất cả tranche.

### 3.4. Lịch trả gốc không đều

Một số khoản vay trả theo mùa vụ hoặc dòng tiền dự án. Gốc có thể nhỏ trong các kỳ đầu và lớn vào kỳ thu hoạch/hoàn thành dự án. Lịch phải lưu số tiền gốc cụ thể từng kỳ và bảo đảm tổng gốc phải trả bằng số gốc đã giải ngân, sau khi trừ các khoản trả trước/điều chỉnh hợp lệ.

### 3.5. Ân hạn gốc không phải miễn lãi

Trong thời gian ân hạn gốc, khách hàng có thể chưa phải trả gốc nhưng lãi vẫn phát sinh theo hợp đồng. Nếu được ân hạn cả gốc và lãi, cần xác định lãi có được hoãn thanh toán, vốn hóa hay tiếp tục theo dõi riêng. Không tự cộng lãi vào gốc chỉ vì lịch chưa yêu cầu thu.

## 4. Cách tính lãi theo từng khoảng dư nợ

### 4.1. Công thức cơ bản

Với lãi đơn:

\[
Interest = Principal \times AnnualRate \times \frac{Days}{DayBasis}
\]

Nếu hợp đồng dùng 30/360 và lãi suất năm 12%, lãi cho một tháng quy ước 30 ngày bằng 1% dư nợ gốc:

\[
MonthlyInterest = Principal \times 12\% \times \frac{30}{360}
= Principal \times 1\%
\]

### 4.2. Khi có nhiều lần giải ngân

Tại một kỳ tính lãi, mỗi tranche có số ngày chịu lãi riêng:

\[
TotalInterest = \sum_{i=1}^{n} Principal_i \times Rate_i \times \frac{Days_i}{Basis_i}
\]

Ví dụ tranche A được giải ngân từ đầu tháng 1; tranche B chỉ được giải ngân đầu tháng 3. Trong kỳ tháng 2, chỉ tranche A phát sinh lãi. Từ kỳ tháng 3 trở đi, cả A và B cùng phát sinh lãi trên số dư thực tế của từng tranche.

### 4.3. Khi có trả gốc giữa kỳ

Nếu khách hàng trả gốc vào ngày giữa kỳ, chia kỳ thành hai đoạn:

- Đoạn trước ngày giá trị thu gốc: tính trên dư nợ trước khi thu.
- Đoạn từ ngày giá trị thu gốc: tính trên dư nợ sau khi thu.

Không dùng dư nợ cuối kỳ cho toàn bộ kỳ nếu số dư đã thay đổi giữa kỳ.

### 4.4. Khi lãi suất thay đổi

Nếu lãi suất thay đổi trong kỳ, chia kỳ theo ngày hiệu lực:

\[
Interest = P \times r_1 \times \frac{d_1}{B}
 + P \times r_2 \times \frac{d_2}{B}
\]

Nếu dư nợ cũng thay đổi, tách cả theo mốc thay đổi gốc và lãi suất. Bảng tính phải lưu phiên bản lãi suất, ngày hiệu lực, nguồn phê duyệt và thông báo đã gửi khách hàng theo quy trình.

### 4.5. Quy tắc làm tròn

Lãi có thể được tính đến đơn vị đồng, làm tròn theo từng ngày, từng tranche hoặc từng kỳ tùy chính sách. Cách làm tròn phải nhất quán giữa lịch dự kiến, sổ khoản vay và sổ cái. Nếu hệ thống làm tròn từng tranche trước khi cộng, tổng có thể lệch nhỏ so với việc cộng số chưa làm tròn rồi mới làm tròn; phải quy định một cách duy nhất.

## 5. Tình huống thực hành: hai lần giải ngân, một lịch trả tổng hợp

### 5.1. Điều khoản giả định

Công ty An Bình được cấp khoản vay phục vụ vốn lưu động, giải ngân thành hai lần:

| Thuộc tính | Giá trị |
|---|---|
| Mã khoản vay | LN-2027-018 |
| Hạn mức được duyệt | 2.000.000.000 VND |
| Ngày trả nợ định kỳ | Ngày 01 hàng tháng |
| Lãi suất | 12%/năm, cố định trong ví dụ |
| Cơ sở tính lãi | 30/360 |
| Ân hạn gốc | Đến ngày 01/04/2027 |
| Trả lãi | Hàng tháng |
| Trả gốc | Gốc đều theo từng tranche trong 4 kỳ từ 01/04 đến 01/07/2027 |
| Ngày đáo hạn cuối | 01/07/2027 |
| Ngày nghỉ | Giả định tất cả ngày trả là ngày làm việc |

### 5.2. Các lần giải ngân

| Tranche | Ngày giá trị giải ngân | Số tiền | Ngày bắt đầu tính lãi |
|---|---|---:|---|
| A | 01/01/2027 | 1.200.000.000 | 01/01/2027 |
| B | 01/03/2027 | 600.000.000 | 01/03/2027 |
| **Tổng** | | **1.800.000.000** | |

Phần hạn mức chưa giải ngân là 200 triệu đồng. Phần này không tính lãi và không được đưa vào lịch trả gốc của khoản vay nếu chưa có giải ngân hợp lệ.

### 5.3. Lịch trả gốc theo từng tranche

Tranche A có gốc 1,2 tỷ và trả đều trong 4 kỳ:

\[
Principal_A = 1.200.000.000 / 4 = 300.000.000\ VND
\]

Tranche B có gốc 600 triệu và trả đều trong 4 kỳ:

\[
Principal_B = 600.000.000 / 4 = 150.000.000\ VND
\]

Tổng gốc trả mỗi kỳ từ 01/04 đến 01/07:

\[
PrincipalTotal = 300.000.000 + 150.000.000
= 450.000.000\ VND
\]

### 5.4. Lãi từng kỳ

Vì lãi suất 12%/năm và cơ sở 30/360, lãi một tháng bằng 1% dư nợ gốc đầu kỳ.

| Ngày đến hạn | Tranche A: dư nợ đầu kỳ | Lãi A | Tranche B: dư nợ đầu kỳ | Lãi B | Tổng lãi |
|---|---:|---:|---:|---:|---:|
| 01/02/2027 | 1.200.000.000 | 12.000.000 | 0 | 0 | 12.000.000 |
| 01/03/2027 | 1.200.000.000 | 12.000.000 | 0 | 0 | 12.000.000 |
| 01/04/2027 | 1.200.000.000 | 12.000.000 | 600.000.000 | 6.000.000 | 18.000.000 |
| 01/05/2027 | 900.000.000 | 9.000.000 | 450.000.000 | 4.500.000 | 13.500.000 |
| 01/06/2027 | 600.000.000 | 6.000.000 | 300.000.000 | 3.000.000 | 9.000.000 |
| 01/07/2027 | 300.000.000 | 3.000.000 | 150.000.000 | 1.500.000 | 4.500.000 |
| **Tổng** | | **54.000.000** | | **15.000.000** | **69.000.000** |

Tại ngày 01/03, tranche B được giải ngân sau khi chốt lãi kỳ 01/02–01/03 của tranche A. Vì vậy B không phát sinh lãi cho kỳ đã kết thúc ngày 01/03; lãi B bắt đầu tính cho kỳ 01/03–01/04.

### 5.5. Lịch tổng hợp phải thu

| Ngày đến hạn | Gốc tranche A | Gốc tranche B | Tổng gốc | Tổng lãi | Tổng tiền đến hạn | Dư nợ gốc sau trả |
|---|---:|---:|---:|---:|---:|---:|
| 01/02/2027 | 0 | 0 | 0 | 12.000.000 | 12.000.000 | 1.200.000.000 |
| 01/03/2027 | 0 | 0 | 0 | 12.000.000 | 12.000.000 | 1.800.000.000 sau giải ngân B |
| 01/04/2027 | 300.000.000 | 150.000.000 | 450.000.000 | 18.000.000 | 468.000.000 | 1.350.000.000 |
| 01/05/2027 | 300.000.000 | 150.000.000 | 450.000.000 | 13.500.000 | 463.500.000 | 900.000.000 |
| 01/06/2027 | 300.000.000 | 150.000.000 | 450.000.000 | 9.000.000 | 459.000.000 | 450.000.000 |
| 01/07/2027 | 300.000.000 | 150.000.000 | 450.000.000 | 4.500.000 | 454.500.000 | 0 |
| **Tổng** | **1.200.000.000** | **600.000.000** | **1.800.000.000** | **69.000.000** | **1.869.000.000** | |

Ở ngày 01/03, dư nợ sau trả lãi là 1,2 tỷ trước khi giải ngân tranche B; sau khi giải ngân B, dư nợ tăng lên 1,8 tỷ. Bảng tổng hợp hiển thị số dư sau tất cả sự kiện trong ngày. Nếu hệ thống dùng thứ tự xử lý khác, cần thể hiện rõ mốc trước/sau giải ngân và ngày giá trị.

### 5.6. Tự kiểm tra tổng số

- Tổng gốc đã giải ngân: 1,2 tỷ + 600 triệu = 1,8 tỷ.
- Tổng gốc theo lịch: 4 kỳ × 450 triệu = 1,8 tỷ.
- Tổng lãi tranche A: 54 triệu.
- Tổng lãi tranche B: 15 triệu.
- Tổng lãi cả khoản vay: 69 triệu.
- Tổng tiền theo lịch: 1,8 tỷ gốc + 69 triệu lãi = 1,869 tỷ.
- Dư nợ gốc sau kỳ 01/07: 0 nếu khách hàng trả đủ gốc theo lịch.

## 6. Đọc và đối chiếu lịch khi có nhiều lần giải ngân

### 6.1. Đối chiếu lịch thành phần với lịch tổng hợp

Tại mỗi ngày đến hạn:

\[
TotalPrincipalDue = \sum PrincipalDue_i
\]

\[
TotalInterestDue = \sum InterestDue_i
\]

\[
TotalAmountDue = TotalPrincipalDue + TotalInterestDue + FeesDue
\]

Tổng hợp không được làm tròn hoặc cộng trùng cùng một khoản lãi đã xuất hiện ở lịch thành phần. Mỗi dòng tổng hợp phải truy ngược được đến các tranche tạo nên số tiền đó.

### 6.2. Đối chiếu dư nợ

Với từng tranche:

\[
ClosingPrincipal = OpeningPrincipal + Disbursement - PrincipalCollected
\]

Với toàn khoản vay:

\[
ClosingLoanPrincipal = \sum ClosingPrincipal_i
\]

Chỉ tiền đã được phân bổ vào gốc mới làm giảm dư nợ. Khoản thanh toán đang chờ clearing, chưa xác định khoản vay hoặc mới được gửi lệnh không được trừ khỏi gốc.

### 6.3. Đối chiếu lãi

Lãi kỳ phải giải thích được từ dư nợ chịu lãi, lãi suất, số ngày và cơ sở tính ngày của từng tranche. Nếu tổng lãi trên lịch khác tổng lãi trên sổ:

- Kiểm tra ngày giá trị giải ngân và thu gốc.
- Kiểm tra mốc bắt đầu/kết thúc kỳ tính.
- Kiểm tra lãi suất và ngày hiệu lực thay đổi.
- Kiểm tra số ngày theo quy ước hợp đồng.
- Kiểm tra khoản lãi đã thu, đã miễn giảm hoặc đã điều chỉnh.
- Kiểm tra quy tắc làm tròn từng tranche và toàn khoản.

Không sửa lịch bằng cách ghi đè số lãi tổng nếu chưa tìm được tranche và kỳ tạo ra chênh lệch.

### 6.4. Ngày nghỉ và ngày thanh toán

Hợp đồng có thể quy định ngày đến hạn được chuyển sang ngày làm việc trước hoặc sau. Cần xác định:

- Ngày đến hạn theo hợp đồng.
- Ngày thanh toán thực tế sau khi áp dụng lịch nghỉ.
- Ngày giá trị dùng tính lãi trong khoảng tiếp theo.
- Việc chuyển ngày có làm thay đổi số ngày tính lãi hay chỉ thay đổi thời điểm thanh toán.

Không mặc định mọi ngân hàng đều chuyển ngày nghỉ sang ngày làm việc kế tiếp. Cách chuyển và ảnh hưởng lãi phải theo điều khoản.

## 7. Cập nhật lịch khi có biến động sau giải ngân

### 7.1. Giải ngân thêm

Khi có tranche mới:

1. Xác nhận khoản rút đã được phê duyệt và giải ngân thực tế.
2. Ghi mã tranche, số tiền, ngày giá trị, lãi suất và kỳ hạn.
3. Tính lãi từ ngày hiệu lực của tranche.
4. Xác định tranche dùng lịch riêng hay nhập vào lịch tổng hợp.
5. Cập nhật tổng gốc và các kỳ trả còn lại theo hợp đồng.
6. Gửi thông báo lịch mới theo quy trình nếu nghĩa vụ khách hàng thay đổi.

Không tự tăng số tiền phải trả của các kỳ cũ đã đến hạn do có một tranche mới sau đó, trừ khi hợp đồng và quyết định điều chỉnh quy định rõ.

### 7.2. Trả gốc trước hạn

Khi khách hàng trả trước hạn một phần gốc:

- Xác nhận tiền thực nhận và ngày giá trị.
- Phân bổ phần trả trước vào đúng tranche.
- Tính lại lãi từ ngày giá trị trên dư nợ mới.
- Xác định phương án giảm kỳ hạn hay giảm số tiền trả mỗi kỳ theo thỏa thuận/phê duyệt.
- Tính phí trả nợ trước hạn nếu có căn cứ.
- Lưu lịch cũ, lịch mới, lý do và người phê duyệt.

Không tự động giảm gốc ở tất cả tranche theo tỷ lệ nếu hợp đồng yêu cầu khoản trả trước phải gắn với một tranche cụ thể.

### 7.3. Trả thiếu

Nếu khách hàng trả ít hơn tổng nghĩa vụ đến hạn, áp dụng thứ tự phân bổ theo hợp đồng/chính sách. Ví dụ số phải trả là 468 triệu nhưng ngân hàng chỉ nhận 400 triệu. Không tự kết luận gốc giảm 450 triệu. Cần phân bổ 400 triệu theo thứ tự ưu tiên; phần gốc/lãi còn thiếu tiếp tục theo dõi.

### 7.4. Trả thừa

Nếu khách hàng trả nhiều hơn nghĩa vụ đến hạn, phần thừa được xử lý theo hợp đồng: trả trước gốc, giữ số dư có hoặc hoàn lại. Nếu phân bổ trả trước gốc, phải xác định tranche, ngày giá trị, phí và lịch mới. Không tự dùng phần thừa để trả một tranche khác nếu không có chỉ thị hoặc căn cứ phân bổ.

### 7.5. Lãi suất thả nổi

Khi lãi suất điều chỉnh, cần cập nhật lịch lãi từ ngày hiệu lực. Không hồi tố mức lãi mới cho các ngày trước hiệu lực nếu hợp đồng không quy định. Lịch tổng hợp phải cho thấy tranche nào chịu mức lãi nào trong mỗi kỳ.

### 7.6. Cơ cấu lại lịch

Việc cơ cấu có thể thay đổi ngày trả, kỳ hạn, số tiền gốc từng kỳ hoặc lãi suất. Cần giữ lịch trước cơ cấu và lịch sau cơ cấu, ngày hiệu lực, quyết định phê duyệt, phần gốc/lãi đã đến hạn và số dư chuyển tiếp. Không xóa lịch cũ vì nó là căn cứ đối chiếu lịch sử nghĩa vụ.

### 7.7. Gia hạn hoặc thay đổi ngày đáo hạn

Nếu chỉ một tranche được gia hạn, không tự kéo dài các tranche khác. Cần cập nhật ngày đáo hạn và lãi suất của đúng tranche, đồng thời kiểm tra tác động đến nghĩa vụ tổng và tài sản bảo đảm.

## 8. Bút toán và biến động số dư

Tên tài khoản dưới đây mang tính mô tả. Sơ đồ tài khoản và thời điểm hạch toán thực tế phải theo quy định kế toán và hệ thống ngân hàng.

### 8.1. Giải ngân tranche

Ngân hàng giải ngân tranche A 1,2 tỷ:

| Nợ | Có | Số tiền |
|---|---|---:|
| Cho vay khách hàng – dư nợ gốc | Tiền gửi khách hàng/tài khoản thanh toán/nghĩa vụ thanh toán cho người thụ hưởng | 1.200.000.000 |

Khi giải ngân tranche B 600 triệu, ghi nhận một giao dịch giải ngân riêng, liên kết cùng khoản vay nhưng có Drawdown ID riêng. Dư nợ tăng tổng cộng 1,8 tỷ.

### 8.2. Dự thu lãi

Nếu khoản vay đủ điều kiện ghi nhận lãi dồn tích, bút toán minh họa:

| Nợ | Có | Số tiền |
|---|---|---:|
| Lãi phải thu | Thu nhập lãi cho vay | Lãi tính trong kỳ |

Lãi dự thu phải theo dõi được theo tranche và kỳ. Nếu khoản vay chuyển sang chế độ không dự thu, cách xử lý lãi chưa thu phải theo quy định tương ứng.

### 8.3. Thu lãi

Khi khách hàng trả lãi:

| Nợ | Có | Số tiền |
|---|---|---:|
| Tiền gửi/tiền mặt/tiền nhận thanh toán | Lãi phải thu hoặc tài khoản thu lãi theo chế độ áp dụng | Số lãi được phân bổ |

Thu lãi không làm giảm dư nợ gốc. Nếu khoản lãi đã được thoái và theo dõi chờ thu, ghi nhận khi thu và giảm sổ chờ thu theo quy định; không ghi nhận lần hai khoản lãi vẫn còn trên nội bảng.

### 8.4. Thu gốc

Khi nhận 450 triệu gốc tại ngày 01/04, phân bổ theo lịch:

| Nợ | Có | Số tiền |
|---|---|---:|
| Tiền gửi/tiền mặt/tiền nhận thanh toán | Cho vay khách hàng – dư nợ gốc tranche A | 300.000.000 |
| | Cho vay khách hàng – dư nợ gốc tranche B | 150.000.000 |

Dư nợ gốc giảm 450 triệu sau khi giao dịch được ghi nhận. Nếu chỉ nhận được 400 triệu và 18 triệu trong đó được phân bổ vào lãi, phần gốc còn lại được phân bổ theo thứ tự áp dụng; không ghi giảm gốc đủ 450 triệu.

### 8.5. Giao dịch trả nợ bị đảo

Nếu khoản thu gốc đã ghi sổ nhưng sau đó bị trả lại, phải đảo phần gốc đã giảm và tính lại lịch từ ngày giá trị theo quy định. Nếu khoản thu lãi bị đảo, khôi phục số lãi còn phải thu/chờ thu theo đúng phần bị trả. Không đảo toàn bộ kỳ nếu chỉ một cấu phần bị trả lại.

## 9. Phân biệt retry cùng khoản trả nợ với hai khoản trả độc lập

### 9.1. Retry cùng một khoản thanh toán

Khách hàng phải trả 468 triệu ngày 01/04, gồm 450 triệu gốc và 18 triệu lãi. Ngân hàng đã nhận tiền, phân bổ và ghi sổ theo payment reference PAY-APR-001. Phản hồi đến ứng dụng bị timeout nên ứng dụng gửi lại cùng yêu cầu PAY-APR-001.

Kết quả đúng:

- Tra cứu payment reference, mã giao dịch ngân hàng và các bút toán đã ghi.
- Trả lại trạng thái đã thanh toán của PAY-APR-001.
- Không nhận thêm 468 triệu lần nữa.
- Không giảm gốc thêm 450 triệu.
- Không giảm lãi phải thu thêm 18 triệu.
- Không tạo thêm một biên nhận hoặc một dòng thu mới.

### 9.2. Hai khoản trả độc lập

Khách hàng trả PAY-APR-001 gồm 450 triệu gốc và 18 triệu lãi; sau đó chủ động thực hiện PAY-APR-002 trả thêm 100 triệu gốc trước hạn. Nếu có hai dòng tiền riêng, hai reference riêng và phân bổ hợp lệ:

- PAY-APR-001 thanh toán nghĩa vụ đến hạn theo lịch.
- PAY-APR-002 là khoản trả trước gốc, cần xác định tranche được giảm và phương án cập nhật lịch.
- Dư nợ giảm tổng cộng theo phần gốc thực tế của cả hai giao dịch.
- Lãi tương lai được tính lại theo dư nợ và ngày giá trị sau khoản trả trước.
- Mỗi giao dịch có posting và chứng từ riêng.

Không coi hai khoản tiền cùng ngày, cùng khách hàng hoặc cùng khoản vay là một giao dịch trùng nếu chúng có tham chiếu và dòng tiền độc lập. Ngược lại, cùng reference được gửi lại không tạo thêm lần trả.

### 9.3. Bảng phân biệt

| Dấu hiệu | Retry cùng khoản trả | Hai khoản trả độc lập |
|---|---|---|
| Payment reference | Cùng mã gốc hoặc liên kết retry | Mã riêng cho từng giao dịch |
| Dòng tiền thực nhận | Một lần | Hai khoản riêng |
| Phân bổ gốc/lãi | Một lần | Mỗi khoản có phân bổ riêng |
| Lịch trả nợ | Một lần cập nhật trạng thái kỳ | Cập nhật nghĩa vụ đến hạn và khoản trả trước riêng |
| Dư nợ gốc | Giảm một lần | Giảm theo tổng gốc thực thu |
| Lãi phải thu | Giảm một lần | Giảm theo từng khoản lãi được thu |
| Đối soát | Một posting gốc, nhiều lần truyền | Hai posting và chứng từ riêng |

### 9.4. Hai khoản thu đồng thời trên cùng khoản vay

Nếu hai payment reference độc lập cùng đến, ngân hàng phải kiểm tra tổng tiền thực nhận và phân bổ theo từng chỉ thị. Không để cả hai giao dịch cùng sử dụng một nghĩa vụ gốc/lãi còn phải thu đã được giao dịch trước thanh toán hết. Nếu khoản thứ hai là trả trước gốc, phải kiểm tra dư nợ sau khi xử lý khoản thứ nhất.

## 10. Ngoại lệ và cách xử lý

| Tình huống | Kiểm tra nghiệp vụ | Kết quả mong đợi |
|---|---|---|
| Hạn mức đã duyệt nhưng chưa giải ngân | Kiểm tra trạng thái giải ngân và ngày giá trị | Không tính lãi và không đưa vào lịch trả gốc. |
| Giải ngân một phần | Đối chiếu số tiền thực chuyển | Chỉ phần đã giải ngân được tính vào dư nợ. |
| Hai tranche có ngày giải ngân khác nhau | Tính riêng ngày bắt đầu lãi | Không tính lãi tranche sau cho kỳ trước ngày giải ngân. |
| Hai tranche có lãi suất khác nhau | Kiểm tra điều khoản từng tranche | Tính lãi riêng rồi mới tổng hợp. |
| Tranche có ngày đáo hạn khác | Kiểm tra lịch thành phần | Giữ ngày đáo hạn riêng; không ép chung nếu hợp đồng không quy định. |
| Trả gốc trong thời gian ân hạn | Kiểm tra điều khoản ân hạn và phân bổ | Không mặc định ân hạn gốc là miễn lãi. |
| Trả gốc giữa kỳ | Kiểm tra ngày giá trị | Chia kỳ tính lãi trước/sau khoản thu. |
| Lãi suất điều chỉnh giữa kỳ | Kiểm tra ngày hiệu lực và nguồn phê duyệt | Chia khoảng tính theo mức lãi suất. |
| Ngày đến hạn là ngày nghỉ | Kiểm tra điều khoản chuyển ngày | Chuyển theo quy tắc hợp đồng; tính đúng ngày giá trị. |
| Khách hàng trả thiếu | Kiểm tra thứ tự phân bổ | Chỉ giảm phần nghĩa vụ được thanh toán; phần thiếu còn theo dõi. |
| Khách hàng trả thừa | Kiểm tra chỉ thị và điều khoản trả trước | Xử lý số dư có/thu gốc trước hạn theo phê duyệt. |
| Khoản trả trước không rõ tranche | Tra cứu chỉ thị và hợp đồng | Chờ phân bổ; không tự chọn tranche. |
| Khoản trả đang chờ clearing | Tra cứu ngân hàng nhận và trạng thái tiền | Chưa giảm gốc/lãi cho đến khi đủ điều kiện ghi nhận. |
| Lệnh thu bị timeout | Tra cứu payment reference và posting | Retry cùng mã trả trạng thái cũ; không ghi nhận lần hai. |
| Hai khoản trả riêng cùng ngày | Đối chiếu hai dòng tiền và hai reference | Ghi nhận cả hai nếu độc lập và hợp lệ. |
| Khoản thu bị trả lại | Kiểm tra bút toán đảo và ngày giá trị | Khôi phục đúng cấu phần gốc/lãi bị trả; tính lại lịch khi cần. |
| Cơ cấu lại khoản vay | Kiểm tra quyết định, ngày hiệu lực và lịch cũ | Lập lịch mới; giữ lịch cũ và số dư chuyển tiếp. |
| Một tranche được gia hạn | Kiểm tra phạm vi quyết định | Chỉ thay lịch tranche đó; các tranche khác giữ điều khoản cũ. |
| Sai lệch do làm tròn | Đối chiếu chính sách làm tròn | Điều chỉnh theo quy tắc thống nhất; lưu chênh lệch. |
| Lịch tổng hợp không bằng tổng lịch thành phần | Đối chiếu tranche, kỳ và khoản mục | Tạo sai lệch; không sửa số tổng bằng tay khi chưa tìm nguyên nhân. |
| Dư nợ sổ cái khác lịch sau trả nợ | Đối chiếu payment posting và ngày giá trị | Xác định giao dịch thiếu/trùng hoặc sai phân bổ. |

## 11. Tải cao, độ trễ và tính đúng của lịch

Khi nhiều lần giải ngân, thu gốc, thu lãi và điều chỉnh lãi suất xảy ra đồng thời, ngân hàng phải bảo đảm lịch, dư nợ và nghĩa vụ đến hạn luôn nhất quán. Phản hồi chậm từ kênh thanh toán không được làm phát sinh hai lần thu hoặc khiến lịch giảm gốc trước khi tiền được ghi nhận.

### 11.1. Độ trễ cần theo dõi

- P95/P99 từ khi giải ngân được xác nhận đến khi tranche xuất hiện trong dư nợ và lịch trả nợ.
- P95/P99 từ khi nhận tiền đến khi phân bổ gốc/lãi và cập nhật lịch.
- Thời gian tính lại lịch sau trả trước, điều chỉnh lãi suất hoặc cơ cấu.
- Tuổi tồn đọng lệnh giải ngân/thu nợ chưa rõ kết quả.
- Thời gian đồng bộ lịch thành phần, lịch tổng hợp và sổ cái.
- Tỷ lệ retry, posting trùng, sai lệch dư nợ và sai lệch số tiền đến hạn.
- Thời gian phát hiện và xử lý sai lệch cuối ngày.

SLA cần tách thời gian xử lý nội bộ khỏi thời gian chờ ngân hàng khác, clearing, khách hàng xác nhận phân bổ hoặc phê duyệt điều chỉnh.

### 11.2. Quy tắc tính đúng khi giao dịch đồng thời

- Mỗi tranche chỉ được tính lãi từ ngày giá trị hợp lệ.
- Một khoản giải ngân không được cộng vào dư nợ hai lần khi thông điệp bị gửi lại.
- Một payment reference chỉ được phân bổ một lần.
- Hai khoản thu độc lập phải được ghi nhận riêng nếu có hai dòng tiền hợp lệ.
- Thu lãi không làm giảm gốc; thu gốc không được ghi giảm vượt số tiền phân bổ vào gốc.
- Hai lệnh thu cùng cạnh tranh một nghĩa vụ phải cập nhật trên số dư còn phải thu mới nhất.
- Lãi phải tính theo dư nợ thực tế và các mốc ngày giá trị.
- Lịch tổng hợp phải bằng tổng lịch thành phần theo từng kỳ và từng cấu phần.
- Khi giao dịch bị đảo, dư nợ và lịch phải được điều chỉnh ngược đúng một lần.
- Không hiển thị lịch đã tất toán nếu còn gốc/lãi/phí đến hạn chưa được xử lý.

### 11.3. Giao dịch chưa rõ kết quả

Nếu lệnh giải ngân đã gửi nhưng chưa rõ tiền đã chuyển chưa, tra cứu mã giải ngân, tài khoản thanh toán, trạng thái ngân hàng nhận và bút toán. Không tạo tranche mới bằng mã khác trước khi xác định giao dịch cũ.

Nếu khách hàng đã chuyển tiền trả nợ nhưng kênh chưa nhận được phản hồi, tra cứu payment reference, sao kê, clearing và sổ khoản vay. Nếu đã ghi nhận, trả trạng thái gốc; nếu chưa rõ, giữ trạng thái chờ và không giảm dư nợ. Khi đã xác nhận giao dịch thất bại, mới cho phép tạo yêu cầu thanh toán mới theo quy trình.

Nếu đã ghi nhận thu nhưng lịch chưa cập nhật, đối chiếu bút toán gốc và số tiền phân bổ; cập nhật lịch từ dữ liệu đã hạch toán, không ghi thêm một giao dịch thu mới.

## 12. Đối soát cuối ngày

### 12.1. Đối soát theo từng tranche

Đối chiếu tối thiểu:

1. Drawdown ID và mã khoản vay.
2. Ngày giá trị và số tiền giải ngân thực tế.
3. Lãi suất, cơ sở tính ngày và ngày đáo hạn.
4. Dư nợ đầu kỳ, biến động giải ngân/thu gốc và dư nợ cuối kỳ.
5. Lãi phát sinh, lãi đến hạn, lãi đã thu và lãi còn phải thu.
6. Gốc đến hạn, gốc đã thu và gốc còn thiếu.
7. Các khoản trả trước, cơ cấu, gia hạn và điều chỉnh.

### 12.2. Đối soát lịch tổng hợp

Với từng ngày đến hạn:

- Tổng gốc phải bằng tổng gốc đến hạn của các tranche.
- Tổng lãi phải bằng tổng lãi của các tranche theo cùng ngày đến hạn.
- Tổng phí phải có căn cứ và không được gộp nhầm vào lãi.
- Tổng tiền đến hạn phải bằng tổng gốc, lãi và phí theo từng khoản mục.
- Dư nợ cuối kỳ phải bằng tổng dư nợ còn lại của các tranche.

### 12.3. Đối soát với sổ cái và dòng tiền

Đối chiếu giải ngân, thu gốc, thu lãi, phí, khoản đang chờ và khoản bị đảo. Một dòng tiền phải có một phân bổ nghiệp vụ phù hợp; một phân bổ không được vượt số tiền thực nhận. Nếu một khoản thanh toán được phân bổ cho nhiều tranche, tổng các cấu phần phải bằng số tiền được phân bổ và phải truy nguyên được.

### 12.4. Các sai lệch cần phát hiện

- Tính lãi tranche B từ ngày giải ngân tranche A.
- Cộng phần hạn mức chưa giải ngân vào dư nợ tính lãi.
- Một tranche xuất hiện hai lần do retry giải ngân.
- Một khoản thu bị ghi nhận hai lần do retry.
- Hai khoản thu độc lập bị gộp khiến mất ngày giá trị hoặc chứng từ.
- Thu lãi bị ghi giảm gốc hoặc thu gốc bị ghi vào lãi.
- Gốc đến hạn lớn hơn dư nợ gốc còn lại.
- Tổng lịch tổng hợp không bằng tổng lịch thành phần.
- Lãi kỳ sau không phản ánh khoản trả gốc giữa kỳ.
- Lịch mới ghi đè lịch cũ sau cơ cấu mà không lưu lịch sử.
- Khoản thu đang chờ clearing đã bị coi là đã thanh toán.
- Giao dịch bị đảo nhưng lịch không khôi phục nghĩa vụ.

Mỗi sai lệch cần có mã khoản vay, tranche, kỳ trả, payment/drawdown reference, số tiền, ngày giá trị, trạng thái, bút toán và người xử lý. Không điều chỉnh số tổng bằng tay nếu chưa xác định giao dịch hoặc tranche tạo ra chênh lệch.

## 13. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí dưới đây dùng để kiểm tra lập và đối chiếu lịch từ nhiều lần giải ngân. Điều khoản ngày tính lãi, chuyển ngày nghỉ, thứ tự phân bổ và làm tròn phải theo hợp đồng thực tế.

| Mã | Điều kiện kiểm tra | Kết quả mong đợi |
|---|---|---|
| RS-01 | Hạn mức 2 tỷ nhưng mới giải ngân 1,2 tỷ | Chỉ 1,2 tỷ là dư nợ chịu lãi. |
| RS-02 | Tranche A giải ngân 01/01, tranche B giải ngân 01/03 | B không phát sinh lãi trước ngày giá trị 01/03. |
| RS-03 | Lãi 12%/năm, 30/360 | Lãi tháng bằng 1% dư nợ đầu kỳ trong ví dụ. |
| RS-04 | Tranche A 1,2 tỷ trả đều 4 kỳ | Gốc mỗi kỳ là 300 triệu. |
| RS-05 | Tranche B 600 triệu trả đều 4 kỳ | Gốc mỗi kỳ là 150 triệu. |
| RS-06 | Kỳ 01/04 có dư nợ A 1,2 tỷ và B 600 triệu | Lãi kỳ là 18 triệu; gốc đến hạn 450 triệu. |
| RS-07 | Sau trả gốc 01/04 | Dư nợ A 900 triệu, B 450 triệu, tổng 1,35 tỷ. |
| RS-08 | Kỳ 01/05 | Lãi A 9 triệu, B 4,5 triệu; tổng 13,5 triệu. |
| RS-09 | Kỳ 01/06 | Lãi A 6 triệu, B 3 triệu; tổng 9 triệu. |
| RS-10 | Kỳ 01/07 | Lãi A 3 triệu, B 1,5 triệu; tổng 4,5 triệu. |
| RS-11 | Toàn bộ lịch đến 01/07 | Tổng gốc 1,8 tỷ, tổng lãi 69 triệu, tổng phải trả 1,869 tỷ. |
| RS-12 | Ngày giá trị giải ngân khác ngày tạo lệnh | Tính lãi từ ngày giá trị theo hợp đồng. |
| RS-13 | Giải ngân một phần | Chỉ phần tiền thực giải ngân tăng dư nợ. |
| RS-14 | Trả gốc giữa kỳ | Chia kỳ tính lãi theo dư nợ trước/sau ngày giá trị. |
| RS-15 | Lãi suất thay đổi giữa kỳ | Chia khoảng theo mức lãi và ngày hiệu lực. |
| RS-16 | Hai tranche có ngày đáo hạn khác nhau | Giữ lịch đáo hạn riêng; lịch tổng hợp không xóa điều khoản tranche. |
| RS-17 | Có ân hạn gốc | Không phát sinh gốc đến hạn trong thời gian ân hạn; lãi vẫn tính nếu hợp đồng quy định. |
| RS-18 | Có ân hạn lãi | Theo dõi lãi phát sinh và cách thanh toán/vốn hóa theo thỏa thuận; không tự nhập gốc. |
| RS-19 | Ngày đến hạn là ngày nghỉ | Chuyển ngày theo đúng điều khoản và xác định ngày giá trị. |
| RS-20 | Khách hàng trả thiếu | Chỉ giảm nghĩa vụ theo số tiền được phân bổ; phần còn thiếu tiếp tục theo dõi. |
| RS-21 | Khách hàng trả thừa | Xử lý theo chỉ thị và hợp đồng; trả trước gốc phải cập nhật lịch. |
| RS-22 | Trả trước chỉ định tranche A | Chỉ giảm gốc tranche A và tính lại lãi theo ngày giá trị. |
| RS-23 | Khoản trả lãi | Không làm giảm dư nợ gốc. |
| RS-24 | Khoản trả gốc | Không tự xóa lãi đã đến hạn chưa thu. |
| RS-25 | Cùng payment reference bị gửi lại | Một lần nhận tiền, một lần phân bổ và một lần cập nhật lịch. |
| RS-26 | Hai payment reference có hai dòng tiền riêng | Ghi nhận hai khoản thu độc lập theo phân bổ hợp lệ. |
| RS-27 | Lệnh giải ngân bị gửi lại | Không tạo tranche hoặc tăng dư nợ lần hai. |
| RS-28 | Khoản thu đang chờ clearing | Chưa giảm dư nợ/chưa đánh dấu kỳ đã thanh toán. |
| RS-29 | Khoản thu bị đảo | Khôi phục đúng cấu phần nghĩa vụ và cập nhật lại lịch. |
| RS-30 | Cuối ngày lịch tổng hợp lệch lịch tranche/sổ cái | Tạo sai lệch có mã giao dịch, số tiền, kỳ, trạng thái và người xử lý. |

## 14. Checklist trước khi phát hành lịch trả nợ

- [ ] Hạn mức, khoản vay và số tiền giải ngân thực tế được phân biệt.
- [ ] Mỗi lần giải ngân có Drawdown ID, ngày giá trị và số tiền riêng.
- [ ] Lãi suất, cơ sở tính ngày và thời điểm hiệu lực đã được xác định.
- [ ] Ân hạn gốc/lãi và ngày đáo hạn của từng tranche đã được kiểm tra.
- [ ] Phương thức trả gốc áp dụng đúng cho từng tranche.
- [ ] Lãi được tính từ ngày giá trị và trên dư nợ thực tế.
- [ ] Khoản giải ngân sau không bị tính lãi cho kỳ trước ngày giải ngân.
- [ ] Lịch thành phần và lịch tổng hợp cộng khớp từng kỳ.
- [ ] Tổng gốc theo lịch bằng tổng gốc đã giải ngân sau các điều chỉnh hợp lệ.
- [ ] Quy tắc ngày nghỉ, ngày giá trị và làm tròn được áp dụng nhất quán.
- [ ] Khoản trả trước, trả thiếu, trả thừa và khoản chờ được xử lý riêng.
- [ ] Thông báo lịch đến hạn phản ánh đúng tổng gốc, lãi và phí.
- [ ] Lịch cũ được lưu khi có cơ cấu hoặc điều chỉnh.
- [ ] Retry không tạo lần giải ngân/thu nợ thứ hai.
- [ ] Hai giao dịch độc lập được ghi nhận riêng theo dòng tiền và reference.
- [ ] Số dư cuối kỳ đối chiếu được với sổ khoản vay và sổ cái.

Lịch trả nợ từ nhiều lần giải ngân phải được tính theo từng tranche rồi mới tổng hợp theo ngày đến hạn. Ngân hàng chỉ tính lãi trên số tiền đã giải ngân theo ngày giá trị và điều khoản của tranche; chỉ phần gốc thực thu mới làm giảm dư nợ. Mỗi lịch phải truy nguyên được đến giải ngân, kỳ tính lãi, khoản thu và bút toán tương ứng. Khi giao dịch chưa rõ kết quả, tra cứu reference, dòng tiền và sổ khoản vay trước khi cập nhật lịch; retry cùng giao dịch không phải một lần trả mới, còn hai khoản thu độc lập phải có dòng tiền và tham chiếu riêng.
