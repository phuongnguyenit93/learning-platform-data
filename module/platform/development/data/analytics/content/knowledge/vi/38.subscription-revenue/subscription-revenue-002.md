# Quy đổi gói năm về MRR và loại khoản thu một lần theo quy ước báo cáo

Một doanh nghiệp phần mềm phục vụ chủ nhà và nhà quản lý chỗ ở bán **gói tháng**, **gói năm trả trước**, dịch vụ **thiết lập một lần** và **phí dùng vượt mức**. Trong tháng 12, đội thanh toán báo **83.700.000 VND** hóa đơn đã thu. Đội kinh doanh lại báo **MRR cuối tháng chỉ 7.000.000 VND** và **ARR run-rate 84.000.000 VND/năm**. Ba số có mâu thuẫn không?

**Không.** Hóa đơn/tiền mặt phản ánh **thời điểm lập và thanh toán hóa đơn**; MRR là **giá trị thuê bao lặp lại chuẩn hóa theo tháng tại một thời điểm**; ARR thường được tính **12 × MRR**, là tốc độ doanh thu thuê bao quy năm theo định nghĩa quản trị, **không phải tiền đã thu hay doanh thu kế toán đã ghi nhận**. Một gói năm 24 triệu VND trả ngay tháng 12 có thể đóng góp **2 triệu VND MRR**, không phải 24 triệu MRR. Một khoản **3 triệu VND phí thiết lập một lần** không được cộng vào MRR, dù khách trả cùng hóa đơn. Và khoản **36 triệu VND thu trước cho gói bắt đầu 01/01** chưa đóng góp MRR tại **31/12**.

Bài **“Quy đổi gói năm về MRR và loại khoản thu một lần theo quy ước báo cáo”** thuộc chương **Doanh thu thuê bao**, module **DATA_ANALYTICS**. Ta sẽ chuyển câu hỏi kinh doanh thành hợp đồng chỉ số có thể kiểm toán, dùng **Python/pandas** dựng bảng hợp đồng, xác định thuê bao active đúng ngày, phân loại invoice line items, tính MRR/ARR, xây MRR bridge theo new/churn, đối soát billings/cash và kiểm tra các trường hợp biên.

> **Toàn bộ hợp đồng, tài khoản, giá, kỳ hạn, thời điểm và hóa đơn trong bài là dữ liệu giả định để học tập**, không phải dữ liệu của một doanh nghiệp thực. Các phép tính MRR/ARR là **quy ước đo lường quản trị** minh họa, không thay thế chính sách kế toán VAS/IFRS, ghi nhận doanh thu, thuế hoặc báo cáo tài chính đã được Finance phê duyệt. Mã Python được biên soạn cho thực hành; lượt ghi Markdown này **không thực thi Python hoặc Content QA chuyên môn STEP 6**.

## 1. Mục tiêu học tập

Sau bài, người học có thể:

1. Phân biệt **MRR**, **ARR**, **recurring billings**, **cash collected** và **recognized subscription revenue**.
2. Chốt đơn vị phân tích là **subscription**, **account**, **invoice line** và **snapshot date**.
3. Quy đổi gói **12 tháng → net recurring contract amount / 12**, gói **1 tháng → amount / 1**.
4. Không cộng **toàn bộ upfront annual invoice** vào một tháng MRR.
5. Không cộng **phí setup, onboarding, migration, hardware, usage overage không cam kết** vào MRR nếu contract không định nghĩa là recurring.
6. Nhận diện **gói trả trước nhưng chưa tới service start date** và loại khỏi MRR as-of.
7. Xử lý **trial/free plan** với **0 paid recurring consideration**.
8. Áp dụng quy tắc thời gian **effective_start ≤ as_of < effective_end**.
9. Biết vì sao **hủy có hiệu lực giữa tháng** làm MRR cuối tháng khác **dịch vụ đã cung cấp trong tháng**.
10. Phân biệt **list price, contracted net recurring amount, discounts, taxes**.
11. Xây MRR bridge gồm **opening, new, expansion, contraction, churn, reactivation** và closing.
12. Tính **monthly recognized run rate**, nhưng không nhầm với bút toán kế toán.
13. Tính **paid subscribers** và **ARPA**, tránh nhân bản account khi có nhiều subscription.
14. Hiểu **ARR=MRR×12** là run-rate ở thời điểm snapshot, không tự là forecast hoặc contracted ARR của cả năm.
15. Chọn **billing month**, **cash month** và **service month** đúng nguồn và đúng mục đích.
16. Kiểm tra **invoice retry, duplicate subscription events, prorations, cancellation credits và outstanding receivables**.
17. Phân tích nhạy cảm với **price discount, upcoming renewals, prepaid future service**.
18. Trình bày báo cáo có căn cứ và đề xuất QA thay vì cố làm MRR bằng doanh số thu tiền.

## 2. Câu hỏi kinh doanh và hợp đồng MRR

**Câu hỏi của bài:** “Tại thời điểm kết thúc tháng 12/2026, tổng giá trị recurring hợp đồng đang có hiệu lực **quy về một tháng** là bao nhiêu? Nó thay đổi ra sao so với cuối tháng 11? Vì sao hóa đơn/tiền thu tháng 12 lớn hơn nhiều lần MRR?”

### 2.1. Scope và snapshot

| Thuộc tính | Quy ước dùng trong bài | Điều cần hiểu |
| --- | --- | --- |
| **Thời điểm so sánh đầu kỳ** | **30/11/2026 23:59:59 UTC** | Snapshot MRR cuối tháng 11 |
| **Thời điểm kết thúc kỳ** | **31/12/2026 23:59:59 UTC** | Snapshot MRR cuối tháng 12 |
| **Hóa đơn và dòng tiền** | Từ **01/12 00:00** đến **trước 01/01/2027 00:00 UTC** | Cộng invoice/cash **theo tháng sự kiện** |
| **Paid service start** | Thời điểm quyền dùng trả phí có hiệu lực | Không nhất thiết bằng invoice date |
| **Paid service end** | Biên kết thúc quyền dùng trả phí (exclusive) | Bao gồm hủy có hiệu lực sớm |
| **Term months** | Gói 1 tháng hoặc 12 tháng | Bài quy đổi recurring amount/term months |
| **Recurring contracted amount** | Giá trị thuần đã cam kết cho term (chưa VAT) | Không lấy list price nếu đã có discount |
| **Trial** | Không có paid recurring consideration | MRR=0 khi chưa chuyển paid có hiệu lực |
| **Nonrecurring/variable charges** | Setup, một lần và usage overage không có minimum commitment | MRR=0 theo contract chính |
| **Currency** | VND | Không cộng ngoại tệ trước khi quy đổi đúng policy |
| **Renewal/discount** | Không tự giả định renewal tương lai | ARR không phải tiền chắc chắn sẽ thu |

### 2.2. Định nghĩa toán học

Với subscription \(s\), giá trị recurring **thuần** của **một kỳ hợp đồng chuẩn hóa** là \(C_s\) VND, thời lượng kỳ là \(T_s\) tháng và có hiệu lực paid tại \(t\):

\[
\boxed{
mrr_s(t)=
\frac{C_s}{T_s}\,
\mathbf{1}\!\left(
start_s\le t<end_s
\right)
\mathbf{1}\!\left(C_s>0\right).
}
\]

Tổng:

\[
\boxed{
MRR(t)=\sum_{s}mrr_s(t).
}
\]

Đối với bài này, \(T_s\in\{1,12\}\). Một gói **24 triệu VND/12 tháng** tạo **2 triệu VND MRR** ở những snapshot active; không tạo 24 triệu MRR tại ngày thanh toán.

**Mẫu số là thời gian cam kết dịch vụ**, không phải số tháng còn lại tại snapshot. Ví dụ gói 12 triệu cho 12 tháng bắt đầu tháng 10, ở cuối tháng 12 còn 9 tháng, MRR vẫn **1 triệu**, không phải \(12/9≈1,333\) triệu.

### 2.3. Quy tắc thời gian nửa mở

Bài sử dụng khoảng active:

\[
\boxed{
start\_at\le t<end\_at.
}
\]

- Bắt đầu đúng **01/12 00:00**: được tính ở snapshot cuối tháng 12.
- Kết thúc đúng **01/12 00:00**: **không** được tính ở bất kỳ thời điểm nào trong tháng 12 theo hợp đồng đó.
- Kết thúc sớm **16/12 00:00**: không được tính trong MRR cuối tháng 12 dù tháng 12 có thể đã cung cấp dịch vụ trước ngày hủy.
- Bắt đầu **01/01 00:00**: không được tính tại **31/12 23:59:59** dù invoice đã thu tháng 12.
- Gói **trial free** chưa trả phí có MRR=0, không lấy list price dự kiến cho thời gian chưa có hợp đồng trả tiền.

Với thực tế có **nhiều subscription / account**, MRR tổng tính theo **subscription active**; số **paid accounts** mới cần `nunique(account_id)`.

## 3. Phân biệt MRR, ARR, invoice và revenue kế toán

| Chỉ số | Một hàng đầu vào | Đồng hồ | Nó trả lời câu hỏi nào? |
| --- | --- | --- | --- |
| **MRR** | Subscription recurring contract | **Active as-of** | Nếu chuẩn hóa hợp đồng hiện hành về một tháng, đang có bao nhiêu recurring value? |
| **ARR run-rate** | Từ MRR point-in-time | **Active as-of** | MRR×12 tương đương tốc độ quy năm bao nhiêu? |
| **Recurring billings** | Invoice line recurring | **Issued/invoice date** | Tháng này lập hóa đơn recurring bao nhiêu? |
| **One-time billings** | Invoice line setup/onboarding | **Issued date** | Tháng này lập hóa đơn dịch vụ một lần bao nhiêu? |
| **Variable usage billings** | Invoice line metered usage | **Issued date** | Thu usage không cam kết bao nhiêu? |
| **Cash collected** | Payment/settlement transaction | **Actual cash date** | Tháng này thật nhận được bao nhiêu tiền? |
| **Recognized revenue** | Revenue schedule + contract | **Service/obligation time** | Doanh thu được ghi nhận theo chính sách kế toán nào? |
| **Deferred revenue / contract liability** | Prepayment/service obligation | **Accounting close** | Tiền đã nhận nhưng dịch vụ chưa earned là bao nhiêu? |

**MRR không phải cash và không phải recognized revenue.** Nó được dùng để theo dõi **quy mô recurring business**, với các quy tắc của SaaS/subscription analytics; không được dùng thay bút toán accrual của Finance.

### 3.1. ARR cũng không phải annual invoice revenue

\[
\boxed{
ARR_{\mathrm{run\ rate}}(t)=12\times MRR(t).
}
\]

Ở cuối tháng 12, nếu MRR là **7m VND**, ARR run-rate là **84m VND/năm**. Điều đó **không** nói chắc chắn doanh nghiệp sẽ thu 84m trong 12 tháng tới; có thể churn, expansion, giảm giá, payment failure, fx và renewal không chắc chắn.

Ngoài ra, **contracted ARR** hoặc **annual recurring revenue theo cơ sở ký hợp đồng** có thể tính bằng phương pháp khác trong hệ thống bán hàng. Bài chỉ định nghĩa **ARR=12×MRR active**, tránh dùng hai nhãn lẫn lộn.

### 3.2. Setup fee không làm thuê bao recurring mạnh hơn

Nếu một khách trả:

- **24.000.000 VND** cho quyền dùng phần mềm **12 tháng**;
- **3.000.000 VND** phí **thiết lập một lần**;

thì dưới contract bài:

\[
\boxed{
MRR_{\mathrm{subscription}}=24.000.000/12
=2.000.000\text{ VND},
}
\]

không phải:

\[
\frac{24.000.000+3.000.000}{12}
=2.250.000\text{ VND}.
\]

Việc setup fee có phải ghi nhận doanh thu kế toán ngay hoặc phân bổ theo thời hạn thuê bao phụ thuộc **performance obligations**, khả năng phân biệt dịch vụ, hợp đồng và chuẩn mực — **không quyết định MRR**. Một khoản thu một lần có thể là **deferred accounting revenue**, nhưng vẫn là **nonrecurring** theo hợp đồng MRR.

### 3.3. Usage overage: recurring usage ≠ committed recurring

Phí usage **700.000 VND** tháng 12 phát sinh do sử dụng vượt mức. Nếu **không có minimum commitment và số lượng biến động**, bài **loại nó khỏi MRR** dù khách có thể bị tính phí tương tự nhiều tháng.

