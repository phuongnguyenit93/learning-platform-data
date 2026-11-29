# Phép chia có dư và quy ước với số âm

Với số không âm, phép chia có dư thường được hiểu rất tự nhiên: $17=5\cdot3+2$. Nhưng khi xuất hiện số âm, các biểu thức như `-17 / 5` và `-17 % 5` cần được đọc theo một quy ước cụ thể. Có quy ước cho thương $-4$, dư $3$; có quy ước cho thương $-3$, dư $-2$. Cả hai đều thỏa đẳng thức chia, nhưng phục vụ những cách chọn thương khác nhau.

Bài học này xây dựng phép chia có dư trong số nguyên, chứng minh tính duy nhất khi đã quy định miền của số dư, rồi nối với cách cài đặt và các bài toán như chỉ số vòng, chia khối và đồng dư.

## 1. Đẳng thức cơ bản chưa đủ để xác định thương và dư

Cho số nguyên $a$ và số nguyên khác $0$ là $b$. Ta muốn viết

$$
a=bq+r,
$$

trong đó $q,r\in\mathbb Z$ lần lượt là thương và số dư.

Nếu không đặt điều kiện cho $r$, có vô số cách viết. Chẳng hạn:

$$
17=5\cdot3+2=5\cdot2+7=5\cdot4-3.
$$

Vì vậy, một định nghĩa đầy đủ cần cả hai phần:

1. Đẳng thức $a=bq+r$.
2. Một quy tắc chọn $q$ hoặc một miền cho $r$.

Các ký hiệu `/`, `%`, `div`, `mod` trong ngôn ngữ lập trình hoặc tài liệu toán học có thể theo những quy ước khác nhau. Không nên suy ra ý nghĩa chỉ từ tên ký hiệu.

## 2. Định lý phép chia có dư với số chia dương

**Định lý:** Với mọi $a\in\mathbb Z$ và mọi số nguyên $b>0$, tồn tại duy nhất hai số nguyên $q,r$ sao cho

$$
a=bq+r,\qquad 0\le r<b.
$$

Điều kiện $a\in\mathbb Z$ bao gồm cả số âm. Chỉ số chia $b$ được giả sử dương trong phát biểu này.

Ta gọi đây là quy ước **chia Euclid**: số dư không âm và nhỏ hơn độ lớn của số chia.

### 2.1. Công thức cho thương và dư

Với $b>0$, thương là

$$
q=\left\lfloor\frac ab\right\rfloor,
$$

và số dư là

$$
r=a-b\left\lfloor\frac ab\right\rfloor.
$$

Ký hiệu $\lfloor x\rfloor$ là số nguyên lớn nhất không vượt quá $x$. Nó làm tròn xuống theo thứ tự số học, kể cả khi $x$ âm:

$$
\lfloor3.4\rfloor=3,\qquad\lfloor-3.4\rfloor=-4.
$$

Vì vậy, làm tròn xuống không đồng nghĩa với bỏ phần thập phân.

### 2.2. Chứng minh tồn tại

Lấy

$$
q=\left\lfloor\frac ab\right\rfloor.
$$

Theo định nghĩa phần nguyên dưới,

$$
q\le\frac ab<q+1.
$$

Nhân với $b>0$ giữ nguyên chiều bất đẳng thức:

$$
bq\le a<bq+b.
$$

Trừ $bq$ ở cả ba vế:

$$
0\le a-bq<b.
$$

Đặt $r=a-bq$. Khi ấy $r$ là số nguyên, thỏa đẳng thức và miền số dư cần tìm.

### 2.3. Chứng minh duy nhất

Giả sử có hai cách viết hợp lệ:

$$
a=bq+r=bq'+r',\qquad 0\le r,r'<b.
$$

Khi đó

