# Cấu trúc tích và cách kết hợp các mô hình đại số

Một trạng thái thường có nhiều thành phần: tổng và số lượng, vị trí và hướng, hoặc nhiều bộ đếm cùng mô tả một tập dữ liệu. Nếu mỗi thành phần đã có một mô hình đại số, ta có thể hỏi liệu có cách kết hợp chúng thành một mô hình chung mà các luật vẫn đúng hay không.

Cấu trúc tích trả lời câu hỏi ấy bằng cách đặt các phần tử vào một bộ và thực hiện phép toán theo từng tọa độ. Tuy nhiên, cách xây dựng này chỉ mô tả đúng những phép kết hợp thật sự độc lập theo tọa độ. Khi có ràng buộc hoặc tương tác giữa các thành phần, cần kiểm tra thêm thay vì mặc nhiên dùng tích trực tiếp.

## 1. Từ tích Descartes đến cấu trúc tích

Với hai tập $A,B$, tích Descartes là

$$
A\times B=\{(a,b)\mid a\in A,\ b\in B\}.
$$

Hai cặp bằng nhau khi và chỉ khi từng tọa độ bằng nhau:

$$
(a,b)=(a',b')\quad\Longleftrightarrow\quad a=a'\text{ và }b=b'.
$$

Tích khác hợp: phần tử của $A\times B$ là một cặp, không phải một phần tử tùy chọn từ $A$ hoặc $B$.

Nếu $A,B$ hữu hạn thì

$$
|A\times B|=|A|\,|B|.
$$

Để có một cấu trúc đại số trên tích, cần định nghĩa thêm các phép toán. Bản thân việc đặt hai giá trị vào một cặp chưa quyết định cách cộng, nhân hay gộp chúng.

## 2. Phép toán theo từng tọa độ

Giả sử $A$ có phép toán $\star_A$ và $B$ có phép toán $\star_B$. Ta định nghĩa trên $A\times B$:

$$
\boxed{
(a,b)\star(a',b')
=(a\star_A a',\ b\star_B b').
}
$$

Tọa độ thứ nhất chỉ kết hợp hai thành phần thuộc $A$; tọa độ thứ hai chỉ kết hợp hai thành phần thuộc $B$.

Ví dụ, kết hợp phép cộng số nguyên với phép nối chuỗi:

$$
(n,s)\star(m,t)=(n+m,st).
$$

Khi đó

$$
(3,\texttt{"ab"})\star(5,\texttt{"c"})
=(8,\texttt{"abc"}).
$$

Hai phép toán thành phần không cần có cùng tên hay cùng ý nghĩa. Chúng cần phù hợp với kiểu cấu trúc đang xây dựng. Ở đây cả hai đều là phép toán của monoid.

Nếu cấu trúc có nhiều phép toán, như cộng và nhân trong một vành, thì từng phép toán phải được định nghĩa theo tọa độ với đúng phép toán tương ứng.

## 3. Tích các nửa nhóm và monoid

### 3.1. Tính đóng

Nếu $\star_A:A\times A\to A$ và $\star_B:B\times B\to B$, kết quả

$$
(a\star_A a',b\star_B b')
$$

vẫn thuộc $A\times B$. Vì vậy phép toán tích là một phép toán đóng.

### 3.2. Tính kết hợp

Giả sử cả hai phép toán thành phần kết hợp. Với ba phần tử $(a,b),(a',b'),(a'',b'')$, ta có

$$
\begin{aligned}
\big((a,b)\star(a',b')\big)\star(a'',b'')
&=((a\star_A a')\star_A a'',\ (b\star_B b')\star_B b'')\\
&=(a\star_A(a'\star_A a''),\ b\star_B(b'\star_B b''))\\
&=(a,b)\star\big((a',b')\star(a'',b'')\big).
\end{aligned}
$$

Vậy tích của hai nửa nhóm là một nửa nhóm.

Đây là một mẫu chứng minh thường dùng: hai bộ bằng nhau nếu mọi tọa độ tương ứng bằng nhau, nên một luật đại số trên tích được chứng minh bằng luật trên từng thành phần.

