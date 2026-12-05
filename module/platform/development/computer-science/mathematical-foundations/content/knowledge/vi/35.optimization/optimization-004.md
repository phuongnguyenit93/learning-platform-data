# Tập lồi, tổ hợp lồi và hàm lồi

Tối ưu hóa thường bắt đầu bằng việc mô tả những lựa chọn có thể thực hiện và cách đánh giá mỗi lựa chọn. Trong nhiều bài toán, các lựa chọn tạo thành một **tập lồi**, còn hàm mục tiêu là một **hàm lồi**. Hai khái niệm này tạo nên nền tảng của tối ưu hóa lồi: chúng giúp ta nhận biết cấu trúc hình học của miền khả thi, hiểu vì sao nghiệm tối ưu toàn cục có thể được tìm bằng các điều kiện cục bộ, và thiết kế thuật toán có bảo đảm toán học.

Một tập lồi chứa toàn bộ đoạn thẳng nối hai điểm bất kỳ của nó. Một hàm lồi có đồ thị nằm dưới mọi dây cung nối hai điểm trên đồ thị; tương đương, giá trị tại tổ hợp lồi của các đầu vào không vượt quá tổ hợp lồi tương ứng của các giá trị hàm. Các định nghĩa này mở rộng tự nhiên từ hình học phẳng sang không gian nhiều chiều.

Bài học xây dựng định nghĩa tập lồi, tổ hợp lồi và bao lồi; nhận diện các tập lồi thường gặp và các phép toán bảo toàn tính lồi; định nghĩa hàm lồi và bất đẳng thức Jensen; dùng đạo hàm và Hessian để kiểm tra tính lồi; rồi liên hệ với miền khả thi, cực tiểu toàn cục, tính lồi nghiêm ngặt và tính lồi mạnh trong tối ưu hóa.

## 1. Đoạn thẳng nối hai điểm

Cho hai điểm \(x,y\in\mathbb{R}^n\). Mọi điểm nằm trên đoạn thẳng nối \(x\) và \(y\) có dạng:

\[
\boxed{z(\lambda)=\lambda x+(1-\lambda)y,\quad 0\le\lambda\le1}
\]

Khi \(\lambda=1\), ta có \(z=x\); khi \(\lambda=0\), ta có \(z=y\). Với giá trị ở giữa, \(z\) là điểm nằm giữa hai đầu mút.

Ví dụ trong \(\mathbb{R}^2\), lấy:

\[
x=(0,2),\qquad y=(4,0)
\]

Với \(\lambda=\frac12\):

\[
z=\frac12(0,2)+\frac12(4,0)=(2,1)
\]

Đây là trung điểm của đoạn nối hai điểm.

Một cách hình dung:

~~~text
y
^
|   x •
|      \
|       • z(lambda)
|         \
|          • y
+-----------------> x
~~~

Đoạn thẳng gồm cả hai đầu mút và tất cả các điểm ở giữa. Việc có chứa toàn bộ đoạn thẳng này hay không là tiêu chí cốt lõi để xác định một tập có lồi hay không.

## 2. Định nghĩa tập lồi

Một tập \(C\subseteq\mathbb{R}^n\) được gọi là **tập lồi** (convex set) nếu với mọi \(x,y\in C\) và mọi \(\lambda\in[0,1]\), ta có:

\[
\boxed{\lambda x+(1-\lambda)y\in C}
\]

Nói bằng lời: lấy hai điểm bất kỳ trong tập, toàn bộ đoạn thẳng nối chúng cũng phải nằm trong tập.

Điều kiện này phải đúng với mọi cặp điểm của tập, không chỉ một số cặp được chọn.

### Ví dụ trực quan

- Một hình tròn đặc là tập lồi.
- Một hình vuông đặc là tập lồi.
- Một hình tam giác đặc là tập lồi.
- Một đường thẳng hoặc mặt phẳng là tập lồi.
- Một nửa mặt phẳng đóng là tập lồi.
- Một hình vành khăn thường không lồi vì có thể chọn hai điểm trong vành nhưng đoạn nối đi qua phần lỗ ở giữa.
- Một hình chữ C không lồi vì có những cặp điểm mà đoạn nối đi ra ngoài hình.

Tính lồi không yêu cầu tập phải bị chặn. Toàn bộ \(\mathbb{R}^n\), một nửa không gian hoặc một tia đều là tập lồi.

## 3. Tổ hợp lồi của hai điểm

Biểu thức:

\[
z=\lambda x+(1-\lambda)y,\qquad
\lambda\in[0,1]
\]

được gọi là **tổ hợp lồi** (convex combination) của hai điểm \(x,y\).

Hai điều kiện quan trọng là:

1. Các hệ số không âm.
2. Tổng các hệ số bằng 1.

Với hai điểm, hệ số là \(\lambda\) và \(1-\lambda\). Với nhiều điểm \(x_1,\ldots,x_k\), tổ hợp lồi có dạng:

\[
\boxed{
z=\sum_{i=1}^{k}\lambda_i x_i,\qquad
\lambda_i\ge0,\quad
\sum_{i=1}^{k}\lambda_i=1
}
\]

