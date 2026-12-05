# Khoảng tin cậy và cách diễn giải đúng

Trong **Computer Science Mathematical Foundations**, dữ liệu thường được thu thập từ một mẫu các lần chạy, yêu cầu, người dùng hoặc phép thử. Ta muốn dùng mẫu để ước lượng một đại lượng của toàn bộ hệ thống, chẳng hạn thời gian phản hồi trung bình, tỷ lệ yêu cầu thất bại hoặc mức biến thiên của tải máy chủ. Một con số ước lượng đơn lẻ chưa cho biết mức độ bất định do chỉ quan sát một mẫu.

**Khoảng tin cậy** (confidence interval, CI) cung cấp một khoảng giá trị hợp lý cho tham số tổng thể cùng với mức tin cậy của phương pháp xây dựng khoảng. Khoảng tin cậy kết hợp ước lượng từ mẫu với sai số chuẩn và một giá trị tới hạn của phân phối lấy mẫu. Cách diễn giải đúng đòi hỏi phân biệt tham số cố định với khoảng ngẫu nhiên, hiểu các giả định của phương pháp và không biến mức tin cậy thành xác suất hậu nghiệm của tham số.

Bài học trình bày ý nghĩa frequentist của mức tin cậy, cách xây dựng khoảng cho trung bình, tỷ lệ, chênh lệch và phương sai, đồng thời giới thiệu bootstrap, chọn cỡ mẫu, khoảng đồng thời và các lỗi diễn giải thường gặp.

## 1. Tham số tổng thể và ước lượng từ mẫu

**Tổng thể** (population) là toàn bộ đối tượng hoặc quá trình mà ta muốn kết luận. **Mẫu** (sample) là tập quan sát được lấy từ tổng thể theo một cơ chế lấy mẫu.

Một **tham số tổng thể** (population parameter) là đại lượng cố định mô tả tổng thể, ví dụ:

- \(\mu\): trung bình tổng thể.
- \(\sigma^2\): phương sai tổng thể.
- \(p\): tỷ lệ tổng thể có một đặc điểm.
- \(\mu_1-\mu_2\): chênh lệch giữa hai trung bình tổng thể.

Tham số thường chưa biết. Ta dùng một **thống kê mẫu** (sample statistic) làm ước lượng:

- \(\bar X\) ước lượng \(\mu\).
- \(S^2\) ước lượng \(\sigma^2\).
- \(\hat p\) ước lượng \(p\).

Vì mẫu có tính ngẫu nhiên, thống kê mẫu thay đổi giữa các lần lấy mẫu. Do đó, ước lượng từ một mẫu cũng thay đổi và có sai số lấy mẫu.

## 2. Khoảng tin cậy là gì?

Một khoảng tin cậy có dạng:

\[
\boxed{[L(X_1,\ldots,X_n),\ U(X_1,\ldots,X_n)]}
\]

trong đó hai đầu mút được tính từ dữ liệu mẫu. Trước khi lấy mẫu, hai đầu mút là các biến ngẫu nhiên. Sau khi quan sát dữ liệu, chúng trở thành hai con số cụ thể.

Với mức tin cậy \(1-\alpha\), một phương pháp xây dựng khoảng có **độ bao phủ** (coverage probability) bằng \(1-\alpha\) nếu qua nhiều lần lấy mẫu lặp lại theo đúng mô hình:

\[
P_\theta\bigl(L(X)\leq\theta\leq U(X)\bigr)=1-\alpha.
\]

Ở đây \(\theta\) là tham số tổng thể cố định. Xác suất nằm trên các mẫu có thể thu được, còn tham số không thay đổi giữa các lần lấy mẫu.

Ví dụ, một phương pháp tạo khoảng tin cậy 95% có nghĩa là nếu lặp lại quy trình lấy mẫu và dựng khoảng rất nhiều lần trong cùng điều kiện, xấp xỉ 95% các khoảng thu được sẽ chứa tham số thật.

## 3. Diễn giải đúng mức tin cậy 95%

