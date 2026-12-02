# Trường hữu hạn và số học trên trường

Một trường hữu hạn là một hệ số học có hữu hạn phần tử, trong đó vẫn có thể cộng, trừ, nhân và chia cho mọi phần tử khác $0$. Các phép toán khép kín trong tập này, nên chúng phù hợp để mô hình hóa những tính toán chính xác trên một tập trạng thái hữu hạn.

Điểm cần phân biệt ngay từ đầu là: trường có $q$ phần tử không phải lúc nào cũng là phép tính số nguyên lấy dư theo $q$. Điều đó đúng khi $q$ là số nguyên tố. Khi $q$ là một lũy thừa nguyên tố với số mũ lớn hơn $1$, cần một cấu trúc trường mở rộng.

## 1. Những luật làm nên một trường

Một trường $F$ có hai phép toán $+$ và $\cdot$, với hai phần tử phân biệt $0$ và $1$, thỏa các yêu cầu:

- Phép cộng đóng, kết hợp, giao hoán, có đơn vị $0$ và mọi phần tử có đối cộng.
- Phép nhân đóng, kết hợp, giao hoán và có đơn vị $1$.
- Mọi phần tử khác $0$ có nghịch đảo nhân.
- Phép nhân phân phối đối với phép cộng.

Nói gọn bằng ngôn ngữ cấu trúc đại số: $(F,+)$ là nhóm giao hoán và $(F\setminus\{0\},\cdot)$ cũng là nhóm giao hoán, đồng thời có luật phân phối.

Một **trường hữu hạn** là trường mà tập $F$ có hữu hạn phần tử. Trường có $q$ phần tử thường được ký hiệu

$$
\mathbb F_q\quad\text{hoặc}\quad\operatorname{GF}(q).
$$

### 1.1. Vì sao không được chia cho $0$?

Từ luật phân phối có thể suy ra $0\cdot a=0$ với mọi $a$. Nếu $0$ có nghịch đảo $u$, ta sẽ có $0u=1$, trái với $0\ne1$.

Phép chia trong trường được định nghĩa bởi

$$
\frac ab=a\cdot b^{-1},\qquad b\ne0.
$$

Nghịch đảo của một phần tử khác $0$ là duy nhất. Các phép toán không phải phép xấp xỉ: chúng là những luật chính xác trên các phần tử của trường.

### 1.2. Không có ước của $0$ khác $0$

Nếu $ab=0$ và $a\ne0$, nhân với $a^{-1}$ cho $b=0$. Vì thế

$$
ab=0\quad\Longrightarrow\quad a=0\text{ hoặc }b=0.
$$

Tính chất này là một khác biệt quan trọng giữa trường và nhiều vành lấy dư theo hợp số.

## 2. Trường đơn giản nhất: lấy dư theo số nguyên tố

Cho $p$ là số nguyên tố. Tập các lớp đồng dư theo môđun $p$ tạo thành trường

$$
\mathbb F_p=\mathbb Z/p\mathbb Z.
$$

Có thể dùng các đại diện chuẩn

$$
0,1,\ldots,p-1.
$$

Phép cộng và nhân được thực hiện bằng số nguyên, sau đó lấy số dư chuẩn theo $p$.

Vì mọi $a$ với $1\le a<p$ đều nguyên tố cùng nhau với $p$, đẳng thức Bézout cho một nghịch đảo của $a$ theo môđun $p$. Đây là lý do mọi phần tử khác $0$ đều chia được.

### Ví dụ trên $\mathbb F_7$

$$
5+6=11\equiv4\pmod7,
$$

$$
3-5=-2\equiv5\pmod7,
$$

$$
4\cdot6=24\equiv3\pmod7.
$$

Vì $5\cdot3=15\equiv1\pmod7$, nghịch đảo của $5$ là $3$. Do đó trong trường này:

$$
\frac35=3\cdot5^{-1}=3\cdot3=9\equiv2\pmod7.
$$

Khi viết các đẳng thức như $5+6=4$ trong $\mathbb F_7$, hai vế được hiểu là phần tử của trường, không phải đẳng thức số nguyên thông thường.

