# Tính tuyến tính của kỳ vọng

## 1. Kỳ vọng của biến ngẫu nhiên

Kỳ vọng mô tả giá trị trung bình theo xác suất của một biến ngẫu nhiên. Nó là một đại lượng quan trọng khi phân tích kết quả ngẫu nhiên, đánh giá thuật toán và ước lượng chi phí trung bình của một hệ thống.

Nếu \(X\) là biến ngẫu nhiên rời rạc có hàm khối xác suất \(p_X(x)=P(X=x)\), kỳ vọng được xác định bởi

\[
E[X]=\sum_x xP(X=x),
\]

khi tổng này hội tụ tuyệt đối, tức là \(E[|X|]<\infty\).

Nếu \(X\) có mật độ xác suất \(f_X\), ta có

\[
E[X]=\int_{-\infty}^{+\infty}x f_X(x)\,dx,
\]

với điều kiện tích phân của \(|x|f_X(x)\) hữu hạn.

Kỳ vọng không nhất thiết là một giá trị mà biến ngẫu nhiên có thể nhận. Chẳng hạn, khi tung một đồng xu cân bằng và đặt \(X=1\) nếu ra ngửa, \(X=0\) nếu ra sấp, ta có \(E[X]=1/2\), dù \(X\) chỉ nhận 0 hoặc 1.

Khi tính kỳ vọng của tổng nhiều biến ngẫu nhiên, ta không cần xây dựng toàn bộ phân phối chung của chúng. Tính chất cho phép làm điều đó là **tính tuyến tính của kỳ vọng**.

## 2. Định lý tuyến tính của kỳ vọng

Cho \(X_1,X_2,\ldots,X_n\) là các biến ngẫu nhiên có kỳ vọng hữu hạn. Với các hằng số thực \(a_1,a_2,\ldots,a_n\), ta có

\[
\boxed{
E\left[\sum_{i=1}^{n}a_iX_i\right]
=\sum_{i=1}^{n}a_iE[X_i].
}
\]

Trường hợp hai biến ngẫu nhiên:

\[
\boxed{E[X+Y]=E[X]+E[Y].}
\]

Với một hằng số \(c\) và hệ số \(a\),

\[
\boxed{E[aX+c]=aE[X]+c.}
\]

Định lý nói rằng kỳ vọng của một tổ hợp tuyến tính bằng tổ hợp tuyến tính của các kỳ vọng. Các hệ số \(a_i\) và \(c\) là những số cố định, không phải biến ngẫu nhiên.

Điều kiện kỳ vọng hữu hạn bảo đảm các phép cộng và trừ không gặp biểu thức không xác định như \(+\infty-\infty\). Nếu các biến ngẫu nhiên không âm, tính tuyến tính vẫn đúng theo nghĩa mở rộng khi kỳ vọng có thể bằng \(+\infty\).

## 3. Chứng minh tính tuyến tính

### 3.1. Trường hợp biến ngẫu nhiên rời rạc

Giả sử \(X,Y\) là hai biến ngẫu nhiên rời rạc có kỳ vọng hữu hạn. Ta có

\[
E[X+Y]
=\sum_{x,y}(x+y)P(X=x,Y=y).
\]

Tách tổng thành hai phần:

\[
\begin{aligned}
E[X+Y]
&=\sum_{x,y}xP(X=x,Y=y)\\
&\quad+\sum_{x,y}yP(X=x,Y=y).
\end{aligned}
\]

Ở tổng thứ nhất, cộng xác suất chung theo mọi giá trị \(y\) cho ta xác suất biên \(P(X=x)\). Tương tự, tổng thứ hai cho xác suất biên của \(Y\). Vì vậy,

\[
\begin{aligned}
E[X+Y]
&=\sum_x xP(X=x)+\sum_y yP(Y=y)\\
&=E[X]+E[Y].
\end{aligned}
\]

Trong chứng minh này, ta không giả sử \(X\) và \(Y\) độc lập. Phân phối chung có thể chứa mọi dạng phụ thuộc miễn là các kỳ vọng tồn tại hữu hạn.

### 3.2. Trường hợp biến ngẫu nhiên có mật độ chung

Nếu \((X,Y)\) có mật độ chung \(f_{X,Y}(x,y)\), thì

