# Điều kiện có nghiệm, vô nghiệm và nghiệm duy nhất

Một hệ phương trình tuyến tính có thể có đúng một nghiệm, vô số nghiệm hoặc không có nghiệm. Việc đếm số phương trình và số ẩn chưa đủ để kết luận hệ thuộc trường hợp nào. Ta cần xét quan hệ tuyến tính giữa các hàng của ma trận hệ số và cột hằng số.

Công cụ trung tâm là **hạng ma trận** (rank) và định lý Rouché–Capelli. Với hệ \(A\mathbf{x}=\mathbf{b}\), định lý cho biết hệ có nghiệm khi hạng của ma trận hệ số bằng hạng của ma trận mở rộng. Nếu hệ có nghiệm, so sánh hạng đó với số ẩn sẽ cho biết nghiệm là duy nhất hay có vô số nghiệm.

Chủ đề này thuộc chương Ma trận và hệ tuyến tính của COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS. Nó giúp người học chuyển một hệ phương trình thành mô hình ma trận, dùng khử Gauss để xác định cấu trúc nghiệm, rồi diễn giải kết quả trong các bài toán như cân bằng luồng, phân bổ tài nguyên, khôi phục dữ liệu và giải mô hình tuyến tính.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Viết hệ phương trình tuyến tính dưới dạng \(A\mathbf{x}=\mathbf{b}\).
- Xác định ma trận hệ số và ma trận mở rộng.
- Giải thích hạng ma trận bằng số pivot hoặc số hàng khác 0 trong dạng bậc thang.
- Phát biểu và áp dụng định lý Rouché–Capelli.
- Phân biệt hệ vô nghiệm, có nghiệm duy nhất và có vô số nghiệm.
- Dùng khử Gauss để tìm nghiệm và nhận diện ẩn tự do.
- Giải thích số bậc tự do của tập nghiệm qua \(n-\operatorname{rank}(A)\).
- Phân tích riêng hệ thuần nhất và hệ vuông qua định thức.
- Nhận biết ý nghĩa hình học của ba trường hợp nghiệm.

## 1. Biểu diễn hệ tuyến tính bằng ma trận

Một hệ m phương trình tuyến tính với n ẩn \(x_1,\ldots,x_n\) có dạng:

\[
\begin{cases}
a_{11}x_1+a_{12}x_2+\cdots+a_{1n}x_n=b_1\\
a_{21}x_1+a_{22}x_2+\cdots+a_{2n}x_n=b_2\\
\vdots\\
a_{m1}x_1+a_{m2}x_2+\cdots+a_{mn}x_n=b_m
\end{cases}
\]

Ta gom hệ số thành ma trận:

\[
A=
\begin{bmatrix}
a_{11}&a_{12}&\cdots&a_{1n}\\
a_{21}&a_{22}&\cdots&a_{2n}\\
\vdots&\vdots&\ddots&\vdots\\
a_{m1}&a_{m2}&\cdots&a_{mn}
\end{bmatrix}
\]

Vector ẩn:

\[
\mathbf{x}=
\begin{bmatrix}
x_1\\x_2\\\vdots\\x_n
\end{bmatrix}
\]

Vector hằng số:

\[
\mathbf{b}=
\begin{bmatrix}
b_1\\b_2\\\vdots\\b_m
\end{bmatrix}
\]

Khi đó toàn bộ hệ được viết gọn:

\[
\boxed{A\mathbf{x}=\mathbf{b}}
\]

### 1.1. Ma trận hệ số và ma trận mở rộng

Ma trận A chỉ chứa các hệ số của ẩn. **Ma trận mở rộng** được tạo bằng cách ghép cột hằng số \(\mathbf b\) vào bên phải A:

\[
[A\mid\mathbf b]
\]

Ví dụ hệ:

\[
\begin{cases}
2x+y=5\\
x-y=1
\end{cases}
\]

có:

\[
A=\begin{bmatrix}2&1\\1&-1\end{bmatrix},
\qquad
\mathbf b=\begin{bmatrix}5\\1\end{bmatrix}
\]

và ma trận mở rộng:

\[
[A\mid\mathbf b]
=
\left[
\begin{array}{cc|c}
2&1&5\\
1&-1&1
\end{array}
\right]
\]

Cột hằng số rất quan trọng: hai hệ có cùng ma trận hệ số nhưng cột hằng số khác nhau có thể có cấu trúc nghiệm khác nhau.

### 1.2. Hệ thuần nhất và không thuần nhất

Hệ có dạng:

\[
A\mathbf x=\mathbf 0
\]

được gọi là **hệ thuần nhất**. Hệ có \(\mathbf b\ne\mathbf0\) được gọi là không thuần nhất.

Hệ thuần nhất luôn có ít nhất nghiệm:

\[
\mathbf x=\mathbf0
\]

Nghiệm này gọi là nghiệm tầm thường. Hệ không thuần nhất có thể vô nghiệm, có nghiệm duy nhất hoặc có vô số nghiệm.

