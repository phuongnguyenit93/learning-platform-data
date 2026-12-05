# Hệ truy hồi và cách biểu diễn bằng ma trận

Trong **Computer Science Mathematical Foundations**, hệ truy hồi mô tả cách trạng thái của một quá trình thay đổi từ bước này sang bước kế tiếp. Một thuật toán có thể cập nhật nhiều đại lượng cùng lúc; mỗi giá trị ở bước mới phụ thuộc vào một hoặc nhiều giá trị ở bước trước. Khi các quy tắc phụ thuộc có dạng tuyến tính với hệ số không đổi, ta có thể gom các đại lượng thành một vector và biểu diễn toàn bộ quy tắc bằng phép nhân ma trận.

Cách biểu diễn này biến nhiều phương trình truy hồi thành một phương trình vector ngắn gọn. Sau đó, trạng thái ở bước \(n\) được tính bằng lũy thừa ma trận. Kỹ thuật đặc biệt hữu ích khi cần tìm trạng thái ở một chỉ số rất lớn, phân tích dãy Fibonacci, mô hình hóa chuyển trạng thái và tính toán trên modulo.

Bài học xây dựng biểu diễn ma trận từ hệ truy hồi tuyến tính, giải thích vector trạng thái và ma trận chuyển, xử lý hệ có hằng số cộng, chuyển truy hồi vô hướng bậc cao thành hệ bậc nhất, rồi trình bày cách tính lũy thừa ma trận và cách dùng trị riêng để hiểu nghiệm.

## 1. Từ truy hồi đến hệ truy hồi

Một **quan hệ truy hồi** xác định một giá trị dựa trên một hoặc nhiều giá trị trước đó. Chẳng hạn:

\[
a_{n+1}=3a_n+2
\]

mô tả cách tạo số hạng kế tiếp từ số hạng hiện tại. Muốn dãy được xác định duy nhất, ta cần thêm giá trị ban đầu, ví dụ \(a_0=1\).

Một **hệ truy hồi** gồm nhiều quan hệ cập nhật đồng thời. Ví dụ:

\[
\begin{cases}
x_{n+1}=2x_n+y_n,\\
y_{n+1}=x_n+2y_n.
\end{cases}
\]

Ở mỗi bước, cả \(x\) và \(y\) đều thay đổi. Để xác định một nghiệm cụ thể, ta cần trạng thái ban đầu:

\[
x_0=1,\qquad y_0=0.
\]

Ta có thể tính vài bước đầu:

| \(n\) | \(x_n\) | \(y_n\) |
|---:|---:|---:|
| 0 | 1 | 0 |
| 1 | 2 | 1 |
| 2 | 5 | 4 |
| 3 | 14 | 13 |

Thay vì giữ nhiều phương trình riêng lẻ, ta gom trạng thái tại bước \(n\) thành vector:

\[
\mathbf{x}_n=
\begin{bmatrix}
x_n\\
y_n
\end{bmatrix}.
\]

Khi đó, cả hệ có thể được viết bằng một phép nhân ma trận.

## 2. Biểu diễn hệ tuyến tính bằng ma trận

Xét hệ truy hồi tuyến tính thuần nhất:

\[
\begin{cases}
x_{1,n+1}=a_{11}x_{1,n}+\cdots+a_{1d}x_{d,n},\\
x_{2,n+1}=a_{21}x_{1,n}+\cdots+a_{2d}x_{d,n},\\
\qquad\vdots\\
x_{d,n+1}=a_{d1}x_{1,n}+\cdots+a_{dd}x_{d,n}.
\end{cases}
\]

Đặt vector trạng thái:

\[
\mathbf{x}_n=
\begin{bmatrix}
x_{1,n}\\
x_{2,n}\\
\vdots\\
x_{d,n}
\end{bmatrix}
\]

và ma trận hệ số:

\[
A=
\begin{bmatrix}
a_{11}&a_{12}&\cdots&a_{1d}\\
a_{21}&a_{22}&\cdots&a_{2d}\\
\vdots&\vdots&\ddots&\vdots\\
a_{d1}&a_{d2}&\cdots&a_{dd}
\end{bmatrix}.
\]

