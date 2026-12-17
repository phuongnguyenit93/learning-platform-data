# Phân biệt credible interval với confidence interval

> **Nguyên tắc:** **Credible interval** là một khoảng chứa một tỷ lệ xác suất **hậu nghiệm** đã định (ví dụ 95%) của tham số, **có điều kiện theo dữ liệu, prior và mô hình Bayesian**. **Confidence interval** là kết quả của một **quy trình lấy mẫu và dựng khoảng**, có mức **bao phủ dài hạn** đã định (ví dụ 95%) khi các giả định của quy trình phù hợp. Hai khoảng có thể gần nhau về con số, nhưng **ý nghĩa xác suất và bảo đảm suy luận không giống nhau**.

Bài thuộc chương **Suy luận Bayes nâng cao** của module **DATA_ANALYTICS**. Trong công việc phân tích, chúng ta chuyển câu hỏi kinh doanh thành kế hoạch dữ liệu; dùng Python hoặc R để khám phá, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo; từ đó khuyến nghị có căn cứ. Khoảng ước lượng là cách thể hiện **độ bất định** tốt hơn một con số duy nhất — nhưng cần xác định nó nói về **tham số nào**, dựa vào **nguồn xác suất nào**, và được phép diễn giải ra sao.

**Kết quả học tập:** Sau bài này, bạn có thể:

1. Phân biệt `prior`, `likelihood`, `posterior` và quy trình lấy mẫu lặp lại.
2. Diễn giải chính xác khoảng hậu nghiệm 95% và confidence interval 95%, không đánh đồng hai câu “95%”.
3. Tính hai loại khoảng cho **cùng một bộ dữ liệu** bằng mô hình chuẩn có phương sai đã biết.
4. Dựng credible interval **Beta–Binomial** cho tỷ lệ chuyển đổi, so với một confidence interval Wilson.
5. Phân biệt khoảng **equal-tailed** và **highest posterior density / highest density interval (HPD/HDI)**.
6. Dùng phân phối hậu nghiệm để đánh giá xác suất hiệu ứng A/B vượt **ngưỡng kinh doanh**, đồng thời nhận diện giới hạn từ prior, mô hình và cách thu thập dữ liệu.
7. Kiểm tra những tình huống làm kết luận không đáng tin: dữ liệu chọn lọc, phụ thuộc trong cụm, lựa chọn prior sau khi xem dữ liệu, nhiều chỉ số và dừng thử nghiệm.

## 1. Tại sao hai khoảng có thể bị nhầm lẫn?

Giả sử nhóm vận hành của một ứng dụng cho thuê cần ước lượng **thời gian xác nhận đặt chỗ trung bình**. Một phương pháp báo:

> “Khoảng từ 9,05 đến 12,55 phút, mức 95%.”

Nếu không có tên phương pháp, câu này **thiếu thông tin**. Nó có thể là:

- Credible interval 95% cho **trung bình quần thể** dưới một mô hình Bayesian với prior đã chọn.
- Confidence interval 95% cho **trung bình quần thể** dựng theo một thủ tục tần suất.
- Prediction interval cho **một đơn mới**, vốn là mục tiêu khác.
- Một khoảng nội bộ do doanh nghiệp đặt ra, **không có bảo đảm xác suất 95%**.

Một báo cáo nghiêm túc phải ghi **estimand** (đại lượng mục tiêu), **phương pháp**, **giả định** và **định nghĩa chính xác của 95%**.

| Câu hỏi | Bayesian credible interval | Frequentist confidence interval |
|---|---|---|
| **Tham số được nhìn như thế nào?** | Tham số chưa biết có **phân phối posterior**, bắt nguồn từ prior và dữ liệu theo mô hình. | Tham số quần thể là **cố định**; mẫu và hai đầu mút khoảng là ngẫu nhiên trước khi quan sát. |
| **Nguồn xác suất của khoảng** | `p(\theta\mid y)` — phân phối hậu nghiệm khi đã quan sát dữ liệu `y`. | Phân phối lấy mẫu của một **thủ tục dựng khoảng** trên những mẫu có thể xuất hiện. |
| **“95%” là gì?** | `P(a\leq\theta\leq b\mid y)=0{,}95` theo mô hình/prior. | `P_\theta(L(Y)\leq\theta\leq U(Y))\approx0{,}95` qua việc **lặp lại lấy mẫu**, với điều kiện thích hợp. |
| **Dữ liệu đã quan sát xong?** | Có thể nói xác suất posterior của tham số nằm trong **khoảng đã tính**, **có điều kiện theo mô hình/prior**. | Khoảng đã tính và tham số đều cố định; theo diễn giải frequentist chuẩn, tham số **hoặc nằm trong hoặc nằm ngoài** khoảng này. |
| **Ảnh hưởng của prior** | Thường có; cần nói prior nào, mức nhạy với prior ra sao. | Không cần prior xác suất cho tham số theo phương pháp tần suất tiêu chuẩn. |
| **Bảo đảm bao phủ cho từng giá trị tham số cố định** | **Không tự động** bằng 95%; cần kiểm tra frequentist coverage riêng nếu mục tiêu yêu cầu. | Là mục tiêu của quy trình CI dưới các điều kiện xây dựng; có thể là chính xác hoặc xấp xỉ. |
| **Có chữa được bias dữ liệu?** | Không. | Không. |
| **Có phải khoảng cho từng khách?** | Không, nếu tham số đang là **trung bình/tỷ lệ quần thể**. | Không, nếu tham số đang là **trung bình/tỷ lệ quần thể**. |

**Điểm tinh tế:** “Bayesian cho phép nói xác suất tham số nằm trong khoảng” **không phải** giấy phép nói “có 95% khả năng kết luận kinh doanh đúng”. Đó là **xác suất có điều kiện theo mô hình, prior và dữ liệu được quan sát**, không phải xác suất tuyệt đối của một quyết định.

## 2. Dữ liệu và estimand: chốt đúng câu hỏi trước khi tính khoảng

Tất cả số liệu trong bài đều **giả định phục vụ học tập**, không phải dữ liệu hoạt động thực tế.

Ví dụ đầu tiên đo thời gian xác nhận hoàn tất của **16 đặt chỗ khác nhau**:

| booking_id | minutes | booking_id | minutes |
|---|---:|---|---:|
| B01 | 6 | B09 | 9 |
| B02 | 7 | B10 | 10 |
| B03 | 8 | B11 | 11 |
| B04 | 9 | B12 | 12 |
| B05 | 10 | B13 | 13 |
| B06 | 11 | B14 | 14 |
| B07 | 12 | B15 | 15 |
| B08 | 13 | B16 | 16 |

Tổng thời gian của 16 đặt chỗ:

\[
6+7+8+9+10+11+12+13+9+10+11+12+13+14+15+16
=176\text{ phút}.
\]

Trung bình quan sát `\bar y=176/16=11` phút.

**Hợp đồng phân tích:**

- **Grain:** một `booking_id` đã hoàn tất; không đếm nhiều lần cập nhật trạng thái như các đặt chỗ độc lập.
- **Đơn vị:** phút; mốc bắt đầu và kết thúc được chuẩn hóa, không trộn đơn vị.
- **Estimand:** `\mu`, trung bình thời gian xác nhận của **quần thể mục tiêu** mà mẫu được giả định đại diện.
- **Giả định mô hình minh họa:** các giá trị `Y_i` độc lập với `Y_i\mid\mu\sim N(\mu,\sigma^2)` và **`\sigma=4` phút là độ lệch chuẩn quần thể đã biết từ một quy trình hiệu chuẩn độc lập**.
- **Không tự suy `\sigma=4` từ 16 dòng:** đây là **giả định đã biết để so sánh hai cách dựng khoảng bằng công thức đơn giản**. Nếu `\sigma` chưa biết, phải ước lượng và dùng phương pháp khác tương ứng.
- **Phạm vi:** chỉ ca đã xác nhận và được đo đầy đủ; muốn suy ra tất cả yêu cầu (bao gồm chưa hoàn tất) phải xem xét censoring/selection.

Giả định phân phối chuẩn cho thời gian không phải chân lý của mọi hệ thống: dữ liệu vận hành thường lệch phải và có phần đuôi. Ví dụ số học chỉ có giá trị **dưới mô hình được chỉ rõ**.

## 3. Confidence interval 95% theo tần suất

