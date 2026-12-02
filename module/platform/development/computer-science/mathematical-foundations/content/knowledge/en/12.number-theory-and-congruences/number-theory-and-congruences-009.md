# Phép cộng, trừ, nhân và lũy thừa theo modulo

Nếu chỉ cần biết phần dư của một biểu thức, ta thường không cần tính toàn bộ giá trị của biểu thức đó. Các quy tắc của đồng dư cho phép rút gọn sau từng phép cộng, trừ hoặc nhân. Với lũy thừa, kết hợp quy tắc này với biểu diễn nhị phân của số mũ tạo ra một thuật toán nhanh ngay cả khi giá trị lũy thừa quá lớn để biểu diễn trực tiếp.

Bài học xây dựng các quy tắc từ định nghĩa chia hết, phân biệt phần dư chuẩn với toán tử `%` của ngôn ngữ lập trình, rồi dùng bất biến để giải thích tính đúng đắn của lũy thừa nhị phân theo modulo.

## 1. Đồng dư và phần dư chuẩn

Trong toàn bài, môđun \(m\) là số nguyên dương:

\[
m>0.
\]

Hai số nguyên \(a,b\) đồng dư theo môđun \(m\), ký hiệu:

\[
a\equiv b\pmod m,
\]

khi:

\[
m\mid(a-b).
\]

Điều này tương đương với việc chúng có cùng số dư chuẩn khi chia cho \(m\).

Ký hiệu:

\[
[a]_m=a\bmod m
\]

trong bài này chỉ số nguyên duy nhất thỏa:

\[
0\le[a]_m<m,
\qquad
[a]_m\equiv a\pmod m.
\]

Ví dụ:

\[
[17]_5=2,\qquad[-3]_5=2,\qquad[20]_5=0.
\]

Hai cách viết có vai trò khác nhau:

- \(17\equiv2\pmod5\) là một mệnh đề đúng về quan hệ đồng dư.
- \([17]_5=2\) là đẳng thức xác định phần dư chuẩn.

Số \(17\) không bằng số \(2\); chúng chỉ thuộc cùng một lớp đồng dư theo môđun 5.

## 2. Nguyên tắc thay bằng đại diện cùng lớp dư

Nếu:

\[
a\equiv a'\pmod m,
\qquad
b\equiv b'\pmod m,
\]

thì:

\[
a+b\equiv a'+b'\pmod m,
\]

\[
a-b\equiv a'-b'\pmod m,
\]

\[
ab\equiv a'b'\pmod m.
\]

Vì vậy, có thể thay từng toán hạng bằng phần dư của nó khi thực hiện cộng, trừ và nhân.

### Chứng minh bằng chia hết

Do \(m\mid(a-a')\) và \(m\mid(b-b')\), ta có:

\[
(a+b)-(a'+b')=(a-a')+(b-b'),
\]

\[
(a-b)-(a'-b')=(a-a')-(b-b'),
\]

đều chia hết cho \(m\).

Với tích:

\[
ab-a'b'=b(a-a')+a'(b-b').
\]

Hai hạng ở vế phải đều chia hết cho \(m\), nên hiệu hai tích cũng vậy.

Chứng minh này giải thích vì sao các phép toán không phụ thuộc vào việc chọn đại diện nào trong cùng lớp đồng dư. Rút gọn về phần dư chuẩn là một lựa chọn thuận tiện để giữ các số nhỏ.

## 3. Phép cộng theo modulo

Công thức cơ bản:

\[
\boxed{[a+b]_m=\big[[a]_m+[b]_m\big]_m}.
\]

Ví dụ:

\[
[17+8]_5=[2+3]_5=0.
\]

Nếu \(r=[a]_m\), \(s=[b]_m\), thì:

\[
0\le r+s\le2m-2.
\]

Do đó, sau khi cộng hai phần dư, chỉ cần trừ \(m\) một lần nếu tổng lớn hơn hoặc bằng \(m\):

\[
r\oplus s=
\begin{cases}
r+s,&r+s<m,\\
r+s-m,&r+s\ge m.
\end{cases}
\]

Đây là mô tả toán học. Khi lập trình bằng kiểu số nguyên cố định, vẫn cần bảo đảm phép cộng trung gian không bị tràn.

### Tổng nhiều số

Có thể rút gọn sau mỗi bước:

\[
[a_1+\cdots+a_n]_m
=\big[[\cdots[[a_1]_m+[a_2]_m]_m+\cdots]+[a_n]_m\big]_m.
\]

Ví dụ theo môđun 7:

\[
[100+200+300]_7=[2+4+6]_7=5.
\]

Ta cũng có thể cộng dồn:

```text
result = 0
for each value in values:
    result = normalize(result + normalize(value, m), m)
```

Bất biến là `result` đồng dư với tổng các giá trị đã xử lý và luôn nằm trong khoảng chuẩn.

## 4. Phép trừ theo modulo

Tương tự:

\[
\boxed{[a-b]_m=\big[[a]_m-[b]_m\big]_m}.
\]

Ví dụ:

\[
[17-8]_5=[2-3]_5=[-1]_5=4.
\]

Kết quả chuẩn phải không âm. Nếu \(r,s\in\{0,\ldots,m-1\}\), thì:

\[
-(m-1)\le r-s\le m-1.
\]

Vì thế chỉ cần cộng \(m\) một lần nếu hiệu âm:

\[
r\ominus s=
\begin{cases}
r-s,&r\ge s,\\
r-s+m,&r<s.
\end{cases}
\]

Ví dụ theo môđun 12, lùi từ vị trí 2 đi 5 bước:

\[
[2-5]_{12}=[-3]_{12}=9.
\]

### Phần tử đối

Phần tử đối của \(r\) theo phép cộng modulo là \([-r]_m\), vì:

\[
[r+[-r]_m]_m=0.
\]

Với \(0<r<m\), phần tử đối là \(m-r\); với \(r=0\), phần tử đối là 0.

Cộng theo modulo có tính kết hợp, nhưng phép trừ vẫn không kết hợp. Theo môđun 5:

\[
[(4-2)-1]_5=1,
\qquad
[4-(2-1)]_5=3.
\]

Do đó, không được tùy ý đổi dấu ngoặc trong một biểu thức trừ.

## 5. Phép nhân theo modulo

Công thức:

\[
\boxed{[ab]_m=\big[[a]_m[b]_m\big]_m}.
\]

Ví dụ:

\[
[17\cdot8]_5=[2\cdot3]_5=1.
\]

Nếu cần tính một tích nhiều thừa số, có thể rút gọn sau từng phép nhân:

\[
[a_1\cdots a_n]_m.
\]

```text
result = normalize(1, m)
for each value in values:
    result = normalize(result * normalize(value, m), m)
```

Bất biến là `result` đồng dư với tích các thừa số đã xử lý. Giá trị khởi tạo là phần dư của 1, tương ứng tích rỗng.

### Cộng, nhân và phân phối

Các quy tắc đại số sau vẫn hợp lệ theo modulo:

\[
[a+b]_m=[b+a]_m,
\qquad
[ab]_m=[ba]_m,
\]

\[
[(a+b)+c]_m=[a+(b+c)]_m,
\]

\[
[(ab)c]_m=[a(bc)]_m,
\]

\[
[a(b+c)]_m=[ab+ac]_m.
\]

Nhờ đó có thể biến đổi và tính các đa thức rồi rút gọn từng bước. Tuy nhiên, những quy tắc liên quan đến phép chia hoặc khử thừa số cần điều kiện bổ sung.

### Tích bằng 0 không buộc một thừa số bằng 0

Theo môđun 6:

\[
[2\cdot3]_6=0,
\]

nhưng cả 2 và 3 đều không đồng dư với 0 theo môđun 6. Vì thế không được mang nguyên xi mọi tính chất của phép nhân số nguyên sang các lớp dư.

## 6. Rút gọn sau mỗi phép toán và nguy cơ tràn số

Về toán học, nếu hai phần dư đều nhỏ hơn \(m\), tích của chúng nhỏ hơn \(m^2\). Nhưng với kiểu số nguyên cố định, \(m^2\) vẫn có thể rất lớn.

Ví dụ một biểu thức kiểu `long`:

```java
long result = (a * b) % m;
```

thực hiện phép nhân **trước** khi lấy dư. Nếu phép nhân tràn, kết quả `% m` sau đó không tự khôi phục được tích toán học.

Rút gọn đầu vào trước khi nhân giúp giảm độ lớn, nhưng không bảo đảm an toàn cho mọi môđun có kiểu `long`.

Nếu `a`, `b`, `m` là các số `int`, \(m>0\), và \(0\le a,b<m\), có thể nâng kiểu trước phép nhân:

```java
long result = ((long) a * b) % m;
```

Tích hai phần dư `int` không âm nằm trong miền `long`. Vị trí ép kiểu quan trọng: `(long) (a * b)` ép kiểu sau khi phép nhân `int` đã xảy ra, nên không giải quyết được tràn ở bước đó.

Đối với số lớn hoặc môđun gần giới hạn `long`, có thể dùng số nguyên lớn hoặc một thuật toán nhân modulo phù hợp. Các ví dụ Java hoàn chỉnh ở phần sau dùng `BigInteger` để giữ đúng số học nguyên.

## 7. Lũy thừa theo modulo

Với số mũ nguyên không âm \(e\):

\[
\boxed{[a^e]_m=\big[([a]_m)^e\big]_m}.
\]

Nếu \(a\equiv b\pmod m\), thì:

\[
a^e\equiv b^e\pmod m.
\]

Có thể chứng minh bằng quy nạp theo \(e\):

- Với \(e=0\), cả hai lũy thừa được hiểu là tích rỗng bằng 1.
- Nếu phát biểu đúng ở \(e\), nhân hai vế đồng dư tương ứng với \(a\equiv b\) để được trường hợp \(e+1\).

Ví dụ:

\[
[17^4]_5=[2^4]_5=[16]_5=1.
\]

### Số mũ bằng 0

Trong phép lũy thừa đại số dùng cho thuật toán này, \(a^0=1\), kể cả khi \(a=0\), theo quy ước tích rỗng. Vì vậy kết quả của hàm với số mũ 0 là:

\[
[1]_m.
\]

Khi \(m=1\), giá trị đó là 0. Hàm phải khởi tạo `result` bằng `1 mod m` để bao quát trường hợp này.

### Không rút gọn tùy ý số mũ theo cùng môđun

Từ các công thức trên, chỉ có thể rút gọn **cơ số** theo \(m\). Không có quy tắc chung:

\[
[a^e]_m=[a^{[e]_m}]_m.
\]

Phản ví dụ:

\[
[2^5]_5=2,
\qquad
[2^{[5]_5}]_5=[2^0]_5=1.
\]

Các định lý cho phép rút gọn số mũ có giả thiết và chu kỳ riêng; không thể suy ra bằng cách áp dụng quy tắc rút gọn cơ số cho số mũ.

## 8. Lũy thừa nhị phân: bình phương liên tiếp

Tính \(a^e\) bằng \(e\) lần nhân có thể quá chậm. Dùng hai đẳng thức:

\[
a^{2k}=(a^2)^k,
\]

\[
a^{2k+1}=a(a^2)^k,
\]

ta có thể giảm số mũ khoảng một nửa ở mỗi bước.

Mã giả:

```text
function modPow(a, e, m):
    require e >= 0
    require m > 0

    result = normalize(1, m)
    base = normalize(a, m)

    while e > 0:
        if e is odd:
            result = normalize(result * base, m)
        base = normalize(base * base, m)
        e = floor(e / 2)

    return result
```

Đây là cách đọc số mũ từ bit thấp nhất lên bit cao nhất. Mỗi lần kiểm tra lẻ tương ứng kiểm tra một bit bằng 1; mỗi lần bình phương tạo cơ số cho bit kế tiếp.

### 8.1. Ví dụ: tính \(3^{13}\bmod17\)

Biểu diễn nhị phân:

\[
13=8+4+1=(1101)_2.
\]

Các bình phương liên tiếp:

\[
3^1\equiv3\pmod{17},
\]

\[
3^2\equiv9\pmod{17},
\]

\[
3^4\equiv9^2\equiv13\pmod{17},
\]

\[
3^8\equiv13^2\equiv16\pmod{17}.
\]

Chọn những lũy thừa tương ứng bit 1:

\[
3^{13}\equiv16\cdot13\cdot3\equiv12\pmod{17}.
\]

Theo vòng lặp, các trạng thái là:

| Thời điểm | `e` | `base` | `result` |
|---|---:|---:|---:|
| Khởi tạo | 13 | 3 | 1 |
| Sau bước 1 | 6 | 9 | 3 |
| Sau bước 2 | 3 | 13 | 3 |
| Sau bước 3 | 1 | 16 | 5 |
| Sau bước 4 | 0 | 1 | 12 |

Không cần tạo ra giá trị đầy đủ của \(3^{13}\) trong quá trình tính.

### 8.2. Chứng minh bằng bất biến

Gọi \(A,E\) là cơ số và số mũ ban đầu. Bất biến:

\[
\boxed{\texttt{result}\cdot\texttt{base}^{\texttt{e}}
\equiv A^E\pmod m}.
\]

- Lúc đầu, `result` đồng dư với 1 và `base` đồng dư với \(A\), nên bất biến đúng.
- Nếu \(e=2k\), giữ `result`, bình phương `base` và đổi số mũ thành \(k\) không thay đổi tích theo đồng dư.
- Nếu \(e=2k+1\), đưa một thừa số `base` vào `result`, rồi bình phương `base` và đổi số mũ thành \(k\), cũng không thay đổi tích.

Khi dừng, \(e=0\), nên bất biến cho:

\[
\texttt{result}\equiv A^E\pmod m.
\]

Vì `result` luôn được chuẩn hóa vào \([0,m)\), nó chính là phần dư cần tìm.

Vòng lặp kết thúc vì với \(e>0\), giá trị mới \(\lfloor e/2\rfloor\) nhỏ hơn \(e\).

### 8.3. Độ phức tạp

Với \(e>0\), số vòng lặp bằng số bit của \(e\), tức:

\[
\lfloor\log_2e\rfloor+1.
\]

Mỗi vòng có một phép bình phương modulo và nhiều nhất một phép nhân bổ sung. Vì vậy số phép nhân modulo là \(O(\log e)\), thay cho \(O(e)\) của cách nhân tuần tự.

Đánh giá này đếm các phép toán số học. Với số nguyên lớn, chi phí mỗi phép nhân và lấy dư phụ thuộc độ dài bit của môđun và cách thư viện triển khai. Các giá trị sau chuẩn hóa nhỏ hơn \(m\), thay vì tăng theo độ lớn của lũy thừa đầy đủ.

## 9. Ví dụ Java với `BigInteger`

Các hàm dưới đây dùng phần dư chuẩn, hỗ trợ đầu vào âm cho toán hạng và cơ số, yêu cầu môđun dương và số mũ không âm.

```java
import java.math.BigInteger;

public class ModularArithmetic {
    private static void requireModulus(BigInteger m) {
        if (m.signum() <= 0) {
            throw new IllegalArgumentException("modulus must be positive");
        }
    }

    public static BigInteger addMod(
            BigInteger a, BigInteger b, BigInteger m) {
        requireModulus(m);
        return a.mod(m).add(b.mod(m)).mod(m);
    }

    public static BigInteger subtractMod(
            BigInteger a, BigInteger b, BigInteger m) {
        requireModulus(m);
        return a.mod(m).subtract(b.mod(m)).mod(m);
    }

    public static BigInteger multiplyMod(
            BigInteger a, BigInteger b, BigInteger m) {
        requireModulus(m);
        return a.mod(m).multiply(b.mod(m)).mod(m);
    }

    public static BigInteger powerMod(
            BigInteger a, BigInteger e, BigInteger m) {
        requireModulus(m);
        if (e.signum() < 0) {
            throw new IllegalArgumentException("exponent must be nonnegative");
        }

        BigInteger result = BigInteger.ONE.mod(m);
        BigInteger base = a.mod(m);
        BigInteger exponent = e;

        while (exponent.signum() > 0) {
            if (exponent.testBit(0)) {
                result = result.multiply(base).mod(m);
            }
            base = base.multiply(base).mod(m);
            exponent = exponent.shiftRight(1);
        }
        return result;
    }
}
```

Các đối số được giả sử khác `null`. `BigInteger` không tràn theo miền giá trị cố định như `int` hoặc `long`; kết quả thực tế vẫn phụ thuộc bộ nhớ và thời gian tính toán sẵn có.

Một số kết quả để đối chiếu:

| Phép tính | Kết quả chuẩn |
|---|---:|
| \((17+8)\bmod5\) | 0 |
| \((17-8)\bmod5\) | 4 |
| \((17\cdot8)\bmod5\) | 1 |
| \(3^{13}\bmod17\) | 12 |
| \((-2)^3\bmod5\) | 2 |
| \(7^0\bmod13\) | 1 |
| \(7^0\bmod1\) | 0 |

Đoạn mã tự triển khai vòng lặp để làm rõ thuật toán. Khi sử dụng thư viện trong ứng dụng, có thể dùng trực tiếp phép lũy thừa modulo của thư viện và tuân thủ hợp đồng đầu vào của phép đó.

## 10. Số âm và toán tử `%` trong Java

Trong Java, phép chia số nguyên làm tròn thương về 0. Vì vậy, với số bị chia âm, `%` có thể trả về phần dư âm:

```java
-3 % 5                 // -3
Math.floorMod(-3, 5)   // 2
```

Với môđun dương, `Math.floorMod` cho phần dư chuẩn không âm. `BigInteger.mod(m)` cũng trả về phần dư chuẩn khi \(m>0\), còn `BigInteger.remainder(m)` có thể cho dư âm khi toán hạng âm.

Một công thức thường gặp trên số nguyên toán học là:

\[
[a]_m=((a\mathbin{\%}m)+m)\mathbin{\%}m,
\]

nếu `%` bên trong cho phần dư cùng dấu với số bị chia. Tuy nhiên, phép cộng trung gian có thể tràn khi dùng kiểu cố định với môđun lớn. Dùng hàm chuẩn hóa có hợp đồng rõ ràng thường giúp tránh lỗi này.

Đối với kiểm tra chia hết, dấu của phần dư không ảnh hưởng điều kiện `% m == 0` khi \(m\ne0\). Đối với chỉ số mảng hoặc kết quả chuẩn trong \([0,m)\), dấu lại có ảnh hưởng trực tiếp.

## 11. Không tự động chia hoặc khử thừa số

Các quy tắc cộng, trừ và nhân không cho phép chia hai vế đồng dư tùy ý.

Theo môđun 6:

\[
2\cdot1\equiv2\cdot4\pmod6,
\]

nhưng:

\[
1\not\equiv4\pmod6.
\]

Không thể khử 2 và giữ nguyên môđun 6 trong trường hợp này.

Nếu \(\gcd(c,m)=1\), có thể khử thừa số \(c\):

\[
cx\equiv cy\pmod m
\quad\Longrightarrow\quad x\equiv y\pmod m.
\]

Lý do là \(m\mid c(x-y)\) và \(c\) nguyên tố cùng nhau với \(m\), nên \(m\mid(x-y)\).

Tổng quát, nếu \(d=\gcd(c,m)\), việc khử cho kết luận theo môđun nhỏ hơn:

\[
cx\equiv cy\pmod m
\quad\Longrightarrow\quad
x\equiv y\pmod{m/d}.
\]

Trong phản ví dụ trên, khử 2 chỉ cho \(1\equiv4\pmod3\), điều này đúng.

Số mũ âm cũng không thuộc hợp đồng của thuật toán trong bài. Với \(m>1\), muốn định nghĩa \(a^{-1}\) theo modulo phải có nghịch đảo nhân, tương đương \(\gcd(a,m)=1\). Không thể đưa số mũ âm vào vòng lặp cho số mũ không âm rồi chấp nhận kết quả.

## 12. Ứng dụng: xử lý số thập phân dài bằng từng chữ số

Giả sử một số nguyên không âm được cho bằng dãy chữ số, dài đến mức không muốn dựng toàn bộ số trong bộ nhớ số học. Nếu tiền tố hiện tại biểu diễn số \(N\), thêm chữ số \(d\in\{0,\ldots,9\}\) tạo số:

\[
N'=10N+d.
\]

Do đó:

\[
[N']_m=[10[N]_m+d]_m.
\]

Mã giả:

```text
remainder = 0
for each digit d from left to right:
    remainder = normalize(10 * remainder + d, m)
```

Ví dụ tính \(251\bmod7\):

| Chữ số vừa đọc | Tiền tố | Phần dư |
|---:|---:|---:|
| 2 | 2 | 2 |
| 5 | 25 | \([10\cdot2+5]_7=4\) |
| 1 | 251 | \([10\cdot4+1]_7=6\) |

Bất biến: sau mỗi chữ số, biến `remainder` là phần dư của toàn bộ tiền tố đã đọc. Khi kết thúc, nó là phần dư của cả số.

Khi triển khai bằng kiểu số nguyên cố định, tích với 10 và phép cộng cũng cần đủ miền giá trị. Đầu vào có dấu hoặc ký tự không phải chữ số phải được xử lý theo quy tắc phân tích đầu vào riêng.

## 13. Ứng dụng: chỉ số tuần hoàn và biểu thức băm

### 13.1. Chỉ số tuần hoàn

Với cấu trúc có \(n>0\) vị trí đánh số \(0,\ldots,n-1\), từ vị trí \(i\) dịch \(k\) bước sẽ đến:

\[
j=[i+k]_n.
\]

Nếu \(k<0\), phần dư chuẩn tự xử lý việc đi lùi. Chẳng hạn trên 8 vị trí, từ 1 lùi 3 bước:

\[
[1-3]_8=6.
\]

Công thức cho chỉ số hợp lệ về mặt toán học; mã dùng `i + k` vẫn cần tránh tràn trước khi lấy dư.

### 13.2. Tính một biểu thức theo kiểu Horner

Với dãy mã số \(c_1,\ldots,c_n\), định nghĩa:

\[
h_0=0,\qquad h_i=[Bh_{i-1}+c_i]_m.
\]

Khi khai triển:

\[
h_n\equiv c_1B^{n-1}+c_2B^{n-2}+\cdots+c_n\pmod m.
\]

Các quy tắc cộng và nhân modulo cho phép tính biểu thức này bằng một lượt qua dãy, không cần tính riêng từng lũy thừa đầy đủ.

Đây là mô hình của nhiều phép băm đa thức. Cùng một phần dư không chứng minh hai dãy bằng nhau: chỉ có \(m\) kết quả chuẩn, nên các đầu vào khác nhau có thể trùng kết quả. Khả năng rút gọn chính xác giá trị của biểu thức không đồng nghĩa khả năng phân biệt hoàn toàn mọi đầu vào.

## 14. Những lỗi cần tránh

| Lỗi | Cách xử lý |
|---|---|
| Dùng môđun bằng 0 | Yêu cầu \(m>0\) cho phần dư chuẩn trong bài. |
| Để kết quả trừ hoặc đầu vào âm thành chỉ số âm | Chuẩn hóa về \([0,m)\). |
| Cho rằng `%` của mọi ngôn ngữ là modulo không âm | Kiểm tra quy tắc của ngôn ngữ và chọn phép chuẩn hóa phù hợp. |
| Tính tích lớn rồi mới lấy dư bằng kiểu nhỏ | Chọn kiểu đủ rộng hoặc số nguyên lớn trước khi nhân. |
| Khởi tạo lũy thừa bằng 1 mà không xét \(m=1\) | Dùng \([1]_m\). |
| Rút gọn số mũ bằng \(e\bmod m\) | Không có quy tắc đó nói chung. |
| Khử thừa số trong đồng dư như đẳng thức số nguyên | Kiểm tra điều kiện nguyên tố cùng nhau hoặc thay đổi môđun thích hợp. |
| Từ \((a+b)^k\) suy ra \(a^k+b^k\) theo mọi môđun | Các hạng hỗn hợp không tự biến mất; chẳng hạn theo môđun 5, \((1+1)^2=4\), còn \(1^2+1^2=2\). |
| Tính lũy thừa bằng số thực rồi lấy dư | Dùng phép toán số nguyên để tránh sai số làm tròn. |

## 15. Bài tập tự luyện có hướng dẫn

### Bài 1: Cộng và trừ

Tính \((123+456)\bmod11\) và \((123-456)\bmod11\).

**Hướng dẫn:** \([123]_{11}=2\), \([456]_{11}=5\). Tổng có phần dư 7; hiệu có phần dư \([-3]_{11}=8\).

### Bài 2: Nhân sau khi rút gọn

Tính \((1001\cdot1002)\bmod7\).

**Hướng dẫn:** \(1001\equiv0\pmod7\), \(1002\equiv1\pmod7\), nên tích có phần dư 0.

### Bài 3: Lũy thừa nhị phân

Tính \(5^{11}\bmod13\) bằng bình phương liên tiếp.

**Hướng dẫn:** \(5^2\equiv12\), \(5^4\equiv1\), \(5^8\equiv1\pmod{13}\). Vì \(11=8+2+1\):

\[
5^{11}\equiv1\cdot12\cdot5=60\equiv8\pmod{13}.
\]

### Bài 4: Số âm

Tìm phần dư chuẩn của \((-7)\cdot3-4\) theo môđun 6.

**Hướng dẫn:** Biểu thức bằng \(-25\). Vì \(-25=6(-5)+5\), phần dư là 5. Cũng có thể rút gọn \(-7\) thành 5 trước, rồi tính \([5\cdot3-4]_6=5\).

### Bài 5: Phản ví dụ cho rút gọn số mũ

So sánh \(3^4\bmod4\) với \(3^{(4\bmod4)}\bmod4\).

**Hướng dẫn:** Cả hai tình cờ bằng 1 trong ví dụ này. Một ví dụ khớp không chứng minh quy tắc tổng quát. Đổi sang \(2^4\bmod4=0\), trong khi \(2^0\bmod4=1\), sẽ bác bỏ quy tắc.

### Bài 6: Tìm lỗi khử

Từ \(4x\equiv4y\pmod{10}\), có luôn kết luận \(x\equiv y\pmod{10}\) không?

**Hướng dẫn:** Không. Chọn \(x=0,y=5\): hai tích đồng dư nhưng hai số không đồng dư theo môđun 10. Với \(\gcd(4,10)=2\), kết luận được \(x\equiv y\pmod5\).

### Bài 7: Kiểm tra trường hợp biên

Hàm lũy thừa theo modulo trong bài phải trả về gì cho \((a,e,m)=(0,0,7)\) và \((123,456,1)\)?

**Hướng dẫn:** Trường hợp thứ nhất trả về 1 theo quy ước tích rỗng của hàm. Trường hợp thứ hai trả về 0 vì mọi số nguyên có phần dư 0 theo môđun 1.

Các quy tắc đồng dư cho phép thay số lớn bằng đại diện nhỏ sau mỗi phép toán. Khi kết hợp với một thuật toán có bất biến rõ ràng và một kiểu dữ liệu giữ đúng số học nguyên, ta có thể tính những biểu thức rất lớn mà vẫn chứng minh được kết quả phần dư là chính xác.