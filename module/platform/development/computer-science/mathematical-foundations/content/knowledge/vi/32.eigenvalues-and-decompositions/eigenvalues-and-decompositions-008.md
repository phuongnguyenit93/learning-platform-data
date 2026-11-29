# Phân rã giá trị kỳ dị (SVD)

Một ma trận biểu diễn một ánh xạ tuyến tính từ không gian đầu vào sang không gian đầu ra. Phân rã giá trị kỳ dị, viết tắt là **SVD** từ *Singular Value Decomposition*, tìm những hệ tọa độ trực chuẩn trong đó ánh xạ ấy trở thành các phép co giãn độc lập.

Điểm mạnh của SVD là áp dụng được cho mọi ma trận thực, kể cả ma trận chữ nhật hoặc thiếu hạng. Từ cùng một phân rã, ta có thể đọc hạng, tìm các hướng bị triệt tiêu, xây dựng giả nghịch đảo, giải bình phương tối thiểu và tạo xấp xỉ hạng thấp.

Bài học tập trung vào ý nghĩa đại số và hình học của phân rã, đồng thời nối các công thức với những thao tác thường gặp khi xử lý dữ liệu và giải hệ trong khoa học máy tính.

## 1. Bài toán và ký hiệu

Xét

\[
A\in\mathbb R^{m\times n},
\qquad
A:\mathbb R^n\to\mathbb R^m.
\]

Đầu vào có \(n\) tọa độ, đầu ra có \(m\) tọa độ. Hai không gian có thể khác số chiều, nên không thể mặc nhiên dùng một cơ sở chung cho cả hai phía.

Ký hiệu:

| Ký hiệu | Ý nghĩa |
|---|---|
| \(A^T\) | Ma trận chuyển vị của \(A\) |
| \(\operatorname{rank}(A)\) | Số chiều không gian ảnh của \(A\) |
| \(\ker A\) | Tập các vectơ \(x\) thỏa \(Ax=0\) |
| \(\|x\|_2\) | Chuẩn Euclid của vectơ \(x\) |
| \(p=\min(m,n)\) | Số vị trí đường chéo có thể có của ma trận chữ nhật |
| \(r=\operatorname{rank}(A)\) | Hạng của \(A\), với \(0\le r\le p\) |

Ma trận vuông \(Q\) là **trực giao** nếu \(Q^TQ=I\). Các cột của nó tạo thành cơ sở trực chuẩn, và \(Q^{-1}=Q^T\). Nhân với \(Q\) bảo toàn chuẩn Euclid.

Bài xét trường số thực. Với ma trận phức, công thức tương ứng dùng chuyển vị liên hợp thay cho chuyển vị và ma trận unitary thay cho ma trận trực giao.

## 2. Phát biểu của phân rã SVD đầy đủ

Với mọi \(A\in\mathbb R^{m\times n}\), tồn tại phân rã

\[
\boxed{A=U\Sigma V^T,}
\]

trong đó:

\[
U\in\mathbb R^{m\times m},\qquad
\Sigma\in\mathbb R^{m\times n},\qquad
V\in\mathbb R^{n\times n}.
\]

Hai ma trận \(U,V\) trực giao:

\[
U^TU=I_m,\qquad V^TV=I_n.
\]

Ma trận \(\Sigma\) là đường chéo chữ nhật. Các phần tử đường chéo được chọn không âm và sắp theo thứ tự

\[
\sigma_1\ge\sigma_2\ge\cdots\ge\sigma_p\ge0.
\]

Những số \(\sigma_i\) là **giá trị kỳ dị** của \(A\). Nếu \(A\) có hạng \(r>0\), thì

\[
\sigma_1\ge\cdots\ge\sigma_r>0,
\qquad
\sigma_{r+1}=\cdots=\sigma_p=0.
\]

Viết các cột

\[
U=[u_1\ \cdots\ u_m],
\qquad
V=[v_1\ \cdots\ v_n].
\]

Các \(u_i\) là **vectơ kỳ dị trái**, thuộc không gian đầu ra \(\mathbb R^m\). Các \(v_i\) là **vectơ kỳ dị phải**, thuộc không gian đầu vào \(\mathbb R^n\).

Cách nhớ kích thước là kiểm tra phép nhân:

\[
(m\times m)(m\times n)(n\times n)=m\times n.
\]

Không thể đổi chỗ tùy ý \(U,V\) hoặc bỏ dấu chuyển vị mà vẫn giữ nguyên ý nghĩa của phân rã.

