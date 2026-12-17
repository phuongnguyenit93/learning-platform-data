# Phân tích metric dạng trung bình, tỷ lệ và ratio metric

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **mean metric**, **binary rate/proportion** và **ratio of sums** theo **đơn vị ngẫu nhiên hóa**, tử số, mẫu số, đơn vị đo và estimand.
2. Tính đúng **revenue per randomized user**, **conversion rate**, **CTR**, **average order value (AOV)** và chênh lệch tuyệt đối/tương đối trong một A/B test.
3. Giải thích vì sao **ratio of totals** khác **average of individual ratios**, và vì sao không được coi các lượt hiển thị hoặc đơn hàng của cùng người dùng là các mẫu độc lập.
4. Ước lượng độ bất định của mean metric bằng thống kê theo user, của binary rate bằng phương pháp cho tỷ lệ, và của ratio metric bằng **delta method/linearization** hoặc **cluster bootstrap** theo đơn vị ngẫu nhiên hóa.
5. Nhận diện các rủi ro về **mẫu số sau treatment**, metric bị điều kiện hóa bởi hành vi mua, số 0, phân phối lệch, giao diện tracking và tỷ lệ phân bổ mẫu không đúng kỳ vọng (**SRM**).
6. Thực hành với **Python/pandas, NumPy, SciPy** và **R** để lập scorecard, đối soát số liệu, tính sai số chuẩn minh họa và thử kiểm tra độ nhạy.
7. Báo cáo A/B test có căn cứ: phân biệt **effect size, confidence interval, p-value, ý nghĩa thực tiễn, guardrails** và giới hạn của quyết định triển khai.

Trong module **DATA_ANALYTICS**, nhà phân tích chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu, dùng **Python hoặc R** để khám phá, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, rồi đưa ra khuyến nghị có căn cứ. Trong chương **Đọc kết quả A/B test**, bài toán trước khi tính p-value là **xác định metric thực sự đo điều gì**. Cùng là một con số phần trăm, nhưng conversion rate theo user và click-through rate theo impression có **cơ chế lấy mẫu, mẫu số và sai số chuẩn** khác nhau.

**Trọng tâm:** Trong A/B test ngẫu nhiên hóa theo **người dùng**, đơn vị độc lập để suy luận thường là **người dùng**, dù dữ liệu gốc có nhiều phiên, lượt hiển thị, click hoặc đơn hàng trên một người. Sai grain hoặc sai mẫu số có thể khiến bảng kết quả trông thuyết phục nhưng **độ bất định và diễn giải nhân quả sai**.

## 1. Chốt thiết kế A/B test trước khi tính metric

Giả sử một sản phẩm số muốn kiểm tra giao diện đề xuất sản phẩm:

> “Giao diện B có cải thiện giá trị kinh doanh so với giao diện A không, và các chỉ số chuyển đổi, tương tác, đơn hàng có thay đổi ra sao?”

Để minh họa, giả sử một thử nghiệm có:

- **A (control):** giao diện đang sử dụng.
- **B (treatment):** giao diện đề xuất mới.
- **Đơn vị ngẫu nhiên hóa:** **user_id**, mỗi người được gán A hoặc B một lần.
- **Cửa sổ kết quả:** **7 ngày sau thời điểm phân bổ**, theo cùng quy tắc với cả hai nhóm.
- **Đối tượng:** người dùng đủ điều kiện theo tiêu chí cố định trước treatment.
- **Outcome:** click hợp lệ, đơn hàng hoàn tất và doanh thu ròng đã ghi nhận trong cửa sổ.
- **Thiết kế:** giả định không có chuyển nhóm/crossover, assignment logging chính xác, không có interference lớn, và mọi người dùng đã đủ thời gian quan sát.
- **Dữ liệu bên dưới:** **hoàn toàn giả định để học**, không phải dữ liệu kinh doanh thật hay bằng chứng triển khai.

Phép phân tích chính được định nghĩa ở cấp **được phân bổ** (intention-to-treat, ITT): kể cả người không nhấp hoặc không mua vẫn nằm trong mẫu số user của nhóm đã được gán, miễn là thuộc quần thể đủ điều kiện đã quy định.

### 1.1. Hợp đồng metric

| Metric | Tử số | Mẫu số | Đơn vị/estimand | Loại chính trong bài |
| --- | --- | --- | --- | --- |
| **Revenue per user (RPU)** | Tổng doanh thu của user trong 7 ngày | Số **người dùng ngẫu nhiên hóa** | Nghìn VND/user; trung bình doanh thu/user | **Mean** |
| **Orders per user (OPU)** | Tổng đơn hàng của user | Số user ngẫu nhiên hóa | Đơn/user; trung bình biến đếm/user | **Mean** |
| **User conversion rate (CVR)** | Số user có **ít nhất một** đơn | Số user ngẫu nhiên hóa | Xác suất user chuyển đổi trong 7 ngày | **Binary rate/proportion** |
| **CTR theo impression** | Tổng số impression có click | Tổng impression hợp lệ | Click/impression, tỷ số tổng | **Ratio** |
| **AOV** | Tổng doanh thu của các đơn hợp lệ | Tổng **đơn hàng** hợp lệ | Nghìn VND/đơn, tỷ số tổng | **Ratio** |

**Phân biệt:** CVR về mặt đại số cũng là **một tỷ số số người mua / số user**. Nó được xếp riêng là **binary proportion** vì ở grain user, mỗi người có một kết quả 0/1; do đó \(\widehat p=\overline Y\) và các phương pháp dành cho Bernoulli/binomial có thể phù hợp nếu thiết kế đáp ứng điều kiện. CTR và AOV có **số cơ hội hoặc số đơn thay đổi theo từng user**, đòi hỏi chú ý tới tương quan tử–mẫu số và số cơ hội không bằng nhau.

### 1.2. Assignment, exposure và đơn vị phân tích

Đừng mặc định:

\[
\text{Số lượt hiển thị}=\text{Số người dùng}.
\]

Một user có thể có 0, 2 hoặc 20 impression. Nếu randomization theo user, các impression trong một user có thể phụ thuộc vào cùng sở thích, thiết bị, phiên truy cập và điều kiện xử lý. Đếm **40 impression** như **40 người độc lập** sẽ thường đánh giá quá lạc quan về độ chính xác; hơn nữa treatment có thể tự làm thay đổi số impression mỗi user.

**Assignment** là biến phân nhóm gốc. **Exposure** (thực sự nhìn thấy tính năng) có thể phát sinh sau assignment; lọc chỉ người đã nhìn thấy tính năng có thể tạo **post-treatment selection**. Phân tích exposure-only cần estimand và giả định riêng, không thay ITT một cách tùy tiện.

## 2. Bộ dữ liệu ví dụ: 20 người dùng, nhiều cơ hội trên mỗi người

Trong bảng sau, **revenue_kvnd** có đơn vị **nghìn VND**. Mỗi user có đúng một hàng trong cửa sổ đã chốt:

| user_id | Arm | Impressions | Clicks | Orders | Revenue (nghìn VND) |
| --- | --- | ---: | ---: | ---: | ---: |
| A01 | A | 2 | 0 | 0 | 0 |
| A02 | A | 4 | 1 | 0 | 0 |
| A03 | A | 3 | 1 | 1 | 120 |
| A04 | A | 5 | 1 | 0 | 0 |
| A05 | A | 2 | 1 | 1 | 200 |
| A06 | A | 6 | 2 | 2 | 350 |
| A07 | A | 3 | 0 | 0 | 0 |
| A08 | A | 4 | 2 | 1 | 170 |
| A09 | A | 5 | 2 | 0 | 0 |
| A10 | A | 6 | 2 | 1 | 160 |
| B01 | B | 3 | 0 | 0 | 0 |
| B02 | B | 4 | 1 | 1 | 130 |
| B03 | B | 5 | 1 | 1 | 240 |
| B04 | B | 4 | 2 | 0 | 0 |
| B05 | B | 3 | 1 | 1 | 110 |
| B06 | B | 5 | 2 | 1 | 250 |
| B07 | B | 4 | 1 | 0 | 0 |
| B08 | B | 6 | 3 | 2 | 360 |
| B09 | B | 3 | 1 | 1 | 190 |
| B10 | B | 3 | 2 | 0 | 0 |

**Giả định đếm click:** mỗi impression hợp lệ trong ví dụ có tối đa một click được ghi nhận cho chỉ số CTR. Trong dữ liệu thật phải định nghĩa impression_id, deduplication, click hợp lệ và cửa sổ attribution; nếu có nhiều click cho một impression thì **clicks / impressions** có thể là **clicks per impression** chứ không còn là tỷ lệ impression có click theo định nghĩa này.

### 2.1. Các tổng cần đối soát

| Tổng theo arm | A | B |
| --- | ---: | ---: |
| Số user ngẫu nhiên hóa | **10** | **10** |
| Impressions | **40** | **40** |
| Clicks | **12** | **14** |
| Orders | **6** | **7** |
| User có ít nhất một đơn | **5** | **6** |
| Revenue (nghìn VND) | **1.000** | **1.280** |

Mỗi user có **orders ≥ 0**; nếu **orders=0** thì **revenue=0** trong ví dụ. Không phải mọi sản phẩm thật đều thỏa quy tắc này: có thể có refund, credit, khoản điều chỉnh kế toán hoặc doanh thu từ nguồn khác, cần xử lý theo hợp đồng metric trước.

**Tổng toàn mẫu:** 20 user, 80 impressions, 26 clicks, 13 orders, 11 user có đơn và **2.280 nghìn VND** doanh thu. Các tổng này chỉ dùng đối soát, **không gộp A+B để tính effect**.

### 2.2. Hai quy ước chênh lệch

Chúng ta định nghĩa:

\[
\widehat\Delta=\widehat\theta_B-\widehat\theta_A,
\]

\[
\text{Relative lift}=
\frac{\widehat\theta_B-\widehat\theta_A}
{\widehat\theta_A},
\quad\text{khi }\widehat\theta_A\ne0.
\]

- **Absolute difference** của rate thường báo bằng **điểm phần trăm (pp)**.
- **Relative lift** là tỷ lệ so với mức A; nhân 100 để báo **% tương đối**.
- **Absolute difference** của RPU/AOV phải giữ **nghìn VND**; nếu đổi sang VND, nhân 1.000.

**Không viết +5% cho CTR khi ý muốn nói +5 điểm phần trăm.** Nếu CTR từ 30% lên 35%, lift tương đối là \((35-30)/30\approx16{,}67\%\).

## 3. Mean metric: trung bình trên đơn vị ngẫu nhiên hóa

### 3.1. Công thức mean

Với \(Y_i\) là doanh thu (nghìn VND) của user i, trong arm \(g\):

\[
\boxed{
\widehat\mu_g=\frac1{n_g}\sum_{i:A_i=g}Y_i.
}
\]

Với A:

\[
\widehat\mu_A=\frac{1.000}{10}
=\boxed{100\ \text{nghìn VND/user}}.
\]

Với B:

\[
\widehat\mu_B=\frac{1.280}{10}
=\boxed{128\ \text{nghìn VND/user}}.
\]

Hiệu:

\[
\boxed{
\widehat\Delta_{\mathrm{RPU}}=128-100
=+28\ \text{nghìn VND/user}.
}
\]

Lift tương đối:

\[
\frac{128-100}{100}=0{,}28=\boxed{+28\%}.
\]

Đây là **chênh lệch mean quan sát**, chưa là bằng chứng chắc chắn B có tác động dương trong quần thể. Với chỉ **10 user/arm**, doanh thu lệch mạnh, nhiều số 0 và vài người mua giá trị cao, độ bất định lớn.

### 3.2. Orders per user cũng là mean

\[
\widehat{\mathrm{OPU}}_A=\frac6{10}=0{,}6
\quad\text{đơn/user},
\]

\[
\widehat{\mathrm{OPU}}_B=\frac7{10}=0{,}7
\quad\text{đơn/user}.
\]

Chênh lệch:

\[
\widehat\Delta_{\mathrm{OPU}}=0{,}1\ \text{đơn/user}.
\]

**OPU là mean của một biến đếm**, không phải conversion rate. Một user có **2 đơn** đóng góp 2 vào orders nhưng chỉ đóng góp **1 vào converted**.

### 3.3. Sai số chuẩn cho hai mean độc lập

Nếu các user độc lập phù hợp với thiết kế và mỗi arm có n user:

\[
\widehat{SE}(\widehat\Delta)
=\sqrt{\frac{s_A^2}{n_A}+\frac{s_B^2}{n_B}},
\]

trong đó:

\[
s_g^2=\frac1{n_g-1}
\sum_{i:A_i=g}(Y_i-\overline Y_g)^2.
\]

Với RPU từ bảng:

\[
s_A^2=14.600
\quad\text{(nghìn VND)}^2,
\]

\[
s_B^2\approx16.773{,}33
\quad\text{(nghìn VND)}^2.
\]

\[
\widehat{SE}(\widehat\Delta_{\mathrm{RPU}})
=\sqrt{\frac{14.600}{10}+\frac{16.773{,}33}{10}}
\approx\boxed{56{,}01\ \text{nghìn VND/user}}.
\]

Độ bất định **lớn hơn chênh lệch quan sát +28**, do doanh thu nhiều số 0 và cỡ mẫu nhỏ. Nếu tính khoảng chuẩn cắm số máy móc:

\[
28\pm1{,}96(56{,}01)
\approx[-81{,}8;\ 137{,}8]
\quad\text{nghìn VND/user}.
\]

**Đây là phép xấp xỉ số học để minh họa, không phải khoảng được khuyến nghị cho n=10 dữ liệu lệch mạnh.** Với mean metric nhỏ và lệch, cần xem **Welch t interval** với bậc tự do phù hợp, phương pháp dựa trên randomization hoặc **cluster bootstrap** theo user, cùng giới hạn về độ bao phủ. Không chọn phương pháp chỉ dựa vào CI nào hẹp nhất.

### 3.4. Vì sao giữ cả những người không mua?

Nếu chỉ tính **doanh thu trung bình trên buyer**, ta đã thay mẫu số từ **người được ngẫu nhiên hóa** sang **người mua sau treatment**. Người mua là một tập được quyết định phần nào bởi treatment; so sánh buyer-only không còn là ITT RPU.

Trong ví dụ:

- A: **1.000/5 = 200 nghìn VND/buyer** (doanh thu tổng mỗi người mua).
- B: **1.280/6 ≈ 213,33 nghìn VND/buyer**.

Đây là **revenue per buyer**, không phải AOV, cũng không phải RPU. Không được thay thế hoặc trộn ba mẫu số này trong cùng kết luận.

## 4. Binary rate: tỷ lệ chuyển đổi của người dùng

### 4.1. Tỷ lệ là mean của indicator 0/1

Đặt:

\[
Z_i=\mathbb{1}(\mathrm{orders}_i>0).
\]

Với mỗi user, \(Z_i=1\) nếu có ít nhất một đơn, ngược lại 0. Tỷ lệ chuyển đổi theo user:

\[
\boxed{
\widehat p_g=\frac{\sum_{i:A_i=g} Z_i}{n_g}
=\overline Z_g.
}
\]

Từ bảng:

\[
\widehat p_A=5/10=50\%,
\qquad
\widehat p_B=6/10=60\%.
\]

Chênh lệch tuyệt đối:

\[
\boxed{
\widehat p_B-\widehat p_A
=60\%-50\%=+10\ \text{pp}.
}
\]

Relative lift:

\[
\frac{0{,}60-0{,}50}{0{,}50}=+20\%.
\]

**10 pp** và **20% relative lift** đều đúng về toán, nhưng trả lời những câu hỏi khác nhau.

### 4.2. Sai số chuẩn Bernoulli và giới hạn của xấp xỉ

Với hai tỷ lệ từ các user độc lập:

\[
\widehat{SE}_{\mathrm{Wald}}
=\sqrt{
\frac{\widehat p_A(1-\widehat p_A)}{n_A}
+
\frac{\widehat p_B(1-\widehat p_B)}{n_B}
}.
\]

Trong ví dụ:

\[
\sqrt{\frac{0{,}5(0{,}5)}{10}
+\frac{0{,}6(0{,}4)}{10}}
=\sqrt{0{,}049}
\approx\boxed{0{,}2214=22{,}14\ \text{pp}}.
\]

Khoảng chuẩn Wald minh họa:

\[
0{,}10\pm1{,}96(0{,}2214)
\approx[-0{,}334;\ 0{,}534].
\]

Nghĩa là khoảng gần **−33,4 đến +53,4 pp**, **rộng hơn nhiều** mức +10 pp quan sát. Nhưng với n=10, Wald interval cho tỷ lệ/hiệu tỷ lệ có thể có **coverage kém** hoặc thậm chí vượt miền hợp lệ ở các tình huống khác.

**Thực hành tốt:** tùy thiết kế và mục tiêu, cân nhắc **Wilson/Newcombe CI cho hiệu hai tỷ lệ**, phép kiểm định randomization đúng scheme, hoặc **Fisher exact test** cho bảng 2×2 khi phù hợp. Fisher exact test có giả định conditioning của phép kiểm định; p-value không thay cho effect size và CI. Không tự kết luận B thắng vì 6 user mua so với 5.

### 4.3. CVR theo user khác CVR theo phiên

Nếu một người có 5 phiên và đặt hàng một lần, thì:

- **User CVR**: người này đóng góp **1/1 user** trong một mẫu số user.
- **Session CVR**: có thể đóng góp **1/5 sessions**, nếu quy tắc attribution một phiên-mua được định nghĩa.

Đây là **hai metric khác nhau**. Nếu randomization theo user, tính CVR theo phiên còn phải xử lý **phụ thuộc giữa các phiên cùng user**, và số phiên có thể bị treatment ảnh hưởng. Không gộp hai câu hỏi vì tên cùng là “conversion rate”.

### 4.4. Khi tỷ lệ rất nhỏ hoặc n không cân bằng

Nếu chỉ có 0–2 sự kiện trên mỗi arm, xấp xỉ chuẩn thường kém. Cần xem:

- **Confidence interval** tương thích với dữ liệu nhị phân hiếm.
- Kiểm định chính xác hoặc permutation/randomization theo thiết kế khi thích hợp.
- Khả năng **zero events**, power thấp và MDE quá lớn.
- Số đối tượng độc lập, không chỉ số impression/event.

Một p-value không có ý nghĩa ở mẫu nhỏ **không chứng minh hai tỷ lệ tương đương**. Muốn kết luận tương đương hoặc không kém hơn phải định nghĩa **biên** và thiết kế tương ứng.

## 5. Ratio metric: tỷ số tổng tử số và mẫu số

### 5.1. Công thức tổng quát

Giả sử mỗi user i có:

- \(X_i\): tử số (clicks hoặc revenue).
- \(D_i\): mẫu số/cơ hội (impressions hoặc orders).

Ratio metric theo arm:

\[
\boxed{
\widehat R_g=
\frac{\sum_{i:A_i=g}X_i}
{\sum_{i:A_i=g}D_i}
=\frac{\overline X_g}{\overline D_g},
}
\]

với điều kiện tổng mẫu số **lớn hơn 0**.

Các user có \(D_i=0\) vẫn có thể là một phần của **quần thể người dùng được phân nhóm**, và vẫn cần được giữ ở cấp user cho việc bootstrap/linearization nếu thuộc metric theo thiết kế; không tùy tiện loại họ chỉ để tỷ số từng user có nghĩa.

### 5.2. CTR theo impression

CTR:

\[
\widehat{\mathrm{CTR}}_g
=\frac{\sum_i\mathrm{clicks}_i}
{\sum_i\mathrm{impressions}_i}.
\]

Từ dữ liệu:

\[
\widehat{\mathrm{CTR}}_A
=12/40=\boxed{30\%},
\]

\[
\widehat{\mathrm{CTR}}_B
=14/40=\boxed{35\%}.
\]

Chênh lệch:

\[
\boxed{
\widehat\Delta_{\mathrm{CTR}}
=35\%-30\%=+5\ \text{pp}.
}
\]

Relative lift:

\[
\frac{0{,}35-0{,}30}{0{,}30}
\approx\boxed{+16{,}67\%}.
\]

CTR **không phải trung bình tỷ lệ click của từng user**. Trọng số ngầm của CTR ratio-of-totals là **số impression trên user**: user có 6 impression đóng góp nhiều hơn user có 2 impression.

### 5.3. Average of per-user CTR khác ratio CTR

Nếu tính mỗi user:

\[
c_i=\frac{\mathrm{clicks}_i}{\mathrm{impressions}_i}
\]

(với user có impression dương), rồi lấy trung bình không trọng số:

\[
\overline c=\frac1n\sum_i c_i,
\]

thì mỗi user đóng góp **bằng nhau**.

Trong bộ dữ liệu:

- A: **average per-user CTR = 28,50%**, trong khi **ratio CTR = 30,00%**.
- B: **average per-user CTR ≈ 34,33%**, trong khi **ratio CTR = 35,00%**.

**Hai phép tính đều có thể hợp lệ cho hai estimand khác nhau**, nhưng không được gọi chung là “CTR” mà không nêu weighting. Nếu mục tiêu là “một impression ngẫu nhiên có click với xác suất bao nhiêu?”, ratio-of-totals là cách tính tự nhiên. Nếu mục tiêu là “trải nghiệm trung bình của một người dùng”, average user CTR có thể được định nghĩa riêng, cùng quy tắc cho user không có impression.

**Đặc biệt:** Nếu treatment thay đổi số impression mỗi user, ratio CTR **đổi trọng số** của các user theo treatment. CTR tăng có thể đến từ thay đổi hành vi click **hoặc** cơ cấu impression; cần xem thêm **impressions per user, clickers, retention** và các guardrails.

### 5.4. AOV là ratio của revenue và orders

\[
\boxed{
\widehat{\mathrm{AOV}}_g
=\frac{\mathrm{total\ revenue}_g}
{\mathrm{total\ orders}_g}.
}
\]

A:

\[
\widehat{\mathrm{AOV}}_A
=1.000/6
\approx\boxed{166{,}67\ \text{nghìn VND/đơn}}.
\]

B:

\[
\widehat{\mathrm{AOV}}_B
=1.280/7
\approx\boxed{182{,}86\ \text{nghìn VND/đơn}}.
\]

Hiệu:

\[
\widehat\Delta_{\mathrm{AOV}}
=182{,}8571-166{,}6667
\approx\boxed{+16{,}19\ \text{nghìn VND/đơn}}.
\]

