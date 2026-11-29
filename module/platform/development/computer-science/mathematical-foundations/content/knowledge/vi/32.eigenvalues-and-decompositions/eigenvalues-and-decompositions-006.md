# Phân rã LU và giải nhiều hệ với cùng ma trận

Trong nhiều bài toán, ma trận hệ số không thay đổi nhưng dữ liệu đầu vào thay đổi liên tục. Ta cần giải

\[
Ax^{(1)}=b^{(1)},\quad Ax^{(2)}=b^{(2)},\quad\ldots,\quad Ax^{(r)}=b^{(r)}.
\]

Nếu mỗi lần đều khử Gauss lại từ đầu, ta lặp lại phần lớn phép tính dù cấu trúc bên trái vẫn như cũ. Phân rã LU tách phần xử lý ma trận \(A\) khỏi phần xử lý từng vế phải. Sau một lần phân rã, mỗi hệ mới chỉ cần giải hai hệ tam giác.

Bài học giải thích ý nghĩa của \(L,U\), vai trò của hoán vị hàng, cách tái sử dụng các thừa số và lý do chi phí giảm rõ rệt khi số vế phải tăng.

## 1. Bài toán và giả thiết

Ta xét ma trận vuông \(A\in\mathbb R^{n\times n}\) và hệ

\[
Ax=b,
\qquad x,b\in\mathbb R^n.
\]

Để mỗi vế phải đều có một nghiệm duy nhất, giả sử \(A\) khả nghịch. Các lập luận đại số cũng dùng được trên \(\mathbb C\), với trị tuyệt đối được hiểu là môđun khi chọn pivot.

Một **ma trận tam giác dưới** có mọi phần tử phía trên đường chéo bằng không. Một **ma trận tam giác trên** có mọi phần tử phía dưới đường chéo bằng không. Ví dụ,

\[
L=
\begin{bmatrix}
1&0&0\\
\ell_{21}&1&0\\
\ell_{31}&\ell_{32}&1
\end{bmatrix},
\qquad
U=
\begin{bmatrix}
u_{11}&u_{12}&u_{13}\\
0&u_{22}&u_{23}\\
0&0&u_{33}
\end{bmatrix}.
\]

Trong bài, \(L\) luôn có đường chéo bằng \(1\). Đây là một quy ước chuẩn hóa: hệ số đường chéo được giữ ở \(U\), tránh việc tùy ý chuyển hệ số qua lại giữa hai thừa số.

**Pivot** tại một bước khử là phần tử được dùng làm mẫu số để loại các phần tử phía dưới nó. Pivot bằng không không thể dùng để chia. Pivot quá nhỏ so với các ứng viên trong cột cũng có thể gây vấn đề khi tính gần đúng.

## 2. Phân rã LU lưu lại công việc của phép khử Gauss

Trong trường hợp không cần đổi hàng, phân rã LU có dạng

\[
A=LU.
\]

Ở đây:

- \(U\) là ma trận tam giác trên thu được sau các bước khử.
- Các phần tử dưới đường chéo của \(L\) lưu những hệ số nhân đã dùng để khử.
- Đường chéo của \(L\) bằng \(1\).

Ví dụ, ở bước đầu tiên, để khử phần tử \(a_{21}\) bằng pivot \(a_{11}\ne0\), ta thực hiện

\[
R_2\leftarrow R_2-m_{21}R_1,
\qquad
m_{21}=\frac{a_{21}}{a_{11}}.
\]

Hệ số \(m_{21}\) được lưu ở vị trí \((2,1)\) của \(L\). Ở các bước sau, hệ số được tính từ ma trận **đã cập nhật bởi những bước khử trước**, không phải luôn từ các phần tử của ma trận ban đầu.

Có thể nhìn qua ma trận phép biến đổi sơ cấp. Nếu chuỗi phép khử cho

\[
E_s\cdots E_2E_1A=U,
\]

thì

\[
A=E_1^{-1}E_2^{-1}\cdots E_s^{-1}U.
\]

Khi các phép khử tiến hành theo thứ tự thông thường và không đổi hàng, tích các ma trận nghịch đảo ở bên trái tạo thành \(L\). Vì thế, LU là một cách ghi lại phép khử để dùng lại về sau.

