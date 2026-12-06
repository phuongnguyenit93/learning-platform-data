# Những sai lầm khi áp dụng cận độc lập cho dữ liệu phụ thuộc

Nhiều cận xác suất quen thuộc được xây dựng cho tổng các biến ngẫu nhiên độc lập. Khi áp dụng chúng cho thuật toán, ta thường gặp các đại lượng có vẻ giống nhau: số cạnh thỏa điều kiện trong đồ thị ngẫu nhiên, số lần va chạm của hàm băm, số mẫu thành công, số đỉnh được chọn hoặc số sự kiện xảy ra trong một quá trình. Tuy nhiên, các biến chỉ báo của những sự kiện này có thể phụ thuộc vì chúng dùng chung dữ liệu, dùng chung nguồn ngẫu nhiên hoặc làm thay đổi trạng thái của nhau.

Sai lầm phổ biến là biết kỳ vọng của từng biến, cộng chúng lại rồi áp dụng ngay Chernoff hoặc Hoeffding như thể các biến độc lập. Tính tuyến tính của kỳ vọng không cần độc lập, nhưng các cận đuôi mạnh thường cần giả định độc lập hoặc một cấu trúc phụ thuộc đặc biệt đã được chứng minh. Nếu bỏ qua điều kiện đó, kết quả có thể sai nghiêm trọng.

Bài học này phân biệt các cận không cần độc lập với các cận thường dựa trên độc lập; dùng hiệp phương sai để thấy phụ thuộc ảnh hưởng phương sai ra sao; xây dựng phản ví dụ bằng các biến Bernoulli tương quan hoàn toàn; rồi trình bày các cách xử lý hợp lệ như điều kiện hóa, martingale, bounded differences, negative association và dependency graph.

Bài học thuộc chương **Cận xác suất** của module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. Module phân tích tính đúng đắn, thời gian và bộ nhớ bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời xem xét cận dưới, độ khó tính toán, thuật toán song song, chi phí I/O và đo thực nghiệm. Trong phân tích thuật toán ngẫu nhiên, ta cần nêu rõ nguồn ngẫu nhiên, quan hệ phụ thuộc giữa các biến và điều kiện của bất đẳng thức trước khi kết luận về thời gian chạy hoặc xác suất lỗi.

## 1. Mô hình tổng các biến ngẫu nhiên

Xét các biến ngẫu nhiên:

\[
X_1,X_2,\ldots,X_n
\]

và tổng:

\[
S=\sum_{i=1}^{n}X_i.
\]

Trong thuật toán, mỗi \(X_i\) thường là biến chỉ báo cho một sự kiện:

\[
X_i=
\begin{cases}
1,&\text{sự kiện thứ }i\text{ xảy ra},\\
0,&\text{sự kiện thứ }i\text{ không xảy ra.}
\end{cases}
\]

Ví dụ:

- \(X_i=1\) nếu phép thử thứ \(i\) thành công.
- \(X_i=1\) nếu một cạnh được chọn vào đồ thị.
- \(X_i=1\) nếu một khóa gây va chạm với một khóa đã lưu.
- \(X_i=1\) nếu một tác vụ cần thêm một lần thử.
- \(X_i=1\) nếu một phần tử trở thành kỷ lục mới trong dãy.

Ta thường muốn chặn:

\[
P(S\ge t),
\]

tức xác suất tổng số sự kiện vượt ngưỡng \(t\), hoặc:

\[
P(|S-E[S]|\ge t),
\]

tức xác suất tổng lệch xa kỳ vọng.

### 1.1. Độc lập có nghĩa gì?

Hai biến \(X\) và \(Y\) độc lập nếu với mọi tập giá trị thích hợp:

\[
P(X\in A,Y\in B)=P(X\in A)P(Y\in B).
\]

Với các biến rời rạc, có thể viết:

\[
P(X=x,Y=y)=P(X=x)P(Y=y).
\]

Một họ biến \(X_1,\ldots,X_n\) **độc lập đồng thời** (mutually independent) nếu xác suất của mọi tổ hợp giá trị phân tích thành tích xác suất riêng:

\[
P(X_1=x_1,\ldots,X_n=x_n)
=
\prod_{i=1}^{n}P(X_i=x_i).
\]

Độc lập đồng thời mạnh hơn độc lập từng cặp. Việc mọi cặp biến độc lập chưa đủ để kết luận cả họ biến độc lập đồng thời.

### 1.2. Phụ thuộc xuất hiện từ đâu?

Một số nguồn phụ thuộc thường gặp:

- **Dùng chung nguồn ngẫu nhiên:** nhiều biến cùng phụ thuộc vào một hạt giống, một biến ẩn hoặc một lựa chọn ngẫu nhiên.
- **Dùng chung dữ liệu:** hai sự kiện cùng xét một đỉnh, cạnh, khóa, ô nhớ hoặc phần tử.
- **Lấy mẫu không hoàn lại:** kết quả lấy một phần tử làm thay đổi tập phần tử còn lại.
- **Truy vấn thích nghi:** lựa chọn ở bước sau phụ thuộc kết quả các bước trước.
- **Ràng buộc toàn cục:** số lượng sự kiện bị giới hạn bởi một tổng cố định.
- **Cấu trúc chồng lấp:** hai biến chỉ báo mô tả các mẫu con dùng chung một phần tử hoặc một cạnh.

Phụ thuộc không nhất thiết làm kết quả xấu hơn. Có phụ thuộc dương, phụ thuộc âm, phụ thuộc cục bộ và phụ thuộc có điều kiện. Điều quan trọng là xác định cấu trúc nào thực sự tồn tại.

## 2. Những kết quả vẫn đúng khi không có độc lập

Không phải bất đẳng thức xác suất nào cũng cần độc lập. Một sai lầm khác là cho rằng hễ dữ liệu phụ thuộc thì không thể suy ra bất kỳ cận xác suất nào.

### 2.1. Tính tuyến tính của kỳ vọng

Với mọi biến có kỳ vọng hữu hạn:

\[
\boxed{
E[S]=E\left[\sum_{i=1}^{n}X_i\right]
=\sum_{i=1}^{n}E[X_i].
}
\]

Công thức này đúng dù các biến phụ thuộc mạnh đến đâu.

Nếu \(X_i\) là biến chỉ báo của sự kiện \(A_i\), thì:

\[
E[X_i]=P(A_i).
\]

Do đó:

\[
E[S]=\sum_{i=1}^{n}P(A_i).
\]

Ta có thể tính kỳ vọng của số sự kiện xảy ra chỉ từ xác suất biên của từng sự kiện, không cần giả định độc lập.

**Ví dụ:** Trong một thuật toán, có 100 vị trí và mỗi vị trí có xác suất 0,1 tạo ra một sự kiện cần xử lý. Kỳ vọng tổng số sự kiện là:

\[
E[S]=100\cdot0.1=10.
\]

Kết luận này vẫn đúng nếu các sự kiện hoàn toàn phụ thuộc. Nhưng nó không cho biết xác suất có hơn 20 sự kiện.

### 2.2. Bất đẳng thức hợp (union bound)

