# Hàm của biến ngẫu nhiên và phân phối kết quả

Trong chương **Biến ngẫu nhiên**, bài học này nghiên cứu cách phân phối xác suất thay đổi khi ta áp dụng một hàm lên biến ngẫu nhiên. Nếu `X` mô tả một đại lượng bất định và `Y=g(X)`, thì `Y` cũng là biến ngẫu nhiên; phân phối của nó phụ thuộc vào phân phối của `X` và cách hàm `g` biến đổi các giá trị. Ta sẽ xây dựng phân phối kết quả bằng hàm phân phối tích lũy, công thức xác suất rời rạc và công thức đổi biến cho biến liên tục.

Bài học thuộc mô-đun `COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS`. Mô-đun xây nền tảng toán học cho khoa học máy tính qua logic, tập hợp, quan hệ, hàm, chứng minh, quy nạp và toán rời rạc; đồng thời rèn khả năng lập luận về tính đúng đắn, phân tích tăng trưởng thuật toán và mô hình hóa vấn đề bằng ký hiệu, cấu trúc toán học. Phép biến đổi biến ngẫu nhiên xuất hiện khi chuyển thời gian xử lý thành thông lượng, độ trễ thành tốc độ, dữ liệu đo thành điểm số hoặc trạng thái ngẫu nhiên thành chi phí của thuật toán.

Sau bài học, người học có thể:

- Mô tả biến ngẫu nhiên mới `Y=g(X)` từ một biến ngẫu nhiên `X`.
- Viết hàm phân phối tích lũy của `Y` thông qua tập giá trị của `X`.
- Tính hàm khối xác suất khi `X` rời rạc, kể cả khi nhiều giá trị của `X` cho cùng một kết quả.
- Dùng công thức đổi biến để tìm mật độ của hàm một-một của biến liên tục.
- Xử lý phép biến đổi không đơn điệu bằng cách cộng đóng góp từ mọi nghiệm.
- Tìm phân phối của các phép biến đổi affine, bình phương, trị tuyệt đối và nghịch đảo.
- Nhận diện trường hợp phép biến đổi tạo ra xác suất tập trung tại một điểm.
- Tính kỳ vọng và phương sai của hàm biến ngẫu nhiên.
- Kiểm tra miền giá trị, chuẩn hóa và các điều kiện áp dụng công thức.

## 1. Từ biến ngẫu nhiên đến biến ngẫu nhiên mới

Một biến ngẫu nhiên `X` gán cho mỗi kết quả của phép thử ngẫu nhiên một giá trị thực. Nếu `g` là một hàm đo được và ta đặt:

\[
\boxed{Y=g(X),}
\]

thì `Y` cũng là một biến ngẫu nhiên. Trong xác suất, đây được gọi là **hàm của biến ngẫu nhiên** (*function of a random variable*) hoặc phép biến đổi biến ngẫu nhiên.

Ví dụ:

- `X` là thời gian hoàn thành một tác vụ; `Y=1/X` là tốc độ xử lý trung bình theo đơn vị tác vụ trên thời gian.
- `X` là sai số đo; `Y=X²` là bình phương sai số.
- `X` là điểm số thô; `Y=2X+5` là điểm sau phép đổi thang tuyến tính.
- `X` là số yêu cầu đến máy chủ; `Y=min(X,100)` là số yêu cầu được ghi nhận sau khi giới hạn ở 100.

Phép biến đổi có thể giữ nguyên thông tin, đổi thang đo hoặc gộp nhiều giá trị ban đầu thành cùng một kết quả. Vì vậy không thể luôn suy ra phân phối của `Y` chỉ bằng cách thay `x` vào công thức của phân phối `X`; cần xác định xác suất của các tập giá trị được ánh xạ đến từng kết quả.

## 2. Hàm phân phối tích lũy: công thức tổng quát

Với mọi biến ngẫu nhiên thực `Y`, hàm phân phối tích lũy (*cumulative distribution function*, CDF) là:

\[
F_Y(y)=P(Y\le y).
\]

Vì `Y=g(X)`, ta có công thức nền tảng:

\[
\boxed{F_Y(y)=P(g(X)\le y).}
\]

Nếu ký hiệu:

\[
A_y=\{x\in\mathbb R:g(x)\le y\},
\]

thì:

\[
F_Y(y)=P(X\in A_y).
\]

Đây là cách tiếp cận tổng quát, dùng được cho biến rời rạc, biến liên tục và cả phân phối hỗn hợp. Ta tìm tập các giá trị `x` khiến `g(x)≤y`, rồi tính xác suất để `X` rơi vào tập đó.

CDF luôn không giảm, liên tục phải và thỏa:

\[
\lim_{y\to-\infty}F_Y(y)=0,\qquad
\lim_{y\to+\infty}F_Y(y)=1.
\]

Nếu `Y` có mật độ `f_Y`, thì:

\[
F_Y(y)=\int_{-\infty}^{y}f_Y(t)\,dt.
\]

Nếu `Y` rời rạc, CDF là hàm bậc thang và độ nhảy tại `y₀` bằng `P(Y=y₀)`.

## 3. Trường hợp rời rạc: cộng xác suất của các tiền ảnh

Giả sử `X` là biến ngẫu nhiên rời rạc có hàm khối xác suất:

\[
p_X(x)=P(X=x).
\]

Với `Y=g(X)`, xác suất để `Y` nhận giá trị `y` là tổng xác suất của tất cả giá trị `x` được biến đổi thành `y`:

\[
\boxed{
p_Y(y)=P(Y=y)
=\sum_{x:g(x)=y}p_X(x).
}
\]

Tập `{x:g(x)=y}` được gọi là **tiền ảnh** của `y` qua `g`. Nếu chỉ có một `x` ánh xạ đến `y`, xác suất được giữ nguyên tại giá trị đó. Nếu nhiều giá trị `x` cùng ánh xạ đến `y`, phải cộng tất cả xác suất tương ứng.

### Ví dụ: xúc xắc và phép chặn trên

Cho `X` là kết quả của một xúc xắc công bằng:

\[
P(X=x)=\frac16,\qquad x\in\{1,2,3,4,5,6\}.
\]

Đặt:

\[
Y=\min(X,4).
\]

Ta có:

- `Y=1` chỉ khi `X=1`, nên `P(Y=1)=1/6`.
- `Y=2` chỉ khi `X=2`, nên `P(Y=2)=1/6`.
- `Y=3` chỉ khi `X=3`, nên `P(Y=3)=1/6`.
- `Y=4` khi `X∈{4,5,6}`, nên `P(Y=4)=3/6=1/2`.

| `y` | Các giá trị `x` tạo ra `y` | `P(Y=y)` |
|---:|---|---:|
| 1 | `{1}` | `1/6` |
| 2 | `{2}` | `1/6` |
| 3 | `{3}` | `1/6` |
| 4 | `{4,5,6}` | `1/2` |

Kiểm tra:

\[
\sum_y p_Y(y)=\frac16+\frac16+\frac16+\frac12=1.
\]

Phép chặn trên đã gộp ba kết quả ban đầu thành một kết quả mới, nên `Y` không còn phân phối đều.

## 4. Trường hợp liên tục: dùng CDF trước khi tìm mật độ

Giả sử `X` có mật độ `f_X`. Với `Y=g(X)`, ta vẫn bắt đầu từ:

\[
F_Y(y)=P(g(X)\le y).
\]

Nếu `g` đơn điệu, bất đẳng thức `g(X)≤y` có thể được chuyển thành một điều kiện đơn giản trên `X`. Nếu `g` không đơn điệu, tập nghiệm có thể là hợp của nhiều khoảng; khi đó cần tính xác suất trên toàn bộ các khoảng này.

Sau khi tìm được `F_Y`, nếu hàm này khả vi tại các điểm đang xét, mật độ được lấy bằng đạo hàm:

\[
f_Y(y)=\frac{d}{dy}F_Y(y).
\]

CDF là phương pháp an toàn nhất để bắt đầu vì nó không yêu cầu phép biến đổi phải một-một hoặc khả vi. Công thức đổi biến cho mật độ ở các phần sau là cách rút gọn khi có đủ điều kiện.

## 5. Công thức đổi biến khi hàm đơn điệu

Giả sử `X` là biến liên tục có mật độ `f_X`, và `g` khả vi, đơn điệu nghiêm ngặt trên miền hỗ trợ của `X`. Khi đó `Y=g(X)` có hàm ngược `x=g⁻¹(y)` trên miền giá trị tương ứng.

