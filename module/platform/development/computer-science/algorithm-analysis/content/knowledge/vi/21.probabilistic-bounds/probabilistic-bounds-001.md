# Vì sao biết kỳ vọng chưa đủ để chặn một lần chạy chậm

Kỳ vọng thời gian chạy cho biết chi phí trung bình theo xác suất của các lựa chọn ngẫu nhiên, nhưng không mô tả đầy đủ khả năng một lần chạy riêng lẻ rất chậm. Một thuật toán có thời gian kỳ vọng nhỏ vẫn có thể có một số lần chạy hiếm nhưng cực kỳ tốn kém. Muốn khẳng định thuật toán hoàn thành trong một ngưỡng với xác suất cao, ta cần phân tích đuôi phân bố (tail bound), tức xác suất thời gian hoặc chi phí vượt ngưỡng.

Bất đẳng thức Markov chuyển một cận kỳ vọng thành một cận xác suất tổng quát. Tuy nhiên, cận này thường chỉ giảm theo nghịch đảo của hệ số vượt ngưỡng. Muốn có xác suất thất bại giảm theo hàm mũ hoặc một bảo đảm mạnh hơn, ta thường cần thêm thông tin như phương sai, tính độc lập hoặc hàm sinh moment. Chebyshev, Chernoff và phép chặn hợp (union bound) cung cấp những công cụ như vậy trong các điều kiện tương ứng.

Bài học thuộc chương **Cận xác suất** của học phần phân tích tính đúng đắn, thời gian và bộ nhớ của thuật toán. Học phần kết hợp ký pháp tiệm cận, phân tích vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất, đồng thời xét cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm. Sau bài học, người học có thể:

- Giải thích vì sao kỳ vọng không phải là bảo đảm cho từng lần chạy.
- Dùng Markov để chặn xác suất vượt ngưỡng từ kỳ vọng.
- Dùng Chebyshev khi biết phương sai.
- Dùng Chernoff cho tổng các biến Bernoulli độc lập và các biến phù hợp.
- Kết hợp nhiều sự kiện xấu bằng union bound.
- Phân biệt cận xác suất, cận kỳ vọng và cận xấu nhất.
- Diễn giải đúng cụm từ “với xác suất cao” trong phân tích thuật toán.

## 1. Kỳ vọng mô tả điều gì?

Gọi \(T\) là thời gian chạy của một thuật toán ngẫu nhiên trên một đầu vào đã cố định. \(T\) là biến ngẫu nhiên không âm. Nếu thời gian có các giá trị rời rạc:

\[
\mathbb E[T]=\sum_t t\Pr(T=t)
\]

Kỳ vọng là trung bình có trọng số theo xác suất. Những lần chạy rất chậm vẫn góp phần vào kỳ vọng, nhưng ảnh hưởng của chúng phụ thuộc xác suất xảy ra.

Ví dụ, một thuật toán có thể chạy:

- Trong 1 đơn vị thời gian với xác suất \(0,99\).
- Trong 101 đơn vị thời gian với xác suất \(0,01\).

Kỳ vọng là:

\[
\mathbb E[T]=0,99\cdot1+0,01\cdot101=2
\]

Kỳ vọng bằng 2 không có nghĩa mọi lần chạy đều hoàn thành trong 2 đơn vị thời gian. Một phần trăm số lần chạy mất 101 đơn vị.

### 1.1. Kỳ vọng không phải phân vị

Các đại lượng sau trả lời những câu hỏi khác nhau:

- **Kỳ vọng:** trung bình có trọng số xác suất của thời gian chạy.
- **Trung vị:** ngưỡng mà ít nhất một nửa xác suất nằm ở mỗi phía.
- **Phân vị 99%:** ngưỡng mà xác suất thời gian không vượt ngưỡng đạt ít nhất 99%.
- **Cận xấu nhất:** giới hạn cho mọi lần chạy hợp lệ.
- **Cận xác suất:** khẳng định xác suất vượt một ngưỡng không lớn hơn một giá trị đã cho.

Một ứng dụng tương tác có thể quan tâm phân vị 99% hoặc 99,9%, vì một số ít lần chạy chậm vẫn ảnh hưởng đến trải nghiệm. Một bài phân tích thuật toán cần nói rõ đang đưa ra loại bảo đảm nào.

