# Giới thiệu mô phỏng posterior cho bài toán không có nghiệm đơn giản

Trong **DATA_ANALYTICS**, nhà phân tích thường gặp câu hỏi: “Dữ liệu hiện có cho biết khả năng một phương án tốt hơn phương án khác là bao nhiêu, và nếu triển khai thì rủi ro không đủ lợi ích kinh doanh lớn đến mức nào?”. Với mô hình Bayes đơn giản, có thể tìm được công thức hậu nghiệm trực tiếp. Nhưng với **hồi quy logistic, mô hình phân cấp, dữ liệu thiếu, hiệu ứng ngẫu nhiên hoặc cấu trúc likelihood phức tạp**, posterior thường không thuộc một họ phân phối quen thuộc có công thức đóng dễ tính.

Khi đó, **mô phỏng posterior** giúp chuyển một biểu thức xác suất khó tích phân thành **các mẫu đại diện cho phân phối hậu nghiệm**, từ đó ước lượng trung bình, khoảng khả tín (*credible interval*), xác suất vượt ngưỡng kinh doanh và phân phối dự đoán. Tuy nhiên, **một chuỗi số được tạo ra không mặc nhiên là mẫu posterior đáng tin**: cần kiểm tra tính đúng của mô hình, thuật toán, độ hội tụ và độ nhạy với giả định.

Bài này thuộc chương **Suy luận Bayes nâng cao**, nhưng bắt đầu từ công thức căn bản và phát triển thành ví dụ Python tự chứa, phục vụ việc chuyển câu hỏi kinh doanh thành kế hoạch phân tích, khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo trong phạm vi **DATA_ANALYTICS**.

**Toàn bộ số liệu, khách hàng, chi phí và kịch bản A/B trong tài liệu đều là ví dụ giả định để học phương pháp**, không phải kết quả thực tế của bất kỳ doanh nghiệp nào. Mã dùng cho người học tự thực hành; **bước biên soạn Markdown không chạy Python hoặc Content QA chuyên môn**.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Viết công thức Bayes gồm **likelihood, prior, posterior** và hằng số chuẩn hóa.
2. Nhận ra tình huống **liên hợp (conjugate)** có posterior dạng quen thuộc và tình huống **không liên hợp** cần tính toán số.
3. Phát biểu posterior cho mô hình **hai tỷ lệ chuyển đổi với prior chuẩn trên log-odds**, giải thích vì sao không rút về một Beta posterior đơn giản.
4. Hiểu tư duy **Monte Carlo** và cơ chế của **Markov chain Monte Carlo (MCMC)**, đặc biệt Random-Walk Metropolis–Hastings.
5. Tạo mẫu posterior từ nhiều chuỗi, chuyển hệ số logistic thành tỷ lệ, chênh lệch và xác suất vượt một ngưỡng kinh tế.
6. Đọc và kiểm tra **warmup, trace, acceptance rate, autocorrelation, effective sample size (ESS), \(\hat R\) và Monte Carlo standard error (MCSE)**.
7. Thực hiện **posterior predictive check** và kiểm tra độ nhạy theo prior, phân biệt rủi ro mô hình với rủi ro do thuật toán chưa hội tụ.
8. Biết khi nào nên chuyển từ Metropolis cơ bản sang **HMC/NUTS**, importance sampling hoặc các phương pháp suy luận gần đúng khác.
9. Diễn giải **credible interval và xác suất posterior** đúng theo giả định, không đánh đồng với confidence interval hoặc tác động nhân quả chắc chắn.
10. Viết báo cáo có thể kiểm tra, trình bày **điều kiện, độ bất định, xác suất vượt ngưỡng và hạn chế suy rộng**.

## 2. Bài toán Bayes và lý do cần mô phỏng

### 2.1. Công thức tổng quát

Với tham số \(\theta\) và dữ liệu quan sát \(D\):

\[
\boxed{
p(\theta\mid D)
=\frac{p(D\mid\theta)\,p(\theta)}{p(D)}
}
\]

Trong đó:

- \(p(D\mid\theta)\) là **likelihood**: mô hình xác suất tạo ra dữ liệu khi biết tham số.
- \(p(\theta)\) là **prior**: phân phối của tham số trước khi dùng dữ liệu \(D\) đang phân tích.
- \(p(\theta\mid D)\) là **posterior**: phân phối tham số sau khi cập nhật bằng dữ liệu.
- \(p(D)=\int p(D\mid\theta)p(\theta)\,d\theta\) là **marginal likelihood/evidence**, dùng để chuẩn hóa.

Nếu \(\theta\) nhiều chiều, tích phân chạy trên tất cả các thành phần. Với cấu trúc phức tạp, việc tính trực tiếp \(p(D)\) và các tích phân kỳ vọng có thể khó hoặc không có biểu thức đơn giản.

**Một tính chất quan trọng:**

\[
p(\theta\mid D)
\propto p(D\mid\theta)p(\theta).
\]

Nếu chỉ muốn **lấy mẫu bằng MCMC phù hợp**, ta thường có thể làm việc với **log posterior chưa chuẩn hóa**:

\[
\log\tilde p(\theta\mid D)
=\log p(D\mid\theta)+\log p(\theta).
\]

Hằng số không phụ thuộc \(\theta\) sẽ triệt tiêu trong **tỷ số chấp nhận** của Metropolis–Hastings. Điều này không có nghĩa marginal likelihood luôn không cần thiết: khi tính **Bayes factor** hoặc so mô hình bằng evidence, nó lại là mục tiêu riêng phải ước lượng đúng.

### 2.2. Posterior liên hợp: làm được trực tiếp

Một trường hợp rất đơn giản:

\[
Y\mid p\sim\operatorname{Binomial}(n,p),
\qquad
p\sim\operatorname{Beta}(a,b).
\]

Khi đó:

\[
\boxed{
p\mid Y=y
\sim\operatorname{Beta}(a+y,b+n-y)
}.
\]

Nếu prior là \(\operatorname{Beta}(1,1)\), có \(y=40\) chuyển đổi trên \(n=400\) khách, hậu nghiệm là:

\[
p\mid D\sim\operatorname{Beta}(41,361).
\]

Có thể **lấy mẫu trực tiếp** từ Beta hoặc tính các đặc trưng nhờ công thức/phần mềm. Vì posterior đã thuộc họ quen thuộc, **không nhất thiết cần MCMC**.

Tuy nhiên, ví dụ Beta–Binomial không tự giải quyết được mọi bài toán. Với nhiều tỷ lệ, prior liên kết giữa các nhóm, hồi quy theo covariate hoặc hiệu ứng phân cấp, mô hình thường không còn quy tắc cập nhật đơn giản như trên.

### 2.3. Khi nào không có nghiệm đơn giản?

| Tình huống | Vì sao tích phân hoặc posterior khó? | Cách tiếp cận thường gặp |
| --- | --- | --- |
| Logistic regression với prior chuẩn trên hệ số | Binomial likelihood kết hợp normal prior không liên hợp trong hệ số logit | MCMC, HMC/NUTS, Laplace approximation |
| Mô hình phân cấp nhiều khu vực | Có hyperparameter, hiệu ứng nhóm và nhiều tích phân tương quan | HMC/NUTS, đôi khi phương pháp xấp xỉ |
| Mixture model | Có thành phần ẩn, đa mode, vấn đề hoán đổi nhãn | MCMC chuyên biệt, kiểm tra đa mode |
| Dữ liệu thiếu và sai số đo | Cần suy luận đồng thời biến thiếu, biến thật và tham số | Data augmentation, MCMC |
| Mô hình phi tuyến/chặn ngưỡng | Likelihood hoặc prior tạo hình dạng posterior phức tạp | MCMC, importance sampling, SMC |
| Chỉ có simulator nhưng không tính được likelihood | Không trực tiếp có log posterior chuẩn | Các phương pháp likelihood-free/simulation-based inference được thiết kế riêng |

**Không liên hợp không đồng nghĩa “không thể tính số”.** Với một hoặc hai tham số, tích phân số trên lưới đôi khi đã đủ. MCMC trở nên hấp dẫn khi posterior nhiều chiều hoặc các kỳ vọng cần tính khó xử lý bằng lưới thô.

## 3. Tình huống xuyên suốt: hai tỷ lệ chuyển đổi

Giả sử đội sản phẩm muốn đánh giá một thay đổi luồng xác nhận booking, với hai nhóm khách **được ngẫu nhiên hóa ở cấp khách hàng** theo thiết kế giả định.

| Nhóm | Khách đủ điều kiện | Khách có ít nhất một booking confirmed | Tỷ lệ mẫu |
| --- | ---: | ---: | ---: |
| Control (C) | **4.000** | **400** | **10,00%** |
| Treatment (T) | **4.000** | **464** | **11,60%** |

Mỗi khách được tính **một lần**; outcome là cờ 0/1 khách có ít nhất một booking confirmed trong **cùng cửa sổ quan sát**. Bảng không đếm phiên, số booking hoặc doanh thu. Giả định hai nhóm độc lập theo cấp khách được randomize, dữ liệu đủ độ chín và không có mất sự kiện.

**Câu hỏi phân tích:**

1. Tỷ lệ thực \(\,p_C\) và \(\,p_T\) có thể là bao nhiêu?
2. Chênh lệch \(\Delta=p_T-p_C\) có phân phối posterior thế nào?
3. Xác suất posterior **treatment tốt hơn control**, tức \(P(\Delta>0\mid D)\), là bao nhiêu?
4. Xác suất posterior **cải thiện ít nhất +1,00 điểm phần trăm**, tức \(P(\Delta>0{,}01\mid D)\), là bao nhiêu?
5. Với giả định kinh tế, phân phối **lợi ích ròng trên 1.000 khách** ra sao?

Tăng quan sát thô:

