# Hạng thấp và xấp xỉ ma trận

Nhiều ma trận trong dữ liệu và tính toán có cấu trúc gần như được tạo bởi một số ít hướng thông tin. Chúng có thể có kích thước rất lớn nhưng phần lớn biến thiên được mô tả bằng một số nhỏ thành phần. **Ma trận hạng thấp** biểu diễn cấu trúc đó; **xấp xỉ ma trận hạng thấp** thay một ma trận bằng một ma trận có hạng nhỏ hơn, sao cho sai khác theo một tiêu chuẩn đã chọn là nhỏ nhất.

Phân rã giá trị kỳ dị (SVD) cung cấp cách xây dựng xấp xỉ hạng thấp tối ưu theo chuẩn Frobenius và chuẩn phổ. Nếu giữ lại \(k\) giá trị kỳ dị lớn nhất, ta thu được xấp xỉ hạng không quá \(k\) với sai số nhỏ nhất trong tất cả ma trận có hạng không quá \(k\). Kết quả này là định lý Eckart–Young–Mirsky.

Trong module COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS, chủ đề này kết nối trị riêng, phân rã ma trận, hạng, không gian con và biểu diễn dữ liệu. Bài học trình bày định nghĩa hạng thấp, phân rã thành tích các ma trận nhỏ, SVD cắt cụt, tiêu chuẩn sai số, cách chọn hạng và ứng dụng trong nén dữ liệu, PCA, hệ gợi ý và xử lý ma trận lớn.

## 1. Hạng của ma trận

Với ma trận \(A\in\mathbb F^{m\times n}\), **hạng** của \(A\), ký hiệu \(\operatorname{rank}(A)\), là số chiều của không gian cột của \(A\). Tương đương, hạng là số chiều của không gian hàng và là số pivot trong dạng bậc thang của ma trận.

\[
\operatorname{rank}(A)\le\min(m,n)
\]

Hạng cho biết có bao nhiêu hướng tuyến tính độc lập được chứa trong các cột hoặc hàng của ma trận.

Ví dụ:

\[
A=
\begin{bmatrix}
1&2&3\\
2&4&6\\
0&1&1
\end{bmatrix}
\]

Hàng thứ hai là hai lần hàng thứ nhất, nên không tạo thêm hướng độc lập. Hàng thứ ba độc lập với hàng thứ nhất. Do đó:

\[
\operatorname{rank}(A)=2
\]

Ma trận có 3 hàng và 3 cột, nhưng chỉ có 2 chiều thông tin tuyến tính độc lập.

### 1.1. Hạng thấp

Một ma trận \(A\in\mathbb R^{m\times n}\) được gọi là **hạng thấp** nếu:

\[
\operatorname{rank}(A)=r
\]

với \(r\) nhỏ so với \(m,n\), thường \(r\ll\min(m,n)\).

"Hạng thấp" là khái niệm tương đối theo kích thước và mục tiêu mô hình. Một ma trận \(10\times10\) hạng 5 không nhất thiết được xem là hạng thấp trong một ứng dụng, trong khi ma trận \(100000\times50000\) hạng 50 có thể là biểu diễn rất gọn.

Ma trận hạng thấp có thể chứa rất nhiều phần tử nhưng phụ thuộc tuyến tính vào một số ít vectơ cơ sở.

### 1.2. Ma trận hạng một

Ma trận khác không có hạng 1 có thể viết thành tích ngoài của hai vectơ:

\[
\boxed{A=\mathbf u\mathbf v^T}
\]

với \(\mathbf u\in\mathbb R^m\), \(\mathbf v\in\mathbb R^n\) khác vectơ không.

Phần tử ở hàng \(i\), cột \(j\) là:

\[
a_{ij}=u_i v_j
\]

Ví dụ:

\[
\begin{bmatrix}
2&4&6\\
3&6&9
\end{bmatrix}
=
\begin{bmatrix}
2\\3
\end{bmatrix}
\begin{bmatrix}
1&2&3
\end{bmatrix}
\]

Mọi hàng là bội của cùng một hàng cơ sở, nên hạng bằng 1.

### 1.3. Phân rã hạng tổng quát

Nếu \(\operatorname{rank}(A)=r\), tồn tại hai ma trận:

\[
B\in\mathbb R^{m\times r},\qquad
C\in\mathbb R^{r\times n}
\]

sao cho:

\[
\boxed{A=BC}
\]

Có thể chọn \(B\) gồm \(r\) cột độc lập tạo cơ sở cho không gian cột của \(A\), còn mỗi cột của \(C\) chứa tọa độ của cột tương ứng của \(A\) theo cơ sở đó.

Chiều ngược lại cũng đúng: nếu \(A=BC\), thì:

\[
\operatorname{rank}(A)\le
\min(\operatorname{rank}(B),\operatorname{rank}(C))
\le r
\]

Vì vậy, hạng của \(A\) chính là số chiều trung gian nhỏ nhất có thể dùng trong một phân rã tích \(BC\).

Phân rã này cho thấy ma trận hạng thấp có thể được lưu bằng hai ma trận nhỏ thay vì lưu toàn bộ \(mn\) phần tử.

## 2. Vì sao xấp xỉ ma trận hạng thấp hữu ích?

Trong thực tế, ma trận dữ liệu thường có hạng đầy đủ về mặt đại số nhưng các giá trị kỳ dị nhỏ cho thấy một số hướng chỉ chứa biến thiên yếu, nhiễu hoặc thông tin ít quan trọng.

