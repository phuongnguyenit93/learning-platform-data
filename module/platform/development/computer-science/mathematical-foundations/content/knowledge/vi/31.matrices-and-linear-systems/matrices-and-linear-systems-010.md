# Định thức và ý nghĩa về biến đổi thể tích

Một ma trận vuông mô tả cách biến đổi các vectơ trong không gian. Khi áp dụng ma trận lên một hình vuông, hình hộp hoặc một miền bất kỳ, kích thước của hình có thể tăng, giảm hoặc bị ép xuống số chiều thấp hơn. **Định thức** của ma trận cho biết chính xác hệ số thay đổi thể tích có hướng; trị tuyệt đối của định thức là hệ số co giãn diện tích, thể tích hoặc siêu thể tích.

Ý nghĩa hình học này giúp ta hiểu vì sao định thức bằng 0 tương ứng với phép biến đổi làm mất chiều, vì sao định thức âm biểu thị đảo hướng, và vì sao định thức có trị tuyệt đối 1 bảo toàn thể tích. Các kết quả này liên hệ trực tiếp với khả nghịch của ma trận, hệ phương trình tuyến tính, đồ họa máy tính và biến đổi tọa độ. Bài học thuộc chương **Ma trận và hệ tuyến tính** của module `COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS`, nơi đại số tuyến tính được dùng để mô hình hóa các phép biến đổi và lập luận về cấu trúc không gian.

## 1. Định thức đo điều gì?

Với ma trận vuông `A` kích thước `n×n`, định thức được ký hiệu `det(A)` hoặc `|A|`. Về hình học:

- `|det(A)|` là hệ số mà phép biến đổi `x↦Ax` nhân diện tích trong `R²`, thể tích trong `R³`, hoặc siêu thể tích `n` chiều trong `Rⁿ`.
- Dấu của `det(A)` cho biết phép biến đổi giữ hay đảo hướng.
- Nếu `det(A)=0`, phép biến đổi ép không gian xuống số chiều thấp hơn và làm thể tích `n` chiều bằng 0.

Vì vậy, định thức có thể mang giá trị âm, dù diện tích và thể tích thông thường không âm. Giá trị có dấu là **thể tích có hướng** (*oriented volume*); khi cần độ lớn hình học, ta dùng trị tuyệt đối.

Với một miền đo được `S⊆Rⁿ` có thể tích `n` chiều hữu hạn và phép biến đổi tuyến tính `T(x)=Ax`, công thức là:

\[
\boxed{\operatorname{Vol}_n(A(S))
=|\det(A)|\operatorname{Vol}_n(S).}
\]

Ở đây `Volₙ` là thể tích `n` chiều (độ đo Lebesgue). Nếu `det(A)≠0`, công thức cũng đúng cho miền có thể tích vô hạn theo nghĩa độ đo. Nếu `det(A)=0`, ảnh của miền nằm trong một không gian con có số chiều nhỏ hơn `n`, nên có thể tích `n` chiều bằng 0; khi đó công thức trên được hiểu trực tiếp với miền có thể tích hữu hạn.

## 2. Trường hợp hai chiều: diện tích hình bình hành

Xét hai vectơ trong mặt phẳng:

\[
u=\begin{pmatrix}a\\c\end{pmatrix},
\qquad
v=\begin{pmatrix}b\\d\end{pmatrix}.
\]

Đặt chúng làm hai cột của ma trận:

\[
A=\begin{pmatrix}a&b\\c&d\end{pmatrix}.
\]

Hai vectơ `u` và `v` tạo thành hai cạnh kề của một hình bình hành. Diện tích hình bình hành bằng:

\[
\boxed{\operatorname{Area}=|ad-bc|=|\det(A)|.}
\]

Định thức hai chiều là:

\[
\boxed{\det\begin{pmatrix}a&b\\c&d\end{pmatrix}=ad-bc.}
\]

Nếu `det(A)>0`, thứ tự hai vectơ tạo hướng dương theo quy ước mặt phẳng; nếu `det(A)<0`, thứ tự đó bị đảo; nếu định thức bằng 0, hai vectơ cùng phương và hình bình hành bị ép thành một đoạn thẳng hoặc một điểm.

### Ví dụ

Cho:

\[
u=\begin{pmatrix}3\\1\end{pmatrix},
\qquad
v=\begin{pmatrix}1\\2\end{pmatrix}.
\]

Ma trận có hai cột là `u,v`:

\[
A=\begin{pmatrix}3&1\\1&2\end{pmatrix}.
\]

Ta tính:

\[
\det(A)=3\cdot2-1\cdot1=5.
\]

Vậy hình bình hành tạo bởi hai vectơ có diện tích 5 đơn vị vuông. Định thức dương nên thứ tự `(u,v)` giữ hướng chuẩn.

## 3. Định thức là diện tích có hướng

Xét hình vuông đơn vị có hai cạnh là các vectơ cơ sở:

\[
e_1=\begin{pmatrix}1\\0\end{pmatrix},
\qquad
e_2=\begin{pmatrix}0\\1\end{pmatrix}.
\]

Ma trận `A` biến hai cạnh này thành hai cột của nó:

\[
Ae_1=u,\qquad Ae_2=v.
\]

Do đó ảnh của hình vuông đơn vị là hình bình hành có hai cạnh `u,v`. Diện tích hình vuông ban đầu bằng 1, nên diện tích ảnh chính là `|det(A)|`.

Dấu định thức ghi lại thứ tự định hướng của hai cạnh:

- Dương: thứ tự hai cạnh tương thích với hướng chuẩn.
- Âm: thứ tự hai cạnh bị đảo.
- Bằng 0: hai cạnh phụ thuộc tuyến tính, không còn một miền hai chiều có diện tích dương.

Đây là lý do định thức thường được gọi là diện tích có hướng trong hai chiều.

## 4. Trường hợp ba chiều: thể tích hình hộp song song

Trong `R³`, ba vectơ độc lập tuyến tính `u,v,w` tạo thành ba cạnh kề của một hình hộp song song (*parallelepiped*). Đặt chúng làm các cột của ma trận:

\[
A=\begin{pmatrix}|&|&|\\u&v&w\\|&|&|\end{pmatrix}.
\]

Thể tích hình hộp là:

\[
\boxed{\operatorname{Vol}=|\det(A)|.}
\]

Định thức có thể viết dưới dạng tích hỗn tạp:

\[
\boxed{\det(A)=u\cdot(v\times w).}
\]

Tích có hướng `v×w` vuông góc với mặt đáy và có độ lớn bằng diện tích đáy. Tích vô hướng với `u` lấy thành phần chiều cao có dấu. Vì vậy trị tuyệt đối của tích hỗn tạp bằng diện tích đáy nhân chiều cao.

### Ví dụ

Xét ba vectơ:

\[
u=\begin{pmatrix}1\\0\\1\end{pmatrix},\quad
v=\begin{pmatrix}2\\1\\0\end{pmatrix},\quad
w=\begin{pmatrix}0\\1\\2\end{pmatrix}.
\]

Ma trận:

\[
A=\begin{pmatrix}
1&2&0\\
0&1&1\\
1&0&2
\end{pmatrix}.
\]

Khai triển theo hàng đầu:

\[
\begin{aligned}
\det(A)
&=1\begin{vmatrix}1&1\\0&2\end{vmatrix}
-2\begin{vmatrix}0&1\\1&2\end{vmatrix}\\
&=1(2)-2(0-1)\\
&=4.
\end{aligned}
\]

Thể tích hình hộp bằng `|4|=4` đơn vị khối; dấu dương cho biết bộ vectơ giữ hướng chuẩn.

## 5. Trường hợp n chiều: siêu thể tích

Trong `Rⁿ`, `n` vectơ làm các cột của một ma trận vuông tạo thành một hình hộp song song `n` chiều. Định thức có trị tuyệt đối bằng siêu thể tích của hình đó:

\[
\boxed{\operatorname{Vol}_n
(v_1,\ldots,v_n)=
\left|\det\begin{pmatrix}|&&|\\v_1&\cdots&v_n\\|&&|\end{pmatrix}\right|.}
\]

Với `n=2`, đây là diện tích; với `n=3`, đây là thể tích thông thường; với `n=4`, đó là thể tích bốn chiều, thường gọi là hypervolume.

Ta không cần hình dung trực tiếp không gian nhiều chiều để sử dụng công thức. Đại số của định thức cung cấp cách tính và các tính chất cần thiết.

