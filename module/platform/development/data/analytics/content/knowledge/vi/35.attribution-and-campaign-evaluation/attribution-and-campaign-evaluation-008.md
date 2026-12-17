# Đánh giá hiệu quả tăng thêm bằng nhóm đối chứng không nhận ưu đãi

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **conversion được quy gán (attributed conversion)** với **conversion tăng thêm (incremental conversion)**, hiểu vì sao một chiến dịch có nhiều người dùng mã ưu đãi chưa chắc tạo ra nhiều khách hàng mới.
2. Nêu câu hỏi nhân quả bằng **potential outcomes**, xây dựng **treatment**, **no-offer control/holdout**, đối tượng đủ điều kiện, thời điểm phân bổ và chỉ số kết quả có cửa sổ quan sát.
3. Thiết kế **A/B test ưu đãi** theo nguyên tắc phân bổ ngẫu nhiên, tránh nhiễm chéo giữa nhóm, **sample ratio mismatch (SRM)**, can thiệp sau phân bổ và leakage.
4. Tính **conversion rate từng nhánh, absolute lift (điểm phần trăm), relative lift, incremental conversions** và khoảng bất định; phân biệt kết quả có ý nghĩa thống kê với quyết định có lợi nhuận.
5. Ước lượng **incremental contribution, chi phí giảm giá, vận hành, net incremental profit, break-even lift** cùng các giả định cần xác minh.
6. Phân tích **ITT (intention-to-treat)** khi một phần khách hàng được phân bổ ưu đãi không thực sự nhận hoặc sử dụng ưu đãi; hiểu vì sao so người dùng mã với người không dùng mã gây selection bias.
7. Xây dựng bộ dữ liệu giả định tự chứa và tính toán bằng **Python/pandas hoặc R**, có kiểm tra tổng số người, phân bổ, outcome, giá trị ưu đãi và sample ratio.
8. Thiết lập checklist trước khi ra quyết định **mở rộng, thử tiếp hoặc dừng** ưu đãi dựa trên hiệu quả tăng thêm, rủi ro, tác động dài hạn và các chỉ số bảo vệ.

Trong chương **Quy gán và đánh giá chiến dịch** của module **DATA_ANALYTICS**, người học thực hành chuyển câu hỏi kinh doanh thành kế hoạch phân tích, dùng **Python hoặc R** để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc, dự báo và đưa ra khuyến nghị có căn cứ. Ở bài này, câu hỏi cần trả lời là:

> **Nếu không gửi ưu đãi, khách hàng vẫn có thể tự đặt dịch vụ. Vậy ưu đãi thực sự tạo thêm bao nhiêu đơn, sau khi trừ chi phí giảm giá và vận hành?**

**Thông điệp trung tâm:** Một nhóm đối chứng được chọn **ngẫu nhiên và không nhận ưu đãi** giúp ước lượng **điều gì sẽ xảy ra nếu không có chương trình**. Dùng mã ưu đãi, nhấp email hoặc đến từ UTM chiến dịch chỉ cho biết một phần **hành trình được ghi nhận**; riêng chúng không chứng minh **hiệu quả tăng thêm**.

> **Phạm vi thực hành:** Mọi người dùng, số liệu đặt dịch vụ, đơn vị tiền và tình huống sản phẩm đều là **ví dụ giả định, do bài học tạo ra**, không phải dữ liệu thực tế hay mô tả một doanh nghiệp cụ thể. Không có tình huống thực hành riêng do Prime cung cấp. Những con số trong các bài tập ghi rõ khi là **ca độc lập**, không cộng lẫn vào bộ dữ liệu chính.

## 1. Đặt đúng câu hỏi: từ attribution đến incrementality

### 1.1. Attribution trả lời khác incrementality

Giả sử một khách hàng đã có ý định đặt chỗ, nhận ưu đãi 30.000 đồng và dùng mã khi thanh toán. Dashboard có thể ghi:

- Một đơn có **promo code redeemed**.
- Một đơn trong hành trình có **campaign touch**.
- Một đơn được **last-click/last-touch attribution** gán cho email hoặc kênh quảng cáo.

Nhưng chưa có căn cứ để khẳng định **không gửi ưu đãi thì đơn này sẽ không tồn tại**.

| Câu hỏi | Loại đo lường | Điều có thể suy ra |
| --- | --- | --- |
| “Bao nhiêu người dùng mã ưu đãi?” | **Redemption tracking** | Mức sử dụng mã; có thể gồm người vốn sẽ mua |
| “Bao nhiêu đơn được gán cho email/quảng cáo?” | **Attribution** | Phân bổ credit theo quy tắc đã định |
| “Nếu không gửi ưu đãi, bao nhiêu đơn sẽ vẫn phát sinh?” | **Causal counterfactual** | Cần nhóm đối chứng/thiết kế nhân quả |
| “Ưu đãi làm tăng bao nhiêu đơn?” | **Incrementality** | Chênh lệch outcome do được phân bổ chương trình |
| “Lợi nhuận tăng thêm sau chi phí?” | **Incremental economics** | Hiệu ứng × giá trị biên trừ chi phí tăng thêm |

**Ngộ nhận thường gặp:** “Có 140 lượt dùng mã ưu đãi, nên chiến dịch mang lại 140 đơn mới.” Điều này **không đúng** khi chưa biết bao nhiêu người trong 140 lượt đó vẫn sẽ mua mà không cần mã.

### 1.2. Potential outcomes và bài toán không quan sát được phản thực

Với khách hàng đủ điều kiện \(i\):

- \(Y_i(1)\): kết quả nếu **được phân bổ vào chính sách gửi ưu đãi**.
- \(Y_i(0)\): kết quả nếu **được phân bổ vào chính sách không gửi ưu đãi**.
- Trong bài, \(Y_i(a)\in\{0,1\}\) là **có ít nhất một đơn hoàn tất, hợp lệ trong 30 ngày** dưới chính sách \(a\).

Hiệu ứng nhân quả của người \(i\):

\[
\tau_i=Y_i(1)-Y_i(0).
\]

Một người không thể đồng thời trải nghiệm cả hai chính sách ở cùng thời điểm/điều kiện, nên không thể trực tiếp quan sát \(\tau_i\). Mục tiêu là hiệu ứng trung bình:

\[
\mathrm{ATE}=E[Y(1)-Y(0)]
\]

trên **quần thể đủ điều kiện đã xác định**. Khi phân bổ ngẫu nhiên, nhóm control cho phép ước lượng **tỷ lệ chuyển đổi phản thực trung bình** của nhóm treatment theo các giả định thí nghiệm.

Đơn vị được phân bổ ưu đãi là một **chính sách khả dụng**, không nhất thiết là người đó mở email, nhìn banner hay dùng mã. Vì thế **estimand chính** nên là **tác động của việc được phân bổ chương trình**, tức **intention-to-treat (ITT)**.

### 1.3. Tại sao không so “có dùng mã” với “không dùng mã”?

Người dùng mã có thể:

- Đã định mua và chủ động tìm mã trước khi trả tiền.
- Có nhu cầu gấp hơn hoặc giá trị đơn khác.
- Truy cập thường xuyên và vì thế dễ thấy mã hơn.
- Được hệ thống gửi thành công do có email/push hợp lệ.
- Phải hoàn tất thanh toán mới được tính là redeemed.

Nếu chỉ chọn người **đã redeem**, phần lớn họ đã vượt qua bước chuyển đổi. So với người không redeem sẽ tạo **selection bias**, thậm chí **conditioning on outcome**. Randomization không còn bảo vệ phép so khi ta lọc nhóm theo hành vi xảy ra **sau phân bổ**.

### 1.4. Mô hình kinh doanh quyết định outcome

Tùy sản phẩm, outcome có thể là:

- **E-commerce:** đơn đã thanh toán thành công, không hủy trong cửa sổ.
- **Marketplace:** booking hoàn tất, yêu cầu liên hệ hợp lệ, giao dịch đã xác nhận.
- **Subscription:** kích hoạt trả phí, subscription retained, incremental MRR hoặc contribution.
- **B2B:** account ký hợp đồng/đạt milestone, không coi nhiều user thuộc một account là quan sát độc lập.

Trong fixture chính, giả định sản phẩm có **đơn đặt dịch vụ trả phí**. Outcome là **mỗi khách hàng có ít nhất một đơn hoàn tất trong 30 ngày**. Để minh họa kinh tế đơn giản, **mỗi người chuyển đổi có đúng một đơn đủ điều kiện trong cửa sổ**, nên số đơn bằng số người chuyển đổi. Đây là **giả định riêng của fixture**, không được áp dụng mặc định cho dữ liệu thật có repeat orders.

## 2. Thiết kế no-offer holdout: điều gì phải giống nhau?

### 2.1. Định nghĩa treatment, control và eligibility

Ví dụ bắt đầu ngày **01/10/2026 00:00 UTC**, theo dõi đến hết cửa sổ 30 ngày \([01/10,31/10)\) nếu ký hiệu theo UTC và **30 ngày đúng nghĩa**. Để tránh mơ hồ: ngày 01/10 00:00 + 30 ngày = **31/10 00:00 UTC**; khi sản phẩm muốn bao trọn lịch tháng 10, phải dùng \([01/10,01/11)\) là **31 ngày**, không gọi đó là 30 ngày. Bài chọn **30×24 giờ kể từ phân bổ**, nên dùng mốc **31/10/2026 00:00 UTC** với tất cả khách hàng được phân bổ đúng 01/10 00:00.

| Thành phần | Hợp đồng trong fixture |
| --- | --- |
| **Population** | 2.000 khách hàng mới đủ điều kiện dùng ưu đãi, chưa được hưởng offer đó |
| **Randomization unit** | **customer_id**, một khách hàng được phân bổ đúng một lần |
| **Assignment** | 1.000 treatment và 1.000 no-offer control; tỷ lệ dự kiến 50:50 |
| **Treatment policy** | Được hệ thống bố trí gửi **ưu đãi 30.000 VND** khi đặt dịch vụ hợp lệ |
| **Control policy** | Không được gửi/hiển thị ưu đãi này; vẫn nhận dịch vụ và thông tin chuẩn |
| **Exposure/receipt** | Có thể không nhận được ưu đãi do lỗi gửi, nhưng **vẫn ở treatment** khi phân tích ITT |
| **Primary outcome** | Có ≥1 đơn hợp lệ đã hoàn tất trong 30 ngày, một cờ 0/1/customer |
| **Conversion opportunity** | Cửa sổ, điều kiện đơn và nguồn cung phải định nghĩa như nhau ở hai nhánh |
| **Secondary outcomes** | Contribution, chi phí offer, thời gian tới đặt, số đơn, refund/complaint |
| **Observation cutoff** | Sau khi cả hai nhánh đủ follow-up và có grace cho late events |
| **Control contamination** | Trong fixture là **0 khách control nhận offer**; production phải đo |
| **Analysis population** | **Tất cả 2.000 khách đã randomize hợp lệ**, không lọc theo nhận email hoặc redeem |
| **Analysis version** | DEMO-HOLDOUT-v1, giả định plan được chốt trước khi đọc outcome |

Không nên đưa vào danh sách eligible những người chỉ xuất hiện sau khi mở email, click campaign hoặc sử dụng mã. **Eligibility và allocation phải được xác định trước treatment**.

### 2.2. Nhóm đối chứng “không nhận ưu đãi” không có nghĩa không nhận dịch vụ

Control nên trải nghiệm **business as usual**: cùng nền tảng, tính năng cơ bản, chất lượng nguồn cung, hỗ trợ thiết yếu và các chính sách bắt buộc. Chỉ khác **offer cụ thể đang đánh giá**. Nếu treatment đồng thời nhận email, được xếp hạng ưu tiên, giảm phí và hỗ trợ riêng còn control không có gì tương tự, thí nghiệm đo **gói thay đổi tổng hợp**, không tách được riêng tác dụng của **30.000 VND giảm giá**.

Muốn tách **tác dụng của thông báo** khỏi **tác dụng của giá**, có thể cần thiết kế nhiều nhánh:

- Control: thông tin chung, không ưu đãi.
- Message-only: thông báo nhắc dịch vụ, không ưu đãi.
- Offer: thông báo và ưu đãi.

Tuy nhiên thiết kế nhiều nhánh thay đổi **power, estimands và multiple testing**, nên chỉ mở rộng khi câu hỏi cần thiết.

### 2.3. Randomization và SUTVA/interference

Phân bổ random ở **customer_id** chỉ hợp lệ nếu:

- Một người không tạo nhiều tài khoản để nhận nhiều biến thể.
- Hai khách trong cùng hộ/nhóm không chia sẻ mã ngoài dự kiến.
- Không có nguồn cung rất khan hiếm khiến ưu đãi của treatment lấy mất cơ hội booking của control.
- Team Marketing không “cứu” riêng những người chưa chuyển đổi trong treatment dựa trên trạng thái sau randomization.

Nếu nhiều users thuộc cùng account/hộ gia đình, có thể cần randomize theo **account/household**. Nếu marketplace có **supply interference** mạnh, cân nhắc **geo-cluster**, **market-level** hoặc **switchback/time-block design**, cùng phân tích theo đúng đơn vị độc lập. No-offer holdout không tự khắc phục interference.

### 2.4. Bảo toàn nhóm cố định và ngăn cross-over

Những điều kiện kỹ thuật cần khóa:

1. **Assignment cố định** qua đăng nhập, thiết bị, app/web và phiên.
2. **Control suppression** trên mọi hệ thống gửi offer, voucher, CRM, ads audience và landing page.
3. Quy tắc **không đổi nhóm** khi người dùng bỏ giỏ hoặc quay lại.
4. Lưu **assignment_at, assignment_version, eligibility, offer_delivery_at, redemption_at** dưới dạng event/time đúng.
5. Không xóa người không mở email, không phát sinh session, không redeem khỏi mẫu ITT.
6. Có cờ **control contamination** khi nhóm đối chứng vô tình nhận offer và **treatment delivery failure** khi nhóm treatment không nhận.
7. Nhất quán timezone, policy xử lý đơn được hoàn tiền/hủy và thời điểm đóng sổ.

### 2.5. Các mức độ đo lường phải được phân biệt

| Trường | Ý nghĩa | Khi tính ITT |
| --- | --- | --- |
| **assigned_treatment** | Phân bổ từ hệ thống randomization | **Tạo nhóm chính** |
| **offer_delivered** | Offer được gửi/hiển thị thành công | **Không dùng để loại người treatment** |
| **offer_opened/clicked** | Người dùng tương tác với offer | Outcome phụ/hành vi sau treatment |
| **promo_redeemed** | Mã áp dụng ở đơn hợp lệ | Chi phí/cơ chế, **không phải số đơn tăng thêm** |
| **converted_30d** | Có đơn hoàn tất hợp lệ trong 30 ngày | **Primary outcome** |
| **order_contribution_pre_offer** | Contribution của đơn trước ưu đãi | Thành phần kinh tế |
| **discount_cost** | Chi phí ưu đãi thực tế | Trừ khi tính incremental profit |

**Một người có thể được phân bổ treatment nhưng không nhận được thông báo, hoặc nhận offer nhưng không redeem mà vẫn mua.** Dữ liệu cần giữ các trạng thái đó.

## 3. Case study xuyên suốt: 2.000 khách, có nhóm không nhận ưu đãi

**Bối cảnh giả định:** Một nền tảng có chức năng đặt dịch vụ muốn thử ưu đãi **30.000 VND trên một đơn hợp lệ** cho khách mới. Một thí nghiệm đã được giả định thực hiện theo customer-level randomization, phân bổ 1.000 khách vào chính sách offer và 1.000 khách không nhận offer. Mọi khách được phân bổ tại cùng thời điểm bắt đầu; outcome theo dõi đủ 30 ngày và không có duplicate khách.

### 3.1. Dữ liệu theo nhánh phân bổ (chính)

