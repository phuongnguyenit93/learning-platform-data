# Biểu diễn số theo cơ số và chuyển đổi cơ số

Một số là một giá trị trừu tượng; chuỗi chữ số là cách ghi giá trị ấy theo một quy tắc. Các cách viết $2026$ trong cơ số $10$, $7EA$ trong cơ số $16$ và $11111101010$ trong cơ số $2$ cùng chỉ một số nguyên.

Phân biệt giá trị với cách biểu diễn giúp hiểu dữ liệu nhị phân, phân tích độ dài đầu vào của thuật toán và chuyển đổi giữa các định dạng mà không nhầm lẫn với mã hóa số có dấu trong máy tính.

## 1. Hệ đếm theo vị trí

Chọn một số nguyên $b\ge2$ làm **cơ số**. Các chữ số hợp lệ có giá trị

$$
0,1,\ldots,b-1.
$$

Chuỗi chữ số

$$
(d_kd_{k-1}\ldots d_1d_0)_b
$$

biểu diễn giá trị

$$
N=\sum_{i=0}^{k}d_i b^i.
$$

Chỉ số $i$ đếm từ phải sang trái, bắt đầu bằng $0$. Cùng một chữ số nhưng ở vị trí khác nhau sẽ mang trọng số khác nhau.

Ví dụ:

$$
(347)_{10}=3\cdot10^2+4\cdot10+7,
$$

$$
(347)_8=3\cdot8^2+4\cdot8+7=231.
$$

Hai chuỗi cùng viết là `347`, nhưng cơ số khác nhau nên giá trị khác nhau. Nếu không có chỉ dẫn khác, những số nguyên xuất hiện trong phép tính thông thường ở bài được hiểu theo cơ số $10$.

### 1.1. Chữ số là ký hiệu có giá trị

Với cơ số lớn hơn $10$, cần thêm ký hiệu cho các giá trị chữ số từ $10$ trở lên. Một quy ước phổ biến là:

$$
A=10,\ B=11,\ C=12,\ D=13,\ E=14,\ F=15.
$$

Trong cơ số $16$:

$$
(2F)_{16}=2\cdot16+15=47.
$$

`F` là một chữ số có giá trị $15$, không phải một biến đại số trong cách viết đó.

| Cơ số | Tên thường dùng | Bộ chữ số thông dụng |
|---|---|---|
| $2$ | Nhị phân | `0`, `1` |
| $8$ | Bát phân | `0` đến `7` |
| $10$ | Thập phân | `0` đến `9` |
| $16$ | Thập lục phân | `0` đến `9`, `A` đến `F` |

Trong mô hình toán học, có thể chọn bất kỳ cơ số nguyên $b\ge2$ nào. Giới hạn như $36$ trong một thư viện thường là giới hạn của bảng ký hiệu được hỗ trợ, không phải giới hạn của khái niệm cơ số.

### 1.2. Chữ số phải nhỏ hơn cơ số

Chuỗi $(102)_2$ không hợp lệ vì có chữ số $2$. Chuỗi $(89)_8$ cũng không hợp lệ.

Không được đánh giá một chuỗi theo công thức vị trí rồi bỏ qua việc kiểm tra chữ số: bài toán đọc một biểu diễn hợp lệ bao gồm cả bước xác nhận mỗi chữ số thuộc miền cho phép.

## 2. Biểu diễn chuẩn của số nguyên không âm

Mỗi số nguyên không âm có một biểu diễn hữu hạn trong cơ số $b\ge2$.

Quy ước chuẩn là:

- Số $0$ được biểu diễn bằng một chữ số `0`.
- Với số dương, chữ số đầu tiên khác $0$.

Các chuỗi `7`, `07`, `0007` cùng có giá trị trong một cơ số phù hợp, nhưng chỉ `7` là biểu diễn chuẩn. Việc loại số $0$ ở đầu là điều kiện cần khi phát biểu tính duy nhất của chuỗi biểu diễn.

Nếu $N>0$ có đúng $k$ chữ số trong cơ số $b$, ta có

$$
b^{k-1}\le N<b^k.
$$

Vì thế

$$
k=\lfloor\log_b N\rfloor+1.
$$