### 3.1. Thủ tục khi phương sai quần thể đã biết

Nếu `Y_i\overset{iid}{\sim}N(\mu,\sigma^2)`, `\sigma=4` và `n=16` thì:

\[
\bar Y\sim N\left(\mu,\frac{\sigma^2}{n}\right),
\qquad SE(\bar Y)=\frac4{\sqrt{16}}=1\text{ phút}.
\]

Với hệ số z cho khoảng hai phía 95% `z_{0.975}\approx1{,}96`:

\[
CI_{95\%}(Y)=
\left[\bar Y-1{,}96\frac{\sigma}{\sqrt n};\
\bar Y+1{,}96\frac{\sigma}{\sqrt n}\right].
\]

Thay `\bar y=11`:

\[
CI_{95\%}(y)
=[11-1{,}96;\ 11+1{,}96]
=\boxed{[9{,}04;\ 12{,}96]\text{ phút}}.
\]

**Cách đọc đúng:** Nếu lấy nhiều bộ **16 đơn độc lập** theo cùng quy trình và dựng khoảng theo đúng công thức, khoảng **95% các CI** sẽ chứa giá trị `\mu` cố định, khi mô hình chuẩn với `\sigma` đã biết và thiết kế mẫu đều phù hợp.

**Cách đọc sai:** “Sau khi đã tính được [9,04; 12,96], xác suất frequentist để `\mu` nằm trong khoảng là 95%.” Trong mô hình tần suất, `\mu` là một hằng số; khoảng đã tính hoặc bao phủ hoặc không bao phủ nó. **95% mô tả thủ tục lấy mẫu lặp lại**, không phải xác suất hậu nghiệm của tham số.

### 3.2. CI không phải `mean ± SD`

Dữ liệu có **độ phân tán cá thể** và **bất định của trung bình** khác nhau:

- `\sigma=4` phút là SD quần thể được **giả định đã biết**, mô tả sự khác biệt của một đơn.
- `SE(\bar Y)=1` phút là SD của **trung bình từ 16 đơn** dưới mô hình.
- `CI` dùng **hệ số tới hạn** nhân với SE để tạo quy trình có tính bao phủ mong muốn.

Vì thế `11\pm4` (mean ± SD giả định) không phải CI 95%; `11\pm1` (mean ±1 SE) cũng không phải CI 95%.

### 3.3. Khi nào công thức CI trên không còn phù hợp?

Không dùng z interval `\sigma/\sqrt n` nếu `\sigma` thực ra chưa biết hoặc các đơn không độc lập theo giả định. Trong một mô hình gần chuẩn với phương sai chưa biết, khoảng t có thể phù hợp; với dữ liệu phân cụm, chuỗi thời gian, lấy mẫu có trọng số hoặc có kiểm duyệt phải dùng phương pháp theo thiết kế. Số lượng dòng của bảng **không tự bằng số quan sát độc lập**.

## 4. Credible interval 95% với mô hình Bayesian chuẩn–chuẩn

Cũng từ **đúng 16 kết quả** ở mục 2, ta sử dụng:

**Likelihood:**

\[
Y_i\mid\mu\overset{iid}{\sim}N(\mu,16),
\quad n=16,\quad \bar y=11.
\]

**Prior cho trung bình quần thể:**

\[
\mu\sim N(\mu_0,\tau_0^2)
=N(10,4).
\]

Ở đây `N(10,4)` nghĩa là prior có **trung bình 10 phút**, **phương sai 4 phút²**, tức SD prior 2 phút. Đây là một **prior giả định được công bố trước khi dùng mẫu mới**, không phải phép suy từ 16 quan sát rồi gọi là “prior”.

### 4.1. Quy tắc Bayes

\[
p(\mu\mid y)\propto
p(y\mid\mu)\,p(\mu).
\]

Với prior chuẩn và likelihood chuẩn có phương sai `\sigma^2` đã biết, hậu nghiệm cũng là chuẩn:

\[
\tau_n^2=
\left(\frac1{\tau_0^2}+\frac n{\sigma^2}\right)^{-1},
\]

\[
\mu_n=\tau_n^2
\left(\frac{\mu_0}{\tau_0^2}
+\frac{n\bar y}{\sigma^2}\right).
\]

Thay `\mu_0=10`, `\tau_0^2=4`, `n=16`, `\sigma^2=16`, `\bar y=11`:

\[
\begin{aligned}
\tau_n^2
&=(1/4+16/16)^{-1}
=(0{,}25+1)^{-1}
=\boxed{0{,}8\text{ phút}^2},\\
\mu_n
&=0{,}8(10/4+16\times11/16)\\
&=0{,}8(2{,}5+11)
=\boxed{10{,}8\text{ phút}}.
\end{aligned}
\]

Vậy:

\[
\boxed{\mu\mid y\sim N(10{,}8;\ 0{,}8)}.
\]

**Diễn giải:** Posterior có trung bình 10,8 phút và SD `\sqrt{0{,}8}\approx0{,}8944` phút. Mean hậu nghiệm nằm giữa mean prior 10 và mean mẫu 11 vì kết hợp hai nguồn thông tin theo độ chính xác (**precision** = nghịch đảo phương sai).

### 4.2. Equal-tailed credible interval 95%

Vì posterior đối xứng chuẩn, khoảng phân vị 2,5%–97,5% là:

\[
CrI_{95\%}=
\left[\mu_n-1{,}96\tau_n;\
\mu_n+1{,}96\tau_n\right].
\]

\[
CrI_{95\%}
\approx10{,}8\pm1{,}96\sqrt{0{,}8}
\approx\boxed{[9{,}05;\ 12{,}55]\text{ phút}}.
\]

**Cách đọc đúng theo Bayesian:**

> “**Trong mô hình chuẩn với prior `\mu\sim N(10,4)` và dữ liệu 16 đơn đã nêu**, xác suất hậu nghiệm để **trung bình quần thể `\mu`** nằm trong khoảng từ khoảng **9,05 đến 12,55 phút** là **95%**.”

Đây là một xác suất **có điều kiện theo prior, likelihood và dữ liệu**. Không nên bỏ đoạn điều kiện ấy rồi nói khoảng là “95% sự thật chắc chắn”.

### 4.3. So trực tiếp trên cùng dữ liệu

| Nội dung | Confidence interval | Bayesian credible interval |
|---|---|---|
| Dữ liệu | 16 thời lượng; mean 11, `\sigma=4` giả định đã biết | **Cùng 16 thời lượng**, cùng likelihood `\sigma=4` |
| Thông tin thêm | Không có prior xác suất cho `\mu` | Prior `\mu\sim N(10,2^2)` |
| Trung tâm | `\bar y=11` | `E[\mu\mid y]=10,8` |
| Khoảng hai phía 95% | **[9,04; 12,96] phút** | **[9,05; 12,55] phút** |
| “95%” nói về | **Bao phủ dài hạn của thủ tục** khi lặp lại mẫu dưới mô hình | **Khối lượng xác suất posterior** của `\mu` trong khoảng đã tính |
| Không nói về | Xác suất `\mu` trong CI cố định; khoảng cho đơn mới | Bảo đảm luôn bao phủ theo tần suất; khoảng cho đơn mới |

**Hai khoảng gần nhau không có nghĩa hai khái niệm giống nhau.** Với một prior rất rộng, một số trường hợp chuẩn–chuẩn cho credible interval gần như trùng frequentist z interval; với prior mạnh hoặc mâu thuẫn dữ liệu, chúng có thể khác đáng kể. Khác biệt bắt nguồn từ **mô hình, prior và tiêu chí xác suất**, không phải do bên nào “chính xác tuyệt đối hơn”.

## 5. Phân phối hậu nghiệm thay đổi khi prior thay đổi

Giữ nguyên **likelihood `\bar y=11` và `SE(\bar y)=1`**, so vài lựa chọn prior:

| Prior cho `\mu` | Posterior mean | Posterior variance | Ý nghĩa |
|---|---:|---:|---|
| `N(10,2^2)` | **10,8** | **0,8** | Ví dụ chính: prior vừa phải, kéo mean từ 11 về 10. |
| `N(10,1^2)` | **10,5** | **0,5** | Prior tập trung hơn ở 10 → kéo mạnh hơn. |
| `N(10,10^2)` | **≈10,9901** | **≈0,9901** | Prior rất rộng → posterior gần likelihood từ mẫu. |