Ví dụ:

\[
x_1=(0,0),\quad x_2=(4,0),\quad x_3=(0,3)
\]

Chọn:

\[
\lambda_1=\frac12,\quad
\lambda_2=\frac14,\quad
\lambda_3=\frac14
\]

Các hệ số không âm và tổng bằng 1. Điểm tổ hợp lồi là:

\[
\begin{aligned}
z
&=\frac12(0,0)+\frac14(4,0)+\frac14(0,3)\\
&=(1,0.75)
\end{aligned}
\]

Điểm này nằm trong tam giác có ba đỉnh \(x_1,x_2,x_3\).

Nếu một hệ số âm hoặc tổng hệ số khác 1, biểu thức nói chung không còn là tổ hợp lồi. Ví dụ \(2x-y\) có thể nằm ngoài đoạn nối \(x,y\).

## 4. Bao lồi

Cho tập \(S\subseteq\mathbb{R}^n\). **Bao lồi** (convex hull) của \(S\), ký hiệu \(\operatorname{conv}(S)\), là tập lồi nhỏ nhất chứa \(S\).

Tương đương, bao lồi gồm mọi tổ hợp lồi hữu hạn của các điểm trong \(S\):

\[
\boxed{
\operatorname{conv}(S)=
\left\{
\sum_{i=1}^{k}\lambda_i x_i:
k\ge1,\ x_i\in S,\ 
\lambda_i\ge0,\ \sum_i\lambda_i=1
\right\}
}
\]

### Ví dụ

- Bao lồi của hai điểm phân biệt là đoạn thẳng nối hai điểm.
- Bao lồi của ba điểm không thẳng hàng trong mặt phẳng là tam giác đặc có ba điểm đó làm đỉnh.
- Bao lồi của một tập hữu hạn điểm trong mặt phẳng là đa giác lồi nhỏ nhất chứa tất cả các điểm.
- Bao lồi của một hình tròn đặc chính là hình tròn đó.

Trong hình học tính toán, bao lồi được dùng để tìm biên ngoài của tập điểm, loại bỏ các điểm nằm hoàn toàn bên trong phần bao và xây dựng các thuật toán hình học.

### Các tính chất cơ bản

Bao lồi của \(S\):

- Luôn là một tập lồi.
- Chứa \(S\).
- Là tập lồi nhỏ nhất chứa \(S\).
- Nếu \(S\) đã lồi thì \(\operatorname{conv}(S)=S\).
- Nếu \(S\subseteq T\), thì \(\operatorname{conv}(S)\subseteq\operatorname{conv}(T)\).

## 5. Các tập lồi thường gặp

### Không gian và tập affine

Toàn bộ \(\mathbb{R}^n\), một đường thẳng, một mặt phẳng và nói chung một tập affine đều lồi. Tập affine có dạng:

\[
A=\{x_0+Vt:t\in\mathbb{R}^k\}
\]

trong đó \(V\) là ma trận cố định. Đoạn nối hai điểm thuộc \(A\) vẫn thuộc \(A\).

### Nửa không gian

Với vector \(a\in\mathbb{R}^n\) và số \(b\in\mathbb{R}\), tập:

\[
H=\{x:a^Tx\le b\}
\]

là một nửa không gian đóng và là tập lồi.

Để thấy điều đó, lấy \(x,y\in H\) và \(\lambda\in[0,1]\):

\[
\begin{aligned}
a^T(\lambda x+(1-\lambda)y)
&=\lambda a^Tx+(1-\lambda)a^Ty\\
&\le\lambda b+(1-\lambda)b=b
\end{aligned}
\]

Vậy tổ hợp lồi vẫn thuộc \(H\).

### Quả cầu và quả cầu đơn vị

Với chuẩn \(\|\cdot\|\), quả cầu:

\[
B(c,r)=\{x:\|x-c\|\le r\}
\]

là tập lồi nếu chuẩn thỏa bất đẳng thức tam giác và tính đồng nhất.

Ví dụ, quả cầu Euclid:

\[
\{x:\|x-c\|_2\le r\}
\]

là tập lồi.

### Hộp và hình hộp

Tập:

\[
C=\{x\in\mathbb{R}^n:l_i\le x_i\le u_i,\ i=1,\ldots,n\}
\]

là tập lồi. Đây là miền giới hạn từng tọa độ, thường xuất hiện trong tối ưu hóa có ràng buộc hộp.

### Đa diện và đa diện lồi

Giao của hữu hạn nửa không gian đóng có dạng:

\[
P=\{x:Ax\le b\}
\]

là một **đa diện lồi** (convex polyhedron). Nếu tập còn bị chặn, nó thường được gọi là đa diện lồi bị chặn hoặc polytope.

Các miền khả thi của quy hoạch tuyến tính thường có dạng đa diện lồi.

## 6. Phép toán bảo toàn tính lồi

Một số phép dựng từ các tập lồi vẫn tạo ra tập lồi. Những quy tắc này giúp chứng minh miền khả thi lồi mà không cần quay lại định nghĩa cho từng điểm.