Không cần tìm trị riêng để thực hiện LU. Phép khử biến đổi các hàng nhằm tạo dạng tam giác; các phần tử đường chéo của \(U\) là các pivot, không phải danh sách trị riêng của \(A\).

## 3. Từ một phân rã đến hai hệ tam giác

Nếu \(A=LU\), hệ \(Ax=b\) trở thành

\[
LUx=b.
\]

Đặt \(y=Ux\). Khi đó, giải lần lượt

\[
\boxed{Ly=b}
\qquad\text{rồi}\qquad
\boxed{Ux=y}.
\]

Hệ thứ nhất dùng **thế tiến**, hệ thứ hai dùng **thế lùi**.

### 3.1. Thế tiến

Vì \(L\) tam giác dưới và có đường chéo bằng \(1\), hàng thứ \(i\) cho

\[
y_i=b_i-\sum_{j=1}^{i-1}\ell_{ij}y_j,
\qquad i=1,\ldots,n.
\]

Tính từ trên xuống: khi tìm \(y_i\), các giá trị \(y_1,\ldots,y_{i-1}\) đã biết.

### 3.2. Thế lùi

Với \(U\) tam giác trên và các \(u_{ii}\ne0\), hàng thứ \(i\) cho

\[
x_i=\frac{y_i-\sum_{j=i+1}^{n}u_{ij}x_j}{u_{ii}},
\qquad i=n,n-1,\ldots,1.
\]

Tính từ dưới lên: khi tìm \(x_i\), các giá trị \(x_{i+1},\ldots,x_n\) đã biết.

Phân rã xử lý cấu trúc của \(A\) một lần. Hai bước thế xử lý thông tin riêng của từng \(b\).

## 4. Ví dụ đầy đủ: phân rã một ma trận 3 × 3

Xét

\[
A=
\begin{bmatrix}
2&1&1\\
4&-6&0\\
-2&7&2
\end{bmatrix}.
\]

### 4.1. Khử cột thứ nhất

Pivot đầu tiên bằng \(2\). Các hệ số nhân là

\[
m_{21}=\frac42=2,
\qquad
m_{31}=\frac{-2}{2}=-1.
\]

Thực hiện

\[
R_2\leftarrow R_2-2R_1,
\qquad
R_3\leftarrow R_3-(-1)R_1=R_3+R_1.
\]

Ta được

\[
\begin{bmatrix}
2&1&1\\
0&-8&-2\\
0&8&3
\end{bmatrix}.
\]

### 4.2. Khử cột thứ hai

Pivot thứ hai bằng \(-8\). Hệ số nhân tính trên ma trận vừa cập nhật là

\[
m_{32}=\frac8{-8}=-1.
\]

Thực hiện

\[
R_3\leftarrow R_3-(-1)R_2=R_3+R_2.
\]

Kết quả là

\[
U=
\begin{bmatrix}
2&1&1\\
0&-8&-2\\
0&0&1
\end{bmatrix}.
\]

Lưu các hệ số nhân vào phần dưới đường chéo:

\[
L=
\begin{bmatrix}
1&0&0\\
2&1&0\\
-1&-1&1
\end{bmatrix}.
\]

Ta có thể kiểm tra bằng phép nhân:

\[
LU=
\begin{bmatrix}
2&1&1\\
4&-6&0\\
-2&7&2
\end{bmatrix}=A.
\]

Đến đây, công việc phân rã đã hoàn tất và không phụ thuộc vào vế phải.

## 5. Giải hệ thứ nhất bằng các thừa số đã có

Cho

\[
b^{(1)}=
\begin{bmatrix}7\\-8\\18\end{bmatrix}.
\]

Trước hết giải \(Ly^{(1)}=b^{(1)}\):

\[
\begin{cases}
y_1=7,\\
2y_1+y_2=-8,\\
-y_1-y_2+y_3=18.
\end{cases}
\]

Suy ra

\[
y_1=7,\qquad y_2=-22,\qquad y_3=3.
\]

Tiếp theo giải \(Ux^{(1)}=y^{(1)}\):

\[
\begin{cases}
2x_1+x_2+x_3=7,\\
-8x_2-2x_3=-22,\\
x_3=3.
\end{cases}
\]