\[
\hat p_T-\hat p_C
=\frac{464}{4000}-\frac{400}{4000}
=0{,}116-0{,}10
=+0{,}016
=\boxed{+1{,}60\text{ điểm phần trăm}}.
\]

Đây là **ước lượng điểm từ tỷ lệ mẫu**, chưa phải trung bình posterior của \(\Delta\). Hai con số có thể gần nhau khi dữ liệu nhiều và prior yếu, nhưng **không phải cùng một định nghĩa**.

### 3.1. Chốt câu hỏi kinh tế trước khi xem posterior

Giả định riêng của bài:

- Mỗi booking confirmed **bổ sung thực sự** đem lại **200.000 VND lãi đóng góp biên**.
- Treatment làm tăng **2.000.000 VND chi phí vận hành trên 1.000 khách đủ điều kiện**.
- Chưa tính chi phí cố định, thay đổi giá trị đơn, tỷ lệ hủy, tác động dài hạn hoặc rủi ro mở rộng.

Lợi ích ròng theo **một giá trị hiệu ứng \(\Delta\)**:

\[
B(\Delta)
=1000\times200.000\times\Delta-2.000.000.
\]

Hòa vốn khi:

\[
B(\Delta)=0
\iff
\Delta=\frac{2.000.000}{1000\times200.000}
=\boxed{0{,}01}.
\]

Vì vậy ngưỡng kinh tế là **+1,00 điểm phần trăm**, **không phải 0**. Đây là thông tin nghiệp vụ giả định, cần được xác nhận độc lập trong bài toán thực tế.

## 4. Mô hình logistic–normal không liên hợp

### 4.1. Tham số và liên kết logit

Thay vì đặt Beta prior độc lập trực tiếp lên từng tỷ lệ, ta mô hình hóa bằng **intercept** \(\alpha\) và **hệ số treatment** \(\beta\):

\[
p_C=\operatorname{logistic}(\alpha)
=\frac{1}{1+e^{-\alpha}},
\]

\[
p_T=\operatorname{logistic}(\alpha+\beta).
\]

Khi đó:

\[
\beta
=\operatorname{logit}(p_T)-\operatorname{logit}(p_C)
\]

là **chênh log-odds**, **không** phải chênh tỷ lệ phần trăm. Vì hàm logistic đơn điệu, \(\beta>0\) tương đương \(p_T>p_C\), nhưng \(\beta=0{,}2\) không có nghĩa tăng 20 điểm phần trăm.

Chênh lệch cần báo vẫn là:

\[
\boxed{
\Delta(\alpha,\beta)
=\operatorname{logistic}(\alpha+\beta)
-\operatorname{logistic}(\alpha).
}
\]

### 4.2. Likelihood

Với \(Y_C=400\), \(n_C=4000\), \(Y_T=464\), \(n_T=4000\):

\[
Y_C\mid\alpha
\sim\operatorname{Binomial}(n_C,p_C),
\]

\[
Y_T\mid\alpha,\beta
\sim\operatorname{Binomial}(n_T,p_T).
\]

Theo giả định hai nhóm độc lập có điều kiện trên tham số, likelihood là tích hai xác suất nhị thức. Bỏ các hệ số tổ hợp \(\binom{n_g}{y_g}\) vốn **không phụ thuộc vào \(\alpha,\beta\)**, ta có:

\[
\begin{aligned}
\log L(\alpha,\beta)
={}&y_C\alpha-n_C\log(1+e^\alpha)\\
&+y_T(\alpha+\beta)-n_T\log(1+e^{\alpha+\beta}).
\end{aligned}
\]

Viết trên **log scale** tránh tính các tích xác suất rất nhỏ trực tiếp gây underflow. Dùng kỹ thuật ổn định số học `np.logaddexp(0, x)` để tính \(\log(1+e^x)\) thay vì `np.log(1+np.exp(x))` khi \(x\) lớn.

### 4.3. Prior của hai hệ số

Chọn các prior **giả định được xác lập trước khi nhìn dữ liệu thử nghiệm**:

\[
\alpha\sim\mathcal N\!\left(
\operatorname{logit}(0{,}10),\,1^2
\right),
\]

\[
\beta\sim\mathcal N(0,\,0{,}7^2).
\]

Giả định prior độc lập giữa \(\alpha\) và \(\beta\).

- Prior cho \(\alpha\) đặt tâm ở mức baseline 10% **chỉ là một giả định minh họa về niềm tin trước nghiên cứu**, không được tính từ đúng 400/4.000 rồi gọi là prior độc lập. Trong phân tích thật, cần giải thích nguồn tri thức trước nghiên cứu, ví dụ lịch sử đủ điều kiện và được chốt trước.
- Prior cho \(\beta\) có tâm 0, phản ánh giả định ban đầu không ưu tiên treatment tăng hay giảm, với độ phân tán theo **log-odds**. Độ rộng 0,7 không đồng nghĩa độ lệch chuẩn 70 điểm phần trăm của \(\Delta\).

Các prior chuẩn này là **proper priors**, giúp posterior hợp lệ trong mô hình được nêu. Một prior có thể hợp lý trên log-odds nhưng tạo phân phối rất khác trên **thang chênh tỷ lệ**; cần kiểm tra prior predictive hoặc mô phỏng prior để hiểu tác động.

### 4.4. Posterior chưa chuẩn hóa

Gọi \(\theta=(\alpha,\beta)\). Posterior có dạng:

\[
\begin{aligned}
\log \tilde p(\alpha,\beta\mid D)
={}&\log L(\alpha,\beta)\\
&-\frac12
\left(\frac{\alpha-\operatorname{logit}(0{,}10)}{1}\right)^2\\
&-\frac12\left(\frac{\beta}{0{,}7}\right)^2.
\end{aligned}
\]

Trong biểu thức này, các hằng số chuẩn hóa của prior và likelihood không phụ thuộc \(\theta\) đã bị lược bỏ. Chúng **không cần** cho tỷ số chấp nhận Metropolis–Hastings.

Mô hình không tạo ra một hậu nghiệm đơn giản dạng Beta cho \((\alpha,\beta)\) vì likelihood trên logit kết hợp prior chuẩn trên hệ số. Dù chỉ có **hai chiều** và có thể tính gần đúng bằng tích phân số trên lưới, đây là ví dụ hữu ích để hiểu cơ chế mô phỏng sẽ mở rộng sang mô hình nhiều tham số.

## 5. Mô phỏng posterior: tích phân trở thành bài toán lấy mẫu

Giả sử ta có các mẫu posterior đáng tin cậy:

\[
\theta^{(1)},\theta^{(2)},\ldots,\theta^{(S)}
\sim p(\theta\mid D)
\]

theo nghĩa phân phối thực nghiệm của mẫu xấp xỉ posterior. Với hàm quan tâm \(h(\theta)\):

\[
E[h(\theta)\mid D]
\approx
\frac{1}{S}\sum_{s=1}^{S}h(\theta^{(s)}).
\]

Ví dụ:

- \(h(\theta)=\Delta(\theta)\): ước lượng **trung bình posterior** của chênh lệch tỷ lệ.
- \(h(\theta)=\mathbb 1\{\Delta(\theta)>0\}\): ước lượng **xác suất posterior treatment cải thiện**.
- \(h(\theta)=\mathbb 1\{\Delta(\theta)>0{,}01\}\): ước lượng **xác suất vượt ngưỡng hòa vốn**.
- \(h(\theta)=B(\Delta(\theta))\): ước lượng **trung bình và phân phối lợi ích ròng**.

Các **phân vị** của tập \(\{\Delta^{(s)}\}\) cung cấp khoảng khả tín **equal-tailed** xấp xỉ, ví dụ phân vị 2,5% và 97,5%.

### 5.1. Monte Carlo độc lập và Markov chain không giống nhau

- Nếu posterior thuộc phân phối chuẩn có thể lấy mẫu trực tiếp, các draw có thể được tạo **gần độc lập**.
- Với MCMC, các draw liên tiếp thường **phụ thuộc theo chuỗi Markov**. Trung bình theo draw vẫn có thể hội tụ dưới các điều kiện thích hợp, nhưng lượng thông tin không tương đương số draw độc lập.
- Vì có autocorrelation, cần đánh giá **ESS**, **MCSE** và **độ hội tụ giữa nhiều chuỗi**, không chỉ đếm “đã chạy 10.000 mẫu”.

### 5.2. Random-Walk Metropolis–Hastings

Trong ví dụ, lấy mẫu trực tiếp hai hệ số không có công thức đơn giản, nên dùng **Random-Walk Metropolis** để minh họa cơ chế:

1. Khởi tạo \(\theta_{\text{current}}=(\alpha,\beta)\).
2. Đề xuất \(\theta^*=\theta_{\text{current}}+\varepsilon\), với \(\varepsilon\sim\mathcal N(0,\Sigma_q)\).
3. Tính chênh log posterior:
   \[
   a=\log\tilde p(\theta^*\mid D)
   -\log\tilde p(\theta_{\text{current}}\mid D).
   \]
4. Chấp nhận proposal nếu:
   \[
   \log U<\min(0,a),\qquad U\sim\operatorname{Uniform}(0,1).
   \]
5. Nếu chấp nhận, trạng thái mới là \(\theta^*\); nếu không, **giữ trạng thái hiện tại**.
6. Lặp lại nhiều bước; loại bỏ giai đoạn **warmup** theo kế hoạch và dùng những draw tiếp theo để tóm tắt posterior.

Với proposal **đối xứng** \(q(\theta^*\mid\theta)=q(\theta\mid\theta^*)\), hai mật độ đề xuất triệt tiêu trong tỷ số MH. Đây là lý do mã minh họa dùng công thức đơn giản phía trên. Với proposal **không đối xứng**, phải đưa thêm **tỷ số proposal** vào chấp nhận; nếu bỏ qua, chuỗi có thể hội tụ tới **sai phân phối**.

### 5.3. Vì sao làm việc trên hệ số thực không cần Jacobian?