### Giao của các tập lồi

Nếu \(C_1,\ldots,C_k\) đều lồi, thì:

\[
\boxed{C=\bigcap_{i=1}^{k}C_i}
\]

cũng lồi.

Lý do: hai điểm thuộc giao đều thuộc từng \(C_i\). Vì mỗi \(C_i\) lồi, đoạn nối hai điểm nằm trong mọi \(C_i\), nên nằm trong giao.

Kết quả vẫn đúng với giao của một họ tập lồi bất kỳ.

### Ảnh affine

Nếu \(C\) lồi và \(T(x)=Ax+b\) là ánh xạ affine, thì:

\[
T(C)=\{Ax+b:x\in C\}
\]

là tập lồi.

Thật vậy:

\[
\lambda T(x)+(1-\lambda)T(y)
=T(\lambda x+(1-\lambda)y)
\]

và đối số ở vế phải thuộc \(C\).

### Ảnh ngược affine

Nếu \(C\) lồi và \(T\) affine, tập:

\[
T^{-1}(C)=\{x:T(x)\in C\}
\]

cũng lồi.

Đây là cơ sở để nhận ra các ràng buộc tuyến tính và affine tạo ra miền lồi.

### Tổng Minkowski

Với hai tập \(C,D\), tổng Minkowski là:

\[
C+D=\{x+y:x\in C,\ y\in D\}
\]

Nếu \(C,D\) lồi thì \(C+D\) lồi.

### Hợp không nhất thiết lồi

Dù giao của các tập lồi luôn lồi, hợp của chúng nói chung không lồi.

Ví dụ, hai hình tròn đặc rời nhau có hợp không chứa đoạn nối một điểm ở hình tròn thứ nhất với một điểm ở hình tròn thứ hai.

Không được suy ra tính lồi của hợp chỉ từ tính lồi của từng tập thành phần.

## 7. Tổ hợp lồi hữu hạn và tính đóng dưới phép kết hợp

Nếu \(C\) lồi, thì với mọi số điểm hữu hạn \(x_1,\ldots,x_k\in C\) và mọi hệ số:

\[
\lambda_i\ge0,\qquad \sum_{i=1}^{k}\lambda_i=1
\]

ta có:

\[
\boxed{\sum_{i=1}^{k}\lambda_i x_i\in C}
\]

Có thể chứng minh bằng quy nạp theo số điểm.

- Với \(k=2\), đây chính là định nghĩa tập lồi.
- Giả sử kết quả đúng với \(k-1\) điểm.
- Nếu \(\lambda_k=1\), tổ hợp bằng \(x_k\in C\).
- Nếu \(\lambda_k<1\), đặt:

\[
u=\sum_{i=1}^{k-1}\frac{\lambda_i}{1-\lambda_k}x_i
\]

Các hệ số mới không âm và tổng bằng 1, nên theo giả thiết quy nạp \(u\in C\). Khi đó:

\[
\sum_{i=1}^{k}\lambda_i x_i
=(1-\lambda_k)u+\lambda_kx_k
\]

là tổ hợp lồi của hai điểm trong \(C\), nên thuộc \(C\).

Tính chất này giải thích vì sao một tập lồi chứa mọi tổ hợp lồi hữu hạn của các điểm trong nó.

## 8. Định nghĩa hàm lồi

Cho \(C\subseteq\mathbb{R}^n\) là tập lồi. Hàm \(f:C\to\mathbb{R}\) được gọi là **hàm lồi** (convex function) nếu với mọi \(x,y\in C\) và \(\lambda\in[0,1]\):

\[
\boxed{
f(\lambda x+(1-\lambda)y)
\le
\lambda f(x)+(1-\lambda)f(y)
}
\]

Vế trái là giá trị hàm tại điểm nằm giữa \(x\) và \(y\). Vế phải là giá trị nội suy tuyến tính giữa hai đầu mút.

Hàm lồi có đồ thị nằm dưới hoặc trùng với dây cung nối hai điểm trên đồ thị.

### Diễn giải

Nếu ta trộn hai đầu vào với tỷ lệ \(\lambda\) và \(1-\lambda\), giá trị hàm tại đầu vào trộn không vượt quá trung bình có trọng số của hai giá trị ban đầu.

Định nghĩa yêu cầu miền \(C\) lồi để điểm \(\lambda x+(1-\lambda)y\) luôn nằm trong miền xác định.

## 9. Ví dụ về hàm lồi và không lồi

### Hàm bình phương

Hàm:

\[
f(x)=x^2
\]

lồi trên \(\mathbb{R}\), vì:

\[
f''(x)=2\ge0
\]

Có thể kiểm tra trực tiếp:

\[
(\lambda x+(1-\lambda)y)^2
\le \lambda x^2+(1-\lambda)y^2
\]

### Hàm tuyến tính và affine

Hàm affine:

\[
f(x)=a^Tx+b
\]

vừa lồi vừa lõm, vì bất đẳng thức trong định nghĩa luôn đạt dấu bằng:

\[
f(\lambda x+(1-\lambda)y)
=\lambda f(x)+(1-\lambda)f(y)
\]

