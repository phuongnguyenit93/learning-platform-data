# Hệ truy hồi và cách biểu diễn bằng ma trận

Một đại lượng có thể phụ thuộc đồng thời vào nhiều đại lượng ở bước trước. Ví dụ, số đối tượng ở hai trạng thái có thể thay đổi theo hệ:

$$
\begin{cases}
x_n=2x_{n-1}+y_{n-1},\\
y_n=x_{n-1}+2y_{n-1}.
\end{cases}
$$

Nếu theo dõi từng phương trình riêng, ta dễ bỏ sót sự liên hệ giữa chúng. Biểu diễn bằng ma trận gom toàn bộ thông tin cần thiết thành một **vector trạng thái** và mô tả mỗi bước bằng một **ma trận chuyển**.

Cách nhìn này kết nối truy hồi với đại số tuyến tính, mô hình trạng thái, đếm tổ hợp và lũy thừa nhanh. Nó cũng giúp chuyển một truy hồi bậc cao của một dãy thành một hệ truy hồi bậc một của nhiều thành phần.

Sau bài học này, bạn có thể:

- Chọn vector trạng thái và lập ma trận chuyển đúng chiều.
- Viết nghiệm hệ tuyến tính hệ số hằng dưới dạng lũy thừa ma trận.
- Biểu diễn truy hồi bậc cao và truy hồi có số hạng hằng bằng trạng thái mở rộng.
- Dùng lũy thừa nhanh để tính trạng thái ở bước xa.
- Kiểm soát điều kiện đầu, thứ tự phép nhân, cập nhật đồng thời và mô hình chi phí.

## 1. Vector trạng thái phải chứa đủ thông tin

Giả sử ở bước \(n\), ta cần theo dõi hai giá trị \(x_n,y_n\). Đặt vector cột:

$$
\mathbf v_n=
\begin{pmatrix}
x_n\\y_n
\end{pmatrix}.
$$

Một trạng thái tốt chứa đủ thông tin để tính bước tiếp theo mà không cần quay lại toàn bộ lịch sử.

Với hệ:

$$
\begin{cases}
x_n=2x_{n-1}+y_{n-1},\\
y_n=x_{n-1}+2y_{n-1},
\end{cases}
$$

hai giá trị \(x_{n-1},y_{n-1}\) là đủ. Ta viết:

$$
\begin{pmatrix}
x_n\\y_n
\end{pmatrix}
=
\begin{pmatrix}
2&1\\
1&2
\end{pmatrix}
\begin{pmatrix}
x_{n-1}\\y_{n-1}
\end{pmatrix}.
$$

Đặt:

$$
A=\begin{pmatrix}2&1\\1&2\end{pmatrix},
$$

hệ trở thành:

$$
\boxed{\mathbf v_n=A\mathbf v_{n-1}}.
$$

### 1.1. Mỗi hàng là một phương trình của trạng thái mới

Trong tích \(A\mathbf v\):

- Hàng thứ nhất tạo thành phần thứ nhất của trạng thái mới.
- Hàng thứ hai tạo thành phần thứ hai.
- Cột thứ \(j\) chứa các hệ số lấy từ thành phần thứ \(j\) của trạng thái cũ.

Cụ thể:

$$
\begin{pmatrix}
a&b\\c&d
\end{pmatrix}
\begin{pmatrix}x\\y\end{pmatrix}
=
\begin{pmatrix}
ax+by\\cx+dy
\end{pmatrix}.
$$

Trong toàn bài, ta dùng vector cột và nhân ma trận ở bên trái. Nếu dùng vector hàng, công thức phải được chuyển tương ứng; không nên trộn hai quy ước.

### 1.2. Kiểm tra một bước để phát hiện sai thứ tự

Cho \(\mathbf v_0=(1,0)^{\mathsf T}\). Khi đó:

$$
\mathbf v_1=A\mathbf v_0
=\begin{pmatrix}2\\1\end{pmatrix},
$$