Với các biến cố \(A_1,\ldots,A_n\):

\[
\boxed{
P\left(\bigcup_{i=1}^{n}A_i\right)
\le
\sum_{i=1}^{n}P(A_i).
}
\]

Bất đẳng thức này không yêu cầu các biến cố độc lập.

Nó thường được dùng để chặn xác suất xảy ra ít nhất một lỗi:

- Có ít nhất một phép kiểm tra thất bại.
- Có ít nhất một khóa va chạm với một khóa mục tiêu.
- Có ít nhất một bước vượt ngân sách.
- Có ít nhất một trong nhiều ước lượng sai quá ngưỡng.

Nếu mỗi biến cố có xác suất không quá \(\varepsilon_i\), ta có:

\[
P(\text{ít nhất một biến cố xảy ra})
\le\sum_i\varepsilon_i.
\]

Nếu tổng bên phải vượt 1, cận vẫn đúng nhưng không còn hữu ích. Có thể chia sự kiện thành nhóm, dùng cấu trúc phụ thuộc hoặc tìm một cận khác.

### 2.3. Bất đẳng thức Markov

Nếu \(X\ge0\) và \(E[X]\) hữu hạn, với \(t>0\):

\[
\boxed{
P(X\ge t)\le\frac{E[X]}{t}.
}
\]

Markov không yêu cầu độc lập vì chỉ xét một biến tổng \(X\) và kỳ vọng của nó.

Từ ví dụ \(E[S]=10\), ta suy ra:

\[
P(S\ge20)\le\frac{10}{20}=0.5.
\]

Cận này có thể lỏng, nhưng hợp lệ ngay cả khi các sự kiện phụ thuộc hoàn toàn.

### 2.4. Bất đẳng thức Chebyshev

Nếu \(X\) có kỳ vọng \(\mu\) và phương sai hữu hạn:

\[
\boxed{
P(|X-\mu|\ge t)
\le\frac{\operatorname{Var}(X)}{t^2}.
}
\]

Chebyshev không yêu cầu các thành phần tạo nên \(X\) độc lập. Tuy nhiên, nếu \(X\) là tổng nhiều biến, việc tính phương sai của tổng phải tính cả hiệp phương sai.

Không được dùng công thức tổng phương sai chỉ gồm các phương sai riêng lẻ nếu chưa chứng minh các hiệp phương sai bằng 0.

## 3. Những cận thường cần độc lập

Một số cận đuôi mạnh dựa trên việc phân tích hàm sinh moment hoặc tích các xác suất. Khi các biến phụ thuộc, bước phân tích này có thể không còn đúng.

### 3.1. Phân tích hàm sinh moment

Với tổng:

\[
S=\sum_{i=1}^{n}X_i,
\]

hàm sinh moment là:

\[
E[e^{\lambda S}]
=
E\left[e^{\lambda\sum_iX_i}\right].
\]

Nếu các biến độc lập đồng thời:

\[
\boxed{
E[e^{\lambda S}]
=
\prod_{i=1}^{n}E[e^{\lambda X_i}].
}
\]

Phép phân tích thành tích là bước then chốt trong nhiều chứng minh Chernoff.

Nếu các biến phụ thuộc, nói chung:

\[
E[e^{\lambda\sum_iX_i}]
\ne
\prod_{i=1}^{n}E[e^{\lambda X_i}].
\]

Chỉ biết phân phối biên của từng \(X_i\) chưa đủ để xác định kỳ vọng của tích hàm mũ.

### 3.2. Cận Chernoff cho biến Bernoulli độc lập

Nếu \(X_i\) là các biến Bernoulli độc lập và:

\[
S=\sum_{i=1}^{n}X_i,
\qquad
\mu=E[S],
\]

thì với \(\delta>0\), một dạng cận Chernoff là:

\[
\boxed{
P(S\ge(1+\delta)\mu)
\le
\left(
\frac{e^\delta}{(1+\delta)^{1+\delta}}
\right)^\mu.
}
\]

Một dạng đơn giản hơn, với \(\delta>0\):

\[
P(S\ge(1+\delta)\mu)
\le
\exp\left(
-\frac{\mu\delta^2}{2+\delta}
\right).
\]

Với \(0<\delta<1\), cận dưới thường dùng là:

\[
P(S\le(1-\delta)\mu)
\le
\exp\left(-\frac{\mu\delta^2}{2}\right).
\]

Các công thức này không tự động áp dụng cho mọi tổng biến Bernoulli. Cần kiểm tra giả định độc lập hoặc một định lý phụ thuộc thay thế phù hợp.

### 3.3. Bất đẳng thức Hoeffding

Nếu \(X_1,\ldots,X_n\) độc lập và:

\[
a_i\le X_i\le b_i,
\]

thì với \(t>0\):

\[
\boxed{
P(S-E[S]\ge t)
\le
\exp\left(
-\frac{2t^2}{\sum_{i=1}^{n}(b_i-a_i)^2}
\right).
}
\]

Cận hai phía có thêm hệ số 2:

\[
P(|S-E[S]|\ge t)
\le
2\exp\left(
-\frac{2t^2}{\sum_i(b_i-a_i)^2}
\right).
\]

Điều kiện độc lập của các biến đầu vào là một phần của định lý. Chỉ biết mỗi biến bị chặn trong một khoảng không đủ để áp dụng Hoeffding cho tổng.

### 3.4. Vì sao không thể bỏ điều kiện độc lập?

Các chứng minh Chernoff và Hoeffding kiểm soát tích hàm sinh moment. Nếu phụ thuộc làm các biến cùng tăng hoặc cùng giảm, xác suất tổng lệch xa kỳ vọng có thể lớn hơn rất nhiều so với trường hợp độc lập.

Một tổng có cùng kỳ vọng và cùng khoảng giá trị của từng thành phần vẫn có thể có phương sai và xác suất đuôi khác hẳn.

## 4. Phản ví dụ: các biến Bernoulli tương quan hoàn toàn

Xét một biến:

\[
Z\sim\operatorname{Bernoulli}(1/2).
\]

Đặt tất cả các biến:

\[
X_1=X_2=\cdots=X_n=Z.
\]

Mỗi \(X_i\) riêng lẻ đều là Bernoulli với xác suất thành công \(1/2\), nhưng các biến phụ thuộc hoàn toàn.

Tổng là:

\[
S=\sum_{i=1}^{n}X_i=nZ.
\]

Vì vậy:

\[
S=
\begin{cases}
0,&\text{với xác suất }1/2,\\
n,&\text{với xác suất }1/2.
\end{cases}
\]

Kỳ vọng:

\[
\mu=E[S]=\frac n2.
\]

Phương sai:

\[
\operatorname{Var}(S)
=
\frac{n^2}{4}.
\]

### 4.1. So sánh với trường hợp độc lập

Nếu \(X_i\) là các Bernoulli độc lập cùng tham số \(1/2\), tổng có phân phối nhị thức:

\[
S_{\text{ind}}\sim\operatorname{Binomial}(n,1/2).
\]

Kỳ vọng vẫn là:

\[
E[S_{\text{ind}}]=\frac n2,
\]

nhưng phương sai chỉ là:

\[
\operatorname{Var}(S_{\text{ind}})=\frac n4.
\]

Hai mô hình có cùng xác suất biên và cùng kỳ vọng tổng, nhưng phương sai khác nhau theo hệ số \(n\).

### 4.2. Cận Chernoff bị áp dụng sai

Trong mô hình phụ thuộc hoàn toàn:

\[
P(S=n)=\frac12.
\]

Vì \(\mu=n/2\), sự kiện \(S=n\) chính là:

\[
S\ge(1+1)\mu.
\]

Nếu áp dụng sai cận Chernoff độc lập với \(\delta=1\), ta nhận được:

\[
P(S\ge n)
\overset{\text{sai}}{\le}
\exp(-\mu/3)
=
\exp(-n/6).
\]

Khi \(n\) lớn, vế phải tiến rất nhanh về 0, trong khi xác suất thực tế luôn bằng \(1/2\). Vì thế cận được áp dụng sai không thể đúng.

Ví dụ này cho thấy chỉ biết các biến có cùng phân phối Bernoulli và cùng xác suất biên không đủ để dùng Chernoff.

### 4.3. Ý nghĩa trong thuật toán

Hãy tưởng tượng \(n\) bộ phận cùng dùng một nguồn ngẫu nhiên chung. Nếu nguồn chung ở trạng thái thuận lợi, tất cả đều thành công; nếu không, tất cả đều thất bại.

Mỗi bộ phận nhìn riêng có xác suất thành công \(1/2\). Nhưng tổng số thành công không tập trung quanh \(n/2\); nó chỉ bằng 0 hoặc \(n\).

Nếu thuật toán cần bảo đảm số tác vụ lỗi hiếm khi vượt ngưỡng, giả định các tác vụ độc lập phải được chứng minh từ cách sinh ngẫu nhiên và cấu trúc dữ liệu.

## 5. Công thức phương sai có hiệp phương sai

Với:

\[
S=\sum_{i=1}^{n}X_i,
\]

phương sai chính xác là:

\[
\boxed{
\operatorname{Var}(S)
=
\sum_{i=1}^{n}\operatorname{Var}(X_i)
+
2\sum_{1\le i<j\le n}
\operatorname{Cov}(X_i,X_j).
}
\]

Trong đó:

\[
\operatorname{Cov}(X_i,X_j)
=
E[X_iX_j]-E[X_i]E[X_j].
\]

- Hiệp phương sai dương: hai biến có xu hướng cùng lệch theo một hướng.
- Hiệp phương sai âm: khi một biến tăng, biến kia có xu hướng giảm.
- Hiệp phương sai bằng 0: hai biến không tương quan tuyến tính; điều này yếu hơn độc lập.

Nếu các biến độc lập từng cặp, hiệp phương sai từng cặp bằng 0 và:

\[
\operatorname{Var}(S)=\sum_i\operatorname{Var}(X_i).
\]

Tuy nhiên, phương sai cộng được không có nghĩa các biến độc lập đồng thời. Điều này quan trọng vì Chernoff thường cần kiểm soát hàm sinh moment, không chỉ phương sai.

### 5.1. Phương sai trong ví dụ tương quan hoàn toàn

Với \(X_i=Z\), ta có:

\[
\operatorname{Var}(X_i)=\frac14
\]

và với \(i\ne j\):

\[
\operatorname{Cov}(X_i,X_j)=\frac14.
\]

Do đó:

\[
\begin{aligned}
\operatorname{Var}(S)
&=\frac n4+
2\binom n2\frac14\\
&=\frac n4+\frac{n(n-1)}4\\
&=\frac{n^2}{4}.
\end{aligned}
\]

Các hiệp phương sai tạo thành phần chính của phương sai tổng.

### 5.2. Khi nào có thể dùng Chebyshev cho tổng?

Nếu ta tính được:

\[
\operatorname{Var}(S)
=
\sum_i\operatorname{Var}(X_i)
+
2\sum_{i<j}\operatorname{Cov}(X_i,X_j),
\]

thì có thể áp dụng Chebyshev:

\[
P(|S-E[S]|\ge t)
\le
\frac{\operatorname{Var}(S)}{t^2}.
\]

Không cần độc lập. Nếu không biết hiệp phương sai, có thể dùng các cận trên của chúng, hoặc một cận thô hơn từ cấu trúc bài toán. Không được âm thầm bỏ các số hạng hiệp phương sai.

## 6. Độc lập từng cặp không phải độc lập đồng thời

Độc lập từng cặp (pairwise independence) nghĩa là mọi cặp \(X_i,X_j\) độc lập. Độc lập đồng thời yêu cầu mọi nhóm con cũng độc lập.

Ví dụ, lấy hai bit ngẫu nhiên độc lập, đều 0 hoặc 1:

\[
X_1,\ X_2\sim\operatorname{Bernoulli}(1/2)
\]

và đặt:

\[
X_3=X_1\oplus X_2,
\]

trong đó \(\oplus\) là phép XOR.

Mỗi biến có xác suất bằng 1 là \(1/2\). Mọi cặp trong ba biến đều độc lập, nhưng cả bộ ba không độc lập đồng thời vì:

\[
X_1\oplus X_2\oplus X_3=0
\]

luôn đúng.

Tổng \(S=X_1+X_2+X_3\) chỉ có thể bằng 0 hoặc 2:

\[
P(S=0)=\frac14,
\qquad
P(S=2)=\frac34.
\]

Nếu ba biến độc lập Bernoulli \(1/2\), tổng có phân phối nhị thức với các giá trị 0, 1, 2, 3. Hai mô hình khác nhau dù các cặp biến đều độc lập.

### 6.1. Pairwise independence đủ cho điều gì?

Độc lập từng cặp đủ để:

- Mọi hiệp phương sai giữa các cặp bằng 0.
- Phương sai tổng bằng tổng phương sai riêng lẻ.
- Áp dụng Chebyshev cho tổng sau khi tính được phương sai.

Nhưng độc lập từng cặp nói chung không đủ để:

- Phân tích hàm sinh moment thành tích của các hàm sinh riêng.
- Áp dụng trực tiếp mọi cận Chernoff dành cho độc lập đồng thời.
- Suy ra phân phối của tổng là nhị thức.
- Tính xác suất giao của một nhóm lớn biến cố bằng tích xác suất riêng.

Khi một định lý chỉ yêu cầu pairwise independence, ta có thể dùng giả định yếu hơn. Khi định lý yêu cầu mutual independence, không được thay bằng pairwise independence.

## 7. Nhận diện phụ thuộc trong các thuật toán

Trước khi dùng một cận độc lập, hãy xác định biến ngẫu nhiên thực sự được tạo ra từ những nguồn ngẫu nhiên nào.

### 7.1. Hai sự kiện dùng chung dữ liệu

Nếu hai biến chỉ báo cùng phụ thuộc vào một phần tử, chúng có thể tương quan.

