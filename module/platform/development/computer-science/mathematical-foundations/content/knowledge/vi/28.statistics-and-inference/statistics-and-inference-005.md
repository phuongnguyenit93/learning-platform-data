# Sai số chuẩn và sự khác biệt với độ lệch chuẩn

## 1. Hai câu hỏi thống kê khác nhau

Khi đo thời gian phản hồi của một dịch vụ, các yêu cầu riêng lẻ thường không có cùng thời gian xử lý. Độ lệch chuẩn mô tả mức phân tán của thời gian phản hồi giữa các yêu cầu. Nhưng nếu lấy nhiều mẫu yêu cầu và tính trung bình cho mỗi mẫu, các giá trị trung bình mẫu cũng thay đổi từ mẫu này sang mẫu khác. **Sai số chuẩn** mô tả mức biến động của một thống kê như trung bình mẫu qua các lần lấy mẫu lặp lại.

Hai đại lượng có liên hệ nhưng trả lời hai câu hỏi khác nhau:

- **Độ lệch chuẩn (standard deviation, SD)** mô tả độ phân tán của các giá trị dữ liệu hoặc của một biến ngẫu nhiên quanh kỳ vọng.
- **Sai số chuẩn (standard error, SE)** là độ lệch chuẩn của phân phối lấy mẫu của một thống kê ước lượng, chẳng hạn trung bình mẫu hoặc tỷ lệ mẫu.

SD nói về biến thiên của dữ liệu. SE nói về độ không chắc chắn do lấy mẫu của thống kê đang dùng để ước lượng một đại lượng tổng thể.

## 2. Phân phối lấy mẫu và định nghĩa sai số chuẩn

### 2.1. Thống kê là một biến ngẫu nhiên

Giả sử tổng thể có một phân phối xác suất cố định. Ta lấy mẫu ngẫu nhiên, rồi tính một đại lượng từ mẫu, ví dụ trung bình:

\[
\overline X=\frac{X_1+\cdots+X_n}{n}.
\]

Vì các quan sát \(X_1,\ldots,X_n\) là ngẫu nhiên, trung bình mẫu \(\overline X\) cũng là một biến ngẫu nhiên. Nếu lặp lại quy trình lấy mẫu nhiều lần với cùng kích thước \(n\), ta thu được nhiều giá trị trung bình mẫu khác nhau.

Phân phối của thống kê qua tất cả các mẫu có thể lấy theo thiết kế lấy mẫu được gọi là **phân phối lấy mẫu** (*sampling distribution*). Phân phối này cho biết thống kê thay đổi ra sao từ mẫu này sang mẫu khác.

### 2.2. Định nghĩa

Với một thống kê ước lượng \(\widehat\theta\), sai số chuẩn của nó là độ lệch chuẩn trong phân phối lấy mẫu:

\[
\boxed{\operatorname{SE}(\widehat\theta)
=\sqrt{\operatorname{Var}(\widehat\theta)}.}
\]

Định nghĩa này áp dụng cho nhiều thống kê khác nhau. Sai số chuẩn luôn gắn với một thống kê cụ thể và một mô hình hoặc thiết kế lấy mẫu cụ thể. Vì vậy, nói “sai số chuẩn bằng 2” mà không cho biết sai số chuẩn của thống kê nào thường là chưa đủ thông tin.

Trong thực tế, phương sai tổng thể thường chưa biết. Ta dùng dữ liệu mẫu để ước lượng sai số chuẩn; giá trị tính được là **sai số chuẩn ước lượng**.

## 3. Sai số chuẩn của trung bình mẫu

### 3.1. Công thức khi phương sai tổng thể đã biết

Giả sử \(X_1,\ldots,X_n\) độc lập, cùng phân phối, có

\[
E[X_i]=\mu,\qquad \operatorname{Var}(X_i)=\sigma^2<\infty.
\]

Trung bình mẫu là

\[
\overline X=\frac1n\sum_{i=1}^{n}X_i.
\]

Theo tính tuyến tính của kỳ vọng:

\[
E[\overline X]
=\frac1n\sum_{i=1}^{n}E[X_i]
=\mu.
\]

Vì các quan sát độc lập, phương sai của tổng bằng tổng phương sai:

\[
\begin{aligned}
\operatorname{Var}(\overline X)
&=\operatorname{Var}\left(\frac1n\sum_{i=1}^{n}X_i\right)\\
&=\frac1{n^2}\sum_{i=1}^{n}\operatorname{Var}(X_i)\\
&=\frac{n\sigma^2}{n^2}\\
&=\frac{\sigma^2}{n}.
\end{aligned}
\]

