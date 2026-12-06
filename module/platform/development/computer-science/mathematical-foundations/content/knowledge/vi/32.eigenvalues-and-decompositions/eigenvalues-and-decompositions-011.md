# Ứng dụng phổ và lũy thừa ma trận vào quá trình lặp

## 1. Vì sao trị riêng quan trọng trong quá trình lặp?

Nhiều thuật toán và hệ thống cập nhật trạng thái bằng cách lặp đi lặp lại cùng một phép biến đổi. Ví dụ:

- Một thuật toán số liên tục cập nhật nghiệm gần đúng của hệ phương trình.
- Một mô hình mô phỏng cập nhật trạng thái của hệ thống qua từng bước thời gian.
- Một chuỗi Markov cập nhật phân phối trạng thái sau mỗi lượt chuyển.
- Thuật toán lặp trên đồ thị lan truyền thông tin hoặc tính số hành trình có độ dài tăng dần.

Một quá trình tuyến tính cơ bản có dạng

\[
\boxed{x_{k+1}=Ax_k,}
\]

trong đó \(x_k\) là trạng thái tại bước \(k\), còn \(A\) là ma trận biến đổi cố định. Sau \(k\) bước,

\[
\boxed{x_k=A^kx_0.}
\]

Vì vậy, muốn hiểu trạng thái thay đổi thế nào khi số bước tăng, ta cần hiểu lũy thừa \(A^k\). Trị riêng và vectơ riêng cung cấp những hướng mà phép biến đổi tác động bằng cách nhân với một hệ số đơn giản. Chúng cho phép phân tích sự khuếch đại, suy giảm và ổn định của quá trình lặp.

## 2. Lũy thừa ma trận tác động lên vectơ riêng

Nếu \(v\ne0\) là vectơ riêng của \(A\) ứng với trị riêng \(\lambda\), thì

\[
Av=\lambda v.
\]

Áp dụng \(A\) thêm một lần:

\[
A^2v=A(Av)=A(\lambda v)=\lambda Av=\lambda^2v.
\]

Lặp lại lập luận, với mọi số nguyên \(k\ge0\),

\[
\boxed{A^kv=\lambda^kv.}
\]

Như vậy, trên hướng riêng \(v\), lũy thừa ma trận chỉ nhân thành phần đó với \(\lambda^k\).

Ý nghĩa của \(\lambda^k\):

- Nếu \(|\lambda|<1\), thành phần theo hướng riêng giảm dần về 0.
- Nếu \(|\lambda|>1\), thành phần theo hướng riêng tăng theo cấp số nhân nếu hệ số ban đầu khác 0.
- Nếu \(\lambda=1\), thành phần được giữ nguyên.
- Nếu \(\lambda=-1\), thành phần đổi dấu qua mỗi bước nhưng giữ nguyên độ lớn.
- Nếu \(|\lambda|=1\) và \(\lambda\) phức, thành phần có thể quay pha mà không giảm độ lớn.

Đối với một trạng thái tổng hợp từ nhiều hướng riêng, mỗi thành phần tiến triển theo trị riêng tương ứng. Vì thế, trị riêng có mô-đun lớn nhất thường chi phối hành vi dài hạn của quá trình.

## 3. Phân tích lũy thừa khi ma trận chéo hóa được

Ma trận vuông \(A\) kích thước \(n\times n\) được gọi là **chéo hóa được** nếu tồn tại ma trận khả nghịch \(P\) và ma trận đường chéo \(D\) sao cho

\[
\boxed{A=PDP^{-1}.}
\]

Các cột của \(P\) là các vectơ riêng độc lập tuyến tính của \(A\); các phần tử trên đường chéo của \(D\) là các trị riêng tương ứng:

\[
D=\operatorname{diag}(\lambda_1,\ldots,\lambda_n).
\]

Từ tính kết hợp của phép nhân ma trận,

\[
\begin{aligned}
A^2&=(PDP^{-1})(PDP^{-1})
=PD^2P^{-1},\\
A^3&=PD^3P^{-1}.
\end{aligned}
\]

Tổng quát:

\[
\boxed{A^k=PD^kP^{-1}.}
\]

Do \(D\) là ma trận đường chéo,

\[
D^k=\operatorname{diag}
(\lambda_1^k,\ldots,\lambda_n^k).
\]

Ta có thể tính lũy thừa của \(A\) bằng cách lũy thừa từng trị riêng, rồi chuyển về hệ tọa độ ban đầu bằng \(P\) và \(P^{-1}\).

### 3.1. Phân tích trạng thái theo các hướng riêng

Nếu \(A\) chéo hóa được và \(v_1,\ldots,v_n\) là một cơ sở gồm các vectơ riêng, mọi trạng thái ban đầu có thể viết thành

\[
x_0=c_1v_1+\cdots+c_nv_n.
\]

