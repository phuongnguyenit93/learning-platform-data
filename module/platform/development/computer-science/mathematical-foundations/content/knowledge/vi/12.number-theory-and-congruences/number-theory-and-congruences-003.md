# Số nguyên tố, hợp số và phân tích thừa số

Số nguyên tố là những viên gạch cơ bản của số học. Mọi số nguyên lớn hơn 1 đều là số nguyên tố hoặc có thể phân tích thành tích các số nguyên tố. Định lý cơ bản của số học còn khẳng định rằng cách phân tích này là duy nhất nếu không xét thứ tự các thừa số.

Việc nhận biết số nguyên tố và phân tích một số thành thừa số nguyên tố giúp giải bài toán chia hết, tìm ước chung lớn nhất, bội chung nhỏ nhất, rút gọn phân số và xây dựng nhiều thuật toán. Trong khoa học máy tính, các khái niệm này xuất hiện trong mật mã học, kiểm tra số học, xử lý số nguyên lớn và các bài toán làm việc với chu kỳ.

Bài học thuộc module **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS**, xây nền tảng toán học cho khoa học máy tính qua logic, tập hợp, quan hệ, hàm, chứng minh, quy nạp và toán rời rạc. Sau bài học, người học có thể:

- Phân biệt số nguyên tố, hợp số và số 1.
- Vận dụng các tính chất chia hết và bổ đề Euclid.
- Giải thích định lý cơ bản của số học về sự tồn tại và tính duy nhất của phân tích thừa số nguyên tố.
- Phân tích một số nguyên dương thành tích các lũy thừa của số nguyên tố.
- Dùng phân tích thừa số để tính ước chung lớn nhất và bội chung nhỏ nhất.
- Kiểm tra tính nguyên tố bằng phép chia thử và sàng Eratosthenes.
- Liên hệ chia hết, số nguyên tố và phân tích thừa số với đồng dư và ứng dụng khoa học máy tính.

## 1. Chia hết và ước số

Các khái niệm số nguyên tố và hợp số được xây dựng từ quan hệ chia hết.

Với hai số nguyên \(a,b\), trong đó \(a\ne0\), ta nói \(a\) **là ước của** \(b\), ký hiệu:

\[
a\mid b,
\]

nếu tồn tại số nguyên \(k\) sao cho:

\[
b=ak.
\]

Khi \(a\mid b\), \(a\) được gọi là ước của \(b\), còn \(b\) là bội của \(a\).

Ví dụ:

\[
3\mid 18
\]

vì \(18=3\cdot6\), nhưng:

\[
4\nmid 18
\]

vì không tồn tại số nguyên \(k\) sao cho \(18=4k\).

Trong bài học về số nguyên tố, ta thường xét các ước dương của một số nguyên dương.

### 1.1. Một số tính chất chia hết

Với \(a,b,c\in\mathbb{Z}\):

- \(a\mid a\), vì \(a=a\cdot1\).
- Nếu \(a\mid b\) và \(b\mid c\), thì \(a\mid c\).
- Nếu \(a\mid b\) và \(a\mid c\), thì \(a\mid(b+c)\) và \(a\mid(b-c)\).
- Nếu \(a\mid b\), thì \(a\mid bc\) với mọi \(c\in\mathbb{Z}\).
- Nếu \(a\mid b\) và \(b\ne0\), thì \(|a|\leq|b|\).

Ví dụ, vì \(5\mid20\) và \(5\mid35\), nên:

\[
5\mid(20+35)=55
\]

và:

\[
5\mid(35-20)=15.
\]

Các tính chất này được dùng để chứng minh bổ đề về số nguyên tố và biến đổi biểu thức chia hết.

### 1.2. Ước dương và số lượng ước

Với \(n>0\), tập ước dương của \(n\) là:

\[
D(n)=\{d\in\mathbb{Z}_{>0}\mid d\mid n\}.
\]

Ví dụ:

\[
D(12)=\{1,2,3,4,6,12\}.
\]

Mọi số nguyên dương đều có ít nhất hai ước dương \(1\) và chính nó, trừ số 1 chỉ có một ước dương.

Số lượng ước dương của \(n\), thường ký hiệu \(\tau(n)\), sẽ được tính dễ dàng khi biết phân tích thừa số nguyên tố của \(n\).

## 2. Số nguyên tố và hợp số

### 2.1. Định nghĩa số nguyên tố

Một số nguyên dương \(p>1\) là **số nguyên tố** nếu nó có đúng hai ước dương:

\[
1\quad\text{và}\quad p.
\]

Ví dụ:

\[
2,3,5,7,11,13,17,19
\]

đều là số nguyên tố.

Số 2 là số nguyên tố chẵn duy nhất. Mọi số chẵn lớn hơn 2 đều chia hết cho 2 và có ước dương khác 1 và chính nó, nên là hợp số.

