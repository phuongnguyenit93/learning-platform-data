# Hiển thị cỡ mẫu, khoảng tin cậy và độ bất định

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **số quan sát**, **số đơn vị phân tích độc lập**, **mẫu số hợp lệ**, **số sự kiện** và **cỡ mẫu hiệu dụng**; không ghi đơn giản “n = số dòng” trong mọi tình huống.
2. Lựa chọn và trình bày **khoảng tin cậy (confidence interval — CI)** phù hợp với metric: tỷ lệ nhị phân, chênh lệch hai tỷ lệ, trung bình và chênh lệch trung bình.
3. Đọc chính xác **ước lượng điểm, CI 95%, độ rộng khoảng, độ bất định và cỡ mẫu** mà không gán sai ý nghĩa xác suất.
4. Thiết kế **dot-and-whisker plot, effect plot/forest plot, bảng scorecard và phân bố dữ liệu** với đường tham chiếu, nhãn đơn vị, số người và ghi chú rõ ràng.
5. Chọn đúng **mốc 0 cho hiệu số**, phân biệt chênh lệch **điểm phần trăm** với **relative lift**, và tránh những biểu đồ cắt trục, che mẫu nhỏ hoặc so sánh CI sai.
6. Phân biệt **statistical uncertainty** với **sampling bias, selection bias, measurement error, missing data và unmeasured confounding** — những vấn đề không được tự khắc phục bằng error bar.
7. Sử dụng **Python/pandas/Matplotlib** hoặc **R/base graphics** để tính và vẽ biểu đồ có thể kiểm toán, tự động đối soát số liệu và ghi lại phương pháp tính CI.
8. Trình bày kết quả phân tích kinh doanh dưới dạng **ước lượng + cỡ mẫu + độ bất định + giới hạn + hành động tiếp theo**, thay vì chỉ chọn giá trị cao nhất.

Trong module **DATA_ANALYTICS**, chúng ta chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu, dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ. Trong chương **Trực quan hóa dữ liệu**, biểu đồ không chỉ cần “dễ nhìn”: nó phải **truyền tải cả chất lượng bằng chứng**, đặc biệt khi một nhóm có ít dữ liệu hoặc ước lượng còn rất không chắc chắn.

**Thông điệp chính:** **Không có cỡ mẫu và độ bất định, hai cột 20% và 25% chưa đủ để ra quyết định.** Một biểu đồ tốt cho biết *ước lượng bao nhiêu, trên bao nhiêu đơn vị thực sự độc lập, theo phương pháp nào và còn những kết luận nào chưa được dữ liệu hỗ trợ*.

## 1. Bối cảnh kinh doanh và hợp đồng đo lường

Giả sử đội sản phẩm thử một giao diện nhắc đặt dịch vụ trong 7 ngày:

- **Nhóm A:** giao diện hiện tại (control).
- **Nhóm B:** giao diện thử nghiệm (treatment).
- **Đơn vị ngẫu nhiên hóa:** một **người dùng** được phân bổ một lần bằng user_id; người đó giữ cùng arm trong kỳ.
- **Kết quả chính Y:** bằng 1 nếu có **ít nhất một đơn hợp lệ** trong 7 ngày từ thời điểm phân bổ; nếu không có đơn thì Y=0.
- **Quần thể phân tích:** tất cả người dùng đủ điều kiện đã được phân nhóm và có **đủ thời gian theo dõi 7 ngày**, kể cả người không nhấp hay không đặt.
- **Phân khúc X:** “Khách mới” và “Khách quay lại”, được xác định **trước khi phân bổ**.
- **Đơn vị hiển thị:** tỷ lệ chuyển đổi theo người dùng và **chênh lệch tuyệt đối tính bằng điểm phần trăm (pp)**.

Bộ dữ liệu dưới đây hoàn toàn **giả định**, được thiết kế để học kỹ thuật biểu diễn. Nó không phải số liệu thật hay bằng chứng đã có thể triển khai B.

### 1.1. Dữ liệu đầu vào theo nhóm khách

| Nhóm khách trước thử nghiệm | Arm | Số user đủ điều kiện \(n\) | Số user chuyển đổi \(x\) | Số user không chuyển đổi | Tỷ lệ \(x/n\) |
| --- | --- | ---: | ---: | ---: | ---: |
| **Khách mới** | A | **240** | **36** | 204 | **15,00%** |
| **Khách mới** | B | **252** | **50** | 202 | **19,84%** |
| **Khách quay lại** | A | **160** | **44** | 116 | **27,50%** |
| **Khách quay lại** | B | **168** | **55** | 113 | **32,74%** |
| **Tổng A** | A | **400** | **80** | 320 | **20,00%** |
| **Tổng B** | B | **420** | **105** | 315 | **25,00%** |

**Đối soát:** \(240+160=400\), \(252+168=420\), \(36+44=80\), \(50+55=105\); tổng **820 user** và **185 người chuyển đổi**. Mỗi user xuất hiện đúng một lần trong tổng A hoặc B. Phân khúc không phải nhóm được ngẫu nhiên hóa riêng ngoài user; nếu việc phân tầng thực sự được dùng khi randomization, suy luận cần phản ánh scheme đó.

### 1.2. Bảng tổng hợp nên lưu những cột nào?

| Trường | Ý nghĩa | Có được thiếu? |
| --- | --- | --- |
| **arm** | Nhóm được phân bổ A/B | Không |
| **segment** | Phân khúc xác định trước treatment | Chỉ được thiếu nếu phân tích không yêu cầu tầng |
| **eligible_n** | Số người dùng trong mẫu số sau kiểm tra eligibility | Không |
| **converted_x** | Số người có outcome=1 | Không |
| **not_converted** | \(n-x\), dùng đối soát | Có thể suy ra |
| **rate** | \(x/n\) trên thang xác suất 0–1 | Chỉ tính khi \(n>0\) |
| **ci_low, ci_high** | Hai đầu CI theo **phương pháp ghi rõ** | Phải có để vẽ error bar |
| **unit** | user, session, store, event... | Phải rõ trong tên biểu đồ/ghi chú |
| **window** | Cửa sổ 7 ngày, quy tắc đo | Bắt buộc trong phần diễn giải |
| **metric_definition** | Điều kiện chuyển đổi, hoàn/hủy, deduplication | Bắt buộc trong metadata phân tích |

Biểu đồ chỉ giữ hai số phần trăm sau khi đã bỏ hết thông tin **n, phương pháp và cửa sổ** sẽ rất khó tái kiểm toán.

## 2. “Cỡ mẫu” có thể chỉ những đại lượng khác nhau

### 2.1. Những con số thường bị gọi chung là n

| Đại lượng | Ví dụ | Dùng để làm gì? |
| --- | --- | --- |
| **Số người được gán A/B** | 400 A, 420 B | Kiểm tra phân bổ, quần thể ITT và SRM. |
| **Số user có outcome quan sát đủ kỳ** | 400, 420 trong ví dụ | Mẫu số tỷ lệ đã chốt. |
| **Số chuyển đổi** | 80, 105 | **Số sự kiện**, không phải cỡ mẫu độc lập thay thế n. |
| **Số lượt hiển thị** | Một user có thể tạo nhiều impression | Không tự là số đơn vị độc lập khi randomization theo user. |
| **Số cửa hàng/cụm** | Nếu randomize theo store thì 16 store | Cấp ngẫu nhiên hóa, rất quan trọng cho inference. |
| **Effective sample size (ESS)** | Có thể nhỏ hơn n nếu weighting không đều | Chẩn đoán lượng thông tin trọng số, không thay n thô. |

Một tỷ lệ **25% với n=420** khác về độ chính xác so với **25% với n=20**, dù thanh biểu đồ cao bằng nhau. Vì vậy hãy ghi cả **tử số/mẫu số**, ví dụ **105/420 (25,0%)**, hoặc ít nhất **n=420** cạnh marker.

### 2.2. n phải khớp với estimand

Với **tỷ lệ chuyển đổi trên người dùng đã phân bổ**, mẫu số là **số user đủ điều kiện**, không chỉ user đã mở ứng dụng hoặc đã thấy thông báo. Nếu bỏ người không tiếp xúc tính năng sau assignment, ta có thể điều kiện hóa trên một hành vi **sau treatment** và thay estimand ITT.

Với **CTR theo impression**, tỷ số lại là:

\[
\widehat{\mathrm{CTR}}_g
=\frac{\sum_i\mathrm{clicks}_i}
{\sum_i\mathrm{impressions}_i}.
\]

Nhưng nếu A/B randomization **theo user**, CI không nên tự coi các impressions của cùng user là những Bernoulli độc lập. Cần dùng các cặp totals \((\mathrm{clicks}_i,\mathrm{impressions}_i)\) **ở cấp user** và phương pháp ratio/cluster phù hợp.

Với **khảo sát chọn mẫu** có trọng số hoặc phân tầng, n cần báo thêm **n chưa trọng số**, mẫu số có câu trả lời hợp lệ, **ESS** và thiết kế lấy mẫu nếu chúng liên quan variance. **Không dùng tổng trọng số làm n quan sát**.

### 2.3. Nhiều event không chữa được ít cụm

Nếu ngẫu nhiên hóa theo **30 cửa hàng**, mỗi cửa hàng có hàng nghìn giao dịch, thì số giao dịch có thể rất lớn nhưng vẫn chỉ có **30 đơn vị được ngẫu nhiên hóa**. Error bars xây như thể từng giao dịch độc lập có thể đánh giá sai precision.

Trong biểu đồ cụm, nên ghi rõ **n_clusters mỗi arm**, đồng thời có thể bổ sung n_users hoặc n_events ở phần thông tin mẫu số, tránh lẫn lộn hai loại n.

## 3. Từ ước lượng điểm đến chênh lệch có ý nghĩa

### 3.1. Tỷ lệ từng nhóm

Với tỷ lệ nhị phân:

\[
\widehat p=\frac{x}{n}.
\]

Theo ví dụ:

\[
\widehat p_A=\frac{80}{400}=\boxed{0{,}20=20{,}00\%},
\]

\[
\widehat p_B=\frac{105}{420}=\boxed{0{,}25=25{,}00\%}.
\]

Trên scorecard, **cả tỷ lệ lẫn số đếm** nên hiển thị:

| Arm | Conversion | Tỷ lệ |
| --- | ---: | ---: |
| **A** | **80 / 400 user** | **20,0%** |
| **B** | **105 / 420 user** | **25,0%** |

### 3.2. Chênh lệch tuyệt đối và tương đối

Quy ước dấu:

\[
\widehat\Delta=\widehat p_B-\widehat p_A.
\]

\[
\boxed{
\widehat\Delta=25\%-20\%=+5\ \text{điểm phần trăm}.
}
\]

Relative lift:

\[
\frac{\widehat p_B-\widehat p_A}{\widehat p_A}
=\frac{0{,}25-0{,}20}{0{,}20}
=\boxed{+25\%}.
\]

**+5 pp** và **+25% lift tương đối** là hai cách diễn đạt **cùng một chênh lệch quan sát** trên hai thang khác nhau. Không viết “tăng 25 điểm phần trăm” khi ý muốn nói relative lift 25%.

### 3.3. Quy đổi về quy mô mục tiêu cần giả định thêm

Nếu A và B được coi là hai chính sách có thể áp dụng cho cùng quần thể, điểm ước lượng **+5 pp** tương ứng **50 chuyển đổi tăng thêm kỳ vọng trên 1.000 user**:

\[
1.000\times0{,}05=50.
\]

Tuy nhiên, **50 không phải số chuyển đổi tăng thêm đã quan sát**, và không phải dự báo bảo đảm đúng. Phép quy đổi cần những giả định về **tác động nhân quả, đối tượng triển khai, thời gian và tính ổn định của treatment**. CI phải được xem trước khi đem điểm ước lượng nhân với quy mô.

