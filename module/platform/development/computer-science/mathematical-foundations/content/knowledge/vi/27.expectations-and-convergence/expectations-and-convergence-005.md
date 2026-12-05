# Hiệp phương sai, tương quan và sự phụ thuộc

Kỳ vọng mô tả giá trị trung bình của một biến ngẫu nhiên, còn phương sai mô tả mức độ biến động của biến đó quanh kỳ vọng. Tuy nhiên, trong nhiều bài toán, ta cần biết **hai biến ngẫu nhiên thay đổi cùng nhau như thế nào**. Ví dụ, tải mạng tăng có thường đi cùng độ trễ tăng không, số yêu cầu gửi đến có liên hệ với số lỗi hay không, hoặc thời gian chạy của hai thành phần có biến động cùng chiều không?

**Hiệp phương sai** đo chiều hướng biến động tuyến tính chung của hai biến. **Hệ số tương quan** chuẩn hóa hiệp phương sai để có thang đo không đơn vị, thuận tiện cho việc so sánh. Cả hai đều cung cấp thông tin về mối liên hệ, nhưng không mô tả toàn bộ mọi dạng phụ thuộc. Đặc biệt, tương quan bằng 0 không đủ để kết luận hai biến độc lập.

Bài học thuộc chương **Kỳ vọng và hội tụ** của module **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS**. Module xây nền tảng toán học cho khoa học máy tính qua logic, tập hợp, quan hệ, hàm, chứng minh, quy nạp và toán rời rạc; người học rèn khả năng lập luận về tính đúng đắn, phân tích tăng trưởng thuật toán và mô hình hóa vấn đề bằng ký hiệu, cấu trúc toán học.

Sau bài học, người học có thể:

- Định nghĩa hiệp phương sai và tính hiệp phương sai từ kỳ vọng hoặc phân phối chung.
- Giải thích ý nghĩa của hiệp phương sai dương, âm và bằng 0.
- Dùng các tính chất tuyến tính để tính hiệp phương sai của tổ hợp biến.
- Tính phương sai của tổng nhiều biến có xét các số hạng hiệp phương sai.
- Chuẩn hóa hiệp phương sai thành hệ số tương quan Pearson.
- Vận dụng bất đẳng thức Cauchy–Schwarz để chứng minh hệ số tương quan nằm trong \([-1,1]\).
- Phân biệt độc lập, không tương quan và phụ thuộc.
- Giải thích vì sao tương quan không chứng minh quan hệ nhân quả.
- Sử dụng hiệp phương sai có điều kiện và ma trận hiệp phương sai trong mô hình nhiều biến.
- Tính hiệp phương sai và tương quan mẫu từ dữ liệu quan sát.

## 1. Vì sao cần đo sự biến động chung?

Cho hai biến ngẫu nhiên \(X,Y\) có kỳ vọng hữu hạn. Ta quan tâm liệu các giá trị lớn của \(X\) có thường xuất hiện cùng các giá trị lớn của \(Y\), hay một biến tăng thì biến kia thường giảm.

Một cách nhìn là xét độ lệch so với kỳ vọng:

\[
X-E[X],\qquad Y-E[Y].
\]

- Nếu cả hai thường cùng lớn hơn kỳ vọng hoặc cùng nhỏ hơn kỳ vọng, tích hai độ lệch thường dương.
- Nếu một biến thường lớn hơn kỳ vọng trong khi biến kia nhỏ hơn kỳ vọng, tích hai độ lệch thường âm.
- Nếu các tích dương và âm cân bằng nhau về kỳ vọng, hiệp phương sai có thể bằng 0.

Hiệp phương sai lấy kỳ vọng của tích hai độ lệch này. Vì vậy, nó đo chiều hướng biến động tuyến tính chung.

### 1.1. Ví dụ trực quan

Giả sử \(X\) là số yêu cầu gửi đến máy chủ trong một giây và \(Y\) là độ trễ phản hồi:

- Nếu tải cao thường đi cùng độ trễ cao, ta kỳ vọng hiệp phương sai dương.
- Nếu tải cao thường đi cùng độ trễ thấp do hệ thống phân phối tải hiệu quả hơn, hiệp phương sai có thể âm.
- Nếu không có quan hệ tuyến tính rõ ràng, hiệp phương sai có thể gần 0.

Đây chỉ là cách diễn giải thống kê. Để kết luận quan hệ giữa hai đại lượng, cần xem xét cơ chế sinh dữ liệu, biến ẩn, cách lấy mẫu và các dạng phụ thuộc phi tuyến.

## 2. Định nghĩa hiệp phương sai

Với hai biến ngẫu nhiên \(X,Y\) có kỳ vọng hữu hạn và tích độ lệch khả tích, **hiệp phương sai** (covariance) được định nghĩa:

\[
\boxed{
\operatorname{Cov}(X,Y)
=
E[(X-E[X])(Y-E[Y])].
}
\]

Đặt:

\[
\mu_X=E[X],\qquad \mu_Y=E[Y].
\]

Ta cũng viết:

\[
\operatorname{Cov}(X,Y)
=E[(X-\mu_X)(Y-\mu_Y)].
\]

Để dùng các công thức phương sai và tương quan trong bài học, ta thường giả sử \(X,Y\) có moment bậc hai hữu hạn:

\[
E[X^2]<\infty,\qquad E[Y^2]<\infty.
\]

Khi đó hiệp phương sai là hữu hạn.

### 2.1. Công thức tính thuận tiện

Khai triển tích:

\[
\begin{aligned}
\operatorname{Cov}(X,Y)
&=E[(X-\mu_X)(Y-\mu_Y)]\\
&=E[XY-\mu_XY-\mu_YX+\mu_X\mu_Y]\\
&=E[XY]-\mu_XE[Y]-\mu_YE[X]+\mu_X\mu_Y\\
&=E[XY]-\mu_X\mu_Y.
\end{aligned}
\]

Vì vậy:

\[
\boxed{
\operatorname{Cov}(X,Y)
=E[XY]-E[X]E[Y].
}
\]

Công thức này thường dễ sử dụng khi đã biết phân phối chung hoặc tính được \(E[XY]\).

### 2.2. Hiệp phương sai của một biến với chính nó

Cho \(Y=X\):

\[
\begin{aligned}
\operatorname{Cov}(X,X)
&=E[(X-E[X])^2]\\
&=\operatorname{Var}(X).
\end{aligned}
\]

Do đó:

\[
\boxed{\operatorname{Cov}(X,X)=\operatorname{Var}(X).}
\]

Phương sai là trường hợp đặc biệt của hiệp phương sai khi hai biến giống nhau.

### 2.3. Tính đối xứng

Từ định nghĩa:

\[
\begin{aligned}
\operatorname{Cov}(X,Y)
&=E[(X-E[X])(Y-E[Y])]\\
&=E[(Y-E[Y])(X-E[X])]\\
&=\operatorname{Cov}(Y,X).
\end{aligned}
\]

Vậy:

\[
\boxed{\operatorname{Cov}(X,Y)=\operatorname{Cov}(Y,X).}
\]

Thứ tự hai biến không làm thay đổi hiệp phương sai.

## 3. Ý nghĩa dấu của hiệp phương sai

Hiệp phương sai có thể dương, âm hoặc bằng 0.

### 3.1. Hiệp phương sai dương

Nếu:

\[
\operatorname{Cov}(X,Y)>0,
\]

hai biến có xu hướng biến động cùng chiều theo nghĩa tuyến tính: khi \(X\) cao hơn kỳ vọng, \(Y\) cũng thường cao hơn kỳ vọng; khi \(X\) thấp hơn kỳ vọng, \(Y\) cũng thường thấp hơn kỳ vọng.

Ví dụ, số lượng yêu cầu và tổng thời gian xử lý có thể có hiệp phương sai dương.

### 3.2. Hiệp phương sai âm

Nếu:

\[
\operatorname{Cov}(X,Y)<0,
\]

hai biến có xu hướng biến động ngược chiều: giá trị cao của biến này thường đi cùng giá trị thấp của biến kia.

Ví dụ, nếu tăng số máy xử lý giúp giảm thời gian chờ, số máy xử lý và thời gian chờ có thể có hiệp phương sai âm trong phạm vi vận hành được xét.

### 3.3. Hiệp phương sai bằng 0

Nếu:

\[
\operatorname{Cov}(X,Y)=0,
\]

ta nói \(X,Y\) **không tương quan theo nghĩa hiệp phương sai** hoặc không tương quan tuyến tính.

Điều này không khẳng định hai biến độc lập. Chúng vẫn có thể liên hệ theo một quy luật phi tuyến.

Ví dụ quan trọng:

- \(X\) nhận đều các giá trị \(-1,0,1\).
- \(Y=X^2\).

Khi đó \(Y\) được xác định hoàn toàn từ \(X\), nên hai biến phụ thuộc. Tuy vậy, hiệp phương sai bằng 0; ta sẽ tính cụ thể ở phần sau.

### 3.4. Đơn vị đo của hiệp phương sai

Nếu \(X\) đo bằng giây và \(Y\) đo bằng số yêu cầu, hiệp phương sai có đơn vị giây nhân số yêu cầu.

Nếu đổi đơn vị đo, giá trị hiệp phương sai thay đổi theo hệ số chuyển đổi. Vì thế, độ lớn tuyệt đối của hiệp phương sai khó so sánh giữa các cặp biến có đơn vị khác nhau. Hệ số tương quan giải quyết vấn đề thang đo này bằng cách chuẩn hóa.

## 4. Tính hiệp phương sai từ phân phối chung

Nếu \(X,Y\) là các biến rời rạc có phân phối chung, ta tính:

\[
E[XY]=\sum_x\sum_y xy\,P(X=x,Y=y).
\]

Sau đó:

\[
\operatorname{Cov}(X,Y)
=E[XY]-E[X]E[Y].
\]

Với biến liên tục có mật độ chung \(f_{X,Y}(x,y)\):

\[
E[XY]=
\int_{-\infty}^{\infty}
\int_{-\infty}^{\infty}
xy f_{X,Y}(x,y)\,dx\,dy,
\]

nếu tích phân tồn tại.

### 4.1. Ví dụ từ bảng phân phối chung

Giả sử \(X,Y\) là hai biến chỉ báo nhận giá trị 0 hoặc 1, có phân phối chung:

| \(X\) | \(Y\) | Xác suất |
|---:|---:|---:|
| 1 | 1 | 0.30 |
| 1 | 0 | 0.10 |
| 0 | 1 | 0.20 |
| 0 | 0 | 0.40 |

Tổng các xác suất bằng 1.

Kỳ vọng của \(X\):

\[
E[X]=1(0.30)+1(0.10)=0.40.
\]

Kỳ vọng của \(Y\):

\[
E[Y]=1(0.30)+1(0.20)=0.50.
\]

Tích \(XY\) chỉ bằng 1 khi \(X=Y=1\), nên:

\[
E[XY]=0.30.
\]

Do đó:

\[
\begin{aligned}
\operatorname{Cov}(X,Y)
&=E[XY]-E[X]E[Y]\\
&=0.30-(0.40)(0.50)\\
&=0.10.
\end{aligned}
\]

