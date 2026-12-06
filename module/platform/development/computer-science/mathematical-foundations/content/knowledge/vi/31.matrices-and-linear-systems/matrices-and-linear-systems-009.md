# Ma trận khả nghịch và hệ phương trình

Một ma trận vuông **khả nghịch** khi tồn tại một ma trận khác có thể nhân với nó ở cả hai phía để thu được ma trận đơn vị. Khi điều đó xảy ra, hệ phương trình tuyến tính \(A\mathbf x=\mathbf b\) có đúng một nghiệm với mọi vế phải \(\mathbf b\), và nghiệm được biểu diễn bằng:

\[
\boxed{\mathbf x=A^{-1}\mathbf b}
\]

Ma trận khả nghịch vì thế gắn trực tiếp với tính duy nhất của nghiệm, hạng ma trận, định thức và độc lập tuyến tính của các cột. Nếu ma trận không khả nghịch, hệ vẫn có thể có nghiệm, nhưng tùy theo vế phải mà hệ có thể vô nghiệm hoặc có vô số nghiệm.

Trong module COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS, chủ đề này kết nối phép biến đổi tuyến tính, giải hệ phương trình, cấu trúc không gian vectơ và tính toán. Bài học trình bày định nghĩa, các tiêu chuẩn tương đương, cách tìm ma trận nghịch đảo bằng Gauss–Jordan, cách phân loại nghiệm bằng hạng và định thức, cùng những lưu ý khi giải hệ trên máy tính.

## 1. Hệ phương trình tuyến tính dưới dạng ma trận

Một hệ \(m\) phương trình tuyến tính với \(n\) ẩn có thể viết:

\[
\begin{cases}
a_{11}x_1+\cdots+a_{1n}x_n=b_1\\
a_{21}x_1+\cdots+a_{2n}x_n=b_2\\
\qquad\vdots\\
a_{m1}x_1+\cdots+a_{mn}x_n=b_m
\end{cases}
\]

Đặt ma trận hệ số:

\[
A=
\begin{bmatrix}
a_{11}&a_{12}&\cdots&a_{1n}\\
a_{21}&a_{22}&\cdots&a_{2n}\\
\vdots&\vdots&\ddots&\vdots\\
a_{m1}&a_{m2}&\cdots&a_{mn}
\end{bmatrix}
\]

vectơ ẩn:

\[
\mathbf x=
\begin{bmatrix}
x_1\\x_2\\\vdots\\x_n
\end{bmatrix}
\]

và vectơ vế phải:

\[
\mathbf b=
\begin{bmatrix}
b_1\\b_2\\\vdots\\b_m
\end{bmatrix}
\]

Khi đó hệ có dạng ngắn gọn:

\[
\boxed{A\mathbf x=\mathbf b}
\]

Ma trận \(A\) có kích thước \(m\times n\). Hệ có \(n\) ẩn, nhưng số phương trình \(m\) có thể khác \(n\).

Bài học về ma trận khả nghịch tập trung trước hết vào trường hợp \(A\) vuông \(n\times n\). Ma trận không vuông không có nghịch đảo hai phía theo định nghĩa thông thường, dù có thể có nghịch đảo trái hoặc nghịch đảo phải.

## 2. Ma trận đơn vị và định nghĩa ma trận khả nghịch

Ma trận đơn vị cấp \(n\), ký hiệu \(I_n\), là ma trận vuông có các phần tử trên đường chéo chính bằng 1 và các phần tử còn lại bằng 0:

\[
I_n=
\begin{bmatrix}
1&0&\cdots&0\\
0&1&\cdots&0\\
\vdots&\vdots&\ddots&\vdots\\
0&0&\cdots&1
\end{bmatrix}
\]

Với mọi ma trận \(A\) kích thước phù hợp:

\[
AI_n=I_nA=A
\]

Một ma trận vuông \(A\) cấp \(n\) được gọi là **khả nghịch** (invertible hoặc nonsingular) nếu tồn tại ma trận \(B\) cùng cấp sao cho:

\[
\boxed{AB=BA=I_n}
\]

Ma trận \(B\) được gọi là **ma trận nghịch đảo** của \(A\), ký hiệu:

\[
B=A^{-1}
\]

Do đó:

\[
AA^{-1}=A^{-1}A=I_n
\]

Nếu \(A\) khả nghịch, nghịch đảo của nó là duy nhất. Thật vậy, nếu \(B,C\) đều là nghịch đảo của \(A\), thì:

\[
B=BI_n=B(AC)=(BA)C=I_nC=C
\]

Vì vậy ta có thể dùng ký hiệu \(A^{-1}\) mà không gây mơ hồ.

### 2.1. Ví dụ ma trận khả nghịch

Xét:

