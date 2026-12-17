# Làm rõ vì sao doanh số đặt hàng tăng trong khi tiền thực thu giảm

## Mục tiêu học tập

Sau dự án tổng hợp này, người học có thể:

1. Chuyển một câu hỏi kinh doanh mơ hồ thành các câu hỏi phân tích có thể kiểm chứng.
2. Phân biệt **booking value/GMV**, doanh thu kế toán, công nợ phải thu, tiền khách thanh toán, tiền đối soát về ngân hàng và dòng tiền ròng.
3. Đối chiếu số liệu theo **booking cohort** và theo **ngày tiền thực sự được ghi nhận**, tránh so sánh sai kỳ.
4. Xây dựng waterfall từ booking đến cash: booking, cancellation/credit note, payment, settlement lag, refund, fee và receivable.
5. Phân rã thay đổi theo payment method, channel, market, customer type và booking age.
6. Kiểm tra data quality, grain, duplicate, missingness, timezone, late-arriving events và source reconciliation.
7. Dùng SQL để tạo các bảng cohort, settlement và accounts-receivable đúng grain.
8. Dùng Python/pandas hoặc base R để tái lập các phép tính và kiểm tra giả thuyết.
9. Phân biệt nguyên nhân đã được dữ liệu xác nhận với giả thuyết cần điều tra hoặc thử nghiệm.
10. Viết executive summary, đề xuất hành động và monitoring plan có owner, threshold và thời điểm review.

Bài thuộc chương **Dự án tổng hợp Data Analyst** của dịch vụ **DATA_ANALYTICS**. Dịch vụ chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu, sử dụng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ.

> **Nguyên tắc:** Booking tăng không đồng nghĩa tiền đã về ngân hàng tăng. Một booking có thể mới là cam kết/đơn hàng, chưa thanh toán; tiền có thể đến sau, bị hoàn lại, bị giữ tại payment provider hoặc đang chờ đối soát. Trước khi tìm nguyên nhân, phải định nghĩa đúng từng đại lượng và so sánh trên cùng một cơ sở thời gian.

**Dữ liệu trong bài:** Toàn bộ tên doanh nghiệp, dữ liệu và con số dưới đây là fixture giả định phục vụ học tập, không phải dữ liệu thực. Không có PRACTICE_CONTEXT bổ sung; SPECIAL_NOTE được giao là rỗng. Đơn vị tiền trong các bảng là **tỷ VND**, trừ khi ghi khác.

## 1. Bối cảnh và câu hỏi quyết định

Một nền tảng đặt dịch vụ báo cáo:

- Giá trị booking xác nhận trong tháng 9 cao hơn tháng 8.
- Báo cáo ngân quỹ lại cho thấy tiền khách thanh toán/được ghi nhận giảm.
- Finance lo ngại công nợ phải thu đang tăng.
- Growth cho rằng số đơn tăng chứng tỏ kinh doanh đang tốt lên.
- Operations nghi ngờ thay đổi payment method làm chậm settlement.

Lãnh đạo hỏi:

> “Vì sao doanh số đặt hàng tăng trong khi tiền thực thu giảm? Đây là vấn đề tăng trưởng, thu tiền, đối soát hay chất lượng dữ liệu; và chúng ta nên làm gì?”

Không nên bắt đầu bằng một dashboard chỉ có hai đường doanh số và cash. Cần làm rõ:

1. **Booking value có tăng thật không?** Có phải do số booking, average order value, price/mix hay duplicate?
2. **Tiền thực thu đang được đo thế nào?** Cash customer payment, payment provider settlement hay bank credit sau fees/refunds?
3. **Khoản phải thu tăng ở đâu?** Theo booking cohort, payment method, merchant, market hay tuổi công nợ?
4. **Cash bị chậm hay bị mất?** Tiền đến sau 7 ngày nhưng đến trong 30 ngày, hay cuối cùng vẫn chưa thu được?
5. **Có vấn đề vận hành hoặc rủi ro?** Payment failure, dispute, refund, cancellation, provider reserve, reconciliation gap hay fraud?
6. **Quyết định nào cần đưa ra?** Sửa dữ liệu, đổi payment routing, điều khoản thanh toán, quy trình thu hồi công nợ hay kế hoạch dòng tiền?

## 2. Chốt định nghĩa trước khi truy vấn

### 2.1. Những đại lượng không được đánh đồng

| Thuật ngữ | Định nghĩa dùng trong bài | Không đồng nghĩa với |
| --- | --- | --- |
| Gross booking value (GBV) | Giá trị booking được xác nhận trong kỳ, trước cancellation/credit note | Tiền đã thu, doanh thu kế toán |
| Cancellation/credit note | Giá trị booking bị hủy/ghi giảm theo policy | Refund cash đã trả trong kỳ |
| Net booking obligation | GBV trừ cancellation/credit note đã ghi nhận | Cash collected |
| Customer payment | Tiền khách thanh toán qua payment channel | Tiền đã vào bank account của doanh nghiệp |
| Provider settlement | Tiền payment provider chuyển/đối soát cho doanh nghiệp | Gross customer payment |
| Bank cash receipt | Tiền ghi có thực tế theo bank value date, theo định nghĩa báo cáo | Booking value, invoice value |
| Accounts receivable (AR) | Giá trị còn phải thu theo sổ phụ/ledger và policy kế toán | Tất cả booking chưa có event payment |
| Refund | Tiền hoàn lại cho khách | Credit note hoặc cancellation entry |
| Payment fee/reserve | Phí xử lý hoặc khoản provider giữ lại | Cancellation |
| Recognized revenue | Doanh thu ghi nhận theo accounting policy và nghĩa vụ thực hiện | GBV hoặc cash receipt |

Một nền tảng có thể thu tiền thay cho nhà cung cấp, giữ tiền hộ, ghi nhận commission hoặc ghi nhận doanh thu khi dịch vụ hoàn thành. Vì vậy **cash flow, GMV, revenue và net revenue có thể khác nhau đáng kể**. Bài này dùng GBV và cash/AR để chẩn đoán vận hành; không tự suy ra doanh thu kế toán.

### 2.2. Hai trục thời gian phải tách riêng

**Booking cohort view:** gom booking theo ngày/tháng booking được xác nhận, rồi theo dõi cùng booking đó đã thu bao nhiêu sau 7 ngày, 30 ngày hoặc 60 ngày.

**Cash posting view:** gom tiền theo ngày ngân hàng ghi có hoặc ngày settlement được policy quy định, bất kể booking gốc thuộc tháng nào.

Ví dụ, tiền thu trong tháng 9 có thể đến từ booking tháng 8; ngược lại, booking tháng 9 có thể được thu trong tháng 10. Do đó không lấy “GBV tháng 9” chia thẳng cho “cash vào bank tháng 9” rồi gọi đó là collection rate của cohort tháng 9.

### 2.3. Metric contract

| Metric | Grain | Event date | Công thức |
| --- | --- | --- | --- |
| GBV | Một booking canonical | confirmed_at | Tổng giá trị booking xác nhận |
| Net booking obligation | Một booking canonical | confirmed/cancellation effective date | GBV − credit note/cancellation value |
| Cohort collection D7 | Một booking cohort | payment received/settled theo policy | Cash gắn với cohort trong 7 ngày / net obligation cohort |
| Cohort collection D30 | Một booking cohort | Payment/settlement trong 30 ngày | Cash gắn với cohort trong 30 ngày / net obligation cohort |
| Cash by bank month | Một bank transaction/settlement | bank_value_date | Tổng cash inflow ghi có trong tháng, theo định nghĩa gross/net đã chốt |
| Closing AR | Một open receivable/invoice line | As-of cutoff | Opening AR + new receivables − credit notes − applied cash ± adjustments |
| Refund outflow | Một refund transaction | refund_paid_at/bank date | Tổng tiền hoàn thực trả |

Mỗi metric cần nêu currency, timezone, tax treatment, fee/refund handling, status mapping, source snapshot và policy version. Nếu Finance định nghĩa cash “net bank settlement” còn Analytics dùng “gross customer payments”, hai báo cáo sẽ không thể so sánh cho đến khi thống nhất.

## 3. Bộ dữ liệu tổng hợp của dự án

### 3.1. Monthly booking and cash headline

Hai tháng trong fixture:

| Metric (tỷ VND) | Tháng 8 | Tháng 9 | Thay đổi |
| --- | ---: | ---: | ---: |
| Gross booking value confirmed | **10,0** | **12,0** | **+20,0%** |
| Cancellation/credit notes | 0,5 | 0,6 | +0,1 |
| Net new booking obligations | **9,5** | **11,4** | **+20,0%** |
| Customer cash applied to receivables by settlement date | **8,9** | **7,0** | **−21,35%** |

Booking value tăng 2,0 tỷ, nhưng cash thu theo settlement date giảm 1,9 tỷ. Hai số này được gom theo **hai event dates khác nhau**; không thể tự suy rằng 1,9 tỷ là khoản phải thu của riêng booking tháng 9.

Trong fixture, cash 8,9/7,0 tỷ là **customer cash đã được ghi nhận và applied vào receivables theo settlement date**, gom tất cả booking cohorts. Nó không nhất thiết bằng bank credit ròng sau provider fees, reserves, refunds hoặc FX. Bank statement phải được đối chiếu riêng. Cohort D7 ở mục 3.3 chỉ đo cash gắn với booking cohort trong 7 ngày đầu; vì scope và time basis khác nhau nên không được ép hai bảng phải bằng nhau.

### 3.2. Accounts receivable roll-forward

Fixture giả định cash applied ở bảng trên là gross customer cash được dùng để giảm receivable; refunds/fees/reserves được theo dõi ở các ledger riêng, không trừ thêm vào công thức này.

| AR roll-forward (tỷ VND) | Tháng 8 | Tháng 9 |
| --- | ---: | ---: |
| Opening receivables | 2,0 | 2,6 |
| Gross booking obligations/invoices added | +10,0 | +12,0 |
| Cancellation/credit notes applied | −0,5 | −0,6 |
| Customer cash applied | −8,9 | −7,0 |
| **Closing receivables** | **2,6** | **7,0** |

Kiểm tra:

\[
AR_{close}=AR_{open}+NewObligations-CreditNotes-CashApplied.
\]

Tháng 8: \(2,0+10,0-0,5-8,9=2,6\).

Tháng 9: \(2,6+12,0-0,6-7,0=7,0\).

