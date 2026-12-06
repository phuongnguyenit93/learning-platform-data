# Trị riêng, vectơ riêng và phương trình đặc trưng

## 1. Ý tưởng về trị riêng và vectơ riêng

Một ma trận vuông biểu diễn một phép biến đổi tuyến tính. Thông thường, phép biến đổi làm thay đổi cả độ dài lẫn hướng của vectơ. Tuy nhiên, có những vectơ mà sau khi biến đổi, chúng vẫn nằm trên cùng một đường thẳng qua gốc tọa độ; chúng chỉ bị co giãn hoặc đổi chiều. Những vectơ đó là **vectơ riêng**, còn hệ số co giãn tương ứng là **trị riêng**.

Cho ma trận vuông \(A\in\mathbb F^{n\times n}\), trong đó \(\mathbb F\) thường là \(\mathbb R\) hoặc \(\mathbb C\). Một số \(\lambda\in\mathbb F\) được gọi là **trị riêng** của \(A\) nếu tồn tại vectơ \(v\ne0\) sao cho

\[
\boxed{Av=\lambda v.}
\]

Vectơ khác không \(v\) thỏa mãn đẳng thức trên được gọi là **vectơ riêng ứng với trị riêng \(\lambda\)**.

Điều kiện \(v\ne0\) rất quan trọng. Vectơ không luôn thỏa mãn \(A0=\lambda0\) với mọi \(\lambda\), nên nếu không loại vectơ không thì mọi số đều có vẻ là trị riêng.

Nếu \(\lambda>0\) trong trường hợp thực, phép biến đổi giữ hướng của vectơ riêng và nhân độ dài với \(\lambda\). Nếu \(\lambda<0\), vectơ bị đổi chiều và co giãn theo hệ số \(|\lambda|\). Nếu \(\lambda=0\), vectơ riêng bị biến đổi thành vectơ không.

## 2. Phương trình trị riêng

Từ định nghĩa,

\[
Av=\lambda v.
\]

Chuyển vế và đưa \(\lambda\) vào ma trận đơn vị:

\[
Av-\lambda v=0
\quad\Longleftrightarrow\quad
(A-\lambda I)v=0.
\]

Đây là một hệ phương trình tuyến tính thuần nhất theo vectơ \(v\). Để tồn tại nghiệm khác không, ma trận hệ số \(A-\lambda I\) phải suy biến. Với ma trận vuông, điều này tương đương định thức bằng 0:

\[
\boxed{\det(A-\lambda I)=0.}
\]

Phương trình này được gọi là **phương trình đặc trưng** của ma trận. Ta cũng có thể định nghĩa đa thức đặc trưng bằng quy ước

\[
\boxed{p_A(\lambda)=\det(\lambda I-A).}
\]

Hai biểu thức \(\det(A-\lambda I)\) và \(\det(\lambda I-A)\) chỉ khác nhau bởi hệ số \((-1)^n\), nên có cùng các nghiệm. Các nghiệm của đa thức đặc trưng chính là các trị riêng của \(A\) trên trường đang xét.

Một ma trận \(n\times n\) có đa thức đặc trưng bậc \(n\). Trên trường số phức, đa thức này có đúng \(n\) nghiệm nếu tính cả bội. Trên trường số thực, một số nghiệm có thể là số phức; khi đó chúng không phải trị riêng thực, nhưng vẫn là trị riêng khi xem ma trận như một phép biến đổi trên không gian phức.

## 3. Cách tìm trị riêng và vectơ riêng

Với một ma trận vuông \(A\), quy trình cơ bản gồm hai giai đoạn.

**Giai đoạn 1: Tìm trị riêng**

1. Lập ma trận \(\lambda I-A\).
2. Tính đa thức đặc trưng \(p_A(\lambda)=\det(\lambda I-A)\).
3. Giải phương trình \(p_A(\lambda)=0\).
4. Các nghiệm tìm được là các trị riêng.

**Giai đoạn 2: Tìm vectơ riêng**

Với mỗi trị riêng \(\lambda\):

1. Lập ma trận \(A-\lambda I\).
2. Giải hệ thuần nhất
   \[
   (A-\lambda I)v=0.
   \]
3. Tìm không gian nghiệm khác không.
4. Mọi vectơ khác không trong không gian nghiệm là vectơ riêng ứng với \(\lambda\).