\[
A=
\begin{bmatrix}
2&1\\
5&3
\end{bmatrix}
\]

Ta có thể kiểm tra rằng:

\[
A^{-1}=
\begin{bmatrix}
3&-1\\
-5&2
\end{bmatrix}
\]

vì:

\[
AA^{-1}
=
\begin{bmatrix}
2&1\\
5&3
\end{bmatrix}
\begin{bmatrix}
3&-1\\
-5&2
\end{bmatrix}
=
\begin{bmatrix}
1&0\\
0&1
\end{bmatrix}
\]

và phép nhân theo thứ tự ngược cũng cho \(A^{-1}A=I_2\).

### 2.2. Ma trận không khả nghịch

Xét:

\[
C=
\begin{bmatrix}
1&2\\
2&4
\end{bmatrix}
\]

Hàng thứ hai là hai lần hàng thứ nhất; hai cột cũng phụ thuộc tuyến tính. Không tồn tại ma trận \(C^{-1}\) thỏa \(CC^{-1}=C^{-1}C=I_2\). Ma trận như vậy được gọi là **suy biến** (singular).

## 3. Các tiêu chuẩn tương đương của ma trận khả nghịch

Với ma trận vuông \(A\in\mathbb F^{n\times n}\) trên một trường \(\mathbb F\), các mệnh đề sau tương đương:

1. \(A\) khả nghịch.
2. \(A\mathbf x=\mathbf 0\) chỉ có nghiệm \(\mathbf x=\mathbf 0\).
3. Các cột của \(A\) độc lập tuyến tính.
4. Các cột của \(A\) sinh ra toàn bộ \(\mathbb F^n\).
5. \(\operatorname{rank}(A)=n\).
6. \(\det(A)\ne0\).
7. \(A\mathbf x=\mathbf b\) có nghiệm duy nhất với mọi \(\mathbf b\in\mathbb F^n\).
8. Ánh xạ tuyến tính \(\mathbf x\mapsto A\mathbf x\) là song ánh.

Đây là các cách nhìn khác nhau về cùng một tính chất. Ta có thể chọn tiêu chuẩn phù hợp với dữ liệu đang có: dùng định thức cho ma trận nhỏ, hạng và khử Gauss cho hệ tổng quát, hoặc tính duy nhất của nghiệm để lập luận về bài toán.

### 3.1. Khả nghịch tương đương hệ thuần nhất chỉ có nghiệm không

Nếu \(A\) khả nghịch và:

\[
A\mathbf x=\mathbf 0
\]

thì nhân hai vế với \(A^{-1}\):

\[
A^{-1}A\mathbf x=A^{-1}\mathbf 0
\]

suy ra:

\[
\mathbf x=\mathbf 0
\]

Ngược lại, nếu hệ thuần nhất chỉ có nghiệm không, theo định lý hạng–không gian nghiệm, không gian nghiệm có số chiều 0. Do \(A\) có \(n\) cột nên:

\[
\operatorname{rank}(A)=n
\]

Với ma trận vuông cấp \(n\), hạng đầy đủ bảo đảm ánh xạ tuyến tính là song ánh và tồn tại nghịch đảo.

### 3.2. Khả nghịch tương đương các cột độc lập

Viết các cột của \(A\) là:

\[
A=[\mathbf a_1\ \mathbf a_2\ \cdots\ \mathbf a_n]
\]

Khi đó:

\[
A\mathbf x=\mathbf 0
\]

tương đương:

\[
x_1\mathbf a_1+\cdots+x_n\mathbf a_n=\mathbf 0
\]

Hệ chỉ có nghiệm không khi và chỉ khi các cột độc lập tuyến tính. Vì vậy:

\[
A\text{ khả nghịch}
\iff
\{\mathbf a_1,\ldots,\mathbf a_n\}
\text{ độc lập tuyến tính}
\]

### 3.3. Khả nghịch tương đương hạng đầy đủ

Vì \(A\) có \(n\) cột:

\[
\operatorname{rank}(A)\le n
\]

Hạng bằng \(n\) khi mọi cột đều độc lập. Với ma trận vuông, điều đó cũng có nghĩa các cột tạo thành một cơ sở của \(\mathbb F^n\). Do đó:

\[
\boxed{
A\text{ khả nghịch}
\iff\operatorname{rank}(A)=n
}
\]

### 3.4. Khả nghịch tương đương định thức khác 0

Định thức của ma trận vuông đo hệ số co giãn thể tích có hướng của phép biến đổi tuyến tính. Nếu định thức bằng 0, phép biến đổi làm sụp ít nhất một chiều, nên không thể đảo ngược.

Vì vậy:

\[
\boxed{
A\text{ khả nghịch}
\iff\det(A)\ne0
}
\]

## 4. Công thức nghịch đảo cho ma trận \(2\times2\)

