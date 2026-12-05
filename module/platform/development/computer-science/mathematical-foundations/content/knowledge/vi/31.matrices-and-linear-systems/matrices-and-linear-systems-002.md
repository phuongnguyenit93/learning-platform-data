# Cộng, nhân, chuyển vị và các quy tắc đại số

## 1. Ma trận và kích thước

Ma trận là một bảng chữ nhật gồm các phần tử được sắp xếp theo hàng và cột. Một ma trận có \(m\) hàng và \(n\) cột được gọi là ma trận kích thước \(m\times n\).

Ta thường ký hiệu

\[
A=(a_{ij})_{m\times n},
\]

trong đó \(a_{ij}\) là phần tử ở hàng \(i\), cột \(j\). Chỉ số hàng đứng trước chỉ số cột.

Ví dụ:

\[
A=
\begin{bmatrix}
1&2&0\\
-1&3&4
\end{bmatrix}
\]

là ma trận \(2\times3\). Ma trận này có 2 hàng và 3 cột.

Kích thước là thông tin bắt buộc khi thực hiện phép toán ma trận. Hai ma trận chỉ có thể cộng với nhau khi chúng có cùng kích thước; phép nhân ma trận yêu cầu số cột của ma trận bên trái bằng số hàng của ma trận bên phải.

Trong khoa học máy tính, ma trận thường biểu diễn dữ liệu dạng bảng, phép biến đổi tuyến tính, trọng số giữa các nút trong mạng hoặc các phép tính trên nhiều vectơ cùng lúc.

## 2. Phép cộng ma trận

Hai ma trận \(A=(a_{ij})\) và \(B=(b_{ij})\) cùng kích thước \(m\times n\) có thể cộng theo từng vị trí:

\[
\boxed{A+B=(a_{ij}+b_{ij})_{m\times n}.}
\]

Phần tử ở hàng \(i\), cột \(j\) của tổng bằng tổng hai phần tử cùng vị trí trong \(A\) và \(B\).

**Ví dụ.**

\[
A=
\begin{bmatrix}
1&2\\
-1&3
\end{bmatrix},
\qquad
B=
\begin{bmatrix}
4&0\\
2&5
\end{bmatrix}.
\]

Khi đó,

\[
A+B=
\begin{bmatrix}
1+4&2+0\\
-1+2&3+5
\end{bmatrix}
=
\begin{bmatrix}
5&2\\
1&8
\end{bmatrix}.
\]

Phép trừ được định nghĩa tương tự:

\[
A-B=(a_{ij}-b_{ij})_{m\times n}.
\]

Vì vậy, hai ma trận phải có cùng số hàng và cùng số cột để cộng hoặc trừ.

### 2.1. Ma trận không và ma trận đối

Ma trận không \(0_{m\times n}\) là ma trận cùng kích thước mà mọi phần tử đều bằng 0. Nó đóng vai trò phần tử trung hòa của phép cộng:

\[
A+0_{m\times n}=0_{m\times n}+A=A.
\]

Ma trận đối của \(A\), ký hiệu \(-A\), được tạo bằng cách đổi dấu mọi phần tử:

\[
-A=(-a_{ij}).
\]

Do đó,

\[
A+(-A)=0_{m\times n}.
\]

## 3. Nhân ma trận với một vô hướng

Cho \(c\) là một số thực (hoặc phần tử của trường hệ số). Tích vô hướng của \(c\) với ma trận \(A\) được xác định bằng cách nhân mọi phần tử của \(A\) với \(c\):

\[
\boxed{cA=(ca_{ij})_{m\times n}.}
\]

Ví dụ:

\[
-2
\begin{bmatrix}
1&-3\\
0&4
\end{bmatrix}
=
\begin{bmatrix}
-2&6\\
0&-8
\end{bmatrix}.
\]

Phép nhân vô hướng không làm thay đổi kích thước ma trận. Nó chỉ thay đổi giá trị các phần tử.

