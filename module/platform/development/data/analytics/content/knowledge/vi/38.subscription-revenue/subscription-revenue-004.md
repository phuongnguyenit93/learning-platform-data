# Tách MRR mới, mở rộng, thu hẹp, rời bỏ và tái kích hoạt

## Mục tiêu học tập

Trong chương **Doanh thu thuê bao** của module **DATA_ANALYTICS**, việc MRR tháng này giảm 5% so với tháng trước chưa đủ để kết luận hoạt động thuê bao suy yếu ở đâu. Một tháng có thể đồng thời có khách mới, khách cũ nâng gói, hạ gói, ngừng trả phí và khách đã ngừng quay lại. Nếu chỉ nhìn tổng MRR, các dòng chuyển động đó **bù trừ nhau** và che mất rủi ro cũng như cơ hội tăng trưởng.

Bài học tập trung vào câu hỏi:

> **Từ hai trạng thái thuê bao đầu và cuối kỳ, làm thế nào tách riêng New, Expansion, Contraction, Churn và Reactivation MRR, đối soát biến động tổng, diễn giải NRR/GRR và không nhầm MRR với tiền thu hoặc doanh thu ghi nhận?**

Sau khi học, bạn có thể:

1. Chốt **grain account/customer/subscription**, period boundaries, đơn vị **triệu VND/tháng**, đối tượng đủ điều kiện và version của định nghĩa MRR.
2. Xây **MRR bridge** từ opening sang closing bằng năm thành phần: **New + Expansion − Contraction − Churn + Reactivation**.
3. Phân loại **new** với **reactivation** dựa lịch sử từng trả phí, không dựa riêng vào việc opening MRR bằng 0.
4. Phân biệt **contraction** với **full churn**, **expansion** với **new logo**, và **khách chưa active** với **khách đã churn**.
5. Tính **Net Revenue Retention (NRR)**, **Gross Revenue Retention (GRR)**, logo retention, churn rate, net new MRR và run-rate ARR.
6. Nêu đúng điều **MRR snapshot không thể suy ra**, như doanh thu tháng đã ghi nhận, cash receipts, contract value, CLV và tác động nhân quả của một chương trình giữ chân.
7. Nhận biết sự khác nhau giữa **phân rã đầu–cuối kỳ** (exclusive account net movement) với **gross movement events** khi một thuê bao đổi gói nhiều lần.
8. Tạo ví dụ tái lập với **12 accounts** bằng **Python/pandas, SQL PostgreSQL và base R**; đối soát cả số tiền và số account.
9. Thiết kế kiểm tra **historical paid status, currency, discounts, annual plans, pauses, failed payments, grace periods, overlapping subscriptions và data cutoffs**.
10. Trình bày phát hiện kèm các giới hạn và đề xuất kiểm chứng để hỗ trợ **khuyến nghị kinh doanh có căn cứ**.

> **Dữ liệu, khách hàng, gói cước và số tiền trong bài hoàn toàn giả lập**, không phải số liệu vận hành thực của Rental App. Số lượng tài khoản ít nhằm minh họa phép tính chính xác, không đủ để suy ra tính chất thị trường hay tác động nhân quả của thay đổi sản phẩm.

## 1. MRR là gì, và không phải là gì?

**Monthly Recurring Revenue (MRR)** là **mức doanh thu thuê bao định kỳ đã chuẩn hóa theo tháng** tại một thời điểm hoặc theo định nghĩa khoảng thời gian. Nó là **một mức chạy (run-rate level)**, không mặc nhiên là tổng tiền mặt đã thu hoặc doanh thu đã ghi nhận của tháng lịch.

Với các thuê bao trả định kỳ hợp lệ tại thời điểm \(t\):

\[
\boxed{
MRR(t)=\sum_{a\in\mathcal A(t)}m_a(t),
}
\]

trong đó \(m_a(t)\) là mức doanh thu thuê bao định kỳ quy đổi tháng của account \(a\), sau các discount định kỳ được định nghĩa trong chính sách. Một account có thể chứa nhiều subscriptions; bài chính chọn **một mức tổng MRR/account** để phân biệt **logo churn** với **subscription churn**.

### 1.1. Những thứ không tự đưa vào MRR

| Khoản mục | Đưa vào MRR? | Giải thích |
| --- | --- | --- |
| Phí thuê bao định kỳ hàng tháng | **Có** | Nếu đang hiệu lực và theo chính sách đo |
| Gói trả năm cố định | **Có, quy đổi tháng** | Giá trị recurring hợp lệ cho kỳ thuê chia 12 |
| Chiết khấu duy trì theo hợp đồng | **Có, phản ánh net recurring rate** | Không dùng list price nếu khách trả giá sau giảm |
| Phí cài đặt một lần | **Không** | Không phải recurring |
| Phí giao dịch/pay-per-use biến động | **Không** trong định nghĩa **committed MRR** của bài | Chỉ đưa vào nếu dùng định nghĩa usage MRR riêng, nhất quán |
| Thuế GTGT thu hộ | **Không** | Không phải recurring platform revenue |
| Tiền khách thanh toán trước cả năm | **Không ghi toàn bộ vào MRR tháng trả** | Chuẩn hóa theo tháng; cash timing khác |
| Refund một lần hoặc credit phi định kỳ | **Không tự coi là thay đổi MRR liên tục** | Phân loại adjustment riêng theo chính sách |
| Hợp đồng đã ký nhưng chưa bắt đầu dịch vụ | **Chưa**, nếu policy tính từ effective service start | Bookings khác active recurring revenue |
| Trial 0 đồng | **0 MRR** | Trial-to-paid lần đầu thường được tính New MRR |
| Khoản phải thu chưa chắc đã thu | **Cần trạng thái billing/dunning rõ** | Chưa được âm thầm coi active mãi hoặc churn ngay |

**Định nghĩa chính của bài:** net **committed subscription MRR**, đơn vị **triệu VND/tháng**, không gồm thuế, phí một lần và usage variable; một account có tổng MRR không âm. Những chính sách khác có thể hợp lệ, nhưng phải viết rõ và nhất quán.

### 1.2. Annual plan: hóa đơn 1.200 không tạo MRR 1.200

Một hợp đồng trả trước **1.200 triệu VND cho 12 tháng**, không kèm khoản một lần, có:

\[
MRR=1200/12=\boxed{100\text{ triệu VND/tháng}}.
\]

Nếu khách trả đủ vào ngày 01/11, doanh nghiệp có thể thu **1.200 triệu VND cash** lúc đó nhưng mức recurring MRR vẫn **100 triệu/tháng** (nếu đang active). Recognition doanh thu theo chuẩn kế toán có thể chia theo kỳ dịch vụ, không phải nhận đủ vào ngày thanh toán.

### 1.3. Phân biệt MRR, recognized revenue và cash

- **MRR snapshot:** mức hợp đồng định kỳ quy đổi tháng tại một thời điểm.
- **Recognized revenue:** số doanh thu được ghi nhận trong một kỳ theo dịch vụ và nguyên tắc kế toán.
- **Billed amount:** số tiền đã xuất hóa đơn, có thể gồm trả trước/phí một lần.
- **Cash collected:** tiền thực thu; có thể khác thời điểm ghi nhận và kỳ dịch vụ.
- **ARR run-rate:** thường là \(12\times MRR_{\mathrm{snapshot}}\) nếu metric contract cho phép; không tự là **annual recognized revenue** hoặc **annual contract value**.

Một mục tiêu tối ưu **dòng tiền** cần cash data, không thay thế bằng MRR bridge.

## 2. Đơn vị phân tích và hai thời điểm snapshot

### 2.1. Chọn account-level để giải thích customer retention

Bài có **12 accounts A01–A12**, mỗi account có một mức tổng recurring MRR tại mỗi snapshot. Một account có nhiều plans/subscriptions ở sản phẩm thật cần tính:

\[
m_a(t)=\sum_{j:\ account(j)=a}MRR_{j}(t),
\]

**sau khi** đã khử các bản ghi version/trùng plan và xử lý các subscription liên quan. Khi tất cả subscriptions của một account về 0, đó là **account-level churn** theo chính sách.

Nếu một account có hai subscriptions và chỉ hủy một subscription, account MRR **giảm** nhưng account vẫn active: đây là **contraction tại account grain**, không phải full customer churn.

### 2.2. Period boundary

Bài sử dụng:

- **Opening snapshot:** \(t_0=\) **01/11/2026 00:00 UTC**.
- **Closing snapshot:** \(t_1=\) **01/12/2026 00:00 UTC**.
- **Movement period:** **[01/11, 01/12/2026)**, tức **toàn bộ tháng 11**.
- **Data extraction cutoff:** **08/12/2026 00:00 UTC**, giả định source đã đối soát các thay đổi effective trong tháng 11 và late-arrival window.
- **Tiền:** m VND/tháng (triệu VND trên một tháng).

Trong bộ số mô phỏng, mọi thay đổi đều **có hiệu lực trong tháng 11** và một account có tối đa **một biến động net** giữa hai snapshot. Bài sẽ có **ví dụ độc lập** về nhiều biến động trong cùng tháng để so exclusive net với gross event flows.

### 2.3. Snapshot MRR khác tổng các events trong tháng

Opening MRR là **trạng thái ngay tại t0**, Closing MRR là **trạng thái ngay tại t1**. MRR bridge phân tích:

\[
\Delta MRR=MRR(t_1)-MRR(t_0).
\]

Nó không phải tổng doanh thu mà khách đã tạo ra trong 30 ngày. Một mức giá thay đổi ngày 16/11 sẽ ảnh hưởng closing run-rate cả tháng theo mức mới, dù chỉ có hiệu lực **15 ngày** của tháng 11.

### 2.4. Khóa và tính đầy đủ

Tối thiểu cần:

- `account_id` có identity ổn định và duy nhất trong mỗi snapshot.
- `opening_mrr_m` và `closing_mrr_m` là m VND/tháng, không âm.
- `ever_paid_before_t0` cho account có MRR opening 0: đã từng có positive **paid** recurring MRR trước t0 hay chưa.
- Subscription IDs và effective events để giải thích movement nếu có nhiều subscriptions.
- Snapshot version, event-time, ingestion-time, cancellation/grace policies.
- Một trạng thái `unknown_history` nếu chưa đủ lịch sử để phân biệt New và Reactivation. **Không đoán** new chỉ từ zero opening MRR.

## 3. Năm thành phần của MRR bridge

Đặt \(O_a\) là opening MRR và \(C_a\) là closing MRR của account \(a\), đều không âm, đơn vị **triệu VND/tháng**. Gọi \(H_a=1\) nếu account **đã có recurring MRR dương trước t0**, dù tại t0 MRR bằng 0.

### 3.1. New MRR

Account **opening 0**, **closing dương**, **chưa từng trả phí trước t0**:

\[
\boxed{
NewMRR=\sum_{a:O_a=0,C_a>0,H_a=0} C_a.
}
\]

Ví dụ tài khoản chưa trả phí chuyển từ trial thành gói 120 triệu/tháng trong November → **New +120**.

**Không gọi** một subscription mới được add vào account đang trả phí là **New customer MRR**: nếu tổng account MRR tăng, đó là **Expansion** theo chính sách account-level.

### 3.2. Expansion MRR

Account đang trả phí ở cả hai snapshot và mức MRR tăng:

\[
\boxed{
ExpansionMRR=\sum_{a:O_a>0,C_a>O_a}(C_a-O_a).
}
\]

Ví dụ 100 → 150: **Expansion +50**.

Có thể do nâng gói, tăng seat, thêm sản phẩm định kỳ, hết discount hoặc thay đổi quantity. Nếu thay đổi chỉ do tỷ giá, cần báo FX movement riêng thay vì gọi sự tăng giá trị chuyển đổi là true expansion.

### 3.3. Contraction MRR

Account vẫn trả phí, nhưng mức MRR giảm:

\[
\boxed{
ContractionMRR=
\sum_{a:O_a>0,\ 0<C_a<O_a}(O_a-C_a).
}
\]

