# Biểu diễn phép biến đổi bằng vectơ và ma trận

Một điểm ảnh, một vị trí trong trò chơi hay một bộ đặc trưng số đều có thể được biểu diễn bằng vectơ. Khi thao tác biến đổi có cấu trúc phù hợp, ma trận cho phép diễn đạt thao tác ấy bằng một công thức thống nhất. Nhờ đó, ta có thể tính kết quả, ghép nhiều phép biến đổi, kiểm tra tính đảo ngược và lý giải thông tin nào được bảo toàn hoặc bị mất.

Bài học này xây dựng mô hình từ vectơ tọa độ đến phép biến đổi tuyến tính và phép biến đổi affine. Trọng tâm là hiểu ma trận mô tả điều gì, thứ tự nhân có ý nghĩa ra sao và những giả thiết nào cần đúng trước khi đưa mô hình vào chương trình.

## 1. Vectơ biểu diễn dữ liệu có thứ tự

Một vectơ thực \(n\) chiều là một bộ có thứ tự gồm \(n\) số thực. Trong bài này, vectơ được viết dưới dạng cột:

\[
\mathbf x=
\begin{bmatrix}
x_1\\x_2\\\vdots\\x_n
\end{bmatrix}\in\mathbb R^n.
\]

Thứ tự các thành phần có ý nghĩa. Chẳng hạn:

\[
\mathbf p=\begin{bmatrix}2\\1\end{bmatrix}
\]

có thể là vị trí \(x=2,y=1\), còn \(\begin{bmatrix}1\\2\end{bmatrix}\) là một vị trí khác.

Vectơ cũng có thể biểu diễn hai đại lượng không phải tọa độ hình học, như số sản phẩm thuộc hai loại. Khi đó, phép biến đổi cần được giải thích theo ý nghĩa dữ liệu, không tự động mang nghĩa quay hay co giãn trong không gian vật lý.

Hai phép toán cơ bản là cộng vectơ và nhân với một số:

\[
\begin{bmatrix}a\\b\end{bmatrix}
+
\begin{bmatrix}c\\d\end{bmatrix}
=
\begin{bmatrix}a+c\\b+d\end{bmatrix},
\qquad
\lambda\begin{bmatrix}a\\b\end{bmatrix}
=
\begin{bmatrix}\lambda a\\\lambda b\end{bmatrix}.
\]

Các phép cộng này đòi hỏi cùng số chiều. Trong mô hình ứng dụng, còn phải thống nhất hệ tọa độ, đơn vị và ý nghĩa các thành phần.

### Điểm và vectơ dịch chuyển

Cùng một bộ số có thể được dùng cho hai vai trò:

- Một **điểm** chỉ vị trí so với gốc tọa độ đã chọn.
- Một **vectơ dịch chuyển** biểu diễn độ thay đổi vị trí, chẳng hạn từ điểm đầu đến điểm cuối.

Nếu điểm \(P\) có tọa độ \((2,1)\) và điểm \(Q\) có tọa độ \((5,3)\), vectơ dịch chuyển từ \(P\) tới \(Q\) là \((3,2)\).

Phân biệt này quan trọng khi tịnh tiến. Dời toàn bộ hệ đối tượng đi cùng một lượng làm thay đổi vị trí từng điểm nhưng không thay đổi hiệu giữa hai điểm.

## 2. Ma trận và điều kiện kích thước

Một ma trận thực \(m\times n\) có \(m\) hàng, \(n\) cột:

\[
A=
\begin{bmatrix}
a_{11}&a_{12}&\cdots&a_{1n}\\
a_{21}&a_{22}&\cdots&a_{2n}\\
\vdots&\vdots&\ddots&\vdots\\
a_{m1}&a_{m2}&\cdots&a_{mn}
\end{bmatrix}.
\]

Khi nhân với \(\mathbf x\in\mathbb R^n\), kết quả là vectơ \(\mathbf y\in\mathbb R^m\):

\[
\mathbf y=A\mathbf x,
\qquad
y_i=\sum_{j=1}^{n}a_{ij}x_j.
\]

Quy tắc kích thước là:

\[
(m\times n)(n\times1)=(m\times1).
\]

Số cột của ma trận phải bằng số thành phần của vectơ đầu vào. Số hàng quyết định số thành phần đầu ra.

Ví dụ:

\[
A=\begin{bmatrix}2&1\\0&3\end{bmatrix},
\qquad
\mathbf x=\begin{bmatrix}4\\-1\end{bmatrix}.
\]

Khi đó:

\[
A\mathbf x
=
\begin{bmatrix}
2\cdot4+1\cdot(-1)\\
0\cdot4+3\cdot(-1)
\end{bmatrix}
=
\begin{bmatrix}7\\-3\end{bmatrix}.
\]