Với:

\[
A=
\begin{bmatrix}
a&b\\
c&d
\end{bmatrix}
\]

định thức là:

\[
\det(A)=ad-bc
\]

Nếu \(ad-bc\ne0\), ma trận nghịch đảo là:

\[
\boxed{
A^{-1}
=
\frac1{ad-bc}
\begin{bmatrix}
d&-b\\
-c&a
\end{bmatrix}
}
\]

Nếu \(ad-bc=0\), ma trận không khả nghịch.

Ví dụ:

\[
A=
\begin{bmatrix}
2&1\\
5&3
\end{bmatrix}
\]

Ta có:

\[
\det(A)=2\cdot3-1\cdot5=1
\]

Do đó:

\[
A^{-1}
=
\begin{bmatrix}
3&-1\\
-5&2
\end{bmatrix}
\]

Công thức này thuận tiện với ma trận cấp 2. Với ma trận lớn, tính nghịch đảo bằng khử Gauss–Jordan hoặc phân rã ma trận thường phù hợp hơn.

## 5. Tính nghịch đảo bằng Gauss–Jordan

Phương pháp Gauss–Jordan tìm nghịch đảo bằng cách biến đổi ma trận ghép:

\[
[A\mid I_n]
\]

Nếu \(A\) khả nghịch, ta dùng các phép biến đổi sơ cấp trên hàng để đưa khối bên trái về ma trận đơn vị. Khi đó khối bên phải trở thành \(A^{-1}\):

\[
\boxed{
[A\mid I_n]
\longrightarrow
[I_n\mid A^{-1}]
}
\]

Các phép biến đổi sơ cấp trên hàng gồm:

- Đổi chỗ hai hàng.
- Nhân một hàng với một vô hướng khác 0.
- Cộng vào một hàng một bội của hàng khác.

Mỗi phép biến đổi tương đương nhân bên trái với một ma trận sơ cấp khả nghịch. Vì vậy, khi khối trái biến thành \(I_n\), tích các ma trận sơ cấp chính là \(A^{-1}\).

### 5.1. Các bước thực hiện

1. Viết ma trận ghép \([A\mid I_n]\).
2. Chọn pivot ở cột thứ nhất; nếu phần tử pivot bằng 0, đổi hàng để tìm pivot khác 0.
3. Chia hàng pivot để pivot bằng 1.
4. Khử các phần tử khác 0 trong cùng cột, ở cả phía trên và phía dưới pivot.
5. Tiếp tục cho các cột còn lại.
6. Nếu khối trái trở thành \(I_n\), khối phải là nghịch đảo.
7. Nếu không thể tạo đủ \(n\) pivot, ma trận không khả nghịch.

### 5.2. Ví dụ

Với:

\[
A=
\begin{bmatrix}
2&1\\
5&3
\end{bmatrix}
\]

ta bắt đầu:

\[
\left[
\begin{array}{cc|cc}
2&1&1&0\\
5&3&0&1
\end{array}
\right]
\]

Chia hàng thứ nhất cho 2, rồi khử phần tử 5 ở hàng thứ hai:

\[
\left[
\begin{array}{cc|cc}
1&\frac12&\frac12&0\\
0&\frac12&-\frac52&1
\end{array}
\right]
\]

Nhân hàng thứ hai với 2:

\[
\left[
\begin{array}{cc|cc}
1&\frac12&\frac12&0\\
0&1&-5&2
\end{array}
\right]
\]

Khử \(1/2\) ở hàng thứ nhất:

\[
\left[
\begin{array}{cc|cc}
1&0&3&-1\\
0&1&-5&2
\end{array}
\right]
\]

Vậy:

\[
\boxed{
A^{-1}=
\begin{bmatrix}
3&-1\\
-5&2
\end{bmatrix}
}
\]

### 5.3. Giả mã Gauss–Jordan

~~~text
inverse(A):
    n = number_of_rows(A)
    if number_of_columns(A) != n:
        return NOT_SQUARE

    M = concatenate(A, identity(n))

    for col in 0..n-1:
        pivot = find_nonzero_pivot(M, col, col..n-1)

        if pivot does not exist:
            return SINGULAR

        swap_rows(M, col, pivot)
        divide_row(M, col, M[col, col])

        for row in 0..n-1:
            if row != col:
                factor = M[row, col]
                M[row] = M[row] - factor * M[col]

    return right_half(M)
~~~

Giả mã mô tả thuật toán đại số chính xác. Khi tính bằng số dấu phẩy động, cần dùng pivoting và ngưỡng dung sai thay vì kiểm tra một phần tử có đúng bằng 0 hay không.

## 6. Giải hệ bằng ma trận nghịch đảo

Xét hệ vuông:

\[
A\mathbf x=\mathbf b
\]