Đây là **mức giảm tuyệt đối dương** để dùng công thức MRR bridge với dấu trừ. Ví dụ 200 → 160: Contraction **40**, đưa vào bridge là **−40**.

Nếu toàn bộ customer MRR về 0, khoản mất không xếp vào Contraction mà thuộc **Churn MRR** theo định nghĩa chính.

### 3.4. Churn MRR

Account **opening dương**, **closing 0**:

\[
\boxed{
ChurnMRR=\sum_{a:O_a>0,C_a=0} O_a.
}
\]

Ví dụ 300 → 0: **Churn 300**, bridge ghi **−300**.

**Churn MRR theo tiền** khác **logo churn theo số account**. Một account giá trị 300 và một account giá trị 30 đều là một churned logo, nhưng mất MRR rất khác.

### 3.5. Reactivation MRR

Account **opening 0**, **closing dương** và **đã từng có paid recurring MRR dương trước t0**:

\[
\boxed{
ReactivationMRR=\sum_{a:O_a=0,C_a>0,H_a=1} C_a.
}
\]

Ví dụ account đã trả phí từ tháng 8, ngừng trước November, rồi quay lại mức 90 triệu/tháng trong November → **Reactivation +90**.

Điểm nhận dạng quan trọng: **“opening 0” chưa đủ để biết là New hay Reactivation**. Phải có lịch sử first paid/last paid hoặc ledger tin cậy.

### 3.6. Hai trạng thái không tạo MRR movement

- **Stable active:** \(O_a=C_a>0\). Có recurring MRR, nhưng **movement=0**.
- **Dormant inactive:** \(O_a=C_a=0\). Không tạo movement; không tự gọi là New, Churn hay Reactivation trong tháng này.

Với source dữ liệu đã xác minh, năm movement categories **không chồng lấp** trong **phân loại net opening→closing một kỳ**. Những account stable/dormant cần giữ trong population để đối soát logos và history.

## 4. MRR bridge và quy tắc dấu

Định nghĩa movement amounts \(N,E,K,L,R\) lần lượt New, Expansion, Contraction, Churn, Reactivation, trong đó **\(K,L\) là độ lớn dương của phần giảm**.

\[
\boxed{
MRR_{close}=MRR_{open}+N+E-K-L+R.
}
\]

**Không** viết \(+K+L\) nếu Contraction/Churn đang chứa độ lớn dương. Nếu data warehouse đã lưu movement của giảm là **số âm**, công thức thay đổi thành tổng đại số của movements; cần thống nhất sign convention và không nhân dấu trừ hai lần.

Với mỗi account:

\[
C_a-O_a=
\begin{cases}
+C_a & \text{New hoặc Reactivation},\\
+C_a-O_a & \text{Expansion},\\
-(O_a-C_a) & \text{Contraction},\\
-O_a & \text{Churn},\\
0 & \text{Stable/Dormant}.
\end{cases}
\]

Do mỗi account thuộc đúng một trường hợp theo dữ liệu đầu/cuối kỳ, tổng qua các account cho một **đẳng thức đối soát chính xác**.

### 4.1. Net New MRR

\[
\boxed{
NetNewMRR=N+E-K-L+R.
}
\]

Có thể gọi **Net MRR change** hoặc **net new MRR** nếu định nghĩa ở tổ chức đã được thống nhất. Tránh dùng “New MRR” (riêng khách mới) để chỉ cả NetNewMRR.

### 4.2. Gross positive/negative movement

\[
GrossPositive=N+E+R,
\]

\[
GrossNegative=K+L.
\]

Nếu một account tăng và giảm nhiều lần trong tháng, những công thức từ **net opening/closing account classification** có thể khác tổng các **gross event-level movements**. Cả hai hệ đều có thể đối soát về cùng closing MRR, nhưng không được trộn flow của một hệ với mẫu số/nhãn của hệ kia.

## 5. Bộ dữ liệu giả lập 12 account

### 5.1. Account state tại hai snapshots

| Account | Đã từng trả phí trước 01/11? | Opening MRR | Closing MRR | Nhóm theo net bridge | Biến động |
| --- | --- | ---: | ---: | --- | ---: |
| **A01** | Có | **100** | **150** | Expansion | **+50** |
| **A02** | Có | **200** | **160** | Contraction | **−40** |
| **A03** | Có | **300** | **0** | Churn | **−300** |
| **A04** | Có | **100** | **100** | Stable active | **0** |
| **A05** | Có | **400** | **500** | Expansion | **+100** |
| **A06** | Có | **250** | **200** | Contraction | **−50** |
| **A07** | Có | **150** | **0** | Churn | **−150** |
| **A08** | Chưa | **0** | **120** | New | **+120** |
| **A09** | Chưa | **0** | **80** | New | **+80** |
| **A10** | Có, từng active trước tháng 11 | **0** | **90** | Reactivation | **+90** |
| **A11** | Có, hiện dormant | **0** | **0** | Dormant | **0** |
| **A12** | Có | **500** | **500** | Stable active | **0** |
| **Tổng** | | **2.000** | **1.900** | | **−100** |

**Mọi giá trị MRR là triệu VND/tháng**, không phải hóa đơn thanh toán trong tháng. Các labels có mục đích minh họa; 12 account này được giả định có một paid recurring relationship đủ rõ ràng.

### 5.2. Lịch sử cần có cho A10/A11

- **A10:** đã có paid subscription trước t0, dừng từ tháng 9, tại **01/11 MRR=0**, tái kích hoạt ngày **22/11**, closing MRR **90**. → **Reactivation**, không phải New.
- **A11:** đã từng trả phí trước t0 nhưng không tái kích hoạt trong tháng; opening=closing=0. → **Dormant**, không phải churn mới của tháng 11.
- **A08/A09:** chưa từng có paid recurring MRR trước t0; vào trả phí trong November. → **New**.

Trong hệ thống thật, nếu kho dữ liệu chỉ giữ lịch sử 6 tháng nhưng account A10 trả phí từ 2 năm trước, có thể bị **nhầm thành New**. Đó là vấn đề **left truncation of history**; cần historical ledger hoặc phân loại unknown, không mặc nhiên “không tìm thấy lịch sử = chưa từng trả phí”.

### 5.3. Mốc thay đổi effective trong November

| Account | Ngày effective UTC | Trước | Sau | Ý nghĩa |
| --- | --- | ---: | ---: | --- |
| A08 | **04/11** | 0 | 120 | New paid |
| A02 | **05/11** | 200 | 160 | Downgrade |
| A03 | **08/11** | 300 | 0 | Cancel/churn |
| A05 | **10/11** | 400 | 500 | Expansion |
| A09 | **14/11** | 0 | 80 | New paid |
| A01 | **16/11** | 100 | 150 | Expansion |
| A06 | **18/11** | 250 | 200 | Contraction |
| A07 | **20/11** | 150 | 0 | Churn |
| A10 | **22/11** | 0 | 90 | Reactivation |

**A04, A11, A12 không đổi MRR trong kỳ** nên không có movement event. Mỗi thay đổi có **event-time**, không phải lúc user mở dashboard.

## 6. Tính MRR bridge bằng tay

### 6.1. Từng bucket

| Thành phần | Accounts | Số account tạo movement | MRR movement (triệu VND/tháng) |
| --- | --- | ---: | ---: |
| **New** | A08, A09 | **2** | \(120+80=\) **+200** |
| **Expansion** | A01, A05 | **2** | \(50+100=\) **+150** |
| **Contraction** | A02, A06 | **2** | \(-(40+50)=\) **−90** |
| **Churn** | A03, A07 | **2** | \(-(300+150)=\) **−450** |
| **Reactivation** | A10 | **1** | **+90** |
| Stable active | A04, A12 | 2 | 0 |
| Dormant | A11 | 1 | 0 |

Tổng net change:

\[
+200+150-90-450+90=\boxed{-100}.
\]

Từ opening:

\[
\boxed{
2.000+200+150-90-450+90=1.900.
}
\]

Đối soát thêm:

\[
GrossPositive=200+150+90=\boxed{440},
\]

\[
GrossNegative=90+450=\boxed{540},
\]

\[
440-540=\boxed{-100}.
\]

### 6.2. Waterfall MRR bridge

| Bước | Thay đổi | MRR sau bước |
| --- | ---: | ---: |
| **Opening MRR** | — | **2.000** |
| New MRR | +200 | **2.200** |
| Expansion MRR | +150 | **2.350** |
| Contraction MRR | −90 | **2.260** |
| Churn MRR | −450 | **1.810** |
| Reactivation MRR | +90 | **1.900** |
| **Closing MRR** | — | **1.900** |

Thứ tự các buckets trong waterfall **chỉ là thứ tự trình bày cộng trừ**; không phải thứ tự xảy ra của toàn bộ sự kiện. Sự kiện A08 New 04/11 xảy ra trước A01 Expansion 16/11, nhưng waterfall vẫn có thể hiển thị New trước Expansion vì mục tiêu là reconciliation.

### 6.3. Số lượng account và số tiền có thể đi khác hướng

Opening active accounts là A01–A07 và A12: **8**.

- **2 churned active accounts**: A03, A07.
- **6 opening accounts còn active cuối kỳ**: A01, A02, A04, A05, A06, A12.
- **2 new active accounts**: A08, A09.
- **1 reactivated active account**: A10.
- **1 dormant account vẫn inactive**: A11.

Vì vậy:

\[
ClosingActiveAccounts=8-2+2+1=\boxed{9}.
\]

Số active logos **tăng từ 8 lên 9**, trong khi MRR **giảm từ 2.000 xuống 1.900**. Không có mâu thuẫn: hai account churn mất **450 triệu MRR**, trong khi các khách mới/tái kích hoạt và expansion chưa bù đủ tiền mất.

### 6.4. Net growth rate

\[
\boxed{
MRRGrowthRate=
\frac{1.900-2.000}{2.000}
=-5\%.
}
\]

Đây là **thay đổi mức MRR của hai snapshots**, không nói doanh thu được ghi nhận tháng 11 giảm 5% so với tháng 10. Hai metric có thời gian và bản chất khác nhau.

## 7. NRR: phần MRR giữ lại của opening cohort, có tính expansion

**Net Revenue Retention (NRR)** đo mức recurring revenue của **tập account đã active ở opening**, sau expansion/contraction/churn, **không đưa new/reactivation từ opening-inactive vào numerator** trong công thức bài.

\[
\boxed{
NRR=
\frac{
OpeningMRR+ExpansionMRR-ContractionMRR-ChurnMRR
}{
OpeningMRR
}.
}
\]

Từ dữ liệu:

\[
NRR=
\frac{2.000+150-90-450}{2.000}
=\frac{1.610}{2.000}
=\boxed{80{,}5\%}.
\]

Tương đương tổng Closing MRR của tám account **opening active** là:

\[
150+160+0+100+500+200+0+500
=\boxed{1.610}.
\]

**NRR thấp hơn 100%**: opening cohort mất net recurring revenue trong tháng dù có expansions.

### 7.1. Vì sao không cộng New và Reactivation vào NRR?

Nếu cộng New 200 và Reactivation 90 rồi chia opening 2000, bạn nhận:

\[
\frac{1900}{2000}=95\%.
\]

Đây là **closing/opening total MRR ratio**, không phải NRR theo opening active cohort. **NRR 80,5%** đo khả năng giữ/mở rộng doanh thu từ **khách đã trả phí ở đầu kỳ**, trong khi 95% có cả hoạt động acquisition/reactivation bù đắp.

Với một số định nghĩa doanh nghiệp, reactivation của account **đã từng thuộc opening active cohort nhưng churn rồi quay lại trong kỳ** có thể được tính khác. Bài chọn **exclusive opening→closing account-level decomposition**; cần công bố rõ methodology và không trộn định nghĩa giữa các tháng.

### 7.2. NRR theo customer vs subscription grain

Một customer có thể giảm từ 200 xuống 150 vì hủy một trong hai subscriptions. **Customer-level NRR** tính contraction 50, không full customer churn.

