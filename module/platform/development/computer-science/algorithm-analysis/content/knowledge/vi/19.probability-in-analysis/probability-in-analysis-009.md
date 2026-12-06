# Phân bố hình học và thời gian chờ đến thành công

Phân bố hình học (geometric distribution) mô tả số lần thử độc lập cần thực hiện cho đến khi gặp thành công đầu tiên, khi xác suất thành công ở mỗi lần thử luôn bằng \(p\). Đây là mô hình xác suất cơ bản để phân tích các thuật toán ngẫu nhiên có thể lặp lại một bước cho đến khi tìm được kết quả hợp lệ.

Nếu mỗi lần thử thành công với xác suất \(p\), xác suất phải chờ hơn \(k\) lần thử là:

\[
P(X>k)=(1-p)^k.
\]

Số lần thử kỳ vọng là:

\[
E[X]=\frac{1}{p},
\]

và phương sai là:

\[
\operatorname{Var}(X)=\frac{1-p}{p^2}.
\]

Các công thức này cho biết chi phí trung bình của việc lặp lại một bước ngẫu nhiên. Tuy nhiên, kỳ vọng không mô tả toàn bộ độ biến động: ta còn cần xác suất đuôi để trả lời câu hỏi thuật toán có thể phải chạy lâu đến mức nào với xác suất nhỏ.

Bài học thuộc chương **Xác suất trong phân tích** của module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. Module nghiên cứu tính đúng đắn, thời gian và bộ nhớ bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời xem xét cận dưới, độ khó tính toán, thuật toán song song, chi phí I/O và đo thực nghiệm. Trọng tâm ở đây là mô hình hóa thời gian chờ đến thành công, tính kỳ vọng và phương sai, khai thác tính không nhớ, rồi chuyển các kết quả xác suất thành cận thời gian kỳ vọng hoặc cận với xác suất cao cho thuật toán.

## 1. Mô hình thử lặp Bernoulli

Một phép thử Bernoulli có hai kết quả:

- Thành công, xảy ra với xác suất \(p\).
- Thất bại, xảy ra với xác suất \(q=1-p\).

Trong mô hình hình học, ta thực hiện các phép thử liên tiếp với những giả định:

1. Các phép thử độc lập với nhau.
2. Xác suất thành công ở mỗi phép thử không đổi và bằng \(p\).
3. Dừng ngay sau lần thành công đầu tiên.
4. \(0<p\le1\), để thành công có thể xảy ra.

Gọi \(X\) là số lần thử cho đến thành công đầu tiên. Khi đó \(X\) nhận các giá trị:

\[
X\in\{1,2,3,\ldots\}.
\]

Đây là quy ước phổ biến trong phân tích thuật toán: nếu thành công ngay lần đầu, số lần thử là 1.

### 1.1. Ví dụ trực quan

Giả sử một thuật toán sinh một ứng viên ngẫu nhiên, sau đó kiểm tra ứng viên. Mỗi lần sinh và kiểm tra:

- Có xác suất \(p=1/4\) tạo được ứng viên hợp lệ.
- Có xác suất \(3/4\) phải bỏ ứng viên và thử lại.
- Các lần sinh độc lập.

Một số chuỗi kết quả có thể là:

~~~text
S                 -> X = 1
F, S              -> X = 2
F, F, S           -> X = 3
F, F, F, S        -> X = 4
~~~

Trong đó S là thành công và F là thất bại. Thuật toán không biết trước lần thành công sẽ xuất hiện ở đâu; phân bố hình học mô tả chính xác số lần thử cần chờ.

### 1.2. Hai quy ước đếm cần phân biệt

Một số tài liệu định nghĩa biến ngẫu nhiên là số lần thất bại trước thành công đầu tiên. Gọi biến đó là \(Y\). Khi ấy:

\[
Y\in\{0,1,2,\ldots\},
\qquad
X=Y+1.
\]

Hai biến chỉ khác nhau một đơn vị:

| Đại lượng | \(X\): số lần thử đến thành công | \(Y\): số lần thất bại trước thành công |
|---|---:|---:|
| Giá trị nhỏ nhất | 1 | 0 |
| Hàm khối xác suất | \(p(1-p)^{k-1}\), \(k\ge1\) | \(p(1-p)^k\), \(k\ge0\) |
| Kỳ vọng | \(1/p\) | \((1-p)/p\) |
| Phương sai | \((1-p)/p^2\) | \((1-p)/p^2\) |

Khi giải bài toán, hãy xác định biến đang đếm số lần thử hay số lần thất bại. Nhầm hai quy ước sẽ làm kỳ vọng lệch đúng một đơn vị.

## 2. Hàm khối xác suất

Để \(X=k\), cần có:

- \(k-1\) lần thử đầu tiên đều thất bại.
- Lần thử thứ \(k\) thành công.

