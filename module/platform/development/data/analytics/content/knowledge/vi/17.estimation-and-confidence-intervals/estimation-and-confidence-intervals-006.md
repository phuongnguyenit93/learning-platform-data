# Bootstrap percentile và các lựa chọn khoảng bootstrap

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích **bootstrap** là gì, phân biệt phân phối bootstrap của một **thống kê** với phân phối các quan sát và với phân phối lấy mẫu chưa biết.
2. Tạo **khoảng tin cậy bootstrap percentile** cho mean hoặc median bằng việc lấy mẫu lại **có hoàn lại** ở đúng đơn vị quan sát.
3. Tính và so sánh các lựa chọn **percentile, basic/reverse percentile, normal approximation, studentized (bootstrap-t) và BCa**; hiểu khi nào cần cân nhắc mỗi cách.
4. Hiểu tác động của **độ lệch (bias), độ lệch phải của phân phối, tính trơn của thống kê, cỡ mẫu, ngưỡng biên và số vòng lặp B** tới khoảng bootstrap.
5. Chọn đúng thiết kế lấy mẫu lại cho **hai nhóm độc lập, các cặp trước/sau, dữ liệu cụm, chuỗi thời gian và khảo sát có trọng số**.
6. Viết mã **Python và R** có seed, kiểm tra số liệu nền, tính các khoảng và diễn giải kết quả cho câu hỏi kinh doanh mà không khẳng định quá mức.

Trong module **DATA_ANALYTICS**, người phân tích chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu, dùng **Python hoặc R** để khám phá, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc, dự báo và đưa ra khuyến nghị có căn cứ. Ở chương **Ước lượng và khoảng tin cậy**, bootstrap là một cách xấp xỉ **độ bất định của ước lượng** khi công thức sai số chuẩn hoặc phân phối lấy mẫu phức tạp. Tuy vậy, bootstrap không tự sửa dữ liệu sai grain, mẫu chọn thiên lệch hoặc sự phụ thuộc giữa các quan sát.

**Câu hỏi trọng tâm:** Khi ước lượng một chỉ số từ mẫu, chúng ta muốn biết **kết quả có thể dao động đến mức nào do quá trình lấy mẫu**. Khoảng bootstrap cố gắng ước lượng dao động này bằng cách lấy mẫu lại từ chính dữ liệu đã quan sát, dưới những giả định xác định.

## 1. Từ ước lượng điểm đến khoảng tin cậy

Giả sử đội vận hành hỏi: **“Thời gian xử lý trung bình một yêu cầu hỗ trợ là bao nhiêu phút, và ước lượng này chắc đến đâu?”**

Ta có:

- **Quần thể đích:** tất cả yêu cầu hỗ trợ thuộc một loại nghiệp vụ và kỳ vận hành đã xác định.
- **Đơn vị quan sát (grain):** một yêu cầu hỗ trợ, không phải một sự kiện cập nhật trên yêu cầu.
- **Tham số muốn biết:** mean thời gian xử lý của quần thể, ký hiệu \(\mu\), hoặc median của quần thể, ký hiệu \(m\).
- **Mẫu:** các yêu cầu được quan sát theo một cơ chế lấy mẫu đã biết hoặc có thể biện minh.
- **Ước lượng điểm:** mean mẫu \(\bar{x}\) hoặc median mẫu \(\tilde{x}\).
- **Khoảng tin cậy (confidence interval — CI):** một khoảng được tạo bằng **quy trình thống kê** nhằm có mức độ bao phủ tham số ở một tỷ lệ nhất định khi lặp việc lấy mẫu nhiều lần dưới mô hình phù hợp.

Nếu ta có một khoảng tin cậy **95%** cho mean, cách diễn giải tần suất chuẩn là:

> Nếu lặp lại quy trình lấy mẫu và dựng khoảng theo đúng cùng phương pháp rất nhiều lần, **xấp xỉ 95% các khoảng** sẽ chứa **mean quần thể cố định**, trong những điều kiện giúp phương pháp có độ bao phủ gần mức danh nghĩa.

**Không nên nói:** “Có 95% xác suất mean quần thể nằm trong khoảng này” theo nghĩa xác suất hậu nghiệm Bayesian. Sau khi đã quan sát mẫu và tính khoảng, tham số của cách diễn giải frequentist là **một giá trị cố định**, khoảng cụ thể chứa hoặc không chứa nó; **95%** mô tả hiệu năng lặp của **quy trình**. Một khoảng tin cậy bootstrap ghi mức 95% **không được bảo đảm** có độ bao phủ đúng 95% ở mọi mẫu nhỏ, biến rời rạc hay dữ liệu phụ thuộc.

### 1.1. CI của mean khác những loại khoảng khác

| Đối tượng | Câu hỏi | Không được đánh đồng với |
| --- | --- | --- |
| **CI của mean quần thể** | Mean của tất cả yêu cầu có thể nằm trong khoảng nào theo quy trình ước lượng? | Khoảng chứa 95% thời gian xử lý của **từng yêu cầu**. |
| **CI của median quần thể** | Vị trí giữa của phân phối quần thể được ước lượng ra sao? | CI của mean, dù cùng dữ liệu. |
| **Khoảng phân vị quan sát** | Khoảng từ phân vị 2,5% đến 97,5% của **giá trị từng yêu cầu** là gì? | Khoảng tin cậy cho mean. |
| **Khoảng dự báo (prediction interval)** | Thời gian xử lý của **một yêu cầu mới** có thể ở khoảng nào? | CI cho trung bình, thường hẹp hơn rất nhiều. |
| **Khoảng Bayesian credible interval** | Xác suất hậu nghiệm của tham số nằm trong khoảng là bao nhiêu theo mô hình prior/likelihood? | Diễn giải tần suất của confidence interval. |

Khi người quản lý cần lập **SLA 95% yêu cầu hoàn tất trong bao lâu**, mục tiêu có thể là **phân vị 95% thời gian xử lý**, không phải CI 95% của mean. Phải đặt đúng tham số trước khi chọn bootstrap.

## 2. Bootstrap hoạt động như thế nào?

Trong **nonparametric bootstrap cho quan sát độc lập cùng phân phối (i.i.d.)**, ta coi **phân phối thực nghiệm của mẫu** là đại diện gần đúng cho phân phối quần thể chưa biết, rồi lấy mẫu lại từ phân phối thực nghiệm ấy.

Giả sử mẫu gốc có \(n\) quan sát:

\[
x_1,x_2,\ldots,x_n.
\]

Ước lượng điểm là:

\[
\widehat{\theta}=T(x_1,\ldots,x_n),
\]

trong đó \(T\) có thể là mean, median, một hệ số hồi quy, chênh lệch giữa hai mean hoặc thống kê khác có ý nghĩa nghiệp vụ.

Với mỗi vòng bootstrap \(b=1,\ldots,B\):

1. Rút **\(n\) quan sát từ \(n\) quan sát gốc, có hoàn lại**.
2. Gọi mẫu được rút là \(x_1^{*(b)},\ldots,x_n^{*(b)}\).
3. Tính lại **cùng một thống kê**: \(\widehat{\theta}_b^*=T(x_1^{*(b)},\ldots,x_n^{*(b)})\).
4. Lưu giá trị đó.

Sau \(B\) vòng, ta có:

\[
\widehat{\theta}_1^*,\widehat{\theta}_2^*,\ldots,\widehat{\theta}_B^*.
\]

Tập các thống kê này tạo thành **phân phối bootstrap của ước lượng**, giúp xấp xỉ biến động do lấy mẫu trong những điều kiện thích hợp.

~~~text
MẪU GỐC gồm n quan sát
    |
    +-- Rút n quan sát có hoàn lại --> Tính T --> theta_star_1
    |
    +-- Rút n quan sát có hoàn lại --> Tính T --> theta_star_2
    |
    +-- ... lặp đến B lần        --> ...    --> ...
    |
    +-- Rút n quan sát có hoàn lại --> Tính T --> theta_star_B
                                                   |
                                                   v
                                 PHÂN PHỐI CỦA THỐNG KÊ BOOTSTRAP
                                                   |
                                                   v
                                 PHÂN VỊ / SAI SỐ CHUẨN / CÁC CI
~~~

### 2.1. Vì sao “có hoàn lại” là bắt buộc trong ví dụ i.i.d.?

Một quan sát có thể được chọn **nhiều lần**, một quan sát khác có thể **không được chọn** trong cùng một mẫu bootstrap. Vì vậy các mẫu mới khác nhau, dù tất cả đều có kích thước \(n\).

