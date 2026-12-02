# Ánh xạ tuyến tính và các tính chất bảo toàn

Cộng hai tín hiệu rồi lọc có cho cùng kết quả với lọc từng tín hiệu rồi cộng không? Một phép biến đổi tọa độ có giữ được mọi tổ hợp của các vectơ cơ sở không? Khi một phép chiếu làm mất một hướng, thông tin nào còn có thể khôi phục?

**Ánh xạ tuyến tính** là mô hình cho những phép biến đổi bảo toàn phép cộng và nhân vô hướng. Hai điều kiện đó kéo theo nhiều tính chất về tổ hợp tuyến tính, không gian con, nhân và ảnh. Tuy nhiên, tuyến tính không đồng nghĩa bảo toàn độ dài, góc hoặc khả năng khôi phục: những tính chất ấy cần điều kiện bổ sung.

## 1. Định nghĩa ánh xạ tuyến tính

Cho V và W là hai không gian vectơ trên cùng trường \(\mathbb F\). Một ánh xạ:

\[
T:V\longrightarrow W
\]

là **tuyến tính** nếu với mọi \(u,v\in V\), \(a\in\mathbb F\):

\[
\boxed{T(u+v)=T(u)+T(v)}
\]

và:

\[
\boxed{T(av)=aT(v).}
\]

Hai điều kiện thường được gộp thành:

\[
\boxed{T(au+bv)=aT(u)+bT(v)}
\]

với mọi \(a,b\in\mathbb F\), \(u,v\in V\). Dạng gộp tương đương định nghĩa: một chiều dùng phân phối, chiều kia chọn các hệ số 0 hoặc 1 thích hợp.

Phép cộng trong đầu vào thuộc V; phép cộng ở đầu ra thuộc W. Chúng không nhất thiết là cùng một phép toán trên cùng kiểu đối tượng. Chẳng hạn, đạo hàm cộng hai đa thức trong miền xác định và trả về tổng các đa thức đạo hàm trong không gian đầu ra.

### 1.1. Trường vô hướng phải thống nhất

Tính tuyến tính được xét đối với một trường cụ thể. Một phép biến đổi có thể tuyến tính trên \(\mathbb R\) nhưng không tuyến tính trên \(\mathbb C\).

Ví dụ, liên hợp phức \(T(z)=\overline z\) bảo toàn cộng và nhân với số thực. Nhưng:

\[
T(i\cdot1)=-i\ne i=iT(1),
\]

nên nó không tuyến tính khi các vô hướng được phép là số phức. Không nên bỏ trường ra khỏi những phát biểu mà lựa chọn vô hướng có ảnh hưởng.

## 2. Tuyến tính bảo toàn tổ hợp tuyến tính

Từ định nghĩa, dùng quy nạp theo số hạng cho:

\[
\boxed{
T\left(\sum_{i=1}^{k}a_iv_i\right)
=\sum_{i=1}^{k}a_iT(v_i).
}
\]

Đây là nguyên lý chồng chất: tác động lên một tổ hợp được xác định bằng cùng các hệ số trên ảnh của các thành phần.

Ví dụ, nếu biết:

\[
T(u)=(1,2),\qquad T(v)=(3,-1),
\]

thì:

\[
T(2u-3v)=2(1,2)-3(3,-1)=(-7,7).
\]

Không cần tính lại T từ đầu trên \(2u-3v\) nếu các dữ kiện về ảnh và giả thiết tuyến tính đã được cho.

Ngược lại, chỉ biết ảnh của vài vectơ không đủ kết luận một hàm tùy ý tuyến tính. Công thức bảo toàn phải đúng với mọi đầu vào và mọi hệ số được phép.

## 3. Những hệ quả trực tiếp

### 3.1. Vectơ không phải được gửi về vectơ không

Vì \(0_V=0_{\mathbb F}v\):

\[
T(0_V)=T(0_{\mathbb F}v)
=0_{\mathbb F}T(v)=0_W.
\]

Do đó:

\[
\boxed{T(0_V)=0_W.}
\]

Đây là phép thử nhanh để bác bỏ tuyến tính: nếu đầu vào 0 cho đầu ra khác 0, ánh xạ không tuyến tính.

Nhưng nó chỉ là điều kiện cần. Hàm \(T(x)=x^2\) có \(T(0)=0\) nhưng:

