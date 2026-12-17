# Chọn thời gian chạy theo chu kỳ kinh doanh và lượng dữ liệu

Một nhóm sản phẩm muốn thử **luồng đặt thuê thiết bị mới** bằng A/B test. Quản lý hỏi: **“Chúng ta cần chạy thử trong bao nhiêu ngày để biết liệu luồng mới có làm tăng tỷ lệ khách đặt thuê thành công?”** Nếu trả lời “đủ 10.000 lượt là dừng” thì thử nghiệm có thể chỉ kéo dài qua các ngày làm việc, bỏ qua cuối tuần. Nếu trả lời “chạy đúng một tuần” thì mỗi nhóm có thể quá ít người dùng để phát hiện mức thay đổi có ý nghĩa. Nếu vừa thấy p-value nhỏ đã dừng, nguy cơ kết luận sai tăng khi liên tục nhìn kết quả mà không có thiết kế tuần tự phù hợp.

**Thời lượng A/B test không chỉ là phép chia cỡ mẫu cho traffic mỗi ngày.** Nó phải đồng thời đáp ứng **lượng thông tin thống kê**, **chu kỳ hành vi kinh doanh**, **thời điểm bắt đầu/khép cửa sổ kết quả**, **độ trễ ghi nhận** và **điều kiện vận hành an toàn**. Có những bài toán thu đủ số lượng trong hai ngày nhưng vẫn cần chạy qua nhiều chu kỳ tuần; cũng có bài toán chạy tròn một tháng nhưng chưa đủ mẫu cho mục tiêu đã cam kết.

Bài **“Chọn thời gian chạy theo chu kỳ kinh doanh và lượng dữ liệu”** thuộc chương **Thiết kế A/B test cơ bản** của học phần **DATA_ANALYTICS**. Học phần hướng tới việc chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu, sử dụng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ. Bài này hướng dẫn lựa chọn **lịch tuyển người vào thử nghiệm, thời gian chạy tối thiểu, cỡ mẫu, cửa sổ quan sát kết quả, thời gian chờ dữ liệu và quy tắc dừng** bằng một ví dụ xuyên suốt có công thức, bảng và Python.

**Nguyên tắc cốt lõi:** trước khi bật A/B test, hãy chốt **đơn vị randomization, metric chính, MDE, alpha, power, lưu lượng thực có thể phân bổ, các chu kỳ cần bao phủ, cửa sổ trưởng thành của nhãn và quy tắc dừng**. Đừng lấy p-value hiện tại để quyết định tùy hứng ngày kết thúc.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **thời gian tuyển mẫu**, **thời gian trải nghiệm can thiệp**, **thời hạn đủ dữ liệu cho metric** và **ngày phân tích kết quả**.
2. Giải thích vì sao **chu kỳ thứ trong tuần, cuối tuần, ngày nhận lương, đầu/cuối tháng, chiến dịch, dịp lễ và mùa vụ** ảnh hưởng đến việc chọn thời gian A/B test.
3. Ước lượng cỡ mẫu cho kiểm định **hai tỷ lệ độc lập**, hiểu tác động của **baseline, MDE, alpha, power và tỷ lệ phân nhóm**.
4. Tính **lượng người đủ điều kiện** theo ngày và tuần, tránh nhầm traffic thô, session và số người được randomize.
5. Chuyển cỡ mẫu thành **số tuần trọn vẹn** và xem kịch bản traffic thấp hơn dự báo.
6. Chốt **cửa sổ outcome bảy ngày** và thời gian chờ **đối soát nhãn**, không ghi người chưa đủ theo dõi thành thất bại.
7. Thiết kế các điều kiện **dừng theo kế hoạch, kéo dài do thiếu mẫu, dừng an toàn và kiểm tra chất lượng dữ liệu**.
8. Phân biệt **theo dõi chất lượng thử nghiệm** với **liên tục thử ý nghĩa thống kê rồi dừng**.
9. Nhận biết các trường hợp cần điều chỉnh thiết kế vì **randomization theo cụm, nhiều lần tham gia, nhiều biến thể hoặc nhiều metric chính**.
10. Viết một **experiment run plan** có ngày bắt đầu/kết thúc, số mẫu, lịch mùa vụ, trách nhiệm theo dõi và giới hạn diễn giải.

## 2. Bốn loại “thời gian” thường bị trộn lẫn

Một A/B test có thể có bốn mốc hoặc khoảng thời gian khác nhau:

| Khái niệm | Câu hỏi | Ví dụ trong bài |
|---|---|---|
| **Enrollment / recruitment period** | Đến khi nào người mới được gán A hoặc B? | Bốn tuần liên tiếp, thứ Hai đến hết Chủ nhật |
| **Exposure period** | Khi nào người dùng có cơ hội tương tác với thay đổi? | Từ lần vào luồng đặt thuê đủ điều kiện |
| **Outcome attribution window** | Kết quả được tính trong bao lâu sau lần gán/tiếp xúc mốc? | Đặt thuê thành công trong **7 × 24 giờ** |
| **Data maturation / readout lag** | Khi nào nhãn cuối cùng đã đủ thời gian và được đối soát? | Thêm **7 ngày theo dõi** và **2 ngày chờ đối soát** sau khi khóa tuyển mẫu |

Đối với một người được randomize vào cuối ngày cuối cùng của thử nghiệm, outcome có thể chỉ xác định **sau đó một tuần**. Đọc báo cáo ngay khi tắt enrollment rồi gọi toàn bộ người “chưa đặt” là `0` sẽ khiến các cohort cuối kỳ bị theo dõi ngắn hơn.

**Thời gian tuyển mẫu không nhất thiết bằng thời gian quan sát kết quả.** Khi báo “test chạy bốn tuần”, hãy nói rõ bốn tuần đó là **tuyển người mới** hay **tính cả giai đoạn chờ outcome**.

### 2.1. Một timeline có thể kiểm toán

~~~mermaid
flowchart LR
    A["Chốt hypothesis, randomization, metric, power"] --> B["Kiểm instrumentation và A/A hoặc dry run"]
    B --> C["Mở tuyển mẫu A/B"]
    C --> D["Khóa tuyển mẫu theo ngày/lượng mẫu đã chốt"]
    D --> E["Chờ người cuối đủ 7 ngày outcome"]
    E --> F["Chờ 2 ngày đối soát log giả định"]
    F --> G["Freeze dataset, QA, phân tích và báo cáo"]
~~~

Trong thực tế có thể cần **ramp-up** (ví dụ 5%→25%→50% traffic) để kiểm an toàn, nhưng giai đoạn ramp-up phải được định nghĩa rõ là **có/không tính vào phân tích chính**. Đừng trộn dữ liệu giai đoạn cơ chế phân nhóm thay đổi vào giai đoạn ổn định mà không mô tả mô hình phân tích và exposure.

## 3. Tình huống giả định xuyên suốt

Một nền tảng cho thuê thiết bị muốn so hai thiết kế luồng đặt thuê:

- **A (control):** luồng đang dùng.
- **B (treatment):** luồng đặt thuê được rút gọn.
- **Đơn vị phân nhóm:** **người dùng đủ điều kiện duy nhất**, tại **lần đầu** vào luồng trong thời gian tuyển mẫu. Gán nhóm bền vững theo `user_id`.
- **Phân bổ:** 50% A và 50% B, với cơ chế randomization thực sự; số lượng từng nhóm có thể dao động ngẫu nhiên.
- **Metric chính:** tỷ lệ người **có ít nhất một đơn thuê được xác nhận trong 7 ngày** kể từ lần được randomize.
- **Giá trị Y:** 1 nếu có đơn xác nhận trong cửa sổ; 0 nếu **đã đủ thời gian theo dõi** mà không có; chưa biết nếu chưa trưởng thành hoặc dữ liệu có lỗi.
- **Tỷ lệ nền dự kiến:** `p_A=10%`.
- **MDE theo quyết định:** muốn có công suất phát hiện mức `p_B=12%`, tức tăng **2 điểm phần trăm** hay **20% tương đối** so với 10%.
- **Mức ý nghĩa:** `alpha=0.05`, kiểm định **hai phía** cho một metric chính và hai nhánh.
- **Power mục tiêu:** 80% nếu hiệu ứng thật là mức MDE trong giả định thiết kế.
- **Lưu lượng dự báo trước lọc:** **360 người duy nhất/ngày làm việc** và **220 người/ngày cuối tuần**.
- **Lọc trước randomization:** giả định **10% không đủ điều kiện** do quy tắc đã thống nhất (ví dụ tài khoản thử nghiệm/bot). Sau lọc, toàn bộ người được randomize được giữ theo nguyên tắc **intention-to-treat (ITT)**.
- **Độ trễ nhãn:** 7 ngày quan sát outcome cộng tối đa **2 ngày đối soát** theo giả định.
- **Mốc lịch minh họa:** mở enrollment thứ Hai **02/11/2026**, khóa sau bốn tuần vào **30/11/2026 00:00**, theo giờ **Asia/Ho_Chi_Minh**.

**Các ngày, tỷ lệ, lưu lượng và loại trừ trên hoàn toàn là giả định học tập**, không phải kế hoạch hay dữ liệu thật của một công ty. Lịch triển khai thật phải được kiểm với lịch nghỉ, thay đổi sản phẩm, chiến dịch, bảo trì và dữ liệu traffic thực tế. Các con số không được hiểu là đo lường người dùng của Rental App.

### 3.1. Hợp đồng đo lường metric

