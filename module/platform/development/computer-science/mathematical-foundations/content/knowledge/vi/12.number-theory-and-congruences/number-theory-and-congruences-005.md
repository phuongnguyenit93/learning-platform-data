# Đẳng thức Bézout và tính chất của các tổ hợp tuyến tính nguyên

Một tổ hợp tuyến tính nguyên của hai số nguyên `a` và `b` là biểu thức `ax + by`, trong đó `x` và `y` cũng là số nguyên. Đẳng thức Bézout khẳng định rằng nếu `a` và `b` không đồng thời bằng 0, luôn tồn tại hai số nguyên `x`, `y` sao cho:

\[
\boxed{ax+by=\gcd(a,b).}
\]

Kết quả này cho biết ước chung lớn nhất không chỉ là một số chia hết cả `a` và `b`; nó còn có thể được tạo ra từ `a` và `b` bằng một tổ hợp tuyến tính với hệ số nguyên. Từ đó, ta mô tả được toàn bộ các giá trị mà biểu thức `ax+by` có thể nhận, giải phương trình Diophantine tuyến tính và tìm nghịch đảo modulo. Đây là những công cụ quan trọng trong số học và các thuật toán làm việc với số nguyên.

## 1. Ước chung lớn nhất

Với hai số nguyên `a` và `b` không đồng thời bằng 0, ước chung lớn nhất `gcd(a,b)` là số nguyên dương lớn nhất chia hết cả `a` và `b`.

Ví dụ:

\[
\gcd(30,18)=6,
\]

vì các ước chung dương của 30 và 18 là `1, 2, 3, 6`, trong đó 6 lớn nhất.

Một số quy ước hữu ích:

- `gcd(a,b) = gcd(|a|,|b|)`, nên dấu của hai số không ảnh hưởng đến gcd.
- `gcd(a,0)=|a|` với `a ≠ 0`.
- Thường quy ước `gcd(0,0)=0` để các công thức về tổ hợp tuyến tính vẫn nhất quán.

Trong bài học này, khi dùng `d = gcd(a,b)` làm ước dương và chia cho `d`, ta giả sử `a,b` không đồng thời bằng 0, nên `d>0`.

## 2. Tổ hợp tuyến tính nguyên

Cho `a,b ∈ ℤ`. Một số có dạng:

\[
ax+by,\qquad x,y\in\mathbb{Z}
\]

được gọi là tổ hợp tuyến tính nguyên của `a` và `b`.

Ví dụ với `a=12`, `b=8`:

- `12·1 + 8·1 = 20`.
- `12·2 + 8·(-1) = 16`.
- `12·(-1) + 8·2 = 4`.

Các hệ số có thể dương, âm hoặc bằng 0. Điều kiện hệ số là số nguyên rất quan trọng: nếu cho phép hệ số thực, ta có thể tạo ra nhiều giá trị hơn và kết luận về gcd sẽ không còn đúng theo cách phát biểu này.

Tập tất cả tổ hợp tuyến tính nguyên của `a,b` là:

\[
L(a,b)=\{ax+by\mid x,y\in\mathbb{Z}\}.
\]

Đẳng thức Bézout cho biết `gcd(a,b)` luôn thuộc tập `L(a,b)` khi `a,b` không đồng thời bằng 0.

## 3. Đẳng thức Bézout

**Định lý Bézout:** Với mọi `a,b ∈ ℤ` không đồng thời bằng 0, tồn tại `x,y ∈ ℤ` sao cho:

\[
\boxed{ax+by=d,\qquad d=\gcd(a,b).}
\]

Hai số nguyên `x,y` như vậy được gọi là các hệ số Bézout của `a,b`. Chúng không nhất thiết duy nhất.

Ví dụ:

\[
30(-1)+18(2)=-30+36=6.
\]

Vì `gcd(30,18)=6`, ta có:

\[
30(-1)+18(2)=\gcd(30,18).
\]

Một cặp hệ số Bézout là `x=-1`, `y=2`.

Với `a=0`, `b=15`, ta có `gcd(0,15)=15` và đẳng thức `0·0 + 15·1 = 15`. Trường hợp một số bằng 0 vẫn được bao phủ bởi định lý.

## 4. Vì sao gcd chia mọi tổ hợp tuyến tính?

