# Hệ đồng dư và định lý phần dư Trung Hoa

Trong chương **Số học và đồng dư**, bài học này trình bày cách giải một hệ gồm nhiều điều kiện đồng dư và cách định lý phần dư Trung Hoa bảo đảm nghiệm tồn tại, đồng thời xác định nghiệm duy nhất theo một môđun thích hợp. Ý tưởng cốt lõi là ghép nhiều thông tin về phần dư thành một lớp đồng dư chung, thay vì tìm kiếm từng số nguyên một cách thử sai.

Bài học thuộc mô-đun `COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS`. Mô-đun xây nền tảng toán học cho khoa học máy tính qua logic, tập hợp, quan hệ, hàm, chứng minh, quy nạp và toán rời rạc; đồng thời rèn khả năng lập luận về tính đúng đắn, phân tích tăng trưởng thuật toán và mô hình hóa vấn đề bằng ký hiệu, cấu trúc toán học. Hệ đồng dư xuất hiện trong số học máy tính, biểu diễn số, tính toán modulo, đồng bộ chu kỳ, kiểm tra tính nhất quán và một số thuật toán mật mã.

Sau bài học, người học có thể:

- Diễn giải hệ đồng dư như tập các ràng buộc về phần dư của cùng một số nguyên.
- Phát biểu định lý phần dư Trung Hoa cho các môđun đôi một nguyên tố cùng nhau.
- Tính nghiệm bằng cách dựng các hệ số nghịch đảo modulo.
- Chứng minh nghiệm duy nhất theo modulo tích các môđun.
- Giải hệ hai đồng dư có môđun không nguyên tố cùng nhau bằng điều kiện ước chung lớn nhất.
- Nhận biết hệ đồng dư vô nghiệm và xác định môđun của nghiệm trong trường hợp tổng quát.
- Cài đặt quy trình giải bằng thuật toán Euclid mở rộng và phép toán modulo.
- Áp dụng hệ đồng dư để tái dựng số và kết hợp các chu kỳ.

## 1. Ôn lại phép đồng dư

Cho số nguyên `n>0`. Hai số nguyên `a` và `b` được gọi là **đồng dư modulo `n`**, ký hiệu:

\[
a\equiv b\pmod n,
\]

nếu `n` chia hết hiệu `a-b`, hay:

\[
n\mid(a-b).
\]

Điều này tương đương với việc `a` và `b` có cùng số dư khi chia cho `n`.

Ví dụ:

\[
23\equiv 2\pmod 7,
\]

vì `23-2=21` chia hết cho 7.

Một lớp đồng dư modulo `n` gồm tất cả số nguyên có cùng phần dư. Ta có thể chọn đại diện là một trong các số `0,1,...,n-1`. Do đó mọi số nguyên đều thuộc đúng một trong `n` lớp đồng dư modulo `n`.

Các phép cộng, trừ và nhân bảo toàn đồng dư:

\[
a\equiv b\pmod n,\quad c\equiv d\pmod n
\]

thì:

\[
a+c\equiv b+d\pmod n,
\]

\[
a-c\equiv b-d\pmod n,
\]

\[
ac\equiv bd\pmod n.
\]

Nhờ các tính chất này, ta có thể biến đổi một hệ đồng dư bằng đại số modulo mà vẫn giữ nguyên tập nghiệm.

## 2. Hệ đồng dư là gì?

Một **hệ đồng dư** là một tập các điều kiện đồng dư mà cùng một số nguyên `x` phải thỏa mãn. Ví dụ:

\[
\begin{cases}
x\equiv 2\pmod 3,\\
x\equiv 3\pmod 5,\\
x\equiv 2\pmod 7.
\end{cases}
\]

Ta cần tìm số nguyên `x` có phần dư 2 khi chia cho 3, phần dư 3 khi chia cho 5 và phần dư 2 khi chia cho 7.

Mỗi phương trình đồng dư xác định một lớp số nguyên:

- `x ≡ 2 (mod 3)` nghĩa là `x` thuộc lớp `2 mod 3`.
- `x ≡ 3 (mod 5)` nghĩa là `x` thuộc lớp `3 mod 5`.
- `x ≡ 2 (mod 7)` nghĩa là `x` thuộc lớp `2 mod 7`.

Nghiệm của hệ là số nguyên nằm đồng thời trong tất cả các lớp đó. Nếu tìm được một nghiệm `x₀`, các nghiệm khác có thể là `x₀` cộng hoặc trừ một bội thích hợp của các môđun.

## 3. Định lý phần dư Trung Hoa

**Định lý phần dư Trung Hoa** (*Chinese Remainder Theorem*, CRT) phát biểu:

Cho các số nguyên dương `n₁,n₂,...,nₖ` đôi một nguyên tố cùng nhau, nghĩa là:

\[
\gcd(n_i,n_j)=1\quad\text{với mọi }i\ne j.
\]

Với mọi số nguyên `a₁,a₂,...,aₖ`, hệ:

\[
\begin{cases}
x\equiv a_1\pmod{n_1},\\
x\equiv a_2\pmod{n_2},\\
\quad\vdots\\
x\equiv a_k\pmod{n_k}
\end{cases}
\]

có nghiệm và nghiệm là duy nhất modulo tích:

\[
N=n_1n_2\cdots n_k.
\]

Nói cách khác, tồn tại một lớp đồng dư modulo `N` chứa tất cả nghiệm của hệ. Nếu `x₀` là một nghiệm, thì mọi nghiệm nguyên có dạng:

\[
x=x_0+tN,\qquad t\in\mathbb Z.
\]

Điều kiện đôi một nguyên tố cùng nhau bảo đảm định lý đúng với mọi bộ phần dư. Nếu các môđun không đôi một nguyên tố cùng nhau, hệ vẫn có thể có nghiệm, nhưng cần kiểm tra điều kiện tương thích giữa các phần dư.

## 4. Ví dụ trực quan: giải hệ ba đồng dư

Xét:

\[
\begin{cases}
x\equiv 2\pmod 3,\\
x\equiv 3\pmod 5,\\
x\equiv 2\pmod 7.
\end{cases}
\]

Các môđun `3`, `5`, `7` đôi một nguyên tố cùng nhau. Tích của chúng là:

\[
N=3\cdot5\cdot7=105.
\]

Thử các số có dạng `2,5,8,11,...` để thỏa điều kiện đầu tiên, rồi kiểm tra tiếp hai điều kiện còn lại, ta tìm được `23`:

\[
23\equiv2\pmod3,
\]

\[
23\equiv3\pmod5,
\]

\[
23\equiv2\pmod7.
\]

Theo CRT, nghiệm duy nhất modulo 105 là:

\[
\boxed{x\equiv23\pmod{105}.}
\]

Do đó mọi nghiệm nguyên là `23+105t` với `t∈ℤ`. Ví dụ kiểm tra trực tiếp giúp hiểu kết quả; các phần sau trình bày cách dựng nghiệm có hệ thống mà không cần thử từng số.

## 5. Công thức dựng nghiệm bằng CRT

Với các môđun đôi một nguyên tố cùng nhau `n₁,...,nₖ`, đặt:

\[
N=n_1n_2\cdots n_k,
\qquad
N_i=\frac{N}{n_i}.
\]

Vì các môđun đôi một nguyên tố cùng nhau, ta có:

\[
\gcd(N_i,n_i)=1.
\]

Do đó tồn tại nghịch đảo modulo của `Nᵢ` theo môđun `nᵢ`. Ký hiệu `uᵢ` là số thỏa:

\[
N_i u_i\equiv1\pmod{n_i}.
\]

Ta dựng:

\[
x_0=\sum_{i=1}^{k}a_iN_i u_i.
\]

Sau đó có thể lấy phần dư của `x₀` modulo `N` để nhận đại diện trong khoảng `0≤x₀<N`.

### Vì sao công thức đúng?

Xét công thức modulo một môđun bất kỳ `nⱼ`.