| Thành phần | Quy tắc trong ví dụ |
|---|---|
| **Khóa randomization** | Một `user_id` duy nhất, gán A/B bền vững |
| **Thời điểm gốc `t0`** | Timestamp lần đầu đủ điều kiện và được gán nhóm |
| **Sự kiện dương** | Có ít nhất một đơn thuê được **xác nhận hợp lệ** |
| **Cửa sổ** | Từ `t0` đến hết `t0 + 7×24 giờ` theo quy tắc biên được chốt |
| **Mẫu số** | Tất cả người được randomize và đủ tiêu chuẩn **định nghĩa trước gán**; không loại sau gán chỉ vì không tương tác |
| **Mỗi người** | Đóng góp một giá trị Y tối đa, dù có nhiều session/đơn |
| **Chưa đủ bảy ngày** | Chưa có nhãn âm chính thức |
| **Data quality** | Phải đối soát sự kiện xác nhận, gán nhóm, trùng user, timezone và log đến trễ |

Nếu chính sách nghiệp vụ yêu cầu “đã thanh toán” thay vì “đơn đã xác nhận”, đây là **metric khác**. Nếu người có đơn rồi bị hủy trong 7 ngày, phải định nghĩa rõ kết quả nào hợp lệ. Một metric không nhất quán khiến mọi công thức sample size trở nên vô nghĩa về mặt quyết định.

## 4. Vì sao phải phủ chu kỳ kinh doanh, không chỉ đủ n?

### 4.1. Thứ trong tuần: ngày làm việc khác cuối tuần

Người thuê thiết bị có thể tìm kiếm vào thứ Hai, so giá giữa tuần và đặt thuê vào cuối tuần. Dịch vụ hỗ trợ, thiết bị sẵn có hoặc hoạt động marketing cũng có thể khác vào thứ Bảy/Chủ nhật.

Nếu thử nghiệm đạt 8.000 người trong **hai ngày thứ Hai và Ba** rồi đóng, ước lượng chủ yếu mô tả người xuất hiện trong hai ngày đó. Nó không đại diện tự động cho nhóm người cuối tuần. Đối với sản phẩm dùng quanh tuần, thường cần thu thập **nhiều chu kỳ đầy đủ từ thứ Hai đến Chủ nhật** để tránh ngày bắt đầu/kết thúc làm méo cơ cấu.

**“Một tuần” cũng chưa chắc đủ.** Một sự kiện quảng cáo hoặc sự cố trong tuần duy nhất có thể làm kết quả bất thường. Nhiều tuần liên tiếp giúp quan sát tính lặp lại, dù không thay thế giả định về việc quần thể trong tương lai giống giai đoạn thử.

### 4.2. Chu kỳ tháng và ngày nhận lương

Một số hành vi có nhịp **đầu tháng, giữa tháng, ngày nhận lương, cuối tháng hoặc thời điểm phát hành hóa đơn**. Bốn tuần từ **02/11 đến 29/11/2026** phủ **bốn chu kỳ thứ trong tuần**, nhưng **không bao gồm ngày 01/11 hoặc 01/12**.

Vì vậy, nếu người quản lý kỳ vọng hiệu ứng áp dụng cho **ngày đầu tháng**, bốn tuần này **chưa đủ bao phủ chu kỳ đó**, ngay cả khi số người đã vượt mục tiêu. Có thể phải:

- Chọn mốc bắt đầu khác để lấy đúng giai đoạn kinh doanh.
- Chạy qua **một hoặc nhiều mốc đầu tháng** với kế hoạch có kiểm soát.
- Định nghĩa trước ước lượng riêng cho ngày lương hoặc cohort đặc biệt (nhưng cần kiểm power).
- Tách kết luận “trung bình trong bốn tuần khảo sát” khỏi “trung bình trong mọi tuần của năm”.

Không suy rằng **28 ngày = một tháng kinh doanh đầy đủ**.

### 4.3. Dịp lễ, mùa cao điểm và chiến dịch

Trước khi chốt lịch, xem:

- Ngày nghỉ lễ, lễ hội, ngày trả lương hoặc nghỉ học tại các thị trường phục vụ.
- Khuyến mãi, giảm giá, chiến dịch quảng cáo hoặc hợp tác sắp chạy.
- Lịch ra tính năng lớn, thay đổi chính sách thanh toán/giao nhận.
- Sự cố tracking, bảo trì, downtime và thiếu nguồn cung thiết bị.
- Xu hướng theo mùa, thời tiết hoặc hoạt động ngoài trời nếu ảnh hưởng nhu cầu.

**Randomization đồng thời A/B** thường giúp hai nhóm cùng chịu những cú sốc chung trong kỳ, nhưng không đảm bảo một hiệu ứng đo trong mùa cao điểm sẽ áp dụng cho mùa thấp điểm. Nếu người dùng hoặc kênh đến vào hai nhánh theo quy trình khác nhau, ngay cả cân bằng chung cũng cần kiểm tra.

### 4.4. Chu kỳ khác nhau cần các quyết định khác nhau

| Bối cảnh | Chu kỳ quan trọng | Hệ quả lên lịch |
|---|---|---|
| Đặt thuê hằng ngày | Tuần làm việc/cuối tuần | Nhiều tuần trọn vẹn, ngày bắt đầu/kết thúc rõ |
| Thanh toán gắn ngày nhận lương | Đầu/giữa tháng | Bao phủ mốc thanh toán có liên quan, không chỉ 28 ngày |
| Nhu cầu thiết bị theo mùa | Tháng/quý/lễ | Giới hạn suy rộng hoặc thiết kế giai đoạn dài hơn |
| Giao dịch B2B | Chu kỳ báo giá/phê duyệt | Outcome horizon dài và cần theo dõi đủ kỳ |
| Khuyến mãi ngắn hạn | Ngày chiến dịch | Định nghĩa mục tiêu là **hiệu ứng trong chiến dịch**, không suy rộng bình thường |
| Luồng người dùng mới | Hiệu ứng học/novelty | Theo dõi hiệu ứng theo tuần, không chỉ một ngày đầu |
| Tái thuê | 30/60/90 ngày | Thời gian đủ nhãn thường dài hơn enrollment |

**Không có thời lượng cố định áp dụng cho mọi A/B test.** Lịch được quyết định bởi mục đích suy luận và dữ liệu thực tế, rồi mới kết hợp với sample-size calculation.

## 5. MDE, alpha và power: ba khái niệm không thể tráo đổi

### 5.1. Baseline và MDE

Trong ví dụ:

\[
p_A=0.10,\qquad p_B=0.12.
\]

Chênh lệch tuyệt đối mục tiêu:

\[
\delta=p_B-p_A=0.02
=\boxed{2\ \text{điểm phần trăm}}.
\]

Mức tăng tương đối:

\[
\frac{p_B-p_A}{p_A}
=\frac{0.02}{0.10}
=\boxed{20\%}.
\]

**2 điểm phần trăm khác 2% tương đối.** Tăng tương đối 2% từ baseline 10% chỉ là tăng đến 10,2% (tức 0,2 điểm phần trăm), cần lượng dữ liệu lớn hơn rất nhiều để phát hiện với power tương tự.

**MDE – Minimum Detectable Effect** trong kế hoạch là **độ lớn hiệu ứng mà thiết kế muốn có khả năng phát hiện với power đã chọn**, không phải “mọi hiệu ứng nhỏ hơn MDE đều bằng 0”, cũng không tự là ngưỡng hiệu quả kinh doanh đáng triển khai.

Để MDE có ý nghĩa, phải hỏi: **tăng 2 điểm phần trăm có đủ bù chi phí phát triển, hỗ trợ và tác động phụ không?** Nếu ngưỡng nghiệp vụ là 1 điểm phần trăm, việc chọn MDE 2 điểm chỉ để giảm thời gian test có thể làm thiết kế không đáp ứng mục tiêu.

### 5.2. Alpha và power

- **Alpha `α=0.05`**: với kiểm định được quy định trước và giả thuyết không đúng theo mô hình, mức giới hạn xác suất **bác bỏ sai H0** theo thiết kế là 5% trong điều kiện giả định.
- **Power `1−β=0.80`**: nếu hiệu ứng thật đúng bằng mức đã chọn để tính, xác suất kiểm định bác bỏ H0 là khoảng 80% theo giả định thiết kế.
- **Power 80% không có nghĩa** nếu thử nghiệm có kết quả không đáng kể thì có 80% xác suất phương án B vô ích.
- **Alpha 5% không có nghĩa** có đúng 5% xác suất kết luận quan sát được là sai trong mọi bối cảnh.
- Power phụ thuộc vào **mức hiệu ứng thật**: hiệu ứng nhỏ hơn MDE thường khó phát hiện hơn.

Trong một thử nghiệm ngẫu nhiên hai nhóm, giả thuyết khác biệt hai phía thường viết:

\[
H_0:p_B-p_A=0
\quad\text{vs}\quad
H_1:p_B-p_A\ne0.
\]

Nếu câu hỏi chính thực sự là **non-inferiority** hoặc **equivalence**, đó là thiết kế khác, biên khác, cỡ mẫu và quy tắc khác; không đổi hướng kiểm định sau khi thấy dữ liệu.

## 6. Tính cỡ mẫu cho hai tỷ lệ độc lập

### 6.1. Công thức xấp xỉ thông dụng

Với hai nhóm phân bổ **1:1**, mỗi người chỉ được đếm một lần, biến Y nhị phân và các người dùng **độc lập đủ gần** theo thiết kế, một xấp xỉ cỡ mẫu **mỗi nhóm** cho kiểm định hai phía là:

\[
n_{\mathrm{arm}}\approx
\frac{
\left[
z_{1-\alpha/2}\sqrt{2\bar p(1-\bar p)}
+
z_{1-\beta}\sqrt{p_A(1-p_A)+p_B(1-p_B)}
\right]^2
}{
(p_B-p_A)^2
},
\]

với:

\[
\bar p=(p_A+p_B)/2.
\]

Ở đây:

\[
p_A=0.10,\ p_B=0.12,\ \bar p=0.11,
\]

\[
\alpha=0.05,\ 1-\beta=0.80,
\]

\[
z_{0.975}\approx1.960,\quad
z_{0.80}\approx0.842.
\]

Thay số:

\[
n_{\mathrm{arm}}
\approx
\frac{
\bigl[
1.960\sqrt{2(0.11)(0.89)}
+
0.842\sqrt{0.10(0.90)+0.12(0.88)}
\bigr]^2
}{(0.02)^2}
\approx3840.85.
\]

Làm tròn **lên**, cần:

\[
\boxed{n_{\mathrm{arm}}=3841}
\]

hay **tối thiểu 7.682 người** trên cả hai nhóm theo **xấp xỉ thiết kế này**.

Đây là công thức **lập kế hoạch** với **xấp xỉ chuẩn** và tỷ lệ cố định giả định, **không phải bảo đảm đúng 80% power trong mọi thực nghiệm**. Với tỷ lệ rất nhỏ, cỡ mẫu nhỏ, tỷ lệ phân bổ khác 1:1, dữ liệu theo cụm hoặc mô hình/kiểm định khác, cần phép tính tương ứng (exact, simulation hoặc power library được kiểm định).

### 6.2. Python/SciPy tính có thể tái lập

~~~python
import math
import numpy as np
import pandas as pd
from scipy.stats import norm

p_a = 0.10
p_b = 0.12
alpha = 0.05
power_target = 0.80

p_bar = (p_a + p_b) / 2
z_alpha = norm.ppf(1 - alpha / 2)
z_power = norm.ppf(power_target)

numerator = (
    z_alpha * np.sqrt(2 * p_bar * (1 - p_bar))
    + z_power * np.sqrt(
        p_a * (1-p_a) + p_b * (1-p_b)
    )
) ** 2

n_per_arm_raw = numerator / (p_b - p_a) ** 2
n_per_arm = math.ceil(n_per_arm_raw)
n_total = 2 * n_per_arm

print("Mỗi nhóm (chưa làm tròn):", n_per_arm_raw)
print("Mỗi nhóm:", n_per_arm)   # 3841
print("Cả hai nhóm:", n_total)   # 7682

assert n_per_arm == 3841
assert n_total == 7682
~~~

Nếu dùng hàm cỡ mẫu hai tỷ lệ của một thư viện chuyên dụng, cần ghi **cùng định nghĩa effect size, kiểm định một/hai phía, ratio, alpha, power**. Không so hai kết quả khác nhau khi một công cụ đã dùng continuity correction còn công cụ kia chưa dùng.

### 6.3. Cỡ mẫu rất nhạy với MDE

Giữ baseline 10%, kiểm định hai phía 5%, power 80%, phân nhóm 1:1:

| Tỷ lệ B giả định | MDE tuyệt đối | MDE tương đối | Xấp xỉ n/nhóm | Với 1.008 người/nhóm/tuần, cần ít nhất |
|---|---:|---:|---:|---:|
| 11% | **+1 điểm %** | +10% | **14.751** | **15 tuần** |
| 12% | **+2 điểm %** | +20% | **3.841** | **4 tuần** |
| 13% | **+3 điểm %** | +30% | **1.774** | **2 tuần về lượng mẫu** |
| 14% | **+4 điểm %** | +40% | **1.035** | **2 tuần về lượng mẫu** |

Bảng thể hiện **nhu cầu số lượng**, **không có nghĩa chạy hai tuần luôn đủ thời gian chu kỳ kinh doanh**. Nếu chính sách yêu cầu ít nhất bốn chu kỳ tuần để đại diện hành vi, thời gian tối thiểu vẫn là bốn tuần **ngay cả khi phép chia n/traffic cho ra hai tuần**.

Ngược lại, nếu mục tiêu phải phát hiện **+1 điểm %**, chạy bốn tuần theo lưu lượng này **không đủ power**, dù đã phủ bốn chu kỳ tuần.

## 7. Ước lượng lượng người có thể randomize theo ngày

### 7.1. Không dùng sessions thay cho unique users

Lưu lượng thường xuất hiện dưới nhiều cách đếm:

- **Pageviews**: một khách có thể tải nhiều trang.
- **Sessions**: một khách có thể quay lại trong nhiều phiên.
- **Booking attempts**: một khách có thể thử nhiều lần.
- **Unique eligible users**: số người đáp ứng tiêu chuẩn **trước khi randomize**.
- **Assigned users**: số người đã nhận A/B, có khả năng theo dõi outcome.
- **Analyzable users**: người có nhãn hợp lệ theo chính sách định trước.

Nếu đơn vị randomization là **người**, cỡ mẫu `3841` là **người/nhóm**, không phải `3841` session/nhóm. Một người quay lại 10 lần **không tự tạo ra 10 đơn vị độc lập**.

Trước khi chốt thời lượng, phải xem báo cáo traffic trên **đúng khóa randomization** và **đúng bộ lọc eligibility**. Số lượt website tổng không thay được số người có thể gán nhóm.

### 7.2. Forecast weekday và weekend

Dự báo của bài:

| Ngày | Người vào phễu trước lọc | Tỷ lệ đủ điều kiện | Người đủ điều kiện | Dự kiến mỗi nhóm 50/50 |
|---|---:|---:|---:|---:|
| Thứ Hai–Thứ Sáu (mỗi ngày) | 360 | 90% | **324** | **162** |
| Thứ Bảy–Chủ nhật (mỗi ngày) | 220 | 90% | **198** | **99** |

Một tuần thứ Hai đến Chủ nhật:

\[
N_{\mathrm{eligible,week}}
=5\times324+2\times198
=1620+396
=\boxed{2016}.
\]

Dự kiến mỗi nhóm:

\[
N_{\mathrm{arm,week}}
=\frac{2016}{2}
=\boxed{1008}.
\]

**Lưu ý:** 10% loại trừ ở ví dụ là **lọc đủ điều kiện trước randomization**. Nó **không phải** lý do được xóa 10% người đã randomize vì họ không click hoặc không đặt thuê. Việc loại người sau gán theo hành vi chịu ảnh hưởng từ can thiệp sẽ phá tính so sánh của ITT.

### 7.3. Chuyển sample size thành số tuần

Theo dự báo:

\[
\text{Số tuần để đủ mẫu}
=
\left\lceil\frac{3841}{1008}\right\rceil
=
\boxed{4\text{ tuần}}.
\]

Bốn tuần:

\[
N_{\mathrm{arm,4week}}=4\times1008=\boxed{4032}.
\]

Tổng hai nhóm:

\[
N_{\mathrm{total,4week}}=8064.
\]

Số dự kiến hơn mục tiêu mỗi nhóm là `4032−3841=191`, chỉ khoảng **5%**. Đây không phải vùng đệm quá lớn trước những sai lệch traffic đáng kể.

### 7.4. Kịch bản traffic thấp hơn

Nếu traffic đủ điều kiện thực tế chỉ đạt **80% dự báo**:

\[
1008\times0.8\approx806.4
\text{ người/nhóm/tuần}.
\]

Bốn tuần chỉ đạt khoảng:

\[
806.4\times4\approx3225.6
\text{ người/nhóm},
\]

**không đủ** `3841`. Khi đó:

\[
\left\lceil\frac{3841}{806.4}\right\rceil
=\boxed{5\text{ tuần}}.
\]

Một kế hoạch hợp lý cần xác định trước **khi nào và tối đa tới đâu được gia hạn**, ví dụ: *“Tối thiểu bốn tuần trọn vẹn; nếu chưa đạt 3.841 người mỗi nhóm thì gia hạn theo các tuần trọn vẹn, tối đa thêm hai tuần, chỉ căn cứ số người và chất lượng dữ liệu, không căn cứ p-value.”*

Nếu tới giới hạn vẫn thiếu cỡ mẫu, báo rõ **underpowered**, trình bày effect/CI và giới hạn; không âm thầm nới MDE hoặc tiếp tục không thời hạn chỉ để tìm kết quả có ý nghĩa.

## 8. Dựng lịch A/B test theo ngày bằng pandas

### 8.1. Lịch minh họa bốn tuần trọn vẹn

Ngày tuyển mẫu:

- **Bắt đầu:** thứ Hai **02/11/2026 00:00**, giờ `Asia/Ho_Chi_Minh`.
- **Kết thúc tuyển mẫu:** ngay trước thứ Hai **30/11/2026 00:00**, tức bao gồm đến cuối Chủ nhật 29/11.
- **Độ dài:** đúng **28 ngày = 4 tuần từ thứ Hai tới Chủ nhật**.
- **Một randomization/user**: người quay lại nhiều ngày vẫn giữ nhóm cũ và không được tính người mới.

~~~python
dates = pd.date_range(
    "2026-11-02",
    periods=28,
    freq="D",
    tz="Asia/Ho_Chi_Minh",
)

