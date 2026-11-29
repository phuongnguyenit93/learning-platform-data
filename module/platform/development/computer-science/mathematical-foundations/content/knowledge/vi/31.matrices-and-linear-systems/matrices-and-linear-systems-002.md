# Cộng, nhân, chuyển vị và các quy tắc đại số

Các phép toán ma trận giúp mô tả nhiều phép tính tuyến tính bằng một biểu thức ngắn gọn. Cộng ma trận ghép những đóng góp tương ứng; nhân ma trận kết hợp các phép biến đổi hoặc tổng hợp nhiều tích có trọng số; chuyển vị đổi vai trò của hàng và cột.

Ma trận không tuân theo mọi thói quen tính toán với số thực. Đặc biệt, thứ tự nhân thường ảnh hưởng kết quả, và nhiều biểu thức chỉ có nghĩa khi kích thước phù hợp. Bài học xây dựng các phép toán từ phần tử, giải thích ý nghĩa và chứng minh những quy tắc cần dùng khi lập luận hoặc cài đặt thuật toán.

## 1. Kích thước và ký hiệu là điểm xuất phát

Một ma trận thực \(A\) có \(m\) hàng và \(n\) cột được viết:

\[
A=(a_{ij})\in\mathbb R^{m\times n}.
\]

Chỉ số thứ nhất chỉ hàng, chỉ số thứ hai chỉ cột. Ví dụ:

\[
A=\begin{pmatrix}
1&2&-1\\
0&3&4
\end{pmatrix}
\in\mathbb R^{2\times3}.
\]

Ta có \(a_{12}=2\), \(a_{23}=4\). Một ma trận \(2\times3\) khác kiểu kích thước với ma trận \(3\times2\), dù đều chứa sáu phần tử.

Hai ma trận bằng nhau khi có cùng kích thước và mọi phần tử tương ứng bằng nhau. Muốn chứng minh hai biểu thức ma trận bằng nhau, có thể chứng minh chúng có cùng kích thước rồi so sánh phần tử ở vị trí \((i,j)\) bất kỳ.

Bài này xét các số hàng và số cột dương, và phép tính trên số thực. Khi cài đặt bằng mảng, còn cần phân biệt số hàng thực tế với độ dài từng hàng và bảo đảm dữ liệu có dạng hình chữ nhật.

## 2. Cộng, trừ và nhân với một số

Với \(A,B\in\mathbb R^{m\times n}\), phép cộng được định nghĩa theo từng phần tử:

\[
(A+B)_{ij}=a_{ij}+b_{ij}.
\]

Ví dụ:

\[
\begin{pmatrix}1&2\\3&4\end{pmatrix}
+
\begin{pmatrix}5&6\\7&8\end{pmatrix}
=
\begin{pmatrix}6&8\\10&12\end{pmatrix}.
\]

Với vô hướng \(\alpha\in\mathbb R\):

\[
(\alpha A)_{ij}=\alpha a_{ij}.
\]

Ma trận đối là \(-A=(-1)A\), và:

\[
A-B=A+(-B).
\]

Ma trận không \(0_{m\times n}\) có mọi phần tử bằng 0. Nó có vai trò phần tử trung hòa của phép cộng trong đúng kích thước đó:

\[
A+0_{m\times n}=A.
\]

Phép cộng thông thường yêu cầu cùng số hàng và cùng số cột. Việc một thư viện tự mở rộng một vectơ hay ma trận có kích thước 1 theo quy tắc broadcasting là một quy ước của thư viện, cần được nêu riêng; đó không phải định nghĩa phép cộng hai ma trận bất kỳ ở đây.

## 3. Các quy tắc của phép cộng và nhân vô hướng

Với các ma trận cùng kích thước và \(\alpha,\beta\in\mathbb R\):

\[
\begin{aligned}
A+B&=B+A,\\
(A+B)+C&=A+(B+C),\\
A+0&=A,\\
A+(-A)&=0,\\
\alpha(A+B)&=\alpha A+\alpha B,\\
(\alpha+\beta)A&=\alpha A+\beta A,\\
\alpha(\beta A)&=(\alpha\beta)A,\\
1A&=A.
\end{aligned}
\]

Mỗi đẳng thức theo sau từ đẳng thức tương ứng của số thực tại từng vị trí. Chẳng hạn:

\[
[\alpha(A+B)]_{ij}
=\alpha(a_{ij}+b_{ij})
=\alpha a_{ij}+\alpha b_{ij}
=[\alpha A+\alpha B]_{ij}.
\]

Vì vậy tập \(\mathbb R^{m\times n}\) tạo thành một không gian vectơ với phép cộng và nhân vô hướng này. Tính chất đó không đòi hỏi \(m=n\); ma trận chữ nhật cũng có cấu trúc tuyến tính.