Ta thu được dạng ma trận:

\[
\boxed{\mathbf{x}_{n+1}=A\mathbf{x}_n}.
\]

Ở đây, vector được chọn theo dạng cột. Vì vậy, ma trận chuyển \(A\) nhân từ bên trái. Nếu chọn vector hàng thì thứ tự nhân phải thay đổi tương ứng; không nên trộn lẫn hai quy ước trong cùng một phép suy diễn.

Ma trận \(A\) chứa quy tắc chuyển trạng thái. Vector \(\mathbf{x}_0\) chứa điều kiện ban đầu. Hai thành phần này cùng xác định toàn bộ dãy trạng thái.

### Ví dụ: hệ hai biến

Với hệ:

\[
\begin{cases}
x_{n+1}=2x_n+y_n,\\
y_{n+1}=x_n+2y_n,
\end{cases}
\]

ta đặt:

\[
\mathbf{x}_n=
\begin{bmatrix}
x_n\\y_n
\end{bmatrix},
\qquad
A=
\begin{bmatrix}
2&1\\
1&2
\end{bmatrix}.
\]

Khi đó:

\[
\boxed{
\mathbf{x}_{n+1}=
\begin{bmatrix}
2&1\\
1&2
\end{bmatrix}
\mathbf{x}_n
}.
\]

Với \(\mathbf{x}_0=[1,0]^T\), bước đầu tiên là:

\[
\mathbf{x}_1=A\mathbf{x}_0
=
\begin{bmatrix}
2\\1
\end{bmatrix}.
\]

Bước tiếp theo:

\[
\mathbf{x}_2=A\mathbf{x}_1
=
\begin{bmatrix}
5\\4
\end{bmatrix}.
\]

Kết quả trùng với bảng tính trực tiếp ở phần 1.

## 3. Từ một bước đến n bước: lũy thừa ma trận

Bắt đầu từ:

\[
\mathbf{x}_{n+1}=A\mathbf{x}_n.
\]

Áp dụng liên tiếp:

\[
\begin{aligned}
\mathbf{x}_1&=A\mathbf{x}_0,\\
\mathbf{x}_2&=A\mathbf{x}_1=A^2\mathbf{x}_0,\\
\mathbf{x}_3&=A\mathbf{x}_2=A^3\mathbf{x}_0.
\end{aligned}
\]

Theo quy nạp, ta có:

\[
\boxed{\mathbf{x}_n=A^n\mathbf{x}_0}.
\]

Đây là công thức trung tâm của phương pháp ma trận. Thay vì mô phỏng từng bước từ 0 đến \(n\), ta có thể tính trực tiếp \(A^n\) rồi nhân với trạng thái ban đầu.

Nếu chỉ cần một thành phần của vector ở bước \(n\), không nhất thiết phải tạo toàn bộ dãy trạng thái trung gian.

### Kiểm tra quy nạp

- Cơ sở \(n=0\): \(A^0\mathbf{x}_0=I\mathbf{x}_0=\mathbf{x}_0\).
- Bước quy nạp: giả sử \(\mathbf{x}_n=A^n\mathbf{x}_0\). Khi đó:
  \[
  \mathbf{x}_{n+1}=A\mathbf{x}_n
  =A(A^n\mathbf{x}_0)=A^{n+1}\mathbf{x}_0.
  \]

Vậy công thức đúng với mọi \(n\geq0\).

## 4. Ví dụ đầy đủ: giải hệ bằng trị riêng

Xét lại:

\[
A=
\begin{bmatrix}
2&1\\
1&2
\end{bmatrix},
\qquad
\mathbf{x}_0=
\begin{bmatrix}
1\\0
\end{bmatrix}.
\]

Ta muốn tìm công thức trực tiếp cho \(\mathbf{x}_n=A^n\mathbf{x}_0\).

Ma trận \(A\) có hai trị riêng:

\[
\lambda_1=3,\qquad \lambda_2=1.
\]

Các vector riêng tương ứng có thể chọn là:

\[
\mathbf{v}_1=
\begin{bmatrix}
1\\1
\end{bmatrix},
\qquad
\mathbf{v}_2=
\begin{bmatrix}
1\\-1
\end{bmatrix}.
\]

Trạng thái ban đầu được phân tích thành:

\[
\mathbf{x}_0
=\frac12\mathbf{v}_1+\frac12\mathbf{v}_2.
\]

Vì \(A\mathbf{v}_1=3\mathbf{v}_1\) và \(A\mathbf{v}_2=\mathbf{v}_2\), sau \(n\) bước:

\[
\begin{aligned}
\mathbf{x}_n
&=A^n\mathbf{x}_0\\
&=\frac12 3^n\mathbf{v}_1+\frac12\mathbf{v}_2\\
&=\frac12
\begin{bmatrix}
3^n+1\\
3^n-1
\end{bmatrix}.
\end{aligned}
\]

Do đó:

\[
\boxed{x_n=\frac{3^n+1}{2}},
\qquad
\boxed{y_n=\frac{3^n-1}{2}}.
\]

Với \(n=2\), ta được \(x_2=5,y_2=4\), đúng với kết quả tính từng bước.

## 5. Truy hồi Fibonacci dưới dạng ma trận

Dãy Fibonacci được xác định bởi:

\[
F_0=0,\qquad F_1=1,
\]

và:

\[
F_{n+1}=F_n+F_{n-1},\qquad n\geq1.
\]

Đặt vector trạng thái:

\[
\mathbf{v}_n=
\begin{bmatrix}
F_{n+1}\\
F_n
\end{bmatrix}.
\]

Từ công thức truy hồi:

\[
\begin{bmatrix}
F_{n+2}\\
F_{n+1}
\end{bmatrix}
=
\begin{bmatrix}
1&1\\
1&0
\end{bmatrix}
\begin{bmatrix}
F_{n+1}\\
F_n
\end{bmatrix}.
\]

Đặt ma trận Fibonacci:

\[
Q=
\begin{bmatrix}
1&1\\
1&0
\end{bmatrix}.
\]

Khi đó:

\[
\mathbf{v}_{n+1}=Q\mathbf{v}_n,
\qquad
\mathbf{v}_0=
\begin{bmatrix}
1\\0
\end{bmatrix}.
\]

Suy ra:

\[
\boxed{
\begin{bmatrix}
F_{n+1}\\F_n
\end{bmatrix}
=Q^n
\begin{bmatrix}
1\\0
\end{bmatrix}
}.
\]

Với \(n\geq1\), lũy thừa ma trận có dạng quen thuộc:

\[
Q^n=
\begin{bmatrix}
F_{n+1}&F_n\\
F_n&F_{n-1}
\end{bmatrix}.
\]

Vì vậy, phần tử ở hàng 1, cột 2 của \(Q^n\) chính là \(F_n\).

### Tại sao biểu diễn này hữu ích?

Nếu tính Fibonacci bằng vòng lặp, cần \(O(n)\) phép cập nhật để đến \(F_n\). Lũy thừa ma trận bằng bình phương và nhân chỉ cần \(O(\log n)\) lần nhân ma trận. Với ma trận kích thước cố định \(2\times2\), số phép toán số học là \(O(\log n)\) trong mô hình xem mỗi phép toán số nguyên là một đơn vị chi phí. Số Fibonacci có số bit tăng theo \(n\), nên thời gian thực tế còn phụ thuộc chi phí nhân các số nguyên lớn.

Điều này đặc biệt hữu ích khi \(n\) rất lớn hoặc khi cần tính \(F_n\) modulo một số nguyên.

## 6. Chuyển truy hồi vô hướng bậc k thành hệ bậc nhất

Không chỉ hệ nhiều biến mới dùng được ma trận. Một truy hồi vô hướng phụ thuộc vào nhiều số hạng trước cũng có thể được viết thành hệ bậc nhất bằng cách đưa các số hạng gần nhất vào vector trạng thái.

Xét truy hồi tuyến tính bậc \(k\):

\[
a_n=c_1a_{n-1}+c_2a_{n-2}+\cdots+c_ka_{n-k}.
\]