$$
b(q-q')=r'-r.
$$

Do $r,r'$ cùng nằm trong khoảng từ $0$ đến $b-1$,

$$
-b<r'-r<b.
$$

Vế trái là một bội của $b$, trong khi bội duy nhất của $b$ có độ lớn nhỏ hơn $b$ là $0$. Vậy $r'-r=0$, rồi $q-q'=0$.

Do đó $r=r'$ và $q=q'$. Chính miền $0\le r<b$ khiến kết quả trở thành duy nhất.

## 3. Số bị chia âm: ví dụ từng bước

### 3.1. Chia $-17$ cho $5$

Ta có

$$
\frac{-17}{5}=-3.4,\qquad q=\lfloor-3.4\rfloor=-4.
$$

Số dư là

$$
r=-17-5(-4)=3.
$$

Kết quả chia Euclid:

$$
\boxed{-17=5(-4)+3,\qquad 0\le3<5.}
$$

Cách viết $-17=5(-3)-2$ vẫn là một đẳng thức đúng, nhưng số dư $-2$ không thỏa quy ước Euclid.

### 3.2. Chia $-2$ cho $5$

Vì $-1\le-2/5<0$, ta có

$$
-2=5(-1)+3.
$$

Dù độ lớn của số bị chia nhỏ hơn số chia, thương Euclid không phải $0$ khi số bị chia âm và không chia hết.

### 3.3. Chia hết vẫn có dư bằng $0$

Với $-15$ và $5$:

$$
-15=5(-3)+0.
$$

Không có sự khác biệt giữa làm tròn về $0$ và làm tròn xuống khi thương chính xác đã là một số nguyên.

### 3.4. Bảng kiểm tra nhanh

| $a$ | $b>0$ | $q=\lfloor a/b\rfloor$ | $r=a-bq$ | Đẳng thức |
|---|---|---|---|---|
| $17$ | $5$ | $3$ | $2$ | $17=5\cdot3+2$ |
| $2$ | $5$ | $0$ | $2$ | $2=5\cdot0+2$ |
| $0$ | $5$ | $0$ | $0$ | $0=5\cdot0+0$ |
| $-2$ | $5$ | $-1$ | $3$ | $-2=5(-1)+3$ |
| $-15$ | $5$ | $-3$ | $0$ | $-15=5(-3)+0$ |
| $-17$ | $5$ | $-4$ | $3$ | $-17=5(-4)+3$ |

Mỗi hàng cần vượt qua cả hai phép kiểm tra: tái tạo được $a$ và có số dư trong miền quy định.

## 4. Cho phép số chia âm

Có thể mở rộng quy ước Euclid cho mọi $b\ne0$ bằng cách yêu cầu

$$
a=bq+r,\qquad 0\le r<|b|.
$$

Để tìm kết quả, trước hết chia $a$ cho $|b|>0$:

$$
a=|b|q'+r,\qquad0\le r<|b|.
$$

Nếu $b>0$ thì $q=q'$. Nếu $b<0$ thì $q=-q'$, bởi $|b|=-b$.

Số dư Euclid phụ thuộc vào độ lớn $|b|$, còn đổi dấu số chia chỉ đổi dấu thương.

| $a$ | $b$ | Thương Euclid $q$ | Dư Euclid $r$ |
|---|---|---|---|
| $17$ | $5$ | $3$ | $2$ |
| $-17$ | $5$ | $-4$ | $3$ |
| $17$ | $-5$ | $-3$ | $2$ |
| $-17$ | $-5$ | $4$ | $3$ |

Chẳng hạn:

$$
17=(-5)(-3)+2,\qquad -17=(-5)\cdot4+3.
$$

Nếu biểu diễn trực tiếp bằng phép làm tròn, công thức đúng là

$$
q=
\begin{cases}
\lfloor a/b\rfloor,&b>0,\\
\lceil a/b\rceil,&b<0,
\end{cases}
\qquad r=a-bq.
$$

Ở đây $\lceil x\rceil$ là số nguyên nhỏ nhất không nhỏ hơn $x$. Không thể dùng $q=\lfloor a/b\rfloor$ cho mọi dấu của $b$ rồi vẫn yêu cầu số dư luôn không âm.

## 5. Ba quy ước thương và dư thường gặp

### 5.1. Chia Euclid

Quy tắc xác định là

$$
0\le r<|b|.
$$

Số dư luôn không âm. Quy ước này thuận tiện khi cần chọn một đại diện trong $\{0,1,\ldots,|b|-1\}$.

### 5.2. Chia làm tròn về $0$

Chọn thương bằng cách bỏ phần lẻ của $a/b$ theo hướng về $0$:

$$
q=\operatorname{trunc}(a/b),\qquad r=a-bq.
$$

Khi $r\ne0$, số dư có cùng dấu với **số bị chia $a$**. Ta luôn có

$$
|r|<|b|,
$$

nhưng $r$ có thể âm.

Ví dụ:

$$
-17=5(-3)+(-2),\qquad17=(-5)(-3)+2.
$$

### 5.3. Chia làm tròn xuống

Chọn

$$
q=\lfloor a/b\rfloor,\qquad r=a-bq.
$$

Nếu $b>0$, ta có $0\le r<b$. Nếu $b<0$, nhân bất đẳng thức định nghĩa phần nguyên dưới sẽ đảo chiều, cho

$$
b<r\le0.
$$

Do đó, khi $r\ne0$, số dư có cùng dấu với **số chia $b$**.

### 5.4. So sánh trên cùng dữ liệu

| $a$ | $b$ | Euclid $(q,r)$ | Về $0$ $(q,r)$ | Xuống $(q,r)$ |
|---|---|---|---|---|
| $17$ | $5$ | $(3,2)$ | $(3,2)$ | $(3,2)$ |
| $-17$ | $5$ | $(-4,3)$ | $(-3,-2)$ | $(-4,3)$ |
| $17$ | $-5$ | $(-3,2)$ | $(-3,2)$ | $(-4,-3)$ |
| $-17$ | $-5$ | $(4,3)$ | $(3,-2)$ | $(3,-2)$ |

Những kết quả khác nhau này không mâu thuẫn: mỗi cột đang sử dụng một quy tắc chọn thương khác nhau. Chúng chỉ trở thành lỗi khi chương trình hoặc chứng minh lấy thương theo một cột và tự giả sử miền số dư của cột khác.

## 6. Chuyển từ kết quả làm tròn về $0$ sang chia Euclid

Giả sử ta đã có

$$
a=bq_0+r_0,\qquad |r_0|<|b|,
$$

trong đó $q_0$ được làm tròn về $0$.

Nếu $r_0\ge0$, kết quả đã là Euclid. Nếu $r_0<0$, đặt

$$
r=r_0+|b|,\qquad q=q_0-\operatorname{sgn}(b),
$$

với $\operatorname{sgn}(b)=1$ khi $b>0$ và bằng $-1$ khi $b<0$.

Do $-|b|<r_0<0$, số dư mới thỏa

$$
0<r_0+|b|<|b|.
$$

Đẳng thức được bảo toàn vì

$$
b\big(q_0-\operatorname{sgn}(b)\big)+(r_0+|b|)
=bq_0+r_0.
$$

Ở đây ta dùng $b\operatorname{sgn}(b)=|b|$.

Ví dụ, kết quả làm tròn về $0$ của $-17$ chia $5$ là $q_0=-3,r_0=-2$. Điều chỉnh cho

$$
r=-2+5=3,\qquad q=-3-1=-4.
$$

Với $-17$ chia $-5$, ta có $q_0=3,r_0=-2$. Khi ấy

$$
r=-2+5=3,\qquad q=3-(-1)=4.
$$

Quy tắc điều chỉnh số dư phải đi cùng điều chỉnh thương nếu cần trả về cả cặp $(q,r)$.

## 7. Hiểu đúng các phép toán số nguyên trong Java

Với các phép toán `int` hoặc `long` thông thường trong Java:

- `/` thực hiện chia số nguyên với thương làm tròn về $0$.
- `%` trả số dư gắn với phép chia đó; số dư khác $0$ có cùng dấu với số bị chia.
- `Math.floorDiv` chọn thương làm tròn xuống.
- `Math.floorMod` trả số dư tương ứng với `Math.floorDiv`.

Ví dụ trên các giá trị nhỏ không có tràn số:

```java
-17 / 5                 // -3
-17 % 5                 // -2
Math.floorDiv(-17, 5)   // -4
Math.floorMod(-17, 5)   //  3

17 / -5                // -3
17 % -5                //  2
Math.floorDiv(17, -5)   // -4
Math.floorMod(17, -5)   // -3
```

Vì vậy, `Math.floorMod(a, b)` cho số dư Euclid khi `b > 0`. Khi `b < 0`, nó cho số dư âm hoặc $0$ theo quy ước làm tròn xuống, nên không phải lúc nào cũng là số dư Euclid không âm.

### 7.1. Chuẩn hóa số dư với môđun dương

Nếu chỉ cần đại diện không âm của $a$ theo môđun $m>0$, có thể dùng:

```java
static int normalize(int a, int m) {
    if (m <= 0) {
        throw new IllegalArgumentException("m must be positive");
    }
    return Math.floorMod(a, m);
}
```

Một cách tương đương dựa trên `%` là:

```java
static int normalizeUsingRemainder(int a, int m) {
    if (m <= 0) {
        throw new IllegalArgumentException("m must be positive");
    }
    int r = a % m;
    if (r < 0) {
        r += m;
    }
    return r;
}
```

Vì chỉ cộng $m$ khi $r<0$, giá trị mới nằm trong $[0,m-1]$ và phép cộng này không tràn `int` khi các đầu vào thỏa điều kiện trên.

### 7.2. Cẩn thận với công thức cộng môđun hai lần

Trong số nguyên toán học, với $m>0$ và số dư làm tròn về $0$, biểu thức

```text
((a % m) + m) % m
```

chuẩn hóa được số dư âm. Tuy nhiên, trong kiểu số nguyên có giới hạn, phép cộng ở giữa có thể tràn khi `a % m` đã dương.

Chẳng hạn, `2_000_000_000 + 2_147_483_647` vượt miền `int`. Việc kết quả cuối cùng đáng lẽ nhỏ hơn $m$ không bảo vệ phép tính trung gian khỏi tràn số.

Dùng `Math.floorMod(a, m)` với $m>0$, hoặc chỉ cộng khi số dư âm, sẽ diễn tả ý định rõ hơn.

### 7.3. Trường hợp thương vượt miền kiểu dữ liệu

Định lý toán học sử dụng số nguyên không bị giới hạn độ lớn. Kiểu `int` và `long` thì có giới hạn.

Với `int`, giá trị `Integer.MIN_VALUE` là $-2^{31}$, trong khi thương toán học của nó khi chia $-1$ là $2^{31}$, không biểu diễn được bằng `int`. Trong Java, phép chia `Integer.MIN_VALUE / -1` trả lại `Integer.MIN_VALUE` do trường hợp tràn số đặc biệt này.

Nếu cần thương toán học đúng cho mọi đầu vào `int`, hãy chuyển sang `long` **trước khi chia**:

```java
long q = (long) a / b;
```

Còn câu lệnh sau thực hiện phép chia `int` trước, rồi mới mở rộng kết quả đã sai miền:

```java
long q = a / b;
```

Tương tự, `Math.abs(Integer.MIN_VALUE)` không tạo được độ lớn dương trong kiểu `int`. Cần mở rộng trước: `Math.abs((long) a)`.

### 7.4. Hàm trả cặp chia Euclid cho mọi đầu vào `int`

Đoạn mã sau chấp nhận số chia âm, trả thương và dư dưới dạng `long`, đồng thời loại trừ số chia $0$:

```java
static long[] euclideanDiv(int a, int b) {
    if (b == 0) {
        throw new ArithmeticException("division by zero");
    }

    long dividend = a;
    long divisor = b;
    long modulus = Math.abs(divisor);

    long remainder = Math.floorMod(dividend, modulus);
    long quotient = (dividend - remainder) / divisor;

    return new long[] {quotient, remainder};
}
```

Vì đầu vào ban đầu là `int`, các giá trị trung gian trong hàm đều nằm trong miền `long`. Môđun luôn dương, số dư nằm trong $[0,|b|-1]$, và hiệu `dividend - remainder` chia hết cho `divisor`.

Ví dụ, `euclideanDiv(-17, -5)` trả cặp $(4,3)$; `euclideanDiv(Integer.MIN_VALUE, -1)` trả cặp $(2147483648,0)$.

Không nên tổng quát hàm này sang mọi đầu vào `long` bằng cách chỉ đổi kiểu tham số: độ lớn của `Long.MIN_VALUE` và một số trung gian khi ấy có thể vượt miền `long`.

## 8. Liên hệ với đồng dư

Với $m>0$, hai số nguyên $a,c$ đồng dư theo môđun $m$ nếu

$$
a\equiv c\pmod m\quad\Longleftrightarrow\quad m\mid(a-c).
$$

Nếu

$$
a=mq+r,
$$

thì $a-r=mq$, nên

$$
a\equiv r\pmod m.
$$

Số dư Euclid $r\in\{0,1,\ldots,m-1\}$ là đại diện không âm duy nhất của lớp đồng dư đó.

Ví dụ:

$$
-17\equiv-2\equiv3\pmod5.
$$

Số dư $-2$ từ phép chia làm tròn về $0$ vẫn đồng dư với $-17$. Nó chỉ không nằm trong tập đại diện chuẩn $\{0,1,2,3,4\}$.

Cần phân biệt:

- $a=r$ là đẳng thức giữa hai số nguyên.
- $a\equiv r\pmod m$ nói hai số khác nhau một bội của $m$.
- $r$ là số dư chuẩn còn thêm điều kiện $0\le r<m$.

Nếu ký hiệu $R_m(a)$ là số dư chuẩn, ta có

$$
R_m(a+c)=R_m\big(R_m(a)+R_m(c)\big),
$$

và

$$
R_m(ac)=R_m\big(R_m(a)R_m(c)\big).
$$

Các đẳng thức này nói về số nguyên toán học. Khi cài đặt, phép cộng hoặc nhân bên trong vẫn có thể cần kiểu dữ liệu rộng hơn để tránh tràn.

## 9. Ứng dụng: chỉ số vòng

Một cấu trúc vòng có $n>0$ vị trí thường dùng chỉ số

$$
0,1,\ldots,n-1.
$$

Sau khi dịch một lượng $d$, chỉ số mới là

$$
\operatorname{next}=R_n(i+d).
$$

Với $n=5$, đang ở $i=1$ và dịch $d=-3$:

$$
i+d=-2=5(-1)+3.
$$

Chỉ số mới phải là $3$. Nếu dùng trực tiếp `%` trong Java, `-2 % 5` bằng $-2$, không phải một chỉ số mảng hợp lệ.

Một cách cài đặt cho các đầu vào `int` là:

```java
static int move(int index, int offset, int size) {
    if (size <= 0) {
        throw new IllegalArgumentException("size must be positive");
    }
    long shifted = (long) index + offset;
    return (int) Math.floorMod(shifted, (long) size);
}
```

Việc chuyển sang `long` trước phép cộng bảo vệ trường hợp tổng của hai giá trị `int` vượt miền `int`. Chỉ chuẩn hóa kết quả sau một phép cộng đã tràn không khôi phục được tổng toán học ban đầu.

## 10. Ứng dụng: chia một trục số nguyên thành các khối

Giả sử mỗi khối chứa $b>0$ vị trí. Muốn gán mọi tọa độ nguyên $a$ vào một khối và một vị trí cục bộ, ta cần

$$
a=bq+r,\qquad0\le r<b.
$$

Khi đó $q$ là số hiệu khối và $r$ là vị trí trong khối.

Với $b=10$:

- Khối $0$ chứa các tọa độ $0$ đến $9$.
- Khối $1$ chứa $10$ đến $19$.
- Khối $-1$ chứa $-10$ đến $-1$.
- Khối $-2$ chứa $-20$ đến $-11$.

Tọa độ $a=-1$ có

$$
-1=10(-1)+9.
$$

Nó thuộc khối $-1$, vị trí $9$. Chia làm tròn về $0$ cho thương $0$, dư $-1$, không phù hợp với cách đánh số vị trí cục bộ từ $0$ đến $9$.

Mô hình này xuất hiện khi chia vùng trên bản đồ dạng lưới, chia đoạn dữ liệu theo tọa độ có thể âm, hoặc phân chia một trục thời gian quanh một mốc tham chiếu. Quy ước khối phải được xác định trước; phép chia Euclid là công cụ phù hợp khi mỗi vị trí trong khối cần không âm.

## 11. Vì sao điều kiện số dư quan trọng với thuật toán?

Trong thuật toán Euclid tính ước chung lớn nhất, với $b>0$ ta viết

$$
a=bq+r,\qquad0\le r<b.
$$

Một số nguyên chia hết cả $a$ và $b$ khi và chỉ khi nó chia hết cả $b$ và $r$, vì $r=a-bq$ và $a=bq+r$. Do đó

$$
\gcd(a,b)=\gcd(b,r)
$$

khi ước chung lớn nhất được quy ước không âm.

Miền $0\le r<b$ còn cung cấp một đại lượng giảm: ở bước tiếp theo, số chia mới là $r$, nhỏ hơn số chia cũ nếu khác $0$. Điều này hỗ trợ chứng minh thuật toán kết thúc.

Khi số âm xuất hiện, cần nhất quán về việc chuẩn hóa đầu vào và quy ước số dư. Một vòng lặp kiểm tra `b > 0` nhưng lại để `b` nhận số dư âm có thể kết thúc quá sớm. Đúng đẳng thức đại số chưa đủ; các bất biến về dấu cũng phải được giữ.

## 12. Một số bẫy khác với số âm

### 12.1. Lấy dư rồi đổi dấu không giữ đại diện chuẩn

Với $m>0$, nếu $r=R_m(a)$ thì

$$
R_m(-a)=
\begin{cases}
0,&r=0,\\
m-r,&r\ne0.
\end{cases}
$$

Ví dụ $R_5(17)=2$ nhưng $R_5(-17)=3$, không phải $-2$ nếu cần đại diện chuẩn.

### 12.2. Công thức làm tròn lên thường cần giả thiết không âm

Với $a\ge0,b>0$, công thức số nguyên quen thuộc cho số nhóm cần thiết là

$$
\left\lceil\frac ab\right\rceil
=\left\lfloor\frac{a+b-1}{b}\right\rfloor.
$$

Khi chuyển công thức thành phép chia làm tròn về $0$ của một ngôn ngữ, giả thiết dấu rất quan trọng. Chẳng hạn, với $a=-6,b=5$, biểu thức `(-6 + 5 - 1) / 5` trong Java cho $0$, trong khi $\lceil-6/5\rceil=-1$.

Ngoài ra, ngay cả khi $a\ge0$, tổng `a + b - 1` vẫn có thể tràn. Một công thức toán học đúng cần được chuyển sang kiểu dữ liệu và phép làm tròn phù hợp.

### 12.3. Trích chữ số của một số âm cần xử lý dấu

Cách trích chữ số theo cơ số $b>1$ thường lặp “lấy dư rồi thay số bằng thương”. Nếu áp dụng chia Euclid trực tiếp cho $-1$, ta có

$$
-1=b(-1)+(b-1).
$$

Thương vẫn là $-1$, nên vòng lặp chờ thương về $0$ sẽ không kết thúc. Với biểu diễn số nguyên có dấu thông thường, cần tách dấu và trích chữ số của độ lớn không âm; đồng thời lưu ý độ lớn của giá trị nhỏ nhất có thể cần kiểu rộng hơn.

### 12.4. Chia bằng số thực có thể làm mất độ chính xác

Công thức $q=\lfloor a/b\rfloor$ là một công thức toán học chính xác. Nó không khuyến khích chuyển các số nguyên lớn sang số dấu phẩy động rồi làm tròn. Nếu phép chuyển hoặc phép chia số thực làm mất độ chính xác, thương có thể lệch ở các biên chia hết.

Khi xử lý số nguyên trong phạm vi kiểu dữ liệu, nên dùng phép chia số nguyên có quy ước phù hợp.

## 13. Bài tập tự kiểm tra

### Bài 1: Tìm thương và dư Euclid

Tìm $(q,r)$ với $a=bq+r$ và $0\le r<|b|$ cho các cặp $(a,b)$ sau:

1. $(29,6)$.
2. $(-29,6)$.
3. $(29,-6)$.
4. $(-29,-6)$.

**Lời giải:**

| $(a,b)$ | $(q,r)$ | Kiểm tra |
|---|---|---|
| $(29,6)$ | $(4,5)$ | $29=6\cdot4+5$ |
| $(-29,6)$ | $(-5,1)$ | $-29=6(-5)+1$ |
| $(29,-6)$ | $(-4,5)$ | $29=(-6)(-4)+5$ |
| $(-29,-6)$ | $(5,1)$ | $-29=(-6)\cdot5+1$ |

### Bài 2: Đọc kết quả theo quy ước

Trong Java, `-29 / 6` và `-29 % 6` cho kết quả gì? Chúng khác chia Euclid ở đâu?

**Lời giải:** Thương là $-4$, số dư là $-5$, thỏa $-29=6(-4)-5$. Chia Euclid cần thương $-5$, dư $1$. Có thể điều chỉnh bằng cách giảm thương $1$ và cộng $6$ vào số dư.

### Bài 3: Chỉ số vòng

Một vòng có $8$ vị trí, đang ở vị trí $2$ và dịch $-13$. Tìm chỉ số chuẩn mới.

**Lời giải:** Tổng là $-11$. Vì $-11=8(-2)+5$, chỉ số mới là $5$.

### Bài 4: Chứng minh hai số dư chuẩn bằng nhau

Cho $m>0$, $0\le r,s<m$ và $r\equiv s\pmod m$. Chứng minh $r=s$.

**Lời giải:** $m\mid(r-s)$ và $-m<r-s<m$. Bội duy nhất của $m$ trong khoảng này là $0$, nên $r-s=0$.

Đây cũng là lý do mỗi lớp đồng dư có nhiều đại diện nguyên nhưng chỉ một đại diện trong miền chuẩn.

### Bài 5: Phân tích một công thức sai

Một người dùng $q=\lfloor a/b\rfloor$ với mọi $b\ne0$, rồi khẳng định $r=a-bq$ luôn không âm. Hãy đưa phản ví dụ.

**Lời giải:** Lấy $a=17,b=-5$. Khi đó $q=\lfloor-3.4\rfloor=-4$ và $r=17-(-5)(-4)=-3$. Với số chia âm, làm tròn xuống cho dư âm hoặc $0$; muốn dư Euclid phải làm tròn thương lên.

### Bài 6: Tái tạo thương sau chuẩn hóa

Biết phép chia làm tròn về $0$ cho $a=bq_0+r_0$ với $r_0<0$. Một chương trình đổi $r_0$ thành $r_0+|b|$ nhưng giữ nguyên $q_0$. Đẳng thức có còn đúng không?

**Lời giải:** Không. Vế phải tăng thêm $|b|$. Cần đồng thời đổi thương thành $q_0-\operatorname{sgn}(b)$ để phần thay đổi của $bq$ bù lại phần thay đổi của số dư.

## 14. Cách kiểm tra một kết quả chia có dư

Khi giải toán hoặc đọc mã, hãy xác định lần lượt:

1. Số chia có khác $0$ không, và có được giả sử dương không?
2. Thương được chọn theo Euclid, làm tròn về $0$ hay làm tròn xuống?
3. Cặp kết quả có thỏa $a=bq+r$ không?
4. Số dư có đúng miền hoặc đúng quy tắc dấu đã chọn không?
5. Các phép tính trung gian có nằm trong miền kiểu dữ liệu không?

Với quy ước Euclid, câu trả lời cuối cùng phải thỏa đồng thời $a=bq+r$ và $0\le r<|b|$. Hai điều kiện ấy kết nối trực tiếp phép chia có dư với đại diện lớp đồng dư, chỉ số vòng và các chứng minh kết thúc dựa trên số dư giảm dần.