Hiệp phương sai dương cho thấy hai sự kiện có xu hướng cùng xảy ra nhiều hơn so với mức mà tích các xác suất biên gợi ý.

### 4.2. Kiểm tra bằng xác suất giao

Với hai biến chỉ báo:

\[
X=\mathbf{1}_A,\qquad Y=\mathbf{1}_B,
\]

ta có:

\[
E[X]=P(A),\quad E[Y]=P(B),\quad E[XY]=P(A\cap B).
\]

Vì vậy:

\[
\boxed{
\operatorname{Cov}(\mathbf{1}_A,\mathbf{1}_B)
=P(A\cap B)-P(A)P(B).
}
\]

Nếu \(A,B\) độc lập thì \(P(A\cap B)=P(A)P(B)\), do đó hiệp phương sai bằng 0.

## 5. Các tính chất đại số của hiệp phương sai

Hiệp phương sai có những tính chất giúp rút gọn phép tính.

### 5.1. Cộng theo từng đối số

Với các biến có moment phù hợp:

\[
\boxed{
\operatorname{Cov}(X+Y,Z)
=\operatorname{Cov}(X,Z)+\operatorname{Cov}(Y,Z).
}
\]

Tổng quát hơn:

\[
\operatorname{Cov}\left(\sum_{i=1}^{m}X_i,
\sum_{j=1}^{n}Y_j\right)
=
\sum_{i=1}^{m}\sum_{j=1}^{n}
\operatorname{Cov}(X_i,Y_j).
\]

### 5.2. Nhân với hằng số và cộng hằng số

Với các hằng số \(a,b,c,d\):

\[
\boxed{
\operatorname{Cov}(aX+b,cY+d)
=ac\,\operatorname{Cov}(X,Y).
}
\]

Cộng hằng số không làm thay đổi hiệp phương sai vì độ lệch quanh kỳ vọng giữ nguyên. Nhân với hằng số làm hiệp phương sai thay đổi theo tích hai hệ số.

Hệ quả:

\[
\operatorname{Var}(aX+b)=a^2\operatorname{Var}(X).
\]

### 5.3. Hiệp phương sai với tổng

Ví dụ:

\[
\operatorname{Cov}(X+Y,X)
=\operatorname{Var}(X)+\operatorname{Cov}(Y,X).
\]

Công thức này cho thấy khi một đại lượng là tổng của nhiều thành phần, quan hệ của tổng với một biến phụ thuộc cả phương sai của biến đó và các hiệp phương sai liên quan.

### 5.4. Hiệp phương sai không luôn dương

Khác với phương sai, hiệp phương sai không nhất thiết không âm:

\[
\operatorname{Var}(X)\geq0,
\]

nhưng:

\[
\operatorname{Cov}(X,Y)
\]

có thể âm, dương hoặc bằng 0.

Đây là điểm cần nhớ khi biến đổi biểu thức có hiệp phương sai.

## 6. Phương sai của tổng và vai trò phụ thuộc

Với hai biến \(X,Y\):

\[
\begin{aligned}
\operatorname{Var}(X+Y)
&=E[((X-E[X])+(Y-E[Y]))^2]\\
&=\operatorname{Var}(X)+\operatorname{Var}(Y)\\
&\quad+2\operatorname{Cov}(X,Y).
\end{aligned}
\]

Do đó:

\[
\boxed{
\operatorname{Var}(X+Y)
=
\operatorname{Var}(X)+\operatorname{Var}(Y)
+2\operatorname{Cov}(X,Y).
}
\]

Với hiệu:

\[
\boxed{
\operatorname{Var}(X-Y)
=
\operatorname{Var}(X)+\operatorname{Var}(Y)
-2\operatorname{Cov}(X,Y).
}
\]

### 6.1. Ví dụ

Giả sử:

\[
\operatorname{Var}(X)=4,\quad
\operatorname{Var}(Y)=9,\quad
\operatorname{Cov}(X,Y)=2.
\]

Khi đó:

\[
\operatorname{Var}(X+Y)=4+9+2(2)=17.
\]

Nếu bỏ qua hiệp phương sai, ta sẽ tính thành 13 và đánh giá thấp phương sai của tổng.

Với hiệu:

\[
\operatorname{Var}(X-Y)=4+9-2(2)=9.
\]

### 6.2. Tổng nhiều biến

Với \(X_1,\ldots,X_n\):

\[
\boxed{
\operatorname{Var}\left(\sum_{i=1}^{n}X_i\right)
=
\sum_{i=1}^{n}\operatorname{Var}(X_i)
+
2\sum_{1\leq i<j\leq n}
\operatorname{Cov}(X_i,X_j).
}
\]

Nếu các biến độc lập từng cặp và có phương sai hữu hạn, các hiệp phương sai giữa các cặp bằng 0. Khi đó:

\[
\operatorname{Var}\left(\sum_iX_i\right)
=\sum_i\operatorname{Var}(X_i).
\]

Đây là lý do tính độc lập rất hữu ích trong phân tích tổng của nhiều biến ngẫu nhiên.

### 6.3. Ví dụ với các biến độc lập

Nếu \(X,Y\) độc lập, có phương sai lần lượt là 4 và 9, thì:

\[
\operatorname{Cov}(X,Y)=0
\]

và:

\[
\operatorname{Var}(X+Y)=4+9=13.
\]

Nếu chúng phụ thuộc và có hiệp phương sai dương 2, phương sai tổng tăng lên 17 như ví dụ trước.

## 7. Độc lập và không tương quan