Số $0$ cần xử lý riêng và có một chữ số theo quy ước. Trong chương trình, không nên dùng công thức logarit số thực để thay thế thuật toán đếm chữ số ở các biên quan trọng, vì sai số làm tròn có thể ảnh hưởng kết quả gần một lũy thừa của cơ số.

## 3. Từ chuỗi chữ số sang giá trị

### 3.1. Khai triển theo lũy thừa

Ví dụ:

$$
(7EA)_{16}=7\cdot16^2+14\cdot16+10.
$$

Do đó

$$
(7EA)_{16}=1792+224+10=2026.
$$

Cách khai triển thể hiện rõ ý nghĩa theo vị trí, nhưng không cần tính từng lũy thừa riêng khi cài đặt.

### 3.2. Quy tắc Horner

Ta viết lại:

$$
(7EA)_{16}=((7\cdot16)+14)\cdot16+10.
$$

Nói chung, đọc từ trái sang phải và duy trì giá trị của tiền tố đã đọc:

$$
v_{\text{mới}}=b\,v_{\text{cũ}}+d.
$$

Mã giả:

```text
parseUnsigned(text, base):
    require base >= 2
    require text is not empty

    value = 0
    for symbol in text from left to right:
        digit = decode(symbol)
        if digit < 0 or digit >= base:
            return INVALID_DIGIT
        value = value * base + digit

    return value
```

Với `7EA` trong cơ số $16$:

| Tiền tố đã đọc | Giá trị tích lũy |
|---|---|
| Chưa đọc | $0$ |
| `7` | $0\cdot16+7=7$ |
| `7E` | $7\cdot16+14=126$ |
| `7EA` | $126\cdot16+10=2026$ |

### 3.3. Bất biến để chứng minh đúng

Sau khi đọc $j$ chữ số đầu tiên, biến `value` bằng giá trị theo cơ số $b$ của chính tiền tố dài $j$ ấy.

Khi đọc chữ số kế tiếp, nhân giá trị tiền tố với $b$ dịch mọi trọng số lên một bậc; cộng chữ số mới đặt nó vào vị trí đơn vị. Vì vậy bất biến được bảo toàn.

Sau khi đọc toàn bộ chuỗi, `value` là giá trị cần tìm. Chứng minh này không phụ thuộc cơ số là $2$, $10$ hay $16$.

## 4. Từ giá trị số nguyên sang chuỗi chữ số

Cho $N\ge0$ và cơ số $b\ge2$. Dùng phép chia Euclid:

$$
N=bq+r,\qquad0\le r<b.
$$

Số dư $r$ chính là chữ số ở vị trí thấp nhất. Thương $q$ chứa toàn bộ các chữ số còn lại.

Lặp phép chia trên thương sẽ lấy được các chữ số từ phải sang trái.

```text
encodeUnsigned(N, base):
    require N >= 0
    require base >= 2

    if N == 0:
        return "0"

    digits = empty list
    current = N

    while current > 0:
        quotient, remainder = euclideanDivide(current, base)
        digits.append(encodeDigit(remainder))
        current = quotient

    reverse(digits)
    return concatenate(digits)
```

Nếu các chữ số được thêm vào cuối danh sách, phải đảo thứ tự trước khi ghép. Bỏ bước này sẽ cho chuỗi bị ngược.

### 4.1. Ví dụ: đổi $2026$ sang cơ số $16$

| Số đang chia | Thương khi chia $16$ | Dư | Chữ số lấy ra |
|---|---|---|---|
| $2026$ | $126$ | $10$ | `A` |
| $126$ | $7$ | $14$ | `E` |
| $7$ | $0$ | $7$ | `7` |

Đọc các chữ số từ dưới lên:

$$
2026=(7EA)_{16}.
$$

### 4.2. Ví dụ: đổi $45$ sang cơ số $2$

$$
\begin{aligned}
45&=2\cdot22+1,\\
22&=2\cdot11+0,\\
11&=2\cdot5+1,\\
5&=2\cdot2+1,\\
2&=2\cdot1+0,\\
1&=2\cdot0+1.
\end{aligned}
$$

Các số dư theo thứ tự sinh ra là $1,0,1,1,0,1$. Đảo lại được

$$
45=(101101)_2.
$$

