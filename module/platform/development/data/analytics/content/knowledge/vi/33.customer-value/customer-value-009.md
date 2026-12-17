# Đánh giá chiến dịch theo nhóm khách hàng và giá trị tăng thêm

## Mục tiêu học tập

Một chiến dịch gửi ưu đãi và gợi ý nơi thuê có thể tạo **100 lượt đặt thuê hợp lệ từ 600 người nhận thông điệp**. Nhưng liệu cả 100 lượt đó **do chiến dịch tạo thêm**? Nếu cùng 600 người ấy không nhận chiến dịch, nhiều người vẫn có thể đặt thuê theo nhu cầu sẵn có. Bài toán quản trị không chỉ là “chiến dịch có bao nhiêu booking”, mà là:

> **Nếu triển khai chiến dịch so với không triển khai, số booking và giá trị đóng góp ròng tăng thêm bao nhiêu, ở nhóm khách hàng nào, với độ bất định nào?**

Đây là trọng tâm của **incrementality analysis** và **heterogeneous treatment effects** trong đánh giá chiến dịch. Bài thuộc chương **Giá trị khách hàng** của dịch vụ **DATA_ANALYTICS**: chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, rồi đưa ra khuyến nghị có căn cứ.

Sau bài, bạn có thể:

1. Phân biệt **booking/doanh thu được gán cho chiến dịch** (*attributed*) với **booking và lợi nhuận tăng thêm so với đối chứng** (*incremental*).
2. Xác định **tập khách hàng đủ điều kiện**, phân khúc **trước can thiệp**, nhóm treatment, nhóm holdout và mốc bắt đầu quan sát.
3. Tính **conversion lift** theo **điểm phần trăm** và tương đối, **incremental bookings**, **incremental contribution**, **incremental net value** và **ROI trên chi phí chiến dịch**.
4. Áp dụng nguyên tắc **intention-to-treat (ITT)**: phân tích theo nhánh được gán, không chỉ theo người đã mở tin/nhấp link.
5. Đánh giá khác biệt giữa các nhóm khách hàng bằng **ước lượng tác động theo phân khúc**, khoảng tin cậy và kiểm định **interaction**, không nhầm “một nhóm có p-value nhỏ còn nhóm kia không” với tác động khác nhau.
6. Xây SQL lấy outcome từ **ledger đơn hàng** và assignment table đúng grain; tái tạo kết quả bằng **Python/pandas** và **R base**.
7. Xử lý vấn đề **selection bias**, **sample ratio mismatch**, can thiệp chồng lấn, chi phí ưu đãi, hoàn/hủy đơn, maturation, nhiều phép so sánh và tình huống không có nhóm đối chứng.
8. Đề xuất hướng hành động **có điều kiện theo bằng chứng**, nêu rõ giới hạn, rủi ro và các chỉ số cần đo tiếp.

**Toàn bộ khách hàng, booking, chi phí và số liệu trong bài là giả định phục vụ học tập**, không phải kết quả của chiến dịch hay dữ liệu nội bộ thực tế. Không suy rộng tác động từ bộ dữ liệu nhân tạo sang sản phẩm mà chưa kiểm định.

## 1. Đúng câu hỏi: hiệu quả quan sát và hiệu quả tăng thêm

### 1.1. Hai báo cáo có thể kể hai câu chuyện khác nhau

**Báo cáo attribution** thường hỏi:

- Bao nhiêu người mở email, nhấp push hoặc xem landing page?
- Bao nhiêu booking được gắn với mã chiến dịch?
- Tổng giá trị booking của nhóm từng tương tác là bao nhiêu?

**Báo cáo incrementality** hỏi:

- Nếu không gửi chiến dịch cho cùng tập khách hàng đủ điều kiện, họ **vẫn tạo ra bao nhiêu booking**?
- Chênh lệch giữa **có chiến dịch** và **không có chiến dịch** là bao nhiêu?
- Sau khi trừ **chi phí tăng thêm**, giá trị ròng có còn dương không?

Attribution có ích để mô tả hành trình và vận hành kênh, nhưng **không tự tạo ra counterfactual**.

Ví dụ: 50 người dùng nhấp một email rồi đặt thuê. Không thể kết luận email đã tạo **50 booking tăng thêm**: một số người có thể chủ động quay lại đặt thuê dù không nhận email.

### 1.2. Counterfactual và kết quả tiềm năng

Với mỗi khách hàng `i`:

- `Y_i(1)`: kết quả nếu **được gán nhận** chiến dịch.
- `Y_i(0)`: kết quả nếu **được gán holdout** và không nhận chiến dịch đang đánh giá.

Trong bài, `Y_i(z)` trước hết là biến nhị phân bằng **1 nếu có ít nhất một booking hợp lệ trong 30 ngày**, bằng **0 nếu không**.

Tác động cá nhân về mặt khái niệm:

\[
\tau_i=Y_i(1)-Y_i(0).
\]

Ta **không đồng thời quan sát cả `Y_i(1)` và `Y_i(0)` cho một người trong cùng tình huống**. Vì vậy, để ước lượng tác động trung bình, cần một thiết kế đối chứng hợp lệ.

**Ngẫu nhiên hóa trong tập khách hàng đủ điều kiện** làm hai nhánh, theo kỳ vọng, có cùng phân phối yếu tố đã biết và chưa biết trước chiến dịch. Nhờ đó, chênh lệch kết quả trung bình giữa nhánh được gán treatment và holdout có thể ước lượng **tác động của việc được gán chiến dịch** dưới các giả định phù hợp.

### 1.3. ITT khác hiệu quả trên người thật sự mở thông điệp

Giả sử 200 người được gán treatment, nhưng chỉ 80 người mở tin:

- **ITT:** vẫn phân tích **cả 200 người được gán treatment**.
- **Openers-only:** chỉ dùng 80 người đã mở tin.

Người tự mở tin thường khác người không mở về nhu cầu, thời gian online hoặc khả năng mua. So **80 người mở tin** với holdout sẽ phá vỡ cân bằng do randomization, vì **“mở tin” xảy ra sau phân nhóm**.

**Estimand chính của bài:** tác động **do được gán vào chương trình chiến dịch** trên mỗi người đủ điều kiện, tính theo ITT. Nếu muốn tác động của việc **thật sự nhận/đọc thông điệp**, cần thiết kế và giả định bổ sung (ví dụ instrumental variables khi phù hợp), không lọc hậu nghiệm rồi gọi là causal effect.

### 1.4. Phân khúc phải được xác định trước treatment

Giả sử doanh nghiệp muốn đánh giá riêng:

- **Khách mới tiếp cận**: tài khoản đủ điều kiện mới, chưa có nhiều hoạt động.
- **Khách đang tương tác**: đã xem listing hoặc liên hệ gần đây.
- **Khách ngủ đông**: từng hoạt động nhưng không còn hoạt động đủ điều kiện trong cửa sổ hiện tại.

Các nhóm phải được **khóa tại thời điểm eligibility trước phân ngẫu nhiên**, có điều kiện rõ và loại trừ nhau. Không chia nhóm theo **“đã nhấp email”**, **“đã dùng ưu đãi”**, **“đã đặt thuê”** hoặc theo điểm số được cập nhật **sau khi nhận chiến dịch** rồi so uplift như thể đó là phân nhóm trước can thiệp.

**Trong bộ toy chính, ba nhãn nhóm đã được gán trước và không thay đổi trong 30 ngày đánh giá.** Đây là giả định để học cách tính, không phải kết quả phân khúc đo được từ dữ liệu người dùng thật.

## 2. Chọn metric và thiết kế đo trước khi gửi chiến dịch

### 2.1. Đối tượng, thời gian và đơn vị phân ngẫu nhiên

Giả định một đợt thí nghiệm:

- **Thời điểm gán treatment:** 01/09/2026 00:00 theo `Asia/Ho_Chi_Minh`.
- **Population:** 1.200 tài khoản đủ điều kiện duy nhất, không phải bot/test, mỗi người đúng một `canonical_user_id` và không thuộc chiến dịch can thiệp xung đột.
- **Phân tầng:** ba nhóm trước treatment, mỗi nhóm **400 người**.
- **Randomization:** trong từng nhóm, **200 người được gán treatment và 200 người holdout**; xác suất được gán treatment là **50% trong từng nhóm**.
- **Outcome window:** `[01/09/2026 00:00, 01/10/2026 00:00)` theo giờ HCMC, gồm 30 ngày lịch.
- **Maturation:** booking trong cửa sổ đã qua kiểm tra hủy/hoàn và ingest theo thời điểm chốt giả định; nếu không, không gọi là final.
- **Primary outcome:** có ít nhất **một booking thuê hợp lệ** trong 30 ngày kể từ assignment; một user được đếm tối đa **một conversion**.
- **Financial outcome:** contribution margin từ booking hợp lệ sau **chi phí biến đổi vận hành/fulfillment/thanh toán/hoàn tiền liên quan**, nhưng **trước chi phí tăng thêm của chiến dịch**.
- **Campaign incremental cost:** **20.000 VND trên mỗi user được gán treatment**, đã gộp chi phí tăng thêm về gửi/ưu đãi/phục vụ của chiến dịch trong toy; holdout không chịu chi phí đó.

**Mọi giả định về ledger và chi phí trên chỉ đúng trong ca minh họa.** Trong dữ liệu thật, chi phí khuyến mại theo người dùng, thưởng theo booking, phí agency hoặc thay đổi hành vi hoàn/hủy có thể phức tạp hơn; cần lấy từ sổ chi phí và chính sách ghi nhận doanh thu.

### 2.2. Phân biệt số booking, số user chuyển đổi, GMV và margin

Một người có thể đặt nhiều lần. Khi đó:

- **Unique converters** = số user có `≥1` booking hợp lệ.
- **Booking count** = số booking hợp lệ, có thể lớn hơn converter count.
- **GMV** = tổng giá trị giao dịch trước các khoản điều chỉnh, **không phải lợi nhuận**.
- **Revenue** = doanh thu được ghi nhận theo chính sách kế toán, khác GMV.
- **Contribution margin** = phần đóng góp còn lại sau các chi phí biến đổi xác định.

**Trong toy:** mỗi user có tối đa **một booking hợp lệ** trong cửa sổ, nên **booking count = unique converters**. Không mặc định giả định này khi áp dụng trên dữ liệu thực.

### 2.3. Primary metric và guardrails

Một kế hoạch phân tích có thể công bố trước:

| Vai trò | Chỉ số | Mục đích |
|---|---|---|
| **Primary** | Booking conversion trong 30 ngày | Có thêm người thực sự đạt outcome không? |
| **Business decision** | Incremental net contribution trên mỗi người được gán treatment | Giá trị tăng thêm sau chi phí có dương không? |
| Secondary | Contribution margin trước campaign cost | Booking mang lại giá trị trước chi phí chiến dịch bao nhiêu? |
| Secondary | Incremental bookings / 1.000 assigned users | Dễ diễn giải mức tăng chuyển đổi tuyệt đối |
| Guardrail | Hủy/hoàn, liên hệ spam, khiếu nại, unsubscribes | Tránh “tăng booking” nhưng làm hỏng trải nghiệm |
| Diagnostic | Delivery, opens, clicks, coupon redemption | Hiểu cơ chế/vận hành; **không thay ITT** |

**Không quyết định sau khi nhìn kết quả** rằng metric nào “có ý nghĩa thống kê nhất” thì sẽ trở thành primary. Với nhiều metric và phân khúc, cần kế hoạch ưu tiên và xử lý multiple comparisons.

### 2.4. Đơn vị phân ngẫu nhiên phải khớp đơn vị tác động

Nếu cùng một người dùng hai thiết bị, gán khác nhánh ở device-level sẽ gây **contamination**. Nếu một người thuê nhà có nhiều tài khoản, cần chính sách identity rõ. Nếu tác động lan qua **chủ nhà, listing hoặc một hộ gia đình**, randomization ở user-level có thể vi phạm giả định **không can thiệp giữa các đơn vị**.

Ví dụ một chủ nhà có số phòng hạn chế: treatment khiến người A đặt được phòng thì người B trong control có thể mất cơ hội. Khi đó treatment **có thể ảnh hưởng outcome của control**, và chênh lệch user-level không còn là hiệu ứng không giao thoa đơn giản. Có thể cần randomization theo marketplace/cluster, switchback hoặc thiết kế chuyên biệt.

## 3. Bộ dữ liệu giả định nhất quán: ba nhóm, 1.200 người

### 3.1. Dữ liệu tổng hợp theo assignment

Mỗi nhóm có **400 khách hàng**, phân 200 treatment/200 control. Phía treatment nhận chương trình; holdout không nhận chính chiến dịch này nhưng vẫn có thể sử dụng sản phẩm và đặt thuê theo nhu cầu tự nhiên.

| Phân khúc trước chiến dịch | Treatment user | Treatment booking | Holdout user | Holdout booking | Margin/booking hợp lệ |
|---|---:|---:|---:|---:|---:|
| **Mới tiếp cận** | 200 | **32** | 200 | **20** | **300.000 VND** |
| **Đang tương tác** | 200 | **50** | 200 | **40** | **600.000 VND** |
| **Ngủ đông** | 200 | **18** | 200 | **10** | **800.000 VND** |
| **Tổng** | **600** | **100** | **600** | **70** | **Không có một mức margin chung** |

**Chú ý về margin:** 300.000/600.000/800.000 VND là **biên đóng góp trên mỗi booking hợp lệ** **cố định trong từng phân khúc và như nhau giữa hai nhánh** của ví dụ nhân tạo. Trong thực tế, margin có thể thay đổi rất mạnh theo đơn hàng và giữa treatment/control; cần tính **margin từ ledger trên mỗi user** thay vì nhân conversion với một giá trị cố định tùy tiện.

### 3.2. Số tiền gốc được tạo từ giả định

| Phân khúc | Treatment contribution | Holdout contribution | Campaign cost của 200 treatment |
|---|---:|---:|---:|
| **Mới tiếp cận** | 32 × 300.000 = **9,6 triệu** | 20 × 300.000 = **6,0 triệu** | 200 × 20.000 = **4,0 triệu** |
| **Đang tương tác** | 50 × 600.000 = **30,0 triệu** | 40 × 600.000 = **24,0 triệu** | **4,0 triệu** |
| **Ngủ đông** | 18 × 800.000 = **14,4 triệu** | 10 × 800.000 = **8,0 triệu** | **4,0 triệu** |
| **Tổng** | **54,0 triệu** | **38,0 triệu** | **12,0 triệu** |

**Tất cả số tiền trong các bảng là VND**, dùng triệu VND chỉ để hiển thị ngắn. Không trộn chúng với GMV hoặc revenue. Contribution của holdout là **giá trị quan sát ở người đối chứng**, không phải chi phí của chiến dịch.

### 3.3. Cấu trúc thời gian và tính đầy đủ

Trong toy, giả định:

- Assignment diễn ra **trước** mọi outcome đang đếm.
- Không có can thiệp bên ngoài khác khác biệt giữa hai nhánh.
- Người đủ điều kiện ở hai nhánh được theo dõi đủ **30 ngày**.
- Booking có `booking_id` duy nhất, không nhân đôi khi join event hoặc khoản thanh toán.
- Booking hủy/hoàn không được tính là hợp lệ; margin sau các điều chỉnh tương ứng.
- Chi phí 20.000 VND **được tính trên mỗi treatment-assigned user**, kể cả không mở tin, và **đã bao gồm các chi phí campaign incremental** mà bài cần xét.
- Không cộng thêm ngân sách cố định ngoài bảng; nếu có fixed cost, phải trừ riêng và nêu rõ.

Nếu bỏ một giả định này trong dữ liệu thực, phép tính có thể cần điều chỉnh. **Bộ toy dùng để dạy cách phân rã, không phải minh chứng rằng những giả định ấy luôn đúng.**

## 4. Conversion lift theo từng nhóm và toàn chiến dịch

### 4.1. Tác động tuyệt đối và tương đối

Với nhóm `g`:

\[
\widehat p_{T,g}
=\frac{\text{booking converters ở treatment}}{n_{T,g}},
\quad
\widehat p_{C,g}
=\frac{\text{booking converters ở holdout}}{n_{C,g}}.
\]

**Absolute lift** (*risk difference*) là:

\[
\boxed{
\widehat\Delta_g
=\widehat p_{T,g}-\widehat p_{C,g}
}.
\]

**Relative lift** là:

\[
\widehat L_g
=\frac{\widehat p_{T,g}-\widehat p_{C,g}}
{\widehat p_{C,g}},
\]

chỉ có nghĩa khi `\widehat p_{C,g}>0`. Nếu control rate bằng 0 thì relative lift **không xác định**, không dùng vô cực hoặc một số % lớn tùy ý làm headline.

### 4.2. Mới tiếp cận

\[
\widehat p_{T,N}=32/200=16\%,\qquad
\widehat p_{C,N}=20/200=10\%.
\]

\[
\boxed{\widehat\Delta_N=16\%-10\%=+6\text{ điểm phần trăm}}.
\]

\[
\widehat L_N=\frac{0{,}06}{0{,}10}=\boxed{+60\%\text{ tương đối}}.
\]

