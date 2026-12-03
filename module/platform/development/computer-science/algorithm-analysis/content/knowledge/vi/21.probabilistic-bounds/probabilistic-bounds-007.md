# Chặn thời gian cho một thao tác khác với cho toàn bộ chuỗi

Một thuật toán có thể thực hiện nhiều thao tác, mỗi thao tác đều có xác suất cao hoàn thành nhanh. Tuy nhiên, bảo đảm xác suất cho từng thao tác không tự động trở thành cùng một bảo đảm cho toàn bộ chuỗi. Khi số thao tác tăng, cơ hội xuất hiện ít nhất một lần chạy chậm cũng tăng.

Để phân tích đúng, cần phân biệt ba đại lượng:

- Chi phí \(X_i\) của một thao tác riêng lẻ.
- Chi phí lớn nhất \(M_n=\max_i X_i\) trong chuỗi.
- Tổng chi phí \(S_n=\sum_i X_i\) của toàn bộ chuỗi.

Cận xác suất cho \(X_i\), cho \(M_n\) và cho \(S_n\) trả lời các câu hỏi khác nhau. Bài này trình bày cách chuyển từ cận từng thao tác sang cận cho cả chuỗi bằng union bound, cách chặn tổng chi phí bằng Markov, và khi nào có thể dùng Chernoff hoặc Hoeffding để thu được cận tập trung mạnh hơn.

## 1. Mô hình chi phí cho một chuỗi thao tác

Xét một thuật toán thực hiện \(n\) thao tác. Gọi:

\[
X_i\ge0
\]

là chi phí ngẫu nhiên của thao tác thứ \(i\), với \(i=1,\ldots,n\). Chi phí có thể là số phép toán, số lần thử, thời gian theo mô hình máy hoặc một đại lượng tài nguyên không âm khác.

Hai đại lượng tổng hợp thường gặp:

\[
M_n=\max_{1\le i\le n}X_i
\]

là chi phí lớn nhất của một thao tác, và:

\[
S_n=\sum_{i=1}^{n}X_i
\]

là tổng chi phí của cả chuỗi.

Nếu các thao tác chạy tuần tự và thời gian của chúng cộng được, \(S_n\) biểu diễn tổng thời gian theo mô hình. Nếu các thao tác chạy song song, thời gian hoàn tất có thể gần với makespan hoặc thời gian của đường găng, không nhất thiết bằng tổng \(S_n\). Vì vậy, cần định nghĩa đúng đại lượng cần chặn trước khi áp dụng bất đẳng thức.

Chi phí \(X_i\) có thể ngẫu nhiên vì đầu vào, lựa chọn ngẫu nhiên nội bộ của thuật toán hoặc môi trường thực thi. Phân tích phải nói rõ xác suất được lấy theo nguồn ngẫu nhiên nào.

## 2. Cận xác suất cho một thao tác

Một phát biểu tail bound cho thao tác \(i\) có dạng:

\[
\Pr[X_i>t]\le\delta.
\]

Nó nói rằng chi phí thao tác đó vượt ngưỡng \(t\) với xác suất không quá \(\delta\). Tương đương:

\[
\Pr[X_i\le t]\ge1-\delta.
\]

Ví dụ, nếu:

\[
\Pr[X_i>10]\le0.01,
\]

thì thao tác \(i\) hoàn thành trong không quá 10 đơn vị chi phí với xác suất ít nhất 99%.

Cận này chỉ nói về một biến \(X_i\). Nó không cho biết trực tiếp xác suất mọi thao tác trong một chuỗi đều nằm dưới ngưỡng, cũng không trực tiếp chặn tổng chi phí.

Cũng cần phân biệt tail bound với kỳ vọng. Phát biểu:

\[
\mathbb{E}[X_i]\le10
\]

không đồng nghĩa:

\[
\Pr[X_i\le10]\ge0.99.
\]