Nếu \(A\) khả nghịch, nhân hai vế bên trái với \(A^{-1}\):

\[
A^{-1}A\mathbf x=A^{-1}\mathbf b
\]

Suy ra:

\[
\boxed{\mathbf x=A^{-1}\mathbf b}
\]

Nghiệm tồn tại và duy nhất với mọi \(\mathbf b\).

### 6.1. Ví dụ giải hệ

Xét hệ:

\[
\begin{cases}
2x+y=7\\
5x+3y=18
\end{cases}
\]

Viết dưới dạng ma trận:

\[
\begin{bmatrix}
2&1\\
5&3
\end{bmatrix}
\begin{bmatrix}
x\\y
\end{bmatrix}
=
\begin{bmatrix}
7\\18
\end{bmatrix}
\]

Ta đã có:

\[
A^{-1}=
\begin{bmatrix}
3&-1\\
-5&2
\end{bmatrix}
\]

Do đó:

\[
\begin{aligned}
\begin{bmatrix}x\\y\end{bmatrix}
&=
\begin{bmatrix}
3&-1\\
-5&2
\end{bmatrix}
\begin{bmatrix}
7\\18
\end{bmatrix}\\
&=
\begin{bmatrix}
21-18\\
-35+36
\end{bmatrix}\\
&=
\begin{bmatrix}
3\\1
\end{bmatrix}
\end{aligned}
\]

Vậy nghiệm duy nhất là:

\[
\boxed{x=3,\qquad y=1}
\]

Có thể kiểm tra trực tiếp: \(2\cdot3+1=7\) và \(5\cdot3+3\cdot1=18\).

### 6.2. Vì sao nghiệm là duy nhất?

Giả sử \(\mathbf x_1,\mathbf x_2\) đều là nghiệm:

\[
A\mathbf x_1=\mathbf b,\qquad
A\mathbf x_2=\mathbf b
\]

Lấy hiệu:

\[
A(\mathbf x_1-\mathbf x_2)=\mathbf 0
\]

Vì \(A\) khả nghịch, hệ thuần nhất chỉ có nghiệm không:

\[
\mathbf x_1-\mathbf x_2=\mathbf 0
\]

nên:

\[
\mathbf x_1=\mathbf x_2
\]

Do đó không thể có hai nghiệm khác nhau.

## 7. Ma trận suy biến và hệ phương trình

Nếu \(A\) không khả nghịch, không thể dùng \(A^{-1}\mathbf b\). Tuy nhiên, không khả nghịch không đồng nghĩa hệ vô nghiệm. Hệ có thể vô nghiệm hoặc có vô số nghiệm.

Xét:

\[
A=
\begin{bmatrix}
1&2\\
2&4
\end{bmatrix}
\]

Ta có:

\[
\det(A)=1\cdot4-2\cdot2=0
\]

nên \(A\) suy biến.

### 7.1. Trường hợp vô số nghiệm

Xét:

\[
\begin{cases}
x+2y=3\\
2x+4y=6
\end{cases}
\]

Phương trình thứ hai là hai lần phương trình thứ nhất. Vì vậy hệ chỉ có một ràng buộc độc lập:

\[
x+2y=3
\]

Đặt \(y=t\), ta được:

\[
\boxed{
x=3-2t,\qquad y=t,\quad t\in\mathbb R
}
\]

Hệ có vô số nghiệm.

### 7.2. Trường hợp vô nghiệm

Đổi vế phải:

\[
\begin{cases}
x+2y=3\\
2x+4y=7
\end{cases}
\]

Nhân phương trình đầu với 2 cho:

\[
2x+4y=6
\]

nhưng phương trình thứ hai yêu cầu \(2x+4y=7\). Hai điều kiện mâu thuẫn, nên hệ vô nghiệm.

Như vậy cùng một ma trận hệ số suy biến có thể dẫn đến vô số nghiệm hoặc vô nghiệm tùy theo \(\mathbf b\).

## 8. Phân loại nghiệm bằng hạng ma trận

Với hệ:

\[
A\mathbf x=\mathbf b
\]

ký hiệu ma trận mở rộng:

\[
[A\mid\mathbf b]
\]

và hạng của hai ma trận là:

\[
r_A=\operatorname{rank}(A),\qquad
r_{aug}=\operatorname{rank}([A\mid\mathbf b])
\]

Định lý Rouché–Capelli cho biết hệ có nghiệm khi và chỉ khi:

\[
\boxed{
\operatorname{rank}(A)
=
\operatorname{rank}([A\mid\mathbf b])
}
\]

Nếu hai hạng khác nhau, hệ vô nghiệm.

Khi hệ có nghiệm, gọi \(n\) là số ẩn:

- Nếu \(r_A=n\), nghiệm là duy nhất.
- Nếu \(r_A<n\), hệ có vô số nghiệm, với \(n-r_A\) tham số tự do.

Có thể tóm tắt:

| Điều kiện | Kết luận |
|---|---|
| \(\operatorname{rank}(A)<\operatorname{rank}([A\mid\mathbf b])\) | Vô nghiệm |
| Hai hạng bằng nhau và bằng \(n\) | Nghiệm duy nhất |
| Hai hạng bằng nhau và nhỏ hơn \(n\) | Vô số nghiệm |

### 8.1. Áp dụng cho ma trận vuông

Nếu \(A\) là ma trận vuông cấp \(n\):

- Nếu \(A\) khả nghịch, \(\operatorname{rank}(A)=n\), nên hệ có nghiệm duy nhất với mọi \(\mathbf b\).
- Nếu \(A\) suy biến, \(\operatorname{rank}(A)<n\). Khi đó có những vế phải khiến hệ vô nghiệm; nếu hệ tương thích thì có vô số nghiệm.

Điểm quan trọng là tính suy biến chỉ cho biết ánh xạ không một-một và không phủ toàn bộ không gian; nó không tự quyết định một vế phải cụ thể có thuộc ảnh của \(A\) hay không.

## 9. Hệ thuần nhất và không gian nghiệm

Hệ thuần nhất có dạng:

\[
A\mathbf x=\mathbf 0
\]

Hệ này luôn có ít nhất nghiệm không:

\[
\mathbf x=\mathbf 0
\]

Nếu \(A\) khả nghịch, đây là nghiệm duy nhất.

Nếu \(A\) suy biến, hệ có nghiệm khác không. Tập tất cả nghiệm tạo thành không gian con gọi là **không gian nghiệm** hoặc **kernel** của \(A\):

\[
\ker(A)=\{\mathbf x\mid A\mathbf x=\mathbf 0\}
\]

Theo định lý hạng–không gian nghiệm:

\[
\boxed{
\operatorname{rank}(A)+\operatorname{nullity}(A)=n
}
\]

trong đó \(n\) là số cột của \(A\), còn nullity là số chiều của \(\ker(A)\).

Với ma trận vuông:

\[
A\text{ khả nghịch}
\iff\ker(A)=\{\mathbf 0\}
\]

Đây là liên hệ trực tiếp giữa ma trận khả nghịch và độc lập tuyến tính của các cột.

## 10. Định thức và phép biến đổi tuyến tính

Một ma trận vuông \(A\) xác định ánh xạ tuyến tính:

\[
T_A:\mathbb F^n\to\mathbb F^n,\qquad
T_A(\mathbf x)=A\mathbf x
\]

Nếu \(\det(A)\ne0\), ánh xạ không làm mất chiều và có thể đảo ngược. Nếu \(\det(A)=0\), ít nhất một hướng bị co về một không gian có số chiều thấp hơn.

Trong \(\mathbb R^2\), trị tuyệt đối \(|\det(A)|\) là hệ số thay đổi diện tích. Trong \(\mathbb R^3\), nó là hệ số thay đổi thể tích. Với số chiều tổng quát, định thức biểu diễn hệ số thay đổi thể tích có hướng.

Do đó:

- \(|\det(A)|>1\): thể tích được phóng đại.
- \(0<|\det(A)|<1\): thể tích bị thu nhỏ nhưng không sụp chiều.
- \(\det(A)=0\): thể tích bị sụp về 0, phép biến đổi không khả nghịch.
- \(\det(A)<0\): phép biến đổi còn đảo hướng, ngoài việc co giãn theo trị tuyệt đối.

### 10.1. Tác động của phép biến đổi hàng lên định thức

Các phép biến đổi sơ cấp trên hàng ảnh hưởng đến định thức như sau:

- Đổi chỗ hai hàng: định thức đổi dấu.
- Nhân một hàng với \(c\): định thức được nhân với \(c\).
- Cộng bội của một hàng vào hàng khác: định thức không đổi.

Vì vậy, khi khử Gauss để tính định thức, phải theo dõi các lần đổi hàng và nhân hàng. Khi chỉ kiểm tra khả nghịch bằng hạng, ta không cần tính giá trị định thức cụ thể.

## 11. Các tính chất đại số của ma trận nghịch đảo

Nếu \(A,B\) là các ma trận vuông khả nghịch cùng cấp, và \(c\ne0\), thì:

### 11.1. Nghịch đảo của tích

\[
\boxed{
(AB)^{-1}=B^{-1}A^{-1}
}
\]

Thứ tự bị đảo ngược. Thật vậy:

\[
(AB)(B^{-1}A^{-1})
=A(BB^{-1})A^{-1}
=AA^{-1}=I
\]

Tương tự, nhân theo chiều ngược cũng thu được \(I\).