$$
\mathbf v_2=A\mathbf v_1
=\begin{pmatrix}5\\4\end{pmatrix}.
$$

Các kết quả này cũng thu được khi thế trực tiếp vào hai phương trình. Việc kiểm tra một bước giúp phát hiện lỗi đặt hàng, cột hoặc đảo thứ tự thành phần trước khi tính lũy thừa lớn.

## 2. Từ một bước chuyển đến lũy thừa ma trận

Nếu cùng một ma trận \(A\) được dùng ở mọi bước:

$$
\mathbf v_1=A\mathbf v_0,
$$

$$
\mathbf v_2=A\mathbf v_1=A^2\mathbf v_0,
$$

$$
\mathbf v_3=A\mathbf v_2=A^3\mathbf v_0.
$$

Tổng quát:

$$
\boxed{\mathbf v_n=A^n\mathbf v_0}.
$$

Ở đây \(A^n\) là tích của \(n\) bản sao ma trận \(A\), không phải phép nâng từng phần tử của \(A\) lên lũy thừa \(n\).

Ví dụ:

$$
\begin{pmatrix}2&1\\1&2\end{pmatrix}^2
=
\begin{pmatrix}5&4\\4&5\end{pmatrix},
$$

không phải \(\begin{pmatrix}4&1\\1&4\end{pmatrix}\).

### 2.1. Vai trò của ma trận đơn vị

Ta quy ước \(A^0=I\), với \(I\) là ma trận đơn vị cùng kích thước. Nhờ đó:

$$
\mathbf v_0=A^0\mathbf v_0=I\mathbf v_0.
$$

Công thức bao phủ cả bước khởi đầu và không cần xử lý nó như một ngoại lệ về toán học.

### 2.2. Chứng minh bằng quy nạp

Cơ sở \(n=0\) đúng vì \(A^0=I\). Nếu \(\mathbf v_n=A^n\mathbf v_0\), thì:

$$
\mathbf v_{n+1}
=A\mathbf v_n
=A A^n\mathbf v_0
=A^{n+1}\mathbf v_0.
$$

Vậy công thức đúng với mọi \(n\ge0\).

Không cần \(A\) khả nghịch để tính các bước về phía trước. Tính khả nghịch chỉ trở thành điều kiện cần xét nếu muốn khôi phục trạng thái trước từ trạng thái sau một cách duy nhất.

## 3. Giải một hệ bằng cách đổi các đại lượng theo dõi

Xét lại:

$$
\mathbf v_n=
\begin{pmatrix}2&1\\1&2\end{pmatrix}\mathbf v_{n-1},
\qquad
\mathbf v_0=\begin{pmatrix}1\\0\end{pmatrix}.
$$

Ta đặt:

$$
s_n=x_n+y_n,\qquad d_n=x_n-y_n.
$$

Cộng hai phương trình truy hồi:

$$
s_n=3x_{n-1}+3y_{n-1}=3s_{n-1}.
$$

Trừ hai phương trình:

$$
d_n=x_{n-1}-y_{n-1}=d_{n-1}.
$$

Vì \(s_0=d_0=1\):

$$
s_n=3^n,\qquad d_n=1.
$$

Khôi phục hai thành phần ban đầu:

$$
x_n=\frac{s_n+d_n}{2}=\frac{3^n+1}{2},
$$

$$
y_n=\frac{s_n-d_n}{2}=\frac{3^n-1}{2}.
$$

Dù hệ có hai thành phần phụ thuộc nhau, việc chọn tổng và hiệu đã tạo hai truy hồi độc lập. Đây là một ví dụ cụ thể của việc đổi cơ sở trong không gian trạng thái.

### Liên hệ với chéo hóa

Đặt:

$$
P=\begin{pmatrix}1&1\\1&-1\end{pmatrix},
\qquad
D=\begin{pmatrix}3&0\\0&1\end{pmatrix}.
$$

Ta có:

$$
A=PDP^{-1},\qquad
P^{-1}=\frac12\begin{pmatrix}1&1\\1&-1\end{pmatrix}.
$$