Giả sử từ một mẫu, ta tính được khoảng tin cậy 95% cho thời gian phản hồi trung bình là:

\[
[120,\ 145]\text{ ms}.
\]

Cách diễn giải frequentist chính xác là: **phương pháp đã dùng có độ bao phủ 95% trong các lần lặp lấy mẫu theo những giả định của mô hình**. Khoảng cụ thể \([120,145]\) ms là kết quả đã quan sát.

Không nên diễn giải rằng sau khi đã quan sát dữ liệu, xác suất tham số cố định nằm trong chính khoảng này bằng 95%. Trong cách tiếp cận frequentist, tham số là cố định; khoảng mới là đại lượng ngẫu nhiên trước khi lấy mẫu.

Trong giao tiếp thực tế, người ta thường nói “ta tin cậy 95% rằng tham số nằm trong khoảng”. Cách nói này là lối diễn đạt ngắn gọn cho độ bao phủ của phương pháp, không phải xác suất hậu nghiệm của tham số.

Mức tin cậy 95% cũng không có nghĩa:

- 95% dữ liệu quan sát nằm trong khoảng.
- 95% các quan sát tương lai sẽ nằm trong khoảng.
- 95% tham số của tổng thể nằm trong khoảng.
- Khoảng chứa 95% tổng thể.

Các mục tiêu trên cần những khái niệm khác như khoảng dự đoán hoặc khoảng dung sai.

## 4. Mức tin cậy, mức ý nghĩa và giá trị tới hạn

Mức tin cậy thường ký hiệu \(1-\alpha\), trong đó \(\alpha\) là xác suất không bao phủ mục tiêu trong các lần lặp lấy mẫu.

| Mức tin cậy | \(\alpha\) | Phần xác suất ở mỗi đuôi với khoảng hai phía |
|---:|---:|---:|
| 90% | 0.10 | 0.05 |
| 95% | 0.05 | 0.025 |
| 99% | 0.01 | 0.005 |

Với khoảng hai phía cân bằng (equal-tailed), ta chia \(\alpha\) đều cho hai đuôi của phân phối tham chiếu. **Giá trị tới hạn** (critical value) \(z_{1-\alpha/2}\) hoặc \(t_{1-\alpha/2,\nu}\) xác định độ rộng của khoảng.

Mức tin cậy càng cao thì giá trị tới hạn thường càng lớn, nên khoảng rộng hơn nếu mọi yếu tố khác giữ nguyên. Đổi lại, phương pháp có mục tiêu bao phủ tham số trong tỷ lệ lần lặp cao hơn.

## 5. Ước lượng điểm, sai số chuẩn và biên sai số

Một khoảng tin cậy thường có cấu trúc:

\[
\boxed{
\text{ước lượng điểm}
\ \pm\
\text{giá trị tới hạn}\times\text{sai số chuẩn}
}.
\]

**Sai số chuẩn** (standard error, SE) là độ lệch chuẩn của phân phối lấy mẫu của một thống kê. Nó đo mức biến thiên của ước lượng giữa các mẫu, không phải độ lệch chuẩn của các quan sát riêng lẻ.

**Biên sai số** (margin of error, ME) là nửa độ rộng của khoảng đối xứng:

\[
ME=\text{giá trị tới hạn}\times SE.
\]

Với khoảng dạng \([\hat\theta-ME,\hat\theta+ME]\), độ rộng toàn khoảng bằng \(2ME\).

Các yếu tố thường làm sai số chuẩn nhỏ hơn:

- Tăng cỡ mẫu, nếu các quan sát độc lập và cơ chế lấy mẫu phù hợp.
- Giảm độ biến thiên của tổng thể.
- Dùng thiết kế lấy mẫu hiệu quả hơn.

Cỡ mẫu tăng thường làm khoảng hẹp hơn, nhưng không tự sửa được sai lệch do lấy mẫu không đại diện, dữ liệu thiếu có hệ thống hoặc đo lường sai.

## 6. Khoảng tin cậy cho trung bình khi biết độ lệch chuẩn tổng thể