## 2. Hạng của ma trận

### 2.1. Định nghĩa trực giác

Hạng của ma trận A, ký hiệu \(\operatorname{rank}(A)\), là số hàng hoặc số cột độc lập tuyến tính tối đa của A. Hai cách đếm cho cùng một kết quả.

Hạng đo số lượng ràng buộc tuyến tính độc lập mà các hàng của ma trận biểu diễn. Những hàng là tổ hợp tuyến tính của các hàng khác không làm tăng hạng.

Ví dụ:

\[
A=
\begin{bmatrix}
1&2\\
2&4
\end{bmatrix}
\]

Hàng thứ hai bằng hai lần hàng thứ nhất. Chỉ có một hàng độc lập tuyến tính, nên:

\[
\operatorname{rank}(A)=1
\]

Ngược lại:

\[
B=
\begin{bmatrix}
1&2\\
3&1
\end{bmatrix}
\]

có hai hàng độc lập tuyến tính, nên \(\operatorname{rank}(B)=2\).

### 2.2. Hạng qua khử Gauss

Ta có thể dùng các phép biến đổi sơ cấp trên hàng để đưa ma trận về dạng bậc thang:

1. Đổi chỗ hai hàng.
2. Nhân một hàng với một số khác 0.
3. Cộng vào một hàng một bội của hàng khác.

Các phép biến đổi này không làm thay đổi hạng. Trong dạng bậc thang, hạng bằng số pivot, cũng bằng số hàng khác 0.

Ví dụ:

\[
\begin{bmatrix}
1&2&3\\
2&4&6\\
1&1&0
\end{bmatrix}
\xrightarrow{R_2-2R_1,\ R_3-R_1}
\begin{bmatrix}
1&2&3\\
0&0&0\\
0&-1&-3
\end{bmatrix}
\]

Sau khi sắp xếp các hàng khác 0 lên trên, có hai hàng khác 0, nên hạng bằng 2.

### 2.3. Các giới hạn của hạng

Với ma trận A có m hàng và n cột:

\[
\boxed{0\leq\operatorname{rank}(A)\leq\min(m,n)}
\]

- Hạng bằng 0 khi mọi phần tử đều bằng 0.
- Hạng bằng n nghĩa là các cột độc lập tuyến tính; khi đó A có pivot ở mọi cột.
- Nếu hạng nhỏ hơn n, có ít nhất một cột không có pivot khi giải hệ theo n ẩn.

Hạng không nhất thiết bằng số hàng hoặc số cột. Nó đếm số ràng buộc độc lập, không đếm số dòng được viết ra.

## 3. Định lý Rouché–Capelli

Định lý Rouché–Capelli (còn gọi là định lý Kronecker–Capelli) cho điều kiện cần và đủ để hệ tuyến tính có nghiệm.

Với hệ:

\[
A\mathbf x=\mathbf b
\]

trong đó A có m hàng và n cột:

\[
\boxed{
\text{Hệ có nghiệm}
\iff
\operatorname{rank}(A)
=
\operatorname{rank}([A\mid\mathbf b])
}
\]

Nói cách khác, thêm cột hằng số vào ma trận hệ số không được làm tăng hạng nếu hệ có nghiệm.

### 3.1. Vì sao điều kiện này đúng?

Mỗi cột của A là một vector trong không gian \(\mathbb R^m\). Phương trình \(A\mathbf x=\mathbf b\) nói rằng vector b phải là tổ hợp tuyến tính của các cột A:

\[
\mathbf b=x_1\mathbf a_1+x_2\mathbf a_2+\cdots+x_n\mathbf a_n
\]

Điều này xảy ra khi và chỉ khi thêm b vào tập cột không làm tăng không gian cột. Tương đương, hạng của A bằng hạng của ma trận mở rộng.

Nếu b nằm ngoài không gian sinh bởi các cột A, không có lựa chọn hệ số \(x_1,\ldots,x_n\) nào tạo ra b; hệ vô nghiệm.

### 3.2. Phân loại đầy đủ

Gọi r là hạng của A và n là số ẩn:

| Điều kiện | Kết luận |
|---|---|
| \(\operatorname{rank}(A)<\operatorname{rank}([A\mid\mathbf b])\) | Vô nghiệm |
| \(\operatorname{rank}(A)=\operatorname{rank}([A\mid\mathbf b])=n\) | Có nghiệm duy nhất |
| \(\operatorname{rank}(A)=\operatorname{rank}([A\mid\mathbf b])<n\) | Có vô số nghiệm |

Đối với hệ có hệ số thực, ở trường hợp cuối tập nghiệm có ít nhất một tham số tự do và chứa vô số điểm.

### 3.3. Quy tắc cần nhớ

Ta có thể kiểm tra theo hai bước:

1. So sánh hai hạng để biết hệ có nghiệm hay không.
2. Nếu có nghiệm, so sánh hạng chung với số ẩn n để biết nghiệm duy nhất hay vô số nghiệm.

