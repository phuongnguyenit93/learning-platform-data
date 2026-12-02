# Phương trình Diophantine tuyến tính

Một phương trình có thể dễ giải trên số thực nhưng không có nghiệm nguyên. Chẳng hạn, \(4x+6y=3\) có vô số nghiệm thực, nhưng không có nghiệm nguyên vì vế trái luôn chẵn. Khi số ẩn biểu diễn số gói, số lần thực hiện thao tác hoặc số đơn vị tài nguyên, điều kiện nguyên là một phần của bài toán.

Phương trình Diophantine tuyến tính giúp mô hình hóa những ràng buộc đó. Với hai ẩn, ta có một quy trình hoàn chỉnh: dùng ước chung lớn nhất để kiểm tra khả năng có nghiệm, dùng Euclid mở rộng tìm một nghiệm, mô tả mọi nghiệm bằng một tham số nguyên, rồi áp dụng các ràng buộc của mô hình.

## 1. Phương trình và miền nghiệm

Phương trình Diophantine là phương trình mà các nghiệm cần tìm thuộc số nguyên. Trong bài này, dạng trung tâm là:

\[
\boxed{ax+by=c},
\qquad a,b,c\in\mathbb Z,
\qquad x,y\in\mathbb Z.
\]

Nó là **tuyến tính** vì các ẩn chỉ xuất hiện ở bậc nhất, không có tích \(xy\), lũy thừa \(x^2\) hoặc các hàm phi tuyến của ẩn.

Các ví dụ:

- \(6x+9y=30\): tuyến tính, hai ẩn.
- \(4x-7y=1\): tuyến tính, hệ số có thể âm.
- \(2x+3y+5z=11\): tuyến tính, ba ẩn.
- \(x^2+y^2=z^2\): Diophantine nhưng không tuyến tính.

Cần phân biệt các yêu cầu nghiệm:

| Miền nghiệm | Điều kiện |
|---|---|
| Nghiệm nguyên | \(x,y\in\mathbb Z\) |
| Nghiệm nguyên không âm | \(x,y\in\mathbb Z\), \(x,y\ge0\) |
| Nghiệm nguyên dương | \(x,y\in\mathbb Z\), \(x,y\ge1\) |
| Nghiệm trong giới hạn | Thêm các bất đẳng thức như \(0\le x\le X\), \(0\le y\le Y\) |

Một điều kiện đủ cho nghiệm nguyên không tự động là điều kiện đủ cho nghiệm không âm hoặc nghiệm dương.

## 2. Điều kiện tồn tại nghiệm: ƯCLN phải chia hết vế phải

Giả sử \(a,b\) không đồng thời bằng 0. Đặt:

\[
g=\gcd(a,b)>0.
\]

Khi đó:

\[
\boxed{ax+by=c\text{ có nghiệm nguyên}\iff g\mid c}.
\]

Đây là tiêu chuẩn tồn tại nghiệm cơ bản.

### 2.1. Điều kiện cần

Vì \(g\mid a\) và \(g\mid b\), nên với mọi số nguyên \(x,y\):

\[
g\mid ax,\qquad g\mid by,
\]

suy ra:

\[
g\mid(ax+by).
\]

Nếu \(ax+by=c\), bắt buộc \(g\mid c\).

Ví dụ:

\[
18x+30y=7
\]

không có nghiệm nguyên vì \(\gcd(18,30)=6\) nhưng \(6\nmid7\). Không cần thử bất kỳ cặp \((x,y)\) nào.

### 2.2. Điều kiện đủ và đẳng thức Bézout

Đẳng thức Bézout cho biết tồn tại hai số nguyên \(u,v\) sao cho:

\[
au+bv=g.
\]

Nếu \(g\mid c\), đặt \(k=c/g\in\mathbb Z\). Nhân đẳng thức với \(k\):

\[
a(uk)+b(vk)=c.
\]

Vậy:

\[
\boxed{x_0=u\frac cg,\qquad y_0=v\frac cg}
\]

là một nghiệm nguyên.

