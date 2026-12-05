# Xác suất trong phân tích

## Kỳ vọng của tổng khác với kỳ vọng của tích

Khi phân tích một thuật toán ngẫu nhiên, ta thường gặp nhiều đại lượng ngẫu nhiên cùng lúc: số phép so sánh, số lần va chạm, số bước xử lý, chi phí của từng giai đoạn hoặc kích thước của một kết quả trung gian. Muốn tính chi phí kỳ vọng của toàn bộ thuật toán, cần biết cách kỳ vọng tương tác với phép cộng và phép nhân.

Một tính chất rất mạnh là **tính tuyến tính của kỳ vọng**:

\[
\mathbb{E}[X+Y]=\mathbb{E}[X]+\mathbb{E}[Y]
\]

Tính chất này vẫn đúng ngay cả khi X và Y phụ thuộc nhau, miễn các kỳ vọng cần thiết tồn tại. Ngược lại, với phép nhân, nói chung:

\[
\mathbb{E}[XY]\ne\mathbb{E}[X]\mathbb{E}[Y]
\]

Đẳng thức ở vế phải có thể dùng khi X và Y độc lập và tích có kỳ vọng hữu hạn; nó cũng có thể đúng trong một số trường hợp phụ thuộc đặc biệt, nhưng không được tự giả định.

Bài học thuộc chương **Xác suất trong phân tích** của module COMPUTER_SCIENCE_ALGORITHM_ANALYSIS. Module nghiên cứu tính đúng đắn, thời gian và bộ nhớ của thuật toán bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời kết hợp cận dưới, độ khó tính toán, thuật toán song song, chi phí I/O và đo thực nghiệm. Trong bối cảnh đó, tính tuyến tính giúp cộng chi phí kỳ vọng của nhiều bước, còn phân tích tích và sự phụ thuộc giúp tránh những kết luận sai về các đại lượng cùng xuất hiện trong một đường chạy.

Sau bài học, người học có thể:

- Phân biệt kỳ vọng của tổng với tổng các kỳ vọng.
- Giải thích vì sao tính tuyến tính của kỳ vọng không cần giả định độc lập.
- Phân biệt kỳ vọng của tích với tích các kỳ vọng.
- Dùng xác suất có điều kiện và hiệp phương sai để mô tả quan hệ giữa hai biến ngẫu nhiên.
- Nhận biết độc lập là điều kiện đủ để phân tích tích tách thành tích các kỳ vọng.
- Hiểu rằng không tương quan không đồng nghĩa với độc lập.
- Mở rộng tính tuyến tính cho tổng hữu hạn có trọng số và tổng các biến chỉ báo.
- Phân tích số va chạm, số phép so sánh và tổng chi phí trong thuật toán.
- Nhận diện khi nào một tích các đại lượng chi phí có thể tách kỳ vọng và khi nào không.
- Trình bày giả định xác suất, sự phụ thuộc và điều kiện tồn tại kỳ vọng trong một chứng minh.

## 1. Biến ngẫu nhiên và kỳ vọng

Biến ngẫu nhiên là một hàm gán một giá trị số cho mỗi kết quả của một phép thử ngẫu nhiên. Trong phân tích thuật toán, biến ngẫu nhiên thường mô tả số phép toán, thời gian chạy, bộ nhớ sử dụng, số lần va chạm hoặc một lựa chọn nội bộ.

Ví dụ:

- X là số phép so sánh khi tìm kiếm một khóa.
- Y là số lần một bucket nhận thêm phần tử trong bảng băm.
- T là tổng số bước của một thuật toán.
- M là lượng bộ nhớ được cấp phát.
- I là biến chỉ báo, nhận 1 nếu một sự kiện xảy ra và 0 nếu không.

Kỳ vọng của biến ngẫu nhiên là giá trị trung bình có trọng số theo xác suất của các kết quả. Với biến rời rạc X:

\[
\mathbb{E}[X]=\sum_x xP(X=x)
\]

Nếu X nhận các giá trị x1,...,xk với xác suất tương ứng p1,...,pk, thì:

\[
\mathbb{E}[X]=x_1p_1+x_2p_2+\cdots+x_kp_k
\]

với tổng các xác suất bằng 1.

Với biến ngẫu nhiên liên tục có mật độ xác suất f_X:

\[
\mathbb{E}[X]=\int_{-\infty}^{\infty}x f_X(x)\,dx
\]

nếu tích phân kỳ vọng tồn tại theo nghĩa phù hợp.

### 1.1. Kỳ vọng là trung bình theo mô hình

Kỳ vọng không nhất thiết là giá trị mà ta thường thấy trong một lần chạy. Nó là trung bình lý thuyết khi lặp lại phép thử theo đúng phân bố đã xác định.

Ví dụ, một thuật toán chọn ngẫu nhiên một trong các số 1 và 9 với xác suất bằng nhau. Kỳ vọng là:

\[
\mathbb{E}[X]=1\cdot\frac12+9\cdot\frac12=5
\]

Nhưng X không bao giờ nhận giá trị 5. Kỳ vọng có thể là một giá trị không xuất hiện trong bất kỳ lần chạy riêng lẻ nào.

### 1.2. Kỳ vọng của chi phí

Nếu T là số phép toán mà thuật toán thực hiện, \(\mathbb{E}[T]\) là số phép toán trung bình theo mô hình xác suất.

Cần nêu rõ nguồn ngẫu nhiên:

- Nếu đầu vào được lấy theo phân bố P, kỳ vọng lấy theo dữ liệu đầu vào.
- Nếu đầu vào cố định nhưng thuật toán chọn pivot ngẫu nhiên, kỳ vọng lấy theo lựa chọn nội bộ.
- Nếu cả hai cùng ngẫu nhiên, kỳ vọng lấy theo phân bố chung hoặc theo các điều kiện đã nêu.

Kỳ vọng chỉ có ý nghĩa sau khi mô hình xác suất được xác định. Cùng một thuật toán có thể có các kỳ vọng khác nhau dưới các phân bố đầu vào khác nhau.

## 2. Kỳ vọng của tổng và tính tuyến tính

Với hai biến ngẫu nhiên X và Y có kỳ vọng hữu hạn, ta có:

\[
\boxed{\mathbb{E}[X+Y]=\mathbb{E}[X]+\mathbb{E}[Y]}
\]

Đây là tính tuyến tính của kỳ vọng. Tính chất không yêu cầu X và Y độc lập.

### 2.1. Trực giác

Mỗi kết quả của phép thử tạo ra một cặp giá trị (X,Y). Tổng X+Y là tổng của hai thành phần trên cùng kết quả đó. Khi lấy trung bình có trọng số, đóng góp của X và Y có thể được cộng riêng rồi cộng lại.

Ví dụ, một thuật toán có hai giai đoạn:

- Giai đoạn 1 dùng X phép so sánh.
- Giai đoạn 2 dùng Y phép so sánh.

Tổng số phép so sánh là T = X+Y. Dù chi phí giai đoạn 2 phụ thuộc kết quả giai đoạn 1, ta vẫn có:

\[
\mathbb{E}[T]=\mathbb{E}[X]+\mathbb{E}[Y]
\]

