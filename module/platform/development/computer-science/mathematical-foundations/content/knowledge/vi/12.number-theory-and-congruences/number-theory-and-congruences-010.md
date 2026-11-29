# Nghịch đảo modulo và điều kiện tồn tại

Trong số hữu tỉ, chia cho một số khác $0$ có thể được hiểu là nhân với nghịch đảo của nó. Với phép tính theo môđun, ý tưởng tương tự vẫn dùng được, nhưng một lớp khác $0$ chưa chắc có nghịch đảo. Điều kiện quyết định là số đó có nguyên tố cùng nhau với môđun hay không.

Hiểu điều kiện này giúp biến đổi phương trình đồng dư đúng cách, xây dựng phép chia trong các thuật toán số học và tránh lỗi khi áp dụng công thức vốn chỉ hợp lệ trên môđun nguyên tố.

## 1. Định nghĩa và quy ước

Trong toàn bài, môđun $m$ là một số nguyên thỏa $m\ge2$. Ta dùng

$$
a\equiv b\pmod m
\quad\Longleftrightarrow\quad
m\mid(a-b).
$$

Một số nguyên $u$ là **nghịch đảo nhân của $a$ theo môđun $m$** nếu

$$
\boxed{au\equiv1\pmod m.}
$$

Khi tồn tại, lớp đồng dư của $u$ được ký hiệu là $a^{-1}\pmod m$. Ký hiệu này chỉ nghịch đảo trong phép nhân theo môđun, không phải số hữu tỉ $1/a$ dưới dạng thông thường.

Ví dụ:

$$
7\cdot15=105=26\cdot4+1.
$$

Do đó

$$
7^{-1}\equiv15\pmod{26}.
$$

Số $-11$ cũng là một nghịch đảo vì $7(-11)=-77=26(-3)+1$. Hai số $15$ và $-11$ cùng thuộc một lớp đồng dư theo môđun $26$.

### Nghịch đảo được xét theo một môđun cụ thể

Cùng một số có thể khả nghịch với môđun này nhưng không khả nghịch với môđun khác:

- $2$ có nghịch đảo $4$ theo môđun $7$, vì $2\cdot4\equiv1\pmod7$.
- $2$ không có nghịch đảo theo môđun $8$.

Không thể nói một số “có nghịch đảo modulo” mà bỏ qua môđun đang xét.

Ta loại môđun $1$ khỏi bài để tránh trường hợp suy biến trong đó mọi số đều đồng dư và $0\equiv1$. Môđun $0$ cũng không thuộc quy ước ở đây.

## 2. Điều kiện cần và đủ

**Định lý:** Với $m\ge2$, số nguyên $a$ có nghịch đảo theo môđun $m$ khi và chỉ khi

$$
\boxed{\gcd(a,m)=1.}
$$

Điều kiện này áp dụng cho cả $a$ âm. Gcd được hiểu là số không âm, nên $\gcd(a,m)=\gcd(|a|,m)$.

### 2.1. Điều kiện cần

Giả sử $u$ là nghịch đảo của $a$. Từ $au\equiv1\pmod m$, tồn tại số nguyên $k$ sao cho

$$
au-mk=1.
$$

Đặt $d=\gcd(a,m)$. Vì $d\mid a$ và $d\mid m$, $d$ chia hết vế trái, nên $d\mid1$. Do $d>0$, ta có $d=1$.

### 2.2. Điều kiện đủ

Nếu $\gcd(a,m)=1$, đẳng thức Bézout bảo đảm tồn tại $u,v\in\mathbb Z$ sao cho

$$
au+mv=1.
$$

Lấy đồng dư theo $m$:

$$
au\equiv1\pmod m.
$$

Vậy $u$ chính là một nghịch đảo của $a$.

Chứng minh này không chỉ cho biết nghịch đảo tồn tại; nó còn cho một cách tính: tìm hệ số của $a$ trong đẳng thức Bézout bằng thuật toán Euclid mở rộng.

### 2.3. Ví dụ không tồn tại

Với $a=6,m=15$, gcd bằng $3$. Mọi số dạng $6u+15v$ đều chia hết cho $3$, nên không thể bằng $1$. Vì vậy $6$ không có nghịch đảo theo môđun $15$.

Tương tự, $0$ không có nghịch đảo khi $m\ge2$, bởi $0u\equiv0$, không thể đồng dư với $1$.

## 3. Nghịch đảo duy nhất theo lớp đồng dư