Trong một mô hình khác, **minimum committed usage** hoặc **contractual platform fee lặp lại** có thể được định nghĩa vào recurring base. Cần version và quy tắc rõ, không tự “annualize” usage month gần nhất rồi gắn nhãn MRR mà không có hợp đồng.

## 4. Bộ dữ liệu giả định: mười subscription

Các account A01–A10 giả định **không bị trùng danh tính**. Mỗi account có một subscription record trong ví dụ; production có thể có nhiều seat/package thuộc một account, subscription amendments và các entitlement overlap.

### 4.1. Bảng hợp đồng

| Sub | Account | Kiểu gói | Paid effective start (UTC) | Paid effective end (exclusive) | Recurring fee/term | MRR khi active |
| --- | --- | --- | --- | --- | ---: | ---: |
| **S01** | A01 | Annual Core | **01/11/2026** | 01/11/2027 | **12.000.000 / 12 tháng** | **1.000.000** |
| **S02** | A02 | Annual Pro | **01/12/2026** | 01/12/2027 | **24.000.000 / 12 tháng** | **2.000.000** |
| **S03** | A03 | Monthly Core | **01/11/2026** | Không định trước | **800.000 / 1 tháng** | **800.000** |
| **S04** | A04 | Monthly Plus | **01/12/2026** | Không định trước | **1.200.000 / 1 tháng** | **1.200.000** |
| **S05** | A05 | Annual Starter | **01/10/2026** | 01/10/2027 | **6.000.000 / 12 tháng** | **500.000** |
| **S06** | A06 | Monthly Legacy | 01/11/2026 | **01/12/2026 — churn** | **600.000 / tháng** | **600.000 trước khi churn** |
| **S07** | A07 | Annual Pro | **15/12/2026** | 15/12/2027 | **18.000.000 / 12 tháng** | **1.500.000** |
| **S08** | A08 | **Free trial** | 15/12/2026 | 15/01/2027 | **0** | **0** |
| **S09** | A09 | Annual Legacy, **hủy sớm** | 01/09/2026 | **16/12/2026** | **12.000.000 / 12 tháng** | **1.000.000 trước khi churn** |
| **S10** | A10 | Annual Enterprise, **trả trước** | **01/01/2027** | 01/01/2028 | **36.000.000 / 12 tháng** | **3.000.000 chỉ từ Jan 2027** |

**Đơn hủy S09:** bảng này đã có ngày **hủy có hiệu lực** 16/12. Việc khách đã trả tiền tháng 9 **không có nghĩa** MRR tiếp tục đến hết thời hạn gói ghi ban đầu. Số tiền hoàn, phí hủy, nghĩa vụ còn phải cung cấp và ghi nhận doanh thu kế toán là **một bài đối soát riêng**; dữ liệu dựng **không giả định hoàn hay không hoàn tiền**, nên không dùng MRR bridge để tự suy tiền refund.

**S08 trial:** không có paid recurring consideration tại snapshot. Nếu sau đó trả phí, cần **conversion event có hiệu lực**, không tự gắn giá niêm yết dự kiến vào MRR cuối tháng 12.

### 4.2. Snapshot cuối tháng 11 và tháng 12

| Subscription | MRR 30/11 | MRR 31/12 | Biến động |
| --- | ---: | ---: | ---: |
| S01 | 1.000.000 | 1.000.000 | 0 |
| S02 | 0 | **2.000.000** | +2.000.000 |
| S03 | 800.000 | 800.000 | 0 |
| S04 | 0 | **1.200.000** | +1.200.000 |
| S05 | 500.000 | 500.000 | 0 |
| S06 | **600.000** | **0** | −600.000 |
| S07 | 0 | **1.500.000** | +1.500.000 |
| S08 | 0 | 0 | 0 — trial |
| S09 | **1.000.000** | **0** | −1.000.000 |
| S10 | 0 | 0 | 0 — paid start tương lai |
| **Tổng MRR** | **3.900.000** | **7.000.000** | **+3.100.000** |

Cuối tháng 12, các subscription có MRR dương là:

\[
\boxed{
\{S01,S02,S03,S04,S05,S07\},
}
\]

tức **6 paid subscriptions**, trong ví dụ cũng là **6 paid accounts**.

### 4.3. Quy đổi gói năm về MRR cuối kỳ

| Thành phần | Subscription | MRR cuối tháng 12 |
| --- | --- | ---: |
| **Annual active** | S01 | 1.000.000 |
| Annual active | S02 | 2.000.000 |
| Annual active | S05 | 500.000 |
| Annual active | S07 | 1.500.000 |
| **Tổng MRR annual normalized** | | **5.000.000** |
| **Monthly active** | S03 | 800.000 |
| Monthly active | S04 | 1.200.000 |
| **Tổng MRR monthly plans** | | **2.000.000** |
| **Tổng MRR** | 6 paid subscriptions | **7.000.000** |

\[
\boxed{
MRR_{Dec31}
=5.000.000+2.000.000
=7.000.000\ \text{VND}.
}
\]

\[
\boxed{
ARR_{\mathrm{run\ rate},Dec31}
=12\times7.000.000
=\boxed{84.000.000\text{ VND/năm}}.
}
\]

**Không cộng 36 triệu S10 vào cuối tháng 12** dù đã có tiền: S10 bắt đầu quyền dùng trả phí **01/01/2027**. Cũng không tính S08 trial theo giá niêm yết giả định.

### 4.4. Paid accounts và ARPA

\[
\boxed{
PaidAccounts_{Dec31}=6,
\qquad
ARPA_{Dec31}
=\frac{MRR_{Dec31}}{PaidAccounts_{Dec31}}
=\frac{7m}{6}
\approx1.166.667\text{ VND/account/tháng}.
}
\]

Nếu một account có hai subscriptions, MRR của hai subscriptions có thể được cộng theo contract, nhưng **paid accounts vẫn đếm account ID duy nhất**. Không lấy số invoice lines làm số subscribers.

## 5. MRR bridge: new, expansion, contraction, churn

### 5.1. Cầu nối cuối tháng 11 → cuối tháng 12

Theo hợp đồng giả định:

| Phân loại | Subscription | MRR effect |
| --- | --- | ---: |
| **Opening MRR 30/11** | S01, S03, S05, S06, S09 | **3.900.000** |
| **New paid MRR** | S02 | +2.000.000 |
| New paid MRR | S04 | +1.200.000 |
| New paid MRR | S07 | +1.500.000 |
| **Tổng new paid MRR** | | **+4.700.000** |
| **Churn MRR** | S06 | −600.000 |
| Churn MRR | S09 | −1.000.000 |
| **Tổng churn MRR** | | **−1.600.000** |
| Expansion MRR | Không có | 0 |
| Contraction MRR | Không có | 0 |
| Reactivation MRR | Không có | 0 |
| **Closing MRR 31/12** | | **7.000.000** |

\[
\boxed{
ClosingMRR
=OpeningMRR
+New+Expansion+Reactivation
-Contraction-Churn.
}
\]

Trong ví dụ:

\[
\boxed{
7{,}0m
=3{,}9m+4{,}7m+0+0-0-1{,}6m.
}
\]

**Phải version taxonomy:** nếu một khách từng churn từ lâu rồi quay lại, đó có thể là **reactivation**, không phải “new customer”. Nếu một account chuyển từ monthly sang annual, cần xử lý **upgrade/migration** để không báo nhầm một churn+new dù account vẫn liên tục active.

### 5.2. Một số tỷ lệ hữu ích nhưng không thể suy nhân quả

Trên cohort subscription có MRR dương ở **30/11**:

- Opening base: **3,9m**.
- Churned MRR trong tháng: **1,6m**.
- Retained opening MRR: **2,3m**.

\[
\boxed{
GrossRevenueRetention_{\mathrm{simple}}
=\frac{3{,}9m-1{,}6m}{3{,}9m}
=\frac{2{,}3}{3{,}9}
\approx58{,}97\%.
}
\]

Không có expansion hoặc contraction của các subscription giữ lại trong demo, nên **Net Revenue Retention trên opening base** cũng **58,97%**. **New MRR 4,7m không được cộng vào NRR của opening cohort**.

Cỡ mẫu mở đầu chỉ **5 paid accounts**, trong đó hai churn; các tỷ lệ này rất bất ổn, không đủ để kết luận retention dài hạn của sản phẩm.

### 5.3. New MRR không phải new cash

S02 +2m MRR nhưng invoice annual thu **24m**, S07 +1,5m MRR nhưng invoice thu **18m**. Do đó **new MRR tháng 12 =4,7m** không có nghĩa cash new contracts chỉ là 4,7m; billings trả trước có giá trị thời điểm khác.

## 6. Tháng 12 có 83,7 triệu VND billings/cash từ đâu?

### 6.1. Hóa đơn theo line item

Bảng minh họa **7 invoice lines** (giả định đều đã thanh toán thành công trong tháng 12, dù ngày lập và ngày nhận tiền có thể khác):

| Invoice | Gắn với | Loại line | Ngày lập | Ngày nhận tiền | Amount VND | Có đưa vào MRR tháng 12 không? |
| --- | --- | --- | --- | --- | ---: | --- |
| **I01** | S02 | Recurring **annual** | 01/12 | 03/12 | **24.000.000** | **Có — MRR 2.000.000** |
| **I02** | S03 | Recurring **monthly** | 01/12 | 01/12 | **800.000** | **Có — MRR 800.000** |
| **I03** | S04 | Recurring **monthly** | 01/12 | 02/12 | **1.200.000** | **Có — MRR 1.200.000** |
| **I04** | S07 | Recurring **annual** | 15/12 | 17/12 | **18.000.000** | **Có — MRR 1.500.000** |
| **I05** | S10 | Recurring **annual, prepaid future** | 20/12 | 25/12 | **36.000.000** | **Chưa: paid start 01/01** |
| **I06** | S02 | **Setup một lần** | 10/12 | 12/12 | **3.000.000** | **Không** |
| **I07** | S03 | **Usage overage không cam kết** | 20/12 | 21/12 | **700.000** | **Không** |
| **Tổng** | | | | | **83.700.000** | **MRR phải tính từ subscriptions, không từ tổng invoice** |

Tổng recurring invoices **billed** trong tháng 12:

\[
24m+0{,}8m+1{,}2m+18m+36m
=\boxed{80{,}0m}.
\]

Trong đó:

- **44m** thuộc các recurring subscription **đã bắt đầu trong tháng 12** (S02/S03/S04/S07).
- **36m** là **hóa đơn trả trước cho subscription S10 chỉ bắt đầu 01/01/2027**.
- **3,7m** còn lại là **3m setup +0,7m usage không cam kết**, **không tạo MRR**.

\[
\boxed{
83{,}7m\ \text{billed}
=80{,}0m\ \text{recurring invoices}
+3{,}7m\ \text{non-MRR lines}.
}
\]

Cũng có thể phân rã:

\[
\boxed{
83{,}7m
=44m\ (\text{started recurring lines})
+36m\ (\text{future prepaid})
+3{,}7m\ (\text{non-MRR}).
}
\]

**Không lấy 80m/12 làm MRR 6,67m**: tổng invoice tháng 12 vừa bao gồm gói annual tương lai S10, vừa **không có invoice Dec cho gói annual active S01/S05** (vì chúng đã thanh toán ở tháng khác), đồng thời **không phản ánh hủy S06/S09**.

### 6.2. Cẩn thận khi invoice và cash cùng tháng

Ở ví dụ, **mọi invoice line đều được trả trong tháng 12** nên:

\[
\boxed{
DecemberBillings=DecemberCashCollected=83{,}7m.
}
\]

Đây là **kết quả dựng**, không phải đẳng thức chung. Nếu I05 được lập 20/12 nhưng thanh toán ngày 04/01, **billings tháng 12 vẫn có 36m**, còn **cash tháng 12 sẽ giảm 36m**; MRR tháng 12 **vẫn 7m** vì S10 chưa active và các hợp đồng khác không đổi.

Ở hệ thống thật, cần phân biệt **invoice issued, amount due, payments succeeded, processor settlement và bank receipt**. Nếu processor giữ reserve hoặc thanh toán T+N, cash-at-bank có thể khác payments captured.

### 6.3. Những khoản không có invoice tháng 12 vẫn có MRR