## 6. Hệ số co giãn thể tích của một phép biến đổi tuyến tính

Cho ma trận vuông `A` và phép biến đổi `T(x)=Ax`. Với mọi miền đo được `S` có thể tích `n` chiều hữu hạn:

\[
\boxed{\operatorname{Vol}_n(T(S))
=|\det(A)|\operatorname{Vol}_n(S).}
\]

Ví dụ:

- Nếu `|det(A)|=3`, mọi miền có thể tích hữu hạn được biến đổi thành miền có thể tích gấp 3 lần.
- Nếu `|det(A)|=0.2`, thể tích ảnh bằng 20% thể tích ban đầu.
- Nếu `det(A)=0`, ảnh bị ép xuống một không gian có số chiều thấp hơn và thể tích đầy đủ `n` chiều bằng 0.
- Nếu `|det(A)|=1`, thể tích được bảo toàn, dù hình dạng và độ dài có thể thay đổi.

Đây là hệ số chung cho mọi miền `S`; nó không phụ thuộc hình dạng riêng của miền.

### Phép affine có thêm phép tịnh tiến

Nếu:

\[
T(x)=Ax+b,
\]

thì phép tịnh tiến bởi `b` không làm đổi thể tích. Vì vậy:

\[
\operatorname{Vol}_n(T(S))
=|\det(A)|\operatorname{Vol}_n(S).
\]

Phần `A` quyết định co giãn và đảo hướng; phần `b` chỉ dịch vị trí.

## 7. Ý nghĩa của dấu định thức: giữ hướng và đảo hướng

Trong mặt phẳng, có thể hình dung hướng dương là chiều ngược kim đồng hồ từ vectơ thứ nhất sang vectơ thứ hai. Trong không gian ba chiều, hướng được xác định theo quy tắc bàn tay phải. Tổng quát hơn, dấu định thức phụ thuộc vào thứ tự của một cơ sở có hướng.

Với phép biến đổi khả nghịch:

- `det(A)>0`: phép biến đổi giữ hướng.
- `det(A)<0`: phép biến đổi đảo hướng.
- `det(A)=0`: phép biến đổi suy biến, không có hướng đầy đủ trong `n` chiều vì bị mất chiều.

Đổi chỗ hai cột của ma trận làm dấu định thức đổi ngược. Hình bình hành hoặc hình hộp vẫn có cùng độ lớn, nhưng thứ tự định hướng của các cạnh bị đảo.

### Ví dụ phản xạ qua trục tung

Phép phản xạ trong mặt phẳng:

\[
T(x,y)=(-x,y)
\]

có ma trận:

\[
A=\begin{pmatrix}-1&0\\0&1\end{pmatrix},
\qquad \det(A)=-1.
\]

Diện tích được bảo toàn vì `|det(A)|=1`, nhưng hướng bị đảo vì định thức âm.

## 8. Định thức bằng 0 và sự suy giảm số chiều

Nếu `det(A)=0`, các cột của `A` phụ thuộc tuyến tính. Khi đó tồn tại một tổ hợp tuyến tính không tầm thường của các cột bằng vectơ không. Hình hộp tạo bởi các cột bị ép xuống một không gian có số chiều nhỏ hơn `n`.

Ví dụ trong hai chiều:

\[
A=\begin{pmatrix}1&2\\2&4\end{pmatrix}.
\]

Hai cột `(1,2)` và `(2,4)` cùng phương, nên:

\[
\det(A)=1\cdot4-2\cdot2=0.
\]

Ảnh của hình vuông đơn vị chỉ là một đoạn thẳng nằm trên đường `y=2x`, nên diện tích hai chiều bằng 0.

Trong ba chiều, nếu ba cột đồng phẳng thì hình hộp bị ép xuống một mặt phẳng hoặc một đường thẳng và thể tích ba chiều bằng 0.

Định thức bằng 0 cũng tương đương với ma trận không khả nghịch. Phép biến đổi đã làm mất ít nhất một hướng nên không thể khôi phục duy nhất mọi đầu vào từ đầu ra.

## 9. Các phép biến đổi cơ bản và hệ số thể tích