## 3. Vì sao lấy dư theo hợp số không tạo thành trường?

Nếu $m=rs$ với $1<r,s<m$, các lớp của $r$ và $s$ đều khác $0$ nhưng

$$
rs\equiv0\pmod m.
$$

Chúng là các ước của $0$ khác $0$, nên $\mathbb Z/m\mathbb Z$ không thể là trường.

Ví dụ trong $\mathbb Z/4\mathbb Z$:

$$
2\cdot2=0.
$$

Phần tử $2$ không có nghịch đảo. Vì vậy

$$
\mathbb Z/4\mathbb Z\quad\text{không phải}\quad\mathbb F_4.
$$

Tương tự, trường $\mathbb F_9$ có tồn tại, nhưng không phải là $\mathbb Z/9\mathbb Z$, nơi $3\cdot3=0$.

Số phần tử giống nhau chưa đủ để hai cấu trúc có cùng luật số học. Muốn xác định một trường, cần biết các phép toán và cách biểu diễn phần tử.

## 4. Số phần tử của trường hữu hạn phải là lũy thừa nguyên tố

Một kết quả nền tảng là:

$$
\boxed{|F|=p^n}
$$

với $p$ nguyên tố và $n\ge1$.

Vì thế có trường với $2,3,4,5,7,8,9,11,16$ phần tử, nhưng không có trường với $6,10$ hoặc $12$ phần tử.

### 4.1. Đặc số của trường

Vì $F$ hữu hạn, dãy các tổng

$$
0,\ 1,\ 1+1,\ 1+1+1,\ldots
$$

phải lặp. Do có phép trừ, tồn tại một số nguyên dương $p$ sao cho

$$
\underbrace{1+\cdots+1}_{p\text{ lần}}=0.
$$

Chọn $p$ nhỏ nhất có tính chất này. Nó được gọi là **đặc số** của trường.

Số $p$ phải nguyên tố. Nếu $p=rs$ với $1<r,s<p$, ta có

$$
(r\cdot1)(s\cdot1)=p\cdot1=0,
$$

trong khi cả $r\cdot1$ và $s\cdot1$ khác $0$ do tính nhỏ nhất của $p$. Điều đó trái với việc trường không có ước của $0$ khác $0$.

### 4.2. Trường hữu hạn là không gian vectơ trên $\mathbb F_p$

Các phần tử

$$
0,1,2\cdot1,\ldots,(p-1)\cdot1
$$

tạo thành một bản sao của $\mathbb F_p$ bên trong $F$. Ta có thể dùng các phần tử này làm hệ số để xem $F$ là một không gian vectơ trên $\mathbb F_p$.

Vì $F$ hữu hạn, không gian ấy có một số chiều hữu hạn $n$. Với một cơ sở đã chọn, mỗi phần tử được biểu diễn duy nhất bởi $n$ hệ số, mỗi hệ số có $p$ khả năng. Vì vậy có đúng $p^n$ phần tử.

Đặc số là $p$, còn số phần tử là $p^n$. Trong $\mathbb F_9$, đặc số là $3$, nên $1+1+1=0$, dù trường có $9$ phần tử.

### 4.3. Tồn tại và duy nhất theo nghĩa cấu trúc

Với mỗi lũy thừa nguyên tố $q=p^n$, tồn tại một trường có $q$ phần tử. Hai trường hữu hạn có cùng số phần tử là đẳng cấu: có thể đổi tên phần tử sao cho các phép cộng và nhân tương ứng với nhau.

Điều đó không có nghĩa mọi cách gán mã cho phần tử đều cho cùng một bảng phép toán trên các mã. Cách chọn cơ sở hoặc đa thức xây dựng trường vẫn ảnh hưởng đến biểu diễn cụ thể.

## 5. Xây dựng trường mở rộng bằng đa thức

Để xây dựng $\mathbb F_{p^n}$, bắt đầu với đa thức trên $\mathbb F_p$ và chọn một đa thức bậc $n$ có hệ số dẫn đầu bằng $1$:

$$
f(t)=t^n+c_{n-1}t^{n-1}+\cdots+c_0.
$$