Sau \(k\) bước:

\[
\boxed{
x_k=A^kx_0
=\sum_{i=1}^{n}c_i\lambda_i^kv_i.
}
\]

Hệ số \(c_i\) cho biết trạng thái ban đầu có bao nhiêu thành phần theo hướng riêng thứ \(i\). Trị riêng \(\lambda_i\) quyết định thành phần đó được khuếch đại, giữ nguyên hay suy giảm qua các bước.

Nếu \(c_i=0\), hướng riêng tương ứng không xuất hiện trong trạng thái ban đầu và không đóng góp vào quá trình lặp, dù trị riêng của nó có mô-đun lớn.

## 4. Ví dụ: một quá trình lặp hội tụ về trạng thái không

Xét

\[
A=
\begin{bmatrix}
0{,}7&0{,}2\\
0{,}2&0{,}7
\end{bmatrix},
\qquad
x_0=
\begin{bmatrix}
2\\0
\end{bmatrix}.
\]

Ma trận \(A\) đối xứng. Hai vectơ riêng trực chuẩn là

\[
v_1=\frac1{\sqrt2}
\begin{bmatrix}1\\1\end{bmatrix},
\qquad
v_2=\frac1{\sqrt2}
\begin{bmatrix}1\\-1\end{bmatrix}.
\]

Ta kiểm tra được

\[
Av_1=0{,}9v_1,\qquad
Av_2=0{,}5v_2.
\]

Vì vậy, các trị riêng là

\[
\lambda_1=0{,}9,\qquad\lambda_2=0{,}5.
\]

Trạng thái ban đầu có thể viết thành

\[
x_0=
\begin{bmatrix}1\\1\end{bmatrix}
+
\begin{bmatrix}1\\-1\end{bmatrix}.
\]

Sau \(k\) bước:

\[
\boxed{
x_k=
0{,}9^k
\begin{bmatrix}1\\1\end{bmatrix}
+
0{,}5^k
\begin{bmatrix}1\\-1\end{bmatrix}.
}
\]

Cả hai hệ số đều tiến về 0, nên

\[
\lim_{k\to\infty}x_k=0.
\]

Thành phần theo hướng \(v_1\) suy giảm chậm hơn vì \(0{,}9\) gần 1 hơn \(0{,}5\). Khi \(k\) đủ lớn, hướng \(v_1\) chi phối hướng của \(x_k\), dù độ dài toàn bộ trạng thái vẫn tiến về 0.

Ví dụ này cho thấy phổ của ma trận mô tả đồng thời tốc độ suy giảm và hướng chi phối của quá trình lặp.

## 5. Bán kính phổ và điều kiện hội tụ của lũy thừa ma trận

**Bán kính phổ** (spectral radius) của ma trận vuông \(A\) là mô-đun lớn nhất của các trị riêng:

\[
\boxed{
\rho(A)=\max_i|\lambda_i|.
}
\]

Một kết quả cơ bản trong đại số tuyến tính là

\[
\boxed{
A^k\longrightarrow0
\quad\Longleftrightarrow\quad
\rho(A)<1.
}
\]

Ở đây, \(A^k\to0\) nghĩa là mọi phần tử của ma trận lũy thừa tiến về 0; trong không gian hữu hạn chiều, điều này tương đương với hội tụ theo bất kỳ chuẩn ma trận nào.

### 5.1. Trường hợp ma trận chéo hóa được

Nếu \(A=PDP^{-1}\), thì

\[
A^k=PD^kP^{-1}.
\]

Khi \(\rho(A)<1\), mọi \(|\lambda_i|<1\), nên từng phần tử đường chéo \(\lambda_i^k\) tiến về 0. Vì vậy \(D^k\to0\), kéo theo \(A^k\to0\).

Ngược lại, nếu có trị riêng \(\lambda\) với \(|\lambda|\ge1\) và vectơ riêng \(v\ne0\), thì

\[
A^kv=\lambda^kv
\]

không tiến về 0. Do đó \(A^k\) không thể hội tụ về ma trận không.

### 5.2. Ma trận không chéo hóa được

Điều kiện \(\rho(A)<1\) vẫn đủ và cần ngay cả khi \(A\) không chéo hóa được. Có thể hiểu điều này qua dạng Jordan: lũy thừa của một khối Jordan chứa các số hạng dạng

\[
k^r\lambda^{k-r}
\]

với \(r\) hữu hạn. Nếu \(|\lambda|<1\), các số hạng đa thức theo \(k\) vẫn bị phần suy giảm theo cấp số nhân lấn át, nên tiến về 0.

Vì vậy, không cần giả sử ma trận chéo hóa được để dùng tiêu chuẩn bán kính phổ. Chéo hóa chỉ làm phép tính và cách giải thích trực quan hơn.