Phép trừ không giao hoán nói chung: \(A-B=-(B-A)\), nhưng hai vế \(A-B\) và \(B-A\) thường khác nhau.

## 4. Điều kiện và định nghĩa phép nhân ma trận

Nếu:

\[
A\in\mathbb R^{m\times n},\qquad
B\in\mathbb R^{n\times p},
\]

thì tích \(AB\) được định nghĩa và có kích thước \(m\times p\). Hai kích thước ở giữa phải bằng nhau:

\[
(m\times\boxed n)(\boxed n\times p)
\longrightarrow m\times p.
\]

Phần tử của tích là:

\[
\boxed{(AB)_{ij}=\sum_{k=1}^{n}a_{ik}b_{kj}.}
\]

Ta lấy hàng \(i\) của \(A\), cột \(j\) của \(B\), nhân các cặp tương ứng rồi cộng lại. Chỉ số \(k\) chạy qua chiều chung.

Điều kiện kích thước có ba vai trò: xác định phép toán có hợp lệ không, xác định số hạng trong tổng, và xác định hình dạng của kết quả. Nó nên được kiểm tra trước khi thay số.

Tích \(AB\) tồn tại không đảm bảo tích \(BA\) tồn tại. Ví dụ ma trận \(2\times3\) nhân với ma trận \(3\times4\) tạo ma trận \(2\times4\); tích ngược lại không hợp lệ vì \(4\ne2\).

## 5. Tính một tích chữ nhật đầy đủ

Xét:

\[
A=\begin{pmatrix}
1&2&-1\\
0&3&4
\end{pmatrix},
\qquad
B=\begin{pmatrix}
2&1\\
1&2\\
-1&2
\end{pmatrix}.
\]

Kích thước là \((2\times3)(3\times2)\), nên kết quả có hai hàng và hai cột.

Tính từng phần tử:

\[
\begin{aligned}
(AB)_{11}&=1\cdot2+2\cdot1+(-1)(-1)=5,\\
(AB)_{12}&=1\cdot1+2\cdot2+(-1)\cdot2=3,\\
(AB)_{21}&=0\cdot2+3\cdot1+4(-1)=-1,\\
(AB)_{22}&=0\cdot1+3\cdot2+4\cdot2=14.
\end{aligned}
\]

Do đó:

\[
AB=\begin{pmatrix}5&3\\-1&14\end{pmatrix}.
\]

Mỗi phần tử đã sử dụng ba tích vì chiều chung bằng 3. Hai dấu âm trong tích \((-1)(-1)\) cho đóng góp dương; các lỗi dấu tại bước này có thể làm sai cả kết quả dù kích thước vẫn đúng.

Tích ngược \(BA\) ở ví dụ này cũng tồn tại, nhưng có kích thước \(3\times3\). Chỉ xét kích thước đã đủ thấy không thể đồng nhất nó với \(AB\).

## 6. Nhìn phép nhân theo các cột và hàng

Nếu \(B\) có các cột \(b_1,\ldots,b_p\), thì:

\[
AB=\begin{pmatrix}|&&|\\Ab_1&\cdots&Ab_p\\|&&|\end{pmatrix}.
\]

Nhân \(A\) với một vectơ cột \(x\in\mathbb R^n\) chính là lấy tổ hợp tuyến tính của các cột của \(A\):

\[
Ax=x_1A_{\cdot1}+\cdots+x_nA_{\cdot n}.
\]

Vì vậy mỗi cột của \(AB\) là một tổ hợp tuyến tính của các cột \(A\), với các hệ số lấy từ một cột của \(B\).

Cũng có thể nhìn theo hàng: hàng thứ \(i\) của \(AB\) là tổ hợp tuyến tính của các hàng của \(B\), với các hệ số là \(a_{i1},\ldots,a_{in}\).

Hai cách nhìn giúp giải thích cấu trúc của tích thay vì chỉ nhớ quy tắc hàng nhân cột. Chúng cũng dẫn đến các cách tổ chức thuật toán khác nhau: xử lý theo từng cột, từng hàng hoặc từng khối.

## 7. Nhân ma trận biểu diễn hợp thành phép biến đổi

Một ma trận \(A\in\mathbb R^{m\times n}\) định nghĩa ánh xạ tuyến tính:

\[
T_A:\mathbb R^n\to\mathbb R^m,
\qquad T_A(x)=Ax.
\]

Tính tuyến tính nghĩa là:

\[
A(\alpha x+\beta y)=\alpha Ax+\beta Ay.
\]