**Không nói “tăng 60 điểm phần trăm”**: đó là **60% tương đối**, khác **+6 điểm phần trăm tuyệt đối**.

### 4.3. Đang tương tác

\[
\widehat p_{T,E}=50/200=25\%,\qquad
\widehat p_{C,E}=40/200=20\%.
\]

\[
\widehat\Delta_E=\boxed{+5\text{ điểm phần trăm}},\qquad
\widehat L_E=\frac{0{,}05}{0{,}20}=\boxed{+25\%}.
\]

### 4.4. Ngủ đông

\[
\widehat p_{T,D}=18/200=9\%,\qquad
\widehat p_{C,D}=10/200=5\%.
\]

\[
\widehat\Delta_D=\boxed{+4\text{ điểm phần trăm}},\qquad
\widehat L_D=\frac{0{,}04}{0{,}05}=\boxed{+80\%}.
\]

**Ngủ đông có relative lift lớn nhất trong toy (+80%)**, nhưng **absolute lift nhỏ nhất (+4 pp)**. Điều này không mâu thuẫn: tỷ lệ nền của holdout ngủ đông chỉ 5%.

### 4.5. Toàn chiến dịch

Trong toàn bộ 600 treatment và 600 holdout:

\[
\widehat p_T=\frac{100}{600}
=16{,}6667\%,\qquad
\widehat p_C=\frac{70}{600}
=11{,}6667\%.
\]

\[
\boxed{
\widehat\Delta
=\frac{100}{600}-\frac{70}{600}
=\frac{30}{600}
=+5\text{ điểm phần trăm}
}.
\]

\[
\boxed{
\widehat L=\frac{30}{70}
\approx+42{,}86\%\text{ tương đối}
}.
\]

Do tất cả nhóm đều có **200 treatment và 200 control**, pooled absolute lift là trung bình đều:

\[
(6+5+4)/3=\boxed{5\text{ pp}}.
\]

**Không suy công thức trung bình đều cho trường hợp segment size hoặc treatment propensity khác nhau.** Khi phân tầng không cân, phải xác định **trọng số target population**, xem thêm mục 8.

### 4.6. Incremental booking count: mở rộng trên bao nhiêu người?

Với **200 treatment-assigned users ở mỗi phân khúc** và allocation 1:1:

\[
\widehat{IB}_g
=n_{T,g}
(\widehat p_{T,g}-\widehat p_{C,g}).
\]

| Phân khúc | Absolute lift | Booking tăng thêm ước lượng trong 200 treatment |
|---|---:|---:|
| **Mới tiếp cận** | +6 pp | 200 × 0,06 = **12** |
| **Đang tương tác** | +5 pp | 200 × 0,05 = **10** |
| **Ngủ đông** | +4 pp | 200 × 0,04 = **8** |
| **Tổng** | +5 pp | **30** |

\[
\boxed{\widehat{IB}_{all}=12+10+8=30}.
\]

**Tại sao không phải 100 incremental bookings?** Treatment có 100 booking quan sát, nhưng holdout có 70 trên **cùng quy mô và mix phân khúc**. Theo thí nghiệm giả định, 70 booking là ước lượng **counterfactual organic bookings** nếu 600 người treatment không được gán chiến dịch, nên phần tăng ước lượng là **30**.

**30 là một ước lượng với sai số lấy mẫu**, không phải đã xác định chính xác 30 booking cá nhân nào “do chiến dịch” tạo ra.

## 5. Giá trị tăng thêm: margin, chi phí và ROI

### 5.1. Vì sao chỉ xét conversion là chưa đủ?

Đặt:

- `M_i(z)`: **contribution margin từ mọi booking hợp lệ** của khách hàng `i` trong outcome window nếu được gán nhánh `z`; trong toy là `0` hoặc một mức margin/booking cố định của phân khúc.
- `K_i(z)`: **chi phí chiến dịch tăng thêm** gắn với user theo nhánh `z`.
- `V_i(z)=M_i(z)-K_i(z)`: giá trị đóng góp sau chi phí campaign theo nhánh.

Ước lượng tăng thêm **trên mỗi người được gán treatment** ở nhóm `g`:

\[
\boxed{
\widehat{\tau}_{V,g}
=\overline{V}_{T,g}-\overline{V}_{C,g}
=
(\overline{M}_{T,g}-\overline{M}_{C,g})
-
(\overline{K}_{T,g}-\overline{K}_{C,g})
}.
\]

**Đây là ITT trên user được phân ngẫu nhiên**. Trong toy:

\[
\overline{K}_{T,g}=20.000\text{ VND/user},\qquad
\overline{K}_{C,g}=0.
\]

Nếu doanh nghiệp có chi phí chiến dịch ở cả hai nhánh, hoặc fixed cost không phân bổ, công thức cần ghi đúng chi phí **tăng thêm giữa hai chính sách**, chứ không gán control cost bằng 0 mặc định.

### 5.2. Incremental contribution trước chi phí

Do margin/booking trong mỗi phân khúc được giữ cố định giữa hai nhánh:

\[
\widehat{\Delta M}_g
=m_g(\widehat p_{T,g}-\widehat p_{C,g}).
\]

**Trên một treatment-assigned user:**

| Phân khúc | Margin/booking | Conversion uplift | Incremental contribution/user |
|---|---:|---:|---:|
| **Mới tiếp cận** | 300.000 | +6 pp | **18.000 VND** |
| **Đang tương tác** | 600.000 | +5 pp | **30.000 VND** |
| **Ngủ đông** | 800.000 | +4 pp | **32.000 VND** |

Số đóng góp ròng cần **trừ 20.000 VND chi phí tăng thêm của chiến dịch trên mỗi assigned treatment user**.

### 5.3. Net incremental value theo phân khúc

Mới tiếp cận:

\[
\begin{aligned}
\widehat{\tau}_{V,N}
&=(0{,}16-0{,}10)\times300.000-20.000\\
&=18.000-20.000\\
&=\boxed{-2.000\text{ VND/treatment user}}.
\end{aligned}
\]

Trong 200 treatment users:

\[
200\times(-2.000)=\boxed{-400.000\text{ VND}}.
\]

Đang tương tác:

\[
\begin{aligned}
\widehat{\tau}_{V,E}
&=(0{,}25-0{,}20)\times600.000-20.000\\
&=30.000-20.000\\
&=\boxed{+10.000\text{ VND/treatment user}}.
\end{aligned}
\]

Trong 200 treatment users:

\[
\boxed{+2.000.000\text{ VND}}.
\]

Ngủ đông:

\[
\begin{aligned}
\widehat{\tau}_{V,D}
&=(0{,}09-0{,}05)\times800.000-20.000\\
&=32.000-20.000\\
&=\boxed{+12.000\text{ VND/treatment user}}.
\end{aligned}
\]

Trong 200 treatment users:

\[
\boxed{+2.400.000\text{ VND}}.
\]

### 5.4. Kiểm tra trên tổng margin hai nhánh

Tổng contribution **trước campaign cost**:

\[
M_T=9{,}6+30+14{,}4
=\boxed{54\text{ triệu VND}},
\]

\[
M_C=6+24+8
=\boxed{38\text{ triệu VND}}.
\]

Vì hai nhánh có cùng quy mô và mix nhóm:

\[
\widehat{\Delta M}_{600}
=54-38=\boxed{+16\text{ triệu VND}}.
\]

Chi phí incremental:

\[
K_T=600\times20.000
=\boxed{12\text{ triệu VND}}.
\]

Do đó:

\[
\boxed{
\widehat{\text{Incremental Net Value}}_{600}
=16-12=+4\text{ triệu VND}
}.
\]

Đối soát theo phân khúc:

\[
-0{,}4+2{,}0+2{,}4
=\boxed{+4{,}0\text{ triệu VND}}.
\]

**Trên mỗi treatment-assigned user:**

\[
\widehat{\tau}_{V}
=\frac{4.000.000}{600}
\approx\boxed{+6.667\text{ VND}}.
\]

Đây là ước lượng **đóng góp ròng trung bình của chương trình trên đúng 600 người được gán treatment**, với các giả định toy. Không phải **lợi nhuận kế toán toàn công ty**, và không tính các fixed costs hay tác động dài hạn không được đưa vào mô hình.

### 5.5. ROI và incremental contribution multiple

Nếu định nghĩa:

\[
\operatorname{ROI}_{incremental}
=\frac{\text{Incremental contribution}
-\text{Incremental campaign cost}}{
\text{Incremental campaign cost}
},
\]

thì:

\[
\operatorname{ROI}_{incremental}
=\frac{16-12}{12}
=\frac13
\approx\boxed{+33{,}33\%}.
\]

Một tỷ lệ khác:

\[
\operatorname{ContributionMultiple}
=\frac{16}{12}
\approx\boxed{1{,}33\times}.
\]

**Hai thước đo khác nhau:**

- **+33,33%** là **net incremental value/campaign cost**.
- **1,33×** là **gross incremental contribution trước campaign cost/campaign cost**.

Đừng gọi tỷ lệ **16/12** là **revenue iROAS** khi tử số là **contribution margin**, không phải revenue. Muốn tính **incremental revenue ROAS**, phải có đúng doanh thu tăng thêm và spend tương ứng. Nếu spend=0, ROI tỷ số **không xác định**, dù có thể vẫn báo chênh lệch giá trị tuyệt đối.

### 5.6. Ngưỡng hòa vốn theo phân khúc

Với margin/booking cố định `m_g` và campaign cost `c_g` trên user:

\[
\widehat{\tau}_{V,g}>0
\iff
\widehat\Delta_g>\frac{c_g}{m_g}.
\]

Trong toy:

| Phân khúc | Ngưỡng conversion uplift để hòa vốn | Uplift quan sát | Net point estimate |
|---|---:|---:|---:|
| **Mới tiếp cận** | 20.000/300.000 = **6,67 pp** | **6 pp** | **Âm** |
| **Đang tương tác** | 20.000/600.000 = **3,33 pp** | **5 pp** | **Dương** |
| **Ngủ đông** | 20.000/800.000 = **2,50 pp** | **4 pp** | **Dương** |

**“Quan sát dương” chưa đủ để quyết định mở rộng**: phải xét khoảng tin cậy cho **net value**, nhiều phép so sánh, tính bền vững khi scale và rủi ro tổn hại.

### 5.7. Không dùng margin trung bình gộp sai

Margin/booking phụ thuộc phân khúc: 300k, 600k, 800k. **Không tính**:

\[
\text{incremental bookings }30
\times
\text{một “average margin” tùy chọn}
\]

nếu average đó không phù hợp với **cơ cấu incremental bookings**.

Đúng ở toy là:

\[
12\times300.000
+10\times600.000
+8\times800.000
=\boxed{16.000.000}.
\]

Với dữ liệu thật, cách mạnh nhất là tính:

\[
\overline{M}_T-\overline{M}_C
\]

**trên user-level actual margin**, kể cả **user không đặt booking có margin=0**, để tự phản ánh khác biệt kích thước đơn, hoàn/hủy và giá trị booking giữa hai nhánh. Công thức `m_g\Delta p_g` chỉ đúng với giả định margin cố định theo phân khúc của toy.

### 5.8. Không vội suy ra hiệu quả full rollout

Trong toy có **1.200 eligible users nhưng chỉ 600 treatment**. Nếu **giả định rất mạnh** rằng hiệu quả trên 600 assigned treatment giữ nguyên khi chuyển cả 1.200 người sang treatment, không có interference, không đổi mix/giá, không tăng chi phí cố định, thì một phép extrapolation sẽ là:

\[
\widehat{\text{Net Full Rollout}}
=1.200\times6.666{,}67
\approx\boxed{8\text{ triệu VND}}.
\]

**8 triệu là dự phóng dưới giả định**, không phải kết quả đã quan sát. Trong marketplace thuê nhà có **nguồn cung hữu hạn**, khi nhiều người nhận chiến dịch hơn, booking có thể dịch chuyển giữa người dùng, giá có thể đổi và chi phí phục vụ có thể tăng. Khi muốn rollout nên xem capacity, marginal costs và general equilibrium/interference.

## 6. Độ bất định: có thêm booking chưa chắc có thêm lợi nhuận

### 6.1. Khoảng tin cậy xấp xỉ cho chênh lệch hai tỷ lệ

Nếu assignment ngẫu nhiên hợp lệ và các user gần như độc lập, với một phân khúc:

\[
\widehat{\operatorname{SE}}(\widehat\Delta_g)
=\sqrt{
\frac{\widehat p_{T,g}(1-\widehat p_{T,g})}{n_{T,g}}
+
\frac{\widehat p_{C,g}(1-\widehat p_{C,g})}{n_{C,g}}
}.
\]

Khoảng tin cậy **Wald xấp xỉ 95%**:

\[
\widehat\Delta_g
\pm1{,}96\,\widehat{\operatorname{SE}}(\widehat\Delta_g).
\]

Với các tỷ lệ thấp hoặc cỡ mẫu nhỏ, Wald có thể kém chính xác. Khi dùng để báo cáo chính thức, cân nhắc phương pháp **Newcombe/score**, randomization inference hoặc bootstrap phù hợp với thiết kế; công thức trên chỉ minh họa độ bất định.

### 6.2. Tính xấp xỉ cho từng phân khúc

**Mới tiếp cận:**

\[
\begin{aligned}
SE_N&=\sqrt{
\frac{0{,}16(0{,}84)}{200}
+\frac{0{,}10(0{,}90)}{200}
}\\
&\approx0{,}03350.
\end{aligned}
\]

\[
\boxed{
CI_{95\%,N}\approx[-0{,}56;\ 12{,}56]\text{ pp}
}.
\]

**Đang tương tác:**

\[
SE_E
=\sqrt{\frac{0{,}25(0{,}75)}{200}
+\frac{0{,}20(0{,}80)}{200}}
\approx0{,}04168,
\]

\[
\boxed{
CI_{95\%,E}\approx[-3{,}17;\ 13{,}17]\text{ pp}
}.
\]

**Ngủ đông:**

\[
SE_D
=\sqrt{\frac{0{,}09(0{,}91)}{200}
+\frac{0{,}05(0{,}95)}{200}}
\approx0{,}02544,
\]

\[
\boxed{
CI_{95\%,D}\approx[-0{,}99;\ 8{,}99]\text{ pp}
}.
\]

**Cả ba khoảng xấp xỉ đều chứa 0**. Không thể tuyên bố từng phân khúc riêng lẻ đã chứng minh uplift dương với độ tin cậy 95% theo các khoảng này, dù điểm ước lượng đều dương.

### 6.3. Toàn mẫu: khoảng tin cậy chuyển đổi

Với `p_T=100/600` và `p_C=70/600`:

\[
\begin{aligned}
SE_{all}&=\sqrt{
\frac{(100/600)(500/600)}{600}
+
\frac{(70/600)(530/600)}{600}
}\\
&\approx0{,}02008.
\end{aligned}
\]

\[
\boxed{
CI_{95\%,all}
\approx[+1{,}06;\ +8{,}94]\text{ pp}
}.
\]

Đó là **khoảng xấp xỉ không hiệu chỉnh cho việc lựa chọn chỉ số/phân nhóm sau khi xem dữ liệu**. Nó gợi ý conversion ITT tổng thể dương theo mô hình đơn giản, **không tự chứng minh incremental net contribution dương**.

### 6.4. Giá trị ròng cần một khoảng tin cậy riêng

Tính từ **user-level net contribution**:

\[
V_i= M_i-K_i.
\]

Ta cần SE/CI của:

\[
\widehat{\tau}_V
=\overline V_T-\overline V_C.
\]

Nếu có nhiều loại booking, refund, chi phí không tuyến tính hoặc user có nhiều đơn, không nên thay CI trên conversion bằng CI trên value. Độ biến động tài chính có thể lớn hơn nhiều vì:

- Booking hiếm nhưng margin lớn.
- Một số user có nhiều booking.
- Refund/cancel/fulfillment costs khác nhau.
- Ưu đãi làm thay đổi margin của chính booking.
- Có chi phí cố định hoặc vận hành theo cụm.

**Trong toy**, mỗi user chỉ có `0` hoặc margin cố định theo phân khúc, nên có thể dùng **bootstrap theo user trong mỗi ô segment×assignment** để minh họa CI net value; mã ở mục Python/R phía sau sẽ xây từ chính 1.200 dòng giả định.

### 6.5. Đừng so “p-value của nhóm A” với “p-value của nhóm B”

Tác động conversion theo nhóm:

\[
\widehat\Delta_N=6\text{ pp},\quad
\widehat\Delta_E=5\text{ pp},\quad
\widehat\Delta_D=4\text{ pp}.
\]

Chênh giữa nhóm mới và ngủ đông là:

\[
\widehat\Delta_N-\widehat\Delta_D
=\boxed{2\text{ pp}}.
\]

Để kết luận **tác động thật sự khác nhau giữa các phân khúc**, cần kiểm định/ước lượng **interaction hoặc contrast** giữa hai effect, không chỉ nhìn:

- Nhóm A “significant”.
- Nhóm B “not significant”.

Hai tuyên bố riêng rẽ **không có nghĩa chênh tác động giữa A và B significant**. Trong toy, SE cho chênh absolute lift của hai nhóm độc lập xấp xỉ:

\[
SE_{N-D}
\approx\sqrt{SE_N^2+SE_D^2}
\approx0{,}0421.
\]

Khoảng xấp xỉ cho chênh **2 pp**:

\[
2\pm1{,}96\times4{,}21
\approx[-6{,}25;\ +10{,}25]\text{ pp}.
\]

**Không có bằng chứng chặt chẽ từ toy rằng effect ở nhóm mới lớn hơn effect ở nhóm ngủ đông.** Càng không nên kết luận rằng ngủ đông “có causal effect tốt nhất” chỉ vì point estimate **net value** cao hơn 2.000 VND/user so với nhóm đang tương tác.

### 6.6. Nhiều phân khúc và winner's curse

Nếu xét 20 phân khúc, 10 outcomes và chọn “nhóm tăng mạnh nhất” sau khi xem số liệu, xác suất gặp tín hiệu ngẫu nhiên lớn tăng. Một chính sách tốt:

1. **Pre-register** primary metric, một số **phân khúc ưu tiên** và thời hạn.
2. Báo **đầy đủ mọi phân khúc đã xét**; không chỉ nhóm đẹp nhất.
3. Hiệu chỉnh multiplicity khi diễn giải nhiều phép so sánh xác nhận (Holm, Benjamini–Hochberg tùy mục tiêu).
4. Cân nhắc **hierarchical/partial pooling** để giảm nhiễu ở nhóm nhỏ, ghi rõ mô hình và giả định.
5. Xác nhận những nhóm được phát hiện hậu nghiệm bằng **thử nghiệm tiếp theo** hoặc holdout chưa dùng khi khám phá.

**Nhóm có ROI point estimate cao nhất trong mẫu nhỏ thường bị phóng đại do chọn sau khi nhìn kết quả**. Đó là lý do đánh giá uncertainty và replication trước khi tối ưu hóa ngân sách.

### 6.7. Ý nghĩa thống kê khác ý nghĩa kinh doanh

Ngay cả nếu uplift conversion tổng thể có CI dương:

- Cần xem **net contribution** và chi phí đã đầy đủ chưa.
- Cần kiểm tra complaint, spam, refund, cancel và tình trạng chủ nhà.
- Cần xem tác động có bền trong phân khúc/time cohort khác không.
- Cần xem liệu rollout toàn bộ có làm thay đổi supply/capacity.

**Kết luận “có tăng conversion” không tự bằng “nên tăng ngân sách chiến dịch”**.

## 7. Thiết kế thí nghiệm theo phân khúc để giữ tính nhân quả

### 7.1. Quy trình phân nhóm trước chiến dịch

```mermaid
flowchart TD
    A["Chốt câu hỏi, outcome 30 ngày, chi phí và guardrails"] --> B["Xác định eligible users và 3 segment từ dữ liệu trước assignment"]
    B --> C["Khóa snapshot/segment và đo baseline"]
    C --> D["Randomization 1:1 TRONG từng segment theo user ID"]
    D --> E["Ghi assignment log: campaign, user, arm, segment, time"]
    E --> F["Treatment được gán gửi chiến dịch; holdout không nhận"]
    F --> G["Theo dõi mọi user theo ITT, kể cả không mở tin"]
    G --> H["Kết thúc 30 ngày + chờ ledger/refund maturation"]
    H --> I["Ghép booking ledger + campaign cost, một dòng/user"]
    I --> J["Ước lượng lift, net value, CI và phân khúc interaction"]
    J --> K["Đọc guardrails, stability, cân nhắc holdout tiếp"]
```

**Thứ tự quan trọng:** Segment được khóa **trước assignment**, assignment có trước outcome, delivery/click không phải điều kiện đưa vào mẫu ITT. Mọi thay đổi cần versioned và nêu rõ trong analysis plan.

### 7.2. Randomization phân tầng (stratified)

Trong toy có ba segment bằng nhau, mỗi nhóm 400 người và tỷ lệ treatment 50%. Thay vì random toàn bộ 1.200 rồi hy vọng cân bằng, ta random **200/200 bên trong từng nhóm**:

\[
P(T_i=1\mid G_i=g)=0{,}5,\quad \forall g.
\]

Điều này giữ số người **có thể so sánh** trong mỗi phân khúc. Nó giúp hiệu suất ước lượng và giảm bất cân bằng về mix phân khúc.

**Randomization phải được thực thi và audit trên công cụ assignment thực**, không chỉ tạo cột `arm` trong dashboard. Với ví dụ giả định, bảng tổng hợp được **xây để phù hợp với một thí nghiệm đã random hóa**, nhưng tự thân bảng aggregate không chứng minh quá trình phân ngẫu nhiên hợp lệ đã diễn ra.

### 7.3. Sample ratio mismatch (SRM)

Nếu kế hoạch là 1:1 nhưng log thực có:

| Phân khúc | Treatment | Control |
|---|---:|---:|
| Mới tiếp cận | 250 | 150 |
| Đang tương tác | 200 | 200 |
| Ngủ đông | 150 | 250 |
| **Tổng** | **600** | **600** |

Tổng toàn chiến dịch vẫn **600/600**, nhưng **mỗi phân khúc lệch lớn** so với 200/200. Điều này có thể do:

- Randomizer không phân tầng đúng.
- Eligibility/targeting filter thay đổi theo nhánh.
- Một nhánh bị mất assignment log.
- Campaign suppression xảy ra sau randomization nhưng trước khi phân tích và đã bị lọc.
- Lỗi join segment keys hoặc identity.

**Bảng này là tình huống QA độc lập**, không thay dữ liệu toy chính. Một phép kiểm tra SRM nên được thực hiện **trong các randomization strata**, không chỉ ở tổng toàn bộ. Có thể dùng kiểm định chi-square/binomial về phân bổ, nhưng không tự sửa lệch bằng cách **xóa người ngoài số lượng mong muốn**. Hãy truy nguyên pipeline.

### 7.4. Kiểm tra cân bằng trước can thiệp

Kiểm tra theo assignment:

- Tỷ lệ theo thị trường/platform/tier trước chiến dịch.
- Recency và số lần xem listing/booking **trước** 01/09.
- Giá trị đóng góp trong giai đoạn baseline trước chiến dịch.
- Lịch sử nhận campaign và điều kiện eligibility.
- Missingness và tính đầy đủ tracking của từng nguồn.

Ngẫu nhiên hóa đúng tạo cân bằng **theo kỳ vọng**, không bảo đảm các biến baseline bằng nhau hoàn toàn ở một mẫu 1.200 người. **Không “sửa” outcome bằng cách cân đối hậu nghiệm dựa trên hành vi chịu ảnh hưởng chiến dịch.**

### 7.5. A/A test và instrumentation

Trước khi chạy campaign lớn, A/A test có thể giúp kiểm tra:

- Randomizer tạo nhánh 1:1 theo phân tầng.
- Event assignment bị lặp hoặc mất không?
- Cùng truy vấn ledger trên hai nhánh không có bias do logging.
- Không có khác biệt hệ thống ở delivery eligibility hoặc account lifecycle.

A/A **không chứng minh toàn bộ giả định nhân quả**, nhưng giúp phát hiện lỗi data plumbing trước khi suy tác động chiến dịch.

### 7.6. Noncompliance và exclusion hậu nghiệm

Trong thực tế:

- Người được gán treatment không nhận được email do bounce.
- Người control tự thấy banner quảng cáo công khai.
- Người treatment từ chối nhận ưu đãi hoặc hủy tài khoản.

Với **ITT**, không tự loại người không nhận tin/không mở tin khỏi treatment. Nếu control contamination nghiêm trọng, cần phân tích mức độ vi phạm, định nghĩa lại can thiệp hoặc thiết kế experiment khác. **Không sửa bằng cách chuyển người control đã thấy quảng cáo sang nhóm treatment sau khi outcome xuất hiện**.

### 7.7. Duration, peeking và stopping rules

Nếu quyết định dừng ngay khi p-value tạm thời nhỏ, rồi báo như kiểm định cố định ban đầu, false positive có thể tăng.

Thiết kế cần:

1. Chốt **thời hạn quan sát đủ outcome 30 ngày**.
2. Chốt lịch look/monitor trước.
3. Có power/MDE hướng đến **hiệu quả tài chính hoặc chuyển đổi quan trọng**.
4. Nếu sử dụng sequential testing, dùng phương pháp kiểm soát error phù hợp.
5. Không kéo dài/thay outcome chỉ vì kết quả chưa đủ đẹp.

Với bảng toy, chưa có power calculation được cung cấp từ thiết kế trước test, nên **không thể khẳng định 200/arm/segment là đủ power** chỉ vì một vài điểm ước lượng dương.

## 8. Nếu phân khúc có cỡ khác nhau: mục tiêu ước lượng và trọng số

### 8.1. Hai estimand phổ biến

Giả sử tập eligible có phân bổ:

\[
w_g=\frac{N_g}{\sum_h N_h},\qquad \sum_g w_g=1.
\]

**Population-average treatment effect (PATE) theo target eligible population**:

\[
\widehat{\tau}_{target}
=\sum_g w_g\widehat\tau_g.
\]

Nếu muốn **incremental net contribution trên toàn target population** dưới cùng chính sách:

\[
\widehat{\text{Net Value}}_{target}
=\sum_g N_g\widehat\tau_{V,g},
\]

với những giả định hợp lệ về generalizability và capacity.

**Tác động trung bình theo sample treatment** là:

\[
\widehat\tau_{\mathrm{sample}}
=
\sum_g \frac{n_{T,g}}{\sum_h n_{T,h}}
\widehat\tau_g.
\]

Hai estimand chỉ trùng khi mix sample treatment phản ánh mix target population (hoặc được reweight phù hợp).

### 8.2. Vì sao toy gộp trực tiếp được?

Trong toy:

\[
N_N=N_E=N_D=400,\quad
n_{T,g}=n_{C,g}=200.
\]

Vì vậy:

\[
w_g=\frac13,\qquad
\frac{n_{T,g}}{600}=\frac13.
\]

Do đó **PATE segment-weighted, sample-treatment ITT mean và pooled booking difference** đều có **+5 pp** cho conversion.

**Đừng bỏ qua kiểm tra này khi sample ratio khác nhau theo nhóm.** Nếu phân phối segment trong hai nhánh không cân, chênh chuyển đổi gộp có thể phản ánh **thành phần mẫu khác nhau**, không phải tác động chiến dịch.

### 8.3. Simpson's paradox và chuẩn hóa

Tình huống riêng, độc lập với bảng 1.200 user:

| Nhóm | Treatment conversion | Control conversion | Cỡ treatment | Cỡ control |
|---|---:|---:|---:|---:|
| High baseline | **80/100 = 80%** | **9/10 = 90%** | 100 | 10 |
| Low baseline | **1/10 = 10%** | **20/100 = 20%** | 10 | 100 |

**Trong cả hai nhóm, treatment tệ hơn control 10 pp.**

Nhưng nếu gộp sai theo raw arms:

\[
\widehat p_T=(80+1)/(100+10)=81/110
\approx73{,}64\%,
\]

\[
\widehat p_C=(9+20)/(10+100)=29/110
\approx26{,}36\%.
\]

Tổng gộp lại trông như treatment **tốt hơn 47,27 pp**, chỉ vì treatment có nhiều người thuộc nhóm baseline cao còn control có nhiều người baseline thấp.

Nếu target population có trọng số **1/2–1/2**, hiệu ứng đã chuẩn hóa là:

\[
\tfrac12(80\%-90\%)
+\tfrac12(10\%-20\%)
=\boxed{-10\text{ pp}}.
\]

**Không dùng bảng này để nói randomization toy đã thất bại**; đây là ví dụ độc lập về nguy cơ trộn nhóm có mix khác nhau. Khi phân random đúng trong từng strata và tính theo estimand mục tiêu, có thể tránh ngộ nhận ấy.

### 8.4. Phân khúc nhiều chiều và cỡ mẫu nhỏ

Nếu chia theo ba segment × 5 markets × 3 platforms × 4 tenure tiers, có đến **180 ô**. Một số ô có thể chỉ vài user, làm effect estimates rất bất ổn.

Lựa chọn:

- Chỉ công bố các phân khúc ưu tiên định trước.
- Dùng mô hình tương tác với regularization/hierarchical shrinkage có kiểm chứng.
- Gộp nhóm theo lý do nghiệp vụ trước khi nhìn kết quả.
- Báo **uncertainty** và **minimum detectable effect**.
- Xác nhận phân khúc khám phá hậu nghiệm ở một thí nghiệm khác.

**Không chia cực nhỏ rồi khẳng định “đã tìm đúng nhóm có uplift cao nhất” chỉ nhờ lựa chọn điểm ước lượng cực đại.**

## 9. Đo chi phí và outcome đúng hệ thống dữ liệu

### 9.1. Các nguồn nên có và grain phải tách biệt

| Nguồn | Grain | Trường cần có |
|---|---|---|
| **Eligibility snapshot** | Một user đủ điều kiện tại thời điểm `T` | `tenant_id,user_id,segment_pre,eligible_at` |
| **Random assignment log** | Một user × một campaign | `campaign_id,user_id,assigned_arm,assigned_at,randomization_stratum` |
| **Delivery/open/click events** | Một event/touchpoint | `event_id,user_id,time,channel`; chỉ chẩn đoán phụ |
| **Booking ledger** | Một booking, trạng thái theo as-of | `booking_id,user_id,booked_at,status_asof,contribution_margin_vnd` |
| **Campaign cost ledger** | Một khoản chi phí/charge | `cost_id,campaign_id,user_id/cost_pool,cost_vnd,time` |
| **Refund/adjustment history** | Một thay đổi trạng thái hoặc bút toán | `booking_id,valid_from,amount,status` |

**Không JOIN tất cả raw events cùng lúc rồi `SUM(margin)`**: nếu một user có 4 clicks và 2 bookings, phép JOIN có thể nhân giá trị mỗi booking lên 4 lần. Đầu tiên hãy:

1. Khóa **một dòng/user trong assignment**.
2. Aggregate booking ledger thành **một dòng/user** theo cửa sổ và trạng thái as-of.
3. Aggregate cost thành **một dòng/user** hoặc có bảng phân bổ fixed cost rõ.
4. LEFT JOIN các aggregates về assignment.

### 9.2. Attribution window không phải causal window tự động

Một attribution report có thể dùng:

- Booking trong 7 ngày sau click.
- Booking trong 14 ngày sau email mở.
- Booking có mã voucher.

Còn thí nghiệm ITT trong toy dùng **30 ngày từ assignment** cho **cả treatment và control**:

\[
W_i=[assigned\_at_i,\ assigned\_at_i+30\text{ ngày}).
\]

Nếu đo control theo “30 ngày từ click” thì **control không có click tương ứng**, cửa sổ so sánh bị sai. Cần cùng một anchor không phụ thuộc hành vi hậu nghiệm.

### 9.3. Refund, cancel và maturity

Một booking ngày 30/09 có thể bị hoàn tiền ngày 03/10:

- Nếu chốt outcome tại 01/10 nhưng không có thời gian maturation, booking có thể bị tính hợp lệ quá sớm.
- Nếu xem booking ở trạng thái “current” vào tháng 12, trạng thái đã thay đổi và báo cáo September có thể restate so với bản công bố.

Chính sách có thể là **booking validity và margin được quyết toán tới 15/10**, với snapshot có version. Các lựa chọn khác cũng được nếu được công bố và áp dụng **như nhau cho hai nhánh**.

Nếu refund trong thực tế mất 60 ngày, chờ đến 15/10 có thể **chưa đủ**. Không được lấy thời gian đệm toy làm chuẩn chung.

### 9.4. Chi phí ưu đãi có thể bị double count

Định nghĩa margin:

\[
\text{Contribution margin}
=\text{recognized revenue}
-\text{variable costs included in margin policy}.
\]

Nếu doanh thu đã **net discount**, và chi phí ưu đãi đã phản ánh trong margin, **không trừ cùng một discount thêm lần hai** ở `K_i`. Ngược lại, nếu `K_i` chỉ gồm push delivery còn coupon incentive chưa xuất hiện trong margin, sẽ **đánh giá giá trị ròng quá cao**.

**Phải có bảng chính sách cost inclusions/exclusions**, tối thiểu:

- Phí media và distribution.
- Incentive/coupon/voucher.
- Variable service/support cost.
- Refund/chargeback cost.
- Creative/agency/fixed setup cost (nếu scope ROI bao gồm).
- Chi phí bổ sung do tăng booking.

Trong toy, **20.000 VND/assigned treatment** đã gộp những khoản incremental mà ta cần trừ; không cộng thêm một lần incentive riêng.

### 9.5. Nhiều chiến dịch song song và contamination

Một người vừa nhận email giảm phí vừa thấy quảng cáo tìm kiếm:

- Nếu random holdout **chỉ cho email**, ước lượng tác động email **trên nền các kênh khác** được quản lý như nhau, không phải tác động của toàn bộ marketing.
- Nếu một chiến dịch khác nhắm đích theo treatment assignment, có thể tạo bias.
- Nếu dùng chung mã voucher công khai, holdout có thể tự sử dụng ưu đãi.