### 5.3. Đọc kết quả qua bán kính phổ

| Bán kính phổ | Hành vi của \(A^k\) | Ý nghĩa thường gặp |
|---|---|---|
| \(\rho(A)<1\) | \(A^k\to0\) | Mọi thành phần tự do suy giảm |
| \(\rho(A)>1\) | \(A^k\) không thể tiến về 0 | Có hướng có thể bị khuếch đại |
| \(\rho(A)=1\) | Cần xét cấu trúc các trị riêng trên đường tròn đơn vị | Có thể dao động, giữ nguyên hoặc tăng theo đa thức |

Khi \(\rho(A)>1\), không phải mọi trạng thái ban đầu đều nhất thiết phân kỳ. Một trạng thái nằm hoàn toàn trong không gian con ổn định có thể vẫn hội tụ. Tuy nhiên, tồn tại ít nhất một hướng riêng hoặc không gian bất biến có thành phần tăng trưởng.

## 6. Ma trận có khối Jordan và vai trò của bội hình học

Không phải ma trận nào cũng có đủ vectơ riêng độc lập để chéo hóa. Khi một trị riêng có bội đại số lớn hơn bội hình học, dạng Jordan giúp mô tả lũy thừa.

Xét khối Jordan

\[
J=
\begin{bmatrix}
r&1\\
0&r
\end{bmatrix},
\qquad r\ne0.
\]

Ta có

\[
\boxed{
J^k=
\begin{bmatrix}
r^k&kr^{k-1}\\
0&r^k
\end{bmatrix}.
}
\]

Ngoài các số hạng \(r^k\), còn xuất hiện số hạng \(kr^{k-1}\). Vì vậy, hành vi lặp không chỉ phụ thuộc vào trị riêng mà còn phụ thuộc cấu trúc các khối Jordan.

- Nếu \(|r|<1\), cả \(r^k\) và \(kr^{k-1}\) đều tiến về 0.
- Nếu \(|r|=1\), số hạng ngoài đường chéo có độ lớn \(k\), nên lũy thừa không bị chặn.
- Nếu \(r=0\), khối Jordan này là ma trận lũy linh và \(J^2=0\).

Do đó, khi có trị riêng trên đường tròn đơn vị \(|\lambda|=1\), cần kiểm tra bội hình học và các khối Jordan. Một trị riêng đơn vị có đủ vectơ riêng độc lập có thể tạo dao động hoặc thành phần không đổi; một khối Jordan lớn hơn 1 có thể tạo tăng trưởng theo đa thức.

## 7. Ổn định của hệ tuyến tính rời rạc

Xét hệ động lực tuyến tính

\[
\boxed{x_{k+1}=Ax_k.}
\]

Trạng thái cân bằng \(x=0\) luôn là một điểm bất động. Ta muốn biết nếu trạng thái ban đầu lệch khỏi 0, sai lệch sẽ giảm, giữ nguyên hay tăng lên.

- Nếu \(\rho(A)<1\), mọi trạng thái ban đầu đều tiến về 0. Điểm cân bằng 0 ổn định tiệm cận.
- Nếu \(\rho(A)>1\), hệ không ổn định theo nghĩa có những trạng thái ban đầu bị khuếch đại.
- Nếu \(\rho(A)=1\), cần kiểm tra các trị riêng trên đường tròn đơn vị và cấu trúc Jordan; không thể kết luận chỉ từ bán kính phổ.

Trong trường hợp \(\rho(A)=1\), nếu các khối Jordan ứng với trị riêng có mô-đun 1 đều có kích thước 1, các thành phần tương ứng có thể giữ độ lớn hoặc dao động nhưng không tăng theo đa thức. Nếu xuất hiện khối Jordan lớn hơn 1 trên đường tròn đơn vị, lũy thừa có thể tăng không bị chặn.

### 7.1. Hệ có đầu vào cố định và điểm bất động

Một quá trình lặp tổng quát hơn là

\[
\boxed{x_{k+1}=Ax_k+b,}
\]

trong đó \(b\) là vectơ cố định.

Điểm bất động \(x^*\) thỏa mãn

\[
x^*=Ax^*+b.
\]

Nếu \(I-A\) khả nghịch, điểm bất động duy nhất là

\[
\boxed{x^*=(I-A)^{-1}b.}
\]

Đặt sai lệch \(e_k=x_k-x^*\). Khi đó:

\[
\begin{aligned}
e_{k+1}
&=x_{k+1}-x^*\\
&=Ax_k+b-(Ax^*+b)\\
&=A(x_k-x^*)\\
&=Ae_k.
\end{aligned}
\]

Suy ra

\[
\boxed{e_k=A^ke_0.}
\]