Các con số đến từ:

\[
\mu_n=
\frac{\mu_0/\tau_0^2+\bar y/SE(\bar y)^2}
{1/\tau_0^2+1/SE(\bar y)^2},
\qquad
\tau_n^2=
\frac1{1/\tau_0^2+1/SE(\bar y)^2}.
\]

**Không chọn prior làm đẹp kết quả** sau khi đã thấy mean mẫu 11. Prior cần có lý do: hiểu biết trước nghiên cứu, dữ liệu lịch sử **không chồng lấn với mẫu phân tích**, ý kiến chuyên gia được hiệu chuẩn, hoặc cấu trúc mô hình phục vụ tính regularization.

Báo cáo nên kèm một **phân tích độ nhạy prior**: nếu thay các prior có cơ sở hợp lý, kết luận về ngưỡng kinh doanh có đổi hay không. Một posterior hẹp dưới prior cực mạnh không tự chứng minh có nhiều dữ liệu mới.

### Prior không phải “miễn phí”

Nếu dùng **chính 16 đặt chỗ** để chọn prior `N(10,1^2)` rồi lại dùng chúng trong likelihood như dữ liệu mới độc lập, có nguy cơ **đếm bằng chứng hai lần**. Khi có bước ước lượng prior từ dữ liệu, cần dùng mô hình phân cấp/empirical Bayes hoặc quy trình tách dữ liệu và đánh giá phù hợp, đồng thời ghi rõ mức bất định từ việc ước lượng hyperparameter.

## 6. Một ví dụ khác: credible interval cho tỷ lệ chuyển đổi

Trong kinh doanh số, tỷ lệ là KPI thường gặp. Ví dụ này **độc lập** với bộ 16 thời lượng trên: có **60 người dùng đủ điều kiện**, **18 người** hoàn tất ít nhất một đặt chỗ hợp lệ trong cửa sổ theo dõi, mỗi người được đếm **một lần**.

\[
n=60,\qquad x=18,\qquad \hat p=18/60=0{,}30.
\]

Giả định để minh họa: outcome của mỗi người là Bernoulli độc lập với cùng xác suất chuyển đổi `p`. Cần kiểm tra trong dữ liệu thật nếu một người có nhiều phiên hoặc có phân khúc rủi ro khác nhau.

### 6.1. Likelihood và prior Beta

Likelihood:

\[
X\mid p\sim \operatorname{Binomial}(n=60,p).
\]

Chọn prior minh họa:

\[
p\sim\operatorname{Beta}(a=2,b=2).
\]

Prior có mean `a/(a+b)=2/4=0{,}50`, trải rộng tương đối; **không** có nghĩa “đã quan sát đúng 2 thành công/2 thất bại lịch sử”. Hai tham số `a,b` mã hóa mức độ tập trung và hình dạng prior; khi so với likelihood có thể dùng `a+b` như một chỉ dấu gần đúng của **độ mạnh prior**, nhưng không nên xem đó là số người dùng thật.

### 6.2. Posterior Beta–Binomial

Với prior Beta và likelihood Binomial:

\[
p\mid x,n\sim
\operatorname{Beta}(a+x,\ b+n-x).
\]

Thay `a=b=2`, `x=18`, `n-x=42`:

\[
\boxed{p\mid x,n\sim\operatorname{Beta}(20,44)}.
\]

Posterior mean:

\[
E[p\mid x,n]=\frac{20}{20+44}
=\frac{20}{64}=\boxed{0{,}3125=31{,}25\%}.
\]

Ước lượng điểm `31,25%` **khác tỷ lệ mẫu 30%** vì đã kết hợp prior `50%` với dữ liệu mới. Không gọi chênh lệch này là “dữ liệu tự tăng thêm chuyển đổi”: đó là **cách suy luận khác**.

### 6.3. Equal-tailed credible interval 95%

Khoảng phân vị hậu nghiệm:

\[
CrI_{95\%,ET}
=\left[
F^{-1}_{\operatorname{Beta}(20,44)}(0{,}025);\
F^{-1}_{\operatorname{Beta}(20,44)}(0{,}975)
\right].
\]

Hai đầu mút tính bằng `scipy.stats.beta.ppf()` hoặc `R::qbeta()`; đoạn mã đầy đủ ở mục 10–11. Điều chắc chắn theo định nghĩa là **2,5% khối lượng posterior ở mỗi đuôi**, khi phân phối liên tục như trong ví dụ.

### 6.4. So với frequentist Wilson score interval

Cùng `x=18`, `n=60`, tỷ lệ mẫu 30%. Một khoảng tin cậy phổ biến cho tỷ lệ nhị phân là **Wilson score interval**:

\[
\begin{aligned}
z&=1{,}96,\qquad
d=1+\frac{z^2}{n},\\
c&=\frac{\hat p+z^2/(2n)}d,\\
h&=\frac{z}{d}
\sqrt{\frac{\hat p(1-\hat p)}n+\frac{z^2}{4n^2}},\\
CI_{\mathrm{Wilson},95\%}&=[c-h;\ c+h].
\end{aligned}
\]

Thay `\hat p=0,30` và `n=60` cho kết quả xấp xỉ **[19,9%; 42,5%]**. Đây là **confidence interval** cho `p` dưới mô hình nhị thức và phương pháp Wilson, không phải khoảng posterior Beta. Hai cách cho ra những khoảng khác nhau vì **mô hình suy luận và quy tắc tính khác nhau**.

**Không chọn “khoảng nào có lợi cho sản phẩm” sau khi xem kết quả.** Chốt phương pháp, prior và tiêu chí báo cáo trước khi xem dữ liệu chính, hoặc công bố rõ đây là phân tích khám phá/độ nhạy.

### 6.5. Cùng dữ liệu nhưng prior mạnh khác

Nếu một nhóm có bằng chứng lịch sử **tách biệt và phù hợp** dẫn đến prior `\operatorname{Beta}(20,80)` (mean 20%), với cùng `x=18/60`:

\[
p\mid x,n\sim\operatorname{Beta}(38,122),
\qquad E[p\mid x,n]=38/160=\boxed{23{,}75\%}.
\]

Posterior mean giờ gần **prior 20%** hơn vì prior `\operatorname{Beta}(20,80)` mạnh hơn nhiều prior `\operatorname{Beta}(2,2)`. **Không có một credible interval “không phụ thuộc prior” tự động**; prior mang thông tin và giả định, vì thế phải được giải trình và kiểm tra độ nhạy.

## 7. Equal-tailed interval khác highest posterior density interval như thế nào?

Với một phân phối posterior liên tục, có thể có **nhiều khoảng** chứa cùng **95% xác suất**.

### 7.1. Equal-tailed (ETI): 2,5% mỗi phía

\[
CrI_{95\%,ET}=
[q_{0.025},q_{0.975}],
\]

với `q_u` là phân vị hậu nghiệm mức `u`.

- Thuận tiện để báo cáo, nhất quán giữa nhiều phân phối.
- Với phân phối **đối xứng đơn đỉnh** như posterior chuẩn ở mục 4, ETI 95% trùng khoảng HPD 95%.
- Với phân phối **lệch**, khoảng ETI có thể khác khoảng HPD.

### 7.2. Highest posterior density (HPD/HDI)

Với mật độ hậu nghiệm `f(\theta\mid y)`, vùng HPD 95% tập hợp những điểm có mật độ **cao nhất** sao cho tổng khối lượng posterior của vùng là 95%.

- Với phân phối **đơn đỉnh liên tục** và điều kiện thông thường, HPD có thể là khoảng ngắn hơn ETI.
- Với hậu nghiệm **đa đỉnh**, vùng mật độ cao có thể là **hợp của nhiều khoảng rời nhau**, không nhất thiết là một khoảng đơn.
- Vùng HPD phụ thuộc vào **tham số hóa/thước đo mật độ**; sau một phép biến đổi phi tuyến, việc lấy HPD rồi biến đổi đầu mút không phải lúc nào cho HPD trên thang mới.
- Khoảng ETI dựa trên phân vị có tính biến đổi tự nhiên dưới biến đổi **đơn điệu**, với việc xét lại thứ tự đầu mút nếu biến đổi giảm.

**Không có một “credible interval 95% duy nhất” nếu chưa nêu quy tắc**. Trong báo cáo, ghi ETI hay HDI, thang đo (tỷ lệ, log-odds, phần trăm, tiền) và phương pháp ước lượng. Không gọi mọi cặp phân vị posterior là “HPD”.