## 4. Khoảng tin cậy là gì, và không phải là gì?

### 4.1. CI cho một tham số

Một **confidence interval 95%** là khoảng do một **quy trình thống kê** tạo ra. Nếu lặp lại cơ chế lấy mẫu/ngẫu nhiên hóa và tính khoảng theo cùng quy trình dưới những giả định phù hợp, **khoảng 95% các khoảng sẽ chứa tham số cố định cần ước lượng**, ở mức độ xấp xỉ hay chính xác tùy phương pháp.

Không diễn giải frequentist CI 95% thành:

> “Với khoảng này đã tính, có 95% xác suất tham số thật nằm trong đó.”

Phát biểu ấy là cách diễn giải theo một **phân phối hậu nghiệm Bayesian**, không phải ý nghĩa frequentist CI thông thường.

### 4.2. CI có điều kiện trên thiết kế và mô hình

Một CI không tự tính:

- **Tracking error** hoặc ghi nhận đơn chậm.
- **Selection bias** do chỉ tính user có exposure.
- **Unmeasured confounding** trong dữ liệu quan sát.
- **Sai định nghĩa tử số/mẫu số**.
- **Không overlap hoặc external validity** khi áp dụng sang quần thể khác.
- **Multiple testing/optional stopping** nếu dùng một CI cố định nhưng chọn thời điểm dừng theo dữ liệu.

**CI hẹp không đồng nghĩa hiệu ứng chắc chắn là nhân quả.** Ngược lại, CI rộng thường cho thấy **thiếu precision**, không phải dữ liệu “không có giá trị”.

### 4.3. Độ rộng CI truyền tải điều gì?

Thông thường, với các điều kiện tương tự:

- n độc lập tăng ⇒ **sampling uncertainty** của nhiều estimator giảm.
- Outcome biến thiên lớn ⇒ CI thường rộng hơn.
- Cluster correlation, trọng số cực đoan, missing và selection có thể làm precision kém.
- Mức tin cậy cao hơn (99% thay vì 95%) ⇒ CI thường rộng hơn.
- Các phương pháp CI khác nhau có thể cho đầu mút khác nhau ở cùng n, nhất là tỷ lệ gần 0 hoặc 1.

**Không suy ngược n chính xác chỉ từ chiều dài error bar** nếu không biết metric, phương pháp, variance, trọng số và thiết kế.

### 4.4. CI, standard deviation, standard error, prediction interval

| Thứ được vẽ | Mô tả | Câu hỏi nó trả lời |
| --- | --- | --- |
| **Standard deviation (SD)** | Phân tán dữ liệu cá thể | User/quan sát khác nhau tới đâu? |
| **Standard error (SE)** | Ước lượng độ lệch chuẩn của phân phối lấy mẫu estimator | Ước lượng điểm sẽ dao động ra sao nếu lặp thí nghiệm? |
| **95% confidence interval** | Khoảng cho **tham số/hiệu ứng** theo một quy trình | Chúng ta ước lượng tham số chính xác tới đâu? |
| **Prediction interval** | Khoảng cho **một quan sát tương lai** theo mô hình | Một user/đơn mới có thể có giá trị trong khoảng nào? |
| **Bayesian credible interval** | Khoảng hậu nghiệm dưới prior/likelihood | Theo mô hình hậu nghiệm, khối lượng xác suất của tham số trong khoảng là bao nhiêu? |
| **Percentile range, IQR** | Phân bố dữ liệu đã quan sát | Các quan sát trong mẫu phân tán như thế nào? |

**Đừng ghi “error bar ±SD” rồi gọi là “CI 95%”.** SD và SE/CI có mục tiêu khác; marker phải có chú giải phương pháp chính xác.

## 5. CI cho tỷ lệ nhị phân: tại sao chọn Wilson?

### 5.1. Wald interval và hạn chế

Một phép xấp xỉ quen thuộc:

\[
\widehat p\pm z_{0{,}975}
\sqrt{\frac{\widehat p(1-\widehat p)}{n}},
\]

với \(z_{0{,}975}\approx1{,}96\). Đây là **Wald interval**.

Vấn đề:

- Khi n nhỏ hoặc \(\widehat p\) sát 0/1, coverage có thể kém.
- Đầu mút có thể **nhỏ hơn 0 hoặc lớn hơn 1**, dù xác suất thật luôn thuộc [0,1].
- CI cho một tỷ lệ không tự cho CI cho **hiệu hai tỷ lệ**.

Với tỷ lệ nhị phân, **Wilson score interval** thường là lựa chọn minh họa tốt hơn Wald CI, dù vẫn phải xét thiết kế lấy mẫu/ngẫu nhiên hóa.

### 5.2. Công thức Wilson 95%

Với \(x\) thành công trên \(n\) quan sát Bernoulli độc lập, \(p=x/n\), \(z=z_{0{,}975}\):

\[
\boxed{
L,U=
\frac{
p+\frac{z^2}{2n}
\ \mp\
z\sqrt{\frac{p(1-p)}n+\frac{z^2}{4n^2}}
}{
1+\frac{z^2}{n}
}.
}
\]

Dấu “−” cho đầu dưới \(L\); “+” cho đầu trên \(U\).

Tính cho bảng A/B giả định:

| Arm | \(x/n\) | Ước lượng | **Wilson CI 95%** |
| --- | --- | ---: | ---: |
| **A** | 80/400 | **20,00%** | **[16,37%; 24,20%]** |
| **B** | 105/420 | **25,00%** | **[21,10%; 29,36%]** |

Các mốc này dùng \(z\approx1{,}959964\) và làm tròn hai chữ số thập phân. Wilson CI vẫn là **khoảng cho tỷ lệ quần thể dưới giả định Bernoulli/phương pháp phù hợp**, không tự loại những vấn đề causal, missingness hay cụm.

### 5.3. Khi nào Wilson cũng không đủ?

Nếu ngẫu nhiên hóa **theo cửa hàng**, còn kết quả là tỷ lệ **người dùng** trong cửa hàng, phép Wilson với n bằng tổng số user mà giả định user độc lập có thể sai. Khi đó cần:

- Aggregate hoặc mô hình theo **đơn vị randomization/cụm**.
- Phương pháp cluster-robust, randomization-based hoặc bootstrap cụm phù hợp.
- Kiểm tra số cụm, kích thước cụm và correlation.

Nếu dữ liệu là khảo sát nhiều tầng/trọng số, cần **survey-design-based CI**, không chỉ cắm tổng n vào công thức Wilson binomial đơn giản.

## 6. CI cho **chênh lệch** B−A quan trọng hơn việc nhìn hai CI riêng

### 6.1. Tại sao phải vẽ CI của hiệu?

Decision thường là:

> “Nếu thay A bằng B, **tỷ lệ chuyển đổi thay đổi bao nhiêu**?”

Đại lượng cần vẽ:

\[
\Delta=p_B-p_A.
\]

CI của A và CI của B **không phải** hai khoảng để đoán trực giác CI cho \(\Delta\). Hai CI riêng có thể **chồng lắp** trong khi CI của hiệu không chứa 0, hoặc ngược lại theo những thủ tục/thiết kế nhất định. **Không kiểm định khác biệt bằng quy tắc “hai thanh CI có chồng nhau hay không”.**

### 6.2. Wald SE của chênh lệch — để đối chiếu

Với hai nhóm user độc lập theo giả định:

\[
\widehat{SE}(\widehat\Delta)
=\sqrt{
\frac{\widehat p_A(1-\widehat p_A)}{n_A}
+
\frac{\widehat p_B(1-\widehat p_B)}{n_B}
}.
\]

Ở đây:

\[
\begin{aligned}
\widehat{SE}
&=\sqrt{
\frac{0{,}20(0{,}80)}{400}
+
\frac{0{,}25(0{,}75)}{420}}\\
&=\sqrt{0{,}00084643}
\approx\boxed{0{,}02909=2{,}91\ \text{pp}}.
\end{aligned}
\]

Khoảng Wald kiểu chuẩn minh họa:

\[
\widehat\Delta\pm1{,}96\,\widehat{SE}
\approx
\boxed{[-0{,}00702;\ 0{,}10702]}
\]

tức gần **[−0,70 pp; +10,70 pp]**.

Đây là **xấp xỉ**. Cho một hiệu hai tỷ lệ, có các phương pháp khác thường hoạt động tốt hơn trong nhiều cấu hình n/p; bài chọn **Newcombe** dựa trên hai Wilson interval để vẽ.

### 6.3. Newcombe CI cho hiệu hai tỷ lệ

Gọi \(p_1=\widehat p_B\), \(p_0=\widehat p_A\), với Wilson intervals \([L_1,U_1]\), \([L_0,U_0]\). Một phương pháp Newcombe dựa trên Wilson (không continuity correction) tính:

\[
\boxed{
L_\Delta=(p_1-p_0)
-\sqrt{(p_1-L_1)^2+(U_0-p_0)^2}
}
\]

và:

\[
\boxed{
U_\Delta=(p_1-p_0)
+\sqrt{(U_1-p_1)^2+(p_0-L_0)^2}.
}
\]

Thay số của A và B:

\[
\boxed{
\widehat\Delta=+5{,}00\ \text{pp},
\qquad
CI_{95\%,\,\mathrm{Newcombe}}
\approx[-0{,}73;\ +10{,}67]\ \text{pp}.
}
\]

Diễn giải: khoảng ước lượng cho hiệu **có chứa 0**, nên dữ liệu này **chưa loại trừ** những hiệu ứng rất gần 0 hoặc âm theo phương pháp và giả định đã dùng. Đồng thời khoảng chứa những tác động dương khá lớn: **không đủ bằng chứng cho tác động dương** không có nghĩa **chứng minh B và A tương đương**.

**Thông điệp trực quan:** Marker ở **+5,00 pp**, thanh CI kéo từ **−0,73 đến +10,67 pp**, đi qua đường tham chiếu **0**.

### 6.4. Chú ý nếu đổi estimand/thang đo

CI cho:

- **Risk difference (pp)**: giá trị null là **0**.
- **Risk ratio/relative risk**: giá trị null là **1**, và trục có thể dùng **log scale** nếu hợp lý.
- **Odds ratio**: giá trị null cũng **1**.
- **Revenue per user (nghìn VND)**: null của hiệu trung bình là **0 nghìn VND/user**.

Không đặt đường tham chiếu 0 cho ratio effect kiểu RR/OR, hoặc ghi hiệu +0,05 là **+0,05%**. Phải nói rõ thang và đơn vị.

## 7. Bốn kiểu biểu đồ hữu ích cho cỡ mẫu và CI

### 7.1. Dot-and-whisker cho tỷ lệ từng arm

Biểu đồ có:

- **Chấm** cho 20,00% (A), 25,00% (B).
- **Whisker** cho Wilson CI 95%: A [16,37%;24,20%], B [21,10%;29,36%].
- Nhãn **80/400** và **105/420** cạnh chấm hoặc trên cùng một bảng đi kèm.
- Trục xác suất với đơn vị **%**, chú giải ghi **Wilson 95%**.

**Tại sao dot-and-whisker thường tốt hơn hai thanh cột có dấu lỗi?** Vì người xem thấy **ước lượng và độ bất định** ngay, thay vì tập trung vào diện tích cột khiến chênh lệch trông lớn hơn hoặc khó đọc khi cắt trục.

Nếu vẫn chọn **bar chart**, trục chiều cao phải được quyết định nhất quán, thường **bắt đầu từ 0** để chiều dài cột không gây hiểu lầm. Với dot plot, có thể phóng vùng giá trị để đọc CI, nhưng phải **gắn nhãn trục/giới hạn rõ ràng**, không gây cảm giác đang vẽ toàn bộ thang 0–100%.