Không được kết luận hệ có nghiệm duy nhất chỉ vì số phương trình bằng số ẩn. Điều kiện thực sự là hạng bằng n và hệ nhất quán.

## 4. Dùng khử Gauss để xác định loại nghiệm

Khử Gauss áp dụng các phép biến đổi sơ cấp trên hàng của ma trận mở rộng để đưa hệ về dạng dễ đọc hơn. Các phép biến đổi này bảo toàn tập nghiệm:

- Đổi hai phương trình cho nhau.
- Nhân hai vế của một phương trình với cùng số khác 0.
- Cộng vào một phương trình một bội của phương trình khác.

Sau khi khử, hai dấu hiệu quan trọng là:

- Hàng dạng \([0\ 0\ \cdots\ 0\mid c]\) với \(c\ne0\) biểu diễn mệnh đề \(0=c\), nên hệ vô nghiệm.
- Nếu không có hàng mâu thuẫn, số pivot cho biết có bao nhiêu ẩn cơ bản; các cột không có pivot tương ứng với ẩn tự do.

### 4.1. Trường hợp có nghiệm duy nhất

Xét hệ:

\[
\begin{cases}
2x+y=5\\
x-y=1
\end{cases}
\]

Ma trận mở rộng:

\[
\left[
\begin{array}{cc|c}
2&1&5\\
1&-1&1
\end{array}
\right]
\]

Đổi hai hàng, rồi khử:

\[
\begin{aligned}
\left[
\begin{array}{cc|c}
2&1&5\\
1&-1&1
\end{array}
\right]
&\xrightarrow{R_1\leftrightarrow R_2}
\left[
\begin{array}{cc|c}
1&-1&1\\
2&1&5
\end{array}
\right]\\
&\xrightarrow{R_2-2R_1}
\left[
\begin{array}{cc|c}
1&-1&1\\
0&3&3
\end{array}
\right]\\
&\xrightarrow{R_2/3}
\left[
\begin{array}{cc|c}
1&-1&1\\
0&1&1
\end{array}
\right]\\
&\xrightarrow{R_1+R_2}
\left[
\begin{array}{cc|c}
1&0&2\\
0&1&1
\end{array}
\right]
\end{aligned}
\]

Hai cột biến đều có pivot, không xuất hiện hàng mâu thuẫn:

\[
\operatorname{rank}(A)
=\operatorname{rank}([A\mid\mathbf b])=2=n
\]

Vì vậy hệ có nghiệm duy nhất:

\[
\boxed{x=2,\qquad y=1}
\]

### 4.2. Trường hợp vô nghiệm

Xét hệ:

\[
\begin{cases}
x+y=2\\
2x+2y=5
\end{cases}
\]

Ma trận mở rộng:

\[
\left[
\begin{array}{cc|c}
1&1&2\\
2&2&5
\end{array}
\right]
\xrightarrow{R_2-2R_1}
\left[
\begin{array}{cc|c}
1&1&2\\
0&0&1
\end{array}
\right]
\]

Hàng cuối tương ứng với:

\[
0x+0y=1
\]

hay \(0=1\), là mâu thuẫn. Vì thế:

\[
\operatorname{rank}(A)=1,\qquad
\operatorname{rank}([A\mid\mathbf b])=2
\]

Hai hạng khác nhau nên hệ vô nghiệm.

Có thể nhìn trực tiếp: phương trình thứ hai có vế trái gấp đôi phương trình thứ nhất, nhưng vế phải không bằng hai lần 2. Hai đường thẳng có cùng hệ số góc nhưng khác vị trí, nên không giao nhau.

### 4.3. Trường hợp có vô số nghiệm

Xét hệ ba ẩn:

\[
\begin{cases}
x+y+z=4\\
x-y+z=2
\end{cases}
\]

Ma trận mở rộng:

\[
\left[
\begin{array}{ccc|c}
1&1&1&4\\
1&-1&1&2
\end{array}
\right]
\xrightarrow{R_2-R_1}
\left[
\begin{array}{ccc|c}
1&1&1&4\\
0&-2&0&-2
\end{array}
\right]
\]

Chia hàng thứ hai cho −2, rồi khử y khỏi hàng đầu:

\[
\left[
\begin{array}{ccc|c}
1&1&1&4\\
0&1&0&1
\end{array}
\right]
\xrightarrow{R_1-R_2}
\left[
\begin{array}{ccc|c}
1&0&1&3\\
0&1&0&1
\end{array}
\right]
\]

Có hai pivot cho ba ẩn, không có hàng mâu thuẫn:

\[
\operatorname{rank}(A)
=\operatorname{rank}([A\mid\mathbf b])=2<3
\]

Ẩn z không có pivot nên là ẩn tự do. Đặt \(z=t\), ta có:

\[
y=1,\qquad x+z=3
\]

Suy ra:

\[
\boxed{
(x,y,z)=(3-t,\ 1,\ t),\quad t\in\mathbb R
}
\]

