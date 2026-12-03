# Khoảng tin cậy

## Khoảng tin cậy trong phân tích rủi ro định lượng

Trong phân tích rủi ro định lượng, nhiều kết quả được ước lượng từ dữ liệu chưa đầy đủ: tần suất sự cố, xác suất xảy ra, chi phí trung bình, mức tổn thất hằng năm hoặc phân vị tổn thất cực đoan. Một con số đơn lẻ có thể che khuất mức độ không chắc chắn của ước lượng. **Khoảng tin cậy (confidence interval – CI)** giúp thể hiện độ bất định do lấy mẫu quanh một tham số hoặc đại lượng đang được ước lượng.

Trong module `SECURITY_GOVERNANCE_RISK`, khoảng tin cậy hỗ trợ người ra quyết định hiểu chất lượng của các con số dùng trong đánh giá rủi ro, so sánh phương án xử lý và phân bổ nguồn lực. Ví dụ, tổ chức ước lượng tổn thất trung bình mỗi sự cố là 200 triệu đồng. Nếu dữ liệu chỉ gồm một số ít sự cố và mức tổn thất biến động lớn, việc báo cáo “200 triệu đồng” mà không nêu độ bất định có thể tạo cảm giác chắc chắn quá mức. Một khoảng ước lượng cho biết kết quả còn có thể dao động đáng kể theo dữ liệu và phương pháp.

Khoảng tin cậy cần được diễn giải đúng. Khoảng tin cậy 95% của một tham số không có nghĩa là có 95% xác suất tham số cố định nằm trong khoảng vừa tính được theo cách diễn giải tần suất cổ điển. Ý nghĩa của mức 95% là: nếu lặp lại quy trình lấy mẫu và xây dựng khoảng trong nhiều mẫu tương tự, khoảng 95% các khoảng được tạo ra sẽ bao phủ tham số thật, với các giả định của phương pháp được đáp ứng. Sau khi đã quan sát dữ liệu và tính được một khoảng cụ thể, tham số cố định hoặc nằm trong khoảng đó hoặc không; mức 95% mô tả độ bao phủ dài hạn của phương pháp.

## 1. Khoảng tin cậy là gì?

Khoảng tin cậy là một khoảng giá trị được tính từ mẫu dữ liệu nhằm ước lượng một tham số của tổng thể, kèm theo mức tin cậy gắn với phương pháp xây dựng khoảng. Thay vì chỉ báo cáo một ước lượng điểm, chẳng hạn tỷ lệ sự cố 4%, tổ chức có thể báo cáo ước lượng 4% với khoảng tin cậy 95% từ 2,5% đến 6,2%.

Trong ví dụ này:

- **Ước lượng điểm (point estimate):** giá trị tính từ dữ liệu mẫu, như tỷ lệ 4%.
- **Cận dưới (lower bound):** đầu thấp của khoảng, như 2,5%.
- **Cận trên (upper bound):** đầu cao của khoảng, như 6,2%.
- **Mức tin cậy (confidence level):** mức bao phủ dài hạn mà phương pháp hướng đến, như 95%.

Khoảng càng hẹp thường cho biết ước lượng càng chính xác theo phương pháp và dữ liệu đang dùng. Tuy nhiên, khoảng hẹp không tự động có nghĩa kết quả đúng hoặc mô hình phù hợp. Một khoảng có thể hẹp nhưng bị lệch nếu dữ liệu thiếu đại diện, sự kiện bị ghi nhận không đầy đủ hoặc giả định mô hình sai.

### Tham số và ước lượng

Trong thống kê, tham số là đại lượng mô tả tổng thể mà ta muốn biết, ví dụ:

- Tỷ lệ tài khoản bị xâm nhập trong một nhóm tài khoản trong kỳ.
- Tần suất trung bình của sự cố trên mỗi năm.
- Tổn thất trung bình của một sự cố.
- Phân vị 95% của phân phối tổn thất.
- Tỷ lệ hệ thống không đáp ứng một yêu cầu kiểm soát.

Thông thường, tổ chức không quan sát được toàn bộ tổng thể hoặc mọi tình huống có thể xảy ra. Vì vậy, tổ chức dùng dữ liệu mẫu, dữ liệu lịch sử, thử nghiệm hoặc mô phỏng để ước lượng tham số. Khoảng tin cậy mô tả một phần bất định phát sinh từ quá trình ước lượng đó.

## 2. Diễn giải đúng mức tin cậy 90%, 95% và 99%

Mức tin cậy thể hiện đặc tính của phương pháp xây dựng khoảng khi lặp lại quy trình trong những điều kiện tương tự. Mức tin cậy cao hơn thường tạo khoảng rộng hơn nếu dùng cùng dữ liệu và phương pháp.

