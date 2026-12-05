# Ánh xạ tuyến tính và các tính chất bảo toàn

Một phép biến đổi vectơ có thể quay, co giãn, chiếu hoặc đổi hệ tọa độ. Để mô tả những phép biến đổi này bằng đại số, ta dùng **ánh xạ tuyến tính**: một hàm giữa hai không gian vectơ bảo toàn phép cộng vectơ và phép nhân vectơ với vô hướng. Nhờ hai quy tắc đó, ánh xạ tuyến tính tự động bảo toàn mọi tổ hợp tuyến tính, biến vectơ không thành vectơ không và đưa không gian con thành không gian con.

Ánh xạ tuyến tính là nền tảng của ma trận, hệ phương trình tuyến tính, phép đổi tọa độ, đồ họa máy tính, xử lý tín hiệu và học máy. Bài học thuộc chương **Vectơ và không gian** của module `COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS`, nơi các cấu trúc đại số giúp mô hình hóa và lập luận về các phép biến đổi. Ta sẽ định nghĩa ánh xạ tuyến tính, tìm hiểu kernel và image, biểu diễn bằng ma trận, rồi phân biệt những tính chất luôn được bảo toàn với những tính chất chỉ được bảo toàn dưới điều kiện bổ sung.

## 1. Định nghĩa ánh xạ tuyến tính

Cho hai không gian vectơ `V` và `W` trên cùng một trường vô hướng `F` (thường là `R` hoặc `C`). Một hàm:

\[
T:V\to W
\]

được gọi là **ánh xạ tuyến tính** (*linear map* hoặc *linear transformation*) nếu với mọi `u,v∈V` và mọi vô hướng `a,b∈F`:

\[
\boxed{T(u+v)=T(u)+T(v)}
\]

và:

\[
\boxed{T(av)=aT(v).}
\]

Điều kiện thứ nhất nói rằng ánh xạ bảo toàn phép cộng; điều kiện thứ hai nói rằng ánh xạ bảo toàn phép nhân với vô hướng.

Hai điều kiện có thể gộp thành một công thức:

\[
\boxed{T(au+bv)=aT(u)+bT(v).}
\]

Đây là phép kiểm tra thường dùng nhất: lấy một tổ hợp tuyến tính bất kỳ ở đầu vào, ánh xạ của nó phải bằng tổ hợp tuyến tính tương ứng của các ảnh.

### Ví dụ cơ bản

Hàm `T:R²→R²` được định nghĩa bởi:

\[
T(x,y)=(2x,2y)
\]

là tuyến tính. Nó nhân mọi vectơ với 2:

\[
T(u+v)=2(u+v)=2u+2v=T(u)+T(v),
\]

và:

\[
T(au)=2(au)=a(2u)=aT(u).
\]

### Ví dụ không tuyến tính: phép tịnh tiến

Xét:

\[
S(x,y)=(x+1,y).
\]

Ta có `S(0,0)=(1,0)≠(0,0)`, nên `S` không tuyến tính. Đây là phép biến đổi affine: nó tịnh tiến mọi điểm cùng một vectơ.

## 2. Những tính chất được bảo toàn trực tiếp

Từ hai tiên đề tuyến tính, ta suy ra nhiều tính chất mà không cần giả thiết bổ sung.

### Bảo toàn vectơ không

\[
T(0_V)=T(0_V+0_V)=T(0_V)+T(0_V).
\]

Trừ `T(0_V)` ở hai vế:

\[
\boxed{T(0_V)=0_W.}
\]

Mọi ánh xạ tuyến tính đều đưa gốc tọa độ của miền xác định tới gốc tọa độ của miền giá trị.

### Bảo toàn vectơ đối

Vì `v+(-v)=0`, ta có:

\[
T(v)+T(-v)=T(0)=0.
\]

Do đó:

\[
\boxed{T(-v)=-T(v).}
\]

### Bảo toàn hiệu

\[
\boxed{T(u-v)=T(u)-T(v).}
\]

Kết quả này theo ngay từ tính cộng và tính bảo toàn vectơ đối.

### Bảo toàn mọi tổ hợp tuyến tính hữu hạn

Với các vectơ `v₁,...,vₙ` và các hệ số `a₁,...,aₙ`:

\[
\boxed{
T\left(\sum_{i=1}^{n}a_iv_i\right)
=\sum_{i=1}^{n}a_iT(v_i).
}
\]