Đặt `d = gcd(a,b)`. Theo định nghĩa, `d | a` và `d | b`. Vì thế tồn tại `r,s ∈ ℤ` sao cho:

\[
a=dr,\qquad b=ds.
\]

Với mọi `x,y ∈ ℤ`:

\[
ax+by=drx+dsy=d(rx+sy).
\]

Do `rx+sy` là số nguyên, `d` chia hết `ax+by`:

\[
\boxed{d\mid(ax+by)\quad\text{với mọi }x,y\in\mathbb{Z}.}
\]

Ví dụ, mọi số dạng `30x+18y` đều chia hết cho 6. Vì vậy, không thể tạo ra 1 bằng một tổ hợp tuyến tính nguyên của 30 và 18. Ngược lại, đẳng thức Bézout bảo đảm có thể tạo ra chính 6.

## 5. Chứng minh sự tồn tại của hệ số Bézout

Ta có thể chứng minh định lý bằng nguyên lý thứ tự tốt của các số nguyên dương.

Giả sử `a,b` không đồng thời bằng 0. Xét tập các tổ hợp tuyến tính dương:

\[
L^+=\{ax+by\mid x,y\in\mathbb{Z},\ ax+by>0\}.
\]

Tập này không rỗng: nếu `a ≠ 0`, có thể chọn dấu của `x` để `ax=|a|>0`; nếu `a=0`, thì `b ≠ 0` và có thể chọn dấu của `y` để `by=|b|>0`.

Theo nguyên lý thứ tự tốt, `L⁺` có phần tử nhỏ nhất. Gọi phần tử đó là `d`, nên tồn tại `x₀,y₀ ∈ ℤ` sao cho:

\[
d=ax_0+by_0,\qquad d>0.
\]

**Bước 1: Chứng minh `d | a`.** Theo phép chia có dư, tồn tại `q,r ∈ ℤ` sao cho:

\[
a=qd+r,\qquad 0\le r<d.
\]

Thay `d=ax₀+by₀`:

\[
\begin{aligned}
r&=a-qd\\
 &=a-q(ax_0+by_0)\\
 &=a(1-qx_0)+b(-qy_0).
\end{aligned}
\]

Vậy `r` cũng là một tổ hợp tuyến tính nguyên của `a,b`. Nếu `r>0`, ta có `r∈L⁺` và `r<d`, trái với việc `d` là phần tử dương nhỏ nhất. Do đó `r=0`, suy ra `a=qd`, tức `d | a`.

**Bước 2: Chứng minh `d | b`.** Thực hiện phép chia có dư tương tự với `b`:

\[
b=q'd+r',\qquad 0\le r'<d.
\]

Vì `r'=b-q'd` cũng là tổ hợp tuyến tính nguyên của `a,b`, tính nhỏ nhất của `d` buộc `r'=0`. Do đó `d | b`.

**Bước 3: Chứng minh `d` là gcd.** Ta đã biết `d` là ước dương chung của `a,b`, nên `d ≤ gcd(a,b)`. Mặt khác, mọi ước chung `c` của `a,b` đều chia mọi tổ hợp `ax+by`, đặc biệt chia `d=ax₀+by₀`. Vì vậy `c | d`, nên mọi ước chung dương không lớn hơn `d`. Suy ra:

\[
d=\gcd(a,b).
\]

Do `d=ax₀+by₀`, ta có đẳng thức Bézout.

## 6. Tập tất cả tổ hợp tuyến tính bằng các bội của gcd

Định lý Bézout và tính chia hết ở phần trước cho ta một kết quả mạnh hơn:

\[
\boxed{
L(a,b)=\{ax+by\mid x,y\in\mathbb{Z}\}
=d\mathbb{Z},\quad d=\gcd(a,b).
}
\]

Ở đây `dℤ = {dk | k ∈ ℤ}` là tập tất cả bội nguyên của `d`.

**Chứng minh hai chiều:**

- Vì `d` chia mọi tổ hợp tuyến tính, `L(a,b) ⊆ dℤ`.
- Theo Bézout, tồn tại `x₀,y₀` sao cho `ax₀+by₀=d`. Với mọi `k∈ℤ`:

  \[
  kd=a(kx_0)+b(ky_0),
  \]

  nên mọi bội của `d` đều thuộc `L(a,b)`. Do đó `dℤ ⊆ L(a,b)`.

Hai tập bằng nhau.