Hai biến ngẫu nhiên \(X,Y\) **độc lập** nếu với mọi tập đo được \(A,B\):

\[
P(X\in A,Y\in B)=P(X\in A)P(Y\in B).
\]

Độc lập là điều kiện mạnh: biết giá trị của một biến không làm thay đổi phân phối của biến kia.

Nếu \(X,Y\) độc lập và có moment bậc nhất phù hợp, ta có:

\[
E[XY]=E[X]E[Y].
\]

Vì vậy:

\[
\boxed{
X,Y\text{ độc lập}
\Longrightarrow
\operatorname{Cov}(X,Y)=0.
}
\]

Nếu phương sai hữu hạn, hệ quả này áp dụng trực tiếp.

### 7.1. Chiều ngược lại không đúng

Không tương quan không bảo đảm độc lập. Hiệp phương sai chỉ đo quan hệ tuyến tính trung bình, nên có thể bỏ sót một quan hệ phi tuyến hoàn toàn xác định.

Xét:

\[
P(X=-1)=P(X=0)=P(X=1)=\frac13
\]

và:

\[
Y=X^2.
\]

Khi đó:

\[
E[X]=\frac{-1+0+1}{3}=0,
\]

\[
E[Y]=\frac{1+0+1}{3}=\frac23.
\]

Mặt khác:

\[
E[XY]=E[X^3]
=\frac{-1+0+1}{3}=0.
\]

Do đó:

\[
\operatorname{Cov}(X,Y)
=0-\left(0\cdot\frac23\right)=0.
\]

Tuy nhiên, \(Y\) được xác định hoàn toàn từ \(X\). Chẳng hạn, nếu biết \(X=0\), chắc chắn \(Y=0\); nếu biết \(X=1\), chắc chắn \(Y=1\). Hai biến phụ thuộc rõ ràng.

### 7.2. Độc lập từng cặp và độc lập đồng thời

Với ba biến trở lên, độc lập từng cặp cũng không bảo đảm độc lập đồng thời.

Ví dụ, cho \(X,Y\) là hai bit Bernoulli công bằng và độc lập, rồi đặt:

\[
Z=X\oplus Y,
\]

trong đó \(\oplus\) là phép XOR.

Mỗi cặp trong \((X,Y),(X,Z),(Y,Z)\) độc lập từng cặp. Nhưng biết \(X,Y\) sẽ xác định chính xác \(Z\), nên bộ ba không độc lập đồng thời.

Điều này nhắc ta rằng:

- Độc lập từng cặp là một điều kiện cục bộ cho từng cặp biến.
- Độc lập đồng thời là điều kiện mạnh hơn cho toàn bộ bộ biến.
- Các công thức chỉ cần hiệp phương sai bằng 0 có thể dùng độc lập từng cặp; các kết luận cần độc lập toàn bộ phải kiểm tra điều kiện mạnh hơn.

## 8. Hệ số tương quan Pearson

Hiệp phương sai phụ thuộc đơn vị đo. Để chuẩn hóa, ta chia hiệp phương sai cho tích độ lệch chuẩn.

Nếu:

\[
\operatorname{Var}(X)>0,\qquad
\operatorname{Var}(Y)>0,
\]

hệ số tương quan Pearson là:

\[
\boxed{
\rho_{X,Y}
=
\frac{\operatorname{Cov}(X,Y)}
{\sigma_X\sigma_Y}
}
\]

trong đó:

\[
\sigma_X=\sqrt{\operatorname{Var}(X)},\qquad
\sigma_Y=\sqrt{\operatorname{Var}(Y)}.
\]

Hệ số tương quan không có đơn vị và nằm trong khoảng từ \(-1\) đến \(1\).

### 8.1. Vì sao tương quan nằm trong \([-1,1]\)?

Theo bất đẳng thức Cauchy–Schwarz:

\[
|E[UV]|^2\leq E[U^2]E[V^2].
\]

Chọn:

\[
U=X-E[X],\qquad V=Y-E[Y].
\]

Ta có:

\[
|E[UV]|^2
\leq
\operatorname{Var}(X)\operatorname{Var}(Y).
\]

Lấy căn hai vế:

\[
|\operatorname{Cov}(X,Y)|
\leq\sigma_X\sigma_Y.
\]

Chia cho \(\sigma_X\sigma_Y>0\):

\[
\boxed{-1\leq\rho_{X,Y}\leq1.}
\]

### 8.2. Diễn giải hệ số tương quan

- \(\rho\) gần \(+1\): quan hệ tuyến tính dương mạnh.
- \(\rho\) gần \(-1\): quan hệ tuyến tính âm mạnh.
- \(\rho\) gần \(0\): quan hệ tuyến tính yếu hoặc không rõ; vẫn có thể tồn tại phụ thuộc phi tuyến.
- \(\rho=+1\): có quan hệ tuyến tính dương hoàn hảo gần như chắc chắn.
- \(\rho=-1\): có quan hệ tuyến tính âm hoàn hảo gần như chắc chắn.

Không nên diễn giải hệ số tương quan như tỷ lệ phần trăm biến này được giải thích bởi biến kia. Nó là thước đo mức độ liên hệ tuyến tính đã chuẩn hóa.

### 8.3. Trường hợp tương quan không xác định

Nếu một biến có phương sai bằng 0, biến đó gần như chắc chắn là hằng số. Khi đó độ lệch chuẩn bằng 0 và mẫu số trong công thức tương quan bằng 0.

Vì vậy hệ số tương quan Pearson không xác định nếu một trong hai biến có phương sai bằng 0.

## 9. Quan hệ tuyến tính hoàn hảo