Ở đây **biến được lấy mẫu trực tiếp là \(\alpha,\beta\in\mathbb R\)**; posterior được định nghĩa với prior chuẩn **trên chính hai hệ số này**. Chúng không bị giới hạn vào \((0,1)\), và không có đổi biến trong mật độ mà bộ lấy mẫu dùng, nên không cần thêm Jacobian cho bước Metropolis.

Sau khi lấy mẫu, ta chỉ **biến đổi từng draw** thành:

\[
p_C^{(s)}=\operatorname{logistic}(\alpha^{(s)}),\qquad
p_T^{(s)}=\operatorname{logistic}(\alpha^{(s)}+\beta^{(s)}).
\]

Đây là **chuyển draw qua một hàm xác định** để đo đại lượng quan tâm, không phải viết lại một mật độ posterior để lấy mẫu trong không gian khác. Nếu chọn lấy mẫu một density trực tiếp trên \(p\) nhưng prior vốn được định nghĩa trên \(\alpha=\operatorname{logit}(p)\), việc đổi biến cho density cần **Jacobian thích hợp**; không được bỏ qua.

## 6. Đọc kết quả: đừng chỉ lấy một con số

Khi thuật toán đã lấy mẫu đủ tốt, tóm tắt:

| Đại lượng | Cách tính từ draw | Cách diễn giải đúng |
| --- | --- | --- |
| Trung bình posterior của \(p_C\) | Trung bình các `p_c_draw` | Trung bình của phân phối posterior baseline |
| Trung bình posterior của \(p_T\) | Trung bình các `p_t_draw` | Trung bình posterior tỷ lệ treatment |
| Trung bình posterior của \(\Delta\) | Trung bình `p_t_draw - p_c_draw` | Chênh tỷ lệ kỳ vọng theo posterior |
| Khoảng khả tín 95% equal-tailed cho \(\Delta\) | Phân vị 2,5% và 97,5% của draw \(\Delta\) | Một khoảng chứa xấp xỉ 95% **khối lượng posterior** theo model/prior |
| \(P(\Delta>0\mid D)\) | Tỷ phần draw \(\Delta>0\) | Xác suất **điều kiện theo mô hình và prior** treatment có tỷ lệ cao hơn |
| \(P(\Delta>0{,}01\mid D)\) | Tỷ phần draw vượt 0,01 | Xác suất posterior vượt ngưỡng hòa vốn đã giả định |
| Trung bình posterior của lợi ích ròng | Trung bình \(B(\Delta^{(s)})\) | Giá trị ròng kỳ vọng khi giữ các giả định kinh tế cố định |
| Khoảng khả tín lợi ích ròng | Phân vị của \(B(\Delta^{(s)})\) | Chỉ phản ánh bất định tham số đã mô hình hóa và giả định kinh tế |

**Lưu ý cách nói về credible interval:** có thể nói “Trong mô hình và prior đã chỉ định, khoảng khả tín 95% chứa 95% khối lượng phân phối hậu nghiệm của \(\Delta\)”. Không trình bày nó như bảo đảm xác suất ngoài mô hình, hoặc gộp nó với **confidence interval** tần suất vốn có cách diễn giải khác.

### 6.1. Điểm ước lượng và khoảng khả tín không phải lời hứa

Dữ liệu có chênh quan sát **+1,60 pp**. Trong mô hình logistic với prior nêu trên và số khách lớn, posterior thường tập trung gần mức đó, nhưng **kết quả cụ thể cần đọc từ draw thực tế và kiểm tra hội tụ**. Không nên tự điền một số như “chắc chắn xác suất vượt ngưỡng là 80%” chỉ bằng trực giác; thay vào đó phải dùng draw đã được kiểm chứng.

Nếu posterior cho \(P(\Delta>0\mid D)\) cao nhưng \(P(\Delta>0{,}01\mid D)\) còn chưa đủ theo chính sách, đó **không mâu thuẫn**: ngưỡng kinh tế **lớn hơn 0**.

### 6.2. Không thay posterior bằng phân phối của dữ liệu tương lai

- **Posterior parameter:** bất định về \(\alpha,\beta\), \(p_C,p_T\), \(\Delta\) sau khi quan sát dữ liệu.
- **Posterior predictive:** thêm bất định về **outcome tương lai**, ví dụ số booking confirmed trong 1.000 khách mới, bằng cách mô phỏng dữ liệu mới với tham số posterior.

Nếu mô phỏng số converted tương lai:

\[
Y_{\text{new},C}^{(s)}
\sim\operatorname{Binomial}(n_{\text{new}},p_C^{(s)}),
\]

thì khoảng của \(Y_{\text{new},C}\) chứa **dao động nhị thức của khách mới** ngoài bất định tham số. Không lấy khoảng posterior của \(p_C\) nhân cho 1.000 rồi gọi đó là **khoảng dự đoán đầy đủ** cho số chuyển đổi tương lai.

## 7. MCMC có thật sự hội tụ không?

Không có một kiểm tra đơn lẻ bảo đảm hội tụ; cần kết hợp nhiều bằng chứng.

### 7.1. Warmup và khởi tạo nhiều chuỗi

MCMC bắt đầu từ một trạng thái tùy ý, có thể xa vùng posterior có mật độ lớn. Các bước đầu được gọi là **warmup/burn-in** và thường bỏ khỏi phần dùng để tóm tắt. Trong bài, dùng **bốn chuỗi độc lập về nguồn số ngẫu nhiên**, với **điểm khởi tạo khác nhau** để xem chúng có cùng khám phá vùng posterior hay không.

Không chọn warmup **sau khi nhìn kết luận kinh doanh** nhằm ép kết quả thuận lợi. Nếu đổi warmup/proposal để sửa vấn đề hội tụ, cần ghi log rõ và chạy lại bài phân tích đầy đủ.

### 7.2. Acceptance rate

- **Tỷ lệ chấp nhận quá thấp** có thể cho thấy bước đề xuất quá lớn, chuỗi đứng lâu.
- **Tỷ lệ chấp nhận quá cao** đôi khi cho thấy bước quá nhỏ, chuỗi đi chậm do chỉ di chuyển rất ít mỗi lần.
- Không có ngưỡng “đúng tuyệt đối” cho mọi thuật toán, chiều tham số và posterior. Với random-walk Metropolis, acceptance chỉ là **một tín hiệu tuning**, không đủ chứng minh hội tụ.

**Số draw nhiều nhưng gần trùng nhau** vẫn có thể mang ít thông tin vì autocorrelation cao.

### 7.3. Trace plot

Trace là đường giá trị tham số theo số bước:

- Nhiều chuỗi nên **đi qua vùng giá trị tương tự nhau**, không kẹt lâu ở những vùng tách biệt.
- Nếu có xu hướng trôi đều, nhiều chuỗi không chồng lấp, hoặc chuỗi này khác hẳn chuỗi kia, không nên dùng draw để khẳng định xác suất posterior.
- Trace trông giống “sợi lông” không tự chứng minh mô hình đúng hoặc đã khám phá hết đa mode; vẫn cần chẩn đoán định lượng và kiểm tra cấu trúc posterior.

### 7.4. \(\hat R\), ESS và MCSE

**\(\hat R\)** so mức dao động giữa các chuỗi với dao động trong chuỗi. **Rank-normalized split \(\hat R\)** hiện đại thường được ưu tiên so với phiên bản cơ bản. Giá trị gần **1** là tín hiệu tốt; **\(\hat R>1{,}01\)** thường được coi là cảnh báo cần xem lại, nhưng không được xem một ngưỡng cố định là chứng nhận hội tụ cho mọi bài toán.

**ESS** là cỡ mẫu hiệu dụng cho đại lượng đang ước lượng khi draw có tự tương quan. Mô tả gần đúng với chuỗi dừng:

\[
ESS\approx
\frac{S}{1+2\sum_{k=1}^{\infty}\rho_k},
\]

trong đó \(\rho_k\) là autocorrelation ở độ trễ \(k\). Các trình chẩn đoán hiện đại dùng phương pháp ước lượng ESS ổn định hơn và có thể phân biệt **bulk ESS/tail ESS**.

**MCSE** cho biết **sai số số học do dùng hữu hạn số draw MCMC** để xấp xỉ một thống kê posterior, ví dụ trung bình. Về trực giác:

\[
MCSE(\text{posterior mean})
\approx\frac{s_{\text{posterior}}}{\sqrt{ESS}}.
\]

MCSE **khác** độ rộng credible interval: credible interval mô tả **bất định tham số trong mô hình**, còn MCSE mô tả **độ chính xác số của phép tích phân Monte Carlo**. Có thể có posterior rất rộng nhưng MCSE của trung bình nhỏ nếu lấy mẫu tốt.

### 7.5. Khi nào phải dừng diễn giải?

Không nên công bố xác suất posterior hoặc khuyến nghị dựa trên draw khi:

- các chuỗi chưa trộn, \(\hat R\) cao hoặc ESS quá nhỏ so với độ chính xác báo cáo;
- posterior nhiều mode nhưng chuỗi chỉ khám phá một mode;
- thuật toán có dấu hiệu lỗi số, sampling ở tham số không hợp lệ hoặc log posterior không hữu hạn;
- posterior predictive check cho thấy mô hình không mô tả được đặc trưng dữ liệu quan trọng;
- prior chi phối mạnh kết luận nhưng không được giải thích hay kiểm tra độ nhạy;
- dữ liệu không phù hợp với giả định mẫu/ngẫu nhiên hóa, outcome hoặc đối tượng đích.

Trong mô hình HMC/NUTS còn cần xem **divergences, tree depth, energy diagnostics** và các cảnh báo của công cụ, chứ không chỉ \(\hat R\)/ESS.

## 8. Thực hành Python: mô phỏng posterior bằng Metropolis

