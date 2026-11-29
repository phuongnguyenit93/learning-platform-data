# Định lý Fermat nhỏ, định lý Euler và giả thiết áp dụng

Các phép nhân modulo cho phép tính lũy thừa mà không tạo ra toàn bộ số nguyên rất lớn. Định lý Fermat nhỏ và định lý Euler đi thêm một bước: trong những điều kiện thích hợp, chúng cho phép rút gọn **số mũ** theo một chu kỳ được bảo đảm.

Điều quan trọng là xác định đúng giả thiết. Fermat nhỏ yêu cầu môđun nguyên tố; Euler yêu cầu cơ số nguyên tố cùng nhau với môđun. Bỏ qua một điều kiện có thể làm kết quả sai dù các phép tính lấy dư sau đó đều được thực hiện chính xác.

## 1. Các khái niệm cần dùng

Với \(m>0\), ký hiệu:

\[
a\equiv b\pmod m
\]

có nghĩa \(m\mid(a-b)\). Khi viết \(a\bmod m\), bài này dùng phần dư chuẩn trong \(\{0,\ldots,m-1\}\).

Hai số nguyên \(a,m\) **nguyên tố cùng nhau** khi:

\[
\gcd(a,m)=1.
\]

Khi đó, với \(m>1\), \(a\) có nghịch đảo nhân theo môđun \(m\): có số nguyên \(u\) sao cho:

\[
au\equiv1\pmod m.
\]

Đây cũng là điều kiện cho phép khử thừa số \(a\) mà giữ nguyên môđun:

\[
ax\equiv ay\pmod m
\quad\Longrightarrow\quad x\equiv y\pmod m.
\]

Ví dụ \(3\) có nghịch đảo modulo 10 vì \(\gcd(3,10)=1\), còn \(2\) không có nghịch đảo modulo 10.

Trong các phát biểu chính dưới đây, môđun của định lý Euler được lấy \(m\ge2\). Trường hợp môđun 1 được xử lý riêng ở phần trường hợp biên.

## 2. Định lý Fermat nhỏ

### 2.1. Dạng có điều kiện cơ số

Nếu \(p\) là số nguyên tố và \(p\nmid a\), thì:

\[
\boxed{a^{p-1}\equiv1\pmod p}.
\]

Vì \(p\) nguyên tố, điều kiện \(p\nmid a\) tương đương \(\gcd(a,p)=1\).

Ví dụ:

\[
3^6\equiv1\pmod7,
\]

vì 7 nguyên tố và \(7\nmid3\). Thật vậy, \(3^6=729=7\cdot104+1\).

Cả hai giả thiết đều cần được kiểm tra:

1. \(p\) là số nguyên tố.
2. Cơ số không chia hết cho \(p\).

### 2.2. Dạng áp dụng cho mọi cơ số nguyên

Nếu \(p\) là số nguyên tố thì với mọi \(a\in\mathbb Z\):

\[
\boxed{a^p\equiv a\pmod p}.
\]

Nếu \(p\nmid a\), nhân dạng thứ nhất với \(a\) để được kết quả. Nếu \(p\mid a\), cả hai vế đều đồng dư với 0.

Hai dạng này không được dùng lẫn giả thiết. Với \(a=p\):

\[
p^p\equiv p\pmod p
\]

vẫn đúng, nhưng:

\[
p^{p-1}\not\equiv1\pmod p.
\]

### 2.3. Một phản ví dụ khi môđun không nguyên tố

Lấy môđun 9 và cơ số 2. Dù \(\gcd(2,9)=1\), ta có:

\[
2^{9-1}=256\equiv4\pmod9,
\]

không phải 1. Điều kiện cơ số nguyên tố cùng nhau với môđun không đủ để thay \(p-1\) bằng \(m-1\) cho môđun bất kỳ.

## 3. Chứng minh Fermat nhỏ bằng một phép hoán vị

Giả sử \(p\) nguyên tố và \(p\nmid a\). Xét các lớp dư khác 0:

\[
1,2,\ldots,p-1.
\]