- **S01** đã bắt đầu 01/11 và prepaid annual ở tháng 11: **vẫn 1m MRR cuối tháng 12**.
- **S05** bắt đầu 01/10 và prepaid annual ở tháng 10: **vẫn 0,5m MRR cuối tháng 12**.

Một phép tính từ bảng invoice Dec **không thể tái tạo MRR end-of-month chính xác** nếu không có **subscription state/history**. MRR phải đến từ **current recurring contractual state**, không phải tổng tiền có trong batch invoice của tháng.

## 7. MRR, recognized revenue và tiền thu trước không cùng một con số

### 7.1. S07 bắt đầu giữa tháng

S07 gói annual **18m/12 tháng**, bắt đầu **15/12/2026 00:00 UTC**:

- MRR ở **31/12**: **1,5m VND** vì subscription đã active.
- Số tiền invoice và thu Dec: **18m VND**.
- Nếu **giả định riêng** Finance cho phép phân bổ service revenue **theo ngày thực cung cấp** trên hợp đồng 365 ngày từ 15/12/2026 đến trước 15/12/2027, số ngày service trong Dec là **17 ngày**.

Do đó một minh họa về earned revenue **chỉ cho S07**:

\[
\boxed{
Revenue_{\mathrm{S07,Dec}}^{\mathrm{illustrative}}
=18.000.000\times\frac{17}{365}
\approx838.356\text{ VND}.
}
\]

Con số **838.356 VND** khác **1,5m MRR** và **18m cash**. Đây không phải hướng dẫn bắt buộc cho mọi hợp đồng; tiêu chuẩn kế toán, cách xác định nghĩa vụ, lập lịch ghi nhận, ngày hiệu lực, partial periods và rounding do Finance xác nhận.

### 7.2. S10 trả trước nhưng chưa có dịch vụ

S10 invoice **36m** ngày 20/12, khách trả **25/12**, quyền dùng trả phí bắt đầu **01/01/2027**:

| Thước đo tại tháng 12 | Kết quả riêng S10 |
| --- | ---: |
| Invoice billed tháng 12 | **36.000.000 VND** |
| Cash collected tháng 12 | **36.000.000 VND** |
| MRR tại 31/12 | **0** |
| ARR run-rate tại 31/12 | **0** |
| Earned subscription service revenue tháng 12 nếu chưa có nghĩa vụ nào hoàn thành | **0**, theo giả định này |

Trong accounting thực, cash prepaid có thể sinh **contract liability/deferred revenue**, subject to tax/classification và điều khoản hợp đồng. **Không được ghi 36m là revenue tháng 12 chỉ vì đã nhận tiền.**

### 7.3. S09 hủy giữa kỳ năm trả trước

S09 ban đầu là annual 12m với 1m normalized MRR, nhưng hủy có hiệu lực **16/12**:

- MRR cuối tháng 11: **1m**.
- MRR cuối tháng 12: **0**.
- Churn MRR theo December closing bridge: **−1m**.
- **Không thể suy từ MRR** số tiền khách đã được hoàn, nghĩa vụ hoàn, doanh thu earned tới ngày hủy, termination fee hoặc chargeback.

Bộ ví dụ không cung cấp refund policy và cash entries liên quan S09 trong tháng 12; do đó **không đưa ra kết luận kế toán hoặc dòng tiền cho S09** từ mô hình MRR.

### 7.4. Khuyến mãi và list price

Nếu hợp đồng năm có giá niêm yết **12m**, nhưng khách đã ký giá **9,6m cho term 12 tháng** vì giảm **2,4m** trên phần recurring:

\[
\boxed{
MRR_{\mathrm{net\ contracted,\ first\ term}}
=\frac{9{,}6m}{12}
=0{,}8m.
}
\]

Không tự dùng \(12m/12=1m\) chỉ vì bảng price catalog vẫn ghi 12m. Nếu giảm giá chỉ áp dụng **năm đầu**, cũng không tự nâng MRR ở kỳ renewal thành 1m **trước khi renewal có hiệu lực hoặc được cam kết theo contract rule**.

**Voucher một lần trả cho khách, credit note, khuyến mãi partner-funded và contra-revenue** có thể phải xử lý khác nhau. Cần chốt **“net recurring amount”** ở cấp hợp đồng, không cộng/trừ mọi promotion line vào MRR một cách máy móc.

## 8. Bẫy về thời điểm, mẫu số và cách cộng chỉ số

### 8.1. Cộng MRR theo ngày có được không?

MRR là **snapshot stock metric**. Nếu một subscription active 30 ngày với MRR 1m, cộng 30 dòng daily snapshot sẽ cho **30m**, nhưng không phải tháng đó có 30m MRR hay revenue. Với báo cáo hàng tháng, dùng **point-in-time snapshot** hoặc một phương pháp average MRR được định nghĩa riêng.

\[
\boxed{
MRR_{Dec31}=\sum_s mrr_s(Dec31),
}
\]

không phải \(\sum_{d=1}^{31}MRR_d\).

### 8.2. Monthly price không tự bằng recurring cash

S03 recurring monthly **800k** có invoice Dec **800k**, nên trong dữ liệu dựng MRR và cash tháng 12 trùng 800k. Nhưng nếu khách trả chậm tháng 1, **MRR Dec vẫn 800k** trong contract policy nếu subscription còn trả phí hiệu lực và chưa bị suspended. Nếu gói bị tạm ngừng do payment failure, cần một **subscription status rule** rõ để xác định còn active hay không.

### 8.3. Không coi trial, booked pipeline, failed payments là paid active

| Trường hợp | MRR ở Dec31 theo contract chính |
| --- | --- |
| Trial S08 có giá 0 | **0** |
| Gói S10 đã thanh toán nhưng start Jan1 | **0** |
| Annual S09 đã hủy hiệu lực Dec16 | **0** |
| S06 end Dec1 | **0** |
| Gói annual đang active dù không xuất hóa đơn mới | **MRR dương** |
| Invoice setup một lần | **0 MRR** |
| Metered overage không cam kết | **0 MRR** |

Trong hệ thống production, **invoice fraud, bad debt, failed payment, pause, past-due grace period** và **contract signed but unactivated** phải có field/trạng thái và contract riêng. Không thể suy active chỉ từ invoice có số tiền dương.

### 8.4. MRR bridge và paid account bridge khác nhau

Giữa Nov EOM và Dec EOM:

- Paid subscription count: **5 → 6**.
- New paid subscriptions: **+3** (S02/S04/S07).
- Churned paid subscriptions: **−2** (S06/S09).
- Net paid subscriptions: **+1**.

Nhưng MRR: **3,9m → 7m**, tăng **3,1m**. Số subscriber tăng 20%, MRR tăng \((7-3,9)/3,9≈79,49\%\) vì mix giá của new/churn khác nhau. **Không đánh đồng customer count growth với MRR growth**.

## 9. Thực hành Python: dựng hợp đồng và phân loại recurring

Các ô tiếp theo tự tạo dữ liệu giả định, dùng **Python/pandas, NumPy** và thêm **matplotlib** ở phần trực quan. Chạy **theo thứ tự** khi học. Mã chưa được thực thi trong lượt ghi Markdown này; các assertions được soạn để người học và bước QA sau kiểm chứng.

### Ô 1 — Khai báo ngày snapshot và quy ước thời gian

~~~python
import numpy as np
import pandas as pd

NOV_EOM = pd.Timestamp("2026-11-30T23:59:59Z")
DEC_EOM = pd.Timestamp("2026-12-31T23:59:59Z")
JAN_BEGIN = pd.Timestamp("2027-01-01T00:00:00Z")

DEC_BEGIN = pd.Timestamp("2026-12-01T00:00:00Z")
DEC_END_EXCLUSIVE = JAN_BEGIN
METRIC_VERSION = "paid_effective_mrr_net_recurring_v1"

assert NOV_EOM < DEC_BEGIN <= DEC_EOM < JAN_BEGIN
assert NOV_EOM.tzinfo is not None
assert DEC_EOM.tzinfo is not None

print("MRR version:", METRIC_VERSION)
print("Prior:", NOV_EOM)
print("Current:", DEC_EOM)
print("Invoice interval:", DEC_BEGIN, DEC_END_EXCLUSIVE)
~~~

**Dùng timezone-aware UTC** để tránh trường hợp bắt đầu 01/01 theo timezone ad/account nhưng snapshot dữ liệu ở 31/12 UTC. Phải lưu cả platform-local date nếu Finance dùng timezone khác cho kỳ kế toán.

### Ô 2 — Tạo mười subscription records

~~~python
sub_specs = [
    # subscription, account, plan, start, end exclusive,
    # term months, recurring net fee VND, note
    ("S01", "A01", "annual_core",
     "2026-11-01", "2027-11-01", 12, 12_000_000, "paid"),
    ("S02", "A02", "annual_pro",
     "2026-12-01", "2027-12-01", 12, 24_000_000, "paid"),
    ("S03", "A03", "monthly_core",
     "2026-11-01", None, 1, 800_000, "paid"),
    ("S04", "A04", "monthly_plus",
     "2026-12-01", None, 1, 1_200_000, "paid"),
    ("S05", "A05", "annual_starter",
     "2026-10-01", "2027-10-01", 12, 6_000_000, "paid"),
    ("S06", "A06", "monthly_legacy",
     "2026-11-01", "2026-12-01", 1, 600_000, "churned"),
    ("S07", "A07", "annual_pro",
     "2026-12-15", "2027-12-15", 12, 18_000_000, "paid"),
    ("S08", "A08", "trial_free",
     "2026-12-15", "2027-01-15", 1, 0, "trial"),
    ("S09", "A09", "annual_legacy",
     "2026-09-01", "2026-12-16", 12, 12_000_000, "churned"),
    ("S10", "A10", "annual_enterprise",
     "2027-01-01", "2028-01-01", 12, 36_000_000, "future_prepaid"),
]

subscriptions = pd.DataFrame(
    sub_specs,
    columns=[
        "subscription_id", "account_id", "plan",
        "paid_start_text", "paid_end_text",
        "term_months", "net_recurring_fee_vnd", "note",
    ],
)
subscriptions["paid_start_at_utc"] = pd.to_datetime(
    subscriptions["paid_start_text"], utc=True
)
subscriptions["paid_end_at_utc"] = pd.to_datetime(
    subscriptions["paid_end_text"], utc=True
)

assert len(subscriptions) == 10
assert subscriptions["subscription_id"].is_unique
assert subscriptions["account_id"].is_unique  # chỉ demo
assert set(subscriptions["term_months"]) == {1, 12}
assert subscriptions["net_recurring_fee_vnd"].ge(0).all()
assert subscriptions["paid_start_at_utc"].notna().all()
assert (
    subscriptions["paid_end_at_utc"].isna()
    | subscriptions["paid_end_at_utc"].gt(
        subscriptions["paid_start_at_utc"]
    )
).all()

print(subscriptions[[
    "subscription_id", "account_id", "plan",
    "paid_start_at_utc", "paid_end_at_utc",
    "term_months", "net_recurring_fee_vnd",
]].to_string(index=False))
~~~

Trong dữ liệu thực, **subscription ID có thể có nhiều amendment/version rows**. Cần dựng trạng thái hiệu lực theo as-of trước khi tính, không chỉ lấy `MAX(updated_at)` mà bỏ qua effective-dating và scheduled cancellation.

### Ô 3 — Chuẩn hóa net recurring fee thành monthly run rate

~~~python
subscriptions["normalized_mrr_vnd"] = (
    subscriptions["net_recurring_fee_vnd"]
    / subscriptions["term_months"]
)

assert subscriptions["term_months"].gt(0).all()
assert subscriptions["normalized_mrr_vnd"].notna().all()
assert subscriptions["normalized_mrr_vnd"].ge(0).all()

normalized_by_id = (
    subscriptions.set_index("subscription_id")
    ["normalized_mrr_vnd"]
)

assert normalized_by_id.loc["S01"] == 1_000_000
assert normalized_by_id.loc["S02"] == 2_000_000
assert normalized_by_id.loc["S03"] == 800_000
assert normalized_by_id.loc["S04"] == 1_200_000
assert normalized_by_id.loc["S05"] == 500_000
assert normalized_by_id.loc["S06"] == 600_000
assert normalized_by_id.loc["S07"] == 1_500_000
assert normalized_by_id.loc["S08"] == 0
assert normalized_by_id.loc["S09"] == 1_000_000
assert normalized_by_id.loc["S10"] == 3_000_000

