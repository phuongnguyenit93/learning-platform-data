# Cơ sở, tọa độ theo cơ sở và số chiều

Trong chương **Vectơ và không gian**, bài học này trình bày ba khái niệm gắn chặt với nhau: cơ sở của một không gian vectơ, tọa độ của một vectơ theo cơ sở và số chiều của không gian. Cơ sở là một tập vectơ vừa sinh ra toàn bộ không gian bằng các tổ hợp tuyến tính, vừa độc lập tuyến tính. Nhờ tính chất đó, mỗi vectơ có một biểu diễn duy nhất theo cơ sở; số hệ số trong biểu diễn chính là số chiều của không gian hữu hạn chiều. Chọn cơ sở thích hợp giúp chuyển các phép toán vectơ thành phép toán trên các bộ số, ma trận và thuật toán.

Bài học thuộc mô-đun `COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS`. Mô-đun xây nền tảng toán học cho khoa học máy tính qua logic, tập hợp, quan hệ, hàm, chứng minh, quy nạp và toán rời rạc; đồng thời rèn khả năng lập luận về tính đúng đắn, phân tích tăng trưởng thuật toán và mô hình hóa vấn đề bằng ký hiệu, cấu trúc toán học. Trong khoa học máy tính, cơ sở và tọa độ xuất hiện trong biểu diễn dữ liệu, đồ họa, xử lý tín hiệu, học máy, giải hệ tuyến tính và giảm số chiều.

Sau bài học, người học có thể:

- Phân biệt tổ hợp tuyến tính, không gian sinh và độc lập tuyến tính.
- Định nghĩa cơ sở bằng hai điều kiện sinh và độc lập tuyến tính.
- Giải thích vì sao biểu diễn theo một cơ sở là duy nhất.
- Tìm tọa độ của vectơ theo cơ sở cho trước.
- Kiểm tra một tập vectơ có phải cơ sở hay không bằng phép khử Gauss hoặc định thức.
- Xác định số chiều từ số vectơ trong một cơ sở.
- Liên hệ số chiều với hạng ma trận, không gian con và định lý hạng–không gian-kernel.
- Đổi tọa độ giữa hai cơ sở và diễn giải ma trận chuyển cơ sở.
- Nhận diện các lỗi thường gặp khi trộn vectơ với cột tọa độ.

## 1. Không gian vectơ và tổ hợp tuyến tính

Một **không gian vectơ** (*vector space*) `V` trên trường số `F` là tập hợp có phép cộng vectơ và phép nhân vectơ với vô hướng, thỏa các tiên đề của không gian vectơ. Trong các ví dụ cơ bản, `F` thường là `\mathbb R` hoặc `\mathbb C`.

Nếu `v₁,...,vₖ∈V` và `a₁,...,aₖ∈F`, biểu thức:

\[
a_1v_1+a_2v_2+\cdots+a_kv_k
\]

được gọi là một **tổ hợp tuyến tính** (*linear combination*) của các vectơ `v₁,...,vₖ`.

Ví dụ trong `\mathbb R^2`, với:

\[
v_1=(1,0),\qquad v_2=(0,1),
\]

ta có:

\[
(3,-2)=3v_1-2v_2.
\]

Hai hệ số `3` và `−2` cho biết cách kết hợp hai vectơ để tạo ra vectơ đích.

## 2. Không gian sinh

Tập hợp tất cả các tổ hợp tuyến tính của `v₁,...,vₖ` được gọi là **không gian sinh** (*span*) của chúng:

\[
\boxed{
\operatorname{span}\{v_1,\ldots,v_k\}
=\left\{\sum_{i=1}^{k}a_iv_i:a_i\in F\right\}.
}
\]

Không gian sinh là không gian con nhỏ nhất của `V` chứa tất cả các vectơ đã cho.

Một tập vectơ **sinh ra** `V` nếu:

\[
\operatorname{span}\{v_1,\ldots,v_k\}=V.
\]

Điều này có nghĩa mọi vectơ trong `V` đều biểu diễn được thành tổ hợp tuyến tính của tập đã chọn.

