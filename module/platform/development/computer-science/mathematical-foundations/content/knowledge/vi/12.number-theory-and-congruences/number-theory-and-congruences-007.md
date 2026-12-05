# Phương trình Diophantine tuyến tính

Một phương trình Diophantine là phương trình mà ta tìm nghiệm nguyên, tức các ẩn phải nhận giá trị trong tập số nguyên. Dạng tuyến tính hai ẩn cơ bản là:

\[
ax+by=c
\]

trong đó \(a,b,c\in\mathbb{Z}\), còn \(x,y\) là các ẩn cần tìm trong \(\mathbb{Z}\). Khác với việc giải phương trình trên số thực, một phương trình có vô số nghiệm thực vẫn có thể không có nghiệm nguyên nào.

Điều kiện quyết định sự tồn tại nghiệm nguyên được mô tả bằng ước chung lớn nhất của hai hệ số. Nếu \(a,b\) không đồng thời bằng 0 và \(d=\gcd(|a|,|b|)\), phương trình có nghiệm nguyên khi và chỉ khi \(d\mid c\). Khi có nghiệm, thuật toán Euclid mở rộng tìm được một nghiệm riêng; từ nghiệm đó ta mô tả toàn bộ nghiệm bằng một tham số nguyên.

Phương trình Diophantine tuyến tính xuất hiện trong các bài toán phân chia số lượng nguyên, phối hợp tài nguyên, lịch chu kỳ và đồng dư. Bài học này trình bày điều kiện có nghiệm, cách tìm nghiệm bằng Euclid mở rộng, công thức nghiệm tổng quát, điều kiện nghiệm không âm và mối liên hệ với đồng dư.

## 1. Phát biểu bài toán và nghiệm nguyên

Xét phương trình:

\[
ax+by=c,\qquad a,b,c\in\mathbb{Z}
\]

Một cặp \((x,y)\in\mathbb{Z}^2\) là **nghiệm nguyên** nếu thay vào phương trình ta thu được đẳng thức đúng.

Ví dụ, với:

\[
6x+9y=30
\]

cặp \((2,2)\) là nghiệm vì:

\[
6\cdot2+9\cdot2=12+18=30
\]

Cặp \((1,2)\) không phải nghiệm vì \(6+18=24\ne30\).

Ta phân biệt ba miền nghiệm thường gặp:

- **Nghiệm nguyên:** \(x,y\in\mathbb{Z}\), cho phép số âm, số 0 và số dương.
- **Nghiệm nguyên không âm:** \(x,y\in\mathbb{Z}_{\ge0}\).
- **Nghiệm nguyên dương:** \(x,y\in\mathbb{Z}_{>0}\).

Điều kiện có nghiệm nguyên không tự động bảo đảm có nghiệm không âm hoặc nghiệm dương. Sau khi tìm nghiệm nguyên tổng quát, ta cần áp dụng thêm các bất đẳng thức tương ứng để lọc nghiệm.

### 1.1. Vì sao gọi là tuyến tính?

Phương trình \(ax+by=c\) là tuyến tính vì mỗi ẩn chỉ xuất hiện ở lũy thừa bậc nhất, không có tích \(xy\), bình phương hoặc hàm phi tuyến của ẩn.

Ví dụ tuyến tính:

\[
7x-5y=12
\]

Các biểu thức \(7x\), \(-5y\) đều có bậc một theo ẩn.

Ví dụ không tuyến tính:

\[
x^2+3y=10,\qquad xy=12
\]

Các phương trình này có thể là Diophantine nếu yêu cầu nghiệm nguyên, nhưng không thuộc dạng tuyến tính hai ẩn đang xét.

## 2. Ước chung lớn nhất và điều kiện có nghiệm

Với hai số nguyên \(a,b\) không đồng thời bằng 0, đặt:

\[
d=\gcd(|a|,|b|)>0
\]

Theo định nghĩa, \(d\) chia hết cả \(a\) và \(b\). Do đó, với mọi \(x,y\in\mathbb{Z}\), ta có:

\[
d\mid ax,\qquad d\mid by
\]

suy ra:

\[
d\mid(ax+by)
\]

