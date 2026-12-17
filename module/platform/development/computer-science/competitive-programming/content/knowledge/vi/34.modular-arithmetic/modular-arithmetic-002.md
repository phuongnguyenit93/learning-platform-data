# Lũy thừa nhanh và biến đổi lặp bằng bình phương

## 1. Từ nhân một tỷ lần đến đọc các bit của số lần lặp

Cần tính:

\[
a^e\bmod m,
\]

với e có thể tới \(10^{18}\).

Nhân a vào kết quả e lần có thời gian \(O(e)\), không thể đáp ứng giới hạn thi đấu khi e rất lớn. Tính a^e bằng kiểu số nguyên thông thường trước rồi mới lấy modulo cũng không khả thi: giá trị tăng rất nhanh và tràn trước khi được rút gọn.

Lũy thừa nhanh, hay bình phương nhị phân, dùng hai quan hệ:

\[
a^{2k}=(a^k)^2,
\]

\[
a^{2k+1}=(a^k)^2a.
\]

Mỗi bước giảm một nửa số mũ còn lại. Số bước vì thế chỉ tỷ lệ với số bit của e.

Ý tưởng không chỉ dùng cho số:

- Lặp một biến đổi tuyến tính hoặc affine rất nhiều lần.
- Áp dụng một hoán vị e lần.
- Tính số bước trong một truy hồi bằng lũy thừa ma trận.
- Ghép một khối chuyển trạng thái với chính nó để được khối dài gấp đôi.

Điểm chung là ta có thể **ghép hai khối thao tác** bằng một phép kết hợp. Muốn dùng đúng, phải xác định thứ tự ghép, phần tử đơn vị và điều kiện số học của từng bài.

## 2. Hợp đồng đầu vào và quy ước toán học

Trong phần lũy thừa modulo:

- a là cơ số nguyên, có thể âm.
- e là số mũ nguyên không âm.
- m là modulus nguyên dương.
- Kết quả được chuẩn hóa vào:

\[
0\le r<m.
\]

Modulus 0 không hợp lệ. Mọi phép `% 0` trong chương trình phải được loại khỏi miền đầu vào.

### 2.1. Số mũ 0

Định nghĩa lũy thừa bằng tích rỗng:

\[
a^0=1.
\]

Trong các bài đếm và chương trình của bài này, quy ước đó được dùng cả khi a = 0:

\[
0^0=1.
\]

Đây là quy ước của phép lặp không lần nào và của hợp đồng bài, không phải một khẳng định thay thế mọi ngữ cảnh giải tích có biểu thức \(0^0\).

Trong modulo:

\[
a^0\bmod m=1\bmod m.
\]

Nếu m = 1, kết quả là 0, kể cả e = 0.

### 2.2. Cơ số âm

Ta làm việc với lớp đồng dư, không cần giữ dấu của biểu diễn ban đầu.

Ví dụ:

\[
-2\equiv3\pmod5.
\]

Do đó:

\[
(-2)^3\bmod5
=
3^3\bmod5
=
2.
\]

Trong C++, `-2 % 5` cho phần dư âm. Cần chuẩn hóa về miền kết quả mong muốn.

### 2.3. Số mũ âm là một bài có thêm điều kiện

Với e âm, muốn viết:

\[
a^{-k}\bmod m
\]

thường phải có nghịch đảo modulo của a. Nghịch đảo tồn tại khi:

\[
\gcd(a,m)=1.
\]

Nếu điều kiện đó không thỏa, không thể chỉ đổi e thành trị tuyệt đối rồi chạy lũy thừa nhanh.

Phần mã chính chỉ nhận e không âm. Những ứng dụng có số mũ âm phải kiểm tra sự tồn tại của phép nghịch đảo và giới hạn kiểu số riêng.

## 3. Tách số mũ theo nhị phân

Mọi số nguyên không âm e có biểu diễn:

\[
e=\sum_{k\ge0}b_k2^k,
\qquad b_k\in\{0,1\}.
\]

Vì thế:

\[
a^e
=
\prod_{k:b_k=1}a^{2^k}.
\]

Chỉ cần tạo các khối:

\[
a,\ a^2,\ a^4,\ a^8,\ldots
\]

bằng cách bình phương liên tiếp, rồi ghép những khối ứng với bit 1.

Ví dụ:

\[
13=8+4+1=(1101)_2.
\]

Do đó:

\[
a^{13}=a^8a^4a.
\]

Không cần tạo riêng mọi lũy thừa từ a^1 tới a^13.

### 3.1. Mỗi vòng xử lý một bit thấp nhất

Giữ ba biến:

- result: phần lũy thừa đã tích lũy.
- base: khối hiện tại ứng với một lũy thừa của 2.
- exponent: phần số mũ chưa xử lý.

Trong mỗi vòng:

1. Nếu exponent lẻ, ghép base vào result.
2. Bình phương base để sang khối gấp đôi.
3. Chia exponent cho 2, bỏ bit vừa xử lý.

Các phép:

~~~cpp
exponent & 1LL
exponent >>= 1
~~~

được dùng với exponent không âm trong mã minh họa.

Không dịch phải số âm rồi mong nó tiến về 0 theo một quy tắc dùng được cho thuật toán này. Miền số mũ không âm là một phần của hợp đồng.

## 4. Lũy thừa modulo: rút gọn sau mỗi phép nhân

Hai tính chất cơ bản:

\[
(x+y)\bmod m
=
((x\bmod m)+(y\bmod m))\bmod m,
\]

\[
xy\bmod m
=
((x\bmod m)(y\bmod m))\bmod m.
\]

Do đó có thể lấy modulo ở từng bước bình phương và tích lũy mà vẫn giữ đúng kết quả cuối.

~~~cpp
long long normalize(long long value, long long mod) {
    value %= mod;

    if (value < 0) {
        value += mod;
    }

    return value;
}

long long powerMod(
    long long base,
    long long exponent,
    long long mod
) {
    long long result = 1 % mod;
    base = normalize(base, mod);

    while (exponent > 0) {
        if (exponent & 1LL) {
            result = result * base % mod;
        }

        base = base * base % mod;
        exponent >>= 1;
    }

    return result;
}
~~~

Đoạn mã cần mod > 0, exponent ≥ 0 và một cận mod bảo đảm các tích vừa long long. Phần 7 phân tích điều kiện này; không dùng nguyên hàm cho mọi modulus 64 bit.

### 4.1. Vì sao result khởi tạo bằng 1 % mod?

1 là phần tử đơn vị của phép nhân. Trước khi chọn khối nào, tích đã chọn là tích rỗng.

Lấy ngay `1 % mod` bảo đảm result đã ở miền \([0,m-1]\). Khi mod = 1, result bằng 0 từ đầu, đúng cả với số mũ 0.

Khởi tạo result = 0 làm mọi tích lũy về 0 và không biểu diễn được tích rỗng.

### 4.2. Vì sao chuẩn hóa bằng hai bước?

Sau:

~~~cpp
value %= mod;
~~~

value nằm giữa \(-(m-1)\) và m-1. Nếu âm, cộng mod một lần là đủ.

Cách viết:

~~~cpp
(value % mod + mod) % mod
~~~

cũng biểu diễn ý tưởng chuẩn hóa, nhưng phép cộng có thể vượt kiểu nếu mod rất lớn. Cách cộng có điều kiện tránh phép cộng khi phần dư vốn không âm.

Không dùng `abs(value)` để xử lý cơ số âm. Nó đổi lớp đồng dư, và trị tuyệt đối của giá trị âm nhỏ nhất của một kiểu số có dấu cũng không luôn biểu diễn được bằng cùng kiểu.

## 5. Theo dõi ví dụ 3^13 modulo 17

Ban đầu:

\[
result=1,\quad base=3,\quad exponent=13.
\]

| exponent đầu vòng | Bit thấp | result sau tích lũy | base sau bình phương |
|---:|---:|---:|---:|
| 13 | 1 | \(1\cdot3\bmod17=3\) | \(3^2\bmod17=9\) |
| 6 | 0 | 3 | \(9^2\bmod17=13\) |
| 3 | 1 | \(3\cdot13\bmod17=5\) | \(13^2\bmod17=16\) |
| 1 | 1 | \(5\cdot16\bmod17=12\) | \(16^2\bmod17=1\) |

Sau đó exponent về 0, trả 12.

Các khối được chọn là:

\[
3^1,\quad3^4,\quad3^8.
\]

Tổng số mũ:

\[
1+4+8=13.
\]

Có bốn vòng lặp vì 13 có bốn bit trong biểu diễn nhị phân, thay vì mười ba lần nhân vào kết quả.

### 5.1. Bình phương cuối cùng có thể không cần nhưng vẫn đúng

Ở vòng exponent = 1, sau khi tích lũy, thuật toán vẫn bình phương base dù giá trị đó không được dùng nữa.