### Ví dụ trong mặt phẳng

Hai vectơ:

\[
v_1=(1,1),\qquad v_2=(1,-1)
\]

sinh ra `\mathbb R^2`. Thật vậy, với một vectơ bất kỳ `(x,y)`, ta giải:

\[
(x,y)=a(1,1)+b(1,-1).
\]

So sánh tọa độ:

\[
a+b=x,\qquad a-b=y.
\]

Hệ có nghiệm:

\[
a=\frac{x+y}{2},\qquad
b=\frac{x-y}{2}.
\]

Vì mọi `(x,y)` đều có thể được biểu diễn, hai vectơ sinh ra toàn bộ mặt phẳng.

## 3. Độc lập tuyến tính

Các vectơ `v₁,...,vₖ` được gọi là **độc lập tuyến tính** (*linearly independent*) nếu phương trình:

\[
a_1v_1+\cdots+a_kv_k=0
\]

chỉ có nghiệm:

\[
a_1=a_2=\cdots=a_k=0.
\]

Nếu tồn tại một nghiệm mà ít nhất một hệ số khác 0, các vectơ phụ thuộc tuyến tính.

Trực giác: trong một tập độc lập tuyến tính, không vectơ nào có thể được tạo thành từ tổ hợp tuyến tính của các vectơ còn lại.

### Ví dụ phụ thuộc

Trong `\mathbb R^2`, xét:

\[
v_1=(1,2),\qquad v_2=(2,4).
\]

Ta có `v₂=2v₁`, nên:

\[
-2v_1+v_2=0
\]

với các hệ số không đồng thời bằng 0. Hai vectơ phụ thuộc tuyến tính.

### Ví dụ độc lập

Hai vectơ `(1,1)` và `(1,−1)` độc lập tuyến tính vì:

\[
a(1,1)+b(1,-1)=(0,0)
\]

dẫn đến:

\[
a+b=0,\qquad a-b=0,
\]

và nghiệm duy nhất là `a=b=0`.

## 4. Định nghĩa cơ sở

Một tập vectơ `B={v₁,...,vₙ}` là **cơ sở** (*basis*) của không gian vectơ `V` nếu đồng thời thỏa hai điều kiện:

1. `B` sinh ra `V`.
2. `B` độc lập tuyến tính.

Viết gọn:

\[
\boxed{B\text{ là cơ sở của }V
\iff \operatorname{span}(B)=V
\text{ và }B\text{ độc lập tuyến tính}.}
\]

Hai điều kiện đảm nhiệm hai vai trò khác nhau:

- Điều kiện sinh bảo đảm không thiếu vectơ nào trong không gian.
- Điều kiện độc lập bảo đảm không có vectơ thừa và biểu diễn không bị dư thừa.

Một tập sinh nhưng phụ thuộc có thể chứa vectơ thừa. Một tập độc lập nhưng không sinh ra toàn bộ `V` chỉ là một phần của cơ sở, chưa phải cơ sở của `V`.

## 5. Vì sao tọa độ theo cơ sở là duy nhất?

Giả sử `B={v₁,...,vₙ}` là cơ sở của `V`. Do `B` sinh ra `V`, mọi `v∈V` có ít nhất một biểu diễn:

\[
v=a_1v_1+\cdots+a_nv_n.
\]

Ta chứng minh biểu diễn đó là duy nhất.

Giả sử cũng có một biểu diễn khác:

\[
v=b_1v_1+\cdots+b_nv_n.
\]

Lấy hai đẳng thức trừ nhau:

\[
(a_1-b_1)v_1+\cdots+(a_n-b_n)v_n=0.
\]

Vì các vectơ của cơ sở độc lập tuyến tính, mọi hệ số phải bằng 0:

\[
a_i-b_i=0\quad\text{với mọi }i.
\]

Suy ra `aᵢ=bᵢ` với mọi `i`. Vậy biểu diễn theo cơ sở tồn tại và duy nhất.

