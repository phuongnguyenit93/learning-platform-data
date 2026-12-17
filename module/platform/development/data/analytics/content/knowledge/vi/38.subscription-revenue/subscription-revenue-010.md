# Giải thích tăng trưởng MRR khi số khách giảm nhưng doanh thu mở rộng tăng

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **monthly recurring revenue (MRR)**, **số tài khoản trả phí**, **doanh thu ghi nhận**, **tiền đã thu**, **booking**, **ARR** và **average revenue per account (ARPA)**.
2. Lập một **MRR bridge** từ đầu kỳ sang cuối kỳ bằng các chuyển động **new, reactivation, expansion, contraction, churn** mà không đếm trùng.
3. Giải thích tại sao **customer/logo count giảm** nhưng **MRR tăng**, tính đúng cả **logo churn, net logo growth, gross revenue retention (GRR), net revenue retention (NRR/NDR)** và MRR growth.
4. Đánh giá khi nào doanh thu mở rộng (expansion MRR) **bù được churn và downgrade**, khi nào tăng MRR phải nhờ khách mới, và tại sao **NRR > 100% không đồng nghĩa số khách tăng**.
5. Tách **tăng doanh thu trên mỗi tài khoản** khỏi thay đổi **cơ cấu khách còn lại (survivorship/mix)**, đồng thời kiểm tra độ tập trung của expansion vào một số khách lớn.
6. Tạo bộ số liệu tự chứa, chạy phân tích **Python/pandas hoặc base R**, đối soát từng account, từng chuyển động MRR, tỷ lệ retention và các tình huống nhạy cảm.
7. Thiết kế **subscription data contract**, lịch chụp snapshot, phân loại new/reactivated, xử lý hủy–gia hạn–nâng cấp giữa kỳ, annual billing, refunds, FX, trial, credit và nhiều subscriptions trên một account.
8. Trình bày kết luận cho Finance, Growth và Product với **metric contract, caveats, kiểm tra chất lượng dữ liệu và khuyến nghị có điều kiện**, không xem MRR growth là bằng chứng chắc chắn về profitability hay causal impact của chương trình upsell.

Đây là một bài thuộc chương **Doanh thu thuê bao**, trong module **DATA_ANALYTICS** — phạm vi dịch vụ chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng **Python hoặc R** để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, nhằm đưa ra khuyến nghị có căn cứ.

> **Câu hỏi kinh doanh:** “Tháng vừa rồi số khách đang trả phí giảm. Vì sao MRR vẫn tăng? Tăng trưởng đó đến từ khách mới, khách trở lại hay khách hiện hữu nâng cấp; có bù được churn không, và tăng trưởng có bền vững không?”

**Thông điệp chính:** MRR là **tổng giá trị định kỳ chuẩn hóa về một tháng**, còn logo count là **số tài khoản đang trả phí**. Tăng trưởng MRR là kết quả đồng thời của **số lượng khách, giá trị hợp đồng từng khách và chuyển động giữa các trạng thái**. Một thước đo tăng trong khi thước đo kia giảm **không mâu thuẫn số học**.

> **Phạm vi ví dụ:** Toàn bộ tài khoản, hợp đồng và số tiền dưới đây là **dữ liệu giả định phục vụ học tập**, không phải số liệu thật của công ty hay khách hàng. Không có tình huống thực hành riêng do người giao việc cung cấp. Những tình huống bổ sung ghi rõ là **độc lập**, không cộng vào bộ dữ liệu chính.

## 1. MRR và số khách đang trả phí đo hai đại lượng khác nhau

### 1.1. Monthly recurring revenue là gì?

Trong mô hình thuê bao có recurring commitment, một định nghĩa quản trị thường dùng:

\[
\mathrm{MRR}(t)=
\sum_{i\in\mathrm{ActivePayingAccounts}(t)}
\mathrm{NormalizedMonthlyRecurringAmount}_i(t).
\]

Ví dụ hợp đồng phí định kỳ **120 triệu VND/năm** thường được chuẩn hóa thành:

\[
\mathrm{ContractMRR}=120/12=10\text{ triệu VND/tháng},
\]

không phải **120 triệu MRR** trong tháng khách thanh toán. Nếu tính **ARR** theo run-rate:

\[
\mathrm{ARR}_{\mathrm{runrate}}=12\times\mathrm{MRR}
\]

với điều kiện metric contract cho phép annualize cùng loại recurring revenue. ARR run-rate **không chắc bằng doanh thu sẽ ghi nhận trong 12 tháng tới** vì còn churn, expansion, refunds, thay đổi giá, FX và thời điểm hợp đồng.

**MRR không phải:**

- Tiền nhận trong tháng (**cash collections**).
- Doanh thu đã ghi nhận theo kế toán (**recognized revenue**).
- Tổng hợp hóa đơn xuất trong tháng (**billings**).
- Giá trị hợp đồng toàn thời hạn (**TCV**).
- Tổng doanh thu gồm phí triển khai một lần, quảng cáo hoặc dịch vụ phi định kỳ.

Tùy doanh nghiệp, consumption-based recurring commitments, variable usage, credits, discounts và thuế cần chính sách riêng. **Không mặc định doanh thu giao dịch nào cũng là MRR.**

### 1.2. “Khách” cần được xác định bằng grain

Trong bài, **một logo = một account_id đang có ít nhất một recurring subscription trả phí hợp lệ tại snapshot**. Một account có ba subscriptions vẫn là **một logo**, nhưng MRR của account là **tổng recurring MRR hợp lệ của ba subscriptions**.

| Đơn vị | Câu hỏi | Vì sao cần phân biệt |
| --- | --- | --- |
| **Account/logo** | Có bao nhiêu khách trả phí? | Một account có thể có nhiều users/subscriptions |
| **User/seat** | Có bao nhiêu người dùng được cấp quyền? | Seat expansion có thể tăng MRR mà logo count không tăng |
| **Subscription** | Có bao nhiêu hợp đồng/gói đang active? | Một logo có thể nâng cấp hoặc thêm gói |
| **Invoice** | Đã xuất bao nhiêu hóa đơn? | Chu kỳ bill hàng tháng/năm khác MRR |
| **Customer-month snapshot** | Một account đóng góp MRR bao nhiêu tại cuối kỳ? | Là grain phù hợp để làm customer-level MRR bridge |

**Ví dụ:** Account X có 1 subscription 8 triệu/tháng, thêm 1 addon 4 triệu/tháng. Logo count không đổi (=1), nhưng MRR account tăng **+4 triệu/tháng**.

### 1.3. MRR và logo count có thể đi ngược chiều

Cho \(N_t\) là số account trả phí và \(\overline{R}_t\) là MRR bình quân/account tại thời điểm \(t\):

\[
\mathrm{MRR}_t=N_t\times\overline R_t.
\]

Do đó:

\[
\frac{\mathrm{MRR}_{end}}{\mathrm{MRR}_{start}}
=
\frac{N_{end}}{N_{start}}
\times
\frac{\overline R_{end}}{\overline R_{start}}.
\]

Khi \(N\) giảm, MRR vẫn tăng nếu **MRR bình quân/account tăng đủ mạnh**. Điều đó có thể do **upsell, cross-sell, price increases, seat growth**, hoặc **cơ cấu khách thay đổi** vì các khách nhỏ rời đi. Cần bridge để tách những cơ chế đó.

## 2. Hợp đồng phân tích: ai, kỳ nào, định nghĩa nào?

### 2.1. Thời điểm, population và tiền tệ

Ví dụ dùng hai snapshot cho kỳ **tháng 10/2026**:

- **Opening snapshot:** ngay trước các thay đổi của kỳ, tại **2026-10-01 00:00 UTC**.
- **Closing snapshot:** ngay khi kết thúc tháng, tại **2026-11-01 00:00 UTC** (mốc loại trừ cho dữ liệu tháng 10).
- **Account grain:** một hàng/account tại mỗi snapshot; sau khi gộp mở–đóng, một hàng cho mỗi account xuất hiện trong ít nhất một snapshot.
- **Currency:** triệu VND/tháng (**m VND MRR**). Không cộng VND với USD chưa có FX policy.
- **Active paying:** account có net committed recurring MRR **lớn hơn 0** theo policy; trial miễn phí không tính là paid logo/MRR.
- **New:** đầu kỳ không active, cuối kỳ active, và **chưa từng active trước kỳ**.
- **Reactivated:** đầu kỳ không active, cuối kỳ active, nhưng **đã từng trả phí trước kỳ**.
- **Churned:** đầu kỳ active, cuối kỳ không active (MRR trở về 0).
- **Retained:** active ở cả hai snapshot; có thể tăng, giảm hoặc không đổi MRR.

Sự kiện giữa kỳ (đóng rồi mở lại) cần chính sách riêng; hai snapshots đầu/cuối **không tự mô tả toàn bộ đường đi**. Bài ưu tiên **endpoint bridge** và sẽ giải thích hạn chế này.

### 2.2. Một số số liệu đầu vào giả định

| Thời điểm | Paid accounts | Normalized MRR (triệu VND/tháng) |
| --- | ---: | ---: |
| **Đầu tháng** | **100** | **1.000** |
| **Cuối tháng** | **92** | **1.120** |

Số account giảm **8%**, nhưng MRR tăng **12%**. Hai biến số này sẽ được giải thích qua bảng chuyển động chi tiết, không thông qua một giả định rằng “khách ít hơn nên doanh thu bắt buộc ít hơn”.

### 2.3. Tập account đầy đủ để tự giải

Một cách xây dựng dữ liệu 112 account có mặt trong union của hai snapshots:

| Nhóm chuyển động cuối tháng | Số account | Opening MRR (m VND) | Closing MRR (m VND) | MRR movement (m VND) |
| --- | ---: | ---: | ---: | ---: |
| **Churn** (có đầu, mất cuối) | **20** | **120** | **0** | **−120** |
| **Contraction** (retained, hạ gói) | **10** | **150** | **110** | **−40** |
| **Expansion** (retained, nâng gói/seats) | **25** | **250** | **470** | **+220** |
| **Flat** (retained, không đổi) | **45** | **480** | **480** | **0** |
| **New** (lần đầu trả phí) | **8** | **0** | **50** | **+50** |
| **Reactivation** (khách cũ quay lại) | **4** | **0** | **10** | **+10** |
| **Union account IDs** | **112** | **1.000** | **1.120** | **+120** |

**Không gọi 112 là paid customer count của tháng**: 112 là **số account riêng biệt có mặt ở ít nhất một trong hai đầu mốc**, bao gồm 20 account đã churn trước cuối kỳ. Paid count mở đầu là 100; cuối kỳ là 92.

### 2.4. Bộ số chi tiết 112 account — có thể tái tạo bằng code

| Loại | Số account | Opening MRR trên mỗi account | Closing MRR trên mỗi account | Tổng chênh |
| --- | ---: | ---: | ---: | ---: |
| Churn | 20 | **6 m** | 0 | **−120 m** |
| Contraction | 10 | **15 m** | **11 m** | **−40 m** |
| Expansion lớn | 15 | **10 m** | **22 m** | **+180 m** |
| Expansion vừa | 10 | **10 m** | **14 m** | **+40 m** |
| Flat phổ thông | 40 | **10 m** | **10 m** | **0** |
| Flat giá trị cao | 5 | **16 m** | **16 m** | **0** |
| New | 8 | 0 | **6,25 m** | **+50 m** |
| Reactivation | 4 | 0 | **2,5 m** | **+10 m** |

Mỗi amount trong bảng là **triệu VND/tháng**. 15 account expansion lớn tạo **180/220 ≈ 81,82% tổng expansion**, một dấu hiệu tập trung tăng trưởng sẽ được phân tích sau.

**Những giả định để tính:**

1. Không có lỗi hoặc thiếu snapshot ở hai mốc; mọi account có account_id duy nhất.
2. Không có FX effect, taxes hay one-off fees trong recurring MRR.
3. Giá được chuẩn hóa về tháng, sau recurring discount hợp lệ.
4. Account MRR không âm; chỉ chuyển động active paid, không tính trial miễn phí.
5. Four reactivated accounts có lịch sử trả phí trước 01/10/2026, dù opening MRR=0; tám new accounts chưa từng trả phí trước đó.
6. Không có account hoạt động giữa tháng nhưng cả đầu lẫn cuối đều inactive; nếu có, cần policy báo riêng (không thể suy từ hai snapshots).

## 3. Xây MRR bridge: giải thích từng đồng tăng giảm

### 3.1. Công thức 6 thành phần

Gọi \(M_0\) là opening MRR và \(M_1\) là closing MRR:

\[
\boxed{
M_1=M_0+M_{\mathrm{new}}+M_{\mathrm{react}}
+M_{\mathrm{expansion}}-M_{\mathrm{contraction}}-M_{\mathrm{churn}}
}.
\]

Trong công thức, **churn/contraction viết theo độ lớn dương rồi mang dấu trừ**. Một số hệ thống lưu negative movements trực tiếp, khi đó không được trừ thêm lần nữa.

Thay số:

\[
\begin{aligned}
M_1
&=1.000+50+10+220-40-120\\
&=\boxed{1.120\text{ triệu VND/tháng}}.
\end{aligned}
\]

\[
\boxed{
\Delta MRR=1.120-1.000=+120\text{ triệu VND/tháng}
}.
\]

Tỷ lệ tăng MRR tháng:

\[
g_{\mathrm{MRR}}
=\frac{1.120-1.000}{1.000}
=\boxed{+12\%}.
\]

**Đây là tăng trưởng run-rate MRR giữa hai snapshots**, không tự chứng minh tháng 10 có **+120 triệu doanh thu kế toán đã ghi nhận**.

### 3.2. Đọc theo chiều waterfall

| Bước | MRR movement | MRR lũy kế (m VND/tháng) |
| --- | ---: | ---: |
| **Opening MRR** | — | **1.000** |
| New accounts | **+50** | 1.050 |
| Reactivated accounts | **+10** | 1.060 |
| Expansion existing | **+220** | 1.280 |
| Contraction existing | **−40** | 1.240 |
| Churn existing | **−120** | **1.120** |
| **Closing MRR** | | **1.120** |

Trình tự bước chỉ là **trình tự hiển thị decomposition**, không phải thời điểm event xảy ra trong tháng. Một account có thể nâng cấp ngày 10 rồi hạ gói ngày 20; endpoint bridge chỉ ghi **net movement theo snapshot**, không phải tổng mọi thay đổi đã diễn ra.

### 3.3. Nhóm khách cũ bù doanh thu mất đi như thế nào?

Chỉ xét **100 accounts active ở opening**:

- **20 churned accounts:** mất **120 m**.
- **10 contracted accounts:** giảm **40 m**.
- **25 expanded accounts:** tăng **220 m**.
- **45 flat accounts:** không đổi.

MRR còn lại của **opening cohort** tại cuối kỳ:

\[
M_{\mathrm{opening\ cohort,end}}
=1.000-120-40+220
=\boxed{1.060\text{ m}}.
\]

MRR tăng ròng từ **khách hiện hữu**:

\[
\Delta MRR_{\mathrm{existing}}
=220-40-120
=\boxed{+60\text{ m}}.
\]

New + reactivation:

\[
\Delta MRR_{\mathrm{new+react}}
=50+10=\boxed{+60\text{ m}}.
\]

Hai phần cộng lại thành **+120 m**. Vậy tăng trưởng **không hoàn toàn nhờ khách mới**: **một nửa tăng ròng đến từ opening cohort** (sau khi bù churn/contraction) và **một nửa từ khách mới/quay lại** trong ví dụ này.