### 7.3. Khoảng 95% không nói 95% cá thể

Posterior CrI cho `p` nói về **tỷ lệ chuyển đổi quần thể chưa biết** theo mô hình, **không** nói “95% người dùng chuyển đổi” hoặc “95% khách có cùng hành vi”. Khác biệt giữa **bất định về tham số** và **biến thiên kết quả từng người** là điều quan trọng khi giải thích KPI.

## 8. Credible interval, prediction interval và posterior predictive interval

Ba câu hỏi độc lập:

1. **`\mu` (trung bình quần thể) nằm trong khoảng nào?** → credible interval cho `\mu`, hoặc confidence interval nếu dùng cách tiếp cận tần suất.
2. **Một đặt chỗ mới sẽ mất bao lâu?** → posterior predictive interval trong Bayesian, hoặc prediction interval theo mô hình tần suất.
3. **Bao nhiêu phần trăm đặt chỗ vượt ngưỡng 15 phút?** → mô hình **phân phối thời gian cá thể**, không chỉ một khoảng cho `\mu`.

Trong ví dụ chuẩn–chuẩn ở mục 4, posterior:

\[
\mu\mid y\sim N(10{,}8,\ 0{,}8),
\]

và `Y_{\mathrm{new}}\mid\mu\sim N(\mu,16)`. Phân phối dự đoán hậu nghiệm sau khi tích phân qua `\mu`:

\[
Y_{\mathrm{new}}\mid y\sim
N(10{,}8,\ 16+0{,}8)
=N(10{,}8,\ 16{,}8).
\]

Khoảng dự đoán hậu nghiệm hai phía 95%:

\[
10{,}8\pm1{,}96\sqrt{16{,}8}
\approx\boxed{[2{,}77;\ 18{,}83]\text{ phút}}.
\]

So với credible interval cho **mean** là **[9,05; 12,55] phút**, khoảng dự đoán **một đơn mới** rộng hơn nhiều vì bao gồm **biến thiên giữa các đơn** ngoài bất định về mean.

**Giới hạn:** Mô hình chuẩn có thể gán xác suất cho thời gian âm. Nếu mục tiêu là thời gian không âm, đuôi dài hoặc có ca chưa hoàn tất, nên cân nhắc mô hình lognormal/gamma/survival phù hợp và kiểm tra posterior predictive, không lấy kết quả chuẩn minh họa làm SLA sản xuất.

## 9. Bayesian A/B: xác suất vượt một ngưỡng kinh doanh

Đối với quyết định triển khai tính năng, “treatment tốt hơn control bao nhiêu?” thường có ý nghĩa hơn việc chỉ hỏi khoảng của từng nhóm có chồng lấn hay không.

Đây là một **bộ dữ liệu giả định khác**, độc lập với ví dụ `18/60` trước đó:

| Nhóm | Người đủ điều kiện | Người chuyển đổi | Tỷ lệ mẫu |
|---|---:|---:|---:|
| Control | 200 | 40 | **20%** |
| Treatment | 200 | 56 | **28%** |

Định nghĩa hiệu ứng trên thang **tỷ lệ tuyệt đối**:

\[
\Delta=p_T-p_C.
\]

Tỷ lệ quan sát chênh **+8 điểm phần trăm** (28% − 20%). Giả sử **ngưỡng tối thiểu đáng cân nhắc** sau chi phí là **+3 điểm phần trăm**. Cần nêu rõ đây là ngưỡng kinh doanh giả định, được chốt **trước phân tích chính**.

### 9.1. Posterior của từng nhóm

Dùng **hai prior độc lập `\operatorname{Beta}(2,2)`**, với likelihood nhị thức riêng và giả định độc lập giữa hai xác suất nhóm:

\[
\begin{aligned}
p_C\mid y_C&\sim\operatorname{Beta}(2+40,\ 2+160)
=\operatorname{Beta}(42,162),\\
p_T\mid y_T&\sim\operatorname{Beta}(2+56,\ 2+144)
=\operatorname{Beta}(58,146).
\end{aligned}
\]

Posterior mean:

\[
E[p_C\mid y_C]=\frac{42}{204}\approx20{,}59\%,
\]

\[
E[p_T\mid y_T]=\frac{58}{204}\approx28{,}43\%.
\]

Do kỳ vọng tuyến tính:

\[
E[\Delta\mid y]
=E[p_T\mid y]-E[p_C\mid y]
=\frac{16}{204}\approx\boxed{+7{,}84\ \text{điểm phần trăm}}.
\]

**Không** lấy một credible interval của control trừ đầu mút credible interval của treatment để gọi đó là credible interval 95% cho `\Delta`. Hiệu ứng có một **phân phối hậu nghiệm riêng**, cần được tính bằng cách kết hợp hai posterior với cấu trúc phụ thuộc đúng giả định.

### 9.2. Các xác suất hậu nghiệm hữu ích

Sau khi có phân phối `p_T,p_C\mid y`, có thể hỏi:

\[
P(\Delta>0\mid y),\qquad
P(\Delta>0{,}03\mid y),
\]

và khoảng ETI/HDI 95% cho `\Delta`. Hai xác suất này có nghĩa **hậu nghiệm, có điều kiện theo prior và likelihood**, không phải `1-p\text{-value}` từ kiểm định tần suất.

Với posterior Beta, ta có thể **lấy mẫu trực tiếp** bằng `rng.beta()` trong NumPy hoặc `rbeta()` trong R; không bắt buộc dùng MCMC. Kết quả Monte Carlo là **ước lượng số học của posterior probability**, có sai số mô phỏng, không phải kết quả của một randomization permutation test.

### 9.3. Ngưỡng lợi ích và guardrail

Ngay cả khi `P(\Delta>0\mid y)` cao, triển khai vẫn có thể không phù hợp nếu:

- Tỷ lệ hủy tăng, hỗ trợ khách hàng quá tải hoặc độ trễ thanh toán xấu hơn.
- Tác động tập trung vào một phân khúc nhỏ, hoặc có khác biệt lớn theo thị trường.
- Ước lượng đến từ mẫu người dùng không đại diện, dữ liệu chưa đủ cửa sổ hoặc gán phiên bản không đúng.
- Quyết định có chi phí bất đối xứng (tổn thất nếu treatment gây hại lớn hơn lợi ích của một cải thiện nhỏ).

**Posterior probability là đầu vào cho quyết định, không thay thế hàm lợi ích/thiệt hại, guardrail hoặc đánh giá tính nhân quả.**

## 10. Python: tính CI và CrI trên dữ liệu minh họa

Đoạn mã **tự chứa**, sử dụng Python 3, NumPy, pandas và SciPy. Mã xây lại cả hai khoảng cho cùng bộ 16 thời lượng, sau đó phân tích tỷ lệ `18/60` và A/B `40/200` so với `56/200`. Các bộ dữ liệu **độc lập**, không được cộng dồn.

