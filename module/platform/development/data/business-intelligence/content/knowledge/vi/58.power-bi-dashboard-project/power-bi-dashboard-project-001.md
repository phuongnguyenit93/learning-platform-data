# Chốt yêu cầu giải thích chênh lệch giữa doanh số đặt hàng và tiền thuần

Một báo cáo có thể cho thấy doanh số đặt hàng tăng nhưng tiền thực nhận vào ngân hàng lại thấp hơn. Nếu dashboard chỉ đặt hai con số cạnh nhau, người xem sẽ không biết chênh lệch đến từ đơn chưa thanh toán, hủy đơn, hoàn tiền, chargeback, phí thanh toán, khoản bị giữ lại hay độ trễ đối soát. Nếu hai chỉ số còn dùng ngày ghi nhận khác nhau, phép trừ trực tiếp theo tháng có thể gây hiểu nhầm.

Dự án dashboard Power BI cần bắt đầu bằng việc chốt câu hỏi kinh doanh và định nghĩa từng chỉ số. Người dùng phải thống nhất doanh số đặt hàng được ghi nhận khi nào, tiền thuần là tiền đã capture hay tiền đã được ngân hàng ghi có, khoản nào được trừ, cách gắn giao dịch tiền với đơn hàng và cách xử lý các khoản chưa xác định. Sau đó mới thiết kế mô hình dữ liệu, phép đối soát và các trang dashboard.

Bài học thuộc chương **Dự án dashboard Power BI** của mô-đun **BUSINESS_INTELLIGENCE**. Nội dung hướng dẫn chốt yêu cầu giải thích chênh lệch giữa doanh số đặt hàng và tiền thuần, phân biệt so sánh theo kỳ với phân tích theo cohort đơn hàng, xây dựng cầu nối nguyên nhân, xác định grain và nguồn dữ liệu, thiết kế KPI, mô hình Power BI, DAX, dashboard, kiểm soát chất lượng và tiêu chí nghiệm thu.

Sau khi hoàn thành, người học có thể:

1. Xác định quyết định và câu hỏi cần dashboard hỗ trợ.
2. Phân biệt doanh số đặt hàng, tiền thanh toán thành công, tiền capture và tiền thuần ngân hàng nhận được.
3. Chốt công thức, thời điểm ghi nhận, phạm vi và ngoại lệ của từng KPI.
4. Phân biệt so sánh dòng tiền theo kỳ với đối soát cohort theo đơn hàng.
5. Phân rã chênh lệch thành hủy đơn, công nợ chưa thu, hoàn tiền, chargeback, phí và khoản giữ lại.
6. Xác định grain, khóa liên kết và nguồn dữ liệu cần thiết.
7. Thiết kế mô hình dữ liệu và measure trong Power BI mà không nhân bản giao dịch.
8. Thiết kế dashboard, bộ lọc, drill-through, cảnh báo và tiêu chí nghiệm thu.
9. Tổ chức buổi sign-off để người dùng, Finance và Data Owner thống nhất yêu cầu.

## 1. Bắt đầu từ quyết định kinh doanh

### 1.1. Câu hỏi chính

Dashboard phải giúp lãnh đạo và nhóm vận hành trả lời:

- Doanh số đặt hàng đã xác nhận trong kỳ là bao nhiêu?
- Tiền thuần đã được ngân hàng ghi có trong kỳ là bao nhiêu?
- Chênh lệch giữa hai luồng số liệu là bao nhiêu và đang tăng hay giảm?
- Với một nhóm đơn hàng cụ thể, bao nhiêu giá trị đã được thanh toán, hoàn tiền và quyết toán?
- Bao nhiêu tiền còn chưa thu, đang chờ capture, đang chờ payout hoặc bị giữ?
- Khoản chênh lệch nào đến từ hủy đơn, hoàn tiền, chargeback, phí, dự trữ hay sai lệch đối soát?
- Gateway, phương thức thanh toán, kênh bán hoặc khu vực nào có tỷ lệ quyết toán thấp?
- Ngoại lệ nào cần Finance, Payment Operations hoặc Sales Operations xử lý?

### 1.2. Quyết định mà dashboard cần hỗ trợ

| Người dùng | Quyết định |
|---|---|
| CEO/CFO | Đánh giá khả năng chuyển đổi doanh số đặt hàng thành tiền thuần |
| Finance | Đối soát payout, phí, hoàn tiền, chargeback và sao kê ngân hàng |
| Sales Operations | Điều tra đơn đã xác nhận nhưng chưa thanh toán hoặc bị hủy |
| Payment Operations | Xử lý capture thất bại, payout chậm và giao dịch không khớp |
| Customer Service | Theo dõi hoàn tiền và khiếu nại thanh toán |
| BI/Data Owner | Kiểm soát định nghĩa KPI, chất lượng dữ liệu và refresh |

Một dashboard không nên chỉ nhằm mục tiêu “xem doanh số và tiền”. Hãy nêu quyết định cụ thể: ví dụ tìm nguyên nhân khiến tỷ lệ tiền thuần trên giá trị đơn đã xác nhận giảm, xác định khoản chưa quyết toán và giao đúng đội xử lý.

### 1.3. Chuyển câu hỏi thành yêu cầu có thể kiểm chứng

Câu hỏi mơ hồ:

> Vì sao tiền thu về thấp hơn doanh số?

Câu hỏi có thể kiểm chứng:

> Với các đơn đã xác nhận trong tháng, tính giá trị đơn sau chiết khấu, thuế và phí vận chuyển; xác định số tiền đã được capture, hoàn trả, chargeback, phí thanh toán và khoản payout còn bị giữ đến ngày chốt; phân nhóm phần chưa thu theo trạng thái thanh toán, gateway và thời gian tồn đọng.

Yêu cầu này nêu được đối tượng, kỳ, định nghĩa và chiều phân tích.

## 2. Chốt phạm vi và các giả định nghiệp vụ

### 2.1. Phạm vi đề xuất cho phiên bản đầu

Phiên bản đầu tập trung vào:

- Đơn hàng đã xác nhận.
- Giá trị đơn sau chiết khấu theo định nghĩa đã duyệt.
- Payment capture thành công.
- Refund và chargeback.
- Phí cổng thanh toán và phí giao dịch.
- Khoản bị giữ lại/reserve và khoản được giải phóng.
- Payout/settlement và số tiền ngân hàng ghi có.
- Đối soát giao dịch với đơn hàng và sao kê.
- Phân tích theo thời gian, kênh bán, phương thức thanh toán, gateway và trạng thái.

### 2.2. Ngoài phạm vi nếu chưa có dữ liệu

Có thể để ngoài phiên bản đầu:

- Ghi nhận doanh thu kế toán theo chuẩn mực kế toán.
- Phân bổ doanh thu cho hợp đồng nhiều kỳ.
- Dự báo dòng tiền tương lai.
- Định giá tồn kho hoặc giá vốn.
- Tính lợi nhuận sau chi phí vận hành.
- Phân tích tín dụng hoặc khả năng thanh toán của khách hàng.
- Tự động tạo lệnh hoàn tiền hoặc điều chỉnh sổ cái.

Nếu người dùng cần các nội dung này, cần yêu cầu riêng, nguồn dữ liệu riêng và phê duyệt của Finance.

### 2.3. Các giả định phải được xác nhận