Với mẫu minh họa độc lập \(x=[2,4,8]\), một mẫu bootstrap có thể là \([2,2,8]\) (mean = 4), mẫu khác là \([8,8,8]\) (mean = 8). Nếu lấy **đúng ba phần tử không hoàn lại** từ chính bộ ba ấy, bạn chỉ đang **đổi thứ tự**; mean vẫn là \(14/3\), không tạo được biến động lấy mẫu cần mô phỏng.

**Lưu ý:** Trong các thiết kế phức tạp có bootstrap trọng số, cụm hoặc chuỗi thời gian, cách resample sẽ khác việc rút từng dòng i.i.d. Các thiết kế ấy được bàn ở phần sau.

### 2.2. Bootstrap không tạo thêm thông tin độc lập

Nếu ban đầu chỉ có 12 yêu cầu, việc tạo 20.000 bản bootstrap **không biến mẫu thành 240.000 yêu cầu độc lập**. Nó giúp xấp xỉ phân phối của thống kê **có điều kiện trên 12 quan sát gốc**. Thiên lệch chọn mẫu, thiếu nhóm khách hoặc đuôi phân phối chưa từng quan sát vẫn còn.

## 3. Bộ dữ liệu thực hành: 12 thời gian xử lý yêu cầu

Giả sử đội hỗ trợ đã chọn **12 yêu cầu đủ điều kiện**, mỗi yêu cầu có một thời gian hoàn tất đo bằng **phút**. Để tập trung vào CI, bài này **tạm giả định** các yêu cầu đại diện cho cùng một quần thể ổn định, và có thể xem chúng là quan sát **độc lập gần đúng**. Trong dữ liệu vận hành thật, yêu cầu của cùng một khách hoặc nhân viên có thể phụ thuộc; cần kiểm tra giả định đó.

**Dữ liệu hoàn toàn giả định**:

| ticket_id | processing_minutes | ticket_id | processing_minutes |
| --- | ---: | --- | ---: |
| T01 | 4 | T07 | 8 |
| T02 | 5 | T08 | 9 |
| T03 | 5 | T09 | 10 |
| T04 | 6 | T10 | 11 |
| T05 | 6 | T11 | 12 |
| T06 | 7 | T12 | 30 |

Dãy đã sắp:

\[
4,\ 5,\ 5,\ 6,\ 6,\ 7,\ 8,\ 9,\ 10,\ 11,\ 12,\ 30.
\]

Các số nền:

\[
\sum_i x_i = 113\ \text{phút},\qquad n=12.
\]

\[
\bar{x}=\frac{113}{12}\approx9{,}4167\ \text{phút}.
\]

\[
\operatorname{Median}(x)=\frac{7+8}{2}=7{,}5\ \text{phút}.
\]

Giá trị 30 phút kéo mean lên so với median. Nếu chỉ để kiểm tra độ nhạy mà **tạm bỏ** T12, mean của 11 yêu cầu còn lại là \(83/11\approx7{,}5455\) phút. **Không tự xóa T12** khi đây là một yêu cầu hợp lệ; nếu là lỗi đo thì phải kiểm chứng trước.

### 3.1. Hợp đồng dữ liệu trước khi bootstrap

| Nội dung | Quy tắc trong ví dụ |
| --- | --- |
| Grain | **Một dòng trên một yêu cầu hỗ trợ** hoàn tất, ticket_id duy nhất. |
| Đơn vị | Phút, không âm. |
| Quần thể đích | Yêu cầu cùng loại và kỳ vận hành, theo cơ chế lấy mẫu giả định. |
| Tham số chính | Mean thời gian xử lý của quần thể. |
| Tham số phụ | Median thời gian xử lý của quần thể. |
| Kỹ thuật | Nonparametric i.i.d. bootstrap từng ticket. |
| Mức CI | **95%**, tương ứng \(\alpha=0{,}05\). |
| Số mẫu bootstrap | \(B=20.000\), có seed để tái lập. |

Đừng rút lại **các dòng sự kiện cập nhật** nếu một ticket có nhiều cập nhật: làm vậy sẽ cho ticket nhiều cập nhật **trọng số cao hơn**. Cần quy đổi về một dòng/ticket trước khi bootstrap, hoặc dùng thiết kế lấy mẫu theo đối tượng độc lập thực tế.

## 4. Khoảng bootstrap percentile

### 4.1. Công thức

Gọi \(Q_p^*\) là **phân vị mức \(p\)** của các giá trị thống kê bootstrap \(\widehat{\theta}_1^*,\ldots,\widehat{\theta}_B^*\).

Khoảng bootstrap percentile hai phía mức \(100(1-\alpha)\%\) là:

\[
\boxed{
CI_{\mathrm{percentile}}=
\left[
Q_{\alpha/2}^*,
Q_{1-\alpha/2}^*
\right]
}.
\]

Với CI **95%**:

\[
\boxed{
CI_{\mathrm{percentile},95\%}=
\left[
Q_{0{,}025}^*,
Q_{0{,}975}^*
\right]
}.
\]

**Quan trọng:** Đây là phân vị của **20.000 giá trị mean được tính từ các mẫu bootstrap**, không phải phân vị 2,5% và 97,5% của **12 thời gian xử lý gốc**.

### 4.2. Quy trình từng bước

1. Tính \(\widehat{\theta}=\bar{x}=113/12\) phút từ mẫu gốc.
2. Lấy lại **12 ticket có hoàn lại** để tạo mẫu bootstrap thứ nhất.
3. Tính mean của mẫu đó, lưu thành \(\bar{x}_1^*\).
4. Lặp bước 2–3 **20.000 lần**, tạo dãy các mean.
5. Lấy **phân vị 2,5% và 97,5%** của dãy mean.
6. Công bố khoảng kèm **n, B, seed, đơn vị, cách chọn mẫu và giả định i.i.d.**.

Khoảng percentile thường **không đối xứng quanh \(\widehat{\theta}\)**, nhất là khi phân phối bootstrap lệch. Đó là đặc điểm có chủ ý: nó dùng trực tiếp các phân vị của phân phối thống kê bootstrap.

### 4.3. Mã Python tái lập đầy đủ

Mã dưới đây chỉ cần **NumPy** và **pandas**. Những đoạn Python sau sử dụng lại các biến được khởi tạo ở đây. Không tải dữ liệu từ bên ngoài.

~~~python
import numpy as np
import pandas as pd

tickets = pd.DataFrame({
    "ticket_id": [f"T{i:02d}" for i in range(1, 13)],
    "processing_minutes": [
        4, 5, 5, 6, 6, 7, 8, 9, 10, 11, 12, 30
    ],
})

assert len(tickets) == 12
assert tickets["ticket_id"].notna().all()
assert tickets["ticket_id"].is_unique
assert tickets["processing_minutes"].notna().all()
assert tickets["processing_minutes"].ge(0).all()

x = tickets["processing_minutes"].to_numpy(dtype=float)
n = len(x)
theta_hat = x.mean()
median_hat = np.median(x)

assert x.sum() == 113
assert np.isclose(theta_hat, 113 / 12)
assert median_hat == 7.5

SEED = 2026
B = 20_000
ALPHA = 0.05
rng = np.random.default_rng(SEED)

# Mỗi hàng indices là một mẫu gồm n vị trí có hoàn lại.
indices = rng.integers(0, n, size=(B, n))
resamples = x[indices]  # Shape: B x n.

mean_star = resamples.mean(axis=1)
median_star = np.median(resamples, axis=1)

ci_mean_percentile = np.quantile(
    mean_star, [ALPHA / 2, 1 - ALPHA / 2]
)
ci_median_percentile = np.quantile(
    median_star, [ALPHA / 2, 1 - ALPHA / 2]
)

print(f"n={n}, B={B}, mean={theta_hat:.4f} phút")
print("Mean — percentile 95%:", ci_mean_percentile)
print("Median — percentile 95%:", ci_median_percentile)

assert resamples.shape == (B, n)
assert len(mean_star) == B
assert len(median_star) == B
assert ci_mean_percentile[0] <= ci_mean_percentile[1]
assert ci_median_percentile[0] <= ci_median_percentile[1]
~~~