### Hàm trị tuyệt đối

Hàm:

\[
f(x)=|x|
\]

lồi trên \(\mathbb{R}\), theo bất đẳng thức tam giác:

\[
|\lambda x+(1-\lambda)y|
\le\lambda|x|+(1-\lambda)|y|
\]

### Hàm chuẩn

Với mọi chuẩn \(\|\cdot\|\), hàm \(f(x)=\|x\|\) là hàm lồi:

\[
\|\lambda x+(1-\lambda)y\|
\le\lambda\|x\|+(1-\lambda)\|y\|
\]

### Hàm mũ

Hàm \(f(x)=e^x\) lồi trên \(\mathbb{R}\), vì:

\[
f''(x)=e^x>0
\]

### Ví dụ không lồi

Hàm:

\[
f(x)=-x^2
\]

là hàm lõm, không lồi trên \(\mathbb{R}\), vì \(f''(x)=-2<0\).

Hàm \(f(x)=x^3\) không lồi trên toàn \(\mathbb{R}\), vì đạo hàm bậc hai \(6x\) đổi dấu. Nó lồi trên \([0,\infty)\) và lõm trên \((-\infty,0]\).

## 10. Bất đẳng thức Jensen

Định nghĩa hàm lồi cho hai điểm mở rộng thành bất đẳng thức cho hữu hạn điểm.

Nếu \(f\) lồi trên tập lồi \(C\), \(x_1,\ldots,x_k\in C\), và:

\[
\lambda_i\ge0,\qquad \sum_{i=1}^{k}\lambda_i=1
\]

thì:

\[
\boxed{
f\left(\sum_{i=1}^{k}\lambda_i x_i\right)
\le
\sum_{i=1}^{k}\lambda_i f(x_i)
}
\]

Đây là **bất đẳng thức Jensen**.

Ý nghĩa: giá trị hàm tại trung bình có trọng số của các đầu vào không lớn hơn trung bình có trọng số của các giá trị hàm.

### Ví dụ

Với \(f(x)=x^2\), hai điểm \(x_1=1,x_2=5\), hệ số \(\lambda_1=\lambda_2=1/2\):

\[
f\left(\frac{1+5}{2}\right)=f(3)=9
\]

Trong khi:

\[
\frac12f(1)+\frac12f(5)
=\frac12(1)+\frac12(25)=13
\]

Ta có \(9\le13\), đúng theo Jensen.

### Ứng dụng trong xác suất

Nếu \(X\) là biến ngẫu nhiên và kỳ vọng tồn tại, dạng kỳ vọng của Jensen là:

\[
\boxed{f(E[X])\le E[f(X)]}
\]

với các điều kiện thích hợp để hai vế được xác định và \(f\) lồi trên miền chứa giá trị của \(X\).

Bất đẳng thức này xuất hiện trong xác suất, thống kê, học máy và phân tích thuật toán ngẫu nhiên.

## 11. Hàm lồi một biến và đạo hàm bậc hai

Với hàm \(f\) khả vi hai lần trên một khoảng lồi \(I\), ta có tiêu chuẩn:

\[
\boxed{f''(x)\ge0\ \forall x\in I
\quad\Longrightarrow\quad f\text{ lồi trên }I}
\]

Ngược lại, nếu \(f\) lồi và khả vi hai lần trên khoảng mở, thì \(f''(x)\ge0\).

Vì vậy, với hàm một biến đủ trơn, dấu của đạo hàm bậc hai là công cụ kiểm tra tính lồi.

### Ví dụ

Xét:

\[
f(x)=x^4-2x^2+3
\]

Ta có:

\[
f'(x)=4x^3-4x
\]

\[
f''(x)=12x^2-4
\]

Đạo hàm bậc hai âm khi \(|x|<1/\sqrt3\) và dương khi \(|x|>1/\sqrt3\). Do đó hàm không lồi trên toàn bộ \(\mathbb{R}\), nhưng lồi trên các khoảng nằm ngoài vùng trung tâm, chẳng hạn \([1/\sqrt3,\infty)\).

## 12. Tiêu chuẩn đạo hàm bậc nhất

Nếu \(f\) khả vi trên tập lồi \(C\), thì \(f\) lồi khi và chỉ khi:

\[
\boxed{
f(y)\ge f(x)+\nabla f(x)^T(y-x)
}
\]

với mọi \(x,y\in C\), trong trường hợp miền và tính khả vi đáp ứng các điều kiện chuẩn của định lý.

Vế phải là giá trị của mặt phẳng tiếp tuyến tại \(x\), đánh giá tại \(y\). Bất đẳng thức nói rằng đồ thị của hàm lồi luôn nằm trên mọi mặt phẳng tiếp tuyến của nó.

### Trường hợp một biến

Với hàm một biến khả vi:

\[
f(y)\ge f(x)+f'(x)(y-x)
\]

Ví dụ \(f(x)=x^2\). Ta có:

\[
y^2\ge x^2+2x(y-x)
\]

Hiệu hai vế:

\[
y^2-x^2-2x(y-x)=(y-x)^2\ge0
\]