Closing AR tăng từ 2,6 lên 7,0 tỷ (**+4,4 tỷ**). Đây là dấu hiệu cần phân tích tuổi nợ, khả năng thu hồi và tính hợp lệ của ledger. Không tự gọi toàn bộ AR là nợ xấu; có khoản chưa đến hạn hoặc provider settlement đang trong SLA.

### 3.3. Booking cohort collection

Để so sánh tốc độ thu tiền công bằng hơn, theo dõi cùng booking cohort sau những cửa sổ đã đủ trưởng thành:

| Booking cohort | Net obligation | Cash collected D7 | Cash collected D30 | Open at D30 |
| --- | ---: | ---: | ---: | ---: |
| Tháng 8 | 9,5 | **8,4** | **9,2** | 0,3 |
| Tháng 9 | 11,4 | **7,2** | **10,8** | 0,6 |

Collection rate D7:

- Tháng 8: \(8,4/9,5=\boxed{88,42\%}\).
- Tháng 9: \(7,2/11,4=\boxed{63,16\%}\).

Collection rate D30:

- Tháng 8: \(9,2/9,5=\boxed{96,84\%}\).
- Tháng 9: \(10,8/11,4=\boxed{94,74\%}\).

Trong fixture, chênh lệch lớn ở D7 thu hẹp rõ ở D30. Điều này gợi ý **cash timing/settlement delay** là một giả thuyết quan trọng; không chứng minh toàn bộ khoản còn lại sẽ được thu về. Open balance D30 vẫn cao gấp đôi: 0,6 tỷ so với 0,3 tỷ.

Chỉ so D7/D30 nếu cả hai cohorts đều đủ follow-up, event watermark đạt, cùng cách tính cửa sổ và cùng policy ghi nhận. Cohort chưa đủ tuổi phải được gắn nhãn **immature/provisional**, không coi cash chưa đến là default.

### 3.4. Cơ cấu theo payment method

Net obligation được phân theo phương thức thanh toán:

| Cohort | Payment method | Net obligation | Cash D7 | Cash D30 |
| --- | --- | ---: | ---: | ---: |
| Aug | Direct/card | 6,0 | 5,7 | 5,85 |
| Aug | Pay-later/provider | 3,5 | 2,7 | 3,35 |
| Sep | Direct/card | 4,0 | 3,8 | 3,90 |
| Sep | Pay-later/provider | 7,4 | 3,4 | 6,90 |

Đối chiếu:

- August D7: \(5,7+2,7=8,4\); D30: \(5,85+3,35=9,2\).
- September D7: \(3,8+3,4=7,2\); D30: \(3,90+6,90=10,8\).

Payment mix:

| Cohort | Direct share | Pay-later share |
| --- | ---: | ---: |
| Aug | \(6,0/9,5=\) **63,16%** | **36,84%** |
| Sep | \(4,0/11,4=\) **35,09%** | **64,91%** |

Pay-later share tăng gần 28,1 điểm phần trăm. Direct D7 collection rate vẫn là 95% ở cả hai cohort; pay-later D7 giảm từ \(2,7/3,5=77,14\%\) xuống \(3,4/7,4=45,95\%\). Pay-later D30 vẫn thu được lần lượt 95,71% và 93,24%.

Các con số gợi ý hai yếu tố cùng xuất hiện: **mix chuyển sang pay-later** và **cash của pay-later đến chậm hơn trong 7 ngày đầu**. Chưa đủ để kết luận provider thay đổi SLA hoặc có lỗi; cần kiểm tra settlement terms, ngày cuối tuần, provider reserves, failed payment, batch cutoffs và bank posting.

## 4. Cây giả thuyết: cash giảm vì đâu?

### 4.1. Nhóm giả thuyết có thể kiểm chứng

| Nhóm | Giả thuyết | Dấu hiệu cần tìm |
| --- | --- | --- |
| Booking measurement | Booking tăng do duplicate, status mapping hoặc giá trị booking ghi sai | Duplicate booking IDs, backfill, currency/status changes |
| Volume/value mix | Booking count/AOV hoặc market/category mix đổi | Bookings, AOV, price, category, market decomposition |
| Payment mix | Tỷ trọng pay-later/provider tăng | Share theo payment method và cohort |
| Collection timing | Settlement đến chậm hơn dù cuối cùng vẫn thu | D7 thấp, D30 phục hồi; days-to-settlement tăng |
| Payment failure | Nhiều payment fail/decline hoặc retry không thành công | Attempt success, decline codes, retry rate |
| Provider settlement | Provider thay SLA, reserve, payout schedule hoặc batch cutoff | Provider statements, settlement IDs, reserve balance |
| Cancellation/refund | Hủy/hoàn tăng hoặc diễn ra muộn | Cancellation rate, refund paid date/reason |
| AR quality | Khoản phải thu quá hạn hoặc khó thu tăng | Aging buckets, overdue rate, dispute/default |
| Reconciliation | Payment/settlement/bank transactions không match | Unmatched amounts, duplicate/missing references |
| Calendar effects | Weekend, holiday, month-end làm lệch ngày ghi nhận | Bank value date, timezone, weekday/holiday |
| Accounting policy | Revenue/cash report đổi logic hoặc scope | Metric definitions, chart of accounts, report versions |

### 4.2. Sơ đồ phân tích

~~~mermaid
flowchart TD
    Q["Booking value tăng, cash ghi nhận giảm"] --> A["Xác minh metric và source"]
    A --> B{"GBV/booking có hợp lệ?"}
    B -- "Không" --> B1["Sửa status, duplicate, currency, grain"]
    B -- "Có" --> C["Reconcile booking → obligation → payment → settlement → bank"]
    C --> D{"Cash đang chậm hay thiếu?"}
    D -- "Chậm" --> E["Cohort D7/D30, days-to-cash, provider SLA"]
    D -- "Thiếu" --> F["Failure, dispute, cancellation, refund, overdue AR"]
    E --> G["Phân rã payment mix / channel / market"]
    F --> G
    G --> H["Đánh giá cash impact, risk và owner"]
    H --> I["Khuyến nghị + monitoring + review"]
~~~

### 4.3. Thứ tự kiểm tra hợp lý

1. **Định nghĩa và nguồn:** có thay đổi metric, event date, currency, status hay report scope không?
2. **Reconciliation:** booking value có nối được tới invoice/receivable, payment, provider settlement và bank statement không?
3. **Timing:** tiền đã đến sau cửa sổ D7 chưa? D30/D60 có phục hồi không?
4. **Composition:** payment method, market, merchant, customer type hoặc booking value mix có đổi không?
5. **Failure/loss:** payment failure, cancellation, refund, dispute, reserve hoặc overdue có tăng không?
6. **Action:** thay đổi nào thuộc Product, Finance, Operations, provider hoặc Data Engineering?

Không bắt đầu bằng việc kết luận provider “giữ tiền” chỉ vì D7 cash thấp. Cần xem SLA, settlement file và bank value date.

## 5. Phân rã cash D7: volume/mix và collection performance

### 5.1. Counterfactual theo tỷ lệ thu tiền cũ

Ta thử một phép phân rã số học:

> Nếu net obligation tháng 9 theo từng payment method vẫn được thu trong 7 ngày với **tỷ lệ D7 của tháng 8**, cash D7 của cohort tháng 9 sẽ là bao nhiêu?

Direct/card tháng 9:

\[
4{,}0\times\frac{5{,}7}{6{,}0}
=4{,}0\times95\%
=3{,}8.
\]

Pay-later tháng 9 theo rate tháng 8:

\[
7{,}4\times\frac{2{,}7}{3{,}5}
\approx7{,}4\times77{,}14\%
\approx5{,}709.
\]

Tổng cash D7 counterfactual:

\[
3{,}8+5{,}709=\boxed{9{,}509\text{ tỷ VND}}.
\]

Cash D7 thực tế tháng 9 là **7,2 tỷ**, thấp hơn counterfactual khoảng:

\[
7{,}2-9{,}509=\boxed{-2{,}309\text{ tỷ VND}}.
\]

### 5.2. Waterfall theo thứ tự thay thế

| Bước | Cash D7 (tỷ VND) | Thay đổi |
| --- | ---: | ---: |
| Tháng 8 thực tế | 8,400 | — |
| Tháng 9 obligation/mix nhưng giữ channel rates tháng 8 | 9,509 | **+1,109** |
| Tháng 9 thực tế, rate theo từng channel | 7,200 | **−2,309** |
| **Tổng chênh lệch** | **−1,200** | **−1,200** |

Theo cách phân rã tuần tự này:

- Volume và payment-method mix tháng 9, nếu giữ collection rates cũ, sẽ nâng cash D7 khoảng **1,109 tỷ**.
- Collection rate trong channel thay đổi làm hụt khoảng **2,309 tỷ** so với counterfactual.
- Kết quả ròng: cash D7 giảm **1,2 tỷ**.

Phép phân rã phụ thuộc thứ tự thay thế và reference rates; đây là **decomposition kế toán/mô tả**, không phải causal attribution. Đặc biệt, channel rate có thể đổi do SLA, calendar, user mix bên trong channel, provider operations hoặc measurement.

### 5.3. Phân rã sâu hơn trong pay-later

| Chỉ số pay-later | Aug | Sep |
| --- | ---: | ---: |
| Net obligation | 3,5 tỷ | 7,4 tỷ |
| Cash D7 | 2,7 tỷ | 3,4 tỷ |
| D7 collection rate | 77,14% | 45,95% |
| Cash D30 | 3,35 tỷ | 6,90 tỷ |
| D30 collection rate | 95,71% | 93,24% |

Điểm đáng chú ý: pay-later volume hơn gấp đôi nhưng cash D7 chỉ tăng 0,7 tỷ. Đến D30, cash tăng lên 6,9 tỷ, gần net obligation 7,4 tỷ. Mẫu hình phù hợp với giả thuyết **settlement/collection lag tăng**, song chưa đủ để phân biệt:

- provider thực sự đổi payout SLA;
- booking/pay-later contract có kỳ hạn dài hơn;
- tháng 9 có nhiều booking cuối tháng;
- cuối tuần/ngày lễ làm bank posting lùi ngày;
- provider reserve hoặc dispute tăng;
- event/payment ledger ghi nhận khác thời điểm.

### 5.4. Phân biệt timing với credit loss

Một khoản chưa thu ở D7 có thể:

1. Thu đủ ở D30/D60: chủ yếu là timing.
2. Thu một phần rồi quá hạn: collection risk.
3. Bị dispute/chargeback: rủi ro mất tiền và phí.
4. Bị hủy/credit note trước settlement: giảm obligation.
5. Đã thu nhưng bank/provider chưa settle: settlement receivable.
6. Đã settle nhưng không match bank transaction: reconciliation exception.