Ví dụ dùng **NumPy, pandas** và hàm `scipy.special.expit`; **ArviZ** ở bước chẩn đoán là thư viện **tùy chọn**. Người học có thể chạy các ô theo thứ tự trong notebook có các gói tương ứng.

Mã chủ động viết log posterior chưa chuẩn hóa và một bộ lấy mẫu **Random-Walk Metropolis** đơn giản để minh họa thuật toán. **Không coi đây là sampler sản xuất tối ưu**; trong dự án nhiều tham số, nên dùng phần mềm Bayesian chuyên dụng như PyMC/Stan với NUTS và kiểm tra kết quả đầy đủ.

### Ô 1 — Dữ liệu và định nghĩa đại lượng

~~~python
import numpy as np
import pandas as pd
from scipy.special import expit

experiment = pd.DataFrame([
    ("control", 4000, 400),
    ("treatment", 4000, 464),
], columns=["group", "n_users", "n_converted"])

assert experiment["group"].is_unique
assert set(experiment["group"]) == {"control", "treatment"}
assert experiment["n_users"].gt(0).all()
assert experiment["n_converted"].ge(0).all()
assert (
    experiment["n_converted"] <= experiment["n_users"]
).all()
assert not experiment.isna().any().any()

experiment = experiment.set_index("group")
n_c = int(experiment.loc["control", "n_users"])
n_t = int(experiment.loc["treatment", "n_users"])
y_c = int(experiment.loc["control", "n_converted"])
y_t = int(experiment.loc["treatment", "n_converted"])

observed_delta = y_t / n_t - y_c / n_c

assert (n_c, n_t, y_c, y_t) == (4000, 4000, 400, 464)
assert np.isclose(observed_delta, 0.016)

print(experiment)
print(f"Observed difference: {100 * observed_delta:+.2f} pp")
~~~

Với **dữ liệu chi tiết** thay vì bảng tổng hợp, phải kiểm tra một khách chỉ được randomize một nhánh, không nhân bản sau JOIN, và cả hai nhóm dùng cùng cửa sổ xác nhận. Một bảng tổng hợp không thể tự chứng minh những điều đó.

### Ô 2 — Prior và log posterior ổn định số học

~~~python
mu_alpha = float(np.log(0.10 / 0.90))
sd_alpha = 1.0
sd_beta_base = 0.7

def make_log_posterior(sd_beta):
    """
    Trả về log posterior CHƯA chuẩn hóa của (alpha, beta).

    alpha ~ Normal(logit(0.10), 1^2)
    beta  ~ Normal(0, sd_beta^2)
    p_control   = logistic(alpha)
    p_treatment = logistic(alpha + beta)

    Bỏ các hằng số không phụ thuộc theta.
    """
    if not (np.isfinite(sd_beta) and sd_beta > 0):
        raise ValueError("sd_beta phải dương và hữu hạn")

    def log_posterior(theta):
        theta = np.asarray(theta, dtype=float)
        if theta.shape != (2,) or not np.isfinite(theta).all():
            return -np.inf

        alpha, beta = theta
        eta_t = alpha + beta

        # log Binomial likelihood, bỏ log binomial coefficient.
        log_likelihood = (
            y_c * alpha
            - n_c * np.logaddexp(0.0, alpha)
            + y_t * eta_t
            - n_t * np.logaddexp(0.0, eta_t)
        )

        # log Normal priors, bỏ các hằng số.
        log_prior = (
            -0.5 * ((alpha - mu_alpha) / sd_alpha)**2
            -0.5 * (beta / sd_beta)**2
        )

        return float(log_likelihood + log_prior)

    return log_posterior

logpost = make_log_posterior(sd_beta_base)

assert np.isfinite(logpost([mu_alpha, 0.0]))
assert np.isfinite(logpost([-2.2, 0.15]))
assert logpost([np.nan, 0.0]) == -np.inf
assert np.isclose(expit(0.0), 0.5)
~~~

**Tại sao không nhân trực tiếp các xác suất?** Với 4.000 khách/nhánh, tích hàng nghìn xác suất có thể rất gần 0 khiến số thực máy tính bị **underflow**. Công thức log dùng `np.logaddexp` ổn định hơn.

**Tại sao không có phần `log(sd_beta)` trong log prior?** Trong một lần chạy với `sd_beta` **cố định**, đó là hằng số theo \(\theta\), nên bỏ đi không thay đổi posterior chuẩn hóa hay tỷ số MH. Nếu mục tiêu chuyển sang so **marginal likelihood của các prior khác nhau**, không được bỏ hằng số này một cách tùy tiện.

### Ô 3 — Bộ lấy mẫu Random-Walk Metropolis

~~~python
def run_random_walk_metropolis(
    log_density,
    initial,
    rng,
    warmup=3000,
    draws=6000,
    proposal_sd=(0.045, 0.075),
):
    """Một chuỗi Metropolis; proposal Normal đối xứng."""
    current = np.asarray(initial, dtype=float).copy()
    proposal_sd = np.asarray(proposal_sd, dtype=float)

    if current.shape != (2,) or proposal_sd.shape != (2,):
        raise ValueError("Bài minh họa yêu cầu đúng hai tham số")
    if not np.isfinite(current).all():
        raise ValueError("Điểm bắt đầu không hữu hạn")
    if not (
        (proposal_sd > 0).all()
        and np.isfinite(proposal_sd).all()
    ):
        raise ValueError("proposal_sd phải dương, hữu hạn")
    if warmup < 0 or draws <= 0:
        raise ValueError("warmup >= 0 và draws > 0")

    current_lp = float(log_density(current))
    if not np.isfinite(current_lp):
        raise ValueError("Điểm bắt đầu có log posterior không hợp lệ")

    kept = np.empty((draws, 2), dtype=float)
    accepted = 0
    steps = warmup + draws

    for step in range(steps):
        proposed = current + rng.normal(
            loc=0.0, scale=proposal_sd, size=2
        )
        proposed_lp = float(log_density(proposed))

        # Nếu logpost proposal = -inf -> từ chối.
        log_accept_ratio = proposed_lp - current_lp

        if np.log(rng.uniform()) < min(0.0, log_accept_ratio):
            current = proposed
            current_lp = proposed_lp
            accepted += 1

        if step >= warmup:
            kept[step - warmup] = current

    return kept, accepted / steps
~~~

**Lưu ý kỹ thuật:**

- Khi proposal bị từ chối, thuật toán **giữ lại trạng thái cũ**. Không xóa các lần từ chối khỏi chuỗi, vì làm thế có thể phá phân phối đúng.
- Proposal cố định và đối xứng nên tỷ số chấp nhận không cần mật độ `q`. Nếu muốn proposal adaptive, việc thích nghi phải được triển khai đúng điều kiện của thuật toán hoặc dừng sau warmup rồi giữ cố định; không tùy tiện điều chỉnh trong giai đoạn lấy mẫu chính.
- Không lưu toàn bộ `warmup` làm draw chính để tính posterior vì trạng thái ban đầu có thể chưa đại diện phân phối mục tiêu.

### Ô 4 — Chạy bốn chuỗi với seed và khởi tạo khác nhau

~~~python
chain_starts = [
    [-2.50, -0.20],
    [-2.30,  0.00],
    [-2.10,  0.25],
    [-1.90,  0.55],
]

def sample_four_chains(
    log_density,
    seed=2026,
    warmup=3000,
    draws=6000,
):
    child_seeds = np.random.SeedSequence(seed).spawn(
        len(chain_starts)
    )
    result = [
        run_random_walk_metropolis(
            log_density=log_density,
            initial=start,
            rng=np.random.default_rng(child_seed),
            warmup=warmup,
            draws=draws,
        )
        for start, child_seed in zip(chain_starts, child_seeds)
    ]
    samples = np.stack([part[0] for part in result], axis=0)
    rates = np.array([part[1] for part in result])
    return samples, rates

chains, acceptance_rates = sample_four_chains(
    logpost, seed=2026, warmup=3000, draws=6000
)

assert chains.shape == (4, 6000, 2)
assert np.isfinite(chains).all()
assert acceptance_rates.shape == (4,)
assert ((acceptance_rates > 0) &
        (acceptance_rates < 1)).all()

print("Shape (chains, draws, parameters):", chains.shape)
print("Acceptance rates:", np.round(acceptance_rates, 3))
~~~

**Seed giúp tái lập phần ngẫu nhiên**, không chứng minh kết quả MCMC đúng. Các chuỗi sử dụng những nguồn số ngẫu nhiên tách biệt nhờ `SeedSequence.spawn`; cần kiểm tra trace/ESS/\(\hat R\) vì bắt đầu khác nhau không bảo đảm các chuỗi đã trộn.

Trong dữ liệu thật, không dựa vào `assert acceptance 0–1` để chứng nhận hội tụ. Đó chỉ là một phép kiểm tra lỗi hiển nhiên.

### Ô 5 — Biến đổi draw sang tỷ lệ và chênh lệch

~~~python
alpha_draw = chains[:, :, 0]
beta_draw = chains[:, :, 1]

p_control_draw = expit(alpha_draw)
p_treatment_draw = expit(alpha_draw + beta_draw)
delta_draw = p_treatment_draw - p_control_draw

assert p_control_draw.shape == (4, 6000)
assert p_treatment_draw.shape == (4, 6000)
assert delta_draw.shape == (4, 6000)
assert ((p_control_draw > 0) & (p_control_draw < 1)).all()
assert ((p_treatment_draw > 0) &
        (p_treatment_draw < 1)).all()
assert ((delta_draw > -1) & (delta_draw < 1)).all()

def posterior_summary(draws, label):
    flat = np.asarray(draws, dtype=float).ravel()
    return {
        "quantity": label,
        "mean": float(flat.mean()),
        "median": float(np.median(flat)),
        "q025": float(np.quantile(flat, 0.025)),
        "q975": float(np.quantile(flat, 0.975)),
    }

