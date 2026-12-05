# Không gian riêng và bội của trị riêng

Trong **Computer Science Mathematical Foundations**, trị riêng và vectơ riêng giúp nhận ra những đường một chiều được giữ bất biến bởi phép biến đổi tuyến tính: ảnh của một vectơ riêng luôn là bội vô hướng của chính nó. Khi một trị riêng lặp lại, cần biết có bao nhiêu hướng độc lập cùng thuộc trị riêng đó. Khái niệm **không gian riêng** (eigenspace) và hai loại **bội của trị riêng** trả lời câu hỏi này.

Không gian riêng gom tất cả vectơ riêng ứng với cùng một trị riêng, cùng với vectơ không. **Bội đại số** (algebraic multiplicity) đếm số lần trị riêng xuất hiện như một nghiệm của đa thức đặc trưng; **bội hình học** (geometric multiplicity) là số chiều của không gian riêng. Hai bội có liên hệ chặt chẽ, nhưng không nhất thiết bằng nhau.

Bài học định nghĩa các khái niệm này, chứng minh quan hệ giữa hai loại bội, minh họa bằng các ma trận có trị riêng lặp, rồi giải thích cách chúng quyết định khả năng chéo hóa ma trận.

## 1. Nhắc lại trị riêng và vectơ riêng

Cho \(V\) là không gian vectơ hữu hạn chiều trên trường \(\mathbb F\), và \(T:V\to V\) là phép biến đổi tuyến tính. Một vô hướng \(\lambda\in\mathbb F\) được gọi là **trị riêng** (eigenvalue) của \(T\) nếu tồn tại vectơ \(v\ne0\) sao cho:

\[
T(v)=\lambda v.
\]

Vectơ \(v\ne0\) thỏa đẳng thức trên được gọi là **vectơ riêng** (eigenvector) ứng với \(\lambda\).

Nếu biểu diễn \(T\) bằng ma trận vuông \(A\), phương trình trở thành:

\[
Av=\lambda v
\]

hoặc:

\[
(A-\lambda I)v=0.
\]

Vì \(v\ne0\), hệ thuần nhất phải có nghiệm khác không. Do đó:

\[
\det(A-\lambda I)=0.
\]

Ta thường định nghĩa đa thức đặc trưng:

\[
p_A(t)=\det(tI-A).
\]

Các nghiệm của đa thức đặc trưng là các trị riêng của \(A\), trong trường đang xét hoặc trong trường mở rộng nơi đa thức phân tích được.

## 2. Không gian riêng

Với một trị riêng \(\lambda\), **không gian riêng** (eigenspace) của \(T\) ứng với \(\lambda\) là tập:

\[
\boxed{
E_\lambda=\{v\in V\mid T(v)=\lambda v\}
}.
\]

Từ phương trình \(T(v)=\lambda v\), ta viết:

\[
(T-\lambda I)v=0.
\]

Vì vậy:

\[
\boxed{E_\lambda=\ker(T-\lambda I)}.
\]

Nếu \(T\) được biểu diễn bằng ma trận \(A\), ta có:

\[
\boxed{E_\lambda=\ker(A-\lambda I)}.
\]

Nói cách khác, muốn tìm không gian riêng, ta giải hệ tuyến tính thuần nhất:

\[
(A-\lambda I)v=0
\]

và lấy toàn bộ tập nghiệm.

Không gian riêng chứa vectơ không, vì \(T(0)=0=\lambda0\). Tuy nhiên, vectơ không **không phải vectơ riêng** theo định nghĩa; vectơ riêng phải khác không. Sự phân biệt này rất quan trọng: không gian riêng là một không gian con, còn tập vectơ riêng nếu bỏ vectơ không thì không phải không gian con.

## 3. Vì sao không gian riêng là không gian con?

Ta chứng minh \(E_\lambda\) là không gian con của \(V\).

**Chứa vectơ không:**

\[
T(0)=0=\lambda0,
\]

nên \(0\in E_\lambda\).

**Đóng dưới phép cộng:**

Nếu \(u,v\in E_\lambda\), thì:

\[
T(u)=\lambda u,\qquad T(v)=\lambda v.
\]

Do \(T\) tuyến tính:

\[
T(u+v)=T(u)+T(v)
=\lambda u+\lambda v
=\lambda(u+v).
\]

Vậy \(u+v\in E_\lambda\).