Đây là một phép toán hằng số dư ở cuối, không đổi cận \(O(\log e)\). Có thể tránh nó bằng cách tổ chức vòng lặp khác, nhưng tính đúng và an toàn số học vẫn phải được giữ.

Không dựa vào việc “base cuối không dùng” để cho phép phép nhân đó tràn. Trong mã đã viết, nó vẫn được thực hiện và phải hợp lệ.

## 6. Chứng minh bằng bất biến

Gọi A và E là cơ số đã chuẩn hóa và số mũ ban đầu. Trong suốt thuật toán:

\[
\boxed{
result\cdot base^{exponent}
\equiv A^E\pmod m
}.
\]

### 6.1. Khởi tạo

result = 1 và base = A, exponent = E:

\[
1\cdot A^E=A^E.
\]

Với modulo 1, mọi giá trị đồng dư 0; cách khởi tạo vẫn giữ đúng quan hệ.

### 6.2. Số mũ chẵn

Nếu exponent = 2q:

\[
result\cdot base^{2q}
=
result\cdot(base^2)^q.
\]

Bình phương base và thay exponent bằng q giữ nguyên biểu thức.

### 6.3. Số mũ lẻ

Nếu exponent = 2q+1:

\[
result\cdot base^{2q+1}
=
(result\cdot base)\cdot(base^2)^q.
\]

Cập nhật result bằng result * base, bình phương base và thay exponent bằng q cũng giữ bất biến.

### 6.4. Kết thúc

Khi exponent = 0:

\[
result\cdot base^0=result.
\]

Bất biến cho:

\[
result\equiv A^E\pmod m.
\]

Vì mọi cập nhật result đã modulo, giá trị trả còn nằm đúng trong \([0,m-1]\), nên đó là đại diện chuẩn cần in.

### 6.5. Độ phức tạp

Với e > 0, số vòng là:

\[
\lfloor\log_2 e\rfloor+1.
\]

Mỗi vòng có một phép bình phương và nhiều nhất một phép nhân tích lũy:

\[
\boxed{
O(\log(e+1))
}
\]

phép nhân modulo, cộng chi phí hằng số để xử lý e = 0.

Có thể viết gọn thời gian là \(O(1+\log(e+1))\), bộ nhớ phụ \(O(1)\) cho bản lặp.

Với e ≤ \(10^{18}\), có nhiều nhất 60 vòng. Đây là số vòng của thuật toán, không bao gồm chi phí đọc đầu vào hoặc chi phí của một phép nhân đặc biệt nếu modulus quá lớn.


## 7. Lấy modulo không tự ngăn tràn số

Giả sử base và result đã nằm trong \([0,m-1]\). Tích trước phép % có thể lớn tới:

\[
(m-1)^2.
\]

Nếu tích đó vượt kiểu số, phép modulo phía sau không sửa được kết quả đã sai.

### 7.1. Cận an toàn của mã minh họa

Chương trình chính dùng:

\[
1\le m\le10^9.
\]

Khi đó:

\[
(m-1)^2<10^{18},
\]

vừa kiểu long long có dấu 64 bit.

Nếu hai thừa số có kiểu int, vẫn phải nâng kiểu **trước** phép nhân:

~~~cpp
long long product = 1LL * x * y % mod;
~~~

Cách này không đủ:

~~~cpp
long long product = x * y % mod;
~~~

nếu x và y là int, vì tích có thể tràn trong int trước khi được gán.

Trong hàm powerMod của bài, các biến đều là long long nên phép nhân đã dùng kiểu rộng, với cận m nêu trên.

### 7.2. Khi modulus lớn gần miền 64 bit

Cần thay phép nhân modulo bằng một phương pháp không tràn, chẳng hạn:

- Dùng kiểu trung gian rộng hơn nếu môi trường chấm hỗ trợ.
- Nhân bằng cộng và nhân đôi modulo.
- Một kỹ thuật nhân modulo chuyên biệt được chứng minh theo miền số.

Trên một số trình biên dịch GNU C++, có thể dùng `__int128` làm trung gian cho các thừa số 64 bit trong miền phù hợp:

~~~cpp
long long multiplyMod(
    long long x,
    long long y,
    long long mod
) {
    return static_cast<long long>(
        static_cast<__int128>(x) * y % mod
    );
}
~~~

Đoạn này giả sử x, y đã chuẩn hóa không âm và mod > 0. `__int128` là phần mở rộng của một số môi trường, không phải kiểu được mọi trình biên dịch C++17 bảo đảm.

Chương trình đầy đủ trong bài không cần kiểu mở rộng vì đã chặn modulus.

### 7.3. Cộng modulo cũng có thể tràn

Nếu x, y < m nhưng m gần giới hạn kiểu, x+y có thể tràn trước %.

Với x, y không âm đã chuẩn hóa, có thể viết theo miền hợp lệ:

~~~text
nếu x >= m - y:
    x + y modulo m = x - (m - y)
ngược lại:
    x + y modulo m = x + y
~~~

Nhánh thứ hai chỉ cộng khi tổng nhỏ hơn m, nên không vượt miền nếu m biểu diễn được.

Một hàm nhân bằng cộng đôi cần dùng phép cộng an toàn này, không chỉ đổi phép nhân thành `x + x` rồi để phép cộng tràn.

### 7.4. Chi phí thay đổi khi nhân modulo không còn hằng số

Nếu mỗi phép nhân được cài bằng \(O(\log m)\) lần cộng đôi, lũy thừa có:

\[
O(\log(e+1)\log m)
\]

bước cộng modulo, ngoài các trường hợp biên.

Lũy thừa nhanh giảm **số phép ghép**. Chi phí của một phép ghép còn phụ thuộc cách cài số học.

## 8. Những cách giảm số mũ cần điều kiện

Lũy thừa nhanh hoạt động với mọi modulus dương trong miền số học hợp lệ. Không cần modulus nguyên tố và không cần a nguyên tố cùng nhau với m.

Các định lý rút gọn số mũ có giả thiết riêng.

### 8.1. Không lấy e modulo m tùy ý

Ví dụ:

\[
2^3\bmod5=3.
\]

Không có quy tắc tổng quát cho phép thay e bằng e % m chỉ vì kết quả cuối được lấy modulo m.

Modulo áp vào giá trị a^e khác với modulo áp vào số lần lặp e.

### 8.2. Modulus nguyên tố chưa đủ để giảm mọi số mũ modulo p-1

Với p nguyên tố và a không chia hết cho p:

\[
a^{p-1}\equiv1\pmod p.
\]

Khi đó có thể giảm số mũ không âm modulo p-1.

Nếu a chia hết cho p, giả thiết đã sai. Ví dụ:

\[
5^4\bmod5=0,
\]

nhưng giảm e = 4 modulo p-1 = 4 thành 0 cho:

\[
5^0\bmod5=1.
\]

Lời giải rút gọn vô điều kiện trả sai.

### 8.3. Euler yêu cầu nguyên tố cùng nhau

Quan hệ:

\[
a^{\varphi(m)}\equiv1\pmod m
\]

cần:

\[
\gcd(a,m)=1.
\]

Ví dụ với a = 2, m = 8:

\[
2^4\bmod8=0.
\]

Nếu giảm e = 4 theo \(\varphi(8)=4\) thành 0, kết quả nhầm thành 1.

Không thêm bước giảm số mũ chỉ vì thấy e lớn. Với e vừa long long, bình phương nhị phân đã xử lý được trong vài chục vòng mà không cần phân tích m.

### 8.4. Số mũ rất dài dưới dạng thập phân

Nếu e có hàng nghìn chữ số, nó không vừa một kiểu nguyên thông thường. Không đọc bằng long long rồi mong phần tràn giữ được thông tin.

Có thể xử lý từng chữ số mà không cần giảm theo Euler. Giả sử đã xử lý một tiền tố số mũ E và giữ:

\[
r=a^E\bmod m.
\]

Đọc thêm chữ số d tạo số mũ:

\[
E'=10E+d.
\]

Khi đó:

\[
\boxed{
a^{E'}\bmod m
=
(r^{10}\bmod m)\cdot(a^d\bmod m)\bmod m
}.
\]

Mỗi chữ số dùng một số phép nhân modulo hằng số vì 10 và d đều nhỏ. Các giá trị a^d cho d = 0 đến 9 có thể tiền xử lý.

Cách này dùng được cả khi \(\gcd(a,m)\ne1\), miễn phép nhân modulo được cài an toàn.

Nó là một cách đọc số mũ khác, không phải lấy e % m trong lúc đọc.

## 9. Cốt lõi là phép kết hợp và phần tử đơn vị

Lũy thừa nhanh không cần phép nhân phải là phép nhân số.

Giả sử có một tập đối tượng và phép ghép \(\circledast\) thỏa tính kết hợp:

\[
(x\circledast y)\circledast z
=
x\circledast(y\circledast z).
\]

Có phần tử đơn vị I:

\[
I\circledast x=x\circledast I=x.
\]

Khi đó có thể định nghĩa:

\[
x^0=I,
\]

\[
x^{e+1}=x^e\circledast x,
\]

và tính x^e bằng cùng quy trình nhị phân.

Một cấu trúc với phép kết hợp và phần tử đơn vị thường được gọi là monoid. Khi giải bài, quan trọng là chỉ ra hai tính chất, không cần dựa vào tên gọi.

### 9.1. Không cần tính giao hoán

Nhân ma trận và hợp thành hàm thường không giao hoán:

\[
AB\ne BA,
\]

\[
f\circ g\ne g\circ f.
\]

Lũy thừa một đối tượng vẫn hợp lệ vì mọi khối đều là các lũy thừa của cùng đối tượng. Tính kết hợp đủ để gom các lần lặp thành khối có kích thước 1, 2, 4, 8, ...

Một khung tổng quát:

~~~text
power(base, exponent):
    result = identity

    while exponent > 0:
        nếu exponent lẻ:
            result = combine(result, base)

        base = combine(base, base)
        exponent = floor(exponent / 2)

    return result
~~~

Không được suy ra từ điều đó rằng thứ tự các biến đổi **khác nhau** có thể hoán đổi tùy ý.

### 9.2. Phần tử đơn vị phụ thuộc phép ghép

| Đối tượng | Phép ghép | Đơn vị |
|---|---|---|
| Số modulo m | Nhân modulo | 1 modulo m |
| Ma trận vuông | Nhân ma trận | Ma trận đơn vị |
| Hàm trên một tập | Hợp thành | Hàm đồng nhất x → x |
| Hoán vị | Hợp thành | Hoán vị giữ nguyên mọi phần tử |
| Chuỗi | Nối chuỗi | Chuỗi rỗng |

Nếu chọn sai đơn vị, trường hợp e = 0 đã sai và các bit 1 cũng được tích lũy từ một trạng thái sai.

### 9.3. Số phép ghép nhỏ không bảo đảm đầu ra nhỏ

Dùng nối chuỗi làm ví dụ:

\[
S^e
=
\underbrace{S+S+\cdots+S}_{e\text{ lần}}.
\]

Có thể tổ chức số lần gọi ghép theo nhị phân, nhưng nội dung kết quả vẫn dài e|S|. Nếu thật sự dựng hoặc in nó, chi phí ít nhất tỷ lệ với độ dài đó.

Cách nói \(O(\log e)\) ở đây là số phép ghép trừu tượng. Muốn có thời gian đó, mỗi phép ghép và biểu diễn đối tượng phải có chi phí được kiểm soát.

Các ứng dụng ma trận hoặc affine hữu ích vì một khối nhiều bước vẫn được biểu diễn bởi một đối tượng kích thước cố định.

## 10. Biến đổi lặp: ghép quy tắc thay vì mô phỏng trạng thái

Giả sử mỗi bước áp dụng cùng một hàm f:

\[
x_{t+1}=f(x_t).
\]

Sau e bước:

\[
x_e=f^e(x_0),
\]

trong đó f^e là hợp thành e bản sao của f.

Nếu có thể biểu diễn và ghép f hiệu quả, tính f^e trước rồi áp dụng một lần lên x0.

### 10.1. Phải chọn rõ chiều hợp thành

Quy ước trong bài:

\[
\operatorname{compose}(F,G)=F\circ G.
\]

Nghĩa là:

\[
\operatorname{compose}(F,G)(x)=F(G(x)).
\]

G được áp dụng trước, F sau.

Nếu một chu kỳ thao tác là “làm A, sau đó làm B”, biến đổi của chu kỳ là:

\[
F=B\circ A.
\]

Sau e chu kỳ là F^e, không phải \(A^e\) rồi \(B^e\) trong trường hợp tổng quát.

### 10.2. Ví dụ thứ tự không thể đổi

Cho:

\[
A(x)=x+1,\qquad B(x)=2x.
\]

Làm A rồi B:

\[
B(A(x))=2x+2.
\]

Làm B rồi A:

\[
A(B(x))=2x+1.
\]

Khác nhau ở hằng số. Đây là ca kiểm thử tốt cho một hàm compose.

Chỉ thử bình phương một phép biến đổi có thể không lộ lỗi đảo tham số, vì cùng một hàm ghép với chính nó không phân biệt được hai chiều. Cần thử hai hàm khác nhau.


## 11. Biến đổi affine: x chuyển thành ax+b

Xét quy tắc:

\[
f(x)=ax+b\pmod m.
\]

Mỗi bước cập nhật một số x. Muốn biết x sau e bước, có thể mô phỏng \(O(e)\), hoặc ghép các khối affine.

Một hàm affine được biểu diễn bởi cặp:

\[
F=(a_F,b_F),
\]

mang nghĩa:

\[
F(x)=a_Fx+b_F\pmod m.
\]

### 11.1. Công thức hợp thành

Với:

\[
F(x)=a_Fx+b_F,
\]

\[
G(x)=a_Gx+b_G,
\]

ta có:

\[
F(G(x))
=
a_F(a_Gx+b_G)+b_F.
\]

Do đó:

\[
\boxed{
\operatorname{compose}(F,G)
=
(a_Fa_G,\ a_Fb_G+b_F)
\pmod m
}.
\]

Hợp thành hai hàm affine vẫn là affine, nên một khối dù chứa bao nhiêu bước vẫn chỉ cần hai hệ số.

Đơn vị là:

\[
I(x)=x,
\]

tức cặp:

\[
(1\bmod m,0).
\]

### 11.2. Bình phương một khối

\[
F(F(x))
=
a_F^2x+(a_Fb_F+b_F).
\]

Vì vậy:

\[
F^2=(a_F^2,\ b_F(a_F+1))\pmod m.
\]

Sau đó tiếp tục bình phương để có F^4, F^8, ... bằng công thức compose tổng quát.

Không bình phương hai hệ số độc lập thành \((a^2,b^2)\). Hệ số hằng được biến đổi qua cả phép nhân và phép cộng.

### 11.3. Ví dụ f(x)=2x+1

Trên số nguyên trước khi lấy modulo:

\[
f^2(x)=4x+3,
\]

\[
f^4(x)=16x+15.
\]

Với x0 = 3:

\[
x_4=16\cdot3+15=63.
\]

Nếu m = 1000, kết quả vẫn là 63.

Với e = 0, không cập nhật x, nên trả x0 modulo m. Không trả riêng hệ số a hoặc b của f.

### 11.4. Vì sao không cần chia cho a-1?

Một biểu thức quen thuộc là:

\[
f^e(x)
=
a^ex+b(1+a+\cdots+a^{e-1}).
\]

Trên số nguyên, tổng hình học có thể viết thành một thương khi a khác 1. Nhưng trong modulo, chia cho a-1 cần nghịch đảo của a-1.

Ví dụ a = 3, m = 8:

\[
a-1=2
\]

không có nghịch đảo modulo 8.

Cách hợp thành affine vẫn tính đúng mà không cần phép chia. Với f(x) = 3x+1:

\[
f^2(x)=9x+4\equiv x+4\pmod8.
\]

Từ x0 = 0, sau hai bước là 4.

Không dùng một công thức có phép chia modulo nếu chưa kiểm tra điều kiện tồn tại nghịch đảo. Bình phương biến đổi giữ được tính đúng cả với modulus hợp số và a-1 không khả nghịch.

## 12. Chương trình C++17 hoàn chỉnh

### 12.1. Đề bài minh họa

Có Q truy vấn thuộc hai loại:

~~~text
POWER a e m
AFFINE a b e x m
~~~

Ý nghĩa:

- POWER: tính \(a^e\bmod m\).
- AFFINE: bắt đầu từ x, lặp \(x\leftarrow ax+b\pmod m\) đúng e lần.

Giới hạn:

\[
1\le m\le10^9,
\]

\[
0\le e\le10^{18},
\]

\[
|a|,|b|,|x|\le10^{18},
\]

\[
0\le Q\le100\,000.
\]

Mọi đầu vào hợp lệ. Mỗi truy vấn in một số trong \([0,m-1]\).

Quy ước:

- Số mũ 0 của POWER trả \(1\bmod m\), kể cả a = 0.
- AFFINE với e = 0 trả x modulo m.
- Modulus có thể là hợp số.
- Không nhận số mũ âm.

### 12.2. Mã nguồn

~~~cpp
#include <iostream>
#include <string>

using namespace std;

using int64 = long long;

int64 normalize(int64 value, int64 mod) {
    value %= mod;

    if (value < 0) {
        value += mod;
    }

    return value;
}

int64 powerMod(int64 base, int64 exponent, int64 mod) {
    int64 result = 1 % mod;
    base = normalize(base, mod);

    while (exponent > 0) {
        if (exponent & 1LL) {
            result = result * base % mod;
        }

        base = base * base % mod;
        exponent >>= 1;
    }

    return result;
}

struct Affine {
    int64 multiply;
    int64 add;
};

// Trả outer(inner(x)).
Affine compose(
    const Affine& outer,
    const Affine& inner,
    int64 mod
) {
    return {
        outer.multiply * inner.multiply % mod,
        (
            outer.multiply * inner.add
            + outer.add
        ) % mod
    };
}

Affine powerAffine(
    int64 multiply,
    int64 add,
    int64 exponent,
    int64 mod
) {
    Affine result{1 % mod, 0};
    Affine base{
        normalize(multiply, mod),
        normalize(add, mod)
    };

    while (exponent > 0) {
        if (exponent & 1LL) {
            result = compose(result, base, mod);
        }

        base = compose(base, base, mod);
        exponent >>= 1;
    }

    return result;
}

int64 apply(const Affine& transformation, int64 x, int64 mod) {
    x = normalize(x, mod);

    return (
        transformation.multiply * x
        + transformation.add
    ) % mod;
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int queryCount;

    if (!(cin >> queryCount)) {
        return 0;
    }

    for (int query = 0; query < queryCount; ++query) {
        string operation;
        cin >> operation;

        if (operation == "POWER") {
            int64 a, exponent, mod;
            cin >> a >> exponent >> mod;

            cout << powerMod(a, exponent, mod) << '\n';
        } else if (operation == "AFFINE") {
            int64 a, b, exponent, x, mod;
            cin >> a >> b >> exponent >> x >> mod;

            Affine transformation =
                powerAffine(a, b, exponent, mod);

            cout << apply(transformation, x, mod) << '\n';
        }
    }

    return 0;
}
~~~

### 12.3. Ví dụ đầu vào

~~~text
9
POWER 3 13 17
POWER -2 3 5
POWER 0 0 7
POWER 7 0 1
AFFINE 2 1 3 0 1000
AFFINE 2 1 4 3 1000
AFFINE 1 -3 5 2 7
AFFINE 0 5 0 9 11
AFFINE 0 5 8 9 11
~~~

Đầu ra:

~~~text
12
2
1
0
7
63
1
9
5
~~~

Giải thích:

- \(3^{13}\bmod17=12\).
- \((-2)^3=-8\equiv2\pmod5\).
- POWER với e = 0 trả 1 nếu m > 1.
- Modulo 1 chỉ có đại diện 0.
- Lặp x → 2x+1 ba lần từ 0 tạo 0 → 1 → 3 → 7.
- Lặp bốn lần từ 3 cho 63.
- Lặp x → x-3 năm lần từ 2 cho \(-13\equiv1\pmod7\).
- Với x → 5, không lặp lần nào giữ x = 9.
- Nếu lặp ít nhất một lần, x trở thành 5 và giữ nguyên ở các bước sau.

### 12.4. Vì sao phép cộng trong affine vẫn an toàn?

Mọi hệ số đã chuẩn hóa không vượt m-1. Biểu thức lớn nhất cần tính có dạng:

\[
(m-1)^2+(m-1)=m(m-1).
\]

Với m ≤ \(10^9\), giá trị nhỏ hơn \(10^{18}\), vừa long long.

Cơ số hoặc x đầu vào có thể có trị tuyệt đối tới \(10^{18}\), nhưng được chuẩn hóa **trước** khi tham gia tích. Không nhân trực tiếp hai đầu vào cỡ \(10^{18}\).

Nếu đổi cận modulus, phải kiểm tra cả tích và phần cộng, không chỉ phép bình phương trong POWER.

### 12.5. Chiều compose trong powerAffine

result và base luôn là các lũy thừa của cùng f. Dòng:

~~~cpp
result = compose(result, base, mod);
~~~

ghép result sau base theo quy ước outer(inner(x)). Vì cả hai là các khối của cùng phép lặp, chúng cho f với tổng số bước.

Khi dựng một khối từ **hai phép khác nhau**, vẫn phải theo đúng chiều:

~~~text
làm A rồi B -> compose(B, A)
~~~

Không lấy việc dòng tích lũy hoạt động với cùng một f làm lý do đổi thứ tự mọi phép biến đổi.

### 12.6. Độ phức tạp

Mỗi phép compose chỉ dùng số phép nhân/cộng hằng số.

Với e dương, mỗi truy vấn mất:

\[
O(\log e)
\]

thời gian, bộ nhớ phụ \(O(1)\). Với e = 0, thời gian hằng số.

Toàn bộ Q truy vấn có cận:

\[
O\left(
Q+\sum_{\text{truy vấn}}\log(e+1)
\right).
\]

Với e ≤ \(10^{18}\), mỗi truy vấn có nhiều nhất 60 vòng. AFFINE có hằng số phép toán lớn hơn POWER nhưng cùng dạng tăng trưởng.

Chương trình xử lý từng truy vấn và không lưu toàn bộ dữ liệu truy vấn.

## 13. Tính tổng cấp số nhân bằng một cặp khối

Ngoài affine, có thể biểu diễn một khối dài k bằng:

\[
P_k=a^k\bmod m,
\]

\[
S_k=1+a+\cdots+a^{k-1}\bmod m.
\]

Với k = 0:

\[
P_0=1\bmod m,\qquad S_0=0.
\]

Ghép khối dài u rồi khối dài v:

\[
P_{u+v}=P_uP_v,
\]

\[
S_{u+v}=S_u+P_uS_v
\pmod m.
\]

Công thức tổng giữ các số hạng của khối đầu, rồi dịch khối sau lên u bậc của a.

### 13.1. Khối cơ sở và phép bình phương

Khối một phần tử:

\[
(P_1,S_1)=(a,1)\pmod m.
\]

Bình phương khối k:

\[
P_{2k}=P_k^2,
\]

\[
S_{2k}=S_k+P_kS_k.
\]

Có thể dùng bình phương nhị phân trên cặp để tính cả a^e và tổng e số hạng trong \(O(\log e)\), không cần chia cho a-1.

### 13.2. Ví dụ a = 3, e = 4, m = 8

\[
P_4=3^4\bmod8=1.
\]

\[
S_4=1+3+9+27=40\equiv0\pmod8.
\]

a-1 = 2 không khả nghịch modulo 8, nhưng cặp khối vẫn được tính bằng cộng và nhân.

Nếu cần:

\[
1+a+\cdots+a^e,
\]

số hạng là e+1. Phải phân biệt với S_e chỉ có e số hạng, từ số mũ 0 đến e-1.

Khi e ở sát giới hạn kiểu số, phép cộng e+1 cũng cần được kiểm tra trước khi truyền vào một hàm.


## 14. Lũy thừa ma trận cho biến đổi nhiều chiều

Một biến đổi tuyến tính trên vector cột x có dạng:

\[
x_{\text{mới}}=Ax.
\]

Sau e lần:

\[
x_e=A^ex_0.
\]

Nhân ma trận có tính kết hợp và có ma trận đơn vị I, nên dùng cùng thuật toán lũy thừa nhanh.

### 14.1. Thứ tự áp dụng với vector cột

Nếu làm A trước rồi B:

\[
x'=Ax,
\]

\[
x''=Bx'=BAx.
\]

Ma trận của cả khối là BA.

Nếu dùng vector hàng thay vì vector cột, thứ tự biểu diễn thay đổi tương ứng. Không lấy công thức từ cách biểu diễn này sang cách còn lại mà giữ nguyên chiều nhân.

Một ma trận bất kỳ không giao hoán với ma trận khác. Ví dụ thao tác “dịch rồi co giãn” có thể khác “co giãn rồi dịch” khi dùng tọa độ mở rộng.

### 14.2. Affine là một ma trận kích thước hai

Với:

\[
f(x)=ax+b,
\]

dùng vector cột:

\[
\begin{pmatrix}x\\1\end{pmatrix}.
\]

Khi đó:

\[
\begin{pmatrix}
a&b\\
0&1
\end{pmatrix}
\begin{pmatrix}x\\1\end{pmatrix}
=
\begin{pmatrix}ax+b\\1\end{pmatrix}.
\]

Lũy thừa ma trận này và lũy thừa cặp affine là hai cách biểu diễn cùng phép ghép.

Cặp affine chỉ giữ hai hệ số cần thay đổi, nên thường ít phép toán hơn ma trận 2×2. Không cần dùng cấu trúc tổng quát hơn nếu một biểu diễn nhỏ đã đủ.

### 14.3. Fibonacci

Cho:

\[
F_0=0,\qquad F_1=1,
\]

\[
F_{t+2}=F_{t+1}+F_t.
\]

Đặt:

\[
M=
\begin{pmatrix}
1&1\\
1&0
\end{pmatrix}.
\]

Ta có:

\[
\begin{pmatrix}
F_{t+1}\\
F_t
\end{pmatrix}
=
M^t
\begin{pmatrix}
1\\
0
\end{pmatrix}.
\]

Với t = 0, M^0 là ma trận đơn vị, cho đúng \((F_1,F_0)=(1,0)\).

Với t = 5:

\[
M^5=
\begin{pmatrix}
8&5\\
5&3
\end{pmatrix},
\]

nên thành phần thứ hai là F5 = 5.

Nếu chuyển sang tính modulo m, lấy modulo trong từng phép cộng/nhân ma trận. Cấu trúc truy hồi vẫn được bảo toàn vì các phép toán là cộng và nhân.

### 14.4. Truy hồi tuyến tính có điều kiện đầu

Với:

\[
x_{t+2}=px_{t+1}+qx_t,
\]

dùng:

\[
A=
\begin{pmatrix}
p&q\\
1&0
\end{pmatrix},
\]

\[
\begin{pmatrix}
x_{t+1}\\
x_t
\end{pmatrix}
=
A^t
\begin{pmatrix}
x_1\\
x_0
\end{pmatrix}.
\]

Cần giữ đúng:

- Tọa độ nào là hiện tại, tọa độ nào là trước đó.
- Số mũ tương ứng với trạng thái đầu.
- Điều kiện đầu x0, x1.
- Dấu và modulo của p, q.

Một lỗi lệch số mũ có thể cho cả dãy kết quả “trông hợp lý” nhưng bị lệch một bước. Thử t = 0, 1, 2 trước khi thử t rất lớn.

### 14.5. Cận thời gian và số học của nhân ma trận

Với ma trận d×d và cách nhân ba vòng lặp thông thường:

\[
O(d^3)
\]

phép toán cho một lần nhân. Lũy thừa mất:

\[
O(d^3\log(e+1))
\]

với chi phí hằng số bổ sung cho e = 0.

Bộ nhớ có thể là \(O(d^2)\) nếu chỉ giữ kết quả, cơ sở và bộ đệm nhân.

Một ô kết quả là tổng d tích. Dù từng tích vừa long long, tổng chưa modulo có thể tràn. Nên rút gọn trong vòng cộng:

~~~text
C[i][j] = (C[i][j] + A[i][k] * B[k][j]) modulo m
~~~

với phép nhân đã được nâng kiểu và một cận m bảo đảm cả tích cộng với phần dư hiện tại vừa kiểu.

Không tích lũy d tích cỡ \(10^{18}\) vào một long long rồi mới modulo ở cuối.

## 15. Lặp hoán vị và hàm trên tập hữu hạn

Cho một ánh xạ:

\[
p:\{0,\ldots,V-1\}\to\{0,\ldots,V-1\}.
\]

Một phần tử bắt đầu ở v, mỗi bước chuyển tới p[v]. Sau e bước ở:

\[
p^e(v).
\]

Nếu p là song ánh, nó là hoán vị. Nếu không, quy tắc ghép và bình phương vẫn dùng được cho một hàm tổng quát trên tập hữu hạn.

### 15.1. Bình phương ánh xạ

Áp dụng p hai lần:

\[
p^2[v]=p[p[v]].
\]

Ghép F sau G:

\[
\operatorname{compose}(F,G)[v]=F[G[v]].
\]

Đơn vị:

\[
I[v]=v.
\]

Vì thế có thể tính cả ánh xạ p^e bằng bình phương nhị phân trong:

\[
O(V\log(e+1))
\]

thời gian, \(O(V)\) bộ nhớ cho một số mảng.

### 15.2. Không bình phương tại chỗ theo thứ tự tùy ý

Cách viết:

~~~cpp
for (int v = 0; v < vertexCount; ++v) {
    p[v] = p[p[v]];
}
~~~

có thể dùng một p đã bị thay đổi ở các vòng trước. Kết quả không còn là p cũ hợp thành với chính nó.

Cần dùng mảng tạm:

~~~cpp
for (int v = 0; v < vertexCount; ++v) {
    squared[v] = p[p[v]];
}

p.swap(squared);
~~~

Cùng nguyên tắc đó áp dụng khi nhân ma trận: không ghi đè đầu vào đang còn được dùng để tính các ô khác nếu hàm nhân chưa được thiết kế cho phép trùng bộ nhớ.

### 15.3. Di chuyển vật thể khác lấy phần tử tại nguồn

Hai quy tắc có ý nghĩa khác:

~~~text
Vật ở vị trí v chuyển tới p[v].
~~~

và:

~~~text
newArray[v] = oldArray[p[v]].
~~~

Trong câu thứ hai, p[v] là nguồn lấy dữ liệu cho đích v. Với hoán vị, quy tắc này thường tương ứng chiều ngược với việc di chuyển một vật từ v tới p[v].

Ví dụ p = [1,2,0]:

- Quy tắc di chuyển đưa vật tại 0 tới 1.
- Quy tắc lấy nguồn đưa oldArray[0] tới newArray[2], vì p[2] = 0.

Trước khi lũy thừa, viết một ví dụ một bước để xác định p đang mã hóa nguồn hay đích. Không sửa chiều bằng cách đảo một mảng ở cuối mà chưa chứng minh.

### 15.4. Phân rã chu trình khi p là hoán vị

Với một chu trình dài c, đi e bước chỉ cần:

\[
e\bmod c
\]

bước trên chu trình đó.

Nếu cần p^e cho toàn bộ một hoán vị, phân rã chu trình có thể tính trong \(O(V)\) cộng chi phí xử lý số mũ.

Đây là một cấu trúc đặc biệt mạnh hơn cách ghép tổng quát. Không áp ngay phép chia chu trình cho một ánh xạ không song ánh nếu còn có các đuôi dẫn vào chu trình.

Lũy thừa bằng bình phương vẫn dùng được cho cả hai loại ánh xạ; chọn cách có chi phí phù hợp mục tiêu.

## 16. Bảng nhảy: giữ các khối 2^k cho nhiều truy vấn

Nếu có nhiều truy vấn:

~~~text
Bắt đầu ở v, sau e bước ở đâu?
~~~

trên cùng một hàm next, có thể giữ:

\[
jump[0][v]=next[v],
\]

\[
\boxed{
jump[k+1][v]
=
jump[k][jump[k][v]]
}.
\]

jump[k][v] là vị trí sau \(2^k\) bước từ v.

Với một truy vấn, đọc các bit của e. Bit k bằng 1 thì cập nhật:

\[
v\leftarrow jump[k][v].
\]

### 16.1. Cận chi phí

Nếu số bước tối đa E có B bit:

- Tiền xử lý: \(O(VB)\).
- Bộ nhớ: \(O(VB)\).
- Một truy vấn: \(O(B)\), hoặc theo số bit đang xét.

Với E ≤ \(10^{18}\), có thể dùng các tầng k = 0 đến 59.

Nếu một bài cho toàn miền unsigned 64 bit hoặc số bước lớn hơn, số tầng phải đổi theo đúng miền đó. Không chỉ giữ 30 tầng vì một mẫu mã cũ dùng số mũ 32 bit.

### 16.2. Một truy vấn và nhiều truy vấn khác nhau về dữ liệu giữ lại

Lũy thừa ánh xạ cho một e cố định có thể bỏ bảng cũ sau khi bình phương, chỉ giữ vài mảng O(V).

Bảng nhảy giữ mọi tầng để tái dùng cho nhiều e và nhiều vị trí bắt đầu, đổi lấy \(O(VB)\) bộ nhớ.

Cả hai cùng dùng phép ghép khối gấp đôi, nhưng mục tiêu truy vấn quyết định giữ bao nhiêu thông tin.

### 16.3. Nếu có trạng thái không còn bước tiếp

Khi next[v] có thể bằng -1:

- Phải định nghĩa sau khi kết thúc thì truy vấn trả gì.
- Không dùng -1 làm chỉ số ở công thức jump.
- Có thể thêm một trạng thái hấp thụ biểu diễn “không còn”, trỏ về chính nó.
- Hoặc kiểm tra sentinel trước mỗi lần lập bảng và truy vấn.

Bình phương không làm một ánh xạ bộ phận tự thành ánh xạ hợp lệ trên mọi chỉ số.

## 17. Hai cách tổ chức khác và giới hạn của phép lặp

### 17.1. Đệ quy chia đôi

Có thể tính:

~~~text
power(a,e):
    nếu e = 0: trả identity
    half = power(a, floor(e/2))
    result = combine(half,half)
    nếu e lẻ: result = combine(result,a)
    trả result
~~~

Độ sâu ngăn xếp \(O(\log(e+1))\), với trường hợp cơ sở e = 0.

Phải lưu half một lần. Nếu gọi lại cùng bài con hai lần:

~~~text
combine(power(a,e/2), power(a,e/2))
~~~

khối công việc bị nhân đôi. Cận không còn là một lời gọi cho mỗi bit; với cách đó, số phép tính có thể trở lại tuyến tính theo e.

Bản lặp dùng bộ nhớ hằng số và dễ theo dõi số mũ chưa xử lý. Bản đệ quy thể hiện trực tiếp công thức chia đôi. Chọn một cách rồi kiểm chứng đúng cận của mã thực tế.

### 17.2. Quét bit từ cao xuống thấp

Một cách khác giữ r là kết quả của tiền tố bit đã đọc.

Đọc bit b tiếp theo biến số mũ tiền tố E thành:

\[
2E+b.
\]

Do đó:

\[
r\leftarrow r^2,
\]

rồi nếu b = 1:

\[
r\leftarrow r\circledast a.
\]

Cách này bình phương kết quả tích lũy, trong khi bản từ thấp lên bình phương cơ sở.

Cả hai đúng nếu giữ đúng bất biến. Không trộn một nửa cập nhật của cách này với một nửa của cách kia.

### 17.3. Số nguyên chính xác và số thực

Nếu không lấy modulo và muốn a^e chính xác, số chữ số kết quả có thể tỷ lệ với e. Chi phí nhân số lớn tăng theo độ dài số, nên \(O(\log e)\) phép nhân không có nghĩa \(O(\log e)\) thời gian máy.

Với số thực, phép toán hữu hạn có sai số làm tròn và không hoàn toàn kết hợp như số thực toán học. Tổ chức phép nhân khác có thể làm sai số khác. Cần phân tích độ chính xác theo yêu cầu của bài.

Hàm `pow` số thực không phải lựa chọn để tính một lũy thừa modulo chính xác. Ép kết quả số thực về số nguyên có thể sai do làm tròn hoặc vượt miền biểu diễn.


## 18. Những lỗi thường gặp

### 18.1. Dùng pow số thực rồi lấy modulo

Một lũy thừa lớn có thể:

- Không còn được biểu diễn chính xác bằng số thực.
- Vượt miền số thực hữu hạn.
- Sai khi ép về số nguyên.
- Đã sai trước khi thực hiện modulo.

Cần lũy thừa modulo bằng số nguyên và rút gọn từng phép nhân, không tính toàn bộ a^e qua số thực.

### 18.2. Để tràn rồi mới lấy phần dư

Biểu thức:

~~~cpp
a * b % mod
~~~

chỉ đúng trong chương trình số nguyên khi phép nhân trung gian hợp lệ theo kiểu dùng.

Kiểm tra miền của a, b sau chuẩn hóa và cận modulus. Không xem dấu % là một lớp bảo vệ tràn.

### 18.3. Khởi tạo sai phần tử đơn vị

- Nhân số: result = 1 % m.
- Ma trận: ma trận đơn vị.
- Affine: x → x.
- Ánh xạ: p[v] = v.

Một ma trận toàn 0 hoặc affine x → 0 không phải biến đổi “chưa làm gì”.

Trường hợp e = 0 là ca ngắn nhất để phát hiện lỗi này.

### 18.4. Quên chuẩn hóa cơ số hoặc hệ số âm

Trong C++, phần dư âm không thuộc miền đầu ra chuẩn \([0,m-1]\).

Chuẩn hóa a trước vòng lặp. Với affine, chuẩn hóa cả a, b và x trước những phép nhân.

Không sửa bằng trị tuyệt đối hoặc chỉ thêm m vào đầu vào âm chưa lấy phần dư, vì đầu vào có thể nhỏ hơn -m rất nhiều.

### 18.5. Không giảm số mũ hoặc giảm sai

Nếu exponent không đổi, vòng lặp có thể không dừng. Nếu chỉ giảm 1 mỗi lần, đã trở lại số vòng tuyến tính theo e.

Bản nhị phân bỏ một bit mỗi vòng:

~~~cpp
exponent >>= 1;
~~~

Miền exponent không âm giúp phép cập nhật này có ý nghĩa đúng.

### 18.6. Bình phương sai biến

Bản đọc bit thấp lên:

- result nhận base khi bit là 1.
- base tự bình phương.
- exponent chia 2.

Bản đọc bit cao xuống có quy tắc khác. Nếu bình phương result trong bản thấp lên mà vẫn dùng các cập nhật còn lại của bản đó, bất biến có thể bị phá.

Theo dõi một e có nhiều bit như 13 hoặc 45, thay vì chỉ thử e = 1 hay e là lũy thừa của hai.

### 18.7. Giảm e theo m, p-1 hoặc phi(m) không kiểm điều kiện

Các phản ví dụ ở mục 8 cho thấy modulus nguyên tố chưa đủ nếu cơ số chia hết cho modulus, và phi không dùng vô điều kiện cho cơ số không nguyên tố cùng nhau.

Lũy thừa nhanh không cần bước giảm số mũ đó khi e đã vừa kiểu.

### 18.8. Số mũ hoặc mask bit dùng kiểu quá nhỏ

e có thể tới \(10^{18}\), nên int 32 bit không đủ.

Khi tự xây mask bit, `1 << k` bắt đầu bằng int. Với k lớn, phép dịch có thể không hợp lệ theo miền kiểu. Dùng kiểu rộng thích hợp và chỉ dịch với số bit nằm trong miền của kiểu.

Một vòng while dịch chính exponent không âm như mã chính tránh việc phải tự tạo mask ở mỗi bit.

### 18.9. Đảo chiều hợp thành

Nếu compose(F,G) được định nghĩa là F sau G, “làm A rồi B” phải viết compose(B,A).

Chọn một quy ước và ghi ở hàm. Thử hai biến đổi khác nhau như tăng 1 và nhân 2 để kiểm tra, vì bình phương một hàm không phát hiện được việc đảo vai trò hai tham số.

### 18.10. Cho hệ số hằng affine bình phương độc lập

f(x) = ax+b không có f²(x) = a²x+b².

Công thức đúng là:

\[
f^2(x)=a^2x+ab+b.
\]

Nếu mô hình có nhiều tọa độ hoặc nhiều đại lượng tích lũy, suy ra công thức ghép từ một đầu vào tượng trưng trước khi viết mã.

### 18.11. Cập nhật ánh xạ hoặc ma trận ngay trên đầu vào đang đọc

Bình phương một mảng chuyển tại chỗ có thể dùng các giá trị đã đổi và không còn biểu diễn hai bước của cùng một quy tắc cũ.

Dùng bộ đệm kết quả riêng, rồi đổi chỗ sau khi tính xong toàn bộ.

### 18.12. Bỏ chi phí của phép ghép

- Ma trận d×d có phép nhân \(O(d^3)\) theo cách thông thường.
- Ánh xạ V phần tử có phép ghép \(O(V)\).
- Nhân modulo bằng cộng đôi có thêm \(O(\log m)\).
- Nối chuỗi thật có chi phí theo độ dài dữ liệu.

Cận tổng phải là số phép ghép nhân với chi phí ghép, cộng đọc và xuất dữ liệu.

## 19. Bộ ca kiểm thử tập trung

### 19.1. Lũy thừa modulo

| a | e | m | Kết quả | Mục đích |
|---:|---:|---:|---:|---|
| 7 | 0 | 13 | 1 | Tích rỗng |
| 0 | 0 | 7 | 1 | Quy ước 0^0 của bài |
| 0 | 5 | 7 | 0 | Cơ số 0, số mũ dương |
| 7 | 0 | 1 | 0 | Đơn vị được chuẩn hóa |
| -2 | 3 | 5 | 2 | Cơ số âm, số mũ lẻ |
| -2 | 4 | 5 | 1 | Cơ số âm, số mũ chẵn |
| 2 | 10 | 1000 | 24 | Modulus hợp số |
| 3 | 13 | 17 | 12 | Nhiều bit 1 |
| 2 | 4 | 8 | 0 | Không được giảm theo phi vô điều kiện |
| 5 | 4 | 5 | 0 | Không được giảm theo p-1 vô điều kiện |
| 999999999 | 2 | 1000000000 | 1 | Tích lớn trong miền an toàn |

Nên thử thêm e có dạng:

\[
2^k,\quad2^k-1,\quad2^k+1
\]

trong miền hợp lệ.

Các dạng đó kiểm tra:

- Chỉ một bit 1.
- Nhiều bit 1 liên tiếp.
- Hai bit 1 cách xa nhau.

Với a = m-1 và m > 1, kết quả là 1 nếu e chẵn, m-1 nếu e lẻ. Tính chất này cung cấp đáp án rõ cho những số mũ rất lớn.

### 19.2. Biến đổi affine

| Quy tắc | e | x ban đầu | m | Kết quả |
|---|---:|---:|---:|---:|
| x → 2x+1 | 0 | 3 | 1000 | 3 |
| x → 2x+1 | 4 | 3 | 1000 | 63 |
| x → x+5 | 7 | 3 | 11 | 5 |
| x → 0x+5 | 8 | 9 | 11 | 5 |
| x → 0x+5 | 0 | 9 | 11 | 9 |
| x → 3x+1 | 2 | 0 | 8 | 4 |
| x → x-3 | 5 | 2 | 7 | 1 |
| x → x | Rất lớn | 8 | 13 | 8 |
| Bất kỳ hệ số hợp lệ | Bất kỳ e hợp lệ | Bất kỳ x hợp lệ | 1 | 0 |

Các dạng có đáp án công thức đơn giản:

- a = 1: \(x_e=x_0+eb\pmod m\), nhưng phép nhân eb trong hàm đối chứng cũng phải tránh tràn.
- a = 0: nếu e > 0 thì x_e = b modulo m.
- a = 1, b = 0: trạng thái không đổi.
- b = 0: trở về \(x_e=a^ex_0\pmod m\).

### 19.3. Kiểm riêng phép compose

Cho:

\[
A(x)=x+1,\qquad B(x)=2x.
\]

Phải có:

\[
\operatorname{compose}(B,A)=(2,2),
\]

\[
\operatorname{compose}(A,B)=(2,1).
\]

Có thể áp dụng lên x = 3:

- A rồi B cho 8.
- B rồi A cho 7.

Đừng chỉ kiểm compose(F,F). Hai tham số bằng nhau không phân biệt được lỗi đảo chiều.

### 19.4. Các mô hình khác

- Ma trận e = 0 phải trả I.
- Fibonacci ở n = 0, 1, 2 cho 0, 1, 1.
- Hoán vị đồng nhất không đổi với mọi e.
- Một chu trình dài c có kết quả lặp theo e % c.
- Một ánh xạ có điểm cố định phải ở nguyên sau khi đã tới điểm đó.
- Bảng nhảy có e = 0 phải trả vị trí ban đầu.
- Nếu có trạng thái kết thúc, truy vấn nhiều bước hơn chiều dài đường phải theo đúng quy ước “không còn”.

Các ca có e rất lớn kiểm tra số tầng và kiểu số, trong khi ca e nhỏ giúp nhìn trực tiếp chiều ghép.

## 20. Đối chứng với mô phỏng trên số lần nhỏ

### 20.1. Đối chứng POWER

Với e nhỏ:

1. Chuẩn hóa a.
2. Đặt result = 1 % m.
3. Lặp e lần, mỗi lần result = result * a % m.
4. So với powerMod.

Hàm chậm dùng \(O(e)\) nhưng nghĩa rất rõ. Trong miền modulus của bài, phép nhân sau chuẩn hóa vừa long long.

Không đối chứng bằng `pow` số thực, vì cách đó có thể tự sai trên những số chưa quá lớn theo độ dài kiểu nguyên.

### 20.2. Đối chứng AFFINE

Chuẩn hóa x, a, b, rồi mô phỏng:

\[
x\leftarrow(ax+b)\bmod m
\]

e lần.

Sinh e ngắn, ví dụ từ 0 đến 30, cùng modulus nhỏ và hệ số có cả âm. So kết quả với phép lũy thừa cặp.

Dùng riêng một phép kiểm compose(F,G)(x) bằng F(G(x)) cho hai hàm khác nhau để phát hiện sai chiều mà phép lặp cùng một f có thể che.

### 20.3. Các tính chất đại số để kiểm tra

Với u, v không âm, tổng và các phép nhân trung gian còn trong miền an toàn:

\[
a^{u+v}\bmod m
=
(a^u\bmod m)(a^v\bmod m)\bmod m.
\]

\[
a^{2u}\bmod m
=
(a^u\bmod m)^2\bmod m.
\]

Cơ số đồng dư phải cho cùng kết quả:

\[
a\equiv b\pmod m
\implies
a^e\equiv b^e\pmod m.
\]

Với biến đổi F:

\[
F^{u+v}=F^u\circ F^v.
\]

Với ba biến đổi hợp lệ:

\[
\operatorname{compose}(F,\operatorname{compose}(G,H))
=
\operatorname{compose}(\operatorname{compose}(F,G),H).
\]

Các đẳng thức là công cụ kiểm tra; cần tránh tràn trong chính bộ đối chứng khi tính u+v, a+tm hoặc các tích dùng để so.

### 20.4. Các tính chất chưa chứng minh mọi thứ

Một hàm luôn trả 0 có thể thỏa một số đẳng thức nhân nhưng sai với e = 0 hoặc a = 1.

Một phép compose bị đảo chiều vẫn có thể có tính kết hợp và tính đúng khi lặp chỉ một hàm.

Vì thế nên kết hợp:

- Ca có đáp án cố định.
- Mô phỏng trực tiếp nhỏ.
- Kiểm tra chiều bằng hai phép khác nhau.
- Tính chất đại số.
- Kiểm miền số học và kiểu dữ liệu.

Khi phát hiện sai khác, giữ lại bộ tham số ngắn gây lỗi và theo dõi result, base, exponent ở từng vòng.

## 21. Đọc phản hồi của hệ thống chấm

### 21.1. Wrong Answer ở các số lớn

Kiểm tra trước:

- e có được đọc bằng kiểu đủ lớn không?
- Phép nhân có tràn trước modulo không?
- Có giảm số mũ theo một định lý không đủ giả thiết không?
- Có dùng số thực hoặc ép kiểu sau khi phép tính đã sai không?
- Bảng nhảy có đủ bit không?

Một lỗi chỉ xuất hiện trên ca lớn không tự là lỗi độ phức tạp. Tràn số thường cho kết quả nhanh nhưng sai.

### 21.2. Wrong Answer ở biên

Nếu e = 0 sai, kiểm tra đơn vị.

Nếu m = 1 sai, kiểm tra `1 % mod` và mọi giá trị được chuẩn hóa.

Nếu cơ số âm sai, kiểm tra phần dư âm.

Nếu affine đúng với e = 1 nhưng sai e = 2, viết lại F(F(x)) để kiểm công thức hệ số hằng.

Nếu kết quả lệch một bước trong truy hồi, thử trực tiếp trạng thái t = 0, 1, 2 và vị trí điều kiện đầu.

### 21.3. Runtime Error hoặc hành vi không ổn định

Kiểm tra:

- Modulus 0 ngoài hợp đồng.
- Phép dịch quá số bit.
- Chỉ số -1 trong bảng nhảy.
- Nhân ma trận ghi đè đầu vào.
- Lũy thừa đệ quy thiếu trường hợp e = 0.
- Tính trị tuyệt đối của số âm nhỏ nhất khi tự mở rộng miền đầu vào.

Chỉ tăng dung lượng một mảng không sửa được lỗi ý nghĩa chỉ số hoặc phép chia không hợp lệ.

### 21.4. Time Limit Exceeded

Kiểm tra có đang:

- Giảm exponent từng đơn vị.
- Gọi hai lần cùng bài con trong đệ quy.
- Mô phỏng lại toàn bộ chu kỳ e lần.
- Dựng lại bảng nhảy cho từng truy vấn.
- Dùng ma trận quá lớn cho một biến đổi có biểu diễn nhỏ hơn.
- Bỏ qua chi phí lớn của mỗi phép ghép.

Bình phương nhị phân chỉ giúp khi khối gấp đôi được tạo từ một biểu diễn hiệu quả. Nếu mỗi khối lưu toàn bộ lịch sử thao tác, kích thước khối vẫn có thể tăng theo số lần lặp.


## 22. Bài tập tự thực hành

### 22.1. Đề bài

**Bài 1 — Các khối nhị phân.**

1. Viết 45 ở hệ nhị phân.
2. Liệt kê các khối \(a^{2^k}\) được chọn để tạo a^45.
3. Có bao nhiêu vòng lặp trong bản đọc bit thấp lên với e = 45?
4. Tính \(5^{13}\bmod23\) bằng bình phương liên tiếp.
5. Cho biết những giá trị base nào thật sự được nhân vào result trong câu 4.

**Bài 2 — Trường hợp biên và giảm số mũ.**

Tính:

1. \(0^0\bmod7\) theo quy ước bài.
2. \(9^0\bmod1\).
3. \((-3)^5\bmod7\).
4. \(2^4\bmod8\).
5. Giải thích vì sao giảm số mũ câu 4 modulo \(\varphi(8)=4\) cho kết quả sai.

**Bài 3 — Lặp affine.**

Cho:

\[
f(x)=3x+2\pmod{17}.
\]

1. Tìm cặp hệ số của f², f⁴, f⁵.
2. Từ x0 = 4, tìm x5.
3. Đối chiếu bằng năm bước mô phỏng.
4. Nếu chỉ bình phương b độc lập cùng a, hệ số hằng của f² bị sai thế nào?

**Bài 4 — Một chu kỳ gồm hai thao tác.**

Cho:

\[
A(x)=x+1,\qquad B(x)=2x.
\]

Một chu kỳ làm A trước, B sau. Từ x0 = 0, lặp ba chu kỳ, chưa cần lấy modulo.

1. Hàm F của một chu kỳ là gì?
2. F³ có hệ số gì?
3. Giá trị cuối là bao nhiêu?
4. Nếu nhầm chu kỳ thành A sau B, giá trị cuối là bao nhiêu?

**Bài 5 — Tổng cấp số nhân không chia modulo.**

Tính:

\[
3^4\bmod8
\]

và:

\[
1+3+3^2+3^3\bmod8
\]

bằng cặp khối (P,S).

1. Ghi khối dài 1, 2, 4.
2. Tại sao không dùng nghịch đảo của 3-1 modulo 8?
3. Nếu muốn tổng tới \(3^4\), phải thêm số hạng nào?

**Bài 6 — Lũy thừa hoán vị.**

Cho:

\[
p=[2,0,1,4,3],
\]

mang nghĩa vật ở v chuyển tới p[v].

1. Phân rã chu trình.
2. Tính p² và p^10.
3. Tính p^0.
4. Nếu thay cách hiểu bằng newArray[v] = oldArray[p[v]], tại sao cần đọc lại chiều di chuyển của vật?

**Bài 7 — Xác định điều kiện dùng bình phương.**

Đánh giá:

1. Phép ghép cần có tính giao hoán để dùng lũy thừa nhanh.
2. Tính kết hợp và đơn vị đủ để tính lặp một đối tượng theo số mũ không âm.
3. Một hàm x → x-c không thể lũy thừa nhanh vì phép trừ không kết hợp.
4. Modulus hợp số không được dùng với powerMod.
5. Nếu một phép nhân ma trận tốn \(O(d^3)\), lũy thừa ma trận vẫn chỉ tốn \(O(\log e)\) tổng thời gian.
6. Với hai hệ số đầu vào cỡ \(10^{18}\), lấy modulo sau khi nhân trực tiếp luôn an toàn trong long long.
7. Số phép ghép \(O(\log e)\) không tự đảm bảo tổng thời gian \(O(\log e)\).

### 22.2. Gợi ý

- Bài 1: 45 = 32+8+4+1.
- Bài 2: chuẩn hóa cơ số âm, và tách số mũ 0 khỏi số mũ dương.
- Bài 3: compose(F,F) có hệ số hằng ab+b.
- Bài 4: “A rồi B” là B(A(x)).
- Bài 5: ghép hai khối k bằng \(S_{2k}=S_k+P_kS_k\).
- Bài 6: mỗi chu trình chỉ cần số bước lấy modulo độ dài chu trình.
- Bài 7: phép trừ số học khác với hợp thành các hàm có chứa phép trừ.

### 22.3. Lời giải đối chiếu

**Bài 1.**

\[
45=(101101)_2=32+8+4+1.
\]

Các bit được chọn là 0, 2, 3, 5, ứng với:

\[
a^1,\ a^4,\ a^8,\ a^{32}.
\]

45 có 6 bit nên vòng while chạy 6 lần.

Với cơ số 5 modulo 23:

\[
5^1\equiv5,
\]

\[
5^2\equiv25\equiv2,
\]

\[
5^4\equiv2^2=4,
\]

\[
5^8\equiv4^2=16.
\]

Vì 13 = 8+4+1:

\[
5^{13}
\equiv16\cdot4\cdot5
\equiv21\pmod{23}.
\]

Trong bản đọc bit thấp lên, các base được nhân vào result theo thứ tự là 5, 4, 16. Base 2 ứng với bit thấp của số mũ còn lại bằng 0 nên không được tích lũy.

**Bài 2.**

1. \(0^0\bmod7=1\) theo tích rỗng của bài.
2. \(9^0\bmod1=0\).
3. \((-3)^5=-243\), chuẩn hóa modulo 7 được 2.
4. \(2^4=16\equiv0\pmod8\).
5. Giảm 4 modulo 4 thành 0 sẽ tính \(2^0\bmod8=1\). Sai vì \(\gcd(2,8)\ne1\), nên không thỏa giả thiết Euler.

**Bài 3.**

\[
f^2(x)=9x+8\pmod{17}.
\]

Bình phương tiếp:

\[
f^4(x)=81x+80
\equiv13x+12\pmod{17}.
\]

Ghép thêm f:

\[
f^5(x)=3(13x+12)+2
=39x+38
\equiv5x+4\pmod{17}.
\]

Từ x0 = 4:

\[
x_5=5\cdot4+4=24\equiv7\pmod{17}.
\]

Mô phỏng:

~~~text
4 -> 14 -> 10 -> 15 -> 13 -> 7
~~~

Nếu bình phương b = 2 độc lập, sẽ lấy hằng số 4 thay vì đúng 8 cho f². Phần hằng của bước trước cũng bị nhân với a ở bước sau.

**Bài 4.**

Một chu kỳ:

\[
F(x)=B(A(x))=2x+2.
\]

\[
F^2(x)=4x+6,
\]

\[
F^3(x)=8x+14.
\]

Từ 0, kết quả là 14.

Nếu đảo chu kỳ thành:

\[
G(x)=A(B(x))=2x+1,
\]

thì:

\[
G^3(x)=8x+7,
\]

từ 0 cho 7. Hai câu trả lời khác nhau dù mỗi chu kỳ đều dùng một phép cộng 1 và một phép nhân 2.

**Bài 5.**

Khối dài 1:

\[
(P_1,S_1)=(3,1).
\]

Khối dài 2:

\[
P_2=3^2\bmod8=1,
\]

\[
S_2=1+3\cdot1=4\bmod8.
\]

Khối dài 4:

\[
P_4=1^2=1,
\]

\[
S_4=4+1\cdot4=8\equiv0\pmod8.
\]

Không có nghịch đảo của 2 modulo 8 vì gcd(2,8) = 2.

Muốn tổng từ \(3^0\) tới \(3^4\), thêm \(P_4=1\), nên tổng mới bằng 1 modulo 8.

**Bài 6.**

Các chu trình:

~~~text
0 -> 2 -> 1 -> 0
3 -> 4 -> 3
~~~

Hai bước:

\[
p^2=[1,2,0,3,4].
\]

Mười bước:

- Trên chu trình dài 3, 10 % 3 = 1.
- Trên chu trình dài 2, 10 % 2 = 0.

Do đó:

\[
p^{10}=[2,0,1,3,4].
\]

Không bước nào:

\[
p^0=[0,1,2,3,4].
\]

Với công thức lấy nguồn, phần tử cũ ở v xuất hiện tại đích i sao cho p[i] = v. Đó là chiều nghịch đảo của hoán vị di chuyển đã nêu, nên phải xác định đúng mô hình trước khi đọc đáp án.

**Bài 7.**

1. **Sai.** Không cần giao hoán.
2. **Đúng.** Đó là cấu trúc đại số cần cho khung lũy thừa không âm.
3. **Sai.** Hợp thành hàm có tính kết hợp; x → x-c là affine và có thể lặp bằng ghép khối. Việc phép trừ hai số không kết hợp không cản cách biểu diễn hàm.
4. **Sai.** PowerMod dùng được với mọi modulus dương trong cận phép nhân an toàn.
5. **Sai.** Cận thông thường là \(O(d^3\log(e+1))\), cộng xử lý cơ sở.
6. **Sai.** Tích cỡ \(10^{36}\) vượt long long trước modulo. Cần chuẩn hóa và một phép nhân an toàn theo cận modulus.
7. **Đúng.** Còn phải nhân với chi phí ghép và tính kích thước đầu ra.

## 23. Quy trình nhận diện và triển khai

1. Xác định đối tượng đang lặp: số, hàm, ma trận, hoán vị hay một khối có thống kê.
2. Viết công thức ghép hai khối và kiểm tra tính kết hợp.
3. Chọn phần tử đơn vị để xử lý số lần lặp 0.
4. Ghi rõ chiều ghép khi các đối tượng là biến đổi.
5. Chọn kiểu cho số mũ và số tầng theo bit lớn nhất của giới hạn.
6. Với modulo, chuẩn hóa đầu vào và chứng minh phép nhân/cộng trung gian không tràn.
7. Áp dụng bình phương nhị phân, giữ một bất biến rõ ràng.
8. Tính cả chi phí phép ghép, bộ nhớ và đầu ra.
9. Không giảm số mũ hoặc chia modulo khi chưa có đủ giả thiết.
10. Đối chiếu với mô phỏng vài bước và các ca e = 0, m = 1, hệ số âm.

Hai công thức chia đôi:

\[
\boxed{x^{2q}=(x^q)^2}
\]

và:

\[
\boxed{x^{2q+1}=(x^q)^2x}
\]

là nền của kỹ thuật. Khi một khối thao tác dài có thể được biểu diễn gọn và ghép hiệu quả, cùng ý tưởng biến số lần lặp rất lớn thành một số khối theo bit. Tính đúng phụ thuộc vào ý nghĩa của khối, đơn vị, chiều ghép và số học của phép ghép được dùng.
