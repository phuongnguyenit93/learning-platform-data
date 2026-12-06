# Hạt nhân, ảnh và định lý liên hệ hạng với số chiều hạt nhân

Một phép biến đổi tuyến tính có thể đưa nhiều vectơ đầu vào về cùng một kết quả. Những vectơ được biến thành vectơ không tạo thành **hạt nhân** (kernel) của phép biến đổi. Tập tất cả kết quả có thể tạo ra tạo thành **ảnh** (image). Hai không gian con này mô tả những gì phép biến đổi làm mất đi và những gì nó có thể biểu diễn.

Định lý hạng–số chiều hạt nhân (rank–nullity theorem) liên hệ kích thước của hạt nhân và ảnh với số chiều của không gian đầu vào. Nếu miền xác định có số chiều hữu hạn, thì:

\[
\boxed{\dim V=\dim\ker T+\dim\operatorname{im}T.}
\]

Số chiều của ảnh được gọi là **hạng** (rank); số chiều của hạt nhân được gọi là **số chiều hạt nhân** (nullity). Định lý này là công cụ cốt lõi để phân tích hệ phương trình tuyến tính, kiểm tra tính đơn ánh/toàn ánh, xác định số bậc tự do và hiểu thông tin bị mất qua một phép biến đổi.

Bài học thuộc chương **Vectơ và không gian** của module **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS**. Ta sẽ định nghĩa kernel và image, chứng minh chúng là không gian con, phát biểu và chứng minh định lý hạng–số chiều hạt nhân, rồi áp dụng vào ma trận và hệ phương trình tuyến tính.

Sau bài học, bạn có thể:

- Xác định hạt nhân và ảnh của một phép biến đổi tuyến tính.
- Chứng minh kernel là không gian con của miền xác định và image là không gian con của đối miền.
- Tính hạng và số chiều hạt nhân từ một ma trận.
- Phát biểu và chứng minh định lý hạng–số chiều hạt nhân trong trường hợp hữu hạn chiều.
- Dùng định lý để kiểm tra tính đơn ánh và toàn ánh.
- Mô tả tập nghiệm của hệ tuyến tính bằng một nghiệm riêng cộng với hạt nhân.
- Nhận biết số bậc tự do và những hướng bị phép biến đổi triệt tiêu.

## 1. Bối cảnh: phép biến đổi tuyến tính

Cho V và W là hai không gian vectơ trên cùng một trường, thường là `ℝ` hoặc `ℂ`. Một ánh xạ:

\[
T:V\to W
\]

là **phép biến đổi tuyến tính** nếu với mọi `u,v∈V` và mọi vô hướng `a,b`:

\[
T(au+bv)=aT(u)+bT(v).
\]

Điều kiện này bảo đảm phép biến đổi giữ phép cộng vectơ và phép nhân vô hướng. Đặc biệt:

\[
T(0_V)=0_W.
\]

Hạt nhân và ảnh được định nghĩa cho phép biến đổi tuyến tính. Tính tuyến tính là điều kiện giúp hai tập này có cấu trúc không gian con và cho phép áp dụng định lý hạng–số chiều hạt nhân.

## 2. Hạt nhân của phép biến đổi

**Hạt nhân** của T là tập tất cả vectơ trong V được ánh xạ về vectơ không của W:

\[
\boxed{\ker T=\{v\in V:T(v)=0_W\}.}
\]

Một vectơ nằm trong kernel là một hướng mà phép biến đổi không thể phân biệt với vectơ không sau khi ánh xạ. Nếu `v∈ker T`, thì:

\[
T(v)=0_W.
\]

### Ví dụ đơn giản

Xét phép chiếu:

\[
T:\mathbb R^3\to\mathbb R^2,
\qquad T(x,y,z)=(x,y).
\]

Ta có `T(x,y,z)=(0,0)` khi và chỉ khi `x=0` và `y=0`; z có thể tùy ý. Do đó:

\[
\ker T=\{(0,0,z):z\in\mathbb R\}
=\operatorname{span}\{(0,0,1)\}.
\]

Hạt nhân là trục z. Phép chiếu loại bỏ thành phần z nên mọi vectơ chỉ khác nhau ở thành phần z đều có cùng ảnh.