| Chỉ số | Treatment — phân bổ offer | No-offer control | Tổng |
| --- | ---: | ---: | ---: |
| **Khách đã phân bổ** | **1.000** | **1.000** | **2.000** |
| **Offer được giao thành công** | **900** | **0** | **900** |
| **Không nhận được offer dù được phân bổ** | **100** | Không áp dụng | **100** |
| **Khách có ≥1 booking hoàn tất trong 30 ngày** | **160** | **120** | **280** |
| **Khách không chuyển đổi** | **840** | **880** | **1.720** |
| **Khách đổi mã ưu đãi trên đơn hoàn tất** | **140** | **0** | **140** |
| **Session/user-level?** | **Customer-level** | **Customer-level** | **Không trộn sessions** |

**Cần phân biệt:** 140 người đổi mã **không có nghĩa 140 conversion tăng thêm**. Mỗi người được phân bổ một lần; 100 người thuộc treatment không được giao ưu đãi vẫn giữ trong ITT.

### 3.2. Chi tiết để đối soát delivery và đặc tính baseline

Giả sử khách thuộc hai nhóm thiết bị đăng ký **mobile** và **web**; hai nhánh đều có 500 mobile và 500 web. Phân nhóm này được đo **trước phân bổ** để minh họa kiểm tra cân bằng, không có hàm ý thiết bị là nguyên nhân chuyển đổi.

| Nhánh | Device baseline | Offer delivered? | Redeemed/converted | Converted không redeem | Not converted | **Số khách** |
| --- | --- | --- | ---: | ---: | ---: | ---: |
| **Control** | Mobile | Không áp dụng | 0 | **50** | **450** | **500** |
| **Control** | Web | Không áp dụng | 0 | **70** | **430** | **500** |
| **Treatment** | Mobile | Có | **62** | **3** | **385** | **450** |
| **Treatment** | Mobile | Không | 0 | **5** | **45** | **50** |
| **Treatment** | Web | Có | **78** | **5** | **367** | **450** |
| **Treatment** | Web | Không | 0 | **7** | **43** | **50** |
| **Tổng** | | | **140** | **140** | **1.720** | **2.000** |

Trong cột **Redeemed/converted**, tất cả 140 người vừa hoàn tất đơn vừa redeem; số **Converted không redeem** của treatment là \(3+5+5+7=20\), control là \(50+70=120\). Tổng conversion \(140+140=280\).

Đối soát treatment:

\[
N_T=450+50+450+50=1000,
\]

\[
X_T=(62+3+5)+(78+5+7)=70+90=160.
\]

Đối soát control:

\[
N_C=500+500=1000,\qquad X_C=50+70=120.
\]

Đối soát delivery và redemption:

\[
N_{\mathrm{delivered},T}=450+450=900,\qquad
N_{\mathrm{redeemed},T}=62+78=140.
\]

**Giải thích cấu trúc:** Cột "converted không redeem" không chỉ chứa người không nhận offer; nó gồm cả **người nhận offer nhưng không dùng mã và vẫn mua**. Không nên xem tất cả chuyển đổi không redeem như một control group mới.

### 3.3. Tỷ lệ booking/conversion của hai nhánh

Với \(X\) là số khách có ít nhất một booking hoàn tất, \(N\) số khách đã randomize:

\[
\widehat p_T=\frac{160}{1000}=\boxed{16\%},
\qquad
\widehat p_C=\frac{120}{1000}=\boxed{12\%}.
\]

**Absolute ITT lift:**

\[
\widehat\Delta_{\mathrm{ITT}}
=\widehat p_T-\widehat p_C
=0{,}16-0{,}12
=\boxed{0{,}04=+4\text{ điểm phần trăm}}.
\]

**Relative lift so với control:**

\[
\widehat L_{\mathrm{relative}}
=\frac{\widehat p_T-\widehat p_C}{\widehat p_C}
=\frac{0{,}04}{0{,}12}
=\boxed{33{,}33\%}.
\]

**Không được nói “conversion tăng 33,33 điểm phần trăm”.** Đây là tăng **33,33% so với baseline 12%**, còn chênh tỷ lệ tuyệt đối là **4 điểm phần trăm**. Cũng không được nhầm uplift 33,33% với xác suất convert của treatment là 33,33% — treatment thực tế có conversion rate **16%**.

### 3.4. Incremental conversions

Số đơn tăng thêm ước lượng cho quy mô **1.000 khách treatment**:

\[
\widehat{\mathrm{IncrementalConversions}}
=N_T(\widehat p_T-\widehat p_C)
=1000\times0{,}04
=\boxed{40\text{ đơn tăng thêm}}.
\]

Nhóm control có 120 conversions **thực sự quan sát được**; nó đại diện cho mức conversion **dự kiến sẽ xảy ra ở 1.000 khách treatment** nếu không gửi offer, **không phải** 120 đơn được “sao chép” từ các khách control cụ thể sang treatment.

### 3.5. 140 redemptions có nghĩa gì?

Trong fixture:

- **140** người treatment dùng mã và đặt thành công.
- **160** người treatment đặt thành công.
- **120** người control đặt thành công mà không nhận mã.
- **Ước lượng phần tăng thêm do chính sách offer** là **40**, không phải 140.

Không thể từ dữ liệu này xác định **chính xác** đơn nào trong 140 lượt redeemed là đơn “chỉ tồn tại vì mã”, vì phản thực của từng cá nhân không quan sát được. Tỷ số \(40/140\approx28{,}57\%\) chỉ là **incremental bookings ước lượng chia cho redemption bookings**, một tỷ lệ mô tả ở cấp aggregate theo các giả định; **không phải xác suất posterior mỗi đơn redeemed là tăng thêm**, không phải một công thức phân bổ cá nhân.

**Một lời tóm tắt phù hợp:** “Chương trình có 140 lượt dùng mã, nhưng chênh lệch đặt dịch vụ theo phân bổ ngẫu nhiên tương ứng khoảng 40 booking tăng thêm trong 1.000 khách được phân bổ ưu đãi.” Điều này cần kèm uncertainty và giới hạn thiết kế trước khi coi như tác động chắc chắn.

## 4. Phân tích ITT khi người được phân bổ không nhận offer

Việc được phân bổ ưu đãi nhưng không thực sự nhận/tuân thủ treatment được gọi là **noncompliance** (không tuân thủ phân bổ ở cấp nhận can thiệp). Nó không nhất thiết là lỗi của khách hàng: trong bối cảnh này có thể do delivery failure hoặc điều kiện liên hệ, và phải được đo đúng để không làm hỏng ITT.

### 4.1. ITT trả lời điều gì?

Ở nhánh treatment, **900/1.000** khách được giao offer; **100 người không nhận** do delivery failure giả định. Để đo tác dụng của **chính sách triển khai hệ thống** như nó hoạt động thực, primary effect vẫn là:

\[
\widehat\Delta_{\mathrm{ITT}}
=\frac{160}{1000}-\frac{120}{1000}
=\boxed{+4\text{ pp}}.
\]

Nếu xóa 100 khách không được giao ưu đãi, bạn đã **lọc theo một biến sau randomization**. Phân bố những người delivery success có thể khác với delivery failure về thiết bị, consent, mức độ hoạt động hoặc khả năng đặt dịch vụ. Khi đó so 900 với 1.000 control **không còn là so sánh random được bảo vệ mặc định**.

### 4.2. Phép so “received offer” dễ gây nhầm

Trong bảng chi tiết:

\[
\mathrm{DeliveredGroupCVR}=\frac{148}{900}
\approx\boxed{16{,}44\%}.
\]

Và:

\[
\mathrm{NotDeliveredInTreatmentCVR}=\frac{12}{100}
=\boxed{12\%}.
\]

Phép tính ngây thơ:

\[
148/900-120/1000\approx4{,}44\text{ pp}
\]

**không phải ITT** và không có đảm bảo là hiệu ứng trung bình của **việc thực sự nhận offer**. Nó chỉ là một association chọn trên delivery status; **non-delivery có thể không ngẫu nhiên**, như người chặn thông báo hay sai địa chỉ email.

### 4.3. Không so nhóm redeemed với nhóm không redeemed

Trong fixture, **140/140 người redeemed đều đã booking** theo định nghĩa mã áp dụng trên booking hoàn tất. Nếu báo **“tỷ lệ booking của nhóm redeem=100%”**, đó là **hệ quả của định nghĩa redemption**, không phải bằng chứng tác dụng của mã mạnh hơn 100%-12%=88 pp.

Phân tích “as-treated”, “per-protocol” hoặc “exposed” có thể dùng **để hiểu cơ chế/operations**, nhưng cần phương pháp nhân quả và giả định bổ sung nếu muốn gán ý nghĩa effect.

### 4.4. CACE/LATE không phải shortcut cho mọi chương trình

Đôi khi, với giả định mạnh về:

- **Randomized encouragement/assignment**.
- **Monotonicity** (không có defiers theo định nghĩa nhận offer).
- **Exclusion restriction** (assignment chỉ ảnh hưởng outcome qua nhận offer).
- **First-stage** đủ mạnh, đo receipt chính xác.
- **No interference**, không bị contamination hoặc attrition khác biệt.

người ta dùng **instrumental variable/encouragement design** để ước lượng **complier average causal effect (CACE/LATE)**. Nhưng việc **được phân bổ offer** có thể làm thay đổi nhận biết chiến dịch, chăm sóc khách hàng hoặc hành vi ngay cả khi delivery log không xác nhận, nên **exclusion restriction có thể không đúng**. Không dùng công thức \(\mathrm{ITT}/0{,}9\) rồi trình bày như “hiệu ứng đã hiệu chỉnh chắc chắn” nếu chưa biện minh giả định. **ITT phải luôn được báo chính** cho chính sách phân bổ.

### 4.5. Hai cách diễn giải khác nhau có thể đúng cùng lúc

- **Hiệu quả chính sách hiện tại:** Offer assignment uplift khoảng +4 pp trên tất cả người được phân bổ, gồm delivery failure.
- **Chất lượng vận hành:** Delivery success 900/1.000=90%; 100 người treatment không nhận offer là vấn đề instrumentation/operations cần khắc phục.

Nếu sửa delivery success từ 90% lên 100%, **tác động của chính sách có thể thay đổi**, nhưng không được suy đơn giản sẽ tăng tương ứng 10/90 lần. Cần thử nghiệm hoặc mô hình tuân thủ có cơ sở.

## 5. Ý nghĩa thống kê và khoảng bất định

### 5.1. Chênh lệch 4 pp có thể do biến động mẫu?

Giả sử thí nghiệm randomize customer độc lập, không interference đáng kể, outcome Bernoulli được quan sát đầy đủ, không peeking tùy tiện, không cluster dependence và không có thay đổi định nghĩa. Với hai tỷ lệ quan sát:

\[
\widehat\Delta=0{,}16-0{,}12=0{,}04.
\]

Một **xấp xỉ Wald không gộp** cho sai số chuẩn chênh hai tỷ lệ:

\[
\widehat{\mathrm{SE}}(\widehat\Delta)
=\sqrt{
\frac{\widehat p_T(1-\widehat p_T)}{N_T}
+
\frac{\widehat p_C(1-\widehat p_C)}{N_C}
}.
\]

Thế số:

\[
\widehat{\mathrm{SE}}
=\sqrt{\frac{0{,}16(0{,}84)}{1000}
+\frac{0{,}12(0{,}88)}{1000}}
=\sqrt{0{,}00024}
\approx\boxed{0{,}01549}.
\]

Khoảng 95% minh họa theo normal approximation:

\[
\widehat\Delta\pm1{,}96\widehat{\mathrm{SE}}
=0{,}04\pm0{,}03036
\approx\boxed{[0{,}0096;\;0{,}0704]}.
\]

Tương đương khoảng **+0,96 đến +7,04 điểm phần trăm**. Với giả định và xấp xỉ trên, khoảng không chứa 0; z-value minh họa \(0{,}04/0{,}01549\approx2{,}58\), p hai phía gần **0,01**. Những con số này **không chứng minh hiệu ứng cố định ở +4 pp**, cũng không loại bỏ vấn đề thiết kế.

**Quan trọng:** Wald interval là cách tính đơn giản để người học thực hành; trong báo cáo chuyên môn có thể ưu tiên **Newcombe/Wilson, randomization inference, regression adjustment/CUPED, stratified/cluster-robust methods** theo thiết kế và estimand. Nếu randomize theo geo/account clusters, dùng công thức Bernoulli theo 2.000 user có thể **đánh giá sai SE**; phải tính theo đơn vị randomization và cấu trúc phụ thuộc.

### 5.2. Không hiểu CI theo nghĩa “95% xác suất hiệu ứng thật nằm trong khoảng”

Trong frequentist inference, nếu lặp lại quy trình lấy mẫu/thí nghiệm phù hợp nhiều lần, **khoảng được xây theo một quy trình có coverage khoảng 95%** dưới các giả định. Không thể diễn giải một khoảng cụ thể là phân phối xác suất trực tiếp trên tham số nếu không có mô hình Bayes.

Đọc đúng hơn: “Ước lượng +4 pp, khoảng tin cậy xấp xỉ 95% cho chênh lệch tỷ lệ từ +0,96 đến +7,04 pp, có điều kiện trên thiết kế và phương pháp tính.”

### 5.3. Có ý nghĩa thống kê nhưng có chắc có lợi nhuận?

**Không.** Lift +4 pp có thể đủ vượt 0 theo CI nhưng chưa chắc vượt **mức lift tối thiểu cần có để bù chi phí**. Ngược lại, p>0,05 không chứng minh tác động bằng 0; có thể nghiên cứu thiếu power. Quyết định nên xét:

- **Hiệu ứng kinh tế tối thiểu (break-even/MDE kinh doanh)**.
- **Khoảng bất định** đối với mức break-even.
- **Chi phí và margin thực**, không chỉ bookings.
- Guardrails: chất lượng đơn, cancellation/refund, fraud, dịch vụ bị quá tải, khách chờ.
- Khả năng mở rộng và ảnh hưởng dài hạn.

Một kiểm định H0: lift=0 không phải tiêu chuẩn duy nhất để quyết định. Nếu cần bằng chứng lợi nhuận dương ở mức tin cậy đã chốt, nên thiết kế estimand **incremental net profit** và uncertainty tương ứng ngay từ đầu.

### 5.4. Dừng thí nghiệm theo lịch, không dừng khi “thấy đẹp”

Nếu người phân tích mở dashboard hằng ngày và dừng ngay khi p<0,05, error rate có thể bị thổi phồng. Nên:

1. **Pre-register** primary outcome, horizons, hypotheses, alpha và target sample size/power.
2. Chỉ đọc **SRM, event coverage, guardrails an toàn** trong quá trình chạy theo policy.
3. Định trước **thời điểm khóa data**, maturity và cách xử lý late conversion.
4. Nếu cần nhìn kết quả lặp lại, dùng **group-sequential/alpha spending hoặc anytime-valid inference** được thiết kế trước.
5. Không đổi outcome từ booking sang click, không gộp nhóm mới hoặc chọn subgroup có p nhỏ nhất để “cứu” thí nghiệm.

## 6. Ước lượng lợi ích tăng thêm sau chi phí ưu đãi

### 6.1. Không chỉ đếm đơn; phải tính contribution ở đúng kỳ

Giả định bổ sung **chỉ dành cho fixture**, với đơn vị **VND**:

| Thành phần kinh tế | Giá trị giả định | Ý nghĩa |
| --- | ---: | --- |
| **Contribution mỗi booking hợp lệ trước ưu đãi** | **200.000 VND/booking** | Sau chi phí biến đổi thông thường, **trước chi phí riêng của offer** |
| **Số booking tăng thêm ước lượng** | **40 booking** | Từ ITT lift × 1.000 khách treatment |
| **Voucher/discount trên mỗi đơn redeemed** | **30.000 VND** | Chi phí do chương trình tài trợ, không phải giá niêm yết |
| **Số redeemed booking** | **140** | Bao gồm người có thể vẫn mua nếu không có offer |
| **Chi phí vận hành tăng thêm** | **800.000 VND** | Giả định tổng chi phí tăng thêm của chương trình cho nhánh treatment |
| **Chi phí quảng cáo/sản phẩm khác** | **0 VND trong fixture** | Không khẳng định chiến dịch thực tế miễn phí; thiếu thì phải bổ sung |
| **Refund, chargeback, fraud, spillover** | **0 trong fixture** | Dữ liệu thật cần xử lý và sensitivity |
| **Số đơn/người chuyển đổi** | **1** | Giả định để đổi uplift user sang order count |