Nếu \(\rho(A)<1\), ta có \(A^k\to0\), nên \(e_k\to0\) và \(x_k\to x^*\) với mọi trạng thái ban đầu. Điều kiện này cũng bảo đảm \(I-A\) khả nghịch vì 1 không phải trị riêng của \(A\).

Nếu \(\rho(A)\ge1\), một số quá trình vẫn có thể hội tụ với trạng thái ban đầu đặc biệt, nhưng không còn bảo đảm hội tụ cho mọi trạng thái ban đầu.

### 7.2. Ví dụ: lặp tìm điểm bất động

Cho

\[
A=
\begin{bmatrix}
0{,}7&0{,}2\\
0{,}2&0{,}7
\end{bmatrix},
\qquad
b=
\begin{bmatrix}
1\\0
\end{bmatrix}.
\]

Từ ví dụ trước, các trị riêng của \(A\) là \(0{,}9\) và \(0{,}5\), nên \(\rho(A)=0{,}9<1\).

Điểm bất động thỏa mãn

\[
(I-A)x^*=b,
\]

hay

\[
\begin{bmatrix}
0{,}3&-0{,}2\\
-0{,}2&0{,}3
\end{bmatrix}
\begin{bmatrix}
x_1^*\\x_2^*
\end{bmatrix}
=
\begin{bmatrix}1\\0\end{bmatrix}.
\]

Giải hệ, ta được

\[
x^*=
\begin{bmatrix}
6\\4
\end{bmatrix}.
\]

Vì sai lệch thỏa mãn \(e_k=A^ke_0\) và \(A^k\to0\), mọi trạng thái ban đầu đều hội tụ về \((6,4)^T\).

## 8. Chuỗi hình học ma trận

Khi \(\rho(A)<1\), tổng ma trận

\[
I+A+A^2+\cdots
\]

hội tụ. Từ đẳng thức hữu hạn

\[
(I-A)(I+A+\cdots+A^m)=I-A^{m+1},
\]

cho \(m\to\infty\), ta có \(A^{m+1}\to0\). Do đó,

\[
(I-A)\sum_{k=0}^{\infty}A^k=I.
\]

Tương tự ở phía còn lại, nên

\[
\boxed{
(I-A)^{-1}=\sum_{k=0}^{\infty}A^k
\qquad\text{khi }\rho(A)<1.
}
\]

Đây là chuỗi hình học ma trận, tương tự công thức số học \(1/(1-r)=1+r+r^2+\cdots\) khi \(|r|<1\).

Một ứng dụng là biểu diễn điểm bất động:

\[
x^*=(I-A)^{-1}b
=\sum_{k=0}^{\infty}A^kb.
\]

Mỗi số hạng \(A^kb\) có thể được hiểu là đóng góp của đầu vào \(b\) sau \(k\) lần tác động của hệ thống. Các đóng góp xa hơn giảm dần khi bán kính phổ nhỏ hơn 1.

Chuỗi này còn xuất hiện trong mô hình phản hồi, mô hình lan truyền tuyến tính và các phép tính trên đồ thị có trọng số.

## 9. Ứng dụng trong thuật toán lặp giải hệ tuyến tính

Một số phương pháp số giải hệ

\[
Mx=c
\]

bằng cách tạo dãy xấp xỉ \(x_0,x_1,\ldots\). Nhiều phương pháp có thể viết dưới dạng

\[
\boxed{x_{k+1}=Bx_k+d.}
\]

Ví dụ, các phương pháp Jacobi và Gauss–Seidel tạo ra một ma trận lặp \(B\) và vectơ \(d\) từ cách phân rã ma trận hệ số.

Nếu \(x^*\) là nghiệm cố định của phép lặp, sai số \(e_k=x_k-x^*\) thỏa mãn

\[
e_{k+1}=Be_k,\qquad e_k=B^ke_0.
\]

Do đó, điều kiện

\[
\boxed{\rho(B)<1}
\]

bảo đảm phương pháp hội tụ về nghiệm từ mọi giá trị khởi tạo.

Một điều kiện đủ dễ kiểm tra hơn là tìm được một chuẩn ma trận thỏa mãn

\[
\|B\|<1.
\]

Vì \(\rho(B)\le\|B\|\), điều kiện này kéo theo \(\rho(B)<1\). Tuy nhiên, đây chỉ là điều kiện đủ; có thể \(\|B\|\ge1\) trong một chuẩn cụ thể nhưng \(\rho(B)<1\), khi đó phương pháp vẫn hội tụ.

Vì thế, khi đánh giá một thuật toán lặp, bán kính phổ thường cho tiêu chuẩn chính xác hơn một kiểm tra chuẩn đơn lẻ.

## 10. Ứng dụng: phương pháp lũy thừa tìm trị riêng trội

**Phương pháp lũy thừa** (power iteration) dùng phép nhân ma trận lặp để ước lượng trị riêng có mô-đun lớn nhất và vectơ riêng tương ứng.