Giả sử \(X_1,\ldots,X_n\) là mẫu độc lập từ tổng thể có trung bình \(\mu\), độ lệch chuẩn tổng thể \(\sigma\) đã biết. Nếu tổng thể chuẩn, hoặc xấp xỉ chuẩn của trung bình mẫu đủ tốt, khoảng tin cậy hai phía mức \(1-\alpha\) là:

\[
\boxed{
\bar x
\pm
z_{1-\alpha/2}\frac{\sigma}{\sqrt n}
}.
\]

Trong đó:

- \(\bar x\) là trung bình mẫu.
- \(\sigma/\sqrt n\) là sai số chuẩn của trung bình mẫu.
- \(z_{1-\alpha/2}\) là phân vị của phân phối chuẩn tắc.

Với mức tin cậy 95%, \(z_{0.975}\approx1.96\).

Trường hợp biết chính xác \(\sigma\) không phổ biến trong thực tế. Công thức này quan trọng về mặt lý thuyết và thường là cơ sở để hiểu các công thức khác.

## 7. Khoảng tin cậy cho trung bình khi chưa biết độ lệch chuẩn

Thông thường, \(\sigma\) chưa biết và được thay bằng độ lệch chuẩn mẫu \(s\). Nếu mẫu lấy từ tổng thể chuẩn, ta dùng phân phối Student:

\[
\boxed{
\bar x
\pm
t_{1-\alpha/2,\ n-1}
\frac{s}{\sqrt n}
}.
\]

Số bậc tự do là \(n-1\). Phân phối \(t\) có đuôi dày hơn phân phối chuẩn, phản ánh thêm bất định do phải ước lượng \(\sigma\) từ mẫu.

Với mẫu lớn, phân vị \(t\) tiến gần phân vị chuẩn. Với mẫu nhỏ, dùng phân phối \(t\) thay vì tự động dùng 1.96.

Công thức \(t\) cho khoảng tin cậy trung bình là chính xác nếu các quan sát độc lập từ tổng thể chuẩn. Khi tổng thể không chuẩn, mẫu đủ lớn và không có vấn đề nghiêm trọng như đuôi quá nặng hoặc ngoại lệ chi phối thì xấp xỉ có thể hữu ích; cần xem xét dữ liệu và thiết kế lấy mẫu.

## 8. Ví dụ tính khoảng tin cậy cho thời gian phản hồi

Một nhóm đo thời gian phản hồi của 25 lần chạy độc lập. Trung bình mẫu là 72 ms và độ lệch chuẩn mẫu là 10 ms. Ta muốn tính khoảng tin cậy 95% cho trung bình tổng thể.

Ta có:

\[
n=25,\qquad \bar x=72,\qquad s=10.
\]

Sai số chuẩn:

\[
SE=\frac{s}{\sqrt n}=\frac{10}{5}=2\text{ ms}.
\]

Với 24 bậc tự do:

\[
t_{0.975,24}\approx2.064.
\]

Biên sai số:

\[
ME=2.064\times2=4.128\text{ ms}.
\]

Khoảng tin cậy:

\[
\begin{aligned}
72\pm4.128
&=[67.872,\ 76.128]\\
&\approx[67.87,\ 76.13]\text{ ms}.
\end{aligned}
\]

Theo phương pháp \(t\) và các giả định phù hợp, đây là khoảng tin cậy 95% cho thời gian phản hồi trung bình. Khoảng này ước lượng trung bình tổng thể, không mô tả nơi chứa 95% thời gian phản hồi của từng lần chạy.

## 9. Khoảng tin cậy cho tỷ lệ tổng thể

Giả sử mỗi quan sát là một kết quả nhị phân: thành công/thất bại, lỗi/không lỗi hoặc có/không có một đặc điểm; mẫu được lấy theo cơ chế phù hợp với mô hình nhị thức, thường là các quan sát độc lập với cùng xác suất thành công. Gọi \(p\) là tỷ lệ tổng thể và:

\[
\hat p=\frac{x}{n}
\]

là tỷ lệ mẫu, với \(x\) số lần thành công trong \(n\) quan sát.