Nếu \(B\in\mathbb R^{n\times p}\), thì \(B\) nhận đầu vào trong \(\mathbb R^p\), trả đầu ra trong \(\mathbb R^n\), vừa đúng kiểu đầu vào của \(A\). Hợp thành hai bước cho:

\[
T_A(T_B(x))=A(Bx)=(AB)x.
\]

Thứ tự tác động là từ phải sang trái: trong \(ABx\), \(B\) tác động lên \(x\) trước, rồi \(A\) tác động lên kết quả.

```text
x trong R^p  --B-->  Bx trong R^n  --A-->  A(Bx) trong R^m

Ma trận của cả quá trình là AB.
```

Nhìn như một chuỗi hàm giúp nhớ điều kiện kích thước và giải thích vì sao đổi thứ tự ma trận thường đổi kết quả: thực hiện hai phép biến đổi theo thứ tự khác nhau có thể tạo một quá trình khác.

## 8. Phép nhân không giao hoán nói chung

Ngay khi cả hai tích có cùng kích thước, thường vẫn có:

\[
AB\ne BA.
\]

Ví dụ:

\[
U=\begin{pmatrix}1&2\\3&4\end{pmatrix},
\qquad
V=\begin{pmatrix}5&6\\7&8\end{pmatrix}.
\]

Ta có:

\[
UV=\begin{pmatrix}19&22\\43&50\end{pmatrix},
\qquad
VU=\begin{pmatrix}23&34\\31&46\end{pmatrix}.
\]

Chúng không bằng nhau. Một phản ví dụ là đủ bác bỏ mệnh đề “mọi ma trận vuông đều nhân giao hoán”.

Có những cặp đặc biệt giao hoán, chẳng hạn một ma trận với ma trận đơn vị cùng cỡ, hoặc hai ma trận đường chéo cùng cỡ. Nhưng cần có giả thiết cụ thể; không được tự đổi thứ tự các thừa số như khi nhân số thực.

Phép nhân với vô hướng thực lại có thể di chuyển qua tích:

\[
\alpha(AB)=(\alpha A)B=A(\alpha B).
\]

Điều này không phải giấy phép đổi chỗ hai ma trận tổng quát; vô hướng và ma trận giữ vai trò khác nhau.

## 9. Tính kết hợp và tính phân phối

Với kích thước tương thích:

\[
(AB)C=A(BC).
\]

Ta có thể đổi cách đặt ngoặc mà không đổi thứ tự thừa số. Nếu \(A\) là \(m\times n\), \(B\) là \(n\times p\), \(C\) là \(p\times q\), phần tử \((i,j)\) của vế trái là:

\[
\sum_{\ell=1}^{p}\left(\sum_{k=1}^{n}a_{ik}b_{k\ell}\right)c_{\ell j}
=\sum_{k=1}^{n}a_{ik}\left(\sum_{\ell=1}^{p}b_{k\ell}c_{\ell j}\right),
\]

bằng phần tử của vế phải. Phép đổi thứ tự tổng hợp lệ vì các tổng đều hữu hạn và số thực có các quy tắc phân phối, kết hợp.

Phép nhân cũng phân phối theo phép cộng ở cả hai phía:

\[
A(B+C)=AB+AC,
\]

\[
(A+B)C=AC+BC.
\]

Chẳng hạn:

\[
[A(B+C)]_{ij}
=\sum_k a_{ik}(b_{kj}+c_{kj})
=(AB)_{ij}+(AC)_{ij}.
\]

Các ma trận trong mỗi tổng phải cùng kích thước; các tích xuất hiện phải hợp lệ. Các quy tắc không có nghĩa một biểu thức thiếu điều kiện kích thước sẽ tự trở nên hợp lệ sau khi khai triển.

## 10. Ma trận đơn vị và ma trận không trong phép nhân

Ma trận đơn vị \(I_n\) là ma trận vuông có phần tử đường chéo bằng 1, các phần tử khác bằng 0:

\[
I_3=\begin{pmatrix}1&0&0\\0&1&0\\0&0&1\end{pmatrix}.
\]

Với \(A\in\mathbb R^{m\times n}\):

\[
I_mA=A,\qquad AI_n=A.
\]

Hai ma trận đơn vị có thể khác cỡ. Một ma trận chữ nhật không có “đường chéo 1” nào tự động giữ vai trò đơn vị ở cả hai phía cho mọi phép nhân.

Với những ma trận không có kích thước phù hợp:

\[
A0_{n\times p}=0_{m\times p},
\qquad
0_{r\times m}A=0_{r\times n}.
\]

Từ \(AB=0\), không thể suy ra \(A=0\) hoặc \(B=0\). Lấy:

\[
N=\begin{pmatrix}0&1\\0&0\end{pmatrix}\ne0.
\]