```python
import numpy as np
import pandas as pd
from scipy.stats import beta, norm

# A. Cùng 16 thời lượng: Frequentist z CI vs Bayesian CrI.
minutes = np.array(
    [6, 7, 8, 9, 10, 11, 12, 13,
     9, 10, 11, 12, 13, 14, 15, 16],
    dtype=float,
)
n = len(minutes)
y_bar = minutes.mean()

# Đây là GIẢ ĐỊNH đã biết từ nguồn hiệu chuẩn độc lập.
known_sigma = 4.0
sampling_se = known_sigma / np.sqrt(n)
z_critical = norm.ppf(0.975)

confidence_interval = (
    y_bar - z_critical * sampling_se,
    y_bar + z_critical * sampling_se,
)

# Prior: mu ~ Normal(mu0=10, prior_sd=2).
prior_mean, prior_sd = 10.0, 2.0
prior_variance = prior_sd ** 2
sampling_variance = known_sigma ** 2 / n

posterior_variance = 1.0 / (
    1.0 / prior_variance + 1.0 / sampling_variance
)
posterior_mean = posterior_variance * (
    prior_mean / prior_variance
    + y_bar / sampling_variance
)
posterior_sd = np.sqrt(posterior_variance)

credible_interval = norm.ppf(
    [0.025, 0.975],
    loc=posterior_mean,
    scale=posterior_sd,
)
predictive_interval = norm.ppf(
    [0.025, 0.975],
    loc=posterior_mean,
    scale=np.sqrt(known_sigma ** 2 + posterior_variance),
)

assert n == 16
assert np.isclose(minutes.sum(), 176.0)
assert np.isclose(y_bar, 11.0)
assert np.allclose(confidence_interval, [9.04, 12.96], atol=0.01)
assert np.isclose(posterior_mean, 10.8)
assert np.isclose(posterior_variance, 0.8)
assert np.allclose(credible_interval, [9.05, 12.55], atol=0.01)
assert np.allclose(predictive_interval, [2.77, 18.83], atol=0.02)

print("Frequentist 95% CI for mean:", confidence_interval)
print("Bayesian 95% CrI for mean:", credible_interval)
print("Bayesian 95% posterior predictive interval:", predictive_interval)

# B. Tỷ lệ chuyển đổi minh họa 18/60 và prior Beta(2,2).
x, n_users = 18, 60
a0, b0 = 2, 2
post_a = a0 + x
post_b = b0 + n_users - x

posterior_rate_mean = post_a / (post_a + post_b)
rate_credible_eti = beta.ppf(
    [0.025, 0.975], a=post_a, b=post_b
)

# Wilson frequentist CI cho cùng tỷ lệ quan sát.
p_hat = x / n_users
z = norm.ppf(0.975)
denom = 1 + z * z / n_users
center = (p_hat + z * z / (2 * n_users)) / denom
half_width = (
    z / denom
    * np.sqrt(p_hat * (1 - p_hat) / n_users
              + z * z / (4 * n_users ** 2))
)
rate_confidence_wilson = (
    center - half_width,
    center + half_width,
)

assert (post_a, post_b) == (20, 44)
assert np.isclose(posterior_rate_mean, 0.3125)
assert np.allclose(
    rate_confidence_wilson, [0.199, 0.425], atol=0.002
)

print("Conversion sample rate:", p_hat)
print("Beta posterior mean:", posterior_rate_mean)
print("Beta 95% equal-tailed credible interval:", rate_credible_eti)
print("Wilson 95% confidence interval:", rate_confidence_wilson)

# C. A/B riêng: 40/200 control, 56/200 treatment.
control_a, control_b = 2 + 40, 2 + (200 - 40)
treat_a, treat_b = 2 + 56, 2 + (200 - 56)

rng = np.random.default_rng(2026)
draws = 100_000
p_c_draws = rng.beta(control_a, control_b, size=draws)
p_t_draws = rng.beta(treat_a, treat_b, size=draws)

delta_draws = p_t_draws - p_c_draws
delta_mean_theory = (
    treat_a / (treat_a + treat_b)
    - control_a / (control_a + control_b)
)

p_positive = np.mean(delta_draws > 0)
p_above_business_threshold = np.mean(delta_draws > 0.03)
delta_eti = np.quantile(delta_draws, [0.025, 0.975])

assert (control_a, control_b) == (42, 162)
assert (treat_a, treat_b) == (58, 146)
assert np.isclose(delta_mean_theory, 16 / 204)
assert np.isclose(delta_draws.mean(), delta_mean_theory, atol=0.003)

print("Posterior mean lift:", delta_mean_theory)
print("P(lift > 0 | data, model):", p_positive)
print("P(lift > 3pp | data, model):", p_above_business_threshold)
print("95% posterior ETI for absolute lift:", delta_eti)
```

**Những điểm cần nhớ khi đọc mã:**

- `norm.ppf()` lấy phân vị; dưới mô hình chuẩn đã cho, CI và CrI có cùng **hệ số 1,96** nhưng trung tâm và độ phân tán khác vì Bayesian đưa prior vào.
- `beta.ppf()` trả **phân vị posterior Beta**, không phải confidence interval frequentist.
- Wilson được tính từ **tỷ lệ mẫu và cỡ mẫu** theo công thức riêng; không dùng prior Beta.
- Với hai nhóm A/B, `delta_draws` là **hiệu của hai lần rút posterior độc lập theo mô hình**, không phải xáo nhãn người dùng hoặc tạo thêm giao dịch.
- `0.03` là **3 điểm phần trăm trên thang xác suất [0,1]**, không phải 3% tương đối.
- Các `assert` xác nhận phép tính và cấu trúc ví dụ; **không** kiểm tra được các giả định thật về ngẫu nhiên hóa, tính đại diện hay khả năng triển khai.

### 10.1. Kiểm tra tính bền vững với prior trong Python

```python
# Cùng dữ liệu 18/60, so prior Beta(2,2) và Beta(20,80).
priors = [(2, 2), (20, 80)]
sensitivity_rows = []

for a_prior, b_prior in priors:
    a_post = a_prior + 18
    b_post = b_prior + 42
    interval = beta.ppf([0.025, 0.975], a_post, b_post)
    sensitivity_rows.append({
        "prior": f"Beta({a_prior},{b_prior})",
        "posterior_mean": a_post / (a_post + b_post),
        "eti_low": interval[0],
        "eti_high": interval[1],
    })

sensitivity = pd.DataFrame(sensitivity_rows)
assert np.isclose(sensitivity.loc[0, "posterior_mean"], 0.3125)
assert np.isclose(sensitivity.loc[1, "posterior_mean"], 0.2375)
print(sensitivity)
```

Nếu hai prior **đều có lý do nghiệp vụ** mà đưa đến khuyến nghị khác nhau, đó là thông tin bắt buộc báo cáo, không phải lỗi cần che bằng việc chỉ chọn một prior.

## 11. R: dựng credible interval và confidence interval tương ứng

Ví dụ sau dùng R cơ bản (gói `stats` có sẵn), giữ nguyên các bộ dữ liệu và giả định ở mục trước.

```r
# A. Mean của 16 thời lượng.
minutes <- c(6, 7, 8, 9, 10, 11, 12, 13,
             9, 10, 11, 12, 13, 14, 15, 16)

n <- length(minutes)
y_bar <- mean(minutes)
sigma_known <- 4
z <- qnorm(0.975)

ci_freq <- y_bar + c(-1, 1) * z * sigma_known / sqrt(n)

prior_mean <- 10
prior_var <- 2^2
sample_mean_var <- sigma_known^2 / n

posterior_var <- 1 / (1 / prior_var + 1 / sample_mean_var)
posterior_mean <- posterior_var *
  (prior_mean / prior_var + y_bar / sample_mean_var)

cri_bayes <- qnorm(
  c(0.025, 0.975),
  mean = posterior_mean,
  sd = sqrt(posterior_var)
)

predictive_interval <- qnorm(
  c(0.025, 0.975),
  mean = posterior_mean,
  sd = sqrt(sigma_known^2 + posterior_var)
)

stopifnot(
  n == 16L,
  sum(minutes) == 176,
  isTRUE(all.equal(y_bar, 11)),
  isTRUE(all.equal(posterior_mean, 10.8)),
  isTRUE(all.equal(posterior_var, 0.8)),
  abs(ci_freq[[1]] - 9.04) < 0.01,
  abs(cri_bayes[[1]] - 9.05) < 0.01
)

print(list(
  ci_frequentist_95 = ci_freq,
  cri_bayesian_95 = cri_bayes,
  posterior_predictive_95 = predictive_interval
))

# B. Beta-Binomial: 18/60; prior Beta(2,2).
a_post <- 2 + 18
b_post <- 2 + (60 - 18)

rate_cri <- qbeta(c(0.025, 0.975), a_post, b_post)
rate_posterior_mean <- a_post / (a_post + b_post)

# prop.test(correct=FALSE) cho score/Wilson-style interval
# của một tỷ lệ trong thiết lập nhị thức thông dụng.
rate_ci <- prop.test(
  x = 18, n = 60, correct = FALSE,
  conf.level = 0.95
)$conf.int

stopifnot(
  a_post == 20, b_post == 44,
  isTRUE(all.equal(rate_posterior_mean, 0.3125))
)

print(list(
  posterior_mean = rate_posterior_mean,
  equal_tailed_credible_interval = rate_cri,
  score_confidence_interval = rate_ci
))

# C. A/B riêng: control 40/200, treatment 56/200.
set.seed(2026)
B <- 100000L
control_draws <- rbeta(B, shape1 = 42, shape2 = 162)
treatment_draws <- rbeta(B, shape1 = 58, shape2 = 146)

delta_draws <- treatment_draws - control_draws
delta_mean_theory <- 58 / 204 - 42 / 204

stopifnot(
  abs(mean(delta_draws) - delta_mean_theory) < 0.003
)

print(list(
  posterior_mean_lift = delta_mean_theory,
  prob_lift_positive = mean(delta_draws > 0),
  prob_lift_over_3pp = mean(delta_draws > 0.03),
  equal_tailed_credible_interval =
    quantile(delta_draws, c(0.025, 0.975))
))
```