nên bất đẳng thức đúng.

### Vì sao điều kiện đủ?

Nếu bất đẳng thức tiếp tuyến đúng với mọi \(x,y\), ta có thể áp dụng tại điểm \(z=\lambda x+(1-\lambda)y\), rồi kết hợp hai bất đẳng thức ứng với \(x\) và \(y\) để thu được định nghĩa hàm lồi. Điều này liên hệ hình học tiếp tuyến với định nghĩa dây cung.

## 13. Hessian và tiêu chuẩn đạo hàm bậc hai nhiều biến

Với hàm \(f:\mathbb{R}^n\to\mathbb{R}\) khả vi hai lần, **ma trận Hessian** là ma trận các đạo hàm riêng bậc hai:

\[
\boxed{
\nabla^2 f(x)=
\begin{bmatrix}
\frac{\partial^2f}{\partial x_1^2}&
\frac{\partial^2f}{\partial x_1\partial x_2}&
\cdots\\
\frac{\partial^2f}{\partial x_2\partial x_1}&
\frac{\partial^2f}{\partial x_2^2}&
\cdots\\
\vdots&\vdots&\ddots
\end{bmatrix}
}
\]

Nếu các đạo hàm riêng bậc hai liên tục, Hessian đối xứng.

Với \(C\) là tập lồi mở và \(f\) thuộc lớp \(C^2\) trên \(C\), ta có tiêu chuẩn:

\[
\boxed{
f\text{ lồi trên }C
\iff
\nabla^2 f(x)\succeq0
\quad\forall x\in C
}
\]

Ký hiệu \(\succeq0\) nghĩa là ma trận bán xác định dương:

\[
v^T\nabla^2 f(x)v\ge0
\quad\text{với mọi }v
\]

Nếu Hessian xác định dương tại mọi điểm trên tập lồi mở, hàm lồi nghiêm ngặt trên tập đó. Đây là điều kiện đủ; tính lồi nghiêm ngặt không bắt buộc Hessian phải xác định dương tại mọi điểm.

### Ví dụ hàm bậc hai

Xét:

\[
f(x)=\frac12x^TQx+b^Tx+c
\]

với \(Q\) đối xứng. Ta có:

\[
\nabla f(x)=Qx+b
\]

và:

\[
\nabla^2 f(x)=Q
\]

Do Hessian không phụ thuộc \(x\):

- Nếu \(Q\succeq0\), \(f\) lồi.
- Nếu \(Q\succ0\), \(f\) lồi nghiêm ngặt và có độ cong dương theo mọi hướng.
- Nếu \(Q\) có cả trị riêng dương và âm, \(f\) không lồi trên toàn không gian.

## 14. Ví dụ kiểm tra Hessian

Xét hàm:

\[
f(x,y)=x^2+2xy+3y^2
\]

Gradient:

\[
\nabla f(x,y)=
\begin{bmatrix}
2x+2y\\
2x+6y
\end{bmatrix}
\]

Hessian:

\[
H=
\begin{bmatrix}
2&2\\
2&6
\end{bmatrix}
\]

Kiểm tra định thức các định thức con chính:

\[
2>0,\qquad
\det(H)=12-4=8>0
\]

Do \(H\) xác định dương, hàm lồi nghiêm ngặt trên \(\mathbb{R}^2\).

Ngược lại, xét:

\[
g(x,y)=x^2-y^2
\]

Hessian:

\[
\nabla^2g=
\begin{bmatrix}
2&0\\
0&-2
\end{bmatrix}
\]

Ma trận này có một trị riêng dương và một trị riêng âm, nên bất định. Hàm không lồi trên \(\mathbb{R}^2\).

## 15. Tập mức dưới và miền trên đồ thị

Với hàm \(f:C\to\mathbb{R}\), tập mức dưới tại ngưỡng \(\alpha\) là:

\[
S_\alpha=\{x\in C:f(x)\le\alpha\}
\]

Nếu \(f\) lồi trên tập lồi \(C\), thì mọi tập mức dưới \(S_\alpha\) đều lồi.

Thật vậy, lấy \(x,y\in S_\alpha\). Với \(\lambda\in[0,1]\), tính lồi cho:

\[
\begin{aligned}
f(\lambda x+(1-\lambda)y)
&\le\lambda f(x)+(1-\lambda)f(y)\\
&\le\lambda\alpha+(1-\lambda)\alpha\\
&=\alpha
\end{aligned}
\]

Do đó tổ hợp lồi thuộc \(S_\alpha\).

### Epigraph

**Epigraph** của hàm \(f\) là tập:

\[
\boxed{
\operatorname{epi}(f)=
\{(x,t):x\in C,\ f(x)\le t\}
}
\]

Hàm \(f\) lồi khi và chỉ khi epigraph của nó là tập lồi, với miền \(C\) lồi.

Tính chất này chuyển một câu hỏi về hình dạng đồ thị hàm thành câu hỏi về tính lồi của một tập trong không gian có thêm một chiều.

## 16. Hàm lồi nghiêm ngặt