Do các lần thử độc lập:

\[
\begin{aligned}
P(X=k)
&=q^{k-1}p\\
&=(1-p)^{k-1}p,
\qquad k=1,2,\ldots
\end{aligned}
\]

Vì vậy:

\[
\boxed{
P(X=k)=p(1-p)^{k-1},\quad k\ge1.
}
\]

### 2.1. Kiểm tra tổng xác suất

Tổng các xác suất phải bằng 1:

\[
\begin{aligned}
\sum_{k=1}^{\infty}P(X=k)
&=\sum_{k=1}^{\infty}pq^{k-1}\\
&=p\sum_{j=0}^{\infty}q^j\\
&=p\cdot\frac{1}{1-q}\\
&=p\cdot\frac{1}{p}\\
&=1.
\end{aligned}
\]

Ở đây dùng tổng cấp số nhân vô hạn, với \(0\le q<1\).

### 2.2. Xác suất thành công đúng ở lần thử thứ k

Ví dụ với \(p=0.2\), xác suất thành công đúng ở lần thử thứ 3 là:

\[
P(X=3)=0.2(0.8)^2=0.128.
\]

Điều này không phải xác suất đã thành công sau 3 lần. Nó là xác suất hai lần đầu thất bại và lần thứ ba thành công.

## 3. Hàm phân phối tích lũy và xác suất phải chờ lâu

Hàm phân phối tích lũy (CDF) cho biết xác suất thành công xuất hiện không muộn hơn lần thử \(k\):

\[
F_X(k)=P(X\le k).
\]

Với \(k\) là số nguyên không âm:

\[
\begin{aligned}
P(X\le k)
&=1-P(X>k)\\
&=1-q^k.
\end{aligned}
\]

Do đó:

\[
\boxed{
P(X\le k)=1-(1-p)^k,\quad k\ge0.
}
\]

Xác suất chưa thành công sau \(k\) lần thử là:

\[
\boxed{
P(X>k)=q^k=(1-p)^k.
}
\]

Đây là công thức đuôi quan trọng nhất khi phân tích thời gian chờ.

### 3.1. Ví dụ xác suất hoàn thành trong một ngân sách thử

Giả sử mỗi lần thử có xác suất thành công \(p=0.2\). Sau 10 lần thử:

\[
P(X>10)=0.8^{10}\approx0.1074.
\]

Vì vậy:

\[
P(X\le10)=1-0.8^{10}\approx0.8926.
\]

Ta có khoảng 89,26% khả năng thuật toán đã thành công sau không quá 10 lần thử, theo mô hình giả định.

Không nên diễn giải kết quả này thành khẳng định thuật toán chắc chắn kết thúc trong 10 lần. Vẫn còn xác suất khoảng 10,74% phải tiếp tục.

### 3.2. Xác suất chờ thêm ít nhất r lần

Nếu đã thử \(k\) lần mà chưa thành công, xác suất cần thêm hơn \(r\) lần thử sẽ được phân tích bằng tính không nhớ ở phần sau. Trong mô hình độc lập, kết quả bằng \(q^r\), không phụ thuộc số lần đã thất bại.

## 4. Kỳ vọng số lần thử

Kỳ vọng \(E[X]\) là số lần thử trung bình khi lặp lại thí nghiệm rất nhiều lần theo cùng mô hình. Với phân bố hình học:

\[
\boxed{E[X]=\frac{1}{p}.}
\]

Có hai cách suy ra công thức này.

### 4.1. Cách 1: Dùng tổng đuôi

Với biến ngẫu nhiên nguyên không âm, kỳ vọng có thể viết thành tổng xác suất đuôi:

\[
E[X]=\sum_{k=0}^{\infty}P(X>k).
\]

Vì \(P(X>k)=q^k\):

\[
\begin{aligned}
E[X]
&=\sum_{k=0}^{\infty}q^k\\
&=\frac{1}{1-q}\\
&=\frac{1}{p}.
\end{aligned}
\]

Cách này rất hữu ích trong phân tích thuật toán vì đôi khi ta có thể chặn trực tiếp xác suất thuật toán chưa kết thúc mà không cần biết đầy đủ hàm khối xác suất.

### 4.2. Cách 2: Dùng phương trình đệ quy

Gọi \(E\) là số lần thử kỳ vọng từ lúc bắt đầu.

Lần thử đầu tiên luôn được thực hiện, nên đóng góp 1. Sau đó:

- Với xác suất \(p\), thành công và dừng.
- Với xác suất \(q\), thất bại và bài toán quay về trạng thái ban đầu, với kỳ vọng còn lại vẫn là \(E\).

Do đó:

\[
E=1+qE.
\]

Suy ra:

\[
pE=1
\quad\Longrightarrow\quad
\boxed{E=\frac{1}{p}.}
\]