### Kernel là một không gian con

Ta chứng minh `ker T` là không gian con của V.

1. **Chứa vectơ không:** vì T tuyến tính nên `T(0_V)=0_W`; do đó `0_V∈ker T`.
2. **Đóng dưới tổ hợp tuyến tính:** nếu `u,v∈ker T` và a,b là vô hướng, thì:

\[
T(au+bv)=aT(u)+bT(v)=a0_W+b0_W=0_W.
\]

Vậy `au+bv∈ker T`.

Suy ra:

\[
\boxed{\ker T\text{ là không gian con của }V.}
\]

Vì là không gian con, kernel có cơ sở và số chiều. Số chiều đó chính là nullity của T.

## 3. Ảnh của phép biến đổi

**Ảnh** của T là tập tất cả các vectơ trong W có thể nhận được từ một đầu vào thuộc V:

\[
\boxed{\operatorname{im}T=\{T(v):v\in V\}.}
\]

Ảnh luôn là tập con của W, nhưng có thể nhỏ hơn W. Nếu mọi vectơ trong W đều là ảnh của ít nhất một vectơ thuộc V, T là toàn ánh và `im T=W`.

### Ví dụ phép chiếu

Với phép chiếu `T(x,y,z)=(x,y)` ở trên, mọi cặp `(a,b)∈ℝ²` đều là ảnh của `(a,b,0)`. Vì vậy:

\[
\operatorname{im}T=\mathbb R^2.
\]

### Ảnh là một không gian con

Ta chứng minh `im T` là không gian con của W.

1. **Chứa vectơ không:** `0_W=T(0_V)`, nên `0_W∈im T`.
2. **Đóng dưới tổ hợp tuyến tính:** nếu `y₁,y₂∈im T`, tồn tại `v₁,v₂∈V` sao cho `y₁=T(v₁)` và `y₂=T(v₂)`. Với mọi vô hướng a,b:

\[
\begin{aligned}
ay_1+by_2
&=aT(v_1)+bT(v_2)\\
&=T(av_1+bv_2).
\end{aligned}
\]

Vì `av₁+bv₂∈V`, nên `ay₁+by₂∈im T`.

Do đó:

\[
\boxed{\operatorname{im}T\text{ là không gian con của }W.}
\]

## 4. Hạng và số chiều hạt nhân

Nếu V hữu hạn chiều, ta định nghĩa:

\[
\boxed{\operatorname{nullity}(T)=\dim(\ker T)}
\]

và:

\[
\boxed{\operatorname{rank}(T)=\dim(\operatorname{im}T).}
\]

- **Nullity** đếm số hướng độc lập trong miền xác định bị ánh xạ về vectơ không.
- **Rank** đếm số hướng độc lập mà phép biến đổi có thể tạo ra trong ảnh.

Nếu `dim V=n` và `dim W=m`, thì:

\[
0\le\operatorname{nullity}(T)\le n,
\]

\[
0\le\operatorname{rank}(T)\le\min(n,m).
\]

Hạng không thể lớn hơn số chiều miền xác định hoặc đối miền, vì ảnh là kết quả của phép biến đổi từ V và đồng thời là không gian con của W.

## 5. Định lý hạng–số chiều hạt nhân

**Định lý rank–nullity:** Cho T là phép biến đổi tuyến tính từ không gian vectơ hữu hạn chiều V sang không gian vectơ W. Khi đó:

\[
\boxed{
\dim V=\operatorname{rank}(T)+\operatorname{nullity}(T).
}
\]

Nếu `dim V=n`, hạng là r và số chiều hạt nhân là k, thì:

\[
n=r+k.
\]

Định lý nói rằng mọi chiều của miền xác định được phân chia thành hai phần: số chiều còn lại trong ảnh và số chiều bị triệt tiêu trong kernel.

### Chứng minh

Giả sử `dim V=n` và chọn một cơ sở của kernel:

\[
\{k_1,k_2,\ldots,k_s\}
\]

với `s=dim(ker T)`. Mở rộng cơ sở này thành một cơ sở của V:

\[
\{k_1,\ldots,k_s,u_1,\ldots,u_r\}.
\]