Do các cặp \(P^{-1}P\) ở giữa triệt tiêu:

$$
A^n=PD^nP^{-1}.
$$

Vì \(D\) là ma trận đường chéo:

$$
D^n=\begin{pmatrix}3^n&0\\0&1\end{pmatrix},
$$

nên:

$$
A^n=\frac12
\begin{pmatrix}
3^n+1&3^n-1\\
3^n-1&3^n+1
\end{pmatrix}.
$$

Nhân với \(\mathbf v_0\) cho đúng công thức của \(x_n,y_n\). Không phải mọi ma trận đều chéo hóa được; phương pháp lũy thừa nhanh ở phần sau không đòi hỏi giả thiết này.

## 4. Truy hồi bậc cao thành hệ bậc một

Một truy hồi bậc hai:

$$
a_n=c_1a_{n-1}+c_2a_{n-2}
$$

phụ thuộc hai giá trị trước. Ta đưa cả hai vào trạng thái:

$$
\mathbf v_n=
\begin{pmatrix}a_n\\a_{n-1}\end{pmatrix}.
$$

Khi đó:

$$
\begin{pmatrix}a_n\\a_{n-1}\end{pmatrix}
=
\begin{pmatrix}
c_1&c_2\\
1&0
\end{pmatrix}
\begin{pmatrix}a_{n-1}\\a_{n-2}\end{pmatrix}.
$$

Hàng đầu tính giá trị mới. Hàng sau dịch giá trị cũ xuống một vị trí để giữ lại phần lịch sử cần cho bước tiếp theo.

Nếu biết \(a_0,a_1\), trạng thái đã biết là:

$$
\mathbf v_1=\begin{pmatrix}a_1\\a_0\end{pmatrix}.
$$

Do đó:

$$
\boxed{\mathbf v_n=C^{n-1}\mathbf v_1\qquad(n\ge1)}.
$$

Số mũ là \(n-1\), vì trạng thái ban đầu nằm ở chỉ số 1. Không phải mọi mô hình đều bắt đầu từ \(\mathbf v_0\).

### 4.1. Dạng tổng quát bậc k

Với:

$$
a_n=c_1a_{n-1}+\cdots+c_ka_{n-k}\qquad(n\ge k),
$$

đặt:

$$
\mathbf v_n=
\begin{pmatrix}
a_n\\a_{n-1}\\\vdots\\a_{n-k+1}
\end{pmatrix}.
$$

Ma trận chuyển, thường gọi là ma trận đồng hành, là:

$$
C=
\begin{pmatrix}
c_1&c_2&\cdots&c_{k-1}&c_k\\
1&0&\cdots&0&0\\
0&1&\cdots&0&0\\
\vdots&\vdots&\ddots&\vdots&\vdots\\
0&0&\cdots&1&0
\end{pmatrix}.
$$

Với trạng thái khởi đầu \(\mathbf v_{k-1}\) lấy từ \(k\) điều kiện đầu:

$$
\boxed{\mathbf v_n=C^{n-k+1}\mathbf v_{k-1}\qquad(n\ge k-1)}.
$$

Như vậy, việc tăng số chiều trạng thái đã biến truy hồi nhiều bước trước thành một hệ chỉ phụ thuộc một trạng thái trước.

## 5. Fibonacci dưới dạng ma trận

Với \(F_0=0\), \(F_1=1\), \(F_{n+1}=F_n+F_{n-1}\), chọn:

$$
\mathbf u_n=
\begin{pmatrix}F_{n+1}\\F_n\end{pmatrix}.
$$

Trạng thái đầu là \(\mathbf u_0=(1,0)^{\mathsf T}\), và:

$$
\mathbf u_n=
\begin{pmatrix}1&1\\1&0\end{pmatrix}\mathbf u_{n-1}
\qquad(n\ge1).
$$

Do đó:

$$
\begin{pmatrix}F_{n+1}\\F_n\end{pmatrix}
=
\begin{pmatrix}1&1\\1&0\end{pmatrix}^n
\begin{pmatrix}1\\0\end{pmatrix}.
$$

