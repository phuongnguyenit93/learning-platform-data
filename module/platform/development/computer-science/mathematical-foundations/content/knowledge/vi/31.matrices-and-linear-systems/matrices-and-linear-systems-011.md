# Đổi cơ sở và biểu diễn của cùng một ánh xạ

Một phép biến đổi tuyến tính là một đối tượng toán học độc lập với cách ta ghi tọa độ. Khi chọn cơ sở khác, các tọa độ của vectơ thay đổi và ma trận biểu diễn phép biến đổi cũng thay đổi. Tuy nhiên, ánh xạ tuyến tính thực hiện trên các vectơ vẫn giữ nguyên. Hiểu mối liên hệ này giúp ta chuyển đổi giữa các cách biểu diễn, chọn cơ sở thuận tiện để tính toán và nhận ra khi nào hai ma trận thực chất mô tả cùng một ánh xạ.

Ma trận chuyển cơ sở ghi lại cách tọa độ trong cơ sở mới được biểu diễn trong cơ sở cũ. Nếu một ánh xạ `T:V→W` có ma trận A trong các cơ sở cũ, còn `P_V` và `P_W` là các ma trận chuyển tọa độ của miền xác định và đối miền, thì ma trận của cùng ánh xạ trong các cơ sở mới là:

\[
\boxed{A_{mới}=P_W^{-1}A_{cũ}P_V.}
\]

Với một phép biến đổi từ không gian V vào chính V và dùng cùng một cơ sở mới cho cả đầu vào lẫn đầu ra, công thức trở thành:

\[
\boxed{A_{mới}=P^{-1}AP.}
\]

Đây là phép biến đổi đồng dạng. Các ma trận đồng dạng có thể khác từng phần tử nhưng vẫn biểu diễn cùng một phép biến đổi tuyến tính trong các cơ sở khác nhau.

Bài học thuộc chương **Ma trận và hệ tuyến tính** của module **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS**. Ta sẽ xây dựng tọa độ theo cơ sở, ma trận chuyển cơ sở, suy ra công thức đổi biểu diễn cho ánh xạ tổng quát và trường hợp đồng dạng, rồi thực hiện các ví dụ có tính toán đầy đủ.

Sau bài học, bạn có thể:

- Viết tọa độ của một vectơ theo một cơ sở.
- Lập ma trận có các cột là tọa độ của các vectơ cơ sở mới trong cơ sở cũ.
- Chuyển tọa độ của một vectơ giữa hai cơ sở.
- Suy ra và áp dụng công thức `A_mới=P_W⁻¹A_cũP_V`.
- Phân biệt đổi cơ sở ở miền xác định với đổi cơ sở ở đối miền.
- Nhận biết trường hợp ma trận đồng dạng `P⁻¹AP`.
- Kiểm tra các đại lượng bất biến dưới phép đồng dạng.
- Giải thích vì sao đổi ma trận biểu diễn không làm thay đổi ánh xạ tuyến tính.

## 1. Vectơ và tọa độ phụ thuộc vào cơ sở

Cho V là không gian vectơ n chiều trên một trường, chẳng hạn `ℝ`. Một cơ sở có thứ tự của V là:

\[
B=(b_1,b_2,\ldots,b_n).
\]

Mỗi vectơ `v∈V` có cách biểu diễn duy nhất dưới dạng tổ hợp tuyến tính của các vectơ cơ sở:

\[
v=x_1b_1+x_2b_2+\cdots+x_nb_n.
\]

Các hệ số `x₁,...,xₙ` tạo thành **vectơ tọa độ của v theo cơ sở B**:

\[
\boxed{[v]_B=
\begin{bmatrix}x_1\\x_2\\\vdots\\x_n\end{bmatrix}.}
\]

Tọa độ là cách mô tả vectơ trong một cơ sở cụ thể. Cùng một vectơ có thể có những bộ tọa độ khác nhau khi dùng cơ sở khác nhau.

### Ví dụ trong mặt phẳng

Trong `ℝ²`, xét cơ sở chuẩn:

\[
E=(e_1,e_2)=((1,0),(0,1)).
\]

Với `v=(3,2)`, ta có:

\[
[v]_E=\begin{bmatrix}3\\2\end{bmatrix}.
\]

Xét cơ sở khác:

\[
B=(b_1,b_2)=((1,1),(1,-1)).
\]