## 3. Ý nghĩa hình học: đổi tọa độ, co giãn, ghép đầu ra

Từ \(Ax=U\Sigma V^Tx\), có thể đọc ba bước:

1. \(V^Tx\) lấy tọa độ của \(x\) trong cơ sở trực chuẩn \(v_1,\ldots,v_n\).
2. \(\Sigma\) nhân các tọa độ tương ứng với \(\sigma_i\), đồng thời có thể triệt tiêu hoặc bổ sung các tọa độ bằng không do khác số chiều.
3. \(U\) ghép các hệ số đầu ra theo cơ sở trực chuẩn \(u_1,\ldots,u_m\).

```mermaid
flowchart LR
    X["x thuộc Rⁿ"] -->|"Vᵀ: tọa độ theo các hướng vào"| C["Tọa độ trong cơ sở V"]
    C -->|"Σ: co giãn từng thành phần"| S["Các hệ số đầu ra"]
    S -->|"U: ghép theo các hướng ra"| AX["Ax thuộc Rᵐ"]
```

Với mỗi giá trị kỳ dị dương,

\[
\boxed{Av_i=\sigma_i u_i,\qquad i=1,\ldots,r.}
\]

Một vectơ đơn vị theo hướng \(v_i\) được đưa thành một vectơ có độ dài \(\sigma_i\) theo hướng \(u_i\). Nếu \(i>r\), thì \(Av_i=0\): hướng ấy bị ánh xạ triệt tiêu.

Vì các hướng đầu vào trực giao và các hướng đầu ra tương ứng cũng trực giao, ảnh của mặt cầu đơn vị được mô tả bằng một ellipsoid trong không gian ảnh, với các bán trục dương dài \(\sigma_1,\ldots,\sigma_r\). Nếu thiếu hạng, hình bị ép vào một không gian con có số chiều thấp hơn.

Các ma trận trực giao có thể chứa cả phép quay lẫn phản xạ. Vì thế, cách nói SVD là “quay, co giãn, quay” chỉ là trực giác gần đúng; bản chất chính xác là hai phép đổi tọa độ trực chuẩn và một phép co giãn đường chéo chữ nhật.

## 4. Liên hệ với trị riêng của AᵀA và AAᵀ

Ma trận \(A^TA\) luôn vuông, đối xứng và nửa xác định dương. Thật vậy,

\[
x^TA^TAx=\|Ax\|_2^2\ge0.
\]

Từ SVD,

\[
A^TA=V\Sigma^T\Sigma V^T,
\]

và

\[
AA^T=U\Sigma\Sigma^TU^T.
\]

Do đó:

- Các \(v_i\) là một cơ sở vectơ riêng trực chuẩn của \(A^TA\).
- Các \(u_i\) là một cơ sở vectơ riêng trực chuẩn của \(AA^T\).
- Các trị riêng dương của hai ma trận này đều là \(\sigma_1^2,\ldots,\sigma_r^2\), kể cả bội.

Nếu số chiều khác nhau, số trị riêng bằng không cũng khác nhau. \(A^TA\) có kích thước \(n\times n\), còn \(AA^T\) có kích thước \(m\times m\). Không nên nói chúng có toàn bộ danh sách trị riêng giống nhau khi \(m\ne n\).

Với \(\sigma_i>0\), có thể xây dựng

\[
u_i=\frac{Av_i}{\sigma_i}.
\]

Các vectơ này trực chuẩn, bởi

\[
u_i^Tu_j
=\frac{v_i^TA^TAv_j}{\sigma_i\sigma_j}
=\frac{\sigma_j^2v_i^Tv_j}{\sigma_i\sigma_j}.
\]

Biểu thức bằng \(0\) khi \(i\ne j\) và bằng \(1\) khi \(i=j\). Sau đó bổ sung các vectơ trực chuẩn để hoàn thành cơ sở đầu ra.

Đây cũng là một lý do đại số cho sự tồn tại của SVD: dùng định lý phổ cho ma trận đối xứng \(A^TA\), rồi xây dựng các hướng đầu ra từ những giá trị kỳ dị dương. Với giá trị bằng không, không được chia theo công thức trên; các hướng còn lại được chọn bằng việc hoàn thành cơ sở trực chuẩn.

## 5. SVD không đồng nhất với phân rã trị riêng

Nếu \(A\) vuông và chéo hóa được, có thể viết

\[
A=PDP^{-1}.
\]