Bắt đầu từ một vectơ khác không \(x_0\), thực hiện:

\[
y_{k+1}=Ax_k,
\qquad
x_{k+1}=\frac{y_{k+1}}{\|y_{k+1}\|}.
\]

Việc chuẩn hóa tránh cho độ lớn của vectơ tăng hoặc giảm quá nhanh. Hướng của vectơ được giữ lại để theo dõi hướng riêng trội.

Giả sử \(A\) chéo hóa được, có một trị riêng trội thực \(\lambda_1\) thỏa mãn

\[
|\lambda_1|>|\lambda_2|\ge\cdots\ge|\lambda_n|,
\]

và vectơ ban đầu có thành phần khác 0 theo vectơ riêng \(v_1\). Khi đó, dưới các điều kiện thông thường, hướng của \(A^kx_0\) tiến tới hướng \(v_1\). Tốc độ hội tụ thường được chi phối bởi tỷ số

\[
\boxed{\left|\frac{\lambda_2}{\lambda_1}\right|^k.}
\]

Tỷ số càng nhỏ thì hướng trội thường được nhận ra càng nhanh. Nếu hai trị riêng lớn nhất có cùng mô-đun, hoặc thành phần ban đầu theo hướng trội bằng 0, phương pháp có thể không hội tụ đến một hướng riêng duy nhất.

Nếu \(\lambda_1<0\), vectơ chưa chuẩn hóa có thể đổi dấu qua các bước; hướng không định hướng vẫn tiến đến đường thẳng riêng. Với trị riêng trội phức, hướng thực có thể quay và phương pháp chuẩn hóa thông thường không nhất thiết hội tụ.

### 10.1. Ví dụ: tìm hướng riêng trội

Xét

\[
A=
\begin{bmatrix}
5&0\\
0&2
\end{bmatrix},
\qquad
x_0=
\begin{bmatrix}1\\1\end{bmatrix}.
\]

Ta có

\[
A^kx_0=
\begin{bmatrix}
5^k\\2^k
\end{bmatrix}
=5^k
\begin{bmatrix}
1\\(2/5)^k
\end{bmatrix}.
\]

Khi \(k\to\infty\), \((2/5)^k\to0\). Sau khi chuẩn hóa,

\[
x_k\longrightarrow
\begin{bmatrix}1\\0\end{bmatrix}.
\]

Vectơ \((1,0)^T\) là vectơ riêng ứng với trị riêng trội 5. Tỷ số giữa trị riêng còn lại và trị riêng trội là \(2/5\), nên sai lệch về hướng giảm theo cấp số nhân với tỷ lệ này trong ví dụ đơn giản.

### 10.2. Ước lượng trị riêng bằng thương Rayleigh

Với ma trận đối xứng thực và vectơ \(x\ne0\), **thương Rayleigh** là

\[
\boxed{
R_A(x)=\frac{x^TAx}{x^Tx}.
}
\]

Nếu \(x\) là vectơ riêng thì \(R_A(x)\) chính là trị riêng tương ứng. Khi phương pháp lũy thừa tạo ra một vectơ gần hướng riêng trội, thương Rayleigh của vectơ đó cho một ước lượng trị riêng trội.

Đối với ma trận đối xứng, các vectơ riêng có thể chọn trực chuẩn và trị riêng đều thực. Vì thế, phương pháp lũy thừa cùng thương Rayleigh là công cụ nền tảng trong các thuật toán phổ, bao gồm một số phương pháp tính thành phần chính trong phân tích dữ liệu.

## 11. Ứng dụng: chuỗi Markov và phân phối dừng

Một chuỗi Markov hữu hạn có thể được mô tả bằng ma trận chuyển trạng thái. Dùng quy ước ma trận chuyển hàng \(P\), mỗi phần tử

\[
P_{ij}=P(X_{k+1}=j\mid X_k=i)
\]

là xác suất chuyển từ trạng thái \(i\) sang trạng thái \(j\). Mỗi hàng của \(P\) có tổng bằng 1.

Nếu \(\pi_k\) là vectơ hàng biểu diễn phân phối trạng thái tại bước \(k\), ta có

\[
\boxed{\pi_{k+1}=\pi_kP,\qquad
\pi_k=\pi_0P^k.}
\]

Một phân phối \(\pi\) được gọi là **phân phối dừng** nếu

\[
\boxed{\pi P=\pi.}
\]

Vì vậy, phân phối dừng là vectơ riêng trái ứng với trị riêng 1. Tương đương, \(\pi^T\) là vectơ riêng của \(P^T\) ứng với trị riêng 1.

Với một chuỗi Markov hữu hạn, bất khả quy và không tuần hoàn, có một phân phối dừng duy nhất và phân phối từ mọi trạng thái ban đầu hội tụ về phân phối đó. Theo góc nhìn phổ, trị riêng 1 là trị riêng trội đơn, còn các trị riêng khác có mô-đun nhỏ hơn 1.