Nhân từng phần tử với \(a\), rồi lấy dư theo \(p\). Ta thu được đúng các lớp dư trên theo một thứ tự khác.

Lý do:

- Không tích nào đồng dư với 0: nếu \(p\mid ar\) với \(1\le r<p\), tính nguyên tố buộc \(p\mid a\) hoặc \(p\mid r\), đều không thể.
- Không có hai phần dư trùng nhau: nếu \(ar\equiv as\pmod p\), do \(\gcd(a,p)=1\), có thể khử \(a\), được \(r\equiv s\pmod p\). Trong khoảng \(1,\ldots,p-1\), điều đó buộc \(r=s\).

Vì đây là một hoán vị, tích của chúng đồng dư với tích ban đầu:

\[
(a\cdot1)(a\cdot2)\cdots(a\cdot(p-1))
\equiv1\cdot2\cdots(p-1)\pmod p.
\]

Tức là:

\[
a^{p-1}(p-1)!\equiv(p-1)!\pmod p.
\]

Không thừa số nào của \((p-1)!\) chia hết cho \(p\), nên:

\[
\gcd((p-1)!,p)=1.
\]

Do đó được phép khử \((p-1)!\), suy ra:

\[
a^{p-1}\equiv1\pmod p.
\]

Bước khử có điều kiện nguyên tố cùng nhau rõ ràng. Nếu chỉ “chia hai vế” mà không kiểm tra điều kiện này, chứng minh sẽ thiếu một cơ sở quan trọng của số học modulo.

## 4. Hàm Euler phi

Với số nguyên dương \(m\), hàm Euler phi được định nghĩa:

\[
\boxed{\varphi(m)
=\left|\{k\in\mathbb Z\mid1\le k\le m,\ \gcd(k,m)=1\}\right|}.
\]

Với \(m>1\), đây cũng là số phần dư trong \(\{0,\ldots,m-1\}\) có nghịch đảo nhân modulo \(m\).

Ví dụ:

| \(m\) | Các số trong \(1,\ldots,m\) nguyên tố cùng nhau với \(m\) | \(\varphi(m)\) |
|---:|---|---:|
| 5 | 1, 2, 3, 4 | 4 |
| 8 | 1, 3, 5, 7 | 4 |
| 9 | 1, 2, 4, 5, 7, 8 | 6 |
| 10 | 1, 3, 7, 9 | 4 |
| 12 | 1, 5, 7, 11 | 4 |
| 15 | 1, 2, 4, 7, 8, 11, 13, 14 | 8 |

### 4.1. Môđun nguyên tố

Nếu \(p\) nguyên tố, mọi số từ 1 đến \(p-1\) đều nguyên tố cùng nhau với \(p\). Vì thế:

\[
\boxed{\varphi(p)=p-1}.
\]

### 4.2. Lũy thừa nguyên tố

Nếu \(p\) nguyên tố và \(k\ge1\), các số không nguyên tố cùng nhau với \(p^k\) chính là các bội của \(p\). Trong \(1,\ldots,p^k\), có \(p^{k-1}\) số như vậy. Do đó:

\[
\boxed{\varphi(p^k)=p^k-p^{k-1}}.
\]

Ví dụ \(\varphi(9)=9-3=6\), không phải \(9-1=8\).

### 4.3. Công thức từ các thừa số nguyên tố phân biệt

Nếu:

\[
m=p_1^{\alpha_1}\cdots p_r^{\alpha_r},
\]

với \(p_i\) là các số nguyên tố phân biệt, thì:

\[
\boxed{\varphi(m)=m\prod_{i=1}^r\left(1-\frac1{p_i}\right)}.
\]

Có thể chứng minh bằng nguyên lý cộng trừ: loại các số chia hết cho từng \(p_i\), cộng lại các giao bị loại hai lần, rồi tiếp tục. Mỗi tích của một nhóm các \(p_i\) đều chia hết \(m\), nên các số lượng bội được đếm chính xác.

Ví dụ:

\[
360=2^3\cdot3^2\cdot5,
\]

\[
\varphi(360)=360\left(1-\frac12\right)
\left(1-\frac13\right)
\left(1-\frac15\right)=96.
\]