Với \(n\ge1\), còn có đẳng thức:

$$
\begin{pmatrix}1&1\\1&0\end{pmatrix}^n
=
\begin{pmatrix}
F_{n+1}&F_n\\
F_n&F_{n-1}
\end{pmatrix}.
$$

Điều kiện \(n\ge1\) tránh việc dùng chỉ số \(F_{-1}\) khi chưa định nghĩa mở rộng dãy. Tại \(n=0\), lũy thừa ma trận là \(I\) và công thức vector vẫn đúng.

Ví dụ:

$$
\begin{pmatrix}1&1\\1&0\end{pmatrix}^{10}
=
\begin{pmatrix}89&55\\55&34\end{pmatrix}.
$$

Nhân với \((1,0)^{\mathsf T}\), ta đọc được \(F_{11}=89\), \(F_{10}=55\).

### Liên hệ với phương trình đặc trưng

Với ma trận chuyển Fibonacci:

$$
\det(\lambda I-C)=\lambda^2-\lambda-1.
$$

Đây cũng là đa thức đặc trưng của truy hồi Fibonacci. Tổng quát, đa thức đặc trưng của ma trận đồng hành tương ứng với đa thức đặc trưng của truy hồi bậc cao. Hai cách biểu diễn mô tả cùng một cấu trúc, một bên qua các giá trị dãy, một bên qua chuyển động của vector trạng thái.

## 6. Hệ có số hạng hằng: thêm một thành phần cố định

Một hệ dạng:

$$
\mathbf v_n=A\mathbf v_{n-1}+\mathbf b
$$

là một chuyển đổi affine: ngoài phần tuyến tính còn có vector hằng \(\mathbf b\).

Nếu khai triển trực tiếp:

$$
\mathbf v_n=A^n\mathbf v_0+
\sum_{j=0}^{n-1}A^j\mathbf b.
$$

Có thể đưa hệ về dạng nhân ma trận thuần nhất bằng cách thêm thành phần 1:

$$
\widetilde{\mathbf v}_n=
\begin{pmatrix}\mathbf v_n\\1\end{pmatrix}.
$$

Khi đó:

$$
\begin{pmatrix}\mathbf v_n\\1\end{pmatrix}
=
\begin{pmatrix}
A&\mathbf b\\
\mathbf 0^{\mathsf T}&1
\end{pmatrix}
\begin{pmatrix}\mathbf v_{n-1}\\1\end{pmatrix}.
$$

Hàng cuối bảo đảm thành phần bổ sung luôn bằng 1. Cột \(\mathbf b\) nhân với thành phần đó để tạo số hạng hằng ở mỗi bước.

### Ví dụ một biến

Cho:

$$
x_n=2x_{n-1}+3,\qquad x_0=1.
$$

Ta viết:

$$
\begin{pmatrix}x_n\\1\end{pmatrix}
=
\begin{pmatrix}2&3\\0&1\end{pmatrix}^n
\begin{pmatrix}1\\1\end{pmatrix}.
$$

Khai triển hoặc tính tổng hình học cho:

$$
x_n=2^n+3\sum_{j=0}^{n-1}2^j
=4\cdot2^n-3.
$$

Không được bỏ số hạng \(+3\) rồi dùng riêng ma trận một chiều \((2)\); như vậy sẽ mô hình hóa một truy hồi khác.

## 7. Đếm bằng trạng thái: chuỗi nhị phân không có hai số 1 liên tiếp

Ta muốn đếm các chuỗi độ dài \(n\) trên bảng chữ cái \(\{0,1\}\) không chứa `11`.

Chọn hai trạng thái:

- \(z_n\): số chuỗi hợp lệ kết thúc bằng 0; riêng ở độ dài 0, quy ước chuỗi rỗng nằm trong trạng thái này.
- \(o_n\): số chuỗi hợp lệ kết thúc bằng 1.

