# So sánh cách trả lời câu hỏi của suy luận Bayes và suy luận tần suất

> **Chương:** Suy luận Bayes nâng cao  
> **Phạm vi:** DATA_ANALYTICS — chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ.

## 1. Cùng dữ liệu, hai cách trả lời câu hỏi kinh doanh

Một nhóm sản phẩm của **nền tảng cho thuê giả định** thử hai giao diện xác nhận đơn: phiên bản đang dùng **A** và phiên bản mới **B**. Trong số 100 người được phân bổ A, 40 người hoàn tất thuê trong 14 ngày; ở B là 50 trên 100 người.

Chênh lệch quan sát là **+10 điểm phần trăm** theo hướng B. Nhóm sản phẩm muốn trả lời:

- “Nếu B không tạo khác biệt thật, chênh lệch quan sát lớn như vậy có bất thường không?”
- “Dựa trên dữ liệu **và những giả định đã công bố**, xác suất B có tỷ lệ hoàn tất cao hơn A là bao nhiêu?”
- “Khả năng lợi ích của B vượt **+5 điểm phần trăm** là bao nhiêu?”
- “Bất định về hiệu ứng lớn đến đâu, và cần làm gì trước khi triển khai?”

Những câu hỏi này gần nhau nhưng **không tương đương**.

**Suy luận tần suất (frequentist inference)** thường mô tả dữ liệu như những mẫu có thể được tạo lại từ một cơ chế; tham số quần thể được coi là cố định nhưng chưa biết. P-value, kiểm định và khoảng tin cậy được đánh giá bằng **tính chất khi lặp lại quy trình lấy mẫu**.

**Suy luận Bayes (Bayesian inference)** biểu diễn bất định về tham số bằng **phân phối xác suất hậu nghiệm**, cập nhật từ phân phối tiên nghiệm và likelihood theo định lý Bayes. Nó cho phép phát biểu xác suất **có điều kiện trên dữ liệu và mô hình**, như \(P(p_B>p_A\mid D,\mathcal M)\).

**Không có phương pháp nào tự sửa được dữ liệu sai, đo lường sai, phân bổ thử nghiệm sai hoặc lựa chọn mẫu thiên lệch.** Bài này so sánh **điều mà mỗi phương pháp có thể trả lời hợp lệ** và cách kết nối kết quả với quyết định kinh doanh.

### Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **tham số**, **ước lượng mẫu**, **likelihood**, **prior** và **posterior**.
2. Đặt đúng câu hỏi mà **p-value** và **khoảng tin cậy tần suất** có thể trả lời.
3. Tính hậu nghiệm **Beta–Binomial**, xác suất B vượt A và khoảng đáng tin cậy (*credible interval*).
4. Giải thích vì sao \(p>0{,}05\) và xác suất hậu nghiệm \(P(B>A)>0{,}9\) có thể cùng xuất hiện mà **không mâu thuẫn**.
5. Đánh giá ảnh hưởng của **prior**, **Bayes factor**, **mốc lợi ích kinh doanh** và hàm mất mát.
6. Nhận diện giới hạn của hai hướng khi dữ liệu bị chọn lọc, theo dõi chưa đủ, thử nhiều giả thuyết hoặc dừng theo kết quả.
7. Tái lập phép tính bằng **Python hoặc R**, viết đoạn kết luận minh bạch về bằng chứng và mức bất định.

## 2. Đặt chung một quần thể, một estimand và một bộ dữ liệu

Để so sánh công bằng, ta **không đổi dữ liệu hoặc KPI giữa hai phương pháp**.

| Thành phần | Quy ước xuyên suốt |
| --- | --- |
| Đơn vị phân bổ A/B | **Một người dùng**, ngẫu nhiên hóa ở cấp user |
| Đơn vị phân tích | **Một người dùng**, đúng một outcome |
| Người đủ điều kiện | Được xác minh trước phân bổ, không phải tài khoản test |
| Chỉ số `completed_14d` | 1 nếu có **ít nhất một** đơn COMPLETED hợp lệ trong 14 ngày từ phân bổ, ngược lại 0 |
| Mẫu số | Toàn bộ người đủ điều kiện đã được phân bổ, theo **intention-to-treat (ITT)** |
| Độ chín dữ liệu | Mọi user đã đủ 14 ngày quan sát và sự kiện nguồn đã hoàn chỉnh tại cutoff |
| Cỡ mẫu | 100 người A, 100 người B; không có cụm và không có phụ thuộc giữa các user trong mô hình minh họa |
| Quần thể muốn suy luận | Người đủ điều kiện **theo thiết kế và thời kỳ thử nghiệm**, chưa tự mở rộng sang mọi khách tương lai |
| Hiệu ứng quan tâm | \(\Delta=p_B-p_A\), đơn vị phần tỷ lệ hoặc **điểm phần trăm** |
| Mốc không khác biệt | \(\Delta=0\) |
| Mức lợi ích thực hành | \(\Delta>0{,}05\), tức B tăng **hơn 5 điểm phần trăm**, chỉ là giả định kinh doanh |
| Ngưỡng frequentist minh họa | Kiểm định hai phía \(\alpha=0{,}05\), xác định trước |
| Mô hình Bayes minh họa | Hai likelihood nhị thức và hai prior Beta độc lập, công bố trước khi xem số liệu |

**Số liệu giả định**, không phải kết quả từ sản phẩm thực:

| Phiên bản | Người đã phân bổ `n` | Người COMPLETED trong 14 ngày `x` | Không COMPLETED | Tỷ lệ mẫu |
| --- | ---: | ---: | ---: | ---: |
| A | **100** | **40** | 60 | **40%** |
| B | **100** | **50** | 50 | **50%** |
| **Tổng** | **200** | **90** | **110** | **45% gộp** |

Ước lượng hiệu ứng trong mẫu:

\[
\hat p_A=\frac{40}{100}=0{,}40,\qquad
\hat p_B=\frac{50}{100}=0{,}50,
\]

\[
\boxed{\hat\Delta=\hat p_B-\hat p_A=0{,}10
=+10\ \text{điểm phần trăm}.}
\]

Đây là **một chênh lệch mẫu đã quan sát**, chưa phải khẳng định về hiệu ứng thật của quần thể.

### 2.1. Tại sao không lấy “số đơn” làm đơn vị?

Một người có ba đơn hoàn tất vẫn chỉ đóng góp `completed_14d=1`. Nếu JOIN bảng user với bảng sự kiện đơn rồi đếm dòng, user có nhiều sự kiện sẽ được nhân trọng số ngầm. Khi đó cả z-test lẫn mô hình Beta–Binomial đều có thể cho **bất định quá nhỏ** vì số quan sát bị phóng đại.

### 2.2. Vì sao phải giữ cùng thời điểm chốt?

Nếu B nhận người dùng muộn hơn và nhiều user B mới được theo dõi ba ngày, coi họ là chưa hoàn tất sẽ tạo lỗi đo. **Suy luận Bayes cũng không thể bù lại cửa sổ KPI bị lệch** chỉ bằng việc chọn prior. Phải hoàn thiện tập dữ liệu hoặc chọn mô hình thời gian đến sự kiện phù hợp cho cả A/B.

## 3. Trước khi tính, phải xác định câu hỏi suy luận là gì

| Người quản lý hỏi | Frequentist thường trả lời thế nào? | Bayes thường trả lời thế nào? |
| --- | --- | --- |
| “Có bằng chứng khác biệt so với 0 không?” | Kiểm định \(H_0:\Delta=0\), p-value, khoảng tin cậy | Phân phối hậu nghiệm của \(\Delta\); xác suất một khoảng/chiều; có thể so mô hình bằng Bayes factor |
| “B cao hơn A khả năng bao nhiêu?” | Không suy trực tiếp ra \(P(\Delta>0\mid D)\) từ p-value | Tính \(P(\Delta>0\mid D,\mathcal M)\) với prior và likelihood đã chốt |
| “Hiệu ứng có thể lớn đến mức nào?” | Ước lượng \(\hat\Delta\), khoảng tin cậy có tính bao phủ qua lặp mẫu | Trung bình/trung vị và khoảng đáng tin cậy của posterior |
| “Lợi ích vượt +5 pp có khả năng bao nhiêu?” | Khoảng tin cậy/kiểm định một phía **cho ngưỡng +5 pp**, với kiểm soát lỗi đã chốt | Tính trực tiếp \(P(\Delta>0{,}05\mid D,\mathcal M)\) |
| “Có nên ra mắt không?” | Kết hợp bằng chứng thống kê, chi phí, ngưỡng giá trị, guardrails và rủi ro | Có thể tính **lợi ích kỳ vọng và xác suất thiệt hại** theo phân phối hậu nghiệm và utility/loss |
| “Phát hiện có thể lặp lại ở cohort mới không?” | Kiểm định thiết kế, phân tích độ nhạy/khả năng tổng quát hóa, dữ liệu xác nhận | Posterior predictive **theo mô hình**, cộng kiểm tra mô hình và khả năng chuyển sang cohort mới |
| “Kết quả sai có xác suất bao nhiêu?” | \(\alpha\), power và các lỗi **của quy trình** qua nhiều lần lặp | Xác suất hậu nghiệm của các trạng thái/mức lỗ **theo prior và mô hình**; không tự bằng FWER/FDR |

**Không nên biến bảng này thành câu “Bayes luôn tốt hơn” hoặc “frequentist không thể hỗ trợ ra quyết định”.** Frequentist có thể dùng hiệu ứng, khoảng tin cậy, kiểm định theo ngưỡng, phương án tuần tự và lý thuyết quyết định; Bayes có thể xét các mô hình lựa chọn và kiểm soát hậu quả quyết định. Khác biệt là **cách định nghĩa xác suất và các bảo đảm được tuyên bố**.

## 4. Frequentist: tham số cố định, dữ liệu biến động qua lần lấy mẫu

Trong suy luận tần suất, \(p_A\) và \(p_B\) là hai **tham số chưa biết nhưng cố định** cho quần thể/mô hình được xác định. Nếu lặp lại cơ chế phân bổ và thu thập dữ liệu nhiều lần, số người hoàn tất \((X_A,X_B)\) và ước lượng \(\hat\Delta\) sẽ dao động.

Trong mô hình nhị thức độc lập:

\[
X_A\sim\operatorname{Binomial}(n_A,p_A),\qquad
X_B\sim\operatorname{Binomial}(n_B,p_B).
\]