\[
T(1+1)=4\ne2=T(1)+T(1),
\]

nên không tuyến tính.

### 3.2. Vectơ đối và hiệu được bảo toàn

\[
T(-v)=T((-1)v)=-T(v),
\]

\[
\boxed{T(u-v)=T(u)-T(v).}
\]

Nếu hai đầu vào chỉ khác một vectơ h, hai đầu ra khác nhau đúng bằng T(h). Tính chất này làm rõ vai trò những hướng bị biến đổi thành 0.

### 3.3. Quan hệ tuyến tính được bảo toàn

Nếu:

\[
a_1v_1+\cdots+a_kv_k=0_V,
\]

thì:

\[
a_1T(v_1)+\cdots+a_kT(v_k)=0_W.
\]

Một quan hệ phụ thuộc giữa các đầu vào vì vậy vẫn là một quan hệ với cùng hệ số ở đầu ra. Ánh xạ tuyến tính không thể biến một hệ phụ thuộc thành một hệ độc lập.

Ngược lại, một hệ đầu vào độc lập có thể trở thành phụ thuộc nếu T làm mất một phần thông tin.

## 4. Các ví dụ và phản ví dụ cơ bản

| Ánh xạ trên vectơ thực | Tuyến tính? | Lý do chính |
|---|---|---|
| \(T(x,y)=(2x+y,x-y)\) | Có | Mỗi đầu ra là tổ hợp tuyến tính các tọa độ |
| \(P(x,y)=(x,0)\) | Có | Phép chiếu bảo toàn cộng và nhân vô hướng |
| \(T(v)=0_W\) | Có | Mọi đầu ra bằng vectơ không nên bảo toàn hai phép toán |
| \(T(v)=v\) trên cùng không gian | Có | Phép đồng nhất giữ nguyên các phép toán |
| \(F(x,y)=(x+1,y)\) | Không | \(F(0,0)=(1,0)\) |
| \(F(x,y)=(x^2,y)\) | Không | Bình phương không bảo toàn cộng |
| \(F(x)=\max(0,x)\) | Không | Không bảo toàn nhân với vô hướng âm |

Ở hàng ánh xạ không, câu “thỏa cả hai đồng nhất thức” có nghĩa đầu ra của mọi v là vectơ không, nên cả hai phía của mỗi điều kiện đều bằng \(0_W\).

Ví dụ, với phép cắt âm \(F(x)=\max(0,x)\):

\[
F(-1)=0\ne-1=-F(1).
\]

Dù nó có thể được mô tả tuyến tính trên từng miền nhỏ, nó không tuyến tính trên toàn \(\mathbb R\). Tuyến tính từng đoạn và tuyến tính toàn cục là hai khái niệm khác nhau.

### 4.1. Ánh xạ affine

Một phép biến đổi dạng:

\[
F(v)=Av+b
\]

được gọi là affine khi phần \(v\mapsto Av\) tuyến tính. Nếu b khác vectơ không, F không tuyến tính vì \(F(0)=b\ne0\).

Affine vẫn gửi đường thẳng thành đường thẳng hoặc một điểm và giữ các tổ hợp có tổng hệ số bằng 1, nhưng không giữ mọi tổ hợp tuyến tính. Trong một số hệ thống phần mềm, tên gọi “lớp tuyến tính” có thể được dùng cho công thức có thêm b; khi lập luận toán học cần phân biệt phần tuyến tính và phần tịnh tiến.

## 5. Ví dụ không chỉ là biến đổi cột tọa độ

### 5.1. Đạo hàm đa thức

Cho \(P_3\) là không gian đa thức thực bậc không vượt 3, có cả đa thức không. Phép đạo hàm:

\[
D:P_3\longrightarrow P_2,
\qquad D(p)=p'
\]

là tuyến tính vì:

\[
(ap+bq)'=ap'+bq'.
\]

Với \(p(t)=a_0+a_1t+a_2t^2+a_3t^3\):

\[
D(p)=a_1+2a_2t+3a_3t^2.
\]

Các đa thức hằng khác nhau cùng có đạo hàm 0. Vì vậy phép biến đổi tuyến tính này không một-một.

### 5.2. Đánh giá đa thức tại một điểm cố định

Với c cố định:

\[
E_c:P_2\longrightarrow\mathbb R,
\qquad E_c(p)=p(c)
\]