Do đó sai số chuẩn của trung bình mẫu là

\[
\boxed{\operatorname{SE}(\overline X)=\frac{\sigma}{\sqrt n}.}
\]

Ở đây \(\sigma\) là độ lệch chuẩn của tổng thể, còn \(n\) là kích thước mẫu. Công thức cho thấy trung bình mẫu ít biến động hơn từng quan sát riêng lẻ khi \(n\) tăng.

### 3.2. Ước lượng sai số chuẩn khi chưa biết độ lệch chuẩn tổng thể

Thông thường ta không biết \(\sigma\), nên thay nó bằng độ lệch chuẩn mẫu:

\[
s=\sqrt{\frac{1}{n-1}\sum_{i=1}^{n}(X_i-\overline X)^2}.
\]

Sai số chuẩn ước lượng của trung bình mẫu là

\[
\boxed{\widehat{\operatorname{SE}}(\overline X)=\frac{s}{\sqrt n}.}
\]

Đây là công thức thường gặp trong báo cáo thống kê. Cần nhớ \(s\) đo độ phân tán của các quan sát trong mẫu; \(s/\sqrt n\) ước lượng độ phân tán của trung bình mẫu qua các lần lấy mẫu.

### 3.3. Ví dụ: thời gian phản hồi

Một nhóm kiểm thử lấy mẫu 25 yêu cầu độc lập từ một dịch vụ. Thời gian phản hồi trong mẫu có độ lệch chuẩn \(s=10\) ms. Sai số chuẩn ước lượng của trung bình mẫu là

\[
\widehat{\operatorname{SE}}(\overline X)
=\frac{10}{\sqrt{25}}
=\frac{10}{5}
=2\text{ ms}.
\]

Diễn giải: nếu lặp lại quy trình lấy mẫu 25 yêu cầu nhiều lần trong cùng điều kiện, các trung bình mẫu có độ lệch chuẩn xấp xỉ 2 ms theo ước lượng này. Điều đó không có nghĩa mỗi yêu cầu chỉ lệch khỏi trung bình 2 ms; độ lệch chuẩn của dữ liệu mẫu vẫn là 10 ms.

## 4. Vì sao sai số chuẩn giảm khi kích thước mẫu tăng?

Với các quan sát độc lập cùng phương sai \(\sigma^2\):

\[
\operatorname{SE}(\overline X)=\frac{\sigma}{\sqrt n}.
\]

Độ lệch chuẩn tổng thể \(\sigma\) được giữ cố định, nên sai số chuẩn giảm theo căn bậc hai của kích thước mẫu.

| Kích thước mẫu \(n\) | Sai số chuẩn nếu \(\sigma=10\) |
|---:|---:|
| 1 | 10 |
| 4 | 5 |
| 25 | 2 |
| 100 | 1 |
| 400 | 0,5 |

Muốn giảm sai số chuẩn còn một nửa, cần tăng kích thước mẫu lên gấp bốn lần. Muốn giảm còn một phần ba, cần tăng kích thước mẫu lên gấp chín lần.

Tăng kích thước mẫu làm ước lượng trung bình ổn định hơn, nhưng không tự loại bỏ sai lệch do cách lấy mẫu không đại diện, công cụ đo sai hoặc dữ liệu bị chọn lọc. Một mẫu rất lớn vẫn có thể cho kết luận sai nếu thiết kế lấy mẫu có vấn đề.

## 5. SD và SE khác nhau như thế nào?

| Tiêu chí | Độ lệch chuẩn (SD) | Sai số chuẩn (SE) |
|---|---|---|
| Đo lường | Độ phân tán của dữ liệu hoặc biến ngẫu nhiên | Độ phân tán của một thống kê qua các mẫu lặp lại |
| Đối tượng | Quan sát \(X_i\) | Thống kê như \(\overline X\), tỷ lệ mẫu hoặc hệ số ước lượng |
| Công thức với trung bình mẫu | \(s\) mô tả độ phân tán dữ liệu mẫu | \(s/\sqrt n\) ước lượng độ phân tán của trung bình mẫu |
| Khi tăng \(n\) | SD mẫu không nhất thiết giảm | SE của trung bình thường giảm theo \(1/\sqrt n\) dưới giả định độc lập cùng phân phối |
| Đơn vị | Cùng đơn vị với dữ liệu | Cùng đơn vị với thống kê được ước lượng |
| Dùng để | Mô tả biến thiên trong dữ liệu | Đánh giá độ chính xác lấy mẫu và xây dựng khoảng tin cậy, kiểm định |