calendar = pd.DataFrame({"date_local": dates})
calendar["weekday"] = calendar["date_local"].dt.weekday
calendar["is_weekend"] = calendar["weekday"] >= 5
calendar["week_index"] = np.arange(len(calendar)) // 7 + 1

calendar["users_before_filter"] = np.where(
    calendar["is_weekend"], 220, 360
)

# Giả định: 10% được loại theo tiêu chuẩn TRƯỚC gán nhóm.
calendar["eligible_users"] = (
    calendar["users_before_filter"] * .90
).astype(int)

calendar["expected_per_arm"] = (
    calendar["eligible_users"] // 2
)

print(calendar.head(8).to_string(index=False))

assert len(calendar) == 28
assert calendar["week_index"].nunique() == 4
assert calendar["users_before_filter"].sum() == 8960
assert calendar["eligible_users"].sum() == 8064
assert calendar["expected_per_arm"].sum() == 4032
~~~

Các giá trị chẵn trong ví dụ giúp tính kế hoạch chia 50/50 chính xác. **Randomization thực tế không đảm bảo mỗi ngày tuyệt đối cân 50/50**. Khi báo cáo, dùng số được gán **thực sự** ở từng nhánh; kiểm sample ratio mismatch (SRM) nếu lệch bất thường.

### 8.2. Kế hoạch theo từng tuần

~~~python
weekly_plan = (
    calendar.groupby("week_index")
    .agg(
        start_date=("date_local", "min"),
        raw_users=("users_before_filter", "sum"),
        eligible_users=("eligible_users", "sum"),
        expected_each_arm=("expected_per_arm", "sum"),
    )
)

weekly_plan["cum_each_arm"] = (
    weekly_plan["expected_each_arm"].cumsum()
)

print(weekly_plan.to_string())
~~~

| Tuần | Khoảng thứ Hai–Chủ nhật | Người trước lọc | Người đủ điều kiện | Dự kiến mỗi nhóm | Lũy kế mỗi nhóm |
|---|---|---:|---:|---:|---:|
| 1 | 02–08/11 | 2.240 | 2.016 | 1.008 | 1.008 |
| 2 | 09–15/11 | 2.240 | 2.016 | 1.008 | 2.016 |
| 3 | 16–22/11 | 2.240 | 2.016 | 1.008 | 3.024 |
| 4 | 23–29/11 | 2.240 | 2.016 | 1.008 | **4.032** |

Đây là **kế hoạch traffic**, không phải dữ liệu kết quả thử nghiệm. Không sử dụng các con số dự kiến làm `n` thật khi tính SE/CI sau triển khai.

### 8.3. Kiểm tra mốc bốn tuần và scenario âm traffic

~~~python
import math

expected_per_arm_week = int(
    weekly_plan["expected_each_arm"].iloc[0]
)

weeks_nominal = math.ceil(
    n_per_arm / expected_per_arm_week
)

weeks_traffic_down_20pct = math.ceil(
    n_per_arm / (expected_per_arm_week * .80)
)

print("Tuần theo traffic dự báo:", weeks_nominal)       # 4
print("Tuần nếu hụt 20% traffic:", weeks_traffic_down_20pct)  # 5

assert weeks_nominal == 4
assert weeks_traffic_down_20pct == 5
~~~

**Không làm tròn traffic ngược để tạo số người**: nếu dự kiến 806,4 người/nhóm/tuần, con số đó chỉ là **kỳ vọng**. Quyết định gia hạn dựa trên **số người unique đủ điều kiện đã gán thực**, không dựa trên phần thập phân của forecast.

## 9. Cửa sổ nhãn và ngày có thể đọc kết quả

### 9.1. Theo dõi bảy ngày kể từ thời điểm gán

Giả sử mỗi người được gán nhóm ở `assigned_at`. Nhãn:

\[
Y_i=
\mathbf 1\{
\exists\text{ đơn xác nhận hợp lệ trong }
[assigned\_at_i, assigned\_at_i+7\text{ ngày}]
\}.
\]

Đây là khái niệm outcome chỉ **xác định đầy đủ** khi qua bảy ngày theo dõi và dữ liệu đủ tin cậy. Một khách được gán cuối ngày 29/11 có thể đặt ngày 05/12 và vẫn được tính. Nếu chốt dữ liệu ngay 30/11, người này sẽ bị gán Y=0 sai.

Trong thực tế, cần quyết định dùng cửa sổ `[t0,t0+7d]`, `[t0,t0+7d)` hoặc một quy tắc ranh giới khác và **giữ nhất quán trong SQL, Python, dashboard**. Với ví dụ bài này dùng bao gồm mốc cuối và dữ liệu được đối soát.

### 9.2. Lịch đủ nhãn cho cohort cuối

Enrollment kết thúc ngay trước:

\[
t_{\mathrm{close}}
=\text{30/11/2026 00:00, giờ Việt Nam}.
\]

Nếu dùng cận trên thận trọng là `t_close`, thời hạn theo dõi cuối:

\[
t_{\mathrm{outcome\ complete}}
=t_{\mathrm{close}}+7\text{ ngày}
=\text{07/12/2026 00:00}.
\]

Giả định dữ liệu cần **tối đa hai ngày** để đối soát:

\[
t_{\mathrm{readout\ ready}}
=\text{09/12/2026 00:00, giờ Việt Nam}.
\]

~~~python
enrollment_start = pd.Timestamp(
    "2026-11-02T00:00:00",
    tz="Asia/Ho_Chi_Minh",
)
enrollment_close = pd.Timestamp(
    "2026-11-30T00:00:00",
    tz="Asia/Ho_Chi_Minh",
)

outcome_horizon = pd.Timedelta(days=7)
data_validation_lag = pd.Timedelta(days=2)

last_outcome_ready = (
    enrollment_close + outcome_horizon
)
readout_ready = (
    last_outcome_ready + data_validation_lag
)

assert (enrollment_close - enrollment_start).days == 28
print("Khóa tuyển mẫu:", enrollment_close)
print("Đủ outcome cuối:", last_outcome_ready)
print("Có thể bắt đầu readout theo giả định:", readout_ready)
~~~

**Mốc 09/12 chỉ là giả định kế hoạch.** Nếu hệ thống thanh toán hoặc xác nhận có backfill hơn hai ngày, phải tiếp tục đối soát theo data contract. Nếu số liệu đã đủ sớm hơn, vẫn không được đọc trước khi mọi người đạt outcome horizon theo kế hoạch.

### 9.3. Chỉ tạo nhãn âm khi đúng thời điểm

Một ví dụ đơn giản để kiểm logic:

~~~python
assigned_at = pd.to_datetime(pd.Series([
    "2026-11-02T10:00:00+07:00",
    "2026-11-29T23:00:00+07:00",
]))
first_confirmation_at = pd.to_datetime(pd.Series([
    "2026-11-03T12:00:00+07:00",
    None,
]))

# Snapshot quá sớm để coi người thứ hai là Y=0.
snapshot_early = pd.Timestamp(
    "2026-12-01T00:00:00",
    tz="Asia/Ho_Chi_Minh",
)

label_ready = (
    assigned_at + pd.Timedelta(days=7) <= snapshot_early
)

assert label_ready.tolist() == [True, False]
~~~

Trong ví dụ này, điều kiện `label_ready` **chỉ kiểm thời gian**, không xác nhận hệ thống event đã đầy đủ hoặc ghi đúng timestamp. Để gắn Y=1/0, cần join sự kiện xác nhận có chất lượng và chính sách xử lý missing rõ ràng.

**Không loại người đã randomize khỏi ITT chỉ vì chưa click**; sự không click có thể là hệ quả của B. Nếu không theo dõi được outcome vì lỗi logging, đó là **missing outcome**, phải nêu quy trình giải quyết và phân tích độ nhạy, không tự coi là thất bại.

## 10. Hai điều kiện độc lập để xác định thời gian chạy tối thiểu

Một cách tư duy có ích:

\[
T_{\mathrm{enrollment,min}}
\ge
\max\left\{
T_{\mathrm{sample\ required}},
T_{\mathrm{business\ cycle\ required}}
\right\},
\]

trong đó:

- `T_sample required`: thời gian để nhận đủ **người độc lập theo đơn vị randomization** ở hai nhóm.
- `T_business cycle required`: thời gian để bao phủ chu kỳ **thực sự cần** cho quần thể/metric và tránh ngày bắt đầu/kết thúc tạo thiên lệch đại diện.

Sau enrollment, còn:

\[
T_{\mathrm{readout}}
=
T_{\mathrm{enrollment\ close}}
+
T_{\mathrm{outcome\ horizon}}
+
T_{\mathrm{data\ lag}}.
\]

**Không cộng máy móc bảy ngày outcome vào thời gian tuyển mẫu cho mọi người**: các cohort đầu đã được theo dõi trong khi cohort sau vẫn đang tuyển. Chỉ cohort cuối mới quyết định thời gian chờ tối đa sau khóa tuyển.

### 10.1. Áp vào ví dụ

- Theo cỡ mẫu: **4 tuần**.
- Theo chu kỳ tuần: giả định mục tiêu phủ **ít nhất 4 tuần trọn vẹn** để có nhiều chu kỳ weekday/weekend.
- Theo chu kỳ tháng: nếu phải đại diện ngày 1 hằng tháng, lịch **02–29/11 chưa đủ**; cần **xem lại ngày bắt đầu hoặc kéo dài**.
- Theo nhãn: **thêm 7 ngày** sau enrollment.
- Theo đối soát giả định: **thêm 2 ngày**.