Mỗi hàng của ma trận cho một công thức tính thành phần đầu ra. Trong ví dụ này, \(y_1=2x_1+x_2\), còn \(y_2=3x_2\).

Không phải mọi phép biến đổi đều giữ nguyên số chiều. Ma trận:

\[
C=\begin{bmatrix}1&1\end{bmatrix}
\]

biến \(\begin{bmatrix}x_1\\x_2\end{bmatrix}\) thành một số \(x_1+x_2\). Đây là một ánh xạ từ \(\mathbb R^2\) đến \(\mathbb R\).

## 3. Khi nào một phép biến đổi được biểu diễn bằng ma trận?

Một ánh xạ \(T:\mathbb R^n\to\mathbb R^m\) là **tuyến tính** nếu với mọi vectơ \(\mathbf u,\mathbf v\) và mọi số thực \(\alpha,\beta\):

\[
T(\alpha\mathbf u+\beta\mathbf v)
=\alpha T(\mathbf u)+\beta T(\mathbf v).
\]

Tương đương, ánh xạ bảo toàn phép cộng vectơ và phép nhân với một số. Đặc biệt:

\[
T(\mathbf0)=\mathbf0.
\]

Mọi ánh xạ dạng \(T(\mathbf x)=A\mathbf x\), với ma trận cố định \(A\), đều tuyến tính. Ngược lại, sau khi chọn cơ sở cho các không gian hữu hạn chiều, mọi ánh xạ tuyến tính giữa chúng đều có một ma trận biểu diễn.

Điều kiện “ma trận cố định” rất quan trọng. Công thức có ký hiệu nhân ma trận nhưng các phần tử của ma trận phụ thuộc vào đầu vào chưa đủ để kết luận ánh xạ tuyến tính.

### Ví dụ tuyến tính và không tuyến tính

| Phép biến đổi trên \(\mathbb R^2\) | Tuyến tính? | Lý do chính |
|---|---|---|
| \((x,y)\mapsto(2x,3y)\) | Có | Mỗi thành phần là tổ hợp tuyến tính với hệ số cố định |
| \((x,y)\mapsto(x+y,y)\) | Có | Bảo toàn cộng và nhân vô hướng |
| \((x,y)\mapsto(x+3,y-2)\) | Không | Ảnh của gốc là \((3,-2)\), không phải gốc |
| \((x,y)\mapsto(x^2,y)\) | Không | Bình phương không bảo toàn cộng trên toàn miền |
| \((x,y)\mapsto(0,0)\) | Có | Đây là phép biến đổi bởi ma trận không |

Điều kiện \(T(\mathbf0)=\mathbf0\) là cần nhưng chưa đủ. Ví dụ \((x,y)\mapsto(x^2,y)\) vẫn đưa gốc về gốc mà không tuyến tính.

## 4. Các cột là ảnh của vectơ cơ sở

Trong \(\mathbb R^2\), cơ sở chuẩn là:

\[
\mathbf e_1=\begin{bmatrix}1\\0\end{bmatrix},
\qquad
\mathbf e_2=\begin{bmatrix}0\\1\end{bmatrix}.
\]

Mọi vectơ đều có dạng:

\[
\mathbf x=x\mathbf e_1+y\mathbf e_2.
\]

Nếu \(T\) tuyến tính thì:

\[
T(\mathbf x)=xT(\mathbf e_1)+yT(\mathbf e_2).
\]

Do đó, ma trận biểu diễn \(T\) có cột thứ nhất là \(T(\mathbf e_1)\), cột thứ hai là \(T(\mathbf e_2)\):

\[
A=\begin{bmatrix}|&|\\T(\mathbf e_1)&T(\mathbf e_2)\\|&|\end{bmatrix}.
\]

Đây là cách dựng ma trận từ ý nghĩa hình học mà không cần đoán công thức từng tọa độ.

Ví dụ, muốn biến \(\mathbf e_1\) thành \((2,0)\) và \(\mathbf e_2\) thành \((1,1)\), ta có:

\[
A=\begin{bmatrix}2&1\\0&1\end{bmatrix}.
\]

Với \(\mathbf x=(3,2)^T\), kết quả là:

\[
A\mathbf x
=3\begin{bmatrix}2\\0\end{bmatrix}
+2\begin{bmatrix}1\\1\end{bmatrix}
=\begin{bmatrix}8\\2\end{bmatrix}.
\]

Cách đọc theo cột và cách tính theo hàng là hai góc nhìn của cùng một phép nhân.

## 5. Những phép biến đổi tuyến tính thường gặp trong mặt phẳng

Trong phần này, dùng tọa độ Descartes chuẩn: trục \(x\) sang phải, trục \(y\) hướng lên. Góc dương được đo ngược chiều kim đồng hồ.