Thế lùi cho

\[
x_3=3,\qquad x_2=2,\qquad x_1=1.
\]

Do đó,

\[
x^{(1)}=(1,2,3)^T.
\]

Kiểm tra bằng ma trận ban đầu:

\[
A\begin{bmatrix}1\\2\\3\end{bmatrix}
=\begin{bmatrix}7\\-8\\18\end{bmatrix}.
\]

## 6. Vế phải thay đổi: giữ nguyên L và U

Bây giờ cần giải cùng ma trận \(A\), nhưng với

\[
b^{(2)}=
\begin{bmatrix}4\\14\\-9\end{bmatrix}.
\]

Không cần khử lại \(A\). Giữ nguyên \(L,U\) và giải

\[
Ly^{(2)}=b^{(2)}.
\]

Thế tiến:

\[
y_1=4,\qquad
 y_2=14-2\cdot4=6,
\]

\[
y_3=-9+y_1+y_2=1.
\]

Giải tiếp \(Ux^{(2)}=y^{(2)}\):

\[
x_3=1,
\qquad
x_2=\frac{6+2\cdot1}{-8}=-1,
\]

\[
x_1=\frac{4-(-1)-1}{2}=2.
\]

Vậy

\[
x^{(2)}=(2,-1,1)^T.
\]

Phép nhân trực tiếp xác nhận

\[
A\begin{bmatrix}2\\-1\\1\end{bmatrix}
=\begin{bmatrix}4\\14\\-9\end{bmatrix}.
\]

Điểm được tái sử dụng không phải nghiệm cũ. Nghiệm phụ thuộc vào vế phải. Phần được tái sử dụng là **cách biến đổi ma trận hệ số**, được lưu trong các thừa số.

## 7. Gom nhiều vế phải thành một ma trận

Nếu có \(r\) vế phải, đặt

\[
B=\begin{bmatrix}b^{(1)}&\cdots&b^{(r)}\end{bmatrix},
\qquad
X=\begin{bmatrix}x^{(1)}&\cdots&x^{(r)}\end{bmatrix}.
\]

Các hệ được viết gọn thành

\[
AX=B.
\]

Khi \(A=LU\), giải

\[
LY=B,
\qquad UX=Y.
\]

Mỗi cột là một bài toán thế tiến và thế lùi. Có thể xử lý các cột cùng lúc để tổ chức tính toán hiệu quả hơn, nhưng ý nghĩa đại số vẫn là giải từng hệ với cùng các thừa số.

Trong ví dụ trên,

\[
B=
\begin{bmatrix}
7&4\\
-8&14\\
18&-9
\end{bmatrix},
\qquad
Y=
\begin{bmatrix}
7&4\\
-22&6\\
3&1
\end{bmatrix},
\]

và

\[
X=
\begin{bmatrix}
1&2\\
2&-1\\
3&1
\end{bmatrix}.
\]

Các đẳng thức \(LY=B\), \(UX=Y\), \(AX=B\) cho ba cách kiểm tra nhất quán của cùng kết quả.

Các vế phải không nhất thiết phải biết trước cùng lúc. Có thể phân rã \(A\), lưu các thừa số, rồi giải khi từng vế phải mới xuất hiện.

## 8. Khi phải đổi hàng: dùng quy ước PA = LU

Không phải mọi ma trận khả nghịch đều cho phép khử mà không đổi hàng. Xét

\[
C=
\begin{bmatrix}
0&2\\
1&3
\end{bmatrix}.
\]

Ma trận khả nghịch vì \(\det C=-2\ne0\), nhưng phần tử góc trên bên trái bằng không. Không thể dùng nó làm pivot đầu tiên.

Đổi hai hàng bằng ma trận hoán vị

\[
P=
\begin{bmatrix}
0&1\\
1&0
\end{bmatrix}.
\]

Khi đó,

\[
PC=
\begin{bmatrix}
1&3\\
0&2
\end{bmatrix}.
\]

Ta có phân rã

\[
PC=LU,
\qquad
L=I_2,
\quad
U=\begin{bmatrix}1&3\\0&2\end{bmatrix}.
\]