| Chủ đề | Giả định ban đầu | Người xác nhận |
|---|---|---|
| Đơn hàng hợp lệ | Đơn chuyển sang trạng thái Confirmed/Accepted | Sales Operations |
| Giá trị đơn | Sau chiết khấu, tách riêng thuế và phí vận chuyển | Finance + Sales |
| Tiền thuần | Số tiền quyết toán thực tế ghi có ngân hàng sau refund, chargeback, phí và reserve | Finance |
| Hủy đơn | Hủy trước capture được tách khỏi giá trị cần thu | Sales Operations |
| Hoàn tiền | Ghi theo ngày refund và gắn về đơn gốc khi có khóa | Finance/Payment Ops |
| Chargeback | Ghi theo ngày phát sinh/settlement và giữ trạng thái tranh chấp | Finance |
| Phí | Phí gateway và phí giao dịch trừ khỏi payout | Finance |
| Ngày chốt | Theo timezone và cutoff Finance công bố | Finance |
| Tiền tệ | Quy đổi theo chính sách tỷ giá được duyệt | Finance |
| Đơn không ghép được | Đưa vào Unmatched/Unallocated, không tự phân bổ | Data Owner |

Đây là giả định để xây dựng đặc tả và dữ liệu mẫu. Trước khi phát hành dashboard thật, các owner phải xác nhận hoặc thay bằng chính sách thực tế.

### 2.4. Phân biệt doanh số, doanh thu và tiền

Ba khái niệm không thể dùng thay thế cho nhau:

- **Doanh số đặt hàng:** giá trị đơn hàng được ghi nhận theo sự kiện xác nhận đơn.
- **Doanh thu kế toán:** giá trị doanh thu được ghi nhận theo chính sách kế toán, thời điểm chuyển giao hàng hóa/dịch vụ và các điều kiện liên quan.
- **Tiền thuần nhận được:** dòng tiền đã quyết toán và ghi có, sau các khoản khấu trừ được định nghĩa.

Dashboard này giải thích luồng từ đơn hàng đến tiền, không tự động xác định doanh thu kế toán.

## 3. Định nghĩa chỉ số trước khi thiết kế dashboard

### 3.1. Doanh số đặt hàng đã xác nhận

Tên gợi ý: **Booked Order Value**.

Định nghĩa cho dự án mẫu:

Tổng giá trị đơn hàng ở trạng thái được xác nhận trong kỳ, sau chiết khấu đơn hàng/dòng hàng, cộng thuế và phí vận chuyển nếu các khoản này nằm trong tổng phải thu khách hàng. Các khoản hủy sau khi xác nhận được hiển thị riêng trong cầu nối.

Công thức minh họa:

**Booked Order Value = Net Merchandise Amount + Tax + Shipping**

Trong đó:

**Net Merchandise Amount = Gross Merchandise Amount - Discounts**

Cần chốt rõ:

- Trạng thái nào làm đơn được tính vào booked sales.
- Đơn nháp, đơn chờ thanh toán, đơn test và đơn gian lận có bị loại không.
- Giá trị có gồm VAT, shipping, phụ phí và voucher không.
- Chiết khấu được phân bổ ở line hay order header.
- Hủy toàn phần và hủy một phần được ghi nhận ra sao.
- Đơn nhiều dòng có khóa dòng duy nhất hay không.

### 3.2. Tiền thanh toán thành công

Tên gợi ý: **Successful Captured Payments**.

Là tổng số tiền payment provider xác nhận đã capture thành công từ khách hàng. Authorization hoặc payment attempt chưa capture không được tính là tiền đã thu.

Cần phân biệt:

- Initiated: khách bắt đầu thanh toán.
- Authorized: ngân hàng/đơn vị thanh toán cấp phép.
- Captured: khoản thanh toán đã được ghi nhận thành công.
- Settled/Paid out: đơn vị thanh toán chuyển tiền theo payout.
- Bank credited: ngân hàng ghi có thực tế.

Capture không đồng nghĩa tiền đã về tài khoản ngân hàng.

### 3.3. Tiền thuần ngân hàng ghi có

Tên gợi ý: **Net Cash Settled**.

Định nghĩa đề xuất: tổng các dòng tiền có dấu thực tế được ghi có hoặc ghi nợ trên sao kê ngân hàng trong kỳ và thuộc phạm vi payout của doanh nghiệp. Đây là số tiền ngân hàng đã ghi nhận, không phải capture hoặc thông báo payout của provider.

Định nghĩa ở cấp sao kê:

**Net Cash Settled = Σ Signed Bank Statement Amounts in Scope**

Refund, chargeback, fee và reserve có thể đã được khấu trừ trước khi provider chuyển payout. Nếu chúng đã nằm trong số tiền ghi có ròng trên sao kê, không trừ chúng lần thứ hai. Dùng settlement ledger để phân rã các thành phần và đối soát về bank credit.

Chỉ đưa khoản vào khi có bank transaction hợp lệ trong phạm vi. Không cộng payment attempt, authorization hoặc provider payout chưa được ngân hàng ghi nhận.

Nếu tổ chức chỉ muốn đo tiền khách đã trả trước khi payout, hãy tạo KPI riêng là Captured Payments. Không gọi cả hai là Net Cash.

### 3.4. Chênh lệch theo kỳ

Tên gợi ý: **Period Order-to-Cash Difference**.

**Period Difference = Booked Order Value by Order Date - Net Cash Settled by Bank Value Date**

Hai thành phần dùng hai ngày ghi nhận khác nhau. Đây là so sánh hai luồng phát sinh trong kỳ, không phải phép đối soát từng đơn hàng. Một khoản payout trong tháng này có thể thuộc đơn của tháng trước; đơn tháng này có thể được quyết toán ở tháng sau.

### 3.5. Chênh lệch theo cohort đơn hàng

Tên gợi ý: **Order Cohort Cash Gap**.

Đây là phép so sánh giá trị đơn với các khoản tiền được phân bổ về chính các đơn thuộc cohort, tính tới một ngày chốt:

**Order Cohort Cash Gap = Booked Order Value of Cohort - Net Cash Allocated to Cohort**

Cách này cần khóa liên kết và quy tắc phân bổ payment/settlement về OrderID. Đây là cách phù hợp để giải thích vì sao một nhóm đơn hàng chưa chuyển thành tiền thuần.

### 3.6. Tỷ lệ tiền thuần trên doanh số

Hai tỷ lệ thường dùng nhưng có mục đích khác nhau:

**Period Net Cash Ratio = Net Cash Settled by Bank Value Date / Booked Order Value by Order Date**

**Cohort Cash Conversion = Net Cash Allocated to Order Cohort / Booked Order Value of Cohort**

Tỷ lệ theo kỳ có thể lớn hơn 100% hoặc thấp hơn nhiều do khác biệt thời điểm. Tỷ lệ cohort phù hợp hơn để xem khả năng thu tiền của một nhóm đơn, nhưng cần chốt cutoff và cách xử lý đơn còn trong thời gian thanh toán.

### 3.7. Bảng metric dictionary

| KPI | Tử số/công thức | Ngày ghi nhận | Grain | Ghi chú |
|---|---|---|---|---|
| Booked Order Value | Tổng giá trị đơn đã xác nhận | ConfirmedAt | Order/Order line | Sau chiết khấu theo định nghĩa |
| Successful Captured Payments | Tổng capture thành công | CapturedAt | Payment event | Không gồm authorization |
| Net Cash Settled | Tổng số tiền ngân hàng ghi có/ghi nợ có dấu | BankValueDate | Bank statement line | Không trừ lại thành phần đã netted trong bank line |
| Provider Net Settlement | Tổng settlement component có dấu | ProviderSettlementDate | Settlement line | Dùng để giải thích payout trước/đến ngân hàng |
| Period Difference | Booked value − Net cash settled | Hai date role riêng | Kỳ báo cáo | So sánh hai luồng |
| Cohort Cash Gap | Cohort booked value − cash phân bổ | Order cohort + cutoff | Order cohort | Cần allocation |
| Outstanding Order Value | Giá trị cần thu còn chưa được thanh toán | As-of date | Order | Loại hủy theo policy |
| Refund Amount | Tổng refund thành công | RefundDate | Refund event | Gắn đơn gốc |
| Chargeback Amount | Tổng chargeback | ChargebackDate | Dispute/chargeback event | Phân biệt disputed và lost |
| Payment Fee | Phí bị khấu trừ | SettlementDate | Fee line | Theo provider/bank |
| Unallocated Cash | Tiền ngân hàng ghi có chưa ghép được đơn | BankValueDate | Bank statement line | Không tự phân bổ |

