# Beta-binomial cho tỷ lệ và ví dụ cập nhật theo dữ liệu

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Xác định đúng **tham số tỷ lệ**, đơn vị quan sát và **mẫu số** của một bài toán thành công/thất bại.
2. Giải thích vai trò của **likelihood Binomial**, **prior Beta**, **posterior Beta** và lý do cặp phân phối này được gọi là **liên hợp (conjugate)**.
3. Cập nhật một prior **Beta(α, β)** với \(x\) thành công trên \(n\) thử nghiệm thành **Beta(α + x, β + n − x)**.
4. Tính **posterior mean**, phương sai, khoảng **credible interval**, xác suất vượt ngưỡng và **posterior predictive Beta-binomial** cho lượt dữ liệu mới.
5. Thực hành cập nhật theo từng đợt và so sánh hai nhóm **A/B** trên cùng định nghĩa chuyển đổi mà không nhầm chênh lệch điểm phần trăm với phần trăm tương đối.
6. Phân tích độ nhạy với prior, tác động của mẫu nhỏ, vấn đề chọn mẫu, phụ thuộc giữa quan sát và khác biệt giữa **credible interval** với **confidence interval**.
7. Dùng **Python (NumPy, pandas, SciPy)** và **R** để đối soát kết quả, tạo dự báo và diễn giải quyết định kinh doanh có căn cứ.

Trong module **DATA_ANALYTICS**, người phân tích chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu, dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, rồi đưa ra khuyến nghị có căn cứ. Trong chương **Suy luận Bayes nâng cao**, mô hình Beta-binomial là một điểm bắt đầu dễ kiểm toán cho các chỉ số dạng **tỷ lệ** như tỷ lệ chuyển đổi, tỷ lệ lỗi, tỷ lệ phản hồi hoặc tỷ lệ hoàn tất. Điểm mạnh của nó là biến quan sát mới thành một phép **cập nhật xác suất rõ ràng**; điểm giới hạn là nó vẫn cần đúng mô hình, đúng thiết kế lấy mẫu và dữ liệu đủ chất lượng.

**Ý chính:** Prior không phải lời phán đoán bất biến, likelihood không phải kết luận, và posterior không phải bảo đảm. **Posterior là phân phối về tham số chưa biết sau khi kết hợp prior với dữ liệu theo một mô hình cụ thể.**

## 1. Từ câu hỏi kinh doanh đến tham số tỷ lệ

Giả sử đội sản phẩm hỏi:

> “Trong những người dùng đủ điều kiện được phân vào giao diện A, tỷ lệ hoàn tất đặt hàng là bao nhiêu? Nếu thử giao diện B, xác suất B có tỷ lệ chuyển đổi cao hơn A là bao nhiêu?”

Trước khi tính Bayes, phải thiết lập hợp đồng đo lường:

| Thành phần | Định nghĩa cho ví dụ |
| --- | --- |
| **Đơn vị quan sát (grain)** | Một **người dùng đủ điều kiện** được phân vào đúng một biến thể trong kỳ. |
| **Mẫu số n** | Số người dùng đủ điều kiện thuộc nhóm, mỗi user_id đếm **một lần**. |
| **Thành công x** | Số người dùng có **ít nhất một** đơn hoàn tất trong cửa sổ 7 ngày kể từ lần tiếp xúc đầu tiên. |
| **Thất bại n − x** | Người dùng đủ điều kiện nhưng **không** hoàn tất đơn trong đúng cửa sổ đo. |
| **Biến kết quả** | converted ∈ {0, 1} ở grain người dùng. |
| **Tham số p** | Xác suất chuyển đổi của một người dùng đủ điều kiện trong quần thể và kỳ xác định. |
| **Hai nhóm** | A và B, có quy tắc eligibility và cửa sổ đo giống nhau. |
| **Giả định cơ bản** | Trong từng nhóm, các kết quả Bernoulli độc lập có điều kiện trên p và có cùng xác suất p. |

**Lỗi thường gặp:** một người dùng có ba phiên truy cập không phải ba người dùng độc lập. Nếu dùng số phiên làm mẫu số nhưng biến thành công là “người đã mua”, mô hình và KPI đã sai ngay từ đầu.

### 1.1. Biến nhị phân và thử nghiệm Bernoulli

Với mỗi người dùng \(i\):

\[
Y_i=\begin{cases}
1 & \text{nếu người dùng chuyển đổi trong cửa sổ},\\
0 & \text{nếu người dùng không chuyển đổi trong cửa sổ}.
\end{cases}
\]

Ta mô hình hóa:

\[
Y_i\mid p\sim\operatorname{Bernoulli}(p).
\]

Điều này hàm ý:

\[
P(Y_i=1\mid p)=p,\qquad
P(Y_i=0\mid p)=1-p.
\]

Khi có \(n\) phép thử Bernoulli **độc lập có điều kiện trên cùng p**, số thành công:

\[
X=\sum_{i=1}^{n}Y_i
\quad\Longrightarrow\quad
X\mid p\sim\operatorname{Binomial}(n,p).
\]

**“Độc lập có điều kiện”** không đồng nghĩa các khách hàng giống nhau ở mọi đặc điểm. Đó là một **giả định mô hình**; nếu xác suất chuyển đổi phụ thuộc mạnh vào khu vực, thiết bị, mùa vụ hoặc khách hàng có nhiều lần quan sát, có thể cần mô hình phân tầng, hồi quy hoặc cấu trúc phụ thuộc phức tạp hơn.

## 2. Dữ liệu ví dụ xuyên suốt

Toàn bộ số liệu dưới đây là **giả định phục vụ học tập**. A và B là hai biến thể giao diện, không ám chỉ một sản phẩm thực tế. Giả sử dữ liệu đã hoàn tất cửa sổ 7 ngày, không có người dùng trùng nhóm, và mỗi người dùng có đúng một kết quả 0/1.

| Biến thể | Người dùng đủ điều kiện n | Chuyển đổi x | Không chuyển đổi n − x | Tỷ lệ quan sát x/n |
| --- | ---: | ---: | ---: | ---: |
| **A** | **100** | **18** | **82** | **18%** |
| **B** | **100** | **24** | **76** | **24%** |
| **Tổng** | **200** | **42** | **158** | **21%** |

**Đối soát:** A có 18 + 82 = 100; B có 24 + 76 = 100; tổng 42 chuyển đổi trên 200 người dùng.

Nếu chỉ xem số liệu quan sát:

\[
\widehat{p}_A=\frac{18}{100}=0{,}18,\qquad
\widehat{p}_B=\frac{24}{100}=0{,}24.
\]

Chênh lệch tuyệt đối:

\[
\widehat{p}_B-\widehat{p}_A=0{,}24-0{,}18
=0{,}06=\boxed{6\ \text{điểm phần trăm}}.
\]

Chênh lệch tương đối so với A:

\[
\frac{0{,}24-0{,}18}{0{,}18}
=\frac13\approx33{,}33\%.
\]

**6 điểm phần trăm** và **tăng tương đối 33,33%** là hai cách diễn đạt khác nhau; không viết “tăng 6%” nếu ý muốn nói 6 điểm phần trăm. Cả hai là **ước lượng mẫu**, chưa phản ánh độ bất định của tỷ lệ quần thể.

Để làm rõ cách cập nhật, ta bắt đầu với **nhóm A**. Nhóm B sẽ được thêm khi so sánh hai posterior ở phần sau.

## 3. Likelihood Binomial: dữ liệu nói gì về p?

Nếu quan sát \(x\) thành công trong \(n\) người dùng độc lập cùng xác suất \(p\), likelihood của số thành công là:

\[
P(X=x\mid p,n)
=\binom{n}{x}p^x(1-p)^{n-x},
\quad x=0,1,\ldots,n.
\]

Với nhóm A, \(n=100\) và \(x=18\):

\[
P(X=18\mid p,100)
=\binom{100}{18}p^{18}(1-p)^{82}.
\]

Khi xem như hàm của **p** để cập nhật posterior, hệ số \(\binom{n}{x}\) không phụ thuộc p, vì vậy:

\[
L(p\mid x,n)\propto p^x(1-p)^{n-x}.
\]

Điều này trả lời: **nếu tỷ lệ thật là p, dữ liệu x/n đã thấy có khả năng xuất hiện theo mô hình đến mức nào?**

**Likelihood không phải phân phối xác suất của p.** Để có phân phối của p sau khi quan sát dữ liệu, cần một **prior** và quy tắc Bayes.

### 3.1. Điều kiện phải kiểm tra trước khi dùng Binomial

- \(n\) là số **đơn vị đủ điều kiện**, \(x\) là số đơn vị có thành công; cần **0 ≤ x ≤ n**.
- Mỗi đơn vị có đúng **một** kết quả nhị phân trong cửa sổ đã định.
- Xác suất p được xem là **ổn định trong nhóm** tại mức độ cần thiết cho mô hình.
- Các kết quả độc lập có điều kiện trên p; không coi hàng trăm sự kiện của cùng user_id là hàng trăm Bernoulli độc lập.
- Nguồn kết quả đã đủ thời gian hoàn tất; không tự tính người chưa đủ 7 ngày quan sát thành **thất bại**.

Nếu biến là **doanh thu VND**, **số lần mua** hoặc **thời gian xử lý**, likelihood Binomial không phù hợp chỉ vì các cột chứa số. Phải chọn likelihood theo **cơ chế sinh dữ liệu và estimand**.

## 4. Prior Beta: biểu diễn kiến thức trước dữ liệu mới

Chọn prior:

\[
\boxed{p\sim\operatorname{Beta}(\alpha,\beta)},
\qquad \alpha>0,\ \beta>0.
\]

Hàm mật độ Beta với \(0<p<1\):