Giả định margin **200.000 VND/booking** phải được Finance xác nhận nếu dùng thực tế. Nếu đó chỉ là **doanh thu gộp hoặc GMV**, không thể gọi nó là contribution và không được dùng trong tính net profit mà không trừ chi phí biến đổi.

### 6.2. Incremental contribution trước offer

\[
\widehat{\mathrm{IncrementalContributionBeforeOffer}}
=40\times200.000
=\boxed{8.000.000\ \mathrm{VND}}.
\]

### 6.3. Tổng chi phí giảm giá và vận hành

Giảm giá được cấp cho **mọi đơn redeem**, không chỉ các đơn “thực sự tăng thêm” mà ta không quan sát được ở từng khách:

\[
\mathrm{DiscountCost}
=140\times30.000
=\boxed{4.200.000\ \mathrm{VND}}.
\]

Tổng chi phí chương trình tăng thêm:

\[
\mathrm{CampaignCost}
=4.200.000+800.000
=\boxed{5.000.000\ \mathrm{VND}}.
\]

**Bẫy nghiêm trọng:** Chỉ tính discount cost \(40\times30.000=1.200.000\) sẽ bỏ chi phí giảm giá của những người **vốn sẽ mua dù không có offer**. Với voucher, đây có thể là phần **cannibalization/subsidy** lớn nhất.

### 6.4. Net incremental profit và tỷ số đóng góp

Trong fixture:

\[
\widehat{\mathrm{NetIncrementalProfit}}
=8.000.000-5.000.000
=\boxed{3.000.000\ \mathrm{VND}}.
\]

**Ước lượng incremental cost per extra booking:**

\[
\mathrm{iCPA}
=\frac{5.000.000}{40}
=\boxed{125.000\ \mathrm{VND/booking\ tăng\ thêm}}.
\]

**Tỷ lệ lợi nhuận tăng thêm trên chi phí campaign** (một định nghĩa ROI minh họa):

\[
\mathrm{IncrementalROI}
=\frac{3.000.000}{5.000.000}
=\boxed{60\%}.
\]

Hoặc **incremental contribution/campaign cost = 8/5 = 1,6 lần**. Đây không phải **gross ROAS**, và không nên gọi “ROAS 160%” khi numerator là **contribution**, không phải **doanh thu quảng cáo được quy gán**. Ghi rõ định nghĩa nếu dashboard gọi đây là incremental ROIC/ROI.

**Không nhầm iCPA và CAC của khách hàng mới:** primary outcome là **booking converter**, không phải **new customer acquisition** nếu eligibility/mục tiêu không xác định người mua lần đầu. iCPA ở đây là **chi phí trên mỗi booking tăng thêm**, không chắc là chi phí để thu hút một khách hàng mới.

### 6.5. Mức lift hòa vốn

Để net incremental profit không âm, giả định contribution và costs cố định như trên:

\[
N_T\,\Delta_{\mathrm{break-even}}\,
\mathrm{CMPerBooking}
=\mathrm{CampaignCost}.
\]

Suy ra:

\[
\Delta_{\mathrm{break-even}}
=\frac{5.000.000}{1000\times200.000}
=\boxed{0{,}025=2{,}5\text{ điểm phần trăm}}.
\]

Tức chương trình cần ít nhất **25 booking tăng thêm/1.000 khách được phân bổ** để hòa vốn theo giả định fixture. Ước lượng +4 pp (40 đơn) vượt ngưỡng điểm ước lượng, nhưng **lower bound CI khoảng +0,96 pp thấp hơn 2,5 pp**.

**Điều được phép kết luận:** “Điểm ước lượng lợi nhuận tăng thêm là dương, nhưng độ bất định của lift vẫn cho phép kịch bản không hòa vốn.” **Điều chưa được phép kết luận:** “Đã chắc chắn có ROI dương 60% trong quần thể.”

### 6.6. Minh họa bất định về lợi nhuận — chỉ giữ costs cố định

Dùng khoảng hiệu ứng xấp xỉ **[0,0096; 0,0704]** và giả định **contribution/booking và toàn bộ cost chính xác, cố định**:

\[
\mathrm{Profit}_{\mathrm{low}}
\approx1000\times0{,}0096\times200.000-5.000.000
\approx-3{,}08\text{ triệu VND},
\]

\[
\mathrm{Profit}_{\mathrm{high}}
\approx1000\times0{,}0704\times200.000-5.000.000
\approx9{,}08\text{ triệu VND}.
\]

Đây là một **biến đổi minh họa của CI cho lift với giả định chi phí cố định**, **không phải CI đầy đủ của lợi nhuận thực** vì chưa mô hình hóa uncertainty của margin, redemption cost, fraud, chi phí vận hành, thay đổi sản phẩm và tương quan giữa các đại lượng. Nếu quyết định ngân sách phụ thuộc profit, nên đo **contribution trực tiếp từng customer** và xây estimation/CI cho profit ITT phù hợp.

### 6.7. Khi khách có nhiều đơn, phân tích phải thay đổi

Fixture giả định mỗi converter có đúng một đơn. Với doanh nghiệp thật, nên tách:

- **Unique buyer conversion rate**: số khách có ≥1 đơn / khách được phân bổ.
- **Number of orders per randomized customer**: kể cả repeat orders.
- **Gross/Net revenue per randomized customer**.
- **Contribution per randomized customer**, bao gồm discount/refunds/cancellations.
- **Long-term LTV/retention** nếu thời gian đủ trưởng thành.

Ví dụ ưu đãi khiến 10 khách vốn đã mua chuyển từ 2 đơn mỗi người sang 1 đơn lớn, thì unique buyer CVR có thể không phản ánh đầy đủ tác động contribution. Không quy mọi biến thiên kinh tế chỉ bằng \(N\times\Delta_{\mathrm{buyer\ rate}}\) khi số đơn/người hoặc margin mix khác theo treatment.

## 7. Sample size, power và thời gian theo dõi

### 7.1. Định nghĩa hiệu ứng cần phát hiện trước thí nghiệm

Giả sử baseline từ dữ liệu trước đó khoảng **12%** và nhóm phân tích muốn phát hiện lift **+4 pp** (treatment giả định **16%**), với:

- Kiểm định hai phía, \(\alpha=0,05\).
- Power mong muốn **80%**.
- Phân bổ 50:50, hai nhánh độc lập ở customer level.
- Không contamination, attrition hoặc cluster dependence.

Một công thức cỡ mẫu gần đúng cho hai tỷ lệ:

\[
n_{\mathrm{per\ arm}}\approx
\frac{
\left[
z_{1-\alpha/2}\sqrt{2\bar p(1-\bar p)}
+z_{1-\beta}\sqrt{p_T(1-p_T)+p_C(1-p_C)}
\right]^2
}{
(p_T-p_C)^2
},
\]

với \(\bar p=(p_T+p_C)/2\), \(p_C=0,12\), \(p_T=0,16\). Xấp xỉ cho kết quả **khoảng 1.180 khách/nhánh**, chưa gồm phụ phí vì clustering, dropout, repeated looks, multiple variants hoặc subgroup analysis. Vì fixture chỉ có **1.000 mỗi nhánh**, **power đối với +4 pp không mặc định đạt 80%** dù một kết quả cụ thể vẫn có thể có CI không chứa 0.

**Không chọn sample size dựa trên lift quan sát được của chính thí nghiệm** rồi tuyên bố thiết kế ban đầu có power mong muốn. Đây là ví dụ giải thích tại sao planning và analysis khác nhau.

### 7.2. Horizon phải phù hợp chu kỳ mua

- Ưu đãi mua hàng nhanh: có thể đo booking trong 7–30 ngày.
- Dịch vụ có chu kỳ cân nhắc dài: 30 ngày có thể bỏ qua đơn phát sinh trễ.
- Subscription: cần xét paid retention và net contribution qua nhiều chu kỳ.
- Marketplace có nguồn cung hạn chế: ưu đãi có thể đẩy đơn **sớm hơn**, không tạo thêm đơn cả vòng đời.

Vì thế cần phân biệt:

\[
\mathrm{Lift}_{7d},\quad
\mathrm{Lift}_{30d},\quad
\mathrm{Lift}_{90d}
\]

được định nghĩa **trước**, với chính sách xử lý những người chưa đủ thời gian theo dõi. Không lấy cohort mới 5 ngày và ghi **converted_30d=0** cho họ; đó là **right censoring**, không phải kết quả final.

### 7.3. Tính đến delay và late-arriving data

Một booking có thể:

1. Được tạo ngay sau phân bổ.
2. Thanh toán sau vài giờ/ngày.
3. Được xác nhận sau xử lý.
4. Bị hủy hoặc hoàn tiền sau đó.

Nếu primary outcome là **đơn hoàn tất không hoàn tiền trong 30 ngày**, cutoff có thể cần thêm grace period để chốt refund/cancellation. Cần tách **event_time** và **ingestion_time**, quy tắc watermark, snapshot date và version. Nếu khác nhau giữa treatment/control (ví dụ treatment nhận đơn pre-order với thời gian xử lý dài hơn), KPI có thể bị bias.

### 7.4. MDE kinh tế khác MDE thống kê

- **Economic MDE / minimum worthwhile lift:** với cost 5 triệu, margin 200.000, cần **+2,5 pp** mới hòa vốn.
- **Statistical detectable effect:** với n≈1.000/nhánh, độ nhiễu khiến **+2,5 pp** khó phân biệt rõ hơn so với +4 pp, dưới các giả định.

Do đó có thể cần tăng sample size hoặc kéo dài thời gian nếu doanh nghiệp muốn **bằng chứng đủ mạnh rằng profit dương**, chứ không chỉ chứng minh lift lớn hơn 0.

## 8. Lỗi thiết kế khiến holdout không còn là phản thực tốt

### 8.1. Sample ratio mismatch (SRM)

Nếu dự kiến 50:50 trên 2.000 khách, ta kỳ vọng khoảng 1.000 mỗi nhánh; ở fixture **chính xác 1.000/1.000**, nên sample ratio không lệch. Trong sản phẩm thật nếu phân bổ 1.000/1.500 khi config kỳ vọng 50:50, cần **điều tra SRM** trước khi báo lift.

SRM có thể đến từ:

- Lỗi randomization, rollout flag hoặc assignment logging.
- Eligibility filter **sau phân bổ** không đối xứng.
- Session/user ID bị thay hoặc trùng.
- Platform/region chỉ cấp treatment cho một nhóm.
- Bot/QA accounts lọt vào một nhánh.
- Assignment time, event loss và app version không cân bằng.

**Lưu ý:** Nếu hệ thống đã **chốt quota exact 1.000 mỗi nhánh**, test SRM cần hiểu cơ chế phân bổ fixed allocation; không tự gọi 1.000/1.000 là bằng chứng hệ thống không có lỗi. Phải kiểm tra cả **pre-randomization population, exposure logging, exclusions và crossover**.

### 8.2. Control contamination và offer spillover

Nếu 30 người control nhận được mã do chia sẻ link, thực tế control không còn “không ưu đãi”. Đây là **contamination**. ITT vẫn có thể mô tả tác động của **assignment dưới hệ thống thực tế bị nhiễm**, nhưng khoảng cách hai chính sách bị thu hẹp và ý nghĩa “no-offer” thay đổi.

Cần:

- Randomization IDs và voucher eligibility server-side.
- Logging exposure/cross-over theo **control assignment**.
- Trường **coupon_source** và campaign_id phù hợp privacy.
- Monitoring chia sẻ mã giữa tài khoản/household.
- Báo cáo mức contamination cùng impact; không đơn giản xóa 30 người control bị nhiễm.

### 8.3. Chia nhóm theo post-treatment outcome

“Lấy những khách không booking sau 7 ngày rồi chuyển từ control sang treatment” thay đổi experiment policy và phân bổ. Nếu là thiết kế **adaptive intervention** có pre-specified rule, estimand và phân tích phải thay đổi; nếu không, đó là **cross-over có chọn lọc** khiến phép so đơn giản không còn hợp lệ.

Tương tự, không loại khỏi treatment:

- Người không mở email.
- Người không vào ứng dụng.
- Người không redeem.
- Người không hoàn tất booking.
- Người có dịch vụ không đáp ứng đủ nguồn cung **sau phân bổ**.

Những sự kiện này phần lớn có thể chịu ảnh hưởng treatment; lọc chúng có thể tạo **collider/selection bias**.

### 8.4. Holdout bị mất do capacity và tác động lên người khác

Ở marketplace, một voucher có thể thúc đẩy nhóm treatment đặt các listing khan hiếm trước, khiến control không còn chỗ đặt. Khi đó chênh lệch \(16\%-12\%\) có thể phản ánh một phần **dịch chuyển booking giữa nhóm**, không phải **tổng booking tăng thêm của toàn marketplace**.

Nếu nhóm có cạnh tranh cùng nguồn cung, cần cân nhắc **supply-side outcomes**, tổng booking theo thị trường, giá, thời gian đáp ứng, trải nghiệm nhà cung cấp, và **cluster/geo-level randomization** hoặc thiết kế khác xử lý interference.

### 8.5. Cú sốc bên ngoài và chạy chiến dịch khác

Randomization cân bằng các yếu tố **trung bình theo kỳ vọng**, nhưng không sửa được:

- CRM khác gửi một offer trùng hoặc độc quyền cho một nhánh.
- Tracking bug chỉ tác động thiết bị có nhiều người treatment.
- Chương trình giá/fee thay đổi giữa kỳ mà assignment không đồng bộ.
- Business ops bỏ qua người control khi hỗ trợ.
- Một vùng dịch vụ bị hạn chế nguồn cung.

Lập **experiment calendar**, log concurrent exposures, kiểm tra phân bổ theo cohort/device/geo và guardrails. Khi có interaction thật, dùng thiết kế và phân tích phù hợp; không tự sửa những gì đã randomize theo outcome.

## 9. Thực hành Python: tái tạo 2.000 khách hàng từ bảng đếm

Các ví dụ dưới dùng **Python 3, pandas, NumPy** và **thư viện chuẩn** (không bắt buộc SciPy). Chạy code theo thứ tự trong cùng session/notebook. Dữ liệu **giả định đã được randomize trước và đã quan sát outcome**; code chỉ **mở rộng bảng đếm tổng hợp thành customer-level records**, không phải là thuật toán tạo phân bổ ngẫu nhiên thật. Không được dùng cách gán nhãn/outcome được mở rộng ở đây để triển khai RCT production.

### 9.1. Khai báo các ô quan sát, một dòng/customer

~~~python
import math
import numpy as np
import pandas as pd

# arm, device_at_baseline, offer_delivered, converted_30d,
# promo_redeemed, customers_in_cell.
cells = [
    ("C", "mobile", 0, 1, 0, 50),
    ("C", "mobile", 0, 0, 0, 450),
    ("C", "web",    0, 1, 0, 70),
    ("C", "web",    0, 0, 0, 430),

    ("T", "mobile", 1, 1, 1, 62),
    ("T", "mobile", 1, 1, 0, 3),
    ("T", "mobile", 1, 0, 0, 385),
    ("T", "mobile", 0, 1, 0, 5),
    ("T", "mobile", 0, 0, 0, 45),

    ("T", "web",    1, 1, 1, 78),
    ("T", "web",    1, 1, 0, 5),
    ("T", "web",    1, 0, 0, 367),
    ("T", "web",    0, 1, 0, 7),
    ("T", "web",    0, 0, 0, 43),
]