Nếu `a=b=0`, mọi tổ hợp `ax+by` đều bằng 0; với quy ước `gcd(0,0)=0`, ta vẫn có `L(0,0)={0}=0ℤ`.

**Hệ quả:** một số nguyên `c` biểu diễn được dưới dạng `ax+by` khi và chỉ khi:

\[
\boxed{\gcd(a,b)\mid c.}
\]

Ví dụ, vì `gcd(30,18)=6`, phương trình `30x+18y=c` có nghiệm nguyên khi và chỉ khi `c` là bội của 6.

## 7. Thuật toán Euclid và Euclid mở rộng

Thuật toán Euclid tính gcd dựa trên tính chất:

\[
\gcd(a,b)=\gcd(b,a-qb)
\]

với mọi số nguyên `q`. Chọn `q` là thương trong phép chia có dư, ta được:

\[
\boxed{\gcd(a,b)=\gcd(b,a\bmod b)}
\]

với `b ≠ 0` và cách lấy phần dư không ảnh hưởng đến gcd. Lặp lại cho đến khi số dư bằng 0; số khác 0 cuối cùng là gcd dương của hai giá trị ban đầu (sau khi chuẩn hóa dấu).

**Euclid mở rộng** bổ sung việc tìm hệ số `x,y` sao cho `ax+by=gcd(a,b)`. Ý tưởng là tính gcd bằng các phép chia liên tiếp, sau đó thế ngược các đẳng thức để biểu diễn gcd thành tổ hợp tuyến tính của hai số ban đầu.

### Ví dụ: tìm gcd và hệ số Bézout của 252 và 198

Thực hiện phép chia liên tiếp:

\[
\begin{aligned}
252&=1\cdot198+54,\\
198&=3\cdot54+36,\\
54&=1\cdot36+18,\\
36&=2\cdot18+0.
\end{aligned}
\]

Số dư khác 0 cuối cùng là 18, nên `gcd(252,198)=18`.

Thế ngược:

\[
\begin{aligned}
18&=54-36\\
 &=54-(198-3\cdot54)\\
 &=4\cdot54-198\\
 &=4(252-198)-198\\
 &=4\cdot252-5\cdot198.
\end{aligned}
\]

Vậy một cặp hệ số Bézout là `x=4`, `y=-5`:

\[
252(4)+198(-5)=1008-990=18.
\]

## 8. Dạng truy hồi của Euclid mở rộng

Với `a,b` không âm và không đồng thời bằng 0, có thể định nghĩa hàm đệ quy trả về bộ `(g,x,y)` thỏa `ax+by=g`:

```text
extendedGcd(a, b):
    if b == 0:
        return (a, 1, 0)

    (g, x1, y1) = extendedGcd(b, a mod b)
    x = y1
    y = x1 - floor(a / b) * y1
    return (g, x, y)
```

Ở bước đệ quy, ta có:

\[
g=bx_1+(a\bmod b)y_1.
\]

Vì `a mod b = a - floor(a/b)·b`, nên:

\[
\begin{aligned}
g&=bx_1+(a-\lfloor a/b\rfloor b)y_1\\
 &=a y_1+b(x_1-\lfloor a/b\rfloor y_1).
\end{aligned}
\]

Do đó ta đặt `x=y₁` và `y=x₁-floor(a/b)·y₁` để nhận được `ax+by=g`.

Đoạn giả mã trên giả sử `a,b ≥ 0`. Với số nguyên có dấu, có thể chạy thuật toán trên `|a|,|b|`, sau đó đổi dấu hệ số tương ứng để bảo đảm đẳng thức dùng đúng `a,b` ban đầu. Trường hợp `a=b=0` nên xử lý riêng.

## 9. Các hệ số Bézout không nhất thiết duy nhất

Nếu `(x₀,y₀)` là một cặp hệ số thỏa:

\[
ax_0+by_0=d,
\]

thì với mọi `t∈ℤ`, cặp:

\[
\boxed{
x=x_0+\frac{b}{d}t,\qquad
y=y_0-\frac{a}{d}t
}
\]

cũng thỏa đẳng thức, với `d=gcd(a,b)>0`.

Thật vậy:

\[
\begin{aligned}
ax+by
&=a\left(x_0+\frac bd t\right)
 +b\left(y_0-\frac ad t\right)\\
&=ax_0+by_0+\frac{ab}{d}t-\frac{ab}{d}t\\
&=d.
\end{aligned}
\]

