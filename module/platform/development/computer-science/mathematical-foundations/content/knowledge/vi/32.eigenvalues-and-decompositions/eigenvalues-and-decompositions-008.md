# Phân rã giá trị kỳ dị (SVD)

Phân rã giá trị kỳ dị (Singular Value Decomposition, viết tắt SVD) biểu diễn một ma trận bất kỳ thành tích của hai phép biến đổi trực giao và một phép co giãn theo các trục vuông góc. SVD áp dụng cho cả ma trận vuông, chữ nhật, suy biến và không suy biến. Vì vậy, nó là một công cụ trung tâm để hiểu cấu trúc dữ liệu, giải bài toán bình phương tối thiểu, đo độ điều kiện và xấp xỉ ma trận hạng thấp.

Với ma trận thực \(A\) kích thước \(m\times n\), SVD có dạng:

\[
\boxed{A=U\Sigma V^T.}
\]

Các cột của U và V là những vector trực chuẩn; các phần tử khác 0 trên đường chéo của \(\Sigma\) là **giá trị kỳ dị**. Bình phương các giá trị kỳ dị là trị riêng của \(A^TA\) và \(AA^T\). Sắp xếp giá trị kỳ dị theo thứ tự giảm dần giúp nhận biết hướng dữ liệu có năng lượng lớn, xác định hạng và xây dựng xấp xỉ tốt nhất bằng ma trận hạng thấp.

## 1. Vì sao cần SVD?

### 1.1. Giới hạn của phân rã trị riêng

Với ma trận vuông, ta thường tìm trị riêng và vector riêng để hiểu các hướng bất biến của phép biến đổi. Tuy nhiên, nhiều ma trận trong khoa học máy tính là ma trận chữ nhật:

- Ma trận dữ liệu có hàng là quan sát và cột là đặc trưng.
- Ma trận ảnh có số hàng và số cột khác nhau.
- Ma trận biểu diễn ánh xạ từ không gian đầu vào sang không gian đầu ra có số chiều khác nhau.
- Ma trận thiết kế trong hồi quy có số quan sát khác số tham số.

Ma trận chữ nhật không có trị riêng theo định nghĩa thông thường. SVD mở rộng ý tưởng phân rã theo các hướng trực giao cho mọi ma trận thực.

### 1.2. SVD trả lời những câu hỏi nào?

SVD giúp trả lời:

- Ma trận có bao nhiêu hướng độc lập về mặt tuyến tính?
- Hướng nào được ma trận khuếch đại mạnh nhất?
- Dữ liệu có thể được biểu diễn gần đúng bằng ít chiều hơn không?
- Hệ phương trình có nghiệm bình phương tối thiểu nào?
- Vì sao một bài toán số nhạy với sai số đầu vào?
- Thành phần nào của dữ liệu đóng góp nhiều nhất vào biến thiên?

### 1.3. Ma trận như một phép biến đổi

Một ma trận \(A\in\mathbb R^{m\times n}\) định nghĩa ánh xạ tuyến tính:

\[
A:\mathbb R^n\rightarrow\mathbb R^m.
\]

SVD cho biết ánh xạ này tác động lên các hướng trực giao trong không gian đầu vào như thế nào, rồi biểu diễn kết quả theo một hệ trục trực giao trong không gian đầu ra.

## 2. Phát biểu SVD

### 2.1. Dạng đầy đủ

Với mọi ma trận thực \(A\in\mathbb R^{m\times n}\), tồn tại:

\[
U\in\mathbb R^{m\times m},\qquad
V\in\mathbb R^{n\times n},
\]

trong đó U và V là ma trận trực giao:

\[
U^TU=UU^T=I_m,
\qquad
V^TV=VV^T=I_n.
\]

Ma trận \(\Sigma\in\mathbb R^{m\times n}\) có dạng đường chéo chữ nhật, với:

\[
\sigma_1\geq\sigma_2\geq\cdots\geq\sigma_p\geq0,
\qquad p=\min(m,n).
\]

Các \(\sigma_i\) được gọi là giá trị kỳ dị của A. Ta có:

\[
\boxed{A=U\Sigma V^T.}
\]

### 2.2. Ý nghĩa của từng thành phần

- **V:** các vector riêng trực chuẩn của \(A^TA\), biểu diễn những hướng trong không gian đầu vào.
- **\(\Sigma\):** co giãn từng hướng theo hệ số \(\sigma_i\).
- **U:** các vector trực chuẩn trong không gian đầu ra, mô tả hướng kết quả sau phép biến đổi.

Vì U và V trực giao, chúng bảo toàn độ dài và góc. Phần làm thay đổi độ dài là \(\Sigma\).

### 2.3. Dạng mỏng (thin/economy SVD)

Đặt \(p=\min(m,n)\). Có thể chỉ giữ p cột đầu của U và V:

\[
U_p\in\mathbb R^{m\times p},\qquad
V_p\in\mathbb R^{n\times p},
\]

và ma trận đường chéo:

\[
\Sigma_p\in\mathbb R^{p\times p}.
\]

Khi đó:

\[
\boxed{A=U_p\Sigma_pV_p^T.}
\]

Dạng này giảm bộ nhớ khi không cần hoàn thiện các cơ sở trực giao cho toàn bộ không gian.

### 2.4. Dạng compact theo hạng

Nếu:

\[
r=\operatorname{rank}(A),
\]

thì chỉ giữ r giá trị kỳ dị dương:

\[
\boxed{A=U_r\Sigma_rV_r^T,}
\]

trong đó:

