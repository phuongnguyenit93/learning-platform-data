# Đẳng thức Bézout và tính chất của các tổ hợp tuyến tính nguyên

Ước chung lớn nhất của hai số nguyên không chỉ là một số chia hết cả hai. Nó còn có thể được tạo thành bằng cách nhân hai số ban đầu với các hệ số nguyên rồi cộng lại. Phát biểu này là đẳng thức Bézout, một cầu nối giữa phép chia hết, phương trình nghiệm nguyên và phép tính đồng dư.

Trong khoa học máy tính, Bézout giúp tìm nghịch đảo theo môđun, kiểm tra một phương trình tuyến tính có nghiệm nguyên hay không, và xây dựng thuật toán trả về một chứng nhận có thể kiểm tra trực tiếp cho kết quả tính ước chung lớn nhất.

## 1. Tổ hợp tuyến tính nguyên là gì?

Cho $a,b\in\mathbb Z$. Một **tổ hợp tuyến tính nguyên** của $a$ và $b$ là số có dạng

$$
ax+by,\qquad x,y\in\mathbb Z.
$$

Từ “nguyên” nói về các hệ số $x,y$. Chúng có thể dương, âm hoặc bằng $0$.

Ví dụ, với $a=12,b=18$:

$$
12\cdot2+18(-1)=6,
$$

$$
12(-3)+18\cdot2=0,
$$

$$
12\cdot0+18\cdot3=54.
$$

Vậy $6,0,54$ đều là tổ hợp tuyến tính nguyên của $12$ và $18$.

Nếu chỉ cho phép hệ số không âm, ta nhận được một tập khác. Chẳng hạn, $6=18-12$ là một tổ hợp với hệ số nguyên, nhưng không thể viết $6=12x+18y$ với $x,y\ge0$.

Ký hiệu tập tất cả tổ hợp tuyến tính là

$$
L(a,b)=\{ax+by\mid x,y\in\mathbb Z\}.
$$

Bài học sẽ xác định chính xác tập này, thay vì chỉ tìm một vài phần tử riêng lẻ.

## 2. Đẳng thức Bézout

Giả sử $a,b$ không đồng thời bằng $0$, và đặt

$$
d=\gcd(a,b)=\gcd(|a|,|b|)>0.
$$

**Đẳng thức Bézout:** Tồn tại các số nguyên $u,v$ sao cho

$$
\boxed{au+bv=d.}
$$

Các số $u,v$ được gọi là hệ số Bézout. Chúng thường không duy nhất.

Ví dụ:

$$
252\cdot4+198(-5)=1008-990=18.
$$

Vì $\gcd(252,198)=18$, cặp $(u,v)=(4,-5)$ là một cặp hệ số Bézout.

Một ví dụ khác:

$$
35\cdot3+22(-4)=105-88=17.
$$

Đẳng thức sau đúng nhưng **không** phải biểu diễn ước chung lớn nhất của $35$ và $22$, vì $\gcd(35,22)=1$. Một tổ hợp tuyến tính dương bất kỳ chưa chắc là gcd.

Đẳng thức Bézout khẳng định rằng gcd là một phần tử cụ thể có thể biểu diễn được, chứ không khẳng định mọi tổ hợp dương đều bằng gcd.

### 2.1. Trường hợp có số bằng $0$

Nếu $a\ne0,b=0$ thì

$$
\gcd(a,0)=|a|=a\operatorname{sgn}(a)+0\cdot0.
$$

Nếu $a=0,b\ne0$, lập luận tương tự áp dụng cho $b$.

Với $a=b=0$, ta thường quy ước $\gcd(0,0)=0$. Khi đó đẳng thức $0x+0y=0$ đúng với mọi $x,y$, nhưng không có tổ hợp tuyến tính dương nào. Vì vậy, chứng minh bằng “tổ hợp dương nhỏ nhất” phải tách riêng trường hợp này.

## 3. Hai quan sát về chia hết

### 3.1. Mọi ước chung đều chia hết mọi tổ hợp tuyến tính

Nếu $c\mid a$ và $c\mid b$, ta có $a=c\alpha$, $b=c\beta$ với $\alpha,\beta\in\mathbb Z$. Khi đó

$$
ax+by=c(\alpha x+\beta y),
$$