print(subscriptions[[
    "subscription_id", "term_months",
    "net_recurring_fee_vnd", "normalized_mrr_vnd",
]].to_string(index=False))
~~~

Cột `normalized_mrr_vnd` là **giá trị khi gói paid active**; **chưa phải đóng góp vào MRR tại snapshot**. S10 có normalized MRR **3m** nhưng đóng góp tại Dec31 **0** vì chưa đến ngày start.

### Ô 4 — Hàm trạng thái active as-of, giữ biên nửa mở

~~~python
def active_subscriptions_asof(df, as_of):
    active_mask = (
        df["paid_start_at_utc"].le(as_of)
        & (
            df["paid_end_at_utc"].isna()
            | df["paid_end_at_utc"].gt(as_of)
        )
        & df["net_recurring_fee_vnd"].gt(0)
    )
    return df.loc[active_mask].copy()

nov_active = active_subscriptions_asof(
    subscriptions, NOV_EOM
)
dec_active = active_subscriptions_asof(
    subscriptions, DEC_EOM
)

assert nov_active["subscription_id"].tolist() == [
    "S01", "S03", "S05", "S06", "S09"
]
assert dec_active["subscription_id"].tolist() == [
    "S01", "S02", "S03", "S04", "S05", "S07"
]
assert not dec_active["subscription_id"].isin(
    ["S06", "S08", "S09", "S10"]
).any()
assert nov_active["account_id"].nunique() == 5
assert dec_active["account_id"].nunique() == 6

print("Active November:", nov_active["subscription_id"].tolist())
print("Active December:", dec_active["subscription_id"].tolist())
~~~

Hàm không dùng `note == "paid"` làm điều kiện duy nhất vì **S09 có note churned nhưng vẫn active trong tháng 11**. Chính **effective start/end** quyết định trạng thái tại từng snapshot.

### Ô 5 — Tính MRR/ARR, paid accounts và annual–monthly split

~~~python
nov_mrr = float(nov_active["normalized_mrr_vnd"].sum())
dec_mrr = float(dec_active["normalized_mrr_vnd"].sum())
dec_arr_run_rate = dec_mrr * 12

dec_annual = dec_active.loc[
    dec_active["term_months"].eq(12)
]
dec_monthly = dec_active.loc[
    dec_active["term_months"].eq(1)
]

annual_mrr = float(
    dec_annual["normalized_mrr_vnd"].sum()
)
monthly_mrr = float(
    dec_monthly["normalized_mrr_vnd"].sum()
)
n_paid_accounts_dec = dec_active["account_id"].nunique()
arpa_dec = dec_mrr / n_paid_accounts_dec

assert nov_mrr == 3_900_000
assert dec_mrr == 7_000_000
assert dec_arr_run_rate == 84_000_000
assert annual_mrr == 5_000_000
assert monthly_mrr == 2_000_000
assert annual_mrr + monthly_mrr == dec_mrr
assert len(dec_annual) == 4
assert len(dec_monthly) == 2
assert n_paid_accounts_dec == 6
assert np.isclose(arpa_dec, 7_000_000 / 6)

print({
    "opening_mrr_vnd": nov_mrr,
    "closing_mrr_vnd": dec_mrr,
    "annual_normalized_mrr_vnd": annual_mrr,
    "monthly_plan_mrr_vnd": monthly_mrr,
    "arr_run_rate_vnd": dec_arr_run_rate,
    "paid_accounts": n_paid_accounts_dec,
    "arpa_vnd_per_month": arpa_dec,
})
~~~

MRR trong demo là integer VND nhưng code dùng float do phép chia term; trong production có thể cần **Decimal/amount_minor_units** và quy tắc rounding nhất quán. Không làm tròn VND từng subscription nếu dữ liệu có fee không chia hết 12 mà chưa chốt policy residual.

### Ô 6 — MRR bridge per subscription, tránh đọc invoice lines làm new MRR

~~~python
prev = (
    nov_active.set_index("subscription_id")
    ["normalized_mrr_vnd"].rename("prior_mrr_vnd")
)
curr = (
    dec_active.set_index("subscription_id")
    ["normalized_mrr_vnd"].rename("current_mrr_vnd")
)

bridge_by_sub = (
    pd.concat([prev, curr], axis=1)
    .fillna(0.0)
)
bridge_by_sub["delta_mrr_vnd"] = (
    bridge_by_sub["current_mrr_vnd"]
    - bridge_by_sub["prior_mrr_vnd"]
)

new_mask = (
    bridge_by_sub["prior_mrr_vnd"].eq(0)
    & bridge_by_sub["current_mrr_vnd"].gt(0)
)
churn_mask = (
    bridge_by_sub["prior_mrr_vnd"].gt(0)
    & bridge_by_sub["current_mrr_vnd"].eq(0)
)
expansion_mask = (
    bridge_by_sub["prior_mrr_vnd"].gt(0)
    & bridge_by_sub["current_mrr_vnd"].gt(
        bridge_by_sub["prior_mrr_vnd"]
    )
)
contraction_mask = (
    bridge_by_sub["prior_mrr_vnd"].gt(0)
    & bridge_by_sub["current_mrr_vnd"].gt(0)
    & bridge_by_sub["current_mrr_vnd"].lt(
        bridge_by_sub["prior_mrr_vnd"]
    )
)

new_mrr = float(
    bridge_by_sub.loc[new_mask, "delta_mrr_vnd"].sum()
)
churn_mrr = float(
    -bridge_by_sub.loc[
        churn_mask, "delta_mrr_vnd"
    ].sum()
)
expansion_mrr = float(
    bridge_by_sub.loc[
        expansion_mask, "delta_mrr_vnd"
    ].sum()
)
contraction_mrr = float(
    -bridge_by_sub.loc[
        contraction_mask, "delta_mrr_vnd"
    ].sum()
)

assert new_mrr == 4_700_000
assert churn_mrr == 1_600_000
assert expansion_mrr == 0
assert contraction_mrr == 0
assert new_mask.sum() == 3
assert churn_mask.sum() == 2
assert nov_mrr + new_mrr - churn_mrr == dec_mrr

print(bridge_by_sub.sort_index().to_string())
print({
    "opening": nov_mrr, "new": new_mrr,
    "expansion": expansion_mrr,
    "contraction": contraction_mrr,
    "churn": churn_mrr, "closing": dec_mrr,
})
~~~

**Trong ví dụ** ba subscription mới là **ba account mới**, và không có reactivation. Trong dữ liệu thật, một upgrade có thể tạo new subscription_id nhưng vẫn thuộc **cùng paid account**, nên **không đủ dùng subscription ID change** để phân loại true new / expansion / reactivation. Cần account-level lineage và migration logic riêng.

### Ô 7 — Retention trên opening recurring base

~~~python
opening_base_mrr = nov_mrr
retained_base_mrr = opening_base_mrr - churn_mrr
# Không có expansion/contraction của existing base ở demo.
gross_revenue_retention = (
    retained_base_mrr / opening_base_mrr
)
net_revenue_retention = (
    retained_base_mrr
    + expansion_mrr - contraction_mrr
) / opening_base_mrr

assert opening_base_mrr == 3_900_000
assert retained_base_mrr == 2_300_000
assert np.isclose(
    gross_revenue_retention, 2.3 / 3.9
)
assert np.isclose(
    net_revenue_retention, 2.3 / 3.9
)
assert new_mrr not in [retained_base_mrr]  # không trộn new vào retained

print("GRR (opening base):",
      f"{gross_revenue_retention:.2%}")
print("NRR (opening base):",
      f"{net_revenue_retention:.2%}")
print("New MRR excluded from NRR:", new_mrr)
~~~

GRR/NRR trong một tháng từ năm thuê bao gốc có **cỡ mẫu quá nhỏ** để suy chất lượng retention theo cohort dài hạn; nên báo cả **số account churn và MRR churn**.

### Ô 8 — Kiểm tra điểm cắt 01/12, 16/12 và 01/01

~~~python
checks = [
    (
        "2026-11-30T23:59:59Z",
        3_900_000,
    ),
    (
        "2026-12-01T00:00:00Z",
        6_500_000,  # S06 ends, S02/S04 start
    ),
    (
        "2026-12-15T00:00:00Z",
        8_000_000,  # S07 added
    ),
    (
        "2026-12-16T00:00:00Z",
        7_000_000,  # S09 ends
    ),
    (
        "2026-12-31T23:59:59Z",
        7_000_000,
    ),
    (
        "2027-01-01T00:00:00Z",
        10_000_000,  # S10 paid start
    ),
]

for timestamp_text, expected_mrr in checks:
    point = pd.Timestamp(timestamp_text)
    value = float(
        active_subscriptions_asof(
            subscriptions, point
        )["normalized_mrr_vnd"].sum()
    )
    assert value == expected_mrr, (
        timestamp_text, value, expected_mrr
    )

assert float(
    active_subscriptions_asof(
        subscriptions, JAN_BEGIN
    )["normalized_mrr_vnd"].sum()
) == 10_000_000

print("Boundary checks passed:", len(checks))
~~~

S10 có **3m normalized MRR** nhưng chỉ được cộng **kể từ Jan1**, không phải tháng invoice Dec. S09 mất 1m MRR đúng **Dec16 00:00**; nếu hủy đã được ghi vào hệ thống sau vài ngày, phải sử dụng **effective cancellation time**, không chỉ ingestion time.

### Ô 9 — Hóa đơn recurring, setup và usage trong tháng 12

~~~python
invoice_specs = [
    # invoice, subscription, charge type, issue date,
    # paid cash date, amount
    ("I01", "S02", "recurring_annual",
     "2026-12-01", "2026-12-03", 24_000_000),
    ("I02", "S03", "recurring_monthly",
     "2026-12-01", "2026-12-01", 800_000),
    ("I03", "S04", "recurring_monthly",
     "2026-12-01", "2026-12-02", 1_200_000),
    ("I04", "S07", "recurring_annual",
     "2026-12-15", "2026-12-17", 18_000_000),
    ("I05", "S10", "recurring_annual",
     "2026-12-20", "2026-12-25", 36_000_000),
    ("I06", "S02", "one_time_setup",
     "2026-12-10", "2026-12-12", 3_000_000),
    ("I07", "S03", "metered_overage",
     "2026-12-20", "2026-12-21", 700_000),
]

invoices = pd.DataFrame(
    invoice_specs,
    columns=[
        "invoice_id", "subscription_id", "line_type",
        "issued_text", "paid_text", "amount_vnd",
    ],
)
invoices["issued_at_utc"] = pd.to_datetime(
    invoices["issued_text"], utc=True
)
invoices["paid_at_utc"] = pd.to_datetime(
    invoices["paid_text"], utc=True
)
invoices["is_recurring_line"] = (
    invoices["line_type"].str.startswith("recurring_")
)

assert len(invoices) == 7
assert invoices["invoice_id"].is_unique
assert invoices["amount_vnd"].gt(0).all()
assert invoices["issued_at_utc"].ge(DEC_BEGIN).all()
assert invoices["issued_at_utc"].lt(
    DEC_END_EXCLUSIVE
).all()
assert invoices["paid_at_utc"].ge(
    invoices["issued_at_utc"]
).all()
assert invoices["paid_at_utc"].lt(
    DEC_END_EXCLUSIVE
).all()
assert int(invoices["amount_vnd"].sum()) == 83_700_000
assert set(invoices["subscription_id"]).issubset(
    set(subscriptions["subscription_id"])
)

print(invoices.to_string(index=False))
~~~

Bảng này có **một line trên mỗi invoice ID** chỉ để demo; hệ thống thật có thể có **nhiều lines trên một invoice**, nhiều payment attempts và refunds/credits. Khi đó phải phân biệt `invoice_id` với `invoice_line_id` và `payment_transaction_id` để tránh cộng trùng.
### Ô 10 — Phân loại billings tháng 12: recurring và non-MRR

~~~python
dec_invoices = invoices.loc[
    invoices["issued_at_utc"].ge(DEC_BEGIN)
    & invoices["issued_at_utc"].lt(
        DEC_END_EXCLUSIVE
    )
].copy()