Nhiều phép biến đổi quen thuộc có định thức dễ tính. Chúng giúp ta dự đoán ảnh hưởng đến diện tích hoặc thể tích.

### Co giãn theo từng trục

Trong hai chiều:

\[
A=\begin{pmatrix}s_x&0\\0&s_y\end{pmatrix},
\qquad \det(A)=s_xs_y.
\]

Hệ số diện tích là `|sₓsᵧ|`. Trong ba chiều, ma trận đường chéo có định thức là tích ba hệ số co giãn.

Ví dụ `A=diag(2,3)` làm chiều ngang nhân 2, chiều dọc nhân 3; diện tích nhân 6.

### Phép quay

Ma trận quay góc `θ`:

\[
Q=\begin{pmatrix}
\cos\theta&-\sin\theta\\
\sin\theta&\cos\theta
\end{pmatrix}.
\]

Định thức:

\[
\det(Q)=\cos^2\theta+\sin^2\theta=1.
\]

Phép quay giữ hướng và bảo toàn diện tích. Nó còn bảo toàn độ dài và góc vì ma trận trực giao.

### Phép phản xạ

Phản xạ qua trục tung có định thức `-1`; phản xạ qua một đường qua gốc trong mặt phẳng cũng có định thức `-1`. Diện tích không đổi, hướng bị đảo.

### Phép trượt (shear)

Xét:

\[
A=\begin{pmatrix}1&k\\0&1\end{pmatrix}.
\]

Ta có `det(A)=1`. Phép trượt làm nghiêng hình nhưng bảo toàn diện tích. Nó không nhất thiết bảo toàn độ dài hoặc góc.

### Phép chiếu

Phép chiếu từ `R³` xuống mặt phẳng `xy` có thể biểu diễn bởi:

\[
A=\begin{pmatrix}1&0&0\\0&1&0\\0&0&0\end{pmatrix}.
\]

Định thức bằng 0. Chiều theo trục `z` bị loại bỏ, nên thể tích ba chiều của ảnh bằng 0.

## 10. Các tính chất đại số quan trọng của định thức

Ý nghĩa hình học được phản ánh qua các quy tắc đại số sau.

### Ma trận đơn vị và ma trận chuyển vị

\[
\det(I_n)=1,
\qquad
\boxed{\det(A^T)=\det(A).}
\]

Chuyển vị đổi hàng thành cột nhưng không làm thay đổi định thức.

### Tích ma trận

Với hai ma trận vuông cùng kích thước:

\[
\boxed{\det(AB)=\det(A)\det(B).}
\]

Hình học: biến đổi `B` trước làm thể tích nhân `|det(B)|`; sau đó biến đổi `A` làm thể tích nhân `|det(A)|`. Tổng hệ số là tích hai hệ số.

### Ma trận nghịch đảo

Nếu `A` khả nghịch:

\[
\boxed{\det(A^{-1})=\frac1{\det(A)}.}
\]

Phép biến đổi ngược phải khôi phục thể tích ban đầu, nên hệ số thể tích là nghịch đảo.

### Nhân ma trận với một vô hướng

Với ma trận `n×n`:

\[
\boxed{\det(cA)=c^n\det(A).}
\]

Mỗi chiều đều được nhân `c`, nên siêu thể tích có hướng nhân `cⁿ`. Chú ý số mũ là kích thước ma trận, không chỉ là `c`.

### Ma trận tam giác

Nếu `A` là ma trận tam giác trên hoặc tam giác dưới, định thức bằng tích các phần tử trên đường chéo chính:

\[
\boxed{\det(A)=\prod_{i=1}^{n}a_{ii}.}
\]

Điều này rất hữu ích sau khi khử Gauss.

## 11. Ảnh hưởng của các phép biến đổi hàng

Khi tính định thức bằng phép biến đổi sơ cấp trên hàng:

| Phép biến đổi hàng | Ảnh hưởng đến định thức |
|---|---|
| Đổi chỗ hai hàng | Đổi dấu định thức |
| Nhân một hàng với `c` | Định thức nhân `c` |
| Cộng `c` lần một hàng vào hàng khác | Định thức không đổi |

Vì vậy, khi dùng khử Gauss để đưa ma trận về dạng tam giác, cần theo dõi các lần đổi hàng và nhân hàng để điều chỉnh định thức cuối cùng.