### 2.2. Định nghĩa hợp số

Một số nguyên dương \(n>1\) là **hợp số** nếu nó có một ước dương khác 1 và khác chính nó.

Ví dụ:

- \(4=2\cdot2\).
- \(6=2\cdot3\).
- \(12=3\cdot4\).
- \(21=3\cdot7\).

Các số này đều có nhiều hơn hai ước dương, nên là hợp số.

### 2.3. Số 1 không phải số nguyên tố cũng không phải hợp số

Số 1 chỉ có đúng một ước dương là 1. Vì định nghĩa số nguyên tố yêu cầu đúng hai ước dương và định nghĩa hợp số yêu cầu có ước dương khác 1 và chính nó, nên:

\[
\boxed{1\text{ không phải số nguyên tố cũng không phải hợp số.}}
\]

Quy ước này rất quan trọng để định lý phân tích thừa số nguyên tố có tính duy nhất.

### 2.4. Bảng phân loại

| Số \(n\) | Các ước dương | Phân loại |
|---:|---|---|
| 1 | \(1\) | Không nguyên tố, không hợp số |
| 2 | \(1,2\) | Nguyên tố |
| 3 | \(1,3\) | Nguyên tố |
| 4 | \(1,2,4\) | Hợp số |
| 5 | \(1,5\) | Nguyên tố |
| 9 | \(1,3,9\) | Hợp số |
| 11 | \(1,11\) | Nguyên tố |
| 15 | \(1,3,5,15\) | Hợp số |

Mọi số nguyên dương lớn hơn 1 thuộc đúng một trong hai loại: nguyên tố hoặc hợp số.

## 3. Các tính chất quan trọng của số nguyên tố

Số nguyên tố có những tính chất giúp phân tích và chứng minh các kết quả số học.

### 3.1. Mọi số nguyên lớn hơn 1 có ít nhất một ước nguyên tố

Với mọi số nguyên \(n>1\), tồn tại một số nguyên tố \(p\) sao cho:

\[
p\mid n.
\]

**Lý do:** Trong các ước dương lớn hơn 1 của \(n\), chọn ước nhỏ nhất \(d\). Nếu \(d\) là hợp số thì \(d=uv\) với \(1<u<d\), \(1<v<d\). Vì \(d\mid n\), ta có \(u\mid n\), trái với tính nhỏ nhất của \(d\). Do đó \(d\) phải là số nguyên tố.

Kết quả này bảo đảm rằng khi bắt đầu phân tích một số lớn hơn 1, ta luôn tìm được thừa số nguyên tố đầu tiên.

### 3.2. Bổ đề Euclid

**Bổ đề Euclid:** Nếu \(p\) là số nguyên tố và:

\[
p\mid ab,
\]

thì:

\[
\boxed{p\mid a\quad\text{hoặc}\quad p\mid b.}
\]

Ví dụ, \(7\mid 42=6\cdot7\), và 7 chia hết thừa số thứ hai. Nếu \(5\mid 30=6\cdot5\), tương tự 5 chia hết thừa số thứ hai.

Điều quan trọng của bổ đề không nằm ở ví dụ có một thừa số hiển nhiên chia hết cho \(p\), mà ở kết luận tổng quát: một số nguyên tố chia tích thì phải chia ít nhất một thừa số.

**Chứng minh phác thảo:** Giả sử \(p\nmid a\). Vì \(p\) nguyên tố, ước chung lớn nhất của \(p\) và \(a\) bằng 1:

\[
\gcd(p,a)=1.
\]

Theo hệ thức Bézout, tồn tại \(x,y\in\mathbb{Z}\) sao cho:

\[
xp+ya=1.
\]

Nhân hai vế với \(b\):

\[
xpb+yab=b.
\]

Vì \(p\mid xpb\) và giả thiết \(p\mid ab\) cho \(p\mid yab\), nên \(p\) chia tổng ở vế trái. Do đó \(p\mid b\).

Vậy nếu \(p\) không chia \(a\), nó phải chia \(b\), chứng minh bổ đề.

Điều kiện \(p\) là số nguyên tố rất quan trọng. Nếu thay bằng hợp số 6, kết luận tương tự không còn đúng: \(6\mid2\cdot3\), nhưng \(6\nmid2\) và \(6\nmid3\).

### 3.3. Có vô hạn số nguyên tố

Tập số nguyên tố không có phần tử lớn nhất; có vô hạn số nguyên tố.

**Chứng minh bằng phản chứng (ý tưởng Euclid):**

Giả sử chỉ có hữu hạn số nguyên tố:

\[
p_1,p_2,\ldots,p_k.
\]

Xét số:

\[
N=p_1p_2\cdots p_k+1.
\]