**Vì sao không ghi sẵn hai đầu khoảng trong bài?** Đầu mút phụ thuộc vào **seed, thuật toán sinh số ngẫu nhiên, B, cách lấy phân vị và phiên bản thư viện**. Mã in trực tiếp kết quả được tái lập trong môi trường của người học; giá trị mean và median mẫu gốc ở trên không phụ thuộc seed. Dù các phiên bản thư viện có thể cho sai khác nhỏ, mục tiêu là hiểu **quy trình**, không học thuộc một cặp đầu mút ngẫu nhiên.

Mặc định hiện nay của **np.quantile** thường sử dụng cách nội suy tuyến tính; khi so sánh Python, R hoặc phần mềm khác, nên ghi rõ **quy tắc định nghĩa phân vị**. Với \(B\) hữu hạn, các đầu mút là ước lượng có **sai số Monte Carlo**.

### 4.4. Kiểm tra bằng những phép tính đơn giản

~~~python
# Ước lượng độ lệch và sai số chuẩn bootstrap.
bootstrap_bias_estimate = mean_star.mean() - theta_hat
bootstrap_se = mean_star.std(ddof=1)

print("Mean bootstrap:", mean_star.mean())
print("Bias estimate:", bootstrap_bias_estimate)
print("Bootstrap SE:", bootstrap_se)

# Với mean i.i.d., SE cổ điển s/sqrt(n) là mốc so sánh hữu ích.
classical_se = x.std(ddof=1) / np.sqrt(n)
print("Classical SE:", classical_se)

# Phân phối bootstrap luôn được tạo từ các giá trị gốc.
assert np.all(mean_star >= x.min())
assert np.all(mean_star <= x.max())
~~~

Với **mean**, trung bình của phân phối bootstrap tiến gần mean mẫu khi \(B\) lớn, vì mean của phân phối thực nghiệm là mean mẫu. Nhưng **bootstrap SE** là ước lượng sai số chuẩn, không phải một CI tự nó; muốn CI vẫn phải chọn một phương pháp. Với median hoặc các thống kê phi tuyến, bootstrap bias có thể khác 0.

### 4.5. Tại sao percentile hấp dẫn và khi nào cần cảnh giác?

**Ưu điểm:**

- Dễ giải thích: chọn hai phân vị của phân phối thống kê bootstrap.
- Không bắt buộc giả định thống kê bootstrap phân phối chuẩn.
- Có thể tạo khoảng **bất đối xứng** khi phân phối bootstrap lệch.
- Với biến đổi **đơn điệu** phù hợp, các phân vị cũng biến đổi theo, giúp percentile có tính bất biến biến đổi ở mức phân vị.

**Giới hạn:**

- Không bảo đảm hiệu chỉnh tốt thiên lệch hoặc độ lệch của **phân phối lấy mẫu** trong mẫu nhỏ.
- Với mean rất lệch, median rời rạc nhiều giá trị trùng, tỷ lệ sát 0/1, phân phối đuôi nặng hoặc thống kê không trơn, độ bao phủ có thể kém mức 95% danh nghĩa.
- Với mẫu nhỏ, các giá trị ngoài phạm vi từng thấy **không được xuất hiện** trong nonparametric resampling. Nó không khám phá được những trường hợp hiếm chưa từng quan sát.
- Tính đúng phụ thuộc **đơn vị resample** và tính đại diện của mẫu; một CI số học đẹp không tự kiểm tra giả định.

## 5. Khoảng basic/reverse percentile

Khoảng **basic bootstrap**, còn gọi **reverse percentile**, dùng các phân vị bootstrap để phản chiếu sai lệch quanh ước lượng điểm:

\[
\boxed{
CI_{\mathrm{basic}}=
\left[
2\widehat{\theta}-Q_{1-\alpha/2}^*,
2\widehat{\theta}-Q_{\alpha/2}^*
\right]
}.
\]

Với ví dụ mean:

~~~python
q_lo, q_hi = ci_mean_percentile
ci_mean_basic = np.array([
    2 * theta_hat - q_hi,
    2 * theta_hat - q_lo
])
print("Mean — basic 95%:", ci_mean_basic)
~~~

**Trực giác:** Phân phối của \(\widehat{\theta}^*-\widehat{\theta}\) xấp xỉ phân phối sai số lấy mẫu \(\widehat{\theta}-\theta\) trong các điều kiện phù hợp. Ta đảo dấu khoảng sai số để suy ra khoảng cho tham số \(\theta\).

**Khác percentile:**

- Percentile lấy trực tiếp \([Q^*_{2,5\%},Q^*_{97,5\%}]\).
- Basic dùng \([2\widehat{\theta}-Q^*_{97,5\%},2\widehat{\theta}-Q^*_{2,5\%}]\).
- Với phân phối bootstrap đối xứng quanh \(\widehat{\theta}\), hai cách có thể rất gần nhau; khi lệch, kết quả có thể khác rõ.
- Basic **không có cùng tính bất biến với biến đổi phi tuyến** như percentile. Ví dụ tính CI trên log rồi lấy exp có thể khác việc áp basic trực tiếp trên thang gốc.

**Lưu ý về biên:** Nếu tham số thật không âm hoặc là tỷ lệ 0–1, khoảng basic có thể vượt ra ngoài vùng hợp lệ. Việc cắt đầu mút về 0/1 chỉ để trông đẹp **không bảo đảm độ bao phủ**; cân nhắc phương pháp hoặc thang biến đổi phù hợp và công bố cách làm.

## 6. Khoảng normal approximation từ bootstrap SE

Một lựa chọn khác là ước lượng **sai số chuẩn từ phân phối bootstrap** rồi sử dụng xấp xỉ chuẩn:

\[
\widehat{SE}_{\mathrm{boot}}=
\sqrt{\frac{1}{B-1}
\sum_{b=1}^B
\left(\widehat{\theta}_b^*-
\overline{\theta^*}\right)^2}.
\]

Phiên bản đơn giản, **không hiệu chỉnh bias của tâm khoảng**, dùng:

\[
\boxed{
CI_{\mathrm{normal}}=
\left[
\widehat{\theta}-z_{1-\alpha/2}\widehat{SE}_{\mathrm{boot}},
\widehat{\theta}+z_{1-\alpha/2}\widehat{SE}_{\mathrm{boot}}
\right]
}.
\]

Với CI hai phía 95%, \(z_{0,975}\approx1{,}96\).

~~~python
z_975 = 1.959963984540054  # Phân vị 97,5% chuẩn tắc.
ci_mean_normal = np.array([
    theta_hat - z_975 * bootstrap_se,
    theta_hat + z_975 * bootstrap_se
])
print("Mean — normal (bootstrap SE) 95%:", ci_mean_normal)
~~~

**Điểm mạnh:** Dễ tính, quen thuộc và hữu ích khi phân phối ước lượng gần chuẩn và sai số chuẩn được ước lượng ổn định.

**Điểm yếu:** Khoảng **đối xứng quanh ước lượng điểm**, nên có thể phản ánh kém độ lệch mạnh của phân phối bootstrap; có thể tạo đầu mút không hợp lệ ở tham số bị chặn biên.

**Chú ý thuật ngữ:** Một số phần mềm triển khai **bootstrap normal với tâm đã hiệu chỉnh bias**; công thức ở trên là **normal approximation đơn giản không hiệu chỉnh tâm**. Khi so sánh kết quả với thư viện, cần xem định nghĩa chính xác thay vì giả định mọi khoảng mang tên *normal* là hoàn toàn giống nhau.

## 7. Khoảng studentized (bootstrap-t)

Các cách trước làm việc với \(\widehat{\theta}^*\) hoặc \(\widehat{\theta}^*-\widehat{\theta}\). Khoảng **studentized** xét **sai số được chuẩn hóa bằng sai số chuẩn tương ứng của từng mẫu bootstrap**.

Giả sử từ mẫu gốc có \(\widehat{\theta}\) và \(\widehat{SE}\). Với mỗi mẫu bootstrap \(b\), ước lượng \(\widehat{\theta}_b^*\) cùng một sai số chuẩn \(\widehat{SE}_b^*\), rồi tính:

\[
t_b^*=
\frac{\widehat{\theta}_b^*-\widehat{\theta}}
{\widehat{SE}_b^*}.
\]

Gọi \(q_p(t^*)\) là phân vị của các giá trị \(t_b^*\). Khoảng hai phía là:

\[
\boxed{
CI_{\mathrm{studentized}}=
\left[
\widehat{\theta}-q_{1-\alpha/2}(t^*)\widehat{SE},
\widehat{\theta}-q_{\alpha/2}(t^*)\widehat{SE}
\right]
}.
\]

### 7.1. Ví dụ studentized cho mean