nên

$$
c\mid(ax+by)
$$

với mọi $x,y\in\mathbb Z$.

Đặc biệt, $d=\gcd(a,b)$ chia hết mọi phần tử của $L(a,b)$.

### 3.2. Một chứng nhận ngắn cho gcd

Nếu tìm được $d>0$ và $u,v\in\mathbb Z$ thỏa

$$
d\mid a,\qquad d\mid b,\qquad au+bv=d,
$$

thì $d=\gcd(a,b)$.

Thật vậy, $d$ là một ước chung. Mọi ước chung dương $c$ lại phải chia hết $au+bv=d$, nên $c\le d$. Do đó không có ước chung dương nào lớn hơn $d$.

Cần cả hai loại điều kiện. Chỉ kiểm tra $au+bv=d$ chưa bảo đảm $d$ là một ước chung, như ví dụ tạo ra $17$ từ $35$ và $22$ ở trên.

## 4. Chứng minh Bézout bằng nguyên lý sắp thứ tự tốt

Xét tập các tổ hợp tuyến tính dương

$$
S=\{ax+by\mid x,y\in\mathbb Z,\ ax+by>0\}.
$$

Vì $a,b$ không đồng thời bằng $0$, tập $S$ không rỗng. Chẳng hạn, nếu $a\ne0$ thì $|a|=a\operatorname{sgn}(a)+b\cdot0$ thuộc $S$.

Theo nguyên lý sắp thứ tự tốt, $S$ có phần tử nhỏ nhất. Gọi nó là $d$, và chọn $u,v\in\mathbb Z$ sao cho

$$
d=au+bv>0.
$$

Ta sẽ chứng minh $d$ chính là gcd.

### 4.1. Chứng minh $d$ chia hết $a$

Chia $a$ cho số dương $d$ theo phép chia Euclid:

$$
a=dq+r,\qquad0\le r<d.
$$

Thay $d=au+bv$ vào, ta được

$$
r=a-dq=a(1-uq)+b(-vq).
$$

Vậy $r$ cũng là một tổ hợp tuyến tính nguyên của $a,b$. Nếu $r>0$ thì $r\in S$ và $r<d$, trái với tính nhỏ nhất của $d$.

Do đó $r=0$, nghĩa là $d\mid a$.

### 4.2. Chứng minh $d$ chia hết $b$

Chia $b$ cho $d$ và lặp lại lập luận trên. Số dư cũng là một tổ hợp tuyến tính nguyên, nên nó buộc phải bằng $0$. Vì vậy $d\mid b$.

### 4.3. Chứng minh $d$ là ước chung lớn nhất

Mọi ước chung $c$ của $a,b$ đều chia hết tổ hợp $au+bv=d$. Nếu $c>0$ thì $c\le d$.

Kết hợp với việc $d$ là ước chung dương, ta có

$$
d=\gcd(a,b).
$$

Chứng minh này đồng thời cho một mô tả quan trọng:

> Ước chung lớn nhất của hai số nguyên không đồng thời bằng $0$ là tổ hợp tuyến tính nguyên dương nhỏ nhất của chúng.

Cụm từ “nhỏ nhất” chỉ xét những tổ hợp **dương**. Tập mọi tổ hợp có cả số âm nên không có phần tử nhỏ nhất khi tồn tại một tổ hợp khác $0$.

## 5. Cấu trúc đầy đủ của tập tổ hợp tuyến tính

Đặt $d=\gcd(a,b)$. Khi đó

$$
\boxed{L(a,b)=d\mathbb Z=\{dk\mid k\in\mathbb Z\}.}
$$

Nghĩa là những số tạo được từ $a,b$ bằng hệ số nguyên chính xác là các bội của gcd.

### 5.1. Chiều thứ nhất: tổ hợp nào cũng là bội của gcd

Do $d\mid a$ và $d\mid b$, quan sát ở mục 3 cho

$$
d\mid(ax+by).
$$

Suy ra $L(a,b)\subseteq d\mathbb Z$.

### 5.2. Chiều thứ hai: mọi bội của gcd đều tạo được

Bézout cho $au+bv=d$. Nhân với một số nguyên $k$ bất kỳ:

$$
a(ku)+b(kv)=kd.
$$