Ngược lại, mọi nghiệm nguyên của `ax+by=d` đều có dạng trên. Ý tưởng là lấy hiệu với một nghiệm riêng, rồi dùng `gcd(a/d,b/d)=1` để suy ra các độ lệch phải là bội tương ứng của `b/d` và `a/d`.

Ví dụ, với `30x+18y=6`, một nghiệm là `(-1,2)` và `d=6`. Mọi nghiệm nguyên có dạng:

\[
x=-1+3t,\qquad y=2-5t,\qquad t\in\mathbb{Z}.
\]

Chọn `t=1` được `(x,y)=(2,-3)`, và `30·2+18·(-3)=6`.

## 10. Phương trình Diophantine tuyến tính

Phương trình:

\[
ax+by=c,\qquad a,b,c\in\mathbb{Z}
\]

được gọi là phương trình Diophantine tuyến tính theo hai ẩn `x,y`.

Nếu `a,b` không đồng thời bằng 0 và `d=gcd(a,b)`, phương trình có nghiệm nguyên khi và chỉ khi:

\[
\boxed{d\mid c.}
\]

**Điều kiện cần:** nếu `ax+by=c`, vì `d` chia mọi tổ hợp tuyến tính của `a,b`, nên `d|c`.

**Điều kiện đủ:** nếu `d|c`, đặt `c=kd`. Từ Bézout có `ax₀+by₀=d`. Nhân hai vế với `k`:

\[
a(kx_0)+b(ky_0)=kd=c.
\]

Vậy tồn tại nghiệm nguyên.

### Ví dụ có nghiệm

Giải:

\[
26x+15y=1.
\]

Thuật toán Euclid:

\[
\begin{aligned}
26&=1\cdot15+11,\\
15&=1\cdot11+4,\\
11&=2\cdot4+3,\\
4&=1\cdot3+1.
\end{aligned}
\]

Thế ngược:

\[
\begin{aligned}
1&=4-3\\
 &=4-(11-2\cdot4)\\
 &=3\cdot4-11\\
 &=3(15-11)-11\\
 &=3\cdot15-4(26-15)\\
 &=-4\cdot26+7\cdot15.
\end{aligned}
\]

Một nghiệm riêng là `x₀=-4`, `y₀=7`. Vì `d=1`, mọi nghiệm có dạng:

\[
x=-4+15t,\qquad y=7-26t,\qquad t\in\mathbb{Z}.
\]

### Ví dụ không có nghiệm

Phương trình:

\[
18x+30y=7
\]

không có nghiệm nguyên vì `gcd(18,30)=6` nhưng `6` không chia hết `7`.

### Trường hợp hai hệ số cùng bằng 0

Nếu `a=b=0`, phương trình trở thành `0=c`:

- Nếu `c=0`, mọi cặp số nguyên `(x,y)` đều là nghiệm.
- Nếu `c≠0`, phương trình không có nghiệm.

Trường hợp này cần tách riêng vì công thức tham số dùng `d` ở mẫu số và giả sử `d>0`.

## 11. Ứng dụng: tìm nghịch đảo modulo

Cho số nguyên `a` và mô-đun dương `m>1`. Nghịch đảo modulo của `a` là một số nguyên `x` thỏa:

\[
ax\equiv1\pmod m.
\]

Nghịch đảo modulo tồn tại khi và chỉ khi:

\[
\boxed{\gcd(a,m)=1.}
\]

Nếu `gcd(a,m)=1`, theo Bézout tồn tại `x,y` sao cho:

\[
ax+my=1.
\]

Lấy hai vế modulo `m`, ta được `ax ≡ 1 (mod m)`. Ngược lại, nếu có `x` thỏa `ax ≡ 1 (mod m)`, thì `ax-1` chia hết cho `m`, nên tồn tại `y` sao cho `ax+my=1` (đổi dấu hệ số của `m` nếu cần). Mọi ước chung của `a,m` khi đó phải chia 1, nên gcd bằng 1.

**Ví dụ:** tìm nghịch đảo của 15 modulo 26. Từ phép thế ngược ở phần trước:

\[
1=-4\cdot26+7\cdot15.
\]

Suy ra:

\[
15\cdot7\equiv1\pmod{26}.
\]

Vậy nghịch đảo của 15 modulo 26 là 7. Ta kiểm tra `15·7=105=4·26+1`.

