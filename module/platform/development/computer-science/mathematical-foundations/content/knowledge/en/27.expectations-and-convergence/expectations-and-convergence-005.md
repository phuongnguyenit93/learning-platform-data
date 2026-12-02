# Hiệp phương sai, tương quan và sự phụ thuộc

Hai yêu cầu có thể cùng chậm vào giờ cao điểm. Hai bộ đếm có thể biến động ngược chiều vì phải chia sẻ một tổng cố định. Khi cộng chi phí hoặc lấy trung bình nhiều quan sát, những mối liên hệ này ảnh hưởng trực tiếp đến độ dao động của kết quả.

**Hiệp phương sai** đo cách hai biến lệch khỏi trung bình cùng nhau. **Tương quan Pearson** chuẩn hóa đại lượng đó thành một số trong \([-1,1]\). Chúng mô tả một khía cạnh của sự phụ thuộc, nhưng không thay thế được toàn bộ phân bố chung và không tự chứng minh quan hệ nhân quả.

Trong chương **Kỳ vọng và hội tụ**, bài học này xây dựng công thức, giải thích điều kiện xác định và dùng hiệp phương sai để phân tích tổng, hiệu và trung bình. Các phản ví dụ giúp tránh suy luận sai từ tương quan bằng 0 hoặc từ những quan sát được gộp chung.

## 1. Trung bình riêng lẻ chưa mô tả cách hai biến cùng biến động

Giả sử hai biến \(X,Y\) đều nhận -1 và 1, mỗi giá trị có xác suất \(1/2\). Cả hai đều có trung bình 0 và phương sai 1.

Nhưng có ít nhất ba cách tạo phân bố chung khác nhau:

1. \(Y=X\): hai biến luôn cùng dấu.
2. \(Y=-X\): hai biến luôn trái dấu.
3. \(X,Y\) độc lập: bốn cặp dấu đồng khả năng.

Phân bố riêng lẻ của mỗi biến giống nhau trong cả ba mô hình. Tuy nhiên, tổng \(X+Y\) khác nhau:

- Trường hợp 1: tổng nhận -2 hoặc 2.
- Trường hợp 2: tổng luôn bằng 0.
- Trường hợp 3: tổng nhận -2, 0 hoặc 2.

Muốn tính độ dao động của tổng, ta phải biết các biến cùng xuất hiện ra sao. Hiệp phương sai ghi lại một phần thông tin chung đó.

## 2. Định nghĩa và điều kiện tồn tại

Trong bài, giả sử:

\[
\mathbb E[X^2]<\infty,
\qquad
\mathbb E[Y^2]<\infty.
\]

Điều này bảo đảm trung bình, phương sai và các tích cần dùng đều hữu hạn. Đặt:

\[
\mu_X=\mathbb E[X],\qquad \mu_Y=\mathbb E[Y].
\]

**Hiệp phương sai** của \(X,Y\) là:

\[
\boxed{
\operatorname{Cov}(X,Y)
=\mathbb E[(X-\mu_X)(Y-\mu_Y)].
}
\]

Ta xét hai độ lệch có dấu rồi lấy trung bình tích của chúng:

- Cùng cao hơn hoặc cùng thấp hơn trung bình: tích dương.
- Một biến cao hơn, biến kia thấp hơn trung bình: tích âm.
- Một độ lệch bằng 0: tích bằng 0.

Hiệp phương sai cộng gộp những đóng góp này theo xác suất của chúng.

### 2.1. Công thức tính tương đương

Khai triển và dùng tính tuyến tính của kỳ vọng:

\[
\begin{aligned}
\operatorname{Cov}(X,Y)
&=\mathbb E[XY]-\mu_X\mathbb E[Y]
-\mu_Y\mathbb E[X]+\mu_X\mu_Y\\
&=\mathbb E[XY]-\mathbb E[X]\mathbb E[Y].
\end{aligned}
\]

Vì thế:

\[
\boxed{\operatorname{Cov}(X,Y)=\mathbb E[XY]-\mathbb E[X]\mathbb E[Y].}
\]

Đây thường là cách tính thuận tiện từ một bảng phân bố chung. Trong mô hình rời rạc:

\[
\mathbb E[XY]=\sum_x\sum_yxyP(X=x,Y=y).
\]

Phải dùng xác suất **chung** của từng cặp. Không thay nó bằng tích các xác suất biên nếu chưa có độc lập.

### 2.2. Khi điều kiện moment không thỏa

Không phải mọi biến ngẫu nhiên đều có phương sai hữu hạn. Nếu các moment cần thiết không tồn tại, các biểu thức như \(\infty-\infty\) không định nghĩa được hiệp phương sai bằng công thức trên.

Điều kiện moment bậc hai hữu hạn là một giả thiết đủ rõ ràng cho toàn bộ công thức trong bài. Nó cần được kiểm tra trong các mô hình có đuôi rất nặng, thay vì mặc nhiên áp dụng vì dữ liệu quan sát hữu hạn.

## 3. Một ví dụ tính đầy đủ

Cho \(X\) và \(E\) độc lập, mỗi biến nhận -1 hoặc 1 với xác suất bằng nhau. Đặt:

\[
Y=2X+E.
\]

Bảng phân bố chung có thể viết:

| \(X\) | \(E\) | \(Y\) | Xác suất |
|---:|---:|---:|---:|
| -1 | -1 | -3 | \(1/4\) |
| -1 | 1 | -1 | \(1/4\) |
| 1 | -1 | 1 | \(1/4\) |
| 1 | 1 | 3 | \(1/4\) |

Tính trung bình:

\[
\mathbb E[X]=0,
\qquad
\mathbb E[Y]=\frac{-3-1+1+3}{4}=0.
\]

Tính moment bậc hai:

\[
\operatorname{Var}(X)=\mathbb E[X^2]=1,
\]

\[
\operatorname{Var}(Y)=\mathbb E[Y^2]
=\frac{9+1+1+9}{4}=5.
\]

Tính tích:

\[
\mathbb E[XY]=\frac{3+1+1+3}{4}=2.
\]

Vậy:

\[
\boxed{\operatorname{Cov}(X,Y)=2.}
\]

Giá trị dương phù hợp với cơ chế: \(Y\) có thành phần \(2X\), khiến nó có xu hướng cùng dấu với \(X\), bên cạnh phần biến động \(E\).

Không nên diễn giải “hiệp phương sai bằng 2” là một xác suất hay một tỷ lệ phần trăm. Nó có đơn vị là tích đơn vị của hai biến.

## 4. Các tính chất đại số

Với các hệ số thực cố định và các moment hữu hạn phù hợp:

### 4.1. Đối xứng và tự hiệp phương sai

\[
\operatorname{Cov}(X,Y)=\operatorname{Cov}(Y,X),
\]

\[
\boxed{\operatorname{Cov}(X,X)=\operatorname{Var}(X).}
\]

Phương sai là trường hợp hai đối số cùng một biến.

### 4.2. Cộng hằng số không làm đổi hiệp phương sai

\[
\operatorname{Cov}(X+b,Y+d)=\operatorname{Cov}(X,Y).
\]

Dịch toàn bộ giá trị và trung bình cùng một lượng không thay đổi các độ lệch quanh trung bình.

Một biến hằng có hiệp phương sai bằng 0 với mọi biến khác.

### 4.3. Đổi thang và tính song tuyến tính

\[
\boxed{
\operatorname{Cov}(aX+b,cY+d)=ac\operatorname{Cov}(X,Y).
}
\]

Ngoài ra:

\[
\operatorname{Cov}(X+Z,Y)
=\operatorname{Cov}(X,Y)+\operatorname{Cov}(Z,Y).
\]

Từ đó, với các tổ hợp tuyến tính:

\[
\operatorname{Cov}\left(\sum_i a_iX_i,\sum_j b_jY_j\right)
=\sum_i\sum_j a_ib_j\operatorname{Cov}(X_i,Y_j).
\]

Các công thức này không yêu cầu độc lập. Chúng chỉ dùng định nghĩa và tính tuyến tính của kỳ vọng.

### 4.4. Hiệp phương sai phụ thuộc đơn vị