Đây là lý do ta có thể dùng một bộ `n` số để đại diện chính xác cho một vectơ trong không gian `n` chiều.

## 6. Tọa độ của vectơ theo cơ sở

Cho cơ sở có thứ tự:

\[
B=(v_1,v_2,\ldots,v_n).
\]

Với mỗi `v∈V`, biểu diễn duy nhất:

\[
v=a_1v_1+a_2v_2+\cdots+a_nv_n.
\]

Ta gọi bộ hệ số:

\[
\boxed{
[v]_B=\begin{bmatrix}
a_1\\a_2\\\vdots\\a_n
\end{bmatrix}
}
\]

là **vectơ tọa độ** (*coordinate vector*) của `v` theo cơ sở `B`.

Lưu ý: `v` là một phần tử của không gian vectơ `V`; `[v]B` là cột số biểu diễn phần tử đó theo một cơ sở có thứ tự. Nếu đổi cơ sở, vectơ hình học `v` không đổi nhưng cột tọa độ có thể thay đổi.

Thứ tự các vectơ trong cơ sở là quan trọng. Nếu đổi thứ tự `v₁` và `v₂`, thứ tự các thành phần trong cột tọa độ cũng đổi theo.

## 7. Ví dụ tính tọa độ trong `\mathbb R^2`

Cho cơ sở:

\[
B=((1,1),(1,-1)).
\]

Tìm tọa độ của:

\[
v=(5,1).
\]

Ta cần tìm `a,b` sao cho:

\[
(5,1)=a(1,1)+b(1,-1).
\]

Suy ra hệ:

\[
\begin{cases}
a+b=5,\\
a-b=1.
\end{cases}
\]

Cộng hai phương trình được `2a=6`, nên `a=3`. Thay vào phương trình đầu, `b=2`.

Vậy:

\[
\boxed{[v]_B=\begin{bmatrix}3\\2\end{bmatrix}.}
\]

Kiểm tra:

\[
3(1,1)+2(1,-1)=(5,1).
\]

## 8. Cơ sở chuẩn và cơ sở không chuẩn

Trong `\mathbb R^n`, **cơ sở chuẩn** (*standard basis*) là:

\[
e_1=(1,0,\ldots,0),\quad
e_2=(0,1,\ldots,0),\quad\ldots,\quad
e_n=(0,0,\ldots,1).
\]

Với cơ sở này, tọa độ của vectơ chính là các thành phần quen thuộc:

\[
v=(x_1,\ldots,x_n)
\quad\Longrightarrow\quad
[v]_{std}=\begin{bmatrix}x_1\\\vdots\\x_n\end{bmatrix}.
\]

Tuy nhiên, một không gian có thể có nhiều cơ sở khác nhau. Cơ sở không chuẩn đôi khi mô tả cấu trúc bài toán tốt hơn, ví dụ các hướng chính của dữ liệu, các mode dao động hoặc các thành phần độc lập của một mô hình.

## 9. Cơ sở của các không gian vectơ quen thuộc

### 9.1. Không gian `\mathbb R^n`

Cơ sở chuẩn của `\mathbb R^n` gồm `n` vectơ đơn vị, nên:

\[
\dim(\mathbb R^n)=n.
\]

### 9.2. Không gian đa thức

Gọi `P₂` là không gian các đa thức thực có bậc không vượt quá 2:

\[
P_2=\{a+bx+cx^2:a,b,c\in\mathbb R\}.
\]

Một cơ sở là:

\[
B=(1,x,x^2).
\]

Mọi đa thức trong `P₂` có biểu diễn duy nhất:

\[
p(x)=a\cdot1+b\cdot x+c\cdot x^2.
\]

Vì vậy:

\[
[p]_B=\begin{bmatrix}a\\b\\c\end{bmatrix},
\qquad \dim(P_2)=3.
\]

### 9.3. Không gian ma trận

Không gian `M_{2×2}(\mathbb R)` gồm các ma trận thực `2×2`. Một cơ sở là:

\[
E_{11}=\begin{bmatrix}1&0\\0&0\end{bmatrix},\quad
E_{12}=\begin{bmatrix}0&1\\0&0\end{bmatrix},
\]

\[
E_{21}=\begin{bmatrix}0&0\\1&0\end{bmatrix},\quad
E_{22}=\begin{bmatrix}0&0\\0&1\end{bmatrix}.
\]

Mọi ma trận:

\[
A=\begin{bmatrix}a&b\\c&d\end{bmatrix}
=aE_{11}+bE_{12}+cE_{21}+dE_{22}.
\]

Do đó:

\[
\dim(M_{2\times2}(\mathbb R))=4.
\]

## 10. Số chiều của không gian vectơ

Nếu `V` có một cơ sở gồm `n` vectơ và mọi cơ sở của `V` đều có cùng số lượng phần tử, số `n` đó được gọi là **số chiều** (*dimension*) của `V`:

\[
\boxed{\dim(V)=n.}
\]

Định lý cơ bản của đại số tuyến tính bảo đảm rằng mọi cơ sở của một không gian vectơ hữu hạn chiều đều có cùng số phần tử. Vì vậy số chiều là thuộc tính của không gian, không phụ thuộc cơ sở được chọn.

Ví dụ:

| Không gian | Một cơ sở | Số chiều |
|---|---|---:|
| `\mathbb R^2` | `((1,0),(0,1))` | 2 |
| `\mathbb R^3` | Ba vectơ đơn vị | 3 |
| `P₂` | `(1,x,x²)` | 3 |
| `M_{2×2}(\mathbb R)` | `(E₁₁,E₁₂,E₂₁,E₂₂)` | 4 |
| `P_n` | `(1,x,...,xⁿ)` | `n+1` |

Không gian chỉ gồm vectơ không `{0}` có cơ sở rỗng và số chiều bằng 0.

## 11. Các hệ quả về số chiều

Với không gian hữu hạn chiều `V` có số chiều `n`:

- Mọi tập gồm hơn `n` vectơ đều phụ thuộc tuyến tính.
- Mọi tập độc lập tuyến tính có nhiều nhất `n` vectơ.
- Mọi tập sinh ra `V` phải có ít nhất `n` vectơ.
- Một tập gồm đúng `n` vectơ là cơ sở nếu nó độc lập tuyến tính.
- Một tập gồm đúng `n` vectơ là cơ sở nếu nó sinh ra `V`.

Hai tiêu chuẩn cuối rất hữu ích trong tính toán: khi biết số chiều là `n`, chỉ cần kiểm tra một trong hai tính chất cho tập có đúng `n` vectơ.

### Bổ đề trao đổi trực giác

Nếu một tập có `n` vectơ độc lập tuyến tính trong không gian `n` chiều, không thể thêm vectơ độc lập thứ `n+1`; đồng thời tập đã đủ số lượng để sinh ra toàn bộ không gian. Ngược lại, nếu `n` vectơ sinh ra `V`, không vectơ nào có thể là tổ hợp tuyến tính của các vectơ còn lại, vì khi đó bỏ vectơ thừa vẫn sinh ra `V` bằng ít hơn `n` vectơ, mâu thuẫn với số chiều.

## 12. Kiểm tra một tập vectơ có phải cơ sở hay không

Giả sử có `n` vectơ trong `\mathbb R^n`:

\[
v_1,\ldots,v_n.
\]

Đặt ma trận `A` có các cột là các vectơ này:

\[
A=\begin{bmatrix}|&|&&|\\v_1&v_2&\cdots&v_n\\|&|&&|\end{bmatrix}.
\]

Các cột của `A` tạo thành cơ sở của `\mathbb R^n` khi và chỉ khi `A` khả nghịch. Các điều kiện tương đương:

\[
\det(A)\ne0
\]

\[
\operatorname{rank}(A)=n
\]

\[
\text{các cột của }A\text{ độc lập tuyến tính}
\]

\[
\text{các cột của }A\text{ sinh ra }\mathbb R^n.
\]