Vì đây là cơ sở của V nên:

\[
n=s+r.
\]

Ta sẽ chứng minh các vectơ:

\[
\{T(u_1),T(u_2),\ldots,T(u_r)\}
\]

là một cơ sở của `im T`.

**Bước 1 – Chúng sinh ra ảnh.** Với mọi `y∈im T`, tồn tại `v∈V` sao cho `y=T(v)`. Vì tập `k₁,...,kₛ,u₁,...,uᵣ` là cơ sở, ta viết được:

\[
v=\sum_{j=1}^{s}a_jk_j+\sum_{i=1}^{r}b_iu_i.
\]

Áp dụng T:

\[
\begin{aligned}
y=T(v)
&=\sum_{j=1}^{s}a_jT(k_j)
 +\sum_{i=1}^{r}b_iT(u_i)\\
&=\sum_{i=1}^{r}b_iT(u_i),
\end{aligned}
\]

vì mọi `kⱼ` thuộc kernel nên `T(kⱼ)=0_W`. Vậy các `T(uᵢ)` sinh ra toàn bộ ảnh.

**Bước 2 – Chúng độc lập tuyến tính.** Giả sử:

\[
\sum_{i=1}^{r}c_iT(u_i)=0_W.
\]

Do tính tuyến tính:

\[
T\left(\sum_{i=1}^{r}c_iu_i\right)=0_W.
\]

Vì vậy `Σcᵢuᵢ∈ker T`. Mọi vectơ trong kernel là tổ hợp tuyến tính của cơ sở `k₁,...,kₛ`, nên tồn tại các hệ số dⱼ sao cho:

\[
\sum_{i=1}^{r}c_iu_i=\sum_{j=1}^{s}d_jk_j.
\]

Chuyển vế:

\[
\sum_{i=1}^{r}c_iu_i-\sum_{j=1}^{s}d_jk_j=0_V.
\]

Vì `k₁,...,kₛ,u₁,...,uᵣ` độc lập tuyến tính, mọi hệ số đều bằng 0. Đặc biệt `cᵢ=0` với mọi i. Vậy các `T(uᵢ)` độc lập tuyến tính.

Hai bước cho thấy các `T(uᵢ)` là một cơ sở của ảnh. Do đó:

\[
\dim(\operatorname{im}T)=r.
\]

Kết hợp với `dim(ker T)=s` và `n=s+r`, ta được:

\[
\boxed{\dim V=\dim(\ker T)+\dim(\operatorname{im}T).}
\]

Định lý được chứng minh.

## 6. Diễn giải bằng ma trận

Mọi ma trận `A` kích thước `m×n` xác định một phép biến đổi tuyến tính:

\[
T_A:\mathbb R^n\to\mathbb R^m,
\qquad T_A(x)=Ax.
\]

Trong cách biểu diễn này:

- Kernel là không gian nghiệm của hệ thuần nhất `Ax=0`.
- Image là không gian cột của A, tức không gian sinh bởi các cột của A.
- Rank là số chiều không gian cột, bằng số pivot của dạng bậc thang.
- Nullity là số chiều không gian nghiệm của `Ax=0`.

Định lý rank–nullity trở thành:

\[
\boxed{\operatorname{rank}(A)+\operatorname{nullity}(A)=n,}
\]

trong đó n là **số cột** của A, cũng là số biến của hệ `Ax=0`.

Nếu khử Gauss đưa A về dạng bậc thang có r pivot, thì có r biến cơ bản và `n−r` biến tự do. Mỗi biến tự do tương ứng với một tham số độc lập trong nghiệm của hệ thuần nhất, nên:

\[
\operatorname{nullity}(A)=n-r.
\]

### Lưu ý về cơ sở không gian cột

Khử hàng giúp xác định vị trí các cột pivot và tính rank. Khi cần viết cơ sở của không gian cột của **ma trận ban đầu**, ta lấy các cột pivot tương ứng từ A ban đầu, không lấy các cột của ma trận đã khử hàng. Phép biến đổi hàng bảo toàn rank nhưng nói chung làm thay đổi chính các vectơ cột.

## 7. Ví dụ đầy đủ: tính kernel, image, rank và nullity