- Với số hạng có chỉ số `i≠j`, `Nᵢ=N/nᵢ` chứa thừa số `nⱼ`, vì vậy `Nᵢ≡0 (mod nⱼ)`.
- Với số hạng có chỉ số `i=j`, ta đã chọn `uⱼ` sao cho `Nⱼuⱼ≡1 (mod nⱼ)`.

Vì thế:

\[
x_0=\sum_{i=1}^{k}a_iN_i u_i
\equiv a_j\pmod{n_j}.
\]

Điều này đúng với mọi `j`, nên `x₀` thỏa toàn bộ hệ.

### Vì sao nghiệm duy nhất modulo `N`?

Giả sử `x` và `y` đều là nghiệm. Khi đó với mọi `i`:

\[
x\equiv a_i\equiv y\pmod{n_i},
\]

nên `nᵢ | (x-y)`. Vì các `nᵢ` đôi một nguyên tố cùng nhau, tích `N` cũng chia hết `x-y`:

\[
N\mid(x-y).
\]

Do đó `x≡y (mod N)`. Như vậy hai nghiệm bất kỳ thuộc cùng một lớp đồng dư modulo `N`; nghiệm là duy nhất theo môđun này.

## 6. Tính nghiệm bằng công thức: ví dụ modulo 3, 5 và 7

Trở lại hệ:

\[
\begin{cases}
x\equiv2\pmod3,\\
x\equiv3\pmod5,\\
x\equiv2\pmod7.
\end{cases}
\]

Ta có `N=105`. Các thành phần:

\[
N_1=105/3=35,\quad
N_2=105/5=21,\quad
N_3=105/7=15.
\]

Tìm nghịch đảo:

| Môđun `nᵢ` | `Nᵢ` | `Nᵢ mod nᵢ` | Nghịch đảo `uᵢ` |
|---:|---:|---:|---:|
| 3 | 35 | 2 | 2, vì `2·2 ≡ 1 (mod 3)` |
| 5 | 21 | 1 | 1, vì `1·1 ≡ 1 (mod 5)` |
| 7 | 15 | 1 | 1, vì `1·1 ≡ 1 (mod 7)` |

Áp dụng công thức:

\[
\begin{aligned}
x_0
&=2\cdot35\cdot2+3\cdot21\cdot1+2\cdot15\cdot1\\
&=140+63+30\\
&=233.
\end{aligned}
\]

Rút gọn modulo `105`:

\[
233\equiv23\pmod{105}.
\]

Vậy nghiệm là:

\[
\boxed{x\equiv23\pmod{105}.}
\]

## 7. Tìm nghịch đảo modulo bằng thuật toán Euclid mở rộng

Trong công thức CRT, ta cần tìm `u` sao cho:

\[
a\cdot u\equiv1\pmod n.
\]

Nghịch đảo modulo `a⁻¹ mod n` tồn tại khi và chỉ khi:

\[
\gcd(a,n)=1.
\]

Thuật toán Euclid mở rộng tìm các số nguyên `s,t` sao cho:

\[
as+nt=\gcd(a,n).
\]

Nếu `gcd(a,n)=1`, ta có:

\[
as+nt=1\quad\Rightarrow\quad as\equiv1\pmod n.
\]

Vì vậy `s mod n` là nghịch đảo của `a` modulo `n`.

### Ví dụ tìm nghịch đảo

Tìm nghịch đảo của `35` modulo `3`. Vì `35≡2 (mod 3)` và `2·2=4≡1 (mod 3)`, nghịch đảo là `2`.

Với ví dụ lớn hơn, tìm nghịch đảo của `11` modulo `26`:

\[
26=2\cdot11+4,
\]

\[
11=2\cdot4+3,
\]

\[
4=1\cdot3+1.
\]

Thế ngược:

\[
1=4-3=4-(11-2\cdot4)=3\cdot4-11,
\]

\[
1=3(26-2\cdot11)-11=3\cdot26-7\cdot11.
\]

Do đó:

\[
-7\cdot11\equiv1\pmod{26},
\]

nên nghịch đảo của `11` modulo `26` là `-7 mod 26 = 19`.

Kiểm tra:

\[
11\cdot19=209=8\cdot26+1.
\]

