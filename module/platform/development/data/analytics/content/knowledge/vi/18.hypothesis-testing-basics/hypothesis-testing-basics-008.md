# Báo cáo effect size, khoảng tin cậy và ý nghĩa thực tế

## Mục tiêu học tập

Một nhóm phân tích chạy thử nghiệm A/B và báo: **“p-value = 0,035, biến thể B thắng.”** Kết luận này còn thiếu những thông tin quan trọng: B giúp tỷ lệ đặt thuê tăng **bao nhiêu**, hiệu quả có thể dao động trong **khoảng nào**, mức tăng đó có đủ bù **chi phí triển khai**, và có chỉ số an toàn nào xấu đi không?

Trong chương **Kiểm định giả thuyết cơ bản**, một báo cáo tốt không dừng ở việc đối chiếu `p < 0,05`. Cần trình bày đồng thời **effect size (độ lớn hiệu ứng)**, **confidence interval (khoảng tin cậy)** và **practical significance (ý nghĩa thực tế)** theo mục tiêu kinh doanh đã đặt ra.

Sau bài học, bạn có thể:

1. Phân biệt **ước lượng điểm**, **độ lớn hiệu ứng tuyệt đối/tương đối**, **p-value**, **khoảng tin cậy**, **ngưỡng hiệu quả tối thiểu có ý nghĩa** và **quyết định kinh doanh**.
2. Tính **risk difference/absolute lift**, **risk ratio/relative lift** và **odds ratio** cho một kết quả nhị phân; tránh nhầm **điểm phần trăm** với **phần trăm tăng tương đối**.
3. Tạo và diễn giải **CI 95% cho chênh lệch tỷ lệ**, phân biệt phương pháp Wald minh họa với các khoảng phù hợp hơn cho mẫu nhỏ/tỷ lệ sát biên.
4. Hiểu vì sao **p-value nhỏ không bảo đảm hiệu quả kinh tế lớn**, và **p-value lớn không chứng minh hai phương án tương đương**.
5. Đánh giá CI theo hai mốc khác nhau: **mốc không hiệu ứng `0`** và **ngưỡng hiệu quả kinh doanh tối thiểu `\delta_{\min}`**.
6. Viết báo cáo từ một thử nghiệm giả định với **Python/pandas** hoặc **R**, bao gồm mẫu số, phương pháp, điều kiện suy luận, rủi ro và bước tiếp theo.

Nội dung gắn với **DATA_ANALYTICS**: chuyển câu hỏi kinh doanh thành kế hoạch phân tích, dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ. **Số liệu và chi phí trong bài hoàn toàn giả định để học tập**, không phải kết quả hay giá trị kinh tế thực của một doanh nghiệp.

## 1. Một kết quả kiểm định cần trả lời bốn câu hỏi

Khi đánh giá một thay đổi sản phẩm, hãy tách:

| Câu hỏi | Đại lượng hoặc bằng chứng cần báo | Tránh kết luận sai |
|---|---|---|
| **Chênh lệch ước lượng bao nhiêu?** | Effect size có đơn vị: điểm %, phút, VND/người... | Chỉ báo “tăng” mà không nêu độ lớn. |
| **Ước lượng bất định ra sao?** | CI theo phương pháp và độ tin cậy đã chốt; cỡ mẫu. | Coi ước lượng điểm là sự thật chính xác tuyệt đối. |
| **Dữ liệu mâu thuẫn với giả thuyết không hiệu ứng thế nào?** | Giả thuyết, p-value, phương pháp kiểm định, `\alpha`. | Coi p-value là xác suất giả thuyết không đúng. |
| **Có đáng triển khai không?** | Ngưỡng lợi ích tối thiểu, chi phí, lợi nhuận, guardrail, rủi ro. | Coi “statistically significant” đồng nghĩa “nên triển khai”. |

**Effect size** trả lời “**lớn đến mức nào và theo hướng nào**”, còn **CI** phản ánh độ bất định của estimator theo mô hình/thiết kế; **p-value** đánh giá dữ liệu trong giả thuyết kiểm định; **ý nghĩa thực tế** phụ thuộc bài toán, chi phí và mục tiêu.

### 1.1. Population, estimand, statistic và decision

Trước khi thử nghiệm cần thống nhất:

- **Population (tổng thể mục tiêu):** Những người dùng đủ điều kiện mà ta muốn suy luận và có thể triển khai sản phẩm cho họ.
- **Estimand:** Đại lượng đích, chẳng hạn **chênh lệch xác suất đặt thuê trong 7 ngày do được phân vào B so với A** trong population đã định nghĩa.
- **Statistic/estimator:** Chênh lệch tỷ lệ từ những người trong mẫu thử nghiệm.
- **Decision rule:** Cách đưa ra quyết định trên hiệu ứng, độ bất định, guardrail và chi phí, thường được thống nhất **trước khi xem kết quả**.

Nếu chỉ quan sát được nhóm người truy cập từ một kênh, kết quả của thử nghiệm trên nhóm đó không tự động áp dụng cho toàn bộ người dùng ở các kênh khác. Một effect size được tính chính xác về số học **không sửa được sai lệch chọn mẫu hoặc tracking**.

### 1.2. “Hiệu ứng” có phải tác động nhân quả không?

Trong một **thử nghiệm ngẫu nhiên hợp lệ**, chênh lệch giữa nhóm được phân vào B và A có thể được dùng để **ước lượng tác động trung bình của việc phân nhóm**, dưới các điều kiện như phân nhóm thực sự ngẫu nhiên, đo lường như nhau, không bị ảnh hưởng chéo nghiêm trọng và xử lý thiếu dữ liệu phù hợp.

Trong **phân tích quan sát**, cùng phép trừ hai tỷ lệ chỉ là **chênh lệch quan sát**, có thể bị gây nhiễu. Không nên tự gọi chênh lệch đó là tác động nhân quả. Cần nêu rõ **thiết kế sinh ra con số**.

## 2. Tình huống xuyên suốt: A/B test tỷ lệ đặt thuê

Giả sử một nền tảng cho thuê thử nghiệm **biểu mẫu gửi yêu cầu thuê**. Biến thể A là trải nghiệm hiện tại, B là biểu mẫu mới.

**Điều kiện giả định của thử nghiệm:**

- Đơn vị phân ngẫu nhiên: **người dùng đủ điều kiện**, mỗi người vào **một** nhánh A hoặc B.
- Thử nghiệm phân bổ 1:1, ghi nhận đúng biến thể được gán; giả sử không có gian lận phân nhóm, ảnh hưởng chéo hoặc lỗi nguồn làm hỏng so sánh.
- **Một dòng/người dùng** trong bảng phân tích cuối cùng, không phải một dòng/phiên, đơn hay lượt thanh toán.
- Kết quả nhị phân `booked_7d=1` nếu người dùng có **ít nhất một đặt thuê hợp lệ** trong vòng **7 ngày kể từ lúc được phân vào thử nghiệm**; ngược lại bằng 0 khi đã đủ cửa sổ theo dõi.
- Tất cả 2.000 người trong bảng **đã được quan sát đủ 7 ngày và dữ liệu đến muộn**; đơn hủy, trạng thái chưa hợp lệ và thanh toán lặp được xử lý thống nhất theo quy tắc nghiệp vụ đã chốt.
- Phân tích chính là **intention-to-treat (ITT)**: phân nhóm theo biến thể **được gán**, giữ người đủ điều kiện theo chính sách đã định, không tự bỏ những người không bấm xem biểu mẫu mới.
- Đây là **số tổng hợp giả định** để luyện báo cáo. Dữ liệu thực cần chứng minh các điều kiện bằng log phân nhóm, kiểm tra mẫu số, đối soát và thiết kế.

| Chỉ số đã chốt | A — hiện tại | B — mới |
|---|---:|---:|
| Người dùng được phân nhóm và đủ điều kiện | **1.000** | **1.000** |
| Người dùng có đặt thuê hợp lệ trong 7 ngày | **100** | **130** |
| Người dùng chưa có đặt thuê hợp lệ trong 7 ngày | **900** | **870** |
| Tỷ lệ người dùng có đặt thuê `p` | **10,0%** | **13,0%** |

Không dùng `130-100=30` người làm kết luận cuối cùng nếu hai nhóm có quy mô khác nhau; cần **chuẩn hóa trên số người dùng đủ điều kiện**. Trong ví dụ hai nhóm cùng 1.000, số người chênh 30 cũng khớp mức tăng **3 điểm phần trăm** trên 1.000 người, nhưng đó là một sự trùng khớp do mẫu số bằng nhau.

### 2.1. Đặt câu hỏi trước khi tính kiểm định

Giả thuyết kinh doanh:

> “Biểu mẫu B có thể cải thiện tỷ lệ người dùng hoàn tất đặt thuê trong 7 ngày. Chúng ta muốn biết **mức cải thiện tuyệt đối**, **khoảng bất định**, và liệu lợi ích đủ bù chi phí vận hành không.”

Giả thuyết kiểm định hai phía cơ bản:

\[
H_0:p_B-p_A=0,\qquad
H_1:p_B-p_A\ne0.
\]

Nếu đã xác định mục tiêu chỉ là **tăng**, có thể thiết kế kiểm định một phía trước khi thu thập dữ liệu; không nên **nhìn kết quả dương rồi đổi từ hai phía sang một phía** để dễ có p-value nhỏ.

Trong bài, dùng kiểm định **hai phía `\alpha=0{,}05`** để minh họa, đồng thời so CI với ngưỡng kinh tế được xây riêng.

## 3. Báo cáo effect size: chênh lệch tuyệt đối và tương đối

### 3.1. Absolute lift/risk difference — tăng bao nhiêu điểm phần trăm?

Đặt `p_A=100/1000=0{,}10` và `p_B=130/1000=0{,}13`.

\[
\widehat{\Delta}
=\widehat p_B-\widehat p_A
=0{,}13-0{,}10
=\mathbf{0{,}03}.
\]

Khi tỷ lệ được báo bằng phần trăm, `\Delta` nên gọi là **+3,0 điểm phần trăm (percentage points, pp)**.

Diễn giải:

> “Trong mẫu thử nghiệm giả định, B có tỷ lệ người dùng đặt thuê cao hơn A **3 điểm phần trăm**: 13% so với 10%.”

Không viết “**tăng 3%**” nếu người đọc có thể hiểu là tăng tương đối 3%; hai đại lượng khác nhau.

### 3.2. Relative lift — tăng bao nhiêu phần trăm so với mức nền?

\[
\widehat{\operatorname{RelativeLift}}
=\frac{\widehat p_B-\widehat p_A}{\widehat p_A}
=\frac{0{,}03}{0{,}10}
=\mathbf{30\%}.
\]

**+3 điểm phần trăm** trên mức nền **10%** tương đương **+30% tương đối**. Báo cáo nên đặt hai con số cạnh nhau:

> “Tỷ lệ đặt thuê tăng từ 10% lên 13%: **+3,0 pp**, tương đương **+30% tương đối**.”