Ví dụ, một bộ dữ liệu có độ lệch chuẩn 10 ms và gồm 100 quan sát sẽ có sai số chuẩn ước lượng của trung bình là \(10/\sqrt{100}=1\) ms, nếu các quan sát đáp ứng giả định độc lập và cùng phân phối. Hai con số không mâu thuẫn vì chúng mô tả hai loại biến thiên khác nhau.

## 6. Sai số chuẩn của tỷ lệ mẫu

Sai số chuẩn không chỉ dùng cho trung bình. Xét \(n\) phép thử Bernoulli độc lập, mỗi phép thử có xác suất thành công \(p\). Đặt \(X_i=1\) nếu lần thử thứ \(i\) thành công và \(X_i=0\) nếu thất bại. Tỷ lệ thành công mẫu là

\[
\widehat p=\frac1n\sum_{i=1}^{n}X_i.
\]

Với biến Bernoulli:

\[
E[X_i]=p,\qquad \operatorname{Var}(X_i)=p(1-p).
\]

Theo công thức phương sai của trung bình các biến độc lập:

\[
\operatorname{Var}(\widehat p)=\frac{p(1-p)}{n}.
\]

Vì vậy sai số chuẩn lý thuyết của tỷ lệ mẫu là

\[
\boxed{\operatorname{SE}(\widehat p)
=\sqrt{\frac{p(1-p)}{n}}.}
\]

Do \(p\) thường chưa biết, ta ước lượng bằng tỷ lệ mẫu \(\widehat p\):

\[
\boxed{\widehat{\operatorname{SE}}(\widehat p)
=\sqrt{\frac{\widehat p(1-\widehat p)}{n}}.}
\]

Ví dụ, trong 400 yêu cầu được chọn độc lập, có 80 yêu cầu thất bại. Tỷ lệ thất bại mẫu là

\[
\widehat p=\frac{80}{400}=0,2.
\]

Sai số chuẩn ước lượng:

\[
\widehat{\operatorname{SE}}(\widehat p)
=\sqrt{\frac{0,2(0,8)}{400}}
=\sqrt{0,0004}
=0,02.
\]

Sai số chuẩn của tỷ lệ là 0,02, tức 2 điểm phần trăm. Nó không phải là tỷ lệ thất bại; tỷ lệ quan sát được vẫn là 20%.

## 7. Sai số chuẩn của hiệu hai trung bình

Giả sử có hai mẫu độc lập:

- Nhóm 1 có kích thước \(n_1\), độ lệch chuẩn mẫu \(s_1\).
- Nhóm 2 có kích thước \(n_2\), độ lệch chuẩn mẫu \(s_2\).

Nếu hai nhóm độc lập, phương sai của hiệu hai trung bình mẫu là tổng phương sai của từng trung bình:

\[
\operatorname{Var}(\overline X_1-\overline X_2)
=\frac{\sigma_1^2}{n_1}+\frac{\sigma_2^2}{n_2}.
\]

Thay các độ lệch chuẩn mẫu để ước lượng, ta có

\[
\boxed{
\widehat{\operatorname{SE}}(\overline X_1-\overline X_2)
=\sqrt{\frac{s_1^2}{n_1}+\frac{s_2^2}{n_2}}.
}
\]

Ví dụ, nhóm A có \(n_1=100\), \(s_1=8\) ms; nhóm B có \(n_2=64\), \(s_2=6\) ms. Sai số chuẩn ước lượng của hiệu hai trung bình là

\[
\sqrt{\frac{8^2}{100}+\frac{6^2}{64}}
=\sqrt{0,64+0,5625}
\approx1,096\text{ ms}.
\]

Công thức trên dựa vào tính độc lập giữa hai mẫu. Nếu hai phép đo được ghép cặp trên cùng đối tượng, phải phân tích hiệu trong từng cặp và tính sai số chuẩn của các hiệu; không được mặc định dùng công thức hai mẫu độc lập.

## 8. Sai số chuẩn và khoảng tin cậy

Sai số chuẩn thường là thành phần chính để xây dựng khoảng tin cậy. Với mẫu lớn và các điều kiện xấp xỉ chuẩn phù hợp, một khoảng tin cậy gần đúng 95% cho trung bình có dạng

\[
\overline x\ \pm\ 1,96\cdot
\widehat{\operatorname{SE}}(\overline X).
\]

Hệ số 1,96 xuất phát từ phân phối chuẩn tắc. Khi tổng thể chuẩn và phương sai chưa biết, với mẫu độc lập cùng phân phối, khoảng tin cậy chính xác thường dùng phân phối Student \(t\):