Phương trình này là một ví dụ của phân tích kỳ vọng theo bước đầu tiên (first-step analysis).

### 4.3. Diễn giải theo quy mô p

| Xác suất thành công mỗi lần \(p\) | Số lần thử kỳ vọng \(1/p\) |
|---:|---:|
| 1 | 1 |
| \(1/2\) | 2 |
| \(1/4\) | 4 |
| \(1/10\) | 10 |
| \(1/100\) | 100 |
| \(1/n\) | \(n\) |
| \(1/n^2\) | \(n^2\) |

Nếu xác suất thành công phụ thuộc kích thước đầu vào \(n\), kỳ vọng cũng phụ thuộc \(n\). Ví dụ \(p(n)=1/n\) dẫn đến \(E[X]=n\); \(p(n)=1/n^2\) dẫn đến \(E[X]=n^2\).

## 5. Phương sai và độ lệch chuẩn

Kỳ vọng chỉ cho biết trung bình. Để mô tả độ phân tán quanh trung bình, ta dùng phương sai:

\[
\operatorname{Var}(X)=E[X^2]-(E[X])^2.
\]

Với phân bố hình học theo quy ước đếm lần thử:

\[
\boxed{
\operatorname{Var}(X)=\frac{1-p}{p^2}.
}
\]

Độ lệch chuẩn là:

\[
\boxed{
\sigma_X=\frac{\sqrt{1-p}}{p}.
}
\]

### 5.1. Suy ra phương sai bằng hàm sinh

Với \(P(X=k)=pq^{k-1}\), hàm sinh xác suất là:

\[
G_X(z)=E[z^X]
=\sum_{k=1}^{\infty}pq^{k-1}z^k
=\frac{pz}{1-qz}.
\]

Lấy đạo hàm:

\[
G'_X(z)=\frac{p}{(1-qz)^2}.
\]

Tại \(z=1\):

\[
E[X]=G'_X(1)=\frac{p}{(1-q)^2}=\frac{1}{p}.
\]

Đạo hàm bậc hai:

\[
G''_X(z)=\frac{2pq}{(1-qz)^3}.
\]

Suy ra:

\[
E[X(X-1)]=G''_X(1)=\frac{2q}{p^2}.
\]

Vì \(X^2=X(X-1)+X\):

\[
E[X^2]=\frac{2q}{p^2}+\frac{1}{p}
=\frac{2-p}{p^2}.
\]

Do đó:

\[
\begin{aligned}
\operatorname{Var}(X)
&=\frac{2-p}{p^2}-\frac{1}{p^2}\\
&=\frac{1-p}{p^2}.
\end{aligned}
\]

### 5.2. Ví dụ

Với \(p=1/4\):

\[
E[X]=4,
\]

\[
\operatorname{Var}(X)
=\frac{3/4}{(1/4)^2}=12,
\]

và:

\[
\sigma_X=\sqrt{12}\approx3.464.
\]

Độ lệch chuẩn khá lớn so với kỳ vọng. Vì vậy, biết trung bình là 4 không có nghĩa phần lớn lần chạy đều kết thúc gần đúng ở lần thứ 4. Cần xem thêm phân bố và xác suất đuôi.

## 6. Tính không nhớ (memoryless property)

Phân bố hình học có tính chất không nhớ: nếu các lần thử độc lập và xác suất thành công không đổi, việc đã thất bại nhiều lần không làm thay đổi phân bố của số lần chờ còn lại. Phần chứng minh có điều kiện dưới đây xét \(0<p<1\), để biến cố đã thất bại \(m\) lần có xác suất dương. Nếu \(p=1\), thành công xảy ra ngay lần đầu và không có thời gian chờ còn lại sau một lần thất bại.

Với \(m,n\ge0\):

\[
P(X>m+n\mid X>m)=P(X>n).
\]

Chứng minh:

\[
\begin{aligned}
P(X>m+n\mid X>m)
&=\frac{P(X>m+n)}{P(X>m)}\\
&=\frac{q^{m+n}}{q^m}\\
&=q^n\\
&=P(X>n).
\end{aligned}
\]

Điều này có nghĩa: sau khi đã thất bại \(m\) lần, xác suất phải chờ thêm hơn \(n\) lần giống hệt xác suất ban đầu phải chờ hơn \(n\) lần.

### 6.1. Ví dụ với thuật toán thử lại

Một thuật toán có xác suất thành công 10% ở mỗi lần thử độc lập.

Giả sử đã thất bại 20 lần. Xác suất cần thêm hơn 5 lần thử vẫn là:

\[
0.9^5\approx0.59049.
\]

Con số này giống xác suất ban đầu phải chờ hơn 5 lần. Hai mươi lần thất bại trước đó không làm lần thử kế tiếp kém thuận lợi hơn trong mô hình độc lập.