Theo điều kiện xảy ra đẳng thức trong bất đẳng thức Cauchy–Schwarz, nếu hai biến có phương sai dương thì:

\[
\rho_{X,Y}=1
\]

khi và chỉ khi tồn tại hằng số \(a>0,b\) sao cho:

\[
Y=aX+b
\]

gần như chắc chắn.

Tương tự:

\[
\rho_{X,Y}=-1
\]

khi và chỉ khi tồn tại \(a<0,b\) sao cho:

\[
Y=aX+b
\]

gần như chắc chắn.

Nếu \(|\rho|=1\), mọi điểm dữ liệu nằm trên một đường thẳng trong mặt phẳng \((X,Y)\), bỏ qua các tập kết quả có xác suất 0.

### 9.1. Ví dụ tương quan dương hoàn hảo

Cho:

\[
Y=3X+5.
\]

Nếu \(\operatorname{Var}(X)>0\), ta có:

\[
\operatorname{Cov}(X,Y)
=\operatorname{Cov}(X,3X+5)
=3\operatorname{Var}(X).
\]

Độ lệch chuẩn của \(Y\) là:

\[
\sigma_Y=3\sigma_X.
\]

Do đó:

\[
\rho_{X,Y}
=\frac{3\operatorname{Var}(X)}
{\sigma_X(3\sigma_X)}
=1.
\]

### 9.2. Ví dụ tương quan âm hoàn hảo

Cho:

\[
Y=-2X+7.
\]

Khi đó:

\[
\operatorname{Cov}(X,Y)=-2\operatorname{Var}(X)
\]

và:

\[
\sigma_Y=2\sigma_X.
\]

Suy ra:

\[
\rho_{X,Y}=-1.
\]

## 10. Tính chất của hệ số tương quan

### 10.1. Không thay đổi khi cộng hằng số

Với \(a,c\ne0\):

\[
\rho_{X+b,Y+d}=\rho_{X,Y}.
\]

Dịch chuyển gốc đo không ảnh hưởng đến tương quan.

### 10.2. Thay đổi dấu khi đổi chiều một biến

Với \(a,c\ne0\):

\[
\boxed{
\rho_{aX+b,cY+d}
=
\operatorname{sgn}(ac)\rho_{X,Y}.
}
\]

- Nhân cả hai biến với hệ số dương giữ nguyên tương quan.
- Nhân một biến với hệ số âm làm đổi dấu tương quan.
- Nhân cả hai biến với hệ số âm giữ nguyên dấu tương quan.

### 10.3. Không phụ thuộc đơn vị đo

Nếu đổi thời gian từ giây sang mili giây, biến được nhân với 1000. Độ lệch chuẩn cũng được nhân với 1000, nên hệ số tương quan không đổi.

Đây là ưu điểm so với hiệp phương sai, vốn thay đổi theo đơn vị đo.

### 10.4. Tương quan không đo mọi dạng quan hệ

Hệ số tương quan Pearson đo quan hệ tuyến tính. Một quan hệ cong có thể rất chặt nhưng hệ số tương quan bằng 0.

Ví dụ \(Y=X^2\) với \(X\) đối xứng quanh 0 là một trường hợp như vậy. Nếu muốn phát hiện dạng phụ thuộc phi tuyến, cần xem xét biểu đồ phân tán, kiểm định độc lập, thông tin tương hỗ hoặc các thước đo khác.

## 11. Hiệp phương sai có điều kiện và phân rã theo biến thứ ba

Đôi khi mối liên hệ giữa \(X,Y\) thay đổi theo một biến \(Z\), chẳng hạn nhóm người dùng, loại thiết bị hoặc trạng thái tải.

Hiệp phương sai có điều kiện được định nghĩa:

\[
\operatorname{Cov}(X,Y\mid Z)
=
E[(X-E[X\mid Z])(Y-E[Y\mid Z])\mid Z].
\]

Đây là một đại lượng ngẫu nhiên phụ thuộc vào giá trị của \(Z\).

Một công thức quan trọng là **định luật hiệp phương sai toàn phần**:

\[
\boxed{
\operatorname{Cov}(X,Y)
=
E[\operatorname{Cov}(X,Y\mid Z)]
+
\operatorname{Cov}(E[X\mid Z],E[Y\mid Z]).
}
\]

Công thức tách hiệp phương sai tổng thể thành hai phần:

1. Mức biến động chung trung bình bên trong từng nhóm được xác định bởi \(Z\).
2. Mối liên hệ giữa các kỳ vọng nhóm của \(X\) và \(Y\).

### 11.1. Ý nghĩa

Giả sử \(Z\) là loại máy chủ:

- Trong mỗi loại máy chủ, tải và độ trễ có thể gần như không tương quan.
- Nhưng các loại máy chủ có tải trung bình cao cũng có thể có độ trễ trung bình cao.

Khi gộp dữ liệu của mọi loại máy chủ, hiệp phương sai tổng thể có thể dương dù hiệp phương sai bên trong từng nhóm gần 0.

Ngược lại, xu hướng trong từng nhóm có thể bị che khuất khi gộp nhóm. Vì vậy, khi phân tích dữ liệu, cần xem xét các biến phân nhóm và biến gây nhiễu.

### 11.2. Liên hệ với quan hệ nhân quả

Nếu hai biến tương quan, có thể tồn tại một biến thứ ba ảnh hưởng đến cả hai. Ví dụ, giờ cao điểm có thể đồng thời làm tăng số yêu cầu và độ trễ.