Trong toàn bộ phần có hoán vị, bài dùng quy ước

\[
\boxed{PA=LU.}
\]

Nếu \(Ax=b\), nhân cả hai vế với \(P\):

\[
PAx=Pb,
\qquad LUx=Pb.
\]

Do đó phải giải

\[
\boxed{Ly=Pb,\qquad Ux=y.}
\]

Vế phải cần được đổi hàng theo đúng hoán vị của ma trận hệ số. Đổi hàng phương trình không làm thay đổi thứ tự các ẩn; vì vậy \(x\) vẫn có thứ tự tọa độ ban đầu.

Ví dụ, với \(Cx=(4,7)^T\), ta có \(Pb=(7,4)^T\). Vì \(L=I\), \(y=(7,4)^T\). Thế lùi cho \(x_2=2\), \(x_1=1\), và \(Cx=(4,7)^T\) đúng như yêu cầu.

Một số tài liệu hoặc giao diện dùng cách viết \(A=PLU\). Khi đó ý nghĩa cụ thể của \(P\) có thể là hoán vị ngược với quy ước trên. Cần đọc đúng đẳng thức của phép phân rã trước khi áp dụng hoán vị lên vế phải. Trong bài này, luôn bắt đầu từ \(PA=LU\) để suy ra \(Pb\).

## 9. Điều kiện tồn tại và vai trò của pivot

### 9.1. Không hoán vị hàng

Với ma trận vuông khả nghịch, phân rã \(A=LU\), trong đó \(L\) tam giác dưới có đường chéo bằng \(1\) và \(U\) có đường chéo khác không, tồn tại khi và chỉ khi mọi định thức con chính đầu đều khác không:

\[
\Delta_k=\det A_{1:k,1:k}\ne0,
\qquad k=1,\ldots,n.
\]

Đây là các khối vuông ở góc trên bên trái, không phải mọi định thức con tùy ý. Điều kiện bảo đảm các bước khử theo thứ tự tự nhiên không gặp pivot bằng không. Khi tồn tại dưới chuẩn hóa này, \(L,U\) là duy nhất.

Điều kiện \(\det A\ne0\) chỉ bảo đảm \(\Delta_n\ne0\); nó không bảo đảm các \(\Delta_k\) trước đó khác không. Ma trận \(C\) ở mục 8 có \(\Delta_1=0\), nên cần đổi hàng dù khả nghịch.

### 9.2. Có hoán vị hàng

Với mọi ma trận vuông khả nghịch, có thể tìm hoán vị hàng để thực hiện phân rã dạng \(PA=LU\). Khi khử tại một cột, ta chọn một phần tử thích hợp trong phần cột chưa xử lý và đưa nó lên vị trí pivot.

Trong số học chính xác, một pivot bằng không cần được thay bằng phần tử khác không bên dưới nếu có. Trong số học dấu phẩy động, người ta còn quan tâm đến kích thước pivot để tránh hệ số nhân quá lớn.

**Chọn pivot từng phần** tìm phần tử có trị tuyệt đối lớn nhất trong cột hiện tại, chỉ xét từ hàng pivot trở xuống, rồi đổi hàng đưa nó lên. Nếu pivot khác không, các hệ số nhân của bước đó có trị tuyệt đối không vượt quá \(1\).

Cách chọn này thường giúp hạn chế khuếch đại sai số trong phép khử, nhưng không phải bảo đảm tuyệt đối cho mọi ma trận. Nó cũng không làm một ma trận vốn có điều kiện số xấu trở nên ít nhạy với dữ liệu.

### 9.3. Ma trận suy biến

Nếu \(A\) suy biến, không thể bảo đảm nghiệm duy nhất cho mọi vế phải. Một thuật toán giải dựa trên thế lùi với các pivot khác không phải phát hiện tình huống pivot bằng không thay vì chia tiếp.

Một ma trận suy biến vẫn có thể có các dạng phân rã LU, nhưng các thừa số đó không cho phép dùng công thức thế lùi để tìm nghiệm duy nhất khi \(U\) có đường chéo bằng không. Khi cần mô tả nghiệm không có hoặc vô số nghiệm, phải phân tích hạng và tính tương thích của hệ.

## 10. Thuật toán lưu gọn và cách dùng hoán vị