## 4. Phân biệt so sánh theo kỳ và đối soát theo đơn

### 4.1. So sánh theo kỳ

Ví dụ trong tháng 12:

- Đơn hàng được xác nhận trong tháng: 3,0 tỷ VND.
- Tiền thuần ngân hàng ghi có trong tháng: 2,6 tỷ VND.
- Chênh lệch theo kỳ: 0,4 tỷ VND.

Không thể kết luận 0,4 tỷ là khoản khách chưa thanh toán. Trong 2,6 tỷ tiền ghi có có thể chứa payout từ đơn tháng 11; một phần đơn tháng 12 có thể chưa đến ngày settlement.

### 4.2. Đối soát theo cohort

Chọn tất cả đơn được xác nhận trong tháng 12. Gắn payment, refund, chargeback, fee và settlement liên quan về từng đơn. Tính số tiền thuần đã được quyết toán cho chính cohort đó tới ngày chốt.

Cohort cho phép trả lời:

- Trong 3,0 tỷ giá trị đơn, bao nhiêu đã bị hủy trước khi thu tiền?
- Bao nhiêu đã capture?
- Bao nhiêu còn outstanding?
- Bao nhiêu đã hoàn tiền hoặc chargeback?
- Bao nhiêu bị trừ phí hoặc giữ lại?
- Bao nhiêu đã được ngân hàng ghi có?

### 4.3. Hai góc nhìn phải xuất hiện cùng nhau

| Góc nhìn | Câu hỏi | Dùng để |
|---|---|---|
| Period flow | Tháng này ghi nhận bao nhiêu đơn và bao nhiêu tiền vào ngân hàng? | Quản trị hoạt động và dòng tiền theo kỳ |
| Order cohort | Các đơn đã xác nhận trong tháng đã chuyển thành tiền được bao nhiêu? | Giải thích chuyển đổi đơn hàng thành tiền |
| Settlement reconciliation | Payout của provider có khớp sao kê ngân hàng không? | Đối soát tài chính |
| Exception view | Khoản nào chưa khớp hoặc chưa xác định được? | Phân công xử lý |

Không gộp bốn câu hỏi thành một KPI duy nhất.

## 5. Xây dựng cầu nối giải thích chênh lệch

### 5.1. Các thành phần của cầu nối

Một cầu nối cohort minh họa:

1. Booked Order Value.
2. Trừ hủy trước khi capture.
3. Tách phương thức thanh toán phi tiền mặt được chấp nhận như voucher, gift card hoặc điểm thưởng.
4. Còn lại là giá trị cần được thu bằng tiền.
5. Trừ số tiền chưa được capture/thu.
6. Còn lại là gross captured.
7. Trừ refund đã thực hiện.
8. Trừ chargeback bị ghi nợ.
9. Trừ payment fees.
10. Trừ reserve/hold còn giữ tại ngày chốt.
11. Cộng reserve đã được giải phóng cho cohort.
12. Tính Provider Net Settlement từ settlement components.
13. Đối chiếu Provider Net Settlement với bank credit và ghi nhận Settlement-to-Bank Variance.
14. Phân bổ Net Cash Settled từ bank statement về cohort khi có reference đủ tin cậy.

Cần xác định khoản nào đã nằm trong giá trị đơn ban đầu để tránh trừ hai lần. Ví dụ nếu order amount đã là sau discount thì không trừ discount thêm trong cầu nối.

### 5.2. Công thức cầu nối

Với quy ước trong dự án mẫu:

**Eligible Order Value = Booked Order Value - Pre-capture Cancellations**

**Cash-Eligible Amount = Eligible Order Value - Approved Non-cash Tender**

**Gross Captured = Cash-Eligible Amount - Uncollected Cash Balance**

**Provider Net Settlement = Gross Captured - Refunds - Chargebacks - Fees - Reserves Held + Reserves Released ± Provider Adjustments**

**Net Cash Settled = Σ Signed Bank Statement Amounts matched to the cohort**

**Settlement-to-Bank Variance = Provider Net Settlement - Net Cash Settled**

**Cohort Cash Gap = Booked Order Value - Net Cash Settled**

Trong ví dụ, giả định Provider Net Settlement là 2.345.000 VND và đã khớp với bank credit được phân bổ cho cohort, nên Settlement-to-Bank Variance bằng 0. Trong thực tế, nếu payout chưa được ngân hàng ghi có hoặc có phí ngân hàng/FX khác biệt, phải giữ variance riêng. Các khoản adjustment phải có loại, dấu và bằng chứng. Nếu có overpayment, exchange, voucher, gift card hoặc non-cash tender, tạo dòng riêng thay vì gộp vào tiền mặt.

### 5.3. Ví dụ cầu nối

Giả sử một cohort có:

| Thành phần | Giá trị |
|---|---:|
| Booked Order Value | 3.000.000 |
| Hủy trước capture | (200.000) |
| Giá trị còn cần thu | 2.800.000 |
| Voucher/gift card/điểm thưởng được chấp nhận | 0 |
| Cash-Eligible Amount | 2.800.000 |
| Chưa thu/chưa capture | (250.000) |
| Gross Captured | 2.550.000 |
| Refund thành công | (120.000) |
| Chargeback bị ghi nợ | (30.000) |
| Payment fees | (45.000) |
| Reserve còn bị giữ tại ngày chốt | (20.000) |
| Reserve được giải phóng cho cohort | 10.000 |
| Provider Net Settlement | 2.345.000 |
| Net Cash Settled phân bổ về cohort (đã khớp bank credit) | **2.345.000** |

Trong ví dụ, non-cash tender bằng 0; Cash-Eligible Amount là 2.800.000 VND và trừ Uncollected Cash Balance 250.000 VND để ra Gross Captured 2.550.000 VND.

Do đó:

**Cohort Cash Gap = 3.000.000 - 2.345.000 = 655.000 VND**

Chênh lệch 655.000 được giải thích bằng:

**200.000 + 250.000 + 120.000 + 30.000 + 45.000 + 20.000 - 10.000 = 655.000**

Đây là số liệu giả định để thực hành. Mọi thành phần trong bảng đã được phân bổ về cùng cohort và cùng ngày chốt; không trộn payout của đơn hàng khác.

### 5.4. Phân biệt chưa thu với chưa quyết toán

Một đơn có thể đã capture nhưng chưa payout. Khi đó:

- Customer payment đã thành công.
- Payment provider đang giữ tiền hoặc chờ batch settlement.
- Ngân hàng chưa ghi có.
- Đây là timing/settlement gap, không phải khách còn nợ toàn bộ số tiền.

Dashboard cần phân biệt:

- Unpaid: khách chưa thanh toán.
- Authorized not captured: đã cấp phép nhưng chưa capture.
- Captured not settled: đã thu qua provider nhưng chưa payout.
- Settled not bank credited: provider báo payout nhưng ngân hàng chưa ghi có.
- Bank credited: tiền đã ghi có.
- Refund pending: đã yêu cầu hoàn tiền nhưng chưa hoàn tất.
- Chargeback disputed: đang tranh chấp, chưa có kết quả cuối.

### 5.5. Xử lý các trường hợp đặc biệt

