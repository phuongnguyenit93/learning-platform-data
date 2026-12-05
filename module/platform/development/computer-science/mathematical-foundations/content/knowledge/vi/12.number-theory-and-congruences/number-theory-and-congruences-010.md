# Nghịch đảo modulo và điều kiện tồn tại

Trong **Computer Science Mathematical Foundations**, số học modulo giúp biểu diễn phép tính trên các giá trị tuần hoàn và miền số hữu hạn. Một thao tác quan trọng là **nghịch đảo modulo**: tìm một số khi nhân với số đã cho thì kết quả đồng dư với 1. Nghịch đảo modulo là cơ sở để thực hiện phép chia trong số học modulo, giải đồng dư tuyến tính và xây dựng một số thuật toán mật mã.

Không phải số nào cũng có nghịch đảo modulo. Điều kiện quyết định là ước chung lớn nhất: một số \(a\) có nghịch đảo modulo \(n\) khi và chỉ khi \(\gcd(a,n)=1\). Bài học giải thích định nghĩa và chứng minh điều kiện này, trình bày cách tính bằng thuật toán Euclid mở rộng, rồi mở rộng sang phương trình đồng dư tuyến tính \(ax\equiv b\pmod n\).

## 1. Nhắc lại đồng dư modulo

Với số nguyên \(a,b\) và số nguyên dương \(n\geq2\), ta nói \(a\) **đồng dư với** \(b\) theo modulo \(n\), ký hiệu:

\[
a\equiv b\pmod n,
\]

nếu \(n\) chia hết hiệu \(a-b\), tức là:

\[
n\mid(a-b).
\]

Ví dụ:

\[
17\equiv 5\pmod{12}
\]

vì \(17-5=12\) chia hết cho 12.

Hai số đồng dư modulo \(n\) có cùng số dư khi chia cho \(n\). Vì vậy, trong phép tính modulo 7, ta có thể thay 17 bằng 3 vì \(17\equiv3\pmod7\).

Các phép cộng và nhân bảo toàn đồng dư:

\[
a\equiv b\pmod n,\quad c\equiv d\pmod n
\]

thì:

\[
a+c\equiv b+d\pmod n,
\]

\[
ac\equiv bd\pmod n.
\]

Do đó, ta có thể rút gọn các số về phần dư trước khi tính để giữ các giá trị nhỏ.

## 2. Định nghĩa nghịch đảo modulo

Một số nguyên \(x\) được gọi là **nghịch đảo modulo \(n\)** của \(a\) nếu:

\[
ax\equiv1\pmod n.
\]

Khi tồn tại, nghịch đảo thường được ký hiệu \(a^{-1}\pmod n\). Ký hiệu này biểu thị một lớp đồng dư modulo \(n\), không nhất thiết là một số nguyên duy nhất. Ta thường chọn đại diện chuẩn trong khoảng \(0\) đến \(n-1\).

Ví dụ, tìm nghịch đảo của 3 modulo 7. Ta cần một số \(x\) sao cho:

\[
3x\equiv1\pmod7.
\]

Thử \(x=5\):

\[
3\cdot5=15\equiv1\pmod7.
\]

Vì vậy:

\[
3^{-1}\equiv5\pmod7.
\]

Ta có thể kiểm tra bằng phép nhân: \(15=2\cdot7+1\).

### Nghịch đảo modulo không phải phép nghịch đảo thông thường

Trong số thực, nghịch đảo của \(a\ne0\) là \(1/a\). Trong modulo \(n\), ta cần một số nguyên \(x\) sao cho tích \(ax\) có phần dư 1 khi chia cho \(n\). Vì vậy không thể lấy \(1/a\) rồi coi nó tự động là nghịch đảo modulo.

Ví dụ, nghịch đảo của 3 modulo 7 là 5, vì \(3\cdot5\equiv1\pmod7\). Kết quả được xác định bởi quan hệ đồng dư, không phải phép chia số thực.

## 3. Điều kiện tồn tại: nguyên tố cùng nhau

**Định lý.** Với \(n\geq2\), số nguyên \(a\) có nghịch đảo modulo \(n\) khi và chỉ khi:

\[
\gcd(a,n)=1.
\]

Hai số có ước chung lớn nhất bằng 1 được gọi là **nguyên tố cùng nhau** (coprime).

### Chiều cần: có nghịch đảo thì gcd bằng 1

Giả sử \(x\) là nghịch đảo của \(a\) modulo \(n\). Theo định nghĩa:

\[
ax\equiv1\pmod n.
\]

Do đó tồn tại số nguyên \(k\) sao cho:

\[
ax-kn=1.
\]

Mọi ước chung của \(a\) và \(n\) đều phải chia vế trái \(ax-kn\), nên phải chia 1. Vì vậy ước chung lớn nhất chỉ có thể là 1:

\[
\gcd(a,n)=1.
\]

### Chiều đủ: gcd bằng 1 thì có nghịch đảo

Giả sử:

\[
\gcd(a,n)=1.
\]

Theo **đẳng thức Bézout**, tồn tại hai số nguyên \(u,v\) sao cho:

\[
au+nv=1.
\]

Lấy hai vế theo modulo \(n\), thành phần \(nv\) đồng dư với 0, nên:

\[
au\equiv1\pmod n.
\]

Vậy \(u\) là nghịch đảo modulo \(n\) của \(a\). Điều kiện đủ được chứng minh.

Kết hợp hai chiều, ta có kết luận: nghịch đảo modulo tồn tại chính xác khi \(a\) và \(n\) nguyên tố cùng nhau.

### Ví dụ có và không có nghịch đảo

- \(a=8,n=15\): \(\gcd(8,15)=1\), nên 8 có nghịch đảo modulo 15.
- \(a=6,n=15\): \(\gcd(6,15)=3\), nên 6 không có nghịch đảo modulo 15.
- \(a=0,n=7\): \(\gcd(0,7)=7\), nên 0 không có nghịch đảo modulo 7.

Sơ đồ quyết định:

```mermaid
flowchart TD
    A["Cho a và n, n >= 2"] --> B["Tính d = gcd(a, n)"]
    B --> C{"d = 1?"}
    C -->|Có| D["Nghịch đảo tồn tại"]
    C -->|Không| E["Không có nghịch đảo modulo n"]
    D --> F["Dùng Euclid mở rộng để tìm hệ số"]
```

## 4. Nghịch đảo là duy nhất theo modulo

Nếu \(a\) có nghịch đảo modulo \(n\), thì nghịch đảo đó duy nhất theo modulo \(n\).

Giả sử \(u\) và \(v\) đều là nghịch đảo:

\[
au\equiv1\pmod n,\qquad av\equiv1\pmod n.
\]

Nhân đồng dư thứ nhất với \(v\), ta được:

\[
auv\equiv v\pmod n.
\]

Vì \(av\equiv1\pmod n\), vế trái đồng dư với \(u\), nên:

\[
u\equiv v\pmod n.
\]

Như vậy, có thể có nhiều số nguyên đại diện cho nghịch đảo, nhưng tất cả đều thuộc cùng một lớp đồng dư. Trong khoảng \(0,\ldots,n-1\), có đúng một đại diện.

Ví dụ, 5, 12, 19 đều là nghịch đảo của 3 modulo 7 vì chúng đồng dư với nhau modulo 7. Đại diện chuẩn là 5.

## 5. Tìm nghịch đảo bằng thử các phần dư

Với modulo nhỏ, có thể thử lần lượt các số \(x=0,1,\ldots,n-1\) và kiểm tra:

\[
ax\bmod n=1.
\]

Ví dụ, tìm nghịch đảo của 8 modulo 15:

| \(x\) | \(8x\) | Phần dư modulo 15 |
|---:|---:|---:|
| 1 | 8 | 8 |
| 2 | 16 | 1 |

Ta tìm được:

\[
8^{-1}\equiv2\pmod{15}.
\]

Cách thử trực tiếp dễ hiểu nhưng có thể tốn đến \(O(n)\) phép thử. Với modulo lớn, thuật toán Euclid mở rộng hiệu quả hơn nhiều.

## 6. Thuật toán Euclid mở rộng