Theo tính chất ở phần trước, \(N>1\) có ít nhất một ước nguyên tố \(q\). Nhưng khi chia \(N\) cho bất kỳ \(p_i\), ta đều có số dư 1. Vì vậy không \(p_i\) nào chia hết \(N\), nghĩa là \(q\) không nằm trong danh sách đã liệt kê. Điều này mâu thuẫn với giả thiết danh sách chứa mọi số nguyên tố.

Do đó, có vô hạn số nguyên tố.

Số \(N\) trong chứng minh không nhất thiết là số nguyên tố; điều cần thiết là nó có một ước nguyên tố không xuất hiện trong danh sách giả định.

## 4. Định lý cơ bản của số học

Định lý cơ bản của số học khẳng định:

**Mọi số nguyên dương \(n>1\) có thể biểu diễn thành tích các số nguyên tố, và biểu diễn đó là duy nhất nếu không xét thứ tự các thừa số.**

Nói cách khác, tồn tại các số nguyên tố phân biệt \(p_1,\ldots,p_k\) và các số mũ nguyên dương \(e_1,\ldots,e_k\) sao cho:

\[
\boxed{
n=p_1^{e_1}p_2^{e_2}\cdots p_k^{e_k}.
}
\]

Biểu diễn này gọi là **phân tích thừa số nguyên tố** (prime factorization).

Ví dụ:

\[
360=2^3\cdot3^2\cdot5.
\]

Không có cách phân tích nào khác thành tích các số nguyên tố với bộ số mũ khác, ngoại trừ đổi thứ tự các thừa số.

### 4.1. Vì sao luôn tồn tại phân tích?

Có thể chứng minh bằng quy nạp mạnh theo \(n\).

- Nếu \(n\) là số nguyên tố, bản thân \(n\) đã là tích của một số nguyên tố.
- Nếu \(n\) là hợp số, viết \(n=ab\) với \(1<a<n\), \(1<b<n\). Theo giả thiết quy nạp, \(a\) và \(b\) đều phân tích được thành tích các số nguyên tố. Nhân hai biểu diễn đó lại, ta được phân tích của \(n\).

Vì vậy mọi \(n>1\) đều có phân tích thừa số nguyên tố.

### 4.2. Vì sao phân tích là duy nhất?

Giả sử một số có hai biểu diễn:

\[
n=p_1p_2\cdots p_r
=q_1q_2\cdots q_s,
\]

trong đó mọi \(p_i,q_j\) đều là số nguyên tố, cho phép lặp lại thừa số.

Vì \(p_1\mid q_1q_2\cdots q_s\), theo bổ đề Euclid, \(p_1\) phải chia một trong các \(q_j\). Do \(q_j\) là số nguyên tố, suy ra \(p_1=q_j\). Ta có thể đổi thứ tự để đặt hai thừa số bằng nhau cạnh nhau rồi khử chúng ở hai vế.

Lặp lại quá trình này, các thừa số nguyên tố ở hai biểu diễn phải trùng nhau với cùng số lần xuất hiện. Vì vậy phân tích là duy nhất nếu không xét thứ tự.

### 4.3. Dạng chuẩn theo số mũ

Thay vì viết một thừa số lặp lại nhiều lần, ta gom các thừa số giống nhau thành lũy thừa:

\[
\begin{aligned}
72&=2\cdot2\cdot2\cdot3\cdot3\\
&=2^3\cdot3^2.
\end{aligned}
\]

Dạng chuẩn này giúp tính toán dễ hơn, đặc biệt khi tìm ước, bội, ước chung lớn nhất và bội chung nhỏ nhất.

Với \(n=1\), có thể xem phân tích thừa số nguyên tố là tích rỗng, bằng 1. Quy ước này hữu ích trong một số công thức tổng quát, dù 1 không có thừa số nguyên tố.

## 5. Phương pháp phân tích một số thành thừa số nguyên tố

Cách cơ bản để phân tích một số nguyên dương là chia thử lần lượt cho các số nguyên tố nhỏ.

### 5.1. Quy trình chia thử

Với số cần phân tích \(n>1\):

1. Bắt đầu từ số nguyên tố nhỏ nhất là 2.
2. Nếu số đang xét chia hết cho \(p\), chia liên tiếp cho \(p\) đến khi không còn chia hết.
3. Ghi lại số lần chia, đó là số mũ của \(p\).
4. Chuyển sang số nguyên tố tiếp theo.
5. Dừng khi \(p^2\) lớn hơn phần còn lại.
6. Nếu phần còn lại lớn hơn 1, phần đó là một số nguyên tố và được thêm vào phân tích.

Chỉ cần thử đến căn bậc hai của số đang xét. Nếu số còn lại là hợp số, nó phải có ít nhất một ước nguyên tố không vượt quá căn bậc hai của nó.

### 5.2. Ví dụ: phân tích 7560

Ta lần lượt chia:

| Phép chia | Kết quả | Số lần xuất hiện |
|---|---:|---:|
| \(7560\div2\) | 3780 | |
| \(3780\div2\) | 1890 | |
| \(1890\div2\) | 945 | \(2^3\) |
| \(945\div3\) | 315 | |
| \(315\div3\) | 105 | |
| \(105\div3\) | 35 | \(3^3\) |
| \(35\div5\) | 7 | \(5^1\) |
| \(7\div7\) | 1 | \(7^1\) |

Do đó:

\[
\boxed{7560=2^3\cdot3^3\cdot5\cdot7.}
\]

Kiểm tra:

\[
2^3\cdot3^3\cdot5\cdot7
=8\cdot27\cdot5\cdot7
=7560.
\]

### 5.3. Ví dụ: phân tích 1001

Thử chia cho các số nguyên tố nhỏ:

\[
1001\div7=143.
\]

Tiếp tục:

\[
143\div11=13.
\]

Cả 7, 11 và 13 đều là số nguyên tố, nên:

\[
\boxed{1001=7\cdot11\cdot13.}
\]

### 5.4. Vì sao chỉ cần thử đến căn bậc hai?

Nếu \(n\) là hợp số, ta có thể viết:

\[
n=ab,\qquad1<a\leq b<n.
\]

Nếu cả \(a\) và \(b\) đều lớn hơn \(\sqrt n\), tích của chúng sẽ lớn hơn \(n\), mâu thuẫn. Vì vậy:

\[
a\leq\sqrt n.
\]

Do \(a\) có ít nhất một ước nguyên tố, \(n\) phải có một ước nguyên tố không vượt quá \(\sqrt n\).

Vì vậy, nếu không có số nguyên tố nào \(p\leq\sqrt n\) chia hết \(n\), thì \(n\) là số nguyên tố.

### 5.5. Mã giả phân tích thừa số

~~~text
factorize(n):
    factors = []
    p = 2

    while p * p <= n:
        exponent = 0

        while n % p == 0:
            n = n div p
            exponent = exponent + 1

        if exponent > 0:
            append (p, exponent) to factors

        p = next integer

    if n > 1:
        append (n, 1) to factors

    return factors
~~~

Đây là mã giả đơn giản, thử mọi số nguyên làm ứng viên. Khi cài đặt thực tế, có thể chỉ duyệt các số nguyên tố để giảm số phép thử. Phép chia trong mã giả được hiểu là chia nguyên vì chỉ thực hiện khi số dư bằng 0.

## 6. Tính số ước từ phân tích thừa số nguyên tố

Nếu:

\[
n=p_1^{e_1}p_2^{e_2}\cdots p_k^{e_k},
\]

thì mỗi ước dương của \(n\) có dạng:

\[
d=p_1^{a_1}p_2^{a_2}\cdots p_k^{a_k}
\]

với:

\[
0\leq a_i\leq e_i.
\]

Mỗi số mũ \(a_i\) có \(e_i+1\) lựa chọn độc lập. Vì vậy số ước dương của \(n\) là:

\[
\boxed{
\tau(n)=(e_1+1)(e_2+1)\cdots(e_k+1).
}
\]

Ví dụ:

\[
360=2^3\cdot3^2\cdot5^1.
\]

Số ước dương là:

\[
\tau(360)=(3+1)(2+1)(1+1)=24.
\]

Không cần liệt kê cả 24 ước để biết số lượng.

### 6.1. Ví dụ liệt kê các ước

Với:

\[
12=2^2\cdot3,
\]

mỗi ước có dạng \(2^a3^b\), trong đó \(a\in\{0,1,2\}\), \(b\in\{0,1\}\).

Các ước là:

\[
1,2,3,4,6,12.
\]

Có:

\[
(2+1)(1+1)=6
\]

ước dương.

## 7. Ước chung lớn nhất và bội chung nhỏ nhất

Phân tích thừa số nguyên tố giúp tính nhanh hai đại lượng quan trọng: ước chung lớn nhất (GCD) và bội chung nhỏ nhất (LCM).

### 7.1. Quy tắc số mũ

Giả sử hai số nguyên dương có phân tích:

\[
a=\prod_i p_i^{\alpha_i},\qquad
b=\prod_i p_i^{\beta_i}.
\]

Khi đó:

\[
\boxed{
\gcd(a,b)=\prod_i p_i^{\min(\alpha_i,\beta_i)}
}
\]

và:

\[
\boxed{
\operatorname{lcm}(a,b)=\prod_i p_i^{\max(\alpha_i,\beta_i)}.
}
\]

Với số nguyên tố không xuất hiện trong một phân tích, ta xem số mũ tương ứng bằng 0.

GCD lấy số mũ nhỏ hơn vì một ước chung không thể chứa nhiều thừa số nguyên tố hơn số có ít thừa số đó. LCM lấy số mũ lớn hơn để là bội của cả hai số.