Nếu xem mỗi hàng hoặc cột là một vectơ, phép nhân vô hướng chính là phép nhân vô hướng quen thuộc trên từng vectơ đó.

## 4. Phép nhân hai ma trận

Phép nhân ma trận kết hợp các hàng của ma trận thứ nhất với các cột của ma trận thứ hai.

Cho

\[
A\in\mathbb F^{m\times n},\qquad
B\in\mathbb F^{n\times p}.
\]

Tích \(AB\) được xác định và có kích thước \(m\times p\). Phần tử ở hàng \(i\), cột \(j\) của tích là

\[
\boxed{
(AB)_{ij}=\sum_{k=1}^{n}a_{ik}b_{kj}.
}
\]

Nói cách khác, để tính một phần tử của tích:

1. Lấy hàng \(i\) của \(A\).
2. Lấy cột \(j\) của \(B\).
3. Nhân các phần tử tương ứng.
4. Cộng các tích lại.

Kích thước có thể nhớ bằng quy tắc:

\[
\underbrace{(m\times n)}_{A}
\cdot
\underbrace{(n\times p)}_{B}
=
\underbrace{(m\times p)}_{AB}.
\]

Hai kích thước ở giữa phải bằng nhau; hai kích thước ở ngoài tạo nên kích thước kết quả.

### 4.1. Ví dụ tính tích ma trận

Cho

\[
A=
\begin{bmatrix}
1&2&0\\
-1&1&3
\end{bmatrix},
\qquad
B=
\begin{bmatrix}
2&1\\
0&-1\\
1&2
\end{bmatrix}.
\]

Ma trận \(A\) có kích thước \(2\times3\), còn \(B\) có kích thước \(3\times2\). Vì số cột của \(A\) bằng số hàng của \(B\), tích \(AB\) tồn tại và có kích thước \(2\times2\).

Tính từng phần tử:

\[
\begin{aligned}
(AB)_{11}&=1\cdot2+2\cdot0+0\cdot1=2,\\
(AB)_{12}&=1\cdot1+2\cdot(-1)+0\cdot2=-1,\\
(AB)_{21}&=(-1)\cdot2+1\cdot0+3\cdot1=1,\\
(AB)_{22}&=(-1)\cdot1+1\cdot(-1)+3\cdot2=4.
\end{aligned}
\]

Vậy

\[
\boxed{
AB=
\begin{bmatrix}
2&-1\\
1&4
\end{bmatrix}.
}
\]

### 4.2. Khi nào phép nhân không xác định?

Nếu \(A\) có kích thước \(2\times3\) và \(C\) có kích thước \(2\times2\), thì \(AC\) không xác định vì số cột của \(A\) là 3, khác số hàng của \(C\) là 2.

Tuy nhiên, \(CA\) lại xác định:

\[
(2\times2)(2\times3)=2\times3.
\]

Vì vậy, khi viết tích ma trận, cần kiểm tra kích thước theo đúng thứ tự. Không thể đổi vị trí hai ma trận chỉ để làm cho phép nhân có nghĩa.

## 5. Các quy tắc đại số của phép cộng và nhân vô hướng

Với các ma trận cùng kích thước \(A,B,C\), các vô hướng \(a,b\), ta có:

| Quy tắc | Công thức |
|---|---|
| Giao hoán của phép cộng | \(A+B=B+A\) |
| Kết hợp của phép cộng | \((A+B)+C=A+(B+C)\) |
| Phần tử không | \(A+0=A\) |
| Ma trận đối | \(A+(-A)=0\) |
| Phân phối theo phép cộng ma trận | \(a(A+B)=aA+aB\) |
| Phân phối theo phép cộng vô hướng | \((a+b)A=aA+bA\) |
| Kết hợp phép nhân vô hướng | \(a(bA)=(ab)A\) |
| Đơn vị vô hướng | \(1A=A\) |