Ta tìm `a,b` sao cho:

\[
(3,2)=a(1,1)+b(1,-1).
\]

So sánh thành phần:

\[
a+b=3,\qquad a-b=2.
\]

Suy ra `a=5/2`, `b=1/2`, nên:

\[
[v]_B=\begin{bmatrix}5/2\\1/2\end{bmatrix}.
\]

Hai cột tọa độ khác nhau nhưng cùng biểu diễn vectơ hình học `(3,2)`.

## 2. Ma trận của một cơ sở mới

Giả sử E là cơ sở cũ của V và B là cơ sở mới:

\[
E=(e_1,\ldots,e_n),\qquad
B=(b_1,\ldots,b_n).
\]

Ma trận chuyển từ tọa độ B sang tọa độ E được tạo bằng cách đặt các tọa độ của vectơ cơ sở mới theo E thành các cột:

\[
\boxed{
P_{E\leftarrow B}=
\begin{bmatrix}
|&|&&|\\
[b_1]_E&[b_2]_E&\cdots&[b_n]_E\\
|&|&&|
\end{bmatrix}.
}
\]

Với mọi vectơ v:

\[
\boxed{[v]_E=P_{E\leftarrow B}[v]_B.}
\]

Ký hiệu mũi tên nhắc rằng ma trận nhận tọa độ theo B và trả về tọa độ theo E.

Vì B là một cơ sở, các cột của P độc lập tuyến tính. Do đó P khả nghịch và:

\[
\boxed{[v]_B=P_{E\leftarrow B}^{-1}[v]_E.}
\]

Ma trận nghịch đảo chuyển tọa độ theo chiều ngược lại, từ E sang B.

### Ví dụ lập ma trận chuyển cơ sở

Với cơ sở chuẩn `E=((1,0),(0,1))` và cơ sở:

\[
B=((1,1),(1,-1)),
\]

ta có:

\[
[b_1]_E=\begin{bmatrix}1\\1\end{bmatrix},\qquad
[b_2]_E=\begin{bmatrix}1\\-1\end{bmatrix}.
\]

Vì vậy:

\[
P_{E\leftarrow B}=
\begin{bmatrix}1&1\\1&-1\end{bmatrix}.
\]

Định thức bằng `−2`, khác 0, nên P khả nghịch. Nghịch đảo là:

\[
P_{E\leftarrow B}^{-1}=
\begin{bmatrix}
1/2&1/2\\
1/2&-1/2
\end{bmatrix}.
\]

Áp dụng cho `v=(3,2)`:

\[
[v]_B=P^{-1}[v]_E
=\begin{bmatrix}
1/2&1/2\\1/2&-1/2
\end{bmatrix}
\begin{bmatrix}3\\2\end{bmatrix}
=\begin{bmatrix}5/2\\1/2\end{bmatrix}.
\]

Kết quả trùng với cách giải trực tiếp ở phần trước.

## 3. Quy tắc đổi tọa độ giữa hai cơ sở bất kỳ

Giả sử E, B và C là ba cơ sở của cùng một không gian V. Nếu đã biết các ma trận chuyển từ B và C về E, thì:

\[
[v]_E=P_{E\leftarrow B}[v]_B
\]

và:

\[
[v]_E=P_{E\leftarrow C}[v]_C.
\]

Suy ra:

\[
P_{E\leftarrow B}[v]_B
=P_{E\leftarrow C}[v]_C.
\]

Nhân bên trái với `P_{E←C}^{−1}`:

\[
\boxed{
[v]_C=P_{E\leftarrow C}^{-1}P_{E\leftarrow B}[v]_B.
}
\]

Vậy ma trận chuyển trực tiếp từ B sang C là:

\[
\boxed{P_{C\leftarrow B}
=P_{E\leftarrow C}^{-1}P_{E\leftarrow B}.}
\]

Không gian trung gian E có thể là cơ sở chuẩn hoặc một cơ sở thuận tiện khác. Kết quả không phụ thuộc vào việc ta chọn cơ sở trung gian nào, miễn là các ma trận được định nghĩa nhất quán.

## 4. Ma trận biểu diễn một ánh xạ tuyến tính

Cho hai không gian vectơ hữu hạn chiều V và W, với các cơ sở:

\[
B=(b_1,\ldots,b_n)\text{ của }V,
\]

\[
C=(c_1,\ldots,c_m)\text{ của }W.
\]