Ta chứng minh bằng cách áp dụng tính bảo toàn nhân vô hướng cho từng số hạng và tính bảo toàn phép cộng nhiều lần.

Đây là tính chất cốt lõi: muốn biết ảnh của một tổ hợp tuyến tính, chỉ cần biết ảnh của các vectơ thành phần.

## 3. Bảo toàn tổ hợp tuyến tính và không gian sinh

Với tập vectơ `A⊆V`, không gian sinh của `A` là tập tất cả tổ hợp tuyến tính hữu hạn của các vectơ trong `A`, ký hiệu `span(A)`.

Ánh xạ tuyến tính thỏa:

\[
\boxed{T(\operatorname{span}(A))
=\operatorname{span}(T(A)).}
\]

Trong đó `T(A)={T(a):a∈A}`.

**Chứng minh:** Một phần tử của `span(A)` có dạng `v=Σᵢcᵢaᵢ`. Theo tính bảo toàn tổ hợp tuyến tính:

\[
T(v)=T\left(\sum_i c_ia_i\right)
=\sum_i c_iT(a_i),
\]

nên `T(v)∈span(T(A))`. Chiều ngược lại, mọi tổ hợp tuyến tính `ΣᵢcᵢT(aᵢ)` đều bằng `T(Σᵢcᵢaᵢ)`, nên thuộc `T(span(A))`. Hai tập bằng nhau.

Hệ quả: ảnh của một không gian con qua ánh xạ tuyến tính luôn là một không gian con của `W`.

## 4. Ảnh và nghịch ảnh của không gian con

Cho `U` là không gian con của `V` và `T:V→W` tuyến tính.

**Ảnh của U** là:

\[
T(U)=\{T(u):u\in U\}.
\]

Tập `T(U)` là không gian con của `W` vì:

1. `0_W=T(0_V)` thuộc `T(U)`.
2. Nếu `T(u₁),T(u₂)∈T(U)` và `a,b∈F`, thì:

\[
aT(u_1)+bT(u_2)=T(au_1+bu_2)\in T(U),
\]

vì `U` đóng với tổ hợp tuyến tính.

**Nghịch ảnh của U** (khi `U` là không gian con của `W`) là:

\[
T^{-1}(U)=\{v\in V:T(v)\in U\}.
\]

Nghịch ảnh này cũng là không gian con của `V`. Nếu `v₁,v₂` thuộc nghịch ảnh thì `T(v₁),T(v₂)∈U`; do `U` là không gian con:

\[
T(av_1+bv_2)=aT(v_1)+bT(v_2)\in U.
\]

Vì vậy `av₁+bv₂` cũng thuộc nghịch ảnh.

Lưu ý: ảnh `T(U)` và nghịch ảnh `T⁻¹(U)` là hai phép tạo tập khác nhau. Ký hiệu nghịch ảnh có thể dùng ngay cả khi `T` không có hàm ngược.

## 5. Kernel: những vectơ bị đưa về không

**Kernel** (hạt nhân) của ánh xạ tuyến tính `T:V→W` là:

\[
\boxed{\ker(T)=\{v\in V:T(v)=0_W\}.}
\]

Kernel gồm tất cả các vectơ đầu vào bị ánh xạ về vectơ không. Nó đo những hướng hoặc thành phần thông tin bị phép biến đổi làm mất.

Kernel luôn là không gian con của `V`:

- `T(0)=0`, nên `0∈ker(T)`.
- Nếu `u,v∈ker(T)`, thì `T(u)=T(v)=0`.
- Với mọi `a,b∈F`:

\[
T(au+bv)=aT(u)+bT(v)=0,
\]

nên `au+bv∈ker(T)`.

### Ví dụ: phép chiếu lên trục hoành

Cho:

\[
T:R^2\to R^2,\qquad T(x,y)=(x,0).
\]

Ta có `T(x,y)=(0,0)` khi và chỉ khi `x=0`. Do đó:

\[
\ker(T)=\{(0,y):y\in R\}
=\operatorname{span}\{(0,1)\}.
\]

Toàn bộ thành phần theo trục tung bị loại bỏ.

## 6. Image: những vectơ có thể đạt được

**Image** (ảnh, miền giá trị thực sự) của `T` là:

\[
\boxed{\operatorname{im}(T)=T(V)
=\{T(v):v\in V\}.}
\]

Image gồm mọi vectơ trong `W` có thể nhận được từ một đầu vào. Đây luôn là không gian con của `W`.

Ví dụ với phép chiếu:

\[
T(x,y)=(x,0),
\]