| Mức tin cậy | Cách hiểu | Đặc điểm thường gặp |
|---|---|---|
| 90% | Phương pháp tạo khoảng có mục tiêu bao phủ tham số thật trong 90% các lần lặp lấy mẫu | Khoảng thường hẹp hơn mức 95% |
| 95% | Mục tiêu bao phủ dài hạn của phương pháp là 95% | Mức thường được dùng trong báo cáo thống kê, nhưng không phải quy tắc bắt buộc cho mọi quyết định |
| 99% | Mục tiêu bao phủ dài hạn của phương pháp là 99% | Khoảng thường rộng hơn, phản ánh yêu cầu bao phủ cao hơn |

Không nên chọn mức tin cậy chỉ để khoảng trông thuận lợi. Mức tin cậy cần được xác định theo mục đích phân tích, hậu quả của quyết định sai, yêu cầu phương pháp và thông lệ phù hợp. Với rủi ro an toàn thông tin có hậu quả rất lớn, tổ chức có thể cần xem xét cận bảo thủ hoặc phân tích kịch bản bổ sung thay vì chỉ đổi mức tin cậy.

### Cách giải thích một khoảng 95%

Giả sử tổ chức lấy mẫu các sự cố đã ghi nhận và tính được khoảng tin cậy 95% cho tổn thất trung bình là từ 80 đến 140 triệu đồng mỗi sự cố. Cách diễn giải phù hợp là: “Theo phương pháp và giả định đã chọn, dữ liệu hỗ trợ ước lượng tổn thất trung bình trong khoảng 80–140 triệu đồng với mức tin cậy 95%.”

Không nên diễn giải thành:

- “Có 95% xác suất mỗi sự cố sẽ gây tổn thất từ 80 đến 140 triệu đồng.” Đây là mô tả phân phối tổn thất của từng sự cố, không phải CI của trung bình.
- “Có 95% xác suất tham số cố định nằm trong khoảng này” theo cách hiểu tần suất cổ điển. Câu này nhầm lẫn giữa độ bao phủ của phương pháp và xác suất hậu nghiệm về tham số.
- “95% sự cố sẽ nằm trong khoảng này.” Đây là cách hiểu gần với khoảng dự báo hoặc khoảng bao phủ dữ liệu, tùy định nghĩa, chứ không phải CI của trung bình.

## 3. Phân biệt confidence interval, prediction interval và credible interval

Ba khái niệm thường bị nhầm lẫn nhưng trả lời các câu hỏi khác nhau.

| Loại khoảng | Câu hỏi | Diễn giải |
|---|---|---|
| **Confidence interval (khoảng tin cậy)** | Tham số tổng thể, như tỷ lệ hoặc trung bình, có thể được ước lượng trong khoảng nào? | Độ bao phủ dài hạn của quy trình xây dựng khoảng trong cách tiếp cận tần suất |
| **Prediction interval (khoảng dự báo)** | Một quan sát hoặc kết quả tương lai có thể rơi vào khoảng nào? | Bao gồm cả biến động giữa các quan sát tương lai và bất định của ước lượng |
| **Credible interval (khoảng tin cậy Bayes)** | Dựa trên dữ liệu và prior đã chọn, tham số có xác suất hậu nghiệm bao nhiêu nằm trong khoảng? | Ví dụ khoảng credible 95% chứa 95% xác suất hậu nghiệm của tham số |

Ví dụ, CI 95% cho tổn thất trung bình có thể là 80–140 triệu đồng. Một sự cố riêng lẻ trong tương lai có thể gây tổn thất thấp hơn 80 triệu hoặc cao hơn 140 triệu; khoảng CI của trung bình không giới hạn tổn thất của từng sự cố. Muốn mô tả kết quả của sự cố tiếp theo, cần prediction interval hoặc mô hình phân phối tổn thất.

Trong phân tích Bayes, credible interval có cách diễn giải xác suất hậu nghiệm trực tiếp đối với tham số, nhưng kết quả phụ thuộc mô hình, dữ liệu và prior. Khi báo cáo, cần ghi rõ đang dùng CI theo phương pháp tần suất hay credible interval theo phương pháp Bayes.

## 4. Khoảng tin cậy dùng trong những đại lượng nào?

Trong quản trị rủi ro an toàn thông tin, CI có thể được xây dựng cho nhiều đại lượng. Cần chọn phương pháp phù hợp với kiểu dữ liệu và câu hỏi.

| Đại lượng | Ví dụ trong quản trị rủi ro | Phương pháp có thể dùng |
|---|---|---|
| Tỷ lệ (proportion) | Tỷ lệ tài khoản đặc quyền không bật MFA trong tổng thể được lấy mẫu | Wilson, exact binomial hoặc phương pháp phù hợp với thiết kế mẫu |
| Trung bình (mean) | Tổn thất trung bình của một sự cố | t-interval khi điều kiện phù hợp; bootstrap khi phân phối phức tạp |
| Tần suất (rate) | Số sự cố trung bình trên một năm hoặc trên 10.000 giao dịch | Khoảng Poisson hoặc mô hình đếm phù hợp |
| Trung vị (median) | Mức tổn thất điển hình khi dữ liệu lệch | Bootstrap hoặc phương pháp phi tham số phù hợp |
| Phân vị (quantile) | Mức tổn thất mà 95% quan sát không vượt quá | Khoảng phân vị, bootstrap hoặc phương pháp chuyên biệt |
| Chênh lệch giữa hai nhóm | So sánh tỷ lệ sự cố trước và sau khi triển khai MFA | CI cho chênh lệch tỷ lệ, mô hình hồi quy hoặc phương pháp tương ứng |
| Tham số mô hình | Hệ số tác động của số tài khoản đặc quyền đến tần suất sự cố | CI của hệ số trong mô hình thống kê, kèm kiểm tra giả định |