Tập nghiệm của hệ này, kể cả vectơ không, được gọi là **không gian riêng** (eigenspace) ứng với \(\lambda\):

\[
\boxed{E_\lambda=\ker(A-\lambda I).}
\]

Không gian riêng là một không gian con. Nó luôn chứa vectơ không, nhưng khi gọi một vectơ cụ thể là vectơ riêng thì phải chọn vectơ khác không.

## 4. Ví dụ đầy đủ với ma trận \(2\times2\)

Xét ma trận

\[
A=
\begin{bmatrix}
4&1\\
2&3
\end{bmatrix}.
\]

### 4.1. Tìm trị riêng

Ta có

\[
\lambda I-A=
\begin{bmatrix}
\lambda-4&-1\\
-2&\lambda-3
\end{bmatrix}.
\]

Đa thức đặc trưng:

\[
\begin{aligned}
p_A(\lambda)
&=\det(\lambda I-A)\\
&=(\lambda-4)(\lambda-3)-2\\
&=\lambda^2-7\lambda+10\\
&=(\lambda-5)(\lambda-2).
\end{aligned}
\]

Phương trình đặc trưng có hai nghiệm:

\[
\boxed{\lambda_1=5,\qquad\lambda_2=2.}
\]

Đây là hai trị riêng của \(A\).

### 4.2. Tìm vectơ riêng ứng với \(\lambda_1=5\)

Giải

\[
(A-5I)v=0.
\]

Ta có

\[
A-5I=
\begin{bmatrix}
-1&1\\
2&-2
\end{bmatrix}.
\]

Đặt \(v=(x,y)^T\), hệ phương trình trở thành

\[
-x+y=0,\qquad 2x-2y=0.
\]

Suy ra \(y=x\). Chọn \(x=1\), ta được một vectơ riêng:

\[
v_1=
\begin{bmatrix}
1\\1
\end{bmatrix}.
\]

Mọi vectơ riêng ứng với trị riêng 5 có dạng \(t(1,1)^T\), với \(t\ne0\). Không gian riêng là

\[
E_5=\operatorname{span}
\left\{
\begin{bmatrix}1\\1\end{bmatrix}
\right\}.
\]

Kiểm tra trực tiếp:

\[
A
\begin{bmatrix}1\\1\end{bmatrix}
=
\begin{bmatrix}5\\5\end{bmatrix}
=5
\begin{bmatrix}1\\1\end{bmatrix}.
\]

### 4.3. Tìm vectơ riêng ứng với \(\lambda_2=2\)

Giải

\[
(A-2I)v=0.
\]

Ta có

\[
A-2I=
\begin{bmatrix}
2&1\\
2&1
\end{bmatrix}.
\]

Hệ phương trình là

\[
2x+y=0.
\]

Chọn \(x=1\), suy ra \(y=-2\). Một vectơ riêng là

\[
v_2=
\begin{bmatrix}
1\\-2
\end{bmatrix}.
\]

Không gian riêng:

\[
E_2=\operatorname{span}
\left\{
\begin{bmatrix}1\\-2\end{bmatrix}
\right\}.
\]

Kiểm tra:

\[
A
\begin{bmatrix}1\\-2\end{bmatrix}
=
\begin{bmatrix}2\\-4\end{bmatrix}
=2
\begin{bmatrix}1\\-2\end{bmatrix}.
\]

Như vậy, hai trị riêng là 5 và 2, với các hướng riêng lần lượt là \((1,1)^T\) và \((1,-2)^T\).

## 5. Công thức đặc trưng cho ma trận \(2\times2\)

Với

\[
A=
\begin{bmatrix}
a&b\\
c&d
\end{bmatrix},
\]

ta có

\[
\begin{aligned}
p_A(\lambda)
&=\det
\begin{bmatrix}
\lambda-a&-b\\
-c&\lambda-d
\end{bmatrix}\\
&=(\lambda-a)(\lambda-d)-bc\\
&=\lambda^2-(a+d)\lambda+(ad-bc).
\end{aligned}
\]

Do đó,

\[
\boxed{
p_A(\lambda)
=\lambda^2-\operatorname{tr}(A)\lambda+\det(A),
}
\]