Có thể lưu \(L,U\) chung trong một mảng \(M\) kích thước \(n\times n\):

- Phần trên đường chéo và đường chéo chứa \(U\).
- Phần dưới đường chéo chứa các hệ số của \(L\).
- Đường chéo toàn \(1\) của \(L\) được hiểu ngầm, không cần lưu thêm.

Mã giả sau dùng chỉ số từ \(0\), chọn pivot từng phần và làm việc trong số học chính xác để trình bày ý tưởng:

```text
factorize(A):
    M = copy(A)
    perm = [0, 1, ..., n - 1]

    for k = 0, ..., n - 1:
        p = chỉ số i trong k, ..., n - 1 làm |M[i, k]| lớn nhất
        if M[p, k] == 0:
            báo không thể giải nghiệm duy nhất bằng các pivot khác không

        đổi toàn bộ hàng k và p của M
        đổi perm[k] và perm[p]

        for i = k + 1, ..., n - 1:
            M[i, k] = M[i, k] / M[k, k]
            for j = k + 1, ..., n - 1:
                M[i, j] = M[i, j] - M[i, k] * M[k, j]

    return M, perm
```

Phải đổi **toàn bộ hàng** trong cách lưu gọn này, kể cả các hệ số \(L\) đã lưu ở những cột trước. Nếu chỉ đổi phần còn lại của \(U\), các hệ số khử cũ có thể không còn gắn với đúng hàng, làm mất đẳng thức \(PA=LU\).

Mảng \(\texttt{perm}\) ghi hàng hiện tại lấy từ hàng nào của dữ liệu gốc. Theo quy ước này,

```text
b_permuted[i] = b[perm[i]]
```

chính là các phần tử của \(Pb\). Không cần xây dựng ma trận \(P\) đầy đủ chỉ để đổi thứ tự một vectơ.

Sau khi phân rã, việc giải có thể tổ chức thành một hàm riêng:

```text
solve_using_factors(M, perm, b):
    b_permuted[i] = b[perm[i]] cho mọi i
    y = thế tiến với L lấy từ M và vế phải b_permuted
    x = thế lùi với U lấy từ M và vế phải y
    return x
```

Trong cài đặt dấu phẩy động, phép kiểm tra đúng bằng không trong mã giả cần được xem cùng chiến lược đánh giá pivot và sai số. Không có một ngưỡng tuyệt đối duy nhất phù hợp cho mọi ma trận, vì thay đổi thang đo của dữ liệu cũng thay đổi độ lớn các phần tử.

## 11. Chi phí: phân rã một lần, giải r lần

Đối với ma trận đặc kích thước \(n\times n\), phân rã LU có chi phí bậc

\[
\Theta(n^3).
\]

Một cách thấy nguồn gốc là tại bước \(k\), cần cập nhật một khối còn lại có khoảng \((n-k)^2\) phần tử. Cộng qua các bước,

\[
\sum_{k=1}^{n-1}(n-k)^2=\Theta(n^3).
\]

Mỗi lần thế tiến hoặc thế lùi cần số phép toán bậc \(n^2\), bởi tổng số phần tử tam giác được dùng là bậc \(n^2\). Hai bước cho một vế phải vẫn có chi phí

\[
\Theta(n^2).
\]

Vì vậy, với \(r\) vế phải:

| Cách làm | Chi phí tổng cho ma trận đặc |
|---|---|
| Phân rã lại cho từng vế phải | \(\Theta(rn^3+rn^2)\), thường viết \(\Theta(rn^3)\) |
| Phân rã một lần rồi tái sử dụng | \(\Theta(n^3+rn^2)\) |

Nếu đếm phép nhân và cộng/trừ riêng như các phép toán cơ bản, chi phí dẫn đầu của LU thường khoảng \(\tfrac23n^3\), còn một cặp thế tiến và thế lùi khoảng \(2n^2\). Các hệ số này mô tả thuật toán đặc thông thường, không phải thời gian chạy cố định trên mọi máy.

Khi \(r\) nhỏ, bước phân rã thường chiếm phần lớn tổng công việc. Khi \(r\) rất lớn, tổng chi phí xử lý vế phải vẫn đáng kể. Không thể suy rằng tái sử dụng làm chi phí mỗi hệ bằng không hay luôn tăng tốc đúng \(r\) lần.

