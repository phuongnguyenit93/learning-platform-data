# Hạng ma trận và cấu trúc tập nghiệm

Một hệ phương trình tuyến tính có thể có nghiệm duy nhất, vô số nghiệm hoặc không có nghiệm. Để phân biệt ba trường hợp này, ta không cần giải riêng từng hệ từ đầu. **Hạng ma trận** cho biết có bao nhiêu hàng hoặc cột độc lập tuyến tính; khi so sánh hạng của ma trận hệ số với hạng của ma trận mở rộng, ta xác định được hệ có tương thích hay không và tập nghiệm có bao nhiêu bậc tự do.

Bài học này thuộc module **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS**, xây dựng nền tảng toán học cho khoa học máy tính qua logic, tập hợp, quan hệ, hàm, chứng minh, quy nạp và toán rời rạc. Hạng ma trận và cấu trúc tập nghiệm là nền tảng của giải hệ tuyến tính, phân tích dữ liệu, đồ họa, tối ưu hóa và các thuật toán số.

## 1. Hệ phương trình tuyến tính dưới dạng ma trận

Một hệ gồm \(m\) phương trình tuyến tính với \(n\) ẩn có thể viết:

\[
\begin{cases}
a_{11}x_1+\cdots+a_{1n}x_n=b_1,\\
\quad\vdots\\
a_{m1}x_1+\cdots+a_{mn}x_n=b_m.
\end{cases}
\]

Đặt:

\[
A=
\begin{bmatrix}
a_{11}&\cdots&a_{1n}\\
\vdots&\ddots&\vdots\\
a_{m1}&\cdots&a_{mn}
\end{bmatrix},\qquad
\mathbf x=
\begin{bmatrix}x_1\\\vdots\\x_n\end{bmatrix},\qquad
\mathbf b=
\begin{bmatrix}b_1\\\vdots\\b_m\end{bmatrix}.
\]

Ta thu được dạng ma trận:

\[
\boxed{A\mathbf x=\mathbf b.}
\]

Trong đó:

- \(A\in\mathbb R^{m\times n}\) là **ma trận hệ số**.
- \(\mathbf x\in\mathbb R^n\) là vectơ ẩn.
- \(\mathbf b\in\mathbb R^m\) là vectơ hằng số.
- Ma trận mở rộng là \([A\mid\mathbf b]\), được tạo bằng cách ghép \(\mathbf b\) thành cột cuối của \(A\).

Số phương trình \(m\) và số ẩn \(n\) có thể khác nhau. Hệ có nhiều phương trình hơn số ẩn vẫn có thể có nghiệm duy nhất nếu một số phương trình là tổ hợp của các phương trình khác; hệ có ít phương trình hơn số ẩn có thể có vô số nghiệm hoặc vô nghiệm tùy theo dữ liệu.

## 2. Không gian hàng, không gian cột và hạng ma trận

Với ma trận \(A\in\mathbb R^{m\times n}\), mỗi hàng là một vectơ trong \(\mathbb R^n\), còn mỗi cột là một vectơ trong \(\mathbb R^m\).

**Không gian hàng** (row space) là không gian sinh bởi các hàng của \(A\). **Không gian cột** (column space) là không gian sinh bởi các cột của \(A\):

\[
\operatorname{Col}(A)
=\{A\mathbf x:\mathbf x\in\mathbb R^n\}
\subseteq\mathbb R^m.
\]

**Hạng ma trận** (rank), ký hiệu \(\operatorname{rank}(A)\) hoặc \(\operatorname{rank}A\), là số chiều của không gian hàng. Một định lý cơ bản cho biết số chiều không gian hàng bằng số chiều không gian cột, nên:

\[
\boxed{
\operatorname{rank}(A)
=\dim\operatorname{Row}(A)
=\dim\operatorname{Col}(A).
}
\]

Có thể hiểu hạng là số hàng độc lập tuyến tính tối đa, cũng bằng số cột độc lập tuyến tính tối đa.

Nếu \(A\) có \(m\) hàng và \(n\) cột thì:

\[
\boxed{0\leq\operatorname{rank}(A)\leq\min(m,n).}
\]

Ma trận không (mọi phần tử đều bằng 0) có hạng bằng 0. Ma trận có hạng lớn nhất có thể đạt được gọi là có hạng đầy đủ theo chiều tương ứng:

- Hạng cột đầy đủ nếu \(\operatorname{rank}(A)=n\).
- Hạng hàng đầy đủ nếu \(\operatorname{rank}(A)=m\).

Một ma trận vuông \(n\times n\) có hạng \(n\) là ma trận khả nghịch; khi đó các cột độc lập tuyến tính và hệ \(A\mathbf x=\mathbf b\) có nghiệm duy nhất với mọi \(\mathbf b\in\mathbb R^n\).

## 3. Cách xác định hạng bằng khử Gauss

Ta thường tính hạng bằng cách đưa ma trận về dạng bậc thang hàng (row echelon form) hoặc dạng bậc thang rút gọn (reduced row echelon form).

Ba phép biến đổi sơ cấp trên hàng là:

1. Đổi chỗ hai hàng.
2. Nhân một hàng với một số khác 0.
3. Cộng vào một hàng một bội của hàng khác.

Các phép biến đổi sơ cấp không làm thay đổi hạng ma trận. Vì vậy, có thể dùng chúng để tạo các số 0 và nhận diện các hàng độc lập.

Trong dạng bậc thang:

- Các hàng khác 0 nằm phía trên các hàng toàn 0.
- Phần tử khác 0 đầu tiên của mỗi hàng (pivot) nằm về bên phải pivot của hàng phía trên.
- Các phần tử dưới mỗi pivot bằng 0.

Hạng bằng số pivot, cũng bằng số hàng khác 0 trong dạng bậc thang.

### Ví dụ tính hạng

Xét:

\[
A=
\begin{bmatrix}
1&2&3\\
2&4&6\\
1&1&1
\end{bmatrix}.
\]

Thực hiện:

\[
R_2\leftarrow R_2-2R_1,\qquad
R_3\leftarrow R_3-R_1.
\]

Ta được:

\[
\begin{bmatrix}
1&2&3\\
0&0&0\\
0&-1&-2
\end{bmatrix}.
\]

Đổi hàng 2 và hàng 3, rồi nhân hàng 2 với \(-1\):

\[
\begin{bmatrix}
1&2&3\\
0&1&2\\
0&0&0
\end{bmatrix}.
\]

Có hai pivot, do đó:

\[
\boxed{\operatorname{rank}(A)=2.}
\]

Hai hàng đầu sau biến đổi độc lập tuyến tính; hàng còn lại bằng 0. Ma trận ban đầu có ba hàng nhưng chỉ có hai hàng độc lập.

## 4. Pivot, biến cơ bản và biến tự do

Khi khử Gauss hệ \(A\mathbf x=\mathbf b\), ta biến đổi các hàng của ma trận mở rộng \([A\mid\mathbf b]\). Vị trí pivot trong các cột hệ số xác định **biến cơ bản** (basic variables). Các cột hệ số không có pivot tương ứng với **biến tự do** (free variables).

Giả sử \(A\) có \(n\) cột và hạng \(r\). Khi hệ tương thích:

- Có \(r\) biến cơ bản.
- Có \(n-r\) biến tự do.

Mỗi biến tự do có thể nhận một giá trị tùy ý trong \(\mathbb R\); các biến cơ bản được biểu diễn theo những biến tự do và các hằng số.

Do đó số biến tự do chính là số chiều của tập nghiệm đối với hệ tương thích:

\[
\boxed{\text{số bậc tự do}=n-\operatorname{rank}(A).}
\]

Điều kiện tương thích rất quan trọng. Nếu xuất hiện một hàng có dạng:

\[
[0\quad0\quad\cdots\quad0\mid c],\qquad c\neq0,
\]

thì phương trình tương ứng là \(0=c\), vô lý. Khi đó hệ vô nghiệm và không có tập nghiệm để gán số chiều theo công thức trên.

## 5. Ma trận mở rộng và định lý Rouché–Capelli

Hệ:

\[
A\mathbf x=\mathbf b
\]

có nghiệm khi và chỉ khi \(\mathbf b\) thuộc không gian cột của \(A\):

\[
\mathbf b\in\operatorname{Col}(A).
\]

Điều này có nghĩa tồn tại các hệ số \(x_1,\ldots,x_n\) sao cho:

\[
\mathbf b=x_1\mathbf a_1+\cdots+x_n\mathbf a_n,
\]