Kỳ vọng là trung bình có trọng số xác suất; tail bound mô tả xác suất vượt một ngưỡng cụ thể.

## 3. Cận cho thao tác chậm nhất trong chuỗi

Giả sử mỗi thao tác đều có cùng cận:

\[
\Pr[X_i>t]\le\delta.
\]

Ta muốn chặn xác suất có ít nhất một thao tác vượt \(t\):

\[
\Pr[M_n>t]
=
\Pr\left[\bigcup_{i=1}^{n}\{X_i>t\}\right].
\]

Theo **bất đẳng thức hợp (union bound)**:

\[
\Pr\left[\bigcup_{i=1}^{n}A_i\right]
\le
\sum_{i=1}^{n}\Pr[A_i].
\]

Do đó:

\[
\boxed{
\Pr[M_n>t]\le n\delta.
}
\]

Hay:

\[
\boxed{
\Pr[\text{mọi thao tác đều có }X_i\le t]
\ge1-n\delta.
}
\]

Cận này không yêu cầu các \(X_i\) độc lập. Nó đúng ngay cả khi chi phí các thao tác phụ thuộc nhau.

Nếu \(n\delta>1\), cận \(1-n\delta\) không còn hữu ích; xác suất luôn ít nhất bằng 0. Điều đó không có nghĩa sự kiện chắc chắn xảy ra, mà chỉ cho thấy cận union bound quá lỏng với mức \(\delta\) đã cho.

## 4. Ví dụ: 99% cho từng thao tác không phải 99% cho cả chuỗi

Giả sử một chuỗi có 100 thao tác. Mỗi thao tác riêng lẻ có xác suất 99% hoàn thành trong 10 mili giây:

\[
\Pr[X_i\le10\text{ ms}]=0.99.
\]

Nếu các thao tác độc lập và có cùng phân phối, xác suất cả 100 thao tác đều hoàn thành trong 10 mili giây là:

\[
\Pr[M_{100}\le10]
=0.99^{100}
\approx0.366.
\]

Vì vậy, xác suất có ít nhất một thao tác vượt 10 mili giây là:

\[
1-0.99^{100}\approx0.634.
\]

Mặc dù từng thao tác có mức 99%, xác suất cả chuỗi không có lần vượt ngưỡng chỉ khoảng 36,6% trong mô hình độc lập này.

Nếu không biết tính độc lập, union bound vẫn cho:

\[
\Pr[M_{100}>10]\le100\cdot0.01=1,
\]

đây là cận không có ích. Muốn bảo đảm xác suất toàn chuỗi ít nhất 99% bằng union bound, có thể chia ngân sách lỗi \(\delta=0.01\) đều cho 100 thao tác:

\[
\delta_i=\frac{0.01}{100}=0.0001.
\]

Khi đó cần bảo đảm mỗi thao tác có xác suất vượt ngưỡng không quá \(0.0001\), tức mức hoàn thành ít nhất 99,99%. Union bound suy ra:

\[
\Pr[\text{mọi thao tác đều đạt ngưỡng}]
\ge1-\sum_{i=1}^{100}0.0001
=0.99.
\]

Đây là lý do các hệ thống có nhiều bước thường cần mức bảo đảm từng bước cao hơn mức bảo đảm mong muốn cho toàn quy trình.

## 5. Nếu các thao tác độc lập, xác suất chính xác có thể tính được

Union bound không cần độc lập, nhưng nếu các sự kiện vượt ngưỡng độc lập, ta có thể tính xác suất chính xác.

Giả sử:

\[
\Pr[X_i>t]=\delta
\]

và các sự kiện \(\{X_i>t\}\) độc lập. Khi đó xác suất không thao tác nào vượt ngưỡng là:

\[
\Pr[M_n\le t]=(1-\delta)^n.
\]

Suy ra:

\[
\boxed{
\Pr[M_n>t]=1-(1-\delta)^n.
}
\]