Ví dụ, nếu sau khử Gauss ta thu được ma trận tam giác `U` bằng cách đổi hàng một lần và không nhân hàng, thì:

\[
\det(A)=-\det(U)
=-\prod_i u_{ii}.
\]

Nếu có nhân một hàng với `c`, phải chia lại cho `c` khi suy ngược về định thức ban đầu (với `c≠0`).

## 12. Khai triển định thức theo phần bù đại số

Với ma trận `A=(aᵢⱼ)`, phần bù đại số tại vị trí `(i,j)` là:

\[
C_{ij}=(-1)^{i+j}M_{ij},
\]

trong đó `Mᵢⱼ` là định thức con thu được khi bỏ hàng `i` và cột `j`.

Khai triển theo hàng `i`:

\[
\boxed{\det(A)=\sum_{j=1}^{n}a_{ij}C_{ij}.}
\]

Khai triển theo cột `j`:

\[
\boxed{\det(A)=\sum_{i=1}^{n}a_{ij}C_{ij}.}
\]

Ta thường chọn hàng hoặc cột có nhiều số 0 để giảm số phép tính.

Với ma trận `3×3`:

\[
A=\begin{pmatrix}
a&b&c\\d&e&f\\g&h&i
\end{pmatrix},
\]

ta có:

\[
\det(A)=a(ei-fh)-b(di-fg)+c(dh-eg).
\]

Các dấu theo hàng đầu lần lượt là `+,-,+`.

## 13. Định thức và khả nghịch của ma trận

Với ma trận vuông `A` kích thước `n×n`, các mệnh đề sau tương đương:

- `det(A)≠0`.
- `A` khả nghịch.
- Các cột của `A` độc lập tuyến tính.
- Các hàng của `A` độc lập tuyến tính.
- `rank(A)=n`.
- Hệ thuần nhất `Ax=0` chỉ có nghiệm `x=0`.
- Ánh xạ `x↦Ax` là song ánh trên `Rⁿ`.

Nếu `det(A)=0`, ma trận suy biến, các cột phụ thuộc tuyến tính và kernel chứa vectơ khác 0.

### Liên hệ với hệ phương trình tuyến tính

Với hệ vuông:

\[
Ax=b,
\]

nếu `det(A)≠0`, hệ có nghiệm duy nhất với mọi `b`, cụ thể `x=A⁻¹b`. Nếu `det(A)=0`, không thể kết luận hệ luôn vô nghiệm; tùy `b`, hệ có thể vô nghiệm hoặc có vô số nghiệm. Định thức bằng 0 chỉ cho biết không có nghiệm duy nhất cho mọi vế phải.

## 14. Ví dụ: định thức và nghiệm hệ phương trình

Xét:

\[
\begin{cases}
2x+y=5,\\
x+3y=7.
\end{cases}
\]

Ma trận hệ số:

\[
A=\begin{pmatrix}2&1\\1&3\end{pmatrix}.
\]

Định thức:

\[
\det(A)=2\cdot3-1\cdot1=5\ne0.
\]

Vì định thức khác 0, hệ có nghiệm duy nhất. Giải hệ:

\[
2x+y=5,\qquad x+3y=7
\]

cho `x=8/5`, `y=9/5`. Ma trận biến đổi không làm mất chiều, nên mỗi đầu ra tương ứng với đúng một đầu vào.

## 15. Vì sao định thức của phép hợp thành là tích?

Giả sử `B` biến đổi một miền trước, sau đó `A` biến đổi kết quả. Phép hợp thành có ma trận `AB`:

\[
x\xrightarrow{B}Bx\xrightarrow{A}A(Bx)=ABx.
\]

Thể tích sau bước đầu:

\[
V_1=|\det(B)|V_0.
\]

Sau bước thứ hai:

\[
V_2=|\det(A)|V_1
=|\det(A)||\det(B)|V_0.
\]

Vì `V₂=|det(AB)|V₀`, ta có:

\[
|\det(AB)|=|\det(A)\det(B)|.
\]

Tính chất đại số đầy đủ giữ cả dấu:

\[
\det(AB)=\det(A)\det(B).
\]

Dấu cho biết tổng số lần đảo hướng của hai phép biến đổi hợp thành.