Nếu \(ax+by=c\), thì bắt buộc:

\[
d\mid c
\]

Đây là điều kiện cần để phương trình có nghiệm nguyên.

Điều đáng chú ý là điều kiện này cũng đủ: nếu \(d\mid c\), định lý Bézout bảo đảm tồn tại \(u,v\in\mathbb{Z}\) sao cho:

\[
au+bv=d
\]

Nhân hai vế với \(c/d\), ta thu được:

\[
a\left(u\frac{c}{d}\right)+
b\left(v\frac{c}{d}\right)=c
\]

Vì \(d\mid c\), các số \(u(c/d)\) và \(v(c/d)\) đều là số nguyên. Chúng tạo thành một nghiệm nguyên.

Vậy ta có định lý quan trọng:

**Định lý có nghiệm.** Nếu \(a,b\) không đồng thời bằng 0 và \(d=\gcd(|a|,|b|)\), thì:

\[
ax+by=c
\]

có nghiệm nguyên khi và chỉ khi:

\[
\boxed{d\mid c}
\]

### 2.1. Ví dụ không có nghiệm nguyên

Xét:

\[
14x+21y=10
\]

Ta có:

\[
d=\gcd(14,21)=7
\]

Nhưng \(7\nmid10\). Vì vậy phương trình không có nghiệm nguyên.

Không cần thử các giá trị của \(x,y\). Điều kiện chia hết đã đủ để kết luận.

### 2.2. Ví dụ có nghiệm nguyên

Xét:

\[
15x+21y=12
\]

Ta có:

\[
d=\gcd(15,21)=3
\]

Vì \(3\mid12\), phương trình có nghiệm nguyên. Để tìm một nghiệm cụ thể, ta dùng thuật toán Euclid mở rộng ở phần tiếp theo.

## 3. Thuật toán Euclid và định lý Bézout

Thuật toán Euclid tìm ước chung lớn nhất bằng cách thay một cặp số bằng số nhỏ hơn và số dư của phép chia. Với \(a,b\) dương và \(a\ge b\), ta liên tục thực hiện:

\[
a=bq+r,\qquad 0\le r<b
\]

Sau mỗi bước:

\[
\gcd(a,b)=\gcd(b,r)
\]

Quá trình kết thúc khi số dư bằng 0. Số dư khác 0 cuối cùng là ƯCLN.

Ví dụ:

\[
\begin{aligned}
21&=1\cdot15+6\\
15&=2\cdot6+3\\
6&=2\cdot3+0
\end{aligned}
\]

Do đó:

\[
\gcd(21,15)=3
\]

**Định lý Bézout** khẳng định rằng với hai số nguyên \(a,b\) không đồng thời bằng 0, tồn tại các số nguyên \(u,v\) sao cho:

\[
au+bv=\gcd(|a|,|b|)
\]

Các hệ số \(u,v\) được gọi là hệ số Bézout. Thuật toán Euclid mở rộng tìm đồng thời ƯCLN và hai hệ số này.

### 3.1. Thế ngược để tìm hệ số Bézout

Từ phép chia Euclid:

\[
\begin{aligned}
21&=1\cdot15+6\\
15&=2\cdot6+3
\end{aligned}
\]

Ta biểu diễn số dư cuối khác 0 theo các số trước:

\[
3=15-2\cdot6
\]

Thay \(6=21-15\):

\[
\begin{aligned}
3&=15-2(21-15)\\
 &=3\cdot15-2\cdot21
\end{aligned}
\]

Vậy:

\[
3\cdot15+(-2)\cdot21=3
\]

Ta đã tìm được hệ số Bézout \(u=3\), \(v=-2\).

Phương pháp thế ngược phù hợp khi số bước Euclid ít. Với số lớn, có thể cập nhật các hệ số ngay trong từng vòng lặp thay vì phải viết lại toàn bộ chuỗi thế ngược.

### 3.2. Thuật toán Euclid mở rộng dạng lặp

Một phiên bản cho đầu vào không âm \(A,B\), không đồng thời bằng 0:

~~~text
extendedGcd(A, B):
    oldR = A
    r = B
    oldS = 1
    s = 0
    oldT = 0
    t = 1

    while r != 0:
        q = oldR // r

        (oldR, r) = (r, oldR - q * r)
        (oldS, s) = (s, oldS - q * s)
        (oldT, t) = (t, oldT - q * t)

    return (oldR, oldS, oldT)
~~~

Kết quả trả về \((d,u,v)\) thỏa mãn:

\[
Au+Bv=d=\gcd(A,B)
\]

Nếu hệ số ban đầu có thể âm, chạy thuật toán với \(A=|a|\), \(B=|b|\), rồi đổi dấu các hệ số Bézout tương ứng:

\[
u_a=
\begin{cases}
u,&a\ge0\\
-u,&a<0
\end{cases}
\qquad
v_b=
\begin{cases}
v,&b\ge0\\
-v,&b<0
\end{cases}
\]

Khi đó \(a u_a+b v_b=d\). Nếu một hệ số bằng 0, việc đổi dấu không ảnh hưởng đến đẳng thức.

Thuật toán Euclid mở rộng có thời gian chạy tăng theo số chữ số của đầu vào; số bước chia Euclid là \(O(\log \min(A,B))\) khi cả hai số dương. Đây là một thuật toán hiệu quả để tính ƯCLN và tìm nghịch đảo modulo.

## 4. Tìm một nghiệm riêng

Giả sử:

\[
d=\gcd(|a|,|b|),\qquad d\mid c
\]

Dùng Euclid mở rộng, tìm \(u,v\in\mathbb{Z}\) sao cho:

\[
au+bv=d
\]

Nhân với \(c/d\), ta có:

\[
a\left(u\frac{c}{d}\right)+
b\left(v\frac{c}{d}\right)=c
\]

Do đó một nghiệm riêng là:

\[
\boxed{x_0=u\frac{c}{d},\qquad
y_0=v\frac{c}{d}}
\]

Nghiệm riêng không nhất thiết là nghiệm dương hoặc không âm. Nó chỉ là điểm bắt đầu để tạo toàn bộ nghiệm nguyên.

### 4.1. Ví dụ đầy đủ: giải \(15x+21y=12\)

Ta đã có:

\[
3=3\cdot15-2\cdot21
\]

Ở đây \(d=3\), \(c/d=12/3=4\). Nhân đẳng thức Bézout với 4:

\[
12=12\cdot15-8\cdot21
\]

Vì vậy một nghiệm riêng là:

\[
(x_0,y_0)=(12,-8)
\]

Kiểm tra:

\[
15\cdot12+21\cdot(-8)=180-168=12
\]

Nghiệm này đúng, dù \(y_0\) âm. Ta sẽ thấy có nhiều nghiệm nguyên khác bằng cách thay đổi một tham số.

## 5. Công thức nghiệm nguyên tổng quát

Giả sử \(d=\gcd(|a|,|b|)>0\) và phương trình có một nghiệm riêng \((x_0,y_0)\). Khi đó **tất cả nghiệm nguyên** được cho bởi:

\[
\boxed{
\begin{aligned}
x&=x_0+\frac{b}{d}t\\
y&=y_0-\frac{a}{d}t
\end{aligned}
\qquad t\in\mathbb{Z}
}
\]

Tham số \(t\) chạy qua mọi số nguyên.

### 5.1. Kiểm tra công thức

Thay nghiệm tổng quát vào vế trái:

\[
\begin{aligned}
ax+by
&=a\left(x_0+\frac{b}{d}t\right)
+b\left(y_0-\frac{a}{d}t\right)\\
&=ax_0+by_0
+\frac{ab}{d}t-\frac{ab}{d}t\\
&=ax_0+by_0\\
&=c
\end{aligned}
\]

Hai phần chứa \(t\) triệt tiêu nhau, nên mọi \(t\in\mathbb{Z}\) đều tạo ra một nghiệm.

### 5.2. Vì sao công thức chứa mọi nghiệm?

Giả sử \((x,y)\) là một nghiệm bất kỳ. Trừ phương trình của nghiệm riêng:

\[
a(x-x_0)+b(y-y_0)=0
\]

Đặt:

\[
\Delta x=x-x_0,\qquad
\Delta y=y-y_0
\]

Ta có:

\[
a\Delta x+b\Delta y=0
\]

Chia cho \(d\), đặt \(a'=a/d\), \(b'=b/d\):

\[
a'\Delta x=-b'\Delta y
\]

Vì \(\gcd(|a'|,|b'|)=1\), suy ra \(b'\mid\Delta x\) và \(a'\mid\Delta y\). Do đó tồn tại \(t\in\mathbb{Z}\) sao cho:

\[
\Delta x=b't,\qquad \Delta y=-a't
\]

Thay lại:

\[
x=x_0+\frac{b}{d}t,\qquad
y=y_0-\frac{a}{d}t
\]

Vậy mọi nghiệm đều nằm trong công thức đã nêu.

### 5.3. Viết toàn bộ nghiệm của ví dụ

Với phương trình:

\[
15x+21y=12
\]

ta có \(d=3\) và nghiệm riêng \((12,-8)\). Vì vậy:

\[
\boxed{
x=12+7t,\qquad y=-8-5t,\quad t\in\mathbb{Z}
}
\]

Một số giá trị:

| \(t\) | \(x\) | \(y\) | Kiểm tra |
|---:|---:|---:|---|
| \(-2\) | \(-2\) | \(2\) | \(-30+42=12\) |
| \(-1\) | \(5\) | \(-3\) | \(75-63=12\) |
| \(0\) | \(12\) | \(-8\) | \(180-168=12\) |
| \(1\) | \(19\) | \(-13\) | \(285-273=12\) |

Bảng chỉ minh họa một số nghiệm. Công thức với \(t\in\mathbb{Z}\) mới là mô tả đầy đủ.

## 6. Trường hợp hệ số bằng 0

Công thức nghiệm tổng quát vẫn dùng được nếu đúng một trong hai hệ số bằng 0, miễn là \(a,b\) không đồng thời bằng 0.

### 6.1. Trường hợp \(a=0\), \(b\ne0\)

Phương trình trở thành:

\[
by=c
\]

Có nghiệm nguyên khi và chỉ khi \(b\mid c\). Khi đó \(y=c/b\), còn \(x\) tùy ý:

\[
x=t,\qquad y=\frac cb,\quad t\in\mathbb{Z}
\]

Với công thức tổng quát, \(d=|b|\), nên \(b/d\) bằng 1 hoặc -1 và \(a/d=0\). Công thức cũng mô tả đúng mọi nghiệm.

### 6.2. Trường hợp \(b=0\), \(a\ne0\)

Tương tự:

\[
ax=c
\]

có nghiệm nguyên khi và chỉ khi \(a\mid c\). Khi đó:

\[
x=\frac ca,\qquad y=t,\quad t\in\mathbb{Z}
\]

### 6.3. Trường hợp \(a=b=0\)

Phương trình là:

\[
0=c
\]

- Nếu \(c=0\), mọi cặp \((x,y)\in\mathbb{Z}^2\) đều là nghiệm.
- Nếu \(c\ne0\), phương trình vô nghiệm.

Trường hợp này phải được tách riêng vì \(\gcd(0,0)\) không được dùng làm số \(d>0\) trong định lý và công thức phía trên.

## 7. Nghiệm không âm và nghiệm dương

Trong ứng dụng, \(x,y\) thường biểu diễn số lượng sản phẩm, số chuyến hoặc số đơn vị tài nguyên. Khi đó nghiệm âm không có ý nghĩa, nên cần thêm điều kiện \(x,y\ge0\) hoặc \(x,y>0\).

Ta bắt đầu từ nghiệm tổng quát:

\[
x=x_0+\frac bd t,\qquad
y=y_0-\frac ad t
\]

Sau đó giải hệ bất đẳng thức theo tham số nguyên \(t\).

### 7.1. Ví dụ tìm nghiệm không âm

Xét:

\[
6x+9y=30,\qquad x,y\in\mathbb{Z}_{\ge0}
\]

Ta có \(d=3\), và chia cả phương trình cho 3:

\[
2x+3y=10
\]

Một nghiệm riêng là \((-10,10)\), vì:

\[
2(-10)+3(10)=10
\]

Công thức nghiệm:

\[
x=-10+3t,\qquad y=10-2t,\quad t\in\mathbb{Z}
\]

Điều kiện không âm:

\[
-10+3t\ge0
\Rightarrow t\ge\frac{10}{3}
\]

\[
10-2t\ge0
\Rightarrow t\le5
\]

Vì \(t\) là số nguyên, ta có \(t\in\{4,5\}\).

- Với \(t=4\): \((x,y)=(2,2)\).
- Với \(t=5\): \((x,y)=(5,0)\).

Vậy phương trình có đúng hai nghiệm nguyên không âm:

\[
\boxed{(x,y)=(2,2)\quad\text{hoặc}\quad(5,0)}
\]

Nếu yêu cầu \(x,y>0\), chỉ giữ nghiệm \((2,2)\).

### 7.2. Ví dụ số lượng hai loại gói hàng

Một kho cần đóng đúng 31 sản phẩm vào các gói loại A có 4 sản phẩm và loại B có 7 sản phẩm. Gọi \(x,y\) lần lượt là số gói A và B. Ta có:

\[
4x+7y=31,\qquad x,y\in\mathbb{Z}_{\ge0}
\]

Vì \(\gcd(4,7)=1\), phương trình có nghiệm nguyên. Ta nhận thấy:

\[
31=4\cdot6+7\cdot1
\]

nên \((6,1)\) là nghiệm không âm.

Công thức nghiệm tổng quát có dạng:

\[
x=6+7t,\qquad y=1-4t,\quad t\in\mathbb{Z}
\]

Điều kiện \(x\ge0\) cho \(t\ge0\) (vì \(t\le-1\) sẽ làm \(x<0\)). Điều kiện \(y\ge0\) cho \(t\le0\). Do đó \(t=0\) là lựa chọn duy nhất.

Vậy chỉ có cách đóng 6 gói loại A và 1 gói loại B.

## 8. Liên hệ với đồng dư tuyến tính

Một đồng dư tuyến tính có dạng:

\[
ax\equiv c\pmod m
\]

với \(m>0\). Theo định nghĩa đồng dư:

\[
ax\equiv c\pmod m
\iff m\mid(ax-c)
\]

Điều này tương đương với việc tồn tại \(y\in\mathbb{Z}\) sao cho:

\[
ax-c=my
\]

hay:

\[
ax-my=c
\]

Đây là một phương trình Diophantine tuyến tính theo hai ẩn \(x,y\).

Vì vậy, với \(m>0\), đồng dư:

\[
ax\equiv c\pmod m
\]

có nghiệm khi và chỉ khi:

\[
\boxed{\gcd(|a|,m)\mid c}
\]

Nếu \(d=\gcd(|a|,m)\) và \(x_0\) là nghiệm của phương trình Diophantine tương ứng, các nghiệm \(x\) của đồng dư tạo thành một lớp dư duy nhất modulo \(m/d\):

\[
x\equiv x_0\pmod{m/d}
\]

### 8.1. Ví dụ giải đồng dư bằng ƯCLN

Giải:

\[
15x\equiv12\pmod{21}
\]

Ta có:

\[
d=\gcd(15,21)=3
\]

Vì \(3\mid12\), đồng dư có nghiệm. Chia hệ số, vế phải và mô-đun cho 3:

\[
5x\equiv4\pmod7
\]

Nghịch đảo của 5 modulo 7 là 3 vì:

\[
5\cdot3=15\equiv1\pmod7
\]

Nhân hai vế với 3:

\[
x\equiv12\equiv5\pmod7
\]

Vậy tất cả nghiệm là:

\[
\boxed{x=5+7t,\quad t\in\mathbb{Z}}
\]

Kết quả này cũng phù hợp với phương trình Diophantine:

\[
15x+21y=12
\]

có nghiệm tổng quát \(x=12+7t\), tức \(x\equiv5\pmod7\).

### 8.2. Trường hợp hệ số có nghịch đảo modulo

Nếu:

\[
\gcd(a,m)=1
\]