Ghi **campaign scope**, suppression rules, mutual exclusions và kênh ngoài thí nghiệm. **Không gọi ITT của một email là hiệu quả tổng thể của tất cả chi tiêu marketing.**

## 10. SQL PostgreSQL: phân tích ITT từ assignment và booking ledger

### 10.1. Data contract cho ví dụ

Các câu SQL là **mô phỏng cấu trúc dữ liệu** và yêu cầu được sửa đúng schema thực trước khi dùng; không truy vấn hệ thống của công ty.

Giả sử:

**`campaign_assignments`**

| Cột | Ý nghĩa |
|---|---|
| `tenant_id` | Phạm vi nghiệp vụ được phép phân tích |
| `campaign_id` | ID campaign duy nhất |
| `canonical_user_id` | ID user đã chuẩn hóa |
| `segment_pre` | `moi`, `dang_tuong_tac`, `ngu_dong`, được khóa trước assignment |
| `assigned_arm` | `T` (treatment) hoặc `C` (control) |
| `assigned_at` | Timestamp của phân ngẫu nhiên |

**`bookings_ledger_final`**

| Cột | Ý nghĩa |
|---|---|
| `tenant_id`, `booking_id`, `canonical_user_id` | Khóa booking/user |
| `booked_at` | Thời điểm booking xảy ra |
| `ledger_snapshot_at` | Phiên bản dữ liệu đã chốt as-of |
| `final_status` | `VALID` hoặc trạng thái loại trừ |
| `contribution_margin_vnd` | Biên đóng góp đã quyết toán theo scope |

Giả định `bookings_ledger_final` có **tối đa một dòng/booking_id/ledger_snapshot_at**; nếu không, phải canonicalize **trước** phép join. **Không dùng live status của booking một cách vô thời hạn rồi ngầm hiểu đó là trạng thái ngày 15/10.**

### 10.2. Audit assignment trước khi chạm outcome

Đầu tiên kiểm tra **đúng một assignment/user/campaign**:

```sql
SELECT
    tenant_id,
    campaign_id,
    canonical_user_id,
    COUNT(*) AS assignment_rows
FROM campaign_assignments
WHERE tenant_id = :tenant_id
  AND campaign_id = :campaign_id
GROUP BY
    tenant_id, campaign_id, canonical_user_id
HAVING COUNT(*) <> 1
ORDER BY assignment_rows DESC;
```

**Kỳ vọng không có dòng nào**. Nếu có một user được gán cả T và C, **không tự lấy assignment mới nhất** rồi coi randomization hợp lệ; cần điều tra nguyên nhân, thời điểm hiệu lực và quy tắc đã đăng ký trước.

Kiểm tra số lượng **trong từng stratum**:

```sql
SELECT
    segment_pre,
    assigned_arm,
    COUNT(*) AS assigned_users
FROM campaign_assignments
WHERE tenant_id = :tenant_id
  AND campaign_id = :campaign_id
  AND assigned_arm IN ('T','C')
GROUP BY segment_pre, assigned_arm
ORDER BY segment_pre, assigned_arm;
```

**Kỳ vọng ở toy:** với mỗi `segment_pre`, `T=200`, `C=200`. Tổng 1.200 users. **Không đủ nếu chỉ kiểm tra toàn bộ T=600, C=600 mà bỏ qua phân tầng.**

### 10.3. Audit ledger: một booking ở một snapshot

```sql
SELECT
    tenant_id,
    booking_id,
    ledger_snapshot_at,
    COUNT(*) AS rows_per_booking_snapshot
FROM bookings_ledger_final
WHERE tenant_id = :tenant_id
  AND ledger_snapshot_at =
      TIMESTAMPTZ '2026-10-15 00:00:00+07'
GROUP BY
    tenant_id, booking_id, ledger_snapshot_at
HAVING COUNT(*) <> 1;
```

Nếu kết quả khác rỗng, **không JOIN bảng này trực tiếp** vì có thể nhân booking và margin. Phải truy nguyên vì sao một booking có nhiều dòng ở cùng phiên bản snapshot hoặc tạo **curated unique booking-level view** có quy tắc đối soát rõ ràng.

### 10.4. Một truy vấn tự chứa: booking, contribution, cost và incremental value

Truy vấn dưới dùng đúng **chi phí toy 20.000 VND trên mọi treatment-assigned user**. Với dữ liệu thật, cần thay phần `cost_vnd` bằng **đối soát sổ chi phí chiến dịch**, và phải xác minh đã/ chưa gộp ưu đãi trong contribution margin.

```sql
WITH assignment AS (
    SELECT
        a.tenant_id,
        a.campaign_id,
        a.canonical_user_id AS user_id,
        a.segment_pre,
        a.assigned_arm AS arm,
        a.assigned_at
    FROM campaign_assignments a
    WHERE a.tenant_id = :tenant_id
      AND a.campaign_id = :campaign_id
      AND a.assigned_arm IN ('T','C')
      AND a.segment_pre IN (
          'moi', 'dang_tuong_tac', 'ngu_dong'
      )
),
bookings_by_user AS (
    SELECT
        a.tenant_id,
        a.campaign_id,
        a.user_id,
        COUNT(b.booking_id) AS qualified_bookings,
        COALESCE(
            SUM(b.contribution_margin_vnd), 0
        ) AS margin_vnd
    FROM assignment a
    LEFT JOIN bookings_ledger_final b
      ON b.tenant_id = a.tenant_id
     AND b.canonical_user_id = a.user_id
     AND b.ledger_snapshot_at =
         TIMESTAMPTZ '2026-10-15 00:00:00+07'
     AND b.final_status = 'VALID'
     AND b.booked_at >= a.assigned_at
     AND b.booked_at <
         a.assigned_at + INTERVAL '30 days'
    GROUP BY
        a.tenant_id,
        a.campaign_id,
        a.user_id
),
user_outcomes AS (
    SELECT
        a.user_id,
        a.segment_pre,
        a.arm,
        CASE
            WHEN b.qualified_bookings > 0 THEN 1
            ELSE 0
        END AS converted,
        b.qualified_bookings,
        b.margin_vnd,
        CASE
            WHEN a.arm = 'T' THEN 20000
            ELSE 0
        END AS cost_vnd,
        b.margin_vnd -
        CASE WHEN a.arm = 'T' THEN 20000 ELSE 0 END
            AS net_vnd
    FROM assignment a
    JOIN bookings_by_user b
      ON b.tenant_id = a.tenant_id
     AND b.campaign_id = a.campaign_id
     AND b.user_id = a.user_id
),
arm_totals AS (
    SELECT
        CASE
            WHEN GROUPING(segment_pre) = 1 THEN 'ALL'
            ELSE segment_pre
        END AS segment,
        COUNT(*) FILTER (WHERE arm = 'T') AS n_t,
        COUNT(*) FILTER (WHERE arm = 'C') AS n_c,
        COALESCE(
            SUM(converted) FILTER (WHERE arm = 'T'), 0
        ) AS booking_converters_t,
        COALESCE(
            SUM(converted) FILTER (WHERE arm = 'C'), 0
        ) AS booking_converters_c,
        COALESCE(
            SUM(margin_vnd) FILTER (WHERE arm = 'T'), 0
        ) AS margin_t_vnd,
        COALESCE(
            SUM(margin_vnd) FILTER (WHERE arm = 'C'), 0
        ) AS margin_c_vnd,
        COALESCE(
            SUM(cost_vnd) FILTER (WHERE arm = 'T'), 0
        ) AS cost_t_vnd,
        COALESCE(
            SUM(cost_vnd) FILTER (WHERE arm = 'C'), 0
        ) AS cost_c_vnd
    FROM user_outcomes
    GROUP BY GROUPING SETS ((segment_pre), ())
)
SELECT
    segment,
    n_t,
    n_c,
    booking_converters_t,
    booking_converters_c,
    booking_converters_t::numeric
      / NULLIF(n_t,0) AS conversion_t,
    booking_converters_c::numeric
      / NULLIF(n_c,0) AS conversion_c,
    (
        booking_converters_t::numeric
          / NULLIF(n_t,0)
        - booking_converters_c::numeric
          / NULLIF(n_c,0)
    ) AS absolute_lift,
    margin_t_vnd,
    margin_c_vnd,
    cost_t_vnd,
    cost_c_vnd,
    (
        margin_t_vnd::numeric / NULLIF(n_t,0)
        - margin_c_vnd::numeric / NULLIF(n_c,0)
        - cost_t_vnd::numeric / NULLIF(n_t,0)
        + cost_c_vnd::numeric / NULLIF(n_c,0)
    ) AS incremental_net_vnd_per_assigned_t,
    n_t * (
        margin_t_vnd::numeric / NULLIF(n_t,0)
        - margin_c_vnd::numeric / NULLIF(n_c,0)
        - cost_t_vnd::numeric / NULLIF(n_t,0)
        + cost_c_vnd::numeric / NULLIF(n_c,0)
    ) AS incremental_net_vnd_for_treated_sample
FROM arm_totals
ORDER BY
    CASE WHEN segment = 'ALL' THEN 1 ELSE 0 END,
    segment;
```

**Kỳ vọng trên dữ liệu toy đầy đủ:** ba dòng segment và một dòng ALL. ALL: `n_t=600`, `n_c=600`, `booking_converters_t=100`, `booking_converters_c=70`, conversion lift `0,05`; `margin_t_vnd=54.000.000`, `margin_c_vnd=38.000.000`, `cost_t_vnd=12.000.000`, `cost_c_vnd=0`; incremental net trên **600 assigned treatment** = **4.000.000 VND**.

**Lưu ý cho production:** khi có **nhiều booking/user**, `qualified_bookings` và `converted` khác nhau nhưng cả hai vẫn hợp lệ; contribution là **tổng margin** của mọi booking hợp lệ. Đừng dùng `booking_converters` như số booking nếu user có thể đặt nhiều lần.

### 10.5. Vì sao user chưa đặt thuê vẫn ở lại trong tập dữ liệu?

Phép `LEFT JOIN` từ assignment sang booking aggregate tạo:

- `qualified_bookings=0` khi không có booking hợp lệ.
- `margin_vnd=0` khi không có booking hợp lệ.
- `converted=0`.
- `cost_vnd=20000` nếu user được gán treatment, **kể cả không có booking**.

Đây chính là ý nghĩa **ITT** ở phần tài chính: chiến dịch có thể tiêu tiền cho **người không chuyển đổi**, và họ vẫn phải nằm trong mẫu số lẫn tổng chi phí.

**Không lọc `WHERE qualified_bookings>0` hoặc `WHERE clicked=TRUE` trước khi tính tác động**: sẽ biến thí nghiệm thành phép so trên một nhóm lựa chọn hậu nghiệm.

### 10.6. Nếu một segment không có conversion?

Không tự dùng một tỷ lệ giả. Trong SQL trên, các mẫu số `n_t/n_c` phải lớn hơn 0; nếu một segment thiếu arm hoặc có số users bằng 0, `NULLIF` trả `NULL` cho rate, và cần **điều tra assignment completeness**.

Nếu control conversion rate =0 mà treatment có conversion, **absolute lift vẫn tính được**; chỉ **relative lift** khó diễn giải theo tỷ số. Các phương pháp CI cho event hiếm cần được chọn phù hợp.

### 10.7. Chi phí thực tế phải JOIN ở user-grain trước

Một bảng chi phí có thể chứa:

- Nhiều lần gửi email cho cùng user.
- Một lần redemption coupon.
- Chi phí ưu đãi được ghi theo booking.
- Chi phí chiến dịch chung không gắn user.

Để tránh nhân booking, cần **aggregate cost theo user/campaign trước khi JOIN**, còn fixed campaign cost phải được báo riêng hoặc phân bổ có quy tắc công khai. Ví dụ mẫu:

```sql
-- Mẫu ý tưởng: aggregate trước JOIN, không chạy
-- cùng truy vấn ở mục 10.4 nếu thiếu bảng thực.
SELECT
    campaign_id,
    canonical_user_id AS user_id,
    SUM(incremental_cost_vnd) AS user_cost_vnd
FROM campaign_cost_ledger
WHERE campaign_id = :campaign_id
  AND cost_snapshot_at =
      TIMESTAMPTZ '2026-10-15 00:00:00+07'
GROUP BY campaign_id, canonical_user_id;
```

Nếu `cost_snapshot_at` có nhiều phiên bản hoặc cost ledger chứa khoản hoàn/credit, phải **khóa phiên bản và bản chất các bút toán** trước `SUM`. **Không tự `COALESCE(cost,NULL)` thành 0 cho treatment** khi pipeline chi phí thực tế bị mất log.

### 10.8. Một số bất biến SQL nên được kiểm tra tự động

- `COUNT(DISTINCT user_id)` trong assignment = số eligible đúng scope.
- Mỗi segment có đủ nhánh T/C theo kế hoạch và không bị SRM.
- `n_T+n_C=1.200` trong toy.
- `converted_T ≤ n_T`, `converted_C ≤ n_C`.
- `margin_vnd=0` cho user không có qualified booking trong toy.
- `SUM(cost_T)=600×20.000=12.000.000` theo chính sách toy.
- `SUM(margin_T)=54.000.000` và `SUM(margin_C)=38.000.000`.
- Segment net totals `−400.000+2.000.000+2.400.000=4.000.000`.
- **Không sử dụng delivery/open/click trong điều kiện đưa user vào mẫu ITT.**

## 11. Python/pandas: tạo bảng user-level và tái tạo kết quả

### 11.1. Sinh 1.200 dòng giả định, không cần file ngoài

Đây là **bộ dữ liệu nhân tạo được dựng để khớp đúng bảng tổng hợp mục 3**. Mã dùng RNG cố định để gán ID vào nhánh và chọn converted user, rồi cố định **số lượng converters theo nhánh**. Vì outcomes được chủ động dựng để khớp bảng, kết quả **không phải một thử nghiệm thực tế đã chạy hoặc bằng chứng về tính ngẫu nhiên của dữ liệu quan sát**.

```python
import numpy as np
import pandas as pd

rng = np.random.default_rng(2026)

specs = {
    "moi": {
        "n_each_arm": 200,
        "booking_t": 32,
        "booking_c": 20,
        "margin_per_booking_vnd": 300_000,
    },
    "dang_tuong_tac": {
        "n_each_arm": 200,
        "booking_t": 50,
        "booking_c": 40,
        "margin_per_booking_vnd": 600_000,
    },
    "ngu_dong": {
        "n_each_arm": 200,
        "booking_t": 18,
        "booking_c": 10,
        "margin_per_booking_vnd": 800_000,
    },
}

campaign_cost_per_treatment_vnd = 20_000
rows = []

for segment, config in specs.items():
    n = config["n_each_arm"]
    ids = [
        f"{segment}_{i:03d}"
        for i in range(1, 2*n+1)
    ]
    rng.shuffle(ids)
    arm_ids = {
        "T": ids[:n],
        "C": ids[n:],
    }

    for arm, assigned_ids in arm_ids.items():
        wanted = (
            config["booking_t"]
            if arm == "T" else config["booking_c"]
        )
        converted_ids = set(
            rng.choice(
                assigned_ids,
                size=wanted,
                replace=False,
            ).tolist()
        )

        for user_id in assigned_ids:
            converted = int(user_id in converted_ids)
            margin_vnd = (
                converted *
                config["margin_per_booking_vnd"]
            )
            cost_vnd = (
                campaign_cost_per_treatment_vnd
                if arm == "T" else 0
            )
            rows.append({
                "user_id": user_id,
                "segment": segment,
                "arm": arm,
                "assigned_at": "2026-09-01",
                "converted": converted,
                "margin_vnd": margin_vnd,
                "campaign_cost_vnd": cost_vnd,
                "net_vnd": margin_vnd-cost_vnd,
            })

df = pd.DataFrame(rows)

assert len(df) == 1200
assert df["user_id"].is_unique
assert df.groupby(["segment", "arm"]).size().eq(200).all()
assert df["converted"].isin([0, 1]).all()
assert (df["campaign_cost_vnd"] >= 0).all()
assert (df["margin_vnd"] >= 0).all()
assert (
    df["net_vnd"] ==
    df["margin_vnd"]-df["campaign_cost_vnd"]
).all()

print(df.head())
```

**Điểm mạnh về cách dựng:** 1.200 user có **mỗi người đúng một row**, và người không booking có `margin=0` nhưng nếu là treatment vẫn có `campaign_cost=20.000`. Nhờ đó tính giá trị ròng theo ITT không vô tình loại người không chuyển đổi.

### 11.2. Aggregate assignment và booking theo từng phân khúc

```python
arm_summary = (
    df.groupby(["segment", "arm"], sort=True)
    .agg(
        n_users=("user_id", "size"),
        n_converted=("converted", "sum"),
        margin_vnd=("margin_vnd", "sum"),
        campaign_cost_vnd=("campaign_cost_vnd", "sum"),
        net_vnd=("net_vnd", "sum"),
    )
)

expected_bookings = {
    ("moi", "T"): 32,
    ("moi", "C"): 20,
    ("dang_tuong_tac", "T"): 50,
    ("dang_tuong_tac", "C"): 40,
    ("ngu_dong", "T"): 18,
    ("ngu_dong", "C"): 10,
}

for key, count in expected_bookings.items():
    assert arm_summary.loc[
        key, "n_converted"
    ] == count

assert df.loc[
    df["arm"].eq("T"), "converted"
].sum() == 100
assert df.loc[
    df["arm"].eq("C"), "converted"
].sum() == 70
assert df.loc[
    df["arm"].eq("T"), "margin_vnd"
].sum() == 54_000_000
assert df.loc[
    df["arm"].eq("C"), "margin_vnd"
].sum() == 38_000_000
assert df["campaign_cost_vnd"].sum() == 12_000_000

print(arm_summary)
```