\[
f(p\mid\alpha,\beta)
=\frac{p^{\alpha-1}(1-p)^{\beta-1}}
{B(\alpha,\beta)},
\]

trong đó:

\[
B(\alpha,\beta)
=\int_0^1 t^{\alpha-1}(1-t)^{\beta-1}\,dt
=\frac{\Gamma(\alpha)\Gamma(\beta)}
{\Gamma(\alpha+\beta)}.
\]

\(B(\alpha,\beta)\) là **hàm Beta**, làm chuẩn hóa mật độ sao cho diện tích dưới đường cong bằng 1. \(\Gamma\) là hàm Gamma, mở rộng giai thừa cho nhiều đối số dương.

**Lý do chọn Beta:** đây là một phân phối trên đoạn **0–1**, đúng miền giá trị của tham số tỷ lệ; quan trọng hơn, khi nhân với likelihood Binomial, posterior vẫn có dạng Beta.

### 4.1. Trung bình, phương sai và độ tập trung của prior

Với \(p\sim\operatorname{Beta}(\alpha,\beta)\):

\[
E[p]=\frac{\alpha}{\alpha+\beta},
\]

\[
\operatorname{Var}(p)
=\frac{\alpha\beta}
{(\alpha+\beta)^2(\alpha+\beta+1)}.
\]

Nếu \(\alpha>1,\beta>1\), mode nội tại là:

\[
\operatorname{Mode}(p)
=\frac{\alpha-1}{\alpha+\beta-2}.
\]

**Không áp công thức mode nội tại máy móc khi một shape ≤ 1.** Khi đó mật độ có thể đạt cực đại ở **biên** hoặc có hình dạng chữ U; cần xem điều kiện của tham số.

Hai ý giúp hiểu prior:

- **Prior mean** là trung tâm dự kiến trước dữ liệu mới.
- **Concentration** \(\alpha+\beta\) liên quan mức độ tập trung quanh mean. Hai prior cùng mean nhưng tổng shape khác nhau có thể cho mức tin tưởng rất khác.

### 4.2. Prior giả định cho ví dụ

Chọn:

\[
\boxed{p_A\sim\operatorname{Beta}(2,8)}.
\]

Prior mean:

\[
E[p_A]=\frac{2}{2+8}=\boxed{20\%}.
\]

Prior variance:

\[
\operatorname{Var}(p_A)
=\frac{2\times8}{10^2(10+1)}
=\frac{16}{1100}\approx0{,}01455.
\]

Prior có trung tâm 20%, nhưng khá **rộng** vì độ tập trung chỉ là 10.

Có thể dùng trực giác **“2 thành công và 8 thất bại giả định”**: prior Beta(2,8) cộng vào likelihood theo đại số giống 2 thành công và 8 thất bại. Tuy nhiên, đó là **trực giác pseudo-counts**, **không phải 10 quan sát thực đã được kiểm chứng** và không phải cách duy nhất hiểu prior. Trong tham số hóa Beta, \(\alpha+\beta\) đóng vai trò độ tập trung/effective prior sample size cho công thức **posterior mean** ở đây; các khái niệm cỡ mẫu hiệu dụng khác có thể dùng định nghĩa khác.

**Quan trọng:** Prior Beta(2,8) chỉ là một lựa chọn minh họa. Trong bài toán thật, prior nên được xây từ dữ liệu lịch sử thích hợp, hiểu biết chuyên môn, hay một prior tham chiếu có được giải thích; cần kiểm tra độ nhạy và **tránh đếm lại chính dữ liệu đang dùng làm likelihood**.

### 4.3. Một số prior thường gặp

| Prior | Mean trước dữ liệu | Ý nghĩa cần nhớ |
| --- | ---: | --- |
| Beta(1, 1) | 50% | Mật độ **đều** trên 0–1; không đồng nghĩa “không cung cấp bất kỳ thông tin nào” theo mọi phép biến đổi. |
| Beta(0,5; 0,5) | 50% | **Jeffreys prior** cho mô hình Bernoulli; có nhiều khối lượng gần 0 và 1, không đều trên thang p. |
| Beta(2, 8) | 20% | Prior ví dụ, concentration 10. |
| Beta(20, 80) | 20% | **Cùng mean 20%**, nhưng concentration 100 nên cập nhật chậm hơn nếu dữ liệu mới ít. |
| Beta(8, 2) | 80% | Prior hướng về tỷ lệ cao, không phù hợp nếu không có căn cứ nghiệp vụ. |

**Không có prior “khách quan tuyệt đối” cho mọi tình huống**. Cần báo prior đã dùng, lý do chọn và các kịch bản thay thế đáng tin.

## 5. Công thức liên hợp Beta-binomial

Quy tắc Bayes:

\[
p(p\mid x,n)
\propto
P(x\mid p,n)\,p(p).
\]

Nhân likelihood Binomial với prior Beta:

\[
\begin{aligned}
p(p\mid x,n)
&\propto
\underbrace{p^x(1-p)^{n-x}}_{\text{likelihood}}\\
&\quad\times
\underbrace{p^{\alpha-1}(1-p)^{\beta-1}}_{\text{prior}}\\
&=
p^{\alpha+x-1}
(1-p)^{\beta+(n-x)-1}.
\end{aligned}
\]

Nhận ra cùng dạng mật độ Beta:

\[
\boxed{
p\mid x,n\sim
\operatorname{Beta}(\alpha+x,\ \beta+n-x)
}.
\]

Đây chính là **tính liên hợp (conjugacy)**: với likelihood Binomial và prior Beta, **posterior vẫn là Beta**; không cần phương pháp MCMC để tính posterior một nhóm trong mô hình cơ bản này.

### 5.1. Bảng cập nhật hình dạng

| Nguồn | Phần tương ứng thành công | Phần tương ứng thất bại |
| --- | ---: | ---: |
| Prior Beta(α, β) | \(\alpha\) | \(\beta\) |
| Dữ liệu mới | \(x\) | \(n-x\) |
| **Posterior** | **\(\alpha+x\)** | **\(\beta+n-x\)** |

Lưu ý: \(\alpha\) và \(\beta\) là các **shape parameters**, không phải hai tham số mean/phương sai của một phân phối chuẩn.

### 5.2. Cập nhật cho nhóm A

Prior:

\[
p_A\sim\operatorname{Beta}(2,8).
\]

Dữ liệu: **18 chuyển đổi, 82 không chuyển đổi** trên 100 người dùng.

\[
\boxed{
p_A\mid\text{data}_A
\sim\operatorname{Beta}(2+18,\ 8+82)
=\operatorname{Beta}(20,90).
}
\]

Posterior mean:

\[
E[p_A\mid\text{data}_A]
=\frac{20}{20+90}
=\frac{20}{110}
\approx\boxed{18{,}18\%}.
\]

Posterior variance:

\[
\operatorname{Var}(p_A\mid\text{data}_A)
=\frac{20\times90}{110^2(111)}
=\frac{1800}{1.343.100}
\approx0{,}0013402.
\]

Posterior SD trên thang xác suất:

\[
SD(p_A\mid\text{data}_A)
\approx0{,}03661
=\boxed{3{,}66\ \text{điểm phần trăm}}.
\]

Đây là **độ phân tán của phân phối posterior đối với p**, không phải độ lệch chuẩn của kết quả nhị phân 0/1 ở từng người dùng.

### 5.3. Posterior mean là trung bình có trọng số

Đặt \(m=\alpha+\beta\), prior mean \(p_0=\alpha/m\), và tỷ lệ mẫu \(\widehat p=x/n\) (với \(n>0\)).

\[
\begin{aligned}
E[p\mid x,n]
&=\frac{\alpha+x}{\alpha+\beta+n}\\
&=\frac{m}{m+n}\,p_0
+\frac{n}{m+n}\,\widehat p.
\end{aligned}
\]

Với A:

\[
E[p_A\mid\text{data}]
=\frac{10}{110}\times20\%
+\frac{100}{110}\times18\%
\approx18{,}18\%.
\]

Độ tập trung prior \(m=10\) nhỏ so với \(n=100\), nên **tỷ lệ quan sát 18%** kéo posterior mean từ **20%** xuống gần 18%. Hiện tượng này thường được gọi là **shrinkage toward prior mean**.

**Không nên diễn giải thành “mô hình tự sửa dữ liệu cho đúng”.** Posterior mean thay đổi vì lựa chọn prior và likelihood đã được công bố.

## 6. Khoảng credible interval và xác suất vượt ngưỡng

Vì posterior của A là Beta(20,90), có thể tính mọi phân vị bằng hàm phân phối Beta.

### 6.1. Equal-tailed credible interval 95%

Gọi \(Q_{\mathrm{Beta}(\alpha',\beta')}(u)\) là phân vị thứ \(u\) của posterior. Khoảng credible **equal-tailed** 95%:

\[
\boxed{
\left[
Q_{\mathrm{Beta}(20,90)}(0{,}025),\
Q_{\mathrm{Beta}(20,90)}(0{,}975)
\right].
}
\]

Khoảng này chứa **95% khối lượng xác suất posterior**, có 2,5% ở mỗi đuôi:

\[
P(L\le p_A\le U\mid\text{data, model, prior})=0{,}95.
\]

Không dùng **18,18% ± 1,96 × 3,66 điểm phần trăm** làm mặc định duy nhất cho khoảng: đó chỉ là **xấp xỉ chuẩn**, trong khi phân phối Beta có thể lệch và bị chặn ở 0–1. Dùng **quantile của Beta** sẽ tính equal-tailed interval trực tiếp.

**Chưa cố định đầu mút số học trong văn bản** vì mã ở phần Python/R sẽ in các phân vị với độ chính xác xác định. Khi báo cáo nên ghi kết quả đã chạy cùng phiên bản phần mềm nếu cần tái lập tuyệt đối.