Một công thức đơn giản là khoảng Wald:

\[
\hat p\pm
z_{1-\alpha/2}
\sqrt{\frac{\hat p(1-\hat p)}{n}}.
\]

Tuy nhiên, khoảng Wald có thể hoạt động kém khi cỡ mẫu nhỏ hoặc tỷ lệ gần 0 hay 1; đôi khi nó cho đầu mút ngoài đoạn \([0,1]\). Vì vậy, trong thực hành nên ưu tiên phương pháp có tính chất tốt hơn, chẳng hạn khoảng Wilson.

### Khoảng Wilson

Đặt \(z=z_{1-\alpha/2}\). Tâm khoảng Wilson là:

\[
C=
\frac{
\hat p+\frac{z^2}{2n}
}{
1+\frac{z^2}{n}
}.
\]

Nửa độ rộng là:

\[
H=
\frac{z}{
1+\frac{z^2}{n}
}
\sqrt{
\frac{\hat p(1-\hat p)}{n}
+\frac{z^2}{4n^2}
}.
\]

Khoảng Wilson:

\[
\boxed{[C-H,\ C+H]}.
\]

Cách xây dựng này thường cho kết quả ổn định hơn Wald, đặc biệt với tỷ lệ nhỏ hoặc lớn và cỡ mẫu vừa phải.

### Ví dụ

Trong 200 yêu cầu được lấy mẫu, có 24 yêu cầu thất bại:

\[
\hat p=\frac{24}{200}=0.12.
\]

Với mức tin cậy 95%, \(z\approx1.96\). Thay vào công thức Wilson, ta được khoảng xấp xỉ:

\[
[0.082,\ 0.172].
\]

Có thể báo cáo tỷ lệ thất bại ước lượng là 12%, với khoảng tin cậy Wilson 95% xấp xỉ từ 8.2% đến 17.2%. Khoảng phản ánh bất định lấy mẫu về tỷ lệ tổng thể, không phải tỷ lệ lỗi của 95% các yêu cầu.

## 10. Khoảng tin cậy cho chênh lệch hai trung bình độc lập

Khi so sánh hai cấu hình hệ thống, ta thường muốn ước lượng:

\[
\mu_1-\mu_2.
\]

Ví dụ, \(\mu_1\) và \(\mu_2\) có thể là thời gian phản hồi trung bình của hai phiên bản dịch vụ. Với hai mẫu độc lập, không nhất thiết có phương sai bằng nhau, khoảng Welch với bậc tự do xấp xỉ là lựa chọn phổ biến:

\[
\boxed{
(\bar x_1-\bar x_2)
\pm
t_{1-\alpha/2,\nu}
\sqrt{\frac{s_1^2}{n_1}+\frac{s_2^2}{n_2}}
}.
\]

Bậc tự do xấp xỉ theo công thức Welch–Satterthwaite. Đặt:

\[
a=\frac{s_1^2}{n_1},\qquad b=\frac{s_2^2}{n_2},
\]

thì:

\[
\nu\approx
\frac{(a+b)^2}{
\frac{a^2}{n_1-1}+\frac{b^2}{n_2-1}
}.
\]

Nếu khoảng cho \(\mu_1-\mu_2\) chứa 0, dữ liệu chưa cho thấy một chênh lệch rõ ràng ở mức tương ứng theo phương pháp này. Điều đó không chứng minh hai cấu hình tương đương; muốn kết luận tương đương cần thiết kế kiểm định tương đương và biên tương đương được xác định trước.

## 11. Khoảng tin cậy cho dữ liệu ghép cặp

Nếu mỗi đối tượng được đo hai lần hoặc hai phương pháp được áp dụng trên cùng đơn vị, hai mẫu không độc lập. Ta phân tích các **hiệu ghép cặp**:

\[
D_i=X_i-Y_i.
\]

Tính trung bình hiệu \(\bar d\) và độ lệch chuẩn của hiệu \(s_d\). Nếu các hiệu độc lập và phân phối chuẩn, hoặc cỡ mẫu đủ lớn để xấp xỉ phù hợp, khoảng tin cậy cho trung bình hiệu là:

\[
\boxed{
\bar d\pm
t_{1-\alpha/2,n-1}\frac{s_d}{\sqrt n}
}.
\]

Ví dụ, đo cùng một tập yêu cầu trước và sau tối ưu hóa giúp loại bỏ một phần biến thiên giữa các yêu cầu. Dùng công thức hai mẫu độc lập trong trường hợp ghép cặp sẽ bỏ qua cấu trúc phụ thuộc và có thể làm sai sai số chuẩn.

Cần xác định thiết kế trước khi chọn công thức: hai nhóm độc lập hay hai phép đo trên cùng đơn vị.

## 12. Khoảng tin cậy cho phương sai

Nếu mẫu độc lập từ tổng thể chuẩn, ta có:

\[
\frac{(n-1)S^2}{\sigma^2}
\sim\chi^2_{n-1}.
\]

Gọi \(\chi^2_{q,\nu}\) là phân vị mức \(q\) của phân phối chi bình phương với \(\nu\) bậc tự do. Khoảng tin cậy \(1-\alpha\) cho phương sai tổng thể là:

\[
\boxed{
\left[
\frac{(n-1)s^2}{\chi^2_{1-\alpha/2,n-1}},
\quad
\frac{(n-1)s^2}{\chi^2_{\alpha/2,n-1}}
\right]
}.
\]

Khoảng này thường không đối xứng quanh \(s^2\). Nó dựa mạnh vào giả định tổng thể chuẩn; nếu dữ liệu có đuôi nặng hoặc lệch nhiều, khoảng chi bình phương có thể không đáng tin cậy.

Nếu muốn khoảng cho độ lệch chuẩn \(\sigma\), lấy căn bậc hai của cả hai đầu mút vì căn bậc hai là hàm tăng trên các số không âm.

## 13. Khoảng tin cậy bootstrap

Khi công thức lý thuyết khó áp dụng hoặc thống kê cần ước lượng có phân phối lấy mẫu phức tạp, có thể dùng **bootstrap**.

Quy trình bootstrap cơ bản:

1. Có mẫu ban đầu gồm \(n\) quan sát.
2. Lấy ngẫu nhiên \(n\) quan sát có hoàn lại từ mẫu ban đầu để tạo một mẫu bootstrap.
3. Tính thống kê cần quan tâm trên mẫu bootstrap.
4. Lặp lại nhiều lần, thu được phân phối bootstrap của thống kê.
5. Dùng các phân vị phù hợp, chẳng hạn \(\alpha/2\) và \(1-\alpha/2\), làm đầu mút của khoảng percentile bootstrap.

Nếu có \(B\) lần lặp, ta thu được \(B\) giá trị thống kê bootstrap. \(B\) đủ lớn giúp các phân vị mô phỏng ổn định hơn, nhưng không sửa được mẫu gốc không đại diện hoặc thiết kế lấy mẫu sai.

Các biến thể như BCa (bias-corrected and accelerated) điều chỉnh độ lệch (bias) và hệ số gia tốc (acceleration) của phân phối bootstrap. Bootstrap cần được thiết kế phù hợp với dữ liệu: dữ liệu theo thời gian, theo cụm hoặc ghép cặp cần cách lấy mẫu lại giữ nguyên cấu trúc phụ thuộc.

## 14. Độ rộng khoảng và chọn cỡ mẫu

Với khoảng tin cậy cho trung bình khi biết \(\sigma\), biên sai số là:

\[
E=z_{1-\alpha/2}\frac{\sigma}{\sqrt n}.
\]

Nếu muốn biên sai số không vượt \(E\), cỡ mẫu gần đúng cần có là:

\[
\boxed{
n\geq
\left(\frac{z_{1-\alpha/2}\sigma}{E}\right)^2
}.
\]

Sau khi tính, làm tròn lên số nguyên tiếp theo. Nếu \(\sigma\) chưa biết, có thể dùng ước lượng từ nghiên cứu thí điểm hoặc dữ liệu trước đó, đồng thời xem đây là cỡ mẫu lập kế hoạch chứ không phải bảo đảm tuyệt đối.