Ta vẫn có \(N^2=0\). Đây cũng là phản ví dụ cho việc rút gọn thừa số khác không: \(NN=N0\), nhưng \(N\ne0\).

Muốn suy ra \(B=C\) từ \(AB=AC\), một điều kiện đủ là \(A\) vuông và khả nghịch. Khi đó nhân bên trái với \(A^{-1}\) cho \(B=C\). Chỉ giả sử \(A\ne0\) là chưa đủ.

## 11. Không nhầm nhân ma trận với nhân từng phần tử

Nếu hai ma trận cùng kích thước, có thể định nghĩa tích từng phần tử, hay tích Hadamard:

\[
(A\odot B)_{ij}=a_{ij}b_{ij}.
\]

Nó khác phép nhân ma trận. Với \(U,V\) ở phần trước:

\[
U\odot V=\begin{pmatrix}5&12\\21&32\end{pmatrix},
\]

trong khi:

\[
UV=\begin{pmatrix}19&22\\43&50\end{pmatrix}.
\]

Tích Hadamard yêu cầu cùng kích thước và giữ kích thước đó. Tích ma trận yêu cầu số cột bên trái bằng số hàng bên phải và cộng theo chiều chung.

Trong mã nguồn, một toán tử có thể mang ý nghĩa khác tùy kiểu dữ liệu hoặc thư viện. Cần xác định rõ phép toán được gọi, đặc biệt khi chuyển một công thức toán học thành phép tính trên mảng nhiều chiều.

## 12. Định nghĩa phép chuyển vị

Chuyển vị của \(A\in\mathbb R^{m\times n}\), ký hiệu \(A^{\mathsf T}\), là ma trận \(n\times m\) được xác định bởi:

\[
(A^{\mathsf T})_{ij}=a_{ji}.
\]

Hàng trở thành cột và cột trở thành hàng. Ví dụ:

\[
A=\begin{pmatrix}1&2&-1\\0&3&4\end{pmatrix}
\quad\Rightarrow\quad
A^{\mathsf T}=\begin{pmatrix}1&0\\2&3\\-1&4\end{pmatrix}.
\]

Các giá trị không bị đổi dấu hay sắp theo độ lớn. Chỉ vị trí thay đổi theo quy tắc hoán đổi chỉ số.

Một vectơ cột \(x\in\mathbb R^{n\times1}\) trở thành vectơ hàng \(x^{\mathsf T}\in\mathbb R^{1\times n}\). Do đó:

\[
x^{\mathsf T}y=\sum_{i=1}^n x_i y_i
\]

là một ma trận \(1\times1\), thường được đồng nhất với số thực là tích vô hướng. Ngược lại:

\[
xy^{\mathsf T}\in\mathbb R^{n\times n}
\]

là một ma trận, với phần tử \(x_i y_j\). Đây là tích ngoài; hai biểu thức không cùng kiểu kết quả.

## 13. Các quy tắc chuyển vị

Với kích thước thích hợp:

\[
\begin{aligned}
(A^{\mathsf T})^{\mathsf T}&=A,\\
(A+B)^{\mathsf T}&=A^{\mathsf T}+B^{\mathsf T},\\
(\alpha A)^{\mathsf T}&=\alpha A^{\mathsf T},\\
(AB)^{\mathsf T}&=B^{\mathsf T}A^{\mathsf T}.
\end{aligned}
\]

Quy tắc cuối đảo thứ tự các thừa số. Có thể thấy ngay bằng kích thước: nếu \(A\) là \(m\times n\), \(B\) là \(n\times p\), thì \((AB)^{\mathsf T}\) là \(p\times m\). Tích \(B^{\mathsf T}A^{\mathsf T}\) có kích thước \((p\times n)(n\times m)\), hoàn toàn phù hợp.

Chứng minh bằng phần tử:

\[
\begin{aligned}
[(AB)^{\mathsf T}]_{ij}
&=(AB)_{ji}\\
&=\sum_k a_{jk}b_{ki}\\
&=\sum_k (B^{\mathsf T})_{ik}(A^{\mathsf T})_{kj}\\
&=[B^{\mathsf T}A^{\mathsf T}]_{ij}.
\end{aligned}
\]

Trong bước đổi vị trí hai số \(a_{jk},b_{ki}\), ta dùng phép nhân giao hoán của số thực, không dùng một giả thiết sai rằng hai ma trận giao hoán.

Với nhiều thừa số:

\[
(ABC)^{\mathsf T}
=C^{\mathsf T}B^{\mathsf T}A^{\mathsf T}.
\]

Chuyển vị một biểu thức chứa tổng và tích cần xử lý từng phép toán: giữ thứ tự các hạng của tổng nếu muốn, nhưng đảo thứ tự thừa số trong từng tích.