### 11.1. Ví dụ chuỗi Markov hai trạng thái

Xét ma trận chuyển trạng thái

\[
P=
\begin{bmatrix}
0{,}8&0{,}2\\
0{,}3&0{,}7
\end{bmatrix}.
\]

Mỗi hàng có tổng bằng 1. Gọi \(\pi=(a,1-a)\) là phân phối dừng. Điều kiện \(\pi P=\pi\) cho

\[
0{,}8a+0{,}3(1-a)=a.
\]

Giải ra \(a=0{,}6\), nên

\[
\boxed{\pi=(0{,}6,\ 0{,}4).}
\]

Các trị riêng của \(P\) là 1 và 0,5. Trị riêng 1 tương ứng với phân phối dừng; trị riêng 0,5 mô tả thành phần sai lệch khỏi phân phối dừng suy giảm qua các bước.

Vì mọi phần tử của \(P\) đều dương, chuỗi là bất khả quy và không tuần hoàn. Do đó, với mọi phân phối ban đầu \(\pi_0\),

\[
\pi_0P^k\longrightarrow(0{,}6,\ 0{,}4).
\]

### 11.2. Vì sao tính tuần hoàn có thể cản trở hội tụ?

Xét chuỗi Markov hai trạng thái luôn chuyển qua lại:

\[
P=
\begin{bmatrix}
0&1\\
1&0
\end{bmatrix}.
\]

Phân phối dừng là \((1/2,1/2)\), nhưng nếu bắt đầu ở trạng thái thứ nhất thì phân phối sẽ luân phiên giữa \((1,0)\) và \((0,1)\). Nó không hội tụ theo từng bước đến phân phối dừng.

Ma trận có các trị riêng \(1\) và \(-1\). Trị riêng \(-1\) có mô-đun 1 nên thành phần tương ứng không suy giảm; nó đổi dấu qua mỗi bước. Đây là ví dụ trực tiếp cho thấy sự hiện diện của trị riêng khác 1 nhưng có mô-đun 1 có thể gây dao động thay vì hội tụ.

## 12. Ứng dụng phổ của ma trận kề trong đồ thị

Với đồ thị hữu hạn, ma trận kề \(A\) mô tả các cạnh giữa các đỉnh. Phần tử \((A^k)_{ij}\) đếm số hành trình gồm đúng \(k\) cạnh từ đỉnh \(i\) đến đỉnh \(j\), trong đồ thị không trọng số khi mỗi cạnh được tính theo số lần xuất hiện.

Do đó,

\[
\mathbf 1^TA^k\mathbf 1
\]

đếm tổng số hành trình có độ dài \(k\) giữa mọi cặp đỉnh, với \(\mathbf 1\) là vectơ toàn 1 có kích thước phù hợp.

Các trị riêng của \(A\) cung cấp thông tin về tốc độ tăng của số hành trình khi \(k\) tăng. Đặc biệt, bán kính phổ thường xác định tốc độ tăng theo cấp số nhân ở bậc lớn, còn bội và cấu trúc phổ quyết định các hệ số và hiện tượng dao động.

Với đồ thị vô hướng, ma trận kề đối xứng nên có trị riêng thực và có cơ sở vectơ riêng trực chuẩn. Đặc trưng phổ được dùng để phân tích cấu trúc mạng, mức độ kết nối và các thuật toán trên đồ thị.

Nếu đồ thị có tính chu kỳ, có thể xuất hiện nhiều trị riêng có mô-đun bằng bán kính phổ. Khi đó số hành trình theo từng độ dài có thể dao động theo tính chẵn lẻ hoặc chu kỳ của đồ thị. Vì vậy, không nên chỉ nhìn trị riêng lớn nhất mà bỏ qua các trị riêng khác cùng mô-đun.

## 13. Chuẩn ma trận, tốc độ hội tụ và tăng trưởng tạm thời

Bán kính phổ mô tả hành vi dài hạn, nhưng không phải lúc nào cũng cho biết một bước lặp cụ thể có làm giảm độ lớn ngay hay không.

Nếu \(A\) chéo hóa được, \(A=PDP^{-1}\), ta có một chặn theo chuẩn tương thích:

\[
\|A^k\|
\le \|P\|\,\|P^{-1}\|\,\|D^k\|.
\]

Với chuẩn phổ của ma trận đường chéo,

\[
\|D^k\|_2=\rho(A)^k.
\]

Do đó,

\[
\|A^k\|_2
\le \kappa_2(P)\rho(A)^k,
\]