**Điều quan sát** ở đây là \(X_A=40\), \(X_B=50\). Điều chưa biết là \(p_A,p_B\) và \(\Delta=p_B-p_A\).

Để hỏi có khác biệt so với bằng nhau không, đặt:

\[
H_0:p_B-p_A=0,\qquad
H_1:p_B-p_A\ne0.
\]

Ý nghĩa của \(H_0\) là **xác suất hoàn tất mục tiêu bằng nhau**, không phải tỷ lệ hoàn tất bằng 0%, cũng không phải hai tỷ lệ mẫu chắc chắn phải bằng nhau.

Đại lượng kiểm định được xây từ chênh lệch quan sát và **mức dao động kỳ vọng nếu \(H_0\) đúng**, theo giả định của test.

### Những gì frequentist KHÔNG mặc nhiên làm

- Không gán một xác suất như “92%” cho giả thuyết \(\Delta>0\) chỉ từ p-value hai phía.
- Không coi p-value là xác suất \(H_0\) đúng.
- Không coi \(\alpha=5\%\) là “5% xác suất dự án ra mắt thất bại”.
- Không tự chứng minh tính tương đương A/B khi `p>0,05`.

Đó là các ngộ nhận về **điều kiện hóa xác suất**, không phải nhược điểm riêng của một công cụ phần mềm.

## 5. Frequentist: tính z-test hai tỷ lệ từ 40/100 và 50/100

Với hai nhóm độc lập và tần suất thành công/thất bại đủ cho xấp xỉ chuẩn, một kiểm định thường dùng là **pooled two-proportions z-test**.

Tỷ lệ gộp dưới \(H_0\):

\[
\hat p_{\mathrm{pool}}
=\frac{40+50}{100+100}
=\frac{90}{200}
=\boxed{0{,}45}.
\]

Sai số chuẩn **dưới null**:

\[
\begin{aligned}
\operatorname{SE}_0
&=\sqrt{\hat p_{\mathrm{pool}}(1-\hat p_{\mathrm{pool}})
  \left(\frac1{n_A}+\frac1{n_B}\right)}\\
&=\sqrt{0{,}45\cdot0{,}55(0{,}01+0{,}01)}\\
&=\sqrt{0{,}00495}
\approx\boxed{0{,}07036}.
\end{aligned}
\]

Thống kê:

\[
Z_{\mathrm{obs}}
=\frac{0{,}50-0{,}40}{0{,}07036}
\approx\boxed{1{,}421}.
\]

Kiểm định **hai phía** dưới phân phối chuẩn tắc \(N(0,1)\):

\[
p_{\mathrm{two-sided}}
=P(|Z|\ge1{,}421\mid H_0)
=2\,[1-\Phi(1{,}421)]
\approx\boxed{0{,}155}.
\]

Với \(\alpha=0{,}05\) đã xác định trước:

\[
0{,}155>0{,}05
\quad\Rightarrow\quad
\boxed{\text{Không bác bỏ }H_0}.
\]

### Diễn giải đúng

“Khi giả định hai tỷ lệ quần thể bằng nhau và các điều kiện của kiểm định được thỏa, chênh lệch dữ liệu lớn ít nhất như mức quan sát **không đủ hiếm** theo ngưỡng 5% hai phía đã chọn.”

**Không** nói “A và B giống nhau”, “có 15,5% xác suất H0 đúng” hoặc “B không thể tốt hơn”. Chưa bác bỏ H0 là kết luận về **độ mạnh bằng chứng so với một quy tắc kiểm định**, không phải bằng chứng sự khác biệt bằng 0.

### Nếu tính một phía?

Với thống kê dương và phép thử một phía \(H_1:p_B>p_A\), p-value xấp xỉ **0,0775**, cũng lớn hơn 0,05. Nhưng **không được chuyển từ hai phía sang một phía sau khi xem dữ liệu** để cố đạt ngưỡng. Chiều kiểm định là một phần của kế hoạch từ trước.

## 6. Frequentist: khoảng tin cậy 95% và ý nghĩa “95%”

Cho chênh lệch \(\Delta=p_B-p_A\), một **khoảng tin cậy Wald xấp xỉ** dùng sai số chuẩn không gộp:

\[
\operatorname{SE}_{\mathrm{unpooled}}
=\sqrt{
\frac{\hat p_A(1-\hat p_A)}{n_A}
+\frac{\hat p_B(1-\hat p_B)}{n_B}
}
=\sqrt{\frac{0{,}4\cdot0{,}6}{100}+
       \frac{0{,}5\cdot0{,}5}{100}}
=\boxed{0{,}07}.
\]

Khoảng tin cậy:

\[
\begin{aligned}
CI_{95\%}^{\mathrm{Wald}}
&=\hat\Delta\pm1{,}96\,\operatorname{SE}_{\mathrm{unpooled}}\\
&=0{,}10\pm1{,}96(0{,}07)\\
&=\boxed{[-0{,}0372,\ 0{,}2372]}.
\end{aligned}
\]

Tức **−3,72 đến +23,72 điểm phần trăm**; khoảng chứa **0**.

**Diễn giải frequentist:** Nếu lặp lại quy trình thu thập và dựng khoảng hợp lệ rất nhiều lần dưới các giả định tương ứng, **khoảng 95% các khoảng như vậy sẽ bao phủ tham số cố định**. Không được diễn giải trực tiếp “có 95% xác suất tham số cố định nằm trong chính khoảng vừa tính”.

### Một giới hạn của ví dụ

Wald CI là công thức **dễ theo dõi bằng tay**, không luôn cho độ bao phủ tốt, nhất là khi mẫu nhỏ hoặc tỷ lệ sát 0/1. Báo cáo chính thức có thể ưu tiên **Newcombe/score interval**, mô hình phù hợp hoặc phương pháp theo thiết kế random hóa; phải ghi rõ thủ tục thay vì coi mọi “CI 95%” là tương đương.

**Đặc biệt:** việc CI chứa 0 không chứng minh A và B tương đương. Chứng minh tương đương hoặc không thua kém cần **biên nghiệp vụ và giả thuyết riêng**.

## 7. Bayes: prior × likelihood → posterior

Bayes dùng cùng dữ liệu nhưng mô tả bất định của tham số bằng phân phối xác suất:

\[
\boxed{
p(\theta\mid D,\mathcal M)
=\frac{p(D\mid\theta,\mathcal M)
       p(\theta\mid\mathcal M)}
      {p(D\mid\mathcal M)}
}.
\]

Trong đó:

- \(\theta\) là tham số; ở bài này \(\theta=(p_A,p_B)\).
- \(D\) là **đúng dữ liệu** 40/100 và 50/100.
- \(p(D\mid\theta,\mathcal M)\) là **likelihood**, mô tả dữ liệu dưới các tham số/mô hình.
- \(p(\theta\mid\mathcal M)\) là **prior**, mô tả bất định trước dữ liệu của phép phân tích.
- \(p(D\mid\mathcal M)\) là **marginal likelihood** — hằng số chuẩn hóa khi đã chọn mô hình; quan trọng khi so mô hình bằng Bayes factor.
- \(p(\theta\mid D,\mathcal M)\) là **posterior**, phân phối bất định **sau khi cập nhật**.

Ký hiệu \(\mathcal M\) nhắc rằng mọi xác suất hậu nghiệm đều **có điều kiện trên giả định mô hình**, không phải chân lý phi điều kiện.

~~~mermaid
flowchart LR
    A["Định nghĩa KPI và estimand"] --> B["Likelihood của dữ liệu"]
    P["Prior được biện hộ và công bố"] --> U["Cập nhật Bayes"]
    B --> U
    U --> O["Posterior của pA, pB, Delta"]
    O --> E["P(Delta > 0), P(Delta > ngưỡng)"]
    O --> I["Credible interval, predictive"]
    E --> D["Utility, guardrails, quyết định"]
    I --> D
~~~

### “Prior” là một giả định cần giải trình, không phải ý kiến tùy tiện

Prior có thể dựa trên thí nghiệm lịch sử **có thể so sánh**, kiến thức chuyên gia được thu thập có hệ thống hoặc một quy ước yếu để làm điểm khởi đầu phân tích. Cần ghi rõ lý do, thời điểm chốt và **phân tích độ nhạy**.

Một prior yếu **không có nghĩa** “không đặt giả định”. Uniform trên tỷ lệ không đồng thời uniform trên log-odds, và một prior quá rộng có thể tạo hành vi không mong muốn khi so mô hình bằng Bayes factor.

## 8. Mô hình Beta–Binomial: cùng dữ liệu 40/100 và 50/100

Với \(X_g\sim\operatorname{Binomial}(n_g,p_g)\) và prior:

\[
p_g\sim\operatorname{Beta}(\alpha_g,\beta_g),
\quad \alpha_g>0,\ \beta_g>0,
\]

mật độ Beta là:

\[
f(p)
=\frac{p^{\alpha-1}(1-p)^{\beta-1}}
       {B(\alpha,\beta)},\qquad 0<p<1.
\]

Vì prior Beta **liên hợp** với likelihood nhị thức, posterior có công thức đóng:

\[
\boxed{
p_g\mid D_g
\sim\operatorname{Beta}(
\alpha_g+x_g,\ \beta_g+n_g-x_g).
}
\]

Ta chọn **prior minh họa độc lập**:

\[
p_A\sim\operatorname{Beta}(1,1),\qquad
p_B\sim\operatorname{Beta}(1,1).
\]

Đây là prior **uniform trên mỗi tỷ lệ p trong (0,1)**, không phải bằng chứng hai tỷ lệ bằng nhau. Giả định độc lập ở đây là **giữa hai tham số trước dữ liệu** theo mô hình; dữ liệu hai nhóm cũng được mô hình hóa độc lập có điều kiện trên tham số.

Sau quan sát:

\[
\boxed{p_A\mid D\sim\operatorname{Beta}(41,61)}
\]

vì A có 40 thành công, 60 không thành công, và

\[
\boxed{p_B\mid D\sim\operatorname{Beta}(51,51)}
\]

vì B có 50 thành công, 50 không thành công.

| Nhóm | Prior | Thành công/thất bại | Posterior | Trung bình posterior |
| --- | --- | --- | --- | ---: |
| A | Beta(1,1) | 40/60 | **Beta(41,61)** | \(41/102\approx40{,}196\%\) |
| B | Beta(1,1) | 50/50 | **Beta(51,51)** | \(51/102=50\%\) |

Trung bình hậu nghiệm:

\[
E[p_g\mid D_g]
=\frac{\alpha_g+x_g}{\alpha_g+\beta_g+n_g}.
\]