Ở đây cùng một cơ sở được dùng cho đầu vào và đầu ra của ánh xạ. Các cột của \(P\) là vectơ riêng, và \(D\) chứa trị riêng, có thể âm hoặc phức.

SVD có dạng

\[
A=U\Sigma V^T.
\]

Hai cơ sở trực chuẩn \(U,V\) có thể khác nhau, thậm chí thuộc các không gian khác số chiều. Các giá trị kỳ dị luôn không âm. Mọi ma trận đều có SVD, kể cả khi không có cơ sở vectơ riêng đầy đủ.

Ví dụ,

\[
A=\begin{bmatrix}-3&0\\0&2\end{bmatrix}
\]

có trị riêng \(-3,2\), nhưng giá trị kỳ dị là \(3,2\). Dấu âm được hấp thụ vào các hướng trong \(U\) hoặc \(V\); không xuất hiện trong \(\Sigma\).

Với ma trận đối xứng thực, các giá trị kỳ dị là trị tuyệt đối của các trị riêng. Với ma trận thực bất kỳ, không có quy tắc chung rằng giá trị kỳ dị bằng trị tuyệt đối của trị riêng.

Một ví dụ ngắn là

\[
N=\begin{bmatrix}0&1\\0&0\end{bmatrix}.
\]

Cả hai trị riêng đều bằng \(0\), nhưng \(N^TN=\operatorname{diag}(0,1)\), nên các giá trị kỳ dị là \(1,0\). Ma trận vẫn tác động không tầm thường lên một hướng đầu vào.

## 6. Ví dụ tính SVD cho một ma trận chữ nhật

Xét

\[
A=
\begin{bmatrix}
3&3\\
1&-1\\
0&0
\end{bmatrix}
\in\mathbb R^{3\times2}.
\]

### 6.1. Tìm các hướng đầu vào

Tính

\[
A^TA=
\begin{bmatrix}
10&8\\
8&10
\end{bmatrix}.
\]

Hai vectơ trực chuẩn

\[
v_1=\frac1{\sqrt2}\begin{bmatrix}1\\1\end{bmatrix},
\qquad
v_2=\frac1{\sqrt2}\begin{bmatrix}1\\-1\end{bmatrix}
\]

là vectơ riêng với các trị riêng lần lượt \(18\) và \(2\). Vì vậy,

\[
\sigma_1=\sqrt{18}=3\sqrt2,
\qquad
\sigma_2=\sqrt2.
\]

### 6.2. Tìm các hướng đầu ra

Ta có

\[
Av_1=\begin{bmatrix}3\sqrt2\\0\\0\end{bmatrix}
=3\sqrt2\,e_1,
\]

\[
Av_2=\begin{bmatrix}0\\\sqrt2\\0\end{bmatrix}
=\sqrt2\,e_2.
\]

Do đó chọn \(u_1=e_1\), \(u_2=e_2\), rồi bổ sung \(u_3=e_3\). Khi ấy,

\[
U=I_3,
\qquad
\Sigma=
\begin{bmatrix}
3\sqrt2&0\\
0&\sqrt2\\
0&0
\end{bmatrix},
\]

\[
V=\frac1{\sqrt2}
\begin{bmatrix}
1&1\\
1&-1
\end{bmatrix}.
\]

### 6.3. Kiểm tra tích

Trong ví dụ này \(V^T=V\), nên

\[
U\Sigma V^T
=
\begin{bmatrix}
3&3\\
1&-1\\
0&0
\end{bmatrix}=A.
\]

Ma trận có hai giá trị kỳ dị dương, nên hạng bằng \(2\). Ảnh của nó là mặt phẳng \(\{(a,b,0)^T:a,b\in\mathbb R\}\). Không có hướng đầu vào khác không nào bị triệt tiêu, nhưng có một hướng đầu ra, \(e_3\), mà ánh xạ không thể tạo ra.

Trên đường tròn đơn vị của đầu vào, hướng \((1,1)^T/\sqrt2\) được kéo dài \(3\sqrt2\) lần, còn hướng vuông góc \((1,-1)^T/\sqrt2\) được kéo dài \(\sqrt2\) lần. Ảnh là một ellipse nằm trong mặt phẳng đầu ra nói trên.

## 7. SVD đầy đủ, dạng rút gọn và dạng chỉ giữ hạng

Các tên “thin”, “economy” hoặc “reduced” có thể được dùng khác nhau giữa các cách trình bày. Cần xác định kích thước và việc có giữ các giá trị bằng không hay không.