### 7.2. Effect plot cho B−A

Một marker và whisker:

| Estimand | Hiệu B−A | Newcombe CI 95% | Đường tham chiếu |
| --- | ---: | ---: | ---: |
| **Chênh lệch CVR trên user** | **+5,00 pp** | **[−0,73; +10,67] pp** | **0 pp** |

Trục x từ âm sang dương, đường thẳng đứng tại **0**. Một chú giải rõ:

> “Điểm = B−A; đoạn ngang = Newcombe CI 95%; n_A=400 (80 chuyển đổi), n_B=420 (105 chuyển đổi).”

**Không cắt phần âm của trục**: nếu chỉ đặt x từ 0 đến +12 pp, người xem sẽ không thấy CI **đi qua 0** và có thể ngộ nhận B chắc chắn thắng.

### 7.3. Forest plot cho các phân khúc

Mỗi hàng là một nhóm, cùng trục hiệu số và cùng mốc null 0:

| Hàng | A, \(x/n\) | B, \(x/n\) | Hiệu B−A | Newcombe CI 95% xấp xỉ |
| --- | --- | --- | ---: | ---: |
| **Tổng** | 80/400 | 105/420 | **+5,00 pp** | **[−0,73; +10,67] pp** |
| **Khách mới** | 36/240 | 50/252 | **+4,84 pp** | **[−1,91; +11,51] pp** |
| **Quay lại** | 44/160 | 55/168 | **+5,24 pp** | **[−4,69; +14,99] pp** |

**Đừng kết luận hiệu ứng của hai phân khúc khác nhau chỉ vì chiều dài CI khác nhau**. Với hai nhóm, cần một phép kiểm định/tương tác hoặc CI cho **chênh lệch giữa hai hiệu ứng**, với kế hoạch phân tích phù hợp. Khoảng CI riêng lẻ và sự chồng nhau của chúng không phải test heterogeneity.

Forest plot nên có cột **n_A và n_B** hoặc **x_A/n_A, x_B/n_B**. Các hàng phân khúc đã tính từ cùng tổng mẫu; **không coi hàng “Tổng” là một thí nghiệm độc lập khác** khi tổng hợp bằng chứng.

### 7.4. Distribution plot cho biến liên tục

Với thời gian tải trang, thời gian xử lý hoặc doanh thu/user, vẽ:

- **Histogram/density/violin/box plot** để mô tả phân phối cá thể nếu có raw data phù hợp.
- **Dot-and-whisker** riêng cho **mean và CI của mean**.
- Nêu **n, median, IQR** nếu phân phối lệch, không tráo median/IQR thành CI của mean.
- Với dữ liệu lệch mạnh hoặc nhiều 0, cần thảo luận phương pháp suy luận thích hợp.

**Biểu đồ phân phối cá thể** và **CI của hiệu số trung bình** trả lời câu hỏi khác nhau; một box plot không tự thay thế bảng CI cho B−A.

## 8. Một quy trình trực quan hóa có thể kiểm toán

~~~mermaid
flowchart TD
    Q["Chốt câu hỏi và estimand"] --> D["Định nghĩa grain, mẫu số, đơn vị độc lập"]
    D --> V["Đối soát x, n, window, missing, assignment"]
    V --> E["Ước lượng tỷ lệ/mean và hiệu B−A"]
    E --> M{"Loại metric và thiết kế?"}
    M -->|Binary user rate| W["Wilson cho arm; Newcombe cho hiệu"]
    M -->|Mean liên tục| T["Welch/design-based CI thích hợp"]
    M -->|Ratio/cluster/weighted| C["Delta, design-based hoặc cluster inference"]
    W --> P["Dot-and-whisker / effect / forest"]
    T --> P
    C --> P
    P --> R["Nhãn n, effect, CI method, units, reference, caveats"]
    R --> A["Quyết định kèm guardrails & giới hạn"]
~~~

Không có bước “vẽ chart trước rồi chọn kiểu CI nào đẹp nhất”. Cần định nghĩa estimand và cơ chế lấy mẫu **trước** khi chọn CI và biểu đồ.

### 8.1. Các nhãn bắt buộc

Một chart được chia sẻ ra ngoài notebook nên tự trả lời:

1. **Metric gì?** User CVR, RPU, CTR, AOV hay một thống kê khác?
2. **Trên ai?** Người dùng được phân bổ, buyer hay các phiên?
3. **n là bao nhiêu?** n theo từng arm hoặc từng subgroup, cả số thành công khi hợp lý.
4. **Marker biểu thị gì?** Estimate point, trung bình hay median?
5. **Error bar là gì?** Wilson/Newcombe 95% CI, bootstrap 95%, ±SE hay SD?
6. **Đơn vị gì?** %, pp, nghìn VND/user, giây?
7. **Null ở đâu?** 0 cho hiệu số, 1 cho tỷ số.
8. **Cửa sổ và nguồn dữ liệu nào?** 7 ngày sau assignment; thời điểm chốt dữ liệu.

Nếu chart bị tách khỏi văn bản và mất toàn bộ metadata, nó rất dễ bị diễn giải sai.

### 8.2. Hiển thị n mà không tạo nhiều thông tin rối

Với hai arm, ghi trực tiếp **80/400**, **105/420** là đủ. Với hàng chục nhóm:

- Đặt nhãn **n=240, n=252** ở một cột hoặc tooltips rõ ràng.
- Dùng bảng phụ về số sự kiện để không nhồi chữ vào marker.
- Đừng dùng kích thước hình tròn theo n nếu không có thang kích thước và chú giải rõ; diện tích có thể bị hiểu nhầm là effect size.
- Đừng sắp xếp chỉ theo điểm ước lượng cao nhất nếu nhóm nhỏ dễ bị đưa lên đầu vì nhiễu.
- Đối với nhóm n cực nhỏ, có thể ghi **“không đủ precision”** thay vì ẩn nhóm hoặc hiển thị một con số đầy đủ hai chữ số gây vẻ chắc chắn.

## 9. Lựa chọn bảng, trục và màu để không phóng đại bằng chứng

### 9.1. Trục và mốc tham chiếu

**Với rate theo arm:** dot plot có thể cho phạm vi 0–40% nếu được ghi rõ, không che CI. Nếu dùng cột/diện tích, bắt đầu từ 0 để độ cao không gây hiểu sai.

**Với effect plot:** phải có **0 pp**; phần âm và dương đều cần đủ chỗ cho toàn bộ CI. Có thể thêm **vùng có ý nghĩa thực tiễn** nếu ngưỡng được chốt trước và được ghi rõ đó là ngưỡng kinh doanh, không phải mức ý nghĩa thống kê.

**Với ratio effect RR/OR:** reference là **1**, không phải 0; dùng trục log khi phù hợp và chú ý CI không đối xứng trên thang gốc.

### 9.2. Màu không thay thế thông tin

Hãy dùng marker/đường và nhãn để phân biệt A/B, không chỉ màu. Có thể thêm:

- Ký hiệu **tròn/vuông**, nét liền/nét đứt.
- Text **A**, **B** ngay cạnh nhóm.
- Đường tham chiếu 0 và chú giải CI.

Không mặc định **xanh lá = thắng**, **đỏ = thua** khi khoảng còn cắt 0; điều đó là một kết luận kinh doanh chưa được hỗ trợ. Thiết kế nên có độ tương phản và hoạt động ở chế độ in trắng đen/khó phân biệt màu.

### 9.3. Độ chính xác và làm tròn

Ví dụ:

- A: **20,00%**, Wilson [16,37%; 24,20%].
- B: **25,00%**, Wilson [21,10%; 29,36%].
- Hiệu: **+5,00 pp**, Newcombe [−0,73; +10,67] pp.

Không dùng đầu mút CI đã làm tròn để **tính lại** CI của hiệu. Tính mọi đại lượng từ dữ liệu/ước lượng đủ precision, **chỉ làm tròn ở bước hiển thị**.

Nếu mẫu cực nhỏ, dùng hai chữ số thập phân trong rate có thể gây **false precision**; cần cân nhắc một chữ số và ghi n rõ. Trong bài này hai chữ số giúp học viên đối chiếu kết quả code.

## 10. Đừng nhầm “độ bất định giảm” với “hiệu quả tăng”

### 10.1. Mở rộng mẫu làm error bars thay đổi

Giữ nguyên tỷ lệ \(\widehat p=0,25\). Nếu n tăng từ **20 lên 420**, sai số chuẩn Wald minh họa của tỷ lệ giảm từ:

\[
\sqrt{\frac{0{,}25(0{,}75)}{20}}
\approx0{,}0968
\]

xuống:

\[
\sqrt{\frac{0{,}25(0{,}75)}{420}}
\approx0{,}0211.
\]

Ước lượng điểm **vẫn là 25%**, nhưng CI sẽ hẹp hơn khi giả định độc lập tương tự. Điều này nói về **precision**, không phải “treatment hiệu quả hơn”.

**Cảnh báo:** nếu n=420 chỉ là 420 impressions từ **20 user**, không thể mặc nhiên dùng n=420 cho SE theo user. Số cơ hội lớn khác số đơn vị độc lập.

### 10.2. Không dùng “không ý nghĩa” để khẳng định “không tác động”

Trong ví dụ, CI Newcombe [−0,73; +10,67] pp **bao gồm 0**. Ta không có bằng chứng đủ mạnh theo thủ tục này để loại trừ hiệu 0 ở mức danh nghĩa, nhưng cũng **không loại trừ** hiệu +10 pp có ý nghĩa kinh doanh.

Muốn xác nhận **tương đương** hoặc **không kém hơn**, cần định nghĩa **equivalence/non-inferiority margin** từ đầu và dùng thiết kế/phương pháp phù hợp, không suy từ p-value > 0,05.

### 10.3. Độ bất định của hiệu giữa phân khúc

Nhóm quay lại chỉ có **160 A và 168 B**. Dù điểm ước lượng của hiệu tại nhóm này là **+5,24 pp**, khoảng khoảng **−4,69 đến +14,99 pp** rộng hơn khoảng của toàn mẫu. Nguyên nhân chính là ít quan sát trong tầng và tỷ lệ gần giữa phân phối.

Đừng diễn giải **hiệu theo nhóm thiếu precision** thành “nhóm này không có tác động”, cũng đừng tự chọn các nhóm có CI đẹp nhất để khuyến nghị rollout khi chưa có kế hoạch multiple comparisons.

## 11. Với metric liên tục: hiện mean, SD, n và Welch CI

Tỷ lệ chuyển đổi là biến Bernoulli ở cấp user. Với **thời gian hoàn thành quy trình**, **doanh thu/user** hoặc **thời gian tải**, ta thường nghiên cứu một biến liên tục hoặc đếm lệch. Phương pháp CI cần phù hợp với kiểu metric, không sao chép Wilson cho dữ liệu liên tục.

### 11.1. Tình huống độc lập: thời gian hoàn thành (phút)

**Đây là một tình huống khác**, chỉ có bảng thống kê tóm tắt; không cộng dữ liệu vào A/B conversion 820 người ở các mục trước:

| Arm | Số người \(n\) | Trung bình \(\bar y\) | SD mẫu \(s\) |
| --- | ---: | ---: | ---: |
| **A** | **40** | **9,8 phút** | **4,0 phút** |
| **B** | **45** | **8,6 phút** | **5,5 phút** |

Nếu thời gian **càng thấp càng tốt**, chênh lệch ước lượng B−A:

\[
\widehat\Delta_{\mathrm{time}}=8{,}6-9{,}8
=\boxed{-1{,}2\ \text{phút}}.
\]