Điều kiện đầu:

$$
z_0=1,\qquad o_0=0.
$$

Để tạo một chuỗi kết thúc bằng 0, có thể thêm 0 vào mọi chuỗi hợp lệ cũ:

$$
z_n=z_{n-1}+o_{n-1}.
$$

Để tạo chuỗi kết thúc bằng 1, chỉ được thêm 1 sau trạng thái không kết thúc bằng 1:

$$
o_n=z_{n-1}.
$$

Vậy:

$$
\begin{pmatrix}z_n\\o_n\end{pmatrix}
=
\begin{pmatrix}1&1\\1&0\end{pmatrix}^n
\begin{pmatrix}1\\0\end{pmatrix}.
$$

Tổng số chuỗi là \(z_n+o_n\). Các giá trị đầu:

| \(n\) | \(z_n\) | \(o_n\) | Tổng |
| --- | --- | --- | --- |
| 0 | 1 | 0 | 1 |
| 1 | 1 | 1 | 2 |
| 2 | 2 | 1 | 3 |
| 3 | 3 | 2 | 5 |
| 4 | 5 | 3 | 8 |

Ma trận không chỉ là cách ghi gọn phương trình: nó xuất phát từ những chuyển trạng thái được phép. Đổi bài toán hoặc đổi quy tắc hợp lệ có thể làm thay đổi số trạng thái và ma trận chuyển.

## 8. Ma trận chuyển xác suất và hướng của các hệ số

Giả sử một đối tượng ở một trong hai trạng thái: hoạt động hoặc nghỉ. Mỗi bước:

- Nếu đang hoạt động, xác suất tiếp tục hoạt động là 0.9, chuyển sang nghỉ là 0.1.
- Nếu đang nghỉ, xác suất chuyển sang hoạt động là 0.3, tiếp tục nghỉ là 0.7.

Đặt vector xác suất cột:

$$
\mathbf p_n=
\begin{pmatrix}
p_n^{\text{hoạt động}}\\p_n^{\text{nghỉ}}
\end{pmatrix}.
$$

Khi các xác suất chuyển giữ nguyên và bước tiếp theo chỉ phụ thuộc trạng thái hiện tại:

$$
\mathbf p_n=P\mathbf p_{n-1},
\qquad
P=\begin{pmatrix}0.9&0.3\\0.1&0.7\end{pmatrix}.
$$

Phần tử \(P_{ij}\) là xác suất chuyển **từ trạng thái \(j\) sang trạng thái \(i\)**. Vì dùng vector cột, tổng mỗi cột của \(P\) bằng 1. Đây là điểm dễ bị đảo nếu quen với quy ước vector hàng.

Nếu bắt đầu chắc chắn ở trạng thái hoạt động:

$$
\mathbf p_0=\begin{pmatrix}1\\0\end{pmatrix},
\quad
\mathbf p_1=\begin{pmatrix}0.9\\0.1\end{pmatrix},
\quad
\mathbf p_2=\begin{pmatrix}0.84\\0.16\end{pmatrix}.
$$

Một phân phối không thay đổi qua bước chuyển thỏa \(\boldsymbol\pi=P\boldsymbol\pi\), với các thành phần không âm và tổng bằng 1. Trong ví dụ này:

$$
\boldsymbol\pi=\begin{pmatrix}0.75\\0.25\end{pmatrix}.
$$

Có thể kiểm tra trực tiếp bằng phép nhân. Riêng với trạng thái đầu đã cho, đặt \(x_n=p_n^{\text{hoạt động}}\), ta có:

$$
x_n=0.9x_{n-1}+0.3(1-x_{n-1})
=0.6x_{n-1}+0.3.
$$

Suy ra:

$$
x_n=0.75+0.25(0.6)^n\longrightarrow0.75.
$$

Cách biểu diễn ma trận dùng được cho cả số đếm và xác suất, nhưng ý nghĩa của phần tử ma trận và các điều kiện như tổng cột bằng 1 phải được xác định theo mô hình.