là tuyến tính, vì:

\[
E_c(ap+bq)=ap(c)+bq(c).
\]

Miền và đối miền không cùng kiểu đối tượng: đầu vào là đa thức, đầu ra là số. Điều này vẫn phù hợp định nghĩa.

### 5.3. Kỳ vọng trên các biến khả tích

Trong cùng một không gian xác suất, phép lấy kỳ vọng gửi biến ngẫu nhiên khả tích về số thực và thỏa:

\[
\mathbb E[aX+bY]=a\mathbb E[X]+b\mathbb E[Y].
\]

Đó cũng là một phép toán tuyến tính trên không gian các biến khả tích. Không cần X và Y độc lập để có tính tuyến tính này.

Các ví dụ cho thấy cấu trúc được bảo toàn là cộng và nhân vô hướng; không có yêu cầu đầu vào phải là mũi tên hình học hoặc đầu ra có cùng số tọa độ.

## 6. Giá trị trên một cơ sở xác định toàn bộ ánh xạ

Cho \(B=(b_1,\ldots,b_n)\) là cơ sở của V. Mọi v có biểu diễn duy nhất:

\[
v=c_1b_1+\cdots+c_nb_n.
\]

Nếu T tuyến tính:

\[
\boxed{T(v)=c_1T(b_1)+\cdots+c_nT(b_n).}
\]

Vì vậy, biết ảnh của từng vectơ cơ sở là đủ để biết ảnh của mọi vectơ.

Chiều ngược lại cũng đúng: chọn tùy ý \(w_1,\ldots,w_n\in W\), công thức:

\[
T\left(\sum_ic_ib_i\right)=\sum_ic_iw_i
\]

xác định một ánh xạ tuyến tính duy nhất với \(T(b_i)=w_i\). Tính duy nhất của tọa độ bảo đảm công thức không phụ thuộc hai cách biểu diễn khác nhau của cùng v.

Nếu hệ đầu vào không phải cơ sở mà có phụ thuộc, không thể gán ảnh hoàn toàn tùy ý. Chẳng hạn, nếu \(v_3=v_1+v_2\), mọi ánh xạ tuyến tính phải có:

\[
T(v_3)=T(v_1)+T(v_2).
\]

Một bảng ảnh vi phạm quan hệ đó không thể được mở rộng thành một ánh xạ tuyến tính trên không gian chứa các vectơ ấy.

## 7. Biểu diễn bằng ma trận theo hai cơ sở

Giả sử V hữu hạn chiều n với cơ sở B và W hữu hạn chiều m với cơ sở C. Ma trận của T theo hai cơ sở có các cột:

\[
\boxed{A=\begin{pmatrix}|&&|\\[T(b_1)]_C&\cdots&[T(b_n)]_C\\|&&|\end{pmatrix}.}
\]

Nó có kích thước \(m\times n\) và thỏa:

\[
\boxed{[T(v)]_C=A[v]_B.}
\]

Đây là công thức tọa độ của tính chất xác định bởi cơ sở. Số cột theo số vectơ cơ sở miền xác định; số hàng theo số tọa độ đầu ra.

Ví dụ, theo các cơ sở chuẩn:

\[
T:\mathbb R^3\longrightarrow\mathbb R^2,
\qquad T(x,y,z)=(x+z,y+z)
\]

có ma trận:

\[
A=\begin{pmatrix}1&0&1\\0&1&1\end{pmatrix}.
\]

Ba cột lần lượt là ảnh của \(e_1,e_2,e_3\). Với \(v=(2,3,4)\):

\[
Av=\begin{pmatrix}6\\7\end{pmatrix}.
\]

Cùng ánh xạ T có thể có các ma trận khác nhau khi đổi cơ sở. Ma trận là một biểu diễn của ánh xạ, không phải một đối tượng không phụ thuộc hệ tọa độ trong mọi hoàn cảnh.

## 8. Nhân và ảnh: phần bị mất, phần có thể đạt tới

**Nhân** của T là:

\[
\boxed{\ker T=\{v\in V:T(v)=0_W\}.}
\]

**Ảnh** của T là:

\[
\boxed{\operatorname{im}T=\{T(v):v\in V\}\subseteq W.}
\]