Điều kiện quyết định là $f$ phải **bất khả quy** trên $\mathbb F_p$: không thể phân tích thành tích hai đa thức có bậc dương nhỏ hơn bậc của $f$.

Ta xét các đa thức theo quan hệ “khác nhau một bội của $f$”. Mỗi lớp có một đại diện duy nhất bậc nhỏ hơn $n$:

$$
a_0+a_1t+\cdots+a_{n-1}t^{n-1},\qquad a_i\in\mathbb F_p.
$$

Cấu trúc nhận được ký hiệu là

$$
\mathbb F_p[t]/(f(t)).
$$

Nó có $p^n$ phần tử vì có $p$ lựa chọn cho mỗi hệ số trong $n$ vị trí.

### Hai tầng lấy dư

Các phép toán cần xử lý hai loại dư:

1. Hệ số được cộng và nhân trong $\mathbb F_p$, tức lấy dư theo số nguyên tố $p$.
2. Đa thức kết quả được chia lấy dư theo $f(t)$ để hạ bậc xuống dưới $n$.

Không thay hai tầng này bằng phép lấy dư số nguyên theo $p^n$.

### Vì sao cần bất khả quy?

Nếu $f=gh$ với $0<\deg g,\deg h<n$, các lớp của $g,h$ đều khác $0$, nhưng tích của chúng bằng lớp của $f$, tức $0$. Cấu trúc khi ấy có ước của $0$ và không phải trường.

Ngược lại, nếu $f$ bất khả quy và $g$ là một đa thức khác $0$ có bậc nhỏ hơn $n$, thì

$$
\gcd(g,f)=1.
$$

Euclid mở rộng cho đa thức tạo ra $u,v$ sao cho

$$
u(t)g(t)+v(t)f(t)=1.
$$

Lấy dư theo $f$ cho $ug\equiv1$, nên lớp của $u$ là nghịch đảo của lớp $g$. Đây là cơ chế bảo đảm phép chia cho mọi phần tử khác $0$.

## 6. Xây dựng đầy đủ $\mathbb F_4$

Chọn $p=2,n=2$ và

$$
f(t)=t^2+t+1.
$$

Đa thức bậc $2$ này không có nghiệm trong $\mathbb F_2$:

$$
f(0)=1,\qquad f(1)=1+1+1=1.
$$

Với đa thức bậc $2$, không có nghiệm tương đương bất khả quy. Do đó ta nhận được một trường có $4$ phần tử.

Gọi $\alpha$ là lớp của $t$. Bốn phần tử là

$$
0,\quad1,\quad\alpha,\quad\alpha+1.
$$

Do $f(\alpha)=0$,

$$
\alpha^2+\alpha+1=0.
$$

Trong đặc số $2$, mọi phần tử bằng đối cộng của chính nó, nên

$$
\boxed{\alpha^2=\alpha+1.}
$$

Đây là quy tắc rút gọn chính.

### 6.1. Phép cộng

Cộng hệ số theo môđun $2$. Ví dụ:

$$
\alpha+\alpha=0,
$$

$$
(\alpha+1)+1=\alpha,
$$

$$
(\alpha+1)+\alpha=1.
$$

Bảng cộng:

| $+$ | $0$ | $1$ | $\alpha$ | $\alpha+1$ |
|---|---|---|---|---|
| $0$ | $0$ | $1$ | $\alpha$ | $\alpha+1$ |
| $1$ | $1$ | $0$ | $\alpha+1$ | $\alpha$ |
| $\alpha$ | $\alpha$ | $\alpha+1$ | $0$ | $1$ |
| $\alpha+1$ | $\alpha+1$ | $\alpha$ | $1$ | $0$ |

### 6.2. Phép nhân

Dùng phân phối và thay $\alpha^2$ bằng $\alpha+1$:

$$
\alpha(\alpha+1)=\alpha^2+\alpha
=(\alpha+1)+\alpha=1.
$$

Ngoài ra,

$$
(\alpha+1)^2=\alpha^2+2\alpha+1
=\alpha^2+1=\alpha.
$$

Ở bước trên, $2\alpha=0$ vì đặc số bằng $2$.

