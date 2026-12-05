# Định lý Fermat nhỏ, định lý Euler và giả thiết áp dụng

Trong số học modulo, lũy thừa của một số có thể có giá trị rất lớn, nhưng phần dư của nó thường tuân theo những quy luật gọn hơn nhiều. Hai kết quả quan trọng giúp rút gọn lũy thừa là **định lý Fermat nhỏ** và **định lý Euler**. Chúng cho phép thay một số mũ lớn bằng một số mũ có quan hệ với số nguyên tố hoặc hàm phi Euler của môđun.

Hai định lý có dạng gần nhau nhưng điều kiện áp dụng khác nhau. Định lý Fermat nhỏ dùng môđun nguyên tố; định lý Euler mở rộng kết quả sang môđun nguyên dương bất kỳ khi cơ số nguyên tố cùng nhau với môđun. Nếu bỏ qua điều kiện này, phép rút gọn có thể cho kết quả sai.

Trong module **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS**, số học và đồng dư cung cấp công cụ để phân tích tính chất số nguyên, chứng minh thuật toán và mô hình hóa các phép tính modulo. Bài học thuộc chương **Số học và đồng dư**, tập trung vào phát biểu, ý nghĩa, chứng minh và giả thiết của hai định lý, cùng các ứng dụng trong tính lũy thừa modulo và tìm nghịch đảo modulo.

Sau bài học, bạn có thể:

- Phát biểu đúng định lý Fermat nhỏ và định lý Euler.
- Tính hàm phi Euler `φ(n)` từ định nghĩa hoặc phân tích thừa số nguyên tố.
- Giải thích vì sao định lý Euler suy ra định lý Fermat nhỏ khi môđun là số nguyên tố.
- Kiểm tra điều kiện nguyên tố cùng nhau trước khi áp dụng định lý.
- Rút gọn số mũ trong phép tính lũy thừa modulo.
- Dùng các định lý để tìm nghịch đảo modulo và hiểu giới hạn của phép thử nguyên tố Fermat.

## 1. Ôn tập đồng dư modulo

Với số nguyên a, b và số nguyên dương n, ta nói a **đồng dư với b modulo n** nếu n chia hết hiệu `a−b`. Ký hiệu:

\[
a\equiv b\pmod n
\quad\Longleftrightarrow\quad
n\mid(a-b).
\]

Ví dụ:

\[
29\equiv5\pmod{12},
\]

vì `29−5=24` chia hết cho 12. Đồng dư có thể được hiểu là hai số có cùng số dư khi chia cho n.

Ta có thể cộng, trừ và nhân hai vế của đồng dư:

\[
a\equiv b\pmod n
\Rightarrow a+c\equiv b+c\pmod n,
\]

\[
a\equiv b\pmod n
\Rightarrow ac\equiv bc\pmod n.
\]

Nếu `a≡b (mod n)` thì với số nguyên dương k:

\[
a^k\equiv b^k\pmod n.
\]

Những tính chất này cho phép rút gọn kết quả trung gian sau mỗi phép nhân khi tính lũy thừa modulo.

### Vì sao cần điều kiện nguyên tố cùng nhau khi rút gọn?

Không phải lúc nào cũng được phép chia hai vế của một đồng dư cho cùng một số. Nếu `c` có nghịch đảo modulo n, tức `gcd(c,n)=1`, thì từ:

\[
ca\equiv cb\pmod n
\]

ta suy ra `a≡b (mod n)`. Nếu c không nguyên tố cùng nhau với n, phép khử này có thể không hợp lệ.

Ví dụ modulo 8:

\[
2\cdot1\equiv2\cdot5\pmod8,
\]

vì 2 và 10 đồng dư modulo 8. Nhưng `1` không đồng dư với `5` modulo 8. Ta không thể khử thừa số 2 vì `gcd(2,8)=2`, không bằng 1.

Điều kiện nguyên tố cùng nhau xuất hiện trong định lý Euler và trong cách chứng minh định lý Fermat nhỏ.

## 2. Hàm phi Euler