Khi \(\delta\) nhỏ, biểu thức này xấp xỉ \(n\delta\) nếu \(n\delta\) cũng nhỏ. Khi \(n\delta\) tăng, xác suất có ít nhất một lần vượt ngưỡng có thể tiến gần 1.

Nếu các sự kiện phụ thuộc nhau, công thức tích \((1-\delta)^n\) không còn đúng nói chung. Union bound vẫn là cận trên an toàn, dù có thể lỏng.

## 6. Chia ngân sách xác suất lỗi cho từng thao tác

Trong một chuỗi, ta có thể gán cho thao tác \(i\) một ngưỡng \(t_i\) và ngân sách lỗi \(\delta_i\), sao cho:

\[
\Pr[X_i>t_i]\le\delta_i.
\]

Nếu:

\[
\sum_{i=1}^{n}\delta_i\le\delta,
\]

thì theo union bound:

\[
\Pr[\exists i:X_i>t_i]\le\delta.
\]

Do đó:

\[
\Pr[\forall i,\ X_i\le t_i]\ge1-\delta.
\]

Nếu đồng thời chọn các ngưỡng sao cho:

\[
\sum_{i=1}^{n}t_i\le T,
\]

thì khi mọi thao tác đều đạt ngưỡng riêng, tổng chi phí không vượt \(T\). Vì vậy:

\[
\boxed{
\Pr[S_n\le T]\ge1-\delta.
}
\]

Đây là một cách chuyển cận từng thao tác thành cận tổng chi phí mà không cần giả định độc lập.

Một lựa chọn đơn giản là chia đều ngân sách:

\[
t_i=\frac{T}{n},
\qquad
\delta_i=\frac{\delta}{n}.
\]

Khi đó, nếu từng thao tác thỏa:

\[
\Pr\left[X_i>\frac{T}{n}\right]\le\frac{\delta}{n},
\]

ta có:

\[
\Pr[S_n\le T]\ge1-\delta.
\]

Trong thực tế, chia đều không phải lúc nào cũng tối ưu. Nếu một số thao tác có chi phí nền lớn hơn hoặc phân phối đuôi nặng hơn, nên phân bổ \(t_i\) và \(\delta_i\) theo đặc điểm của chúng.

## 7. Cận cho tổng chi phí bằng kỳ vọng và Markov

Để chặn trực tiếp tổng chi phí:

\[
S_n=\sum_{i=1}^{n}X_i,
\]

ta có tính tuyến tính của kỳ vọng:

\[
\mathbb{E}[S_n]
=
\sum_{i=1}^{n}\mathbb{E}[X_i].
\]

Tính chất này không yêu cầu các biến độc lập. Nếu mỗi thao tác có kỳ vọng không quá \(\mu_i\), thì:

\[
\mathbb{E}[S_n]\le\sum_{i=1}^{n}\mu_i.
\]

Vì \(S_n\ge0\), bất đẳng thức Markov cho:

\[
\boxed{
\Pr[S_n\ge T]
\le
\frac{\mathbb{E}[S_n]}{T}
\le
\frac{\sum_i\mu_i}{T}.
}
\]

Nếu đặt \(T=(\sum_i\mu_i)/\delta\), ta thu được:

\[
\Pr\left[
S_n\ge\frac{\sum_i\mu_i}{\delta}
\right]\le\delta.
\]

Đây là một cận cho toàn bộ chuỗi, áp dụng cả khi các chi phí phụ thuộc nhau. Nhược điểm là Markov thường khá lỏng: chỉ biết kỳ vọng thì khó loại trừ một xác suất nhỏ của chi phí rất lớn.

## 8. Ví dụ: từng thao tác có kỳ vọng nhỏ nhưng tổng vẫn cần cận riêng

Giả sử có \(n\) thao tác và:

\[
\mathbb{E}[X_i]\le\mu
\]

cho mọi \(i\). Khi đó:

\[
\mathbb{E}[S_n]\le n\mu.
\]

Markov cho:

\[
\Pr[S_n\ge T]\le\frac{n\mu}{T}.
\]

Nếu muốn xác suất tổng chi phí vượt \(T\) không quá 5%, chỉ riêng thông tin kỳ vọng dẫn đến lựa chọn:

\[
T\ge20n\mu.
\]

Cận này có thể lớn hơn nhiều so với tổng chi phí thường thấy. Tuy vậy, nó có giá trị vì không cần giả định độc lập, phương sai hữu hạn hoặc một dạng phân phối cụ thể.

Nếu có thêm thông tin về độ phân tán, giới hạn từng biến hoặc tính độc lập, ta có thể dùng bất đẳng thức mạnh hơn.

## 9. Dùng Chebyshev khi biết phương sai tổng

Nếu biết kỳ vọng và phương sai của tổng \(S_n\), bất đẳng thức Chebyshev cho:

\[
\boxed{
\Pr[|S_n-\mathbb{E}[S_n]|\ge a]
\le
\frac{\operatorname{Var}(S_n)}{a^2}.
}
\]

Để dùng cận này, cần tính phương sai tổng:

\[
\operatorname{Var}(S_n)
=
\sum_{i=1}^{n}\operatorname{Var}(X_i)
+
2\sum_{1\le i<j\le n}\operatorname{Cov}(X_i,X_j).
\]

Nếu các \(X_i\) độc lập đôi một, hiệp phương sai bằng 0 và:

\[
\operatorname{Var}(S_n)
=
\sum_{i=1}^{n}\operatorname{Var}(X_i).
\]

Nếu các thao tác phụ thuộc, không được tự ý bỏ các số hạng hiệp phương sai. Chúng có thể làm phương sai tổng lớn hơn hoặc nhỏ hơn tổng phương sai riêng.

Chebyshev cho cận hai phía quanh kỳ vọng. Nếu chỉ cần chặn phía trên, sự kiện \(S_n-\mathbb{E}[S_n]\ge a\) là tập con của sự kiện trị tuyệt đối vượt \(a\), nên cùng cận Chebyshev vẫn đúng, dù có thể chưa chặt.

## 10. Cận tập trung Hoeffding cho các thao tác độc lập và bị chặn

Nếu các biến \(X_i\) độc lập và mỗi biến nằm trong một khoảng cố định:

\[
a_i\le X_i\le b_i,
\]

thì bất đẳng thức Hoeffding cho:

\[
\boxed{
\Pr[S_n-\mathbb{E}[S_n]\ge t]
\le
\exp\left(
-\frac{2t^2}{\sum_{i=1}^{n}(b_i-a_i)^2}
\right).
}
\]

Với trường hợp đơn giản \(0\le X_i\le b\), ta có:

\[
\Pr[S_n-\mathbb{E}[S_n]\ge t]
\le
\exp\left(-\frac{2t^2}{nb^2}\right).
\]

Cận giảm theo hàm mũ khi độ lệch \(t\) tăng. Vì thế, Hoeffding thường cho bảo đảm mạnh hơn Markov khi các điều kiện của nó được thỏa mãn.

Không được áp dụng Hoeffding chỉ vì từng \(X_i\) bị chặn. Tính độc lập là một giả định thiết yếu của dạng bất đẳng thức này. Nếu chi phí các thao tác phụ thuộc, cần một bất đẳng thức phù hợp với cấu trúc phụ thuộc, chẳng hạn dạng martingale khi có điều kiện thích hợp.

## 11. Cận Chernoff cho số thao tác chậm

Một mô hình thường gặp là mỗi thao tác có một sự kiện chậm hoặc không chậm. Đặt:

\[
B_i=
\begin{cases}
1,&\text{nếu thao tác }i\text{ chậm},\\
0,&\text{nếu thao tác }i\text{ không chậm}.
\end{cases}
\]