Nhân chứa những hướng đầu vào bị biến đổi thành 0. Ảnh chứa toàn bộ đầu ra mà T có thể tạo, có thể nhỏ hơn đối miền W.

Cả hai đều là không gian con:

- \(T(0)=0\), và nếu u, v thuộc nhân thì \(T(au+bv)=0\).
- Ảnh chứa 0; nếu \(w_1=T(u)\), \(w_2=T(v)\), thì \(aw_1+bw_2=T(au+bv)\) cũng thuộc ảnh.

Phân biệt ảnh và đối miền: một hàm \(T:\mathbb R^2\to\mathbb R^2\) chiếu lên trục hoành vẫn có đối miền là cả mặt phẳng theo khai báo, nhưng ảnh chỉ là trục hoành.

### 8.1. Ví dụ tính nhân và ảnh

Với \(T(x,y,z)=(x+z,y+z)\), điều kiện thuộc nhân là:

\[
x+z=0,\qquad y+z=0.
\]

Đặt z bằng t:

\[
\ker T=\{t(-1,-1,1):t\in\mathbb R\}.
\]

Mọi \((a,b)\in\mathbb R^2\) đều bằng \(T(a,b,0)\), nên:

\[
\operatorname{im}T=\mathbb R^2.
\]

Phép biến đổi đạt được mọi đầu ra nhưng mất một hướng đầu vào.

## 9. Khi nào ánh xạ tuyến tính giữ được khả năng phân biệt?

Ta có:

\[
T(u)=T(v)
\iff T(u-v)=0
\iff u-v\in\ker T.
\]

Do đó:

\[
\boxed{T\text{ đơn ánh}\iff\ker T=\{0_V\}.}
\]

Nếu nhân có một vectơ h khác 0, u và \(u+h\) luôn cho cùng đầu ra. Nếu nhân chỉ có 0, hai đầu vào cùng ảnh buộc phải bằng nhau.

Tương tự:

\[
\boxed{T\text{ toàn ánh lên W}\iff\operatorname{im}T=W.}
\]

Đơn ánh và toàn ánh trả lời hai câu hỏi khác nhau: có gộp đầu vào không, và có bỏ sót giá trị trong đối miền không?

### 9.1. Tập các đầu vào cho cùng một kết quả

Nếu \(w=T(v_0)\), mọi nghiệm của \(T(v)=w\) có dạng:

\[
\boxed{v=v_0+h,\qquad h\in\ker T.}
\]

Thật vậy, \(T(v_0+h)=w\), và mọi v cùng ảnh đều có \(v-v_0\) thuộc nhân.

Với ví dụ \(T(x,y,z)=(x+z,y+z)\), các đầu vào tạo \((a,b)\) là:

\[
(a,b,0)+t(-1,-1,1).
\]

Biết đầu ra xác định một đường các đầu vào khả dĩ, không xác định duy nhất một vectơ. Mất mát tuyến tính được mô tả chính xác bằng nhân của ánh xạ.

## 10. Bảo toàn hệ sinh, không gian con và độc lập

### 10.1. Ảnh của một không gian sinh

Với một hệ vectơ \(v_1,\ldots,v_k\):

\[
\boxed{
T(\operatorname{span}(v_1,\ldots,v_k))
=\operatorname{span}(T(v_1),\ldots,T(v_k)).
}
\]

Một chiều dùng việc ảnh của tổ hợp là tổ hợp các ảnh. Chiều còn lại dùng việc mọi tổ hợp các ảnh đều là ảnh của tổ hợp đầu vào tương ứng.

Nếu B là cơ sở của V, các ảnh của B luôn sinh \(\operatorname{im}T\), nhưng có thể phụ thuộc. Chúng chỉ là cơ sở của ảnh nếu không bị gộp theo một quan hệ không tầm thường.

### 10.2. Ảnh và nghịch ảnh của không gian con

Nếu U là không gian con của V, T(U) là không gian con của W.

Nếu S là không gian con của W, nghịch ảnh:

\[
T^{-1}(S)=\{v:T(v)\in S\}
\]

là không gian con của V. Nó chứa 0, và nếu \(T(u),T(v)\in S\), thì \(T(au+bv)=aT(u)+bT(v)\in S\).

Không cần T có hàm ngược để dùng ký hiệu nghịch ảnh của một tập. Tập nghiệm của \(T(v)=w\) với w khác 0 thường là một tập tịnh tiến của nhân, không phải không gian con chứa gốc.