Xét ma trận:

\[
A=\begin{bmatrix}
1&2&1\\
0&1&1
\end{bmatrix}
\]

và phép biến đổi `T_A:ℝ³→ℝ²`:

\[
T_A(x,y,z)=(x+2y+z,\ y+z).
\]

### Tìm kernel

Giải hệ `Ax=0`:

\[
\begin{cases}
x+2y+z=0,\\
y+z=0.
\end{cases}
\]

Từ phương trình thứ hai, `y=−z`. Thay vào phương trình đầu:

\[
x+2(-z)+z=0\Rightarrow x=z.
\]

Đặt `z=t`, ta được:

\[
(x,y,z)=t(1,-1,1).
\]

Vậy:

\[
\boxed{\ker T_A=\operatorname{span}\{(1,-1,1)\}.}
\]

Một cơ sở của kernel có một vectơ, nên:

\[
\boxed{\operatorname{nullity}(A)=1.}
\]

### Tìm image

Các cột của A là:

\[
c_1=\begin{bmatrix}1\\0\end{bmatrix},\quad
c_2=\begin{bmatrix}2\\1\end{bmatrix},\quad
c_3=\begin{bmatrix}1\\1\end{bmatrix}.
\]

Ta nhận thấy:

\[
c_3=-c_1+c_2.
\]

Hai vectơ `c₁,c₂` độc lập tuyến tính và sinh ra `ℝ²`. Do đó:

\[
\boxed{\operatorname{im}T_A=\mathbb R^2,\qquad
\operatorname{rank}(A)=2.}
\]

### Kiểm tra định lý

Miền xác định có số chiều 3. Ta có:

\[
\operatorname{rank}(A)+\operatorname{nullity}(A)
=2+1=3.
\]

Kết quả đúng với định lý rank–nullity.

| Đại lượng | Kết quả |
|---|---|
| Số chiều miền xác định | 3 |
| Kernel | `span{(1,−1,1)}` |
| Nullity | 1 |
| Image | `ℝ²` |
| Rank | 2 |
| Rank + nullity | 3 |

## 8. Hệ quả về tính đơn ánh

Một ánh xạ T là **đơn ánh** (injective) nếu:

\[
T(u)=T(v)\Rightarrow u=v.
\]

Với phép biến đổi tuyến tính, T đơn ánh khi và chỉ khi kernel chỉ chứa vectơ không:

\[
\boxed{T\text{ đơn ánh}\iff\ker T=\{0_V\}.}
\]

### Chứng minh chiều thuận và chiều ngược

Nếu T đơn ánh và `v∈ker T`, thì:

\[
T(v)=0_W=T(0_V).
\]

Do tính đơn ánh, `v=0_V`. Vì kernel luôn chứa vectơ không, suy ra `ker T={0_V}`.

Ngược lại, giả sử `ker T={0_V}` và `T(u)=T(v)`. Khi đó:

\[
T(u-v)=T(u)-T(v)=0_W.
\]

Suy ra `u−v∈ker T`, nên `u−v=0_V` và `u=v`. Vậy T đơn ánh.

### Dùng rank–nullity

Nếu `dim V=n` hữu hạn, ta có:

\[
\begin{aligned}
T\text{ đơn ánh}
&\iff\operatorname{nullity}(T)=0\\
&\iff\operatorname{rank}(T)=n.
\end{aligned}
\]

Với ma trận A có n cột, T_A đơn ánh khi và chỉ khi A có pivot ở mọi cột.

## 9. Hệ quả về tính toàn ánh

T là **toàn ánh** (surjective) nếu mọi `w∈W` đều có ít nhất một `v∈V` sao cho `T(v)=w`. Theo định nghĩa:

\[
\boxed{T\text{ toàn ánh}\iff\operatorname{im}T=W.}
\]

Nếu `dim W=m`, điều này tương đương:

\[
\boxed{T\text{ toàn ánh}\iff\operatorname{rank}(T)=m.}
\]

Với ma trận `m×n`, T_A toàn ánh lên `ℝᵐ` khi A có pivot ở mọi hàng, hay rank bằng m.