## 16. Định thức bằng 1 có nghĩa là gì?

Nếu `det(A)=1`, phép biến đổi giữ thể tích có hướng và giữ hướng. Nhưng nó **không nhất thiết** giữ độ dài, góc hoặc hình dạng.

Ví dụ phép trượt:

\[
A=\begin{pmatrix}1&2\\0&1\end{pmatrix},
\qquad \det(A)=1.
\]

Hình vuông đơn vị được biến thành hình bình hành nghiêng có cùng diện tích 1. Các cạnh và góc đã thay đổi.

Nếu `det(A)=-1`, phép biến đổi giữ độ lớn thể tích nhưng đảo hướng. Nếu `|det(A)|=1`, thể tích được bảo toàn trong cả hai trường hợp.

Để bảo toàn mọi độ dài và góc theo tích vô hướng Euclid, cần điều kiện mạnh hơn:

\[
\boxed{A^TA=I.}
\]

Đây là điều kiện ma trận trực giao. Ma trận trực giao có định thức `+1` hoặc `-1`.

## 17. Định thức và các giá trị riêng

Nếu ma trận vuông `A` có các giá trị riêng `λ₁,...,λₙ` tính trên trường phức, kể cả bội đại số, thì:

\[
\boxed{\det(A)=\prod_{i=1}^{n}\lambda_i.}
\]

Đặc biệt, `det(A)=0` khi và chỉ khi có ít nhất một giá trị riêng bằng 0. Một hướng riêng tương ứng với giá trị riêng 0 bị ánh xạ về vectơ không.

Với ma trận chéo `diag(λ₁,...,λₙ)`, công thức này thấy ngay từ phép co giãn độc lập theo từng trục: thể tích có hướng nhân với tích các hệ số.

## 18. Cách tính định thức trong thực hành

Với ma trận nhỏ, khai triển theo phần bù đại số có thể thuận tiện. Với ma trận lớn, khử Gauss thường hiệu quả hơn.

Quy trình dùng khử Gauss:

1. Dùng phép cộng bội một hàng vào hàng khác để tạo các số 0 dưới đường chéo; thao tác này không đổi định thức.
2. Mỗi lần đổi hai hàng, ghi nhận một lần đổi dấu.
3. Nếu nhân một hàng với hệ số, ghi nhận hệ số đó để điều chỉnh kết quả.
4. Khi ma trận trở thành tam giác, nhân các phần tử đường chéo.
5. Điều chỉnh theo các thao tác đã thực hiện để thu lại `det(A)` ban đầu.

Trong tính toán số với ma trận lớn, thư viện số thường dùng phân rã LU có pivoting thay vì khai triển định thức trực tiếp. Cần phân biệt tính định thức để phân tích toán học với việc giải hệ tuyến tính ổn định về số; nếu mục tiêu chỉ là giải `Ax=b`, thường nên dùng bộ giải tuyến tính thay vì tính `A⁻¹` hoặc định thức một cách tường minh.

## 19. Ứng dụng trong khoa học máy tính

### Đồ họa và hình học máy tính

Định thức cho biết phép biến đổi ma trận làm diện tích hoặc thể tích của đối tượng tăng hay giảm bao nhiêu. Dấu định thức giúp phát hiện phép phản xạ làm đảo hướng mặt và có thể ảnh hưởng đến thứ tự đỉnh, pháp tuyến hoặc quy tắc loại mặt sau.

### Đổi tọa độ và mô hình hóa

Khi đổi hệ tọa độ, định thức của ma trận biến đổi cho biết hệ số đổi thể tích giữa hai hệ. Trong tích phân nhiều biến, hệ số Jacobian tổng quát đóng vai trò tương tự `|det(A)|` đối với phép biến đổi tuyến tính.

### Xử lý ảnh và dữ liệu không gian

Một phép biến đổi tuyến tính có định thức nhỏ làm diện tích vùng ảnh giảm; định thức bằng 0 cho thấy dữ liệu bị ép xuống một chiều hoặc mặt phẳng, làm mất thông tin hình học.

### Phân tích hệ tuyến tính

Định thức khác 0 bảo đảm ma trận hệ số khả nghịch và hệ vuông có nghiệm duy nhất với mọi vế phải. Định thức bằng 0 báo hiệu các phương trình hoặc các ràng buộc tuyến tính phụ thuộc theo một cách nào đó.