**Không trộn “âm” với “xấu”**: một hiệu âm ở thời gian xử lý có thể là cải thiện; một hiệu âm ở conversion rate có thể là giảm chuyển đổi. Chú giải nên ghi **“âm = nhanh hơn”** khi phù hợp.

### 11.2. Standard error và Welch–Satterthwaite

Nếu hai nhóm độc lập theo thiết kế, mỗi nhóm có sample variance riêng:

\[
\widehat{SE}_{\mathrm{Welch}}
=\sqrt{\frac{s_A^2}{n_A}+\frac{s_B^2}{n_B}}.
\]

Trong ví dụ:

\[
\begin{aligned}
\widehat{SE}
&=\sqrt{\frac{4{,}0^2}{40}+\frac{5{,}5^2}{45}}\\
&=\sqrt{0{,}4+0{,}67222}\\
&\approx\boxed{1{,}0355\ \text{phút}}.
\end{aligned}
\]

Một CI Welch cho hiệu:

\[
\widehat\Delta
\pm t_{0{,}975,\nu}\widehat{SE},
\]

với:

\[
\nu\approx
\frac{
\left(s_A^2/n_A+s_B^2/n_B\right)^2
}{
\frac{(s_A^2/n_A)^2}{n_A-1}
+
\frac{(s_B^2/n_B)^2}{n_B-1}
}
\approx\boxed{79{,}99}.
\]

Với \(t_{0{,}975,80}\approx1{,}990\):

\[
\boxed{
CI_{95\%,\,\mathrm{Welch}}
\approx[-3{,}26;\ +0{,}86]\ \text{phút}.
}
\]

Khoảng này có chứa 0, không đủ precision để kết luận chắc B giảm thời gian. **Đây là phép minh họa theo mô hình Welch**, giả sử các quan sát độc lập, phương pháp lấy mẫu đúng và phân phối mean có xấp xỉ phù hợp; không phải kết luận tổng quát cho mọi metric thời gian có đuôi dài.

### 11.3. Vì sao không vẽ ±SD thay CI của mean?

Ở A, SD là **4,0 phút**, còn SE của mean là:

\[
SE(\bar Y_A)=4/\sqrt{40}\approx0{,}6325\ \text{phút}.
\]

**SD** mô tả phân tán **thời gian của cá thể**; **SE/CI của mean** mô tả precision của **trung bình quần thể**. Vẽ \(\bar Y\pm SD\) rồi ghi “95% CI” là sai.

Với thời gian/chi tiêu cực lệch, nên xem thêm **median và quantiles**, nhưng phải định nghĩa rõ estimand: **CI của median không phải CI của mean**. Nếu dữ liệu chỉ có \((n,\bar y,s)\), không thể tái tạo trung thực histogram hay box plot của các quan sát thô.

## 12. Bootstrap: khi CI đến từ lấy mẫu lại

### 12.1. Bootstrap theo đúng đơn vị độc lập

Với conversion rate user-level, nếu có bản ghi mỗi user và thiết kế đơn giản:

1. Lấy lại **user thuộc A** có hoàn lại, giữ đúng \(n_A\).
2. Lấy lại **user thuộc B** có hoàn lại, giữ đúng \(n_B\).
3. Tính \(\widehat p_B^\star-\widehat p_A^\star\) cho một lần bootstrap.
4. Lặp nhiều lần và lấy các phân vị thích hợp (ví dụ 2,5% và 97,5%) hoặc dùng phương pháp bootstrap CI khác theo mục tiêu.

**Không lấy lại từng click/đơn** nếu một user có nhiều sự kiện và assignment nằm ở cấp user.

### 12.2. Percentile bootstrap không luôn tốt hơn Newcombe

Một khoảng percentile bootstrap có thể hữu ích để kiểm tra tính nhạy của kết quả, nhưng:

- Với n nhỏ hoặc tỷ lệ hiếm, phân phối bootstrap có thể rời rạc/bất ổn.
- CI percentile không nhất thiết có **coverage** mong muốn.
- Nếu thiết kế **stratified/clustered/paired**, phải bootstrap theo scheme phù hợp chứ không chỉ lấy lại mọi dòng.
- Bootstrap từ dữ liệu bị **selection bias** thường vẫn giữ lại bias ấy.
- CI bootstrap và CI Newcombe dùng hai quy trình khác nhau; không chọn khoảng “có ý nghĩa” hơn sau khi xem kết quả.

**Bootstrap là một phương pháp mô phỏng phân phối estimator, không phải thiết bị tạo thêm người dùng.** 5.000 lần lặp từ 820 user vẫn là **820 user thực trong dữ liệu gốc**.

### 12.3. CI và kiểm định dưới randomization

Nếu A/B được phân bổ ngẫu nhiên theo user, có thể xây một **randomization test** theo đúng assignment scheme để kiểm tra một **sharp null** phù hợp. Điều đó khác việc:

- Tính Wilson CI cho một tỷ lệ.
- Tính Newcombe CI cho **chênh lệch tỷ lệ quần thể**.
- Tính p-value cho một **weak null** như hiệu trung bình bằng 0.

Không mặc định mọi phép permutation cho ra một CI tương đương Newcombe hay kiểm định chính xác mọi null. Cần xác định **estimand, null và thiết kế** trước.

## 13. Hiển thị độ bất định của khảo sát, dữ liệu có trọng số và cụm

### 13.1. Khi n không thể lấy bằng tổng số bản ghi

Giả sử một khảo sát có **100 người trả lời** và được gán trọng số do chọn mẫu không đều:

- 80 người có \(w_i=1\).
- 20 người có \(w_i=3\).

Tổng trọng số:

\[
\sum_iw_i=80(1)+20(3)=140.
\]

Tổng bình phương:

\[
\sum_iw_i^2=80(1^2)+20(3^2)=260.
\]

Một chỉ số **Kish effective sample size**:

\[
\boxed{
n_{\mathrm{eff}}
=\frac{(\sum_iw_i)^2}{\sum_iw_i^2}
=\frac{140^2}{260}
\approx75{,}38.
}
\]

**N thực vẫn là 100**, tổng trọng số là 140, ESS chỉ khoảng 75,4. Trên biểu đồ nên phân biệt rõ:

> “n thực = 100; Kish ESS ≈75,4; tỷ lệ có trọng số; CI tính theo thiết kế khảo sát nếu đã có thông tin thiết kế.”

**Đừng biến ESS thành một số n thay thế trong mọi công thức binomial**. Kish ESS ở đây chỉ chẩn đoán độ tập trung trọng số; variance thực còn phụ thuộc **strata, PSU/cluster, finite-population correction, calibration và cách sinh trọng số**.

### 13.2. Cụm và repeated measurements

Ví dụ:

- 500 giao dịch từ 20 cửa hàng, randomization theo cửa hàng.
- 1.000 ngày-người từ 100 người theo dõi 10 ngày.
- 200 lượt phản hồi từ 50 hộ gia đình.

Các hàng trong cùng cụm có thể tương quan. Một error bar dùng **n=500, 1.000 hoặc 200 như quan sát độc lập** có thể sai.

**Nhãn hợp lý:**

> “20 cửa hàng ngẫu nhiên hóa, 500 giao dịch đo; CI theo cụm cửa hàng.”

Nếu chỉ có **rất ít cụm**, phải nêu giới hạn của các xấp xỉ large-cluster và cân nhắc phương pháp small-sample/design-based thích hợp.

### 13.3. Cỡ mẫu khác biệt giữa các nhóm

Khi hiển thị hai phân khúc:

- Khách mới: **n_A=240**, **n_B=252**.
- Khách quay lại: **n_A=160**, **n_B=168**.

Đừng tự đặt error bars bằng chiều dài bằng nhau hoặc dùng một công thức CI từ tổng n=820 cho mỗi phân khúc. Các hàng có **mẫu số và xác suất khác nhau**, nên cần tính lại CI trên **đúng dữ liệu của từng hàng**.

### 13.4. Chỉ quan sát người trả lời và missing outcome

Nếu chương trình gửi khảo sát hậu kỳ và chỉ người trả lời mới có Y:

- “Đã trả lời” có thể liên quan treatment và outcome, tạo **selection bias**.
- Nhóm có n_obs lớn hơn có thể do phản hồi dễ hơn, không nhất thiết đại diện tốt hơn.
- CI chỉ tính trên respondents sẽ không tự bao gồm uncertainty do missing/selection.

Cần hiển thị **n eligible, n observed, missing rate** theo arm và diễn giải assumptions của phương pháp xử lý missingness. Không điền người mất tracking thành “không chuyển đổi” nếu không có quy tắc dữ liệu và bằng chứng.

## 14. Các bất định khác phải ghi bằng chú thích, không chỉ error bar

| Nguồn bất định | Ví dụ | Cách hiển thị/báo cáo |
| --- | --- | --- |
| **Sampling variability** | 80/400 so 105/420 | CI phù hợp cho tỷ lệ và hiệu, ghi n và phương pháp. |
| **Cỡ mẫu nhỏ trong phân khúc** | 44/160 so 55/168 | Forest plot theo nhóm, CI rộng, n từng hàng. |
| **Selection/attrition** | Một arm mất log nhiều hơn | Bảng theo dõi eligible/observed/missing và cảnh báo; sensitivity riêng. |
| **Measurement error** | Click bị double count hoặc order ghi trễ | Data-quality panel, nguồn, cutoff, reconciliation. |
| **Unmeasured confounding** | Nhắm ưu đãi theo intent không đo | DAG/giả định, sensitivity analysis; CI không tự sửa. |
| **Multiple testing** | Xem 40 phân khúc rồi chọn hiệu lớn nhất | Chú thích exploratory, điều chỉnh/thiết kế xác nhận phù hợp. |
| **Optional stopping** | Dừng thử nghiệm khi một CI vừa không chứa 0 | CI/sequential inference theo stopping scheme. |
| **External validity** | Người dùng thử nghiệm khác thị trường sắp triển khai | Tỷ trọng nhóm đích, effect heterogeneity, giới hạn vận chuyển. |
| **Model uncertainty** | Dự báo phụ thuộc nhiều thuật toán | Kiểm tra độ nhạy mô hình; phân biệt prediction interval và parameter CI. |

### 14.1. Không đưa toàn bộ uncertainty vào một error bar không xác định

Không nên cộng đại số một “biên sai lệch dữ liệu” và một SE rồi gắn nhãn “CI 95% tổng” trừ khi đã có một mô hình thống kê/nhạy cảm xác định rõ. Có thể dùng **scenario bands**, bảng assumptions và phần chú thích riêng bên cạnh CI thống kê, miễn là không đánh tráo chúng.

### 14.2. Hiển thị vùng quyết định và ranh giới kinh doanh

Giả sử doanh nghiệp chỉ xem rollout khi **tác động đạt ít nhất +3 pp**, sau khi xem guardrails và chi phí. Trên **effect plot B−A**:

- Vạch thẳng tại **0 pp** = null effect.
- Vạch thứ hai tại **+3 pp** = **business threshold** giả định.
- Marker ở **+5 pp**, Newcombe CI từ **−0,73 đến +10,67 pp**.

Điểm ước lượng vượt +3 pp nhưng CI có cả vùng **thấp hơn 0 và thấp hơn +3 pp**. Kết luận hợp lý là **chưa đủ precision để bảo đảm vượt ngưỡng**, không phải “B thắng vì điểm estimate vượt threshold”.

Ngưỡng +3 pp chỉ là **giả định dạy học**; với dự án thật, ngưỡng cần xuất phát từ **unit economics, chi phí và rủi ro**.

## 15. Mẫu bố cục scorecard cho dashboard

Một **scorecard + effect plot + data quality panel** thường hỗ trợ quyết định tốt hơn một biểu đồ cột không có chú giải.