Bảng nhân:

| $\cdot$ | $0$ | $1$ | $\alpha$ | $\alpha+1$ |
|---|---|---|---|---|
| $0$ | $0$ | $0$ | $0$ | $0$ |
| $1$ | $0$ | $1$ | $\alpha$ | $\alpha+1$ |
| $\alpha$ | $0$ | $\alpha$ | $\alpha+1$ | $1$ |
| $\alpha+1$ | $0$ | $\alpha+1$ | $1$ | $\alpha$ |

### 6.3. Nghịch đảo và phép chia

Từ bảng nhân:

$$
1^{-1}=1,\qquad
\alpha^{-1}=\alpha+1,\qquad
(\alpha+1)^{-1}=\alpha.
$$

Ví dụ:

$$
\frac{\alpha}{\alpha+1}
=\alpha(\alpha+1)^{-1}
=\alpha^2=\alpha+1.
$$

Không có quy tắc “chia hệ số bằng cách chia số nguyên” ở đây. Phép chia là nhân với nghịch đảo trong chính trường đã xây dựng.

## 7. Biểu diễn bằng bit trong đặc số $2$

Trong $\mathbb F_{2^n}$ với cơ sở

$$
1,\alpha,\ldots,\alpha^{n-1},
$$

mỗi hệ số chỉ là $0$ hoặc $1$. Ta có thể lưu một phần tử bằng $n$ bit.

Với $\mathbb F_4$ ở trên:

| Phần tử | Cặp hệ số của $\alpha,1$ | Mã bit |
|---|---|---|
| $0$ | $(0,0)$ | `00` |
| $1$ | $(0,1)$ | `01` |
| $\alpha$ | $(1,0)$ | `10` |
| $\alpha+1$ | $(1,1)$ | `11` |

### 7.1. Cộng là XOR theo bit

Vì hệ số cộng theo môđun $2$:

```text
10 XOR 11 = 01
```

đúng với $\alpha+(\alpha+1)=1$.

Không có nhớ sang vị trí bên cạnh như phép cộng số nguyên nhị phân. Chẳng hạn, trong trường này:

```text
01 + 01 = 00
```

vì $1+1=0$.

### 7.2. Nhân đa thức rồi rút gọn

Để tính `10` nhân `10`, ta đang tính $t\cdot t=t^2$, có biểu diễn đa thức `100`. Dùng môđun đa thức `111`, tức $t^2+t+1$:

```text
100 XOR 111 = 011
```

Kết quả là `11`, tương ứng $\alpha+1$.

Trong khi đó, nếu coi `10` là số nguyên $2$, rồi tính $2\cdot2\bmod4$, kết quả là $0$. Đây là phép toán trong $\mathbb Z/4\mathbb Z$, không phải phép nhân trong trường $\mathbb F_4$.

Mã bit là cách lưu hệ số. Nó không biến phép nhân trường thành phép nhân số nguyên lấy dư theo số phần tử của trường.

## 8. Một ví dụ ở đặc số khác: $\mathbb F_9$

Trên $\mathbb F_3$, chọn

$$
f(t)=t^2+1.
$$

Các giá trị tại $0,1,2$ lần lượt là $1,2,2$, đều khác $0$. Vì bậc bằng $2$, đa thức bất khả quy.

Đặt $\beta$ là lớp của $t$. Khi đó

$$
\beta^2=-1=2
$$

trong $\mathbb F_3$. Mỗi phần tử có dạng

$$
a+b\beta,\qquad a,b\in\{0,1,2\}.
$$

Ví dụ:

$$
(1+2\beta)+(2+2\beta)=0+\beta=\beta,
$$

vì $1+2=0$ và $2+2=1$ theo môđun $3$.

Phép nhân:

$$
(1+\beta)(2+\beta)
=2+3\beta+\beta^2
=2+0+2=1.
$$

Vậy $1+\beta$ và $2+\beta$ là nghịch đảo của nhau.

Trường có $9$ phần tử nhưng vẫn có

$$
1+1+1=0.
$$

Đặc số $3$ quyết định cách cộng hệ số; số phần tử $9$ quyết định kích thước toàn trường. Hai đại lượng có vai trò khác nhau.