### 5.1. Đồng nhất và co giãn

Ma trận đơn vị:

\[
I=\begin{bmatrix}1&0\\0&1\end{bmatrix}
\]

giữ nguyên mọi vectơ: \(I\mathbf x=\mathbf x\).

Co giãn theo hai trục được mô tả bởi:

\[
S=\begin{bmatrix}s_x&0\\0&s_y\end{bmatrix},
\qquad
S\begin{bmatrix}x\\y\end{bmatrix}
=\begin{bmatrix}s_xx\\s_yy\end{bmatrix}.
\]

Nếu \(s_x=s_y=2\), khoảng cách tới gốc tăng gấp đôi. Nếu hai hệ số dương nhưng khác nhau, hình có thể bị kéo giãn không đều. Hệ số âm còn làm đổi hướng trên trục tương ứng. Hệ số bằng \(0\) làm mất thông tin theo hướng đó.

### 5.2. Quay quanh gốc

Ma trận quay góc \(\theta\) là:

\[
R(\theta)=
\begin{bmatrix}
\cos\theta&-\sin\theta\\
\sin\theta&\cos\theta
\end{bmatrix}.
\]

Đây là ảnh của hai vectơ cơ sở sau khi quay. Với góc \(90^\circ\):

\[
R=
\begin{bmatrix}0&-1\\1&0\end{bmatrix},
\qquad
R\begin{bmatrix}2\\1\end{bmatrix}
=\begin{bmatrix}-1\\2\end{bmatrix}.
\]

Trong hệ tọa độ màn hình có trục \(y\) hướng xuống, cùng công thức tọa độ có thể trông như quay theo chiều khác. Trước khi gắn tên chiều quay, phải nêu quy ước trục.

### 5.3. Đối xứng

Đối xứng qua trục \(x\):

\[
F_x=\begin{bmatrix}1&0\\0&-1\end{bmatrix}.
\]

Đối xứng qua đường \(y=x\), tương đương hoán đổi hai tọa độ:

\[
F_d=\begin{bmatrix}0&1\\1&0\end{bmatrix}.
\]

Các phép đối xứng này giữ nguyên độ dài trong hệ tọa độ Euclid chuẩn nhưng thay đổi định hướng của hình.

### 5.4. Trượt

Một phép trượt theo phương \(x\) là:

\[
H=\begin{bmatrix}1&k\\0&1\end{bmatrix},
\qquad
(x,y)\mapsto(x+ky,y).
\]

Với \(k=1\), điểm \((2,3)\) thành \((5,3)\). Những điểm có cùng tung độ bị dịch cùng một lượng theo phương ngang, còn lượng dịch phụ thuộc vào tung độ. Đây là phép tuyến tính vì gốc vẫn được giữ nguyên và các thành phần đầu ra là tổ hợp tuyến tính của đầu vào.

### 5.5. Chiếu lên trục

Phép chiếu vuông góc lên trục \(x\) có ma trận:

\[
P=\begin{bmatrix}1&0\\0&0\end{bmatrix},
\qquad
(x,y)\mapsto(x,0).
\]

Nhiều điểm khác nhau có cùng ảnh: \((2,1)\), \((2,5)\) và \((2,-3)\) đều thành \((2,0)\). Không thể khôi phục tung độ ban đầu chỉ từ ảnh.

Ta còn có \(P^2=P\): chiếu thêm lần nữa không làm thay đổi kết quả đã chiếu. Tính chất này gọi là lũy đẳng.

## 6. Ghép phép biến đổi bằng phép nhân ma trận

Giả sử \(A\) biến \(\mathbb R^n\) thành \(\mathbb R^m\), còn \(B\) biến \(\mathbb R^m\) thành \(\mathbb R^p\). Nếu thực hiện \(A\) trước rồi \(B\):

\[
\mathbf x\xrightarrow{A}A\mathbf x
\xrightarrow{B}B(A\mathbf x)=(BA)\mathbf x.
\]

Ma trận của phép ghép là \(BA\), với kích thước:

\[
(p\times m)(m\times n)=(p\times n).
\]

Với vectơ cột, **ma trận ở bên phải tác động trước**. Quy tắc này xuất phát từ cách đặt ngoặc chứ không phải một quy ước nhớ tùy ý.

Phần tử của tích được tính bởi:

\[
(BA)_{ij}=\sum_{k=1}^{m}b_{ik}a_{kj}.
\]

Nhân ma trận có tính kết hợp khi kích thước phù hợp:

\[
C(BA)=(CB)A.
\]

Nhờ đó, có thể tính trước một ma trận tổng hợp rồi áp dụng cho nhiều vectơ.

### Thứ tự thường làm thay đổi kết quả

Lấy:

\[
S=\begin{bmatrix}2&0\\0&1\end{bmatrix},
\qquad
R=\begin{bmatrix}0&-1\\1&0\end{bmatrix}.
\]

Co giãn rồi quay có ma trận:

\[
RS=\begin{bmatrix}0&-1\\2&0\end{bmatrix}.
\]

Quay rồi co giãn có ma trận:

\[
SR=\begin{bmatrix}0&-2\\1&0\end{bmatrix}.
\]

Với \(\mathbf x=(1,1)^T\):

\[
RS\mathbf x=\begin{bmatrix}-1\\2\end{bmatrix},
\qquad
SR\mathbf x=\begin{bmatrix}-2\\1\end{bmatrix}.
\]

Do đó \(RS\ne SR\). Không được đổi thứ tự ma trận chỉ vì phép nhân các số thực có tính giao hoán. Một số cặp ma trận đặc biệt có thể giao hoán, nhưng đó là tính chất cần kiểm tra hoặc chứng minh.

## 7. Tịnh tiến là affine, không phải tuyến tính trên tọa độ ban đầu

Tịnh tiến một điểm bởi \(\mathbf b\) có công thức:

\[
\mathbf y=\mathbf x+\mathbf b.
\]

Nếu \(\mathbf b\ne\mathbf0\), ảnh của gốc khác gốc. Vì vậy phép tịnh tiến không thể viết thành \(A\mathbf x\) bằng một ma trận \(n\times n\) cố định trên toàn bộ \(\mathbb R^n\).

Dạng tổng quát hơn là phép biến đổi **affine**:

\[
F(\mathbf x)=A\mathbf x+\mathbf b.
\]

Trong đó \(A\) là phần tuyến tính, còn \(\mathbf b\) là độ dịch. Khi \(\mathbf b=\mathbf0\), phép affine trở thành tuyến tính.

Một tính chất hữu ích là:

\[
F(\mathbf q)-F(\mathbf p)
=A(\mathbf q-\mathbf p).
\]

Thành phần tịnh tiến bị triệt tiêu khi lấy hiệu. Điều này giải thích vì sao cùng một phép affine tác động lên vị trí điểm bằng cả \(A\) và \(\mathbf b\), nhưng tác động lên vectơ dịch chuyển bằng phần tuyến tính \(A\).

Phép affine cũng bảo toàn các tổ hợp affine. Nếu \(\alpha+\beta=1\), thì:

\[
F(\alpha\mathbf p+\beta\mathbf q)
=\alpha F(\mathbf p)+\beta F(\mathbf q).
\]

Đặc biệt, trung điểm của hai điểm được biến thành trung điểm của hai ảnh. Khi \(A\) không khả nghịch, cả một đường có thể bị thu thành một điểm; không nên diễn đạt rằng mọi đường luôn thành một đường phân biệt.

## 8. Tọa độ thuần nhất để gộp cả tịnh tiến

Để biểu diễn phép affine trong mặt phẳng bằng một phép nhân ma trận, thêm một thành phần tọa độ:

\[
\widetilde{\mathbf p}
=\begin{bmatrix}x\\y\\1\end{bmatrix}.
\]

Với:

\[
A=\begin{bmatrix}a&b\\c&d\end{bmatrix},
\qquad
\mathbf t=\begin{bmatrix}t_x\\t_y\end{bmatrix},
\]

ma trận affine thuần nhất là:

\[
M=
\begin{bmatrix}
a&b&t_x\\
c&d&t_y\\
0&0&1
\end{bmatrix}.
\]

Khi đó:

\[
M\begin{bmatrix}x\\y\\1\end{bmatrix}
=
\begin{bmatrix}
ax+by+t_x\\
cx+dy+t_y\\
1
\end{bmatrix}.
\]

Ta đã chuyển phép affine hai chiều thành phép tuyến tính trong không gian ba chiều mở rộng. Điều này không làm cho phép tịnh tiến trở thành tuyến tính trên không gian hai chiều ban đầu.

### Phân biệt điểm với hướng trong biểu diễn mở rộng

Biểu diễn một vectơ dịch chuyển bằng:

\[
\widetilde{\mathbf v}=\begin{bmatrix}v_x\\v_y\\0\end{bmatrix}.
\]

Nhân với cùng ma trận \(M\):

\[
M\widetilde{\mathbf v}
=
\begin{bmatrix}
av_x+bv_y\\
cv_x+dv_y\\
0
\end{bmatrix}.
\]

Phần tịnh tiến không tác động vì được nhân với \(0\). Việc gán thành phần cuối là \(1\) hay \(0\) vì vậy biểu thị ý nghĩa khác nhau, không phải một chi tiết lưu trữ có thể thay tùy ý.