Nếu mức nền bằng **0**, tỷ lệ tăng tương đối `(p_B-p_A)/p_A` **không xác định**. Không tự ghi “tăng vô hạn %” để thay cho một ước lượng có ý nghĩa kinh doanh; lúc đó có thể ưu tiên chênh lệch tuyệt đối và phương pháp phù hợp với biến cố hiếm.

### 3.3. Risk ratio/relative risk

**Risk ratio (RR)** hay tỷ số xác suất kết quả nhị phân:

\[
\widehat{RR}
=\frac{\widehat p_B}{\widehat p_A}
=\frac{0{,}13}{0{,}10}
=\mathbf{1{,}30}.
\]

Đọc là: **tỷ lệ trong nhóm B bằng 1,30 lần nhóm A** trong dữ liệu giả định, tức mức tương đối cao hơn 30%. Đối với kết quả **tốt** như đặt thuê thành công, RR > 1 mang hướng cải thiện. Với kết quả **xấu** như hủy đơn, RR > 1 có thể là bất lợi. **Tên biến cố phải có trong báo cáo**.

### 3.4. Odds ratio khác risk ratio

**Odds** của một biến cố có xác suất `p` là `p/(1-p)`:

\[
\operatorname{odds}_A
=\frac{0{,}10}{0{,}90}=\frac19,
\qquad
\operatorname{odds}_B
=\frac{0{,}13}{0{,}87}=\frac{13}{87}.
\]

**Odds ratio (OR)**:

\[
\widehat{OR}
=\frac{130/870}{100/900}
=\frac{130\times900}{870\times100}
\approx\mathbf{1{,}345}.
\]

**OR ≈ 1,345 không đồng nghĩa “xác suất đặt thuê tăng 34,5%”.** Đó là **odds tăng khoảng 34,5%**, trong khi **RR = 1,30** và tỷ lệ tương đối tăng **30%**. Khi biến cố rất hiếm, OR có thể gần RR; khi biến cố phổ biến, hai đại lượng khác đáng kể.

Nếu dùng hồi quy logistic, hệ số mũ hóa thường cho **odds ratio có điều kiện** theo các biến trong mô hình, không tự chuyển thành relative lift của tỷ lệ tổng thể. Đừng đổi tên OR thành “tỷ lệ tăng chuyển đổi” mà không giải thích.

### 3.5. Chỉ số NNT có dùng được không?

Trong nghiên cứu can thiệp, **number needed to treat (NNT)** cho tác động dương nhị phân đôi khi được tính `1/\Delta`. Với `\widehat\Delta=0{,}03`:

\[
\widehat{NNT}\approx\frac{1}{0{,}03}=33{,}3.
\]

Có thể diễn giải thô: **cần khoảng 34 người dùng được phân sang B thay vì A để kỳ vọng thêm một người đặt thuê**, nếu hiệu ứng nhân quả, phạm vi và thời gian 7 ngày của thử nghiệm phù hợp. Đây **không phải** lời hứa chính xác một người bổ sung cứ mỗi 34 người, và NNT sẽ **rất bất ổn nếu hiệu ứng gần 0**. Với kết quả kinh doanh, cách báo **+3 pp** thường rõ hơn.

### 3.6. Bảng effect size nên có trong báo cáo

| Đại lượng | Kết quả ước lượng | Đơn vị và ý nghĩa |
|---|---:|---|
| `p_A` | **10,0%** | Người dùng A có đặt thuê trong 7 ngày |
| `p_B` | **13,0%** | Người dùng B có đặt thuê trong 7 ngày |
| `p_B-p_A` | **+3,0 pp** | Chênh lệch tuyệt đối |
| `(p_B-p_A)/p_A` | **+30%** | Relative lift so với A |
| `p_B/p_A` | **1,30** | Risk ratio |
| `(p_B/(1-p_B))/(p_A/(1-p_A))` | **≈1,345** | Odds ratio, **không phải** risk ratio |

**Ưu tiên số đo có đơn vị gốc và có thể liên hệ đến quyết định.** Phần trăm tương đối 30% nghe lớn nhưng tương ứng với **chỉ 3 người bổ sung trên mỗi 100 người đủ điều kiện** theo ước lượng điểm.

## 4. Khoảng tin cậy cho chênh lệch tuyệt đối

### 4.1. CI thể hiện điều gì?

Thống kê `\widehat\Delta=0{,}03` chỉ là **một ước lượng từ mẫu**. Một lần thử nghiệm khác với người dùng khác có thể cho kết quả khác. **Confidence interval (CI)** giúp thể hiện các giá trị của tham số chênh lệch **phù hợp với dữ liệu và mô hình ước lượng ở mức đã chọn**.

Theo diễn giải frequentist: nếu lặp lại quy trình lấy mẫu/phân nhóm và xây khoảng theo cùng cách rất nhiều lần, **một thủ tục CI 95% hợp lệ** sẽ bao phủ tham số cố định trong khoảng **95% các lần lặp**.

Không nên nói: **“Có 95% xác suất hiệu ứng thật nằm trong CI vừa tính”** theo nghĩa frequentist chuẩn. Cũng không được nói CI **bảo đảm** chứa tác động thật của một lần chạy.

### 4.2. Ví dụ CI Wald cho chênh lệch hai tỷ lệ

Với hai nhóm độc lập, cỡ mẫu đủ lớn và ước lượng tỷ lệ `\hat p_A,\hat p_B`, **khoảng Wald không gộp phương sai** minh họa:

\[
\widehat{\operatorname{SE}}(\widehat\Delta)
=\sqrt{
\frac{\widehat p_A(1-\widehat p_A)}{n_A}
+\frac{\widehat p_B(1-\widehat p_B)}{n_B}
}.
\]

Thay số:

\[
\widehat{SE}
=\sqrt{
\frac{0{,}10\times0{,}90}{1000}
+\frac{0{,}13\times0{,}87}{1000}
}
=\sqrt{0{,}0002031}
\approx\mathbf{0{,}01425}.
\]

Khoảng xấp xỉ 95%:

\[
\widehat\Delta\pm z_{0{,}975}\,\widehat{SE}
=0{,}03\pm1{,}96\times0{,}01425.
\]

\[
\boxed{
CI_{95\%,\,\mathrm{Wald}}(\Delta)
\approx[0{,}0021;\,0{,}0579]
}
\]

hay dưới dạng dễ đọc hơn:

\[
\boxed{\textbf{Từ +0,21 đến +5,79 điểm phần trăm.}}
\]

Khoảng này **không cắt qua mốc 0** trong ví dụ. Dưới phương pháp Wald tương ứng và mức 5% hai phía, dữ liệu cung cấp bằng chứng thống kê chống lại `H_0:\Delta=0`.

**Ranh giới sử dụng:** Wald là công thức dễ dạy và tính tay, nhưng có thể **bao phủ kém** ở mẫu nhỏ, tỷ lệ gần 0/1 hoặc tình huống đặc biệt. Với báo cáo sản phẩm chính thức, nên cân nhắc CI **Newcombe dựa trên Wilson** cho chênh lệch tỷ lệ, hoặc phương pháp phù hợp khác, nhất là khi dữ liệu hiếm/mẫu nhỏ. **Không mặc định mọi thư viện trả đúng CI Wald như ví dụ này.**

### 4.3. Mức tin cậy không phải thước đo xác suất triển khai thành công

CI `[+0{,}21;+5{,}79]` pp là **độ bất định của chênh lệch xác suất 7 ngày theo phương pháp đã chọn**, không phải:

- Khoảng mà **95% người dùng cá nhân** sẽ trải nghiệm (outcome từng người là 0/1).
- Khoảng chứa **95% tỷ lệ của mọi tháng trong tương lai** (có thể có drift).
- Xác suất B mang **lợi nhuận dương** (cần mô hình chi phí/lợi nhuận và cách diễn giải xác suất khác).
- Bảo đảm mỗi phân khúc, vùng hoặc thiết bị đều cải thiện.

CI càng hẹp thường biểu thị **ước lượng chính xác hơn trong khuôn khổ giả định**, nhưng **không tự sửa** sai lệch đo lường, lựa chọn mẫu hay ảnh hưởng chéo.

### 4.4. CI cho RR khác CI cho chênh lệch tuyệt đối

Với số chuyển đổi khác 0, một khoảng xấp xỉ cho `RR` được xây trên **log RR**:

\[
\log(\widehat{RR})
\pm 1{,}96\sqrt{
\frac1{x_B}-\frac1{n_B}
+\frac1{x_A}-\frac1{n_A}
}.
\]

Ở đây `x_A=100`, `x_B=130`, `n_A=n_B=1000`:

\[
\widehat{\operatorname{SE}}(\log RR)
=\sqrt{
\frac1{130}-\frac1{1000}
+\frac1{100}-\frac1{1000}}
\approx0{,}1253.
\]

Lấy mũ hai đầu cho:

\[
CI_{95\%,\,\mathrm{logRR}}(RR)
\approx[\mathbf{1{,}017};\mathbf{1{,}662}].
\]

Nếu diễn giải relative lift từ `RR-1`, khoảng tương ứng khoảng **+1,7% đến +66,2% tương đối**. Khoảng RR **không thể thay thế** CI `[+0,21;+5,79]` **điểm phần trăm** vì đơn vị đo và biến đổi khác nhau.

Các công thức đơn giản trên không xử lý tự động mọi trường hợp **`x=0`** hoặc tỷ lệ sát biên; cần chọn phương pháp thích hợp thay vì lén cộng một hằng số vào tử số mà không ghi nhận.

## 5. p-value khác effect size và khác ý nghĩa thực tế

### 5.1. Tính p-value minh họa

Với kiểm định hai tỷ lệ độc lập theo giả thuyết `H_0:p_A=p_B`, **kiểm định z gộp tỷ lệ dưới H0** sử dụng:

\[
\widehat p_{\mathrm{pool}}
=\frac{100+130}{1000+1000}
=0{,}115.
\]

\[
SE_{H_0}
=\sqrt{\widehat p_{\mathrm{pool}}
(1-\widehat p_{\mathrm{pool}})
\left(\frac1{1000}+\frac1{1000}\right)}
\approx0{,}01427.
\]

\[
z=\frac{0{,}13-0{,}10}{SE_{H_0}}
\approx2{,}10,
\qquad
p_{\mathrm{hai\ phía}}\approx\mathbf{0{,}035}.
\]

Với `\alpha=0{,}05` đã chốt, p-value xấp xỉ 0,035 là **nhỏ hơn ngưỡng kiểm định**.

**Cẩn trọng phương pháp:** p-value ở đây từ **kiểm định z gộp** còn CI mục 4 là **Wald không gộp**. Hai thủ tục có cách ước lượng sai số khác nhau, nên trong những trường hợp khác **p-value và việc CI chứa 0 không nhất thiết hoàn toàn tương ứng ở ranh giới**. Khi báo cáo chính thức, phải ghi **rõ cặp phương pháp kiểm định/CI** và có thể chọn thủ tục nhất quán với câu hỏi thiết kế.