## 9. Quy trình thực hiện số học tổng quát

Với trường

$$
F=\mathbb F_p[t]/(f),\qquad\deg f=n,
$$

hãy lưu mỗi phần tử bằng vectơ hệ số dài $n$.

### Cộng và trừ

Thực hiện theo từng vị trí:

$$
(a_0,\ldots,a_{n-1})+(b_0,\ldots,b_{n-1})
=(a_0+b_0,\ldots,a_{n-1}+b_{n-1}),
$$

với mỗi hệ số tính trong $\mathbb F_p$. Phép trừ tương tự. Với $p=2$, trừ bằng cộng; với $p$ lẻ, không được dùng quy tắc này.

### Nhân

1. Nhân hai đa thức bằng phân phối.
2. Cộng các hệ số cùng bậc theo môđun $p$.
3. Chia lấy dư đa thức theo $f$.
4. Trả vectơ hệ số của đa thức dư bậc nhỏ hơn $n$.

Với phép nhân đa thức trực tiếp và phép rút gọn thông thường, chi phí là $O(n^2)$ phép toán trên hệ số. Phép cộng cần $O(n)$ phép toán trên hệ số. Nếu $p$ lớn, chi phí tính các hệ số cũng phải được tính riêng.

### Nghịch đảo

Với phần tử khác $0$ có đại diện $g(t)$, dùng Euclid mở rộng đa thức để tìm

$$
u(t)g(t)+v(t)f(t)=1.
$$

Đa thức dư của $u$ theo $f$ biểu diễn nghịch đảo. Không có nghịch đảo cho phần tử $0$.

### Phép chia

Tính nghịch đảo của mẫu khác $0$, rồi nhân với tử trong trường. Cả hai bước phải dùng cùng một đa thức xây dựng trường và cùng cách biểu diễn hệ số.

## 10. Nghịch đảo bằng lũy thừa

Trong trường có $q$ phần tử, với mọi $a\ne0$:

$$
a^{q-1}=1.
$$

Có thể thấy điều này mà không cần tìm trước từng nghịch đảo. Nhân tất cả phần tử khác $0$ với $a$ tạo một hoán vị của chính tập đó. Vì vậy:

$$
\prod_{x\ne0}(ax)=\prod_{x\ne0}x.
$$

Có $q-1$ thừa số ở vế trái, nên

$$
a^{q-1}\prod_{x\ne0}x=\prod_{x\ne0}x.
$$

Tích các phần tử khác $0$ cũng khác $0$, nên khử được và nhận $a^{q-1}=1$.

Do đó

$$
\boxed{a^{-1}=a^{q-2}\qquad(a\ne0).}
$$

Lũy thừa có thể tính bằng bình phương và nhân, dùng $O(\log q)$ phép nhân trường.

### Cần dùng đúng phép nhân trường

Trong $\mathbb F_4$, nghịch đảo của $\alpha$ là

$$
\alpha^{4-2}=\alpha^2=\alpha+1.
$$

Nếu $\alpha$ được lưu bằng mã số nguyên $2$, không được thay phép tính này bằng $2^2\bmod4$. Mỗi phép nhân trong lũy thừa phải là phép nhân đa thức rồi rút gọn theo $t^2+t+1$.

Từ công thức trên còn có

$$
x^q=x
$$

với mọi $x$ trong trường, bao gồm $x=0$. Đây là đẳng thức về giá trị của phần tử trường. Đa thức hình thức $t^q-t$ vẫn là một đa thức khác $0$, dù nó nhận giá trị $0$ tại mọi phần tử của $\mathbb F_q$.

## 11. Giải phương trình và hệ tuyến tính trên trường

Vì mọi hệ số khác $0$ đều có nghịch đảo, ta có thể thực hiện khử Gauss trên trường hữu hạn. Các phép biến đổi hàng gồm:

- Đổi chỗ hai hàng.
- Cộng một bội của hàng này vào hàng khác.
- Nhân một hàng với một phần tử khác $0$.

Các phép biến đổi có thể đảo ngược và giữ nguyên tập nghiệm.