\[
U_r\in\mathbb R^{m\times r},\quad
\Sigma_r\in\mathbb R^{r\times r},\quad
V_r\in\mathbb R^{n\times r}.
\]

\(\Sigma_r\) có đường chéo \(\sigma_1,\ldots,\sigma_r>0\). Đây là dạng compact SVD, loại bỏ các hướng có giá trị kỳ dị bằng 0.

### 2.5. Phân biệt ba dạng

| Dạng | Kích thước U | Kích thước \(\Sigma\) | Kích thước V |
|---|---:|---:|---:|
| Đầy đủ | \(m\times m\) | \(m\times n\) | \(n\times n\) |
| Mỏng | \(m\times p\) | \(p\times p\) | \(n\times p\) |
| Compact theo hạng r | \(m\times r\) | \(r\times r\) | \(n\times r\) |

Ở đây \(p=\min(m,n)\), còn r là hạng thực tế của A.

## 3. Giá trị kỳ dị và trị riêng

### 3.1. Ma trận \(A^TA\)

Với \(A\in\mathbb R^{m\times n}\):

\[
A^TA\in\mathbb R^{n\times n}.
\]

Ma trận \(A^TA\) đối xứng vì:

\[
(A^TA)^T=A^TA.
\]

Nó cũng nửa xác định dương. Với mọi vector x:

\[
x^TA^TAx=(Ax)^T(Ax)=\|Ax\|_2^2\geq0.
\]

Do đó mọi trị riêng của \(A^TA\) đều không âm.

### 3.2. Liên hệ với giá trị kỳ dị

Từ SVD:

\[
A=U\Sigma V^T.
\]

Ta có:

\[
\begin{aligned}
A^TA
&=V\Sigma^TU^TU\Sigma V^T\\
&=V(\Sigma^T\Sigma)V^T.
\end{aligned}
\]

Vì U trực giao, \(U^TU=I\). Ma trận \(\Sigma^T\Sigma\) là ma trận đường chéo có các phần tử:

\[
\sigma_1^2,\sigma_2^2,\ldots,\sigma_p^2
\]

và các số 0 còn lại nếu cần. Do đó:

\[
\boxed{\lambda_i(A^TA)=\sigma_i^2}
\]

theo thứ tự tương ứng, kể cả các trị riêng bằng 0.

### 3.3. Ma trận \(AA^T\)

Tương tự:

\[
AA^T=U(\Sigma\Sigma^T)U^T.
\]

Các trị riêng dương của \(AA^T\) và \(A^TA\) giống nhau, chính là:

\[
\sigma_1^2,\ldots,\sigma_r^2.
\]

Hai ma trận có thể có số trị riêng 0 khác nhau vì kích thước lần lượt là m và n.

### 3.4. Vector kỳ dị phải và trái

Các cột \(v_i\) của V được gọi là vector kỳ dị phải. Chúng thỏa:

\[
A^TAv_i=\sigma_i^2v_i.
\]

Với \(\sigma_i>0\), định nghĩa:

\[
\boxed{u_i=\frac{Av_i}{\sigma_i}.}
\]

Các vector \(u_i\) là vector kỳ dị trái và thỏa:

\[
AA^Tu_i=\sigma_i^2u_i.
\]

Các vector trái và phải tương ứng với cùng một giá trị kỳ dị dương.

## 4. Vì sao SVD luôn tồn tại?

### 4.1. Bắt đầu từ định lý phổ

Ma trận \(A^TA\) đối xứng và nửa xác định dương. Theo định lý phổ, tồn tại một cơ sở trực chuẩn gồm các vector riêng \(v_1,\ldots,v_n\):

\[
A^TAv_i=\lambda_i v_i.
\]

Các trị riêng có thể sắp xếp:

\[
\lambda_1\geq\lambda_2\geq\cdots\geq\lambda_n\geq0.
\]

Đặt:

\[
\sigma_i=\sqrt{\lambda_i}.
\]

### 4.2. Xây dựng vector kỳ dị trái

Với mỗi \(\sigma_i>0\), đặt:

\[
u_i=\frac{Av_i}{\sigma_i}.
\]

Kiểm tra tích vô hướng:

\[
\begin{aligned}
u_i^Tu_j
&=\frac{v_i^TA^TAv_j}{\sigma_i\sigma_j}\\
&=\frac{\lambda_jv_i^Tv_j}{\sigma_i\sigma_j}.
\end{aligned}
\]

Vì các vector riêng \(v_i\) trực chuẩn, \(v_i^Tv_j=0\) khi \(i\ne j\), và bằng 1 khi i=j. Khi i=j:

\[
u_i^Tu_i=\frac{\lambda_i}{\sigma_i^2}=1.
\]

Vì vậy các vector \(u_i\) tương ứng với trị riêng dương cũng trực chuẩn.

### 4.3. Hoàn thiện cơ sở

Ta có thể bổ sung các vector trực chuẩn để hoàn thiện các \(u_i\) thành cơ sở trực chuẩn của \(\mathbb R^m\). Các vector tương ứng với trị riêng 0 nằm trong không gian nghiệm của A:

\[
A^TAv_i=0
\Longrightarrow
\|Av_i\|_2^2=0
\Longrightarrow Av_i=0.
\]

Ghép các vector trái, phải và các giá trị kỳ dị theo thứ tự tạo thành U, V và \(\Sigma\), thu được:

\[
A=U\Sigma V^T.
\]

Lập luận này chứng minh SVD tồn tại với mọi ma trận thực có kích thước hữu hạn.

## 5. Diễn giải hình học

### 5.1. Ba bước của phép biến đổi

Với vector \(x\in\mathbb R^n\):