Quan sát thấy tải và độ trễ tăng cùng nhau không đủ để kết luận tăng tải là nguyên nhân duy nhất làm tăng độ trễ. Muốn lập luận nhân quả, cần thiết kế thí nghiệm, mô hình nhân quả hoặc giả định bổ sung.

## 12. Ma trận hiệp phương sai

Với vector biến ngẫu nhiên:

\[
\mathbf{X}=
\begin{bmatrix}
X_1\\X_2\\\vdots\\X_n
\end{bmatrix},
\]

đặt vector kỳ vọng:

\[
\boldsymbol{\mu}=E[\mathbf{X}].
\]

**Ma trận hiệp phương sai** là:

\[
\boxed{
\Sigma
=
E[(\mathbf{X}-\boldsymbol{\mu})
(\mathbf{X}-\boldsymbol{\mu})^T].
}
\]

Phần tử ở hàng \(i\), cột \(j\) là:

\[
\Sigma_{ij}=\operatorname{Cov}(X_i,X_j).
\]

Các phần tử đường chéo là phương sai:

\[
\Sigma_{ii}=\operatorname{Var}(X_i).
\]

Do tính đối xứng của hiệp phương sai:

\[
\Sigma_{ij}=\Sigma_{ji},
\]

nên \(\Sigma\) là ma trận đối xứng.

### 12.1. Ma trận hiệp phương sai luôn nửa xác định dương

Với mọi vector hằng số \(\mathbf{a}\):

\[
\begin{aligned}
\mathbf{a}^T\Sigma\mathbf{a}
&=
E[\mathbf{a}^T(\mathbf{X}-\boldsymbol{\mu})
(\mathbf{X}-\boldsymbol{\mu})^T\mathbf{a}]\\
&=
E[(\mathbf{a}^T(\mathbf{X}-\boldsymbol{\mu}))^2]\\
&=
\operatorname{Var}(\mathbf{a}^T\mathbf{X})\\
&\geq0.
\end{aligned}
\]

Vì vậy:

\[
\boxed{\mathbf{a}^T\Sigma\mathbf{a}\geq0}
\]

với mọi \(\mathbf{a}\). Ta nói \(\Sigma\) là ma trận nửa xác định dương.

Tính chất này là một kiểm tra toán học hữu ích: một ma trận được tuyên bố là ma trận hiệp phương sai hợp lệ phải đối xứng và nửa xác định dương.

### 12.2. Ma trận tương quan

Nếu mọi biến có phương sai dương, ta có thể chuẩn hóa từng phần tử:

\[
R_{ij}
=
\frac{\operatorname{Cov}(X_i,X_j)}
{\sigma_i\sigma_j}.
\]

Ma trận \(R\) gọi là **ma trận tương quan**. Các phần tử trên đường chéo đều bằng 1, còn các phần tử ngoài đường chéo nằm trong \([-1,1]\).

Ma trận tương quan thuận tiện để so sánh mối liên hệ giữa các biến có đơn vị đo khác nhau.

## 13. Hiệp phương sai và tương quan mẫu

Trong thực tế, ta thường không biết phân phối tổng thể mà chỉ có dữ liệu quan sát:

\[
(x_1,y_1),\ldots,(x_n,y_n).
\]

Trung bình mẫu:

\[
\bar{x}=\frac1n\sum_{i=1}^{n}x_i,\qquad
\bar{y}=\frac1n\sum_{i=1}^{n}y_i.
\]

**Hiệp phương sai mẫu** thường dùng ước lượng không chệch:

\[
\boxed{
s_{XY}
=
\frac1{n-1}
\sum_{i=1}^{n}(x_i-\bar{x})(y_i-\bar{y}).
}
\]

Mẫu số \(n-1\) xuất hiện vì trung bình tổng thể được thay bằng trung bình mẫu đã ước lượng từ cùng dữ liệu. Với các cặp quan sát độc lập cùng phân phối và moment bậc hai hữu hạn, đây là ước lượng không chệch của hiệp phương sai tổng thể.

Độ lệch chuẩn mẫu:

\[
s_X=
\sqrt{\frac1{n-1}\sum_i(x_i-\bar{x})^2},
\]

\[
s_Y=
\sqrt{\frac1{n-1}\sum_i(y_i-\bar{y})^2}.
\]

Hệ số tương quan mẫu Pearson:

\[
\boxed{
r_{XY}=\frac{s_{XY}}{s_Xs_Y}.
}
\]

Nếu một trong hai biến mẫu không biến động, hệ số tương quan mẫu không xác định.

### 13.1. Ví dụ tính từ ba cặp dữ liệu

Cho dữ liệu:

\[
(1,2),\quad(2,4),\quad(3,3).
\]

Ta có:

\[
\bar{x}=\frac{1+2+3}{3}=2,
\]

\[
\bar{y}=\frac{2+4+3}{3}=3.
\]

Bảng độ lệch:

| Quan sát | \(x_i-\bar{x}\) | \(y_i-\bar{y}\) | Tích |
|---:|---:|---:|---:|
| 1 | -1 | -1 | 1 |
| 2 | 0 | 1 | 0 |
| 3 | 1 | 0 | 0 |

Tổng tích độ lệch là 1, nên:

\[
s_{XY}=\frac{1}{3-1}=0.5.
\]

Ta cũng có:

\[
s_X=\sqrt{\frac{1+0+1}{2}}=1,
\]

\[
s_Y=\sqrt{\frac{1+1+0}{2}}=1.
\]

Do đó:

\[
r_{XY}=\frac{0.5}{1\cdot1}=0.5.
\]

Dữ liệu mẫu thể hiện mối liên hệ tuyến tính dương ở mức vừa phải theo thang Pearson. Với chỉ ba quan sát, kết quả có độ bất định lớn và không đủ để khẳng định quan hệ trong tổng thể.