## 2. Một kỳ vọng nhỏ vẫn có thể đi cùng đuôi dài

Xét biến ngẫu nhiên:

\[
T=
\begin{cases}
0,&\text{với xác suất }1-\frac{\mu}{M}\\
M,&\text{với xác suất }\frac{\mu}{M}
\end{cases}
\]

với \(M\geq\mu>0\). Khi đó:

\[
\mathbb E[T]
=0\left(1-\frac{\mu}{M}\right)
+M\frac{\mu}{M}
=\mu
\]

Kỳ vọng luôn bằng \(\mu\), dù ta có thể chọn \(M\) rất lớn. Xác suất gặp chi phí \(M\) là \(\mu/M\), nhỏ dần khi \(M\) tăng.

Ví dụ này cho thấy chỉ biết kỳ vọng không xác định được mức độ nghiêm trọng của lần chạy chậm. Nếu muốn khẳng định xác suất thời gian vượt một ngưỡng cụ thể, cần dùng một bất đẳng thức xác suất hoặc biết thêm cấu trúc phân bố.

### 2.1. Một bảo đảm không thể suy ra từ kỳ vọng

Từ \(\mathbb E[T]\leq\mu\), ta không thể tự kết luận:

- Mọi lần chạy đều có \(T\leq c\mu\) với một hằng số cố định \(c\).
- Xác suất chạy chậm giảm theo hàm mũ theo kích thước đầu vào.
- Phân vị 99% nằm dưới một hằng số nhân với kỳ vọng.
- Hai lần chạy độc lập có cùng thời gian.

Mỗi kết luận cần thêm giả định hoặc chứng minh riêng.

## 3. “Với xác suất cao” phải gắn với ngưỡng và xác suất

Một phát biểu xác suất hữu ích có dạng:

\[
\Pr(T(n)>g(n))\leq\delta(n)
\]

Trong đó:

- \(g(n)\) là ngưỡng thời gian hoặc chi phí.
- \(\delta(n)\) là xác suất vượt ngưỡng.

Ta nói \(T(n)\leq g(n)\) với xác suất cao nếu \(\delta(n)\) đủ nhỏ theo quy ước của bài toán. Trong phân tích thuật toán, một dạng thường gặp là: với một hằng số \(d>0\) đã chọn, tồn tại \(n_0\) sao cho:

\[
\Pr(T(n)>g(n))\leq n^{-d}
\]

với mọi \(n\geq n_0\). Khi đó, xác suất vượt ngưỡng giảm ít nhất theo nghịch đảo đa thức \(n^{-d}\). Nếu muốn một bảo đảm cho mọi số mũ \(d\), thường phải cho phép hằng số trong ngưỡng \(g_d(n)\) phụ thuộc vào \(d\), thay vì mặc định cùng một ngưỡng cố định đáp ứng mọi mức xác suất.

Một cách viết khác dùng \(1-n^{-c}\) làm xác suất thuật toán đạt ngưỡng. Cần kiểm tra rõ biến cố được mô tả là “vượt ngưỡng” hay “không vượt ngưỡng” để tránh đảo dấu.

Không có một định nghĩa duy nhất cho cụm từ “xác suất cao” trong mọi ngữ cảnh. Vì vậy, báo cáo nên ghi cụ thể hàm \(\delta(n)\), thay vì chỉ dùng cụm từ này.

## 4. Bất đẳng thức Markov

Markov là công cụ cơ bản nhất để chuyển kỳ vọng thành cận xác suất.

**Phát biểu:** Nếu \(T\geq0\) và \(a>0\), thì:

\[
\boxed{\Pr(T\geq a)\leq\frac{\mathbb E[T]}a}
\]

Nếu biết \(\mathbb E[T]\leq\mu\), ta có:

\[
\Pr(T\geq a)\leq\frac{\mu}{a}
\]

### 4.1. Chứng minh Markov

Vì \(T\) không âm, trên biến cố \(T\geq a\), giá trị của \(T\) ít nhất bằng \(a\). Do đó:

\[
T\geq a\cdot\mathbf 1_{\{T\geq a\}}
\]

Trong đó \(\mathbf 1_A\) là biến chỉ báo bằng 1 nếu biến cố \(A\) xảy ra và bằng 0 nếu không.

Lấy kỳ vọng hai vế:

\[
\mathbb E[T]
\geq a\,\mathbb E[\mathbf 1_{\{T\geq a\}}]
\]

Mà kỳ vọng của biến chỉ báo chính là xác suất biến cố:

\[
\mathbb E[\mathbf 1_{\{T\geq a\}}]
=\Pr(T\geq a)
\]

Suy ra:

\[
\mathbb E[T]\geq a\Pr(T\geq a)
\]

và chia hai vế cho \(a\) thu được bất đẳng thức Markov.

### 4.2. Dùng hệ số vượt ngưỡng

Đặt \(a=k\mu\), với \(k>0\), ta có:

\[
\boxed{\Pr(T\geq k\mu)\leq\frac1k}
\]

Nếu kỳ vọng thời gian không vượt \(10\) mili giây, Markov cho:

- Xác suất thời gian ít nhất 100 ms không vượt \(10/100=0,1\).
- Xác suất thời gian ít nhất 1.000 ms không vượt \(10/1000=0,01\).

Đây là cận trên, không phải xác suất thực tế. Thuật toán có thể tốt hơn rất nhiều so với cận Markov.

### 4.3. Áp dụng vào cận kỳ vọng theo kích thước

Giả sử với mọi đầu vào kích thước \(n\):

\[
\mathbb E[T(n)]\leq c f(n)
\]

Khi đó:

\[
\Pr(T(n)\geq kf(n))\leq\frac ck
\]

Muốn xác suất vượt ngưỡng không quá \(n^{-d}\), có thể chọn \(k=cn^d\), dẫn đến ngưỡng:

\[
T(n)<c n^d f(n)
\]

với xác suất ít nhất \(1-n^{-d}\), theo cận Markov. Đây có thể là ngưỡng lớn hơn nhiều so với \(f(n)\). Markov thường không đủ để chứng minh thời gian \(O(f(n))\) với xác suất cao.

## 5. Markov có thể chặt đến mức nào?

Với biến ngẫu nhiên ở mục 2, chọn \(a=M\) và \(\mathbb E[T]=\mu\):

\[
\Pr(T\geq M)=\frac{\mu}{M}
=\frac{\mathbb E[T]}M
\]

Markov đạt dấu bằng. Vì vậy, nếu chỉ biết biến không âm và kỳ vọng, không thể kỳ vọng một cận tổng quát tốt hơn Markov cho mọi phân bố.

Muốn có cận chặt hơn, phải khai thác thông tin bổ sung, chẳng hạn:

- Phương sai hoặc moment bậc cao.
- Các thành phần độc lập.
- Mỗi biến thành phần bị chặn.
- Hàm sinh moment có thể kiểm soát.
- Cấu trúc cụ thể của thuật toán và cách các lựa chọn ngẫu nhiên ảnh hưởng đến chi phí.

## 6. Bất đẳng thức Chebyshev

Markov chỉ dùng tính không âm và kỳ vọng. Nếu biết thêm phương sai, ta có thể chặn xác suất lệch khỏi kỳ vọng.

Gọi:

\[
\mu=\mathbb E[T],\qquad
\sigma^2=\operatorname{Var}(T)
=\mathbb E[(T-\mu)^2]
\]

Chebyshev phát biểu:

\[
\boxed{
\Pr(|T-\mu|\geq a)
\leq\frac{\sigma^2}{a^2}
}
\]

với \(a>0\).

### 6.1. Chứng minh từ Markov

Biến ngẫu nhiên \((T-\mu)^2\) không âm. Áp dụng Markov:

\[
\Pr((T-\mu)^2\geq a^2)
\leq\frac{\mathbb E[(T-\mu)^2]}{a^2}
\]

Theo định nghĩa phương sai:

\[
\Pr(|T-\mu|\geq a)
\leq\frac{\sigma^2}{a^2}
\]

### 6.2. Diễn giải theo độ lệch chuẩn

Chọn \(a=k\sigma\):

\[
\Pr(|T-\mu|\geq k\sigma)\leq\frac1{k^2}
\]

Ví dụ, xác suất lệch khỏi kỳ vọng ít nhất 5 độ lệch chuẩn không vượt:

\[
\frac1{25}=0,04
\]

Cận này không cần phân bố chuẩn và không cần các phép thử độc lập. Đổi lại, nó thường lỏng hơn cận dành cho phân bố có cấu trúc mạnh.

