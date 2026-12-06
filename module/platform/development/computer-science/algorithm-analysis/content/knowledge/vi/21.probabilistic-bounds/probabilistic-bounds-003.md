# Bất đẳng thức Chebyshev khi biết phương sai hữu hạn

Bất đẳng thức Chebyshev cho phép chặn xác suất một biến ngẫu nhiên lệch xa giá trị trung bình chỉ bằng phương sai của nó. Điểm mạnh của kết quả này là không cần biết biến ngẫu nhiên có phân bố chuẩn, đều hay thuộc một họ phân bố cụ thể nào. Chỉ cần kỳ vọng và phương sai hữu hạn, ta đã có một cận xác suất áp dụng được cho nhiều mô hình phân tích thuật toán.

Với biến ngẫu nhiên \(X\) có kỳ vọng \(\mu=\mathbb E[X]\) và phương sai hữu hạn \(\sigma^2=\operatorname{Var}(X)\), với mọi \(a>0\):

\[
\boxed{
\Pr\bigl(|X-\mu|\geq a\bigr)
\leq
\frac{\sigma^2}{a^2}.
}
\]

Nếu viết ngưỡng theo số lần độ lệch chuẩn, \(a=k\sigma\) với \(k>0\) và \(\sigma>0\), ta nhận được:

\[
\boxed{
\Pr\bigl(|X-\mu|\geq k\sigma\bigr)
\leq \frac1{k^2}.
}
\]

Trong phân tích thuật toán, \(X\) có thể là thời gian chạy của một thuật toán ngẫu nhiên trên đầu vào cố định, số phép so sánh, số lần va chạm băm, số phần tử được lấy mẫu có một thuộc tính hoặc giá trị trung bình của nhiều lần chạy. Chebyshev giúp chuyển thông tin về trung bình và phương sai thành một bảo đảm về xác suất vượt ngưỡng.

Bài học thuộc môn **Computer Science Algorithm Analysis**, nghiên cứu tính đúng đắn, thời gian và bộ nhớ của thuật toán bằng phân tích tiệm cận, khấu hao và xác suất. Ta sẽ xây dựng Chebyshev từ bất đẳng thức Markov, chứng minh điều kiện áp dụng, diễn giải cận theo độ lệch chuẩn, rồi áp dụng vào thời gian chạy ngẫu nhiên, trung bình mẫu và số lần thử nghiệm cần thiết để đạt một mức sai số với xác suất cao.

Sau bài học, bạn có thể:

- Xác định kỳ vọng và phương sai của một biến ngẫu nhiên.
- Phát biểu bất đẳng thức Chebyshev và nêu đúng điều kiện hữu hạn phương sai.
- Chứng minh Chebyshev bằng cách áp dụng Markov cho bình phương độ lệch.
- Chuyển đổi giữa ngưỡng tuyệt đối \(a\) và ngưỡng \(k\sigma\).
- Dùng Chebyshev để chặn xác suất thời gian chạy lệch khỏi kỳ vọng.
- Áp dụng Chebyshev cho trung bình của các phép đo độc lập.
- Suy ra số lần thử nghiệm đủ để bảo đảm một sai số và xác suất thất bại cho trước.
- Phân biệt cận xác suất với xác suất chính xác và nhận diện khi cận quá yếu.
- Tránh dùng phương sai mẫu như thể đó là phương sai tổng thể đã biết.
- Giải thích giới hạn của Chebyshev khi dữ liệu có đuôi nặng hoặc phương sai không hữu hạn.

## 1. Biến ngẫu nhiên, kỳ vọng và phương sai

Một biến ngẫu nhiên \(X\) gán một giá trị số cho mỗi kết quả của phép thử ngẫu nhiên. Trong phân tích thuật toán, biến này thường biểu diễn một đại lượng chi phí hoặc kết quả có thể thay đổi theo lựa chọn ngẫu nhiên.

Ví dụ:

- \(T\): thời gian chạy của thuật toán ngẫu nhiên.
- \(C\): số phép so sánh được thực hiện.
- \(H\): số lần va chạm trong bảng băm.
- \(M\): số phần tử có thuộc tính cần quan tâm trong một mẫu.
- \(\bar X\): trung bình của các phép đo lặp lại.

### Kỳ vọng

Kỳ vọng là giá trị trung bình có trọng số theo xác suất. Với biến ngẫu nhiên rời rạc:

\[
\mathbb E[X]=\sum_x x\Pr[X=x].
\]

Với biến liên tục có mật độ xác suất \(f_X\):

\[
\mathbb E[X]=\int_{-\infty}^{\infty}x f_X(x)\,dx,
\]

nếu tích phân tồn tại theo nghĩa cần thiết.

Kỳ vọng mô tả vị trí trung tâm của phân bố, nhưng không cho biết các giá trị phân tán quanh trung tâm nhiều hay ít.

### Phương sai

Phương sai đo mức độ phân tán quanh kỳ vọng:

\[
\boxed{
\operatorname{Var}(X)
=
\mathbb E[(X-\mu)^2]
}
\]

với \(\mu=\mathbb E[X]\).

Ta thường ký hiệu:

\[
\sigma^2=\operatorname{Var}(X),
\qquad
\sigma=\sqrt{\operatorname{Var}(X)}.
\]

Đại lượng \(\sigma\) được gọi là độ lệch chuẩn. Phương sai có đơn vị bình phương của đại lượng ban đầu; độ lệch chuẩn có cùng đơn vị với \(X\).

Một công thức tương đương thường thuận tiện khi tính toán là:

\[
\operatorname{Var}(X)=\mathbb E[X^2]-(\mathbb E[X])^2,
\]