Một số khả nghịch có vô hạn đại diện nguyên cho nghịch đảo, nhưng chỉ có **một lớp đồng dư nghịch đảo**.

Giả sử $u$ và $v$ đều là nghịch đảo của $a$:

$$
au\equiv1\pmod m,\qquad av\equiv1\pmod m.
$$

Nhân đồng dư thứ hai với $u$:

$$
uav\equiv u\pmod m.
$$

Mặt khác, do $ua\equiv1\pmod m$, vế trái đồng dư với $v$. Suy ra

$$
u\equiv v\pmod m.
$$

Nếu chọn đại diện chuẩn trong

$$
\{0,1,\ldots,m-1\},
$$

thì nghịch đảo là duy nhất dưới dạng một số cụ thể. Đại diện ấy thực tế không thể bằng $0$ khi $m\ge2$.

Ví dụ, nghịch đảo của $7$ theo môđun $26$ có các đại diện

$$
\ldots,-37,-11,15,41,67,\ldots,
$$

nhưng đại diện chuẩn duy nhất là $15$.

## 4. Nhìn qua phép nhân trên các lớp đồng dư

Xét ánh xạ trên các lớp đồng dư:

$$
T_a([x])=[ax].
$$

Nếu $a$ có nghịch đảo $u$, ánh xạ $T_u$ khôi phục đầu vào:

$$
T_u(T_a([x]))=[uax]=[x].
$$

Vì thế nhân với $a$ là một phép hoán vị các lớp đồng dư. Không lớp nào bị mất và không có hai lớp khác nhau bị đưa đến cùng kết quả.

Khi $d=\gcd(a,m)>1$, sự khôi phục ấy không thể tồn tại. Thật vậy, số

$$
z=\frac md
$$

thỏa $1\le z<m$ và

$$
az=\frac ad\,m\equiv0\pmod m.
$$

Hai lớp khác nhau $[0]$ và $[z]$ đều bị nhân với $a$ thành $[0]$. Phép nhân đã làm mất khả năng phân biệt đầu vào.

Ví dụ theo môđun $12$, nhân với $8$ cho

$$
0\mapsto0,\quad1\mapsto8,\quad2\mapsto4,\quad3\mapsto0.
$$

Hai đầu vào $0$ và $3$ bị trùng kết quả. Do $\gcd(8,12)=4$, không thể “chia lại cho $8$” để tìm duy nhất đầu vào.

Góc nhìn này giải thích trực tiếp điều kiện gcd: nghịch đảo tồn tại đúng khi phép nhân còn đủ thông tin để đảo ngược trên các lớp đồng dư.

## 5. Môđun nguyên tố và môđun hợp số

### 5.1. Môđun nguyên tố

Nếu $p$ là số nguyên tố, mọi số không chia hết cho $p$ đều có gcd với $p$ bằng $1$. Vì vậy tất cả các lớp khác $0$ theo môđun $p$ đều có nghịch đảo.

Ví dụ, theo môđun $7$:

| $a$ | Nghịch đảo chuẩn | Kiểm tra tích theo môđun $7$ |
|---|---|---|
| $1$ | $1$ | $1$ |
| $2$ | $4$ | $8\equiv1$ |
| $3$ | $5$ | $15\equiv1$ |
| $4$ | $2$ | $8\equiv1$ |
| $5$ | $3$ | $15\equiv1$ |
| $6$ | $6$ | $36\equiv1$ |

Đây là cơ sở để phép chia cho một lớp khác $0$ hoạt động trong trường hữu hạn $\mathbb Z/p\mathbb Z$.

### 5.2. Môđun hợp số

Với môđun hợp số, có những lớp khác $0$ không khả nghịch. Tuy nhiên, cũng có nhiều lớp khác $0$ vẫn khả nghịch.

Theo môđun $12$, các đại diện khả nghịch là

$$
1,5,7,11,
$$

vì chính xác các số này nguyên tố cùng nhau với $12$. Trong ví dụ này, mỗi số là nghịch đảo của chính nó:

$$
5^2=25\equiv1,\quad7^2=49\equiv1,\quad11^2=121\equiv1\pmod{12}.
$$

Điều đó là tính chất của ví dụ cụ thể, không phải mọi nghịch đảo đều bằng số ban đầu.

Tập các lớp khả nghịch thường được ký hiệu

$$
(\mathbb Z/m\mathbb Z)^\times.
$$

Trong tập này, phép nhân đóng, có đơn vị $[1]$, và mỗi phần tử có nghịch đảo. Số phần tử của nó là hàm Euler $\varphi(m)$.