Do đó $kd\in L(a,b)$, suy ra $d\mathbb Z\subseteq L(a,b)$.

Hai chiều cho đẳng thức tập hợp cần chứng minh. Với $a=b=0$, đẳng thức cũng đúng nếu quy ước $d=0$, vì cả hai vế đều bằng $\{0\}$.

### 5.3. Ví dụ về những số có thể và không thể tạo ra

Với $a=12,b=18$, gcd là $6$, nên

$$
L(12,18)=\{\ldots,-12,-6,0,6,12,18,\ldots\}.
$$

- $42$ tạo được vì $6\mid42$; ví dụ $42=12\cdot2+18\cdot1$.
- $-30$ tạo được; ví dụ $-30=12(-1)+18(-1)$.
- $7$ không tạo được vì $6\nmid7$.
- $0$ luôn tạo được bằng các hệ số $0$, và thường còn nhiều cách khác.

Bài toán tìm hệ số có thể khó hơn kiểm tra chia hết, nhưng tiêu chuẩn tồn tại nghiệm chỉ cần gcd.

## 6. Các tính chất đóng của tổ hợp tuyến tính

Tập $L(a,b)$ chứa $0$, đóng dưới cộng, trừ và nhân với một số nguyên:

Nếu

$$
s=ax_1+by_1,\qquad t=ax_2+by_2,
$$

thì

$$
s+t=a(x_1+x_2)+b(y_1+y_2),
$$

$$
s-t=a(x_1-x_2)+b(y_1-y_2),
$$

và với $k\in\mathbb Z$,

$$
ks=a(kx_1)+b(ky_1).
$$

Những phép biến đổi này giữ ta bên trong tập tổ hợp tuyến tính. Đây là cơ sở để số dư của phép chia và các bước truy hồi của thuật toán Euclid vẫn biểu diễn được từ hai số ban đầu.

Một hệ quả là, với mọi $k\in\mathbb Z$,

$$
L(a,b)=L(a,b+ka).
$$

Thật vậy,

$$
ax+(b+ka)y=a(x+ky)+by,
$$

nên mọi tổ hợp bên phải đều thuộc tập bên trái. Chiều ngược lại có được từ $b=(b+ka)-ka$.

Vì tập tổ hợp có cùng phần tử dương nhỏ nhất,

$$
\gcd(a,b)=\gcd(a,b+ka).
$$

Phép đổi chỗ $a,b$ cũng giữ nguyên tập tổ hợp. Các bước “đổi chỗ” và “trừ một bội của số kia” giải thích tính bất biến của gcd trong thuật toán Euclid.

## 7. Tìm hệ số bằng Euclid và thế ngược

Xét $a=252,b=198$.

Thuật toán Euclid cho:

$$
\begin{aligned}
252&=198\cdot1+54,\\
198&=54\cdot3+36,\\
54&=36\cdot1+18,\\
36&=18\cdot2+0.
\end{aligned}
$$

Số dư khác $0$ cuối cùng là $18$, nên $\gcd(252,198)=18$.

Bắt đầu từ phương trình tạo ra $18$, thế ngược:

$$
18=54-36.
$$

Dùng $36=198-3\cdot54$:

$$
18=54-(198-3\cdot54)=4\cdot54-198.
$$

Dùng $54=252-198$:

$$
18=4(252-198)-198=4\cdot252-5\cdot198.
$$

Vậy một cặp hệ số là

$$
(u,v)=(4,-5).
$$

Thế ngược chuyển từ chứng minh tồn tại sang một phương pháp tính cụ thể. Mỗi lần thay số dư bằng hiệu của hai số trước đó, ta vẫn giữ một tổ hợp tuyến tính nguyên của $252$ và $198$.

## 8. Thuật toán Euclid mở rộng

Thay vì lưu các phép chia rồi thế ngược, ta có thể theo dõi hệ số ngay trong quá trình tính. Mỗi số dư $r_i$ được biểu diễn dưới dạng

$$
r_i=as_i+bt_i.
$$

Ban đầu:

$$
a=a\cdot1+b\cdot0,\qquad b=a\cdot0+b\cdot1.
$$

Nếu một bước có

$$
r_{i+1}=r_{i-1}-q_ir_i,
$$

thì