Các quy tắc này được kiểm tra theo từng phần tử. Chẳng hạn, phần tử ở vị trí \((i,j)\) của \(a(A+B)\) là \(a(a_{ij}+b_{ij})\), bằng \(aa_{ij}+ab_{ij}\), đúng bằng phần tử cùng vị trí của \(aA+bA\).

Do đó, tập các ma trận kích thước cố định \(m\times n\), với phép cộng và nhân vô hướng thông thường, tạo thành một không gian vectơ.

## 6. Các quy tắc đại số của phép nhân ma trận

Phép nhân ma trận có những quy tắc quan trọng, nhưng phải chú ý kích thước của từng biểu thức.

### 6.1. Tính kết hợp

Nếu các kích thước phù hợp để thực hiện các phép nhân, ta có

\[
\boxed{(AB)C=A(BC).}
\]

Ví dụ, nếu \(A\) có kích thước \(m\times n\), \(B\) có kích thước \(n\times p\), và \(C\) có kích thước \(p\times q\), thì cả hai vế đều là ma trận \(m\times q\).

Tính kết hợp cho phép thay đổi cách đặt dấu ngoặc trong tích nhiều ma trận mà không làm thay đổi kết quả. Tuy nhiên, nó không cho phép đổi thứ tự các thừa số.

### 6.2. Tính phân phối

Phép nhân ma trận phân phối đối với phép cộng ở cả hai phía:

\[
\boxed{A(B+C)=AB+AC}
\]

và

\[
\boxed{(A+B)C=AC+BC.}
\]

Ở công thức thứ nhất, \(B,C\) phải cùng kích thước và số cột của \(A\) phải bằng số hàng của chúng. Ở công thức thứ hai, \(A,B\) phải cùng kích thước và số cột của chúng phải bằng số hàng của \(C\).

### 6.3. Ma trận đơn vị

Ma trận vuông \(I_n\) có kích thước \(n\times n\), với các phần tử trên đường chéo chính bằng 1 và các phần tử còn lại bằng 0:

\[
I_n=
\begin{bmatrix}
1&0&\cdots&0\\
0&1&\cdots&0\\
\vdots&\vdots&\ddots&\vdots\\
0&0&\cdots&1
\end{bmatrix}.
\]

Với \(A\in\mathbb F^{m\times n}\), ta có

\[
\boxed{I_mA=A,\qquad AI_n=A.}
\]

Cần chọn đúng kích thước ma trận đơn vị ở mỗi phía: nhân bên trái dùng \(I_m\), nhân bên phải dùng \(I_n\).

### 6.4. Ma trận không trong phép nhân

Nếu kích thước phù hợp, tích với ma trận không là ma trận không:

\[
A0=0,\qquad 0A=0.
\]

Kích thước của ma trận không kết quả được xác định bởi kích thước của tích tương ứng.

Một điều đáng chú ý là hai ma trận khác không vẫn có thể có tích bằng không. Chẳng hạn,

\[
A=
\begin{bmatrix}
1&0\\
0&0
\end{bmatrix},
\qquad
B=
\begin{bmatrix}
0&0\\
0&1
\end{bmatrix}
\]

đều khác ma trận không, nhưng

\[
AB=
\begin{bmatrix}
0&0\\
0&0
\end{bmatrix}.
\]

Vì thế, không thể suy luận từ \(AB=0\) rằng \(A=0\) hoặc \(B=0\).

## 7. Phép nhân ma trận không giao hoán

Khác với phép cộng, phép nhân ma trận nói chung không có tính giao hoán:

\[
\boxed{AB\ne BA\quad\text{nói chung}.}
\]

Có hai lý do:

- Một trong hai tích có thể xác định trong khi tích còn lại không xác định.
- Ngay cả khi cả hai tích đều xác định và cùng kích thước, kết quả vẫn có thể khác nhau.

**Ví dụ.** Cho

\[
A=
\begin{bmatrix}
1&1\\
0&1
\end{bmatrix},
\qquad
B=
\begin{bmatrix}
1&0\\
1&1
\end{bmatrix}.
\]

Ta tính được