Một hệ quả là nếu \(\gcd(u,v)=1\), thì:

\[
\varphi(uv)=\varphi(u)\varphi(v).
\]

Điều kiện nguyên tố cùng nhau không được bỏ. Ví dụ \(\varphi(4)\varphi(6)=4\), trong khi \(\varphi(24)=8\).

## 5. Định lý Euler

Cho \(m\ge2\), \(a\in\mathbb Z\). Nếu:

\[
\gcd(a,m)=1,
\]

thì:

\[
\boxed{a^{\varphi(m)}\equiv1\pmod m}.
\]

Đây là sự tổng quát hóa của dạng thứ nhất của Fermat nhỏ. Khi \(m=p\) nguyên tố, \(\varphi(p)=p-1\), và ta thu lại chính định lý Fermat.

Ví dụ với \(a=5,m=12\):

\[
\gcd(5,12)=1,\qquad\varphi(12)=4,
\]

nên:

\[
5^4\equiv1\pmod{12}.
\]

Thực tế \(5^2\equiv1\pmod{12}\) đã đúng, nhưng Euler không yêu cầu số mũ của nó phải là chu kỳ nhỏ nhất.

### Không áp dụng cho cơ số không nguyên tố cùng nhau

Với \(a=2,m=8\):

\[
\varphi(8)=4,
\]

nhưng:

\[
2^4=16\equiv0\pmod8,
\]

không phải 1. Giả thiết \(\gcd(2,8)=1\) không được thỏa mãn.

## 6. Chứng minh Euler bằng hệ thặng dư thu gọn

Gọi:

\[
R=\{r\mid1\le r<m,\ \gcd(r,m)=1\}.
\]

Tập này có \(\varphi(m)\) phần tử. Giả sử \(\gcd(a,m)=1\).

Phép nhân với \(a\) rồi lấy dư biến \(R\) thành chính nó:

- Nếu \(r\) nguyên tố cùng nhau với \(m\), thì \(ar\) cũng vậy.
- Nếu \(ar\equiv as\pmod m\), khử \(a\) được \(r\equiv s\pmod m\), nên hai đại diện trong \(R\) phải bằng nhau.

Một ánh xạ đơn ánh từ một tập hữu hạn vào chính nó là một hoán vị. Vì vậy:

\[
\prod_{r\in R}(ar)\equiv\prod_{r\in R}r\pmod m.
\]

Suy ra:

\[
a^{\varphi(m)}\prod_{r\in R}r
\equiv\prod_{r\in R}r\pmod m.
\]

Tích \(\prod_{r\in R}r\) nguyên tố cùng nhau với \(m\), vì từng thừa số đều như vậy. Khử tích đó được:

\[
a^{\varphi(m)}\equiv1\pmod m.
\]

Chứng minh có cùng khuôn với Fermat: tìm một tập hữu hạn ổn định dưới phép nhân, chứng minh nhân với \(a\) tạo hoán vị, so sánh tích, rồi khử một phần tử có nghịch đảo.

## 7. Rút gọn số mũ đúng cách

Giả sử \(m\ge2\), \(\gcd(a,m)=1\), và \(e\ge0\). Chia số mũ:

\[
e=q\varphi(m)+r,
\qquad0\le r<\varphi(m).
\]

Theo Euler:

\[
a^e=(a^{\varphi(m)})^q a^r\equiv a^r\pmod m.
\]

Do đó:

\[
\boxed{a^e\equiv a^{\,e\bmod\varphi(m)}\pmod m}
\]

**với điều kiện \(\gcd(a,m)=1\)**.

Nếu môđun là số nguyên tố \(p\) và \(p\nmid a\), công thức trở thành:

\[
\boxed{a^e\equiv a^{\,e\bmod(p-1)}\pmod p}.
\]

Không phải rút gọn số mũ theo \(m\) hoặc \(p\). Môđun của số mũ là \(\varphi(m)\) hoặc \(p-1\) trong các công thức tương ứng.

### 7.1. Ví dụ Fermat