### 7.2. Ví dụ

Cho:

\[
360=2^3\cdot3^2\cdot5
\]

và:

\[
840=2^3\cdot3\cdot5\cdot7.
\]

Ước chung lớn nhất:

\[
\begin{aligned}
\gcd(360,840)
&=2^3\cdot3^1\cdot5^1\\
&=120.
\end{aligned}
\]

Bội chung nhỏ nhất:

\[
\begin{aligned}
\operatorname{lcm}(360,840)
&=2^3\cdot3^2\cdot5\cdot7\\
&=2520.
\end{aligned}
\]

Ta có thể kiểm tra bằng hệ thức:

\[
\boxed{
\gcd(a,b)\cdot\operatorname{lcm}(a,b)=ab
}
\]

với \(a,b\) là số nguyên dương. Trong ví dụ:

\[
120\cdot2520=360\cdot840.
\]

### 7.3. Quan hệ chia hết qua số mũ

Cho:

\[
a=\prod_i p_i^{\alpha_i},\qquad
b=\prod_i p_i^{\beta_i}.
\]

Khi đó:

\[
\boxed{
a\mid b
\iff
\alpha_i\leq\beta_i\text{ với mọi }i.
}
\]

Ví dụ:

\[
12=2^2\cdot3,\qquad
60=2^2\cdot3\cdot5.
\]

Các số mũ của 12 không vượt quá số mũ tương ứng trong 60, nên \(12\mid60\).

Ngược lại, \(18=2\cdot3^2\) không chia hết 60 vì số mũ của 3 trong 18 là 2, lớn hơn số mũ 1 của 3 trong 60.

## 8. Chia hết và đồng dư

Số nguyên tố liên hệ trực tiếp với phép đồng dư. Với số nguyên \(a,b\) và số nguyên dương \(m\), ta viết:

\[
a\equiv b\pmod m
\]

nếu \(m\mid(a-b)\).

Điều này có nghĩa \(a\) và \(b\) có cùng số dư khi chia cho \(m\).

Đặc biệt:

\[
n\equiv0\pmod p
\iff p\mid n.
\]

Vì vậy, kiểm tra một số có chia hết cho \(p\) hay không chính là kiểm tra số dư của nó theo modulo \(p\).

### 8.1. Dấu hiệu chia hết cho 3 và 9

Trong hệ thập phân, viết:

\[
n=a_0+10a_1+10^2a_2+\cdots+10^ka_k.
\]

Vì:

\[
10\equiv1\pmod9
\]

và:

\[
10\equiv1\pmod3,
\]

nên:

\[
n\equiv a_0+a_1+\cdots+a_k\pmod9
\]

và tương tự modulo 3.

Do đó, một số chia hết cho 3 (hoặc 9) khi và chỉ khi tổng các chữ số của nó chia hết cho 3 (hoặc 9).

Ví dụ, \(7560\) có tổng chữ số:

\[
7+5+6+0=18.
\]

Vì 18 chia hết cho 9, nên 7560 chia hết cho 9.

### 8.2. Dấu hiệu chia hết cho 11

Ta có:

\[
10\equiv-1\pmod{11}.
\]

Vì vậy, các lũy thừa của 10 luân phiên đồng dư với 1 và \(-1\). Một số chia hết cho 11 nếu hiệu giữa tổng các chữ số ở vị trí xen kẽ chia hết cho 11.

Ví dụ, với 121:

\[
1-2+1=0.
\]

Do đó \(121\equiv0\pmod{11}\), hay \(11\mid121\).

Các dấu hiệu chia hết là ứng dụng của đồng dư, giúp phát hiện một số nguyên tố nhỏ có phải là ước của một số lớn hay không.

## 9. Kiểm tra tính nguyên tố

Một bài toán thường gặp là xác định một số nguyên dương \(n>1\) có phải số nguyên tố hay không.

### 9.1. Phép chia thử

Theo kết quả ở phần 5, chỉ cần kiểm tra các số nguyên tố \(p\leq\sqrt n\).

- Nếu có một \(p\) chia hết \(n\), thì \(n\) là hợp số.
- Nếu không có số nguyên tố nào trong phạm vi đó chia hết \(n\), thì \(n\) là số nguyên tố.

Ví dụ, kiểm tra 97:

\[
\sqrt{97}\approx9.85.
\]

Chỉ cần thử các số nguyên tố 2, 3, 5 và 7:

- 97 không chia hết cho 2.
- Tổng chữ số là 16, nên không chia hết cho 3.
- Chữ số cuối không phải 0 hoặc 5, nên không chia hết cho 5.
- \(97=7\cdot13+6\), nên không chia hết cho 7.

Vì không có ước nguyên tố nào không vượt quá căn bậc hai, 97 là số nguyên tố.