Một báo cáo cần ghi rõ CI đang áp dụng cho đại lượng nào. “Khoảng tin cậy của rủi ro” là cách nói quá chung; cần nêu tham số cụ thể như tỷ lệ sự cố, tần suất, tổn thất trung bình hay phân vị tổn thất.

## 5. Các yếu tố ảnh hưởng đến độ rộng khoảng tin cậy

Độ rộng khoảng tin cậy chịu ảnh hưởng bởi dữ liệu, phương pháp và mức tin cậy. Những yếu tố thường gặp gồm:

### 5.1. Kích thước mẫu

Khi các điều kiện khác tương đương, mẫu lớn hơn thường làm giảm sai số chuẩn và tạo khoảng hẹp hơn. Tuy nhiên, tăng số bản ghi không khắc phục được dữ liệu sai lệch hoặc thiếu đại diện. Một triệu log từ cùng một nguồn bị lỗi không nhất thiết tốt hơn một mẫu nhỏ nhưng được chọn đúng và kiểm tra chất lượng.

### 5.2. Mức độ biến động

Nếu tổn thất giữa các sự cố biến động lớn, khoảng cho trung bình thường rộng hơn so với dữ liệu ít biến động, khi cùng kích thước mẫu. Rủi ro an toàn thông tin thường có phân phối lệch phải: nhiều sự cố nhỏ và một số ít sự cố rất lớn. Vì vậy, cần xem xét phân phối, ngoại lệ và đuôi phân phối trước khi dùng công thức dựa trên giả định chuẩn.

### 5.3. Mức tin cậy

Với cùng dữ liệu và phương pháp, mức tin cậy cao hơn thường đòi hỏi cận rộng hơn để tăng tỷ lệ bao phủ dài hạn. Không nên chọn mức tin cậy thấp chỉ để tạo khoảng hẹp.

### 5.4. Chất lượng và tính đại diện của mẫu

Mẫu cần đại diện cho tổng thể hoặc phạm vi mà tổ chức muốn suy luận. Nếu chỉ lấy dữ liệu từ hệ thống giám sát tốt, trong khi các hệ thống cũ không ghi log, tỷ lệ sự cố tính được có thể thấp hơn thực tế. Khoảng tin cậy tính đúng trên mẫu bị thiên lệch vẫn không phản ánh đúng tổng thể.

### 5.5. Thiết kế mẫu và sự phụ thuộc

Các quan sát có thể không độc lập. Ví dụ, hàng nghìn cảnh báo từ cùng một chiến dịch tấn công có thể liên quan với nhau; nhiều hệ thống dùng chung một nhà cung cấp có thể chịu một sự cố chung. Nếu coi tất cả quan sát là độc lập, sai số chuẩn có thể bị đánh giá thấp và CI quá hẹp. Khi có cụm, chuỗi thời gian hoặc phụ thuộc, cần dùng phương pháp điều chỉnh phù hợp.

### 5.6. Độ đầy đủ của dữ liệu

Thiếu dữ liệu, thay đổi định nghĩa sự cố hoặc thay đổi khả năng phát hiện qua các kỳ có thể ảnh hưởng cả ước lượng điểm lẫn khoảng. Cần ghi rõ dữ liệu bị thiếu, cách xử lý và giới hạn suy luận.

## 6. Khoảng tin cậy cho tỷ lệ

Tỷ lệ thường xuất hiện trong báo cáo tuân thủ và an toàn thông tin, ví dụ tỷ lệ tài khoản đặc quyền bật MFA, tỷ lệ máy chủ tuân thủ baseline hoặc tỷ lệ sự cố được xử lý đúng SLA.

Giả sử tổ chức lấy mẫu ngẫu nhiên 200 tài khoản đặc quyền và phát hiện 12 tài khoản không bật MFA. Tỷ lệ mẫu là:

\[
\hat{p}=\frac{12}{200}=0.06=6\%
\]

Tổ chức có thể xây dựng CI cho tỷ lệ tổng thể. Với tỷ lệ, phương pháp Wilson thường ổn định hơn khoảng Wald đơn giản, đặc biệt khi tỷ lệ gần 0 hoặc 1 hay mẫu không lớn.

Khoảng Wilson hai phía ở mức tin cậy (1-\alpha) có thể viết:

\[
\frac{\hat p+\frac{z^2}{2n}\;\pm\;z\sqrt{\frac{\hat p(1-\hat p)}{n}+\frac{z^2}{4n^2}}}{1+\frac{z^2}{n}}
\]

Trong đó:

- \(\hat p\) là tỷ lệ trong mẫu.
- \(n\) là kích thước mẫu.
- \(z\) là phân vị chuẩn tương ứng với mức tin cậy hai phía đã chọn.

Nếu lấy mẫu 200 tài khoản không phải ngẫu nhiên mà chọn các tài khoản dễ truy cập hoặc chỉ lấy từ một hệ thống, CI theo công thức trên không tự khắc phục được sai lệch chọn mẫu. Cần mô tả cách chọn mẫu và tổng thể suy luận.

### Trường hợp số sự kiện bằng 0

Nếu không phát hiện sự cố trong mẫu, không thể kết luận xác suất hoặc tỷ lệ sự cố bằng 0. Khoảng tin cậy vẫn có cận trên khác 0. Với mẫu nhỏ, dữ liệu không có sự kiện thường chưa đủ để chứng minh rủi ro rất thấp. Có thể dùng phương pháp exact binomial hoặc phương pháp phù hợp để ước lượng cận trên.

## 7. Khoảng tin cậy cho tần suất sự cố

Tổ chức có thể mô hình hóa số sự cố theo một đơn vị thời gian hoặc mức phơi nhiễm, ví dụ số sự cố trên một năm, trên 1.000 endpoint hoặc trên 10.000 giao dịch.

Nếu giả định số sự kiện tuân theo phân phối Poisson với rate ổn định, số sự kiện quan sát được trong một khoảng phơi nhiễm có thể dùng để ước lượng rate. Với \(k\) sự kiện trong thời gian phơi nhiễm \(T\), ước lượng rate là:

\[
\hat{\lambda}=\frac{k}{T}
\]

Đơn vị của \(\hat{\lambda}\) phải nhất quán với đơn vị của \(T\). Ví dụ, 8 sự cố trong 4 năm quan sát tương ứng 2 sự cố mỗi năm trong phạm vi dữ liệu đó.

Khoảng Poisson exact hai phía cho rate có thể biểu diễn bằng phân vị chi bình phương:

\[
\lambda_L=\frac{1}{2T}\chi^2_{2k,\;\alpha/2},\qquad
\lambda_U=\frac{1}{2T}\chi^2_{2(k+1),\;1-\alpha/2}
\]

Với \(k=0\), cận dưới được quy ước bằng 0; cận trên vẫn dương. Cách tính này dựa trên giả định Poisson và định nghĩa khoảng exact tương ứng. Nếu sự cố có tính mùa vụ, cụm, phụ thuộc chiến dịch hoặc rate thay đổi theo thời gian, mô hình Poisson đơn giản có thể không phù hợp.

### Ví dụ diễn giải

Một nhóm hệ thống ghi nhận 8 sự cố bảo mật trong 4 năm. Ước lượng rate là 2 sự cố/năm. Khoảng tin cậy cho rate sẽ phản ánh mức độ không chắc chắn do chỉ quan sát 8 sự kiện. Nếu dùng khoảng tin cậy 95%, không nên diễn giải thành “95% khả năng năm tới có từ cận dưới đến cận trên sự cố”. Đó là câu hỏi về số sự cố tương lai và cần khoảng dự báo hoặc phân phối dự báo.

## 8. Khoảng tin cậy cho trung bình tổn thất

Tổn thất trung bình có thể được dùng để ước lượng chi phí mỗi sự cố hoặc đầu vào cho mô hình tổn thất hằng năm. Với mẫu độc lập từ một tổng thể có phương sai hữu hạn, khoảng t cho trung bình thường có dạng:

\[
\bar{x}\;\pm\;t_{n-1,\;1-\alpha/2}\frac{s}{\sqrt{n}}
\]

Trong đó:

- \(\bar{x}\) là trung bình mẫu.
- \(s\) là độ lệch chuẩn mẫu.
- \(n\) là kích thước mẫu.
- \(t_{n-1,\;1-\alpha/2}\) là phân vị của phân phối t với \(n-1\) bậc tự do.

Phương pháp này phù hợp khi các điều kiện của suy luận về trung bình được đáp ứng đủ tốt. Với mẫu nhỏ và phân phối tổn thất lệch mạnh, khoảng t có thể hoạt động kém. Cần xem xét bootstrap, biến đổi dữ liệu hoặc mô hình phân phối phù hợp, đồng thời báo cáo giới hạn.

Ví dụ, tổ chức có dữ liệu chi phí từ các sự cố đã đóng. Trước khi tính trung bình và CI, cần xác định chi phí có cùng định nghĩa không, có bao gồm chi phí gián tiếp không, các sự cố có độc lập không, dữ liệu có bỏ sót tổn thất chưa được ghi nhận không và giá trị tiền tệ có được chuẩn hóa theo thời điểm không.