Với mean của dữ liệu i.i.d., có thể lấy sai số chuẩn từng mẫu bootstrap là **độ lệch chuẩn của mẫu bootstrap chia \(\sqrt{n}\)**. Đối với thống kê phức tạp, việc tính \(\widehat{SE}_b^*\) có thể yêu cầu **bootstrap lồng nhau**, mô hình phương sai chuyên biệt hoặc phương pháp khác.

~~~python
se_hat = x.std(ddof=1) / np.sqrt(n)
se_star = resamples.std(axis=1, ddof=1) / np.sqrt(n)

# Không chia cho 0: mẫu bootstrap toàn giá trị giống nhau
# có thể tạo se_star = 0, nhất là dữ liệu rời rạc.
valid = np.isfinite(se_star) & (se_star > 0)
valid_rate = valid.mean()
print("Tỷ lệ mẫu bootstrap có SE hợp lệ:", valid_rate)

if valid_rate < 0.99:
    raise ValueError(
        "Có quá nhiều mẫu studentized không hợp lệ; "
        "cần xem lại dữ liệu, thống kê và phương pháp."
    )

t_star = (mean_star[valid] - theta_hat) / se_star[valid]
t_lo, t_hi = np.quantile(
    t_star, [ALPHA / 2, 1 - ALPHA / 2]
)

ci_mean_studentized = np.array([
    theta_hat - t_hi * se_hat,
    theta_hat - t_lo * se_hat
])
print("Mean — studentized 95%:", ci_mean_studentized)
~~~

**Khi nào đáng cân nhắc?** Studentized có thể cải thiện độ bao phủ trong một số bài toán **trơn, đủ điều kiện, SE được ước lượng tốt**, vì chuẩn hóa giúp phân phối thống kê ổn định hơn. Đổi lại, phương pháp đòi hỏi tính đúng **SE của từng mẫu bootstrap**, tốn chi phí hơn và có thể rất kém ổn định khi SE gần 0, dữ liệu hiếm hoặc mẫu quá nhỏ.

**Không nên** âm thầm xóa phần lớn giá trị \(t_b^*\) do SE bằng 0 rồi báo CI như thể không có vấn đề. Mã trên đặt một **ngưỡng chẩn đoán minh họa**, không phải tiêu chuẩn phổ quát; nếu nhiều vòng không hợp lệ, cần chọn lại mô hình suy luận hoặc báo không đủ cơ sở để dựng khoảng đáng tin.

## 8. Khoảng BCa (bias-corrected and accelerated)

**BCa** là một loại khoảng bootstrap thường được cân nhắc khi phân phối thống kê có **độ lệch (skewness)** hoặc sai lệch liên quan đến vị trí của ước lượng. Nó điều chỉnh **mức phân vị được lấy** dựa trên hai tham số:

- \(z_0\): **bias-correction** — phản ánh vị trí của \(\widehat{\theta}\) so với các giá trị \(\widehat{\theta}^*\).
- \(a\): **acceleration** — phản ánh cách sai số biến đổi theo giá trị tham số, thường được ước lượng từ **jackknife**.

### 8.1. Công thức khái niệm

Một cách quy ước phổ biến:

\[
z_0=\Phi^{-1}
\left(
\Pr_{\mathrm{boot}}
(\widehat{\theta}^*<\widehat{\theta})
\right),
\]

với \(\Phi\) là hàm phân phối tích lũy chuẩn tắc. Trong triển khai thực tế, cần có quy tắc xử lý **ties (đồng hạng)** và xác suất bằng 0/1.

Với các ước lượng jackknife bỏ lần lượt một quan sát \(\widehat{\theta}_{(i)}\), ký hiệu \(\overline{\theta}_{(\cdot)}\) là trung bình của \(n\) giá trị jackknife:

\[
\boxed{
a=
\frac{
\sum_{i=1}^{n}
\left(\overline{\theta}_{(\cdot)}
-\widehat{\theta}_{(i)}\right)^3
}{
6\left[
\sum_{i=1}^{n}
\left(\overline{\theta}_{(\cdot)}
-\widehat{\theta}_{(i)}\right)^2
\right]^{3/2}
}
}.
\]

Với phân vị đích \(p\) và \(z_p=\Phi^{-1}(p)\), mức phân vị hiệu chỉnh được tính:

\[
\boxed{
p_{\mathrm{adj}}=
\Phi\left(
z_0+
\frac{z_0+z_p}
{1-a(z_0+z_p)}
\right)
}.
\]

Khoảng **BCa 95%** lấy các phân vị của thống kê bootstrap ở **hai mức đã hiệu chỉnh** từ \(p=0,025\) và \(p=0,975\). Vì hai mức đó thường **khác 2,5% và 97,5%**, BCa có thể cho khoảng **lệch và không đối xứng**.

### 8.2. Mã Python BCa bằng NumPy và SciPy

Phần này cần thêm thư viện **SciPy** để dùng hàm phân phối chuẩn. Không chạy nếu môi trường chưa có SciPy; ví dụ **percentile** ở mục 4 vẫn hoàn toàn độc lập với phần BCa này.

~~~python
from scipy.stats import norm

def bca_interval(x, theta_star, statistic=np.mean, alpha=0.05):
    """BCa minh họa cho dữ liệu i.i.d. và thống kê vô hướng."""
    x = np.asarray(x, dtype=float)
    theta_star = np.asarray(theta_star, dtype=float)

    if x.ndim != 1 or len(x) < 3:
        raise ValueError("Cần vector một chiều, n >= 3")
    if not np.all(np.isfinite(x)):
        raise ValueError("Dữ liệu nguồn không được có NaN/Inf")
    if len(theta_star) < 1000 or not np.all(np.isfinite(theta_star)):
        raise ValueError("Bootstrap statistics chưa đủ hoặc không hợp lệ")

    theta_hat = float(statistic(x))
    b = len(theta_star)

    # Midrank cho các giá trị bằng theta_hat:
    # quy ước nhất quán nhưng ties vẫn cần đánh giá độ ổn định.
    p_less = (
        np.count_nonzero(theta_star < theta_hat)
        + 0.5 * np.count_nonzero(theta_star == theta_hat)
    ) / b

    if not (0 < p_less < 1):
        raise ValueError("z0 không xác định do p_less ở biên 0 hoặc 1")
    z0 = norm.ppf(p_less)

    jackknife = np.array([
        statistic(np.delete(x, i))
        for i in range(len(x))
    ], dtype=float)
    u = jackknife.mean() - jackknife
    denom = 6 * np.sum(u ** 2) ** 1.5
    if not np.isfinite(denom) or denom == 0:
        raise ValueError("Không thể ước lượng acceleration bằng jackknife")
    a = np.sum(u ** 3) / denom

    z = norm.ppf([alpha / 2, 1 - alpha / 2])
    adjustment_denom = 1 - a * (z0 + z)
    if np.any(np.isclose(adjustment_denom, 0)):
        raise ValueError("Hiệu chỉnh BCa không ổn định")
    adjusted_prob = norm.cdf(
        z0 + (z0 + z) / adjustment_denom
    )
    if not (0 < adjusted_prob[0] < adjusted_prob[1] < 1):
        raise ValueError("Mức phân vị BCa ngoài khoảng hợp lệ")

    interval = np.quantile(theta_star, adjusted_prob)
    return interval, z0, a, adjusted_prob

ci_mean_bca, z0, acceleration, adjusted = bca_interval(
    x, mean_star, statistic=np.mean, alpha=ALPHA
)
print("Mean — BCa 95%:", ci_mean_bca)
print("z0:", z0, "acceleration:", acceleration)
print("Hai phân vị đã hiệu chỉnh:", adjusted)
~~~

**Cảnh báo học thuật:** Mã trên là **minh họa công thức cho thống kê vô hướng trên mẫu i.i.d.**. Không tự dùng jackknife từng dòng cho dữ liệu cụm, khảo sát phức tạp hoặc chuỗi thời gian. Quy tắc ties có thể khác giữa phần mềm; BCa có thể kém ổn định khi mẫu rất nhỏ, dữ liệu rời rạc, nhiều giá trị trùng, thống kê không trơn hoặc mẫu jackknife có ảnh hưởng quá lớn. **Không có loại CI nào bảo đảm tối ưu trên mọi dữ liệu.**

### 8.3. So sánh BCa với percentile