$$
s_{i+1}=s_{i-1}-q_is_i,\qquad
 t_{i+1}=t_{i-1}-q_it_i.
$$

Với ví dụ trên:

| Số dư $r_i$ | Hệ số $s_i$ của $252$ | Hệ số $t_i$ của $198$ | Kiểm tra |
|---|---|---|---|
| $252$ | $1$ | $0$ | $252=252$ |
| $198$ | $0$ | $1$ | $198=198$ |
| $54$ | $1$ | $-1$ | $54=252-198$ |
| $36$ | $-3$ | $4$ | $36=-3\cdot252+4\cdot198$ |
| $18$ | $4$ | $-5$ | $18=4\cdot252-5\cdot198$ |
| $0$ | $-11$ | $14$ | $0=-11\cdot252+14\cdot198$ |

Mã giả cho đầu vào không âm, không đồng thời bằng $0$:

```text
extendedGcd(a, b):
    require a >= 0 and b >= 0
    require a != 0 or b != 0

    oldR, r = a, b
    oldS, s = 1, 0
    oldT, t = 0, 1

    while r != 0:
        q = oldR div r

        oldR, r = r, oldR - q * r
        oldS, s = s, oldS - q * s
        oldT, t = t, oldT - q * t

    return oldR, oldS, oldT
```

Mỗi dòng cập nhật một cặp sử dụng **gán đồng thời**: toàn bộ vế phải được tính từ giá trị cũ của cặp đó. Khi chuyển sang một ngôn ngữ không hỗ trợ cách gán này, cần dùng biến tạm.

### 8.1. Bất biến và kết thúc

Trong suốt vòng lặp:

$$
\text{oldR}=a\cdot\text{oldS}+b\cdot\text{oldT},
$$

$$
\text{r}=a\cdot\text{s}+b\cdot\text{t}.
$$

Phép cập nhật giữ các đẳng thức này đúng. Đồng thời, các số dư không âm giảm theo quy tắc Euclid. Khi `r` bằng $0$, `oldR` là gcd và hai hệ số đi kèm tạo ra chính gcd đó.

Với hai đầu vào dương, số phép chia là $O(\log\max(a,b))$. Đây là số bước số học; chi phí trên từng bit của phép chia và các phép nhân không được coi là hằng số khi số có độ dài tùy ý.

### 8.2. Đầu vào âm và giới hạn kiểu dữ liệu

Có thể chạy thuật toán trên $|a|,|b|$. Nếu nó trả

$$
|a|u'+|b|v'=d,
$$

thì đổi dấu hệ số tương ứng để có hệ số cho $a,b$: khi $a<0$ lấy $u=-u'$, khi $a\ge0$ lấy $u=u'$, và tương tự với $v$.

Trong chương trình, cần xử lý riêng trường hợp cả hai bằng $0$. Cũng cần xét miền kiểu số: trị tuyệt đối của số nguyên nhỏ nhất có thể không biểu diễn được trong cùng kiểu, và các phép tính hệ số trung gian có thể tràn. Một gcd nhỏ không bảo đảm mọi phép nhân hệ số đều nhỏ. Khi cần độ lớn tùy ý trong Java, mô hình số nguyên chính xác như `BigInteger` phù hợp hơn kiểu số nguyên có giới hạn.

## 9. Phương trình tuyến tính nghiệm nguyên

Xét phương trình

$$
ax+by=c,
$$

với $a,b$ không đồng thời bằng $0$ và $d=\gcd(a,b)$.

**Tiêu chuẩn có nghiệm:**

$$
\boxed{ax+by=c\text{ có nghiệm nguyên}\quad\Longleftrightarrow\quad d\mid c.}
$$

### 9.1. Điều kiện cần

Vì $d\mid a$ và $d\mid b$, $d$ chia hết mọi tổ hợp $ax+by$. Nếu phương trình có nghiệm, $d\mid c$.

### 9.2. Điều kiện đủ

Nếu $c=dk$, chọn hệ số Bézout $au+bv=d$. Nhân với $k$:

$$
a(ku)+b(kv)=c.
$$

Vậy một nghiệm là

$$
x_0=ku,\qquad y_0=kv.
$$

### 9.3. Ví dụ tìm một nghiệm

Với

$$
252x+198y=90,
$$