## 6. Tính bằng thuật toán Euclid mở rộng

Để tìm nghịch đảo của $a$ theo môđun $m$:

1. Chuẩn hóa $a$ thành đại diện $a_0$ trong $[0,m-1]$.
2. Dùng Euclid mở rộng tìm $d,u,v$ sao cho $a_0u+mv=d$.
3. Nếu $d\ne1$, báo không tồn tại nghịch đảo.
4. Nếu $d=1$, chuẩn hóa $u$ theo môđun $m$.

Chuẩn hóa $a$ không đổi bài toán vì $a\equiv a_0\pmod m$ và $\gcd(a,m)=\gcd(a_0,m)$.

### 6.1. Ví dụ chi tiết: nghịch đảo của $7$ theo môđun $26$

Các bước Euclid:

$$
\begin{aligned}
26&=7\cdot3+5,\\
7&=5\cdot1+2,\\
5&=2\cdot2+1,\\
2&=1\cdot2+0.
\end{aligned}
$$

Gcd bằng $1$. Thế ngược:

$$
\begin{aligned}
1&=5-2\cdot2\\
 &=5-2(7-5)\\
 &=3\cdot5-2\cdot7\\
 &=3(26-3\cdot7)-2\cdot7\\
 &=3\cdot26-11\cdot7.
\end{aligned}
$$

Hệ số của $7$ là $-11$, nên nghịch đảo chuẩn là

$$
-11\equiv15\pmod{26}.
$$

Kiểm tra lại:

$$
7\cdot15=105\equiv1\pmod{26}.
$$

### 6.2. Mã giả tự chứa

Mã giả sau chỉ theo dõi hệ số của $a_0$; hệ số của $m$ tồn tại trong bất biến nhưng không cần lưu để trả nghịch đảo.

```text
modInverse(a, m):
    require m >= 2
    a0 = canonicalRemainder(a, m)

    oldR, r = a0, m
    oldS, s = 1, 0

    while r != 0:
        q = oldR div r
        oldR, r = r, oldR - q * r
        oldS, s = s, oldS - q * s

    if oldR != 1:
        return NO_INVERSE

    return canonicalRemainder(oldS, m)
```

Các phép gán cặp là gán đồng thời. Tại mọi bước, có các số nguyên $v_0,v_1$ sao cho

$$
\text{oldR}=a_0\cdot\text{oldS}+m v_0,
$$

$$
\text{r}=a_0\cdot\text{s}+m v_1.
$$

Khi vòng lặp dừng, `oldR` là gcd. Nếu nó bằng $1$, hệ số `oldS` thỏa yêu cầu nghịch đảo.

Sau chuẩn hóa $a_0<m$, số phép chia của thuật toán là $O(\log m)$. Đây là độ phức tạp tính theo số bước số học; với số nguyên nhiều bit, cần tính thêm chi phí của mỗi phép chia và các phép cập nhật hệ số.

## 7. Cài đặt với số nguyên chính xác trong Java

Nếu dùng `int` hoặc `long` để tự cài đặt Euclid mở rộng, cần xét tràn số trong các phép tính hệ số. Việc đáp án cuối cùng nhỏ hơn $m$ không bảo đảm các tích hoặc hiệu trung gian đều nằm trong miền kiểu số.

Khi cần số nguyên có độ lớn tùy ý, có thể dùng `BigInteger`:

```java
import java.math.BigInteger;

static BigInteger inverse(BigInteger a, BigInteger modulus) {
    if (modulus.compareTo(BigInteger.valueOf(2)) < 0) {
        throw new IllegalArgumentException("modulus must be at least 2");
    }

    BigInteger normalized = a.mod(modulus);
    return normalized.modInverse(modulus);
}
```

Ví dụ:

```java
BigInteger result = inverse(
    BigInteger.valueOf(7),
    BigInteger.valueOf(26)
);
// result = 15
```

Nếu `normalized` không nguyên tố cùng nhau với `modulus`, `modInverse` không có kết quả để trả và ném `ArithmeticException`. Tùy giao diện của chương trình, có thể chuyển trường hợp này thành một kết quả “không có nghịch đảo”. Không nên gán một giá trị mặc định như $0$ rồi tiếp tục tính như thể đã có nghịch đảo.

Nếu chỉ cần chuẩn hóa một số dư trong Java với môđun dương, `Math.floorMod` phù hợp hơn việc mặc nhiên cho rằng `%` luôn cho dư không âm. Chẳng hạn `-11 % 26` bằng $-11$, trong khi đại diện chuẩn cần dùng là $15$.