Phải theo dõi **aging và ultimate collection**, không dùng một snapshot D7 để gọi là bad debt.

## 6. Waterfall từ booking đến bank cash

### 6.1. Các mốc tài chính và vận hành

~~~mermaid
flowchart LR
    A["Booking confirmed / GBV"] --> B["Invoice or payable obligation"]
    B --> C["Customer payment attempt"]
    C --> D["Payment captured"]
    D --> E["Provider settlement"]
    E --> F["Bank value date"]
    B --> G["Cancellation / credit note"]
    D --> H["Refund / chargeback"]
    E --> I["Provider fee / reserve"]
    F --> J["Bank reconciliation"]
~~~

Một booking có thể:

- được xác nhận nhưng chưa tới hạn thanh toán;
- đã payment captured nhưng provider chưa payout;
- provider đã payout nhưng bank posting rơi vào tháng sau;
- bị refund/chargeback sau khi đã thu;
- có nhiều payment attempts nhưng chỉ một capture;
- được thanh toán một phần hoặc split qua nhiều phương thức.

Do đó cần event lifecycle và amount state, không chỉ một cột paid true/false.

### 6.2. Cash bridge cần tách gross, net và timing

Một bank cash bridge tổng quát có thể viết:

\[
\begin{aligned}
BankCashNet={}&CustomerSettlements\\
&-RefundsPaid\\
&-ProviderFees\\
&-Chargebacks/Disputes\\
&-OtherBankDeductions\\
&\pm Timing/FX/ReconcilingItems.
\end{aligned}
\]

Provider reserves có thể là khoản giữ lại/receivable, không phải fee; phải phân loại theo hợp đồng và accounting policy. FX difference có thể tạo chênh lệch giữa amount thanh toán và amount ngân hàng ghi có. Không gộp mọi chênh lệch vào “phí”.

### 6.3. AR roll-forward và aging

Từ fixture:

- AR đầu tháng 9: 2,6 tỷ.
- New gross obligations: 12,0 tỷ.
- Credit notes: 0,6 tỷ.
- Cash applied: 7,0 tỷ.
- AR cuối tháng: 7,0 tỷ.

Nhưng closing AR cần chia:

| Aging bucket | Ý nghĩa | Hành động |
| --- | --- | --- |
| Not due | Chưa tới hạn theo payment terms | Theo dõi theo SLA |
| 1–7 days overdue | Quá hạn ngắn | Nhắc thanh toán/kiểm tra settlement |
| 8–30 days overdue | Quá hạn trung bình | Đối chiếu provider/merchant, escalation |
| 31–60 days overdue | Rủi ro tăng | Collections owner và dispute review |
| >60 days overdue | Rủi ro thu hồi cao | Finance/credit policy, provision theo policy |

Không suy ra aging buckets từ tổng AR 7,0 tỷ nếu chưa có invoice due dates và open balances theo line. Phân loại theo **due date**, không chỉ booking date.

### 6.4. Các reconciliation states

| State | Ý nghĩa | Có phải cash loss? |
| --- | --- | --- |
| Payment pending | Khách bắt đầu nhưng chưa hoàn tất | Chưa xác định |
| Captured, unsettled | Provider đã capture nhưng chưa payout | Chưa, nhưng có settlement exposure |
| Settled, not bank matched | Provider báo payout nhưng chưa match bank | Chưa kết luận; cần điều tra |
| Bank matched | Bank receipt đã match settlement | Cash đã ghi nhận theo policy |
| Partially paid | Một phần obligation đã được thu | Còn open balance |
| Refunded | Đã trả tiền lại | Cash outflow, cần match refund |
| Disputed/chargeback | Khách/provider tranh chấp | Rủi ro thu hồi/fee |
| Written off | Đã ghi giảm theo policy | Credit loss/accounting event |

Mỗi state cần timestamp, amount, currency, reference ID và source of truth. Một transaction có thể đi qua nhiều state; hãy giữ event history hoặc canonical latest state theo as-of snapshot, tránh cộng dồn mọi status row như các khoản tiền độc lập.

## 7. Thiết kế dữ liệu và SQL cho cohort, payment và bank cash

### 7.1. Bảng nguồn và grain

| Bảng giả định | Grain | Trường quan trọng |
| --- | --- | --- |
| bookings | Một booking canonical | booking_id, user_id, confirmed_at_utc, gross_value, currency, payment_method |
| booking_adjustments | Một cancellation/credit-note line | adjustment_id, booking_id, effective_at_utc, amount, adjustment_type |
| payment_allocations | Một allocation/payment line | allocation_id, booking_id, payment_id, amount, received_at_utc |
| provider_settlements | Một settlement line | settlement_id, payment_id, provider, settled_at_utc, gross_amount, fee, reserve |
| bank_transactions | Một bank statement line | bank_txn_id, settlement_reference, value_date, credit, debit, currency |
| fx_rates | Một currency/date/rate | currency, rate_date, rate_to_vnd, source |

Không join trực tiếp bookings với nhiều adjustments, nhiều payment attempts và nhiều settlement lines rồi SUM booking value. Join many-to-many có thể nhân bản amount. Hãy aggregate từng bảng về đúng grain trước khi join.

### 7.2. Booking cohort với D7/D30 collections

Truy vấn minh họa PostgreSQL. Giả sử các bảng đã canonicalize booking IDs, payment allocation chỉ ghi nhận cash thật sự nhận từ khách, và cohort đủ maturity. Các khoảng thời gian sử dụng UTC trong SQL; nếu business window theo Việt Nam, chuyển cutoff sang UTC đúng một lần tại boundary.

~~~sql
WITH booking_base AS (
    SELECT
        booking_id,
        DATE_TRUNC('month', confirmed_at_utc) AS cohort_month,
        payment_method,
        currency,
        gross_value,
        confirmed_at_utc
    FROM bookings
    WHERE booking_status = 'CONFIRMED'
      AND confirmed_at_utc >= TIMESTAMPTZ '2026-08-01 00:00:00+00'
      AND confirmed_at_utc <  TIMESTAMPTZ '2026-10-01 00:00:00+00'
),
credits AS (
    SELECT
        b.booking_id,
        COALESCE(SUM(a.amount), 0) AS credit_value
    FROM booking_base AS b
    LEFT JOIN booking_adjustments AS a
      ON a.booking_id = b.booking_id
     AND a.adjustment_type IN ('CANCELLATION', 'CREDIT_NOTE')
     AND a.effective_at_utc >= b.confirmed_at_utc
     AND a.effective_at_utc < b.confirmed_at_utc
                              + INTERVAL '30 days'
    GROUP BY b.booking_id
),
cash_by_booking AS (
    SELECT
        b.booking_id,
        SUM(p.amount) FILTER (
            WHERE p.received_at_utc < b.confirmed_at_utc
                  + INTERVAL '7 days'
        ) AS cash_d7,
        SUM(p.amount) FILTER (
            WHERE p.received_at_utc < b.confirmed_at_utc
                  + INTERVAL '30 days'
        ) AS cash_d30
    FROM booking_base AS b
    LEFT JOIN payment_allocations AS p
      ON p.booking_id = b.booking_id
     AND p.received_at_utc >= b.confirmed_at_utc
     AND p.received_at_utc < b.confirmed_at_utc
                           + INTERVAL '30 days'
    GROUP BY b.booking_id
),
booking_level AS (
    SELECT
        b.booking_id,
        b.cohort_month,
        b.payment_method,
        b.currency,
        b.gross_value,
        COALESCE(c.credit_value, 0) AS credit_value,
        b.gross_value - COALESCE(c.credit_value, 0)
            AS net_obligation,
        COALESCE(p.cash_d7, 0) AS cash_d7,
        COALESCE(p.cash_d30, 0) AS cash_d30
    FROM booking_base AS b
    LEFT JOIN credits AS c USING (booking_id)
    LEFT JOIN cash_by_booking AS p USING (booking_id)
)
SELECT
    cohort_month,
    payment_method,
    currency,
    SUM(net_obligation) AS net_obligation,
    SUM(cash_d7) AS cash_d7,
    SUM(cash_d30) AS cash_d30,
    SUM(cash_d7) / NULLIF(SUM(net_obligation), 0)
        AS collection_rate_d7,
    SUM(cash_d30) / NULLIF(SUM(net_obligation), 0)
        AS collection_rate_d30
FROM booking_level
GROUP BY cohort_month, payment_method, currency
ORDER BY cohort_month, payment_method, currency;
~~~

**Các điểm phải xác minh trước khi dùng:**

- payment_allocations.amount là cash customer payment hay provider settlement? Không dùng nhầm hai nguồn.
- received_at_utc có phải timestamp được chọn cho D7/D30? Nếu business policy tính theo provider settlement hoặc bank value date, đổi metric contract.
- Credit note có hiệu lực trước/sau payment? Refund cash phải theo refund transaction, không trừ credit note hai lần.
- Nếu booking có nhiều currencies, không cộng raw amounts; chuẩn hóa FX theo policy đã chốt và giữ native currency để audit.
- Nếu một booking có nhiều payments, CTE aggregate về booking trước khi join.
- Cần lọc cohorts đã mature D30; query không tự chứng minh watermark.

Nếu cancellation/credit note có thể phát sinh sau khi payment đã nhận, cần tách **net obligation tại cutoff** khỏi **refund cash outflow**. Không trừ credit note vào net obligation rồi đồng thời trừ lại cùng khoản refund trong cash bridge. Với bài học, bảng cohort dùng credit note để xác định obligation và payment cash độc lập; production phải định nghĩa as-of cutoff rõ ràng.

### 7.3. Cash by bank posting month

Cash theo tháng ngân hàng ghi có nên lấy từ bank statement đã reconcile, không suy ra từ booking table:

~~~sql
SELECT
    DATE_TRUNC('month', value_date) AS bank_month,
    currency,
    SUM(credit_amount) AS bank_credits,
    SUM(debit_amount) AS bank_debits,
    SUM(credit_amount - debit_amount) AS net_bank_movement
FROM bank_transactions
WHERE value_date >= DATE '2026-08-01'
  AND value_date <  DATE '2026-10-01'
  AND reconciliation_status = 'MATCHED'
GROUP BY DATE_TRUNC('month', value_date), currency
ORDER BY bank_month, currency;
~~~

Query này chỉ cho matched transactions. Báo riêng unmatched/held items; nếu loại chúng khỏi bảng headline mà không nêu, cash report có thể bị understated hoặc overstate. Bank credit có thể chứa tiền không thuộc bookings (ví dụ top-up/deposit) nên cần transaction type/reference mapping.

