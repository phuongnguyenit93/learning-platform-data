# Hạng thấp và xấp xỉ ma trận

Một ma trận lớn có thể chứa nhiều hàng hoặc cột gần phụ thuộc nhau. Khi đó, phần lớn thông tin có thể được mô tả bằng một số ít hướng cơ sở, thay vì lưu và xử lý từng phần tử riêng lẻ.

**Xấp xỉ hạng thấp** tìm một ma trận có hạng nhỏ nhưng gần ma trận ban đầu theo một tiêu chí sai số đã chọn. Công cụ trung tâm là phân rã giá trị kỳ dị, hay SVD: nó sắp các thành phần của ma trận theo mức đóng góp và cho một cách cắt bớt có bảo đảm tối ưu trong những chuẩn thông dụng.

Bài học xây dựng biểu diễn hạng thấp, suy ra SVD cắt ngọn, giải thích sai số tối ưu, rồi liên hệ với lưu trữ, phép nhân ma trận–vectơ và dữ liệu. Cần giữ rõ ba câu hỏi: ma trận có hạng chính xác bao nhiêu, có thể xấp xỉ tốt bằng hạng bao nhiêu, và sai số đó có phù hợp với mục tiêu ứng dụng hay không.

## 1. Hạng chính xác và hạng thấp

Cho \(A\in\mathbb R^{m\times n}\). Hạng của \(A\) là số chiều không gian cột, đồng thời bằng số chiều không gian hàng:

\[
\operatorname{rank}(A)=r\le\min(m,n).
\]

Nếu \(r\) nhỏ hơn nhiều so với cả \(m,n\), ta gọi \(A\) là ma trận hạng thấp trong ngữ cảnh bài toán.

Từ “thấp” mang tính tương đối. Hạng 20 có thể rất nhỏ đối với ma trận \(10000\times10000\), nhưng không nhỏ đối với ma trận \(20\times20\).

### 1.1. Biểu diễn bằng nhân tử

Ma trận hạng \(r\) có thể viết:

\[
\boxed{A=XY^T,\qquad
X\in\mathbb R^{m\times r},\quad
Y\in\mathbb R^{n\times r}.}
\]

Các cột của \(X\) có thể được chọn là một cơ sở của không gian cột của \(A\). Mỗi cột của \(A\) là một tổ hợp tuyến tính của cơ sở đó; các hệ số được đặt trong \(Y^T\).

Tổng quát hơn, nếu \(X,Y\) có \(k\) cột thì:

\[
\operatorname{rank}(XY^T)\le k.
\]

Dấu bằng không tự động đúng: nếu các cột phụ thuộc hoặc một nhân tử thiếu hạng, hạng của tích có thể nhỏ hơn \(k\).

### 1.2. Tổng các ma trận hạng một

Viết \(X=[\mathbf x_1\ \cdots\ \mathbf x_r]\), \(Y=[\mathbf y_1\ \cdots\ \mathbf y_r]\), ta có:

\[
A=\sum_{i=1}^r\mathbf x_i\mathbf y_i^T.
\]

Một tích ngoài \(\mathbf x_i\mathbf y_i^T\) có hạng 1 khi cả hai vectơ khác 0. Mọi cột của nó đều là một bội của \(\mathbf x_i\).

Ví dụ:

\[
\begin{pmatrix}1\\2\\3\end{pmatrix}
\begin{pmatrix}4&5\end{pmatrix}
=\begin{pmatrix}4&5\\8&10\\12&15\end{pmatrix}.
\]

Ma trận bên phải có sáu phần tử nhưng mọi hàng và cột được tạo từ một thành phần tích ngoài.

## 2. Hạng đầy đủ vẫn có thể gần hạng thấp

Xét:

\[
A_\varepsilon=\begin{pmatrix}1&0\\0&\varepsilon\end{pmatrix},
\qquad\varepsilon\ne0.
\]

Hạng chính xác bằng 2. Nhưng nếu \(|\varepsilon|\) rất nhỏ so với mức sai số cho phép, ta có thể dùng:

\[
B=\begin{pmatrix}1&0\\0&0\end{pmatrix}
\]

hạng 1 để xấp xỉ. Hai ma trận chỉ khác nhau tại một thành phần nhỏ.

Vì vậy cần phân biệt:

- **Hạng chính xác:** số chiều được xác định bằng các quan hệ đại số chính xác.
- **Khả năng xấp xỉ hạng thấp:** có ma trận hạng nhỏ gần dữ liệu theo chuẩn và dung sai đã chọn hay không.
- **Hạng số:** một khái niệm phụ thuộc ngưỡng, thường đếm các giá trị kỳ dị lớn hơn một dung sai phù hợp.