### 3.3. Phần tử đơn vị

Nếu $e_A,e_B$ là các đơn vị hai phía, thì

$$
e=(e_A,e_B)
$$

là đơn vị của phép toán tích:

$$
(e_A,e_B)\star(a,b)=(a,b)=(a,b)\star(e_A,e_B).
$$

Do đó tích của hai monoid là một monoid.

Với ví dụ cộng và nối chuỗi, đơn vị là

$$
(0,\varepsilon),
$$

trong đó $\varepsilon$ là chuỗi rỗng.

### 3.4. Giao hoán không tự xuất hiện

Nếu cả hai phép toán thành phần giao hoán, phép toán tích cũng giao hoán. Nhưng nếu một thành phần không giao hoán, toàn bộ tích nói chung cũng không giao hoán.

Ví dụ:

$$
(1,\texttt{"a"})\star(2,\texttt{"b"})=(3,\texttt{"ab"}),
$$

$$
(2,\texttt{"b"})\star(1,\texttt{"a"})=(3,\texttt{"ba"}).
$$

Tọa độ số bằng nhau không làm hai cặp bằng nhau khi tọa độ chuỗi khác nhau.

## 4. Tích các nhóm

Nếu $G,H$ là nhóm, ta dùng phép toán theo tọa độ như trên. Đơn vị là $(e_G,e_H)$ và nghịch đảo là

$$
\boxed{(g,h)^{-1}=(g^{-1},h^{-1}).}
$$

Thật vậy,

$$
(g,h)(g^{-1},h^{-1})=(e_G,e_H),
$$

và đẳng thức tương tự đúng ở phía còn lại.

Vì vậy $G\times H$ là một nhóm, gọi là **tích trực tiếp** của hai nhóm. Nếu cả hai nhóm giao hoán thì tích cũng giao hoán.

### 4.1. Ví dụ: hai đồng hồ độc lập

Xét các nhóm cộng $\mathbb Z/2\mathbb Z$ và $\mathbb Z/3\mathbb Z$. Một trạng thái là cặp

$$
(a,b),\qquad a\in\{0,1\},\ b\in\{0,1,2\}.
$$

Cộng trạng thái theo từng môđun:

$$
(a,b)+(c,d)=((a+c)\bmod2,\ (b+d)\bmod3).
$$

Ví dụ:

$$
(1,2)+(1,2)=(0,1).
$$

Hai tọa độ có quy tắc quay vòng riêng. Tích mô hình hóa trạng thái đồng thời của cả hai.

### 4.2. Cùng số phần tử chưa đủ để cùng cấu trúc

Nhóm $\mathbb Z/4\mathbb Z$ và nhóm

$$
(\mathbb Z/2\mathbb Z)\times(\mathbb Z/2\mathbb Z)
$$

đều có $4$ phần tử, nhưng không đẳng cấu.

Trong nhóm tích, mọi phần tử $x$ đều thỏa $x+x=0$. Trong $\mathbb Z/4\mathbb Z$, phần tử $1$ lại có $1+1=2\ne0$.

Một phép đổi tên bảo toàn phép cộng phải giữ tính chất này, nên không thể có đẳng cấu giữa hai nhóm. Kích thước của tập nền không xác định toàn bộ cấu trúc đại số.

## 5. Tích các vành và vì sao tích các trường không còn là trường

Với hai vành $R,S$, định nghĩa hai phép toán:

$$
(r,s)+(r',s')=(r+r',s+s'),
$$

$$
(r,s)(r',s')=(rr',ss').
$$

Các luật cộng, nhân và phân phối được kiểm tra theo từng tọa độ, nên $R\times S$ là một vành. Nếu hai vành có đơn vị nhân, đơn vị của tích là $(1_R,1_S)$.

### 5.1. Một trở ngại cho cấu trúc trường

Giả sử $F,K$ là hai trường. Trong vành tích, hai phần tử

$$
u=(1,0),\qquad v=(0,1)
$$

đều khác phần tử không $(0,0)$, nhưng

$$
uv=(0,0).
$$