- **Partial payment:** một đơn được thanh toán nhiều lần; cộng các capture hợp lệ theo PaymentID.
- **Split tender:** một đơn dùng nhiều phương thức; phân bổ từng phần theo tender.
- **One payment for multiple orders:** cần bridge allocation theo order, không nối trực tiếp gây nhân dòng.
- **Partial refund:** chỉ trừ số tiền refund thành công, không trừ toàn bộ giá trị đơn.
- **Cancellation after capture:** phải có refund/reversal event; không vừa trừ cancellation vừa trừ refund hai lần.
- **Chargeback:** phân biệt khoản đang dispute, khoản bị debit và khoản thắng tranh chấp được hoàn lại.
- **Voucher/loyalty points/gift card:** phân loại non-cash tender, không tự xem như tiền ngân hàng.
- **COD:** ghi nhận khi đơn vị thu hộ chuyển tiền, không phải khi đơn được giao.
- **Installment:** theo dõi số kỳ đã thu, số kỳ còn phải thu và phí tài trợ nếu có.
- **Foreign currency:** giữ amount gốc, currency, tỷ giá và amount quy đổi theo chính sách Finance.

## 6. Chốt ngày ghi nhận, cutoff và kỳ báo cáo

### 6.1. Mỗi sự kiện có ngày riêng

| Sự kiện | Trường ngày cần có |
|---|---|
| Đơn được xác nhận | OrderConfirmedAt |
| Thanh toán được capture | CapturedAt |
| Hoàn tiền thành công | RefundCompletedAt |
| Chargeback bị ghi nợ | ChargebackPostedAt |
| Provider tạo payout | PayoutCreatedAt |
| Settlement có hiệu lực | SettlementValueDate |
| Ngân hàng ghi có/ghi nợ | BankValueDate |
| Đối soát được xác nhận | ReconciledAt |

Không dùng CreatedAt chung cho mọi loại sự kiện nếu nghiệp vụ có các mốc khác nhau.

### 6.2. Timezone và cutoff

Yêu cầu phải chỉ rõ:

- Timezone chuẩn của báo cáo.
- Cutoff ngày và giờ.
- Ngày nghỉ/cuối tuần có ảnh hưởng lịch payout không.
- Bank value date hay transaction timestamp là ngày chính thức.
- Giao dịch đến muộn được đưa vào kỳ nào.
- Có restate kỳ cũ sau khi nhận late-arriving event không.

Nếu hệ thống nguồn lưu UTC nhưng Finance báo cáo theo giờ Việt Nam, chuyển đổi nhất quán trước khi phân nhóm ngày.

### 6.3. Kỳ mở và kỳ đã chốt

- Kỳ mở: dữ liệu còn có thể cập nhật do settlement, refund hoặc dispute đến muộn.
- Kỳ đã chốt: số liệu được xác nhận theo quy trình Finance.
- Restatement: điều chỉnh kỳ cũ có ghi nhận lý do, thời điểm và người duyệt.

Dashboard nên hiển thị Data Through Date, Last Refresh At và trạng thái kỳ.

## 7. Thu thập yêu cầu từ các bên liên quan

### 7.1. Buổi làm việc với Finance

Cần hỏi:

- Net cash được định nghĩa theo bank credit hay provider settlement?
- Phí nào được trừ?
- Reserve, rolling reserve và payout adjustment xử lý ra sao?
- Refund/chargeback được ghi theo ngày nào?
- Currency conversion và rounding theo chính sách nào?
- Đối soát với sao kê ở cấp payout hay transaction?
- Kỳ nào đã chốt và ai phê duyệt restatement?

### 7.2. Buổi làm việc với Sales Operations

Cần hỏi:

- Trạng thái nào được coi là booked?
- Đơn chờ thanh toán có nằm trong doanh số đặt hàng không?
- Hủy một phần được phân bổ theo line hay order?
- Discount, shipping, tax và voucher được lưu ở đâu?
- Đơn test, fraud, duplicate hoặc internal order có bị loại không?
- Một order có nhiều line, nhiều shipment hay nhiều payment không?

### 7.3. Buổi làm việc với Payment Operations

Cần hỏi:

- Gateway có những trạng thái payment nào?
- Payment attempt và capture được định danh bằng khóa nào?
- Một capture có thể được payout thành nhiều đợt không?
- Payout có thể gom nhiều order không?
- Fee và reserve nằm ở file nào?
- Refund, reversal và chargeback có mã tham chiếu tới payment gốc không?
- Giao dịch unmatched được xử lý theo quy trình nào?

### 7.4. Buổi làm việc với người dùng dashboard

Cần chốt:

- Người xem chính là ai?
- Mỗi ngày/tuần/tháng họ cần ra quyết định gì?
- Mức chi tiết nhỏ nhất cần drill tới đâu?
- Có cần xem dữ liệu theo từng khách hàng hoặc chỉ theo đơn?
- Ngưỡng nào cần cảnh báo?
- Ai nhận cảnh báo và SLA xử lý?
- Dashboard được refresh bao lâu một lần?
- Có cần xuất danh sách ngoại lệ không?

### 7.5. Mẫu ghi nhận yêu cầu

| Trường | Nội dung cần ghi |
|---|---|
| Requirement ID | Mã yêu cầu |
| Business Question | Câu hỏi cần trả lời |
| Decision/Action | Quyết định hoặc hành động |
| KPI | Chỉ số liên quan |
| Definition | Định nghĩa chính xác |
| Formula | Công thức và dấu |
| Grain | Cấp độ dữ liệu |
| Date Basis | Ngày ghi nhận |
| Dimensions | Chiều phân tích |
| Source | Hệ thống/bảng nguồn |
| Refresh | Tần suất và cutoff |
| Owner | Người chịu trách nhiệm |
| Acceptance Test | Điều kiện nghiệm thu |
| Priority | Must/Should/Could |

## 8. Nguồn dữ liệu và mô hình Power BI

### 8.1. Nguồn dữ liệu tối thiểu

| Nguồn | Trường quan trọng | Mục đích |
|---|---|---|
| Order Management | OrderID, line ID, status, confirmed date, amount, discount, tax, shipping | Booked order value |
| Payment Gateway | PaymentID, OrderID, event type, status, amount, currency, captured date | Capture và payment lifecycle |
| Refund System | RefundID, original PaymentID/OrderID, amount, status, completed date | Refund |
| Chargeback/Dispute | DisputeID, PaymentID, amount, status, posted date | Chargeback |
| Settlement/Payout | SettlementID, PaymentID, fee, reserve, adjustment, settlement date | Net settlement |
| Bank Statement | Bank transaction ID, payout reference, credited amount, value date | Tiền ngân hàng thực nhận |
| FX Reference | Currency, rate, rate date, rate type | Quy đổi tiền tệ |

Nếu thiếu khóa liên kết giữa OrderID, PaymentID, SettlementID và bank reference, dashboard vẫn có thể báo tổng nhưng không thể giải thích chính xác từng đơn. Phải hiển thị unmatched amount riêng.

### 8.2. Grain của các fact

| Fact | Grain gợi ý | Không được giả định |
|---|---|---|
| FactOrderLine | Một dòng SKU trong một đơn | OrderID không nhất thiết duy nhất ở line grain |
| FactPaymentEvent | Một sự kiện payment/authorization/capture/reversal | Một PaymentID có thể có nhiều event |
| FactRefund | Một lần refund hoặc refund line | Một đơn có thể refund nhiều lần |
| FactChargeback | Một dispute/chargeback event | Trạng thái dispute có thể thay đổi |
| FactSettlementLine | Một dòng thành phần trong payout/settlement của provider | Một payout chứa nhiều payment/order |
| FactBankStatementLine | Một dòng giao dịch ngân hàng đã ghi có/ghi nợ | Một bank line có thể gom nhiều payout |
| FactOrderCashAllocation | Một khoản bank impact được phân bổ cho một order/cohort | Allocation cần có quy tắc và tổng kiểm soát |