Euclid mở rộng không chỉ tính \(g\) mà còn tìm được \(u,v\), nên tiêu chuẩn này đồng thời cung cấp một cách xây dựng nghiệm.

## 3. Tìm một nghiệm bằng Euclid mở rộng

### 3.1. Truy ngược từ các phép chia

Xét \(18\) và \(30\):

\[
30=18\cdot1+12,
\]

\[
18=12\cdot1+6,
\]

\[
12=6\cdot2+0.
\]

Vậy \(g=6\). Truy ngược:

\[
6=18-12=18-(30-18)=2\cdot18-30.
\]

Ta tìm được:

\[
u=2,\qquad v=-1.
\]

Để giải:

\[
18x+30y=114,
\]

nhân đẳng thức Bézout với \(114/6=19\):

\[
114=18\cdot38+30\cdot(-19).
\]

Một nghiệm là:

\[
(x_0,y_0)=(38,-19).
\]

Nghiệm này đúng dù có tọa độ âm. Việc tìm một nghiệm đầu tiên và việc tìm nghiệm thỏa ràng buộc không âm là hai bước khác nhau.

### 3.2. Ý tưởng theo dõi hệ số

Mỗi số dư trong thuật toán Euclid đều có thể biểu diễn thành một tổ hợp tuyến tính của hai đầu vào. Nếu:

\[
r_0=A s_0+B t_0,
\qquad
r_1=A s_1+B t_1,
\]

thì với thương \(q\):

\[
r_0-qr_1
=A(s_0-qs_1)+B(t_0-qt_1).
\]

Do đó khi cập nhật số dư, ta cập nhật hai hệ số bằng đúng phép biến đổi tương ứng. Đến số dư khác 0 cuối cùng, các hệ số chính là một cặp Bézout.

Đây là một ví dụ về bất biến: mọi hàng đang được lưu đều tiếp tục biểu diễn đúng một tổ hợp của hai đầu vào ban đầu.

## 4. Công thức mọi nghiệm nguyên

Giả sử \(g=\gcd(a,b)>0\), \(g\mid c\), và \((x_0,y_0)\) là một nghiệm. Khi đó **mọi** nghiệm nguyên có dạng:

\[
\boxed{
\begin{aligned}
x&=x_0+\frac bg t,\\
y&=y_0-\frac ag t,
\end{aligned}
\qquad t\in\mathbb Z.}
\]

Các bước dịch chuyển là \(b/g\) và \(-a/g\), không phải luôn là \(b\) và \(-a\).

### 4.1. Vì sao mọi giá trị tham số đều tạo nghiệm?

Thế vào vế trái:

\[
\begin{aligned}
ax+by
&=a\left(x_0+\frac bg t\right)
+b\left(y_0-\frac ag t\right)\\
&=ax_0+by_0+\frac{ab}{g}t-\frac{ab}{g}t\\
&=c.
\end{aligned}
\]

Hai phần thay đổi triệt tiêu nhau. Đây là bước chứng minh công thức không sinh nghiệm sai.

### 4.2. Vì sao không bỏ sót nghiệm?

Trước hết giả sử \(a,b\ne0\). Lấy một nghiệm bất kỳ \((x,y)\). Trừ hai phương trình:

\[
a(x-x_0)+b(y-y_0)=0.
\]

Đặt \(a'=a/g\), \(b'=b/g\), khi đó \(\gcd(a',b')=1\), và:

\[
a'(x-x_0)=-b'(y-y_0).
\]