Bộ nhớ lưu thừa số đặc là \(\Theta(n^2)\). Nếu giải từng vế phải lần lượt, ngoài các thừa số chỉ cần thêm các vectơ làm việc bậc \(n\). Nếu giữ toàn bộ \(B\) và \(X\), phần đó có kích thước \(\Theta(nr)\).

## 12. Vì sao thường giải bằng thừa số thay vì lập nghịch đảo?

Từ \(Ax=b\), về mặt đại số có thể viết \(x=A^{-1}b\). Nhưng ký hiệu nghịch đảo không có nghĩa là cần dựng toàn bộ ma trận nghịch đảo để giải hệ.

Để tạo \(A^{-1}\), ta phải giải

\[
AZ=I.
\]

Nghĩa là cần giải \(n\) vế phải là các vectơ cơ sở. Ngay cả khi đã có LU, bước dựng đầy đủ nghịch đảo vẫn cần thêm công việc bậc \(n^3\) và lưu kết quả bậc \(n^2\).

Nếu mục tiêu chỉ là nhận nghiệm cho một hay nhiều \(b\), giữ các thừa số rồi giải các hệ tam giác thường tránh được công việc dựng nghịch đảo không cần thiết. Cách này cũng cho phép dùng trực tiếp các thủ tục giải hệ đã được tổ chức để kiểm soát sai số.

Nghịch đảo vẫn có ý nghĩa trong chứng minh và một số bài toán cần chính các phần tử của nó. Cần tách ý nghĩa đại số của \(A^{-1}\) khỏi lựa chọn thuật toán để tính \(x\).

## 13. Khi nào được tái sử dụng các thừa số?

Điều kiện cốt lõi là ma trận hệ số trong lần giải mới vẫn đúng là \(A\) đã phân rã, với cùng thứ tự hàng và cột được hiểu trong mô hình.

Ví dụ, một mô hình cân bằng tuyến tính có dạng

\[
(I-\alpha M)x=b,
\]

trong đó \(M\) và \(\alpha\) cố định, còn \(b\) biểu diễn những nguồn tác động khác nhau. Nếu \(A=I-\alpha M\) khả nghịch, ta có thể phân rã \(A\) một lần rồi giải cho nhiều nguồn \(b\).

Nếu đổi \(\alpha\), đổi \(M\) hoặc thay đổi các hệ số biên làm biến đổi \(A\), các thừa số cũ nói chung không còn là phân rã của ma trận mới. Khi ấy cần phân rã lại hoặc dùng một phương pháp cập nhật phù hợp với chính cấu trúc thay đổi đó.

Một luồng xử lý điển hình là:

```mermaid
flowchart TD
    A["Ma trận hệ số A cố định"] --> F["Phân rã PA = LU một lần"]
    F --> STORE["Giữ L, U và hoán vị"]
    B["Vế phải b mới"] --> PERM["Tính Pb"]
    STORE --> FORWARD["Giải Ly = Pb"]
    PERM --> FORWARD
    FORWARD --> BACK["Giải Ux = y"]
    STORE --> BACK
    BACK --> X["Nghiệm x"]
```

Trong một chương trình, các thừa số nên được gắn với đúng phiên bản ma trận. Nếu ma trận đầu vào bị sửa tại chỗ sau khi phân rã, chương trình cần phân biệt rõ bản dữ liệu mới với các thừa số đang lưu.

Đối với ma trận thưa, các phần tử khác không mới có thể xuất hiện trong quá trình khử, gọi là hiện tượng điền đầy. Khi đó, chi phí và bộ nhớ phụ thuộc mạnh vào mẫu thưa và thứ tự xử lý; không thể áp nguyên các con số của ma trận đặc để dự báo hiệu quả.

## 14. Kiểm tra kết quả và hiểu đúng sai số

Với nghiệm tính được \(\widehat x\), **phần dư** là

\[
r=b-A\widehat x.
\]

Trong số học chính xác, nghiệm đúng cho \(r=0\). Trong số học dấu phẩy động, phần dư thường nhỏ nhưng không bằng không hoàn toàn.