posterior_table = pd.DataFrame([
    posterior_summary(p_control_draw, "p_control"),
    posterior_summary(p_treatment_draw, "p_treatment"),
    posterior_summary(delta_draw, "delta"),
])

print(posterior_table.round(5).to_string(index=False))
print(
    "Posterior mean delta in pp:",
    round(100 * float(delta_draw.mean()), 3),
)
~~~

**Lưu ý khi tóm tắt:** mã đang gộp bốn chuỗi để tính các số, **chỉ nên diễn giải khi diagnostics đạt yêu cầu**. Số draw tổng cộng là \(4\times6000=24.000\), nhưng **ESS có thể thấp hơn đáng kể** do autocorrelation.

Nếu muốn tính \(\operatorname{logit}\) hoặc odds ratio, có thể biến đổi draw `np.exp(beta_draw)`; đó là **odds ratio**, không phải relative lift của **tỷ lệ**. Relative lift nếu cần phải tính theo `delta_draw/p_control_draw` trên từng draw, không lấy odds ratio làm tăng tương đối về risk.

### Ô 6 — Xác suất hậu nghiệm vượt ngưỡng và lợi ích ròng

~~~python
margin_vnd = 200_000
cost_per_1000_vnd = 2_000_000
users_per_unit = 1000

break_even_delta = (
    cost_per_1000_vnd / (users_per_unit * margin_vnd)
)

net_draw_vnd = (
    users_per_unit * margin_vnd * delta_draw
    - cost_per_1000_vnd
)

posterior_prob_positive = float(
    (delta_draw > 0).mean()
)
posterior_prob_above_break_even = float(
    (delta_draw > break_even_delta).mean()
)
posterior_mean_net = float(net_draw_vnd.mean())
net_credible_interval = np.quantile(
    net_draw_vnd, [0.025, 0.975]
)

assert np.isclose(break_even_delta, 0.01)
assert 0 <= posterior_prob_positive <= 1
assert 0 <= posterior_prob_above_break_even <= 1
assert (
    posterior_prob_above_break_even
    <= posterior_prob_positive
)
assert np.isclose(
    (net_draw_vnd > 0).mean(),
    posterior_prob_above_break_even,
)

print(f"P(delta > 0 | data): {posterior_prob_positive:.3f}")
print(
    "P(delta > 1.00 pp | data):",
    round(posterior_prob_above_break_even, 3),
)
print(f"Posterior mean net: {posterior_mean_net:,.0f} VND")
print(
    "95% equal-tailed credible interval for net (VND):",
    np.round(net_credible_interval),
)
~~~

**Cách diễn giải:** `P(delta > 1.00 pp | data)` là xác suất hậu nghiệm **trong mô hình được chỉ định**, không phải xác suất khách hàng tương lai cụ thể sẽ chuyển đổi, cũng không phải xác suất một quyết định chắc chắn đúng trong thế giới thực.

Khoảng khả tín cho `net_draw_vnd` chỉ biến đổi bất định về \(\Delta\) **khi giữ m và cost cố định**. Nếu các đại lượng kinh tế ấy không chắc chắn, nên xây prior/mô hình cho chúng hoặc thêm phân tích kịch bản.

### Ô 7 — Chẩn đoán bằng ArviZ nếu môi trường có cài

~~~python
# ArviZ là thư viện TÙY CHỌN, không cần cho bộ sampler cơ bản.
try:
    import arviz as az
except ImportError:
    print(
        "Chưa có ArviZ: bỏ qua ô này hoặc cài trong môi trường học "
        "theo quy trình được cho phép."
    )
else:
    idata = az.from_dict(
        posterior={
            "alpha": alpha_draw,
            "beta": beta_draw,
            "delta": delta_draw,
        }
    )

    diagnostics = az.summary(
        idata,
        var_names=["alpha", "beta", "delta"],
        kind="all",
        hdi_prob=0.95,
        round_to=3,
    )

    print(diagnostics)
    print("R-hat:", az.rhat(idata))
    print("Bulk ESS:", az.ess(idata, method="bulk"))
    print("Tail ESS:", az.ess(idata, method="tail"))

    # Trong notebook có môi trường đồ họa:
    # az.plot_trace(idata, var_names=["alpha", "beta", "delta"])
~~~

**Không có một số ESS/\(\hat R\) chính xác nào được khẳng định sẵn trong bài.** Người học cần chạy, xem kết quả và ghi lại phiên bản công cụ. Nếu \(\hat R\) chưa gần 1, ESS thấp hoặc các trace chưa trộn, phải điều tra/tuning/lấy thêm mẫu phù hợp trước khi dùng xác suất posterior.

**Vì sao dùng ArviZ?** Các chẩn đoán hiện đại như rank-normalized split \(\hat R\), bulk/tail ESS và MCSE có nhiều chi tiết khó tự cài đúng trong vài dòng. **Không nên thay thế** chúng bằng tự tính \(\hat R\) cổ điển rồi kết luận mô hình đã hội tụ.

### Ô 8 — Posterior predictive check

~~~python
# Lấy một tập draw posterior sau warmup.
rng_ppc = np.random.default_rng(42026)

p_c_flat = p_control_draw.ravel()
p_t_flat = p_treatment_draw.ravel()

# Với mỗi posterior draw, mô phỏng một lần quan sát dữ liệu mới.
replicated_control = rng_ppc.binomial(
    n=n_c, p=p_c_flat
)
replicated_treatment = rng_ppc.binomial(
    n=n_t, p=p_t_flat
)

ppc = pd.DataFrame({
    "group": ["control", "treatment"],
    "observed_success": [y_c, y_t],
    "replicated_mean": [
        replicated_control.mean(),
        replicated_treatment.mean(),
    ],
    "replicated_q025": [
        np.quantile(replicated_control, 0.025),
        np.quantile(replicated_treatment, 0.025),
    ],
    "replicated_q975": [
        np.quantile(replicated_control, 0.975),
        np.quantile(replicated_treatment, 0.975),
    ],
})

assert replicated_control.size == p_c_flat.size
assert replicated_treatment.size == p_t_flat.size
assert ((replicated_control >= 0) &
        (replicated_control <= n_c)).all()
assert ((replicated_treatment >= 0) &
        (replicated_treatment <= n_t)).all()

print(ppc.round(2).to_string(index=False))
~~~

Kiểm tra posterior predictive đặt câu hỏi: **mô hình có sinh ra dữ liệu với đặc trưng gần dữ liệu quan sát không?** Trong ví dụ chỉ có hai tổng thành công nên khả năng kiểm tra rất hạn chế; việc mô hình dự đoán tổng khá giống 400 và 464 **không bảo đảm** mô hình phù hợp theo phân khúc, thời gian hay khách hàng.

Posterior predictive dùng lại chính dữ liệu huấn luyện có thể **ít nhạy với một số lỗi mô hình**. Nếu có dữ liệu chi tiết, hãy kiểm tra thêm theo kênh, thiết bị, khu vực, thời gian, missingness và thử nghiệm dự đoán trên dữ liệu tách riêng khi phù hợp.

### Ô 9 — Kiểm tra độ nhạy prior cho hệ số treatment

~~~python
prior_sd_candidates = {
    "tighter_prior": 0.20,
    "baseline_prior": 0.70,
    "wider_prior": 1.50,
}

prior_sensitivity_rows = []

for idx, (label, sd_beta) in enumerate(
    prior_sd_candidates.items()
):
    candidate_logpost = make_log_posterior(sd_beta)
    candidate_chains, candidate_acceptance = (
        sample_four_chains(
            candidate_logpost,
            seed=3000 + idx,
            warmup=3000,
            draws=6000,
        )
    )

    candidate_delta = (
        expit(
            candidate_chains[:, :, 0]
            + candidate_chains[:, :, 1]
        )
        - expit(candidate_chains[:, :, 0])
    )

    prior_sensitivity_rows.append({
        "prior_name": label,
        "sd_beta": sd_beta,
        "delta_posterior_mean": float(
            candidate_delta.mean()
        ),
        "delta_q025": float(
            np.quantile(candidate_delta, 0.025)
        ),
        "delta_q975": float(
            np.quantile(candidate_delta, 0.975)
        ),
        "prob_above_1pp": float(
            (candidate_delta > 0.01).mean()
        ),
        "mean_acceptance_rate": float(
            candidate_acceptance.mean()
        ),
    })

prior_sensitivity = pd.DataFrame(prior_sensitivity_rows)
print(prior_sensitivity.round(4).to_string(index=False))

assert prior_sensitivity.shape[0] == 3
assert prior_sensitivity["prob_above_1pp"].between(0, 1).all()
~~~

**Cách sử dụng:** prior sd=0,20 tập trung hơn quanh “không có hiệu ứng trên log-odds”, còn sd=1,50 rộng hơn. Nếu kết luận về ngưỡng **đổi mạnh** giữa các prior có cơ sở hợp lý, phải báo rõ sự phụ thuộc prior thay vì chỉ chọn prior cho xác suất lớn nhất.

Mỗi lần chạy MCMC với prior khác cần **chẩn đoán hội tụ riêng**. Nếu một prior cho \(\hat R\) xấu, chênh lệch giữa các bảng có thể do **sampler chưa chạy tốt**, không phải chỉ do prior.

### Ô 10 — Đối soát bằng lưới hai chiều

Vì mô hình chỉ có hai tham số, một **lưới đủ rộng và đủ mịn** cung cấp một cách kiểm tra độc lập với Metropolis. Cách này **không có công thức đóng**, vẫn là xấp xỉ tích phân số; nó không mở rộng thuận lợi sang hàng chục hay hàng trăm chiều.

~~~python
# Lưới theo (alpha, beta); phải kiểm tra miền có chứa vùng
# hậu nghiệm mật độ đáng kể trước khi tin kết quả.
alpha_grid = np.linspace(-2.65, -1.75, 241)
beta_grid = np.linspace(-0.30, 0.65, 241)