Trong ví dụ ở phần trước, rank bằng 2 và đối miền là `ℝ²`, nên T_A toàn ánh. Nhưng kernel có số chiều 1 nên T_A không đơn ánh.

## 10. Trường hợp miền và đối miền có cùng số chiều

Giả sử V và W hữu hạn chiều và:

\[
\dim V=\dim W=n.
\]

Khi đó, các điều kiện sau tương đương:

- T đơn ánh.
- T toàn ánh.
- T khả nghịch (là một đẳng cấu tuyến tính).
- `ker T={0}`.
- `rank(T)=n`.

Lý do là theo rank–nullity, nếu kernel bằng không thì rank bằng n. Vì đối miền cũng có số chiều n, ảnh có số chiều n nên bằng toàn bộ W. Chiều ngược lại cũng suy ra tương tự.

Đối với ma trận vuông n×n, điều này tương đương ma trận khả nghịch và định thức khác 0.

## 11. Hệ phương trình tuyến tính và cấu trúc tập nghiệm

Xét hệ:

\[
Ax=b.
\]

Hệ có nghiệm khi và chỉ khi:

\[
b\in\operatorname{im}T_A,
\]

tức b nằm trong không gian cột của A.

Nếu `x₀` là một nghiệm riêng, thì mọi nghiệm x thỏa:

\[
A x=b=A x_0.
\]

Suy ra:

\[
A(x-x_0)=0,
\]

nên `x−x₀∈ker A`. Do đó tập nghiệm là:

\[
\boxed{x=x_0+z,\qquad z\in\ker A.}
\]

Nếu hệ có nghiệm, tập nghiệm là một không gian affine có số chiều bằng nullity của A.

- Nullity bằng 0: nghiệm là duy nhất.
- Nullity lớn hơn 0: có vô số nghiệm nếu trường là `ℝ` hoặc `ℂ`.
- Hệ không có nghiệm: b nằm ngoài image của A.

### Ví dụ tiếp nối

Với ma trận A ở phần 7, xét:

\[
b=\begin{bmatrix}3\\1\end{bmatrix}.
\]

Ta thấy `x₀=(1,1,0)` là một nghiệm vì:

\[
A\begin{bmatrix}1\\1\\0\end{bmatrix}
=\begin{bmatrix}3\\1\end{bmatrix}.
\]

Kernel của A là `span{(1,−1,1)}`, nên mọi nghiệm có dạng:

\[
\boxed{
\begin{bmatrix}x\\y\\z\end{bmatrix}
=\begin{bmatrix}1\\1\\0\end{bmatrix}
+t\begin{bmatrix}1\\-1\\1\end{bmatrix},
\quad t\in\mathbb R.
}
\]

Tương đương:

\[
x=1+t,\qquad y=1-t,\qquad z=t.
\]

Một tham số tự do xuất hiện vì nullity bằng 1.

## 12. Ý nghĩa hình học và ứng dụng trong khoa học máy tính

### Hạt nhân là những hướng bị mất

Nếu `v∈ker T`, thì:

\[
T(u+v)=T(u)+T(v)=T(u).
\]

Vì vậy hai đầu vào u và `u+v` không thể phân biệt qua đầu ra của T. Kernel mô tả các khác biệt đầu vào mà phép biến đổi xóa đi.

### Ảnh là những đầu ra có thể biểu diễn

Image cho biết các vectơ đầu ra nào có thể tạo ra. Nếu image nhỏ hơn W, có những yêu cầu đầu ra trong W không thể đạt được bằng bất kỳ đầu vào nào.

### Nén và giảm chiều dữ liệu

Một phép biến đổi tuyến tính từ `ℝⁿ` sang `ℝᵐ` với rank r chỉ tạo ra r hướng đầu ra độc lập. Nếu nullity dương, có những hướng của dữ liệu đầu vào bị triệt tiêu. Điều này có thể là chủ ý trong phép chiếu hoặc giảm chiều, nhưng cũng có thể làm mất thông tin cần thiết.

### Hệ ràng buộc và tối ưu hóa

Trong bài toán tìm nghiệm `Ax=b`, rank cho biết số ràng buộc tuyến tính độc lập; nullity cho biết số bậc tự do còn lại khi hệ nhất quán. Đây là thông tin quan trọng trong giải hệ, tối ưu tuyến tính và phân tích các ràng buộc phụ thuộc.