### 3.4. Expansion lớn hơn net growth không có gì vô lý

\[
\frac{M_{\mathrm{expansion}}}{\Delta MRR}
=\frac{220}{120}
\approx183{,}33\%.
\]

Tỷ số trên **lớn hơn 100% vì có các thành phần âm bù trừ**, không có nghĩa “183% doanh thu tăng trưởng thực” hay “mỗi đồng MRR tăng tạo 1,83 đồng doanh thu”. Expansion là một **gross positive movement**, còn net change đã trừ **160 m gross losses**.

Tổng các chuyển động dương:

\[
220+50+10=\boxed{280\text{ m}}.
\]

Tổng chuyển động âm:

\[
40+120=\boxed{160\text{ m}}.
\]

Net:

\[
280-160=\boxed{+120\text{ m}}.
\]

Expansion chiếm \(220/280\approx78{,}57\%\) **tổng chuyển động dương** trong fixture, một tỷ lệ **khác** 183,33% của net movement. Khi báo "tăng trưởng nhờ expansion", phải nói rõ mẫu số.

## 4. MRR tăng nhưng logo count giảm: reconciliation đồng thời

### 4.1. Customer-count bridge

Ở account grain:

\[
\boxed{
N_1=N_0-N_{\mathrm{churned}}
+N_{\mathrm{new}}+N_{\mathrm{reactivated}}
}.
\]

Trong ví dụ:

\[
N_1=100-20+8+4
=\boxed{92\text{ paid accounts}}.
\]

Net logo change:

\[
\Delta N=92-100=\boxed{-8\text{ accounts}},
\]

\[
g_{\mathrm{logo}}=\frac{-8}{100}
=\boxed{-8\%}.
\]

**Expansion và contraction không đổi logo count** khi các account vẫn trả phí ở cả đầu và cuối kỳ. Nâng gói có thể tăng MRR hàng trăm triệu dù không thêm một khách nào.

### 4.2. Ba thước đo logo dễ bị nhầm

| Chỉ số | Công thức | Fixture |
| --- | --- | ---: |
| **Opening paid accounts** | Active ở đầu kỳ | **100** |
| **Logo churn count** | Active đầu, inactive cuối | **20** |
| **Gross logo churn rate** | 20/100 | **20%** |
| **Logo retention rate** | 80/100 | **80%** |
| **New account count** | Active cuối, lần đầu | **8** |
| **Reactivated account count** | Active cuối, từng active trước đó | **4** |
| **Net logo growth** | (92−100)/100 | **−8%** |

**Logo churn 20% không bằng net logo change −8%.** Logo churn rate chỉ xét **mất account từ opening cohort**; net growth còn tính **new/reactivated**.

Nếu dashboard gọi net logo change là “churn rate −8%”, sẽ gây hiểu nhầm nghiêm trọng vì **churn rate thường không âm**. Nên hiển thị cả **gross logo churn** và **net logo growth**.

### 4.3. Đối chiếu count và MRR trên một bảng

| Chuyển động | Thay đổi paid accounts | Thay đổi MRR (m VND/tháng) |
| --- | ---: | ---: |
| Opening baseline | **100** | **1.000** |
| Churn | **−20** | **−120** |
| Contraction | **0** | **−40** |
| Expansion | **0** | **+220** |
| Flat | **0** | **0** |
| New | **+8** | **+50** |
| Reactivation | **+4** | **+10** |
| **Closing** | **92** | **1.120** |

**Chỉ cần bảng này đã đủ hóa giải nghịch lý bề ngoài:** mất ròng **8 logos** nhưng các account còn lại/nâng gói cùng khách mới tạo đủ **120 m MRR ròng**.

### 4.4. Account churn và MRR churn có trọng số khác

Churned 20 accounts đóng góp **120 m MRR opening** trên tổng 1.000 m:

\[
\mathrm{ChurnedMRRShare}=\frac{120}{1.000}
=\boxed{12\%}.
\]

20% logos rời đi, nhưng chỉ mất 12% MRR mở đầu do mỗi account churn có opening MRR trung bình **6 m**, thấp hơn ARPA opening **10 m**. **Mất nhiều logos nhỏ có thể gây ít MRR loss hơn mất vài logos lớn**.

Điều này không có nghĩa logo churn “không quan trọng”: account nhỏ có thể là pipeline thành account lớn, có network effects hoặc chi phí phục vụ khác. Cần theo dõi cả số lượng, giá trị và trải nghiệm.

## 5. Gross Revenue Retention và Net Revenue Retention

### 5.1. Tại sao NRR không tính new MRR?

**Net Revenue Retention** (còn gọi **Net Dollar Retention / NDR** trong ngữ cảnh cùng tiền tệ) đo biến động MRR **của những account đang trả phí ở đầu kỳ**, bao gồm:

- Expansion từ opening accounts.
- Contraction từ opening accounts.
- Churn của opening accounts.

**Không cộng MRR từ khách hoàn toàn mới hoặc reactivated account đã inactive ở opening**, vì NRR muốn giữ **cohort khách mở đầu** cố định.

\[
\boxed{
\mathrm{NRR}
=
\frac{M_0+M_{\mathrm{expansion}}
-M_{\mathrm{contraction}}-M_{\mathrm{churn}}}
{M_0}
}.
\]

Trong fixture:

\[
\mathrm{NRR}
=\frac{1.000+220-40-120}{1.000}
=\frac{1.060}{1.000}
=\boxed{106\%}.
\]

**NRR 106% nghĩa là opening cohort còn tạo nhiều hơn 6% MRR ở cuối kỳ**, mặc dù **20% logos của opening cohort đã churn**. Những retained accounts nâng giá trị đủ bù lost MRR.

### 5.2. Gross Revenue Retention không cộng expansion

**GRR** chỉ đo phần recurring value giữ lại sau **contraction và churn**, **không lấy expansion để bù mất mát**:

\[
\boxed{
\mathrm{GRR}
=\frac{M_0-M_{\mathrm{contraction}}
-M_{\mathrm{churn}}}
{M_0}
}.
\]

\[
\mathrm{GRR}
=\frac{1.000-40-120}{1.000}
=\frac{840}{1.000}
=\boxed{84\%}.
\]

So sánh:

| Chỉ số | Kết quả | Ý nghĩa |
| --- | ---: | --- |
| **Logo retention** | **80%** | 80/100 accounts opening còn active cuối |
| **GRR** | **84%** | Giữ lại 84% MRR opening trước khi cộng expansion |
| **NRR** | **106%** | MRR opening cohort sau cộng expansion, trừ churn/contraction |
| **Total MRR growth** | **+12%** | Bao gồm cả +60 m từ new/reactivation |
| **Net logo growth** | **−8%** | Kể cả accounts thêm và mất trong kỳ |

GRR thường được giới hạn không quá **100%** theo định nghĩa không bao gồm expansion; NRR có thể **vượt 100%**. Nếu hệ thống tính GRR >100% hoặc NRR cộng new MRR, hãy xem lại metric contract.

### 5.3. Một cách phân rã theo điểm phần trăm

Đặt \(M_0=1.000\) làm mẫu số:

- Expansion: \(+220/1000=+22\) điểm phần trăm.
- Contraction: \(-40/1000=-4\) điểm phần trăm.
- Churn: \(-120/1000=-12\) điểm phần trăm.
- **NRR = 100% +22pp −4pp −12pp =106%.**
- New: \(+50/1000=+5pp\).
- Reactivation: \(+10/1000=+1pp\).
- **Closing MRR/start MRR =106%+5pp+1pp=112%.**

Hai tỷ lệ **NRR 106%** và **MRR growth +12%** trả lời hai câu hỏi khác nhau; NRR được tính theo opening cohort, MRR growth tính **toàn bộ tài khoản active cuối kỳ**.

### 5.4. NRR >100% có chứng minh retention tốt?

Không tự động. Có thể xảy ra:

- Một vài account lớn mua thêm nhiều làm NRR vượt 100%.
- Hàng chục account nhỏ churn, gây vấn đề product-market fit trong phân khúc SMB.
- Expansion từ điều chỉnh giá chung, không phải thực sự tăng sử dụng.
- Một khách nâng gói tạm thời và giảm lại kỳ sau.
- Discount hết hạn làm net recurring value tăng nhưng khách không thêm seats hay tính năng.

Do đó **NRR, GRR, logo churn, expansion concentration, customer satisfaction và margin** nên được xem **cùng nhau**. Một con số NRR cao không loại trừ rủi ro churn và không chứng minh chi phí phục vụ expansion thấp.

## 6. ARPA: MRR bình quân tăng mạnh khi ít khách hơn

### 6.1. Tính ARPA đúng mẫu số

**Average Revenue Per Account** trong bài được định nghĩa bằng **recurring MRR / số paid accounts tại cùng snapshot**:

\[
\mathrm{ARPA}_0=\frac{1.000}{100}
=\boxed{10\text{ m VND/account/tháng}}.
\]

\[
\mathrm{ARPA}_1=\frac{1.120}{92}
\approx\boxed{12{,}1739\text{ m VND/account/tháng}}.
\]

Thay đổi ARPA:

\[
g_{\mathrm{ARPA}}
=\frac{12{,}173913}{10}-1
\approx\boxed{+21{,}7391\%}.
\]

Nghĩa là **MRR bình quân/account còn active cuối kỳ** tăng khoảng 21,74%, đủ lớn để bù số account giảm 8%.

### 6.2. Kiểm tra đẳng thức tăng trưởng

\[
\frac{N_1}{N_0}=\frac{92}{100}=0{,}92,
\quad
\frac{\mathrm{ARPA}_1}{\mathrm{ARPA}_0}
=\frac{1120/92}{1000/100}
\approx1{,}217391.
\]

\[
\underbrace{0{,}92}_{\mathrm{logo\ factor}}
\times
\underbrace{1{,}217391}_{\mathrm{ARPA\ factor}}
=\underbrace{1{,}12}_{\mathrm{MRR\ factor}}.
\]

Nên:

\[
\boxed{
(1-8\%)\times(1+21{,}7391\%)
\approx1+12\%
}.
\]

Đây là **đẳng thức cơ học**, không xác định ARPA tăng vì nguyên nhân nào. Cần nhìn **customer-level bridge** mới tách được expansion thực, khách nhỏ churn, new/reactivated và discounts.

### 6.3. ARPA cao hơn cũng có thể do hiệu ứng cơ cấu

Chỉ nhìn bình quân cuối kỳ có nguy cơ **survivorship bias trong mô tả**: account MRR thấp rời đi, kéo bình quân nhóm còn lại tăng.

Trong fixture:

- 20 churned accounts có MRR opening bình quân \(120/20=\boxed{6\text{ m}}\).
- 80 retained accounts có MRR opening \(1.000-120=880\text{ m}\).
- MRR opening bình quân **chỉ trong 80 retained accounts**: \(880/80=\boxed{11\text{ m}}\).
- MRR closing của **80 retained accounts**: \(1.060/80=\boxed{13{,}25\text{ m}}\).

Thay đổi trên retained accounts:

\[
\frac{13{,}25}{11}-1
\approx\boxed{+20{,}45\%}.
\]

**Khác biệt quan trọng:** ARPA toàn bộ từ 10 lên 12,1739 m **không chỉ do account còn lại upsell**. Trong đó có cả **lựa chọn tập khách tại hai mốc**. Phép so retained-only (11→13,25) có cùng account IDs và mô tả tốt hơn ảnh hưởng trong opening retained cohort, nhưng nó **loại churned accounts** nên không được dùng thay NRR hoặc tổng MRR growth.

### 6.4. Tình huống phản ví dụ: ARPA tăng mà MRR giảm

**Tình huống giả định độc lập:** Giữ opening 100 logos/1.000 m. Vẫn churn 20 account với MRR120, vẫn có new50 và react10, nhưng **không có expansion hoặc contraction**. Cuối kỳ:

\[
M_1=1.000-120+50+10=\boxed{940\text{ m}},
\]

\[
N_1=100-20+8+4=\boxed{92}.
\]

ARPA cuối \(940/92\approx10{,}2174\text{ m}\), **cao hơn 10 m đầu kỳ** dù tổng MRR **giảm 6%**. Nguyên nhân là phần đông khách churn có MRR thấp hơn average ban đầu; do đó **ARPA tăng không tự chứng minh tổng doanh thu thuê bao tăng**.

**Không cộng ca này vào fixture chính**; nó chỉ chứng minh thay đổi mix có thể làm ARPA tăng ngay cả khi không upsell.

## 7. Cơ chế của expansion MRR cần được bóc tách

### 7.1. Expansion xảy ra từ đâu?

Trong các doanh nghiệp thuê bao, expansion có thể gồm:

- **Seat growth:** account mua thêm ghế/người dùng trả phí.
- **Tier upgrade:** từ Basic lên Pro/Enterprise.
- **Add-on/cross-sell:** khách mua thêm một sản phẩm định kỳ thuộc cùng account.
- **Recurring price uplift:** giá định kỳ net thay đổi, có hoặc không tăng usage.
- **Giảm recurring discount:** khách hết thời gian khuyến mại, net recurring MRR tăng.
- **Contract expansion:** nâng committed recurring minimum, có hiệu lực cuối kỳ.

Không phải tất cả cơ chế đều là **tăng nhu cầu sử dụng** hay **tăng giá trị khách hàng nhận được**. Ví dụ, discount hết hạn làm MRR tăng nhưng có thể gây churn kỳ tới.

### 7.2. Expansion ở cấp account cần tránh double-count product mix

Giả sử một account có:

| Subscription | MRR đầu | MRR cuối | Chênh |
| --- | ---: | ---: | ---: |
| Sản phẩm P | 10 m | 6 m | **−4 m** |
| Add-on Q | 0 | 8 m | **+8 m** |
| **Cả account** | **10 m** | **14 m** | **+4 m** |

Theo từng product, có **P contraction 4 m** và **Q expansion 8 m**. Theo account, **net expansion chỉ 4 m**. Nếu cộng gross product expansion 8 m vào MRR bridge account-level nhưng không trừ P contraction, bạn sẽ **thổi phồng** thay đổi MRR.

Để báo có ích:

1. Tạo **account-level net MRR movement** dùng cho customer/logo NRR.
2. Có thể tạo **product-level gross upsell/downsell flows** riêng để hiểu product mix.
3. Khi gộp từ product sang account, bảo đảm **sum of net movements** khớp biến động MRR.
4. Không thay account churn bằng subscription churn khi account vẫn có ít nhất một subscription trả phí.

### 7.3. Tăng MRR do khách nào?

Trong fixture:

- **15 expansion lớn**: MRR mỗi account **10→22 m**, tổng \(15\times(22-10)=\boxed{180\text{ m}}\).
- **10 expansion vừa**: MRR mỗi account **10→14 m**, tổng \(10\times(14-10)=\boxed{40\text{ m}}\).
- Tổng expansion = **220 m** từ **25 retained accounts**.

Độ tập trung:

\[
\frac{180}{220}\approx\boxed{81{,}82\%}
\]

**81,82% của expansion đến từ 15 accounts**, chiếm **60% số accounts có expansion**, nhưng chỉ **15% opening active logos**.

MRR closing của 15 accounts này:

\[
15\times22=330\text{ m},
\]