### 6.2. Tính không nhớ không có nghĩa mọi lần chạy đều như nhau

Tính không nhớ là một đẳng thức xác suất có điều kiện. Nó không nói rằng thời gian đã tiêu tốn được hoàn lại, cũng không bảo đảm lần tiếp theo thành công.

Nó chỉ nói rằng phân bố của **thời gian chờ còn lại** giống phân bố của thời gian chờ từ đầu, khi các giả định của mô hình vẫn được giữ nguyên.

## 7. Cận đuôi và thời gian với xác suất cao

Trong phân tích thuật toán, kỳ vọng thường chưa đủ. Một ứng dụng có thể cần biết xác suất thời gian chạy vượt ngân sách \(k\).

Với phân bố hình học:

\[
P(X>k)=(1-p)^k.
\]

Ta có bất đẳng thức:

\[
1-p\le e^{-p}
\quad\text{với }0\le p\le1.
\]

Vì vậy:

\[
\boxed{
P(X>k)\le e^{-pk}.
}
\]

Đây là cận đuôi mũ. Xác suất chờ lâu giảm theo hàm mũ khi số lần thử tăng.

### 7.1. Chọn số lần thử để xác suất thất bại không vượt delta

Muốn xác suất chưa thành công sau \(k\) lần không vượt \(\delta\), yêu cầu:

\[
(1-p)^k\le\delta.
\]

Với \(0<p<1\) và \(0<\delta<1\), lấy logarit:

\[
k\ln(1-p)\le\ln\delta.
\]

Vì \(\ln(1-p)<0\), khi chia hai vế phải đảo chiều:

\[
k\ge\frac{\ln\delta}{\ln(1-p)}.
\]

Số lần thử nguyên nhỏ nhất thỏa điều kiện là:

\[
\boxed{
k_\delta=
\left\lceil
\frac{\ln\delta}{\ln(1-p)}
\right\rceil.
}
\]

Dùng cận mũ đơn giản hơn, có thể chọn:

\[
\boxed{
k\ge\frac{1}{p}\ln\frac{1}{\delta}.
}
\]

Khi đó \(P(X>k)\le\delta\).

### 7.2. Ký pháp thời gian với xác suất cao

Nếu một lần thử có chi phí tối đa \(t(n)\), thì sau \(k\) lần thử tổng chi phí không vượt \(k\,t(n)\). Chọn:

\[
k=O\left(\frac{1}{p}\log\frac{1}{\delta}\right)
\]

để có:

\[
P\left(
T>
O\left(
\frac{t(n)}{p}\log\frac{1}{\delta}
\right)
\right)\le\delta.
\]

Đây là dạng cận thời gian với xác suất cao (high probability). Nó mạnh hơn việc chỉ nêu kỳ vọng vì cho biết mức thời gian mà thuật toán vượt quá chỉ với xác suất rất nhỏ.

### 7.3. Ví dụ

Giả sử \(p=0.1\), muốn xác suất chưa thành công nhỏ hơn hoặc bằng \(0.01\).

Dùng cận mũ:

\[
k\ge\frac{1}{0.1}\ln(100)
\approx46.052.
\]

Chọn \(k=47\) lần thử là đủ theo cận này. Cận chính xác từ logarit của \(1-p\) có thể cho số lần nhỏ hơn, nhưng cận mũ dễ sử dụng và thường đủ tốt.

## 8. Ứng dụng trong thuật toán ngẫu nhiên

Phân bố hình học xuất hiện khi thuật toán lặp lại các lần thử độc lập, mỗi lần có một xác suất thành công được kiểm soát.

### 8.1. Thuật toán Las Vegas có bước thử lại

Thuật toán Las Vegas luôn trả lời đúng, nhưng thời gian chạy là biến ngẫu nhiên. Một mô hình thường gặp:

1. Sinh một lựa chọn ngẫu nhiên.
2. Kiểm tra lựa chọn.
3. Nếu lựa chọn hợp lệ, tiếp tục hoặc trả kết quả.
4. Nếu không hợp lệ, bỏ lựa chọn và thử lại.

Nếu mỗi lần thử thành công độc lập với xác suất \(p\), số lần thử đến thành công có phân bố hình học. Do đó:

\[
E[\text{số lần thử}]=\frac{1}{p}.
\]

Nếu mỗi lần thử có chi phí tối đa \(t(n)\), thời gian kỳ vọng bị chặn bởi:

\[
E[T(n)]\le\frac{t(n)}{p}.
\]

Đây là cách chuyển xác suất thành phân tích thời gian kỳ vọng.

### 8.2. Tìm một ứng viên thỏa điều kiện

Giả sử một thuật toán lấy mẫu ngẫu nhiên một cấu hình từ một tập ứng viên. Mỗi mẫu độc lập có xác suất ít nhất \(p\) thỏa điều kiện.