### 10.3. Độc lập được bảo toàn khi T đơn ánh

Nếu T đơn ánh và \(v_1,\ldots,v_k\) độc lập, giả sử:

\[
\sum_i a_iT(v_i)=0.
\]

Khi đó \(T(\sum_i a_iv_i)=0\). Nhân chỉ có 0, nên \(\sum_i a_iv_i=0\); độc lập đầu vào buộc mọi hệ số bằng 0. Các ảnh độc lập.

Nếu T không đơn ánh, kết luận không đúng cho mọi hệ. Phép chiếu \(P(x,y)=(x,0)\) gửi hai vectơ độc lập \((1,0),(0,1)\) thành \((1,0),(0,0)\), một hệ phụ thuộc.

## 11. Hạng và số khuyết

Khi V hữu hạn chiều, đặt:

\[
\operatorname{rank}T=\dim(\operatorname{im}T),
\qquad
\operatorname{nullity}T=\dim(\ker T).
\]

Định lý hạng–số khuyết phát biểu:

\[
\boxed{\dim V=\operatorname{rank}T+\operatorname{nullity}T.}
\]

### 11.1. Chứng minh từ một cơ sở của nhân

Chọn cơ sở \(k_1,\ldots,k_s\) của nhân rồi mở rộng thành cơ sở V:

\[
k_1,\ldots,k_s,u_1,\ldots,u_r.
\]

Vì mọi \(T(k_i)=0\), ảnh của V được sinh bởi \(T(u_1),\ldots,T(u_r)\).

Nếu \(\sum_j a_jT(u_j)=0\), thì \(\sum_j a_ju_j\) thuộc nhân, nên viết được theo các k. Chuyển về cùng một vế tạo quan hệ giữa các vectơ của cơ sở V, buộc mọi \(a_j=0\). Vì vậy các \(T(u_j)\) độc lập và là cơ sở ảnh.

Ta có số chiều nhân bằng s, số chiều ảnh bằng r, còn số chiều V bằng \(s+r\). Định lý được chứng minh.

Với ví dụ \(T:\mathbb R^3\to\mathbb R^2\), nhân có chiều 1, ảnh có chiều 2, và \(3=1+2\).

### 11.2. Hệ quả về số chiều

Nếu \(\dim V=n\), \(\dim W=m\), cả hai hữu hạn:

- T đơn ánh thì hạng bằng n, nên \(n\le m\).
- T toàn ánh thì hạng bằng m, nên \(m\le n\).
- Nếu \(n=m\), T đơn ánh khi và chỉ khi toàn ánh, khi và chỉ khi song ánh.

Một ánh xạ tuyến tính từ không gian nhiều chiều hơn sang không gian ít chiều hơn không thể giữ khác biệt của mọi đầu vào. Nhưng một ánh xạ theo chiều ngược lại có thể không đạt mọi điểm trong đối miền.

Điều kiện hữu hạn chiều và cùng số chiều là phần thiết yếu của kết luận đơn ánh tương đương toàn ánh; không nên bỏ chúng khỏi phát biểu.

## 12. Tuyến tính không bảo toàn mọi tính chất hình học

Một phép tuyến tính có thể kéo dài, co lại, nghiêng, phản xạ hoặc chiếu mất hướng. Nó bảo toàn các quan hệ tổ hợp, nhưng không tự bảo toàn:

- Độ dài vectơ.
- Khoảng cách giữa hai vectơ.
- Góc và vuông góc.
- Diện tích hoặc thể tích.

Ví dụ, \(T(v)=2v\) tuyến tính và song ánh trên \(\mathbb R^n\), nhưng nhân mọi độ dài lên 2. Phép chiếu \(P(x,y)=(x,0)\) tuyến tính nhưng có thể gửi một vectơ khác 0 thành 0.

Trên một đường thẳng \(v_0+tu\):

\[
T(v_0+tu)=T(v_0)+tT(u).
\]

Nếu \(T(u)\ne0\), ảnh là một đường thẳng. Nếu \(T(u)=0\), cả đường bị gộp thành một điểm. Do đó câu nói “tuyến tính giữ đường thẳng” cần cho phép trường hợp suy biến thành điểm.