Nếu tính **subscription-level NRR**, subscription hủy có thể là subscription churn, còn subscription còn lại giữ nguyên. Cả hai metric đều hữu ích nhưng cần ghi **grain** và không so lẫn như cùng một NRR.

## 8. GRR: phần MRR giữ lại, loại expansion

**Gross Revenue Retention (GRR)** loại bỏ upside từ expansion để phản ánh tổn thất contraction/churn trên opening MRR:

\[
\boxed{
GRR=
\frac{
OpeningMRR-ContractionMRR-ChurnMRR
}{
OpeningMRR
}.
}
\]

Trong ví dụ:

\[
GRR=
\frac{2.000-90-450}{2.000}
=\frac{1.460}{2.000}
=\boxed{73\%}.
\]

Chênh:

\[
NRR-GRR=\frac{ExpansionMRR}{OpeningMRR}
=\frac{150}{2000}=\boxed{7{,}5\text{ điểm phần trăm}}.
\]

GRR ở cấp account trong bài **không tính** New và Reactivation, và **không để Expansion làm giảm tổn thất ròng**. Vì không có giá âm, GRR theo cách đo này nằm giữa 0% và 100%, trong khi **NRR có thể lớn hơn 100%** nếu expansions vượt losses.

### 8.1. Churn, contraction, expansion rates

Lấy opening MRR làm mẫu số:

\[
\boxed{RevenueChurnRate=450/2000=22{,}5\%.}
\]

\[
\boxed{ContractionRate=90/2000=4{,}5\%.}
\]

\[
\boxed{ExpansionRate=150/2000=7{,}5\%.}
\]

Do đó:

\[
GRR=1-22{,}5\%-4{,}5\%=73\%.
\]

\[
NRR=1+7{,}5\%-4{,}5\%-22{,}5\%=80{,}5\%.
\]

**Không gọi** 22,5% là “22,5% customers churn” — đó là **churned MRR/opening MRR**, đơn vị doanh thu.

### 8.2. Logo retention và logo churn

Opening active logos: 8. Churn logos: 2. Active opening logos còn lại: 6.

\[
\boxed{
LogoRetention=\frac{6}{8}=75\%.
}
\]

\[
\boxed{
LogoChurn=\frac{2}{8}=25\%.
}
\]

**Logo retention 75%, GRR 73%, NRR 80,5%** là ba đại lượng khác nhau. Vì A03 và A07 có MRR khác nhau, revenue churn không đồng nhất logo churn.

Nếu bộ số có khách tăng 1.000 MRR và một khách 10 MRR rời bỏ, logo churn có thể cao nhưng NRR vẫn trên 100%. Luôn báo cả count và money.

### 8.3. Lỗi mẫu số bằng 0

Nếu một segment hoàn toàn không có opening paid MRR, **NRR và GRR trên segment đó không xác định**. Trong SQL dùng `NULLIF(OpeningMRR,0)`; trong Python/R dùng missing/NA có nhãn. Không gán 0% hoặc 100% rồi so với các segment có denominator.

## 9. MRR vận hành và ARR run-rate: không tự biến thành doanh thu năm

Opening MRR:

\[
2.000\text{ triệu VND/tháng}.
\]

Closing MRR:

\[
1.900\text{ triệu VND/tháng}.
\]

Nếu tất cả recurring rates giữ nguyên suốt 12 tháng tiếp theo, **snapshot run-rate ARR**:

\[
ARR^{runrate}_{close}=12\times1.900
=\boxed{22.800\text{ triệu VND/năm}}.
\]

Opening run-rate:

\[
12\times2.000=\boxed{24.000\text{ triệu VND/năm}}.
\]

Chênh run-rate:

\[
12\times(-100)=\boxed{-1.200\text{ triệu VND/năm}}.
\]

**Không** có nghĩa doanh nghiệp đã mất **1.200 triệu VND doanh thu ghi nhận trong tháng 11**. Đây là **phép annualize một mức monthly recurring** giả định rates không đổi. Thực tế nhiều accounts có thể đổi gói trong tháng 12, churn thêm hoặc có upsell.

### 9.1. Không gọi ARR run-rate là contracted ARR

Một hợp đồng trả năm có discount đặc biệt, ngày hiệu lực, commitment hoặc usage tiers có thể khiến **contracted ARR**, **accounting revenue** và **12×observed MRR** khác nhau. Trong module, trước khi báo một trong các khái niệm đó, hãy chốt:

- MRR net hay gross discount?
- Bao gồm usage/subscriptions nào?
- Effective date hay invoice date?
- Active dunning/grace status?
- Có thêm contracted future commitments không?
- Currency conversion và snapshot FX policy?

## 10. Python: tạo opening/closing snapshots của 12 accounts

Các khối Python bên dưới dùng **pandas** và **NumPy**, không cần file ngoài và **không tạo dữ liệu thực**. Mã khai báo đủ 12 accounts, hai snapshots, lịch sử paid và ngày biến động.

~~~python
import pandas as pd
import numpy as np

start_at = pd.Timestamp("2026-11-01T00:00:00Z")
end_at = pd.Timestamp("2026-12-01T00:00:00Z")
extract_at = pd.Timestamp("2026-12-08T00:00:00Z")

# Amount unit: million VND per MONTH, not monthly cash.
accounts = pd.DataFrame([
    ("A01",100.0,150.0,True),
    ("A02",200.0,160.0,True),
    ("A03",300.0,  0.0,True),
    ("A04",100.0,100.0,True),
    ("A05",400.0,500.0,True),
    ("A06",250.0,200.0,True),
    ("A07",150.0,  0.0,True),
    ("A08",  0.0,120.0,False),
    ("A09",  0.0, 80.0,False),
    ("A10",  0.0, 90.0,True),
    ("A11",  0.0,  0.0,True),
    ("A12",500.0,500.0,True),
],columns=[
    "account_id",
    "opening_mrr_m",
    "closing_mrr_m",
    "ever_paid_before_start",
])

assert len(accounts) == 12
assert accounts["account_id"].is_unique
assert not accounts.isna().any().any()
assert (accounts[["opening_mrr_m","closing_mrr_m"]]>=0).all().all()
assert np.isclose(accounts["opening_mrr_m"].sum(),2000)
assert np.isclose(accounts["closing_mrr_m"].sum(),1900)
assert start_at<end_at<extract_at

print(accounts)
~~~

### 10.1. Điều kiện của historical-paid flag

Flag `ever_paid_before_start` = True chỉ có nghĩa account đã có **positive paid MRR ở bất cứ lúc nào trước t0**. Với account mở kỳ đã active, flag có thể True (như ví dụ), nhưng phân loại New/Reactivation chỉ dùng flag khi **opening=0, closing>0**.

Nếu flag là NULL (không đủ lịch sử), nên có nhóm **unknown origin** và cảnh báo reconciliation, không tự False để tăng New MRR. Để giữ năm buckets hoàn chỉnh trong bộ số, tất cả flags đều được xác định.

### 10.2. Python kiểm tra tính đúng đắn của account grain

~~~python
assert accounts.groupby("account_id").size().max()==1

opening_active = accounts["opening_mrr_m"].gt(0)
closing_active = accounts["closing_mrr_m"].gt(0)

assert opening_active.sum()==8
assert closing_active.sum()==9

# Accounts active in both opening and closing.
assert (opening_active & closing_active).sum()==6

# No negative recurring MRR in this artificial contract.
assert not (accounts["opening_mrr_m"]<0).any()
assert not (accounts["closing_mrr_m"]<0).any()
~~~

Nếu production có **negative adjustment** hoặc credit tạm thời, không ép nó thành MRR âm như một “gói thuê bao”; cần tách recurring price, one-time adjustments và accounting corrections trước khi tính bridge.

## 11. Python: phân loại năm buckets và đối soát

### 11.1. Quy tắc không chồng lấp

~~~python
import pandas as pd
import numpy as np

o = accounts["opening_mrr_m"]
c = accounts["closing_mrr_m"]
prior = accounts["ever_paid_before_start"]

conditions = [
    o.eq(0) & c.gt(0) & ~prior,
    o.eq(0) & c.gt(0) & prior,
    o.gt(0) & c.gt(o),
    o.gt(0) & c.gt(0) & c.lt(o),
    o.gt(0) & c.eq(0),
    o.gt(0) & c.eq(o),
    o.eq(0) & c.eq(0),
]
labels = [
    "new","reactivation","expansion","contraction",
    "churn","stable_active","dormant",
]

accounts["movement_category"] = np.select(
    conditions,labels,default="invalid"
)
accounts["delta_mrr_m"] = c-o
assert not accounts["movement_category"].eq("invalid").any()

expected_labels = {
    "A01":"expansion",
    "A02":"contraction",
    "A03":"churn",
    "A04":"stable_active",
    "A05":"expansion",
    "A06":"contraction",
    "A07":"churn",
    "A08":"new",
    "A09":"new",
    "A10":"reactivation",
    "A11":"dormant",
    "A12":"stable_active",
}
actual_labels = accounts.set_index(
    "account_id"
)["movement_category"].to_dict()

assert actual_labels==expected_labels
print(accounts[[
    "account_id","opening_mrr_m","closing_mrr_m",
    "movement_category","delta_mrr_m"
]])
~~~

### 11.2. Tính movement amounts: giảm là độ lớn dương

~~~python
movement = accounts.groupby("movement_category").agg(
    n_accounts=("account_id","nunique"),
    net_delta_mrr_m=("delta_mrr_m","sum"),
)

new_m = movement.loc["new","net_delta_mrr_m"]
exp_m = movement.loc["expansion","net_delta_mrr_m"]
react_m = movement.loc["reactivation","net_delta_mrr_m"]

# The table stores negative signed deltas for these two.
contraction_m = -movement.loc["contraction","net_delta_mrr_m"]
churn_m = -movement.loc["churn","net_delta_mrr_m"]

opening_m = accounts["opening_mrr_m"].sum()
closing_m = accounts["closing_mrr_m"].sum()

expected_bridge = {
    "opening":2000.0,
    "new":200.0,
    "expansion":150.0,
    "contraction":90.0,
    "churn":450.0,
    "reactivation":90.0,
    "closing":1900.0,
}
actual_bridge = {
    "opening":opening_m,
    "new":new_m,
    "expansion":exp_m,
    "contraction":contraction_m,
    "churn":churn_m,
    "reactivation":react_m,
    "closing":closing_m,
}

for label, expected in expected_bridge.items():
    assert np.isclose(actual_bridge[label],expected)

reconciled = (
    opening_m + new_m + exp_m
    - contraction_m - churn_m + react_m
)

assert np.isclose(reconciled,closing_m)
assert np.isclose(accounts["delta_mrr_m"].sum(),-100)

print("Bridge, million VND/month:",actual_bridge)
print("RECONCILIATION:",reconciled,closing_m)
~~~

### 11.3. Đếm số logos theo category

~~~python
expected_count = {
    "new":2,
    "expansion":2,
    "contraction":2,
    "churn":2,
    "reactivation":1,
    "stable_active":2,
    "dormant":1,
}

for label, n in expected_count.items():
    assert int(movement.loc[label,"n_accounts"])==n

assert sum(expected_count.values())==len(accounts)
assert (
    opening_active.sum()
    -expected_count["churn"]
    +expected_count["new"]
    +expected_count["reactivation"]
)==closing_active.sum()

print(movement.sort_index())
~~~

**Lưu ý:** categories theo account **không đồng nghĩa event types** nếu account đổi gói nhiều lần. Bài chính áp dụng phân loại net đầu–cuối trên một population 12 accounts duy nhất.

## 12. Python: NRR, GRR, logo retention, net new MRR và ARR

~~~python
import numpy as np

nrr = (
    opening_m+exp_m-contraction_m-churn_m
)/opening_m

grr = (
    opening_m-contraction_m-churn_m
)/opening_m

revenue_churn_rate = churn_m/opening_m
contraction_rate = contraction_m/opening_m
expansion_rate = exp_m/opening_m
mrr_growth = (closing_m-opening_m)/opening_m

opening_paid = accounts["opening_mrr_m"].gt(0)
still_paid = accounts["closing_mrr_m"].gt(0)