### 6.2. Diễn giải đúng credible interval

Theo cách hiểu Bayesian có điều kiện trên mô hình và prior:

> “Dựa trên prior Beta(2,8), dữ liệu 18 chuyển đổi trên 100 người dùng, và giả định Bernoulli/Binomial, xác suất posterior rằng tỷ lệ chuyển đổi \(p_A\) nằm trong khoảng credible 95% được tính là **95%**.”

Phân biệt:

- **Bayesian credible interval:** trực tiếp mô tả **khối lượng xác suất posterior của tham số p**, có điều kiện trên dữ liệu, mô hình và prior.
- **Frequentist confidence interval:** mô tả **tỷ lệ bao phủ của một quy trình lặp lại mẫu** dưới những giả định thường xuyên; một CI cụ thể không mang diễn giải hậu nghiệm 95% tương tự nếu không thêm mô hình xác suất cho tham số.

Cả hai phương pháp đều có thể hữu ích, nhưng **không được tráo cách diễn giải**.

### 6.3. Xác suất p vượt một ngưỡng nghiệp vụ

Nếu đội sản phẩm quan tâm liệu tỷ lệ chuyển đổi của A **lớn hơn 20%** hay không:

\[
\boxed{
P(p_A>0{,}20\mid\text{data}_A)
=1-F_{\mathrm{Beta}(20,90)}(0{,}20).
}
\]

Đây là **một xác suất có điều kiện trên posterior**. Không cần quy đổi nó thành p-value của kiểm định truyền thống.

Nếu hỏi **“khả năng tỷ lệ nằm từ 15% đến 25%”**, ta tính:

\[
P(0{,}15<p_A<0{,}25\mid\text{data})
=F_{\mathrm{Beta}(20,90)}(0{,}25)
-F_{\mathrm{Beta}(20,90)}(0{,}15).
\]

Ngưỡng cần phản ánh **mục tiêu hoặc quyết định được xác định rõ**, không chọn lại hậu nghiệm chỉ để có một xác suất trông hấp dẫn.

### 6.4. Equal-tailed khác HPD/HDI

**Highest posterior density interval (HPD/HDI)** tìm vùng có khối lượng posterior mong muốn mà ưu tiên các giá trị có mật độ cao. Với posterior một đỉnh và đủ điều kiện, khoảng HPD thường **ngắn nhất** trong các khoảng liên tục chứa cùng khối lượng. Khác với equal-tailed, hai đuôi có thể **không cùng 2,5%**.

Đối với Beta(20,90), posterior có một đỉnh và hơi lệch; hai loại khoảng có thể gần nhưng không nhất thiết trùng. Với posterior đa đỉnh trong các mô hình khác, vùng HPD có thể **không liên tục**; không nên mặc định chỉ có một đoạn.

Trong bài, ta dùng **equal-tailed 95%** làm lựa chọn minh bạch và dễ tái lập.

## 7. Cập nhật tuần tự theo từng đợt dữ liệu

Một lợi thế của prior Beta liên hợp: dữ liệu có thể được cập nhật **theo lô liên tiếp** mà không cần lưu mọi kết quả cá thể nếu mô hình và định nghĩa giữ nguyên.

Giả sử 100 người dùng A được ghi theo hai lô **không trùng người**:

| Lô | n | Chuyển đổi x | Không chuyển đổi | Sau lô đó |
| --- | ---: | ---: | ---: | --- |
| Prior ban đầu | — | — | — | Beta(2,8) |
| **Lô 1** | 40 | 8 | 32 | Beta(10,40) |
| **Lô 2** | 60 | 10 | 50 | Beta(20,90) |
| **Tổng dữ liệu** | **100** | **18** | **82** | **Beta(20,90)** |

Sau lô 1:

\[
\operatorname{Beta}(2,8)
\longrightarrow\operatorname{Beta}(10,40),
\]

với posterior mean \(10/50=20\%\).

Sau lô 2:

\[
\operatorname{Beta}(10,40)
\longrightarrow\operatorname{Beta}(20,90),
\]

với posterior mean \(20/110\approx18{,}18\%\).

Nếu cập nhật **một lần** bằng 18/100, kết quả **giống hệt** trong mô hình này:

\[
\operatorname{Beta}(2+18,8+82)
=\operatorname{Beta}(20,90).
\]

**Vì sao?** Các số thành công/thất bại là **sufficient statistics** cho p trong mô hình Binomial cùng p, likelihood của hai lô nhân với nhau. Thứ tự xử lý các lô **không đổi posterior** khi các lô **không chồng lắp, cùng mô hình và cùng định nghĩa**.

### 7.1. Các điều kiện khi cập nhật liên tục

- Không được **đếm lại** người dùng đã có trong lô trước.
- Cửa sổ kết quả phải **đã hoàn tất**; 0 tạm thời của người chưa đủ 7 ngày không được coi thất bại cuối cùng.
- Không thay đổi định nghĩa “chuyển đổi”, eligibility hoặc cách tracking giữa lô mà không kiểm tra.
- Nếu tỷ lệ thực sự **thay đổi theo thời gian**, giả định cùng p không còn phù hợp: posterior tích lũy là phép trung bình hóa lịch sử chứ không tự theo sát trạng thái mới.
- Quy tắc ra quyết định khi **nhìn dữ liệu nhiều lần** nên được lập kế hoạch rõ cùng chi phí/hành động; cập nhật posterior hợp lệ về mặt đại số không có nghĩa mọi quy tắc dừng và mọi tuyên bố sản phẩm đều không có rủi ro.

## 8. Posterior predictive Beta-binomial: dự báo dữ liệu mới

Posterior Beta cho biết ta chưa chắc p chính xác là bao nhiêu. Nếu muốn dự báo số chuyển đổi \(K\) trong **m người dùng đủ điều kiện mới**, phải **tích phân qua bất định của p**, không chỉ thay p bằng posterior mean và coi nó đã biết chắc.

Giả sử \(K\mid p,m\sim\operatorname{Binomial}(m,p)\), còn \(p\mid\text{data}\sim\operatorname{Beta}(\alpha',\beta')\).

Khi đó:

\[
\begin{aligned}
P(K=k\mid m,\text{data})
&=\int_0^1
P(K=k\mid p,m)\,
p(p\mid\text{data})\,dp\\
&=\boxed{
\binom{m}{k}
\frac{B(\alpha'+k,\beta'+m-k)}
{B(\alpha',\beta')}
}.
\end{aligned}
\]

Phân phối này gọi là **Beta-binomial**, với \(k=0,\ldots,m\).

### 8.1. Dự báo cho 10 người dùng mới thuộc A

Từ posterior A: \(\alpha'=20,\beta'=90\). Giả sử 10 người mới có cùng cơ chế tỷ lệ ổn định:

\[
K\mid\text{data}_A
\sim\operatorname{BetaBinomial}(m=10,\alpha'=20,\beta'=90).
\]

Giá trị kỳ vọng:

\[
E[K\mid\text{data}_A]
=m\frac{\alpha'}{\alpha'+\beta'}
=10\times\frac{20}{110}
\approx\boxed{1{,}818\ \text{chuyển đổi}}.
\]

**Kỳ vọng 1,818 không có nghĩa có “1,818 người” thực tế.** Số chuyển đổi quan sát mới luôn là số nguyên 0–10.

Xác suất **không có chuyển đổi nào**:

\[
P(K=0\mid\text{data}_A)
=\frac{B(20,100)}{B(20,90)}.
\]

Xác suất có **ít nhất 3 chuyển đổi**:

\[
P(K\ge3\mid\text{data}_A)
=1-\sum_{k=0}^{2}P(K=k\mid\text{data}_A).
\]

Các con số xác suất cụ thể được tính bằng mã ở phần thực hành, tránh tính thủ công tích các hệ số Beta rất lớn.

### 8.2. Phương sai dự báo lớn hơn khi còn bất định về p

Với \(m\) thử nghiệm mới:

\[
\boxed{
\operatorname{Var}(K\mid\text{data})
=
\frac{m\alpha'\beta'(\alpha'+\beta'+m)}
{(\alpha'+\beta')^2(\alpha'+\beta'+1)}.
}
\]

Với \(m=10,\alpha'=20,\beta'=90\):

\[
\operatorname{Var}(K\mid\text{data})
=
\frac{10\times20\times90\times120}
{110^2\times111}
\approx\boxed{1{,}608}.
\]

Nếu **coi p cố định bằng posterior mean** \(20/110\) rồi dùng một Binomial thông thường, phương sai chỉ là:

\[
10\times\frac{20}{110}\times\frac{90}{110}
\approx1{,}488.
\]

Beta-binomial có phương sai lớn hơn vì kết hợp:

1. **Biến động của kết quả Bernoulli** khi đã biết p.
2. **Bất định về chính p** trong posterior.

Đừng xem việc tăng phương sai là “mô hình kém chính xác” mặc định: đó là biểu diễn **nguồn bất định thêm** khi chưa biết tham số. Nếu khách mới không giống quần thể cũ, còn cần mô hình hóa **dịch chuyển phân phối** ngoài công thức này.

### 8.3. Beta-binomial còn mô tả overdispersion như thế nào?

Trong một cách diễn giải **đa cụm**, mỗi cụm (ví dụ một ngày hoặc một chiến dịch) có tỷ lệ riêng \(p_g\sim\operatorname{Beta}(\alpha,\beta)\); bên trong cụm, các kết quả Bernoulli độc lập **có điều kiện trên \(p_g\)**. Số thành công trong cụm có phân phối **Beta-binomial**, tạo **overdispersion** so với Binomial có p cố định.

Đây là **mô hình hóa biến thiên giữa cụm**, khác với chỉ có một p bất biến của toàn bộ hệ thống. Không tùy tiện áp cả hai cách diễn giải mà không nói **p là tham số chung hay thay đổi theo nhóm**.

## 9. So sánh hai biến thể A/B bằng posterior

Giả sử hai nhóm được phân bổ độc lập, cùng điều kiện eligibility, đo chuyển đổi trong cửa sổ 7 ngày như nhau. Để minh họa, đặt **hai prior Beta(2,8) độc lập**, với hyperparameters được xem là đã biết và cố định:

\[
p_A\sim\operatorname{Beta}(2,8),
\qquad
p_B\sim\operatorname{Beta}(2,8).
\]

Nhóm B quan sát \(x_B=24\) trên \(n_B=100\), tức 76 thất bại. Posterior:

\[
\boxed{
p_B\mid\text{data}_B
\sim\operatorname{Beta}(2+24,\ 8+76)
=\operatorname{Beta}(26,84).
}
\]

Hai posterior:

| Biến thể | Dữ liệu | Posterior | Mean posterior |
| --- | --- | --- | ---: |
| **A** | 18/100 | **Beta(20,90)** | \(20/110\approx18{,}18\%\) |
| **B** | 24/100 | **Beta(26,84)** | \(26/110\approx23{,}64\%\) |

Chênh lệch **trung bình posterior**:

\[
\begin{aligned}
E[p_B-p_A\mid\text{data}]
&=E[p_B\mid\text{data}]
-E[p_A\mid\text{data}]\\
&=\frac{26-20}{110}\\
&=\frac{6}{110}
\approx\boxed{5{,}45\ \text{điểm phần trăm}}.
\end{aligned}
\]

Chênh lệch quan sát trực tiếp là **6 điểm phần trăm**; posterior mean của chênh lệch **5,45 điểm phần trăm** vì cả hai nhóm được điều chỉnh bởi prior chung với concentration 10.

### 9.1. Xác suất B thực sự có p lớn hơn A

Một câu hỏi Bayes trực tiếp là:

\[
\boxed{
P(p_B>p_A\mid\text{data}_A,\text{data}_B).
}
\]

Phân phối của hiệu \(\Delta=p_B-p_A\) **không còn là Beta**. Với hai posterior độc lập có điều kiện trên dữ liệu và hyperparameters, có thể **lấy mẫu Monte Carlo từ mỗi posterior**, tính hiệu ở từng lượt và đếm tỷ lệ \(\Delta>0\).

Quy trình:

1. Rút \(p_A^{(s)}\sim\operatorname{Beta}(20,90)\).
2. Rút độc lập \(p_B^{(s)}\sim\operatorname{Beta}(26,84)\).
3. Tính \(\Delta^{(s)}=p_B^{(s)}-p_A^{(s)}\).
4. Tính tỷ lệ \(\Delta^{(s)}>0\), và phân vị của dãy \(\Delta^{(s)}\).

Kết quả là **xấp xỉ Monte Carlo** cho xác suất posterior và credible interval của chênh lệch. Khi báo cáo, giữ đủ chữ số và kiểm tra độ ổn định theo số lượt mô phỏng.

### 9.2. Ngưỡng cải thiện đủ ý nghĩa

Nếu doanh nghiệp chỉ coi thay đổi có giá trị khi **B cao hơn A ít nhất 2 điểm phần trăm**:

\[
P(p_B-p_A>0{,}02\mid\text{data}).
\]

Đây là một câu hỏi **khác** \(P(p_B>p_A\mid\text{data})\). Một biến thể có khả năng cao chỉ **nhỉnh hơn rất ít** chưa chắc thỏa mức cải thiện đủ để trả chi phí triển khai.

Có thể so thêm:

\[
P(p_B-p_A<-0{,}02\mid\text{data}),
\]

để đo xác suất B **kém A ít nhất 2 điểm phần trăm** theo mô hình.

### 9.3. Đừng kết luận A/B có quan hệ nhân quả chỉ từ posterior

Hai nhóm A và B trong bảng trên chỉ là số đếm. Để diễn giải chênh lệch là **tác động nhân quả của giao diện**, cần có **thiết kế phân bổ ngẫu nhiên hợp lệ** hoặc chiến lược suy luận nhân quả thích hợp.

Nếu nhóm B được giao nhiều khách hàng mới hơn, hoặc cửa sổ đo chưa hoàn tất, posterior chính xác theo số liệu đã nhập vẫn có thể mô tả **sự khác biệt do thành phần mẫu**, không phải do giao diện.

## 10. Thực hành Python: từ dữ liệu người dùng đến posterior

Các khối sau chạy tuần tự trong Python. Cần **NumPy, pandas và SciPy**; không tải tệp ngoài. Mỗi người dùng giả định chỉ xuất hiện một dòng, và dữ liệu được tạo đúng theo bảng số đếm ở mục 2.

### 10.1. Tạo dữ liệu, kiểm tra grain và KPI

~~~python
import numpy as np
import pandas as pd
from scipy.stats import beta, betabinom

# Một dòng trên một user_id đủ điều kiện, đúng cửa sổ 7 ngày.
group_a = pd.DataFrame({
    "user_id": [f"A{i:03d}" for i in range(1, 101)],
    "variant": "A",
    "converted": [1] * 18 + [0] * 82,
})
group_b = pd.DataFrame({
    "user_id": [f"B{i:03d}" for i in range(1, 101)],
    "variant": "B",
    "converted": [1] * 24 + [0] * 76,
})
df = pd.concat([group_a, group_b], ignore_index=True)

assert len(df) == 200
assert df.columns.is_unique
assert df["user_id"].notna().all()
assert df["user_id"].is_unique
assert df[["variant", "converted"]].notna().all().all()
assert set(df["variant"]) == {"A", "B"}
assert df["converted"].isin([0, 1]).all()

counts = (
    df.groupby("variant", as_index=False)
      .agg(
          n=("user_id", "nunique"),
          successes=("converted", "sum")
      )
)
counts["failures"] = counts["n"] - counts["successes"]
counts["observed_rate"] = counts["successes"] / counts["n"]

by_arm = counts.set_index("variant")
assert by_arm.loc["A", "n"] == 100
assert by_arm.loc["A", "successes"] == 18
assert by_arm.loc["A", "failures"] == 82
assert by_arm.loc["B", "n"] == 100
assert by_arm.loc["B", "successes"] == 24
assert by_arm.loc["B", "failures"] == 76
assert counts["successes"].sum() == 42
assert counts["failures"].sum() == 158

print(counts)
~~~

Việc tạo 200 dòng chỉ nhằm minh họa **hợp đồng grain**. Nếu một user_id có nhiều đơn, trạng thái converted vẫn là **1 nếu có ít nhất một đơn hợp lệ trong 7 ngày**, không phải số đơn. Đừng dùng **drop_duplicates** tùy ý để che lỗi tracking; phải xác định bản ghi nào là bản ghi chính thức của người dùng và cửa sổ đo nào đã hoàn tất.

### 10.2. Hàm cập nhật prior Beta

~~~python
def beta_update(alpha, beta_shape, successes, trials):
    """Trả về hai shape posterior sau Binomial observations."""
    if alpha <= 0 or beta_shape <= 0:
        raise ValueError("Beta shape parameters phải dương")
    if (
        not isinstance(successes, (int, np.integer))
        or not isinstance(trials, (int, np.integer))
    ):
        raise TypeError("successes và trials phải là số nguyên")
    if trials < 0 or not (0 <= successes <= trials):
        raise ValueError("Cần 0 <= successes <= trials")
    return alpha + successes, beta_shape + trials - successes

PRIOR_ALPHA = 2
PRIOR_BETA = 8

post_a = beta_update(PRIOR_ALPHA, PRIOR_BETA, 18, 100)
post_b = beta_update(PRIOR_ALPHA, PRIOR_BETA, 24, 100)
assert post_a == (20, 90)
assert post_b == (26, 84)

mean_a = post_a[0] / sum(post_a)
mean_b = post_b[0] / sum(post_b)

assert np.isclose(mean_a, 20 / 110)
assert np.isclose(mean_b, 26 / 110)
assert np.isclose(mean_b - mean_a, 6 / 110)

print("A posterior:", post_a, f"mean={mean_a:.2%}")
print("B posterior:", post_b, f"mean={mean_b:.2%}")
~~~

**Lưu ý:** Hàm kiểm tra shape và số đếm nhưng chưa xác minh dữ liệu tracking có đủ 7 ngày hay không. Những kiểm tra nghiệp vụ đó phải được thực hiện **trước khi** tạo số đếm.

### 10.3. Credible interval và xác suất vượt ngưỡng

~~~python
cred_a = beta.ppf([0.025, 0.975], a=post_a[0], b=post_a[1])
cred_b = beta.ppf([0.025, 0.975], a=post_b[0], b=post_b[1])

prob_a_gt_20 = beta.sf(0.20, a=post_a[0], b=post_a[1])
prob_a_between_15_25 = (
    beta.cdf(0.25, a=post_a[0], b=post_a[1])
    - beta.cdf(0.15, a=post_a[0], b=post_a[1])
)

print("A credible interval 95%:", cred_a)
print("B credible interval 95%:", cred_b)
print("P(p_A > 20% | data):", prob_a_gt_20)
print("P(15% < p_A < 25% | data):", prob_a_between_15_25)

assert 0 < cred_a[0] < mean_a < cred_a[1] < 1
assert 0 < cred_b[0] < mean_b < cred_b[1] < 1
assert 0 <= prob_a_gt_20 <= 1
assert 0 <= prob_a_between_15_25 <= 1
~~~

**Không thay phân vị của posterior Beta bằng phân vị của các giá trị converted 0/1.** Đó là hai phân phối khác nhau: posterior về **p** so với phân phối **kết quả cá thể**.

### 10.4. Kiểm tra posterior variance

~~~python
def beta_variance(alpha, beta_shape):
    total = alpha + beta_shape
    return alpha * beta_shape / (total**2 * (total + 1))

var_a = beta_variance(*post_a)
sd_a = np.sqrt(var_a)
assert np.isclose(var_a, 1800 / (110**2 * 111))
assert np.isclose(var_a, beta.var(a=20, b=90))

print(f"SD posterior p_A: {100 * sd_a:.2f} điểm phần trăm")
# Xấp xỉ 3.66 điểm phần trăm.
~~~

### 10.5. Dự báo Beta-binomial cho m người dùng mới

~~~python
M = 10
future_a = betabinom(n=M, a=post_a[0], b=post_a[1])
probabilities = future_a.pmf(np.arange(M + 1))

prob_zero = future_a.pmf(0)
prob_at_least_3 = future_a.sf(2)
expected_conversions = future_a.mean()
predictive_variance = future_a.var()

assert np.isclose(probabilities.sum(), 1)
assert np.isclose(expected_conversions, M * mean_a)
assert np.isclose(
    predictive_variance,
    M * 20 * 90 * (110 + M) / (110**2 * 111)
)

print(f"Expected conversions / {M} users: {expected_conversions:.4f}")
print("P(0 conversions):", prob_zero)
print("P(at least 3 conversions):", prob_at_least_3)
print("Predictive variance:", predictive_variance)
~~~

Đây là **posterior predictive của số chuyển đổi trong 10 người mới**, không phải CI của tỷ lệ p. Một credible interval cho p và một prediction interval cho K có thể có mục tiêu và chiều rộng rất khác nhau.

### 10.6. Xác suất B tốt hơn A bằng Monte Carlo

~~~python
SEED = 2026
DRAWS = 200_000
rng = np.random.default_rng(SEED)

draw_a = rng.beta(post_a[0], post_a[1], size=DRAWS)
draw_b = rng.beta(post_b[0], post_b[1], size=DRAWS)
draw_diff = draw_b - draw_a

prob_b_better = np.mean(draw_diff > 0)
prob_b_plus_2pp = np.mean(draw_diff > 0.02)
prob_b_worse_2pp = np.mean(draw_diff < -0.02)
diff_credible_95 = np.quantile(draw_diff, [0.025, 0.975])

print(f"P(B > A | data) = {prob_b_better:.2%}")
print(f"P(B - A > 2 pp | data) = {prob_b_plus_2pp:.2%}")
print(f"P(B - A < -2 pp | data) = {prob_b_worse_2pp:.2%}")
print("95% credible interval of B - A:", diff_credible_95)
print("Mean difference:", np.mean(draw_diff))

assert np.isclose(np.mean(draw_a), mean_a, atol=0.002)
assert np.isclose(np.mean(draw_b), mean_b, atol=0.002)
assert np.isclose(
    np.mean(draw_diff), mean_b - mean_a, atol=0.003
)
assert 0 <= prob_b_better <= 1
assert 0 <= prob_b_plus_2pp <= prob_b_better
assert 0 <= prob_b_worse_2pp <= 1
~~~

Số lượt mô phỏng **200.000** là lựa chọn minh họa để giảm sai số Monte Carlo; nó **không làm tăng số người dùng gốc từ 200 lên 200.000**. Kết quả xác suất có thể khác chút nếu đổi seed hoặc thuật toán sinh số ngẫu nhiên. Nên ghi mức chính xác phù hợp và kiểm tra ổn định theo DRAWS khi quyết định nhạy với ngưỡng.

### 10.7. Cập nhật tuần tự cho nhóm A

~~~python
after_first_batch = beta_update(2, 8, successes=8, trials=40)
after_second_batch = beta_update(
    *after_first_batch, successes=10, trials=60
)
all_at_once = beta_update(2, 8, successes=18, trials=100)

assert after_first_batch == (10, 40)
assert after_second_batch == (20, 90)
assert after_second_batch == all_at_once

print("After batch 1:", after_first_batch)
print("After batch 2:", after_second_batch)
~~~

Tính chất tuần tự này chỉ đúng khi **các quan sát không bị đếm lặp** và cùng likelihood tham số p. Nếu hai lô phản ánh hai giai đoạn có tỷ lệ thật đổi mạnh, một posterior chung sẽ không diễn tả tốt sự thay đổi theo thời gian.

## 11. Thực hành R: cùng dữ liệu, cùng posterior

**Base R** đã có đủ các hàm mật độ, phân phối, phân vị và sinh ngẫu nhiên từ Beta: **dbeta, pbeta, qbeta, rbeta**. Không bắt buộc cài thêm gói để tính mô hình liên hợp cơ bản.

### 11.1. Cập nhật hai nhóm và xác suất biên

~~~r
update_beta <- function(alpha, beta_shape, successes, trials) {
  stopifnot(
    length(alpha) == 1L,
    length(beta_shape) == 1L,
    length(successes) == 1L,
    length(trials) == 1L,
    all(is.finite(c(alpha, beta_shape, successes, trials))),
    alpha > 0, beta_shape > 0,
    trials >= 0, successes >= 0, successes <= trials,
    trials == floor(trials),
    successes == floor(successes)
  )
  c(alpha = alpha + successes,
    beta = beta_shape + trials - successes)
}

post_a <- update_beta(2, 8, 18, 100)
post_b <- update_beta(2, 8, 24, 100)

stopifnot(
  identical(unname(post_a), c(20, 90)),
  identical(unname(post_b), c(26, 84))
)

mean_a <- post_a[["alpha"]] / sum(post_a)
mean_b <- post_b[["alpha"]] / sum(post_b)

ci_a <- qbeta(
  c(0.025, 0.975),
  shape1 = post_a[["alpha"]],
  shape2 = post_a[["beta"]]
)
ci_b <- qbeta(
  c(0.025, 0.975),
  shape1 = post_b[["alpha"]],
  shape2 = post_b[["beta"]]
)

print(c(mean_A = mean_a, mean_B = mean_b))
print(ci_a)
print(ci_b)

prob_a_gt_20 <- pbeta(
  0.20, shape1 = post_a[["alpha"]],
  shape2 = post_a[["beta"]],
  lower.tail = FALSE
)
print(prob_a_gt_20)
~~~

R và Python cùng định nghĩa prior/posterior nên **posterior mean và các phân vị Beta** phải nhất quán đến sai số số học nhỏ. Nếu khác biệt lớn, kiểm tra có bị đổi **thứ tự success/failure**, nhầm tham số Beta với mean/SD hoặc nhầm phần trăm với tỷ lệ 0–1 không.

### 11.2. Posterior predictive Beta-binomial trong R

Base R không cần một hàm chuyên dụng để tính Beta-binomial PMF. Có thể dùng tổ hợp và hàm **lbeta**:

\[
\log P(K=k)
=\log\binom{m}{k}
+\log B(\alpha'+k,\beta'+m-k)
-\log B(\alpha',\beta').
\]

Viết trên thang log giúp tránh tràn số ở mẫu lớn.

~~~r
beta_binomial_pmf <- function(k, m, a, b) {
  exp(
    lchoose(m, k) +
    lbeta(a + k, b + m - k) -
    lbeta(a, b)
  )
}

m <- 10L
k <- 0:m
pmf <- beta_binomial_pmf(
  k, m, a = post_a[["alpha"]], b = post_a[["beta"]]
)

stopifnot(isTRUE(all.equal(sum(pmf), 1)))

prob_zero <- pmf[1]
prob_at_least_3 <- sum(pmf[k >= 3])
expected_conversions <- sum(k * pmf)

stopifnot(isTRUE(all.equal(
  expected_conversions, m * post_a[["alpha"]] / sum(post_a)
)))

print(c(
  P_zero = prob_zero,
  P_at_least_three = prob_at_least_3,
  expected_conversions = expected_conversions
))
~~~

### 11.3. Monte Carlo cho hiệu B − A

~~~r
set.seed(2026)
S <- 200000L

draw_a <- rbeta(
  S, shape1 = post_a[["alpha"]], shape2 = post_a[["beta"]]
)
draw_b <- rbeta(
  S, shape1 = post_b[["alpha"]], shape2 = post_b[["beta"]]
)
delta <- draw_b - draw_a

print(c(
  P_B_better = mean(delta > 0),
  P_gain_more_than_2pp = mean(delta > 0.02),
  P_loss_more_than_2pp = mean(delta < -0.02),
  mean_difference = mean(delta)
))
print(quantile(delta, c(0.025, 0.975)))

stopifnot(abs(mean(delta) - (6 / 110)) < 0.003)
~~~

**Lưu ý tái lập:** Cùng seed **2026** không có nghĩa NumPy và R sẽ sinh đúng cùng dãy mẫu, do thuật toán random khác nhau. So sánh **các kết quả lý thuyết** như posterior mean và phân vị chính xác, còn kết quả Monte Carlo có thể dao động nhỏ. Mức chính xác sử dụng trong quyết định phải phù hợp với quy mô mẫu và chất lượng mô hình.

## 12. Độ nhạy với prior: cùng dữ liệu, kết quả khác bao nhiêu?

Prior Beta(2,8) là một lựa chọn. Trước khi đưa posterior thành quyết định sản phẩm, cần kiểm tra liệu kết luận có thay đổi đáng kể khi dùng các prior thay thế có thể biện minh.

Giữ **đúng dữ liệu** A = 18/100, B = 24/100:

| Prior áp cho từng nhóm | Posterior A | Mean A | Posterior B | Mean B | Chênh lệch mean B − A |
| --- | --- | ---: | --- | ---: | ---: |
| **Beta(1,1)** | Beta(19,83) | **18,63%** | Beta(25,77) | **24,51%** | **5,88 điểm %** |
| **Beta(2,8)** | Beta(20,90) | **18,18%** | Beta(26,84) | **23,64%** | **5,45 điểm %** |
| **Beta(20,80)** | Beta(38,162) | **19,00%** | Beta(44,156) | **22,00%** | **3,00 điểm %** |

Số liệu được tính trực tiếp từ công thức \((\alpha+x)/(\alpha+\beta+n)\).

### 12.1. Bài học từ bảng độ nhạy

- **Beta(1,1)** có concentration 2, nên 100 người dùng mới chi phối posterior mean nhiều.
- **Beta(2,8)** có concentration 10 và kỳ vọng 20%, làm các tỷ lệ mẫu thu về 20% một phần.
- **Beta(20,80)** có concentration 100 — **bằng n dữ liệu mới** trong mỗi nhóm — nên posterior mean là trung bình theo trọng số 50/50 giữa prior mean 20% và tỷ lệ quan sát.

Beta(20,80) có thể **quá mạnh** nếu nguồn prior chưa được chứng minh, khiến ước lượng chênh lệch 6 điểm phần trăm trong dữ liệu giảm xuống 3 điểm phần trăm. **Không chọn prior mạnh chỉ để làm kết quả ổn định hoặc gần kỳ vọng quản lý.**

### 12.2. Code so sánh prior trong Python

~~~python
prior_scenarios = [
    ("uniform", 1, 1),
    ("example", 2, 8),
    ("concentrated", 20, 80),
]

rows = []
for name, alpha, beta_shape in prior_scenarios:
    a_post = beta_update(alpha, beta_shape, 18, 100)
    b_post = beta_update(alpha, beta_shape, 24, 100)
    a_mean = a_post[0] / sum(a_post)
    b_mean = b_post[0] / sum(b_post)

    rows.append({
        "prior": name,
        "A_alpha": a_post[0],
        "A_beta": a_post[1],
        "B_alpha": b_post[0],
        "B_beta": b_post[1],
        "mean_A": a_mean,
        "mean_B": b_mean,
        "difference_pp": 100 * (b_mean - a_mean),
    })

prior_sensitivity = pd.DataFrame(rows)
print(prior_sensitivity)

assert np.isclose(
    prior_sensitivity.loc[0, "mean_A"], 19 / 102
)
assert np.isclose(
    prior_sensitivity.loc[2, "mean_B"], 44 / 200
)
assert np.isclose(
    prior_sensitivity.loc[2, "difference_pp"], 3.0
)
~~~

**Ngoài mean**, nên so sánh cả credible interval và xác suất vượt ngưỡng theo từng prior khi quyết định nhạy với rủi ro. Một kết luận đổi mạnh giữa các prior có căn cứ là dấu hiệu **dữ liệu còn ít hoặc mô hình chưa xác định đủ**, không phải lỗi phải che giấu.

### 12.3. Prior elicitation và dữ liệu lịch sử

Một prior có căn cứ có thể được xây bằng cách:

1. Định nghĩa nhóm người dùng và KPI quá khứ có **cùng grain/cửa sổ**.
2. Ước lượng trung tâm và độ bất định mong đợi của p trước dữ liệu hiện tại.
3. Chọn \(\alpha,\beta\) sao cho prior mean và concentration thể hiện được mức tin tưởng đã thống nhất.
4. Kiểm tra prior predictive: prior có cho tỷ lệ và số chuyển đổi hợp lý so với bối cảnh không?
5. Chạy độ nhạy với prior yếu hơn/mạnh hơn hoặc trung tâm khác khi có bất đồng hợp lý.
6. Ghi nguồn, thời điểm và phiên bản prior; **không đưa cùng quan sát lịch sử vào prior rồi lại tính chúng lần thứ hai trong likelihood**.

Nếu có nhiều nhóm sản phẩm/địa lý với lượng dữ liệu không cân bằng, một mô hình **hierarchical Beta-binomial** có thể cho phép học và chia sẻ thông tin giữa nhóm một cách rõ ràng, thay vì đặt cùng prior mạnh bằng cảm tính.

## 13. Prior predictive và kiểm tra mô hình

Trước khi quan sát dữ liệu, prior Beta(2,8) cùng likelihood Binomial cho phân phối **prior predictive** của số thành công \(X\) trên n người:

\[
P(X=x\mid n)
=\binom{n}{x}
\frac{B(\alpha+x,\beta+n-x)}{B(\alpha,\beta)}.
\]

Với n = 100:

\[
X\sim\operatorname{BetaBinomial}(100,2,8),
\qquad
E[X]=100\times\frac2{10}=20.
\]

Điều này cho biết, trước dữ liệu mới, prior dự kiến **trung bình 20 người chuyển đổi trên 100**, với một **phân phối khá rộng** do uncertainty về p.

~~~python
prior_predictive = betabinom(n=100, a=2, b=8)
print("Prior predictive expected conversions:", prior_predictive.mean())
print("P(X <= 18) under prior predictive:", prior_predictive.cdf(18))
print("P(X >= 24) under prior predictive:", prior_predictive.sf(23))
assert np.isclose(prior_predictive.mean(), 20)
~~~

**Prior predictive check** hỏi: với prior và mô hình đã định, những dữ liệu nào sẽ hợp lý **trước khi** nhìn kết quả mới? Nó giúp phát hiện prior hoặc likelihood không hợp bối cảnh.

**Posterior predictive check** hỏi: sau cập nhật, mô hình có tái tạo được những đặc điểm quan trọng của dữ liệu như mức trung bình, số 0, tính biến thiên theo thời gian và theo nhóm không? Trong mô hình một tỷ lệ và một số đếm gộp, có rất ít thông tin để kiểm tra giả định; cần giữ dữ liệu theo kỳ, người dùng và nhóm liên quan nếu muốn kiểm tra mô hình sâu hơn.

Không dùng một posterior “rất hẹp” làm bằng chứng mô hình đã tốt nếu nó bỏ qua biến động theo cụm hoặc thay đổi theo thời gian.

## 14. Khi nào Beta-binomial cơ bản không đủ?

### 14.1. Người dùng có nhiều phiên, nhiều đơn

Nếu mỗi user có thể phát sinh nhiều phiên hoặc đơn, cần xác định tham số:

- **Tỷ lệ người dùng chuyển đổi:** một Bernoulli mỗi người trong cửa sổ.
- **Tỷ lệ phiên chuyển đổi:** một Bernoulli mỗi phiên, nhưng phiên cùng user có thể **phụ thuộc**.
- **Số đơn mỗi khách:** là biến đếm, không phải một Bernoulli nếu người dùng có thể có nhiều đơn.

Không sửa vấn đề bằng cách đưa **số lượt phiên** vào n nhưng **số người mua** vào x. Đó là sai **mẫu số**, mô hình không còn phản ánh KPI.

Nếu A/B randomization theo người dùng, xem lại **đơn vị độc lập** theo thiết kế trước khi phân tích mỗi hàng phiên như một thử nghiệm độc lập.

### 14.2. Các xác suất chuyển đổi không đồng nhất

Giả định “mọi người dùng trong A có cùng p” là phép đơn giản hóa. Trong dữ liệu thật, p có thể khác theo:

- Kênh đến, chiến dịch, khu vực và thiết bị.
- Khách mới so với khách cũ.
- Thời điểm, mùa vụ, tính năng được bật.
- Thời gian từ lần tiếp xúc đầu đến cuối cửa sổ.

Nếu muốn suy luận theo phân khúc hoặc điều chỉnh các biến gây nhiễu, cân nhắc **Bayesian logistic regression**, mô hình phân cấp hoặc các likelihood phù hợp. Tính cập nhật Beta(α+x,β+n−x) **không còn áp dụng trực tiếp** khi mỗi người có p_i riêng được mô hình hóa bằng hệ số hồi quy.

### 14.3. Hierarchical Beta-binomial

Một mô hình đơn giản cho nhiều nhóm \(g\) có thể là:

\[
p_g\mid\alpha,\beta\sim\operatorname{Beta}(\alpha,\beta),
\]

\[
X_g\mid p_g,n_g\sim\operatorname{Binomial}(n_g,p_g).
\]

Nếu \(\alpha,\beta\) được **ước lượng chung từ dữ liệu nhiều nhóm** trong mô hình phân cấp, các nhóm có thể được **partial pooling**: nhóm ít quan sát được kéo mạnh về phân phối chung, nhóm nhiều quan sát dựa nhiều hơn vào dữ liệu riêng.

**Không gắn nhãn “hierarchical” chỉ vì đặt cùng một cặp prior cố định cho mọi nhóm.** Mô hình phân cấp thực sự cần làm rõ cách **hyperparameters được học hoặc phân phối prior cấp trên** và cách bất định của chúng lan truyền tới các p_g.

### 14.4. Tỷ lệ thay đổi theo thời gian

Nếu p thay đổi theo tuần, một posterior Beta tích lũy toàn bộ lịch sử sẽ ước lượng một tham số giả định **cố định**. Nó có thể phản ứng chậm khi sản phẩm thay đổi mạnh hoặc chiến dịch mới xuất hiện.

Các lựa chọn:

- Phân tích **cửa sổ thời gian có định nghĩa** và báo độ bất định từng kỳ.
- Mô hình theo thời gian với **p_t thay đổi**, chẳng hạn Bayesian dynamic logistic model.
- Xây prior cho kỳ mới từ kỳ trước **theo mô hình chuyển tiếp có căn cứ**, không tự cộng tất cả dữ liệu cũ với trọng số không rõ.

Đừng xóa lịch sử hoặc dùng một “hệ số quên” tùy tiện rồi vẫn gọi kết quả là posterior Beta-binomial chuẩn mà không nêu cơ chế mô hình.

### 14.5. Dữ liệu chưa đủ cửa sổ và sai lệch xác minh

Với KPI “chuyển đổi trong 7 ngày”, người dùng vừa vào nhóm hôm qua **chưa có đủ 7 ngày** để phân loại cuối cùng. Nếu coi họ là 0, tỷ lệ quan sát bị kéo thấp và posterior bị cập nhật sai.

Các cách phù hợp tùy bối cảnh:

- Chỉ dùng **cohort đã hoàn tất cửa sổ đo** để tính tỷ lệ nhị phân.
- Nếu muốn dự đoán chuyển đổi trước khi đủ cửa sổ, cân nhắc **survival/time-to-event model** hoặc mô hình độ trễ.
- Ghi nhận **event time và ingestion time**; đối soát kết quả đến muộn.
- Kiểm tra nguồn nhãn có được xác minh đầy đủ hay chỉ quan sát ở nhóm được hỗ trợ/chăm sóc.

**Bayes không sửa được một nhãn 0 bị gán sai thành thất bại.**

### 14.6. Sampling bias và khả năng suy rộng

Một bộ người dùng chỉ phản hồi khảo sát tự nguyện hoặc chỉ dùng app không tự đại diện cho mọi khách hàng nền tảng. Beta-binomial mô tả một tỷ lệ cho **quần thể đã xác định theo likelihood và prior**, không tự loại thiên lệch chọn mẫu.

Nếu các đối tượng có xác suất được quan sát khác nhau, cần xem **thiết kế lấy mẫu, trọng số, tầng/cụm**, hoặc dùng mô hình phân cấp/thiếu dữ liệu phù hợp. Không chỉ nhân B số lần mô phỏng để “làm mẫu lớn hơn”.

## 15. Từ posterior đến quyết định kinh doanh

Một posterior không tự quyết định “triển khai B” hay “giữ A”. Cần xác định **giá trị mỗi chuyển đổi, chi phí thay đổi, rủi ro bất lợi và quy tắc ra quyết định**.

### 15.1. Ví dụ lợi ích kỳ vọng, giả định riêng

Giả sử:

- Có **1.000 người dùng đủ điều kiện mới** trong kỳ triển khai.
- Mỗi **chuyển đổi tăng thêm** tạo ra **50.000 VND lợi nhuận đóng góp**, đã trừ chi phí biến đổi trong ví dụ.
- Triển khai B gây **2.000.000 VND chi phí cố định** cho kỳ này.
- Tỷ lệ p_A/p_B được giả định **ổn định** và chuyển dịch sang người dùng tương lai.

Với posterior mean chênh lệch \(\approx 6/110=0{,}054545\):

\[
\text{Chuyển đổi tăng thêm kỳ vọng}
=1.000\times\frac6{110}
\approx54{,}55.
\]

\[
\begin{aligned}
\text{Lợi ích ròng kỳ vọng}
&=1.000\times50.000\times\frac6{110}
-2.000.000\\
&\approx\boxed{727.273\ \text{VND}}.
\end{aligned}
\]

**Đây là phép tính minh họa theo giả định**, không phải khuyến nghị triển khai một sản phẩm thật.

### 15.2. Ngưỡng hòa vốn theo chênh lệch tỷ lệ

Chênh lệch \(\Delta=p_B-p_A\) cần thỏa:

\[
1.000\times50.000\times\Delta
\ge2.000.000.
\]

Suy ra:

\[
\boxed{\Delta\ge0{,}04
=4\ \text{điểm phần trăm}}.
\]

Vậy câu hỏi rủi ro trực tiếp là:

\[
P(p_B-p_A>0{,}04\mid\text{data}).
\]

Với các mẫu Monte Carlo đã tạo:

~~~python
net_profit_draws = 1000 * 50_000 * draw_diff - 2_000_000
prob_break_even = np.mean(net_profit_draws > 0)
expected_net = np.mean(net_profit_draws)
net_credible_95 = np.quantile(net_profit_draws, [0.025, 0.975])

print("Probability net profit > 0:", prob_break_even)
print("Expected net VND:", expected_net)
print("95% credible interval net VND:", net_credible_95)

assert np.isclose(
    expected_net,
    1000 * 50_000 * (6 / 110) - 2_000_000,
    atol=150_000  # Sai số Monte Carlo minh họa.
)
~~~

**Ý nghĩa:** Posterior cung cấp xác suất các kịch bản chi phí/lợi ích. Một quyết định có thể xét **giá trị kỳ vọng**, **xác suất thua lỗ**, ngân sách chấp nhận rủi ro, độ bất định và tác động người dùng.

Không sử dụng ngưỡng xác suất “95% B tốt hơn A” như một quy tắc thần kỳ áp dụng mọi bối cảnh. Cần chốt quy tắc theo **thiết kế thử nghiệm, chi phí sai quyết định và hạn chế nghiệp vụ**.

### 15.3. Báo cáo cho người ra quyết định

Một báo cáo ngắn nhưng đủ căn cứ có thể nêu:

> “Hai nhóm A/B giả định gồm **100 người dùng đủ điều kiện mỗi nhóm**; A có **18**, B có **24** người chuyển đổi trong cửa sổ 7 ngày. Với hai prior Beta(2,8) độc lập và mô hình Binomial, posterior A là **Beta(20,90)**, B là **Beta(26,84)**. Mean posterior lần lượt **18,18%** và **23,64%**; chênh lệch mean hậu nghiệm **+5,45 điểm phần trăm** cho B. Khoảng credible và xác suất B vượt A/đạt mức cải thiện thực tiễn được tính từ posterior. Diễn giải tác động nhân quả chỉ phù hợp nếu phân bổ và đo lường được kiểm chứng.”

Khi công bố thực tế, cần bổ sung **ngày dữ liệu, chi tiết eligibility, nguồn prior, kết quả interval/probability từ mã**, tình trạng cửa sổ đo, biến động theo phân khúc và phương pháp kiểm soát lỗi đo lường.

## 16. Những lỗi thường gặp khi dùng Beta-binomial

| Lỗi | Hậu quả | Cách phòng tránh |
| --- | --- | --- |
| **Đếm phiên nhưng gọi là người dùng** | n không cùng grain với x; thông số tỷ lệ sai. | Một dòng/user đủ điều kiện hoặc đổi KPI thành tỷ lệ theo phiên và xét phụ thuộc. |
| **Lẫn số thành công với tỷ lệ thành công** | Cập nhật α bằng 0,18 thay vì 18; posterior sai. | Truyền **số nguyên x**, **số nguyên n**, kiểm tra \(0\le x\le n\). |
| **Đổi thứ tự α và β** | Prior hướng về thất bại/thành công bị đảo. | Định nghĩa rõ α gắn success, β gắn failure trong bài. |
| **Gộp “chưa đủ 7 ngày” thành thất bại** | Tỷ lệ thấp giả, posterior sai. | Chỉ dùng cohort đã trưởng thành hoặc mô hình thời gian đến sự kiện. |
| **Prior lấy từ đúng dữ liệu đang cập nhật** | Đếm dữ liệu hai lần, posterior quá tự tin. | Phân tách dữ liệu prior và likelihood theo dòng thời gian/nguồn. |
| **Ưu tiên prior rất mạnh không có căn cứ** | Posterior không phản ánh đủ dữ liệu mới. | Elicit prior, so sánh concentration, sensitivity analysis. |
| **Gọi credible interval là confidence interval** | Diễn giải xác suất sai triết lý thống kê. | Nêu rõ conditional-on-model/prior và loại khoảng. |
| **Đưa posterior mean vào Binomial và bỏ bất định** | Dự báo ít phân tán hơn Beta-binomial. | Dùng posterior predictive khi cần khoảng dự báo số thành công. |
| **Xem \(P(B>A)\) là p-value** | Tráo hai xác suất/thiết kế khác nhau. | Báo rõ xác suất posterior và điều kiện mô hình. |
| **Nhầm điểm phần trăm với % tương đối** | Sai quy mô thay đổi. | Nêu cả 6 pp quan sát và 33,33% tương đối khi thích hợp. |
| **Posterior “chắc chắn” vì mô hình sai phụ thuộc** | Khoảng quá hẹp, quyết định rủi ro. | Kiểm tra cụm, thời gian, heterogeneity và dữ liệu lặp. |
| **Chọn biến thể sau nhiều lần xem mà không có nguyên tắc** | Quyết định bị dẫn dắt bởi dao động dữ liệu. | Định nghĩa trước utility, guardrails, thời điểm đánh giá và quy trình giám sát. |

### 16.1. Checklist trước khi triển khai mô hình

1. **Estimand:** tỷ lệ trên **người**, **phiên** hay **đơn**? Mẫu số có nhất quán không?
2. **Nguồn và cửa sổ:** mọi người dùng đã có đủ thời gian 7 ngày và nhãn cuối cùng chưa?
3. **Độc lập:** có khách trùng, phiên lặp, phân cụm hay mùa vụ không?
4. **Prior:** nguồn và mốc thời gian có rõ? Có bị double counting dữ liệu không?
5. **Posterior:** shape, mean, variance, credible interval có đối soát số liệu không?
6. **Predictive:** dự báo p hay số người chuyển đổi trong m người? Đã tính đủ bất định chưa?
7. **A/B:** có randomization và guardrail đủ tốt để nói về tác động không?
8. **Sensitivity:** kết quả thay đổi ra sao với prior yếu/mạnh hoặc phân khúc khác?
9. **Decision:** ngưỡng cải thiện/chi phí, xác suất rủi ro và lợi ích kỳ vọng là gì?
10. **Reporting:** dùng đúng thuật ngữ **posterior probability**, **credible interval**, **điểm phần trăm** và nêu giới hạn.

## 17. Bài tập thực hành

Các bài **A–C** dùng bộ dữ liệu A = 18/100, B = 24/100 và prior **Beta(2,8)** đã nêu. Bài **D–E** có dữ liệu riêng, **không cộng dồn** với bộ A/B gốc.

### Bài A — Cập nhật một tỷ lệ

1. Viết likelihood của 18 chuyển đổi trên 100 người dùng khi tỷ lệ thật là p.
2. Với prior Beta(2,8), xác định posterior của p_A.
3. Tính prior mean, tỷ lệ quan sát và posterior mean của A. Giải thích vì sao chúng không giống nhau.
4. Tính posterior variance và posterior SD. Chúng đo bất định về điều gì?
5. Nêu công thức equal-tailed credible interval 95% cho p_A và viết lệnh Python/R tính hai đầu mút.

### Bài B — Cập nhật tuần tự và dự báo

1. Chia 100 người dùng A thành lô 1 **8/40** và lô 2 **10/60**. Tính posterior sau mỗi lô.
2. Nếu cập nhật thẳng một lần từ 18/100, posterior có khác không? Điều kiện nào làm kết luận đúng?
3. Dự báo số chuyển đổi trên **10 người dùng mới** theo posterior Beta(20,90). Viết phân phối dự báo, tính kỳ vọng.
4. Nêu công thức \(P(K=0)\) và \(P(K\ge3)\) của dự báo đó.
5. Vì sao \(K\) dự báo có phương sai lớn hơn Binomial dùng p cố định bằng posterior mean?

### Bài C — Hai nhóm A/B và quyết định

1. Cập nhật posterior B từ 24 chuyển đổi trên 100 người.
2. Tính mean posterior của A/B và mean chênh lệch B − A. So sánh với chênh lệch tỷ lệ quan sát.
3. Phác thảo thuật toán Monte Carlo để ước lượng \(P(p_B>p_A\mid\text{data})\).
4. Nếu ngưỡng hiệu quả là **ít nhất 2 điểm phần trăm**, cần tính xác suất nào?
5. Từ giả định **1.000 người mới, 50.000 VND mỗi chuyển đổi tăng thêm, 2.000.000 VND chi phí triển khai**, tìm ngưỡng hòa vốn theo chênh lệch p và lợi ích ròng kỳ vọng. Vì sao không tự xem đó là khuyến nghị triển khai?

### Bài D — Dữ liệu khác, prior khác

Một chiến dịch **độc lập** có prior Beta(3,7) cho tỷ lệ hoàn tất biểu mẫu. Lô mới có **8 người hoàn tất trên 20 người đủ điều kiện**.

1. Tính prior mean.
2. Tính tỷ lệ mẫu.
3. Xác định posterior và posterior mean.
4. Tính mean posterior theo công thức trung bình có trọng số dựa trên concentration prior và n mới.
5. Giải thích vì sao 8/20 không đồng nghĩa posterior là một điểm p = 40% chắc chắn.

### Bài E — Phản biện phân tích

Một đồng nghiệp phát biểu:

> “Ta có 100 phiên app, 18 người mua nên coi là 18/100 Bernoulli độc lập. Có thêm 50 người vừa vào app hôm qua chưa mua thì cộng ngay 50 thất bại. Dùng prior Beta(20,80) lấy từ chính dữ liệu A rồi cập nhật tiếp 18/100; posterior sẽ cực kỳ chắc. Sau đó mô phỏng 100.000 lần là tương đương có thêm 100.000 người dùng. Nếu 95% mẫu posterior của B cao hơn A thì chắc chắn nên triển khai.”

Hãy chỉ ra **ít nhất sáu lỗi hoặc điều kiện chưa được chứng minh**, và đề xuất quy trình đúng theo grain, cửa sổ đo, prior, mô phỏng và quyết định kinh doanh.

### Tự đối chiếu

<details>
<summary>Đáp án và hướng dẫn</summary>

**Bài A:** Likelihood \(P(X=18\mid p,n=100)=\binom{100}{18}p^{18}(1-p)^{82}\). Posterior **Beta(20,90)**. Prior mean **20%**, tỷ lệ mẫu **18%**, posterior mean \(20/110\approx18,18\%\), do phối hợp độ tập trung prior 10 với n=100. Posterior variance \(20\times90/(110^2\times111)\approx0,0013402\), SD \(\approx0,03661=3,66\) điểm phần trăm; đo **bất định posterior của p**, không phải mức phân tán kết quả người dùng. Khoảng equal-tailed 95% là \([Q_{\mathrm{Beta}(20,90)}(0,025),Q_{\mathrm{Beta}(20,90)}(0,975)]\); Python dùng **scipy.stats.beta.ppf**, R dùng **qbeta**.

**Bài B:** Lô 1: Beta(2+8,8+32)=**Beta(10,40)**. Lô 2: Beta(10+10,40+50)=**Beta(20,90)**, bằng cập nhật gộp 18/100 nếu các lô **không trùng, cùng likelihood/cửa sổ và cùng p**. Với m=10, \(K\sim\operatorname{BetaBinomial}(10,20,90)\), kỳ vọng \(10\times20/110\approx1,818\). \(P(K=0)=B(20,100)/B(20,90)\); \(P(K\ge3)=1-\sum_{k=0}^{2}\binom{10}{k}B(20+k,100-k)/B(20,90)\). Phương sai dự báo \(\approx1,608\), cao hơn Binomial p cố định \(\approx1,488\) do **bất định về p**.

**Bài C:** B posterior **Beta(26,84)**, mean \(26/110\approx23,64\%\); A mean \(20/110\approx18,18\%\); mean chênh lệch **+5,45 điểm phần trăm**, trong khi chênh lệch quan sát **+6 điểm phần trăm**. Rút nhiều cặp độc lập từ hai posterior, tính hiệu \(p_B^{(s)}-p_A^{(s)}\); tỷ lệ hiệu dương xấp xỉ \(P(B>A)\). Ngưỡng cải thiện 2 pp cần \(P(p_B-p_A>0,02\mid\text{data})\). Với chi phí giả định, ngưỡng hòa vốn là \(2.000.000/(1.000\times50.000)=0,04=4\) điểm phần trăm; lợi ích ròng kỳ vọng \(\approx727.273\) VND. Vẫn cần đánh giá xác suất lỗ, độ bất định, chi phí thực, tính đại diện và thiết kế randomization.

**Bài D:** Prior **Beta(3,7)** có mean \(3/10=30\%\). Quan sát **8/20=40%**. Posterior **Beta(3+8,7+12)=Beta(11,19)**, mean \(11/30\approx36,67\%\). Công thức trọng số:

\[
\frac{10}{30}\times30\%
+\frac{20}{30}\times40\%
=36{,}67\%.
\]

Posterior vẫn là **một phân phối** trên p vì 20 quan sát không xác định chắc p quần thể.

**Bài E:** Các vấn đề gồm: (1) **100 phiên** không phải 100 người dùng độc lập nếu user lặp; (2) số thành công là **người mua**, mẫu số phải cùng grain; (3) người mới chưa đủ 7 ngày không phải thất bại cuối cùng; (4) prior **được lập từ chính dữ liệu** rồi cập nhật lại cùng dữ liệu tạo double counting; (5) prior Beta(20,80) có concentration 100 cần căn cứ, không chọn tùy tiện; (6) mô phỏng 100.000 posterior draws không thêm 100.000 người độc lập; (7) \(P(B>A)=95\%\) theo mô hình không bảo đảm lợi ích thực tiễn, độ đúng nhãn hoặc quan hệ nhân quả; (8) cần kiểm tra randomization, guardrails, chi phí và xác suất cải thiện đủ ngưỡng; (9) prior/model misspecification có thể làm posterior quá tự tin. Quy trình đúng: chốt một dòng/người đủ điều kiện, bảo đảm cửa sổ hoàn tất, kiểm tra nhãn và dữ liệu lặp, chọn prior không double count, cập nhật Beta-binomial, báo posterior/credible/predictive cùng sensitivity, so sánh A/B và hàm lợi ích theo thiết kế đã xác minh.

</details>

## Ghi nhớ

- **Beta prior + Binomial likelihood → Beta posterior**: \(\operatorname{Beta}(\alpha+x,\beta+n-x)\).
- **Posterior mean** là trung bình có trọng số của **prior mean** và **tỷ lệ mẫu**, theo concentration prior và n mới.
- **Credible interval** mô tả khối lượng xác suất **của tham số theo posterior**, không tráo với cách diễn giải frequentist confidence interval.
- **Beta-binomial posterior predictive** dùng để dự báo **số thành công tương lai**, có phương sai phản ánh cả biến động Bernoulli và bất định về p.
- So sánh A/B Bayesian có thể tính **\(P(p_B>p_A)\)** và **\(P(p_B-p_A>\delta)\)** từ hai posterior; chênh lệch **điểm phần trăm** khác tăng % tương đối.
- Prior phải **có căn cứ, không double count**, kiểm tra độ nhạy; dữ liệu nhỏ thường chịu ảnh hưởng của prior mạnh.
- **Grain, independence, cửa sổ kết quả, selection bias và thay đổi theo thời gian** quyết định độ tin cậy của mô hình nhiều hơn số lần mô phỏng.
- Posterior giúp **lượng hóa rủi ro và lợi ích kỳ vọng**, không tự thay thế thiết kế thử nghiệm, kiểm tra nhân quả hoặc ngưỡng quyết định nghiệp vụ.

Trước khi dùng một posterior Beta để ra quyết định, hãy hỏi: **“Tỷ lệ này thật sự tính trên đơn vị nào, prior có đến từ nguồn độc lập và phù hợp không, kết quả đã đủ cửa sổ đo chưa, và xác suất hậu nghiệm có trả lời đúng ngưỡng lợi ích/rủi ro cần quyết định không?”**