\[
AB=
\begin{bmatrix}
2&1\\
1&1
\end{bmatrix},
\qquad
BA=
\begin{bmatrix}
1&1\\
1&2
\end{bmatrix}.
\]

Do đó \(AB\ne BA\).

Trong khoa học máy tính, phép nhân ma trận thường biểu diễn việc thực hiện liên tiếp các phép biến đổi. Thứ tự thực hiện có ý nghĩa: biến đổi \(A\) rồi \(B\) thường cho kết quả khác với biến đổi \(B\) rồi \(A\).

### 7.1. Không có quy tắc khử giống số học thông thường

Với số thực, từ \(ab=ac\) và \(a\ne0\), ta có thể suy ra \(b=c\). Với ma trận, phép khử không luôn hợp lệ nếu ma trận nhân không khả nghịch.

Chẳng hạn, với

\[
A=
\begin{bmatrix}
1&0\\
0&0
\end{bmatrix},
\]

hai ma trận \(B=0\) và

\[
C=
\begin{bmatrix}
0&0\\
0&1
\end{bmatrix}
\]

khác nhau, nhưng \(AB=AC=0\). Vì vậy, từ \(AB=AC\) không thể tự động suy ra \(B=C\).

Chỉ khi có thêm điều kiện thích hợp, chẳng hạn \(A\) khả nghịch và nhân cùng phía, ta mới có thể khử \(A\).

## 8. Phép chuyển vị

Với ma trận \(A\in\mathbb F^{m\times n}\), **ma trận chuyển vị** \(A^T\) được tạo bằng cách đổi hàng thành cột và cột thành hàng:

\[
\boxed{(A^T)_{ij}=A_{ji}.}
\]

Nếu \(A\) có kích thước \(m\times n\), thì \(A^T\) có kích thước \(n\times m\).

Ví dụ:

\[
A=
\begin{bmatrix}
1&2&3\\
4&5&6
\end{bmatrix}
\quad\Longrightarrow\quad
A^T=
\begin{bmatrix}
1&4\\
2&5\\
3&6
\end{bmatrix}.
\]

Chuyển vị hai lần thu lại ma trận ban đầu:

\[
\boxed{(A^T)^T=A.}
\]

Với vectơ cột \(x\in\mathbb R^{n\times1}\), chuyển vị \(x^T\) là vectơ hàng \(1\times n\). Đây là cách thường dùng để viết tích vô hướng dưới dạng ma trận:

\[
x^Ty=\sum_{i=1}^{n}x_iy_i.
\]

## 9. Các quy tắc của phép chuyển vị

Với các ma trận có kích thước phù hợp và vô hướng \(c\), ta có:

### 9.1. Chuyển vị của tổng

\[
\boxed{(A+B)^T=A^T+B^T.}
\]

Việc đổi hàng thành cột không làm thay đổi phép cộng các phần tử tương ứng.

### 9.2. Chuyển vị của tích vô hướng

\[
\boxed{(cA)^T=cA^T.}
\]

Vô hướng không bị thay đổi khi chuyển vị.

### 9.3. Chuyển vị của tích ma trận

Quy tắc quan trọng nhất là

\[
\boxed{(AB)^T=B^TA^T.}
\]

Thứ tự các thừa số bị đảo ngược. Nếu \(A\) có kích thước \(m\times n\) và \(B\) có kích thước \(n\times p\), thì:

- \(AB\) có kích thước \(m\times p\).
- \((AB)^T\) có kích thước \(p\times m\).
- \(B^T\) có kích thước \(p\times n\).
- \(A^T\) có kích thước \(n\times m\).
- \(B^TA^T\) có kích thước \(p\times m\).

Hai vế có cùng kích thước và bằng nhau.

Không được viết \((AB)^T=A^TB^T\) theo thói quen giữ nguyên thứ tự. Quy tắc đúng luôn đảo thứ tự các thừa số.

### 9.4. Chuyển vị tích nhiều ma trận