trong đó \(\operatorname{tr}(A)=a+d\) là vết của ma trận.

Nếu biệt thức

\[
\Delta=(a+d)^2-4(ad-bc)
\]

không âm, hai trị riêng thực (có thể trùng nhau) là

\[
\boxed{
\lambda_{1,2}
=\frac{a+d\pm\sqrt{\Delta}}{2}.
}
\]

Nếu \(\Delta<0\), ma trận thực có hai trị riêng phức liên hợp. Công thức này giúp tính nhanh trị riêng của ma trận \(2\times2\), nhưng với ma trận kích thước lớn hơn ta cần giải đa thức đặc trưng bậc cao hoặc dùng thuật toán số.

## 6. Trị riêng bằng 0 và tính khả nghịch

Một số \(\lambda=0\) là trị riêng của \(A\) khi và chỉ khi

\[
\det(A-0I)=\det(A)=0.
\]

Do đó,

\[
\boxed{
0\text{ là trị riêng của }A
\iff A\text{ suy biến}
\iff A\text{ không khả nghịch}.
}
\]

Giải thích trực tiếp: nếu \(Av=0\) với \(v\ne0\), ánh xạ do \(A\) xác định đưa một vectơ khác không về vectơ không, nên không thể là ánh xạ một-một. Ngược lại, nếu \(A\) suy biến thì hệ \(Av=0\) có nghiệm khác không, và nghiệm đó là vectơ riêng ứng với trị riêng 0.

Vì vậy, một ma trận vuông khả nghịch không có trị riêng bằng 0. Nếu ma trận có trị riêng bằng 0, không thể tồn tại ma trận nghịch đảo của nó.

## 7. Bội đại số và bội hình học

Một trị riêng có thể xuất hiện nhiều lần trong đa thức đặc trưng. Ta phân biệt hai loại bội.

- **Bội đại số** của \(\lambda\) là số lần nhân tử \((t-\lambda)\) xuất hiện trong đa thức đặc trưng \(p_A(t)\).
- **Bội hình học** của \(\lambda\) là số chiều của không gian riêng \(E_\lambda=\ker(A-\lambda I)\).

Với mỗi trị riêng,

\[
\boxed{
1\le
\dim E_\lambda
\le
\text{bội đại số của }\lambda.
}
\]

Bội hình học không thể bằng 0 vì trị riêng được định nghĩa là giá trị làm cho hệ \((A-\lambda I)v=0\) có nghiệm khác không. Bội hình học không vượt quá bội đại số là một kết quả cơ bản của đại số tuyến tính.

### 7.1. Ví dụ: trị riêng lặp nhưng chỉ có một hướng riêng

Xét

\[
A=
\begin{bmatrix}
1&1\\
0&1
\end{bmatrix}.
\]

Đa thức đặc trưng:

\[
p_A(\lambda)
=\det
\begin{bmatrix}
\lambda-1&-1\\
0&\lambda-1
\end{bmatrix}
=(\lambda-1)^2.
\]

Trị riêng duy nhất là \(\lambda=1\), có bội đại số bằng 2.

Tìm vectơ riêng:

\[
A-I=
\begin{bmatrix}
0&1\\
0&0
\end{bmatrix}.
\]

Hệ \((A-I)v=0\) yêu cầu \(y=0\), còn \(x\) tùy ý. Vì vậy,

\[
E_1=\operatorname{span}
\left\{
\begin{bmatrix}1\\0\end{bmatrix}
\right\},
\]

nên bội hình học bằng 1.

Trị riêng lặp không bảo đảm có đủ số vectơ riêng độc lập tuyến tính.

### 7.2. Ví dụ: ma trận đơn vị

Với ma trận đơn vị \(I_2\),

\[
p_{I_2}(\lambda)=(\lambda-1)^2.
\]

Trị riêng 1 có bội đại số bằng 2. Mặt khác,

\[
(I_2-I_2)v=0
\]

đúng với mọi \(v\in\mathbb R^2\), nên không gian riêng là toàn bộ \(\mathbb R^2\), có số chiều 2. Bội hình học cũng bằng 2.

Hai ví dụ cho thấy cùng một đa thức đặc trưng có thể đi kèm cấu trúc không gian riêng khác nhau.

## 8. Các tính chất hữu ích của trị riêng