Nếu \(X,Y\) đều tính bằng mili giây, hiệp phương sai có đơn vị \(\text{ms}^2\). Đổi cả hai sang giây làm hiệp phương sai chia cho \(1000^2\).

Vì vậy, không so sánh độ lớn hiệp phương sai của những cặp dùng thang đo khác nhau mà bỏ qua đơn vị. Nhu cầu chuẩn hóa dẫn đến hệ số tương quan.

## 5. Tương quan Pearson: chuẩn hóa độ biến động chung

Nếu:

\[
0<\operatorname{Var}(X)<\infty,
\qquad
0<\operatorname{Var}(Y)<\infty,
\]

đặt \(\sigma_X=\operatorname{SD}(X)\), \(\sigma_Y=\operatorname{SD}(Y)\). **Hệ số tương quan Pearson** là:

\[
\boxed{
\rho_{X,Y}=\operatorname{Corr}(X,Y)
=\frac{\operatorname{Cov}(X,Y)}{\sigma_X\sigma_Y}.
}
\]

Nó không có đơn vị. Nếu chuẩn hóa hai biến:

\[
Z_X=\frac{X-\mu_X}{\sigma_X},
\qquad
Z_Y=\frac{Y-\mu_Y}{\sigma_Y},
\]

thì:

\[
\rho_{X,Y}=\mathbb E[Z_XZ_Y].
\]

Tương quan là trung bình tích của hai độ lệch đã đưa về cùng thang độ lệch chuẩn.

Trong ví dụ ở trên:

\[
\rho_{X,Y}=\frac2{\sqrt1\sqrt5}=\frac2{\sqrt5}\approx0{,}8944.
\]

### 5.1. Vì sao tương quan nằm trong \([-1,1]\)?

Bất đẳng thức Cauchy–Schwarz cho các biến đã trừ trung bình:

\[
|\mathbb E[(X-\mu_X)(Y-\mu_Y)]|
\le\sqrt{\mathbb E[(X-\mu_X)^2]\mathbb E[(Y-\mu_Y)^2]}.
\]

Tức là:

\[
|\operatorname{Cov}(X,Y)|\le\sigma_X\sigma_Y.
\]

Chia cho mẫu số dương:

\[
\boxed{-1\le\rho_{X,Y}\le1.}
\]

### 5.2. Khi nào đạt đúng 1 hoặc -1?

Với phương sai hữu hạn dương:

\[
|\rho_{X,Y}|=1
\]

khi và chỉ khi tồn tại \(a\ne0,b\) sao cho:

\[
Y=aX+b
\]

với xác suất 1. Dấu của \(\rho\) là dấu của \(a\).

Đây là quan hệ affine chính xác gần như chắc chắn. Một quan hệ hàm phi tuyến hoàn toàn xác định không nhất thiết có tương quan bằng 1 hoặc -1.

### 5.3. Biến hằng: hiệp phương sai bằng 0 nhưng tương quan không xác định

Nếu \(X\) hằng với xác suất 1, \(\sigma_X=0\). Khi đó:

\[
\operatorname{Cov}(X,Y)=0,
\]

nhưng công thức tương quan chia cho 0 nên chưa được xác định. Không gán tương quan mặc định bằng 0 rồi coi đó là một phép tính hợp lệ.

## 6. Hiệp phương sai và phương sai của tổng, hiệu

Khai triển bình phương của tổng độ lệch:

\[
\boxed{
\operatorname{Var}(X+Y)
=\operatorname{Var}(X)+\operatorname{Var}(Y)
+2\operatorname{Cov}(X,Y).
}
\]

Tương tự:

\[
\boxed{
\operatorname{Var}(X-Y)
=\operatorname{Var}(X)+\operatorname{Var}(Y)
-2\operatorname{Cov}(X,Y).
}
\]

Hiệp phương sai dương làm tổng dao động mạnh hơn nhưng làm hiệu dao động ít hơn, so với trường hợp có cùng hai phương sai và hiệp phương sai bằng 0.

### Ví dụ hai giai đoạn xử lý

Giả sử thời gian \(A,B\) có:

\[
\operatorname{Var}(A)=4\text{ ms}^2,
\quad
\operatorname{Var}(B)=9\text{ ms}^2,
\]