Ghi rõ grain trong data dictionary. Không gộp các fact khác grain vào một bảng phẳng bằng join nhiều-nhiều rồi SUM amount.

### 8.3. Mô hình quan hệ khái niệm

~~~mermaid
flowchart TD
    Date["DimDate / Date Roles"] --> Order["FactOrderLine"]
    Date --> Payment["FactPaymentEvent"]
    Date --> Refund["FactRefund"]
    Date --> Settlement["FactSettlementLine"]
    Date --> Bank["FactBankStatementLine"]
    OrderDim["DimOrder"] --> Order
    OrderDim --> Allocation["FactOrderCashAllocation"]
    PaymentDim["DimPayment"] --> Payment
    PaymentDim --> Refund
    PaymentDim --> Settlement
    Gateway["DimGateway"] --> Payment
    Gateway --> Settlement
    Currency["DimCurrency"] --> Order
    Currency --> Payment
    Currency --> Settlement
    Currency --> Bank
    Allocation --> OrderDim
    Allocation --> Settlement
    Allocation --> Bank
~~~

Đây là sơ đồ khái niệm. Trong Power BI, dùng dimension chung và các quan hệ rõ ràng; không nối trực tiếp các fact có nhiều dòng cho cùng OrderID/PaymentID. Allocation có thể tham chiếu cả settlement line để giải thích component và bank statement line để xác định tiền đã ghi có thực tế.

### 8.4. Bridge phân bổ tiền về đơn

Khi một payout chứa nhiều payment hoặc một payment thanh toán nhiều order, cần bảng allocation.

Một dòng FactOrderCashAllocation có thể gồm:

- OrderID.
- PaymentID.
- SettlementLineID.
- BankStatementLineID.
- AllocationEventType.
- AllocatedGrossAmount.
- AllocatedRefundAmount.
- AllocatedChargebackAmount.
- AllocatedFeeAmount.
- AllocatedReserveAmount.
- AllocatedNetCashAmount.
- AllocationRule.
- AllocationTimestamp.
- AllocationStatus.

Quy tắc phân bổ có thể dựa trên tham chiếu giao dịch trực tiếp, payment-to-order mapping hoặc tỷ lệ được Finance duyệt. Không phân bổ theo tỷ lệ tùy tiện chỉ để làm tổng khớp.

### 8.5. Tránh fan-out

Ví dụ một OrderID có 3 order lines, 2 payment events và 2 refund events. Join tất cả theo OrderID có thể tạo 3 × 2 × 2 = 12 dòng. Khi đó order amount, payment amount và refund amount bị nhân bản.

Cách làm:

1. Giữ fact theo grain riêng.
2. Dùng DimOrder và DimPayment làm điểm kết nối phù hợp.
3. Aggregate ở grain cần báo cáo trước khi kết hợp nếu cần.
4. Dùng bridge allocation có grain được định nghĩa.
5. Đối chiếu tổng trước/sau join.
6. Kiểm tra distinct event IDs và OrderID.

## 9. Thiết kế measure và logic DAX

### 9.1. Booked Order Value

Giả sử FactOrderLine đã có cột BookedOrderLineAmount sau khi áp dụng quy tắc discount, tax và shipping allocation:

~~~dax
Booked Order Value =
SUM ( FactOrderLine[BookedOrderLineAmount] )
~~~

Nếu tax hoặc shipping chưa phân bổ xuống line, cần measure ở order header hoặc bảng phân bổ riêng để không nhân amount theo số line.

### 9.2. Successful Captured Payments

~~~dax
Successful Captured Payments =
CALCULATE (
    SUM ( FactPaymentEvent[EventAmount] ),
    FactPaymentEvent[EventType] = "CAPTURE",
    FactPaymentEvent[EventStatus] = "SUCCEEDED"
)
~~~

Đảm bảo EventAmount có dấu và chỉ một capture thành công được tính. Authorization, retry thất bại và duplicate notification phải được loại theo event rule.

### 9.3. Net Cash Settled và Provider Net Settlement

Net Cash Settled lấy từ sao kê ngân hàng đã chuẩn hóa. Mỗi dòng có dấu theo tác động thực tế vào tài khoản:

~~~dax
Net Cash Settled =
SUM ( FactBankStatementLine[SignedBankAmount] )
~~~

Provider Net Settlement lấy từ settlement ledger của nhà cung cấp thanh toán:

~~~dax
Provider Net Settlement =
SUM ( FactSettlementLine[SignedSettlementAmount] )
~~~

Variance giữa hai nguồn:

~~~dax
Settlement-to-Bank Variance =
[Provider Net Settlement] - [Net Cash Settled]
~~~

Ở settlement ledger, ví dụ quy ước:

- Payout credit: dương.
- Refund debit: âm.
- Chargeback debit: âm.
- Payment fee: âm.
- Reserve held: âm.
- Reserve release: dương.
- Adjustment: theo dấu thực tế trên settlement ledger.

Không trừ lại fee, refund hoặc reserve khỏi Net Cash Settled nếu chúng đã được provider khấu trừ trước khi tạo bank credit. Không cộng một khoản vừa ở PaymentEvent vừa ở SettlementLine. Mỗi measure phải lấy từ đúng fact cho đúng câu hỏi.

### 9.4. Chênh lệch theo kỳ

~~~dax
Period Order-to-Cash Difference =
[Booked Order Value] - [Net Cash Settled]
~~~

Measure này chỉ có ý nghĩa khi dashboard ghi rõ Booked Order Value dùng ConfirmedDate còn Net Cash Settled dùng BankValueDate. Không diễn giải như khoản nợ theo từng đơn.

### 9.5. Tỷ lệ tiền thuần theo kỳ

~~~dax
Period Net Cash Ratio =
DIVIDE (
    [Net Cash Settled],
    [Booked Order Value]
)
~~~

Tỷ lệ có thể vượt 100% hoặc âm nếu payout/refund/adjustment của kỳ khác thường. Hiển thị chú giải về date basis và không áp ngưỡng 0–100% như một tỷ lệ chuyển đổi cohort.

### 9.6. Tiền thuần phân bổ theo cohort

Nếu FactOrderCashAllocation có AllocatedNetCashAmount và liên kết với DimOrder:

~~~dax
Net Cash Allocated to Orders =
SUM ( FactOrderCashAllocation[AllocatedNetCashAmount] )
~~~

AllocatedNetCashAmount phải đại diện cho bank impact đã được phân bổ về đơn, có tham chiếu BankStatementLineID hoặc quy tắc allocation được Finance phê duyệt. Tổng allocation theo bank statement line phải khớp amount của dòng ngân hàng trong phạm vi phân bổ; phần chưa xác định được giữ ở Unallocated Cash.

### 9.7. Cohort Cash Gap

~~~dax
Order Cohort Cash Gap =
[Booked Order Value] - [Net Cash Allocated to Orders]
~~~

Cả hai measure phải chịu cùng bộ lọc cohort OrderConfirmedDate. Nếu measure tiền dùng SettlementDate để chọn kỳ thay vì OrderConfirmedDate, kết quả không còn là cohort comparison.

### 9.8. Cohort Cash Conversion

~~~dax
Cohort Cash Conversion =
DIVIDE (
    [Net Cash Allocated to Orders],
    [Booked Order Value]
)
~~~

Có thể vượt 100% nếu overpayment hoặc allocation/adjustment; cần có rule xử lý trước khi coi là bất thường.

### 9.9. Outstanding Order Value

Measure này cần dựa trên balance theo order as-of date, không chỉ lấy booked value trừ một measure payment tổng. Một cách triển khai là lưu OrderOpenBalance theo snapshot hoặc tính từ event ledger đã chuẩn hóa.

Khái niệm:

**Outstanding = Eligible Amount Due - Successful Captures Allocated - Approved Non-cash Tender Allocated**