Nếu lấy mẫu có hoàn lại và mỗi lần dùng cùng phân phối, thời gian chờ đến mẫu hợp lệ có mô hình hình học khi xác suất đúng bằng \(p\). Nếu xác suất chỉ được bảo đảm không nhỏ hơn \(p\), ta có thể dùng cận đuôi và cận kỳ vọng theo xác suất thành công tối thiểu.

Cần chú ý điều kiện lấy mẫu:

- Lấy mẫu có hoàn lại thường cho các lần thử độc lập nếu mỗi lần dùng bộ sinh ngẫu nhiên độc lập.
- Lấy mẫu không hoàn lại làm tập ứng viên thay đổi; xác suất thành công có thể thay đổi sau mỗi lần.
- Nếu một lần thất bại làm thay đổi trạng thái thuật toán, xác suất lần tiếp theo có thể không còn bằng \(p\).

Không được gọi mọi quy trình thử lại là phân bố hình học nếu xác suất thành công không giữ nguyên hoặc các lần thử không độc lập.

### 8.3. Randomized restart

Một thuật toán tìm kiếm có thể chạy từ một trạng thái khởi đầu ngẫu nhiên. Nếu một lần chạy có xác suất \(p\) tìm được lời giải trong ngân sách thời gian \(t(n)\), ta có thể khởi động lại sau khi hết ngân sách.

Nếu các lần chạy độc lập và mỗi lần thành công với xác suất \(p\), số lần khởi động đến thành công là hình học:

\[
E[N]=\frac{1}{p}.
\]

Thời gian kỳ vọng tối đa theo mô hình mỗi lần chạy tốn \(t(n)\) là:

\[
E[T]\le\frac{t(n)}{p}.
\]

Restart có thể giúp chuyển một thuật toán có thời gian chạy biến động lớn thành quy trình có cận thời gian mỗi lần thử rõ ràng. Tuy nhiên, lựa chọn ngân sách restart cần cân nhắc xác suất thành công trong một lần chạy và chi phí khởi tạo lại.

## 9. Khi xác suất thành công chỉ được chặn dưới

Trong nhiều thuật toán, xác suất thành công có thể phụ thuộc trạng thái. Ta không nhất thiết cần xác suất cố định, miễn là mỗi lần thử có xác suất thành công có điều kiện ít nhất \(p\), bất kể lịch sử thất bại trước đó.

Cụ thể, gọi \(F_i\) là biến cố thất bại ở lần thử thứ \(i\). Giả sử:

\[
P(F_i\mid F_1,\ldots,F_{i-1})\le1-p.
\]

Khi đó:

\[
\begin{aligned}
P(F_1\cap\cdots\cap F_k)
&=\prod_{i=1}^{k}
P(F_i\mid F_1,\ldots,F_{i-1})\\
&\le(1-p)^k.
\end{aligned}
\]

Vì vậy:

\[
P(\text{chưa thành công sau }k\text{ lần})
\le(1-p)^k
\le e^{-pk}.
\]

Đây là mở rộng hữu ích: các lần thử không cần độc lập hoàn toàn, nhưng xác suất thất bại có điều kiện ở mỗi bước phải được chặn trên bởi \(1-p\).

### 9.1. Cận kỳ vọng từ xác suất thành công tối thiểu

Gọi \(N\) là số lần thử đến thành công. Dùng tổng đuôi:

\[
E[N]=\sum_{k=0}^{\infty}P(N>k).
\]

Theo cận vừa chứng minh:

\[
\begin{aligned}
E[N]
&\le\sum_{k=0}^{\infty}(1-p)^k\\
&=\frac{1}{p}.
\end{aligned}
\]

Do đó:

\[
\boxed{E[N]\le\frac{1}{p}.}
\]

Kết quả này vẫn đúng khi xác suất thành công mỗi lần thay đổi, miễn là xác suất thành công có điều kiện luôn ít nhất \(p\).

### 9.2. Khi xác suất thành công không có cận dưới dương

Nếu xác suất thành công có điều kiện có thể tiến dần về 0, ta không thể kết luận có một cận kỳ vọng hữu hạn dạng \(1/p\) với \(p\) cố định.

Ví dụ, nếu xác suất thành công ở lần \(i\) là \(p_i\) và các lần độc lập:

\[
P(N>k)=\prod_{i=1}^{k}(1-p_i).
\]

Kỳ vọng là:

\[
E[N]=\sum_{k=0}^{\infty}
\prod_{i=1}^{k}(1-p_i),
\]

nếu tổng hội tụ. Cần phân tích dãy \(p_i\) cụ thể; không thể thay nó bằng một xác suất cố định nếu không có cơ sở.

## 10. Thời gian mỗi lần thử có thể thay đổi