Từ quy tắc trên và tính kết hợp:

\[
\boxed{
(A_1A_2\cdots A_k)^T
=A_k^T\cdots A_2^TA_1^T.
}
\]

Đây là quy tắc hữu ích khi làm việc với chuỗi phép biến đổi tuyến tính hoặc biểu thức ma trận dài.

## 10. Ma trận đối xứng và phản đối xứng

Một ma trận vuông \(A\) được gọi là **đối xứng** nếu

\[
\boxed{A^T=A.}
\]

Điều này tương đương với \(a_{ij}=a_{ji}\) cho mọi cặp chỉ số \(i,j\).

Ví dụ:

\[
A=
\begin{bmatrix}
2&-1&3\\
-1&4&0\\
3&0&5
\end{bmatrix}
\]

là ma trận đối xứng.

Một ma trận vuông \(A\) được gọi là **phản đối xứng** (skew-symmetric) nếu

\[
A^T=-A.
\]

Với ma trận phản đối xứng trên trường số thực, các phần tử trên đường chéo chính đều bằng 0, vì \(a_{ii}=-a_{ii}\).

Ví dụ:

\[
S=
\begin{bmatrix}
0&2\\
-2&0
\end{bmatrix}
\]

là ma trận phản đối xứng.

Mọi ma trận vuông thực \(A\) có thể phân tích thành tổng của một ma trận đối xứng và một ma trận phản đối xứng:

\[
\boxed{
A=\frac{A+A^T}{2}+\frac{A-A^T}{2}.
}
\]

Hai thành phần này lần lượt thỏa mãn điều kiện đối xứng và phản đối xứng.

## 11. Ma trận biểu diễn phép biến đổi liên tiếp

Một ma trận có thể biểu diễn phép biến đổi tuyến tính trên vectơ. Nếu \(x\) là vectơ cột và \(A\) là ma trận biến đổi, kết quả là \(Ax\).

Nếu áp dụng \(A\) trước rồi áp dụng \(B\), ta thu được

\[
B(Ax)=(BA)x.
\]

Vì vậy, ma trận của phép biến đổi tổng hợp là \(BA\), tức phép biến đổi tác động sau nằm bên trái trong tích ma trận.

Điểm này giải thích vì sao phép nhân không giao hoán. Trong đồ họa máy tính, một điểm có thể lần lượt được tịnh tiến (trong tọa độ thuần nhất), quay và co giãn. Đổi thứ tự các phép biến đổi thường làm vị trí cuối cùng thay đổi.

Tính kết hợp cho phép nhóm các phép biến đổi liên tiếp:

\[
C(BA)=(CB)A.
\]

Ta có thể thay đổi cách đặt ngoặc mà không thay đổi thứ tự thực hiện.

## 12. Ma trận kề và ý nghĩa của lũy thừa ma trận

Với một đồ thị có hướng hữu hạn gồm \(n\) đỉnh, ma trận kề \(A\in\{0,1\}^{n\times n}\) được định nghĩa bởi

\[
A_{ij}=
\begin{cases}
1,&\text{nếu có cạnh từ đỉnh }i\text{ đến đỉnh }j,\\
0,&\text{nếu không có cạnh đó.}
\end{cases}
\]

Khi nhân ma trận kề với chính nó, phần tử \((A^2)_{ij}\) đếm số hành trình (walk) gồm đúng hai cạnh từ \(i\) đến \(j\), nếu đồ thị không có trọng số và mỗi cạnh được tính theo số lần xuất hiện. Hành trình có thể lặp đỉnh; khái niệm này rộng hơn đường đi đơn không lặp đỉnh.

Tổng quát hơn, \((A^k)_{ij}\) đếm số hành trình gồm đúng \(k\) cạnh từ \(i\) đến \(j\). Lý do là mỗi phép nhân cộng các tích tương ứng với mọi lựa chọn đỉnh trung gian.