tương đương \(330/1120\approx\boxed{29{,}46\%}\) closing MRR toàn danh mục. 15 accounts này có thể là một nguồn tăng trưởng mạnh nhưng cũng tạo **concentration risk** nếu renewal/churn của họ biến động.

### 7.4. Cần nhìn cả yếu tố chi phí phục vụ và chất lượng tăng trưởng

Expansion MRR tăng không chắc contribution tăng tương ứng khi:

- Mỗi seat/addon tạo thêm chi phí cloud hoặc support cao.
- Contract upgrade đi kèm discount sâu hoặc chi phí onboarding lớn.
- Usage vượt ngưỡng SLA khiến phải mua capacity.
- Upsell do annual price adjustment, có thể bị phản ứng bằng downgrade kỳ sau.
- Tài khoản lớn có điều khoản special credits, SLA hoặc rebate.

Vì vậy, **MRR bridge giải thích chuyển động doanh thu định kỳ**, không phải **profit bridge**. Muốn ra quyết định upsell, cần thêm **incremental contribution margin, churn risk, retention cohorts, cost-to-serve** và có thể causal experiment nếu đo tác động chương trình bán thêm.

## 8. Phân biệt tỷ lệ giữ doanh thu với tỷ lệ giữ khách

### 8.1. Một tài khoản nhỏ churn ít ảnh hưởng MRR nhưng nhiều ảnh hưởng logo rate

Ở dữ liệu này:

\[
\frac{\mathrm{ChurnedLogos}}{\mathrm{OpeningLogos}}=20\%
\]

nhưng:

\[
\frac{\mathrm{ChurnedMRR}}{\mathrm{OpeningMRR}}=12\%.
\]

Hai tỷ lệ không được lấy trung bình hoặc thay thế nhau, vì **mẫu số có đơn vị khác**: account count vs m VND.

### 8.2. Expansion có thể vượt churn nhưng không đủ nếu contraction cao

Trong fixture:

\[
\mathrm{Expansion}=220,\quad
\mathrm{ChurnMRR}=120,\quad
\mathrm{Contraction}=40.
\]

Nếu chỉ so expansion 220 > churn120 và kết luận “retention rất tốt”, sẽ bỏ qua **40 m downsell**. NRR thực:

\[
\frac{1.000+220-120-40}{1.000}=106\%.
\]

**GRR 84%** phản ánh tổn thất gốc 160 m trước expansion. Cần phân biệt chương trình upsell thành công với lý do khách khác hạ gói/bỏ dịch vụ.

### 8.3. Khi nào nên nói “tăng trưởng chất lượng”?

Một nhận định có cơ sở hơn nên cân nhắc:

| Khía cạnh | Câu hỏi |
| --- | --- |
| **Độ rộng** | Expansion đến từ nhiều accounts hay vài khách lớn? |
| **Giữ khách** | Logo retention/GRR đang tốt lên hay suy giảm? |
| **Chất lượng hợp đồng** | MRR có thật sự committed và recurring, hay chỉ usage spike? |
| **Khả năng chuyển đổi tiền** | Billing, collections, bad debt, disputes có nhất quán? |
| **Margin** | Contribution net của expanded accounts thế nào? |
| **Renewal risk** | Expansion có làm tăng churn/downgrade kỳ sau? |
| **Thời điểm** | Khách nâng gói ngày cuối tháng có MRR run-rate cao nhưng recognized revenue tháng đó rất ít |
| **Đo lường** | FX, tax, discounts và plan migrations có chuẩn hóa không? |

**Kết luận đúng phạm vi:** “MRR endpoint tăng 12%, do expansion đóng góp lớn và khách mới/quay lại bổ sung; song logo count giảm, GRR 84% và expansion tập trung vào nhóm account lớn cần theo dõi.” Không tự kết luận “khách hàng hài lòng hơn” hay “LTV tăng” nếu chưa có dữ liệu.

## 9. MRR, billings và doanh thu kế toán không đồng nhất

### 9.1. Khách trả trước cả năm

**Ví dụ độc lập:** Một account trả trước **120 triệu VND** vào 01/10 cho hợp đồng 12 tháng hợp lệ:

| Số liệu | Trong ví dụ, giả định |
| --- | --- |
| Tiền thu vào tài khoản | Có thể là **120 m VND** tại ngày thu |
| Giá trị hóa đơn năm | **120 m VND** |
| Normalized contract MRR | **120/12 = 10 m VND/tháng** |
| ARR run-rate từ hợp đồng | **120 m VND/năm** |
| Doanh thu được ghi nhận tháng 10 | Phụ thuộc service period và accounting policy; nếu dịch vụ cung cấp đều cả tháng và điều kiện ghi nhận phù hợp thì có thể **10 m**, không mặc định bằng 120 m |

**Không cộng 120 m vào MRR** chỉ vì kỳ này xuất hóa đơn 120 m; **không coi cash flow tăng là recurring run-rate tăng**.

### 9.2. Nâng gói cuối tháng

Giả sử một account có recurring MRR từ **5 lên 8 m/tháng**, hiệu lực **30/10**. **Closing MRR** có thể ghi **8 m** (run-rate ณ snapshot), với **expansion +3 m**, nhưng **recognized revenue của tháng 10** chỉ chịu tác động tăng thêm cho thời gian dịch vụ sau ngày nâng gói, theo proration policy.

Không phát biểu “nâng gói +3 m MRR tương đương +3 m doanh thu tháng 10 đã ghi nhận”. MRR là **stock at point in time**, còn recognized revenue tháng là **flow trong một khoảng thời gian**.

### 9.3. Annual plans và thay đổi chu kỳ thanh toán

| Trước | Sau | MRR theo recurring contract |
| --- | --- | --- |
| 10 m/tháng trả hàng tháng | 120 m/năm trả năm | **Không đổi 10 m** nếu net rate và entitlement không đổi |
| 10 m/tháng trả tháng | 108 m/năm trả năm | **Giảm từ 10 xuống 9 m**, contraction **−1 m**, nếu discount là recurring |
| 120 m/năm | 144 m/năm | **Tăng từ 10 lên 12 m**, expansion **+2 m** |
| Trial miễn phí | 6 m/tháng trả phí | New paid MRR **+6 m** theo policy |

Chuyển **payment cadence** một cách thuần túy không phải expansion. Giá tính theo tháng và net recurring discounts mới quyết định MRR.

### 9.4. Các khoản nên tách khỏi MRR

Theo metric contract thường gặp:

- **One-time setup, migration, onboarding, installation fees** → không thuộc committed recurring MRR.
- **Usage-based variable billing** không có cam kết tối thiểu → cần chính sách riêng; không mặc nhiên coi một tháng cao bất thường là recurring MRR.
- **Thuế VAT/sales tax được thu hộ** → thường loại khỏi net recurring revenue.
- **Refund/credit/chargeback** → phải phân biệt khoản sửa hóa đơn một lần với thay đổi recurring run-rate về sau.
- **Bad debt và collections** → MRR contract có thể tăng trong khi cash collection và realized revenue yếu; cần báo riêng.
- **Currency FX translation** → có thể làm reported MRR thay đổi dù số tiền hợp đồng bằng ngoại tệ không đổi.

Nếu doanh nghiệp chủ ý định nghĩa **usage MRR** từ trailing average hay recognized consumption, hãy đặt tên rõ (ví dụ usage-based recurring proxy) và không trộn trực tiếp với committed MRR khi giải thích NRR mà không công bố chính sách.

## 10. FX, giá và migration: phân biệt tăng trưởng thật với hiệu ứng đo lường

### 10.1. FX có thể tạo “expansion” giả ở reported VND

**Tình huống độc lập:** Một account có recurring contract **1.000 USD/tháng** giữ nguyên:

- Opening FX được quy đổi 24.000 VND/USD → **24 m VND MRR**.
- Closing FX được quy đổi 25.000 VND/USD → **25 m VND MRR**.

Reported VND MRR tăng **+1 m** chỉ do tỷ giá, không phải nâng seats/gói. Nếu mục tiêu là **constant-currency NRR**, cần loại FX effect theo một FX baseline hoặc tính bằng local currency trước và dùng bridging policy được duyệt.

Không gán chênh FX thành product-led expansion. Nếu kỳ này có cả upgrade USD và FX, nên tách **operational recurring movement** khỏi **translation effect**.

### 10.2. Giá tăng đồng loạt không giống user adoption tăng

**Tình huống độc lập:** 100 accounts đang trả 10 m mỗi tháng, tăng giá 10% mà không đổi seats/usage/plan:

\[
\mathrm{MRR}_{start}=1000,\quad
\mathrm{MRR}_{end}=1100\text{ m}.
\]

MRR tăng +10%, NRR 110%, logos không đổi. Đây có thể được báo là **price-driven expansion**, không phải tăng số người dùng hoặc organic adoption. Muốn hiểu “sức khỏe sản phẩm”, cần tách:

- Expansion do **volume/seats/units**.
- Expansion do **tier mix/upsell**.
- Expansion do **pricing**.
- Expansion do **discount expiry**.
- Expansion do **FX** (nếu metric reported currency).

Các phân rã sâu hơn chỉ đáng tin khi logs plan changes, seat counts, discount policy và FX có đủ version.

### 10.3. Account churn hay subscription churn?

Một account có hai subscriptions (P=6m, Q=4m) và hủy P nhưng giữ Q:

- **Subscription-level:** một subscription churn, mất 6m.
- **Account-level:** account vẫn active paid, **logo churn = 0**, account MRR **10→4m**, tức **contraction −6m**.

Nếu lấy subscription churn count rồi gọi là logo churn, tỷ lệ churn có thể bị thổi phồng. Bài áp dụng **account-level NRR/logo count**, mọi subscriptions hợp lệ được gộp vào một account trước.

### 10.4. Chuyển customer_id cũng có thể tạo churn/new giả

Khi hai organizations sáp nhập, account ID bị merge hoặc CRM đổi key:

- Một ID cũ có MRR 20m về 0.
- Một ID mới có MRR 20m xuất hiện.

Nếu không có **identity crosswalk**, pipeline có thể ghi **churn −20 + new +20**, mặc dù quan hệ trả phí không thay đổi. Quy tắc account identity cần version, audit và mapping hợp lệ (không dùng thông tin nhận dạng cá nhân vượt quyền).

**Không tạo “revenue movement” chỉ vì primary key đổi.**

## 11. Các trạng thái đặc biệt ở đầu và cuối kỳ

### 11.1. Ma trận trạng thái tối thiểu

| Opening active? | Closing active? | Có lịch sử trả phí trước opening? | Classification |
| --- | --- | --- | --- |
| **Có** | **Có** | Không cần | **Retained**; tiếp tục phân expansion/contraction/flat |
| **Có** | **Không** | Không cần | **Churn** |
| **Không** | **Có** | **Không** | **New** |
| **Không** | **Có** | **Có** | **Reactivation** |
| **Không** | **Không** | Có hoặc không | **Không đóng góp endpoint bridge**; có thể có mid-period movement cần báo riêng |

Khi retained, so \(MRR_{end}\) và \(MRR_{start}\):

\[
\Delta_i=MRR_{i,end}-MRR_{i,start}.
\]

- \(\Delta_i>0\): expansion.
- \(\Delta_i<0\): contraction.
- \(\Delta_i=0\): flat.

Nếu dữ liệu có sai số làm tròn, cần **tolerance theo đơn vị nhỏ nhất được duyệt**, không làm xuất hiện churn/contraction 0,00000001 m do floating-point.

### 11.2. Khách hủy và quay lại trong cùng tháng

**Tình huống độc lập:** Account có opening MRR 10m, hủy ngày 10/10, reactivate cùng plan ngày 20/10 và closing vẫn 10m.

- Endpoint bridge: **flat 10→10**, net MRR 0.
- Event-flow report: có **churn event −10** và **reactivation event +10** giữa tháng.

Hai báo cáo khác **mục tiêu đo lường**:

- Endpoint snapshots đo **run-rate đầu vs cuối**.
- Event-flow ledger đo **từng thay đổi trong kỳ**.

Không trộn event-flow movements với endpoint baseline để cộng một lần nữa; cần khóa định nghĩa waterfall. Nếu retention monitoring quan tâm churn/rejoin trong kỳ, báo song song **gross within-period churn events**.

### 11.3. Trial, grace và past-due accounts

Metric contract cần định nghĩa:

- Trial có chuyển thành paid ngay lúc invoice được tạo hay khi subscription effective?
- Grace period/past-due còn tính active MRR trong bao lâu?
- Pause/suspend giữ hợp đồng recurring hay về 0?
- Một phần phí được thu nhưng chưa trả đủ có còn active?
- Account được refund hoàn toàn có mất recurring commitment hay chỉ reversed cash?
- Canceled effective next month có nằm trong snapshot hiện tại?

Không có một quy tắc phù hợp mọi sản phẩm. Điều quan trọng là **định nghĩa nhất quán giữa hai snapshots và giữ version**, không chọn rule khác nhau chỉ để tăng NRR.

### 11.4. Missing không có nghĩa MRR=0

Nếu closing snapshot không có record của account X, có thể vì:

1. Subscription thực sự chấm dứt.
2. Hệ thống billing chưa đồng bộ / ingestion lỗi.
3. Account đổi ID hoặc chuyển product owner.
4. Data cutoff thiếu, customer thuộc nguồn dữ liệu chưa được tích hợp.

Không **COALESCE mọi NULL thành zero** trước khi xác minh completeness. Nếu source snapshot không đầy đủ, cần quarantine hoặc báo **unresolved account MRR** và không công bố churn/NRR chắc chắn.

### 11.5. Phân loại reactivation phải có prior-history

Trong fixture, **4 reactivated accounts không active ở opening** nhưng có lịch sử trả phí trước đó. Nếu pipeline chỉ có hai snapshots, chúng trông y hệt **8 new accounts** (0→positive). Muốn phân biệt:

- Tra cứu **first_paid_at**, lịch sử contract effective periods hoặc previous paid snapshot trước opening.
- Dùng mapping ID ổn định.
- Không sử dụng current classification (new/react) làm bằng chứng duy nhất cho chính nó.

Nếu lịch sử không sẵn, gắn **new_or_reactivated_unknown** chứ không tự quyết định tất cả là new. Tổng MRR vẫn có thể reconcile nhưng chuyển động phân rã **không đáng tin**.

## 12. Thực hành Python: dựng 112 account-level records

Code dưới dùng **Python 3, pandas và NumPy**, không truy cập internet hoặc nguồn dữ liệu thật. Các ô thống kê trong mục 2 được **mở rộng thành một record/account** để kiểm tra phân loại, movement và retention.

**Lưu ý chạy mã:** Thực thi các khối Python **theo thứ tự** trong cùng notebook. Dữ liệu đã được định nghĩa sẵn về MRR đầu/cuối; đây là bài tập phân tích **observational accounting decomposition**, **không phải mô phỏng randomization hay ước lượng tác động nhân quả** của chương trình upsell.

### 12.1. Input với đơn vị triệu VND MRR

~~~python
import numpy as np
import pandas as pd

# kind, number of accounts, opening MRR/account,
# closing MRR/account, ever paid before opening date
cells = [
    ("churn",            20,  6.0,  0.0,  True),
    ("contraction",      10, 15.0, 11.0,  True),
    ("expansion_large",  15, 10.0, 22.0,  True),
    ("expansion_medium", 10, 10.0, 14.0,  True),
    ("flat_regular",     40, 10.0, 10.0,  True),
    ("flat_high",         5, 16.0, 16.0,  True),
    ("new",               8,  0.0,  6.25, False),
    ("reactivation",      4,  0.0,  2.5,  True),
]