### 7.1. Dạng đầy đủ

\[
A=U\Sigma V^T,
\]

với kích thước \(m\times m\), \(m\times n\), \(n\times n\). Dạng này cho các cơ sở trực chuẩn hoàn chỉnh, kể cả những hướng không tham gia tạo ảnh.

### 7.2. Dạng rút gọn theo p = min(m,n)

Giữ \(p\) cột đầu của \(U,V\):

\[
A=U_p\Sigma_pV_p^T,
\]

trong đó

\[
U_p\in\mathbb R^{m\times p},
\quad
\Sigma_p\in\mathbb R^{p\times p},
\quad
V_p\in\mathbb R^{n\times p}.
\]

Ở đây \(\Sigma_p\) vẫn có thể chứa các giá trị kỳ dị bằng không nếu \(r<p\). Các ma trận cột thỏa \(U_p^TU_p=I_p\), \(V_p^TV_p=I_p\), nhưng thường không phải ma trận vuông.

### 7.3. Dạng compact theo hạng r

Chỉ giữ các giá trị kỳ dị dương và các cột tương ứng:

\[
\boxed{A=U_r\Sigma_rV_r^T,}
\]

với kích thước

\[
U_r:m\times r,
\qquad
\Sigma_r:r\times r,
\qquad
V_r:n\times r.
\]

Dạng này cho cùng ma trận \(A\) một cách chính xác; chưa phải là xấp xỉ. Nó chỉ bỏ các thành phần vốn bằng không.

Khi \(r>0\), \(\Sigma_r\) khả nghịch vì mọi phần tử đường chéo đều dương. Nhưng \(U_r,V_r\) có thể là ma trận chữ nhật; không được coi chúng là các ma trận khả nghịch vuông. Ta có \(U_r^TU_r=I_r\), còn \(U_rU_r^T\) là ma trận chiếu lên không gian ảnh, không nhất thiết bằng \(I_m\).

Với ma trận không, \(r=0\); cách viết tổng các thành phần ở mục sau được hiểu là tổng rỗng bằng không.

## 8. Mỗi thành phần kỳ dị là một ma trận hạng một

Từ dạng compact,

\[
\boxed{A=\sum_{i=1}^{r}\sigma_i u_iv_i^T.}
\]

Tích ngoài \(u_iv_i^T\) có kích thước \(m\times n\) và hạng một. Khi tác động lên \(x\), thành phần thứ \(i\) cho

\[
\sigma_i u_i(v_i^Tx).
\]

Nó lấy hệ số của \(x\) theo hướng \(v_i\), nhân với \(\sigma_i\), rồi đặt kết quả theo hướng \(u_i\).

Trong ví dụ,

\[
\sigma_1u_1v_1^T=
\begin{bmatrix}
3&3\\
0&0\\
0&0
\end{bmatrix},
\qquad
\sigma_2u_2v_2^T=
\begin{bmatrix}
0&0\\
1&-1\\
0&0
\end{bmatrix}.
\]

Cộng hai ma trận thu lại \(A\). Cách viết này giúp thấy rõ việc bỏ một thành phần ảnh hưởng đến ánh xạ theo hướng nào.

## 9. Đọc hạng, không gian ảnh và không gian nhân

Với các giá trị kỳ dị được sắp giảm dần và \(r\) giá trị dương,

\[
\operatorname{im}(A)=\operatorname{span}\{u_1,\ldots,u_r\},
\]

\[
\operatorname{im}(A^T)=\operatorname{span}\{v_1,\ldots,v_r\}.
\]

Từ dạng đầy đủ,

\[
\ker A=\operatorname{span}\{v_{r+1},\ldots,v_n\},
\]

\[
\ker A^T=\operatorname{span}\{u_{r+1},\ldots,u_m\}.
\]

Vì thế,

\[
\dim\ker A=n-r,
\qquad
\dim\ker A^T=m-r.
\]

Các công thức cũng giải thích hai hiện tượng khác nhau:

- Nếu \(r<n\), có nhiều đầu vào cùng cho một đầu ra vì có hướng đầu vào bị triệt tiêu.
- Nếu \(r<m\), có các đầu ra không thuộc không gian ảnh, nên một số vế phải không thể đạt chính xác.

Trong ví dụ \(3\times2\), \(r=n=2\) nên \(\ker A=\{0\}\). Đồng thời \(r<m=3\), nên các vectơ có tọa độ thứ ba khác không không nằm trong ảnh.