Relative lift:

\[
\frac{182{,}8571-166{,}6667}{166{,}6667}
\approx\boxed{+9{,}71\%}.
\]

**AOV khác doanh thu trên buyer:** một user mua **2 đơn** có trọng số **2** trong AOV nhưng trọng số **1** trong revenue/buyer.

### 5.5. Ratio of sums khác mean of individual AOVs

Ở A, năm buyer có doanh thu/đơn của họ lần lượt:

\[
120,\ 200,\ 350/2=175,\ 170,\ 160.
\]

**Trung bình AOV theo buyer**:

\[
(120+200+175+170+160)/5
=\boxed{165\ \text{nghìn VND/đơn theo buyer}}.
\]

Nhưng **AOV ratio-of-sums** là:

\[
1.000/6\approx166{,}67.
\]

Ở B, trung bình các AOV theo buyer là:

\[
(130+240+110+250+360/2+190)/6
\approx\boxed{183{,}33},
\]

trong khi AOV ratio-of-sums là **182,86**. Người mua 2 đơn có trọng số gấp đôi người mua 1 đơn khi metric là **revenue/order toàn bộ**.

**Không tính AOV bằng cách chia revenue từng user cho orders rồi thay chia 0 bằng 0 trước khi mean.** Phép đó tạo ra một metric khác, không phải AOV ratio-of-totals.

## 6. Cùng một thay đổi có thể ảnh hưởng nhiều thành phần metric

Với cùng cửa sổ và hợp đồng doanh thu/đơn nhất quán:

\[
\boxed{
\frac{\mathrm{revenue}}{\mathrm{users}}
=
\frac{\mathrm{orders}}{\mathrm{users}}
\times
\frac{\mathrm{revenue}}{\mathrm{orders}}.
}
\]

Tức:

\[
\boxed{\mathrm{RPU}=\mathrm{OPU}\times\mathrm{AOV}}.
\]

Kiểm tra:

\[
\mathrm{RPU}_A=0{,}6\times166{,}6667=100.
\]

\[
\mathrm{RPU}_B=0{,}7\times182{,}8571=128.
\]

RPU B cao hơn A **28 nghìn VND/user** vì tổ hợp **orders/user** và **revenue/order** trong dữ liệu B khác A.

### 6.1. Phân rã thay đổi chỉ là đại số, không là phân rã nhân quả

Với \(\Delta\mathrm{OPU}=0{,}1\) và \(\Delta\mathrm{AOV}\approx16{,}1905\):

\[
\begin{aligned}
\Delta\mathrm{RPU}
&=
(\mathrm{OPU}_B-\mathrm{OPU}_A)\mathrm{AOV}_A\\
&\quad+
\mathrm{OPU}_B(\mathrm{AOV}_B-\mathrm{AOV}_A)\\
&\approx
0{,}1(166{,}6667)
+0{,}7(16{,}1905)\\
&=16{,}6667+11{,}3333\\
&=\boxed{28}.
\end{aligned}
\]

Đây là **một cách phân rã đại số có phụ thuộc thứ tự tham chiếu**, không chứng minh tăng doanh thu “do tăng số đơn” bao nhiêu và “do tăng giá trị đơn” bao nhiêu theo nghĩa **causal mediation**.

Một thay đổi về **người được chuyển đổi**, số đơn mỗi buyer hoặc nhóm mặt hàng có thể làm AOV biến động mà không có tác động lên giá trị đơn tiềm năng của **cùng tập khách hàng**.

### 6.2. Mẫu số sau treatment và selection

AOV chỉ được định nghĩa khi có đơn; treatment có thể **làm thay đổi người nào mua và số đơn**. Vì thế:

- So sánh AOV hai nhóm mô tả/ước lượng **ratio-of-totals của hệ thống dưới mỗi treatment**, nếu định nghĩa nhất quán.
- Nhưng hiệu AOV **không mặc nhiên** là tác động lên “giá trị đơn trung bình của cùng những đơn hàng/cùng người mua” vì các đơn tồn tại dưới treatment có thể **khác nhau về thành phần**.
- Không kết luận hiệu AOV cao hơn nghĩa là treatment **khiến từng người mua chi thêm**.
- Nếu mục tiêu kinh doanh là **tổng doanh thu trên user được phân bổ**, RPU thường bám sát ITT và bài toán nguồn lực hơn một metric điều kiện trên người đã mua.

**Không lựa chọn metric chính hậu nghiệm** theo metric nào có p-value thấp. Chọn từ quyết định kinh doanh, thiết kế và các rủi ro trước khi xem kết quả.

## 7. Vì sao ratio metric cần công thức sai số chuẩn khác?

### 7.1. Phép làm sai thường gặp

Giả sử CTR B có 14 click trên 40 impression. Nếu coi 40 impression là **40 lần thử Bernoulli độc lập** rồi dùng \(p(1-p)/40\) cho SE, ta đã bỏ qua **nhiều impression có cùng user_id** và sự thay đổi số impression do treatment.

Với AOV, nếu coi 6 đơn A và 7 đơn B như **13 quan sát ngẫu nhiên hóa độc lập**, cũng sai khi một user có thể mua hai đơn và số đơn phụ thuộc treatment.

**Đơn vị ngẫu nhiên hóa là user, không phải impression hoặc order.** Công thức suy luận phải phản ánh biến thiên giữa những đơn vị độc lập này, đồng thời xem denominator như một biến ngẫu nhiên.

### 7.2. Delta method cho ratio-of-sums

Trong một arm, viết:

\[
R=\frac{\mu_X}{\mu_D},
\quad
\widehat R=\frac{\overline X}{\overline D},
\]

với \(\mu_D>0\), trong đó \(X_i,D_i\) được tổng hợp **theo user**.

Đạo hàm của \(f(u,v)=u/v\):

\[
\nabla f(\mu_X,\mu_D)
=
\begin{bmatrix}
1/\mu_D\\
-\mu_X/\mu_D^2
\end{bmatrix}.
\]

Theo xấp xỉ Taylor bậc một (**delta method**):

\[
\boxed{
\operatorname{Var}(\widehat R)
\approx
\frac1{n\mu_D^2}
\operatorname{Var}(X_i-RD_i).
}
\]

Ước lượng plug-in:

\[
\boxed{
\widehat{SE}(\widehat R)
=
\sqrt{
\frac{s^2_{X-\widehat RD}}
{n\,\overline D^2}
}.
}
\]

Trong đó:

\[
s^2_{X-\widehat RD}
=\frac1{n-1}\sum_i
\left[(X_i-\widehat RD_i)-\overline{(X-\widehat RD)}\right]^2.
\]

Vì \(\widehat R=\sum X_i/\sum D_i\), tổng của \(X_i-\widehat RD_i\) **bằng 0** về mặt đại số trong cùng arm; công thức giữ dạng phương sai mẫu để minh bạch.

### 7.3. Linearization ở cấp user

Đặt:

\[
\boxed{
L_i=\frac{X_i-\widehat R D_i}{\overline D}.
}
\]

Khi đó:

\[
\widehat{SE}(\widehat R)
=\sqrt{\frac{s_L^2}{n}}.
\]

Đây là **linearized contribution** dùng để xấp xỉ độ biến thiên của ratio estimator, **không phải metric ratio riêng của user**. Nó có thể âm dù clicks, impressions, revenue và orders đều không âm.

Nếu các arm được ngẫu nhiên hóa độc lập theo user, chênh lệch hai ratio có xấp xỉ:

\[
\boxed{
\widehat{SE}(\widehat R_B-\widehat R_A)
=\sqrt{
\widehat{SE}(\widehat R_B)^2
+
\widehat{SE}(\widehat R_A)^2
}.
}
\]

**Giả định:** số user đủ lớn để xấp xỉ tốt, denominator mean khác 0 và không quá gần 0, phương sai hữu hạn, độc lập/thiết kế phù hợp, không bỏ qua phụ thuộc giữa các user hoặc cụm cao hơn. Với nhóm ít user hoặc denominator hiếm, delta method có thể rất yếu.

### 7.4. Tính minh họa cho CTR

Theo user, numerator là **clicks_i**, denominator là **impressions_i**. Ta đã có:

\[
\widehat R_A=0{,}30,\quad
\widehat R_B=0{,}35.
\]

Mỗi arm có \(n=10\) và:

\[
\overline D_A=\overline D_B=40/10=4\ \text{impressions/user}.
\]

Tính phương sai của \(X_i-\widehat R D_i\) từ 10 user/arm:

\[
s^2_{X-0{,}30D,A}
\approx0{,}28889,
\]

\[
s^2_{X-0{,}35D,B}
\approx0{,}45833.
\]

Do đó:

\[
\widehat{SE}(\widehat{\mathrm{CTR}}_A)
\approx\sqrt{\frac{0{,}28889}{10\times4^2}}
\approx0{,}04249,
\]

\[
\widehat{SE}(\widehat{\mathrm{CTR}}_B)
\approx\sqrt{\frac{0{,}45833}{10\times4^2}}
\approx0{,}05352.
\]

Sai số chuẩn chênh lệch:

\[
\boxed{
\widehat{SE}(\Delta_{\mathrm{CTR}})
\approx\sqrt{0{,}04249^2+0{,}05352^2}
\approx0{,}06834
=6{,}83\ \text{pp}.
}
\]

Khoảng chuẩn plug-in 95% **chỉ để minh họa**:

\[
0{,}05\pm1{,}96(0{,}06834)
\approx[-0{,}0839;\ 0{,}1839],
\]

tương ứng gần **−8,4 đến +18,4 pp**. **Không coi đây là khoảng có độ bao phủ bảo đảm với n=10**, và không dùng một dấu hiệu +5 pp để tự triển khai B.

### 7.5. Tính minh họa cho AOV

Đối với AOV, \(X_i=\mathrm{revenue}_i\), \(D_i=\mathrm{orders}_i\).

Ta có:

\[
\overline D_A=6/10=0{,}6,
\quad
\overline D_B=7/10=0{,}7.
\]

Vì denominator mean nhỏ hơn 1, ratio-of-sums dễ **không ổn định** khi một vài user tạo phần lớn đơn. Tính trực tiếp từ bảng bằng linearization cho:

\[
\widehat{SE}(\widehat{\mathrm{AOV}}_A)
\approx10{,}57\ \text{nghìn VND/đơn},
\]

\[
\widehat{SE}(\widehat{\mathrm{AOV}}_B)
\approx19{,}02\ \text{nghìn VND/đơn}.
\]

Sai số chuẩn chênh lệch:

\[
\boxed{
\widehat{SE}(\Delta_{\mathrm{AOV}})
\approx21{,}76\ \text{nghìn VND/đơn}.
}
\]

Khoảng plug-in kiểu chuẩn:

\[
16{,}19\pm1{,}96(21{,}76)
\approx[-26{,}47;\ 58{,}85]
\quad\text{nghìn VND/đơn}.
\]

**Cảnh báo:** chỉ có **6 và 7 đơn**. Xấp xỉ delta cho AOV có thể không đáng tin, đặc biệt nếu bootstrap thường gặp arm có **0 đơn**. Phải kiểm tra **tỷ lệ replicate denominator=0**, phân phối bootstrap và các quan sát chi phối số đơn/doanh thu.