### 6.3. Giới hạn của Chebyshev

Chebyshev chặn hai phía: cả trường hợp nhỏ hơn kỳ vọng lẫn lớn hơn kỳ vọng. Nếu chỉ quan tâm thời gian chạy vượt ngưỡng, có thể dùng bất đẳng thức một phía như Cantelli:

\[
\Pr(T-\mu\geq a)
\leq\frac{\sigma^2}{\sigma^2+a^2}
\]

Nhưng Chebyshev thường đủ cho bước nhập môn. Cần nhớ rằng biết kỳ vọng mà không biết phương sai thì không thể áp dụng cận Chebyshev một cách hữu ích.

## 7. Tổng các biến ngẫu nhiên độc lập

Nhiều thuật toán có tổng chi phí gồm nhiều phần đóng góp:

\[
X=X_1+X_2+\cdots+X_n
\]

Ví dụ:

- \(X_i=1\) nếu phần tử thứ \(i\) có một thuộc tính được chọn ngẫu nhiên, ngược lại bằng 0.
- \(X_i\) là số lần một thao tác cụ thể xảy ra trong bước thứ \(i\).
- \(X_i\) là chi phí xử lý một mục dữ liệu, trong một mô hình mà các lựa chọn độc lập.

Kỳ vọng luôn có tính tuyến tính:

\[
\mathbb E[X]=\sum_i\mathbb E[X_i]
\]

Tính tuyến tính của kỳ vọng không yêu cầu độc lập.

Phương sai của tổng có dạng:

\[
\operatorname{Var}(X)
=\sum_i\operatorname{Var}(X_i)
+2\sum_{i<j}\operatorname{Cov}(X_i,X_j)
\]

Nếu các biến độc lập đôi một, các hiệp phương sai bằng 0 và:

\[
\operatorname{Var}(X)=\sum_i\operatorname{Var}(X_i)
\]

Độc lập giúp kiểm soát độ phân tán của tổng. Tuy nhiên, để có cận đuôi mạnh như Chernoff, ta thường cần điều kiện độc lập và bị chặn cụ thể.

## 8. Bất đẳng thức Chernoff

Chernoff thường được dùng để chặn đuôi của tổng các biến Bernoulli độc lập.

Giả sử \(X_1,\ldots,X_n\) độc lập, mỗi biến nhận giá trị 0 hoặc 1. Đặt:

\[
X=\sum_{i=1}^nX_i,\qquad
\mu=\mathbb E[X]
=\sum_{i=1}^n\Pr(X_i=1)
\]

Với \(\delta>0\), một dạng cận Chernoff phía trên là:

\[
\boxed{
\Pr(X\geq(1+\delta)\mu)
\leq
\left(\frac{e^\delta}{(1+\delta)^{1+\delta}}\right)^\mu
}
\]

Một dạng đơn giản hơn:

\[
\Pr(X\geq(1+\delta)\mu)
\leq
\exp\left(-\frac{\mu\delta^2}{2+\delta}\right)
\]

Với \(0<\delta\leq1\), ta có cận quen thuộc:

\[
\Pr(X\geq(1+\delta)\mu)
\leq\exp\left(-\frac{\mu\delta^2}{3}\right)
\]

Với \(0<\delta<1\), một cận phía dưới là:

\[
\Pr(X\leq(1-\delta)\mu)
\leq\exp\left(-\frac{\mu\delta^2}{2}\right)
\]

Điểm đáng chú ý là xác suất giảm theo hàm mũ của \(\mu\delta^2\), mạnh hơn cận nghịch đảo của Markov khi các giả định được thỏa mãn.

## 9. Ví dụ tung đồng xu

Tung đồng xu công bằng \(n=10\,000\) lần, gọi \(X_i=1\) nếu lần tung thứ \(i\) ra mặt ngửa và 0 nếu ra mặt sấp. Các biến độc lập và:

\[
\mu=\mathbb E[X]=10\,000\cdot\frac12=5\,000
\]

Ta muốn chặn xác suất số mặt ngửa vượt 5.500:

\[
5\,500=(1+0,1)\cdot5\,000
\]

Do \(\delta=0,1\leq1\), Chernoff cho:

\[
\Pr(X\geq5\,500)
\leq\exp\left(
-\frac{5\,000\cdot0,1^2}{3}
\right)
\]