\[
\begin{aligned}
E[X+Y]
&=\int_{-\infty}^{+\infty}
\int_{-\infty}^{+\infty}
(x+y)f_{X,Y}(x,y)\,dx\,dy\\
&=\int\int x f_{X,Y}(x,y)\,dx\,dy\\
&\quad+\int\int y f_{X,Y}(x,y)\,dx\,dy\\
&=E[X]+E[Y].
\end{aligned}
\]

Việc tách tích phân được bảo đảm bởi điều kiện khả tích của các biến ngẫu nhiên. Lập luận tương tự áp dụng cho tổng hữu hạn nhiều biến.

### 3.3. Trường hợp tổng hữu hạn

Từ tính chất hai biến, áp dụng lặp lại:

\[
\begin{aligned}
E[X_1+\cdots+X_n]
&=E[(X_1+\cdots+X_{n-1})+X_n]\\
&=E[X_1+\cdots+X_{n-1}]+E[X_n]\\
&=\cdots=\sum_{i=1}^{n}E[X_i].
\end{aligned}
\]

Nhân từng biến với hằng số \(a_i\) và dùng \(E[a_iX_i]=a_iE[X_i]\), ta thu được dạng tổng quát của định lý.

## 4. Tính tuyến tính không cần giả thiết độc lập

Đây là điểm quan trọng nhất khi sử dụng định lý: **các biến ngẫu nhiên không cần độc lập để kỳ vọng của tổng bằng tổng các kỳ vọng**.

Ví dụ, tung một đồng xu cân bằng một lần và đặt \(X=1\) nếu ra ngửa, \(X=0\) nếu ra sấp. Đặt \(Y=X\). Hai biến \(X,Y\) phụ thuộc hoàn toàn vì chúng luôn có cùng giá trị.

Ta có

\[
E[X]=E[Y]=\frac12.
\]

Dù phụ thuộc, vẫn có

\[
E[X+Y]=E[2X]=1
=E[X]+E[Y].
\]

Tính độc lập thường cần thiết khi tính xác suất đồng thời hoặc kỳ vọng của tích, nhưng không cần cho tính tuyến tính của tổng.

### 4.1. Ví dụ lấy mẫu không hoàn lại

Một hộp có \(N\) sản phẩm, trong đó \(K\) sản phẩm đạt yêu cầu. Chọn ngẫu nhiên \(n\) sản phẩm không hoàn lại. Gọi \(I_i\) là biến chỉ báo cho biết sản phẩm ở vị trí rút thứ \(i\) đạt yêu cầu:

\[
I_i=
\begin{cases}
1,&\text{nếu sản phẩm thứ }i\text{ đạt yêu cầu},\\
0,&\text{nếu sản phẩm thứ }i\text{ không đạt yêu cầu}.
\end{cases}
\]

Tổng số sản phẩm đạt yêu cầu trong mẫu là

\[
X=I_1+\cdots+I_n.
\]

Do tính đối xứng của thứ tự rút, mỗi vị trí có xác suất đạt yêu cầu bằng \(K/N\). Vì thế,

\[
E[I_i]=\frac KN.
\]

Các biến chỉ báo phụ thuộc nhau do lấy mẫu không hoàn lại, nhưng tính tuyến tính vẫn cho

\[
\boxed{E[X]=\sum_{i=1}^{n}E[I_i]=n\frac KN.}
\]

Ta tính được kỳ vọng mà không cần liệt kê mọi mẫu hoặc giả sử các lượt rút độc lập.

## 5. Biến chỉ báo: công cụ áp dụng tính tuyến tính

Một **biến chỉ báo** của biến cố \(A\), ký hiệu \(\mathbf 1_A\), được định nghĩa bởi

\[
\mathbf 1_A=
\begin{cases}
1,&\text{nếu }A\text{ xảy ra},\\
0,&\text{nếu }A\text{ không xảy ra}.
\end{cases}
\]

Kỳ vọng của biến chỉ báo bằng xác suất của biến cố:

\[
\boxed{E[\mathbf 1_A]=P(A).}
\]

Thật vậy,

\[
E[\mathbf 1_A]
=1\cdot P(A)+0\cdot P(A^c)
=P(A).
\]