Với số nguyên dương n, **hàm phi Euler** (Euler's totient function) `φ(n)` là số lượng số nguyên trong đoạn từ 1 đến n nguyên tố cùng nhau với n:

\[
\boxed{\varphi(n)=\left|\{k\in\mathbb Z\mid1\le k\le n,\ \gcd(k,n)=1\}\right|.}
\]

Ví dụ với `n=10`, các số từ 1 đến 10 nguyên tố cùng nhau với 10 là:

\[
1,3,7,9.
\]

Do đó `φ(10)=4`.

Với `n=12`, các số nguyên tố cùng nhau với 12 là:

\[
1,5,7,11,
\]

nên `φ(12)=4`.

Số 1 luôn nguyên tố cùng nhau với mọi số nguyên dương n. Nếu p là số nguyên tố thì mọi số từ 1 đến p−1 đều nguyên tố cùng nhau với p, vì vậy:

\[
\boxed{\varphi(p)=p-1\quad\text{khi p là số nguyên tố}.}
\]

### Công thức tính φ(n) bằng phân tích thừa số

Nếu phân tích n thành các thừa số nguyên tố khác nhau:

\[
n=p_1^{e_1}p_2^{e_2}\cdots p_k^{e_k},
\]

thì:

\[
\boxed{\varphi(n)=n\prod_{i=1}^{k}\left(1-\frac1{p_i}\right).}
\]

Chỉ lấy mỗi thừa số nguyên tố khác nhau một lần trong tích, không lặp lại theo số mũ.

Ví dụ, `12=2²·3`, do đó:

\[
\varphi(12)=12\left(1-\frac12\right)\left(1-\frac13\right)
=12\cdot\frac12\cdot\frac23=4.
\]

Với `n=18=2·3²`:

\[
\varphi(18)=18\left(1-\frac12\right)\left(1-\frac13\right)=6.
\]

Các số từ 1 đến 18 nguyên tố cùng nhau với 18 là `1,5,7,11,13,17`, đúng sáu số.

### Một số tính chất cơ bản

Với các số nguyên dương m,n:

- Nếu p là số nguyên tố thì `φ(p)=p−1`.
- Nếu p là số nguyên tố và `k≥1` thì `φ(p^k)=p^k−p^{k−1}=p^k(1−1/p)`.
- Nếu `gcd(m,n)=1` thì `φ(mn)=φ(m)φ(n)`.
- Với `n>1`, `φ(n)` là số nguyên dương và `φ(n)≤n−1`.

Ví dụ, `φ(5·7)=φ(5)φ(7)=4·6=24` vì 5 và 7 nguyên tố cùng nhau.

## 3. Định lý Fermat nhỏ

**Định lý Fermat nhỏ** (Fermat's little theorem) phát biểu rằng nếu p là số nguyên tố và a là số nguyên không chia hết cho p, thì:

\[
\boxed{a^{p-1}\equiv1\pmod p.}
\]

Điều kiện `p∤a` tương đương với `gcd(a,p)=1` khi p là số nguyên tố.

Một dạng tương đương thường được dùng là:

\[
\boxed{a^p\equiv a\pmod p}
\]

với mọi số nguyên a khi p là số nguyên tố. Dạng này không cần giả sử `p∤a`, vì nếu p chia hết a thì cả hai vế đều đồng dư với 0 modulo p.

### Ví dụ: tính `7^12 mod 13`

Vì 13 là số nguyên tố và `gcd(7,13)=1`, định lý Fermat nhỏ cho:

\[
7^{12}\equiv1\pmod{13}.
\]

Do đó phần dư của `7^12` khi chia cho 13 là 1, dù không cần tính giá trị lũy thừa rất lớn.

### Ví dụ: rút gọn số mũ

Tính `3^100 mod 7`. Vì 7 là số nguyên tố và 3 không chia hết cho 7:

\[
3^6\equiv1\pmod7.
\]

Ta chia số mũ:

\[
100=6\cdot16+4.
\]

Suy ra:

\[
3^{100}=\left(3^6\right)^{16}3^4
\equiv1^{16}\cdot81
\equiv4\pmod7.
\]

Vậy:

\[
\boxed{3^{100}\equiv4\pmod7.}
\]

Ta chỉ cần tính lũy thừa với số mũ dư 4 sau khi giảm số mũ theo chu kỳ 6.

## 4. Vì sao định lý Fermat nhỏ đúng?

Giả sử p là số nguyên tố và `p∤a`. Xét các số dư khác 0 modulo p:

\[
1,2,3,\ldots,p-1.
\]

Nhân từng số với a và lấy phần dư modulo p, ta nhận được:

\[
a,2a,3a,\ldots,(p-1)a\pmod p.
\]

Không phần tử nào trong dãy mới có phần dư bằng 0, vì p không chia hết a và p không chia hết các số `1,...,p−1`.

Các phần dư mới cũng đôi một khác nhau. Thật vậy, nếu:

\[
ia\equiv ja\pmod p,
\]

thì `p|a(i−j)`. Vì p là số nguyên tố và `p∤a`, suy ra `p|(i−j)`. Nhưng i và j nằm trong khoảng từ 1 đến p−1, nên điều đó chỉ có thể xảy ra khi `i=j`.

Vì có đúng p−1 phần dư khác 0 và chúng đôi một khác nhau, dãy mới chỉ là một hoán vị của `1,2,...,p−1`. Nhân tất cả các phần tử theo modulo p:

\[
a^{p-1}(p-1)!
\equiv(p-1)!\pmod p.
\]

Vì không số nào từ 1 đến p−1 chia hết cho p, nên `(p−1)!` nguyên tố cùng nhau với p và có thể khử khỏi đồng dư. Ta được:

\[
a^{p-1}\equiv1\pmod p.
\]

Đó là định lý Fermat nhỏ.

## 5. Định lý Euler

Định lý Euler mở rộng định lý Fermat nhỏ sang môđun hợp số.

**Định lý Euler:** Với số nguyên dương n và số nguyên a thỏa mãn:

\[
\gcd(a,n)=1,
\]

ta có:

\[
\boxed{a^{\varphi(n)}\equiv1\pmod n.}
\]

Trong phát biểu này:

- n là số nguyên dương lớn hơn 1 trong các ứng dụng thông thường.
- `φ(n)` là số lượng lớp dư nguyên tố cùng nhau với n.
- Điều kiện `gcd(a,n)=1` là bắt buộc để áp dụng kết luận.

Khác với định lý Fermat nhỏ, n trong định lý Euler không cần là số nguyên tố. Nhưng nếu n hợp số, a phải nguyên tố cùng nhau với n.

### Ví dụ: tính `2^100 mod 15`

Ta có:

\[
\gcd(2,15)=1.
\]

Vì `15=3·5`, nên:

\[
\varphi(15)=15\left(1-\frac13\right)\left(1-\frac15\right)=8.
\]

Theo định lý Euler:

\[
2^8\equiv1\pmod{15}.
\]

Mà `100=8·12+4`, nên:

\[
2^{100}\equiv(2^8)^{12}2^4
\equiv1^{12}\cdot16
\equiv1\pmod{15}.
\]

Vậy:

\[
\boxed{2^{100}\equiv1\pmod{15}.}
\]

### Ví dụ: tính `5^20 mod 12`

Ta có `gcd(5,12)=1` và `φ(12)=4`. Do đó:

\[
5^4\equiv1\pmod{12}.
\]

Vì `20=4·5`, ta có:

\[
5^{20}\equiv(5^4)^5\equiv1\pmod{12}.
\]

## 6. Vì sao định lý Euler đúng?

Xét các số nguyên trong khoảng từ 1 đến n nguyên tố cùng nhau với n. Chọn một hệ đại diện các lớp dư rút gọn:

\[
r_1,r_2,\ldots,r_{\varphi(n)}.
\]

Mỗi `r_i` đều nguyên tố cùng nhau với n và đại diện cho một lớp dư khác nhau có nghịch đảo modulo n.

Vì `gcd(a,n)=1`, nhân từng phần tử với a rồi lấy phần dư modulo n sẽ tạo ra một hoán vị của các lớp dư rút gọn. Ta có thể giải thích:

- Nếu `ar_i≡ar_j (mod n)`, vì a có nghịch đảo modulo n, suy ra `r_i≡r_j (mod n)`.
- Do các r_i đại diện cho các lớp dư khác nhau, suy ra `i=j`.
- Mỗi `ar_i` vẫn nguyên tố cùng nhau với n vì cả a và r_i đều nguyên tố cùng nhau với n.

Vậy các phần dư `ar₁,...,ar_{φ(n)}` là cùng một tập lớp dư rút gọn, chỉ khác thứ tự. Nhân tất cả các đồng dư:

\[
a^{\varphi(n)}\prod_{i=1}^{\varphi(n)}r_i
\equiv
\prod_{i=1}^{\varphi(n)}r_i\pmod n.
\]

Tích các r_i nguyên tố cùng nhau với n, nên có thể khử khỏi đồng dư. Kết quả:

\[
a^{\varphi(n)}\equiv1\pmod n.
\]

Đó là định lý Euler.

## 7. Định lý Fermat nhỏ là trường hợp riêng của định lý Euler

Nếu p là số nguyên tố, các số `1,2,...,p−1` đều nguyên tố cùng nhau với p. Vì vậy:

\[
\varphi(p)=p-1.
\]

Định lý Euler cho:

\[
\gcd(a,p)=1
\Rightarrow a^{\varphi(p)}\equiv1\pmod p.
\]

Thay `φ(p)=p−1`, ta thu được:

\[
a^{p-1}\equiv1\pmod p,
\]

chính là định lý Fermat nhỏ.

| Đặc điểm | Định lý Fermat nhỏ | Định lý Euler |
|---|---|---|
| Môđun | p là số nguyên tố | n là số nguyên dương lớn hơn 1, có thể hợp số |
| Điều kiện cơ số | `p∤a` | `gcd(a,n)=1` |
| Số mũ | `p−1` | `φ(n)` |
| Kết luận | `a^(p−1)≡1 (mod p)` | `a^φ(n)≡1 (mod n)` |
| Quan hệ | Trường hợp riêng khi môđun nguyên tố | Kết quả tổng quát hơn |

Khi môđun là số nguyên tố, định lý Fermat nhỏ thường đơn giản hơn vì không cần tính hàm phi. Khi môđun là hợp số, định lý Euler là công cụ phù hợp nếu đã kiểm tra cơ số nguyên tố cùng nhau với môđun.

## 8. Điều kiện áp dụng và các phản ví dụ

Điều kiện của định lý là phần không được bỏ qua khi dùng công thức rút gọn số mũ.

### Định lý Fermat nhỏ yêu cầu môđun nguyên tố

Không thể thay p bằng một số hợp số tùy ý trong công thức `a^(p−1)≡1 (mod p)`.

Ví dụ, lấy môđun 9 và cơ số 2. Số 9 không nguyên tố, dù `gcd(2,9)=1`:

\[
2^{9-1}=2^8=256\equiv4\pmod9,
\]

không đồng dư với 1. Ở đây ta có thể dùng định lý Euler với `φ(9)=6`, chứ không dùng định lý Fermat nhỏ với số mũ 8.

### Định lý Fermat nhỏ dạng số mũ p−1 yêu cầu p không chia hết a

Nếu `p|a`, thì `a≡0 (mod p)`. Khi đó `a^(p−1)≡0 (mod p)` với p nguyên tố lớn hơn 1, không phải 1.

Ví dụ, với `a=5`, `p=5`:

\[
5^4\equiv0\pmod5.
\]

Dạng `a^p≡a (mod p)` vẫn đúng trong trường hợp này, nhưng không được nhầm hai phát biểu.

### Định lý Euler yêu cầu gcd(a,n)=1

Ví dụ, lấy `a=2`, `n=8`. Ta có:

\[
\gcd(2,8)=2\ne1,\qquad \varphi(8)=4.
\]

Nhưng:

\[
2^{\varphi(8)}=2^4=16\equiv0\pmod8,
\]

không đồng dư với 1. Vì điều kiện nguyên tố cùng nhau không được thỏa mãn, ta không thể áp dụng định lý Euler.

### Không áp dụng điều kiện không có nghĩa kết luận ngược lại luôn đúng

Nếu cơ số không nguyên tố cùng nhau với môđun, điều đó chỉ có nghĩa định lý Euler không cung cấp kết luận. Không được suy ra rằng mọi lũy thừa trong trường hợp này đều khác 1; phải tính hoặc dùng một tính chất khác phù hợp với bài toán.

## 9. Tìm nghịch đảo modulo bằng hai định lý

Với số nguyên a và môđun n, một số x là **nghịch đảo modulo** của a nếu:

\[
ax\equiv1\pmod n.
\]

Nghịch đảo modulo tồn tại khi và chỉ khi:

\[
\gcd(a,n)=1.
\]

### Dùng định lý Euler

Nếu `gcd(a,n)=1`, định lý Euler cho:

\[
a^{\varphi(n)}\equiv1\pmod n.
\]

Do đó:

\[
a\cdot a^{\varphi(n)-1}\equiv1\pmod n.
\]

Vậy một nghịch đảo của a modulo n là:

\[
\boxed{a^{-1}\equiv a^{\varphi(n)-1}\pmod n.}
\]

Ở đây `a⁻¹` là ký hiệu nghịch đảo modulo, không phải nghịch đảo trong số thực.

Ví dụ, tìm nghịch đảo của 3 modulo 10. Ta có `gcd(3,10)=1`, `φ(10)=4`. Vì vậy:

\[
3^{-1}\equiv3^{3}=27\equiv7\pmod{10}.
\]

Kiểm tra: `3·7=21≡1 (mod 10)`.

### Dùng định lý Fermat nhỏ khi môđun nguyên tố

Nếu p là số nguyên tố và `p∤a`, thì:

\[
a^{p-1}\equiv1\pmod p.
\]

Suy ra:

\[
\boxed{a^{-1}\equiv a^{p-2}\pmod p.}
\]

Ví dụ, nghịch đảo của 3 modulo 7 là:

\[
3^{7-2}=3^5=243\equiv5\pmod7.
\]

Kiểm tra `3·5=15≡1 (mod 7)`.

Trong cài đặt, thuật toán Euclid mở rộng thường là cách tính nghịch đảo hiệu quả và áp dụng được trực tiếp cho môđun hợp số khi UCLN bằng 1. Công thức lũy thừa là một cách suy ra nghịch đảo từ các định lý; nó không phải lúc nào cũng là cách tính tối ưu.

## 10. Tính lũy thừa modulo hiệu quả

Khi số mũ lớn, không nên tính trực tiếp `a^k` rồi mới lấy phần dư. Giá trị trung gian có thể có hàng triệu chữ số. Thay vào đó, ta rút gọn modulo n sau từng phép nhân và dùng **lũy thừa nhị phân** (binary exponentiation).

Ý tưởng dựa trên:

\[
a^{2k}=(a^k)^2,\qquad
a^{2k+1}=a(a^k)^2.
\]

Mỗi bước giảm số mũ gần một nửa, nên chỉ cần `O(log k)` phép nhân modulo.

```text
modPow(a, k, n):
    result = 1
    a = a mod n

    while k > 0:
        if k is odd:
            result = (result * a) mod n
        a = (a * a) mod n
        k = floor(k / 2)

    return result
```

Hàm này tính `a^k mod n` cho số mũ nguyên không âm k và môđun dương n. Nó không yêu cầu n nguyên tố hoặc `gcd(a,n)=1`; thuật toán chỉ tính phần dư chính xác. Định lý Fermat nhỏ và định lý Euler là các công cụ có thể dùng trước đó để rút gọn số mũ khi điều kiện phù hợp.

Ví dụ, để tính `3^100 mod 7`, ta có thể dùng định lý Fermat nhỏ để rút số mũ 100 thành 4, rồi tính `3^4 mod 7`; hoặc dùng lũy thừa nhị phân trực tiếp. Cả hai cách đều cho phần dư 4.

## 11. Ứng dụng và giới hạn trong kiểm tra tính nguyên tố

Định lý Fermat nhỏ cho ta một điều kiện cần đối với số nguyên tố: nếu p là số nguyên tố và `gcd(a,p)=1`, thì:

\[
a^{p-1}\equiv1\pmod p.
\]

Vì vậy, nếu một số nguyên n lớn hơn 1 và có một cơ số a nguyên tố cùng nhau với n nhưng:

\[
a^{n-1}\not\equiv1\pmod n,
\]

thì n chắc chắn là hợp số. Cơ số a khi đó là một **nhân chứng Fermat** cho tính hợp số của n.

Tuy nhiên, chiều ngược lại không đúng: một số hợp số vẫn có thể vượt qua phép thử với một hoặc nhiều cơ số. Ví dụ, 341 là hợp số (`341=11·31`) nhưng:

\[
2^{10}=1024\equiv1\pmod{341}.
\]

Vì `340=10·34`, suy ra `2^340≡1 (mod 341)`. Do đó phép thử Fermat với riêng cơ số 2 không phát hiện được 341 là hợp số.

Thậm chí có các số hợp số Carmichael thỏa đồng dư Fermat với mọi cơ số nguyên tố cùng nhau với chúng. Số 561 là ví dụ nhỏ nhất. Vì vậy, phép thử Fermat có thể chứng minh một ứng viên là hợp số khi tìm được nhân chứng, nhưng kết quả vượt qua phép thử không chứng minh ứng viên là số nguyên tố.

Trong ứng dụng mật mã, định lý Euler cũng là nền tảng của các phép tính lũy thừa modulo. Chẳng hạn, trong RSA, hàm phi của môđun được dùng để xây dựng số mũ mã hóa và giải mã sao cho chúng có quan hệ nghịch đảo modulo `φ(n)`. Việc chứng minh tính đúng đắn đầy đủ của RSA còn cần xử lý các trường hợp thông điệp không nguyên tố cùng nhau với môđun, thường dùng định lý phần dư Trung Hoa; không thể chỉ viện dẫn định lý Euler cho mọi thông điệp mà bỏ qua điều kiện `gcd(a,n)=1`.

## 12. Quy trình chọn và áp dụng định lý

Khi gặp biểu thức lũy thừa modulo, hãy kiểm tra theo thứ tự:

1. **Xác định môđun:** môđun n có phải số nguyên tố không?
2. **Kiểm tra cơ số:** tính `gcd(a,n)` hoặc kiểm tra `p∤a` nếu n là số nguyên tố.
3. **Chọn định lý:** nếu n=p nguyên tố và `p∤a`, dùng Fermat nhỏ; nếu n bất kỳ và `gcd(a,n)=1`, dùng Euler.
4. **Tính số mũ chu kỳ:** dùng `p−1` hoặc `φ(n)` theo định lý đã chọn.
5. **Rút gọn số mũ:** viết `k=q·m+r`, với m là chu kỳ hợp lệ, rồi thay `a^k` bằng `a^r` theo modulo.
6. **Tính phần dư:** dùng phép nhân modulo hoặc lũy thừa nhị phân để tránh số trung gian quá lớn.
7. **Kiểm tra điều kiện:** không dùng kết luận `a^m≡1` nếu giả thiết của định lý chưa được thỏa mãn.

| Tình huống | Công cụ phù hợp |
|---|---|
| Môđun p nguyên tố, `p∤a` | Fermat nhỏ: `a^(p−1)≡1 (mod p)` |
| Môđun n bất kỳ, `gcd(a,n)=1` | Euler: `a^φ(n)≡1 (mod n)` |
| Cần nghịch đảo modulo p nguyên tố, a không chia hết p | `a^(p−2) mod p` |
| Cần nghịch đảo modulo n bất kỳ, gcd bằng 1 | Euler hoặc Euclid mở rộng |
| Không có điều kiện nguyên tố cùng nhau | Không tự áp dụng Fermat/Euler; dùng lũy thừa modulo trực tiếp hoặc định lý khác |

## 13. Những lỗi thường gặp

- **Dùng Fermat nhỏ với môđun hợp số:** điều kiện p phải là số nguyên tố.
- **Dùng số mũ p−1 khi p chia hết a:** dạng `a^(p−1)≡1` yêu cầu `p∤a`.
- **Dùng định lý Euler mà không kiểm tra UCLN:** phải có `gcd(a,n)=1`.
- **Nhầm `φ(n)` với `n−1`:** công thức `φ(n)=n−1` chỉ đúng khi n là số nguyên tố.
- **Tính φ(n) bằng cách nhân mọi thừa số lặp lại:** công thức chỉ lấy mỗi thừa số nguyên tố khác nhau một lần.
- **Rút số mũ theo một chu kỳ không được chứng minh:** chỉ thay số mũ theo `p−1` hoặc `φ(n)` sau khi điều kiện tương ứng đã đúng.
- **Khử một thừa số trong đồng dư mà không có nghịch đảo:** phép khử cần thừa số nguyên tố cùng nhau với môđun.
- **Cho rằng vượt qua phép thử Fermat chứng minh số nguyên tố:** hợp số giả nguyên tố và số Carmichael có thể vượt qua phép thử.
- **Nhầm định lý Fermat nhỏ với định lý cuối cùng Fermat:** đây là hai kết quả khác nhau.
- **Tính lũy thừa trực tiếp với số mũ lớn:** nên giảm modulo sau mỗi phép nhân hoặc dùng lũy thừa nhị phân.

## 14. Bài tập tự kiểm tra

**Bài 1 – Tính hàm phi.** Tính `φ(9)`, `φ(20)` và `φ(35)` bằng công thức phân tích thừa số nguyên tố. Kiểm tra một kết quả bằng cách liệt kê các số nguyên tố cùng nhau với môđun.

**Bài 2 – Fermat nhỏ.** Tính `2^100 mod 13` bằng định lý Fermat nhỏ. Nêu rõ vì sao được phép rút số mũ theo 12.

**Bài 3 – Euler.** Tính `7^100 mod 20`. Trước khi áp dụng định lý Euler, hãy kiểm tra `gcd(7,20)` và tính `φ(20)`.

**Bài 4 – Kiểm tra điều kiện.** Xét `a=6`, `n=15`. Có thể áp dụng định lý Euler để kết luận `6^φ(15)≡1 (mod 15)` không? Giải thích bằng UCLN và tính trực tiếp phần dư để kiểm tra.

**Bài 5 – Phản ví dụ môđun hợp số.** Tính `2^8 mod 9`. Kết quả cho thấy điều gì nếu dùng sai công thức Fermat nhỏ với môđun 9?

**Bài 6 – Nghịch đảo modulo.** Dùng định lý Fermat nhỏ tìm nghịch đảo của 5 modulo 11. Kiểm tra bằng phép nhân modulo.

**Bài 7 – Nghịch đảo modulo hợp số.** Dùng định lý Euler tìm nghịch đảo của 7 modulo 15. Tính `φ(15)` và kiểm tra kết quả.

**Bài 8 – Phép thử Fermat.** Giải thích vì sao `2^340≡1 (mod 341)` không chứng minh 341 là số nguyên tố. Phân tích 341 thành tích hai số nguyên lớn hơn 1.

**Bài tập tổng hợp:** Một chương trình cần tính `a^k mod n` với k có thể rất lớn. Hãy thiết kế quy trình kiểm tra điều kiện để chọn Fermat nhỏ hoặc Euler nhằm rút gọn số mũ; nếu không thỏa điều kiện, chương trình vẫn phải tính đúng bằng lũy thừa nhị phân. Viết mã giả thể hiện nhánh kiểm tra `n` nguyên tố, `gcd(a,n)=1`, cách tính `φ(n)` khi phù hợp và bước xác minh phần dư cuối cùng.

Định lý Fermat nhỏ và định lý Euler đều rút gọn lũy thừa modulo bằng một số mũ chu kỳ, nhưng mỗi định lý có giả thiết riêng. Hãy kiểm tra môđun và UCLN trước khi dùng kết luận; nếu điều kiện không đúng, chuyển sang một phương pháp tính phần dư phù hợp thay vì áp dụng công thức theo thói quen.