Ví dụ, trong đồ thị ngẫu nhiên, biến chỉ báo một tam giác xuất hiện phụ thuộc vào ba cạnh của tam giác. Hai tam giác dùng chung một cạnh có biến chỉ báo phụ thuộc, dù các cạnh được sinh độc lập.

### 7.2. Lấy mẫu không hoàn lại

Khi lấy một phần tử ra khỏi tập mà không hoàn lại, thành phần của tập còn lại thay đổi. Các chỉ báo chọn phần tử có thể phụ thuộc âm.

Ví dụ, nếu lấy đúng \(k\) phần tử trong \(n\) phần tử, tổng số chỉ báo được chọn luôn bằng \(k\). Vì tổng cố định, các chỉ báo không thể độc lập nếu \(0<k<n\).

### 7.3. Truy vấn thích nghi

Trong thuật toán ngẫu nhiên, truy vấn thứ hai có thể được chọn dựa trên câu trả lời của truy vấn thứ nhất. Khi đó kết quả quan sát được có thể phụ thuộc lịch sử, dù các bit ngẫu nhiên mới được sinh ở mỗi bước là độc lập.

Cần phân biệt:

- Nguồn ngẫu nhiên mới có độc lập với quá khứ không?
- Sự kiện được định nghĩa từ trạng thái sau truy vấn có độc lập với sự kiện trước không?
- Xác suất có điều kiện của bước tiếp theo có được chặn đồng đều không?

Độc lập của các bit ngẫu nhiên không tự động kéo theo độc lập của mọi biến cố mà thuật toán tạo ra từ chúng.

### 7.4. Dùng chung biến ẩn

Một biến ẩn có thể tạo phụ thuộc giữa nhiều quan sát.

Ví dụ, mỗi lần chạy thuật toán có xác suất thành công phụ thuộc vào chất lượng của một cấu hình ngẫu nhiên chung. Khi cấu hình tốt, nhiều bước đều dễ thành công; khi cấu hình xấu, nhiều bước đều khó thành công.

Các bước có thể độc lập **khi đã biết cấu hình**, nhưng phụ thuộc khi nhìn từ bên ngoài vì cùng chịu ảnh hưởng của cấu hình đó.

## 8. Ví dụ đồ thị: cạnh độc lập nhưng tam giác phụ thuộc

Xét đồ thị ngẫu nhiên \(G(n,p)\):

- Mỗi cạnh có mặt độc lập với xác suất \(p\).
- Biến chỉ báo \(X_e\) cho cạnh \(e\) có mặt là Bernoulli độc lập với các cạnh khác.

Đối với mỗi bộ ba đỉnh \(T=\{u,v,w\}\), đặt \(Y_T=1\) nếu cả ba cạnh tạo thành tam giác đều có mặt.

Khi đó:

\[
P(Y_T=1)=p^3.
\]

Tổng số tam giác là:

\[
Z=\sum_TY_T.
\]

Số bộ ba đỉnh là \(\binom n3\), nên:

\[
E[Z]=\binom n3p^3.
\]

### 8.1. Hai tam giác rời đỉnh

Nếu hai tam giác không dùng chung cạnh, các biến chỉ báo của chúng độc lập trong mô hình \(G(n,p)\), vì chúng phụ thuộc vào các tập cạnh rời nhau.

### 8.2. Hai tam giác dùng chung một cạnh

Nếu hai tam giác khác nhau cùng dùng cạnh \(uv\), biến chỉ báo của chúng đều phụ thuộc vào sự kiện cạnh \(uv\) có mặt.

Gọi hai tam giác là \(T_1,T_2\). Khi cả hai cùng xuất hiện, cần tổng cộng năm cạnh khác nhau:

\[
P(Y_{T_1}=1,Y_{T_2}=1)=p^5.
\]

Trong khi:

\[
P(Y_{T_1}=1)P(Y_{T_2}=1)=p^6.
\]

Với \(0<p<1\):

\[
p^5>p^6.
\]

Do đó hiệp phương sai dương:

\[
\operatorname{Cov}(Y_{T_1},Y_{T_2})
=p^5-p^6>0.
\]

### 8.3. Bài học từ ví dụ

Các biến chỉ báo cạnh là độc lập, nhưng các biến chỉ báo tam giác không độc lập vì chúng có thể dùng chung cạnh.

Không thể suy luận rằng mọi đại lượng được xây dựng từ các biến độc lập cũng sẽ độc lập. Phép biến đổi và cấu trúc chồng lấp có thể tạo ra phụ thuộc.

Để phân tích số tam giác, ta có thể:

- Tính kỳ vọng bằng tính tuyến tính.
- Tính phương sai bằng cách phân loại các cặp tam giác theo số cạnh chung.
- Dùng dependency graph hoặc các bất đẳng thức chuyên biệt cho đồ thị ngẫu nhiên khi thỏa giả định.
- Dùng các cận cho biến phụ thuộc đã được chứng minh phù hợp với cấu trúc cạnh.

## 9. Lấy mẫu không hoàn lại và phụ thuộc âm

Phụ thuộc âm thường xuất hiện trong lấy mẫu không hoàn lại. Khi một phần tử được chọn, khả năng chọn các phần tử khác có thể giảm.

Ví dụ, chọn ngẫu nhiên đúng \(k\) phần tử từ \(n\) phần tử. Đặt:

\[
X_i=
\begin{cases}
1,&\text{nếu phần tử }i\text{ được chọn},\\
0,&\text{nếu không.}
\end{cases}
\]

Ta có:

\[
\sum_{i=1}^{n}X_i=k
\]

trong mọi kết quả. Vì tổng cố định, các biến không thể độc lập khi \(0<k<n\).

Mỗi phần tử có xác suất:

\[
P(X_i=1)=\frac kn.
\]

Với \(i\ne j\):

\[
P(X_i=1,X_j=1)
=
\frac{k(k-1)}{n(n-1)}.
\]

So sánh với tích xác suất biên:

\[
\frac{k(k-1)}{n(n-1)}
\le
\left(\frac kn\right)^2.
\]

Vì vậy, hai chỉ báo có hiệp phương sai không dương.

### 9.1. Không được áp dụng độc lập, nhưng vẫn có cận

Một số kết quả tập trung vẫn đúng cho lấy mẫu không hoàn lại. Chẳng hạn, các định lý kiểu Hoeffding dành cho lấy mẫu không hoàn lại cho phép chặn tổng các giá trị được lấy mà không giả vờ các lần lấy độc lập.

Điểm cần nhớ:

- Lấy mẫu không hoàn lại không phải là lấy mẫu độc lập.
- Không được dùng chứng minh Chernoff độc lập nếu không có định lý thay thế.
- Có thể dùng các bất đẳng thức đã được chứng minh cho lấy mẫu không hoàn lại hoặc cấu trúc phụ thuộc âm tương ứng.

Không phải mọi dạng “tương quan âm” đều đủ để áp dụng mọi cận Chernoff. Cần kiểm tra đúng khái niệm phụ thuộc mà định lý yêu cầu.

## 10. Cách sửa sai: chứng minh độc lập từ nguồn ngẫu nhiên

Một cách xử lý tốt là quay về các biến ngẫu nhiên cơ sở.