logo_retention = (
    (opening_paid & still_paid).sum()
    / opening_paid.sum()
)
logo_churn = (
    (opening_paid & ~still_paid).sum()
    / opening_paid.sum()
)

net_new_mrr = (
    new_m+exp_m-contraction_m-churn_m+react_m
)
arr_runrate_close_m_vnd_per_year = closing_m*12

assert np.isclose(nrr,0.805)
assert np.isclose(grr,0.73)
assert np.isclose(revenue_churn_rate,0.225)
assert np.isclose(contraction_rate,0.045)
assert np.isclose(expansion_rate,0.075)
assert np.isclose(logo_retention,0.75)
assert np.isclose(logo_churn,0.25)
assert np.isclose(net_new_mrr,-100.0)
assert np.isclose(mrr_growth,-0.05)
assert np.isclose(arr_runrate_close_m_vnd_per_year,22800)

# Independent check: only opening paid cohort counts for NRR.
opening_cohort_ending = (
    accounts.loc[opening_paid,"closing_mrr_m"].sum()
)
assert np.isclose(opening_cohort_ending,1610)
assert np.isclose(opening_cohort_ending/opening_m,nrr)

print({
    "NRR":nrr,
    "GRR":grr,
    "revenue_churn_rate":revenue_churn_rate,
    "logo_retention":logo_retention,
    "net_new_mrr_m":net_new_mrr,
    "ARR_runrate_m_per_year":arr_runrate_close_m_vnd_per_year,
})
~~~

Những asserts kiểm tra **số học của mô phỏng**. Chúng không bảo đảm nguồn subscription ledger thật đã loại duplicate, xử lý đúng payment delinquency, discounts, currency và timestamp.


## 13. Event ledger và kiểm tra nguồn thay đổi MRR

Bảng đầu/cuối kỳ giúp **phân rã net MRR**, nhưng không giải thích đầy đủ **nguyên nhân nghiệp vụ**: nâng gói, tăng seat, hết discount, tự hủy, dunning, lỗi thanh toán, chuyển sản phẩm hoặc correction. Để kiểm toán, cần event ledger có:

- `movement_event_id` duy nhất.
- `account_id` và nếu cần `subscription_id`.
- `effective_at`: thời gian hiệu lực nghiệp vụ, không phải thời gian ingested.
- `mrr_before_m` và `mrr_after_m` tại **cùng grain** (account hoặc subscription, không đổi).
- `event_reason`: change plan, quantity, voluntary cancellation, failed billing, reactivation, refund correction...
- `recorded_at`/`ingested_at`, source event, adjustment version và dedup rules.
- Payment/contract facts phù hợp để xác minh paid trạng thái lịch sử.

### 13.1. Python: dựng event ledger cho chín biến động trong November

~~~python
import pandas as pd
import numpy as np

# One net movement event per changing account in this case.
events = pd.DataFrame([
    ("A08","2026-11-04T00:00:00Z",  0.,120.,"first_paid"),
    ("A02","2026-11-05T00:00:00Z",200.,160.,"downgrade"),
    ("A03","2026-11-08T00:00:00Z",300.,  0.,"cancellation"),
    ("A05","2026-11-10T00:00:00Z",400.,500.,"upsell"),
    ("A09","2026-11-14T00:00:00Z",  0., 80.,"first_paid"),
    ("A01","2026-11-16T00:00:00Z",100.,150.,"upsell"),
    ("A06","2026-11-18T00:00:00Z",250.,200.,"downgrade"),
    ("A07","2026-11-20T00:00:00Z",150.,  0.,"cancellation"),
    ("A10","2026-11-22T00:00:00Z",  0., 90.,"return_to_paid"),
],columns=[
    "account_id","effective_at","mrr_before_m",
    "mrr_after_m","reason",
])
events["effective_at"] = pd.to_datetime(
    events["effective_at"],utc=True
)
events["movement_event_id"] = [
    f"EV{i:03d}" for i in range(1,len(events)+1)
]
events["delta_mrr_m"] = (
    events["mrr_after_m"]-events["mrr_before_m"]
)

assert events["movement_event_id"].is_unique
assert events["account_id"].is_unique
assert (events["effective_at"]>=start_at).all()
assert (events["effective_at"]<end_at).all()
assert (events["mrr_before_m"]>=0).all()
assert (events["mrr_after_m"]>=0).all()

# Reconcile each event before/after against the two snapshots.
replay = events.merge(
    accounts[[
        "account_id","opening_mrr_m","closing_mrr_m"
    ]],
    how="left",on="account_id",validate="one_to_one"
)
assert replay["opening_mrr_m"].notna().all()
assert np.allclose(
    replay["mrr_before_m"],replay["opening_mrr_m"]
)
assert np.allclose(
    replay["mrr_after_m"],replay["closing_mrr_m"]
)
assert np.isclose(events["delta_mrr_m"].sum(),-100)

print(events.sort_values("effective_at"))
~~~

Trong dữ liệu chính, event delta cộng ra **−100 triệu VND/tháng**, bằng closing–opening. Các account A04/A11/A12 không đổi được giữ trong snapshots nhưng **không có movement event**.

### 13.2. Late-arriving events và bitemporal policy

Một cancellation có `effective_at=20/11` nhưng `ingested_at=03/12` có thể:

- Xuất hiện trong **MRR November corrected retrospectively** khi chạy báo cáo ngày 08/12.
- Không xuất hiện trong báo cáo “**những gì hệ thống biết tại 01/12**” được chạy đúng ngày đó.

Hai câu hỏi hợp lệ nhưng khác nhau. Báo cáo sản xuất phải ghi rõ **event-time snapshot** hay **knowledge-time snapshot**, khi nào **freeze** tháng, và cách xuất lại version sau billing adjustments.

Không “sửa” MRR bằng cách cộng trừ trực tiếp event ledger vào một snapshot đã bao gồm cùng sự kiện, vì sẽ **double count movement**. Cần một **source-of-truth path** cho mỗi view: snapshot diff hoặc event replay đã reconcile.

### 13.3. Kiểm tra lỗi thứ tự sự kiện

Với nhiều movements/account, cần các bất biến:

1. Sắp thứ tự theo effective timestamp và deterministic event sequence.
2. `event_k.mrr_after` phải bằng `event_(k+1).mrr_before` ở **cùng account/subscription grain**.
3. MRR trước event đầu tiên phải khớp opening snapshot.
4. MRR sau event cuối cùng phải khớp closing snapshot.
5. Snapshot effective phải không âm và không trộn currency.
6. Event duplicate/retry không được tạo hai movements.
7. Backdated corrections không được tự lấy cả bản gốc và bản sửa như hai business changes.

Nếu không khớp, **không ép thêm một “Other MRR” không giải thích được** chỉ để bridge cân, trừ khi có định nghĩa minh bạch cho loại adjustment và reconciliation cùng nguồn.

## 14. Net snapshot movements khác gross event movements

Trường hợp chính đơn giản: mỗi account chỉ có một lần thay đổi nên bucket theo **opening→closing** và bucket event-level trùng nhau. Trong sản phẩm thật, một account có thể đổi gói nhiều lần trong cùng kỳ.

### 14.1. Ví dụ độc lập B01: tăng rồi giảm

**Không cộng B01 vào bảng 12 accounts**. Giả sử:

- Opening MRR **100**.
- D10: nâng gói **100 → 180**, event expansion **+80**.
- D20: hạ gói **180 → 150**, event contraction **−30**.
- Closing MRR **150**.

**Phân loại exclusive net opening→closing:**

\[
150-100=+50
\]

⇒ **Expansion +50**, Contraction **0** trong snapshot net buckets của account này.

**Phân loại gross event-level:**

\[
Expansion_{events}=80,\quad Contraction_{events}=30.
\]

\[
100+80-30=\boxed{150}.
\]

**Cả hai bridge đúng** nếu dùng nhất quán; nhưng dashboard net không nhìn thấy 30 contraction event trong khi dashboard gross events có. Một hệ thống marketing cần kiểm tra cả hai nếu muốn biết có tình trạng khách **nâng gói rồi hạ ngay**.

### 14.2. Ví dụ độc lập B02: churn rồi quay lại ngay trong tháng

Một account opening **200**, D5 hủy **200 → 0**, D25 mua lại **0 → 160**, closing **160**.

- **Snapshot net classification:** Contraction **40** vì opening > 0, closing > 0 và closing < opening.
- **Gross event description:** Churn **200** ở D5, return-to-paid **160** ở D25.

**Không** được cộng cả snapshot Contraction 40 với event Churn 200 và event Reactivation 160 thành một bridge — sẽ double count. Event “return-to-paid” trong tháng không nhất thiết cùng định nghĩa **Reactivation MRR** ở account opening=0 của bài.

### 14.3. Hai định nghĩa nên được gắn nhãn rõ

| Phân tích | Grain | Ưu điểm | Giới hạn |
| --- | --- | --- | --- |
| **Snapshot net MRR bridge** | Account × period | Đối soát opening/closing; mutual-exclusive buckets | Che những biến động đảo chiều trong tháng |
| **Gross movement event ledger** | Account/subscription × event | Phát hiện upsell/downgrade liên tiếp, re-start trong tháng | Dễ bị duplicate/retry; buckets có thể không độc quyền theo account |
| **Within-month MRR level** | Account × effective-time interval | Phân tích MRR chạy theo ngày, estimate accrual nếu policy phù hợp | Cần đầy đủ effective timestamp, cancellations và version |

**Không gọi tổng gross expansion từ event ledger là net expansion của snapshot** nếu hai số khác nhau. Tên KPI nên chứa `method_version` và `measurement_grain`.

### 14.4. Python: đối chiếu ví dụ B01 độc lập

~~~python
import numpy as np
import pandas as pd

b01 = pd.DataFrame([
    ("2026-11-10",100.,180.),
    ("2026-11-20",180.,150.),
],columns=["day","before_mrr_m","after_mrr_m"])

b01["delta_mrr_m"] = (
    b01["after_mrr_m"]-b01["before_mrr_m"]
)

gross_expansion = b01.loc[
    b01["delta_mrr_m"]>0,"delta_mrr_m"
].sum()
gross_contraction = -b01.loc[
    b01["delta_mrr_m"]<0,"delta_mrr_m"
].sum()

net_expansion_from_snapshots = max(150.-100.,0.)

assert np.isclose(gross_expansion,80)
assert np.isclose(gross_contraction,30)
assert np.isclose(net_expansion_from_snapshots,50)
assert np.isclose(
    100+gross_expansion-gross_contraction,150
)

print(
    "Event gross expansion/contraction:",
    gross_expansion,gross_contraction
)
print(
    "Snapshot net expansion:",
    net_expansion_from_snapshots
)
~~~

## 15. Không đồng nhất MRR movement với doanh thu tháng

Một thay đổi MRR vào giữa tháng không tạo ra cùng mức doanh thu ghi nhận **cho toàn bộ tháng** nếu dịch vụ được cung cấp theo thời gian.

### 15.1. Ví dụ A01 tăng mức recurring từ ngày 16/11

Ở đầu November, A01 có MRR **100 triệu/tháng**. Ngày **16/11 00:00 UTC**, tăng thành **150 triệu/tháng**.

Với tháng 11 **30 ngày**, giả định dịch vụ được ghi nhận **đều theo ngày**, không có khoản một lần hoặc accounting complexity:

- 01–15/11: **15 ngày** ở mức 100.
- 16–30/11: **15 ngày** ở mức 150.

Doanh thu thuê bao tháng 11 **ước tính theo giả định accrual đơn giản**:

\[
Revenue^{Nov}_{A01}
=100\times15/30+150\times15/30
=\boxed{125\text{ triệu VND}}.
\]

Nhưng:

\[
OpeningMRR=100,\quad ClosingMRR=150,
\]

\[
ExpansionMRR=\boxed{50\text{ triệu VND/tháng}}.
\]

**125 (recognized amount minh họa) khác 150 (closing MRR level)**. MRR không phải một dòng doanh thu của cả tháng.