### 11.3. Một hàm tính effect trên user-level, không dựa vào tổng revenue/click

```python
def experiment_effect(frame):
    t = frame.loc[frame["arm"].eq("T")]
    c = frame.loc[frame["arm"].eq("C")]

    if len(t) == 0 or len(c) == 0:
        raise ValueError("Missing treatment/control arm")

    pt = t["converted"].mean()
    pc = c["converted"].mean()
    lift = pt-pc

    margin_diff_per_user = (
        t["margin_vnd"].mean()
        - c["margin_vnd"].mean()
    )
    cost_diff_per_user = (
        t["campaign_cost_vnd"].mean()
        - c["campaign_cost_vnd"].mean()
    )
    net_effect_per_user = (
        margin_diff_per_user-cost_diff_per_user
    )

    return {
        "n_t": len(t),
        "n_c": len(c),
        "booking_t": int(t["converted"].sum()),
        "booking_c": int(c["converted"].sum()),
        "p_t": float(pt),
        "p_c": float(pc),
        "absolute_lift": float(lift),
        "relative_lift": (
            float(lift/pc) if pc > 0 else np.nan
        ),
        "incremental_bookings_treated_sample":
            float(len(t)*lift),
        "incremental_margin_per_treatment_user_vnd":
            float(margin_diff_per_user),
        "incremental_cost_per_treatment_user_vnd":
            float(cost_diff_per_user),
        "incremental_net_per_treatment_user_vnd":
            float(net_effect_per_user),
        "incremental_net_treated_sample_vnd":
            float(len(t)*net_effect_per_user),
    }

results = pd.DataFrame({
    seg: experiment_effect(group)
    for seg, group in df.groupby("segment")
}).T

all_effect = experiment_effect(df)

assert np.isclose(
    results.loc["moi", "absolute_lift"], .06
)
assert np.isclose(
    results.loc["dang_tuong_tac", "absolute_lift"], .05
)
assert np.isclose(
    results.loc["ngu_dong", "absolute_lift"], .04
)

assert np.isclose(
    results.loc[
        "moi", "incremental_net_treated_sample_vnd"
    ], -400_000
)
assert np.isclose(
    results.loc[
        "dang_tuong_tac",
        "incremental_net_treated_sample_vnd"
    ], 2_000_000
)
assert np.isclose(
    results.loc[
        "ngu_dong",
        "incremental_net_treated_sample_vnd"
    ], 2_400_000
)

assert np.isclose(
    all_effect["absolute_lift"], .05
)
assert np.isclose(
    all_effect["incremental_bookings_treated_sample"], 30
)
assert np.isclose(
    all_effect["incremental_net_treated_sample_vnd"],
    4_000_000,
)

print(results.round(4))
print(all_effect)
```

**Mỗi effect là chênh hai trung bình theo nhánh.** Cùng một thiết kế có thể dùng binary booking conversion, **user-level margin** và **user-level cost**. Không lấy tổng 54 triệu treatment trừ 38 triệu control rồi coi đó là net mà quên 12 triệu chi phí campaign.

### 11.4. ROI, ngưỡng hòa vốn và trọng số

```python
incremental_gross_vnd = (
    df.loc[df["arm"].eq("T"), "margin_vnd"].sum()
    - df.loc[df["arm"].eq("C"), "margin_vnd"].sum()
)
incremental_spend_vnd = df.loc[
    df["arm"].eq("T"), "campaign_cost_vnd"
].sum()

incremental_net_vnd = (
    incremental_gross_vnd-incremental_spend_vnd
)

roi_incremental = (
    incremental_net_vnd/incremental_spend_vnd
)
contribution_multiple = (
    incremental_gross_vnd/incremental_spend_vnd
)

assert incremental_gross_vnd == 16_000_000
assert incremental_spend_vnd == 12_000_000
assert incremental_net_vnd == 4_000_000
assert np.isclose(roi_incremental, 1/3)
assert np.isclose(contribution_multiple, 4/3)

break_even = {
    seg: campaign_cost_per_treatment_vnd /
    config["margin_per_booking_vnd"]
    for seg, config in specs.items()
}

assert np.isclose(break_even["moi"], 1/15)
assert np.isclose(
    break_even["dang_tuong_tac"], 1/30
)
assert np.isclose(break_even["ngu_dong"], 1/40)

print({
    "incremental_gross_vnd": incremental_gross_vnd,
    "incremental_spend_vnd": incremental_spend_vnd,
    "incremental_net_vnd": incremental_net_vnd,
    "roi_incremental": roi_incremental,
    "contribution_multiple": contribution_multiple,
    "break_even_absolute_lift": break_even,
})
```

**ROI 1/3 không có nghĩa treatment đem lại thêm 33,33% revenue**: nó là **net incremental contribution/chi phí incremental** theo định nghĩa đã khóa.

## 12. Python: khoảng tin cậy, bootstrap và kiểm tra tương tác nhóm

### 12.1. Xấp xỉ Wald cho conversion ITT

Chạy tiếp sau khi tạo `df` và `results` ở mục 11:

```python
from math import sqrt

def rate_diff_wald(frame, z=1.96):
    t = frame.loc[frame["arm"].eq("T")]
    c = frame.loc[frame["arm"].eq("C")]
    if len(t) == 0 or len(c) == 0:
        raise ValueError("An assignment arm is empty")

    pt = float(t["converted"].mean())
    pc = float(c["converted"].mean())
    diff = pt-pc
    se = sqrt(
        pt*(1-pt)/len(t)
        + pc*(1-pc)/len(c)
    )
    return {
        "risk_difference": diff,
        "se": se,
        "low": diff-z*se,
        "high": diff+z*se,
    }

wald = {
    segment: rate_diff_wald(group)
    for segment, group in df.groupby("segment")
}
wald["ALL"] = rate_diff_wald(df)

assert np.isclose(
    wald["ALL"]["risk_difference"], .05
)
assert np.isclose(
    wald["ALL"]["se"], .02008, atol=0.00002
)
assert (
    .01 < wald["ALL"]["low"] < .012
)
assert (
    .088 < wald["ALL"]["high"] < .090
)

for segment in specs:
    assert wald[segment]["low"] < 0
    assert wald[segment]["high"] > 0

print(pd.DataFrame(wald).T)
```

**Lưu ý:** đây là **Wald normal approximation**, không mặc định là phương pháp tốt nhất với sự kiện hiếm. Các CI này cũng chưa hiệu chỉnh nhiều giả thuyết hoặc clustered interference.

### 12.2. Bootstrap có phân tầng theo segment × arm

Đối với net contribution, mô phỏng lại phép lấy mẫu **người dùng** trong từng ô `segment×arm`, giữ nguyên số người mỗi ô:

```python
# Mỗi entry là mảng user-level margin và net contribution
# của đúng một segment x assignment arm.
cells = {
    (segment, arm): group[
        ["converted", "margin_vnd",
         "campaign_cost_vnd", "net_vnd"]
    ].to_numpy(dtype=float)
    for (segment, arm), group
    in df.groupby(["segment", "arm"])
}

segment_names = list(specs)
boot_rng = np.random.default_rng(2027)
n_boot = 4000

boot_segment_net_per_user = {
    segment: [] for segment in segment_names
}
boot_segment_conversion_uplift = {
    segment: [] for segment in segment_names
}
boot_total_net_treated_sample = []
boot_total_incremental_bookings = []

for _ in range(n_boot):
    total_net = 0.0
    total_incremental_bookings = 0.0

    for segment in segment_names:
        arm_data = {}
        for arm in ("T", "C"):
            data = cells[(segment, arm)]
            idx = boot_rng.integers(
                low=0,
                high=len(data),
                size=len(data),
            )
            arm_data[arm] = data[idx]

        t = arm_data["T"]
        c = arm_data["C"]

        # Cột 0: booking converter; cột 3: net contribution.
        uplift = t[:, 0].mean()-c[:, 0].mean()
        net_effect = t[:, 3].mean()-c[:, 3].mean()

        boot_segment_net_per_user[segment].append(
            net_effect
        )
        boot_segment_conversion_uplift[segment].append(
            uplift
        )
        total_net += len(t)*net_effect
        total_incremental_bookings += len(t)*uplift

    boot_total_net_treated_sample.append(total_net)
    boot_total_incremental_bookings.append(
        total_incremental_bookings
    )

def percentile_ci(values):
    low, high = np.quantile(
        np.asarray(values, dtype=float),
        [0.025, 0.975],
    )
    return float(low), float(high)

net_ci = percentile_ci(
    boot_total_net_treated_sample
)
booking_ci = percentile_ci(
    boot_total_incremental_bookings
)

assert len(boot_total_net_treated_sample) == n_boot
assert np.isfinite(net_ci).all()
assert np.isfinite(booking_ci).all()

print({
    "observed_net_incremental_vnd": 4_000_000,
    "bootstrap_net_ci_95_vnd": net_ci,
    "observed_incremental_bookings": 30,
    "bootstrap_incremental_booking_ci_95": booking_ci,
})

for segment in segment_names:
    print(
        segment,
        "net_per_user_ci_95:",
        percentile_ci(
            boot_segment_net_per_user[segment]
        )
    )
```

**Giải thích đúng:** Bootstrap lấy lại **user-level observations** từ **mỗi ô segment×arm**, không bootstrap raw booking rows. Nó giữ cấu trúc randomization phân tầng và phản ánh độ biến động user-level trong toy. Nhưng:

- Dataset toy đã cố định **mức margin/booking**, nên CI chỉ mô tả sai số lấy mẫu kiểu toy; thực tế có thể biến động lớn hơn.
- Nếu một người xuất hiện nhiều lần ở nhiều cửa sổ hoặc cùng hộ gia đình có tương quan, cần **clustered bootstrap** theo đơn vị độc lập phù hợp.
- Bootstrap percentile có thể kém chính xác khi rất ít conversions hoặc outcomes rất lệch, cần phương pháp phù hợp hơn.
- Khoảng net contribution ở đây **chưa tự bao gồm uncertainty của fixed cost, dài hạn, supply constraints hoặc instrumentation bias**.

**Không bịa ra một CI bootstrap cụ thể trước khi thực thi mã.** Bài cố ý cung cấp code để người học tính và diễn giải từ kết quả chạy thật.

### 12.3. So sánh uplift giữa các phân khúc

Để thử câu hỏi **“mới tiếp cận có conversion uplift cao hơn ngủ đông không?”**:

```python
u_new = wald["moi"]
u_dormant = wald["ngu_dong"]

interaction_new_minus_dormant = (
    u_new["risk_difference"]
    - u_dormant["risk_difference"]
)
se_interaction = sqrt(
    u_new["se"]**2
    + u_dormant["se"]**2
)

ci_interaction = (
    interaction_new_minus_dormant-1.96*se_interaction,
    interaction_new_minus_dormant+1.96*se_interaction,
)

assert np.isclose(
    interaction_new_minus_dormant, .02
)
assert ci_interaction[0] < 0 < ci_interaction[1]

print({
    "difference_in_uplift_pp":
        100*interaction_new_minus_dormant,
    "approx_95_ci_pp": tuple(
        100*x for x in ci_interaction
    ),
})
```

**Lưu ý:** Đây là một **contrast mô tả xấp xỉ** giữa hai phân khúc rời nhau. Nếu muốn kiểm định heterogeneity đầy đủ nhiều nhóm, có thể fit mô hình `converted ~ treatment + segment + treatment:segment` với cấu trúc SE phù hợp thiết kế, báo interaction và hiệu chỉnh nhiều phép so sánh khi cần. **Không dùng từng p-value của segment để kết luận sự khác nhau giữa segment effects.**

### 12.4. Phân tích theo đối tượng đã mở tin là phép tính khác

Giả sử thêm `opened=1` cho một số người T đã mở email và `opened=0` cho phần còn lại. Nếu lọc:

```python
# VÍ DỤ CẦN TRÁNH nếu mục tiêu là ITT causal effect:
# df_openers = df.loc[
#     df["arm"].eq("T") & df["opened"].eq(1)
# ]
# So df_openers với mọi control là SAI cho ITT.
```

Sẽ có **selection on a post-treatment variable**. Không dùng tỷ lệ booking ở openers để thay `\widehat p_T` của 600 người được phân assignment. Opens/clicks có thể giúp chẩn đoán channel delivery, không tự đo incremental value.

### 12.5. Kiểm tra đủ người và độ trưởng thành của outcome

Trong production, nên có `user_id,assigned_at,cohort_end_at,ledger_snapshot_at`:

```python
# Pseudocode minh họa cho data-quality gate, không
# thao tác trên df toy (vì toy chỉ có ngày assignment).
#
# eligible_end = assigned_at + pd.Timedelta(days=30)
# assert all(eligible_end <= ledger_mature_until)
# assert not outcomes.duplicated(
#     ["tenant_id", "campaign_id", "user_id"]
# ).any()
# assert segment_pre.fixed_before(assigned_at)
```

Với một chiến dịch rolling assignment, người được phân nhóm ngày 30/09 **chưa thể** có 30 ngày theo dõi nếu warehouse chỉ chốt 15/10. Khi đó hoặc đợi outcome trưởng thành, hoặc dùng phương pháp censoring phù hợp; **không coi những ngày chưa quan sát là “không booking”**.

## 13. R base: tái tạo bảng chi phí và giá trị tăng thêm

Mã dưới dùng **base R**, tự dựng 1.200 user giả định và có thể chạy độc lập với Python. Dữ liệu được **cố ý dựng theo counts** trong bảng toy, không phải một randomized experiment đã diễn ra.

### 13.1. Dựng dữ liệu 1.200 user

```r
set.seed(2026)

specs <- data.frame(
  segment=c(
    "moi","dang_tuong_tac","ngu_dong"
  ),
  booking_t=c(32L,50L,18L),
  booking_c=c(20L,40L,10L),
  margin_per_booking_vnd=c(
    300000,600000,800000
  ),
  stringsAsFactors=FALSE
)

all_rows <- vector("list",nrow(specs))

for (k in seq_len(nrow(specs))) {
  seg <- specs$segment[k]
  ids <- sprintf("%s_%03d",seg,1:400)
  ids <- sample(ids,length(ids),replace=FALSE)
  arm <- rep(c("T","C"),each=200)

  converted <- integer(400)
  treatment_indices <- which(arm=="T")
  control_indices <- which(arm=="C")

  converted[sample(
    treatment_indices,
    specs$booking_t[k],
    replace=FALSE
  )] <- 1L

  converted[sample(
    control_indices,
    specs$booking_c[k],
    replace=FALSE
  )] <- 1L

  margin <- converted *
    specs$margin_per_booking_vnd[k]
  campaign_cost <- ifelse(
    arm=="T",20000,0
  )

  all_rows[[k]] <- data.frame(
    user_id=ids,
    segment=rep(seg,400),
    arm=arm,
    converted=converted,
    margin_vnd=margin,
    campaign_cost_vnd=campaign_cost,
    net_vnd=margin-campaign_cost,
    stringsAsFactors=FALSE
  )
}

users <- do.call(rbind,all_rows)
row.names(users) <- NULL

stopifnot(
  nrow(users)==1200L,
  !anyDuplicated(users$user_id),
  all(table(users$segment,users$arm)==200L),
  all(users$converted %in% 0:1),
  sum(users$converted[users$arm=="T"])==100L,
  sum(users$converted[users$arm=="C"])==70L,
  sum(users$margin_vnd[users$arm=="T"])==54000000,
  sum(users$margin_vnd[users$arm=="C"])==38000000,
  sum(users$campaign_cost_vnd)==12000000
)

print(head(users))
print(table(users$segment,users$arm))
```

**Mỗi user chỉ có một row.** Dù `converted=0`, user được gán treatment vẫn có `campaign_cost_vnd=20000`; như vậy không bỏ sót chi phí cho nhóm không chuyển đổi.

### 13.2. Tính conversion và net ITT theo từng phân khúc