Trong thuật toán thực tế, một lần thử không phải lúc nào cũng có cùng chi phí. Có thể cần tách số lần thử \(N\) và chi phí \(C_i\) của lần thử thứ \(i\):

\[
T=\sum_{i=1}^{N}C_i.
\]

Nếu mọi lần thử có chi phí tối đa \(t(n)\), ta có ngay:

\[
T\le N\,t(n).
\]

Lấy kỳ vọng:

\[
E[T]\le t(n)E[N]\le\frac{t(n)}{p}.
\]

Nếu chi phí mỗi lần thử là biến ngẫu nhiên có kỳ vọng \(c\), và các chi phí thử độc lập với quy tắc dừng theo các giả định thích hợp, có thể dùng định lý Wald để suy ra:

\[
E[T]=cE[N]=\frac{c}{p}.
\]

Tuy nhiên, không được tự động nhân \(E[C]\) với \(E[N]\) nếu chi phí một lần thử phụ thuộc vào việc lần đó thành công hay thất bại, hoặc phụ thuộc vào lịch sử làm thay đổi thời điểm dừng. Khi có tương quan, cần tính trực tiếp:

\[
E[T]
=
\sum_{i\ge1}
E[C_i\mathbf{1}_{\{N\ge i\}}],
\]

trong đó \(\mathbf{1}_{\{N\ge i\}}\) bằng 1 khi lần thử thứ \(i\) được thực hiện.

### 10.1. Ví dụ chi phí khác nhau giữa thành công và thất bại

Giả sử mỗi lần thử có chi phí:

- \(c_s\) nếu thành công.
- \(c_f\) nếu thất bại.

Với các lần thử độc lập, xác suất thành công \(p\), số lần thất bại kỳ vọng trước thành công là \(q/p\). Vì vậy:

\[
E[T]
=
c_f\frac{q}{p}+c_s.
\]

Công thức này phân biệt chi phí của lần thành công cuối với chi phí của các lần thất bại trước đó. Nếu \(c_s=c_f=c\), nó trở thành \(c/p\).

## 11. Phân biệt phân bố hình học với các mô hình chờ khác

Không phải mọi thời gian chờ đều có phân bố hình học.

### 11.1. Phân bố nhị thức (binomial)

Phân bố nhị thức đếm **số lần thành công** trong một số lần thử cố định \(n\). Phân bố hình học đếm **số lần thử đến thành công đầu tiên**.

| Mô hình | Số lần thử | Đại lượng được đếm |
|---|---|---|
| Nhị thức | Cố định \(n\) | Số lần thành công |
| Hình học | Tiếp tục đến thành công đầu tiên | Số lần thử cần chờ |

### 11.2. Phân bố Pascal/nhị thức âm

Nếu cần chờ đến khi có \(r\) lần thành công, số lần thử có phân bố Pascal (negative binomial), không còn là hình học đơn giản khi \(r>1\).

Với các phép thử Bernoulli độc lập có xác suất thành công \(p\), số lần thử \(N_r\) đến thành công thứ \(r\) có:

\[
E[N_r]=\frac{r}{p},
\qquad
\operatorname{Var}(N_r)=\frac{r(1-p)}{p^2}.
\]

Phân bố hình học là trường hợp đặc biệt \(r=1\).

### 11.3. Bài toán thu thập coupon

Trong bài toán coupon collector, mỗi lần lấy mẫu có thể tạo ra một loại mới hoặc loại đã thấy. Xác suất nhận được một loại mới thay đổi theo số loại đã thu thập.

Vì xác suất thành công không cố định, tổng thời gian chờ thường là tổng của các biến hình học có tham số khác nhau, chứ không phải một biến hình học duy nhất.

Với \(n\) loại đồng xác suất, kỳ vọng số mẫu để thu đủ tất cả là:

\[
E[T]=nH_n,
\]

trong đó \(H_n=1+\frac12+\cdots+\frac1n\) là số điều hòa.

### 11.4. Lấy mẫu không hoàn lại

Nếu chọn ứng viên từ một tập hữu hạn mà không hoàn lại, xác suất thành công thay đổi sau mỗi lần thất bại. Thời gian chờ có thể theo mô hình siêu bội hoặc một mô hình hữu hạn khác.

Chỉ khi xác suất thành công được giữ cố định và các phép thử độc lập, ta mới dùng trực tiếp phân bố hình học.

## 12. Ví dụ phân tích một thuật toán thử lại

Xét một thuật toán sinh một cấu trúc ngẫu nhiên và kiểm tra xem cấu trúc có thỏa điều kiện hay không.

Giả sử:

- Mỗi lần sinh và kiểm tra có chi phí tối đa \(O(n^2)\).
- Mỗi cấu trúc độc lập có xác suất ít nhất \(p(n)=1/n\) thỏa điều kiện.
- Khi cấu trúc không hợp lệ, thuật toán loại bỏ và sinh lại.
- Khi hợp lệ, thuật toán dừng và trả cấu trúc.