Với ma trận vuông \(A\) kích thước \(n\times n\), các trị riêng được tính với bội đại số có một số quan hệ quan trọng.

### 8.1. Tổng trị riêng bằng vết

Nếu xét các trị riêng trên trường số phức và tính cả bội đại số, ta có

\[
\boxed{
\sum_{i=1}^{n}\lambda_i=\operatorname{tr}(A).
}
\]

Đây là hệ quả của việc hệ số của \(\lambda^{n-1}\) trong đa thức đặc trưng bằng \(-\operatorname{tr}(A)\).

### 8.2. Tích trị riêng bằng định thức

Tương tự,

\[
\boxed{
\prod_{i=1}^{n}\lambda_i=\det(A).
}
\]

Hệ quả là nếu có ít nhất một trị riêng bằng 0 thì định thức bằng 0, phù hợp với tiêu chuẩn khả nghịch ở phần trước.

### 8.3. Ma trận tam giác và ma trận đường chéo

Nếu \(A\) là ma trận tam giác trên, tam giác dưới hoặc ma trận đường chéo, đa thức đặc trưng là tích các nhân tử ứng với các phần tử trên đường chéo chính:

\[
p_A(\lambda)=\prod_{i=1}^{n}(\lambda-a_{ii}).
\]

Vì vậy, các trị riêng chính là các phần tử trên đường chéo chính, tính cả số lần lặp.

Ví dụ:

\[
A=
\begin{bmatrix}
2&1&0\\
0&-1&3\\
0&0&4
\end{bmatrix}
\]

có các trị riêng \(2,-1,4\).

### 8.4. Vectơ riêng ứng với các trị riêng khác nhau độc lập tuyến tính

Nếu \(v_1,\ldots,v_k\) là các vectơ riêng ứng với các trị riêng đôi một khác nhau \(\lambda_1,\ldots,\lambda_k\), thì các vectơ \(v_1,\ldots,v_k\) độc lập tuyến tính.

Kết quả này giải thích vì sao một ma trận có \(n\) trị riêng phân biệt sẽ có \(n\) vectơ riêng độc lập tuyến tính, và vì sao điều đó quan trọng khi xét khả năng chéo hóa ma trận.

## 9. Ma trận thực có thể có trị riêng phức

Không phải ma trận có phần tử thực nào cũng có trị riêng thực.

Xét ma trận quay một góc 90 độ:

\[
R=
\begin{bmatrix}
0&-1\\
1&0
\end{bmatrix}.
\]

Đa thức đặc trưng:

\[
p_R(\lambda)
=\det
\begin{bmatrix}
\lambda&1\\
-1&\lambda
\end{bmatrix}
=\lambda^2+1.
\]

Nghiệm là

\[
\lambda_1=i,\qquad\lambda_2=-i.
\]

Vì phương trình \(\lambda^2+1=0\) không có nghiệm thực, ma trận này không có trị riêng thực. Về hình học trên mặt phẳng thực, phép quay 90 độ không giữ nguyên bất kỳ đường thẳng thực nào qua gốc.

Khi mở rộng không gian từ \(\mathbb R^2\) sang \(\mathbb C^2\), các trị riêng \(i,-i\) và vectơ riêng tương ứng tồn tại. Điều này rất quan trọng khi nghiên cứu ma trận thực không đối xứng hoặc các hệ động lực có dao động.

## 10. Ma trận đối xứng thực

Một kết quả đặc biệt hữu ích là **định lý phổ**: mọi ma trận đối xứng thực đều có các trị riêng thực và có thể được chéo hóa bằng một ma trận trực giao.

Nếu \(A=A^T\), tồn tại ma trận trực giao \(Q\) và ma trận đường chéo \(D\) sao cho

\[
\boxed{A=QDQ^T.}
\]

Các cột của \(Q\) là một hệ vectơ riêng trực chuẩn của \(A\); các phần tử đường chéo của \(D\) là các trị riêng tương ứng.

Kết quả này mạnh hơn việc chỉ biết các trị riêng. Nó cho phép biểu diễn phép biến đổi trong một hệ tọa độ gồm các hướng riêng vuông góc với nhau.

Ví dụ:

\[
A=
\begin{bmatrix}
2&0\\
0&5
\end{bmatrix}
\]