Kiểm tra:

$$
1\cdot32+0\cdot16+1\cdot8+1\cdot4+0\cdot2+1=45.
$$

### 4.3. Vì sao vòng lặp kết thúc?

Khi `current` là số nguyên dương và $b\ge2$,

$$
0\le\left\lfloor\frac{\text{current}}b\right\rfloor<\text{current}.
$$

Vì thế giá trị không âm giảm nghiêm ngặt qua mỗi bước còn đang chạy. Nó cuối cùng phải về $0$.

Số lần chia bằng số chữ số đầu ra, tức $\lfloor\log_b N\rfloor+1$ khi $N>0$.

## 5. Vì sao biểu diễn tồn tại và duy nhất?

### 5.1. Tồn tại

Thuật toán chia liên tiếp tạo ra các số dư $r_0,r_1,\ldots,r_k$ với $0\le r_i<b$ và các phương trình

$$
\begin{aligned}
N&=bq_1+r_0,\\
q_1&=bq_2+r_1,\\
&\ \vdots\\
q_k&=b\cdot0+r_k.
\end{aligned}
$$

Thế liên tiếp các thương vào phương trình đầu:

$$
N=r_0+r_1b+r_2b^2+\cdots+r_kb^k.
$$

Do vòng lặp kết thúc, ta thu được một chuỗi hữu hạn. Với $N>0$, chữ số cao nhất $r_k$ khác $0$.

### 5.2. Duy nhất

Giả sử một số có hai biểu diễn trong cơ số $b$:

$$
N=\sum_i d_i b^i=\sum_i e_i b^i,
$$

trong đó mọi chữ số đều nằm trong $[0,b-1]$. Có thể thêm số $0$ ở đầu để hai chuỗi có cùng độ dài khi so sánh.

Lấy hai vế theo môđun $b$:

$$
d_0\equiv e_0\pmod b.
$$

Vì $0\le d_0,e_0<b$, hai đại diện chuẩn này phải bằng nhau: $d_0=e_0$.

Trừ chữ số thấp nhất rồi chia cả hai vế cho $b$, ta nhận được hai biểu diễn cho cùng một thương. Lặp lập luận để có $d_1=e_1,d_2=e_2,\ldots$.

Như vậy các chữ số đều trùng nhau. Sau khi loại số $0$ ở đầu, biểu diễn chuẩn là duy nhất.

Chứng minh này cho thấy mối liên hệ trực tiếp giữa tính duy nhất của phép chia có dư và tính duy nhất của biểu diễn theo cơ số.

## 6. Đổi giữa hai cơ số bất kỳ

Để đổi một chuỗi từ cơ số $p$ sang cơ số $q$, có thể làm hai bước:

1. Đọc chuỗi theo cơ số $p$ bằng Horner để nhận giá trị $N$.
2. Chia liên tiếp giá trị $N$ cho $q$ để tạo chuỗi trong cơ số $q$.

Ví dụ:

$$
(153)_8=1\cdot64+5\cdot8+3=107,
$$

và

$$
107=(6B)_{16},
$$

vì $107=16\cdot6+11$.

Ta thường viết giá trị trung gian theo cơ số $10$ cho dễ đọc. Về mặt thuật toán, không bắt buộc phải tạo một **chuỗi thập phân** trung gian: chương trình chỉ cần giữ giá trị số chính xác bằng một cấu trúc số nguyên phù hợp.

Cũng không có lý do để coi một chuỗi đầu vào như `1010` luôn là nhị phân. Cơ số đầu vào phải được xác định bằng hợp đồng dữ liệu, tham số hoặc cú pháp rõ ràng.

## 7. Đổi nhanh khi một cơ số là lũy thừa của cơ số kia

Vì

$$
8=2^3,\qquad16=2^4,
$$

mỗi chữ số bát phân tương ứng đúng $3$ bit, mỗi chữ số thập lục phân tương ứng đúng $4$ bit.

### 7.1. Nhị phân và thập lục phân

| Hex | $4$ bit | Hex | $4$ bit |
|---|---|---|---|
| `0` | `0000` | `8` | `1000` |
| `1` | `0001` | `9` | `1001` |
| `2` | `0010` | `A` | `1010` |
| `3` | `0011` | `B` | `1011` |
| `4` | `0100` | `C` | `1100` |
| `5` | `0101` | `D` | `1101` |
| `6` | `0110` | `E` | `1110` |
| `7` | `0111` | `F` | `1111` |

