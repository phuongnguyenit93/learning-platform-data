# Hàm sàn, hàm trần và phần nguyên trong bài toán rời rạc

Trong bài toán rời rạc, ta thường cần chuyển một giá trị thực thành số nguyên để đếm nhóm, xác định chỉ số, chia dữ liệu thành lô hoặc đếm số lần một sự kiện xuất hiện. Hai phép toán cơ bản là **hàm sàn** (*floor*) và **hàm trần** (*ceiling*). Hàm sàn lấy số nguyên lớn nhất không vượt quá giá trị đầu vào; hàm trần lấy số nguyên nhỏ nhất không nhỏ hơn giá trị đầu vào.

Các phép toán này có vẻ giống thao tác “bỏ phần thập phân”, nhưng chúng khác nhau với số âm. Phân biệt chúng với phép cắt về 0 trong ngôn ngữ lập trình giúp tránh lỗi khi tính chỉ số, số trang, số nhóm, số bội số và các giới hạn nguyên. Đây là một phần của nền tảng hàm số và toán rời rạc trong module `COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS`, nơi ta mô hình hóa bài toán bằng ký hiệu, cấu trúc toán học và lập luận về tính đúng đắn của thuật toán.

## 1. Hàm sàn (floor)

Với số thực `x`, hàm sàn của `x`, ký hiệu `⌊x⌋`, là số nguyên lớn nhất không vượt quá `x`:

\[
\boxed{\lfloor x\rfloor=\max\{n\in\mathbb{Z}\mid n\le x\}}.
\]

Định nghĩa này tương đương với điều kiện:

\[
\boxed{\lfloor x\rfloor\le x<\lfloor x\rfloor+1}.
\]

Ví dụ:

| `x` | `⌊x⌋` | Giải thích |
|---:|---:|---|
| `4.8` | `4` | Số nguyên lớn nhất không vượt quá 4.8 là 4 |
| `4` | `4` | Bản thân 4 là số nguyên |
| `0.2` | `0` | `0 ≤ 0.2 < 1` |
| `-0.2` | `-1` | `-1 ≤ -0.2 < 0` |
| `-3.7` | `-4` | `-4 ≤ -3.7 < -3` |

Với số dương không nguyên, hàm sàn thường trùng với thao tác bỏ phần thập phân. Với số âm, kết quả đi về phía âm vô cùng: `⌊-3.7⌋ = -4`, chứ không phải `-3`.

## 2. Hàm trần (ceiling)

Hàm trần của `x`, ký hiệu `⌈x⌉`, là số nguyên nhỏ nhất không nhỏ hơn `x`:

\[
\boxed{\lceil x\rceil=\min\{n\in\mathbb{Z}\mid n\ge x\}}.
\]

Tương đương:

\[
\boxed{\lceil x\rceil-1<x\le\lceil x\rceil}.
\]

Ví dụ:

| `x` | `⌈x⌉` | Giải thích |
|---:|---:|---|
| `4.2` | `5` | Số nguyên nhỏ nhất không nhỏ hơn 4.2 là 5 |
| `4` | `4` | Bản thân 4 là số nguyên |
| `0.2` | `1` | `0 < 0.2 ≤ 1` |
| `-0.2` | `0` | `-1 < -0.2 ≤ 0` |
| `-3.7` | `-3` | `-4 < -3.7 ≤ -3` |

Với số không nguyên, hàm trần đi về phía dương vô cùng. Vì thế `⌈-3.7⌉ = -3`.

## 3. Quan hệ giữa hàm sàn, hàm trần và phần nguyên

Với mọi số thực `x`, ta có:

\[
\lfloor x\rfloor\le x\le\lceil x\rceil.
\]

Nếu `x` là số nguyên thì:

\[
\lfloor x\rfloor=\lceil x\rceil=x.
\]

Nếu `x` không phải số nguyên thì:

\[
\lfloor x\rfloor < x < \lceil x\rceil
\quad\text{và}\quad
\lceil x\rceil=\lfloor x\rfloor+1.
\]

Một đẳng thức hữu ích là:

\[
\boxed{\lceil x\rceil=-\lfloor -x\rfloor}.
\]