miễn các kỳ vọng liên quan hữu hạn.

### Ví dụ tính kỳ vọng và phương sai

Giả sử \(X\) nhận các giá trị \(0,1,2,3,4\), mỗi giá trị có xác suất \(1/5\).

Kỳ vọng:

\[
\mu=\mathbb E[X]
=\frac{0+1+2+3+4}{5}=2.
\]

Phương sai:

\[
\begin{aligned}
\sigma^2
&=\frac{(0-2)^2+(1-2)^2+(2-2)^2
 +(3-2)^2+(4-2)^2}{5}\\
&=\frac{4+1+0+1+4}{5}=2.
\end{aligned}
\]

Vì vậy, độ lệch chuẩn là \(\sigma=\sqrt2\). Khi biết \(\mu\) và \(\sigma^2\), ta có thể dùng Chebyshev mà không cần liệt kê xác suất của từng giá trị ở các bước tiếp theo.

## 2. Bất đẳng thức Markov: công cụ nền tảng

Chebyshev có thể được chứng minh trực tiếp từ bất đẳng thức Markov.

**Bất đẳng thức Markov.** Nếu \(Y\) là biến ngẫu nhiên không âm và \(\mathbb E[Y]\) hữu hạn, thì với mọi \(t>0\):

\[
\boxed{
\Pr[Y\geq t]\leq\frac{\mathbb E[Y]}{t}.
}
\]

Trực giác là nếu \(Y\) thường nhỏ, xác suất để nó đạt một ngưỡng lớn không thể quá cao. Mỗi lần \(Y\geq t\), biến \(Y\) đóng góp ít nhất \(t\) vào kỳ vọng.

### Chứng minh Markov

Vì \(Y\geq0\), ta có bất đẳng thức điểm một:

\[
Y\geq t\cdot\mathbf 1_{\{Y\geq t\}},
\]

trong đó \(\mathbf 1_A\) là biến chỉ thị bằng \(1\) nếu biến cố \(A\) xảy ra và bằng \(0\) nếu không.

Lấy kỳ vọng hai vế:

\[
\mathbb E[Y]
\geq
t\,\mathbb E[\mathbf 1_{\{Y\geq t\}}].
\]

Kỳ vọng của biến chỉ thị bằng xác suất của biến cố, nên:

\[
\mathbb E[Y]\geq t\Pr[Y\geq t].
\]

Chia cho \(t>0\):

\[
\Pr[Y\geq t]\leq\frac{\mathbb E[Y]}{t}.
\]

Đó là bất đẳng thức Markov.

### Vì sao Markov phù hợp với Chebyshev?

Biến \(X\) có thể nhận giá trị âm, nên không thể áp dụng Markov trực tiếp cho \(X-\mu\). Nhưng bình phương độ lệch luôn không âm:

\[
Y=(X-\mu)^2\geq0.
\]

Kỳ vọng của biến mới chính là phương sai:

\[
\mathbb E[Y]=\sigma^2.
\]

Sự biến đổi này cho phép dùng Markov để chặn xác suất độ lệch tuyệt đối của \(X\).

## 3. Phát biểu bất đẳng thức Chebyshev

Cho \(X\) là biến ngẫu nhiên có kỳ vọng hữu hạn:

\[
\mu=\mathbb E[X]
\]

và phương sai hữu hạn:

\[
0\leq\sigma^2=\mathbb E[(X-\mu)^2]<\infty.
\]

Khi đó, với mọi \(a>0\):

\[
\boxed{
\Pr(|X-\mu|\geq a)
\leq
\frac{\sigma^2}{a^2}.
}
\]

Tương đương, xác suất biến ngẫu nhiên nằm trong khoảng cách nhỏ hơn \(a\) so với kỳ vọng có cận dưới:

\[
\boxed{
\Pr(|X-\mu|<a)
\geq
1-\frac{\sigma^2}{a^2}.
}
\]

Nếu muốn viết sự kiện dưới dạng khoảng mở, ta có thể viết:

\[
\Pr(|X-\mu|<a)
=
\Pr(\mu-a<X<\mu+a).
\]

Khi dùng sự kiện có dấu \(\leq\) thay vì \(<\), cần giữ nhất quán với biến cố bổ sung. Dạng chuẩn và an toàn nhất để sử dụng là cận đuôi:

\[
\Pr(|X-\mu|\geq a)\leq\sigma^2/a^2.
\]

### Diễn giải

Chebyshev nói rằng xác suất lệch ít nhất \(a\) đơn vị khỏi kỳ vọng bị chặn bởi phương sai chia cho bình phương ngưỡng. Khi ngưỡng tăng gấp đôi, cận giảm bốn lần. Khi phương sai giảm một nửa mà ngưỡng giữ nguyên, cận cũng giảm một nửa.

Đây là cận trên, không phải công thức xác suất chính xác. Nếu vế phải bằng \(0.2\), điều đó có nghĩa xác suất không vượt quá \(20\%\); xác suất thật có thể nhỏ hơn nhiều.

Vì mọi xác suất không vượt quá \(1\), có thể viết cận hữu ích hơn trong trường hợp ngưỡng nhỏ:

\[
\Pr(|X-\mu|\geq a)
\leq
\min\left(1,\frac{\sigma^2}{a^2}\right).
\]

## 4. Chứng minh Chebyshev từ Markov

Đặt biến ngẫu nhiên:

\[
Y=(X-\mu)^2.
\]

Ta có \(Y\geq0\), nên có thể áp dụng Markov. Với \(a>0\):

\[
|X-\mu|\geq a
\quad\Longleftrightarrow\quad
(X-\mu)^2\geq a^2.
\]

Do đó:

\[
\Pr(|X-\mu|\geq a)
=
\Pr((X-\mu)^2\geq a^2).
\]

Áp dụng Markov cho \(Y\) tại ngưỡng \(a^2\):

\[
\Pr((X-\mu)^2\geq a^2)
\leq
\frac{\mathbb E[(X-\mu)^2]}{a^2}.
\]

Theo định nghĩa phương sai:

\[
\mathbb E[(X-\mu)^2]=\sigma^2.
\]

Suy ra:

\[
\boxed{
\Pr(|X-\mu|\geq a)
\leq\frac{\sigma^2}{a^2}.
}
\]

Chứng minh chỉ dùng tính không âm của bình phương độ lệch và phương sai hữu hạn. Không cần giả định phân bố của \(X\) đối xứng, liên tục, chuẩn hay độc lập với một biến nào khác.

### Điều kiện hữu hạn phương sai có vai trò gì?

Phương sai hữu hạn bảo đảm \(\mathbb E[(X-\mu)^2]\) là một số hữu hạn để Markov tạo ra cận có ý nghĩa. Nếu phương sai vô hạn hoặc không tồn tại, biểu thức \(\sigma^2/a^2\) không cho một cận hữu hạn hữu ích.

Nếu \(\sigma^2=0\), thì:

\[
\mathbb E[(X-\mu)^2]=0.
\]

Vì bình phương độ lệch không âm, điều này kéo theo \(X=\mu\) gần như chắc chắn. Khi đó, với mọi \(a>0\):

\[
\Pr(|X-\mu|\geq a)=0.
\]

Chebyshev vẫn đúng và cho cận bằng \(0\).

## 5. Dạng chuẩn hóa theo độ lệch chuẩn

Nếu \(\sigma>0\), đặt \(a=k\sigma\) với \(k>0\). Thay vào Chebyshev:

\[
\Pr(|X-\mu|\geq k\sigma)
\leq
\frac{\sigma^2}{k^2\sigma^2}
=
\boxed{\frac1{k^2}}.
\]

Một số mức thường dùng:

| Khoảng cách tính theo độ lệch chuẩn | Cận xác suất ở ngoài khoảng |
|---:|---:|
| \(2\sigma\) | \(1/4=25\%\) |
| \(3\sigma\) | \(1/9\approx11.11\%\) |
| \(4\sigma\) | \(1/16=6.25\%\) |
| \(5\sigma\) | \(1/25=4\%\) |
| \(10\sigma\) | \(1/100=1\%\) |

Bảng chỉ thể hiện cận trên tổng quát. Với phân bố cụ thể, xác suất thật có thể nhỏ hơn đáng kể.

### Ví dụ với biến ngẫu nhiên rời rạc

Ở ví dụ trước, \(X\) đều trên \(\{0,1,2,3,4\}\), có \(\mu=2\) và \(\sigma^2=2\).

Chọn \(a=2\):

\[
\Pr(|X-2|\geq2)
\leq
\frac2{2^2}
=\frac12.
\]

Thực tế, biến cố xảy ra khi \(X=0\) hoặc \(X=4\), có xác suất:

\[
\Pr(|X-2|\geq2)=\frac25=0.4.
\]

Chebyshev cho \(0.5\), lớn hơn xác suất thật \(0.4\), nhưng vẫn là một bảo đảm đúng. Ta không cần dùng phân bố cụ thể để có cận này.

## 6. Tìm ngưỡng từ mức xác suất mong muốn

Nhiều bài toán không cho sẵn \(a\). Thay vào đó, ta muốn xác suất sai lệch không vượt quá \(\delta\), với \(0<\delta<1\).

Yêu cầu:

\[
\Pr(|X-\mu|\geq a)\leq\delta.
\]

Theo Chebyshev, điều này được bảo đảm nếu:

\[
\frac{\sigma^2}{a^2}\leq\delta.
\]

Suy ra:

\[
a^2\geq\frac{\sigma^2}{\delta}
\]

và vì \(a>0\):

\[
\boxed{
a\geq\frac{\sigma}{\sqrt{\delta}}.
}
\]

Do đó:

\[
\Pr\left(
|X-\mu|<\frac{\sigma}{\sqrt{\delta}}
\right)
\geq1-\delta.
\]

Có thể diễn giải: với xác suất ít nhất \(1-\delta\), giá trị \(X\) nằm trong khoảng bán kính \(\sigma/\sqrt{\delta}\) quanh kỳ vọng.

### Ví dụ

Giả sử độ lệch chuẩn của thời gian chạy là \(12\) mili giây. Muốn xác suất thời gian chạy lệch khỏi trung bình ít nhất \(a\) không vượt quá \(0.04\), chọn:

\[
a\geq\frac{12}{\sqrt{0.04}}
=\frac{12}{0.2}
=60.
\]

Vì vậy, Chebyshev bảo đảm:

\[
\Pr(|T-\mathbb E[T]|\geq60\text{ ms})
\leq0.04.
\]

Đây là bảo đảm phân bố tự do. Ta không cần giả định thời gian chạy có phân bố chuẩn.

## 7. Chặn hai phía và chặn từng phía

Chebyshev chuẩn kiểm soát độ lệch tuyệt đối, nghĩa là gộp cả hai phía:

\[
|X-\mu|\geq a
\]

tương đương với hợp của hai biến cố:

\[
X-\mu\geq a
\quad\text{hoặc}\quad
X-\mu\leq-a.
\]

Do đó:

\[
\Pr(|X-\mu|\geq a)
=
\Pr(X-\mu\geq a)+\Pr(X-\mu\leq-a),
\]

vì hai biến cố rời nhau.