Do đó:

\[
\boxed{
E[\Delta\mid D]
=E[p_B\mid D]-E[p_A\mid D]
=0{,}50-\frac{41}{102}
=\frac{10}{102}
\approx0{,}09804.
}
\]

**Chú ý:** \(\hat\Delta=0{,}10\) là **chênh lệch tỷ lệ mẫu**; \(E[\Delta\mid D]\approx0{,}09804\) là **trung bình posterior** với **prior Beta(1,1)**. Chúng gần nhau nhưng **không cần bằng nhau**, đặc biệt khi mẫu nhỏ hoặc prior mạnh.

## 9. Bayes: xác suất B tốt hơn A thực sự là tích phân posterior

Câu hỏi “B có tỷ lệ hoàn tất quần thể cao hơn A không?” có thể viết trực tiếp:

\[
\boxed{
P(\Delta>0\mid D,\mathcal M)
=P(p_B>p_A\mid D,\mathcal M).
}
\]

Với posterior độc lập Beta ở mục 8:

\[
P(p_B>p_A\mid D)
=\int_0^1 f_A(a\mid D)
             [1-F_B(a\mid D)]\,da,
\]

với \(f_A\) là mật độ posterior của A và \(F_B\) là hàm phân phối tích lũy posterior của B.

**Ý nghĩa của biểu thức:** tại mỗi giá trị có thể có của \(p_A=a\), tính xác suất posterior \(p_B>a\), rồi lấy trung bình theo mọi khả năng \(a\) được posterior của A gán xác suất.

Với \(\operatorname{Beta}(41,61)\) và \(\operatorname{Beta}(51,51)\), tính tích phân số hoặc lấy mẫu posterior cho kết quả **xấp xỉ 0,92** (khoảng **92%**) cho **hướng** \(\Delta>0\) dưới prior/mô hình này.

\[
\boxed{P(\Delta>0\mid D,\mathcal M)\approx92\%.}
\]

**Không được suy ra 92% từ \(1-p/2\) hay \(1-p\).** Xác suất này đến từ **phân phối posterior cụ thể**, không phải phép biến đổi hợp lệ tổng quát của p-value.

### Chưa phải xác suất “triển khai B sẽ thành công”

Sự kiện \(\Delta>0\) là **B có xác suất hoàn tất 14 ngày cao hơn A trong quần thể/mô hình đã chọn**. Triển khai có thể tốn chi phí, ảnh hưởng KPI bảo vệ, khác cohort hoặc phát sinh rủi ro kỹ thuật. Xác suất **tác động dương** không đồng nghĩa xác suất **dự án thành công về kinh doanh**.

## 10. Bayes: xác suất vượt mức lợi ích kinh doanh và credible interval

Thay vì chỉ hỏi \(\Delta>0\), nhóm sản phẩm đặt ngưỡng có ý nghĩa thực hành là **+5 điểm phần trăm**:

\[
\boxed{
P(\Delta>0{,}05\mid D,\mathcal M).
}
\]

Với posterior của bài, tích phân là:

\[
P(\Delta>0{,}05\mid D)
=\int_0^{0{,}95} f_A(a\mid D)
    [1-F_B(a+0{,}05\mid D)]\,da.
\]

Khi tính số, giá trị xấp xỉ **0,76** trong ví dụ (tương đương khoảng **76%**), **thấp hơn** xác suất chỉ cần \(\Delta>0\) khoảng 92%. Đây là một khác biệt quan trọng giữa **“có cải thiện”** và **“cải thiện đủ lớn”**.

### Khoảng đáng tin cậy (credible interval)

Một khoảng **equal-tailed 95% posterior credible interval** cho \(\Delta\) có thể dựng bằng phân vị posterior:

\[
\boxed{
CrI_{95\%}=
[Q_{0{,}025}(\Delta\mid D),
 Q_{0{,}975}(\Delta\mid D)].
}
\]

Với prior Beta(1,1) và bộ mẫu này, lấy mẫu posterior cho khoảng gần **−4 đến +23 điểm phần trăm** (số chính xác phụ thuộc phép tính/làm tròn, hãy dùng code mục 19 để lấy các phân vị cụ thể).

**Diễn giải Bayes đúng:** theo prior, likelihood, dữ liệu và các giả định được nêu, posterior gán **95% xác suất** cho việc \(\Delta\) nằm trong khoảng credible đã tính.

Điều này **khác về diễn giải** với khoảng tin cậy frequentist ở mục 6, dù hai khoảng có thể rất gần nhau về **giá trị số** khi cỡ mẫu tương đối lớn và prior yếu.

### Một chiều và hai chiều phải nhất quán

Khoảng credible **95% hai phía** có thể chứa 0 trong khi \(P(\Delta>0\mid D)\approx92\%\). Không có mâu thuẫn: 92% chưa đạt mức **97,5%** thường tương ứng với điều kiện một phía của một khoảng equal-tailed 95% không chứa 0 ở đầu dưới.

**Không được lựa chọn quy tắc “posterior >90%” sau khi xem số liệu** rồi trình bày như ngưỡng quyết định đã đăng ký từ trước.

## 11. Hai kết quả tưởng ngược nhau nhưng không mâu thuẫn

Cùng **40/100 so với 50/100**, kết quả minh họa:

| Góc nhìn | Kết quả | Câu được phép nói |
| --- | --- | --- |
| Chênh lệch quan sát | **+10 điểm phần trăm** | B có tỷ lệ mẫu cao hơn A 10 pp |
| Frequentist p hai phía | **≈0,155** | Không bác bỏ null bằng nhau ở \(\alpha=0{,}05\) hai phía |
| Frequentist Wald CI 95% | **[−3,72; +23,72] pp** | Khoảng dựng theo quy trình 95% bao phủ qua lặp mẫu dưới giả định |
| Bayes posterior mean \(\Delta\) | **≈+9,80 pp** | Trung bình bất định về hiệu ứng theo prior Beta(1,1) |
| Bayes \(P(\Delta>0\mid D)\) | **≈92%** | Theo posterior, B có xác suất hoàn tất cao hơn A với xác suất khoảng 0,92 |
| Bayes \(P(\Delta>5\text{ pp}\mid D)\) | **≈76%** | Xác suất hiệu ứng vượt ngưỡng lợi ích thực hành khoảng 0,76 |
| Bayes credible interval 95% | **xấp xỉ −4 đến +23 pp** | 95% xác suất posterior nằm trong khoảng theo mô hình/prior |

**Tại sao không mâu thuẫn?**

- Frequentist hỏi về **mức độ bất thường của dữ liệu khi null đúng**, đánh giá theo thủ tục kiểm định đã chọn.
- Bayes hỏi về **bất định của tham số sau dữ liệu**, có điều kiện trên prior và likelihood.
- **Không bác bỏ \(H_0\)** không đồng nghĩa xác suất hiệu ứng dương là 0 hoặc chỉ 50%.
- **Xác suất hậu nghiệm khoảng 92%** không tự đồng nghĩa đạt tiêu chí “p hai phía <0,05”, không tạo ra bảo đảm frequentist về lỗi loại I.

**Không nên so p-value 0,155 với 92% như hai số trên cùng một thang xác suất.** Chúng là các xác suất **về hai sự kiện khác nhau, dưới hai mô hình suy luận khác nhau**.

## 12. Prior ảnh hưởng thế nào? Phân tích độ nhạy có cùng dữ liệu

Giữ nguyên **40/100 và 50/100**, thay **prior đã được công bố** cho hai nhóm bằng các prior Beta có tâm 0,5. Đây là một **phân tích độ nhạy**, không phải ba bộ dữ liệu khác nhau.

| Cấu hình | Prior của mỗi nhóm | Posterior A | Posterior B | \(E[\Delta\mid D]\) |
| --- | --- | --- | --- | ---: |
| **P1 — yếu/uniform trên p** | Beta(1,1) | Beta(41,61) | Beta(51,51) | **+9,80 pp** |
| **P2 — tập trung vừa quanh 0,5** | Beta(20,20) | Beta(60,80) | Beta(70,70) | **+7,14 pp** |
| **P3 — tập trung mạnh hơn quanh 0,5** | Beta(50,50) | Beta(90,110) | Beta(100,100) | **+5,00 pp** |

Số học:

\[
E[\Delta\mid D,\mathrm{P2}]
=\frac{70}{140}-\frac{60}{140}
=\frac{10}{140}
\approx0{,}07143,
\]

\[
E[\Delta\mid D,\mathrm{P3}]
=\frac{100}{200}-\frac{90}{200}
=0{,}05.
\]

**Các p-value frequentist của bộ dữ liệu giữ nguyên** trong ví dụ này, vì phép z-test tần suất ở mục 5 không dùng ba prior trên.

### Phân tích độ nhạy không phải “chọn prior ra kết quả mong muốn”

Nếu nhóm chọn P1 sau khi thấy P2 không đủ để đạt ngưỡng quyết định, rồi gọi P1 là **prior đã đăng ký**, báo cáo đã sai quy trình.

Nên:

1. Xác định **prior chính có căn cứ** trước khi mở dữ liệu kiểm định.
2. Ghi lý do: lịch sử cùng KPI, cohort đủ tương đồng hoặc ý kiến chuyên gia có phương pháp.
3. Chạy vài **prior thay thế có lý do**, báo độ nhạy của mean, credible interval và các xác suất hậu nghiệm.
4. Nếu kết luận thay đổi mạnh theo prior, nói rõ **bằng chứng hiện tại chưa ổn định** để hỗ trợ quyết định.
5. Không dùng cùng dữ liệu thí nghiệm để tùy ý “học prior” rồi tái dùng nó như **thông tin độc lập** cho cùng dữ liệu mà không tính đúng mô hình.

### “Pseudo-count” không phải người dùng quan sát thật

Beta(20,20) có tổng tham số 40, thường được dùng để trực giác hóa mức tập trung prior như **lượng thông tin tương đương** trong mô hình liên hợp. Tuy nhiên không được nói “đã có 40 người dùng lịch sử” nếu prior chỉ là giả định phân tích.

Với phân khúc nhỏ, prior mạnh có thể kéo posterior nhiều về tâm. Với dữ liệu lớn, likelihood thường chi phối prior cố định hơn, nhưng điều đó **không giải quyết bias thiết kế hay đo lường**.

## 13. Lựa chọn prior hợp lý: prior predictive và thông tin lịch sử

Một prior có thể kiểm tra **trước khi nhìn outcome hiện tại** bằng phân phối dự đoán tiên nghiệm (*prior predictive*):