## 9. Bootstrap và khoảng tin cậy cho đại lượng phức tạp

Bootstrap là phương pháp lấy mẫu lại từ dữ liệu quan sát để ước lượng phân phối lấy mẫu của một thống kê. Phương pháp này hữu ích khi công thức giải tích khó áp dụng, ví dụ trung vị, phân vị, chênh lệch giữa nhóm hoặc thống kê của mô hình.

Quy trình bootstrap cơ bản:

1. Chuẩn bị mẫu dữ liệu đã kiểm tra chất lượng.
2. Lấy một mẫu bootstrap bằng cách lấy lại có hoàn lại từ mẫu gốc, giữ nguyên kích thước mẫu.
3. Tính thống kê quan tâm trên mẫu bootstrap, chẳng hạn trung bình, trung vị hoặc phân vị 95%.
4. Lặp lại nhiều lần để tạo phân phối bootstrap của thống kê.
5. Lấy các phân vị phù hợp của phân phối bootstrap để tạo khoảng theo phương pháp đã chọn.
6. Kiểm tra độ ổn định, giả định và giới hạn của phương pháp.

Ví dụ mã Python minh họa cho bootstrap trung bình:

```python
import numpy as np

# losses chứa tổn thất của các sự cố độc lập và có thể so sánh
losses = np.array([45, 60, 75, 80, 95, 110, 130, 160], dtype=float)

rng = np.random.default_rng(2026)
n_boot = 10000
boot_means = np.empty(n_boot)

for i in range(n_boot):
    sample = rng.choice(losses, size=len(losses), replace=True)
    boot_means[i] = sample.mean()

lower, upper = np.quantile(boot_means, [0.025, 0.975])
print(lower, upper)
```

Đây là ví dụ kỹ thuật; kết quả số phụ thuộc dữ liệu đầu vào và phương pháp. Với dữ liệu theo cụm hoặc chuỗi thời gian, bootstrap từng quan sát độc lập có thể phá vỡ cấu trúc phụ thuộc. Khi đó cần bootstrap theo cụm, block bootstrap hoặc phương pháp khác phù hợp.

Bootstrap không sửa được dữ liệu sai lệch, mẫu không đại diện hoặc số quan sát quá ít. Với dữ liệu có đuôi rất nặng, một số sự kiện cực đoan có thể chưa xuất hiện trong mẫu; bootstrap không thể tái tạo những sự kiện chưa từng được quan sát.

## 10. Khoảng tin cậy trong mô phỏng Monte Carlo

Phân tích rủi ro định lượng có thể dùng Monte Carlo để mô phỏng tần suất và mức độ tổn thất qua nhiều lần chạy. Kết quả thường gồm tổn thất kỳ vọng, phân vị tổn thất hoặc xác suất vượt ngưỡng.

Khi dùng mô phỏng, cần phân biệt ít nhất hai nguồn bất định:

- **Bất định mô phỏng (Monte Carlo error):** sai số do chỉ chạy hữu hạn số lần mô phỏng. Tăng số lần chạy thường giảm thành phần này.
- **Bất định tham số/mô hình:** sai số do dữ liệu đầu vào, phân phối giả định, tương quan, cách mô hình hóa sự kiện và các giả định chưa chắc chắn. Chỉ tăng số lần mô phỏng không tự động loại bỏ thành phần này.

Ví dụ, mô phỏng 100.000 lần có thể cho ước lượng tổn thất kỳ vọng ổn định về mặt số học, nhưng nếu tần suất sự cố hoặc phân phối tổn thất đầu vào được ước lượng từ rất ít dữ liệu, kết quả vẫn có bất định lớn. Báo cáo cần nêu cả độ ổn định mô phỏng lẫn độ nhạy với tham số và giả định.

### CI cho trung bình mô phỏng

Nếu các lần mô phỏng độc lập và có phương sai hữu hạn, sai số chuẩn Monte Carlo của trung bình mẫu có thể ước lượng bằng:

\[
SE_{MC}=\frac{s_{sim}}{\sqrt{N}}
\]

Trong đó \(s_{sim}\) là độ lệch chuẩn của các kết quả mô phỏng và \(N\) là số lần mô phỏng. Có thể dùng xấp xỉ phù hợp để tạo khoảng cho trung bình mô phỏng. Nếu các lần chạy không độc lập, chẳng hạn dùng chuỗi MCMC, cần phương pháp tính sai số chuẩn có xét tự tương quan.

### CI cho phân vị tổn thất

Phân vị 95% hoặc 99% thường được dùng để xem xét tổn thất ở phần đuôi phân phối. Ước lượng phân vị cần nhiều mô phỏng hơn so với ước lượng trung bình để đạt độ ổn định tương tự, đặc biệt với phân vị rất cao. Có thể dùng bootstrap hoặc phương pháp thống kê thứ tự để đánh giá bất định của phân vị. Cần kiểm tra số quan sát thực sự nằm ở phần đuôi; chạy nhiều mô phỏng không khắc phục được mô hình đuôi sai.