records = []
for kind, n, start_m, end_m, prior_paid in cells:
    assert isinstance(n, int) and n > 0
    assert start_m >= 0 and end_m >= 0
    for _ in range(n):
        records.append({
            "fixture_kind": kind,
            "mrr_open_m": start_m,
            "mrr_close_m": end_m,
            "ever_paid_before_opening": prior_paid,
        })

accounts = pd.DataFrame(records)
accounts.insert(
    0, "account_id",
    [f"ACC-{i:04d}" for i in range(1, len(accounts)+1)]
)
accounts["period"] = "2026-10"
accounts["snapshot_open_utc"] = pd.Timestamp(
    "2026-10-01T00:00:00Z"
)
accounts["snapshot_close_utc"] = pd.Timestamp(
    "2026-11-01T00:00:00Z"
)
accounts["metric_version"] = "DEMO-MRR-v1"

assert len(accounts) == 112
assert accounts["account_id"].is_unique
assert accounts["period"].eq("2026-10").all()
assert not accounts.isna().any().any()
assert accounts[["mrr_open_m", "mrr_close_m"]].ge(0).all().all()
assert np.isclose(accounts["mrr_open_m"].sum(), 1000)
assert np.isclose(accounts["mrr_close_m"].sum(), 1120)
print(accounts.head(7).to_string(index=False))
~~~

Các record là **account grain**: 112 IDs trong union. Không có 112 customers ở cùng một snapshot. Cột **ever_paid_before_opening** chỉ giúp phân biệt new với reactivated ở các account không active opening; dữ liệu thật phải lấy cờ này từ **lịch sử billing đã được kiểm toán**.

### 12.2. Classification theo opening–closing MRR

~~~python
def classify_account(row, eps=1e-9):
    s = float(row["mrr_open_m"])
    e = float(row["mrr_close_m"])
    prior = bool(row["ever_paid_before_opening"])

    if s < -eps or e < -eps:
        raise ValueError("Negative normalized account MRR")
    if s > eps and e <= eps:
        return "churn"
    if s <= eps and e > eps:
        return "reactivation" if prior else "new"
    if s > eps and e > eps:
        change = e - s
        if change > eps:
            return "expansion"
        if change < -eps:
            return "contraction"
        return "flat"
    return "outside_endpoint_bridge"

accounts["movement"] = accounts.apply(
    classify_account, axis=1
)
accounts["opening_active"] = accounts["mrr_open_m"].gt(0)
accounts["closing_active"] = accounts["mrr_close_m"].gt(0)
accounts["mrr_delta_m"] = (
    accounts["mrr_close_m"] - accounts["mrr_open_m"]
)

expected_counts = {
    "churn": 20,
    "contraction": 10,
    "expansion": 25,
    "flat": 45,
    "new": 8,
    "reactivation": 4,
}
assert accounts["movement"].value_counts().to_dict() == (
    expected_counts
)
assert int(accounts["opening_active"].sum()) == 100
assert int(accounts["closing_active"].sum()) == 92
assert (
    accounts.loc[
        accounts["movement"].eq("reactivation"),
        "ever_paid_before_opening"
    ].all()
)
assert (
    ~accounts.loc[
        accounts["movement"].eq("new"),
        "ever_paid_before_opening"
    ]
).all()
print(
    accounts.groupby("movement", sort=True).agg(
        accounts=("account_id", "nunique"),
        open_mrr_m=("mrr_open_m", "sum"),
        close_mrr_m=("mrr_close_m", "sum"),
        delta_mrr_m=("mrr_delta_m", "sum"),
    ).to_string()
)
~~~

**Tại sao kiểm tra classification ở account grain?** Một account có thể vừa giảm P vừa tăng Q, nhưng tổng MRR tăng. Nếu phân loại từng subscription rồi ghép chuyển động không đúng policy, sẽ sinh chênh lệch giữa account MRR bridge và billing ledger.

### 12.3. Assertions theo 6 nhóm chuyển động

~~~python
movement = (
    accounts.groupby("movement", sort=True)
    .agg(
        n=("account_id", "size"),
        open_mrr_m=("mrr_open_m", "sum"),
        close_mrr_m=("mrr_close_m", "sum"),
        change_mrr_m=("mrr_delta_m", "sum"),
    )
)

expected = {
    "churn":        (20, 120,   0, -120),
    "contraction":  (10, 150, 110,  -40),
    "expansion":    (25, 250, 470,  220),
    "flat":         (45, 480, 480,    0),
    "new":           (8,   0,  50,   50),
    "reactivation":  (4,   0,  10,   10),
}

for category, (n, op, cl, delta) in expected.items():
    x = movement.loc[category]
    assert int(x["n"]) == n
    assert np.isclose(x["open_mrr_m"], op)
    assert np.isclose(x["close_mrr_m"], cl)
    assert np.isclose(x["change_mrr_m"], delta)

assert int(movement["n"].sum()) == 112
assert np.isclose(movement["open_mrr_m"].sum(), 1000)
assert np.isclose(movement["close_mrr_m"].sum(), 1120)
assert np.isclose(movement["change_mrr_m"].sum(), 120)
print(movement.to_string())
~~~

Nếu assertions fail trên data thật, kiểm tra **duplicate IDs, missing snapshots, timezone, end-effective dates, FX conversion và prior-history** trước khi sửa phương trình MRR bridge.

## 13. Thực hành Python: logo bridge, MRR bridge và retention

### 13.1. Dựng các thành phần độc lập

~~~python
opening_mrr = float(accounts["mrr_open_m"].sum())
closing_mrr = float(accounts["mrr_close_m"].sum())
opening_logos = int(accounts["opening_active"].sum())
closing_logos = int(accounts["closing_active"].sum())

new_mrr = float(movement.loc["new", "close_mrr_m"])
react_mrr = float(movement.loc["reactivation", "close_mrr_m"])
exp_mrr = float(movement.loc["expansion", "change_mrr_m"])
contract_mrr = float(
    -movement.loc["contraction", "change_mrr_m"]
)
churn_mrr = float(
    -movement.loc["churn", "change_mrr_m"]
)

bridge_end = (
    opening_mrr + new_mrr + react_mrr +
    exp_mrr - contract_mrr - churn_mrr
)
assert np.isclose(bridge_end, closing_mrr)
assert np.isclose(bridge_end, 1120)
assert np.isclose(opening_mrr, 1000)

churned_logos = int(movement.loc["churn", "n"])
new_logos = int(movement.loc["new", "n"])
react_logos = int(movement.loc["reactivation", "n"])

logo_end = (
    opening_logos - churned_logos +
    new_logos + react_logos
)
assert (opening_logos, closing_logos) == (100, 92)
assert logo_end == closing_logos

print({
    "opening_mrr_m": opening_mrr,
    "new_mrr_m": new_mrr,
    "reactivation_mrr_m": react_mrr,
    "expansion_mrr_m": exp_mrr,
    "contraction_mrr_m": -contract_mrr,
    "churn_mrr_m": -churn_mrr,
    "closing_mrr_m": bridge_end,
    "opening_paid_accounts": opening_logos,
    "churned_accounts": churned_logos,
    "new_accounts": new_logos,
    "reactivated_accounts": react_logos,
    "closing_paid_accounts": logo_end,
})
~~~

**Lưu ý về dấu:** Trong các biến Python, contract_mrr/churn_mrr là **độ lớn dương** (40/120). Khi in bridge, chúng mang dấu **âm**. Nếu dữ liệu chứa −40 rồi tiếp tục lấy −contract_mrr, phải kiểm tra không đảo dấu hai lần.

### 13.2. NRR, GRR, logo churn và MRR growth

~~~python
existing_end_mrr = (
    opening_mrr + exp_mrr - contract_mrr - churn_mrr
)
nrr = existing_end_mrr / opening_mrr
grr = (
    opening_mrr - contract_mrr - churn_mrr
) / opening_mrr

logo_retention = (
    (opening_logos-churned_logos) / opening_logos
)
logo_churn = churned_logos / opening_logos
net_logo_growth = (
    closing_logos/opening_logos - 1
)
mrr_growth = closing_mrr/opening_mrr - 1
new_react_mrr = new_mrr + react_mrr
existing_net_mrr = (
    exp_mrr - contract_mrr - churn_mrr
)

assert np.isclose(existing_end_mrr, 1060)
assert np.isclose(nrr, 1.06)
assert np.isclose(grr, 0.84)
assert np.isclose(logo_retention, 0.80)
assert np.isclose(logo_churn, 0.20)
assert np.isclose(net_logo_growth, -0.08)
assert np.isclose(mrr_growth, 0.12)
assert np.isclose(existing_net_mrr, 60)
assert np.isclose(new_react_mrr, 60)

print({
    "NRR": nrr,
    "GRR": grr,
    "gross_logo_churn_rate": logo_churn,
    "logo_retention": logo_retention,
    "net_logo_growth": net_logo_growth,
    "total_MRR_growth": mrr_growth,
    "existing_cohort_end_MRR_m": existing_end_mrr,
    "existing_net_change_m": existing_net_mrr,
    "new_and_reactivation_m": new_react_mrr,
})
~~~

**Cảnh báo:** NRR=1,06 là **106%**, không phải +106% tăng trưởng. Opening cohort **tăng 6%**, còn NRR ở mức 106%. Tổng MRR **tăng 12%**, tương ứng end/start 112%.

### 13.3. ARPA và đẳng thức chuyển động

~~~python
arpa_open_m = opening_mrr / opening_logos
arpa_close_m = closing_mrr / closing_logos
arpa_growth = arpa_close_m/arpa_open_m - 1

retained = accounts.loc[
    accounts["opening_active"] & accounts["closing_active"]
]
assert len(retained) == 80
retained_open_mrr = float(retained["mrr_open_m"].sum())
retained_close_mrr = float(retained["mrr_close_m"].sum())
retained_arpa_growth = (
    (retained_close_mrr/len(retained)) /
    (retained_open_mrr/len(retained)) - 1
)

assert np.isclose(arpa_open_m, 10)
assert np.isclose(arpa_close_m, 1120/92)
assert np.isclose(arpa_growth, 112/92-1)
assert np.isclose(retained_open_mrr, 880)
assert np.isclose(retained_close_mrr, 1060)
assert np.isclose(retained_arpa_growth, 1060/880-1)
assert np.isclose(
    (closing_logos/opening_logos) *
    (arpa_close_m/arpa_open_m),
    closing_mrr/opening_mrr
)

print({
    "opening_ARPA_m": arpa_open_m,
    "closing_ARPA_m": arpa_close_m,
    "ARPA_growth_pct": 100 * arpa_growth,
    "retained_start_ARPA_m": retained_open_mrr/80,
    "retained_end_ARPA_m": retained_close_mrr/80,
    "retained_ARPA_growth_pct": 100*retained_arpa_growth,
})
~~~

So **ARPA 10→12,1739** trên **toàn bộ active accounts từng snapshot** với **ARPA 11→13,25** trên **cùng 80 retained accounts** để nhìn thấy khác biệt population. Cả hai hợp lệ nếu label rõ; không thay metric cohort cố định bằng cross-sectional mean rồi suy causal uplift.

## 14. Thực hành Python: kiểm tra tập trung expansion và các kịch bản

### 14.1. Doanh thu mở rộng đến từ nhóm nào?

~~~python
large_expand = accounts.loc[
    accounts["fixture_kind"].eq("expansion_large")
]
medium_expand = accounts.loc[
    accounts["fixture_kind"].eq("expansion_medium")
]

large_count = len(large_expand)
medium_count = len(medium_expand)
large_delta = float(large_expand["mrr_delta_m"].sum())
medium_delta = float(medium_expand["mrr_delta_m"].sum())
large_end_mrr = float(large_expand["mrr_close_m"].sum())

assert large_count == 15
assert medium_count == 10
assert np.isclose(large_delta, 180)
assert np.isclose(medium_delta, 40)
assert np.isclose(large_delta+medium_delta, exp_mrr)
assert np.isclose(large_delta/exp_mrr, 180/220)
assert np.isclose(large_end_mrr, 330)

print({
    "expanding_accounts": large_count+medium_count,
    "large_group_expansion_m": large_delta,
    "large_group_share_of_expansion_pct":
        100*large_delta/exp_mrr,
    "large_group_close_MRR_share_pct":
        100*large_end_mrr/closing_mrr,
})
~~~

**Cảnh báo diễn giải:** 180/220≈81,82% là **share of expansion movement**, không phải **share of closing MRR**. Closing MRR của nhóm lớn là 330/1120≈29,46%. Nhầm hai mẫu số có thể tạo báo cáo nói nhóm lớn chiếm hơn 80% toàn bộ doanh thu, một khẳng định sai.

### 14.2. Độ nhạy nếu expansion giảm

Tạo **các kịch bản giả định độc lập**, không sửa fixture account-level đã quan sát. Giữ nguyên:

- Opening MRR **1.000 m**.
- New+reactivation **60 m**.
- Churn+contraction **160 m**.
- Customer count cuối **92**.

Chỉ thay **total expansion amount** như một giả định để tìm ngưỡng:

~~~python
def scenario_from_expansion(expansion_m):
    if not np.isfinite(expansion_m) or expansion_m < 0:
        raise ValueError("Expansion must be nonnegative")
    close_m = (
        opening_mrr + expansion_m -
        contract_mrr - churn_mrr + new_mrr + react_mrr
    )
    nrr_scenario = (
        opening_mrr + expansion_m -
        contract_mrr - churn_mrr
    ) / opening_mrr
    return {
        "expansion_m": expansion_m,
        "closing_MRR_m": close_m,
        "MRR_growth_pct": 100*(close_m/opening_mrr-1),
        "NRR_pct": 100*nrr_scenario,
        "paid_accounts_end": closing_logos,
    }

scenario = pd.DataFrame([
    scenario_from_expansion(expansion_m)
    for expansion_m in [0, 100, 120, 160, 220]
])
print(scenario.to_string(index=False))

assert np.isclose(
    scenario_from_expansion(100)["closing_MRR_m"], 1000
)
assert np.isclose(
    scenario_from_expansion(120)["closing_MRR_m"], 1020
)
assert np.isclose(
    scenario_from_expansion(120)["NRR_pct"], 96
)
assert np.isclose(
    scenario_from_expansion(160)["NRR_pct"], 100
)
assert np.isclose(
    scenario_from_expansion(220)["closing_MRR_m"], 1120
)
~~~

Kỳ vọng:

| Expansion giả định | Closing MRR | MRR growth | NRR | Closing logos |
| --- | ---: | ---: | ---: | ---: |
| **0 m** | **900 m** | **−10%** | **84%** | **92** |
| **100 m** | **1.000 m** | **0%** | **94%** | **92** |
| **120 m** | **1.020 m** | **+2%** | **96%** | **92** |
| **160 m** | **1.060 m** | **+6%** | **100%** | **92** |
| **220 m** | **1.120 m** | **+12%** | **106%** | **92** |

### 14.3. Hai ngưỡng rất khác nhau

MRR toàn danh mục **không giảm** khi:

\[
M_{\mathrm{expansion}}
\ge M_{\mathrm{churn}}+M_{\mathrm{contraction}}
-M_{\mathrm{new}}-M_{\mathrm{react}}
=120+40-50-10
=\boxed{100\text{ m}}.
\]