Giả sử các \(B_i\) độc lập và:

\[
\Pr[B_i=1]=q.
\]

Số thao tác chậm:

\[
Y=\sum_{i=1}^{n}B_i
\]

có phân phối nhị thức và kỳ vọng:

\[
\mu=\mathbb{E}[Y]=nq.
\]

Với \(\varepsilon>0\), cận Chernoff cho:

\[
\boxed{
\Pr[Y\ge(1+\varepsilon)\mu]
\le
\left(
\frac{e^\varepsilon}{(1+\varepsilon)^{1+\varepsilon}}
\right)^\mu.
}
\]

Một dạng đơn giản hơn là:

\[
\Pr[Y\ge(1+\varepsilon)\mu]
\le
\exp\left(
-\frac{\mu\varepsilon^2}{2+\varepsilon}
\right).
\]

Cận này cho biết số thao tác chậm khó vượt xa giá trị kỳ vọng khi các chỉ báo độc lập. Nếu mỗi thao tác chậm làm tăng thêm \(L\) đơn vị chi phí, tổng chi phí có dạng:

\[
S_n=nc+LY
\]

khi mỗi thao tác có chi phí nền \(c\). Ta có thể chuyển cận của \(Y\) thành cận của \(S_n\).

## 12. Ví dụ: 100 thao tác, mỗi thao tác có 1% xác suất chậm

Giả sử mỗi thao tác luôn tốn 1 đơn vị cơ bản và có xác suất \(q=0.01\) phát sinh thêm 99 đơn vị. Khi đó:

\[
X_i=1+99B_i,
\]

trong đó \(B_i\) là biến Bernoulli với xác suất thành công 0,01. Xét \(n=100\) thao tác độc lập.

Mỗi thao tác có:

\[
\Pr[X_i=1]=0.99.
\]

Nhưng tổng chi phí:

\[
S_{100}=100+99Y,
\qquad
Y=\sum_{i=1}^{100}B_i.
\]

Số thao tác chậm kỳ vọng:

\[
\mathbb{E}[Y]=100\cdot0.01=1.
\]

Xác suất có ít nhất một thao tác chậm:

\[
\Pr[Y\ge1]
=1-\Pr[Y=0]
=1-0.99^{100}
\approx0.634.
\]

Do đó, dù mỗi thao tác riêng lẻ có 99% xác suất không chậm, xác suất toàn chuỗi có ít nhất một lần chậm khoảng 63,4%.

Ta có thể dùng Chernoff để chặn số lần chậm lớn. Với \(\mu=1\), chọn \(\varepsilon=2\):

\[
\Pr[Y\ge3]
\le
\left(\frac{e^2}{3^3}\right)^1
\approx0.274.
\]

Cận Chernoff này bảo đảm xác suất có ít nhất 3 thao tác chậm không quá khoảng 27,4%. Cận thực tế có thể nhỏ hơn; bất đẳng thức là giới hạn trên chứ không nhất thiết là xác suất chính xác.

## 13. Thao tác thích nghi và sự phụ thuộc giữa các chi phí

Trong nhiều cấu trúc dữ liệu, thao tác tiếp theo phụ thuộc trạng thái do các thao tác trước tạo ra. Vì thế \(X_1,\ldots,X_n\) không nhất thiết độc lập hoặc có cùng phân phối.

Ví dụ, một thao tác mở rộng mảng động làm thay đổi dung lượng và ảnh hưởng chi phí của các lần append tiếp theo. Một thao tác thử lại có thể làm thay đổi trạng thái khiến xác suất thành công ở vòng sau khác trước.

Trong trường hợp này:

- Union bound vẫn áp dụng nếu biết cận biên \(\Pr[X_i>t_i]\le\delta_i\).
- Markov vẫn áp dụng cho tổng chi phí không âm nếu biết kỳ vọng tổng.
- Tính tuyến tính của kỳ vọng vẫn đúng dù các biến phụ thuộc.
- Chernoff và Hoeffding dạng độc lập không được áp dụng nếu chưa chứng minh điều kiện độc lập hoặc một giả định thay thế phù hợp.

Với chuỗi thao tác thích nghi, đôi khi có thể chứng minh cận có điều kiện:

\[
\Pr[X_i>t_i\mid\mathcal{F}_{i-1}]
\le\delta_i,
\]

trong đó \(\mathcal{F}_{i-1}\) biểu diễn toàn bộ lịch sử trước thao tác \(i\). Lấy kỳ vọng hai vế cho:

\[
\Pr[X_i>t_i]\le\delta_i.
\]

Sau đó union bound vẫn cho cận xác suất có ít nhất một lần vượt ngưỡng. Điều kiện này hữu ích vì nó bảo đảm xác suất ở bước hiện tại ngay cả khi đã biết lịch sử trước đó.

## 14. Cận kỳ vọng, cận khấu hao và cận xác suất khác nhau

Ba kiểu bảo đảm thường xuất hiện trong phân tích thuật toán:

**Cận kỳ vọng:** nói về trung bình theo một mô hình xác suất:

\[
\mathbb{E}[S_n]\le f(n).
\]

Nó không trực tiếp bảo đảm một xác suất cụ thể cho việc vượt ngưỡng.

**Cận khấu hao:** chặn tổng chi phí của mọi chuỗi thao tác hợp lệ theo mô hình phân tích, chẳng hạn:

\[
S_n\le O(n)
\]

cho mọi chuỗi thao tác. Nó không cần giả định ngẫu nhiên.

**Cận xác suất cao:** phát biểu rằng một đại lượng không vượt ngưỡng với xác suất ít nhất \(1-\delta\):

\[
\Pr[S_n\le T]\ge1-\delta.
\]

Cận xác suất cao phụ thuộc mô hình xác suất và có thể áp dụng cho một thao tác, thao tác lớn nhất hoặc tổng chi phí. Cần ghi rõ biến nào đang được chặn.

Một thao tác có chi phí khấu hao \(O(1)\) không nhất thiết có tail bound \(O(1)\) cho mọi ngưỡng. Ngược lại, một thao tác có kỳ vọng nhỏ không tự động tạo ra bảo đảm xác suất cao cho toàn bộ chuỗi.

## 15. Từ yêu cầu SLA đến ngân sách xác suất

Một hệ thống có thể đặt yêu cầu như: “toàn bộ yêu cầu phải hoàn thành trong \(T\) mili giây với xác suất ít nhất 99%”. Đây là yêu cầu cho toàn quy trình, không chỉ cho một bước.

Nếu quy trình có các bước tuần tự với thời gian \(X_i\), ta cần chặn:

\[
\Pr\left[\sum_i X_i>T\right]\le0.01.
\]

Một cách tiếp cận bảo thủ là:

1. Chia ngân sách lỗi 0,01 thành các phần \(\delta_i\).
2. Chọn ngưỡng thời gian \(t_i\) cho từng bước sao cho \(\Pr[X_i>t_i]\le\delta_i\).
3. Bảo đảm \(\sum_i t_i\le T\).
4. Dùng union bound để suy ra xác suất toàn quy trình vượt \(T\) không quá 0,01.

Nếu các bước có phân phối và phụ thuộc phức tạp, có thể mô hình hóa trực tiếp tổng \(S_n\), hoặc dùng cận Markov, Chebyshev, Hoeffding, Chernoff hay martingale tùy giả định có thể chứng minh.

Khi hệ thống có bước song song, cần xác định thời gian hoàn tất là tổng của các nhánh tuần tự hay giá trị lớn nhất giữa các nhánh. Ngân sách xác suất phải được áp dụng cho đúng cấu trúc thời gian đó.