\[
p(Y^{\mathrm{new}}\mid\mathcal M)
=\int p(Y^{\mathrm{new}}\mid\theta,\mathcal M)
        p(\theta\mid\mathcal M)\,d\theta.
\]

Với \(p\sim\operatorname{Beta}(\alpha,\beta)\) và \(Y^{\mathrm{new}}\mid p\sim\operatorname{Binomial}(n,p)\), \(Y^{\mathrm{new}}\) có phân phối **Beta–Binomial**:

\[
P(Y^{\mathrm{new}}=k)
=\binom nk \frac{B(\alpha+k,\beta+n-k)}
                     {B(\alpha,\beta)}.
\]

Trước khi dùng prior cho tỷ lệ hoàn tất thuê, hãy tự hỏi:

- Prior có gán xác suất đáng kể cho tỷ lệ gần 0% hoặc 100% mà sản phẩm thực tế khó đạt không?
- Prior có thể hiện sự khác nhau giữa **khách mới/cũ, thiết bị, vùng, mùa vụ** nếu điều đó thực sự quan trọng không?
- Có dữ liệu lịch sử nào **cùng định nghĩa completed_14d và cùng cấp người dùng** để hỗ trợ prior không?
- Nếu lấy prior từ cùng hệ thống, có bị **rò rỉ dữ liệu thử nghiệm hiện tại** vào prior không?
- Priors hai nhóm độc lập có hợp lý, hay cần prior chung cho baseline và hiệu ứng nếu A/B tương quan theo bối cảnh?
- Người ra quyết định có hiểu prior đang đưa **giả định bổ sung nào** vào xác suất hậu nghiệm không?

**Prior yếu** hay **prior mạnh** đều cần giải thích. “Khách quan hoàn toàn” không phải nhãn tự động cho Beta(1,1).

## 14. Bayes factor và xác suất H0 đúng: không đánh đồng với \(P(\Delta>0)\)

Khi prior trên \((p_A,p_B)\) là **hai phân phối Beta liên tục độc lập**, biến \(\Delta=p_B-p_A\) có phân phối liên tục. Trong mô hình đó:

\[
P(\Delta=0\mid D,\mathcal M)=0.
\]

Điều này **không phải** dữ liệu đã “chứng minh khác biệt” hay H0 đã bị bác bỏ. **Sự kiện một điểm chính xác** có xác suất 0 với một prior liên tục trước cả khi xem dữ liệu.

Muốn so sánh **mô hình bằng nhau đúng nghĩa** với **mô hình khác nhau**, phải định nghĩa mô hình:

- \(M_0\): một tỷ lệ chung, \(p_A=p_B\).
- \(M_1\): hai tỷ lệ hoặc một hiệu ứng có prior cụ thể, \(p_A\ne p_B\) theo mô hình.

**Bayes factor**:

\[
\boxed{
BF_{10}=\frac{p(D\mid M_1)}{p(D\mid M_0)}.
}
\]

Với prior odds đã cho:

\[
\boxed{
\frac{P(M_1\mid D)}{P(M_0\mid D)}
=BF_{10}\frac{P(M_1)}{P(M_0)}.
}
\]

**Điểm quan trọng:**

- Bayes factor là tỷ số **marginal likelihood của hai mô hình**, không phải p-value.
- Posterior odds về mô hình cần **prior odds \(P(M_1)/P(M_0)\)**.
- \(BF_{10}>1\) là bằng chứng tương đối nghiêng về \(M_1\) **trong cặp mô hình đã chọn**, không là “xác suất B tốt hơn A”.
- Giá trị BF phụ thuộc **prior trong mô hình thay thế**, đôi khi rất nhạy với độ rộng của prior; phải ghi rõ prior.
- Muốn \(P(H_0\mid D)\) có xác suất dương, mô hình so sánh phải dành **khối xác suất tiên nghiệm** cho \(H_0\) (chẳng hạn mô hình mixture/spike-and-slab hoặc một \(M_0\) riêng), thay vì chỉ dùng prior liên tục của \(\Delta\).

**Trong bài này không suy ra BF từ 0,155 hoặc 92%.** Hai con số ấy không chứa đủ thông tin về các marginal likelihood và prior odds của cặp mô hình.

## 15. Credible interval và confidence interval: giống hình thức, khác điều kiện bảo đảm

| Điểm so sánh | Confidence interval tần suất | Credible interval Bayes |
| --- | --- | --- |
| Đại lượng chưa biết | Tham số cố định; dữ liệu ngẫu nhiên qua lần lấy mẫu | Tham số được biểu diễn bằng phân phối bất định posterior |
| Khoảng được tạo ra thế nào? | Thủ tục có **coverage** định trước dưới các giả định | Chọn tập tham số có **posterior mass** định trước |
| Phát biểu “95%” | Tỷ lệ bao phủ khi **lặp lại phương pháp** nhiều lần | Posterior gán **95% xác suất** cho tham số nằm trong tập |
| Phụ thuộc prior? | Thường không dùng prior trong thủ tục chuẩn, nhưng phụ thuộc mô hình, ước lượng và thiết kế | Có; prior và likelihood ảnh hưởng posterior |
| Mẫu nhỏ, tỷ lệ biên | Wald có thể có coverage kém; cần thủ tục thích hợp | Prior có thể ảnh hưởng mạnh; phải kiểm tra mô hình và độ nhạy |
| Sau chọn lọc nhiều phép thử | CI riêng lẻ không tự bảo đảm **đồng thời** | Credible interval cá biệt không tự bảo đảm **frequentist FWER/FDR** hoặc coverage hậu chọn lọc |
| Mục tiêu quyết định | Có thể dùng ước lượng/CI cùng hàm mất mát hoặc quy tắc kiểm định | Có thể tính xác suất của ngưỡng và expected utility trực tiếp từ posterior |

### Ví dụ về ngộ nhận đối xứng

**Sai ở phía frequentist:**

> “Khoảng Wald 95% từ −3,72 tới +23,72 pp có 95% xác suất chứa hiệu ứng thật.”

Câu này không đúng theo diễn giải frequentist chuẩn đối với khoảng đã dựng và tham số cố định.

**Sai ở phía Bayes:**

> “Posterior credible 95% đã chứng minh phương pháp sẽ bao phủ tham số thật 95% trên mọi thí nghiệm, dù prior sai.”

Bayesian posterior probability **có điều kiện trên mô hình**, không tự mang bảo đảm coverage tần suất trong mọi cơ chế tạo dữ liệu.

Hai cách tiếp cận có thể đồng quy khi mô hình phù hợp, mẫu lớn và prior hợp lý, nhưng **sự trùng nhau của hai khoảng không xóa khác biệt triết lý xác suất**.

## 16. Posterior predictive: dự báo dữ liệu mới, không chỉ ước lượng tham số

Người ra quyết định thường quan tâm: “Nếu triển khai cho **100 người dùng mới** cùng điều kiện, sẽ có bao nhiêu người hoàn tất?”

Đó là câu hỏi về **dữ liệu tương lai**, không phải chỉ về \(p_B\).

Trong mô hình Beta–Binomial:

\[
Y^{\mathrm{new}}_B\mid p_B
\sim\operatorname{Binomial}(100,p_B).
\]

Posterior predictive:

\[
p(Y_B^{\mathrm{new}}\mid D)
=\int p(Y_B^{\mathrm{new}}\mid p_B)
       p(p_B\mid D)\,dp_B.
\]

Vì \(p_B\mid D\sim\operatorname{Beta}(51,51)\), phân phối dự đoán số hoàn tất trong 100 người B mới là:

\[
\boxed{
Y_B^{\mathrm{new}}\mid D
\sim\operatorname{BetaBinomial}(100,51,51).
}
\]

Kỳ vọng:

\[
E[Y_B^{\mathrm{new}}\mid D]
=100\,E[p_B\mid D]
=100\cdot0{,}50
=\boxed{50\ \text{người}}.
\]

**Không được dự báo chắc chắn đúng 50 người**: predictive distribution còn có biến thiên của **kết quả nhị thức mới** và **bất định về \(p_B\)**. Khoảng dự đoán cho số người hoàn tất thường rộng hơn phép báo một điểm kỳ vọng.

### Giới hạn suy rộng quan trọng

Posterior predictive trên chỉ áp dụng khi **100 người mới được coi là trao đổi được (exchangeable)** với quần thể theo mô hình đã dùng, và không có thay đổi cấu trúc theo mùa vụ, danh mục, kênh hay sản phẩm.

Nếu triển khai sang một quốc gia khác, nhóm người ít hoạt động hoặc kỳ khuyến mãi khác, không thể coi phân phối dự đoán cũ **mặc nhiên đã được hiệu chuẩn**.

**Kiểm tra posterior predictive** có thể phát hiện mô hình thiếu khớp với các đặc điểm dữ liệu, nhưng không tự chứng minh quan hệ nhân quả, tính đầy đủ nguồn hay khả năng tổng quát hóa.

## 17. Quyết định sản phẩm: posterior probability chưa thay thế utility và guardrails

Giả sử **chỉ để minh họa**, nhóm dự kiến triển khai cho 1.000 người dùng mới có thể so sánh được, và mỗi lần hoàn tất tăng thêm tạo **50.000 VND lợi nhuận đóng góp**, sau khi đã xác định đúng cách kế toán. Chi phí triển khai **2.500.000 VND**.

Bỏ qua các rủi ro khác trong phép tính đơn giản:

\[
U(B)-U(A)
=N_{\mathrm{future}}\,M\,\Delta-C,
\]

với:

- \(N_{\mathrm{future}}=1.000\) người đủ điều kiện dự kiến;
- \(M=50.000\) VND **lợi nhuận đóng góp bổ sung** trên mỗi completed tăng thêm;
- \(C=2.500.000\) VND chi phí triển khai;
- \(\Delta\) là hiệu ứng tuyệt đối trên tỷ lệ user hoàn tất.

B tốt hơn A về **utility minh họa** khi:

\[
1.000\cdot50.000\cdot\Delta-2.500.000>0
\iff\boxed{\Delta>0{,}05}.
\]

Vậy xác suất lợi ích **dương** trong mô hình đơn giản bằng:

\[
P(U(B)>U(A)\mid D,\mathcal M)
=P(\Delta>0{,}05\mid D,\mathcal M)
\approx76\%.
\]

Expected utility của hiệu ứng theo posterior Beta(1,1):