### 13.2. Cài đặt Python

~~~python
from math import sqrt


def sample_covariance(xs, ys):
    if len(xs) != len(ys):
        raise ValueError("xs and ys must have equal length")
    if len(xs) < 2:
        raise ValueError("at least two observations are required")

    n = len(xs)
    mean_x = sum(xs) / n
    mean_y = sum(ys) / n

    return sum(
        (x - mean_x) * (y - mean_y)
        for x, y in zip(xs, ys)
    ) / (n - 1)


def sample_correlation(xs, ys):
    cov = sample_covariance(xs, ys)
    n = len(xs)

    mean_x = sum(xs) / n
    mean_y = sum(ys) / n

    var_x = sum((x - mean_x) ** 2 for x in xs) / (n - 1)
    var_y = sum((y - mean_y) ** 2 for y in ys) / (n - 1)

    if var_x == 0 or var_y == 0:
        raise ValueError("correlation is undefined for a constant sample")

    return cov / sqrt(var_x * var_y)


xs = [1, 2, 3]
ys = [2, 4, 3]

print(sample_covariance(xs, ys))  # 0.5
print(sample_correlation(xs, ys))  # 0.5
~~~

Đoạn mã dùng mẫu số \(n-1\) cho cả hiệp phương sai và phương sai mẫu. Vì vậy hệ số tương quan được chuẩn hóa nhất quán.

## 14. Khi nào dùng hiệp phương sai, khi nào dùng tương quan?

| Tiêu chí | Hiệp phương sai | Tương quan Pearson |
|---|---|---|
| Ý nghĩa | Chiều hướng biến động chung tuyến tính | Chiều hướng và mức độ liên hệ tuyến tính đã chuẩn hóa |
| Miền giá trị | Không bị chặn bởi một khoảng cố định | \([-1,1]\) |
| Đơn vị | Tích đơn vị của hai biến | Không có đơn vị |
| Phụ thuộc thang đo | Có | Không, với phép đổi đơn vị tuyến tính |
| Bằng 0 | Không có hiệp phương sai tuyến tính | Không có tương quan tuyến tính |
| Độc lập | Độc lập suy ra hiệp phương sai 0 khi moment phù hợp | Độc lập suy ra tương quan 0 nếu phương sai hữu hạn, dương |
| Chiều ngược | Không đúng tổng quát | Không đúng tổng quát |

Dùng hiệp phương sai khi cần xây dựng phương sai của tổng, phân tích biến động chung theo đơn vị gốc hoặc lập ma trận hiệp phương sai.

Dùng tương quan khi cần so sánh cường độ liên hệ tuyến tính giữa các cặp biến có thang đo khác nhau.

Không dùng riêng một trong hai đại lượng để kết luận độc lập hoặc quan hệ nhân quả.

## 15. Những lỗi thường gặp

**Nhầm hiệp phương sai với phương sai.** Phương sai đo biến động của một biến; hiệp phương sai đo biến động chung của hai biến. Phương sai luôn không âm, hiệp phương sai có thể âm.

**Quên trừ tích hai kỳ vọng.** Công thức rút gọn là \(E[XY]-E[X]E[Y]\), không phải chỉ \(E[XY]\).

**Cho rằng hiệp phương sai dương nghĩa là mọi cặp giá trị đều tăng cùng nhau.** Hiệp phương sai chỉ phản ánh xu hướng trung bình của tích độ lệch, không yêu cầu mọi quan sát cùng chiều.

**So sánh độ lớn hiệp phương sai giữa các đơn vị khác nhau.** Giá trị phụ thuộc thang đo. Muốn chuẩn hóa, dùng hệ số tương quan.

**Cho rằng hiệp phương sai bằng 0 đồng nghĩa độc lập.** Quan hệ phi tuyến vẫn có thể tồn tại, như \(Y=X^2\) với \(X\) đối xứng quanh 0.

**Cho rằng độc lập từng cặp đồng nghĩa độc lập đồng thời.** Với từ ba biến trở lên, hai khái niệm khác nhau.

**Quên số hạng hiệp phương sai khi tính phương sai tổng.** Công thức phương sai của \(X+Y\) có thêm \(2\operatorname{Cov}(X,Y)\).

**Dùng hệ số tương quan khi một biến không biến động.** Nếu phương sai một biến bằng 0, mẫu số bằng 0 và tương quan không xác định.

**Diễn giải \(\rho=0.8\) là quan hệ nhân quả 80%.** Hệ số Pearson không phải tỷ lệ nhân quả hay tỷ lệ phần trăm tác động.

**Kết luận quan hệ nhân quả từ dữ liệu quan sát.** Một biến thứ ba có thể ảnh hưởng đến cả hai biến đang xét.

**Bỏ qua ngoại lệ và dạng quan hệ phi tuyến.** Một vài quan sát cực đoan có thể làm thay đổi mạnh tương quan Pearson; một quan hệ cong có thể có tương quan gần 0. Nên kiểm tra biểu đồ phân tán và bối cảnh dữ liệu.

**Nhầm hiệp phương sai tổng thể với hiệp phương sai mẫu.** Tổng thể dùng kỳ vọng; ước lượng mẫu không chệch thường chia cho \(n-1\), không phải \(n\).

## 16. Bài tập tự kiểm tra

**Bài 1 — Định nghĩa.** Viết định nghĩa hiệp phương sai của \(X,Y\) theo kỳ vọng của tích độ lệch và theo \(E[XY]\).