Ví dụ:

$$
(7EA)_{16}=(0111\ 1110\ 1010)_2=(11111101010)_2.
$$

Khi đổi ngược phần nguyên từ nhị phân sang hex, nhóm **từ phải sang trái**, mỗi nhóm $4$ bit. Nếu nhóm trái nhất thiếu bit, thêm số $0$ vào bên trái.

Ví dụ:

```text
101101₂
= 0010 | 1101
= 2    | D
= 2D₁₆
```

Không được thêm số $0$ vào bên phải phần nguyên để làm đủ nhóm: thao tác đó nhân giá trị với một lũy thừa của $2$.

### 7.2. Nhị phân và bát phân

Nhóm $3$ bit từ phải sang trái:

```text
1101011₂
= 001 | 101 | 011
= 1   | 5   | 3
= 153₈
```

### 7.3. Lý do quy tắc nhóm đúng

Một nhóm $k$ chữ số trong cơ số $b$ có giá trị từ $0$ đến $b^k-1$, đúng bằng miền chữ số của cơ số $b^k$.

Mỗi lần dịch sang một nhóm bên trái tương ứng nhân với $b^k$. Vì vậy, các nhóm trở thành các chữ số theo vị trí trong cơ số $b^k$.

Quy tắc này dựa trên quan hệ lũy thừa. Không thể tùy ý nhóm một số lượng cố định các chữ số thập phân rồi coi chúng là chữ số hex theo cùng cách.

## 8. Số âm: dấu không phải một chữ số cơ số

Với biểu diễn toán học thông thường, ta biểu diễn độ lớn rồi thêm dấu âm:

$$
-45=-(101101)_2.
$$

Thuật toán đổi số nguyên không âm có thể được mở rộng như sau:

1. Nếu số âm, ghi nhận dấu.
2. Chuyển độ lớn không âm sang cơ số cần dùng.
3. Thêm dấu `-` trước chuỗi kết quả.

Không nên trực tiếp áp dụng vòng lặp chia Euclid trên số âm rồi chờ thương về $0$. Ví dụ:

$$
-1=2(-1)+1.
$$

Thương vẫn là $-1$, nên cách lặp đó không kết thúc.

Trong kiểu số nguyên có giới hạn, độ lớn của giá trị nhỏ nhất có thể không biểu diễn được trong cùng kiểu. Khi cài đặt, cần kiểu rộng hơn hoặc một kiểu số nguyên có độ lớn tùy ý.

### Biểu diễn cơ số khác mã hóa số có dấu trong máy

Số $-13$ có biểu diễn toán học theo cơ số $2$ là `-1101`. Nhưng trong mã bù hai $8$ bit, nó có mẫu bit `11110011`.

Cùng mẫu bit `11110011` có thể được hiểu là:

- $243$ nếu đọc như số không dấu $8$ bit.
- $-13$ nếu đọc như số có dấu bù hai $8$ bit.

Độ rộng bit và quy tắc diễn giải là thông tin bổ sung. Chuyển giá trị sang cơ số $2$ không tự có nghĩa là tạo ra một mẫu bit bù hai với độ rộng đã chọn.

## 9. Mở rộng sang phần lẻ

Với dấu phân cách phần nguyên và phần lẻ, các vị trí bên phải có trọng số âm:

$$
(d_k\ldots d_0.d_{-1}d_{-2}\ldots)_b
=\sum_{i=0}^{k}d_i b^i
+\sum_{j=1}^{\infty}d_{-j}b^{-j}.
$$

Ví dụ:

$$
(10.101)_2
=1\cdot2+0+1\cdot\frac12+0\cdot\frac14+1\cdot\frac18
=2.625.
$$

Một biểu diễn hữu hạn chỉ có hữu hạn chữ số khác $0$ ở phần lẻ.

### 9.1. Tạo chữ số phần lẻ bằng nhân liên tiếp

Cho phần lẻ $0\le x<1$. Nhân với cơ số:

$$
bx=d_1+x_1,
$$