### Ví dụ trên $\mathbb F_5$

Giải hệ:

$$
\begin{cases}
2x+3y=1,\\
x+y=4.
\end{cases}
$$

Từ phương trình thứ hai, $x=4-y$. Thế vào phương trình đầu:

$$
2(4-y)+3y=1.
$$

Rút gọn trong trường:

$$
8+y=1\quad\Longrightarrow\quad y=1-8=-7=3.
$$

Suy ra $x=4-3=1$. Kiểm tra:

$$
2\cdot1+3\cdot3=11=1\text{ trong }\mathbb F_5,
$$

và $1+3=4$.

Trong trường hữu hạn, chọn phần tử trụ cho khử Gauss chỉ cần xác nhận nó khác $0$ để có nghịch đảo. Thứ tự lớn nhỏ của các mã số không mang ý nghĩa về độ lớn sai số như trong tính toán số thực xấp xỉ.

## 12. Ý nghĩa trong khoa học máy tính

### Tính toán chính xác trên dữ liệu hữu hạn

Các trường $\mathbb F_{2^n}$ có thể biểu diễn bằng các khối $n$ bit. Phép cộng là XOR theo hệ số; phép nhân và nghịch đảo được xác định chính xác bởi đa thức đã chọn.

Dùng trường hữu hạn cho phép thuật toán hoạt động trên tập hữu hạn mà vẫn có những phép biến đổi đại số hợp lệ như khử một thừa số khác $0$, giải hệ tuyến tính và xử lý đa thức.

### Nội suy và mã sửa lỗi

Nếu biết giá trị của một đa thức bậc nhỏ hơn $k$ tại $k$ điểm phân biệt trong trường, ta có thể khôi phục duy nhất đa thức ấy. Trong công thức nội suy, xuất hiện các mẫu $x_i-x_j$; chúng khác $0$ khi các điểm phân biệt, nên có nghịch đảo.

Tính chất này là một nền tảng cho các phương pháp mã hóa và khôi phục dữ liệu bằng đa thức. Điều kiện số điểm phân biệt và giới hạn bậc là thiết yếu. Trường có $q$ phần tử chỉ có tối đa $q$ điểm khác nhau để chọn; nếu bỏ giới hạn bậc, các giá trị tại mọi điểm cũng chưa xác định duy nhất đa thức, như ví dụ $t^q-t$.

### Thỏa thuận biểu diễn

Hai chương trình trao đổi phần tử trường mở rộng cần thống nhất đặc số, số chiều, đa thức xây dựng trường, thứ tự hệ số và cách mã hóa.

Hai trường có cùng số phần tử có thể đẳng cấu, nhưng đổi cách gán mã mà không áp dụng phép chuyển đổi phù hợp có thể làm kết quả nhân trên cùng chuỗi bit khác nhau. Tên `GF(256)` chẳng hạn chỉ cho biết số phần tử, chưa mô tả đầy đủ quy ước biểu diễn dùng trong một định dạng cụ thể.

## 13. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “Trường có $q$ phần tử là số nguyên lấy dư theo $q$.” | Đúng với $q$ nguyên tố; với $q=p^n,n>1$ cần cấu trúc mở rộng. |
| “Mọi số nguyên dương đều là kích thước của một trường hữu hạn.” | Kích thước phải là lũy thừa nguyên tố. |
| “Đặc số bằng số phần tử.” | Trường $p^n$ phần tử có đặc số $p$. |
| “Chọn một đa thức bất kỳ bậc $n$ là được.” | Đa thức môđun phải bất khả quy để thương là trường. |
| “Đa thức không có nghiệm luôn bất khả quy.” | Tiêu chuẩn này đủ cho bậc $2$ hoặc $3$, không đủ cho bậc cao hơn. |
| “Phép nhân các mã bit rồi lấy dư theo $2^n$ là phép nhân trường.” | Phải nhân đa thức hệ số nhị phân rồi lấy dư theo đa thức môđun. |
| “Đặc số $2$ nghĩa là mọi phép toán đều là XOR.” | Phép cộng là XOR; phép nhân cần phép nhân đa thức và rút gọn. |
| “Số học trường hữu hạn là xấp xỉ số thực bằng ít trạng thái.” | Đây là một hệ số học khác, với luật chính xác riêng. |