Một nhiễu rất nhỏ có thể làm ma trận hạng thấp trở thành hạng đầy đủ về mặt đại số. Điều đó không nhất thiết phá hỏng khả năng xấp xỉ tốt bằng ít thành phần.

## 3. Hai chuẩn sai số phổ biến

Muốn nói \(B\) gần \(A\), cần chọn cách đo \(E=A-B\).

### 3.1. Chuẩn Frobenius

\[
\boxed{\|E\|_F=
\sqrt{\sum_{i=1}^m\sum_{j=1}^n e_{ij}^2}.}
\]

Bình phương chuẩn Frobenius là tổng bình phương sai số tại mọi phần tử. Nó cũng bằng tổng bình phương độ dài sai số của các cột.

Nếu muốn giảm tổng sai số bình phương của toàn bộ ma trận, đây là một tiêu chí tự nhiên.

### 3.2. Chuẩn phổ hay chuẩn toán tử 2

\[
\boxed{\|E\|_2=
\max_{\|\mathbf x\|_2=1}\|E\mathbf x\|_2.}
\]

Chuẩn này đo sai số đầu ra lớn nhất trên một đầu vào đơn vị. Nó đặc biệt phù hợp khi ma trận được dùng như một phép biến đổi tuyến tính:

\[
\|(A-B)\mathbf x\|_2\le\|A-B\|_2\|\mathbf x\|_2.
\]

### 3.3. Sai số tuyệt đối và tương đối

Nếu \(A\ne0\), có thể dùng:

\[
\frac{\|A-B\|_F}{\|A\|_F},
\qquad
\frac{\|A-B\|_2}{\|A\|_2}.
\]

Sai số tuyệt đối phụ thuộc thang dữ liệu. Sai số tương đối giúp so sánh với độ lớn của chính ma trận, nhưng vẫn phải gắn với mục tiêu ứng dụng. Với \(A=0\), không chia cho chuẩn của \(A\); khi đó ma trận 0 đã là một biểu diễn hạng 0 chính xác.

Hai chuẩn nêu trên trả lời hai câu hỏi khác nhau: tổng sai số bình phương và sai số tệ nhất của phép biến đổi. Một con số nhỏ trong một chuẩn không nên được diễn giải như bảo đảm mọi tiêu chí khác cũng tốt tương ứng.

## 4. SVD sắp các thành phần theo độ lớn

Đặt \(p=\min(m,n)\). Phân rã giá trị kỳ dị của ma trận thực là:

\[
A=U\Sigma V^T,
\]

trong đó \(U,V\) trực giao và các giá trị kỳ dị được sắp:

\[
\sigma_1\ge\sigma_2\ge\cdots\ge\sigma_p\ge0.
\]

Số giá trị kỳ dị dương bằng hạng \(r\). Dùng các cột tương ứng \(\mathbf u_i,\mathbf v_i\), ta có:

\[
\boxed{A=\sum_{i=1}^r\sigma_i\mathbf u_i\mathbf v_i^T.}
\]

Các vectơ \(\mathbf u_i\) trực chuẩn với nhau; các vectơ \(\mathbf v_i\) cũng trực chuẩn với nhau. SVD không chỉ viết ma trận thành các thành phần hạng một, mà còn chọn các thành phần có cấu trúc trực giao và được xếp theo độ lớn.

Các đẳng thức quan trọng:

\[
A\mathbf v_i=\sigma_i\mathbf u_i,
\qquad
\|A\|_2=\sigma_1,
\qquad
\|A\|_F^2=\sum_{i=1}^p\sigma_i^2.
\]

Vì vậy \(\sigma_i\) đo mức tác động của \(A\) trên một hướng đầu vào đặc biệt \(\mathbf v_i\), còn \(\sigma_i^2\) đo đóng góp của thành phần đó vào bình phương chuẩn Frobenius.

### 4.1. Không nhầm giá trị kỳ dị với trị riêng

SVD áp dụng cả cho ma trận chữ nhật. Giá trị kỳ dị luôn không âm, còn trị riêng có thể âm hoặc phức và chỉ thuộc bài toán ma trận vuông thông thường.

Ví dụ:

\[
A=\begin{pmatrix}0&100\\0&0\end{pmatrix}
\]

có mọi trị riêng bằng 0, nhưng có hạng 1 và giá trị kỳ dị khác 0 bằng 100. Cắt các trị riêng theo độ lớn không thay thế được SVD cho ma trận bất kỳ.

Với ma trận thực đối xứng, giá trị kỳ dị là giá trị tuyệt đối của các trị riêng. Nếu còn nửa xác định dương, giá trị kỳ dị chính là các trị riêng không âm.

## 5. Xấp xỉ bằng SVD cắt ngọn

Với \(0\le k\le r\), giữ \(k\) thành phần đầu:

\[
\boxed{A_k=\sum_{i=1}^k\sigma_i\mathbf u_i\mathbf v_i^T
=U_k\Sigma_kV_k^T.}
\]

Kích thước các nhân tử là:

\[
U_k\in\mathbb R^{m\times k},
\quad\Sigma_k\in\mathbb R^{k\times k},
\quad V_k\in\mathbb R^{n\times k}.
\]

Với \(k\le r\), \(A_k\) có hạng \(k\). Quy ước \(A_0=0\). Khi giữ đủ \(r\) thành phần khác 0, \(A_r=A\).

Nếu \(k\ge r\), ngân sách hạng đó cho phép tái tạo chính xác \(A\); không cần thêm thành phần có giá trị kỳ dị 0.

### 5.1. Sai số là phần bị bỏ

\[
A-A_k=\sum_{i=k+1}^r\sigma_i\mathbf u_i\mathbf v_i^T.
\]

Vì các thành phần SVD trực giao theo tích vô hướng Frobenius:

\[
\boxed{\|A-A_k\|_F^2=\sum_{i=k+1}^p\sigma_i^2.}
\]

Giá trị kỳ dị lớn nhất trong phần bị bỏ là \(\sigma_{k+1}\), nên:

\[
\boxed{\|A-A_k\|_2=\sigma_{k+1}.}
\]

Khi không còn thành phần nào bị bỏ, cả hai sai số bằng 0; có thể quy ước \(\sigma_{p+1}=0\).

### 5.2. Cách nhìn qua phép chiếu

SVD cắt ngọn còn thỏa:

\[
\boxed{A_k=U_kU_k^TA=AV_kV_k^T.}
\]

Biểu thức đầu chiếu mỗi cột của \(A\) lên không gian \(k\) chiều sinh bởi \(\mathbf u_1,\ldots,\mathbf u_k\). Biểu thức sau giữ tác động của \(A\) trên không gian đầu vào sinh bởi \(\mathbf v_1,\ldots,\mathbf v_k\).

Các hướng cơ sở này được suy ra từ toàn bộ ma trận. Chúng không nhất thiết trùng với một tập con các hàng hoặc cột ban đầu.

## 6. Định lý Eckart–Young–Mirsky: tối ưu trong ngân sách hạng

Với \(k<r\), SVD cắt ngọn giải được hai bài toán:

\[
\boxed{\min_{\operatorname{rank}(B)\le k}\|A-B\|_2
=\sigma_{k+1},}
\]

\[
\boxed{\min_{\operatorname{rank}(B)\le k}\|A-B\|_F
=\sqrt{\sum_{i=k+1}^p\sigma_i^2}.}
\]

Một nghiệm tối ưu trong cả hai trường hợp là \(B=A_k\). Nếu \(k\ge r\), giá trị nhỏ nhất bằng 0 và có thể chọn \(B=A\).

Ngân sách là **hạng không quá \(k\)**. Không bắt ma trận xấp xỉ có thêm các hướng không cần thiết khi dữ liệu vốn có hạng thấp hơn.

“Tối ưu” ở đây gắn với chuẩn và tập ràng buộc đã nêu. Định lý không tự nói \(A_k\) tối ưu cho sai số từng phần tử lớn nhất, một tập phần tử quan sát riêng, hoặc mọi mục tiêu dự đoán.

### 6.1. Vì sao không thể làm tốt hơn trong chuẩn phổ?

Lấy một ma trận \(B\) bất kỳ có hạng không quá \(k\). Xét không gian:

\[
W=\operatorname{span}\{\mathbf v_1,\ldots,\mathbf v_{k+1}\}.
\]

Không gian này có số chiều \(k+1\), nên ánh xạ \(B\) khi hạn chế trên \(W\) phải có một vectơ đơn vị \(\mathbf x\in W\) sao cho \(B\mathbf x=0\).

Viết \(\mathbf x=\sum_{i=1}^{k+1}\alpha_i\mathbf v_i\), với \(\sum_i\alpha_i^2=1\). Khi đó:

\[
\|(A-B)\mathbf x\|_2^2
=\|A\mathbf x\|_2^2
=\sum_{i=1}^{k+1}\sigma_i^2\alpha_i^2
\ge\sigma_{k+1}^2.
\]

Do đó \(\|A-B\|_2\ge\sigma_{k+1}\). SVD cắt ngọn đạt đúng cận này, nên là tối ưu.

### 6.2. Ý tưởng cận dưới trong chuẩn Frobenius

Gọi \(P\) là phép chiếu trực giao lên không gian cột của \(B\), có số chiều \(d\le k\). Vì \(PB=B\), sai số chia thành hai phần trực giao:

\[
\|A-B\|_F^2
=\|(I-P)A\|_F^2+\|PA-B\|_F^2
\ge\|(I-P)A\|_F^2.
\]

Một không gian \(d\) chiều không thể giữ quá tổng \(d\) đóng góp lớn nhất \(\sigma_i^2\). Cụ thể:

\[
\|PA\|_F^2
=\sum_{i=1}^r\sigma_i^2\|P\mathbf u_i\|_2^2
\le\sum_{i=1}^k\sigma_i^2.
\]

Ở đây các trọng số \(\|P\mathbf u_i\|^2\) nằm trong \([0,1]\) và có tổng không quá \(d\le k\); muốn tối đa tổng có trọng số, phân bổ vào các \(\sigma_i^2\) lớn nhất.

Vì \(\|(I-P)A\|_F^2=\|A\|_F^2-\|PA\|_F^2\), suy ra:

\[
\|A-B\|_F^2\ge\sum_{i=k+1}^p\sigma_i^2.
\]

Chọn \(P=U_kU_k^T\), \(B=A_k\) đạt dấu bằng.

## 7. Ví dụ tính đầy đủ với hạng một

Cho:

\[
A=\begin{pmatrix}3&1\\1&3\end{pmatrix}.
\]

Ma trận đối xứng xác định dương này có các cặp hướng trực chuẩn:

\[
\mathbf u_1=\mathbf v_1=\frac1{\sqrt2}(1,1)^T,
\qquad\sigma_1=4,
\]

\[
\mathbf u_2=\mathbf v_2=\frac1{\sqrt2}(1,-1)^T,
\qquad\sigma_2=2.
\]

Vì vậy:

\[
A=4\mathbf u_1\mathbf v_1^T+2\mathbf u_2\mathbf v_2^T.
\]

Giữ thành phần đầu:

\[
\boxed{A_1=4\cdot\frac12
\begin{pmatrix}1&1\\1&1\end{pmatrix}
=\begin{pmatrix}2&2\\2&2\end{pmatrix}.}
\]

Ma trận xấp xỉ có hạng 1. Phần sai số:

\[
A-A_1=\begin{pmatrix}1&-1\\-1&1\end{pmatrix}.
\]

Hai chuẩn sai số là:

\[
\|A-A_1\|_F=\sqrt{1+1+1+1}=2,
\qquad\|A-A_1\|_2=2.
\]

Bình phương chuẩn Frobenius ban đầu là \(4^2+2^2=20\), còn phần giữ lại là 16. Vì vậy tỷ lệ năng lượng giữ lại là \(16/20=80\%\).

Sai số Frobenius tương đối là:

\[
\frac2{\sqrt{20}}=\sqrt{0.2}\approx44.7\%.
\]

Giữ 80% năng lượng không có nghĩa sai số tương đối bằng 20%. Năng lượng đang nói về **bình phương** chuẩn.

Ngoài ra, ma trận \(2\times2\) này quá nhỏ để biểu diễn SVD hạng một chắc chắn tiết kiệm lưu trữ. Ví dụ minh họa chất lượng xấp xỉ; hiệu quả lưu trữ cần được tính riêng.

## 8. Chọn k theo mức sai số

Nếu đã có các giá trị kỳ dị, có thể chọn số thành phần theo một tiêu chí cụ thể.

### 8.1. Ngưỡng sai số Frobenius tuyệt đối

Với ngưỡng \(\varepsilon\ge0\), chọn \(k\) nhỏ nhất sao cho:

\[
\sum_{i=k+1}^p\sigma_i^2\le\varepsilon^2.
\]

Khi đó \(\|A-A_k\|_F\le\varepsilon\), và không có xấp xỉ hạng không quá \(k-1\) nào đạt ngưỡng nếu điều kiện tại \(k-1\) còn thất bại.

### 8.2. Tỷ lệ năng lượng giữ lại

Với \(A\ne0\), đặt:

\[
\boxed{\eta_k=
\frac{\sum_{i=1}^k\sigma_i^2}{\sum_{i=1}^p\sigma_i^2}.}
\]

Khi đó:

\[
\boxed{\frac{\|A-A_k\|_F}{\|A\|_F}
=\sqrt{1-\eta_k}.}
\]

Ví dụ giữ 95% năng lượng cho sai số Frobenius tương đối \(\sqrt{0.05}\approx22.4\%\). Muốn sai số tương đối không quá 5%, cần giữ ít nhất:

\[
1-0.05^2=99.75\%
\]

năng lượng.

### 8.3. Ngưỡng sai số phổ

Muốn \(\|A-A_k\|_2\le\varepsilon\), chọn \(k\) sao cho:

\[
\sigma_{k+1}\le\varepsilon.
\]