Nếu số vectơ khác số chiều hoặc các vectơ nằm trong không gian khác, ta dùng hạng ma trận để kiểm tra độc lập và sinh, không thể chỉ dựa vào định thức vuông.

### Ví dụ

Cho:

\[
v_1=\begin{bmatrix}1\\2\end{bmatrix},\qquad
v_2=\begin{bmatrix}3\\1\end{bmatrix}.
\]

Ma trận có hai cột:

\[
A=\begin{bmatrix}1&3\\2&1\end{bmatrix}.
\]

Định thức:

\[
\det(A)=1\cdot1-3\cdot2=-5\ne0.
\]

Vậy hai vectơ độc lập tuyến tính và tạo thành cơ sở của `\mathbb R²`.

## 13. Tìm cơ sở bằng khử Gauss

Với một tập vectơ có thể có vectơ thừa, ta xếp các vectơ thành cột của ma trận rồi đưa ma trận về dạng bậc thang bằng phép biến đổi sơ cấp trên hàng.

Các cột ứng với vị trí pivot trong ma trận ban đầu tạo thành một cơ sở cho không gian cột. Số pivot bằng hạng ma trận và bằng số vectơ trong cơ sở tìm được.

Ví dụ, xét ba vectơ trong `\mathbb R^3`:

\[
v_1=\begin{bmatrix}1\\0\\1\end{bmatrix},\quad
v_2=\begin{bmatrix}0\\1\\1\end{bmatrix},\quad
v_3=\begin{bmatrix}1\\1\\2\end{bmatrix}.
\]

Ta nhận thấy:

\[
v_3=v_1+v_2.
\]

Vì vậy ba vectơ phụ thuộc tuyến tính. Hai vectơ `v₁,v₂` độc lập và sinh ra cùng không gian cột; một cơ sở là:

\[
B=(v_1,v_2),\qquad \dim(\operatorname{span}\{v_1,v_2,v_3\})=2.
\]

## 14. Tọa độ và phép toán tuyến tính

Cho cơ sở có thứ tự `B=(v₁,...,vₙ)`. Nếu:

\[
u=\sum_{i=1}^na_iv_i,\qquad
v=\sum_{i=1}^nb_iv_i,
\]

thì:

\[
[u+v]_B=[u]_B+[v]_B.
\]

Với vô hướng `c`:

\[
[cu]_B=c[u]_B.
\]

Do đó ánh xạ lấy tọa độ:

\[
\phi_B:V\to\mathbb F^n,\qquad
\phi_B(v)=[v]_B
\]

là một **đẳng cấu tuyến tính** (*linear isomorphism*) khi `V` có cơ sở hữu hạn `B`. Nó bảo toàn phép cộng và nhân vô hướng, đồng thời là song ánh.

Điều này cho phép chuyển bài toán trong `V` sang bài toán trên các cột số trong `\mathbb F^n` mà không mất thông tin.

## 15. Ma trận của một cơ sở và cách tìm tọa độ

Trong `\mathbb R^n`, viết các vectơ cơ sở theo tọa độ chuẩn và đặt chúng làm cột của ma trận:

\[
B=\begin{bmatrix}|&|&&|\\
b_1&b_2&\cdots&b_n\\
|&|&&|
\end{bmatrix}.
\]

Nếu `x` là cột tọa độ chuẩn của vectơ `v`, còn `c=[v]_B` là cột tọa độ theo cơ sở `B`, thì:

\[
\boxed{x=Bc.}
\]

Nếu `B` là cơ sở, ma trận này khả nghịch và:

\[
\boxed{[v]_B=c=B^{-1}x.}
\]

Trong thực hành số, ta thường giải hệ tuyến tính `Bc=x` bằng khử Gauss hoặc phân rã ma trận thay vì tính ma trận nghịch đảo tường minh.

## 16. Đổi tọa độ giữa hai cơ sở

Cho hai cơ sở `B=(b₁,...,bₙ)` và `C=(c₁,...,cₙ)` của `\mathbb R^n`. Gọi ma trận có các cột là tọa độ chuẩn của các vectơ trong hai cơ sở lần lượt là `B` và `C`.