Ví dụ cho bẫy bất khả quy: trên $\mathbb F_2$, đa thức $(t^2+t+1)^2$ không có nghiệm trong $\mathbb F_2$ nhưng vẫn khả quy, vì nó đã được viết thành tích hai đa thức bậc $2$.

## 14. Bài tập tự kiểm tra

### Bài 1: Kiểm tra kích thước có thể có

Trong các số $6,8,9,12,25$, những số nào là kích thước của một trường hữu hạn?

**Lời giải:** $8=2^3$, $9=3^2$ và $25=5^2$ phù hợp. Các số $6,12$ không là lũy thừa của một số nguyên tố nên không phù hợp.

### Bài 2: Phân biệt trường và vành lấy dư

Vì sao $\mathbb Z/9\mathbb Z$ không phải trường, mặc dù $\mathbb F_9$ có tồn tại?

**Lời giải:** Trong $\mathbb Z/9\mathbb Z$, lớp $3$ khác $0$ nhưng $3\cdot3=0$, nên không có nghịch đảo. Trường $\mathbb F_9$ được xây dựng với các luật khác, chẳng hạn bằng đa thức bất khả quy bậc $2$ trên $\mathbb F_3$.

### Bài 3: Tính trong $\mathbb F_4$

Dùng $\alpha^2=\alpha+1$, tính:

1. $(\alpha+1)+\alpha$.
2. $(\alpha+1)^2$.
3. $1/\alpha$.

**Lời giải:** Các kết quả lần lượt là $1$, $\alpha$, $\alpha+1$.

### Bài 4: Tính trong $\mathbb F_9$

Với $\beta^2=2$ trên $\mathbb F_3$, tìm nghịch đảo của $\beta$.

**Lời giải:**

$$
\beta(2\beta)=2\beta^2=2\cdot2=4=1.
$$

Vậy $\beta^{-1}=2\beta$.

### Bài 5: Chọn sai đa thức môđun

Trên $\mathbb F_2$, nếu chọn $f(t)=t^2+1$, cấu trúc thương có là trường không?

**Lời giải:** Không, vì

$$
t^2+1=(t+1)^2
$$

trong đặc số $2$. Lớp của $t+1$ khác $0$ nhưng bình phương bằng $0$, nên không có nghịch đảo.

### Bài 6: Giải đồng dư trong trường nguyên tố

Giải $3x=2$ trong $\mathbb F_7$.

**Lời giải:** Nghịch đảo của $3$ là $5$, nên $x=5\cdot2=10=3$ trong trường. Kiểm tra $3\cdot3=9=2$.

### Bài 7: Kiểm tra một quy tắc mã hóa

Một người mã hóa $\alpha$ trong $\mathbb F_4$ bằng số nguyên $2$, rồi tính $\alpha^2$ bằng $2^2\bmod4=0$. Hãy sửa phép tính.

**Lời giải:** Mã $2$ là vectơ hệ số `10`, tức đa thức $t$. Bình phương cho $t^2$, rồi lấy dư theo $t^2+t+1$ được $t+1$, tức mã `11`. Kết quả đúng là $\alpha+1$.

## 15. Những điểm cần giữ khi thực hiện số học trên trường

Trước khi tính, phải xác định rõ đang làm việc trên $\mathbb F_p$ bằng phép lấy dư số nguyên, hay trên một trường mở rộng $\mathbb F_{p^n}$ bằng hệ số và đa thức bất khả quy. Sau đó mọi phép cộng, nhân, nghịch đảo và lũy thừa phải dùng cùng các luật ấy.

Số phần tử là $p^n$, đặc số là $p$, và mọi phần tử khác $0$ đều có nghịch đảo. Ba dữ kiện này giải thích cấu trúc của trường hữu hạn, đồng thời chỉ ra vì sao cách biểu diễn phần tử và quy tắc rút gọn là thông tin bắt buộc khi xây dựng một thuật toán số học chính xác.