billings_by_type = (
    dec_invoices.groupby("line_type")["amount_vnd"]
    .sum()
    .sort_index()
)
recurring_billings = int(
    dec_invoices.loc[
        dec_invoices["is_recurring_line"],
        "amount_vnd",
    ].sum()
)
non_mrr_billings = int(
    dec_invoices.loc[
        ~dec_invoices["is_recurring_line"],
        "amount_vnd",
    ].sum()
)
total_billings = int(
    dec_invoices["amount_vnd"].sum()
)

assert recurring_billings == 80_000_000
assert non_mrr_billings == 3_700_000
assert total_billings == 83_700_000
assert recurring_billings + non_mrr_billings == (
    total_billings
)
assert billings_by_type.loc[
    "one_time_setup"
] == 3_000_000
assert billings_by_type.loc[
    "metered_overage"
] == 700_000
assert billings_by_type.loc[
    "recurring_annual"
] == 78_000_000
assert billings_by_type.loc[
    "recurring_monthly"
] == 2_000_000

print(billings_by_type.to_string())
print({
    "recurring_billings_vnd": recurring_billings,
    "non_mrr_billings_vnd": non_mrr_billings,
    "total_billings_vnd": total_billings,
})
~~~

**“Recurring invoice line” không có nghĩa line đó tạo MRR tại Dec31**: S10 là recurring annual fee về bản chất, nhưng quyền dùng dịch vụ trả phí **chưa bắt đầu**. MRR cần **both recurrence và effective paid status**; không chỉ một nhãn invoice type.

### Ô 11 — Nối invoice lines với hợp đồng mà không nhân bản giá

~~~python
invoice_enriched = dec_invoices.merge(
    subscriptions[[
        "subscription_id", "account_id",
        "paid_start_at_utc", "paid_end_at_utc",
        "term_months", "normalized_mrr_vnd",
    ]],
    on="subscription_id",
    how="left",
    validate="many_to_one",
    indicator=True,
)

assert len(invoice_enriched) == 7
assert invoice_enriched["invoice_id"].is_unique
assert invoice_enriched["_merge"].eq("both").all()

invoice_enriched["started_by_dec_eom"] = (
    invoice_enriched["paid_start_at_utc"].le(
        DEC_EOM
    )
)

recurring_started_lines = invoice_enriched.loc[
    invoice_enriched["is_recurring_line"]
    & invoice_enriched["started_by_dec_eom"]
]
recurring_future_lines = invoice_enriched.loc[
    invoice_enriched["is_recurring_line"]
    & ~invoice_enriched["started_by_dec_eom"]
]

started_recurring_billings = int(
    recurring_started_lines["amount_vnd"].sum()
)
future_prepaid_billings = int(
    recurring_future_lines["amount_vnd"].sum()
)

assert started_recurring_billings == 44_000_000
assert future_prepaid_billings == 36_000_000
assert (
    started_recurring_billings
    + future_prepaid_billings
) == recurring_billings
assert recurring_future_lines["subscription_id"].tolist() == [
    "S10"
]
assert total_billings == (
    started_recurring_billings
    + future_prepaid_billings
    + non_mrr_billings
)

print(invoice_enriched[[
    "invoice_id", "subscription_id", "line_type",
    "amount_vnd", "paid_start_at_utc",
    "started_by_dec_eom",
]].to_string(index=False))
~~~

Invoice–contract join ở đây **7 lines → 7 rows** dù S02/S03 có thêm setup/usage. Ngược lại, nếu lấy subscription revenue rồi join 1:N invoice lines và `SUM(normalized_mrr_vnd)`, MRR của S02/S03 sẽ bị **cộng lặp**.

### Ô 12 — Chứng minh MRR tính từ invoice trong tháng là sai

~~~python
# Cách sai 1: coi tất cả tiền recurring bill
# trong tháng là MRR của tháng đó.
wrong_mrr_equal_recurring_billings = recurring_billings

# Cách sai 2: annual lines chia 12, monthly giữ nguyên,
# nhưng chỉ nhìn invoice Dec, chưa kiểm tra paid start.
invoice_enriched["mrr_if_invoiced_only"] = np.where(
    invoice_enriched["is_recurring_line"],
    np.where(
        invoice_enriched["term_months"].eq(12),
        invoice_enriched["amount_vnd"] / 12,
        invoice_enriched["amount_vnd"],
    ),
    0.0,
)
wrong_mrr_normalized_invoices = float(
    invoice_enriched["mrr_if_invoiced_only"].sum()
)

# Dù lọc gói tương lai, invoice Dec vẫn bỏ sót
# hai annual subscriptions active đã bill ở tháng khác.
mrr_from_started_invoice_lines = float(
    invoice_enriched.loc[
        invoice_enriched["is_recurring_line"]
        & invoice_enriched["started_by_dec_eom"],
        "mrr_if_invoiced_only",
    ].sum()
)
older_prepaid_active_mrr = float(
    dec_active.loc[
        dec_active["subscription_id"].isin(
            ["S01", "S05"]
        ),
        "normalized_mrr_vnd",
    ].sum()
)

assert wrong_mrr_equal_recurring_billings == 80_000_000
assert wrong_mrr_normalized_invoices == 8_500_000
assert mrr_from_started_invoice_lines == 5_500_000
assert older_prepaid_active_mrr == 1_500_000
assert mrr_from_started_invoice_lines + (
    older_prepaid_active_mrr
) == dec_mrr == 7_000_000

print({
    "WRONG_recurring_billings_as_MRR":
        wrong_mrr_equal_recurring_billings,
    "WRONG_normalized_invoices_as_MRR":
        wrong_mrr_normalized_invoices,
    "started_invoice_normalized_mrr":
        mrr_from_started_invoice_lines,
    "older_active_without_dec_invoice_mrr":
        older_prepaid_active_mrr,
    "CORRECT_contract_snapshot_mrr": dec_mrr,
})
~~~

**Tại sao normalized invoice lines ra 8,5m?** S02=2m, S03=0,8m, S04=1,2m, S07=1,5m và **S10=3m tương lai**. Kết quả này vừa **thừa 3m S10**, vừa **thiếu 1,5m S01+S05** đã được billed từ trước. Con số tổng tình cờ có thể gần MRR đúng nhưng **không cùng tập hợp**.

### Ô 13 — Tách billings theo ngày lập và cash theo ngày trả

~~~python
issued_in_dec = dec_invoices.loc[
    dec_invoices["issued_at_utc"].ge(DEC_BEGIN)
    & dec_invoices["issued_at_utc"].lt(
        DEC_END_EXCLUSIVE
    )
]
paid_in_dec = dec_invoices.loc[
    dec_invoices["paid_at_utc"].ge(DEC_BEGIN)
    & dec_invoices["paid_at_utc"].lt(
        DEC_END_EXCLUSIVE
    )
]

dec_issued_value = int(
    issued_in_dec["amount_vnd"].sum()
)
dec_cash_collected = int(
    paid_in_dec["amount_vnd"].sum()
)

assert dec_issued_value == 83_700_000
assert dec_cash_collected == 83_700_000
assert dec_cash_collected == dec_issued_value

issued_by_day = (
    issued_in_dec.groupby("issued_at_utc")[
        "amount_vnd"
    ].sum()
)
paid_by_day = (
    paid_in_dec.groupby("paid_at_utc")[
        "amount_vnd"
    ].sum()
)

assert issued_by_day.loc[
    pd.Timestamp("2026-12-01T00:00:00Z")
] == 26_000_000
assert paid_by_day.loc[
    pd.Timestamp("2026-12-01T00:00:00Z")
] == 800_000
assert issued_by_day.sum() == paid_by_day.sum()
assert not issued_by_day.equals(paid_by_day)

print("Billed by day:")
print(issued_by_day.to_string())
print("Paid by day:")
print(paid_by_day.to_string())
~~~

**Billings và cash cùng tổng tháng là một giả định của bộ dữ liệu dựng**. Ngay ở mức **ngày**, I01 lập 01/12 nhưng trả 03/12, nên hai chuỗi khác nhau.

### Ô 14 — Tình huống S10 thanh toán trễ sang tháng 1

~~~python
late_payment = dec_invoices.copy()
late_payment.loc[
    late_payment["invoice_id"].eq("I05"),
    "paid_at_utc",
] = pd.Timestamp("2027-01-04T00:00:00Z")

late_dec_cash = int(
    late_payment.loc[
        late_payment["paid_at_utc"].ge(DEC_BEGIN)
        & late_payment["paid_at_utc"].lt(
            DEC_END_EXCLUSIVE
        ),
        "amount_vnd",
    ].sum()
)
late_dec_billings = int(
    late_payment.loc[
        late_payment["issued_at_utc"].ge(DEC_BEGIN)
        & late_payment["issued_at_utc"].lt(
            DEC_END_EXCLUSIVE
        ),
        "amount_vnd",
    ].sum()
)

assert late_dec_billings == 83_700_000
assert late_dec_cash == 47_700_000
assert late_dec_billings - late_dec_cash == 36_000_000
assert dec_mrr == 7_000_000  # Không đổi hợp đồng Dec.

print({
    "dec_billings_still": late_dec_billings,
    "dec_cash_if_I05_paid_Jan": late_dec_cash,
    "dec_closing_MRR_still": dec_mrr,
})
~~~

Ở scenario này, **MRR cuối tháng 12 không đổi** dù cash giảm 36m vì payment timing. Nếu payment failure làm hợp đồng không được kích hoạt ở Jan1, phải xử lý **Jan active status** theo policy, nhưng nó **không biến invoice trả trước Dec thành MRR Dec**.

### Ô 15 — MRR theo billing term tại snapshot, không cộng invoice lines

~~~python
term_split = (
    dec_active.groupby("term_months")
    .agg(
        active_subscriptions=("subscription_id", "nunique"),
        paid_accounts=("account_id", "nunique"),
        normalized_mrr_vnd=("normalized_mrr_vnd", "sum"),
    )
    .sort_index()
)

assert term_split.index.tolist() == [1, 12]
assert term_split.loc[1, "active_subscriptions"] == 2
assert term_split.loc[12, "active_subscriptions"] == 4
assert term_split.loc[1, "normalized_mrr_vnd"] == (
    2_000_000
)
assert term_split.loc[12, "normalized_mrr_vnd"] == (
    5_000_000
)
assert int(term_split["active_subscriptions"].sum()) == 6
assert term_split["normalized_mrr_vnd"].sum() == dec_mrr

# S07 started mid-month, MRR cuối Dec là đủ normalized run rate.
s07_mrr = float(
    dec_active.set_index("subscription_id")
    .loc["S07", "normalized_mrr_vnd"]
)
s07_illustrative_dec_earned = (
    18_000_000 * 17 / 365
)

assert s07_mrr == 1_500_000
assert np.isclose(
    s07_illustrative_dec_earned,
    838_356.1643835616,
    atol=0.01,
)
assert not np.isclose(
    s07_mrr, s07_illustrative_dec_earned
)

print(term_split.to_string())
print({
    "S07_mrr_dec_eom": s07_mrr,
    "S07_dec_earned_if_daily_allocation":
        round(s07_illustrative_dec_earned),
})
~~~

MRR không phải doanh thu kế toán theo ngày; chỉ cần S07 active ngày cuối tháng, normalized subscription run rate đã là **1,5m**. Con số earned theo 17/365 ngày là một **accounting illustration** riêng và không thay thế revenue schedule thực.

### Ô 16 — Kịch bản chiết khấu trên phí thuê bao recurring

~~~python
# Hypothetical alternate signed contract for S01:
# List 12m/year nhưng net recurring consideration là 9.6m.
discounted_s01 = subscriptions.copy()

discounted_s01.loc[
    discounted_s01["subscription_id"].eq("S01"),
    "net_recurring_fee_vnd",
] = 9_600_000

discounted_s01["normalized_mrr_vnd"] = (
    discounted_s01["net_recurring_fee_vnd"]
    / discounted_s01["term_months"]
)

discounted_dec_active = active_subscriptions_asof(
    discounted_s01, DEC_EOM
)
discounted_dec_mrr = float(
    discounted_dec_active["normalized_mrr_vnd"].sum()
)

assert discounted_s01.set_index(
    "subscription_id"
).loc["S01", "normalized_mrr_vnd"] == 800_000
assert discounted_dec_mrr == 6_800_000
assert discounted_dec_mrr == dec_mrr - 200_000
assert discounted_dec_mrr * 12 == 81_600_000

# Setup fee không biến thành recurring consideration.
setup_fee = 3_000_000
assert discounted_dec_mrr != (
    discounted_dec_mrr + setup_fee / 12
)