Với ánh xạ tuyến tính `T:V→W`, ma trận biểu diễn T theo B ở miền xác định và C ở đối miền, ký hiệu:

\[
\boxed{[T]_{C\leftarrow B},}
\]

là ma trận m×n thỏa:

\[
\boxed{[T(v)]_C=[T]_{C\leftarrow B}[v]_B.}
\]

Cột thứ j của ma trận là tọa độ của ảnh vectơ cơ sở `bⱼ` theo C:

\[
\boxed{
[T]_{C\leftarrow B}=
\begin{bmatrix}
|&|&&|\\
[T(b_1)]_C&[T(b_2)]_C&\cdots&[T(b_n)]_C\\
|&|&&|
\end{bmatrix}.
}
\]

Đây là cách dựng ma trận trực tiếp từ định nghĩa: áp dụng T lên từng vectơ cơ sở của miền xác định, sau đó viết kết quả theo cơ sở của đối miền.

## 5. Suy ra công thức đổi biểu diễn tổng quát

Giả sử ta đã biết ma trận của T theo hai cơ sở cũ `B₀` của V và `C₀` của W:

\[
A_{cũ}=[T]_{C_0\leftarrow B_0}.
\]

Ta muốn chuyển sang cơ sở mới B của V và C của W. Định nghĩa:

\[
P_V=P_{B_0\leftarrow B},
\]

trong đó các cột của `P_V` là tọa độ của các vectơ B theo cơ sở cũ `B₀`. Tương tự:

\[
P_W=P_{C_0\leftarrow C},
\]

trong đó các cột của `P_W` là tọa độ của các vectơ C theo `C₀`.

Với vectơ đầu vào v, tọa độ theo cơ sở cũ là:

\[
[v]_{B_0}=P_V[v]_B.
\]

Áp dụng ma trận cũ của T:

\[
[T(v)]_{C_0}=A_{cũ}[v]_{B_0}
=A_{cũ}P_V[v]_B.
\]

Đổi tọa độ đầu ra từ `C₀` sang C:

\[
[T(v)]_C=P_W^{-1}[T(v)]_{C_0}.
\]

Thay biểu thức vừa có:

\[
[T(v)]_C=P_W^{-1}A_{cũ}P_V[v]_B.
\]

Theo định nghĩa ma trận mới, hệ số nhân với `[v]_B` chính là `A_mới`. Vì vậy:

\[
\boxed{
A_{mới}=P_W^{-1}A_{cũ}P_V.
}
\]

### Ý nghĩa của từng thừa số

Khi áp dụng ma trận mới lên tọa độ đầu vào theo B, ta thực hiện theo thứ tự:

1. `P_V`: đổi tọa độ đầu vào từ cơ sở mới B sang cơ sở cũ `B₀`.
2. `A_cũ`: thực hiện ánh xạ T trong biểu diễn cũ.
3. `P_W⁻¹`: đổi tọa độ đầu ra từ cơ sở cũ `C₀` sang cơ sở mới C.

Do đó thứ tự nhân là `P_W⁻¹ A_cũ P_V`. Ma trận đổi ở đầu ra đứng bên trái; ma trận đổi ở đầu vào đứng bên phải.

## 6. Ví dụ tổng quát với cơ sở miền và đối miền khác nhau

Xét ánh xạ:

\[
T:\mathbb R^2\to\mathbb R^2,
\qquad T(x,y)=(x+y,2y).
\]

Trong cơ sở chuẩn E ở cả hai phía, ma trận là:

\[
A_E=\begin{bmatrix}1&1\\0&2\end{bmatrix}.
\]

Chọn cơ sở mới cho miền xác định:

\[
B=((1,1),(1,0)),
\]

và cơ sở mới cho đối miền:

\[
C=((1,0),(1,1)).
\]

Ma trận chuyển tọa độ đầu vào:

\[
P_V=P_{E\leftarrow B}
=\begin{bmatrix}1&1\\1&0\end{bmatrix}.
\]

Ma trận chuyển tọa độ đầu ra:

\[
P_W=P_{E\leftarrow C}
=\begin{bmatrix}1&1\\0&1\end{bmatrix}.
\]

Ta có:

\[
P_W^{-1}=\begin{bmatrix}1&-1\\0&1\end{bmatrix}.
\]

Áp dụng công thức:

\[
\begin{aligned}
A_{C\leftarrow B}
&=P_W^{-1}A_EP_V\\
&=\begin{bmatrix}1&-1\\0&1\end{bmatrix}
\begin{bmatrix}1&1\\0&2\end{bmatrix}
\begin{bmatrix}1&1\\1&0\end{bmatrix}\\
&=\boxed{\begin{bmatrix}0&1\\2&0\end{bmatrix}}.
\end{aligned}
\]

Kiểm tra bằng cách áp dụng T lên từng vectơ cơ sở B:

\[
T(1,1)=(2,2)=0(1,0)+2(1,1),
\]

\[
T(1,0)=(1,0)=1(1,0)+0(1,1).
\]

Hai cột của ma trận mới lần lượt là:

\[
\begin{bmatrix}0\\2\end{bmatrix},
\qquad
\begin{bmatrix}1\\0\end{bmatrix}.
\]

Chúng đúng bằng tọa độ của `T(b₁)` và `T(b₂)` theo C. Ví dụ này cho thấy ta có thể đổi cơ sở đầu vào và đầu ra độc lập với nhau.

## 7. Trường hợp cùng một không gian: phép biến đổi đồng dạng

Giả sử `T:V→V` là một phép biến đổi tuyến tính trên cùng không gian V. Ta dùng cơ sở cũ E cho cả đầu vào và đầu ra, rồi đổi sang cơ sở mới B cũng dùng cho cả hai phía.

Khi đó hai ma trận chuyển cơ sở giống nhau:

\[
P_V=P_W=P.
\]

Công thức tổng quát trở thành:

\[
\boxed{A_B=P^{-1}A_EP.}
\]

Hai ma trận A và `P⁻¹AP` được gọi là **đồng dạng** (similar). Chúng là hai biểu diễn tọa độ của cùng một phép biến đổi tuyến tính trong hai cơ sở khác nhau.

### Ví dụ: ma trận chéo xuất hiện sau khi đổi cơ sở

Xét:

\[
T:\mathbb R^2\to\mathbb R^2,
\qquad T(x,y)=(x+y,2y).
\]

Ma trận theo cơ sở chuẩn:

\[
A_E=\begin{bmatrix}1&1\\0&2\end{bmatrix}.
\]

Chọn cơ sở mới:

\[
B=(b_1,b_2)=((1,0),(1,1)).
\]

Ma trận chuyển cơ sở:

\[
P=\begin{bmatrix}1&1\\0&1\end{bmatrix},
\qquad
P^{-1}=\begin{bmatrix}1&-1\\0&1\end{bmatrix}.
\]

Tính:

\[
\begin{aligned}
A_B&=P^{-1}A_EP\\
&=\begin{bmatrix}1&-1\\0&1\end{bmatrix}
\begin{bmatrix}1&1\\0&2\end{bmatrix}
\begin{bmatrix}1&1\\0&1\end{bmatrix}\\
&=\boxed{\begin{bmatrix}1&0\\0&2\end{bmatrix}}.
\end{aligned}
\]

Ta cũng có thể kiểm tra trực tiếp:

\[
T(b_1)=T(1,0)=(1,0)=b_1,
\]

\[
T(b_2)=T(1,1)=(2,2)=2b_2.
\]

Do đó trong cơ sở B, T chỉ nhân tọa độ thứ nhất với 1 và tọa độ thứ hai với 2. Ma trận trở thành ma trận chéo, dù ánh xạ T không hề thay đổi.

## 8. Vì sao ma trận mới vẫn biểu diễn cùng ánh xạ?

Một cách kiểm tra trực tiếp là bắt đầu với vectơ v và so sánh hai đường tính.

**Dùng cơ sở cũ:**

\[
[v]_{B_0}\xrightarrow{A_{cũ}}[T(v)]_{C_0}.
\]

**Dùng cơ sở mới:**

\[
[v]_B\xrightarrow{P_V}[v]_{B_0}
\xrightarrow{A_{cũ}}[T(v)]_{C_0}
\xrightarrow{P_W^{-1}}[T(v)]_C.
\]

Đường thứ hai được biểu diễn bởi tích:

\[
P_W^{-1}A_{cũ}P_V.
\]

Vì cả hai đường đều bắt đầu từ cùng một vectơ v và kết thúc ở tọa độ của cùng một vectơ `T(v)`, ma trận mới không mô tả một ánh xạ mới. Nó chỉ ghi lại cùng ánh xạ bằng các hệ tọa độ khác.