\[
Ax=U\Sigma V^Tx.
\]

Có thể hiểu phép biến đổi theo ba bước:

1. \(V^Tx\): đổi tọa độ sang hệ trục trực chuẩn của các vector kỳ dị phải.
2. \(\Sigma V^Tx\): co giãn từng tọa độ theo giá trị kỳ dị.
3. \(U\Sigma V^Tx\): biểu diễn kết quả trong hệ trục trực chuẩn của không gian đầu ra.

Hai bước đổi hệ trục trực giao không làm thay đổi độ dài. Các giá trị kỳ dị quyết định mức co giãn theo từng hướng.

### 5.2. Ảnh của hình cầu đơn vị

Xét mọi vector x có:

\[
\|x\|_2=1.
\]

Tập các vector \(Ax\) tạo thành một ellipsoid trong không gian đầu ra (hoặc một ellipsoid suy biến nếu A không đủ hạng). Các bán trục chính có độ dài:

\[
\sigma_1,\sigma_2,\ldots,\sigma_r.
\]

Hướng các bán trục là các vector kỳ dị trái \(u_i\); hướng đầu vào tương ứng là \(v_i\).

### 5.3. Độ co giãn lớn nhất và nhỏ nhất

Chuẩn phổ của A:

\[
\boxed{\|A\|_2=\sigma_1.}
\]

Nó là hệ số co giãn lớn nhất:

\[
\max_{\|x\|_2=1}\|Ax\|_2=\sigma_1.
\]

Nếu A có hạng cột đầy đủ, hệ số co giãn nhỏ nhất trên các vector đơn vị là giá trị kỳ dị nhỏ nhất tương ứng với các cột độc lập. Nếu A suy biến theo cột, có hướng khác 0 bị ánh xạ thành 0.

### 5.4. Minh họa bằng phép co giãn

Nếu:

\[
A=
\begin{bmatrix}
3&0\\
0&1
\end{bmatrix},
\]

thì SVD có thể chọn U=V=I và:

\[
\Sigma=
\begin{bmatrix}
3&0\\
0&1
\end{bmatrix}.
\]

Hình tròn đơn vị được biến thành ellipse có bán trục dài 3 theo trục x và bán trục dài 1 theo trục y.

## 6. Ví dụ tính SVD đầy đủ

### 6.1. Ma trận đầu vào

Xét:

\[
A=
\begin{bmatrix}
1&1\\
0&0
\end{bmatrix}.
\]

Ta có:

\[
A^TA=
\begin{bmatrix}
1&1\\
1&1
\end{bmatrix}.
\]

### 6.2. Tìm trị riêng và vector riêng của \(A^TA\)

Phương trình đặc trưng:

\[
\det(A^TA-\lambda I)
=
\begin{vmatrix}
1-\lambda&1\\
1&1-\lambda
\end{vmatrix}
=\lambda(\lambda-2)=0.
\]

Hai trị riêng:

\[
\lambda_1=2,\qquad\lambda_2=0.
\]

Vector riêng trực chuẩn tương ứng có thể chọn:

\[
v_1=\frac1{\sqrt2}
\begin{bmatrix}1\\1\end{bmatrix},
\qquad
v_2=\frac1{\sqrt2}
\begin{bmatrix}-1\\1\end{bmatrix}.
\]

### 6.3. Tính giá trị kỳ dị

\[
\sigma_1=\sqrt2,\qquad\sigma_2=0.
\]

Do đó:

\[
V=
\frac1{\sqrt2}
\begin{bmatrix}
1&-1\\
1&1
\end{bmatrix}.
\]

### 6.4. Tìm vector kỳ dị trái

Với \(\sigma_1>0\):

\[
\begin{aligned}
u_1
&=\frac{Av_1}{\sqrt2}\\
&=\frac1{\sqrt2}
\frac1{\sqrt2}
\begin{bmatrix}2\\0\end{bmatrix}\\
&=\begin{bmatrix}1\\0\end{bmatrix}.
\end{aligned}
\]

Chọn vector trực chuẩn bổ sung:

\[
u_2=\begin{bmatrix}0\\1\end{bmatrix}.
\]

Vì vậy:

\[
U=I_2,\qquad
\Sigma=
\begin{bmatrix}
\sqrt2&0\\
0&0
\end{bmatrix}.
\]

### 6.5. Kiểm tra phân rã

Ta có:

\[
\begin{aligned}
U\Sigma V^T
&=
\begin{bmatrix}
\sqrt2&0\\
0&0
\end{bmatrix}
\frac1{\sqrt2}
\begin{bmatrix}
1&1\\
-1&1
\end{bmatrix}\\
&=
\begin{bmatrix}
1&1\\
0&0
\end{bmatrix}\\
&=A.
\end{aligned}
\]

Phân rã được kiểm tra chính xác.

### 6.6. Nhận xét

Ma trận A có một giá trị kỳ dị dương, nên hạng bằng 1. Cả hai cột của A đều nằm trên cùng một hướng trong không gian đầu ra. Một hướng đầu vào bị triệt tiêu hoàn toàn vì giá trị kỳ dị thứ hai bằng 0.

## 7. Hạng, không gian cột và không gian nghiệm

### 7.1. Hạng từ giá trị kỳ dị

Hạng của A bằng số giá trị kỳ dị dương:

\[
\boxed{
\operatorname{rank}(A)
=\#\{i:\sigma_i>0\}.
}
\]

Trong tính toán dấu phẩy động, giá trị rất nhỏ có thể là hệ quả của sai số làm tròn. Khi đó hạng số (numerical rank) được xác định bằng một ngưỡng dung sai, không nhất thiết bằng cách kiểm tra chính xác khác 0.