Mỗi giá trị thực của t cho một nghiệm; vì có vô hạn giá trị t, hệ có vô số nghiệm.

### 4.4. So sánh ba ví dụ

| Trường hợp | Hạng A | Hạng ma trận mở rộng | Số ẩn | Kết luận |
|---|---:|---:|---:|---|
| Hệ 2 ẩn ở mục 4.1 | 2 | 2 | 2 | Nghiệm duy nhất |
| Hệ 2 ẩn ở mục 4.2 | 1 | 2 | 2 | Vô nghiệm |
| Hệ 3 ẩn ở mục 4.3 | 2 | 2 | 3 | Vô số nghiệm |

Điểm quyết định không phải chỉ là số phương trình. Ta phải so sánh hạng của hai ma trận, rồi so sánh hạng chung với số ẩn.

## 5. Pivot, ẩn cơ bản và ẩn tự do

Trong dạng bậc thang, **pivot** là phần tử khác 0 đầu tiên của một hàng khác 0. Cột chứa pivot được gọi là cột pivot.

- Ẩn thuộc cột pivot là ẩn cơ bản.
- Ẩn thuộc cột không có pivot là ẩn tự do.

Nếu hệ nhất quán có n ẩn và hạng r, số ẩn tự do là:

\[
\boxed{n-r}
\]

Mỗi ẩn tự do có thể được chọn tùy ý trong \(\mathbb R\); các ẩn cơ bản sau đó được xác định theo các phương trình còn lại.

### 5.1. Viết nghiệm theo tham số

Từ ví dụ ở mục 4.3:

\[
\begin{cases}
x+z=3\\
y=1
\end{cases}
\]

Chọn \(z=t\), ta được:

\[
\begin{bmatrix}
x\\y\\z
\end{bmatrix}
=
\begin{bmatrix}
3-t\\1\\t
\end{bmatrix}
=
\begin{bmatrix}
3\\1\\0
\end{bmatrix}
+t
\begin{bmatrix}
-1\\0\\1
\end{bmatrix}
,\quad t\in\mathbb R
\]

Biểu diễn này cho thấy tập nghiệm là một đường thẳng trong không gian ba chiều: một nghiệm riêng cộng với mọi bội của một vector chỉ phương.

### 5.2. Nhiều ẩn tự do

Nếu một hệ nhất quán có n ẩn và hạng r, ta có thể chọn \(n-r\) tham số độc lập. Ví dụ, một hệ có 5 ẩn và hạng 2 sẽ có 3 ẩn tự do và tập nghiệm phụ thuộc ba tham số.

Hạng càng nhỏ so với số ẩn thì số bậc tự do càng lớn, miễn là hệ nhất quán.

### 5.3. Số nghiệm và số bậc tự do

Với hệ tuyến tính trên \(\mathbb R\):

- Không có nghiệm nếu hai hạng khác nhau.
- Có đúng một nghiệm nếu hai hạng bằng nhau và hạng bằng n.
- Có vô số nghiệm nếu hai hạng bằng nhau nhưng nhỏ hơn n.

Không có trường hợp hệ tuyến tính thực có đúng hai hoặc đúng một số hữu hạn lớn hơn một nghiệm. Khi có hai nghiệm phân biệt, mọi tổ hợp affine trên đường nối chúng cũng là nghiệm, nên có vô số nghiệm.

## 6. Hệ thuần nhất và không gian nghiệm

Xét hệ thuần nhất:

\[
A\mathbf x=\mathbf0
\]

Hệ luôn có nghiệm tầm thường \(\mathbf x=\mathbf0\), nên không thể vô nghiệm.

Theo định lý hạng:

\[
\operatorname{rank}(A)
=\operatorname{rank}([A\mid\mathbf0])
\]

Do đó:

- Nếu \(\operatorname{rank}(A)=n\), hệ chỉ có nghiệm tầm thường.
- Nếu \(\operatorname{rank}(A)<n\), hệ có ít nhất một ẩn tự do và có vô số nghiệm, bao gồm nghiệm khác 0.

### 6.1. Không gian nghiệm

Tập tất cả nghiệm của hệ thuần nhất là:

\[
\operatorname{Null}(A)
=\{\mathbf x\in\mathbb R^n:A\mathbf x=\mathbf0\}
\]

Đây là **không gian không** (null space) của A, một không gian con của \(\mathbb R^n\).

Định lý hạng–không gian không (rank–nullity theorem) cho:

\[
\boxed{
\dim(\operatorname{Null}(A))
=n-\operatorname{rank}(A)
}
\]

Vế phải chính là số ẩn tự do trong hệ thuần nhất.

### 6.2. Ví dụ hệ thuần nhất có vô số nghiệm

Xét:

\[
\begin{cases}
x+2y-z=0\\
2x+4y-2z=0
\end{cases}
\]

Phương trình thứ hai là hai lần phương trình thứ nhất. Hệ chỉ có một ràng buộc độc lập:

\[
x+2y-z=0
\]

Chọn \(y=s\), \(z=t\), ta được:

\[
x=-2s+t
\]

Vậy:

\[
\boxed{
\mathbf x=
s\begin{bmatrix}-2\\1\\0\end{bmatrix}
+t\begin{bmatrix}1\\0\\1\end{bmatrix},
\quad s,t\in\mathbb R
}
\]

Hạng bằng 1, số ẩn bằng 3, nên không gian nghiệm có số chiều \(3-1=2\).

## 7. Trường hợp hệ vuông và định thức

Nếu A là ma trận vuông \(n\times n\), định thức cho một phép kiểm tra nhanh về nghiệm.

### 7.1. Định thức khác 0

Nếu:

\[
\det(A)\ne0
\]

thì A khả nghịch và:

\[
\operatorname{rank}(A)=n
\]

Với mọi vector b, hệ:

\[
A\mathbf x=\mathbf b
\]

có nghiệm duy nhất:

\[
\boxed{\mathbf x=A^{-1}\mathbf b}
\]

### 7.2. Định thức bằng 0

Nếu:

\[
\det(A)=0
\]

thì A suy biến và \(\operatorname{rank}(A)<n\). Với một vector b đã cho, có hai khả năng:

- Nếu \(\operatorname{rank}(A)\ne\operatorname{rank}([A\mid\mathbf b])\), hệ vô nghiệm.
- Nếu hai hạng bằng nhau, hệ có vô số nghiệm vì hạng nhỏ hơn số ẩn n.

Vì vậy \(\det(A)=0\) không tự nó cho biết hệ vô nghiệm. Cần kiểm tra thêm cột hằng số.

### 7.3. Ví dụ ma trận suy biến

Xét:

\[
A=\begin{bmatrix}1&2\\2&4\end{bmatrix}
\]

Ta có:

\[
\det(A)=1\cdot4-2\cdot2=0
\]

Với \(\mathbf b=(3,6)^T\), hệ là:

\[
\begin{cases}
x+2y=3\\
2x+4y=6
\end{cases}
\]

Hai phương trình tương đương, nên có vô số nghiệm:

\[
(x,y)=(3-2t,t),\quad t\in\mathbb R
\]

Nếu thay \(\mathbf b\) bằng \((3,7)^T\), ta có:

\[
\begin{cases}
x+2y=3\\
2x+4y=7
\end{cases}
\]

Phương trình thứ hai mâu thuẫn với hai lần phương trình thứ nhất; hệ vô nghiệm. Cả hai hệ đều dùng cùng ma trận A có định thức bằng 0, nhưng kết quả khác nhau do vector b khác nhau.

### 7.4. Không dùng định thức cho mọi ma trận chữ nhật

Định thức chỉ được định nghĩa cho ma trận vuông. Với hệ có số phương trình khác số ẩn, hoặc khi cần phân loại nghiệm một cách tổng quát, dùng hạng của A và hạng của ma trận mở rộng.

## 8. Ý nghĩa hình học của các trường hợp nghiệm

Một phương trình tuyến tính hai ẩn thường biểu diễn một đường thẳng trên mặt phẳng. Nghiệm của hệ là giao điểm chung của các đường thẳng.

### 8.1. Nghiệm duy nhất: các đường cắt nhau tại một điểm

Hai đường thẳng không song song và không trùng nhau có đúng một giao điểm. Tọa độ giao điểm là nghiệm duy nhất của hệ hai phương trình hai ẩn.

### 8.2. Vô nghiệm: các đường song song phân biệt

Hai đường thẳng có cùng hướng nhưng khác vị trí không có giao điểm. Các phương trình có thể có hệ số tỷ lệ nhưng hằng số không cùng tỷ lệ; khử Gauss tạo hàng mâu thuẫn.

### 8.3. Vô số nghiệm: các đường trùng nhau

Nếu hai phương trình biểu diễn cùng một đường thẳng, mọi điểm trên đường đó đều thỏa cả hai phương trình. Một phương trình là bội của phương trình kia, nên hệ có một ràng buộc độc lập cho hai ẩn.

### 8.4. Trong không gian nhiều chiều

Với ba ẩn, mỗi phương trình tuyến tính biểu diễn một mặt phẳng trong không gian ba chiều:

- Ba mặt phẳng có thể giao tại một điểm.
- Chúng có thể không có điểm chung.
- Chúng có thể giao theo một đường thẳng hoặc trùng nhau trên một mặt phẳng.

Với nhiều phương trình hơn, nghiệm là giao của tất cả các siêu phẳng. Hạng ma trận cho biết số ràng buộc độc lập; số ẩn tự do cho biết số chiều của tập nghiệm khi hệ nhất quán.

## 9. Số phương trình và số ẩn có nói trước số nghiệm không?

So sánh m phương trình với n ẩn giúp mô tả hệ nhưng không đủ để kết luận nghiệm. Hạng và tính nhất quán mới là yếu tố quyết định.

### 9.1. Hệ vuông: m = n

Hệ có cùng số phương trình và số ẩn:

- Nếu \(\operatorname{rank}(A)=n\), hệ có nghiệm duy nhất.
- Nếu \(\operatorname{rank}(A)<n\), hệ vô nghiệm hoặc vô số nghiệm tùy theo hạng ma trận mở rộng.

### 9.2. Hệ thừa phương trình: m > n

Hệ có nhiều phương trình hơn số ẩn thường được gọi là hệ quá xác định (overdetermined).

Nó vẫn có thể có nghiệm duy nhất nếu một số phương trình là tổ hợp tuyến tính của các phương trình khác và hệ nhất quán. Ví dụ:

\[
\begin{cases}
x+y=3\\
x-y=1\\
2x=4
\end{cases}
\]

Phương trình thứ ba là tổng hai phương trình đầu. Hệ có nghiệm duy nhất \(x=2,y=1\), dù có ba phương trình và chỉ hai ẩn.

Nếu các phương trình ràng buộc mâu thuẫn nhau, hệ vô nghiệm.

### 9.3. Hệ thiếu phương trình: m < n

Hệ có ít phương trình hơn số ẩn được gọi là hệ dưới xác định (underdetermined).

Vì:

\[
\operatorname{rank}(A)\leq m<n
\]

nên nếu hệ nhất quán thì hạng chung nhỏ hơn số ẩn và hệ có vô số nghiệm. Nếu không nhất quán, hệ không có nghiệm.

Do đó, hệ dưới xác định không nhất thiết có nghiệm; nhưng một khi có nghiệm thì không thể có nghiệm duy nhất trên \(\mathbb R\).

## 10. Ứng dụng và cách diễn giải

### 10.1. Cân bằng luồng

Trong mạng, ta có thể mô hình hóa bảo toàn luồng tại các nút bằng hệ phương trình tuyến tính. Nếu hệ vô nghiệm, các yêu cầu luồng hoặc dữ liệu đầu vào mâu thuẫn với nhau. Nếu có nghiệm duy nhất, luồng được xác định hoàn toàn. Nếu có vô số nghiệm, còn nhiều cách phân phối luồng thỏa các ràng buộc.

### 10.2. Phân bổ tài nguyên

Một bài toán phân bổ có thể dùng ẩn là lượng tài nguyên cấp cho từng nhóm, phương trình là tổng lượng hoặc các ràng buộc tuyến tính. Nghiệm duy nhất cho một phương án được xác định; vô số nghiệm cho biết cần thêm tiêu chí như chi phí, công bằng hoặc giới hạn để chọn một phương án.

### 10.3. Khôi phục dữ liệu

Khi dữ liệu bị thiếu hoặc một số quan hệ giữa các giá trị đã biết, hệ tuyến tính có thể mô tả các ràng buộc còn lại. Nếu hệ vô nghiệm, dữ liệu hoặc giả định có mâu thuẫn. Nếu có vô số nghiệm, thông tin hiện tại chưa đủ để khôi phục duy nhất dữ liệu; cần thêm quan sát hoặc ràng buộc.

### 10.4. Phân biệt vô số nghiệm và nghiệm xấp xỉ

Hệ tuyến tính chính xác \(A\mathbf x=\mathbf b\) có thể vô nghiệm. Trong ứng dụng đo đạc, dữ liệu nhiễu thường khiến các phương trình không thể đồng thời thỏa chính xác. Khi đó ta có thể tìm nghiệm bình phương tối thiểu để giảm tổng bình phương phần dư:

\[
\min_{\mathbf x}\|A\mathbf x-\mathbf b\|_2^2
\]

Đây là một bài toán khác với phân loại nghiệm chính xác. Nghiệm bình phương tối thiểu có thể tồn tại ngay cả khi hệ ban đầu vô nghiệm.

## 11. Quy trình phân loại và giải hệ

Khi được giao một hệ tuyến tính, có thể làm theo trình tự sau:

1. **Xác định số ẩn.** Ghi rõ n và thứ tự các biến.
2. **Lập ma trận.** Viết ma trận hệ số A, vector b và ma trận mở rộng \([A\mid b]\).
3. **Khử Gauss.** Dùng phép biến đổi sơ cấp trên hàng để đưa ma trận mở rộng về dạng bậc thang.
4. **Kiểm tra hàng mâu thuẫn.** Nếu có hàng toàn hệ số 0 nhưng vế phải khác 0, hệ vô nghiệm.
5. **Đếm pivot.** Số pivot trong phần ma trận hệ số cho biết hạng của A.
6. **So sánh hạng.** Nếu hệ không mâu thuẫn, hạng A bằng hạng ma trận mở rộng.
7. **So sánh với số ẩn.** Nếu số pivot bằng n, nghiệm duy nhất; nếu nhỏ hơn n, đặt tham số cho các ẩn tự do.
8. **Thế kiểm tra.** Thay nghiệm hoặc nghiệm tổng quát vào hệ ban đầu để xác nhận.

### 11.1. Mã giả phân loại