- **Percentile:** luôn chọn hai mức phân vị 2,5% và 97,5% cho CI 95%.
- **BCa:** hiệu chỉnh **hai mức phân vị** dựa vào \(z_0\) và \(a\); có thể cải thiện độ bao phủ dưới những điều kiện đều đặn phù hợp.
- **BCa không phải phép “sửa lỗi dữ liệu”:** nếu mẫu bỏ sót yêu cầu dài, lỗi đơn vị phút/giây, hoặc ticket cùng nhân viên phụ thuộc, BCa vẫn dựa trên dữ liệu và thiết kế sai.
- **BCa có thể không tính được:** khi tham số không thay đổi trong jackknife, phân phối bootstrap quá rời rạc hoặc mức hiệu chỉnh nằm sát 0/1. Đó là dấu hiệu cần xem lại phương pháp, không phải lý do để che lỗi và báo khoảng tùy tiện.

## 9. So sánh năm lựa chọn khoảng bootstrap

| Phương pháp | Cách tạo khoảng | Ưu điểm | Cần cảnh giác |
| --- | --- | --- | --- |
| **Percentile** | Phân vị trực tiếp của \(\widehat{\theta}^*\). | Dễ dùng; khoảng có thể lệch; thuận tiện cho nhiều thống kê. | Bias/độ lệch và mẫu nhỏ có thể làm coverage kém; rời rạc/boundary phức tạp. |
| **Basic / reverse percentile** | Phản chiếu các phân vị quanh \(2\widehat{\theta}\). | Có trực giác từ phân phối sai số. | Có thể vượt biên; không bất biến với biến đổi phi tuyến. |
| **Normal bootstrap SE** | \(\widehat{\theta}\pm z\widehat{SE}_{boot}\). | Dễ báo cáo; hợp khi phân phối thống kê gần chuẩn. | Đối xứng; dễ kém hợp với phân phối lệch hoặc tham số bị chặn. |
| **Studentized / bootstrap-t** | Phân vị của \((\widehat{\theta}^*-\widehat{\theta})/\widehat{SE}^*\). | Có thể hiệu chỉnh tốt hơn khi chuẩn hóa ổn định. | Khó tính SE từng vòng; có thể cần bootstrap lồng; mất ổn định nếu SE gần 0. |
| **BCa** | Phân vị điều chỉnh bằng \(z_0\) và \(a\). | Tính đến một số dạng bias/skewness; phổ biến cho thống kê trơn. | Jackknife/biên/ties/mẫu nhỏ có thể gây lỗi; không bảo đảm coverage cho mọi mục tiêu. |

**Quy trình lựa chọn thực tế:**

1. Bắt đầu từ **tham số và thiết kế lấy mẫu**, không bắt đầu từ tên phương pháp.
2. Vẽ hoặc tóm tắt **phân phối bootstrap** của thống kê; xem độ lệch, các giá trị trùng, cực trị và độ ổn định của đầu mút.
3. Dùng **percentile** như một mốc tham khảo dễ hiểu khi bài toán phù hợp với nonparametric bootstrap.
4. Đối chiếu **basic/normal** nếu quan tâm sự khác biệt về tâm khoảng và giả định đối xứng.
5. Cân nhắc **BCa** khi có lý do để xử lý lệch/bias và jackknife ổn định; cân nhắc **studentized** khi có thể tính SE từng vòng đáng tin.
6. Với bài toán bất thường (n rất nhỏ, tỷ lệ sát 0/1, phân vị cực cao, biến rời rạc nhiều ties, đuôi rất nặng hoặc hỗn hợp), so sánh với **phương pháp chuyên biệt** và **kiểm tra coverage bằng mô phỏng** nếu có mô hình hợp lý.

Đừng chọn loại khoảng chỉ vì nó **hẹp nhất**. CI hẹp nhưng **undercoverage** là rủi ro lớn trong quyết định kinh doanh.

## 10. Thực hành R với percentile, basic, normal và BCa

R có thể tính percentile, basic và một phiên bản normal đơn giản bằng **base R**. Dùng cùng 12 giá trị của ví dụ Python:

~~~r
x <- c(4, 5, 5, 6, 6, 7, 8, 9, 10, 11, 12, 30)
n <- length(x)
stopifnot(n == 12L, sum(x) == 113, median(x) == 7.5)

set.seed(2026)
B <- 20000
alpha <- 0.05

# Mỗi lần rút n quan sát có hoàn lại và tính mean.
boot_means <- replicate(
  B,
  mean(sample(x, size = n, replace = TRUE))
)

theta_hat <- mean(x)
q <- unname(quantile(
  boot_means, probs = c(alpha / 2, 1 - alpha / 2)
))

ci_percentile <- q
ci_basic <- c(2 * theta_hat - q[2], 2 * theta_hat - q[1])
se_boot <- sd(boot_means)
z <- qnorm(1 - alpha / 2)
ci_normal_simple <- c(
  theta_hat - z * se_boot,
  theta_hat + z * se_boot
)

print(c(mean_minutes = theta_hat, median_minutes = median(x)))
print(ci_percentile)
print(ci_basic)
print(ci_normal_simple)
stopifnot(length(boot_means) == B)
stopifnot(ci_percentile[1] <= ci_percentile[2])
~~~

**Điểm cần nhớ:** Cùng seed số **2026** trong Python và R **không bắt buộc cho cùng chuỗi mẫu bootstrap**, vì bộ sinh số ngẫu nhiên và chi tiết triển khai khác nhau. Các CI có thể gần nhau khi \(B\) lớn, nhưng **không cần trùng đầu mút từng chữ số**.

### 10.1. Dùng gói boot để so sánh nhiều kiểu CI

Nếu môi trường R đã cài gói **boot**, có thể lấy các khoảng tiêu chuẩn trực tiếp:

~~~r
# Chỉ chạy phần này khi đã cài gói boot.
if (requireNamespace("boot", quietly = TRUE)) {
  set.seed(2026)

  mean_stat <- function(data, indices) {
    mean(data[indices])
  }
  boot_result <- boot::boot(
    data = x, statistic = mean_stat, R = 20000
  )

  print(boot::boot.ci(
    boot_result,
    conf = 0.95,
    type = c("perc", "basic", "norm", "bca")
  ))
}
~~~

Các loại **norm** hoặc **bca** của thư viện có quy ước triển khai cụ thể, có thể **không trùng tuyệt đối** với phiên bản normal đơn giản hoặc BCa tự viết ở trên. Nếu gói báo cảnh báo về phân vị quá cực đoan, jackknife không ổn định hoặc không tính được khoảng, phải xem **nguyên nhân** trước khi diễn giải.

## 11. Bootstrap đúng đơn vị: hai nhóm độc lập và dữ liệu ghép cặp

CI cho mean một nhóm chỉ là trường hợp đầu tiên. Khi muốn so sánh thời gian xử lý giữa hai kênh, phải quyết định **hai nhóm có độc lập không**.

### 11.1. Hai nhóm độc lập: resample riêng trong từng nhóm

Một tình huống **giả định độc lập** với 12 ticket ở mục 3:

- **Web** có tám thời gian (phút): \(7,8,9,10,11,12,14,17\). Mean web = **11 phút**.
- **App** có tám thời gian: \(5,6,6,7,8,8,9,10\). Mean app = **7,375 phút**.
- Thống kê đích: \(\Delta=\mu_{\mathrm{web}}-\mu_{\mathrm{app}}\).
- Ước lượng điểm: \(\widehat{\Delta}=11-7,375=\mathbf{3,625}\) phút.

**Nếu** các ticket giữa hai kênh độc lập và trong từng kênh đáp ứng điều kiện i.i.d. phù hợp, hãy bootstrap **riêng cho từng kênh**, giữ nguyên kích thước từng nhóm:

~~~python
web = np.array([7, 8, 9, 10, 11, 12, 14, 17], dtype=float)
app = np.array([5, 6, 6, 7, 8, 8, 9, 10], dtype=float)

delta_hat = web.mean() - app.mean()
assert np.isclose(delta_hat, 3.625)

rng_groups = np.random.default_rng(2026)
web_reps = rng_groups.choice(
    web, size=(B, len(web)), replace=True
).mean(axis=1)
app_reps = rng_groups.choice(
    app, size=(B, len(app)), replace=True
).mean(axis=1)

delta_star = web_reps - app_reps
ci_delta_percentile = np.quantile(
    delta_star, [ALPHA / 2, 1 - ALPHA / 2]
)

print("Chênh lệch mean web - app:", delta_hat, "phút")
print("Bootstrap percentile 95%:", ci_delta_percentile)
~~~