\[
=\exp(-16,666\ldots)
\]

Cận này rất nhỏ. Nó cho thấy tổng của nhiều biến độc lập bị chặn thường tập trung quanh kỳ vọng.

Markov chỉ cho:

\[
\Pr(X\geq5\,500)\leq\frac{5\,000}{5\,500}
\]

Cận Markov lớn hơn 0,9 và hầu như không hữu ích trong ví dụ này. Chernoff khai thác tính độc lập và cấu trúc Bernoulli để có cận mạnh hơn.

## 10. Vì sao độc lập quan trọng?

Không thể áp dụng Chernoff chỉ vì một biến được viết thành tổng:

\[
X=X_1+\cdots+X_n
\]

Nếu các biến phụ thuộc mạnh, tổng có thể dao động lớn dù mỗi thành phần có kỳ vọng nhỏ.

Ví dụ, lấy một biến Bernoulli \(Z\) với xác suất \(1/2\), rồi đặt:

\[
X_1=X_2=\cdots=X_n=Z
\]

Mỗi biến có kỳ vọng \(1/2\), nên:

\[
\mathbb E[X]=n/2
\]

Nhưng \(X\) chỉ nhận 0 hoặc \(n\), mỗi giá trị với xác suất \(1/2\). Xác suất \(X\) đạt \(n\) là \(1/2\), không giảm theo hàm mũ của \(n\).

Các biến hoàn toàn phụ thuộc vì cùng lấy giá trị từ \(Z\). Cận Chernoff cho tổng Bernoulli độc lập không áp dụng trong trường hợp này.

Nếu thuật toán tạo các biến phụ thuộc, cần chứng minh một dạng tập trung khác phù hợp, hoặc xây dựng lại phân tích để tìm các nhóm độc lập hay điều kiện martingale.

## 11. Hàm sinh moment và ý tưởng của Chernoff

Với biến ngẫu nhiên \(X\) và \(\lambda>0\), áp dụng Markov cho \(e^{\lambda X}\):

\[
\Pr(X\geq a)
=\Pr(e^{\lambda X}\geq e^{\lambda a})
\leq e^{-\lambda a}\mathbb E[e^{\lambda X}]
\]

Do đó:

\[
\boxed{
\Pr(X\geq a)
\leq
\inf_{\lambda>0}
e^{-\lambda a}\mathbb E[e^{\lambda X}]
}
\]

Hàm:

\[
M_X(\lambda)=\mathbb E[e^{\lambda X}]
\]

được gọi là hàm sinh moment (moment-generating function) khi tồn tại trong miền đang xét.

Nếu \(X\) là tổng các biến độc lập:

\[
X=\sum_iX_i
\]

thì:

\[
\mathbb E[e^{\lambda X}]
=\prod_i\mathbb E[e^{\lambda X_i}]
\]

Tích này dễ kiểm soát hơn kỳ vọng của một tổng phụ thuộc tùy ý. Chọn \(\lambda\) phù hợp và tối ưu cận tạo ra các dạng Chernoff.

Không cần tự suy ra Chernoff trong mọi bài toán. Điều quan trọng là hiểu nguồn gốc của cận: Markov áp dụng cho hàm mũ của biến tổng, còn độc lập cho phép phân tích hàm sinh moment thành tích.

## 12. Union bound: kết hợp nhiều sự kiện xấu

Giả sử một thuật toán có \(n\) sự kiện xấu \(A_1,\ldots,A_n\), và ta muốn xác suất ít nhất một sự kiện xảy ra. Union bound cho:

\[
\boxed{
\Pr\left(\bigcup_{i=1}^{n}A_i\right)
\leq\sum_{i=1}^{n}\Pr(A_i)
}
\]

Không cần các sự kiện độc lập.

Nếu mỗi sự kiện có:

\[
\Pr(A_i)\leq\frac{\delta}{n}
\]

thì:

\[
\Pr(\text{có ít nhất một sự kiện xấu})
\leq\delta
\]

Đây là cách phổ biến để chuyển bảo đảm cho một phần tử hoặc một bước thành bảo đảm cho toàn bộ thuật toán.

### 12.1. Ví dụ kiểm tra nhiều điều kiện