Vậy vành tích có ước của $0$ khác $0$, nên không thể là trường.

Do đó:

> Tích của hai trường là một vành, nhưng không phải một trường theo phép toán theo tọa độ.

Ví dụ, $\mathbb F_2\times\mathbb F_2$ có $4$ phần tử nhưng không phải trường $\mathbb F_4$.

### 5.2. Phần tử nào khả nghịch trong vành tích?

Một cặp $(r,s)$ khả nghịch khi và chỉ khi từng tọa độ khả nghịch. Nếu có nghịch đảo $(u,v)$ thì

$$
ru=1_R,\qquad sv=1_S.
$$

Ngược lại, nếu có $r^{-1},s^{-1}$ thì $(r^{-1},s^{-1})$ là nghịch đảo của cặp.

Với tích hai trường, điều này nghĩa là **cả hai tọa độ đều phải khác $0$**. Một cặp khác $(0,0)$ vẫn có thể không khả nghịch nếu một tọa độ bằng $0$.

Đây là lý do yêu cầu “mọi phần tử khác $0$ có nghịch đảo” không được bảo toàn bởi phép lấy tích.

## 6. Tích của các không gian vectơ

Giả sử $V,W$ là không gian vectơ trên **cùng một trường** $F$. Trên $V\times W$, đặt

$$
(v,w)+(v',w')=(v+v',w+w'),
$$

và với $\lambda\in F$,

$$
\lambda(v,w)=(\lambda v,\lambda w).
$$

Các tiên đề không gian vectơ được kiểm tra theo tọa độ. Vectơ không là $(0_V,0_W)$.

Nếu $V,W$ hữu hạn chiều thì

$$
\dim(V\times W)=\dim V+\dim W.
$$

Nếu $v_1,\ldots,v_r$ là cơ sở của $V$ và $w_1,\ldots,w_s$ là cơ sở của $W$, một cơ sở của tích là

$$
(v_1,0),\ldots,(v_r,0),(0,w_1),\ldots,(0,w_s).
$$

Ví dụ, $\mathbb R^2\times\mathbb R^3$ có thể được nhận diện với $\mathbb R^5$ bằng cách nối các tọa độ.

Điều kiện dùng cùng trường vô hướng có vai trò thiết yếu. Nếu hai mô hình dùng những trường khác nhau, phải xác định rõ một miền vô hướng chung và cách nó tác động trước khi áp dụng định nghĩa này.

## 7. Tích của các dàn

Giả sử $L_1,L_2$ là các dàn. Trên tích, định nghĩa thứ tự theo tọa độ:

$$
(x_1,x_2)\preceq(y_1,y_2)
\quad\Longleftrightarrow\quad
x_1\preceq_1 y_1\text{ và }x_2\preceq_2 y_2.
$$

Các phép lấy cận dưới lớn nhất và cận trên nhỏ nhất là

$$
(x_1,x_2)\wedge(y_1,y_2)
=(x_1\wedge_1y_1,x_2\wedge_2y_2),
$$

$$
(x_1,x_2)\vee(y_1,y_2)
=(x_1\vee_1y_1,x_2\vee_2y_2).
$$

Nếu các dàn có đáy và đỉnh, tích có đáy $(\bot_1,\bot_2)$ và đỉnh $(\top_1,\top_2)$.

Ngay cả khi mỗi thành phần là một chuỗi có thứ tự toàn phần, thứ tự tích vẫn có thể chỉ là thứ tự bộ phận. Trong $\{0,1\}\times\{0,1\}$, hai phần tử $(0,1)$ và $(1,0)$ không so sánh được.

Cấu trúc này thích hợp khi một trạng thái có nhiều chiều thông tin và ta chỉ coi trạng thái này không lớn hơn trạng thái kia khi điều đó đúng trên mọi chiều.

## 8. Phép chiếu và các ánh xạ bảo toàn cấu trúc

Hai phép chiếu là

$$
\pi_A:A\times B\to A,\qquad\pi_A(a,b)=a,
$$

$$
\pi_B:A\times B\to B,\qquad\pi_B(a,b)=b.
$$