## 20. Mã Python tính và kiểm tra định thức

Với ma trận nhỏ, có thể dùng NumPy để tính định thức và kiểm tra hệ số diện tích hoặc thể tích:

```python
import numpy as np

A = np.array([
    [3.0, 1.0],
    [1.0, 2.0],
])

det_a = np.linalg.det(A)
area_scale = abs(det_a)

print(det_a)       # 5.0
print(area_scale)  # 5.0
```

Để kiểm tra bằng hình bình hành, hai cột của `A` là hai vectơ cạnh. Diện tích ảnh của hình vuông đơn vị bằng `abs(det_a)`.

### Kiểm tra thể tích trong ba chiều

```python
import numpy as np

A = np.array([
    [1.0, 2.0, 0.0],
    [0.0, 1.0, 1.0],
    [1.0, 0.0, 2.0],
])

signed_volume = np.linalg.det(A)
volume_scale = abs(signed_volume)

print(signed_volume)  # 4.0
print(volume_scale)   # 4.0
```

Giá trị số dấu phẩy động có thể chứa sai số làm tròn. Với ma trận có định thức rất gần 0, không nên kết luận suy biến chỉ bằng phép so sánh số thực chính xác bằng 0; cần xét dung sai và điều kiện số của bài toán.

## 21. Những lỗi thường gặp

**Dùng định thức thay cho diện tích mà quên trị tuyệt đối.** Định thức có dấu; diện tích và thể tích hình học không âm, nên dùng `|det(A)|`.

**Nghĩ định thức âm nghĩa là thể tích âm.** Độ lớn thể tích vẫn dương; dấu chỉ ghi nhận hướng.

**Cho rằng định thức bằng 1 thì mọi độ dài đều giữ nguyên.** Định thức bằng 1 chỉ bảo toàn thể tích có hướng. Phép trượt là phản ví dụ; muốn bảo toàn tích vô hướng Euclid cần `AᵀA=I`.

**Cho rằng định thức bằng 0 thì ảnh là vectơ không.** Ảnh có thể là một đường thẳng hoặc mặt phẳng; điều chắc chắn là nó có số chiều nhỏ hơn `n` và thể tích `n` chiều bằng 0.

**Nhầm tích các độ dài cột với định thức.** Công thức thể tích dùng tích hỗn tạp, không chỉ tích độ dài các cột. Chỉ trong trường hợp các cột trực giao, độ lớn định thức mới bằng tích độ dài các cột.

**Quên theo dõi phép đổi hàng khi khử Gauss.** Đổi hai hàng làm đổi dấu định thức; nhân một hàng làm định thức nhân cùng hệ số; cộng bội hàng không đổi định thức.

**Nhầm `det(cA)` với `c det(A)`.** Với ma trận `n×n`, công thức đúng là `det(cA)=cⁿdet(A)`.

**Cho rằng `det(A)=0` làm mọi hệ `Ax=b` vô nghiệm.** Hệ có thể vô nghiệm hoặc có vô số nghiệm tùy vế phải; điều bị mất là tính duy nhất cho mọi `b`.

**Dùng định thức để giải số mọi hệ tuyến tính.** Với ma trận lớn hoặc điều kiện xấu, nên dùng thuật toán giải hệ dựa trên phân rã phù hợp thay vì tính định thức rồi nghịch đảo tường minh.

## 22. Quy trình phân tích ý nghĩa hình học của định thức

1. **Xác định kích thước ma trận:** ma trận vuông `n×n` mô tả ánh xạ từ `Rⁿ` sang `Rⁿ`.
2. **Xác định hình cần xét:** hình vuông đơn vị, hình hộp tạo bởi các cột hoặc một miền `S`.
3. **Tính định thức:** dùng công thức trực tiếp, khai triển hoặc khử Gauss có theo dõi phép biến đổi hàng.
4. **Lấy trị tuyệt đối:** `|det(A)|` là hệ số diện tích/thể tích.
5. **Xét dấu:** dương giữ hướng, âm đảo hướng.
6. **Kiểm tra trường hợp 0:** nếu định thức bằng 0, ảnh bị giảm số chiều và thể tích đầy đủ bằng 0.
7. **Liên hệ khả nghịch:** định thức khác 0 tương đương ánh xạ song ánh trong không gian hữu hạn chiều cùng số chiều.
8. **Kiểm tra tính chất mong muốn:** bảo toàn thể tích cần `|det(A)|=1`; bảo toàn tích vô hướng cần `AᵀA=I`.
9. **Diễn giải theo ứng dụng:** nêu rõ đại lượng hình học được nhân với hệ số nào và hướng có bị đảo hay không.