## 8. Chia theo môđun và giải đồng dư tuyến tính

Khi $a$ khả nghịch theo môđun $m$, phương trình

$$
ax\equiv b\pmod m
$$

tương đương với

$$
x\equiv a^{-1}b\pmod m.
$$

Đây là một lớp nghiệm duy nhất. Phép biến đổi hợp lệ vì nhân cả hai vế với nghịch đảo của $a$.

### 8.1. Ví dụ có nghịch đảo

Giải

$$
7x\equiv9\pmod{26}.
$$

Vì $7^{-1}\equiv15$, ta có

$$
x\equiv15\cdot9=135\equiv5\pmod{26}.
$$

Kiểm tra $7\cdot5=35\equiv9\pmod{26}$.

### 8.2. Không có nghịch đảo chưa có nghĩa là phương trình vô nghiệm

Xét

$$
6x\equiv8\pmod{14}.
$$

Số $6$ không khả nghịch vì $\gcd(6,14)=2$. Tuy vậy, phương trình vẫn có nghiệm.

Tổng quát, với $d=\gcd(a,m)$:

$$
ax\equiv b\pmod m
\quad\Longleftrightarrow\quad
ax+my=b\text{ có nghiệm nguyên theo }x,y.
$$

Vì thế phương trình có nghiệm khi và chỉ khi $d\mid b$.

Nếu $d\mid b$, chia cả ba số $a,b,m$ cho $d$ để được

$$
\frac ad x\equiv\frac bd\pmod{m/d}.
$$

Trong ví dụ:

$$
3x\equiv4\pmod7.
$$

Nghịch đảo của $3$ theo môđun $7$ là $5$, nên

$$
x\equiv20\equiv6\pmod7.
$$

Do đó, trong miền $0\le x<14$, có hai nghiệm là $6$ và $13$.

Còn $6x\equiv5\pmod{14}$ vô nghiệm vì $2\nmid5$.

Khi $d\mid b$, một lớp nghiệm theo môđun $m/d$ cho đúng $d$ lớp nghiệm theo môđun $m$. Trường hợp $m/d=1$ cần hiểu trực tiếp: nếu $a\equiv0\pmod m$ và $b\equiv0\pmod m$, mọi lớp $x$ đều là nghiệm; không cần gọi một hàm nghịch đảo với môđun $1$.

### 8.3. Không được khử một thừa số tùy ý và giữ nguyên môđun

Từ

$$
2x\equiv2\pmod6,
$$

không thể kết luận $x\equiv1\pmod6$. Các nghiệm chuẩn là $1$ và $4$.

Sau khi chia hệ số và môđun cho gcd $2$, kết luận đúng là

$$
x\equiv1\pmod3.
$$

Việc khử một thừa số mà giữ nguyên môđun đòi hỏi thừa số đó có nghịch đảo theo môđun đang xét.

## 9. Tính nghịch đảo bằng lũy thừa

### 9.1. Trường hợp môđun nguyên tố

Định lý Fermat nhỏ nói rằng nếu $p$ nguyên tố và $p\nmid a$ thì

$$
a^{p-1}\equiv1\pmod p.
$$

Suy ra

$$
\boxed{a^{-1}\equiv a^{p-2}\pmod p.}
$$

Có thể tính lũy thừa này bằng bình phương và nhân, dùng $O(\log p)$ phép nhân theo môđun.

Ví dụ, theo môđun $7$:

$$
3^{-1}\equiv3^5=243\equiv5\pmod7.
$$

Công thức yêu cầu đồng thời $p$ nguyên tố và $a\not\equiv0\pmod p$.

### 9.2. Vì sao không thay môđun bất kỳ vào công thức Fermat?

Với $a=3,m=10$, gcd bằng $1$, nên nghịch đảo tồn tại và bằng $7$. Nhưng

$$
3^{10-2}=3^8\equiv1\pmod{10},
$$

không bằng nghịch đảo $7$.

Lỗi ở đây là áp dụng số mũ $m-2$ mà không có giả thiết môđun nguyên tố.

### 9.3. Mở rộng bằng định lý Euler

Nếu $\gcd(a,m)=1$, định lý Euler cho

$$
a^{\varphi(m)}\equiv1\pmod m,
$$

nên

$$
a^{-1}\equiv a^{\varphi(m)-1}\pmod m.
$$