Nếu chỉ giữ dạng compact, các cột cơ sở cho hai không gian nhân không còn xuất hiện tường minh. Điều đó không làm thay đổi \(A\), nhưng làm mất phần cơ sở bổ sung hữu ích khi cần mô tả toàn bộ các hướng bị triệt tiêu.

## 10. Giá trị kỳ dị đo độ khuếch đại của ánh xạ

Với \(c=V^Tx\), do \(V\) trực giao,

\[
\|c\|_2=\|x\|_2.
\]

Do \(U\) cũng trực giao,

\[
\|Ax\|_2^2
=\|\Sigma c\|_2^2
=\sum_{i=1}^{r}\sigma_i^2c_i^2.
\]

Suy ra chuẩn toán tử Euclid là

\[
\boxed{\|A\|_2=\max_{\|x\|_2=1}\|Ax\|_2=\sigma_1,}
\]

với ma trận không thì chuẩn bằng \(0\). Độ khuếch đại lớn nhất đạt được theo một vectơ kỳ dị phải ứng với giá trị lớn nhất.

Chuẩn Frobenius được định nghĩa bởi tổng bình phương các phần tử:

\[
\|A\|_F^2=\sum_{i=1}^{m}\sum_{j=1}^{n}a_{ij}^2.
\]

SVD cho

\[
\boxed{\|A\|_F^2=\sum_{i=1}^{r}\sigma_i^2.}
\]

Với ví dụ, \(\|A\|_2=3\sqrt2\), còn

\[
\|A\|_F^2=9+9+1+1=20=18+2.
\]

Nếu \(A\) vuông khả nghịch, số điều kiện theo chuẩn \(2\) là

\[
\kappa_2(A)=\|A\|_2\|A^{-1}\|_2
=\frac{\sigma_1}{\sigma_n}.
\]

Một giá trị kỳ dị nhỏ so với giá trị lớn nhất báo hiệu có hướng bị ép rất mạnh; quá trình khôi phục đầu vào theo hướng ấy sẽ khuếch đại nhiễu.

## 11. Giả nghịch đảo và nghiệm bình phương tối thiểu

Với dạng compact \(A=U_r\Sigma_rV_r^T\), định nghĩa giả nghịch đảo Moore–Penrose:

\[
\boxed{A^+=V_r\Sigma_r^{-1}U_r^T.}
\]

Kích thước của \(A^+\) là \(n\times m\). Với ma trận không, giả nghịch đảo cũng là ma trận không có kích thước chuyển đổi tương ứng.

Cách đọc công thức:

1. Chiếu \(b\) lên các hướng đầu ra \(u_i\).
2. Chia hệ số theo từng \(\sigma_i>0\).
3. Ghép lại theo các hướng đầu vào \(v_i\).

Ta có

\[
AA^+=U_rU_r^T,
\qquad
A^+A=V_rV_r^T.
\]

Đây là các phép chiếu trực giao lên \(\operatorname{im}(A)\) và \(\operatorname{im}(A^T)\). Chúng không nhất thiết là ma trận đơn vị.

Bài toán bình phương tối thiểu tìm

\[
\min_x\|Ax-b\|_2.
\]

Vectơ

\[
\boxed{x_*=A^+b}
\]

là nghiệm có chuẩn Euclid nhỏ nhất trong tất cả các nghiệm tối ưu. Đầu ra đạt được là

\[
Ax_*=U_rU_r^Tb,
\]

chính là hình chiếu trực giao của \(b\) lên không gian ảnh. Phần dư

\[
b-Ax_*=(I-U_rU_r^T)b
\]

vuông góc với không gian ảnh.

Nếu \(\ker A\ne\{0\}\), mọi nghiệm bình phương tối thiểu có dạng

\[
x=x_*+z,\qquad z\in\ker A.
\]

Các thành phần \(z\) không thay đổi đầu ra. Vì \(x_*\) nằm trong \(\operatorname{im}(A^T)\), vuông góc với \(\ker A\), thêm một \(z\ne0\) làm tăng chuẩn nghiệm.

Nếu \(A\) có hạng cột đầy đủ, \(r=n\), không gian nhân chỉ chứa không và nghiệm bình phương tối thiểu là duy nhất. Nếu \(b\in\operatorname{im}(A)\), phần dư bằng không, nên nghiệm này giải chính xác \(Ax=b\).

## 12. Ví dụ giải một hệ không có nghiệm chính xác

Với ma trận ở mục 6, xét