### 7.2. Không gian cột

Các vector kỳ dị trái ứng với giá trị kỳ dị dương tạo thành một cơ sở trực chuẩn cho không gian cột của A:

\[
\operatorname{Col}(A)
=\operatorname{span}\{u_1,\ldots,u_r\}.
\]

### 7.3. Không gian hàng

Các vector kỳ dị phải ứng với giá trị kỳ dị dương tạo thành một cơ sở trực chuẩn cho không gian hàng của A:

\[
\operatorname{Row}(A)
=\operatorname{span}\{v_1,\ldots,v_r\}.
\]

### 7.4. Không gian nghiệm phải

Các vector kỳ dị phải ứng với giá trị kỳ dị bằng 0 thỏa:

\[
Av_i=0.
\]

Chúng tạo cơ sở trực chuẩn cho null space:

\[
\mathcal N(A)=\{x:Ax=0\}.
\]

Do đó:

\[
\dim\mathcal N(A)=n-r.
\]

### 7.5. Không gian nghiệm trái

Các vector kỳ dị trái ứng với giá trị kỳ dị bằng 0 thuộc null space của \(A^T\):

\[
\mathcal N(A^T)=\{y:A^Ty=0\}.
\]

Số chiều:

\[
\dim\mathcal N(A^T)=m-r.
\]

SVD cho một cách biểu diễn trực chuẩn đồng thời các không gian cơ bản của ma trận.

## 8. Tổng các thành phần hạng một

### 8.1. Dạng tổng

Từ SVD compact:

\[
A=U_r\Sigma_rV_r^T,
\]

ta có:

\[
\boxed{
A=\sum_{i=1}^{r}\sigma_i u_i v_i^T.
}
\]

Mỗi ma trận \(u_iv_i^T\) có hạng một. Vì vậy SVD biểu diễn A thành tổng các thành phần hạng một có trọng số \(\sigma_i\).

### 8.2. Ý nghĩa

Thành phần thứ nhất:

\[
\sigma_1u_1v_1^T
\]

là thành phần có trọng số lớn nhất. Những thành phần tiếp theo đóng góp theo thứ tự giảm dần giá trị kỳ dị.

Nếu các giá trị kỳ dị giảm nhanh, một số ít thành phần đầu có thể mô tả phần lớn cấu trúc của ma trận.

### 8.3. Ví dụ khái niệm

Trong ma trận ảnh, một số hướng biến thiên có thể chiếm phần lớn cấu trúc thị giác. Giữ các thành phần SVD đầu tiên có thể tạo ra ảnh xấp xỉ tốt với ít tham số hơn. Việc bỏ các thành phần nhỏ có thể làm mất chi tiết, nên mức nén cần cân bằng với sai số chấp nhận được.

## 9. Ma trận giả nghịch đảo Moore–Penrose

### 9.1. Vì sao cần giả nghịch đảo?

Ma trận vuông khả nghịch có nghịch đảo thông thường. Nhưng nhiều ma trận:

- Chữ nhật.
- Không đủ hạng.
- Có nhiều nghiệm cho một hệ.
- Không có nghiệm chính xác cho một vector vế phải.

Trong các trường hợp đó, giả nghịch đảo Moore–Penrose cung cấp một cách tổng quát để xác định nghiệm bình phương tối thiểu và nghiệm có chuẩn nhỏ nhất.

### 9.2. Định nghĩa qua SVD

Với SVD compact:

\[
A=U_r\Sigma_rV_r^T,
\]

định nghĩa:

\[
\boxed{
A^+=V_r\Sigma_r^{-1}U_r^T.
}
\]

Ở đây:

\[
\Sigma_r^{-1}
=\operatorname{diag}
\left(\frac1{\sigma_1},\ldots,\frac1{\sigma_r}\right).
\]

Giả nghịch đảo có kích thước \(n\times m\).

### 9.3. SVD đầy đủ và quy tắc nghịch đảo

Nếu dùng SVD đầy đủ, có thể định nghĩa \(\Sigma^+\) bằng cách chuyển vị ma trận đường chéo chữ nhật và thay mỗi giá trị kỳ dị dương \(\sigma_i\) bằng \(1/\sigma_i\), còn giá trị 0 vẫn bằng 0:

\[
A^+=V\Sigma^+U^T.
\]

### 9.4. Các tính chất Moore–Penrose

Giả nghịch đảo là ma trận duy nhất thỏa bốn điều kiện:

\[
AA^+A=A,
\]

\[
A^+AA^+=A^+,
\]

\[
(AA^+)^T=AA^+,
\]

\[
(A^+A)^T=A^+A.
\]

Hai tích \(AA^+\) và \(A^+A\) là các phép chiếu trực giao lên không gian cột của A và không gian hàng của A tương ứng.

## 10. Giải hệ bình phương tối thiểu bằng SVD

### 10.1. Khi hệ không có nghiệm chính xác

Xét:

\[
Ax=b.
\]

Nếu b không thuộc không gian cột của A, không tồn tại x sao cho \(Ax=b\). Ta tìm nghiệm làm nhỏ nhất sai số:

\[
\boxed{
\min_x\|Ax-b\|_2.
}
\]

Đây là bài toán bình phương tối thiểu.

### 10.2. Nghiệm giả nghịch đảo

Một nghiệm bình phương tối thiểu có chuẩn Euclid nhỏ nhất là:

\[
\boxed{x^+=A^+b.}
\]

Thay SVD compact:

\[
x^+=V_r\Sigma_r^{-1}U_r^Tb.
\]

Có thể diễn giải:

1. Chiếu b lên các hướng \(u_i\).
2. Chia tọa độ theo hướng i cho \(\sigma_i\).
3. Tổ hợp các hướng đầu vào \(v_i\) để tạo x.

### 10.3. Trường hợp có nghiệm chính xác

Nếu hệ nhất quán, \(A^+b\) là nghiệm có chuẩn nhỏ nhất trong tất cả nghiệm chính xác. Nếu nghiệm là duy nhất, nó chính là nghiệm duy nhất.

### 10.4. Trường hợp hệ quá xác định

Khi \(m>n\), thường có nhiều phương trình hơn ẩn. Dữ liệu đo có nhiễu khiến các phương trình không thể cùng thỏa chính xác. SVD tìm vector x làm nhỏ nhất tổng bình phương phần dư:

\[
\|Ax-b\|_2^2
=\sum_{j=1}^{m}(a_j^Tx-b_j)^2.
\]

Đây là nền tảng toán học của hồi quy tuyến tính.

## 11. Độ điều kiện và ổn định số

### 11.1. Số điều kiện theo chuẩn 2

Nếu A có hạng cột đầy đủ, số điều kiện theo chuẩn 2:

\[
\boxed{
\kappa_2(A)=\frac{\sigma_1}{\sigma_n}
}
\]

trong trường hợp \(m\geq n\) và \(\sigma_n>0\).

Nếu ma trận suy biến hoặc thiếu hạng cột, số điều kiện của bài toán nghịch đảo là vô hạn.

### 11.2. Ý nghĩa

- \(\kappa_2(A)\) gần 1: bài toán tương đối ổn định trước nhiễu nhỏ theo chuẩn đang xét.
- \(\kappa_2(A)\) rất lớn: nhiễu nhỏ trong dữ liệu có thể gây thay đổi lớn ở nghiệm.
- \(\sigma_n\) rất nhỏ: có hướng đầu vào bị co giãn mạnh, nên việc đảo phép biến đổi khuếch đại nhiễu.

### 11.3. Ví dụ

Xét:

\[
A=
\begin{bmatrix}
1&0\\
0&10^{-8}
\end{bmatrix}.
\]

Các giá trị kỳ dị là 1 và \(10^{-8}\), nên:

\[
\kappa_2(A)=10^8.
\]

Một sai số nhỏ theo hướng thứ hai có thể bị khuếch đại rất mạnh khi giải hệ hoặc tính nghịch đảo.

### 11.4. Vì sao không nên giải bằng cách tạo \(A^TA\)?

Về lý thuyết, trị riêng của \(A^TA\) cho giá trị kỳ dị. Tuy nhiên:

\[
\kappa_2(A^TA)=\kappa_2(A)^2
\]

khi A có hạng cột đầy đủ. Việc tạo \(A^TA\) có thể làm vấn đề điều kiện xấu đi đáng kể và mất độ chính xác số.

Các thuật toán SVD ổn định thường tránh tạo trực tiếp \(A^TA\) trong quá trình tính phân rã.

### 11.5. Giá trị kỳ dị nhỏ và ngưỡng

Trong máy tính, một giá trị kỳ dị lý thuyết bằng 0 có thể xuất hiện dưới dạng số rất nhỏ do làm tròn. Khi cần xác định hạng số, thường dùng ngưỡng:

\[
\tau=\max(m,n)\,\epsilon_{\text{mach}}\,\sigma_1
\]

hoặc một ngưỡng theo sai số dữ liệu và ứng dụng. Giá trị \(\sigma_i\) nhỏ hơn ngưỡng được xem như 0 trong mô hình tính toán đó.

Ngưỡng cần được chọn theo độ chính xác số và mức nhiễu của dữ liệu; không có một ngưỡng duy nhất phù hợp cho mọi bài toán.

## 12. Xấp xỉ hạng thấp tốt nhất

### 12.1. Cắt cụt SVD

Sắp xếp:

\[
\sigma_1\geq\sigma_2\geq\cdots\geq\sigma_r>0.
\]

Giữ k thành phần đầu:

\[
\boxed{
A_k=\sum_{i=1}^{k}\sigma_i u_i v_i^T
=U_k\Sigma_kV_k^T.
}
\]

Ma trận \(A_k\) có hạng không vượt quá k. Đây gọi là truncated SVD.

### 12.2. Định lý Eckart–Young–Mirsky

Trong tất cả ma trận B có hạng không vượt quá k, \(A_k\) là xấp xỉ tối ưu của A theo chuẩn phổ và chuẩn Frobenius:

\[
\boxed{
\min_{\operatorname{rank}(B)\leq k}
\|A-B\|_2=\sigma_{k+1}.
}
\]

Theo chuẩn Frobenius:

\[
\boxed{
\min_{\operatorname{rank}(B)\leq k}
\|A-B\|_F
=\sqrt{\sum_{i=k+1}^{r}\sigma_i^2}.
}
\]

Đây là lý do SVD được dùng rộng rãi để giảm chiều và nén dữ liệu.

### 12.3. Sai số tương đối

Sai số Frobenius tương đối của xấp xỉ:

\[
\frac{\|A-A_k\|_F}{\|A\|_F}
=
\frac{\sqrt{\sum_{i>k}\sigma_i^2}}
{\sqrt{\sum_{i=1}^{r}\sigma_i^2}}.
\]

Nếu các giá trị kỳ dị giảm nhanh, giữ ít thành phần có thể vẫn giữ được phần lớn năng lượng theo chuẩn Frobenius.

### 12.4. Năng lượng được giữ lại

Vì:

\[
\|A\|_F^2=\sum_{i=1}^{r}\sigma_i^2,
\]

tỷ lệ năng lượng giữ lại khi dùng k thành phần:

\[
\boxed{
\rho_k=
\frac{\sum_{i=1}^{k}\sigma_i^2}
{\sum_{i=1}^{r}\sigma_i^2}.
}
\]

Chọn k sao cho \(\rho_k\) vượt ngưỡng yêu cầu, chẳng hạn 0,95 hoặc 0,99. Đây là tiêu chí thực hành, không thay thế việc kiểm tra sai số theo mục tiêu ứng dụng.

## 13. SVD và phân tích thành phần chính (PCA)

### 13.1. Ma trận dữ liệu

Giả sử X có m hàng là quan sát và n cột là đặc trưng. Trước khi thực hiện PCA, thường trừ trung bình từng cột để tạo ma trận dữ liệu đã được tâm hóa:

\[
X_c=X-\mathbf1\mu^T.
\]

Trong đó \(\mu\) là vector trung bình các đặc trưng.

### 13.2. Phân rã SVD

Thực hiện:

\[
X_c=U\Sigma V^T.
\]

Các cột của V là những hướng trong không gian đặc trưng. Chúng chính là các vector thành phần chính, theo thứ tự phương sai giảm dần.

### 13.3. Liên hệ với ma trận hiệp phương sai

Ma trận hiệp phương sai mẫu:

\[
C=\frac1{m-1}X_c^TX_c.
\]

Thay SVD:

\[
\begin{aligned}
C
&=\frac1{m-1}V\Sigma^TU^TU\Sigma V^T\\
&=V\frac{\Sigma^T\Sigma}{m-1}V^T.
\end{aligned}
\]

Vì vậy trị riêng của C là:

\[
\lambda_i=\frac{\sigma_i^2}{m-1}.
\]

### 13.4. Điểm PCA

Tọa độ của các quan sát trên các thành phần chính:

\[
Z=X_cV=U\Sigma.
\]

Giữ k cột đầu của Z tương ứng với chiếu dữ liệu lên k thành phần chính đầu.

### 13.5. Vì sao thường dùng SVD trực tiếp?

Ta có thể tính trị riêng của \(X_c^TX_c\), nhưng SVD trực tiếp thường ổn định số hơn và tránh bình phương số điều kiện. Vì thế nhiều thư viện PCA sử dụng SVD hoặc thuật toán tương đương.

## 14. Ứng dụng trong khoa học máy tính

### 14.1. Nén ảnh

Ảnh xám có thể biểu diễn bằng ma trận A. Dùng:

\[
A_k=U_k\Sigma_kV_k^T
\]

để xấp xỉ ảnh bằng k thành phần. Thay vì lưu toàn bộ \(mn\) phần tử, có thể lưu:

- k giá trị kỳ dị.
- k vector cột của U.
- k vector cột của V.

Số phần tử cần lưu xấp xỉ:

\[
k(m+n+1).
\]

Nén có lợi khi k đủ nhỏ so với kích thước ảnh và sai số chấp nhận được.

### 14.2. Giảm chiều dữ liệu

Trong học máy, SVD giúp tìm không gian con giữ phần lớn cấu trúc của dữ liệu. Các đặc trưng ban đầu được thay bằng các tọa độ theo những hướng có giá trị kỳ dị lớn.

Giảm chiều có thể giảm chi phí lưu trữ và huấn luyện, nhưng cũng có thể loại bỏ tín hiệu yếu mà vẫn quan trọng cho tác vụ.

### 14.3. Hệ gợi ý

Ma trận người dùng–sản phẩm thường thưa và có nhiều giá trị thiếu. SVD hạng thấp được dùng để tìm biểu diễn ẩn của người dùng và sản phẩm, từ đó dự đoán mức độ quan tâm.

Các hệ gợi ý thực tế thường dùng biến thể phân rã ma trận có regularization và xử lý dữ liệu thiếu, chứ không đơn giản áp dụng SVD chuẩn lên một ma trận đã điền mọi ô.

### 14.4. Tìm kiếm ngữ nghĩa và mô hình không gian tiềm ẩn

Trong phân tích văn bản, ma trận thuật ngữ–tài liệu có thể được xấp xỉ hạng thấp. Những hướng tiềm ẩn giúp biểu diễn quan hệ đồng xuất hiện và cấu trúc chủ đề ở mức khái quát.

### 14.5. Phát hiện bất thường

Nếu dữ liệu bình thường gần nằm trong một không gian con hạng thấp, phần dư:

\[
R=A-A_k
\]

có thể làm nổi bật những mẫu không phù hợp với cấu trúc phổ biến. Đây là một cách xây dựng tín hiệu bất thường, nhưng cần chọn k và ngưỡng theo dữ liệu kiểm định.

### 14.6. Giải hệ và hồi quy

SVD hỗ trợ giải hệ quá xác định, thiếu hạng hoặc gần suy biến bằng giả nghịch đảo và bình phương tối thiểu. Nó cũng giúp chẩn đoán đa cộng tuyến thông qua các giá trị kỳ dị nhỏ.

## 15. Tính toán SVD trong Python

### 15.1. Dùng NumPy

~~~python
import numpy as np

A = np.array([
    [1.0, 1.0],
    [0.0, 0.0],
])

U, s, Vt = np.linalg.svd(A, full_matrices=True)
Sigma = np.zeros_like(A)
np.fill_diagonal(Sigma, s)

reconstructed = U @ Sigma @ Vt

print("U =")
print(U)
print("singular values =", s)
print("V transpose =")
print(Vt)
print("reconstruction error =", np.linalg.norm(A - reconstructed))
~~~

