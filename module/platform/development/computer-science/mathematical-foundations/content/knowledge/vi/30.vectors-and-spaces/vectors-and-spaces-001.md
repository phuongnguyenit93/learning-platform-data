# Đại lượng vô hướng, vectơ và cách biểu diễn tọa độ

Trong toán học và khoa học máy tính, nhiều đại lượng chỉ cần một con số để mô tả, chẳng hạn nhiệt độ, thời gian chạy hoặc dung lượng bộ nhớ. Những đại lượng khác cần nhiều thành phần để biểu diễn, chẳng hạn vị trí trong mặt phẳng, vận tốc, màu RGB hoặc một bản ghi đặc trưng của dữ liệu. Sự khác biệt này dẫn đến hai khái niệm cơ bản: **đại lượng vô hướng** và **vectơ**.

Đại lượng vô hướng được biểu diễn bằng một giá trị thuộc một tập số. Vectơ là một phần tử của không gian vectơ; trong mô hình hình học quen thuộc, ta hình dung nó như một mũi tên có độ lớn và hướng. Khi chọn hệ tọa độ và cơ sở, một vectơ có thể được biểu diễn bằng một dãy số gọi là các tọa độ hay thành phần của vectơ.

## 1. Đại lượng vô hướng

**Đại lượng vô hướng** (scalar) được mô tả bằng một giá trị số duy nhất trong mô hình đang xét. Ví dụ:

- Thời gian chạy của một thuật toán: \(2.4\) giây.
- Dung lượng một tệp: \(18\) MB.
- Nhiệt độ: \(25^\circ C\).
- Điện tích: \(-3\) coulomb.
- Một hệ số tỷ lệ trong phép biến đổi dữ liệu: \(0.75\).

Một số vô hướng có thể dương, âm hoặc bằng 0. Từ “vô hướng” không có nghĩa là giá trị luôn không âm; nó nhấn mạnh rằng đại lượng được mô tả bởi một giá trị thay vì một tập thành phần có quan hệ theo hướng.

Trong đại số tuyến tính, vô hướng thường là phần tử của một trường số, phổ biến nhất là trường số thực \(\mathbb{R}\). Một số ứng dụng dùng số phức \(\mathbb{C}\), nhưng trong bài học này ta chủ yếu xét số thực.

## 2. Vectơ và cách hình dung hình học

**Vectơ** là đối tượng toán học có thể cộng với vectơ khác và nhân với một vô hướng theo các quy tắc của không gian vectơ. Trong hình học Euclid, vectơ thường được hình dung như một mũi tên:

- **Độ lớn** cho biết độ dài của mũi tên.
- **Hướng** cho biết chiều mà mũi tên chỉ tới.

Ví dụ, khi mô tả chuyển động của một vật:

- Quãng đường đi được là đại lượng vô hướng.
- Độ dời từ vị trí đầu đến vị trí cuối là vectơ.
- Tốc độ là đại lượng vô hướng.
- Vận tốc có hướng là vectơ.

Hai chuyển động có thể có cùng tốc độ nhưng khác hướng. Vì vậy chỉ biết tốc độ chưa đủ để xác định vận tốc.

Trong mô hình tọa độ hai chiều, một vectơ có thể được biểu diễn bởi:

\[
\mathbf{v}=
\begin{bmatrix}
3\\
2
\end{bmatrix}.
\]

Nếu chọn trục ngang làm trục \(x\), trục đứng làm trục \(y\), vectơ này biểu thị dịch chuyển 3 đơn vị theo chiều dương của trục \(x\) và 2 đơn vị theo chiều dương của trục \(y\).

Trong toán học trừu tượng, không phải mọi vectơ đều là mũi tên trong không gian vật lý. Một vectơ cũng có thể là một dãy số, một đa thức hoặc một hàm, miễn là các đối tượng đó thuộc một không gian vectơ và tuân theo các phép toán tương ứng.

## 3. Không gian tọa độ \(\mathbb{R}^n\)

Với số nguyên dương \(n\), không gian:

\[
\mathbb{R}^n
=\{(x_1,x_2,\ldots,x_n)\mid x_i\in\mathbb{R}\}
\]

gồm tất cả các bộ có thứ tự gồm \(n\) số thực. Mỗi phần tử được xem là một vectơ \(n\) chiều:

\[
\mathbf{x}=
\begin{bmatrix}
x_1\\x_2\\\vdots\\x_n
\end{bmatrix}.
\]

Ta thường viết vectơ dưới dạng cột. Trong một số tài liệu, vectơ được viết dưới dạng hàng; hai quy ước có thể chuyển đổi bằng phép chuyển vị, nhưng cần dùng nhất quán trong tính toán ma trận.

Các trường hợp quen thuộc:

- \(\mathbb{R}^1\): một số thực, có thể hình dung trên trục số.
- \(\mathbb{R}^2\): cặp số \((x,y)\), có thể biểu diễn trên mặt phẳng.
- \(\mathbb{R}^3\): bộ ba số \((x,y,z)\), có thể biểu diễn trong không gian ba chiều.
- \(\mathbb{R}^n\): vectơ có \(n\) thành phần; khi \(n\) lớn, ta thường làm việc đại số thay vì hình dung trực quan.

Ví dụ:

\[
\mathbf{a}=
\begin{bmatrix}2\\-1\\4\end{bmatrix}
\in\mathbb{R}^3.
\]

Vectơ \(\mathbf{a}\) có ba thành phần: 2, \(-1\) và 4. Thành phần âm cho biết tọa độ theo trục tương ứng nằm theo chiều âm của trục đã chọn.

## 4. Hệ tọa độ, gốc tọa độ và cơ sở

Để biểu diễn tọa độ, ta phải chọn một hệ quy chiếu. Trong mặt phẳng hoặc không gian Euclid, hệ tọa độ Descartes thường gồm:

- **Gốc tọa độ** \(O\): điểm được chọn làm mốc.
- **Các trục tọa độ:** những phương có hướng được chọn làm chuẩn.
- **Đơn vị đo:** quy định một đơn vị trên mỗi trục.
- **Cơ sở:** các vectơ chuẩn dùng để biểu diễn mọi vectơ trong không gian.

Trong \(\mathbb{R}^2\), cơ sở chuẩn là:

\[
\mathbf{e}_1=
\begin{bmatrix}1\\0\end{bmatrix},
\qquad
\mathbf{e}_2=
\begin{bmatrix}0\\1\end{bmatrix}.
\]

Mọi vectơ \(\mathbf{v}=(x,y)^T\) đều có thể viết:

\[
\boxed{\mathbf{v}=x\mathbf{e}_1+y\mathbf{e}_2}.
\]

Trong \(\mathbb{R}^3\), cơ sở chuẩn gồm:

\[
\mathbf{e}_1=
\begin{bmatrix}1\\0\\0\end{bmatrix},\quad
\mathbf{e}_2=
\begin{bmatrix}0\\1\\0\end{bmatrix},\quad
\mathbf{e}_3=
\begin{bmatrix}0\\0\\1\end{bmatrix}.
\]

Khi cơ sở đã được chọn, tọa độ của vectơ là các hệ số trong biểu diễn tuyến tính theo các vectơ cơ sở. Với một cơ sở khác, cùng một vectơ hình học có thể có bộ tọa độ khác.

### Ví dụ trong mặt phẳng

Cho:

\[
\mathbf{v}=
\begin{bmatrix}4\\3\end{bmatrix}.
\]

Theo cơ sở chuẩn:

\[
\mathbf{v}=4\mathbf{e}_1+3\mathbf{e}_2.
\]

Ta đọc được vectơ có thành phần 4 theo hướng trục \(x\) và 3 theo hướng trục \(y\).

## 5. Phân biệt điểm và vectơ

Điểm và vectơ có thể dùng cùng một bộ tọa độ nhưng biểu diễn hai ý nghĩa khác nhau:

- **Điểm** xác định một vị trí trong không gian.
- **Vectơ** biểu diễn độ dời hoặc một phần tử có hướng trong không gian vectơ.

Khi đã chọn gốc \(O\), điểm \(P\) có thể được gắn với vectơ vị trí \(\overrightarrow{OP}\). Nếu \(P=(2,3)\), vectơ vị trí của P theo cơ sở chuẩn là:

\[
\overrightarrow{OP}=
\begin{bmatrix}2\\3\end{bmatrix}.
\]