## 9. Tính lũy thừa ma trận bằng bình phương liên tiếp

Tính \(A^n\) bằng cách nhân thêm \(A\) từng lần cần số phép nhân ma trận tuyến tính theo \(n\). Bình phương liên tiếp sử dụng biểu diễn nhị phân của số mũ để giảm số phép nhân xuống \(O(\log n)\).

Mã giả:

```text
function matrixPower(A, n):
    require A is square and n is a nonnegative integer
    result = identity matrix with the same size as A
    base = A
    exponent = n

    while exponent > 0:
        if exponent is odd:
            result = result * base
        base = base * base
        exponent = floor(exponent / 2)

    return result
```

Sau đó tính:

```text
state = matrixPower(A, n) * initialState
```

Nếu trạng thái khởi đầu được cho ở chỉ số \(s\), số mũ phải là \(n-s\).

### 9.1. Bất biến giải thích tính đúng

Tại đầu mỗi vòng, có thể duy trì:

$$
\text{result}\cdot\text{base}^{\text{exponent}}=A^n.
$$

Khi số mũ chẵn, chuyển một nửa số mũ sang bình phương của `base`. Khi số mũ lẻ, tách ra thêm một thừa số `base` đưa vào `result`, rồi xử lý phần chẵn còn lại.

Khi `exponent` bằng 0, vế trái chỉ còn `result`, nên kết quả là \(A^n\). Lập luận dùng tính kết hợp và quy tắc lũy thừa của cùng một ma trận; nó không giả sử mọi ma trận đều giao hoán.

### 9.2. Chi phí tính toán

Với ma trận đặc kích thước \(d\times d\), phép nhân theo ba vòng lặp thông thường cần \(O(d^3)\) phép toán số học. Vì vậy lũy thừa nhanh cần:

$$
O(d^3\log n)
$$

phép toán số học cho \(n\ge2\). Nếu \(d\) cố định, đây là \(O(\log n)\) phép toán số học, sau đó thêm phép nhân ma trận với vector.

Nếu các số nguyên tăng rất lớn, một phép cộng hay nhân không nhất thiết có chi phí hằng số theo số bit. Do đó không được tự chuyển cận số phép toán số học thành thời gian thực \(O(\log n)\) trong mọi mô hình.

Khi chỉ cần kết quả theo modulo một số nguyên dương \(M\), có thể thực hiện phép nhân ma trận trong số học modulo. Cách triển khai vẫn cần tránh tràn ở các phép nhân trung gian hoặc dùng kiểu số phù hợp.

## 10. Cập nhật đồng thời và thứ tự phép nhân

### 10.1. Các phương trình dùng cùng trạng thái cũ

Với hệ \(x'=2x+y\), \(y'=x+2y\), cách cập nhật sau là sai:

```text
x = 2 * x + y
y = x + 2 * y
```

Dòng thứ hai đã dùng \(x\) mới. Chẳng hạn, từ \((x,y)=(1,0)\), nó tạo \((2,2)\), trong khi hệ đúng tạo \((2,1)\).

Cần dùng biến tạm hoặc một phép gán đồng thời có ngữ nghĩa phù hợp:

```text
nextX = 2 * x + y
nextY = x + 2 * y
x = nextX
y = nextY
```

Phép nhân ma trận mô tả cập nhật từ toàn bộ trạng thái cũ sang toàn bộ trạng thái mới.

### 10.2. Ma trận có thể không giao hoán

Nếu mỗi bước có một ma trận khác nhau:

$$
\mathbf v_n=A_n\mathbf v_{n-1},
$$

thì:

$$
\mathbf v_n=A_nA_{n-1}\cdots A_1\mathbf v_0.
$$

Ma trận của bước đầu tiên nằm gần vector ban đầu nhất, ở bên phải. Nói chung không được đổi thứ tự.

Ví dụ:

$$
A=\begin{pmatrix}1&1\\0&1\end{pmatrix},
\qquad
B=\begin{pmatrix}1&0\\1&1\end{pmatrix}.
$$