**Lưu ý:** `prop.test()` của R và Wilson thủ công dùng quy tắc score phù hợp trong trường hợp nhị thức một tỷ lệ với `correct = FALSE`; các lựa chọn khác như hiệu chỉnh liên tục, kiểm định chính xác hay khi so hai nhóm có thể cho khoảng khác. Không đòi R và Python cho **cùng chuỗi rút Monte Carlo** chỉ vì cùng seed: hai môi trường có bộ sinh số khác nhau; hãy đối chiếu định nghĩa posterior và sai số mô phỏng.

## 12. Tại sao Bayesian CrI không tự có frequentist coverage 95%?

Hai tiêu chí tính đúng ở **hai hệ quy chiếu xác suất**:

- **Bayesian:** Với dữ liệu `y` và mô hình đã chọn, vùng `C(y)` được xây để `P(\theta\in C(y)\mid y)=0{,}95`.
- **Frequentist:** Với từng tham số thật **cố định `\theta`**, xác suất trên các mẫu tương lai `Y` để `\theta\in C(Y)` đạt mục tiêu 95% theo thiết kế.

Một CrI có thể có tính **bao phủ frequentist tốt, kém hoặc không đồng đều** theo từng `\theta`. Chẳng hạn, prior rất tập trung quanh 10 có thể kéo khoảng về 10; khi `\mu` thật cách xa 10, CrI có thể **ít bao phủ** hơn 95% trên các mẫu lặp với tham số thật đó.

Có một kết quả quan trọng để phân biệt: nếu **prior và mô hình sinh dữ liệu thực sự được dùng để sinh cả tham số và dữ liệu**, thì một CrI 95% chuẩn theo posterior có tính chất **bao phủ trung bình theo prior predictive**:

\[
P_{\theta\sim\pi,\;Y\sim p(\cdot\mid\theta)}
\bigl(\theta\in C(Y)\bigr)=0{,}95.
\]

Tính chất **trung bình theo prior** này không có nghĩa CrI bao phủ 95% **với mọi giá trị tham số cố định**. Vì vậy, khi yêu cầu nghiệp vụ hoặc quy định đòi kiểm soát lỗi tần suất, cần **đánh giá operating characteristics** của toàn bộ quy trình Bayesian, ví dụ bằng mô phỏng trên dải tham số liên quan.

### 12.1. Cách hai loại khoảng có thể trùng nhau

Trong mô hình chuẩn với `\sigma` đã biết và một prior gần như phẳng cho mean, CrI hai phía có thể rất gần hoặc trùng z CI. Điều này **không** biến mọi CrI thành CI có bao phủ danh nghĩa cho từng `\theta`, và cũng không làm hai định nghĩa xác suất giống nhau. Khi mô hình lệch, prior mạnh, cỡ mẫu nhỏ hoặc tham số có biên (tỷ lệ 0–1), hai khoảng thường khác.

## 13. Những rủi ro phân tích mà cả hai khoảng đều không tự sửa được

| Rủi ro | Điều xảy ra | Việc cần làm |
|---|---|---|
| **Sai đơn vị quan sát** | Một người có 20 phiên bị xem như 20 người độc lập; khoảng có thể hẹp giả. | Gắn đúng grain người được gán; mô hình phụ thuộc/cluster phù hợp. |
| **Selection bias** | Chỉ lấy đơn thành công để suy về toàn bộ đơn; posterior và CI đều suy sai quần thể. | Xác định quần thể đích, kiểm tra loại trừ, dữ liệu chưa hoàn tất và missingness. |
| **Sai mô hình likelihood** | Bernoulli IID dù người dùng thuộc nhiều cohort với tỷ lệ khác nhau, hoặc Normal cho dữ liệu rất lệch. | Kiểm tra fit, phân tầng/hierarchical, posterior predictive checks hoặc phương pháp thích hợp. |
| **Prior từ dữ liệu hiện tại mà không tính lại bất định** | Đếm cùng thông tin hai lần, CrI có thể quá tập trung. | Công bố cách dựng prior, data splitting hoặc mô hình hierarchical/empirical Bayes đúng. |
| **Đổi prior sau khi xem dấu kết quả** | Kết quả và xác suất hậu nghiệm bị chọn lọc theo mục tiêu mong muốn. | Chốt quy tắc trước hoặc công bố rõ sensitivity/exploratory analysis. |
| **Số cụm rất ít** | Có hàng nghìn giao dịch nhưng chỉ vài thành phố được randomize. | Mô hình và đánh giá bất định theo **đơn vị gán**, không theo số dòng. |
| **Sai cửa sổ đo** | Treatment có thời gian theo dõi dài hơn control, hoặc kết quả đến muộn. | Chuẩn hóa mốc gán, kỳ đo, timezone, độ đầy đủ theo nhóm. |
| **Attrition khác nhau** | Người rời thử nghiệm có xác suất chuyển đổi khác, gây lệch kết quả. | Theo dõi dropout và mô hình missingness hoặc sensitivity analysis. |
| **Nhiều chỉ số/phân khúc** | Chỉ công bố phân khúc có posterior probability cao hoặc p nhỏ. | Chốt metric chính, công bố nhiều phép phân tích và đánh giá chọn lọc. |
| **Dừng nghiên cứu khi vừa đạt ngưỡng** | Operating characteristics có thể khác dự kiến, nhất là khi thiết kế có thích ứng. | Mô tả quy tắc dừng, mô phỏng đầy đủ quy trình, kiểm soát rủi ro quyết định. |
| **Prior phi thực tế** | Prior mạnh “lấn át” dữ liệu, posterior hẹp và lệch mục tiêu. | Prior predictive check, sensitivity, thảo luận chuyên gia và nguồn prior. |
| **Guardrail bị bỏ qua** | Tăng tỷ lệ chuyển đổi nhưng hủy/complaint/cost cũng tăng. | Quy định đồng thời KPI chính, guardrail và hàm lợi ích/thiệt hại. |

### 13.1. Dừng sớm: cần phân biệt suy luận posterior và quy tắc vận hành

Trong một số mô hình Bayesian với prior được xác định trước và quy tắc lấy mẫu *ignorable* theo likelihood, việc dừng dựa vào dữ liệu không nhất thiết làm thay đổi posterior cho tham số khi đã điều kiện theo dữ liệu quan sát. Nhưng **không được diễn giải thành “Bayesian dừng lúc nào cũng an toàn”**:

- Chọn prior, metric hoặc phân khúc sau khi nhìn kết quả có thể làm báo cáo mất tính minh bạch và hiệu chuẩn.
- Một quy tắc chọn mẫu/dừng liên quan thông tin chưa mô hình hóa có thể **không ignorable**.
- Xác suất **ra quyết định sai trên nhiều thử nghiệm** và frequentist coverage của các khoảng sau dừng có thể thay đổi.
- Nếu doanh nghiệp muốn kiểm soát tỉ lệ false launch hoặc false claim, cần **mô phỏng toàn bộ chính sách ra quyết định**, gồm thời điểm xem và dừng.

Nói rõ câu hỏi cần giải: “posterior cho tham số dưới mô hình là gì?” **khác** “nếu chạy chính sách này ở hàng trăm sản phẩm, bao nhiêu lần sẽ triển khai nhầm?”.

### 13.2. Khi hậu nghiệm có nhiều tham số

Trong mô hình phân cấp, posterior của một tham số cấp nhóm có thể phụ thuộc **hyperparameter**, prior phân cấp và các nhóm khác. CrI cần lấy từ **phân phối hậu nghiệm đã tích phân bất định của các tham số liên quan**, thay vì cố định mọi hyperparameter tại ước lượng điểm rồi coi như đã tính đủ bất định.

Với mô hình MCMC, phải kiểm tra **hội tụ, effective sample size, trace, R-hat, posterior predictive fit** và độ nhạy; một bộ mẫu posterior chưa hội tụ có thể cho khoảng trông ổn định nhưng sai. Các ví dụ Beta/Normal liên hợp của bài này **không cần MCMC**, nên không được gắn nhãn MCMC cho `rng.beta` hoặc `rbeta`.