## 8. Bootstrap đúng cấp: resample user, không resample đơn hàng

### 8.1. Ý tưởng cluster bootstrap theo đơn vị ngẫu nhiên hóa

Với A/B randomization theo user và giả sử user độc lập:

1. Trong arm A, lấy lại **10 user có hoàn lại** từ **10 user A**, giữ toàn bộ metrics của từng user trên cùng dòng.
2. Trong arm B, làm tương tự riêng trong B.
3. Tính lại **toàn bộ scorecard** của bootstrap sample: RPU, CVR, CTR và AOV.
4. Ghi **chênh lệch B − A** từng replicate.
5. Lấy phân vị bootstrap của chênh lệch hoặc CI theo phương pháp bootstrap được biện minh.

**Không** lấy ngẫu nhiên 40 impression từng arm như các đơn vị độc lập, vì như vậy phá cấu trúc user. **Không** lấy mỗi đơn hàng riêng lẻ nếu randomization theo user, và đừng chọn các arm bootstrap có cùng user_id từ hai nhóm.

### 8.2. Denominator bằng 0 trong bootstrap

Nếu replicate AOV có:

\[
\sum_i\mathrm{orders}_i=0,
\]

thì AOV **không xác định**. Không được tự thay thành **0 nghìn VND/đơn**: nó không phải một giá trị AOV hợp lệ.

Trong code, cần:

- Trả về **NaN** cho replicate có denominator=0.
- **Báo tỷ lệ replicate không hợp lệ**, không âm thầm bỏ.
- Nếu tỷ lệ không hợp lệ cao hoặc phân phối rất lệch, công bố rằng bootstrap AOV không ổn định; xem thiết kế tăng mẫu, estimand khác như RPU, hoặc phương pháp chuyên biệt cho ratio.

### 8.3. Percentile bootstrap không phải giải pháp thần kỳ

Khoảng percentile bootstrap \([Q_{2,5\%},Q_{97,5\%}]\) có thể hữu ích với dữ liệu đủ lớn, nhưng:

- Ở **n=10**, phân phối bootstrap rời rạc và cỡ mẫu hiệu dụng nhỏ.
- Một user có giá trị doanh thu cao có thể xuất hiện nhiều lần hoặc biến mất trong replicate.
- Ratio với denominator hiếm có thể cực kỳ bất ổn.
- Bootstrap cá thể user giả định user **độc lập**; nếu randomization theo **cửa hàng/nhóm**, phải resample **đúng đơn vị ngẫu nhiên hóa** hoặc dùng phương pháp cluster phù hợp.

Nên dùng bootstrap để **kiểm tra độ nhạy** song song với delta method, không chọn khoảng nào đẹp hơn để tuyên bố thắng thử nghiệm.

### 8.4. Permutation/randomization test trả lời một loại null cụ thể

Khi biết cơ chế phân bổ ngẫu nhiên, có thể hoán đổi **assignment nhãn user** theo đúng phương án randomization (cố định 10 A/10 B, nếu đó là thiết kế), tính lại statistic mỗi lần để đánh giá một **sharp null** phù hợp, ví dụ **treatment không làm thay đổi bất kỳ potential outcome nào của mỗi user**.

**Không mặc định** một phép permutation của tỷ số cho kiểm định đúng mọi dạng **weak null chỉ nói hai ratio quần thể bằng nhau**, vì ratio không tuyến tính, denominator có thể bị treatment ảnh hưởng và variance hai nhóm có thể khác. Xác định null, statistic và cơ chế randomization rõ, đặc biệt khi có tầng/cụm và đối tượng không tuân thủ.

## 9. Thực hành Python: bảng theo user và scorecard

Đoạn mã hoàn toàn **tự tạo 20 dòng giả định** trong bài; không đọc file bên ngoài. Cần **NumPy, pandas, SciPy** cho các phần chính. Nếu làm CI Newcombe, cần thêm **statsmodels** tương ứng phiên bản đang sử dụng.

### 9.1. Tạo đúng dữ liệu theo arm

~~~python
import numpy as np
import pandas as pd
from scipy import stats

df = pd.DataFrame({
    "user_id": [f"A{i:02d}" for i in range(1, 11)]
             + [f"B{i:02d}" for i in range(1, 11)],
    "arm": ["A"] * 10 + ["B"] * 10,
    "impressions": [
        2, 4, 3, 5, 2, 6, 3, 4, 5, 6,
        3, 4, 5, 4, 3, 5, 4, 6, 3, 3,
    ],
    "clicks": [
        0, 1, 1, 1, 1, 2, 0, 2, 2, 2,
        0, 1, 1, 2, 1, 2, 1, 3, 1, 2,
    ],
    "orders": [
        0, 0, 1, 0, 1, 2, 0, 1, 0, 1,
        0, 1, 1, 0, 1, 1, 0, 2, 1, 0,
    ],
    "revenue_kvnd": [
        0, 0, 120, 0, 200, 350, 0, 170, 0, 160,
        0, 130, 240, 0, 110, 250, 0, 360, 190, 0,
    ],
})
df["converted"] = (df["orders"] > 0).astype(int)

assert len(df) == 20
assert df.columns.is_unique
assert df["user_id"].is_unique
assert df["user_id"].notna().all()
assert df.notna().all().all()
assert set(df["arm"]) == {"A", "B"}
assert (df[["impressions", "clicks", "orders",
            "revenue_kvnd"]] >= 0).all().all()
assert (df["clicks"] <= df["impressions"]).all()
assert df["converted"].isin([0, 1]).all()
assert (
    (df["orders"] > 0) | (df["revenue_kvnd"] == 0)
).all()
assert df.groupby("arm")["user_id"].nunique().to_dict() == {
    "A": 10, "B": 10
}
print(df.to_string(index=False))
~~~

**Nếu dùng dữ liệu thật:** cần nối log assignment **một lần/user**, áp dụng cùng cửa sổ 7 ngày, tổng hợp các impression/click/order hợp lệ về một hàng trên user, rồi mới tính thống kê. JOIN hai bảng **events × orders** trực tiếp theo user mà không tổng hợp trước có thể **nhân lượt hiển thị lẫn đơn hàng**.

### 9.2. Scorecard đúng tử số, mẫu số và đơn vị

~~~python
summary = (
    df.groupby("arm")
      .agg(
          users=("user_id", "nunique"),
          impressions=("impressions", "sum"),
          clicks=("clicks", "sum"),
          orders=("orders", "sum"),
          buyers=("converted", "sum"),
          revenue_kvnd=("revenue_kvnd", "sum"),
      )
)

summary["rpu_kvnd"] = (
    summary["revenue_kvnd"] / summary["users"]
)
summary["opu"] = summary["orders"] / summary["users"]
summary["cvr"] = summary["buyers"] / summary["users"]
summary["ctr"] = (
    summary["clicks"] / summary["impressions"]
)
summary["aov_kvnd"] = (
    summary["revenue_kvnd"] / summary["orders"]
)

print(summary)

assert summary.loc["A", "impressions"] == 40
assert summary.loc["B", "impressions"] == 40
assert summary.loc["A", "clicks"] == 12
assert summary.loc["B", "clicks"] == 14
assert summary.loc["A", "orders"] == 6
assert summary.loc["B", "orders"] == 7
assert summary.loc["A", "buyers"] == 5
assert summary.loc["B", "buyers"] == 6
assert summary.loc["A", "revenue_kvnd"] == 1000
assert summary.loc["B", "revenue_kvnd"] == 1280

assert np.isclose(summary.loc["A", "rpu_kvnd"], 100)
assert np.isclose(summary.loc["B", "rpu_kvnd"], 128)
assert np.isclose(summary.loc["A", "cvr"], 0.5)
assert np.isclose(summary.loc["B", "cvr"], 0.6)
assert np.isclose(summary.loc["A", "ctr"], 0.3)
assert np.isclose(summary.loc["B", "ctr"], 0.35)
assert np.isclose(summary.loc["A", "aov_kvnd"], 1000 / 6)
assert np.isclose(summary.loc["B", "aov_kvnd"], 1280 / 7)
~~~

### 9.3. Bảng chênh lệch và relative lift

~~~python
metrics = ["rpu_kvnd", "opu", "cvr", "ctr", "aov_kvnd"]
result_rows = []

for metric in metrics:
    value_a = float(summary.loc["A", metric])
    value_b = float(summary.loc["B", metric])
    absolute_diff = value_b - value_a
    relative = (
        absolute_diff / value_a
        if value_a != 0 else np.nan
    )
    result_rows.append({
        "metric": metric,
        "A": value_a,
        "B": value_b,
        "B_minus_A": absolute_diff,
        "relative_lift": relative,
    })

scorecard = pd.DataFrame(result_rows).set_index("metric")
print(scorecard.round(5).to_string())

assert np.isclose(scorecard.loc["rpu_kvnd", "B_minus_A"], 28)
assert np.isclose(scorecard.loc["opu", "B_minus_A"], 0.1)
assert np.isclose(scorecard.loc["cvr", "B_minus_A"], 0.1)
assert np.isclose(scorecard.loc["ctr", "B_minus_A"], 0.05)
assert np.isclose(
    scorecard.loc["aov_kvnd", "B_minus_A"],
    1280 / 7 - 1000 / 6
)
~~~

**Không biến cột relative_lift thành “xác suất B tốt hơn”**. Đây chỉ là tỷ lệ tương đối của **ước lượng điểm B so với A**. Một lift lớn ở metric có mẫu số nhỏ có thể có khoảng bất định rộng.

### 9.4. So ratio-of-totals với average-of-user-ratios

~~~python
df["per_user_ctr"] = np.where(
    df["impressions"] > 0,
    df["clicks"] / df["impressions"].replace(0, np.nan),
    np.nan
)
df["per_buyer_aov"] = (
    df["revenue_kvnd"] / df["orders"].replace(0, np.nan)
)

comparison = pd.DataFrame({
    "ratio_ctr": summary["ctr"],
    "mean_user_ctr": df.groupby("arm")["per_user_ctr"].mean(),
    "ratio_aov": summary["aov_kvnd"],
    "mean_buyer_aov": df.groupby("arm")["per_buyer_aov"].mean(),
})
print(comparison)

assert np.isclose(comparison.loc["A", "mean_user_ctr"], 0.285)
assert np.isclose(
    comparison.loc["B", "mean_user_ctr"], 0.3433333333333333
)
assert np.isclose(comparison.loc["A", "mean_buyer_aov"], 165)
assert np.isclose(
    comparison.loc["B", "mean_buyer_aov"], 183.33333333333334
)
~~~

Nếu user có impressions=0, **per-user CTR** chưa xác định; pandas ở đây bỏ NaN khi tính mean. Đó là một **chính sách mẫu số riêng** phải được định nghĩa, không mặc định đồng nghĩa CTR ratio-of-totals. Ratio CTR vẫn tính được khi tổng impressions > 0.

## 10. Thực hành Python: uncertainty cho từng loại metric

### 10.1. Mean RPU: sai số chuẩn theo user và Welch t-test

~~~python
a = df.loc[df["arm"].eq("A")].copy()
b = df.loc[df["arm"].eq("B")].copy()

rpu_diff = (
    b["revenue_kvnd"].mean()
    - a["revenue_kvnd"].mean()
)
rpu_se = np.sqrt(
    a["revenue_kvnd"].var(ddof=1) / len(a)
    + b["revenue_kvnd"].var(ddof=1) / len(b)
)