vì $18\mid90$, phương trình có nghiệm nguyên. Từ

$$
252\cdot4+198(-5)=18,
$$

nhân với $5$ cho

$$
252\cdot20+198(-25)=90.
$$

Một nghiệm là $(20,-25)$. Đây chưa phải nghiệm duy nhất, cũng chưa chắc là nghiệm có hệ số nhỏ nhất theo một tiêu chí nào đó.

Nếu vế phải là $91$, phương trình không có nghiệm nguyên vì $18\nmid91$.

## 10. Mô tả tất cả nghiệm

Giả sử $(x_0,y_0)$ là một nghiệm của $ax+by=c$ và $d=\gcd(a,b)>0$. Khi đó mọi nghiệm được cho bởi

$$
\boxed{
x=x_0+\frac bd\,t,\qquad
y=y_0-\frac ad\,t,\qquad t\in\mathbb Z.
}
$$

Thay vào phương trình:

$$
a\left(x_0+\frac bd t\right)
+b\left(y_0-\frac ad t\right)
=ax_0+by_0=c.
$$

Hai phần thêm vào triệt tiêu, nên mọi cặp trong công thức đều là nghiệm.

Để hiểu vì sao không bỏ sót nghiệm khi $b\ne0$, lấy một nghiệm khác $(x,y)$. Đặt $a'=a/d,b'=b/d$. Ta có

$$
a'(x-x_0)+b'(y-y_0)=0,\qquad\gcd(a',b')=1.
$$

Bézout cho $a'u+b'v=1$. Nhân với $x-x_0$, rồi dùng việc $b'$ chia hết $a'(x-x_0)$, suy ra $b'\mid(x-x_0)$. Vậy $x-x_0=b't$ với một $t\in\mathbb Z$. Thế trở lại và khử $b'\ne0$ cho $y-y_0=-a't$.

Nếu $b=0$ thì $a\ne0$, phương trình bắt buộc $x=c/a$ khi $a\mid c$, còn $y$ tùy ý. Công thức tổng quát vẫn mô tả đúng vì $b/d=0$ và $a/d$ bằng $1$ hoặc $-1$.

Với ví dụ $252x+198y=90$, ta được

$$
x=20+11t,\qquad y=-25-14t.
$$

Chọn $t=-2$ cho nghiệm $(-2,3)$, và kiểm tra:

$$
252(-2)+198\cdot3=-504+594=90.
$$

Do các nghiệm được dịch chuyển theo một tham số nguyên, việc tìm nghiệm có giới hạn hoặc không âm trở thành bài toán tìm những giá trị $t$ thỏa các bất đẳng thức tương ứng.

## 11. Nghiệm nguyên không đồng nghĩa với nghiệm không âm

Đẳng thức Bézout cho phép hệ số âm. Điều này quan trọng khi mô hình thực tế chỉ cho phép số lượng không âm.

Ví dụ, phương trình

$$
6x+9y=3
$$

có nghiệm nguyên $x=-1,y=1$ vì $-6+9=3$. Nhưng không có nghiệm $x,y\ge0$: nếu ít nhất một biến dương, vế trái ít nhất là $6$, còn nếu cả hai bằng $0$ thì vế trái bằng $0$.

Với phương trình

$$
6x+9y=21,
$$

một nghiệm là $(2,1)$. Vì gcd bằng $3$, mọi nghiệm có dạng

$$
x=2+3t,\qquad y=1-2t.
$$

Đòi hỏi $x,y\ge0$ cho

$$
t\ge0,\qquad t\le0.
$$

Vậy chỉ $t=0$ phù hợp, nên nghiệm không âm duy nhất là $(2,1)$.

Trong bài toán đếm vật phẩm, phối hợp gói hoặc tạo tổng tiền từ các mệnh giá, điều kiện gcd chia hết là điều kiện cần cho nghiệm không âm nhưng chưa đủ. Cần áp dụng thêm các ràng buộc của mô hình.

## 12. Các hệ quả cơ bản về nguyên tố cùng nhau

### 12.1. Biểu diễn số $1$

Ta có

$$
\gcd(a,b)=1
\quad\Longleftrightarrow\quad
\exists u,v\in\mathbb Z:\ au+bv=1.
$$