Ta không cần biết hai giai đoạn độc lập. Ta chỉ cần kỳ vọng tồn tại và cả hai biến được định nghĩa trên cùng mô hình xác suất.

### 2.2. Chứng minh cho không gian mẫu hữu hạn

Giả sử không gian mẫu hữu hạn là \(\Omega\), và mỗi kết quả \(\omega\) có xác suất \(P(\omega)\). Khi đó:

\[
\begin{aligned}
\mathbb{E}[X+Y]
&=\sum_{\omega\in\Omega}(X(\omega)+Y(\omega))P(\omega)\\
&=\sum_{\omega\in\Omega}X(\omega)P(\omega)
+\sum_{\omega\in\Omega}Y(\omega)P(\omega)\\
&=\mathbb{E}[X]+\mathbb{E}[Y]
\end{aligned}
\]

Bước thứ hai chỉ dùng tính phân phối của phép nhân đối với phép cộng và tính chất tổng hữu hạn. Không có bước nào cần giả định xác suất chung phân tích thành tích hai xác suất riêng.

### 2.3. Ví dụ số

Giả sử chi phí của hai giai đoạn có ba kết quả có thể:

| Kết quả | X | Y | X + Y | Xác suất |
|---|---:|---:|---:|---:|
| \(\omega_1\) | 1 | 5 | 6 | 1/4 |
| \(\omega_2\) | 3 | 2 | 5 | 1/2 |
| \(\omega_3\) | 7 | 1 | 8 | 1/4 |

Ta tính:

\[
\mathbb{E}[X]
=1\cdot\frac14+3\cdot\frac12+7\cdot\frac14
=\frac72
\]

\[
\mathbb{E}[Y]
=5\cdot\frac14+2\cdot\frac12+1\cdot\frac14
=\frac52
\]

Do đó:

\[
\mathbb{E}[X]+\mathbb{E}[Y]=\frac72+\frac52=6
\]

Tính trực tiếp từ tổng:

\[
\mathbb{E}[X+Y]
=6\cdot\frac14+5\cdot\frac12+8\cdot\frac14=6
\]

Hai cách cho cùng kết quả.

### 2.4. Tổng có trọng số và hằng số

Tính tuyến tính mở rộng cho mọi hệ số hằng số a,b và hằng số c:

\[
\mathbb{E}[aX+bY+c]
=a\mathbb{E}[X]+b\mathbb{E}[Y]+c
\]

Ví dụ, nếu mỗi phép so sánh có chi phí a và mỗi lần cấp phát có chi phí b, tổng chi phí có thể mô hình hóa:

\[
T=aX+bY+c
\]

Khi đó:

\[
\mathbb{E}[T]
=a\mathbb{E}[X]+b\mathbb{E}[Y]+c
\]

Hệ số a,b,c phải là hằng số trong mô hình. Nếu một hệ số cũng là biến ngẫu nhiên, biểu thức trở thành tích và cần phân tích sự phụ thuộc.

## 3. Tổng nhiều biến ngẫu nhiên

Với các biến ngẫu nhiên \(X_1,\ldots,X_n\) có kỳ vọng hữu hạn:

\[
\boxed{
\mathbb{E}\left[\sum_{i=1}^{n}X_i\right]
=\sum_{i=1}^{n}\mathbb{E}[X_i]
}
\]

Tính chất này đúng dù các biến phụ thuộc nhau từng cặp hoặc phụ thuộc toàn bộ.

### 3.1. Tổng chi phí của các bước

Giả sử thuật toán thực hiện n bước và chi phí bước i là \(C_i\). Tổng chi phí:

\[
T=\sum_{i=1}^{n}C_i
\]

Khi đó:

\[
\mathbb{E}[T]=\sum_{i=1}^{n}\mathbb{E}[C_i]
\]

Chi phí bước sau có thể phụ thuộc trạng thái sinh ra bởi bước trước. Chẳng hạn, số phép so sánh ở bước i có thể phụ thuộc pivot được chọn trước đó. Tính tuyến tính vẫn áp dụng.

### 3.2. Số bước ngẫu nhiên

Nếu thuật toán có số bước ngẫu nhiên N, không phải lúc nào cũng có thể viết ngay:

\[
\mathbb{E}\left[\sum_{i=1}^{N}C_i\right]
=\sum_{i=1}^{\mathbb{E}[N]}\mathbb{E}[C_i]
\]

Vế phải này nói chung không đúng vì số hạng được cộng là ngẫu nhiên và có thể phụ thuộc chi phí từng bước.

Với tổng có số hạng cố định n, tính tuyến tính trực tiếp áp dụng. Với tổng dừng hoặc tổng có số hạng ngẫu nhiên, cần lập luận bổ sung, chẳng hạn dùng biến chỉ báo \(I_i\) cho việc bước i có được thực hiện:

\[
T=\sum_{i\ge1} I_iC_i
\]

Khi các điều kiện hội tụ và khả tích phù hợp, ta có thể dùng tính tuyến tính:

\[
\mathbb{E}[T]=\sum_{i\ge1}\mathbb{E}[I_iC_i]
\]

Không được thay \(\mathbb{E}[I_iC_i]\) bằng \(\mathbb{E}[I_i]\mathbb{E}[C_i]\) nếu chưa có điều kiện độc lập hoặc một chứng minh khác.

### 3.3. Tổng vô hạn

Với tổng vô hạn các biến không âm, định lý hội tụ đơn điệu/Tonelli cho phép đổi thứ tự kỳ vọng và tổng trong điều kiện thích hợp:

\[
\mathbb{E}\left[\sum_{i=1}^{\infty}X_i\right]
=\sum_{i=1}^{\infty}\mathbb{E}[X_i]
\]

khi \(X_i\ge0\). Với biến có thể âm, cần điều kiện khả tích thích hợp để tránh các biểu thức không xác định dạng vô cực trừ vô cực.

Trong các phân tích thuật toán cơ bản, ta thường làm việc với số bước hữu hạn hoặc chi phí không âm, nhưng vẫn nên nêu điều kiện khi chuyển từ tổng hữu hạn sang tổng vô hạn.

## 4. Kỳ vọng của tích và tích các kỳ vọng

Với hai biến ngẫu nhiên X và Y, có hai đại lượng khác nhau:

- Kỳ vọng của tích: \(\mathbb{E}[XY]\).
- Tích các kỳ vọng: \(\mathbb{E}[X]\mathbb{E}[Y]\).

Nói chung:

\[
\boxed{\mathbb{E}[XY]\ne\mathbb{E}[X]\mathbb{E}[Y]}
\]

Lý do là giá trị X và Y có thể cùng thay đổi theo kết quả của phép thử. Nếu X lớn thường đi cùng Y lớn, tích XY có xu hướng lớn hơn tích hai trung bình. Nếu X lớn thường đi cùng Y nhỏ, tích XY có thể nhỏ hơn.

### 4.1. Ví dụ phụ thuộc dương

Tung một đồng xu công bằng. Đặt:

- X = 1 nếu kết quả là ngửa, ngược lại X = 0.
- Y = 1 nếu kết quả là ngửa, ngược lại Y = 0.

Hai biến thực chất giống nhau: X = Y.