Cần trừ các khoản hủy/credit đã được phê duyệt và không trừ refund nếu refund là nghĩa vụ hoàn lại sau khi đã thu; refund cần hiển thị riêng trong cầu nối.

### 9.10. Quản lý Date Role

Nên có các vai trò ngày:

- Order Confirmed Date.
- Capture Date.
- Refund Date.
- Chargeback Posted Date.
- Settlement Date.
- Bank Credited Date.

Có thể dùng các date dimension riêng cho slicer độc lập, hoặc một DimDate với relationship inactive và measure dùng USERELATIONSHIP khi phù hợp. Không để một slicer OrderDate vô tình lọc settlement theo một ngày không đúng vai trò.

## 10. Thiết kế các trang dashboard

### 10.1. Trang 1 — Executive Overview

Mục đích: cho CFO/CEO thấy quy mô hai luồng, chênh lệch và trạng thái dữ liệu.

KPI:

- Booked Order Value.
- Net Cash Settled.
- Period Order-to-Cash Difference.
- Period Net Cash Ratio.
- Provider Net Settlement.
- Settlement-to-Bank Variance.
- Outstanding Order Value.
- Refund Amount.
- Chargeback Amount.
- Payment Fees.
- Unallocated Cash.

Visual:

- KPI cards với chú thích ngày ghi nhận.
- Trend line cho Booked Order Value và Net Cash Settled.
- Bar chart chênh lệch theo tuần/tháng.
- Waterfall tóm tắt các driver chính.
- Data freshness và reconciliation status.

Không đặt hai KPI cạnh nhau mà không nói rõ Order Date và Bank Settlement Date.

### 10.2. Trang 2 — Order-to-Cash Bridge

Mục đích: giải thích cầu nối từ booked value đến net cash theo cohort.

Visual:

- Waterfall: Booked → Pre-capture cancellations → Uncollected → Captured → Refunds → Chargebacks → Fees → Reserve → Provider Net Settlement → Settlement-to-Bank Variance → Bank Net Cash.
- Bảng giá trị theo từng thành phần.
- Tỷ lệ từng thành phần trên Booked Order Value.
- Bộ lọc cohort, kênh bán, gateway, region và currency.
- Tooltip giải thích định nghĩa và nguồn của từng thành phần.

Mọi bước trong waterfall phải có dấu và quy tắc loại trừ rõ. Nếu thành phần chưa có dữ liệu, hiển thị “Not available” thay vì 0.

### 10.3. Trang 3 — Order Cohort Conversion

Mục đích: xem đơn hàng chuyển thành tiền theo thời gian.

Visual:

- Cohort theo tuần/tháng xác nhận đơn.
- Cumulative captured cash theo ngày kể từ khi xác nhận.
- Cumulative net cash settled theo tuổi cohort.
- Outstanding balance theo cohort.
- Refund/chargeback theo cohort.
- Median/P90 thời gian từ Confirmed → Captured và Captured → Bank Credited.

Trang này giúp phân biệt cohort mới chưa đủ thời gian quyết toán với cohort cũ có tỷ lệ thu tiền kém.

### 10.4. Trang 4 — Payment and Settlement Operations

Mục đích: tìm giao dịch và payout cần xử lý.

Visual:

- Payment status funnel.
- Capture pending/failed.
- Captured not settled.
- Payout pending/overdue.
- Bank credited not reconciled.
- Unmatched settlement lines.
- Refund pending.
- Chargeback open/lost.
- Fee variance theo gateway.

Bảng ngoại lệ cần có PaymentID, OrderID, Gateway, Amount, Currency, EventDate, Status, Age, Owner và Next Action.

### 10.5. Trang 5 — Reconciliation and Data Quality

Mục đích: xác nhận dữ liệu có đủ điều kiện sử dụng.

Visual:

- Số dòng theo nguồn.
- Tổng amount theo nguồn.
- Matched/unmatched count và amount.
- Duplicate event IDs.
- Orphan PaymentID/OrderID.
- Payout-to-bank variance.
- Late-arriving transactions.
- Last refresh, data through date và batch status.

Không để người dùng hiểu một dashboard có số liệu hiển thị đồng nghĩa đã được Finance chứng nhận.

### 10.6. Điều hướng và drill-through

Đường dẫn phân tích gợi ý:

Company → Channel → Gateway → Settlement Batch → Settlement Line → Payment → Order → Order Line.

Chỉ cung cấp drill tới cấp chi tiết nếu người xem có quyền. Có thể tạo trang drill-through theo OrderID hoặc SettlementID và nút quay về trang tổng quan.

## 11. Bộ lọc, phân đoạn và trải nghiệm người dùng

### 11.1. Bộ lọc toàn cục

- Date range.
- Channel.
- Region.
- Gateway.
- Payment method.
- Currency.
- Order status.
- Payment status.
- Settlement status.
- Cohort month.
- Bank account nếu được phép xem.

Cần tránh bộ lọc toàn cục có ngữ nghĩa không rõ khi các measure dùng date role khác nhau. Nên đặt slicer riêng cho Order Date và Settlement Date nếu người dùng cần so sánh độc lập.

### 11.2. Phân đoạn hữu ích

- Card vs bank transfer vs wallet vs COD.
- Gateway/provider.
- Domestic vs cross-border.
- New vs returning customer nếu cần và được phép.
- Full vs partial payment.
- Refund reason.
- Chargeback reason.
- Settlement age bucket.
- Order age bucket.

### 11.3. Hiển thị định nghĩa tại chỗ

Mỗi KPI cần tooltip hoặc trang Metric Definitions ghi:

- Tên và định nghĩa.
- Công thức.
- Grain.
- Ngày ghi nhận.
- Nguồn dữ liệu.
- Khoản bao gồm/loại trừ.
- Currency.
- Ngày cập nhật.
- Owner.

Người xem phải biết “Net Cash Settled” nghĩa là tiền đã ghi có ngân hàng, không phải payment attempt.

## 12. Kiểm soát chất lượng và đối soát

### 12.1. Kiểm tra khóa và quan hệ

- OrderID/OrderLineID không null ở fact tương ứng.
- PaymentID duy nhất ở event grain kết hợp EventID.
- SettlementLineID duy nhất.
- RefundID và DisputeID có định danh ổn định.
- Payment-to-order mapping có thể truy vết.
- Không có event trùng do webhook retry.
- Unmatched amount được hiển thị riêng.

### 12.2. Kiểm tra trạng thái

Không cộng các trạng thái sau vào capture thành công:

- Initiated.
- Pending.
- Authorized only.
- Failed.
- Voided.
- Expired.

Chỉ cộng event CAPTURE có trạng thái SUCCEEDED theo quy tắc nguồn. Reversal, void và refund phải là event riêng với dấu và trạng thái rõ.

### 12.3. Đối soát settlement với ngân hàng

Một kiểm soát cơ bản:

**Provider Payout Amount - Bank Credited Amount = Settlement-to-Bank Variance**

Variance cần được giải thích bởi:

- Payout đang transit.
- Phí ngân hàng.
- FX conversion.
- Payout split/merge.
- Bank value date khác provider date.
- Giao dịch bị trả lại.
- Reference không khớp.
- Lỗi nạp dữ liệu.

Đối soát theo SettlementID, PayoutReference hoặc bank transaction reference. Không chỉ so tổng toàn tháng nếu cần tìm giao dịch cụ thể.

### 12.4. Kiểm tra double counting

- Không cộng capture amount và payout amount như hai lần tiền thu.
- Không trừ refund hai lần nếu settlement ledger đã ghi refund debit.
- Không vừa trừ cancellation vừa trừ refund cùng một khoản.
- Không nhân payment amount khi join với nhiều order lines.
- Không nhân settlement amount khi join với nhiều fee/refund lines.
- Không cộng nhiều currency trước khi quy đổi.
- Không dùng OrderID làm khóa duy nhất nếu order có nhiều line/event.