Tuy nhiên, cần biết $\varphi(m)$ để dùng công thức này, và việc tìm nó thường dựa trên thông tin phân tích thừa số của $m$. Euclid mở rộng tìm nghịch đảo trực tiếp mà không cần môđun nguyên tố hay cần biết $\varphi(m)$.

| Phương pháp | Điều kiện | Thông tin cần có |
|---|---|---|
| Euclid mở rộng | $\gcd(a,m)=1$ | $a,m$ |
| Lũy thừa $a^{p-2}$ | $p$ nguyên tố, $p\nmid a$ | Môđun nguyên tố đã được xác định |
| Lũy thừa $a^{\varphi(m)-1}$ | $\gcd(a,m)=1$ | Giá trị $\varphi(m)$ |

Các phương pháp lũy thừa vẫn phải xử lý phép nhân theo môđun sao cho không tràn kiểu dữ liệu trung gian.

## 10. Các quy tắc tính với nghịch đảo

Giả sử $a,b$ đều khả nghịch theo môđun $m$. Khi ấy:

$$
(ab)^{-1}\equiv a^{-1}b^{-1}\pmod m,
$$

vì

$$
(ab)(a^{-1}b^{-1})\equiv1\pmod m.
$$

Ngoài ra:

$$
(a^{-1})^{-1}\equiv a\pmod m,
$$

$$
(-a)^{-1}\equiv-a^{-1}\pmod m,
$$

và với $k\ge0$,

$$
(a^k)^{-1}\equiv(a^{-1})^k\pmod m.
$$

Mỗi công thức đều giả sử nghịch đảo cần dùng tồn tại. Không thể áp dụng chúng để tạo ra nghịch đảo cho một phần tử không nguyên tố cùng nhau với môđun.

### Phân số theo môđun

Biểu thức

$$
\frac bc\pmod m
$$

chỉ nên được hiểu là $b\cdot c^{-1}\pmod m$ khi $\gcd(c,m)=1$. Chẳng hạn, theo môđun $7$:

$$
\frac32\equiv3\cdot4\equiv5\pmod7.
$$

Theo môđun $8$, mẫu $2$ không có nghịch đảo, nên không thể dùng cùng phép chia để xác định một lớp duy nhất.

## 11. Tính nhiều nghịch đảo với một lần nghịch đảo

Nếu cần nghịch đảo của $a_1,\ldots,a_n$ và **tất cả đều khả nghịch** theo môđun $m$, có thể tận dụng tích tiền tố.

Đặt

$$
P_0=1,\qquad P_i\equiv a_1a_2\cdots a_i\pmod m.
$$

Vì tích các phần tử khả nghịch vẫn khả nghịch, tính được $T=P_n^{-1}$. Sau đó duyệt ngược:

```text
T = inverse(P[n], m)
for i from n down to 1:
    inverseA[i] = canonicalRemainder(T * P[i - 1], m)
    T = canonicalRemainder(T * a[i], m)
```

Trước khi xử lý chỉ số $i$, bất biến là $T\equiv P_i^{-1}$. Do $P_i\equiv P_{i-1}a_i$,

$$
T P_{i-1}\equiv a_i^{-1}\pmod m.
$$

Sau cập nhật $T\leftarrow Ta_i$, ta có $T\equiv P_{i-1}^{-1}$, đúng cho vòng kế tiếp.

Cách này cần một lần tính nghịch đảo và $O(n)$ phép nhân theo môđun. Điều kiện tất cả phần tử đều khả nghịch là bắt buộc: nếu một phần tử không khả nghịch, tích tiền tố cuối cũng không khả nghịch, nên không thể bắt đầu bước duyệt ngược này.

## 12. Những lỗi thường gặp khi dùng trong thuật toán

| Lỗi | Cách lập luận đúng |
|---|---|
| “$a\ne0$ nên có thể chia theo môđun.” | Kiểm tra $\gcd(a,m)=1$; khác $0$ chỉ đủ khi môđun là số nguyên tố và xét lớp khác $0$. |
| “Dùng $a^{m-2}$ cho mọi môđun.” | Công thức này cần môđun nguyên tố. |
| “Euclid mở rộng trả hệ số âm nên kết quả sai.” | Hệ số âm là đại diện hợp lệ; chuẩn hóa theo môđun dương để nhận đại diện chuẩn. |
| “Không có nghịch đảo thì mọi phương trình $ax\equiv b$ đều vô nghiệm.” | Kiểm tra điều kiện $\gcd(a,m)\mid b$; có thể có nhiều lớp nghiệm. |
| “Có thể khử hệ số bất kỳ mà giữ nguyên môđun.” | Phải có nghịch đảo, hoặc chia cả môđun cho gcd khi xử lý đồng dư tuyến tính. |
| “Kết quả đã lấy môđun nên tích trung gian không thể tràn.” | Phép nhân xảy ra trước phép lấy dư; cần kiểu hoặc thuật toán nhân phù hợp. |