Ta có:

$$
AB=\begin{pmatrix}2&1\\1&1\end{pmatrix},
\qquad
BA=\begin{pmatrix}1&1\\1&2\end{pmatrix}.
$$

Do đó \(AB\ne BA\). Công thức \(A^n\mathbf v_0\) chỉ áp dụng trực tiếp khi mọi bước dùng cùng ma trận \(A\).

## 11. Đọc tăng trưởng từ ma trận cần thêm điều kiện

Các trị riêng của ma trận liên hệ với các thành phần lũy thừa trong nghiệm, nhưng không thể chỉ nhìn trị riêng lớn nhất rồi kết luận ngay về mọi trạng thái ban đầu.

Ví dụ:

$$
A=\begin{pmatrix}3&0\\0&2\end{pmatrix},
\qquad
\mathbf v_0=\begin{pmatrix}0\\1\end{pmatrix}.
$$

Khi đó:

$$
\mathbf v_n=\begin{pmatrix}0\\2^n\end{pmatrix}.
$$

Trị riêng 3 có trong ma trận nhưng không xuất hiện trong diễn biến từ trạng thái đầu này.

Mặt khác, một ma trận không chéo hóa được có thể tạo thêm hệ số đa thức theo số bước. Chẳng hạn:

$$
J=\begin{pmatrix}1&1\\0&1\end{pmatrix}
\quad\Longrightarrow\quad
J^n=\begin{pmatrix}1&n\\0&1\end{pmatrix}.
$$

Dù các trị riêng đều bằng 1, từ trạng thái \((0,1)^{\mathsf T}\), ta thu được \((n,1)^{\mathsf T}\), có một thành phần tăng tuyến tính.

Để phân tích tăng trưởng, cần xét cấu trúc ma trận, trạng thái đầu và thành phần đầu ra muốn đọc. Nếu mục tiêu chỉ là tính trạng thái, phương pháp lũy thừa nhanh vẫn áp dụng mà không cần giải toàn bộ bài toán trị riêng.

## 12. Bài tập tự kiểm tra

### Bài 1 — Lập ma trận và tính hai bước

Cho:

$$
\begin{cases}
x_n=3x_{n-1}+2y_{n-1},\\
y_n=x_{n-1}+2y_{n-1},
\end{cases}
\qquad x_0=1,\ y_0=0.
$$

Lập ma trận chuyển, tính \(\mathbf v_1\) và \(\mathbf v_2\).

### Bài 2 — Truy hồi bậc ba

Cho:

$$
a_n=2a_{n-1}-a_{n-2}+4a_{n-3},
$$

$$
a_0=1,\qquad a_1=0,\qquad a_2=2.
$$

Chọn trạng thái \((a_n,a_{n-1},a_{n-2})^{\mathsf T}\), lập ma trận chuyển và viết công thức tính \(\mathbf v_5\) từ trạng thái đầu đã biết.

### Bài 3 — Thêm số hạng hằng

Biểu diễn \(x_n=3x_{n-1}+2\), \(x_0=0\), bằng ma trận \(2\times2\). Tìm công thức \(x_n\).

### Bài 4 — Hướng chuyển xác suất

Dùng ma trận xác suất \(P\) của bài, nhưng bắt đầu từ trạng thái nghỉ với xác suất 1. Tính phân phối sau một và hai bước.

### Bài 5 — Đếm chuỗi

Dùng hai trạng thái đã xây dựng để tính số chuỗi nhị phân độ dài 4 không chứa `11`. Nêu riêng số chuỗi ở mỗi trạng thái cuối.

### Bài 6 — Ma trận thay đổi theo bước

Nếu \(\mathbf v_1=A_1\mathbf v_0\), \(\mathbf v_2=A_2\mathbf v_1\), tích nào đúng: \(A_1A_2\mathbf v_0\) hay \(A_2A_1\mathbf v_0\)? Vì sao?

### Bài 7 — Cập nhật tại chỗ