Một thuật toán xử lý \(n\) đối tượng. Với mỗi đối tượng \(i\), xác suất nó vượt ngân sách riêng là không quá \(1/n^3\). Gọi \(A_i\) là biến cố đối tượng \(i\) vượt ngân sách.

Không cần giả định các \(A_i\) độc lập:

\[
\Pr(\exists i:A_i)
\leq\sum_{i=1}^n\Pr(A_i)
\leq n\cdot\frac1{n^3}
=\frac1{n^2}
\]

Vậy xác suất không đối tượng nào vượt ngân sách ít nhất là \(1-1/n^2\).

Union bound có thể lỏng nếu các sự kiện chồng lấp nhiều, nhưng luôn là cận hợp lệ.

## 13. Từ cận cho từng bước đến cận cho toàn thuật toán

Giả sử thuật toán có \(n\) vòng lặp và ở vòng \(i\), xác suất xảy ra một sự kiện xấu là \(\delta_i\). Gọi \(A_i\) là biến cố xấu ở vòng đó. Xác suất có ít nhất một vòng xấu:

\[
\Pr\left(\bigcup_{i=1}^nA_i\right)
\leq\sum_{i=1}^n\delta_i
\]

Nếu muốn xác suất lỗi tổng không vượt \(\delta\), có thể phân bổ ngân sách:

\[
\sum_{i=1}^n\delta_i\leq\delta
\]

Một lựa chọn đơn giản là \(\delta_i=\delta/n\), nhưng có thể phân bổ không đều nếu các bước có mức độ rủi ro khác nhau.

Trong phân tích thuật toán, cách làm này hữu ích khi:

- Mỗi vòng chọn mẫu ngẫu nhiên.
- Mỗi phần tử có xác suất va chạm hoặc vượt ngưỡng.
- Mỗi lần thử có xác suất thất bại nhỏ.
- Nhiều cấu trúc con phải cùng thỏa một tính chất.

## 14. Áp dụng vào thời gian chạy thuật toán

Gọi \(T(n)\) là thời gian chạy ngẫu nhiên trên đầu vào kích thước \(n\). Nếu chỉ biết:

\[
\mathbb E[T(n)]=O(n\log n)
\]

thì Markov cho một cận dạng:

\[
\Pr(T(n)\geq k n\log n)=O(1/k)
\]

Muốn chứng minh:

\[
\Pr(T(n)>c n\log n)\leq n^{-d}
\]

với \(c\) cố định, Markov nói chung không đủ. Ta cần phân tích cấu trúc ngẫu nhiên của thuật toán, chẳng hạn:

- Biểu diễn thời gian thành tổng các biến chỉ báo.
- Chứng minh các biến độc lập hoặc có quan hệ phụ thuộc được kiểm soát.
- Dùng Chernoff, Hoeffding hoặc bất đẳng thức phù hợp.
- Chặn các sự kiện xấu theo từng bước rồi dùng union bound.
- Dùng martingale nếu các lựa chọn phụ thuộc lịch sử nhưng có kỳ vọng có điều kiện được kiểm soát.

### 14.1. Ví dụ với số lần thử độc lập

Giả sử một thuật toán thực hiện \(n\) phép thử độc lập. Mỗi phép thử thành công với xác suất \(p\), và \(X\) là số lần thành công:

\[
X=\sum_{i=1}^nX_i,\qquad
\mathbb E[X]=np
\]

Nếu thời gian xử lý tỷ lệ với số lần thành công hoặc số sự kiện được ghi nhận, Chernoff có thể chặn xác suất tổng số sự kiện lệch nhiều khỏi kỳ vọng.

Nếu thời gian mỗi phép thử có chi phí biến thiên, cần mô hình hóa biến chi phí đó; không thể tự động áp dụng Chernoff cho tổng các chi phí tùy ý chỉ vì các phép thử độc lập.

## 15. Phân biệt ba lớp bảo đảm

| Loại bảo đảm | Phát biểu | Cần biết |
|---|---|---|
| Kỳ vọng | \(\mathbb E[T]\leq\mu\) | Phân bố hoặc cận kỳ vọng |
| Xác suất vượt ngưỡng | \(\Pr(T\geq a)\leq\delta\) | Markov, phương sai, độc lập hoặc cấu trúc khác |
| Xấu nhất | \(T\leq B\) với mọi lần chạy | Chứng minh cho mọi lựa chọn hợp lệ |