ta có:

\[
\operatorname{im}(T)=\{(x,0):x\in R\}
=\operatorname{span}\{(1,0)\}.
\]

Không thể tạo ra một vectơ có thành phần tung khác 0 từ phép chiếu này.

## 7. Đơn ánh và kernel

Ánh xạ `T:V→W` là **đơn ánh** (*injective*) nếu:

\[
T(u)=T(v)\Rightarrow u=v.
\]

Đối với ánh xạ tuyến tính, đơn ánh có một tiêu chuẩn rất thuận tiện:

\[
\boxed{T\text{ đơn ánh}\iff\ker(T)=\{0_V\}.}
\]

**Chứng minh chiều thuận:** Giả sử `T` đơn ánh. Vì `T(0)=0`, nếu `v∈ker(T)` thì `T(v)=0=T(0)`. Tính đơn ánh cho `v=0`. Vậy kernel chỉ có vectơ không.

**Chứng minh chiều ngược:** Giả sử `ker(T)={0}` và `T(u)=T(v)`. Khi đó:

\[
T(u-v)=T(u)-T(v)=0.
\]

Suy ra `u-v∈ker(T)`, nên `u-v=0`, tức `u=v`. Vậy `T` đơn ánh.

Điều kiện này cho thấy ánh xạ tuyến tính đơn ánh khi không có vectơ khác 0 nào bị làm mất.

## 8. Toàn ánh và đẳng cấu

Ánh xạ `T:V→W` là **toàn ánh** (*surjective*) nếu:

\[
\operatorname{im}(T)=W.
\]

Nói cách khác, mọi vectơ của `W` đều có ít nhất một tiền ảnh trong `V`.

Ánh xạ vừa đơn ánh vừa toàn ánh được gọi là **song ánh** (*bijective*). Một ánh xạ tuyến tính song ánh có hàm ngược và hàm ngược đó cũng tuyến tính.

Nếu tồn tại ánh xạ tuyến tính song ánh `T:V→W`, hai không gian vectơ được gọi là **đẳng cấu** (*isomorphic*). Chúng có cùng cấu trúc tuyến tính, dù các vectơ có thể được biểu diễn bằng tọa độ khác nhau.

Trong không gian hữu hạn chiều, hai không gian trên cùng trường đẳng cấu khi và chỉ khi chúng có cùng số chiều.

## 9. Ví dụ tổng hợp về kernel và image

Xét ánh xạ:

\[
T:R^2\to R^2,\qquad T(x,y)=(x+y,2x+2y).
\]

Ta có:

\[
T(x,y)=(x+y)(1,2).
\]

### Tìm kernel

Giải `T(x,y)=(0,0)`:

\[
\begin{cases}
x+y=0,\\
2x+2y=0.
\end{cases}
\]

Hai phương trình tương đương, nên `y=-x`. Do đó:

\[
\boxed{\ker(T)=\operatorname{span}\{(1,-1)\}.}
\]

Kernel có số chiều 1, nên `T` không đơn ánh.

### Tìm image

Mọi đầu ra đều là bội của `(1,2)`, và mọi bội `c(1,2)` đều đạt được bằng cách chọn `(x,y)=(c,0)`. Vì vậy:

\[
\boxed{\operatorname{im}(T)=\operatorname{span}\{(1,2)\}.}
\]

Image có số chiều 1, nên `T` không toàn ánh lên `R²`.

Ví dụ cho thấy một ánh xạ tuyến tính có thể vừa không đơn ánh vừa không toàn ánh.

## 10. Biểu diễn ánh xạ tuyến tính bằng ma trận

Trong không gian tọa độ chuẩn, mọi ánh xạ tuyến tính `T:Rⁿ→Rᵐ` đều có thể biểu diễn bằng một ma trận `A` kích thước `m×n`:

\[
\boxed{T(x)=Ax.}
\]

Các cột của `A` là ảnh của các vectơ cơ sở chuẩn:

\[
e_1=(1,0,\ldots,0),\quad\ldots,\quad
e_n=(0,\ldots,0,1).
\]

Cụ thể:

\[
A=\begin{bmatrix}T(e_1)&T(e_2)&\cdots&T(e_n)\end{bmatrix}.
\]

Vì mọi vectơ `x=(x₁,...,xₙ)` có biểu diễn `x=Σᵢxᵢeᵢ`, tính bảo toàn tổ hợp tuyến tính cho:

\[
T(x)=\sum_i x_iT(e_i)=Ax.
\]