trong đó $d_1=\lfloor bx\rfloor$ là chữ số tiếp theo và $0\le x_1<1$ là phần lẻ còn lại. Lặp trên $x_1$.

Ví dụ đổi $0.625$ sang nhị phân:

| Phần lẻ đang xét | Nhân $2$ | Chữ số lấy ra | Phần lẻ còn lại |
|---|---|---|---|
| $0.625$ | $1.25$ | $1$ | $0.25$ |
| $0.25$ | $0.5$ | $0$ | $0.5$ |
| $0.5$ | $1.0$ | $1$ | $0$ |

Vậy

$$
0.625=(0.101)_2.
$$

Các chữ số phần lẻ được sinh ra **đúng thứ tự từ trái sang phải**, nên không đảo lại như phần nguyên.

### 9.2. Dùng phân số để tránh sai số trung gian

Nếu phần lẻ được cho chính xác dưới dạng $p/q$, với $0\le p<q$ và $q>0$, có thể giữ một số dư nguyên:

```text
remainder = p
while remainder != 0:
    scaled = base * remainder
    digit = scaled div q
    remainder = scaled mod q
    output digit
```

Ở mỗi bước, `remainder` nằm trong $[0,q-1]$ và chữ số nằm trong $[0,b-1]$. Mô hình dùng số nguyên giúp phân biệt chu kỳ thật của biểu diễn với sai số của số dấu phẩy động.

Vòng lặp này không nhất thiết dừng. Khi cần đầu ra hữu hạn, phải giới hạn số chữ số, phát hiện chu kỳ hoặc biết trước điều kiện biểu diễn hữu hạn.

## 10. Khi nào một phân số có biểu diễn hữu hạn?

Cho phân số đã tối giản

$$
x=\frac pq,\qquad\gcd(p,q)=1,\quad q>0.
$$

Phân số có biểu diễn hữu hạn trong cơ số $b$ khi và chỉ khi tồn tại số nguyên $k\ge0$ sao cho

$$
q\mid b^k.
$$

Tương đương, mọi thừa số nguyên tố của mẫu số $q$ đều phải là thừa số nguyên tố của cơ số $b$.

### 10.1. Vì sao điều kiện này đúng?

Nếu biểu diễn kết thúc sau $k$ chữ số phần lẻ, giá trị có dạng

$$
\frac{M}{b^k}
$$

với $M$ nguyên. Từ $p/q=M/b^k$ suy ra $pb^k=Mq$. Do $p,q$ nguyên tố cùng nhau, $q\mid b^k$.

Ngược lại, nếu $b^k=qt$ thì

$$
\frac pq=\frac{pt}{b^k},
$$

nên có thể ghi phần lẻ bằng hữu hạn chữ số cơ số $b$.

Giả thiết phân số tối giản rất quan trọng. Ví dụ $3/12=1/4$ có biểu diễn nhị phân hữu hạn; không được nhìn thừa số $3$ trong mẫu chưa rút gọn rồi kết luận ngược lại.

### 10.2. Ví dụ

| Phân số tối giản | Cơ số | Hữu hạn không? | Lý do |
|---|---|---|---|
| $1/8$ | $2$ | Có | $8=2^3$ |
| $1/8$ | $10$ | Có | $8\mid10^3$ |
| $1/10$ | $2$ | Không | Mẫu có thừa số $5$ không xuất hiện trong cơ số $2$ |
| $1/3$ | $10$ | Không | $3$ không chia hết lũy thừa nào của $10$ |
| $1/3$ | $3$ | Có | $1/3=(0.1)_3$ |

Do đó biểu diễn thập phân hữu hạn không bảo đảm biểu diễn nhị phân hữu hạn. Chẳng hạn:

$$
(0.1)_{10}=(0.0001100110011\ldots)_2.
$$

Sự khác nhau này giải thích tại sao một số giá trị thập phân quen thuộc không được lưu chính xác bằng một số hữu hạn bit phần lẻ.

## 11. Chu kỳ, xấp xỉ và tính duy nhất của phần lẻ

### 11.1. Vì sao phân số tạo phần lẻ tuần hoàn?

Trong thuật toán dùng $p/q$, số dư chỉ có thể là một trong $q$ giá trị