Giả sử thuật toán nhận các biến ngẫu nhiên cơ sở:

\[
U_1,U_2,\ldots,U_m.
\]

Nếu các \(U_j\) độc lập và mỗi kết quả \(X_i\) chỉ phụ thuộc vào một tập con riêng biệt các \(U_j\), ta có thể chứng minh các kết quả độc lập khi các tập con nguồn ngẫu nhiên rời nhau.

Quy trình:

1. Liệt kê các bit ngẫu nhiên, phép lấy mẫu hoặc lựa chọn ngẫu nhiên cơ sở.
2. Xác định mỗi biến kết quả phụ thuộc vào những nguồn nào.
3. Kiểm tra các tập nguồn có giao nhau không.
4. Nếu rời nhau và nguồn cơ sở độc lập, suy ra độc lập theo cấu trúc hàm.
5. Nếu có giao nhau, phân tích quan hệ phụ thuộc thay vì giả định độc lập.

### 10.1. Ví dụ hai phép băm

Nếu hai khóa được băm bằng hai lựa chọn độc lập từ một họ hàm băm, một số sự kiện va chạm có thể độc lập theo mô hình đã chọn.

Nhưng nếu nhiều cặp khóa dùng chung khóa băm hoặc cùng một bucket, các biến chỉ báo va chạm có thể phụ thuộc. Phải xác định chính xác họ hàm băm cung cấp loại độc lập nào: pairwise independent, \(k\)-wise independent hay một tính chất mạnh hơn.

### 10.2. k-wise independence

Một họ biến là \(k\)-wise independent nếu mọi tập con gồm tối đa \(k\) biến đều độc lập đồng thời.

Tính chất này nằm giữa pairwise independence và mutual independence:

- \(2\)-wise independence chính là độc lập từng cặp.
- \(n\)-wise independence của \(n\) biến là độc lập đồng thời.
- Các mức \(k\) ở giữa có thể đủ cho một số cận moment hoặc phân tích thuật toán cụ thể.

Ví dụ, để tính moment bậc \(r\) của tổng biến chỉ báo, có thể chỉ cần độc lập \(r\)-wise trong một số phép khai triển. Nhưng không được suy ra mọi cận đuôi mũ chỉ từ \(k\)-wise independence với \(k\) nhỏ cố định.

## 11. Cách sửa sai: điều kiện hóa theo biến ẩn

Nếu các biến phụ thuộc vì dùng chung một biến ẩn \(Z\), ta có thể điều kiện hóa theo \(Z\).

Giả sử \(X_1,\ldots,X_n\) độc lập có điều kiện khi biết \(Z\). Khi đó:

\[
E[e^{\lambda S}\mid Z]
=
\prod_{i=1}^{n}E[e^{\lambda X_i}\mid Z].
\]

Ta có thể áp dụng một cận độc lập có điều kiện, miễn là các giả định được thỏa sau khi cố định \(Z\).

Sau đó lấy kỳ vọng theo \(Z\):

\[
P(S\ge t)
=
E[P(S\ge t\mid Z)].
\]

Nếu cận có điều kiện đúng với mọi giá trị của \(Z\) và vế phải được chặn đồng đều bởi \(\varepsilon\), thì:

\[
P(S\ge t)\le\varepsilon.
\]

Nếu cận phụ thuộc vào \(Z\), phải lấy trung bình cận đó; không được thay tham số ngẫu nhiên bằng kỳ vọng một cách tùy tiện.

### 11.1. Công thức hiệp phương sai toàn phần

Với hai biến \(X,Y\) và biến ẩn \(Z\):

\[
\operatorname{Cov}(X,Y)
=
E[\operatorname{Cov}(X,Y\mid Z)]
+
\operatorname{Cov}(E[X\mid Z],E[Y\mid Z]).
\]

Nếu \(X,Y\) độc lập có điều kiện theo \(Z\), số hạng thứ nhất bằng 0. Nhưng số hạng thứ hai vẫn có thể dương.

Đó là lý do các biến có thể độc lập khi biết cấu hình chung nhưng phụ thuộc khi không quan sát cấu hình đó.

### 11.2. Khi nào điều kiện hóa hữu ích?

- Nhiều truy vấn dùng chung một cấu hình ngẫu nhiên.
- Một thuật toán có giai đoạn chọn tham số ngẫu nhiên rồi thực hiện nhiều bước.
- Dữ liệu được sinh theo một môi trường hoặc phân phối ngẫu nhiên chung.
- Một biến ẩn giải thích phần lớn tương quan giữa các sự kiện.

Điều kiện hóa có ích khi sau khi cố định biến ẩn, cấu trúc phụ thuộc trở nên đơn giản và có thể kiểm soát.

## 12. Cách sửa sai: dùng martingale

Độc lập không phải con đường duy nhất để có cận tập trung. Martingale là một công cụ quan trọng khi các bước phụ thuộc vào lịch sử nhưng có kỳ vọng có điều kiện được kiểm soát.

Một dãy:

\[
M_0,M_1,\ldots,M_n
\]

là martingale theo bộ lọc \(\mathcal F_0,\ldots,\mathcal F_n\) nếu:

1. \(M_i\) khả tích và được xác định theo thông tin đến bước \(i\).
2. \(\mathcal F_i\) chứa thông tin của \(\mathcal F_{i-1}\).
3. Kỳ vọng có điều kiện thỏa:

\[
E[M_i\mid\mathcal F_{i-1}]=M_{i-1}.
\]

Hiệu:

\[
D_i=M_i-M_{i-1}
\]

được gọi là sai phân martingale. Các sai phân thường không độc lập, nhưng có kỳ vọng có điều kiện bằng 0.

### 12.1. Bất đẳng thức Azuma–Hoeffding

Nếu \(M_i\) là martingale và:

\[
|D_i|\le c_i
\]

gần như chắc chắn, thì:

\[
\boxed{
P(M_n-M_0\ge t)
\le
\exp\left(
-\frac{t^2}{2\sum_{i=1}^{n}c_i^2}
\right).
}
\]

Cận hai phía:

\[
P(|M_n-M_0|\ge t)
\le
2\exp\left(
-\frac{t^2}{2\sum_i c_i^2}
\right).
\]

Đây là cận cho các bước phụ thuộc nhưng có cấu trúc martingale và sai phân bị chặn. Không cần giả định các sai phân độc lập.

### 12.2. Ví dụ: quá trình tiết lộ dữ liệu

Giả sử một thuật toán nhận một cấu trúc ngẫu nhiên gồm nhiều thành phần. Ta lần lượt tiết lộ từng thành phần và đặt:

\[
M_i=E[f(X)\mid\mathcal F_i],
\]

trong đó \(f(X)\) là đại lượng cần phân tích và \(\mathcal F_i\) là thông tin đã tiết lộ sau \(i\) bước.

Theo định nghĩa kỳ vọng có điều kiện, \(M_i\) tạo thành martingale. Nếu việc tiết lộ một thành phần chỉ làm thay đổi kỳ vọng có điều kiện tối đa \(c_i\), ta có thể áp dụng Azuma–Hoeffding.