## 11. Khoảng tin cậy và các chỉ số tổn thất

Một mô hình rủi ro có thể báo cáo nhiều chỉ số. Mỗi chỉ số có thể cần loại khoảng và cách diễn giải khác nhau.

| Chỉ số | Ý nghĩa | Khoảng cần xem xét |
|---|---|---|
| Tần suất sự cố | Số sự kiện kỳ vọng trên đơn vị thời gian/phơi nhiễm | CI cho rate hoặc tham số của mô hình đếm |
| Tổn thất trung bình mỗi sự cố | Mức tổn thất trung bình theo định nghĩa dữ liệu | CI cho mean |
| Tổn thất hằng năm kỳ vọng (Expected Annual Loss) | Tổn thất kỳ vọng trong một năm theo mô hình | CI cho tham số hoặc trung bình dự báo; cần nói rõ nguồn bất định |
| VaR ở mức 95% | Phân vị 95% của phân phối tổn thất trong kỳ | CI cho quantile nếu cần độ bất định của ước lượng; prediction distribution cho tổn thất tương lai |
| Tail Value at Risk / Expected Shortfall | Tổn thất trung bình trong phần đuôi vượt một ngưỡng phân vị theo định nghĩa đã chọn | Khoảng cho đại lượng đuôi, thường cần mô hình hoặc bootstrap phù hợp |
| Xác suất vượt ngưỡng | Khả năng tổn thất vượt một mức đã xác định | CI cho tỷ lệ/xác suất hoặc khoảng tham số của mô hình |

Ví dụ, nếu tổ chức ước lượng Expected Annual Loss là 5 tỷ đồng và CI 95% cho kỳ vọng mô hình là 3,5–7 tỷ đồng, đây không có nghĩa tổn thất thực tế năm tới chắc chắn nằm trong khoảng đó. Nó mô tả độ bất định của ước lượng kỳ vọng theo phương pháp đã dùng. Để mô tả tổng tổn thất thực tế trong năm tới, cần phân phối dự báo hoặc mô phỏng kết quả tương lai.

## 12. Cách đọc và báo cáo khoảng tin cậy

Một báo cáo tốt cần trình bày cả con số, đơn vị, phạm vi, phương pháp và giới hạn. Có thể dùng cấu trúc:

- **Đại lượng:** tham số nào được ước lượng?
- **Ước lượng điểm:** giá trị tính từ dữ liệu.
- **Khoảng:** cận dưới và cận trên.
- **Mức tin cậy:** ví dụ 95%.
- **Dữ liệu:** nguồn, thời gian, phạm vi, kích thước mẫu và cách chọn mẫu.
- **Phương pháp:** Wilson, t-interval, Poisson exact, bootstrap hoặc phương pháp khác.
- **Giả định:** độc lập, phân phối, tính ổn định hoặc mô hình sử dụng.
- **Giới hạn:** thiếu dữ liệu, thiên lệch, ngoại lệ, thay đổi định nghĩa hoặc bất định mô hình.
- **Hàm ý quản trị:** khoảng này ảnh hưởng quyết định nào và cần bổ sung thông tin gì?

Ví dụ cách viết:

> Trong mẫu ngẫu nhiên gồm 200 tài khoản đặc quyền được kiểm tra trong tháng 10, có 12 tài khoản không bật MFA, tương ứng tỷ lệ mẫu 6%. Khoảng tin cậy Wilson 95% được báo cáo cùng tỷ lệ này để phản ánh bất định lấy mẫu. Kết quả chỉ áp dụng cho tổng thể tài khoản thuộc phạm vi lấy mẫu và phụ thuộc vào tính đầy đủ của danh sách tài khoản.

Không nên chỉ đưa biểu đồ hoặc khoảng số mà không ghi đơn vị, thời hạn và định nghĩa. Người đọc cần biết đó là tỷ lệ trên tài khoản, trên hệ thống hay trên giao dịch; tổn thất là chi phí trực tiếp hay tổng chi phí; thời hạn là một quý hay một năm.

## 13. Sử dụng khoảng tin cậy trong quyết định quản trị

Khoảng tin cậy giúp đánh giá mức chắc chắn của ước lượng và mức độ thận trọng cần thiết. Một số cách sử dụng:

- So sánh tỷ lệ vi phạm trước và sau khi triển khai kiểm soát, đồng thời xem xét khoảng của chênh lệch.
- Ước lượng tần suất sự cố để lập kế hoạch nguồn lực SOC hoặc vận hành.
- Đánh giá bất định của tổn thất trung bình để xây dựng ngân sách và kịch bản.
- Xem xét độ bất định của xác suất vượt ngưỡng hoặc phân vị tổn thất.
- Xác định khi nào cần thu thập thêm dữ liệu trước khi đưa ra quyết định khó đảo ngược.
- Trình bày với lãnh đạo phần nào của kết quả được dữ liệu hỗ trợ tốt và phần nào còn bất định.