Nếu xét sai số phổ tương đối với \(A\ne0\), điều kiện là \(\sigma_{k+1}/\sigma_1\le\delta\).

### 8.4. Phổ suy giảm nhanh hay chậm

Nếu các giá trị kỳ dị giảm nhanh, ít thành phần có thể giữ phần lớn năng lượng. Nếu chúng gần bằng nhau, muốn sai số nhỏ có thể phải giữ gần hết.

Ví dụ \(I_n\) có mọi giá trị kỳ dị bằng 1. Với \(k<n\):

\[
\frac{\|I_n-(I_n)_k\|_F}{\|I_n\|_F}
=\sqrt{\frac{n-k}{n}},
\qquad
\|I_n-(I_n)_k\|_2=1.
\]

Trong chuẩn phổ, sai số không giảm xuống dưới 1 cho đến khi giữ đủ \(n\) thành phần. Một ma trận lớn không tự động có khả năng nén tốt bằng hạng thấp.

## 9. Hạng thấp có tiết kiệm tài nguyên không?

### 9.1. Số phần tử cần lưu

Lưu ma trận đặc \(A\) cần \(mn\) số. Lưu SVD cắt ngọn dưới dạng \(U_k\), đường chéo \(\Sigma_k\), \(V_k\) cần:

\[
\boxed{k(m+n+1)}
\]

số, nếu chỉ lưu \(k\) phần tử đường chéo của \(\Sigma_k\). Có thể hấp thụ \(\Sigma_k\) vào một nhân tử để dùng dạng \(XY^T\), cần \(k(m+n)\) số.

Đây là lượng lưu trực tiếp các nhân tử, chưa tính định dạng, chỉ mục, siêu dữ liệu hoặc cách mã hóa số. Nó cũng không phải một khẳng định rằng mọi tham số trong biểu diễn đều độc lập.

Ví dụ ma trận \(1000\times500\) cần 500000 số. Với \(k=10\), ba nhân tử SVD cần:

\[
10(1000+500+1)=15010
\]

số, khoảng 3% số lượng ban đầu. Đổi lại, phải chấp nhận sai số của xấp xỉ hạng 10 và chi phí tạo phân rã.

Nếu \(k\) gần \(\min(m,n)\), lưu nhân tử có thể không tiết kiệm. Ma trận thưa vốn đã có biểu diễn gọn cũng cần được so sánh với dung lượng thưa thực tế, thay vì mặc định dùng \(mn\) làm chi phí lưu.

### 9.2. Nhân với một vectơ

Với \(A_k=U_k\Sigma_kV_k^T\), tính \(A_k\mathbf x\) theo thứ tự:

\[
\mathbf z=V_k^T\mathbf x,
\qquad\mathbf w=\Sigma_k\mathbf z,
\qquad\mathbf y=U_k\mathbf w.
\]

Chi phí vào khoảng \(O(nk+mk)\), thay cho \(O(mn)\) của phép nhân ma trận đặc trực tiếp. Không cần dựng lại toàn bộ \(A_k\) trước khi nhân.

Với mọi đầu vào:

\[
\|A\mathbf x-A_k\mathbf x\|_2
\le\sigma_{k+1}\|\mathbf x\|_2.
\]

Đây là bảo đảm sai số tuyệt đối theo đầu vào. Nó không tự bảo đảm sai số tương đối nhỏ so với \(\|A\mathbf x\|\), vì đầu ra thật có thể rất nhỏ trên một số hướng.

## 10. Khi nghiệm tối ưu không duy nhất

Nếu giá trị kỳ dị tại ranh giới cắt bị lặp, có thể chọn những hướng khác nhau trong không gian kỳ dị tương ứng mà vẫn đạt cùng sai số tối ưu.

Ví dụ với \(A=I_2\), mọi ma trận chiếu trực giao lên một đường qua gốc đều là một xấp xỉ hạng một tối ưu trong cả chuẩn Frobenius và chuẩn phổ. Không có một đường duy nhất được dữ liệu ưu tiên.

Với chuẩn Frobenius, một khoảng cách nghiêm ngặt \(\sigma_k>\sigma_{k+1}\) bảo đảm ma trận SVD cắt ngọn hạng \(k\) là nghiệm tối ưu duy nhất, khi đang cắt trước hết các thành phần khác 0. Nhưng không nên chuyển nguyên kết luận duy nhất đó sang chuẩn phổ.

Ví dụ:

\[
A=\operatorname{diag}(5,2,1),\qquad k=1.
\]

Cả \(\operatorname{diag}(5,0,0)\) và \(\operatorname{diag}(4,0,0)\) đều có hạng 1 và sai số phổ bằng 2, là giá trị tối ưu. Chúng không có cùng sai số Frobenius.