### 9.2. Độ phức tạp của phép chia thử

Nếu thử mọi số nguyên từ 2 đến \(\lfloor\sqrt n\rfloor\), số phép thử là \(O(\sqrt n)\). Nếu chỉ thử các số nguyên tố, số ứng viên ít hơn, nhưng cận đơn giản \(O(\sqrt n)\) vẫn mô tả được mức tăng trưởng cơ bản.

Phép chia thử phù hợp với số nhỏ và vừa. Với số nguyên rất lớn, số phép thử có thể quá nhiều; khi đó cần các thuật toán kiểm tra nguyên tố chuyên dụng.

### 9.3. Phân biệt kiểm tra nguyên tố và phân tích thừa số

Hai bài toán có liên quan nhưng không giống nhau:

- **Kiểm tra nguyên tố:** chỉ cần trả lời \(n\) là nguyên tố hay hợp số.
- **Phân tích thừa số:** cần tìm toàn bộ các thừa số nguyên tố và số mũ của chúng.

Biết một số là hợp số không đồng nghĩa đã biết cách phân tích nó. Một thuật toán có thể xác định hợp số mà chưa trả về các thừa số.

## 10. Sàng Eratosthenes

Nếu cần liệt kê tất cả số nguyên tố không vượt quá \(N\), sàng Eratosthenes hiệu quả hơn việc kiểm tra từng số bằng phép chia thử.

### 10.1. Ý tưởng

1. Viết danh sách các số từ 2 đến \(N\).
2. Chọn số nhỏ nhất chưa bị đánh dấu, bắt đầu với 2. Số đó là nguyên tố.
3. Đánh dấu các bội lớn hơn hoặc bằng bình phương của số đang chọn là hợp số.
4. Chuyển sang số chưa bị đánh dấu tiếp theo.
5. Dừng khi số đang chọn lớn hơn \(\sqrt N\).
6. Các số chưa bị đánh dấu là số nguyên tố.

Ta bắt đầu đánh dấu từ \(p^2\) vì các bội nhỏ hơn \(p^2\) đã có một ước nguyên tố nhỏ hơn \(p\) và được đánh dấu ở bước trước.

### 10.2. Ví dụ với \(N=30\)

Bắt đầu với các số từ 2 đến 30.

- Chọn 2, đánh dấu 4, 6, 8, ..., 30.
- Chọn số chưa đánh dấu tiếp theo là 3, đánh dấu 9, 12, 15, ..., 30.
- Số chưa đánh dấu tiếp theo là 5, đánh dấu 25 và các bội còn lại không vượt quá 30.
- Vì \(7>\sqrt{30}\), có thể dừng.

Các số nguyên tố còn lại là:

\[
\boxed{2,3,5,7,11,13,17,19,23,29.}
\]

### 10.3. Mã giả sàng

~~~text
sieve(N):
    isPrime[0..N] = true
    isPrime[0] = false
    isPrime[1] = false

    p = 2
    while p * p <= N:
        if isPrime[p]:
            multiple = p * p
            while multiple <= N:
                isPrime[multiple] = false
                multiple = multiple + p
        p = p + 1

    return all i where isPrime[i] is true
~~~

Sàng Eratosthenes có thời gian chạy:

\[
O(N\log\log N)
\]

và cần bộ nhớ:

\[
O(N).
\]

Nó phù hợp khi cần tạo bảng số nguyên tố trong một giới hạn đã biết hoặc trả lời nhiều truy vấn nguyên tố trong cùng phạm vi.

## 11. Ứng dụng trong khoa học máy tính

### 11.1. Mật mã khóa công khai

Một số hệ mật mã khóa công khai, điển hình là RSA, sử dụng hai số nguyên tố lớn \(p,q\) để tạo tích:

\[
n=pq.
\]

Tích \(n\) được công khai trong khóa, trong khi các thừa số nguyên tố được giữ bí mật. Với tham số được lựa chọn đúng, việc phân tích một số bán nguyên tố đủ lớn thành hai thừa số nguyên tố là bài toán tính toán khó đối với các máy tính cổ điển hiện nay.

Phân tích thừa số nguyên tố vì vậy có vai trò trong thiết kế và đánh giá hệ mật mã. Việc chọn số nguyên tố, tạo khóa và triển khai mật mã cần các thuật toán cùng quy trình bảo mật chuyên dụng; chỉ chọn hai số nguyên tố bất kỳ không tự động tạo ra một hệ thống an toàn.

### 11.2. Tính GCD và rút gọn phân số

Phân tích thừa số hoặc thuật toán Euclid có thể tìm ước chung lớn nhất để rút gọn phân số.

Ví dụ:

\[
\frac{84}{126}.
\]

Ta có:

\[
84=2^2\cdot3\cdot7,\qquad
126=2\cdot3^2\cdot7.
\]