Đẳng thức này cho phép tính hàm trần thông qua hàm sàn. Ví dụ:

\[
\lceil 2.3\rceil=-\lfloor-2.3\rfloor=-(-3)=3.
\]

Với `x` không nguyên, phần lẻ theo cách phân tích bằng hàm sàn là:

\[
\{x\}=x-\lfloor x\rfloor,
\qquad 0\le\{x\}<1.
\]

Ví dụ `x=-2.3` thì `⌊x⌋=-3` và `{x}=0.7`. Phần lẻ theo định nghĩa này luôn nằm trong `[0,1)`, kể cả khi `x` âm.

### “Phần nguyên” có thể mang hai nghĩa

Trong toán học rời rạc, khi nói đến phần nguyên của một số thực, nhiều tài liệu dùng `⌊x⌋`. Tuy nhiên, trong một số ngữ cảnh lập trình, “lấy phần nguyên” lại có nghĩa là **cắt phần thập phân về phía 0** (*truncation toward zero*). Hai cách hiểu khác nhau với số âm không nguyên.

Gọi `trunc(x)` là phép cắt về 0. Khi đó:

| `x` | Hàm sàn `⌊x⌋` | Hàm trần `⌈x⌉` | Cắt về 0 `trunc(x)` |
|---:|---:|---:|---:|
| `3.7` | `3` | `4` | `3` |
| `3` | `3` | `3` | `3` |
| `-3.7` | `-4` | `-3` | `-3` |
| `-3` | `-3` | `-3` | `-3` |
| `-0.4` | `-1` | `0` | `0` |

Với `x ≥ 0`, hàm sàn và phép cắt về 0 cho cùng kết quả. Với `x < 0` không nguyên, chúng khác nhau. Vì vậy, khi đọc đề bài hoặc viết mã, cần xác định rõ đang cần floor hay truncation.

## 4. Các tính chất quan trọng của hàm sàn và hàm trần

### Tính đơn điệu

Nếu `x ≤ y` thì:

\[
\lfloor x\rfloor\le\lfloor y\rfloor,
\qquad
\lceil x\rceil\le\lceil y\rceil.
\]

Tăng đầu vào không thể làm giá trị sàn hoặc trần giảm. Tuy nhiên, hàm không tăng nghiêm ngặt: nhiều giá trị đầu vào khác nhau có cùng kết quả nguyên.

### Dịch chuyển bởi số nguyên

Với mọi số nguyên `k`:

\[
\lfloor x+k\rfloor=\lfloor x\rfloor+k,
\]

\[
\lceil x+k\rceil=\lceil x\rceil+k.
\]

Ví dụ `⌊2.4+5⌋ = 7 = ⌊2.4⌋+5`.

### Tổng của hai hàm sàn

Với mọi số thực `x,y`:

\[
\lfloor x\rfloor+\lfloor y\rfloor
\le\lfloor x+y\rfloor
\le\lfloor x\rfloor+\lfloor y\rfloor+1.
\]

Để hiểu điều này, viết `x = m + a`, `y = n + b`, trong đó `m=⌊x⌋`, `n=⌊y⌋` và `0≤a,b<1`. Khi đó:

\[
\lfloor x+y\rfloor=m+n+\lfloor a+b\rfloor,
\]

mà `a+b` nằm trong `[0,2)`, nên `⌊a+b⌋` chỉ có thể là 0 hoặc 1.

### Phân loại theo khoảng nguyên

Với `n ∈ ℤ`:

\[
\lfloor x\rfloor=n
\quad\Longleftrightarrow\quad
n\le x<n+1,
\]

\[
\lceil x\rceil=n
\quad\Longleftrightarrow\quad
n-1<x\le n.
\]

Các tương đương này thường được dùng để chuyển một điều kiện có hàm sàn hoặc hàm trần thành bất đẳng thức không có hàm.

## 5. Hàm sàn và hàm trần của thương hai số nguyên

Với số nguyên `a` và số nguyên dương `b`, ta có:

\[
\left\lfloor\frac{a}{b}\right\rfloor
\]