rows = []
for arm, device, delivered, converted, redeemed, n in cells:
    assert n > 0
    assert redeemed <= delivered
    assert redeemed <= converted
    for _ in range(n):
        rows.append({
            "assigned_arm": arm,
            "device_at_baseline": device,
            "offer_delivered": delivered,
            "converted_30d": converted,
            "promo_redeemed": redeemed,
        })

users = pd.DataFrame(rows)
users.insert(
    0, "customer_id",
    [f"CUST-{i:04d}" for i in range(1, len(users) + 1)]
)
users["assigned_at_utc"] = pd.Timestamp(
    "2026-10-01T00:00:00Z"
)
users["outcome_window_end_utc"] = (
    users["assigned_at_utc"] + pd.Timedelta(days=30)
)
users["experiment_version"] = "DEMO-HOLDOUT-v1"

assert len(users) == 2000
assert users["customer_id"].is_unique
assert not users.isna().any().any()
assert users["assigned_arm"].value_counts().to_dict() == {
    "T": 1000, "C": 1000
}
assert users["converted_30d"].isin([0, 1]).all()
assert users["offer_delivered"].isin([0, 1]).all()
assert users["promo_redeemed"].isin([0, 1]).all()
assert (users["promo_redeemed"] <=
        users["offer_delivered"]).all()
assert (users["promo_redeemed"] <=
        users["converted_30d"]).all()
assert not users.loc[
    users["assigned_arm"].eq("C"), "offer_delivered"
].any()
print(users.head().to_string(index=False))
~~~

**Lưu ý:** Dữ liệu có 2.000 customer records **chứ không phải 2.000 sessions**. Mỗi customer có **một hàng**, không đếm 50 lần mở email như 50 khách hàng mới.

### 9.2. Tổng hợp và đối soát chính xác bảng fixture

~~~python
arm_report = (
    users.groupby("assigned_arm")
    .agg(
        customers=("customer_id", "nunique"),
        converted=("converted_30d", "sum"),
        delivered=("offer_delivered", "sum"),
        redeemed=("promo_redeemed", "sum"),
    )
)
arm_report["conversion_rate"] = (
    arm_report["converted"] / arm_report["customers"]
)
print(arm_report.to_string())

assert arm_report.loc["C", "customers"] == 1000
assert arm_report.loc["T", "customers"] == 1000
assert arm_report.loc["C", "converted"] == 120
assert arm_report.loc["T", "converted"] == 160
assert arm_report.loc["T", "delivered"] == 900
assert arm_report.loc["C", "delivered"] == 0
assert arm_report.loc["T", "redeemed"] == 140
assert arm_report.loc["C", "redeemed"] == 0
assert int(arm_report["converted"].sum()) == 280

p_t = float(arm_report.loc["T", "conversion_rate"])
p_c = float(arm_report.loc["C", "conversion_rate"])
n_t = int(arm_report.loc["T", "customers"])
n_c = int(arm_report.loc["C", "customers"])

itt_lift = p_t - p_c
relative_lift = itt_lift / p_c
incremental_bookings = n_t * itt_lift

assert np.isclose(p_t, 0.16)
assert np.isclose(p_c, 0.12)
assert np.isclose(itt_lift, 0.04)
assert np.isclose(relative_lift, 1/3)
assert np.isclose(incremental_bookings, 40)

print({
    "treatment_conversion_rate": p_t,
    "control_conversion_rate": p_c,
    "ITT_absolute_lift_pp": 100 * itt_lift,
    "ITT_relative_lift_pct": 100 * relative_lift,
    "estimated_incremental_bookings": incremental_bookings,
})
~~~

**Không lấy 160−120 rồi tự gọi đó là 40 “attributed conversions”.** 40 là **ước lượng tác động tăng thêm** nhờ so sánh hai nhóm **đã randomize hợp lệ**, không phải tập 40 booking cụ thể có thể định danh là “incremental”.

### 9.3. Kiểm tra balance baseline và outcome theo device

~~~python
balance = pd.crosstab(
    users["assigned_arm"], users["device_at_baseline"]
)
assert balance.loc["C", "mobile"] == 500
assert balance.loc["C", "web"] == 500
assert balance.loc["T", "mobile"] == 500
assert balance.loc["T", "web"] == 500
print(balance)

by_device = (
    users.groupby(["device_at_baseline", "assigned_arm"])
    .agg(
        n=("customer_id", "size"),
        conversions=("converted_30d", "sum"),
    )
)
by_device["rate"] = by_device["conversions"] / by_device["n"]
print(by_device)

mobile_lift = (
    by_device.loc[("mobile", "T"), "rate"] -
    by_device.loc[("mobile", "C"), "rate"]
)
web_lift = (
    by_device.loc[("web", "T"), "rate"] -
    by_device.loc[("web", "C"), "rate"]
)
assert np.isclose(mobile_lift, 0.04)  # 70/500 - 50/500
assert np.isclose(web_lift, 0.04)     # 90/500 - 70/500
~~~

**Không suy hiệu ứng ở mobile bằng web ở mọi quần thể** chỉ vì dữ liệu giả định cho hai điểm ước lượng cùng +4 pp. Mỗi subgroup nhỏ hơn 500 mỗi nhánh, CI rộng hơn; một thí nghiệm cần pre-specify **treatment × device interaction** và hiệu chỉnh nhiều so sánh nếu muốn kết luận heterogeneity.

### 9.4. SRM sanity check

~~~python
expected_t = len(users) * 0.50
expected_c = len(users) * 0.50
srm_chi2 = (
    (n_t - expected_t)**2 / expected_t +
    (n_c - expected_c)**2 / expected_c
)

# Với 2 nhánh và approximate df=1, chi-square survival:
srm_p_approx = math.erfc(math.sqrt(srm_chi2 / 2))
assert np.isclose(srm_chi2, 0)
assert np.isclose(srm_p_approx, 1)
print({
    "observed_T": n_t,
    "observed_C": n_c,
    "configured_T_share": 0.5,
    "SRM_chi_square": srm_chi2,
    "SRM_p_approx": srm_p_approx,
})
~~~

**SRM không phải kiểm định outcome.** Kết quả p≈1 chỉ phản ánh **đếm 1.000/1.000 phù hợp tỷ lệ 50:50**, không chứng minh pipeline assignment/eligibility không có lỗi hoặc rằng RCT chắc chắn hợp lệ. Production cần kiểm tra assignment logs/IDs trước khi kết luận.

## 10. Thực hành Python: CI, z-value và economics

### 10.1. Xấp xỉ SE và khoảng 95% cho ITT

~~~python
from statistics import NormalDist

se_diff = math.sqrt(
    p_t * (1-p_t) / n_t +
    p_c * (1-p_c) / n_c
)
z95 = NormalDist().inv_cdf(0.975)
ci_low = itt_lift - z95 * se_diff
ci_high = itt_lift + z95 * se_diff
z_stat = itt_lift / se_diff
p_value_approx = math.erfc(abs(z_stat)/math.sqrt(2))

print({
    "lift_pp": 100 * itt_lift,
    "SE_pp": 100 * se_diff,
    "approx_CI_95_low_pp": 100 * ci_low,
    "approx_CI_95_high_pp": 100 * ci_high,
    "Wald_z": z_stat,
    "approx_two_sided_p": p_value_approx,
})

assert np.isclose(se_diff, math.sqrt(.00024))
assert np.isclose(z_stat, 0.04/math.sqrt(.00024))
assert 0.009 < ci_low < 0.011
assert 0.069 < ci_high < 0.072
assert 0.009 < p_value_approx < 0.011
~~~

**Cảnh báo phương pháp:** Đây là **unpooled Wald normal approximation** minh họa, giả định customer độc lập và thiết kế đơn giản. Không mặc định dùng nó cho geo/cluster randomization, adaptive tests, tỷ lệ rất nhỏ, sequential looks hoặc multiple variants. Nếu dữ liệu bị thiếu outcome khác nhau theo nhánh, CI này cũng không tự sửa được bias.

### 10.2. Tính contribution, giảm giá và profit

~~~python
CM_PER_BOOKING_VND = 200_000
DISCOUNT_PER_REDEMPTION_VND = 30_000
OPERATING_COST_VND = 800_000

# Fixture giả định mỗi converted customer đúng 1 booking.
users["contribution_pre_offer_vnd"] = (
    users["converted_30d"] * CM_PER_BOOKING_VND
)
users["discount_cost_vnd"] = (
    users["promo_redeemed"] * DISCOUNT_PER_REDEMPTION_VND
)
users["contribution_net_of_discount_vnd"] = (
    users["contribution_pre_offer_vnd"] -
    users["discount_cost_vnd"]
)

by_arm_money = (
    users.groupby("assigned_arm")[
        [
            "contribution_pre_offer_vnd",
            "discount_cost_vnd",
            "contribution_net_of_discount_vnd",
        ]
    ].sum()
)
print(by_arm_money)

contribution_diff = (
    by_arm_money.loc["T", "contribution_pre_offer_vnd"] -
    by_arm_money.loc["C", "contribution_pre_offer_vnd"]
)
discount_spend = int(
    by_arm_money.loc["T", "discount_cost_vnd"]
)
campaign_cost = discount_spend + OPERATING_COST_VND
incremental_profit = contribution_diff - campaign_cost
incremental_roi = incremental_profit / campaign_cost
break_even_lift = (
    campaign_cost / (n_t * CM_PER_BOOKING_VND)
)
iCPA = campaign_cost / incremental_bookings

assert contribution_diff == 8_000_000
assert discount_spend == 4_200_000
assert campaign_cost == 5_000_000
assert incremental_profit == 3_000_000
assert np.isclose(incremental_roi, 0.60)
assert np.isclose(break_even_lift, 0.025)
assert np.isclose(iCPA, 125_000)

print({
    "estimated_incremental_contribution_before_offer_vnd":
        contribution_diff,
    "discount_spend_vnd": discount_spend,
    "operating_cost_vnd": OPERATING_COST_VND,
    "estimated_incremental_profit_vnd": incremental_profit,
    "incremental_roi": incremental_roi,
    "break_even_lift_pp": 100 * break_even_lift,
    "incremental_cost_per_extra_booking_vnd": iCPA,
})
~~~

**Tại sao giảm giá phải tính trên 140 redeemers?** Vì mỗi người redeem nhận trợ giá **ngay cả khi họ vẫn sẽ mua nếu không có offer**. Nếu chỉ trừ 40×30.000 thì net profit sẽ bị thổi phồng và không phản ánh chi phí chính sách.

### 10.3. Đọc bất định kinh tế cùng CI của lift

~~~python
net_profit_low_fixed_cost = (
    n_t * ci_low * CM_PER_BOOKING_VND - campaign_cost
)
net_profit_high_fixed_cost = (
    n_t * ci_high * CM_PER_BOOKING_VND - campaign_cost
)

print({
    "profit_point_estimate_vnd": incremental_profit,
    "profit_low_fixed_cost_illustration_vnd":
        net_profit_low_fixed_cost,
    "profit_high_fixed_cost_illustration_vnd":
        net_profit_high_fixed_cost,
    "threshold_profit_zero_lift_pp": 100 * break_even_lift,
})

assert net_profit_low_fixed_cost < 0
assert net_profit_high_fixed_cost > 0
assert ci_low < break_even_lift < ci_high
~~~

**Không gọi hai con số low/high này là CI đầy đủ của profit.** Đó là phép biến đổi **CI của conversion lift** qua giả định chi phí và CM **cố định**. Redemption và margin thực có thể biến động hoặc phụ thuộc chính outcome, do đó phân tích profit có thể cần variance/CI trực tiếp.

### 10.4. Ước lượng profit ITT trực tiếp theo customer

Ở n_T=n_C=1.000, ta có thể cộng contribution **sau discount của từng người**:

\[
\widehat\Pi_{\mathrm{ITT}}
=
\left[
\sum_{i:A_i=T}(\mathrm{CM}_i-\mathrm{discount}_i)
-\sum_{i:A_i=C}\mathrm{CM}_i
\right]
-\mathrm{OpsCost}.
\]

Kết quả cũng bằng **3 triệu VND**. Cách này có lợi thế là nếu margin khác nhau theo booking, nó có thể sử dụng **contribution của từng order/customer**, không ép mọi người có margin 200.000 VND.

~~~python
net_t = float(users.loc[
    users["assigned_arm"].eq("T"),
    "contribution_net_of_discount_vnd",
].sum())
net_c = float(users.loc[
    users["assigned_arm"].eq("C"),
    "contribution_net_of_discount_vnd",
].sum())
direct_itt_profit = net_t - net_c - OPERATING_COST_VND

assert net_t == (160 * 200_000 - 140 * 30_000)
assert net_c == (120 * 200_000)
assert direct_itt_profit == 3_000_000
~~~

Nếu n_T ≠ n_C, không trừ tổng tuyệt đối hai nhánh trực tiếp như thế. Cần tính **contribution trung bình/customer của mỗi nhánh**, rồi nhân với **quy mô target rollout** theo estimand/weighting tương ứng. Không tạo lợi nhuận ảo chỉ vì treatment có nhiều người hơn.

## 11. Thực hành Python: bootstrap tại customer grain và sensitivity

### 11.1. Bootstrap cho profit ITT, không bootstrap mỗi order riêng

Trong thiết kế đơn giản randomize **customer**, resample **customer records có hoàn lại riêng trong từng nhánh**, không resample booking events rồi giả định nhiều đơn của cùng customer độc lập. Với fixture một đơn/converter, hai cách có thể cho cảm giác gần nhau, nhưng **đơn vị đúng vẫn là customer**.

~~~python
rng = np.random.default_rng(2026)
t_customers = users.loc[
    users["assigned_arm"].eq("T")
].reset_index(drop=True)
c_customers = users.loc[
    users["assigned_arm"].eq("C")
].reset_index(drop=True)

profit_boot = np.empty(3000)
lift_boot = np.empty(3000)

for b in range(len(profit_boot)):
    ti = rng.integers(0, len(t_customers), len(t_customers))
    ci = rng.integers(0, len(c_customers), len(c_customers))
    t_sample = t_customers.iloc[ti]
    c_sample = c_customers.iloc[ci]

    lift_boot[b] = (
        t_sample["converted_30d"].mean() -
        c_sample["converted_30d"].mean()
    )
    # Cùng target 1000 customers; discount biến thiên
    # theo số redeemers trong treatment bootstrap sample.
    net_per_t = t_sample[
        "contribution_net_of_discount_vnd"
    ].mean()
    net_per_c = c_sample[
        "contribution_net_of_discount_vnd"
    ].mean()
    profit_boot[b] = (
        len(t_customers) * (net_per_t - net_per_c) -
        OPERATING_COST_VND
    )

boot_lift_ci = np.quantile(lift_boot, [0.025, 0.975])
boot_profit_ci = np.quantile(profit_boot, [0.025, 0.975])

print({
    "observed_lift_pp": 100 * itt_lift,
    "bootstrap_lift_low_pp": 100 * boot_lift_ci[0],
    "bootstrap_lift_high_pp": 100 * boot_lift_ci[1],
    "observed_profit_vnd": incremental_profit,
    "bootstrap_profit_low_vnd": boot_profit_ci[0],
    "bootstrap_profit_high_vnd": boot_profit_ci[1],
})

assert len(profit_boot) == 3000
assert boot_lift_ci[0] <= boot_lift_ci[1]
assert boot_profit_ci[0] <= boot_profit_ci[1]
assert np.isfinite(profit_boot).all()
~~~

**Không ghi một khoảng bootstrap cố định nếu chưa chạy mã.** Điểm ước lượng trong fixture là **3.000.000 VND**, còn percentile CI phụ thuộc seed và mẫu lặp. Bootstrap này giả định **chi phí vận hành 800.000 và CM 200.000/booking cố định**, chỉ phản ánh biến động user-level conversion và redemption **conditional trên nhánh đã gán**; nó không mô hình hóa marketplace interference, time drift, price uncertainty hoặc lỗi đo lường.

### 11.2. Sensitivity: giảm margin hoặc tăng chi phí voucher