\[
b=\begin{bmatrix}6\\2\\5\end{bmatrix}.
\]

Mọi \(Ax\) đều có tọa độ thứ ba bằng không, nên không thể có \(Ax=b\).

Từ SVD,

\[
A^+=
\begin{bmatrix}
1/6&1/2&0\\
1/6&-1/2&0
\end{bmatrix}.
\]

Do đó,

\[
x_*=A^+b=
\begin{bmatrix}
6/6+2/2\\
6/6-2/2
\end{bmatrix}
=
\begin{bmatrix}2\\0\end{bmatrix}.
\]

Khi ấy,

\[
Ax_*=\begin{bmatrix}6\\2\\0\end{bmatrix},
\qquad
b-Ax_*=\begin{bmatrix}0\\0\\5\end{bmatrix}.
\]

Chuẩn phần dư nhỏ nhất bằng \(5\), bình phương bằng \(25\). Không có cách chọn \(x\) nào thay đổi được tọa độ thứ ba của \(Ax\), trong khi hai tọa độ đầu đã khớp hoàn toàn.

Đây là một mô tả hình học rõ ràng của bình phương tối thiểu: giữ lại phần của \(b\) mà mô hình có khả năng tạo ra và để phần vuông góc ở lại trong phần dư.

## 13. Xấp xỉ hạng thấp bằng cách cắt SVD

Với \(0\le k<r\), đặt

\[
A_k=\sum_{i=1}^{k}\sigma_i u_iv_i^T.
\]

Ma trận \(A_k\) có hạng không vượt quá \(k\). Nó giữ lại những thành phần có hệ số khuếch đại lớn nhất.

Định lý xấp xỉ hạng thấp Eckart–Young–Mirsky cho biết \(A_k\) đạt sai số nhỏ nhất trong các ma trận hạng không quá \(k\), cả với chuẩn toán tử \(2\) lẫn chuẩn Frobenius:

\[
\min_{\operatorname{rank}(B)\le k}\|A-B\|_2
=\|A-A_k\|_2=\sigma_{k+1},
\]

\[
\min_{\operatorname{rank}(B)\le k}\|A-B\|_F
=\|A-A_k\|_F
=\sqrt{\sum_{i=k+1}^{r}\sigma_i^2}.
\]

Vì vậy, các giá trị kỳ dị bị bỏ cho biết chính xác lượng sai số theo hai chuẩn này. Nếu các giá trị tại vùng cắt bằng nhau, có thể có nhiều lựa chọn thành phần cho các xấp xỉ tối ưu.

Với ví dụ và \(k=1\),

\[
A_1=
\begin{bmatrix}
3&3\\
0&0\\
0&0
\end{bmatrix}.
\]

Sai số là

\[
A-A_1=
\begin{bmatrix}
0&0\\
1&-1\\
0&0
\end{bmatrix},
\]

nên cả hai chuẩn sai số đều bằng \(\sqrt2=\sigma_2\). Tỷ lệ tổng bình phương được giữ lại là

\[
\frac{\sigma_1^2}{\sigma_1^2+\sigma_2^2}
=\frac{18}{20}=90\%.
\]

“Tổng bình phương được giữ lại” có ý nghĩa toán học theo chuẩn Frobenius. Nó không tự bảo đảm giữ lại \(90\%\) thông tin hữu ích cho mọi tác vụ: một thành phần nhỏ về độ lớn vẫn có thể quan trọng đối với mục tiêu cụ thể.

Trong biểu diễn dữ liệu dạng ma trận, lưu \(U_k\), \(\Sigma_k\), \(V_k\) cần khoảng \(k(m+n+1)\) số thay vì \(mn\) số của ma trận đặc. Chỉ khi con số này nhỏ hơn \(mn\) mới có lợi về số lượng giá trị lưu, chưa tính các chi phí biểu diễn khác. Ví dụ nhỏ ở đây chủ yếu minh họa sai số, không bảo đảm tiết kiệm bộ nhớ.

## 14. Giá trị kỳ dị nhỏ, nhiễu và hạng số

Từ công thức giả nghịch đảo,

\[
x_*=\sum_{i=1}^{r}\frac{u_i^Tb}{\sigma_i}v_i.
\]

Nếu \(\sigma_i\) rất nhỏ, một nhiễu nhỏ trong hệ số \(u_i^Tb\) bị nhân với \(1/\sigma_i\). Đây là lý do việc giải ngược có thể nhạy dù phép biến đổi thuận vẫn tính được bình thường.