A, B = np.meshgrid(
    alpha_grid, beta_grid, indexing="ij"
)

log_grid = (
    y_c * A - n_c * np.logaddexp(0.0, A)
    + y_t * (A + B)
    - n_t * np.logaddexp(0.0, A + B)
    - 0.5 * ((A - mu_alpha) / sd_alpha)**2
    - 0.5 * (B / sd_beta_base)**2
)

# Trừ max log density để tránh underflow trước khi chuẩn hóa.
unnormalized_weights = np.exp(log_grid - np.max(log_grid))
grid_weights = unnormalized_weights / unnormalized_weights.sum()

grid_delta = expit(A + B) - expit(A)

grid_mean_delta = float(
    np.sum(grid_weights * grid_delta)
)
grid_prob_break_even = float(
    np.sum(grid_weights * (grid_delta > 0.01))
)

assert grid_weights.shape == A.shape
assert np.isclose(grid_weights.sum(), 1.0)
assert 0 <= grid_prob_break_even <= 1

print("Grid mean delta:", round(grid_mean_delta, 5))
print(
    "Grid P(delta>1pp):",
    round(grid_prob_break_even, 4),
)
print(
    "MCMC mean delta:",
    round(float(delta_draw.mean()), 5),
)
print(
    "MCMC P(delta>1pp):",
    round(posterior_prob_above_break_even, 4),
)
~~~

**Điều kiện:** cả hai trục dùng **bước đều**, nên chuẩn hóa trực tiếp các giá trị density trên lưới cho tỷ số tích phân là một xấp xỉ Riemann hợp lý. Nếu bước lưới **không đều**, phải nhân trọng số diện tích thích hợp. Nếu miền lưới cắt mất đuôi posterior, kết quả có thể lệch; cần mở rộng miền và tăng độ mịn để kiểm tra sự ổn định.

Nếu lưới đủ rộng/mịn và MCMC hội tụ, **ước lượng lưới và ước lượng MCMC nên gần nhau trong mức sai số số học chấp nhận được**. Nếu khác xa, kiểm tra mô hình, log posterior, biên lưới, autocorrelation, seed hoặc lỗi code; không mặc định phương pháp nào đúng.

### Ô 11 — Bảng bàn giao cho quyết định

~~~python
handoff = pd.DataFrame([
    {
        "metric": "delta_conversion_rate",
        "estimand": "p_treatment_minus_p_control",
        "model": "logistic_binomial_normal_priors",
        "n_control": n_c,
        "n_treatment": n_t,
        "n_chains": chains.shape[0],
        "draws_per_chain": chains.shape[1],
        "posterior_mean_pp": 100 * float(delta_draw.mean()),
        "credible_lower_pp": 100 * float(
            np.quantile(delta_draw, 0.025)
        ),
        "credible_upper_pp": 100 * float(
            np.quantile(delta_draw, 0.975)
        ),
        "break_even_pp": 100 * break_even_delta,
        "posterior_probability_break_even": (
            posterior_prob_above_break_even
        ),
        "expected_net_per_1000_vnd": posterior_mean_net,
    }
])

assert handoff.shape == (1, 13)
assert handoff.loc[0, "n_control"] == 4000
assert handoff.loc[0, "n_treatment"] == 4000
assert handoff.loc[0, "break_even_pp"] == 1.0
assert 0 <= handoff.loc[
    0, "posterior_probability_break_even"
] <= 1

print(handoff.round(4).to_string(index=False))
~~~

Bảng số liệu này chưa phải một báo cáo đủ để duyệt sản phẩm. Khi dùng trong công việc, hãy đính kèm **nguồn và phiên bản dữ liệu, định nghĩa outcome, cửa sổ xác nhận, thiết kế randomization, prior rationale, seed, phiên bản sampler, \(\hat R\)/ESS/MCSE, posterior predictive, prior sensitivity, các guardrail và giả định kinh tế**.

## 9. Kiểm tra tính hợp lý của model trước khi tin xác suất

### 9.1. Prior predictive check

Trước khi dùng dữ liệu thực, có thể mô phỏng:

\[
\alpha^{(s)}\sim p(\alpha),\qquad
\beta^{(s)}\sim p(\beta)
\]

rồi:

\[
p_C^{(s)}=\operatorname{logistic}(\alpha^{(s)}),\quad
p_T^{(s)}=\operatorname{logistic}(\alpha^{(s)}+\beta^{(s)}),
\]

sau đó tạo số converted giả định. Mục tiêu là hỏi: **prior có cho phép những tỷ lệ và hiệu ứng quá phi thực tế với sản phẩm không?**

Một prior rộng trên log-odds có thể tạo nhiều giá trị risk rất gần 0 hoặc 1, dù người viết nghĩ “Normal có độ lệch chuẩn 1 nghe không quá rộng”. Cần xem **thang tỷ lệ** chứ không chỉ tham số \(\beta\).

### Ô 12 — Mô phỏng prior predictive độc lập với dữ liệu thí nghiệm

~~~python
rng_prior = np.random.default_rng(9026)
n_prior_draws = 10_000

prior_alpha_draw = rng_prior.normal(
    loc=mu_alpha, scale=sd_alpha, size=n_prior_draws
)
prior_beta_draw = rng_prior.normal(
    loc=0.0, scale=sd_beta_base, size=n_prior_draws
)

prior_pc = expit(prior_alpha_draw)
prior_pt = expit(prior_alpha_draw + prior_beta_draw)
prior_delta = prior_pt - prior_pc

prior_control_success = rng_prior.binomial(
    n=n_c, p=prior_pc
)
prior_treatment_success = rng_prior.binomial(
    n=n_t, p=prior_pt
)

assert prior_delta.shape == (n_prior_draws,)
assert ((prior_pc > 0) & (prior_pc < 1)).all()
assert ((prior_pt > 0) & (prior_pt < 1)).all()

print(
    "Prior delta quantiles:",
    np.quantile(prior_delta, [0.025, 0.50, 0.975]),
)
print(
    "Prior P(delta > 1pp):",
    float((prior_delta > 0.01).mean()),
)
print(
    "Prior predictive success quantiles (control):",
    np.quantile(prior_control_success, [0.05, 0.95]),
)
~~~

Đây là kiểm tra **prior trước dữ liệu**, không phải bước tối ưu prior để tạo một posterior mong muốn. Nếu prior predictive vô lý so với tri thức nghiệp vụ trước thí nghiệm, cần chỉnh prior có lý do và **ghi log rõ**.

### 9.2. Khi mô hình hai tỷ lệ là quá đơn giản

Mô hình này giả định mỗi nhóm có **một tỷ lệ** áp dụng cho mọi khách:

- Không xét khách mới/cũ, địa bàn, thiết bị hoặc tài sản.
- Không xét phân phối conversion theo thời gian, ngày trong tuần và độ trễ xác nhận.
- Không xét clustering của khách qua gia đình/tài khoản/đơn vị kinh doanh.
- Không xét dữ liệu bị thiếu hoặc đo nhầm.
- Không xét mất cân bằng nhóm và tác động không đồng nhất.

Nếu các yếu tố đó quan trọng, có thể mở rộng thành **Bayesian logistic regression với covariate, random effect hoặc partial pooling**. Khi đó posterior thường nhiều chiều và MCMC với HMC/NUTS phù hợp hơn random walk đơn giản.

**Tuy nhiên:** thêm tham số không tự sửa sai lệch đo lường hoặc khả năng áp dụng cho đối tượng tương lai. Mô hình cần trả lời đúng **estimand** và có bằng chứng kiểm tra dự đoán.

## 10. Khi nào dùng MCMC, importance sampling, HMC/NUTS hoặc phương pháp khác?

| Phương pháp | Nguyên lý | Phù hợp | Cảnh báo |
| --- | --- | --- | --- |
| **Lấy mẫu trực tiếp posterior liên hợp** | Biết phân phối posterior và dùng bộ sinh mẫu của họ ấy | Beta–Binomial, Normal–Normal, một số mô hình liên hợp | Chỉ đúng với prior/likelihood đáp ứng liên hợp |
| **Tích phân/lưới** | Đánh giá density tại nhiều điểm rồi chuẩn hóa số | Posterior một hoặc hai chiều | Số ô tăng theo cấp số nhân của số chiều |
| **Importance sampling** | Lấy từ proposal `q`, gán trọng số tỉ lệ target/q | Proposal gần posterior, chiều thấp/trung bình tùy bài | ESS trọng số rất thấp khi proposal không bao phủ đuôi/mode |
| **Random-Walk Metropolis** | Đề xuất bước ngẫu nhiên, accept/reject theo tỷ số posterior | Học cơ chế MCMC, mô hình ít chiều | Có thể trộn rất chậm khi tham số tương quan hoặc nhiều chiều |
| **Gibbs sampling** | Lần lượt lấy mẫu từ full conditional | Full conditional dễ lấy mẫu | Không phải mô hình nào cũng có full conditional đơn giản; có thể trộn chậm |
| **Hamiltonian Monte Carlo (HMC)** | Dùng gradient để đề xuất đường đi qua posterior | Posterior liên tục nhiều chiều, đủ trơn | Cần gradient, tuning, chẩn đoán divergence |
| **No-U-Turn Sampler (NUTS)** | HMC với cơ chế tự điều chỉnh độ dài quỹ đạo | Thường là lựa chọn mạnh cho mô hình liên tục trong PyMC/Stan | Vẫn có thể thất bại với geometry xấu, identifiability kém |
| **Sequential Monte Carlo (SMC)** | Quần thể hạt, tăng dần độ khó/tempering và tái lấy mẫu | Một số posterior nhiều mode, inference tuần tự/model comparison phù hợp | Chi phí lớn và cần chẩn đoán độ suy giảm trọng số |
| **Variational inference (VI)** | Tối ưu một họ phân phối xấp xỉ posterior | Bài lớn, cần tốc độ, suy luận gần đúng | Có thể đánh giá thiếu đuôi và độ bất định; không phải MCMC |