welch = stats.ttest_ind(
    b["revenue_kvnd"].to_numpy(),
    a["revenue_kvnd"].to_numpy(),
    equal_var=False,
    alternative="two-sided",
)

print(f"RPU B-A = {rpu_diff:.4f} nghìn VND/user")
print(f"RPU SE = {rpu_se:.4f} nghìn VND/user")
print("Welch t statistic:", welch.statistic)
print("Welch p-value:", welch.pvalue)

assert np.isclose(rpu_diff, 28)
assert np.isclose(a["revenue_kvnd"].var(ddof=1), 14600)
assert np.isclose(
    b["revenue_kvnd"].var(ddof=1), 16773.333333333332
)
assert np.isclose(rpu_se, 56.01190349678658)
~~~

**Với 10 user/arm và nhiều số 0**, kết quả t-test là một tính toán tham khảo theo mô hình, không phải “đảm bảo đủ power”. Nếu thiết kế phân nhóm có nhiều tầng, cụm hoặc yếu tố phi độc lập, cần dùng suy luận phù hợp với **đơn vị ngẫu nhiên hóa**; không chỉ chạy một lệnh t-test trên các dòng event.

### 10.2. Binary CVR: Wald SE và CI Newcombe tùy chọn

~~~python
p_a = float(a["converted"].mean())
p_b = float(b["converted"].mean())
na, nb = len(a), len(b)

cvr_diff = p_b - p_a
cvr_se_wald = np.sqrt(
    p_a * (1 - p_a) / na
    + p_b * (1 - p_b) / nb
)
cvr_wald_illustrative = (
    cvr_diff + np.array([-1, 1]) * 1.96 * cvr_se_wald
)

# Fisher exact trên bảng buyers/nonbuyers:
table_2x2 = [
    [int(b["converted"].sum()), int(nb - b["converted"].sum())],
    [int(a["converted"].sum()), int(na - a["converted"].sum())],
]
fisher_result = stats.fisher_exact(table_2x2, alternative="two-sided")

print(f"CVR B-A = {cvr_diff:.2%}")
print(f"Wald SE (illustrative) = {cvr_se_wald:.4f}")
print("Wald normal interval, illustration only:", cvr_wald_illustrative)
print("Fisher exact two-sided p-value:", fisher_result.pvalue)

assert np.isclose(cvr_diff, 0.10)
assert np.isclose(cvr_se_wald, np.sqrt(0.049))

# Tùy chọn, nếu có statsmodels phiên bản hỗ trợ:
try:
    from statsmodels.stats.proportion import confint_proportions_2indep
    newcombe = confint_proportions_2indep(
        count1=6, nobs1=10,
        count2=5, nobs2=10,
        compare="diff", method="newcomb", alpha=0.05
    )
    print("Newcombe 95% interval for B-A:", newcombe)
except ImportError:
    print("Không có statsmodels: bỏ qua Newcombe CI tùy chọn.")
~~~

**Ý nghĩa:** Fisher p-value kiểm tra một null của bảng 2×2 dưới các điều kiện của phép kiểm định; Newcombe CI cho **chênh lệch hai tỷ lệ** là một thủ tục khoảng khác. Không diễn giải mọi phép kiểm định như cùng một phép tính t/z, và không chọn p-value nhỏ nhất để báo cáo.

### 10.3. Delta method/linearization cho ratio metric

~~~python
def ratio_and_delta_se(frame, numerator, denominator):
    """Ratio of sums + user-level delta SE trong một arm.

    Mỗi dòng là một user độc lập theo giả định thiết kế.
    """
    x = frame[numerator].to_numpy(dtype=float)
    d = frame[denominator].to_numpy(dtype=float)
    n = len(frame)

    if n < 2:
        raise ValueError("Cần ít nhất 2 user để ước lượng sample variance")
    if np.any(d < 0):
        raise ValueError("Denominator user-level không âm trong ví dụ")

    total_d = d.sum()
    if total_d <= 0:
        return np.nan, np.nan

    ratio = x.sum() / total_d
    d_bar = d.mean()
    linearized = (x - ratio * d) / d_bar
    se = np.sqrt(linearized.var(ddof=1) / n)
    return ratio, se

for num, den, label in [
    ("clicks", "impressions", "CTR"),
    ("revenue_kvnd", "orders", "AOV"),
]:
    ra, sea = ratio_and_delta_se(a, num, den)
    rb, seb = ratio_and_delta_se(b, num, den)
    diff = rb - ra
    sediff = np.sqrt(sea**2 + seb**2)
    ci_illustrative = (
        diff + np.array([-1.0, 1.0]) * 1.96 * sediff
    )
    print(label, {
        "A": ra, "B": rb, "diff_B_minus_A": diff,
        "SE_delta": sediff,
        "normal_CI_illustrative": ci_illustrative,
    })

ctr_a, ctr_se_a = ratio_and_delta_se(
    a, "clicks", "impressions"
)
ctr_b, ctr_se_b = ratio_and_delta_se(
    b, "clicks", "impressions"
)
aov_a, aov_se_a = ratio_and_delta_se(
    a, "revenue_kvnd", "orders"
)
aov_b, aov_se_b = ratio_and_delta_se(
    b, "revenue_kvnd", "orders"
)

assert np.isclose(ctr_a, 0.30)
assert np.isclose(ctr_b, 0.35)
assert np.isclose(ctr_se_a, 0.04249182927993988)
assert np.isclose(ctr_se_b, 0.05352180241110471)
assert np.isclose(
    np.hypot(ctr_se_a, ctr_se_b), 0.06833841444523636
)
assert np.isclose(aov_a, 1000 / 6)
assert np.isclose(aov_b, 1280 / 7)
assert np.isclose(
    np.hypot(aov_se_a, aov_se_b), 21.764265052292295
)
~~~

**Cảnh báo:** CI chuẩn cắm số chỉ là **xấp xỉ giới hạn trung tâm**. Với tỷ số doanh thu/đơn có mẫu số nhỏ và phân phối lệch, khoảng đối xứng có thể rất tệ. Nếu có user thuộc cùng một household hoặc randomization ở cấp cửa hàng, còn cần xử lý **phụ thuộc cấp cao hơn user**.

### 10.4. Bootstrap theo user, tách riêng từng arm

~~~python
def arm_metrics(frame):
    """Tính scorecard cho mẫu user trong một arm."""
    n = len(frame)
    impressions = frame["impressions"].sum()
    orders = frame["orders"].sum()

    return {
        "rpu": frame["revenue_kvnd"].sum() / n,
        "cvr": frame["converted"].mean(),
        "ctr": (
            frame["clicks"].sum() / impressions
            if impressions > 0 else np.nan
        ),
        "aov": (
            frame["revenue_kvnd"].sum() / orders
            if orders > 0 else np.nan
        ),
    }

rng = np.random.default_rng(2026)
N_BOOT = 5000
metric_names = ["rpu", "cvr", "ctr", "aov"]
bootstrap_diff = {name: [] for name in metric_names}

for _ in range(N_BOOT):
    sa = a.iloc[rng.integers(0, len(a), size=len(a))]
    sb = b.iloc[rng.integers(0, len(b), size=len(b))]
    ma = arm_metrics(sa)
    mb = arm_metrics(sb)

    for name in metric_names:
        bootstrap_diff[name].append(mb[name] - ma[name])

for name in metric_names:
    samples = np.asarray(bootstrap_diff[name], dtype=float)
    valid = np.isfinite(samples)
    valid_fraction = valid.mean()
    print(name, "valid bootstrap fraction:", valid_fraction)

    if valid_fraction < 0.95:
        print(
            "CẢNH BÁO: nhiều denominator bootstrap bằng 0;",
            "không nên báo CI ratio máy móc."
        )
        continue

    percentile_95 = np.quantile(samples[valid], [0.025, 0.975])
    print(name, "percentile bootstrap 95%:", percentile_95)

assert len(bootstrap_diff["rpu"]) == N_BOOT
~~~

**Vì sao tách A/B khi resample?** Chúng ta đang ước lượng uncertainty **có điều kiện trên số user mỗi arm đã phân bổ**, thay vì tạo bootstrap replicate làm biến động ngẫu nhiên số đối tượng trong arm. Cách này minh họa một bootstrap cấp user theo thiết kế; nó không là lựa chọn duy nhất cho mọi cơ chế ngẫu nhiên hóa.

**Khi ratio denominator bằng 0 trong replicate:** ví dụ 10 user A được lấy lại đều là nonbuyer, mẫu đó không cho AOV; bài **báo tỷ lệ hợp lệ** chứ không tự thay 0 hoặc xóa không kiểm soát.

### 10.5. Kiểm tra hình dạng phân phối và người ảnh hưởng mạnh

~~~python
import matplotlib.pyplot as plt

fig, ax = plt.subplots()
ax.boxplot([
    a["revenue_kvnd"].to_numpy(),
    b["revenue_kvnd"].to_numpy(),
])
ax.set_xticks([1, 2])
ax.set_xticklabels(["A", "B"])
ax.set(
    title="Revenue trên mỗi user — dữ liệu giả định",
    ylabel="Nghìn VND/user"
)
plt.show()

# Bảng users có doanh thu cao nhất.
print(
    df.sort_values("revenue_kvnd", ascending=False)[
        ["user_id", "arm", "orders", "revenue_kvnd"]
    ].head(8).to_string(index=False)
)
~~~

Với 10 user/arm, vài user mua nhiều có thể chi phối RPU/AOV. **Không tự loại họ chỉ vì làm CI rộng**; phải xác minh đơn hàng, refund, bot/fraud, cùng kỳ ghi nhận và quy tắc loại trừ đã công bố. Nếu doanh thu cực lệch, cân nhắc **winsorization đã định trước, biến đổi log cho một estimand khác, robust methods** hoặc tăng mẫu — và phải báo cách làm tác động lên estimand.

## 11. Thực hành R: tính scorecard, SE và bootstrap

Các ví dụ sau dùng **base R**; không cần thêm package để làm phần tính chính. Đơn vị doanh thu giữ là **nghìn VND**. Chạy theo thứ tự.

### 11.1. Dữ liệu user-level

~~~r
d <- data.frame(
  user_id = c(sprintf("A%02d", 1:10),
              sprintf("B%02d", 1:10)),
  arm = rep(c("A", "B"), each = 10),
  impressions = c(
    2, 4, 3, 5, 2, 6, 3, 4, 5, 6,
    3, 4, 5, 4, 3, 5, 4, 6, 3, 3
  ),
  clicks = c(
    0, 1, 1, 1, 1, 2, 0, 2, 2, 2,
    0, 1, 1, 2, 1, 2, 1, 3, 1, 2
  ),
  orders = c(
    0, 0, 1, 0, 1, 2, 0, 1, 0, 1,
    0, 1, 1, 0, 1, 1, 0, 2, 1, 0
  ),
  revenue_kvnd = c(
    0, 0, 120, 0, 200, 350, 0, 170, 0, 160,
    0, 130, 240, 0, 110, 250, 0, 360, 190, 0
  ),
  stringsAsFactors = FALSE
)
d$converted <- as.integer(d$orders > 0)

stopifnot(
  nrow(d) == 20L,
  !anyDuplicated(d$user_id),
  !anyNA(d),
  all(d$clicks <= d$impressions),
  all(d$orders >= 0),
  all(d$revenue_kvnd >= 0)
)