### 15.2. Tại sao không dùng công thức prorate cho mọi sản phẩm?

Trong thực tế:

- Hợp đồng có billing cycle khác tháng lịch.
- Invoice có thể phát hành trước, thanh toán sau.
- Seats/usage metering tính theo một chính sách riêng.
- Thời điểm bắt đầu dịch vụ khác ngày payment success.
- Credits/refunds điều chỉnh kế toán có thể ghi sau.
- Annual prepaid subscriptions có deferred revenue.
- Thuế, FX và revenue recognition có quy tắc riêng.

Phép \((daily recurring rate)\times(days)\) là **minh họa** cho sự khác biệt giữa rate snapshot và revenue flow, không thay thế general ledger/finance revenue source.

### 15.3. Python: tính theo ngày, chỉ cho ví dụ A01

~~~python
from datetime import date
import numpy as np

days_before = (date(2026,11,16)-date(2026,11,1)).days
days_after = (date(2026,12,1)-date(2026,11,16)).days

accrued_nov_m = (
    100*days_before/30 + 150*days_after/30
)

assert days_before==15
assert days_after==15
assert np.isclose(accrued_nov_m,125)
assert not np.isclose(accrued_nov_m,150)

print(
    "A01 simple November accrual:",
    accrued_nov_m,"million VND"
)
~~~

**Báo cáo MRR bridge** và **báo cáo recognized subscription revenue** phải có nguồn và cách đối soát riêng. Một khoản tiền trả năm **1.200 triệu** không được cộng như New MRR 1.200 trong tháng nhận tiền nếu annual plan rate chỉ **100 triệu/tháng**.

## 16. Chất lượng nguồn billing: edge cases cần quy ước từ trước

### 16.1. Trial, freemium và first paid

Một account đăng ký trial ngày 20/10, MRR opening November 0, first paid ngày 04/11 và chưa từng trả trước → **New MRR** ở November.

Một account đã có paid từ tháng 7, chuyển freemium trong October, rồi quay lại paid ở November → **Reactivation MRR**.

Nếu thiếu paid history, không suy trạng thái từ nhãn `created_at` (ngày tạo account) vì **account có thể được tạo từ lâu trước khi trả phí lần đầu**.

### 16.2. Downgrade, churn và pause

| Tình huống | Phân loại minh họa theo account net snapshots |
| --- | --- |
| 200 → 150, vẫn active | **Contraction 50** |
| 200 → 0, hết hiệu lực paid | **Churn 200** |
| 0 → 150, chưa từng paid | **New 150** |
| 0 → 150, đã từng paid | **Reactivation 150** |
| 200 → 200, không đổi | **Stable active** |
| 0 → 0, dormant | **No movement** |

Nếu có **paid pause** (tạm dừng nhưng có nghĩa vụ thu tiền) hoặc **grace period**, cần quyết định MRR có được giữ trong thời gian đó không. Không tùy tiện cho cả tháng zero rồi gọi churn nếu contract vẫn cam kết và doanh nghiệp vẫn đủ điều kiện ghi nhận recurring revenue theo chính sách.

### 16.3. Failed payment và dunning

Một invoice bị decline không luôn đồng nghĩa subscription **churn ngay thời điểm charge fail**. Có thể có retry dunning, grace, payment recovered hoặc suspended access.

Chính sách đo cần trả lời:

- Churn khi subscription bị cancel effective, hay khi dunning quá hạn?
- MRR có được giữ trong retry window?
- Nếu payment recovered, đó là **reactivation** hay không có thay đổi MRR?
- Có đưa accounts delinquent vào active MRR nhưng đồng thời flag risk không?

Chính sách nào cũng cần nhất quán qua tháng và có reconciliation với billing/contract ledger. Nếu đổi policy, **trend NRR/GRR có thể đổi dù khách không thay đổi hành vi**.

### 16.4. Recurring discounts, coupon expiry, price increases

Ví dụ discount định kỳ hết hạn:

- Net recurring rate 100 → 120, customer vẫn giữ gói.
- Snapshot movement là **Expansion 20** nếu policy dùng **net MRR**.

Nhưng đó có thể là **price realization/discount expiration**, không phải upsell quantity. Nếu muốn tách nguyên nhân tăng MRR, nên có **reason decomposition**: seat expansion, price increase, add-on, discount expiry và FX. Chỉ năm buckets không đủ để đo **giá trị tăng thêm do khách dùng nhiều hơn**.

### 16.5. Multi-subscription, multi-product và hợp đồng đa account

Nếu một account có products P1 và P2:

- P1 MRR 100 → 0.
- P2 MRR 200 → 200.

Tổng account MRR **300 → 200** ⇒ **Contraction 100** ở account level.

Ở subscription-level, P1 **churn 100**, P2 stable. Đừng kết luận “account churned” chỉ vì một plan/subscription bị cancel.

Nếu subscription có thể thuộc nhiều billing accounts/legal entities, cần owner and attribution rules trước khi tổng hợp. Không cộng MRR của cùng subscription cho cả parent account và child account.

### 16.6. Currency, exchange rates và FX movement

Một subscription USD với committed recurring rate **100 USD/tháng** có thể quy đổi VND khác nhau giữa 01/11 và 01/12 do FX, ngay cả khi USD price không đổi.

Để đo **organic movement**, có thể:

- Giữ MRR theo **native currency** cho reconciliation.
- Quy đổi **cùng FX rate cố định** ở hai snapshots (constant currency).
- Tách **FX impact** thành bucket riêng khi quy đổi báo cáo.

Nếu dùng spot FX tại mỗi snapshot rồi gọi toàn bộ chênh là Expansion/Contraction, dashboard có thể gán tăng trưởng giả do tỷ giá. Ví dụ chính hoàn toàn bằng VND, không có FX movements.

### 16.7. Migration giữa plans không nên tạo churn giả

Khách chuyển plan Basic → Pro cùng thời điểm. Nếu tracking theo `subscription_id`, Basic bị cancel và Pro được tạo mới, dẫn tới “churn 100” + “new 150” dù customer chỉ tăng tổng từ **100 lên 150**. Ở **account-level bridge**, đó là **Expansion +50**.

Nếu mục tiêu là đo product-level plan migration, có thể báo churn/new subscription events, nhưng không gọi là **logo churn/new logos**. Cần hierarchy theo account/customer.

## 17. SQL PostgreSQL: tính bridge từ bốn cột account snapshots

Đoạn SQL sau dùng **VALUES 12 dòng**, **độc lập với database thực tế**. Nó dùng cùng định nghĩa với Python:

- `opening_mrr_m`, `closing_mrr_m`: triệu VND/tháng, không âm.
- `ever_paid_before_start`: boolean đã có paid MRR dương trước đầu kỳ.
- Mỗi `account_id` xuất hiện đúng một lần.
- `Contraction` và `Churn` là **độ lớn dương**.

### 17.1. Query chạy độc lập và đối soát kết quả

~~~sql
-- PostgreSQL; self-contained artificial dataset.
WITH account_input(
    account_id,opening_mrr_m,closing_mrr_m,
    ever_paid_before_start
) AS (
    VALUES
      ('A01',100::numeric,150::numeric,true),
      ('A02',200::numeric,160::numeric,true),
      ('A03',300::numeric,  0::numeric,true),
      ('A04',100::numeric,100::numeric,true),
      ('A05',400::numeric,500::numeric,true),
      ('A06',250::numeric,200::numeric,true),
      ('A07',150::numeric,  0::numeric,true),
      ('A08',  0::numeric,120::numeric,false),
      ('A09',  0::numeric, 80::numeric,false),
      ('A10',  0::numeric, 90::numeric,true),
      ('A11',  0::numeric,  0::numeric,true),
      ('A12',500::numeric,500::numeric,true)
),
classified AS (
    SELECT
        *,
        closing_mrr_m-opening_mrr_m AS delta_mrr_m,
        CASE
            WHEN opening_mrr_m=0
             AND closing_mrr_m>0
             AND NOT ever_paid_before_start
                THEN 'new'
            WHEN opening_mrr_m=0
             AND closing_mrr_m>0
             AND ever_paid_before_start
                THEN 'reactivation'
            WHEN opening_mrr_m>0
             AND closing_mrr_m>opening_mrr_m
                THEN 'expansion'
            WHEN opening_mrr_m>0
             AND closing_mrr_m>0
             AND closing_mrr_m<opening_mrr_m
                THEN 'contraction'
            WHEN opening_mrr_m>0
             AND closing_mrr_m=0
                THEN 'churn'
            WHEN opening_mrr_m>0
             AND closing_mrr_m=opening_mrr_m
                THEN 'stable_active'
            WHEN opening_mrr_m=0
             AND closing_mrr_m=0
                THEN 'dormant'
            ELSE 'invalid'
        END AS movement_category
    FROM account_input
),
bridge AS (
    SELECT
        COUNT(*) AS accounts,
        SUM(opening_mrr_m) AS opening_mrr_m,
        SUM(closing_mrr_m) AS closing_mrr_m,
        SUM(CASE WHEN movement_category='new'
                 THEN delta_mrr_m ELSE 0 END)
            AS new_mrr_m,
        SUM(CASE WHEN movement_category='expansion'
                 THEN delta_mrr_m ELSE 0 END)
            AS expansion_mrr_m,
        SUM(CASE WHEN movement_category='contraction'
                 THEN -delta_mrr_m ELSE 0 END)
            AS contraction_mrr_m,
        SUM(CASE WHEN movement_category='churn'
                 THEN -delta_mrr_m ELSE 0 END)
            AS churn_mrr_m,
        SUM(CASE WHEN movement_category='reactivation'
                 THEN delta_mrr_m ELSE 0 END)
            AS reactivation_mrr_m,
        COUNT(*) FILTER (
            WHERE opening_mrr_m>0
        ) AS opening_active_accounts,
        COUNT(*) FILTER (
            WHERE closing_mrr_m>0
        ) AS closing_active_accounts,
        COUNT(*) FILTER (
            WHERE opening_mrr_m>0 AND closing_mrr_m>0
        ) AS retained_opening_accounts,
        COUNT(*) FILTER (
            WHERE movement_category='churn'
        ) AS churned_accounts,
        COUNT(*) FILTER (
            WHERE movement_category='invalid'
        ) AS invalid_accounts
    FROM classified
)
SELECT
    *,
    (
        opening_mrr_m
        +new_mrr_m+expansion_mrr_m
        -contraction_mrr_m-churn_mrr_m
        +reactivation_mrr_m
    ) AS reconciled_closing_mrr_m,
    (
        new_mrr_m+expansion_mrr_m
        -contraction_mrr_m-churn_mrr_m
        +reactivation_mrr_m
    ) AS net_new_mrr_m,
    (
        opening_mrr_m+expansion_mrr_m
        -contraction_mrr_m-churn_mrr_m
    )/NULLIF(opening_mrr_m,0) AS nrr,
    (
        opening_mrr_m-contraction_mrr_m-churn_mrr_m
    )/NULLIF(opening_mrr_m,0) AS grr,
    retained_opening_accounts::numeric
      / NULLIF(opening_active_accounts,0) AS logo_retention
FROM bridge;
~~~

Kết quả kỳ vọng:

| Metric | Giá trị |
| --- | ---: |
| Accounts | **12** |
| Opening MRR | **2.000** |
| Closing MRR | **1.900** |
| New | **200** |
| Expansion | **150** |
| Contraction (magnitude) | **90** |
| Churn (magnitude) | **450** |
| Reactivation | **90** |
| Reconciled closing | **1.900** |
| Net new MRR | **−100** |
| NRR | **0,805** |
| GRR | **0,730** |
| Opening active accounts | **8** |
| Closing active accounts | **9** |
| Retained opening accounts | **6** |
| Churned accounts | **2** |
| Invalid accounts | **0** |

### 17.2. SQL production giả định: snapshot source phải đầy đủ

**Schema minh họa, chưa xác minh có tồn tại:**