```r
effect <- function(data) {
  t <- data[data$arm=="T",,drop=FALSE]
  c <- data[data$arm=="C",,drop=FALSE]

  if (nrow(t)==0L || nrow(c)==0L) {
    stop("Missing treatment/control arm")
  }

  p_t <- mean(t$converted)
  p_c <- mean(c$converted)
  lift <- p_t-p_c

  margin_diff <- mean(t$margin_vnd) -
    mean(c$margin_vnd)
  cost_diff <- mean(t$campaign_cost_vnd) -
    mean(c$campaign_cost_vnd)
  net_diff <- margin_diff-cost_diff

  c(
    n_t=nrow(t),
    n_c=nrow(c),
    booking_t=sum(t$converted),
    booking_c=sum(c$converted),
    conversion_t=p_t,
    conversion_c=p_c,
    absolute_lift=lift,
    incremental_bookings=nrow(t)*lift,
    incremental_margin_per_user=margin_diff,
    incremental_cost_per_user=cost_diff,
    incremental_net_per_user=net_diff,
    incremental_net_treated_sample=nrow(t)*net_diff
  )
}

segment_effect <- t(sapply(
  specs$segment,
  function(seg) {
    effect(users[
      users$segment==seg,,drop=FALSE
    ])
  }
))
rownames(segment_effect) <- specs$segment

all_effect <- effect(users)

stopifnot(
  isTRUE(all.equal(
    segment_effect["moi","absolute_lift"],.06
  )),
  isTRUE(all.equal(
    segment_effect[
      "dang_tuong_tac","absolute_lift"
    ],.05
  )),
  isTRUE(all.equal(
    segment_effect["ngu_dong","absolute_lift"],.04
  )),
  isTRUE(all.equal(
    segment_effect[
      "moi","incremental_net_treated_sample"
    ],-400000
  )),
  isTRUE(all.equal(
    segment_effect[
      "dang_tuong_tac",
      "incremental_net_treated_sample"
    ],2000000
  )),
  isTRUE(all.equal(
    segment_effect[
      "ngu_dong","incremental_net_treated_sample"
    ],2400000
  )),
  isTRUE(all.equal(
    unname(all_effect["absolute_lift"]),.05
  )),
  isTRUE(all.equal(
    unname(all_effect["incremental_bookings"]),30
  )),
  isTRUE(all.equal(
    unname(
      all_effect["incremental_net_treated_sample"]
    ),4000000
  ))
)

print(segment_effect)
print(all_effect)
```

Kỳ vọng theo nhóm: uplift conversion **+6/+5/+4 pp**; net treatment sample lần lượt **−400.000, +2.000.000, +2.400.000 VND**. Toàn bộ net tăng thêm **+4.000.000 VND**.

### 13.3. Khoảng tin cậy Wald cho conversion

```r
wald <- function(data,z=1.96) {
  t <- data[data$arm=="T",,drop=FALSE]
  c <- data[data$arm=="C",,drop=FALSE]

  p_t <- mean(t$converted)
  p_c <- mean(c$converted)
  diff <- p_t-p_c
  se <- sqrt(
    p_t*(1-p_t)/nrow(t)
    + p_c*(1-p_c)/nrow(c)
  )
  c(
    diff=diff,
    se=se,
    lower=diff-z*se,
    upper=diff+z*se
  )
}

overall_ci <- wald(users)
segment_ci <- t(sapply(
  specs$segment,
  function(seg) {
    wald(users[
      users$segment==seg,,drop=FALSE
    ])
  }
))
rownames(segment_ci) <- specs$segment

stopifnot(
  isTRUE(all.equal(
    unname(overall_ci["diff"]),.05
  )),
  overall_ci["lower"] > .01,
  overall_ci["upper"] < .09,
  all(segment_ci[,"lower"]<0),
  all(segment_ci[,"upper"]>0)
)

print(overall_ci)
print(segment_ci)
```

Các CI **chỉ là xấp xỉ nhị thức độc lập kiểu Wald**, không thay CI cho net contribution hay giả định randomization thực. Nếu trong marketplace có ảnh hưởng giữa người dùng/chủ nhà, cần thiết kế và SE phù hợp.

### 13.4. Bootstrap net value bằng cách lấy lại user theo ô segment×arm

```r
set.seed(2027)
n_boot <- 2000L
bootstrap_net_sample <- numeric(n_boot)

for (b in seq_len(n_boot)) {
  total_net <- 0

  for (seg in specs$segment) {
    t <- users[
      users$segment==seg & users$arm=="T",
      ,drop=FALSE
    ]
    c <- users[
      users$segment==seg & users$arm=="C",
      ,drop=FALSE
    ]

    draw_t <- sample.int(
      nrow(t),nrow(t),replace=TRUE
    )
    draw_c <- sample.int(
      nrow(c),nrow(c),replace=TRUE
    )

    net_per_user <- (
      mean(t$net_vnd[draw_t])
      - mean(c$net_vnd[draw_c])
    )
    total_net <- total_net +
      nrow(t)*net_per_user
  }

  bootstrap_net_sample[b] <- total_net
}

net_ci <- unname(
  stats::quantile(
    bootstrap_net_sample,
    probs=c(.025,.975)
  )
)

stopifnot(
  length(bootstrap_net_sample)==n_boot,
  length(net_ci)==2L,
  all(is.finite(net_ci)),
  net_ci[1] <= net_ci[2]
)

print(list(
  net_point_estimate_vnd=4000000,
  bootstrap_net_ci_95_vnd=net_ci
))
```

**Không coi CI bootstrap là số đo đã xác minh trong bài này**: kết quả thực tế phải đến từ việc chạy mã trong môi trường học tập. Với dữ liệu thật, còn phải kiểm tra sample independence, trọng số assignment, hoàn tiền và chi phí không được cố định, cũng như điều kiện quan sát đủ 30 ngày.

### 13.5. Tính ROI trong R

```r
margin_t <- sum(
  users$margin_vnd[users$arm=="T"]
)
margin_c <- sum(
  users$margin_vnd[users$arm=="C"]
)
spend <- sum(users$campaign_cost_vnd)

incremental_contribution <- margin_t-margin_c
incremental_net <- incremental_contribution-spend
roi <- incremental_net/spend
contribution_multiple <- incremental_contribution/spend

stopifnot(
  incremental_contribution==16000000,
  spend==12000000,
  incremental_net==4000000,
  isTRUE(all.equal(roi,1/3)),
  isTRUE(all.equal(contribution_multiple,4/3))
)

print(list(
  gross_incremental=incremental_contribution,
  incremental_net=incremental_net,
  ROI_incremental=roi,
  contribution_multiple=contribution_multiple
))
```

**Không dùng ROI dương như một chứng minh chắc chắn net value dương trong tổng thể**. Đó là point estimate từ 1.200 user nhân tạo, cần CI và kiểm tra external validity.

## 14. Khi không có holdout ngẫu nhiên: ước lượng thận trọng

### 14.1. Vì sao so người nhận chiến dịch với người không nhận dễ sai?

Trong vận hành thực:

- Khách **có điểm dự báo mua cao** thường được gửi nhiều campaign hơn.
- Khách mới có thể được gửi gói ưu đãi đặc biệt.
- Người dùng hay mở app dễ được tracking delivery đầy đủ hơn.
- Ngân sách có thể tăng đúng thời kỳ nhu cầu thuê đang cao.

Do đó:

\[
E[Y\mid\text{được nhắm chiến dịch}]
-E[Y\mid\text{không được nhắm}]
\]

**không tự là causal effect**, vì hai nhóm không có cùng xác suất nhận chương trình và không cùng baseline risk.

Kể cả kiểm soát hàng chục biến quan sát, vẫn có thể có **unobserved confounding**, như ý định thuê sắp tới mà hệ thống không đo được.

### 14.2. Difference-in-differences (DiD): một lựa chọn có điều kiện

Nếu có hai nhóm **không được phân ngẫu nhiên**, đo cùng metric trước/sau campaign, DiD mô tả:

\[
\widehat{\tau}_{DiD}
=
(\overline Y_{T,after}-\overline Y_{T,before})
-
(\overline Y_{C,after}-\overline Y_{C,before}).
\]

**Ví dụ độc lập, không phải số liệu toy 1.200 user:**

| Nhóm | Conversion trước | Conversion sau | Thay đổi |
|---|---:|---:|---:|
| Được nhắm chiến dịch | 10% | 18% | +8 pp |
| Không được nhắm | 8% | 13% | +5 pp |

\[
\widehat\tau_{DiD}
=(18-10)-(13-8)
=\boxed{+3\text{ pp}}.
\]

**Không gọi +3 pp chắc chắn là causal lift.** DiD cần một giả định then chốt về **parallel trends khi không có treatment**, cùng điều kiện không có anticipatory effects và tác động can thiệp/selection thay đổi khác biệt; giả định phải được đánh giá bằng dữ liệu, thiết kế và độ hiểu nghiệp vụ. Với biến đổi composition, thời điểm nhận treatment khác nhau hoặc chỉ có một kỳ trước, kết quả có thể không đáng tin.

### 14.3. Matching và propensity scores

Một hướng khác là ghép người được nhắm chiến dịch với người không được nhắm có đặc trưng **được đo trước** tương tự:

- Acquisition channel và tenure trước campaign.
- Recency/frequency/booking trước campaign.
- Platform, market hoặc customer tier hợp lệ.
- Lịch sử tiếp xúc chiến dịch trước khi bắt đầu nghiên cứu.

Điều kiện quan trọng:

1. **Conditional exchangeability** sau khi điều chỉnh các confounders cần thiết.
2. **Positivity/common support**: mỗi kiểu người phải có cơ hội nhận hoặc không nhận chiến dịch.
3. Các biến điều chỉnh **không phải hậu quả của chiến dịch**.
4. Tránh duplicate identity, missing outcome và leakage.

**Matching/propensity chỉ xử lý các khác biệt đã đo**, không loại được confounding chưa quan sát. Vì vậy, khi có thể, **holdout randomization vẫn là lựa chọn mạnh hơn** cho incrementality.

### 14.4. Một baseline tốt không tự là counterfactual

So booking trong tháng chiến dịch với tháng trước:

\[
\text{Booking after}-\text{Booking before}
\]

có thể bị ảnh hưởng bởi:

- Mùa cao điểm thuê nhà.
- Thay đổi nguồn listing.
- Một tính năng tìm kiếm mới.
- Sự thay đổi event tracking.
- Tăng số tài khoản đủ điều kiện.

**Before/after chỉ là mô tả nếu không có giả định nhận diện phù hợp.** Chênh trước/sau +30 booking không cho phép ghi “chiến dịch tạo +30 booking” chỉ vì hai số chênh nhau 30.

### 14.5. Incremental lift model không phải response propensity model

Hai mô hình khác nhau:

**Response model:**

\[
\widehat P(Y=1\mid X)
\]

dự báo **ai có khả năng booking cao**; họ có thể đã booking dù không được khuyến mại.

**Uplift/CATE model:**

\[
\widehat\tau(X)
=\widehat E[Y(1)-Y(0)\mid X]
\]

dự báo **ai được lợi nhiều hơn từ chiến dịch so với không nhận**.

Một khách có conversion baseline cao **không nhất thiết có incremental uplift cao**. Mô hình uplift nên được huấn luyện/đánh giá bằng dữ liệu có treatment variation đáng tin, tách training/validation **trước khi chọn nhóm để tối ưu**, và đánh giá hiệu quả **trên holdout theo chính sách nhắm đích**.

**Không chỉ dùng propensity to purchase để chọn người nhận voucher rồi gọi đó là tối ưu incremental CLV.**

### 14.6. CUPED và covariate adjustment trong thí nghiệm

Nếu có **kết quả giai đoạn trước treatment** dự báo tốt cho outcome, có thể giảm phương sai bằng:

- Regression adjustment có các biến baseline đo **trước assignment**.
- CUPED (Controlled Experiments Using Pre-Experiment Data).
- Stratification/blocking trước randomization.

Ví dụ ý tưởng CUPED với biến baseline `X_i`:

\[
Y_i^{adj}
=Y_i-\theta(X_i-\overline X),
\quad
\theta\approx\frac{\operatorname{Cov}(X,Y)}{\operatorname{Var}(X)}
\]

với cách ước lượng `\theta` và uncertainty được thiết kế cẩn thận. Đối với net value, `Y` có thể là user-level margin hoặc net contribution. **Đừng dùng `X_i` là clicks, coupon redemption hoặc booking sau treatment**, vì đó là biến bị treatment ảnh hưởng.

**Kỹ thuật điều chỉnh không sửa được randomizer hỏng hoặc missing outcomes thiên lệch theo arm.**

## 15. Giá trị khách hàng dài hạn: từ incremental 30-day contribution tới CLV

### 15.1. Một khách có booking ngay chưa chắc tạo giá trị dài hạn

Chỉ số `+4` triệu trong toy là **net incremental contribution trong 30 ngày** của sample treatment. Nó chưa bao gồm:

- Booking lặp lại tháng thứ hai, thứ ba...
- Hủy/hoàn phát sinh muộn hơn cutoff.
- Thay đổi chi phí chăm sóc và hỗ trợ.
- Phản ứng dài hạn của khách với việc quen khuyến mãi.
- Chuyển dịch booking giữa các khách hàng hoặc nhà cung cấp.

Vì vậy **incremental 30-day margin** và **incremental customer lifetime value (iCLV)** không phải cùng một metric.

### 15.2. Công thức conceptual cho incremental CLV

Với horizon `H` tháng và suất chiết khấu hàng tháng `r`, một định nghĩa đơn giản:

\[
\boxed{
\Delta CLV_g(H)
=
\sum_{h=0}^{H}
\frac{
E[M_h(1)\mid g]-E[M_h(0)\mid g]
}{
(1+r)^h
}
-
\Delta K_g(H)
}.
\]

Trong đó:

- `M_h(z)` là contribution margin tương lai ở tháng `h`, không phải gross booking volume.
- `\Delta K_g(H)` là **giá trị hiện tại của chi phí tăng thêm** do chương trình ở cùng horizon; nếu chi phí rải qua nhiều kỳ, cũng cần chiết khấu đúng.
- Các kỳ tương lai phải được ước lượng bằng **theo dõi thí nghiệm**, mô hình hoặc giả định rõ ràng.

**Công thức minh họa này không phải cách thay 30-day conversion bằng “LTV thật”.** Muốn ước lượng iCLV có căn cứ phải quản lý churn, censoring, repeated outcomes, chi phí và tác động của chính sách theo thời gian.

### 15.3. Dùng CLV trung bình lịch sử để “gắn giá” một booking mới có hợp lý?

Nếu một phân khúc có historical mean CLV = 5 triệu, không thể mặc định:

\[
\text{incremental bookings}\times5\text{ triệu}
=\text{incremental campaign CLV}.
\]

Vì:

- Historical CLV có thể đến từ những khách đã tự đặt thuê trước campaign.
- Một người được ưu đãi có thể đặt sớm hơn chứ không đặt thêm trong toàn bộ năm.
- Khách nhận khuyến mại có thể có contribution margin thấp hơn.
- CLV dự báo có **selection/survivorship bias** nếu chỉ dựa trên người đã chuyển đổi.

Muốn quy đổi effect thành value, nên dùng **user-level incremental margin** trong các horizon đủ quan sát và mô hình thận trọng cho phần chưa trưởng thành, chứ không chỉ nhân một số LTV trung bình.

### 15.4. Pull-forward và cannibalization

Giả sử một khách nhờ voucher đặt thuê **ngày 5/09** thay vì **ngày 5/10**, nhưng tổng số booking trong 90 ngày không đổi. Campaign có thể tạo:

- **Uplift booking 30 ngày dương**.
- **Incremental booking 90 ngày bằng 0**.
- **Chi phí coupon dương**, khiến net 90-day value âm.

Đây là tình huống độc lập, **không phải dữ liệu toy chính**. Nó cho thấy cần:

1. Chọn horizon phù hợp chu kỳ quyết định thuê.
2. Theo dõi **cumulative incremental margin** 30/60/90 ngày trên cùng assignment cohorts khi mature.
3. Không coi mọi tăng tốc booking là số booking mới trọn đời.
4. Kiểm tra tác động thay thế giữa sản phẩm/kênh/nhà cung cấp.

### 15.5. Đánh giá chiến dịch ngắn hạn và giá trị dài hạn cần hai bảng

| Cấp phân tích | Phép đo | Mẫu số/đơn vị |
|---|---|---|
| **Short-term experiment** | Conversion lift 30d | Assigned user |
| **Short-term value** | Incremental net contribution 30d | VND/assigned user |
| **Medium-term** | Incremental cumulative contribution 90d | VND/assigned user |
| **Long-term** | Estimated discounted iCLV(H) | VND/customer target, horizon H |
| **Operational** | Cost per assigned user, deliverability | Chi phí và tín hiệu kênh |
| **Guardrails** | Refund, unsubscribe, complaints | Nhóm assignment và cửa sổ |

Không cộng `30d+90d` nếu 90d là **cumulative**, vì 30d đã nằm trong 90d. Cần quy ước cumulative vs incremental-by-period.

### 15.6. Không tự nhân ROI toy thành chiến lược ngân sách tối ưu

Trong bộ toy:

- Ngủ đông có **point estimate +12.000 VND/treatment**.
- Đang tương tác **+10.000 VND/treatment**.
- Mới tiếp cận **−2.000 VND/treatment**.

Điểm ước lượng ấy **có thể gợi ý ưu tiên kiểm tra** hai nhóm đầu, nhưng khác biệt chỉ 2.000 VND/user giữa nhóm ngủ đông và đang tương tác có thể nằm sâu trong uncertainty. Còn phải xem:

- **Market capacity**: số listing có thể cho thuê, inventory cạnh tranh.
- **Cost curve**: gửi thêm người có cùng chi phí không?
- **Marginal uplift**: mở rộng target pool có giảm hiệu quả không?
- **Privacy/consent** và rủi ro thúc ép người dormant.
- **Holdout tiếp theo** để xác nhận winner's curse.