~~~text
classifyLinearSystem(A, b):
    M = rowReduce([A | b])

    rankA = numberOfPivotsInCoefficientPart(M)
    rankAug = numberOfNonzeroRowsInAugmentedMatrix(M)
    n = numberOfColumns(A)

    if rankA < rankAug:
        return "NO_SOLUTION"

    if rankA == n:
        return "UNIQUE_SOLUTION"

    return "INFINITELY_MANY_SOLUTIONS"
~~~

Trong dạng bậc thang của ma trận mở rộng, nếu hệ nhất quán thì mọi hàng khác 0 đều có pivot trong phần hệ số. Vì thế số hàng khác 0 bằng hạng A và cũng bằng hạng ma trận mở rộng. Nếu xuất hiện hàng \([0\ \cdots\ 0\mid c]\), \(c\ne0\), hàng đó làm tăng hạng của ma trận mở rộng nhưng không làm tăng hạng A.

Mã giả chỉ mô tả nguyên tắc đại số. Khi cài đặt với số thực dấu phẩy động, việc xác định pivot cần dùng ngưỡng dung sai và kỹ thuật số ổn định; so sánh một số rất nhỏ với 0 bằng phép so sánh chính xác có thể gây kết luận sai.

## 12. Những lỗi thường gặp

**Chỉ so sánh số phương trình với số ẩn.** Hệ vuông vẫn có thể vô nghiệm hoặc vô số nghiệm. Cần kiểm tra hạng.

**Chỉ tính hạng của A.** Hạng A chưa đủ để biết hệ có nghiệm hay không. Phải so sánh với hạng của ma trận mở rộng.

**Kết luận \(\det(A)=0\) thì vô nghiệm.** Định thức bằng 0 chỉ cho biết ma trận vuông suy biến. Hệ có thể vô nghiệm hoặc có vô số nghiệm tùy vector b.

**Nhầm hàng 0 với hàng mâu thuẫn.** Hàng \([0\ \cdots\ 0\mid0]\) là phương trình đúng \(0=0\), không gây mâu thuẫn. Hàng \([0\ \cdots\ 0\mid c]\), \(c\ne0\), mới làm hệ vô nghiệm.

**Đếm pivot của cả ma trận mở rộng để suy ra số ẩn cơ bản.** Pivot trong cột hằng số báo hiệu hàng mâu thuẫn; số ẩn cơ bản phải đếm pivot trong phần hệ số A.

**Cho rằng ẩn không có pivot bằng 0.** Ẩn tự do được đặt bằng tham số tùy ý, không mặc định bằng 0. Chọn nó bằng 0 chỉ tạo ra một nghiệm riêng nếu hệ nhất quán.

**Quên biểu diễn đầy đủ nghiệm.** Khi có vô số nghiệm, cần chỉ ra tất cả tham số tự do và biểu thức của các ẩn cơ bản.

**Nói hệ thuần nhất có thể vô nghiệm.** Hệ \(A\mathbf x=\mathbf0\) luôn có nghiệm tầm thường \(\mathbf x=\mathbf0\).

**Cho rằng hệ dưới xác định luôn có nghiệm.** Hệ có ít phương trình hơn số ẩn vẫn có thể mâu thuẫn. Nếu nhất quán thì nó có vô số nghiệm.

**Cho rằng hệ quá xác định luôn vô nghiệm.** Một số phương trình có thể phụ thuộc tuyến tính vào các phương trình khác. Hệ nhiều phương trình hơn số ẩn vẫn có thể có nghiệm duy nhất.

**Nhầm nghiệm chính xác với nghiệm bình phương tối thiểu.** Nghiệm bình phương tối thiểu giảm phần dư, nhưng không nhất thiết thỏa chính xác mọi phương trình.

**Không kiểm tra lại nghiệm.** Thế nghiệm vào hệ ban đầu giúp phát hiện lỗi dấu, lỗi phép biến đổi hoặc lỗi khi đặt tham số.

## 13. Bài tập tự kiểm tra

### Bài 1: Viết ma trận mở rộng

Viết ma trận mở rộng của hệ:

\[
\begin{cases}
3x-2y=7\\
x+4y=5
\end{cases}
\]

**Đáp án:**

\[
\left[
\begin{array}{cc|c}
3&-2&7\\
1&4&5
\end{array}
\right]
\]

### Bài 2: Xác định hạng

Tìm hạng của:

\[
A=\begin{bmatrix}1&2\\2&4\end{bmatrix}
\]

**Đáp án:** Hàng thứ hai bằng hai lần hàng thứ nhất, chỉ có một hàng độc lập. Do đó \(\operatorname{rank}(A)=1\).

### Bài 3: Nhận diện vô nghiệm

Hệ:

\[
\begin{cases}
x+y=1\\
2x+2y=3
\end{cases}
\]

có bao nhiêu nghiệm?

**Đáp án:** Nhân phương trình đầu với 2 cho \(2x+2y=2\), mâu thuẫn với phương trình thứ hai. Hệ vô nghiệm; hạng A bằng 1, hạng ma trận mở rộng bằng 2.