**Đóng dưới phép nhân vô hướng:**

Với \(a\in\mathbb F\) và \(u\in E_\lambda\):

\[
T(au)=aT(u)=a\lambda u=\lambda(au).
\]

Vậy \(au\in E_\lambda\).

Do đó \(E_\lambda\) là không gian con. Trên không gian riêng, phép biến đổi \(T\) hoạt động đơn giản như phép nhân mọi vectơ với cùng một vô hướng \(\lambda\).

## 4. Bội đại số

**Bội đại số** của trị riêng \(\lambda\), ký hiệu \(m_a(\lambda)\), là số mũ của nhân tử \((t-\lambda)\) trong phân tích đa thức đặc trưng:

\[
p_A(t)=(t-\lambda)^{m_a(\lambda)}q(t),
\]

trong đó \(q(\lambda)\ne0\).

Ví dụ, nếu:

\[
p_A(t)=(t-2)^3(t+1)^2,
\]

thì trị riêng \(2\) có bội đại số 3, còn trị riêng \(-1\) có bội đại số 2.

Bội đại số cho biết trị riêng xuất hiện lặp bao nhiêu lần trong đa thức đặc trưng. Nó được xác định từ đa thức, không phải bằng cách đếm số vectơ riêng.

Với ma trận \(n\times n\) trên \(\mathbb C\), đa thức đặc trưng có bậc \(n\) và phân tích thành các nhân tử tuyến tính. Tổng bội đại số của tất cả trị riêng, tính cả số lần lặp, bằng \(n\).

## 5. Bội hình học

**Bội hình học** (geometric multiplicity) của trị riêng \(\lambda\), ký hiệu \(m_g(\lambda)\), là số chiều của không gian riêng:

\[
\boxed{
m_g(\lambda)=\dim E_\lambda
=\dim\ker(A-\lambda I)
}.
\]

Ta có thể tìm bội hình học bằng cách giải hệ:

\[
(A-\lambda I)v=0
\]

rồi đếm số biến tự do, hoặc dùng hạng ma trận:

\[
\boxed{
m_g(\lambda)=n-\operatorname{rank}(A-\lambda I)
}
\]

với \(A\) là ma trận \(n\times n\).

Bội hình học đo số hướng độc lập của các vectơ riêng ứng với trị riêng đó. Số lượng vectơ khác không trong một không gian riêng phụ thuộc vào trường vô hướng (chẳng hạn trường hữu hạn chỉ có hữu hạn phần tử); bội hình học luôn được xác định bằng số chiều của không gian riêng.

## 6. Quan hệ giữa bội đại số và bội hình học

Với mỗi trị riêng \(\lambda\) của ma trận vuông hữu hạn chiều:

\[
\boxed{
1\leq m_g(\lambda)\leq m_a(\lambda)
}.
\]

Bất đẳng thức thứ nhất đúng vì trị riêng có ít nhất một vectơ riêng khác không, nên không gian riêng có số chiều ít nhất là 1.

Bất đẳng thức thứ hai nói rằng số hướng riêng độc lập không thể vượt quá số lần trị riêng xuất hiện trong đa thức đặc trưng.

### Ý tưởng chứng minh \(m_g(\lambda)\leq m_a(\lambda)\)

Đặt \(g=m_g(\lambda)\). Chọn một cơ sở của không gian riêng:

\[
v_1,\ldots,v_g.
\]

Ta có:

\[
T(v_i)=\lambda v_i
\quad\text{với }i=1,\ldots,g.
\]

Mở rộng các vectơ này thành một cơ sở của toàn bộ \(V\):

\[
v_1,\ldots,v_g,w_{g+1},\ldots,w_n.
\]

Trong cơ sở mới, ma trận của \(T\) có dạng khối:

\[
[T]=
\begin{bmatrix}
\lambda I_g & B\\
0 & C
\end{bmatrix}.
\]

Khối dưới bên trái bằng 0 vì ảnh của mỗi \(v_i\) chỉ là \(\lambda v_i\), không có thành phần theo các vectơ \(w_j\).

Do đó đa thức đặc trưng phân tích:

\[
\begin{aligned}
p_T(t)
&=\det(tI-[T])\\
&=\det((t-\lambda)I_g)\det(tI-C)\\
&=(t-\lambda)^g\det(tI-C).
\end{aligned}
\]