Thuật toán Euclid tính ước chung lớn nhất bằng các phép chia có dư:

\[
a=bq+r,\qquad 0\leq r<b.
\]

Lặp lại trên cặp \((b,r)\) cho đến khi số dư bằng 0. Thuật toán **Euclid mở rộng** còn tìm các hệ số \(u,v\) sao cho:

\[
au+nv=\gcd(a,n).
\]

Nếu gcd bằng 1, hệ số \(u\) chính là nghịch đảo của \(a\) modulo \(n\).

### Ví dụ: tìm nghịch đảo của 17 modulo 43

Thực hiện các phép chia:

\[
43=2\cdot17+9,
\]

\[
17=1\cdot9+8,
\]

\[
9=1\cdot8+1.
\]

Số dư cuối cùng khác 0 là 1, nên \(\gcd(17,43)=1\). Ta thế ngược:

\[
1=9-8,
\]

\[
8=17-9,
\]

suy ra:

\[
1=9-(17-9)=2\cdot9-17.
\]

Thay \(9=43-2\cdot17\):

\[
1=2(43-2\cdot17)-17
=2\cdot43-5\cdot17.
\]

Do đó:

\[
(-5)\cdot17\equiv1\pmod{43}.
\]

Vì \(-5\equiv38\pmod{43}\), nghịch đảo chuẩn là:

\[
17^{-1}\equiv38\pmod{43}.
\]

Kiểm tra:

\[
17\cdot38=646=15\cdot43+1.
\]

### Ví dụ ngắn hơn: nghịch đảo của 7 modulo 50

Ta có:

\[
50=7\cdot7+1,
\]

nên:

\[
1=50-7\cdot7.
\]

Lấy modulo 50:

\[
-7\cdot7\equiv1\pmod{50}.
\]

Vì \(-7\equiv43\pmod{50}\), ta được:

\[
7^{-1}\equiv43\pmod{50}.
\]

## 7. Vì sao Euclid mở rộng hiệu quả?

Thuật toán Euclid làm giảm nhanh kích thước của các số qua từng phép chia có dư. Số bước tăng theo logarithm của các đầu vào; độ phức tạp bit chính xác còn phụ thuộc vào chi phí của phép toán số nguyên lớn.

So với thử từng phần dư, Euclid mở rộng thường hiệu quả hơn rõ rệt khi modulo có hàng trăm hoặc hàng nghìn bit. Đây là lý do nó được dùng trong các thư viện số học và thuật toán mật mã.

Điều quan trọng là thuật toán trả về cả gcd lẫn hệ số Bézout. Nếu gcd khác 1, ta biết ngay nghịch đảo không tồn tại; không cần tiếp tục tìm một phần tử nghịch đảo giả định.

## 8. Tính nghịch đảo bằng lũy thừa modulo

Ngoài Euclid mở rộng, định lý Euler cho một cách biểu diễn nghịch đảo. Nếu:

\[
\gcd(a,n)=1,
\]

thì:

\[
a^{\varphi(n)}\equiv1\pmod n,
\]

trong đó \(\varphi(n)\) là hàm phi Euler, đếm số phần dư từ 1 đến \(n\) nguyên tố cùng nhau với \(n\).

Từ đó:

\[
a\cdot a^{\varphi(n)-1}\equiv1\pmod n.
\]

Vì vậy:

\[
a^{-1}\equiv a^{\varphi(n)-1}\pmod n.
\]

Nếu \(n=p\) là số nguyên tố và \(a\not\equiv0\pmod p\), định lý Fermat nhỏ cho:

\[
a^{p-1}\equiv1\pmod p,
\]

nên:

\[
a^{-1}\equiv a^{p-2}\pmod p.
\]

Có thể tính lũy thừa modulo bằng thuật toán bình phương và nhân (binary exponentiation), tránh tạo ra số mũ rất lớn. Tuy nhiên, công thức Euler cần biết \(\varphi(n)\), thường đòi hỏi thông tin về phân tích thừa số của \(n\); Euclid mở rộng là phương pháp tổng quát trực tiếp hơn để tìm nghịch đảo khi biết \(a,n\).