CI không thay thế đánh giá rủi ro, khẩu vị rủi ro hoặc phán đoán quản trị. Nếu cận trên của một chỉ số vượt ngưỡng chấp nhận, tổ chức có thể cần phân tích kịch bản, kiểm soát tạm thời hoặc dữ liệu bổ sung. Tuy nhiên, không nên tự động dùng cận trên làm mức rủi ro chính thức nếu phương pháp nội bộ chưa quy định cách sử dụng.

Một khoảng rộng có thể là tín hiệu cần cải thiện dữ liệu, phân loại sự kiện hoặc thiết kế kiểm soát. Đôi khi tổ chức nên ưu tiên giảm bất định bằng cách tăng chất lượng giám sát, chuẩn hóa ghi nhận tổn thất hoặc mở rộng phạm vi kiểm kê, thay vì lập tức thay đổi kiểm soát kỹ thuật.

## 14. Tình huống thực hành: ước lượng tỷ lệ tài khoản đặc quyền thiếu MFA

Một tổ chức muốn biết mức độ bao phủ MFA của tài khoản đặc quyền trên nền tảng cloud. Danh mục IAM cho thấy 600 tài khoản, nhưng một số ứng dụng còn tài khoản cục bộ. Nhóm đánh giá xác minh tổng thể trước, sau đó lấy mẫu ngẫu nhiên 200 tài khoản thuộc phạm vi đã xác định. Trong mẫu, 12 tài khoản không đáp ứng yêu cầu MFA.

### Bước 1: Xác định đại lượng

Đại lượng cần ước lượng là tỷ lệ tài khoản đặc quyền thuộc tổng thể đã xác định nhưng không bật MFA tại thời điểm kiểm tra. Đây là tỷ lệ trạng thái, không phải xác suất một tài khoản sẽ bị xâm nhập trong tương lai.

### Bước 2: Xác định mẫu và phương pháp

Tỷ lệ mẫu là 12/200 = 6%. Nhóm dùng khoảng Wilson 95% cho tỷ lệ tổng thể. Việc chọn mẫu phải được thực hiện theo cách phù hợp với tổng thể; nếu tổng thể có phân tầng theo nền tảng hoặc loại tài khoản, thiết kế mẫu cần phản ánh điều đó.

### Bước 3: Kiểm tra giới hạn

Nhóm xác nhận danh sách đã bao gồm tài khoản cloud, tài khoản ứng dụng cục bộ và tài khoản nhà cung cấp trong phạm vi. Nếu còn nguồn tài khoản chưa được kiểm kê, kết quả CI chỉ phản ánh tổng thể đã biết và không bao phủ phần bị bỏ sót. Nhóm cũng kiểm tra cách định nghĩa “đáp ứng MFA” và thời điểm trích xuất trạng thái.

### Bước 4: Diễn giải và hành động

Báo cáo trình bày tỷ lệ mẫu cùng khoảng tin cậy, nguồn dữ liệu, cách chọn mẫu và giới hạn. Control owner xác minh các tài khoản không đáp ứng, xử lý ngoại lệ và lập kế hoạch khắc phục. Risk owner xem xét rủi ro còn lại. Sau khi khắc phục, tổ chức có thể lấy mẫu mới hoặc kiểm tra toàn bộ tổng thể để đánh giá mức cải thiện.

CI ở đây mô tả bất định của tỷ lệ trong tổng thể được lấy mẫu. Nó không cho biết trực tiếp xác suất tài khoản bị tấn công và cũng không thay thế việc đánh giá hiệu quả kiểm soát.

## 15. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách cải thiện |
|---|---|---|
| Diễn giải CI 95% là 95% xác suất tham số nằm trong khoảng theo cách tần suất | Nhầm độ bao phủ dài hạn với xác suất hậu nghiệm | Nêu đúng ý nghĩa của quy trình lấy mẫu và phương pháp |
| Nhầm CI của trung bình với khoảng dự báo của sự cố tương lai | Đánh giá sai phạm vi kết quả có thể xảy ra | Xác định rõ tham số hay quan sát tương lai đang được mô tả |
| Chỉ báo cáo ước lượng điểm | Che khuất độ bất định | Báo cáo CI, kích thước mẫu và giới hạn |
| Cho rằng khoảng hẹp luôn chính xác | Bỏ qua sai lệch và giả định sai | Kiểm tra đại diện, chất lượng dữ liệu và mô hình |
| Tăng mẫu nhưng không xem xét phụ thuộc | Sai số chuẩn bị đánh giá thấp | Dùng phương pháp điều chỉnh theo cụm, thời gian hoặc phụ thuộc |
| Dùng khoảng Wald cho tỷ lệ gần 0 hoặc 1 với mẫu nhỏ | Có thể tạo cận không hợp lý | Cân nhắc Wilson hoặc exact interval |
| Kết luận likelihood bằng 0 khi không quan sát sự cố | Đánh giá thấp rủi ro hiếm | Báo cáo cận trên và giới hạn quan sát |
| Coi nhiều lần Monte Carlo giải quyết mọi bất định | Bỏ qua sai số tham số và sai mô hình | Tách Monte Carlo error, parameter uncertainty và model uncertainty |
| Dùng bootstrap trên dữ liệu không đại diện | Khoảng phản ánh mẫu lệch | Sửa thiết kế dữ liệu và dùng bootstrap phù hợp với cấu trúc |
| Chọn mức tin cậy để có kết quả thuận lợi | Làm sai lệch quyết định | Xác định mức tin cậy theo mục tiêu và chính sách trước khi phân tích |
| Không ghi thời hạn, đơn vị hoặc tổng thể | Không thể so sánh và tái lập | Ghi rõ phạm vi, thời gian, đơn vị và định nghĩa |