Ta có:

\[
\mathbb{E}[X]=\mathbb{E}[Y]=\frac12
\]

Vì X và Y cùng bằng 1 khi ngửa:

\[
XY=X
\]

nên:

\[
\mathbb{E}[XY]=\frac12
\]

Trong khi:

\[
\mathbb{E}[X]\mathbb{E}[Y]
=\frac12\cdot\frac12=\frac14
\]

Do đó:

\[
\mathbb{E}[XY]=\frac12\ne\frac14
\]

Sai khác xuất hiện vì X và Y phụ thuộc hoàn toàn.

### 4.2. Ví dụ phụ thuộc âm

Chọn đều một trong hai kết quả 0 và 1. Đặt X là kết quả được chọn và Y = 1-X.

Khi đó:

- Nếu X = 0 thì Y = 1.
- Nếu X = 1 thì Y = 0.

Ta có:

\[
\mathbb{E}[X]=\mathbb{E}[Y]=\frac12
\]

Nhưng XY luôn bằng 0, nên:

\[
\mathbb{E}[XY]=0
\]

Trong khi:

\[
\mathbb{E}[X]\mathbb{E}[Y]=\frac14
\]

Ở đây X và Y phụ thuộc âm: khi một biến tăng, biến kia giảm.

### 4.3. Bảng so sánh

| Đại lượng | Cách tính | Ý nghĩa |
|---|---|---|
| \(\mathbb{E}[X+Y]\) | \(\mathbb{E}[X]+\mathbb{E}[Y]\) | Kỳ vọng của tổng |
| \(\mathbb{E}[XY]\) | Lấy trung bình các tích trên từng kết quả | Kỳ vọng của tích |
| \(\mathbb{E}[X]\mathbb{E}[Y]\) | Nhân hai giá trị kỳ vọng riêng | Tích của hai trung bình |

Không được đổi \(\mathbb{E}[XY]\) thành \(\mathbb{E}[X]\mathbb{E}[Y]\) chỉ vì biểu thức có dấu nhân.

## 5. Độc lập là điều kiện đủ để tách kỳ vọng của tích

Nếu X và Y độc lập và các kỳ vọng cần thiết tồn tại, thì:

\[
\boxed{
\mathbb{E}[XY]=\mathbb{E}[X]\mathbb{E}[Y]
}
\]

Với biến ngẫu nhiên rời rạc độc lập:

\[
P(X=x,Y=y)=P(X=x)P(Y=y)
\]

Do đó:

\[
\begin{aligned}
\mathbb{E}[XY]
&=\sum_x\sum_y xyP(X=x,Y=y)\\
&=\sum_x\sum_y xyP(X=x)P(Y=y)\\
&=\left(\sum_x xP(X=x)\right)
  \left(\sum_y yP(Y=y)\right)\\
&=\mathbb{E}[X]\mathbb{E}[Y]
\end{aligned}
\]

Với biến liên tục độc lập, mật độ chung phân tích thành tích các mật độ biên; tích phân kép cũng tách thành tích hai tích phân khi điều kiện khả tích phù hợp.

### 5.1. Độc lập phải thuộc đúng mô hình

Không thể kết luận X và Y độc lập chỉ vì chúng mô tả hai giai đoạn khác nhau hoặc hai thành phần khác nhau của chương trình.

Ví dụ:

- Số bước ở giai đoạn hai phụ thuộc dữ liệu do giai đoạn một tạo ra.
- Hai lần lấy mẫu không hoàn lại phụ thuộc nhau.
- Số lần va chạm của các cặp khóa có thể chia sẻ cùng khóa.
- Số phép so sánh và độ sâu đệ quy của cùng một lần chạy quicksort cùng phụ thuộc dãy pivot.

Trong các trường hợp này, cần mô hình hóa phân bố chung hoặc dùng xác suất có điều kiện.

### 5.2. Độc lập không phải điều kiện cần

Đẳng thức \(\mathbb{E}[XY]=\mathbb{E}[X]\mathbb{E}[Y]\) đôi khi vẫn đúng khi X và Y phụ thuộc. Vì vậy, đẳng thức kỳ vọng của tích không chứng minh hai biến độc lập.

Ví dụ, cho X nhận đều các giá trị -1, 0, 1 và đặt Y = X². Y được xác định hoàn toàn bởi X nên hai biến phụ thuộc. Ta có:

\[
\mathbb{E}[X]=0,\quad
\mathbb{E}[Y]=\frac23,\quad
\mathbb{E}[XY]=\mathbb{E}[X^3]=0
\]

Do đó:

\[
\mathbb{E}[XY]=0
=\mathbb{E}[X]\mathbb{E}[Y]
\]

Đẳng thức đúng nhưng X và Y không độc lập.

## 6. Hiệp phương sai giải thích phần sai khác

Hiệp phương sai (covariance) đo xu hướng hai biến ngẫu nhiên cùng tăng hoặc biến thiên ngược chiều.

Định nghĩa:

\[
\operatorname{Cov}(X,Y)
=\mathbb{E}[(X-\mathbb{E}[X])(Y-\mathbb{E}[Y])]
\]

Khi các kỳ vọng và tích liên quan tồn tại, khai triển biểu thức cho ta:

\[
\boxed{
\operatorname{Cov}(X,Y)
=\mathbb{E}[XY]-\mathbb{E}[X]\mathbb{E}[Y]
}
\]

Hay tương đương:

\[
\boxed{
\mathbb{E}[XY]
=\mathbb{E}[X]\mathbb{E}[Y]
+\operatorname{Cov}(X,Y)
}
\]

Đây là công thức tổng quát giúp xác định chính xác khi nào có thể tách kỳ vọng của tích.

### 6.1. Hiệp phương sai dương

Nếu X và Y thường cùng lớn hoặc cùng nhỏ, hiệp phương sai có xu hướng dương.

Khi đó:

\[
\mathbb{E}[XY]>
\mathbb{E}[X]\mathbb{E}[Y]
\]

Ví dụ X = Y là biến Bernoulli công bằng ở phần trước:

\[
\operatorname{Cov}(X,Y)=\frac12-\frac14=\frac14
\]

### 6.2. Hiệp phương sai âm

Nếu X thường lớn khi Y nhỏ, hiệp phương sai có xu hướng âm.

Ví dụ Y = 1-X với X là biến Bernoulli công bằng:

\[
\operatorname{Cov}(X,Y)=0-\frac14=-\frac14
\]

### 6.3. Hiệp phương sai bằng không

Nếu:

\[
\operatorname{Cov}(X,Y)=0
\]

thì:

\[
\mathbb{E}[XY]=\mathbb{E}[X]\mathbb{E}[Y]
\]

Hai biến khi đó được gọi là không tương quan (uncorrelated), với điều kiện các moment cần thiết tồn tại.

Không tương quan yếu hơn độc lập. Độc lập kéo theo hiệp phương sai bằng 0 khi các moment hữu hạn, nhưng chiều ngược lại không luôn đúng.

### 6.4. Hệ số tương quan

Nếu X và Y có phương sai dương, hệ số tương quan Pearson là:

\[
\rho_{X,Y}
=\frac{\operatorname{Cov}(X,Y)}
{\sqrt{\operatorname{Var}(X)\operatorname{Var}(Y)}}
\]

Hệ số nằm trong đoạn [-1,1]. Nó chuẩn hóa hiệp phương sai để dễ so sánh mức độ liên hệ tuyến tính.

Hệ số tương quan bằng 0 chỉ nói không có tương quan tuyến tính; nó không chứng minh độc lập. Ví dụ X và Y = X² trong mô hình đối xứng ở trên có thể không tương quan nhưng vẫn phụ thuộc.

## 7. Biến chỉ báo: công cụ quan trọng để tính kỳ vọng

Biến chỉ báo của biến cố A được định nghĩa:

\[
I_A=
\begin{cases}
1 & \text{nếu A xảy ra}\\
0 & \text{nếu A không xảy ra}
\end{cases}
\]

Kỳ vọng của biến chỉ báo là:

\[
\boxed{\mathbb{E}[I_A]=P(A)}
\]

Do đó, nếu cần đếm số lần các sự kiện xảy ra, ta có thể biểu diễn số đếm thành tổng các biến chỉ báo rồi áp dụng tính tuyến tính.

### 7.1. Số sự kiện xảy ra

Giả sử có n sự kiện \(A_1,\ldots,A_n\). Đặt:

\[
X=\sum_{i=1}^{n}I_{A_i}
\]

X là số sự kiện xảy ra. Khi đó:

\[
\mathbb{E}[X]
=\sum_{i=1}^{n}\mathbb{E}[I_{A_i}]
=\sum_{i=1}^{n}P(A_i)
\]

Kết quả đúng dù các sự kiện có phụ thuộc nhau.

### 7.2. Số sự kiện khác với xác suất có ít nhất một sự kiện

Nếu X là số sự kiện xảy ra, thì:

\[
\mathbb{E}[X]=\sum_iP(A_i)
\]

Còn xác suất có ít nhất một sự kiện là:

\[
P\left(\bigcup_i A_i\right)
\]

Hai đại lượng này khác nhau. Nếu nhiều sự kiện có thể xảy ra cùng lúc, tổng xác suất có thể lớn hơn 1 vì nó là kỳ vọng số sự kiện, không phải xác suất của hợp.

Ví dụ, hai sự kiện A và B luôn xảy ra đồng thời với xác suất 1/2. Khi đó:

\[
\mathbb{E}[I_A+I_B]=\frac12+\frac12=1
\]

nhưng:

\[
P(A\cup B)=\frac12
\]

Kỳ vọng số sự kiện bằng 1 vì khi sự kiện xảy ra có hai biến chỉ báo cùng bằng 1.

### 7.3. Tích của hai biến chỉ báo

Với hai biến cố A và B:

\[
I_AI_B=I_{A\cap B}
\]

Vì tích bằng 1 chỉ khi cả A và B cùng xảy ra:

\[
\mathbb{E}[I_AI_B]=P(A\cap B)
\]

Trong khi:

\[
\mathbb{E}[I_A]\mathbb{E}[I_B]=P(A)P(B)
\]

Hai biểu thức bằng nhau khi A và B độc lập. Đây là cách nhìn trực tiếp về mối quan hệ giữa tích kỳ vọng và tính độc lập.

## 8. Ví dụ thuật toán: số va chạm trong bảng băm

Giả sử N khóa được ánh xạ độc lập và đều vào B bucket. Xét mỗi cặp khóa phân biệt i,j.

Đặt biến chỉ báo:

\[
I_{ij}=
\begin{cases}
1 & \text{nếu khóa i và j cùng bucket}\\
0 & \text{nếu không}
\end{cases}
\]

Xác suất hai khóa cụ thể va chạm là:

\[
\mathbb{E}[I_{ij}]
=P(I_{ij}=1)=\frac1B
\]

Số cặp va chạm là:

\[
X=\sum_{1\le i<j\le N}I_{ij}
\]

Có \(\binom{N}{2}\) cặp. Từ tính tuyến tính:

\[
\begin{aligned}
\mathbb{E}[X]
&=\sum_{1\le i<j\le N}\mathbb{E}[I_{ij}]\\
&=\binom{N}{2}\frac1B\\
&=\frac{N(N-1)}{2B}
\end{aligned}
\]

Điểm quan trọng: không cần giả định tất cả biến chỉ báo va chạm \(I_{ij}\) độc lập để tính kỳ vọng tổng số cặp va chạm. Nhiều cặp dùng chung một khóa nên các biến chỉ báo có thể phụ thuộc, nhưng tính tuyến tính vẫn đúng.

### 8.1. Vì sao không được nhân xác suất tùy ý?

Giả sử muốn tính xác suất ba khóa cùng bucket. Có thể xét hai biến cố:

- A: khóa 1 và khóa 2 cùng bucket.
- B: khóa 1 và khóa 3 cùng bucket.

Trong mô hình băm độc lập, A và B thực tế độc lập có điều kiện theo bucket của khóa 1 và cũng có xác suất chung \(1/B^2\). Nhưng với các biến cố khác, chẳng hạn A là “khóa 1 và 2 va chạm”, C là “khóa 2 và 3 va chạm”, ta phải phân tích quan hệ chính xác; không nên áp dụng phép nhân chỉ vì các cặp có vẻ khác nhau.

Cách an toàn là xác định phân bố chung hoặc dùng xác suất có điều kiện.

### 8.2. Số bucket bị chiếm

Có thể định nghĩa biến chỉ báo J_b bằng 1 nếu bucket b có ít nhất một khóa. Số bucket bị chiếm là:

\[
Y=\sum_{b=1}^{B}J_b
\]

Xác suất bucket b rỗng là \((1-1/B)^N\), do mỗi khóa độc lập và tránh bucket b với xác suất \(1-1/B\). Vì vậy:

\[
\mathbb{E}[J_b]=1-\left(1-\frac1B\right)^N
\]

Tính tuyến tính cho:

\[
\mathbb{E}[Y]
=B\left[1-\left(1-\frac1B\right)^N\right]
\]

Các biến chỉ báo J_b không độc lập vì tổng số khóa được phân bổ vào các bucket là cố định, nhưng vẫn tính được kỳ vọng tổng bằng cách cộng kỳ vọng từng biến.

## 9. Ví dụ thuật toán: số phép so sánh của randomized quicksort

Xét randomized quicksort trên n khóa phân biệt, chọn pivot đều trong mỗi đoạn con. Ta muốn tính kỳ vọng số phép so sánh.

Sắp xếp các khóa theo hạng:

\[
z_1<z_2<\cdots<z_n
\]

Với mỗi cặp i < j, định nghĩa:

\[
I_{ij}=
\begin{cases}
1 & \text{nếu }z_i\text{ và }z_j\text{ được so sánh}\\
0 & \text{nếu không}
\end{cases}
\]

Tổng số phép so sánh là:

\[
C=\sum_{1\le i<j\le n}I_{ij}
\]

Từ tính tuyến tính:

\[
\mathbb{E}[C]
=\sum_{1\le i<j\le n}\mathbb{E}[I_{ij}]
=\sum_{1\le i<j\le n}P(I_{ij}=1)
\]