Các bảo đảm này không thay thế lẫn nhau:

- Cận xấu nhất \(B\) cho ta một giới hạn chắc chắn.
- Cận kỳ vọng mô tả chi phí trung bình theo ngẫu nhiên.
- Cận xác suất mô tả khả năng vượt một ngưỡng cụ thể.

Một thuật toán có thể có cận kỳ vọng tốt nhưng cận xấu nhất rất lớn. Một thuật toán khác có cận xấu nhất vừa phải nhưng kỳ vọng gần cận đó. Việc chọn thuật toán phụ thuộc yêu cầu về thông lượng, độ trễ và mức rủi ro chấp nhận được.

## 16. Một ví dụ so sánh Markov và Chernoff

Giả sử \(X\) là số yêu cầu lỗi trong \(n=10\,000\) yêu cầu độc lập, mỗi yêu cầu lỗi với xác suất \(p=0,01\). Khi đó:

\[
\mu=\mathbb E[X]=np=100
\]

Ta muốn chặn xác suất có ít nhất 150 lỗi. Vì:

\[
150=(1+0,5)\mu
\]

Markov cho:

\[
\Pr(X\geq150)\leq\frac{100}{150}=\frac23
\]

Chernoff với \(\delta=0,5\) cho:

\[
\Pr(X\geq150)
\leq\exp\left(-\frac{100\cdot0,5^2}{3}\right)
=\exp(-8,333\ldots)
\]

Cận Chernoff nhỏ hơn đáng kể. Lý do là \(X\) là tổng các biến Bernoulli độc lập; giả định này cung cấp thông tin mà Markov không sử dụng.

## 17. Chọn công cụ xác suất phù hợp

| Thông tin có sẵn | Công cụ phù hợp | Cận điển hình |
|---|---|---|
| Chỉ biết \(T\geq0\) và \(\mathbb E[T]\) | Markov | \(\Pr(T\geq a)\leq\mathbb E[T]/a\) |
| Biết kỳ vọng và phương sai | Chebyshev | \(\Pr(|T-\mu|\geq a)\leq\sigma^2/a^2\) |
| Tổng biến Bernoulli độc lập | Chernoff | Đuôi giảm theo hàm mũ |
| Nhiều biến cố xấu, không cần độc lập | Union bound | Xác suất hợp không vượt tổng xác suất |
| Biết hàm sinh moment | Chernoff/MGF | Tối ưu theo tham số \(\lambda\) |
| Các bước phụ thuộc nhưng có kỳ vọng có điều kiện được kiểm soát | Martingale bounds | Cần điều kiện và bất đẳng thức tương ứng |

Không nên chọn bất đẳng thức chỉ vì nó cho kết quả đẹp. Trước tiên hãy kiểm tra giả định của bất đẳng thức có đúng với biến ngẫu nhiên của thuật toán hay không.

## 18. Quy trình chứng minh một cận đuôi

Khi muốn chứng minh một thuật toán chạy dưới ngưỡng \(g(n)\) với xác suất ít nhất \(1-\delta(n)\), hãy làm theo các bước:

1. Định nghĩa rõ biến ngẫu nhiên cần chặn: thời gian, số phép so sánh, số va chạm hay số lỗi.
2. Cố định đầu vào hoặc nêu phân bố đầu vào nếu có.
3. Xác định ngẫu nhiên đến từ lựa chọn nào.
4. Tính kỳ vọng và các đại lượng bổ sung như phương sai.
5. Nếu dùng Chernoff, chứng minh các biến thành phần độc lập và bị chặn theo điều kiện cần.
6. Chọn ngưỡng \(g(n)\) và tham số của bất đẳng thức.
7. Nếu có nhiều biến cố xấu, dùng union bound để cộng xác suất.
8. Kiểm tra cận cuối có thực sự đạt \(\delta(n)\) mong muốn không.
9. Tách cận xác suất khỏi cận xấu nhất của một lần chạy.
10. Nêu rõ các giả định còn lại về bộ sinh ngẫu nhiên, đối thủ và mô hình chi phí.

Một chứng minh tốt không chỉ ghi tên Markov hoặc Chernoff. Nó phải chỉ ra biến nào được đưa vào bất đẳng thức và vì sao mọi giả định đều được thỏa.