- `billing.account_mrr_snapshots(account_id,snapshot_at,mrr_m)`: **một dòng/account/snapshot**, bao gồm explicit 0 cho inactive accounts trong population.
- `billing.account_paid_history(account_id,ever_paid_before_period)`: một dòng/account, **có thể NULL** nếu chưa đủ lịch sử.

Bước quan trọng:

1. Xác minh snapshot t0 và t1 **đã có cùng population** hoặc chuẩn hóa population union có distinction **true zero vs missing snapshot row**.
2. Verify unique `(account_id,snapshot_at)`.
3. Join history **many-to-one** theo account, không nhân subscription rows.
4. Chặn account thiếu historical status mà opening=0 và closing>0.
5. Phân loại net delta và group category như query tự chứa ở trên.

Một query **chỉ minh họa phần chuẩn hóa đầu vào**, chưa phải job production hoàn chỉnh:

~~~sql
-- PostgreSQL: must verify both snapshots are complete
-- for the same account universe before running.
WITH opening AS (
    SELECT account_id,mrr_m AS opening_mrr_m
    FROM billing.account_mrr_snapshots
    WHERE snapshot_at =
        TIMESTAMPTZ '2026-11-01 00:00:00+00'
),
closing AS (
    SELECT account_id,mrr_m AS closing_mrr_m
    FROM billing.account_mrr_snapshots
    WHERE snapshot_at =
        TIMESTAMPTZ '2026-12-01 00:00:00+00'
),
paired AS (
    SELECT
        COALESCE(o.account_id,c.account_id) AS account_id,
        o.opening_mrr_m,
        c.closing_mrr_m,
        h.ever_paid_before_period
    FROM opening AS o
    FULL OUTER JOIN closing AS c
      ON o.account_id=c.account_id
    LEFT JOIN billing.account_paid_history AS h
      ON h.account_id=COALESCE(o.account_id,c.account_id)
)
SELECT
    *,
    CASE
        WHEN opening_mrr_m IS NULL
          OR closing_mrr_m IS NULL
          THEN 'INCOMPLETE_SNAPSHOT'
        WHEN opening_mrr_m=0
          AND closing_mrr_m>0
          AND ever_paid_before_period IS NULL
          THEN 'UNKNOWN_NEW_VS_REACTIVATED'
        ELSE 'READY_FOR_CLASSIFICATION'
    END AS qa_status
FROM paired
ORDER BY account_id;
~~~

**Không tự `COALESCE(opening_mrr_m,0)` cho missing snapshot rows** mà không chứng minh vắng mặt đúng nghĩa recurring MRR=0. Nếu một snapshot bị thiếu do pipeline lỗi, việc điền 0 sẽ tạo New/Churn MRR giả.

### 17.3. SQL QA: uniqueness, âm MRR, thiếu lịch sử

~~~sql
-- Duplicate account/snapshot.
SELECT account_id,snapshot_at,COUNT(*) AS n
FROM billing.account_mrr_snapshots
WHERE snapshot_at IN (
    TIMESTAMPTZ '2026-11-01 00:00:00+00',
    TIMESTAMPTZ '2026-12-01 00:00:00+00'
)
GROUP BY account_id,snapshot_at
HAVING COUNT(*)>1;

-- Negative MRR rate indicates incompatible credit/adjustment.
SELECT account_id,snapshot_at,mrr_m
FROM billing.account_mrr_snapshots
WHERE mrr_m<0;

-- History duplicate: may duplicate rows on join.
SELECT account_id,COUNT(*) AS n
FROM billing.account_paid_history
GROUP BY account_id
HAVING COUNT(*)>1;
~~~

Bảng history cần ghi **điều kiện lịch sử có đủ coverage**; một boolean FALSE không thể tự tin nếu missing historical periods bị coi là chưa paid.

### 17.4. Một mẫu số tốt không thay thế lineage tốt

Ngay cả khi bridge cân chính xác **Opening + movements = Closing**, số có thể vẫn sai nếu:

- Snapshot đã nhân đôi subscriptions trong parent/child accounts.
- Cùng dòng paid invoice bị ghi hai lần.
- MRR dùng gross price bên opening và net price bên closing.
- Annual plan chia 12 ở closing nhưng chia 1 ở opening.
- Source version/movement reason không nhất quán.
- Dunning/paused accounts bị coi trạng thái khác giữa hai kỳ.
- FX conversion thay đổi mà không có bucket FX.

**Reconciliation số học là điều kiện cần, không phải bằng chứng source data chính xác.**

## 18. Base R: dựng dữ liệu và tính toàn bộ bridge

Các khối R này độc lập với Python và không cần file. Dùng **base R**, không cần package bổ sung.

### 18.1. Tạo 12 accounts và categories

~~~r
accounts <- data.frame(
  account_id=sprintf("A%02d",1:12),
  opening_mrr_m=c(
    100,200,300,100,400,250,150,0,0,0,0,500
  ),
  closing_mrr_m=c(
    150,160,0,100,500,200,0,120,80,90,0,500
  ),
  ever_paid_before_start=c(
    TRUE,TRUE,TRUE,TRUE,TRUE,TRUE,TRUE,
    FALSE,FALSE,TRUE,TRUE,TRUE
  ),
  stringsAsFactors=FALSE
)

classify_movement <- function(o,c,prior) {
  if (o<0 || c<0) return("invalid")
  if (o==0 && c>0 && !prior) return("new")
  if (o==0 && c>0 && prior) return("reactivation")
  if (o>0 && c>o) return("expansion")
  if (o>0 && c>0 && c<o) return("contraction")
  if (o>0 && c==0) return("churn")
  if (o>0 && c==o) return("stable_active")
  if (o==0 && c==0) return("dormant")
  "invalid"
}

accounts$category <- mapply(
  classify_movement,
  accounts$opening_mrr_m,
  accounts$closing_mrr_m,
  accounts$ever_paid_before_start,
  USE.NAMES=FALSE
)
accounts$delta_mrr_m <- (
  accounts$closing_mrr_m-accounts$opening_mrr_m
)

stopifnot(
  nrow(accounts)==12,
  !anyDuplicated(accounts$account_id),
  !any(accounts$category=="invalid"),
  isTRUE(all.equal(sum(accounts$opening_mrr_m),2000)),
  isTRUE(all.equal(sum(accounts$closing_mrr_m),1900))
)

print(accounts)
print(table(accounts$category))
~~~

### 18.2. R đối soát năm MRR buckets

~~~r
signed_sum <- function(bucket) {
  sum(accounts$delta_mrr_m[accounts$category==bucket])
}

opening_m <- sum(accounts$opening_mrr_m)
closing_m <- sum(accounts$closing_mrr_m)

new_m <- signed_sum("new")
exp_m <- signed_sum("expansion")
con_m <- -signed_sum("contraction")
churn_m <- -signed_sum("churn")
react_m <- signed_sum("reactivation")

computed_close <- (
  opening_m+new_m+exp_m-con_m-churn_m+react_m
)
net_change <- computed_close-opening_m

stopifnot(
  isTRUE(all.equal(new_m,200)),
  isTRUE(all.equal(exp_m,150)),
  isTRUE(all.equal(con_m,90)),
  isTRUE(all.equal(churn_m,450)),
  isTRUE(all.equal(react_m,90)),
  isTRUE(all.equal(computed_close,closing_m)),
  isTRUE(all.equal(net_change,-100))
)

print(data.frame(
  metric=c(
    "Opening","New","Expansion","Contraction",
    "Churn","Reactivation","Closing","Net change"
  ),
  million_vnd_per_month=c(
    opening_m,new_m,exp_m,-con_m,
    -churn_m,react_m,closing_m,net_change
  )
))
~~~

### 18.3. R NRR/GRR/logo retention/ARR

~~~r
nrr <- (opening_m+exp_m-con_m-churn_m)/opening_m
grr <- (opening_m-con_m-churn_m)/opening_m

opening_active <- accounts$opening_mrr_m>0
closing_active <- accounts$closing_mrr_m>0

opening_logos <- sum(opening_active)
closing_logos <- sum(closing_active)
retained_opening_logos <- sum(
  opening_active & closing_active
)
logo_retention <- retained_opening_logos/opening_logos

mrr_growth <- (closing_m-opening_m)/opening_m
annualized_runrate_m <- 12*closing_m

stopifnot(
  isTRUE(all.equal(nrr,.805)),
  isTRUE(all.equal(grr,.73)),
  isTRUE(all.equal(logo_retention,.75)),
  opening_logos==8L,
  closing_logos==9L,
  isTRUE(all.equal(mrr_growth,-.05)),
  isTRUE(all.equal(annualized_runrate_m,22800))
)

print(data.frame(
  NRR=nrr,
  GRR=grr,
  LogoRetention=logo_retention,
  MrrGrowth=mrr_growth,
  ARRrunrate_m_vnd_per_year=annualized_runrate_m
))
~~~

Python/SQL/R cùng dữ liệu và quy tắc phải khớp: opening **2000**, closing **1900**, movements **+200/+150/−90/−450/+90**, NRR **80,5%**, GRR **73%**, logo retention **75%**.

## 19. Dashboard: không che mất churn đằng sau net growth

Một dashboard thuê bao đáng tin nên hiển thị **hai lớp song song**:

1. **MRR stock** — opening/closing và composition.
2. **MRR flows** — New, Expansion, Contraction, Churn, Reactivation, kèm count và money.

### 19.1. Scorecard đề xuất

| Nhóm | Chỉ tiêu | Giá trị mô phỏng | Ý nghĩa |
| --- | --- | ---: | --- |
| **Level** | Opening MRR | **2.000 m VND/tháng** | Mức MRR t0 |
| **Level** | Closing MRR | **1.900 m VND/tháng** | Mức MRR t1 |
| **Flow** | New MRR | **+200** | Khách first paid trong kỳ |
| **Flow** | Expansion MRR | **+150** | Opening paid cohort tăng mức recurring |
| **Flow** | Contraction MRR | **−90** | Opening paid cohort giảm, vẫn active |
| **Flow** | Churn MRR | **−450** | Opening paid cohort về 0 |
| **Flow** | Reactivation MRR | **+90** | Khách paid trước đây quay lại |
| **Reconcile** | Net New MRR | **−100** | Tổng movement signed |
| **Rate** | MRR growth | **−5%** | Closing vs opening |
| **Retention** | NRR | **80,5%** | MRR opening cohort sau tăng/giảm |
| **Retention** | GRR | **73%** | Opening cohort, bỏ expansion |
| **Retention** | Logo retention | **75%** | 6/8 opening logos còn active |

Tất cả **flow amounts** dùng đơn vị triệu VND/tháng. Không đổi thành phần trăm khi chưa ghi rõ denominator.

### 19.2. Trực quan hóa waterfall bridge

Để tránh mơ hồ về dấu, trong chart có thể hiển thị các thay đổi **signed**:

~~~python
import numpy as np
import matplotlib.pyplot as plt

names = [
    "New","Expansion","Contraction",
    "Churn","Reactivation"
]
changes = np.array([200.,150.,-90.,-450.,90.])

start_level = 2000.
levels = np.concatenate((
    [start_level],
    start_level+np.cumsum(changes)
))

fig,ax=plt.subplots(figsize=(10,5))

# Floating bars that connect each previous/new MRR level.
bottoms = np.minimum(levels[:-1],levels[1:])
heights = np.abs(changes)
bars = ax.bar(names,heights,bottom=bottoms)

for bar,delta in zip(bars,changes):
    ax.annotate(
        f"{delta:+.0f}",
        (bar.get_x()+bar.get_width()/2,
         bar.get_y()+bar.get_height()),
        ha="center",va="bottom"
    )

ax.axhline(start_level,linewidth=1,linestyle="--")
ax.axhline(levels[-1],linewidth=1,linestyle=":")

ax.set(
    title="MRR bridge tháng 11/2026 — dữ liệu giả lập",
    ylabel="Triệu VND / tháng"
)
fig.tight_layout()
plt.show()

assert np.isclose(levels[-1],1900)
~~~

Biểu đồ là **movement bridge**, không phải dòng tiền theo thứ tự thời gian. Nếu muốn chart theo ngày, dùng event effective timestamps (và luôn đối soát daily MRR đến closing snapshot).