Tuy nhiên, một điểm không tự nó là một vectơ. Việc gắn điểm với vectơ vị trí phụ thuộc vào gốc tọa độ đã chọn.

### Vectơ từ hai điểm

Cho hai điểm:

\[
P=(p_1,p_2),\qquad Q=(q_1,q_2).
\]

Vectơ dịch chuyển từ P đến Q là:

\[
\boxed{
\overrightarrow{PQ}
=
\begin{bmatrix}
q_1-p_1\\q_2-p_2
\end{bmatrix}
}.
\]

Ví dụ, \(P=(1,2)\), \(Q=(5,4)\), khi đó:

\[
\overrightarrow{PQ}
=
\begin{bmatrix}5-1\\4-2\end{bmatrix}
=
\begin{bmatrix}4\\2\end{bmatrix}.
\]

Vectơ dịch chuyển chỉ phụ thuộc vào chênh lệch tọa độ. Nếu tịnh tiến cả P và Q cùng một lượng, vectơ \(\overrightarrow{PQ}\) không đổi.

## 6. Phép cộng vectơ

Hai vectơ trong cùng không gian \(\mathbb{R}^n\) được cộng bằng cách cộng từng thành phần tương ứng:

\[
\boxed{
\begin{bmatrix}
x_1\\x_2\\\vdots\\x_n
\end{bmatrix}
+
\begin{bmatrix}
y_1\\y_2\\\vdots\\y_n
\end{bmatrix}
=
\begin{bmatrix}
x_1+y_1\\x_2+y_2\\\vdots\\x_n+y_n
\end{bmatrix}
}.
\]

Ví dụ:

\[
\begin{bmatrix}2\\3\end{bmatrix}
+
\begin{bmatrix}-1\\4\end{bmatrix}
=
\begin{bmatrix}1\\7\end{bmatrix}.
\]

Về hình học, phép cộng có thể được hiểu bằng quy tắc đầu–đuôi: đặt gốc của vectơ thứ hai tại đầu của vectơ thứ nhất; vectơ tổng đi từ gốc của vectơ thứ nhất đến đầu của vectơ thứ hai.

Phép cộng vectơ có các tính chất:

- Giao hoán: \(\mathbf{u}+\mathbf{v}=\mathbf{v}+\mathbf{u}\).
- Kết hợp: \((\mathbf{u}+\mathbf{v})+\mathbf{w}=\mathbf{u}+(\mathbf{v}+\mathbf{w})\).
- Có vectơ không \(\mathbf{0}\): \(\mathbf{v}+\mathbf{0}=\mathbf{v}\).
- Có vectơ đối \(-\mathbf{v}\): \(\mathbf{v}+(-\mathbf{v})=\mathbf{0}\).

## 7. Nhân vectơ với vô hướng

Với vô hướng \(c\in\mathbb{R}\) và vectơ:

\[
\mathbf{v}=
\begin{bmatrix}v_1\\v_2\\\vdots\\v_n\end{bmatrix},
\]

phép nhân vô hướng được định nghĩa:

\[
\boxed{
c\mathbf{v}
=
\begin{bmatrix}
cv_1\\cv_2\\\vdots\\cv_n
\end{bmatrix}
}.
\]

Ví dụ:

\[
3
\begin{bmatrix}2\\-1\end{bmatrix}
=
\begin{bmatrix}6\\-3\end{bmatrix}.
\]

Nếu \(c>1\), độ lớn của vectơ được nhân với \(c\). Nếu \(0<c<1\), vectơ co lại. Nếu \(c<0\), hướng bị đảo và độ lớn được nhân với \(|c|\). Nếu \(c=0\), kết quả là vectơ không.

Phép nhân vô hướng tuân theo:

\[
\begin{aligned}
c(\mathbf{u}+\mathbf{v})&=c\mathbf{u}+c\mathbf{v},\\
(c+d)\mathbf{v}&=c\mathbf{v}+d\mathbf{v},\\
c(d\mathbf{v})&=(cd)\mathbf{v},\\
1\mathbf{v}&=\mathbf{v}.
\end{aligned}
\]

## 8. Tổ hợp tuyến tính

Một **tổ hợp tuyến tính** của các vectơ \(\mathbf{v}_1,\ldots,\mathbf{v}_k\) là biểu thức:

\[
\boxed{
c_1\mathbf{v}_1+c_2\mathbf{v}_2+\cdots+c_k\mathbf{v}_k
}
\]

trong đó \(c_1,\ldots,c_k\) là các vô hướng.

Ví dụ:

\[
\mathbf{u}=
\begin{bmatrix}1\\2\end{bmatrix},
\qquad
\mathbf{v}=
\begin{bmatrix}3\\-1\end{bmatrix}.
\]

Khi đó:

\[
2\mathbf{u}-\mathbf{v}
=2\begin{bmatrix}1\\2\end{bmatrix}
-\begin{bmatrix}3\\-1\end{bmatrix}
=\begin{bmatrix}-1\\5\end{bmatrix}.
\]

Tổ hợp tuyến tính là nền tảng để hiểu cơ sở, không gian sinh, độc lập tuyến tính và phép biến đổi tuyến tính ở các phần tiếp theo. Ý tưởng quan trọng là nhiều vectơ có thể được kết hợp bằng phép cộng và nhân vô hướng để tạo ra một vectơ mới.

## 9. Độ lớn của vectơ và chuẩn Euclid

Trong không gian Euclid, độ lớn (độ dài) của vectơ được tính bằng **chuẩn Euclid**:

\[
\boxed{
\|\mathbf{v}\|_2
=\sqrt{v_1^2+v_2^2+\cdots+v_n^2}
}.
\]

Trong \(\mathbb{R}^2\), đây là định lý Pythagoras. Với:

\[
\mathbf{v}=\begin{bmatrix}3\\4\end{bmatrix},
\]

ta có:

\[
\|\mathbf{v}\|_2=\sqrt{3^2+4^2}=5.
\]

Chuẩn Euclid không âm và chỉ bằng 0 khi vectơ là vectơ không. Ngoài chuẩn Euclid, còn có những chuẩn khác như:

\[
\|\mathbf{v}\|_1=\sum_i|v_i|,
\qquad
\|\mathbf{v}\|_\infty=\max_i|v_i|.
\]

Các chuẩn này đo độ lớn theo những cách khác nhau. Khi không nói rõ, ký hiệu \(\|\mathbf{v}\|_2\) biểu thị chuẩn Euclid trong bài học này.

## 10. Tích vô hướng và góc giữa hai vectơ

Trong không gian Euclid, **tích vô hướng** (dot product) của hai vectơ cùng số chiều là:

\[
\boxed{
\mathbf{u}\cdot\mathbf{v}
=\sum_{i=1}^{n}u_iv_i
}.
\]

Ví dụ:

\[
\begin{bmatrix}1\\2\\3\end{bmatrix}
\cdot
\begin{bmatrix}4\\0\\-1\end{bmatrix}
=1\cdot4+2\cdot0+3\cdot(-1)=1.
\]

Tích vô hướng liên hệ với góc \(\theta\) giữa hai vectơ khác vectơ không:

\[
\boxed{
\mathbf{u}\cdot\mathbf{v}
=\|\mathbf{u}\|_2\|\mathbf{v}\|_2\cos\theta
}.
\]

Nếu tích vô hướng bằng 0, hai vectơ khác không vuông góc. Nếu tích dương, góc giữa chúng là góc nhọn; nếu tích âm, góc là góc tù.

Tích vô hướng thường xuất hiện trong khoa học máy tính, ví dụ tính độ tương đồng giữa hai vectơ đặc trưng. Tuy nhiên, tích vô hướng Euclid cần cấu trúc tích vô hướng; không phải mọi không gian vectơ trừu tượng đều có sẵn phép toán này.

## 11. Tọa độ phụ thuộc vào cơ sở

Một vectơ hình học không thay đổi chỉ vì ta đổi cách mô tả. Tuy nhiên, các con số tọa độ của nó có thể thay đổi khi đổi cơ sở.

Xét vectơ hình học \(\mathbf{v}\) trong mặt phẳng. Theo cơ sở chuẩn:

\[
\mathbf{v}=2\mathbf{e}_1+1\mathbf{e}_2,
\]

nên tọa độ là \((2,1)\).

Chọn cơ sở mới:

\[
\mathbf{b}_1=
\begin{bmatrix}1\\1\end{bmatrix},
\qquad
\mathbf{b}_2=
\begin{bmatrix}-1\\1\end{bmatrix}.
\]

Ta tìm \(a,b\) sao cho:

\[
\mathbf{v}=a\mathbf{b}_1+b\mathbf{b}_2.
\]

Với \(\mathbf{v}=(2,1)^T\):

\[
\begin{cases}
a-b=2,\\
a+b=1.
\end{cases}
\]

Giải hệ được \(a=1.5\), \(b=-0.5\). Vậy cùng vectơ đó có tọa độ \((1.5,-0.5)\) theo cơ sở mới.

Điều này nhấn mạnh rằng tọa độ là các hệ số gắn với một cơ sở cụ thể. Khi so sánh hoặc cộng các bộ tọa độ, phải bảo đảm chúng được biểu diễn trong cùng một cơ sở và cùng quy ước đơn vị.

## 12. Ứng dụng trong khoa học máy tính

### Vectơ đặc trưng trong học máy

Một đối tượng có thể được mô tả bằng nhiều đặc trưng số. Ví dụ, một bản ghi người dùng có thể được biểu diễn bởi:

\[
\mathbf{x}=
\begin{bmatrix}
\text{số phiên truy cập}\\
\text{thời lượng trung bình}\\
\text{số giao dịch}
\end{bmatrix}.
\]

Mỗi bản ghi trở thành một điểm trong không gian đặc trưng. Một mô hình có thể dùng các phép toán vectơ để tính điểm, khoảng cách hoặc dự đoán.

### Đồ họa máy tính

Vị trí, hướng nhìn, vận tốc và pháp tuyến bề mặt thường được biểu diễn bằng vectơ. Các phép cộng và nhân vô hướng hỗ trợ dịch chuyển, thay đổi tỷ lệ và mô tả hướng.

### Mạng và hệ thống

Một hệ thống có thể được mô tả bằng vectơ tải:

\[
\mathbf{l}=
\begin{bmatrix}
\text{CPU}\\
\text{bộ nhớ}\\
\text{băng thông}
\end{bmatrix}.
\]

Vectơ này giúp so sánh cấu hình hoặc phân bổ tài nguyên. Các thành phần có đơn vị khác nhau, vì vậy khi tính khoảng cách hoặc tích vô hướng cần chuẩn hóa hoặc xác định trọng số phù hợp.

### Xử lý ảnh và tín hiệu

Một ảnh số có thể được trải phẳng thành vectơ cường độ điểm ảnh. Một tín hiệu rời rạc có thể được biểu diễn bởi dãy mẫu. Các phép toán trên vectơ tạo nền tảng cho nén, lọc và phân tích dữ liệu.

## 13. Biểu diễn và thao tác vectơ bằng Python

Với các vectơ nhỏ, có thể dùng tuple hoặc list để lưu các thành phần. Ví dụ:

~~~python
def add_vectors(u, v):
    if len(u) != len(v):
        raise ValueError("Vectors must have the same dimension")
    return tuple(a + b for a, b in zip(u, v))


def scale_vector(c, v):
    return tuple(c * value for value in v)


def dot_product(u, v):
    if len(u) != len(v):
        raise ValueError("Vectors must have the same dimension")
    return sum(a * b for a, b in zip(u, v))


def euclidean_norm(v):
    return sum(value * value for value in v) ** 0.5


u = (3, 4)
v = (1, -2)

print(add_vectors(u, v))  # (4, 2)
print(scale_vector(2, u))  # (6, 8)
print(dot_product(u, v))  # -5
print(euclidean_norm(u))  # 5.0
~~~

Đoạn mã giả định các thành phần là số và hai vectơ trong phép cộng hoặc tích vô hướng có cùng số chiều. Với dữ liệu lớn, thư viện mảng số như NumPy cung cấp các phép toán vectơ hóa hiệu quả hơn, nhưng quy tắc toán học vẫn giống nhau.

## 14. Lỗi thường gặp