Tính \(7^{222}\bmod13\).

Vì 13 nguyên tố và \(13\nmid7\):

\[
222\bmod12=6,
\]

nên chỉ cần tính \(7^6\bmod13\). Ta có:

\[
7^2\equiv10,\qquad7^4\equiv10^2\equiv9\pmod{13},
\]

\[
7^6\equiv9\cdot10\equiv12\pmod{13}.
\]

Kết quả là 12.

### 7.2. Ví dụ Euler với môđun hợp số

Tính \(3^{1000}\bmod35\).

Ta có \(\gcd(3,35)=1\), và:

\[
\varphi(35)=35\left(1-\frac15\right)
\left(1-\frac17\right)=24.
\]

Vì \(1000\bmod24=16\):

\[
3^{1000}\equiv3^{16}\pmod{35}.
\]

Bình phương liên tiếp:

\[
3^2\equiv9,\quad3^4\equiv11,\quad3^8\equiv16,
\quad3^{16}\equiv11\pmod{35}.
\]

Kết quả là 11.

### 7.3. Phản ví dụ khi bỏ điều kiện cơ số

Với \(a=2,m=8,e=4\), phép rút gọn sai sẽ cho:

\[
e\bmod\varphi(8)=4\bmod4=0,
\]

rồi kết luận \(2^4\equiv2^0=1\pmod8\). Nhưng phần dư thật là 0.

Lũy thừa modulo bằng bình phương liên tiếp vẫn tính đúng trường hợp này; lỗi nằm ở bước rút gọn số mũ không có giả thiết phù hợp.

## 8. Chu kỳ nhỏ nhất có thể ngắn hơn Euler

Với \(\gcd(a,m)=1\), **bậc nhân** của \(a\) modulo \(m\), ký hiệu \(\operatorname{ord}_m(a)\), là số nguyên dương nhỏ nhất \(d\) sao cho:

\[
a^d\equiv1\pmod m.
\]

Nó tồn tại vì Euler bảo đảm ít nhất số mũ \(\varphi(m)\) có tính chất này. Hơn nữa:

\[
\operatorname{ord}_m(a)\mid\varphi(m).
\]

Để thấy điều đó, chia \(\varphi(m)=qd+r\), \(0\le r<d\). Từ \(a^d\equiv1\) và Euler suy ra \(a^r\equiv1\). Tính nhỏ nhất của \(d\) buộc \(r=0\).

Ví dụ modulo 15:

\[
2^1\equiv2,\quad2^2\equiv4,\quad2^3\equiv8,
\quad2^4\equiv1.
\]

Vậy \(\operatorname{ord}_{15}(2)=4\), trong khi \(\varphi(15)=8\).

Euler cho một số mũ chu kỳ dùng được cho mọi cơ số nguyên tố cùng nhau với môđun. Chu kỳ nhỏ nhất của một cơ số cụ thể có thể ngắn hơn. Không được đồng nhất \(\varphi(m)\) với bậc nhân của mọi phần tử.

## 9. Tìm nghịch đảo theo modulo

Nếu \(m\ge2\), \(\gcd(a,m)=1\), thì từ Euler:

\[
a\cdot a^{\varphi(m)-1}\equiv1\pmod m.
\]

Do đó:

\[
\boxed{a^{-1}\equiv a^{\varphi(m)-1}\pmod m}.
\]

Nếu \(p\) nguyên tố và \(p\nmid a\), Fermat cho:

\[
\boxed{a^{-1}\equiv a^{p-2}\pmod p}.
\]

Ví dụ nghịch đảo của 3 modulo 11 là:

\[
3^9\equiv4\pmod{11},
\]

và có thể kiểm tra trực tiếp \(3\cdot4=12\equiv1\pmod{11}\).

### Môđun hợp số không dùng tùy ý số mũ \(m-2\)

Với \(a=2,m=9\), nghịch đảo đúng là 5 vì \(2\cdot5\equiv1\pmod9\).

Công thức sai \(2^{9-2}\) cho:

\[
2^7\equiv2\pmod9,
\]

và \(2\cdot2\not\equiv1\pmod9\).