Ta tìm một ma trận \(\widehat A\) có hạng không quá \(k\):

\[
\operatorname{rank}(\widehat A)\le k
\]

sao cho \(\widehat A\) gần \(A\) nhất theo một thước đo sai số. Ký hiệu bài toán:

\[
\boxed{
\min_{\operatorname{rank}(X)\le k}
\|A-X\|
}
\]

Dấu chuẩn \(\|\cdot\|\) phải được xác định rõ. Hai lựa chọn phổ biến là:

- Chuẩn Frobenius: tổng bình phương sai số của mọi phần tử.
- Chuẩn phổ: sai số lớn nhất theo tác động lên một vectơ đơn vị.

Xấp xỉ hạng thấp có thể:

- Giảm dung lượng lưu trữ.
- Giảm chi phí tính toán.
- Khử bớt nhiễu hoặc biến thiên nhỏ.
- Tìm các yếu tố tiềm ẩn trong dữ liệu.
- Tạo biểu diễn gọn cho mô hình học máy.

Một xấp xỉ tốt luôn phụ thuộc vào tiêu chuẩn sai số và mục tiêu sử dụng. Hạng nhỏ hơn làm biểu diễn gọn hơn nhưng thường tăng sai số tái tạo.

## 3. Phân rã giá trị kỳ dị (SVD)

Mọi ma trận thực \(A\in\mathbb R^{m\times n}\) đều có phân rã giá trị kỳ dị:

\[
\boxed{A=U\Sigma V^T}
\]

Trong dạng đầy đủ:

- \(U\in\mathbb R^{m\times m}\) là ma trận trực giao.
- \(V\in\mathbb R^{n\times n}\) là ma trận trực giao.
- \(\Sigma\in\mathbb R^{m\times n}\) có các giá trị kỳ dị không âm trên đường chéo chính và bằng 0 ở các vị trí còn lại.

Tính trực giao nghĩa là:

\[
U^TU=UU^T=I_m,\qquad
V^TV=VV^T=I_n
\]

Các giá trị kỳ dị được sắp theo thứ tự giảm dần:

\[
\sigma_1\ge\sigma_2\ge\cdots\ge\sigma_r>0
\]

trong đó \(r=\operatorname{rank}(A)\). Các giá trị kỳ dị còn lại bằng 0.

### 3.1. Dạng tổng các tích hạng một

Gọi \(\mathbf u_i\) là cột thứ \(i\) của \(U\), \(\mathbf v_i\) là cột thứ \(i\) của \(V\). Khi đó:

\[
\boxed{
A=\sum_{i=1}^{r}
\sigma_i\mathbf u_i\mathbf v_i^T
}
\]

Mỗi thành phần \(\sigma_i\mathbf u_i\mathbf v_i^T\) có hạng 1. Ma trận ban đầu là tổng của \(r\) thành phần hạng một trực giao theo cấu trúc SVD.

Các thành phần đầu có giá trị kỳ dị lớn hơn, thường biểu diễn những hướng đóng góp nhiều hơn vào năng lượng bình phương của ma trận.

### 3.2. Liên hệ với trị riêng

SVD liên hệ trực tiếp với phân rã trị riêng:

\[
A^TA=V\Sigma^T\Sigma V^T
\]

và:

\[
AA^T=U\Sigma\Sigma^T U^T
\]

Do đó:

- Các cột của \(V\) là vectơ riêng trực chuẩn của \(A^TA\).
- Các cột của \(U\) là vectơ riêng trực chuẩn của \(AA^T\).
- Bình phương các giá trị kỳ dị là các trị riêng khác 0 tương ứng:

\[
\lambda_i(A^TA)=\sigma_i^2
\]

SVD áp dụng cho cả ma trận chữ nhật, trong khi phân rã trị riêng thông thường yêu cầu ma trận vuông. Đây là lý do SVD rất hữu ích cho ma trận dữ liệu.

### 3.3. SVD rút gọn

Nếu \(r=\operatorname{rank}(A)\), ta chỉ giữ các thành phần khác 0:

\[
A=U_r\Sigma_rV_r^T
\]

với:

\[
U_r\in\mathbb R^{m\times r},\quad
\Sigma_r\in\mathbb R^{r\times r},\quad
V_r\in\mathbb R^{n\times r}
\]

Các cột của \(U_r,V_r\) trực chuẩn và \(\Sigma_r\) chứa các giá trị kỳ dị dương. Dạng này tiết kiệm hơn dạng SVD đầy đủ khi hạng \(r\) nhỏ.

## 4. SVD cắt cụt và xấp xỉ hạng \(k\)

Giả sử:

\[
A=U\Sigma V^T
\]

với các giá trị kỳ dị được sắp giảm dần. Chọn một số nguyên \(k\) thỏa:

\[
0\le k<r
\]

Giữ lại \(k\) thành phần đầu:

\[
\boxed{
A_k=U_k\Sigma_kV_k^T
}
\]

trong đó:

- \(U_k\) gồm \(k\) vectơ kỳ dị trái đầu tiên.
- \(V_k\) gồm \(k\) vectơ kỳ dị phải đầu tiên.
- \(\Sigma_k=\operatorname{diag}(\sigma_1,\ldots,\sigma_k)\).

Ta cũng có:

\[
\boxed{
A_k=\sum_{i=1}^{k}
\sigma_i\mathbf u_i\mathbf v_i^T
}
\]