## 8. Hệ hai đồng dư với môđun không nguyên tố cùng nhau

CRT dạng cơ bản yêu cầu các môđun đôi một nguyên tố cùng nhau. Với hai môđun `m,n` bất kỳ, hệ:

\[
\begin{cases}
x\equiv a\pmod m,\\
x\equiv b\pmod n
\end{cases}
\]

có nghiệm khi và chỉ khi:

\[
\boxed{a\equiv b\pmod{\gcd(m,n)}.}
\]

Nói cách khác, nếu `d=gcd(m,n)` thì cần `d | (b-a)`. Khi điều kiện này đúng, nghiệm là duy nhất modulo:

\[
\operatorname{lcm}(m,n)=\frac{mn}{d}.
\]

### Chứng minh điều kiện cần

Nếu `x` là nghiệm thì:

\[
x\equiv a\pmod m,\qquad x\equiv b\pmod n.
\]

Vì `d` chia hết `m` và `n`, từ hai đồng dư suy ra:

\[
x\equiv a\pmod d,\qquad x\equiv b\pmod d.
\]

Do đó `a≡b (mod d)`, tức `d | (b-a)`.

### Chứng minh điều kiện đủ và cách giải

Viết `x=a+mt`. Thay vào đồng dư thứ hai:

\[
a+mt\equiv b\pmod n,
\]

nên:

\[
mt\equiv b-a\pmod n.
\]

Đặt `d=gcd(m,n)`. Nếu `d | (b-a)`, chia cả hệ số và môđun cho `d`:

\[
\frac md t\equiv\frac{b-a}{d}\pmod{\frac nd}.
\]

Vì `gcd(m/d,n/d)=1`, hệ số `m/d` có nghịch đảo modulo `n/d`. Do đó tìm được `t`, và từ đó tìm được `x`. Hai nghiệm bất kỳ phải sai khác một bội của cả `m` lẫn `n`, tức sai khác một bội của `lcm(m,n)`, nên nghiệm duy nhất modulo bội chung nhỏ nhất.

## 9. Ví dụ hệ có môđun không nguyên tố cùng nhau nhưng vẫn có nghiệm

Xét:

\[
\begin{cases}
x\equiv2\pmod6,\\
x\equiv5\pmod9.
\end{cases}
\]

Ta có:

\[
d=\gcd(6,9)=3.
\]

Hai phần dư tương thích vì `2≡5 (mod 3)`. Ta giải bằng cách đặt:

\[
x=2+6t.
\]

Thay vào điều kiện modulo 9:

\[
2+6t\equiv5\pmod9
\]

\[
6t\equiv3\pmod9.
\]

Chia cho 3:

\[
2t\equiv1\pmod3.
\]

Nghịch đảo của 2 modulo 3 là 2, nên:

\[
t\equiv2\pmod3.
\]

Đặt `t=2+3k`, suy ra:

\[
x=2+6(2+3k)=14+18k.
\]

Vậy:

\[
\boxed{x\equiv14\pmod{18}.}
\]

Kiểm tra: `14 mod 6 = 2`, `14 mod 9 = 5`. Mọi nghiệm khác sai khác `14` một bội của `18=lcm(6,9)`.

## 10. Ví dụ hệ vô nghiệm

Xét:

\[
\begin{cases}
x\equiv1\pmod6,\\
x\equiv2\pmod9.
\end{cases}
\]

Ta vẫn có `gcd(6,9)=3`, nhưng:

\[
1\not\equiv2\pmod3.
\]

Nếu một số `x` thỏa hệ, từ điều kiện thứ nhất ta phải có `x≡1 (mod 3)`; từ điều kiện thứ hai lại phải có `x≡2 (mod 3)`. Một số không thể đồng thời có hai phần dư khác nhau modulo 3. Vì vậy hệ vô nghiệm.

Ví dụ này cho thấy không thể áp dụng công thức CRT cơ bản cho các môđun bất kỳ mà bỏ qua điều kiện tương thích.

## 11. Dạng tổng quát với nhiều môđun không đôi một nguyên tố cùng nhau