### 7.4. Reconciliation giữa provider settlement và bank

~~~sql
SELECT
    s.settlement_id,
    s.provider,
    s.currency,
    s.gross_amount,
    s.fee_amount,
    s.reserve_amount,
    b.bank_txn_id,
    b.credit_amount AS bank_credit,
    s.gross_amount - s.fee_amount - s.reserve_amount
        AS expected_bank_credit,
    COALESCE(b.credit_amount, 0)
      - (s.gross_amount - s.fee_amount - s.reserve_amount)
        AS variance
FROM provider_settlements AS s
LEFT JOIN bank_transactions AS b
  ON b.settlement_reference = s.settlement_reference
 AND b.currency = s.currency
WHERE s.settled_at_utc >= TIMESTAMPTZ '2026-08-01 00:00:00+00'
  AND s.settled_at_utc <  TIMESTAMPTZ '2026-10-01 00:00:00+00';
~~~

Đây là ví dụ đơn giản giả định một settlement reference match một bank line. Thực tế có thể one-to-many, batch settlement, FX conversion, partial payout hoặc bank fees. Phải thiết kế reconciliation key/matching rules theo provider statement và bank data; không dùng join giả định một-một nếu nguồn không bảo đảm.

### 7.5. Diagnostic cho duplicate và missing references

~~~sql
-- Canonical booking ID must be unique in the booking snapshot.
SELECT booking_id, COUNT(*) AS rows_per_booking
FROM bookings
WHERE confirmed_at_utc >= TIMESTAMPTZ '2026-08-01 00:00:00+00'
  AND confirmed_at_utc <  TIMESTAMPTZ '2026-10-01 00:00:00+00'
GROUP BY booking_id
HAVING COUNT(*) > 1;

-- Payment allocations without a known booking need investigation.
SELECT p.payment_id, p.booking_id, p.amount, p.received_at_utc
FROM payment_allocations AS p
LEFT JOIN bookings AS b USING (booking_id)
WHERE b.booking_id IS NULL;

-- Settlement references without a bank match.
SELECT s.settlement_id, s.settlement_reference, s.gross_amount
FROM provider_settlements AS s
LEFT JOIN bank_transactions AS b
  ON b.settlement_reference = s.settlement_reference
WHERE b.bank_txn_id IS NULL;
~~~

Kết quả diagnostic không phải tất cả đều là lỗi: có thể có payment chưa gắn booking, settlement đang trong SLA hoặc bank line chưa tới. Cần phân loại exception theo age, provider, currency, status và owner; không xóa record để làm số liệu khớp.

## 8. Thực hành Python/pandas: tái lập fixture và tìm driver

Các ví dụ dùng **Python 3, pandas và NumPy**. Không cần dữ liệu bên ngoài; toàn bộ fixture được tạo trong notebook. Chạy các khối theo thứ tự trong cùng một session. Đây là mã hướng dẫn, chưa được thực thi trong quy trình soạn bài.

### 8.1. Tạo bảng booking cohort theo payment method

~~~python
import numpy as np
import pandas as pd

channel = pd.DataFrame([
    ("Aug", "Direct/card", 6.0, 5.70, 5.85),
    ("Aug", "Pay-later",   3.5, 2.70, 3.35),
    ("Sep", "Direct/card", 4.0, 3.80, 3.90),
    ("Sep", "Pay-later",   7.4, 3.40, 6.90),
], columns=[
    "cohort", "payment_method", "net_obligation_bn",
    "cash_d7_bn", "cash_d30_bn"
])

assert not channel.duplicated(["cohort", "payment_method"]).any()
assert (channel["net_obligation_bn"] > 0).all()
assert (channel["cash_d7_bn"] <= channel["cash_d30_bn"]).all()
assert (channel["cash_d30_bn"] <= channel["net_obligation_bn"]).all()

channel["rate_d7"] = (
    channel["cash_d7_bn"] / channel["net_obligation_bn"]
)
channel["rate_d30"] = (
    channel["cash_d30_bn"] / channel["net_obligation_bn"]
)
channel["payment_mix"] = channel["net_obligation_bn"] / (
    channel.groupby("cohort")["net_obligation_bn"].transform("sum")
)
print(channel)
~~~

### 8.2. Tổng hợp cohort và đối soát

~~~python
cohort = channel.groupby("cohort", as_index=True).agg(
    net_obligation_bn=("net_obligation_bn", "sum"),
    cash_d7_bn=("cash_d7_bn", "sum"),
    cash_d30_bn=("cash_d30_bn", "sum"),
)
cohort["open_d30_bn"] = (
    cohort["net_obligation_bn"] - cohort["cash_d30_bn"]
)
cohort["collection_d7"] = (
    cohort["cash_d7_bn"] / cohort["net_obligation_bn"]
)
cohort["collection_d30"] = (
    cohort["cash_d30_bn"] / cohort["net_obligation_bn"]
)

assert np.isclose(cohort.loc["Aug", "net_obligation_bn"], 9.5)
assert np.isclose(cohort.loc["Sep", "net_obligation_bn"], 11.4)
assert np.isclose(cohort.loc["Aug", "cash_d7_bn"], 8.4)
assert np.isclose(cohort.loc["Sep", "cash_d7_bn"], 7.2)
assert np.isclose(cohort.loc["Aug", "cash_d30_bn"], 9.2)
assert np.isclose(cohort.loc["Sep", "cash_d30_bn"], 10.8)
assert np.isclose(cohort.loc["Aug", "open_d30_bn"], .3)
assert np.isclose(cohort.loc["Sep", "open_d30_bn"], .6)
print(cohort)
~~~

### 8.3. Tính AR roll-forward

~~~python
ar = pd.DataFrame([
    ("Aug", 2.0, 10.0, .5, 8.9, 2.6),
    ("Sep", 2.6, 12.0, .6, 7.0, 7.0),
], columns=[
    "month", "opening_ar_bn", "new_obligations_bn",
    "credit_notes_bn", "cash_applied_bn", "reported_closing_ar_bn"
]).set_index("month")

ar["calculated_closing_ar_bn"] = (
    ar["opening_ar_bn"] + ar["new_obligations_bn"]
    - ar["credit_notes_bn"] - ar["cash_applied_bn"]
)
ar["variance_bn"] = (
    ar["reported_closing_ar_bn"] - ar["calculated_closing_ar_bn"]
)
assert np.allclose(ar["variance_bn"], 0.0)
assert np.isclose(ar.loc["Aug", "calculated_closing_ar_bn"], 2.6)
assert np.isclose(ar.loc["Sep", "calculated_closing_ar_bn"], 7.0)
assert np.isclose(
    ar.loc["Sep", "calculated_closing_ar_bn"]
    - ar.loc["Aug", "calculated_closing_ar_bn"],
    4.4,
)
print(ar)
~~~

### 8.4. Tính payment mix và channel-specific rates

~~~python
mix = channel.pivot(
    index="cohort", columns="payment_method",
    values="payment_mix"
)
rates_d7 = channel.pivot(
    index="cohort", columns="payment_method",
    values="rate_d7"
)
rates_d30 = channel.pivot(
    index="cohort", columns="payment_method",
    values="rate_d30"
)

assert np.isclose(mix.loc["Aug", "Pay-later"], 3.5 / 9.5)
assert np.isclose(mix.loc["Sep", "Pay-later"], 7.4 / 11.4)
assert np.isclose(rates_d7.loc["Aug", "Direct/card"], .95)
assert np.isclose(rates_d7.loc["Sep", "Direct/card"], .95)
assert np.isclose(rates_d7.loc["Aug", "Pay-later"], 2.7 / 3.5)
assert np.isclose(rates_d7.loc["Sep", "Pay-later"], 3.4 / 7.4)
print("Pay-later mix:")
print(mix["Pay-later"])
print("D7 collection rates:")
print(rates_d7)
print("D30 collection rates:")
print(rates_d30)
~~~

### 8.5. Decomposition D7 theo rate tham chiếu tháng 8

~~~python
sep = channel[channel["cohort"] == "Sep"].set_index("payment_method")
aug_rates = rates_d7.loc["Aug"]

sep_counterfactual_d7 = float(
    (sep["net_obligation_bn"] * aug_rates).sum()
)
aug_actual_d7 = float(cohort.loc["Aug", "cash_d7_bn"])
sep_actual_d7 = float(cohort.loc["Sep", "cash_d7_bn"])

volume_mix_effect_bn = sep_counterfactual_d7 - aug_actual_d7
within_channel_rate_effect_bn = (
    sep_actual_d7 - sep_counterfactual_d7
)
total_change_bn = sep_actual_d7 - aug_actual_d7

assert np.isclose(sep_counterfactual_d7, 9.508571428571429)
assert np.isclose(volume_mix_effect_bn, 1.108571428571429)
assert np.isclose(within_channel_rate_effect_bn, -2.308571428571429)
assert np.isclose(total_change_bn, -1.2)
assert np.isclose(
    volume_mix_effect_bn + within_channel_rate_effect_bn,
    total_change_bn,
)

print({
    "sep_d7_at_aug_rates_bn": sep_counterfactual_d7,
    "volume_and_mix_effect_bn": volume_mix_effect_bn,
    "within_channel_rate_effect_bn": within_channel_rate_effect_bn,
    "total_d7_change_bn": total_change_bn,
})
~~~

Đây là phép decomposition theo reference rates tháng 8. Nó không chứng minh rằng payment mix gây ra thay đổi cash hoặc provider gây ra rate decline; các yếu tố nội bộ từng channel vẫn có thể thay đổi.

### 8.6. Tạo một bảng kết quả cho executive summary

~~~python
summary = pd.DataFrame([
    ("GBV", 10.0, 12.0),
    ("Net booking obligation", 9.5, 11.4),
    ("Cash by settlement date", 8.9, 7.0),
    ("Cohort cash D7", 8.4, 7.2),
    ("Cohort cash D30", 9.2, 10.8),
    ("Closing AR", 2.6, 7.0),
], columns=["metric_bn", "Aug", "Sep"])
summary["absolute_change_bn"] = summary["Sep"] - summary["Aug"]
summary["relative_change_pct"] = (
    summary["absolute_change_bn"] / summary["Aug"] * 100
)
print(summary.to_string(index=False))
~~~

Không diễn giải tất cả relative changes như cùng một loại KPI: GBV theo booking date, cash theo settlement date, cohort D7/D30 theo booking cohort và AR theo as-of snapshot. Bảng tổng hợp cần hiển thị date basis ngay cạnh metric.