Từ Chebyshev, mỗi xác suất một phía riêng lẻ cũng không vượt quá \(\sigma^2/a^2\), vì mỗi biến cố là tập con của biến cố độ lệch tuyệt đối. Tuy nhiên, nếu muốn một cận một phía sắc hơn, có thể dùng bất đẳng thức khác như Cantelli. Bài học này tập trung vào Chebyshev hai phía.

### Không tự chia đôi cận

Không thể tự động kết luận mỗi phía có cận \(\sigma^2/(2a^2)\). Điều đó chỉ có thể suy ra nếu có thêm tính đối xứng thích hợp của phân bố. Chebyshev không giả định đối xứng.

## 8. Áp dụng vào thời gian chạy của thuật toán ngẫu nhiên

Giả sử với một đầu vào cố định \(x\), thuật toán có lựa chọn ngẫu nhiên \(R\), và thời gian chạy là:

\[
T=T(x,R).
\]

Nếu kỳ vọng và phương sai theo \(R\) hữu hạn, ta có:

\[
\Pr_R\left(
|T-\mathbb E_R[T]|\geq a
\right)
\leq
\frac{\operatorname{Var}_R(T)}{a^2}.
\]

Cận này nói về độ dao động của thời gian chạy quanh kỳ vọng khi giữ đầu vào cố định. Nó không phải cận thời gian xấu nhất; một số lần chạy vẫn có thể chậm hơn trung bình, nhưng xác suất vượt một ngưỡng đã được chặn.

### Ví dụ thời gian chạy

Một thuật toán ngẫu nhiên trên một đầu vào cố định có:

\[
\mathbb E[T]=120\text{ ms},
\qquad
\operatorname{Var}(T)=400\text{ ms}^2.
\]

Độ lệch chuẩn là \(20\) ms. Ta muốn chặn xác suất thời gian chạy cách trung bình ít nhất \(40\) ms:

\[
\Pr(|T-120|\geq40)
\leq
\frac{400}{40^2}
=
\frac14.
\]

Vậy xác suất thời gian chạy nằm trong khoảng mở \((80,160)\) ms ít nhất là \(3/4\), theo cận Chebyshev.

### Khi cần chặn thời gian chạy vượt ngưỡng trên

Nếu mục tiêu là:

\[
\Pr(T\geq t),
\]

và \(t>\mu\), thì:

\[
\{T\geq t\}\subseteq\{|T-\mu|\geq t-\mu\}.
\]

Vì thế:

\[
\boxed{
\Pr(T\geq t)
\leq
\frac{\sigma^2}{(t-\mu)^2}.
}
\]

Đây là cách dùng Chebyshev để ước lượng xác suất vượt một thời hạn hoặc ngưỡng tài nguyên. Nếu \(t\leq\mu\), cận này không cung cấp thông tin hữu ích về sự kiện vượt ngưỡng đó.

### Phân biệt với thời gian trung bình theo đầu vào

Nếu đầu vào cũng ngẫu nhiên, có thể có hai nguồn dao động: phân bố đầu vào \(X\) và lựa chọn ngẫu nhiên nội bộ \(R\). Phải nêu rõ phương sai đang xét là:

- \(\operatorname{Var}_R(T(x,R))\) với đầu vào \(x\) cố định; hoặc
- \(\operatorname{Var}_{X,R}(T(X,R))\) khi cả hai nguồn đều ngẫu nhiên.

Không được lấy phương sai theo một mô hình rồi áp dụng cận cho mô hình khác.

## 9. Chebyshev cho trung bình của nhiều phép đo

Một ứng dụng quan trọng là ước lượng kỳ vọng bằng cách chạy thí nghiệm nhiều lần. Giả sử:

\[
X_1,X_2,\ldots,X_n
\]

là các biến ngẫu nhiên độc lập, cùng phân bố, có:

\[
\mathbb E[X_i]=\mu,
\qquad
\operatorname{Var}(X_i)=\sigma^2<\infty.
\]

Trung bình mẫu:

\[
\bar X=\frac1n\sum_{i=1}^{n}X_i.
\]

Theo tính tuyến tính của kỳ vọng:

\[
\mathbb E[\bar X]
=
\frac1n\sum_{i=1}^{n}\mathbb E[X_i]
=\mu.
\]

Do các biến độc lập, phương sai của tổng bằng tổng phương sai:

\[
\operatorname{Var}(\bar X)
=
\frac1{n^2}\sum_{i=1}^{n}\operatorname{Var}(X_i)
=
\frac{n\sigma^2}{n^2}
=
\frac{\sigma^2}{n}.
\]

Áp dụng Chebyshev cho \(\bar X\):

\[
\boxed{
\Pr(|\bar X-\mu|\geq\varepsilon)
\leq
\frac{\sigma^2}{n\varepsilon^2}.
}
\]

Cận giảm theo \(1/n\). Khi tăng số phép đo, phương sai của trung bình mẫu giảm và xác suất trung bình mẫu lệch xa kỳ vọng cũng được chặn tốt hơn.

### Vì sao cần giả thiết độc lập?

Nếu các phép đo phụ thuộc, phương sai trung bình có thêm các hiệp phương sai:

\[
\operatorname{Var}(\bar X)
=
\frac1{n^2}
\left(
\sum_i\operatorname{Var}(X_i)
+
2\sum_{i<j}\operatorname{Cov}(X_i,X_j)
\right).
\]

Các hiệp phương sai dương có thể làm phương sai lớn hơn \(\sigma^2/n\). Vì vậy, không thể dùng công thức \(\sigma^2/n\) nếu các lần chạy phụ thuộc mà không phân tích phần phụ thuộc đó.

### Trường hợp độc lập nhưng không cùng phương sai