~~~python
def profit_under_assumptions(cm_per_booking, discount_per_redeem,
                             operating_cost=OPERATING_COST_VND):
    return (
        incremental_bookings * cm_per_booking -
        int(users["promo_redeemed"].sum()) *
        discount_per_redeem -
        operating_cost
    )

scenario_rows = [
    ("base", 200_000, 30_000),
    ("margin_180k", 180_000, 30_000),
    ("margin_120k", 120_000, 30_000),
    ("discount_45000", 200_000, 45_000),
    ("discount_60000", 200_000, 60_000),
]
scenario = pd.DataFrame([
    {
        "scenario": label,
        "cm_per_booking_vnd": cm,
        "discount_per_redeemed_vnd": discount,
        "net_incremental_profit_vnd":
            profit_under_assumptions(cm, discount),
    }
    for label, cm, discount in scenario_rows
])
print(scenario.to_string(index=False))

expected_profit = {
    "base": 3_000_000,
    "margin_180k": 2_200_000,
    "margin_120k": -200_000,
    "discount_45000": 900_000,
    "discount_60000": -1_200_000,
}
for label, value in expected_profit.items():
    observed = scenario.set_index("scenario").loc[
        label, "net_incremental_profit_vnd"
    ]
    assert np.isclose(observed, value)
~~~

**Cách đọc:** Nếu margin thực thấp hơn giả định, hoặc voucher được tăng thêm, điểm ước lượng lợi nhuận có thể chuyển từ **+3 triệu VND** thành âm dù conversion lift **giữ nguyên +4 pp**. Đây là lý do không dùng conversion count làm toàn bộ căn cứ tăng ngân sách.

### 11.3. Tỷ lệ break-even có thể tăng theo chi phí

~~~python
for discount in [30_000, 45_000, 60_000]:
    cost = 140 * discount + OPERATING_COST_VND
    required_lift = cost / (1000 * 200_000)
    print(
        f"discount={discount:,} VND, "
        f"break_even_lift={100*required_lift:.2f} pp"
    )
~~~

Kết quả điều kiện:

| Discount mỗi redemption | Chi phí voucher + ops | Break-even lift |
| --- | ---: | ---: |
| **30.000 VND** | 5.000.000 | **2,50 pp** |
| **45.000 VND** | 7.100.000 | **3,55 pp** |
| **60.000 VND** | 9.200.000 | **4,60 pp** |

Các tính toán giữ **140 redemptions và 40 incremental bookings cố định**, là **giả định sensitivity**; trong thực tế thay mức discount có thể làm cả conversion lẫn redemption **thay đổi**, vì thế muốn so chính sách 30k vs 60k cần **thử nghiệm nhiều nhánh** hoặc mô hình nhân quả khác.

### 11.4. Phép đánh giá tệ: chọn delivered/redeemed sau phân bổ

~~~python
delivered_t = t_customers.loc[
    t_customers["offer_delivered"].eq(1)
]
not_delivered_t = t_customers.loc[
    t_customers["offer_delivered"].eq(0)
]
redeemed_t = t_customers.loc[
    t_customers["promo_redeemed"].eq(1)
]

assert len(delivered_t) == 900
assert len(not_delivered_t) == 100
assert len(redeemed_t) == 140
assert int(delivered_t["converted_30d"].sum()) == 148
assert int(not_delivered_t["converted_30d"].sum()) == 12
assert int(redeemed_t["converted_30d"].sum()) == 140

delivered_rate = delivered_t["converted_30d"].mean()
redeemed_rate = redeemed_t["converted_30d"].mean()

assert np.isclose(delivered_rate, 148/900)
assert np.isclose(redeemed_rate, 1)
assert not np.isclose(delivered_rate - p_c, itt_lift)

print({
    "ITT_effect_pp": 100 * itt_lift,
    "delivered_vs_control_association_pp":
        100*(delivered_rate-p_c),
    "redeemed_booking_rate_by_definition": redeemed_rate,
})
~~~

**Không đưa delivered-vs-control hoặc redeemed-vs-control vào dashboard như tác động chính**. Cả hai đều lọc dựa trên biến **sau assignment**, có thể chịu ảnh hưởng của nhu cầu hoặc điều kiện kỹ thuật khác nhau.

### 11.5. Tình huống độc lập: outcome chưa quan sát đủ

Giả sử **ở một kỳ khác**, 20 khách treatment và 10 khách control chưa có trạng thái cuối kỳ, trong khi **160 treatment và 120 control đã xác nhận booking**. Các số này **không thay đổi fixture chính**, mà dùng để minh họa bound thô do missing outcomes.

Nếu các khách missing **đều không chuyển đổi** ở treatment và **đều chuyển đổi** ở control (kịch bản bất lợi), lift thấp nhất:

\[
\Delta_{\mathrm{low}}
=160/1000-(120+10)/1000
=\boxed{+3\text{ pp}}.
\]

Nếu mọi người missing treatment **đều chuyển đổi** và mọi người missing control **không chuyển đổi**, lift cao nhất:

\[
\Delta_{\mathrm{high}}
=(160+20)/1000-120/1000
=\boxed{+6\text{ pp}}.
\]

**Đây là deterministic worst/best missing-outcome bounds, không phải 95% CI.** Trong dữ liệu thật, cần cơ chế missingness, tracking/audit và phương pháp phù hợp; không được tự gán tất cả unknown=0 chỉ vì tiện.

## 12. Thiết kế dữ liệu đúng để chạy phân tích thực tế

### 12.1. Các bảng cần có, với grain tách biệt

| Bảng | Grain | Trường tối thiểu |
| --- | --- | --- |
| **eligible_population** | Một customer eligibility snapshot | customer_id, eligible_at, rule_version |
| **experiment_assignments** | Một customer × experiment/version | customer_id, assignment, assigned_at, randomization_unit |
| **offer_delivery_events** | Một delivery attempt | attempt_id, customer_id, channel, send_status, delivered_at |
| **voucher_redemptions** | Một redemption hợp lệ | redemption_id, customer_id, order_id, amount_vnd |
| **bookings/orders** | Một order | order_id, customer_id, paid_at, completed_at, cancellation/refund, contribution |
| **supply/guardrails** | Theo customer/order/market | availability, failures, invalid bookings, complaints |
| **analysis_customer** | **Một row/randomized customer** | assignment, outcome30d, contribution30d, discount cost, metadata |

**Đếm đúng entity:** Một khách có năm email delivery attempts và ba sessions vẫn chỉ có **một assignment**. Đừng JOIN raw attempts với raw order events trước khi aggregate; sẽ tạo **many-to-many multiplication**, làm tăng conversions và voucher cost.

### 12.2. Tạo analysis table không lọc người không tương tác

Quy tắc:

1. Bắt đầu từ **eligible/randomized customer ledger**.
2. Khóa assignment và metadata **trước treatment**.
3. Aggregate delivery attempts về **cờ đã giao ít nhất một offer** theo customer.
4. Aggregate orders về **converted_30d** và contribution, theo cửa sổ và policy.
5. Aggregate redemptions về **discount cost/customer**, tránh double count coupon adjustments.
6. **LEFT JOIN** các bảng đã aggregate vào assignment ledger.
7. Chỉ fill 0 khi **event source đã được xác minh đầy đủ** và sự vắng mặt của event được định nghĩa là không xảy ra; giữ **unknown/missing** riêng nếu lỗi dữ liệu.
8. Kiểm tra **one row/customer**, n theo arm, device/geo balance, control contamination, delivery rate, maturity và event-time coverage.

### 12.3. SQL khung để tránh JOIN explosion

~~~sql
-- Pseudocode SQL mang tính mô hình dữ liệu; cú pháp date/time
-- có thể cần điều chỉnh theo warehouse. Input đã chuẩn hóa.
WITH allocation AS (
    SELECT
        customer_id,
        assigned_arm,
        assigned_at_utc,
        experiment_version
    FROM experiment_assignments
    WHERE experiment_version = 'DEMO-HOLDOUT-v1'
),
booking_by_customer AS (
    SELECT
        a.customer_id,
        MAX(CASE
            WHEN b.status = 'completed'
             AND b.completed_at_utc >= a.assigned_at_utc
             AND b.completed_at_utc <
                 a.assigned_at_utc + INTERVAL '30 day'
            THEN 1 ELSE 0
        END) AS converted_30d
    FROM allocation a
    LEFT JOIN bookings b
        ON b.customer_id = a.customer_id
    GROUP BY a.customer_id
),
redemption_by_customer AS (
    SELECT
        a.customer_id,
        COALESCE(SUM(
            CASE WHEN v.valid_redemption = 1
              AND v.redeemed_at_utc >= a.assigned_at_utc
              AND v.redeemed_at_utc <
                  a.assigned_at_utc + INTERVAL '30 day'
            THEN v.discount_vnd ELSE 0 END
        ), 0) AS discount_cost_vnd
    FROM allocation a
    LEFT JOIN voucher_redemptions v
        ON v.customer_id = a.customer_id
    GROUP BY a.customer_id
)
SELECT
    a.customer_id,
    a.assigned_arm,
    b.converted_30d,
    r.discount_cost_vnd
FROM allocation a
LEFT JOIN booking_by_customer b
    ON b.customer_id = a.customer_id
LEFT JOIN redemption_by_customer r
    ON r.customer_id = a.customer_id;
~~~

**Với SQL thực tế**, cần xác minh **không double-count redemptions** do refund/reissue, giới hạn order hợp lệ, policy “hoàn tất mà không hoàn tiền”, và **maturity**. Quan trọng: cấu trúc INTERVAL 30 day trong code là ví dụ SQL được nhiều warehouse hỗ trợ nhưng có khác biệt dialect; thích hợp nhất là quản lý cửa sổ qua cùng một data contract và sử dụng bản query đã kiểm thử cho hệ quản trị cụ thể.

### 12.4. Chất lượng dữ liệu không thể thay thế bằng p-value

Một p-value rất nhỏ vẫn vô nghĩa nếu:

- 200 người control biến mất khỏi analysis table vì không có session.
- Duplicate IDs làm treatment có nhiều “customers” ảo.
- Redemption có đơn đã cancel nhưng được đếm như booking hợp lệ.
- Voucher cost không trừ refunds/credits đúng policy.
- Treatment có tracking mới nên ghi nhiều conversion hơn control.
- Event bị trễ/thiếu chỉ ở một nhánh.

**Randomization giúp cân bằng yếu tố nền**, nhưng không tự sửa những lỗi chọn mẫu/đo lường phát sinh **sau phân bổ**.

## 13. Thực hành R: tái tạo cùng bộ 2.000 khách hàng

Phần này chạy độc lập với Python, dùng **base R**, không cần package bên ngoài. Chúng ta mở rộng đúng **14 ô đếm** của bảng ở mục 3 thành dữ liệu một dòng/customer. Code không tạo phân bổ RCT mới: nó mô phỏng **bảng kết quả quan sát được** của một RCT giả định để phục vụ đối soát.

### 13.1. Tạo customer-level data

~~~r
cells <- data.frame(
  arm = c(
    "C", "C", "C", "C",
    "T", "T", "T", "T", "T",
    "T", "T", "T", "T", "T"
  ),
  device = c(
    "mobile", "mobile", "web", "web",
    "mobile", "mobile", "mobile", "mobile", "mobile",
    "web", "web", "web", "web", "web"
  ),
  delivered = c(
    0, 0, 0, 0, 1, 1, 1, 0, 0, 1, 1, 1, 0, 0
  ),
  converted = c(
    1, 0, 1, 0, 1, 1, 0, 1, 0, 1, 1, 0, 1, 0
  ),
  redeemed = c(
    0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0
  ),
  n = c(
    50, 450, 70, 430,
    62, 3, 385, 5, 45,
    78, 5, 367, 7, 43
  ),
  stringsAsFactors = FALSE
)

stopifnot(
  nrow(cells) == 14L,
  all(cells$n > 0),
  all(cells$redeemed <= cells$delivered),
  all(cells$redeemed <= cells$converted),
  sum(cells$n) == 2000L
)

expand_cell <- function(i) {
  row <- cells[i, ]
  data.frame(
    assigned_arm = rep(row$arm, row$n),
    device_at_baseline = rep(row$device, row$n),
    offer_delivered = rep(row$delivered, row$n),
    converted_30d = rep(row$converted, row$n),
    promo_redeemed = rep(row$redeemed, row$n),
    stringsAsFactors = FALSE
  )
}

users <- do.call(
  rbind, lapply(seq_len(nrow(cells)), expand_cell)
)
rownames(users) <- NULL
users$customer_id <- sprintf("CUST-%04d", seq_len(nrow(users)))
users$assigned_at_utc <- as.POSIXct(
  "2026-10-01 00:00:00", tz = "UTC"
)
users$outcome_window_end_utc <- (
  users$assigned_at_utc + 30 * 24 * 3600
)
users$experiment_version <- "DEMO-HOLDOUT-v1"

stopifnot(
  nrow(users) == 2000L,
  !anyDuplicated(users$customer_id),
  !anyNA(users),
  all(users$converted_30d %in% c(0, 1)),
  all(users$offer_delivered %in% c(0, 1)),
  all(users$promo_redeemed %in% c(0, 1)),
  all(users$promo_redeemed <= users$offer_delivered),
  all(users$promo_redeemed <= users$converted_30d),
  sum(users$assigned_arm == "T") == 1000L,
  sum(users$assigned_arm == "C") == 1000L,
  sum(users$offer_delivered[
    users$assigned_arm == "C"
  ]) == 0
)
print(head(users, 8))
~~~

### 13.2. Kiểm tra cỡ mẫu, conversion, delivery và redemption

~~~r
arm_counts <- table(users$assigned_arm)
arm_conversions <- tapply(
  users$converted_30d, users$assigned_arm, sum
)
arm_delivered <- tapply(
  users$offer_delivered, users$assigned_arm, sum
)
arm_redeemed <- tapply(
  users$promo_redeemed, users$assigned_arm, sum
)

stopifnot(
  unname(arm_counts[["C"]]) == 1000L,
  unname(arm_counts[["T"]]) == 1000L,
  arm_conversions[["C"]] == 120,
  arm_conversions[["T"]] == 160,
  arm_delivered[["T"]] == 900,
  arm_delivered[["C"]] == 0,
  arm_redeemed[["T"]] == 140,
  arm_redeemed[["C"]] == 0,
  sum(users$converted_30d) == 280
)

p_t <- arm_conversions[["T"]] / arm_counts[["T"]]
p_c <- arm_conversions[["C"]] / arm_counts[["C"]]
n_t <- as.integer(arm_counts[["T"]])
n_c <- as.integer(arm_counts[["C"]])
itt_lift <- p_t - p_c
relative_lift <- itt_lift / p_c
incremental_bookings <- n_t * itt_lift

stopifnot(
  abs(p_t - .16) < 1e-12,
  abs(p_c - .12) < 1e-12,
  abs(itt_lift - .04) < 1e-12,
  abs(relative_lift - 1/3) < 1e-12,
  abs(incremental_bookings - 40) < 1e-10
)

print(c(
  treatment_rate = p_t,
  control_rate = p_c,
  absolute_lift_pp = 100 * itt_lift,
  relative_lift_pct = 100 * relative_lift,
  incremental_bookings = incremental_bookings
))
~~~

**Đối soát:** Treatment **160/1.000=16%**, control **120/1.000=12%**, **absolute ITT=+4 pp**, relative lift **+33,33%**, ước lượng **40 đơn tăng thêm**. Mẫu số là **khách được phân bổ**, không phải người mở offer.

### 13.3. Sample ratio và device baseline

~~~r
balance <- table(
  users$assigned_arm, users$device_at_baseline
)
print(balance)
stopifnot(
  balance["T", "mobile"] == 500,
  balance["T", "web"] == 500,
  balance["C", "mobile"] == 500,
  balance["C", "web"] == 500
)