## 9. Giải phương trình đồng dư tuyến tính

Nghịch đảo modulo giúp giải phương trình:

\[
ax\equiv b\pmod n.
\]

Nếu \(\gcd(a,n)=1\), nhân hai vế với nghịch đảo của \(a\):

\[
a^{-1}ax\equiv a^{-1}b\pmod n.
\]

Do \(a^{-1}a\equiv1\pmod n\), ta được nghiệm duy nhất theo modulo \(n\):

\[
x\equiv a^{-1}b\pmod n.
\]

Ví dụ, giải:

\[
3x\equiv4\pmod7.
\]

Ta đã biết \(3^{-1}\equiv5\pmod7\). Nhân hai vế với 5:

\[
x\equiv5\cdot4=20\equiv6\pmod7.
\]

Kiểm tra \(3\cdot6=18\equiv4\pmod7\).

## 10. Điều kiện tồn tại nghiệm của đồng dư tuyến tính

Không phải phương trình \(ax\equiv b\pmod n\) nào cũng có nghiệm. Đặt:

\[
d=\gcd(a,n).
\]

**Định lý.** Phương trình:

\[
ax\equiv b\pmod n
\]

có nghiệm khi và chỉ khi:

\[
d\mid b.
\]

Nếu có nghiệm và \(d<n\), phương trình có đúng \(d\) nghiệm không đồng dư với nhau modulo \(n\). Nếu \(d=n\), phương trình tương đương \(0\equiv b\pmod n\): khi \(b\equiv0\pmod n\), mọi lớp đồng dư của \(x\) đều là nghiệm; nếu không thì không có nghiệm.

### Chứng minh điều kiện cần

Nếu \(x\) là nghiệm, tồn tại số nguyên \(k\) sao cho:

\[
ax-b=kn.
\]

Vì \(d\) chia \(a\) và \(n\), nên \(d\) chia \(ax-kn=b\). Do đó:

\[
d\mid b.
\]

### Chứng minh điều kiện đủ và cách tìm nghiệm

Giả sử \(d\mid b\). Đặt:

\[
a=da',\qquad b=db',\qquad n=dn'.
\]

Chia phương trình \(ax-b=kn\) cho \(d\), ta thu được đồng dư tương đương:

\[
a'x\equiv b'\pmod{n'}.
\]

Theo cách đặt \(d=\gcd(a,n)\), ta có:

\[
\gcd(a',n')=1.
\]

Nếu \(n'>1\), \(a'\) có nghịch đảo modulo \(n'\), nên phương trình rút gọn có một nghiệm duy nhất \(x_0\) theo modulo \(n'\):

\[
x_0\equiv(a')^{-1}b'\pmod{n'}.
\]

Các nghiệm theo modulo \(n\) là:

\[
x=x_0+t n',\qquad t=0,1,\ldots,d-1.
\]

Chúng không đồng dư với nhau modulo \(n\), và có đúng \(d\) nghiệm. Trường hợp \(n'=1\), tức \(d=n\), được xử lý riêng như đã nêu: nếu \(b\) chia hết cho \(n\), mọi \(x\) đều là nghiệm.

### Ví dụ có nhiều nghiệm: \(14x\equiv30\pmod{100}\)

Ta tính:

\[
d=\gcd(14,100)=2.
\]

Vì \(2\mid30\), phương trình có nghiệm. Chia cả ba hệ số cho 2:

\[
7x\equiv15\pmod{50}.
\]

Ta có:

\[
50=7\cdot7+1
\quad\Rightarrow\quad
7^{-1}\equiv-7\equiv43\pmod{50}.
\]

Do đó:

\[
x\equiv43\cdot15=645\equiv45\pmod{50}.
\]

Các nghiệm khác nhau modulo 100 là:

\[
x=45+50t,\quad t=0,1.
\]

Vậy hai nghiệm là:

\[
x\equiv45\pmod{100}
\quad\text{hoặc}\quad
x\equiv95\pmod{100}.
\]

Kiểm tra:

\[
14\cdot45=630\equiv30\pmod{100},
\]

\[
14\cdot95=1330\equiv30\pmod{100}.
\]

### Ví dụ vô nghiệm: \(6x\equiv5\pmod{15}\)

Ta có:

\[
d=\gcd(6,15)=3.
\]

Nhưng \(3\) không chia hết \(5\), nên điều kiện tồn tại nghiệm không thỏa mãn. Phương trình không có nghiệm modulo 15.

## 11. Cài đặt bằng Python

Đoạn mã sau dùng Euclid mở rộng để tìm nghịch đảo và giải đồng dư tuyến tính. Hàm trả về danh sách các đại diện nghiệm trong khoảng từ 0 đến \(n-1\).

```python
from math import gcd


def extended_gcd(a, b):
    """Return (g, x, y) such that a*x + b*y == g == gcd(a, b)."""
    if b == 0:
        return a, 1, 0

    g, x1, y1 = extended_gcd(b, a % b)
    return g, y1, x1 - (a // b) * y1


def inverse_mod(a, n):
    """Return the inverse of a modulo n, or raise ValueError."""
    if n < 2:
        raise ValueError("Modulus must be at least 2")

    a %= n
    g, x, _ = extended_gcd(a, n)

    if g != 1:
        raise ValueError("Inverse does not exist")

    return x % n


def solve_linear_congruence(a, b, n):
    """Return all solutions x in range(n) to a*x == b (mod n)."""
    if n < 2:
        raise ValueError("Modulus must be at least 2")

    d = gcd(a, n)
    if b % d != 0:
        return []

    if d == n:
        return list(range(n))

    a1 = a // d
    b1 = b // d
    n1 = n // d

    x0 = (inverse_mod(a1, n1) * b1) % n1
    return [x0 + t * n1 for t in range(d)]


assert inverse_mod(3, 7) == 5
assert inverse_mod(17, 43) == 38
assert solve_linear_congruence(14, 30, 100) == [45, 95]
assert solve_linear_congruence(6, 5, 15) == []
```

Hàm extended_gcd trả về gcd và hai hệ số Bézout. Hàm inverse_mod chỉ trả kết quả khi gcd bằng 1. Hàm solve_linear_congruence trước hết kiểm tra điều kiện chia hết, sau đó rút gọn phương trình và liệt kê tất cả nghiệm không trùng modulo \(n\).

## 12. Ứng dụng trong khoa học máy tính

### Phép chia trong số học modulo

Trong modulo \(n\), biểu thức \(b/a\pmod n\) chỉ có ý nghĩa theo cách nhân với nghịch đảo khi \(a\) có nghịch đảo modulo \(n\), tức \(\gcd(a,n)=1\). Khi đó:

\[
\frac{b}{a}\pmod n
\quad\text{được hiểu là}\quad
b\,a^{-1}\pmod n.
\]

Nếu gcd khác 1, không thể tùy ý “chia hai vế cho \(a\)”. Phải dùng điều kiện nghiệm của đồng dư tuyến tính.

### Mật mã RSA

Trong quá trình tạo khóa RSA, một số mũ công khai \(e\) được chọn sao cho:

\[
\gcd(e,\varphi(N))=1.
\]

Sau đó tìm số \(d\) thỏa:

\[
ed\equiv1\pmod{\varphi(N)}.
\]

Nói cách khác, \(d\) là nghịch đảo modulo của \(e\) theo modulo \(\varphi(N)\). Điều kiện nguyên tố cùng nhau bảo đảm nghịch đảo tồn tại; Euclid mở rộng có thể tính hệ số cần thiết.

### Đồng bộ chu kỳ và chỉ số vòng

Nếu một bộ đếm quay vòng sau \(n\) bước, trạng thái có thể biểu diễn bằng phần dư modulo \(n\). Muốn giải một điều kiện như \(ax\equiv b\pmod n\), ta cần biết hệ số \(a\) có nghịch đảo hay không. Nếu không có, phương trình có thể có nhiều nghiệm hoặc không có nghiệm, tùy gcd có chia hết \(b\) hay không.

## 13. Những lỗi thường gặp

| Lỗi | Cách hiểu đúng |
|---|---|
| Nghĩ mọi số khác 0 đều có nghịch đảo modulo | Nghịch đảo tồn tại khi và chỉ khi \(\gcd(a,n)=1\). |
| Lấy \(1/a\) trong số thực làm nghịch đảo modulo | Phải tìm số nguyên \(x\) thỏa \(ax\equiv1\pmod n\). |
| Chia hai vế của đồng dư cho một số bất kỳ | Chỉ được khử một hệ số khi hệ số đó nguyên tố cùng nhau với modulo; nếu không, phải xét gcd. |
| Nghĩ phương trình \(ax\equiv b\pmod n\) chỉ có một nghiệm hoặc không có nghiệm | Nếu \(d=\gcd(a,n)\) chia hết \(b\), có đúng \(d\) lớp nghiệm modulo \(n\). |
| Dùng Euclid mở rộng mà quên kiểm tra gcd | Hệ số Bézout chỉ cho nghịch đảo khi gcd bằng 1. |
| Không chuẩn hóa nghiệm | Có thể cộng hoặc trừ bội của \(n\); thường chọn đại diện trong khoảng \(0,\ldots,n-1\). |
| Nhầm điều kiện có nghịch đảo với điều kiện có nghiệm tuyến tính | Nghịch đảo cần gcd bằng 1; đồng dư tuyến tính chỉ cần gcd chia hết \(b\). |

## 14. Tự kiểm tra

**Câu 1.** Nghịch đảo của 4 modulo 9 là số nào?

**Gợi ý:** Tìm \(x\) sao cho \(4x\equiv1\pmod9\). Vì \(4\cdot7=28\equiv1\pmod9\), nghịch đảo là 7.

**Câu 2.** Số 10 có nghịch đảo modulo 35 không?

**Gợi ý:** Không, vì \(\gcd(10,35)=5\ne1\).

**Câu 3.** Vì sao \(\gcd(a,n)=1\) bảo đảm có nghịch đảo modulo?

**Gợi ý:** Theo Bézout, tồn tại \(u,v\) sao cho \(au+nv=1\). Lấy modulo \(n\) được \(au\equiv1\pmod n\).

**Câu 4.** Giải \(5x\equiv3\pmod8\).

**Gợi ý:** \(5^{-1}\equiv5\pmod8\), nên \(x\equiv15\equiv7\pmod8\).

**Câu 5.** Phương trình \(12x\equiv8\pmod{20}\) có bao nhiêu nghiệm không trùng modulo 20?

**Gợi ý:** \(\gcd(12,20)=4\) và \(4\mid8\), nên có đúng 4 nghiệm modulo 20.

**Câu 6.** Phương trình \(12x\equiv7\pmod{20}\) có nghiệm không?

**Gợi ý:** Không, vì \(\gcd(12,20)=4\) không chia hết 7.

**Câu 7.** Trong RSA, vì sao cần chọn \(e\) nguyên tố cùng nhau với \(\varphi(N)\)?

**Gợi ý:** Để tồn tại nghịch đảo \(d\) thỏa \(ed\equiv1\pmod{\varphi(N)}\).

## 15. Kết nối với các chủ đề tiếp theo

Nghịch đảo modulo nối số học đồng dư với đại số trên các lớp phần dư. Điều kiện \(\gcd(a,n)=1\) xác định những phần tử có thể nhân nghịch đảo; Euclid mở rộng cung cấp thuật toán tính nghịch đảo; định lý Euler và Fermat cho các biểu diễn bằng lũy thừa. Khi hệ số không khả nghịch, điều kiện \(\gcd(a,n)\mid b\) vẫn cho phép xác định phương trình đồng dư tuyến tính có nghiệm hay không và có bao nhiêu nghiệm.

Trong khoa học máy tính, các kết quả này hỗ trợ tính toán modulo, xử lý chu kỳ, giải phương trình trên miền hữu hạn và xây dựng các thành phần của mật mã khóa công khai. Khi gặp một phép chia hoặc phương trình đồng dư, hãy kiểm tra gcd trước; sau đó chọn Euclid mở rộng hoặc phương pháp giải tuyến tính phù hợp để tránh các phép biến đổi không hợp lệ.