Trong đại số chính xác, hạng là số giá trị kỳ dị **khác không**. Trong dữ liệu gần đúng, ta thường dùng một ngưỡng \(\tau\) và xem các giá trị \(\sigma_i>\tau\) là đáng giữ. Kết quả là một khái niệm **hạng số**, phụ thuộc độ chính xác, thang đo và mục đích xử lý.

Không có một ngưỡng tuyệt đối chung phù hợp với mọi bài toán. Nếu nhân toàn bộ dữ liệu với một hệ số lớn, các giá trị kỳ dị cũng được nhân cùng hệ số; một ngưỡng không xét thang đo có thể dẫn đến kết luận hạng khác nhau cho cùng cấu trúc.

Một cách điều chuẩn là dùng SVD cắt ngọn và chỉ đảo các giá trị được giữ:

\[
x_k=\sum_{i=1}^{k}\frac{u_i^Tb}{\sigma_i}v_i.
\]

Cách này giảm khuếch đại ở những hướng bị loại, đồng thời bỏ cả thành phần tín hiệu thật nếu chúng có ở những hướng ấy. Chọn \(k\) là một sự đánh đổi giữa mức nhiễu, sai lệch và mục tiêu của bài toán; không phải cứ bỏ nhiều thành phần là tốt hơn.

Liên hệ với \(A^TA\) hữu ích cho chứng minh và ví dụ nhỏ, nhưng không đồng nghĩa nên luôn tạo \(A^TA\) để tính SVD. Với ma trận hạng cột đầy đủ,

\[
\kappa_2(A^TA)=\kappa_2(A)^2,
\]

nên bước tạo tích có thể làm khó việc phân biệt các hướng rất nhỏ trong tính toán gần đúng. Các thuật toán SVD số được xây dựng để xử lý trực tiếp ma trận qua các phép biến đổi thích hợp, thay vì mặc nhiên dựa vào tích này.

## 15. Tính không duy nhất và những điểm dễ nhầm

SVD tồn tại với mọi ma trận, nhưng các vectơ kỳ dị không luôn được xác định duy nhất.

Với một giá trị kỳ dị dương, có thể đồng thời đổi dấu \(u_i,v_i\):

\[
\sigma_i(-u_i)(-v_i)^T=\sigma_iu_iv_i^T.
\]

Nếu nhiều giá trị kỳ dị bằng nhau, có thể đổi cơ sở trực chuẩn trong các không gian con tương ứng, với sự phối hợp giữa hai phía. Các cơ sở bổ sung cho những hướng giá trị bằng không cũng có thể được chọn theo nhiều cách.

Do đó, hai kết quả SVD có các cột khác nhau về dấu hoặc cơ sở vẫn có thể biểu diễn đúng cùng một ma trận. Cần kiểm tra tính trực chuẩn, thứ tự ghép và phép nhân, thay vì đòi từng phần tử của các vectơ giống hệt một lựa chọn mẫu.

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| SVD chỉ dành cho ma trận vuông | Mọi ma trận thực chữ nhật cũng có SVD |
| Giá trị kỳ dị là trị riêng của \(A\) | Bình phương của chúng là các trị riêng dương của \(A^TA\) và \(AA^T\) |
| Giá trị kỳ dị có thể âm | Theo quy ước SVD, chúng luôn không âm |
| \(U\) và \(V\) cùng kích thước | Kích thước đầy đủ lần lượt là \(m\times m\) và \(n\times n\) |
| Các cột của \(U_r\) tạo cơ sở cho toàn bộ đầu ra | Chúng tạo cơ sở cho không gian ảnh có số chiều \(r\) |
| Compact SVD đã là một xấp xỉ | Nó vẫn chính xác khi chỉ bỏ các giá trị bằng không |
| Có thể chia cho mọi \(\sigma_i\) | Chỉ đảo các giá trị dương được giữ theo quy tắc đã chọn |
| \(A^+\) luôn là nghịch đảo thông thường | Nó áp dụng cả cho ma trận chữ nhật và thiếu hạng; các tích thường là phép chiếu |
| Giữ thành phần lớn nhất luôn tốt nhất cho mọi mục tiêu | SVD cắt ngọn tối ưu theo các chuẩn đã nêu, không tự tối ưu mọi tác vụ |
| Mọi khác biệt dấu giữa hai SVD đều là sai | Đổi dấu đồng thời hai vectơ trong một cặp không làm đổi ma trận |