Vì thế kế hoạch kỹ thuật là **bốn tuần enrollment + tối đa chín ngày trước readout**, với **điều kiện lịch kinh doanh bổ sung** cần kiểm trước khi quyết định.

### 10.2. Thời gian tối thiểu không đồng nghĩa thời gian tối đa

Một A/B test quá ngắn có thể thiếu mẫu hoặc chu kỳ; một test quá dài có thể chịu:

- Thay đổi giao diện khác trong sản phẩm.
- Chiến dịch mới, cơ cấu traffic hoặc mức giá thay đổi.
- Hiệu ứng novelty bị thay bằng hành vi đã học.
- Người dùng A/B tương tác chéo hoặc bị chuyển nhóm.
- Khó giữ các giả định nhất quán về can thiệp.

Do đó nên chốt **khoảng thời gian mục tiêu**, **quy tắc kéo dài giới hạn** và điều kiện ngừng do rủi ro. Không có nguyên tắc “cứ chạy càng lâu càng tốt”.

## 11. Quy tắc dừng thử nghiệm phải được xác định trước

### 11.1. Dừng theo kế hoạch, không theo p-value hằng ngày

Một quy tắc ví dụ:

> “Mở tuyển mẫu 00:00 ngày 02/11/2026. Chỉ dự kiến khóa sau khi phủ ít nhất **bốn tuần Mon–Sun** và đạt **3.841 người đã randomize mỗi nhóm** (tính theo unique user). Nếu thiếu traffic, có thể kéo dài từng **tuần trọn vẹn**, tối đa hai tuần, không căn cứ hiệu ứng quan sát hoặc p-value. Khóa xong chờ đủ 7 ngày outcome và 2 ngày đối soát giả định, kiểm dữ liệu rồi mới thực hiện **một phân tích xác nhận** theo kế hoạch.”

Quy tắc vừa có điều kiện **lượng dữ liệu** vừa có điều kiện **chu kỳ**, đồng thời có giới hạn tránh kéo dài vô hạn.

Nếu tới giới hạn mà số người không đủ, vẫn có thể báo effect và CI với ghi chú **không đạt cỡ mẫu mục tiêu**. Đừng thay đổi MDE sau khi thấy kết quả rồi gọi thử nghiệm “đủ power”.

### 11.2. Dừng do rủi ro an toàn khác dừng vì hiệu quả

Có thể cần dừng khẩn cấp vì:

- Tỷ lệ lỗi thanh toán tăng vượt ngưỡng cảnh báo đã chốt.
- Hệ thống mất dữ liệu hoặc gây trùng gán nhóm nghiêm trọng.
- Hỏng chức năng đặt thuê, ảnh hưởng trải nghiệm khách.
- Vấn đề pháp lý/quyền riêng tư/an toàn không thể tiếp tục.
- SRM hoặc instrumentation hỏng tới mức không thể tin kết quả.

**Dừng vì bảo vệ người dùng** có thể được phép theo kế hoạch giám sát, nhưng khi ấy **phân tích hiệu quả chính có thể không còn theo mẫu cố định**. Phải báo nguyên nhân, dữ liệu dùng được và giới hạn; không trình bày kết quả hậu kiểm như một thử nghiệm đã hoàn thành bình thường.

### 11.3. Đừng nhìn p-value mỗi ngày để quyết định dừng

Nếu ngày nào cũng tính p-value với ngưỡng 0,05 và **dừng ngay lần đầu nhỏ hơn 0,05**, xác suất báo dương tính giả trong cả quá trình có thể **cao hơn 5%**. Đây là vấn đề **optional stopping/peeking** của kiểm định cố định mẫu.

Có thể xem dữ liệu hằng ngày để **kiểm chất lượng**, nhưng không tùy tiện thay đổi ngày kết thúc theo hiệu ứng hoặc p-value. Nếu muốn dừng sớm có kiểm soát, cần **thiết kế phân tích tuần tự** (*group-sequential design, alpha spending, always-valid inference/e-values* theo phương pháp phù hợp), ghi lịch xem dữ liệu và ranh giới quyết định **trước khi chạy**.

## 12. Kiểm chất lượng hằng ngày: nhìn gì mà không phá giả định?

### 12.1. Dashboard giám sát vận hành

| Nhóm thông tin | Kiểm mỗi ngày | Dùng để quyết định gì? |
|---|---|---|
| **Enrollment** | Unique users được gán mỗi ngày, theo arm, theo kênh | Kiểm traffic đang đạt kế hoạch |
| **Tỷ lệ A/B** | Phân bổ 50/50, sample ratio mismatch | Phát hiện gán nhóm/log sai |
| **Eligibility** | Số bị loại **trước** randomization, quy tắc lọc | Phát hiện thay đổi traffic hợp lệ |
| **Event logging** | Missing `user_id`, đơn xác nhận trùng, tỷ lệ log chậm | Chất lượng dữ liệu outcome |
| **Cohort maturity** | Số người đã đủ bảy ngày theo dõi | Không coi cohort mới là thất bại |
| **Performance/safety** | Lỗi checkout, crash, thời gian tải, phàn nàn nghiêm trọng | Dừng nếu vượt ngưỡng an toàn |
| **Traffic mix** | Thiết bị, khu vực, kênh, weekday/weekend | Phát hiện lệch do nguồn traffic |
| **Change log** | Deploy, chiến dịch, lỗi/thiếu thiết bị | Ghi biến cố ảnh hưởng khả năng suy rộng |

**Không thay đổi thiết kế theo những metric hiệu quả chưa trưởng thành.** Theo dõi thử nghiệm khác với mở khóa quyết định sản phẩm.

### 12.2. Sample ratio mismatch (SRM)

Nếu dự kiến phân bổ **50/50**, tổng số người gán A và B có thể dao động. Nhưng lệch bất thường có thể báo vấn đề randomization, filter hoặc logging.

Một kiểm tra đơn giản với tổng `n_A+n_B` là **chi-square goodness of fit** đối với `50/50`:

\[
\chi^2
=
\sum_{g\in\{A,B\}}
\frac{(n_g-\mathrm{expected}_g)^2}
{\mathrm{expected}_g}.
\]

Ví dụ hư cấu có **3.700 A** và **4.300 B** trên tổng 8.000 người, trong khi dự kiến mỗi bên 4.000:

\[
\chi^2
=
\frac{(3700-4000)^2}{4000}
+
\frac{(4300-4000)^2}{4000}
=\boxed{45}.
\]

Đây là lệch rất lớn theo một thiết kế 50/50 đơn giản; cần điều tra trước khi tin kết quả.

~~~python
from scipy.stats import chisquare

assigned = np.array([3700, 4300])
expected = np.repeat(assigned.sum() / 2, 2)

srm = chisquare(assigned, f_exp=expected)

print("SRM chi-square:", srm.statistic)  # 45
print("SRM p:", srm.pvalue)             # rất nhỏ

assert np.isclose(srm.statistic, 45)
~~~

**SRM p-value không phải p-value của hiệu ứng sản phẩm.** Kiểm SRM trên **số được gán**, không dùng số “đã chuyển đổi” hay nhóm bị loại sau gán. Cần xét thiết kế phân tầng, randomization ratio khác 1:1, cụm hoặc cơ chế gán theo thời gian trước khi áp kỳ vọng 50/50 giản đơn.

### 12.3. Vì sao không dùng SRM p-value lớn để chứng minh dữ liệu tốt?

- SRM không phát hiện hết lỗi tracking hoặc thay đổi metric.
- Hai nhóm tổng thể có thể 50/50 nhưng một thiết bị/kênh bị thiếu log có hệ thống.
- Không có SRM không bảo đảm không có contamination hoặc interference.
- Kiểm SRM liên tục cũng có yếu tố nhiều lần kiểm; nên dùng như **chẩn đoán vận hành**, không biến từng p-value thành phát biểu hiệu quả.

## 13. Dữ liệu cuối kỳ: ước lượng hiệu ứng chứ không cộng tỷ lệ hằng ngày

Giả sử sau khi mọi cohort đã trưởng thành, có `n_A`, `n_B` người độc lập và `x_A`, `x_B` người có ít nhất một đơn xác nhận. Khi đó:

\[
\widehat p_A=\frac{x_A}{n_A},\qquad
\widehat p_B=\frac{x_B}{n_B},
\]

\[
\widehat\delta=\widehat p_B-\widehat p_A.
\]

Nếu dùng xấp xỉ SE **không gộp** cho CI của hiệu hai tỷ lệ:

\[
\widehat{\mathrm{SE}}(\widehat\delta)
=
\sqrt{
\frac{\hat p_A(1-\hat p_A)}{n_A}
+
\frac{\hat p_B(1-\hat p_B)}{n_B}
}.
\]

Một CI Wald hai phía 95% gần đúng:

\[
\widehat\delta\pm1.96\times
\widehat{\mathrm{SE}}(\widehat\delta).
\]

**Lưu ý:** đây là **CI xấp xỉ** khi các đơn vị user được coi độc lập và cỡ mẫu đủ; quy tắc kiểm định chính/p-value đã đăng ký có thể sử dụng cách khác. Với tỷ lệ rất nhỏ, thiết kế theo cụm hoặc hành vi liên quan nhau, cần phương pháp phù hợp.

### 13.1. Không tính `mean(daily_conversion_rate)` làm conversion rate toàn test