expected_t <- nrow(users)*.5
expected_c <- nrow(users)*.5
srm_chi2 <- (
  (n_t - expected_t)^2/expected_t +
  (n_c - expected_c)^2/expected_c
)
srm_p_approx <- pchisq(
  srm_chi2, df = 1, lower.tail = FALSE
)
stopifnot(
  abs(srm_chi2) < 1e-12,
  abs(srm_p_approx - 1) < 1e-12
)

by_device <- aggregate(
  converted_30d ~ device_at_baseline + assigned_arm,
  data = users,
  FUN = mean
)
print(by_device)

mobile_t <- by_device$converted_30d[
  by_device$device_at_baseline == "mobile" &
  by_device$assigned_arm == "T"
]
mobile_c <- by_device$converted_30d[
  by_device$device_at_baseline == "mobile" &
  by_device$assigned_arm == "C"
]
web_t <- by_device$converted_30d[
  by_device$device_at_baseline == "web" &
  by_device$assigned_arm == "T"
]
web_c <- by_device$converted_30d[
  by_device$device_at_baseline == "web" &
  by_device$assigned_arm == "C"
]

stopifnot(
  abs((mobile_t - mobile_c) - .04) < 1e-12,
  abs((web_t - web_c) - .04) < 1e-12
)
~~~

**Cảnh báo:** SRM không lệch là **một kiểm tra điều kiện**, không đảm bảo randomization đúng. Hai subgroup đều có +4 pp trong fixture là điều được **thiết kế bởi dữ liệu giả định**, không chứng minh hiệu ứng luôn đồng nhất theo device.

## 14. Thực hành R: uncertainty và economics

### 14.1. Xấp xỉ Wald confidence interval cho lift

~~~r
se_diff <- sqrt(
  p_t * (1 - p_t)/n_t +
  p_c * (1 - p_c)/n_c
)
z95 <- qnorm(.975)
ci_low <- itt_lift - z95 * se_diff
ci_high <- itt_lift + z95 * se_diff
z_stat <- itt_lift / se_diff
p_approx <- 2 * pnorm(-abs(z_stat))

print(c(
  estimate_pp = 100*itt_lift,
  se_pp = 100*se_diff,
  ci_low_pp = 100*ci_low,
  ci_high_pp = 100*ci_high,
  z_value = z_stat,
  approximate_two_sided_p = p_approx
))

stopifnot(
  abs(se_diff - sqrt(.00024)) < 1e-12,
  ci_low > .009, ci_low < .011,
  ci_high > .069, ci_high < .072,
  p_approx > .009, p_approx < .011
)
~~~

**Phương pháp:** Unpooled Wald là xấp xỉ đơn giản, không phải giải pháp tổng quát cho cluster-randomized, sequential testing hoặc nhiều outcomes. Với dữ liệu thực, chốt analysis plan tương thích với **randomization unit, stratification và estimand**.

### 14.2. Contribution, discount và profit

~~~r
CM_PER_BOOKING_VND <- 200000
DISCOUNT_PER_REDEMPTION_VND <- 30000
OPERATING_COST_VND <- 800000

users$contribution_pre_offer_vnd <- (
  users$converted_30d * CM_PER_BOOKING_VND
)
users$discount_cost_vnd <- (
  users$promo_redeemed * DISCOUNT_PER_REDEMPTION_VND
)
users$net_contribution_vnd <- (
  users$contribution_pre_offer_vnd -
  users$discount_cost_vnd
)

treatment_users <- users[users$assigned_arm == "T", ]
control_users <- users[users$assigned_arm == "C", ]

contribution_diff <- (
  sum(treatment_users$contribution_pre_offer_vnd) -
  sum(control_users$contribution_pre_offer_vnd)
)
discount_cost <- sum(treatment_users$discount_cost_vnd)
campaign_cost <- discount_cost + OPERATING_COST_VND
incremental_profit <- contribution_diff - campaign_cost
incremental_roi <- incremental_profit/campaign_cost
break_even_lift <- (
  campaign_cost/(n_t * CM_PER_BOOKING_VND)
)
incremental_cost_per_booking <- (
  campaign_cost / incremental_bookings
)

stopifnot(
  contribution_diff == 8000000,
  discount_cost == 4200000,
  campaign_cost == 5000000,
  incremental_profit == 3000000,
  abs(incremental_roi - .60) < 1e-12,
  abs(break_even_lift - .025) < 1e-12,
  abs(incremental_cost_per_booking - 125000) < 1e-8,
  sum(treatment_users$net_contribution_vnd) -
    sum(control_users$net_contribution_vnd) -
    OPERATING_COST_VND == 3000000
)

print(c(
  incremental_contribution_before_offer_vnd =
    contribution_diff,
  voucher_discount_cost_vnd = discount_cost,
  operating_cost_vnd = OPERATING_COST_VND,
  incremental_profit_vnd = incremental_profit,
  incremental_roi = incremental_roi,
  break_even_pp = 100*break_even_lift,
  cost_per_extra_booking_vnd = incremental_cost_per_booking
))
~~~

**Chi phí voucher là 140×30.000**, không phải 40×30.000. Kết quả lợi nhuận **3.000.000 VND** có điều kiện trên đóng góp mỗi đơn và chi phí đã giả định, không phải lợi nhuận thực tế được chứng minh bằng log một doanh nghiệp.

### 14.3. Bootstrap customer-level profit và lift

~~~r
set.seed(2026)
n_boot <- 3000L

boot <- replicate(n_boot, {
  ti <- sample.int(
    nrow(treatment_users), nrow(treatment_users),
    replace = TRUE
  )
  ci <- sample.int(
    nrow(control_users), nrow(control_users),
    replace = TRUE
  )
  t_draw <- treatment_users[ti, ]
  c_draw <- control_users[ci, ]

  lift <- (
    mean(t_draw$converted_30d) -
    mean(c_draw$converted_30d)
  )
  # Target: 1000 customers; operating cost fixed.
  profit <- nrow(treatment_users) * (
    mean(t_draw$net_contribution_vnd) -
    mean(c_draw$net_contribution_vnd)
  ) - OPERATING_COST_VND
  c(lift = lift, profit_vnd = profit)
})

boot_lift_ci <- quantile(
  boot["lift", ], c(.025, .975), type = 7
)
boot_profit_ci <- quantile(
  boot["profit_vnd", ], c(.025, .975), type = 7
)

print(c(
  lift_low_pp = 100*boot_lift_ci[[1]],
  lift_high_pp = 100*boot_lift_ci[[2]],
  profit_low_vnd = boot_profit_ci[[1]],
  profit_high_vnd = boot_profit_ci[[2]]
))

stopifnot(
  ncol(boot) == n_boot,
  boot_lift_ci[[1]] <= boot_lift_ci[[2]],
  boot_profit_ci[[1]] <= boot_profit_ci[[2]],
  all(is.finite(boot))
)
~~~

**Không đọc bootstrap CI như mô hình đầy đủ cho quyết định rollout:** Script vẫn giữ margin đơn vị và operating cost cố định. Nó không xử lý ảnh hưởng lên nguồn cung, LTV, retention, conversion delayed, marketing cross-exposure hoặc multiple looks. Nếu thí nghiệm randomize theo household/geo, phải bootstrap và ước lượng theo **cluster độc lập**, không theo customer như ví dụ đơn giản.

### 14.4. Sensitivity các mức margin và discount

~~~r
scenario <- data.frame(
  scenario = c(
    "base", "margin_180k", "margin_120k",
    "discount_45000", "discount_60000"
  ),
  cm = c(200000, 180000, 120000, 200000, 200000),
  discount = c(30000, 30000, 30000, 45000, 60000)
)
scenario$estimated_profit_vnd <- (
  incremental_bookings * scenario$cm -
  140 * scenario$discount -
  OPERATING_COST_VND
)

stopifnot(
  all(abs(
    scenario$estimated_profit_vnd -
    c(3000000, 2200000, -200000, 900000, -1200000)
  ) < 1e-8)
)
print(scenario)
~~~

Đây là **độ nhạy có điều kiện** với cùng observed redemption và lift, không phải dự báo rằng tăng giảm giá sẽ giữ nguyên số redemption. Nếu doanh nghiệp muốn so 30k với 60k theo cơ chế nhân quả, cần randomize các mức offer phù hợp và kiểm soát family of tests.

### 14.5. Đừng nhầm as-treated với ITT

~~~r
delivered_t <- treatment_users[
  treatment_users$offer_delivered == 1, 
]
not_delivered_t <- treatment_users[
  treatment_users$offer_delivered == 0, 
]
redeemed_t <- treatment_users[
  treatment_users$promo_redeemed == 1,
]

stopifnot(
  nrow(delivered_t) == 900L,
  nrow(not_delivered_t) == 100L,
  nrow(redeemed_t) == 140L,
  sum(delivered_t$converted_30d) == 148,
  sum(not_delivered_t$converted_30d) == 12,
  sum(redeemed_t$converted_30d) == 140
)

naive_delivered_difference <- (
  mean(delivered_t$converted_30d) -
  mean(control_users$converted_30d)
)
stopifnot(
  abs(naive_delivered_difference - (148/900 - .12)) <
    1e-12,
  abs(naive_delivered_difference - itt_lift) > 1e-4
)
print(c(
  ITT_pp = 100*itt_lift,
  selected_delivered_vs_control_pp =
    100*naive_delivered_difference,
  redemption_conditional_booking_rate =
    mean(redeemed_t$converted_30d)
))
~~~

**Dùng delivered/redemption để audit delivery, discount, cơ chế và customer journey**, không tự thay thế ước lượng causal chính. ITT phải giữ **1.000 treatment và 1.000 control được randomize** trong denominator.

## 15. Đọc hiệu quả tăng thêm so với đánh giá campaign truyền thống

### 15.1. Bảng đối chiếu câu hỏi, mẫu số và kết luận

| Chỉ số | Công thức / giá trị trong fixture | Điều trả lời được | Điều không trả lời được |
| --- | --- | --- | --- |
| **Treatment conversion rate** | **160/1.000=16%** | Kết quả ở người được phân bổ offer | Tỷ lệ đơn tăng thêm |
| **No-offer conversion rate** | **120/1.000=12%** | Kết quả ở đối chứng | Tác động của offer lên từng khách |
| **ITT absolute lift** | **+4 pp** | Chênh lệch outcome theo assignment | Ai là người bị offer thuyết phục |
| **ITT relative lift** | **+33,33%** so với baseline 12% | Tương quan quy mô lift với control | “Tăng 33,33 điểm phần trăm” |
| **Incremental bookings** | **1.000×4 pp≈40** | Số đơn tăng thêm kỳ vọng trong treatment group | Nhận diện cụ thể 40 đơn nào |
| **Redeemed bookings** | **140** | Số booking áp mã | 140 đơn tăng thêm |
| **Offer delivered rate** | **900/1.000=90%** | Khả năng gửi/hiển thị offer | Causal effect của nhận offer |
| **Gross incremental contribution** | **8 triệu VND** | Incremental bookings × CM trước offer | Net profit |
| **Discount + ops** | **5 triệu VND** | Chi phí chương trình giả định | Tổng CAC nếu còn chi phí khác |
| **Estimated incremental net profit** | **3 triệu VND** | Lợi nhuận tăng thêm điểm ước lượng | Lợi nhuận chắc chắn, đã QA finance |
| **Break-even lift** | **+2,5 pp** | Ngưỡng kinh tế trong fixture | MDE đảm bảo phát hiện bằng n hiện tại |

Đọc **từng hàng** với đúng grain, thời kỳ và metric contract. Không hoán đổi tên gọi **click-through attribution, redeemed booking, attributed revenue, incremental booking, incremental profit**.

### 15.2. So với báo cáo UTM/last-click

Giả sử marketing platform báo 300 clicks vào ưu đãi và 140 redeemed bookings. Hai con số đó dùng cho:

- Phát hiện **lỗi link hoặc creative**.
- Hiểu **funnel nhận biết → mở → redeem**.
- Đối soát **voucher budget** và **campaign delivery**.

Nhưng không được lấy tỷ lệ redeemed/clicked làm hiệu ứng nhân quả. Người dùng có thể đã tìm thuê trước khi thấy chiến dịch; ngân sách có thể chỉ **giảm giá cho đơn vốn sẽ phát sinh**. No-offer control giúp đo incremental outcome của **chính sách** nếu randomization và đo lường hợp lệ.

### 15.3. Incrementality của kênh khác của ưu đãi

Nếu muốn hỏi “Paid Social có **gây thêm khách hàng** không?”, cần thiết kế **ad holdout/geo lift/ghost ads** hoặc phương pháp phù hợp với delivery của quảng cáo. Thí nghiệm no-offer ở đây chỉ đo **chính sách gửi ưu đãi trong nhóm đủ điều kiện**, không tự suy được:

- Incrementality của toàn bộ **Paid Social spend**.
- Marketing mix model ở cấp quốc gia.
- LTV dài hạn.
- Mức độ cạnh tranh giữa các kênh attribution.
- Tác động lâu dài của hành vi chờ khuyến mãi.

Một chương trình offer có thể có lift dương trong người dùng đã truy cập app nhưng lại **không hiệu quả** nếu triển khai rộng cho người chưa có ý định mua. **Target population và policy** phải giữ trong mọi kết luận.

## 16. Khuyến nghị triển khai: chọn mở rộng, thử tiếp hay dừng

### 16.1. Tình huống điểm ước lượng hiện tại

Tóm tắt fixture:

- **2000 customers randomize**, 1.000/nhánh.
- **Booking conversion uplift +4 pp**; khoảng 95% minh họa **+0,96 đến +7,04 pp**.
- **Incremental bookings khoảng 40** trong 1.000 người treatment.
- **Estimated net incremental profit +3 triệu VND**, phụ thuộc margin 200.000, voucher 30.000 và ops 800.000.
- **Break-even lift +2,5 pp**, nhưng lower CI của lift dưới ngưỡng này.
- Không có số liệu long-term retention/fraud/supply spillover trong fixture.

**Kết luận thận trọng:** Có **tín hiệu tăng booking** theo phép so ngẫu nhiên giả định, và **điểm ước lượng lợi nhuận dương**. Nhưng dữ liệu chưa đủ để khẳng định **lợi nhuận chắc chắn dương ở ngưỡng tin cậy mong muốn**, cũng chưa kiểm tra chất lượng đơn/supply/retention. Một quyết định phù hợp có thể là **tiếp tục thí nghiệm được thiết kế trước hoặc mở rộng có kiểm soát**, thay vì triển khai toàn tập chỉ vì p<0,05.

### 16.2. Không có một ngưỡng “p < 0,05 thì scale”

Một quyết định dựa trên:

1. **Câu hỏi kinh doanh**: tăng số booking, contribution, retention hay thu hút khách lần đầu?
2. **Giá trị/chi phí**: CM sau voucher, ops, refunds, cạnh tranh nguồn cung, support costs.
3. **Bất định thống kê**: CI của effect và profit; cơ hội ghi nhận sai nếu thí nghiệm bị peeking.
4. **Giới hạn thiết kế**: SRM, contamination, missing data, sample ratio, unit independence.
5. **Khả năng mở rộng**: effect có đổi khi tiếp cận phân khúc khách khác hoặc source cung hạn chế?
6. **Guardrails và công bằng**: người không nhận offer có trải nghiệm tối thiểu phù hợp; ưu đãi không gây hành vi không mong muốn.
7. **Time horizon**: người mua có trở lại hay chỉ dịch chuyển thời điểm booking?
8. **Rủi ro tài chính và vận hành**: khả năng chịu chi phí nếu hiệu quả thật thấp hơn điểm ước lượng.

Đây là lý do **“đã có ý nghĩa thống kê” không đồng nghĩa “đủ điều kiện triển khai”**.

### 16.3. Một mẫu báo cáo 6 câu cho lãnh đạo