## 9. Thực hành base R: đối chiếu độc lập

Phần này dùng **base R**, không cần package ngoài. Chạy các khối theo thứ tự trong cùng một R session. Code là ví dụ hướng dẫn, chưa được thực thi trong quy trình soạn bài.

### 9.1. Tạo dữ liệu payment method

~~~r
channel <- data.frame(
  cohort=c("Aug","Aug","Sep","Sep"),
  payment_method=c(
    "Direct/card","Pay-later",
    "Direct/card","Pay-later"
  ),
  net_obligation_bn=c(6.0,3.5,4.0,7.4),
  cash_d7_bn=c(5.70,2.70,3.80,3.40),
  cash_d30_bn=c(5.85,3.35,3.90,6.90),
  stringsAsFactors=FALSE
)
stopifnot(
  nrow(channel)==4L,
  !anyDuplicated(channel[c("cohort","payment_method")]),
  all(channel$net_obligation_bn>0),
  all(channel$cash_d7_bn<=channel$cash_d30_bn),
  all(channel$cash_d30_bn<=channel$net_obligation_bn)
)
channel$rate_d7 <- channel$cash_d7_bn/channel$net_obligation_bn
channel$rate_d30 <- channel$cash_d30_bn/channel$net_obligation_bn
print(channel)
~~~

### 9.2. Cohort summary và collection rates

~~~r
cohort <- aggregate(
  cbind(net_obligation_bn,cash_d7_bn,cash_d30_bn)~cohort,
  data=channel,
  FUN=sum
)
cohort$open_d30_bn <- (
  cohort$net_obligation_bn-cohort$cash_d30_bn
)
cohort$collection_d7 <- (
  cohort$cash_d7_bn/cohort$net_obligation_bn
)
cohort$collection_d30 <- (
  cohort$cash_d30_bn/cohort$net_obligation_bn
)
stopifnot(
  abs(cohort$net_obligation_bn[cohort$cohort=="Aug"]-9.5)<1e-10,
  abs(cohort$net_obligation_bn[cohort$cohort=="Sep"]-11.4)<1e-10,
  abs(cohort$cash_d7_bn[cohort$cohort=="Aug"]-8.4)<1e-10,
  abs(cohort$cash_d7_bn[cohort$cohort=="Sep"]-7.2)<1e-10,
  abs(cohort$cash_d30_bn[cohort$cohort=="Aug"]-9.2)<1e-10,
  abs(cohort$cash_d30_bn[cohort$cohort=="Sep"]-10.8)<1e-10
)
print(cohort)
~~~

### 9.3. AR roll-forward

~~~r
ar <- data.frame(
  month=c("Aug","Sep"),
  opening=c(2.0,2.6),
  new_obligations=c(10.0,12.0),
  credit_notes=c(.5,.6),
  cash_applied=c(8.9,7.0),
  reported_closing=c(2.6,7.0)
)
ar$calculated_closing <- (
  ar$opening+ar$new_obligations-
  ar$credit_notes-ar$cash_applied
)
ar$variance <- ar$reported_closing-ar$calculated_closing
stopifnot(
  all(abs(ar$variance)<1e-10),
  abs(ar$calculated_closing[1]-2.6)<1e-10,
  abs(ar$calculated_closing[2]-7.0)<1e-10
)
print(ar)
~~~

### 9.4. Payment mix và D7 counterfactual

~~~r
aug <- channel[channel$cohort=="Aug",]
sep <- channel[channel$cohort=="Sep",]
aug <- aug[match(sep$payment_method,aug$payment_method),]
stopifnot(all(aug$payment_method==sep$payment_method))

aug_rate <- aug$rate_d7
sep_cf_d7 <- sum(sep$net_obligation_bn*aug_rate)
aug_actual_d7 <- sum(aug$cash_d7_bn)
sep_actual_d7 <- sum(sep$cash_d7_bn)
volume_mix_effect <- sep_cf_d7-aug_actual_d7
rate_effect <- sep_actual_d7-sep_cf_d7

stopifnot(
  abs(sep_cf_d7-9.508571428571429)<1e-9,
  abs(volume_mix_effect-1.108571428571429)<1e-9,
  abs(rate_effect-(-2.308571428571429))<1e-9,
  abs(volume_mix_effect+rate_effect-(-1.2))<1e-9
)
print(c(
  sep_at_aug_rates=sep_cf_d7,
  volume_mix_effect=volume_mix_effect,
  within_rate_effect=rate_effect,
  net_change=sep_actual_d7-aug_actual_d7
))
~~~

Python và R phải cho cùng kết quả khi dùng cùng fixture, currency, grain và reference rates. Việc hai ngôn ngữ khớp nhau chỉ kiểm tra **tính tái lập của phép tính**; không chứng minh source production đúng hoặc giả thuyết settlement lag là nguyên nhân duy nhất.

## 10. Kế hoạch điều tra dữ liệu thực tế

### 10.1. Câu hỏi, dữ liệu và phương pháp

| Workstream | Câu hỏi | Dữ liệu/đầu ra |
| --- | --- | --- |
| Metric validation | Booking, cash, AR đang được định nghĩa và đo thế nào? | Metric contract, source map, version history |
| Booking quality | Booking growth có thật hay do duplicate/status/price? | Canonical booking facts, count, GBV, AOV |
| Cash reconciliation | Customer payment có nối được provider settlement và bank không? | Payment-to-settlement-to-bank match table |
| Cohort collection | Cash đến sau D7/D30/D60 thế nào? | Collection curves, days-to-cash, open balance |
| Payment mix | Payment method/provider share đổi ra sao? | Mix decomposition và within-method rates |
| Credit risk | Khoản chưa thu có quá hạn hoặc bị dispute không? | AR aging, overdue, chargeback, write-off |
| Calendar effects | Weekend/month-end/provider cutoff có làm lệch tháng? | Daily/weekly settlement and bank calendar |
| Business action | Điều khoản/routing/process nào cần đổi? | Owner-backed recommendation and monitoring |

### 10.2. Phân rã booking growth

GBV có thể được phân tích thành:

\[
GBV=\sum_{bookings} BookingValue.
\]

Ở mức tổng hợp:

\[
GBV=BookingCount\times AverageBookingValue.
\]

Nếu GBV tăng 20%, cần tách:

- Số booking tăng hay AOV tăng?
- AOV tăng do giá, category, market hoặc booking duration?
- Tỷ trọng high-value bookings có đổi?
- Có duplicate booking, booking reactivated hoặc status mapping mới?
- Có currency conversion/FX rate thay đổi?

Với nhiều yếu tố cùng thay đổi, decomposition theo thứ tự thay thế phụ thuộc baseline. Nếu cần phân bổ đối xứng, có thể dùng Shapley decomposition và công bố rõ reference; không gán phần tăng trưởng cho một driver duy nhất chỉ bằng correlation.

### 10.3. Phân rã cash

Tổng cash được nhận có thể viết theo booking/payment cohort:

\[
Cash_t=\sum_c Obligation_c\times CollectionRate_{c,t},
\]

trong đó \(c\) là cohort hoặc segment và \(t\) là cửa sổ tuổi booking. Phải chọn cùng định nghĩa cash, cùng currency và cùng maturity.

Để giải thích cash theo bank month, cần thêm settlement lag distribution:

- Median/P75/P90 days from payment captured to provider settlement.
- Median/P75/P90 days from provider settlement to bank value date.
- Share unsettled beyond contractual SLA.
- Reserve balance and release dates.
- Unmatched settlement amount and age.

Trung bình days-to-cash có thể bị outliers kéo lệch; báo median và percentiles, kèm share chưa settle.

### 10.4. AR aging và collections risk

Với mỗi receivable line, cần:

- Original amount, remaining balance, currency.
- Invoice/booking date và contractual due date.
- Credit notes, payment allocations và adjustment history.
- Dispute status/reason.
- Merchant/provider counterparty.
- As-of timestamp và source snapshot.

Các chỉ số:

\[
OverdueRate=
\frac{OverdueAR}{TotalOpenAR},
\qquad
DSO\approx\frac{AverageAR}{CreditSales}\times Days.
\]

DSO là chỉ số tổng hợp, phụ thuộc cách xác định credit sales và average AR; không dùng DSO thay thế aging hoặc cohort collection. Một DSO tăng có thể do sales tăng cuối kỳ, payment terms dài hơn hoặc thu tiền chậm.

### 10.5. Hypothesis testing và causal caution

Nếu payment mix đổi, có thể kiểm tra khác biệt collection rates theo method và cohort, nhưng đây là observational comparison. Users/merchants chọn payment method có thể khác nhau về amount, risk, market và terms. Muốn kết luận một provider/payment method **gây** cash delay, cần:

- So sánh hợp đồng/SLA và provider settlement statements.
- Kiểm tra cutoff, weekend, reserve, batch schedule.
- Điều chỉnh các yếu tố nền có lý do và kiểm tra common support.
- Nếu khả thi, thiết kế pilot/holdout hoặc rollout có đối chứng cho thay đổi routing/terms.

Không randomize phương thức thanh toán nếu điều đó vi phạm hợp đồng, fairness hoặc customer protection. Một quasi-experiment cần assignment mechanism có thể biện hộ.

## 11. Cách đọc kết quả và giới hạn suy luận

### 11.1. Điều fixture hỗ trợ

- GBV tăng từ 10,0 lên 12,0 tỷ (**+20%**).
- Customer cash applied theo settlement date giảm từ 8,9 xuống 7,0 tỷ (**−21,35%**).
- Closing AR tăng từ 2,6 lên 7,0 tỷ (**+4,4 tỷ**).
- Booking cohort D7 collection giảm từ 88,42% xuống 63,16%.
- D30 collection rate giảm ít hơn: 96,84% xuống 94,74%.
- Pay-later share tăng từ 36,84% lên 64,91%.
- Pay-later D7 collection rate giảm từ 77,14% xuống 45,95%, trong khi Direct/card D7 giữ 95%.

### 11.2. Điều fixture gợi ý nhưng chưa chứng minh

- Thay đổi payment mix có thể góp phần làm cash đến chậm.
- Settlement lag của pay-later có thể tăng.
- Một phần cash D7 thiếu có thể được thu sau D7.
- AR tăng có thể phản ánh timing và/hoặc collection risk.

Để xác nhận, cần payment-level timestamps, provider statements, bank matches, SLA, due dates, cancellation/refund and dispute history. Một bảng aggregate hai tháng không đủ tách các cơ chế này.