Suy ra \(b'\mid a'(x-x_0)\). Vì \(a',b'\) nguyên tố cùng nhau, ta có \(b'\mid(x-x_0)\).

Có thể chứng minh bước này bằng Bézout: chọn \(p,q\) sao cho \(pa'+qb'=1\), rồi nhân với \(x-x_0\). Cả hai hạng bên phải đều chia hết cho \(b'\), nên \(x-x_0\) cũng vậy.

Do đó tồn tại \(t\in\mathbb Z\) sao cho:

\[
x-x_0=b't.
\]

Thay lại và khử \(b'\ne0\), thu được:

\[
y-y_0=-a't.
\]

Đây chính là công thức đã nêu. Bước này chứng minh không bỏ sót nghiệm nguyên nào. Trường hợp một hệ số bằng 0 sẽ được xét riêng và cũng phù hợp công thức tổng quát.

### 4.3. Ví dụ và cách đổi nghiệm gốc

Với \(18x+30y=114\), từ nghiệm \((38,-19)\):

\[
x=38+5t,\qquad y=-19-3t,\qquad t\in\mathbb Z.
\]

Chọn \(t=-7\) được nghiệm nhỏ hơn về độ lớn:

\[
(x,y)=(3,2).
\]

Dùng \((3,2)\) làm nghiệm gốc, có thể viết lại toàn bộ họ nghiệm:

\[
\boxed{x=3+5s,\qquad y=2-3s,\qquad s\in\mathbb Z.}
\]

Hai công thức mô tả cùng một tập nghiệm, vì \(t=s-7\). Một nghiệm gốc không duy nhất; tập nghiệm tổng quát không thay đổi khi chọn một nghiệm gốc khác.

## 5. Diễn giải hình học: đường thẳng và lưới nguyên

Trong mặt phẳng thực, \(ax+by=c\), với \((a,b)\ne(0,0)\), là một đường thẳng. Bài toán Diophantine tìm các điểm trên đường thẳng có cả hai tọa độ nguyên.

Nếu có một điểm nguyên \((x_0,y_0)\), các điểm nguyên còn lại cách nó theo các bội nguyên của vectơ:

\[
\left(\frac bg,-\frac ag\right).
\]

Vectơ này song song với đường thẳng vì:

\[
a\frac bg+b\left(-\frac ag\right)=0.
\]

Sau khi chia hai hệ số cho ƯCLN, hai tọa độ bước có ƯCLN bằng 1. Đây là bước nguyên cơ bản dọc theo đường thẳng; dùng \((b,-a)\) khi \(g>1\) sẽ nhảy quá xa và bỏ qua một số nghiệm.

Ví dụ \(2x+4y=6\) có nghiệm tổng quát:

\[
x=3+2t,\qquad y=-t.
\]

Nếu chỉ dùng bước \((4,-2)\), ta sẽ bỏ sót nghiệm \((1,1)\), vốn tương ứng với \(t=-1\).

## 6. Các trường hợp hệ số bằng 0

Không nên bắt đầu bằng thao tác chia cho \(a\), \(b\) hoặc \(g\) trước khi kiểm tra các trường hợp sau.

### 6.1. Cả hai hệ số bằng 0

Phương trình trở thành:

\[
0=c.
\]

- Nếu \(c\ne0\): không có nghiệm.
- Nếu \(c=0\): mọi cặp \((x,y)\in\mathbb Z^2\) đều là nghiệm.

Trường hợp mọi cặp đều là nghiệm có **hai tham số tự do**, không thể mô tả toàn bộ bằng một họ đường thẳng theo công thức dùng \(b/g\) và \(-a/g\), vì lúc này \(g=0\).

### 6.2. Chỉ \(a=0\), còn \(b\ne0\)

Phương trình là \(by=c\). Có nghiệm khi và chỉ khi \(b\mid c\). Nếu có:

\[
y=c/b,\qquad x\in\mathbb Z\text{ tùy ý}.
\]

Ví dụ \(0x+5y=20\) có \(y=4\), còn \(x\) tự do.

### 6.3. Chỉ \(b=0\), còn \(a\ne0\)

Tương tự, cần \(a\mid c\), rồi:

\[
x=c/a,\qquad y\in\mathbb Z\text{ tùy ý}.
\]

Khi đúng một hệ số bằng 0, công thức họ nghiệm với \(g>0\) vẫn dùng được: bước của ẩn tự do bằng \(1\) hoặc \(-1\), bước của ẩn cố định bằng 0.

### 6.4. Vế phải bằng 0

Nếu \((a,b)\ne(0,0)\), phương trình \(ax+by=0\) luôn có nghiệm gốc \((0,0)\). Toàn bộ nghiệm là:

\[
x=\frac bg t,\qquad y=-\frac ag t.
\]

Không cần chạy thêm bước nhân hệ số Bézout với \(c/g\) để nhận ra nghiệm gốc này.

## 7. Lọc nghiệm nguyên không âm

Giả sử trong phần này \(a>0,b>0\). Đặt:

\[
s=\frac bg>0,\qquad r=\frac ag>0.
\]

Họ nghiệm là:

\[
x=x_0+st,\qquad y=y_0-rt.
\]

Điều kiện \(x,y\ge0\) tương đương:

\[
t\ge-\frac{x_0}{s},\qquad t\le\frac{y_0}{r}.
\]

Vì \(t\) nguyên:

\[
\boxed{
\left\lceil-\frac{x_0}{s}\right\rceil
\le t\le
\left\lfloor\frac{y_0}{r}\right\rfloor.}
\]

Đặt hai cận nguyên là \(T_{\min},T_{\max}\):

- Nếu \(T_{\min}>T_{\max}\), không có nghiệm không âm.
- Nếu \(T_{\min}\le T_{\max}\), mọi số nguyên trong đoạn cho đúng một nghiệm không âm.
- Số nghiệm là \(T_{\max}-T_{\min}+1\).

### Ví dụ có đúng một nghiệm không âm

Với họ:

\[
x=3+5t,\qquad y=2-3t,
\]

ta được:

\[
t\ge\left\lceil-\frac35\right\rceil=0,
\qquad
t\le\left\lfloor\frac23\right\rfloor=0.
\]

Chỉ có \(t=0\), nên \((3,2)\) là nghiệm không âm duy nhất của \(18x+30y=114\).

### Ví dụ có nghiệm nguyên nhưng không có nghiệm không âm

Phương trình:

\[
6x+9y=3
\]

có nghiệm nguyên vì \(\gcd(6,9)=3\mid3\). Chẳng hạn \((x,y)=(-1,1)\).

Nhưng nếu \(x,y\ge0\), vế trái bằng 0 khi cả hai bằng 0, hoặc ít nhất bằng 6 nếu có một ẩn dương. Không thể bằng 3.

Do đó, tiêu chuẩn ƯCLN không thay thế bước kiểm tra bất đẳng thức.

### Lưu ý khi hệ số khác dấu

Các cận vừa suy ra dựa trên \(a,b>0\). Với hệ số âm, phải giải từng bất đẳng thức theo đúng dấu của bước tham số. Có thể tồn tại vô hạn nghiệm không âm, ví dụ:

\[
x-y=1\quad\Longrightarrow\quad x=1+t,\ y=t,\quad t\ge0.
\]

Không được mặc định mọi bài toán nghiệm không âm đều cho một đoạn tham số hữu hạn.

## 8. Nghiệm trong một hình chữ nhật giới hạn

Tiếp tục giả sử \(a,b>0\), \(s=b/g>0\), \(r=a/g>0\). Cần:

\[
L_x\le x\le U_x,
\qquad
L_y\le y\le U_y.
\]

Từ điều kiện của \(x\):

\[
\left\lceil\frac{L_x-x_0}{s}\right\rceil
\le t\le
\left\lfloor\frac{U_x-x_0}{s}\right\rfloor.
\]

Từ điều kiện của \(y\):

\[
\left\lceil\frac{y_0-U_y}{r}\right\rceil
\le t\le
\left\lfloor\frac{y_0-L_y}{r}\right\rfloor.
\]

Lấy cận dưới lớn nhất và cận trên nhỏ nhất để được đoạn tham số cuối. Đếm nghiệm bằng số điểm nguyên trong đoạn đó.

Cách này biến tìm kiếm trong một lưới hai chiều thành kiểm tra một khoảng một chiều. Không cần duyệt mọi cặp \((x,y)\).

Khi lập trình, các phép \(\lfloor\cdot\rfloor\), \(\lceil\cdot\rceil\) phải được thực hiện chính xác trên số nguyên, kể cả tử âm. Phép chia số nguyên làm tròn về 0 không luôn bằng phép lấy sàn. Với mẫu \(d>0\):

\[
\operatorname{ceilDiv}(n,d)=-\operatorname{floorDiv}(-n,d).
\]

Đẳng thức này là công thức toán học; với kiểu số nguyên cố định, vẫn cần xét khả năng tràn khi lấy đối của giá trị nhỏ nhất.

## 9. Mô hình gói dữ liệu và tối ưu tuyến tính

Cần ghép đúng 30 đơn vị dữ liệu từ hai loại gói có kích thước 6 và 9. Gọi \(x,y\) là số gói từng loại:

\[
6x+9y=30,
\qquad x,y\in\mathbb Z_{\ge0}.
\]

Một nghiệm là \((2,2)\), và \(g=3\), nên:

\[
x=2+3t,\qquad y=2-2t.
\]

Điều kiện không âm cho:

\[
t\ge\left\lceil-\frac23\right\rceil=0,
\qquad
t\le\left\lfloor\frac22\right\rfloor=1.
\]

Có đúng hai nghiệm:

| \(t\) | Số gói kích thước 6 | Số gói kích thước 9 |
|---:|---:|---:|
| 0 | 2 | 2 |
| 1 | 5 | 0 |

Giả sử chi phí mô hình cho hai loại lần lượt là 4 và 7 đơn vị. Hàm mục tiêu:

\[
C=4x+7y.
\]

Thế họ nghiệm vào:

\[
C=4(2+3t)+7(2-2t)=22-2t.
\]

Trên đoạn khả thi \(t\in\{0,1\}\), chi phí giảm khi \(t\) tăng, nên chọn \(t=1\), tương ứng \((x,y)=(5,0)\), chi phí 20.

Tổng quát, với chi phí \(px+qy\):

\[
C(t)=px_0+qy_0+\left(p\frac bg-q\frac ag\right)t.
\]

Nếu đoạn tham số khả thi hữu hạn, dấu của hệ số \(t\) quyết định chọn đầu trái hay đầu phải; nếu hệ số bằng 0, mọi nghiệm khả thi có cùng chi phí. Nếu miền tham số không bị chặn, phải xét khả năng mục tiêu không có giá trị nhỏ nhất.

## 10. Euclid mở rộng trong Java bằng số nguyên lớn

Đoạn mã sau trả về \((g,u,v)\) thỏa:

\[
g\ge0,\qquad au+bv=g.
\]

```java
import java.math.BigInteger;

public class ExtendedEuclid {
    public record Result(BigInteger gcd, BigInteger u, BigInteger v) {}

    public static Result extendedGcd(BigInteger a, BigInteger b) {
        BigInteger oldR = a.abs();
        BigInteger r = b.abs();
        BigInteger oldU = BigInteger.ONE;
        BigInteger u = BigInteger.ZERO;
        BigInteger oldV = BigInteger.ZERO;
        BigInteger v = BigInteger.ONE;

        while (r.signum() != 0) {
            BigInteger q = oldR.divide(r);

            BigInteger nextR = oldR.subtract(q.multiply(r));
            BigInteger nextU = oldU.subtract(q.multiply(u));
            BigInteger nextV = oldV.subtract(q.multiply(v));

            oldR = r;
            r = nextR;
            oldU = u;
            u = nextU;
            oldV = v;
            v = nextV;
        }

        BigInteger signedU = oldU.multiply(BigInteger.valueOf(a.signum()));
        BigInteger signedV = oldV.multiply(BigInteger.valueOf(b.signum()));
        return new Result(oldR, signedU, signedV);
    }
}
```

Thuật toán trước hết chạy trên \(|a|,|b|\), rồi đổi dấu các hệ số về đúng đầu vào ban đầu. Các đối số được giả sử khác `null`. `BigInteger` tránh tràn số trong các hệ số trung gian và bước nhân với \(c/g\).

Với đầu vào \((0,0)\), hàm trả về \((0,0,0)\), thỏa đẳng thức \(0=0\). Tuy nhiên, bộ giải phương trình vẫn phải xử lý riêng trường hợp đó trước khi chia cho `gcd`.

Quy trình dùng kết quả để giải phương trình:

```text
function solveIntegerEquation(a, b, c):
    if a == 0 and b == 0:
        if c == 0:
            return ALL_INTEGER_PAIRS
        return NO_SOLUTION

    (g, u, v) = extendedGcd(a, b)
    if c is not divisible by g:
        return NO_SOLUTION

    factor = c / g
    x0 = u * factor
    y0 = v * factor
    stepX = b / g
    stepY = -a / g

    return FAMILY(x0, y0, stepX, stepY)
```

`FAMILY` biểu diễn các cặp \((x_0+\texttt{stepX}\cdot t,\ y_0+\texttt{stepY}\cdot t)\), với \(t\in\mathbb Z\). Tách rõ ba loại kết quả tránh nhầm “không có nghiệm”, “một họ một tham số” và “mọi cặp đều là nghiệm”.

Số bước chia lấy dư của Euclid mở rộng có cùng bậc với Euclid thường. Khi đánh giá thời gian trên số lớn, còn phải tính chi phí phép chia, nhân và trừ theo số bit; không xem mọi thao tác `BigInteger` là thời gian hằng số.

## 11. Liên hệ với phương trình đồng dư

Với \(m>0\), điều kiện:

\[
ax\equiv c\pmod m
\]

có nghĩa \(m\mid(ax-c)\). Điều này tương đương tồn tại số nguyên \(y\) sao cho:

\[
ax+my=c.
\]

Do đó phương trình đồng dư có nghiệm khi và chỉ khi:

\[
\gcd(a,m)\mid c.
\]

Ví dụ:

\[
6x\equiv8\pmod{14}
\]

tương đương \(6x+14y=8\). Một nghiệm là \((6,-2)\), và mọi nghiệm có:

\[
x=6+7t,\qquad y=-2-3t.
\]

Vì vậy \(x\equiv6\pmod7\). Nếu biểu diễn nghiệm theo các lớp dư môđun 14, có hai lớp là 6 và 13.

Đây là cách chuyển một bài toán về phần dư thành phương trình nguyên tuyến tính, dùng lại cùng tiêu chuẩn ƯCLN và công thức họ nghiệm.

## 12. Mở rộng sang nhiều ẩn

Với các hệ số \(a_1,\ldots,a_n\) không đồng thời bằng 0, phương trình:

\[
a_1x_1+\cdots+a_nx_n=c,
\qquad x_i\in\mathbb Z,
\]

có nghiệm khi và chỉ khi:

\[
\boxed{\gcd(a_1,\ldots,a_n)\mid c}.
\]

Điều kiện cần vẫn do mọi tổ hợp tuyến tính nguyên đều chia hết cho ƯCLN. Điều kiện đủ theo Bézout nhiều số, có thể xây dựng bằng cách gộp Euclid mở rộng từng cặp.

Ví dụ:

\[
6x+10y+15z=1
\]

có nghiệm vì \(\gcd(6,10,15)=1\). Một nghiệm là:

\[
(x,y,z)=(1,-2,1),
\]

vì \(6-20+15=1\).

Nếu chỉ xét \(6x+10y=1\), phương trình không có nghiệm do ƯCLN bằng 2. Thêm biến với hệ số 15 làm thay đổi tập tổ hợp có thể tạo ra.

Tiêu chuẩn tồn tại nghiệm vẫn gọn, nhưng mô tả toàn bộ nghiệm nhiều ẩn và xử lý các ràng buộc không âm có thể phức tạp hơn trường hợp hai ẩn. Không nên áp dụng nguyên xi công thức một tham số cho số ẩn tùy ý.

## 13. Sai lầm thường gặp

| Sai lầm | Điều cần kiểm tra |
|---|---|
| Chia hai vế cho một hệ số và chấp nhận nghiệm hữu tỉ | Các ẩn phải là số nguyên; kiểm tra điều kiện ƯCLN. |
| Dùng \(g\mid c\) để kết luận có nghiệm không âm | Cần lọc họ nghiệm bằng bất đẳng thức. |
| Viết bước tham số là \((b,-a)\) cho mọi trường hợp | Chia cả hai bước cho \(g\) để không bỏ sót nghiệm. |
| Chỉ chứng minh công thức tạo được nghiệm | Cần chứng minh mọi nghiệm đều thuộc công thức. |
| Quên yêu cầu \(t\in\mathbb Z\) | Tham số thực mô tả cả đường thẳng, không chỉ điểm nguyên. |
| Áp dụng công thức khi \(a=b=0\) | Xử lý riêng trước khi chia cho \(g\). |
| Dùng chia làm tròn về 0 để tính cận sàn/trần | Kiểm tra cả các tử âm và sử dụng phép chia nguyên đúng quy ước. |
| Từ hệ số dương suy rộng cận tham số cho hệ số âm | Giải lại từng bất đẳng thức, có thể phải đảo chiều. |
| Duyệt mọi cặp trong hai khoảng lớn | Tìm họ nghiệm rồi giao các khoảng tham số. |

## 14. Bài tập tự luyện có hướng dẫn

### Bài 1: Kiểm tra tồn tại nghiệm

Các phương trình sau có nghiệm nguyên không?

\[
12x+18y=15,\qquad12x+18y=30.
\]

**Hướng dẫn:** ƯCLN là 6. Phương trình thứ nhất không có nghiệm vì \(6\nmid15\). Phương trình thứ hai có nghiệm vì \(6\mid30\).

### Bài 2: Tìm mọi nghiệm

Giải \(12x+18y=30\) trên số nguyên.

**Hướng dẫn:** Một nghiệm là \((1,1)\). Vì \(g=6\), mọi nghiệm là:

\[
x=1+3t,\qquad y=1-2t,\qquad t\in\mathbb Z.
\]

### Bài 3: Lọc nghiệm không âm

Từ họ nghiệm ở bài 2, tìm mọi nghiệm không âm.

**Hướng dẫn:** \(t\ge\lceil-1/3\rceil=0\), \(t\le\lfloor1/2\rfloor=0\). Chỉ có nghiệm \((1,1)\).

### Bài 4: Hệ số bằng 0

Giải \(0x-4y=12\) trên số nguyên.

**Hướng dẫn:** \(y=-3\), còn \(x\) là số nguyên tùy ý. Nếu yêu cầu nghiệm không âm thì không có nghiệm vì \(y\) bị cố định âm.

### Bài 5: Chỉ ra nghiệm bị bỏ sót

Một lời giải cho \(4x+6y=10\) viết \(x=1+6t\), \(y=1-4t\). Công thức này có tạo nghiệm đúng không? Nó có mô tả mọi nghiệm không?

**Hướng dẫn:** Nó tạo nghiệm đúng, nhưng bỏ sót nghiệm \((4,-1)\). Công thức đầy đủ là:

\[
x=1+3t,\qquad y=1-2t.
\]

Bước phải chia cho \(\gcd(4,6)=2\).

### Bài 6: Đếm nghiệm có giới hạn

Tìm số nghiệm của \(2x+3y=18\) với \(0\le x\le6\), \(0\le y\le6\).

**Hướng dẫn:** Dùng nghiệm gốc \((0,6)\), có \(x=3t\), \(y=6-2t\). Điều kiện của \(x\) cho \(0\le t\le2\), của \(y\) cho \(0\le t\le3\). Giao là \(t\in\{0,1,2\}\), tương ứng ba nghiệm \((0,6),(3,4),(6,2)\).

### Bài 7: Chuyển từ đồng dư

Xác định \(8x\equiv6\pmod{12}\) có nghiệm không.

**Hướng dẫn:** Phương trình tương đương \(8x+12y=6\). Vì \(\gcd(8,12)=4\nmid6\), không có nghiệm.

Khi giải một bài toán cụ thể, hãy giữ rõ ba kết quả khác nhau: có nghiệm nguyên hay không, toàn bộ nghiệm nguyên là gì, và những nghiệm nào thỏa các ràng buộc của mô hình. Chuỗi bước từ ƯCLN đến tham số hóa rồi lọc bất đẳng thức giúp thực hiện cả ba phần bằng lập luận có thể kiểm chứng.