Kỹ thuật này thường được dùng trong phân tích thuật toán ngẫu nhiên, đồ thị ngẫu nhiên và các quá trình xây dựng tuần tự.

### 12.3. Bất đẳng thức Freedman

Khi sai phân martingale bị chặn và ta có thông tin về tổng phương sai có điều kiện, Freedman có thể cho cận sắc hơn Azuma.

Đại lượng phương sai dự đoán là:

\[
V_n=\sum_{i=1}^{n}
E[D_i^2\mid\mathcal F_{i-1}].
\]

Dạng cận thường dùng kiểm soát xác suất \(M_n-M_0\) vượt \(t\) đồng thời \(V_n\) không vượt một ngưỡng \(v\). Điều kiện và hằng số phải được lấy đúng theo phiên bản định lý đang áp dụng.

Không được thay Freedman bằng một công thức Chernoff độc lập; đây là một định lý martingale với giả định riêng.

## 13. Cách sửa sai: bounded differences

Đôi khi các biến đầu ra phụ thuộc nhau, nhưng toàn bộ kết quả là một hàm của các đầu vào ngẫu nhiên độc lập.

Giả sử:

\[
f=f(U_1,\ldots,U_m),
\]

trong đó các \(U_i\) độc lập. Nếu thay đổi riêng \(U_i\), giữ nguyên các biến khác, làm giá trị \(f\) thay đổi không quá \(c_i\), thì \(f\) thỏa điều kiện bounded differences.

Bất đẳng thức McDiarmid cho:

\[
\boxed{
P(f-E[f]\ge t)
\le
\exp\left(
-\frac{2t^2}{\sum_{i=1}^{m}c_i^2}
\right).
}
\]

Cận hai phía:

\[
P(|f-E[f]|\ge t)
\le
2\exp\left(
-\frac{2t^2}{\sum_i c_i^2}
\right).
\]

### 13.1. Điểm khác với Hoeffding

Hoeffding thường được áp dụng trực tiếp cho tổng các biến độc lập bị chặn.

McDiarmid áp dụng cho một hàm có thể chứa các thành phần đầu ra phụ thuộc nhau, miễn là:

- Các đầu vào cơ sở \(U_i\) độc lập.
- Mỗi đầu vào có ảnh hưởng bị chặn lên hàm \(f\).

Do đó, ta không cần chứng minh các biến chỉ báo đầu ra độc lập. Ta cần chứng minh tính độc lập của nguồn đầu vào và giới hạn ảnh hưởng của từng nguồn.

### 13.2. Ví dụ: số cạnh của một đồ thị ngẫu nhiên

Trong đồ thị \(G(n,p)\), các biến chỉ báo cạnh độc lập. Một đại lượng như số cạnh là tổng các chỉ báo độc lập, nên có thể dùng Chernoff hoặc Hoeffding.

Nếu xét một đại lượng phức tạp hơn như số thành phần liên thông, các chỉ báo thành phần có thể phụ thuộc mạnh. Thay vì cố gắng coi chúng độc lập, có thể xem số thành phần liên thông là hàm của các biến chỉ báo cạnh và nghiên cứu ảnh hưởng của việc thay đổi một cạnh.

Nếu thay đổi một cạnh chỉ làm số thành phần liên thông thay đổi tối đa một đơn vị, ta có thể kiểm tra điều kiện bounded differences theo các biến cạnh độc lập và áp dụng McDiarmid.

Cần xác định chính xác đại lượng \(f\) và mức thay đổi tối đa; không phải mọi thuộc tính đồ thị đều có hằng số ảnh hưởng nhỏ.

## 14. Cách sửa sai: khai thác phụ thuộc âm hoặc cấu trúc đặc biệt

Một số họ biến phụ thuộc vẫn thỏa các bất đẳng thức tập trung tương tự trường hợp độc lập.

### 14.1. Negative association

Một họ biến có phụ thuộc âm (negative association) nếu các nhóm biến tăng theo các hàm đơn điệu trên các tập chỉ số rời nhau có hiệp phương sai không dương, dưới định nghĩa chính thức của tính chất này.

Trực giác: khi một nhóm biến nhận giá trị lớn, nhóm biến rời nhau khác có xu hướng nhận giá trị nhỏ hơn.

Một số quá trình lấy mẫu không hoàn lại và một số mô hình phân phối có cấu trúc phụ thuộc âm thỏa tính chất này. Với đúng giả định, có thể áp dụng các cận Chernoff-type cho tổng.

Tuy nhiên:

- Hiệp phương sai từng cặp không dương chưa chắc đã chứng minh negative association.
- Không phải mọi hệ phụ thuộc âm đều thỏa mọi dạng cận giống độc lập.
- Cần trích đúng định lý và xác minh mô hình thỏa định nghĩa của nó.

### 14.2. Dependency graph

Một đồ thị phụ thuộc mô tả cặp biến nào có thể phụ thuộc trực tiếp. Nếu hai tập đỉnh của đồ thị không có cạnh nối giữa chúng, các nhóm biến tương ứng có thể độc lập theo định nghĩa dependency graph đang sử dụng.

Cấu trúc này hữu ích khi mỗi biến chỉ phụ thuộc vào một vùng dữ liệu cục bộ.

Ví dụ:

- Biến chỉ báo tam giác phụ thuộc vào các cạnh tạo thành tam giác.
- Hai tam giác có thể phụ thuộc nếu chúng dùng chung cạnh.
- Hai tam giác rời cạnh độc lập trong mô hình cạnh độc lập.

Từ dependency graph, các định lý như Janson hoặc các cận cho tổng biến phụ thuộc cục bộ có thể cho xác suất đuôi hữu ích. Mỗi định lý có điều kiện riêng về đồ thị phụ thuộc, xác suất biên và cách các sự kiện giao nhau; không có một công thức chung áp dụng cho mọi dependency graph.

### 14.3. Chia khối

Nếu các biến có phụ thuộc mạnh bên trong từng khối nhưng các khối độc lập với nhau, ta có thể:

1. Gom các biến thành các khối.
2. Tính tổng đóng góp của từng khối.
3. Chặn khoảng giá trị hoặc moment của mỗi tổng khối.
4. Áp dụng cận độc lập cho các tổng khối nếu chúng thực sự độc lập.

Cách này có thể làm cận yếu hơn vì mỗi khối có khoảng giá trị rộng hơn, nhưng vẫn hợp lệ.

## 15. So sánh các công cụ theo giả định