### 11.3. Điều không thể kết luận

- Không thể nói toàn bộ 4,4 tỷ AR tăng là nợ xấu.
- Không thể nói provider cố tình giữ tiền hoặc vi phạm SLA.
- Không thể nói booking tăng 20% đồng nghĩa revenue/profit tăng 20%.
- Không thể nói cash calendar month thuộc toàn bộ booking cohort cùng tháng.
- Không thể nói pay-later gây ra cash decline nếu chưa xử lý selection/mix bên trong channel và timing.
- Không thể dự báo cash tháng sau chỉ từ hai điểm tháng.

### 11.4. Các giới hạn quan trọng

| Limitation | Tác động | Cách xử lý |
| --- | --- | --- |
| Chỉ có hai tháng | Không phân biệt trend, seasonality và one-off shock | Mở rộng lịch sử, so cùng mùa |
| Cohort maturity khác nhau | D7/D30 có thể bias nếu cohort chưa đủ tuổi | Mature cohort và watermark |
| Aggregate theo payment method | Ẩn khác biệt amount/merchant/user bên trong method | Drilldown và standardize khi phù hợp |
| Cash/settlement definition khác bank cash | Không đối chiếu được trực tiếp với ngân hàng | Reconcile provider-to-bank |
| FX/currency/tax chưa chi tiết | Tổng VND có thể thay đổi do rate/policy | Giữ native currency và FX policy |
| Refund/credit note khác event | Nguy cơ double count hoặc thiếu cash outflow | Separate ledger and effective dates |
| No causal design | Không quy nguyên nhân duy nhất cho payment mix/provider | Bổ sung experiment/quasi-experiment |

### 11.5. Nguyên tắc ngôn ngữ trong báo cáo

Nên viết:

> “Trong fixture, pay-later share tăng và D7 collection rate của pay-later giảm; D30 phục hồi phần lớn nhưng open balance vẫn cao hơn. Mẫu hình phù hợp với giả thuyết settlement/collection lag, cần xác minh bằng provider statements và bank reconciliation.”

Tránh viết:

> “Pay-later provider làm thất thoát tiền và là nguyên nhân khiến cash giảm.”

Một báo cáo tốt tách **observed fact**, **derived calculation**, **hypothesis** và **unknown**.

## 12. Executive summary và khuyến nghị hành động

### 12.1. Executive summary mẫu

**Câu hỏi:** Vì sao booking value tăng trong khi tiền thực thu giảm?

**Kết quả chính từ fixture:**

- GBV confirmed tăng **20%**, từ 10,0 lên 12,0 tỷ VND.
- Cash applied theo settlement date giảm **21,35%**, từ 8,9 xuống 7,0 tỷ.
- Closing AR tăng **4,4 tỷ**, từ 2,6 lên 7,0 tỷ.
- D7 cohort collection giảm **25,26 điểm phần trăm**, từ 88,42% xuống 63,16%; D30 giảm ít hơn, từ 96,84% xuống 94,74%.
- Pay-later share tăng từ **36,84% lên 64,91%**; D7 rate của pay-later giảm từ 77,14% xuống 45,95%.

**Diễn giải:** Dữ liệu phù hợp với giả thuyết cash timing/settlement lag tăng, đặc biệt trong pay-later. Decomposition theo rate tháng 8 cho thấy với net obligation/mix tháng 9, D7 cash counterfactual khoảng 9,509 tỷ; actual 7,2 tỷ, chênh khoảng −2,309 tỷ. Đây là decomposition mô tả, không phải causal attribution.

**Khuyến nghị:** Ưu tiên đối chiếu payment-level và provider-to-bank settlement; kiểm tra SLA, reserve, cutoff và overdue AR; theo dõi collection D7/D30/D60 theo cohort/payment method. Chưa kết luận thất thoát hoặc nợ xấu cho đến khi xác minh unmatched balances và maturity.

### 12.2. Hành động theo mức độ ưu tiên

| Ưu tiên | Hành động | Owner gợi ý | Đầu ra cần có |
| --- | --- | --- | --- |
| P0 | Chốt định nghĩa cash/GBV/AR và snapshot | Finance + Analytics | Metric contract có sign-off |
| P0 | Reconcile booking → payment → provider → bank | Finance Ops + Data Engineering | Matched/unmatched ledger |
| P1 | Phân tích pay-later SLA, D7/D30/D60 và provider reserves | Payments Operations | Settlement lag report |
| P1 | Aging AR theo due date và dispute status | Finance/Collections | AR aging + collection queue |
| P1 | Kiểm tra duplicate, missing references, FX, refund | Data Engineering | Data quality exception log |
| P2 | Thử nghiệm routing/terms nếu khả thi | Product + Payments + Risk | Pilot protocol và guardrails |
| P2 | Forecast cash theo cohort/settlement lag | Finance + Analytics | Scenario cash forecast |

### 12.3. Monitoring dashboard

Dashboard tối thiểu có các panel:

1. **Bookings:** GBV, booking count, AOV, cancellation/credit note.
2. **Collections:** cash D7/D30/D60 theo booking cohort, payment method và provider.
3. **Settlement:** days-to-settlement median/P75/P90, unsettled amount, reserve balance.
4. **Bank reconciliation:** expected vs matched bank credits, unmatched amount/age, fees, refunds.
5. **Receivables:** opening/closing AR, overdue AR, aging buckets, disputes/write-offs.
6. **Quality:** duplicate booking/payment IDs, unmatched references, missing timestamps, currency exceptions, source watermarks.

Mỗi panel phải ghi metric definition, date basis, currency, refresh timestamp và data status. Dùng màu hoặc label để phân biệt **provisional** với **matured**; không hiển thị cohort non-mature như final.

### 12.4. Alert và escalation

Ngưỡng cần được Finance/Risk phê duyệt theo SLA thực tế. Ví dụ:

- Unmatched settlement amount vượt materiality threshold hoặc quá SLA.
- P90 days-to-bank tăng so với baseline.
- D30 collection rate thấp hơn target theo provider.
- Overdue AR >30 ngày tăng liên tục.
- Refund/chargeback rate vượt guardrail.
- Source watermark chậm hơn reporting cutoff.
- Cash reconciliation variance vượt tolerance theo currency.

Alert phải có owner, runbook, severity, thời gian phản hồi và trạng thái xử lý. Không tự chọn một threshold phần trăm chung cho mọi provider/market.

### 12.5. Mẫu memo cho CFO/COO

~~~text
Decision question:
Period and as-of snapshot:
Booking metric definition / booking-date basis:
Cash metric definition / settlement or bank-date basis:
Currency / FX / fees / refunds treatment:

Headline:
  GBV:
  Customer cash applied:
  Closing AR:
  Cohort D7/D30 collection:

Main observed drivers:
  Booking count / AOV / market mix:
  Payment method mix:
  Within-method collection rates:
  Settlement lag / provider reserve:
  Refund / dispute / overdue AR:

Reconciliation status:
  Matched amount:
  Unmatched amount and age:
  Source watermarks / maturity:

Interpretation:
  Observed facts:
  Derived decomposition:
  Hypotheses:
  Unknowns / limitations:

Recommendation:
  Action / owner / due date:
  Cash impact and confidence:
  Monitoring metric / threshold:
  Escalation / rollback:
~~~

## 13. Bài tập capstone

**Dữ liệu dùng chung:** Các bài A–H dùng fixture tháng 8/tháng 9 trong mục 3, trừ khi đề nêu một giả định riêng. Không cộng dồn tình huống giả định giữa các bài. Đơn vị tiền là tỷ VND nếu không ghi khác. Người học cần trình bày **metric definition, date basis, grain, phép tính và giới hạn kết luận**.

### Bài A — Chẩn đoán câu hỏi và metric contract

1. Viết lại câu “doanh số đặt hàng tăng nhưng tiền thực thu giảm” thành ít nhất bốn câu hỏi phân tích riêng biệt.
2. Phân biệt GBV, net booking obligation, customer payment, provider settlement, bank cash receipt và recognized revenue.
3. Với mỗi metric, xác định grain và event date.
4. Vì sao không thể lấy GBV tháng 9 chia cash ghi có ngân hàng tháng 9 rồi gọi đó là collection rate của booking cohort tháng 9?
5. Nêu ít nhất năm trường dữ liệu cần có để đối chiếu booking với payment.
6. Đề xuất một metric contract cho D7 collection.
7. Nêu hai rủi ro nếu currency/tax/fee treatment không nhất quán.
8. Viết một câu xác nhận scope cho CFO trước khi bắt đầu phân tích.

### Bài B — Kiểm tra headline và AR roll-forward

Dùng bảng:

| Metric | Aug | Sep |
| --- | ---: | ---: |
| GBV | 10,0 | 12,0 |
| Credit notes | 0,5 | 0,6 |
| Cash applied | 8,9 | 7,0 |
| Opening AR | 2,0 | 2,6 |
| Closing AR | 2,6 | 7,0 |

1. Tính GBV growth.
2. Tính cash applied absolute và relative change.
3. Tính net new booking obligations từng tháng.
4. Recompute closing AR cho mỗi tháng.
5. Tính closing AR increase theo giá trị tuyệt đối.
6. Nếu cash giảm 21,35%, có thể kết luận bad debt tăng 21,35% không?
7. Nêu thông tin cần để phân biệt AR chưa đến hạn với overdue AR.
8. Viết một câu headline không overclaim.

### Bài C — Cohort D7/D30

Dùng dữ liệu:

| Cohort | Net obligation | Cash D7 | Cash D30 |
| --- | ---: | ---: | ---: |
| Aug | 9,5 | 8,4 | 9,2 |
| Sep | 11,4 | 7,2 | 10,8 |

1. Tính D7 collection rate từng cohort.
2. Tính D30 collection rate từng cohort.
3. Tính chênh lệch rate theo pp ở D7 và D30.
4. Tính open balance D30.
5. Vì sao pattern này gợi ý timing/lag?
6. Vì sao chưa đủ kết luận toàn bộ cash D7 thiếu sẽ về sau?
7. Nêu điều kiện maturity cần có trước khi so sánh.
8. Nếu cohort September mới chỉ 10 ngày tuổi, cần báo cáo thế nào?

### Bài D — Payment mix và decomposition

Dùng bảng payment method mục 3.4:

1. Tính direct/pay-later shares ở Aug và Sep.
2. Tính thay đổi pay-later share theo pp.
3. Tính D7 collection rate theo method từng cohort.
4. Tính D30 collection rate pay-later từng cohort.
5. Tính cash D7 Sep nếu dùng collection rates theo method của Aug.
6. Phân rã thay đổi D7 thành volume/mix effect và within-channel rate effect theo thứ tự đã chọn.
7. Giải thích vì sao decomposition không phải causal attribution.
8. Nêu ba dữ liệu bổ sung để kiểm tra settlement lag.

### Bài E — Đối chiếu cash và settlement

Một provider gửi statement:

| Settlement batch | Gross customer payments | Fees | Reserve held | Expected payout |
| --- | ---: | ---: | ---: | ---: |
| S-01 | 2,00 | 0,04 | 0,10 | 1,86 |
| S-02 | 1,50 | 0,03 | 0,00 | 1,47 |

Bank statement có hai khoản credit: 1,86 và 1,47; một bank debit 0,02 được gắn với fee adjustment bổ sung của S-02.

1. Tính expected payout từng batch.
2. Tính tổng expected payout.
3. Tính tổng bank credits và net bank movement sau debit 0,02.
4. Nếu debit 0,02 là fee adjustment bổ sung của S-02, giải thích cách reconcile net movement.
5. Reserve 0,10 có phải fee/loss ngay không?
6. Nêu keys/timestamps cần match.
7. Nêu hai trường hợp one-to-many khiến join đơn giản sai.
8. Viết một exception record cho khoản chưa match hết.

### Bài F — Data quality và SQL review

Một analyst viết:

~~~sql
SELECT
  DATE_TRUNC('month', b.confirmed_at) AS month,
  SUM(b.gross_value) AS gbv,
  SUM(p.amount) AS cash
FROM bookings b
LEFT JOIN payment_allocations p
  ON p.booking_id = b.booking_id
LEFT JOIN booking_adjustments a
  ON a.booking_id = b.booking_id
WHERE b.booking_status = 'CONFIRMED'
GROUP BY 1;
~~~

1. Nêu ít nhất năm vấn đề của query.
2. Vì sao join payments và adjustments cùng lúc có thể nhân booking value?
3. Đề xuất cách aggregate từng bảng về booking grain trước khi join.
4. Vì sao SUM(payment amount) không mặc nhiên là bank cash?
5. Nêu cách lọc D7 và D30 bằng timestamp.
6. Nêu một test uniqueness và một test referential integrity.
7. Nêu cách xử lý nhiều currencies.
8. Nêu ba điều cần kiểm tra trước khi coi query là source of truth.

### Bài G — Hình thành giả thuyết và kế hoạch điều tra

Dữ liệu cho thấy pay-later share tăng, D7 rate pay-later giảm, D30 rate phục hồi phần lớn.

1. Viết ba giả thuyết cạnh tranh giải thích D7 giảm.
2. Với mỗi giả thuyết, nêu một dữ liệu có thể xác nhận hoặc bác bỏ.
3. Phân biệt timing issue, collection risk và reconciliation issue.
4. Vì sao không thể kết luận provider đổi SLA chỉ từ aggregate rate?
5. Nêu một thiết kế thử nghiệm/quasi-experiment nếu muốn đánh giá đổi payment routing.
6. Nêu một metric primary và hai guardrails cho pilot.
7. Nêu một limitation về selection vào payment method.
8. Đề xuất thứ tự ưu tiên điều tra.

### Bài H — Viết executive memo

Hãy viết memo 6–10 câu cho CFO/COO, trong đó:

1. Nêu booking growth và cash movement theo đúng date basis.
2. Nêu AR roll-forward.
3. Nêu D7/D30 cohort collection.
4. Nêu payment mix shift và within-method rate.
5. Phân biệt fact, decomposition và hypothesis.
6. Không khẳng định provider gây ra cash decline.
7. Đề xuất ba hành động, mỗi hành động có owner.
8. Đề xuất một monitoring dashboard và escalation trigger.

### Rubric tự chấm

| Tiêu chí | Trọng số gợi ý |
| --- | ---: |
| Metric contract, grain, date basis | 20% |
| Reconciliation và phép tính đúng | 25% |
| Cohort, mix decomposition, hypothesis testing | 20% |
| SQL/Python/R reproducibility và data quality | 15% |
| Recommendation, owner, monitoring và limitations | 20% |

Không đạt nếu số liệu đúng nhưng đánh đồng GBV với revenue/cash, hoặc gọi timing delay là bad debt mà không xem maturity/aging.

## 14. Tự đối chiếu — đáp án và cách lập luận

<details>
<summary>Đáp án Bài A–D</summary>

### Bài A — Chẩn đoán và metric contract

1. Bốn câu hỏi riêng: (a) GBV/booking growth có thật và do count hay AOV? (b) Cash giảm theo customer payment, provider settlement hay bank posting? (c) Collection theo cohort D7/D30/D60 và AR aging thay đổi ra sao? (d) Thay đổi đến từ payment mix, failure, cancellation/refund, reserve, dispute hay reconciliation?
2. GBV là giá trị booking xác nhận; net obligation là GBV trừ credit notes; customer payment là tiền khách trả; provider settlement là khoản provider chuyển; bank cash receipt là tiền ghi có; recognized revenue theo accounting policy/performance obligation. Chúng không đồng nghĩa.
3. GBV/net obligation: một booking canonical, event confirmed/cancellation effective. Customer payment: payment/allocation line, received_at. Provider settlement: settlement line, settled_at. Bank receipt: bank transaction, value_date. AR: invoice/receivable line, as-of cutoff.
4. Vì cash tháng 9 có thể thu từ booking tháng 8, còn booking tháng 9 có thể thu tháng 10; hai chỉ số có date basis và cohort khác nhau. Tỷ lệ đó trộn current/prior cohorts và không phải collection rate cohort tháng 9.
5. Tối thiểu: booking_id, payment_id/allocation_id, amount, currency, received_at, payment method/provider, settlement reference, bank reference, booking confirmed_at, cancellation/credit note ID. Thêm snapshot/as-of và timezone.
6. D7: tổng cash được gắn với booking cohort trong khoảng \([confirmed\_at, confirmed\_at+7d)\), chia net obligation của cùng cohort, cùng currency/FX policy; chỉ so cohort đủ 7 ngày và source watermark đạt.
7. FX khác nhau có thể làm tổng VND đổi dù native volume không đổi; fee/tax treatment khác nhau làm cash net và gross không so được; currency conversion có thể gây double conversion.
8. Ví dụ: “Xin Finance xác nhận cash headline là customer payments, provider settlement hay bank credits; ngày ghi nhận, fee/refund/reserve, FX, tax và cohort windows phải được thống nhất trước khi so sánh với GBV.”

### Bài B — Headline và AR

1. GBV growth \(=(12-10)/10=\boxed{+20\%}\).
2. Cash change \(=7-8,9=\boxed{-1,9\text{ tỷ}}\); relative \(=-1,9/8,9=\boxed{-21,35\%}\) xấp xỉ.
3. Net obligations: Aug \(10-0,5=\boxed{9,5}\); Sep \(12-0,6=\boxed{11,4}\).
4. Aug close \(2+10-0,5-8,9=\boxed{2,6}\); Sep close \(2,6+12-0,6-7=\boxed{7,0}\).
5. Closing AR tăng \(7,0-2,6=\boxed{4,4\text{ tỷ VND}}\).
6. Không. Cash giảm là dòng tiền theo event date; bad debt cần aging, due date, disputes, collection outcome và write-off/provision policy. AR có thể chưa đến hạn hoặc đang trong provider SLA.
7. Cần due date, open balance theo invoice/receivable line, payment terms, dispute status, aging as-of, credit notes và provider settlement status.
8. Headline: “GBV confirmed tăng20%, trong khi customer cash applied theo settlement date giảm21,35%; closing AR tăng4,4 tỷ. Cần phân tích cohort, payment mix và reconciliation trước khi kết luận cash loss.”

### Bài C — Cohort collection

1. D7: Aug \(8,4/9,5=\boxed{88,42\%}\); Sep \(7,2/11,4=\boxed{63,16\%}\).
2. D30: Aug \(9,2/9,5=\boxed{96,84\%}\); Sep \(10,8/11,4=\boxed{94,74\%}\).
3. D7 difference Sep−Aug \(=63,16-88,42=\boxed{-25,26\text{ pp}}\). D30 difference \(=94,74-96,84=\boxed{-2,11\text{ pp}}\).
4. Open D30: Aug \(9,5-9,2=\boxed{0,3}\); Sep \(11,4-10,8=\boxed{0,6}\) tỷ.
5. D7 giảm mạnh nhưng D30 phục hồi gần mức cũ, phù hợp với cash đến chậm hơn. Tuy nhiên, remaining balance và eventual recovery vẫn cần theo dõi.
6. D30 vẫn còn open; một số khoản có thể quá hạn, dispute, default hoặc không bao giờ thu. Cần maturity, aging và ultimate collection.
7. Cả cohort phải đủ follow-up, event watermarks/late-arrival buffer đạt, cùng event definition, timezone, currency và cutoff; không để cohort non-mature thành zero collection.
8. Báo provisional/maturity status, chỉ so các cohort mature hoặc cùng booking age; không gọi rate thấp là deterioration cuối cùng.

### Bài D — Payment mix và decomposition

1. Direct share Aug \(6/9,5=\boxed{63,16\%}\); Sep \(4/11,4=\boxed{35,09\%}\). Pay-later share Aug \(3,5/9,5=\boxed{36,84\%}\); Sep \(7,4/11,4=\boxed{64,91\%}\).
2. Pay-later share tăng \(64,91-36,84=\boxed{+28,07\text{ pp}}\).
3. Direct D7: Aug \(5,7/6=95\%\), Sep \(3,8/4=95\%\). Pay-later D7: Aug \(2,7/3,5=\boxed{77,14\%}\), Sep \(3,4/7,4=\boxed{45,95\%}\).
4. Pay-later D30: Aug \(3,35/3,5=\boxed{95,71\%}\); Sep \(6,9/7,4=\boxed{93,24\%}\).
5. Sep at Aug channel rates: Direct \(4,0\times95\%=3,8\); pay-later \(7,4\times77,14\%\approx5,709\); total **9,509 tỷ**.
6. Volume/mix effect \(9,509-8,4=\boxed{+1,109}\); within-channel rate effect \(7,2-9,509=\boxed{-2,309}\); net \(7,2-8,4=\boxed{-1,2}\) tỷ.
7. Decomposition phụ thuộc reference rates/order và không loại các thay đổi khác trong từng channel; nó là counterfactual số học, không chứng minh provider/payment mix là nguyên nhân.
8. Provider settlement timestamps/statements; bank value dates/match references; contractual SLA, reserve, payout calendar; payment failures/retries; booking-age and weekday distributions.