Xét hệ:

\[
x\equiv a_i\pmod{n_i},\qquad i=1,2,\ldots,k.
\]

Với các môđun dương bất kỳ, hệ có nghiệm khi và chỉ khi mọi cặp điều kiện tương thích:

\[
\boxed{a_i\equiv a_j\pmod{\gcd(n_i,n_j)}
\quad\text{với mọi }i,j.}
\]

Nếu có nghiệm, nghiệm duy nhất modulo bội chung nhỏ nhất của tất cả môđun:

\[
L=\operatorname{lcm}(n_1,n_2,\ldots,n_k).
\]

Có thể giải hệ nhiều môđun bằng cách kết hợp lần lượt hai đồng dư:

1. Giải hai điều kiện đầu để thu được một đồng dư tương đương modulo `lcm(n₁,n₂)`.
2. Kết hợp đồng dư vừa thu được với điều kiện thứ ba.
3. Tiếp tục cho đến khi đã xử lý tất cả điều kiện.

Ở mỗi bước phải kiểm tra điều kiện ước chung lớn nhất. Nếu không thỏa, hệ ban đầu vô nghiệm. Nếu mọi bước đều thành công, kết quả cuối cùng là một đồng dư modulo bội chung nhỏ nhất của tất cả môđun.

Với nhiều môđun, cách kết hợp tuần tự là phương pháp tính toán trực tiếp dễ triển khai. Điều kiện tương thích từng cặp là tiêu chuẩn tồn tại tổng quát; không được thay nó bằng giả thiết các môđun phải đôi một nguyên tố cùng nhau, vì điều đó chỉ là điều kiện đủ đơn giản của định lý cơ bản.

## 12. Thuật toán giải hệ đồng dư

Với các môđun đôi một nguyên tố cùng nhau, có thể triển khai công thức CRT như sau:

```text
chineseRemainder(residues, moduli):
    N = tích tất cả moduli
    x = 0

    for i từ 1 đến k:
        Ni = N / moduli[i]
        ui = nghịch đảo modulo của Ni theo moduli[i]
        x = x + residues[i] * Ni * ui

    return x mod N
```

Nghịch đảo `uᵢ` được tìm bằng thuật toán Euclid mở rộng. Điều kiện môđun đôi một nguyên tố cùng nhau bảo đảm mỗi nghịch đảo đều tồn tại.

Với môđun không đôi một nguyên tố cùng nhau, có thể dùng thuật toán kết hợp từng cặp:

```text
combine(a, m, b, n):
    d = gcd(m, n)
    if (b - a) is not divisible by d:
        return NO_SOLUTION

    m1 = m / d
    n1 = n / d
    delta = (b - a) / d
    t = delta * inverse(m1 modulo n1) modulo n1

    modulus = m * n1
    result = (a + m * t) modulo modulus
    return (result, modulus)
```

Trong trường hợp `n1=1`, điều kiện thứ hai đã được suy ra từ điều kiện thứ nhất sau khi xét ước chung; có thể chọn `t=0` và giữ môđun kết quả bằng `m`. Khi cài đặt tổng quát, cần xử lý riêng trường hợp này để tránh gọi hàm nghịch đảo modulo 1 theo một quy ước thư viện không hỗ trợ.

Để giải hệ nhiều điều kiện, khởi tạo nghiệm hiện tại từ điều kiện đầu tiên rồi gọi `combine` với từng điều kiện kế tiếp. Sau mỗi bước, môđun hiện tại là bội chung nhỏ nhất của các môđun đã kết hợp.

## 13. Độ phức tạp và lưu ý khi cài đặt

Với `k` môđun đôi một nguyên tố cùng nhau, công thức CRT cần:

- Tính tích `N`.
- Thực hiện `k` phép chia để lấy `Nᵢ`.
- Tìm `k` nghịch đảo modulo bằng Euclid mở rộng.
- Tính tổng có `k` số hạng và rút gọn modulo `N`.