Với tỷ lệ, công thức lập kế hoạch thường dùng là:

\[
n\geq
\frac{z_{1-\alpha/2}^2p(1-p)}{E^2}.
\]

Nếu chưa có ước lượng \(p\), chọn \(p=0.5\) cho giá trị \(p(1-p)\) lớn nhất, tạo cỡ mẫu bảo thủ trong công thức này.

Ba xu hướng cần nhớ:

- Mức tin cậy cao hơn làm khoảng rộng hơn khi cỡ mẫu giữ nguyên.
- Biên sai số mục tiêu nhỏ hơn đòi hỏi cỡ mẫu lớn hơn.
- Độ biến thiên tổng thể lớn hơn đòi hỏi cỡ mẫu lớn hơn.

## 15. Giả định và chất lượng dữ liệu

Một khoảng tin cậy chỉ có ý nghĩa khi phương pháp phù hợp với cách dữ liệu được tạo ra. Cần kiểm tra:

- **Lấy mẫu:** mẫu có đại diện cho tổng thể mục tiêu không?
- **Độc lập:** các quan sát có thực sự độc lập, hay cùng người dùng, máy chủ, phiên hoặc cụm?
- **Phân phối:** công thức có yêu cầu tổng thể chuẩn hoặc xấp xỉ chuẩn không?
- **Ngoại lệ:** một vài giá trị cực đoan có chi phối trung bình và sai số chuẩn không?
- **Đo lường:** đơn vị, đồng hồ, logging và cách xác định sự kiện có nhất quán không?
- **Dữ liệu thiếu:** quan sát bị thiếu có liên quan đến giá trị đang đo không?
- **Thiết kế:** có dừng thu thập dữ liệu ngay khi kết quả đạt ngưỡng mong muốn không?

Khoảng tin cậy lượng hóa bất định theo mô hình lấy mẫu. Nó không tự động tính được sai lệch hệ thống, lỗi cảm biến, thiên lệch chọn mẫu hoặc thay đổi môi trường sau khi thu thập.

## 16. Khoảng tin cậy, khoảng dự đoán và khoảng dung sai

Ba loại khoảng trả lời ba câu hỏi khác nhau.

| Loại khoảng | Câu hỏi được trả lời |
|---|---|
| Khoảng tin cậy (confidence interval) | Tham số tổng thể có thể nằm trong khoảng nào theo phương pháp có độ bao phủ đã chọn? |
| Khoảng dự đoán (prediction interval) | Một quan sát tương lai riêng lẻ có thể nằm trong khoảng nào? |
| Khoảng dung sai (tolerance interval) | Khoảng nào chứa ít nhất một tỷ lệ xác định của tổng thể với mức tin cậy đã chọn? |

Khoảng dự đoán thường rộng hơn khoảng tin cậy cho trung bình vì nó phải tính cả bất định của trung bình và biến thiên của một quan sát riêng lẻ.

Ví dụ, khoảng tin cậy cho thời gian phản hồi trung bình không phải khoảng chứa 95% thời gian phản hồi của từng yêu cầu. Nếu câu hỏi là “95% yêu cầu tiếp theo có thời gian phản hồi nằm ở đâu?”, ta cần khoảng dự đoán hoặc mô hình phân vị phù hợp.

## 17. Khoảng tin cậy và khoảng tin cậy Bayes

Trong suy luận Bayes, **khoảng tin cậy hậu nghiệm** (credible interval) được xây dựng từ phân phối hậu nghiệm của tham số sau khi kết hợp dữ liệu với prior.

Một khoảng credible 95% có thể được diễn giải trực tiếp theo phân phối hậu nghiệm: xác suất hậu nghiệm tham số nằm trong khoảng bằng 95%, theo mô hình và prior đã chọn.

Điều này khác với khoảng tin cậy frequentist 95%, vốn được xác định bằng tính chất bao phủ qua các lần lấy mẫu lặp lại. Hai loại khoảng có thể cho kết quả số gần nhau trong một số bài toán, nhưng cách diễn giải và giả định nền tảng khác nhau.