### Ví dụ

Với:

\[
T(x,y)=(2x+y,x-3y),
\]

ma trận biểu diễn là:

\[
A=\begin{bmatrix}2&1\\1&-3\end{bmatrix},
\qquad
T\begin{pmatrix}x\\y\end{pmatrix}
=A\begin{pmatrix}x\\y\end{pmatrix}.
\]

Chỉ cần biết hai cột `T(e₁)` và `T(e₂)`, ta xác định được toàn bộ ánh xạ.

## 11. Kernel và image qua ma trận

Với `T(x)=Ax`:

- Kernel là không gian nghiệm của hệ thuần nhất `Ax=0`.
- Image là không gian sinh bởi các cột của `A`, còn gọi là không gian cột (*column space*).

\[
\ker(T)=\{x:Ax=0\},
\qquad
\operatorname{im}(T)=\operatorname{Col}(A).
\]

Do đó, các kỹ thuật khử Gauss giúp tìm kernel, hạng ma trận và kiểm tra một vectơ có thuộc image hay không.

Với ví dụ `A=[[1,1],[2,2]]`, hệ `Ax=0` cho `x+y=0`, nên kernel là `span{(1,-1)}`. Không gian cột là `span{(1,2)}`.

## 12. Định lý hạng–không gian kernel

Nếu `V` hữu hạn chiều và `T:V→W` tuyến tính, thì:

\[
\boxed{\dim(V)=\dim(\ker T)+\dim(\operatorname{im}T).}
\]

Đây là **định lý hạng–không gian kernel** (*rank–nullity theorem*). Trong biểu diễn ma trận `A` có `n` cột:

\[
\boxed{n=\operatorname{rank}(A)+\operatorname{nullity}(A).}
\]

Trong đó:

- `rank(A)=dim(im(T))` là hạng, số chiều không gian cột.
- `nullity(A)=dim(ker(T))` là số chiều kernel.

Định lý cho biết số chiều đầu vào được chia thành hai phần: số chiều còn lại trong đầu ra và số chiều bị ánh xạ triệt tiêu.

### Hệ quả trong không gian hữu hạn chiều

Nếu `dim(V)=dim(W)<∞`, thì các mệnh đề sau tương đương:

- `T` đơn ánh.
- `T` toàn ánh.
- `T` song ánh.
- `ker(T)={0}`.
- `rank(T)=dim(V)`.

Sự tương đương này phụ thuộc vào điều kiện hai không gian có cùng số chiều hữu hạn. Trong không gian vô hạn chiều, không thể áp dụng kết luận này một cách máy móc.

## 13. Bảo toàn độc lập tuyến tính

Một ánh xạ tuyến tính **không nhất thiết bảo toàn tính độc lập tuyến tính** của mọi tập vectơ.

Nếu `v₁,...,vₖ` độc lập tuyến tính, các ảnh `T(v₁),...,T(vₖ)` có thể trở nên phụ thuộc vì một số hướng bị đưa vào kernel.

Ví dụ phép chiếu:

\[
T(x,y)=(x,0)
\]

đưa hai vectơ độc lập `(1,0)` và `(0,1)` thành `(1,0)` và `(0,0)`, là một tập phụ thuộc.

Tuy nhiên, nếu `T` đơn ánh, ảnh của mọi tập độc lập tuyến tính vẫn độc lập tuyến tính.

**Chứng minh:** Giả sử:

\[
\sum_{i=1}^{k}a_iT(v_i)=0.
\]

Do tính tuyến tính:

\[
T\left(\sum_{i=1}^{k}a_iv_i\right)=0.
\]

Đơn ánh tương đương kernel chỉ có vectơ không, nên:

\[
\sum_{i=1}^{k}a_iv_i=0.
\]

Vì các `vᵢ` độc lập, mọi `aᵢ=0`. Vậy các ảnh độc lập.

## 14. Ảnh của cơ sở và số chiều

Nếu `B={v₁,...,vₙ}` là cơ sở của `V`, thì:

\[
\operatorname{im}(T)
=\operatorname{span}\{T(v_1),\ldots,T(v_n)\}.
\]

Các ảnh của vectơ cơ sở sinh ra image, nhưng không nhất thiết độc lập. Chỉ khi `T` đơn ánh, tập ảnh của cơ sở mới độc lập.

Nếu `T` là đẳng cấu, ảnh của một cơ sở của `V` là một cơ sở của `W`. Khi đó:

\[
\dim(V)=\dim(W).
\]