Chiều thuận là Bézout. Ở chiều ngược, mọi ước chung dương phải chia hết $1$, nên chỉ có thể là $1$.

Hơn nữa, nếu gcd bằng $1$, mọi số nguyên $c$ đều là tổ hợp tuyến tính của $a,b$, vì nhân đẳng thức trên với $c$ cho

$$
a(cu)+b(cv)=c.
$$

### 12.2. Khử một thừa số trong quan hệ chia hết

Nếu

$$
\gcd(a,b)=1\quad\text{và}\quad a\mid bc,
$$

thì

$$
a\mid c.
$$

Thật vậy, chọn $au+bv=1$, rồi nhân với $c$:

$$
acu+bcv=c.
$$

Cả hai số hạng ở vế trái đều chia hết cho $a$: số hạng đầu hiển nhiên, số hạng sau do giả thiết $a\mid bc$. Vì vậy $a\mid c$.

Giả thiết nguyên tố cùng nhau là thiết yếu. Chẳng hạn $6\mid2\cdot3$, nhưng $6\nmid3$, vì $\gcd(6,2)=2$.

### 12.3. Nghịch đảo theo môđun

Với $m>1$, số nguyên $a$ có nghịch đảo nhân theo môđun $m$ khi và chỉ khi

$$
\gcd(a,m)=1.
$$

Nếu $au+mv=1$ thì lấy đồng dư theo $m$ cho

$$
au\equiv1\pmod m.
$$

Vậy $u$ là một nghịch đảo của $a$. Ngược lại, nếu $au\equiv1\pmod m$ thì tồn tại $k$ sao cho $au-mk=1$, nên gcd bằng $1$.

Ví dụ:

$$
17(-5)+43\cdot2=1.
$$

Do đó nghịch đảo của $17$ theo môđun $43$ là lớp của $-5$, có đại diện không âm là $38$:

$$
17\cdot38=646=43\cdot15+1.
$$

Hệ số Bézout âm không làm kết quả sai. Khi muốn đại diện trong $\{0,1,\ldots,m-1\}$, chỉ cần chuẩn hóa hệ số theo môđun dương $m$.

## 13. Mở rộng sang nhiều số nguyên

Với $a_1,\ldots,a_n$ không đồng thời bằng $0$, tồn tại các hệ số nguyên $x_1,\ldots,x_n$ sao cho

$$
\gcd(a_1,\ldots,a_n)=a_1x_1+\cdots+a_nx_n.
$$

Có thể xây dựng bằng cách ghép từng cặp. Ví dụ, trước hết tìm

$$
g=\gcd(a_1,a_2)=a_1u+a_2v,
$$

rồi tìm

$$
d=\gcd(g,a_3)=gs+a_3t.
$$

Thế biểu diễn của $g$ vào cho

$$
d=a_1(us)+a_2(vs)+a_3t.
$$

Tập mọi tổ hợp tuyến tính nguyên của các số ban đầu chính là các bội của gcd chung.

Cần phân biệt gcd chung bằng $1$ với nguyên tố cùng nhau từng đôi. Ví dụ:

$$
\gcd(6,10,15)=1,
$$

và

$$
6+10-15=1.
$$

Nhưng các gcd từng đôi là $2,3,5$, đều lớn hơn $1$. Biểu diễn số $1$ bằng tổ hợp của cả ba số không có nghĩa mọi cặp trong chúng đều nguyên tố cùng nhau.

## 14. Những lỗi thường gặp

| Lập luận sai | Điều cần thay đổi |
|---|---|
| “Một tổ hợp tuyến tính dương là gcd.” | Gcd là tổ hợp dương nhỏ nhất; hoặc cần kiểm tra nó còn chia hết cả hai số ban đầu. |
| “Mọi hệ số Bézout phải không âm.” | Hệ số được phép là số nguyên âm. |
| “Gcd chia hết vế phải nên có nghiệm không âm.” | Điều kiện chỉ bảo đảm nghiệm nguyên; cần xét thêm bất đẳng thức. |
| “Hệ số Bézout là duy nhất.” | Thường có vô hạn cặp, được liên hệ bởi tham số nghiệm. |
| “Có thể khử $b$ từ $a\mid bc$ mà không cần điều kiện.” | Cần giả thiết phù hợp, chẳng hạn $\gcd(a,b)=1$. |
| “Gcd của nhiều số bằng $1$ thì chúng nguyên tố cùng nhau từng đôi.” | Xét phản ví dụ $6,10,15$. |
| “Gcd nhỏ nên mọi biến trung gian của Euclid mở rộng đều nhỏ.” | Cần phân tích miền kiểu số và phép tính hệ số trung gian riêng. |