Một cách so sánh có xét thang đo là

\[
\eta=
\frac{\|b-A\widehat x\|}
{\|A\|\,\|\widehat x\|+\|b\|},
\]

với một chuẩn vectơ và chuẩn ma trận tương thích, khi mẫu số khác không. Phần dư tương đối nhỏ cho biết nghiệm tính được phù hợp tốt với các phương trình theo thang đo này.

Tuy nhiên, phần dư nhỏ chưa bảo đảm sai số nghiệm \(\|x-\widehat x\|\) nhỏ nếu ma trận có điều kiện số xấu. Cần phân biệt sai số trong việc thỏa phương trình với độ nhạy của nghiệm đối với nhiễu dữ liệu.

Khi kiểm tra các thừa số, dùng đúng quan hệ

\[
PA\approx LU.
\]

Khi kiểm tra nghiệm, quay về hệ ban đầu:

\[
A\widehat x\approx b.
\]

Hai kiểm tra trả lời hai câu hỏi khác nhau. Thừa số có đúng không chưa tự xác nhận rằng vế phải đã được hoán vị đúng hoặc hai bước thế đã được thực hiện đúng.

Nếu thuật toán ghi đè \(A\) bằng dạng lưu gọn, cần có cách truy cập dữ liệu gốc hoặc phép nhân với \(A\) gốc để tính phần dư. Không được lấy mảng đang chứa lẫn \(L,U\) rồi coi nó vẫn là ma trận \(A\).

## 15. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Mỗi vế phải mới cần phân rã lại | Nếu \(A\) không đổi, dùng lại cùng \(L,U\) và hoán vị |
| Hệ số của \(L\) luôn lấy từ ma trận ban đầu | Hệ số ở bước sau lấy từ ma trận đã được cập nhật |
| Ma trận khả nghịch thì không cần đổi hàng | Có thể gặp pivot đầu bằng không dù ma trận khả nghịch |
| Đã có \(PA=LU\) thì giải \(Ly=b\) | Phải giải \(Ly=Pb\) |
| Hoán vị hàng làm đổi thứ tự các ẩn | Hoán vị hàng đổi thứ tự phương trình; các tọa độ của \(x\) giữ nguyên |
| Đường chéo của \(U\) là trị riêng của \(A\) | Đó là các pivot; phép khử hàng không phải phép đổi cơ sở đồng dạng |
| Tái sử dụng thừa số nghĩa là giữ nguyên nghiệm | Nghiệm thay đổi theo \(b\); chỉ giữ phần xử lý ma trận |
| Cần lập \(A^{-1}\) để dùng nhiều lần | Có thể giữ thừa số và thực hiện các phép giải tam giác |
| Pivot từng phần loại bỏ mọi vấn đề số | Nó không bảo đảm mọi trường hợp và không sửa độ nhạy vốn có của hệ |
| Ma trận thay một vài hệ số vẫn dùng LU cũ | Nói chung phải cập nhật hợp lệ hoặc phân rã lại |
| Phần dư nhỏ luôn nghĩa là nghiệm rất chính xác | Độ chính xác nghiệm còn phụ thuộc điều kiện số của ma trận |

## 16. Bài tập tự kiểm tra

### Bài 1: Tìm LU và giải hai vế phải

Cho

\[
A=\begin{bmatrix}2&1\\6&4\end{bmatrix},
\quad
b^{(1)}=\begin{bmatrix}3\\10\end{bmatrix},
\quad
b^{(2)}=\begin{bmatrix}1\\2\end{bmatrix}.
\]

Tìm \(L,U\) không đổi hàng và nghiệm của hai hệ.

**Lời giải:** Hệ số khử là \(m_{21}=3\), nên

\[
L=\begin{bmatrix}1&0\\3&1\end{bmatrix},
\qquad
U=\begin{bmatrix}2&1\\0&1\end{bmatrix}.
\]

Với \(b^{(1)}\), thế tiến cho \(y=(3,1)^T\), thế lùi cho \(x^{(1)}=(1,1)^T\).

Với \(b^{(2)}\), thế tiến cho \(y=(1,-1)^T\), thế lùi cho \(x^{(2)}=(1,-1)^T\). Hai hệ sử dụng cùng một phân rã.