NRR **không dưới 100%** khi:

\[
M_{\mathrm{expansion}}
\ge M_{\mathrm{churn}}+M_{\mathrm{contraction}}
=120+40
=\boxed{160\text{ m}}.
\]

Vì thế, **MRR tổng có thể tăng trong khi NRR dưới 100%** (ví dụ expansion 120m, MRR +2% nhưng NRR 96%) nhờ MRR từ new/reactivated accounts. Đây là một chẩn đoán quan trọng khi kết quả growth nhìn tốt nhưng nhóm khách hiện hữu đang co lại.

Các ngưỡng này là **đẳng thức accounting** với các component khác giữ cố định; không chứng minh chương trình upsell sẽ tạo chính xác một mức expansion. Muốn đánh giá causal tác động của upsell cần thiết kế randomization/holdout hoặc phương pháp nhân quả thích hợp.

### 14.4. MRR bridge như waterfall chart

~~~python
import matplotlib.pyplot as plt

changes = [
    ("New", new_mrr),
    ("React", react_mrr),
    ("Expansion", exp_mrr),
    ("Contraction", -contract_mrr),
    ("Churn", -churn_mrr),
]

labels = ["Opening"]
bottoms = [0.0]
heights = [opening_mrr]
running = opening_mrr

for label, change in changes:
    labels.append(label)
    if change >= 0:
        bottoms.append(running)
        heights.append(change)
    else:
        bottoms.append(running + change)
        heights.append(-change)
    running += change

assert np.isclose(running, closing_mrr)
labels.append("Closing")
bottoms.append(0.0)
heights.append(closing_mrr)

fig, ax = plt.subplots(figsize=(10, 5))
ax.bar(labels, heights, bottom=bottoms)
ax.set_ylabel("Normalized recurring MRR (triệu VND/tháng)")
ax.set_title(
    "MRR bridge: 1.000 lên 1.120 m dù paid accounts giảm"
)
ax.grid(axis="y", alpha=0.25)
ax.set_ylim(0, 1450)
plt.tight_layout()
plt.show()
~~~

**Không dùng waterfall MRR để vẽ dòng tiền hàng ngày.** Các thanh chuyển động là **net endpoint movements** và closing run-rate; không thể suy từ thứ tự vẽ rằng new xảy ra trước churn.

### 14.5. Data checks nên chạy trước khi tính KPI

~~~python
# Basic completeness and conservation checks.
assert accounts["account_id"].nunique() == len(accounts)
assert accounts["metric_version"].nunique() == 1
assert accounts["period"].nunique() == 1
assert np.isfinite(
    accounts[["mrr_open_m", "mrr_close_m"]]
).all().all()
assert accounts["opening_active"].eq(
    accounts["mrr_open_m"].gt(0)
).all()
assert accounts["closing_active"].eq(
    accounts["mrr_close_m"].gt(0)
).all()
assert np.isclose(
    accounts["mrr_delta_m"].sum(),
    accounts["mrr_close_m"].sum() -
    accounts["mrr_open_m"].sum()
)

# Endpoint movement categories partition the union of accounts.
assert accounts["movement"].isin(expected_counts).all()
assert len(accounts) == sum(expected_counts.values())

# Each opening account must be churned or retained.
retained_count = int(
    (accounts["opening_active"] &
     accounts["closing_active"]).sum()
)
assert retained_count == 80
assert opening_logos == retained_count + churned_logos

# Each closing account must be retained/new/reactivation.
assert closing_logos == (
    retained_count + new_logos + react_logos
)

print("Fixture arithmetic and grain checks: PASS")
~~~

Những kiểm tra này chỉ xác nhận **fixture nội tại nhất quán**. Trên sản phẩm thật cần thêm **source completeness, billing ledger reconciliation, late-arriving events, subscription-to-account mapping, multi-currency, refunds, consent và snapshot maturity**. Không phát biểu “quality PASS” chỉ vì sum trong pandas đúng nếu nguồn đầu vào thiếu accounts.

## 15. Thực hành R: tạo lại 112 accounts không cần Python

Các đoạn R sau dùng **base R**, có thể chạy độc lập với Python. Dữ liệu vẫn là **cùng fixture**, không phải một thí nghiệm khác. Chạy theo thứ tự trong một R session.

### 15.1. Mở rộng bảng ô đếm thành account-level

~~~r
cells <- data.frame(
  kind = c(
    "churn", "contraction",
    "expansion_large", "expansion_medium",
    "flat_regular", "flat_high", "new", "reactivation"
  ),
  n = c(20L, 10L, 15L, 10L, 40L, 5L, 8L, 4L),
  open_each_m = c(6, 15, 10, 10, 10, 16, 0, 0),
  close_each_m = c(0, 11, 22, 14, 10, 16, 6.25, 2.5),
  ever_paid_before_opening = c(
    TRUE, TRUE, TRUE, TRUE,
    TRUE, TRUE, FALSE, TRUE
  ),
  stringsAsFactors = FALSE
)

stopifnot(
  sum(cells$n) == 112L,
  all(cells$n > 0),
  all(cells$open_each_m >= 0),
  all(cells$close_each_m >= 0),
  sum(cells$n * cells$open_each_m) == 1000,
  sum(cells$n * cells$close_each_m) == 1120
)

accounts <- data.frame(
  account_id = sprintf("ACC-%04d", 1:112),
  fixture_kind = rep(cells$kind, times = cells$n),
  mrr_open_m = rep(cells$open_each_m, times = cells$n),
  mrr_close_m = rep(cells$close_each_m, times = cells$n),
  ever_paid_before_opening = rep(
    cells$ever_paid_before_opening, times = cells$n
  ),
  stringsAsFactors = FALSE
)
accounts$period <- "2026-10"
accounts$snapshot_open_utc <- as.POSIXct(
  "2026-10-01 00:00:00", tz = "UTC"
)
accounts$snapshot_close_utc <- as.POSIXct(
  "2026-11-01 00:00:00", tz = "UTC"
)
accounts$metric_version <- "DEMO-MRR-v1"

stopifnot(
  nrow(accounts) == 112L,
  !anyDuplicated(accounts$account_id),
  !anyNA(accounts),
  all(accounts$mrr_open_m >= 0),
  all(accounts$mrr_close_m >= 0),
  sum(accounts$mrr_open_m) == 1000,
  sum(accounts$mrr_close_m) == 1120
)
print(head(accounts, 8))
~~~

### 15.2. Phân loại chuyển động bằng quy tắc rõ ràng

~~~r
classify_movement <- function(open_m, close_m, ever_prior, eps=1e-9) {
  if (
    length(open_m) != 1L || length(close_m) != 1L ||
    !is.finite(open_m) || !is.finite(close_m) ||
    open_m < -eps || close_m < -eps ||
    is.na(ever_prior)
  ) {
    stop("Invalid account MRR or prior history")
  }
  if (open_m > eps && close_m <= eps) return("churn")
  if (open_m <= eps && close_m > eps) {
    return(if (ever_prior) "reactivation" else "new")
  }
  if (open_m > eps && close_m > eps) {
    delta <- close_m - open_m
    if (delta > eps) return("expansion")
    if (delta < -eps) return("contraction")
    return("flat")
  }
  "outside_endpoint_bridge"
}

accounts$movement <- mapply(
  classify_movement,
  accounts$mrr_open_m,
  accounts$mrr_close_m,
  accounts$ever_paid_before_opening,
  USE.NAMES = FALSE
)
accounts$opening_active <- accounts$mrr_open_m > 0
accounts$closing_active <- accounts$mrr_close_m > 0
accounts$delta_m <- (
  accounts$mrr_close_m - accounts$mrr_open_m
)

expected_counts <- c(
  churn = 20L,
  contraction = 10L,
  expansion = 25L,
  flat = 45L,
  new = 8L,
  reactivation = 4L
)
observed_counts <- table(accounts$movement)

stopifnot(
  all(names(expected_counts) %in% names(observed_counts)),
  all(as.integer(observed_counts[names(expected_counts)]) ==
        as.integer(expected_counts)),
  sum(accounts$opening_active) == 100L,
  sum(accounts$closing_active) == 92L,
  sum(accounts$delta_m) == 120
)
print(observed_counts)
~~~

**Không phân loại reactivation từ MRR đầu/cuối mà không có prior-history**: new và reactivated đều có shape 0→positive. Cần trạng thái từng trả phí trước kỳ để phân loại đúng.

### 15.3. Tổng hợp theo movement và đối soát

~~~r
by_movement <- aggregate(
  cbind(mrr_open_m, mrr_close_m, delta_m) ~ movement,
  data = accounts,
  FUN = sum
)
by_movement$n <- as.integer(
  observed_counts[by_movement$movement]
)

get_value <- function(movement_name, column) {
  row <- by_movement[
    by_movement$movement == movement_name, ,
    drop = FALSE
  ]
  stopifnot(nrow(row) == 1L)
  as.numeric(row[[column]][1])
}

expected <- list(
  churn = c(20,120,0,-120),
  contraction = c(10,150,110,-40),
  expansion = c(25,250,470,220),
  flat = c(45,480,480,0),
  new = c(8,0,50,50),
  reactivation = c(4,0,10,10)
)

for (key in names(expected)) {
  observed <- c(
    get_value(key, "n"),
    get_value(key, "mrr_open_m"),
    get_value(key, "mrr_close_m"),
    get_value(key, "delta_m")
  )
  stopifnot(all(abs(observed-expected[[key]]) < 1e-9))
}

stopifnot(
  sum(by_movement$n) == 112L,
  sum(by_movement$mrr_open_m) == 1000,
  sum(by_movement$mrr_close_m) == 1120,
  sum(by_movement$delta_m) == 120
)
print(by_movement)
~~~

**Thành phần tổng hợp:** churn −120, contraction −40, expansion +220, new +50, reactivation +10, flat 0. Không trộn count accounts với tiền triệu trong phép cộng.

## 16. Thực hành R: NRR, GRR, ARPA và độ nhạy

### 16.1. R tái tạo chính xác MRR và logo bridge

~~~r
opening_mrr <- sum(accounts$mrr_open_m)
closing_mrr <- sum(accounts$mrr_close_m)
opening_logos <- sum(accounts$opening_active)
closing_logos <- sum(accounts$closing_active)

new_mrr <- get_value("new", "mrr_close_m")
react_mrr <- get_value("reactivation", "mrr_close_m")
exp_mrr <- get_value("expansion", "delta_m")
contract_mrr <- -get_value("contraction", "delta_m")
churn_mrr <- -get_value("churn", "delta_m")

reconciled_end <- (
  opening_mrr + new_mrr + react_mrr + exp_mrr -
  contract_mrr - churn_mrr
)
churned_logos <- get_value("churn", "n")
new_logos <- get_value("new", "n")
react_logos <- get_value("reactivation", "n")
reconciled_logos <- (
  opening_logos-churned_logos+new_logos+react_logos
)

stopifnot(
  opening_mrr == 1000,
  abs(reconciled_end-1120) < 1e-9,
  abs(reconciled_end-closing_mrr) < 1e-9,
  opening_logos == 100L,
  reconciled_logos == 92L,
  reconciled_logos == closing_logos,
  new_mrr == 50,
  react_mrr == 10,
  exp_mrr == 220,
  contract_mrr == 40,
  churn_mrr == 120
)
print(c(
  opening_mrr = opening_mrr,
  new_mrr = new_mrr,
  react_mrr = react_mrr,
  expansion_mrr = exp_mrr,
  contraction_mrr = -contract_mrr,
  churn_mrr = -churn_mrr,
  closing_mrr = reconciled_end,
  opening_logos = opening_logos,
  closing_logos = reconciled_logos
))
~~~

### 16.2. Retention, logo churn và bình quân mỗi account

~~~r
opening_cohort_end_mrr <- (
  opening_mrr+exp_mrr-contract_mrr-churn_mrr
)
nrr <- opening_cohort_end_mrr/opening_mrr
grr <- (
  opening_mrr-contract_mrr-churn_mrr
)/opening_mrr
logo_churn <- churned_logos/opening_logos
logo_retention <- 1-logo_churn
net_logo_growth <- closing_logos/opening_logos-1
mrr_growth <- closing_mrr/opening_mrr-1

arpa_open_m <- opening_mrr/opening_logos
arpa_close_m <- closing_mrr/closing_logos
arpa_growth <- arpa_close_m/arpa_open_m-1

retained <- accounts[
  accounts$opening_active & accounts$closing_active,
]
stopifnot(nrow(retained) == 80L)
retained_open <- sum(retained$mrr_open_m)
retained_close <- sum(retained$mrr_close_m)
retained_arpa_growth <- retained_close/retained_open-1

stopifnot(
  opening_cohort_end_mrr == 1060,
  abs(nrr-1.06) < 1e-12,
  abs(grr-.84) < 1e-12,
  abs(logo_churn-.20) < 1e-12,
  abs(logo_retention-.80) < 1e-12,
  abs(net_logo_growth-(-.08)) < 1e-12,
  abs(mrr_growth-.12) < 1e-12,
  abs(arpa_open_m-10) < 1e-12,
  abs(arpa_close_m-1120/92) < 1e-12,
  abs(retained_open-880) < 1e-12,
  abs(retained_close-1060) < 1e-12,
  abs(retained_arpa_growth-(1060/880-1)) < 1e-12,
  abs(
    (closing_logos/opening_logos) *
    (arpa_close_m/arpa_open_m) -
    closing_mrr/opening_mrr
  ) < 1e-12
)
print(c(
  NRR_pct = 100*nrr,
  GRR_pct = 100*grr,
  logo_churn_pct = 100*logo_churn,
  logo_retention_pct = 100*logo_retention,
  net_logo_growth_pct = 100*net_logo_growth,
  MRR_growth_pct = 100*mrr_growth,
  opening_ARPA_m = arpa_open_m,
  closing_ARPA_m = arpa_close_m,
  ARPA_growth_pct = 100*arpa_growth,
  retained_ARPA_growth_pct = 100*retained_arpa_growth
))
~~~

NRR **106%**, GRR **84%**, gross logo churn **20%**, net logo growth **−8%**, total MRR growth **+12%**, ARPA growth **+21,739%**. Đây là **các KPI khác nhau**, không nên dùng một KPI để diễn giải toàn bộ.

### 16.3. Nhóm expansion lớn và độ nhạy

~~~r
big <- accounts[
  accounts$fixture_kind == "expansion_large",
]
small <- accounts[
  accounts$fixture_kind == "expansion_medium",
]
big_delta <- sum(big$delta_m)
small_delta <- sum(small$delta_m)
big_close <- sum(big$mrr_close_m)

stopifnot(
  nrow(big) == 15L,
  nrow(small) == 10L,
  big_delta == 180,
  small_delta == 40,
  big_delta+small_delta == exp_mrr,
  big_close == 330
)
print(c(
  big_expansion_share_pct = 100*big_delta/exp_mrr,
  big_closing_mrr_share_pct = 100*big_close/closing_mrr
))

scenario <- function(expansion_m) {
  stopifnot(length(expansion_m)==1L,
            is.finite(expansion_m), expansion_m >= 0)
  end_mrr <- (
    opening_mrr + expansion_m -
    contract_mrr - churn_mrr + new_mrr + react_mrr
  )
  nrr_s <- (
    opening_mrr + expansion_m -
    contract_mrr - churn_mrr
  )/opening_mrr
  c(
    expansion_m = expansion_m,
    closing_mrr_m = end_mrr,
    mrr_growth_pct = 100*(end_mrr/opening_mrr-1),
    nrr_pct = 100*nrr_s,
    closing_logos = closing_logos
  )
}