### 5.2. Ý nghĩa của p-value

p-value trả lời đại ý:

> “**Nếu giả thuyết không hiệu ứng và các giả định của kiểm định đúng**, kết quả hoặc một thống kê kiểm định cực đoan ít nhất như quan sát có xác suất bao nhiêu?”

Nó **không** là:

- Xác suất `H_0` đúng.
- Xác suất B tốt hơn A.
- Xác suất lỗi khi ra quyết định cụ thể sau khi đã xem dữ liệu.
- Độ lớn hiệu ứng.
- Mức độ đáng tiền của một thay đổi sản phẩm.

**p = 0,035 không có nghĩa “xác suất B không hiệu quả chỉ còn 3,5%”.** Khi cần xác suất theo giả thuyết, phải đưa vào mô hình và tiên nghiệm phù hợp (ví dụ tiếp cận Bayesian) với các giả định khác.

### 5.3. Statistical significance không đồng nghĩa practical significance

Một chênh lệch **rất nhỏ** có thể có p-value thấp nếu cỡ mẫu khổng lồ. Một chênh lệch **có thể quan trọng về kinh doanh** có thể chưa đạt ngưỡng thống kê khi mẫu quá nhỏ.

| Tình huống minh họa | A | B | Effect size tuyệt đối | CI Wald 95% xấp xỉ | Nhận xét |
|---|---|---|---|---|---|
| **Mẫu lớn, hiệu ứng nhỏ** | 1.000/10.000 = 10% | 1.100/10.000 = 11% | **+1 pp** | **+0,15 đến +1,85 pp** | Có thể khác 0 về thống kê, nhưng **nhỏ hơn ngưỡng kinh tế 2,5 pp** của ví dụ ở mục 6. |
| **Mẫu nhỏ, điểm ước lượng lớn** | 10/100 = 10% | 16/100 = 16% | **+6 pp** | **−3,29 đến +15,29 pp** | Hiệu ứng ước lượng lớn, nhưng **bất định rộng**; chưa loại trừ không cải thiện. |
| **Ví dụ chính** | 100/1.000 = 10% | 130/1.000 = 13% | **+3 pp** | **+0,21 đến +5,79 pp** | Có bằng chứng khác 0 theo xấp xỉ; **chưa đủ chắc** để đáp ứng ngưỡng kinh tế 2,5 pp. |

Các con số bảng được tính từ **các ca giả định độc lập**, **không được cộng chúng lại thành một thử nghiệm**. Cỡ mẫu, thời gian quan sát và cơ cấu quần thể khác nhau có thể làm kết quả không so trực tiếp được.

**Không có ý nghĩa thống kê ≠ không có hiệu ứng.** Với CI rất rộng, dữ liệu có thể phù hợp cả với bất lợi và lợi ích lớn. Muốn nói hai phương án **tương đương** hoặc B **không kém hơn A**, cần **thiết kế equivalence/noninferiority** với biên đã định trước và thủ tục suy luận phù hợp; không dùng “p > 0,05” làm bằng chứng tương đương.

## 6. Ý nghĩa thực tế: xây ngưỡng kinh tế trước khi đọc kết quả

### 6.1. Ngưỡng ý nghĩa tối thiểu `\delta_{\min}`

**Minimum practically important effect (MPIE/MCID)** là mức hiệu quả tối thiểu mà một quyết định được xem là đáng làm, theo **giá trị kinh doanh, chi phí, rủi ro và nguồn lực**. Trong sản phẩm, ngưỡng này không có một giá trị cố định cho mọi tính năng.

Giả sử phòng tài chính và sản phẩm **đặt trước** một mô hình kinh tế minh họa:

| Giả định về một tháng triển khai rộng | Giá trị giả định |
|---|---:|
| Người dùng đủ điều kiện dự kiến | **50.000 người/tháng** |
| Lãi đóng góp tăng thêm trên **mỗi người chuyển đổi bổ sung thật sự** | **200.000 VND/người** |
| Chi phí cố định gia tăng cho triển khai/vận hành trong tháng | **250.000.000 VND** |
| Mức nền tham chiếu | Tỷ lệ đặt thuê 7 ngày của A **10%** |
| Giả định khác | Hiệu ứng giữ ổn định theo dân số triển khai, không có cannibalization, hoàn/hủy bổ sung hay thay đổi mix/margin; guardrails đạt. |

Điểm hòa vốn cho **absolute lift**:

\[
\delta_{\min}
=\frac{\text{chi phí triển khai}}
{\text{người đủ điều kiện}\times\text{lãi mỗi chuyển đổi thêm}}.
\]

\[
=\frac{250\,000\,000}
{50\,000\times200\,000}
=\mathbf{0{,}025=\textbf{+2,5 điểm phần trăm}}.
\]

Theo các giả định này, B cần giúp tỷ lệ chuyển đổi tăng **ít nhất 2,5 pp** mới đủ bù **250 triệu VND** chi phí cố định tháng.

**Ngưỡng 2,5 pp không phải mức ý nghĩa thống kê `\alpha=0{,}025`.** Đây là **mức hiệu quả kinh doanh** dựa trên chi phí, lượng người và lãi đóng góp, độc lập với quy ước `\alpha=0{,}05` của kiểm định hai phía.

### 6.2. Tính tác động kinh tế của ước lượng điểm

Nếu mức tăng **+3 pp** được duy trì trên **50.000 người/tháng**:

\[
\text{Số người chuyển đổi bổ sung kỳ vọng}
=50\,000\times0{,}03
=1\,500.
\]

\[
\text{Lãi đóng góp tăng thêm}
=1\,500\times200\,000
=300\,000\,000\text{ VND}.
\]

\[
\text{Lợi ích thuần ước tính}
=300\,000\,000-250\,000\,000
=\mathbf{+50\,000\,000\text{ VND/tháng}}.
\]

**Đó là một kịch bản dự phóng có điều kiện**, **không** phải lợi nhuận thực tế đã tạo trong thử nghiệm, và cũng không phải doanh thu. “Lãi đóng góp” khác doanh thu: cần trừ chi phí biến đổi, rủi ro hoàn/hủy, hỗ trợ và các khoản liên quan trước khi quyết định con số `200.000` có hợp lệ không.

### 6.3. Đưa cả CI vào dự phóng

CI Wald của absolute lift là **khoảng +0,21 đến +5,79 pp**. Nếu **giữ cố định mọi giả định kinh tế**, có thể ánh xạ tuyến tính hai đầu:

| Đại lượng từ CI của `\Delta` | Đầu thấp xấp xỉ | Ước lượng điểm | Đầu cao xấp xỉ |
|---|---:|---:|---:|
| Chênh lệch tỷ lệ đặt thuê | **+0,21 pp** | **+3,00 pp** | **+5,79 pp** |
| Người chuyển đổi bổ sung trên 50.000 người | **≈103** | **1.500** | **≈2.897** |
| Lãi đóng góp thêm | **≈20,7 triệu VND** | **300 triệu VND** | **≈579,3 triệu VND** |
| Trừ chi phí cố định 250 triệu | **≈−229,3 triệu VND** | **+50 triệu VND** | **≈+329,3 triệu VND** |

**Không gọi hàng cuối là “khoảng dự báo 95% cho lợi nhuận thực tế tháng sau”.** Đó chỉ là **ánh xạ CI cho tham số chênh lệch dưới giả định kinh tế cố định**. Lượng người tham gia tương lai, margin, chi phí, drift và biến động kết quả thực tế cũng bất định nhưng **chưa được mô hình hóa**.

### 6.4. So CI với `0` và với `\delta_{\min}`

```text
Tăng tuyệt đối của B so với A (điểm phần trăm)

    0             0,21        2,5   3,0                5,79
    |--------------[-----------|-----●-------------------]
  Không            CI thấp   Hòa vốn Ước lượng         CI cao
  hiệu ứng

Kết quả: CI nằm trên 0, nhưng vẫn đi qua ngưỡng hòa vốn +2,5 pp.
```

Phân biệt hai câu trả lời:

- **So với 0:** Dưới CI minh họa, chênh lệch **dương** phù hợp với bằng chứng thống kê ở mức đã chọn.
- **So với +2,5 pp:** Khoảng CI **vẫn chứa các hiệu ứng thấp hơn ngưỡng hòa vốn**, nên chưa thể khẳng định một cách vững vàng rằng lợi ích kinh tế tối thiểu đã được đạt, mặc dù ước lượng điểm **+3 pp** vượt ngưỡng.

Quyết định có thể là triển khai dần có giám sát, tiếp tục thu thập dữ liệu, làm thử nghiệm rộng hơn hoặc không triển khai — phụ thuộc **khẩu vị rủi ro, chi phí trễ cơ hội, guardrails và chính sách quyết định**. Không có một thao tác “p<0,05” nào tự đưa ra quyết định kinh doanh.

### 6.5. Phải xét guardrail và tác dụng phụ

Tỷ lệ đặt thuê tăng không tự bảo đảm sản phẩm tốt hơn nếu cùng lúc:

- Tỷ lệ **đơn hủy hoặc hoàn tiền** tăng.
- Chi phí hỗ trợ trên người dùng tăng.
- Số khiếu nại về minh bạch giá tăng.
- Chất lượng nguồn cung, thời gian phản hồi hoặc tỷ lệ thanh toán thành công giảm.
- Kết quả bị tập trung ở một phân khúc nhỏ còn nhóm khác bị ảnh hưởng bất lợi.

Một rollout rule đầy đủ có thể yêu cầu **mục tiêu chính đạt ngưỡng**, **CI đủ chắc theo mức rủi ro đã chọn**, và **guardrail không vi phạm biên đã chốt**. Chỉ kiểm định từng guardrail với p>0,05 **không chứng minh guardrail an toàn**; muốn chứng minh không kém hơn một mức cho phép nên có **biên noninferiority và phương pháp tương ứng**.

## 7. Cách đọc CI theo vùng hiệu quả

Nếu `\Delta=p_B-p_A` và **giá trị dương là tốt**, đặt:

- `0`: không có chênh lệch.
- `\delta_{\min}>0`: mức cải thiện tối thiểu đủ ý nghĩa thực tế.
- `[L,U]`: CI đã chọn cho `\Delta`.

| Vị trí của CI | Điều có thể báo theo cách đánh giá dựa trên khoảng | Điều không được tự khẳng định |
|---|---|---|
| `L>0` và `L>\delta_{\min}` | Toàn CI **vượt mốc 0 và ngưỡng ý nghĩa thực tế** theo thủ tục đã chọn. | Không phải bảo đảm 100% ROI dương ở kỳ tương lai. |
| `L>0` nhưng `L<\delta_{\min}<U` | Có bằng chứng dương ở mốc 0, nhưng **chưa phân định chắc** ngưỡng kinh tế. | “p<0,05 nên chắc chắn đáng làm.” |
| `L<0<U` | Dữ liệu còn phù hợp với cả bất lợi và lợi ích. | “Không khác biệt” hoặc “hai nhóm tương đương.” |
| `U<0` | Bằng chứng hiệu ứng có **hướng bất lợi** ở mức CI đã chọn. | Mức tổn thất chắc chắn bằng ước lượng điểm. |
| `0<L\le U<\delta_{\min}` | CI dương nhưng toàn bộ **dưới ngưỡng hiệu quả tối thiểu**. | “Đã có ý nghĩa thống kê nên đáp ứng yêu cầu sản phẩm.” |