### 11.2. Nghịch đảo của chuyển vị

\[
\boxed{
(A^T)^{-1}=(A^{-1})^T
}
\]

### 11.3. Nghịch đảo của ma trận nghịch đảo

\[
\boxed{
(A^{-1})^{-1}=A
}
\]

### 11.4. Nghịch đảo của bội vô hướng

\[
\boxed{
(cA)^{-1}=\frac1cA^{-1}
}
\]

với \(c\ne0\).

### 11.5. Định thức của nghịch đảo

\[
\boxed{
\det(A^{-1})=\frac1{\det(A)}
}
\]

Điều này suy ra từ:

\[
\det(AA^{-1})
=\det(A)\det(A^{-1})
=\det(I)=1
\]

### 11.6. Lũy thừa của ma trận

Với số nguyên dương \(k\):

\[
\boxed{
(A^k)^{-1}=(A^{-1})^k
}
\]

Các tính chất này thường được dùng để biến đổi biểu thức ma trận. Cần chú ý phép nhân ma trận không giao hoán nói chung, nên không được đổi thứ tự các thừa số tùy ý.

## 12. Công thức phụ hợp và nghịch đảo

Với ma trận vuông \(A\), ma trận phụ hợp \(\operatorname{adj}(A)\) là chuyển vị của ma trận các phần bù đại số. Ta có đồng nhất thức:

\[
A\operatorname{adj}(A)
=
\operatorname{adj}(A)A
=
\det(A)I
\]

Nếu \(\det(A)\ne0\), chia hai vế cho định thức:

\[
\boxed{
A^{-1}=
\frac{\operatorname{adj}(A)}{\det(A)}
}
\]

Công thức này cho biểu thức tường minh của nghịch đảo, hữu ích trong chứng minh và tính toán ma trận cấp nhỏ. Với ma trận lớn, khai triển phần bù và tính phụ hợp thường tốn nhiều phép toán hơn khử Gauss hoặc phân rã ma trận.

Không nên nhầm ma trận phụ hợp với chuyển vị \(A^T\). Chúng là hai khái niệm khác nhau.

## 13. Ma trận không vuông và nghịch đảo một phía

Một ma trận không vuông \(A\in\mathbb F^{m\times n}\) không có nghịch đảo hai phía dạng \(A^{-1}\) như ma trận vuông. Tuy nhiên, trong một số trường hợp, nó có thể có nghịch đảo trái hoặc nghịch đảo phải.

### 13.1. Nghịch đảo trái

Ma trận \(L\in\mathbb F^{n\times m}\) là nghịch đảo trái nếu:

\[
LA=I_n
\]

Nghịch đảo trái tồn tại khi và chỉ khi các cột của \(A\) độc lập tuyến tính:

\[
\operatorname{rank}(A)=n
\]

Điều này đòi hỏi \(n\le m\). Khi có nghịch đảo trái, ánh xạ \(\mathbf x\mapsto A\mathbf x\) là đơn ánh.

### 13.2. Nghịch đảo phải

Ma trận \(R\in\mathbb F^{n\times m}\) là nghịch đảo phải nếu:

\[
AR=I_m
\]

Nghịch đảo phải tồn tại khi và chỉ khi các hàng của \(A\) độc lập tuyến tính:

\[
\operatorname{rank}(A)=m
\]

Điều này đòi hỏi \(m\le n\). Khi có nghịch đảo phải, ánh xạ \(\mathbf x\mapsto A\mathbf x\) là toàn ánh.

Các khái niệm này hữu ích trong hệ phương trình thừa phương trình hoặc thiếu phương trình, nhưng không được gọi chung là nghịch đảo hai phía nếu điều kiện \(LA=I_n\) và \(AR=I_m\) không đồng thời thỏa mãn.

## 14. Giải hệ trong tính toán thực tế

Về mặt lý thuyết, nếu \(A\) khả nghịch:

\[
\mathbf x=A^{-1}\mathbf b
\]

là công thức nghiệm. Nhưng trong tính toán số, ta thường **không tính tường minh \(A^{-1}\)** chỉ để giải một hệ.

Lý do:

- Tính toàn bộ nghịch đảo thường tốn nhiều công việc hơn giải trực tiếp một vế phải.
- Tính toán nghịch đảo có thể khuếch đại sai số làm tròn.
- Phân rã ma trận cho phép tái sử dụng cấu trúc khi giải nhiều hệ có cùng \(A\).

### 14.1. Khử Gauss và phân rã LU

Khử Gauss biến hệ thành dạng tam giác trên, sau đó giải bằng thế ngược.

Phân rã LU biểu diễn:

\[
PA=LU
\]

trong đó \(P\) là ma trận hoán vị, \(L\) tam giác dưới và \(U\) tam giác trên. Ta giải:

\[
LU\mathbf x=P\mathbf b
\]

bằng hai bước thế tiến và thế lùi.

Khi cần giải nhiều hệ có cùng ma trận \(A\) nhưng khác \(\mathbf b\), phân rã LU có thể được tính một lần rồi dùng lại.

### 14.2. Pivoting và độ ổn định số

Trong số học dấu phẩy động, một pivot rất nhỏ có thể gây sai số lớn khi chia. Khử Gauss với pivoting từng phần chọn phần tử có trị tuyệt đối lớn nhất trong cột hiện tại làm pivot, rồi đổi hàng tương ứng.

Pivoting không loại bỏ mọi sai số, nhưng thường cải thiện độ ổn định số của phép khử Gauss.

### 14.3. Số điều kiện

Với một ma trận khả nghịch, số điều kiện theo một chuẩn ma trận là:

\[
\boxed{
\kappa(A)=\|A\|\|A^{-1}\|
}
\]

Số điều kiện lớn cho biết bài toán nhạy với nhiễu: một thay đổi nhỏ trong dữ liệu \(A\) hoặc \(\mathbf b\) có thể tạo ra thay đổi lớn trong nghiệm.

Ma trận có thể khả nghịch về mặt đại số nhưng gần suy biến về mặt số. Khi đó nghịch đảo tồn tại, song kết quả giải hệ có thể nhạy với sai số đầu vào và làm tròn.

Không nên dùng riêng việc \(|\det(A)|\) rất nhỏ để kết luận ma trận gần suy biến, vì định thức thay đổi theo tỷ lệ và đơn vị của các hàng/cột. Số điều kiện hoặc các giá trị kỳ dị thường là thước đo phù hợp hơn.

### 14.4. Chọn phương pháp

| Tình huống | Phương pháp thường phù hợp |
|---|---|
| Ma trận \(2\times2\), tính tay | Công thức định thức và nghịch đảo |
| Cần chứng minh khả nghịch | Các tiêu chuẩn tương đương |
| Cần tìm nghịch đảo tường minh | Gauss–Jordan |
| Giải một hệ vuông tổng quát | Khử Gauss hoặc phân rã LU |
| Giải nhiều hệ cùng ma trận hệ số | Tính LU một lần, giải nhiều vế phải |
| Hệ thừa phương trình hoặc dữ liệu nhiễu | QR hoặc SVD, tùy mục tiêu |
| Đánh giá gần suy biến | Số điều kiện và giá trị kỳ dị |

## 15. Quy trình phân tích ma trận và hệ phương trình

Khi được giao một ma trận \(A\) và hệ \(A\mathbf x=\mathbf b\), có thể làm theo trình tự:

1. **Kiểm tra kích thước:** xác định \(A\) vuông hay chữ nhật, số phương trình và số ẩn.
2. **Nếu \(A\) vuông:** kiểm tra khả nghịch bằng định thức, hạng hoặc khử Gauss.
3. **Nếu khả nghịch:** kết luận hệ có nghiệm duy nhất với mọi \(\mathbf b\).
4. **Nếu cần nghiệm:** giải trực tiếp bằng khử Gauss/LU; dùng \(A^{-1}\mathbf b\) như biểu thức lý thuyết.
5. **Nếu suy biến hoặc chữ nhật:** so sánh hạng \(A\) và hạng ma trận mở rộng.
6. **Phân loại nghiệm:** vô nghiệm, duy nhất hoặc vô số nghiệm.
7. **Nếu hệ thuần nhất:** tìm kernel và dùng định lý hạng–không gian nghiệm.
8. **Nếu tính số:** xét pivoting, dung sai và số điều kiện.
9. **Kiểm tra kết quả:** thay nghiệm vào hệ ban đầu hoặc tính residual \(\mathbf r=\mathbf b-A\widehat{\mathbf x}\).
10. **Diễn giải:** nêu rõ giả thiết, phương pháp và ý nghĩa của nghiệm.

## 16. Những lỗi thường gặp