## 14. Khai triển biểu thức mà không đổi thứ tự

Với hai ma trận vuông cùng cỡ:

\[
(A+B)^2=(A+B)(A+B)
=A^2+AB+BA+B^2.
\]

Không được gộp \(AB+BA\) thành \(2AB\) nếu chưa biết \(AB=BA\). Công thức bình phương tổng quen thuộc của số thực chỉ giữ nguyên dạng \(A^2+2AB+B^2\) trong trường hợp hai ma trận giao hoán.

Tương tự:

\[
(A-B)(A+B)=A^2+AB-BA-B^2,
\]

không luôn bằng \(A^2-B^2\).

Một ví dụ kết hợp với chuyển vị:

\[
[(A+B)C]^{\mathsf T}
=C^{\mathsf T}(A+B)^{\mathsf T}
=C^{\mathsf T}A^{\mathsf T}+C^{\mathsf T}B^{\mathsf T}.
\]

Nếu gom nhân tử chung, phải giữ đúng phía:

\[
AB+AC=A(B+C),
\]

\[
BA+CA=(B+C)A.
\]

Biểu thức \(AB+CA\) không tự có nhân tử chung cùng phía. Việc cả hai hạng đều chứa ký hiệu \(A\) chưa đủ để kéo nó ra tùy ý.

## 15. Chuyển vị, đối xứng và nghịch đảo

Một ma trận đối xứng là ma trận vuông thỏa:

\[
A^{\mathsf T}=A.
\]

Điều kiện vuông là cần thiết để hai vế có cùng kích thước. Một ma trận phản đối xứng thỏa \(A^{\mathsf T}=-A\); trên số thực, các phần tử đường chéo của nó bằng 0.

Mọi ma trận thực vuông có phân tích:

\[
A=\frac{A+A^{\mathsf T}}2+\frac{A-A^{\mathsf T}}2,
\]

trong đó phần thứ nhất đối xứng, phần thứ hai phản đối xứng. Có thể kiểm tra mỗi tính chất bằng các quy tắc chuyển vị.

Chuyển vị không phải nghịch đảo. Ví dụ:

\[
D=\begin{pmatrix}2&0\\0&3\end{pmatrix}
\]

có \(D^{\mathsf T}=D\), nhưng:

\[
D^{-1}=\begin{pmatrix}1/2&0\\0&1/3\end{pmatrix}.
\]

Với một số ma trận đặc biệt, chẳng hạn ma trận trực giao, chuyển vị bằng nghịch đảo. Đó là một tính chất bổ sung, không phải định nghĩa chung của chuyển vị.

Nếu \(A,B\) vuông cùng cỡ và đều khả nghịch, thì:

\[
(AB)^{-1}=B^{-1}A^{-1}.
\]

Thứ tự cũng bị đảo vì:

\[
(AB)(B^{-1}A^{-1})=A(BB^{-1})A^{-1}=I.
\]

Công thức này chỉ được dùng sau khi các điều kiện về kích thước và tính khả nghịch đã được bảo đảm.

## 16. Hai tích quan trọng: \(A^{\mathsf T}A\) và \(AA^{\mathsf T}\)

Với \(A\in\mathbb R^{m\times n}\):

\[
A^{\mathsf T}A\in\mathbb R^{n\times n},
\qquad
AA^{\mathsf T}\in\mathbb R^{m\times m}.
\]

Cả hai đều đối xứng:

\[
(A^{\mathsf T}A)^{\mathsf T}
=A^{\mathsf T}(A^{\mathsf T})^{\mathsf T}
=A^{\mathsf T}A.
\]

Phần tử \((i,j)\) của \(A^{\mathsf T}A\) là tích vô hướng giữa cột \(i\) và cột \(j\) của \(A\). Vì vậy ma trận này tổng hợp các quan hệ tích vô hướng giữa các cột và được gọi là một ma trận Gram.

Với mọi \(x\in\mathbb R^n\):

\[
x^{\mathsf T}A^{\mathsf T}Ax
=(Ax)^{\mathsf T}(Ax)
=\sum_i(Ax)_i^2\ge0.
\]

Tính chất này gọi là nửa xác định dương. Nó không có nghĩa \(A^{\mathsf T}A\) luôn khả nghịch. Nếu tồn tại \(x\ne0\) với \(Ax=0\), cùng vectơ đó cũng thỏa \(A^{\mathsf T}Ax=0\), nên ma trận Gram không thể khả nghịch.

Ví dụ một ma trận có hai cột bằng nhau sẽ làm hai cột phụ thuộc tuyến tính; lập tích với chuyển vị không tự khắc phục sự phụ thuộc đó.