Vì vậy, ánh xạ tuyến tính có thể giảm số chiều khi không đơn ánh, nhưng một đẳng cấu giữ nguyên số chiều và toàn bộ cấu trúc tuyến tính.

## 15. Hợp thành các ánh xạ tuyến tính

Cho hai ánh xạ tuyến tính:

\[
T:U\to V,\qquad S:V\to W.
\]

Hợp thành:

\[
S\circ T:U\to W
\]

cũng tuyến tính. Thật vậy:

\[
\begin{aligned}
(S\circ T)(au+bv)
&=S(T(au+bv))\\
&=S(aT(u)+bT(v))\\
&=aS(T(u))+bS(T(v)).
\end{aligned}
\]

Nếu `T` có ma trận `A` và `S` có ma trận `B`, thì hợp thành có ma trận:

\[
\boxed{BA.}
\]

Thứ tự quan trọng: thực hiện `A` trước rồi `B`, nên ma trận được nhân từ phải sang trái.

## 16. Ánh xạ ngược và ma trận khả nghịch

Nếu `T:V→W` là song ánh, tồn tại hàm ngược:

\[
T^{-1}:W\to V.
\]

Hàm ngược của một ánh xạ tuyến tính song ánh cũng tuyến tính. Nếu `T(x)=Ax` với `A` là ma trận vuông, các điều kiện sau tương đương:

- `A` khả nghịch.
- `det(A)≠0`.
- `rank(A)=n`.
- `ker(T)={0}`.
- `T` là song ánh.

Khi đó:

\[
T^{-1}(y)=A^{-1}y.
\]

Nếu `A` không vuông, khái niệm định thức và nghịch đảo hai phía không áp dụng trực tiếp; cần xét riêng đơn ánh, toàn ánh hoặc nghịch đảo trái/phải.

## 17. Những gì ánh xạ tuyến tính không tự động bảo toàn

Hai tiên đề tuyến tính bảo toàn tổ hợp tuyến tính, nhưng không yêu cầu bảo toàn độ dài, góc, khoảng cách hoặc tích vô hướng.

### Độ dài không nhất thiết được bảo toàn

Với `T(x)=2x`, mọi độ dài đều nhân 2:

\[
\|T(x)\|=2\|x\|.
\]

Đây là ánh xạ tuyến tính nhưng không phải phép đẳng cự.

### Góc không nhất thiết được bảo toàn

Phép co giãn khác nhau theo các trục, chẳng hạn `T(x,y)=(2x,y)`, có thể làm thay đổi góc giữa hai vectơ.

### Tích vô hướng không nhất thiết được bảo toàn

Nói chung:

\[
\langle T(u),T(v)\rangle
\ne\langle u,v\rangle.
\]

Chỉ những ánh xạ thỏa điều kiện bổ sung mới bảo toàn tích vô hướng.

## 18. Ma trận trực giao và bảo toàn độ dài

Trong `Rⁿ` với tích vô hướng Euclid chuẩn, một ma trận vuông `Q` được gọi là **trực giao** nếu:

\[
\boxed{Q^TQ=I.}
\]

Ánh xạ `T(x)=Qx` bảo toàn tích vô hướng:

\[
\begin{aligned}
\langle Q u,Q v\rangle
&=(Qu)^T(Qv)\\
&=u^TQ^TQv\\
&=u^Tv\\
&=\langle u,v\rangle.
\end{aligned}
\]

Vì vậy nó cũng bảo toàn độ dài:

\[
\boxed{\|Qx\|=\|x\|.}
\]

Và bảo toàn khoảng cách:

\[
\|Qu-Qv\|=\|Q(u-v)\|=\|u-v\|.
\]

Các phép quay và phép phản xạ qua gốc là những ví dụ điển hình của phép biến đổi trực giao. Ma trận trực giao có các cột tạo thành một cơ sở trực chuẩn.

### Ví dụ: phép quay trong mặt phẳng

Ma trận quay góc `θ` là:

\[
Q=\begin{bmatrix}
\cos\theta&-\sin\theta\\
\sin\theta&\cos\theta
\end{bmatrix}.
\]

Ta có `QᵀQ=I`, nên phép quay bảo toàn độ dài, góc, tích vô hướng và khoảng cách. Đồng thời `det(Q)=1`, nên nó giữ hướng.

## 19. Bảo toàn góc và các phép đồng dạng

Nếu `Q` trực giao và `c` là hằng số, ánh xạ:

\[
T(x)=cQx
\]