> “Trong thí nghiệm giả định 30 ngày, 2.000 khách hàng đủ điều kiện được phân bổ ngẫu nhiên 1.000/nhánh: nhóm ưu đãi đặt thành công **160/1.000 (16%)**, nhóm không nhận ưu đãi **120/1.000 (12%)**. Chênh lệch ITT là **+4 điểm phần trăm**, tương đương khoảng **40 booking tăng thêm** trong nhánh 1.000 khách được phân bổ offer; con số này **khác 140 lượt dùng mã**. Sai số chuẩn xấp xỉ **1,55 pp**, khoảng tin cậy Wald 95% **+0,96 đến +7,04 pp** theo giả định customer độc lập. Nếu mỗi booking tạo 200.000 VND contribution trước offer, voucher tốn **4,2 triệu VND** và vận hành **0,8 triệu VND**, điểm ước lượng net incremental profit **+3 triệu VND**. Nhưng mức hòa vốn là **+2,5 pp**, cao hơn cận dưới của khoảng lift, nên chưa thể coi profit dương là chắc chắn. Đề xuất xác thực đơn hợp lệ, margin, contamination, chất lượng nguồn cung và theo dõi đủ kỳ; xem xét thử nghiệm thêm hoặc mở rộng có kiểm soát trước khi chuyển toàn bộ ngân sách.”

Mẫu này phân biệt **dữ liệu quan sát, ước lượng nhân quả, giả định kinh tế và quyết định**, không dùng lượt redeem như incrementality.

### 16.4. Nếu không có cách làm no-offer holdout cá nhân

Có những môi trường không thể randomize từng người vì chính sách, pháp luật, chia sẻ mã, spillover hoặc cấu trúc sản phẩm. Các lựa chọn tùy điều kiện:

| Thiết kế | Mô tả | Điều kiện quan trọng |
| --- | --- | --- |
| **Geo holdout** | Ngẫu nhiên thị trường/khu vực nhận offer vs không | Đủ số geo clusters, hạn chế giao thương giữa geo |
| **Cluster randomization** | Randomize household/account/đơn vị liên quan | SE/CI theo clusters, tránh pseudoreplication |
| **Switchback experiment** | Luân phiên treatment theo các block thời gian | Carryover, day-of-week/seasonality, washout |
| **Randomized encouragement** | Randomize lời mời/khuyến khích thay vì quyền nhận offer | ITT theo encouragement, CACE giả định mạnh |
| **Difference-in-Differences** | So thay đổi trước/sau giữa nhóm được và không được ưu đãi | **Parallel trends**, confounding và placebo checks |
| **Synthetic control** | So thị trường nhận ưu đãi với tổ hợp thị trường đối chứng | Donor pool, pretrend fit, inference thích hợp |

Các thiết kế không ngẫu nhiên đòi hỏi **giả định nhận dạng hiệu ứng** rõ hơn. Không được gọi một nhóm “không redeem” là holdout nếu nó không được tách ra trước treatment.

### 16.5. Đạo đức và trải nghiệm no-offer control

Giữ nhóm không nhận ưu đãi cần phù hợp:

- Chính sách sản phẩm và yêu cầu pháp lý.
- Điều kiện khách được thông báo và quyền riêng tư.
- Không giữ lại dịch vụ thiết yếu hoặc quyền lợi đã cam kết.
- Không sử dụng dữ liệu nhạy cảm trái mục đích để phân bổ.
- Không tạo phân biệt đối xử có hại từ group label.
- Có chiến lược kết thúc holdout, hỗ trợ và complaint management.

**No-offer control không nhất thiết là đối xử tệ hơn**: người dùng vẫn có access bình thường, chỉ không nhận chính sách khuyến mãi chưa được triển khai rộng. Nhưng nếu offer là quyền lợi đã công bố áp dụng cho tất cả khách đủ điều kiện, không thể tự rút của control mà không xem xét chính sách/cam kết liên quan.

## 17. Từ ngắn hạn đến dài hạn: ưu đãi có thể gây tác dụng phụ

### 17.1. Pull-forward và cannibalization

Ưu đãi có thể đưa một booking từ tuần thứ ba về tuần thứ nhất:

- **7-day lift** dương.
- **30-day lift** có thể nhỏ hơn.
- **90-day lift** có thể về 0 nếu mọi người vốn sẽ mua sau đó.

Tương tự, người dùng vốn sẽ đặt gói giá cao có thể chuyển sang sản phẩm được giảm giá; booking count tăng nhưng **contribution hoặc average order value giảm**. Cần theo dõi đủ kỳ và metric phù hợp.

### 17.2. Tạo thói quen đợi mã giảm giá

Khách thường xuyên nhận voucher có thể hình thành kỳ vọng chỉ mua khi có ưu đãi. Lợi ích kỳ đầu có thể đi kèm:

- Conversion kỳ sau giảm khi không còn offer.
- Giá trị booking trung bình hoặc willingness-to-pay thay đổi.
- Chi phí marketing kéo dài tăng.
- Churn sau khuyến mãi cao hơn.

Một lần thí nghiệm 30 ngày không đo được toàn bộ. Khi cần, tạo **longitudinal holdout** phù hợp và đo contribution/customer trong nhiều kỳ, đồng thời cân nhắc đạo đức, khách hàng và khả năng vận hành.

### 17.3. Nguồn cung và externalities trong marketplace

Nếu nguồn cung khan hiếm, một booking tăng ở treatment có thể là **booking mất đi của control hoặc người dùng ngoài thử nghiệm**. Khi đánh giá:

- Theo dõi **market-level total completed bookings**.
- Đo **stockouts, unfulfilled requests, price/fee changes**.
- Phân biệt **new-to-platform bookings** với **dịch chuyển booking**.
- Theo dõi trải nghiệm nhà cung cấp, người bị đẩy khỏi lựa chọn và khiếu nại.

Khả năng rollout theo quy mô cần phân tích **spillover/general equilibrium effects**; không nhân +4 pp lên toàn bộ người dùng rồi coi đó là lợi nhuận chắc chắn.

### 17.4. Các tác động phụ cần guardrails

| Guardrail | Định nghĩa đề xuất | Rủi ro khi bỏ qua |
| --- | --- | --- |
| **Cancellation/refund rate** | Trên booking được xác nhận, theo cửa sổ đủ maturity | Booking ảo/đơn hủy tăng |
| **Fraud/duplicate booking** | Theo account/household/booking hợp lệ | Mã bị lạm dụng |
| **Gross margin / contribution** | Theo randomized customer | Booking tăng nhưng lợi nhuận giảm |
| **Support burden** | Tickets/người được phân bổ, response time | Chi phí vận hành vượt giả định |
| **Listing/service availability** | Unfulfilled demand, search success | Treatment chiếm nguồn cung của control |
| **Complaint/NPS/satisfaction** | Theo policy đo lường có baseline | Khách thất vọng vì điều khoản ưu đãi |
| **Future conversion/retention** | Trên cohort đủ follow-up sau chương trình | Pull-forward hoặc discount dependence |
| **Delivery/consent quality** | Offer sent/delivered theo quyền hợp lệ | Thí nghiệm không phản ánh policy khả thi |

Không nên chọn 20 guardrails rồi đọc từng p-value như 20 cơ hội để kết luận thuận lợi. Có thể phân nhóm guardrails **an toàn/tuân thủ bắt buộc**, **kinh tế**, **chất lượng**, với ngưỡng/escalation được định trước.

## 18. Những lỗi thường gặp khi đánh giá ưu đãi

| Lỗi | Vì sao sai | Cách sửa |
| --- | --- | --- |
| **Redeemed=incremental conversions** | Người vốn sẽ mua cũng có thể redeem | So nhóm offer assignment với no-offer control ngẫu nhiên |
| **Attributed conversions=causal lift** | Attribution chỉ phân bổ credit theo rule | Dùng experimental/quasi-experimental incrementality |
| **So người redeem với người không redeem** | Redeem là post-treatment, thậm chí phụ thuộc booking | ITT trên all randomized users |
| **Loại 100 treatment không nhận offer** | Delivery status có thể liên quan nhu cầu/thiết bị | Giữ trong ITT, audit delivery riêng |
| **Tính lift 33,33 điểm phần trăm** | Nhầm relative với absolute | Absolute +4 pp; relative +33,33% |
| **Điểm uplift 4pp là chắc chắn** | Ước lượng có sampling uncertainty | Báo CI, assumptions, sample n |
| **Lấy 160−120 mà không normalize khi size khác nhau** | Arm counts khác làm chênh counts sai | Tính rates và multiply target population |
| **Số click/open là denominator conversion** | Mở email là hành vi sau phân bổ | Denominator all eligible assigned |
| **Xóa người không có session** | Có thể tạo attrition selection bias | Start từ assignment ledger, left join outcome |
| **Đếm sessions thay customers** | Một người có nhiều sessions | Một row/customer, customer randomization |
| **JOIN raw email attempts×orders** | Many-to-many nhân bookings và cost | Aggregate các nguồn trước khi join |
| **Randomize user khi cùng household chia sẻ mã** | Spillover/control contamination | Household/account/cluster randomization nếu cần |
| **Randomize customer khi cùng listing khan hiếm** | Treatment có thể chiếm đơn của control | Thiết kế market/geo/supply-level và guardrails |
| **Control không nhận dịch vụ tối thiểu** | Thay nhiều thứ và có thể gây hại | Giữ business-as-usual, chỉ khác offer hợp lệ |
| **Gửi campaign khác chỉ cho treatment** | Không phân biệt effect của giá và thông điệp | Chốt treatment bundle, factorial/multi-arm khi cần |
| **Không kiểm tra SRM** | Assignment/logging/exclusion có thể lỗi | Audit 50:50, ID, eligibility, platform, exclusions |
| **Coi SRM p=1 là bảo chứng mọi thứ** | Đếm arm đúng chưa chứng minh dữ liệu đúng | Kiểm tra toàn bộ pipeline/outcome/contamination |
| **Dùng p-value từng ngày và dừng khi <0,05** | Optional stopping tăng false positives | Pre-spec stop hoặc sequential method hợp lệ |
| **Chọn subgroup p nhỏ nhất** | Multiple comparisons/cherry-picking | Pre-spec interaction tests và correction |
| **Thấy một subgroup p<0,05, một nhóm p>0,05 → effect khác** | Khác p-values không là test tương tác | Kiểm định treatment×subgroup effect với CI |
| **Dùng features sau treatment để adjust** | Mediator/collider bias | Dùng pre-treatment covariates theo plan |
| **Voucher cost chỉ tính trên 40 incremental orders** | 140 redeemers đều nhận trợ giá | 140×30k, không 40×30k |
| **Dùng GMV thay contribution** | GMV không phản ánh margin/cost | Finance-approved contribution per unit |
| **Gọi incremental contribution/cost là gross ROAS** | Thang đo numerator khác | Định nghĩa iROI/iCPA/net profit rõ |
| **Đánh đồng booking uplift với net revenue uplift** | AOV, refunds, repeat orders, fee mix khác | Đo net contribution/customer trực tiếp |
| **Không đủ 30 ngày nhưng gán 0 cho người mới** | Right censoring và bất đối xứng windows | Mature cohort/watermark/policy for late data |
| **Coi CI của lift là CI đầy đủ của profit** | Margin/cost biến động, có thể phụ thuộc treatment | Estimate profit outcome trực tiếp với uncertainty |
| **Scale +4pp cho toàn thị trường không điều kiện** | Supply limits, cohort mix, intensity thay | Controlled ramp + monitoring/validation |
| **Dùng holdout để kết luận toàn Paid Social incremental** | Experiment chỉ randomize offer policy | Thiết kế ad/geo holdout cho câu hỏi channel |
| **Không xét customer fairness và quyền lợi** | Đối chứng có thể mất ưu đãi đã cam kết | Governance, legal/ethics review và policy rõ |
| **Chỉ báo significant vs not significant** | Che effect size, CI và ngưỡng hòa vốn | Báo absolute/relative lift, profit, risks |

## 19. Checklist thực hành theo vòng đời thí nghiệm

### 19.1. Trước khi randomize

- [ ] **Câu hỏi nhân quả** được phát biểu: tác động của việc **được phân bổ offer** so với chính sách **không nhận offer**.
- [ ] **Eligibility** chốt trước phân bổ, loại bot/test accounts theo quy tắc giống nhau.
- [ ] **Unit** randomization là customer/household/account/geo phù hợp interference.
- [ ] **Offer amount, delivery channels, cap, frequency và thời gian** được khóa.
- [ ] Control vẫn có quyền truy cập business-as-usual và không nhận offer cụ thể.
- [ ] Đã xác định **primary outcome, grain, denominator, timestamp, 30-day horizon và điều kiện đơn hoàn tất**.
- [ ] Đã có **baseline conversion, economic break-even lift, statistical MDE, sample size và power**.
- [ ] Định trước secondary outcomes, guardrails, subgroup hypotheses và multiple testing policy.
- [ ] Định trước alpha, CI method, stopping rule, maturity, late events và refund grace.
- [ ] Có hệ thống assignment cố định và suppression control trên mọi CRM/voucher route.
- [ ] Có kế hoạch privacy, consent, fairness và chính sách dừng khẩn cấp khi guardrails hỏng.

### 19.2. Khi đang chạy

- [ ] Assignment logging, unique IDs và **sample ratio** được kiểm tra.
- [ ] Tỷ lệ delivered, redeemed và **control contamination** được audit riêng.
- [ ] Có phát hiện lỗi voucher apply, fake bookings, refund/cancel, supply shortage.
- [ ] Không phân nhánh lại theo click/open/redeem hoặc outcome sau randomization.
- [ ] Event-time/ingestion-time coverage tương tự giữa hai arm.
- [ ] Không cherry-pick days, outcomes, subgroups hoặc dừng ngẫu hứng theo p-value.
- [ ] Có lịch chạy đồng thời của CRM/product/marketing để điều tra interference.
- [ ] Không giảm chất lượng dịch vụ cho control trái policy.

### 19.3. Khi khóa dữ liệu và phân tích

- [ ] Bảng phân tích **một dòng/customer đã randomize**; không loại người không mở email.
- [ ] Cả hai nhánh có đủ observation window và cùng conversion definition.
- [ ] Không còn duplicate assignment hoặc JOIN explosion.
- [ ] SRM/attrition/crossover/contamination được báo như **quality checks**, không giấu.
- [ ] **N_T, N_C, X_T, X_C** cộng đúng 2.000 và 280 trong fixture.
- [ ] **ITT conversion rates 16%/12%, absolute lift 4pp, relative lift 33,33%** được ghi rõ đơn vị.
- [ ] **Khoảng bất định** phù hợp randomization unit, pre-spec analysis plan.
- [ ] **Discount cost tất cả redemptions** và ops/margin/returns được tính đúng policy.
- [ ] Báo **incremental bookings ≈40**, **profit điểm ước lượng 3 triệu VND**, **break-even 2,5pp** trong fixture.
- [ ] Không gọi 140 redemptions là 140 đơn incremental.
- [ ] Không lấy confidence interval của lift làm bằng chứng profit chắc chắn dương.
- [ ] Kiểm tra long-run retention, supply/guardrails và khả năng mở rộng.

### 19.4. Khi quyết định hoặc công bố

- [ ] Có **target population và policy scope** rõ trong câu kết luận.
- [ ] Có phân biệt **attribution, incrementality và economics**.
- [ ] Có cả **effect size, CI, denominator, cost assumption, data quality** và trade-offs.
- [ ] Có quyết định go/iterate/stop **có điều kiện**, không chỉ p-value.
- [ ] Có quy tắc follow-up kiểm tra khi scale, tránh mất no-offer counterfactual ngay lập tức.
- [ ] Tên chiến dịch, experiment_id, randomization version, analysis cutoff và người phụ trách được lưu.
- [ ] Không suy từ một nhóm người đã redeem ra hành vi/cơ hội mua của người không đủ điều kiện.

## 20. Bài tập thực hành

**Bài A–D** dùng đúng fixture chính **2.000 khách hàng, 1.000 T/1.000 C, 160/120 bookings, 900 delivered, 140 redeemed, 200.000 VND contribution trước ưu đãi, 30.000 VND mỗi redemption và 800.000 VND ops**. **Bài E–H** là các tình huống độc lập; không cộng số liệu của chúng vào fixture.