## 17. Một ví dụ mô hình hóa theo kích thước

Giả sử có \(s\) đối tượng, mỗi đối tượng có \(f\) đặc trưng. Lưu dữ liệu trong:

\[
X\in\mathbb R^{s\times f},
\]

mỗi hàng là một đối tượng. Có \(r\) đầu ra tuyến tính, với trọng số:

\[
W\in\mathbb R^{f\times r}.
\]

Khi đó:

\[
Y=XW\in\mathbb R^{s\times r}.
\]

Phần tử \(y_{ij}=\sum_k x_{ik}w_{kj}\) là đầu ra thứ \(j\) cho đối tượng thứ \(i\). Chiều chung \(f\) là số đặc trưng được tổng hợp.

Nếu hai mô hình có cùng cấu trúc cho ra \(Y_1,Y_2\), có thể cộng hoặc lấy trung bình các đầu ra theo từng phần tử. Nếu muốn cộng một vectơ độ lệch vào mọi hàng, phải nêu phép mở rộng vectơ đó thành một ma trận cùng kích thước hoặc dùng quy ước broadcasting rõ ràng.

Chuyển vị \(X^{\mathsf T}\) đổi vai trò chỉ số đối tượng và đặc trưng trong biểu diễn. Nó không tự thay đổi giá trị đo hay biến một mô hình đang dùng \(XW\) thành một công thức tùy ý với thứ tự ma trận khác.

Ví dụ cho thấy kiểm tra kích thước cũng là kiểm tra ý nghĩa: số cột của dữ liệu phải tương ứng đúng số trọng số đầu vào, không chỉ tình cờ bằng nhau về số lượng.

## 18. Ví dụ Java cho ba phép toán

Mã sau dùng mảng hai chiều, yêu cầu các ma trận không rỗng và có dạng hình chữ nhật. Mỗi phép toán tạo một ma trận kết quả mới:

```java
import java.util.Arrays;

public class MatrixOperations {
    static int columns(double[][] matrix) {
        if (matrix == null || matrix.length == 0
                || matrix[0] == null || matrix[0].length == 0) {
            throw new IllegalArgumentException(
                "Matrix must be nonempty"
            );
        }
        int columns = matrix[0].length;
        for (double[] row : matrix) {
            if (row == null || row.length != columns) {
                throw new IllegalArgumentException(
                    "Matrix must be rectangular"
                );
            }
        }
        return columns;
    }

    static double[][] add(double[][] left, double[][] right) {
        int n = columns(left);
        int rightColumns = columns(right);
        if (left.length != right.length || n != rightColumns) {
            throw new IllegalArgumentException(
                "Addition requires equal shapes"
            );
        }
        double[][] result = new double[left.length][n];
        for (int i = 0; i < left.length; i++) {
            for (int j = 0; j < n; j++) {
                result[i][j] = left[i][j] + right[i][j];
            }
        }
        return result;
    }

    static double[][] transpose(double[][] matrix) {
        int n = columns(matrix);
        int m = matrix.length;
        double[][] result = new double[n][m];
        for (int i = 0; i < m; i++) {
            for (int j = 0; j < n; j++) {
                result[j][i] = matrix[i][j];
            }
        }
        return result;
    }

    static double[][] multiply(double[][] left, double[][] right) {
        int n = columns(left);
        int p = columns(right);
        int m = left.length;
        if (n != right.length) {
            throw new IllegalArgumentException(
                "Inner dimensions must match"
            );
        }
        double[][] result = new double[m][p];
        for (int i = 0; i < m; i++) {
            for (int k = 0; k < n; k++) {
                double value = left[i][k];
                for (int j = 0; j < p; j++) {
                    result[i][j] += value * right[k][j];
                }
            }
        }
        return result;
    }

    public static void main(String[] args) {
        double[][] a = {
            {1.0, 2.0, -1.0},
            {0.0, 3.0, 4.0}
        };
        double[][] b = {
            {2.0, 1.0},
            {1.0, 2.0},
            {-1.0, 2.0}
        };

        System.out.println(Arrays.deepToString(multiply(a, b)));
        // [[5.0, 3.0], [-1.0, 14.0]]

        System.out.println(Arrays.deepToString(transpose(a)));
        // [[1.0, 0.0], [2.0, 3.0], [-1.0, 4.0]]

        System.out.println(Arrays.deepToString(add(a, a)));
        // [[2.0, 4.0, -2.0], [0.0, 6.0, 8.0]]
    }
}
```

Thứ tự vòng lặp trong phép nhân là \(i,k,j\), khác thứ tự trình bày công thức \(i,j,k\), nhưng vẫn cộng đúng các hạng vào mỗi phần tử kết quả. Mảng kết quả ban đầu có các giá trị 0, phù hợp với phép tích lũy tổng.