Những phép biến đổi trực giao trên không gian Euclid là một lớp đặc biệt có bảo toàn tích trong và độ dài. Chúng không đại diện mọi ánh xạ tuyến tính.

## 13. Ghép các ánh xạ tuyến tính

Nếu \(T:V\to W\), \(S:W\to U\) đều tuyến tính, phép hợp \(S\circ T\) tuyến tính:

\[
\begin{aligned}
(S\circ T)(au+bv)
&=S(aT(u)+bT(v))\\
&=aS(T(u))+bS(T(v)).
\end{aligned}
\]

Theo các cơ sở tương thích, ma trận hợp là tích ma trận của S với ma trận của T, theo đúng thứ tự áp dụng T trước rồi S.

Nếu T song ánh, hàm ngược \(T^{-1}\) cũng tuyến tính. Viết \(w_1=T(v_1)\), \(w_2=T(v_2)\), ta có:

\[
T(av_1+bv_2)=aw_1+bw_2.
\]

Lấy nghịch đảo cho \(T^{-1}(aw_1+bw_2)=aT^{-1}(w_1)+bT^{-1}(w_2)\).

Nếu T và S có cùng miền và cùng đối miền, ánh xạ tổng \((T+S)(v)=T(v)+S(v)\) cùng các bội vô hướng cũng tuyến tính. Nhưng một tích hai vectơ đầu ra có thể chưa được định nghĩa, và phép nhân các giá trị hàm nói chung không bảo toàn tuyến tính.

Lắp nhiều bước tuyến tính nối tiếp vẫn cho một bước tuyến tính. Thêm một phép phi tuyến như bình phương hoặc cắt âm có thể làm toàn quy trình không còn tuyến tính.

## 14. Kiểm tra một phép biến đổi trong bài toán máy tính

Có thể kiểm tra theo trình tự:

1. **Nêu miền, đối miền và trường:** các phép cộng và vô hướng có nghĩa ở cả hai phía không?
2. **Thử đầu vào 0:** nếu đầu ra khác 0 thì bác bỏ ngay.
3. **Chứng minh với đầu vào tổng quát:** khai triển \(T(au+bv)\) và so với \(aT(u)+bT(v)\).
4. **Nếu biết một cơ sở:** xác định ảnh cơ sở và kiểm tra các ràng buộc giữa dữ kiện.
5. **Nếu cần khôi phục:** tính nhân để xem có gộp đầu vào không.
6. **Nếu cần đạt một đầu ra:** kiểm tra đầu ra thuộc ảnh hoặc giải hệ tương ứng.
7. **Khi dùng ma trận:** ghi cơ sở và quy ước vectơ cột hoặc hàng.

Một vài thử nghiệm số thành công không chứng minh tính tuyến tính trên một không gian vô hạn. Một phản ví dụ lại đủ bác bỏ một đồng nhất thức có lượng từ “với mọi”.

Trong tính toán số dấu phẩy động, làm tròn có thể khiến hai biểu thức toán học tương đương cho kết quả máy hơi khác nhau. Cần phân biệt mô hình tuyến tính chính xác với cách hiện thực gần đúng; các phép cắt ngưỡng, làm tròn hoặc bão hòa trong thuật toán cũng có thể là những bước phi tuyến thực sự.

## 15. Các lỗi thường gặp

| Lỗi | Vấn đề | Cách sửa |
|---|---|---|
| Chỉ kiểm tra \(T(0)=0\) rồi kết luận tuyến tính | Điều kiện cần chưa đủ | Kiểm tra bảo toàn mọi tổ hợp tuyến tính |
| Coi \(Av+b\) luôn tuyến tính | Nếu b khác 0, gốc bị dịch | Phân biệt affine và tuyến tính |
| Coi ảnh của một cơ sở luôn là cơ sở đối miền | Có thể phụ thuộc hoặc chưa sinh toàn đối miền | Xét đơn ánh và toàn ánh riêng |
| Coi tuyến tính luôn giữ độ dài | Phép nhân 2 và phép chiếu là phản ví dụ | Nêu điều kiện hình học bổ sung |
| Coi một quan hệ độc lập luôn được giữ | Các hướng trong nhân có thể bị mất | Dùng giả thiết đơn ánh khi cần |
| Nhầm ảnh với đối miền | Hàm có thể không toàn ánh | Tính tập những đầu ra thực sự đạt được |
| Coi ký hiệu nghịch ảnh yêu cầu hàm ngược | Nghịch ảnh một tập luôn được định nghĩa | Phân biệt \(T^{-1}(S)\) với một hàm nghịch đảo |
| Dùng ma trận mà không nêu cơ sở | Tọa độ đầu vào và đầu ra có thể khác | Viết \([T(v)]_C=A[v]_B\) |
| Bỏ trường vô hướng | Một phép có thể chỉ tuyến tính trên trường nhỏ hơn | Kiểm tra hệ số được phép |
| Dùng đơn ánh tương đương toàn ánh không có điều kiện | Có thể khác số chiều hoặc vô hạn chiều | Giữ giả thiết hữu hạn và cùng số chiều |