Vậy \((t-\lambda)^g\) là nhân tử của đa thức đặc trưng, suy ra:

\[
m_a(\lambda)\geq g=m_g(\lambda).
\]

## 7. Ví dụ 1: Trị riêng lặp nhưng ma trận vẫn chéo hóa được

Xét ma trận đường chéo:

\[
A=
\begin{bmatrix}
2&0&0\\
0&2&0\\
0&0&3
\end{bmatrix}.
\]

Đa thức đặc trưng:

\[
p_A(t)=(t-2)^2(t-3).
\]

Vì vậy:

- Trị riêng \(\lambda=2\) có bội đại số \(m_a(2)=2\).
- Trị riêng \(\lambda=3\) có bội đại số \(m_a(3)=1\).

### Không gian riêng ứng với \(\lambda=2\)

Ta có:

\[
A-2I=
\begin{bmatrix}
0&0&0\\
0&0&0\\
0&0&1
\end{bmatrix}.
\]

Giải \((A-2I)v=0\), với \(v=(x,y,z)^T\):

\[
z=0.
\]

Do đó:

\[
E_2=
\left\{
\begin{bmatrix}x\\y\\0\end{bmatrix}
\mid x,y\in\mathbb R
\right\}
=
\operatorname{span}\{e_1,e_2\}.
\]

Suy ra:

\[
m_g(2)=2=m_a(2).
\]

### Không gian riêng ứng với \(\lambda=3\)

Ta có:

\[
A-3I=
\begin{bmatrix}
-1&0&0\\
0&-1&0\\
0&0&0
\end{bmatrix}.
\]

Nghiệm là \(x=0,y=0\), còn \(z\) tự do. Vì vậy:

\[
E_3=\operatorname{span}\{e_3\},
\]

và:

\[
m_g(3)=1=m_a(3).
\]

Ba vectơ \(e_1,e_2,e_3\) độc lập tuyến tính và tạo thành cơ sở gồm các vectơ riêng. Ma trận đã ở dạng đường chéo nên chắc chắn chéo hóa được.

Ví dụ này cho thấy một trị riêng có bội đại số lớn hơn 1 không đồng nghĩa ma trận không chéo hóa được.

## 8. Ví dụ 2: Bội hình học nhỏ hơn bội đại số

Xét ma trận:

\[
A=
\begin{bmatrix}
2&1\\
0&2
\end{bmatrix}.
\]

Đa thức đặc trưng:

\[
p_A(t)=
\det
\begin{bmatrix}
t-2&-1\\
0&t-2
\end{bmatrix}
=(t-2)^2.
\]

Trị riêng duy nhất là \(\lambda=2\), với:

\[
m_a(2)=2.
\]

Tìm không gian riêng:

\[
A-2I=
\begin{bmatrix}
0&1\\
0&0
\end{bmatrix}.
\]

Với \(v=(x,y)^T\), phương trình \((A-2I)v=0\) cho:

\[
y=0.
\]

Vì vậy:

\[
E_2=
\left\{
\begin{bmatrix}x\\0\end{bmatrix}
\mid x\in\mathbb R
\right\}
=
\operatorname{span}
\left\{
\begin{bmatrix}1\\0\end{bmatrix}
\right\}.
\]

Suy ra:

\[
m_g(2)=1<2=m_a(2).
\]

Ma trận chỉ có một hướng riêng độc lập, trong khi không gian hai chiều cần hai vectơ riêng độc lập để tạo thành cơ sở. Do đó ma trận này không chéo hóa được.

## 9. So sánh hai ví dụ

| Thuộc tính | Ma trận ví dụ 1 | Ma trận ví dụ 2 |
|---|---|---|
| Ma trận | \(\operatorname{diag}(2,2,3)\) | \(\begin{bmatrix}2&1\\0&2\end{bmatrix}\) |
| Trị riêng lặp | Có, \(\lambda=2\) | Có, \(\lambda=2\) |
| Bội đại số của 2 | 2 | 2 |
| Bội hình học của 2 | 2 | 1 |
| Số chiều không gian riêng | 2 | 1 |
| Chéo hóa được | Có | Không |

Sự khác biệt nằm ở kích thước không gian riêng. Ma trận thứ nhất có đủ hai hướng riêng độc lập cho trị riêng lặp; ma trận thứ hai chỉ có một hướng.

## 10. Không gian riêng của các trị riêng phân biệt