trong đó \(\kappa_2(P)=\|P\|_2\|P^{-1}\|_2\) là số điều kiện của ma trận vectơ riêng. Nếu \(P\) có số điều kiện lớn, chặn này có thể lỏng và quá trình có thể cần nhiều bước mới thể hiện tốc độ suy giảm tiệm cận.

### 13.1. Tăng trưởng tạm thời của ma trận không chuẩn tắc

Một ma trận có thể có mọi trị riêng nằm trong đường tròn đơn vị nhưng vẫn khuếch đại một số vectơ trong vài bước đầu. Ví dụ:

\[
A=
\begin{bmatrix}
0{,}9&10\\
0&0{,}8
\end{bmatrix}.
\]

Các trị riêng là 0,9 và 0,8, nên \(\rho(A)=0{,}9<1\) và \(A^k\to0\). Tuy nhiên,

\[
A
\begin{bmatrix}0\\1\end{bmatrix}
=
\begin{bmatrix}10\\0{,}8\end{bmatrix},
\]

có độ dài lớn hơn nhiều vectơ ban đầu. Quá trình có thể khuếch đại tạm thời trước khi cuối cùng suy giảm về 0.

Hiện tượng này thường xuất hiện ở ma trận **không chuẩn tắc** (non-normal), tức \(AA^T\ne A^TA\) trong trường hợp thực. Khi đánh giá thuật toán số hoặc hệ điều khiển, cần quan tâm cả tốc độ hội tụ dài hạn và mức khuếch đại sai số tạm thời.

## 14. Quy trình phân tích một quá trình lặp

Khi được giao phân tích \(x_{k+1}=Ax_k\) hoặc \(x_{k+1}=Ax_k+b\), có thể thực hiện theo trình tự:

1. Xác định ma trận lặp \(A\), trạng thái ban đầu \(x_0\) và đầu vào \(b\) nếu có.
2. Tìm các trị riêng và vectơ riêng, hoặc dùng phương pháp số phù hợp nếu ma trận lớn.
3. Tính bán kính phổ \(\rho(A)=\max_i|\lambda_i|\).
4. Nếu ma trận chéo hóa được, biểu diễn trạng thái ban đầu theo cơ sở vectơ riêng và viết \(A^k\).
5. Nếu không chéo hóa được, xét dạng Jordan hoặc dùng định lý về bán kính phổ.
6. Với lặp affine, giải phương trình điểm bất động \((I-A)x^*=b\) nếu \(I-A\) khả nghịch.
7. Phân tích sai lệch \(e_k=A^ke_0\) để kết luận hội tụ hoặc ổn định.
8. Nếu \(\rho(A)=1\), kiểm tra bội hình học và khối Jordan của các trị riêng trên đường tròn đơn vị.
9. Nếu cần đánh giá tốc độ thực tế, xem thêm chuẩn ma trận, số điều kiện của cơ sở riêng và khả năng tăng trưởng tạm thời.

Với phương pháp lặp số, nên phân biệt ba câu hỏi: quá trình có hội tụ không, hội tụ về điểm nào và tốc độ hội tụ là bao nhiêu. Bán kính phổ chủ yếu trả lời câu hỏi đầu; phân tích điểm bất động trả lời câu hỏi thứ hai; tỷ số trị riêng trội và chuẩn ma trận hỗ trợ câu hỏi thứ ba.

## 15. Những nhầm lẫn thường gặp

- **Cho rằng trị riêng lớn nhất theo giá trị đại số luôn chi phối:** tốc độ của lũy thừa phụ thuộc vào mô-đun \(|\lambda|\), không chỉ giá trị \(\lambda\).
- **Cho rằng \(\rho(A)<1\) yêu cầu ma trận phải chéo hóa được:** điều kiện bán kính phổ nhỏ hơn 1 vẫn bảo đảm \(A^k\to0\) với ma trận bất kỳ hữu hạn chiều.
- **Kết luận \(\rho(A)>1\) làm mọi trạng thái phân kỳ:** có thể tồn tại trạng thái ban đầu không có thành phần theo hướng bất ổn và vẫn hội tụ.
- **Bỏ qua trường hợp \(\rho(A)=1\):** cần xét trị riêng trên đường tròn đơn vị và cấu trúc Jordan.
- **Cho rằng chuẩn của ma trận luôn giảm nếu bán kính phổ nhỏ hơn 1:** ma trận không chuẩn tắc có thể gây khuếch đại tạm thời.
- **Nhầm vectơ riêng phải có trị riêng dương:** trị riêng có thể âm hoặc phức; dấu và pha ảnh hưởng đến hướng qua các bước.
- **Nhầm phân phối dừng với hội tụ của mọi chuỗi Markov:** tính bất khả quy và không tuần hoàn là các điều kiện quan trọng để bảo đảm hội tụ từ mọi trạng thái ban đầu.
- **Dùng phương pháp lũy thừa mà không xét thành phần ban đầu:** nếu vectơ ban đầu không có thành phần theo hướng riêng trội, thuật toán không thể phát hiện hướng đó từ phép lặp.