Hàm \(f\) được gọi là **lồi nghiêm ngặt** (strictly convex) trên tập lồi \(C\) nếu với mọi \(x\ne y\) và mọi \(\lambda\in(0,1)\):

\[
\boxed{
f(\lambda x+(1-\lambda)y)
<
\lambda f(x)+(1-\lambda)f(y)
}
\]

Khác biệt so với lồi thông thường là dấu bất đẳng thức phải nghiêm khi hai điểm khác nhau và hệ số nằm bên trong khoảng.

Ví dụ:

- \(f(x)=x^2\) lồi nghiêm ngặt trên \(\mathbb{R}\).
- \(f(x)=|x|\) lồi nhưng không lồi nghiêm ngặt, vì trên đoạn \([0,\infty)\) hàm là tuyến tính.
- Hàm affine vừa lồi vừa lõm, nhưng không lồi nghiêm ngặt trên miền có nhiều hơn một điểm.

Nếu một hàm lồi nghiêm ngặt đạt cực tiểu trên tập lồi, điểm cực tiểu đó là duy nhất.

## 17. Hàm lồi mạnh

Một hàm khả vi \(f\) được gọi là **lồi mạnh** với hằng số \(\mu>0\) trên tập lồi \(C\) nếu:

\[
\boxed{
f(y)\ge f(x)+\nabla f(x)^T(y-x)
+\frac{\mu}{2}\|y-x\|_2^2
}
\]

với mọi \(x,y\in C\).

Số hạng bình phương khoảng cách bổ sung một mức cong tối thiểu. Lồi mạnh kéo theo lồi nghiêm ngặt và lồi thông thường.

Nếu \(f\) thuộc lớp \(C^2\) trên tập lồi mở, điều kiện tương đương là:

\[
\nabla^2 f(x)\succeq\mu I
\]

với mọi \(x\in C\).

Ví dụ:

\[
f(x)=\frac12x^TQx
\]

lồi mạnh nếu \(Q\succeq\mu I\) với \(\mu>0\). Hằng số lồi mạnh có thể chọn bằng trị riêng nhỏ nhất của \(Q\), nếu trị riêng đó dương.

Lồi mạnh thường giúp chứng minh nghiệm tối ưu duy nhất và đánh giá tốc độ hội tụ của các thuật toán tối ưu.

## 18. Vì sao tối ưu hóa lồi quan trọng?

Một bài toán tối ưu có dạng:

\[
\min_{x\in C} f(x)
\]

trong đó \(C\) là miền khả thi và \(f\) là hàm mục tiêu.

Nếu \(C\) lồi và \(f\) lồi trên \(C\), bài toán là một bài toán tối ưu lồi. Cấu trúc này mang lại kết quả quan trọng:

**Mọi cực tiểu địa phương đều là cực tiểu toàn cục.**

Nếu \(x^*\) là cực tiểu địa phương của hàm lồi trên tập lồi, nhưng không phải cực tiểu toàn cục, sẽ tồn tại \(y\in C\) có \(f(y)<f(x^*)\). Trên đoạn nối \(x^*\) và \(y\), các điểm đủ gần \(x^*\) có dạng:

\[
z_\lambda=(1-\lambda)x^*+\lambda y
\]

với \(\lambda>0\) nhỏ. Theo tính lồi:

\[
f(z_\lambda)
\le(1-\lambda)f(x^*)+\lambda f(y)
<f(x^*)
\]

Điều này mâu thuẫn với tính cực tiểu địa phương của \(x^*\). Vậy \(x^*\) phải là cực tiểu toàn cục.

Nếu \(f\) lồi nghiêm ngặt trên \(C\), cực tiểu toàn cục nếu tồn tại là duy nhất.

Lưu ý: tính lồi không tự bảo đảm nghiệm tối ưu tồn tại. Ví dụ hàm \(f(x)=e^x\) lồi trên \(\mathbb{R}\), nhưng không đạt giá trị nhỏ nhất trên \(\mathbb{R}\); infimum bằng 0 chỉ đạt khi \(x\to-\infty\). Điều kiện compact của miền và tính liên tục là một điều kiện đủ thường dùng để bảo đảm tồn tại nghiệm.

## 19. Miền khả thi lồi trong quy hoạch tuyến tính

Một bài toán quy hoạch tuyến tính có dạng:

\[
\min_x c^Tx
\]

với ràng buộc:

\[
Ax\le b,\qquad Ex=d
\]

Miền khả thi là giao của các nửa không gian và các tập affine, do đó lồi.

Hàm mục tiêu \(c^Tx\) là affine, nên vừa lồi vừa lõm. Vì vậy đây là một bài toán tối ưu lồi.

### Ví dụ

Xét:

\[
\min_{x,y} 2x+y
\]

với:

\[
x\ge0,\quad y\ge0,\quad x+y\ge3
\]

Miền khả thi là giao của ba nửa mặt phẳng đóng nên lồi. Hàm mục tiêu tuyến tính. Ta có thể tìm điểm tối ưu trên biên của miền, cụ thể tại một điểm mà \(x+y=3\) và chi phí nhỏ nhất.