Giả sử ngày làm việc có 324 người đủ điều kiện còn cuối tuần có 198. Trung bình **không trọng số** của tỷ lệ từng ngày coi một ngày 198 người có tầm quan trọng ngang ngày 324 người. Nếu mục tiêu là tỷ lệ **trên mỗi người**, hãy dùng:

\[
\widehat p
=
\frac{\sum_d \text{người chuyển đổi ngày }d}
{\sum_d \text{người được gán ngày }d}.
\]

Không dùng `mean(x_d/n_d)` nếu estimand yêu cầu tỷ lệ trên **toàn bộ người dùng đã được randomize**. Hai thống kê có thể khác nhau khi traffic theo ngày khác.

### 13.2. Python mô phỏng outcome để minh họa phép cộng đúng

Đoạn sau **tạo outcome ngẫu nhiên hư cấu** theo xác suất 10%/12%. Nó **không phải kết quả thử nghiệm có thật** và không bảo đảm sẽ cho p-value dưới 0,05 dù cỡ mẫu được lập với power 80%.

~~~python
rng_outcomes = np.random.default_rng(31415)

daily = calendar[[
    "date_local", "week_index",
    "is_weekend", "expected_per_arm",
]].copy()

# Kết quả giả định trên những người được gán.
# Số gán thực trong mô phỏng lấy đúng forecast để dễ học.
daily["A_conversions"] = rng_outcomes.binomial(
    daily["expected_per_arm"].to_numpy(),
    .10,
)
daily["B_conversions"] = rng_outcomes.binomial(
    daily["expected_per_arm"].to_numpy(),
    .12,
)

n_a = int(daily["expected_per_arm"].sum())
n_b = n_a
x_a = int(daily["A_conversions"].sum())
x_b = int(daily["B_conversions"].sum())

rate_a = x_a / n_a
rate_b = x_b / n_b
diff = rate_b - rate_a

se_diff = np.sqrt(
    rate_a * (1-rate_a) / n_a
    + rate_b * (1-rate_b) / n_b
)
ci95 = (
    diff - norm.ppf(.975)*se_diff,
    diff + norm.ppf(.975)*se_diff,
)

print("nA,nB:", n_a, n_b)
print("xA,xB:", x_a, x_b)
print("rate A/B:", rate_a, rate_b)
print("Chênh B-A (điểm %):", 100*diff)
print("CI Wald 95%, điểm %:",
      100*ci95[0], 100*ci95[1])

assert (n_a, n_b) == (4032, 4032)
assert 0 <= x_a <= n_a
assert 0 <= x_b <= n_b
~~~

Vì dùng **random draw**, kết quả số `x_A,x_B`, CI và ý nghĩa thống kê cần **đọc từ output khi chạy**, không tự điền một kết quả cố định. Khi chạy thật phải dùng sự kiện người dùng theo quy tắc nhãn và ITT, không phát sinh binomial giả định.

### 13.3. Một metric phụ cần thời gian trưởng thành khác thì sao?

Nếu metric chính là conversion trong 7 ngày, nhưng guardrail là **tỷ lệ hủy đơn trong 30 ngày**, guardrail không thể kết luận đầy đủ sau 9 ngày. Có thể:

- Dùng chỉ số **an toàn tức thời** để theo dõi trong lúc test.
- Chờ đủ 30 ngày cho đánh giá đầy đủ guardrail được định nghĩa trước.
- Chọn thời gian chạy/phân tích phù hợp với **tiêu chí chính cùng các guardrail bắt buộc**.

Không hứa **“đã an toàn về hủy đơn 30 ngày”** sau chỉ 7 ngày follow-up. Nếu một tiêu chí dài hạn quan trọng cho rollout, lịch quyết định phải tính tới nó.

## 14. Hiệu ứng thay đổi theo thời gian và học sử dụng sản phẩm

### 14.1. Novelty effect và learning effect

Một thay đổi giao diện mới có thể khiến người dùng:

- Thử vì tò mò trong vài ngày đầu, rồi quay về hành vi cũ.
- Mất thời gian làm quen, nên những ngày đầu kém, sau đó tốt hơn.
- Gặp lỗi ban đầu được sửa giữa thử nghiệm.
- Không biết tính năng mới cho tới khi nhận thông báo nhiều lần.

Theo dõi effect theo ngày/tuần có thể giúp phát hiện điều này. Nhưng nếu thấy effect tuần 1 tốt, tuần 2 xấu và quyết định **chỉ báo tuần 1**, đó là chọn kết quả hậu nghiệm.

**Cách làm:** xác định trước estimand trung bình của giai đoạn tuyển mẫu, có thể thêm phân tích mô tả theo tuần để xem độ ổn định. Nếu định theo dõi tác động dài hạn ở người dùng quay lại, thiết kế cohort và thời gian follow-up phải phản ánh điều đó.

### 14.2. Phân tích theo tuần không có nghĩa bốn lần kiểm định chính

Có thể báo:

- Số người A/B từng tuần.
- Rate tuần theo **cohort được randomize**, sau khi mỗi cohort đủ outcome.
- Chênh lệch mô tả theo tuần và khoảng bất định nếu phù hợp.
- Tổng hiệu ứng toàn kỳ theo quy tắc phân tích trước.
- Tương tác **treatment×week** như phân tích thăm dò hoặc tiêu chí đã lập power riêng.

Không tự tuyên bố hiệu quả riêng cho mỗi tuần bằng bốn p-value 0,05 độc lập nếu kế hoạch không kiểm multiplicity.

### 14.3. Ngày bắt đầu ngẫu nhiên và ngày bắt đầu có chủ đích

Nếu bắt đầu giữa tuần, một giai đoạn 14 ngày vẫn có **hai lần mỗi thứ**, nhưng việc dừng theo thời điểm đạt n có thể kết thúc giữa tuần, khiến cơ cấu ngày không cân. Chọn khoảng **nguyên tuần** là quy tắc đơn giản, dễ giải thích; không phải luôn tối ưu nếu lịch có lễ hoặc sự kiện đặc biệt.

Các đội có thể dùng stratified randomization theo ngày/thiết bị/kênh để cân người dùng, nhưng **stratification không tự thay thế** yêu cầu đủ chu kỳ và đo đúng outcome.

## 15. Khi “nhiều dữ liệu” vẫn chưa đủ

### 15.1. Randomization theo user nhưng nhiều session

Một khách có 12 session và một đơn. Nếu gán một lần theo user, metric chính `has_booking_within_7d` vẫn chỉ có **một nhãn 0/1 trên khách**. Nếu phân tích 12 session như 12 người độc lập, cỡ mẫu bị thổi phồng và CI có thể quá hẹp.

Cỡ mẫu lập theo **3841 user/arm** chỉ áp dụng khi user là đơn vị độc lập theo giả định. Nếu khách cùng hộ, tổ chức hoặc có network spillover, có thể còn phụ thuộc giữa user.

### 15.2. Randomization theo cụm

Nếu thử nghiệm được bật theo **hub/chi nhánh** vì không thể phân hai luồng cho cùng điểm vận hành, đơn vị randomization là **hub**, không phải người.

Với trung bình `m` người/cụm và intracluster correlation `ρ`, một công thức xấp xỉ **design effect** trong mẫu cụm tương đối đều là:

\[
DE\approx1+(m-1)\rho.
\]

Ví dụ `m=50`, `ρ=0.02`:

\[
DE=1+49(0.02)=\boxed{1.98}.
\]

Đây là minh họa: có thể cần gần **gấp đôi thông tin danh nghĩa** so với trường hợp người độc lập, và số **cụm** cũng quyết định độ tin cậy. Không lấy 3841 người mỗi bên rồi coi tương đương một thử nghiệm có 2–3 hub mỗi bên.

### 15.3. Traffic không đồng nhất giữa các nhóm

Nếu chia traffic **80/20** thay vì 50/50, nhóm nhỏ hơn thường quyết định power. Với cùng tổng số người, phân bổ rất lệch có thể làm SE của hiệu tăng:

\[
SE(\widehat p_B-\widehat p_A)
\approx
\sqrt{
\frac{p_A(1-p_A)}{n_A}
+\frac{p_B(1-p_B)}{n_B}
}.
\]

Không chia tổng n cho 2 khi thiết kế phân bổ khác 1:1. Cần tính lại power/sample size theo ratio và guardrail, nhất là khi treatment mới có rủi ro nên phải ramp từ ít traffic.

### 15.4. Nhiều biến thể và nhiều metric

Nếu thử **A/B/C** hoặc đồng thời có nhiều tiêu chí chính, kế hoạch nhiều so sánh có thể yêu cầu:

- Chiến lược kiểm soát **family-wise error** hoặc **false discovery rate** phù hợp.
- Thay đổi alpha hiệu dụng/multiplicity.
- Tính cỡ mẫu cho những so sánh thật sự cần ra quyết định.
- Lịch đủ dữ liệu cho **metric chậm nhất** trong các điều kiện bắt buộc.

**Không dùng công thức hai tỷ lệ A/B với alpha 0,05 cho ba biến thể và tuyên bố tất cả kết luận đều có bảo đảm sai lầm 5%** nếu không xử lý thiết kế nhiều phép so.

## 16. Giám sát theo dữ liệu và dừng sớm hợp lệ: khi nào cần thiết kế khác?

### 16.1. Fixed horizon

Phương án của bài là **fixed-horizon design**:

1. Tính n, thời gian, chu kỳ và quy tắc trước.
2. Ghi nhận người trong enrollment đã đăng ký.
3. Không thay ngày dừng dựa trên hiệu ứng đang thấy.
4. Chờ outcome trưởng thành.
5. Thực hiện phân tích chính một lần theo kế hoạch, kèm kiểm định/CI phù hợp.

Có thể cho phép **gia hạn vì thiếu số người** theo quy tắc tiền định không phụ thuộc outcome, nhưng phải giữ minh bạch thay đổi lịch và quần thể.

### 16.2. Group-sequential và alpha spending

Nếu cần ra quyết định sớm khi hiệu ứng rất lớn hoặc rủi ro cao, cân nhắc các kế hoạch:

- **Group-sequential** với vài mốc phân tích định trước.
- **Alpha-spending** để phân phối lỗi loại I qua nhiều lần xem dữ liệu.
- **Always-valid inference/confidence sequences** nếu công cụ và giả định phù hợp.
- Thiết kế **an toàn** có ngưỡng dừng riêng cho sự cố.

Những phương pháp này yêu cầu quy tắc cụ thể về mốc xem, thống kê, alpha, tương quan giữa lần xem, độ trưởng thành outcome và cách điều chỉnh CI. **Không thể biến một dashboard p-value hằng ngày thành thiết kế tuần tự hợp lệ chỉ bằng việc gọi tên “sequential”.**

### 16.3. Không nhầm kết quả sớm với cohort hoàn thiện

Một dashboard hôm nay có thể cho biết người A được gán từ đầu tháng đã đủ bảy ngày, còn phần lớn B đến từ cuối tháng vì lỗi logging hoặc ramp-up. So tỷ lệ của những người **đã có Y** có thể tạo thiên lệch do **cơ cấu ngày/tuổi cohort khác nhau**.

Nếu dùng phân tích sớm có kiểm soát, cần bảo đảm người được so sánh có **cửa sổ quan sát tương đương** và mô hình phù hợp với dữ liệu chưa trưởng thành; tránh gán missing hoặc “chưa có kết quả” thành âm.

## 17. Đề xuất run plan hoàn chỉnh cho tình huống giả định

| Quyết định | Phương án minh họa |
|---|---|
| **Hypothesis** | B thay đổi tỷ lệ người có đơn xác nhận trong 7 ngày so với A |
| **Variant** | A luồng cũ, B luồng rút gọn |
| **Randomization** | Unique eligible user, gán bền vững 50/50 tại lần đầu đủ điều kiện |
| **Primary metric** | Có ít nhất một đơn xác nhận trong 7 ngày sau gán; ITT |
| **Baseline** | 10%, giả định cần xác minh bằng dữ liệu lịch sử |
| **MDE thiết kế** | +2 điểm %, từ 10% lên 12% |
| **Significance/power** | Hai phía `α=.05`, power 80% |
| **Cỡ mẫu** | Khoảng **3.841 người/nhóm**, chưa tính sai lệch do cơ chế phức tạp |
| **Traffic forecast** | 360 người/ngày làm việc, 220 cuối tuần **trước lọc** |
| **Eligibility** | 10% loại **trước** randomization → 1.008 người/nhóm/tuần |
| **Độ dài dự kiến** | **4 tuần trọn vẹn**, khoảng 4.032 người/nhóm |
| **Lịch tuyển mẫu** | 02/11 00:00 → trước 30/11/2026 00:00 (giờ Việt Nam) |
| **Kịch bản thiếu traffic** | Nếu hụt khoảng 20%, cần khoảng **5 tuần** |
| **Giới hạn gia hạn** | Định trước, theo tuần trọn vẹn và chỉ vì thiếu n/chất lượng |
| **Outcome horizon** | 7×24 giờ từ randomization của mỗi user |
| **Data lag** | Giả định thêm 2 ngày đối soát sau outcome cuối |
| **Readout sớm nhất giả định** | Từ **09/12/2026** nếu mọi log và nhãn đầy đủ |
| **Cycle QA** | 4 tuần weekday/weekend; cần kiểm có cần bao phủ **ngày đầu tháng** không |
| **Data QA** | SRM, uniqueness, logging, time-zone, label maturity, guardrails |
| **Phân tích** | Một primary comparison theo thiết kế; báo effect, CI, n, metric, giới hạn |
| **Quyền quyết định** | Owner sản phẩm + dữ liệu + kỹ thuật + vận hành phê duyệt plan trước khi mở |

**Điểm chưa được giải quyết chỉ từ số liệu giả định:** nếu trải nghiệm đặt thuê có chu kỳ nhận lương và ngày đầu tháng quan trọng, lịch 02–29/11 **không đủ cơ sở để suy rộng cho thời điểm đầu tháng**. Cần tham khảo dữ liệu trước can thiệp và chốt chu kỳ phù hợp trước khi chạy thật.

## 18. Tình huống cần thay đổi kết luận về số ngày

### Trường hợp A — Đủ n sau hai tuần nhưng cần bốn chu kỳ tuần

Một thử nghiệm có nhiều traffic hơn dự báo, đủ `3841` người/nhóm vào cuối tuần 2. Nếu kế hoạch yêu cầu **bốn tuần trọn vẹn** để phủ biến động hàng tuần, **không dừng chỉ vì đủ n**. Cỡ mẫu là **ngưỡng dưới** chứ không thay điều kiện chu kỳ.

### Trường hợp B — Chạy đủ bốn tuần nhưng thiếu 20% traffic

Mỗi nhóm có thể mới đạt khoảng `3226` thay vì `3841`. Nếu kế hoạch cho phép gia hạn từng tuần độc lập với kết quả, gia hạn tới **năm tuần**. Nếu có thay đổi lớn về sản phẩm giữa chừng, không tự gộp dữ liệu trước/sau thay đổi mà không xem lại validity và báo rõ thiết kế.

### Trường hợp C — Chưa có nhãn bảy ngày của cohort cuối

Enrollment kết thúc 29/11. Không đọc hiệu quả vào sáng 30/11 như mọi outcome đã hoàn chỉnh. Cần chờ tới sau ngày đủ horizon của **người cuối cùng**, cộng độ trễ đối soát, hoặc dùng một thiết kế phân tích censored data đã đăng ký phù hợp.

### Trường hợp D — Nhìn p-value thấy 0,03 vào ngày 9

Không dừng theo một p-value 0,03 nếu thiết kế chính đã cam kết fixed horizon. Có thể kiểm guardrail và data quality, nhưng **không có quyền tự tuyên bố thắng** trước khi đủ chu kỳ/n và outcome trưởng thành. Nếu có nhu cầu dừng sớm, phải thiết kế phương pháp tuần tự từ đầu.

### Trường hợp E — Có khuyến mãi lớn duy nhất trong tuần 3

Không tự xóa tuần 3 chỉ vì kết quả khó giải thích. Nếu chiến dịch là một phần của quần thể kinh doanh định xét, có thể giữ và phân tích độ dị biệt; nếu là vi phạm kế hoạch lớn, phải ghi sự kiện, xem validity và có thể chạy lại. Quy tắc loại trừ sau khi nhìn hiệu ứng tạo nguy cơ thiên lệch.

### Trường hợp F — Muốn kết luận tác động lên khách trung thành sau 30 ngày

Metric bảy ngày không trả lời câu hỏi 30 ngày. Phải chọn lại **metric, horizon, eligibility, cỡ mẫu và ngày readout**. Không gọi “A/B test bốn tuần” là đủ cho kết quả churn 30 ngày nếu người cuối chưa qua 30 ngày.

## 19. Bài tập thực hành

### Đề bài

Sử dụng **duy nhất tình huống giả định** của bài. Không cần tải tệp dữ liệu ngoài. Nếu code dùng random, chỉ báo kết quả sau khi chạy seed, không đoán cố định.

1. Vì sao câu “chạy tới 10.000 session là dừng” không phù hợp khi đơn vị randomization là **user**?
2. Phân biệt **thời gian enrollment**, **outcome horizon** và **data validation lag**.
3. Trong ví dụ, `p_A=0.10`, `p_B=0.12`. Tính MDE theo **điểm phần trăm** và tăng tương đối.
4. Với hai tỷ lệ độc lập, α=0,05, power=0,80, phân bổ 1:1, cỡ mẫu xấp xỉ mỗi nhóm là bao nhiêu?
5. Cỡ mẫu từ bài có bảo đảm **chắc chắn** p-value nhỏ hơn 0,05 nếu B thật sự tốt hơn A 2 điểm phần trăm không?
6. Tại sao cần xem lịch **thứ trong tuần/cuối tuần** trước khi quyết định ngày kết thúc?
7. Nếu một tuần có 5 ngày làm việc mỗi ngày 360 người trước lọc và 2 ngày cuối tuần mỗi ngày 220, tổng là bao nhiêu?
8. Nếu lọc 10% **trước randomization**, mỗi ngày làm việc/cuối tuần còn bao nhiêu người đủ điều kiện?
9. Từ lượng người đủ điều kiện, mỗi nhóm kỳ vọng bao nhiêu **người/tuần** với phân bổ 50/50?
10. Với `n_per_arm=3841`, theo lưu lượng dự báo, cần ít nhất bao nhiêu tuần?
11. Bốn tuần dự kiến có bao nhiêu người mỗi nhóm? Bao nhiêu người nhiều hơn mục tiêu?
12. Nếu traffic thực tế hụt 20%, bốn tuần còn đủ mẫu không? Cần khoảng bao nhiêu tuần?
13. Tại sao **không được loại sau randomization** những user không click vào luồng mới để tăng conversion rate?
14. Nếu enroll từ 02/11 đến trước 30/11/2026, bốn tuần đó có bao phủ **ngày 01 hằng tháng** không?
15. Nếu người cuối được randomize gần 30/11 00:00, outcome 7 ngày và data lag 2 ngày, ngày sớm nhất để readout theo kế hoạch là khi nào?
16. Tại sao không thể gán `Y=0` cho một người được randomize ngày 29/11 và chưa có đơn vào sáng 30/11?
17. Nếu hai nhóm được dự kiến 50/50, một kỳ có 3700 A và 4300 B, tính thống kê SRM chi-square.
18. Vì sao **p-value hiệu quả** nhìn mỗi ngày rồi dừng ngay khi `p<.05` là vấn đề?
19. Một test có bốn tuần đủ n nhưng outcome phụ là tỷ lệ hủy **30 ngày**. Có thể kết luận an toàn dài hạn ngay sau ngày 09/12 không?
20. Nếu randomization được thực hiện theo **hub** chứ không theo người, vì sao cỡ mẫu người của bài không thể áp máy móc?
21. Cùng một tuần, ngày thường có 324 người đủ điều kiện và cuối tuần 198. Vì sao nên tính conversion toàn kỳ bằng **tổng conversions/tổng users** thay vì `mean(daily_rate)`?
22. Viết một đoạn kết luận 4–6 câu với **baseline, MDE, n mỗi nhóm, số tuần, chu kỳ cần phủ, ngày label trưởng thành, kịch bản thiếu traffic và giới hạn**. Không báo kết quả thử nghiệm vì dữ liệu chỉ là forecast giả định.