## 16. Bài tập tự kiểm tra

**Bài 1.** Nếu \(Av=\lambda v\), chứng minh \(A^kv=\lambda^kv\) với mọi số nguyên \(k\ge0\).

**Bài 2.** Một ma trận \(A\) có các trị riêng \(0{,}8\), \(-0{,}5\) và \(1{,}1\). Tính bán kính phổ và cho biết \(A^k\) có thể hội tụ về ma trận không không.

**Bài 3.** Cho \(A=PDP^{-1}\), với \(D=\operatorname{diag}(0{,}5,0{,}2)\). Viết \(A^k\) theo \(P,D\) và mô tả giới hạn khi \(k\to\infty\).

**Bài 4.** Xét quá trình \(x_{k+1}=Ax_k+b\). Chứng minh rằng nếu \(x^*\) là điểm bất động thì sai lệch \(e_k=x_k-x^*\) thỏa mãn \(e_k=A^ke_0\).

**Bài 5.** Một ma trận có trị riêng trội duy nhất \(\lambda_1=5\), trị riêng kế tiếp \(\lambda_2=2\), và vectơ ban đầu có thành phần khác 0 theo vectơ riêng trội. Tỷ lệ hội tụ về hướng riêng trội thường được chi phối bởi số nào?

**Bài 6.** Một chuỗi Markov có ma trận chuyển với các trị riêng 1 và \(-1\). Vì sao thành phần tương ứng với \(-1\) có thể làm phân phối không hội tụ theo từng bước?

**Bài 7.** Một ma trận không chuẩn tắc có bán kính phổ nhỏ hơn 1. Có thể kết luận chuẩn \(\|Ax\|\) nhỏ hơn \(\|x\|\) với mọi \(x\ne0\) ngay ở bước đầu không? Giải thích.

**Bài 8.** Phát biểu điều kiện phổ bảo đảm một phương pháp lặp tuyến tính \(x_{k+1}=Bx_k+d\) hội tụ về điểm bất động từ mọi trạng thái ban đầu.

**Đáp án kiểm tra:**

- Bài 1: Dùng quy nạp. Với \(k=0\), \(A^0v=v=\lambda^0v\). Nếu \(A^kv=\lambda^kv\), thì
  \[
  A^{k+1}v=A(A^kv)=A(\lambda^kv)=\lambda^kAv=\lambda^{k+1}v.
  \]

- Bài 2:
  \[
  \rho(A)=\max(0{,}8,0{,}5,1{,}1)=1{,}1.
  \]
  Vì bán kính phổ lớn hơn 1, \(A^k\) không hội tụ về ma trận không.

- Bài 3:
  \[
  A^k=PD^kP^{-1}
  =P
  \begin{bmatrix}
  0{,}5^k&0\\
  0&0{,}2^k
  \end{bmatrix}
  P^{-1}.
  \]
  Cả hai trị riêng có mô-đun nhỏ hơn 1 nên \(D^k\to0\), do đó \(A^k\to0\).

- Bài 4:
  \[
  e_{k+1}=x_{k+1}-x^*
  =Ax_k+b-(Ax^*+b)
  =A(x_k-x^*)=Ae_k.
  \]
  Lặp lại ta được \(e_k=A^ke_0\).

- Bài 5: Tỷ lệ \(|\lambda_2/\lambda_1|^k=(2/5)^k\).

- Bài 6: Vì \((-1)^k\) luân phiên giữa 1 và -1, thành phần theo hướng riêng đó đổi dấu qua từng bước mà không suy giảm. Phân phối có thể dao động giữa các trạng thái thay vì hội tụ.

- Bài 7: Không. Bán kính phổ nhỏ hơn 1 chỉ bảo đảm lũy thừa \(A^k\) tiến về 0 khi \(k\) tăng. Ma trận không chuẩn tắc có thể khuếch đại một số vectơ trong bước đầu hoặc một số bước đầu.

- Bài 8: Điều kiện là \(\rho(B)<1\). Khi đó \(B^k\to0\), sai lệch so với điểm bất động tiến về 0 với mọi trạng thái ban đầu.

Phổ của ma trận quyết định cách các thành phần trạng thái thay đổi qua những lần lặp. Lũy thừa ma trận biến mỗi hướng riêng thành một quá trình nhân theo \(\lambda^k\); bán kính phổ cho tiêu chuẩn hội tụ dài hạn, còn cấu trúc Jordan và tính không chuẩn tắc giải thích các trường hợp biên và tăng trưởng tạm thời. Những nguyên lý này là nền tảng để phân tích thuật toán số, hệ động lực, chuỗi Markov, phương pháp lũy thừa và các mô hình trên đồ thị.