\[
\begin{aligned}
E[U(B)-U(A)\mid D]
&=1.000\cdot50.000\cdot E[\Delta\mid D]
 -2.500.000\\
&\approx50.000.000\cdot0{,}09804-2.500.000\\
&\approx\boxed{+2.402.000\ \text{VND}}.
\end{aligned}
\]

**Không nên kết luận “phải ra mắt B” chỉ từ hai số này.** Phép tính phụ thuộc vào prior, giả định về tương đồng người dùng tương lai, lợi nhuận đóng góp, chi phí và việc bỏ qua rủi ro khác.

Một quyết định thật còn cần:

- **KPI bảo vệ:** tỷ lệ hủy, khiếu nại, lỗi thanh toán, chi phí hỗ trợ.
- **Rủi ro phần đuôi:** mức tổn thất nếu \(\Delta\) âm hoặc gặp vấn đề vận hành.
- **Khả năng đảo ngược:** có thể rollback nhanh khi triển khai không?
- **Khả năng tổng quát hóa:** cohort mới, đối tượng mới, kỳ mới.
- **Độ nhạy prior và mô hình:** xác suất lợi ích có ổn định không?
- **Chính sách ra quyết định:** ngưỡng rủi ro/utility đã được duyệt **trước** khi xem kết quả.

Frequentist cũng có thể đưa dữ liệu và CI vào một **mô hình quyết định**, nhưng không gọi kết quả đó là xác suất hậu nghiệm nếu không có các giả định tạo ra phân phối tương ứng.

## 18. Kiểm tra mô hình và bất định: Bayes không phải “bấm ra xác suất là xong”

Ngay cả với cặp mô hình Beta–Binomial đơn giản, cần kiểm tra:

| Điều kiện | Lý do | Nếu không thỏa |
| --- | --- | --- |
| Một user → một outcome 0/1 | Cỡ mẫu nhị thức đúng grain | Dòng đơn trùng làm sai n và likelihood |
| Người dùng đủ điều kiện, ITT | Không chọn mẫu theo outcome sau treatment | Selection có thể tạo lệch hiệu ứng |
| 14 ngày follow-up đầy đủ | Phân loại 0/1 là xác định | Chưa thấy event có thể do dữ liệu trễ |
| Ngẫu nhiên hóa phù hợp | Giúp hỗ trợ diễn giải tác động trong quần thể thử nghiệm | Confounding không biến mất vì dùng Bayes |
| Giả định độc lập/cụm hợp lý | Phương sai nhị thức không bị đánh giá quá thấp | Cần mô hình phân cấp hoặc cụm |
| KPI và snapshot nhất quán A/B | So cùng biến và cùng thời điểm | Chênh lệch có thể do quy trình đo |
| Prior có căn cứ | Posterior có thể nhạy với prior | Phải có sensitivity analysis |
| Likelihood phù hợp | Mô hình dữ liệu phải sát cơ chế sinh dữ liệu | Có thể cần beta-binomial nhóm, logistic hoặc mô hình khác |
| Kiểm tra tiên nghiệm/hậu nghiệm | Phát hiện hành vi dự đoán phi lý | Không dùng xác suất có vẻ chính xác để che mô hình kém |
| Không chọn báo cáo theo kết quả | Tránh selection/reporting bias | Cần tách exploratory và confirmatory |

### Kiểm tra prior predictive và posterior predictive khác nhau

- **Prior predictive:** trước khi xem dữ liệu chính, prior có cho các tỷ lệ/số hoàn tất vô lý không?
- **Posterior predictive:** sau khi có dữ liệu, mô hình có thể tạo các tập dữ liệu giống các đặc trưng quan trọng của dữ liệu đã thấy không?

Posterior predictive check thường dùng thống kê tóm tắt, biểu đồ hoặc xác suất mô phỏng. Nó **không** là “p-value thông thường” có diễn giải giống kiểm định H0 tần suất, và **không tự đủ** để chọn mô hình theo nguyên tắc dự đoán ngoài mẫu.

Trong mô hình chỉ có hai số đếm nhóm, nhiều đặc điểm chưa được kiểm tra: dị biệt theo khu vực, hành vi theo thời gian, số lần thuê/khách, trễ ghi nhận và sự thay đổi thiết bị.

## 19. Python: đối chiếu hai phương pháp trên cùng bộ dữ liệu

Đoạn code **tự chứa** dùng NumPy/SciPy, tính frequentist z-test, Wald CI, posterior Beta, posterior probability bằng tích phân, mô phỏng credible interval và hiệu chỉnh prior. Không cần CSV, không kết nối hệ thống thật. Đây là **ví dụ để người học chạy**, không phải kết quả đo từ production.

~~~python
import numpy as np
from scipy.stats import norm, beta, betabinom
from scipy.integrate import quad

# Dữ liệu giả định, một outcome trên một user.
n_A, x_A = 100, 40
n_B, x_B = 100, 50

assert 0 <= x_A <= n_A and 0 <= x_B <= n_B
assert n_A > 0 and n_B > 0

rate_A = x_A / n_A
rate_B = x_B / n_B
sample_delta = rate_B - rate_A

# FREQUENTIST: kiểm định hai tỷ lệ độc lập, H0: pA = pB.
p_pool = (x_A + x_B) / (n_A + n_B)
se_null = np.sqrt(
    p_pool * (1.0 - p_pool) * (1 / n_A + 1 / n_B)
)
z_stat = sample_delta / se_null
p_two_sided = 2.0 * norm.sf(abs(z_stat))

# Wald 95% CI của pB - pA, với SE không gộp.
se_unpooled = np.sqrt(
    rate_A * (1.0 - rate_A) / n_A
    + rate_B * (1.0 - rate_B) / n_B
)
ci_freq = (
    sample_delta - norm.ppf(0.975) * se_unpooled,
    sample_delta + norm.ppf(0.975) * se_unpooled,
)

assert np.isclose(p_pool, 0.45)
assert np.isclose(se_null**2, 0.00495)
assert np.isclose(se_unpooled, 0.07)
assert np.isclose(sample_delta, 0.10)
assert 0.15 < p_two_sided < 0.16
assert np.allclose(ci_freq, [-0.0372, 0.2372], atol=0.0001)

# BAYES: prior độc lập Beta(1,1) cho từng pA, pB.
alpha_prior, beta_prior = 1.0, 1.0
a_A = alpha_prior + x_A
b_A = beta_prior + (n_A - x_A)
a_B = alpha_prior + x_B
b_B = beta_prior + (n_B - x_B)

assert (a_A, b_A, a_B, b_B) == (41.0, 61.0, 51.0, 51.0)

posterior_mean_A = a_A / (a_A + b_A)
posterior_mean_B = a_B / (a_B + b_B)
posterior_mean_delta = posterior_mean_B - posterior_mean_A
assert np.isclose(posterior_mean_delta, 10.0 / 102.0)

# P(pB > pA | data) tính theo tích phân chính xác trong mô hình.
direction_prob, _ = quad(
    lambda a: beta.pdf(a, a_A, b_A) * beta.sf(a, a_B, b_B),
    0.0, 1.0,
)

# P(pB - pA > 0.05 | data).
minimum_business_effect = 0.05
practical_prob, _ = quad(
    lambda a: (
        beta.pdf(a, a_A, b_A)
        * beta.sf(a + minimum_business_effect, a_B, b_B)
    ),
    0.0, 1.0 - minimum_business_effect,
)

assert 0.90 < direction_prob < 0.95
assert 0.72 < practical_prob < 0.80

# Monte Carlo cho posterior của delta, có seed để tái lập gần đúng.
rng = np.random.default_rng(2026)
n_draws = 400_000
draw_A = rng.beta(a_A, b_A, size=n_draws)
draw_B = rng.beta(a_B, b_B, size=n_draws)
draw_delta = draw_B - draw_A

credible_95 = np.quantile(draw_delta, [0.025, 0.975])
direction_mc = np.mean(draw_delta > 0)
practical_mc = np.mean(draw_delta > minimum_business_effect)

assert abs(direction_mc - direction_prob) < 0.005
assert abs(practical_mc - practical_prob) < 0.005
assert credible_95[0] < 0 < credible_95[1]

# Posterior predictive: 100 user mới giả định exchangeable với B.
future_B = betabinom(n=100, a=a_B, b=b_B)
expected_future_completed_B = future_B.mean()
assert np.isclose(expected_future_completed_B, 50.0)

# Utility: giả định M và C chỉ để thực hành.
future_users = 1000
margin_per_extra_completed_vnd = 50_000
deployment_cost_vnd = 2_500_000
expected_incremental_utility_vnd = (
    future_users * margin_per_extra_completed_vnd
    * posterior_mean_delta - deployment_cost_vnd
)

print({
    "frequentist_z": z_stat,
    "frequentist_p_two_sided": p_two_sided,
    "frequentist_wald_95_ci_delta": ci_freq,
    "bayes_posterior_mean_delta": posterior_mean_delta,
    "bayes_p_delta_positive": direction_prob,
    "bayes_p_delta_above_5pp": practical_prob,
    "bayes_credible_95_delta_mc": credible_95.tolist(),
    "posterior_predictive_expected_B_in_100": expected_future_completed_B,
    "expected_incremental_utility_vnd": expected_incremental_utility_vnd,
})
~~~

### Đọc kết quả đúng cách

- `frequentist_p_two_sided` gần **0,155**: không bác bỏ H0 ở ngưỡng 5% hai phía trong thủ tục này.
- `frequentist_wald_95_ci_delta` gần **[−0,0372; +0,2372]**: khoảng tin cậy theo quy trình, không phải posterior probability.
- `bayes_p_delta_positive` gần **0,92**: xác suất \(\Delta>0\) theo prior/likelihood đã chốt.
- `bayes_p_delta_above_5pp` gần **0,76**: có ngưỡng kinh doanh nên thấp hơn xác suất chỉ cần dương.
- `bayes_credible_95_delta_mc` thay đổi nhẹ theo **số draw/seed**; đó là nhiễu Monte Carlo, không phải biến động dữ liệu nguồn.
- `expected_incremental_utility_vnd` tính theo **mô hình lợi nhuận minh họa**, chưa tính guardrails và rủi ro triển khai.

### Lưu ý về tích phân và mô phỏng

Hàm `quad` ở đây tính các xác suất theo công thức posterior, không đòi xác suất Monte Carlo phải trùng đến mọi chữ số. Nếu cần khoảng đáng tin cậy độ chính xác cao, có thể tăng draw, dùng tích phân phân phối chênh lệch phù hợp hoặc phương pháp sampling có chẩn đoán hội tụ.