đã là ma trận đường chéo. Hai vectơ cơ sở chuẩn là vectơ riêng, với trị riêng lần lượt là 2 và 5.

## 11. Ý nghĩa hình học và ứng dụng trong khoa học máy tính

Nếu \(Av=\lambda v\), đường thẳng sinh bởi \(v\) được phép biến đổi \(A\) giữ nguyên. Vectơ trên đường thẳng đó chỉ thay đổi hệ số.

Trị riêng giúp xác định những hướng mà phép biến đổi tác động đơn giản nhất:

- \(|\lambda|>1\): thành phần theo hướng riêng được khuếch đại khi áp dụng phép biến đổi.
- \(0<|\lambda|<1\): thành phần theo hướng riêng bị thu nhỏ.
- \(\lambda=1\): thành phần theo hướng riêng được giữ nguyên.
- \(\lambda=-1\): thành phần đổi chiều nhưng giữ độ dài.
- \(\lambda=0\): thành phần theo hướng riêng bị triệt tiêu.

Trong một hệ tuyến tính rời rạc

\[
x_{k+1}=Ax_k,
\]

ta có \(x_k=A^kx_0\). Nếu \(A\) chéo hóa được, việc biểu diễn \(x_0\) theo các vectơ riêng giúp hiểu từng thành phần phát triển theo lũy thừa \(\lambda_i^k\). Khi mọi trị riêng có mô-đun nhỏ hơn 1, \(A^k\) tiến về ma trận không; hệ tiến về trạng thái 0 với mọi trạng thái ban đầu.

Một số ứng dụng:

- **Phân tích ổn định:** trị riêng giúp đánh giá một hệ tuyến tính có khuếch đại hay làm suy giảm nhiễu.
- **Đồ họa và biến đổi hình học:** trị riêng mô tả các hướng đặc biệt dưới phép co giãn hoặc biến đổi tuyến tính.
- **Phân tích dữ liệu:** trị riêng của ma trận hiệp phương sai cho biết các hướng có phương sai lớn trong phân tích thành phần chính (PCA).
- **Đồ thị và mạng:** trị riêng của ma trận kề hoặc ma trận Laplace cung cấp thông tin về cấu trúc, mức liên kết và các đặc trưng phổ của mạng.

Trong PCA, các vectơ riêng của ma trận hiệp phương sai xác định các trục thành phần chính; trị riêng tương ứng biểu thị phương sai theo từng trục. Vì ma trận hiệp phương sai là đối xứng và nửa xác định dương, các trị riêng của nó là số thực không âm.

## 12. Những lỗi thường gặp khi tính trị riêng

- **Dùng ma trận không vuông:** trị riêng và vectơ riêng theo định nghĩa \(Av=\lambda v\) áp dụng cho ma trận vuông.
- **Quên điều kiện vectơ riêng khác không:** nghiệm \(v=0\) không được xem là vectơ riêng.
- **Sai dấu khi lập định thức:** chọn \(\det(\lambda I-A)\) hoặc \(\det(A-\lambda I)\) đều được, nhưng phải dùng nhất quán.
- **Chỉ giải phương trình đặc trưng:** tìm trị riêng chưa đủ; cần giải \((A-\lambda I)v=0\) để tìm vectơ riêng.
- **Nhầm trị riêng với vectơ riêng:** trị riêng là một số; vectơ riêng là vectơ khác không.
- **Cho rằng trị riêng lặp luôn có nhiều vectơ riêng độc lập:** bội đại số có thể lớn hơn bội hình học.
- **Giả định mọi trị riêng của ma trận thực đều thực:** ma trận thực không đối xứng có thể có trị riêng phức.
- **Nhầm không gian riêng với tập vectơ riêng:** không gian riêng chứa cả vectơ không, còn vectơ riêng phải khác không.

## 13. Quy trình giải bài toán trị riêng

Khi được giao một ma trận cụ thể, có thể trình bày lời giải theo mẫu:

1. Ghi rõ ma trận \(A\) và kích thước \(n\times n\).
2. Lập \(p_A(\lambda)=\det(\lambda I-A)\).
3. Khai triển và phân tích đa thức đặc trưng.
4. Liệt kê các trị riêng, kể cả bội nếu có.
5. Với mỗi trị riêng \(\lambda\), giải \((A-\lambda I)v=0\).
6. Viết không gian riêng dưới dạng cơ sở hoặc span.
7. Kiểm tra một vectơ riêng bằng phép nhân trực tiếp \(Av=\lambda v\).
8. Nếu cần, xác định bội đại số, bội hình học hoặc kiểm tra số vectơ riêng độc lập.