\[
\overline x\ \pm\ t_{n-1,\,0,975}\frac{s}{\sqrt n},
\]

trong đó \(t_{n-1,\,0,975}\) là phân vị 97,5% của phân phối \(t\) với \(n-1\) bậc tự do.

Ví dụ, nếu \(\overline x=100\) ms và sai số chuẩn ước lượng là 2 ms, khoảng gần đúng 95% theo chuẩn tắc là

\[
100\pm1,96(2)=[96,08;\ 103,92]\text{ ms}.
\]

Khoảng tin cậy không nói rằng 95% quan sát riêng lẻ nằm trong khoảng này. Nó mô tả độ bất định của phương pháp ước lượng: trong điều kiện các giả định đúng, nếu lặp lại quy trình lấy mẫu và dựng khoảng theo cùng cách rất nhiều lần, khoảng 95% các khoảng thu được sẽ chứa tham số tổng thể cố định.

SE nhỏ thường tạo khoảng tin cậy hẹp hơn nếu hệ số tới hạn và các điều kiện khác giữ nguyên. Tuy nhiên, khoảng tin cậy hẹp không bảo đảm không có sai lệch hệ thống.

## 9. Khi các quan sát phụ thuộc

Công thức \(\sigma/\sqrt n\) dựa trên giả định các quan sát độc lập và có cùng phương sai. Nếu dữ liệu có phụ thuộc, phương sai của trung bình là

\[
\operatorname{Var}(\overline X)
=\frac1{n^2}
\left(
\sum_{i=1}^{n}\operatorname{Var}(X_i)
+2\sum_{1\le i<j\le n}\operatorname{Cov}(X_i,X_j)
\right).
\]

Các hiệp phương sai có thể làm sai số chuẩn lớn hơn hoặc nhỏ hơn công thức độc lập. Trong dữ liệu chuỗi thời gian, yêu cầu liên tiếp có thể chịu chung tải hệ thống; trong dữ liệu theo cụm, các quan sát trong cùng cụm có thể giống nhau hơn các quan sát thuộc cụm khác.

Với mẫu ngẫu nhiên đơn không hoàn lại từ một tổng thể hữu hạn có kích thước \(N\), có thể xuất hiện hiệu chỉnh tổng thể hữu hạn. Nếu \(s\) là độ lệch chuẩn mẫu theo quy ước mẫu số \(n-1\), sai số chuẩn ước lượng của trung bình có dạng

\[
\widehat{\operatorname{SE}}(\overline X)
=\frac{s}{\sqrt n}\sqrt{\frac{N-n}{N-1}}.
\]

Hệ số căn thứ hai làm giảm sai số chuẩn khi lấy một phần đáng kể của tổng thể hữu hạn. Không dùng hiệu chỉnh này cho lấy mẫu có hoàn lại hoặc khi mô hình lấy mẫu không đáp ứng giả định tương ứng.

## 10. Những nhầm lẫn thường gặp

1. **Coi SD và SE là một.** SD mô tả phân tán của dữ liệu; SE mô tả biến thiên của thống kê qua các mẫu.
2. **Nghĩ SE là sai số của một quan sát.** SE không cho biết một quan sát cụ thể lệch khỏi trung bình bao nhiêu.
3. **Nghĩ tăng kích thước mẫu làm SD nhất thiết giảm.** Dữ liệu có thể vẫn phân tán như cũ; điều giảm là sai số chuẩn của thống kê trung bình dưới các giả định phù hợp.
4. **Dùng \(\sigma/\sqrt n\) khi dữ liệu phụ thuộc.** Cần tính thêm các hiệp phương sai hoặc dùng phương pháp phù hợp với thiết kế lấy mẫu.
5. **Nhầm SE nhỏ với độ chính xác toàn diện.** SE chỉ phản ánh biến thiên lấy mẫu theo mô hình; nó không tự đo sai lệch do chọn mẫu, đo lường hoặc mô hình sai.
6. **Không nêu thống kê mà SE đang đo.** Sai số chuẩn của trung bình, tỷ lệ và hiệu hai trung bình có công thức khác nhau.

## 11. Ứng dụng trong khoa học máy tính

### 11.1. So sánh thời gian phản hồi

Khi so sánh thời gian phản hồi trung bình của hai phiên bản dịch vụ, SD cho biết thời gian của từng yêu cầu phân tán thế nào. SE của trung bình cho biết mức độ ổn định của trung bình mẫu nếu thực hiện lại phép đo với những mẫu mới. Một phiên bản có SD lớn vẫn có thể có SE nhỏ nếu có đủ nhiều quan sát độc lập.