### 15.1. Scorecard tối thiểu

| Trường | Giá trị |
| --- | --- |
| **Primary metric** | User 7-day conversion rate |
| **Arm A** | 80/400 = **20,00%**; Wilson 95% **[16,37%;24,20%]** |
| **Arm B** | 105/420 = **25,00%**; Wilson 95% **[21,10%;29,36%]** |
| **Effect B−A** | **+5,00 pp** |
| **Effect CI** | Newcombe 95% **[−0,73;+10,67] pp** |
| **Reference** | **0 pp** |
| **Independent unit** | Randomized user |
| **Analysis window** | 7 ngày sau assignment |
| **Missing outcome** | **0 trong bộ dữ liệu giả định**; phải xác minh từ log thật |
| **Inference** | Chỉ phù hợp khi thiết kế và điều kiện phương pháp thỏa |

### 15.2. Data quality strip

Các chỉ báo nên đặt gần chart:

- **Assignments:** A=400, B=420; target allocation là gì và SRM đã kiểm tra chưa?
- **Distinct user_id:** có trùng hoặc user chuyển arm không?
- **Tracking completion:** có đủ 7 ngày cho mọi user chưa?
- **Missing/late conversions:** có tương đương giữa các arm không?
- **Metric contract:** một user với nhiều đơn vẫn chỉ có Y=1.

Với allocation target **50/50** và n=820, kỳ vọng **410/410**. Trong ví dụ 400/420 không phải bằng chứng ngay về SRM; cần xét kiểm định theo scheme và độ lớn sai lệch, đồng thời tra log. Tính chi-square goodness-of-fit minh họa:

\[
\chi^2=
\frac{(400-410)^2}{410}
+
\frac{(420-410)^2}{410}
\approx0{,}488.
\]

Không dùng n=185 **người mua** để kiểm tra SRM của assignment; SRM liên quan **đơn vị được phân bổ**. Một p-value SRM không nhỏ cũng **không chứng minh mọi tracking đều đúng**.

### 15.3. Accessibility và tính toàn vẹn

Để hình được đọc tốt trên màn hình nhỏ và với người khó phân biệt màu:

- Dùng **nhãn trực tiếp A/B, value và CI**, không chỉ mã màu.
- Chữ và độ tương phản đủ rõ, đường CI không bị marker che mất.
- Giải thích **pp** trong chú thích; tránh viết tắt chưa định nghĩa.
- Nếu nhiều nhóm, **sắp xếp theo thứ tự nghiệp vụ cố định** hoặc effect có ghi rõ, không đảo tùy tiện giữa các biểu đồ.
- Với chart xuất ra ảnh, ghi **nguồn dữ liệu, đơn vị, kỳ đo, phương pháp CI, thời điểm cập nhật** ở caption hoặc bảng đi kèm.
- Bản text tương đương phải nêu **điểm estimate, n, CI, null** để không phụ thuộc duy nhất vào hình.

## 16. Thực hành Python — tính scorecard và Wilson/Newcombe

Mã dưới dùng bộ **bốn ô đúng bảng mục 1**, không cần dữ liệu bên ngoài. Dùng **NumPy, pandas, SciPy, Matplotlib** cho các ví dụ tiếp theo. Nếu chạy trong môi trường chưa cài thư viện, cần cài qua quy trình môi trường của dự án; bài học không tự chạy lệnh terminal.

### 16.1. Tạo bảng và đối soát tử số/mẫu số

~~~python
import numpy as np
import pandas as pd
from scipy.stats import norm, t
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter

data = pd.DataFrame(
    [
        ("new", "A", 240, 36),
        ("new", "B", 252, 50),
        ("returning", "A", 160, 44),
        ("returning", "B", 168, 55),
    ],
    columns=["segment", "arm", "n", "x"],
)

data["nonconverted"] = data["n"] - data["x"]
data["rate"] = data["x"] / data["n"]

assert data[["segment", "arm"]].duplicated().sum() == 0
assert set(data["arm"]) == {"A", "B"}
assert data["n"].gt(0).all()
assert data["x"].ge(0).all()
assert (data["x"] <= data["n"]).all()
assert data["nonconverted"].ge(0).all()
assert data["n"].sum() == 820
assert data["x"].sum() == 185

arm = data.groupby("arm")[["n", "x"]].sum()
arm["rate"] = arm["x"] / arm["n"]

assert arm.loc["A", "n"] == 400
assert arm.loc["A", "x"] == 80
assert arm.loc["B", "n"] == 420
assert arm.loc["B", "x"] == 105
assert np.isclose(arm.loc["A", "rate"], 0.20)
assert np.isclose(arm.loc["B", "rate"], 0.25)

print("Input by segment:\n", data)
print("Arm scorecard:\n", arm)
~~~

**Lưu ý về grain:** Bảng có **bốn hàng tổng hợp**, nhưng n=820 là tổng người dùng theo hợp đồng dữ liệu, không phải bốn người. Nếu có user-level data thật, nên kiểm tra **unique user_id** trước khi groupby. Việc tạo 820 bản ghi giả từ số đếm chỉ để thực hành bootstrap không được coi là thu thập dữ liệu độc lập mới.

### 16.2. Viết hàm Wilson và Newcombe có thể kiểm tra

~~~python
Z95 = norm.ppf(0.975)

def wilson_interval(x, n, z=Z95):
    """Wilson score CI cho tỷ lệ Bernoulli ở mức danh nghĩa 95%."""
    if not (n > 0 and 0 <= x <= n):
        raise ValueError("Yêu cầu n>0 và 0<=x<=n")
    p = x / n
    z2 = z * z
    den = 1 + z2 / n
    center = (p + z2 / (2 * n)) / den
    radius = (
        z * np.sqrt(
            p * (1 - p) / n + z2 / (4 * n * n)
        ) / den
    )
    return float(center - radius), float(center + radius)

def newcombe_diff(x_b, n_b, x_a, n_a, z=Z95):
    """Newcombe CI (Wilson, không continuity correction) cho B-A."""
    p_b = x_b / n_b
    p_a = x_a / n_a
    low_b, high_b = wilson_interval(x_b, n_b, z)
    low_a, high_a = wilson_interval(x_a, n_a, z)
    d = p_b - p_a
    lower = d - np.hypot(p_b - low_b, high_a - p_a)
    upper = d + np.hypot(high_b - p_b, p_a - low_a)
    return float(d), float(lower), float(upper)

a_low, a_high = wilson_interval(80, 400)
b_low, b_high = wilson_interval(105, 420)
d, d_low, d_high = newcombe_diff(105, 420, 80, 400)

print(f"A: 20.00%, Wilson = [{100*a_low:.2f}%, "
      f"{100*a_high:.2f}%]")
print(f"B: 25.00%, Wilson = [{100*b_low:.2f}%, "
      f"{100*b_high:.2f}%]")
print(f"B-A: {100*d:+.2f} pp, Newcombe = "
      f"[{100*d_low:+.2f}; {100*d_high:+.2f}] pp")

assert np.isclose(a_low, 0.16373705973387687)
assert np.isclose(a_high, 0.24197031686670106)
assert np.isclose(b_low, 0.2109799301029926)
assert np.isclose(b_high, 0.2935517865810981)
assert np.isclose(d, 0.05)
assert np.isclose(d_low, -0.007306835130363253)
assert np.isclose(d_high, 0.10667238261402048)
~~~

**Tại sao không dùng tỷ lệ đã làm tròn?** Hàm tính từ x,n và trả về **thang xác suất 0–1**; chỉ nhân 100 khi hiển thị. Làm vậy giảm lỗi lẫn **% và pp**.

### 16.3. Ghi metadata CI vào scorecard

~~~python
arm = arm.copy()
arm["ci_low"] = [
    wilson_interval(
        int(arm.loc[g, "x"]), int(arm.loc[g, "n"])
    )[0] for g in arm.index
]
arm["ci_high"] = [
    wilson_interval(
        int(arm.loc[g, "x"]), int(arm.loc[g, "n"])
    )[1] for g in arm.index
]
arm["ci_method"] = "Wilson score, nominal 95%"

effect = pd.DataFrame([{
    "metric": "7d_user_conversion_B_minus_A",
    "estimate": d,
    "ci_low": d_low,
    "ci_high": d_high,
    "ci_method": "Newcombe/Wilson, nominal 95%",
    "n_A": int(arm.loc["A", "n"]),
    "n_B": int(arm.loc["B", "n"]),
    "x_A": int(arm.loc["A", "x"]),
    "x_B": int(arm.loc["B", "x"]),
    "null_value": 0.0,
    "effect_unit": "probability difference; display in pp",
}])
print(arm.round(6))
print(effect.T)

assert arm["ci_low"].le(arm["rate"]).all()
assert arm["ci_high"].ge(arm["rate"]).all()
assert effect.loc[0, "ci_low"] < 0 < effect.loc[0, "ci_high"]
~~~

Các trường **ci_method**, **n**, **unit**, **null_value** nên đi cùng dữ liệu vẽ chart. Nếu người khác thay Newcombe bằng Wald mà giữ cùng tên trường “CI95” không có metadata, dashboard sẽ khó kiểm soát sự thay đổi phương pháp.

## 17. Thực hành Python — vẽ ba biểu đồ có n và CI

### 17.1. Dot-and-whisker của tỷ lệ từng arm

~~~python
groups = ["A", "B"]
y_positions = [1, 0]
point = np.array([float(arm.loc[g, "rate"]) for g in groups])
lower = np.array([float(arm.loc[g, "ci_low"]) for g in groups])
upper = np.array([float(arm.loc[g, "ci_high"]) for g in groups])

fig, ax = plt.subplots(figsize=(9, 3.2))
ax.errorbar(
    point,
    y_positions,
    xerr=np.vstack([point - lower, upper - point]),
    fmt="o",
    capsize=5,
    markersize=8,
    linestyle="none",
)
ax.set_yticks(y_positions)
ax.set_yticklabels([
    "A: 80/400 user",
    "B: 105/420 user",
])
ax.set_xlim(0, 0.4)
ax.xaxis.set_major_formatter(PercentFormatter(xmax=1))
ax.set_xlabel("7-day user conversion rate")
ax.set_title("Ước lượng điểm và Wilson CI 95% theo arm")
ax.grid(axis="x", alpha=0.25)
fig.tight_layout()
plt.show()
~~~

**Cách đọc:** Mỗi chấm là **tỷ lệ người dùng** và thanh ngang là **Wilson 95% CI**. Không nhìn hai whiskers rồi suy luận bằng quy tắc overlap; biểu đồ hiệu B−A ở mục tiếp theo mới trực tiếp trả lời câu hỏi “B tốt hơn A bao nhiêu?”.

### 17.2. Effect plot: mốc null 0 và ngưỡng +3 pp

~~~python
fig, ax = plt.subplots(figsize=(9, 3.0))
ax.errorbar(
    x=[100 * d], y=[0],
    xerr=np.array([[100 * (d - d_low)],
                   [100 * (d_high - d)]]),
    fmt="o",
    markersize=8,
    capsize=6,
)
ax.axvline(0, linestyle="--", label="Null effect = 0 pp")
ax.axvline(
    3, linestyle=":",
    label="Ngưỡng kinh doanh giả định = +3 pp"
)
ax.set_xlim(-5, 15)
ax.set_yticks([0])
ax.set_yticklabels(["B − A (n=420 so với 400)"])
ax.set_xlabel("Chênh lệch chuyển đổi, điểm phần trăm (pp)")
ax.set_title("B−A = +5,00 pp; Newcombe CI 95%")
ax.legend(loc="upper right")
ax.grid(axis="x", alpha=0.25)
fig.tight_layout()
plt.show()
~~~