trong đó \(\mathbf a_i\) là cột thứ \(i\) của \(A\).

Thêm \(\mathbf b\) làm cột mới tạo thành ma trận mở rộng \([A\mid\mathbf b]\). Nếu \(\mathbf b\) đã nằm trong không gian cột của \(A\), việc thêm cột không làm tăng hạng. Nếu \(\mathbf b\) không nằm trong không gian cột đó, hạng tăng thêm 1.

Vì vậy:

\[
\boxed{
A\mathbf x=\mathbf b\text{ có nghiệm}
\iff
\operatorname{rank}(A)
=\operatorname{rank}([A\mid\mathbf b]).
}
\]

Đây là định lý Rouché–Capelli, còn được gọi là định lý Kronecker–Capelli.

Ký hiệu:

\[
r=\operatorname{rank}(A),\qquad
r'=\operatorname{rank}([A\mid\mathbf b]).
\]

Ta luôn có \(r'\geq r\), và \(r'\) chỉ có thể bằng \(r\) hoặc \(r+1\), vì ma trận mở rộng chỉ thêm một cột.

## 6. Ba trường hợp của tập nghiệm

Với hệ có \(n\) ẩn, đặt:

\[
r=\operatorname{rank}(A),\qquad
r'=\operatorname{rank}([A\mid\mathbf b]).
\]

Ta có ba trường hợp:

| Điều kiện | Kết luận | Cấu trúc tập nghiệm |
|---|---|---|
| \(r<r'\) | Vô nghiệm | Tập rỗng |
| \(r=r'=n\) | Nghiệm duy nhất | Một điểm trong \(\mathbb R^n\) |
| \(r=r'<n\) | Vô số nghiệm | Một không gian affine có số chiều \(n-r\) |

### Trường hợp 1: hệ vô nghiệm

Nếu:

\[
\operatorname{rank}(A)
<\operatorname{rank}([A\mid\mathbf b]),
\]

thì \(\mathbf b\) không thuộc không gian cột của \(A\), nên không tồn tại \(\mathbf x\) thỏa \(A\mathbf x=\mathbf b\).

Trong khử Gauss, điều này thể hiện bằng một hàng:

\[
0x_1+\cdots+0x_n=c,\qquad c\neq0.
\]

### Trường hợp 2: nghiệm duy nhất

Nếu:

\[
\operatorname{rank}(A)
=\operatorname{rank}([A\mid\mathbf b])=n,
\]

thì hệ tương thích và không có biến tự do. Do đó có đúng một nghiệm.

Điều kiện này yêu cầu hạng cột đầy đủ, nên số phương trình phải ít nhất bằng số ẩn: \(m\geq n\).

### Trường hợp 3: vô số nghiệm

Nếu:

\[
\operatorname{rank}(A)
=\operatorname{rank}([A\mid\mathbf b])=r<n,
\]

thì hệ tương thích nhưng có \(n-r>0\) biến tự do. Mỗi cách chọn các biến tự do tạo ra một nghiệm, nên có vô số nghiệm trên trường số thực.

Tập nghiệm có \(n-r\) bậc tự do và có cấu trúc không gian affine.

## 7. Ví dụ hệ có nghiệm duy nhất

Xét hệ:

\[
\begin{cases}
x+y=3,\\
2x-y=0.
\end{cases}
\]

Ma trận mở rộng:

\[
\left[
\begin{array}{cc|c}
1&1&3\\
2&-1&0
\end{array}
\right].
\]

Thực hiện:

\[
R_2\leftarrow R_2-2R_1:
\quad
\left[
\begin{array}{cc|c}
1&1&3\\
0&-3&-6
\end{array}
\right].
\]

Chia hàng 2 cho \(-3\), rồi lấy hàng 1 trừ hàng 2:

\[
\left[
\begin{array}{cc|c}
1&0&1\\
0&1&2
\end{array}
\right].
\]

Suy ra:

\[
x=1,\qquad y=2.
\]

Ma trận hệ số có hai pivot, nên:

\[
\operatorname{rank}(A)
=\operatorname{rank}([A\mid\mathbf b])=2=n.
\]

Hệ có nghiệm duy nhất:

\[
\boxed{(x,y)=(1,2).}
\]

## 8. Ví dụ hệ có vô số nghiệm

Xét:

\[
\begin{cases}
x+y+z=2,\\
2x+2y+2z=4.
\end{cases}
\]

Ma trận mở rộng:

\[
\left[
\begin{array}{ccc|c}
1&1&1&2\\
2&2&2&4
\end{array}
\right].
\]

Thực hiện \(R_2\leftarrow R_2-2R_1\):

\[
\left[
\begin{array}{ccc|c}
1&1&1&2\\
0&0&0&0
\end{array}
\right].
\]

Chỉ có một pivot, do đó:

\[
\operatorname{rank}(A)
=\operatorname{rank}([A\mid\mathbf b])=1<3.
\]

Hệ tương thích và có hai biến tự do. Chọn:

\[
y=s,\qquad z=t,\qquad s,t\in\mathbb R.
\]

Từ phương trình đầu:

\[
x=2-s-t.
\]

Vậy tập nghiệm là:

\[
\boxed{
\mathcal S=
\{(2-s-t,s,t):s,t\in\mathbb R\}.
}
\]

Có thể viết theo dạng vectơ:

\[
\boxed{
\mathcal S
=(2,0,0)
+s(-1,1,0)+t(-1,0,1).
}
\]

Tập nghiệm là một mặt phẳng affine trong \(\mathbb R^3\), có số chiều 2. Hai phương trình ban đầu thực chất chỉ biểu diễn cùng một ràng buộc; phương trình thứ hai là hai lần phương trình thứ nhất.

## 9. Ví dụ hệ vô nghiệm

Xét:

\[
\begin{cases}
x+y=1,\\
2x+2y=3.
\end{cases}
\]

Ma trận mở rộng:

\[
\left[
\begin{array}{cc|c}
1&1&1\\
2&2&3
\end{array}
\right].
\]

Thực hiện \(R_2\leftarrow R_2-2R_1\):

\[
\left[
\begin{array}{cc|c}
1&1&1\\
0&0&1
\end{array}
\right].
\]

Hàng cuối tương ứng với:

\[
0x+0y=1,
\]

đây là mâu thuẫn. Vì vậy:

\[
\operatorname{rank}(A)=1,\qquad
\operatorname{rank}([A\mid\mathbf b])=2.
\]

Hai hạng không bằng nhau, nên hệ vô nghiệm:

\[
\boxed{\mathcal S=\varnothing.}
\]

## 10. Không gian nghiệm của hệ thuần nhất

Hệ tuyến tính được gọi là **thuần nhất** (homogeneous) nếu:

\[
\boxed{A\mathbf x=\mathbf0.}
\]

Hệ thuần nhất luôn có ít nhất một nghiệm là:

\[
\mathbf x=\mathbf0.
\]

Tập tất cả nghiệm của hệ thuần nhất được gọi là **không gian không** hoặc **hạt nhân** (null space/kernel) của \(A\):

\[
\boxed{
\operatorname{Null}(A)
=\{\mathbf x\in\mathbb R^n:A\mathbf x=\mathbf0\}.
}
\]

Đây là một không gian con của \(\mathbb R^n\), vì:

- Chứa vectơ không.
- Nếu \(\mathbf u,\mathbf v\) là nghiệm thì \(A(\mathbf u+\mathbf v)=0\).
- Nếu \(\mathbf u\) là nghiệm và \(c\in\mathbb R\), thì \(A(c\mathbf u)=0\).

### Định lý hạng–không gian không

Với \(A\in\mathbb R^{m\times n}\):

\[
\boxed{
\operatorname{rank}(A)
+\operatorname{nullity}(A)=n,
}
\]

trong đó:

\[
\operatorname{nullity}(A)=\dim\operatorname{Null}(A).
\]

Do đó:

\[
\boxed{\dim\operatorname{Null}(A)=n-r.}
\]

Đây là định lý hạng–không gian không (rank–nullity theorem). Nó giải thích vì sao hệ thuần nhất có \(n-r\) biến tự do khi hạng của ma trận là \(r\).

### Ví dụ

Xét hệ:

\[
\begin{cases}
x+y+z=0,\\
x-y+z=0.
\end{cases}
\]

Cộng và trừ hai phương trình:

\[
2x+2z=0\Rightarrow x=-z,
\]

\[
2y=0\Rightarrow y=0.
\]

Đặt \(z=t\), ta được:

\[
\mathbf x=t(-1,0,1),\qquad t\in\mathbb R.
\]

Ma trận có hạng 2, có 3 ẩn, nên không gian nghiệm có số chiều:

\[
3-2=1.
\]

Nghiệm tạo thành một đường thẳng đi qua gốc tọa độ.

## 11. Tập nghiệm của hệ không thuần nhất là một không gian affine

Xét hệ tương thích:

\[
A\mathbf x=\mathbf b.
\]

Chọn một nghiệm riêng \(\mathbf x_p\), tức:

\[
A\mathbf x_p=\mathbf b.
\]

Nếu \(\mathbf z\in\operatorname{Null}(A)\), thì:

\[
\begin{aligned}
A(\mathbf x_p+\mathbf z)
&=A\mathbf x_p+A\mathbf z\\
&=\mathbf b+\mathbf0\\
&=\mathbf b.
\end{aligned}
\]

Vì vậy mọi vectơ \(\mathbf x_p+\mathbf z\) đều là nghiệm.

Ngược lại, nếu \(\mathbf x\) là một nghiệm bất kỳ thì:

\[
A(\mathbf x-\mathbf x_p)
=A\mathbf x-A\mathbf x_p
=\mathbf b-\mathbf b
=\mathbf0.
\]

Suy ra \(\mathbf x-\mathbf x_p\in\operatorname{Null}(A)\), hay \(\mathbf x=\mathbf x_p+\mathbf z\) với \(\mathbf z\in\operatorname{Null}(A)\).

Do đó:

\[
\boxed{
\mathcal S
=\mathbf x_p+\operatorname{Null}(A).
}
\]

Đây là mô tả đầy đủ cấu trúc tập nghiệm của hệ tương thích.

- Nếu \(\operatorname{Null}(A)=\{\mathbf0\}\), tập nghiệm chỉ có \(\mathbf x_p\).
- Nếu không gian không tầm thường (có số chiều dương), tập nghiệm có vô số điểm.
- Tập nghiệm được tịnh tiến từ không gian con \(\operatorname{Null}(A)\), nên là một **không gian affine**.

Khác với không gian con, không gian affine của hệ không thuần nhất nói chung không chứa gốc tọa độ.

## 12. Hình học của tập nghiệm

Trong \(\mathbb R^n\), nếu hệ tương thích và \(\operatorname{rank}(A)=r\), tập nghiệm có số chiều \(n-r\).

Một số trường hợp hình học:

| Số chiều tập nghiệm | Hình dạng điển hình |
|---:|---|
| 0 | Một điểm |
| 1 | Một đường thẳng affine |
| 2 | Một mặt phẳng affine |
| \(k\) | Một không gian affine \(k\) chiều |

Trong \(\mathbb R^3\):

- Một phương trình độc lập thường xác định một mặt phẳng nếu hệ tương thích.
- Hai phương trình độc lập có thể giao nhau theo một đường thẳng.
- Ba phương trình độc lập có thể xác định một điểm.
- Các phương trình mâu thuẫn có thể không có điểm chung.

Đây là cách diễn giải hình học của số pivot và số biến tự do. Với số chiều lớn hơn, ta dùng khái niệm không gian affine thay cho hình dung trực quan ba chiều.

## 13. Hạng và ánh xạ tuyến tính

Ma trận \(A\in\mathbb R^{m\times n}\) xác định ánh xạ tuyến tính:

\[
T:\mathbb R^n\to\mathbb R^m,\qquad
T(\mathbf x)=A\mathbf x.
\]

Ảnh của ánh xạ là không gian cột:

\[
\operatorname{Im}(T)=\operatorname{Col}(A).
\]

Do đó:

\[
\dim\operatorname{Im}(T)=\operatorname{rank}(A).
\]

Hạt nhân của ánh xạ là không gian không:

\[
\ker(T)=\operatorname{Null}(A).
\]

Định lý hạng–không gian không trở thành:

\[
\dim\ker(T)+\dim\operatorname{Im}(T)=n.
\]

Từ góc nhìn ánh xạ:

- \(T\) đơn ánh (injective) khi và chỉ khi \(\ker(T)=\{\mathbf0\}\), tương đương \(\operatorname{rank}(A)=n\).
- \(T\) toàn ánh (surjective) khi và chỉ khi \(\operatorname{rank}(A)=m\).
- Nếu \(m=n\), đơn ánh và toàn ánh tương đương nhau; khi đó \(A\) khả nghịch.

Điều này giúp liên kết cấu trúc tập nghiệm với các tính chất của phép biến đổi tuyến tính.

## 14. Hạng đầy đủ và ý nghĩa đối với hệ phương trình

### Hạng cột đầy đủ

Nếu:

\[
\operatorname{rank}(A)=n,
\]

thì không gian không chỉ chứa vectơ không. Hệ \(A\mathbf x=\mathbf b\), nếu tương thích, có nghiệm duy nhất.

Nếu \(m>n\), hệ có nhiều phương trình hơn số ẩn. Hạng cột đầy đủ vẫn có thể xảy ra; một số phương trình có thể dư thừa nhưng không làm mất tính duy nhất.

### Hạng hàng đầy đủ

Nếu:

\[
\operatorname{rank}(A)=m,
\]

thì ánh xạ \(T:\mathbb R^n\to\mathbb R^m\) là toàn ánh. Mọi \(\mathbf b\in\mathbb R^m\) đều có ít nhất một nghiệm.

Điều này chỉ có thể xảy ra khi \(n\geq m\). Nếu \(n>m\), mỗi hệ tương thích có ít nhất \(n-m\) bậc tự do; khi hạng đạt \(m\), số chiều tập nghiệm chính xác là \(n-m\).

### Ma trận vuông

Với \(A\in\mathbb R^{n\times n}\), các điều kiện sau tương đương:

- \(\operatorname{rank}(A)=n\).
- Các cột của \(A\) độc lập tuyến tính.
- \(\operatorname{Null}(A)=\{\mathbf0\}\).
- \(A\) khả nghịch.
- \(\det(A)\neq0\).
- Với mọi \(\mathbf b\), hệ \(A\mathbf x=\mathbf b\) có nghiệm duy nhất.

Các tiêu chuẩn này là những cách nhìn khác nhau về cùng một cấu trúc tuyến tính.

## 15. Quy trình phân tích một hệ bằng hạng

Với hệ \(A\mathbf x=\mathbf b\), có thể giải và phân loại theo quy trình:

1. Xác định số phương trình \(m\), số ẩn \(n\), ma trận hệ số \(A\) và vectơ \(\mathbf b\).
2. Lập ma trận mở rộng \([A\mid\mathbf b]\).
3. Dùng phép biến đổi sơ cấp trên hàng để đưa ma trận mở rộng về dạng bậc thang.
4. Tìm các pivot trong các cột hệ số và xác định hạng \(r\) của \(A\).
5. Kiểm tra các hàng có dạng \(0=\text{số khác }0\). Nếu có, hệ vô nghiệm.
6. Tính hạng \(r'\) của ma trận mở rộng hoặc dùng trực tiếp hàng mâu thuẫn.
7. Nếu \(r\neq r'\), kết luận vô nghiệm.
8. Nếu \(r=r'=n\), kết luận nghiệm duy nhất và đọc giá trị các biến bằng thế ngược hoặc dạng bậc thang rút gọn.
9. Nếu \(r=r'<n\), xác định biến tự do, biểu diễn biến cơ bản theo chúng và viết nghiệm tham số.
10. Nếu cần mô tả cấu trúc, tìm một nghiệm riêng và cơ sở của \(\operatorname{Null}(A)\), rồi viết \(\mathcal S=\mathbf x_p+\operatorname{Null}(A)\).

Khi khử Gauss, phải thực hiện cùng một phép biến đổi hàng lên toàn bộ ma trận mở rộng, bao gồm cả cột \(\mathbf b\). Chỉ biến đổi ma trận hệ số mà bỏ qua cột hằng số sẽ làm thay đổi hệ đang giải.

## 16. Cài đặt khử Gauss và xác định hạng

Đoạn mã Python sau minh họa khử Gauss với số thực. Hàm trả về dạng bậc thang, hạng và danh sách cột pivot. Trong ứng dụng số thực tế, cần chọn ngưỡng sai số phù hợp với thang đo dữ liệu.

~~~python
def row_echelon(matrix, eps=1e-10):
    """Return row-echelon form, rank, and pivot-column indices."""
    a = [list(map(float, row)) for row in matrix]
    if not a:
        return a, 0, []

    rows = len(a)
    cols = len(a[0])
    if any(len(row) != cols for row in a):
        raise ValueError("Matrix rows must have equal length")

    pivot_columns = []
    pivot_row = 0

    for col in range(cols):
        # Select the largest available pivot in this column.
        best = max(
            range(pivot_row, rows),
            key=lambda r: abs(a[r][col]),
            default=pivot_row,
        )
        if pivot_row >= rows or abs(a[best][col]) <= eps:
            continue

        a[pivot_row], a[best] = a[best], a[pivot_row]
        pivot = a[pivot_row][col]

        for r in range(pivot_row + 1, rows):
            factor = a[r][col] / pivot
            for c in range(col, cols):
                a[r][c] -= factor * a[pivot_row][c]
            if abs(a[r][col]) <= eps:
                a[r][col] = 0.0

        pivot_columns.append(col)
        pivot_row += 1
        if pivot_row == rows:
            break

    return a, len(pivot_columns), pivot_columns

matrix = [
    [1, 2, 3],
    [2, 4, 6],
    [1, 1, 1],
]

echelon, rank, pivots = row_echelon(matrix)
print("rank =", rank)          # 2
print("pivot columns =", pivots)
~~~

Với ma trận \(m\times n\), khử Gauss có độ phức tạp thời gian bậc \(O(mn\min(m,n))\) trong mô hình số học cơ bản; với ma trận vuông \(n\times n\), độ phức tạp là \(O(n^3)\). Mã trên dùng pivot từng phần và ngưỡng eps để giảm ảnh hưởng của sai số dấu phẩy động; đây là minh họa học thuật, không thay thế thư viện đại số tuyến tính đã được kiểm thử cho hệ thống lớn.

## 17. Độ nhạy số và hạng trong tính toán thực tế

Với dữ liệu nguyên hoặc hữu tỉ chính xác, có thể xác định pivot bằng phép toán chính xác. Với dữ liệu dấu phẩy động, một giá trị rất nhỏ có thể là:

- Số 0 về mặt toán học nhưng xuất hiện sai số làm tròn.
- Một giá trị khác 0 thực sự nhưng rất nhỏ so với các phần tử khác.

Vì vậy, thuật toán số thường dùng **pivot từng phần** (partial pivoting): chọn phần tử có trị tuyệt đối lớn nhất trong phần cột còn lại làm pivot, rồi đổi hàng tương ứng lên vị trí pivot.

Ngưỡng eps cần được chọn tương đối với độ lớn dữ liệu và độ chính xác số học. Một ngưỡng cố định không phù hợp cho mọi ma trận. Trong bài toán nhạy số, có thể dùng SVD (singular value decomposition) và ngưỡng tương đối trên các giá trị kỳ dị để ước lượng hạng số.

Hạng số (numerical rank) phụ thuộc vào ngưỡng được chọn; nó có thể khác hạng đại số chính xác khi ma trận gần suy biến.

## 18. Những lỗi thường gặp

- **Đếm số hàng thay vì số hàng độc lập:** ma trận có thể có nhiều hàng phụ thuộc tuyến tính; hạng là số pivot.
- **Nhầm hạng ma trận hệ số với hạng ma trận mở rộng:** phải so sánh cả hai để kiểm tra tính tương thích.
- **Bỏ qua hàng mâu thuẫn:** hàng \(0=1\) làm hệ vô nghiệm, dù ma trận hệ số vẫn có thể có hạng thấp.
- **Kết luận vô số nghiệm chỉ vì có ít phương trình hơn số ẩn:** trước hết phải kiểm tra tính tương thích.
- **Quên số biến tự do:** khi hệ tương thích, số chiều tập nghiệm là \(n-\operatorname{rank}(A)\).
- **Nói tập nghiệm không thuần nhất là không gian con:** nói chung đó là không gian affine; chỉ hệ thuần nhất có tập nghiệm là không gian con.
- **Cho rằng mọi hệ vuông đều có nghiệm duy nhất:** điều đó chỉ đúng khi ma trận hệ số có hạng đầy đủ.
- **Biến đổi hàng không đồng nhất trên ma trận mở rộng:** phải áp dụng phép biến đổi lên cả cột hằng số.
- **Nhầm pivot với mọi phần tử khác 0:** pivot là phần tử dẫn đầu trong mỗi hàng của dạng bậc thang.
- **Bỏ qua sai số số thực:** trong tính toán dấu phẩy động, cần pivoting và ngưỡng phù hợp.

## 19. Bài tập tự kiểm tra

**Bài 1.** Tìm hạng của ma trận:

\[
A=\begin{bmatrix}
1&2&3\\
2&4&6\\
1&1&1
\end{bmatrix}.
\]

**Bài 2.** Một ma trận \(A\) có 5 cột và hạng bằng 3. Không gian không của \(A\) có số chiều bao nhiêu?

**Bài 3.** Hệ \(A\mathbf x=\mathbf b\) có 4 ẩn, \(\operatorname{rank}(A)=4\) và \(\operatorname{rank}([A\mid\mathbf b])=4\). Hệ có bao nhiêu nghiệm?

**Bài 4.** Hệ có 5 ẩn, hạng ma trận hệ số bằng 2 và hạng ma trận mở rộng cũng bằng 2. Có bao nhiêu biến tự do và tập nghiệm có số chiều bao nhiêu?

**Bài 5.** Nếu \(\operatorname{rank}(A)=2\) nhưng \(\operatorname{rank}([A\mid\mathbf b])=3\), hệ có nghiệm không? Vì sao?

**Bài 6.** Viết tập nghiệm của hệ:

\[
\begin{cases}
x+y+z=2,\\
2x+2y+2z=4.
\end{cases}
\]

**Bài 7.** Với hệ thuần nhất \(A\mathbf x=\mathbf0\), vì sao hệ luôn có nghiệm?

**Bài 8.** Nếu \(A\) là ma trận vuông \(n\times n\) và \(\operatorname{rank}(A)=n\), hãy nêu các kết luận về khả nghịch và nghiệm của \(A\mathbf x=\mathbf b\).

**Bài 9.** Cho \(A\in\mathbb R^{3\times5}\) có hạng 3. Ánh xạ \(T(\mathbf x)=A\mathbf x\) có toàn ánh không? Không gian không có số chiều bao nhiêu?

**Bài 10.** Một phép khử Gauss tạo hàng cuối \([0\quad0\quad0\mid -2]\). Hệ có thể có nghiệm không?

### Đáp án gợi ý

1. Khử Gauss cho hai pivot, nên \(\operatorname{rank}(A)=2\).
2. Theo định lý hạng–không gian không, nullity \(=5-3=2\).
3. Hai hạng bằng nhau nên hệ tương thích; hạng bằng số ẩn nên nghiệm duy nhất.
4. Có \(5-2=3\) biến tự do; tập nghiệm là không gian affine 3 chiều.
5. Không. Hai hạng khác nhau nên \(\mathbf b\) không thuộc không gian cột của \(A\).
6. \(\mathcal S=\{(2-s-t,s,t):s,t\in\mathbb R\}\).
7. \(\mathbf x=\mathbf0\) luôn thỏa \(A\mathbf0=\mathbf0\).
8. \(A\) khả nghịch, không gian không chỉ có vectơ không và với mọi \(\mathbf b\in\mathbb R^n\), hệ có đúng một nghiệm \(\mathbf x=A^{-1}\mathbf b\).
9. Có. Hạng bằng số hàng nên ánh xạ từ \(\mathbb R^5\) đến \(\mathbb R^3\) toàn ánh; nullity \(=5-3=2\).
10. Không. Hàng cuối biểu diễn \(0=-2\), là mâu thuẫn.

## Kết luận

Hạng ma trận là số chiều của không gian hàng, cũng bằng số chiều của không gian cột và bằng số pivot sau khử Gauss. Định lý Rouché–Capelli cho biết hệ \(A\mathbf x=\mathbf b\) tương thích khi hạng ma trận hệ số bằng hạng ma trận mở rộng. Nếu hạng chung bằng số ẩn, nghiệm là duy nhất; nếu nhỏ hơn số ẩn, hệ có vô số nghiệm với \(n-r\) bậc tự do. Tập nghiệm của hệ thuần nhất là không gian không, còn tập nghiệm của hệ tương thích không thuần nhất là một phép tịnh tiến của không gian không, tức một không gian affine. Các kết quả này biến việc phân loại nghiệm thành bài toán xác định hạng và giúp hiểu sâu cấu trúc của các hệ tuyến tính.