### Kiểm tra tính nhận dạng

Nếu hai cấu hình đầu vào khác nhau nhưng có cùng đầu ra, hiệu của chúng nằm trong kernel. Một mô hình chỉ có thể nhận dạng duy nhất đầu vào từ đầu ra khi kernel bằng không trên miền đang xét.

## 13. Những lỗi thường gặp

- **Nhầm kernel với image:** kernel nằm trong miền xác định V; image nằm trong đối miền W.
- **Quên điều kiện bằng vectơ không:** kernel là tập các v thỏa `T(v)=0_W`, không phải tập các v có `T(v)=v`.
- **Cho rằng image luôn bằng đối miền:** image chỉ bằng W khi T toàn ánh.
- **Cho rằng mọi ánh xạ đều có kernel là không gian con:** kết luận này dựa trên tính tuyến tính.
- **Dùng số chiều đối miền trong công thức rank–nullity:** công thức dùng `dim V`, số chiều miền xác định.
- **Nhầm rank với số hàng hoặc số cột:** rank là số chiều ảnh, bằng số pivot; nó không nhất thiết bằng m hoặc n.
- **Nhầm nullity với số biến:** nullity là số chiều không gian nghiệm của `Ax=0`, bằng số biến tự do sau khử Gauss.
- **Lấy cột pivot từ ma trận đã khử hàng để làm cơ sở không gian cột ban đầu:** cần lấy các cột tương ứng trong ma trận A ban đầu.
- **Kết luận đơn ánh chỉ từ việc các cột khác không:** các cột phải độc lập tuyến tính; từng cột khác không chưa đủ.
- **Kết luận toàn ánh chỉ từ việc có nhiều cột hơn hàng:** cần rank bằng số chiều đối miền.
- **Chỉ dựa vào số hàng và số cột để kết luận khi chưa xét hạng:** nếu `n>m` thì ánh xạ `ℝⁿ→ℝᵐ` không thể đơn ánh; nếu `m>n` thì không thể toàn ánh. Trong các trường hợp kích thước không loại trừ tính chất đó, cần xét rank thực tế.
- **Áp dụng rank–nullity cho ánh xạ phi tuyến:** định lý yêu cầu phép biến đổi tuyến tính và miền xác định hữu hạn chiều trong phát biểu ở đây.
- **Nhầm một hệ không có nghiệm với kernel khác không:** kernel xét hệ thuần nhất `Ax=0`; hệ `Ax=b` có thể vô nghiệm dù kernel không tầm thường.

## 14. Quy trình giải bài toán kernel, image và rank–nullity

Với một phép biến đổi tuyến tính hoặc ma trận, hãy làm theo các bước:

1. **Xác định miền và đối miền:** ghi rõ `T:V→W`, hoặc với ma trận A kích thước `m×n`, xác định `V=ℝⁿ`, `W=ℝᵐ`.
2. **Tìm kernel:** giải `T(v)=0` hoặc `Ax=0`; tham số hóa nghiệm và tìm một cơ sở.
3. **Tính nullity:** đếm số vectơ trong cơ sở kernel.
4. **Tìm image:** xác định không gian sinh bởi các ảnh của cơ sở V; với ma trận, xét không gian cột.
5. **Tính rank:** tìm số cột độc lập hoặc số pivot.
6. **Kiểm tra định lý:** xác nhận `rank+nullity=dim V`.
7. **Xét đơn ánh:** kernel chỉ chứa vectơ không, tương đương rank bằng `dim V`.
8. **Xét toàn ánh:** image bằng W, tương đương rank bằng `dim W`.
9. **Giải hệ không thuần nhất nếu có:** kiểm tra `b∈im A`; nếu có một nghiệm x₀, viết mọi nghiệm là `x₀+ker A`.
10. **Diễn giải:** nêu số bậc tự do, các hướng bị triệt tiêu và các đầu ra có thể đạt được.