### 11.2. Ước lượng tỷ lệ lỗi

Nếu chọn ngẫu nhiên \(n\) yêu cầu và ghi nhận yêu cầu nào thất bại, tỷ lệ lỗi mẫu là ước lượng của tỷ lệ lỗi tổng thể. Sai số chuẩn của tỷ lệ cho biết mức biến động lấy mẫu của ước lượng đó, hỗ trợ xây dựng khoảng tin cậy và đánh giá độ chính xác của báo cáo.

### 11.3. Đánh giá thử nghiệm A/B

Trong thử nghiệm A/B, ta thường so sánh trung bình hoặc tỷ lệ chuyển đổi giữa hai nhóm. Sai số chuẩn của hiệu hai ước lượng giúp lượng hóa độ bất định do lấy mẫu. Cần bảo đảm cách phân nhóm, tính độc lập, kích thước mẫu và cách xử lý nhiều phép so sánh phù hợp trước khi diễn giải kết quả.

## 12. Quy trình tính và diễn giải sai số chuẩn

Khi giải một bài toán, hãy thực hiện:

1. Xác định thống kê cần nghiên cứu: trung bình, tỷ lệ, hiệu hai trung bình hay một ước lượng khác.
2. Xác định thiết kế lấy mẫu: độc lập, ghép cặp, theo cụm, có hoàn lại hay không hoàn lại.
3. Viết công thức phương sai của thống kê từ mô hình lấy mẫu.
4. Lấy căn bậc hai để có sai số chuẩn; nếu tham số tổng thể chưa biết, thay bằng ước lượng từ mẫu theo công thức thích hợp.
5. Kiểm tra giả định độc lập và các điều kiện dùng công thức.
6. Diễn giải SE theo đơn vị của thống kê, không theo đơn vị bình phương.
7. Nếu dựng khoảng tin cậy hoặc kiểm định, chọn phân phối và hệ số tới hạn phù hợp.
8. Báo cáo SD và SE riêng biệt khi cả độ phân tán dữ liệu lẫn độ chính xác của trung bình đều quan trọng.

## 13. Bài tập tự kiểm tra

**Bài 1.** Một mẫu độc lập có kích thước \(n=36\) và độ lệch chuẩn mẫu \(s=12\). Tính sai số chuẩn ước lượng của trung bình.

\[
\widehat{\operatorname{SE}}(\overline X)
=\frac{12}{\sqrt{36}}=\frac{12}{6}=2.
\]

**Bài 2.** Một mẫu có độ lệch chuẩn 15. Nếu tăng kích thước mẫu từ 25 lên 100, sai số chuẩn của trung bình thay đổi thế nào?

Ban đầu \(SE=15/\sqrt{25}=3\). Sau khi tăng mẫu, \(SE=15/\sqrt{100}=1,5\). Sai số chuẩn giảm còn một nửa; độ lệch chuẩn dữ liệu được giả định giữ nguyên.

**Bài 3.** Trong 500 yêu cầu, có 50 yêu cầu lỗi. Tính tỷ lệ lỗi mẫu và sai số chuẩn ước lượng.

\[
\widehat p=\frac{50}{500}=0,1,
\]

\[
\widehat{\operatorname{SE}}(\widehat p)
=\sqrt{\frac{0,1(0,9)}{500}}
\approx0,0134.
\]

Tỷ lệ lỗi mẫu là 10%, sai số chuẩn khoảng 1,34 điểm phần trăm.

**Bài 4.** Hai nhóm độc lập có \(n_1=100,s_1=5\) và \(n_2=100,s_2=5\). Tính sai số chuẩn ước lượng của hiệu hai trung bình.

\[
\widehat{\operatorname{SE}}(\overline X_1-\overline X_2)
=\sqrt{\frac{25}{100}+\frac{25}{100}}
=\sqrt{0,5}
\approx0,707.
\]

**Bài 5.** Vì sao một mẫu rất lớn vẫn có thể tạo ra ước lượng sai?

Kích thước mẫu lớn có thể giảm biến thiên lấy mẫu, tức giảm SE, nhưng không tự sửa được sai lệch hệ thống. Nếu mẫu không đại diện cho tổng thể, công cụ đo bị lệch hoặc dữ liệu được chọn theo cách có thiên lệch, ước lượng vẫn có thể sai dù SE nhỏ.

Các bài tập kiểm tra công thức SE của trung bình, quy luật theo kích thước mẫu, SE của tỷ lệ, SE của hiệu hai trung bình và giới hạn của việc tăng cỡ mẫu.