Trong phạm vi affine đang xét, hàng cuối là \([0,0,1]\), nên điểm đầu vào có thành phần cuối bằng \(1\) thì đầu ra vẫn bằng \(1\). Ma trận thuần nhất tổng quát có thể mô tả những phép biến đổi rộng hơn; không được áp dụng quy trình bỏ tọa độ cuối một cách máy móc cho mọi ma trận \(3\times3\).

## 9. Ví dụ hoàn chỉnh: quay một điểm rồi tịnh tiến

Giả sử một điểm của biểu tượng có tọa độ:

\[
\mathbf p=\begin{bmatrix}2\\1\end{bmatrix}.
\]

Ta muốn:

1. Quay \(90^\circ\) ngược chiều kim đồng hồ quanh gốc.
2. Tịnh tiến thêm \((3,-2)\).

Ma trận thuần nhất cho từng bước:

\[
R_h=\begin{bmatrix}0&-1&0\\1&0&0\\0&0&1\end{bmatrix},
\qquad
T_h=\begin{bmatrix}1&0&3\\0&1&-2\\0&0&1\end{bmatrix}.
\]

Vì quay trước, ma trận tổng hợp là:

\[
M=T_hR_h
=\begin{bmatrix}0&-1&3\\1&0&-2\\0&0&1\end{bmatrix}.
\]

Áp dụng cho điểm:

\[
M\begin{bmatrix}2\\1\\1\end{bmatrix}
=
\begin{bmatrix}-1+3\\2-2\\1\end{bmatrix}
=
\begin{bmatrix}2\\0\\1\end{bmatrix}.
\]

Tính từng bước cũng cho kết quả giống nhau: \((2,1)\) quay thành \((-1,2)\), sau đó tịnh tiến thành \((2,0)\).

Nếu đảo thứ tự, tịnh tiến trước cho \((5,-1)\), rồi quay thành \((1,5)\). Ma trận khi đó là \(R_hT_h\), khác \(T_hR_h\).

### Quay quanh một tâm khác gốc

Muốn quay quanh tâm \(\mathbf c\), hãy:

1. Tịnh tiến tâm về gốc bằng \(-\mathbf c\).
2. Quay quanh gốc.
3. Tịnh tiến trở lại bằng \(\mathbf c\).

Công thức trực tiếp:

\[
\mathbf p'=R(\mathbf p-\mathbf c)+\mathbf c
=R\mathbf p+(\mathbf c-R\mathbf c).
\]

Dưới dạng ma trận thuần nhất:

\[
M=T(\mathbf c)R_hT(-\mathbf c).
\]

Cách dựng này làm rõ tâm quay và thứ tự tác động. Chỉ dùng \(R\mathbf p\) sẽ quay quanh gốc tọa độ, không phải một tâm tùy ý.

## 10. Có đảo ngược được phép biến đổi không?

Với ma trận vuông \(A\), nếu tồn tại \(A^{-1}\) sao cho:

\[
A^{-1}A=AA^{-1}=I,
\]

thì \(A\) gọi là khả nghịch. Từ \(\mathbf y=A\mathbf x\), có thể khôi phục duy nhất:

\[
\mathbf x=A^{-1}\mathbf y.
\]

Với ma trận \(2\times2\):

\[
A=\begin{bmatrix}a&b\\c&d\end{bmatrix},
\qquad
\det(A)=ad-bc.
\]

Ma trận khả nghịch khi và chỉ khi \(ad-bc\ne0\). Khi đó:

\[
A^{-1}=\frac{1}{ad-bc}
\begin{bmatrix}d&-b\\-c&a\end{bmatrix}.
\]

Ví dụ:

- Co giãn bởi các hệ số khác \(0\) có thể đảo bằng hệ số nghịch đảo.
- Quay góc \(\theta\) có thể đảo bằng quay góc \(-\theta\).
- Chiếu lên một trục không khả nghịch trên toàn mặt phẳng, vì nhiều đầu vào có cùng đầu ra.

Về mặt cấu trúc, ánh xạ tuyến tính mất thông tin nếu tồn tại vectơ khác không \(\mathbf v\) sao cho \(A\mathbf v=\mathbf0\). Khi đó, với mọi \(\mathbf x\):

\[
A(\mathbf x+\mathbf v)=A\mathbf x.
\]

Hai đầu vào phân biệt không còn phân biệt được qua đầu ra. Với ma trận vuông, không có vectơ khác không như vậy tương đương với khả nghịch.

Ma trận không vuông cần được xét theo ánh xạ giữa hai không gian khác chiều. Không nên tìm một ma trận nghịch đảo hai phía theo công thức ma trận vuông cho mọi trường hợp.

### Đảo phép affine

Với \(\mathbf y=A\mathbf x+\mathbf b\), nếu \(A\) khả nghịch:

\[
\mathbf x=A^{-1}(\mathbf y-\mathbf b).
\]