\[
\operatorname{Cov}(A,B)=3\text{ ms}^2.
\]

Tương quan là:

\[
\rho_{A,B}=\frac3{2\cdot3}=0{,}5.
\]

Tổng thời gian có phương sai:

\[
4+9+2\cdot3=19\text{ ms}^2.
\]

Nếu bỏ hạng hiệp phương sai, ta sẽ báo 13 và đánh giá thấp độ dao động của tổng.

Hiệu thời gian có phương sai:

\[
4+9-2\cdot3=7\text{ ms}^2.
\]

Điều này hữu ích khi so sánh hai phép đo cùng chịu một yếu tố nền: phần biến động chung có thể triệt tiêu một phần trong hiệu. Cần phân tích cơ chế ghép cặp đo để kết luận đúng mức triệt tiêu.

## 7. Độc lập suy ra không tương quan, chiều ngược lại sai

Nếu \(X,Y\) độc lập và có moment bậc hai hữu hạn, thì:

\[
\mathbb E[XY]=\mathbb E[X]\mathbb E[Y].
\]

Do đó:

\[
\boxed{X,Y\text{ độc lập}\implies\operatorname{Cov}(X,Y)=0.}
\]

Nếu cả hai phương sai dương, tương quan cũng bằng 0.

Nhưng hiệp phương sai hoặc tương quan bằng 0 không đủ để kết luận độc lập. Chúng chỉ kiểm tra trung bình tích của hai độ lệch, trong khi độc lập là một yêu cầu cho toàn bộ các biến cố về hai biến.

### 7.1. Phản ví dụ phi tuyến

Cho \(X\) nhận -1, 0, 1 với xác suất bằng nhau, và:

\[
Y=X^2.
\]

Bảng chung:

| \(X\) | \(Y\) | Xác suất |
|---:|---:|---:|
| -1 | 1 | \(1/3\) |
| 0 | 0 | \(1/3\) |
| 1 | 1 | \(1/3\) |

Ta có:

\[
\mathbb E[X]=0,
\quad
\mathbb E[Y]=\frac23,
\quad
\mathbb E[XY]=\mathbb E[X^3]=0.
\]

Vì vậy:

\[
\operatorname{Cov}(X,Y)=0.
\]

Cả hai phương sai đều dương:

\[
\operatorname{Var}(X)=\frac23,
\qquad
\operatorname{Var}(Y)=\frac29,
\]

nên \(\rho_{X,Y}=0\).

Dù vậy, biết \(X\) là xác định hoàn toàn \(Y\). Chẳng hạn:

\[
P(Y=0\mid X=0)=1
\ne P(Y=0)=\frac13.
\]

Hai biến phụ thuộc. Các đóng góp dương và âm vào hiệp phương sai triệt tiêu nhau, che mất quan hệ bình phương.

### 7.2. Tương quan lớn không có nghĩa ít ngoại lệ ở mọi ngưỡng

Tương quan tóm tắt toàn bộ phân bố bằng một số. Nó không trực tiếp cho biết xác suất \(Y\) vượt một ngưỡng khi \(X\) vượt một ngưỡng khác, hoặc xác suất hai sự cố cùng xảy ra.

Muốn trả lời những câu hỏi đó, cần phân bố chung, xác suất có điều kiện hoặc một mô hình bổ sung. Không thay một hệ số tương quan bằng một tỷ lệ lỗi chung.

## 8. Đổi đơn vị và đảo chiều thang đo

Với \(a,c\ne0\) và các phương sai dương:

\[
\boxed{
\operatorname{Corr}(aX+b,cY+d)
=\operatorname{sign}(ac)\operatorname{Corr}(X,Y).
}
\]

Hệ quả:

- Cộng hằng số không làm đổi tương quan.
- Đổi đơn vị bằng hệ số dương không làm đổi tương quan.
- Nhân đúng một biến với hệ số âm đảo dấu tương quan.
- Nhân cả hai biến với hệ số âm giữ dấu tương quan.

Ví dụ, thời gian theo giây và theo mili giây có tương quan 1 khi thời gian không hằng. Nhưng thời gian và một điểm số được định nghĩa bằng “hằng số trừ thời gian” có tương quan -1.