Giả sử \(X\) đếm số biến cố \(A_1,\ldots,A_n\) xảy ra. Khi đó,

\[
X=\sum_{i=1}^{n}\mathbf 1_{A_i}.
\]

Theo tính tuyến tính,

\[
\boxed{E[X]=\sum_{i=1}^{n}P(A_i).}
\]

Công thức này vẫn đúng ngay cả khi các biến cố phụ thuộc nhau. Đây là kỹ thuật rất hữu ích trong xác suất tổ hợp: thay vì đếm trực tiếp mọi cấu hình, ta đếm đóng góp của từng sự kiện riêng lẻ rồi cộng kỳ vọng.

### 5.1. Ví dụ: số vị trí đúng trong một hoán vị ngẫu nhiên

Có \(n\) vật được gán ngẫu nhiên vào \(n\) vị trí, mỗi hoán vị có khả năng như nhau. Gọi \(X\) là số vật nằm đúng vị trí ban đầu.

Với mỗi vị trí \(i\), đặt \(I_i=1\) nếu vật ban đầu ở vị trí \(i\) vẫn nằm tại đó, và bằng 0 nếu không. Khi đó,

\[
X=I_1+\cdots+I_n.
\]

Một vật có xác suất \(1/n\) được đặt vào đúng vị trí của nó, nên

\[
E[I_i]=\frac1n.
\]

Do tính tuyến tính,

\[
E[X]=\sum_{i=1}^{n}\frac1n=1.
\]

Vì vậy, số vật đúng vị trí trung bình luôn bằng 1, bất kể \(n\) là bao nhiêu. Các biến chỉ báo không độc lập, nhưng điều đó không ảnh hưởng đến phép tính kỳ vọng.

## 6. Ứng dụng trong phân tích thuật toán

Tính tuyến tính của kỳ vọng thường giúp phân tích số thao tác, số va chạm hoặc số phần tử thỏa mãn một điều kiện trong thuật toán ngẫu nhiên.

### 6.1. Số bucket được sử dụng trong bảng băm

Giả sử có \(n\) khóa được băm độc lập và đều vào \(m\) bucket. Gọi \(X\) là số bucket có ít nhất một khóa.

Với mỗi bucket \(j\), đặt \(I_j=1\) nếu bucket đó được sử dụng và \(I_j=0\) nếu bucket rỗng. Ta có

\[
X=\sum_{j=1}^{m}I_j.
\]

Một bucket rỗng nếu cả \(n\) khóa đều không rơi vào nó. Xác suất đó là

\[
P(I_j=0)=\left(1-\frac1m\right)^n.
\]

Do đó,

\[
E[I_j]=P(I_j=1)
=1-\left(1-\frac1m\right)^n.
\]

Áp dụng tính tuyến tính:

\[
\boxed{
E[X]=m\left[1-\left(1-\frac1m\right)^n\right].
}
\]

Ta không cần chứng minh các biến chỉ báo \(I_1,\ldots,I_m\) độc lập. Thực tế, trạng thái có khóa của các bucket có phụ thuộc vì tổng số khóa cố định; công thức kỳ vọng vẫn đúng.

**Ví dụ.** Có 10 khóa được băm vào 5 bucket. Số bucket được sử dụng kỳ vọng là

\[
E[X]=5\left[1-\left(\frac45\right)^{10}\right]
\approx4{,}463.
\]

Giá trị này là số bucket trung bình qua nhiều lần băm ngẫu nhiên, không phải số bucket bắt buộc xuất hiện trong mỗi lần chạy.

### 6.2. Số cặp khóa va chạm

Giả sử \(n\) khóa được băm độc lập và đều vào \(m\) bucket. Gọi \(X\) là số cặp khóa cùng rơi vào một bucket.

Với mỗi cặp khóa \(\{i,j\}\), đặt \(I_{ij}=1\) nếu hai khóa có cùng bucket. Xác suất va chạm của một cặp là

\[
P(I_{ij}=1)=\frac1m.
\]

Có \(\binom n2\) cặp khóa, nên

\[
X=\sum_{1\le i<j\le n}I_{ij}.
\]

Từ tính tuyến tính:

\[
\boxed{E[X]=\binom n2\frac1m.}
\]