| Công cụ | Giả định chính | Có cần độc lập giữa các thành phần? |
|---|---|---|
| Tuyến tính của kỳ vọng | Các kỳ vọng tồn tại | Không |
| Union bound | Các biến cố đo được | Không |
| Markov | Biến không âm, kỳ vọng hữu hạn | Không |
| Chebyshev | Phương sai hữu hạn | Không |
| Công thức phương sai tổng | Phải tính đủ hiệp phương sai | Không; độc lập là một trường hợp đặc biệt |
| Chernoff cổ điển | Tổng Bernoulli độc lập hoặc giả định thay thế phù hợp | Có, trong phiên bản cổ điển |
| Hoeffding cho tổng | Các biến độc lập và bị chặn | Có |
| Azuma–Hoeffding | Martingale, sai phân bị chặn | Không cần sai phân độc lập |
| McDiarmid | Đầu vào cơ sở độc lập, ảnh hưởng từng đầu vào bị chặn | Cần độc lập của đầu vào cơ sở |
| Cận cho negative association | Phải chứng minh đúng tính chất phụ thuộc âm | Không cần độc lập hoàn toàn |
| Cận dependency graph | Phải chứng minh cấu trúc phụ thuộc cục bộ và các giả định của định lý | Không cần độc lập hoàn toàn |

Bảng này là hướng dẫn chọn công cụ, không thay thế phát biểu định lý chính xác. Khi dùng một bất đẳng thức, hãy ghi rõ biến, ngưỡng, tham số và giả định.

## 16. Quy trình kiểm tra trước khi áp dụng cận độc lập

Có thể dùng quy trình sau cho một bài toán thuật toán.

### Bước 1: Định nghĩa biến ngẫu nhiên

Viết rõ mỗi biến đại diện cho sự kiện nào. Tránh mô tả mơ hồ như “mỗi bước thành công”.

### Bước 2: Xác định nguồn ngẫu nhiên

Liệt kê các bit ngẫu nhiên, phép lấy mẫu, hoán vị, cạnh hoặc lựa chọn được sinh ra.

### Bước 3: Kiểm tra độc lập

Với từng cặp biến, xác định chúng có dùng chung nguồn ngẫu nhiên hoặc dữ liệu không. Sau đó kiểm tra độc lập đồng thời nếu định lý yêu cầu.

### Bước 4: Xác định mức độc lập

Phân biệt:

- Độc lập đồng thời.
- Độc lập từng cặp.
- \(k\)-wise independence.
- Độc lập có điều kiện.
- Phụ thuộc âm.
- Phụ thuộc cục bộ qua dependency graph.

Không thay một giả định mạnh bằng giả định yếu hơn mà không có định lý hỗ trợ.

### Bước 5: Chọn cận đúng

- Chỉ cần kỳ vọng: dùng tính tuyến tính.
- Cần xác suất một trong nhiều lỗi xảy ra: union bound.
- Có biến tổng không âm và kỳ vọng: Markov.
- Có phương sai tổng hoặc hiệp phương sai: Chebyshev.
- Có biến độc lập bị chặn: Hoeffding.
- Có tổng Bernoulli độc lập: Chernoff.
- Có martingale và sai phân bị chặn: Azuma hoặc Freedman.
- Có đầu vào độc lập và ảnh hưởng bị chặn: McDiarmid.
- Có phụ thuộc âm hoặc cục bộ: tìm định lý chuyên biệt tương ứng.

### Bước 6: Kiểm tra tham số

Đảm bảo:

- Kỳ vọng là kỳ vọng của đúng biến tổng.
- Phương sai có tính hiệp phương sai.
- Ngưỡng nằm trong miền định lý.
- Các biến có khoảng giá trị hoặc moment cần thiết.
- Xác suất có điều kiện được tính theo đúng lịch sử.

### Bước 7: Nêu kết luận có điều kiện

Một kết luận tốt nên nói rõ:

- Cận xác suất là gì.
- Áp dụng cho mô hình ngẫu nhiên nào.
- Dựa trên giả định độc lập hoặc phụ thuộc nào.
- Đại lượng nào được chặn: số lỗi, số lần thử, thời gian chạy hay bộ nhớ.
- Điều gì sẽ thay đổi nếu giả định không còn đúng.

## 17. Ví dụ chọn đúng công cụ trong phân tích thuật toán

### 17.1. Tổng các lần tung đồng xu độc lập

Một thuật toán thực hiện \(n\) phép thử Bernoulli độc lập với xác suất thành công \(p\). Số lần thành công:

\[
S=\sum_{i=1}^{n}X_i.
\]

Ở đây các biến độc lập đồng thời, nên:

\[
E[S]=np
\]

và có thể dùng Chernoff để chặn xác suất \(S\) lệch xa \(np\).

### 17.2. Lấy đúng k phần tử từ n phần tử

Đặt \(X_i=1\) nếu phần tử \(i\) được chọn. Ta biết:

\[
\sum_iX_i=k.
\]

Các biến phụ thuộc vì tổng cố định. Có thể tính kỳ vọng và hiệp phương sai trực tiếp, hoặc dùng các định lý dành cho lấy mẫu không hoàn lại. Không áp dụng Chernoff độc lập theo cách máy móc.

### 17.3. Số tam giác trong đồ thị ngẫu nhiên

Các cạnh độc lập, nhưng các biến chỉ báo tam giác có thể dùng chung cạnh. Ta có thể tính kỳ vọng bằng tuyến tính, tính phương sai qua các cặp tam giác và dùng công cụ cho dependency graph hoặc các định lý đồ thị ngẫu nhiên.

### 17.4. Số thành phần liên thông

Các biến chỉ báo một đỉnh thuộc thành phần nào đó không độc lập. Tuy nhiên, số thành phần là hàm của các biến cạnh độc lập trong mô hình \(G(n,p)\). Nếu thay đổi một cạnh làm số thành phần thay đổi tối đa một, bounded differences có thể là một hướng phù hợp.

### 17.5. Thuật toán thích nghi với xác suất thành công có điều kiện

Giả sử tại bước \(i\), thuật toán có xác suất thành công có điều kiện ít nhất \(p\), bất kể lịch sử thất bại. Gọi \(F_i\) là biến cố thất bại ở bước \(i\). Khi đó:

\[
P(F_i\mid F_1,\ldots,F_{i-1})\le1-p.
\]

Suy ra:

\[
P(F_1\cap\cdots\cap F_k)\le(1-p)^k.
\]

Các lần thử không cần độc lập hoàn toàn; cận có điều kiện đủ để chặn xác suất chưa thành công. Đây là ví dụ cho thấy phải kiểm tra cấu trúc xác suất thực tế thay vì chỉ hỏi các biến có độc lập hay không.

## 18. Các lỗi thường gặp