### 9.1. Xác suất một cặp được so sánh

Hai khóa \(z_i,z_j\) được so sánh khi và chỉ khi một trong hai là pivot đầu tiên được chọn trong đoạn hạng từ i đến j.

Nếu một khóa có hạng nằm giữa i và j được chọn làm pivot trước, hai khóa i và j rơi vào hai phân vùng khác nhau và sẽ không bao giờ được so sánh trực tiếp.

Đoạn gồm j-i+1 khóa. Mỗi khóa có xác suất như nhau được chọn đầu tiên. Chỉ hai đầu mút i và j làm cho cặp được so sánh. Do đó:

\[
P(I_{ij}=1)=\frac{2}{j-i+1}
\]

### 9.2. Cộng các xác suất

Thay vào tổng kỳ vọng:

\[
\mathbb{E}[C]
=\sum_{1\le i<j\le n}\frac{2}{j-i+1}
\]

Nhóm các cặp theo khoảng cách d = j-i:

\[
\mathbb{E}[C]
=2\sum_{d=1}^{n-1}\frac{n-d}{d+1}
\]

Biến đổi tổng:

\[
\begin{aligned}
\mathbb{E}[C]
&=2\left((n+1)\sum_{k=2}^{n}\frac1k-(n-1)\right)\\
&=2\left((n+1)(H_n-1)-(n-1)\right)\\
&=2(n+1)H_n-4n
\end{aligned}
\]

Trong đó:

\[
H_n=\sum_{k=1}^{n}\frac1k
\]

là số điều hòa thứ n. Vì \(H_n=\Theta(\log n)\), ta có:

\[
\mathbb{E}[C]=\Theta(n\log n)
\]

### 9.3. Vì sao không cần độc lập?

Các biến chỉ báo \(I_{ij}\) và \(I_{kl}\) có thể phụ thuộc vì chúng được quyết định bởi cùng dãy lựa chọn pivot. Tuy vậy, kỳ vọng tổng số phép so sánh vẫn bằng tổng xác suất từng cặp được so sánh.

Đây là một ứng dụng quan trọng: tính tuyến tính cho phép tính kỳ vọng của tổng bằng cách phân tích từng sự kiện đơn giản, tránh phải tìm phân bố chung của toàn bộ cây đệ quy.

## 10. Khi tích xuất hiện trong chi phí thuật toán

Không phải mọi chi phí đều là tổng đơn giản. Một số đại lượng có dạng tích.

Ví dụ:

- Số luồng hoạt động nhân với chi phí trung bình mỗi luồng.
- Số phần tử được xử lý nhân với kích thước trung bình của mỗi phần tử.
- Số truy vấn nhân với chi phí mỗi truy vấn.
- Số lần thử nhân với xác suất thành công của một lần thử trong một mô hình cụ thể.

Nếu cả hai thừa số là biến ngẫu nhiên, không được tự động viết:

\[
\mathbb{E}[XY]=\mathbb{E}[X]\mathbb{E}[Y]
\]

Cần kiểm tra độc lập hoặc tính hiệp phương sai.

### 10.1. Ví dụ số truy vấn và chi phí mỗi truy vấn

Giả sử X là số truy vấn trong một khoảng thời gian, Y là chi phí xử lý trung bình của mỗi truy vấn. Tổng chi phí được xấp xỉ bởi XY.

Nếu tải cao thường đi kèm truy vấn phức tạp hơn, X và Y có thể tương quan dương. Khi đó tích của hai kỳ vọng có thể đánh giá thấp kỳ vọng tổng chi phí.

Ngược lại, nếu tải cao làm hệ thống chuyển sang chế độ xử lý nhẹ hơn, X và Y có thể tương quan âm. Khi đó tích hai kỳ vọng có thể đánh giá cao.

Muốn tính chính xác, cần biết phân bố chung hoặc hiệp phương sai:

\[
\mathbb{E}[XY]
=\mathbb{E}[X]\mathbb{E}[Y]+\operatorname{Cov}(X,Y)
\]

### 10.2. Nếu chi phí mỗi truy vấn thay đổi theo truy vấn

Mô hình XY chỉ phù hợp khi Y là một chi phí đại diện có ý nghĩa và tổng chi phí thực sự bằng tích đó. Thông thường, nên mô hình hóa trực tiếp:

\[
T=\sum_{i=1}^{X}C_i
\]

với \(C_i\) là chi phí truy vấn i. Khi X ngẫu nhiên, có thể dùng biến chỉ báo để viết:

\[
T=\sum_{i\ge1}I_iC_i
\]

trong đó \(I_i=1\) nếu truy vấn i tồn tại trong khoảng đang xét. Sau đó phân tích \(\mathbb{E}[I_iC_i]\) với điều kiện phụ thuộc phù hợp.

Không nên thay tổng chi phí thực tế bằng số truy vấn nhân chi phí trung bình mà không xác định cách lấy trung bình và quan hệ giữa số truy vấn với độ phức tạp của truy vấn.

## 11. Tổng của các tích và tích của các tổng

Hai biểu thức sau cũng cần được phân biệt:

\[
\mathbb{E}\left[\sum_i X_iY_i\right]
\]

và:

\[
\mathbb{E}\left[\left(\sum_iX_i\right)
\left(\sum_jY_j\right)\right]
\]

Với tổng hữu hạn và kỳ vọng tồn tại:

\[
\mathbb{E}\left[\sum_i X_iY_i\right]
=\sum_i\mathbb{E}[X_iY_i]
\]

Đây là tính tuyến tính áp dụng cho các biến \(X_iY_i\). Mỗi kỳ vọng tích vẫn cần được tính theo phân bố chung của cặp biến tương ứng.

Trong khi đó, tích hai tổng khai triển thành nhiều tích chéo:

\[
\left(\sum_iX_i\right)\left(\sum_jY_j\right)
=\sum_i\sum_jX_iY_j
\]

Do đó:

\[
\mathbb{E}\left[
\left(\sum_iX_i\right)\left(\sum_jY_j\right)
\right]
=\sum_i\sum_j\mathbb{E}[X_iY_j]
\]

Không thể tự động thay từng \(\mathbb{E}[X_iY_j]\) bằng \(\mathbb{E}[X_i]\mathbb{E}[Y_j]\). Cần xem xét sự phụ thuộc của từng cặp.

### 11.1. Ví dụ trong thống kê bộ đếm

Giả sử X_i là biến chỉ báo một yêu cầu thuộc nhóm i và Y_j là biến chỉ báo một yêu cầu thuộc nhóm j. Tổng số yêu cầu và tổng số lỗi có thể cùng phụ thuộc vào tải.

Nếu cần tính kỳ vọng của tích giữa tổng yêu cầu và tổng lỗi, phải khai triển các tích chéo và xem xét xác suất đồng thời. Tính tuyến tính xử lý tổng; sự phụ thuộc quyết định từng kỳ vọng tích.

## 12. Phương sai của tổng và vai trò của hiệp phương sai

Kỳ vọng của tổng luôn tuyến tính, nhưng phương sai của tổng không luôn bằng tổng phương sai.

Với hai biến có phương sai hữu hạn:

\[
\operatorname{Var}(X+Y)
=\operatorname{Var}(X)+\operatorname{Var}(Y)
+2\operatorname{Cov}(X,Y)
\]

Nếu X và Y độc lập, hiệp phương sai bằng 0, do đó:

\[
\operatorname{Var}(X+Y)
=\operatorname{Var}(X)+\operatorname{Var}(Y)
\]

Nếu phụ thuộc, phải giữ thành phần hiệp phương sai.

### 12.1. Tại sao phân biệt này quan trọng?

Trong phân tích thuật toán:

- Kỳ vọng tổng công việc có thể tính bằng cách cộng kỳ vọng từng phần.
- Độ biến động của tổng công việc còn phụ thuộc các phần có cùng tăng hoặc bù trừ nhau.
- Một hệ thống có kỳ vọng thấp vẫn có thể có xác suất xảy ra độ trễ rất lớn.
- Để đánh giá tail latency hoặc xác suất vượt ngưỡng, chỉ biết kỳ vọng thường chưa đủ.

Ví dụ, hai giai đoạn có thể thường cùng chậm do cùng bị ảnh hưởng bởi cache miss. Khi đó hiệp phương sai dương làm phương sai tổng lớn hơn tổng hai phương sai riêng.

### 12.2. Tổng nhiều biến

Với các biến \(X_1,\ldots,X_n\):

\[
\operatorname{Var}\left(\sum_iX_i\right)
=\sum_i\operatorname{Var}(X_i)
+2\sum_{i<j}\operatorname{Cov}(X_i,X_j)
\]

Công thức cho thấy vì sao độc lập hữu ích khi phân tích phương sai, dù không cần cho tính tuyến tính của kỳ vọng.

## 13. Tính kỳ vọng bằng điều kiện

Khi các biến phụ thuộc nhau, một công cụ hữu ích là kỳ vọng có điều kiện.

Kỳ vọng có điều kiện \(\mathbb{E}[Y\mid X]\) mô tả trung bình của Y khi đã biết X. Luật kỳ vọng toàn phần cho biết:

\[
\mathbb{E}[Y]
=\mathbb{E}[\mathbb{E}[Y\mid X]]
\]

Với tích:

\[
\mathbb{E}[XY]
=\mathbb{E}[X\mathbb{E}[Y\mid X]]
\]

khi điều kiện khả tích phù hợp.

### 13.1. Cách sử dụng

Nếu biết X, ta có thể tính kỳ vọng có điều kiện của Y theo trạng thái X. Sau đó lấy kỳ vọng của kết quả có điều kiện.

Ví dụ, số phép xử lý ở giai đoạn hai Y phụ thuộc kích thước phân vùng X do giai đoạn một tạo ra. Thay vì giả định X và Y độc lập, ta tính:

\[
\mathbb{E}[Y\mid X=x]
\]

cho từng kích thước x, rồi lấy trung bình theo phân bố của X.

### 13.2. Ví dụ rút thẻ không hoàn lại

Một hộp có hai thẻ đỏ và một thẻ xanh. Lấy hai thẻ không hoàn lại.

Đặt X = 1 nếu thẻ đầu đỏ, ngược lại X = 0. Đặt Y = 1 nếu thẻ thứ hai đỏ.

Ta có:

\[
P(X=1)=\frac23,\quad P(X=0)=\frac13
\]

Nếu X = 1, còn một thẻ đỏ và một thẻ xanh:

\[
\mathbb{E}[Y\mid X=1]=\frac12
\]

Nếu X = 0, hai thẻ còn lại đều đỏ:

\[
\mathbb{E}[Y\mid X=0]=1
\]

Do đó:

\[
\mathbb{E}[Y]
=\frac23\cdot\frac12+\frac13\cdot1
=\frac23
\]

Để tính tích:

\[
\mathbb{E}[XY]
=\mathbb{E}[X\mathbb{E}[Y\mid X]]
\]

Vì X chỉ nhận 0 hoặc 1:

\[
\mathbb{E}[XY]
=\frac23\cdot1\cdot\frac12
+\frac13\cdot0\cdot1
=\frac13
\]

Trong khi:

\[
\mathbb{E}[X]\mathbb{E}[Y]
=\frac23\cdot\frac23=\frac49
\]

Hai kết quả khác nhau vì hai lần rút không độc lập.

## 14. Tính tuyến tính trong phân tích xác suất của thuật toán

Trong phân tích thuật toán, một cách phổ biến là biểu diễn đại lượng cần đếm thành tổng các biến chỉ báo.

Ví dụ:

- Tổng số cặp va chạm.
- Tổng số phép so sánh.
- Tổng số lần một phần tử được truy cập.
- Tổng số tác vụ hoàn thành.
- Tổng số trang nhớ được chạm tới.
- Tổng số yêu cầu vượt một ngưỡng.

Nếu \(X=\sum_iI_i\), thì:

\[
\mathbb{E}[X]=\sum_iP(I_i=1)
\]

Ta chỉ cần xác suất từng sự kiện riêng, không cần phân bố chung của tất cả biến chỉ báo.

### 14.1. Vì sao cách này giảm độ khó?

Phân bố của tổng có thể rất phức tạp. Muốn tìm xác suất X nhận từng giá trị, có thể phải xem xét nhiều tổ hợp sự kiện đồng thời.

Nhưng nếu mục tiêu chỉ là kỳ vọng, tính tuyến tính cho phép bỏ qua phần lớn cấu trúc phụ thuộc. Ta tính xác suất từng sự kiện rồi cộng.

Đây là một trong những kỹ thuật hữu ích nhất của phân tích xác suất trong thuật toán.

### 14.2. Khi nào cần biết sự phụ thuộc?

Cần phân tích phụ thuộc khi muốn tính:

- \(\mathbb{E}[XY]\) cho hai đại lượng cùng biến thiên.
- Phương sai của tổng.
- Xác suất tất cả hoặc không có sự kiện nào xảy ra.
- Xác suất ít nhất một sự kiện xảy ra khi các biến cố không độc lập.
- Xác suất vượt ngưỡng hoặc cận đuôi.
- Phân bố đầy đủ của tổng hoặc tích.

Kỳ vọng của tổng đơn giản hơn nhiều đại lượng này.

## 15. Ví dụ đối chiếu: có hoàn lại và không hoàn lại

Một thuật toán lấy hai chỉ số từ tập n phần tử. So sánh hai cách:

- Có hoàn lại: sau lần chọn thứ nhất, chỉ số được đưa trở lại tập trước lần chọn thứ hai.
- Không hoàn lại: chỉ số đã chọn bị loại khỏi tập.

Giả sử S là tập gồm k chỉ số được đánh dấu.

Đặt X = 1 nếu lần chọn thứ nhất thuộc S và Y = 1 nếu lần chọn thứ hai thuộc S.

### 15.1. Chọn có hoàn lại

Hai lần chọn độc lập và đều:

\[
\mathbb{E}[X]=\frac{k}{n},\quad
\mathbb{E}[Y]=\frac{k}{n}
\]

Vì độc lập:

\[
\mathbb{E}[XY]
=\frac{k^2}{n^2}
\]

Đây cũng là xác suất cả hai lần chọn đều thuộc S.