### 19.3. Khi phân tích theo segment

Nếu chia theo acquisition channel, plan tier, customer size hoặc country:

- Chốt segment **tại t0** khi phân tích NRR/GRR của opening cohort.
- Kiểm tra mẫu số opening MRR của từng segment.
- Ghi số lượng logos và MRR, không chỉ phần trăm.
- Không chọn segment dựa trên **future churn** rồi bảo segment có NRR thấp; đó là **outcome leakage**.
- Không làm biến mất các account chuyển segment giữa tháng bằng cách bỏ họ khỏi cả hai nhóm.

Một cách đo tốt là **cố định thuộc tính segment ở đầu kỳ** cho cohort retention, và có báo cáo **current segment mix** riêng nếu muốn hiểu cấu trúc closing MRR.

### 19.4. Giá trị lớn dễ che dấu rủi ro tập trung

A03 mất **300** trên tổng Churn MRR **450**:

\[
300/450=\boxed{66{,}67\%}.
\]

Một trong hai churn logos chiếm **hai phần ba churned revenue**. Dashboard nên có:

- Contribution vào churn MRR theo account/plan.
- Concentration share của nhóm account giá trị lớn.
- Churn reason coverage và overdue/grace flags.
- Mức upsell concentration, không chỉ tổng Expansion.
- Privacy-safe aggregation khi số account trong segment quá nhỏ.

Đây là dữ liệu minh họa **12 accounts**, không được đưa account-level detail khách thật lên dashboard công khai.

## 20. Chất lượng, maturity và điều kiện so sánh qua kỳ

### 20.1. Không so MRR mở/đóng nếu population khác nhau

Nếu tháng trước chỉ chứa recurring plans A/B nhưng tháng này thêm product C, closing MRR có thể tăng vì **scope mở rộng**, không phải khách thực sự tăng mức sử dụng. Cần:

- Metric scope/version cố định hoặc có **migration adjustment**.
- Account identity và contract ownership nhất quán.
- Backfill lịch sử khi thay đổi product hierarchy, báo rõ có restatement.
- Một nguồn chuẩn cho discounts/credits.

### 20.2. Chọn kỳ đo có đủ dữ liệu

Trước khi khóa MRR November:

- Snapshot tại **01/12** đã phản ánh tất cả changes effective trước mốc đó chưa?
- Hệ thống có retry/late-arriving cancellation events không?
- Billing failed statuses có policy ổn định không?
- Một số contracts được signed backdated sau extraction không?
- Có khoản adjustment cross-period phải tách khỏi business movement không?

Nếu source chưa đủ, công bố **preliminary** và phiên bản chốt sau, không gán số chưa đến thành zero hoặc tự bù “unknown churn”.

### 20.3. Khi so NRR giữa cohorts

NRR một tháng cho opening MRR 2.000 và NRR tháng 12 không thể kết luận hướng dài hạn nếu:

- Accounts đang ở vòng đời subscription khác nhau.
- Contract renewals dồn vào tháng khác.
- Seasonality cao, pricing/FX khác.
- Một tháng có vài khách giá trị lớn.
- Cohort entry và billing policy thay đổi.

Có thể báo **monthly NRR/GRR trends** và **trailing 12-month retention**, nhưng cần công bố horizon (one-month vs 12-month), starting cohort, amount basis và cách xử lý reactivation trong thời gian theo dõi.

### 20.4. Churn reactivation window khác trial conversion window

Ví dụ first paid được hiểu là đã có **positive MRR trước đó**. Một trial 6 tháng trước nhưng chưa từng trả tiền, vào paid tháng này vẫn là **New MRR**, không phải Reactivation chỉ vì account cũ.

Nếu sản phẩm định nghĩa “win-back” là account **không active 30 ngày** rồi quay lại, có thể bao gồm cả non-paying users; đây là **engagement reactivation**, không nhất thiết cùng khái niệm **paid MRR reactivation**. Không trộn marketing reactivation với recurring MRR reactivation.

## 21. Chuyển phân tích thành hành động kinh doanh có căn cứ

Trong bộ số:

- Churn mất **450**, lớn hơn New **200** và Expansion **150** từng nhóm.
- A03 và A07 chỉ chiếm **2 churn logos**, nhưng mất tổng 450 MRR.
- NRR chỉ **80,5%**, trong khi closing active logos tăng từ **8 lên 9**.
- Reactivation bù **90**, nhưng không thể biết chi retention/CRM nào gây ra reactivation.

**Cách đọc đúng:** nguồn biến động âm lớn nhất là **full churn**, sau đó là contraction. Đây là tín hiệu nên **ưu tiên chẩn đoán churn**, không phải bằng chứng một phương án can thiệp đã được chứng minh hiệu quả.

### 21.1. Những câu hỏi cần kiểm tra

- Hai churned accounts thuộc nhóm khách nào trước kỳ? Sắp hết hợp đồng? Billing failed hay cancel tự nguyện?
- Mất 300 ở A03 là một sự kiện đơn lẻ hay lặp lại nhiều tháng ở nhóm lớn?
- Hai contraction có do downgrade giá trị thấp hoặc discount mới? Khả năng upsell lại?
- A08/A09 New có chi phí acquisition bao nhiêu, có payment thật hay fraud?
- A10 Reactivation là kết quả chương trình win-back, khách quay lại tự nhiên hay lỗi billing/retry?
- Những chương trình tăng MRR có đang dùng subsidy lớn hơn incremental contribution không?
- Nếu mở rộng acquisition, marginal CAC/CPC có tăng do saturation không?

### 21.2. Không gọi attributed reactivation là incremental reactivation

Giả sử một chiến dịch CRM gửi email cho A10 trước 22/11. Việc A10 quay lại **không chứng minh email gây reactivation**. Khách có thể tự quay lại, được sale liên hệ ngoài campaign hoặc nằm trong retry billing.

Nếu cần đo **tác động**, có thể randomize đủ điều kiện theo **account** giữa outreach và holdout. Cần:

- Primary outcome: incremental recurring MRR/account ở horizon định trước, hoặc **incremental contribution** sau incentives.
- Guardrails: complaints, opt-outs, refunds, payment failures, churn sau khuyến mãi.
- Đơn vị ngẫu nhiên account/customer để tránh spillover nhiều subscriptions cùng account.
- Follow-up đủ dài, không chỉ xem MRR ngay ngày tái kích hoạt.
- Confidence intervals/SE theo randomization unit, không coi từng invoice là account độc lập.

### 21.3. Revenue retention không bằng profitability

NRR có thể tăng nhờ discount sâu, free credits hoặc retention offers tạo **gross MRR/commitment** mà không tăng contribution ròng. Cần thêm:

\[
Contribution\approx
RecognizedNetSubscriptionRevenue
-
ServiceCosts
-
Incentives
-
Acquisition/RetentionCosts,
\]

theo một **financial measurement contract** riêng.

MRR bridge không đủ để suy **unit economics** hoặc **lifetime value**. Kết hợp các báo cáo chỉ sau khi đã chốt timing, cost scopes và không double count.

### 21.4. Kiến nghị vận hành hợp lý

Ví dụ đề xuất ở mức **giả thuyết cần kiểm chứng**:

> “Trước khi tăng thêm ngân sách paid acquisition, đối soát nguyên nhân mất 450 triệu VND/tháng Churn MRR và đánh giá khả năng giảm churn ở nhóm có recurring revenue lớn. Chạy phân tích nguyên nhân theo contract status, dunning và feature usage đã có trước churn. Nếu đủ điều kiện, thử nghiệm biện pháp hỗ trợ/renewal có đối chứng và đo incremental net contribution, không chỉ logo return. Đồng thời giữ báo cáo Net/GRR NRR tách biệt với new và reactivation.”

Đây là đề xuất **thiết kế phân tích và thử nghiệm**, không phải lời khẳng định sẽ thu hồi được 450 triệu hoặc chương trình retention chắc chắn có lợi.

## 22. Checklist QA và các lỗi thường gặp

| Lỗi/điều kiện | Hậu quả | Cách kiểm tra |
| --- | --- | --- |
| **Một account nhiều subscriptions** | MRR bị nhân khi join | Aggregate subscription→account trước |
| **Subscription có nhiều status versions** | Duplicate active revenue | Effective SCD/version tại snapshot |
| **Opening/closing population khác** | New/Churn giả | Shared account universe, missing flag |
| **Ever-paid history thiếu** | Reactivation nhầm New | Historical paid ledger, unknown bucket |
| **Trial được coi là paid** | Reactivation ảo | First positive paid MRR |
| **Subscription migration** | Customer churn giả | Account-level total trước phân loại |
| **Annual plan chưa normalize** | MRR phình 12 lần | Annual rate ÷12 |
| **Một lần setup fee vào MRR** | MRR sai recurring nature | One-time fee tách |
| **Credits/discounts không nhất quán** | False expansion | Net recurring pricing policy |
| **Refund posted chậm** | Snapshot restatement | Finance/late-arrival cutoff |
| **Failed payment được coi churn ngay** | Churn giả hoặc stale active | Dunning/grace policy |
| **Pause policy đổi** | Trend đứt gãy | Versioned active-state definition |
| **FX biến động** | MRR tăng/giảm không từ khách | Constant currency & FX bucket |
| **Gross event cộng với net bucket** | Double count movement | Chọn một accounting lens |
| **Movement sign đảo** | Closing không reconcile | Positive magnitudes cho losses |
| **Contraction 200→0** | Understates churn | Full loss thuộc Churn theo account |
| **New plan ở existing paid customer** | Inflates New MRR | Expansion ở customer/account grain |
| **Logo churn và revenue churn trộn** | KPI hiểu sai | Count vs MRR denominator |
| **Reactivation cộng vào NRR sai scope** | NRR cao giả | Opening-active cohort |
| **GRR tính luôn Expansion** | GRR cao hơn hợp lý | GRR exclude upsells |
| **NRR/GRR chia 0** | Inf/NaN không được báo | NULLIF/NA và mẫu số |
| **Closing MRR coi là revenue tháng** | Sai recognized revenue | Billing/accounting ledger |
| **ARR=12×MRR gọi revenue chắc chắn** | Overstates future | Run-rate label/assumptions |
| **Khách churn do nhiều lý do** | Sai causal claim | Chi tiết churn reasons/experiment |
| **Account identity merge/split** | Logo và MRR duplicate | Canonical identity mapping |
| **Unknown segment bị loại** | Mất revenue khỏi mẫu | Coverage report |
| **Bài toán quá ít accounts** | Tỷ lệ thiếu precision | Counts/denominator & uncertainty |
| **Period incomplete** | Late churn/new changes | Event watermark và version |
| **Chi phí campaign không có trong MRR** | Nhầm ARR/CLV/ROI | Separate contribution model |

### 22.1. Python QA cuối chương

~~~python
assert accounts["account_id"].is_unique
assert len(accounts)==12
assert events["movement_event_id"].is_unique

assert np.isclose(opening_m,2000)
assert np.isclose(closing_m,1900)
assert np.isclose(new_m,200)
assert np.isclose(exp_m,150)
assert np.isclose(contraction_m,90)
assert np.isclose(churn_m,450)
assert np.isclose(react_m,90)

assert np.isclose(
    opening_m+new_m+exp_m
    -contraction_m-churn_m+react_m,
    closing_m,
)

assert np.isclose(nrr,.805)
assert np.isclose(grr,.73)
assert np.isclose(logo_retention,.75)
assert np.isclose(logo_churn,.25)
assert np.isclose(net_new_mrr,-100)
assert np.isclose(arr_runrate_close_m_vnd_per_year,22800)

assert events["effective_at"].between(
    start_at,end_at,inclusive="left"
).all()
assert np.isclose(
    events["delta_mrr_m"].sum(),
    closing_m-opening_m
)

print("SUBSCRIPTION_MRR_BRIDGE_QA=PASS")
~~~

Đây là **QA kỹ thuật số học** cho bộ dữ liệu mô phỏng, không thay thế kiểm toán kế toán, đối soát ledger thực hoặc QA học thuật chuyên sâu ở bước sau.