Các biến chỉ báo va chạm giữa các cặp có thể phụ thuộc. Ví dụ, sự kiện khóa 1 va chạm với khóa 2 và sự kiện khóa 1 va chạm với khóa 3 cùng liên quan đến vị trí của khóa 1. Ta vẫn cộng xác suất từng cặp mà không cần tính phân phối chung của tất cả biến chỉ báo.

## 7. Phân biệt kỳ vọng của tổng và kỳ vọng của tích

Tính tuyến tính cho tổng:

\[
E[X+Y]=E[X]+E[Y].
\]

Nhưng nói chung,

\[
\boxed{E[XY]\ne E[X]E[Y].}
\]

Đẳng thức \(E[XY]=E[X]E[Y]\) đúng nếu \(X,Y\) độc lập và các kỳ vọng cần thiết tồn tại. Nếu chúng phụ thuộc, tích có thể có kỳ vọng khác tích hai kỳ vọng.

**Ví dụ.** Cho \(X\) là biến Bernoulli với \(P(X=1)=P(X=0)=1/2\), và đặt \(Y=X\). Khi đó,

\[
E[XY]=E[X^2]=E[X]=\frac12,
\]

trong khi

\[
E[X]E[Y]=\frac12\cdot\frac12=\frac14.
\]

Hai kết quả khác nhau. Trong ví dụ này, \(X,Y\) phụ thuộc hoàn toàn.

Sự khác biệt này thường được mô tả bằng hiệp phương sai:

\[
\operatorname{Cov}(X,Y)=E[XY]-E[X]E[Y].
\]

Nếu \(X,Y\) độc lập và có phương sai hữu hạn, hiệp phương sai bằng 0. Tuy nhiên, tính tuyến tính của kỳ vọng tổng không đòi hỏi hiệp phương sai bằng 0.

## 8. Tổng hữu hạn và tổng vô hạn

Định lý tuyến tính được phát biểu trực tiếp cho tổng hữu hạn. Với một dãy biến ngẫu nhiên \(X_1,X_2,\ldots\), không thể tự động đổi kỳ vọng với tổng vô hạn chỉ từ công thức hữu hạn.

Một trường hợp an toàn là khi mọi \(X_i\ge0\). Khi đó, định lý hội tụ đơn điệu cho phép viết theo nghĩa mở rộng:

\[
E\left[\sum_{i=1}^{\infty}X_i\right]
=\sum_{i=1}^{\infty}E[X_i].
\]

Nếu các biến có thể nhận giá trị âm, cần thêm điều kiện hội tụ phù hợp. Một điều kiện đủ thường dùng là

\[
\sum_{i=1}^{\infty}E[|X_i|]<\infty.
\]

Khi đó tổng hội tụ tuyệt đối theo nghĩa tích phân và có thể đổi thứ tự kỳ vọng với tổng:

\[
E\left[\sum_{i=1}^{\infty}X_i\right]
=\sum_{i=1}^{\infty}E[X_i].
\]

Nếu không có điều kiện bảo đảm, việc hoán đổi tổng và kỳ vọng có thể không hợp lệ. Vì vậy, khi xử lý số bước của một thuật toán có thể chạy vô hạn hoặc tổng chi phí qua vô hạn giai đoạn, cần kiểm tra điều kiện hội tụ thay vì áp dụng máy móc công thức hữu hạn.

## 9. Quy trình giải bài toán bằng tính tuyến tính

Khi cần tính kỳ vọng của một đại lượng được tạo từ nhiều thành phần, có thể làm theo các bước:

1. Xác định đại lượng tổng \(X\) cần tính.
2. Phân rã \(X\) thành tổng các biến đơn giản: \(X=\sum_iX_i\).
3. Nếu \(X\) đếm số sự kiện, chọn biến chỉ báo \(I_i\) cho từng sự kiện.
4. Tính riêng \(E[X_i]\) hoặc \(P(A_i)\).
5. Cộng các kỳ vọng theo định lý tuyến tính.
6. Kiểm tra điều kiện khả tích; với tổng vô hạn, phải nêu điều kiện cho phép đổi tổng và kỳ vọng.
7. Không tự giả sử độc lập. Chỉ cần xét độc lập nếu bài toán yêu cầu tính tích, phương sai hoặc xác suất đồng thời.