Java cho phép mảng hai chiều có các hàng dài khác nhau, nên bước kiểm tra hình chữ nhật là cần thiết để kiểu dữ liệu thực sự biểu diễn một ma trận theo mô hình. Ví dụ tập trung vào cấu trúc phép toán; nó không kiểm tra từng giá trị `NaN`, vô cực hay tràn số trong quá trình tính.

## 19. Chi phí thuật toán và cách đặt ngoặc

Với biểu diễn đặc và chi phí mỗi phép toán số là hằng số:

| Phép toán | Thời gian thông thường | Kích thước kết quả |
|---|---:|---:|
| Cộng hai ma trận \(m\times n\) | \(\Theta(mn)\) | \(m\times n\) |
| Nhân vô hướng với ma trận \(m\times n\) | \(\Theta(mn)\) | \(m\times n\) |
| Tạo chuyển vị của ma trận \(m\times n\) | \(\Theta(mn)\) | \(n\times m\) |
| Nhân \(m\times n\) với \(n\times p\) bằng ba vòng lặp | \(\Theta(mnp)\) | \(m\times p\) |

Nếu tạo kết quả mới, cần vùng lưu theo số phần tử kết quả. Một thư viện có thể biểu diễn chuyển vị bằng một khung nhìn và trì hoãn sao chép; khi đó chi phí tạo khung nhìn và chi phí truy cập về sau là các vấn đề khác nhau.

Tính kết hợp cho phép chọn cách đặt ngoặc tiết kiệm mà vẫn giữ nguyên thứ tự. Xét:

\[
A:10\times100,\quad B:100\times5,\quad C:5\times50.
\]

Với thuật toán nhân thông thường, đếm các phép nhân vô hướng:

- \((AB)C\): \(10\cdot100\cdot5+10\cdot5\cdot50=7\,500\).
- \(A(BC)\): \(100\cdot5\cdot50+10\cdot100\cdot50=75\,000\).

Cùng một tích có thể chênh lệch mười lần số phép nhân chỉ vì cách đặt ngoặc. Kích thước trung gian cũng khác: \(AB\) là \(10\times5\), còn \(BC\) là \(100\times50\).

Bài toán chọn cách đặt ngoặc tốt cho một chuỗi ma trận là một ví dụ của quy hoạch động. Tính kết hợp cung cấp quyền thay đổi cấu trúc tính; mô hình chi phí quyết định lựa chọn nào có lợi.

## 20. Quy tắc chính xác và số học dấu phẩy động

Các chứng minh đại số trên dùng số thực chính xác. Với `double`, phép cộng và nhân có làm tròn, có giới hạn độ lớn và có thể bị hụt số. Vì vậy hai cách đặt ngoặc có thể cho kết quả máy khác nhau.

Ngay với các ma trận \(1\times1\), lấy các giá trị gần:

\[
A=(10^{308}),\quad B=(10^{-308}),\quad C=(10^{-308}).
\]

Tính \((AB)C\) có thể giữ được một giá trị gần \(10^{-308}\), trong khi tính \(A(BC)\) có thể làm \(BC\) hụt về 0 trước khi nhân với \(A\). Đây là giới hạn của biểu diễn số, không phải phản ví dụ đối với tính kết hợp trong số thực.

Với ma trận lớn, mỗi phần tử của tích là một tổng nhiều hạng. Các hạng có độ lớn rất khác nhau hoặc có sự triệt tiêu có thể làm sai số đáng kể. Thứ tự cộng, chia khối và chạy song song có thể thay đổi đôi chút kết quả.

Khi kiểm tra kết quả số gần đúng, cần một tiêu chí sai số có ý nghĩa thay vì luôn đòi bằng nhau từng bit. Với yêu cầu chính xác trên số nguyên hoặc hữu tỉ, có thể cần kiểu số và thuật toán khác, đồng thời tính lại chi phí của phép toán số.

## 21. Quy trình biến đổi một biểu thức ma trận

Có thể dùng trình tự sau để tránh nhiều lỗi:

1. Ghi kích thước của mọi ma trận và vectơ.
2. Kiểm tra từng tổng và tích có được định nghĩa không.
3. Xác định kích thước kết quả của mỗi biểu thức trung gian.
4. Dùng tính kết hợp để đổi ngoặc, giữ nguyên thứ tự thừa số.
5. Dùng tính phân phối và gom nhân tử ở đúng phía.
6. Khi chuyển vị tích, đảo thứ tự và chuyển vị từng thừa số.
7. Trước khi rút gọn hoặc dùng nghịch đảo, kiểm tra giả thiết bảo đảm.
8. Khi cài đặt, xét thêm cách lưu dữ liệu, chi phí trung gian và sai số số học.