### 12.1. Thời gian kỳ vọng

Số lần thử kỳ vọng không vượt:

\[
E[N]\le\frac{1}{p(n)}=n.
\]

Mỗi lần thử tốn \(O(n^2)\), nên:

\[
E[T(n)]\le O(n^2)\cdot n
=O(n^3).
\]

Đây là cận thời gian kỳ vọng của thuật toán.

### 12.2. Cận với xác suất cao

Muốn xác suất chưa tìm được cấu trúc hợp lệ sau \(k\) lần không vượt \(n^{-c}\), chọn:

\[
k\ge\frac{1}{p(n)}\ln(n^c)
=cn\ln n.
\]

Khi đó:

\[
P(N>cn\ln n)\le n^{-c}.
\]

Vì mỗi lần thử tốn \(O(n^2)\), với xác suất ít nhất \(1-n^{-c}\), thời gian không vượt:

\[
O(n^3\log n).
\]

Kết quả này khác cận kỳ vọng \(O(n^3)\): cận với xác suất cao có thêm hệ số \(\log n\) để làm xác suất vượt ngưỡng nhỏ theo \(n\).

## 13. Mô phỏng và kiểm tra thực nghiệm

Có thể kiểm tra mô hình hình học bằng mô phỏng:

1. Chọn xác suất thành công \(p\).
2. Lặp lại nhiều thí nghiệm độc lập.
3. Trong mỗi thí nghiệm, sinh kết quả Bernoulli cho đến khi thành công.
4. Ghi số lần thử \(X\).
5. So sánh trung bình và tần suất quan sát với công thức lý thuyết.

Mã giả:

~~~text
SIMULATE_GEOMETRIC(p, repetitions):
    samples = empty list

    repeat repetitions times:
        trials = 0

        while true:
            trials = trials + 1

            if random_bernoulli(p) == SUCCESS:
                break

        append trials to samples

    return samples
~~~

Các đại lượng có thể so sánh:

- Trung bình mẫu với \(1/p\).
- Phương sai mẫu với \((1-p)/p^2\).
- Tần suất \(X>k\) với \((1-p)^k\).
- Tần suất thành công trong không quá \(k\) lần với \(1-(1-p)^k\).

Mô phỏng hữu ích để phát hiện lỗi cài đặt hoặc kiểm tra trực giác. Nó không thay thế chứng minh: số lần mô phỏng hữu hạn có thể tạo sai lệch ngẫu nhiên và không chứng minh một cận đúng với mọi đầu vào.

## 14. Các giả định cần kiểm tra trước khi dùng phân bố hình học

Trước khi áp dụng công thức, hãy xác nhận:

1. **Định nghĩa thành công:** thành công là sự kiện nào? Có tiêu chí kiểm tra rõ ràng không?
2. **Xác suất thành công:** \(p\) có cố định hay ít nhất có một cận dưới dương?
3. **Độc lập:** kết quả lần thử sau có phụ thuộc kết quả trước không?
4. **Quy tắc dừng:** thuật toán dừng ở thành công đầu tiên hay cần nhiều thành công?
5. **Chi phí mỗi lần:** mỗi lần thử có chi phí cố định, bị chặn hay là biến ngẫu nhiên?
6. **Trạng thái có thay đổi không:** một lần thất bại có làm thay đổi phân phối của lần sau?
7. **Có thể không bao giờ thành công không:** nếu \(p=0\), thời gian chờ là vô hạn.
8. **Đại lượng cần báo cáo:** kỳ vọng, phương sai, xác suất đuôi hay cận với xác suất cao?

Nếu xác suất cố định và các lần thử độc lập, dùng trực tiếp phân bố hình học. Nếu chỉ có xác suất thành công có điều kiện ít nhất \(p\), dùng các cận đuôi và kỳ vọng tương ứng. Nếu xác suất thay đổi mà không có cận dưới, cần phân tích tích các xác suất thất bại theo từng bước.

## 15. Những lỗi thường gặp