NumPy trả về vector giá trị kỳ dị s và \(V^T\), không trả trực tiếp ma trận \(\Sigma\). Với ma trận chữ nhật, cần tạo \(\Sigma\) có kích thước phù hợp nếu muốn kiểm tra công thức đầy đủ.

### 15.2. Dạng mỏng

~~~python
U, s, Vt = np.linalg.svd(A, full_matrices=False)
~~~

Tham số full_matrices=False trả dạng mỏng, thường tiết kiệm bộ nhớ hơn.

### 15.3. Xấp xỉ hạng k

~~~python
def truncated_svd(A, k):
    U, s, Vt = np.linalg.svd(A, full_matrices=False)
    if not 0 <= k <= len(s):
        raise ValueError("k is outside the available rank range")
    return (U[:, :k] * s[:k]) @ Vt[:k, :]

A_k = truncated_svd(A, k=1)
print(A_k)
~~~

Phép nhân U[:, :k] * s[:k] nhân từng cột của U với giá trị kỳ dị tương ứng. Sau đó nhân với k hàng đầu của \(V^T\).

### 15.4. Giả nghịch đảo

~~~python
x, residuals, rank, singular_values = np.linalg.lstsq(A, b, rcond=None)

# Hoặc:
A_pinv = np.linalg.pinv(A)
x_pinv = A_pinv @ b
~~~

Hàm lstsq giải bài toán bình phương tối thiểu trực tiếp. Hàm pinv tạo giả nghịch đảo dựa trên SVD với ngưỡng loại bỏ các giá trị kỳ dị nhỏ.

### 15.5. Kiểm tra kết quả

~~~python
U, s, Vt = np.linalg.svd(A, full_matrices=False)
A_rebuilt = (U * s) @ Vt

assert np.allclose(A, A_rebuilt)
assert np.allclose(U.T @ U, np.eye(U.shape[1]))
assert np.allclose(Vt @ Vt.T, np.eye(Vt.shape[0]))
~~~

Trong kiểm tra số, dùng allclose với dung sai phù hợp thay vì so sánh số thực bằng dấu bằng tuyệt đối.

## 16. Chi phí tính toán và lựa chọn thuật toán

### 16.1. SVD đầy đủ

SVD đầy đủ có thể tốn nhiều thời gian và bộ nhớ với ma trận lớn. Khi chỉ cần vài thành phần kỳ dị lớn nhất, có thể dùng thuật toán SVD rút gọn hoặc phương pháp lặp.

### 16.2. SVD xấp xỉ

Randomized SVD dùng phép chiếu ngẫu nhiên để tìm không gian con gần đúng chứa các hướng có giá trị kỳ dị lớn. Phương pháp này hữu ích khi ma trận rất lớn, thưa hoặc chỉ cần một số ít thành phần.

Kết quả xấp xỉ cần được đánh giá bằng sai số tái tạo hoặc tiêu chí ứng dụng.

### 16.3. Ma trận thưa

Với ma trận thưa, lưu trữ và thao tác ma trận đặc có thể lãng phí bộ nhớ. Các thuật toán SVD cho ma trận thưa thường chỉ tìm một phần phổ giá trị kỳ dị, dựa trên phép nhân ma trận–vector.

### 16.4. Không nên mặc định tính mọi thành phần

Chọn thuật toán dựa trên mục tiêu:

- Cần toàn bộ phân rã và ma trận vừa phải: SVD đầy đủ hoặc mỏng.
- Chỉ cần k hướng chính: SVD rút gọn.
- Ma trận rất lớn: cân nhắc randomized hoặc iterative SVD.
- Cần nghiệm bình phương tối thiểu: dùng solver ổn định thay vì tự tính nghịch đảo.

## 17. Những lỗi thường gặp

- **Nhầm trị riêng với giá trị kỳ dị:** giá trị kỳ dị luôn không âm và liên hệ với trị riêng của \(A^TA\), \(AA^T\) qua bình phương.
- **Cho rằng chỉ ma trận vuông mới có SVD:** mọi ma trận thực hữu hạn đều có SVD.
- **Nhầm kích thước các ma trận:** U là \(m\times m\), V là \(n\times n\) trong dạng đầy đủ; \(\Sigma\) là \(m\times n\).
- **Quên sắp xếp giá trị kỳ dị:** thông thường phải theo thứ tự giảm dần để xác định các thành phần quan trọng nhất.
- **Dùng \(A^TA\) để tính SVD một cách máy móc:** cách này có thể làm bình phương số điều kiện và giảm ổn định số.
- **Nhầm vector kỳ dị trái và phải:** vector phải thuộc không gian đầu vào; vector trái thuộc không gian đầu ra.
- **Cho rằng mọi giá trị kỳ dị đều dương:** ma trận thiếu hạng có giá trị kỳ dị bằng 0.
- **Đồng nhất hạng đại số với hạng số:** trong dữ liệu dấu phẩy động, cần ngưỡng để phân biệt giá trị rất nhỏ với 0.
- **Cắt cụt quá mạnh:** giảm k làm nén tốt hơn nhưng có thể loại bỏ thông tin quan trọng.
- **Xem SVD là mô hình xác suất:** SVD là phân rã đại số; ý nghĩa thống kê như PCA cần thêm giả định và cách chuẩn hóa dữ liệu.
- **Quên tâm hóa dữ liệu trước PCA:** PCA dựa trên phương sai quanh trung bình, nên thường cần trừ trung bình từng đặc trưng.
- **Nhầm xấp xỉ tốt nhất với xấp xỉ phù hợp mọi mục tiêu:** tối ưu chuẩn Frobenius hoặc phổ không bảo đảm tối ưu theo một hàm mất mát nghiệp vụ khác.
- **Dùng giả nghịch đảo với ngưỡng tùy tiện:** loại bỏ giá trị kỳ dị nhỏ ảnh hưởng đến hạng số và nghiệm; cần xem độ nhiễu và điều kiện bài toán.