Do đó:

\[
\gcd(84,126)=2\cdot3\cdot7=42.
\]

Chia cả tử và mẫu cho 42:

\[
\frac{84}{126}=\frac{2}{3}.
\]

Trong chương trình, thuật toán Euclid thường hiệu quả hơn việc phân tích đầy đủ cả hai số khi mục tiêu chỉ là tìm GCD.

### 11.3. Chu kỳ và lịch lặp

Bội chung nhỏ nhất giúp xác định thời điểm các chu kỳ cùng lặp lại.

Ví dụ, hai tác vụ chạy lần lượt mỗi 12 giây và 18 giây. Thời điểm sớm nhất chúng cùng chạy lại là:

\[
\operatorname{lcm}(12,18)=36\text{ giây}.
\]

Phân tích thừa số:

\[
12=2^2\cdot3,\qquad18=2\cdot3^2.
\]

Lấy số mũ lớn nhất:

\[
\operatorname{lcm}(12,18)=2^2\cdot3^2=36.
\]

Đây là một ứng dụng trực tiếp của phân tích thừa số nguyên tố trong lập lịch và đồng bộ chu kỳ.

### 11.4. Xử lý số nguyên lớn

Các thư viện số học thường cần:

- Kiểm tra nguyên tố khi tạo tham số mật mã.
- Phân tích hoặc kiểm tra các thừa số của số nguyên.
- Tính GCD để rút gọn và kiểm tra tính nguyên tố cùng nhau.
- Tính modulo để xử lý các phép toán trên số lớn.

Phân tích thừa số giúp hiểu cấu trúc của một số nguyên và hỗ trợ lựa chọn thuật toán phù hợp. Tuy nhiên, đối với số rất lớn, cần phân biệt bài toán toán học với chi phí tính toán của thuật toán thực tế.

## 12. Những nhầm lẫn thường gặp

**Cho rằng 1 là số nguyên tố.** Số nguyên tố phải có đúng hai ước dương; 1 chỉ có một ước dương.

**Cho rằng mọi số lẻ đều là số nguyên tố.** 9, 15 và 21 là số lẻ nhưng là hợp số.

**Cho rằng 2 không phải số nguyên tố vì là số chẵn.** 2 có đúng hai ước dương là 1 và 2, nên là số nguyên tố chẵn duy nhất.

**Dừng chia thử trước căn bậc hai.** Nếu chưa kiểm tra hết các số nguyên tố không vượt quá \(\sqrt n\), chưa thể kết luận \(n\) là nguyên tố bằng phép chia thử.

**Quên chia lặp lại một thừa số.** Ví dụ \(72=2^3\cdot3^2\); chỉ chia một lần cho 2 và một lần cho 3 sẽ không thu được phân tích đầy đủ.

**Nhầm kiểm tra nguyên tố với phân tích thừa số.** Biết \(n\) là hợp số chưa đủ để biết các thừa số nguyên tố của nó.

**Cho rằng thứ tự thừa số làm thay đổi phân tích.** \(2\cdot3\cdot5\) và \(5\cdot2\cdot3\) là cùng một phân tích nếu không xét thứ tự.

**Dùng GCD và LCM sai số mũ.** GCD lấy số mũ nhỏ nhất; LCM lấy số mũ lớn nhất của từng số nguyên tố.

**Cho rằng số \(p_1p_2\cdots p_k+1\) trong chứng minh Euclid luôn là số nguyên tố.** Số đó chỉ cần có một ước nguyên tố mới; bản thân nó có thể là hợp số.

## 13. Bài tập tự kiểm tra

**Bài 1 — Phân loại.** Trong các số \(1,2,9,17,21,29\), số nào là nguyên tố, số nào là hợp số, số nào không thuộc hai loại?

**Bài 2 — Ước nguyên tố.** Giải thích vì sao mọi số nguyên \(n>1\) đều có ít nhất một ước nguyên tố.

**Bài 3 — Bổ đề Euclid.** Có thể kết luận \(7\mid a\) từ \(7\mid7\cdot6a\) không? Hãy nêu một phản ví dụ. Sau đó, nếu \(5\mid6a\), hãy dùng bổ đề Euclid kết luận gì về \(a\).

**Bài 4 — Phân tích thừa số.** Phân tích các số sau thành tích lũy thừa của số nguyên tố:

\[
180,\qquad 504,\qquad 1001.
\]

**Bài 5 — Số lượng ước.** Tính số ước dương của \(360\), biết:

\[
360=2^3\cdot3^2\cdot5.
\]

**Bài 6 — GCD và LCM.** Tính \(\gcd(84,126)\) và \(\operatorname{lcm}(84,126)\) bằng phân tích thừa số nguyên tố.