Ứng dụng này quan trọng trong số học modulo, mật mã khóa công khai và các thuật toán tính toán trên trường hữu hạn. Không phải mọi phần tử khác 0 modulo một hợp số đều có nghịch đảo; điều kiện đúng là phần tử phải nguyên tố cùng nhau với mô-đun.

## 12. Ứng dụng: giải đồng dư tuyến tính

Đồng dư:

\[
ax\equiv c\pmod m
\]

tương đương với việc tồn tại số nguyên `y` sao cho:

\[
ax-my=c.
\]

Đây là phương trình Diophantine tuyến tính. Vì vậy, đồng dư có nghiệm khi và chỉ khi:

\[
\boxed{\gcd(a,m)\mid c.}
\]

Ví dụ:

\[
6x\equiv8\pmod{14}.
\]

Ta có `gcd(6,14)=2` và `2|8`, nên có nghiệm. Chia cả hệ số và vế phải cho 2:

\[
3x\equiv4\pmod7.
\]

Vì `3·5=15≡1 (mod 7)`, nhân hai vế với 5:

\[
x\equiv20\equiv6\pmod7.
\]

Do đó nghiệm modulo 14 là:

\[
x\equiv6\quad\text{hoặc}\quad x\equiv13\pmod{14}.
\]

Nói chung, nếu `d=gcd(a,m)` chia `c`, đồng dư có đúng `d` nghiệm không đồng dư modulo `m`. Ta có thể rút gọn về mô-đun `m/d`, giải một nghiệm modulo `m/d`, rồi nhận `d` lớp nghiệm modulo `m`.

## 13. Độ phức tạp của thuật toán Euclid mở rộng

Thuật toán Euclid làm giảm nhanh kích thước các số qua mỗi phép chia có dư. Số bước chia là `O(log min(|a|,|b|))` khi cả hai khác 0; trường hợp xấu nhất xảy ra với các cặp số Fibonacci liên tiếp.

Euclid mở rộng thực hiện thêm một lượng công việc hằng số ở mỗi bước để cập nhật hệ số Bézout, nên số bước đệ quy vẫn có cùng bậc `O(log min(|a|,|b|))` phép chia.

Khi phân tích thời gian thực thi trên số nguyên lớn, cần phân biệt số bước với chi phí của mỗi phép chia. Nếu số có `n` bit, phép chia số nguyên lớn không nhất thiết có chi phí hằng số; tổng thời gian bit phụ thuộc thuật toán số học lớn được dùng. Dù vậy, Euclid mở rộng vẫn là phương pháp hiệu quả để tính gcd và hệ số Bézout so với thử lần lượt các ước.

## 14. Những tính chất quan trọng cần ghi nhớ

Với `d=gcd(a,b)`:

1. `d` chia mọi tổ hợp tuyến tính `ax+by` với `x,y∈ℤ`.
2. Có ít nhất một tổ hợp tuyến tính bằng `d`: tồn tại `x₀,y₀` sao cho `ax₀+by₀=d`.
3. Tập tất cả tổ hợp tuyến tính là `dℤ`.
4. Phương trình `ax+by=c` có nghiệm nguyên khi và chỉ khi `d|c` (trừ trường hợp `a=b=0` được xét riêng theo `c`).
5. `a` có nghịch đảo modulo `m` khi và chỉ khi `gcd(a,m)=1`.
6. Hệ số Bézout không nhất thiết duy nhất; khi `d>0`, mọi nghiệm của `ax+by=d` có dạng tham số đã nêu.

## 15. Những lỗi thường gặp

**Cho rằng gcd luôn là một trong hai số ban đầu.** Ví dụ `gcd(30,18)=6`, khác cả 30 và 18. Đẳng thức Bézout biểu diễn gcd bằng tổ hợp tuyến tính, không yêu cầu gcd phải bằng một toán hạng.

**Giới hạn hệ số ở số tự nhiên.** Hệ số Bézout có thể âm. Với `30` và `18`, một biểu diễn là `6=30(-1)+18(2)`.

**Nhầm “gcd chia mọi tổ hợp” với “mọi tổ hợp đều bằng gcd”.** Mọi tổ hợp là bội của gcd; chỉ một số lựa chọn hệ số tạo ra chính gcd.