**Quan trọng:** Vạch **+3 pp** là tiêu chí kinh doanh minh họa, **không phải** ranh giới p-value hay “95% CI của target”. CI đi qua **0**, vì vậy không được tô màu chấm thành “đã xác nhận thắng” chỉ vì estimate nằm bên phải +3.

### 17.3. Forest plot toàn bộ và hai phân khúc

~~~python
rows = [
    ("Tổng", 80, 400, 105, 420),
    ("Khách mới", 36, 240, 50, 252),
    ("Quay lại", 44, 160, 55, 168),
]

forest = []
for label, xa, na, xb, nb in rows:
    estimate, lo, hi = newcombe_diff(xb, nb, xa, na)
    forest.append({
        "label": label,
        "estimate_pp": 100 * estimate,
        "low_pp": 100 * lo,
        "high_pp": 100 * hi,
        "n_A": na,
        "n_B": nb,
        "x_A": xa,
        "x_B": xb,
    })

forest = pd.DataFrame(forest)
assert np.isclose(
    forest.loc[forest["label"].eq("Tổng"),
               "estimate_pp"].iloc[0], 5.0
)
print(forest.round(3).to_string(index=False))

y = np.arange(len(forest))[::-1]
center = forest["estimate_pp"].to_numpy()
low = forest["low_pp"].to_numpy()
high = forest["high_pp"].to_numpy()

fig, ax = plt.subplots(figsize=(10, 4.4))
ax.errorbar(
    center, y,
    xerr=np.vstack([center - low, high - center]),
    fmt="o", capsize=5, linestyle="none",
)
ax.axvline(0, linestyle="--")
ax.set_yticks(y)
ax.set_yticklabels([
    f"{r.label}: {r.x_A}/{r.n_A} A; {r.x_B}/{r.n_B} B"
    for r in forest.itertuples(index=False)
])
ax.set_xlim(-10, 20)
ax.set_xlabel("B − A, điểm phần trăm (pp)")
ax.set_title("Hiệu chuyển đổi theo phân khúc — Newcombe CI 95%")
ax.grid(axis="x", alpha=0.25)
fig.tight_layout()
plt.show()
~~~

**Không xem tổng và các phân khúc là ba nghiên cứu độc lập.** Hai phân khúc **cộng lại thành tổng**; forest plot dùng để hiểu độ bất định và tính khác biệt có thể có theo X, không để đếm “ba kết quả dương” như ba bằng chứng độc lập.

### 17.4. Đối soát CI của phân khúc

~~~python
new = forest.loc[forest["label"].eq("Khách mới")].iloc[0]
ret = forest.loc[forest["label"].eq("Quay lại")].iloc[0]

assert np.isclose(new["estimate_pp"], 4.841269841269841)
assert np.isclose(new["low_pp"], -1.905575808835283)
assert np.isclose(new["high_pp"], 11.508364238409577)

assert np.isclose(ret["estimate_pp"], 5.238095238095236)
assert np.isclose(ret["low_pp"], -4.693569616913861)
assert np.isclose(ret["high_pp"], 14.985592592155128)

assert (forest["low_pp"] <= forest["estimate_pp"]).all()
assert (forest["estimate_pp"] <= forest["high_pp"]).all()
~~~

Độ rộng của CI thay đổi theo **n trong tầng và tỷ lệ quan sát**, không tự phản ánh “chất lượng thực thi” tốt hơn của một nhóm. Mọi claim về subgroup effect cần xét tương tác, prespecification và multiple comparisons.

## 18. Thực hành Python — metric liên tục, bootstrap và ESS

### 18.1. Welch CI từ tóm tắt dữ liệu liên tục

Không cần giả vờ có raw records khi bài chỉ cho n/mean/SD:

~~~python
n_a, mean_a, sd_a = 40, 9.8, 4.0
n_b, mean_b, sd_b = 45, 8.6, 5.5

time_diff = mean_b - mean_a
v_a = sd_a ** 2 / n_a
v_b = sd_b ** 2 / n_b
time_se = np.sqrt(v_a + v_b)

df_welch = (v_a + v_b) ** 2 / (
    v_a ** 2 / (n_a - 1) +
    v_b ** 2 / (n_b - 1)
)
tcrit = t.ppf(0.975, df=df_welch)
time_ci = (
    time_diff - tcrit * time_se,
    time_diff + tcrit * time_se,
)

print("Time difference B-A:", time_diff, "minutes")
print("Welch SE:", time_se)
print("Welch degrees of freedom:", df_welch)
print("Welch 95% CI:", time_ci)

assert np.isclose(time_diff, -1.2)
assert np.isclose(time_se, 1.0354816378006046)
assert np.isclose(df_welch, 79.98959322733845)
assert time_ci[0] < 0 < time_ci[1]
~~~

**Không tạo histogram từ bốn thống kê tổng hợp** rồi gọi đó là phân bố quan sát: các phân bố khác nhau có thể cùng n/mean/SD nhưng có hình dạng hoàn toàn khác nhau.

### 18.2. User-level bootstrap conversion — minh họa

Nếu các outcome 0/1 của từng user đã được quan sát đầy đủ, bảng \(x/n\) đủ để **tạo lại một vector 0/1 cho mục đích minh họa bootstrap đơn giản**. Thứ tự vector dưới đây không chứa thông tin thực về thời điểm chuyển đổi:

~~~python
rng = np.random.default_rng(2026)
outcome_a = np.r_[np.ones(80), np.zeros(320)]
outcome_b = np.r_[np.ones(105), np.zeros(315)]

assert len(outcome_a) == 400
assert len(outcome_b) == 420
assert outcome_a.sum() == 80
assert outcome_b.sum() == 105

N_BOOT = 5000
boot_diff = np.empty(N_BOOT, dtype=float)

for i in range(N_BOOT):
    draw_a = rng.choice(outcome_a, size=len(outcome_a),
                        replace=True)
    draw_b = rng.choice(outcome_b, size=len(outcome_b),
                        replace=True)
    boot_diff[i] = draw_b.mean() - draw_a.mean()

percentile_95 = np.quantile(boot_diff, [0.025, 0.975])
print("Bootstrap percentile interval, B-A:", percentile_95)
print("Newcombe B-A interval:", (d_low, d_high))
~~~

Đây là **bootstrap hai mẫu user độc lập có điều kiện trên số người mỗi arm**. Nếu randomization có **strata, matched pairs, repeated measures hoặc clusters**, phải xây bootstrap theo thiết kế đó; không dùng thẳng vector tổng hợp rồi bỏ cấu trúc. Kết quả bootstrap có thể khác Newcombe và khác giữa các lần chạy/seed — **không thay bằng một con số bịa “chắc chắn” trong bài**.

### 18.3. ESS khi có trọng số

~~~python
weights = np.r_[np.ones(80), np.full(20, 3.0)]
n_observed = len(weights)
sum_weights = weights.sum()
ess_kish = sum_weights**2 / np.square(weights).sum()

assert n_observed == 100
assert np.isclose(sum_weights, 140)
assert np.isclose(np.square(weights).sum(), 260)
assert np.isclose(ess_kish, 75.38461538461539)

print({
    "observed_n": n_observed,
    "sum_weights": sum_weights,
    "Kish_ESS": ess_kish,
})
~~~

Đây là **ví dụ khảo sát riêng**, không được cộng 100 mẫu này vào dữ liệu A/B 820 người. Trong khảo sát thật, cần survey-design-based variance nếu có phân tầng/cụm/hiệu chỉnh; **ESS không phải n duy nhất để thay vào mọi Wilson CI**.

## 19. Thực hành R — Wilson, Newcombe và biểu đồ

Các đoạn dùng **base R**, không yêu cầu thư viện ngoài. Số liệu đầu vào giống Python, nhưng các ngôn ngữ có thuật toán hiển thị khác nhau; điều quan trọng là **ước lượng và công thức được đối soát**.

### 19.1. Tạo bảng và kiểm tra tổng

~~~r
data <- data.frame(
  segment = c("new", "new", "returning", "returning"),
  arm = c("A", "B", "A", "B"),
  n = c(240L, 252L, 160L, 168L),
  x = c(36L, 50L, 44L, 55L),
  stringsAsFactors = FALSE
)
data$nonconverted <- data$n - data$x
data$rate <- data$x / data$n

stopifnot(
  nrow(data) == 4L,
  all(data$n > 0),
  all(data$x >= 0),
  all(data$x <= data$n),
  sum(data$n) == 820L,
  sum(data$x) == 185L,
  !anyNA(data)
)

summary <- aggregate(cbind(n, x) ~ arm, data = data, sum)
summary$rate <- summary$x / summary$n
print(summary)

stopifnot(summary$n[summary$arm == "A"] == 400L)
stopifnot(summary$n[summary$arm == "B"] == 420L)
stopifnot(summary$x[summary$arm == "A"] == 80L)
stopifnot(summary$x[summary$arm == "B"] == 105L)
~~~

### 19.2. Wilson và Newcombe trong base R

~~~r
wilson <- function(x, n, z = qnorm(0.975)) {
  stopifnot(n > 0, x >= 0, x <= n)
  p <- x / n
  den <- 1 + z^2 / n
  center <- (p + z^2 / (2 * n)) / den
  radius <- (
    z * sqrt(
      p * (1 - p) / n + z^2 / (4 * n^2)
    ) / den
  )
  c(low = center - radius, high = center + radius)
}

newcombe <- function(xb, nb, xa, na) {
  pb <- xb / nb
  pa <- xa / na
  wb <- wilson(xb, nb)
  wa <- wilson(xa, na)
  d <- pb - pa
  c(
    estimate = d,
    low = d - sqrt((pb - wb[["low"]])^2 +
                   (wa[["high"]] - pa)^2),
    high = d + sqrt((wb[["high"]] - pb)^2 +
                    (pa - wa[["low"]])^2)
  )
}

ci_a <- wilson(80, 400)
ci_b <- wilson(105, 420)
effect <- newcombe(105, 420, 80, 400)
print(ci_a)
print(ci_b)
print(effect)

stopifnot(abs(ci_a[["low"]] - 0.1637370597) < 1e-8)
stopifnot(abs(ci_b[["high"]] - 0.2935517866) < 1e-8)
stopifnot(abs(effect[["estimate"]] - 0.05) < 1e-12)
stopifnot(abs(effect[["low"]] + 0.0073068351) < 1e-8)
stopifnot(abs(effect[["high"]] - 0.1066723826) < 1e-8)
~~~

### 19.3. Dot plot cho tỷ lệ và effect plot B−A

~~~r
old_par <- par(mfrow = c(1, 2), mar = c(5, 6, 4, 1))

# (1) Tỷ lệ arm, Wilson CI.
rates <- c(0.20, 0.25)
pos <- c(2, 1)
plot(
  rates, pos,
  xlim = c(0, 0.40),
  ylim = c(0.5, 2.5),
  xlab = "User conversion rate",
  ylab = "",
  yaxt = "n",
  main = "Wilson CI 95%",
  pch = 19
)
axis(
  2, at = pos,
  labels = c("A: 80/400", "B: 105/420"),
  las = 1
)
segments(
  x0 = c(ci_a["low"], ci_b["low"]),
  y0 = pos,
  x1 = c(ci_a["high"], ci_b["high"]),
  y1 = pos
)

# (2) Chênh lệch theo pp, Newcombe CI.
plot(
  x = 100 * effect[["estimate"]],
  y = 1,
  xlim = c(-5, 15),
  ylim = c(0.7, 1.3),
  yaxt = "n",
  ylab = "",
  xlab = "B - A, điểm phần trăm (pp)",
  main = "Newcombe CI 95%",
  pch = 19
)
segments(
  x0 = 100 * effect[["low"]],
  y0 = 1,
  x1 = 100 * effect[["high"]],
  y1 = 1
)
abline(v = 0, lty = 2)
abline(v = 3, lty = 3)  # Ngưỡng nghiệp vụ minh họa.
axis(2, at = 1, labels = "B - A", las = 1)
par(old_par)
~~~