Đặt:

\[
\mathbf{v}_n=
\begin{bmatrix}
a_n\\
a_{n-1}\\
\vdots\\
a_{n-k+1}
\end{bmatrix}.
\]

Khi đó:

\[
\mathbf{v}_{n+1}=C\mathbf{v}_n,
\]

với ma trận companion:

\[
\boxed{
C=
\begin{bmatrix}
c_1&c_2&c_3&\cdots&c_k\\
1&0&0&\cdots&0\\
0&1&0&\cdots&0\\
\vdots&\ddots&\ddots&\ddots&\vdots\\
0&\cdots&0&1&0
\end{bmatrix}
}.
\]

Hàng đầu tiên tính số hạng mới theo truy hồi. Các hàng còn lại dịch các số hạng cũ xuống vị trí tiếp theo trong vector trạng thái.

Nếu đã biết \(a_0,a_1,\ldots,a_{k-1}\), ta có:

\[
\mathbf{v}_{k-1}=
\begin{bmatrix}
a_{k-1}\\a_{k-2}\\\vdots\\a_0
\end{bmatrix}.
\]

Với \(n\geq k-1\):

\[
\boxed{\mathbf{v}_n=C^{\,n-k+1}\mathbf{v}_{k-1}}.
\]

### Ví dụ truy hồi bậc ba

Xét:

\[
a_n=2a_{n-1}-a_{n-2}+3a_{n-3},
\]

với:

\[
a_0=1,\quad a_1=2,\quad a_2=4.
\]

Vector trạng thái:

\[
\mathbf{v}_n=
\begin{bmatrix}
a_n\\a_{n-1}\\a_{n-2}
\end{bmatrix}.
\]

Ma trận chuyển là:

\[
C=
\begin{bmatrix}
2&-1&3\\
1&0&0\\
0&1&0
\end{bmatrix}.
\]

Trạng thái ban đầu:

\[
\mathbf{v}_2=
\begin{bmatrix}
4\\2\\1
\end{bmatrix}.
\]

Số hạng tiếp theo:

\[
\mathbf{v}_3=C\mathbf{v}_2
=
\begin{bmatrix}
8-2+3\\4\\2
\end{bmatrix}
=
\begin{bmatrix}
9\\4\\2
\end{bmatrix}.
\]

Do đó \(a_3=9\). Muốn tính \(a_n\) với \(n\) lớn, ta dùng \(C^{n-2}\mathbf{v}_2\).

## 7. Hệ truy hồi không thuần nhất

Một hệ truy hồi tuyến tính có thể chứa vector hằng:

\[
\boxed{\mathbf{x}_{n+1}=A\mathbf{x}_n+\mathbf{b}}.
\]

Ở đây \(\mathbf{b}\) là vector không đổi theo \(n\). Ví dụ:

\[
\begin{cases}
x_{n+1}=2x_n+y_n+1,\\
y_{n+1}=x_n+2y_n+3.
\end{cases}
\]

Ta có thể đưa hệ này về dạng thuần nhất bằng cách thêm một tọa độ luôn bằng 1.

Đặt:

\[
\mathbf{z}_n=
\begin{bmatrix}
\mathbf{x}_n\\1
\end{bmatrix},
\qquad
M=
\begin{bmatrix}
A&\mathbf{b}\\
\mathbf{0}^T&1
\end{bmatrix}.
\]

Khi đó:

\[
\boxed{\mathbf{z}_{n+1}=M\mathbf{z}_n}.
\]

Cụ thể, nếu:

\[
A=
\begin{bmatrix}
2&1\\1&2
\end{bmatrix},
\qquad
\mathbf{b}=
\begin{bmatrix}
1\\3
\end{bmatrix},
\]

thì:

\[
M=
\begin{bmatrix}
2&1&1\\
1&2&3\\
0&0&1
\end{bmatrix}.
\]

Tọa độ cuối giữ nguyên bằng 1, còn hai tọa độ đầu thực hiện đúng hệ ban đầu. Vì đã trở thành hệ thuần nhất, ta có thể dùng:

\[
\mathbf{z}_n=M^n\mathbf{z}_0.
\]

Kỹ thuật thêm tọa độ hằng còn được gọi là **homogenization** của hệ affine.

## 8. Tính lũy thừa ma trận bằng bình phương và nhân

Tính \(A^n\) bằng cách nhân \(A\) với chính nó \(n\) lần cần \(O(n)\) phép nhân ma trận. Có thể giảm số lần nhân bằng phương pháp **lũy thừa nhị phân** (exponentiation by squaring).

Ý tưởng dựa trên hai trường hợp:

\[
A^n=
\begin{cases}
(A^{n/2})^2,& n\text{ chẵn},\\
A(A^{(n-1)/2})^2,& n\text{ lẻ}.
\end{cases}
\]

Mỗi bước giảm số mũ gần một nửa, nên số bước là \(O(\log n)\).

### Mã giả

```text
matrix_power(A, n):
    result = I
    base = A

    while n > 0:
        if n is odd:
            result = result * base
        base = base * base
        n = floor(n / 2)

    return result
```

Trong đó \(I\) là ma trận đơn vị cùng kích thước. Khởi tạo bằng \(I\) bảo đảm khi \(n=0\), kết quả là \(A^0=I\).

### Cài đặt Python

```python
def multiply(A, B):
    rows = len(A)
    inner = len(B)
    cols = len(B[0])

    return [
        [
            sum(A[i][k] * B[k][j] for k in range(inner))
            for j in range(cols)
        ]
        for i in range(rows)
    ]


def matrix_power(A, exponent):
    if exponent < 0:
        raise ValueError("Exponent must be non-negative")

    size = len(A)
    result = [
        [1 if i == j else 0 for j in range(size)]
        for i in range(size)
    ]
    base = A

    while exponent > 0:
        if exponent % 2 == 1:
            result = multiply(result, base)

        base = multiply(base, base)
        exponent //= 2

    return result


Q = [[1, 1], [1, 0]]
n = 10
Qn = matrix_power(Q, n)
F_n = Qn[0][1]

print(F_n)  # 55
```

Hàm trên giả định \(A\) là ma trận vuông và số mũ không âm. Với ma trận \(d\times d\), phép nhân ma trận thông thường cần \(O(d^3)\) phép toán số học. Do đó, cách tính lũy thừa có chi phí \(O(d^3\log n)\) theo mô hình nhân ma trận cơ bản. Nếu kích thước ma trận cố định, chi phí tăng theo số mũ là \(O(\log n)\) phép nhân ma trận. Khi phần tử ma trận là số nguyên lớn, cần tính thêm chi phí theo độ dài bit của chúng.

## 9. Phân tích hệ bằng trị riêng và chéo hóa

Lũy thừa ma trận cho công thức trực tiếp, nhưng đôi khi ta muốn hiểu xu hướng tăng trưởng hoặc tìm công thức đóng. Một công cụ hữu ích là **chéo hóa ma trận**.

Nếu ma trận \(A\) có đủ \(d\) vector riêng độc lập tuyến tính, ta có thể viết:

\[
A=PDP^{-1},
\]

trong đó \(D\) là ma trận đường chéo chứa các trị riêng. Khi đó:

\[
A^n=PD^nP^{-1}.
\]

Vì \(D\) là ma trận đường chéo, việc tính \(D^n\) rất đơn giản: chỉ cần nâng từng phần tử đường chéo lên lũy thừa \(n\).

### Trị riêng nói gì về tăng trưởng?

Với hệ thuần nhất:

\[
\mathbf{x}_{n+1}=A\mathbf{x}_n,
\]

các thành phần trạng thái thường là tổ hợp tuyến tính của những biểu thức liên quan đến lũy thừa các trị riêng. Trị riêng có độ lớn lớn nhất thường chi phối tốc độ tăng trưởng khi hệ có thành phần ban đầu theo hướng vector riêng tương ứng.