**Không đưa một bảng toy vào kế hoạch ngân sách thật như thể hiệu quả đã được quan sát ngoài đời.**

## 16. Đưa kết quả thành dashboard và khuyến nghị có căn cứ

### 16.1. Bảng scorecard với đúng số đo

| Phân khúc | T/C n | Conversion T/C | Lift tuyệt đối | Inc. booking trong 200 T | Inc. contribution | Campaign cost | Inc. net value |
|---|---|---|---:|---:|---:|---:|---:|
| **Mới tiếp cận** | 200/200 | 16% / 10% | **+6 pp** | **+12** | **+3,6 triệu** | **4,0 triệu** | **−0,4 triệu** |
| **Đang tương tác** | 200/200 | 25% / 20% | **+5 pp** | **+10** | **+6,0 triệu** | **4,0 triệu** | **+2,0 triệu** |
| **Ngủ đông** | 200/200 | 9% / 5% | **+4 pp** | **+8** | **+6,4 triệu** | **4,0 triệu** | **+2,4 triệu** |
| **Tổng** | 600/600 | 16,67% / 11,67% | **+5 pp** | **+30** | **+16,0 triệu** | **12,0 triệu** | **+4,0 triệu** |

Đây là **point estimates** trên dữ liệu nhân tạo. Một dashboard production nên đặt **khoảng tin cậy** và dấu hiệu QA cùng từng điểm ước lượng. Không dùng một nhãn “WINNER” chỉ dựa trên hàng +2,4 triệu.

### 16.2. Biểu đồ nên dùng

**Biểu đồ 1 — Forest plot uplift conversion theo phân khúc:**

- Trục X: uplift **điểm phần trăm**, đường dọc tại **0 pp**.
- Mỗi nhóm: điểm ước lượng và CI.
- Nhóm tổng: hiển thị riêng, không lẫn với một subgroup.
- Ghi **n_T,n_C** bên cạnh.

**Biểu đồ 2 — Waterfall tài chính:**

\[
\underbrace{+16\text{ triệu}}_{\text{incremental contribution}}
-\underbrace{12\text{ triệu}}_{\text{campaign cost}}
=\underbrace{+4\text{ triệu}}_{\text{net point estimate}}.
\]

**Biểu đồ 3 — Net value theo phân khúc với CI:**

- Điểm ước lượng `−0,4/+2,0/+2,4` triệu VND trên đúng **200 assigned treatment/nhóm**.
- CI bootstrap/randomization uncertainty.
- Không mặc định so 3 số tiền ấy nếu nhóm khác quy mô; có thể dùng **VND/eligible assigned user**.

### 16.3. Python vẽ forest plot với CI Wald

Chạy sau các đoạn tính `wald`:

```python
import matplotlib.pyplot as plt

plot_segments = [
    "moi", "dang_tuong_tac", "ngu_dong"
]
points_pp = np.array([
    100*wald[g]["risk_difference"]
    for g in plot_segments
])
ci_low_pp = np.array([
    100*wald[g]["low"]
    for g in plot_segments
])
ci_high_pp = np.array([
    100*wald[g]["high"]
    for g in plot_segments
])

fig, ax = plt.subplots(figsize=(9, 4.5))

ax.errorbar(
    points_pp,
    np.arange(len(plot_segments)),
    xerr=[
        points_pp-ci_low_pp,
        ci_high_pp-points_pp,
    ],
    fmt="o",
    capsize=4,
)
ax.axvline(0,linestyle="--")
ax.set_yticks(np.arange(len(plot_segments)))
ax.set_yticklabels([
    "Mới tiếp cận (200/200)",
    "Đang tương tác (200/200)",
    "Ngủ đông (200/200)",
])
ax.set(
    xlabel="Booking conversion uplift (điểm phần trăm)",
    title="Uplift theo phân khúc — CI Wald xấp xỉ 95%",
)
plt.tight_layout()
plt.show()
```

**Đừng vẽ cả ba khoảng CI như “chắc chắn nhóm nào tốt hơn”**: chúng đều chứa 0 và chồng lấn nhau. Nếu muốn so subgroup effects, cần trực tiếp xem **CI của contrast/interaction**.

### 16.4. Câu báo cáo cho người quyết định

> “Trong **bộ dữ liệu giả định** gồm 1.200 khách hàng, được phân 1:1 giữa treatment và holdout trong ba nhóm trước chiến dịch, conversion 30 ngày là **100/600 = 16,67%** ở treatment so với **70/600 = 11,67%** ở control. Chênh lệch ITT tổng là **+5 pp**, tương đương khoảng **30 booking tăng thêm trên 600 người được gán treatment**, với CI Wald xấp xỉ **+1,06 đến +8,94 pp** trong các giả định đơn giản. Phần contribution margin tăng thêm là **16 triệu VND**; sau **12 triệu VND** chi phí chiến dịch, net point estimate còn **+4 triệu VND**. Theo phân khúc, net ước lượng lần lượt **−0,4 triệu, +2,0 triệu và +2,4 triệu VND**, nhưng các CI conversion riêng đều bao gồm 0 và chưa chứng minh phân khúc nào có tác động mạnh hơn. Cần đối soát ledger/campaign cost, tính uncertainty cho net value, kiểm tra guardrails và xác nhận khả năng lặp lại trước khi triển khai diện rộng.”

**Ngôn ngữ “ước lượng”, “điểm ước lượng” và “trong giả định” quan trọng** vì thí nghiệm không quan sát được kết quả tiềm năng của cùng một user ở cả hai nhánh.

### 16.5. Gợi ý quyết định theo mức độ chắc chắn

Một khung quyết định có thể dùng:

| Tình huống | Hành động phân tích phù hợp |
|---|---|
| Conversion uplift dương, net value CI chưa đủ chắc | Tiếp tục thu thập/kiểm tra value, không tối ưu chỉ theo conversion. |
| Net point estimate âm ở nhóm mới | Rà lại chi phí ưu đãi, targeting và alternative treatment trước khi kết luận loại bỏ nhóm. |
| Hai nhóm net dương nhưng CI tương tác rộng | Xem như **giả thuyết ưu tiên thử nghiệm tiếp**, không công bố xếp hạng chắc chắn. |
| SRM / mất assignment / ledger chưa mature | **Chặn báo cáo causal effect**, khắc phục đo lường trước. |
| Uplift tốt nhưng guardrails hỏng | Xem xét dừng/chỉnh chương trình theo quy tắc an toàn và trải nghiệm. |
| Kết quả lặp lại qua cohort/market, net robust và hợp lệ | Có thể cân nhắc rollout theo giai đoạn, giữ holdout giám sát marginal effect. |

**Điều quan trọng là quyết định phải phản ánh uncertainty, chi phí cơ hội và guardrails**, chứ không chỉ chọn hàng có ROI dương lớn nhất trong một lần thử.

### 16.6. Quyền riêng tư và công bằng

Khi phân nhóm người dùng của nền tảng thuê nhà:

- Chỉ dùng thuộc tính cần thiết và được phép cho mục tiêu đo lường.
- Không dùng nhãn phân khúc làm căn cứ **từ chối quyền tiếp cận listing hoặc dịch vụ nhà ở** theo nhóm được pháp luật bảo vệ hay các proxy không phù hợp.
- Tôn trọng consent, opt-out và giới hạn tần suất tiếp xúc.
- Hạn chế truy cập tới dữ liệu user-level, và khi công bố chỉ trình bày số liệu tổng hợp có bảo vệ nhóm nhỏ.
- Theo dõi guardrails công bằng và trải nghiệm, không dùng incremental margin như lý do bỏ qua chúng.

**Một mô hình uplift có thể dự báo lợi nhuận nhưng vẫn không phù hợp để áp dụng** nếu cách phân nhắm đích gây hại, vi phạm quyền riêng tư hoặc khiến người thuê bị đối xử bất công.

## 17. Sai lầm phổ biến trong đánh giá chiến dịch theo phân khúc

| Sai lầm | Vì sao sai? | Cách sửa |
|---|---|---|
| Gọi **100 booking treatment** là **100 incremental bookings** | 70 booking có thể xảy ra tự nhiên theo holdout tương đương | Dùng counterfactual: **100−70=30** trong toy 1:1. |
| Lấy **booking attributed sau click** làm causal lift | Open/click là hành vi hậu nghiệm, người click tự chọn | Đo ITT theo random assignment. |
| Chỉ phân tích 80 người đã mở tin trong 200 treatment | Mất randomization, selection bias | Giữ **toàn bộ assigned treatment** trong mẫu số. |
| Random toàn bộ rồi chỉ kiểm tra tổng 600/600 | SRM có thể tồn tại trong từng segment | Kiểm tra assignment count/ratio **trong từng randomization stratum**. |
| Tạo segment từ booking sau chiến dịch | Conditioning on post-treatment outcome | Segment được xác định và khóa **trước** assignment. |
| Dùng conversion sau chiến dịch để đặt lại segment trước test | Rò rỉ kết quả và biến thứ tự nhân quả | Khóa phiên bản eligibility/segment theo thời gian. |
| Relative uplift 80% nghĩa là tăng **80 pp** | 80% là tỷ lệ tương đối so base 5% | Ngủ đông: 9%−5%=**4 pp**, tương đối **80%**. |
| So treatment 200 với control 100 bằng count chênh trực tiếp | Nhóm không cùng quy mô | So **rates/means**, rồi nhân đúng số treatment/target. |
| Gộp raw conversion khi treatment/control có mix phân khúc khác nhau | Simpson's paradox/composition bias | Phân tầng hoặc chuẩn hóa theo target weights. |
| Lấy trung bình không trọng số các segment khi target sizes khác nhau | Không đúng population estimand | `\sum_g w_g\Delta_g` với `w_g` của population đích. |
| Kết luận nhóm mới hiệu quả nhất vì +6 pp lớn nhất | Margin thấp, chi phí có thể vượt lợi ích | Đánh giá **incremental net value**, uncertainty và guardrails. |
| Kết luận ngủ đông tốt nhất vì relative lift +80% | Relative uplift chịu ảnh hưởng base rate thấp | So effect tuyệt đối, margin, cost, CI và interaction. |
| Gọi tăng contribution 16 triệu là **lợi nhuận ròng 16 triệu** | Chưa trừ 12 triệu campaign cost | **Net = 16−12=+4 triệu** theo scope toy. |
| Gọi GMV/revenue là contribution margin | Chưa trừ các chi phí biến đổi | Dùng đúng ledger và chính sách margin. |
| Nhân 30 incremental bookings với margin gộp tùy chọn | Margin/booking khác theo segment | Tính **12×300k+10×600k+8×800k=16m**. |
| Trừ coupon ở cả margin và campaign cost | Double count cùng một khoản | Khóa cost inclusions/exclusions. |
| Không tính cost cho treatment user chưa booking | Lọc người không chuyển đổi khỏi ITT cost | Cost theo **mọi assigned treatment** nếu chính sách toy quy định vậy. |
| Coi `COALESCE(missing_cost,0)` là chi phí bằng 0 | Mất log cost khác zero thật | QA cost ledger và có trạng thái missing. |
| JOIN assignment×clicks×bookings rồi SUM margin | Fan-out nhân số booking và margin | Aggregate từng nguồn tới **một dòng/user** trước join. |
| Tính conversion từ bookings chưa có thời gian hoàn/hủy | Refund đến muộn làm margin thay đổi | Outcome window + ledger snapshot/maturation thống nhất. |
| Chỉ theo dõi 14 ngày cho người mới phân assignment cách đây 7 ngày | Outcome chưa mature bị hiểu là 0 | Đợi đủ 30 ngày hoặc xử lý censoring phù hợp. |
| Không kiểm tra identity qua thiết bị | Một người bị gán hai arm/đếm hai user | Canonical identity và kiểm soát contamination. |
| Control cũng nhận voucher nhưng vẫn gọi là “không nhận campaign” | Treatment contrast bị mờ | Định nghĩa compliance và đo contamination. |
| Chọn ngẫu nhiên theo user nhưng tác động lan qua listing/chủ nhà | Vi phạm giả định không interference | Cân nhắc clustered/switchback designs. |
| Nhìn CI conversion tổng dương rồi kết luận net profit có CI dương | Giá trị/chi phí có phân phối khác | Tính CI riêng cho user-level **net contribution**. |
| “A significant, B không significant” nghĩa effect A lớn hơn B | Đây không phải test chênh hai effect | Tính **interaction/contrast CI**. |
| Lấy phân khúc net cao nhất hậu nghiệm làm “winner chắc chắn” | Winner's curse, multiple testing | Pre-register, điều chỉnh multiplicity, replicate. |
| So before/after rồi gọi +3 pp là causal effect | Mùa vụ và trend khác biệt | RCT hoặc DiD với kiểm tra parallel trends và giả định. |
| Matching mọi biến nhìn thấy là đã bỏ hết confounding | Còn unobserved factors | Nêu rõ exchangeability/positivity, kiểm tra sensitivity. |
| Response propensity cao nghĩa uplift cao | Khách có thể booking dù không nhận tin | Phân biệt `P(Y=1|X)` và `E[Y(1)-Y(0)|X]`. |
| Nhân incremental bookings 30d với historical mean CLV | Có pull-forward, selection, margin và repeat bookings khác | Theo dõi **incremental value theo horizon**. |
| Báo 30d+90d cumulative như hai phần độc lập | Double count 30d trong 90d | Chốt cumulative hay period-specific. |
| Nhân điểm ước lượng 600 treatment lên toàn bộ 1.200 như số đã quan sát | Generalization, capacity và marginal uplift có thể đổi | Chỉ dự báo có điều kiện; kiểm chứng bằng rollout giữ holdout. |
| Chọn target chỉ theo incremental net mà bỏ qua công bằng/consent | Có thể gây hại hoặc hạn chế tiếp cận nhà ở | Áp privacy/fairness guardrails và human governance. |

## 18. Bài tập tự luyện

**Bài 1–13 và 18–20** dùng đúng **bảng 1.200 user giả định** ở mục 3, trừ khi đề nêu rõ thay đổi như một phân tích độ nhạy. **Bài 14–17** là tình huống/phép tính độc lập, không cộng số liệu của chúng vào bảng toy chính. Người học nên tự tính bằng tay trước, rồi so với các đoạn Python/R.

### Bài 1 — Attribution và incrementality

Trong 600 người treatment có 100 booking, trong 600 holdout có 70 booking. Có thể gọi 100 booking là kết quả incremental của campaign không? Tính số booking incremental ước lượng và giải thích counterfactual.

### Bài 2 — Absolute và relative lift toàn chiến dịch

Tính conversion rate ở treatment và holdout. Tính **absolute uplift (pp)** và **relative uplift (%)**. Giải thích vì sao không viết “tăng 42,86 điểm phần trăm”.

### Bài 3 — Phân tích ba nhóm

Tính treatment/control conversion, absolute uplift và relative uplift cho ba nhóm **mới tiếp cận, đang tương tác, ngủ đông**. Nhóm nào có absolute uplift cao nhất? Nhóm nào có relative uplift cao nhất?

### Bài 4 — Incremental booking count theo treatment sample

Với 200 treatment/200 control mỗi nhóm, tính incremental bookings trong 200 treatment của từng nhóm. Tại sao kết quả là **12+10+8**, không phải **32+50+18**?

### Bài 5 — Incremental contribution theo margin

Biết margin/booking mới là 300.000 VND, đang tương tác 600.000 VND, ngủ đông 800.000 VND. Tính incremental contribution trước campaign cost theo từng nhóm và toàn campaign.

### Bài 6 — Net value và ROI

Chi phí 20.000 VND cho **mỗi người được gán treatment**, kể cả không booking. Tính cost của từng nhóm và tổng, net value theo nhóm và toàn bộ, ROI incremental và contribution multiple. Nêu rõ tử số của từng tỷ lệ.

### Bài 7 — Break-even conversion lift

Tính **ngưỡng conversion absolute uplift (pp)** để mỗi phân khúc có net value =0, với margin/booking và chi phí toy. Nhóm nào hiện có point estimate dưới ngưỡng?

### Bài 8 — Cỡ mẫu và độ bất định

Vì sao uplift dương **+6/+5/+4 pp** của ba nhóm chưa đủ kết luận từng nhóm đều có tác động dương với độ tin cậy 95%? Khoảng tin cậy Wald xấp xỉ của uplift tổng trong bài là bao nhiêu?

### Bài 9 — Kiểm định heterogeneity

Tính chênh conversion uplift giữa nhóm mới và ngủ đông. Tại sao không so p-value riêng từng nhóm để kết luận effect khác nhau? Hãy nêu một phép kiểm định hoặc ước lượng trực tiếp thích hợp.

### Bài 10 — ITT và người mở email

Giả sử trong 200 treatment của một nhóm chỉ 80 người mở email. Tại sao không phân tích 80 người đó rồi so với toàn control như một ITT effect? Nếu muốn đo tác động do thật sự nhận/đọc thông điệp, cần gì?

### Bài 11 — Sample ratio mismatch

Một kiểm tra khác (không thay toy) phát hiện treatment/control theo ba nhóm là **250/150**, **200/200**, **150/250**, dù tổng vẫn 600/600. Đây có thể là vấn đề gì? Phải làm gì trước khi công bố causal effect?