Một định lý cơ bản cho biết: các vectơ riêng ứng với các trị riêng đôi một khác nhau luôn độc lập tuyến tính.

Nếu \(\lambda_1,\ldots,\lambda_k\) là các trị riêng phân biệt, thì các không gian riêng tương ứng tạo thành tổng trực tiếp:

\[
\boxed{
E_{\lambda_1}\oplus\cdots\oplus E_{\lambda_k}
}.
\]

Điều này có nghĩa nếu:

\[
v_1+\cdots+v_k=0,
\qquad v_i\in E_{\lambda_i},
\]

thì mọi \(v_i\) đều phải bằng 0.

Hệ quả về số chiều:

\[
\sum_{i=1}^{k}\dim E_{\lambda_i}\leq n.
\]

Tức là tổng bội hình học của các trị riêng phân biệt không thể vượt quá số chiều của không gian ban đầu.

Định lý này giải thích vì sao có thể ghép các cơ sở không gian riêng của những trị riêng khác nhau để tạo ra một tập vectơ độc lập.

## 11. Điều kiện chéo hóa bằng bội hình học

Ma trận \(A\) kích thước \(n\times n\) được gọi là **chéo hóa được** (diagonalizable) nếu tồn tại ma trận khả nghịch \(P\) và ma trận đường chéo \(D\) sao cho:

\[
A=PDP^{-1}.
\]

Các cột của \(P\) là một cơ sở gồm các vectơ riêng của \(A\). Vì vậy, điều kiện cốt lõi là phải có đủ \(n\) vectơ riêng độc lập tuyến tính.

Giả sử đa thức đặc trưng phân tích hoàn toàn trên trường đang xét và có các trị riêng phân biệt \(\lambda_1,\ldots,\lambda_k\). Khi đó \(A\) chéo hóa được khi và chỉ khi:

\[
\boxed{
\sum_{i=1}^{k}m_g(\lambda_i)=n
}.
\]

Do \(m_g(\lambda_i)\leq m_a(\lambda_i)\) và tổng các bội đại số bằng \(n\), điều kiện tương đương là:

\[
\boxed{
m_g(\lambda_i)=m_a(\lambda_i)
\quad\text{với mọi }i
}.
\]

Nếu một trị riêng có bội hình học nhỏ hơn bội đại số, tổng số chiều của các không gian riêng sẽ nhỏ hơn \(n\), nên không thể có cơ sở gồm toàn vectơ riêng.

### Trường hợp các trị riêng đôi một phân biệt

Nếu ma trận \(n\times n\) có \(n\) trị riêng đôi một phân biệt trong trường đang xét, mỗi trị riêng có bội đại số 1 và bội hình học 1. Các vectơ riêng ứng với các trị riêng khác nhau độc lập tuyến tính, nên ma trận chéo hóa được.

## 12. Trị riêng lặp không đồng nghĩa với không chéo hóa được

Cần phân biệt hai phát biểu:

- **Có trị riêng lặp:** ít nhất một nghiệm của đa thức đặc trưng có bội đại số lớn hơn 1.
- **Không chéo hóa được:** tổng số chiều các không gian riêng nhỏ hơn \(n\).

Ma trận đường chéo \(\operatorname{diag}(2,2,3)\) có trị riêng lặp nhưng chéo hóa được. Ma trận \(\begin{bmatrix}2&1\\0&2\end{bmatrix}\) cũng có trị riêng lặp, nhưng không chéo hóa được.

Vì vậy, không thể kết luận khả năng chéo hóa chỉ bằng cách nhìn xem đa thức đặc trưng có nghiệm lặp hay không. Cần tính cả bội hình học.

## 13. Cách tìm không gian riêng và hai loại bội

Với ma trận vuông \(A\) kích thước \(n\times n\), có thể làm theo quy trình:

1. **Tính đa thức đặc trưng:**
   \[
   p_A(t)=\det(tI-A).
   \]
2. **Tìm các trị riêng:** giải \(p_A(\lambda)=0\).
3. **Tính bội đại số:** phân tích đa thức thành nhân tử và ghi số mũ của từng nhân tử \((t-\lambda)\).
4. **Lập ma trận \(A-\lambda I\):** thực hiện riêng cho từng trị riêng.
5. **Giải hệ thuần nhất:**
   \[
   (A-\lambda I)v=0.
   \]