## 23. Tự kiểm tra

1. Tính định thức của `A=[[2,1],[3,4]]` và cho biết hệ số diện tích.
2. Ma trận `diag(2,3)` làm diện tích trong mặt phẳng thay đổi bao nhiêu lần?
3. Nếu `det(A)=-5`, thể tích thay đổi bao nhiêu lần và hướng có thay đổi không?
4. Vì sao hai vectơ phụ thuộc tuyến tính tạo hình bình hành có diện tích 0?
5. Tính định thức của ma trận `[[1,2,0],[0,1,1],[1,0,2]]`.
6. Nếu `det(A)=0`, ma trận có khả nghịch không? Ảnh có nhất thiết chỉ là vectơ không không?
7. Phát biểu công thức định thức của tích hai ma trận.
8. Với ma trận `n×n`, `det(cA)` bằng bao nhiêu?
9. Ba phép biến đổi hàng sơ cấp ảnh hưởng đến định thức thế nào?
10. Vì sao ma trận trượt `[[1,k],[0,1]]` bảo toàn diện tích nhưng không nhất thiết bảo toàn góc?
11. Điều kiện nào bảo đảm ma trận vuông bảo toàn tích vô hướng Euclid?
12. Nếu `det(A)≠0`, hệ vuông `Ax=b` có bao nhiêu nghiệm với mọi `b`?
13. Nếu `T(x)=Ax+b`, phần tịnh tiến `b` có ảnh hưởng đến hệ số thể tích không?

**Gợi ý trả lời:**

1. `det(A)=2·4-1·3=5`; hệ số diện tích là 5.
2. Nhân `|2·3|=6` lần.
3. Thể tích nhân 5; hướng bị đảo vì định thức âm.
4. Hai vectơ cùng phương, hình bị ép thành đoạn thẳng nên không còn diện tích hai chiều.
5. `det(A)=4`.
6. Không khả nghịch. Ảnh có thể là đường thẳng hoặc mặt phẳng; chỉ cần số chiều nhỏ hơn số chiều miền.
7. `det(AB)=det(A)det(B)`.
8. `det(cA)=cⁿdet(A)`.
9. Đổi hai hàng: đổi dấu; nhân một hàng với `c`: nhân định thức với `c`; cộng bội một hàng vào hàng khác: không đổi.
10. Định thức bằng 1 nên diện tích giữ nguyên; phép trượt làm thay đổi góc giữa các vectơ.
11. `AᵀA=I`.
12. Có đúng một nghiệm.
13. Không. Tịnh tiến không làm đổi thể tích; hệ số vẫn là `|det(A)|`.

## Kết luận

Định thức của ma trận vuông là thể tích có hướng của hình hộp tạo bởi các cột, và trị tuyệt đối của nó là hệ số co giãn diện tích, thể tích hoặc siêu thể tích của phép biến đổi tuyến tính. Dấu dương biểu thị giữ hướng, dấu âm biểu thị đảo hướng; định thức bằng 0 cho biết phép biến đổi làm mất chiều. Các tính chất `det(AB)=det(A)det(B)`, `det(Aᵀ)=det(A)` và `det(cA)=cⁿdet(A)` phản ánh trực tiếp cách thể tích thay đổi qua các phép biến đổi liên tiếp. Định thức khác 0 tương đương khả nghịch và bảo đảm hệ vuông có nghiệm duy nhất với mọi vế phải. Cần phân biệt bảo toàn thể tích (`|det(A)|=1`) với bảo toàn độ dài và góc (`AᵀA=I`); hai yêu cầu này không giống nhau. Hiểu ý nghĩa hình học của định thức giúp kết nối phép tính ma trận với hình học, hệ tuyến tính và các ứng dụng khoa học máy tính.