Số phép toán số học là tuyến tính theo `k` nếu xem phép toán số nguyên là đơn vị. Trong thực tế, chi phí phụ thuộc vào số bit của các môđun và số trung gian; số nguyên có thể lớn hơn nhiều so với kích thước từng môđun ban đầu.

Một số lưu ý:

- Chuẩn hóa phần dư về khoảng `0≤aᵢ<nᵢ` để kết quả dễ đọc, nhưng phần dư âm vẫn có thể được xử lý bằng modulo chuẩn hóa.
- Dùng số nguyên đủ rộng hoặc số nguyên độ chính xác tùy ý để tránh tràn khi tính tích `N` và tổng CRT.
- Không dùng phép chia nguyên thông thường để thay cho phép chia modulo nếu chưa chứng minh tính chia hết.
- Chỉ tính nghịch đảo modulo khi ước chung lớn nhất bằng 1.
- Kiểm tra lại nghiệm cuối bằng cách thế vào tất cả đồng dư ban đầu.
- Với môđun lớn, nên rút gọn các tích modulo từng bước để giới hạn kích thước số trung gian.

## 14. Ứng dụng của định lý phần dư Trung Hoa

### 14.1. Tái dựng số từ các phần dư

Giả sử biết một số nguyên `x` nằm trong khoảng `0≤x<N`, đồng thời biết phần dư của nó theo các môđun đôi một nguyên tố cùng nhau. CRT cho phép tái dựng duy nhất `x` trong khoảng đó.

Ví dụ, nếu biết:

\[
x\equiv2\pmod3,\quad
x\equiv3\pmod5,\quad
x\equiv2\pmod7,
\]

thì số duy nhất trong `[0,105)` thỏa mãn là `23`.

### 14.2. Kết hợp chu kỳ

Một sự kiện lặp lại mỗi `m` đơn vị thời gian có thể được mô tả bằng điều kiện `t≡a (mod m)`. Một sự kiện khác lặp lại mỗi `n` đơn vị có thể được mô tả bằng `t≡b (mod n)`. Giải hệ đồng dư tìm thời điểm hai điều kiện cùng đúng.

Nếu `m,n` nguyên tố cùng nhau, luôn có một lớp thời điểm trùng nhau modulo `mn`. Nếu không, cần kiểm tra hai phần dư có đồng ý modulo `gcd(m,n)` hay không. Nếu không đồng ý, hai chu kỳ không bao giờ cùng đạt các pha đã chỉ định.

### 14.3. Tính toán số học modulo

Khi môđun lớn được phân tích thành các thừa số đôi một nguyên tố cùng nhau, có thể thực hiện phép tính riêng theo từng môđun nhỏ rồi kết hợp kết quả bằng CRT. Điều này có thể giảm chi phí của một số phép tính số nguyên lớn.

### 14.4. Mật mã và tính toán hiệu quả

Một số hệ mật mã và thuật toán số học sử dụng CRT để tăng tốc phép tính modulo một hợp số. Chẳng hạn, trong một số triển khai RSA, phép lũy thừa modulo được thực hiện riêng theo các thừa số nguyên tố rồi kết hợp kết quả. Việc triển khai thực tế cần xử lý thêm vấn đề an toàn, kiểm tra lỗi và rò rỉ thông tin thời gian; định lý số học chỉ cung cấp cơ sở toán học cho bước kết hợp.

## 15. Những lỗi thường gặp