6. **Viết cơ sở của không gian riêng:** biểu diễn nghiệm tổng quát dưới dạng tổ hợp tuyến tính của các vectơ độc lập.
7. **Tính bội hình học:** đếm số vectơ trong cơ sở hoặc dùng:
   \[
   m_g(\lambda)=n-\operatorname{rank}(A-\lambda I).
   \]
8. **So sánh hai bội:** xác minh:
   \[
   1\leq m_g(\lambda)\leq m_a(\lambda).
   \]
9. **Kiểm tra chéo hóa:** cộng các bội hình học của các trị riêng phân biệt; nếu tổng bằng \(n\), ma trận chéo hóa được khi các trị riêng đã phân tích đầy đủ trên trường đang xét.

## 14. Ví dụ tính nhanh bằng hạng ma trận

Xét:

\[
A=
\begin{bmatrix}
4&0&0\\
0&4&0\\
0&0&1
\end{bmatrix}.
\]

Đa thức đặc trưng:

\[
p_A(t)=(t-4)^2(t-1).
\]

Với \(\lambda=4\):

\[
A-4I=
\begin{bmatrix}
0&0&0\\
0&0&0\\
0&0&-3
\end{bmatrix}.
\]

Ma trận có hạng 1. Vì \(n=3\):

\[
m_g(4)=3-1=2.
\]

Bội đại số của 4 cũng bằng 2, nên hai bội bằng nhau.

Với \(\lambda=1\):

\[
A-I=
\begin{bmatrix}
3&0&0\\
0&3&0\\
0&0&0
\end{bmatrix}
\]

có hạng 2, nên:

\[
m_g(1)=3-2=1.
\]

Bội đại số của 1 bằng 1. Tổng bội hình học là \(2+1=3\), bằng kích thước ma trận, do đó \(A\) chéo hóa được.

## 15. Trường số thực và trị riêng phức

Một ma trận thực có thể có trị riêng phức. Ví dụ:

\[
R=
\begin{bmatrix}
0&-1\\
1&0
\end{bmatrix}
\]

có đa thức đặc trưng:

\[
p_R(t)=t^2+1,
\]

với hai nghiệm \(i\) và \(-i\).

Trên trường \(\mathbb R\), đa thức này không có nghiệm nên ma trận không có trị riêng thực. Nếu mở rộng không gian từ \(\mathbb R^2\) sang \(\mathbb C^2\), hai trị riêng phức xuất hiện.

Với ma trận thực, các trị riêng phức không thực xuất hiện theo cặp liên hợp và có cùng bội đại số. Khi nói ma trận chéo hóa được trên \(\mathbb R\) hay trên \(\mathbb C\), cần nêu rõ trường đang xét; hai kết luận có thể khác nhau.

## 16. Ý nghĩa hình học và ứng dụng

### Hướng bất biến

Nếu \(v\in E_\lambda\), thì:

\[
T(v)=\lambda v.
\]

Do đó không gian một chiều sinh bởi \(v\) được ánh xạ vào chính nó. Với toàn bộ không gian riêng \(E_\lambda\), phép biến đổi chỉ nhân mọi vectơ trong đó với cùng \(\lambda\). Đây là một không gian con bất biến của \(T\).

### Phân rã phép biến đổi

Khi ma trận chéo hóa được, ta có thể biểu diễn phép biến đổi trong cơ sở riêng dưới dạng ma trận đường chéo. Mỗi tọa độ riêng được nhân với một trị riêng tương ứng, giúp việc tính lũy thừa ma trận đơn giản hơn:

\[
A^k=PD^kP^{-1}.
\]

### Phân tích đồ thị và dữ liệu

Trị riêng và không gian riêng xuất hiện trong phân tích ma trận kề, ma trận Laplace của đồ thị, giảm chiều dữ liệu, phân tích thành phần chính và các thuật toán dựa trên phổ.

### Hệ động lực tuyến tính

Với hệ rời rạc \(x_{k+1}=Ax_k\), trị riêng giúp mô tả tốc độ tăng, giảm hoặc dao động theo các hướng riêng. Bội và cấu trúc không gian riêng ảnh hưởng đến dạng nghiệm và khả năng phân rã hệ.

## 17. Những lỗi thường gặp