Vì \(A_k\) là tổng của \(k\) ma trận hạng một nên:

\[
\operatorname{rank}(A_k)\le k
\]

Nếu \(\sigma_k>0\), hạng của \(A_k\) đúng bằng \(k\).

Phần bị bỏ đi là:

\[
A-A_k=
\sum_{i=k+1}^{r}
\sigma_i\mathbf u_i\mathbf v_i^T
\]

Đây là phần dư của xấp xỉ.

### 4.1. Dạng nhân tử gọn

Có thể viết:

\[
A_k=P Q^T
\]

với:

\[
P=U_k\Sigma_k^{1/2},\qquad
Q=V_k\Sigma_k^{1/2}
\]

Khi đó \(P\in\mathbb R^{m\times k}\), \(Q\in\mathbb R^{n\times k}\). Ta chỉ cần lưu \(k(m+n)\) số thay vì \(mn\) số, nếu lưu trực tiếp hai nhân tử này.

Dạng nhân tử hữu ích khi cần tính gần đúng phần tử:

\[
(A_k)_{ij}
=
\sum_{\ell=1}^{k}P_{i\ell}Q_{j\ell}
\]

Không cần dựng toàn bộ ma trận \(A_k\) để tính một số phần tử hoặc điểm số.

## 5. Định lý Eckart–Young–Mirsky

Định lý Eckart–Young–Mirsky khẳng định rằng SVD cắt cụt tạo ra xấp xỉ hạng không quá \(k\) tốt nhất theo chuẩn phổ và chuẩn Frobenius.

Cho \(A\in\mathbb R^{m\times n}\) có các giá trị kỳ dị:

\[
\sigma_1\ge\cdots\ge\sigma_r>0
\]

và \(0\le k<r\). Đặt:

\[
A_k=U_k\Sigma_kV_k^T
\]

Khi đó:

\[
\boxed{
\min_{\operatorname{rank}(X)\le k}
\|A-X\|_2
=
\|A-A_k\|_2
=
\sigma_{k+1}
}
\]

và:

\[
\boxed{
\min_{\operatorname{rank}(X)\le k}
\|A-X\|_F
=
\|A-A_k\|_F
=
\sqrt{\sum_{i=k+1}^{r}\sigma_i^2}
}
\]

Trong đó:

- \(\|\cdot\|_2\) là chuẩn phổ.
- \(\|\cdot\|_F\) là chuẩn Frobenius.

Định lý nói rằng không có ma trận hạng không quá \(k\) nào có sai số nhỏ hơn \(A_k\) theo hai chuẩn trên.

### 5.1. Chuẩn Frobenius

Với ma trận \(M=(m_{ij})\):

\[
\boxed{
\|M\|_F=
\sqrt{\sum_i\sum_jm_{ij}^2}
}
\]

Bình phương chuẩn Frobenius của \(A\) bằng tổng bình phương các giá trị kỳ dị:

\[
\boxed{
\|A\|_F^2=\sum_{i=1}^{r}\sigma_i^2
}
\]

Vì các thành phần SVD trực giao theo tích vô hướng Frobenius, phần dư của SVD cắt cụt có bình phương chuẩn bằng tổng bình phương các giá trị kỳ dị bị bỏ.

Do đó:

\[
\|A-A_k\|_F^2
=
\sum_{i=k+1}^{r}\sigma_i^2
\]

### 5.2. Chuẩn phổ

Chuẩn phổ được định nghĩa:

\[
\boxed{
\|M\|_2=
\max_{\|\mathbf x\|_2=1}
\|M\mathbf x\|_2
}
\]

Chuẩn này bằng giá trị kỳ dị lớn nhất của \(M\). Phần dư \(A-A_k\) có các giá trị kỳ dị còn lại là \(\sigma_{k+1},\ldots,\sigma_r\), nên:

\[
\|A-A_k\|_2=\sigma_{k+1}
\]

Chuẩn phổ đo mức khuếch đại lớn nhất của sai số theo một hướng đầu vào.

### 5.3. Ý nghĩa của định lý

Định lý cho phép trả lời câu hỏi: nếu chỉ được giữ \(k\) hướng tuyến tính, ta có thể tái tạo ma trận tốt nhất đến mức nào?

- Nếu \(\sigma_{k+1}\) nhỏ, sai số lớn nhất theo chuẩn phổ nhỏ.
- Nếu tổng bình phương các giá trị kỳ dị bị bỏ nhỏ, sai số tổng thể theo Frobenius nhỏ.
- Nếu các giá trị kỳ dị giảm rất nhanh, một xấp xỉ hạng thấp có thể giữ lại phần lớn cấu trúc của ma trận.

Định lý bảo đảm tối ưu theo chuẩn đã nêu; nó không nói rằng xấp xỉ sẽ giữ nguyên mọi đặc tính có ý nghĩa trong ứng dụng. Một sai số Frobenius nhỏ vẫn có thể làm thay đổi một số phần tử quan trọng hoặc một quyết định ở ngưỡng.

## 6. Ví dụ tính xấp xỉ hạng thấp

Xét ma trận:

\[
A=
\begin{bmatrix}
3&0\\
0&1
\end{bmatrix}
\]

Đây là ma trận chéo, nên SVD có thể đọc trực tiếp:

\[
U=I_2,\qquad
\Sigma=
\begin{bmatrix}
3&0\\
0&1
\end{bmatrix},\qquad
V=I_2
\]