Không dùng `np.random` không seed rồi so các kết quả Monte Carlo đến sáu chữ số thập phân như một phép kiểm tra tính đúng tuyệt đối.

## 20. Python: phân tích độ nhạy prior mà không thay đổi dữ liệu

Tiếp tục từ các biến và import của mục 19:

~~~python
priors = {
    "P1_uniform": (1.0, 1.0),
    "P2_moderate": (20.0, 20.0),
    "P3_concentrated": (50.0, 50.0),
}

prior_sensitivity = []

for prior_name, (a0, b0) in priors.items():
    alpha_A = a0 + x_A
    beta_A = b0 + n_A - x_A
    alpha_B = a0 + x_B
    beta_B = b0 + n_B - x_B

    mean_delta = (
        alpha_B / (alpha_B + beta_B)
        - alpha_A / (alpha_A + beta_A)
    )

    p_better, _ = quad(
        lambda a: (
            beta.pdf(a, alpha_A, beta_A)
            * beta.sf(a, alpha_B, beta_B)
        ),
        0.0, 1.0,
    )

    p_practical, _ = quad(
        lambda a: (
            beta.pdf(a, alpha_A, beta_A)
            * beta.sf(
                a + minimum_business_effect, alpha_B, beta_B
            )
        ),
        0.0, 1.0 - minimum_business_effect,
    )

    prior_sensitivity.append({
        "prior": prior_name,
        "posterior_mean_delta": mean_delta,
        "P_delta_positive": p_better,
        "P_delta_above_5pp": p_practical,
    })

assert np.isclose(
    prior_sensitivity[0]["posterior_mean_delta"],
    10.0 / 102.0,
)
assert np.isclose(
    prior_sensitivity[1]["posterior_mean_delta"],
    10.0 / 140.0,
)
assert np.isclose(
    prior_sensitivity[2]["posterior_mean_delta"],
    0.05,
)

for row in prior_sensitivity:
    print(row)
~~~

**Ý nghĩa:** cùng data nhưng prior P1/P2/P3 có thể cho **hậu nghiệm khác nhau**, còn p-value frequentist của z-test đã chọn **không đổi**. Điều này là đặc điểm được mô hình hóa công khai của Bayes, không phải lỗi phần mềm.

Cần phân tích thêm các prior **có căn cứ theo kỳ/thị trường**, không chỉ thay mức tập trung quanh 0,5. Nếu baseline thực tế là 5%, Beta(50,50) sẽ rất không hợp lý: phân tích độ nhạy này chỉ nhằm hiểu **cơ chế prior**, không là gợi ý áp dụng prior đó cho mọi KPI.

## 21. R: tính cùng kiểm định và posterior bằng hàm cơ bản

Đoạn mã sau có thể chạy **độc lập trong R**, không dùng biến của Python:

~~~r
n_A <- 100L
x_A <- 40L
n_B <- 100L
x_B <- 50L

p_A <- x_A / n_A
p_B <- x_B / n_B
delta_hat <- p_B - p_A

# Frequentist: pooled z hai phía cho H0 pB = pA.
p_pool <- (x_A + x_B) / (n_A + n_B)
se_null <- sqrt(
  p_pool * (1 - p_pool) * (1 / n_A + 1 / n_B)
)
z_stat <- delta_hat / se_null
p_two <- 2 * pnorm(-abs(z_stat))

se_unpooled <- sqrt(
  p_A * (1 - p_A) / n_A
  + p_B * (1 - p_B) / n_B
)
wald_ci <- delta_hat + c(-1, 1) * qnorm(0.975) * se_unpooled

stopifnot(
  isTRUE(all.equal(p_pool, 0.45)),
  isTRUE(all.equal(se_unpooled, 0.07)),
  p_two > 0.15, p_two < 0.16,
  isTRUE(all.equal(wald_ci, c(-0.0372, 0.2372),
                   tolerance = 1e-4))
)

# Đối chiếu prop.test: tắt hiệu chỉnh liên tục.
# Chi-square 1 bậc tự do tương đương z^2 trong trường hợp này.
freq_test <- prop.test(
  x = c(x_B, x_A),
  n = c(n_B, n_A),
  correct = FALSE,
  alternative = "two.sided"
)

stopifnot(
  abs(freq_test$p.value - p_two) < 1e-8,
  abs(as.numeric(freq_test$statistic) - z_stat^2) < 1e-8
)

# Bayes: prior Beta(1,1) độc lập.
a_A <- 1 + x_A
b_A <- 1 + n_A - x_A
a_B <- 1 + x_B
b_B <- 1 + n_B - x_B

posterior_mean_delta <- (
  a_B / (a_B + b_B) - a_A / (a_A + b_A)
)

# P(B > A | D), tích phân posterior.
direction_prob <- integrate(
  function(a) dbeta(a, a_A, b_A) *
    pbeta(a, a_B, b_B, lower.tail = FALSE),
  lower = 0, upper = 1
)$value

threshold <- 0.05
practical_prob <- integrate(
  function(a) dbeta(a, a_A, b_A) *
    pbeta(a + threshold, a_B, b_B, lower.tail = FALSE),
  lower = 0, upper = 1 - threshold
)$value

# CrI bằng Monte Carlo; các phân vị có thể khác nhẹ do seed.
set.seed(2026)
draws <- 400000L
sim_A <- rbeta(draws, a_A, b_A)
sim_B <- rbeta(draws, a_B, b_B)
sim_delta <- sim_B - sim_A
credible_ci <- as.numeric(
  quantile(sim_delta, c(0.025, 0.975))
)

stopifnot(
  isTRUE(all.equal(posterior_mean_delta, 10 / 102)),
  direction_prob > 0.90, direction_prob < 0.95,
  practical_prob > 0.72, practical_prob < 0.80,
  abs(mean(sim_delta > 0) - direction_prob) < 0.005,
  abs(mean(sim_delta > threshold) - practical_prob) < 0.005,
  credible_ci[1] < 0, credible_ci[2] > 0
)

print(list(
  z = z_stat,
  p_two_sided = p_two,
  frequentist_wald_ci = wald_ci,
  posterior_mean_delta = posterior_mean_delta,
  P_B_better_A = direction_prob,
  P_delta_above_5pp = practical_prob,
  credible_95 = credible_ci
))
~~~

**Không so trực tiếp `freq_test$conf.int` với `wald_ci` ở mức từng chữ số**: `prop.test()` dùng quy ước khoảng tin cậy riêng, trong khi `wald_ci` là công thức Wald không gộp trình bày trong bài. Muốn đối chiếu CI giữa R và Python, phải dùng **cùng thủ tục xây khoảng**.

### R và Python có thể cho cùng posterior nhưng khác mô phỏng

- **Posterior Beta** và tích phân xác suất có cùng định nghĩa toán học.
- Bộ sinh số giả ngẫu nhiên và cách lấy mẫu của R/NumPy có thể khác dù cùng seed bằng số 2026.
- Nên đối chiếu **giá trị tích phân/posterior mean** trong dung sai phù hợp và kiểm tra hội tụ của Monte Carlo, không đòi hai dãy draw giống hệt nhau.

## 22. Dừng thử nghiệm, thử nhiều KPI và lựa chọn sau khi xem dữ liệu

### 22.1. Frequentist: nhìn liên tục cần thiết kế tuần tự

Nếu mỗi ngày nhóm tính p-value hai phía ở mức 0,05 rồi dừng ngay khi p nhỏ, mức lỗi loại I của **kiểm định fixed-horizon thông thường** có thể bị vượt quá.

Cần chốt số lần nhìn hoặc dùng phương pháp **group-sequential, alpha-spending, always-valid p-values/e-values** phù hợp. Không tự cho rằng một p cuối cùng còn nhỏ là đã “được kiểm soát”.

### 22.2. Bayes: posterior cập nhật được nhưng quyết định vẫn cần kế hoạch

Trong một **mô hình Bayes đầy đủ**, với prior proper và quy tắc dừng **ignorable** (cơ chế dừng không cung cấp thông tin bổ sung về tham số ngoài dữ liệu đã điều kiện hóa), posterior có thể được cập nhật liên tục theo likelihood.

Tuy nhiên:

- Nếu **chỉ công bố** những thí nghiệm có posterior đẹp, tập kết quả báo cáo chịu **selection/reporting bias**.
- Nếu việc dừng liên quan đến dữ liệu/chọn mẫu theo cách mô hình **chưa biểu diễn**, diễn giải xác suất dựa trên mô hình chưa đầy đủ có thể sai.
- Ngưỡng `P(Δ>0)>0.95` không **tự bảo đảm frequentist false-positive rate 5%** dưới mọi cơ chế dừng.
- Bayes factor và quyết định tuần tự cũng phụ thuộc **prior/mô hình**; phải kiểm tra hiệu chuẩn theo chính sách sử dụng.
- Nếu có nhiều lần nhìn, chi phí dừng và rủi ro khi triển khai nên đưa vào **quy tắc quyết định**, không chọn ngưỡng sau khi thấy kết quả.

**Không nên biến câu “Bayes không cần điều chỉnh peeking” thành quyền thử đến khi đạt xác suất cao rồi quảng bá như bằng chứng không có rủi ro.**

### 22.3. Nhiều phân khúc và nhiều giả thuyết

Giả sử có 20 phân khúc và nhóm chọn đúng phân khúc có posterior \(P(\Delta>0)\) cao nhất:

- Kết luận được chọn từ 20 cơ hội **không giống** một giả thuyết đã định trước.
- Frequentist cần xem kiểm soát FWER/FDR hoặc thiết kế lựa chọn/kiểm chứng riêng.
- Bayes có thể dùng **mô hình phân cấp (hierarchical partial pooling)** để chia sẻ thông tin giữa các phân khúc và giảm cực trị do mẫu nhỏ, nhưng vẫn cần kiểm tra mô hình, prior, hậu chọn lọc và quy tắc công bố.
- **20 xác suất posterior >90%** không tự chứng minh quy trình có FDR 10% theo frequentist, và cũng không đảm bảo mọi phân khúc riêng lẻ đáng để triển khai.

Khi phân khúc chồng lấn người dùng, phải mô hình hóa sự phụ thuộc; không nhân số lượng user vì mỗi user xuất hiện ở nhiều bảng.

## 23. Ghi chú về thí nghiệm nhân quả, phân khúc và dữ liệu thiếu

Cả hai cách suy luận đều phải được đặt trên **thiết kế nhận dạng** phù hợp.

