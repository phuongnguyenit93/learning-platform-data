# Tích vô hướng, độ dài và góc

Vectơ biểu diễn một đại lượng có nhiều thành phần, chẳng hạn vị trí, vận tốc, màu sắc hoặc đặc trưng của một mẫu dữ liệu. Để so sánh hai vectơ, ta cần biết chúng cùng hướng đến mức nào, có vuông góc hay không và mỗi vectơ dài bao nhiêu. **Tích vô hướng** kết nối ba câu hỏi đó: từ tích vô hướng ta tính được độ dài, góc giữa hai vectơ và điều kiện trực giao.

Bài học này thuộc module **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS**, xây dựng nền tảng toán học cho khoa học máy tính qua logic, tập hợp, quan hệ, hàm, chứng minh, quy nạp và toán rời rạc. Tích vô hướng và độ dài vectơ xuất hiện trong hình học tính toán, đồ họa, xử lý tín hiệu, tìm kiếm tương đồng và học máy.

## 1. Vectơ trong không gian tọa độ

Một vectơ trong không gian \(n\) chiều \(\mathbb R^n\) có thể viết:

\[
\mathbf a=(a_1,a_2,\ldots,a_n),
\]

trong đó \(a_i\) là tọa độ thứ \(i\). Ta cũng có thể biểu diễn vectơ dưới dạng cột:

\[
\mathbf a=
\begin{bmatrix}
a_1\\a_2\\\vdots\\a_n
\end{bmatrix}.
\]

Hai vectơ chỉ có thể cộng hoặc lấy tích vô hướng theo cách thông thường khi chúng có cùng số chiều.

### Cộng vectơ và nhân với số

Với:

\[
\mathbf a=(a_1,\ldots,a_n),\qquad
\mathbf b=(b_1,\ldots,b_n),
\]

ta định nghĩa:

\[
\mathbf a+\mathbf b
=(a_1+b_1,\ldots,a_n+b_n)
\]

và với số thực \(c\):

\[
c\mathbf a=(ca_1,\ldots,ca_n).
\]

Ví dụ:

\[
(1,2,3)+(4,-1,2)=(5,1,5).
\]

Các phép toán này tạo nền tảng để định nghĩa tích vô hướng và độ dài.

## 2. Định nghĩa tích vô hướng

Với hai vectơ trong \(\mathbb R^n\):

\[
\mathbf a=(a_1,\ldots,a_n),\qquad
\mathbf b=(b_1,\ldots,b_n),
\]

**tích vô hướng** (dot product hoặc Euclidean inner product) là số thực:

\[
\boxed{
\mathbf a\cdot\mathbf b
=\sum_{i=1}^{n}a_ib_i
=a_1b_1+\cdots+a_nb_n.
}
\]

Kết quả của tích vô hướng là một số, không phải một vectơ.

### Ví dụ tính trực tiếp

Cho:

\[
\mathbf a=(1,2,2),\qquad
\mathbf b=(2,0,1).
\]

Khi đó:

\[
\begin{aligned}
\mathbf a\cdot\mathbf b
&=1\cdot2+2\cdot0+2\cdot1\\
&=2+0+2\\
&=4.
\end{aligned}
\]

### Biểu diễn bằng ma trận

Nếu xem \(\mathbf a,\mathbf b\) là vectơ cột, tích vô hướng có thể viết:

\[
\boxed{\mathbf a\cdot\mathbf b=\mathbf a^T\mathbf b.}
\]

Trong đó \(\mathbf a^T\) là chuyển vị của \(\mathbf a\), biến vectơ cột thành vectơ hàng. Phép nhân ma trận này cho ra ma trận \(1\times1\), tương ứng với một số thực.

Ví dụ:

\[
\begin{bmatrix}1&2&2\end{bmatrix}
\begin{bmatrix}2\\0\\1\end{bmatrix}
=4.
\]

## 3. Các tính chất đại số của tích vô hướng

Với các vectơ \(\mathbf a,\mathbf b,\mathbf c\) cùng thuộc \(\mathbb R^n\), và số thực \(r,s\), tích vô hướng Euclid có các tính chất:

### Tính đối xứng

\[
\boxed{\mathbf a\cdot\mathbf b=\mathbf b\cdot\mathbf a.}
\]

Thứ tự hai vectơ không làm thay đổi kết quả.

### Tính tuyến tính theo từng thành phần

\[
(\mathbf a+\mathbf b)\cdot\mathbf c
=\mathbf a\cdot\mathbf c+\mathbf b\cdot\mathbf c,
\]

\[
\mathbf a\cdot(\mathbf b+\mathbf c)
=\mathbf a\cdot\mathbf b+\mathbf a\cdot\mathbf c.
\]

### Tính tương thích với phép nhân vô hướng

\[
(r\mathbf a)\cdot\mathbf b
=r(\mathbf a\cdot\mathbf b),
\]

\[
\mathbf a\cdot(s\mathbf b)
=s(\mathbf a\cdot\mathbf b).
\]

### Tính xác định dương

\[
\boxed{\mathbf a\cdot\mathbf a\geq0.}
\]

Hơn nữa:

\[
\mathbf a\cdot\mathbf a=0
\iff\mathbf a=\mathbf0.
\]

Tính chất cuối phân biệt tích vô hướng Euclid với một phép nhân tùy ý giữa các tọa độ.

## 4. Độ dài hay chuẩn Euclid của vectơ

Độ dài của vectơ \(\mathbf a\), còn gọi là **chuẩn Euclid** (Euclidean norm), được định nghĩa bằng căn bậc hai của tích vô hướng vectơ với chính nó:

\[
\boxed{
\|\mathbf a\|_2
=\sqrt{\mathbf a\cdot\mathbf a}
=\sqrt{a_1^2+\cdots+a_n^2}.
}
\]

Ký hiệu \(\|\mathbf a\|\) thường được dùng thay cho \(\|\mathbf a\|_2\) khi ngữ cảnh đã rõ.

### Ví dụ

Với \(\mathbf a=(1,2,2)\):

\[
\begin{aligned}
\|\mathbf a\|
&=\sqrt{1^2+2^2+2^2}\\
&=\sqrt{9}=3.
\end{aligned}
\]

Với \(\mathbf b=(2,0,1)\):

\[
\|\mathbf b\|=\sqrt{2^2+0^2+1^2}=\sqrt5.
\]

### Chuẩn của vectơ không

Vectơ không:

\[
\mathbf0=(0,0,\ldots,0)
\]

có độ dài:

\[
\|\mathbf0\|=0.
\]

Mọi vectơ khác vectơ không đều có độ dài dương.

### Vectơ đơn vị

Vectơ có độ dài bằng 1 được gọi là **vectơ đơn vị**. Nếu \(\mathbf a\neq\mathbf0\), vectơ:

\[
\boxed{\widehat{\mathbf a}=\frac{\mathbf a}{\|\mathbf a\|}}
\]

là vectơ đơn vị cùng hướng với \(\mathbf a\).

Ví dụ, với \(\mathbf a=(1,2,2)\) và \(\|\mathbf a\|=3\):

\[
\widehat{\mathbf a}=\left(\frac13,\frac23,\frac23\right).
\]

Ta kiểm tra được độ dài của vectơ này bằng 1.

## 5. Khoảng cách giữa hai điểm hoặc hai vectơ

Khoảng cách Euclid giữa hai vectơ \(\mathbf a\) và \(\mathbf b\) được định nghĩa:

\[
\boxed{d(\mathbf a,\mathbf b)=\|\mathbf a-\mathbf b\|.}
\]

Viết theo tọa độ:

\[
d(\mathbf a,\mathbf b)
=\sqrt{\sum_{i=1}^{n}(a_i-b_i)^2}.
\]

Ví dụ, với \(\mathbf a=(1,2)\), \(\mathbf b=(4,6)\):

\[
d(\mathbf a,\mathbf b)
=\sqrt{(1-4)^2+(2-6)^2}
=\sqrt{9+16}=5.
\]

Khi xem hai vectơ như tọa độ của hai điểm, công thức này chính là khoảng cách đường thẳng ngắn nhất giữa hai điểm trong không gian Euclid.