| Câu hỏi | Công cụ |
|---|---|
| Đầu vào nào được ánh xạ về 0? | Giải `T(v)=0`; tìm kernel |
| Đầu ra nào có thể tạo ra? | Tìm image hoặc không gian cột |
| Có bao nhiêu hướng đầu ra độc lập? | `rank(T)=dim(im T)` |
| Có bao nhiêu bậc tự do trong kernel? | `nullity(T)=dim(ker T)` |
| Có kiểm tra được rank và nullity không? | `rank+nullity=dim V` |
| T có đơn ánh không? | `ker T={0}` hoặc rank bằng `dim V` |
| T có toàn ánh không? | `im T=W` hoặc rank bằng `dim W` |
| Hệ `Ax=b` có nghiệm không? | `b∈im A` |
| Nếu có nghiệm, mọi nghiệm là gì? | `x=x₀+z`, `z∈ker A` |

## 15. Bài tập tự kiểm tra

**Bài 1 – Phép chiếu.** Cho `T:ℝ³→ℝ²`, `T(x,y,z)=(x,y)`. Tìm kernel, image, rank và nullity. T có đơn ánh và toàn ánh không?

**Bài 2 – Ánh xạ tổng.** Cho `T:ℝ²→ℝ`, `T(x,y)=x+y`. Tìm một cơ sở của kernel và image; tính rank và nullity; kiểm tra định lý.

**Bài 3 – Ma trận.** Cho:

\[
A=\begin{bmatrix}1&2&1\\0&1&1\end{bmatrix}.
\]

Giải `Ax=0`, tìm cơ sở kernel, xác định cơ sở image và tính rank/nullity.

**Bài 4 – Đơn ánh và toàn ánh.** Một ánh xạ tuyến tính `T:ℝ⁴→ℝ³` có rank bằng 3. Tính nullity và xác định T có đơn ánh, toàn ánh không.

**Bài 5 – Kích thước.** Có thể có phép biến đổi tuyến tính đơn ánh `ℝ³→ℝ²` không? Có thể có phép biến đổi tuyến tính toàn ánh `ℝ²→ℝ³` không? Giải thích bằng rank–nullity và giới hạn rank.

**Bài 6 – Hệ phương trình.** Với ma trận ở Bài 3, giải `Ax=(3,1)ᵀ` và biểu diễn toàn bộ nghiệm bằng một nghiệm riêng cộng kernel.

**Bài 7 – Ma trận vuông.** Cho A là ma trận 4×4 có rank 4. Nêu các kết luận về kernel, nullity, đơn ánh, toàn ánh và khả nghịch.

**Bài 8 – Kiểm tra phát biểu.** Đúng hay sai: “Nếu image của T bằng W thì kernel của T chỉ chứa vectơ không.” Hãy nêu một phản ví dụ hoặc điều kiện bổ sung để phát biểu đúng.

**Bài 9 – Ý nghĩa thông tin.** Một phép biến đổi tuyến tính từ `ℝ⁵` sang `ℝ³` có rank 2. Tính nullity và giải thích có bao nhiêu hướng độc lập của đầu vào bị triệt tiêu, bao nhiêu hướng độc lập có thể xuất hiện trong đầu ra.

**Bài tập tổng hợp:** Một hệ thống biến đổi vectơ đặc trưng `x∈ℝ⁶` thành đầu ra `y=Ax∈ℝ⁴`. Ma trận A có rank 3. Hãy (a) tính nullity; (b) giải thích số chiều của kernel và image; (c) kết luận T có đơn ánh hoặc toàn ánh hay không; (d) mô tả tập mọi đầu vào tạo ra một đầu ra y đã biết nếu hệ có nghiệm; (e) giải thích ý nghĩa của kernel đối với khả năng khôi phục duy nhất dữ liệu đầu vào.

Hạt nhân mô tả những đầu vào bị phép biến đổi tuyến tính triệt tiêu; ảnh mô tả toàn bộ đầu ra có thể đạt được. Hạng là số chiều ảnh, còn nullity là số chiều kernel. Định lý rank–nullity bảo đảm tổng hai đại lượng bằng số chiều miền xác định. Từ đó, ta có thể phân tích tính đơn ánh, toàn ánh, số bậc tự do của hệ tuyến tính và mức thông tin bị mất trong một phép biến đổi.