Nếu các \(X_i\) độc lập, có cùng kỳ vọng \(\mu\), nhưng phương sai khác nhau \(\sigma_i^2\), thì:

\[
\operatorname{Var}(\bar X)
=
\frac1{n^2}\sum_{i=1}^{n}\sigma_i^2.
\]

Chebyshev vẫn áp dụng:

\[
\Pr(|\bar X-\mu|\geq\varepsilon)
\leq
\frac{\sum_i\sigma_i^2}{n^2\varepsilon^2}.
\]

Không cần các biến có cùng phân bố; điều cần cho công thức này là độc lập, cùng kỳ vọng và phương sai hữu hạn.

## 10. Suy ra số lần thử nghiệm cần thiết

Giả sử muốn trung bình mẫu sai khác với kỳ vọng thật không quá \(\varepsilon\), ngoại trừ một xác suất tối đa \(\delta\):

\[
\Pr(|\bar X-\mu|\geq\varepsilon)\leq\delta.
\]

Từ cận Chebyshev cho trung bình mẫu:

\[
\frac{\sigma^2}{n\varepsilon^2}\leq\delta.
\]

Suy ra điều kiện đủ:

\[
\boxed{
n\geq\frac{\sigma^2}{\delta\varepsilon^2}.
}
\]

Vì \(n\) là số nguyên, chọn:

\[
n=
\left\lceil
\frac{\sigma^2}{\delta\varepsilon^2}
\right\rceil
\]

là đủ theo cận này.

### Ví dụ xác định số lần chạy

Giả sử thời gian chạy trong các lần thử độc lập có phương sai:

\[
\sigma^2=25\text{ ms}^2.
\]

Ta muốn sai số của trung bình mẫu nhỏ hơn \(2\) ms với xác suất thất bại không quá \(0.05\). Khi đó:

\[
n\geq
\frac{25}{0.05\cdot2^2}
=
\frac{25}{0.2}
=125.
\]

Vậy cần ít nhất \(125\) phép đo để Chebyshev bảo đảm:

\[
\Pr(|\bar X-\mu|\geq2\text{ ms})\leq0.05.
\]

Đây là số lần đủ theo một cận tổng quát. Nếu phân bố có cấu trúc mạnh hơn hoặc dùng một bất đẳng thức tập trung sắc hơn, số phép đo cần thiết có thể nhỏ hơn.

### Tác động của độ chính xác và độ tin cậy

Công thức:

\[
n=O\left(\frac{\sigma^2}{\delta\varepsilon^2}\right)
\]

cho thấy:

- Muốn sai số \(\varepsilon\) giảm một nửa, số mẫu tăng gấp bốn.
- Muốn xác suất thất bại \(\delta\) giảm một nửa, số mẫu tăng gấp đôi.
- Phương sai tăng gấp đôi thì số mẫu đủ theo cận cũng tăng gấp đôi.

Đây là mối quan hệ hữu ích khi lập kế hoạch đo thời gian chạy, số phép so sánh hoặc chi phí của một thuật toán ngẫu nhiên.

## 11. Liên hệ với luật số lớn yếu

Luật số lớn yếu phát biểu rằng trung bình mẫu hội tụ theo xác suất về kỳ vọng khi số mẫu tăng, dưới những điều kiện thích hợp.

Trong trường hợp các biến độc lập, cùng phân bố và có phương sai hữu hạn:

\[
\Pr(|\bar X-\mu|\geq\varepsilon)
\leq
\frac{\sigma^2}{n\varepsilon^2}.
\]

Với \(\varepsilon>0\) cố định, khi \(n\to\infty\):

\[
\frac{\sigma^2}{n\varepsilon^2}\to0.
\]

Do đó:

\[
\boxed{
\lim_{n\to\infty}
\Pr(|\bar X-\mu|\geq\varepsilon)=0.
}
\]

Đây chính là hội tụ theo xác suất của \(\bar X\) về \(\mu\). Chebyshev vì thế không chỉ là một cận đuôi; nó còn cung cấp một chứng minh cơ bản cho luật số lớn yếu trong trường hợp phương sai hữu hạn và độc lập.

### Ý nghĩa trong đo thực nghiệm

Khi chạy cùng một thuật toán nhiều lần với các lựa chọn ngẫu nhiên độc lập, trung bình thời gian đo được có xu hướng gần kỳ vọng hơn khi số lần chạy tăng. Tuy nhiên:

- Điều này không bảo đảm từng lần chạy gần trung bình.
- Cần xác định rõ nguồn ngẫu nhiên tạo ra các phép đo.
- Nhiễu hệ thống hoặc các lần chạy phụ thuộc có thể làm giả thiết sai.
- Nếu phương sai không hữu hạn, chứng minh trên không áp dụng.

## 12. Kết hợp Chebyshev với hợp các biến cố

Trong một chương trình, có thể cần bảo đảm đồng thời nhiều đại lượng không lệch xa giá trị trung bình. Ví dụ, ta theo dõi thời gian chạy của nhiều tác vụ hoặc số lần truy cập của nhiều cấu trúc dữ liệu.

Giả sử có \(m\) biến ngẫu nhiên \(X_1,\ldots,X_m\), mỗi biến có kỳ vọng \(\mu_i\) và phương sai hữu hạn \(\sigma_i^2\). Với các ngưỡng \(a_i>0\), Chebyshev cho:

\[
\Pr(|X_i-\mu_i|\geq a_i)
\leq
\frac{\sigma_i^2}{a_i^2}.
\]

Theo bất đẳng thức hợp (union bound):