## 16. Quy trình chọn cận phù hợp

Khi cần chặn thời gian một thao tác hoặc toàn bộ chuỗi, hãy làm theo thứ tự:

1. **Định nghĩa biến:** \(X_i\) là chi phí thao tác nào; \(S_n\) là tổng hay \(M_n\) là giá trị lớn nhất?
2. **Xác định nguồn ngẫu nhiên:** đầu vào, thuật toán, môi trường hay kết hợp.
3. **Chọn loại bảo đảm:** kỳ vọng, xác suất vượt ngưỡng hay cận chắc chắn.
4. **Tìm cận từng thao tác:** \(\Pr[X_i>t_i]\le\delta_i\), nếu có.
5. **Chặn sự kiện có ít nhất một lần vượt ngưỡng:** dùng union bound.
6. **Chặn tổng chi phí:** dùng tổng ngưỡng, Markov hoặc bất đẳng thức tập trung phù hợp.
7. **Kiểm tra độc lập:** chỉ dùng Chernoff/Hoeffding dạng độc lập khi điều kiện được thỏa.
8. **Xử lý phụ thuộc:** nếu thao tác thích nghi, tìm cận có điều kiện hoặc bất đẳng thức cho chuỗi phụ thuộc.
9. **Phân bổ ngân sách:** chọn \(t_i,\delta_i\) theo yêu cầu toàn hệ thống.
10. **Nêu rõ giới hạn:** ghi cận áp dụng cho một thao tác, thao tác chậm nhất hay tổng thời gian.

## 17. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác |
|---|---|
| Mỗi thao tác đạt 99% thì cả chuỗi cũng đạt 99%. | Xác suất toàn chuỗi phụ thuộc số thao tác và quan hệ giữa chúng; cần dùng union bound hoặc mô hình xác suất chung. |
| Union bound yêu cầu các thao tác độc lập. | Union bound đúng dù các sự kiện phụ thuộc nhau. |
| Cận cho \(M_n\) cũng là cận cho \(S_n\) với cùng ngưỡng. | Nếu mọi thao tác không vượt \(t\), tổng chỉ được chặn bởi \(nt\), không phải \(t\). |
| Kỳ vọng tổng bằng tổng kỳ vọng chỉ khi độc lập. | Tính tuyến tính của kỳ vọng không cần độc lập. |
| Markov cần các chi phí độc lập. | Markov chỉ cần biến tổng không âm và kỳ vọng hữu hạn. |
| Chernoff/Hoeffding áp dụng cho mọi biến có kỳ vọng hữu hạn. | Chúng cần điều kiện như độc lập, bị chặn hoặc giả định tương ứng khác. |
| Cận xác suất cao là bảo đảm chắc chắn. | Nó cho phép xác suất lỗi \(\delta\); vẫn có thể xảy ra trường hợp vượt ngưỡng. |
| Một benchmark p99 của từng bước chứng minh p99 của cả quy trình. | Cần phân bổ ngân sách lỗi hoặc phân tích trực tiếp phân phối tổng thời gian. |
| Cận khấu hao và cận xác suất là cùng một loại trung bình. | Khấu hao chặn tổng cho mọi chuỗi hợp lệ; cận xác suất phụ thuộc mô hình ngẫu nhiên. |

Một cận cho một thao tác chỉ kiểm soát biến chi phí của thao tác đó. Khi có nhiều thao tác, cận cho thao tác chậm nhất cần tính xác suất hợp của các sự kiện vượt ngưỡng; cận cho tổng chi phí cần phân tích biến tổng. Union bound và Markov hoạt động mà không cần độc lập, còn Chernoff và Hoeffding có thể cho cận mạnh hơn khi các giả định của chúng được thỏa mãn. Luôn xác định rõ đang chặn \(X_i\), \(M_n\) hay \(S_n\), rồi mới chọn bất đẳng thức và phân bổ ngân sách xác suất.