Euler dùng \(\varphi(9)-1=5\), nên:

\[
2^5\equiv5\pmod9,
\]

đúng như mong đợi.

Nếu chưa biết \(\varphi(m)\), Euclid mở rộng có thể tìm nghịch đảo trực tiếp từ \(au+mv=1\), không cần phân tích môđun thành thừa số nguyên tố. Việc chọn công cụ cần xét cả thông tin đầu vào và chi phí chuẩn bị.

## 10. Fermat không phải một kết luận nguyên tố hai chiều

Fermat phát biểu:

\[
p\text{ nguyên tố và }p\nmid a
\quad\Longrightarrow\quad a^{p-1}\equiv1\pmod p.
\]

Chiều đảo không đúng nói chung. Một hợp số vẫn có thể thỏa phép kiểm tra với một cơ số.

### 10.1. Ví dụ 341 với cơ số 2

Ta có:

\[
341=11\cdot31,
\]

nên 341 là hợp số. Nhưng:

\[
2^{10}=1024\equiv1\pmod{341},
\]

do đó:

\[
2^{340}=(2^{10})^{34}\equiv1\pmod{341}.
\]

Phép kiểm tra cơ số 2 vượt qua không chứng minh được 341 nguyên tố.

### 10.2. Ví dụ mạnh hơn: 561

Số:

\[
561=3\cdot11\cdot17
\]

là hợp số. Với mọi \(a\) nguyên tố cùng nhau với 561, Fermat cho các môđun nguyên tố thành phần:

\[
a^2\equiv1\pmod3,
\qquad a^{10}\equiv1\pmod{11},
\qquad a^{16}\equiv1\pmod{17}.
\]

Vì 560 chia hết cho 2, 10 và 16, suy ra \(a^{560}-1\) chia hết cho cả 3, 11, 17. Ba số này đôi một nguyên tố cùng nhau, nên tích 561 cũng chia hết \(a^{560}-1\). Vì vậy:

\[
a^{560}\equiv1\pmod{561}
\]

với mọi cơ số nguyên tố cùng nhau với 561. Đây là một ví dụ số Carmichael.

Một phép kiểm tra Fermat thất bại, với cơ số nằm trong miền thích hợp, có thể bác bỏ tính nguyên tố. Vượt qua một hay nhiều phép kiểm tra Fermat đơn thuần không tự trở thành chứng minh nguyên tố. Cần phân biệt điều kiện cần do một định lý cung cấp với điều kiện đủ mà định lý không khẳng định.

## 11. Thuật toán áp dụng Euler và chi phí tính phi

Có thể tính \(\varphi(m)\) từ các thừa số nguyên tố phân biệt bằng phép chia thử:

```text
function phi(n):
    require n >= 1
    result = n
    remaining = n
    p = 2

    while p <= floor(remaining / p):
        if remaining is divisible by p:
            while remaining is divisible by p:
                remaining = remaining / p
            result = result - result / p
        p = p + 1

    if remaining > 1:
        result = result - result / remaining

    return result
```

Mỗi số nguyên tố phân biệt chỉ được dùng một lần trong cập nhật `result`. Khi kết thúc vòng lặp, nếu `remaining > 1`, phần còn lại là một thừa số nguyên tố.

Điều kiện `p <= remaining / p` tránh tính `p * p` trong các triển khai dùng kiểu số nguyên cố định.

Một quy trình rút gọn có kiểm tra giả thiết:

```text
function powerUsingEuler(a, e, m):
    require m >= 2
    require e >= 0
    require gcd(a, m) == 1

    period = phi(m)
    reducedExponent = e mod period
    return binaryModPow(a, reducedExponent, m)
```

Phép tính `binaryModPow` dùng bình phương liên tiếp và số học modulo chính xác.

### So sánh hai công cụ