\[
\Pr\left(
\bigcup_{i=1}^{m}
\{|X_i-\mu_i|\geq a_i\}
\right)
\leq
\sum_{i=1}^{m}\frac{\sigma_i^2}{a_i^2}.
\]

Vì vậy:

\[
\boxed{
\Pr\left(
\forall i,\ |X_i-\mu_i|<a_i
\right)
\geq
1-\sum_{i=1}^{m}\frac{\sigma_i^2}{a_i^2}.
}
\]

Cận này không yêu cầu các biến \(X_i\) độc lập. Tuy nhiên, nếu tổng ở vế phải lớn hơn \(1\), cận dưới trở thành âm và không cung cấp thông tin hữu ích. Có thể phân bổ ngân sách xác suất \(\delta_i\) sao cho:

\[
\sum_i\delta_i\leq\delta,
\qquad
a_i\geq\frac{\sigma_i}{\sqrt{\delta_i}}.
\]

Khi đó, xác suất tất cả các đại lượng cùng nằm trong ngưỡng tương ứng ít nhất là \(1-\delta\).

### Ví dụ

Một hệ thống có bốn tác vụ, mỗi thời gian chạy \(T_i\) có phương sai không quá \(9\text{ ms}^2\). Muốn xác suất bất kỳ tác vụ nào lệch khỏi kỳ vọng ít nhất \(6\) ms không quá \(0.25\).

Với từng tác vụ:

\[
\Pr(|T_i-\mathbb E[T_i]|\geq6)
\leq\frac9{36}=\frac14.
\]

Cộng bốn cận sẽ cho \(1\), nên union bound không chứng minh được mức \(0.25\) mong muốn. Nếu phân bổ \(\delta_i=0.25/4=0.0625\) cho mỗi tác vụ, cần ngưỡng:

\[
a_i\geq\frac3{\sqrt{0.0625}}=12\text{ ms}.
\]

Với ngưỡng \(12\) ms, xác suất ít nhất một tác vụ lệch từ ngưỡng đó trở lên không vượt quá \(0.25\). Ví dụ cho thấy bảo đảm đồng thời nhiều đại lượng thường cần ngưỡng rộng hơn bảo đảm cho từng đại lượng riêng lẻ.

## 13. Chebyshev mạnh đến đâu?

Chebyshev có ưu điểm là áp dụng cho mọi phân bố có phương sai hữu hạn. Đổi lại, cận thường khá lỏng.

### Không cần biết dạng phân bố

Ta không cần biết \(X\) có phân bố chuẩn, nhị thức, Poisson hay một dạng cụ thể nào. Chỉ cần biết kỳ vọng và phương sai hữu hạn.

### Không cần tính xác suất chính xác

Một số phân bố khó tính xác suất đuôi trực tiếp. Chebyshev cho một cận tổng quát từ hai đại lượng mô tả trung tâm và độ phân tán.

### Cận giảm theo bình phương ngưỡng

Cận có dạng \(1/a^2\). Khi ngưỡng tăng, xác suất lệch xa giảm theo tốc độ đa thức. Với các biến độc lập bị chặn hoặc có điều kiện phân bố mạnh hơn, các bất đẳng thức như Hoeffding hoặc Chernoff có thể cho cận giảm theo hàm mũ.

### So sánh với một phân bố chuẩn

Nếu biết \(X\) thật sự có phân bố chuẩn, có thể tính xác suất đuôi chính xác hơn bằng hàm phân phối chuẩn. Chebyshev vẫn đúng nhưng thường không sắc. Không được suy ra \(X\) có phân bố chuẩn chỉ vì đã biết trung bình và phương sai.

| Thông tin có sẵn | Công cụ thường cân nhắc | Giả thiết bổ sung |
|---|---|---|
| Kỳ vọng hữu hạn, biến không âm | Markov | Không âm |
| Kỳ vọng và phương sai hữu hạn | Chebyshev | Phương sai hữu hạn |
| Biến chuẩn | Hàm phân phối chuẩn | Phân bố chuẩn đã biết |
| Tổng các biến độc lập bị chặn | Hoeffding | Độc lập và chặn |
| Tổng biến Bernoulli độc lập hoặc cấu trúc phù hợp | Chernoff | Điều kiện độc lập/phân bố tương ứng |

Không nên chọn một bất đẳng thức chỉ vì cận của nó trông nhỏ. Phải kiểm tra giả thiết của bất đẳng thức có đúng với biến ngẫu nhiên trong bài toán hay không.

## 14. Khi nào không thể dùng Chebyshev như mong muốn?

### Không biết phương sai

Nếu chỉ biết kỳ vọng mà không biết hoặc không thể chặn phương sai, Chebyshev chưa cho một cận số cụ thể. Ta cần tìm thêm thông tin về phân bố, miền giá trị hoặc một đại lượng moment khác.

### Phương sai vô hạn

Một số phân bố đuôi nặng có kỳ vọng hữu hạn nhưng phương sai vô hạn. Khi đó Chebyshev không cung cấp cận hữu hạn. Cần dùng phương pháp phù hợp với giả thiết yếu hơn, hoặc thay đổi đại lượng phân tích.

### Phương sai được ước lượng từ dữ liệu

Phương sai mẫu là một biến ngẫu nhiên. Thay trực tiếp phương sai mẫu vào công thức Chebyshev không tự động tạo ra bảo đảm xác suất có cùng mức tin cậy. Muốn dùng phương sai ước lượng, phải phân tích thêm sai số của ước lượng hoặc dùng một phương pháp suy luận thống kê phù hợp.

### Cận lớn hơn 1

Nếu \(\sigma^2/a^2>1\), cận thô không hữu ích vì xác suất luôn không vượt quá \(1\). Có thể ghi cận \(\min(1,\sigma^2/a^2)\), hoặc chọn một ngưỡng lớn hơn nếu mục tiêu cho phép.