## 18. Quy trình làm việc với SVD

Khi phân tích một ma trận:

1. **Kiểm tra kích thước:** xác định A có m hàng và n cột.
2. **Chọn dạng phân rã:** đầy đủ, mỏng hay compact theo hạng.
3. **Tính SVD:** dùng thuật toán số ổn định hoặc thư viện đã kiểm chứng.
4. **Kiểm tra thứ tự:** xác nhận các giá trị kỳ dị không tăng.
5. **Kiểm tra tái tạo:** đánh giá \(\|A-U\Sigma V^T\|\).
6. **Kiểm tra trực chuẩn:** đánh giá \(U^TU\) và \(V^TV\) theo dung sai.
7. **Xác định hạng:** chọn ngưỡng nếu dùng số học dấu phẩy động.
8. **Xác định mục tiêu:** giải hệ, giảm chiều, nén hay phân tích điều kiện.
9. **Chọn số thành phần:** dựa trên phổ giá trị kỳ dị, sai số và tiêu chí thực tế.
10. **Đánh giá kết quả:** kiểm tra phần dư, sai số tái tạo hoặc hiệu năng trên dữ liệu chưa dùng để xây mô hình.

## 19. Tự kiểm tra

1. Phát biểu SVD của ma trận thực \(A\in\mathbb R^{m\times n}\).
2. Kích thước U, \(\Sigma\), V trong SVD đầy đủ là gì?
3. Giá trị kỳ dị liên hệ với trị riêng của \(A^TA\) như thế nào?
4. Vì sao \(A^TA\) luôn nửa xác định dương?
5. Vector kỳ dị phải và trái thuộc những không gian nào?
6. Hạng của A được xác định từ các giá trị kỳ dị ra sao?
7. Diễn giải hình học của \(A=U\Sigma V^T\).
8. Giả nghịch đảo Moore–Penrose được xây dựng từ SVD như thế nào?
9. Nghiệm \(A^+b\) có ý nghĩa gì trong bài toán bình phương tối thiểu?
10. Số điều kiện theo chuẩn 2 liên hệ với giá trị kỳ dị nào?
11. Phát biểu định lý Eckart–Young theo chuẩn Frobenius.
12. PCA liên hệ với SVD của ma trận dữ liệu đã tâm hóa ra sao?
13. Vì sao SVD trực tiếp thường ổn định hơn việc tạo \(A^TA\)?
14. Khi nào nên dùng SVD xấp xỉ?

**Gợi ý trả lời:**

1. \(A=U\Sigma V^T\), với U và V trực giao, \(\Sigma\) đường chéo chữ nhật có giá trị kỳ dị không âm.
2. U: \(m\times m\); \(\Sigma\): \(m\times n\); V: \(n\times n\).
3. \(\sigma_i=\sqrt{\lambda_i(A^TA)}\).
4. Vì \(x^TA^TAx=\|Ax\|_2^2\geq0\) với mọi x.
5. Vector phải thuộc \(\mathbb R^n\), vector trái thuộc \(\mathbb R^m\).
6. Bằng số giá trị kỳ dị dương; trong số học dấu phẩy động dùng ngưỡng để xác định hạng số.
7. Đổi hệ trục trực giao ở đầu vào, co giãn theo các trục chính, rồi đổi hệ trục trực giao ở đầu ra.
8. Nếu \(A=U_r\Sigma_rV_r^T\), thì \(A^+=V_r\Sigma_r^{-1}U_r^T\).
9. Đó là nghiệm bình phương tối thiểu có chuẩn Euclid nhỏ nhất.
10. Với hạng cột đầy đủ và \(m\geq n\), \(\kappa_2(A)=\sigma_1/\sigma_n\).
11. Xấp xỉ hạng k tốt nhất có sai số Frobenius \(\sqrt{\sum_{i>k}\sigma_i^2}\).
12. Nếu \(X_c=U\Sigma V^T\), các cột V là hướng thành phần chính và trị riêng hiệp phương sai là \(\sigma_i^2/(m-1)\).
13. Tạo \(A^TA\) làm bình phương số điều kiện; thuật toán SVD ổn định tránh khuếch đại vấn đề này.
14. Khi ma trận lớn hoặc thưa và chỉ cần một số ít giá trị kỳ dị/hướng chính.

## 20. Kết nối với các chủ đề tiếp theo

SVD mở rộng phân rã theo trị riêng sang mọi ma trận chữ nhật. Các vector kỳ dị tạo cơ sở trực chuẩn cho không gian hàng và không gian cột; giá trị kỳ dị cho biết mức co giãn theo từng hướng. Từ đó có thể xác định hạng, không gian nghiệm, giả nghịch đảo và độ điều kiện của bài toán.

Giữ một số thành phần đầu tạo ra xấp xỉ hạng thấp tốt nhất theo chuẩn phổ và Frobenius. Cấu trúc này kết nối trực tiếp với PCA, nén ảnh, giảm chiều, hệ gợi ý và giải bình phương tối thiểu. Khi triển khai, cần chọn đúng dạng SVD, kiểm tra sai số số và đặt ngưỡng giá trị kỳ dị theo độ chính xác cũng như mục tiêu ứng dụng.