## 9. Những đại lượng bất biến dưới phép đồng dạng

Nếu:

\[
B=P^{-1}AP
\]

với P khả nghịch, thì A và B có nhiều tính chất đại số giống nhau.

### Định thức

\[
\begin{aligned}
\det(B)
&=\det(P^{-1}AP)\\
&=\det(P^{-1})\det(A)\det(P)\\
&=\det(A).
\end{aligned}
\]

Vì `det(P⁻¹)det(P)=1`, định thức không đổi.

### Vết

Vết của ma trận là tổng các phần tử trên đường chéo chính. Dùng tính chất `tr(XY)=tr(YX)`:

\[
\begin{aligned}
\operatorname{tr}(P^{-1}AP)
&=\operatorname{tr}(APP^{-1})\\
&=\operatorname{tr}(A).
\end{aligned}
\]

Vì vậy vết cũng không đổi.

### Đa thức đặc trưng và trị riêng

\[
\begin{aligned}
\det(\lambda I-B)
&=\det(\lambda I-P^{-1}AP)\\
&=\det(P^{-1}(\lambda I-A)P)\\
&=\det(\lambda I-A).
\end{aligned}
\]

Hai ma trận có cùng đa thức đặc trưng và cùng các trị riêng, kể cả bội đại số.

### Hạng và tính khả nghịch

Nhân trái hoặc phải với ma trận khả nghịch không làm đổi hạng, nên:

\[
\operatorname{rank}(P^{-1}AP)=\operatorname{rank}(A).
\]

Đặc biệt, A khả nghịch khi và chỉ khi B khả nghịch.

| Đại lượng | Có được bảo toàn khi đồng dạng? |
|---|---|
| Định thức | Có |
| Vết | Có |
| Đa thức đặc trưng | Có |
| Trị riêng và bội đại số | Có |
| Hạng | Có |
| Tính khả nghịch | Có |
| Các phần tử cụ thể của ma trận | Không nhất thiết |
| Tọa độ của một vectơ riêng | Thay đổi theo cơ sở |

## 10. Cơ sở riêng và phép chéo hóa

Đổi cơ sở có thể làm ma trận biểu diễn đơn giản hơn. Một trường hợp quan trọng là chọn cơ sở gồm các vectơ riêng của T.

Nếu ma trận A có n vectơ riêng độc lập tuyến tính `v₁,...,vₙ`, lập P bằng cách đặt các vectơ riêng đó làm cột:

\[
P=\begin{bmatrix}|&|&&|\\v_1&v_2&\cdots&v_n\\|&|&&|\end{bmatrix}.
\]

Gọi các trị riêng tương ứng là `λ₁,...,λₙ`. Khi đó:

\[
AP=P\begin{bmatrix}
\lambda_1&&0\\
&\ddots&\\
0&&\lambda_n
\end{bmatrix}.
\]

Vì P khả nghịch:

\[
\boxed{P^{-1}AP=D,}
\]

trong đó D là ma trận chéo chứa các trị riêng. Ta nói A **chéo hóa được**.

Không phải mọi ma trận đều chéo hóa được. Một ma trận n×n chéo hóa được trên trường đang xét khi và chỉ khi có đủ n vectơ riêng độc lập tuyến tính. Đổi cơ sở luôn cho ma trận đồng dạng, nhưng chỉ một số ma trận có thể được đưa về dạng chéo.

### Ứng dụng của dạng chéo

Nếu `A=PDP⁻¹`, thì:

\[
A^k=PD^kP^{-1}.
\]

Vì lũy thừa của ma trận chéo được tính bằng cách nâng từng phần tử đường chéo lên lũy thừa k, việc tính `A^k` có thể đơn giản hơn nhiều. Điều này hữu ích trong hệ động lực rời rạc, truy hồi tuyến tính và phân tích quá trình lặp.

## 11. Ma trận biểu diễn của cùng ánh xạ khi chỉ đổi một phía

Trong trường hợp `T:V→W` với V và W khác nhau, có thể:

- Chỉ đổi cơ sở ở miền xác định: `P_W=I`, nên `A_mới=A_cũP_V`.
- Chỉ đổi cơ sở ở đối miền: `P_V=I`, nên `A_mới=P_W⁻¹A_cũ`.
- Đổi cả hai phía: `A_mới=P_W⁻¹A_cũP_V`.