## 15. Bài tập tự kiểm tra

### Bài 1: Tìm hệ số Bézout

Tìm $u,v\in\mathbb Z$ sao cho

$$
84u+30v=\gcd(84,30).
$$

**Lời giải:**

$$
84=30\cdot2+24,\qquad30=24+6,\qquad24=6\cdot4.
$$

Vậy gcd bằng $6$. Thế ngược:

$$
6=30-24=30-(84-2\cdot30)=-84+3\cdot30.
$$

Một cặp hệ số là $u=-1,v=3$.

### Bài 2: Kiểm tra khả năng biểu diễn

Những số nào trong $15,42,100$ là tổ hợp tuyến tính nguyên của $84$ và $30$?

**Lời giải:** Gcd bằng $6$, nên một số biểu diễn được khi và chỉ khi chia hết cho $6$. Chỉ có $42$ phù hợp. Nhân đẳng thức Bézout ở bài 1 với $7$ cho

$$
42=84(-7)+30\cdot21.
$$

### Bài 3: Tìm tất cả nghiệm

Giải trong số nguyên phương trình

$$
14x+21y=35.
$$

**Lời giải:** Gcd bằng $7$ và $7\mid35$. Một nghiệm là $(x_0,y_0)=(1,1)$. Mọi nghiệm là

$$
x=1+3t,\qquad y=1-2t,\qquad t\in\mathbb Z.
$$

Nếu thêm $x,y\ge0$ thì chỉ $t=0$ phù hợp.

### Bài 4: Tìm nghịch đảo môđun

Tìm nghịch đảo của $7$ theo môđun $26$.

**Lời giải:**

$$
7\cdot15+26(-4)=105-104=1.
$$

Vậy nghịch đảo chuẩn là $15$. Có thể kiểm tra bằng $7\cdot15\equiv1\pmod{26}$.

### Bài 5: Phân tích một chứng nhận

Một chương trình trả $d=17,u=3,v=-4$ cho đầu vào $35,22$, vì $35\cdot3+22(-4)=17$. Có thể kết luận gcd là $17$ không?

**Lời giải:** Không. Mặc dù đẳng thức đúng, $17$ không chia hết $35$ hoặc $22$. Để chứng nhận gcd, cần cả điều kiện ước chung và biểu diễn Bézout. Gcd thực tế là $1$.

### Bài 6: Chứng minh tập tổ hợp không đổi

Chứng minh $L(a,b)=L(a-qb,b)$ với mọi $q\in\mathbb Z$, rồi suy ra một bước của thuật toán Euclid bảo toàn gcd.

**Lời giải:** Ta có

$$
(a-qb)x+by=ax+b(y-qx),
$$

nên tổ hợp của $a-qb,b$ là tổ hợp của $a,b$. Ngược lại, dùng $a=(a-qb)+qb$ để biểu diễn mọi tổ hợp của $a,b$ từ cặp mới. Hai tập bằng nhau nên có cùng phần tử dương nhỏ nhất khi cặp không đồng thời bằng $0$.

## 16. Những điểm cần giữ trong lập luận

Đẳng thức Bézout nói rằng gcd có thể được biểu diễn bằng hệ số nguyên. Khi kết hợp với việc mọi ước chung đều chia hết mọi tổ hợp tuyến tính, nó cho mô tả đầy đủ $L(a,b)=\gcd(a,b)\mathbb Z$.

Từ đó, một bài toán tưởng như phải thử nhiều hệ số có thể được chuyển thành kiểm tra chia hết, rồi xây dựng nghiệm bằng Euclid mở rộng. Sau khi có nghiệm nguyên, các yêu cầu về không âm, giới hạn tài nguyên hoặc đại diện môđun cần được bổ sung theo đúng ý nghĩa bài toán. Sự phân biệt này giúp dùng Bézout như một công cụ chứng minh và thiết kế thuật toán chính xác.