### Chỉ biết cận phương sai

Nếu biết \(\operatorname{Var}(X)\leq v\), vẫn có thể dùng:

\[
\Pr(|X-\mu|\geq a)\leq\frac{v}{a^2}.
\]

Cận dùng \(v\) có thể yếu hơn cận dùng phương sai thật, nhưng vẫn đúng.

### Biến ngẫu nhiên có đơn vị hoặc thang đo khác nhau

Phương sai có đơn vị bình phương. Khi tính \(\sigma^2/a^2\), hai đơn vị triệt tiêu để xác suất không có đơn vị. Nếu dùng mili giây cho một đại lượng và giây cho đại lượng kia, phải đổi đơn vị nhất quán trước khi tính.

## 15. Quy trình áp dụng Chebyshev trong bài toán thuật toán

Khi cần chặn xác suất một đại lượng chi phí lệch khỏi kỳ vọng, hãy làm theo trình tự:

1. **Định nghĩa biến ngẫu nhiên:** xác định rõ đại lượng được đo, chẳng hạn thời gian chạy \(T\) hoặc số phép so sánh \(C\).
2. **Xác định nguồn ngẫu nhiên:** đầu vào, thuật toán hay cả hai đều ngẫu nhiên.
3. **Tìm kỳ vọng:** tính hoặc dùng một cận cho \(\mu=\mathbb E[X]\).
4. **Tìm phương sai:** tính hoặc chứng minh \(\operatorname{Var}(X)\leq v<\infty\).
5. **Xác định ngưỡng:** chọn độ lệch tuyệt đối \(a\), hoặc mức \(k\) lần độ lệch chuẩn.
6. **Áp dụng công thức:** dùng \(\Pr(|X-\mu|\geq a)\leq\sigma^2/a^2\).
7. **Kiểm tra độ hữu ích:** nếu cận lớn hơn \(1\), nó chưa cung cấp bảo đảm có ích.
8. **Diễn giải đúng:** đây là xác suất tối đa được bảo đảm, không phải xác suất chính xác.
9. **Nếu có nhiều đại lượng:** dùng union bound và phân bổ ngân sách xác suất.
10. **Nếu là trung bình mẫu:** xác minh tính độc lập và dùng phương sai của trung bình, không dùng phương sai của một phép đo đơn lẻ.

### Mẫu trình bày lời giải

“Gọi \(X\) là số phép so sánh của thuật toán trên đầu vào đã cố định, trong đó ngẫu nhiên chỉ đến từ lựa chọn nội bộ. Ta biết \(\mathbb E[X]=\mu\) và \(\operatorname{Var}(X)=\sigma^2<\infty\). Với ngưỡng \(a>0\), theo Chebyshev:

\[
\Pr(|X-\mu|\geq a)\leq\frac{\sigma^2}{a^2}.
\]

Do đó, xác suất số phép so sánh nằm ngoài khoảng \((\mu-a,\mu+a)\) không vượt quá \(\sigma^2/a^2\). Kết luận này không yêu cầu phân bố của \(X\) là chuẩn.”

## 16. Những lỗi thường gặp

**Dùng Chebyshev khi chưa xác định biến ngẫu nhiên.** Cần nêu rõ \(X\) đại diện cho thời gian, số phép toán hay đại lượng nào.

**Quên điều kiện phương sai hữu hạn.** Công thức cần \(\operatorname{Var}(X)<\infty\).

**Dùng độ lệch chuẩn thay cho phương sai ở tử số.** Với ngưỡng tuyệt đối \(a\), tử số là \(\sigma^2\), không phải \(\sigma\).

**Quên bình phương ngưỡng.** Cận là \(\sigma^2/a^2\), không phải \(\sigma^2/a\).

**Nhầm cận trên với xác suất chính xác.** Chebyshev chỉ bảo đảm xác suất không vượt cận.

**Giả định phân bố chuẩn.** Chebyshev không cần giả thiết chuẩn; ngược lại, biết hai moment cũng không đủ để kết luận phân bố chuẩn.

**Tự chia cận cho hai phía.** Không có tính đối xứng thì không thể chia đều cận cho đuôi trên và đuôi dưới.

**Áp dụng công thức phương sai trung bình khi các lần chạy phụ thuộc.** Khi có phụ thuộc, phải tính thêm hiệp phương sai.

**Dùng phương sai mẫu như phương sai thật đã biết.** Cần phân tích sai số của ước lượng hoặc một cận tin cậy cho phương sai.

**Kết luận thời gian xấu nhất từ cận quanh kỳ vọng.** Chebyshev chặn xác suất lệch xa, không loại bỏ mọi trường hợp chạy chậm.

**Bỏ qua đơn vị đo.** Độ lệch và độ lệch chuẩn phải cùng đơn vị; phương sai có đơn vị bình phương.

## 17. Bài tập tự kiểm tra

### Bài 1 — Phát biểu Chebyshev

Biến ngẫu nhiên \(X\) có kỳ vọng \(\mu\) và phương sai hữu hạn \(\sigma^2\). Viết cận cho \(\Pr(|X-\mu|\geq a)\).

**Đáp án:**

\[
\Pr(|X-\mu|\geq a)\leq\frac{\sigma^2}{a^2},
\qquad a>0.
\]

### Bài 2 — Chứng minh từ Markov

Cần chọn biến không âm nào để áp dụng Markov và chứng minh Chebyshev?

**Đáp án:** Chọn \(Y=(X-\mu)^2\). Khi đó \(\mathbb E[Y]=\sigma^2\) và sự kiện \(|X-\mu|\geq a\) tương đương \(Y\geq a^2\).