### Bài 4: Nghiệm duy nhất

Giải hệ:

\[
\begin{cases}
x+y=5\\
x-y=1
\end{cases}
\]

**Đáp án:** Cộng hai phương trình được \(2x=6\), nên \(x=3\). Thay vào phương trình đầu, \(y=2\). Hệ có nghiệm duy nhất \((3,2)\).

### Bài 5: Vô số nghiệm

Phân loại hệ:

\[
\begin{cases}
x+2y=4\\
2x+4y=8
\end{cases}
\]

**Đáp án:** Hai phương trình tương đương. Hạng A và hạng ma trận mở rộng đều bằng 1, nhỏ hơn 2 ẩn. Hệ có vô số nghiệm:

\[
(x,y)=(4-2t,t),\quad t\in\mathbb R
\]

### Bài 6: Áp dụng Rouché–Capelli

Một hệ có 4 ẩn, \(\operatorname{rank}(A)=3\) và \(\operatorname{rank}([A\mid b])=3\). Hệ có loại nghiệm nào?

**Đáp án:** Hệ nhất quán vì hai hạng bằng nhau. Vì hạng 3 nhỏ hơn 4 ẩn, hệ có vô số nghiệm và một ẩn tự do.

### Bài 7: Phân loại bằng hạng

Một hệ có 3 ẩn, hạng A bằng 2 và hạng ma trận mở rộng bằng 3. Kết luận?

**Đáp án:** Hai hạng khác nhau nên hệ vô nghiệm.

### Bài 8: Hệ thuần nhất

Một hệ thuần nhất có 5 ẩn và hạng ma trận hệ số bằng 5. Hệ có bao nhiêu nghiệm?

**Đáp án:** Chỉ có nghiệm tầm thường \(\mathbf x=\mathbf0\), vì hạng bằng số ẩn.

### Bài 9: Không gian nghiệm

Một hệ thuần nhất có 6 ẩn và hạng 4. Số chiều không gian nghiệm bằng bao nhiêu?

**Đáp án:**

\[
\dim(\operatorname{Null}(A))=6-4=2
\]

### Bài 10: Định thức

Ma trận vuông A có \(\det(A)\ne0\). Hệ \(A\mathbf x=\mathbf b\) có bao nhiêu nghiệm với mỗi b?

**Đáp án:** Có đúng một nghiệm với mọi vector b, vì A khả nghịch.

### Bài 11: Định thức bằng 0

Ma trận vuông A có \(\det(A)=0\). Có thể kết luận hệ \(A\mathbf x=\mathbf b\) vô nghiệm không?

**Đáp án:** Không. Hệ có thể vô nghiệm nếu hai hạng khác nhau, hoặc có vô số nghiệm nếu hai hạng bằng nhau. Do hạng A nhỏ hơn n, hệ không thể có nghiệm duy nhất.

### Bài 12: Hệ dưới xác định

Một hệ có 2 phương trình và 5 ẩn. Nếu hệ nhất quán, số ẩn tự do ít nhất là bao nhiêu?

**Đáp án:** Hạng không vượt quá 2, nên số ẩn tự do \(5-r\geq3\). Hệ có ít nhất ba tham số tự do.

### Bài 13: Hệ quá xác định

Một hệ có 5 phương trình, 3 ẩn và hạng A bằng 3. Nếu hạng ma trận mở rộng cũng bằng 3, hệ có bao nhiêu nghiệm?

**Đáp án:** Hệ nhất quán và hạng bằng số ẩn, nên có nghiệm duy nhất.

### Bài 14: Phân biệt hàng 0

Trong ma trận mở rộng sau, hệ có vô nghiệm không?

\[
\left[
\begin{array}{cc|c}
1&2&3\\
0&0&0
\end{array}
\right]
\]

**Đáp án:** Không. Hàng cuối biểu diễn \(0=0\), không phải mâu thuẫn. Hệ có một pivot cho hai ẩn, nên có vô số nghiệm.

## Kết luận

Với hệ tuyến tính \(A\mathbf x=\mathbf b\), điều kiện có nghiệm là \(\operatorname{rank}(A)=\operatorname{rank}([A\mid\mathbf b])\). Nếu hai hạng khác nhau, hệ vô nghiệm. Nếu bằng nhau và bằng số ẩn n, hệ có nghiệm duy nhất; nếu bằng nhau nhưng nhỏ hơn n, hệ có vô số nghiệm với \(n-r\) ẩn tự do. Khử Gauss cho phép tìm hạng, phát hiện hàng mâu thuẫn và viết nghiệm theo tham số. Với hệ vuông, định thức khác 0 bảo đảm nghiệm duy nhất cho mọi vector hằng số; định thức bằng 0 cần kiểm tra thêm tính nhất quán. Luôn phân biệt nghiệm chính xác với nghiệm xấp xỉ và diễn giải kết quả theo các ràng buộc của bài toán.