- Nếu mọi trị riêng đều có trị tuyệt đối nhỏ hơn 1, các thành phần trạng thái tiến về 0.
- Nếu có trị riêng với trị tuyệt đối lớn hơn 1, trạng thái có thể tăng theo cấp số nhân.
- Nếu trị riêng có trị tuyệt đối bằng 1, hành vi còn phụ thuộc vào trị riêng, vector riêng và cấu trúc khối Jordan.

Đây là mô tả định hướng; trạng thái ban đầu có thể không chứa thành phần theo một số hướng riêng, nên không phải trị riêng nào cũng xuất hiện trong nghiệm cụ thể.

### Nếu ma trận không chéo hóa được

Không phải ma trận nào cũng có đủ vector riêng độc lập. Khi đó có thể dùng dạng Jordan nếu làm việc trên trường thích hợp. Lũy thừa của khối Jordan có thể chứa các thừa số đa thức theo \(n\) nhân với lũy thừa trị riêng, chẳng hạn \(n\lambda^n\). Vì vậy, không được mặc định mọi hệ đều có thể giải bằng cách chỉ nâng các trị riêng lên lũy thừa.

## 10. Định lý Cayley–Hamilton và liên hệ với truy hồi vô hướng

Mọi ma trận vuông \(A\) đều thỏa đa thức đặc trưng của chính nó. Nếu đa thức đặc trưng là:

\[
p(\lambda)=\lambda^d+c_{d-1}\lambda^{d-1}
+\cdots+c_1\lambda+c_0,
\]

thì định lý Cayley–Hamilton cho:

\[
A^d+c_{d-1}A^{d-1}
+\cdots+c_1A+c_0I=0.
\]

Nhân hai vế với vector trạng thái thích hợp và dùng \(\mathbf{x}_n=A^n\mathbf{x}_0\), ta thu được quan hệ truy hồi bậc \(d\) cho các thành phần của vector:

\[
\mathbf{x}_{n+d}
+c_{d-1}\mathbf{x}_{n+d-1}
+\cdots+c_0\mathbf{x}_n=\mathbf{0}.
\]

Do đó, biểu diễn ma trận và truy hồi vô hướng có mối liên hệ hai chiều: một hệ bậc nhất có thể sinh ra các truy hồi vô hướng cho từng thành phần; ngược lại, truy hồi tuyến tính bậc cao có thể được chuyển thành hệ ma trận bậc nhất.

## 11. Hệ số phụ thuộc thời gian

Dạng:

\[
\mathbf{x}_{n+1}=A\mathbf{x}_n
\]

giả định ma trận chuyển không đổi theo \(n\). Nếu quy tắc thay đổi theo từng bước:

\[
\mathbf{x}_{n+1}=A_n\mathbf{x}_n,
\]

thì:

\[
\mathbf{x}_n=A_{n-1}A_{n-2}\cdots A_1A_0\mathbf{x}_0.
\]

Thứ tự nhân rất quan trọng vì phép nhân ma trận nói chung không giao hoán. Không thể thay tích này bằng \(A^n\) nếu các ma trận chuyển khác nhau, trừ khi có thêm điều kiện cho phép.

Nếu các ma trận lặp lại theo chu kỳ hoặc có cấu trúc đặc biệt, ta có thể nhóm nhiều bước thành một ma trận chuyển khối rồi dùng lũy thừa ma trận cho các chu kỳ đầy đủ.

## 12. Ứng dụng trong khoa học máy tính

### Mô hình chuyển trạng thái

Một hệ thống hữu hạn có thể có vector biểu diễn số lượng hoặc xác suất ở mỗi trạng thái. Ma trận chuyển mô tả cách trạng thái thay đổi sau một bước. Lặp nhiều bước tương ứng với nhân nhiều lần ma trận chuyển.

Ví dụ, mô hình một tiến trình có các trạng thái *Ready*, *Running*, *Waiting* có thể dùng ma trận để mô tả số lượng tiến trình chuyển giữa các trạng thái trong mỗi chu kỳ. Nếu dùng xác suất chuyển trạng thái với vector xác suất dạng cột, ta có thể đặt phần tử \(A_{ij}\) là xác suất chuyển từ trạng thái \(j\) sang trạng thái \(i\); khi đó tổng mỗi cột của ma trận bằng 1.