scenario_table <- t(vapply(
  c(0, 100, 120, 160, 220),
  scenario, numeric(5)
))
print(scenario_table)

stopifnot(
  abs(scenario(100)[["closing_mrr_m"]]-1000) < 1e-8,
  abs(scenario(120)[["nrr_pct"]]-96) < 1e-8,
  abs(scenario(160)[["nrr_pct"]]-100) < 1e-8,
  abs(scenario(220)[["closing_mrr_m"]]-1120) < 1e-8
)
~~~

**Trong sản phẩm thực**, nếu expansion bị ảnh hưởng bởi chương trình upsell, thay đổi chiến lược có thể đồng thời đổi **churn, contraction, acquisition và costs**. Kịch bản trên cố tình giữ các thành phần kia không đổi để tìm **điều kiện số học**, không phải dự báo nhân quả chắc chắn.

## 17. Thiết kế pipeline dữ liệu thuê bao để MRR bridge đáng tin

### 17.1. Các nguồn dữ liệu nên tách theo grain

| Bảng | Grain đề xuất | Ví dụ các field | Rủi ro nếu dùng sai |
| --- | --- | --- | --- |
| **accounts** | Một account | account_id, canonical_org_id | ID migration tạo churn/new giả |
| **subscriptions** | Một subscription/contract | subscription_id, account_id, plan_id, status | Một account có nhiều subscriptions |
| **subscription_items** | Một recurring line item/effective interval | item_id, amount, currency, cadence, seats | Double-count khi join invoice adjustments |
| **billing_events** | Một billing event | event_id, timestamp, before/after fields | Một upgrade có nhiều events/corrections |
| **invoices** | Một invoice | invoice_id, amount, billing_period | Annual billings không bằng MRR |
| **payment_events** | Một transaction/refund | payment_id, net paid, timestamp | Cash flow khác committed MRR |
| **monthly_account_mrr** | **Một account × snapshot** | account_id, asof, normalized_mrr | Grain để tính logo retention và MRR bridge |
| **paid_history** | Một historical paid interval hoặc first_paid_at | account_id, paid_from/to | Phân biệt new/reactivation |
| **product/plan taxonomy** | Một plan × version/effective interval | tier, recurring flag, price, entitlement | Chuyển plan có thể bị hiểu nhầm là growth |

**Không trực tiếp JOIN invoices × subscription_items × payment_events** rồi SUM mọi amount: một invoice có nhiều adjustments và nhiều payments có thể tạo **many-to-many fanout**. Phải tổng hợp **theo đúng nguồn/khóa** trước khi kết nối.

### 17.2. Metric contract tối thiểu

| Field | Câu hỏi phải xác nhận |
| --- | --- |
| **asof_timestamp** | Snapshot tại thời điểm nào; dùng UTC hay timezone kinh doanh? |
| **active_paid_policy** | Past-due, grace, pause, trial, cancellation effective date xử lý thế nào? |
| **customer_identity** | Logo là organization/account, household hay user? |
| **net_committed_mrr** | Recurring amount sau discount, credits/FX/taxes theo policy nào? |
| **billing_period_normalizer** | Monthly, annual, quarterly, custom contract term quy đổi ra tháng thế nào? |
| **multiple_subscription_policy** | Sum products cùng account ra một MRR account |
| **currency/fx_basis** | Reported VND hay constant currency? FX as-of nào? |
| **prior_paid_lookback** | Lịch sử trả phí đủ để phân loại reactivation? |
| **data_cutoff/watermark** | Đến ngày nào snapshot đã mature và billing events đã về đủ? |
| **version** | Metric, SQL, plan mappings và identities có thể tái lập không? |

Tài liệu chính thức nên có **metric owner** và lịch sử thay đổi. Hai đội cùng gọi “MRR” nhưng dùng net/gross, recurring/usage, grace hoặc FX khác sẽ cho kết quả khác mà không tự là pipeline bug.

### 17.3. Trình tự xây monthly_account_mrr an toàn

1. Chốt hai snapshot timestamps và cohort eligibility, không lẫn các tháng.
2. Từ subscription items effective at snapshot, chọn đúng **định kỳ hợp lệ**, loại nonrecurring theo metric contract.
3. Chuẩn hóa mỗi line về một tháng và currency thống nhất, áp recurring discounts hợp lệ.
4. Dedupe event/source version, kiểm tra effective date ranges không nhân đôi.
5. **Aggregate về account_id × asof**; không đếm subscriptions như logos.
6. Kiểm tra nguồn billing snapshot **complete**; absence mới được hiểu là inactive/zero theo contract.
7. Tạo union account IDs từ opening và closing snapshots.
8. Kết nối paid history trước opening để phân biệt **new/reactivation**.
9. Classify retained expansion/contraction/flat, churn, new, react.
10. Tạo summary cả **account count bridge và MRR bridge**, đối soát với source-of-truth snapshots.
11. Ghi **metric_version, data_cutoff, source_version**, FX và mapping versions trước khi publish.

Không loại các accounts churn khỏi tập phân tích để “tránh số 0”, vì điều đó phá vỡ opening-cohort denominator và làm NRR bị nâng giả.

## 18. SQL minh họa dựng account-level endpoint bridge

SQL sau là **mẫu logic gần chuẩn ANSI**, có thể cần thay syntax theo warehouse. **Điều kiện trước**: các snapshot đã được kiểm chứng đầy đủ và chỉ ghi account subscriptions active paid với normalized MRR hợp lệ; absence của một account trong snapshot đó được business contract xác nhận là MRR=0. Nếu chưa có điều kiện này, **không được tự COALESCE absent thành churn**.

### 18.1. Gộp nhiều subscriptions trên cùng account

~~~sql
WITH opening AS (
    SELECT
        account_id,
        SUM(normalized_mrr_vnd) / 1000000.0 AS open_mrr_m
    FROM recurring_subscription_snapshot
    WHERE snapshot_at_utc = TIMESTAMP '2026-10-01 00:00:00'
      AND active_paid_flag = 1
      AND recurring_eligible_flag = 1
    GROUP BY account_id
),
closing AS (
    SELECT
        account_id,
        SUM(normalized_mrr_vnd) / 1000000.0 AS close_mrr_m
    FROM recurring_subscription_snapshot
    WHERE snapshot_at_utc = TIMESTAMP '2026-11-01 00:00:00'
      AND active_paid_flag = 1
      AND recurring_eligible_flag = 1
    GROUP BY account_id
),
account_union AS (
    SELECT account_id FROM opening
    UNION
    SELECT account_id FROM closing
),
paid_before_open AS (
    SELECT DISTINCT account_id
    FROM paid_subscription_history
    WHERE first_paid_at_utc <
          TIMESTAMP '2026-10-01 00:00:00'
),
account_endpoint AS (
    SELECT
        a.account_id,
        COALESCE(o.open_mrr_m, 0) AS open_mrr_m,
        COALESCE(c.close_mrr_m, 0) AS close_mrr_m,
        CASE WHEN h.account_id IS NOT NULL
             THEN 1 ELSE 0 END AS prior_paid
    FROM account_union AS a
    LEFT JOIN opening AS o ON a.account_id = o.account_id
    LEFT JOIN closing AS c ON a.account_id = c.account_id
    LEFT JOIN paid_before_open AS h
      ON a.account_id = h.account_id
),
classified AS (
    SELECT
        account_id,
        open_mrr_m,
        close_mrr_m,
        close_mrr_m - open_mrr_m AS delta_mrr_m,
        CASE
            WHEN open_mrr_m > 0 AND close_mrr_m = 0
                THEN 'churn'
            WHEN open_mrr_m = 0 AND close_mrr_m > 0
                 AND prior_paid = 1
                THEN 'reactivation'
            WHEN open_mrr_m = 0 AND close_mrr_m > 0
                 AND prior_paid = 0
                THEN 'new'
            WHEN open_mrr_m > 0 AND close_mrr_m > open_mrr_m
                THEN 'expansion'
            WHEN open_mrr_m > 0 AND close_mrr_m < open_mrr_m
                 AND close_mrr_m > 0
                THEN 'contraction'
            WHEN open_mrr_m > 0 AND close_mrr_m = open_mrr_m
                THEN 'flat'
            ELSE 'needs_review'
        END AS movement
    FROM account_endpoint
)
SELECT
    movement,
    COUNT(*) AS accounts,
    SUM(open_mrr_m) AS opening_mrr_m,
    SUM(close_mrr_m) AS closing_mrr_m,
    SUM(delta_mrr_m) AS movement_mrr_m
FROM classified
GROUP BY movement
ORDER BY movement;
~~~

**Kỳ vọng fixture:** sáu nhóm **churn 20, contraction 10, expansion 25, flat 45, new 8, reactivation 4**. Opening MRR 1.000, closing 1.120, delta +120. Với tiền thật, nên lưu integer minor units/Decimal và dùng tolerance/rounding policy nhất quán; không so float tùy tiện bằng dấu bằng.

### 18.2. Kiểm tra uniqueness trước khi JOIN

~~~sql
SELECT snapshot_at_utc, subscription_id, COUNT(*) AS n
FROM recurring_subscription_snapshot
WHERE snapshot_at_utc IN (
    TIMESTAMP '2026-10-01 00:00:00',
    TIMESTAMP '2026-11-01 00:00:00'
)
GROUP BY snapshot_at_utc, subscription_id
HAVING COUNT(*) > 1;
~~~

**Cần 0 rows** với n>1 nếu mỗi subscription_id chỉ xuất hiện một lần tại snapshot. Nếu một subscription có nhiều line items, khóa kiểm tra phải là **subscription_item_id × snapshot**, không phải subscription_id; ví dụ SQL này giả định **một row/subscription/snapshot**. Sau đó kiểm tra aggregate **một row/account/snapshot**.

### 18.3. Reconcile trực tiếp với subscription ledger

~~~sql
SELECT
    snapshot_at_utc,
    COUNT(DISTINCT account_id) AS paid_accounts,
    SUM(normalized_mrr_vnd) / 1000000.0 AS total_mrr_m
FROM recurring_subscription_snapshot
WHERE snapshot_at_utc IN (
    TIMESTAMP '2026-10-01 00:00:00',
    TIMESTAMP '2026-11-01 00:00:00'
)
  AND active_paid_flag = 1
  AND recurring_eligible_flag = 1
GROUP BY snapshot_at_utc
ORDER BY snapshot_at_utc;
~~~

**Trong fixture**, tổng hợp này phải cho **100/1.000** ở opening, **92/1.120** ở closing. Không nên lấy kết quả của aggregate account bridge làm nguồn đối soát duy nhất cho chính nó; nên có **billing ledger snapshot độc lập hoặc financial source-of-truth** để xác minh.

### 18.4. Nếu muốn tính GRR/NRR trực tiếp theo opening cohort

Ở cấp account endpoint, chỉ lấy các IDs có **open_mrr_m > 0**:

- Opening cohort MRR sum = 1.000.
- Closing MRR của cùng IDs = 1.060.
- NRR = 1.060/1.000 = 106%.
- GRR không lấy expansion: trên từng opening account, tính \(\min(MRR_{open},MRR_{close})\), cộng lại chia opening total.

\[
\mathrm{GRR}
=\frac{
\sum_{i:MRR_{i,open}>0}
\min(MRR_{i,open}, MRR_{i,close})
}{
\sum_{i:MRR_{i,open}>0}MRR_{i,open}
}.
\]

Trong fixture, phần numerator = **840 m**:

- Churn accounts giữ 0.
- Contraction accounts giữ 110.
- Expansion accounts chỉ giữ base 250, không cộng phần tăng 220.
- Flat accounts giữ 480.

\[
0+110+250+480=\boxed{840\text{ m}}.
\]

Nếu báo GRR >100% vì dùng closing MRR của expansion accounts đầy đủ, đã **lẫn NRR với GRR**.

## 19. Trình bày kết quả cho lãnh đạo: một bảng scorecard có đủ hai chiều

### 19.1. Scorecard từ một kỳ đã khóa

| Metric | Giá trị | Diễn giải |
| --- | ---: | --- |
| **Opening paid logos** | **100** | Mẫu số cho logo churn và opening cohort |
| **Closing paid logos** | **92** | Paid accounts active ở closing snapshot |
| **Gross logo churn** | **20/100 = 20%** | Mất 20 accounts từ opening cohort |
| **New logos** | **8** | Lần đầu trả phí |
| **Reactivated logos** | **4** | Từng trả phí trước đó, inactive opening |
| **Net logo growth** | **−8%** | 100→92 |
| **Opening MRR** | **1.000 m VND/tháng** | Run-rate tại opening |
| **Closing MRR** | **1.120 m VND/tháng** | Run-rate tại closing |
| **Net MRR growth** | **+12%** | Chênh 120/1.000 |
| **Expansion MRR** | **+220 m** | Tăng ròng ở 25 retained accounts |
| **Contraction MRR** | **−40 m** | Giảm ròng ở 10 retained accounts |
| **Churn MRR** | **−120 m** | MRR opening của 20 churned accounts |
| **New/reactivation MRR** | **+50/+10 m** | Không cộng vào NRR |
| **GRR** | **84%** | Giữ base MRR trước expansion |
| **NRR/NDR** | **106%** | MRR của opening cohort sau expansion/contraction/churn |
| **Opening ARPA** | **10 m/account** | Opening MRR/opening paid logos |
| **Closing ARPA** | **≈12,174 m/account** | Closing MRR/closing paid logos |
| **ARPA growth** | **≈+21,74%** | Cross-sectional mean, có mix effects |
| **Share expansion từ 15 accounts lớn** | **≈81,82%** | 180/220, concentration risk |

Không nên chỉ gắn biểu tượng xanh cho MRR growth +12% và bỏ logo churn 20%, GRR 84%. Khi expansion tập trung, việc mất một hợp đồng lớn kỳ sau có thể thay đổi bức tranh nhanh.

### 19.2. Các biểu đồ bổ trợ hữu ích

1. **MRR waterfall** — opening, new, react, expansion, contraction, churn, closing (m VND).
2. **Logo bridge** — opening100, churn−20, new+8, react+4, closing92.
3. **NRR/GRR cohort chart** — cùng opening cohort, nhiều tháng tuổi subscription, cùng định nghĩa FX.
4. **Expansion concentration bars** — top accounts/tier segments; dùng aggregate và ngưỡng privacy.
5. **MRR by plan/product** — stacked changes, nhưng tránh trùng account count khi một account có nhiều sản phẩm.
6. **MRR vs cash/recognized revenue** — hai metric khác nhau, không nhầm đồng bộ.

Ghi **ngày as-of, currency, nguồn billing, metric version, đã đủ data maturity hay chưa**, không coi số “today” và “month-end locked” như cùng snapshot.

### 19.3. Đoạn executive summary mẫu