Các giá trị kỳ dị là:

\[
\sigma_1=3,\qquad \sigma_2=1
\]

Nếu chỉ giữ thành phần đầu, xấp xỉ hạng 1 là:

\[
A_1=
\begin{bmatrix}
3&0\\
0&0
\end{bmatrix}
\]

Sai số:

\[
A-A_1=
\begin{bmatrix}
0&0\\
0&1
\end{bmatrix}
\]

Do đó:

\[
\|A-A_1\|_2=1=\sigma_2
\]

và:

\[
\|A-A_1\|_F=1=\sqrt{\sigma_2^2}
\]

Một cách biểu diễn nhân tử:

\[
A_1=
\begin{bmatrix}3\\0\end{bmatrix}
\begin{bmatrix}1&0\end{bmatrix}
\]

Ma trận ban đầu cần lưu 4 phần tử; nhân tử hạng 1 cần lưu 2+2 phần tử, nên ví dụ rất nhỏ này chưa cho lợi ích nén. Với ma trận lớn, lợi ích xuất hiện khi \(k(m+n)\ll mn\).

## 7. Chọn hạng \(k\)

Hạng \(k\) quyết định sự cân bằng giữa độ gọn và độ chính xác. Không có một giá trị \(k\) đúng cho mọi bài toán.

### 7.1. Chọn theo tỷ lệ năng lượng giữ lại

Năng lượng bình phương của ma trận theo SVD là:

\[
\|A\|_F^2=\sum_{i=1}^{r}\sigma_i^2
\]

Tỷ lệ năng lượng được giữ lại khi chọn hạng \(k\):

\[
\boxed{
\rho_k=
\frac{\sum_{i=1}^{k}\sigma_i^2}
{\sum_{i=1}^{r}\sigma_i^2}
}
\]

Ta có thể chọn \(k\) nhỏ nhất sao cho:

\[
\rho_k\ge\tau
\]

với ngưỡng \(\tau\) do ứng dụng đặt ra, chẳng hạn 0.90, 0.95 hoặc 0.99.

Tỷ lệ này đo phần bình phương chuẩn Frobenius được giữ lại. Nó không phải xác suất hay tỷ lệ thông tin có ý nghĩa phổ quát; cách diễn giải phụ thuộc ý nghĩa các hàng, cột và thang đo dữ liệu.

### 7.2. Chọn theo sai số tuyệt đối

Nếu ứng dụng yêu cầu:

\[
\|A-A_k\|_F\le\varepsilon
\]

thì chọn \(k\) nhỏ nhất thỏa:

\[
\sum_{i=k+1}^{r}\sigma_i^2\le\varepsilon^2
\]

Nếu yêu cầu sai số phổ:

\[
\|A-A_k\|_2\le\varepsilon
\]

thì cần:

\[
\sigma_{k+1}\le\varepsilon
\]

Hai tiêu chí có thể cho các giá trị \(k\) khác nhau.

### 7.3. Chọn theo kiểm định hoặc dữ liệu giữ lại

Trong học máy, mục tiêu thường là khả năng dự đoán trên dữ liệu chưa thấy, không chỉ tái tạo ma trận quan sát. Ta có thể:

1. Thử một dãy giá trị \(k\).
2. Huấn luyện hoặc phân rã trên dữ liệu huấn luyện.
3. Đánh giá lỗi trên tập validation hoặc các phần tử được giữ lại.
4. Chọn \(k\) cho hiệu năng tốt và độ phức tạp chấp nhận được.

Chọn \(k\) chỉ theo tỷ lệ năng lượng có thể giữ nhiều thành phần nhiễu hoặc bỏ qua cấu trúc quan trọng cho tác vụ dự báo.

## 8. Phân rã ma trận thành hai nhân tử hạng thấp

Từ SVD cắt cụt:

\[
A_k=U_k\Sigma_kV_k^T
\]

ta có thể tìm hai nhân tử \(P,Q\) để:

\[
A\approx PQ^T
\]

với \(P\in\mathbb R^{m\times k}\), \(Q\in\mathbb R^{n\times k}\).

Bài toán xấp xỉ có thể được viết:

\[
\boxed{
\min_{P,Q}
\|A-PQ^T\|_F^2
}
\]

Mọi tích \(PQ^T\) có hạng không quá \(k\). Ngược lại, mọi ma trận có hạng không quá \(k\) đều có thể biểu diễn theo dạng này. Vì vậy bài toán nhân tử tương đương với bài toán xấp xỉ hạng không quá \(k\) theo chuẩn Frobenius.

SVD cắt cụt cung một nghiệm tối ưu toàn cục. Trong các bài toán dữ liệu lớn, ta có thể tối ưu trực tiếp \(P,Q\) bằng các phương pháp lặp để tránh tính SVD đầy đủ.

### 8.1. Tính không duy nhất của nhân tử

Nếu \(A_k=PQ^T\) và \(R\in\mathbb R^{k\times k}\) khả nghịch, thì:

\[
A_k=(PR)(QR^{-T})^T
\]

Vì vậy các nhân tử không duy nhất. Nhiều cặp \(P,Q\) khác nhau có thể tạo ra cùng một ma trận xấp xỉ.

Trong mô hình học máy, điều này có nghĩa các tọa độ tiềm ẩn không nhất thiết có cách diễn giải duy nhất nếu không thêm ràng buộc hoặc chuẩn hóa.