Khi báo cáo, cần ghi rõ đang dùng phương pháp frequentist hay Bayesian.

## 18. Nhiều khoảng tin cậy và vấn đề so sánh đồng thời

Nếu ta tạo một khoảng tin cậy 95% cho một tham số đã xác định trước, mức 95% mô tả độ bao phủ của thủ tục đó. Nhưng nếu tạo rất nhiều khoảng cùng lúc, xác suất tất cả cùng chứa tham số tương ứng có thể thấp hơn 95%.

Ví dụ, kiểm tra 20 chỉ số hiệu năng và lập 20 khoảng 95% riêng lẻ không bảo đảm rằng cả 20 tham số đều được bao phủ đồng thời ở mức 95%.

Một cách điều chỉnh đơn giản là **Bonferroni**. Với \(m\) khoảng và mức sai số toàn cục \(\alpha\), xây dựng từng khoảng ở mức:

\[
1-\frac{\alpha}{m}.
\]

Theo bất đẳng thức hợp, xác suất có ít nhất một khoảng không bao phủ không vượt quá tổng các xác suất không bao phủ riêng lẻ, nên độ bao phủ đồng thời ít nhất là \(1-\alpha\). Bonferroni dễ dùng nhưng có thể bảo thủ; các phương pháp khác có thể hiệu quả hơn khi có cấu trúc phụ thuộc hoặc nhiều giả thuyết.

## 19. Cách báo cáo một khoảng tin cậy

Một báo cáo rõ ràng nên nêu:

1. Tham số cần ước lượng và đơn vị.
2. Ước lượng điểm.
3. Khoảng tin cậy và mức tin cậy.
4. Phương pháp xây dựng khoảng.
5. Cỡ mẫu và thiết kế lấy mẫu.
6. Các giả định quan trọng hoặc giới hạn dữ liệu.

Ví dụ:

> Trên 25 lần chạy độc lập, thời gian phản hồi trung bình mẫu là 72 ms. Khoảng tin cậy 95% theo phân phối Student cho trung bình tổng thể là [67.87, 76.13] ms (n = 25, df = 24). Khoảng giả định các lần chạy độc lập và phân phối thời gian đủ gần chuẩn để phương pháp t phù hợp.

Cách báo cáo này cho biết cả kết quả lẫn điều kiện để người đọc đánh giá. Không nên chỉ viết “kết quả có ý nghĩa 95%” mà bỏ qua tham số, đơn vị, phương pháp và cỡ mẫu.

## 20. Những lỗi thường gặp

| Lỗi | Cách hiểu đúng |
|---|---|
| Nói xác suất tham số cố định nằm trong khoảng đã tính là 95% | Frequentist 95% nói về độ bao phủ của quy trình qua các lần lấy mẫu lặp lại. |
| Nghĩ 95% dữ liệu nằm trong khoảng tin cậy | Khoảng tin cậy thường nhắm đến tham số, ví dụ trung bình hoặc tỷ lệ. |
| Dùng khoảng tin cậy trung bình để dự đoán quan sát tiếp theo | Dùng khoảng dự đoán cho quan sát tương lai riêng lẻ. |
| Dùng z khi chưa biết độ lệch chuẩn và mẫu nhỏ | Thường dùng khoảng t với \(s\) và \(n-1\) bậc tự do khi giả định chuẩn phù hợp. |
| Dùng công thức hai mẫu độc lập cho dữ liệu ghép cặp | Phân tích hiệu trong từng cặp. |
| Dùng khoảng Wald cho tỷ lệ trong mọi trường hợp | Wilson thường ổn định hơn, nhất là với tỷ lệ gần 0 hoặc 1. |
| Cho rằng khoảng hẹp luôn có nghĩa dữ liệu tốt | Khoảng hẹp không khắc phục thiên lệch, lỗi đo lường hoặc mẫu không đại diện. |
| Kết luận hai nhóm bằng nhau vì khoảng chênh lệch chứa 0 | Chưa thấy chênh lệch rõ không đồng nghĩa đã chứng minh tương đương. |
| Tạo nhiều khoảng 95% rồi nói tất cả được bảo đảm 95% đồng thời | Cần điều chỉnh hoặc phương pháp khoảng đồng thời. |
| Xem bootstrap là cách sửa mọi vấn đề dữ liệu | Bootstrap vẫn phụ thuộc chất lượng mẫu và cách lấy mẫu lại. |
| Chọn cỡ mẫu sau khi xem kết quả nhiều lần mà không điều chỉnh | Quy trình dừng và xem dữ liệu tuần tự có thể làm sai độ bao phủ danh nghĩa. |