Với monoid tích, phép chiếu bảo toàn phép toán:

$$
\pi_A\big((a,b)\star(a',b')\big)
=a\star_Aa'
=\pi_A(a,b)\star_A\pi_A(a',b').
$$

Nó cũng đưa đơn vị $(e_A,e_B)$ về $e_A$. Vì vậy phép chiếu là một đồng cấu monoid. Lập luận tương tự áp dụng cho các cấu trúc khác với những phép toán tương ứng.

Phép chiếu thường làm mất thông tin. Hai cặp $(a,b)$ và $(a,b')$ có cùng ảnh qua $\pi_A$, dù chúng có thể khác nhau. Bảo toàn phép toán không có nghĩa là có thể khôi phục toàn bộ đầu vào.

### 8.1. Ghép hai đồng cấu cùng nguồn

Giả sử $X,A,B$ là monoid và có các đồng cấu

$$
f:X\to A,\qquad g:X\to B.
$$

Định nghĩa

$$
h:X\to A\times B,\qquad h(x)=(f(x),g(x)).
$$

Khi ấy

$$
\begin{aligned}
h(x\star_Xy)
&=(f(x\star_Xy),g(x\star_Xy))\\
&=(f(x)\star_Af(y),g(x)\star_Bg(y))\\
&=h(x)\star h(y).
\end{aligned}
$$

Đơn vị cũng được bảo toàn. Hơn nữa,

$$
\pi_A\circ h=f,\qquad\pi_B\circ h=g.
$$

Ánh xạ $h$ là duy nhất có hai tính chất chiếu này: từng tọa độ của $h(x)$ đã bị xác định bởi $f(x)$ và $g(x)$.

Ý nghĩa thực tế là ta có thể kết hợp hai phép phân tích bảo toàn cấu trúc trên cùng đầu vào thành một phép phân tích trả về một cặp, mà không phải chứng minh lại toàn bộ luật từ đầu.

## 9. Ví dụ thiết kế: tổng, số lượng và giá trị lớn nhất

Với một dãy số nguyên, cần giữ đồng thời:

$$
(s,n,m),
$$

trong đó $s$ là tổng, $n$ là số phần tử và $m$ là giá trị lớn nhất.

Chọn các monoid thành phần:

- $(\mathbb Z,+,0)$ cho tổng.
- $(\mathbb N_0,+,0)$ cho số lượng.
- $(\mathbb Z\cup\{-\infty\},\max,-\infty)$ cho giá trị lớn nhất.

Trạng thái tích có phép gộp

$$
(s_1,n_1,m_1)\star(s_2,n_2,m_2)
=(s_1+s_2,n_1+n_2,\max(m_1,m_2)).
$$

Đơn vị là

$$
(0,0,-\infty).
$$

Một giá trị dữ liệu $x$ được chuyển thành trạng thái $(x,1,x)$.

### Ví dụ gộp theo khối

Khối $A=[2,5]$ có trạng thái $(7,2,5)$. Khối $B=[-1,4,3]$ có trạng thái $(6,3,4)$.

Gộp hai khối:

$$
(7,2,5)\star(6,3,4)=(13,5,5).
$$

Ta thu được tổng $13$, số lượng $5$, lớn nhất $5$. Nếu cần trung bình, tính $13/5$ sau bước gộp.

Phép gộp kết hợp vì từng thành phần kết hợp. Khối rỗng được xử lý bằng đơn vị tích. Khi dùng số nguyên toán học chính xác, các luật này đúng độc lập với cách chia khối.

Tích đầy đủ cũng chứa những bộ không nhất thiết là thống kê hợp lệ của một dãy, chẳng hạn một bộ có số lượng $0$ nhưng tổng khác $0$. Nếu chương trình giới hạn miền vào các trạng thái thực sự hợp lệ, cần kiểm tra miền ấy đóng dưới phép gộp và có chứa đơn vị.

## 10. Ràng buộc giữa các tọa độ cần được chứng minh bảo toàn

Giả sử một trạng thái đếm yêu cầu

$$
(s,f,t),\qquad t=s+f,
$$

trong đó $s,f,t$ lần lượt là số lần thành công, thất bại và tổng số lần xử lý.

Tập trạng thái hợp lệ là

$$
C=\{(s,f,t)\in\mathbb N_0^3\mid t=s+f\}.
$$

### 10.1. Cộng theo tọa độ giữ đúng ràng buộc

Nếu $t_1=s_1+f_1$ và $t_2=s_2+f_2$, thì

$$
t_1+t_2=(s_1+s_2)+(f_1+f_2).
$$

Vậy cộng từng tọa độ giữ kết quả trong $C$. Đơn vị $(0,0,0)$ cũng thuộc $C$, nên $C$ là một monoid con của monoid cộng $\mathbb N_0^3$.

### 10.2. Một tích hợp lệ về đại số có thể sai với miền nghiệp vụ

Nếu hai tọa độ đầu được cộng nhưng tọa độ tổng lại lấy `max`, ta đang dùng phép toán

$$
(s_1,f_1,t_1)\star(s_2,f_2,t_2)
=(s_1+s_2,f_1+f_2,\max(t_1,t_2)).
$$

Đây vẫn là một phép toán monoid trên toàn bộ $\mathbb N_0^3$, do cộng và `max` đều tạo monoid phù hợp. Nhưng nó không đóng trên $C$:

$$
(1,0,1)\star(0,1,1)=(1,1,1),
$$

trong khi tổng đúng phải bằng $2$.

Tính kết hợp và sự tồn tại đơn vị không tự chứng minh một mô hình phản ánh đúng quan hệ giữa các thành phần. Các bất biến của bài toán phải được kiểm tra riêng.

### 10.3. Hạn chế miền có thể làm mất nghịch đảo

Trong nhóm cộng $\mathbb Z^2$, xét tập con

$$
D=\{(x,y)\mid x\le y\}.
$$

Tập này đóng dưới cộng và chứa $(0,0)$, nên là một monoid. Nhưng nghịch đảo của $(0,1)$ là $(0,-1)$, không thuộc $D$.

Vì vậy $D$ không là nhóm với phép toán thừa hưởng. Khi giới hạn tích vào một tập con, cần kiểm tra mọi tính chất cần dùng, đặc biệt là tính đóng đối với nghịch đảo.

## 11. Khi các thành phần tương tác: phép hợp thành affine

Không phải mọi mô hình có hai tham số đều dùng phép toán độc lập theo tọa độ.

Xét các hàm trên số thực

$$
T_{a,b}(x)=ax+b,\qquad a\ne0.
$$

Mỗi hàm được mô tả bằng cặp $(a,b)$. Nhưng hợp thành hai hàm cho

$$
T_{a,b}(T_{c,d}(x))
=a(cx+d)+b
=(ac)x+(ad+b).
$$

Do đó phép toán trên các cặp phải là

$$
\boxed{(a,b)\star(c,d)=(ac,ad+b).}
$$

Tọa độ thứ hai phụ thuộc cả $a$ lẫn $d$, nên đây không phải phép toán tích trực tiếp $(ac,b+d)$.

Ví dụ:

$$
T_{2,1}\circ T_{3,4}=T_{6,9}.
$$

Gộp độc lập bằng $(ac,b+d)$ sẽ cho $T_{6,5}$, sai với phép hợp thành.

Phép toán đúng có tính kết hợp vì phép hợp thành hàm kết hợp. Đơn vị là $(1,0)$ và nghịch đảo là

$$
(a,b)^{-1}=(a^{-1},-a^{-1}b).
$$

Ví dụ này chỉ ra cách lựa chọn mô hình: nếu một thành phần làm biến đổi tác động của thành phần kia, cần suy ra phép toán từ ngữ nghĩa thực tế. Hình dạng dữ liệu là một cặp không đủ để kết luận cấu trúc là tích trực tiếp.

## 12. Một cách tách mô hình: định lý số dư Trung Hoa

Với hai môđun nguyên tố cùng nhau $m,n$, ánh xạ

$$
\varphi:\mathbb Z/(mn)\mathbb Z
\longrightarrow
(\mathbb Z/m\mathbb Z)\times(\mathbb Z/n\mathbb Z),
$$

$$
\varphi([x]_{mn})=([x]_m,[x]_n)
$$

là một đẳng cấu vành. Nó bảo toàn cộng, nhân và có thể đảo ngược.

Với $m=2,n=3$, lớp của $x$ theo môđun $6$ tương ứng với hai số dư $(a,b)$. Có thể khôi phục bằng

$$
x\equiv3a+4b\pmod6,
$$

vì $3$ có cặp số dư $(1,0)$ và $4$ có cặp số dư $(0,1)$.

Ví dụ, $(a,b)=(1,2)$ cho

$$
x\equiv3+8=11\equiv5\pmod6.
$$

Cấu trúc tích ở đây cho phép thay một phép tính theo môđun $6$ bằng hai phép tính theo môđun $2$ và $3$, rồi ghép kết quả.

Điều kiện nguyên tố cùng nhau không thể bỏ qua. Với hai môđun đều bằng $2$, các cặp số dư của cùng một số nguyên chỉ có thể là $(0,0)$ hoặc $(1,1)$, không thể là $(0,1)$. Ánh xạ lấy hai số dư khi ấy không phủ toàn bộ tích.

## 13. Nhiều thành phần và cách nhóm các tích

Xây dựng theo tọa độ mở rộng trực tiếp cho

$$
A_1\times\cdots\times A_k.
$$

Đơn vị là bộ các đơn vị, nghịch đảo nhóm là bộ các nghịch đảo, và các phép toán được thực hiện tại từng vị trí.

Hai tập $(A\times B)\times C$ và $A\times(B\times C)$ có phần tử được đặt ngoặc khác nhau. Ánh xạ

$$
((a,b),c)\longmapsto(a,(b,c))
$$

là một song ánh bảo toàn các phép toán tích. Vì thế ta thường nhận diện chúng bằng cùng bộ ba $(a,b,c)$ sau khi nói rõ quy ước.

Tương tự, đổi thứ tự các thừa số có một đẳng cấu tự nhiên:

$$
(a,b)\longmapsto(b,a).
$$

Điều này không nói rằng phép toán bên trong $A$ hoặc $B$ giao hoán. Nó chỉ đổi vị trí hai loại thành phần và chuyển sang cấu trúc tích có thứ tự thừa số tương ứng.

Với các tập hữu hạn:

$$
|A_1\times\cdots\times A_k|=\prod_{i=1}^k|A_i|.
$$

Nếu mỗi thành phần có hai trạng thái, tích có $2^k$ trạng thái. Một trạng thái chỉ cần lưu $k$ tọa độ, nhưng liệt kê toàn bộ không gian trạng thái vẫn có thể tốn chi phí tăng theo hàm mũ.

## 14. Những gì được bảo toàn và những gì cần kiểm tra lại

| Cấu trúc thành phần | Kết quả của phép toán theo tọa độ |
|---|---|
| Các nửa nhóm | Nửa nhóm |
| Các monoid | Monoid, với đơn vị là bộ các đơn vị |
| Các nhóm | Nhóm, nghịch đảo theo tọa độ |
| Các nhóm giao hoán | Nhóm giao hoán |
| Các vành | Vành |
| Hai trường | Vành có ước của $0$, không là trường |
| Các không gian vectơ trên cùng trường | Không gian vectơ |
| Các dàn | Dàn với thứ tự, meet và join theo tọa độ |

Bảng này nói về tích đầy đủ với các phép toán đã nêu. Nếu thêm điều kiện liên kết các tọa độ hoặc thay đổi quy tắc gộp, phải kiểm tra lại tính đóng và các luật cần thiết.

Về chi phí, một phép gộp bộ $k$ thành phần cần thực hiện các phép gộp thành phần. Nếu chúng có chi phí $C_1,\ldots,C_k$, chi phí số học tổng là khoảng tổng các chi phí đó, cộng chi phí tạo hoặc cập nhật bộ kết quả. Tính hợp lệ đại số không làm các phép toán thành phần trở thành miễn phí.

## 15. Bài tập tự kiểm tra

### Bài 1: Tìm đơn vị tích

Trên $\mathbb Z\times\mathcal P(U)$, định nghĩa

$$
(n,A)\star(m,B)=(n+m,A\cup B).
$$

Đây có là monoid không? Tìm đơn vị.

**Lời giải:** Có. Cộng số nguyên và hợp tập hợp đều kết hợp, đóng và có đơn vị. Đơn vị tích là $(0,\varnothing)$.

### Bài 2: Tìm nghịch đảo nhóm

Trong nhóm cộng $(\mathbb Z/5\mathbb Z)\times(\mathbb Z/7\mathbb Z)$, tìm nghịch đảo của $(2,3)$.

**Lời giải:** Nghịch đảo là $(-2,-3)=(3,4)$ với các tọa độ tính theo môđun tương ứng.

### Bài 3: Bác bỏ tính trường

Chứng minh $\mathbb F_3\times\mathbb F_5$ không phải trường.

**Lời giải:** Hai phần tử $(1,0)$ và $(0,1)$ đều khác $(0,0)$ nhưng tích bằng $(0,0)$. Do có ước của $0$ khác $0$, cấu trúc không là trường.

### Bài 4: Kiểm tra ràng buộc

Tập $C=\{(s,f,t)\in\mathbb N_0^3\mid t=s+f\}$ có đóng dưới phép cộng theo tọa độ không?

**Lời giải:** Có, vì tổng hai đẳng thức $t_i=s_i+f_i$ cho đẳng thức tương ứng ở bộ tổng. Tập chứa đơn vị $(0,0,0)$ nên là một monoid con.

### Bài 5: Phân biệt tích với tương tác

Hợp thành $T_{3,2}(x)=3x+2$ sau $T_{2,5}(x)=2x+5$ cho tham số nào?

**Lời giải:**

$$
T_{3,2}(T_{2,5}(x))=3(2x+5)+2=6x+17.
$$

Cặp đúng là $(6,17)$, không phải $(6,7)$ của phép gộp độc lập các độ dịch.

### Bài 6: Phép chiếu có đảo ngược được không?

Cho $\pi_1:\mathbb Z^2\to\mathbb Z$, $\pi_1(x,y)=x$. Nó bảo toàn cộng không? Có phải đẳng cấu không?

**Lời giải:** Nó bảo toàn cộng và đơn vị, nên là đồng cấu nhóm cộng. Nhưng không đơn ánh, vì $(1,0)$ và $(1,2)$ có cùng ảnh. Vì vậy không phải đẳng cấu.

### Bài 7: Cùng kích thước có đủ không?

Có thể dùng số lượng phần tử để kết luận $\mathbb Z/4\mathbb Z$ và $(\mathbb Z/2\mathbb Z)^2$ là cùng một nhóm sau khi đổi tên không?

**Lời giải:** Không. Mọi phần tử của nhóm tích cộng với chính nó đều bằng $0$, trong khi lớp $1$ của $\mathbb Z/4\mathbb Z$ không có tính chất ấy. Phép đổi tên bảo toàn phép toán không thể xóa sự khác biệt này.

## 16. Cách chọn cấu trúc tích cho một bài toán

Hãy bắt đầu bằng cách ghi rõ từng miền thành phần và từng phép toán cần bảo toàn. Nếu các thành phần kết hợp độc lập, phép toán theo tọa độ cho phép ghép các chứng minh nhỏ thành một chứng minh chung. Các phép chiếu và cách ghép đồng cấu giải thích vì sao có thể đồng thời tính nhiều thông tin trên cùng đầu vào.

Sau đó cần kiểm tra các ràng buộc giữa các tọa độ và ngữ nghĩa thực tế của phép kết hợp. Một tích có thể đúng về luật đại số nhưng chứa trạng thái không phù hợp với bài toán; một mô hình có hai tham số cũng có thể cần phép toán tương tác như hợp thành affine. Phân biệt các trường hợp ấy giúp kết hợp mô hình chính xác và biết rõ tính chất nào tiếp tục được sử dụng ở cấp độ toàn hệ thống.