$$
0,1,\ldots,q-1.
$$

Nếu gặp $0$, biểu diễn kết thúc. Nếu không, một số dư khác $0$ cuối cùng phải lặp lại. Vì bước tiếp theo được xác định hoàn toàn bởi số dư hiện tại, từ đó các chữ số sẽ lặp theo chu kỳ.

Vì vậy một số hữu tỉ có biểu diễn kết thúc hoặc tuần hoàn từ một vị trí nào đó trong mọi cơ số nguyên $b\ge2$.

### 11.2. Cắt sau hữu hạn chữ số

Nếu giữ $k$ chữ số phần lẻ bằng cách cắt bớt, ta nhận giá trị

$$
x_k=\frac{\lfloor b^k x\rfloor}{b^k}
$$

cho $0\le x<1$. Sai số thỏa

$$
0\le x-x_k<b^{-k}.
$$

Cắt bớt và làm tròn là hai quy tắc khác nhau. Một định dạng lưu hữu hạn cần xác định rõ quy tắc và số chữ số cần giữ, thay vì coi đầu ra hữu hạn luôn là biểu diễn chính xác.

### 11.3. Phần lẻ vô hạn có thể có hai cách viết

Tính duy nhất đã chứng minh ở phần nguyên không thể được chuyển nguyên xi sang mọi chuỗi phần lẻ vô hạn. Ví dụ:

$$
(0.1000\ldots)_2=(0.0111\ldots)_2=\frac12.
$$

Bởi

$$
\sum_{j=2}^{\infty}2^{-j}=\frac12.
$$

Đây là hiện tượng tương tự $0.999\ldots=1$ trong thập phân. Khi muốn một biểu diễn chuẩn, có thể ưu tiên biểu diễn hữu hạn nếu tồn tại và loại những đuôi vô hạn chỉ gồm chữ số $b-1$.

## 12. Nhóm bit khi có phần lẻ

Khi đổi nhị phân sang hex:

- Phần nguyên nhóm từ dấu phân cách đi sang trái, mỗi nhóm $4$ bit.
- Phần lẻ nhóm từ dấu phân cách đi sang phải, mỗi nhóm $4$ bit.
- Thiếu bit ở ngoài cùng thì thêm $0$: bên trái phần nguyên hoặc bên phải phần lẻ.

Ví dụ:

```text
101101.011₂
= 0010 | 1101 . 0110
= 2    | D    . 6
= 2D.6₁₆
```

Kiểm tra:

$$
(2D.6)_{16}=2\cdot16+13+\frac6{16}=45.375,
$$

và

$$
(101101.011)_2=45+\frac14+\frac18=45.375.
$$

Thêm số $0$ ở cuối **phần lẻ hữu hạn** không đổi giá trị. Thêm số $0$ ở cuối **phần nguyên** thì có đổi giá trị. Vị trí dấu phân cách quyết định quy tắc.

## 13. Cài đặt và độ lớn dữ liệu

Với chuỗi $k$ chữ số trong cơ số cố định $b$, giá trị có thể lớn cỡ $b^k$. Vì vậy một chuỗi không quá dài vẫn có thể vượt giới hạn `int` hoặc `long`.

Thuật toán Horner thực hiện $k$ bước nhân và cộng. Thuật toán chia liên tiếp thực hiện số bước bằng số chữ số đầu ra. Tuy nhiên, khi giá trị được lưu bằng số nguyên nhiều bit, chi phí mỗi phép toán tăng theo độ dài số; không nên đồng nhất số bước số học với thời gian tính trên từng bit.

Trong Java, `BigInteger` hỗ trợ đọc và xuất số nguyên theo các cơ số từ $2$ đến $36$:

```java
import java.math.BigInteger;

BigInteger value = new BigInteger("7EA", 16);
String binary = value.toString(2);
String decimal = value.toString(10);

// binary:  "11111101010"
// decimal: "2026"
```

Các chuỗi này biểu diễn giá trị số nguyên. Với giá trị âm, `toString` dùng dấu âm và độ lớn, không tự tạo mẫu bù hai theo một độ rộng bit cố định.