## 14. Định nghĩa, diễn giải và kiểm tra: bảng lỗi thường gặp

| Phát biểu dễ nghe | Vấn đề | Cách nói phù hợp hơn |
|---|---|---|
| “CI 95% nghĩa là 95% khả năng `\theta` nằm trong khoảng đã tính.” | Không phải diễn giải frequentist chuẩn của CI. | “Thủ tục có bao phủ dài hạn 95% khi giả định phù hợp.” |
| “CrI 95% nghĩa là 95% khả năng mô hình chắc chắn đúng.” | CrI **điều kiện theo mô hình**, không đánh giá xác suất toàn bộ mô hình đúng. | “Theo prior và likelihood đã nêu, 95% khối lượng posterior của `\theta` nằm trong khoảng.” |
| “Bayesian luôn tốt hơn frequentist vì có xác suất trực tiếp.” | Phụ thuộc mục tiêu, prior, likelihood, sai lệch đo và tiêu chí kiểm soát rủi ro. | Chọn phương pháp theo estimand và quyết định; kiểm tra assumptions/operating characteristics. |
| “CrI hẹp hơn nên số liệu chắc chắn hơn.” | Prior mạnh có thể làm CrI hẹp nhưng mô hình/prior sai. | Báo prior, sensitivity và lượng dữ liệu mới. |
| “P-value 0,03 nghĩa là xác suất treatment có lợi là 97%.” | P-value không phải xác suất posterior của hiệu ứng. | Dùng posterior để tính `P(\Delta>0\mid y)` nếu cần câu hỏi Bayesian; hoặc diễn giải p đúng dưới null. |
| “Hai CrI 95% của các nhóm không chồng lấn thì mới có khác biệt.” | Quy tắc giao khoảng riêng **không thay thế** khoảng/phân phối của hiệu số. | Xây posterior cho `\Delta=p_T-p_C` và báo xác suất/CrI của `\Delta`. |
| “Khoảng 95% cho mean chứa 95% khách.” | Mean là tham số; kết quả từng khách có biến thiên riêng. | Dùng posterior predictive, prediction interval hoặc phân vị theo mục tiêu. |
| “HPD luôn là hai phân vị 2,5%/97,5%.” | Không đúng với posterior lệch/đa đỉnh. | Chỉ rõ ETI hoặc HPD và cách tính. |
| “Tăng draws từ 10.000 lên 1 triệu làm posterior chính xác theo dữ liệu hơn.” | Tăng draws giảm lỗi Monte Carlo, **không tăng cỡ mẫu nghiên cứu** và không sửa prior/likelihood. | Tách sai số mô phỏng khỏi bất định thống kê. |
| “Có 95% CrI thì CI 95% cũng phải bao phủ 95% cho từng `\theta`.” | Credible mass và frequentist fixed-parameter coverage khác nhau. | Kiểm tra frequentist coverage bằng mô phỏng theo từng tham số nếu cần. |
| “CrI cho tỷ lệ 25%–35% nghĩa là tỉ lệ sẽ luôn trong vùng này tháng tới.” | Tham số kỳ hiện tại có thể khác tham số kỳ tương lai; còn uncertainty của thay đổi theo thời gian. | Dự báo tỷ lệ tương lai cần mô hình thời gian và posterior predictive phù hợp. |
| “Sử dụng Bayesian nên có thể xem dashboard và đổi luật dừng tùy ý.” | Quy trình ra quyết định, chọn lọc và kiểm soát rủi ro có thể sai. | Thiết kế quy tắc dừng và đánh giá toàn chính sách. |

## 15. Quy trình xây báo cáo interval phục vụ kinh doanh

Một đoạn báo cáo tốt **tách dữ liệu, mô hình, độ bất định và hành động**.

### 15.1. Quy trình trước khi tính

```text
A. CÂU HỎI / QUYẾT ĐỊNH
- Mục tiêu: ước lượng trung bình, tỷ lệ, chênh lệch hay phân vị?
- Ngưỡng lợi ích tối thiểu / chi phí / guardrail có định nghĩa trước không?

B. QUẦN THỂ / DỮ LIỆU
- Grain và khóa duy nhất:
- Điều kiện đủ tiêu chuẩn, mốc thời gian, cửa sổ đo:
- Missing outcome, retry, join nhân dòng, timezone, đơn vị:
- Cơ chế ngẫu nhiên hóa/lấy mẫu, có cluster hay tự tương quan?

C. BAYESIAN (nếu chọn)
- Likelihood và giả định độc lập/overdispersion:
- Prior nào, nguồn prior và lý do? Dữ liệu lịch sử có trùng không?
- Posterior cho tham số/hiệu ứng nào?
- Khoảng ETI hay HPD, trên thang đo nào?
- Prior sensitivity và posterior predictive diagnostics:
- Nếu sampling/MCMC: draws, hội tụ, ESS, MC error:

D. FREQUENTIST (nếu chọn)
- Estimand và thủ tục CI nào (z, t, Wilson, score, bootstrap...)?
- Điều kiện của coverage, mức CI, một hay hai phía:
- Cấu trúc phương sai theo cluster, trọng số, kỳ đo:
- Có multiple testing hoặc sequential design không?

E. BÁO CÁO / RA QUYẾT ĐỊNH
- Ước lượng điểm, interval và đơn vị:
- Ý nghĩa đúng của 95% (posterior vs coverage):
- Xác suất vượt ngưỡng kinh doanh (nếu Bayesian) và loss/guardrail:
- Những giới hạn chưa xử lý, cách theo dõi và người chịu trách nhiệm:
```

### 15.2. Ví dụ báo cáo ngắn: thời gian xác nhận

> “Trên **16 đặt chỗ giả định**, thời gian xác nhận trung bình mẫu là **11 phút**. Với mô hình `Y_i\sim N(\mu,4^2)` độc lập và giả định SD quần thể **đã biết bằng 4 phút**, **confidence interval 95%** theo z cho mean là **9,04–12,96 phút**; 95% mô tả mức bao phủ của **thủ tục lấy mẫu lặp lại**. Nếu bổ sung prior `\mu\sim N(10,2^2)`, **Bayesian credible interval 95%** cho mean là **9,05–12,55 phút**; theo mô hình và prior này, có 95% xác suất posterior `\mu` nằm trong khoảng đó. Hai khoảng trả lời cùng mục tiêu tham số nhưng dùng **hai diễn giải xác suất khác nhau**.”

### 15.3. Ví dụ báo cáo ngắn: A/B

> “Trong ví dụ A/B riêng với **40/200** người control và **56/200** treatment chuyển đổi, chênh lệch quan sát là **+8 điểm phần trăm**. Với prior độc lập `Beta(2,2)` cho hai tỷ lệ và likelihood nhị thức độc lập, posterior mean của chênh lệch là khoảng **+7,84 điểm phần trăm**. Báo cáo Bayesian nên kèm **CrI của chênh lệch**, `P(\Delta>0\mid dữ liệu, mô hình)`, `P(\Delta>+3\ \text{điểm phần trăm}\mid dữ liệu, mô hình)` từ đoạn mã đã định, cùng phân tích độ nhạy prior. Các xác suất này không chứng minh tác động nhân quả khi ngẫu nhiên hóa, KPI hoặc dữ liệu không đạt yêu cầu; quyết định triển khai còn phụ thuộc guardrail và chi phí.”

Không điền **xác suất cụ thể** khi chưa tính hoặc kiểm tra các mẫu posterior trên dữ liệu chính; mã ở mục 10–11 chỉ minh họa cách tính từ số liệu giả định.

## 16. Bài tập tự kiểm tra

Các bài dùng **ba bộ ví dụ riêng biệt**: 16 thời lượng, tỷ lệ 18/60 và A/B 40/200–56/200. Không cộng dồn các bộ dữ liệu này.

**Bài 1 — Diễn giải 95%.** Viết một câu đúng cho CI 95% tần suất và một câu đúng cho CrI 95% Bayesian, cả hai cùng nhắm tới trung bình thời gian xác nhận.

**Bài 2 — Tính z CI.** Với `n=16`, `\bar y=11` phút, `\sigma=4` phút **đã biết**, tính frequentist z CI hai phía 95%. Mức 95% đang gắn với yếu tố ngẫu nhiên nào?