thỏa:

\[
\|T(x)\|=|c|\|x\|.
\]

Với `c≠0`, mọi độ dài cùng nhân một hệ số và mọi góc được giữ nguyên. Đây là phép đồng dạng tuyến tính: kết hợp quay hoặc phản xạ với co giãn đều.

Tuy nhiên, nếu `|c|≠1`, độ dài và khoảng cách không được bảo toàn tuyệt đối; chúng chỉ được nhân cùng hệ số. Tích vô hướng được nhân với `c²`:

\[
\langle T(u),T(v)\rangle
=c^2\langle u,v\rangle.
\]

## 20. Định thức và thể tích

Với ánh xạ tuyến tính `T:Rⁿ→Rⁿ` có ma trận vuông `A`, trị tuyệt đối định thức cho biết hệ số co giãn thể tích:

\[
\boxed{\operatorname{Vol}(A(S))
=|\det(A)|\operatorname{Vol}(S)}
\]

cho các miền đo được thích hợp `S`.

- `|det(A)|>1`: thể tích được phóng đại.
- `0<|det(A)|<1`: thể tích bị thu nhỏ.
- `det(A)=0`: không gian bị ép xuống số chiều thấp hơn và thể tích `n` chiều của ảnh bằng 0.
- `|det(A)|=1`: thể tích được bảo toàn.

Dấu của định thức cho biết hướng:

- `det(A)>0`: giữ hướng.
- `det(A)<0`: đảo hướng.

Ma trận trực giao luôn có `det(Q)=±1`, nên bảo toàn thể tích. Nhưng bảo toàn thể tích chưa đủ để bảo toàn độ dài hoặc góc: một phép co theo một trục và giãn theo trục khác có thể có định thức bằng 1 mà vẫn làm méo hình.

## 21. Bảo toàn cấu trúc trong các ứng dụng

### Đồ họa máy tính

Vectơ vị trí, hướng và phép biến đổi hình học thường được biểu diễn bằng ma trận. Phép quay và phản xạ trực giao bảo toàn khoảng cách; phép co giãn thay đổi kích thước; phép chiếu có thể làm mất một hoặc nhiều chiều.

### Học máy và giảm chiều

Một phép biến đổi tuyến tính đưa dữ liệu từ không gian đặc trưng này sang không gian khác. Kernel mô tả các hướng bị loại bỏ; image mô tả những đầu ra có thể đạt. Phép chiếu lên một không gian con giữ lại một số thành phần và bỏ phần trực giao còn lại.

### Xử lý tín hiệu

Các bộ lọc tuyến tính bảo toàn tổng và nhân vô hướng của tín hiệu theo mô hình tuyến tính. Những phép biến đổi trực giao như một số dạng biến đổi Fourier rời rạc đã chuẩn hóa bảo toàn năng lượng theo chuẩn Euclid.

### Đổi hệ tọa độ

Một ánh xạ tuyến tính khả nghịch đổi biểu diễn giữa các hệ cơ sở. Vectơ hình học vẫn là cùng một đối tượng; chỉ tọa độ của nó thay đổi. Ma trận đổi cơ sở là khả nghịch vì hai cơ sở biểu diễn cùng một không gian.

## 22. Kiểm tra tính tuyến tính bằng ví dụ và phản ví dụ

Để xác định một hàm có tuyến tính hay không, kiểm tra hai điều kiện trên mọi vectơ và mọi vô hướng. Một phản ví dụ là đủ để chứng minh hàm không tuyến tính.

### Ví dụ tuyến tính

\[
T(x,y,z)=(x+2y,3z).
\]

Mỗi thành phần đầu ra là tổ hợp tuyến tính của các thành phần đầu vào, không có hằng số cộng thêm hoặc tích giữa các biến. Do đó `T` tuyến tính.

### Phép bình phương không tuyến tính

\[
S:R\to R,\qquad S(x)=x^2.
\]

Chọn `u=v=1`:

\[
S(u+v)=S(2)=4,
\]

nhưng:

\[
S(u)+S(v)=1+1=2.
\]

Tính cộng bị vi phạm, nên `S` không tuyến tính.

### Hàm có hằng số cộng không tuyến tính

\[
S(x)=3x+2.
\]

Ta có `S(0)=2≠0`, nên không tuyến tính. Nếu bỏ hằng số, `T(x)=3x` là tuyến tính.

### Tích hai tọa độ không tuyến tính

\[
S(x,y)=xy.
\]