**Posterior không có dạng đóng không có nghĩa MCMC là lựa chọn duy nhất.** Chọn phương pháp theo số chiều, cấu trúc mô hình, yêu cầu độ chính xác, tốc độ, khả năng chẩn đoán và rủi ro quyết định.

### 10.1. Tại sao importance sampling có thể thất bại?

Nếu lấy \(\theta^{(s)}\sim q(\theta)\), tính trọng số:

\[
\tilde w_s
=\frac{\tilde p(\theta^{(s)}\mid D)}
{q(\theta^{(s)})},
\]

rồi chuẩn hóa \(w_s=\tilde w_s/\sum_j\tilde w_j\). Khi đó:

\[
E[h(\theta)\mid D]
\approx\sum_s w_s h(\theta^{(s)}).
\]

Hằng số chuẩn hóa posterior có thể triệt tiêu trong tỷ số trọng số. Nhưng nếu proposal `q` **không phủ hết vùng posterior có xác suất đáng kể**, hoặc chỉ một vài mẫu có trọng số rất lớn, kết quả bất ổn.

Một chỉ báo là:

\[
ESS_{\mathrm{IS}}=\frac{1}{\sum_s w_s^2}
\]

với trọng số chuẩn hóa. **ESS của importance sampling khác ESS của MCMC** về cấu trúc phụ thuộc và cách chẩn đoán; không dùng hai con số thay nhau mà không giải thích.

## 11. Ứng dụng vào quyết định kinh doanh có ràng buộc

### 11.1. Hai ngưỡng xác suất khác nhau

Một nhóm có thể hỏi:

- “Treatment có xác suất **tăng conversion** cao hơn 95% không?” → \(P(\Delta>0\mid D)\).
- “Treatment có xác suất **vượt hòa vốn** cao hơn 95% không?” → \(P(\Delta>0{,}01\mid D)\).

Hai tiêu chí **không tương đương**. Có bằng chứng khá mạnh cho \(\Delta>0\) vẫn có thể chưa đủ chắc rằng \(\Delta>1\) pp.

**Ngưỡng xác suất ra quyết định** như 80%, 90% hay 95% phải được gắn với **chi phí của việc quyết định sai** và chính sách đã được duyệt; không có một xác suất posterior tự động biến thành “nên triển khai”.

### 11.2. Một quy tắc minh họa

Giả sử nhóm sản phẩm quy định trước:

1. Dữ liệu thí nghiệm và MCMC phải đạt yêu cầu kiểm tra.
2. Posterior predictive không phát hiện thiếu phù hợp nghiêm trọng trong chỉ số quan trọng.
3. \(P(B(\Delta)>0\mid D)\ge0{,}90\).
4. Các guardrail về lỗi, độ trễ và trải nghiệm khách không vượt ngưỡng rủi ro.
5. Chi phí/lãi biên phải được xác minh và đánh giá độ nhạy.

Nếu các điều kiện **không đạt**, một kết luận hợp lý là **chưa đủ cơ sở theo chính sách đã đặt**, không phải “treatment chắc chắn không hiệu quả”. Có thể cân nhắc thêm dữ liệu, cải tiến thiết kế hoặc rollout có giám sát nếu lợi ích thông tin đáng chi phí.

### 11.3. Kỳ vọng lợi ích không đủ để quyết định trong mọi tình huống

Hai phương án có cùng **lợi ích ròng kỳ vọng dương** vẫn có thể khác nhau về đuôi tổn thất. Nếu một phương án có rủi ro gây lỗi nghiêm trọng, người phụ trách có thể cần **giới hạn tổn thất, guardrail hoặc expected loss** chứ không chỉ max expected net.

Posterior chỉ xử lý bất định được **đưa vào mô hình**. Mọi rủi ro như sự cố hệ thống, thay đổi hành vi dài hạn hoặc khả năng mở rộng ngoài mẫu phải được đánh giá riêng. Không đánh đồng “xác suất posterior vượt hòa vốn là x%” với “xác suất sản phẩm chắc chắn thành công khi triển khai rộng”.

## 12. Những lỗi thường gặp

| Sai lầm | Hệ quả | Cách tránh |
| --- | --- | --- |
| Dùng likelihood × prior ở số thực thô với mẫu rất lớn | Underflow, posterior bị 0 | Làm việc trên **log scale** |
| Quên prior nhưng gọi là posterior | Mô hình thực chất khác mô hình đã tuyên bố | Viết rõ log prior và prior predictive |
| Dùng 400/4.000 hiện tại làm prior “từ lịch sử” | Dùng dữ liệu hai lần và phóng đại độ chắc chắn | Chốt prior từ nguồn độc lập trước dữ liệu đang phân tích |
| Xem \(\beta\) là tăng **điểm phần trăm** | Nhầm log-odds với risk difference | Biến đổi từng draw qua logistic rồi trừ |
| Quên Jacobian khi đổi biến **trong density** | Lấy mẫu sai posterior | Phân biệt sampling trên \(\alpha,\beta\) và đổi mật độ sang \(p\) |
| Dùng proposal không đối xứng mà bỏ tỷ số `q` | Vi phạm điều kiện MH | Dùng đầy đủ acceptance ratio |
| Xóa trạng thái khi proposal bị từ chối | Sai chuỗi Markov | Lặp lại trạng thái hiện tại |
| Đếm 24.000 MCMC draw như 24.000 draw độc lập | Quá tự tin vào MCSE | Kiểm tra ESS và autocorrelation |
| Dùng một chuỗi, chỉ nhìn histogram | Có thể bỏ lỡ mode khác | Nhiều chuỗi, trace, rank-\(\hat R\), ESS |
| Tỷ lệ accept đẹp là “đã hội tụ” | Có thể chuỗi đi trong một mode nhỏ | Kết hợp nhiều chẩn đoán |
| Lấy posterior mean mà không kiểm tra prior | Kết quả có thể bị prior chi phối | Prior predictive và prior sensitivity |
| Gọi 95% credible interval là 95% confidence interval | Nhầm cách diễn giải hai hệ thống | Nêu posterior/prior/model và loại khoảng |
| Dùng credible interval của tỷ lệ làm khoảng cho số converted tương lai | Thiếu nhiễu nhị thức dự báo | Posterior predictive sampling |
| Lấy \(\Delta>0\) là đủ sinh lợi | Bỏ qua ngưỡng kinh tế dương | Tính \(P(\Delta>\Delta^*)\) |
| Biến đổi lợi ích với margin/cost cố định nhưng nói đã gồm mọi bất định | Đánh giá rủi ro thấp giả | Mô hình hóa hoặc stress test các giả định kinh tế |
| Thêm draw để “sửa” tracking sai | Sampling nhiều hơn nhưng posterior vẫn sai | Kiểm tra dữ liệu và thiết kế trước |
| Cho rằng randomization ở cấp user nhưng dùng session làm n độc lập | SE/model likelihood quá tự tin | Phân tích đúng đơn vị randomization |
| Khẳng định xác suất posterior là xác suất thành công tuyệt đối ngoài mẫu | Bỏ qua model misspecification và distribution shift | Nêu điều kiện, kiểm tra suy rộng/guardrail |

## 13. Bài tập thực hành

**Bài 1 — Liên hợp hay không?** Với \(Y\sim\operatorname{Binomial}(n,p)\), prior \(p\sim\operatorname{Beta}(a,b)\), viết posterior. Vì sao trường hợp này không bắt buộc dùng MCMC? Sau đó chỉ ra điều gì thay đổi khi prior được định nghĩa trên hệ số logit chuẩn như bài chính.

**Bài 2 — Đúng tham số.** Trong mô hình \(p_C=\operatorname{logistic}(\alpha)\), \(p_T=\operatorname{logistic}(\alpha+\beta)\), \(\beta=0{,}2\) có nghĩa treatment tăng 20 pp không? Hãy viết công thức \(\Delta(\alpha,\beta)\) và giải thích vì sao cần tính nó từ từng draw.

**Bài 3 — Log posterior.** Viết log likelihood cho \(y_C=400, n_C=4000, y_T=464, n_T=4000\). Vì sao `np.logaddexp(0, eta)` an toàn hơn `np.log(1+np.exp(eta))` khi eta lớn?

**Bài 4 — Tỷ số Metropolis.** Một proposal có log posterior chưa chuẩn hóa lớn hơn trạng thái hiện tại 2 đơn vị. Với proposal đối xứng, xác suất accept là bao nhiêu? Nếu thấp hơn 2 đơn vị thì sao? Vì sao không cần hằng số evidence?

**Bài 5 — MCMC draw.** Giả sử 4 chuỗi, mỗi chuỗi có 6.000 draw sau warmup. Tổng draw là bao nhiêu? Có thể coi tất cả là độc lập không? Nêu hai chẩn đoán cần xem trước khi dùng chúng để tính xác suất posterior.

**Bài 6 — Xác suất vượt ngưỡng.** Có 20.000 draw chênh \(\Delta\) đáng tin, trong đó 18.000 draw dương và 15.200 draw lớn hơn 0,01. Ước lượng \(P(\Delta>0\mid D)\) và \(P(\Delta>0{,}01\mid D)\). Vì sao hai xác suất khác nhau?

**Bài 7 — Lợi ích ròng.** Nếu lãi biên mỗi converted thêm là 200.000 VND và chi phí thêm 2 triệu VND trên 1.000 khách, tính ngưỡng hòa vốn. Với một draw \(\Delta=0{,}008\), lợi ích ròng là bao nhiêu? Với \(\Delta=0{,}015\) thì sao?