Tại các điểm mà đạo hàm của hàm ngược tồn tại, mật độ của `Y` là:

\[
\boxed{
f_Y(y)=f_X(g^{-1}(y))
\left|\frac{d}{dy}g^{-1}(y)\right|.
}
\]

Mật độ bằng 0 ngoài miền giá trị của `Y`. Giá trị tuyệt đối bảo đảm mật độ không âm, kể cả khi `g` giảm.

Nếu `g'(x)\ne0` và dùng biểu thức theo `x`, công thức tương đương là:

\[
f_Y(g(x))=\frac{f_X(x)}{|g'(x)|}.
\]

### Trường hợp hàm tăng

Nếu `g` tăng nghiêm ngặt, đặt `x_y=g⁻¹(y)`. Khi đó:

\[
F_Y(y)=P(X\le x_y)=F_X(x_y).
\]

Lấy đạo hàm:

\[
f_Y(y)=f_X(x_y)\frac{dx_y}{dy}.
\]

Vì `dx_y/dy>0`, biểu thức phù hợp với công thức giá trị tuyệt đối tổng quát.

### Trường hợp hàm giảm

Nếu `g` giảm nghiêm ngặt và `X` liên tục, ta có:

\[
F_Y(y)=P(X\ge x_y)=1-F_X(x_y).
\]

Lấy đạo hàm cho:

\[
f_Y(y)=-f_X(x_y)\frac{dx_y}{dy}.
\]

Do `dx_y/dy<0`, mật độ vẫn không âm và bằng:

\[
f_Y(y)=f_X(x_y)\left|\frac{dx_y}{dy}\right|.
\]

## 6. Ví dụ: biến đổi affine

Cho:

\[
Y=aX+b,
\]

với `a≠0`. Hàm ngược là:

\[
x=\frac{y-b}{a},\qquad
\left|\frac{dx}{dy}\right|=\frac1{|a|}.
\]

Do đó:

\[
\boxed{
f_Y(y)=\frac1{|a|}
f_X\left(\frac{y-b}{a}\right).
}
\]

Nếu `a=0`, thì `Y=b` chắc chắn; phân phối của `Y` là phân phối suy biến tại `b`, không có mật độ theo nghĩa thông thường.

### Ví dụ: biến đổi chuẩn tắc của phân phối chuẩn

Nếu:

\[
X\sim N(\mu,\sigma^2),
\]

và:

\[
Z=\frac{X-\mu}{\sigma},\qquad\sigma>0,
\]

thì:

\[
Z\sim N(0,1).
\]

Tổng quát, nếu `Y=aX+b` thì:

\[
Y\sim N(a\mu+b,a^2\sigma^2).
\]

Đây là phép biến đổi thường dùng để chuẩn hóa dữ liệu, so sánh điểm số trên cùng thang đo và tính xác suất bằng phân phối chuẩn tắc.

## 7. Ví dụ: bình phương biến ngẫu nhiên

Giả sử `X` có mật độ `f_X` và đặt:

\[
Y=X^2.
\]

Hàm `g(x)=x²` không đơn điệu trên toàn trục số, nên không thể dùng một nhánh hàm ngược duy nhất. Với `y<0`, xác suất `P(Y≤y)=0`. Với `y≥0`:

\[
\begin{aligned}
F_Y(y)
&=P(X^2\le y)\\
&=P(-\sqrt y\le X\le\sqrt y)\\
&=F_X(\sqrt y)-F_X(-\sqrt y),
\end{aligned}
\]

trong trường hợp `X` liên tục. Vì vậy:

\[
\boxed{
f_Y(y)=\frac{f_X(\sqrt y)+f_X(-\sqrt y)}{2\sqrt y},
\quad y>0.
}
\]

Hai số hạng xuất hiện vì cả `x=√y` và `x=−√y` đều biến thành cùng giá trị `y`.

### Ví dụ cụ thể: `X` đều trên `(-1,1)`

Cho:

\[
f_X(x)=\begin{cases}
\frac12,&-1<x<1,\\
0,&\text{ngoài khoảng này}.
\end{cases}
\]

Với `0≤y≤1`:

\[
\begin{aligned}
F_Y(y)
&=P(-\sqrt y\le X\le\sqrt y)\\
&=\frac12(2\sqrt y)=\sqrt y.
\end{aligned}
\]

Do đó:

\[
F_Y(y)=\begin{cases}
0,&y<0,\\
\sqrt y,&0\le y\le1,\\
1,&y>1,
\end{cases}
\]

và mật độ là:

\[
\boxed{
f_Y(y)=\begin{cases}
\frac1{2\sqrt y},&0<y<1,\\
0,&\text{ngoài khoảng }(0,1).
\end{cases}}
\]

Mật độ tăng mạnh khi `y` tiến về 0 nhưng vẫn tích phân được:

\[
\int_0^1\frac1{2\sqrt y}\,dy=1.
\]

Điểm `y=0` không tạo ra xác suất tập trung riêng vì `P(X=0)=0`.

## 8. Ví dụ: trị tuyệt đối và phân phối gấp

Đặt:

\[
Y=|X|.
\]

Với `y≥0`:

\[
F_Y(y)=P(-y\le X\le y).
\]

Nếu `X` có mật độ liên tục thì:

\[
\boxed{f_Y(y)=f_X(y)+f_X(-y),\quad y>0.}
\]

Đây là dạng phân phối gấp (*folded distribution*): phần xác suất ở hai phía âm và dương được gộp về cùng một giá trị không âm.

Nếu `X` có phân phối chuẩn `N(0,σ²)`, `|X|` có phân phối nửa chuẩn (*half-normal*). Mật độ là:

\[
f_Y(y)=\begin{cases}
\sqrt{\frac{2}{\pi}}\frac1\sigma
\exp\left(-\frac{y^2}{2\sigma^2}\right),&y\ge0,\\
0,&y<0.
\end{cases}
\]

Nếu `X` không đối xứng quanh 0, vẫn dùng công thức cộng hai mật độ, nhưng kết quả không phải phân phối nửa chuẩn.

## 9. Ví dụ: nghịch đảo của biến mũ

Cho `X` có phân phối mũ với tham số tốc độ `λ>0`:

\[
f_X(x)=\lambda e^{-\lambda x},\qquad x>0.
\]

Đặt:

\[
Y=\frac1X.
\]

Hàm `g(x)=1/x` giảm trên `(0,∞)` và hàm ngược cũng là `x=1/y`. Đạo hàm:

\[
\left|\frac{dx}{dy}\right|=\frac1{y^2}.
\]

Vì vậy:

\[
\boxed{
f_Y(y)=\frac{\lambda}{y^2}
e^{-\lambda/y},\qquad y>0.
}
\]

Mật độ bằng 0 khi `y≤0`. Kết quả có đuôi phải dài: những giá trị `X` rất gần 0 tạo ra giá trị nghịch đảo `Y` rất lớn.

Ví dụ này nhấn mạnh rằng phép biến đổi phi tuyến có thể làm thay đổi đáng kể hình dạng phân phối, dù biến ban đầu có phân phối đơn giản.

## 10. Hàm không đơn điệu: cộng đóng góp từ nhiều nghiệm

Nếu `g` không đơn điệu nhưng có thể chia miền của `X` thành các khoảng mà `g` đơn điệu, ta áp dụng công thức đổi biến trên từng nhánh rồi cộng các đóng góp.

Tại một giá trị `y` thông thường, giả sử phương trình:

\[
g(x)=y
\]

có các nghiệm phân biệt `x₁,...,xₖ` trong miền hỗ trợ của `X`, và `g'(xᵢ)≠0`. Khi đó:

\[
\boxed{
f_Y(y)=\sum_{i=1}^{k}
\frac{f_X(x_i)}{|g'(x_i)|}.
}
\]

Mỗi nghiệm là một nhánh nguồn có thể tạo ra cùng kết quả `y`. Ta phải cộng xác suất mật độ từ tất cả các nhánh.

Nếu số nghiệm thay đổi theo `y`, số số hạng trong tổng cũng thay đổi. Tại các điểm tới hạn nơi `g'(x)=0`, công thức có thể không áp dụng trực tiếp; khi đó nên quay lại CDF hoặc xét giới hạn từ các khoảng lân cận.

## 11. Khi phép biến đổi tạo ra xác suất tập trung tại một điểm

Một biến liên tục `X` không bảo đảm mọi hàm `g(X)` đều liên tục. Nếu một tập có xác suất dương bị ánh xạ về cùng một giá trị, `Y` có thể có **khối xác suất** (*atom*) tại giá trị đó.

Ví dụ, cho `X` liên tục và đặt:

\[
Y=\mathbf 1_{\{X>0\}}=
\begin{cases}
1,&X>0,\\
0,&X\le0.
\end{cases}
\]

Khi đó `Y` chỉ nhận hai giá trị 0 và 1:

\[
P(Y=1)=P(X>0),
\]

\[
P(Y=0)=P(X\le0).
\]

Nếu `X` có phân phối đối xứng quanh 0 và không có khối xác suất tại 0, thì:

\[
P(Y=0)=P(Y=1)=\frac12.
\]

Như vậy một hàm của biến liên tục có thể là biến rời rạc. Trong trường hợp này, chỉ mô tả bằng mật độ liên tục sẽ không đầy đủ; phải dùng CDF hoặc mô tả xác suất tập trung tại các điểm.

Tổng quát, nếu `P(g(X)=y₀)>0`, thì `Y` có khối xác suất tại `y₀`, bằng:

\[
P(Y=y_0)=P(X\in g^{-1}(\{y_0\})).
\]

## 12. Phân phối của hàm chỉ phụ thuộc vào phân phối của `X`

Nếu hai biến ngẫu nhiên `X₁` và `X₂` có cùng phân phối, và áp dụng cùng một hàm đo được `g`, thì:

\[
g(X_1)\overset{d}=g(X_2),
\]

trong đó `\overset{d}=` nghĩa là bằng nhau về phân phối.

Điều này có nghĩa phân phối của `Y=g(X)` chỉ phụ thuộc vào phân phối của `X` và hàm `g`, không phụ thuộc vào cách ta xây dựng không gian mẫu ban đầu.

Tuy nhiên, nếu cần phân phối đồng thời của `X` và `Y`, hoặc của hai hàm `g(X)` và `h(X)`, thì mối phụ thuộc giữa các biến vẫn quan trọng. Không thể chỉ biết riêng hai phân phối biên để suy ra phân phối chung.

## 13. Kỳ vọng của hàm biến ngẫu nhiên

Ta có thể tính kỳ vọng của `Y=g(X)` trực tiếp từ phân phối của `X`, không nhất thiết phải tìm đầy đủ phân phối của `Y`. Đây là công thức thường được gọi là **định luật kỳ vọng toàn phần theo hàm** hoặc *LOTUS* (*law of the unconscious statistician*).

### Trường hợp rời rạc

Nếu `X` rời rạc:

\[
\boxed{E[g(X)]=\sum_x g(x)P(X=x),}
\]

với điều kiện tổng hội tụ tuyệt đối hoặc kỳ vọng tồn tại theo nghĩa phù hợp.

### Trường hợp liên tục

Nếu `X` có mật độ `f_X`:

\[
\boxed{E[g(X)]=\int_{-\infty}^{\infty}
g(x)f_X(x)\,dx,}
\]

khi tích phân kỳ vọng tồn tại.

### Ví dụ: bình phương biến đều

Nếu `X∼Uniform(0,1)` và `Y=X²`, thì:

\[
E[Y]=E[X^2]
=\int_0^1x^2\,dx=\frac13.
\]

Ta không cần tìm mật độ của `Y` để tính kỳ vọng này.

## 14. Phương sai của hàm biến ngẫu nhiên

Phương sai được tính từ kỳ vọng bậc một và bậc hai:

\[
\boxed{Var(g(X))=E[g(X)^2]-E[g(X)]^2.}
\]

Nếu các kỳ vọng tồn tại, ta có thể dùng LOTUS hai lần:

\[
Var(g(X))=E[g(X)^2]-\bigl(E[g(X)]\bigr)^2.
\]

Với `Y=X²` và `X∼Uniform(0,1)`:

\[
E[Y]=E[X^2]=\frac13,
\]

\[
E[Y^2]=E[X^4]=\int_0^1x^4\,dx=\frac15.
\]

Do đó:

\[
Var(Y)=\frac15-\left(\frac13\right)^2
=\boxed{\frac4{45}}.
\]

## 15. Các quy tắc nhanh cho phép biến đổi affine

Với `Y=aX+b`, các đại lượng kỳ vọng và phương sai biến đổi như sau:

\[
E[Y]=aE[X]+b,
\]

\[
Var(Y)=a^2Var(X).
\]

Hằng số `b` làm dịch chuyển toàn bộ phân phối nhưng không thay đổi độ phân tán. Hệ số `a` co giãn độ lệch chuẩn theo `|a|` và phương sai theo `a²`.

Nếu `a<0`, thứ tự giá trị bị đảo ngược; mật độ cần dùng trị tuyệt đối trong công thức đổi biến. Nếu `a=0`, biến kết quả là hằng số và phương sai bằng 0.

Với các hàm phi tuyến, nói chung:

\[
E[g(X)]\ne g(E[X]).
\]

Ví dụ `X∼Uniform(0,1)`:

\[
E[X^2]=\frac13,
\qquad(E[X])^2=\left(\frac12\right)^2=\frac14.
\]

Hai giá trị khác nhau. Không được đưa hàm ra ngoài kỳ vọng nếu chưa có tính chất đặc biệt bảo đảm điều đó.

## 16. Miền giá trị và hỗ trợ của phân phối

Nếu `X` chỉ nhận giá trị trong tập `S_X`, thì `Y=g(X)` chỉ có thể nhận giá trị trong ảnh của tập đó:

\[
S_Y\subseteq g(S_X)
=\{g(x):x\in S_X\}.
\]

Với biến liên tục, hỗ trợ (*support*) thường được hiểu là tập các điểm mà mọi lân cận đều có xác suất dương. Nếu `g` liên tục, hỗ trợ của `Y` nằm trong bao đóng của ảnh miền hỗ trợ của `X`; cần xem xét các điểm biên và các vùng có xác suất bằng 0.

Ví dụ:

- Nếu `X∈[-1,1]`, thì `X²∈[0,1]`.
- Nếu `X>0`, thì `1/X>0`.
- Nếu `X` là số nguyên trong `{1,...,6}` và `Y=min(X,4)`, thì `Y∈{1,2,3,4}`.
- Nếu `Y=|X|`, thì `Y≥0`.

Kiểm tra miền giá trị trước khi viết CDF hoặc mật độ giúp tránh gán xác suất cho những giá trị không thể xảy ra.

## 17. Mô phỏng phân phối của hàm biến ngẫu nhiên

Nếu có thể sinh mẫu từ `X`, ta có thể tạo mẫu của `Y=g(X)` bằng cách:

1. Sinh độc lập các mẫu `X₁,...,Xₙ` theo phân phối của `X`.
2. Tính `Yᵢ=g(Xᵢ)` cho từng mẫu.
3. Dùng các giá trị `Yᵢ` để ước lượng CDF, mật độ, kỳ vọng hoặc phân vị của `Y`.

Ví dụ, để mô phỏng phân phối bình phương của biến đều trên `(-1,1)`, sinh `Xᵢ` đều trong khoảng đó rồi lưu `Yᵢ=Xᵢ²`. Histogram của `Y` sẽ tập trung nhiều hơn gần 0, phù hợp với mật độ `1/(2√y)`.

Phương pháp mô phỏng không thay thế chứng minh phân phối lý thuyết, nhưng hữu ích để kiểm tra trực giác, đánh giá mô hình và ước lượng đại lượng khó tính giải tích.

## 18. Những lỗi thường gặp

| Lỗi | Vì sao sai hoặc chưa đủ? | Cách khắc phục |
|---|---|---|
| Chỉ thay `x` bằng `g(x)` trong mật độ | Mật độ còn phải đổi thang đo bằng đạo hàm của hàm ngược | Dùng hệ số Jacobian `|d g⁻¹(y)/dy|` |
| Quên cộng nhiều tiền ảnh | Nhiều giá trị `x` có thể tạo cùng một `y` | Tìm mọi nghiệm `g(x)=y` rồi cộng đóng góp |
| Dùng công thức một-một cho hàm không đơn điệu | Một giá trị đầu ra có thể có nhiều nhánh đầu vào | Chia miền thành các khoảng đơn điệu hoặc bắt đầu từ CDF |
| Bỏ trị tuyệt đối trong công thức đổi biến | Đạo hàm hàm ngược có thể âm | Dùng trị tuyệt đối để mật độ không âm |
| Cho rằng hàm của biến liên tục luôn liên tục | Hàm có thể gộp cả một miền thành một điểm | Kiểm tra `P(g(X)=y₀)` và khối xác suất |
| Bỏ qua miền giá trị | Có thể gán mật độ ở nơi biến không thể nhận | Xác định ảnh của miền hỗ trợ trước |
| Nhầm `E[g(X)]` với `g(E[X])` | Kỳ vọng không giao hoán tùy ý với hàm phi tuyến | Dùng LOTUS hoặc tính trực tiếp |
| Quên bình phương hệ số trong phương sai affine | Phương sai đo bình phương độ lệch | Dùng `Var(aX+b)=a²Var(X)` |
| Dùng mật độ tại điểm để tính xác suất điểm | Biến liên tục có `P(Y=y)=0` dù mật độ có thể dương | Tính xác suất bằng tích phân trên khoảng |
| Cho rằng công thức mật độ đúng tại mọi điểm tới hạn | Đạo hàm có thể bằng 0 hoặc công thức có điểm kỳ dị | Dùng CDF và xét các khoảng riêng |

## 19. Quy trình tìm phân phối của `Y=g(X)`

Khi gặp một phép biến đổi biến ngẫu nhiên, hãy làm theo:

1. **Xác định phân phối của `X`:** rời rạc, liên tục hay hỗn hợp; ghi rõ miền hỗ trợ.
2. **Xác định hàm `g`:** tìm miền xác định, miền giá trị và các khoảng đơn điệu.
3. **Viết CDF tổng quát:**

   \[
   F_Y(y)=P(g(X)\le y).
   \]

4. **Tìm tiền ảnh:** giải bất đẳng thức `g(x)≤y` hoặc phương trình `g(x)=y`.
5. **Chọn phương pháp:** cộng xác suất tiền ảnh nếu rời rạc; dùng CDF hoặc công thức đổi biến nếu liên tục.
6. **Xử lý nhiều nhánh:** cộng đóng góp của tất cả nghiệm hoặc khoảng nguồn.
7. **Kiểm tra khối xác suất:** xác định xem một tập có xác suất dương có bị gộp thành một giá trị không.
8. **Xác định hỗ trợ:** loại bỏ các giá trị đầu ra không thể xảy ra.
9. **Kiểm tra phân phối:** CDF không giảm, giới hạn đúng; tổng xác suất hoặc tích phân mật độ bằng 1.
10. **Tính moment nếu cần:** dùng LOTUS để tìm kỳ vọng và phương sai mà không nhất thiết dựng toàn bộ phân phối.

Trước khi kết luận, hãy tự hỏi:

- Có bao nhiêu giá trị đầu vào tạo ra cùng một kết quả?
- Hàm có đơn điệu trên toàn miền hỗ trợ không?
- Nếu đổi biến, Jacobian đã được lấy trị tuyệt đối chưa?
- Có điểm tới hạn hoặc khối xác suất nào cần xử lý riêng không?
- Miền hỗ trợ của kết quả đã được xác định đúng chưa?
- Phân phối cuối cùng đã được chuẩn hóa chưa?

## 20. Ghi nhớ

- Nếu `Y=g(X)`, thì `F_Y(y)=P(g(X)≤y)` là công thức tổng quát để tìm phân phối kết quả.
- Với `X` rời rạc, `P(Y=y)=Σ_{x:g(x)=y}P(X=x)`; phải cộng xác suất của mọi tiền ảnh.
- Với phép biến đổi đơn điệu khả vi của biến liên tục, `f_Y(y)=f_X(g⁻¹(y))|d g⁻¹(y)/dy|` trên miền giá trị.
- Với hàm không đơn điệu, cộng đóng góp từ mọi nghiệm `g(x)=y` tại các điểm chính quy.
- Phép biến đổi có thể gộp xác suất thành khối tại một điểm, nên hàm của biến liên tục chưa chắc còn liên tục.
- Kỳ vọng của hàm có thể tính trực tiếp bằng `E[g(X)]` qua tổng hoặc tích phân theo phân phối của `X`.
- `Var(g(X))=E[g(X)²]−E[g(X)]²`; nói chung `E[g(X)]` không bằng `g(E[X])`.
- Luôn kiểm tra miền giá trị, dấu, Jacobian, điểm tới hạn và tổng xác suất bằng 1.