Các bất đẳng thức ở bảng giúp **đọc tín hiệu**, không tự động thay thế một **kiểm định giả thuyết về ngưỡng `\delta_{\min}`**, phân bổ mức sai lầm, thủ tục noninferiority/equivalence hoặc quyết định dựa trên utility. Nếu chính sách yêu cầu bằng chứng vượt ngưỡng với một phía và `\alpha` cụ thể, phải chọn **CI/kiểm định một phía tương ứng** từ trước.

### 7.1. Khi giảm mới là tốt

Ví dụ đo **thời gian phản hồi**; khi `\Delta=\mu_B-\mu_A`, giá trị **âm** nghĩa B nhanh hơn. Mốc không hiệu ứng vẫn `0`, nhưng ngưỡng kinh doanh có thể là **`\Delta\le-5` phút**.

Không được áp dụng máy móc quy tắc “CI toàn dương thì tốt”. Luôn ghi **chiều có lợi** và đơn vị cạnh effect size.

### 7.2. Kết quả trái dấu ở các thước đo khác nhau

Một tính năng có thể:

- Tăng tỷ lệ chuyển đổi người dùng.
- Giảm thời gian sử dụng biểu mẫu.
- Tăng số đơn hủy.
- Tạo chi phí triển khai cao.

Nếu chỉ hiển thị CI của tỷ lệ chuyển đổi, quyết định có thể bỏ qua những thay đổi khác. Hãy xác định **primary metric, guardrails và tiêu chuẩn triển khai** trước khi chạy thử nghiệm; khi cần nhiều kiểm định, cân nhắc **multiplicity**.

## 8. Effect size cho outcome liên tục: phút, VND, điểm số

Không phải mọi chỉ số đều là tỷ lệ. Với biến liên tục như **thời gian phản hồi**, **chi phí mỗi đơn**, hoặc **điểm hài lòng**, effect size thường có dạng:

\[
\widehat\Delta_{\mu}=\bar x_B-\bar x_A.
\]

Đại lượng này có **đơn vị gốc**, thường dễ liên hệ đến giá trị kinh doanh hơn một thang đo chuẩn hóa.

### 8.1. Ví dụ giả định thứ hai: thời gian phản hồi

Đây là **một ví dụ độc lập để học công thức**, **không được ghép** vào thử nghiệm chuyển đổi ở mục 2.

| Tóm tắt mẫu theo người dùng/yêu cầu độc lập | A | B |
|---|---:|---:|
| Cỡ mẫu `n` | 40 | 40 |
| Trung bình thời gian phản hồi | **18 phút** | **14 phút** |
| Độ lệch chuẩn mẫu | **10 phút** | **8 phút** |

Chênh lệch trung bình:

\[
\widehat\Delta_\mu=14-18=\mathbf{-4\text{ phút}}.
\]

Với thời gian chờ, **−4 phút là một cải thiện ước lượng**, không phải xấu đi. Sai số chuẩn Welch:

\[
SE_{\mathrm{Welch}}
=\sqrt{\frac{10^2}{40}+\frac{8^2}{40}}
=\sqrt{4{,}1}
\approx2{,}025\text{ phút}.
\]

Bậc tự do Welch xấp xỉ **74,4**, nên CI t Welch 95% cho `\mu_B-\mu_A` xấp xỉ:

\[
CI_{\mathrm{Welch},95\%}\approx
[\mathbf{-8{,}04};\mathbf{+0{,}04}]\text{ phút}.
\]

Khoảng này **vẫn chứa 0** và cũng chứa các mức cải thiện lớn về độ lớn. Kết luận thận trọng:

> “B có thời gian phản hồi trung bình thấp hơn A **4 phút** theo ước lượng điểm, nhưng khoảng tin cậy còn bao gồm cả chênh lệch gần bằng 0; cần thêm bằng chứng trước khi khẳng định khác biệt về trung bình.”

Nếu kinh doanh đã chốt mức cần giảm **ít nhất 5 phút**, ước lượng **−4 phút** chưa đạt ngưỡng, và CI vẫn chứa cả hiệu ứng tốt hơn −5 lẫn kém hơn −5.

### 8.2. Cohen's d và Hedges' g

**Standardized mean difference (SMD)** giúp biểu diễn chênh lệch bằng đơn vị độ lệch chuẩn:

\[
d
=\frac{\bar x_B-\bar x_A}{s_{\mathrm{pooled}}},
\qquad
s_{\mathrm{pooled}}
=\sqrt{\frac{(n_A-1)s_A^2+(n_B-1)s_B^2}
{n_A+n_B-2}}.
\]

Trong ví dụ:

\[
s_{\mathrm{pooled}}
=\sqrt{\frac{39\times100+39\times64}{78}}
=\sqrt{82}\approx9{,}055,
\]

\[
d=-\frac4{\sqrt{82}}\approx\mathbf{-0{,}442}.
\]

Với hiệu chỉnh mẫu nhỏ gần đúng `J=1-3/(4(n_A+n_B-2)-1)`, **Hedges' g** khoảng **−0,437**.

**Không gọi `d=-0,44` là “giảm 44% thời gian phản hồi”.** Nó nghĩa là chênh lệch trung bình khoảng **−0,44 độ lệch chuẩn gộp** theo quy ước. Các ngưỡng `|d|=0,2/0,5/0,8` đôi khi được truyền đạt như nhỏ/vừa/lớn nhưng **không phải chuẩn giá trị kinh doanh phổ quát**: hiệu quả giảm 2 phút có thể rất quan trọng ở một SLA nhưng không đáng kể ở quy trình khác.

**Lưu ý:** Cohen's d sử dụng pooled SD với các giả định và mục đích nhất định; khi phương sai khác nhiều hoặc hai nhóm có cấu trúc khác, cần cân nhắc cách chuẩn hóa phù hợp và CI cho SMD. CI Welch cho **mean difference** không biến thành CI cho d chỉ bằng chia hai đầu cho một SD mà không xét độ bất định của SD.

### 8.3. Trung bình dễ bị ảnh hưởng bởi ngoại lệ

Với doanh thu mỗi người hoặc thời gian xử lý lệch phải, chênh lệch trung bình có thể bị chi phối bởi ít quan sát cực trị. Không nên loại chúng để “đạt ý nghĩa thống kê” sau khi xem dữ liệu.

Có thể bổ sung **median difference**, **trimmed mean**, **phân vị**, hoặc **tỷ lệ vượt SLA**, nhưng mỗi thứ có **estimand khác**. Nếu dùng cho kết luận thử nghiệm, quy tắc ngoại lệ và phương pháp ước lượng nên được xác định trong kế hoạch phân tích, sau đó đánh giá độ nhạy một cách minh bạch.

## 9. Quy trình báo cáo: từ thiết kế thử nghiệm tới quyết định

```mermaid
flowchart TD
  A["Định nghĩa population, đơn vị và metric"] --> B["Chốt alpha, power, MDE, ngưỡng kinh tế, guardrails"]
  B --> C["Phân nhóm / thu thập đúng cửa sổ và tracking"]
  C --> D["Kiểm tra SRM, khóa, missing, trạng thái nghiệp vụ"]
  D --> E["Ước lượng effect size + CI + p-value"]
  E --> F["So mốc 0 và ngưỡng ý nghĩa thực tế"]
  F --> G["Đánh giá guardrails, drift, phân khúc và chi phí"]
  G --> H["Báo kết quả, bất định, giả định và quyết định"]
```

### 9.1. Trước khi chạy: kế hoạch phân tích tối thiểu

Chốt bằng văn bản:

1. **Câu hỏi và population:** Thử nghiệm ở người dùng nào, khu vực nào, điều kiện đủ tiêu chuẩn nào?
2. **Unit randomization/analysis:** Người dùng, phiên, cửa hàng hay cụm? Một người có thể xuất hiện nhiều phiên hay không?
3. **Outcome/estimand:** Có ít nhất một đặt thuê **hợp lệ** trong 7 ngày, tính theo ITT.
4. **Primary metric:** Ví dụ tỷ lệ người dùng có đặt thuê 7 ngày.
5. **Direction và effect size:** `p_B-p_A`, pp; chỉ báo RR khi có ích.
6. **Mức `\alpha`, CI và phương pháp:** Ví dụ kiểm định hai phía 5%, CI 95% cho difference; định rõ thuật toán trước.
7. **Power và MDE:** Mức hiệu ứng tối thiểu thiết kế muốn có khả năng phát hiện ở power mục tiêu; không nhầm với ngưỡng lợi ích kinh tế.
8. **Ngưỡng kinh tế `\delta_{\min}`:** Tính từ lượt triển khai, margin, chi phí và điều kiện kinh doanh.
9. **Guardrails và multiplicity:** Chỉ số bảo vệ; cơ chế kiểm soát khi có nhiều primary metrics, phân tích nhóm hoặc lần nhìn dữ liệu.
10. **Thời điểm chốt:** Bao lâu để đủ cửa sổ 7 ngày, ingestion delay và quy tắc dừng thử nghiệm.

### 9.2. MDE, observed effect và practical threshold không giống nhau

| Thuật ngữ | Ý nghĩa | Có lấy từ kết quả sau thử nghiệm không? |
|---|---|---|
| **MDE (minimum detectable effect)** | Cỡ hiệu ứng mà thiết kế với `n`, `\alpha`, power và giả định có khả năng phát hiện theo xác suất đã chọn. | **Chọn/ước lượng khi thiết kế**; không dùng MDE sau kết quả để đổi mục tiêu tùy ý. |
| **Observed effect size** | Chênh lệch thực tế ước lượng từ mẫu. | **Tính từ dữ liệu**; ở ví dụ là **+3 pp**. |
| **Minimum practically important effect** | Mức cải thiện tối thiểu đáng giá về kinh tế/đối tượng. | **Nên xác định trước theo quyết định**; ví dụ **+2,5 pp**. |
| **Statistical significance level `\alpha`** | Ngưỡng kiểm soát sai lầm loại I theo thủ tục kiểm định. | **Chốt trước**; ví dụ **0,05 hai phía**. |

Một thử nghiệm có thể được thiết kế đủ power để phát hiện +2 pp, nhưng ngưỡng kinh doanh cần +3 pp; khi đó p<0,05 không chứng minh thử nghiệm đạt mục tiêu kinh tế.

### 9.3. Kiểm tra chất lượng trước khi công bố hiệu ứng