Hai phép đổi có vai trò khác nhau. Đổi cơ sở đầu vào thay đổi cách biểu diễn vectơ được đưa vào T; đổi cơ sở đầu ra thay đổi cách ghi vectơ kết quả. Với ánh xạ giữa hai không gian khác nhau, không nên tự thay công thức tổng quát bằng `P⁻¹AP` nếu hai ma trận chuyển không phải cùng một P.

## 12. Quy trình đổi cơ sở trong thực hành

Khi đề bài yêu cầu biểu diễn cùng một ánh xạ trong cơ sở mới, hãy làm theo các bước:

1. **Ghi rõ không gian:** xác định `T:V→W`, số chiều miền và đối miền.
2. **Ghi cơ sở cũ và mới:** phân biệt cơ sở dùng cho đầu vào và cơ sở dùng cho đầu ra.
3. **Lập ma trận chuyển:** mỗi cột là tọa độ của một vectơ cơ sở mới theo cơ sở cũ.
4. **Kiểm tra khả nghịch:** các cột phải độc lập tuyến tính; tính định thức hoặc tìm nghịch đảo.
5. **Xác định ma trận cũ:** ghi đúng quy ước `[T]_{C₀←B₀}`.
6. **Dùng đúng công thức:** `P_W⁻¹ A_cũ P_V`.
7. **Kiểm tra một vài vectơ cơ sở:** áp dụng T lên từng vectơ của cơ sở miền mới và viết kết quả theo cơ sở đối miền mới.
8. **Nếu là ánh xạ V→V và cùng đổi một cơ sở:** dùng `P⁻¹AP` và nhận diện đây là phép đồng dạng.
9. **Kiểm tra bất biến khi phù hợp:** với phép đồng dạng, so sánh định thức, vết, hạng hoặc đa thức đặc trưng.
10. **Diễn giải:** nêu rõ ma trận đã đổi nhưng ánh xạ tuyến tính không đổi.

| Tình huống | Công thức |
|---|---|
| Đổi tọa độ vectơ B sang E | `[v]_E=P_{E←B}[v]_B` |
| Đổi tọa độ vectơ E sang B | `[v]_B=P_{E←B}⁻¹[v]_E` |
| Đổi cơ sở của miền và đối miền | `A_mới=P_W⁻¹A_cũP_V` |
| Cùng một không gian, cùng đổi cơ sở hai phía | `A_mới=P⁻¹A_cũP` |
| Chỉ đổi cơ sở miền | `A_mới=A_cũP_V` |
| Chỉ đổi cơ sở đối miền | `A_mới=P_W⁻¹A_cũ` |

## 13. Những lỗi thường gặp

- **Nhầm cột của ma trận chuyển:** các cột phải là tọa độ của vectơ cơ sở mới theo cơ sở cũ, không phải ngược lại.
- **Dùng sai chiều ma trận:** P chuyển tọa độ mới sang cũ; `P⁻¹` chuyển tọa độ cũ sang mới theo quy ước đã định nghĩa.
- **Đảo thứ tự tích:** công thức tổng quát là `P_W⁻¹A_cũP_V`; ma trận miền nằm bên phải và ma trận đối miền nghịch đảo nằm bên trái.
- **Dùng cùng P cho hai phía mà không có căn cứ:** nếu V và W có cơ sở mới khác nhau, cần lập `P_V` và `P_W` riêng.
- **Coi đổi cơ sở là thay đổi ánh xạ:** ánh xạ T giữ nguyên; chỉ tọa độ và ma trận biểu diễn thay đổi.
- **Nhầm ma trận chuyển cơ sở với ma trận biểu diễn T:** P mô tả việc đổi tọa độ; A mô tả ánh xạ tuyến tính.
- **Không kiểm tra P khả nghịch:** một tập vectơ không tạo thành cơ sở nếu các vectơ phụ thuộc tuyến tính.
- **Kết luận hai ma trận bất kỳ có cùng trị riêng là đồng dạng:** cùng trị riêng không đủ để kết luận đồng dạng.
- **Cho rằng mọi ma trận đều chéo hóa được:** cần đủ vectơ riêng độc lập tuyến tính.
- **Áp dụng bất biến đồng dạng cho hai ma trận đổi cơ sở độc lập ở miền và đối miền:** các bất biến như vết và định thức gắn với phép đồng dạng của một toán tử trên cùng không gian, không tự động bảo toàn dưới mọi phép tương đương hai phía.
- **Quên quy ước vectơ cột:** công thức trong bài dùng tọa độ dạng cột và phép nhân ma trận từ bên trái.