### 15.2. Chọn không hoàn lại

Xác suất cả hai lần đều thuộc S:

\[
\mathbb{E}[XY]
=P(X=1,Y=1)
=\frac{k}{n}\cdot\frac{k-1}{n-1}
\]

Trong khi tích các kỳ vọng biên vẫn là:

\[
\mathbb{E}[X]\mathbb{E}[Y]
=\frac{k^2}{n^2}
\]

Với 0 < k < n và n > 1, hai giá trị thường khác nhau. Việc chọn một phần tử thuộc S làm giảm số phần tử thuộc S còn lại, nên hai biến chỉ báo phụ thuộc âm.

### 15.3. Ý nghĩa đối với thuật toán

Khi phân tích lấy mẫu, shuffle hoặc chọn tập con, phải xác định thao tác có hoàn lại hay không. Hai mô hình có thể có cùng kỳ vọng biên cho từng lượt nhưng kỳ vọng tích và xác suất đồng thời khác nhau.

## 16. Một số quy tắc suy luận an toàn

Có thể dùng các quy tắc sau khi điều kiện tồn tại kỳ vọng được thỏa mãn:

| Biểu thức | Kết luận | Điều kiện |
|---|---|---|
| \(\mathbb{E}[X+Y]\) | \(\mathbb{E}[X]+\mathbb{E}[Y]\) | Các kỳ vọng tồn tại hữu hạn |
| \(\mathbb{E}[aX+b]\) | \(a\mathbb{E}[X]+b\) | Kỳ vọng của X tồn tại |
| \(\mathbb{E}[\sum_iX_i]\) | \(\sum_i\mathbb{E}[X_i]\) | Tổng hữu hạn, kỳ vọng thành phần tồn tại |
| \(\mathbb{E}[XY]\) | \(\mathbb{E}[X]\mathbb{E}[Y]\) | Độc lập và tích khả tích; hoặc có điều kiện khác chứng minh hiệp phương sai bằng 0 |
| \(\mathbb{E}[I_AI_B]\) | \(P(A\cap B)\) | I là biến chỉ báo của A và B |
| \(\mathbb{E}[I_A]\) | \(P(A)\) | I là biến chỉ báo của A |

### 16.1. Quy trình kiểm tra trước khi biến đổi

1. Xác định X và Y đang biểu diễn đại lượng gì.
2. Viết biểu thức gốc trước khi biến đổi.
3. Nếu có phép cộng, áp dụng tính tuyến tính khi kỳ vọng tồn tại.
4. Nếu có phép nhân, kiểm tra độc lập hoặc tính hiệp phương sai.
5. Nếu có nhiều bước phụ thuộc, cân nhắc dùng kỳ vọng có điều kiện.
6. Nếu đại lượng là số sự kiện, thử biểu diễn bằng tổng biến chỉ báo.
7. Nêu rõ giả định xác suất trong kết luận.

## 17. Những lỗi thường gặp

1. **Cho rằng mọi phép toán đều đi qua kỳ vọng.** Kỳ vọng tuyến tính với phép cộng, nhưng không phân phối trực tiếp qua phép nhân.
2. **Nhầm \(\mathbb{E}[XY]\) với \(\mathbb{E}[X]\mathbb{E}[Y]\).** Hai đại lượng chỉ bằng nhau dưới các điều kiện phù hợp.
3. **Cho rằng tính tuyến tính cần độc lập.** Không cần; phụ thuộc không ảnh hưởng công thức kỳ vọng của tổng.
4. **Cho rằng không tương quan là độc lập.** Hiệp phương sai bằng 0 không đủ để kết luận độc lập.
5. **Nhân xác suất của các biến cố phụ thuộc.** Phải dùng xác suất có điều kiện.
6. **Nhầm kỳ vọng số sự kiện với xác suất có ít nhất một sự kiện.** Tổng biến chỉ báo đếm số sự kiện, có thể lớn hơn 1.
7. **Dùng công thức tổng hữu hạn cho tổng có số hạng ngẫu nhiên mà không chứng minh.** Cần dùng biến chỉ báo hoặc định lý phù hợp.
8. **Bỏ qua điều kiện tồn tại kỳ vọng.** Một biến ngẫu nhiên có thể có kỳ vọng vô hạn hoặc không xác định.
9. **Tách tích chi phí mà không kiểm tra quan hệ giữa hai thừa số.** Tải và chi phí mỗi yêu cầu có thể phụ thuộc nhau.
10. **Coi các giai đoạn của chương trình là độc lập vì chạy tuần tự.** Thứ tự thực hiện không quyết định tính độc lập.
11. **Dùng kỳ vọng để suy ra phương sai.** Phương sai của tổng còn chứa hiệp phương sai.
12. **Kết luận từ kỳ vọng sang xác suất vượt ngưỡng.** Kỳ vọng riêng lẻ không cho biết toàn bộ phân bố.
13. **Giả định các biến chỉ báo va chạm độc lập.** Có thể không cần giả định đó để tính kỳ vọng tổng.
14. **Quên rằng tổng và tích có ý nghĩa đơn vị khác nhau.** Hãy kiểm tra đại lượng và đơn vị trước khi diễn giải.

## 18. Bài tập tự kiểm tra

### Bài 1: Tính tuyến tính cơ bản

Cho \(\mathbb{E}[X]=4\) và \(\mathbb{E}[Y]=7\). Tính \(\mathbb{E}[X+Y]\).

**Đáp án:**

\[
\mathbb{E}[X+Y]=4+7=11
\]

Không cần giả định X và Y độc lập.

### Bài 2: Tổng có trọng số

Cho \(\mathbb{E}[X]=3\), \(\mathbb{E}[Y]=5\). Tính \(\mathbb{E}[2X-3Y+4]\).

**Đáp án:**

\[
2\cdot3-3\cdot5+4=-5
\]

### Bài 3: Kỳ vọng của tích

Cho X = Y là biến Bernoulli với xác suất thành công 1/2. Tính \(\mathbb{E}[XY]\) và \(\mathbb{E}[X]\mathbb{E}[Y]\).

**Đáp án:**

Vì X = Y và X chỉ nhận 0 hoặc 1, \(XY=X\). Do đó \(\mathbb{E}[XY]=1/2\), còn tích hai kỳ vọng là \(1/4\). Hai biến phụ thuộc nên không thể tách tích.

### Bài 4: Tích của hai biến độc lập

X và Y độc lập, \(\mathbb{E}[X]=2\), \(\mathbb{E}[Y]=6\). Tính \(\mathbb{E}[XY]\), giả sử tích khả tích.

**Đáp án:**

\[
\mathbb{E}[XY]=2\cdot6=12
\]

### Bài 5: Hiệp phương sai

Cho \(\mathbb{E}[XY]=15\), \(\mathbb{E}[X]=3\), \(\mathbb{E}[Y]=4\). Tính hiệp phương sai.

**Đáp án:**

\[
\operatorname{Cov}(X,Y)=15-3\cdot4=3
\]

Hiệp phương sai dương.

### Bài 6: Biến chỉ báo

A là biến cố có xác suất 0,3. I_A là biến chỉ báo của A. Tính kỳ vọng và phương sai của I_A.