Ứng dụng này cho thấy phép nhân ma trận không chỉ là thao tác số học; nó còn kết hợp thông tin qua các bước trung gian. Các phép tính lũy thừa ma trận được dùng trong phân tích mạng, thuật toán đồ thị và mô hình trạng thái rời rạc.

## 13. Chi phí tính toán và lưu ý khi cài đặt

Với cách nhân ma trận trực tiếp, nếu \(A\) có kích thước \(m\times n\) và \(B\) có kích thước \(n\times p\), mỗi phần tử kết quả cần \(n\) phép nhân và khoảng \(n-1\) phép cộng. Có \(mp\) phần tử kết quả, nên thời gian tính theo thuật toán cơ bản là

\[
O(mnp).
\]

Với hai ma trận vuông kích thước \(n\times n\), chi phí là \(O(n^3)\).

Một số lưu ý khi triển khai:

- Kiểm tra kích thước trước khi nhân để tránh lỗi không tương thích.
- Chọn kiểu số phù hợp với miền giá trị; số nguyên có thể tràn và số thực có sai số làm tròn.
- Với ma trận thưa, có thể tận dụng các phần tử khác 0 để giảm số phép tính và bộ nhớ.
- Không đổi thứ tự các thừa số khi tối ưu biểu thức nếu chưa chứng minh phép đổi đó hợp lệ.
- Khi tính \((AB)^T\), có thể dùng \(B^TA^T\), nhưng phải giữ đúng thứ tự đảo ngược.

Với tích của nhiều ma trận, tính kết hợp cho phép chọn cách đặt ngoặc để giảm chi phí. Chẳng hạn, nhân hai ma trận có kích thước khác nhau theo thứ tự thích hợp có thể giảm số phép toán trung gian, dù thứ tự các ma trận trong tích vẫn phải được giữ nguyên.

## 14. Bảng tổng hợp quy tắc

| Phép toán | Quy tắc | Điều kiện |
|---|---|---|
| Cộng | \(A+B=B+A\) | \(A,B\) cùng kích thước |
| Cộng | \((A+B)+C=A+(B+C)\) | Ba ma trận cùng kích thước |
| Nhân vô hướng | \(a(A+B)=aA+aB\) | \(A,B\) cùng kích thước |
| Nhân ma trận | \((AB)C=A(BC)\) | Các kích thước tương thích |
| Nhân ma trận | \(A(B+C)=AB+AC\) | Các kích thước tương thích |
| Nhân ma trận | \((A+B)C=AC+BC\) | Các kích thước tương thích |
| Đơn vị | \(I_mA=A,\ AI_n=A\) | \(A\in\mathbb F^{m\times n}\) |
| Chuyển vị | \((A+B)^T=A^T+B^T\) | \(A,B\) cùng kích thước |
| Chuyển vị | \((cA)^T=cA^T\) | \(c\) là vô hướng |
| Chuyển vị | \((AB)^T=B^TA^T\) | \(AB\) xác định |

Hai điều không được áp dụng như quy tắc chung là

\[
AB=BA
\quad\text{và}\quad
(AB)^T=A^TB^T.
\]

Phép nhân ma trận nói chung không giao hoán; chuyển vị của tích đảo thứ tự các thừa số.

## 15. Bài tập tự kiểm tra

**Bài 1.** Cho

\[
A=
\begin{bmatrix}
1&2\\
3&-1
\end{bmatrix},
\qquad
B=
\begin{bmatrix}
0&4\\
2&5
\end{bmatrix}.
\]

Tính \(A+B\), \(2A-B\) và \(A^T\).

**Bài 2.** Cho

\[
A=
\begin{bmatrix}
1&2&0\\
0&-1&3
\end{bmatrix},
\qquad
B=
\begin{bmatrix}
2&1\\
1&0\\
-1&4
\end{bmatrix}.
\]

Tính \(AB\) và nêu kích thước của kết quả.

**Bài 3.** Giải thích vì sao phép nhân ma trận không có tính giao hoán. Hãy nêu một ví dụ mà cả \(AB\) và \(BA\) đều xác định nhưng khác nhau.