là thương nguyên theo hướng xuống, còn:

\[
\left\lceil\frac{a}{b}\right\rceil
\]

là số nguyên nhỏ nhất không nhỏ hơn thương chính xác.

Ví dụ với `a=17`, `b=5`:

\[
\left\lfloor\frac{17}{5}\right\rfloor=3,
\qquad
\left\lceil\frac{17}{5}\right\rceil=4.
\]

Với `a=-17`, `b=5`:

\[
\left\lfloor\frac{-17}{5}\right\rfloor=-4,
\qquad
\left\lceil\frac{-17}{5}\right\rceil=-3.
\]

Trong bài toán chia dữ liệu không âm, thường gặp `a≥0`, `b>0`, nên công thức quen thuộc:

\[
\left\lceil\frac{a}{b}\right\rceil
=\left\lfloor\frac{a+b-1}{b}\right\rfloor
\]

đúng khi `a,b` là số nguyên và `b>0`. Tuy nhiên, `a+b-1` có thể tràn số trong kiểu số hữu hạn. Khi viết chương trình tổng quát, nên dùng thương và phần dư hoặc phép toán có kiểm soát tràn.

## 6. Chia nguyên trong ngôn ngữ lập trình và vấn đề số âm

Không phải ngôn ngữ nào cũng dùng cùng quy tắc khi chia hai số nguyên âm. Trong Java, phép chia số nguyên `/` cắt thương về 0, không phải luôn lấy hàm sàn.

```java
System.out.println(17 / 5);    // 3
System.out.println(-17 / 5);   // -3: cắt về 0
System.out.println(Math.floorDiv(-17, 5)); // -4: làm tròn xuống
```

Với số dương, hai kết quả thường trùng nhau. Với `-17/5`, thương chính xác là `-3.4`; cắt về 0 cho `-3`, còn hàm sàn cho `-4`.

Java cung cấp `Math.floorDiv(a,b)` và `Math.floorMod(a,b)` cho phép chia theo quy tắc floor. Với `b` khác 0, chúng thỏa mãn:

\[
a=b\cdot\operatorname{floorDiv}(a,b)+\operatorname{floorMod}(a,b).
\]

Phần dư theo `floorMod` có cùng dấu với `b` hoặc bằng 0. Điều này khác với toán tử `%` của Java, vốn cho phần dư có dấu của số bị chia.

```java
System.out.println(-17 % 5);                 // -2
System.out.println(Math.floorMod(-17, 5));   // 3
System.out.println(Math.floorDiv(-17, 5));   // -4
```

Khi chỉ xử lý số nguyên không âm và số chia dương, `/` trong Java cho kết quả giống floor division. Khi miền có số âm, hãy chọn rõ quy tắc cần dùng.

## 7. Tính ceil division an toàn

Trong nhiều bài toán, ta cần số nhóm tối thiểu để chứa `n` phần tử, mỗi nhóm có sức chứa `k`. Với `n≥0`, `k>0`, số nhóm là:

\[
groups=\left\lceil\frac{n}{k}\right\rceil.
\]

Ví dụ `n=17`, `k=5` thì cần 4 nhóm: ba nhóm đủ 5 phần tử và một nhóm còn 2 phần tử.

Công thức `(n + k - 1) / k` thường dùng trong mã nguồn cho số không âm, nhưng phép cộng `n+k-1` có thể tràn. Một cách tránh phép cộng đó là dùng thương và phần dư:

```java
static long ceilDivNonNegative(long n, long k) {
    if (n < 0 || k <= 0) {
        throw new IllegalArgumentException("Require n >= 0 and k > 0");
    }
    long q = n / k;
    long r = n % k;
    return q + (r == 0 ? 0 : 1);
}
```

Hàm này dùng điều kiện `n≥0` và `k>0`, nên phép chia `/` của Java chính là floor division. Nếu có phần dư, cần thêm một nhóm.

Với số nguyên có thể âm, ta có thể định nghĩa phép chia sàn và chia trần tổng quát bằng `BigInteger`, tránh cả sai khác do cắt về 0 và giới hạn tràn của kiểu `long`:

```java
import java.math.BigInteger;

static BigInteger floorDiv(BigInteger a, BigInteger b) {
    if (b.signum() == 0) {
        throw new ArithmeticException("division by zero");
    }

    BigInteger[] qr = a.divideAndRemainder(b);
    boolean signsDiffer = a.signum() != b.signum();
    if (qr[1].signum() != 0 && signsDiffer) {
        return qr[0].subtract(BigInteger.ONE);
    }
    return qr[0];
}

static BigInteger ceilDiv(BigInteger a, BigInteger b) {
    if (b.signum() == 0) {
        throw new ArithmeticException("division by zero");
    }

    BigInteger q = floorDiv(a, b);
    BigInteger r = a.subtract(q.multiply(b));
    return r.signum() == 0 ? q : q.add(BigInteger.ONE);
}
```

`BigInteger.divideAndRemainder` chia theo hướng cắt về 0. Nếu phần dư khác 0 và hai toán hạng trái dấu, thương cắt về 0 lớn hơn thương sàn một đơn vị, nên hàm `floorDiv` trừ 1. Sau đó, phần dư theo thương sàn là `a-q*b`; nếu khác 0, thương trần bằng thương sàn cộng 1. Các hàm trên nhận số chia dương hoặc âm, miễn là khác 0.

## 8. Ứng dụng: chia dữ liệu thành nhóm và phân trang

Giả sử có `n` bản ghi và mỗi trang hiển thị tối đa `k` bản ghi, với `n≥0`, `k>0`. Số trang cần thiết là:

\[
pages=\left\lceil\frac{n}{k}\right\rceil.
\]

Nếu `n=0`, số trang là 0. Nếu `n=20`, `k=10`, số trang là 2. Nếu `n=21`, `k=10`, số trang là 3.

Chỉ số trang thường bắt đầu từ 0. Trang có chỉ số `p` chứa các phần tử tại vị trí từ `p·k` đến `min((p+1)·k,n)-1`, nếu khoảng này không rỗng. Hàm sàn và phép nhân/chia nguyên giúp ánh xạ vị trí phần tử sang trang:

\[
pageIndex(i)=\left\lfloor\frac{i}{k}\right\rfloor,
\qquad 0\le i<n.
\]

Ví dụ với `k=10`, các chỉ số từ 0 đến 9 thuộc trang 0, từ 10 đến 19 thuộc trang 1, và chỉ số 20 thuộc trang 2.

Ứng dụng tương tự xuất hiện khi chia công việc thành batch, chia tệp thành khối, phân phối yêu cầu vào worker hoặc xác định số thùng tối thiểu để chứa hàng.

## 9. Ứng dụng: đếm bội số trong một đoạn số nguyên

Với số nguyên dương `k`, số bội của `k` trong đoạn `[1,N]` là:

\[
\left\lfloor\frac{N}{k}\right\rfloor,
\qquad N\ge0.
\]

Ví dụ từ 1 đến 20 có `⌊20/3⌋ = 6` bội của 3: `3,6,9,12,15,18`.

Trong đoạn số nguyên bất kỳ `[L,R]`, với `L≤R` và `k>0`, số bội của `k` là:

\[
\boxed{
\left\lfloor\frac{R}{k}\right\rfloor
-
\left\lfloor\frac{L-1}{k}\right\rfloor
}.
\]

Ở đây phải dùng phép chia sàn cho cả hai thương nếu `L` có thể âm. Ví dụ, trong đoạn `[-5,5]`, các bội của 3 là `-3,0,3`, và công thức cho:

\[
\lfloor5/3\rfloor-\lfloor-6/3\rfloor=1-(-2)=3.
\]

Trong chương trình, cần chú ý `L-1` có thể tràn nếu `L` là giá trị nhỏ nhất của kiểu số nguyên. Có thể dùng `BigInteger` hoặc một cách biểu diễn giới hạn tương đương để xử lý miền cực trị.

## 10. Ứng dụng: ánh xạ tọa độ vào ô lưới

Giả sử mặt phẳng được chia thành các ô vuông có cạnh dài `s>0`, với các khoảng theo trục được quy ước là:

\[
[ks,(k+1)s),\qquad k\in\mathbb{Z}.
\]

Một tọa độ `x` thuộc ô có chỉ số:

\[
cell(x)=\left\lfloor\frac{x}{s}\right\rfloor.
\]

Ví dụ, nếu `s=10`:

- `x=23` thuộc ô 2 vì `20≤23<30`.
- `x=20` thuộc ô 2 vì đầu trái được tính vào ô.
- `x=-1` thuộc ô -1 vì `-10≤-1<0`.
- `x=-10` thuộc ô -1 vì `-10≤-10<0`.

Nếu dùng phép chia nguyên cắt về 0 cho `-1/10`, chương trình nhận 0, trong khi ô đúng có chỉ số -1. Đây là lỗi thường gặp trong hệ thống lưới, bản đồ ô vuông, phân vùng không gian và xử lý tọa độ âm.

## 11. Cận và phân tích thuật toán bằng hàm sàn, hàm trần

Hàm sàn và hàm trần thường xuất hiện trong công thức đếm và phân tích độ phức tạp. Chúng giúp chuyển một đại lượng thực hoặc tỷ lệ thành số bước nguyên.

Ví dụ, nếu mỗi vòng xử lý `k` phần tử và có `n` phần tử, số vòng cần thiết là `⌈n/k⌉`. Với `k` cố định và `n` tăng, số vòng có tốc độ tăng tuyến tính theo `n`, tức `Θ(n)`.

Nếu một thuật toán chia đôi khoảng tìm kiếm ở mỗi bước, sau `t` bước kích thước khoảng không vượt quá xấp xỉ `n/2^t`. Số bước để kích thước còn không quá 1 được xác định bằng một biểu thức logarithm kết hợp floor/ceiling, thường có bậc `Θ(log n)`.

Trong nhiều phân tích tiệm cận, floor và ceiling không làm thay đổi lớp độ phức tạp vì:

\[
x-1<\lfloor x\rfloor\le x
\]

và

\[
x\le\lceil x\rceil<x+1.
\]

Sai khác nhỏ hơn 1 thường không làm thay đổi bậc tăng trưởng khi `x` lớn. Tuy nhiên, trong công thức chỉ số, số nhóm, giới hạn vòng lặp hoặc điều kiện biên, sai khác một đơn vị có thể làm thuật toán bỏ sót hoặc xử lý lặp phần tử. Vì vậy không được bỏ floor/ceiling tùy tiện trong cài đặt chỉ vì chúng không ảnh hưởng đến Big-O.

## 12. Những lỗi thường gặp

**Nhầm floor với cắt về 0.** Với `x=-2.6`, floor là `-3`, còn cắt về 0 là `-2`. Chúng chỉ trùng nhau khi `x≥0` hoặc `x` nguyên.

**Dùng công thức ceil division khi có số âm.** Công thức `(a+b-1)/b` chỉ áp dụng trực tiếp trong trường hợp `a≥0`, `b>0` với phép chia nguyên phù hợp. Không dùng nó như công thức tổng quát cho mọi dấu.

**Để tràn số khi cộng `k-1`.** Công thức `(n+k-1)/k` có thể vượt giới hạn kiểu dù kết quả cuối cùng nằm trong miền. Có thể dùng thương và phần dư để tránh phép cộng trung gian.

**Dùng `%` khi cần phần dư theo floor division.** Trong Java, `%` có dấu của số bị chia; `Math.floorMod` có quy tắc phần dư gắn với `floorDiv`. Hãy chọn đúng phép toán theo công thức.

**Sai biên khoảng.** Khoảng `[ks,(k+1)s)` chứa đầu trái nhưng không chứa đầu phải. Thay đổi quy ước thành khoảng đóng hoặc nửa mở có thể làm thay đổi chỉ số ở đúng biên.

**Bỏ qua trường hợp chia cho 0.** Hàm chia thương chỉ được xác định khi số chia khác 0. Đặc tả và mã nguồn cần kiểm tra điều kiện này.

**Bỏ floor/ceiling trong công thức đếm.** Một nhóm cuối có thể chưa đầy nhưng vẫn cần được tính. Dùng floor thay cho ceiling có thể thiếu một nhóm.