## 21. Tự kiểm tra

**Câu 1.** Khoảng tin cậy 95% frequentist được diễn giải như thế nào?

**Gợi ý:** Trong các lần lặp lấy mẫu theo mô hình, khoảng được dựng bằng phương pháp đó chứa tham số thật khoảng 95% số lần.

**Câu 2.** Tham số tổng thể có thay đổi giữa các lần lấy mẫu trong diễn giải frequentist không?

**Gợi ý:** Không. Tham số cố định; đầu mút khoảng thay đổi theo mẫu.

**Câu 3.** Sai số chuẩn khác độ lệch chuẩn mẫu như thế nào?

**Gợi ý:** Độ lệch chuẩn mẫu mô tả độ phân tán quan sát; sai số chuẩn mô tả độ phân tán của thống kê qua các mẫu.

**Câu 4.** Khi chưa biết độ lệch chuẩn tổng thể và mẫu lấy từ tổng thể chuẩn, dùng phân phối nào cho khoảng trung bình?

**Gợi ý:** Phân phối Student với \(n-1\) bậc tự do.

**Câu 5.** Vì sao khoảng Wilson thường được ưu tiên hơn Wald cho tỷ lệ?

**Gợi ý:** Wald có thể có độ bao phủ kém hoặc đầu mút ngoài [0,1], nhất là khi tỷ lệ gần 0 hoặc 1.

**Câu 6.** Khi so sánh trước và sau trên cùng một tập đối tượng, nên phân tích dữ liệu thế nào?

**Gợi ý:** Tính hiệu trong từng cặp rồi lập khoảng cho trung bình của các hiệu.

**Câu 7.** Khoảng tin cậy khác khoảng dự đoán ở đâu?

**Gợi ý:** Một khoảng nhắm đến tham số tổng thể; khoảng kia nhắm đến một quan sát tương lai riêng lẻ.

**Câu 8.** Nếu tạo 20 khoảng riêng lẻ 95%, có thể khẳng định tất cả cùng bao phủ ở mức 95% không?

**Gợi ý:** Không. Cần phương pháp điều chỉnh đồng thời, chẳng hạn Bonferroni.

**Câu 9.** Khoảng tin cậy hẹp có loại bỏ được sai lệch chọn mẫu không?

**Gợi ý:** Không. Độ rộng phản ánh bất định theo mô hình, không tự phát hiện mọi sai lệch hệ thống.

## 22. Kết nối với các chủ đề tiếp theo

Khoảng tin cậy chuyển một ước lượng điểm thành mô tả có định lượng về bất định lấy mẫu. Muốn dùng đúng, cần hiểu phân phối lấy mẫu, sai số chuẩn, giá trị tới hạn và các giả định của thiết kế. Việc chọn công thức phụ thuộc tham số cần ước lượng, loại dữ liệu và quan hệ giữa các quan sát.

Trong khoa học máy tính, khoảng tin cậy giúp báo cáo hiệu năng hệ thống, tỷ lệ lỗi, chênh lệch giữa các phiên bản và độ biến thiên của thuật toán ngẫu nhiên. Hãy báo cáo rõ tham số, cỡ mẫu, phương pháp và mức tin cậy; đồng thời phân biệt độ bất định lấy mẫu với sai lệch dữ liệu và với dự đoán cho một quan sát tương lai.