Với cùng một vectơ `v`:

\[
v=B[v]_B=C[v]_C.
\]

Suy ra:

\[
\boxed{[v]_C=C^{-1}B[v]_B.}
\]

Ma trận:

\[
P_{C\leftarrow B}=C^{-1}B
\]

được gọi là **ma trận chuyển tọa độ từ cơ sở `B` sang cơ sở `C`**. Nó biến cột tọa độ theo `B` thành cột tọa độ theo `C`.

### Ví dụ đổi cơ sở

Lấy `B` là cơ sở chuẩn của `\mathbb R²` và:

\[
C=((1,1),(1,-1)),\qquad
C=\begin{bmatrix}1&1\\1&-1\end{bmatrix}.
\]

Ta có:

\[
C^{-1}=\frac12\begin{bmatrix}1&1\\1&-1\end{bmatrix}.
\]

Vì `B=I`, ma trận chuyển từ tọa độ chuẩn sang tọa độ theo `C` là:

\[
P_{C\leftarrow B}=C^{-1}.
\]

Với `v=(5,1)`, tọa độ chuẩn là:

\[
[v]_B=\begin{bmatrix}5\\1\end{bmatrix}.
\]

Do đó:

\[
[v]_C=
\frac12\begin{bmatrix}1&1\\1&-1\end{bmatrix}
\begin{bmatrix}5\\1\end{bmatrix}
=\begin{bmatrix}3\\2\end{bmatrix}.
\]

Kết quả trùng với phép giải tổ hợp tuyến tính trực tiếp ở phần trước.

## 17. Số chiều của không gian con

Nếu `W` là không gian con của không gian hữu hạn chiều `V`, mọi tập độc lập tuyến tính trong `W` cũng độc lập trong `V`. Vì vậy:

\[
\boxed{\dim(W)\le\dim(V).}
\]

Nếu `W₁` và `W₂` là hai không gian con hữu hạn chiều của `V`, ta có công thức:

\[
\boxed{
\dim(W_1+W_2)
=\dim(W_1)+\dim(W_2)-\dim(W_1\cap W_2).
}
\]

Ở đây:

\[
W_1+W_2=\{u+v:u\in W_1,v\in W_2\}.
\]

Nếu `W₁∩W₂={0}`, tổng là tổng trực tiếp và:

\[
\dim(W_1\oplus W_2)
=\dim(W_1)+\dim(W_2).
\]

## 18. Hạng ma trận và định lý hạng–không gian-kernel

Với ma trận `A` biểu diễn ánh xạ tuyến tính:

\[
A:\mathbb F^n\to\mathbb F^m,
\]

**không gian cột** của `A` là ảnh của ánh xạ, còn **không gian-kernel** (*null space*) là:

\[
\ker(A)=\{x\in\mathbb F^n:Ax=0\}.
\]

Hạng ma trận `rank(A)` là số chiều của không gian cột. Định lý hạng–không gian-kernel (*rank–nullity theorem*) phát biểu:

\[
\boxed{\operatorname{rank}(A)+\dim\ker(A)=n.}
\]

Số chiều miền xác định bằng tổng số chiều ảnh và kernel. Đây là công cụ quan trọng để xác định số nghiệm tự do của hệ tuyến tính và số chiều của không gian nghiệm.

Ví dụ, nếu `A` có 5 cột và hạng bằng 3, thì:

\[
\dim\ker(A)=5-3=2.
\]

Hệ thuần nhất `Ax=0` có hai biến tự do trong một cơ sở của không gian nghiệm.

## 19. Không gian vô hạn chiều

Không phải mọi không gian vectơ đều có cơ sở hữu hạn. Ví dụ, không gian tất cả đa thức thực:

\[
P=\{a_0+a_1x+\cdots+a_kx^k:k\ge0\}
\]

có cơ sở:

\[
\{1,x,x^2,x^3,\ldots\}.
\]