## 16. Bài tập tự kiểm tra

### Bài 1: Kiểm tra tuyến tính

Xét \(T(x,y)=(3x-y,2y)\). Hãy viết ma trận và xác định tính tuyến tính.

**Lời giải:**

\[
A=\begin{pmatrix}3&-1\\0&2\end{pmatrix}.
\]

Các tọa độ đầu ra là tổ hợp tuyến tính, nên \(T(au+bv)=aT(u)+bT(v)\). T là tuyến tính.

### Bài 2: Điều kiện tại gốc

Hàm \(F(x,y)=(x,y+2)\) có tuyến tính không? Hàm \(G(x)=x^2\) có vượt qua phép thử gốc không và có tuyến tính không?

**Lời giải:** F không tuyến tính vì \(F(0,0)=(0,2)\). G có \(G(0)=0\) nhưng không bảo toàn cộng, nên cũng không tuyến tính.

### Bài 3: Nhân và ảnh

Với \(P:\mathbb R^2\to\mathbb R^2\), \(P(x,y)=(x,0)\), tìm nhân, ảnh và tính đơn ánh/toàn ánh.

**Lời giải:** Nhân là trục tung, ảnh là trục hoành. P không đơn ánh và không toàn ánh lên \(\mathbb R^2\).

### Bài 4: Dữ kiện trên hệ phụ thuộc

Cho \(v_3=v_1+v_2\), \(T(v_1)=1\), \(T(v_2)=2\), và yêu cầu \(T(v_3)=5\), với đối miền \(\mathbb R\). Có ánh xạ tuyến tính thỏa cả ba không?

**Lời giải:** Không. Tuyến tính buộc \(T(v_3)=1+2=3\), trái yêu cầu 5.

### Bài 5: Hạng–số khuyết

Một ánh xạ tuyến tính có miền 7 chiều, nhân 3 chiều. Ảnh có số chiều bao nhiêu? Nó có thể toàn ánh lên một không gian 5 chiều không?

**Lời giải:** Hạng bằng \(7-3=4\). Nó không thể toàn ánh lên không gian 5 chiều vì ảnh chỉ có chiều 4.

### Bài 6: Phép đạo hàm

Với \(D:P_3\to P_2\), \(D(p)=p'\), nhân gồm những đa thức nào? D có toàn ánh không?

**Lời giải:** Nhân là các đa thức hằng, có chiều 1. Mọi đa thức \(a+bt+ct^2\) là đạo hàm của \(at+(b/2)t^2+(c/3)t^3\), nên D toàn ánh lên \(P_2\). Hạng bằng 3 và \(4=1+3\), phù hợp định lý.

## 17. Các điểm cần ghi nhớ

Ánh xạ tuyến tính bảo toàn cộng và nhân vô hướng, do đó bảo toàn mọi tổ hợp tuyến tính, vectơ không và các quan hệ phụ thuộc. Ảnh của không gian sinh là không gian sinh của các ảnh; ảnh và nghịch ảnh của các không gian con vẫn có cấu trúc không gian con.

Nhân mô tả những hướng bị mất, ảnh mô tả các đầu ra đạt được. Ánh xạ đơn ánh đúng khi nhân chỉ có vectơ không; trong miền hữu hạn chiều, số chiều miền bằng hạng cộng số khuyết.

Giá trị trên một cơ sở xác định toàn bộ ánh xạ và tạo các cột của ma trận biểu diễn. Tính tuyến tính không tự bảo toàn độ dài, góc hoặc khả năng khôi phục, nên mỗi kết luận thêm cần được nối với đúng điều kiện của mô hình.