## 6. Bất đẳng thức Cauchy–Schwarz

Một kết quả nền tảng của tích vô hướng là **bất đẳng thức Cauchy–Schwarz**:

\[
\boxed{
|\mathbf a\cdot\mathbf b|
\leq\|\mathbf a\|\,\|\mathbf b\|.
}
\]

Nó đúng với mọi hai vectơ trong \(\mathbb R^n\).

### Chứng minh

Nếu \(\mathbf b=\mathbf0\), hai vế đều bằng 0 và bất đẳng thức đúng.

Xét \(\mathbf b\neq\mathbf0\). Với mọi số thực \(t\):

\[
\|\mathbf a-t\mathbf b\|^2\geq0.
\]

Khai triển bằng tính chất tích vô hướng:

\[
\begin{aligned}
0
&\leq(\mathbf a-t\mathbf b)\cdot(\mathbf a-t\mathbf b)\\
&=\|\mathbf a\|^2-2t(\mathbf a\cdot\mathbf b)
+t^2\|\mathbf b\|^2.
\end{aligned}
\]

Chọn:

\[
t=\frac{\mathbf a\cdot\mathbf b}{\|\mathbf b\|^2}.
\]

Thay vào biểu thức trên:

\[
0\leq
\|\mathbf a\|^2
-\frac{(\mathbf a\cdot\mathbf b)^2}{\|\mathbf b\|^2}.
\]

Nhân với \(\|\mathbf b\|^2>0\):

\[
(\mathbf a\cdot\mathbf b)^2
\leq\|\mathbf a\|^2\|\mathbf b\|^2.
\]

Lấy căn hai vế không âm:

\[
|\mathbf a\cdot\mathbf b|
\leq\|\mathbf a\|\,\|\mathbf b\|.
\]

Vậy bất đẳng thức được chứng minh.

### Khi nào xảy ra dấu bằng?

Dấu bằng xảy ra khi hai vectơ phụ thuộc tuyến tính, nghĩa là một vectơ là bội vô hướng của vectơ kia. Trường hợp có vectơ không cũng thỏa dấu bằng.

Nếu hai vectơ khác không và cùng phương hoặc ngược phương, ta có:

\[
|\mathbf a\cdot\mathbf b|
=\|\mathbf a\|\,\|\mathbf b\|.
\]

## 7. Góc giữa hai vectơ

Trong hình học Euclid, góc giữa hai vectơ khác không được xác định qua tích vô hướng:

\[
\boxed{
\cos\theta
=\frac{\mathbf a\cdot\mathbf b}
{\|\mathbf a\|\,\|\mathbf b\|}.
}
\]

Do bất đẳng thức Cauchy–Schwarz:

\[
-1\leq
\frac{\mathbf a\cdot\mathbf b}
{\|\mathbf a\|\,\|\mathbf b\|}
\leq1,
\]

nên tồn tại góc \(\theta\in[0,\pi]\) có cosin bằng tỷ số này.

Ta có thể tính góc:

\[
\boxed{
\theta=\arccos\left(
\frac{\mathbf a\cdot\mathbf b}
{\|\mathbf a\|\,\|\mathbf b\|}
\right).
}
\]

Điều kiện: cả hai vectơ phải khác vectơ không, vì không thể chia cho độ dài bằng 0.

### Diễn giải dấu của tích vô hướng

Với hai vectơ khác không:

| Tích vô hướng | Góc | Quan hệ hình học |
|---|---|---|
| \(\mathbf a\cdot\mathbf b>0\) | \(0\leq\theta<90^\circ\) | Góc nhọn |
| \(\mathbf a\cdot\mathbf b=0\) | \(\theta=90^\circ\) | Vuông góc |
| \(\mathbf a\cdot\mathbf b<0\) | \(90^\circ<\theta\leq180^\circ\) | Góc tù |

Nếu hai vectơ cùng hướng, \(\theta=0\) và cosin bằng 1. Nếu chúng ngược hướng, \(\theta=\pi\) và cosin bằng -1.

### Ví dụ tính góc