### 8.2. Tối ưu hóa trên các phần tử quan sát

Trong dữ liệu thưa, nhiều phần tử của \(A\) không được quan sát. Ta không thể xem các phần tử thiếu là số 0 nếu điều đó không đúng với ý nghĩa dữ liệu.

Gọi \(\Omega\) là tập chỉ số các phần tử quan sát. Một mục tiêu thường dùng là:

\[
\min_{P,Q}
\sum_{(i,j)\in\Omega}
(a_{ij}-\mathbf p_i^T\mathbf q_j)^2
+
\lambda(\|P\|_F^2+\|Q\|_F^2)
\]

Trong đó:

- \(\mathbf p_i^T\) là hàng thứ \(i\) của \(P\).
- \(\mathbf q_j^T\) là hàng thứ \(j\) của \(Q\).
- \(\lambda\ge0\) điều khiển mức regularization.

Đây là mô hình phân rã nhân tử thường gặp trong hệ gợi ý. Nó khác với xấp xỉ SVD thông thường trên toàn bộ ma trận đã biết, vì hàm mất mát chỉ tính trên các phần tử quan sát và có thêm điều chuẩn.

## 9. Nén dữ liệu bằng xấp xỉ hạng thấp

Với ma trận \(A\in\mathbb R^{m\times n}\), lưu trực tiếp cần \(mn\) số. Nếu dùng hai nhân tử kích thước \(m\times k\) và \(n\times k\), cần:

\[
k(m+n)
\]

số.

Xấp xỉ hạng thấp tiết kiệm bộ nhớ khi:

\[
\boxed{k(m+n)<mn}
\]

Ví dụ, ma trận \(10000\times5000\) có 50 triệu phần tử. Nếu chọn \(k=50\), hai nhân tử cần:

\[
50(10000+5000)=750000
\]

phần tử, nhỏ hơn đáng kể so với 50 triệu phần tử ban đầu.

Khi giải nén hoặc truy vấn một phần tử, ta tính:

\[
\widehat a_{ij}=\mathbf p_i^T\mathbf q_j
\]

với chi phí \(O(k)\), không cần dựng toàn bộ ma trận xấp xỉ.

Lợi ích bộ nhớ thực tế còn phụ thuộc kiểu dữ liệu, chi phí lưu chỉ số, độ chính xác số và việc có cần lưu phần dư hay không.

## 10. PCA và xấp xỉ hạng thấp

Phân tích thành phần chính (PCA) liên hệ chặt chẽ với xấp xỉ hạng thấp theo chuẩn Frobenius.

Giả sử dữ liệu được xếp thành ma trận:

\[
X\in\mathbb R^{n\times d}
\]

trong đó mỗi hàng là một quan sát và mỗi cột là một đặc trưng. Để thực hiện PCA theo cách chuẩn, trước hết trừ trung bình từng cột để thu được ma trận đã tâm hóa \(X_c\).

Phân rã:

\[
X_c=U\Sigma V^T
\]

Các cột đầu của \(V\) là những hướng trong không gian đặc trưng có phương sai lớn nhất. Chiếu dữ liệu lên \(k\) hướng đầu:

\[
Z=X_cV_k
\]

Tái tạo dữ liệu:

\[
\widehat X_c=ZV_k^T
= X_cV_kV_k^T
\]

Đây chính là xấp xỉ hạng không quá \(k\) tốt nhất của \(X_c\) theo chuẩn Frobenius.

### 10.1. Phương sai giải thích

Với dữ liệu đã tâm hóa, tổng bình phương sai lệch quanh trung bình là:

\[
\|X_c\|_F^2=\sum_{i=1}^{r}\sigma_i^2
\]

Tỷ lệ phương sai được giải thích bởi \(k\) thành phần đầu là:

\[
\boxed{
\frac{\sum_{i=1}^{k}\sigma_i^2}
{\sum_{i=1}^{r}\sigma_i^2}
}
\]

Nếu dùng ma trận hiệp phương sai \(X_c^TX_c/(n-1)\), các trị riêng của nó bằng \(\sigma_i^2/(n-1)\). Vì vậy tỷ lệ phương sai giải thích vẫn bằng tỷ lệ tổng bình phương giá trị kỳ dị.

Cần tâm hóa dữ liệu trước khi diễn giải SVD như PCA thông thường. SVD của ma trận chưa tâm hóa vẫn cho xấp xỉ hạng thấp tốt nhất, nhưng hướng đầu có thể phản ánh mức trung bình lớn thay vì phương sai quanh trung bình.

## 11. Ứng dụng trong hệ gợi ý

Một ma trận đánh giá người dùng–sản phẩm thường rất thưa:

\[
R\in\mathbb R^{m\times n}
\]

Mỗi hàng biểu diễn một người dùng, mỗi cột biểu diễn một sản phẩm, và \(r_{ij}\) là đánh giá nếu người dùng \(i\) đã đánh giá sản phẩm \(j\).

Mô hình hạng thấp giả định đánh giá có thể xấp xỉ bằng:

\[
\boxed{
\widehat r_{ij}
=
\mathbf p_i^T\mathbf q_j
}
\]

Trong đó:

- \(\mathbf p_i\in\mathbb R^k\) là vectơ tiềm ẩn của người dùng.
- \(\mathbf q_j\in\mathbb R^k\) là vectơ tiềm ẩn của sản phẩm.
- \(k\) nhỏ hơn nhiều so với số người dùng và sản phẩm.