Với ràng buộc trên, \(2x+y=2x+(3-x)=3+x\) khi \(0\le x\le3\), nên giá trị nhỏ nhất đạt tại \(x=0,y=3\), bằng 3.

Ví dụ này minh họa rằng cấu trúc lồi của miền và hàm mục tiêu giúp phân tích bài toán bằng hình học và đại số.

## 20. Ràng buộc lồi và hàm lồi

Một bài toán tối ưu lồi thường được biểu diễn:

\[
\begin{aligned}
\min_x\quad &f_0(x)\\
\text{subject to}\quad
&f_i(x)\le0,\quad i=1,\ldots,m\\
&Ax=b
\end{aligned}
\]

Trong đó:

- \(f_0\) là hàm lồi.
- Mỗi \(f_i\) là hàm lồi.
- \(Ax=b\) là ràng buộc affine.

Miền khả thi là giao của các tập mức dưới \(\{x:f_i(x)\le0\}\) và tập affine \(\{x:Ax=b\}\), nên là tập lồi.

Không phải mọi cách viết ràng buộc phi tuyến đều tạo ra miền lồi. Cần kiểm tra tập nghiệm của ràng buộc, không chỉ nhìn công thức có vẻ đơn giản.

## 21. Ví dụ hàm lồi trong khoa học máy tính

### Bình phương sai số

Hàm mất mát bình phương:

\[
L(w)=\frac12\|Xw-y\|_2^2
\]

là hàm lồi theo vector tham số \(w\). Hessian:

\[
\nabla^2L(w)=X^TX
\]

Với mọi vector \(v\):

\[
v^TX^TXv=\|Xv\|_2^2\ge0
\]

nên Hessian bán xác định dương. Nếu \(X\) có hạng cột đầy đủ, \(X^TX\) xác định dương và hàm lồi nghiêm ngặt.

### Regularization bình phương

Thêm thành phần:

\[
\frac{\lambda}{2}\|w\|_2^2,\qquad\lambda>0
\]

làm Hessian thành:

\[
X^TX+\lambda I\succ0
\]

Do đó hàm mục tiêu trở thành lồi mạnh và có nghiệm tối ưu duy nhất khi miền không rỗng, đóng và các điều kiện tồn tại phù hợp.

### Hàm mất mát hinge

Hàm hinge cho phân loại nhị phân:

\[
\ell(w;x,y)=\max(0,1-yw^Tx)
\]

là hàm lồi theo \(w\), vì nó là giá trị lớn nhất của hai hàm affine \(0\) và \(1-yw^Tx\). Hàm không khả vi tại điểm hai nhánh bằng nhau, nhưng vẫn lồi.

Điều này cho thấy hàm lồi không nhất thiết phải khả vi ở mọi điểm.

## 22. Lồi và lõm

Hàm \(f\) được gọi là **lõm** (concave) nếu \(-f\) là hàm lồi. Tương đương:

\[
f(\lambda x+(1-\lambda)y)
\ge\lambda f(x)+(1-\lambda)f(y)
\]

Nếu \(f\) lồi thì \(-f\) lõm, và ngược lại.

Một bài toán cực đại hóa hàm lõm trên miền lồi có cấu trúc tương ứng với bài toán cực tiểu hóa hàm lồi:

\[
\max_{x\in C} f(x)
\quad\Longleftrightarrow\quad
\min_{x\in C} -f(x)
\]

Tính lồi và lõm giúp chọn cách viết bài toán sao cho các bảo đảm tối ưu hóa được áp dụng.

## 23. Kiểm tra tính lồi: quy trình thực hành

Khi cần xác định một tập hoặc hàm có lồi hay không, có thể làm theo các bước:

1. **Xác định miền:** ghi rõ tập đang xét và không gian chứa nó.
2. **Kiểm tra tập lồi:** lấy hai điểm tùy ý và xét tổ hợp \(\lambda x+(1-\lambda)y\).
3. **Với tập được mô tả bằng bất đẳng thức:** tìm xem đó có phải nửa không gian, tập mức dưới của hàm lồi hoặc giao các tập lồi không.
4. **Với hàm một biến hai lần khả vi:** tính \(f''\) và kiểm tra dấu trên toàn miền.
5. **Với hàm nhiều biến hai lần khả vi:** tính Hessian và kiểm tra tính bán xác định dương tại mọi điểm.
6. **Với hàm chỉ khả vi một lần:** thử bất đẳng thức tiếp tuyến bậc nhất.
7. **Với hàm không khả vi:** dùng trực tiếp định nghĩa, Jensen hoặc các phép dựng bảo toàn tính lồi.
8. **Nếu muốn bác bỏ tính lồi:** tìm hai điểm và một hệ số \(\lambda\in[0,1]\) vi phạm bất đẳng thức.
9. **Khi xây dựng bài toán tối ưu:** kiểm tra cả hàm mục tiêu lẫn miền khả thi.
10. **Phân biệt tính lồi với sự tồn tại nghiệm:** bài toán lồi có thể không đạt cực tiểu nếu miền hoặc hàm không đáp ứng điều kiện tồn tại.