Cho:

\[
\mathbf a=(1,2,2),\qquad
\mathbf b=(2,0,1).
\]

Ta đã tính:

\[
\mathbf a\cdot\mathbf b=4,\qquad
\|\mathbf a\|=3,\qquad
\|\mathbf b\|=\sqrt5.
\]

Do đó:

\[
\cos\theta=\frac{4}{3\sqrt5}\approx0,5963.
\]

Suy ra:

\[
\theta=\arccos(0,5963)\approx53,4^\circ.
\]

Góc nhọn vì tích vô hướng dương.

## 8. Tính trực giao

Hai vectơ được gọi là **trực giao** (orthogonal) nếu tích vô hướng của chúng bằng 0:

\[
\boxed{\mathbf a\perp\mathbf b
\iff\mathbf a\cdot\mathbf b=0.}
\]

Nếu cả hai vectơ khác không, điều kiện này tương đương góc giữa chúng bằng \(90^\circ\).

### Ví dụ

Cho:

\[
\mathbf a=(1,2,-1),\qquad
\mathbf b=(2,0,2).
\]

Tích vô hướng:

\[
\mathbf a\cdot\mathbf b
=1\cdot2+2\cdot0+(-1)\cdot2
=2-2=0.
\]

Vì vậy hai vectơ trực giao.

### Vectơ không và trực giao

Theo định nghĩa đại số, vectơ không có tích vô hướng bằng 0 với mọi vectơ:

\[
\mathbf0\cdot\mathbf a=0.
\]

Vì vậy, vectơ không trực giao với mọi vectơ theo nghĩa tích vô hướng. Tuy nhiên, không thể nói góc giữa vectơ không và một vectơ khác bằng \(90^\circ\), vì góc của vectơ không không được xác định.

### Tập vectơ trực chuẩn

Một tập vectơ là **trực chuẩn** (orthonormal) nếu:

1. Mỗi vectơ có độ dài bằng 1.
2. Hai vectơ khác nhau trong tập có tích vô hướng bằng 0.

Với các vectơ \(\mathbf q_1,\ldots,\mathbf q_k\):

\[
\mathbf q_i\cdot\mathbf q_j=
\begin{cases}
1,&i=j,\\
0,&i\neq j.
\end{cases}
\]

Các vectơ trực chuẩn giúp biểu diễn tọa độ, phân tích tín hiệu và tính toán ma trận thuận tiện.

## 9. Bất đẳng thức tam giác của độ dài vectơ

Độ dài Euclid thỏa **bất đẳng thức tam giác**:

\[
\boxed{\|\mathbf a+\mathbf b\|
\leq\|\mathbf a\|+\|\mathbf b\|.}
\]

Ý nghĩa hình học: đi trực tiếp từ điểm đầu đến điểm cuối không dài hơn đi qua một điểm trung gian.

### Chứng minh

Bình phương độ dài tổng:

\[
\begin{aligned}
\|\mathbf a+\mathbf b\|^2
&=(\mathbf a+\mathbf b)\cdot(\mathbf a+\mathbf b)\\
&=\|\mathbf a\|^2
+2\mathbf a\cdot\mathbf b
+\|\mathbf b\|^2.
\end{aligned}
\]

Theo Cauchy–Schwarz:

\[
\mathbf a\cdot\mathbf b
\leq|\mathbf a\cdot\mathbf b|
\leq\|\mathbf a\|\,\|\mathbf b\|.
\]

Suy ra:

\[
\begin{aligned}
\|\mathbf a+\mathbf b\|^2
&\leq\|\mathbf a\|^2
+2\|\mathbf a\|\,\|\mathbf b\|
+\|\mathbf b\|^2\\
&=(\|\mathbf a\|+\|\mathbf b\|)^2.
\end{aligned}
\]

Hai vế không âm, nên lấy căn:

\[
\|\mathbf a+\mathbf b\|
\leq\|\mathbf a\|+\|\mathbf b\|.
\]

## 10. Hình chiếu của một vectơ lên vectơ khác

Tích vô hướng cho phép tách một vectơ thành thành phần song song và vuông góc với một hướng đã chọn.