**Bài 3 — Posterior chuẩn.** Prior `\mu\sim N(10,2^2)`, dữ liệu n=16, mean=11, `\sigma=4`. Tính posterior variance, posterior mean và khoảng ETI 95%.

**Bài 4 — Prior mạnh/yếu.** Với cùng dữ liệu ở bài 3, nếu đổi prior `N(10,1^2)` thì posterior mean là bao nhiêu? Nếu chọn prior sau khi đã thấy mẫu, rủi ro gì có thể xảy ra?

**Bài 5 — Tỷ lệ nhị thức.** Có `x=18` thành công trong `n=60` người, prior `Beta(2,2)`. Viết posterior và posterior mean. Vì sao posterior mean không nhất thiết bằng tỷ lệ mẫu 30%?

**Bài 6 — Wilson và Beta.** Với cùng 18/60, hai đầu mút credible ETI được tính bằng hàm nào trong Python/R? Khoảng Wilson trong bài xấp xỉ bao nhiêu? Vì sao không được gọi Wilson là CrI?

**Bài 7 — ETI so với HPD.** Với posterior lệch hoặc đa đỉnh, hai loại vùng 95% có giống nhau không? Khi nào chúng trùng nhau trong ví dụ của bài?

**Bài 8 — Khoảng cho đơn mới.** Trong mô hình chuẩn, posterior mean `10,8` và variance `0,8` cho `\mu`, nhưng một đơn mới có noise variance `16`. Viết phân phối posterior predictive và so độ rộng với CrI của mean.

**Bài 9 — Hai nhóm A/B.** Control 40/200, treatment 56/200, prior độc lập `Beta(2,2)`. Tính posterior Beta của mỗi nhóm và posterior mean của `\Delta=p_T-p_C`. Vì sao không thể trừ hai CrI riêng để ra CrI của hiệu số?

**Bài 10 — Ngưỡng triển khai.** Hãy nêu hai xác suất posterior liên quan một quyết định yêu cầu chênh lệch tăng ít nhất **+3 điểm phần trăm**. Vì sao vẫn phải xem guardrail và chi phí?

**Bài 11 — Frequentist coverage.** CrI Bayesian 95% có tự bảo đảm bao phủ 95% khi cố định `\mu` thật ở mọi giá trị và lấy mẫu lặp không? Giải thích khác biệt giữa average prior-predictive coverage và coverage tại một tham số cố định.

**Bài 12 — Chất lượng dữ liệu.** Nếu dữ liệu chỉ có các đặt chỗ đã xác nhận thành công và thiếu những đơn chậm, cả CI và CrI có tự sửa thiên lệch không? Nêu hai bước cần làm trước khi công bố.

**Bài 13 — Kiểm tra prior.** Một prior rất tập trung làm CrI hẹp. Nêu hai kiểm tra phải làm trước khi trình bày kết quả là “đủ chắc chắn”.

**Bài 14 — Posterior draws.** Tăng từ 10.000 lên 1.000.000 mẫu `rbeta()` có làm số người dùng nghiên cứu tăng hoặc sửa mô hình sai không? Nó cải thiện điều gì?

<details>
<summary>Gợi ý tự đối chiếu</summary>

- **Bài 1:** CI tần suất: “Thủ tục sẽ bao phủ mean quần thể ở khoảng 95% lần lấy mẫu lặp lại khi giả định đúng.” CrI: “Theo prior, likelihood và dữ liệu đã quan sát, 95% xác suất posterior của mean nằm trong khoảng CrI.”
- **Bài 2:** `SE=4/\sqrt{16}=1`; CI `11\pm1,96\times1=[9,04;12,96]` phút. Mức 95% gắn với **các mẫu/khoảng ngẫu nhiên trước khi quan sát**, không phải xác suất hậu nghiệm của mean.
- **Bài 3:** Posterior precision `1/4+16/16=1,25` ⇒ variance `0,8`, mean `0,8(10/4+11)=10,8`; CrI `10,8\pm1,96\sqrt{0,8}\approx[9,05;12,55]` phút.
- **Bài 4:** Prior variance `1`, data mean variance `1` ⇒ posterior mean `(10+11)/2=10,5` phút. Đổi prior sau xem dữ liệu có thể chọn lọc kết luận hoặc dùng dữ liệu hai lần mà không tính đủ bất định.
- **Bài 5:** Posterior `Beta(20,44)`, mean `20/64=31,25\%`. Posterior kết hợp prior 50% và dữ liệu mới 30% theo trọng số độ chính xác của mô hình.
- **Bài 6:** `scipy.stats.beta.ppf` / `qbeta` lấy hai phân vị posterior. Wilson xấp xỉ **[19,9%;42,5%]** là **confidence interval** theo thủ tục score, không dùng prior Beta.
- **Bài 7:** Không nhất thiết giống. Với phân phối chuẩn **đối xứng đơn đỉnh** ở mục 4, ETI và HPD 95% trùng nhau; với phân phối lệch/đa đỉnh có thể khác hoặc HPD gồm nhiều phần rời.
- **Bài 8:** `Y_{new}\mid y\sim N(10,8;\ 16,8)`, predictive 95% khoảng **[2,77;18,83]** phút, rộng hơn CrI mean **[9,05;12,55]** vì bao gồm biến thiên cá thể.
- **Bài 9:** `p_C\mid y\sim Beta(42,162)` và `p_T\mid y\sim Beta(58,146)`; mean lift `58/204-42/204=16/204\approx+7,84` điểm phần trăm. Muốn khoảng cho hiệu số phải dùng **posterior của hiệu số**, không trừ riêng các đầu mút 95% của từng nhóm.
- **Bài 10:** `P(\Delta>0\mid y)` và `P(\Delta>0,03\mid y)`. Posterior probability là đầu vào; triển khai còn cần đánh giá rủi ro hủy, chi phí, tình trạng dữ liệu và tính nhân quả.
- **Bài 11:** **Không tự động.** CrI 95% là posterior mass 95%; frequentist coverage cho từng tham số cố định phải kiểm tra riêng. Average coverage theo prior predictive có thể 95% nếu prior/mô hình đúng, nhưng không đồng đều ở mọi giá trị tham số.
- **Bài 12:** **Không.** Cả hai có thể suy về mẫu hoàn tất bị chọn lọc. Cần xác định quần thể/censoring, kiểm tra dữ liệu thiếu theo nhóm và thiết kế xử lý phù hợp.
- **Bài 13:** Kiểm tra **nguồn prior có độc lập/đáng tin không**, **độ nhạy kết luận với prior thay thế**, và posterior predictive fit nếu có thể. CrI hẹp không tự chứng minh ít bias.
- **Bài 14:** Không tăng số người dùng hay sửa model. Nhiều draws làm giảm **sai số Monte Carlo** khi ước lượng phân vị và xác suất posterior, nhưng không thay đổi lượng thông tin thực tế.

</details>

## Ghi nhớ

- **Credible interval** có **xác suất posterior** xác định cho tham số **có điều kiện theo prior, likelihood và dữ liệu**; **confidence interval** có **bảo đảm bao phủ dài hạn của thủ tục** trong điều kiện thích hợp.
- Hai khoảng có thể gần nhau hoặc trùng nhau **về số học** nhưng không vì thế đồng nhất ý nghĩa xác suất.
- Cần ghi rõ **estimand, mô hình, prior, mức tin cậy/tín nhiệm, quy tắc ETI/HPD, đơn vị và giả định**.
- **CrI cho một tham số khác posterior predictive interval cho quan sát mới**. Đừng dùng CI/CrI mean để tuyên bố khoảng chứa 95% khách.
- **Prior có sức ảnh hưởng**, nhất là với cỡ mẫu nhỏ; phải báo nguồn prior và độ nhạy, tránh chọn prior sau khi thấy kết quả.
- **CrI 95% không tự bảo đảm frequentist coverage 95% cho từng tham số cố định**; cả hai loại khoảng cũng không tự sửa dữ liệu bị chọn lọc, sai grain, thiếu outcome hoặc sai mô hình.
- Một báo cáo có căn cứ nên trình bày **ước lượng điểm, khoảng, cách diễn giải đúng, xác suất vượt ngưỡng kinh doanh khi phù hợp, guardrail và giới hạn dữ liệu** — không chỉ một khoảng “đẹp”.