### Đếm số đường đi trong đồ thị

Với ma trận kề \(A\) của một đồ thị, phần tử \((A^k)_{ij}\) bằng số lộ trình (walk, dãy cạnh liên tiếp có thể lặp đỉnh hoặc cạnh) có độ dài \(k\) từ đỉnh \(i\) đến đỉnh \(j\), trong đồ thị có hướng hoặc vô hướng được biểu diễn bởi ma trận kề tương ứng.

Vì vậy, lũy thừa ma trận có thể trả lời câu hỏi đếm lộ trình với độ dài cố định. Khi số bước lớn, bình phương và nhân giúp tính nhanh hơn việc nhân tuần tự \(k\) lần.

### Tính toán modulo

Trong nhiều bài toán, kết quả cần lấy modulo \(m\) để giữ số nhỏ. Có thể thực hiện phép nhân ma trận modulo \(m\):

\[
(AB)_{ij}
=\left(\sum_k A_{ik}B_{kj}\right)\bmod m.
\]

Vì phép cộng và nhân modulo bảo toàn đồng dư, ta có thể lấy modulo sau từng phép nhân mà không làm thay đổi kết quả cuối cùng modulo \(m\). Đây là kỹ thuật thường dùng để tính Fibonacci hoặc số cách đi theo quy tắc truy hồi với chỉ số rất lớn.

### Phân tích thuật toán đệ quy

Một số thuật toán có nhiều đại lượng thay đổi đồng thời theo kích thước đầu vào hoặc theo độ sâu đệ quy. Biểu diễn vector giúp mô tả chúng bằng hệ tuyến tính. Ma trận chuyển có thể làm rõ số bước, số trạng thái hoặc số lời gọi được sinh ra ở từng tầng.

Không phải mọi truy hồi đều có dạng tuyến tính với hệ số hằng. Các truy hồi có phép lấy min/max, tích giữa các trạng thái, hệ số phụ thuộc \(n\), hoặc phép chia nguyên cần phương pháp phân tích khác hoặc biến đổi bổ sung trước khi dùng trực tiếp lũy thừa ma trận.

## 13. Quy trình xây dựng biểu diễn ma trận

Khi chuyển một bài toán truy hồi sang dạng ma trận, có thể làm theo các bước:

1. **Liệt kê các đại lượng trạng thái.** Xác định những giá trị cần giữ lại để tính bước kế tiếp.
2. **Chọn vector trạng thái.** Sắp xếp các đại lượng theo một quy ước nhất quán, thường là vector cột.
3. **Đưa từng phương trình về tổ hợp tuyến tính.** Xác định hệ số của từng thành phần trạng thái.
4. **Lập ma trận chuyển.** Mỗi hàng biểu diễn phương trình cập nhật của một thành phần mới.
5. **Ghi trạng thái ban đầu.** Đảm bảo thứ tự các phần tử khớp với vector đã chọn.
6. **Kiểm tra một hoặc hai bước đầu.** So sánh phép nhân ma trận với phép tính trực tiếp từ hệ ban đầu.
7. **Chọn cách tính trạng thái ở bước lớn.** Dùng lũy thừa nhị phân, chéo hóa hoặc phương pháp phù hợp với cấu trúc ma trận.

Với truy hồi bậc cao, cần đặc biệt chú ý số mũ ma trận và chỉ số bắt đầu. Nếu vector ban đầu là \([a_{k-1},\ldots,a_0]^T\), thì vector chứa \(a_n\) ở đầu được tính bằng \(C^{n-k+1}\), không phải mặc định \(C^n\).

## 14. Những lỗi thường gặp