**Bài 8 — \(\hat R\), ESS và MCSE.** Vì sao một chuỗi dài 50.000 bước vẫn có thể cho ESS thấp? MCSE khác credible interval về ý nghĩa như thế nào? Nếu rank-normalized \(\hat R=1{,}08\), có nên chốt kết luận chưa?

**Bài 9 — Posterior predictive.** Với một draw posterior \(p_T=0{,}12\), nếu có 1.000 khách treatment mới, số converted kỳ vọng theo mô hình là bao nhiêu? Vì sao phải mô phỏng \(\operatorname{Binomial}(1000,0{,}12)\) để có **phân phối dự đoán**, thay vì chỉ nhân một tỷ lệ duy nhất?

**Bài 10 — Prior sensitivity.** Nếu đổi prior \(\beta\sim\mathcal N(0,0{,}2^2)\) sang \(\mathcal N(0,1{,}5^2)\), điều gì có thể thay đổi ở posterior và xác suất vượt 1 pp? Cần phân biệt thay đổi do prior với thay đổi do sampler bằng cách nào?

**Bài 11 — Chọn phương pháp.** Với mô hình logistic phân cấp 100 khu vực có nhiều hiệu ứng tương quan, tại sao lưới hai chiều và random-walk Metropolis đơn giản không còn là lựa chọn hiệu quả? Nêu một thuật toán/công cụ thích hợp hơn và các diagnostics cần xem.

**Bài 12 — Kết luận cho quản lý.** Soạn một đoạn báo cáo về hai tỷ lệ 10%/11,6% theo ngôn ngữ Bayesian, nêu đại lượng \(\Delta\), ý nghĩa xác suất posterior vượt +1 pp, giả định margin/cost, yêu cầu convergence và ít nhất hai hạn chế về dữ liệu/khả năng suy rộng. Không tự bịa một con số xác suất chưa tính từ draw.

### Đáp án tự đối chiếu

1. **Bài 1:** Posterior \(\operatorname{Beta}(a+y,b+n-y)\), có thể lấy mẫu trực tiếp bằng `rng.beta(a+y,b+n-y)`. Với logistic–normal, posterior trên hệ số không rút về họ Beta đơn giản; cần tích phân số/xấp xỉ hoặc MCMC.
2. **Bài 2:** **Không.** \(\beta\) là chênh **log-odds**; \(\Delta=\operatorname{logistic}(\alpha+\beta)-\operatorname{logistic}(\alpha)\) là chênh **xác suất**, phụ thuộc cả \(\alpha\) và \(\beta\).
3. **Bài 3:** \(\log L=400\alpha-4000\log(1+e^\alpha)+464(\alpha+\beta)-4000\log(1+e^{\alpha+\beta})\), bỏ hệ số tổ hợp. `np.logaddexp` tránh overflow của `np.exp(eta)` ở eta lớn.
4. **Bài 4:** Nếu chênh log posterior \(+2\), accept **1**; nếu \(-2\), accept \(\exp(-2)\approx0{,}1353\). Evidence triệt tiêu trong tỷ số cùng mô hình.
5. **Bài 5:** Tổng **24.000 draw** sau warmup; không chắc độc lập vì chuỗi Markov. Xem **trace/\(\hat R\)** và **bulk/tail ESS/MCSE**, cùng acceptance và vấn đề geometry.
6. **Bài 6:** \(18.000/20.000=0{,}90\); \(15.200/20.000=0{,}76\). Vượt ngưỡng **1 pp** là điều kiện nghiêm ngặt hơn dương.
7. **Bài 7:** \(\Delta^*=0{,}01=1\) pp. Với \(\Delta=0{,}008\), \(B=1000\times0{,}008\times200.000-2.000.000=\boxed{-400.000\text{ VND}}\). Với \(\Delta=0{,}015\), \(B=\boxed{+1.000.000\text{ VND}}\).
8. **Bài 8:** Draw có thể tự tương quan cao hoặc mắc kẹt mode, nên ESS thấp dù chuỗi dài. MCSE đo **sai số xấp xỉ Monte Carlo** của thống kê posterior; credible interval đo **bất định tham số theo model**. \(\hat R=1{,}08\) là **cảnh báo lớn**, chưa nên dùng posterior để chốt.
9. **Bài 9:** Kỳ vọng **120 converted**; phân phối số chuyển đổi tương lai còn **nhiễu nhị thức** quanh 120, và với posterior thực còn bất định của \(p_T\) qua nhiều draw.
10. **Bài 10:** Prior hẹp hơn có thể kéo \(\beta\) gần 0 hơn; prior rộng hơn cho phép hiệu ứng lớn hơn, nhưng mức thay đổi posterior tùy dữ liệu. Cần chạy lại **mỗi prior**, kiểm tra convergence/MCSE và so kết quả có kiểm soát.
11. **Bài 11:** Lưới chịu **curse of dimensionality**, random walk có thể trộn rất chậm khi hệ số tương quan. Cân nhắc **HMC/NUTS trong PyMC/Stan**, xem divergences, tree depth, trace, rank-\(\hat R\), ESS, posterior predictive và prior sensitivity.
12. **Bài 12:** Một cách viết: “Treatment quan sát 464/4.000=11,6% so với control 400/4.000=10,0%, chênh mẫu +1,6 pp. Chúng tôi mô hình hóa \(\Delta=p_T-p_C\) bằng logistic–normal Bayes và dùng MCMC để ước lượng posterior của \(\Delta\) cùng \(P(\Delta>1\text{ pp}\mid D)\). Với lãi biên 200.000 VND/converted thêm và chi phí 2 triệu/1.000 khách, vượt 1 pp là điều kiện hòa vốn giả định. Chỉ công bố xác suất sau khi \(\hat R\)/ESS/MCSE và posterior predictive đạt yêu cầu; cần xác minh tracking, randomization, chi phí và khả năng mở rộng.” Không tự ghi xác suất bằng một số chưa được đo từ draw.

## 14. Checklist trước khi sử dụng posterior để ra quyết định

- [ ] Đã xác định **estimand, đối tượng đích, grain, outcome, cửa sổ dữ liệu và nhóm so sánh**.
- [ ] Dữ liệu thí nghiệm được kiểm tra randomization, phân bổ, trùng người, conversion maturity và missingness.
- [ ] Likelihood có công thức rõ, phản ánh đúng biến đếm và mẫu số; không nhân nhầm các quan sát phụ thuộc.
- [ ] Prior được giải thích từ thông tin **trước dữ liệu đang phân tích**, không dùng data hai lần rồi coi là độc lập.
- [ ] Đã kiểm tra **prior predictive**, xem prior tạo tình huống hợp lý trên thang KPI.
- [ ] Log posterior tính ổn định số học và chính xác trên **không gian tham số đã định nghĩa**.
- [ ] Thuật toán lấy mẫu phù hợp posterior; không bỏ tỷ số proposal/Jacobian khi thực sự cần.
- [ ] Dùng nhiều chuỗi/điểm khởi tạo có chủ đích và warmup theo kế hoạch.
- [ ] Kiểm tra **trace, \(\hat R\), bulk/tail ESS, MCSE, acceptance** và cảnh báo sampler đặc thù.
- [ ] Có kiểm tra **posterior predictive** và độ nhạy prior/mô hình đối với kết luận quan trọng.
- [ ] Nếu dùng approximation/lưới, kiểm tra giới hạn miền, độ mịn, stability và phương sai Monte Carlo nếu có.
- [ ] Chênh tỷ lệ tính từ **từng draw logistic**, không dùng trực tiếp hệ số \(\beta\) như chênh pp.
- [ ] Credible interval và posterior probability diễn giải **có điều kiện theo mô hình/prior**, không gọi là bảo đảm tuyệt đối.
- [ ] Ngưỡng kinh tế, lãi biên, chi phí và rủi ro có nguồn được xác minh, kèm phân tích độ nhạy.
- [ ] Không dùng \(P(\Delta>0)\) thay cho \(P(\Delta>\Delta^*)\) khi ngưỡng \(\Delta^*>0\).
- [ ] Guardrail, khả năng suy rộng và rủi ro chưa mô hình hóa được đánh giá riêng.
- [ ] Báo cáo lưu phiên bản dữ liệu/mã, seed, cài đặt sampler và giới hạn để người khác có thể tái lập.

## Ghi nhớ

- **Posterior khó tích phân không ngăn việc tính xác suất hậu nghiệm.** Mô phỏng biến kỳ vọng và xác suất thành phép tổng hợp trên nhiều draw.
- **MCMC không cho draw độc lập mặc định**; phải xem convergence, autocorrelation, ESS, MCSE và chất lượng mô hình.
- **Log posterior chưa chuẩn hóa đủ dùng cho Metropolis với proposal phù hợp**, vì hằng số evidence triệt tiêu trong tỷ số chấp nhận.
- **Mô hình logistic–normal không liên hợp đơn giản**: lấy mẫu \(\alpha,\beta\), rồi biến đổi từng draw thành \(p_C,p_T,\Delta\) trên thang xác suất.
- **Credible interval** diễn giải theo khối lượng posterior trong model/prior; **không đồng nhất** với confidence interval.
- **Xác suất treatment tốt hơn không bằng xác suất vượt hòa vốn**. Muốn ra quyết định phải đặt ngưỡng giá trị, mô hình chi phí và mức chấp nhận rủi ro.
- **Mô phỏng nhiều hơn không chữa được prior vô lý, likelihood sai hoặc tracking bị lệch**. Kiểm tra mô hình và dữ liệu quan trọng ngang với tuning thuật toán.

Tư duy **“xác định estimand → viết likelihood và prior → tính log posterior → lấy mẫu phù hợp → kiểm tra hội tụ và dự đoán → tính xác suất trên thang KPI → so ngưỡng kinh doanh → báo giới hạn”** giúp người làm DATA_ANALYTICS dùng suy luận Bayes cho bài toán không có nghiệm đơn giản mà vẫn giữ được khả năng kiểm chứng và trách nhiệm khi ra quyết định.