thì \(a\) có nghịch đảo modulo \(m\). Đồng dư:

\[
ax\equiv c\pmod m
\]

có nghiệm duy nhất modulo \(m\):

\[
x\equiv a^{-1}c\pmod m
\]

Nếu ƯCLN lớn hơn 1, đồng dư vẫn có thể có nghiệm khi ƯCLN chia \(c\), nhưng cần chia hệ số, vế phải và mô-đun cho ƯCLN trước khi tìm nghịch đảo của hệ số đã rút gọn. Không được tự ý nhân với nghịch đảo của \(a\) khi \(a\) không khả nghịch modulo \(m\).

## 9. Phương trình nhiều ẩn

Ý tưởng ƯCLN cũng mở rộng cho phương trình:

\[
a_1x_1+a_2x_2+\cdots+a_nx_n=c
\]

với các hệ số và ẩn nguyên. Nếu các hệ số không đồng thời bằng 0, điều kiện có nghiệm nguyên là:

\[
\gcd(|a_1|,\ldots,|a_n|)\mid c
\]

Có thể chứng minh bằng cách áp dụng định lý Bézout cho nhiều số, hoặc lặp Euclid mở rộng để kết hợp các hệ số.

Ví dụ:

\[
6x+10y+15z=1
\]

Ta có:

\[
\gcd(6,10,15)=1
\]

nên phương trình có nghiệm nguyên. Thật vậy:

\[
6(-4)+10(1)+15(1)=1
\]

vì vậy \((x,y,z)=(-4,1,1)\) là một nghiệm.

Với nhiều ẩn, mô tả toàn bộ nghiệm cần nhiều tham số hơn và không còn chỉ là một công thức một tham số như trường hợp hai ẩn. Tuy nhiên, điều kiện ƯCLN vẫn là phép kiểm tra đầu tiên.

## 10. Ứng dụng trong mô hình hóa bài toán nguyên

Phương trình Diophantine tuyến tính phù hợp với bài toán có các lựa chọn số lượng nguyên.

### 10.1. Ghép các đơn vị đóng gói

Nếu một loại hộp chứa \(a\) sản phẩm, loại khác chứa \(b\) sản phẩm và cần đóng đúng \(c\) sản phẩm, ta lập:

\[
ax+by=c
\]

Trong đó \(x,y\) là số hộp của từng loại và thường phải thỏa \(x,y\ge0\). ƯCLN cho biết tổng \(c\) có tương thích với kích thước đóng gói hay không. Nghiệm tổng quát cho phép liệt kê mọi cách phối hợp.

### 10.2. Đồng bộ chu kỳ

Nếu hai sự kiện lặp theo các chu kỳ nguyên \(a,b\), điều kiện thời điểm trùng có thể được mô hình hóa bằng:

\[
ax-by=c
\]

Việc có nghiệm nguyên cho biết có thể tìm được hai số chu kỳ sao cho chênh lệch đạt giá trị yêu cầu. Nếu các biến còn phải không âm, cần kiểm tra thêm giới hạn thời gian.

### 10.3. Số học modular và mật mã

Đồng dư tuyến tính xuất hiện khi tính nghịch đảo modulo, giải các điều kiện phần dư và thao tác với số nguyên modulo \(m\). Euclid mở rộng vừa cho ƯCLN vừa cung cấp hệ số Bézout; khi ƯCLN bằng 1, một hệ số chính là nghịch đảo modulo cần tìm.

Đây là một thành phần cơ bản trong số học modular. Trong ứng dụng mật mã, các phép toán này thường được dùng cùng những kiến thức khác về số nguyên tố, phân tích thừa số và cấu trúc modulo.

## 11. Quy trình giải phương trình Diophantine tuyến tính

Với phương trình \(ax+by=c\), có thể thực hiện theo trình tự:

1. **Xác định miền nghiệm:** cần nghiệm nguyên, không âm hay dương?
2. **Xử lý trường hợp đặc biệt:** nếu \(a=b=0\), xét riêng \(c=0\) và \(c\ne0\).
3. **Tính ƯCLN:** đặt \(d=\gcd(|a|,|b|)\).
4. **Kiểm tra điều kiện có nghiệm:** nếu \(d\nmid c\), kết luận vô nghiệm nguyên.
5. **Dùng Euclid mở rộng:** tìm \(u,v\) sao cho \(au+bv=d\).
6. **Tạo nghiệm riêng:** đặt \(x_0=u(c/d)\), \(y_0=v(c/d)\).
7. **Viết nghiệm tổng quát:** dùng \(x=x_0+(b/d)t\), \(y=y_0-(a/d)t\), \(t\in\mathbb{Z}\).
8. **Áp dụng ràng buộc:** giải bất đẳng thức theo \(t\) nếu cần nghiệm không âm hoặc dương.
9. **Kiểm tra:** thay nghiệm riêng hoặc các nghiệm được chọn vào phương trình ban đầu.

Một bảng kiểm nhanh:

| Câu hỏi | Điều cần xác nhận |
|---|---|
| Hệ số có đồng thời bằng 0 không? | Nếu có, xử lý phương trình \(0=c\) riêng |
| ƯCLN là bao nhiêu? | \(d=\gcd(|a|,|b|)>0\) |
| Điều kiện có nghiệm? | \(d\mid c\) |
| Đã tìm hệ số Bézout? | \(au+bv=d\) |
| Nghiệm riêng có đúng? | \(ax_0+by_0=c\) |
| Nghiệm tổng quát có đủ? | Tham số \(t\) chạy trên toàn bộ \(\mathbb{Z}\) |
| Ràng buộc dấu đã xét? | Giữ lại đúng các giá trị \(t\) thỏa điều kiện |
| Kết quả đã kiểm tra? | Thay vào phương trình gốc |

## 12. Những lỗi thường gặp

1. **Chỉ giải trên số thực:** tìm được nghiệm thực không có nghĩa là tìm được nghiệm nguyên.
2. **Bỏ qua điều kiện ƯCLN:** nếu \(d\nmid c\), không có nghiệm nguyên; thử nhiều cặp số không thay thế được chứng minh này.
3. **Dùng ƯCLN có dấu:** \(d\) được chọn dương, tức \(\gcd(|a|,|b|)>0\) khi hai hệ số không đồng thời bằng 0.
4. **Quên đổi dấu hệ số Bézout:** nếu chạy Euclid với \(|a|,|b|\), cần điều chỉnh dấu để thu được \(au+bv=d\) cho hệ số ban đầu.
5. **Chỉ nêu một nghiệm:** một nghiệm riêng không phải toàn bộ nghiệm; cần viết công thức tham số.
6. **Dùng sai dấu trong nghiệm tổng quát:** công thức chuẩn là \(x=x_0+(b/d)t\), \(y=y_0-(a/d)t\).
7. **Giới hạn tham số sai:** với nghiệm không âm, phải giải đồng thời cả hai bất đẳng thức theo \(t\), rồi chỉ giữ giá trị nguyên.
8. **Nhầm điều kiện đồng dư:** chỉ được chia đồng dư cho ƯCLN khi ƯCLN chia vế phải; sau khi chia, mô-đun cũng phải chia theo.
9. **Bỏ qua trường hợp hệ số bằng 0:** nếu cả hai hệ số bằng 0, cần xét trực tiếp \(0=c\).

## Kết luận

Phương trình Diophantine tuyến tính \(ax+by=c\) có nghiệm nguyên khi và chỉ khi ƯCLN của \(|a|\) và \(|b|\) chia hết \(c\), với điều kiện hai hệ số không đồng thời bằng 0. Định lý Bézout và thuật toán Euclid mở rộng cung cấp một nghiệm riêng; từ đó mọi nghiệm nguyên được biểu diễn bằng một tham số nguyên.

Khi bài toán yêu cầu nghiệm không âm hoặc dương, cần áp dụng các điều kiện dấu lên công thức tổng quát. Khi chuyển sang đồng dư tuyến tính, cùng điều kiện ƯCLN quyết định khả năng có nghiệm và cho phép rút gọn mô-đun. Đây là nền tảng để giải các bài toán số lượng nguyên, đồng bộ chu kỳ và phép toán số học modular trong khoa học máy tính.