Nếu một hệ số bằng 0, biến mới là hằng và tương quan chưa được xác định bằng công thức chuẩn.

Không có một ngưỡng tuyệt đối áp dụng cho mọi ngữ cảnh để gọi tương quan là mạnh hay yếu. Mức hữu ích của nó phụ thuộc câu hỏi, độ nhiễu, miền giá trị và chi phí sai số.

## 9. Điều kiện hóa và gộp nhóm có thể đổi hiệp phương sai

Một yếu tố chung có thể tạo mối liên hệ giữa hai biến, dù trong từng nhóm chúng không có liên hệ đó.

### 9.1. Ví dụ tải nhẹ và tải nặng

Một hệ thống có hai chế độ, mỗi chế độ xác suất \(1/2\). \(X,Y\) là chỉ báo hai yêu cầu bị chậm. Trong mỗi chế độ, giả sử chúng độc lập có điều kiện:

- Tải nhẹ: mỗi yêu cầu chậm với xác suất \(0{,}1\).
- Tải nặng: mỗi yêu cầu chậm với xác suất \(0{,}9\).

Trong từng chế độ, hiệp phương sai có điều kiện bằng 0. Nhưng khi gộp:

\[
\mathbb E[X]=\mathbb E[Y]=0{,}5,
\]

\[
\mathbb E[XY]=\frac12(0{,}1^2)+\frac12(0{,}9^2)=0{,}41.
\]

Do đó:

\[
\operatorname{Cov}(X,Y)=0{,}41-0{,}25=0{,}16.
\]

Mỗi biến có phương sai \(0{,}25\), nên tương quan bằng \(0{,}64\).

Biết một yêu cầu chậm cung cấp thông tin về chế độ tải; điều đó làm thay đổi đánh giá về yêu cầu kia. Gộp những nhóm có trung bình cùng tăng có thể tạo hiệp phương sai dương.

### 9.2. Công thức hiệp phương sai toàn phần

Nếu \(Z\) biểu diễn nhóm hoặc trạng thái, với các moment hữu hạn phù hợp:

\[
\boxed{
\operatorname{Cov}(X,Y)
=\mathbb E[\operatorname{Cov}(X,Y\mid Z)]
+\operatorname{Cov}(\mathbb E[X\mid Z],\mathbb E[Y\mid Z]).
}
\]

Trong mô hình \(Z\) rời rạc, hạng đầu là trung bình có trọng số của các hiệp phương sai trong từng nhóm. Hạng sau đo quan hệ giữa các trung bình nhóm.

Có thể suy ra từ:

\[
\mathbb E[XY\mid Z]
=\operatorname{Cov}(X,Y\mid Z)
+\mathbb E[X\mid Z]\mathbb E[Y\mid Z],
\]

rồi lấy kỳ vọng và trừ \(\mathbb E[X]\mathbb E[Y]\).

Trong ví dụ tải, hạng đầu bằng 0, còn hạng thứ hai bằng 0,16. Công thức giúp tách nguồn biến động chung trong nhóm và giữa các nhóm.

### 9.3. Chọn nhóm cũng có thể tạo phụ thuộc

Hai bit \(X,Y\) độc lập cân bằng có tương quan 0. Nhưng nếu chỉ giữ các kết quả thỏa \(X=Y\), ta chỉ còn \(00\) và \(11\), mỗi kết quả xác suất \(1/2\) trong nhóm được chọn. Khi đó tương quan có điều kiện bằng 1.

Vì thế, tính tương quan trong toàn bộ dữ liệu, trong từng nhóm hoặc sau một bước chọn là những câu hỏi khác nhau. Cần ghi rõ quần thể tham chiếu.

## 10. Trung bình nhiều quan sát và tác động của phụ thuộc

Với \(X_1,\ldots,X_n\) có moment bậc hai hữu hạn:

\[
\overline X_n=\frac1n\sum_{i=1}^{n}X_i.
\]

Phương sai của trung bình là:

\[
\boxed{
\operatorname{Var}(\overline X_n)
=\frac1{n^2}
\left(\sum_i\operatorname{Var}(X_i)
+2\sum_{i<j}\operatorname{Cov}(X_i,X_j)\right).
}
\]