| Lỗi | Cách hiểu đúng |
|---|---|
| Đảo hàng và cột của vector trạng thái | Chọn một quy ước, rồi giữ nhất quán thứ tự nhân ma trận. |
| Đặt sai hệ số trong ma trận chuyển | Hàng thứ \(i\) phải khớp chính xác phương trình cập nhật của thành phần thứ \(i\). |
| Quên điều kiện ban đầu | Ma trận chuyển chỉ mô tả quy tắc; vector ban đầu xác định nghiệm cụ thể. |
| Sai số mũ khi chuyển truy hồi bậc \(k\) | Ghi rõ vector nào ứng với chỉ số nào trước khi xác định số lần chuyển. |
| Dùng \(A^n\) khi ma trận thay đổi theo bước | Với \(A_n\), phải dùng tích ma trận theo đúng thứ tự. |
| Cho rằng mọi ma trận đều chéo hóa được | Cần đủ vector riêng độc lập; nếu không, có thể cần dạng Jordan hoặc phương pháp khác. |
| Nghĩ phép nhân ma trận có tính giao hoán | Nói chung \(AB\ne BA\), nên thứ tự các phép chuyển không thể tùy ý đổi. |
| Dùng lũy thừa tuyến tính cho số mũ rất lớn | Bình phương và nhân giảm số phép nhân ma trận xuống \(O(\log n)\). |
| Quên ma trận đơn vị khi số mũ bằng 0 | \(A^0=I\), vì vậy thuật toán lũy thừa cần khởi tạo kết quả bằng \(I\). |

## 15. Tự kiểm tra

**Câu 1.** Viết hệ sau dưới dạng ma trận:

\[
\begin{cases}
x_{n+1}=3x_n+2y_n,\\
y_{n+1}=x_n-y_n.
\end{cases}
\]

**Gợi ý:** Dùng vector cột \([x_n,y_n]^T\) và ma trận chuyển có hai hàng lần lượt là \([3,2]\) và \([1,-1]\).

**Câu 2.** Nếu \(\mathbf{x}_{n+1}=A\mathbf{x}_n\), công thức trạng thái sau \(n\) bước là gì?

**Gợi ý:** \(\mathbf{x}_n=A^n\mathbf{x}_0\).

**Câu 3.** Vì sao truy hồi bậc ba cần vector trạng thái có ba thành phần?

**Gợi ý:** Để tính số hạng mới, cần giữ ba số hạng liên tiếp trước đó; vector trạng thái chứa đủ thông tin này.

**Câu 4.** Ma trận companion của truy hồi \(a_n=4a_{n-1}-3a_{n-2}\) là gì?

**Gợi ý:** \(\begin{bmatrix}4&-3\\1&0\end{bmatrix}\).

**Câu 5.** Hệ \(\mathbf{x}_{n+1}=A\mathbf{x}_n+\mathbf{b}\) có thể chuyển thành hệ thuần nhất bằng cách nào?

**Gợi ý:** Thêm tọa độ luôn bằng 1 vào vector trạng thái và thêm cột \(\mathbf{b}\), hàng cuối có các số 0 và 1.

**Câu 6.** Tại sao bình phương và nhân tính được \(A^n\) với số bước logarithm theo \(n\)?

**Gợi ý:** Mỗi vòng lặp chia số mũ cho 2, đồng thời bình phương ma trận cơ sở.

**Câu 7.** Phần tử \((A^k)_{ij}\) có ý nghĩa gì nếu \(A\) là ma trận kề của đồ thị?

**Gợi ý:** Đó là số lộ trình độ dài \(k\) từ đỉnh \(i\) đến đỉnh \(j\), cho phép lặp đỉnh hoặc cạnh.

## 16. Kết nối với các chủ đề tiếp theo

Biểu diễn ma trận biến một hệ truy hồi tuyến tính thành quy tắc chuyển trạng thái thống nhất. Vector trạng thái gom các giá trị cần thiết, ma trận chuyển mô tả một bước, còn lũy thừa ma trận mô tả nhiều bước. Truy hồi vô hướng bậc cao cũng có thể được đưa về hệ bậc nhất bằng ma trận companion.

Trong khoa học máy tính, phương pháp này hỗ trợ tính nhanh dãy truy hồi, đếm đường đi trong đồ thị, mô hình hóa trạng thái và tính toán modulo. Khi áp dụng, hãy xác định rõ trạng thái, thứ tự vector, ma trận chuyển và điều kiện ban đầu; sau đó kiểm tra vài bước đầu trước khi dùng lũy thừa ma trận cho chỉ số lớn.