Với \(\mathbf b\neq\mathbf0\), **hình chiếu vectơ** của \(\mathbf a\) lên hướng \(\mathbf b\) là:

\[
\boxed{
\operatorname{proj}_{\mathbf b}\mathbf a
=\frac{\mathbf a\cdot\mathbf b}
{\mathbf b\cdot\mathbf b}\mathbf b.
}
\]

Hình chiếu là vectơ cùng phương với \(\mathbf b\). Phần còn lại:

\[
\mathbf r=\mathbf a-\operatorname{proj}_{\mathbf b}\mathbf a
\]

trực giao với \(\mathbf b\).

### Ví dụ

Cho \(\mathbf a=(3,2)\), \(\mathbf b=(1,0)\). Khi đó:

\[
\mathbf a\cdot\mathbf b=3,\qquad
\mathbf b\cdot\mathbf b=1.
\]

Vì vậy:

\[
\operatorname{proj}_{\mathbf b}\mathbf a=(3,0).
\]

Thành phần vuông góc:

\[
\mathbf r=(3,2)-(3,0)=(0,2).
\]

Ta kiểm tra:

\[
\mathbf r\cdot\mathbf b=(0,2)\cdot(1,0)=0.
\]

## 11. Cosine similarity

Trong xử lý dữ liệu, người ta thường muốn so sánh hướng của hai vectơ mà ít phụ thuộc vào độ lớn. **Độ tương đồng cosine** (cosine similarity) chính là cosin của góc giữa hai vectơ khác không:

\[
\boxed{
\operatorname{cosSim}(\mathbf a,\mathbf b)
=\frac{\mathbf a\cdot\mathbf b}
{\|\mathbf a\|\,\|\mathbf b\|}.
}
\]

Giá trị thuộc đoạn \([-1,1]\):

- Gần 1: hai vectơ cùng hướng.
- Gần 0: hai vectơ gần vuông góc.
- Gần -1: hai vectơ gần ngược hướng.

Với các đặc trưng không âm, chẳng hạn tần suất từ, cosine similarity thường nằm trong \([0,1]\).

### Ví dụ

Cho hai vectơ:

\[
\mathbf a=(1,1,0),\qquad
\mathbf b=(2,2,0).
\]

Ta có:

\[
\mathbf a\cdot\mathbf b=4,\quad
\|\mathbf a\|=\sqrt2,\quad
\|\mathbf b\|=2\sqrt2.
\]

Do đó:

\[
\operatorname{cosSim}(\mathbf a,\mathbf b)
=\frac4{4}=1.
\]

Hai vectơ có độ dài khác nhau nhưng cùng hướng, nên độ tương đồng cosine bằng 1.

### So sánh với khoảng cách Euclid

Khoảng cách Euclid xét cả hướng và độ lớn:

\[
d(\mathbf a,\mathbf b)=\|\mathbf a-\mathbf b\|.
\]

Cosine similarity tập trung vào hướng. Ví dụ \((1,1)\) và \((100,100)\) có cosine similarity bằng 1 nhưng khoảng cách Euclid lớn.

Vì vậy, chọn đại lượng nào phụ thuộc câu hỏi:

- Nếu độ lớn có ý nghĩa, khoảng cách Euclid có thể phù hợp.
- Nếu chỉ quan tâm hướng hoặc mẫu tỷ lệ giữa các thành phần, cosine similarity có thể phù hợp.

Cosine similarity không xác định nếu một trong hai vectơ là vectơ không.

## 12. Ứng dụng của tích vô hướng

### Vật lý: công của lực

Nếu lực \(\mathbf F\) làm vật dịch chuyển một đoạn \(\mathbf d\), công cơ học trong trường hợp lực không đổi là:

\[
\boxed{W=\mathbf F\cdot\mathbf d
=\|\mathbf F\|\,\|\mathbf d\|\cos\theta.}
\]

Chỉ thành phần lực theo hướng dịch chuyển tạo công. Thành phần vuông góc với dịch chuyển không đóng góp vào công.

### Đồ họa máy tính