Các chiều tiềm ẩn có thể phản ánh sở thích hoặc thuộc tính không được ghi trực tiếp, nhưng không nhất thiết có diễn giải ngữ nghĩa rõ ràng.

Do dữ liệu chưa quan sát không phải là đánh giá bằng 0, ta thường tối ưu hàm mất mát trên tập đánh giá đã biết, kết hợp regularization để hạn chế overfitting.

## 12. Xấp xỉ hạng thấp và nhiễu

Giả sử dữ liệu quan sát có dạng:

\[
A=L+E
\]

trong đó:

- \(L\) là ma trận hạng thấp thể hiện cấu trúc chính.
- \(E\) là nhiễu hoặc sai lệch.

Nếu các giá trị kỳ dị của \(A\) giảm nhanh, SVD cắt cụt có thể giữ lại các thành phần lớn và loại bỏ các thành phần nhỏ.

Tuy nhiên, không thể mặc định mọi giá trị kỳ dị nhỏ đều là nhiễu. Một hướng có giá trị kỳ dị nhỏ vẫn có thể mang ý nghĩa quan trọng cho tác vụ. Cần kết hợp kiến thức miền, đánh giá trên dữ liệu giữ lại và mục tiêu ứng dụng.

Một mô hình khác là **phân rã hạng thấp cộng thưa**:

\[
A=L+S
\]

với \(L\) hạng thấp và \(S\) thưa (chỉ có ít phần tử khác 0). Mô hình này khác với SVD cắt cụt thông thường: nó cố tách cấu trúc nền hạng thấp khỏi các ngoại lệ hoặc nhiễu thưa.

## 13. Thuật toán tính SVD cắt cụt

### 13.1. Thuật toán khái niệm

Nếu có SVD đầy đủ:

~~~text
truncated_svd(A, k):
    U, singular_values, V = svd(A)

    U_k = first k columns of U
    S_k = diagonal matrix of first k singular_values
    V_k = first k columns of V

    return U_k, S_k, V_k
~~~

Sau đó:

\[
A_k=U_k\Sigma_kV_k^T
\]

hoặc lưu hai nhân tử:

\[
P=U_k\Sigma_k^{1/2},\qquad
Q=V_k\Sigma_k^{1/2}
\]

### 13.2. SVD đầy đủ và SVD cắt cụt

SVD đầy đủ tính mọi thành phần, kể cả những giá trị kỳ dị nhỏ hoặc bằng 0. SVD cắt cụt chỉ tìm \(k\) thành phần lớn nhất.

Với ma trận đặc (dense), thuật toán SVD đầy đủ có chi phí tính toán lớn, thường ở bậc \(O(mn\min(m,n))\). Các thuật toán SVD cắt cụt hoặc lặp có thể tiết kiệm hơn khi \(k\ll\min(m,n)\), đặc biệt với ma trận thưa, nhưng chi phí phụ thuộc cấu trúc ma trận, độ tách biệt của giá trị kỳ dị và độ chính xác yêu cầu.

### 13.3. Phương pháp lặp và SVD ngẫu nhiên

Khi chỉ cần một số nhỏ thành phần đầu, có thể dùng phương pháp lặp như Lanczos hoặc power iteration trên \(A^TA\), hoặc các thuật toán SVD ngẫu nhiên.

Một quy trình SVD ngẫu nhiên khái quát:

1. Sinh ma trận ngẫu nhiên \(\Omega\) có \(k+p\) cột, trong đó \(p\) là số chiều oversampling.
2. Tính \(Y=A\Omega\).
3. Tìm cơ sở trực chuẩn \(Q\) cho không gian cột của \(Y\).
4. Tính ma trận nhỏ \(B=Q^TA\).
5. Phân rã SVD của \(B\).
6. Dùng các thành phần đầu để xấp xỉ SVD của \(A\).

Nếu phổ giảm chậm, có thể lặp power iteration để tăng khả năng bắt các hướng có giá trị kỳ dị lớn. Các phương pháp ngẫu nhiên cần chọn seed, oversampling và số vòng lặp phù hợp; nên kiểm tra sai số xấp xỉ trên dữ liệu hoặc bằng residual.

## 14. Hạng chính xác và hạng số

Trong đại số chính xác, hạng là số pivot khác 0. Nhưng khi dùng số dấu phẩy động, một pivot rất nhỏ có thể xuất hiện do sai số làm tròn hoặc nhiễu dữ liệu.

Vì vậy cần phân biệt:

- **Hạng chính xác:** hạng theo phép toán trên số thực hoặc số hữu tỷ lý tưởng.
- **Hạng số:** số lượng giá trị kỳ dị được xem là đủ lớn so với ngưỡng dung sai.
- **Hạng hiệu dụng:** số chiều được chọn để giữ phần lớn năng lượng hoặc hiệu năng theo mục tiêu ứng dụng.

Một quy tắc thường dùng để ước lượng hạng số là đếm các giá trị kỳ dị thỏa:

\[
\sigma_i>\tau
\]

với ngưỡng \(\tau\) được chọn theo độ chính xác máy, kích thước ma trận và mức nhiễu. Một ngưỡng tự động phổ biến có dạng:

\[
\tau=\max(m,n)\,\epsilon_{mach}\,\sigma_1
\]