**Lưu ý về trục:** Trục bên trái hiển thị tỷ lệ dưới dạng 0–0,40 trong base R; nếu muốn in nhãn theo %, có thể tạo ticks thủ công hoặc chuyển toàn bộ dữ liệu sang thang %. Trục phải đã nhân 100 nên có **đơn vị pp**, và có cả phần âm.

### 19.4. Forest plot trong R

~~~r
forest <- data.frame(
  label = c("Tổng", "Khách mới", "Quay lại"),
  xa = c(80L, 36L, 44L),
  na = c(400L, 240L, 160L),
  xb = c(105L, 50L, 55L),
  nb = c(420L, 252L, 168L),
  stringsAsFactors = FALSE
)

effects <- t(vapply(seq_len(nrow(forest)), function(i) {
  newcombe(
    forest$xb[i], forest$nb[i],
    forest$xa[i], forest$na[i]
  )
}, numeric(3)))

forest$estimate_pp <- 100 * effects[, "estimate"]
forest$low_pp <- 100 * effects[, "low"]
forest$high_pp <- 100 * effects[, "high"]
print(forest)

y <- rev(seq_len(nrow(forest)))
plot(
  forest$estimate_pp, y,
  xlim = c(-10, 20),
  ylim = c(0.5, 3.5),
  yaxt = "n",
  ylab = "",
  xlab = "B - A, điểm phần trăm (pp)",
  main = "Forest plot - Newcombe CI 95%",
  pch = 19
)
axis(2, at = y, labels = paste0(
  forest$label, ": ",
  forest$xa, "/", forest$na, " A; ",
  forest$xb, "/", forest$nb, " B"
), las = 1)
segments(
  forest$low_pp, y, forest$high_pp, y
)
abline(v = 0, lty = 2)
~~~

Trong một thiết kế thật, nếu các hàng là nhiều subgroup được khám phá hậu nghiệm, cần chú thích **exploratory** và xem vấn đề **multiple testing**; không gộp các hàng như nhiều lần xác nhận độc lập.

### 19.5. Welch CI từ tóm tắt dữ liệu liên tục

~~~r
na <- 40
nb <- 45
ma <- 9.8
mb <- 8.6
sda <- 4.0
sdb <- 5.5

v_a <- sda^2 / na
v_b <- sdb^2 / nb
se <- sqrt(v_a + v_b)
df_welch <- (v_a + v_b)^2 /
  (v_a^2 / (na - 1) + v_b^2 / (nb - 1))
diff_time <- mb - ma
ci_time <- diff_time + c(-1, 1) *
  qt(0.975, df_welch) * se

print(c(
  diff_minutes = diff_time,
  SE_minutes = se,
  df = df_welch,
  lower = ci_time[1],
  upper = ci_time[2]
))
stopifnot(abs(diff_time + 1.2) < 1e-12)
stopifnot(abs(se - 1.0354816378) < 1e-8)
stopifnot(ci_time[1] < 0, ci_time[2] > 0)
~~~

**Không chạy histogram từ mô hình giả định mà nói là dữ liệu thật**. Phần Welch trên chỉ có thống kê tóm tắt, nên chart phù hợp là **mean và CI của mean/effect**, còn phân phối thô chưa được biết.

## 20. Quy trình xuất biểu đồ kiểm toán được

### 20.1. Tách phép tính và phần trình bày

Một workflow tốt:

1. **Tính bảng chuẩn hóa** có n, x, estimate, CI method, CI endpoints, units, window.
2. **Assert** các quy tắc: n>0, \(0\le x\le n\), CI chứa estimate khi hợp lý, no duplicate grain.
3. **Đối chiếu** A/B totals và các tầng cộng đúng tổng.
4. **Tạo plot** chỉ từ bảng đã có CI, không viết lại công thức ở nhiều script đồ họa.
5. **Ghi metadata**: mốc dữ liệu, mô tả cohort, đơn vị randomization, thiết kế/công thức.
6. **Kiểm tra thị giác**: nhãn không chồng nhau, trục chứa toàn bộ whisker, đường 0 hiện rõ, chữ và thang đủ đọc.
7. **Soát diễn giải**: marker không bị gọi là “chắc chắn”, CI không bị nói là xác suất posterior, nhóm ít mẫu không bị che.
8. **Lưu phiên bản biểu đồ** cùng câu lệnh và bảng số liệu nguồn trong quy trình nội bộ của dự án nếu có hệ thống phù hợp.

### 20.2. Một schema đề xuất cho bản export

| Cột | Ví dụ |
| --- | --- |
| experiment_id | DEMO-7D-AB (mã giả định) |
| metric | user_7d_conversion |
| arm | A hoặc B |
| segment | all/new/returning |
| numerator | Số user chuyển đổi |
| denominator | Số user đủ điều kiện |
| unit_of_randomization | user |
| estimate | Xác suất 0–1 |
| ci_level | 0,95 |
| ci_method | Wilson/Newcombe, tùy đại lượng |
| ci_low, ci_high | Thang xác suất 0–1 |
| analysis_window | 7 ngày sau assignment |
| cutoff | Ngày chốt theo thực tế khi sử dụng |
| notes | Quy tắc thiếu dữ liệu, exclusions, thiết kế |

**Không ghi cutoff tùy ý trong dữ liệu thật**; tài liệu ví dụ này không có mốc production cụ thể.

## 21. Cách diễn giải cho người ra quyết định

### 21.1. Mẫu báo cáo ngắn nhưng đủ chứng cứ

> **Kết quả giả định:** Trong thí nghiệm ngẫu nhiên hóa theo người dùng, nhóm A có **80/400 chuyển đổi (20,0%)**, nhóm B có **105/420 (25,0%)**, trong **7 ngày sau phân bổ**.
>
> **Ước lượng hiệu B−A:** **+5,00 điểm phần trăm**, tương ứng relative lift điểm ước lượng **+25%** so với A.
>
> **Độ bất định:** Wilson CI 95% của A **[16,37%; 24,20%]**, B **[21,10%; 29,36%]**. Newcombe CI 95% cho **chênh lệch B−A [−0,73; +10,67] điểm phần trăm**. Khoảng của hiệu **chứa 0**; dữ liệu không đủ để khẳng định đã xác nhận B tốt hơn A theo thủ tục này.
>
> **Cỡ mẫu và thiết kế:** Đơn vị độc lập giả định là **randomized user**; n_A=400, n_B=420. Các tầng khách mới/quay lại có CI rộng hơn và **không chứng minh khác biệt hiệu quả giữa tầng**.
>
> **Giới hạn:** Cần xác minh randomization, SRM, tracking, cửa sổ đủ kỳ, missing/attrition, phương pháp phân tích và guardrails. Error bars không tự sửa sai lệch đo lường hoặc chọn mẫu.
>
> **Hành động tiếp theo:** Đối chiếu ngưỡng lợi ích tối thiểu và chi phí trước khi quyết định. Nếu cần phân biệt tác động +3 pp với 0 đáng tin hơn, lập kế hoạch power/cỡ mẫu và stopping rule phù hợp; không kéo dài hay dừng tùy tiện theo p-value xem hằng ngày.

**Không được viết:** “B có 95% cơ hội thắng A” chỉ từ Newcombe CI 95%; khoảng frequentist này không trả xác suất hậu nghiệm của việc B thắng.

### 21.2. Hai kiểu câu hỏi khi đọc cùng một hình

**Câu hỏi mô tả:** “B có tỷ lệ quan sát là bao nhiêu?” — **25% trên 420 user**.

**Câu hỏi suy luận:** “Chênh lệch B−A trong quần thể có thể ở đâu, với giả định thiết kế và phương pháp CI?” — điểm **+5 pp** và CI **[−0,73; +10,67] pp**.

**Câu hỏi quyết định:** “Nếu rollout, lợi ích có đủ lớn so với chi phí, rủi ro và khác biệt quần thể không?” — cần **ngưỡng, guardrails, power và khả năng vận chuyển tác động**, không chỉ một CI.

## 22. Các lỗi trực quan hóa thường gặp

| Sai lầm | Vì sao sai | Cách sửa |
| --- | --- | --- |
| Chỉ ghi “A=20%, B=25%” | Người đọc không biết 20/100 hay 2.000/10.000. | Ghi **80/400, 105/420**, kèm CI và kỳ đo. |
| Coi số events là n độc lập | Một user/cụm có nhiều events. | Ghi **đơn vị ngẫu nhiên hóa**, xây SE theo đúng cấp. |
| Dùng ±SD và gọi “95% CI” | SD mô tả phân tán cá thể, không phải precision của mean. | Gắn nhãn đúng SD/SE/CI; dùng CI cho câu hỏi mean. |
| Coi hai CI Wilson riêng là CI của hiệu | Bỏ sai covariance/variance hiệu và phương pháp khác. | Tính **CI trực tiếp cho B−A**, như Newcombe phù hợp. |
| Hai CI overlap nên kết luận không có khác biệt | Overlap không phải kiểm định chuẩn của hiệu. | Xem CI/test của **effect** theo design. |
| Cắt trục effect từ 0 đến +12 pp | Che phần CI âm. | Vẽ đủ CI và đường **0 pp**. |
| Dùng bar chart không gốc 0 để phóng đại rate | Chiều cao cột sai trực giác. | Bắt đầu bar từ 0 hoặc dùng dot plot có trục ghi rõ. |
| Dùng cỡ marker theo n mà không chú giải | Dễ nhầm kích thước với độ lớn effect. | Ghi n bằng text/bảng, có thang nếu mã hóa diện tích. |
| Nói “95% xác suất tham số nằm trong CI” | Sai diễn giải frequentist CI. | Nêu coverage của **quy trình** theo giả định. |
| Dùng Wilson không xét cụm/trọng số | Công thức Bernoulli độc lập có thể sai variance. | Dùng design/cluster/survey inference phù hợp. |
| Đánh dấu nhóm có p>0,05 là “không tác động” | Thiếu power không chứng minh null/equivalence. | Báo CI, MDE và điều kiện equivalence nếu muốn. |
| So sánh subgroup chỉ bằng CI overlap | Không trực tiếp kiểm định interaction/heterogeneity. | CI/test cho **difference-in-effects**, kế hoạch định trước. |
| Tạo box plot từ mean/SD/n tổng hợp | Không biết phân bố cá thể thật. | Chỉ vẽ mean/SE/CI từ summary, không bịa raw data. |
| Rút CI sau khi xóa outlier không có lý do | Thay đổi dữ liệu/estimand theo kết quả. | Tiêu chí QC trước phân tích; báo sensitivity. |
| Gộp CI thống kê với bias scenario không khai báo | Khác nguồn bất định, thiếu định nghĩa xác suất. | Tách error bars thống kê và scenario assumptions. |
| Chọn metric/chọn giờ dừng khi CI vừa đẹp | Multiple testing/optional stopping làm sai coverage. | Prespecify hoặc dùng sequential methods. |
| Viết +25% thành +25 pp | Relative lift khác absolute difference. | Ghi rõ **+5 pp, +25% relative**. |
| Không ghi missing/eligible denominator | Có thể đang chọn mẫu hậu treatment. | Data-quality panel và analysis population. |

## 23. Checklist trước khi xuất bản dashboard/biểu đồ