- **Sample Ratio Mismatch (SRM):** Số được phân vào A/B có lệch khỏi tỷ lệ thiết kế nhiều hơn kỳ vọng hay không? SRM có thể báo lỗi phân nhóm/tracking; không tự “chữa” bằng cách ép số dòng bằng nhau.
- **Deduplication:** Một người không được xuất hiện nhiều lần trong mẫu số do nhiều phiên hoặc thanh toán.
- **Cửa sổ kết quả:** Người được phân hôm qua chưa đủ 7 ngày quan sát không được gán `booked_7d=0` như đã hoàn tất.
- **Tính hợp lệ của booking:** Đơn hủy, hoàn tiền, thử thanh toán thất bại được xử lý nhất quán.
- **Bản ghi đến muộn:** Chốt snapshot theo mốc rõ ràng, tránh so hai nhánh với mức trưởng thành khác nhau.
- **ITT và missing:** Không tự bỏ người dùng B không nhìn thấy biểu mẫu, hoặc loại người không phát sinh hành động sau phân nhóm.
- **Không phụ thuộc chéo:** Nếu người dùng có nhiều tài khoản hoặc cùng một cửa hàng cung cấp cho nhiều người, đánh giá ảnh hưởng giữa các đơn vị.

Nếu giả định thiết kế sai, **p-value và CI được tính chính xác theo công thức** vẫn có thể dẫn đến kết luận không đáng tin.

### 9.4. Peeking và multiple comparisons

Nếu nhìn p-value mỗi ngày và **dừng ngay khi p < 0,05** mà dùng thủ tục fixed-horizon thông thường, tỷ lệ dương tính giả có thể tăng. Muốn phân tích tuần tự, hãy thiết kế **sequential testing/alpha spending** phù hợp ngay từ đầu.

Nếu kiểm định 20 chỉ số, phân khúc hoặc biến thể rồi chỉ báo kết quả “thắng”, nguy cơ phát hiện tình cờ tăng. Cần phân biệt:

- **Primary result** đã định trước.
- **Guardrail** với tiêu chuẩn an toàn riêng.
- **Exploratory/subgroup analyses** chỉ là nguồn tạo giả thuyết khi chưa điều chỉnh.

CI riêng lẻ 95% của từng nhóm **không tự tạo bảo đảm đồng thời 95% cho toàn bộ 20 nhóm**. Đừng chọn nhóm có CI dương nhất sau khi thử nhiều lát cắt rồi tuyên bố đó là hiệu ứng chung.

## 10. Phân tích độ nhạy: effect size có bền với quy tắc nghiệp vụ?

### 10.1. Ví dụ 10 booking B bị phân loại sai

Giả sử sau kiểm toán có **bằng chứng** rằng trong 130 người được đếm là có đặt thuê ở B, **10 người chỉ có đơn bị hủy**, nên không đáp ứng `booked_7d=1` theo định nghĩa gốc. Đối với phân tích **đã hiệu chỉnh**, tử số B phải là 120:

\[
\widehat p_B^{\mathrm{corrected}}=\frac{120}{1000}=12\%.
\]

\[
\widehat\Delta^{\mathrm{corrected}}
=12\%-10\%=\mathbf{+2\text{ pp}}.
\]

So với mục tiêu kinh tế **+2,5 pp**, ước lượng điểm sau sửa **không còn đạt hòa vốn**:

\[
50\,000\times0{,}02\times200\,000
-250\,000\,000
=\mathbf{-50\,000\,000\text{ VND}}.
\]

CI Wald hiệu chỉnh (nếu vẫn dùng công thức độc lập như ví dụ) xấp xỉ **−0,74 đến +4,74 pp**. Khoảng này chứa cả 0 và ngưỡng +2,5 pp.

**Quan trọng:** Đây là **tình huống giả định độc lập với dữ liệu báo cáo ban đầu**, chỉ dùng để minh họa **độ nhạy với định nghĩa booking và chất lượng đo lường**. **Không được tự giảm 130→120** khi chưa có bằng chứng nghiệp vụ, và không được coi việc “sửa” sau khi thấy kết quả là cách tối ưu p-value.

### 10.2. Sensitivity analysis không đồng nghĩa cherry-picking

Một phân tích độ nhạy có căn cứ:

- Xác định trước **các giả định dễ gây khác biệt**: hủy đơn, hoàn tiền, booking trong 7 ngày hay 14 ngày, outlier, dữ liệu đến muộn.
- Tính cùng một tập estimator trên **các kịch bản được giải thích**.
- Báo đủ các kịch bản có ý nghĩa, kể cả kịch bản làm hiệu ứng kém hấp dẫn.
- Phân biệt **sửa lỗi nguồn đã xác minh** với **thay đổi định nghĩa estimand**.
- Không chọn kết quả thuận lợi nhất làm báo cáo chính.

Nếu estimand chính đã được chốt là “đặt thuê hợp lệ không hủy”, thì việc kiểm tra đơn hủy là **chất lượng đo lường**, không phải “phương pháp tùy chọn”.

### 10.3. Ý nghĩa theo phân khúc

Tác động trung bình `+3` pp có thể đến từ:

- Một số kênh tăng mạnh, kênh khác không đổi.
- Người mới cải thiện, người quay lại bị ảnh hưởng bất lợi.
- Tăng lượng đặt thuê nhỏ nhưng giảm tỷ lệ thanh toán thành công ở thị trường khác.

Phân tích theo nhóm cần báo **n, tử số/mẫu số, effect size, CI, tương tác theo nhóm** và giới hạn nhiều phép kiểm định. Không kết luận “hiệu ứng ở nhóm A khác nhóm B” chỉ vì một nhóm có p<0,05 còn nhóm kia p>0,05; cần **kiểm định/CI cho chênh lệch giữa hiệu ứng các nhóm (interaction)** nếu đó là câu hỏi được đặt.

## 11. Mã Python/pandas: tính effect size, CI và hiệu quả kinh tế

Ví dụ dưới tự chứa, bắt đầu từ **bảng tổng hợp hai nhóm giả định**. Không cần dựng 2.000 dòng người dùng nhân tạo để tính toán; dữ liệu thật cần có log phân nhóm ở cấp user để đối soát các con số tổng hợp.

### 11.1. Khai báo dữ liệu, tính effect size

```python
import numpy as np
import pandas as pd
from scipy import stats

ab = pd.DataFrame({
    "variant": ["A", "B"],
    "assigned_users": [1000, 1000],
    "booked_users": [100, 130],
}).set_index("variant")

assert set(ab.index) == {"A", "B"}
assert (ab["assigned_users"] > 0).all()
assert (
    ab["booked_users"].between(
        0, ab["assigned_users"]
    )
).all()

n_a, n_b = (
    int(ab.loc["A", "assigned_users"]),
    int(ab.loc["B", "assigned_users"]),
)
x_a, x_b = (
    int(ab.loc["A", "booked_users"]),
    int(ab.loc["B", "booked_users"]),
)

p_a = x_a / n_a
p_b = x_b / n_b
delta = p_b - p_a
rr = p_b / p_a
relative_lift = delta / p_a
odds_ratio = (x_b / (n_b - x_b)) / (
    x_a / (n_a - x_a)
)

assert (n_a, n_b, x_a, x_b) == (1000, 1000, 100, 130)
assert np.isclose(p_a, 0.10)
assert np.isclose(p_b, 0.13)
assert np.isclose(delta, 0.03)
assert np.isclose(relative_lift, 0.30)
assert np.isclose(rr, 1.30)
assert np.isclose(odds_ratio, 130 * 900 / (870 * 100))

print({
    "A_CVR": p_a,
    "B_CVR": p_b,
    "absolute_lift_pp": 100 * delta,
    "relative_lift_pct": 100 * relative_lift,
    "risk_ratio": rr,
    "odds_ratio": odds_ratio,
})
```

**Vì sao không gọi `n_a` là số phiên?** Ở tình huống này đơn vị phân nhóm và phân tích là **người dùng**. Nếu một người có nhiều phiên, việc thay `n_a` bằng số phiên sẽ đổi metric, làm sai mẫu số và giả định độc lập.

### 11.2. CI Wald cho chênh lệch và p-value kiểm định z

```python
alpha = 0.05
zcrit = stats.norm.ppf(1 - alpha / 2)

# CI Wald minh họa: phương sai KHÔNG gộp.
se_diff = np.sqrt(
    p_a * (1 - p_a) / n_a
    + p_b * (1 - p_b) / n_b
)
ci_diff = (
    delta - zcrit * se_diff,
    delta + zcrit * se_diff,
)

# P-value z hai phía dưới H0 pA=pB:
# phương sai GỘP theo giả thuyết không.
p_pool = (x_a + x_b) / (n_a + n_b)
se_null = np.sqrt(
    p_pool * (1 - p_pool) * (1/n_a + 1/n_b)
)
z_null = delta / se_null
p_value = 2 * stats.norm.sf(abs(z_null))

assert np.isclose(se_diff, np.sqrt(0.0002031))
assert np.allclose(
    ci_diff, (0.0021, 0.0579), atol=0.0001
)
assert 0.034 < p_value < 0.037

print("CI absolute lift (pp):", tuple(
    round(100 * v, 2) for v in ci_diff
))
print("P-value z hai phía:", round(p_value, 4))
```

**Đọc output:** CI Wald 95% xấp xỉ **(+0,21; +5,79) pp**, p-value z gộp xấp xỉ **0,035**. Nêu rõ **CI không gộp** và **test gộp**. Với tỷ lệ gần 0 hoặc 1, mẫu nhỏ, mất cân bằng lớn hoặc cluster randomization, không nên áp dụng máy móc.

Trong `statsmodels`, có những hàm hỗ trợ **CI score/Newcombe** cho hai tỷ lệ. Chúng có thể trả khoảng **khác** CI Wald ở bài này; đó không phải lỗi nếu phương pháp được nêu rõ và phù hợp. Đừng thay phương pháp giữa chừng chỉ để CI vừa vượt mốc mong muốn.

### 11.3. CI log RR

```python
se_log_rr = np.sqrt(
    1/x_b - 1/n_b
    + 1/x_a - 1/n_a
)
log_rr = np.log(rr)
ci_rr = np.exp(
    [log_rr - zcrit * se_log_rr,
     log_rr + zcrit * se_log_rr]
)

assert np.allclose(ci_rr, [1.017, 1.662], atol=0.003)
print("RR:", round(rr, 3))
print("CI RR:", tuple(round(v, 3) for v in ci_rr))
```

Chỉ áp dụng trực tiếp công thức này khi số sự kiện và các điều kiện mẫu/mô hình phù hợp. Nếu `x_a` hoặc `x_b` bằng 0, phép chia `1/x` và log RR không xác định; cần phương pháp cho biến cố hiếm hoặc tình huống ô đếm bằng 0.

### 11.4. Liên hệ tới ngưỡng kinh tế và guardrails