trong đó \(\epsilon_{mach}\) là độ chính xác máy. Trong dữ liệu thực, ngưỡng dựa trên nhiễu hoặc mục tiêu thống kê thường phù hợp hơn ngưỡng số học thuần túy.

Ma trận có thể có hạng đầy đủ về mặt chính xác nhưng gần hạng thấp nếu nhiều giá trị kỳ dị rất nhỏ so với \(\sigma_1\).

## 15. Những lưu ý về sai số và diễn giải

1. **Chuẩn sai số:** xấp xỉ tối ưu theo chuẩn Frobenius chưa chắc tối ưu theo một hàm mất mát khác.
2. **Thang đo đặc trưng:** nếu các cột có đơn vị hoặc độ lớn rất khác nhau, cần cân nhắc chuẩn hóa trước khi phân rã.
3. **Giá trị kỳ dị lặp:** nếu \(\sigma_k=\sigma_{k+1}\), xấp xỉ tối ưu hạng \(k\) có thể không duy nhất, dù sai số tối ưu vẫn xác định.
4. **Vectơ kỳ dị không duy nhất:** trong không gian ứng với giá trị kỳ dị lặp, cơ sở trực chuẩn có thể được xoay mà vẫn biểu diễn cùng ma trận.
5. **Dữ liệu thiếu:** không được tự động xem giá trị thiếu là 0; cần mô hình hóa tập phần tử quan sát.
6. **Nhiễu:** thành phần nhỏ có thể là nhiễu, nhưng cũng có thể chứa thông tin quan trọng.
7. **Tái tạo và dự báo:** lỗi tái tạo nhỏ không bảo đảm dự báo tốt trên dữ liệu mới.
8. **Sai số số học:** với ma trận kém điều kiện, cần dùng thuật toán phân rã ổn định và kiểm tra residual.
9. **Tính không duy nhất của nhân tử:** \(P,Q\) có thể thay đổi qua biến đổi khả nghịch mà tích \(PQ^T\) không đổi.
10. **Hạng \(k\):** chọn quá nhỏ gây underfitting; chọn quá lớn giảm lợi ích nén và có thể giữ lại nhiễu.

## 16. Quy trình xây dựng xấp xỉ hạng thấp

Khi cần xấp xỉ một ma trận dữ liệu, hãy làm theo các bước:

1. **Xác định dữ liệu:** ma trận đặc, thưa, có phần tử thiếu hay có cấu trúc theo hàng/cột?
2. **Chọn mục tiêu:** nén lưu trữ, khử nhiễu, tái tạo, dự báo hay giảm chiều?
3. **Chọn chuẩn sai số:** Frobenius, phổ hoặc hàm mất mát riêng trên phần tử quan sát.
4. **Tiền xử lý:** cân nhắc tâm hóa, chuẩn hóa hoặc xử lý ngoại lệ theo ý nghĩa dữ liệu.
5. **Tính SVD hoặc SVD xấp xỉ:** lấy các giá trị kỳ dị và vectơ kỳ dị đầu.
6. **Chọn \(k\):** dùng tỷ lệ năng lượng, ngưỡng sai số hoặc đánh giá validation.
7. **Tạo \(A_k\) hoặc nhân tử \(P,Q\):** không cần dựng toàn bộ ma trận nếu chỉ truy vấn từng phần tử.
8. **Đánh giá sai số:** tính chuẩn Frobenius, chuẩn phổ nếu khả thi hoặc lỗi trên phần tử giữ lại.
9. **Kiểm tra mục tiêu ứng dụng:** đánh giá dự báo, khả năng khôi phục hoặc hiệu năng downstream.
10. **Báo cáo:** nêu \(k\), tỷ lệ năng lượng, sai số, bộ nhớ và thuật toán phân rã.

### 16.1. Bảng chọn phương pháp

| Mục tiêu | Cách tiếp cận |
|---|---|
| Xấp xỉ tối ưu theo Frobenius | SVD cắt cụt |
| Giới hạn sai số lớn nhất theo chuẩn phổ | SVD cắt cụt và kiểm tra \(\sigma_{k+1}\) |
| Ma trận rất lớn, chỉ cần vài thành phần đầu | SVD cắt cụt lặp hoặc ngẫu nhiên |
| Dữ liệu có phần tử thiếu | Phân rã nhân tử trên phần tử quan sát hoặc matrix completion |
| Tìm thành phần chính của dữ liệu | Tâm hóa rồi dùng PCA/SVD |
| Tách cấu trúc nền và ngoại lệ thưa | Mô hình low-rank plus sparse |
| Chỉ cần lưu trữ gọn | Lưu hai nhân tử \(P,Q\) |

## 17. Những lỗi thường gặp