> “Trong dữ liệu thuê bao giả định tháng 10/2026, số tài khoản trả phí giảm từ **100 xuống 92 (−8%)**, do **20 tài khoản churn**, được bù một phần bởi **8 tài khoản mới và 4 tài khoản quay lại**. Tuy nhiên MRR tăng từ **1.000 lên 1.120 triệu VND/tháng (+12%)**. MRR bridge cho thấy **expansion +220 triệu** từ các tài khoản hiện hữu bù **churn −120 triệu** và **contraction −40 triệu**, còn **new +50 triệu và reactivation +10 triệu** đóng góp thêm. Vì thế **NRR của opening cohort là 106%**, song **GRR chỉ 84%** và gross logo churn **20%**: tăng doanh thu bình quân không đồng nghĩa giữ khách tốt. Khoảng **81,82% expansion đến từ 15 tài khoản**, cần theo dõi renewal, discounts, cost-to-serve và risk concentration. Đề nghị QA snapshot/FX, phân tích churn theo cohort/segment, xác minh nguyên nhân expansion trước khi dự báo hoặc phân bổ thêm nguồn lực upsell.”

**Điểm quan trọng:** Đoạn trên trình bày **số học quan sát được**, không tự gán tác động nhân quả “chương trình Sales/CS đã tạo toàn bộ 220 m expansion”. Kết luận causal cần đối chứng/thiết kế khác và chi phí chiến dịch.

### 19.4. Câu hỏi tiếp theo nên giao cho các nhóm

| Nhóm | Hành động kiểm tra |
| --- | --- |
| **Finance** | Reconcile committed MRR với invoices, deferred revenue, discounts, FX và realized margin |
| **Revenue Operations** | So hợp đồng, effective dates, price/plan changes, reactivations và renewals |
| **Customer Success** | Điều tra 20 churned logos và 10 contractions; ticket/usage/renewal cohorts |
| **Product** | Tách seat growth, tier upgrades, feature adoption, product mix; định nghĩa active paid |
| **Data Engineering** | Snapshot completeness, account identity, subscription dedup, history lookback, event maturity |
| **Analytics** | Bridge/customer cohorts, concentration, sensitivity, forecasting, measurement caveats |
| **Leadership** | Trade-off tăng MRR, giữ khách, profitability và rủi ro tập trung |

## 20. Điều gì cần điều tra khi MRR tăng nhưng số khách giảm?

### 20.1. Cây chẩn đoán 5 câu hỏi

**Câu 1 — Tổng tiền có thật tăng theo cùng policy?** Kiểm tra end snapshot hợp lệ, monthly normalizer, currency, recurring discount và one-off exclusions. Nếu có FX restatement hoặc missing prior snapshot, trước tiên sửa đo lường.

**Câu 2 — Tăng MRR đến từ opening cohort hay acquisitions?** Trong fixture **+60 m existing**, **+60 m new/react**. Nếu NRR <100%, customer retention value đang giảm và tổng MRR chỉ tăng vì acquisition — tình huống khác với NRR>100%.

**Câu 3 — Expansion do nâng cấp hay tăng giá?** Nếu 220 m chủ yếu từ chính sách tăng giá hoặc hết discount, hành vi khách hàng chưa chắc tăng; theo dõi churn/downgrade sau renewal.

**Câu 4 — Logos nào đang mất?** Churn rate 20% có thể tập trung ở gói thấp, cohort trial conversion, thị trường mới hoặc vấn đề onboarding. Không gọi đó là “không quan trọng” chỉ vì MRR churn 12%.

**Câu 5 — Contribution và cash có cải thiện?** Expansion tăng seats có thể làm tăng chi phí compute, support, refunds hoặc bad debt. MRR tăng không tự bằng lãi gộp hay tiền mặt tăng.

### 20.2. Chia theo cohort mà không làm sai NRR

Để hiểu xu hướng thực:

- Tạo **opening cohort cố định** của từng tháng và theo dõi MRR của cùng account IDs qua các tháng tuổi.
- Định nghĩa NRR theo cohort **opening snapshot**, không tái chọn chỉ accounts còn tồn tại ở từng kỳ (survivorship).
- Phân tách cohorts theo **plan ban đầu, signup month, sales channel, account size trước kỳ**, không phân khúc bằng giá trị phát sinh sau khi churn/upsell rồi gọi là nguyên nhân.
- Báo **sample n, opening MRR**, NRR, GRR, logo churn cùng confidence/variability nếu có sampling hoặc cần inference.

Với metric được tính trên **toàn bộ ledger** (census), số 106% là phép tính **deterministic theo dữ liệu và định nghĩa**; không cần p-value để kiểm tra đẳng thức. Nếu muốn dự báo tác động tương lai hoặc ước lượng nhân quả của một chiến dịch, khi đó mới cần phương pháp thống kê/causal tương ứng.

### 20.3. Rủi ro nếu tăng trưởng quá phụ thuộc khách lớn

Ở fixture, 15 expanded accounts tạo **180 m expansion**, đồng thời nắm **330 m closing MRR**. Một số kiểm tra:

1. Họ có renewal dates gần nhau không?
2. 22 m/account là hợp đồng đã ký hay usage-based estimate?
3. MRR có recurring discounts hết hạn hoặc price escalation nào?
4. Có free seats được đổi thành paid nhưng hợp đồng chưa có hiệu lực không?
5. Cost-to-serve, margin và support SLA có thay đổi?
6. Accounts cùng parent company có bị tách thành nhiều logo khiến tập trung bị đánh giá thấp?

Không chỉ dùng tỷ trọng expansion từ nhóm này để suy **customer lifetime value**; còn cần lịch sử retention, gross margin, discount, acquisition costs và term/renewal risk.

### 20.4. Tăng trưởng không phải causal attribution của upsell

Giả sử doanh nghiệp triển khai email upsell cho 25 accounts có expansion. Việc các accounts tăng MRR **không chứng minh email tạo ra +220 m**: họ có thể tự tăng seats khi sản xuất mở rộng, hoặc Sales chọn nhắm đúng khách vốn sẽ nâng cấp.

Muốn đo **incremental upsell impact**:

- Randomize eligible accounts trước chiến dịch thành **invitation/offer** và **no-offer holdout** hợp lệ.
- Định nghĩa outcome là **net MRR/account sau đủ horizon**, không chỉ click email.
- Theo dõi churn/contraction và **profit after incentive**.
- Không so “người mở email” với “người không mở” như nhóm ngẫu nhiên.
- Xử lý interference giữa accounts/các chính sách, sample size và test maturity.

**MRR bridge giải thích “điều gì đã thay đổi”**, còn thử nghiệm/causal design giải thích **“hành động nào gây ra thay đổi”**. Hai lớp bổ sung nhau, không thay thế nhau.

## 21. An toàn dữ liệu và quyền truy cập

Mặc dù MRR bridge chủ yếu dùng **account ID và normalized recurring amount**, dữ liệu billing có thể chứa tên khách hàng, thông tin hợp đồng, giá đặc biệt và thông tin thanh toán nhạy cảm. Nên:

- Chỉ đưa **account_id giả danh** và metric đã được phép vào bảng analytics.
- Không sao chép thẻ thanh toán, email, số điện thoại hoặc chi tiết invoice cá nhân khi không cần.
- Dùng role-based access cho enterprise contract terms, discounts và account-level MRR.
- Công bố **kết quả aggregate/cohort** với chính sách kiểm soát nhóm quá nhỏ để tránh suy ngược khách lớn.
- Đặt retention policy và audit lịch sử truy cập/exports.
- Bảo đảm identity join phù hợp privacy và consent policy, không dùng dữ liệu ngoài mục đích.

**Chất lượng đo lường không biện minh việc tiết lộ dữ liệu hợp đồng nhạy cảm.** Nếu không có quyền truy cập identity detail, có thể báo tỷ lệ mapping chưa xác định và xin approval thích hợp thay vì nối dữ liệu vượt phạm vi.

## 22. Những nhầm lẫn phổ biến về MRR và số khách

| Nhầm lẫn | Vì sao sai | Cách kiểm tra/giải thích |
| --- | --- | --- |
| **Số khách giảm thì MRR phải giảm** | ARPA có thể tăng do expansion hoặc thay đổi mix | MRR = logos × ARPA; lập MRR bridge |
| **NRR 106% có nghĩa số khách tăng 6%** | NRR đo MRR của opening cohort | Báo gross logo churn, net logo growth riêng |
| **MRR +12% nghĩa NRR 112%** | MRR growth có new/react MRR, NRR không | NRR106%, gross end/start112% |
| **NRR cộng mọi khách new** | New không thuộc opening cohort | Chỉ accounts active opening trong denominator |
| **Reactivate là new customer** | Có lịch sử trả phí | Tra prior-paid history; hai snapshots chưa đủ |
| **GRR 106%** | GRR không cộng expansion, thường ≤100% | GRR84%; numerator sum min(open,end) |
| **Logo churn bằng −8%** | −8% là net logo change, churn là mất 20/100 | Gross logo churn20%, net logos−8% |
| **20% logo churn bằng 20% MRR churn** | Accounts có size khác nhau | Logo churn20%, MRR churn12% |
| **Expansion 220m là 220m recognized revenue trong tháng** | MRR là stock/run-rate, recognized revenue là flow | Đối chiếu billing period/effective date |
| **120m annual invoice là 120m MRR** | Contract cần chuẩn hóa tháng | Annual 120m ⇒ 10m MRR |
| **Chuyển annual billing sang monthly là expansion** | Cadence đổi nhưng net rate có thể không đổi | So normalized recurring amount |
| **Nâng giá đồng nghĩa khách sử dụng nhiều hơn** | Price uplift khác adoption | Phân rã seat/tier/price/discount |
| **FX tăng là product-led expansion** | Contract USD giữ nguyên, VND translation tăng | Constant-currency MRR bridge |
| **Mọi coupon/credit là contraction** | One-time credit khác recurring discount | Metric contract recurring vs nonrecurring |
| **Mọi account thiếu cuối kỳ là churn** | Có thể ingestion bug hoặc identity migration | Validate snapshot completeness và crosswalk |
| **Account có hai subscriptions là hai logos** | Logo grain theo account | Sum MRR subscriptions trước khi COUNT |
| **Một subscription hủy nghĩa account churn** | Account có thể giữ gói khác | Account-level retained/contraction |
| **Đếm new/react trên số invoice** | Account có thể nhiều invoices | Account ID, prior paid history |
| **Loại churned accounts trước NRR** | Survivorship làm NRR cao giả | Giữ fixed opening cohort |
| **MRR ARPA tăng luôn vì upsell** | Churn account nhỏ cũng làm average tăng | So retained cohort và population mix |
| **Expansion 183% của net growth là lỗi** | Gross movements có offsets âm | Giải thích 220/120 vs 220/280 |
| **MRR +12% nghĩa doanh nghiệp có lãi hơn 12%** | Discount, support, CAC, bad debt, cloud costs | Kết hợp contribution/cash/recognized revenue |
| **NRR >100% chứng minh churn không đáng lo** | Logo churn20% và GRR84% vẫn đáng kể | Trình bày cả logo+GRR+NRR |
| **Expansion tập trung là retention toàn tập tốt** | Vài enterprise accounts có thể che churn SMB | Concentration/segment/cohort analysis |
| **Dùng user logins làm paid logo count** | User khác account, nhiều seats/account | Canonical paying account grain |
| **Giá trị 0 hoặc null luôn tương đương churn** | Null có thể là lỗi ingestion | Missingness diagnostics, mature snapshots |
| **Dùng data đang chảy cập nhật NRR của kỳ đã chốt** | Late changes có thể gây restatement không giải thích | Freeze snapshot, version, as-reported/restated |
| **So MRR ở hai FX rates rồi gọi là thực tăng** | Reported currency effect | Có bridge FX hoặc constant-currency |
| **Chạy p-value để chứng minh bridge = 120** | Đây là identity từ số liệu đã chốt | Arithmetic/data QA; statistical inference cho forecast/causal riêng |
| **Lấy 25 accounts upsell rồi khẳng định Sales gây +220m** | Upsell targeting có self-selection | Holdout/experiment phù hợp nếu hỏi causal |

## 23. Checklist trước khi công bố báo cáo

### 23.1. Định nghĩa và nguồn dữ liệu

- [ ] Có định nghĩa **MRR net normalized**, recurring/nonrecurring và trial/past-due/refund/discount policy.
- [ ] Có **cùng reporting currency**, FX basis và unit (VND, triệu VND/tháng).
- [ ] Snapshot opening/closing có timestamps UTC đúng và đủ maturity.
- [ ] Có account identity ổn định, product/subscription many-to-one mapping và policy accounts merge/split.
- [ ] Không đếm invoices, subscriptions, seats hoặc users thay **paid logos**.
- [ ] Có paid history đủ để tách **new** khỏi **reactivation**.
- [ ] Missing snapshot được xác minh khác inactive; không tự fill 0 khi source lỗi.
- [ ] Có source billing/Finance độc lập để reconcile normalized MRR totals.

### 23.2. Phân rã và số học

- [ ] Opening MRR **1.000 m** và 100 paid logos trong fixture.
- [ ] Closing MRR **1.120 m** và 92 paid logos.
- [ ] Logo bridge **100 − 20 + 8 + 4 = 92**.
- [ ] MRR bridge **1.000 + 50 + 10 + 220 − 40 − 120 = 1.120**.
- [ ] Opening cohort 100 logos, retained80, churned20; ending existing MRR **1.060 m**.
- [ ] New+react MRR **60 m** không bị đưa vào NRR.
- [ ] NRR **106%**; GRR **84%**; logo churn **20%**, logo retention **80%**, net logo growth **−8%**.
- [ ] Total MRR growth **+12%**; opening ARPA **10 m**, ending **≈12,174 m**, ARPA growth **≈21,74%**.
- [ ] Expansion +220m = large +180m, medium +40m; concentration share **≈81,82%**.
- [ ] Churn MRR loss **12% opening**, không đánh đồng logo churn 20%.
- [ ] NRR / GRR / logo churn có đúng mẫu số và giá trị không vượt miền hợp lý theo policy.
- [ ] Không có movement bị ghi hai lần theo account và product.

### 23.3. Thực tiễn và diễn giải

- [ ] Tách MRR với **billings, recognized revenue, collections, ARR**.
- [ ] Tách growth do price, seats, tiers, discount expiry và FX nếu dữ liệu có.
- [ ] Báo cả churn/contraction và expansion; không chỉ trình bày chỉ số đẹp.
- [ ] Khi ARPA tăng, kiểm tra cả mix/survivor effects.
- [ ] Có phân tích segment/cohort, enterprise concentration và renewal risk.
- [ ] Không đồng nhất gross revenue expansion với incremental **profit** hoặc tác động causal của Sales.
- [ ] Có guardrails về recurring discount, gross margin, bad debt và quality of revenue.
- [ ] Công bố data cutoff, metric_version, source_version và restatement status.
- [ ] Có người phụ trách xác nhận MRR contract cùng Finance/Revenue Ops/Product.
- [ ] Dữ liệu account-level MRR và điều khoản hợp đồng được quản lý theo **privacy/access policy**.

## 24. Bài tập thực hành

**Bài A–D** sử dụng đúng fixture chính: 100 logos đầu, 92 cuối, MRR đầu 1.000 m, cuối 1.120 m; churn 20 logos/−120 m, contraction 10 logos/−40 m, expansion 25 logos/+220 m, flat 45 logos, new8/+50 m và reactivated4/+10 m. **Bài E–H** là ca riêng, có số liệu độc lập; không cộng các ca này vào bảng 112 accounts.

### Bài A — Lập cả hai bridge, không trộn khách với MRR