Ngay cả khi ma trận xấp xỉ là duy nhất, dấu của một cặp vectơ kỳ dị có thể đổi đồng thời:

\[
\mathbf u_i\mapsto-\mathbf u_i,
\qquad\mathbf v_i\mapsto-\mathbf v_i,
\]

mà tích ngoài không đổi. Vì vậy không nên kiểm tra hai kết quả bằng cách yêu cầu từng vectơ phải giống hoàn toàn về dấu.

## 11. Liên hệ với PCA và dữ liệu

Giả sử \(X\in\mathbb R^{N\times d}\) có mỗi hàng là một quan sát và các cột đã được trừ trung bình. Viết:

\[
X=U\Sigma V^T.
\]

Các cột của \(V_k\) cho \(k\) hướng chính trong không gian đặc trưng. Tọa độ giảm chiều là:

\[
Z=XV_k=U_k\Sigma_k.
\]

Tái tạo về không gian ban đầu:

\[
\widehat X=ZV_k^T=XV_kV_k^T=X_k.
\]

Vì vậy PCA có thể được hiểu như xấp xỉ hạng thấp của dữ liệu đã định tâm. Nó tối thiểu hóa tổng bình phương sai số tái tạo khi chiếu lên một không gian tuyến tính \(k\) chiều trong hệ tọa độ đã chọn.

Nếu dùng ma trận hiệp phương sai mẫu \(X^TX/(N-1)\), với \(N>1\), các trị riêng tương ứng là \(\sigma_i^2/(N-1)\). Hệ số chung triệt tiêu khi tính tỷ lệ phương sai giải thích, nên tỷ lệ đó trùng với \(\eta_k\).

Định tâm và thang đo ảnh hưởng trực tiếp kết quả. Một đặc trưng đo bằng đơn vị lớn có thể chi phối chuẩn Frobenius. Nếu cần chuẩn hóa đặc trưng, quyết định đó phải gắn với ý nghĩa dữ liệu. Trong một quy trình dự đoán, các tham số định tâm hoặc chuẩn hóa phải được ước lượng từ tập huấn luyện rồi áp dụng nhất quán cho dữ liệu mới.

## 12. Ứng dụng và giới hạn của mô hình hạng thấp

### 12.1. Nén ảnh và tín hiệu

Một kênh ảnh có thể được xem là ma trận. Nếu các giá trị kỳ dị giảm nhanh, giữ một số thành phần có thể giảm lượng lưu nhân tử trong khi vẫn tái tạo được cấu trúc chính.

Tuy nhiên, tối ưu Frobenius không trực tiếp bằng tối ưu chất lượng cảm nhận. Một chi tiết nhỏ nhưng quan trọng có thể có đóng góp bình phương nhỏ. Với ảnh nhiều kênh, cách ghép hoặc xử lý từng kênh cũng là một lựa chọn mô hình.

### 12.2. Giảm nhiễu

Nếu tín hiệu thật gần hạng thấp và nhiễu phân bố trên nhiều hướng, cắt phần đuôi có thể giảm nhiễu. Nhưng “giá trị kỳ dị nhỏ” không tự đồng nghĩa với “nhiễu”. Tín hiệu yếu, hiếm hoặc có ý nghĩa riêng cũng có thể nằm ở phần đó; nhiễu có cấu trúc còn có thể tạo thành phần kỳ dị lớn.

Vì vậy chọn \(k\) cho giảm nhiễu cần thêm giả thiết hoặc bằng chứng về dữ liệu, không chỉ một quy tắc cắt cố định.

### 12.3. Dữ liệu thiếu và các mục tiêu khác

Nếu chỉ quan sát các phần tử trên tập chỉ số \(\Omega\), một mục tiêu có thể là:

\[
\min_{\operatorname{rank}(B)\le k}
\sum_{(i,j)\in\Omega}(a_{ij}-b_{ij})^2.
\]

Đây không phải bài toán Frobenius trên toàn bộ ma trận đã biết. Điền mọi ô thiếu bằng 0 rồi chạy SVD sẽ coi các số 0 đó như dữ liệu quan sát, làm thay đổi bài toán.

Tương tự, nếu cần giữ tính không âm của mọi phần tử, tính thưa hoặc những ràng buộc nghiệp vụ khác, SVD cắt ngọn có thể không thỏa ràng buộc. Tính tối ưu trong lớp ma trận hạng không quá \(k\) không tự mở rộng sang mọi lớp ràng buộc bổ sung.

## 13. Cách tính và các lưu ý số học

Một quy trình toán học cơ bản là:

```text
input: ma trận A, hạng mục tiêu k hoặc ngưỡng sai số
U, s, Vt = SVD(A), với s được sắp giảm dần
nếu chưa có k:
    chọn k nhỏ nhất thỏa tiêu chí sai số đã định
Uk = k cột đầu của U
sk = k giá trị kỳ dị đầu
Vkt = k hàng đầu của Vt
lưu Uk, sk, Vkt
báo cáo k, chuẩn sai số và tỷ lệ năng lượng nếu cần
```

Chú ý \(V^T\) có các vectơ kỳ dị phải theo **hàng**. Cắt \(k\) hàng của \(V^T\) tương ứng cắt \(k\) cột của \(V\).

### 13.1. Không nhất thiết tính toàn bộ SVD

Với ma trận đặc, SVD đầy đủ có chi phí vào khoảng \(O(mn\min(m,n))\). Nếu chỉ cần \(k\) rất nhỏ, các phương pháp SVD một phần, lặp hoặc ngẫu nhiên có thể tiết kiệm hơn tùy cấu trúc và độ chính xác yêu cầu.

Các công thức tối ưu ở trên nói về SVD chính xác. Nếu dùng thuật toán xấp xỉ, cần tính thêm sai số thuật toán và kiểm tra chất lượng các nhân tử thu được.

### 13.2. Không mặc định lập A^T A để lấy SVD

Các giá trị kỳ dị thỏa \(\sigma_i^2\) là các trị riêng của \(A^TA\). Đây là một quan hệ lý thuyết hữu ích, nhưng lập ma trận này có thể làm mất thông tin số ở các thành phần nhỏ: trên phần không suy biến, tỷ số giữa giá trị lớn nhất và nhỏ nhất bị bình phương.

Vì vậy trong tính toán số nên dùng phương pháp SVD hoặc phân rã phù hợp, thay vì tự động lập \(A^TA\) rồi lấy căn nghiệm. Với ma trận lớn hoặc thưa, còn cần xét chi phí lưu và phép nhân.

### 13.3. Kiểm tra kết quả theo đại lượng có ý nghĩa

Có thể kiểm tra tính gần trực chuẩn của \(U_k,V_k\), sai số tái tạo và sự phù hợp giữa chuẩn sai số với phần đuôi giá trị kỳ dị. Khi không muốn dựng lại toàn bộ ma trận, có thể kiểm tra tác động trên vectơ hoặc dùng phương pháp ước lượng sai số thích hợp.

Các vectơ kỳ dị có thể nhạy khi các giá trị kỳ dị gần nhau; không gian mà chúng cùng sinh có thể có ý nghĩa hơn từng vectơ riêng lẻ. Do đó việc so sánh hai phân rã nên chú ý phép chiếu hoặc ma trận tái tạo, cùng dấu và khả năng đổi cơ sở trong các không gian có giá trị lặp.

## 14. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác |
|---|---|
| Ma trận hạng đầy đủ không thể xấp xỉ hạng thấp | Cần xem phần đuôi các giá trị kỳ dị có nhỏ không. |
| Giữ vài hàng hoặc cột đầu là SVD cắt ngọn | Các hướng SVD được chọn từ cấu trúc toàn bộ ma trận. |
| Giữ các trị riêng lớn nhất luôn cho xấp xỉ tối ưu | SVD mới cho bảo đảm với ma trận chữ nhật hoặc tổng quát. |
| Giữ 95% năng lượng nghĩa sai số Frobenius 5% | Sai số tương đối là \(\sqrt{1-0.95}\). |
| Xấp xỉ tối ưu là tối ưu cho mọi mục tiêu | Cần nêu chuẩn và ràng buộc đang dùng. |
| Hạng thấp luôn giảm bộ nhớ | Phải so lượng lưu nhân tử với biểu diễn gốc. |
| Dựng lại A_k rồi mới nhân vectơ mới sử dụng được | Có thể nhân tuần tự qua ba nhân tử. |
| Ma trận lớn chắc chắn nén tốt | Phổ kỳ dị có thể suy giảm chậm hoặc gần phẳng. |
| Thành phần nhỏ luôn là nhiễu | Ý nghĩa tín hiệu còn phụ thuộc dữ liệu và mục tiêu. |
| SVD cắt ngọn tự xử lý đúng mọi ô thiếu | Mục tiêu trên phần quan sát khác mục tiêu Frobenius toàn ma trận. |
| Hai kết quả khác dấu vectơ là hai ma trận khác | Đổi dấu đồng thời một cặp vectơ kỳ dị không đổi tích ngoài. |
| Sai số phép biến đổi nhỏ tuyệt đối bảo đảm đầu ra nào cũng có sai số tương đối nhỏ | Đầu ra thật có thể gần 0; cần phân biệt hai loại sai số. |

## 15. Bài tập tự kiểm tra

### Bài 1: Tính sai số từ phổ kỳ dị