### Bài A — Attribution, redemption và incrementality

1. Phân biệt **140 redeemed bookings**, **160 treatment bookings** và **40 incremental bookings ước lượng**.
2. Câu “ưu đãi tạo thêm 140 bookings vì 140 người dùng mã” sai ở đâu?
3. Có thể chỉ ra chính xác **40 khách nào** trong treatment là khách tăng thêm không?
4. Nếu một user đã định mua trước khi nhận voucher, nhưng dùng mã khi thanh toán, redemption báo điều gì, và incrementality cần bằng chứng nào?
5. Cần điều kiện gì để nhóm no-offer control đại diện cho counterfactual của treatment?

### Bài B — Tính ITT, relative lift và CI

Cho:

- Treatment: **160/1.000** khách booking thành công.
- Control: **120/1.000** khách booking thành công.
- Đơn vị randomization là khách độc lập, phân bổ 50:50.
- Dùng xấp xỉ normal/Wald unpooled \(z_{0.975}\approx1,96\).

Yêu cầu:

1. Tính conversion rate từng nhánh.
2. Tính **absolute lift** theo điểm phần trăm và **relative lift** theo phần trăm.
3. Tính incremental booking ước lượng trên 1.000 khách treatment.
4. Tính SE của chênh lệch tỷ lệ, khoảng 95% approximate.
5. Giải thích vì sao CI 95% không đồng nghĩa “95% xác suất mức tăng thật nằm trong khoảng”.
6. Nếu muốn triển khai cho **4.000 khách mới tương tự**, có thể nhân hiệu ứng điểm ước lượng ra bao nhiêu booking tăng thêm *theo giả định*, và vì sao không thể đảm bảo số đó?

### Bài C — Voucher cost và lợi nhuận tăng thêm

Giả sử một converter có đúng một booking:

- Contribution trước ưu đãi = **200.000 VND/booking**.
- Số booking tăng thêm ước lượng = **40**.
- 140 booking redeemed, discount **30.000 VND/redeemed booking**.
- Ops cost riêng chương trình = **800.000 VND**.

1. Tính incremental contribution trước ưu đãi.
2. Tính **toàn bộ** voucher cost và campaign cost.
3. Tính net incremental profit điểm ước lượng.
4. Tính incremental cost per extra booking và ROI theo định nghĩa bài.
5. Tính **break-even absolute lift** trên 1.000 treatment customers.
6. Nếu lower CI của lift là +0,96pp, có thể khẳng định profit dương không?
7. Tại sao chỉ tính discount 40×30.000 là sai?

### Bài D — Delivery failure và sai lệch chọn mẫu

Trong fixture, treatment 1.000 khách:

- **900** nhận được offer: **148 converted**.
- **100** không nhận được offer: **12 converted**.
- **140** người redeemed và tất cả có booking.
- Control **1.000** khách: **120 converted**, không nhận offer.

1. Tính delivery rate.
2. Tính booking rate trong nhóm treatment **delivered** và **not delivered**.
3. Tính phép so delivered-vs-control; nó có phải ITT không?
4. Tính ITT đúng theo assignment.
5. Vì sao so **140/140 redeemed** với control CVR là sai?
6. Những giả định mạnh nào cần có nếu muốn ước lượng CACE/LATE từ assignment và receipt?

### Bài E — SRM và denominator khi phân bổ lệch (tình huống độc lập)

Một experiment khác có **2.000 customers**, cấu hình phân bổ kỳ vọng 50:50, nhưng trong analysis table:

- Treatment: **1.200 customers**, **192 conversions**.
- Control: **800 customers**, **96 conversions**.

1. Tính conversion rate và absolute lift của hai nhóm.
2. Nếu lấy \(192-96=96\) làm số conversions incremental, sai ở đâu?
3. Ước lượng incremental bookings trên quy mô 1.200 treatment với chênh tỷ lệ quan sát.
4. Tính SRM chi-square gần đúng với expected counts 1.000/1.000.
5. Nêu ít nhất bốn nguyên nhân cần điều tra trước khi tin kết quả.
6. Có thể sửa SRM bằng cách “chọn ngẫu nhiên 800 người từ 1.200 treatment rồi báo bình thường” không?

### Bài F — Thiếu follow-up (tình huống độc lập)

Một kỳ khác có 1.000 người mỗi nhánh:

- Treatment: **160 known conversions, 20 outcomes unknown**, phần còn lại confirmed non-converted.
- Control: **120 known conversions, 10 outcomes unknown**, phần còn lại confirmed non-converted.

1. Nếu gán unknown=0 cho cả hai nhánh, lift sẽ bằng bao nhiêu?
2. Tính **worst-case lower bound** cho lift (missing treatment không convert, missing control đều convert).
3. Tính **best-case upper bound**.
4. Đây có phải confidence interval 95% không?
5. Cần kiểm tra gì trước khi công bố outcome 30 ngày đã “đủ trưởng thành”?

### Bài G — Spillover và đúng đơn vị ngẫu nhiên (tình huống độc lập)

Một marketplace có:

- Một hộ gia đình sử dụng 3 tài khoản và thường chia sẻ voucher.
- Nhiều người cùng cạnh tranh các listing chỉ còn 1–2 đơn vị.
- CRM gửi lại voucher cho khách control qua một automation không biết assignment.

1. Vì sao randomize theo từng account/user dễ làm control bị nhiễm?
2. Nếu randomize theo **household**, có thể dùng 3 users trong một household như ba quan sát randomization độc lập để tính CI không?
3. Nếu supply interference xảy ra giữa các hộ, household randomization đã đủ chưa?
4. Nêu hai lựa chọn thiết kế khác có thể hữu ích khi spillover theo thị trường cao.
5. Nêu ba guardrails ngoài booking count.
6. Có nên loại ngay những khách control đã nhận voucher để làm “control sạch” không? Vì sao?

### Bài H — Ra quyết định với CI, nhiều subgroup và lợi nhuận (tình huống độc lập)

Nhóm marketing trình bày:

> “Tại ngày thứ 8, p-value nhỏ hơn 0,05 nên chúng tôi dừng sớm. Trong 20 subgroup chỉ có nhóm G7 p<0,05, vì thế ưu đãi chỉ có tác dụng với G7. Chúng tôi không cần báo margin vì conversion tăng 33%. Nếu tăng giá trị voucher từ 30.000 lên 60.000 thì uplift vẫn +4pp, nên booking sẽ giữ nguyên mà mọi người hài lòng hơn. Hãy triển khai cho toàn thị trường ngay.”

1. Chỉ ra ít nhất **bảy lỗ hổng** trong lập luận.
2. Tính **lợi nhuận điểm ước lượng** trong fixture nếu chỉ đổi voucher từ 30.000 lên **60.000 VND**, nhưng tạm giữ số redeemed và incremental bookings như cũ.
3. Tính break-even lift trong kịch bản voucher 60.000.
4. Tại sao đây chỉ là **sensitivity**, không phải dự báo phản ứng khách hàng?
5. Đề xuất quyết định có điều kiện, có ít nhất ba kiểm tra phải đạt trước khi scale.

### Tự đối chiếu

<details>
<summary>Đáp án và hướng dẫn</summary>

**Bài A.** **140 redeemed** là số booking được giảm giá, **160 treatment conversions** là số khách treatment có booking, còn **40 incremental bookings** là chênh ước lượng so phản thực control \((160/1000-120/1000)\times1000\). Không biết chính xác 40 khách nào là incremental vì mỗi người chỉ có một potential outcome được quan sát; một người vốn mua có thể vẫn redeem. Để đánh giá causality cần phân bổ ngẫu nhiên trước outcome, control không nhận offer, consistency, measurement giống nhau, no interference đáng kể, attrition/contamination được kiểm tra và target population phù hợp. Voucher tracking chỉ chứng minh redemption.

**Bài B.** Treatment **16%**, control **12%**. Absolute lift **+4 điểm phần trăm**, relative lift \((.16-.12)/.12≈33,33\%\). Incremental bookings **40/1.000 treatment**. Sai số chuẩn unpooled \(\sqrt{.16(.84)/1000+.12(.88)/1000}=\sqrt{.00024}\approx.01549\), tức **1,549pp**. Khoảng normal 95% \(.04\pm1.96(.01549)\approx[.0096,.0704]\), tương ứng **+0,96pp đến +7,04pp**. Theo frequentist interpretation, procedure có coverage xấp xỉ 95% trong repeated sampling dưới giả định, không cho xác suất hậu nghiệm trên tham số. Nếu effect không đổi, 4.000 khách tương tự có ước lượng điểm **4.000×.04=160 bookings tăng thêm**; không đảm bảo do sampling uncertainty, market/supply constraints, population shift và delivery effects.

**Bài C.** Incremental contribution **40×200.000=8.000.000 VND**. Voucher cost **140×30.000=4.200.000 VND**; thêm ops 800.000 ⇒ tổng campaign cost **5.000.000 VND**. Net incremental profit **8.000.000−5.000.000=+3.000.000 VND**. iCPA **5.000.000/40=125.000 VND/booking tăng thêm**; ROI theo định nghĩa bài **3/5=60%**. Break-even \(5.000.000/(1000×200.000)=0,025=+2,5pp\), tương đương ít nhất 25 bookings tăng thêm. Lower CI +0,96pp dưới break-even, nên chưa khẳng định profit dương với độ tin cậy mong muốn. Nếu chỉ lấy 40×30.000 làm voucher cost, phép tính **bỏ sót chi phí của 100 lượt redemption còn lại**; không có cơ sở để gán chính xác lượt redemption nào là incremental hoặc nonincremental, vì 40 là ước lượng hiệu ứng aggregate.

**Bài D.** Delivery success **900/1.000=90%**. Delivered booking rate **148/900≈16,44%**, not delivered **12/100=12%**. Delivered-vs-control \(148/900−120/1000≈4,44pp\), **không phải ITT** vì delivery là biến sau assignment. ITT đúng \(160/1000−120/1000=+4pp\). Redeemed group **140/140=100% booking by definition** vì chỉ redeem trên booking hoàn tất; đem so 100% với 12% tạo selection/collider bias. Muốn CACE/LATE cần xem randomized encouragement, monotonicity, exclusion restriction, no interference, first-stage, measurement validity và các giả định định danh; không tự lấy 4pp/90%.

**Bài E.** Tỷ lệ treatment **192/1.200=16%**, control **96/800=12%**, chênh **+4pp**. Lấy difference counts **96** sai vì mẫu số khác; trên quy mô 1.200 treatment, incremental bookings ước lượng **1.200×(.16−.12)=48**, nếu thiết kế thật được xác minh. SRM chi-square với expected 1.000/1.000: \((1200−1000)^2/1000+(800−1000)^2/1000=40+40=80\), rất bất thường dưới assignment 50:50 thông thường. Điều tra **eligibility filter sau assignment, allocation config, ID duplication, assignment logging, device/region, bot filtering, cross-over, event drop**. Không tự rút 800 treatment để “sửa” SRM vì làm mất thông tin và không khắc phục nguồn bias; kiểm tra pipeline và randomization design trước.

**Bài F.** Nếu unknown đều gán 0, lift giả sẽ là \(160/1000−120/1000=+4pp\). Lower bound: \(160/1000−130/1000=+3pp\). Upper bound: \(180/1000−120/1000=+6pp\). **[3pp,6pp] là bounds dữ liệu thiếu**, không phải confidence interval. Cần kiểm tra đủ window 30 ngày, cutoff, payment completion, refunds, ingestion lateness, event source coverage, missingness theo arm và reconciliation với nguồn giao dịch; không dùng missing=0 vô điều kiện.

**Bài G.** Các users cùng household chia sẻ voucher có **treatment interference/contamination**; randomize theo user/account dễ làm người control nhận treatment gián tiếp. Household randomization có **n độc lập ở cấp household**, không dùng 3 users như 3 independent clusters. Nếu supply cạnh tranh giữa hộ, vẫn có interference liên hộ, cần xem **geo/market-level holdout**, **switchback** hoặc thiết kế market saturation phù hợp. Guardrails: **stockouts/unfulfilled demand, cancellations/refunds, complaint/CSAT, supplier experience, fraud, contribution**. Không đơn giản xóa control bị nhiễm vì làm mất randomization; cần báo contamination và phân tích theo plan, điều tra nguyên nhân, cân nhắc lại design.

**Bài H.** Lỗi gồm: (1) stopping khi p nhỏ tùy tiện; (2) không đủ pre-specified horizon; (3) multiple testing 20 subgroups; (4) subgroup p<0,05 khác subgroup p>0,05 không chứng minh interaction; (5) bỏ qua margin/discount cost; (6) 33% relative ≠ 33pp; (7) giả định voucher cao không đổi redemption/lift; (8) không xem profit CI; (9) không xem supply spillover/guardrails; (10) scale ngoài eligible population; (11) thiếu SRM/contamination QA. Với voucher 60k giả định vẫn 140 redemptions, discount **8.400.000 VND**, ops **800.000**, cost **9.200.000**, incremental contribution **8.000.000**, net **−1.200.000 VND**. Break-even \(9.200.000/(1000×200.000)=.046=+4,6pp\), cao hơn observed +4pp. Đây là **sensitivity giữ mọi thứ khác cố định**, không phải dự báo: tăng voucher có thể đổi conversions, redemption, profitability và cohort composition. Khuyến nghị **không scale toàn thị trường dựa vào kết luận hiện tại**; kiểm tra plan/stopping, SRM/contamination, đủ 30 ngày, margin/discount/cancellation, profit uncertainty, chất lượng nguồn cung và cân nhắc thử nghiệm các mức voucher theo thiết kế có đủ power.

</details>

## 21. Ghi nhớ

- **Attributed hoặc redeemed conversions không phải incremental conversions.** Nhiều khách hàng có thể mua dù không có ưu đãi.
- **Randomized no-offer control** cung cấp ước lượng phản thực nếu assignment, suppression, outcome measurement, maturity và no-interference assumptions phù hợp.
- **Estimand chính là ITT theo nhóm đã phân bổ**, không phải theo người mở email, nhận offer hoặc dùng mã.
- Trong fixture, **T 160/1.000=16%**, **C 120/1.000=12%** ⇒ **+4pp absolute lift**, **+33,33% relative lift**, khoảng **40 bookings tăng thêm**, **khác 140 lượt redeem**.
- Xấp xỉ Wald 95% cho lift là **+0,96 đến +7,04pp**; độ bất định cần đi cùng sample size và giả định thiết kế.
- **Chi phí voucher phải trừ cho cả 140 redemptions**: 4,2 triệu VND, cộng 0,8 triệu VND ops; contribution tăng thêm 8 triệu ⇒ **profit điểm ước lượng +3 triệu VND**.
- **Ngưỡng hòa vốn +2,5pp** nằm trên cận dưới khoảng lift, nên không coi profit dương là chắc chắn hoặc dùng p-value duy nhất để scale.
- **SRM, contamination, cross-over, right censoring, tracking gaps, source supply interference** có thể phá hỏng hoặc đổi ý nghĩa estimate dù công thức tính chính xác.
- **CACE/LATE, as-treated, per-protocol** đòi các giả định/phương pháp riêng; không thay thế ITT khi chỉ biết delivery 90%.
- **Cohort, margin, horizon, guardrails, quyền riêng tư và tính công bằng** phải được cân nhắc trước khi đề xuất rollout.
- **Conversion lift là một outcome**, không thay trực tiếp cho incremental profit, incremental LTV hay ad-channel incrementality.

Trước khi quyết định triển khai ưu đãi, hãy hỏi: **“Nếu không gửi mã giảm giá, bao nhiêu khách vẫn sẽ mua; chênh lệch thực sự là bao nhiêu trên toàn bộ người được phân bổ; và sau khi trừ tiền trợ giá cho cả những người vốn sẽ mua, còn bao nhiêu lợi ích tăng thêm — với độ bất định nào?”**