### 23.1. Tác động nhân quả phụ thuộc thiết kế, không phụ thuộc tên phương pháp

Nếu A/B được phân bổ ngẫu nhiên thật, ITT được giữ, outcome được quan sát đầy đủ và không có can thiệp chéo đáng kể, chênh lệch tỷ lệ có thể hỗ trợ suy luận về **tác động của việc phân bổ** trong quần thể thử nghiệm.

Nếu B chỉ được triển khai cho những khách vốn dễ hoàn tất thuê hơn, việc \(\hat p_B>\hat p_A\) có thể do **confounding**. Bayes với prior chặt cũng không sửa được sự khác biệt nền nếu likelihood/thiết kế không điều chỉnh đúng các yếu tố liên quan.

### 23.2. Đối tượng nào đang được suy rộng?

Trong ví dụ, kết quả đo **người đủ điều kiện của kỳ thử nghiệm và cửa sổ 14 ngày**. Muốn áp dụng cho khách mới, thị trường khác hay mùa cao điểm cần giả định transportability/exchangeability và kiểm chứng từ dữ liệu bổ sung.

Frequentist CI và Bayesian credible interval **không bao gồm tự động** bất định do thay đổi quần thể tương lai nếu mô hình chưa chứa cấu phần này.

### 23.3. Dữ liệu thiếu không tự bằng không có đơn

Nếu dữ liệu sự kiện chưa đồng bộ, người có `completed_14d` bị thiếu **chưa chắc** là người không hoàn tất. Phải chốt nguồn, trạng thái, thời gian, lỗi parser và bộ đếm missing theo A/B.

Đối với không tuân thủ phân bổ, rời bỏ hoặc mất theo dõi, cần chọn estimand phù hợp. Chỉ phân tích người thật sự thấy giao diện mới có thể tạo **selection sau treatment**.

### 23.4. Phân cấp không phải phép “làm đẹp” phân khúc

Một mô hình Bayesian hierarchical với prior cho các hiệu ứng phân khúc có thể tạo **partial pooling**, kéo ước lượng nhóm nhỏ về mức chung. Việc này thường có lợi khi các nhóm thực sự có cấu trúc trao đổi được, nhưng cũng có thể che khác biệt thật nếu giả định chia sẻ quá mạnh.

Phải công bố phân cấp, mức prior, dữ liệu dùng để học hyperparameter, posterior predictive checks và sensitivity. Không thể nói “nhóm nhỏ chắc chắn tốt” chỉ vì posterior đã được shrink.

## 24. Mẫu báo cáo song song hai hướng suy luận

Một bản báo cáo tốt đặt **cùng dữ liệu**, **mô hình/giả định** và **cách diễn giải** cạnh nhau, thay vì cho một kết quả thắng “cuộc thi phương pháp”.

| Trường | Frequentist | Bayesian |
| --- | --- | --- |
| Bộ dữ liệu | A 40/100, B 50/100 | **Đúng cùng bộ dữ liệu** |
| Estimand | \(\Delta=p_B-p_A\) | \(\Delta=p_B-p_A\) |
| Giả định chính | Hai nhóm độc lập, mẫu nhị phân đủ cho z-test, thiết kế A/B hợp lệ | Hai likelihood nhị thức độc lập, prior Beta(1,1) độc lập, thiết kế hợp lệ |
| Ước lượng | \(\hat\Delta=+10\) pp | \(E[\Delta\mid D]\approx+9{,}80\) pp |
| Bằng chứng về null | \(p_{\mathrm{two-sided}}\approx0{,}155\), không bác bỏ ở \(\alpha=0{,}05\) | Không thể tính \(P(H_0\mid D)\) từ prior liên tục đơn thuần; cần mô hình điểm null/BF nếu hỏi chính xác H0 |
| Bằng chứng về hướng | Hướng của \(\hat\Delta\) dương, không suy trực tiếp xác suất posterior | \(P(\Delta>0\mid D)\approx92\%\) |
| Mức lợi ích +5 pp | Cần kiểm định/CI phù hợp riêng với ngưỡng đã xác định | \(P(\Delta>0{,}05\mid D)\approx76\%\) |
| Khoảng bất định | Wald CI 95% ≈ [−3,72; +23,72] pp | Equal-tailed CrI 95% xấp xỉ [−4; +23] pp |
| Lưu ý phương pháp | CI tần suất có coverage qua lặp mẫu theo giả định | CrI là posterior mass theo prior/likelihood |
| Quyết định triển khai | Kết hợp CI, chi phí, MDE, guardrails, chất lượng | Kết hợp posterior utility/loss, downside probability, guardrails |
| Kết luận đủ căn cứ | Chênh lệch mẫu dương, chưa bác bỏ null ở ngưỡng đã chốt | Posterior thiên về hiệu ứng dương nhưng còn xác suất hiệu ứng âm/không đủ lợi ích |

### Đoạn kết luận minh họa

> Trong thí nghiệm A/B giả định, tỷ lệ người dùng hoàn tất thuê trong 14 ngày là 40/100 (40%) ở A và 50/100 (50%) ở B, chênh lệch mẫu +10 điểm phần trăm. Kiểm định z hai phía cho p-value xấp xỉ 0,155 và khoảng tin cậy Wald 95% từ −3,72 đến +23,72 điểm phần trăm, nên chưa bác bỏ giả thuyết tỷ lệ bằng nhau ở mức 5%. Với likelihood nhị thức và prior Beta(1,1) độc lập cho mỗi nhóm, posterior cho xác suất B cao hơn A khoảng 92% và xác suất lợi ích vượt +5 điểm phần trăm khoảng 76%. Hai phát biểu trả lời **các câu hỏi xác suất khác nhau**. Vì khoảng bất định còn rộng và kết quả phụ thuộc thiết kế, prior, chi phí và KPI bảo vệ, cần xác minh dữ liệu, thử độ nhạy và đánh giá rủi ro trước khi quyết định triển khai.

**Cấm cách viết rút gọn sai:** “P-value 0,155 nghĩa là Bayes 84,5% xác suất B tốt hơn”, “Bayes 92% nên chắc chắn ra mắt”, hoặc “p>0,05 chứng minh hai phiên bản giống nhau”.

## 25. Các ngộ nhận thường gặp và cách diễn giải lại

| Ngộ nhận | Vì sao không đúng? | Cách diễn giải/kiểm tra tốt hơn |
| --- | --- | --- |
| “p-value là xác suất H0 đúng” | Đảo điều kiện xác suất \(P(D\mid H_0)\) thành \(P(H_0\mid D)\) | Nêu p là xác suất dữ liệu cực đoan dưới H0 và mô hình |
| “p=0,155 nghĩa là khả năng B tốt hơn 84,5%” | Không có phép đổi \(1-p\) tổng quát | Tính posterior với prior và likelihood nếu cần \(P(\Delta>0\mid D)\) |
| “p>0,05 chứng minh A=B” | Không bác bỏ khác với bằng chứng tương đương | Equivalence/noninferiority có biên và thiết kế riêng |
| “Bayes 92% chắc chắn B tốt” | 92% là xác suất có điều kiện của **hiệu ứng dương**, không phải utility | Kiểm tra \(P(\Delta>\delta)\), downside, chi phí và guardrails |
| “Uniform prior nghĩa là không giả định” | Uniform phụ thuộc thang tham số; vẫn là prior | Ghi prior, kiểm tra prior predictive, độ nhạy |
| “CrI 95% sẽ bao phủ thật 95% trong mọi quy trình” | Posterior mass không tự bảo đảm coverage với mọi prior/mô hình | Kiểm tra calibration/simulation khi cần |
| “CI 95% có 95% xác suất chứa hiệu ứng thật” | Diễn giải sai cho tham số cố định của frequentist | Nêu coverage của quy trình lặp mẫu |
| “Mọi posterior gần 1 đều là Bayes factor cao” | Posterior hướng khác so mô hình điểm null | Muốn BF cần \(M_0,M_1\) và marginal likelihood |
| “Dùng prior mạnh sẽ khắc phục thiếu random hóa” | Prior không tự chữa confounding/selection | Kiểm tra thiết kế, estimand, mô hình nhân quả |
| “Một user có 3 đơn là ba dữ liệu độc lập” | Sai grain và phương sai | ITT một user, một outcome cho KPI nhị phân |
| “Bằng chứng tốt tự khắc mang sang cohort mới” | Exchangeability/transport chưa được kiểm chứng | Kiểm tra shift, thử nghiệm mới và predictive calibration |
| “Bayes có thể nhìn p/posterior vô hạn lần mà không có rủi ro” | Selection/reporting và chính sách dừng vẫn quan trọng | Kế hoạch sequential, prior/mô hình, utility, báo mọi phép thử |
| “Nhiều phân khúc posterior cao = FDR được kiểm soát” | Không tự có bảo đảm frequentist FDR | Chọn phương pháp/hierarchical và tiêu chí quyết định đã chốt |
| “Posterior predictive 50/100 = chắc 50 người” | Đó là **kỳ vọng**, không là giá trị chắc chắn | Báo predictive distribution và khoảng dự đoán |
| “Chỉ báo một con số đủ ra quyết định” | Bỏ qua effect size, uncertainty, harm và chi phí | Báo số đếm, CI/CrI, utility, guardrails, giả định |

## 26. Bài tập thực hành: trả lời đúng câu hỏi của từng phương pháp

### Đề bài

Sử dụng **đúng số liệu A 40/100, B 50/100** và cùng KPI của mục 2. Những số trong phần utility là **giả định kinh doanh minh họa**, không phải dữ liệu nguồn sản phẩm.