Một ma trận có các giá trị kỳ dị \(10,3,1\). Tính sai số tối ưu hạng không quá 1 và không quá 2 trong hai chuẩn.

**Đối chiếu:** Với \(k=1\), sai số phổ bằng 3, sai số Frobenius bằng \(\sqrt{3^2+1^2}=\sqrt{10}\). Với \(k=2\), cả hai sai số bằng 1.

### Bài 2: Năng lượng và sai số tương đối

Với phổ ở Bài 1, xấp xỉ hạng 2 giữ bao nhiêu năng lượng và có sai số Frobenius tương đối bao nhiêu?

**Đối chiếu:** Tổng năng lượng là 110, phần giữ lại là 109, nên tỷ lệ giữ là \(109/110\approx99.09\%\). Sai số tương đối là \(1/\sqrt{110}\approx9.53\%\).

### Bài 3: Ngưỡng sai số phổ

Các giá trị kỳ dị là \(8,4,0.5,0.1\). Hạng nhỏ nhất để sai số phổ không quá 0.5 là bao nhiêu?

**Đối chiếu:** \(k=2\), vì giá trị bị bỏ lớn nhất là \(\sigma_3=0.5\). Với \(k=1\), sai số tối ưu còn bằng 4.

### Bài 4: Đếm dung lượng

Ma trận \(200\times100\) được xấp xỉ bằng SVD hạng 5. So số phần tử của ma trận đặc với lượng lưu ba nhân tử nếu chỉ lưu đường chéo của \(\Sigma_5\).

**Đối chiếu:** Ma trận đặc cần 20000 số. Nhân tử cần \(5(200+100+1)=1505\) số, chưa tính định dạng và siêu dữ liệu.

### Bài 5: Hạng của tích

Nếu \(X\in\mathbb R^{100\times4}\), \(Y\in\mathbb R^{50\times4}\), có thể kết luận \(XY^T\) luôn có hạng đúng bằng 4 không?

**Đối chiếu:** Chỉ kết luận hạng không quá 4. Ví dụ một cột phụ thuộc có thể làm một nhân tử thiếu hạng. Nếu cả hai nhân tử có hạng cột đầy đủ 4, tích có hạng 4.

### Bài 6: Ma trận khó nén trong chuẩn phổ

Vì sao không có xấp xỉ hạng nhỏ hơn \(n\) của \(I_n\) với sai số phổ nhỏ hơn 1?

**Đối chiếu:** Mọi giá trị kỳ dị của \(I_n\) đều bằng 1, nên định lý cho sai số tối ưu \(\sigma_{k+1}=1\) với mọi \(k<n\).

### Bài 7: Ý nghĩa của dữ liệu thiếu

Một ô trong ma trận chưa được quan sát. Có nên mặc định thay bằng 0 rồi coi SVD cắt ngọn là nghiệm tối ưu cho bài toán trên các ô quan sát không?

**Đối chiếu:** Không. Điền 0 bổ sung một hạng sai số tại ô đó và thay đổi hàm mục tiêu. Định lý xấp xỉ Frobenius cần một ma trận đầy đủ đã được xác định.

### Bài 8: Chặn sai số đầu ra

Biết \(\sigma_{k+1}=0.02\) và \(\|\mathbf x\|_2=5\). Có thể bảo đảm gì về \(\|A\mathbf x-A_k\mathbf x\|_2\)?

**Đối chiếu:** Sai số không quá \(0.02\cdot5=0.1\). Đây là chặn tuyệt đối; chưa đủ kết luận sai số tương đối so với đầu ra thật.

## 16. Những điều cần nắm vững

Biểu diễn hạng thấp viết ma trận bằng một số ít nhân tử hoặc thành phần tích ngoài. Một ma trận có thể có hạng đầy đủ chính xác nhưng vẫn gần một ma trận hạng thấp nếu các giá trị kỳ dị ở phần đuôi đủ nhỏ.

SVD cắt ngọn giữ các thành phần kỳ dị lớn nhất. Nó là một xấp xỉ tối ưu trong chuẩn Frobenius và chuẩn phổ với ràng buộc hạng không quá \(k\); hai sai số lần lượt do tổng bình phương phần đuôi và giá trị kỳ dị bị bỏ lớn nhất quyết định.

Việc chọn hạng cần gắn với chuẩn sai số, thang dữ liệu và chi phí lưu hoặc tính toán. Tỷ lệ năng lượng, độ chính xác dự đoán, chất lượng cảm nhận và khả năng khôi phục tín hiệu là những tiêu chí có liên hệ nhưng không đồng nhất. Một kết luận có ích phải nêu rõ đã giữ bao nhiêu thành phần, sai số được đo thế nào và mô hình hạng thấp phục vụ mục tiêu gì.