| Lỗi | Vì sao sai hoặc chưa đủ? | Cách khắc phục |
|---|---|---|
| Áp dụng CRT cơ bản cho môđun bất kỳ | Định lý dạng cơ bản yêu cầu các môđun đôi một nguyên tố cùng nhau | Kiểm tra điều kiện đôi một nguyên tố cùng nhau hoặc dùng CRT tổng quát |
| Nghĩ hệ có môđun chung lớn hơn 1 luôn vô nghiệm | Các phần dư vẫn có thể tương thích modulo ước chung | Kiểm tra `a≡b (mod gcd(m,n))` |
| Quên chứng minh nghiệm duy nhất | Tìm được một nghiệm chưa xác định các nghiệm khác | Chứng minh hiệu hai nghiệm chia hết mọi môđun và do đó chia hết tích hoặc bội chung nhỏ nhất |
| Tìm nghịch đảo khi hai số không nguyên tố cùng nhau | Nghịch đảo modulo không tồn tại | Kiểm tra `gcd(a,n)=1` trước |
| Nhầm tích môđun với bội chung nhỏ nhất trong trường hợp tổng quát | Khi môđun không đôi một nguyên tố cùng nhau, tích có thể lớn hơn nhiều so với chu kỳ nghiệm | Dùng `lcm` của các môđun |
| Chia một đồng dư cho số không có điều kiện | Có thể làm thay đổi tập nghiệm | Chỉ chia cả hệ số và môđun khi ước chung chia hết phần dư; sau đó kiểm tra môđun mới |
| Dùng số nguyên có độ rộng không đủ | Tích và tổng trung gian có thể tràn | Dùng kiểu số đủ rộng hoặc số nguyên tùy ý, rút gọn modulo từng bước |
| Không kiểm tra nghiệm cuối | Lỗi tính nghịch đảo hoặc chuẩn hóa phần dư có thể không được phát hiện | Thế nghiệm vào từng đồng dư ban đầu |

## 16. Quy trình giải một hệ đồng dư

Khi gặp hệ:

\[
x\equiv a_i\pmod{n_i},\qquad i=1,\ldots,k,
\]

hãy thực hiện:

1. **Chuẩn hóa dữ liệu:** đưa các môđun về số nguyên dương và chuẩn hóa phần dư nếu cần.
2. **Kiểm tra môđun:** xác định chúng có đôi một nguyên tố cùng nhau không.
3. **Nếu đôi một nguyên tố cùng nhau:** áp dụng CRT cơ bản, tính `N`, `Nᵢ` và nghịch đảo `uᵢ`.
4. **Nếu không đôi một nguyên tố cùng nhau:** kiểm tra điều kiện tương thích modulo các ước chung; kết hợp từng cặp bằng Euclid mở rộng.
5. **Tính nghiệm đại diện:** rút gọn nghiệm theo tích hoặc bội chung nhỏ nhất tương ứng.
6. **Xác định toàn bộ nghiệm:** viết `x=x₀+tM`, trong đó `M` là môđun duy nhất của nghiệm.
7. **Kiểm chứng:** thay `x₀` vào từng điều kiện đồng dư ban đầu.

Trước khi kết luận, tự hỏi:

- Các môđun có dương không?
- Điều kiện đôi một nguyên tố cùng nhau có thực sự đúng không?
- Nếu môđun có ước chung, các phần dư có tương thích theo ước chung đó không?
- Nghịch đảo modulo đã được tính với điều kiện gcd bằng 1 chưa?
- Môđun của nghiệm là tích hay bội chung nhỏ nhất?
- Kết quả đã được kiểm tra lại trên toàn bộ hệ chưa?

## 17. Ghi nhớ

- Hệ đồng dư yêu cầu cùng một số nguyên thỏa nhiều điều kiện về phần dư.
- Nếu các môđun đôi một nguyên tố cùng nhau, CRT bảo đảm tồn tại nghiệm duy nhất modulo tích các môđun.
- Công thức CRT dựng nghiệm bằng `Nᵢ=N/nᵢ` và nghịch đảo `uᵢ` sao cho `Nᵢuᵢ≡1 (mod nᵢ)`.
- Nghịch đảo modulo tồn tại khi và chỉ khi hai số nguyên tố cùng nhau; có thể tìm bằng thuật toán Euclid mở rộng.
- Với hai môđun bất kỳ, hệ có nghiệm khi và chỉ khi hai phần dư đồng dư modulo ước chung lớn nhất của hai môđun.
- Khi có nghiệm với môđun không nguyên tố cùng nhau, nghiệm duy nhất modulo bội chung nhỏ nhất.
- Với nhiều môđun bất kỳ, có thể kết hợp từng cặp và kiểm tra tương thích ở mỗi bước.
- CRT giúp tái dựng số, kết hợp chu kỳ và tăng hiệu quả một số phép tính số học modulo.