## 14. Bài tập tự kiểm tra

**Bài 1 – Tọa độ.** Trong `ℝ²`, cho `B=((1,1),(1,-1))` và `v=(4,2)`. Tìm `[v]_B` bằng cách giải hệ tuyến tính.

**Bài 2 – Ma trận chuyển.** Với cơ sở B ở Bài 1 và cơ sở chuẩn E, lập `P_{E←B}`, tính nghịch đảo và kiểm tra kết quả tọa độ.

**Bài 3 – Đổi cơ sở ánh xạ.** Cho `T(x,y)=(x+y,2y)`, có ma trận chuẩn `A=[[1,1],[0,2]]`. Đổi sang cơ sở B=`((1,0),(1,1))` cho cả miền và đối miền. Tính `P⁻¹AP`.

**Bài 4 – Kiểm tra trực tiếp.** Với bài 3, tính `T(b₁)` và `T(b₂)`, viết mỗi ảnh theo B và xác nhận hai tọa độ tạo thành các cột của ma trận mới.

**Bài 5 – Hai cơ sở khác nhau.** Cho ánh xạ `T(x,y)=(x+y,2y)`, cơ sở miền `B=((1,1),(1,0))` và cơ sở đối miền `C=((1,0),(1,1))`. Lập `P_V`, `P_W` và tính `[T]_{C←B}`.

**Bài 6 – Bất biến.** Chứng minh định thức và vết của hai ma trận đồng dạng bằng nhau. Vì sao kết luận này không tự động áp dụng cho ma trận được biến đổi bởi hai ma trận chuyển khác nhau ở hai phía?

**Bài 7 – Chéo hóa.** Cho ma trận `A=[[1,1],[0,2]]`. Tìm các trị riêng và vectơ riêng độc lập, lập P và kiểm tra `P⁻¹AP` là ma trận chéo.

**Bài 8 – Nhận diện sai lầm.** Một người lập ma trận P bằng cách đặt tọa độ các vectơ cơ sở cũ theo cơ sở mới làm cột, sau đó dùng `P⁻¹AP`. Hãy giải thích họ đã đảo chiều nào và cách sửa.

**Bài 9 – Công thức tổng quát.** Cho A là ma trận m×n, `P_V` là n×n và `P_W` là m×m. Kiểm tra kích thước của tích `P_W⁻¹ A P_V` và giải thích vì sao ma trận mới vẫn có kích thước m×n.

**Bài tập tổng hợp:** Một hệ thống tuyến tính nhận đầu vào trong `ℝ³` và trả đầu ra trong `ℝ²`. Ma trận theo cơ sở chuẩn là:

\[
A=\begin{bmatrix}1&1&0\\0&1&1\end{bmatrix}.
\]

Chọn cơ sở mới của miền:

\[
B=((1,0,0),(1,1,0),(0,1,1)),
\]

và cơ sở mới của đối miền:

\[
C=((1,0),(1,1)).
\]

Hãy (a) lập `P_V` và `P_W`; (b) kiểm tra cả hai ma trận khả nghịch; (c) tính `A_mới=P_W⁻¹AP_V`; (d) kiểm tra từng cột bằng cách áp dụng ánh xạ lên vectơ cơ sở mới; (e) giải thích vì sao kết quả là ma trận biểu diễn của cùng ánh xạ, dù các phần tử đã thay đổi.

Đổi cơ sở thay đổi tọa độ của vectơ và ma trận biểu diễn phép biến đổi, nhưng không thay đổi ánh xạ tuyến tính. Ma trận chuyển được lập từ tọa độ của các vectơ cơ sở mới theo cơ sở cũ. Với ánh xạ giữa hai không gian, công thức tổng quát là `P_W⁻¹A_cũP_V`; với toán tử trên cùng một không gian và dùng cùng cơ sở ở hai phía, ta thu được phép đồng dạng `P⁻¹AP`. Phân biệt rõ hai ma trận chuyển và chiều đổi tọa độ là chìa khóa để tránh đảo thứ tự phép nhân.