| Lỗi | Cách hiểu đúng |
|---|---|
| Xem vectơ không là vectơ riêng | Vectơ riêng phải khác không; vectơ không chỉ thuộc không gian riêng. |
| Đồng nhất bội đại số với số vectơ riêng | Bội đại số là số mũ của nhân tử trong đa thức đặc trưng. |
| Đồng nhất bội hình học với số lượng vectơ riêng | Bội hình học là số chiều của không gian riêng. |
| Cho rằng bội hình học có thể lớn hơn bội đại số | Luôn có \(1\leq m_g(\lambda)\leq m_a(\lambda)\). |
| Cho rằng trị riêng lặp làm ma trận không chéo hóa được | Trị riêng lặp vẫn có thể có bội hình học bằng bội đại số. |
| Chỉ giải đa thức đặc trưng rồi kết luận chéo hóa | Cần tìm cơ sở không gian riêng hoặc so sánh hai loại bội. |
| Đếm số biến tự do sai khi giải hệ | Số biến tự do của \((A-\lambda I)v=0\) bằng bội hình học. |
| Không nêu trường số khi xét trị riêng | Một ma trận có thể có trị riêng phức nhưng không có trị riêng thực. |
| Dùng tổng bội hình học mà bỏ sót trị riêng | Phải xét tất cả trị riêng trên trường đã chọn và kiểm tra tổng bằng \(n\). |

## 18. Tự kiểm tra

**Câu 1.** Không gian riêng ứng với trị riêng \(\lambda\) được định nghĩa như thế nào?

**Gợi ý:** \(E_\lambda=\ker(A-\lambda I)\), gồm mọi nghiệm của hệ thuần nhất và vectơ không.

**Câu 2.** Vectơ không có phải vectơ riêng không?

**Gợi ý:** Không. Nó thuộc không gian riêng nhưng định nghĩa vectơ riêng yêu cầu vectơ khác không.

**Câu 3.** Bội đại số được xác định từ đâu?

**Gợi ý:** Số mũ của nhân tử \((t-\lambda)\) trong đa thức đặc trưng.

**Câu 4.** Bội hình học được tính như thế nào?

**Gợi ý:** Bằng số chiều của \(\ker(A-\lambda I)\), hay \(n-\operatorname{rank}(A-\lambda I)\).

**Câu 5.** Quan hệ giữa hai bội là gì?

**Gợi ý:** \(1\leq m_g(\lambda)\leq m_a(\lambda)\).

**Câu 6.** Một trị riêng có bội đại số 3 và bội hình học 1 cho biết điều gì?

**Gợi ý:** Không gian riêng chỉ có một hướng độc lập, ít hơn số lần trị riêng xuất hiện trong đa thức đặc trưng.

**Câu 7.** Trị riêng lặp có nhất thiết làm ma trận không chéo hóa được không?

**Gợi ý:** Không. Ví dụ ma trận đường chéo có thể có trị riêng lặp và vẫn có đủ cơ sở vectơ riêng.

**Câu 8.** Điều kiện theo bội hình học để ma trận \(n\times n\) chéo hóa được là gì?

**Gợi ý:** Tổng bội hình học của tất cả trị riêng phân biệt bằng \(n\), với đa thức đặc trưng phân tích đầy đủ trên trường đang xét.

**Câu 9.** Vì sao phải nêu trường \(\mathbb R\) hay \(\mathbb C\) khi tìm trị riêng?

**Gợi ý:** Nghiệm của đa thức đặc trưng có thể là số phức không thuộc \(\mathbb R\).

## 19. Kết nối với các chủ đề tiếp theo

Không gian riêng mô tả tất cả hướng mà phép biến đổi tuyến tính chỉ co giãn theo một hệ số. Bội đại số mô tả số lần trị riêng xuất hiện trong đa thức đặc trưng; bội hình học đo số hướng riêng độc lập. Bất đẳng thức giữa hai bội và tổng trực tiếp của các không gian riêng cung cấp tiêu chuẩn để quyết định ma trận có đủ vectơ riêng tạo thành cơ sở hay không.

Trong khoa học máy tính, các khái niệm này hỗ trợ phân tích ma trận, hệ động lực, đồ thị, dữ liệu nhiều chiều và các phép phân rã. Khi giải bài, hãy tính đa thức đặc trưng để tìm bội đại số, giải hệ \((A-\lambda I)v=0\) để tìm không gian riêng và bội hình học, rồi mới kết luận về khả năng chéo hóa.