| Công cụ | Giả thiết cơ số | Cần biết phân tích thừa số của môđun? | Vai trò |
|---|---|---|---|
| Bình phương liên tiếp | Không cần nguyên tố cùng nhau | Không | Tính lũy thừa modulo với số mũ không âm |
| Rút gọn bằng Euler | \(\gcd(a,m)=1\) | Cần có cách biết đúng \(\varphi(m)\); công thức thông dụng dùng các thừa số nguyên tố | Giảm số mũ trước khi tính |
| Rút gọn bằng Fermat | Môđun \(p\) nguyên tố, \(p\nmid a\) | Không cần phân tích thêm nếu đã biết \(p\) nguyên tố | Dùng chu kỳ \(p-1\) |

Chia thử để tính phi có thể cần \(O(\sqrt m)\) lần thử chia trong trường hợp xấu. Vì vậy, không nên mặc định tính phi trước luôn nhanh hơn việc dùng bình phương liên tiếp trực tiếp với \(O(\log e)\) phép nhân modulo. Nếu phi đã biết, được tính trước cho nhiều truy vấn, hoặc số mũ được mô tả theo một cấu trúc đặc biệt, phép rút gọn có thể rất hữu ích.

Các đánh giá trên đếm phép toán; chi phí theo số bit còn phụ thuộc kích thước các số và cách thực hiện số học nguyên.

## 12. Các trường hợp biên và miền áp dụng

### 12.1. Cơ số âm

Định lý vẫn áp dụng cho \(a<0\), miễn giả thiết ƯCLN đúng. Có thể chuẩn hóa cơ số về phần dư không âm trước khi tính.

Ví dụ \(-2\equiv3\pmod5\), và \(\gcd(-2,5)=1\), nên:

\[
(-2)^4\equiv1\pmod5.
\]

### 12.2. Cơ số chia hết môđun nguyên tố

Nếu \(p\mid a\), thì với mọi \(e>0\):

\[
a^e\equiv0\pmod p.
\]

Không dùng công thức \(e\bmod(p-1)\) trong trường hợp này. Nếu nó biến số mũ dương thành 0, kết quả sẽ bị đổi từ 0 thành 1.

### 12.3. Số mũ bằng 0

Theo quy ước lũy thừa đại số dùng cho thuật toán, \(a^0=1\). Kết quả phần dư là \(1\bmod m\). Trường hợp này không cần định lý Euler để tính.

Nếu cơ số bằng 0, quy ước thuật toán cho số mũ 0 phải được nêu rõ; không dùng giả thiết Euler vì \(\gcd(0,m)\ne1\) khi \(m\ge2\).

### 12.4. Môđun 1 và môđun 0

Với môđun 1, mọi số nguyên có phần dư 0. Theo định nghĩa đếm ở phần 4, \(\varphi(1)=1\), nhưng các phát biểu chính trong bài được giới hạn ở \(m\ge2\) để tránh nhầm cấu trúc chỉ có một lớp dư với các ví dụ thông thường.

Môđun 0 không thuộc miền số học phần dư đang xét. Không gọi phép chia lấy dư hoặc lũy thừa modulo với môđun 0.

### 12.5. Số mũ âm

Số mũ âm cần được diễn giải bằng nghịch đảo nhân và chỉ có nghĩa theo cách đó khi cơ số có nghịch đảo. Các thuật toán trong bài dùng số mũ không âm; không truyền số mũ âm vào rồi áp dụng các bước chia đôi của trường hợp không âm.

## 13. Bảng chọn định lý theo giả thiết

| Tình huống | Kết luận được phép dùng |
|---|---|
| \(p\) nguyên tố, \(p\nmid a\) | \(a^{p-1}\equiv1\pmod p\); rút gọn số mũ theo \(p-1\) |
| \(p\) nguyên tố, cơ số nguyên bất kỳ | \(a^p\equiv a\pmod p\) |
| \(m\ge2\), \(\gcd(a,m)=1\) | \(a^{\varphi(m)}\equiv1\pmod m\); rút gọn số mũ theo \(\varphi(m)\) |
| \(\gcd(a,m)>1\) | Không áp dụng trực tiếp Euler; dùng phương pháp khác hoặc tính lũy thừa modulo trực tiếp |
| Chỉ biết \(a^{n-1}\equiv1\pmod n\) | Chưa đủ kết luận \(n\) nguyên tố |
| Chỉ biết \(m\) hợp số | Không suy ra công thức \(a^{m-1}\equiv1\pmod m\) |