print({
    "base_dec_mrr": dec_mrr,
    "discounted_dec_mrr": discounted_dec_mrr,
    "discounted_arr_run_rate": discounted_dec_mrr * 12,
})
~~~

**Chiết khấu 2,4m trên recurring amount/term** kéo MRR S01 từ **1m xuống 0,8m**. Đây là **scenario giả định thay thế hợp đồng S01**, không phải dữ liệu đã xảy ra. Nếu một discount chỉ là voucher ngoài hợp đồng hoặc đã phản ánh trong net amount, cần xác nhận revenue & MRR policy; không trừ hai lần.

### Ô 17 — Log retry của I01 làm billings bị nhân: dedupe theo business key

~~~python
# Trong demo: mỗi invoice có một line. Production dùng invoice_line_id.
retry_I01 = invoices.loc[
    invoices["invoice_id"].eq("I01")
].copy()
retry_I01["received_at_utc"] = (
    retry_I01["issued_at_utc"]
    + pd.Timedelta(hours=1)
)

raw_invoice_events = invoices.copy()
raw_invoice_events["received_at_utc"] = (
    raw_invoice_events["issued_at_utc"]
    + pd.Timedelta(minutes=5)
)
raw_invoice_events = pd.concat(
    [raw_invoice_events, retry_I01],
    ignore_index=True,
)

payload_cols = [
    "subscription_id", "line_type",
    "issued_at_utc", "paid_at_utc", "amount_vnd",
]
payload_conflicts = (
    raw_invoice_events.groupby("invoice_id")[payload_cols]
    .nunique(dropna=False)
)
assert payload_conflicts.le(1).all().all()

canonical_invoice_lines = (
    raw_invoice_events.sort_values(
        ["received_at_utc", "invoice_id"],
        kind="mergesort",
    )
    .drop_duplicates("invoice_id", keep="first")
    .reset_index(drop=True)
)

assert len(raw_invoice_events) == 8
assert len(canonical_invoice_lines) == 7
assert raw_invoice_events["invoice_id"].duplicated().sum() == 1
assert int(
    raw_invoice_events["amount_vnd"].sum()
) == 107_700_000
assert int(
    canonical_invoice_lines["amount_vnd"].sum()
) == 83_700_000

print("Raw invoice logs:", len(raw_invoice_events))
print("Canonical invoice lines:", len(canonical_invoice_lines))
~~~

Nếu cùng `invoice_line_id` xuất hiện hai lần nhưng payload khác nhau, cần quarantine và điều tra **update vs retry**, không chọn ngẫu nhiên. Trong payment system, còn phải đối soát **charge/refund transaction IDs**, vì một invoice có thể trả bằng nhiều khoản hoặc bị chargeback.

### Ô 18 — Biểu đồ MRR bridge và bảng bàn giao có thể đối soát

~~~python
import matplotlib.pyplot as plt

stages = pd.Series({
    "Opening Nov MRR": nov_mrr,
    "New paid MRR": new_mrr,
    "Churned MRR": -churn_mrr,
    "Closing Dec MRR": dec_mrr,
})
fig, ax = plt.subplots(figsize=(9, 4))
bars = ax.bar(
    stages.index, stages.to_numpy() / 1_000_000
)
ax.axhline(0, linewidth=1)
ax.set(
    ylabel="Triệu VND MRR",
    title="MRR bridge November → December (synthetic)",
)
ax.tick_params(axis="x", rotation=15)
for bar, amount in zip(bars, stages):
    ax.text(
        bar.get_x() + bar.get_width() / 2,
        amount / 1_000_000,
        f"{amount/1_000_000:.2f}m",
        ha="center",
        va="bottom" if amount >= 0 else "top",
    )
plt.tight_layout()
plt.show()

handoff = pd.DataFrame([{
    "metric_version": METRIC_VERSION,
    "prior_snapshot_utc": str(NOV_EOM),
    "closing_snapshot_utc": str(DEC_EOM),
    "billing_period_start_utc": str(DEC_BEGIN),
    "billing_period_end_exclusive_utc":
        str(DEC_END_EXCLUSIVE),
    "currency": "VND",
    "subscription_mrr_policy":
        "net recurring fee / term months; paid active as-of",
    "one_time_policy": "setup + noncommitted usage excluded",
    "trial_policy": "free trial contributes zero MRR",
    "opening_mrr_vnd": nov_mrr,
    "new_mrr_vnd": new_mrr,
    "expansion_mrr_vnd": expansion_mrr,
    "contraction_mrr_vnd": contraction_mrr,
    "churn_mrr_vnd": churn_mrr,
    "closing_mrr_vnd": dec_mrr,
    "arr_run_rate_vnd": dec_arr_run_rate,
    "paid_accounts_dec_eom": n_paid_accounts_dec,
    "annual_normalized_mrr_vnd": annual_mrr,
    "monthly_plan_mrr_vnd": monthly_mrr,
    "dec_billings_vnd": total_billings,
    "dec_cash_collected_vnd": dec_cash_collected,
    "recurring_invoice_billings_vnd": recurring_billings,
    "future_prepaid_billings_vnd": future_prepaid_billings,
    "started_recurring_billings_vnd": started_recurring_billings,
    "non_mrr_billings_vnd": non_mrr_billings,
    "n_invoice_lines": len(canonical_invoice_lines),
    "n_subscription_records": len(subscriptions),
    "n_trial_records": int(
        subscriptions["note"].eq("trial").sum()
    ),
    "finance_caveat":
        "MRR/ARR are analytic run rates, not earned revenue or cash",
}])

assert handoff.shape == (1, 29)
assert handoff.loc[0, "opening_mrr_vnd"] == 3_900_000
assert handoff.loc[0, "closing_mrr_vnd"] == 7_000_000
assert handoff.loc[0, "arr_run_rate_vnd"] == 84_000_000
assert handoff.loc[0, "dec_billings_vnd"] == 83_700_000
assert handoff.loc[0, "dec_cash_collected_vnd"] == 83_700_000
assert handoff.loc[0, "non_mrr_billings_vnd"] == 3_700_000
assert handoff.loc[0, "future_prepaid_billings_vnd"] == 36_000_000
assert handoff.loc[0, "paid_accounts_dec_eom"] == 6
assert handoff.loc[0, "n_subscription_records"] == 10

print(handoff.to_string(index=False))
~~~

Để dùng với dữ liệu thật, bổ sung **subscription change history/renewal ID, contract amendments, currency/FX, price discount period, paid status/grace policy, invoice line and payment transaction IDs, trial conversion events, credits/refunds, entitlements, usage/minimum commitment, recognition schedule, billed vs collected watermark, owner và ngày khóa sổ Finance**.

## 10. Các ngoại lệ MRR cần đặc biệt cẩn thận

### 10.1. Proration khi nâng/hạ gói giữa kỳ

Giả sử khách đang ở gói **1 triệu VND MRR**, đến 20/12 nâng thành gói **1,5 triệu MRR**. Theo contract point-in-time:

- Trước ngày hiệu lực nâng: **1m MRR**.
- Sau ngày hiệu lực nâng: **1,5m MRR**.
- **Expansion MRR = +0,5m** cho tháng 12 bridge nếu mở đầu 1m và cuối kỳ 1,5m.

Hóa đơn tháng 12 có thể chỉ thu **phần chênh pro-rata** như 193.548 VND hoặc hoàn credit tháng cũ — không dùng số charge pro-rata đó làm **new MRR**. MRR phản ánh **giá recurring sau amendment khi active**, không phải tiền điều chỉnh một lần giữa kỳ.

Công thức hạch toán *proration invoices* tùy hợp đồng, cách tính ngày và processor; lấy từ invoice line item nhưng không biến chúng thành recurring run-rate nếu chỉ là one-off adjustment.

### 10.2. Paid pause, grace period và failed payments

- Khách bị **past due 3 ngày** nhưng vẫn còn entitlement trả phí: metric MRR có thể tiếp tục tính tùy policy.
- Khách bị **suspended ngay** do failed payment: cần quy định kể từ effective suspension có MRR hay không.
- Khách tạm dừng gói **miễn phí 1 tháng**: có thể là contraction/pause/churn tùy hợp đồng.
- Khách cancel nhưng còn được dùng tới hết chu kỳ đã trả: **ngày yêu cầu hủy** khác **ngày chấm dứt quyền dùng trả phí**.

**Không chỉ dùng cột `status="canceled"` mà không xét effective date**, cũng không chỉ dùng `invoice.paid=true` để suy active.

### 10.3. Gói năm có discount ở năm đầu

Phí 12m/year nhưng khách trả **9,6m** do 20% discount năm đầu:

| Giá trị | Kết quả |
| --- | ---: |
| List recurring price | 12.000.000/năm |
| Contracted net recurring first term | 9.600.000/năm |
| **MRR năm đầu** | **800.000/tháng** |
| ARR run-rate theo MRR năm đầu | **9.600.000/năm** |
| MRR sau renewal chưa xảy ra | **Chưa được giả định** |

Nếu discount được kế toán ghi **contra-revenue** nhưng price catalog không đổi, bộ phận dữ liệu phải đảm bảo **net recurring consideration đã giảm đúng một lần**, không dùng list MRR rồi tiếp tục trừ coupon như một dòng negative MRR không có version.

### 10.4. Seat-based subscriptions

Một doanh nghiệp trả **200.000 VND/seat/month × 10 seats** theo cam kết là **2m MRR**. Nếu ngày 15 tăng lên 12 seats và có hiệu lực ngay, MRR end-of-month là **2,4m**, expansion +0,4m, dù invoice chỉ thu khoản proration nhỏ cho những ngày còn lại.

Nếu seats chỉ là **usage chưa cam kết**, không thể tự đưa toàn bộ observed usage của tháng gần nhất vào MRR tương lai. Cần bảng **minimum committed quantity** và amendment effective date.

### 10.5. Multi-currency và VAT

Không cộng trực tiếp hợp đồng USD và VND. Phải chốt:

- currency gốc theo contract;
- FX rate date/source và cách quy đổi/đánh giá lại;
- có lấy **MRR constant-currency** để tách tăng trưởng FX không;
- giá recurring trước hay sau VAT/sales tax;
- refund/credit có làm thay contractual recurring run rate không.

Bài chỉ dùng VND, **không bao gồm VAT** và không tự tạo FX rate giả định.

## 11. Kiểm tra chất lượng dữ liệu trước khi công bố MRR

### 11.1. Các bất biến cần đối soát

Một bảng MRR đáng tin phải có các kiểm tra:

\[
\boxed{
MRR_{Dec}=MRR_{Nov}
+New+Expansion+Reactivation
-Contraction-Churn.
}
\]

Trong dữ liệu dựng:

\[
\boxed{
7{,}0m
=3{,}9m+4{,}7m+0+0-0-1{,}6m.
}
\]

Đồng thời:

\[
\boxed{
MRR_{Dec}
=AnnualNormalizedMRR+MonthlyPlanMRR
=5{,}0m+2{,}0m.
}
\]

Đối soát invoice theo scope:

\[
\boxed{
83{,}7m
=78{,}0m\ annual\ bills
+2{,}0m\ monthly\ bills
+3{,}0m\ setup
+0{,}7m\ overage.
}
\]

Và:

\[
\boxed{
80{,}0m\ recurring\ billings
=44{,}0m\ \text{already-started recurring}
+36{,}0m\ \text{future prepaid recurring}.
}
\]

**Các equality trên không nói MRR bằng tiền thu**; chúng đảm bảo **mỗi metric cộng đúng thành phần của chính nó**.

### 11.2. QA theo từng nguồn