## 19. Những lỗi thường gặp

- **Suy ra mọi lần chạy gần kỳ vọng.** Kỳ vọng không giới hạn trực tiếp một lần chạy cụ thể.
- **Dùng Markov như một cận hàm mũ.** Markov chỉ cho cận nghịch đảo theo ngưỡng.
- **Áp dụng Chebyshev mà không biết phương sai.** Cần có cận \(\operatorname{Var}(T)\).
- **Áp dụng Chernoff cho các biến phụ thuộc.** Tổng các biến phụ thuộc mạnh có thể có đuôi lớn.
- **Nhầm tính tuyến tính của kỳ vọng với tính độc lập.** Kỳ vọng tổng luôn bằng tổng kỳ vọng, nhưng phương sai và cận Chernoff cần điều kiện thêm.
- **Quên union bound khi có nhiều bước.** Một cận nhỏ cho từng bước chưa tự động là cận nhỏ cho toàn thuật toán.
- **Đảo chiều biến cố.** \(\Pr(T\geq a)\) và \(\Pr(T\leq a)\) là hai phát biểu khác nhau.
- **Nói “với xác suất cao” mà không nêu xác suất lỗi.** Cần ghi \(\delta(n)\) hoặc một giá trị cụ thể.
- **Đồng nhất cận kỳ vọng với phân vị.** Phân vị cần một cận xác suất.
- **Bỏ qua mô hình đầu vào.** Kỳ vọng theo random bits trên đầu vào cố định khác kỳ vọng theo phân bố đầu vào.

## 20. Bài tập tự luyện

**Bài 1.** Một biến ngẫu nhiên không âm có kỳ vọng không vượt 20. Dùng Markov để chặn xác suất biến này đạt ít nhất 200.

**Gợi ý đáp án:**

\[
\Pr(T\geq200)\leq\frac{20}{200}=0,1
\]

Cận nói xác suất không vượt 10%, không khẳng định xác suất thực tế bằng 10%.

**Bài 2.** Một biến ngẫu nhiên có phương sai không vượt 9. Dùng Chebyshev để chặn xác suất lệch khỏi kỳ vọng ít nhất 6 đơn vị.

**Gợi ý đáp án:**

\[
\Pr(|T-\mu|\geq6)\leq\frac9{6^2}=\frac14
\]

**Bài 3.** Có 1.000 biến cố, mỗi biến cố có xác suất xảy ra không quá \(10^{-6}\). Dùng union bound để chặn xác suất có ít nhất một biến cố xảy ra.

**Gợi ý đáp án:**

\[
\Pr\left(\bigcup_{i=1}^{1000}A_i\right)
\leq1000\cdot10^{-6}=10^{-3}
\]

Không cần giả định các biến cố độc lập.

**Bài 4.** Một tổng \(X\) gồm các biến Bernoulli độc lập có kỳ vọng \(\mu=400\). Dùng cận Chernoff đơn giản với \(\delta=0,5\) để chặn \(\Pr(X\geq600)\).

**Gợi ý đáp án:**

\[
600=(1+0,5)\cdot400
\]

Vì \(0<\delta\leq1\):

\[
\Pr(X\geq600)
\leq\exp\left(-\frac{400\cdot0,5^2}{3}\right)
=\exp(-33,333\ldots)
\]

Đây là cận trên theo Chernoff; xác suất thật có thể nhỏ hơn.

## Kết luận

Kỳ vọng cho biết chi phí trung bình theo xác suất nhưng không tự bảo đảm một lần chạy riêng lẻ sẽ nhanh. Markov chuyển kỳ vọng thành cận xác suất tổng quát, Chebyshev khai thác thêm phương sai, Chernoff cho cận đuôi mạnh đối với tổng các biến phù hợp như Bernoulli độc lập, còn union bound kết hợp nhiều sự kiện xấu mà không cần độc lập. Khi phân tích thuật toán, cần định nghĩa biến ngẫu nhiên, nêu rõ đầu vào và nguồn ngẫu nhiên, kiểm tra giả định của bất đẳng thức, rồi phát biểu ngưỡng cùng xác suất vượt ngưỡng cụ thể. Chỉ khi có bước đó mới có thể chuyển từ “thời gian kỳ vọng nhỏ” sang một bảo đảm có xác suất rõ ràng cho lần chạy.