```python
eligible_month = 50_000
incremental_margin_vnd = 200_000
fixed_rollout_cost_vnd = 250_000_000

break_even_delta = (
    fixed_rollout_cost_vnd
    / (eligible_month * incremental_margin_vnd)
)
additional_conversions = eligible_month * delta
incremental_margin = (
    additional_conversions * incremental_margin_vnd
)
estimated_net = incremental_margin - fixed_rollout_cost_vnd

# Ánh xạ CI của delta với các giả định kinh tế CỐ ĐỊNH.
net_range_conditional = tuple(
    eligible_month * d * incremental_margin_vnd
    - fixed_rollout_cost_vnd
    for d in ci_diff
)

assert np.isclose(break_even_delta, 0.025)
assert np.isclose(additional_conversions, 1500)
assert np.isclose(estimated_net, 50_000_000)
assert net_range_conditional[0] < 0
assert net_range_conditional[1] > 0

print({
    "break_even_pp": 100 * break_even_delta,
    "point_estimate_extra_conversions": additional_conversions,
    "point_estimate_net_vnd": estimated_net,
    "conditional_net_range_vnd": net_range_conditional,
    "ci_above_zero": ci_diff[0] > 0,
    "ci_entirely_above_break_even":
        ci_diff[0] > break_even_delta,
})
```

Kết quả cuối:

- `ci_above_zero = True`.
- `ci_entirely_above_break_even = False`.

Nghĩa là CI minh họa **nằm trên 0** nhưng **không nằm hoàn toàn trên +2,5 pp**. Không suy ra **xác suất ROI dương** từ hai giá trị Boolean này; đây chỉ là các phép so mốc.

### 11.5. So hai tình huống: có ý nghĩa thống kê chưa chắc có ý nghĩa kinh tế

```python
scenarios = pd.DataFrame({
    "case": [
        "large_n_small_effect",
        "small_n_uncertain",
        "main_example",
    ],
    "n_a": [10000, 100, 1000],
    "x_a": [1000, 10, 100],
    "n_b": [10000, 100, 1000],
    "x_b": [1100, 16, 130],
})

scenarios["p_a"] = scenarios["x_a"] / scenarios["n_a"]
scenarios["p_b"] = scenarios["x_b"] / scenarios["n_b"]
scenarios["diff"] = scenarios["p_b"] - scenarios["p_a"]
scenarios["se_wald"] = np.sqrt(
    scenarios["p_a"] * (1-scenarios["p_a"])
    / scenarios["n_a"]
    + scenarios["p_b"] * (1-scenarios["p_b"])
    / scenarios["n_b"]
)
scenarios["ci_low"] = (
    scenarios["diff"] - zcrit * scenarios["se_wald"]
)
scenarios["ci_high"] = (
    scenarios["diff"] + zcrit * scenarios["se_wald"]
)

print(scenarios[[
    "case", "diff", "ci_low", "ci_high"
]])

assert np.isclose(
    scenarios.loc[0, "diff"], 0.01
)
assert scenarios.loc[0, "ci_low"] > 0
assert scenarios.loc[0, "ci_high"] < 0.025
assert scenarios.loc[1, "ci_low"] < 0
assert scenarios.loc[1, "ci_high"] > 0.025
```

Bảng này giúp phân biệt **bằng chứng về dấu hiệu ứng** với **bằng chứng vượt ngưỡng quyết định**. Nó không chứng minh một ngưỡng kinh tế duy nhất phù hợp cho mọi tình huống.

### 11.6. Effect size liên tục bằng t Welch và standardized mean difference

```python
# Ví dụ độc lập: thời gian phản hồi tính bằng phút.
n_a2, n_b2 = 40, 40
mean_a2, mean_b2 = 18.0, 14.0
sd_a2, sd_b2 = 10.0, 8.0

diff_minutes = mean_b2 - mean_a2
v_a = sd_a2**2 / n_a2
v_b = sd_b2**2 / n_b2
se_welch = np.sqrt(v_a + v_b)

df_welch = (v_a + v_b)**2 / (
    v_a**2 / (n_a2-1)
    + v_b**2 / (n_b2-1)
)
tcrit_w = stats.t.ppf(0.975, df_welch)
ci_minutes = (
    diff_minutes - tcrit_w * se_welch,
    diff_minutes + tcrit_w * se_welch,
)

pooled_sd = np.sqrt(
    ((n_a2-1)*sd_a2**2 + (n_b2-1)*sd_b2**2)
    / (n_a2+n_b2-2)
)
cohen_d = diff_minutes / pooled_sd
df_pooled = n_a2 + n_b2 - 2
hedges_g_approx = cohen_d * (
    1 - 3/(4*df_pooled-1)
)

assert diff_minutes == -4.0
assert np.isclose(se_welch, np.sqrt(4.1))
assert -8.1 < ci_minutes[0] < -7.9
assert -0.1 < ci_minutes[1] < 0.1
assert np.isclose(cohen_d, -4/np.sqrt(82))

print({
    "diff_minutes": diff_minutes,
    "CI_Welch_minutes": ci_minutes,
    "Cohen_d": cohen_d,
    "Hedges_g_approx": hedges_g_approx,
})
```

Nếu chỉ có `n`, mean và SD theo nhóm, có thể tính **Welch CI từ summary statistics** như trên. Nhưng không thể kiểm tra chính xác **phân phối gốc, outlier, missing hay phụ thuộc** chỉ từ ba con số này; báo cáo cần minh bạch giới hạn.

## 12. Mã R: tái tạo kết quả hai tỷ lệ và ngưỡng kinh tế

Đoạn mã R dùng **base R**, từ cùng dữ liệu tổng hợp giả định. Không cần tải dữ liệu ngoài.

### 12.1. Effect size và CI Wald

```r
n_a <- 1000L
n_b <- 1000L
x_a <- 100L
x_b <- 130L

stopifnot(
  x_a >= 0L, x_b >= 0L,
  x_a <= n_a, x_b <= n_b
)

p_a <- x_a / n_a
p_b <- x_b / n_b
delta <- p_b - p_a
relative_lift <- delta / p_a
rr <- p_b / p_a
odds_ratio <- (x_b/(n_b-x_b)) / (x_a/(n_a-x_a))

zcrit <- qnorm(0.975)
se_diff <- sqrt(
  p_a*(1-p_a)/n_a
  + p_b*(1-p_b)/n_b
)
ci_diff <- delta + c(-1,1) * zcrit * se_diff

stopifnot(
  isTRUE(all.equal(delta, 0.03)),
  isTRUE(all.equal(relative_lift, 0.30)),
  isTRUE(all.equal(rr, 1.30)),
  isTRUE(all.equal(odds_ratio, 130*900/(870*100))),
  all(
    abs(as.numeric(ci_diff) - c(0.0021, 0.0579)) < 1e-4
  )
)

print(list(
  p_a=p_a, p_b=p_b,
  absolute_lift_pp=100*delta,
  relative_lift_pct=100*relative_lift,
  rr=rr, odds_ratio=odds_ratio,
  ci_diff_pp=100*ci_diff
))
```

### 12.2. p-value kiểm định gộp, CI RR

```r
p_pool <- (x_a + x_b)/(n_a + n_b)
se_null <- sqrt(
  p_pool * (1-p_pool) * (1/n_a + 1/n_b)
)
z_null <- delta / se_null
p_value <- 2 * pnorm(-abs(z_null))

se_log_rr <- sqrt(
  1/x_b - 1/n_b
  + 1/x_a - 1/n_a
)
ci_rr <- exp(
  log(rr) + c(-1,1)*zcrit*se_log_rr
)

stopifnot(p_value > 0.034, p_value < 0.037)
stopifnot(all(abs(ci_rr-c(1.017,1.662)) < 0.003))

print(list(
  z_pooled=z_null,
  p_value_two_sided=p_value,
  ci_rr=ci_rr
))
```

Trong R, `prop.test(x=c(x_a,x_b),n=c(n_a,n_b),correct=FALSE)` có thể dùng kiểm định so sánh tỷ lệ, nhưng **phương pháp xây CI cho chênh lệch** và **dấu của chênh lệch** phụ thuộc thứ tự nhóm và thuật toán hàm. Không copy một CI có thứ tự **A−B** rồi gọi là **B−A**. Trong bài, ta tính explicit `B-A` để tránh nhập nhằng.

### 12.3. Ngưỡng kinh tế và ví dụ outcome liên tục

```r
eligible_month <- 50000
margin_per_extra_conversion <- 200000
rollout_cost <- 250000000

break_even <- rollout_cost / (
  eligible_month * margin_per_extra_conversion
)
net_point <- eligible_month * delta *
  margin_per_extra_conversion - rollout_cost

net_range_conditional <- eligible_month * ci_diff *
  margin_per_extra_conversion - rollout_cost

stopifnot(
  isTRUE(all.equal(break_even, 0.025)),
  isTRUE(all.equal(net_point, 50000000)),
  net_range_conditional[1] < 0,
  net_range_conditional[2] > 0
)

# Ví dụ khác độc lập: mean thời gian phản hồi.
n_a2 <- 40
n_b2 <- 40
mean_a2 <- 18
mean_b2 <- 14
sd_a2 <- 10
sd_b2 <- 8

diff_minutes <- mean_b2 - mean_a2
v_a <- sd_a2^2/n_a2
v_b <- sd_b2^2/n_b2
se_welch <- sqrt(v_a+v_b)
df_welch <- (v_a+v_b)^2 / (
  v_a^2/(n_a2-1) + v_b^2/(n_b2-1)
)
ci_welch <- diff_minutes + c(-1,1) *
  qt(0.975,df_welch)*se_welch

pooled_sd <- sqrt(
  ((n_a2-1)*sd_a2^2+(n_b2-1)*sd_b2^2)
  /(n_a2+n_b2-2)
)
d <- diff_minutes/pooled_sd

stopifnot(diff_minutes == -4)
stopifnot(isTRUE(all.equal(se_welch,sqrt(4.1))))
stopifnot(ci_welch[1] < -7.9, ci_welch[2] > -0.1)
stopifnot(isTRUE(all.equal(d,-4/sqrt(82))))

print(list(
  break_even_pp=100*break_even,
  net_point_vnd=net_point,
  net_range_conditional_vnd=net_range_conditional,
  diff_minutes=diff_minutes,
  ci_welch_minutes=ci_welch,
  cohen_d=d
))
```

R và Python ở bài này phải cho **kết quả số học gần như giống nhau** khi cùng dùng công thức Wald, log RR và Welch. Sự khác nhau ở mức làm tròn không thay đổi nội dung; khác biệt lớn thường gợi ý **đổi chiều A−B/B−A**, dùng CI khác thuật toán hoặc nhầm điểm % với % tương đối.

## 13. Mẫu báo cáo kết quả kiểm định hoàn chỉnh

Một báo cáo có thể dùng cấu trúc sau:

### 13.1. Câu hỏi và thiết kế