Phải bỏ tịnh tiến trước rồi đảo phần tuyến tính. Nếu \(A\) không khả nghịch, thêm tịnh tiến không khôi phục được thông tin đã mất.

Với tích các ma trận khả nghịch:

\[
(BA)^{-1}=A^{-1}B^{-1}.
\]

Thứ tự đảo ngược vì cần hoàn tác bước sau trước. Đây cũng là một cách kiểm tra ý nghĩa của thứ tự nhân.

## 11. Những đại lượng nào được bảo toàn?

Để hiểu một phép biến đổi, không chỉ tính ảnh của một điểm mà còn cần biết nó bảo toàn cấu trúc gì.

Trong cơ sở trực chuẩn của không gian Euclid, tích vô hướng là:

\[
\mathbf u\cdot\mathbf v=\mathbf u^T\mathbf v,
\qquad
\|\mathbf v\|=\sqrt{\mathbf v^T\mathbf v}.
\]

Một ma trận vuông \(Q\) thỏa \(Q^TQ=I\) gọi là ma trận trực giao. Khi đó:

\[
(Q\mathbf u)^T(Q\mathbf v)
=\mathbf u^TQ^TQ\mathbf v
=\mathbf u^T\mathbf v.
\]

Vì vậy, nó bảo toàn tích vô hướng, độ dài và góc giữa các vectơ khác không. Ma trận quay và đối xứng nêu trên là các ví dụ.

| Phép biến đổi | Giữ nguyên độ dài? | Có thể làm mất thông tin? |
|---|---|---|
| Quay | Có | Không |
| Đối xứng | Có | Không |
| Co giãn không đều | Thông thường không | Có, nếu có hệ số bằng \(0\) |
| Trượt | Thông thường không | Với ma trận trượt đã nêu, không |
| Chiếu lên trục | Không đối với mọi vectơ | Có |
| Tịnh tiến điểm | Giữ khoảng cách giữa các điểm | Không |

Tịnh tiến không giữ khoảng cách của từng điểm tới gốc, nhưng giữ khoảng cách giữa hai điểm. Phải nói rõ đại lượng nào đang được so sánh.

Trong mặt phẳng, \(|\det(A)|\) là hệ số nhân diện tích của phần tuyến tính. Chẳng hạn, co giãn theo hai trục với hệ số \(2\) và \(3\) nhân diện tích với \(6\). Định thức bằng \(0\) cho biết hình có diện tích có thể bị ép xuống một đường hoặc một điểm. Dấu của định thức còn phản ánh việc giữ hay đảo định hướng.

## 12. Cùng một phép biến đổi, ma trận khác nhau theo cơ sở

Các tọa độ không phải bản thân đối tượng hình học. Chúng là các con số mô tả đối tượng trong một cơ sở đã chọn.

Giả sử cơ sở mới gồm hai vectơ độc lập tuyến tính \(\mathbf b_1,\mathbf b_2\), viết theo cơ sở chuẩn. Đặt:

\[
B=\begin{bmatrix}|&|\\\mathbf b_1&\mathbf b_2\\|&|\end{bmatrix}.
\]

Nếu \(\mathbf x_{\text{mới}}\) là tọa độ theo cơ sở mới và \(\mathbf x_{\text{chuẩn}}\) là tọa độ của cùng vectơ theo cơ sở chuẩn, thì:

\[
\mathbf x_{\text{chuẩn}}=B\mathbf x_{\text{mới}},
\qquad
\mathbf x_{\text{mới}}=B^{-1}\mathbf x_{\text{chuẩn}}.
\]

Nếu một phép tuyến tính có ma trận \(A\) trong cơ sở chuẩn, ma trận trong cơ sở mới là:

\[
A_{\text{mới}}=B^{-1}AB.
\]

Đọc từ phải sang trái: chuyển tọa độ mới sang chuẩn, thực hiện biến đổi, rồi chuyển kết quả trở lại tọa độ mới.

Ví dụ chọn \(\mathbf b_1=(2,0)^T\), \(\mathbf b_2=(0,1)^T\), tức:

\[
B=\begin{bmatrix}2&0\\0&1\end{bmatrix}.
\]

Phép quay \(90^\circ\) có ma trận trong cơ sở mới:

\[
B^{-1}RB
=\begin{bmatrix}0&-1/2\\2&0\end{bmatrix}.
\]

Ma trận này không có hình thức quay quen thuộc, nhưng vẫn biểu diễn cùng phép quay hình học. Công thức độ dài bằng căn tổng bình phương tọa độ không còn áp dụng nguyên văn cho tọa độ trong cơ sở mới này, vì hai vectơ cơ sở không cùng độ dài đơn vị.

Cần phân biệt hai thao tác:

- Biến đổi đối tượng trong một hệ tọa độ cố định.
- Giữ nguyên đối tượng nhưng thay cách ghi tọa độ.

Cùng một phép nhân ma trận có thể xuất hiện trong cả hai ngữ cảnh, nhưng ý nghĩa mô hình khác nhau.

## 13. Đưa mô hình vào giả mã

Với ma trận affine \(3\times3\) có hàng cuối \([0,0,1]\), có thể áp dụng cho điểm hai chiều như sau:

```text
applyAffine2D(M, x, y):
    require M has 3 rows and 3 columns
    require last row of M is [0, 0, 1]

    newX = M[0][0] * x + M[0][1] * y + M[0][2]
    newY = M[1][0] * x + M[1][1] * y + M[1][2]

    return (newX, newY)
```

Hai kết quả phải được tính từ cùng tọa độ đầu vào. Nếu ghi đè `x` trước khi tính `newY`, chương trình có thể vô tình dùng giá trị đã biến đổi trong công thức thứ hai.

Để ghép ma trận:

```text
multiply(B, A):
    require columns(B) == rows(A)
    C = zero matrix with rows(B) rows and columns(A) columns

    for i from 0 to rows(B) - 1:
        for j from 0 to columns(A) - 1:
            for k from 0 to columns(B) - 1:
                C[i][j] = C[i][j] + B[i][k] * A[k][j]

    return C
```

Thuật toán trực tiếp này dùng \(O(pmn)\) phép toán số học cho tích ma trận \(p\times m\) với \(m\times n\). Với kích thước cố định như \(3\times3\), số phép toán không tăng theo số điểm cần biến đổi.

Nếu cùng một chuỗi biến đổi được áp dụng cho rất nhiều điểm, có thể tính ma trận tổng hợp một lần. Việc này thay nhiều lần áp dụng ma trận cho từng điểm bằng một lần áp dụng ma trận tổng hợp, trong khi ý nghĩa toán học được giữ nhờ tính kết hợp.

### Quy ước lưu trữ và quy ước đại số

Mảng hai chiều trong bộ nhớ có thể được tổ chức theo hàng hoặc theo cột. Đây là vấn đề lưu trữ, khác với việc thư viện dùng vectơ hàng hay vectơ cột.

Nếu dùng vectơ hàng và viết \(\mathbf y^T=\mathbf x^T A^T\), các công thức phải chuyển đổi nhất quán. Không được chỉ sao chép thứ tự nhân từ tài liệu dùng quy ước khác.

Trong một API, hãy xác nhận đồng thời: chiều của vectơ, thứ tự áp dụng phép ghép, vị trí hệ số tịnh tiến và hệ tọa độ. Sự phù hợp giữa các quy ước giúp công thức toán học và mã nguồn mô tả cùng một thao tác.

## 14. Kiểm tra mô hình và giới hạn số học

Một số kiểm tra nhỏ giúp phát hiện lỗi mô hình:

1. **Thử gốc tọa độ.** Với phép tuyến tính, kết quả phải là gốc; với phép affine, ảnh của gốc là vectơ tịnh tiến.
2. **Thử vectơ cơ sở.** Kết quả của phép tuyến tính phải bằng các cột tương ứng của ma trận.
3. **Thử điểm dễ tính.** Chẳng hạn quay \(90^\circ\) biến \((1,0)\) thành \((0,1)\) theo quy ước trục đã nêu.
4. **So sánh ghép và từng bước.** Kiểm tra \((BA)\mathbf x\) với \(B(A\mathbf x)\) để phát hiện sai thứ tự hoặc sai phép nhân.
5. **Kiểm tra hoàn tác khi có nghịch đảo.** Áp dụng phép biến đổi rồi phép đảo phải khôi phục đầu vào trong mô hình số học chính xác.

Các ví dụ hữu hạn hỗ trợ kiểm tra cài đặt nhưng không thay thế chứng minh một công thức tổng quát.

Mô hình trên dùng số thực chính xác. Máy tính thường dùng số hữu hạn độ chính xác, nên kết quả tính có thể sai khác nhỏ vì làm tròn. Một ma trận khả nghịch về mặt toán học cũng có thể dẫn tới việc khôi phục nhạy với sai số đầu vào. Vì vậy, không nên đồng nhất “định thức khác không” với “mọi phép tính nghịch đảo trên máy đều đáng tin cậy như nhau”.

Trong cài đặt dùng số gần đúng, phép so sánh kết quả cần xét sai số phù hợp với quy mô dữ liệu và mục tiêu ứng dụng. Không có một ngưỡng sai số duy nhất thích hợp cho mọi bài toán. Việc phân tích ổn định số là một lớp bổ sung ngoài mô hình đại số cơ bản của bài này.

## 15. Bài tập thực hành