### 12.5. Kiểm tra tính đầy đủ

- Đủ file theo kỳ.
- Đủ event type.
- Đủ payout batch.
- Có data through timestamp.
- Không thiếu ngày hoặc gateway.
- Số event mới không giảm bất thường.
- Tỷ lệ unmatched trong ngưỡng được duyệt.
- Tất cả khoản điều chỉnh có source reference.

## 13. Yêu cầu refresh, bảo mật và vận hành

### 13.1. Refresh

Yêu cầu phải chốt:

- Tần suất refresh: intraday, daily hay weekly.
- Cutoff và timezone.
- SLA hoàn thành refresh.
- Thời gian chờ settlement.
- Cách nạp late-arriving events.
- Quy trình restate kỳ đã chốt.
- Ai theo dõi refresh failure.
- Ai phê duyệt publication.

### 13.2. Cảnh báo

Một số cảnh báo:

- Order cohort có outstanding quá ngưỡng ngày.
- Captured not settled vượt SLA.
- Payout không khớp bank statement.
- Refund pending quá hạn.
- Chargeback tăng bất thường.
- Unallocated cash vượt ngưỡng.
- Payment fee ratio tăng.
- Một gateway không có dữ liệu trong kỳ.
- Refresh hoàn tất nhưng reconciliation chưa đạt.

Mỗi cảnh báo cần severity, threshold, owner, recipient, due time và escalation rule.

### 13.3. Quyền truy cập

- CFO/Finance có thể xem số liệu tổng và chi tiết theo quyền.
- Payment Operations xem giao dịch và payout thuộc phạm vi.
- Sales Operations xem đơn hàng và trạng thái thu tiền cần xử lý.
- Customer Service chỉ xem thông tin cần thiết cho hỗ trợ.
- Không hiển thị thông tin thẻ, tài khoản nhạy cảm hoặc dữ liệu cá nhân không cần thiết.
- Dùng RLS nếu cần phân quyền theo region, business unit hoặc gateway.

Không đưa số tài khoản đầy đủ, dữ liệu thẻ hoặc credentials vào dashboard.

## 14. Tiêu chí nghiệm thu dashboard

### 14.1. Nghiệm thu định nghĩa

- [ ] Booked Order Value có trạng thái và công thức rõ.
- [ ] Net Cash Settled được định nghĩa theo bank impact.
- [ ] Captured Payments được tách khỏi Bank Settlement.
- [ ] Hủy trước capture và hủy sau capture được xử lý khác nhau.
- [ ] Refund, chargeback, fee và reserve có quy tắc dấu.
- [ ] Order date và settlement date được phân biệt.
- [ ] Period flow và order cohort có nhãn riêng.
- [ ] Currency, timezone và cutoff được duyệt.

### 14.2. Nghiệm thu mô hình và số liệu

- [ ] Grain từng fact được ghi rõ.
- [ ] Không có join nhiều-nhiều làm nhân amount.
- [ ] Payment-to-order allocation có rule và control.
- [ ] Tổng order value khớp hệ thống order.
- [ ] Tổng capture khớp gateway.
- [ ] Tổng settlement khớp provider statement.
- [ ] Net cash khớp bank credit sau các adjustment đã định nghĩa.
- [ ] Unmatched và unallocated được báo riêng.
- [ ] DAX measure dùng đúng date role.

### 14.3. Nghiệm thu trải nghiệm

- [ ] Có Executive Overview.
- [ ] Có Order-to-Cash Bridge.
- [ ] Có Cohort Conversion.
- [ ] Có Payment/Settlement Operations.
- [ ] Có Reconciliation/Data Quality.
- [ ] Có tooltip định nghĩa KPI.
- [ ] Bộ lọc hoạt động đúng theo date role.
- [ ] Drill-through có quyền phù hợp.
- [ ] Hiển thị Last Refresh và Data Through Date.
- [ ] Người dùng chủ chốt xác nhận dashboard trả lời đúng quyết định.

## 15. Mẫu biên bản chốt yêu cầu

Dùng mẫu sau trong buổi sign-off:

| Hạng mục | Giá trị cần chốt |
|---|---|
| Dashboard name | Order-to-Cash Variance |
| Business owner | CFO/Finance Lead |
| Product owner | BI Product Owner |
| Main question | Vì sao booked order value khác net cash settled? |
| Booked Order Value | Công thức, status và ConfirmedAt |
| Net Cash Settled | Bank impact, settlement/bank date và thành phần |
| Period comparison | Hai date basis riêng, có cảnh báo timing |
| Cohort comparison | OrderConfirmedDate và cash allocation tới cutoff |
| Refund/chargeback | Event status, date, amount sign |
| Fees/reserve | Loại phí, reserve held/released |
| Data sources | Order, Payment, Refund, Dispute, Settlement, Bank |
| Grain | Order line, payment event, settlement line, allocation |
| Refresh | Frequency, cutoff, timezone, SLA |
| Security | Audience, RLS, field restrictions |
| Exceptions | Unmatched, late, duplicate, pending |
| Acceptance | Control totals và business sign-off |
| Approvers | Finance, Sales Ops, Payment Ops, BI |

Không đánh dấu “Approved” khi một định nghĩa quan trọng còn chưa rõ. Ghi Open, owner và deadline cho từng quyết định chưa chốt.

## 16. Các lỗi yêu cầu thường gặp

| Lỗi | Hệ quả | Cách sửa |
|---|---|---|
| Gọi payment capture là tiền về ngân hàng | Đánh giá sai dòng tiền | Tách capture và bank settlement |
| Trừ booked sales tháng này cho bank cash tháng này rồi gọi là nợ | Trộn hai cohort | Hiển thị period flow và cohort riêng |
| Không chốt trạng thái booked | Mỗi bộ phận tính một kiểu | Duyệt status và timestamp |
| Không xác định discount/tax/shipping | Tổng đơn không khớp | Định nghĩa thành phần order value |
| Trừ cancellation và refund hai lần | Chênh lệch bị phóng đại | Phân biệt cancel trước/sau capture |
| Gộp fee với refund | Không giải thích được driver | Tách từng component |
| Bỏ reserve/hold | Net cash không khớp bank | Thêm reserve held/released |
| Join mọi fact theo OrderID | Nhân amount | Giữ grain riêng và dùng allocation bridge |
| Phân bổ payout tùy tiện | Cohort gap giả | Dùng reference hoặc rule được Finance duyệt |
| Gộp nhiều currency | Tổng tiền vô nghĩa | Quy đổi theo policy |
| Không hiển thị unmatched cash | Che giấu vấn đề mapping | Tạo exception view |
| Chỉ kiểm tra tổng tháng | Không tìm được dòng sai | Đối soát theo payout/payment/order |

## 17. Bài tập thực hành

Một doanh nghiệp bán hàng đa kênh muốn xây dashboard Power BI giải thích chênh lệch giữa doanh số đặt hàng và tiền thuần. Finance xác nhận tiền thuần là số tiền settlement được phân bổ cho cohort và ghi nhận theo bank impact sau refund, chargeback, fees và reserve. Dữ liệu dưới đây là ví dụ giả định của một cohort, đã được phân bổ về cùng các đơn và cùng ngày chốt.

### Bài 1 — Chốt định nghĩa KPI

Viết định nghĩa cho Booked Order Value, Successful Captured Payments, Net Cash Settled, Period Difference và Cohort Cash Gap. Nêu date basis và grain cho từng chỉ số.

### Bài 2 — Phân biệt hai cách so sánh

Trong tháng, Booked Order Value là 3,0 tỷ VND và Net Cash Settled theo Bank Date là 2,6 tỷ VND. Giải thích vì sao chênh lệch 0,4 tỷ không mặc nhiên là khoản khách chưa trả. Nêu dữ liệu cần để tính cohort gap.