### Bài 12 — Fan-out khi JOIN booking với click

Một user có 4 click events và 2 booking hợp lệ, mỗi booking margin 100.000 VND. Nếu JOIN thẳng clicks với bookings theo user và SUM margin, số tổng có thể bị nhân lên thành bao nhiêu? Thiết kế aggregate an toàn hơn là gì?

### Bài 13 — Nhóm mới có nhiều booking nhưng net âm

Nhóm mới có 12 incremental bookings trên 200 treatment users và margin 300.000 VND/booking. Tại sao net value của nhóm vẫn âm? Nếu giảm chi phí campaign từ 20.000 xuống 15.000 VND/treatment user, net point estimate thay đổi thành bao nhiêu trong **riêng nhóm mới**, giữ mọi outcome như cũ?

### Bài 14 — Simpson's paradox (tình huống độc lập)

High baseline: T=80/100, C=9/10. Low baseline: T=1/10, C=20/100. Tính raw pooled T/C conversion và standardized treatment effect với target weights 50/50. Tại sao hai kết luận có thể trái dấu?

### Bài 15 — Không có randomized holdout (tình huống độc lập)

Trước/sau: nhóm được nhắm campaign 10%→18%, nhóm không được nhắm 8%→13%. Tính Difference-in-Differences. Giải thích ít nhất ba giả định hoặc rủi ro khiến kết quả **chưa chắc là causal effect**.

### Bài 16 — Tăng chi phí toàn bộ campaign (độ nhạy giả định)

Giả sử **mọi treatment-assigned user** trong toy phải chịu thêm **5.000 VND**, thành **25.000 VND/user**, còn conversion và margin không đổi. Tính tổng cost mới và **incremental net value mới**; nhóm nào net âm hoặc dương?

### Bài 17 — Đổi margin của một phân khúc (độ nhạy giả định)

Giả sử margin/booking của **nhóm đang tương tác** từ 600.000 xuống **400.000 VND** ở **cả treatment lẫn control**, các điều kiện khác không đổi. Tính incremental contribution và net value **riêng nhóm này**. Vì sao không được chỉ giảm treatment margin mà vẫn giữ control margin cũ trong kịch bản “margin chung giảm”?

### Bài 18 — Relative lift và ngân sách

Nếu ngủ đông có relative uplift **80%** nhưng absolute uplift chỉ **4 pp**, trong khi nhóm mới có **6 pp** nhưng net âm, bạn nên chọn nhóm nào để mở rộng trước? Nêu thêm ít nhất bốn điều kiện/kiểm tra cần có trước khi quyết định thực sự.

### Bài 19 — Long-term iCLV và pull-forward

Một chiến dịch khiến booking xảy ra **trong 30 ngày sớm hơn**, nhưng tổng booking trong 90 ngày **không tăng**. Có thể có uplift 30d dương nhưng incremental 90d net âm không? Nếu có, giải thích vì sao. Dữ liệu nào cần để đánh giá iCLV?

### Bài 20 — Viết báo cáo 6–8 câu

Viết báo cáo ngắn cho product/CRM team với đủ: **cỡ mẫu và phân tầng**, conversion treatment/control, uplift tổng, incremental bookings, margin tăng thêm, campaign cost, net value, giới hạn CI/subgroup và hành động tiếp theo. Tránh tuyên bố một phân khúc “chắc chắn thắng” hoặc ROI chính xác của toàn bộ thị trường.

## 19. Đáp án và hướng dẫn tự đối chiếu

<details>
<summary>Mở phần đáp án sau khi tự giải</summary>

**Bài 1.** **Không.** Treatment có **100 booking quan sát**, nhưng holdout tương đương 600 người cũng có **70 booking**. Theo thiết kế giả định, phần tăng thêm ước lượng là **100−70=30 booking**; 70 là counterfactual baseline ước lượng chứ không phải booking của chính 600 người treatment đã quan sát ở trạng thái không gửi.

**Bài 2.** `p_T=100/600≈16,67\%`; `p_C=70/600≈11,67\%`. Absolute lift = **+5 điểm phần trăm**. Relative lift = `(100-70)/70≈+42,86\%`. **42,86% tương đối** có mẫu số control booking baseline, không phải 42,86 pp.

**Bài 3.** Mới: T **16%**, C **10%**, **+6 pp**, relative **+60%**. Đang tương tác: T **25%**, C **20%**, **+5 pp**, relative **+25%**. Ngủ đông: T **9%**, C **5%**, **+4 pp**, relative **+80%**. **Mới** có absolute uplift cao nhất; **ngủ đông** có relative uplift cao nhất do baseline thấp. Chưa suy giá trị ròng từ bảng conversion.

**Bài 4.** Mới: `200×0,06=12`; đang tương tác: `200×0,05=10`; ngủ đông: `200×0,04=8`. Tổng **30 incremental bookings**. `32+50+18=100` là số booking quan sát ở treatment, bao gồm những booking có thể xảy ra nếu không có chiến dịch.

**Bài 5.** Mới: `12×300.000=3.600.000`. Đang tương tác: `10×600.000=6.000.000`. Ngủ đông: `8×800.000=6.400.000`. Tổng **16.000.000 VND** trước campaign cost.

**Bài 6.** Cost mỗi phân khúc `200×20.000=4.000.000`, tổng **12.000.000 VND**. Net mới **−400.000**; đang tương tác **+2.000.000**; ngủ đông **+2.400.000**; tổng **+4.000.000 VND**. ROI incremental = `4/12≈+33,33\%`, numerator là **net incremental value**. Contribution multiple = `16/12≈1,33×`, numerator là **gross incremental contribution trước cost**, **không phải revenue**.

**Bài 7.** Ngưỡng `cost/margin`: mới `20.000/300.000=6,67` pp, đang tương tác `20.000/600.000=3,33` pp, ngủ đông `20.000/800.000=2,50` pp. Nhóm mới chỉ có **+6 pp** theo point estimate nên dưới hòa vốn, tạo net âm. Ngưỡng được tính với margin/booking cố định theo giả định toy.

**Bài 8.** Mỗi segment chỉ có **200/200 user**; SE cho chênh tỷ lệ không nhỏ so với effect. CI Wald từng nhóm đều chứa 0: xấp xỉ mới **[−0,56; +12,56] pp**, đang tương tác **[−3,17; +13,17] pp**, ngủ đông **[−0,99; +8,99] pp**. Tổng có `\Delta=+5` pp, CI xấp xỉ **[+1,06; +8,94] pp** dưới mô hình đơn giản. CI conversion tổng dương **không thay CI net value**.

**Bài 9.** Chênh uplift mới–ngủ đông = `6−4=+2` pp. Cần CI/kiểm định **interaction/contrast** giữa effects; khoảng xấp xỉ từ bài là **[−6,25; +10,25] pp** nên chưa có bằng chứng chặt rằng nhóm mới thật sự có effect lớn hơn. Khác biệt ý nghĩa thống kê giữa hai kiểm định riêng **không phải kiểm định chênh effects**.

**Bài 10.** Opens xảy ra **sau assignment**, những người mở tin tự chọn khác người không mở. Lọc còn 80 rồi so với control **không còn ITT** và có post-treatment selection bias. Muốn tác động của việc thực sự nhận/đọc cần design như randomized encouragement/IV với các giả định phù hợp hoặc một estimand/thiết kế khác; không dùng openers-only difference.

**Bài 11.** Tổng 600/600 vẫn cân nhưng phân bố **trong từng stratum** không đúng 200/200. Có thể là SRM, lỗi assignment, leakage, suppression filter hoặc mất event log. Cần kiểm tra randomizer và eligibility theo nhánh, **không xóa người để “làm đẹp” tỷ lệ**, tạm ngừng kết luận causal nếu assignment không đáng tin.

**Bài 12.** JOIN trực tiếp 4 click rows × 2 bookings sẽ cho **8 rows** và nếu mỗi booking margin 100.000, `SUM` có thể thành **800.000 VND** thay vì **200.000 VND**. Hãy aggregate booking margin một dòng/user trước, aggregate click một dòng/user nếu cần diagnostics, rồi LEFT JOIN từng aggregate về assignment.

**Bài 13.** Incremental margin mới **3.600.000 VND**, campaign cost ban đầu **4.000.000**, nên net **−400.000**. Với cost **15.000/user**, chi phí mới `200×15.000=3.000.000`, net nhóm mới = **+600.000 VND**, với điều kiện tất cả outcome/margin giữ nguyên. Đây là sensitivity calculation, không phải kết quả một chiến dịch ưu đãi rẻ hơn đã được thử.

**Bài 14.** Raw pooled T = `81/110≈73,64\%`, C = `29/110≈26,36\%`, chênh **+47,27 pp**. Nhưng trong từng nhóm treatment thấp hơn control **10 pp**. Chuẩn hóa 50/50: `0,5×(-10)+0,5×(-10)=−10` pp. Kết luận đảo dấu vì **mix baseline** trong arms khác nhau; raw pooled rate không đúng estimand target sau chuẩn hóa.

**Bài 15.** DiD `(18−10)−(13−8)=8−5=+3` pp. Chưa chắc causal vì nhóm có thể có **nonparallel trends**, một can thiệp/mùa vụ chỉ tác động một nhóm, selection/attrition thay đổi qua thời gian, anticipation hoặc đo lường không đồng nhất. Cần pre-trend checks và thiết kế nhận diện có căn cứ.

**Bài 16.** Cost mới `600×25.000=15.000.000`. Incremental contribution không đổi **16.000.000**, net mới **+1.000.000 VND**. Theo nhóm, cost mới **5.000.000**: mới `3,6−5=−1,4` triệu; đang tương tác `6−5=+1,0` triệu; ngủ đông `6,4−5=+1,4` triệu. Tổng `−1,4+1,0+1,4=+1,0` triệu.

**Bài 17.** Nhóm đang tương tác có **10 incremental bookings**, margin mới **400.000** nên incremental contribution `10×400.000=4.000.000`, cost vẫn 4 triệu, net **0 VND**. Vì giả định là **margin chung theo booking ở cả hai nhánh giảm**, phải tính từ T `50×400.000=20m` và C `40×400.000=16m` để lấy chênh 4m; không chỉ giảm T rồi giữ C cũ vì như vậy là **kịch bản thay đổi biên riêng nhánh treatment**, một giả định khác.

**Bài 18.** **Không thể xác định “nên mở rộng nhóm nào” chỉ từ toy.** Ngủ đông có net point estimate cao hơn, nhưng CI tương tác rộng, outcome/margin chưa chắc ổn định khi scale. Cần: (i) net-value CI, (ii) interaction/multiple testing/replication, (iii) ledger/campaign cost và refund QA, (iv) supply/capacity, (v) guardrails/privacy/consent, (vi) marginal economics khi rollout. Có thể ưu tiên **thử nghiệm xác nhận** hơn là chốt ngân sách.

**Bài 19.** Có. Campaign có thể **kéo booking từ tháng sau vào tháng này**, nên conversion 30d tăng nhưng cumulative 90d không tăng; nếu có thêm coupon/marketing cost, net 90d có thể **âm**. Cần theo dõi user-level margin/cost ở 30/60/90d, booking time, repeat/cancel/refund, giá trị dài hạn, chiết khấu và mẫu đối chứng đủ mature; không lấy LTV trung bình lịch sử làm tác động tăng thêm.

**Bài 20.** Ví dụ: “Thí nghiệm giả định có 1.200 khách hàng đủ điều kiện, chia ba phân khúc trước treatment và random 200 treatment/200 holdout trong từng nhóm. Trong 30 ngày, treatment tạo 100 booking từ 600 người (16,67%), control tạo 70 từ 600 người (11,67%). Absolute ITT uplift tổng là +5 điểm phần trăm, tương đương 30 booking tăng thêm ước lượng. Incremental contribution trước chi phí là 16 triệu VND và campaign cost là 12 triệu, nên net point estimate +4 triệu. Net theo nhóm mới/đang tương tác/ngủ đông lần lượt −0,4/+2,0/+2,4 triệu VND. Các CI conversion riêng bao gồm 0 và chưa chứng minh khác biệt effect giữa các nhóm; CI cho net value cần được tính từ user-level margin/cost. Cần đối soát ledger, assignment/SRM, refund, guardrails và thử nghiệm xác nhận trước khi mở rộng hoặc tối ưu ngân sách.”

</details>

## Checklist đánh giá chiến dịch theo nhóm khách hàng

- [ ] Đã xác định **câu hỏi quyết định**, estimand và policy được đem so (gửi chiến dịch **so với không gửi**).
- [ ] Đã tách **attributed conversions** khỏi **incremental conversions** có counterfactual.
- [ ] Đã chốt **eligibility**, population, tenant, canonical user ID và thời điểm assignment.
- [ ] Các segment **không chồng lấn** và được khóa từ **dữ liệu trước treatment**.
- [ ] Đã randomize và audit assignment trong từng segment/stratum; không có user bị gán hai arm.
- [ ] Đã kiểm tra SRM **theo strata**, không chỉ ở tổng T/C.
- [ ] Có kiểm tra baseline balance và instrumentation/A/A khi cần.
- [ ] Đã đặt **primary outcome, outcome window, guardrails, MDE/power và quy tắc stopping** trước khi xem kết quả.
- [ ] Đã phân tích **ITT theo assigned arm**; không lọc openers/clickers/converters hậu nghiệm.
- [ ] Đã chốt booking **final status as-of** và cửa sổ/ingestion/refund maturity.
- [ ] Không JOIN assignment×clicks×bookings gây nhân booking/margin.
- [ ] Đã đưa **mọi assigned user**, gồm người không booking, vào mẫu số và cost.
- [ ] Đã xác minh **conversion vs booking count**, revenue/GMV vs contribution margin.
- [ ] Đã khóa **cost inclusions/exclusions**, không trừ ưu đãi hai lần hoặc quên fixed cost.
- [ ] Đã tính **absolute uplift (pp)** và **relative lift (%)**, không trộn hai đơn vị.
- [ ] Với segment sizes khác, đã dùng đúng **target population weights** hoặc giải thích sample estimand.
- [ ] Đã tính incremental bookings bằng **rate difference × exposure base thích hợp**.
- [ ] Đã tính incremental margin và net contribution **trên user-level**, không nhân sai margin gộp.
- [ ] Đã đối soát tổng contribution, cost và net giữa từng segment với toàn campaign.
- [ ] Đã đặt tên ROI/multiple đúng tử số: **margin**, **revenue**, hay **net**.
- [ ] Đã báo **n, point estimates, CI, effect interactions** và chỉnh nhiều so sánh khi phù hợp.
- [ ] Không tuyên bố một subgroup effect mạnh hơn chỉ từ p-value hoặc ROI point estimate cao nhất.
- [ ] Đã xem sample independence, marketplace interference và control contamination.
- [ ] Nếu dùng quan sát thay randomization, đã nêu rõ confounding và điều kiện DiD/matching.
- [ ] Đã đo hoặc dự kiến kiểm tra **cumulative effects** và pull-forward/cannibalization trước khi suy iCLV.
- [ ] Không extrapolate 600 treatment thành 1.200 rollout mà giấu giả định capacity/chi phí.
- [ ] Đã xem guardrails: refund, complaints, unsubscribes, service quality, fairness/privacy.
- [ ] Có kế hoạch đo tiếp bằng holdout/rollout từng phần và kiểm tra incremental outcomes ngoài mẫu.
- [ ] Báo cáo nói rõ **dữ liệu giả định hay thực**, thời gian, population, maturity, giới hạn và mức chắc chắn.

## Ghi nhớ

**Chiến dịch có nhiều booking không có nghĩa tất cả booking ấy là tăng thêm.** Muốn đánh giá theo nhóm khách hàng, hãy xác định segment **trước can thiệp**, phân nhóm treatment/holdout hợp lệ và dùng **ITT trên toàn bộ người được gán**, kể cả không mở tin hoặc không đặt thuê. Trong bộ dữ liệu nhân tạo 1.200 người (ba segment, mỗi segment 200 treatment/200 control), treatment có **100/600=16,67%** booking conversion so với control **70/600=11,67%**. **Uplift là +5 điểm phần trăm**, tương đương **30 booking tăng thêm ước lượng**, không phải 100. Theo các mức margin giả định, phần contribution tăng thêm là **16 triệu VND**; trừ **12 triệu VND** chi phí campaign, net point estimate còn **+4 triệu VND**, ROI theo định nghĩa incremental net/cost **+33,33%**. Ba phân khúc có point estimate net **−0,4 / +2,0 / +2,4 triệu VND**, nhưng **CI uplift từng phân khúc còn chứa 0**, và khác biệt giữa các subgroup chưa được xác nhận. **Dữ liệu as-of, identity, booking ledger, chi phí, nhiều phép so sánh, tác động dài hạn và tính công bằng** quyết định kết quả có đáng dùng hay không. Trong **DATA_ANALYTICS**, hãy dùng SQL/Python/R để tái lập đối soát, báo cả point estimates lẫn uncertainty, và chỉ kết luận **giá trị tăng thêm có căn cứ** khi thiết kế đối chứng và dữ liệu thực sự hỗ trợ.