Hàm này không bảo toàn phép cộng nói chung vì `(x₁+x₂)(y₁+y₂)` chứa các số hạng chéo. Vì vậy nó không phải ánh xạ tuyến tính từ `R²` sang `R`.

## 23. Mã Python minh họa phép biến đổi ma trận

Với ma trận `A`, phép nhân `A @ x` luôn định nghĩa một ánh xạ tuyến tính trên các vectơ có số chiều phù hợp.

```python
import numpy as np

A = np.array([
    [2.0, 1.0],
    [1.0, -3.0],
])

def transform(x):
    return A @ x

u = np.array([1.0, 2.0])
v = np.array([-1.0, 3.0])
a, b = 2.5, -0.5

left = transform(a * u + b * v)
right = a * transform(u) + b * transform(v)
assert np.allclose(left, right)

print("rank:", np.linalg.matrix_rank(A))
print("determinant:", np.linalg.det(A))
```

Kiểm tra `allclose` xác nhận tính bảo toàn tổ hợp tuyến tính trong sai số số thực của máy. Với ma trận cụ thể này, định thức khác 0 nên ánh xạ là song ánh trên `R²`.

### Kiểm tra phép quay bảo toàn độ dài

```python
import numpy as np

theta = np.pi / 3
Q = np.array([
    [np.cos(theta), -np.sin(theta)],
    [np.sin(theta),  np.cos(theta)],
])

x = np.array([3.0, 4.0])
assert np.allclose(Q.T @ Q, np.eye(2))
assert np.isclose(np.linalg.norm(Q @ x), np.linalg.norm(x))
```

Phép quay bảo toàn chuẩn Euclid vì `QᵀQ=I`. Các phép kiểm tra số chỉ minh họa; chứng minh đại số mới xác lập tính chất cho mọi vectơ.

## 24. Những lỗi thường gặp

**Chỉ kiểm tra `T(u+v)=T(u)+T(v)` mà quên nhân vô hướng.** Cần kiểm tra cả hai tiên đề hoặc dùng dạng gộp cho mọi `a,b,u,v`.

**Cho rằng mọi phép biến đổi hình học đều tuyến tính.** Phép tịnh tiến có vectơ dịch khác 0 là affine, không tuyến tính vì không giữ gốc.

**Cho rằng tuyến tính đồng nghĩa bảo toàn độ dài.** Phép co giãn `T(x)=2x` tuyến tính nhưng làm độ dài nhân 2.

**Nhầm image với toàn bộ codomain.** Image chỉ là các đầu ra thực sự đạt được; ánh xạ chỉ toàn ánh khi image bằng codomain.

**Nhầm kernel với tập đầu ra.** Kernel nằm trong miền xác định `V`; image nằm trong miền giá trị `W`.

**Cho rằng độc lập tuyến tính luôn được bảo toàn.** Ánh xạ không đơn ánh có thể đưa vectơ khác 0 về 0 và làm tập ảnh phụ thuộc.

**Dùng định lý hạng–không gian kernel mà không kiểm tra số chiều hữu hạn.** Công thức số chiều ở dạng này yêu cầu miền xác định hữu hạn chiều.

**Nhầm bảo toàn thể tích với bảo toàn khoảng cách.** `|det(A)|=1` chỉ bảo toàn thể tích; không đảm bảo `AᵀA=I`.

**Quên trị tuyệt đối trong hệ số thể tích.** Thể tích nhân `|det(A)|`, còn dấu định thức biểu diễn hướng.

**Nhân ma trận hợp thành sai thứ tự.** Nếu `T` có ma trận `A` và sau đó `S` có ma trận `B`, hợp thành `S∘T` có ma trận `BA`.

## 25. Quy trình phân tích một ánh xạ tuyến tính

1. **Xác định miền và codomain:** ghi rõ `T:V→W` và trường vô hướng.
2. **Kiểm tra tuyến tính:** kiểm tra phép cộng và nhân vô hướng hoặc công thức tổ hợp tuyến tính.
3. **Tìm ảnh của cơ sở:** xác định ma trận biểu diễn theo cơ sở đã chọn.
4. **Tìm kernel:** giải `T(v)=0` hoặc `Ax=0`.
5. **Tìm image:** lấy không gian sinh của các ảnh cơ sở hoặc không gian cột của ma trận.
6. **Kiểm tra đơn ánh:** kernel chỉ có vectơ không.
7. **Kiểm tra toàn ánh:** image bằng codomain.
8. **Dùng rank–nullity:** xác minh số chiều kernel cộng số chiều image bằng số chiều miền xác định.
9. **Xét tính chất hình học:** nếu cần bảo toàn độ dài/tích vô hướng, kiểm tra `AᵀA=I`; nếu cần bảo toàn thể tích, kiểm tra `|det(A)|=1` với ma trận vuông.
10. **Diễn giải thông tin bị mất hoặc giữ lại:** kernel cho biết hướng bị triệt tiêu; image cho biết không gian đầu ra có thể đạt.