a <- subset(d, arm == "A")
b <- subset(d, arm == "B")
stopifnot(nrow(a) == 10L, nrow(b) == 10L)
~~~

### 11.2. Hàm metric và kết quả

~~~r
arm_metrics <- function(x) {
  users <- nrow(x)
  impressions <- sum(x$impressions)
  clicks <- sum(x$clicks)
  orders <- sum(x$orders)
  revenue <- sum(x$revenue_kvnd)

  c(
    users = users,
    impressions = impressions,
    clicks = clicks,
    orders = orders,
    buyers = sum(x$converted),
    revenue_kvnd = revenue,
    rpu_kvnd = revenue / users,
    opu = orders / users,
    cvr = mean(x$converted),
    ctr = if (impressions > 0) clicks / impressions else NA_real_,
    aov_kvnd = if (orders > 0) revenue / orders else NA_real_
  )
}

ma <- arm_metrics(a)
mb <- arm_metrics(b)
scorecard <- rbind(A = ma, B = mb)
print(scorecard)

stopifnot(isTRUE(all.equal(ma[["rpu_kvnd"]], 100)))
stopifnot(isTRUE(all.equal(mb[["rpu_kvnd"]], 128)))
stopifnot(isTRUE(all.equal(ma[["cvr"]], 0.5)))
stopifnot(isTRUE(all.equal(mb[["cvr"]], 0.6)))
stopifnot(isTRUE(all.equal(ma[["ctr"]], 0.3)))
stopifnot(isTRUE(all.equal(mb[["ctr"]], 0.35)))
stopifnot(isTRUE(all.equal(ma[["aov_kvnd"]], 1000 / 6)))
stopifnot(isTRUE(all.equal(mb[["aov_kvnd"]], 1280 / 7)))

effect <- mb - ma
print(effect[c("rpu_kvnd", "opu", "cvr", "ctr", "aov_kvnd")])
~~~

### 11.3. SE cho mean và ratio

~~~r
mean_diff_se <- sqrt(
  var(a$revenue_kvnd) / nrow(a)
  + var(b$revenue_kvnd) / nrow(b)
)

ratio_delta_se <- function(x, numerator, denominator) {
  num <- x[[numerator]]
  den <- x[[denominator]]
  n <- nrow(x)
  if (n < 2L || sum(den) <= 0) return(NA_real_)

  r <- sum(num) / sum(den)
  linearized <- (num - r * den) / mean(den)
  sqrt(var(linearized) / n)
}

ctr_se_a <- ratio_delta_se(a, "clicks", "impressions")
ctr_se_b <- ratio_delta_se(b, "clicks", "impressions")
aov_se_a <- ratio_delta_se(a, "revenue_kvnd", "orders")
aov_se_b <- ratio_delta_se(b, "revenue_kvnd", "orders")

ctr_diff_se <- sqrt(ctr_se_a^2 + ctr_se_b^2)
aov_diff_se <- sqrt(aov_se_a^2 + aov_se_b^2)

print(c(
  RPU_SE = mean_diff_se,
  CTR_SE = ctr_diff_se,
  AOV_SE = aov_diff_se
))

stopifnot(abs(mean_diff_se - 56.0119035) < 1e-5)
stopifnot(abs(ctr_diff_se - 0.0683384144) < 1e-6)
stopifnot(abs(aov_diff_se - 21.7642651) < 1e-5)
~~~

### 11.4. User-level bootstrap trong R

~~~r
set.seed(2026)
B_BOOT <- 5000L

draw_users <- function(x) {
  x[sample.int(nrow(x), nrow(x), replace = TRUE), , drop = FALSE]
}
names_to_compare <- c("rpu_kvnd", "cvr", "ctr", "aov_kvnd")
boot <- matrix(
  NA_real_, nrow = B_BOOT, ncol = length(names_to_compare),
  dimnames = list(NULL, names_to_compare)
)

for (i in seq_len(B_BOOT)) {
  sa <- draw_users(a)
  sb <- draw_users(b)
  aa <- arm_metrics(sa)
  bb <- arm_metrics(sb)
  boot[i, ] <- bb[names_to_compare] - aa[names_to_compare]
}

for (name in names_to_compare) {
  values <- boot[, name]
  valid <- is.finite(values)
  cat(name, "valid fraction:", mean(valid), "\n")

  if (mean(valid) < 0.95) {
    cat("CẢNH BÁO: denominator zero quá thường xuyên.\n")
    next
  }
  print(quantile(values[valid], c(0.025, 0.975)))
}
~~~

**R và NumPy không bắt buộc cho đúng cùng sample bootstrap khi dùng seed 2026** vì thuật toán random khác nhau. Đối soát **các công thức tính điểm và SE** sẽ có ích hơn so sánh từng bootstrap draw giữa hai ngôn ngữ.

## 12. SRM, data quality và những vấn đề khiến toàn bộ scorecard sai

### 12.1. Sample Ratio Mismatch (SRM)

Nếu thiết kế phân bổ kỳ vọng **50% A / 50% B**, số user theo assignment cần được so với tỷ lệ kỳ vọng.

Trong bài:

\[
n_A=10,\quad n_B=10,\quad
\text{tỷ lệ}=50\%:50\%.
\]

Không có chênh số lượng phân bổ trong bộ dữ liệu giả định, nhưng **n=20 quá nhỏ để coi đây là kiểm tra pipeline có sức mạnh cao**.

SRM đáng ngờ có thể đến từ:

- Lỗi randomization hoặc bucketing.
- Chỉ log assignment sau khi user đã vào flow nào đó.
- Một biến thể gây lỗi app và làm mất tracking/user.
- Lọc sai eligibility hoặc users không có session.
- Join phát sinh trùng dòng khác nhau giữa A/B.
- Mất dữ liệu theo device, khu vực hoặc thời điểm.

**Quan trọng:** SRM là **kiểm tra tính hợp lệ phân bổ**, không phải một metric thắng/thua. Nếu SRM nghiêm trọng, nên điều tra trước khi diễn giải mọi metric chính, không chỉ chạy tiếp t-test.

### 12.2. Kiểm định SRM theo số được gán, không theo số mua

Kiểm định goodness-of-fit (ví dụ chi-square cho các count đủ lớn) dùng **số user phân bổ** so với tỷ lệ kế hoạch, không dùng số buyers hay số clicks. Nếu muốn phân bổ 60/40, kỳ vọng cũng phải là **60/40**, không ép về 50/50.

Với n nhỏ, cân nhắc kiểm định nhị thức chính xác phù hợp với thiết kế. P-value SRM nhỏ có thể là cảnh báo; p-value lớn không chứng minh logging/assignment đã chính xác.

### 12.3. Kiểm soát grain và JOIN explosion

Giả sử user A06 có:

- 6 impressions.
- 2 clicks.
- 2 orders, 350 nghìn VND.

Nếu JOIN trực tiếp **impression rows × order rows** theo user_id trước tổng hợp, có thể ra **12 dòng kết hợp**, khiến số impression, số order, revenue đều bị nhân sai. Phải:

1. Xác định assignment table **1 dòng/user**.
2. Tổng hợp impression/click ở **grain user**.
3. Tổng hợp đơn/revenue ở **grain user**.
4. JOIN các bảng **đã tổng hợp 1 dòng/user**.
5. Điền số 0 cho **thực sự không có sự kiện** theo dữ liệu đầy đủ, không tự biến **missing tracking** thành 0.

### 12.4. Cửa sổ và dữ liệu đến muộn

- Một user vừa được phân bổ chưa đủ 7 ngày **không nên** coi converted=0 cuối cùng.
- Refund có thể được ghi sau 7 ngày; cần quy tắc net revenue/attribution.
- Impression có thể được log trễ; click và impression phải dùng **cùng cửa sổ đo**.
- Nếu assignment thay đổi, phải xác định **analysis population** và xử lý crossover đúng ITT.
- Nên có **freeze/cutoff** của bảng kết quả và so sánh với số liệu backfill.

### 12.5. Guardrails và metric bị thao túng

CTR cao hơn có thể đi cùng:

- Người dùng bị hiện quá nhiều đề xuất.
- Tăng click nhưng giảm trải nghiệm và retention.
- Doanh thu tăng nhưng refund hoặc chi phí khuyến mãi tăng mạnh.
- Thời gian tải trang tăng, lỗi checkout tăng.
- Tăng đơn nhưng giảm margin.

Vì vậy một quyết định phải có **primary metric**, **secondary metrics**, **guardrails**, ngưỡng lợi ích thực tiễn và thứ tự kiểm tra rõ.

## 13. Ý nghĩa thống kê không đồng nhất ý nghĩa kinh doanh

### 13.1. Bảng kết quả số học từ ví dụ

| Metric | A | B | B − A | Relative lift |
| --- | ---: | ---: | ---: | ---: |
| **RPU** | 100 nghìn VND/user | 128 nghìn VND/user | **+28 nghìn VND/user** | **+28,00%** |
| **OPU** | 0,6 đơn/user | 0,7 đơn/user | **+0,1 đơn/user** | **+16,67%** |
| **User CVR** | 50% | 60% | **+10 pp** | **+20,00%** |
| **CTR** | 30% | 35% | **+5 pp** | **+16,67%** |
| **AOV** | 166,67 nghìn VND/đơn | 182,86 nghìn VND/đơn | **+16,19 nghìn VND/đơn** | **+9,71%** |

Các hiệu đều dương trong **bảng giả định**, nhưng với **10 người/arm**, dữ liệu **không đủ để kết luận chắc chắn B tốt hơn**. Một báo cáo cần thêm độ bất định và điều kiện thiết kế. Không gắn chữ **“significant”** chỉ từ dấu dương hay relative lift.

### 13.2. P-value và confidence interval

Với một giả thuyết đã đăng ký trước:

\[
H_0:\theta_B-\theta_A=0,
\qquad
H_1:\theta_B-\theta_A\ne0.
\]

**P-value** là xác suất của một thống kê kiểm định ít nhất cực đoan như đã quan sát **dưới H0 và các giả định của phép kiểm định**. Nó **không phải xác suất H0 đúng** và không đo trực tiếp giá trị kinh doanh.

**Confidence interval** cho hiệu (ví dụ RPU B−A) giúp thấy **độ lớn khả dĩ và độ bất định** theo phương pháp ước lượng. Khoảng 95% frequentist liên quan đến **mức bao phủ của quy trình qua lấy mẫu lặp lại**, không tự là xác suất posterior 95% tham số nằm trong khoảng cụ thể.

**Quy tắc:** luôn ghi **đơn vị** và quy ước dấu B−A; với rate ghi **điểm phần trăm** hoặc xác suất, không để người đọc đoán.

### 13.3. Primary metric và guardrails phải được chọn trước

Giả sử **RPU** là primary metric với ngưỡng kinh doanh **ít nhất +10 nghìn VND/user**, còn CVR, CTR và AOV là metrics chẩn đoán. Khi đó:

- Chênh lệch điểm RPU **+28** lớn hơn ngưỡng **+10** trong mẫu.
- Nhưng SE minh họa RPU **≈56,01**, nên dữ liệu nhỏ chưa đủ độ chính xác để xác nhận đạt ngưỡng.
- CTR và AOV có thể giúp giải thích thay đổi, nhưng không tự thay kết luận về RPU.
- Guardrails như refund rate, latency, churn, complaints cần được kiểm tra nếu có dữ liệu theo định nghĩa tương ứng.