**Bài 7 — Chia hết.** Cho \(a=2^2\cdot3\cdot5\) và \(b=2^3\cdot3^2\cdot5\cdot7\). Xác định \(a\mid b\) hay không và giải thích bằng số mũ.

**Bài 8 — Kiểm tra nguyên tố.** Dùng phép chia thử để xác định 101 có phải số nguyên tố không. Chỉ ra phạm vi số nguyên tố cần kiểm tra.

**Bài 9 — Đồng dư.** Dùng tổng chữ số hoặc đồng dư để xác định 873 có chia hết cho 3 và 9 không.

**Bài 10 — Sàng Eratosthenes.** Liệt kê các số nguyên tố không vượt quá 30 và mô tả những bội bị đánh dấu trong từng lượt của sàng.

**Bài 11 — Chứng minh Euclid.** Trình bày ý tưởng chứng minh có vô hạn số nguyên tố và giải thích vì sao số \(N=p_1p_2\cdots p_k+1\) không nhất thiết là nguyên tố.

**Bài 12 — Ứng dụng chu kỳ.** Hai tác vụ lặp lại sau mỗi 20 phút và 30 phút. Sau bao lâu chúng cùng lặp lại lần đầu kể từ thời điểm bắt đầu?

**Đáp án gợi ý:**

1. 1 không phải nguyên tố cũng không phải hợp số; 2, 17 và 29 là nguyên tố; 9 và 21 là hợp số.
2. Chọn ước dương nhỏ nhất lớn hơn 1 của \(n\). Nếu ước này là hợp số, nó có ước nhỏ hơn nhưng lớn hơn 1 cũng chia \(n\), mâu thuẫn. Do đó ước được chọn là nguyên tố.
3. Không thể kết luận \(7\mid a\): chọn \(a=1\), khi đó \(7\mid7\cdot6\) nhưng \(7\nmid1\). Với \(5\mid6a\), vì \(5\nmid6\), bổ đề Euclid buộc \(5\mid a\).
4. \(180=2^2\cdot3^2\cdot5\); \(504=2^3\cdot3^2\cdot7\); \(1001=7\cdot11\cdot13\).
5. \(\tau(360)=(3+1)(2+1)(1+1)=24\).
6. \(84=2^2\cdot3\cdot7\), \(126=2\cdot3^2\cdot7\). GCD \(=2\cdot3\cdot7=42\); LCM \(=2^2\cdot3^2\cdot7=252\).
7. Có. Mỗi số mũ trong phân tích của \(a\) không vượt quá số mũ tương ứng của \(b\), nên \(a\mid b\).
8. \(\sqrt{101}\approx10.05\). Chỉ cần thử 2, 3, 5 và 7. Không số nào chia hết 101, nên 101 là số nguyên tố.
9. Tổng chữ số \(8+7+3=18\), chia hết cho 9 và 3. Do đó 873 chia hết cho cả 3 và 9.
10. Các số nguyên tố là \(2,3,5,7,11,13,17,19,23,29\). Chọn lần lượt 2, 3 và 5 để đánh dấu bội bắt đầu từ bình phương; sau đó không còn số nguyên tố cần xét vì \(7>\sqrt{30}\).
11. Giả sử có danh sách hữu hạn các số nguyên tố rồi cộng 1 vào tích của chúng. Một ước nguyên tố của số mới không thể là bất kỳ số nào trong danh sách vì chia cho mỗi số trong danh sách đều dư 1. Vì vậy danh sách không đầy đủ. Số mới có thể hợp số, nhưng vẫn có ước nguyên tố mới.
12. \(\operatorname{lcm}(20,30)=60\) phút, tức 1 giờ.

## 14. Kết luận học tập

Số nguyên tố là số nguyên dương lớn hơn 1 có đúng hai ước dương; hợp số là số nguyên dương lớn hơn 1 có thêm ước khác 1 và chính nó; số 1 không thuộc hai loại. Bổ đề Euclid giải thích cách số nguyên tố chia một tích và là nền tảng để chứng minh tính duy nhất của phân tích thừa số.

Định lý cơ bản của số học bảo đảm mọi số nguyên dương lớn hơn 1 có một phân tích duy nhất thành tích các lũy thừa nguyên tố. Từ phân tích đó, ta tính được số lượng ước, GCD, LCM và kiểm tra quan hệ chia hết. Phép chia thử và sàng Eratosthenes cung cấp các cách cơ bản để kiểm tra hoặc liệt kê số nguyên tố.

Trong khoa học máy tính, các kiến thức này hỗ trợ số học modulo, xử lý số nguyên lớn, mật mã, rút gọn phân số và đồng bộ chu kỳ. Khi giải bài toán, hãy xác định rõ miền số đang xét, dùng định nghĩa chia hết, kiểm tra đủ các ước nguyên tố cần thiết và trình bày phân tích theo dạng chuẩn với số mũ.