**Bài 4.** Cho \(A\) có kích thước \(2\times3\), \(B\) có kích thước \(3\times4\), \(C\) có kích thước \(4\times2\). Xác định kích thước của \((AB)C\) và \(A(BC)\).

**Bài 5.** Chứng minh \((AB)^T=B^TA^T\) bằng cách xét phần tử ở hàng \(i\), cột \(j\) của hai vế.

**Bài 6.** Cho \(A\) là ma trận vuông và \(A^T=A\). Điều kiện này có ý nghĩa gì đối với các phần tử \(a_{ij}\)?

**Bài 7.** Nếu \(AB=0\), có thể kết luận \(A=0\) hoặc \(B=0\) không? Hãy đưa ra phản ví dụ.

**Đáp án kiểm tra:**

- Bài 1:

\[
A+B=
\begin{bmatrix}
1&6\\
5&4
\end{bmatrix},
\qquad
2A-B=
\begin{bmatrix}
2&0\\
4&-7
\end{bmatrix},
\]

\[
A^T=
\begin{bmatrix}
1&3\\
2&-1
\end{bmatrix}.
\]

- Bài 2: Tích có kích thước \(2\times2\):

\[
AB=
\begin{bmatrix}
1\cdot2+2\cdot1+0\cdot(-1)&
1\cdot1+2\cdot0+0\cdot4\\
0\cdot2+(-1)\cdot1+3\cdot(-1)&
0\cdot1+(-1)\cdot0+3\cdot4
\end{bmatrix}
=
\begin{bmatrix}
4&1\\
-4&12
\end{bmatrix}.
\]

- Bài 3: Phép nhân ma trận kết hợp hàng của ma trận bên trái với cột của ma trận bên phải nên thứ tự có ý nghĩa. Ví dụ:
  \[
  A=\begin{bmatrix}1&1\\0&1\end{bmatrix},\quad
  B=\begin{bmatrix}1&0\\1&1\end{bmatrix}
  \]
  cho
  \[
  AB=\begin{bmatrix}2&1\\1&1\end{bmatrix},\quad
  BA=\begin{bmatrix}1&1\\1&2\end{bmatrix}.
  \]

- Bài 4: \(AB\) có kích thước \(2\times4\), nên \((AB)C\) có kích thước \(2\times2\). \(BC\) có kích thước \(3\times2\), nên \(A(BC)\) cũng có kích thước \(2\times2\).

- Bài 5: Phần tử \((i,j)\) của \((AB)^T\) là
  \[
  (AB)_{ji}=\sum_k a_{jk}b_{ki}.
  \]
  Phần tử \((i,j)\) của \(B^TA^T\) là
  \[
  \sum_k (B^T)_{ik}(A^T)_{kj}
  =\sum_k b_{ki}a_{jk}.
  \]
  Hai tổng bằng nhau vì các phần tử thuộc trường hệ số có phép nhân giao hoán.

- Bài 6: Ta có \(a_{ij}=a_{ji}\) với mọi \(i,j\); phần tử ở hai vị trí đối xứng qua đường chéo chính bằng nhau.

- Bài 7: Không. Chọn
  \[
  A=\begin{bmatrix}1&0\\0&0\end{bmatrix},
  \qquad
  B=\begin{bmatrix}0&0\\0&1\end{bmatrix}.
  \]
  Cả hai đều khác ma trận không nhưng \(AB=0\).

Phép cộng và nhân vô hướng tác động theo từng phần tử, còn phép nhân ma trận kết hợp hàng với cột và phụ thuộc chặt chẽ vào thứ tự cũng như kích thước. Phép chuyển vị đổi hàng thành cột và đảo thứ tự trong tích. Nắm chắc các quy tắc này giúp tính toán đúng, biến đổi biểu thức ma trận hợp lệ và hiểu cách ma trận mô tả dữ liệu cũng như các phép biến đổi tuyến tính trong khoa học máy tính.