- **Nhầm số lần thử với số lần thất bại.** Hai biến lệch nhau một đơn vị; phải nêu rõ quy ước.
- **Dùng \(p\) thay cho \(1-p\) trong xác suất thất bại.** Xác suất chờ hơn \(k\) lần là \((1-p)^k\).
- **Viết \(P(X=k)=p(1-p)^k\) cho biến đếm số lần thử.** Công thức đó tương ứng với số lần thất bại trước thành công.
- **Cho rằng kỳ vọng là giới hạn cứng.** \(E[X]=1/p\) không có nghĩa mọi lần chạy kết thúc trong \(1/p\) lần.
- **Bỏ qua xác suất đuôi.** Khi cần cam kết xác suất vượt ngân sách, phải tính \(P(X>k)\).
- **Giả định độc lập mà không kiểm tra.** Lấy mẫu không hoàn lại hoặc cập nhật trạng thái có thể làm xác suất thay đổi.
- **Dùng phân bố hình học cho nhiều thành công.** Chờ đến thành công thứ \(r\) thường cần phân bố Pascal.
- **Nhầm với coupon collector.** Xác suất nhận loại mới thay đổi theo trạng thái, nên thời gian chờ không phải một biến hình học duy nhất.
- **Nhân hai kỳ vọng một cách tùy tiện.** \(E[N]E[C]\) chỉ dùng được dưới các điều kiện thích hợp về độc lập hoặc định lý dừng.
- **Không xét \(p=0\).** Nếu không có xác suất thành công dương, không thể suy ra thời gian chờ hữu hạn.
- **Bỏ qua chi phí khởi động lại.** Nếu restart có chi phí riêng, phải cộng nó vào chi phí mỗi lần thử.
- **Dùng mô phỏng thay chứng minh.** Dữ liệu thực nghiệm chỉ kiểm tra hành vi quan sát, không chứng minh cận xác suất.

## 16. Bài tập tự kiểm tra

1. Định nghĩa biến \(X\) là số lần thử đến thành công đầu tiên. \(X\) nhận những giá trị nào?
2. Viết hàm khối xác suất \(P(X=k)\).
3. Xác suất chưa thành công sau \(k\) lần thử là bao nhiêu?
4. Tính \(E[X]\) khi \(p=0.25\).
5. Tính phương sai khi \(p=0.5\).
6. Chứng minh tính không nhớ của phân bố hình học.
7. Với \(p=0.1\), viết cận trên xác suất chưa thành công sau \(k\) lần.
8. Muốn xác suất chưa thành công không vượt \(\delta\), cần chọn \(k\) tối thiểu theo công thức chính xác nào?
9. Nếu mỗi lần thử có chi phí tối đa \(t(n)\), hãy chặn thời gian kỳ vọng.
10. Nếu xác suất thành công có điều kiện ở mỗi lần luôn ít nhất \(p\), nhưng không độc lập, ta còn có cận đuôi nào?
11. Phân biệt phân bố hình học và nhị thức.
12. Vì sao bài toán coupon collector không có một phân bố hình học duy nhất?
13. Nếu xác suất thành công bằng 0, thời gian chờ có kỳ vọng hữu hạn không?
14. Khi chi phí lần thử phụ thuộc vào thành công hay thất bại, cần phân tích điều gì?

**Đáp án gợi ý**

1. \(X\in\{1,2,3,\ldots\}\).
2. \(P(X=k)=p(1-p)^{k-1}\), với \(k\ge1\).
3. \(P(X>k)=(1-p)^k\).
4. \(E[X]=1/0.25=4\).
5. \((1-p)/p^2=0.5/0.25=2\).
6. Dùng tỷ số \(P(X>m+n)/P(X>m)=(1-p)^n=P(X>n)\).
7. \(P(X>k)=0.9^k\le e^{-0.1k}\).
8. \(k_\delta=\left\lceil\ln(\delta)/\ln(1-p)\right\rceil\).
9. \(E[T]\le t(n)/p\).
10. \(P(N>k)\le(1-p)^k\le e^{-pk}\).
11. Nhị thức đếm số thành công trong số lần thử cố định; hình học đếm số lần thử đến thành công đầu tiên.
12. Xác suất nhận loại mới giảm khi đã thu được nhiều loại, nên không cố định.
13. Không. Nếu \(p=0\), thành công không xảy ra và thời gian chờ là vô hạn.
14. Phải tính kỳ vọng tổng chi phí có điều kiện theo các lần thử được thực hiện; không tự động nhân hai kỳ vọng.

## 17. Ghi nhớ

Phân bố hình học mô tả số lần thử độc lập cần chờ đến thành công đầu tiên, với xác suất thành công không đổi \(p\):

\[
P(X=k)=p(1-p)^{k-1},\quad k\ge1.
\]

Các công thức quan trọng:

\[
E[X]=\frac1p,
\qquad
\operatorname{Var}(X)=\frac{1-p}{p^2},
\]

\[
P(X>k)=(1-p)^k\le e^{-pk}.
\]

Tính không nhớ cho phép xem phần chờ còn lại như một thí nghiệm mới. Trong phân tích thuật toán, nếu mỗi lần thử có chi phí tối đa \(t(n)\), thời gian kỳ vọng không vượt \(t(n)/p\); để xác suất chưa thành công nhỏ hơn \(\delta\), có thể dùng \(O((1/p)\log(1/\delta))\) lần thử. Luôn kiểm tra giả định độc lập, xác suất thành công, quy tắc dừng và chi phí mỗi lần trước khi áp dụng mô hình.