## 16. Mẫu ghi nhận khoảng tin cậy

Một hồ sơ định lượng có thể lưu các trường sau:

| Trường | Nội dung cần ghi |
|---|---|
| Risk/metric ID | Mã rủi ro hoặc chỉ số được phân tích |
| Parameter | Tham số cần ước lượng: tỷ lệ, rate, mean, quantile hoặc hệ số |
| Population/scope | Tổng thể, hệ thống, đơn vị và thời gian áp dụng |
| Sample design | Kích thước, cách chọn mẫu, phân tầng/cụm và điều kiện loại trừ |
| Data source | Nguồn, ngày trích xuất, định nghĩa và người chịu trách nhiệm |
| Point estimate | Ước lượng điểm và đơn vị |
| Interval bounds | Cận dưới và cận trên |
| Confidence level | Mức tin cậy đã chọn |
| Method | Wilson, t-interval, Poisson, bootstrap hoặc phương pháp khác |
| Assumptions | Giả định về độc lập, phân phối, tính ổn định và mô hình |
| Data limitations | Thiếu dữ liệu, sai lệch, ngoại lệ và thay đổi định nghĩa |
| Interpretation | Cách diễn giải đúng của khoảng |
| Decision impact | Quyết định quản trị được hỗ trợ và giới hạn sử dụng |
| Reviewer/owner | Người phân tích, người rà soát và owner |
| Review trigger | Điều kiện cần cập nhật hoặc tính lại |

Hồ sơ cần lưu công thức, mã phân tích hoặc cấu hình công cụ đủ để tái lập kết quả khi phù hợp. Nếu dữ liệu chứa thông tin nhạy cảm, cần kiểm soát quyền truy cập và chỉ lưu phần cần thiết.

## Tự kiểm tra

Trước khi sử dụng khoảng tin cậy trong báo cáo rủi ro, hãy tự hỏi:

- Tham số hoặc đại lượng nào đang được ước lượng?
- Tổng thể, phạm vi và thời hạn đã được xác định chưa?
- Thiết kế mẫu có đại diện và phù hợp với cấu trúc dữ liệu không?
- Mức tin cậy được chọn trước khi xem kết quả và có căn cứ không?
- Phương pháp có phù hợp với tỷ lệ, rate, mean hoặc quantile không?
- Các giả định về độc lập, phân phối và tính ổn định có hợp lý không?
- Đã phân biệt confidence interval với prediction interval và credible interval chưa?
- Độ bất định mô phỏng có được tách khỏi bất định tham số và mô hình không?
- Giới hạn dữ liệu, thiên lệch và quan sát bằng 0 có được giải thích không?
- Báo cáo có nêu đơn vị, cận dưới, cận trên, kích thước mẫu và cách diễn giải không?
- Quyết định có xét đến bất định mà không biến CI thành một ngưỡng tự động không?

Nếu chưa thể trả lời, cần ghi rõ giới hạn và bước xác minh. Một khoảng tin cậy chỉ hữu ích khi người đọc hiểu nó mô tả điều gì, dựa trên phương pháp nào và không thể dùng để kết luận điều gì.

## Kết luận

Khoảng tin cậy bổ sung thông tin về độ bất định của một ước lượng từ dữ liệu. Trong phân tích rủi ro định lượng, nó có thể áp dụng cho tỷ lệ, tần suất, trung bình, phân vị và tham số mô hình. Cách xây dựng khoảng phải phù hợp với đại lượng, thiết kế mẫu, chất lượng dữ liệu và giả định thống kê.

Người phân tích cần phân biệt khoảng tin cậy với khoảng dự báo và khoảng credible, đồng thời tách sai số mô phỏng khỏi bất định tham số và bất định mô hình. Báo cáo cần nêu ước lượng điểm, cận dưới, cận trên, mức tin cậy, phạm vi, phương pháp và giới hạn. Khi được diễn giải đúng, khoảng tin cậy giúp lãnh đạo hiểu mức chắc chắn của bằng chứng, nhận diện nhu cầu bổ sung dữ liệu và đưa ra quyết định quản trị rủi ro minh bạch hơn.