Với hệ \(x'=2x+y\), \(y'=x+2y\), giải thích vì sao hai phép gán tuần tự không dùng biến tạm có thể mô tả một hệ khác.

### Bài 8 — Trạng thái đầu và tăng trưởng

Với \(A=\operatorname{diag}(3,2)\), hãy so sánh diễn biến từ hai trạng thái đầu \((1,0)^{\mathsf T}\) và \((0,1)^{\mathsf T}\).

### Gợi ý và đáp án

**Bài 1.**

$$
A=\begin{pmatrix}3&2\\1&2\end{pmatrix},
\quad
\mathbf v_1=\begin{pmatrix}3\\1\end{pmatrix},
\quad
\mathbf v_2=\begin{pmatrix}11\\5\end{pmatrix}.
$$

**Bài 2.**

$$
C=\begin{pmatrix}2&-1&4\\1&0&0\\0&1&0\end{pmatrix},
\qquad
\mathbf v_2=\begin{pmatrix}2\\0\\1\end{pmatrix}.
$$

Từ chỉ số 2 đến 5 có ba bước, nên \(\mathbf v_5=C^3\mathbf v_2\).

**Bài 3.**

$$
\begin{pmatrix}x_n\\1\end{pmatrix}
=\begin{pmatrix}3&2\\0&1\end{pmatrix}^n
\begin{pmatrix}0\\1\end{pmatrix}.
$$

Do \(x_n=2\sum_{j=0}^{n-1}3^j\), ta có \(x_n=3^n-1\), kể cả \(n=0\).

**Bài 4.** Với \(\mathbf p_0=(0,1)^{\mathsf T}\):

$$
\mathbf p_1=\begin{pmatrix}0.3\\0.7\end{pmatrix},
\qquad
\mathbf p_2=\begin{pmatrix}0.48\\0.52\end{pmatrix}.
$$

**Bài 5.** \(z_4=5\), \(o_4=3\), tổng cộng 8 chuỗi.

**Bài 6.** \(\mathbf v_2=A_2(A_1\mathbf v_0)=A_2A_1\mathbf v_0\). Bước gần trạng thái đầu nhất được thực hiện trước; không đổi thứ tự vì phép nhân ma trận nói chung không giao hoán.

**Bài 7.** Sau phép gán cho \(x\), giá trị cũ đã bị ghi đè, nên phép gán cho \(y\) dùng dữ liệu khác với phương trình truy hồi. Cần lưu cả hai giá trị mới vào biến tạm trước khi cập nhật trạng thái.

**Bài 8.** Từ \((1,0)^{\mathsf T}\), trạng thái là \((3^n,0)^{\mathsf T}\). Từ \((0,1)^{\mathsf T}\), trạng thái là \((0,2^n)^{\mathsf T}\). Cùng ma trận nhưng thành phần tăng trưởng thực sự xuất hiện phụ thuộc trạng thái đầu.

## 13. Những ý chính cần nhớ

- Một hệ tuyến tính hệ số hằng có dạng \(\mathbf v_n=A\mathbf v_{n-1}\), nên \(\mathbf v_n=A^n\mathbf v_0\).
- Trạng thái phải chứa đủ thông tin cho bước kế tiếp; truy hồi bậc cao có thể được chuyển thành hệ bậc một bằng cách giữ các giá trị gần nhất.
- Với vector cột, hàng của ma trận tạo thành phần mới và cột biểu thị nguồn của từng đóng góp. Cập nhật phải dùng đồng thời trạng thái cũ.
- Thêm thành phần hằng 1 giúp biểu diễn hệ có số hạng hằng bằng một ma trận lớn hơn.
- Lũy thừa nhanh giảm số phép nhân ma trận xuống bậc logarit theo số bước, nhưng chi phí bit còn phụ thuộc độ lớn các số.
- Ma trận thay đổi theo bước phải được nhân đúng thứ tự. Phân tích tăng trưởng cần xét cả cấu trúc ma trận, trạng thái đầu và đầu ra được quan tâm.