| Kiểm tra | Kỳ vọng ví dụ | Rủi ro nếu sai |
| --- | --- | --- |
| Subscription unique IDs | **10 records / 10 subscription IDs** | Một amendment làm nhân gói |
| Paid active Nov EOM | **5 subscriptions** | Churn được ghi sai ngày |
| Paid active Dec EOM | **6 subscriptions** | Trial/future/prepaid bị cộng nhầm |
| Annual active MRR Dec | **5m** | Chia gói năm sai; dùng tiền thu làm MRR |
| Monthly active MRR Dec | **2m** | Thiếu monthly gói không bill mới |
| Closing MRR | **7m** | Sai start/end hoặc recurring net value |
| ARR run-rate | **84m** | Nhầm với annual invoices |
| New MRR | **4,7m** | Dùng invoice amount thay run-rate |
| Churned MRR | **1,6m** | Churn at request vs effective cancellation |
| Invoice lines | **7** | Retry/duplicate |
| Invoice amount Dec | **83,7m** | Currency/tax/refund hoặc fanout |
| Annual recurring billings Dec | **78m** | S10 paid future |
| Monthly recurring billings Dec | **2m** | Invoice mapping sai |
| Setup + metered overage | **3,7m** | Non-MRR charge vào recurring base |
| Future prepaid | **36m** | Bị cộng sai vào MRR Dec |
| Invoice paid Dec | **83,7m** | Ledger thiếu hoặc cash timing lệch |
| Raw invoice retry logs | **8 raw → 7 canonical** | Billed 107,7m giả |
| Trial S08 | **0 MRR** | Dùng listed trial conversion price |
| Early cancel S09 | **0 MRR Dec EOM** | Vẫn cộng annual prepayment |
| Annual active S01/S05 không bill Dec | **MRR 1,5m** | Invoice-only report bỏ sót |

### 11.3. Chất lượng nguồn subscription

- Event ID của **signup, plan change, renewal, cancellation, pause** phải có idempotency key.
- Effective time phải có **timezone** và không trùng/lộn thứ tự.
- Giá trị recurring phải là **net contracted price** đúng giai đoạn, không chỉ list price.
- Trial status, free seat, discount, sponsored plan phải có taxonomy rõ.
- Multiple subscriptions cùng account có thể cùng active, nhưng không được **double count cùng entitlement** do migration.
- Bundle có setup/maintenance/usage phải có **component-level line item**.
- Invoice refund/credit không tự được diễn giải là subscription churn.
- Renewal invoices lập sớm không phải new MRR nếu subscription vẫn là một nghĩa vụ liên tục.
- FX/tax policy được version, không để tháng này gross of VAT còn tháng trước net of VAT.
- Có báo cáo unmatched giữa **contracts, entitlements, invoices, payments**.
- Có snapshot watermark và tỷ lệ late-arriving cancellation/amendments.

### 11.4. Retrospective MRR và snapshot revision

Giả sử ngày 02/01 hệ thống mới nhận được cancellation event của S09, nhưng **effective_at=16/12**. Khi tính lại **MRR 31/12**, phải phản ánh S09 đã churn nếu policy cho phép backfill, thay vì cộng thêm 1m chỉ vì event đến muộn.

Với báo cáo đã khóa, cần lưu:

- **as-of effective timestamp** của MRR;
- **data observed/ingested through** đến lúc nào;
- phiên bản report và **restatement policy**;
- nguyên nhân biến động do backfill vs do kinh doanh;
- lịch đối soát Finance và hệ thống subscription.

**Không dùng ingested_at thay effective_at** để xác định active status nếu hai ngày khác nhau; đồng thời không sửa dashboard lịch sử âm thầm sau khi người dùng đã quyết định theo bản cũ.

## 12. Diễn giải cho lãnh đạo và quyết định kinh doanh

### 12.1. Bốn con số khác nhau vẫn nhất quán

Một executive summary hợp lý cho ví dụ:

| Metric | Kết quả | Ý nghĩa |
| --- | ---: | --- |
| **MRR cuối tháng 11** | **3,9m VND** | Recurring base ở Nov EOM |
| **MRR cuối tháng 12** | **7,0m VND** | Recurring base ở Dec EOM |
| **Net new MRR** | **+3,1m VND** | New4,7m − churn1,6m |
| **ARR run-rate cuối tháng 12** | **84m VND/năm** | 12×MRR, không phải hợp đồng sẽ chắc thu |
| **December recurring billings** | **80m VND** | Gồm 36m prepays cho Jan |
| **December non-MRR billings** | **3,7m VND** | Setup3m+usage0,7m |
| **December total billings** | **83,7m VND** | Hóa đơn phát hành trong tháng |
| **December cash collected** | **83,7m VND** | Dữ liệu dựng: đều đã trả trong Dec |
| **Paid accounts Dec EOM** | **6** | Không gồm trial/future |
| **ARPA** | **≈1,167m VND/account/tháng** | 7m/6 paid accounts |

**Không vì MRR chỉ 7m mà nói 76,7m hóa đơn còn lại là gian lận/sai kế toán**. Chênh lệch đến từ **annual prepayment, service start date, charge type và annual active không cần bill mới**. Cũng không suy **83,7m cash** là revenue earned của doanh nghiệp trong tháng 12.

### 12.2. MRR tăng 79,49% có đủ bằng chứng product-market fit?

\[
Growth_{MRR}
=\frac{7{,}0-3{,}9}{3{,}9}
\approx79{,}49\%.
\]

Đây là tăng trưởng point-in-time của một bộ dữ liệu **chỉ 10 hợp đồng dựng**, có **3 subscriptions mới** và **2 subscriptions churn**. Không đủ bằng chứng để suy:

- nhu cầu bền vững;
- retention dài hạn;
- khách hàng có lợi nhuận;
- CAC payback;
- hiệu quả causal của kênh acquisition.

Cần cohort retention, NRR trên opening base, churn reasons, realized renewals, recognized margin, failed payments, gross vs net dollar retention và chất lượng hợp đồng.

### 12.3. Khi nào nên dùng dữ liệu hóa đơn thay vì MRR?

Dùng **billings/invoice** để theo dõi:

- collection operations và AR;
- kết quả renewal billing cycles;
- prepaid subscription liability;
- sales invoicing targets (khi được định nghĩa theo invoice);
- tax/VAT invoice reporting theo policy.

Dùng **MRR** để theo dõi:

- recurring installed base;
- net new MRR và expansion/contraction/churn;
- so sánh gói tháng/gói năm không bị chu kỳ billing làm méo;
- paid account ARPA;
- theo dõi chất lượng recurring book.

Dùng **recognized revenue** cho báo cáo theo performance obligations và yêu cầu của Finance, **không gọi MRR là doanh thu kế toán**.

## 13. Những sai lầm cần tránh

| Sai lầm | Vì sao sai? | Cách làm đúng |
| --- | --- | --- |
| Cộng annual invoice 24m vào MRR | 24m là 12 tháng recurring | Chia 12 ⇒ 2m normalized monthly |
| Chia annual fee cho số tháng còn lại | Thay mẫu số khi thời gian trôi qua | Chia **contract term months**, không phải remaining months |
| Cộng phí setup 3m vào MRR | Một lần, không lặp lại theo contract | Đưa vào non-MRR billing |
| Cộng metered usage0,7m vào MRR | Variable usage, không committed | Exclude trừ khi có minimum recurring rule |
| Tính gói trial bằng listed price | Không có paid recurring consideration | Trial MRR0 |
| Tính S10 vào MRR Dec vì đã trả 36m | Paid service start Jan1 | Dec MRR0; Jan mới cộng nếu hợp đồng active |
| Tính S09 tới Sep2027 dù hủy Dec16 | Effective cancellation sớm | Churn MRR ngày Dec16 |
| Chỉ nhìn `status="churned"` rồi loại S09 từ Nov | Status hiện tại không có lịch sử thời điểm | Effective-dated snapshot |
| Tính MRR từ Dec invoice lines | Bỏ S01/S05, cộng S10 tương lai | Subscription state source-of-truth |
| Gọi recurring billings 80m là MRR | Billing theo term và ngày lập | MRR theo normalized active contracts |
| Cộng MRR 31 ngày Dec để tính MRR tháng | Stock metric theo snapshot | Point-in-time MRR, không cộng daily snapshots |
| Dùng $MRR × 12$ làm “doanh thu chắc trong năm tới” | Churn/upgrade/renewal rủi ro | Gắn nhãn ARR run-rate, forecast riêng |
| Tính unique subscribers bằng invoice rows | S02/S03 có 2 invoice lines | Distinct active paid account/subscription |
| Gọi marketing spend / paid accounts là CAC | New vs returning, nonconverters | Acquisition cohort và cost scope rõ |
| Chuyển annual→monthly tạo churn+new giả | Plan migration cùng account | Account-level lineage |
| Proration charge được xem là MRR tháng | Một lần để bù những ngày còn lại | Recurring fee after amendment |
| One-off credit bị trừ MRR suốt đời | Credit không lặp lại | Reconciliation contract vs invoice credit |
| Dedupe invoice bằng amount | Hai invoice hợp lệ có thể cùng giá | Dùng invoice_line_id/idempotency key |
| Cộng list price không trừ recurring discount | Overstate contracted recurring value | Dùng net contracted rate |
| Trừ promo lần nữa khi net recurring amount đã giảm | Double counting | Chốt một nơi phản ánh discount |
| Coi cash receipt là earned accounting revenue | Prepayment/deferral khác service | Finance-approved revenue schedule |
| So MRR VND với USD không FX | Trộn đơn vị tiền | FX source và policy nhất quán |
| Chọn cut-off 00:00 sai biên | S10 có thể lọt vào Dec | Snapshot Dec31, start Jan1 exclusive |
| Restate lịch sử MRR không báo ai | Backfill gây sai giải thích biến động | Version và audit corrections |

## 14. Bài tập tự thực hành

**Bài 1 — Định nghĩa.** Phân biệt MRR, ARR run-rate, recurring billings, nonrecurring billings, cash collected và recognized revenue; chỉ ra trường hợp nào cần subscription state và trường hợp nào cần invoice/payment ledger.

**Bài 2 — Gói năm.** S02 trả 24 triệu cho 12 tháng bắt đầu 01/12; MRR Dec31 và ARR run-rate của riêng S02 là bao nhiêu? Có được đưa 24 triệu vào MRR không?

**Bài 3 — Đếm active.** Theo mười subscription ở Bảng 4, liệt kê paid active Nov30, Dec31. Có bao nhiêu paid accounts Dec31? S08 trial và S10 prepaid được tính không?

**Bài 4 — Annual và monthly.** Tính tổng MRR cuối tháng 12 của annual subscriptions và monthly subscriptions, rồi đối soát tổng 7 triệu.

**Bài 5 — Net new MRR.** Tính new MRR S02/S04/S07, churn S06/S09, opening/closing MRR. New MRR có tự là new revenue cash tháng 12 không?

**Bài 6 — GRR và NRR.** Với opening MRR 3,9 triệu và churned 1,6 triệu, không có expansion/contraction của opening base, tính GRR và NRR. Có cộng new MRR4,7 triệu vào mẫu số retention không?

**Bài 7 — Thời điểm hiệu lực.** MRR tổng tại Nov30 23:59:59, Dec01 00:00, Dec15 00:00, Dec16 00:00, Dec31 23:59:59, Jan01 00:00 lần lượt là bao nhiêu và do event nào?

**Bài 8 — Phân loại invoice.** Từ I01–I07, tính total billings, recurring annual billings, recurring monthly billings, setup+usage và recurring billings cho service chưa bắt đầu.

**Bài 9 — Invoice-only MRR sai.** Nếu normalize chỉ năm invoice recurring trong Dec (annual/12, monthly giữ nguyên) thì ra bao nhiêu? Tại sao khác 7m? Nếu bỏ S10 future vẫn thiếu nguồn nào?

**Bài 10 — Billings và cash.** Tại sao invoice Dec01 tổng 26m nhưng tiền thu Dec01 chỉ 0,8m? Nếu I05 được trả Jan04 thay vì Dec25, billings Dec và cash Dec là bao nhiêu? MRR Dec có đổi không?

**Bài 11 — One-time setup.** Khách S02 trả 24m annual và 3m setup. Nếu chia tổng 27m/12 sẽ ra bao nhiêu và lệch bao nhiêu so với MRR đúng? Phí setup có chắc là accounting revenue tháng 12 không?

**Bài 12 — Usage và trial.** Vì sao I07 700k metered usage và trial S08 không tạo MRR? Trường hợp usage nào có thể được tính vào recurring base nếu policy cho phép?

**Bài 13 — Discount.** Giá list S01 là 12m/year nhưng giá hợp đồng first term giảm còn 9,6m. Tính MRR S01, MRR Dec mới và ARR run-rate mới, giữ các gói khác không đổi.

**Bài 14 — S07 giữa tháng.** Vì sao S07 đóng 1,5m MRR Dec31 nhưng nếu giả định phân bổ daily over 365 days thì earned revenue Dec riêng S07 chỉ khoảng 838.356 VND? MRR có được cộng 17 daily snapshots không?