</details>

<details>
<summary>Đáp án Bài E–H</summary>

### Bài E — Settlement reconciliation

1. S-01: \(2,00-0,04-0,10=\boxed{1,86}\). S-02: \(1,50-0,03-0=\boxed{1,47}\).
2. Tổng expected payout \(1,86+1,47=\boxed{3,33}\) tỷ.
3. Tổng bank credits \(1,86+1,47=\boxed{3,33}\); net bank movement sau debit0,02 là \(\boxed{3,31}\) tỷ.
4. Expected net after additional fee adjustment \(3,33-0,02=\boxed{3,31}\), khớp net bank movement. Cần gắn debit0,02 với S-02 bằng reference, date, currency và provider advice; không trừ fee lần hai nếu đã nằm trong gross-to-net calculation.
5. Reserve0,10 không tự là fee/loss; đó là khoản giữ lại/receivable theo terms cho tới khi release/forfeit được xác định.
6. Settlement reference, provider, currency, amount, settled_at, bank value_date, bank transaction ID, batch ID, fee/reserve line và FX rate.
7. Một batch có thể payout nhiều bank lines; một bank credit có thể gộp nhiều settlement batches. Cũng có partial payout/FX split.
8. Ví dụ exception: “S-02 expected gross payout1,47 tỷ; bank credit1,47 tỷ; debit fee adjustment0,02 tỷ; net1,45 tỷ cho batch. Pending verification of debit reference and fee advice; owner Payments Ops; SLA due date…”

### Bài F — SQL review

1. Vấn đề: (a) bookings join payments nhiều rows làm lặp GBV; (b) adjustments thêm một chiều fanout nữa; (c) cash amount có thể là attempts/authorization chứ không phải settled; (d) không phân biệt event date/cohort windows; (e) không currency normalization; (f) không lọc snapshot/maturity; (g) không tách refunds/fees/reserves; (h) không dedupe booking/payment IDs; (i) không phân biệt captured/settled/bank matched.
2. Nếu một booking có 2 payment rows và 3 adjustment rows, join tạo tối đa 6 rows; gross_value bị lặp 6 lần. Payment amount cũng có thể bị nhân bởi adjustments.
3. Tạo booking_base một row/booking; aggregate credits một row/booking; aggregate cash allocations một row/booking với D7/D30 filters; rồi join các CTE đã unique về booking_id.
4. Payment amount có thể là authorized/captured/customer payment; bank cash cần provider settlement và bank value date, trừ fees/reserves/refunds theo đúng policy.
5. D7: payment timestamp \(\ge confirmed\_at\) và \(< confirmed\_at+7d\); D30 tương tự với30d. Chốt inclusive/exclusive boundary.
6. Uniqueness: GROUP BY booking_id HAVING COUNT(*)>1; referential integrity: payment allocations LEFT JOIN bookings WHERE booking_id IS NULL.
7. Giữ native currency, áp FX rate/source/date theo policy; không SUM VND, USD, THB raw amounts.
8. Xác minh source of truth, grain/keys, status lifecycle, timestamp/timezone, snapshot/watermark, duplicate and reconciliation coverage, fee/refund/FX logic.

### Bài G — Giả thuyết và kế hoạch

1. Giả thuyết cạnh tranh: provider payout SLA thay đổi; mix booking chuyển sang pay-later với kỳ hạn dài hơn; payment failures/retries tăng; weekend/month-end cutoff làm payout lùi; reserve/dispute tăng; tracking date thay đổi.
2. SLA: so contract version/provider statement; mix: booking-level payment terms and cohort; failure: attempt/decline/retry logs; calendar: weekday and bank calendar; reserve: provider reserve ledger; tracking: event schema and source timestamps.
3. Timing: cash đến muộn nhưng thu sau; collection risk: overdue/default/write-off; reconciliation issue: đã settled nhưng không match bank/ledger.
4. Aggregate rate có thể do booking amount, merchant/user risk, market và booking age khác nhau trong cùng channel; cần segment/standardization và SLA evidence.
5. Pilot routing: nếu policy/contract cho phép, randomize eligible merchants/users hoặc rollout theo market/time có comparison hợp lệ; giữ control, predefine cash D7/D30, failure, dispute, cost và customer impact.
6. Primary có thể là D30 collection hoặc time-to-settlement; guardrails gồm failure/chargeback rate và customer complaints/fees. Chọn một primary trước khi chạy.
7. Merchant/user có risk, ticket size và eligibility khác nhau có thể tự chọn pay-later; observational within-method comparison còn confounded.
8. Thứ tự: metric/source validation → booking/payment reconciliation → provider/bank settlement → cohort and mix → AR aging/dispute → pilot nếu cần.

### Bài H — Executive memo

Một memo tốt nêu date basis và không gọi cohort D7 là bank cash calendar month. Ví dụ:

> “Trong fixture, GBV confirmed tăng20%, từ10,0 lên12,0 tỷ VND; customer cash applied theo settlement date giảm21,35%, từ8,9 xuống7,0 tỷ. AR roll-forward cân bằng và closing AR tăng từ2,6 lên7,0 tỷ, tức tăng4,4 tỷ. Trên booking cohort đã mature, D7 collection giảm từ88,42% xuống63,16%, trong khi D30 giảm ít hơn từ96,84% xuống94,74%. Pay-later share tăng từ36,84% lên64,91% và D7 rate của pay-later giảm từ77,14% xuống45,95%, phù hợp với giả thuyết settlement lag nhưng chưa xác định nguyên nhân. Decomposition theo channel rates tháng 8 cho D7 counterfactual tháng 9 khoảng9,509 tỷ, thấp hơn actual7,2 tỷ khoảng2,309 tỷ; đây là phép phân rã mô tả, không phải causal attribution. Đề xuất Finance Ops và Data Engineering reconcile payment-provider-bank references; Payments Operations kiểm tra SLA/reserve/late payout; Collections phân tích AR aging và dispute. Dashboard cần D7/D30/D60 collection, P90 settlement days, unmatched amount và overdue AR; alert khi khoản unmatched quá SLA hoặc D30 collection dưới ngưỡng được Finance phê duyệt.”

</details>

## 15. Checklist nghiệm thu capstone

### 15.1. Business framing và metric

- [ ] Câu hỏi quyết định được viết rõ và gắn với người chịu trách nhiệm.
- [ ] GBV, net obligation, customer payment, provider settlement, bank cash, AR, refund và revenue được phân biệt.
- [ ] Mỗi metric có grain, numerator/denominator, event date, currency và timezone.
- [ ] Booking cohort view và cash posting view không bị trộn.
- [ ] D7/D30 chỉ so sánh cohorts đã đủ maturity và watermarks.

### 15.2. Data quality và reconciliation

- [ ] Booking IDs canonical và không duplicate.
- [ ] Payment allocations không bị nhân khi join adjustments/settlements.
- [ ] Cancellation/credit note/refund được phân biệt và không double count.
- [ ] Provider settlement được match với bank statement theo keys/date/currency.
- [ ] FX, fee, reserve, dispute và partial payment có logic rõ.
- [ ] AR roll-forward cân bằng và closing AR có aging.
- [ ] Unmatched records được phân loại, có age, owner và status.

### 15.3. Phân tích và diễn giải

- [ ] Booking count/AOV/mix đã được xem xét.
- [ ] Cash D7/D30/D60 được tính theo cohort.
- [ ] Payment method mix và within-method rates được báo.
- [ ] Decomposition ghi rõ reference rate và thứ tự thay thế.
- [ ] Timing, collection risk và reconciliation gap được phân biệt.
- [ ] Facts, calculations, hypotheses và unknowns được gắn nhãn.
- [ ] Không khẳng định causal driver chỉ từ aggregate two-month comparison.

### 15.4. Recommendation và communication

- [ ] Executive summary trả lời câu hỏi lãnh đạo.
- [ ] Mỗi hành động có owner, due date và output.
- [ ] Monitoring dashboard có metric definitions và refresh status.
- [ ] Threshold được Finance/Risk phê duyệt theo SLA/materiality.
- [ ] Escalation/runbook xác định rõ người nhận và thời gian phản hồi.
- [ ] Không gọi AR toàn bộ là bad debt hoặc D7 shortfall là loss.
- [ ] Report có source snapshot, query/code version và limitation.

## 16. Những điều cần nhớ

1. **Booking value không phải cash.** Booking confirmed có thể chưa thanh toán, bị credit note, được thanh toán một phần hoặc thu sau.
2. **Cash có nhiều mốc.** Customer payment, provider settlement và bank value date là các event khác nhau.
3. **Không trộn date basis.** Booking cohort trả lời “đã thu bao nhiêu từ cohort này sau X ngày”; cash posting month trả lời “tiền nào ghi nhận trong tháng”.
4. **AR cần aging.** Closing AR tăng không đồng nghĩa toàn bộ là bad debt; phải biết due date, dispute và SLA.
5. **Payment mix có thể thay đổi cash timing.** Cần xem cả tỷ trọng method và collection rate bên trong từng method.
6. **D7 thấp có thể phục hồi ở D30.** Phân biệt timing với credit loss bằng mature cohort, ultimate collection và overdue status.
7. **Decomposition không tự chứng minh nguyên nhân.** Counterfactual giữ rate cũ là phép phân rã số học; cần thêm evidence để kết luận causal.
8. **Join đúng grain trước khi cộng tiền.** Booking, payment, adjustment, settlement và bank transaction có thể có quan hệ one-to-many.
9. **Đối soát đến bank.** Không coi provider settlement hoặc captured payment là bank cash nếu chưa xác nhận.
10. **Khuyến nghị phải có owner và trigger.** Dashboard chỉ hữu ích khi có SLA, escalation, action và review.

**Kết luận của fixture:** GBV tăng **20%**, customer cash applied theo settlement date giảm **21,35%**, closing AR tăng **4,4 tỷ VND**. Booking cohort cho thấy D7 collection giảm mạnh nhưng D30 phục hồi phần lớn; đồng thời pay-later share tăng và D7 collection trong pay-later giảm. Mẫu hình phù hợp với giả thuyết settlement/collection lag và thay đổi payment mix. Bước tiếp theo là reconcile payment–provider–bank, kiểm tra SLA/reserve/aging và theo dõi cohorts trưởng thành trước khi kết luận có cash loss hoặc thay đổi chính sách thanh toán.