### Bài 1 — Dựng ma trận từ ảnh cơ sở

Một phép tuyến tính biến \((1,0)^T\) thành \((1,2)^T\), và \((0,1)^T\) thành \((-1,3)^T\). Hãy viết ma trận và tìm ảnh của \((2,1)^T\).

**Gợi ý kết quả.** Hai ảnh cơ sở là hai cột:

\[
A=\begin{bmatrix}1&-1\\2&3\end{bmatrix},
\qquad
A\begin{bmatrix}2\\1\end{bmatrix}
=\begin{bmatrix}1\\7\end{bmatrix}.
\]

### Bài 2 — Nhận diện phần affine

Phép biến đổi \((x,y)\mapsto(2x+y+4,3y-1)\) có tuyến tính không? Hãy tách \(A\), \(\mathbf b\) và viết ma trận thuần nhất.

**Gợi ý kết quả.** Đây là phép affine với:

\[
A=\begin{bmatrix}2&1\\0&3\end{bmatrix},
\quad
\mathbf b=\begin{bmatrix}4\\-1\end{bmatrix},
\quad
M=\begin{bmatrix}2&1&4\\0&3&-1\\0&0&1\end{bmatrix}.
\]

Ảnh của gốc là \((4,-1)\), nên không tuyến tính trên \(\mathbb R^2\).

### Bài 3 — Kiểm tra thứ tự

Cho phép co giãn đều hệ số \(2\) và phép tịnh tiến thêm \((1,0)\). Tìm ảnh của \((1,1)\) khi thực hiện hai thứ tự khác nhau.

**Gợi ý kết quả.** Co giãn rồi tịnh tiến cho \((3,2)\); tịnh tiến rồi co giãn cho \((4,2)\). Ngay cả co giãn đều cũng không nhất thiết giao hoán với tịnh tiến.

### Bài 4 — Phân tích mất thông tin

Với \(A=\begin{bmatrix}1&1\\2&2\end{bmatrix}\), hãy tìm một vectơ khác không bị biến thành vectơ không. Từ đó giải thích vì sao không có nghịch đảo hai phía.

**Gợi ý kết quả.** Chọn \(\mathbf v=(1,-1)^T\). Ta có \(A\mathbf v=\mathbf0\), nên \(\mathbf x\) và \(\mathbf x+\mathbf v\) có cùng ảnh. Đồng thời \(\det(A)=0\).

### Bài 5 — Quay quanh một điểm

Quay điểm \((3,1)\) góc \(90^\circ\) ngược chiều kim đồng hồ quanh tâm \((1,1)\). Hãy dùng cách tịnh tiến về gốc, quay rồi tịnh tiến trở lại.

**Gợi ý kết quả.** Vectơ tương đối là \((2,0)\), sau quay thành \((0,2)\), nên điểm cuối là \((1,3)\).

### Bài 6 — Điểm và vectơ dịch chuyển

Cùng một ma trận affine tịnh tiến thêm \((3,-2)\) được áp dụng cho điểm \((2,1)\) và vectơ dịch chuyển \((2,1)\). Hãy viết hai biểu diễn thuần nhất và so sánh kết quả.

**Gợi ý kết quả.** Điểm dùng \((2,1,1)^T\) và thành \((5,-1,1)^T\). Vectơ dịch chuyển dùng \((2,1,0)^T\) và giữ nguyên dưới phép tịnh tiến thuần túy.

## 16. Quy trình xây dựng một phép biến đổi

Khi gặp một bài toán mới, có thể làm theo các bước:

1. Xác định dữ liệu đầu vào, đầu ra, số chiều và ý nghĩa từng thành phần.
2. Chọn hệ tọa độ, cơ sở, đơn vị và quy ước vectơ hàng hoặc vectơ cột.
3. Kiểm tra phép biến đổi là tuyến tính, affine hay thuộc một lớp khác.
4. Nếu tuyến tính, dùng ảnh của các vectơ cơ sở để dựng ma trận.
5. Nếu có tịnh tiến, dùng dạng \(A\mathbf x+\mathbf b\) hoặc tọa độ thuần nhất phù hợp.
6. Ghi thứ tự thao tác trước khi nhân các ma trận.
7. Xét khả nghịch, thông tin mất đi và các đại lượng cần bảo toàn.
8. Kiểm tra vài trường hợp có thể tính bằng tay, rồi đối chiếu mô hình với quy ước của cài đặt.

Ma trận giúp biến một mô tả thao tác thành một đối tượng toán học có thể tính và suy luận. Giá trị của biểu diễn này nằm ở sự nhất quán giữa ý nghĩa dữ liệu, phép biến đổi, hệ tọa độ và thứ tự hợp thành; các con số trong ma trận chỉ có thể được diễn giải chính xác khi những điều đó đã rõ.