**Bài 15 — Retry và snapshot.** Một retry I01 làm bảng invoice raw có tám dòng. Nếu cộng raw sẽ ra tổng bao nhiêu thay vì 83,7m? Dùng khóa gì? Nếu cancellation S09 đến warehouse 02/01 nhưng effective Dec16, MRR Dec31 phải xử lý thế nào?

**Bài 16 — Bản tóm tắt quản trị.** Viết 7–9 câu cho stakeholder: MRR Nov/Dec, new/churn, ARR run-rate, 80m recurring billings, 3,7m non-MRR, 36m future prepaid, sáu paid accounts và hai giới hạn không được suy từ các số này.

### Đáp án tự đối chiếu

1. **Bài 1:** MRR là **giá recurring của hợp đồng paid active quy mỗi tháng tại snapshot**; ARR run-rate=12×MRR; billings là hóa đơn lập trong kỳ; cash là payment thực trả; recognized revenue cần service/obligation schedule và policy Finance. Subscription state dùng tính MRR/ARR; invoice/payment dùng billings/cash.
2. **Bài 2:** S02 MRR \(24m/12=\boxed{2m}\), ARR run-rate \(2m×12=\boxed{24m}\). **24m là annual amount**, không phải một tháng MRR.
3. **Bài 3:** Nov: **S01/S03/S05/S06/S09** =5 paid. Dec: **S01/S02/S03/S04/S05/S07** =6 paid accounts. S08 free trial **0**, S10 chưa start **0** tại Dec31.
4. **Bài 4:** Annual S01 1m +S02 2m +S05 0,5m +S07 1,5m =**5m**. Monthly S03 0,8m +S04 1,2m =**2m**. Tổng **7m**.
5. **Bài 5:** New **2+1,2+1,5=4,7m**; churn **0,6+1=1,6m**. Closing \(3,9+4,7-1,6=\boxed{7m}\). New MRR **không phải tiền mặt**; hợp đồng năm có thể thu một lần cả năm.
6. **Bài 6:** Retained base \(3,9-1,6=2,3m\); GRR \(2,3/3,9≈\boxed{58,97\%}\), NRR cũng **58,97%** ở demo vì không có existing-account expansion/contraction. **Không** cộng new4,7m vào retention.
7. **Bài 7:** Theo thứ tự **3,9m; 6,5m; 8,0m; 7,0m; 7,0m; 10,0m**. Dec01 S02/S04 bắt đầu và S06 hết hạn; Dec15 S07 bắt đầu; Dec16 S09 hủy effective; Jan01 S10 bắt đầu.
8. **Bài 8:** Total billed Dec **83,7m**; recurring annual **78m**; recurring monthly **2m**; setup **3m**, metered usage **0,7m** ⇒ non-MRR **3,7m**. S10 annual future service **36m** có bill/cash Dec nhưng chưa MRR Dec.
9. **Bài 9:** Normalize từ invoice Dec: I01 2m+I02 0,8m+I03 1,2m+I04 1,5m+I05 3m=**8,5m**, sai so Dec MRR **7m** vì gồm S10 tương lai và thiếu annual S01/S05 (1,5m) không bill Dec. Bỏ S10 còn **5,5m**, cần cộng đúng 1,5m từ state S01/S05.
10. **Bài 10:** I01/I02/I03 lập Dec01 tổng 26m, nhưng chỉ I02 trả Dec01 **0,8m**; I01 trả Dec03, I03 trả Dec02. Nếu S10 trả Jan04, billings Dec vẫn **83,7m**, cash Dec **47,7m**; MRR Dec **7m** không đổi.
11. **Bài 11:** Sai \(27m/12=\boxed{2,25m}\) so đúng **2m MRR**; lệch **+250.000 VND/tháng**. Setup fee là one-time về MRR, còn accounting recognition cần đánh giá nghĩa vụ riêng và policy, không chắc ghi earned ngay.
12. **Bài 12:** I07 variable usage không có minimum recurring commitment, S08 trial không có paid consideration. Nếu có **minimum usage committed theo hợp đồng** hoặc recurring base được ký, phần committed có thể thuộc MRR theo rule đã version; không tự annualize overage thực tế.
13. **Bài 13:** S01 mới \(9,6m/12=\boxed{0,8m}\) thay 1m; MRR Dec còn **6,8m**; ARR run-rate **81,6m**. Đây là giả định thay giá net first term, không phải số liệu đã xảy ra.
14. **Bài 14:** S07 active cuối Dec nên MRR normalized **1,5m**; daily earned demo \(18m×17/365≈\boxed{838.356}\) VND là thước đo **dịch vụ được cung cấp trong Dec** theo giả định revenue recognition. MRR là stock metric point-in-time, không cộng daily snapshots.
15. **Bài 15:** Raw invoice nếu cộng retry I01 là **107,7m**, sau dedupe **83,7m**. Dùng `invoice_line_id`/idempotency key và kiểm tra payload; không dedupe bằng amount. S09 effective cancel Dec16 phải được phản ánh trong **Dec31 MRR** nếu chính sách backfill chấp nhận; snapshot history cần version/restatement.
16. **Bài 16:** Ví dụ: “MRR từ các hợp đồng paid active cuối tháng 11 là **3,9 triệu VND**, còn cuối tháng 12 là **7 triệu**, tăng ròng **3,1 triệu**. Ba subscription mới đóng **4,7 triệu new MRR** và hai subscription churn làm giảm **1,6 triệu**. ARR run-rate cuối tháng là **84 triệu VND/năm**, nhưng đây không phải doanh thu sẽ chắc thu trong 12 tháng tiếp theo. Hệ thống hóa đơn ghi **80 triệu recurring billings** trong tháng 12, trong đó **36 triệu thu trước cho S10** chỉ bắt đầu trả phí vào tháng 1. Ngoài ra có **3 triệu setup một lần** và **700 nghìn usage overage** không nằm trong MRR, nên total billings Dec là **83,7 triệu**. Tại cuối tháng có **sáu paid accounts**; trial và prepaid future không được tính. Tiền thu tháng 12 tình cờ bằng billings trong dữ liệu dựng nhưng cả hai không phải recognized revenue. Cần kiểm tra contract active dates, price net of discount, invoices, cancellations hiệu lực và finance policy trước khi công bố.”

## 15. Checklist trước khi bàn giao dashboard doanh thu thuê bao

### Định nghĩa và hợp đồng

- [ ] MRR được định nghĩa là **net committed recurring consideration / term months khi paid active**.
- [ ] Tách **monthly 1 term** và **annual 12 terms**, không lấy annual invoice nguyên giá trị làm MRR.
- [ ] Effective start/end dùng khoảng **[start,end)**, nhất quán timezone.
- [ ] Trial/free plan có MRR0, không lấy list price.
- [ ] Contract ký trước hoặc invoice prepaid future chưa làm tăng MRR trước paid start.
- [ ] Có policy xử lý cancellation effective date, notice period, reactivation và renewal.
- [ ] Có treatment của plan migration, upgrade/downgrade, proration, credits/refunds.
- [ ] Có rule discount recurring, VAT/sales tax, currency và FX conversion.
- [ ] Không cộng setup/onboarding/migration/hardware fee vào MRR.
- [ ] Variable usage overage chỉ vào recurring nếu contract quy định minimum/committed base phù hợp.
- [ ] Không dùng một lần cash discount và net contracted discount để trừ lặp.

### Kiểm tra giá trị và trạng thái

- [ ] Subscription IDs unique theo effective version; amendments/history không bị nhân.
- [ ] MRR có date snapshot và source event/ingestion watermark.
- [ ] S01/S05 annual active dù tháng Dec không có invoice line vẫn được tính.
- [ ] S06/S09 đã churn theo effective date thì không còn trong Dec EOM MRR.
- [ ] S10 đã trả tiền nhưng paid start Jan thì không vào Dec MRR.
- [ ] Total Dec MRR = annual active MRR + monthly active MRR.
- [ ] Closing MRR = opening + new + expansion + reactivation − contraction − churn.
- [ ] Paid account count distinct account, không nhầm invoice count hay trial count.
- [ ] ARPA dùng đúng denominator paid accounts và currency VND.
- [ ] ARR ghi rõ **run rate** thay vì annual invoices hoặc chắc chắn đạt trong tương lai.

### Invoice, payment và Finance

- [ ] Invoice line có unique ID/idempotency key, line type và currency.
- [ ] Billings tính theo issued date, cash theo actual paid/settled date.
- [ ] Tách recurring annual, recurring monthly, one-time setup và variable usage.
- [ ] Có future prepaid bucket đối soát với service start.
- [ ] Không cộng MRR từ invoice lines rồi bỏ annual subscriptions bill tháng trước.
- [ ] Không tính retry invoice/payment logs như giao dịch tiền mới.
- [ ] Có credit notes, refunds, past-due và failed payment policy.
- [ ] Revenue recognition và deferred revenue theo Finance-approved schedule; không lấy ARR/MRR làm bút toán kế toán.
- [ ] Có nguồn hợp đồng, account mapping, entitlement status và đối soát invoice/payment.
- [ ] Snapshot revision/backfill được ghi log và công bố khi restate.
- [ ] Hợp đồng nhiều currency và VAT được xử lý theo policy nhất quán.

### Phân tích và quyết định

- [ ] Có opening/closing MRR, gross new, churn, expansion, contraction, reactivation.
- [ ] NRR/GRR tính trên **opening base**, không cộng new MRR vào retained.
- [ ] Báo cả n active paid accounts và MRR tuyệt đối khi cohort rất nhỏ.
- [ ] Có so sánh MRR với billings/cash nhưng không cố ép bằng nhau.
- [ ] Nhìn theo cohort retention, churn reasons và renewal maturity trước khi gọi tăng trưởng bền vững.
- [ ] Không dùng MRR growth để suy causal hiệu quả chiến dịch.
- [ ] Định nghĩa accounting owner, data owner, query version và ngày cuối khóa sổ.
- [ ] Có ghi chú dữ liệu bài học là giả định, không phải báo cáo thực.

## Ghi nhớ

- **MRR là giá trị recurring hợp đồng đang trả phí có hiệu lực, chuẩn hóa theo một tháng**, không phải hóa đơn hay dòng tiền của tháng.
- **Gói năm chia 12**: 24m/12=**2m MRR**, 18m/12=**1,5m MRR** khi gói paid active.
- **MRR cuối tháng 11=3,9m**, **cuối tháng 12=7m**; December **new MRR 4,7m**, **churn MRR1,6m**.
- **ARR run-rate cuối tháng=84m**, bằng 12×MRR chứ không phải contracted cash/recognized annual revenue.
- **S08 trial0**, **S09 hủy Dec16**, **S06 hết hạn Dec01**, **S10 prepaid start Jan01** đều không cộng MRR Dec31.
- **Annual active S01/S05 vẫn đóng 1,5m MRR** dù không có annual invoice trong tháng 12.
- **December 83,7m billings/cash** gồm **78m annual bills +2m monthly bills +3m setup +0,7m usage overage**.
- Trong **78m annual bills**, **36m S10 là trả trước cho dịch vụ tương lai**: có tiền Dec nhưng MRR Dec0.
- **Setup và noncommitted usage không được đưa vào MRR** theo contract; cách ghi nhận doanh thu kế toán riêng do Finance phê duyệt.
- MRR trả lời câu hỏi recurring run-rate; invoice trả lời issued charges; cash trả lời payment timing; recognized revenue trả lời earned performance obligations.
- **Tổng các daily MRR snapshots không phải MRR tháng**; dùng point-in-time hoặc một average MRR được định nghĩa riêng.
- Để báo MRR chính xác cần **subscription effective state + net contracted recurring amount + policy**, không thể dùng riêng hóa đơn tháng hiện tại.

Tư duy **“chốt metric MRR và snapshot → chuẩn hóa net recurring fee/term months → kiểm tra paid service effective dates → loại trial/future/cancelled → tổng hợp MRR theo subscription rồi distinct paid account → bridge opening/new/churn/expansion → phân loại invoice annual/monthly/one-time/usage → đối soát cash theo ngày nhận → tách revenue accounting và deferred obligations → QA retry/backfill”** giúp người làm DATA_ANALYTICS quy đổi gói năm về MRR và loại khoản thu một lần theo quy ước báo cáo một cách chính xác, có thể kiểm chứng và hữu ích cho quyết định kinh doanh.