### Bài 3 — Dạng độ lệch chuẩn

Xác suất biến ngẫu nhiên lệch khỏi kỳ vọng ít nhất \(4\) độ lệch chuẩn bị chặn bởi bao nhiêu?

**Đáp án:**

\[
\Pr(|X-\mu|\geq4\sigma)\leq\frac1{16}.
\]

### Bài 4 — Tính cận số

Một đại lượng có phương sai \(36\). Chặn xác suất nó lệch khỏi kỳ vọng ít nhất \(12\) đơn vị.

**Đáp án:**

\[
\Pr(|X-\mu|\geq12)\leq\frac{36}{144}=\frac14.
\]

### Bài 5 — Tìm ngưỡng

Độ lệch chuẩn là \(5\). Muốn xác suất lệch khỏi trung bình không quá \(0.01\), cần chọn ngưỡng \(a\) ít nhất bao nhiêu theo Chebyshev?

**Đáp án:**

\[
a\geq\frac5{\sqrt{0.01}}=50.
\]

### Bài 6 — Phương sai bằng không

Nếu \(\operatorname{Var}(X)=0\), điều gì đúng với \(X\)?

**Đáp án:** \(X=\mathbb E[X]\) gần như chắc chắn. Với mọi \(a>0\), xác suất lệch ít nhất \(a\) bằng \(0\).

### Bài 7 — Thời gian chạy

Một thuật toán có thời gian chạy ngẫu nhiên với kỳ vọng \(80\) ms và phương sai \(100\text{ ms}^2\). Chặn xác suất thời gian chạy lệch khỏi kỳ vọng ít nhất \(20\) ms.

**Đáp án:**

\[
\Pr(|T-80|\geq20)\leq\frac{100}{400}=\frac14.
\]

### Bài 8 — Trung bình mẫu

Các phép đo độc lập, cùng phương sai \(\sigma^2=9\). Với \(n=100\), chặn xác suất trung bình mẫu lệch khỏi kỳ vọng ít nhất \(0.3\).

**Đáp án:**

\[
\Pr(|\bar X-\mu|\geq0.3)
\leq
\frac9{100\cdot0.09}=1.
\]

Cận này không hữu ích; cần nhiều phép đo hơn hoặc một bất đẳng thức sắc hơn.

### Bài 9 — Số mẫu cần thiết

Biết phương sai \(16\), muốn sai số trung bình mẫu không quá \(1\) với xác suất thất bại tối đa \(0.05\). Cần ít nhất bao nhiêu mẫu theo Chebyshev?

**Đáp án:**

\[
n\geq\frac{16}{0.05\cdot1^2}=320.
\]

### Bài 10 — Phụ thuộc

Vì sao không thể tự động dùng \(\operatorname{Var}(\bar X)=\sigma^2/n\) khi các phép đo phụ thuộc?

**Đáp án:** Phương sai của tổng có thêm các số hạng hiệp phương sai. Nếu không chứng minh chúng bằng \(0\), công thức \(\sigma^2/n\) không được bảo đảm.

### Bài 11 — Nhiều đại lượng

Có ba biến cố sai lệch, mỗi biến cố có xác suất không quá \(0.02\). Dùng union bound, xác suất ít nhất một biến cố xảy ra không vượt quá bao nhiêu?

**Đáp án:** Không vượt quá \(3\cdot0.02=0.06\), không cần giả định các biến cố độc lập.

### Bài 12 — Giới hạn

Chỉ biết kỳ vọng hữu hạn nhưng phương sai vô hạn. Có thể áp dụng Chebyshev với một cận hữu hạn không?

**Đáp án:** Không. Điều kiện phương sai hữu hạn không được thỏa; cần thêm giả thiết hoặc một công cụ khác.

## 18. Tiêu chí hoàn thành bài học

Bạn đã nắm được bất đẳng thức Chebyshev khi có thể:

- Định nghĩa kỳ vọng, phương sai và độ lệch chuẩn.
- Phát biểu Markov cho biến ngẫu nhiên không âm.
- Chứng minh Chebyshev bằng biến bình phương độ lệch.
- Nêu rõ điều kiện phương sai hữu hạn và ngưỡng \(a>0\).
- Chuyển đổi giữa dạng ngưỡng tuyệt đối và dạng \(k\sigma\).
- Diễn giải Chebyshev như một cận trên chứ không phải xác suất chính xác.
- Áp dụng cận cho thời gian chạy và số phép toán của thuật toán ngẫu nhiên.
- Tính phương sai của trung bình mẫu khi các phép đo độc lập.
- Suy ra số lần thử nghiệm cần thiết từ \(\sigma^2\), \(\varepsilon\) và \(\delta\).
- Liên hệ Chebyshev với luật số lớn yếu.
- Kết hợp nhiều cận bằng union bound.
- Nhận diện giới hạn khi phương sai không biết, không hữu hạn hoặc các phép đo phụ thuộc.

Chebyshev là công cụ tổng quát để chuyển thông tin về phương sai thành bảo đảm xác suất. Trong phân tích thuật toán, nó giúp định lượng mức độ dao động của thời gian chạy, số phép toán hoặc trung bình của các phép đo. Quy trình sử dụng luôn bắt đầu bằng việc xác định đúng biến ngẫu nhiên và nguồn ngẫu nhiên, sau đó chứng minh kỳ vọng và phương sai hữu hạn, chọn ngưỡng phù hợp rồi diễn giải cận một cách thận trọng. Cận có thể không sắc, nhưng đổi lại nó áp dụng rộng mà không cần biết dạng phân bố cụ thể.