Một trình tự thực hành là xác định môđun, kiểm tra tính nguyên tố nếu định dùng Fermat, kiểm tra ƯCLN của cơ số với môđun, rồi mới chọn chu kỳ số mũ. Sau bước lý thuyết đó mới thực hiện các phép nhân modulo.

## 14. Bài tập tự luyện có hướng dẫn

### Bài 1: Nhận diện giả thiết

Có được dùng \(6^{10}\equiv1\pmod{11}\) không? Có được dùng \(6^{11}\equiv1\pmod{12}\) không?

**Hướng dẫn:** Phát biểu thứ nhất được Fermat bảo đảm vì 11 nguyên tố và \(11\nmid6\). Phát biểu thứ hai không được bảo đảm; thực tế \(6^{11}\equiv0\pmod{12}\). Môđun 12 không nguyên tố và cơ số cũng không nguyên tố cùng nhau với nó.

### Bài 2: Tính phi

Tính \(\varphi(72)\), rồi xác định có dùng Euler cho cơ số 5 và cơ số 6 theo môđun 72 được không.

**Hướng dẫn:** \(72=2^3\cdot3^2\), nên:

\[
\varphi(72)=72\left(1-\frac12\right)
\left(1-\frac13\right)=24.
\]

Dùng được cho 5 vì \(\gcd(5,72)=1\), không dùng trực tiếp cho 6 vì ƯCLN bằng 6.

### Bài 3: Rút gọn số mũ bằng Fermat

Tính \(2^{100}\bmod7\).

**Hướng dẫn:** \(100\bmod6=4\), nên \(2^{100}\equiv2^4=16\equiv2\pmod7\).

### Bài 4: Euler với môđun hợp số

Tính \(7^{222}\bmod40\).

**Hướng dẫn:** \(\gcd(7,40)=1\), \(\varphi(40)=16\), \(222\bmod16=14\). Vì \(7^2\equiv9\) và \(7^4\equiv1\pmod{40}\), có \(7^{14}\equiv9\pmod{40}\).

### Bài 5: Phát hiện phép rút gọn sai

Một lời giải viết \(3^6\equiv3^{6\bmod\varphi(9)}=3^0\equiv1\pmod9\). Lỗi ở đâu?

**Hướng dẫn:** \(\gcd(3,9)=3\), nên không được rút gọn số mũ theo Euler. Kết quả đúng là \(3^6\equiv0\pmod9\).

### Bài 6: Nghịch đảo theo môđun nguyên tố

Tìm nghịch đảo của 4 modulo 7 bằng Fermat và kiểm tra lại bằng phép nhân.

**Hướng dẫn:** Nghịch đảo là \(4^{7-2}=4^5\equiv2\pmod7\). Kiểm tra \(4\cdot2=8\equiv1\pmod7\).

### Bài 7: Điều kiện cần không phải điều kiện đủ

Vì \(2^{340}\equiv1\pmod{341}\), có thể kết luận 341 nguyên tố không?

**Hướng dẫn:** Không. \(341=11\cdot31\). Phép kiểm tra đúng với một cơ số không chứng minh tính nguyên tố; định lý Fermat không có chiều đảo như vậy.

### Bài 8: Chu kỳ nhỏ nhất

Tìm bậc nhân của 3 modulo 8 và so sánh với \(\varphi(8)\).

**Hướng dẫn:** \(3\not\equiv1\pmod8\), nhưng \(3^2=9\equiv1\pmod8\), nên bậc nhân bằng 2. Euler cho số mũ 4, là một bội của 2.

Fermat nhỏ và Euler là các công cụ rút gọn số mũ có sức mạnh nhờ giả thiết rõ ràng. Một lời giải đáng tin cậy cần thể hiện cả phép tính và lý do được phép dùng chu kỳ đó: môđun nào đang xét, cơ số có nghịch đảo hay không, và định lý thực sự bảo đảm điều gì.