**Quên điều kiện chia hết trong phương trình Diophantine.** Phương trình `ax+by=c` không phải lúc nào cũng có nghiệm nguyên. Điều kiện cần và đủ là `gcd(a,b)` chia `c`, khi `a,b` không đồng thời bằng 0.

**Tìm nghịch đảo modulo khi gcd khác 1.** Nếu `gcd(a,m)>1`, không có số `x` nào làm `ax≡1 (mod m)`.

**Không chuẩn hóa dấu.** GCD được lấy không âm. Khi chạy Euclid trên số âm, nên xử lý giá trị tuyệt đối rồi điều chỉnh dấu các hệ số Bézout.

**Bỏ qua trường hợp `(0,0)`.** Không được chia cho `gcd(0,0)` trong công thức nghiệm tham số. Phương trình `0x+0y=c` cần xét riêng.

## 16. Quy trình giải bài toán bằng Bézout

Khi gặp bài toán về tổ hợp tuyến tính hoặc đồng dư, hãy làm theo các bước:

1. Xác định các hệ số nguyên `a,b` và đại lượng cần biểu diễn `c`.
2. Tính `d=gcd(a,b)` bằng thuật toán Euclid.
3. Kiểm tra điều kiện `d|c` nếu cần giải `ax+by=c`.
4. Chạy Euclid mở rộng để tìm `x₀,y₀` sao cho `ax₀+by₀=d`.
5. Nếu cần biểu diễn `c`, nhân nghiệm Bézout với `c/d` để nhận một nghiệm riêng.
6. Nếu cần tất cả nghiệm, dùng công thức tham số với `t∈ℤ`.
7. Nếu bài toán là đồng dư hoặc nghịch đảo modulo, chuyển về phương trình Diophantine và kiểm tra gcd.
8. Thế kết quả trở lại phương trình ban đầu để xác minh dấu, hệ số và mô-đun.

## 17. Tự kiểm tra

1. Với `a=30`, `b=18`, hãy tìm `gcd(a,b)` và một cặp hệ số Bézout.
2. Vì sao mọi số dạng `30x+18y` đều chia hết cho 6?
3. Tập tất cả các giá trị `30x+18y` với `x,y∈ℤ` là tập nào?
4. Phương trình `14x+21y=5` có nghiệm nguyên không? Giải thích.
5. Tìm một nghịch đảo của 7 modulo 26.
6. Đồng dư `6x≡8 (mod 14)` có nghiệm không? Nêu các nghiệm modulo 14.
7. Vì sao hệ số Bézout không nhất thiết duy nhất?
8. Nếu `a=b=0`, phương trình `ax+by=c` có nghiệm trong những trường hợp nào?

**Gợi ý trả lời:**

1. `gcd(30,18)=6` và `6=30(-1)+18(2)`.
2. Vì 6 chia cả 30 và 18, nên chia mọi tổ hợp tuyến tính nguyên của chúng.
3. `6ℤ`, tức tập tất cả bội nguyên của 6.
4. Không, vì `gcd(14,21)=7` nhưng `7` không chia `5`.
5. `15`, vì `7·15=105=4·26+1`, nên `7·15≡1 (mod 26)`.
6. Có, vì `gcd(6,14)=2` chia 8. Các nghiệm là `x≡6` hoặc `x≡13 (mod 14)`.
7. Nếu có một nghiệm, cộng thêm các bội theo công thức `x=x₀+(b/d)t`, `y=y₀-(a/d)t` vẫn tạo nghiệm.
8. Nếu `c=0`, mọi cặp `(x,y)` là nghiệm; nếu `c≠0`, không có nghiệm.

## Kết luận

Đẳng thức Bézout khẳng định rằng gcd của hai số nguyên không đồng thời bằng 0 luôn là một tổ hợp tuyến tính nguyên của chúng. Kết hợp với việc gcd chia mọi tổ hợp, ta thu được toàn bộ tập giá trị `ax+by` chính là `gcd(a,b)ℤ`. Kết quả này cho điều kiện cần và đủ để phương trình Diophantine tuyến tính có nghiệm, đồng thời giải thích điều kiện tồn tại nghịch đảo modulo và nghiệm của đồng dư tuyến tính. Thuật toán Euclid mở rộng tính được cả gcd lẫn hệ số Bézout trong số bước logarithm, là công cụ thiết yếu của số học thuật toán và nhiều ứng dụng mật mã.