Tập này có vô hạn phần tử, nhưng mỗi đa thức riêng lẻ chỉ là tổ hợp tuyến tính hữu hạn của các phần tử cơ sở. Không gian này có số chiều vô hạn đếm được.

Trong các bài toán máy tính với vectơ hữu hạn chiều, ta thường làm việc trong `\mathbb R^n` hoặc không gian hữu hạn chiều khác. Tuy nhiên, ý tưởng cơ sở vẫn mở rộng sang không gian hàm và các mô hình vô hạn chiều, với những vấn đề hội tụ bổ sung.

## 20. Ứng dụng trong khoa học máy tính

### Biểu diễn dữ liệu

Một bản ghi gồm `n` đặc trưng số có thể được biểu diễn bằng vectơ trong `\mathbb R^n`. Cơ sở lựa chọn xác định các trục tọa độ để mô tả dữ liệu. Nếu chọn một cơ sở thích hợp, các thành phần có thể dễ diễn giải hoặc dễ xử lý hơn.

### Đồ họa và hình học

Trong đồ họa 2D/3D, tọa độ theo cơ sở thế giới, cơ sở camera hoặc cơ sở vật thể cho phép chuyển cùng một điểm giữa các hệ tham chiếu. Ma trận chuyển cơ sở là thành phần của các phép biến đổi tọa độ.

### Học máy và giảm số chiều

Các thuật toán như phân tích thành phần chính (PCA) tìm các hướng trực giao thể hiện phần lớn phương sai dữ liệu. Các hướng này tạo thành một cơ sở mới trong không gian đặc trưng; chiếu dữ liệu lên một số hướng đầu giúp giảm số chiều.

### Giải hệ tuyến tính

Khi biểu diễn bài toán bằng `Ax=b`, số chiều và hạng cho biết hệ có nghiệm hay không, nghiệm có duy nhất hay không và có bao nhiêu bậc tự do. Chọn cơ sở thích hợp cho không gian cột hoặc không gian-kernel có thể giúp phân tích cấu trúc nghiệm.

### Nén và biểu diễn tín hiệu

Một tín hiệu hữu hạn có thể được biểu diễn theo cơ sở Fourier, wavelet hoặc cơ sở khác. Hệ số tọa độ cho biết mức đóng góp của từng thành phần cơ sở. Chọn cơ sở phù hợp có thể làm biểu diễn thưa hơn và hỗ trợ nén.

## 21. Những lỗi thường gặp

| Lỗi | Vì sao sai hoặc chưa đủ? | Cách khắc phục |
|---|---|---|
| Chỉ kiểm tra tập vectơ sinh ra không gian | Tập sinh có thể chứa vectơ thừa và phụ thuộc | Kiểm tra thêm độc lập tuyến tính |
| Chỉ kiểm tra độc lập tuyến tính | Tập độc lập có thể không sinh toàn bộ không gian | Kiểm tra cả hai điều kiện của cơ sở |
| Cho rằng cơ sở là duy nhất | Một không gian có thể có nhiều cơ sở | Phân biệt cơ sở cụ thể với số chiều bất biến |
| Cho rằng tọa độ là bản thân vectơ | Tọa độ phụ thuộc cơ sở và thứ tự cơ sở | Ghi rõ `[v]B` hoặc `[v]C` |
| Đổi thứ tự cơ sở nhưng không đổi thứ tự tọa độ | Mỗi thành phần gắn với một vectơ cơ sở cụ thể | Giữ nhất quán thứ tự trong toàn bộ phép tính |
| Dùng định thức cho ma trận không vuông | Định thức chỉ xác định cho ma trận vuông | Dùng hạng và khử Gauss cho trường hợp tổng quát |
| Nhầm ma trận cơ sở với ma trận chuyển tọa độ | Một ma trận chứa các vectơ cơ sở; ma trận chuyển còn phụ thuộc chiều chuyển | Viết rõ `P_{C←B}=C⁻¹B` |
| Dùng nhầm chiều nhân ma trận chuyển | Có thể chuyển từ `C` sang `B` thay vì `B` sang `C` | Kiểm tra công thức `v=B[v]B=C[v]C` |
| Coi nhiều bản ghi dữ liệu là nhiều chiều độc lập | Các đặc trưng có thể phụ thuộc tuyến tính | Tính hạng và kiểm tra quan hệ giữa các cột |
| Quên điều kiện hữu hạn chiều | Một số kết quả đếm vectơ cần giả thiết hữu hạn chiều | Nêu rõ phạm vi và giả thiết trước khi áp dụng |