**Đáp án:**

\[
\mathbb{E}[I_A]=0,3
\]

\[
\operatorname{Var}(I_A)=0,3(1-0,3)=0,21
\]

### Bài 7: Số sự kiện

Có ba biến cố với xác suất lần lượt 0,2; 0,4; 0,5. X là số biến cố xảy ra. Tính \(\mathbb{E}[X]\).

**Đáp án:**

\[
\mathbb{E}[X]=0,2+0,4+0,5=1,1
\]

Kết quả lớn hơn 1 là hợp lệ vì X đếm số biến cố xảy ra, không phải biến chỉ báo của hợp.

### Bài 8: Xác suất ít nhất một sự kiện

Vẫn có ba biến cố ở Bài 7. Có thể tính xác suất ít nhất một biến cố xảy ra chỉ từ ba xác suất biên không?

**Đáp án:**

Không nói chung. Cần biết các phần giao hoặc có giả định độc lập. Tổng các xác suất biên chỉ cho kỳ vọng số sự kiện.

### Bài 9: Hai lần lấy không hoàn lại

Hộp có hai thẻ đỏ và một thẻ xanh. X và Y lần lượt là biến chỉ báo lần rút thứ nhất và thứ hai là đỏ. Tính \(\mathbb{E}[XY]\).

**Đáp án:**

\[
\mathbb{E}[XY]=P(\text{cả hai đỏ})
=\frac23\cdot\frac12=\frac13
\]

### Bài 10: Hai lần lấy có hoàn lại

Với cùng hộp, nếu hoàn lại thẻ sau lần rút đầu, xác suất cả hai lần đều đỏ là bao nhiêu?

**Đáp án:**

Hai lần rút độc lập:

\[
\mathbb{E}[XY]=\frac23\cdot\frac23=\frac49
\]

### Bài 11: Số cặp va chạm

Có N khóa băm độc lập và đều vào B bucket. Kỳ vọng số cặp va chạm là bao nhiêu?

**Đáp án:**

Có \(\binom N2\) cặp, mỗi cặp va chạm với xác suất 1/B. Do tính tuyến tính:

\[
\mathbb{E}[X]=\binom N2/B
\]

Không cần giả định mọi biến chỉ báo cặp độc lập.

### Bài 12: Quicksort ngẫu nhiên

Với cặp khóa có hạng i < j, xác suất chúng được so sánh trong randomized quicksort là bao nhiêu?

**Đáp án:**

\[
P(I_{ij}=1)=\frac{2}{j-i+1}
\]

vì một trong hai đầu mút phải là pivot đầu tiên được chọn trong đoạn từ i đến j.

### Bài 13: Không tương quan

X nhận đều -1, 0, 1 và Y = X². X và Y có độc lập không? Có thể có \(\mathbb{E}[XY]=\mathbb{E}[X]\mathbb{E}[Y]\) không?

**Đáp án:**

Không độc lập vì Y được xác định bởi X. Tuy vậy \(\mathbb{E}[X]=0\), \(\mathbb{E}[XY]=\mathbb{E}[X^3]=0\), nên tích hai kỳ vọng cũng bằng 0. Đây là ví dụ phụ thuộc nhưng không tương quan.

### Bài 14: Phương sai của tổng

Cho Var(X)=4, Var(Y)=9 và Cov(X,Y)=2. Tính Var(X+Y).

**Đáp án:**

\[
4+9+2\cdot2=17
\]

Nếu bỏ qua hiệp phương sai, ta sẽ tính sai thành 13.

## 19. Quy trình giải bài toán kỳ vọng

Khi phân tích một thuật toán có nhiều đại lượng ngẫu nhiên, hãy tiến hành theo các bước:

1. Xác định không gian mẫu và nguồn ngẫu nhiên.
2. Định nghĩa rõ từng biến ngẫu nhiên.
3. Viết tổng chi phí hoặc đại lượng cần đo dưới dạng tổng, tích hay hàm khác.
4. Nếu là tổng hữu hạn, dùng tính tuyến tính để tách kỳ vọng.
5. Nếu là tích, xác định phân bố chung hoặc kiểm tra độc lập.
6. Nếu các biến phụ thuộc, dùng hiệp phương sai hoặc kỳ vọng có điều kiện.
7. Nếu cần đếm sự kiện, biểu diễn bằng biến chỉ báo.
8. Nếu số bước ngẫu nhiên, xử lý việc dừng và điều kiện khả tích cẩn thận.
9. Nếu cần phương sai hoặc xác suất vượt ngưỡng, phân tích thêm hiệp phương sai và phân bố.
10. Nêu rõ kết quả phụ thuộc giả định nào và áp dụng cho mô hình nào.

### 19.1. Mẫu trình bày lời giải

Một lời giải rõ ràng có thể trình bày:

- Đặt \(X_i\) là chi phí hoặc biến chỉ báo của bước i.
- Viết tổng cần tính \(T=\sum_iX_i\).
- Áp dụng \(\mathbb{E}[T]=\sum_i\mathbb{E}[X_i]\).
- Tính từng kỳ vọng thành phần từ xác suất tương ứng.
- Nếu xuất hiện tích \(XY\), viết \(\mathbb{E}[XY]=\mathbb{E}[X]\mathbb{E}[Y]+\operatorname{Cov}(X,Y)\).
- Chỉ đặt hiệp phương sai bằng 0 khi đã chứng minh độc lập hoặc không tương quan.
- Kết luận bậc tiệm cận sau khi rút gọn biểu thức.

## 20. Kết luận về kỳ vọng của tổng và kỳ vọng của tích

Kỳ vọng của tổng bằng tổng các kỳ vọng vì phép lấy trung bình có trọng số phân phối qua phép cộng. Tính chất này là tuyến tính và không yêu cầu các biến ngẫu nhiên độc lập. Nó cho phép phân tích tổng chi phí bằng cách chia thuật toán thành các bước hoặc đếm các sự kiện bằng biến chỉ báo, ngay cả khi các bước phụ thuộc nhau.

Kỳ vọng của tích là một vấn đề khác. Nói chung, \(\mathbb{E}[XY]\) khác \(\mathbb{E}[X]\mathbb{E}[Y]\). Công thức hiệp phương sai giải thích phần chênh lệch:

\[
\mathbb{E}[XY]
=\mathbb{E}[X]\mathbb{E}[Y]+\operatorname{Cov}(X,Y)
\]

Độc lập là điều kiện đủ để hiệp phương sai bằng 0 khi các moment cần thiết tồn tại, nhưng không tương quan không đồng nghĩa với độc lập. Khi các biến phụ thuộc, có thể dùng phân bố chung hoặc kỳ vọng có điều kiện để tính đúng.

Trong phân tích thuật toán, hãy tận dụng tính tuyến tính để tính kỳ vọng tổng số phép so sánh, số va chạm và tổng chi phí. Khi biểu thức chứa tích của các đại lượng ngẫu nhiên, cần kiểm tra sự phụ thuộc trước khi tách kỳ vọng. Giữ rõ sự khác biệt này giúp các kết luận về hiệu năng và xác suất có cơ sở toán học chính xác.