Nếu các biến có cùng phương sai \(\sigma^2\) và không tương quan từng đôi:

\[
\operatorname{Var}(\overline X_n)=\frac{\sigma^2}{n}.
\]

Độc lập là một điều kiện đủ, nhưng công thức này chỉ cần các hiệp phương sai từng đôi bằng 0.

### 10.1. Lặp lại cùng giá trị không làm giảm độ dao động

Nếu \(X_1=\cdots=X_n=Z\), thì:

\[
\overline X_n=Z,
\]

nên:

\[
\operatorname{Var}(\overline X_n)=\operatorname{Var}(Z).
\]

Dù có \(n\) bản ghi, chúng không cung cấp \(n\) lần biến thiên độc lập. Dùng công thức \(\sigma^2/n\) sẽ tạo cảm giác độ chính xác tăng trong khi chỉ đang sao chép cùng thông tin.

### 10.2. Một ví dụ tương quan dương chung

Nếu trong một mô hình hữu hạn các biến có cùng phương sai \(\sigma^2\) và mọi cặp khác nhau có tương quan \(\rho\), thì:

\[
\operatorname{Var}(\overline X_n)
=\frac{\sigma^2}{n}\bigl(1+(n-1)\rho\bigr).
\]

Công thức chỉ áp dụng khi một phân bố chung với cấu trúc đó thật sự tồn tại; không thể chọn tùy ý mọi giá trị \(\rho\) cho mọi \(n\).

Với \(\rho>0\) giữ cố định trong một họ mô hình phù hợp, hạng phương sai do yếu tố chung không biến mất chỉ bằng tăng số quan sát. Điều này giải thích vì sao nhiều yêu cầu cùng chịu một trạng thái hệ thống có thể cung cấp ít thông tin hơn số bản ghi gợi ý.

Trong phân tích hội tụ, các điều kiện về phụ thuộc là một phần của chứng minh, không phải chi tiết có thể bỏ qua sau khi đã tính kỳ vọng.

## 11. Hiệp phương sai và tương quan từ dữ liệu mẫu

Cho \(n\ge2\) cặp quan sát:

\[
(x_1,y_1),\ldots,(x_n,y_n).
\]

Đặt trung bình mẫu \(\overline x,\overline y\). Một công thức hiệp phương sai mẫu thông dụng là:

\[
s_{xy}=\frac1{n-1}\sum_{i=1}^{n}(x_i-\overline x)(y_i-\overline y).
\]

Các phương sai mẫu:

\[
s_x^2=\frac1{n-1}\sum_i(x_i-\overline x)^2,
\]

\[
s_y^2=\frac1{n-1}\sum_i(y_i-\overline y)^2.
\]

Nếu \(s_x,s_y>0\), tương quan mẫu Pearson là:

\[
\boxed{r=\frac{s_{xy}}{s_xs_y}.}
\]

Hệ số \(n-1\) triệt tiêu trong tỷ số; có thể viết trực tiếp bằng tổng các tích đã trừ trung bình chia căn tích hai tổng bình phương.

### 11.1. Vì sao có cả mẫu số \(n\) và \(n-1\)?

Nếu chọn đều một cặp trong chính tập dữ liệu, hiệp phương sai của phân bố thực nghiệm dùng mẫu số \(n\).

Nếu các cặp là mẫu độc lập và cùng phân bố từ một quần thể có moment bậc hai hữu hạn, công thức dùng \(n-1\) là một ước lượng không chệch của hiệp phương sai quần thể. Đây là một mục đích khác với chỉ mô tả phân bố thực nghiệm.

Không có cùng kết luận rằng tương quan mẫu \(r\) là một ước lượng không chệch của tương quan quần thể; tỷ số của các ước lượng không tự giữ tính không chệch.

### 11.2. Những điểm cần kiểm tra

