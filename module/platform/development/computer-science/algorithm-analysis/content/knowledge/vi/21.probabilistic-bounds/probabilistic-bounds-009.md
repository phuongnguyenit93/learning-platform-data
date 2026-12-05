# Đổi mức bảo đảm bằng số lần lặp hoặc tham số nội tại

Một thuật toán ngẫu nhiên thường có một mức bảo đảm ban đầu, chẳng hạn xác suất trả lời đúng ít nhất \(2/3\), xác suất thất bại không quá \(1/3\), hoặc xác suất một ước lượng sai lệch quá ngưỡng \(\varepsilon\) không vượt \(\delta\). Trong nhiều ứng dụng, mức bảo đảm đó chưa đủ nhỏ. Ta muốn giảm xác suất lỗi xuống \(10^{-6}\), \(n^{-5}\) hoặc một ngưỡng khác mà ứng dụng yêu cầu.

Một kỹ thuật phổ biến là **khuếch đại bảo đảm** (*amplification*): chạy thuật toán nhiều lần với các lựa chọn ngẫu nhiên độc lập rồi kết hợp kết quả, hoặc tăng một tham số nội tại như số mẫu, số vòng thử hay số phép kiểm tra. Nếu mỗi lần chạy có xác suất thành công đủ lớn và các lần chạy có quan hệ độc lập thích hợp, xác suất tất cả lần chạy đều thất bại có thể giảm theo hàm mũ theo số lần lặp.

Việc tăng số lần lặp thường làm tăng thời gian và công việc tính toán. Tăng số mẫu có thể làm tăng bộ nhớ, I/O hoặc chi phí truyền dữ liệu. Vì vậy, cần chuyển yêu cầu xác suất thành một giá trị tham số cụ thể, chứng minh cận lỗi sau khi thay đổi tham số và tính chi phí tương ứng.

Trong module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, ta phân tích tính đúng đắn, thời gian và bộ nhớ bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời xét cận dưới, độ phức tạp, thuật toán song song, chi phí I/O và đo thực nghiệm. Bài học thuộc chương **Cận xác suất** và tập trung vào cách thay đổi mức bảo đảm bằng số lần lặp hoặc tham số nội tại.

Sau bài học, bạn có thể:

- Xác định xác suất lỗi ban đầu và mức lỗi mục tiêu.
- Khuếch đại thuật toán Monte Carlo bằng nhiều lần chạy độc lập.
- Dùng đa số để giảm lỗi hai phía khi mỗi lần chạy có xác suất đúng lớn hơn một nửa.
- Kết hợp phép OR hoặc AND phù hợp với thuật toán có lỗi một phía.
- Tính số lần lặp cần thiết để đạt xác suất lỗi \(\delta\).
- Tăng số mẫu hoặc tham số nội tại dựa trên cận Hoeffding và Chernoff.
- Phân biệt tính độc lập cần cho khuếch đại với tính độc lập không cần cho hợp xác suất.
- Phân bổ ngân sách lỗi cho nhiều truy vấn hoặc nhiều bước.
- Phân tích chi phí tuần tự, song song, bộ nhớ và I/O sau khi khuếch đại.
- Trình bày chính xác mức bảo đảm mới cùng các giả định của nó.

## 1. Mức bảo đảm ban đầu và mục tiêu

Giả sử thuật toán ngẫu nhiên A nhận đầu vào cố định x và trả về một câu trả lời. Các lựa chọn ngẫu nhiên bên trong thuật toán được ký hiệu là R.

Nếu A là thuật toán Monte Carlo, có thể có xác suất trả lời sai khác 0. Ta giả sử đã chứng minh được:

\[
\Pr_R[A(x;R)\text{ sai}]\leq\varepsilon
\]

với mọi đầu vào hợp lệ x. Ở đây \(\varepsilon\) là cận trên xác suất lỗi của một lần chạy.

Ta muốn xây dựng thuật toán mới A' sao cho:

\[
\Pr[A'(x)\text{ sai}]\leq\delta
\]

trong đó \(\delta\) là mức lỗi mục tiêu và thường nhỏ hơn \(\varepsilon\).

Ví dụ:

- Một lần chạy có xác suất lỗi không quá \(1/3\).
- Ứng dụng yêu cầu xác suất lỗi không quá \(10^{-6}\).
- Ta cần xác định số lần chạy độc lập và quy tắc kết hợp kết quả để đạt mục tiêu.

### 1.1. Xác suất lỗi và độ tin cậy

Nếu thuật toán có xác suất lỗi không quá \(\delta\), ta có thể nói độ tin cậy của kết quả ít nhất là:

\[
1-\delta
\]

Cần phân biệt hai cách diễn đạt:

- Xác suất lỗi không quá \(\delta\).
- Xác suất đúng ít nhất \(1-\delta\).

Đây là hai cách viết tương đương khi thuật toán luôn trả về một câu trả lời thuộc miền kết quả và “đúng” với “sai” bao phủ mọi khả năng.

Nếu thuật toán có thể trả về trạng thái không xác định hoặc từ chối trả lời, phải quy định trạng thái đó được tính là lỗi, thất bại hay một kết quả riêng. Không nên tự ý bỏ trạng thái này khỏi mẫu số khi tính xác suất.

### 1.2. Bảo đảm phải áp dụng cho đầu vào nào?

Một cận khuếch đại thường cần có dạng:

\[
\forall x,\quad
\Pr_R[A(x;R)\text{ sai}]\leq\varepsilon
\]

Nghĩa là cận đúng với mỗi đầu vào cố định x. Nếu chỉ biết xác suất lỗi trung bình theo một phân phối đầu vào D, kết quả khuếch đại cũng chỉ bảo đảm theo mô hình phân phối đó, trừ khi có thêm chứng minh theo từng đầu vào.

Khi chọn tham số, hãy giữ nguyên phạm vi của định lý ban đầu. Không được biến một bảo đảm trung bình theo dữ liệu thành bảo đảm cho mọi dữ liệu chỉ bằng cách chạy thuật toán nhiều lần.

## 2. Khuếch đại bằng lặp độc lập

Giả sử một lần chạy A có xác suất thất bại không quá \(\varepsilon\), với:

\[
0\leq\varepsilon<1
\]

Chạy A độc lập r lần trên cùng đầu vào x, dùng các chuỗi random bits độc lập:

\[
A_1(x),A_2(x),\ldots,A_r(x)
\]

Nếu thuật toán có lỗi một phía hoặc có một điều kiện thành công rõ ràng, ta có thể kết hợp theo quy tắc phù hợp. Trường hợp đơn giản nhất là mỗi lần chạy có thể nhận biết thành công hay thất bại.

### 2.1. Chỉ cần một lần thành công

Giả sử một lần chạy thành công với xác suất ít nhất p, trong đó \(0<p<1\). Chạy độc lập r lần và thành công nếu có ít nhất một lần thành công. Nếu \(p=1\), một lần thử đã đủ.

Xác suất cả r lần đều thất bại không vượt:

\[
(1-p)^r
\]

Vì vậy:

\[
\boxed{
\Pr(\text{không có lần thành công})
\leq(1-p)^r
}
\]

Để xác suất thất bại không vượt \(\delta\), yêu cầu:

\[
(1-p)^r\leq\delta
\]

Lấy logarit:

\[
r\ln(1-p)\leq\ln\delta
\]

Vì \(\ln(1-p)<0\), khi chia hai vế phải đổi chiều:

\[
r\geq
\frac{\ln\delta}{\ln(1-p)}
=
\frac{\ln(1/\delta)}{-\ln(1-p)}
\]

Do đó có thể chọn:

\[
\boxed{
r=
\left\lceil
\frac{\ln(1/\delta)}{-\ln(1-p)}
\right\rceil
}
\]

Nếu p là hằng số dương, số lần lặp là:

\[
r=O(\log(1/\delta))
\]

Đây là dạng khuếch đại theo xác suất thất bại của một phép thử thành công.

### 2.2. Ví dụ xác suất thành công một nửa

Giả sử mỗi lần thử có xác suất thành công ít nhất \(p=1/2\). Ta muốn xác suất không có lần thành công không quá \(1/1000\).

Cần:

\[
\left(\frac12\right)^r\leq\frac1{1000}
\]

Vì \(2^{10}=1024\), chọn r = 10 là đủ:

\[
2^{-10}=\frac1{1024}<\frac1{1000}
\]

Nếu yêu cầu chặt hơn, tăng r theo logarit của nghịch đảo xác suất mục tiêu.

### 2.3. Dừng sớm khi đã thành công

Nếu thuật toán nhận biết được một kết quả thành công và các lần thử độc lập, có thể dừng ngay khi gặp thành công đầu tiên. Khi giới hạn tối đa r lần thử, xác suất không thành công vẫn không vượt \((1-p)^r\).

Nếu mỗi lần thử có xác suất thành công đúng bằng p và chi phí một lần thử là c, số lần thử không giới hạn có phân phối hình học với kỳ vọng \(1/p\). Khi có giới hạn r, số lần thử thực tế là \(\min(G,r)\), trong đó G là số lần đến thành công đầu tiên.

Dừng sớm có thể giảm chi phí trung bình, nhưng cận thời gian xấu nhất vẫn là r lần chạy. Nếu một lần chạy có chi phí tối đa T, cận công việc là O(rT).

## 3. Khuếch đại thuật toán Monte Carlo bằng đa số

Không phải thuật toán Monte Carlo nào cũng có thể xác định một lần chạy thành công hay thất bại. Nhiều thuật toán luôn trả về YES hoặc NO, nhưng đôi khi câu trả lời sai.

Với bài toán quyết định, giả sử một lần chạy trả lời đúng với xác suất ít nhất:

\[
\Pr(\text{đúng})\geq\frac12+\gamma
\]

trong đó \(\gamma>0\) là độ lệch so với ngưỡng một nửa. Ta chạy độc lập r lần và trả lời theo đa số.

Chọn r lẻ để không có trường hợp hòa. Nếu r chẵn, cần quy định cách phá hòa và đưa quy tắc đó vào phân tích.

### 3.1. Biến chỉ báo cho từng lần chạy

Đặt:

\[
X_i=
\begin{cases}
1,&\text{nếu lần chạy i trả lời đúng}\\
0,&\text{nếu lần chạy i trả lời sai}
\end{cases}
\]

Số lần chạy đúng là:

\[
S=\sum_{i=1}^{r}X_i
\]

Nếu mỗi lần chạy độc lập và xác suất đúng ít nhất \(1/2+\gamma\), thì:

\[
\mathbb{E}[S]\geq
r\left(\frac12+\gamma\right)
\]

Đa số sai khi số lần trả lời đúng không vượt một nửa:

\[
S\leq\frac r2
\]

Đây là sự kiện tổng số câu trả lời đúng thấp hơn kỳ vọng ít nhất một khoảng tỷ lệ với r.

### 3.2. Dùng bất đẳng thức Hoeffding

Với các biến chỉ báo độc lập, bị chặn trong [0,1], bất đẳng thức Hoeffding cho:

\[
\Pr\left(
S-\mathbb{E}[S]\leq-r\gamma
\right)
\leq e^{-2r\gamma^2}
\]

Vì sự kiện đa số sai nằm trong đuôi này, ta có:

\[
\boxed{
\Pr(\text{đa số sai})
\leq e^{-2r\gamma^2}
}
\]

Nếu mỗi lần chạy có xác suất lỗi không quá \(\varepsilon<1/2\), ta có thể đặt:

\[
\gamma=\frac12-\varepsilon
\]

và nhận được:

\[
\boxed{
\Pr(\text{đa số sai})
\leq
e^{-2r(1/2-\varepsilon)^2}
}
\]

Để xác suất lỗi không vượt \(\delta\), chọn:

\[
\boxed{
r\geq
\frac{\ln(1/\delta)}
{2(1/2-\varepsilon)^2}
}
\]

Sau đó làm tròn lên số nguyên lẻ gần nhất.

### 3.3. Bậc số lần lặp

Nếu \(\varepsilon\) là một hằng số nhỏ hơn \(1/2\), thì độ lệch \(\gamma=1/2-\varepsilon\) là hằng số dương. Khi đó:

\[
r=O(\log(1/\delta))
\]

Nếu độ lệch \(\gamma\) rất nhỏ, số lần lặp tăng theo \(1/\gamma^2\):

\[
r=O\left(\frac{\log(1/\delta)}{\gamma^2}\right)
\]

Vì vậy, không chỉ xác suất lỗi ban đầu mà cả khoảng cách của xác suất đúng so với 1/2 quyết định chi phí khuếch đại.

### 3.4. Ví dụ lỗi ban đầu một phần ba

Giả sử:

\[
\varepsilon=\frac13
\]

Khi đó:

\[
\gamma=\frac12-\frac13=\frac16
\]

Cận Hoeffding trở thành:

\[
\Pr(\text{đa số sai})
\leq e^{-r/18}
\]

Muốn xác suất lỗi không quá \(\delta\), chỉ cần chọn:

\[
r\geq18\ln(1/\delta)
\]

Đây là cận đủ, có thể chưa phải số lần lặp nhỏ nhất. Nếu cần tham số chính xác hơn, có thể tính tổng đuôi nhị thức.

### 3.5. Cận nhị thức chính xác

Nếu mỗi lần chạy độc lập có xác suất sai đúng bằng \(\varepsilon\), số lần sai Y có phân phối nhị thức:

\[
Y\sim\operatorname{Binomial}(r,\varepsilon)
\]

Với r lẻ, đa số sai khi:

\[
Y\geq\frac{r+1}{2}
\]

Xác suất lỗi chính xác là:

\[
\Pr(\text{đa số sai})
=
\sum_{j=(r+1)/2}^{r}
\binom rj
\varepsilon^j(1-\varepsilon)^{r-j}
\]

Ta có thể dùng công thức này để tính số lần lặp nhỏ nhất cho một cặp \((\varepsilon,\delta)\) cụ thể. Cận Hoeffding thường thuận tiện hơn để chứng minh bậc tiệm cận.

## 4. Vì sao tính độc lập quan trọng?

Khuếch đại bằng đa số dựa trên việc các lần chạy tạo ra các biến chỉ báo độc lập hoặc ít nhất thỏa một điều kiện xác suất đủ mạnh để áp dụng bất đẳng thức đuôi.

Nếu chạy cùng thuật toán nhiều lần nhưng dùng lại chính xác cùng một seed, các lần chạy có thể lặp lại cùng một chuỗi quyết định. Khi đó, nếu lần đầu sai thì mọi lần đều sai; số lần lặp không làm giảm xác suất lỗi.

### 4.1. Ví dụ phụ thuộc hoàn toàn

Giả sử một thuật toán có xác suất lỗi \(1/3\). Ta chạy ba lần nhưng cả ba lần dùng chung một chuỗi random bits.

Nếu chuỗi đó tạo kết quả sai, cả ba kết quả đều sai. Xác suất đa số sai vẫn là \(1/3\), không giảm theo công thức nhị thức.

### 4.2. Dùng seed độc lập

Một cách triển khai là tạo seed độc lập cho từng lần chạy, hoặc dùng một bộ sinh có cơ chế phân luồng được thiết kế để tạo các chuỗi độc lập theo mô hình đã chọn.

Chỉ thay đổi seed bằng một quy tắc tùy tiện không tự động chứng minh độc lập. Trong phân tích lý thuyết, cần nêu giả định về random bits; trong cài đặt, cần chọn bộ sinh và cách tách luồng phù hợp.

### 4.3. Độc lập có điều kiện

Một số thuật toán chạy các lần thử trong cùng một tiến trình và trạng thái trước đó ảnh hưởng đến lần sau. Khi đó, không thể mặc định các kết quả độc lập.

Có thể vẫn chứng minh cận bằng cách dùng xác suất có điều kiện: nếu ở mỗi lần thử, bất kể lịch sử trước đó, xác suất thành công vẫn ít nhất p, thì xác suất thất bại liên tiếp r lần không vượt \((1-p)^r\).

Đây là một điều kiện đủ khác với độc lập hoàn toàn. Phải chứng minh nó từ cơ chế của thuật toán.

## 5. Khuếch đại lỗi một phía bằng OR hoặc AND

Với thuật toán Monte Carlo có lỗi một phía, kết hợp kết quả theo đa số thường không cần thiết. Ta có thể dùng phép OR hoặc AND để giữ nguyên phía luôn đúng và giảm xác suất lỗi ở phía còn lại.

Xét bài toán quyết định có đáp án đúng là YES hoặc NO.

### 5.1. Có thể bỏ sót đáp án YES (lỗi âm tính giả)

Giả sử thuật toán A có tính chất:

- Nếu đáp án thật là NO, A luôn trả NO.
- Nếu đáp án thật là YES, A trả YES với xác suất ít nhất \(1-\varepsilon\), nhưng có thể trả NO sai với xác suất không quá \(\varepsilon\).

Đây là lỗi âm tính giả (*false negative*); không có lỗi dương tính giả.

Chạy độc lập r lần và trả YES nếu **ít nhất một lần** trả YES. Chỉ trả NO nếu cả r lần đều trả NO.

- Khi đáp án thật là NO, mọi lần chạy đều trả NO, nên kết quả kết hợp luôn đúng.
- Khi đáp án thật là YES, kết quả kết hợp sai chỉ khi cả r lần đều bỏ sót YES.

Vì các lần chạy độc lập:

\[
\Pr(\text{kết quả sai}\mid YES)
\leq\varepsilon^r
\]

Do đó xác suất lỗi sau khuếch đại không vượt:

\[
\boxed{\varepsilon^r}
\]

### 5.2. Có thể tạo đáp án YES giả (lỗi dương tính giả)

Giả sử thuật toán A có tính chất:

- Nếu đáp án thật là YES, A luôn trả YES.
- Nếu đáp án thật là NO, A trả NO với xác suất ít nhất \(1-\varepsilon\), nhưng có thể trả YES sai với xác suất không quá \(\varepsilon\).

Đây là lỗi dương tính giả (*false positive*); không có lỗi âm tính giả.

Chạy độc lập r lần và chỉ trả YES nếu **tất cả các lần** đều trả YES. Nếu có ít nhất một lần trả NO, trả NO.

- Khi đáp án thật là YES, mọi lần đều trả YES, nên kết quả kết hợp luôn đúng.
- Khi đáp án thật là NO, kết quả kết hợp sai chỉ khi cả r lần đều trả YES sai.

Vì vậy:

\[
\Pr(\text{kết quả sai}\mid NO)
\leq\varepsilon^r
\]

### 5.3. Bảng chọn phép kết hợp

| Phía có thể sai | Phép kết hợp | Khi nào trả YES? | Xác suất lỗi sau r lần |
|---|---|---|---:|
| Có thể bỏ sót YES, không thể tạo YES giả | OR | Có ít nhất một lần YES | \(\varepsilon^r\) |
| Có thể tạo YES giả, không thể bỏ sót YES | AND | Tất cả lần đều YES | \(\varepsilon^r\) |

Điều quan trọng là xác định chính xác phía nào có thể sai trước khi chọn OR hoặc AND. Dùng sai phép kết hợp có thể phá hỏng bảo đảm một phía.

### 5.4. Chọn số lần lặp

Muốn:

\[
\varepsilon^r\leq\delta
\]

với \(0<\varepsilon<1\), ta chọn:

\[
\boxed{
r\geq\frac{\ln(1/\delta)}{\ln(1/\varepsilon)}
}
\]

Số lần lặp vẫn là O(log(1/δ)) khi ε là hằng số nhỏ hơn 1.

## 6. Tăng tham số nội tại thay vì chạy lại toàn bộ thuật toán

Không phải lúc nào cũng cần chạy lại nguyên thuật toán. Nhiều thuật toán có một tham số k điều khiển số mẫu, số vòng kiểm tra, số phép thử hoặc kích thước tập ngẫu nhiên được dùng.

Giả sử thuật toán A(k) có cận lỗi:

\[
\Pr(A(k)\text{ sai})\leq f(k)
\]

với f(k) giảm khi k tăng. Để đạt mức lỗi δ, ta giải bất đẳng thức:

\[
f(k)\leq\delta
\]

rồi chọn k nhỏ nhất thỏa điều kiện, nếu mục tiêu là giảm chi phí.

### 6.1. Ví dụ cận lỗi giảm theo hàm mũ

Giả sử:

\[
\Pr(A(k)\text{ sai})\leq a^k
\]

với \(0<a<1\). Ta cần:

\[
a^k\leq\delta
\]

Suy ra:

\[
k\geq\frac{\ln(1/\delta)}{\ln(1/a)}
\]

Do đó:

\[
k=O(\log(1/\delta))
\]

Nếu chi phí mỗi đơn vị k là O(1), thời gian tăng theo O(log(1/δ)). Nếu chi phí mỗi bước là g(n), tổng thời gian có thể là O(g(n) log(1/δ)).

### 6.2. Ví dụ số mẫu trong ước lượng xác suất

Giả sử cần ước lượng xác suất p của một sự kiện bằng cách lấy m mẫu Bernoulli độc lập:

\[
X_1,X_2,\ldots,X_m
\]

Mỗi \(X_i\) bằng 1 nếu sự kiện xảy ra và 0 nếu không. Ước lượng trung bình mẫu là:

\[
\hat p=\frac1m\sum_{i=1}^{m}X_i
\]

Ta có \(\mathbb{E}[\hat p]=p\). Bất đẳng thức Hoeffding cho:

\[
\Pr(|\hat p-p|\geq\alpha)
\leq2e^{-2m\alpha^2}
\]

Muốn sai số tuyệt đối không vượt \(\alpha\) với xác suất ít nhất \(1-\delta\), đặt:

\[
2e^{-2m\alpha^2}\leq\delta
\]

Lấy logarit:

\[
m\geq
\frac{\ln(2/\delta)}{2\alpha^2}
\]

Vì vậy có thể chọn:

\[
\boxed{
m=
\left\lceil
\frac{\ln(2/\delta)}{2\alpha^2}
\right\rceil
}
\]

Số mẫu tăng theo \(1/\alpha^2\) khi cần độ chính xác cao hơn và tăng theo \(\log(1/\delta)\) khi cần độ tin cậy cao hơn.

### 6.3. Ví dụ tính tham số

Giả sử muốn sai số tuyệt đối không quá 0,05 với xác suất ít nhất 0,99. Khi đó:

\[
\alpha=0.05,\qquad\delta=0.01
\]

Cận đủ là:

\[
m\geq
\frac{\ln(200)}{2(0.05)^2}
\]

Vì \(\ln(200)\) xấp xỉ 5,30 và \(2(0.05)^2=0,005\), ta cần khoảng:

\[
m\geq1060
\]

Ta làm tròn lên số nguyên phù hợp. Đây là cận đủ từ Hoeffding, không nhất thiết là số mẫu tối ưu cho mọi phân phối.

### 6.4. Cận Chernoff cho sai số tương đối

Hoeffding thuận tiện khi cần sai số tuyệt đối. Nếu xác suất p nhỏ và ứng dụng quan tâm sai số tương đối so với p, cận Chernoff thường cho cách chọn số mẫu tự nhiên hơn.

Đặt:

\[
S=\sum_{i=1}^{m}X_i,\qquad \mu=\mathbb{E}[S]=mp
\]

Với các biến Bernoulli độc lập và \(0<\eta\leq1\), một dạng cận Chernoff là:

\[
\Pr(|S-\mu|\geq\eta\mu)
\leq2e^{-\mu\eta^2/3}
\]

Vì \(\hat p=S/m\), sự kiện trên tương đương với sai số tương đối \(|\hat p-p|\geq\eta p\). Để xác suất này không vượt \(\delta\), đủ chọn:

\[
2e^{-mp\eta^2/3}\leq\delta
\]

hay:

\[
\boxed{
m\geq\frac{3\ln(2/\delta)}{p\eta^2}
}
\]

Điều kiện này cho thấy khi p nhỏ, cần nhiều mẫu hơn để quan sát đủ số lần sự kiện hiếm xuất hiện. Hoeffding và Chernoff áp dụng cho các mục tiêu khác nhau: sai số tuyệt đối và sai số tương đối. Phải chọn cận khớp với đại lượng mà ứng dụng yêu cầu.

## 7. Chọn giữa lặp lại và tăng tham số

Hai cách có thể tạo ra cùng một dạng cận xác suất nhưng chi phí và cấu trúc cài đặt khác nhau.

**Lặp lại toàn bộ thuật toán** phù hợp khi:

- Một lần chạy đã có cận lỗi rõ ràng.
- Có thể khởi tạo lại trạng thái.
- Các lần chạy có thể dùng random bits độc lập.
- Kết quả từ nhiều lần chạy có quy tắc kết hợp đúng.

**Tăng tham số nội tại** phù hợp khi:

- Thuật toán đã có cận lỗi theo số mẫu hoặc số vòng.
- Việc tăng tham số rẻ hơn khởi động lại toàn bộ thuật toán.
- Các bước bên trong chia sẻ dữ liệu hoặc có thể tích lũy thông tin.
- Ta muốn kiểm soát trực tiếp độ chính xác và độ tin cậy.

### 7.1. Ví dụ so sánh chi phí

Giả sử một lần chạy thuật toán tốn O(n) thời gian và có xác suất lỗi không quá 1/3.

Nếu chạy r lần độc lập rồi lấy đa số, thời gian tuần tự là:

\[
O(rn)
\]

Với r = O(log(1/δ)), ta có:

\[
O(n\log(1/\delta))
\]

Nếu thuật toán có một tham số k cho phép đạt cận lỗi \(e^{-ck}\) với thời gian O(nk), chọn k = O(log(1/δ)) cũng cho cùng bậc thời gian.

Nhưng nếu tăng k chỉ làm tăng số mẫu với chi phí O(1) mỗi mẫu và có thể cập nhật ước lượng trực tuyến, bộ nhớ có thể chỉ cần O(1) ngoài trạng thái thống kê.

### 7.2. Không phải tham số nào tăng cũng giảm lỗi

Một tham số chỉ hữu ích cho khuếch đại khi ta có định lý chứng minh cận lỗi giảm theo tham số. Tăng số vòng lặp có thể làm tăng cơ hội thành công, nhưng cũng có thể làm tăng lỗi tích lũy nếu mỗi vòng có thêm cơ hội sai.

Phải xác định chính xác sự kiện lỗi và chứng minh hàm f(k) trước khi chọn k.

## 8. Phân bổ ngân sách lỗi cho nhiều truy vấn

Một thuật toán có thể được gọi nhiều lần trong cùng một ứng dụng. Nếu mỗi lần có xác suất lỗi δ, không thể kết luận xác suất toàn bộ hệ thống có ít nhất một lỗi cũng chỉ là δ.

Giả sử có N truy vấn và sự kiện \(E_i\) là truy vấn i trả lời sai. Hợp xác suất cho:

\[
\Pr\left(\bigcup_{i=1}^{N}E_i\right)
\leq\sum_{i=1}^{N}\Pr(E_i)
\]

Nếu mỗi truy vấn có xác suất lỗi không quá δ_i:

\[
\Pr(\text{có ít nhất một lỗi})
\leq\sum_{i=1}^{N}\delta_i
\]

Muốn tổng xác suất lỗi không vượt δ, có thể phân bổ:

\[
\sum_{i=1}^{N}\delta_i\leq\delta
\]

### 8.1. Phân bổ đều

Cách đơn giản là đặt:

\[
\delta_i=\frac{\delta}{N}
\]

Khi đó:

\[
\Pr(\text{có ít nhất một lỗi})\leq\delta
\]

Nếu mỗi truy vấn cần O(log(1/δ_i)) lần lặp, số lần lặp cho mỗi truy vấn là:

\[
O(\log(N/\delta))
\]

### 8.2. Phân bổ không đều

Nếu các truy vấn có mức độ quan trọng hoặc chi phí khác nhau, có thể chọn δ_i khác nhau, miễn là tổng không vượt δ.

Ví dụ, một truy vấn quan trọng có thể nhận ngân sách lỗi nhỏ hơn, nhưng điều đó có thể làm tăng số lần lặp và thời gian của truy vấn ấy.

Việc tối ưu phân bổ là một bài toán đánh đổi giữa chi phí và rủi ro. Không nên phân bổ tùy tiện nếu ứng dụng có yêu cầu bảo đảm tổng thể.

### 8.3. Các sự kiện không cần độc lập để dùng hợp xác suất

Bất đẳng thức hợp xác suất không yêu cầu các sự kiện E_i độc lập. Đây là điểm khác với khuếch đại bằng đa số hoặc tích xác suất thất bại của các lần thử.

- Để nhân các xác suất thất bại qua nhiều lần lặp, cần độc lập hoặc cận xác suất có điều kiện thích hợp.
- Để cộng xác suất lỗi của nhiều truy vấn bằng hợp xác suất, không cần độc lập.

## 9. Nhiều giai đoạn trong một thuật toán

Một thuật toán có thể gồm nhiều thành phần ngẫu nhiên: lấy mẫu, chọn ứng viên, kiểm tra và xác minh. Nếu mỗi thành phần có thể gây lỗi, cần phân bổ ngân sách lỗi cho toàn quy trình.

Giả sử các sự kiện lỗi là E1,...,Em. Ta có:

\[
\Pr(\text{ít nhất một giai đoạn lỗi})
\leq\sum_{i=1}^{m}\Pr(E_i)
\]

Nếu chọn các cận \(\delta_i\) sao cho tổng không vượt δ, xác suất lỗi toàn thuật toán không vượt δ.

### 9.1. Cận thành phần có thể phụ thuộc kích thước

Một giai đoạn có thể cần độ tin cậy cao hơn vì nó xử lý nhiều phần tử hoặc được gọi nhiều lần. Khi đó, ngân sách lỗi nên phụ thuộc số lần gọi.

Ví dụ, nếu một bước kiểm tra được gọi n lần và mỗi lần có lỗi tối đa \(\delta/n\), hợp xác suất cho cận tổng không vượt δ.

### 9.2. Kết hợp với vòng lặp

Nếu thuật toán lặp một phép thử đến khi đạt điều kiện, cần phân biệt:

- Xác suất không tìm được ứng viên sau r vòng.
- Xác suất một ứng viên được chấp nhận nhưng sai.
- Xác suất toàn thuật toán vượt giới hạn thời gian.

Đây là các sự kiện khác nhau. Có thể cần một ngân sách xác suất riêng cho mỗi loại.

### 9.3. Lỗi trong quá trình dừng sớm

Nếu thuật toán dừng ngay khi một kiểm tra ngẫu nhiên báo thành công, cần chứng minh kiểm tra đó không thể chấp nhận sai hoặc xác suất chấp nhận sai đã được đưa vào ngân sách lỗi.

Dừng sớm có thể giảm thời gian nhưng không tự bảo toàn tính đúng nếu điều kiện chấp nhận chưa được xác minh.

## 10. Khuếch đại bằng đa số: ví dụ số

Giả sử mỗi lần chạy độc lập trả lời đúng với xác suất ít nhất 2/3. Ta lấy đa số trong r lần chạy, với r lẻ.

Ta có:

\[
\gamma=\frac23-\frac12=\frac16
\]

Theo Hoeffding:

\[
\Pr(\text{đa số sai})\leq e^{-r/18}
\]

Muốn lỗi không vượt \(10^{-6}\):

\[
e^{-r/18}\leq10^{-6}
\]

Suy ra:

\[
r\geq18\ln(10^6)
\]

Vì \(\ln(10^6)=6\ln10\) xấp xỉ 13,82, ta cần:

\[
r\geq248.7
\]

Chọn một số lẻ ít nhất bằng cận này, chẳng hạn r = 249, là đủ theo cận Hoeffding.

Cận này có thể bảo thủ. Nếu cần số lần lặp nhỏ nhất, tính tổng đuôi nhị thức:

\[
\sum_{j=(r+1)/2}^{r}
\binom rj
\left(\frac13\right)^j
\left(\frac23\right)^{r-j}
\]

và tìm r nhỏ nhất làm tổng không vượt \(10^{-6}\).

### 10.1. Diễn giải kết quả

Không nên diễn giải “249 lần chạy làm xác suất sai đúng bằng \(10^{-6}\)”. Kết luận đúng là cận đã chứng minh bảo đảm xác suất sai **không vượt** mức mục tiêu.

Cận xác suất là một bảo đảm trên phân phối random bits theo giả định độc lập, không phải dự đoán rằng mọi bộ dữ liệu thực nghiệm sẽ quan sát đúng tỷ lệ lỗi đó.

## 11. Ảnh hưởng đến thời gian, bộ nhớ và I/O

Khuếch đại cải thiện xác suất nhưng phải trả thêm tài nguyên.

Giả sử một lần chạy có:

- Thời gian tối đa T(n).
- Bộ nhớ M(n).
- Kích thước dữ liệu đầu vào n.
- Kích thước đầu ra hoặc trạng thái kết quả B(n).

### 11.1. Chạy tuần tự

Nếu chạy r bản sao tuần tự, cận thời gian xấu nhất là:

\[
O(rT(n))
\]

Nếu mỗi bản sao dùng bộ nhớ M(n) và giải phóng trước lần tiếp theo, bộ nhớ có thể vẫn là O(M(n)) ngoài phần lưu kết quả tổng hợp.

Nếu phải giữ tất cả r kết quả để lấy đa số, bộ nhớ có thể tăng lên O(rB(n)). Có thể giảm bằng cách đếm phiếu trực tuyến nếu kết quả thuộc một miền nhỏ.

### 11.2. Chạy song song

Nếu có đủ r bộ xử lý và các lần chạy độc lập, thời gian song song lý tưởng có thể gần T(n), cộng chi phí khởi chạy và tổng hợp kết quả.

Tuy nhiên:

- Công việc tổng cộng vẫn là O(rT(n)).
- Bộ nhớ tổng có thể là O(rM(n)).
- Cần r luồng random bits độc lập.
- Tốc độ thực tế bị giới hạn bởi số lõi, băng thông bộ nhớ và chi phí điều phối.

Giảm thời gian tường không làm giảm tổng công việc tính toán.

### 11.3. I/O và dữ liệu lớn

Nếu mỗi lần lặp đọc lại toàn bộ dữ liệu từ đĩa, chi phí I/O có thể tăng gần tuyến tính theo r. Có thể giữ dữ liệu trong bộ nhớ và tái sử dụng nếu thuật toán không làm thay đổi trạng thái đầu vào.

Nếu các lần chạy tạo kết quả lớn, cần tính chi phí ghi và truyền tất cả kết quả. Với đa số trên câu trả lời YES/NO, chỉ cần giữ bộ đếm hai loại thay vì lưu toàn bộ lịch sử.

### 11.4. Tăng số mẫu

Với ước lượng trung bình, tăng m mẫu thường làm thời gian lấy mẫu tăng O(m). Nếu xử lý trực tuyến, chỉ cần lưu tổng và số mẫu, nên bộ nhớ phụ O(1). Nếu phải lưu từng mẫu để phân tích lại, bộ nhớ là O(m).

Tăng độ tin cậy bằng cách tăng mẫu không miễn phí; cần đưa số mẫu vào độ phức tạp cuối cùng.

## 12. Khi nào khuếch đại không cải thiện bảo đảm?

Một số điều kiện thường bị bỏ qua khiến khuếch đại không hoạt động như dự kiến.

### 12.1. Xác suất đúng không vượt một nửa

Nếu một lần chạy có xác suất đúng đúng bằng 1/2 và không có thông tin bổ sung, đa số các lần chạy độc lập không tạo ra độ lệch về phía đáp án đúng. Cận Hoeffding với \(\gamma=0\) không giảm theo r.

Muốn dùng đa số, cần có một độ lệch dương:

\[
\Pr(\text{đúng})\geq\frac12+\gamma
\]

với \(\gamma>0\).

### 12.2. Các lần chạy phụ thuộc

Nếu các lần chạy dùng cùng random bits hoặc có tương quan mạnh, xác suất lỗi không nhất thiết giảm theo hàm mũ.

Cần chứng minh độc lập hoặc một điều kiện xác suất có điều kiện đủ để kiểm soát xác suất thất bại liên tiếp.

### 12.3. Quy tắc kết hợp không bảo toàn đáp án

Nếu thuật toán trả về cấu trúc phức tạp thay vì YES/NO, “lấy đa số” có thể không có nghĩa rõ ràng. Cần một phép kiểm tra hoặc bộ kết hợp có thể xác định kết quả nào được ủng hộ và chứng minh nó đúng.

Không nên lấy đa số từng trường trong một cấu trúc rồi mặc nhiên cho rằng cấu trúc kết hợp là hợp lệ.

### 12.4. Cận lỗi ban đầu không đồng đều

Nếu cận lỗi chỉ đúng trung bình theo phân phối đầu vào, một số đầu vào có thể có xác suất lỗi cao hơn. Lặp độc lập vẫn khuếch đại xác suất lỗi trung bình theo phân phối đó, nhưng không tạo ra bảo đảm đồng đều cho từng đầu vào.

### 12.5. Chi phí mỗi lần chạy không được kiểm soát

Nếu một lần chạy có thể tốn thời gian kỳ vọng vô hạn, chạy r lần không tự động tạo ra thời gian kỳ vọng hữu hạn. Khuếch đại xác suất đúng và khuếch đại bảo đảm thời gian là hai vấn đề cần phân tích riêng.

## 13. Chọn tham số theo yêu cầu ứng dụng

Một ứng dụng thường có ba thông số:

- Mức sai số hoặc xác suất lỗi tối đa δ.
- Độ chính xác cần đạt, chẳng hạn sai số tuyệt đối α.
- Ngân sách thời gian, bộ nhớ hoặc số lần truy vấn.

Cần chuyển các yêu cầu này thành tham số nội tại.

### 13.1. Bài toán quyết định có lỗi hai phía

Nếu mỗi lần chạy sai với xác suất không quá \(\varepsilon<1/2\), dùng đa số và chọn:

\[
r\geq
\frac{\ln(1/\delta)}
{2(1/2-\varepsilon)^2}
\]

Làm tròn lên số lẻ. Thời gian tuần tự tăng theo r.

### 13.2. Bài toán có lỗi một phía

Nếu một lần chạy chỉ có thể sai với xác suất \(\varepsilon\) theo một hướng và có phép OR/AND bảo toàn phía đúng, chọn:

\[
r\geq
\frac{\ln(1/\delta)}{\ln(1/\varepsilon)}
\]

### 13.3. Ước lượng trung bình

Nếu cần sai số tuyệt đối α và xác suất lỗi δ, theo Hoeffding có thể chọn:

\[
m\geq
\frac{\ln(2/\delta)}{2\alpha^2}
\]

### 13.4. Nhiều truy vấn

Nếu có N truy vấn và muốn xác suất lỗi toàn hệ thống không vượt δ, có thể đặt ngân sách mỗi truy vấn \(\delta/N\). Khi đó thay δ trong công thức khuếch đại bằng \(\delta/N\).

### 13.5. Ràng buộc thời gian

Nếu số lần lặp cần thiết vượt ngân sách thời gian, cần cân nhắc:

- Dùng thuật toán cơ sở có xác suất đúng cao hơn.
- Dùng cận lỗi chặt hơn nếu có thể chứng minh.
- Tăng số lõi để chạy song song.
- Chấp nhận một mức lỗi δ lớn hơn nếu yêu cầu ứng dụng cho phép.
- Dùng tham số nội tại hiệu quả hơn thay vì chạy lại toàn bộ thuật toán.

Không được tự ý nới mức lỗi mục tiêu; đó là một yêu cầu của bài toán hoặc ứng dụng.

## 14. Đo thực nghiệm mức bảo đảm sau khuếch đại

Thực nghiệm có thể kiểm tra cài đặt và quan sát chi phí, nhưng không thay thế chứng minh xác suất.

Một thiết kế đo phù hợp nên:

1. Cố định đầu vào khi muốn đo biến thiên do random bits.
2. Dùng seed độc lập cho các lần chạy.
3. Ghi số lần lặp r hoặc tham số m.
4. Ghi kết quả đúng/sai theo một bộ kiểm tra đáng tin cậy.
5. Ghi thời gian từng lần chạy và thời gian tổng.
6. Ghi bộ nhớ đỉnh và số byte I/O nếu liên quan.
7. Tách kết quả theo từng loại đầu vào hoặc kích thước.
8. Báo cáo số lần chạy, số lỗi quan sát được và khoảng tin cậy phù hợp.

### 14.1. Không quan sát thấy lỗi không có nghĩa xác suất lỗi bằng 0

Nếu chạy N lần mà không thấy lỗi, điều đó không chứng minh xác suất lỗi thật sự bằng 0. Nó chỉ cho biết mẫu quan sát chưa ghi nhận lỗi.

Với một phép thử Bernoulli, có thể dùng cận thống kê để mô tả xác suất lỗi tương thích với dữ liệu quan sát. Tuy nhiên, phải nêu mức tin cậy và giả định độc lập của các mẫu.

### 14.2. Ghi lại seed và phiên bản

Để tái lập, lưu:

- Seed hoặc định danh luồng random.
- Phiên bản thuật toán.
- Tham số khuếch đại.
- Đầu vào và cách sinh đầu vào.
- Cấu hình phần cứng/phần mềm.
- Kết quả kiểm tra và thời gian.

Nếu dùng chung seed giữa các lần lặp, cần xác nhận cách sinh luồng không làm các lần chạy phụ thuộc theo cách phá vỡ chứng minh.

## 15. Quy trình khuếch đại một bảo đảm xác suất

Khi cần đổi mức bảo đảm, hãy thực hiện theo trình tự:

1. **Xác định sự kiện lỗi.** Nêu rõ kết quả nào được tính là sai hoặc thất bại.
2. **Viết cận ban đầu.** Chẳng hạn xác suất lỗi không quá ε hoặc xác suất thành công ít nhất p.
3. **Xác định loại lỗi.** Lỗi một phía, hai phía hay ước lượng sai lệch.
4. **Chọn phép kết hợp.** Dùng OR, AND, đa số hoặc quy tắc phù hợp với cấu trúc đầu ra.
5. **Kiểm tra độc lập.** Xác nhận các lần chạy dùng random bits độc lập hoặc có cận xác suất có điều kiện phù hợp.
6. **Viết xác suất sau khuếch đại.** Dùng tích xác suất thất bại, tổng đuôi nhị thức hoặc cận Hoeffding/Chernoff.
7. **Giải bất đẳng thức theo tham số.** Tìm r hoặc m nhỏ nhất đủ để đạt δ.
8. **Phân bổ ngân sách lỗi.** Nếu có nhiều truy vấn hoặc nhiều giai đoạn, bảo đảm tổng các δ_i không vượt ngân sách toàn cục.
9. **Tính chi phí.** Cộng thời gian, bộ nhớ, số mẫu, I/O và chi phí tổng hợp kết quả.
10. **Đối chiếu với giới hạn ứng dụng.** Kiểm tra tham số có khả thi trong ngân sách tài nguyên.
11. **Đo thực nghiệm.** Dùng seed độc lập, kiểm tra kết quả và báo cáo cả lỗi quan sát lẫn thời gian.
12. **Phát biểu lại bảo đảm.** Nêu rõ xác suất lỗi mới, phạm vi đầu vào, giả định độc lập và chi phí tương ứng.

## 16. Bài tập tự kiểm tra

### Bài 1: Lặp đến khi có một lần thành công

Một phép thử độc lập có xác suất thành công ít nhất 1/4. Cần bao nhiêu lần thử để xác suất tất cả đều thất bại không quá \(1/64\)?

**Đáp án tham khảo:**

\[
(3/4)^r\leq1/64
\]

Suy ra:

\[
r\geq\frac{\ln64}{-\ln(3/4)}\approx14.46
\]

Do đó r = 15 là số nguyên nhỏ nhất đủ để thỏa bất đẳng thức.

### Bài 2: Đa số với xác suất đúng 2/3

Một thuật toán trả lời đúng với xác suất ít nhất 2/3 cho mỗi lần chạy độc lập. Độ lệch \(\gamma\) so với 1/2 bằng bao nhiêu?

**Đáp án tham khảo:**

\[
\gamma=2/3-1/2=1/6
\]

### Bài 3: Cận Hoeffding

Với xác suất đúng ít nhất \(1/2+\gamma\), cận lỗi đa số sau r lần chạy là gì?

**Đáp án tham khảo:**

\[
\Pr(\text{đa số sai})\leq e^{-2r\gamma^2}
\]

### Bài 4: Tính số lần lặp theo mức lỗi

Nếu xác suất lỗi sau đa số cần không vượt δ, biểu thức đủ cho r là gì?

**Đáp án tham khảo:**

\[
r\geq\frac{\ln(1/\delta)}{2\gamma^2}
\]

Làm tròn lên số nguyên lẻ.

### Bài 5: Chọn OR hay AND

Một thuật toán không bao giờ trả YES khi đáp án thật là NO, nhưng có thể bỏ sót YES. Nên kết hợp nhiều lần chạy bằng OR hay AND?

**Đáp án tham khảo:** Dùng OR: trả YES nếu ít nhất một lần chạy trả YES. Cách này giữ tính không có dương tính giả và giảm xác suất bỏ sót theo \(\varepsilon^r\) nếu các lần chạy độc lập.

### Bài 6: Lỗi dương tính giả

Một thuật toán luôn trả YES khi đáp án thật là YES, nhưng có thể trả YES sai khi đáp án thật là NO. Nên dùng quy tắc nào?

**Đáp án tham khảo:** Chỉ trả YES nếu tất cả lần chạy đều trả YES; tương đương trả NO nếu có ít nhất một lần chạy trả NO. Xác suất dương tính giả giảm theo \(\varepsilon^r\).

### Bài 7: Độc lập

Ba lần chạy cùng dùng một seed và cho cùng một kết quả. Có thể dùng cận nhị thức như thể ba lần chạy độc lập không?

**Đáp án tham khảo:** Không. Dùng cùng chuỗi random bits có thể làm kết quả phụ thuộc hoàn toàn. Cần seed/luồng độc lập hoặc một chứng minh xác suất có điều kiện khác.

### Bài 8: Số mẫu theo Hoeffding

Muốn ước lượng trung bình Bernoulli với sai số tuyệt đối α và xác suất lỗi không quá δ, số mẫu m cần thỏa bất đẳng thức nào?

**Đáp án tham khảo:**

\[
m\geq\frac{\ln(2/\delta)}{2\alpha^2}
\]

### Bài 9: Nhiều truy vấn

Có N truy vấn, mỗi truy vấn có xác suất lỗi tối đa \(\delta/N\). Cận xác suất có ít nhất một truy vấn sai là bao nhiêu?

**Đáp án tham khảo:** Theo hợp xác suất, không vượt N lần \(\delta/N\), tức δ. Không cần giả định các truy vấn độc lập.

### Bài 10: Chi phí tuần tự

Một lần chạy tốn O(T(n)) thời gian. Nếu khuếch đại bằng r lần chạy tuần tự, thời gian xấu nhất là bao nhiêu?

**Đáp án tham khảo:** O(rT(n)), chưa tính chi phí khởi tạo và tổng hợp kết quả nếu các chi phí đó có bậc khác.

### Bài 11: Xác suất đúng bằng một nửa

Nếu mỗi lần chạy độc lập đúng với xác suất đúng bằng 1/2, lấy đa số có làm xác suất đúng tiến gần 1 không?

**Đáp án tham khảo:** Không. Không có độ lệch dương so với 1/2; các lần chạy không mang thông tin thiên về đáp án đúng.

### Bài 12: Phân bổ lỗi

Một quy trình có bốn giai đoạn, mỗi giai đoạn có xác suất lỗi không quá \(\delta/4\). Cận xác suất toàn quy trình có ít nhất một lỗi là gì?

**Đáp án tham khảo:** Theo hợp xác suất, không vượt tổng bốn cận, tức δ. Không cần các giai đoạn độc lập.

## 17. Ghi nhớ

Khuếch đại cho phép chuyển một bảo đảm xác suất ban đầu thành mức lỗi nhỏ hơn bằng cách lặp độc lập hoặc tăng tham số nội tại. Với một phép thử thành công xác suất ít nhất p, xác suất không thành công sau r lần độc lập không vượt:

\[
(1-p)^r
\]

Với thuật toán hai phía có xác suất đúng ít nhất \(1/2+\gamma\), lấy đa số trong r lần độc lập cho cận:

\[
\Pr(\text{đa số sai})\leq e^{-2r\gamma^2}
\]

Với lỗi một phía, OR hoặc AND phù hợp có thể giảm xác suất lỗi thành \(\varepsilon^r\). Với ước lượng trung bình Bernoulli, tăng số mẫu theo:

\[
m\geq\frac{\ln(2/\delta)}{2\alpha^2}
\]

đủ để bảo đảm sai số tuyệt đối không vượt α với xác suất ít nhất \(1-\delta\), theo Hoeffding.

Mọi kết luận khuếch đại đều phụ thuộc vào giả định về tính độc lập hoặc cận xác suất có điều kiện, quy tắc kết hợp và phạm vi đầu vào của bảo đảm ban đầu. Khi có nhiều truy vấn hoặc nhiều giai đoạn, hãy phân bổ ngân sách lỗi và dùng hợp xác suất để kiểm soát rủi ro toàn cục.

Cuối cùng, giảm xác suất lỗi làm tăng tài nguyên. Cần tính thời gian tuần tự, công việc song song, bộ nhớ, số mẫu và I/O. Một kết quả phân tích đầy đủ phải nêu cả mức bảo đảm mới lẫn chi phí cần trả để đạt được nó.