## 26. Tự kiểm tra

1. Phát biểu hai điều kiện định nghĩa ánh xạ tuyến tính.
2. Vì sao mọi ánh xạ tuyến tính phải gửi vectơ không về vectơ không?
3. Ánh xạ `T(x,y)=(x+y,2x+2y)` có tuyến tính không?
4. Tìm kernel của `T(x,y)=(x,0)`.
5. Tìm image của phép chiếu `T(x,y)=(x,0)` trong `R²`.
6. Phát biểu điều kiện kernel để một ánh xạ tuyến tính đơn ánh.
7. Phân biệt image và codomain.
8. Nếu `dim(V)=7` và `dim(ker T)=2`, tính `dim(im T)`.
9. Một ánh xạ tuyến tính đơn ánh có bảo toàn tính độc lập tuyến tính không?
10. Ma trận nào biểu diễn `T(x,y)=(2x+y,x-3y)`?
11. Điều kiện ma trận vuông `Q` để phép biến đổi bảo toàn tích vô hướng Euclid là gì?
12. `|det(A)|=1` bảo đảm tính chất nào? Nó có bảo đảm bảo toàn khoảng cách không?
13. Nếu `T` có ma trận `A`, `S` có ma trận `B`, ma trận của `S∘T` là gì?
14. Vì sao phép tịnh tiến `S(x)=x+c` với `c≠0` không tuyến tính?

**Gợi ý trả lời:**

1. `T(u+v)=T(u)+T(v)` và `T(av)=aT(v)` với mọi vectơ, vô hướng.
2. Vì `T(0)=T(0+0)=T(0)+T(0)`, suy ra `T(0)=0`.
3. Có. Mỗi thành phần là tổ hợp tuyến tính của `x,y`.
4. `ker(T)={(0,y):y∈R}=span{(0,1)}`.
5. `im(T)={(x,0):x∈R}=span{(1,0)}`.
6. `T` đơn ánh khi và chỉ khi `ker(T)={0}`.
7. Codomain là tập đích được khai báo; image là tập các đầu ra thực sự đạt được và là tập con của codomain.
8. Theo rank–nullity, `dim(im T)=7-2=5`.
9. Có. Nếu tổ hợp tuyến tính các ảnh bằng 0, tính tuyến tính và đơn ánh suy ra tổ hợp đầu vào bằng 0; tính độc lập của đầu vào buộc mọi hệ số bằng 0.
10. `A=[[2,1],[1,-3]]`.
11. `QᵀQ=I`.
12. Nó bảo toàn thể tích; không nhất thiết bảo toàn khoảng cách. Cần `AᵀA=I` để bảo toàn tích vô hướng và khoảng cách Euclid.
13. `BA`.
14. Vì `S(0)=c≠0`, trái với tính chất bắt buộc `T(0)=0` của ánh xạ tuyến tính.

## Kết luận

Ánh xạ tuyến tính bảo toàn phép cộng và phép nhân vô hướng, do đó bảo toàn mọi tổ hợp tuyến tính, vectơ không và cấu trúc không gian con. Kernel mô tả các hướng bị triệt tiêu; image mô tả các đầu ra đạt được. Đơn ánh tương đương kernel chỉ có vectơ không, còn toàn ánh tương đương image bằng codomain. Trong không gian hữu hạn chiều, định lý hạng–không gian kernel liên hệ số chiều miền xác định với kernel và image. Ma trận biểu diễn ánh xạ theo cơ sở; hợp thành tương ứng với nhân ma trận theo đúng thứ tự. Những tính chất hình học như bảo toàn độ dài và tích vô hướng cần điều kiện trực giao `QᵀQ=I`, còn bảo toàn thể tích chỉ cần `|det(A)|=1` đối với ma trận vuông. Phân biệt rõ các tính chất luôn có của ánh xạ tuyến tính với những tính chất cần điều kiện bổ sung giúp phân tích chính xác phép biến đổi trong đại số tuyến tính và các ứng dụng khoa học máy tính.