Khi tính bằng phần mềm, kết quả trị riêng của ma trận lớn thường được tìm bằng thuật toán số. Sai số làm tròn có thể khiến các giá trị gần nhau không được hiển thị giống hệt nhau; cần phân biệt trị riêng lặp chính xác với các trị riêng chỉ gần nhau về số học.

## 14. Bài tập tự kiểm tra

**Bài 1.** Cho

\[
A=
\begin{bmatrix}
3&0\\
0&-2
\end{bmatrix}.
\]

Tìm các trị riêng và một vectơ riêng tương ứng với mỗi trị riêng.

**Bài 2.** Cho

\[
B=
\begin{bmatrix}
2&1\\
1&2
\end{bmatrix}.
\]

Lập đa thức đặc trưng, tìm trị riêng và tìm các không gian riêng.

**Bài 3.** Một ma trận vuông có trị riêng bằng 0. Có thể kết luận gì về định thức và tính khả nghịch của ma trận?

**Bài 4.** Ma trận

\[
C=
\begin{bmatrix}
1&1\\
0&1
\end{bmatrix}
\]

có trị riêng nào? Bội đại số và bội hình học của trị riêng đó là bao nhiêu?

**Bài 5.** Cho ma trận quay

\[
R=
\begin{bmatrix}
0&-1\\
1&0
\end{bmatrix}.
\]

Tìm đa thức đặc trưng và giải thích vì sao \(R\) không có trị riêng thực.

**Bài 6.** Phát biểu mối quan hệ giữa tổng các trị riêng, tích các trị riêng, vết và định thức của ma trận vuông. Các trị riêng được tính theo quy ước nào?

**Đáp án kiểm tra:**

- Bài 1:

\[
p_A(\lambda)=(\lambda-3)(\lambda+2).
\]

Các trị riêng là \(3\) và \(-2\). Với \(\lambda=3\), có thể chọn \(v_1=(1,0)^T\); với \(\lambda=-2\), có thể chọn \(v_2=(0,1)^T\).

- Bài 2:

\[
\begin{aligned}
p_B(\lambda)
&=\det
\begin{bmatrix}
\lambda-2&-1\\
-1&\lambda-2
\end{bmatrix}\\
&=(\lambda-2)^2-1\\
&=(\lambda-3)(\lambda-1).
\end{aligned}
\]

Các trị riêng là 3 và 1. Với \(\lambda=3\), hệ cho \(x=y\), nên \(E_3=\operatorname{span}\{(1,1)^T\}\). Với \(\lambda=1\), hệ cho \(x=-y\), nên \(E_1=\operatorname{span}\{(1,-1)^T\}\).

- Bài 3: \(\det(A)=0\), nên ma trận suy biến và không khả nghịch.

- Bài 4: Đa thức đặc trưng là \((\lambda-1)^2\), nên trị riêng 1 có bội đại số 2. Hệ \((C-I)v=0\) yêu cầu \(y=0\), do đó không gian riêng có cơ sở \((1,0)^T\) và bội hình học bằng 1.

- Bài 5:

\[
p_R(\lambda)=\lambda^2+1.
\]

Nghiệm là \(i,-i\), không phải số thực. Vì phương trình đặc trưng không có nghiệm thực nên ma trận không có trị riêng thực.

- Bài 6: Nếu tính các trị riêng trên trường số phức và tính cả bội đại số, tổng các trị riêng bằng \(\operatorname{tr}(A)\), còn tích các trị riêng bằng \(\det(A)\).

Trị riêng là những hệ số co giãn gắn với các hướng đặc biệt mà phép biến đổi tuyến tính giữ nguyên đường thẳng sinh bởi chúng. Phương trình đặc trưng giúp tìm các trị riêng; hệ thuần nhất \((A-\lambda I)v=0\) cho các vectơ riêng. Phân biệt trị riêng, vectơ riêng, không gian riêng và hai loại bội là nền tảng để tiếp tục học chéo hóa và các phép phân rã ma trận.