1. Viết định nghĩa \(\Delta\), \(\hat\Delta\) và mẫu số phù hợp. Vì sao một user có nhiều đơn vẫn chỉ tạo một outcome?
2. Từ dữ liệu, tính \(\hat p_A\), \(\hat p_B\), \(\hat\Delta\) theo **điểm phần trăm**, cùng mức tăng tương đối B/A.
3. Với \(H_0:p_A=p_B\) và \(H_1:p_A\ne p_B\), tính tỷ lệ pooled và \(\operatorname{SE}_0\) của z-test.
4. Tính z và p-value hai phía. Ở \(\alpha=0{,}05\) đã chốt, kết luận frequentist là gì?
5. Dùng SE không gộp tính Wald CI 95% cho \(\Delta\). Viết lại kết luận bằng ngôn ngữ coverage, không gán trực tiếp xác suất posterior.
6. Với hai prior Beta(1,1), viết posterior của \(p_A\) và \(p_B\) sau quan sát.
7. Tính trung bình posterior của hai tỷ lệ và \(E[\Delta\mid D]\). Vì sao nó không đúng bằng \(\hat\Delta=0{,}10\)?
8. Viết công thức tích phân \(P(p_B>p_A\mid D)\). Xác suất ấy có phải \(1-p_{\mathrm{two-sided}}\) không?
9. Viết biểu thức \(P(\Delta>0{,}05\mid D)\). Giải thích vì sao xác suất vượt **+5 pp** thấp hơn xác suất chỉ cần hiệu ứng **dương**.
10. Khi credible interval 95% chứa 0 nhưng posterior \(P(\Delta>0)\approx92\%\), có mâu thuẫn không? Giải thích.
11. So prior Beta(1,1) với Beta(20,20) cho mỗi nhóm. Tính posterior mean \(\Delta\) của trường hợp thứ hai.
12. Với prior Beta(50,50) cho hai nhóm, posterior A/B là gì và mean chênh lệch bao nhiêu?
13. Muốn biết **xác suất \(H_0:\Delta=0\) đúng**, vì sao không thể lấy thẳng \(1-0{,}92\) hoặc \(0{,}155\)? Cần thêm mô hình gì?
14. Trong mô hình Bayes, phân biệt prior predictive và posterior predictive.
15. Nếu lấy 100 người mới theo đúng điều kiện B, kỳ vọng posterior predictive về số người hoàn tất là bao nhiêu? Có được dự báo chắc số đó không?
16. Theo utility mục 17, tìm ngưỡng \(\Delta\) để triển khai có lợi ích dương. Vì sao kết quả phụ thuộc margin/cost?
17. Nếu một phân khúc có 20 user và nhóm khác có 2.000 user, một mô hình phân cấp có thể hữu ích ra sao, và cần giả định gì?
18. Nếu người dùng được phân bổ theo cửa hàng nhưng phép kiểm định dùng từng user độc lập, cả frequentist và Bayes có thể sai ở bước nào?
19. Nếu nhóm xem kết quả mỗi ngày và chỉ báo ngày posterior đạt 99%, nguy cơ nào cần ghi trong protocol?
20. Hãy viết đoạn báo cáo 100–150 từ nói **đúng** kết quả hai hướng, bao gồm mốc kinh doanh +5 pp, giới hạn prior/mô hình và khuyến nghị kiểm chứng.

### Tự đối chiếu

1. \(\Delta=p_B-p_A\), \(\hat\Delta=\hat p_B-\hat p_A\); mỗi người **một outcome 0/1** để phản ánh xác suất user có ít nhất một completed trong 14 ngày.
2. A **40%**, B **50%**; chênh **+10 điểm phần trăm**; tăng tương đối \((50-40)/40=\boxed{25\%}\).
3. \(\hat p_{\mathrm{pool}}=90/200=0{,}45\); \(\operatorname{SE}_0=\sqrt{0{,}00495}\approx0{,}07036\).
4. \(z\approx1{,}421\); p hai phía **≈0,155**; **không bác bỏ H0** ở \(\alpha=0{,}05\) hai phía.
5. \(\operatorname{SE}_{\mathrm{unpooled}}=0{,}07\); CI Wald 95% **[−3,72; +23,72] pp**, chứa 0. “Quy trình khoảng có coverage 95% khi lặp lại đúng điều kiện”, không “95% xác suất tham số cố định nằm trong khoảng này”.
6. \(p_A\mid D\sim\operatorname{Beta}(41,61)\), \(p_B\mid D\sim\operatorname{Beta}(51,51)\).
7. \(E[p_A\mid D]=41/102\approx0{,}40196\); \(E[p_B\mid D]=0{,}5\); \(E[\Delta\mid D]=10/102\approx\boxed{+9{,}80\text{ pp}}\). Prior được dùng trong posterior nên mean có thể hơi khác tỷ lệ mẫu.
8. \(\int_0^1f_A(a)[1-F_B(a)]da\). **Không** bằng một phép biến đổi \(1-p\) tổng quát; với ví dụ khoảng **92%** theo mô hình.
9. \(\int_0^{0{,}95}f_A(a)[1-F_B(a+0{,}05)]da\), gần **76%**. Sự kiện \(\Delta>0{,}05\) là **tập con** của \(\Delta>0\), nên xác suất không thể lớn hơn trong cùng posterior.
10. **Không**. Xác suất hướng khoảng 92% vẫn nhỏ hơn 97,5%, nên equal-tailed CrI 95% có thể chứa 0.
11. A Beta(60,80), B Beta(70,70), mean chênh \(70/140-60/140=10/140\approx\boxed{+7{,}14\text{ pp}}\).
12. A Beta(90,110), B Beta(100,100); mean chênh \(100/200-90/200=\boxed{+5{,}00\text{ pp}}\).
13. Vì prior trên \(\Delta\) liên tục không gán khối xác suất dương cho đúng \(\Delta=0\); cần hai mô hình \(M_0/M_1\), prior odds và Bayes factor hoặc prior mixture có điểm null.
14. **Prior predictive** mô tả kết quả có thể xảy ra từ prior **trước dữ liệu chính**; **posterior predictive** mô tả dữ liệu mới theo posterior **sau khi đã cập nhật**.
15. \(100\times E[p_B\mid D]=100\times0{,}5=\boxed{50}\) user là **kỳ vọng**, không là số chắc chắn; cần predictive interval và giả định exchangeability.
16. \(1000\times50.000\times\Delta>2.500.000\) tương đương \(\Delta>0{,}05\). Đổi margin, số user hoặc cost sẽ đổi ngưỡng; thêm guardrails sẽ đổi quyết định.
17. **Partial pooling** giúp chia sẻ thông tin giữa phân khúc và giảm cực trị ngẫu nhiên ở nhóm nhỏ; cần giả định cấu trúc trao đổi được, prior cấp nhóm và kiểm tra dự đoán.
18. **Cấu trúc phụ thuộc/đơn vị randomization** bị mô hình sai; cần phương sai theo cụm, mô hình phân cấp hay randomization inference phù hợp thay vì coi mọi user độc lập.
19. Cần ghi **optional stopping, selection/reporting, quy tắc dừng, prior và rủi ro của policy**; posterior cao tại ngày được chọn không bảo đảm false-positive rate frequentist mong muốn.
20. Đoạn đúng phải nêu số đếm, \(\hat\Delta=+10\) pp, p hai phía ~0,155 và không bác bỏ ở 5%, posterior P(\(\Delta>0\)) ~92%, P(\(\Delta>5\)pp) ~76% **theo prior Beta(1,1)**, giới hạn và bước kiểm chứng; không trộn điều kiện xác suất.

## 27. Checklist trước khi dùng kết quả suy luận để ra quyết định

~~~text
THIẾT KẾ VÀ DỮ LIỆU
[ ] Quần thể, cohort, kỳ và snapshot đã được chốt.
[ ] Một user là một đơn vị phân bổ và một outcome cho KPI nhị phân.
[ ] Randomization, ITT, độ chín 14 ngày và kiểm tra sample ratio rõ ràng.
[ ] Không gộp trùng event, không loại người theo outcome sau phân bổ.
[ ] Có báo thiếu dữ liệu, trường hợp theo dõi chưa đủ và nguồn trễ.
[ ] Kiểm tra độc lập/cụm, thay đổi thời gian và khả năng ngoại suy.

CÂU HỎI VÀ THAM SỐ
[ ] Ước lượng \(\Delta=p_B-p_A\), chiều và đơn vị điểm phần trăm.
[ ] Tách câu hỏi về hiệu ứng khác 0, hiệu ứng dương và hiệu ứng > ngưỡng.
[ ] Mức lợi ích tối thiểu/chi phí và KPI bảo vệ được công bố.
[ ] Không thay đổi câu hỏi hoặc thang đo sau khi thấy kết quả.

FREQUENTIST
[ ] H0/H1, một/hai phía, alpha và test được xác định trước.
[ ] P-value được tính bằng test phù hợp và diễn giải dưới H0.
[ ] CI ghi rõ phương pháp, mức bao phủ và giả định.
[ ] Không biến p>alpha thành bằng chứng A và B tương đương.
[ ] Có kế hoạch cho multiple testing, peeking hoặc sequential design.

BAYES
[ ] Likelihood, prior, hyperparameter và lý do lựa chọn được ghi lại.
[ ] Posterior xác suất hướng/threshold được tính đúng mô hình.
[ ] Credible interval ghi rõ equal-tailed/HPD và cách tính.
[ ] Kiểm tra prior predictive, posterior predictive và độ nhạy prior.
[ ] Nếu báo P(H0 đúng), phải có mô hình/điểm null và prior odds.
[ ] Nếu dùng Monte Carlo, có seed, số draw và kiểm tra hội tụ/MC error.
[ ] Không diễn giải posterior probability thành frequentist FWER/FDR mặc định.

KINH DOANH VÀ CÔNG BỐ
[ ] Báo cùng số liệu A/B, cùng estimand và cửa sổ cho cả hai phương pháp.
[ ] Có chênh lệch quan sát, độ bất định, chi phí và kịch bản downside.
[ ] Không chọn prior/phương pháp/ngưỡng chỉ vì cho kết quả thuận lợi.
[ ] Không coi posterior predictive kỳ vọng là số chắc chắn trong tương lai.
[ ] Ghi quần thể áp dụng, giới hạn transport, selection và measurement.
[ ] Quyết định có chủ sở hữu, guardrails, khả năng rollback và bước xác nhận.
[ ] Lưu data_as_of, code, metric version, prior version và report version.
~~~

**Ghi nhớ:** **Frequentist và Bayes không đặt cùng một điều kiện xác suất cho cùng một câu hỏi**. Với bộ A/B giả định **40/100 so với 50/100**, frequentist z-test hai phía cho \(p\approx0{,}155\) và **không bác bỏ H0 ở mức 5%**; Bayes với **prior Beta(1,1)** cho \(P(p_B>p_A\mid D)\approx92\%\) và \(P(p_B-p_A>0{,}05\mid D)\approx76\%\). Các kết quả này có thể cùng đúng theo mô hình của chúng, nhưng **không tự bảo đảm lợi ích kinh doanh, tính nhân quả hay khả năng suy rộng**. Cần nêu rõ **estimand, prior/likelihood, thủ tục kiểm định, khoảng bất định, ngưỡng utility và giới hạn dữ liệu** trước khi đưa ra khuyến nghị.