## 24. Những lỗi thường gặp

- **Chỉ kiểm tra hai đầu mút:** tập lồi phải chứa toàn bộ đoạn nối hai điểm bất kỳ.
- **Dùng hệ số âm trong tổ hợp lồi:** hệ số phải không âm và tổng bằng 1.
- **Cho rằng tập bị chặn mới lồi:** tính lồi không yêu cầu bị chặn.
- **Cho rằng hợp của tập lồi luôn lồi:** giao bảo toàn tính lồi, hợp thì không nói chung.
- **Cho rằng hàm lồi phải có đạo hàm:** hàm trị tuyệt đối và hinge là các ví dụ lồi nhưng không khả vi tại mọi điểm.
- **Kiểm tra Hessian tại một điểm:** muốn chứng minh hàm lồi trên miền, phải kiểm tra Hessian bán xác định dương trên toàn miền theo giả thiết áp dụng.
- **Nhầm Hessian bán xác định dương với xác định dương:** bán xác định dương đủ cho lồi; xác định dương là điều kiện mạnh hơn.
- **Cho rằng \(f''(x)\ge0\) tại một vài điểm là đủ:** phải đúng trên toàn khoảng đang xét.
- **Nhầm lồi nghiêm ngặt với lồi mạnh:** lồi mạnh có cận độ cong dương định lượng; lồi nghiêm ngặt không nhất thiết có một hằng số mạnh dương toàn cục.
- **Cho rằng bài toán lồi luôn có nghiệm:** tính lồi bảo đảm cấu trúc cực tiểu địa phương/toàn cục, nhưng nghiệm có thể không đạt được.
- **Cho rằng mọi điểm dừng là nghiệm tối ưu nếu hàm không lồi:** kết luận mạnh về cực tiểu toàn cục dựa trên tính lồi của bài toán.
- **Bỏ qua miền xác định:** hàm lồi phải được xét trên một miền lồi; công thức hàm không tách rời miền của nó.

## 25. Tự kiểm tra

**Bài 1.** Định nghĩa tập lồi.

Tập \(C\) lồi nếu với mọi \(x,y\in C\) và \(\lambda\in[0,1]\), điểm \(\lambda x+(1-\lambda)y\) cũng thuộc \(C\).

**Bài 2.** Các hệ số nào tạo thành tổ hợp lồi?

Các hệ số phải không âm và tổng bằng 1.

**Bài 3.** Bao lồi của hai điểm phân biệt là gì?

Đó là đoạn thẳng đóng nối hai điểm.

**Bài 4.** Giao của hai tập lồi có lồi không?

Có. Đoạn nối hai điểm thuộc giao sẽ nằm trong từng tập thành phần, nên nằm trong giao.

**Bài 5.** Phát biểu định nghĩa hàm lồi.

\[
f(\lambda x+(1-\lambda)y)
\le\lambda f(x)+(1-\lambda)f(y)
\]

với \(x,y\) trong miền lồi và \(\lambda\in[0,1]\).

**Bài 6.** Nếu \(f''(x)\ge0\) trên một khoảng, ta có thể kết luận gì khi \(f\) khả vi hai lần?

Hàm \(f\) lồi trên khoảng đó.

**Bài 7.** Với hàm nhiều biến \(C^2\), điều kiện Hessian nào bảo đảm tính lồi?

Hessian phải bán xác định dương tại mọi điểm trong miền lồi đang xét.

**Bài 8.** Vì sao mọi cực tiểu địa phương của hàm lồi trên miền lồi là cực tiểu toàn cục?

Nếu có một điểm khác cho giá trị nhỏ hơn, đoạn nối hai điểm thuộc miền và tính lồi sẽ tạo ra các điểm gần cực tiểu địa phương có giá trị thấp hơn, gây mâu thuẫn.

**Bài 9.** Hàm lồi nghiêm ngặt có hệ quả gì đối với nghiệm cực tiểu?

Nếu cực tiểu toàn cục tồn tại trên miền lồi, nó là duy nhất.

**Bài 10.** Ma trận \(Q\) trong hàm bậc hai \(f(x)=\frac12x^TQx+b^Tx+c\) cần thỏa điều kiện gì để hàm lồi?

Có thể lấy \(Q\) đối xứng và bán xác định dương. Khi \(Q\) xác định dương, hàm lồi nghiêm ngặt.

Tập lồi là miền chứa mọi đoạn nối hai điểm của nó; tổ hợp lồi tạo ra các điểm nằm giữa nhiều điểm; bao lồi là tập lồi nhỏ nhất chứa một tập cho trước. Hàm lồi thỏa bất đẳng thức Jensen và có thể được nhận diện bằng điều kiện đạo hàm hoặc Hessian khi đủ trơn. Khi hàm mục tiêu và miền khả thi đều lồi, mọi cực tiểu địa phương là cực tiểu toàn cục; lồi nghiêm ngặt còn bảo đảm nghiệm tối ưu duy nhất nếu nghiệm tồn tại. Đây là lý do các khái niệm lồi giữ vai trò trung tâm trong tối ưu hóa, học máy và phân tích thuật toán.