Cách phân rã tốt thường quyết định độ đơn giản của lời giải. Một bài toán có thể có số lượng cấu hình khổng lồ nhưng chỉ cần một vài xác suất biên để tính kỳ vọng.

## 10. Những nhầm lẫn thường gặp

- **Cho rằng phải độc lập mới cộng được kỳ vọng:** tính tuyến tính đúng cho các biến phụ thuộc nếu kỳ vọng tồn tại.
- **Nhầm tổng kỳ vọng với kỳ vọng tích:** \(E[X+Y]\) luôn bằng tổng kỳ vọng trong điều kiện thích hợp, còn \(E[XY]\) nói chung không bằng \(E[X]E[Y]\).
- **Quên biến chỉ báo:** với đại lượng đếm, biểu diễn bằng tổng các biến chỉ báo thường làm phép tính ngắn hơn.
- **Coi kỳ vọng là giá trị chắc chắn:** kỳ vọng có thể không phải giá trị mà biến ngẫu nhiên nhận được trong một lần thử.
- **Bỏ qua điều kiện hữu hạn:** định lý tổng hữu hạn không tự động cho phép đổi kỳ vọng với tổng vô hạn.
- **Tính phân phối chung không cần thiết:** khi chỉ cần kỳ vọng của tổng, thường chỉ cần các kỳ vọng biên của từng thành phần.

## 11. Bài tập tự kiểm tra

**Bài 1.** Cho \(E[X]=3\), \(E[Y]=-2\). Tính \(E[4X-3Y+5]\). Có cần giả sử \(X,Y\) độc lập không?

**Bài 2.** Có 8 công việc. Công việc thứ \(i\) cần thời gian ngẫu nhiên \(T_i\) với \(E[T_i]=i\) phút. Tính kỳ vọng tổng thời gian xử lý tuần tự. Các thời gian có cần độc lập không?

**Bài 3.** Một hoán vị ngẫu nhiên của \(n\) phần tử có \(X\) vị trí đúng. Dùng biến chỉ báo để chứng minh \(E[X]=1\).

**Bài 4.** Có \(n\) khóa được băm độc lập và đều vào \(m\) bucket. Dùng biến chỉ báo để tính kỳ vọng số cặp khóa va chạm.

**Bài 5.** Cho \(X,Y\) là hai biến ngẫu nhiên với \(Y=X\), trong đó \(X\) nhận 0 và 1 với xác suất bằng nhau. Tính \(E[X+Y]\), \(E[XY]\) và \(E[X]E[Y]\). Giải thích vì sao hai phép tính không có cùng quy tắc.

**Đáp án kiểm tra:**

- Bài 1:

\[
E[4X-3Y+5]
=4E[X]-3E[Y]+5
=12+6+5=23.
\]

Không cần giả sử độc lập.

- Bài 2:

\[
E\left[\sum_{i=1}^{8}T_i\right]
=\sum_{i=1}^{8}i
=\frac{8\cdot9}{2}=36\text{ phút}.
\]

Không cần giả sử các thời gian độc lập, miễn là từng kỳ vọng hữu hạn.

- Bài 3: Đặt \(I_i=1\) nếu phần tử ở vị trí \(i\) đúng vị trí ban đầu. Khi đó \(P(I_i=1)=1/n\), \(X=\sum I_i\), nên \(E[X]=n(1/n)=1\).

- Bài 4: Có \(\binom n2\) cặp khóa. Mỗi cặp cùng bucket với xác suất \(1/m\). Do đó kỳ vọng số cặp va chạm là \(\binom n2/m\).

- Bài 5:

\[
E[X+Y]=E[2X]=1,
\]

\[
E[XY]=E[X^2]=\frac12,\qquad
E[X]E[Y]=\frac14.
\]

Tính tuyến tính áp dụng cho tổng; tích kỳ vọng không tách thành tích hai kỳ vọng khi hai biến phụ thuộc.

Tính tuyến tính của kỳ vọng là công cụ nền tảng để phân tích các đại lượng ngẫu nhiên được tạo từ nhiều thành phần. Bằng cách biểu diễn một tổng đếm thành tổng các biến chỉ báo, ta thường tính được kỳ vọng chỉ từ xác suất của từng sự kiện, kể cả khi các sự kiện phụ thuộc nhau.