### Bài 2: Đổi hàng phải đi cùng vế phải

Cho

\[
A=\begin{bmatrix}0&1\\2&3\end{bmatrix},
\qquad b=\begin{bmatrix}2\\8\end{bmatrix}.
\]

Hãy tìm một phân rã \(PA=LU\) và nghiệm.

**Lời giải:** Chọn \(P\) đổi hai hàng. Khi đó

\[
PA=\begin{bmatrix}2&3\\0&1\end{bmatrix},
\quad L=I_2,
\quad U=PA,
\quad Pb=(8,2)^T.
\]

Giải \(Ux=Pb\) cho \(x_2=2\), \(x_1=1\). Kiểm tra \(A(1,2)^T=(2,8)^T\).

### Bài 3: Đếm chi phí tái sử dụng

Một hệ đặc kích thước \(n\) cần giải cho \(r\) vế phải. Hãy viết bậc chi phí nếu phân rã lại từng lần và nếu dùng lại thừa số.

**Lời giải:** Phân rã lại cho chi phí \(\Theta(rn^3)\). Phân rã một lần rồi giải các hệ tam giác cho chi phí \(\Theta(n^3+rn^2)\). Khi \(r\) tăng rất lớn, phần \(rn^2\) không thể bỏ qua.

### Bài 4: Ma trận hệ số có còn như cũ không?

Đã phân rã \(A=I-\alpha M\). Với mỗi thay đổi sau, có thể dùng nguyên các thừa số cũ không: chỉ đổi \(b\); đổi \(\alpha\); sửa một phần tử của \(M\)?

**Lời giải:** Chỉ đổi \(b\) thì có thể dùng lại. Hai thay đổi còn lại nói chung làm thay đổi \(A\), nên không thể mặc nhiên dùng nguyên thừa số cũ. Trường hợp đặc biệt mà thay đổi vẫn giữ nguyên \(A\) cần được xác nhận từ chính dữ liệu.

### Bài 5: Một pivot bằng không nói lên điều gì?

Ma trận \(A=\begin{bmatrix}0&1\\1&0\end{bmatrix}\) có phần tử \(a_{11}=0\). Có thể kết luận \(A\) suy biến không?

**Lời giải:** Không. \(\det A=-1\), nên \(A\) khả nghịch. Chỉ cần đổi hai hàng trước khi khử. Một pivot đang xét bằng không khác với việc không có phần tử thích hợp nào trong phần cột còn lại để thay pivot.

### Bài 6: Tính định thức từ các thừa số

Giả sử \(PA=LU\), đường chéo \(L\) bằng \(1\), và \(P\) được tạo bởi \(s\) lần đổi chỗ hai hàng. Viết \(\det A\) theo các phần tử đường chéo của \(U\).

**Lời giải:** Từ tính nhân của định thức,

\[
\det(P)\det(A)=\det(L)\det(U).
\]

Vì \(\det P=(-1)^s\), \(\det L=1\), nên

\[
\det A=(-1)^s\prod_{i=1}^{n}u_{ii}.
\]

Công thức dùng các pivot để tính định thức; nó không biến các pivot thành trị riêng của ma trận ban đầu.

## 17. Những điểm cần ghi nhớ

Phân rã LU lưu lại phép khử của ma trận hệ số. Với quy ước có pivot \(PA=LU\), mỗi hệ \(Ax=b\) được giải bằng ba thao tác: hoán vị thành \(Pb\), thế tiến trong \(Ly=Pb\), rồi thế lùi trong \(Ux=y\).

Khi \(A\) cố định, chỉ cần phân rã một lần. Nhiều vế phải có thể được xử lý lần lượt hoặc gom thành ma trận \(B\), với chi phí đặc tổng quát giảm từ \(\Theta(rn^3)\) xuống \(\Theta(n^3+rn^2)\).

Việc tái sử dụng luôn phải gắn với đúng ma trận đã phân rã. Trong tính toán gần đúng, chọn pivot, theo dõi phần dư và hiểu độ nhạy của hệ giúp đánh giá chất lượng nghiệm, bên cạnh tính đúng đắn của các phép biến đổi đại số.