> “Chúng tôi so sánh biểu mẫu A và B qua thử nghiệm phân nhóm ngẫu nhiên ở cấp người dùng, mỗi nhóm 1.000 người đủ điều kiện. Outcome chính là có ít nhất một đặt thuê hợp lệ trong vòng bảy ngày từ khi được phân nhóm. Các cohort đã đủ cửa sổ kết quả; phân tích theo nhóm được gán (ITT).”

### 13.2. Kết quả và effect size

> “A có 100/1.000 người đặt thuê (10,0%), B có 130/1.000 (13,0%). Chênh lệch ước lượng **B−A = +3,0 điểm phần trăm**, tương đương **+30% relative lift** và **RR = 1,30**.”

### 13.3. CI, p-value và giả định

> “CI Wald hai phía 95% cho chênh lệch tuyệt đối là **+0,21 đến +5,79 pp**. Kiểm định z hai tỷ lệ gộp dưới giả thuyết không hiệu ứng cho **p ≈ 0,035**. Đây là các xấp xỉ dưới giả định nhóm/người dùng được đo đúng, độc lập và quy trình phân nhóm hợp lệ; cần đối soát SRM, event trùng, đơn hủy và dữ liệu đến muộn. CI Wald có hạn chế khi tỷ lệ sát biên hoặc mẫu nhỏ.”

### 13.4. Ý nghĩa thực tế

> “Với giả định 50.000 người/tháng, lãi đóng góp thêm 200.000 VND trên mỗi người chuyển đổi tăng thêm và 250 triệu VND chi phí tháng, ngưỡng hòa vốn là **+2,5 pp**. Mức tăng điểm **+3,0 pp** dự phóng lợi ích thuần khoảng **+50 triệu VND/tháng**; tuy nhiên, **CI vẫn có các giá trị dưới ngưỡng hòa vốn**, nên bằng chứng kinh tế còn bất định. Không suy ra xác suất ROI dương từ CI này.”

### 13.5. Khuyến nghị và điều kiện

> “Chưa nên chỉ dựa vào p-value để quyết định rollout toàn bộ. Đề xuất kiểm tra guardrails (hủy đơn, hỗ trợ, thanh toán), đối soát cohort và phân khúc, cập nhật giả định kinh tế, sau đó chọn thử nghiệm bổ sung hoặc triển khai có kiểm soát theo mức chấp nhận rủi ro được thống nhất.”

**Đây là một báo cáo hoàn chỉnh hơn một dòng “B thắng, p < 0,05”.** Nó giúp người đọc phân biệt **bằng chứng thống kê** với **quyết định vận hành**.

### 13.6. Mẫu bảng cho dashboard quyết định

| Trường bắt buộc | Giá trị minh họa | Chú giải |
|---|---|---|
| Câu hỏi chính | B có tăng `booked_7d`? | Ghi mục tiêu và population |
| Unit | Người dùng đủ điều kiện | Một người một nhóm |
| Mẫu số A/B | 1.000 / 1.000 | Dữ liệu đã trưởng thành |
| Tử số A/B | 100 / 130 | Booking hợp lệ, không đếm đơn hủy |
| Tỷ lệ A/B | 10,0% / 13,0% | Tỷ lệ theo người |
| Effect size chính | +3,0 pp | B−A |
| Effect tương đối bổ sung | +30%, RR=1,30 | Không nhầm với pp |
| CI chính | Wald 95%: [+0,21;+5,79] pp | Công khai phương pháp |
| Kiểm định | z hai tỷ lệ, p≈0,035, hai phía | `\alpha=0,05` đã chốt |
| Ngưỡng kinh tế | +2,5 pp | Dựa vào chi phí/margin giả định |
| Kết luận về ngưỡng | CI **chưa nằm toàn bộ trên 2,5 pp** | ROI còn bất định |
| Guardrails | **Chưa có số liệu trong ví dụ** | Không bịa trạng thái PASS |
| Hành động | Kiểm tra thêm và quyết định theo rủi ro | Không chỉ nhìn p-value |

Nếu guardrails hoặc thông tin nền không được cung cấp, phải ghi **“chưa đủ dữ liệu”**, không tự đánh dấu đạt.

## 14. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| Chỉ báo p-value, không báo effect size | Người ra quyết định không biết lợi ích lớn bao nhiêu. | Báo chênh lệch **có đơn vị gốc**, CI và quy mô mẫu. |
| Viết “tăng 30 điểm %” khi từ 10% lên 13% | Phóng đại tác động gấp mười. | **+3 pp = +30% tương đối**. |
| Đọc OR=1,345 thành xác suất tăng 34,5% | Nhầm odds với risk/probability. | Báo riêng **RR=1,30** và **OR≈1,345**. |
| Gọi p=0,035 là xác suất H0 đúng 3,5% | Hiểu sai xác suất có điều kiện của kiểm định. | Diễn giải p dưới **giả định H0**. |
| Coi CI là khoảng dự báo cho mỗi người dùng | Trộn CI của tham số với biến động cá nhân. | Phân biệt **parameter CI**, prediction interval và outcome 0/1. |
| CI > 0 thì khẳng định lợi nhuận chắc chắn dương | Bỏ qua ngưỡng kinh tế và bất định vận hành. | So CI với **`\delta_{\min}`**, mô hình margin và guardrails. |
| p>0,05 được hiểu hai biến thể tương đương | Thiếu bằng chứng không đồng nghĩa không hiệu ứng. | Thiết kế equivalence/noninferiority theo biên định trước. |
| Dùng ngưỡng 2,5 pp như mức `\alpha=0,025` | Trộn độ lớn kinh tế và xác suất sai lầm kiểm định. | Ghi đơn vị **pp** cho ngưỡng lợi ích và số thực cho alpha. |
| So người có đặt thuê trên **phiên** thay vì trên người | Trộn grain; người nhiều phiên có trọng số cao hơn. | Chuẩn hóa dữ liệu về một người được phân nhóm. |
| Gộp đơn hủy/thanh toán thất bại vào conversion | Tử số không đúng data contract. | Chốt trạng thái booking và audit theo nguồn. |
| So cohort 7 ngày chưa đủ trưởng thành | Gán người đến muộn thành không chuyển đổi. | Chỉ dùng cohort đủ cửa sổ/độ trễ hoặc phương pháp đúng censoring. |
| Chỉ xem phân khúc có p<0,05 | Chọn lọc kết quả sau nhiều thử nghiệm. | Báo toàn bộ kiểm tra và điều chỉnh multiplicity khi phù hợp. |
| Đánh giá A/B ở cấp phiên khi randomization cấp user | SE có thể thấp giả vì phiên cùng người phụ thuộc. | Phân tích ở cấp user hoặc phương pháp cluster-aware. |
| Dừng thử nghiệm ngay khi p vừa thấp | Inflated type I error nếu dùng fixed-horizon test lặp lại. | Chốt lịch nhìn/dừng hoặc phương pháp sequential đúng. |
| Ánh xạ CI của delta thành “CI 95% lợi nhuận tương lai” | Bỏ qua bất định chi phí, khối lượng và drift. | Ghi rõ **kịch bản có điều kiện**; nếu cần, mô hình hóa thêm các nguồn bất định. |
| Đổi phương pháp CI để vượt mốc 0 hoặc hòa vốn | Cherry-picking thủ tục suy luận. | Chốt phương pháp trước, báo sensitivity minh bạch. |
| Chỉ báo Cohen's d không báo phút | Khó liên hệ tới giá trị vận hành. | Ưu tiên mean difference **phút**, bổ sung SMD khi có ích. |

## 15. Bài tập tự luyện

Các bài **1–8** dùng bộ dữ liệu A/B chính (`n_A=n_B=1000`, `x_A=100`, `x_B=130`). Các bài có tình huống thay đổi được ghi rõ và **không tự gộp** vào thử nghiệm chính.

### Bài 1 — Effect size tuyệt đối và tương đối

Tính tỷ lệ đặt thuê A/B, absolute lift theo **điểm phần trăm**, relative lift theo **% so A**, và risk ratio. Viết một câu báo cáo tránh nhầm `+3 pp` với `+3%`.

### Bài 2 — Odds ratio

Từ 100 người đặt thuê/900 người không đặt ở A và 130/870 ở B, tính odds mỗi nhóm và OR. Vì sao không được viết “xác suất B tăng 34,5%” dựa vào OR?

### Bài 3 — CI cho chênh lệch hai tỷ lệ

Tính `SE` Wald không gộp, rồi CI 95% dùng `1,96`. CI có chứa `0` không? Nếu sử dụng công thức Wald, có thể nói gì và **chưa thể nói gì** về tác động?

### Bài 4 — p-value

Cho `p_{\mathrm{pool}}=0{,}115` và kiểm định hai phía `H_0:p_B-p_A=0`. Tính thống kê z gộp và p-value xấp xỉ. Viết một cách diễn giải p-value đúng và một cách diễn giải sai.

### Bài 5 — Ngưỡng kinh tế

Giả định 50.000 người đủ điều kiện/tháng, margin 200.000 VND cho mỗi conversion bổ sung, chi phí cố định 250 triệu VND. Tính ngưỡng `\delta_{\min}`, số conversion bổ sung và lợi ích thuần theo ước lượng điểm `+3 pp`.

### Bài 6 — Đưa CI vào quyết định

Với CI `[+0,21;+5,79]` pp và hòa vốn `+2,5` pp, hãy chỉ rõ CI có nằm hoàn toàn trên `0` và nằm hoàn toàn trên **ngưỡng hòa vốn** không. Tại sao **p<0,05** vẫn chưa bảo đảm ROI dương?

### Bài 7 — Mẫu lớn nhưng hiệu ứng nhỏ

Một ca riêng có 10.000 người mỗi nhóm, A=1.000 người đặt thuê, B=1.100. Tính effect size tuyệt đối, tương đối và so CI Wald xấp xỉ `[+0,15;+1,85]` pp với ngưỡng kinh tế +2,5 pp. Có nên nói “B đáng triển khai” chỉ vì CI không chứa 0 không?

### Bài 8 — Mẫu nhỏ nhưng kết quả ước lượng lớn

Một ca riêng có 100 người mỗi nhóm, A=10 người đặt thuê, B=16. Effect size là bao nhiêu pp? CI Wald xấp xỉ `[−3,29;+15,29]` pp. Vì sao p>0,05 hoặc CI chứa 0 **không** chứng minh B và A tương đương?

### Bài 9 — Sửa lỗi đo lường có bằng chứng

Giả sử trong nhóm B của thử nghiệm chính có **10 người bị đếm nhầm là chuyển đổi do đơn đã hủy**; log đã xác minh. Tính lại tỷ lệ B, chênh lệch tuyệt đối và dự phóng lợi ích thuần theo cùng các giả định kinh tế. Phân biệt thao tác **sửa số liệu theo định nghĩa** với chọn một metric mới sau khi xem kết quả.

### Bài 10 — Outcome liên tục