## 23. Bài tập thực hành

**Bài 1–18, 21–22 và 24** dùng **12 accounts A01–A12** ở mục 5–12. **Bài 19–20** dùng tình huống độc lập B01/B02 ở mục 14. **Bài 23** là tình huống quyết định, không thêm dữ liệu vào bảng chính.

### Bài 1 — MRR khác doanh thu

Một khách trả trước 1.200 triệu VND cho 12 tháng dịch vụ định kỳ, không có khoản một lần. MRR hàng tháng là bao nhiêu? Có được gọi 1.200 là New MRR tháng trả tiền không?

### Bài 2 — Grain và thời gian

Nêu grain chính, hai snapshot, movement period, extraction cutoff, và đơn vị MRR trong bộ dữ liệu. Vì sao dùng account-level thay vì subscription-level khi đo logo churn?

### Bài 3 — New vs Reactivation

A08 opening 0, closing120, chưa từng paid; A10 opening0, closing90, từng paid trước November. Hãy phân loại và chỉ ra dữ liệu cần để không nhầm hai accounts.

### Bài 4 — Expansion

Tính Expansion MRR của A01 và A05, tổng và sign trong bridge.

### Bài 5 — Contraction

Tính Contraction MRR của A02 và A06, tổng magnitude và sign trong bridge. Vì sao A03 300→0 không thuộc contraction?

### Bài 6 — Churn

Tính churn MRR từ A03 và A07; tính revenue churn rate so opening.

### Bài 7 — Reactivation và dormant

Tính Reactivation MRR, phân biệt A10 với A11, và giải thích vì sao A11 không tạo churn mới trong November.

### Bài 8 — Đối soát MRR bridge

Tính Closing MRR từ Opening 2.000, New, Expansion, Contraction, Churn, Reactivation. Đối soát net new MRR.

### Bài 9 — Gross positives và negatives

Tính tổng positive MRR và negative MRR từ năm buckets, sau đó tính net change.

### Bài 10 — MRR growth và logos

Tính % MRR growth, số active logos đầu và cuối kỳ. Vì sao logos tăng nhưng MRR giảm?

### Bài 11 — NRR

Tính NRR từ opening cohort. Vì sao không đưa New/Reactivation vào numerator?

### Bài 12 — GRR

Tính GRR; giải thích vì sao GRR thấp hơn NRR trong bộ số.

### Bài 13 — Logo retention

Tính logo retention và logo churn từ các accounts active đầu kỳ. So với revenue churn rate.

### Bài 14 — ARR run-rate

Tính Closing ARR run-rate và mức thay đổi run-rate so opening. Có thể gọi đó là recognized annual revenue không?

### Bài 15 — Churn concentration

A03 mất 300, A07 mất 150 MRR. Tỷ trọng A03 trong Churn MRR là bao nhiêu? Nêu một rủi ro khi dashboard chỉ nhìn số churn logos.

### Bài 16 — Midmonth change vs recognized revenue

A01 có MRR 100 từ 01–15/11 và 150 từ 16–30/11. Theo giả định daily accrual đều trong tháng 30 ngày, tính revenue tháng 11 của A01 và so với Closing MRR.

### Bài 17 — SQL/Python end-to-end

Chạy mã Python mục 10–13 và query PostgreSQL VALUES mục 17. Đối soát đủ bảy categories, 12 accounts, opening 2000, closing1900 và năm movement amounts.

### Bài 18 — Base R end-to-end

Chạy các khối base R mục 18. Các KPI NRR, GRR, logo retention và net change phải bằng bao nhiêu?

### Bài 19 — Gross events vs net snapshots: B01 (độc lập)

B01 opening100, D10 nâng 100→180, D20 giảm 180→150, closing150. Tính net Expansion snapshot và gross event Expansion/Contraction. Vì sao hai hệ không có cùng buckets?

### Bài 20 — Churn rồi quay lại B02 (độc lập)

B02 opening200, D5 về 0, D25 quay lại160. Theo snapshot net account, bucket là gì? Gross event mô tả những gì? Có được cộng cả hai cùng một bridge không?

### Bài 21 — Dunning, grace và hóa đơn bị lỗi

Một invoice thất bại ngày 28/11 nhưng account vẫn ở grace đến 05/12. Nêu hai dữ liệu/điều kiện cần trước khi quyết định tại 01/12 đã churn hay chưa.

### Bài 22 — Multi-subscription customer

Account có P1 100→0 và P2 200→200. Phân loại tại account grain và subscription grain. Vì sao không nói customer churn?

### Bài 23 — Khuyến nghị (tình huống quyết định)

Một PM thấy Churn MRR 450, NRR 80,5%, liền yêu cầu chuyển toàn bộ ngân sách new acquisition sang email win-back. Viết ít nhất sáu điều cần kiểm tra, trong đó có **incrementality**, cost/contribution, dữ liệu billing và timing.

### Bài 24 — Bản ghi nhớ lãnh đạo

Viết 7–9 câu trình bày MRR bridge, NRR/GRR, logo retention, rủi ro tập trung churn, giới hạn của ARR và cách kiểm chứng trước quyết định ngân sách.

### Gợi ý tự đối chiếu

1. **Bài 1:** Annual recurring 1.200/12 = **100 triệu VND/tháng**, không phải 1.200 New MRR. Cash, billed, recognized và MRR là các metric khác.
2. **Bài 2:** Grain **account×snapshot**; t0 **01/11/2026 00:00 UTC**, t1 **01/12/2026 00:00 UTC**; events trong **[01/11,01/12)**; extraction **08/12**; triệu VND/tháng. Account total quyết định customer-level logo churn, không subscription cancel riêng.
3. **Bài 3:** A08 **New +120**; A10 **Reactivation +90**. Cần first-ever paid recurring history trước t0, không chỉ account created_at.
4. **Bài 4:** A01 **+50**, A05 **+100**, tổng Expansion **+150**.
5. **Bài 5:** A02 **−40**, A06 **−50**, tổng Contraction magnitude **90**, bridge **−90**. A03 full 0 nên thuộc Churn.
6. **Bài 6:** A03 **300**, A07 **150**, Churn magnitude **450**; revenue churn rate **450/2000=22,5%**.
7. **Bài 7:** Reactivation **90** từ A10; A11 opening=closing=0 và dormant, không có active recurring ở đầu kỳ để “churn thêm” trong kỳ.
8. **Bài 8:** \(2000+200+150-90-450+90=\mathbf{1900}\); net change **−100 triệu VND/tháng**.
9. **Bài 9:** Positive \(200+150+90=\mathbf{440}\), negative \(90+450=\mathbf{540}\); net **−100**.
10. **Bài 10:** MRR growth \((1900-2000)/2000=\mathbf{-5\%}\); active opening **8**, closing **9** vì churn 2, New 2, Reactivation 1. Khách lớn churn làm giảm MRR.
11. **Bài 11:** NRR \((2000+150-90-450)/2000=1610/2000=\mathbf{80,5\%}\). New/reactivation không thuộc opening paid cohort.
12. **Bài 12:** GRR \((2000-90-450)/2000=1460/2000=\mathbf{73\%}\); thấp hơn NRR đúng **7,5 pp** do Expansion 150/2000.
13. **Bài 13:** Logo retention **6/8=75%**, logo churn **2/8=25%**; revenue churn **22,5%** là tỷ lệ tiền.
14. **Bài 14:** Closing run-rate ARR \(12×1900=\mathbf{22800}\) triệu VND/năm; opening **24000**, delta **−1200 triệu/năm**. Không phải realized/recognized revenue năm.
15. **Bài 15:** A03 chiếm \(300/450=\mathbf{66,67\%}\) churned MRR; số logos bằng nhau nhưng doanh thu bị mất tập trung.
16. **Bài 16:** \(100×15/30+150×15/30=\mathbf{125}\) triệu VND doanh thu tháng theo giả định, khác closing MRR **150 triệu/tháng**.
17. **Bài 17:** 12 accounts; categories New2/Expansion2/Contraction2/Churn2/Reactivation1/Stable2/Dormant1. Opening **2000**, closing **1900**, new **200**, expansion **150**, contraction **90**, churn **450**, reactivation **90**.
18. **Bài 18:** NRR **0,805**, GRR **0,73**, logo retention **0,75**, net new **−100 triệu VND/tháng**, ARR run-rate **22800 triệu VND/năm**.
19. **Bài 19:** Net snapshot Expansion **+50**, event gross Expansion **+80**, Contraction **−30**; cùng closing150 nhưng bucket net/gross khác do hai events.
20. **Bài 20:** Snapshot net **Contraction 40** (200→160), gross events **Churn 200** và **return-to-paid 160**. Không cộng cả hai hệ.
21. **Bài 21:** Kiểm tra cancellation effective, grace/dunning policy, retry/payment recovered, snapshot/event-time và ledger source; failed invoice không mặc định customer churn tại 01/12.
22. **Bài 22:** Account total **300→200 = Contraction 100**; subscription P1 **Churn 100**, P2 Stable. Customer vẫn MRR200 >0.
23. **Bài 23:** Cần xác thực Churn MRR có billing source đầy đủ, dunning/grace/FX/discount policy, phân tích churn reasons và account concentration, ước tính cost/incentives, expected contribution, incremental reactivation qua holdout, opportunity cost bỏ acquisition, saturation/marginal CAC, privacy/opt-outs, đủ follow-up và guardrails. Không đổi toàn bộ ngân sách chỉ từ mô tả.
24. **Bài 24:** Ví dụ: “MRR đầu kỳ November là **2.000 triệu VND/tháng**, cuối kỳ **1.900**, tức giảm **5%**. Bridge cho thấy **New +200**, **Expansion +150**, **Contraction −90**, **Churn −450** và **Reactivation +90** triệu VND/tháng, tổng thay đổi **−100**. Với opening-paid cohort, NRR là **80,5%**, GRR **73%**, còn logo retention **75%**. Dù active accounts tăng từ 8 lên 9, churn của hai account làm mất tới 450 triệu, trong đó riêng A03 chiếm **66,67%** churned revenue. ARR 22.800 triệu/năm chỉ là annualized closing MRR run-rate, không phải doanh thu năm đã ghi nhận. Phân tích này mô tả biến động net giữa hai snapshots, không chứng minh email hoặc chương trình nào tạo ra reactivation. Nên xác minh billing history, cancellations, discounts và cutoffs, rồi thử retention support có đối chứng và đo incremental contribution trước khi tái phân bổ ngân sách.”

## 24. Kết luận

**Tách MRR mới, mở rộng, thu hẹp, rời bỏ và tái kích hoạt phải bắt đầu từ grain, lịch sử paid và hai snapshot nhất quán.** Trong ví dụ DATA_ANALYTICS, **12 accounts** tạo **Opening MRR 2.000** và **Closing MRR 1.900 triệu VND/tháng**. Phân rã theo account net mở→đóng cho **New +200, Expansion +150, Contraction −90, Churn −450, Reactivation +90**, cộng thành **Net New MRR −100**. Churn là thành phần âm lớn nhất; logo count tăng không ngăn tổng MRR giảm.

**NRR 80,5%** và **GRR 73%** đo tiền của opening paid cohort; **logo retention 75%** đo số account còn trả phí. Không đưa New hoặc Reactivation từ opening-inactive vào NRR, không đưa Expansion vào GRR, không coi MRR là recognized revenue hay cash. Khi một account thay đổi nhiều lần trong kỳ, phân biệt **exclusive net snapshot bridge** với **gross event movement ledger** và không cộng hai hệ.

Một phân tích vững cần **đối soát từ subscription/account ledger, khóa historical-paid identity, versioned effective snapshots, chuẩn hóa annual contracts/discounts/currency, xem dunning và grace policies, kiểm tra timing, maturity và chi phí kinh tế của can thiệp**. Chỉ sau đó mới dùng các phát hiện để đề xuất thử nghiệm retention/acquisition có đối chứng và **khuyến nghị kinh doanh có căn cứ**.