1. **Nhầm hạng thấp với ma trận có ít phần tử khác 0:** hạng thấp nói về phụ thuộc tuyến tính giữa hàng/cột, không phải số phần tử khác 0.
2. **Cho rằng ma trận dữ liệu luôn có hạng thấp chính xác:** nhiều ma trận chỉ gần hạng thấp, với một số giá trị kỳ dị nhỏ.
3. **Cắt cụt theo số hàng hoặc cột tùy ý:** SVD chọn các hướng theo giá trị kỳ dị, không phải chỉ giữ một phần hàng/cột.
4. **Nhầm chuẩn Frobenius với chuẩn phổ:** hai chuẩn đo sai số khác nhau và có công thức tối ưu tương ứng.
5. **Quên bình phương giá trị kỳ dị khi tính năng lượng:** năng lượng Frobenius là tổng \(\sigma_i^2\), không phải tổng \(\sigma_i\).
6. **Xem tỷ lệ năng lượng là xác suất:** đó là tỷ lệ bình phương chuẩn, không phải xác suất giải thích phổ quát.
7. **Dùng SVD thông thường khi có dữ liệu thiếu:** cần xác định rõ phần tử thiếu và hàm mất mát.
8. **Tâm hóa sai khi làm PCA:** PCA chuẩn thường tâm hóa từng đặc trưng trước khi phân tích.
9. **Chọn \(k\) chỉ theo tái tạo:** mục tiêu dự báo có thể cần \(k\) khác với mục tiêu nén.
10. **Cho rằng nhân tử \(P,Q\) là duy nhất:** có nhiều cặp nhân tử tạo cùng tích.
11. **Nhầm hạng số với hạng chính xác:** ngưỡng dung sai ảnh hưởng đến hạng được báo cáo trong số học dấu phẩy động.
12. **Bỏ qua chi phí phân rã:** SVD đầy đủ có thể quá tốn kém với ma trận rất lớn; cần cân nhắc phương pháp cắt cụt hoặc ngẫu nhiên.

## 18. Bài tập tự kiểm tra

**Bài 1.** Hạng của ma trận cho biết điều gì?

**Đáp án:** Số chiều của không gian cột, tương đương không gian hàng, hay số hướng tuyến tính độc lập trong ma trận.

**Bài 2.** Ma trận hạng một khác không có thể viết dưới dạng nào?

**Đáp án:**

\[
A=\mathbf u\mathbf v^T
\]

với hai vectơ khác không.

**Bài 3.** Viết SVD của một ma trận thực.

**Đáp án:**

\[
A=U\Sigma V^T
\]

trong đó \(U,V\) trực giao và \(\Sigma\) chứa các giá trị kỳ dị không âm.

**Bài 4.** Xấp xỉ hạng \(k\) từ SVD được xây dựng như thế nào?

**Đáp án:** Giữ \(k\) giá trị kỳ dị lớn nhất cùng các vectơ kỳ dị tương ứng:

\[
A_k=U_k\Sigma_kV_k^T
\]

**Bài 5.** Sai số tối ưu theo chuẩn phổ là bao nhiêu?

**Đáp án:**

\[
\min_{\operatorname{rank}(X)\le k}\|A-X\|_2
=\sigma_{k+1}
\]

**Bài 6.** Sai số tối ưu theo chuẩn Frobenius là bao nhiêu?

**Đáp án:**

\[
\min_{\operatorname{rank}(X)\le k}\|A-X\|_F
=
\sqrt{\sum_{i=k+1}^{r}\sigma_i^2}
\]

**Bài 7.** Tỷ lệ năng lượng được giữ lại khi chọn \(k\) thành phần là gì?

**Đáp án:**

\[
\rho_k=
\frac{\sum_{i=1}^{k}\sigma_i^2}
{\sum_{i=1}^{r}\sigma_i^2}
\]

**Bài 8.** Vì sao không nên mặc định các phần tử thiếu trong ma trận đánh giá bằng 0?

**Đáp án:** Vì thiếu quan sát không có nghĩa là giá trị thực bằng 0. Cần dùng mô hình chỉ tính lỗi trên các phần tử đã quan sát hoặc một mô hình dữ liệu thiếu phù hợp.

**Bài 9.** Nếu \(\sigma_k=\sigma_{k+1}\), điều gì có thể xảy ra?

**Đáp án:** Xấp xỉ hạng \(k\) tối ưu có thể không duy nhất vì có thể chọn các hướng khác nhau trong không gian kỳ dị có cùng giá trị; sai số tối ưu vẫn bằng các công thức Eckart–Young–Mirsky.

**Bài 10.** Khi dùng PCA, vì sao thường phải tâm hóa dữ liệu trước?

**Đáp án:** Để các thành phần chính mô tả phương sai quanh trung bình thay vì bị chi phối bởi mức trung bình của từng đặc trưng.

## Kết luận

Xấp xỉ hạng thấp thay ma trận lớn bằng một ma trận có số chiều tuyến tính nhỏ hơn. SVD phân rã ma trận thành các thành phần hạng một có trọng số là giá trị kỳ dị; giữ lại \(k\) thành phần đầu tạo ra:

\[
A_k=U_k\Sigma_kV_k^T
\]

Theo định lý Eckart–Young–Mirsky, đây là xấp xỉ hạng không quá \(k\) tối ưu theo chuẩn phổ và chuẩn Frobenius:

\[
\|A-A_k\|_2=\sigma_{k+1},\qquad
\|A-A_k\|_F=
\sqrt{\sum_{i=k+1}^{r}\sigma_i^2}
\]

Các nhân tử nhỏ \(P,Q\) cho phép lưu trữ và tính toán gọn hơn. PCA, nén dữ liệu, hệ gợi ý, khử nhiễu và phân tích ma trận lớn đều khai thác cấu trúc này.

Khi áp dụng, cần xác định chuẩn sai số, chọn hạng \(k\) theo mục tiêu, phân biệt hạng chính xác với hạng số, và bảo toàn cấu trúc dữ liệu thiếu hoặc phụ thuộc. Một xấp xỉ có sai số tái tạo nhỏ là cơ sở toán học hữu ích, nhưng chất lượng cuối cùng vẫn cần được đánh giá theo tác vụ thực tế.