**Không resample từ một tập web + app đã gộp** để dựng trực tiếp CI của chênh lệch hai mean, vì bạn sẽ làm sai cấu trúc hai quần thể cần ước lượng. **Permutation test** có thể trộn nhãn khi muốn xây dựng một phân phối **dưới giả thuyết không** và các giả định hoán đổi phù hợp, nhưng đó là **một mục tiêu và cơ chế khác** bootstrap CI thông thường.

Mẫu hai nhóm này rất nhỏ và không ngẫu nhiên hóa; một CI có hoặc không chứa 0 **không tự cho biết kênh sử dụng gây ra chênh lệch**. Cần xem cơ chế chọn kênh, loại ticket và năng lực hỗ trợ.

### 11.2. Ghép cặp trước/sau: resample cả cặp hoặc hiệu trong cặp

Một tình huống **riêng biệt**: sáu ticket/đơn vị được đo **trước** và **sau** một thay đổi quy trình theo cặp:

| pair_id | Before (phút) | After (phút) | Before − After |
| --- | ---: | ---: | ---: |
| P01 | 12 | 10 | 2 |
| P02 | 11 | 10 | 1 |
| P03 | 13 | 11 | 2 |
| P04 | 15 | 12 | 3 |
| P05 | 14 | 13 | 1 |
| P06 | 12 | 11 | 1 |

Mean giảm được quan sát:

\[
\bar{d}=\frac{2+1+2+3+1+1}{6}
=\frac{10}{6}\approx1{,}6667\ \text{phút}.
\]

**Đơn vị độc lập giả định là cặp**, không phải từng thời điểm đo. Resample **các cặp** (hoặc vector hiệu \(d_i\)) với hoàn lại, không resample Before và After **độc lập**, vì làm như vậy phá mối liên hệ trong cùng đơn vị.

~~~python
before = np.array([12, 11, 13, 15, 14, 12], dtype=float)
after = np.array([10, 10, 11, 12, 13, 11], dtype=float)
diff = before - after
assert np.isclose(diff.mean(), 10 / 6)

rng_paired = np.random.default_rng(2026)
diff_reps = rng_paired.choice(
    diff, size=(B, len(diff)), replace=True
).mean(axis=1)
ci_paired = np.quantile(
    diff_reps, [ALPHA / 2, 1 - ALPHA / 2]
)

print("Mean giảm thời gian:", diff.mean(), "phút")
print("CI percentile ghép cặp:", ci_paired)
~~~

Trong nghiên cứu trước–sau không đối chứng, nguyên nhân thay đổi còn có thể là mùa vụ, hỗn hợp ticket hoặc tác động khác. Bootstrap hỗ trợ **định lượng bất định**, không tự biến thiết kế quan sát thành thử nghiệm nhân quả.

## 12. Dữ liệu cụm, chuỗi thời gian và mẫu khảo sát phức tạp

### 12.1. Một khách hoặc nhân viên có nhiều dòng: cluster bootstrap

Giả sử một nhân viên hỗ trợ xử lý hàng chục ticket, và thời gian xử lý các ticket **cùng nhân viên** liên quan với nhau. Nếu bootstrap từng ticket độc lập, phương pháp có thể **đánh giá thấp độ bất định** vì coi các dòng trong cụm là độc lập.

Nếu các cụm (ví dụ nhân viên) có thể được xem là đơn vị độc lập phù hợp, một lựa chọn là **lấy mẫu lại các nhân viên có hoàn lại** và giữ **toàn bộ ticket của mỗi nhân viên được rút**. Cần giữ cả tình huống một cụm được rút nhiều lần.

Phải xác định lại tham số:

- **Mean theo ticket:** mỗi ticket có trọng số như nhau, cụm lớn đóng góp nhiều ticket hơn.
- **Mean theo nhân viên:** mỗi nhân viên có trọng số như nhau, bất kể số ticket của họ.

Hai estimand khác nhau. Bootstrap cụm phải giữ cách tính thống kê đúng estimand. Cỡ mẫu hiệu quả chịu ảnh hưởng lớn từ **số cụm độc lập**, không chỉ tổng số ticket. Nếu chỉ có **3 nhân viên**, việc resample 3 cụm hàng vạn vòng cũng không bảo đảm CI đáng tin.

### 12.2. Chuỗi thời gian: không xáo trộn tùy tiện từng ngày

Doanh thu hoặc lượt truy cập theo ngày thường có **tự tương quan**, mùa vụ và xu hướng. Resample các ngày như những quan sát i.i.d. có thể phá mối liên hệ theo thời gian và cho sai số chuẩn quá thấp hoặc quá cao.

Các phương pháp có thể cân nhắc tùy mục tiêu:

- **Moving block bootstrap:** lấy lại các khối ngày liên tiếp có độ dài được lựa chọn.
- **Stationary bootstrap:** tạo các khối có độ dài ngẫu nhiên theo cơ chế xác định.
- **Residual bootstrap:** khớp mô hình chuỗi thời gian phù hợp rồi bootstrap phần dư theo giả định mô hình.

Không có **block length** đúng cho mọi chuỗi; cần xem mức phụ thuộc, mùa vụ, số kỳ và tham số cần ước lượng. Với chuỗi có xu hướng không dừng hoặc thay đổi cấu trúc, bootstrap khối thông thường cũng có thể không đủ.

### 12.3. Khảo sát có phân tầng, cụm và trọng số

Một cuộc khảo sát có thể có:

- Phân tầng theo vùng.
- Lấy mẫu cụm theo cửa hàng.
- Xác suất chọn mẫu khác nhau.
- Trọng số hiệu chỉnh không phản hồi.

Bootstrap từng người như nhau rồi tính tỷ lệ không trọng số có thể **không phản ánh đúng thiết kế chọn mẫu**. Cần dùng **thiết kế lặp phù hợp**, trọng số replicate, hoặc phương pháp variance dành cho khảo sát phức tạp.

Một mẫu được chọn **tự nguyện trên app** không tự đại diện cho tất cả khách web/cửa hàng; bootstrap 100.000 lần vẫn không sửa **selection bias**. Bootstrap không phải giải pháp thay thế thiết kế lấy mẫu hay điều chỉnh sai lệch nguồn.

## 13. Những trường hợp bootstrap percentile dễ gây hiểu lầm

### 13.1. Cỡ mẫu rất nhỏ

Với \(n=3\), chỉ có ba giá trị gốc; mọi mẫu bootstrap đều rút từ ba giá trị này. Phân phối bootstrap có thể có rất ít giá trị phân biệt dù B = 100.000. Đầu mút có thể trông ổn định về **Monte Carlo** nhưng **sai về độ bao phủ** vì dữ liệu gốc quá ít.

**B lớn không thay thế n lớn**, đặc biệt khi dữ liệu lệch mạnh hoặc cần ước lượng phân vị cực cao.

### 13.2. Tỷ lệ chuyển đổi sát 0 hoặc 1

Giả sử một tình huống riêng có **0 chuyển đổi trong 10 phiên**. Bootstrap trực tiếp 10 giá trị nhị phân toàn 0 sẽ tạo **mọi tỷ lệ bootstrap đều bằng 0**, nên khoảng percentile thu được là **[0,0]**.

Nhưng điều đó **không chứng minh tỷ lệ chuyển đổi của quần thể chính xác bằng 0**. Không có quan sát thành công trong 10 phiên vẫn tương thích với một tỷ lệ thật dương. Với tỷ lệ nhị phân và mẫu nhỏ hoặc sát biên, cần cân nhắc **Wilson interval, exact binomial interval** hoặc mô hình phù hợp, cùng các giả định về đơn vị độc lập. Bootstrap percentile thông thường có thể under-cover nghiêm trọng.

### 13.3. Median và phân vị cực trị

Median là thống kê không trơn tại một số cấu hình mẫu; với nhiều giá trị trùng hoặc phân phối rời rạc, các thống kê median bootstrap có thể tập trung ở một vài điểm. BCa/jackknife cũng có thể không ổn định.

Đặc biệt, **phân vị 99% thời gian xử lý** không được ước lượng đáng tin từ **12 ticket**. Độ bất định ở phần đuôi có thể đòi hỏi mẫu lớn hơn, thời gian quan sát dài hơn hoặc mô hình chuyên biệt.

### 13.4. Khoảng vượt phạm vi hợp lệ

Với tham số không âm hoặc tỷ lệ từ 0 đến 1, normal/basic CI có thể ra số âm hoặc lớn hơn 1. Có thể xem xét:

- Biến đổi tham số phù hợp rồi xây CI và biến đổi ngược.
- Dùng CI dành riêng cho tỷ lệ hoặc đếm.
- Mô hình likelihood phù hợp khi có thể biện minh.

**Không tự cắt khoảng về [0,1] rồi khẳng định coverage vẫn 95%**. Cần đánh giá quy trình cụ thể.

### 13.5. CI của mean bị nhầm với SLA của cá thể

Giả sử bootstrap mean cho một khoảng tương đối hẹp quanh 9 phút. Điều đó **không nói** rằng 95% ticket có thời gian xử lý gần 9 phút; trong dữ liệu gốc có ticket 30 phút. Nếu SLA là tỷ lệ ticket xử lý dưới 15 phút, cần dùng **cờ thời gian <= 15 phút** hoặc **phân vị** của phân phối ticket, kèm cách dựng CI tương ứng.

### 13.6. Dùng dữ liệu tương lai hoặc mẫu không đúng kỳ

Nếu đánh giá mean thời gian xử lý cho **tháng 11**, nhưng dữ liệu gồm các ticket **chưa hoàn tất** bị loại hoặc còn chờ xử lý, mean trong các ticket đã hoàn tất có thể bị **survivorship bias**. Các yêu cầu dài có thể chưa có thời gian hoàn tất, nên kết quả bị lệch thấp.

Bootstrap trên các ticket đã hoàn tất chỉ mô tả độ bất định của **tập đã hoàn tất theo cơ chế quan sát**, không tự sửa kiểm duyệt phải (*right censoring*) hoặc selection bias. Có thể cần phân tích thời gian đến sự kiện (survival analysis) và chiến lược xử lý kiểm duyệt phù hợp.

## 14. Chọn B, seed và đánh giá độ ổn định

### 14.1. B là số vòng xấp xỉ Monte Carlo

Tham số \(B\) điều khiển mức mịn của phân phối bootstrap **được mô phỏng**, không phải cỡ mẫu gốc.

- **B nhỏ** (ví dụ vài trăm) có thể giúp kiểm tra nhanh code, nhưng các phân vị 2,5% và 97,5% còn dao động đáng kể theo seed.
- **B lớn hơn** (ví dụ 10.000–50.000) thường hữu ích cho báo cáo percentile hai phía, nếu chi phí tính phù hợp.
- Với BCa, studentized hoặc các mức đuôi cực đoan, có thể cần nhiều vòng hơn và kiểm tra sự ổn định.
- **Không có số B phổ quát** bảo đảm CI đúng: khi n nhỏ, dữ liệu sai hoặc giả định thất bại, tăng B không sửa được sai số thống kê cốt lõi.

### 14.2. Đo mức nhạy với Monte Carlo

Có thể chạy lại với **một số seed khác nhau**, giữ nguyên phương pháp và B, để xem đầu mút CI có dao động quá mạnh không. Ví dụ:

~~~python
def percentile_mean_interval(values, B, seed, alpha=0.05):
    values = np.asarray(values, dtype=float)
    if len(values) < 2:
        raise ValueError("Cần ít nhất hai quan sát")
    gen = np.random.default_rng(seed)
    ids = gen.integers(0, len(values), size=(B, len(values)))
    reps = values[ids].mean(axis=1)
    return np.quantile(reps, [alpha / 2, 1 - alpha / 2])

for seed in [2026, 2027, 2028]:
    lo, hi = percentile_mean_interval(x, B=20_000, seed=seed)
    print(f"seed={seed}: [{lo:.3f}, {hi:.3f}] phút")
~~~

Nếu đầu mút lệch lớn giữa các seed, có thể tăng B hoặc kiểm tra thống kê bootstrap. Nhưng nếu đầu mút gần nhau, điều đó chỉ nói **ước lượng Monte Carlo ổn định**, không chứng minh khoảng có độ bao phủ đúng mức danh nghĩa.

### 14.3. Reproducibility checklist

Một báo cáo bootstrap có thể tái lập nên lưu:

| Trường | Ví dụ |
| --- | --- |
| **Thống kê và tham số** | Mean phút xử lý/ticket, không phải phân vị ticket. |
| **Phạm vi** | Ticket loại nào, kỳ nào, điều kiện hoàn tất. |
| **Grain và đơn vị resample** | Một ticket i.i.d.; nếu có cụm thì phải sửa thiết kế. |
| **n gốc** | 12 ticket trong bộ giả định. |
| **B và seed** | 20.000, seed 2026. |
| **Mức CI** | 95%, hai phía. |
| **Phương pháp** | Percentile; nếu BCa/normal phải ghi phiên bản và quy tắc. |
| **Thư viện và xử lý phân vị** | NumPy/Python hoặc R; cách lấy quantile. |
| **Missing, ngoại lệ và loại trừ** | Đã xử lý ra sao và vì sao. |
| **Chẩn đoán** | Đầu mút có ổn định không, phân phối bootstrap có rời rạc/lệch mạnh không. |

## 15. Diễn giải kết quả cho quyết định kinh doanh

Từ dữ liệu chính, ta biết chắc **trong chính 12 ticket mẫu**:

- Mean quan sát **9,4167 phút**.
- Median quan sát **7,5 phút**.
- Một ticket **30 phút** kéo mean cao hơn median.

Khoảng percentile sẽ mô tả **độ bất định của mean (hoặc median) quần thể**, **nếu** mẫu và giả định bootstrap phù hợp. Nó không được dùng để hứa chắc “mọi yêu cầu sẽ xử lý trong khoảng CI”.

Khi báo cáo kết quả từ mã thực hành, có thể dùng khuôn diễn giải:

> “Trên **12 ticket giả định**, mean thời gian xử lý là **9,42 phút**. Chúng tôi dùng **nonparametric bootstrap percentile**, lấy mẫu lại **12 ticket có hoàn lại** trong **20.000 vòng**, để dựng CI hai phía 95% cho **mean quần thể**. Đầu mút được tính từ phân vị 2,5% và 97,5% của phân phối mean bootstrap. Vì mẫu nhỏ, có một quan sát 30 phút và giả định i.i.d. chưa được kiểm chứng ngoài ví dụ, kết quả chỉ mang tính minh họa phương pháp.”

Trong báo cáo thật, điền **hai đầu mút thực tế từ kết quả chạy mã** và nêu **phạm vi quần thể đích, kỳ quan sát, số ticket, phân bố, đơn vị cùng các giả định**. Nếu bài toán muốn ước lượng tác động một thay đổi quy trình, phải chỉ rõ nhóm đối chứng, đơn vị ngẫu nhiên hóa hoặc các yếu tố gây nhiễu — **bootstrap chỉ lượng hóa một phần bất định**, không tự tạo bằng chứng nhân quả.

### 15.1. Khi nào cần tìm thêm dữ liệu?

Nên yêu cầu thêm dữ liệu hoặc sửa thiết kế nếu:

- Chỉ có vài ticket, trong khi mục tiêu là **SLA hiếm** hoặc phân vị 99%.
- Ticket tập trung vào vài nhân viên/khách, tạo phụ thuộc cụm.
- Phần lớn ticket chưa hoàn tất hoặc nhãn thời gian có lỗi.
- Tỷ trọng sản phẩm/khu vực trong mẫu khác rõ quần thể đích mà chưa được xử lý.
- Các loại khoảng bootstrap cho kết quả rất khác nhau và chẩn đoán cho thấy mẫu không ổn định.
- Phép quyết định có chi phí lớn, cần đánh giá độ bao phủ và độ nhạy nghiêm ngặt hơn ví dụ minh họa.

## 16. Bài tập thực hành

Các bài A–C dùng **bộ 12 ticket giả định** ở mục 3. Bài D và E là **tình huống độc lập**, không cộng dồn dữ liệu với 12 ticket chính.

### Bài A — Thuật toán và percentile

1. Tính mean và median của 12 thời gian xử lý.
2. Giải thích vì sao **bootstrap có hoàn lại** cần cho phép lặp một ticket trong một mẫu.
3. Nếu \(B=20.000\), cần lấy phân vị nào để dựng CI percentile **95% hai phía**?
4. Một đồng nghiệp lấy **np.quantile(x, [0.025, 0.975])** trên 12 thời gian gốc rồi gọi kết quả là CI 95% của mean. Hãy giải thích sai lầm.
5. Nếu chạy 100.000 vòng, có được gọi là đã có 100.000 ticket độc lập không?