Khi thiết kế một giao diện chuyển đổi, cần xác định cơ số đầu vào, cơ số đầu ra, bảng chữ số, cách xử lý dấu và việc có chấp nhận tiền tố hoặc khoảng trắng hay không. Một tiền tố như `0x` là cú pháp đánh dấu cơ số trong một số ngữ cảnh; nó không phải một phần của bảng chữ số hex cần được đưa thẳng vào mọi hàm đọc chuỗi.

## 14. Bài tập tự kiểm tra

### Bài 1: Đọc biểu diễn theo vị trí

Tính giá trị thập phân của $(101101)_2$ và $(2D)_{16}$.

**Lời giải:**

$$
(101101)_2=32+8+4+1=45,
$$

$$
(2D)_{16}=2\cdot16+13=45.
$$

Hai chuỗi là hai biểu diễn của cùng giá trị.

### Bài 2: Chia liên tiếp

Đổi $83$ sang cơ số $5$.

**Lời giải:**

$$
83=5\cdot16+3,\qquad16=5\cdot3+1,\qquad3=5\cdot0+3.
$$

Đảo các số dư cho $(313)_5$. Kiểm tra $3\cdot25+1\cdot5+3=83$.

### Bài 3: Nhóm bit

Đổi $(1110101101)_2$ sang hex.

**Lời giải:** Nhóm từ phải sang trái:

```text
0011 | 1010 | 1101
   3 |    A |    D
```

Kết quả là $(3AD)_{16}$. Việc thêm hai số $0$ bên trái không đổi giá trị.

### Bài 4: Phần lẻ hữu hạn

Đổi $0.375$ sang nhị phân.

**Lời giải:**

$$
0.375\cdot2=0.75,\quad0.75\cdot2=1.5,\quad0.5\cdot2=1.
$$

Lần lượt lấy phần nguyên $0,1,1$, được $(0.011)_2$. Kiểm tra $1/4+1/8=3/8=0.375$.

### Bài 5: Kiểm tra điều kiện hữu hạn

Phân số $7/20$ có biểu diễn hữu hạn trong cơ số $10$ không? Trong cơ số $2$ thì sao?

**Lời giải:** Phân số đã tối giản và $20=2^2\cdot5$. Nó có biểu diễn thập phân hữu hạn vì $20\mid10^2$, cụ thể $0.35$. Nó không có biểu diễn nhị phân hữu hạn vì mẫu chứa thừa số $5$.

### Bài 6: Phát hiện nhầm lẫn về số có dấu

Có thể kết luận chuỗi bit `11111111` luôn biểu diễn số $255$ không?

**Lời giải:** Không. Nếu đọc như số không dấu $8$ bit thì giá trị là $255$; nếu đọc theo bù hai có dấu $8$ bit thì giá trị là $-1$. Cần biết độ rộng và quy tắc mã hóa số có dấu.

### Bài 7: Giải thích thứ tự chữ số

Vì sao đổi phần nguyên bằng chia liên tiếp phải đảo danh sách chữ số, còn đổi phần lẻ bằng nhân liên tiếp thì không?

**Lời giải:** Phép chia lấy ra chữ số ở vị trí đơn vị trước, rồi đến các vị trí cao hơn, nên sinh từ phải sang trái. Phép nhân phần lẻ đưa chữ số ngay sau dấu phân cách sang phần nguyên trước, nên sinh từ trái sang phải.

## 15. Những điểm cần dùng khi giải bài toán

Giá trị của một chuỗi phụ thuộc đồng thời vào chữ số và cơ số. Đọc chuỗi có thể dùng Horner; tạo chuỗi phần nguyên dùng chia có dư và đảo kết quả; tạo chữ số phần lẻ dùng nhân liên tiếp và giữ đúng thứ tự sinh ra.

Phép chia Euclid bảo đảm chữ số hợp lệ và tính duy nhất cho biểu diễn nguyên chuẩn. Với phần lẻ, cần xét thêm khả năng tuần hoàn và quy tắc xấp xỉ. Với dữ liệu trong máy, cần phân biệt cơ số của cách viết với độ rộng bit, mã hóa số có dấu và giới hạn kiểu dữ liệu. Những phân biệt ấy giúp chuyển đổi cơ số chính xác và lập luận rõ ràng về biểu diễn đầu vào của thuật toán.