## 13. Quy trình chọn hàm sàn hay hàm trần

Khi chuyển một bài toán sang công thức nguyên, hãy tự hỏi:

1. **Cần số nguyên lớn nhất không vượt quá giá trị hay số nguyên nhỏ nhất không nhỏ hơn giá trị?** Chọn `⌊x⌋` hoặc `⌈x⌉` theo đúng yêu cầu.
2. **Đầu vào có thể âm không?** Nếu có, không giả định phép chia nguyên của ngôn ngữ tương đương floor division.
3. **Khoảng có chứa biên trái và biên phải không?** Xác định rõ `[a,b]`, `[a,b)`, `(a,b]` hay `(a,b)`.
4. **Có nguy cơ tràn số không?** Kiểm tra phép cộng bù, phép nhân và giá trị trung gian.
5. **Đối miền của hàm là gì?** Floor và ceiling trả về số nguyên, còn đầu vào có thể là số thực hoặc tỷ số.
6. **Có thể kiểm tra bằng ví dụ biên không?** Thử số nguyên chính xác, số ngay trên/dưới số nguyên, số âm và số 0.

Một bộ ca kiểm tra nhỏ nên có các giá trị như `3`, `3.2`, `-3`, `-3.2`, `0` và các trường hợp sát biên. Các ví dụ này thường phát hiện nhầm lẫn giữa floor, ceiling và truncation.

## 14. Tự kiểm tra

1. Tính `⌊4.9⌋`, `⌈4.9⌉`, `⌊-4.9⌋` và `⌈-4.9⌉`.
2. Vì sao `⌊-2.4⌋` không bằng phép cắt phần thập phân về 0?
3. Viết điều kiện tương đương với `⌊x⌋ = 7`.
4. Với `n=23` phần tử và sức chứa mỗi nhóm `k=5`, cần ít nhất bao nhiêu nhóm?
5. Trong đoạn `[-8,8]`, có bao nhiêu bội số của 4? Dùng công thức floor.
6. Nếu ô lưới có cạnh 10 và khoảng ô là `[10k,10(k+1))`, tọa độ `x=-1` thuộc ô nào?
7. Trong Java, `-17 / 5` và `Math.floorDiv(-17,5)` khác nhau thế nào?
8. Vì sao `(n+k-1)/k` có thể không an toàn với kiểu số nguyên hữu hạn?

**Gợi ý trả lời:**

1. `4`, `5`, `-5`, `-4`.
2. Vì floor lấy số nguyên lớn nhất không vượt quá đầu vào, nên `⌊-2.4⌋=-3`; cắt về 0 cho `-2`.
3. `7 ≤ x < 8`.
4. `⌈23/5⌉ = 5` nhóm.
5. `⌊8/4⌋ - ⌊(-8-1)/4⌋ = 2 - ⌊-9/4⌋ = 2 - (-3) = 5` bội số: `-8,-4,0,4,8`.
6. Ô `k=-1`, vì `-10 ≤ -1 < 0`.
7. `-17 / 5` cho `-3` do cắt về 0; `Math.floorDiv(-17,5)` cho `-4` do làm tròn xuống.
8. Phép cộng `n+k-1` có thể vượt giới hạn kiểu trước khi phép chia được thực hiện. Dùng thương và phần dư hoặc kiểu số rộng hơn/BigInteger.

## Kết luận

Hàm sàn `⌊x⌋` trả về số nguyên lớn nhất không vượt quá `x`; hàm trần `⌈x⌉` trả về số nguyên nhỏ nhất không nhỏ hơn `x`. Chúng khác phép cắt về 0 khi đầu vào âm không nguyên. Trong bài toán rời rạc, các hàm này giúp tính số nhóm, số trang, chỉ số ô lưới, số bội số và giới hạn vòng lặp. Khi triển khai, cần xét ngữ nghĩa chia nguyên của ngôn ngữ, dấu của toán hạng, biên khoảng và nguy cơ tràn số để bảo đảm chương trình thực hiện đúng mô hình toán học.