- **Cộng xác suất biên rồi dùng Chernoff.** Tổng kỳ vọng có thể đúng, nhưng Chernoff còn cần độc lập hoặc giả định thay thế.
- **Nhầm tuyến tính của kỳ vọng với độc lập.** \(E[\sum X_i]=\sum E[X_i]\) luôn đúng khi các kỳ vọng tồn tại.
- **Dùng tích xác suất cho các biến cố phụ thuộc.** Công thức giao bằng tích chỉ đúng khi các biến cố độc lập theo điều kiện cần thiết.
- **Bỏ qua hiệp phương sai.** Phương sai tổng phải chứa các số hạng \(2\operatorname{Cov}(X_i,X_j)\).
- **Cho rằng pairwise independence là đủ cho mọi cận.** Nó có thể đủ để cộng phương sai, nhưng không tự động cho phép phân tích moment sinh như độc lập đồng thời.
- **Nhìn thấy nguồn ngẫu nhiên độc lập rồi kết luận đầu ra độc lập.** Nhiều đầu ra có thể cùng phụ thuộc vào một nguồn hoặc một phần dữ liệu.
- **Nhầm độc lập có điều kiện với độc lập vô điều kiện.** Biết một biến ẩn có thể làm các biến độc lập có điều kiện nhưng vẫn tương quan khi bỏ điều kiện.
- **Cho rằng phụ thuộc luôn làm cận yếu hơn theo cùng một cách.** Phụ thuộc dương, âm và cục bộ có tác động khác nhau.
- **Dùng union bound rồi yêu cầu các biến cố độc lập.** Union bound không cần độc lập.
- **Dùng Chebyshev mà bỏ qua cách tính phương sai.** Chebyshev không cần độc lập, nhưng phương sai phải đúng.
- **Dùng Hoeffding chỉ vì các biến bị chặn.** Phiên bản cổ điển cho tổng còn yêu cầu độc lập.
- **Áp dụng martingale mà không xác định bộ lọc.** Cần xác định thông tin quá khứ và chứng minh kỳ vọng có điều kiện.
- **Áp dụng McDiarmid cho đầu vào phụ thuộc.** Phải chứng minh các biến đầu vào cơ sở độc lập và giới hạn ảnh hưởng từng biến.
- **Gọi mọi tương quan âm là negative association.** Đây là một tính chất mạnh hơn điều kiện hiệp phương sai từng cặp không dương.
- **Dùng dependency graph mà không chứng minh tính độc lập giữa các nhóm không kề nhau.** Đồ thị phải thực sự mô tả quan hệ phụ thuộc theo định nghĩa định lý.
- **Thay tham số ngẫu nhiên bằng kỳ vọng của nó.** Cận có điều kiện phụ thuộc vào biến ẩn phải được lấy trung bình đúng cách.
- **Bỏ qua tính thích nghi.** Kết quả của bước trước có thể làm thay đổi phân phối bước sau.
- **Báo cáo cận như bảo đảm tuyệt đối.** Cận xác suất luôn gắn với một mức xác suất lỗi và mô hình ngẫu nhiên cụ thể.

## 19. Bài tập tự kiểm tra

1. Tính tuyến tính của kỳ vọng có cần các biến độc lập không?
2. Union bound có cần các biến cố độc lập không?
3. Nêu điều kiện áp dụng Markov cho biến \(X\).
4. Chebyshev cần những thông tin nào?
5. Viết công thức phương sai của tổng \(S=\sum_iX_i\).
6. Vì sao không thể bỏ hiệp phương sai khi các biến phụ thuộc?
7. Trong phản ví dụ \(X_i=Z\), với \(Z\sim\operatorname{Bernoulli}(1/2)\), tổng \(S\) nhận các giá trị nào?
8. Phương sai của tổng trong phản ví dụ tương quan hoàn toàn là bao nhiêu?
9. Phân biệt pairwise independence và mutual independence.
10. Vì sao các biến chỉ báo tam giác có thể phụ thuộc dù các cạnh trong \(G(n,p)\) độc lập?
11. Lấy mẫu không hoàn lại tạo loại phụ thuộc nào trong các chỉ báo chọn phần tử?
12. Khi nào có thể dùng điều kiện hóa theo biến ẩn?
13. Martingale khác dãy biến độc lập ở điểm nào?
14. McDiarmid yêu cầu độc lập ở đâu?
15. Dependency graph giúp mô tả loại phụ thuộc nào?
16. Nếu chỉ biết mỗi biến có kỳ vọng \(p_i\), có thể kết luận xác suất tổng vượt ngưỡng bằng Chernoff không?
17. Nếu các biến độc lập có điều kiện theo \(Z\), điều đó có bảo đảm chúng độc lập vô điều kiện không?
18. Vì sao mô phỏng không thay thế việc kiểm tra giả định của định lý?

**Đáp án gợi ý**

1. Không. Chỉ cần các kỳ vọng tồn tại.
2. Không.
3. \(X\ge0\), kỳ vọng hữu hạn và ngưỡng \(t>0\).
4. Kỳ vọng, phương sai hữu hạn và ngưỡng lệch \(t>0\).
5. \(\operatorname{Var}(S)=\sum_i\operatorname{Var}(X_i)+2\sum_{i<j}\operatorname{Cov}(X_i,X_j)\).
6. Vì các biến có thể cùng tăng hoặc giảm; hiệp phương sai có thể là phần lớn phương sai tổng.
7. \(S=0\) hoặc \(S=n\), mỗi trường hợp xác suất \(1/2\).
8. \(n^2/4\).
9. Pairwise chỉ yêu cầu mọi cặp độc lập; mutual yêu cầu mọi nhóm con độc lập đồng thời.
10. Hai tam giác có thể dùng chung cạnh, nên biến chỉ báo cùng phụ thuộc vào trạng thái cạnh đó.
11. Thường là phụ thuộc âm; tổng các chỉ báo bằng đúng số phần tử được lấy.
12. Khi một biến ẩn giải thích phụ thuộc và sau khi cố định nó, các biến trở nên độc lập hoặc dễ phân tích hơn.
13. Martingale chỉ yêu cầu kỳ vọng của bước tiếp theo có điều kiện theo quá khứ bằng giá trị hiện tại; các bước không cần độc lập.
14. Các đầu vào cơ sở phải độc lập; hàm đầu ra có ảnh hưởng bị chặn khi thay đổi từng đầu vào.
15. Phụ thuộc cục bộ giữa các biến; các nhóm không có cạnh nối phải độc lập theo định nghĩa dependency graph được dùng.
16. Không. Cần độc lập hoặc giả định phụ thuộc thay thế của cận.
17. Không. Một biến ẩn chung có thể tạo tương quan vô điều kiện.
18. Vì số mẫu hữu hạn không chứng minh độc lập hay bảo đảm một bất đẳng thức đúng với mô hình.

## 20. Ghi nhớ

Không được áp dụng cận độc lập chỉ vì các biến có cùng phân phối hoặc vì ta biết xác suất biên của từng biến.

Các kết quả quan trọng:

\[
E\left[\sum_iX_i\right]=\sum_iE[X_i]
\]

đúng mà không cần độc lập;

\[
P\left(\bigcup_iA_i\right)\le\sum_iP(A_i)
\]

cũng không cần độc lập;

\[
\operatorname{Var}\left(\sum_iX_i\right)
=
\sum_i\operatorname{Var}(X_i)
+
2\sum_{i<j}\operatorname{Cov}(X_i,X_j)
\]

phải tính cả hiệp phương sai.

Chernoff và Hoeffding cổ điển thường yêu cầu độc lập; nếu dữ liệu phụ thuộc, hãy tìm cấu trúc phù hợp như độc lập có điều kiện, martingale, bounded differences, negative association hoặc dependency graph. Luôn xác định nguồn ngẫu nhiên, quan hệ phụ thuộc, giả định của định lý và đại lượng thực sự được chặn trước khi kết luận về xác suất lỗi hay thời gian chạy.