- **Nhầm vô hướng với vectơ:** một con số mô tả một giá trị; vectơ có nhiều thành phần hoặc là phần tử của một không gian vectơ.
- **Cho rằng mọi vectơ đều là mũi tên vật lý:** trong đại số tuyến tính, vectơ có thể là dãy số, đa thức hoặc hàm.
- **Nhầm điểm với vectơ:** điểm mô tả vị trí; hiệu hai điểm tạo ra vectơ dịch chuyển.
- **Cộng các vectơ khác số chiều:** phép cộng trong \(\mathbb{R}^n\) yêu cầu cả hai vectơ có cùng số thành phần.
- **Cộng tọa độ từ hai cơ sở khác nhau:** cần chuyển về cùng cơ sở trước khi thực hiện phép toán.
- **Bỏ qua đơn vị:** không nên cộng hoặc so sánh trực tiếp các thành phần có đơn vị không tương thích nếu chưa chuẩn hóa.
- **Coi tọa độ là bản chất cố định của vectơ:** tọa độ phụ thuộc vào cơ sở và hệ quy chiếu.
- **Nhầm tốc độ với vận tốc:** tốc độ là vô hướng, còn vận tốc có hướng là vectơ.
- **Dùng tích vô hướng trong mọi không gian vectơ:** tích vô hướng cần được xác định như một cấu trúc bổ sung; không gian vectơ trừu tượng không tự động có nó.

## 15. Bài tập tự kiểm tra

**Bài 1.** Phân loại các đại lượng sau thành vô hướng hoặc vectơ: nhiệt độ, độ dời, tốc độ, vận tốc, dung lượng tệp.

**Đáp án:** Nhiệt độ, tốc độ và dung lượng tệp là đại lượng vô hướng. Độ dời và vận tốc là vectơ.

**Bài 2.** Cho \(\mathbf{u}=(2,-1)\) và \(\mathbf{v}=(3,4)\). Tính \(\mathbf{u}+\mathbf{v}\).

**Đáp án:**

\[
\mathbf{u}+\mathbf{v}=(2+3,-1+4)=(5,3).
\]

**Bài 3.** Với \(\mathbf{v}=(3,4)\), tính \(2\mathbf{v}\) và \(\|\mathbf{v}\|_2\).

**Đáp án:**

\[
2\mathbf{v}=(6,8),\qquad
\|\mathbf{v}\|_2=\sqrt{3^2+4^2}=5.
\]

**Bài 4.** Cho hai điểm \(P=(2,1)\), \(Q=(-1,5)\). Tìm vectơ dịch chuyển \(\overrightarrow{PQ}\).

**Đáp án:**

\[
\overrightarrow{PQ}
=Q-P=(-1-2,5-1)=(-3,4).
\]

**Bài 5.** Cho \(\mathbf{u}=(1,2,0)\) và \(\mathbf{v}=(3,-1,4)\). Tính tích vô hướng.

**Đáp án:**

\[
\mathbf{u}\cdot\mathbf{v}
=1\cdot3+2\cdot(-1)+0\cdot4=1.
\]

**Bài 6.** Một vectơ có tọa độ \((2,1)\) theo cơ sở chuẩn. Nếu cơ sở mới là \(\mathbf{b}_1=(1,1)\), \(\mathbf{b}_2=(-1,1)\), hãy tìm tọa độ mới.

**Đáp án:** Giải:

\[
a-b=2,\qquad a+b=1
\]

ta được \(a=1.5\), \(b=-0.5\). Tọa độ theo cơ sở mới là \((1.5,-0.5)\).

**Bài 7.** Một vectơ đặc trưng gồm ba thành phần: số phiên truy cập, thời lượng phiên và số giao dịch. Vì sao cần cân nhắc chuẩn hóa trước khi dùng khoảng cách Euclid?

**Đáp án:** Các thành phần có đơn vị và thang đo khác nhau. Thành phần có trị số lớn có thể chi phối khoảng cách. Chuẩn hóa hoặc đặt trọng số giúp khoảng cách phản ánh mức độ quan trọng phù hợp của từng đặc trưng.

Đại lượng vô hướng và vectơ cung cấp hai cách biểu diễn những thông tin khác nhau. Khi chọn hệ tọa độ và cơ sở, vectơ được mô tả bằng các thành phần số để có thể tính toán. Nắm vững ý nghĩa của tọa độ, phép cộng, nhân vô hướng và độ lớn là bước đầu để học không gian vectơ, ma trận và các phép biến đổi tuyến tính.