Tích vô hướng giữa vectơ pháp tuyến bề mặt và hướng chiếu sáng giúp tính mức độ bề mặt hướng về nguồn sáng. Với các vectơ đơn vị, thành phần cosin cho biết cường độ chiếu sáng hình học trong mô hình đơn giản.

### Tìm kiếm và hệ thống gợi ý

Một văn bản hoặc người dùng có thể được biểu diễn bằng vectơ đặc trưng. Cosine similarity giúp so sánh hai biểu diễn dựa trên hướng, thường dùng trong tìm kiếm ngữ nghĩa, truy xuất tài liệu và gợi ý.

### Học máy

Trong mô hình tuyến tính, biểu thức:

\[
\mathbf w\cdot\mathbf x+b
\]

được dùng để tính điểm từ vectơ đặc trưng \(\mathbf x\), trọng số \(\mathbf w\) và hệ số dịch \(b\). Tích vô hướng đo tổng có trọng số của các đặc trưng.

### Kiểm tra trực giao trong tính toán

Trong các thuật toán số, trực giao giúp phân tích thành phần độc lập theo các hướng hình học. Các phương pháp như Gram–Schmidt tạo ra hệ vectơ trực chuẩn từ những vectơ độc lập tuyến tính.

## 13. Tính toán bằng Python

Đoạn mã sau tính tích vô hướng, độ dài và góc giữa hai vectơ. Nó kiểm tra số chiều bằng nhau và từ chối tính góc nếu có vectơ không.

~~~python
import math

def dot(a, b):
    if len(a) != len(b):
        raise ValueError("Vectors must have the same dimension")
    return sum(x * y for x, y in zip(a, b))

def norm(a):
    return math.sqrt(dot(a, a))

def angle_radians(a, b):
    norm_a = norm(a)
    norm_b = norm(b)
    if norm_a == 0 or norm_b == 0:
        raise ValueError("Angle is undefined for the zero vector")

    cosine = dot(a, b) / (norm_a * norm_b)
    # Clamp small floating-point overshoots into [-1, 1].
    cosine = max(-1.0, min(1.0, cosine))
    return math.acos(cosine)

a = [1, 2, 2]
b = [2, 0, 1]

print(dot(a, b))                    # 4
print(norm(a))                      # 3.0
print(norm(b))                      # approximately 2.236
print(math.degrees(angle_radians(a, b)))  # approximately 53.4
~~~

Nếu mỗi vectơ có \(n\) tọa độ, các phép tính trên cần \(O(n)\) thời gian. Bộ nhớ phụ là \(O(1)\), không tính vùng nhớ của hai vectơ đầu vào.

Việc chặn giá trị cosine vào đoạn \([-1,1]\) xử lý sai số làm tròn dấu phẩy động. Theo toán học chính xác, bất đẳng thức Cauchy–Schwarz đã bảo đảm tỷ số nằm trong đoạn này.

## 14. Những lỗi thường gặp

- **Nhầm tích vô hướng với tích có hướng:** tích vô hướng cho một số; tích có hướng trong \(\mathbb R^3\) cho một vectơ.
- **Nhân sai tọa độ:** phải nhân các tọa độ tương ứng rồi cộng tất cả tích.
- **Cộng vectơ khác số chiều:** phép cộng và tích vô hướng chuẩn yêu cầu hai vectơ cùng số chiều.
- **Quên căn khi tính độ dài:** \(\mathbf a\cdot\mathbf a\) là bình phương độ dài; độ dài là căn bậc hai.
- **Bỏ dấu giá trị tuyệt đối trong Cauchy–Schwarz:** dạng đầy đủ là \(|\mathbf a\cdot\mathbf b|\leq\|\mathbf a\|\|\mathbf b\|\).
- **Tính góc với vectơ không:** công thức góc không xác định nếu một vectơ có độ dài bằng 0.
- **Cho rằng tích vô hướng bằng 0 luôn tạo góc 90 độ:** điều này chỉ đúng khi cả hai vectơ khác không.
- **Cho rằng tích vô hướng dương nghĩa là cùng hướng:** nó chỉ cho biết góc nhọn; hai vectơ cùng hướng hoàn toàn khi góc bằng 0.
- **Bỏ chuẩn hóa khi tính cosine similarity:** cần chia tích vô hướng cho tích độ dài.
- **Nhầm cosine similarity với khoảng cách:** cosine đo hướng, khoảng cách Euclid còn phụ thuộc độ lớn.
- **Không xét sai số số thực:** khi dùng hàm arccos trong chương trình, nên chặn giá trị cosine vào \([-1,1]\) để tránh lỗi làm tròn.