## 16. Bài tập tự kiểm tra

### Bài 1: Kiểm tra kích thước

Cho \(A\in\mathbb R^{5\times3}\) có hạng \(2\). Nêu kích thước của các thừa số trong SVD đầy đủ và dạng compact.

**Lời giải:** Dạng đầy đủ có \(U:5\times5\), \(\Sigma:5\times3\), \(V:3\times3\). Dạng compact có \(U_r:5\times2\), \(\Sigma_r:2\times2\), \(V_r:3\times2\). Dạng rút gọn theo \(p=3\) vẫn giữ ba cột và một giá trị kỳ dị bằng không.

### Bài 2: Đọc hạng và hai không gian nhân

Một ma trận \(4\times3\) có các giá trị kỳ dị \(7,2,0\). Tìm hạng, \(\dim\ker A\), \(\dim\ker A^T\).

**Lời giải:** Có hai giá trị dương nên \(r=2\). Do đó \(\dim\ker A=3-2=1\), còn \(\dim\ker A^T=4-2=2\).

### Bài 3: Trị riêng và giá trị kỳ dị

Tìm các giá trị kỳ dị của \(A=\operatorname{diag}(-5,2,0)\).

**Lời giải:** \(A^TA=\operatorname{diag}(25,4,0)\), nên các giá trị kỳ dị theo thứ tự giảm dần là \(5,2,0\). Dấu âm của trị riêng \(-5\) không được giữ trong giá trị kỳ dị.

### Bài 4: Sai số xấp xỉ hạng thấp

Ma trận có các giá trị kỳ dị \(8,3,1\). Nếu chỉ giữ một thành phần, sai số theo chuẩn \(2\) và chuẩn Frobenius bằng bao nhiêu?

**Lời giải:** Với \(k=1\), sai số chuẩn \(2\) bằng \(\sigma_2=3\). Sai số Frobenius bằng \(\sqrt{3^2+1^2}=\sqrt{10}\). Tổng bình phương được giữ lại là \(64/(64+9+1)=64/74\).

### Bài 5: Một hệ thiếu hạng

Cho

\[
A=\begin{bmatrix}1&0\\0&0\end{bmatrix},
\qquad b=\begin{bmatrix}2\\3\end{bmatrix}.
\]

Tìm nghiệm bình phương tối thiểu có chuẩn nhỏ nhất và mô tả mọi nghiệm tối ưu.

**Lời giải:** \(A^+=A\), nên \(x_*=A^+b=(2,0)^T\). Mọi vectơ \((2,t)^T\), \(t\in\mathbb R\), đều cho đầu ra \((2,0)^T\) và phần dư \((0,3)^T\). Nghiệm có chuẩn nhỏ nhất ứng với \(t=0\).

### Bài 6: Nhận diện khuếch đại nhiễu

Trong một thành phần SVD, giả sử \(\sigma_i=10^{-6}\). Một sai lệch \(10^{-4}\) trong hệ số \(u_i^Tb\) gây sai lệch bao nhiêu ở hệ số nghiệm theo \(v_i\) nếu dùng giả nghịch đảo không cắt ngọn?

**Lời giải:** Hệ số sai lệch bị chia cho \(10^{-6}\), nên bằng \(10^{-4}/10^{-6}=100\). Một sai lệch nhỏ ở đầu ra có thể tạo sai lệch lớn ở nghiệm theo hướng bị ép mạnh.

## 17. Những điểm cần ghi nhớ

SVD biểu diễn mọi ma trận thực dưới dạng \(A=U\Sigma V^T\). Các vectơ kỳ dị phải cho những hướng đầu vào trực chuẩn, các vectơ kỳ dị trái cho những hướng đầu ra trực chuẩn, còn các giá trị kỳ dị đo mức co giãn giữa từng cặp hướng.

Các giá trị dương xác định hạng và các phần không gian tham gia ánh xạ. Nghịch đảo chúng trên phần có tác dụng tạo ra giả nghịch đảo và nghiệm bình phương tối thiểu có chuẩn nhỏ nhất. Giữ những thành phần lớn nhất tạo ra xấp xỉ hạng thấp tối ưu theo chuẩn \(2\) và chuẩn Frobenius.

Khi sử dụng SVD, cần theo dõi kích thước, phân biệt hạng chính xác với hạng số và nhớ rằng các giá trị rất nhỏ vừa cho biết hướng bị ép mạnh, vừa báo hiệu khả năng khuếch đại nhiễu khi giải ngược.