1. Chứng minh customer count cuối kỳ bằng **opening−churn+new+reactivation**.
2. Chứng minh MRR cuối kỳ bằng sáu thành phần của waterfall.
3. Tính **net logo growth** và **MRR growth**.
4. Tính gross positive movements, gross negative movements và net MRR movement.
5. Vì sao 220/120≈183,33% không có nghĩa expansion tạo ra 183,33% toàn bộ closing MRR?
6. Phân biệt 112 account IDs có mặt trong union với 92 paid accounts cuối kỳ.

### Bài B — GRR, NRR và retention

1. Tính GRR của opening MRR 1.000m, churn120m, contraction40m.
2. Tính NRR khi thêm expansion220m.
3. Tính logo churn, logo retention và net logo growth.
4. Tính churned MRR share trên opening MRR.
5. Trong 20 churned accounts, opening MRR bình quân/account là bao nhiêu?
6. Vì sao NRR trên 100% vẫn có thể đi kèm logo churn cao?
7. Nếu ai đó tính NRR bằng cách cộng thêm new50m và react10m vào numerator, họ nhận tỷ lệ bao nhiêu và sai ở đâu?

### Bài C — ARPA, mix và nhóm khách còn lại

1. Tính opening ARPA và closing ARPA.
2. Tính % tăng ARPA.
3. Kiểm tra đẳng thức growth factor: logo factor × ARPA factor = MRR factor.
4. Có bao nhiêu retained accounts?
5. Tính opening và closing ARPA của **cùng retained 80 accounts**.
6. Giải thích vì sao thay đổi ARPA toàn bộ không phải ước lượng causal effect của chương trình upsell.
7. Tính MRR share cuối của 15 large expansion accounts nếu closing MRR nhóm là 330m.

### Bài D — Ngưỡng expansion để MRR hoặc NRR không giảm

Giữ opening MRR 1.000m, churn120m, contraction40m, new50m, reactivation10m. Chỉ thay tổng expansion \(E\).

1. Viết closing MRR theo \(E\).
2. Tìm \(E\) tối thiểu để closing MRR **bằng opening MRR**.
3. Tìm \(E\) tối thiểu để **NRR=100%**.
4. Nếu \(E=120m\), tính closing MRR, growth và NRR.
5. Nếu \(E=160m\), tính growth và NRR.
6. Khi \(E=220m\), giải thích nguồn +120m net growth.
7. Vì sao ngưỡng accounting không phải bằng chứng chương trình upsell sẽ tạo đúng \(E\)?

### Bài E — Hợp đồng trả năm và thay gói (ca độc lập)

Một account X trả trước hợp đồng **120 triệu VND/năm**. Từ đầu kỳ, X có **một** subscription recurring này; cuối kỳ đổi sang hợp đồng **144 triệu VND/năm** với cùng một tài khoản và không có gói khác.

1. Opening/closing normalized MRR của X là bao nhiêu?
2. X được phân loại **expansion hay new**? MRR movement là bao nhiêu?
3. Số paid logos đổi không?
4. Nếu X chỉ đổi từ trả năm 120m sang trả tháng 10m không đổi net rate, có expansion không?
5. Nếu còn khoản setup fee **8m một lần** trong tháng, có nên cộng vào MRR không?
6. MRR end khác cash collections và recognized revenue tháng ở điểm nào?

### Bài F — Nhiều subscriptions, migration và reactivation (ca độc lập)

Một account Y có hai subscriptions:

- Opening P=10m, Q=0m.
- Closing P=6m, Q=8m.

Một account Z có opening MRR=0 và closing MRR=3m, trước opening đã có ít nhất một kỳ trả phí. Một account W opening=0 và closing=5m, chưa từng trả phí. Một account K opening=7m và closing=0m, nhưng chỉ vì nguồn closing snapshot bị lỗi ingestion (trong billing thực K vẫn có recurring 7m).

1. Tính net account MRR movement của Y; phân loại account Y.
2. Nếu xem product-level P/Q riêng, mỗi product có movement gì?
3. Z và W thuộc loại nào?
4. K có được phân loại churn ngay không?
5. Chỉ dùng hai snapshot 0→3 của Z có đủ để gọi reactivation không?
6. Nếu business thật có thêm nhiều subscription IDs cho Y, cần aggregate về grain nào trước logo churn/NRR?

### Bài G — Tỷ giá và ARPA có thể gây hiểu nhầm (ca độc lập)

Một doanh nghiệp có 100 accounts đầu kỳ, tổng MRR 1.000m và 20 accounts có MRR 6m/account churn. Có new8 accounts tổng50m và react4 accounts tổng10m, nhưng **không có expansion hoặc contraction**.

1. Tính closing logo count và closing MRR.
2. Tính closing ARPA và mức thay đổi so với opening ARPA.
3. Có thể tuyên bố ARPA tăng là nhờ nâng gói không?
4. Một hợp đồng khác vẫn là 1.000 USD/tháng nhưng FX tăng từ 24.000 lên 25.000 VND/USD. Reported MRR VND thay đổi bao nhiêu? Có phải khách nâng gói không?
5. Nêu cách báo **constant-currency growth** và rủi ro nếu trộn FX translation với operational expansion.

### Bài H — Đánh giá một kết luận quản trị

Giám đốc trình bày:

> “Chỉ số NRR 106% cho thấy khách hàng ngày càng trung thành; giảm 8 logos không quan trọng. MRR tăng 12% nghĩa là doanh thu kế toán tháng 10 tăng đúng 120 triệu, nên lợi nhuận cũng tăng 12%. 25 account có expansion cho thấy chiến dịch email của Sales chắc chắn tạo 220 triệu tăng trưởng. Vì chỉ còn 92 khách cuối kỳ, chúng ta bỏ 20 churned accounts khỏi mẫu trước khi tính retention để tránh số 0. Không cần kiểm tra history hay FX, vì hai cột opening/closing đã đủ.”

1. Chỉ ra ít nhất **tám lỗi hoặc giả định chưa được kiểm chứng**.
2. Viết lại phần kết luận **không vượt quá dữ liệu**.
3. Đề xuất **năm data-quality checks** trước khi công bố.
4. Đề xuất ít nhất **ba metric** bổ sung để đánh giá mức độ bền vững và profitability.
5. Nếu muốn biết email Sales **gây ra** bao nhiêu MRR tăng thêm, cần thiết kế nào?
6. Nên xử lý account identities, prior paid history, contract prices và quyền truy cập ra sao?

### Tự đối chiếu

<details>
<summary>Đáp án và hướng dẫn</summary>

**Bài A.** Logo bridge \(100-20+8+4=\boxed{92}\); net logo growth \((92-100)/100=\boxed{-8\%}\). MRR bridge \(1000+50+10+220-40-120=\boxed{1120\text{ m}}\); MRR growth \((1120-1000)/1000=\boxed{+12\%}\). Gross positive changes \(50+10+220=\boxed{280\text{ m}}\); gross negative \(40+120=\boxed{160\text{ m}}\); net \(280-160=\boxed{120\text{ m}}\). \(220/120\approx183,33\%\) là expansion **so net delta**, không phải share of closing MRR. MRR expansion share of closing là \(220/1120\approx19,64\%\), một tỷ lệ **movement so stock** chỉ để so quy mô, không thay phần bridge. 112 IDs là union opening100 cộng 12 IDs không active opening nhưng active closing; nó bao gồm 20 churned accounts, nên khác closing active92.

**Bài B.** \(\mathrm{GRR}=(1000-120-40)/1000=\boxed{84\%}\). \(\mathrm{NRR}=(1000+220-120-40)/1000=\boxed{106\%}\). Gross logo churn \(20/100=\boxed{20\%}\); retention \(80/100=\boxed{80\%}\); net logo growth \(92/100-1=\boxed{-8\%}\). Churned MRR share \(120/1000=\boxed{12\%}\). Churned account MRR bình quân \(120/20=\boxed{6\text{ m}}\), thấp hơn overall opening ARPA 10m. NRR>100% vì expansion của retained accounts hơn bù mất MRR, không vì logos không churn. Cộng new50/react10 tạo \((1000+220-40-120+50+10)/1000=\boxed{112\%}\), nhưng **112% là closing MRR/opening MRR toàn danh mục**, không phải NRR opening cohort.

**Bài C.** Opening ARPA \(1000/100=\boxed{10\text{ m}}\), closing \(1120/92\approx\boxed{12,1739\text{ m}}\). Growth \(1120/92/10-1\approx\boxed{21,7391\%}\). Factor \(0,92\times1,2173913\approx1,12\). Retained logos \(100-20=\boxed{80}\). Opening MRR retained \(1000-120=880\), bình quân \(880/80=\boxed{11\text{ m}}\); closing retained MRR \(1060\), bình quân \(1060/80=\boxed{13,25\text{ m}}\), tăng \((13,25/11-1)\approx\boxed{20,45\%}\). Cross-sectional ARPA chịu ảnh hưởng cơ cấu và pricing; không chứng minh tác động causal của email/upsell. Large group share of closing MRR \(330/1120\approx\boxed{29,46\%}\).

**Bài D.** \(\mathrm{ClosingMRR}(E)=1000+E-120-40+50+10=\boxed{900+E}\). Để không giảm tổng MRR, \(E\ge\boxed{100\text{ m}}\). Để NRR \((1000+E-160)/1000\ge1\), cần \(E\ge\boxed{160\text{ m}}\). Với \(E=120\): closing \(1020\), MRR growth \(+2\%\), NRR \(96\%\). Với \(E=160\): closing \(1060\), growth \(+6\%\), NRR \(100\%\). Với \(E=220\): closing \(1120\), growth \(+12\%\), existing net \(220-120-40=\boxed{60\text{ m}}\), new+react \(\boxed{60\text{ m}}\). Đây là accounting sensitivity với other movements cố định, không phải forecast causal.

**Bài E.** Opening MRR \(120/12=\boxed{10\text{ m}}\), closing \(144/12=\boxed{12\text{ m}}\), account retained với **expansion +2m**; logos vẫn 1. Đổi 120m/year sang 10m/month **không tạo expansion** nếu net recurring rate thực bằng nhau. Setup fee 8m một lần không thuộc committed MRR. Cash có thể thu trước cả năm, recognized revenue phân bổ theo nghĩa vụ cung cấp dịch vụ và kỳ ghi nhận; closing MRR là run-rate 12m chứ không bằng invoice cash/recognized revenue month.

**Bài F.** Y account MRR opening \(10+0=10\) m, closing \(6+8=14\) m ⇒ **retained expansion +4m**. Ở product-level, P contraction **−4m**, Q expansion **+8m**, net company/account **+4m**. Z **reactivation** vì trước opening từng trả phí, W **new** vì chưa từng trả phí. K **không được coi churn** khi closing source bị thiếu/invalid; cần repair và giữ status unresolved tới khi billing fact xác thực. Hai snapshots 0→3 của Z không đủ phân biệt new/reactivation; phải dùng paid history. Nhiều subscriptions của Y cần aggregate MRR ở **account×snapshot** trước khi COUNT paid logos và tính NRR.

**Bài G.** Logos cuối \(100-20+8+4=\boxed{92}\); closing MRR \(1000-120+50+10=\boxed{940\text{ m}}\). ARPA cuối \(940/92\approx\boxed{10,2174\text{ m}}\), cao hơn 10m ban đầu \(\approx\boxed{2,17\%}\), dù total MRR giảm 6%. Không có expansion trong giả định; ARPA tăng do **low-MRR churned accounts làm thay đổi mix**. Contract USD 1.000/tháng: reported VND MRR từ 24m lên 25m, **+1m** chỉ do FX translation, không phải upgrade. Dùng cùng baseline FX trên cả hai snapshots hoặc tính theo contract currency trước, rồi báo riêng FX effect và operational movement.

**Bài H.** Lỗi: (1) NRR106% không chứng minh tất cả khách trung thành, vì logo churn20%/GRR84%; (2) net logo −8% không thay gross churn; (3) MRR stock không phải recognized revenue tháng; (4) MRR growth không phải profit growth; (5) expansion từ 25 accounts không chứng minh causal effect của email; (6) bỏ churned accounts tạo survivorship bias và NRR cao giả; (7) hai snapshots không biết new/react nếu thiếu history; (8) thiếu FX policy; (9) không xem discount/price changes; (10) không kiểm tra snapshot completeness/identity; (11) không xem tập trung expansion hoặc renewal risk; (12) không có contribution/cash data. Kết luận đúng phạm vi: “Logo count giảm 100→92 trong khi MRR 1.000→1.120m; expansion +220m bù churn−120m và contraction−40m, new/react +60m; NRR106%, GRR84%, logo churn20%; cần xác minh recurring net, dữ liệu nguồn và rủi ro.” QA: unique account/snapshot, full billing completeness, normalized recurring cadence, prior history, currency/FX/discount, effective dates, duplicate subscription items, GL reconciliation. Metrics bổ sung: gross margin/contribution per account, cash collection/bad debt, cohort retention/GRR, expansion concentration, discount expiry, renewal pipeline và forecast. Để ước lượng effect causal của email, randomize eligible accounts **trước campaign** vào nhóm nhận vs no-offer holdout phù hợp, đo **net MRR/account** cùng horizon và kiểm soát other policies/interference. Identity crosswalk, paid history, contract changes phải versioned; dùng quyền truy cập tối thiểu, tránh lộ giá/chi tiết khách nhạy cảm.

</details>

## 25. Ghi nhớ

- **MRR là giá trị recurring chuẩn hóa về tháng tại snapshot; logo count là số account trả phí**. Hai thước đo có thể đi ngược chiều.
- Trong fixture, **logos 100→92 (−8%)** nhưng **MRR 1.000→1.120 m VND/tháng (+12%)**.
- MRR bridge: **+50 new +10 reactivation +220 expansion −40 contraction −120 churn = +120 m**.
- Opening cohort có **NRR 106%** nhờ expansion bù losses, nhưng **GRR chỉ 84%** và **gross logo churn 20%**; tăng MRR không có nghĩa churn biến mất.
- **Net logo growth −8%** khác gross logo churn +20%; new/reactivated accounts không thuộc NRR denominator mở đầu.
- **ARPA 10→12,1739 m** tăng ≈21,74%, phần vì tăng giá trị retained accounts và phần vì **mix/survivorship**. ARPA tự nó không chứng minh upsell causal.
- **15/25 expanded accounts** tạo **180/220 m =81,82% expansion**, cho thấy cần theo dõi renewal/concentration risk.
- **MRR tổng không giảm khi expansion ≥100 m** trong giả định; **NRR≥100% chỉ khi expansion≥160 m**. Đây là các ngưỡng accounting, không phải dự báo chắc chắn.
- **Annual invoice, cash collection, recognized revenue, ARR và MRR** là khái niệm khác nhau; MRR annual contract 120m/12=10m chứ không phải 120m.
- **Account-level grain và identity** là nền tảng: một account nhiều subscriptions không thành nhiều logos; missing billing source không được tự gọi là churn.
- **Giữ snapshots, FX, recurring discount, plan migration, reactivation history, data cutoff và metric version** nhất quán trước khi tính GRR/NRR.
- MRR bridge giải thích **điều gì đã thay đổi**, không tự chứng minh **chiến dịch nào gây ra thay đổi** hay **lợi nhuận tăng tương ứng**.

Trước khi kết luận tình hình thuê bao tốt hơn hay xấu đi, hãy hỏi: **“MRR tăng nhờ ai và cơ chế nào, bao nhiêu khách thật sự rời đi, expansion có bù churn và contraction không, và các con số đó còn đúng sau khi kiểm tra giá, FX, hợp đồng, chất lượng dữ liệu và chi phí phục vụ không?”**