## 15. Bài tập tự kiểm tra

**Bài 1.** Tính tích vô hướng của \(\mathbf a=(2,-1,3)\) và \(\mathbf b=(1,4,2)\).

**Bài 2.** Tính độ dài của vectơ \(\mathbf u=(3,4)\).

**Bài 3.** Chuẩn hóa vectơ \(\mathbf v=(2,0,-2)\) thành vectơ đơn vị cùng hướng.

**Bài 4.** Hai vectơ \(\mathbf a=(1,2)\) và \(\mathbf b=(2,-1)\) có trực giao không?

**Bài 5.** Tính cosin góc giữa \(\mathbf a=(1,0)\) và \(\mathbf b=(1,1)\).

**Bài 6.** Hai vectơ khác không có tích vô hướng âm. Góc giữa chúng là góc nhọn, vuông hay tù?

**Bài 7.** Cho \(\mathbf a=(3,2)\), \(\mathbf b=(1,0)\). Tìm hình chiếu của \(\mathbf a\) lên \(\mathbf b\).

**Bài 8.** Tính cosine similarity giữa \(\mathbf a=(1,1)\) và \(\mathbf b=(5,5)\).

**Bài 9.** Nêu bất đẳng thức Cauchy–Schwarz và điều kiện xảy ra dấu bằng.

**Bài 10.** Vì sao không xác định góc giữa vectơ không và một vectơ bất kỳ?

### Đáp án gợi ý

1. \(\mathbf a\cdot\mathbf b=2\cdot1+(-1)\cdot4+3\cdot2=4\).
2. \(\|\mathbf u\|=\sqrt{3^2+4^2}=5\).
3. \(\|\mathbf v\|=\sqrt8=2\sqrt2\), nên \(\widehat{\mathbf v}=(1/\sqrt2,0,-1/\sqrt2)\).
4. Có. \(\mathbf a\cdot\mathbf b=1\cdot2+2\cdot(-1)=0\).
5. \(\cos\theta=(1)/(1\cdot\sqrt2)=1/\sqrt2\), nên \(\theta=45^\circ\).
6. Góc tù, vì cosin góc bằng tích vô hướng chia cho hai độ dài dương nên có giá trị âm.
7. \(\operatorname{proj}_{\mathbf b}\mathbf a=((3,2)\cdot(1,0))/1\cdot(1,0)=(3,0)\).
8. Cosine similarity bằng \(1\), vì hai vectơ cùng hướng.
9. \(|\mathbf a\cdot\mathbf b|\leq\|\mathbf a\|\|\mathbf b\|\). Dấu bằng khi hai vectơ phụ thuộc tuyến tính, kể cả trường hợp có vectơ không.
10. Công thức góc chia cho tích hai độ dài; độ dài vectơ không bằng 0 làm mẫu số bằng 0. Về hình học, vectơ không không có hướng.

## Kết luận

Tích vô hướng của hai vectơ Euclid là tổng các tích tọa độ tương ứng. Tích vô hướng với chính nó cho bình phương độ dài; tích vô hướng giữa hai vectơ khác không xác định cosin góc giữa chúng. Bất đẳng thức Cauchy–Schwarz bảo đảm cosin nằm trong đoạn \([-1,1]\), còn tích vô hướng bằng 0 biểu thị tính trực giao. Các khái niệm này dẫn đến khoảng cách Euclid, hình chiếu và cosine similarity, đồng thời là công cụ nền tảng trong đồ họa, vật lý, tìm kiếm và học máy. Khi tính toán, cần chú ý số chiều, chuẩn hóa và trường hợp vectơ không.