1. **Đúng metric?** Nêu rõ tử số, mẫu số, cửa sổ và quy tắc hợp lệ.
2. **Đúng grain?** User/session/store/household được ngẫu nhiên hóa hay quan sát ở cấp nào?
3. **N đã đối soát?** \(x\le n\), totals khớp strata, không có duplicate hoặc missing được biến thành 0 vô căn cứ?
4. **Đúng estimand?** Tỷ lệ nhóm, chênh lệch B−A, relative lift, mean hay ratio-of-totals?
5. **Đúng CI method?** Wilson/Newcombe cho hai tỷ lệ độc lập, Welch cho mean liên tục, hoặc phương pháp theo cluster/survey?
6. **CI là loại gì?** 90/95/99%, SE, SD, prediction hay credible interval?
7. **Đúng đơn vị?** %, pp, giây, phút, VND/user; có ghi rõ dấu B−A?
8. **Trục đủ chứa CI?** Null 0/1 rõ, không che phần âm hoặc dương?
9. **Mọi điểm đều có n?** Nếu nhiều nhóm, có bảng/nhãn n và x/n rõ?
10. **Có phân biệt n thực/ESS/số cụm?** Không dùng event count thay randomized unit?
11. **Phân khúc có được định trước?** Nếu khám phá, ghi chú multiple testing và uncertainty?
12. **Có rủi ro bias?** Missingness, measurement error, noncompliance, attrition và unmeasured confounding?
13. **Có guardrails và ngưỡng kinh doanh?** Đừng chỉ báo một KPI thành công.
14. **Có thể tái lập?** Data contract, công thức, code, cutoff và version của chart được ghi?
15. **Diễn giải được kiểm tra?** Không gọi CI là xác suất posterior hoặc hiệu quan sát là tác động chắc chắn?

## 24. Bài tập thực hành

Các bài **A–C** dùng đúng dữ liệu A/B giả định **820 người** ở mục 1. Bài **D** là tình huống thời gian hoàn thành riêng ở mục 11. Bài **E** và **F** là những tình huống độc lập; **không cộng các mẫu hoặc kết quả giữa các bài**.

### Bài A — Tính tỷ lệ, cỡ mẫu và lift

1. Với A **80/400** và B **105/420**, tính hai tỷ lệ chuyển đổi.
2. Tính hiệu **B−A** theo **điểm phần trăm**, và relative lift theo %.
3. Trong mỗi arm, n là số user hay số conversions? Người có hai đơn được tính mấy lần trong metric này?
4. Với 1.000 user ở quần thể có giả định transport phù hợp, +5 pp tương ứng bao nhiêu conversion tăng thêm **kỳ vọng**?
5. Tại sao không nên ghi số tăng thêm ấy là số conversion đã xảy ra?

### Bài B — Wilson và Newcombe

1. Vì sao Wald CI có thể kém khi tỷ lệ rất nhỏ hoặc n ít?
2. Đối chiếu Wilson CI 95% của A **[16,37%;24,20%]** và B **[21,10%;29,36%]**.
3. Tính hoặc đối chiếu Newcombe CI cho hiệu B−A: **[−0,73;+10,67] pp**.
4. Hai CI của arm có phần chồng lắp; có đủ để suy ra CI của hiệu chứa 0 không?
5. CI của hiệu đi qua 0, nhưng cũng chứa +10 pp: kết luận nào đúng, kết luận nào sai?

### Bài C — Forest plot phân khúc

1. Tính chênh lệch **khách mới** B−A từ 36/240 và 50/252.
2. Tính chênh lệch **khách quay lại** từ 44/160 và 55/168.
3. Nhóm nào có khoảng Newcombe 95% rộng hơn, và vì sao?
4. Vẽ phác họa effect forest plot với trục từ **−10 đến +20 pp**, đường tham chiếu **0**, ghi n_A/n_B và marker cho **Tổng, Khách mới, Quay lại**.
5. Có thể tuyên bố “B hiệu quả hơn ở nhóm quay lại” chỉ vì điểm +5,24 pp lớn hơn +4,84 pp không?

### Bài D — Mean, SD, SE và Welch CI

Tình huống thời gian hoàn thành riêng:

| Arm | n | Mean (phút) | SD (phút) |
| --- | ---: | ---: | ---: |
| A | 40 | 9,8 | 4,0 |
| B | 45 | 8,6 | 5,5 |

1. Tính mean difference B−A và xác định chiều nào là tốt hơn.
2. Tính Welch SE của chênh lệch.
3. Với df gần 80 và t critical 1,990, tính CI gần đúng.
4. Nếu trên chart vẽ mean±SD, có được gọi là CI của mean không?
5. Từ n,mean,SD, có tái tạo được histogram dữ liệu cá thể thật không?

### Bài E — Trọng số và cỡ mẫu hiệu dụng

Trong khảo sát riêng có **80 người trọng số 1 và 20 người trọng số 3**:

1. n thực là bao nhiêu, tổng trọng số là bao nhiêu?
2. Tính Kish ESS.
3. Có nên dùng ESS ≈75,38 như số người được randomize không?
4. Nếu khảo sát có sampling strata/PSU, Wilson CI đơn giản với n=100 đã đủ chưa?
5. Gợi ý nhãn chart có n thực, ESS và phương pháp CI phù hợp.

### Bài F — Phát hiện lỗi trong một dashboard

Một dashboard thử nghiệm **độc lập** có các mô tả:

> “Nhóm A có 20% conversion trên 10 user; nhóm B có 25% trên 10.000 user. Hai thanh cột cao gần như nhau nên hai nhóm tương đương. Error bars = ±1 SD nhưng chú giải ghi 95% CI. Trục B−A chỉ từ 0 đến +10 pp. Hình không ghi phương pháp CI, cửa sổ hay unit randomization. Dashboard có 30 phân khúc và chỉ hiện 3 phân khúc có lift cao nhất. Khi p của một phân khúc <0,05, nhóm quyết định dừng ngay.”

Hãy chỉ ra **ít nhất tám vấn đề** và viết một chú thích chart có thể kiểm toán.

### Tự đối chiếu

<details>
<summary>Đáp án và gợi ý</summary>

**Bài A:** A \(80/400=20\%\); B \(105/420=25\%\). Hiệu **+5 pp**, relative lift \((25-20)/20=+25\%\). Mẫu số là **randomized users đủ điều kiện**, một user mua hai đơn vẫn có **converted=1** và đóng góp **một user**. Nếu tác động có thể vận chuyển sang 1.000 người, chênh lệch điểm tương ứng **50 conversion kỳ vọng**, không phải số thực tế đã quan sát. Cần giả định nhân quả/transport và xét CI.

**Bài B:** Wald CI có thể thiếu coverage hoặc vượt [0,1] khi n nhỏ/p gần biên. Wilson A **[16,37%;24,20%]**, Wilson B **[21,10%;29,36%]**. Newcombe B−A **[−0,73;+10,67] pp**. **Không suy CI của hiệu bằng cách nhìn overlap CI riêng.** Khoảng hiệu chứa 0 nên không loại trừ hiệu bằng 0 ở thủ tục này; nhưng nó cũng chứa nhiều hiệu dương có ý nghĩa kinh doanh, nên không thể khẳng định **tương đương**, **không có tác động** hoặc **B chắc thắng**.

**Bài C:** Khách mới: \(50/252-36/240\approx0,0484127\), tức **+4,84 pp**, Newcombe khoảng **[−1,91;+11,51] pp**. Quay lại: \(55/168-44/160\approx0,052381\), tức **+5,24 pp**, CI khoảng **[−4,69;+14,99] pp**. Nhóm quay lại có interval rộng hơn vì n mỗi arm nhỏ hơn và độ biến thiên nhị phân khác. Vẽ ba hàng trên cùng trục pp, có **0**, marker và whisker không bị cắt, cùng n từng hàng. Không thể kết luận khác biệt hiệu quả giữa phân khúc chỉ từ hai điểm ước lượng; cần inference cho **interaction/difference-in-effects**.

**Bài D:** Mean B−A \(8,6-9,8=-1,2\) phút, tức B nhanh hơn theo điểm ước lượng. \(SE=\sqrt{4^2/40+5,5^2/45}\approx1,0355\) phút. Với \(t\approx1,990\), CI gần **[−3,26;+0,86] phút**. Khoảng chứa 0. SD mô tả phân bố cá thể, **không phải CI của mean**. Không thể tái tạo histogram cá thể từ chỉ n,mean,SD.

**Bài E:** n thực **100**, tổng trọng số **140**, \(\sum w^2=260\), Kish ESS \(140^2/260\approx75,38\). ESS không phải số randomized units; không tự thay n=100 bằng ESS trong mọi công thức. Nếu sampling có PSU/strata/cluster, cần CI theo **survey design**. Nhãn ví dụ: **“100 respondents; Kish ESS≈75,4; tỷ lệ có trọng số; CI 95% theo thiết kế khảo sát [ghi phương pháp]”**.

**Bài F:** Ít nhất: (1) thiếu n đúng trong chart; (2) n_A=10 quá nhỏ nên precision rất khác B=10.000; (3) không thể kết luận tương đương từ hai cột; (4) **±SD không phải 95% CI**; (5) trục B−A thiếu phần âm có thể che CI; (6) không biết method CI; (7) không biết randomized unit; (8) không có cửa sổ/eligible definition; (9) chọn top 3/30 sau khi nhìn dữ liệu là **selection/multiple testing**; (10) optional stopping khi p<0,05 nếu không có sequential plan; (11) không có primary metric/guardrails; (12) không phân biệt pp và relative %. Một chú giải có thể kiểm toán phải ghi **metric + tử/mẫu + n mỗi arm + cửa sổ + phương pháp/level CI + effect scale + null + treatment assignment unit + exploratory/prespecified status**.

</details>

## Ghi nhớ

- **Cỡ mẫu phải nói đúng đơn vị:** user, cửa hàng, hộ, phiên hay một đối tượng được ngẫu nhiên hóa. Nhiều events trong một đơn vị không tự biến thành nhiều mẫu độc lập.
- Hiển thị **x/n cùng estimate**, không chỉ phần trăm. A **80/400=20%**, B **105/420=25%** là dữ liệu ví dụ xuyên suốt.
- **CI cho từng tỷ lệ** và **CI cho chênh lệch hai tỷ lệ** là những đại lượng khác nhau. Bài dùng **Wilson** cho arm và **Newcombe** cho **B−A**.
- Điểm ước lượng hiệu **+5 pp**, Newcombe CI 95% **[−0,73;+10,67] pp**, có chứa **0**. Điều này **không chứng minh vô tác động** cũng không **khẳng định B thắng**.
- **SD không phải SE và không phải CI**. Prediction interval, credible interval và CI cũng có ý nghĩa khác nhau.
- Biểu đồ nên ưu tiên **dot-and-whisker/effect plot/forest plot**, có **mốc null, đơn vị, n, CI method và cửa sổ**. Không cắt mất phần âm của effect CI.
- Với **weighted/survey/clustered** data, phải thể hiện **n thật, ESS/số cụm khi cần và phương pháp suy luận theo thiết kế**. Không cắm n_events vào công thức user-level một cách máy móc.
- **Error bars chỉ mô tả một phần uncertainty** theo giả định; missing, selection, tracking bias, confounding và external validity cần được đánh giá riêng.
- Một quyết định tốt cần **ước lượng + CI + mẫu số + giả định + guardrails + ngưỡng giá trị**, không chỉ phần trăm lớn nhất hoặc p-value nhỏ nhất.

Trước khi chia sẻ một chart, hãy tự hỏi: **“Nếu người xem chỉ nhìn hình mà không đọc notebook, họ có biết bao nhiêu đơn vị độc lập đã tạo ra điểm ước lượng, CI được tính thế nào và phần nào của kết luận vẫn chưa chắc chắn không?”**