- Hai cột phải được ghép theo đúng đối tượng hoặc thời điểm có ý nghĩa.
- Cần xác định cách xử lý dữ liệu thiếu trước khi tính.
- Một cột hằng làm tương quan mẫu chưa được xác định.
- Một vài giá trị cực đoan có thể tác động mạnh đến kết quả.
- Dữ liệu theo chuỗi thời gian có thể có phụ thuộc giữa các hàng, ảnh hưởng suy luận từ mẫu sang quần thể.

Một giá trị tương quan mẫu nhỏ không phải chứng minh độc lập, và một giá trị lớn không tự chứng minh tác động nhân quả.

## 12. Tương quan và nhân quả

Hiệp phương sai hoặc tương quan là tính chất của phân bố được xét. Chúng không mô tả trực tiếp điều gì sẽ xảy ra nếu ta chủ động thay đổi một biến.

Ví dụ, số yêu cầu đồng thời và thời gian phản hồi có thể cùng tăng. Điều đó có thể phản ánh tác động của tải, nhưng cũng có thể liên quan cấu hình, loại tác vụ hoặc thời điểm vận hành. Muốn kết luận về tác dụng của một thay đổi cấu hình, cần thiết kế quan sát hoặc thử nghiệm phù hợp.

Ngược lại, tương quan bằng 0 cũng không chứng minh không có quan hệ nhân quả. Quan hệ có thể phi tuyến, bị trộn giữa các nhóm hoặc có các tác động trái dấu triệt tiêu trong thước đo này.

Một diễn giải chính xác nên nói “hai biến có hiệp phương sai dương trong mô hình hoặc nhóm dữ liệu này” trước khi chuyển sang những kết luận mạnh hơn cần bằng chứng khác.

## 13. Quy trình phân tích một cặp biến

Một cách làm rõ ràng gồm:

1. Định nghĩa \(X,Y\), đơn vị và quần thể hoặc phép thử chung.
2. Kiểm tra các moment cần thiết có hữu hạn không.
3. Tính \(\mu_X,\mu_Y\) và \(\mathbb E[XY]\) từ phân bố chung.
4. Tính hiệp phương sai rồi chuẩn hóa nếu cả hai phương sai dương.
5. Dùng dấu và độ lớn để mô tả phần biến động chung tuyến tính.
6. Kiểm tra quan hệ phi tuyến, nhóm ẩn và cơ chế chọn dữ liệu nếu cần kết luận về phụ thuộc.
7. Khi phân tích tổng hoặc trung bình, giữ các hạng hiệp phương sai phù hợp.

Các phép kiểm tra đại số nhanh:

- \(\operatorname{Cov}(X,X)\) phải bằng phương sai và không âm.
- \(|\operatorname{Cov}(X,Y)|\le\sigma_X\sigma_Y\).
- Nếu biết chắc \(Y=aX+b\), tương quan phải là dấu của \(a\) khi các phương sai dương.
- Phương sai của một tổ hợp tuyến tính không thể âm; kết quả âm có thể báo một phép tính sai hoặc một bộ số liệu đầu vào không tương thích.

## 14. Các lỗi thường gặp

| Lỗi | Cách hiểu chính xác |
|---|---|
| Hiệp phương sai bằng 0 nghĩa là độc lập | Độc lập suy ra hiệp phương sai 0 khi moment phù hợp; chiều ngược lại sai. |
| Tương quan bằng 1 nghĩa hai biến bằng nhau | Có thể có bất kỳ quan hệ \(Y=aX+b\) với \(a>0\), không chỉ \(Y=X\). |
| Hiệp phương sai lớn hơn 1 thì sai | Hiệp phương sai không bị chặn bởi 1; tương quan mới nằm trong \([-1,1]\). |
| Biến hằng có tương quan bằng 0 | Mẫu số bằng 0 nên tương quan chưa được xác định. |
| Cộng phương sai của tổng mà không xét phụ thuộc | Cần cộng các hạng hiệp phương sai. |
| Đổi mili giây sang giây làm quan hệ tương quan yếu đi | Đổi thang dương giữ nguyên tương quan, dù hiệp phương sai đổi. |
| Không có liên hệ tuyến tính nghĩa là không có liên hệ nào | Một quan hệ phi tuyến xác định vẫn có thể có tương quan 0. |
| Tương quan trong từng nhóm giống tương quan khi gộp | Trung bình nhóm và cơ chế chọn có thể thay đổi kết quả. |
| Tương quan mẫu chứng minh quan hệ của toàn hệ thống | Suy luận còn phụ thuộc cách lấy mẫu và độ không chắc chắn. |