**Không chọn lại primary metric sau khi xem số** để tối đa khả năng công bố chiến thắng. Nếu đã xem 15 metrics rồi chọn cái có p nhỏ, phải xem vấn đề **multiple testing/selection**.

### 13.4. Multiple testing và peeking

Khi kiểm tra nhiều metric, phân đoạn hoặc nhiều lần theo dõi trong lúc thử nghiệm chạy:

- Khả năng có ít nhất một kết quả “có ý nghĩa” **do dao động ngẫu nhiên** tăng.
- Nên đăng ký trước **primary hypothesis, \(\alpha\), sample size/time horizon và stopping rule**.
- Với nhiều hypotheses xác nhận, cân nhắc **Holm/Bonferroni hoặc FDR procedure** phù hợp mục tiêu điều khiển lỗi.
- **Nhìn dữ liệu mỗi ngày và dừng khi p<0,05** không giữ Type I error của một phép kiểm định cố định đơn giản; cần phương pháp **sequential testing** phù hợp nếu muốn dừng sớm.
- Phân tích phân khúc hoặc metric mới sau khi nhìn dữ liệu nên gắn nhãn **khám phá** trừ khi có thiết kế xác nhận riêng.

### 13.5. Power và MDE

Đối với metric chính, lập kế hoạch cỡ mẫu dựa trên:

\[
\mathrm{MDE},\ \alpha,\ \mathrm{power},\ 
\mathrm{variance},\ \text{allocation ratio}.
\]

Không suy “nhiều impression” là power đủ nếu chỉ có ít user độc lập. Với CTR/AOV, phương sai và **correlation của tử–mẫu số theo user**, cùng số user có denominator dương, ảnh hưởng độ chính xác. Nếu ratio denominator có thể đổi theo treatment, cần đưa biến động ấy vào giả định thiết kế/power simulation.

## 14. Những tình huống cần đặc biệt thận trọng

### 14.1. Denominator bằng 0

- User có **0 impression**: per-user CTR không xác định, nhưng ratio CTR arm có thể vẫn xác định nếu tổng impression >0.
- User có **0 order**: per-user AOV không xác định; vẫn cần giữ user trong bootstrap ở cấp user và mean RPU.
- Cả arm **0 order**: AOV arm không xác định; không tính AOV=0.
- A có giá trị baseline **0**: relative lift \((B-A)/A\) không xác định; chỉ báo absolute difference hoặc dùng estimand khác.

Không tự thêm **epsilon** vào mẫu số nhỏ để tránh lỗi mà không công bố: nó tạo ra metric khác có thể làm bias rất lớn.

### 14.2. RPU nhiều số 0 và đuôi dài

Revenue per user thường gồm nhiều user 0, vài user mua rất cao. Điều đó không làm mean thành metric “sai”, nhưng khiến **phương sai lớn và khoảng t xấp xỉ kém ở mẫu nhỏ**.

Các lựa chọn cần nêu trước:

- Thu thêm user để đủ power cho biến thiên thực.
- Dùng **robust variance/cluster bootstrap** nếu thiết kế hỗ trợ.
- Phân tích **winsorized mean** có quy tắc và estimand riêng (không trộn với mean gốc).
- Đối chiếu **quantile, buyer rate, frequency và unit economics**, nhưng không biến metric phụ thành metric chính hậu nghiệm.

### 14.3. Ratio có denominator bị treatment tác động

Nếu giao diện B tạo nhiều impression hơn:

\[
\mathrm{CTR}=\frac{\mathrm{clicks}}{\mathrm{impressions}}
\]

có thể thay đổi vì **mẫu số tăng hoặc phân bổ impression sang người dùng khác**, ngay cả khi số clicks/user cùng chiều khác. Vì vậy nên báo thêm:

- Impressions per randomized user.
- Clicks per randomized user.
- Share user có ít nhất một click.
- CTR ratio-of-totals.

Với AOV, báo thêm **orders/user, conversion/user và RPU**; một AOV đẹp không đủ để chứng minh giá trị trên một user tăng.

### 14.4. Phân tầng randomization và covariate adjustment

Nếu randomization phân tầng theo quốc gia, thiết bị hoặc nhóm khách, cần giữ thiết kế đó trong phân tích hoặc phương pháp variance thích hợp. Có thể dùng **pre-treatment covariates** để tăng precision, ví dụ CUPED hoặc regression adjustment:

\[
Y_i^{\mathrm{adj}}=Y_i-\theta(X_i-\overline X),
\]

với X đo **trước phân bổ**, chọn \(\theta\) theo kế hoạch hợp lệ. **CUPED không tự xử lý post-treatment bias** và không nên dùng impressions/orders **sau treatment** như baseline covariates để “cải thiện” SE của primary ITT.

Với ratio, có những phiên bản **linearized metric + covariate adjustment** hoặc estimator gắn với phân bổ đúng scheme; không mặc định chạy một t-test trên tỷ số từng user sẽ đúng.

### 14.5. Cluster randomization và interference

Nếu ngẫu nhiên hóa theo **cửa hàng** hoặc **household**, nhiều user trong cùng cluster có thể tương quan. Khi đó:

- Đơn vị độc lập là **cụm ngẫu nhiên hóa**, không tự là user.
- Bootstrap/SE phải xử lý **cluster**, kích thước cụm không đều và số cụm.
- Ít cụm thường gây khó khăn đặc biệt cho inference.
- Khi treatment có thể lan sang người khác (**interference**), estimand cá thể và giả định không spillover cần xem lại.

Không có một công thức SE “theo user” nào tự đúng cho mọi đơn vị randomization.

## 15. Quy trình phân tích metric A/B có thể tái sử dụng

1. **Chốt câu hỏi quyết định:** triển khai hay không, giá trị kinh doanh là gì?
2. **Đọc thiết kế:** user/session/store randomization, allocation ratio, thời gian và biến thể.
3. **Chốt estimand ITT** và những trường hợp treatment có nhiều phiên bản/noncompliance.
4. **Viết hợp đồng metric:** tử số, mẫu số, grain, cửa sổ, handling zero, refunds, attribution.
5. **Đối soát assignment và SRM:** số đối tượng theo nhóm, trùng khóa, crossover, thiếu log.
6. **Tổng hợp đúng grain:** một dòng trên đơn vị randomization, không JOIN event/đơn sai.
7. **Tính điểm:** mean, binary rate, ratio-of-sums; relative/absolute lift với đơn vị.
8. **Kiểm tra dữ liệu:** distribution, outliers, numerator ≤ denominator khi thích hợp, mẫu số zero.
9. **Chọn uncertainty:** mean SE/Welch; proportion CI/test thích hợp; ratio delta/cluster bootstrap; toàn bộ theo thiết kế.
10. **Đối chiếu hiệu ứng & CI** với MDE/ngưỡng nghiệp vụ, không chỉ một p-value.
11. **Kiểm tra guardrails, multiple testing và stopping rule.**
12. **Báo cáo giới hạn:** mẫu nhỏ, ratio denominator sau treatment, cluster/censoring/measurement/selection.
13. **Đề xuất hành động:** tiếp tục thu mẫu, điều tra tracking, thử nghiệm xác nhận hay triển khai có điều kiện.

## 16. Mẫu báo cáo ngắn cho người ra quyết định

> **Bối cảnh:** Thử nghiệm giao diện A/B giả định, ngẫu nhiên hóa theo user, cửa sổ 7 ngày. Mỗi arm có **10 user**; không có người bị đếm lặp trong ví dụ.
>
> **Metric chính — RPU:** A **100 nghìn VND/user**, B **128 nghìn VND/user**; chênh lệch quan sát **+28 nghìn VND/user (+28%)**. SE theo user minh họa **≈56,01 nghìn VND/user**, nên chưa có độ chính xác để kết luận B đạt mục tiêu kinh doanh.
>
> **Metric hỗ trợ:** CVR **50%→60% (+10 pp)**, CTR ratio **30%→35% (+5 pp)**, AOV **166,67→182,86 nghìn VND/đơn (+16,19 nghìn VND/đơn)**.
>
> **Phương pháp:** CVR theo indicator 0/1 trên user; RPU trung bình user; CTR/AOV ratio-of-totals và SE delta theo user. Các xấp xỉ CI trình bày để học, **không nên coi là kết luận xác nhận ở n=10**.
>
> **Giới hạn:** Mẫu giả định quá nhỏ, nhiều revenue=0, chỉ 6 và 7 đơn. CTR và AOV có denominator không cố định; hiệu ratio không chứng minh thay đổi từng user hoặc từng đơn.
>
> **Khuyến nghị phân tích:** xác minh assignment/SRM và đầy đủ cửa sổ, tính power theo user cùng phương sai thực; tiếp tục thử nghiệm đến mốc đã định trước, theo dõi guardrails và không tự chọn metric thắng theo p-value.

**Cần phân biệt “có dấu hiệu điểm estimate tốt” với “đã đủ bằng chứng để ra quyết định”.** Trong ví dụ học tập không có dữ liệu để xác nhận ngưỡng triển khai thực tế; báo cáo có trách nhiệm sẽ nói rõ điều đó.

## 17. Các lỗi thường gặp

| Nhận định/sai sót | Vấn đề | Cách sửa |
| --- | --- | --- |
| “CTR 35% của 40 impression là 40 mẫu độc lập.” | Impressions lặp trong user ngẫu nhiên hóa. | Tổng hợp user và dùng delta/cluster bootstrap phù hợp. |
| “AOV = mean(revenue_i/orders_i) trên mọi user.” | User 0 đơn không có tỷ số; mean-of-ratios khác ratio-of-sums. | Dùng tổng revenue / tổng orders cho AOV đã định nghĩa. |
| “Orders per user chính là conversion rate.” | Một user có thể mua nhiều đơn. | OPU dùng count, CVR dùng indicator ≥1. |
| “Tỷ lệ của mỗi user rồi lấy mean luôn bằng CTR.” | Trọng số impression/user không bằng nhau. | Nêu estimand và weighting, chọn đúng công thức. |
| “RPU chỉ tính người mua vì không mua không tạo doanh thu.” | Đã đổi quần thể/mẫu số sau treatment. | ITT RPU giữ mọi user được phân bổ đủ điều kiện. |
| “Ratio lift cao nghĩa là B tạo thêm từng đơn hàng giá trị cao hơn.” | Tập đơn có thể đổi do treatment; post-treatment selection. | Diễn giải ratio hệ thống; xem RPU/OPU và cơ cấu mua. |
| “SE của CTR dùng 40 impression như 40 user.” | Pseudoreplication/phụ thuộc. | Delta trên vector (clicks_i, impressions_i) theo user. |
| “Cả arm không có đơn thì AOV=0.” | Denominator=0 nên tỷ số không xác định. | Báo NaN/undefined và lý do, không tự điền 0. |
| “Lấy bootstrap các đơn độc lập.” | Phá cấu trúc randomization và người dùng. | Resample theo đúng user/cluster phân bổ. |
| “B có +10 pp CVR nên chắc thắng.” | 10 user/arm, sampling uncertainty lớn. | Báo n, CI, phương pháp test, MDE. |
| “p>0,05 chứng minh B và A bằng nhau.” | Không bác bỏ H0 không chứng minh tương đương. | Dùng equivalence/non-inferiority design nếu đó là mục tiêu. |
| “SRM không quan trọng vì metric tốt.” | Lỗi phân nhóm có thể phá validity toàn bài. | Điều tra SRM/assignment trước suy luận hiệu quả. |
| “Chỉ theo dõi người đã exposure.” | Exposure có thể xảy ra sau assignment. | ITT làm phân tích chính hoặc định nghĩa exposure estimand riêng. |
| “Chạy 20 metrics và lấy p nhỏ nhất.” | Multiple comparisons/selective reporting. | Đăng ký KPI chính, family và điều chỉnh phù hợp. |
| “Ngày nào p<0,05 thì dừng.” | Optional stopping không được tính vào test cố định. | Thiết kế sequential hoặc chốt lịch cố định. |
| “Revenue tăng tức lợi nhuận tăng.” | Chi phí discount/refund có thể đổi. | Guardrails và unit economics đúng định nghĩa. |