Một ứng dụng cần chú ý là công thức tổ hợp có chứa nghịch đảo của giai thừa. Với môđun nguyên tố $p$, nếu một giai thừa có đối số ít nhất $p$, giai thừa đó chứa thừa số $p$ và đồng dư với $0$, nên không có nghịch đảo. Việc môđun nguyên tố không làm mọi biểu thức mẫu số tự động khả nghịch.

## 13. Bài tập tự kiểm tra

### Bài 1: Kiểm tra điều kiện tồn tại

Các số sau có nghịch đảo theo môđun tương ứng không?

1. $5$ theo môđun $18$.
2. $6$ theo môđun $18$.
3. $-3$ theo môđun $10$.
4. $0$ theo môđun $11$.

**Lời giải:**

1. Có, vì gcd bằng $1$; nghịch đảo là $11$ do $5\cdot11=55\equiv1\pmod{18}$.
2. Không, vì gcd bằng $6$.
3. Có, vì gcd bằng $1$; nghịch đảo là $3$ do $(-3)\cdot3=-9\equiv1\pmod{10}$.
4. Không, vì gcd bằng $11$.

### Bài 2: Tính bằng Bézout

Tìm nghịch đảo của $35$ theo môđun $64$.

**Lời giải:** Một đẳng thức Bézout là

$$
35\cdot11+64(-6)=385-384=1.
$$

Vậy nghịch đảo chuẩn là $11$.

### Bài 3: Giải phương trình đồng dư

Giải

$$
5x\equiv7\pmod{18}.
$$

**Lời giải:** Nghịch đảo của $5$ là $11$, nên

$$
x\equiv11\cdot7=77\equiv5\pmod{18}.
$$

Kiểm tra $5\cdot5=25\equiv7\pmod{18}$.

### Bài 4: Không có nghịch đảo nhưng vẫn có nghiệm

Giải $4x\equiv6\pmod{10}$ trong miền $0\le x<10$.

**Lời giải:** Gcd bằng $2$ và $2\mid6$. Chia hệ số, vế phải và môđun cho $2$:

$$
2x\equiv3\pmod5.
$$

Nghịch đảo của $2$ theo môđun $5$ là $3$, nên $x\equiv9\equiv4\pmod5$. Hai nghiệm chuẩn theo môđun $10$ là $4$ và $9$.

### Bài 5: Phát hiện công thức sai

Một chương trình tính nghịch đảo của $3$ theo môđun $10$ bằng $3^{10-2}\bmod10$ và nhận $1$. Hãy giải thích lỗi và cho đáp án đúng.

**Lời giải:** Môđun $10$ không nguyên tố, nên công thức Fermat với số mũ $m-2$ không áp dụng. Đáp án đúng là $7$, vì $3\cdot7=21\equiv1\pmod{10}$.

### Bài 6: Chứng minh phép khử

Giả sử $\gcd(c,m)=1$. Chứng minh

$$
ca\equiv cb\pmod m\quad\Longleftrightarrow\quad a\equiv b\pmod m.
$$

**Lời giải:** Chiều từ phải sang trái có được bằng cách nhân với $c$. Ở chiều ngược, nhân cả hai vế với $c^{-1}$ để thu được $a\equiv b\pmod m$.

Nếu bỏ giả thiết gcd, kết luận có thể sai: $2\cdot1\equiv2\cdot4\pmod6$, nhưng $1\not\equiv4\pmod6$.

## 14. Cách áp dụng điều kiện tồn tại

Khi gặp một phép chia theo môđun, trước hết xác định môđun dương $m\ge2$ và mẫu số hoặc hệ số cần khử. Tính gcd của hệ số đó với $m$. Nếu gcd bằng $1$, có thể tìm nghịch đảo bằng Euclid mở rộng, chuẩn hóa đại diện và kiểm tra bằng tích đồng dư với $1$.

Nếu gcd lớn hơn $1$, hãy quay lại phương trình gốc: nó có thể vô nghiệm hoặc có nhiều lớp nghiệm, tùy vế phải. Điều kiện nguyên tố cùng nhau chính là ranh giới giữa một phép nhân đảo ngược được và một phép nhân làm các lớp đồng dư khác nhau trùng kết quả.