### Bài B — So sánh lựa chọn CI

Giả sử một phép chạy bootstrap độc lập với bộ dữ liệu chính có:

- Ước lượng điểm \(\widehat{\theta}=20\).
- Phân vị bootstrap ở 2,5% là **17**.
- Phân vị bootstrap ở 97,5% là **26**.
- Bootstrap SE là **2,5**.

Hãy:

1. Tính khoảng **percentile 95%**.
2. Tính khoảng **basic 95%**.
3. Tính khoảng **normal đơn giản 95%** với \(z=1{,}96\).
4. Giải thích vì sao ba khoảng khác nhau và phương pháp nào có thể bị ảnh hưởng bởi dạng phân phối bootstrap.
5. Nếu tham số là tỷ lệ 0–1 nhưng khoảng normal cho ra giá trị âm, điều đó có nghĩa gì và nên xem xét gì?

### Bài C — BCa, studentized và chẩn đoán

1. BCa dùng hai thành phần nào để điều chỉnh phân vị? Chúng được ước lượng từ dữ liệu nào?
2. Trong bootstrap-t, ta phải tính thêm thông tin gì cho **mỗi mẫu bootstrap**?
3. Nếu nhiều mẫu bootstrap có SE = 0, có nên im lặng loại đi và báo một CI không? Vì sao?
4. Tại sao không có lý do chọn BCa chỉ vì khoảng đó **hẹp hơn percentile**?
5. Tại sao CI ổn định theo nhiều seed **không chứng minh** mức bao phủ 95%?

### Bài D — Thiết kế lại mẫu bootstrap

Xét ba tình huống riêng:

1. Hai kênh **web** và **app** có các ticket độc lập; mục tiêu là mean thời gian **web − app**. Nên resample như thế nào?
2. Cùng sáu khách được đo **trước/sau** một thay đổi. Có được lấy mẫu độc lập hai cột Before và After không?
3. Có 2.000 ticket từ **10 nhân viên**, trong đó các ticket cùng nhân viên tương quan. Có nên coi 2.000 dòng là 2.000 quan sát i.i.d. để bootstrap không?
4. Chuỗi doanh thu theo ngày có tự tương quan; bootstrap từng ngày có hoàn lại có thể phá thông tin gì?

### Bài E — Phản biện nhận định kinh doanh

Một người quản lý phát biểu:

> “CI 95% của mean thời gian xử lý chỉ từ 7 đến 12 phút, vậy 95% ticket chắc chắn xử lý xong trong 7–12 phút. Chúng ta đã bootstrap 50.000 lần nên mẫu đủ lớn và không cần kiểm tra dữ liệu.”

Hãy chỉ ra **ít nhất bốn vấn đề**. Nêu cần bổ sung loại chỉ số hoặc dữ liệu nào nếu mục tiêu thật là **95% ticket phải hoàn tất trong 15 phút**.

### Tự đối chiếu

<details>
<summary>Đáp án và gợi ý</summary>

**Bài A:** Có **12 ticket**, tổng 113 phút, mean \(113/12\approx9,4167\) phút; median **(7+8)/2 = 7,5 phút**. Lấy mẫu có hoàn lại tạo các mẫu khác nhau với ticket có thể được rút nhiều lần, giúp mô phỏng dao động của thống kê. CI percentile 95% lấy **2,5% và 97,5%** của **20.000 giá trị mean bootstrap** (không phải của 12 thời gian gốc). Lấy phân vị dữ liệu gốc chỉ mô tả **phân phối thời gian từng ticket**, không phải CI của mean. Tạo 100.000 vòng **không tăng n gốc**, vì tất cả vòng vẫn dựa trên 12 ticket.

**Bài B:** Percentile: \([17,26]\). Basic:

\[
[2(20)-26,\ 2(20)-17]=[14,23].
\]

Normal đơn giản:

\[
[20-1{,}96(2{,}5),\ 20+1{,}96(2{,}5)]
=[15{,}1,\ 24{,}9].
\]

Các khoảng khác do percentile lấy phân vị trực tiếp, basic phản chiếu sai số, normal áp tính đối xứng từ SE. Khi phân phối bootstrap lệch hoặc có bias, khác biệt có thể rõ. Với tham số tỷ lệ, đầu mút âm của normal là dấu hiệu phương pháp không tôn trọng ràng buộc; cần cân nhắc **CI chuyên biệt cho tỷ lệ**, biến đổi phù hợp hoặc mô hình khác, không tự cắt và tuyên bố coverage đúng 95%.

**Bài C:** BCa dùng **\(z_0\)** (vị trí ước lượng điểm so với phân phối bootstrap) và **acceleration \(a\)** (thường từ **jackknife**). Bootstrap-t cần **sai số chuẩn riêng của mỗi thống kê bootstrap** để tính \(t^*\); với thống kê phức tạp có thể cần bootstrap lồng. SE = 0 khiến tỷ số không xác định, cần chẩn đoán thay vì xóa im lặng. Khoảng hẹp chưa chắc có độ bao phủ tốt; seed ổn định chỉ giảm lo về dao động Monte Carlo, **không xác minh giả định mẫu/coverage**.

**Bài D:** Hai nhóm độc lập: resample **trong từng nhóm** với số ticket từng nhóm giữ nguyên, sau đó tính chênh lệch mỗi vòng. Ghép cặp: resample **cặp hoặc hiệu trong cặp**; lấy riêng Before/After phá phụ thuộc. Ticket theo nhân viên: xem xét resample **theo cụm nhân viên** hoặc mô hình phù hợp, với chú ý chỉ có 10 cụm độc lập; không coi 2.000 dòng mặc định i.i.d. Chuỗi ngày có **tự tương quan, chu kỳ và xu hướng**: resample từng ngày ngẫu nhiên có thể phá phụ thuộc, cân nhắc block bootstrap hoặc mô hình chuỗi thích hợp.

**Bài E:** Ít nhất bốn lỗi: (1) CI của **mean** không phải khoảng chứa 95% **từng ticket**; (2) không có bảo đảm **95% ticket hoàn tất trong 7–12 phút**; (3) **50.000 vòng bootstrap không tăng cỡ mẫu gốc**; (4) chưa kiểm tra **grain, khóa, missing, kiểm duyệt ticket chưa hoàn tất, outlier và tính độc lập**; (5) mức 95% của CI không bảo đảm coverage thật đúng mức khi giả định sai; (6) kết quả của một mẫu nhỏ có thể không đại diện kỳ và nhóm ticket mục tiêu. Với SLA “95% dưới 15 phút”, nên đo **tỷ lệ ticket xử lý <= 15 phút** hoặc **phân vị 95% thời gian xử lý**, xác định cách xử lý ticket chưa hoàn tất và dựng khoảng tin cậy phù hợp cho các chỉ số đó.

</details>

## Ghi nhớ

- **Bootstrap percentile:** tạo \(B\) giá trị của **thống kê** qua resample có hoàn lại, rồi lấy phân vị **2,5% và 97,5%** để có CI 95% hai phía.
- **Basic** phản chiếu sai số quanh ước lượng điểm; **normal** dùng bootstrap SE và xấp xỉ chuẩn; **studentized** chuẩn hóa bằng SE từng vòng; **BCa** hiệu chỉnh mức phân vị cho bias/skewness dưới các điều kiện phù hợp.
- **Không có CI tốt nhất cho mọi bài toán.** Mẫu rất nhỏ, phân phối rời rạc, tỷ lệ sát biên, phân vị cực trị hay dữ liệu phụ thuộc có thể làm nhiều phương pháp thất bại.
- **Resample đúng đơn vị độc lập**: riêng từng nhóm độc lập, cả cặp trước/sau, cụm với dữ liệu cụm và khối với chuỗi thời gian khi phù hợp.
- **B lớn giúp giảm sai số Monte Carlo, không sửa sample bias và không tăng n gốc.**
- **CI của tham số khác khoảng dự báo cho quan sát mới và khác phân vị của quan sát gốc.**
- Mọi kết quả nên ghi **tham số, quần thể, n, B, seed, phương pháp, giả định, đơn vị và giới hạn diễn giải** trước khi dùng cho quyết định kinh doanh.

Trước khi tin một khoảng bootstrap, hãy hỏi: **“Tôi đang lập khoảng cho tham số nào, đã lấy mẫu lại đúng đơn vị phụ thuộc chưa, và liệu mẫu gốc có đủ đại diện để quy trình này đạt độ bao phủ đáng tin không?”**