Một phép biến đổi đúng kích thước chưa chắc đúng giá trị; hai ma trận vuông cùng cỡ vẫn có thể không giao hoán. Ngược lại, một biểu thức sai kích thước đã không hợp lệ ngay từ trước khi xét giá trị phần tử.

## 22. Bài tập tự kiểm tra

### Bài 1: kiểm tra kích thước

Cho \(A\) là \(2\times3\), \(B\) là \(3\times4\), \(C\) là \(2\times4\). Trong các biểu thức \(AB\), \(BA\), \(AB+C\), \(A+C\), biểu thức nào hợp lệ?

**Gợi ý lời giải:** \(AB\) hợp lệ, kích thước \(2\times4\); \(AB+C\) cũng hợp lệ. \(BA\) không hợp lệ vì \(4\ne2\); \(A+C\) không hợp lệ vì khác số cột.

### Bài 2: tính một phần tử

Với \(A,B\) trong ví dụ tích chữ nhật, tính phần tử hàng 2 cột 2 của \(AB\).

**Gợi ý lời giải:** Lấy hàng \((0,3,4)\) và cột \((1,2,2)^{\mathsf T}\): \(0\cdot1+3\cdot2+4\cdot2=14\).

### Bài 3: chuyển vị một biểu thức

Rút gọn \([(A+B)C]^{\mathsf T}\) bằng các phép chuyển vị riêng lẻ.

**Gợi ý lời giải:** \(C^{\mathsf T}A^{\mathsf T}+C^{\mathsf T}B^{\mathsf T}\). Cần đảo thứ tự trong tích trước khi phân phối.

### Bài 4: bình phương tổng

Vì sao \((A+B)^2=A^2+2AB+B^2\) không đúng cho mọi ma trận vuông cùng cỡ?

**Gợi ý lời giải:** Khai triển đúng là \(A^2+AB+BA+B^2\). Chỉ gộp thành \(2AB\) khi biết \(AB=BA\).

### Bài 5: tích bằng không

Cho \(N=\begin{pmatrix}0&1\\0&0\end{pmatrix}\). Tính \(N^2\) và giải thích điều nó cho thấy về quy tắc rút gọn.

**Gợi ý lời giải:** \(N^2=0\) dù \(N\ne0\). Từ \(NN=N0\), không thể hủy thừa số \(N\) chỉ vì nó khác ma trận không.

### Bài 6: ma trận Gram

Với \(A\in\mathbb R^{4\times2}\), các ma trận \(A^{\mathsf T}A\), \(AA^{\mathsf T}\) có kích thước nào? Chúng có đối xứng không?

**Gợi ý lời giải:** Kích thước lần lượt là \(2\times2\) và \(4\times4\); cả hai đối xứng. Không được tự suy ra cả hai khả nghịch.

### Bài 7: thứ tự tác động

Nếu \(B\) biến đổi đầu vào trước, rồi \(A\) biến đổi kết quả, ma trận của toàn bộ quá trình là \(AB\) hay \(BA\)?

**Gợi ý lời giải:** Là \(AB\), vì đầu ra là \(A(Bx)=(AB)x\), với các kích thước tương thích.

### Bài 8: chọn cách đặt ngoặc

Với các kích thước \(10\times100\), \(100\times5\), \(5\times50\), cách đặt ngoặc nào dùng ít phép nhân vô hướng hơn theo thuật toán thông thường?

**Gợi ý lời giải:** \((AB)C\) dùng 7.500 phép nhân, còn \(A(BC)\) dùng 75.000. Sự khác nhau đến từ kích thước ma trận trung gian, không phải đổi thứ tự thừa số.

## 23. Những điểm cần ghi nhớ

Cộng và nhân vô hướng thực hiện theo phần tử, còn nhân ma trận cộng các tích theo chiều chung. Phép nhân có tính kết hợp, phân phối và phần tử đơn vị phù hợp, nhưng không giao hoán nói chung và không cho phép rút gọn chỉ từ giả thiết thừa số khác không.

Chuyển vị hoán đổi hàng với cột và đảo thứ tự trong tích: \((AB)^{\mathsf T}=B^{\mathsf T}A^{\mathsf T}\). Chuyển vị và nghịch đảo là hai khái niệm khác nhau.

Kích thước, thứ tự thừa số và cách đặt ngoặc cùng quyết định một công thức có nghĩa, cho kết quả nào và tốn bao nhiêu công tính toán. Khi chuyển từ số thực sang chương trình, cần bổ sung điều kiện biểu diễn dữ liệu và giới hạn của số học máy.