### Bài 3 — Tính cầu nối

Dùng số liệu:
- Booked Order Value: 3.000.000 VND.
- Hủy trước capture: 200.000 VND.
- Uncollected balance: 250.000 VND.
- Refund: 120.000 VND.
- Chargeback debit: 30.000 VND.
- Payment fees: 45.000 VND.
- Reserve held: 20.000 VND.
- Reserve released: 10.000 VND.

Tính Gross Captured, Net Cash Settled và Cohort Cash Gap.

### Bài 4 — Xử lý partial payment và refund

Một order trị giá 1.000.000 VND có hai lần capture 600.000 và 400.000; sau đó refund 150.000. Nêu số capture, số refund và số tiền sau refund trước khi tính phí/settlement. Giải thích vì sao không được cộng Order Value hai lần theo số payment event.

### Bài 5 — Xác định grain và quan hệ

Một order có 3 order lines, 2 payment events và 2 refund events. Nếu join trực tiếp cả ba fact theo OrderID, có nguy cơ gì? Đề xuất mô hình dữ liệu để tránh fan-out.

### Bài 6 — Đề xuất dashboard

Thiết kế 4 trang dashboard cho lãnh đạo, Finance, Payment Operations và BI. Với mỗi trang, nêu KPI, visual, filter và exception cần có.

### Bài 7 — Chốt ngày ghi nhận

Nêu cách xử lý một order được xác nhận ngày 30/12, capture ngày 31/12, provider payout ngày 02/01 và ngân hàng ghi có ngày 03/01. KPI nào ghi nhận vào kỳ nào?

### Bài 8 — Viết tiêu chí nghiệm thu

Đề xuất ít nhất tám tiêu chí để xác nhận dashboard giải thích được chênh lệch, không nhân bản giao dịch và có thể đối soát với hệ thống nguồn.

## 18. Gợi ý tự đối chiếu

### Bài 1

- Booked Order Value: tổng giá trị đơn ở trạng thái Confirmed theo ConfirmedAt, grain order hoặc order line đã phân bổ amount nhất quán.
- Successful Captured Payments: tổng capture thành công theo CapturedAt, grain payment event.
- Net Cash Settled: tổng số tiền ngân hàng ghi có/ghi nợ có dấu theo BankValueDate, grain bank statement line.
- Provider Net Settlement: tổng settlement components có dấu theo ProviderSettlementDate, grain settlement line.
- Period Difference: Booked Order Value theo Order Date trừ Net Cash Settled theo Bank Value Date.
- Cohort Cash Gap: giá trị đơn của cohort trừ net cash đã phân bổ về chính cohort tới cutoff.

### Bài 2

Chênh lệch 0,4 tỷ chỉ là chênh lệch giữa hai luồng phát sinh trong tháng. Bank cash có thể thuộc đơn tháng trước; đơn tháng này có thể chưa được payout. Để tính cohort gap cần OrderID, PaymentID, capture/refund/chargeback events, settlement lines, bank references, allocation rules và cutoff.

### Bài 3

- Eligible Order Value = 3.000.000 − 200.000 = 2.800.000 VND.
- Approved Non-cash Tender = 0 VND, nên Cash-Eligible Amount = 2.800.000 VND.
- Gross Captured = 2.800.000 − 250.000 = 2.550.000 VND.
- Provider Net Settlement = 2.550.000 − 120.000 − 30.000 − 45.000 − 20.000 + 10.000 = 2.345.000 VND.
- Net Cash Settled phân bổ về cohort = 2.345.000 VND theo bank statement; giả định khớp Provider Net Settlement nên variance bằng 0.
- Cohort Cash Gap = 3.000.000 − 2.345.000 = 655.000 VND.

Kiểm tra tổng các driver chênh lệch: 200.000 + 250.000 + 120.000 + 30.000 + 45.000 + 20.000 − 10.000 = 655.000 VND.

### Bài 4

- Successful Captured Payments = 600.000 + 400.000 = 1.000.000 VND.
- Refund thành công = 150.000 VND.
- Số tiền còn lại sau refund, trước phí/settlement = 850.000 VND.

Order Value chỉ được ghi một lần ở grain order hoặc cộng các order lines một lần. Hai payment events là hai sự kiện thu tiền, không phải hai đơn hàng.

### Bài 5

Join trực tiếp có thể tạo 3 × 2 × 2 = 12 dòng, làm nhân bản order amount, payment amount và refund amount. Nên giữ FactOrderLine, FactPaymentEvent và FactRefund riêng; dùng DimOrder/DimPayment và bridge allocation có grain rõ để phân bổ tiền về đơn.

### Bài 6

Một thiết kế phù hợp:

| Trang | KPI | Visual | Exception |
|---|---|---|---|
| Executive Overview | Booked, Net Cash, Period Gap, Cash Ratio | KPI cards, trend, waterfall | Gap tăng bất thường |
| Order-to-Cash Bridge | Cancel, Uncollected, Refund, Chargeback, Fee, Reserve | Waterfall và bảng driver | Driver chưa phân bổ |
| Cohort Conversion | Cohort Gap, Cash Conversion, Outstanding, days-to-cash | Cohort matrix, cumulative line | Cohort quá hạn |
| Payment & Reconciliation | Captured, Payout, Bank Credit, Unmatched | Funnel, aging table, variance chart | Payout mismatch, refund pending |

Các trang đều cần date basis, gateway, channel, currency và data freshness phù hợp.

### Bài 7

- Order Booked Value: ghi vào kỳ tháng 12 theo ConfirmedAt ngày 30/12.
- Successful Captured Payments: ghi vào kỳ tháng 12 theo CapturedAt ngày 31/12.
- Provider payout: ghi nhận theo ngày payout/settlement 02/01 nếu measure theo provider settlement.
- Net Cash Settled theo bank credit: ghi vào kỳ tháng 1 ngày 03/01.

Nếu dashboard cohort tháng 12, khoản tiền có thể được phân bổ về cohort tháng 12 khi đã ghi có, nhưng cần hiển thị cutoff và trạng thái chưa quyết toán tại cuối tháng 12. Không restate kỳ chỉ bằng cách đổi date basis.

### Bài 8

Các tiêu chí có thể gồm:

1. Finance đã duyệt định nghĩa Booked Order Value và Net Cash Settled.
2. Capture được tách khỏi settlement/bank credit.
3. Order Date và Bank Date được dùng đúng vai trò.
4. Period flow và cohort comparison có nhãn riêng.
5. Cầu nối gồm cancellation, outstanding, refund, chargeback, fee và reserve.
6. Grain từng fact và khóa liên kết được tài liệu hóa.
7. Không có fan-out hoặc duplicate event.
8. Tổng order khớp Order Management.
9. Tổng capture khớp Payment Gateway.
10. Payout và bank credit được đối soát.
11. Unmatched/unallocated cash được hiển thị.
12. Refresh timestamp, cutoff, currency và trạng thái dữ liệu được công bố.
13. RLS và quyền xem chi tiết được kiểm tra.
14. Người dùng chủ chốt ký xác nhận dashboard hỗ trợ quyết định.

**Ghi nhớ:** Chênh lệch giữa doanh số đặt hàng và tiền thuần chỉ có thể giải thích đúng khi định nghĩa, grain và ngày ghi nhận được chốt trước. So sánh theo kỳ mô tả hai luồng phát sinh; phân tích cohort giải thích các đơn đã chuyển thành tiền đến đâu; đối soát settlement xác nhận tiền provider chuyển có khớp ngân hàng hay không. Dashboard cần tách ba góc nhìn, phân rã driver và giữ riêng các khoản chưa ghép được để người dùng hành động trên bằng chứng.