1. **Nhầm ma trận vuông với ma trận khả nghịch:** vuông chỉ là điều kiện cần để có nghịch đảo hai phía; định thức còn phải khác 0.
2. **Cho rằng ma trận suy biến luôn làm hệ vô nghiệm:** hệ có thể có vô số nghiệm nếu vế phải tương thích.
3. **Dùng \(A^{-1}\mathbf b\) khi \(A\) không khả nghịch:** biểu thức này không xác định.
4. **Đảo thứ tự trong nghịch đảo tích:** công thức đúng là \((AB)^{-1}=B^{-1}A^{-1}\).
5. **Nhân nghịch đảo sai phía:** từ \(A\mathbf x=\mathbf b\), nhân \(A^{-1}\) ở bên trái.
6. **Dùng định thức cho ma trận không vuông:** phải dùng hạng và các tiêu chuẩn phù hợp.
7. **Nhầm hạng ma trận với số hàng khác 0 trước khử:** cần đưa về dạng bậc thang rồi đếm pivot.
8. **Kết luận hệ có nghiệm duy nhất chỉ từ số phương trình bằng số ẩn:** cần kiểm tra hạng hoặc khả nghịch.
9. **Tính nghịch đảo tường minh để giải mọi hệ:** trong thực tế, khử Gauss hoặc phân rã thường hiệu quả và ổn định hơn.
10. **Bỏ qua sai số số học:** pivot nhỏ và số điều kiện lớn có thể làm nghiệm nhạy với nhiễu.
11. **Nhầm nghịch đảo trái/phải với nghịch đảo hai phía:** ma trận chữ nhật có thể chỉ có một trong hai.
12. **Không kiểm tra nghiệm:** thay nghiệm vào hệ ban đầu hoặc đánh giá residual để phát hiện lỗi tính toán.

## 17. Bài tập tự kiểm tra

**Bài 1.** Định nghĩa ma trận khả nghịch.

**Đáp án:** Ma trận vuông \(A\) khả nghịch nếu tồn tại \(B\) cùng cấp sao cho:

\[
AB=BA=I
\]

Khi đó \(B=A^{-1}\).

**Bài 2.** Ma trận:

\[
A=\begin{bmatrix}2&1\\5&3\end{bmatrix}
\]

có khả nghịch không?

**Đáp án:**

\[
\det(A)=2\cdot3-1\cdot5=1\ne0
\]

nên khả nghịch.

**Bài 3.** Viết nghịch đảo của ma trận ở Bài 2.

**Đáp án:**

\[
A^{-1}=\begin{bmatrix}3&-1\\-5&2\end{bmatrix}
\]

**Bài 4.** Nếu \(A\) là ma trận vuông cấp \(n\) và \(\operatorname{rank}(A)=n\), ta kết luận gì?

**Đáp án:** \(A\) khả nghịch; hệ \(A\mathbf x=\mathbf b\) có nghiệm duy nhất với mọi \(\mathbf b\in\mathbb F^n\).

**Bài 5.** Một ma trận vuông suy biến có thể tạo ra hệ có vô số nghiệm không?

**Đáp án:** Có. Ví dụ hệ \(x+2y=3,\ 2x+4y=6\) có vô số nghiệm.

**Bài 6.** Điều kiện để hệ \(A\mathbf x=\mathbf b\) có nghiệm theo hạng là gì?

**Đáp án:**

\[
\operatorname{rank}(A)=
\operatorname{rank}([A\mid\mathbf b])
\]

**Bài 7.** Với ma trận vuông khả nghịch \(A,B\), công thức nghịch đảo của tích là gì?

**Đáp án:**

\[
(AB)^{-1}=B^{-1}A^{-1}
\]

**Bài 8.** Vì sao không nên luôn tính \(A^{-1}\) tường minh để giải \(A\mathbf x=\mathbf b\)?

**Đáp án:** Tính nghịch đảo thường tốn công hơn và có thể kém ổn định số hơn so với khử Gauss hoặc phân rã LU.

**Bài 9.** Một ma trận khả nghịch nhưng có số điều kiện rất lớn nói lên điều gì?

**Đáp án:** Ma trận gần suy biến về mặt số; nghiệm có thể rất nhạy với nhiễu nhỏ trong dữ liệu hoặc sai số làm tròn.

## Kết luận

Ma trận vuông \(A\) khả nghịch khi tồn tại \(A^{-1}\) sao cho:

\[
AA^{-1}=A^{-1}A=I
\]

Các tiêu chuẩn tương đương gồm định thức khác 0, hạng đầy đủ, các cột độc lập tuyến tính, hệ thuần nhất chỉ có nghiệm không và hệ \(A\mathbf x=\mathbf b\) có nghiệm duy nhất với mọi vế phải.

Nếu \(A\) khả nghịch, nghiệm là \(A^{-1}\mathbf b\). Nếu \(A\) suy biến, phải dùng hạng của ma trận hệ số và ma trận mở rộng để phân biệt vô nghiệm với vô số nghiệm. Gauss–Jordan tìm nghịch đảo tường minh; khử Gauss và LU thường phù hợp hơn khi giải hệ trong tính toán thực tế.

Khi áp dụng, hãy kiểm tra kích thước và hạng trước, phân biệt ma trận vuông với ma trận khả nghịch, giữ đúng thứ tự phép nhân và chú ý độ ổn định số. Những nguyên tắc này giúp giải hệ tuyến tính chính xác hơn và hiểu rõ cấu trúc của phép biến đổi tuyến tính.