## 18. Bài tập thực hành

Các bài **A–D** đều sử dụng **bộ 20 người dùng giả định của bài**. Bài **E** là tình huống riêng; không cộng dữ liệu của các câu độc lập vào bộ A/B.

### Bài A — Nhận diện và tính metric

1. Nêu đơn vị randomization, grain, cửa sổ và các trường cần có để tính metric.
2. Tính **RPU, OPU, user CVR, CTR và AOV** cho A và B từ bảng dữ liệu.
3. Tính chênh lệch tuyệt đối B−A và relative lift của **CVR, CTR, RPU**.
4. Nếu user A06 có 2 đơn, user này đóng góp bao nhiêu vào **orders, converted và sample size user**?
5. Vì sao không thể gọi 13 đơn là **13 người dùng độc lập**?

### Bài B — Mean, binary rate và suy luận

1. Với RPU A=100, B=128 nghìn VND/user, viết công thức và tính chênh lệch.
2. Sử dụng phương sai mẫu RPU A=14.600, B≈16.773,33; n=10 mỗi arm. Tính SE chênh lệch theo user.
3. Với CVR A=0,5, B=0,6, tính SE Wald và khoảng chuẩn minh họa 95% cho B−A.
4. Vì sao các khoảng chuẩn có thể kém ở n=10, và có thể cân nhắc phương pháp nào?
5. Nếu p-value > 0,05, có được tuyên bố “không có tác động” hoặc “tương đương” không?

### Bài C — Ratio-of-sums và delta method

1. Tính CTR A/B theo **ratio of totals**; so với average per-user CTR tương ứng **28,5% và 34,33%**.
2. Tính AOV A/B theo tổng revenue/đơn, rồi tính **mean AOV theo buyer** của hai nhóm. Vì sao khác?
3. Viết \(L_i=(X_i-\widehat R D_i)/\overline D\) cho CTR và giải thích X, D là gì.
4. Cho variance của \(X_i-\widehat R D_i\) lần lượt **0,28889** (A) và **0,45833** (B), n=10, \(\overline D=4\) mỗi arm. Tính SE của chênh lệch CTR bằng delta method.
5. Vì sao AOV có thể không ổn định khi số đơn nhỏ, dù số user lớn hơn số đơn?

### Bài D — Quyết định có điều kiện

1. Chọn một primary metric cho câu hỏi “tăng giá trị kinh doanh trên người dùng được phân bổ”; nêu ít nhất hai guardrails.
2. Từ đẳng thức **RPU=OPU×AOV**, xác nhận 100 và 128 nghìn VND/user.
3. Nếu mục tiêu kinh doanh là **RPU tăng ít nhất 10 nghìn VND/user**, số quan sát +28 có đủ chứng minh đạt mục tiêu không? Dựa vào đâu?
4. Mô tả cách bootstrap đúng đơn vị randomization. Nếu replicate AOV không có đơn, xử lý ra sao?
5. Nêu các kiểm tra tối thiểu cho **SRM, tracking, cửa sổ 7 ngày, multiple testing và stopping rule**.

### Bài E — Phản biện tình huống khác

Một thử nghiệm **độc lập** phân nhóm theo **cửa hàng**, gồm 12 cửa hàng A và 12 cửa hàng B. Mỗi cửa hàng có hàng nghìn user, nhiều phiên và nhiều đơn. Báo cáo nội bộ:

> “CTR B cao hơn A 1 pp trên 2 triệu impression nên SE hầu như bằng 0. Ta đã có 2 triệu mẫu độc lập. AOV được tính bằng mean(revenue_i / orders_i) cho các user có đơn; các user không có đơn bị xóa. Do p-value CTR nhỏ nên có thể dừng thử nghiệm ngay hôm nay và bỏ qua revenue, refund.”

Hãy chỉ ra **ít nhất sáu vấn đề**, chọn đơn vị cần dùng để bootstrap/SE, và đề xuất một báo cáo có thể kiểm toán.

### Tự đối chiếu

<details>
<summary>Đáp án và hướng dẫn</summary>

**Bài A:** Randomization và grain là **user**; cửa sổ 7 ngày sau assignment. Các trường gồm user_id, arm, impressions, clicks, orders, revenue và converted tính từ orders. A/B: RPU **100/128** nghìn VND/user; OPU **0,6/0,7** đơn/user; user CVR **50%/60%**; CTR **30%/35%**; AOV **166,67/182,86** nghìn VND/đơn. CVR **+10 pp**, relative **+20%**; CTR **+5 pp**, relative **+16,67%**; RPU **+28 nghìn VND/user**, relative **+28%**. A06 có 2 orders, converted=1, đóng góp **1 user**. Hai đơn có thể thuộc cùng user nên không phải hai đơn vị độc lập theo user randomization.

**Bài B:** Chênh lệch RPU **+28 nghìn VND/user**. \(SE=\sqrt{14600/10+16773,33/10}\approx56,01\). CVR \(SE=\sqrt{0,5(0,5)/10+0,6(0,4)/10}=\sqrt{0,049}\approx0,2214\). Khoảng chuẩn minh họa \(0,10\pm1,96(0,2214)\approx[-0,334;0,534]\), tức **−33,4 đến +53,4 pp**. Với n nhỏ và biến doanh thu lệch, xấp xỉ bình thường có thể có độ bao phủ kém. Cân nhắc Wilson/Newcombe, Fisher/randomization test phù hợp, Welch t, bootstrap cấp user theo mục tiêu và điều kiện thiết kế. Không bác bỏ H0 **không chứng minh** bằng nhau hoặc tương đương.

**Bài C:** Ratio CTR A \(12/40=30\%\), B \(14/40=35\%\); average per-user CTR A **28,50%**, B **34,33%** vì trọng số user khác trọng số impressions. AOV ratio A \(1000/6\approx166,67\), B \(1280/7\approx182,86\) nghìn VND/đơn. Mean buyer-specific AOV A **165**, B **183,33**, do mỗi buyer có trọng số bằng nhau còn ratio AOV gán trọng số theo số đơn. Linearized CTR có \(X_i=\mathrm{clicks}_i\), \(D_i=\mathrm{impressions}_i\), \(L_i=(X_i-\widehat R D_i)/\overline D\); SE A \(\approx0,04249\), B \(\approx0,05352\), SE chênh \(\sqrt{0,04249^2+0,05352^2}\approx0,06834=6,83\) pp. AOV có thể không xác định khi tổng orders=0; khi ít đơn, một user có thể chi phối ratio và xấp xỉ delta/bootstrap có thể kém.

**Bài D:** Nếu muốn tăng doanh thu trên randomized user, RPU là ứng viên primary metric rõ ràng; guardrails có thể là **refund rate, checkout error, page latency, churn, gross margin** theo định nghĩa phù hợp. A \(0,6\times166,6667=100\); B \(0,7\times182,8571=128\). Hiệu +28 > ngưỡng +10 theo **điểm ước lượng**, nhưng SE≈56,01, n=10/arm và CI rất rộng, **chưa xác nhận đã đạt ngưỡng**. Bootstrap cần resample **user** riêng trong từng arm và giữ cả vector impressions/clicks/orders/revenue theo user; nếu không có order, AOV=NaN, báo valid fraction và kiểm tra tính phù hợp của bootstrap. SRM xét số assignment so tỷ lệ kỳ vọng; tracking kiểm tra khóa/user, missing và dup; cửa sổ 7 ngày cần hoàn tất; chốt primary hypothesis và kế hoạch multiple testing/stopping rule trước.

**Bài E:** Các vấn đề: (1) Đơn vị randomization là **cửa hàng**, không phải 2 triệu impression độc lập; (2) user/session/impression cùng cửa hàng có phụ thuộc; (3) CTR là ratio-of-sums, denominator impressions có thể đổi theo treatment; (4) AOV mean-of-user-ratios trên buyer **khác** ratio tổng revenue/tổng orders; (5) loại nonbuyer là điều kiện hóa trên hành vi sau treatment, không mô tả RPU ITT; (6) không có lý do bỏ revenue/refund/guardrails; (7) dừng theo p-value nhiều lần khi chưa có sequential design gây optional stopping; (8) cần kiểm tra SRM **ở cấp cửa hàng được phân bổ**, cơ cấu, logging và cửa sổ; (9) chỉ có 12 cụm/arm nên SE cluster cần phương pháp thích hợp với số cụm nhỏ, **không tự giảm gần 0 nhờ hàng triệu event**. Báo tỷ số/mean theo đúng hợp đồng metric và estimand, uncertainty theo **cửa hàng**, trạng thái cửa sổ, primary metric, guardrails, CI, MDE và giới hạn.

</details>

## Ghi nhớ

- **Mean metric:** một giá trị trên đơn vị randomization, lấy trung bình. Ví dụ **RPU** và **OPU** theo user.
- **Binary rate:** mean của indicator 0/1 trên đơn vị đã định nghĩa. Ví dụ **user CVR** với tử số **buyers**, mẫu số **randomized users**.
- **Ratio metric:** \(\sum X_i/\sum D_i\), với denominator có thể khác theo user; ví dụ **CTR** và **AOV**.
- **Ratio of totals ≠ mean of individual ratios.** Xác định rõ estimand và weighting trước khi so A/B.
- **Inference phải tôn trọng đơn vị randomization.** User randomization ⇒ nhiều event/order trên user **không tự độc lập**.
- **Delta method/linearization** ước lượng SE của ratio theo user; **bootstrap** cũng phải resample user/cluster phù hợp và kiểm tra denominator=0.
- **RPU=OPU×AOV** về đại số khi hợp đồng metric đồng nhất, nhưng không tự là phân rã nhân quả của doanh thu.
- **Điểm estimate dương không đồng nghĩa chiến thắng**. Luôn đối chiếu CI, ngưỡng nghiệp vụ, SRM, guardrails, power, multiple testing và stopping rule.
- Với mẫu nhỏ, numerator hiếm, denominator bất ổn hoặc sai grain, **không được tạo vẻ chắc chắn bằng cách đếm thêm các events như các mẫu độc lập**.

Trước khi kết luận một metric A/B test, hãy hỏi: **“Tử số và mẫu số này được sinh từ những đơn vị nào, randomization ở cấp nào, và phép tính độ bất định có thực sự tôn trọng các phụ thuộc ấy không?”**