## 22. Quy trình tìm cơ sở và tọa độ

Khi được giao một tập vectơ hoặc yêu cầu biểu diễn một vectơ theo cơ sở, hãy làm theo:

1. **Xác định không gian:** nêu trường vô hướng và kiểu phần tử, ví dụ `\mathbb R^n`, đa thức hoặc ma trận.
2. **Xác định tập vectơ:** ghi rõ thứ tự các vectơ nếu đang xét tọa độ.
3. **Kiểm tra độc lập:** giải phương trình tổ hợp tuyến tính bằng 0 hoặc khử Gauss.
4. **Kiểm tra sinh:** xác định hạng và so sánh với số chiều của không gian đích.
5. **Kết luận cơ sở:** chỉ kết luận khi có đủ cả hai điều kiện, hoặc dùng tiêu chuẩn `n` vectơ trong không gian `n` chiều.
6. **Lập ma trận cơ sở:** đặt các vectơ cơ sở thành cột theo đúng thứ tự.
7. **Tìm tọa độ:** giải `Bc=x` để tìm cột hệ số `c`.
8. **Đổi cơ sở nếu cần:** dùng `P_{C←B}=C⁻¹B` để chuyển cột tọa độ từ `B` sang `C`.
9. **Kiểm tra:** thay tọa độ trở lại tổ hợp tuyến tính để xác nhận thu được vectơ ban đầu.
10. **Diễn giải số chiều:** liên hệ số vectơ cơ sở với số chiều và hạng của ma trận.

Trước khi kết luận, hãy tự hỏi:

- Tập vectơ có sinh ra toàn bộ không gian đang xét không?
- Có tổ hợp tuyến tính không tầm thường nào bằng vectơ không không?
- Cơ sở đã được sắp thứ tự rõ ràng chưa?
- Cột tọa độ đang thuộc cơ sở nào?
- Ma trận cơ sở được lập bằng vectơ làm cột hay làm hàng, và công thức đang nhất quán với lựa chọn đó không?
- Kết quả tọa độ có tái tạo đúng vectơ ban đầu không?

## 23. Ghi nhớ

- Cơ sở là tập vectơ vừa sinh ra toàn bộ không gian vừa độc lập tuyến tính.
- Mọi vectơ trong không gian hữu hạn chiều có biểu diễn duy nhất theo một cơ sở đã chọn.
- Cột tọa độ `[v]B` là bộ hệ số của biểu diễn theo cơ sở có thứ tự `B`.
- Số chiều là số phần tử trong mọi cơ sở của không gian hữu hạn chiều và không phụ thuộc cơ sở.
- Trong `\mathbb R^n`, `n` vectơ là cơ sở khi và chỉ khi ma trận có các vectơ ấy làm cột có hạng `n` (tương đương định thức khác 0).
- Ma trận cơ sở `B` biến tọa độ theo `B` thành tọa độ chuẩn bằng `x=B[v]B`.
- Đổi từ cơ sở `B` sang `C` bằng `[v]C=C⁻¹B[v]B`.
- Với không gian con, `dim(W)≤dim(V)` và `dim(W₁+W₂)=dim(W₁)+dim(W₂)−dim(W₁∩W₂)`.
- Định lý hạng–không gian-kernel: `rank(A)+dim ker(A)=n` với `n` là số cột của `A`.
- Cơ sở giúp biểu diễn, biến đổi và giải bài toán trong đồ họa, học máy, xử lý tín hiệu và hệ tuyến tính.