Một thử nghiệm khác có 40 quan sát độc lập mỗi nhóm, A mean=18 phút, SD=10 phút, B mean=14 phút, SD=8 phút. Tính mean difference B−A, SE Welch và Cohen's d (SD gộp). Nếu giảm ít nhất 5 phút mới có ý nghĩa thực tế, ước lượng điểm có đạt ngưỡng không?

### Bài 11 — CI và diễn giải frequentist

Phát biểu nào đúng?

1. “Có 95% xác suất hiệu ứng thật nằm trong CI vừa tính.”
2. “Nếu lặp lại thủ tục lấy mẫu và tạo CI hợp lệ vô số lần, khoảng 95% các CI đó sẽ bao phủ tham số cố định.”
3. “Vì CI của B−A nằm trên 0, 95% người dùng cá nhân sẽ có chuyển đổi tốt hơn.”

Giải thích từng câu.

### Bài 12 — Guardrail và multiplicity

Nhóm thử nghiệm xem 20 phân khúc, tìm một phân khúc có p=0,03 rồi chỉ báo phân khúc này. Đồng thời guardrail tỷ lệ hủy có p=0,30. Có đủ cơ sở khẳng định “phân khúc đó thắng” và “hủy đơn không bị ảnh hưởng” không? Cần bổ sung loại phân tích nào?

### Bài 13 — Chọn đơn vị thống kê

Thử nghiệm ngẫu nhiên theo **người dùng**, nhưng một user có 10 phiên và user khác có 1 phiên. Nếu dùng `COUNT(*)` trên bảng phiên để tính tỷ lệ booking rồi áp dụng z-test như có 10 người độc lập, kết luận có vấn đề gì? Hãy đề xuất grain đúng.

### Bài 14 — Viết báo cáo cho quyết định

Hãy viết đoạn 5–7 câu gồm: (i) KPI và mẫu số, (ii) effect size tuyệt đối/tương đối, (iii) CI và p-value, (iv) ngưỡng kinh tế, (v) guardrail/giới hạn, (vi) bước tiếp theo. Tránh câu “B thắng tuyệt đối”.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1.** A=`100/1000=10\%`; B=`130/1000=13\%`. Absolute lift `0{,}13-0{,}10=+0{,}03` tức **+3 pp**. Relative lift `0{,}03/0{,}10=+30\%`; `RR=1{,}30`. Câu đúng: “B cao hơn A **3 điểm phần trăm**, tương đương **30% so mức nền A**.”

**Bài 2.** Odds A `100/900≈0{,}1111`, odds B `130/870≈0{,}1494`, `OR=(130/870)/(100/900)≈1{,}345`. OR là **tỷ số odds**, không phải risk ratio. Xác suất chuyển đổi tương đối tăng theo `RR-1=30\%`, không phải 34,5%.

**Bài 3.** `SE=\sqrt{0{,}10(0{,}90)/1000+0{,}13(0{,}87)/1000}\approx0{,}01425`. CI `0{,}03±1{,}96\times0{,}01425` ≈ **[+0,21;+5,79] pp**. Không chứa 0 theo phương pháp Wald, nhưng không chứng minh từng tháng sau đều tốt, không tự đảm bảo hiệu quả kinh tế và còn phụ thuộc giả định.

**Bài 4.** `z≈2{,}10`, p hai phía khoảng **0,035**. Đúng: “Dưới `H_0` không có chênh lệch và các giả định kiểm định, kết quả cực đoan ít nhất như vậy xảy ra với xác suất khoảng 3,5%.” Sai: “Có 3,5% xác suất `H_0` đúng.”

**Bài 5.** Ngưỡng `250.000.000/(50.000\times200.000)=0{,}025=+2{,}5 pp`. Điểm ước lượng +3 pp → **1.500 conversion bổ sung kỳ vọng**, margin **300 triệu**, net **+50 triệu VND/tháng** nếu mọi giả định giữ nguyên.

**Bài 6.** CI **toàn bộ trên 0**, nhưng trải từ **dưới** đến **trên** mức +2,5 pp. Do đó còn khả năng hiệu ứng thực tế theo model **không đạt hòa vốn**. p-value nói về bằng chứng chống giả thuyết không hiệu ứng, không là xác suất sinh lợi và không bao gồm chi phí/guardrails.

**Bài 7.** A=10%, B=11%, **+1 pp**, relative lift **+10%**, CI khoảng **[+0,15;+1,85] pp**. Cả khoảng **dưới ngưỡng +2,5 pp** của ví dụ, nên mặc dù có bằng chứng chênh lệch dương trong mô hình, không tự suy ra đủ đáng triển khai theo điều kiện kinh tế đã chốt.

**Bài 8.** A=10%, B=16%, **+6 pp**, CI Wald khoảng **[−3,29;+15,29] pp**. Khoảng chứa cả không hiệu ứng và lợi ích lớn; chưa đủ chính xác để khẳng định hiệu ứng theo mốc 0, nhưng cũng **không chứng minh tương đương**. Cần thiết kế kiểm định tương đương/noninferiority nếu mục tiêu là khẳng định “không khác biệt đáng kể”.

**Bài 9.** Khi 10 B booking bị xác minh không hợp lệ, B có **120/1000=12%**, absolute lift **+2 pp**. Dự phóng `50.000\times0{,}02\times200.000-250.000.000 = -50.000.000` VND/tháng. Đây là **sửa lỗi theo metric đã chốt**; không được tùy ý thay outcome để chọn kết quả mong muốn.

**Bài 10.** `\Delta_\mu=14-18=-4` phút; `SE=\sqrt{10^2/40+8^2/40}=\sqrt{4{,}1}\approx2{,}025` phút. `s_{\mathrm{pooled}}=\sqrt{82}\approx9{,}055` phút; `d=-4/\sqrt{82}\approx-0{,}442`. Nếu cần giảm **ít nhất 5 phút**, điểm −4 **chưa đạt**. CI Welch xấp xỉ **[−8,04;+0,04]** phút cho thấy độ bất định.

**Bài 11.** Chỉ **(2)** là diễn giải frequentist đúng của một **thủ tục CI hợp lệ**. (1) không phải cách đọc xác suất chuẩn sau khi cố định khoảng và tham số; (3) nhầm CI của effect parameter với outcome riêng của từng cá nhân.

**Bài 12.** Không đủ. Chọn một phân khúc có p thấp nhất sau **20 phép thử** dễ tạo phát hiện tình cờ; phải điều chỉnh/đánh dấu phân tích khám phá và kiểm tra **interaction** nếu muốn so hiệu ứng giữa nhóm. Guardrail p=0,30 **không chứng minh không bị ảnh hưởng**; cần CI và biên an toàn/noninferiority đã định trước khi muốn chứng minh không kém hơn.

**Bài 13.** Bảng phiên gán trọng số lớn hơn cho user có nhiều phiên, làm thay đổi estimand và phá giả định độc lập nếu coi mỗi phiên như một người. Nên đưa về **một dòng/user_id được phân nhóm**, `booked_7d=1` nếu có ít nhất một booking hợp lệ, rồi tính tỷ lệ A/B ở cấp user; nếu cần metric phiên, dùng thiết kế/SE đúng cụm và nêu estimand mới.

**Bài 14.** Ví dụ: “Thử nghiệm phân nhóm theo người dùng có 1.000 người ở mỗi nhánh, đã đủ cửa sổ 7 ngày. A có 100 người đặt thuê (10%), B có 130 (13%): effect size **+3 pp**, relative lift **+30%**. CI Wald hai phía 95% của absolute lift là **[+0,21;+5,79] pp**, kiểm định z gộp cho p≈0,035. Điểm ước lượng vượt ngưỡng hòa vốn giả định **+2,5 pp**, nhưng CI còn bao gồm các hiệu ứng thấp hơn ngưỡng đó. Guardrails và một số giả định kinh tế chưa có dữ liệu xác minh. Cần audit tracking/booking, đánh giá hủy đơn và chi phí rồi quyết định thử nghiệm thêm hay rollout có kiểm soát.”

</details>

## Checklist trước khi trình bày kết quả

- [ ] **Population, estimand, thời gian quan sát, đơn vị phân nhóm và đơn vị phân tích** đã định nghĩa rõ.
- [ ] Có **tử số, mẫu số, mức nền** A/B và xác nhận cohort đã đủ cửa sổ kết quả.
- [ ] Effect size chính có **đơn vị gốc**, ghi hướng tốt/xấu, không trộn **pp với % tương đối**.
- [ ] Nếu báo RR/OR, giải thích đúng **xác suất** và **odds**, không thay thế lẫn nhau.
- [ ] Có CI với **mức tin cậy, phương pháp, giả định**; nếu cần, ghi lựa chọn phương pháp khác cho tỷ lệ nhỏ.
- [ ] Có giả thuyết, **p-value, số phía, mức `\alpha`** và thủ tục tính rõ ràng.
- [ ] Không suy diễn “p-value = xác suất giả thuyết đúng/sai”, và không coi CI là bảo đảm.
- [ ] Đã xác định **`\delta_{\min}` từ tác động kinh tế/giá trị người dùng**, không lẫn với MDE hoặc alpha.
- [ ] Đã so CI với cả **0** và **ngưỡng hiệu quả tối thiểu** theo chiều có lợi.
- [ ] Nếu có dự phóng lợi nhuận, ghi các **giả định về quy mô, margin, chi phí, drift** và không gọi đó là PI tương lai.
- [ ] **Guardrails** được đo và giải thích; không kết luận an toàn chỉ từ p>0,05.
- [ ] Đã kiểm tra **SRM, dedupe, đơn hủy, tracking, missing, event trễ, ITT và độc lập**.
- [ ] Có kiểm soát/ghi nhận **peeking, nhiều chỉ số, nhiều phân khúc**.
- [ ] Đã phân biệt **kết luận mô tả**, **suy luận thống kê**, **tác động nhân quả** và **quyết định triển khai**.
- [ ] Mọi hạn chế và bước xác minh tiếp theo đều xuất hiện trong báo cáo, không bị che bởi nhãn “thắng/thua”.

## Ghi nhớ

**Báo cáo kiểm định có giá trị không chỉ trả lời “có khác 0 hay không?”, mà phải nói “khác bao nhiêu, bất định đến đâu, có đủ đáng làm không?”** Với thử nghiệm giả định 1.000 người mỗi nhóm, A đạt **10%**, B đạt **13%**, tức **+3 điểm phần trăm** hay **+30% tương đối**; CI Wald 95% khoảng **[+0,21;+5,79] pp**, kiểm định z hai phía cho **p≈0,035**. Tuy nhiên, ngưỡng hòa vốn kinh tế giả định là **+2,5 pp**, và CI **vẫn đi qua ngưỡng này**: bằng chứng thống kê về chênh lệch dương chưa đủ để bảo đảm quyết định triển khai có lợi nhuận. Hãy báo **effect size, CI, p-value, ngưỡng thực tế, guardrails và giả định**, sau đó mới đưa khuyến nghị có căn cứ trong **DATA_ANALYTICS**.