## 15. Bài tập tự kiểm tra

### Bài 1: Dùng công thức moment

Cho \(\mathbb E[X]=2\), \(\mathbb E[Y]=3\), \(\mathbb E[XY]=7\). Tính hiệp phương sai.

**Gợi ý đối chiếu:** \(\operatorname{Cov}(X,Y)=7-2\cdot3=1\).

### Bài 2: Chuẩn hóa

Nếu \(\operatorname{Var}(X)=4\), \(\operatorname{Var}(Y)=9\), \(\operatorname{Cov}(X,Y)=-3\), tương quan là bao nhiêu?

**Gợi ý đối chiếu:** Độ lệch chuẩn lần lượt là 2 và 3, nên tương quan bằng \(-3/6=-1/2\).

### Bài 3: Tổng và hiệu

Với các đại lượng ở Bài 2, tính phương sai của \(X+Y\) và \(X-Y\).

**Gợi ý đối chiếu:** Hai kết quả là \(4+9-6=7\) và \(4+9+6=19\).

### Bài 4: Đổi thang

Cho \(\operatorname{Cov}(X,Y)=2\). Tính \(\operatorname{Cov}(3X+5,-2Y+1)\). Nếu tương quan ban đầu bằng 0,4 và các phương sai dương, tương quan mới bằng bao nhiêu?

**Gợi ý đối chiếu:** Hiệp phương sai mới bằng \(3(-2)\cdot2=-12\). Tương quan mới bằng -0,4.

### Bài 5: Không tương quan nhưng phụ thuộc

Một biến \(X\) nhận -2, 0, 2 với xác suất bằng nhau; \(Y=X^2\). Có thể kết luận chúng độc lập từ hiệp phương sai bằng 0 không?

**Gợi ý đối chiếu:** Không. Đối xứng cho \(\mathbb E[X]=\mathbb E[X^3]=0\), nên hiệp phương sai bằng 0. Nhưng \(Y\) được xác định hoàn toàn từ \(X\).

### Bài 6: Phát hiện đầu vào không tương thích

Có thể có \(\operatorname{Var}(X)=1\), \(\operatorname{Var}(Y)=4\), \(\operatorname{Cov}(X,Y)=3\) trong một mô hình có moment hữu hạn không?

**Gợi ý đối chiếu:** Không. Cauchy–Schwarz yêu cầu độ lớn hiệp phương sai không quá \(1\cdot2=2\).

### Bài 7: Lặp dữ liệu

Có một phép đo ngẫu nhiên \(Z\) với phương sai 5. Sao chép cùng phép đo thành 100 hàng rồi lấy trung bình. Phương sai của trung bình là 5 hay \(5/100\)?

**Gợi ý đối chiếu:** Bằng 5. Trung bình của các bản sao vẫn là \(Z\); công thức giảm phương sai theo số quan sát độc lập không áp dụng.

## 16. Những điều cần nắm vững

Hiệp phương sai là kỳ vọng của tích hai độ lệch khỏi trung bình. Nó xuất hiện trong phương sai của tổng, hiệu và trung bình, nên là một phần thiết yếu khi phân tích nhiều biến cùng lúc.

Tương quan Pearson chia hiệp phương sai cho tích hai độ lệch chuẩn, tạo thước đo không có đơn vị trong \([-1,1]\). Nó chỉ được xác định khi các phương sai hữu hạn và dương. Giá trị tuyệt đối bằng 1 biểu thị một quan hệ affine chính xác với xác suất 1.

Độc lập dẫn đến không tương quan dưới điều kiện moment phù hợp, nhưng không tương quan chưa loại bỏ sự phụ thuộc phi tuyến. Gộp nhóm, chọn dữ liệu và yếu tố chung đều có thể đổi kết quả. Vì vậy, cần diễn giải hệ số trong đúng mô hình và giữ ranh giới giữa một mô tả thống kê, một kết luận về độc lập và một khẳng định nhân quả.