**Bài 2 — Tính hiệp phương sai.** Cho \(E[X]=2\), \(E[Y]=3\), \(E[XY]=8\). Tính \(\operatorname{Cov}(X,Y)\).

**Bài 3 — Dấu.** Nếu \(\operatorname{Cov}(X,Y)<0\), hãy diễn giải xu hướng biến động chung theo nghĩa tuyến tính.

**Bài 4 — Biến đổi tuyến tính.** Biết \(\operatorname{Cov}(X,Y)=4\). Tính \(\operatorname{Cov}(2X+3,-Y+5)\).

**Bài 5 — Phương sai tổng.** Cho \(\operatorname{Var}(X)=4\), \(\operatorname{Var}(Y)=9\), \(\operatorname{Cov}(X,Y)=2\). Tính \(\operatorname{Var}(X+Y)\) và \(\operatorname{Var}(X-Y)\).

**Bài 6 — Độc lập.** Nếu \(X,Y\) độc lập và có moment bậc hai hữu hạn, hiệp phương sai bằng bao nhiêu? Vì sao?

**Bài 7 — Phụ thuộc nhưng không tương quan.** Cho \(X\) nhận đều các giá trị \(-1,0,1\), \(Y=X^2\). Tính hiệp phương sai và giải thích vì sao hai biến vẫn phụ thuộc.

**Bài 8 — Tương quan.** Cho \(\operatorname{Cov}(X,Y)=6\), \(\sigma_X=2\), \(\sigma_Y=5\). Tính hệ số tương quan Pearson.

**Bài 9 — Tương quan hoàn hảo.** Nếu \(Y=-3X+4\) và \(\operatorname{Var}(X)>0\), hệ số tương quan bằng bao nhiêu?

**Bài 10 — Độc lập từng cặp.** Giải thích bằng ví dụ XOR vì sao ba biến có thể độc lập từng cặp nhưng không độc lập đồng thời.

**Bài 11 — Hiệp phương sai mẫu.** Với các cặp dữ liệu \((1,2),(2,4),(3,3)\), tính hiệp phương sai mẫu dùng mẫu số \(n-1\).

**Bài 12 — Diễn giải.** Một hệ thống ghi nhận tải và độ trễ có tương quan dương. Nêu hai lý do khiến kết quả này chưa đủ chứng minh tải cao gây ra độ trễ cao.

**Đáp án gợi ý:**

1. \(\operatorname{Cov}(X,Y)=E[(X-E[X])(Y-E[Y])]=E[XY]-E[X]E[Y]\).
2. \(8-(2)(3)=2\).
3. Hai biến có xu hướng biến động ngược chiều quanh kỳ vọng, xét theo quan hệ tuyến tính trung bình.
4. \(2\cdot(-1)\cdot4=-8\).
5. \(\operatorname{Var}(X+Y)=4+9+4=17\); \(\operatorname{Var}(X-Y)=4+9-4=9\).
6. Bằng 0 vì độc lập cho \(E[XY]=E[X]E[Y]\).
7. \(E[X]=0\), \(E[Y]=2/3\), \(E[XY]=E[X^3]=0\), nên hiệp phương sai bằng 0. Nhưng \(Y\) được xác định hoàn toàn bởi \(X\).
8. \(\rho=6/(2\cdot5)=0.6\).
9. \(\rho=-1\), vì quan hệ tuyến tính có hệ số góc âm và không suy biến.
10. Cho \(X,Y\) là hai bit công bằng độc lập và \(Z=X\oplus Y\). Mỗi cặp độc lập, nhưng biết \(X,Y\) xác định \(Z\), nên bộ ba phụ thuộc.
11. Trung bình mẫu là \(\bar{x}=2,\bar{y}=3\); tổng tích độ lệch bằng 1, nên \(s_{XY}=1/(3-1)=0.5\).
12. Có thể có biến thứ ba như giờ cao điểm ảnh hưởng cả tải và độ trễ; hoặc dữ liệu quan sát không kiểm soát các yếu tố về cấu hình, tài nguyên và định tuyến.

## 17. Kết luận học tập

Hiệp phương sai đo mức độ hai biến ngẫu nhiên cùng biến động quanh kỳ vọng:

\[
\operatorname{Cov}(X,Y)
=E[XY]-E[X]E[Y].
\]

Dấu của hiệp phương sai thể hiện xu hướng tuyến tính cùng chiều hoặc ngược chiều. Hiệp phương sai cũng là thành phần cần thiết khi tính phương sai của tổng các biến phụ thuộc:

\[
\operatorname{Var}(X+Y)
=
\operatorname{Var}(X)+\operatorname{Var}(Y)
+2\operatorname{Cov}(X,Y).
\]

Hệ số tương quan Pearson chuẩn hóa hiệp phương sai:

\[
\rho_{X,Y}
=
\frac{\operatorname{Cov}(X,Y)}{\sigma_X\sigma_Y},
\]

và luôn thuộc \([-1,1]\) khi hai phương sai dương. Độc lập suy ra không tương quan nếu các moment cần thiết tồn tại, nhưng không tương quan không suy ra độc lập. Các quan hệ phi tuyến, biến ẩn và cách phân nhóm dữ liệu có thể tạo ra những kết quả mà chỉ một hệ số tương quan không thể mô tả đầy đủ.

Trong khoa học máy tính, hiệp phương sai và tương quan hỗ trợ phân tích tải, độ trễ, lỗi, tài nguyên và biến động của các thành phần trong cùng hệ thống. Khi diễn giải, cần nêu rõ thang đo, giả định phân phối, cấu trúc phụ thuộc và giới hạn giữa tương quan với quan hệ nhân quả.