### Gợi ý tự đối chiếu

1. Người có thể quay lại nhiều session; sample size theo user yêu cầu **mỗi người một lần randomize và một quan sát outcome**, không dùng session để tăng n giả.
2. Enrollment là cửa sổ **nhận/gán user mới**; outcome horizon là **7 ngày** theo dõi từng người; data lag là **2 ngày đối soát giả định** sau khi đủ outcome.
3. `12%-10%=2` **điểm phần trăm**, tương đương `(12%-10%)/10%=20%` tăng tương đối.
4. Công thức xấp xỉ hai phía cho `p_A=.10,p_B=.12` cho **3.841 người/nhóm**, tổng **7.682**.
5. Không. Power **80%** nghĩa còn xác suất **không phát hiện được** hiệu ứng MDE theo giả định. Chênh lệch quan sát và p-value thay đổi do lấy mẫu.
6. Nếu chỉ thu ngày làm việc, thành phần khách và hành vi có thể khác cuối tuần; cần phủ **chu kỳ thật liên quan** và tránh dừng giữa kỳ không cân.
7. `5×360 + 2×220 = 2.240` người trước lọc mỗi tuần.
8. Ngày làm việc `360×.9=324`; cuối tuần `220×.9=198`.
9. Sau lọc `5×324+2×198=2.016` unique user/tuần, chia đôi **1.008/nhóm/tuần**.
10. `ceil(3841/1008)=4` tuần.
11. `4×1008=4.032` người/nhóm, hơn mục tiêu `4.032−3.841=191` người/nhóm.
12. Giảm 20% → khoảng `1008×.8=806,4` người/nhóm/tuần. Bốn tuần khoảng **3.226**, thiếu mẫu; cần **5 tuần** theo forecast.
13. Không click có thể do can thiệp; loại người sau gán theo hành vi hậu randomization làm mất **ITT** và thiên lệch so sánh.
14. **Không.** Khoảng 02–29/11 không có ngày 01/11 hoặc 01/12. Nếu chu kỳ tháng quan trọng, cần chỉnh lịch/thiết kế.
15. Khóa trước 30/11 00:00, cộng 7 ngày outcome → 07/12 00:00, thêm 2 ngày đối soát → **09/12/2026 00:00** giờ Việt Nam theo giả định.
16. Người này chưa đủ bảy ngày; chưa có đơn **chưa phải thất bại** của cửa sổ bảy ngày.
17. Kỳ vọng mỗi bên 4000, `(3700−4000)^2/4000+(4300−4000)^2/4000=45`; cần điều tra SRM.
18. Thực hiện lặp kiểm định cố định mẫu rồi dừng khi lần đầu đạt ngưỡng làm tăng rủi ro dương tính giả; cần **fixed horizon** hoặc thiết kế tuần tự có kiểm soát.
19. **Không.** Cần đủ 30 ngày theo dõi và đối soát nếu đó là guardrail bắt buộc; metric bảy ngày không thay được.
20. Người cùng hub có thể tương quan; cỡ mẫu hiệu dụng và SE phụ thuộc số hub/ICC, không thể coi từng người là độc lập.
21. Vì số user mỗi ngày khác nhau; `sum(x_d)/sum(n_d)` ước lượng tỷ lệ trên **toàn bộ user**, còn trung bình tỉ lệ ngày cho trọng số ngang ngày.
22. Ví dụ: “Trong kế hoạch A/B giả định, baseline 10% và MDE +2 điểm phần trăm (B=12%) với alpha hai phía 5%/power 80% cần xấp xỉ 3.841 người mỗi nhóm. Lưu lượng sau lọc ước tính 1.008 user/nhóm/tuần, nên bốn tuần trọn vẹn dự kiến đủ 4.032/nhóm, nhưng nếu hụt 20% có thể cần năm tuần. Lịch 02–29/11 phủ bốn chu kỳ tuần song không bao phủ ngày đầu tháng; cần kiểm yêu cầu kinh doanh trước triển khai. Nếu khóa tuyển mẫu trước 30/11, readout sớm nhất theo horizon bảy ngày cộng data lag hai ngày là 09/12, khi log đã đủ và đối soát. Đây chỉ là tính toán thiết kế, không phải kết luận hiệu quả hoặc an toàn của phiên bản B.”

## 20. Checklist trước khi bật A/B test và công bố kết quả

- [ ] Đã chốt giả thuyết, **quần thể người dùng** và **đơn vị randomization**.
- [ ] Một người được gán nhóm bền vững; không đếm nhiều session thành nhiều mẫu độc lập.
- [ ] Điều kiện eligibility và loại trừ được đặt **trước randomization**, không lọc sau theo outcome.
- [ ] Chỉ số chính và **cửa sổ attribution** được định nghĩa, có owner dữ liệu xác nhận.
- [ ] Đã thống nhất `baseline`, **MDE tuyệt đối**, alpha, power và kiểm định một/hai phía.
- [ ] Tính sample size theo **đúng loại metric, phân bổ và cấu trúc phụ thuộc**.
- [ ] Đã dự báo **unique eligible users/ngày**, tách ngày làm việc và cuối tuần.
- [ ] Có kịch bản **traffic thấp hơn** và rule gia hạn giới hạn, không căn cứ p-value.
- [ ] Thời gian enrollment đủ **n và các chu kỳ kinh doanh quan trọng**, không chỉ đủ lượt.
- [ ] Đã kiểm lịch đầu/cuối tháng, lương, nghỉ lễ, chiến dịch và thay đổi sản phẩm.
- [ ] Có mốc bắt đầu, mốc khóa tuyển mẫu, timezone và lịch thứ cụ thể.
- [ ] Ghi rõ giai đoạn ramp-up có tính vào phân tích chính hay không.
- [ ] Xác định **label-ready time** cho từng cohort; không gán Y=0 khi chưa đủ theo dõi.
- [ ] Tính cả **data validation lag** trước ngày readout.
- [ ] Có dữ liệu ITT, rule xử lý missing và giám sát đối soát nguồn outcome.
- [ ] SRM, trùng gán, logging, category/thiết bị và độ ổn định được theo dõi.
- [ ] Guardrail và ngưỡng **dừng vì an toàn** được chốt trước.
- [ ] Không dùng **p-value xem mỗi ngày** để dừng một fixed-horizon test.
- [ ] Nếu muốn dừng sớm theo hiệu quả, có thiết kế **sequential** và alpha control hợp lệ.
- [ ] Có kế hoạch cho metric phụ **dài hạn** như hủy đơn trong 30 ngày.
- [ ] Phương pháp phân tích có xử lý cluster, seasonality, phân tầng hoặc nhiều biến thể khi cần.
- [ ] Không tuyên bố hiệu ứng theo mọi ngày/nhóm nếu nghiên cứu chưa đủ power hoặc bao phủ.
- [ ] Kết quả cuối báo **n thực, rate A/B, hiệu tuyệt đối/tương đối, CI, thời gian, missing và giới hạn**.
- [ ] Không coi đủ n là bằng chứng đã có hiệu quả; **data quality và giả định thiết kế** vẫn cần được kiểm.
- [ ] Mỗi thay đổi kế hoạch trong lúc chạy được ghi thời điểm/lý do và mức ảnh hưởng lên phân tích.

**Ghi nhớ:** một A/B test có thời lượng hợp lý phải thỏa **hai điều kiện độc lập**: **đủ số người theo thiết kế thống kê** và **đủ các chu kỳ hành vi kinh doanh liên quan đến kết luận**. Sau khi khóa tuyển mẫu còn phải chờ **toàn bộ cohort trưởng thành theo outcome** và **dữ liệu được đối soát**. Chọn thời gian thử nghiệm là một phần của thiết kế suy luận, không phải mẹo “chạy tới khi số liệu đẹp”: lịch, sample size, quy tắc dừng và giới hạn suy rộng phải được nêu rõ để khuyến nghị kinh doanh có căn cứ.
