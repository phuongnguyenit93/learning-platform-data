# Sử dụng hàm Euler, hàm Mobius và quan hệ chia hết

## 1. Từ điều kiện gcd tới phép cộng trên các ước

Một số bài toán lý thuyết số không hỏi trực tiếp số nguyên tố, mà hỏi:

- Có bao nhiêu số không vượt n nguyên tố cùng nhau với n?
- Có bao nhiêu cặp \((a,b)\) trong một hình chữ nhật thỏa \(\gcd(a,b)=1\)?
- Biết một đại lượng được cộng trên mọi ước, làm sao lấy lại phần đóng góp ban đầu?
- Tính tổng gcd của rất nhiều cặp mà không duyệt từng cặp.
- Đếm những đối tượng có gcd đúng bằng g thay vì chỉ chia hết cho g.

Điểm khó thường nằm ở cách chuyển điều kiện về gcd hoặc chia hết thành một tổng có thể tiền xử lý.

Hai hàm số học giúp làm việc đó:

- Hàm Euler \(\varphi(n)\) đếm các số nguyên tố cùng nhau với n.
- Hàm Möbius \(\mu(n)\), còn viết là hàm Mobius, tạo các dấu cộng/trừ để khử phần đóng góp trùng theo quan hệ chia hết.

Ví dụ, số cặp có cả hai tọa độ chia hết cho d rất dễ tính:

\[
\left\lfloor\frac Ad\right\rfloor
\left\lfloor\frac Bd\right\rfloor.
\]

Nhưng điều kiện gcd đúng bằng 1 khó hơn. Hàm Möbius biến điều kiện đó thành:

\[
\boxed{
\sum_{d=1}^{\min(A,B)}
\mu(d)
\left\lfloor\frac Ad\right\rfloor
\left\lfloor\frac Bd\right\rfloor
}.
\]

Bài này xây dựng công thức từ đầu, kết nối với hàm Euler, rồi dùng sàng và gom các thương bằng nhau để trả nhiều truy vấn trong giới hạn thi đấu.

## 2. Miền dữ liệu và ý nghĩa của việc đếm

Trong bài:

- Các đối số của hàm số học là số nguyên dương.
- Ký hiệu \(d\mid n\) nghĩa là d là ước dương của n.
- \(\gcd(a,b)\) là ước chung lớn nhất dương khi a,b dương.
- Các cặp được đếm là **cặp có thứ tự**.
- Miền cặp chính là:

\[
1\le a\le A,\qquad1\le b\le B.
\]

A hoặc B có thể bằng 0 trong một truy vấn đếm; khi đó miền cặp rỗng và đáp án bằng 0.

Không ngầm thêm các tọa độ bằng 0 hoặc âm. Những miền đó có thể giải được, nhưng cần quy tắc và đóng góp biên khác.

### 2.1. Nguyên tố cùng nhau không đồng nghĩa từng số nguyên tố

Hai số a,b nguyên tố cùng nhau khi:

\[
\gcd(a,b)=1.
\]

Ví dụ 8 và 9 đều là hợp số nhưng nguyên tố cùng nhau.

Ngược lại, 6 và 9 không nguyên tố cùng nhau vì cùng chia hết cho 3.

Trong một bài đếm cặp coprime, lọc riêng các số nguyên tố không tạo được đúng tập cặp cần đếm.

### 2.2. Số 1 là trường hợp cơ sở có ý nghĩa

Ta có:

\[
\gcd(1,n)=1
\]

với mọi n dương.

Các định nghĩa chuẩn trong bài là:

\[
\varphi(1)=1,\qquad \mu(1)=1.
\]

Đó không phải hai ô có thể để bằng 0 chỉ vì sàng bắt đầu từ 2. Nhiều đẳng thức trên ước và số hạng d=1 phụ thuộc trực tiếp vào chúng.

### 2.3. Các hàm không được định nghĩa tại 0 trong giao diện này

Chương trình không truy vấn \(\varphi(0)\) hoặc \(\mu(0)\).

Một mảng có ô chỉ số 0 để tiện lưu không có nghĩa hàm toán học tại 0 nhận giá trị của ô đó. Với tổng tiền tố, ô 0 thường được dùng làm tổng rỗng bằng 0, là một vai trò khác.

## 3. Hàm Euler phi

Với n dương:

\[
\boxed{
\varphi(n)
=
\#\{k:1\le k\le n,\ \gcd(k,n)=1\}
}.
\]

Ví dụ n=12, các số được tính là:

~~~text
1 5 7 11
~~~

Do đó:

\[
\varphi(12)=4.
\]

Khi n>1, chính n không được tính vì gcd(n,n)=n>1. Khi n=1, số k=1 được tính, cho \(\varphi(1)=1\).

### 3.1. Một vài giá trị

| n | Các số trong [1,n] nguyên tố cùng nhau với n | phi(n) |
|---:|---|---:|
| 1 | 1 | 1 |
| 2 | 1 | 1 |
| 5 | 1,2,3,4 | 4 |
| 6 | 1,5 | 2 |
| 8 | 1,3,5,7 | 4 |
| 9 | 1,2,4,5,7,8 | 6 |
| 12 | 1,5,7,11 | 4 |

Phi không phải số ước và không phải số nguyên tố không vượt n.

### 3.2. Công thức từ các thừa số nguyên tố phân biệt

Nếu:

\[
n=\prod_{i=1}^{r}p_i^{e_i},
\]

với các p khác nhau, thì:

\[
\boxed{
\varphi(n)
=
n\prod_{p\mid n}\left(1-\frac1p\right)
}.
\]

Tích chỉ dùng các **thừa số nguyên tố phân biệt**, không dùng một p lặp e lần.

Với 12 = \(2^2\cdot3\):

\[
\varphi(12)
=
12\left(1-\frac12\right)
\left(1-\frac13\right)
=
4.
\]

Với n=1, không có thừa số nguyên tố; tích rỗng bằng 1 và công thức cho 1.

### 3.3. Vì sao công thức đúng?

Một số k nguyên tố cùng nhau với n khi và chỉ khi k không chia hết cho bất kỳ nguyên tố nào chia n.

Trong [1,n]:

- Có n/p số chia hết cho một p.
- Có n/(pq) số chia hết cho cả hai nguyên tố khác nhau p,q.
- Tiếp tục bao hàm–loại trừ trên các tập nguyên tố phân biệt.

Vì mọi tích các nguyên tố này chia n, các thương đều nguyên. Khai triển phép bao hàm–loại trừ chính là:

\[
n\prod_{p\mid n}(1-1/p).
\]

Số mũ e ảnh hưởng tới n nhưng không tạo thêm một điều kiện loại khác: “chia hết cho p” đã đủ để gcd khác 1.

### 3.4. Tính phi từ phân tích thừa số bằng số nguyên

Bắt đầu answer=n. Với mỗi p phân biệt chia n:

~~~cpp
answer = answer / p * (p - 1);
~~~

Ở bước này answer chia hết cho p, nên phép chia là chia hết. Không cần số thực.

Không viết:

~~~cpp
answer *= (1 - 1 / p);
~~~

với các toán hạng nguyên: 1/p bằng 0 khi p>1, làm hệ số thành 1.

Cũng không cần đổi toàn bộ công thức sang double rồi làm tròn. Dạng chia trước, nhân sau giữ kết quả nguyên và dễ kiểm soát hơn.

## 4. Giá trị trên lũy thừa nguyên tố và tính nhân

Với p nguyên tố, e≥1:

\[
\boxed{
\varphi(p^e)=p^e-p^{e-1}
}.
\]

Trong [1,p^e], những số không nguyên tố cùng nhau với p^e chính là các bội của p, có \(p^{e-1}\) số.

### 4.1. Tính nhân khi hai đối số nguyên tố cùng nhau

Nếu:

\[
\gcd(a,b)=1,
\]

thì:

\[
\boxed{
\varphi(ab)=\varphi(a)\varphi(b)
}.
\]

Các tập nguyên tố chia a và b rời nhau, nên công thức tích của phi tách thành hai phần.

Ví dụ:

\[
\varphi(8\cdot9)=\varphi(8)\varphi(9)=4\cdot6=24.
\]

Điều kiện gcd=1 không được bỏ:

\[
\varphi(4\cdot2)=\varphi(8)=4,
\]

trong khi:

\[
\varphi(4)\varphi(2)=2\cdot1=2.
\]

Một hàm có tính chất nhân dưới điều kiện nguyên tố cùng nhau được gọi là hàm nhân tính. Nó không phải một hàm “nhân được với mọi cặp đối số”.

### 4.2. Liên hệ với số dư khả nghịch

Với n>1, các lớp số dư có nghịch đảo modulo n chính là những lớp có đại diện nguyên tố cùng nhau với n.

Vì vậy \(\varphi(n)\) cũng là số phần tử khả nghịch trong hệ số dư modulo n.

Định lý Euler cho:

\[
a^{\varphi(n)}\equiv1\pmod n
\]

khi:

\[
\gcd(a,n)=1.
\]

Không dùng giá trị phi để giảm mọi số mũ vô điều kiện. Ví dụ a=2,n=8 có phi(8)=4 nhưng:

\[
2^4\bmod8=0,
\]

khác \(2^0\bmod8=1\). Công thức đếm phi đúng không loại giả thiết nguyên tố cùng nhau của định lý lũy thừa.

## 5. Tổng phi trên các ước

Với mọi n dương:

\[
\boxed{
\sum_{d\mid n}\varphi(d)=n
}.
\]

### 5.1. Chứng minh bằng cách phân nhóm theo gcd

Xét các k trong [1,n]. Đặt:

\[
g=\gcd(k,n),\qquad d=n/g.
\]

Viết k=g·t. Điều kiện gcd(k,n)=g tương đương:

\[
1\le t\le d,\qquad \gcd(t,d)=1.
\]

Có \(\varphi(d)\) giá trị k trong nhóm ứng với d. Mọi k thuộc đúng một nhóm, và các d chạy qua mọi ước của n.

Tổng số k là n, nên đẳng thức được chứng minh.

### 5.2. Ví dụ n=12

Các ước 1,2,3,4,6,12 có phi tương ứng:

~~~text
1 1 2 2 2 4
~~~

Tổng:

\[
1+1+2+2+2+4=12.
\]

Đẳng thức này là cầu nối từ “một giá trị bằng tổng trên mọi ước” sang phép nghịch đảo Möbius ở các mục sau.

Nó cũng cho:

\[
\gcd(a,b)
=
\sum_{d\mid\gcd(a,b)}\varphi(d),
\]

một công thức sẽ dùng để tính tổng gcd của nhiều cặp.


## 6. Hàm Möbius mu

Định nghĩa:

\[
\boxed{
\mu(n)=
\begin{cases}
1,&n=1,\\
0,&n\text{ chia hết cho bình phương của một nguyên tố},\\
(-1)^r,&n\text{ là tích của }r\text{ nguyên tố phân biệt}.
\end{cases}
}
\]

Một số không chia hết cho bình phương nguyên tố nào được gọi là số không chứa bình phương nguyên tố, hay square-free.

Ví dụ:

| n | Phân tích | mu(n) | Lý do |
|---:|---|---:|---|
| 1 | Tích rỗng | 1 | Định nghĩa cơ sở |
| 2 | 2 | -1 | Một nguyên tố |
| 6 | \(2\cdot3\) | 1 | Hai nguyên tố khác nhau |
| 12 | \(2^2\cdot3\) | 0 | Có \(2^2\) |
| 30 | \(2\cdot3\cdot5\) | -1 | Ba nguyên tố khác nhau |
| 36 | \(2^2\cdot3^2\) | 0 | Có bình phương nguyên tố |
| 42 | \(2\cdot3\cdot7\) | -1 | Ba nguyên tố khác nhau |

Mu không đếm số nguyên tố chia n. Nó chỉ nhận ba giá trị -1,0,1 và mã hóa dấu của phép bao hàm–loại trừ.

### 6.1. Tính nhân của mu

Nếu gcd(a,b)=1 thì:

\[
\boxed{\mu(ab)=\mu(a)\mu(b)}.
\]

- Nếu một bên có bình phương nguyên tố, tích cũng có và hai vế đều bằng 0.
- Nếu cả hai square-free, các nguyên tố của a,b rời nhau. Số nguyên tố phân biệt trong tích là tổng hai số lượng, nên dấu nhân nhau.

Không bỏ điều kiện gcd=1:

\[
\mu(2)\mu(2)=1,
\]

nhưng:

\[
\mu(4)=0.
\]

### 6.2. Số mũ chỉ cần được phân loại thành 0, 1 hoặc ít nhất 2

Để tính mu từ phân tích thừa số:

1. Nếu có e≥2, trả 0 ngay.
2. Nếu không, đếm số cặp nguyên tố phân biệt.
3. Trả 1 khi số cặp chẵn, -1 khi lẻ.

Không cộng các số mũ rồi dùng \((-1)^{\sum e}\) mà quên bước phát hiện bình phương. Với n=4, cách đó trả 1 thay vì 0.

## 7. Đẳng thức khử trên các ước

Với n dương:

\[
\boxed{
\sum_{d\mid n}\mu(d)
=
\begin{cases}
1,&n=1,\\
0,&n>1.
\end{cases}
}
\]

### 7.1. Chứng minh bằng các tập con nguyên tố

Giả sử n>1 có r nguyên tố phân biệt.

Chỉ những ước square-free có mu khác 0. Mỗi ước đó tương ứng một tập con của r nguyên tố:

- Tập con kích thước chẵn đóng góp +1.
- Tập con kích thước lẻ đóng góp -1.

Tổng là khai triển:

\[
(1-1)^r=0.
\]

Với n=1, chỉ có ước 1 và mu(1)=1.

Ví dụ các ước của 12:

~~~text
d:       1  2  3  4  6 12
mu(d):   1 -1 -1  0  1  0
~~~

Tổng bằng 0.

### 7.2. Hàm chỉ thị nguyên tố cùng nhau

Áp dụng cho \(g=\gcd(a,b)\):

\[
\boxed{
[\gcd(a,b)=1]
=
\sum_{d\mid\gcd(a,b)}\mu(d)
}.
\]

Ký hiệu [điều kiện] bằng 1 khi điều kiện đúng và 0 khi sai.

Điều kiện d | gcd(a,b) tương đương đồng thời:

\[
d\mid a,\qquad d\mid b.
\]

Do đó:

\[
[\gcd(a,b)=1]
=
\sum_{\substack{d\mid a\\d\mid b}}\mu(d).
\]

Đây là bước thay một điều kiện gcd bằng tổng theo các ước chung. Sau khi đổi thứ tự cộng, số bội trong một miền thường có công thức đơn giản.

### 7.3. Dấu âm là cần thiết

Các số hạng âm không phải một lỗi của phép đếm. Chúng loại phần bị tính trùng.

Kết quả cuối của một bài đếm là không âm, nhưng từng đóng góp có thể âm. Phải dùng kiểu có dấu cho:

- Mu.
- Tổng tiền tố mu.
- Hệ số và biến tích lũy trong công thức.

Một mảng unsigned cho mu sẽ biến -1 thành một số rất lớn theo quy tắc chuyển kiểu.

## 8. Nghịch đảo Möbius trên quan hệ ước

Giả sử có:

\[
F(n)=\sum_{d\mid n}f(d).
\]

Khi đó:

\[
\boxed{
f(n)
=
\sum_{d\mid n}\mu(d)F(n/d)
}.
\]

Một dạng tương đương, đổi biến ước, là:

\[
f(n)=\sum_{d\mid n}\mu(n/d)F(d).
\]

Không cần nghịch đảo modulo hoặc phép chia cho một giá trị của F. Đây là phép khử một tổng trên cấu trúc các ước.

### 8.1. Chứng minh bằng đổi thứ tự tổng

Thay định nghĩa F:

\[
\sum_{d\mid n}\mu(d)F(n/d)
=
\sum_{d\mid n}\mu(d)
\sum_{e\mid n/d}f(e).
\]

Một e được xét khi e | n; với e cố định, d chạy qua mọi ước của n/e. Vì vậy tổng bằng:

\[
\sum_{e\mid n}
f(e)
\sum_{d\mid n/e}\mu(d).
\]

Tổng trong chỉ khác 0 khi n/e=1, tức e=n. Khi đó tổng trong bằng 1.

Chỉ còn f(n).

### 8.2. Lấy lại phi từ tổng các ước

Đã biết:

\[
n=\sum_{d\mid n}\varphi(d).
\]

Đặt F(n)=n, f(n)=phi(n). Nghịch đảo cho:

\[
\boxed{
\varphi(n)
=
\sum_{d\mid n}\mu(d)\frac nd
}.
\]

Với n=12:

\[
\varphi(12)
=
12-6-4+2=4,
\]

trong đó chỉ d=1,2,3,6 có đóng góp khác 0.

Công thức tích nguyên tố của phi và công thức tổng mu là hai cách biểu diễn cùng một đại lượng.

### 8.3. Có thể làm việc theo modulo

Nếu f,F được yêu cầu theo modulo M, đẳng thức nghịch đảo vẫn dùng các phép cộng, trừ và nhân hệ số mu.

Không cần M nguyên tố vì không có bước chia modulo.

Nhưng các số hạng mu=-1 cần được chuẩn hóa đúng sau phép trừ. Giá trị n/d trong công thức phi là thương số nguyên vì d là ước, không phải phép nghịch đảo của d modulo M.

Không thay n/d bằng n·inverse(d) khi d có thể không khả nghịch theo M.

## 9. Tổng trên bội và phép nghịch đảo hữu hạn

Một quan hệ khác thường gặp:

\[
F(d)=\sum_{\substack{k\ge1\\kd\le N}}f(kd).
\]

F(d) là tổng đóng góp của những giá trị chia hết cho d, chứ không phải tổng trên các ước của d.

Khi đó:

\[
\boxed{
f(d)
=
\sum_{k=1}^{\lfloor N/d\rfloor}
\mu(k)F(kd)
}.
\]

### 9.1. Vì sao không dùng nhầm hướng?

Thay F(kd):

\[
\sum_k\mu(k)\sum_jf(jkd).
\]

Với t=jk cố định, hệ số của f(td) là:

\[
\sum_{k\mid t}\mu(k),
\]

chỉ bằng 1 khi t=1 và bằng 0 ở các t khác.

Mẫu chứng minh giống mục 8, nhưng đối tượng quan hệ đã đổi từ ước sang bội. Viết đúng F trước khi chọn công thức.

### 9.2. Cách khử theo bội từ lớn về nhỏ

Nếu cần toàn bộ f[1..N], còn có cách:

\[
f(d)
=
F(d)-\sum_{\substack{k\ge2\\kd\le N}}f(kd).
\]

Duyệt d từ N giảm về 1 để mọi f(kd) đã biết.

Tổng số cặp (d,k) là:

\[
\sum_{d=1}^{N}\left\lfloor\frac Nd\right\rfloor
=
O(N\log N).
\]

Cách này không cần mu, nhưng vẫn dựa trên cùng quan hệ chia hết.

Một phép biến đổi trên mọi ước hoặc mọi bội không tự có thời gian O(N) chỉ vì mu được sàng trong O(N). Phải tính riêng số cặp ước–bội được duyệt.

## 10. Đếm cặp nguyên tố cùng nhau trong hình chữ nhật

Cần:

\[
C(A,B)
=
\#\{(a,b):1\le a\le A,\ 1\le b\le B,\ \gcd(a,b)=1\}.
\]

Dùng hàm chỉ thị:

\[
C(A,B)
=
\sum_{a=1}^{A}\sum_{b=1}^{B}
\sum_{\substack{d\mid a\\d\mid b}}\mu(d).
\]

Đổi thứ tự cộng theo d:

- Có \(\lfloor A/d\rfloor\) bội của d trong [1,A].
- Có \(\lfloor B/d\rfloor\) bội của d trong [1,B].
- Hai tọa độ được chọn độc lập.

Suy ra:

\[
\boxed{
C(A,B)
=
\sum_{d=1}^{\min(A,B)}
\mu(d)
\left\lfloor\frac Ad\right\rfloor
\left\lfloor\frac Bd\right\rfloor
}.
\]

Nếu A=0 hoặc B=0, tổng rỗng và kết quả 0.

### 10.1. Ví dụ A=4, B=6

Các d có thể góp:

| d | mu(d) | floor(4/d) | floor(6/d) | Đóng góp |
|---:|---:|---:|---:|---:|
| 1 | 1 | 4 | 6 | 24 |
| 2 | -1 | 2 | 3 | -6 |
| 3 | -1 | 1 | 2 | -2 |
| 4 | 0 | 1 | 1 | 0 |

Tổng:

\[
C(4,6)=24-6-2=16.
\]

Không yêu cầu A=B. Công thức phi của một miền tam giác không được dùng nguyên cho một hình chữ nhật bất kỳ.

### 10.2. Gcd đúng bằng g

Với g dương:

\[
\gcd(a,b)=g
\iff
a=gu,\ b=gv,\ \gcd(u,v)=1.
\]

Do đó:

\[
\boxed{
E_g(A,B)
=
C\left(
\left\lfloor\frac Ag\right\rfloor,
\left\lfloor\frac Bg\right\rfloor
\right)
}.
\]

Ví dụ A=4,B=6,g=2:

\[
E_2(4,6)=C(2,3)=5.
\]

Các cặp gốc là:

\[
(2,2),(2,4),(2,6),(4,2),(4,6).
\]

Gcd mục tiêu g=0 không thuộc giao diện miền dương. Không chia A,B cho 0 rồi cố dùng công thức này.

### 10.3. “Chia hết cho g” khác “gcd bằng g”

Số cặp có cả hai tọa độ chia hết cho g là:

\[
\left\lfloor\frac Ag\right\rfloor
\left\lfloor\frac Bg\right\rfloor.
\]

Nó gồm cả những cặp có gcd=2g,3g,..., không chỉ gcd=g.

Đây chính là một quan hệ tổng trên bội của gcd. Möbius hoặc phép khử từ lớn về nhỏ giúp tách phần “đúng bằng”.


## 11. Gom những giá trị d cho cùng thương nguyên

Công thức cặp coprime có một tổng tới min(A,B). Nếu có nhiều truy vấn, duyệt từng d có thể vẫn quá chậm.

Các thương:

\[
\left\lfloor\frac Ad\right\rfloor,\qquad
\left\lfloor\frac Bd\right\rfloor
\]

không đổi trên nhiều khoảng d liên tiếp.

Giả sử đang ở l≤min(A,B). Đặt:

\[
q_A=\left\lfloor\frac Al\right\rfloor,
\qquad
q_B=\left\lfloor\frac Bl\right\rfloor.
\]

Cả hai đều dương. Điểm cuối lớn nhất giữ nguyên hai thương là:

\[
\boxed{
r=
\min\left(
\left\lfloor\frac A{q_A}\right\rfloor,
\left\lfloor\frac B{q_B}\right\rfloor,
\min(A,B)
\right)
}.
\]

Sau đó chuyển l=r+1.

### 11.1. Vì sao r=A/qA cho một thương?

Với d≥l, thương A/d không tăng.

Để nó còn bằng qA, cần d≤floor(A/qA). Nếu d lớn hơn mốc đó, A/d nhỏ hơn qA.

Vì qA đã là thương tại l, mọi d từ l tới mốc này giữ nguyên giá trị. Với hai thương, lấy điểm cuối nhỏ hơn.

### 11.2. Dùng tổng tiền tố mu

Đặt:

\[
M[0]=0,
\]

\[
M[t]=\sum_{d=1}^{t}\mu(d).
\]

M là tổng tiền tố Möbius, thường gọi là hàm Mertens tại các đối số nguyên.

Trên một khối [l,r], đóng góp vào C là:

\[
\boxed{
(M[r]-M[l-1])q_Aq_B
}.
\]

Thay vì cộng từng mu(d), chỉ đọc hai ô prefix.

M[t] có thể âm. Giữ nó và hệ số khối bằng kiểu có dấu.

### 11.3. Ví dụ A=10, B=12

Các khối chung là:

| [l,r] | floor(10/d) | floor(12/d) |
|---|---:|---:|
| [1,1] | 10 | 12 |
| [2,2] | 5 | 6 |
| [3,3] | 3 | 4 |
| [4,4] | 2 | 3 |
| [5,5] | 2 | 2 |
| [6,6] | 1 | 2 |
| [7,10] | 1 | 1 |

Khối cuối gom bốn số hạng mu vào một hiệu prefix. Với đầu mút lớn hơn, các khối ở phần d lớn thường dài hơn đáng kể.

Không dùng chỉ r=A/(A/l) cho hình chữ nhật khi thương B/d có thể đổi sớm hơn. Cần giao cả hai điểm cuối.

### 11.4. Số khối

Dãy \(\lfloor N/d\rfloor\) chỉ có \(O(\sqrt N)\) giá trị khác nhau:

- Với d≤√N, có nhiều nhất √N vị trí.
- Với d>√N, thương nhỏ hơn √N nên có nhiều nhất √N giá trị.

Các điểm thay đổi của hai dãy thương ghép lại cho cận:

\[
O(\sqrt A+\sqrt B)
\]

khối, và không thể nhiều hơn min(A,B) khối nếu miền không rỗng.

Với A=B=N, cận trở thành O(√N).

Tiền xử lý mu và prefix không được tính vào cận truy vấn này. Nếu vẫn sàng lại tới N cho mỗi truy vấn, lợi ích gom khối không loại được công việc tiền xử lý lặp.

## 12. Tổng gcd của các cặp bằng phi

Cần:

\[
H(A,B)
=
\sum_{a=1}^{A}\sum_{b=1}^{B}\gcd(a,b).
\]

Dùng:

\[
g=\sum_{d\mid g}\varphi(d).
\]

Suy ra:

\[
H(A,B)
=
\sum_a\sum_b
\sum_{\substack{d\mid a\\d\mid b}}\varphi(d).
\]

Đổi thứ tự:

\[
\boxed{
H(A,B)
=
\sum_{d=1}^{\min(A,B)}
\varphi(d)
\left\lfloor\frac Ad\right\rfloor
\left\lfloor\frac Bd\right\rfloor
}.
\]

Cấu trúc giống hệt công thức coprime, nhưng trọng số là phi thay vì mu.

### 12.1. Ví dụ A=4, B=6

\[
H(4,6)
=
1\cdot4\cdot6
+
1\cdot2\cdot3
+
2\cdot1\cdot2
+
2\cdot1\cdot1.
\]

Kết quả:

\[
24+6+4+2=36.
\]

Tổng gcd luôn là tổng không âm; phi không tạo các số hạng loại trừ như mu.

### 12.2. Dùng cùng khung gom khối

Đặt:

\[
P[t]=\sum_{d=1}^{t}\varphi(d).
\]

Trên [l,r], đóng góp là:

\[
(P[r]-P[l-1])q_Aq_B.
\]

Một hàm tổng quát nhận mảng prefix trọng số có thể dùng cho cả:

- Cặp coprime với prefix mu.
- Tổng gcd với prefix phi.

Chỉ tái dùng khung khi công thức toán học đã đưa về đúng dạng trọng số nhân hai thương. Không thay tùy ý mu bằng một mảng khác rồi coi ý nghĩa phép đếm giữ nguyên.

### 12.3. Một công thức tổng quát cho trọng số của gcd

Nếu muốn tính:

\[
\sum_{a,b}h(\gcd(a,b)),
\]

tìm f sao cho:

\[
h(n)=\sum_{d\mid n}f(d).
\]

Möbius cho:

\[
f(n)=\sum_{d\mid n}\mu(d)h(n/d).
\]

Khi đó:

\[
\sum_{a,b}h(\gcd(a,b))
=
\sum_d f(d)\left\lfloor\frac Ad\right\rfloor
\left\lfloor\frac Bd\right\rfloor.
\]

Hai trường hợp đã học:

- h(n)=[n=1] cho f=mu.
- h(n)=n cho f=phi.

Điều này cung cấp một cách tự suy công thức thay vì ghi nhớ từng bài riêng.

Còn phải tính chi phí xây f, prefix của f và miền số của h. Công thức tổng quát không tự cho một tiền xử lý tuyến tính cho mọi h.

## 13. Sàng tuyến tính đồng thời phi và mu

Cần nhiều giá trị phi,mu không vượt N. Dùng sàng tuyến tính với lp[i] là ước nguyên tố nhỏ nhất của i.

Khởi tạo:

\[
\varphi(1)=1,\qquad \mu(1)=1.
\]

Khi i là nguyên tố:

\[
\varphi(i)=i-1,\qquad \mu(i)=-1.
\]

Với một cặp sinh hợp lệ x=i·p, p≤lp[i], chia hai trường hợp.

### 13.1. p đã chia i

Trong cặp sinh tuyến tính, điều đó tương đương p=lp[i].

Nhân i thêm p làm tăng số mũ của một nguyên tố đã có:

\[
\boxed{\varphi(ip)=p\varphi(i)}.
\]

Vì ip có p² chia hết:

\[
\boxed{\mu(ip)=0}.
\]

Sau cặp này có thể dừng vòng nguyên tố cho i. Những p lớn hơn không thỏa p≤lp[i].

### 13.2. p chưa chia i

Với p<lp[i], p là một nguyên tố mới, nguyên tố cùng nhau với i.

Tính nhân cho:

\[
\boxed{\varphi(ip)=(p-1)\varphi(i)},
\]

\[
\boxed{\mu(ip)=-\mu(i)}.
\]

Nếu mu(i)=0 do một bình phương khác, dấu đổi vẫn cho 0, đúng vì ip vẫn chứa bình phương đó.

### 13.3. Ví dụ

| i | p | Quan hệ | phi(ip) | mu(ip) |
|---:|---:|---|---:|---:|
| 3 | 2 | p chưa chia i | phi(6)=2 | mu(6)=1 |
| 4 | 2 | p đã chia i | phi(8)=4 | mu(8)=0 |
| 5 | 3 | p chưa chia i | phi(15)=8 | mu(15)=1 |
| 6 | 2 | p đã chia i | phi(12)=4 | mu(12)=0 |
| 9 | 2 | p chưa chia i | phi(18)=6 | mu(18)=0 |

Sàng tuyến tính sinh mỗi hợp số đúng một lần bằng p là ước nguyên tố nhỏ nhất của nó. Vì vậy các công thức là phép **gán**, không phải phép cộng đóng góp từ nhiều cặp.

### 13.4. So với tính từng số bằng phân tích thừa số

Nếu chỉ có một n và đã có phân tích nguyên tố, công thức tích phi và định nghĩa mu là đủ.

Nếu có rất nhiều truy vấn x≤N hoặc cần prefix trên toàn miền, sàng một lần tiết kiệm việc phân tích lặp.

Không cần giữ bảng lp sau tiền xử lý nếu các truy vấn chỉ dùng phi,mu và prefix. Nhưng nếu còn factorize, bảng lp là dữ liệu cần giữ thêm.


## 14. Chương trình C++17 hoàn chỉnh

### 14.1. Đề bài minh họa

Đọc Q truy vấn thuộc năm loại:

~~~text
VALUES x
PHISUM n
COPRIME A B
EXACT A B g
GCDSUM A B
~~~

Ý nghĩa:

| Lệnh | Kết quả |
|---|---|
| VALUES x | Hai số phi(x), mu(x) |
| PHISUM n | \(\sum_{i=1}^{n}\varphi(i)\), tổng rỗng bằng 0 |
| COPRIME A B | Số cặp có thứ tự trong [1,A]×[1,B] có gcd=1 |
| EXACT A B g | Số cặp trong miền trên có gcd đúng bằng g |
| GCDSUM A B | Tổng gcd của mọi cặp trong miền trên |

Giới hạn:

\[
0\le Q\le2000,
\]

\[
1\le x\le10^6,
\]

\[
0\le n,A,B\le10^6,
\]

\[
1\le g\le10^9.
\]

Mọi truy vấn hợp lệ. Mỗi truy vấn in một dòng.

Chương trình đọc trước các truy vấn để chọn cận sàng cần thiết:

- VALUES cần tới x.
- PHISUM cần tới n.
- COPRIME và GCDSUM cần trọng số tới min(A,B).
- EXACT cần tới min(floor(A/g),floor(B/g)).

Các đầu mút A,B có thể lớn hơn cận sàng nếu min của chúng nhỏ. Chỉ số d của tổng, không phải đầu mút lớn nhất một cách máy móc, quyết định miền trọng số cần lưu.

### 14.2. Mã nguồn

~~~cpp
#include <algorithm>
#include <cassert>
#include <iostream>
#include <string>
#include <vector>

using namespace std;

struct ArithmeticTable {
    vector<int> phi;
    vector<int> mu;
    vector<long long> prefixPhi;
    vector<long long> prefixMu;

    explicit ArithmeticTable(int limit)
        : phi(limit + 1, 0),
          mu(limit + 1, 0),
          prefixPhi(limit + 1, 0),
          prefixMu(limit + 1, 0) {
        assert(limit >= 1);

        vector<int> leastPrime(limit + 1, 0);
        vector<int> primes;

        phi[1] = 1;
        mu[1] = 1;

        for (int value = 2; value <= limit; ++value) {
            if (leastPrime[value] == 0) {
                leastPrime[value] = value;
                primes.push_back(value);

                phi[value] = value - 1;
                mu[value] = -1;
            }

            for (int prime : primes) {
                if (
                    prime > leastPrime[value]
                    || prime > limit / value
                ) {
                    break;
                }

                int composite = value * prime;
                leastPrime[composite] = prime;

                if (prime == leastPrime[value]) {
                    phi[composite] = phi[value] * prime;
                    mu[composite] = 0;
                    break;
                }

                phi[composite] =
                    phi[value] * (prime - 1);
                mu[composite] = -mu[value];
            }
        }

        for (int value = 1; value <= limit; ++value) {
            prefixPhi[value] =
                prefixPhi[value - 1] + phi[value];

            prefixMu[value] =
                prefixMu[value - 1] + mu[value];
        }
    }
};

// Tính sum weight[d] * floor(A/d) * floor(B/d).
// prefix là tổng tiền tố của weight.
long long weightedPairSum(
    int first,
    int second,
    const vector<long long>& prefix
) {
    if (first == 0 || second == 0) {
        return 0;
    }

    int limit = min(first, second);
    assert(limit < static_cast<int>(prefix.size()));

    long long answer = 0;

    for (int left = 1; left <= limit; ) {
        int quotientFirst = first / left;
        int quotientSecond = second / left;

        int right = min({
            limit,
            first / quotientFirst,
            second / quotientSecond
        });

        long long coefficient =
            prefix[right] - prefix[left - 1];

        answer += coefficient
            * quotientFirst
            * quotientSecond;

        left = right + 1;
    }

    return answer;
}

struct Query {
    string operation;
    int first = 0;
    int second = 0;
    int divisor = 1;
};

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int queryCount;

    if (!(cin >> queryCount)) {
        return 0;
    }

    vector<Query> queries(queryCount);
    int requiredLimit = 1;

    for (Query& query : queries) {
        cin >> query.operation;

        if (
            query.operation == "VALUES"
            || query.operation == "PHISUM"
        ) {
            cin >> query.first;
            requiredLimit = max(requiredLimit, query.first);
        } else if (query.operation == "EXACT") {
            cin >> query.first
                >> query.second
                >> query.divisor;

            int reducedFirst = query.first / query.divisor;
            int reducedSecond = query.second / query.divisor;

            requiredLimit = max(
                requiredLimit,
                min(reducedFirst, reducedSecond)
            );
        } else {
            // COPRIME hoặc GCDSUM theo hợp đồng đầu vào.
            cin >> query.first >> query.second;

            requiredLimit = max(
                requiredLimit,
                min(query.first, query.second)
            );
        }
    }

    ArithmeticTable table(requiredLimit);

    for (const Query& query : queries) {
        if (query.operation == "VALUES") {
            cout << table.phi[query.first] << ' '
                 << table.mu[query.first] << '\n';
        } else if (query.operation == "PHISUM") {
            cout << table.prefixPhi[query.first] << '\n';
        } else if (query.operation == "COPRIME") {
            cout << weightedPairSum(
                query.first,
                query.second,
                table.prefixMu
            ) << '\n';
        } else if (query.operation == "EXACT") {
            cout << weightedPairSum(
                query.first / query.divisor,
                query.second / query.divisor,
                table.prefixMu
            ) << '\n';
        } else if (query.operation == "GCDSUM") {
            cout << weightedPairSum(
                query.first,
                query.second,
                table.prefixPhi
            ) << '\n';
        }
    }

    return 0;
}
~~~

### 14.3. Ví dụ đầu vào

~~~text
8
VALUES 1
VALUES 30
VALUES 36
COPRIME 4 6
EXACT 4 6 2
GCDSUM 4 6
PHISUM 5
COPRIME 0 6
~~~

Đầu ra:

~~~text
1 1
8 -1
12 0
16
5
36
10
0
~~~

Giải thích:

- Phi(30)=8; 30 có ba nguyên tố phân biệt và không có bình phương, nên mu(30)=-1.
- Phi(36)=12; 36 chứa bình phương nguyên tố nên mu(36)=0.
- Ba truy vấn cặp dùng các công thức đã suy ở trên.
- Tổng phi từ 1 tới 5 là \(1+1+2+2+4=10\).
- Miền [1,0] rỗng nên không có cặp.

### 14.4. Các trường hợp không tạo truy vấn thương hợp lệ

Nếu một đầu mút cặp bằng 0, weightedPairSum trả ngay. Không vào vòng để tính một thương bằng 0 rồi dùng nó làm số chia trong first/quotientFirst.

Khi vòng lặp chạy, left≤min(A,B), nên cả hai thương đều ít nhất 1.

Nếu một truy vấn EXACT có g>A hoặc g>B, một miền rút gọn bằng 0, do đó trả 0 qua cùng nhánh này.

PHISUM 0 đọc prefixPhi[0]=0. Nó không yêu cầu giá trị phi(0).

### 14.5. Vì sao các phép tính trong sàng vừa int?

Trong vòng sinh:

~~~cpp
prime > limit / value
~~~

được kiểm trước value*prime. Khi nhân, composite≤limit≤\(10^6\).

Phi(composite) luôn không vượt composite. Các công thức:

\[
p\varphi(i),\qquad(p-1)\varphi(i)
\]

chính là phi(composite), nên cũng không vượt \(10^6\).

Mu chỉ nhận -1,0,1. Int có dấu phù hợp cho cả bảng phi, mu và chỉ số trong hợp đồng này.

Nếu đổi cận sàng, vẫn phải kiểm cả kích thước mảng và các tích, thay vì chỉ đổi một hằng số.

### 14.6. Vì sao các tổng dùng long long?

Với A,B≤\(10^6\):

\[
C(A,B)\le AB\le10^{12}.
\]

Tổng gcd có cận thô:

\[
H(A,B)
\le
AB\min(A,B)
\le10^{18},
\]

vừa signed 64 bit.

Với tổng dùng mu, có thể chặn tổng trị tuyệt đối các số hạng một cách thô bởi:

\[
\min(A,B)\cdot AB\le10^{18}.
\]

Vì vậy các tổng từng phần có dấu cũng vừa long long, không chỉ đáp án cuối.

Trong phép tính khối, coefficient có kiểu long long **trước** khi nhân hai thương. Không tính quotientFirst*quotientSecond bằng int rồi mới nhân với coefficient.

Prefix phi có cận:

\[
\sum_{d=1}^{N}\varphi(d)
\le\frac{N(N+1)}2,
\]

nên cần long long khi N lớn. Prefix mu dùng long long có dấu để cùng giao diện và tránh nhầm với dữ liệu không âm.

### 14.7. Các giới hạn của giao diện

Chương trình không nhận:

- VALUES 0.
- Gcd mục tiêu g=0.
- Tọa độ âm.
- Các đầu mút vượt cận \(10^6\).

Nếu một đề có đầu mút lớn hơn nhiều, gom thương vẫn có ý nghĩa, nhưng không thể tự cấp một prefix tới toàn bộ min(A,B) nếu miền đó quá lớn.

Cần một phương pháp tính tổng tiền tố phi/mu phù hợp miền lớn hoặc một tổ chức tiền xử lý khác. Thay kiểu int bằng long long không giải quyết kích thước bảng và thời gian sàng.

## 15. Chi phí tiền xử lý và truy vấn

Gọi N là cận sàng đã chọn.

Sàng tuyến tính:

\[
O(N)
\]

thời gian, cùng O(N) cho hai prefix.

VALUES và PHISUM trả O(1).

COPRIME, EXACT và GCDSUM dùng:

\[
O(\sqrt A+\sqrt B)
\]

khối theo cận của hai dãy thương; EXACT dùng A,B sau chia g. Một miền rỗng được xử lý trong O(1).

Tổng thời gian:

\[
O\left(
N+Q+
\sum_{\text{truy vấn cặp}}
(\sqrt{A'}+\sqrt{B'})
\right),
\]

với \(A',B'\) là các đầu mút thật sự truyền vào hàm gom khối.

### 15.1. Bộ nhớ và vòng đời

Các mảng giữ sau tiền xử lý:

- phi,mu: hai mảng int.
- prefixPhi,prefixMu: hai mảng long long.
- Danh sách Q truy vấn.

Trong constructor còn có leastPrime và primes, được giải phóng khi tiền xử lý xong.

Nếu int chiếm 4 byte, long long chiếm 8 byte, riêng năm mảng dài N+1 cùng tồn tại ở đỉnh dùng khoảng:

\[
(3\cdot4+2\cdot8)(N+1)=28(N+1)
\]

byte, cộng danh sách nguyên tố và truy vấn.

Với N=\(10^6\), phần này khoảng 28 triệu byte. Cần tính thêm dung lượng thực của vector, chuỗi tên lệnh và phần quản lý khác khi giới hạn bộ nhớ sát.

Chương trình không giữ bảng lp sau khi sàng vì đầu ra không yêu cầu phân tích thừa số. Một bài cần factorize phải giữ hoặc xây thêm dữ liệu đó.


## 16. Tổng phi, phân số tối giản và cặp trong hình vuông

Với mẫu số b>1, có đúng phi(b) tử số:

\[
1\le a<b,\qquad \gcd(a,b)=1.
\]

Do đó, với N≥1, số phân số tối giản **nằm hẳn giữa 0 và 1** có mẫu số không vượt N là:

\[
\boxed{
\sum_{b=2}^{N}\varphi(b)
=
P[N]-1
}.
\]

Mỗi giá trị được viết ở dạng tối giản, nên không có hai mẫu số khác nhau đại diện cùng một phân số tối giản.

### 16.1. Cần ghi rõ có tính hai đầu hay không

Nếu còn tính 0 và 1 dưới dạng 0/1,1/1, thêm hai phần tử:

\[
P[N]+1
\]

với N≥1.

Nếu cho phép biểu diễn chưa tối giản, các phân số như 1/2,2/4,3/6 có thể bị đếm nhiều lần. Đó là một bài khác, không dùng ngay tổng phi để đếm số cặp tử–mẫu chưa rút gọn.

N=0 không có mẫu số dương hợp lệ trong các giao diện này, nên xử lý riêng thay vì dùng P[0]-1=-1.

### 16.2. Cặp có thứ tự trong hình vuông

Trong miền [1,N]²:

- Cặp có a<b được đếm bởi \(\sum_{b=2}^{N}\varphi(b)\).
- Cặp có a>b có cùng số lượng do đổi hai tọa độ.
- Trên đường chéo a=b, chỉ (1,1) có gcd=1.

Vì vậy với N≥1:

\[
\boxed{
C(N,N)=2P[N]-1
}.
\]

Ví dụ N=5:

\[
P[5]=10,
\]

\[
C(5,5)=19.
\]

Đây là một công thức nhanh O(1) sau prefix phi, đồng thời là quan hệ đối chiếu độc lập với tổng mu gom thương.

Với N=0, C(0,0)=0; không áp biểu thức 2P[0]-1.

### 16.3. Điểm nguyên nhìn thấy từ gốc

Một điểm dương (a,b) nhìn thấy từ gốc theo nghĩa đoạn thẳng không chứa điểm nguyên nào ở giữa khi:

\[
\gcd(a,b)=1.
\]

Nếu gcd=g>1, điểm (a/g,b/g) nằm trên cùng hướng và ở giữa. Nếu gcd=1, không thể chia hai tọa độ bởi cùng một số nguyên lớn hơn 1 để có điểm giữa theo hướng đó.

Do đó bài đếm điểm dương nhìn thấy trong hình chữ nhật chính là C(A,B).

Nếu đề tính cả các trục hoặc điểm gốc, phải thêm phần biên theo định nghĩa. Công thức miền dương không tự tính các điểm có tọa độ 0.

## 17. Đếm số không chứa bình phương nguyên tố

Một n dương là square-free khi không có p² nào chia n.

Ta có hàm chỉ thị:

\[
\boxed{
[n\text{ square-free}]
=
\sum_{d^2\mid n}\mu(d)
}.
\]

### 17.1. Chứng minh

Gọi Q là tập những nguyên tố p có p² | n.

Trong tổng, chỉ các d square-free có mu khác 0. Những d này được tạo từ các tập con của Q.

Nếu Q rỗng, chỉ có d=1 và tổng bằng 1.

Nếu Q không rỗng, tổng dấu là:

\[
(1-1)^{|Q|}=0.
\]

Đây là cùng cơ chế khử như tổng mu trên ước, nhưng điều kiện chia hết bây giờ là d² | n.

### 17.2. Đổi thứ tự để đếm tới X

Gọi Q(X) là số n trong [1,X] không chứa bình phương nguyên tố. Khi X≥1:

\[
Q(X)
=
\sum_{n=1}^{X}\sum_{d^2\mid n}\mu(d).
\]

Có \(\lfloor X/d^2\rfloor\) bội của d², nên:

\[
\boxed{
Q(X)
=
\sum_{d=1}^{\lfloor\sqrt X\rfloor}
\mu(d)\left\lfloor\frac X{d^2}\right\rfloor
}.
\]

X=0 cho tổng rỗng và kết quả 0.

Cần mu chỉ tới floor(√X), khác với công thức cặp coprime cần tới min(A,B).

### 17.3. Ví dụ X=20

Chỉ cần d=1,2,3,4:

\[
Q(20)
=
20-5-2+0=13.
\]

Các số được tính là:

~~~text
1 2 3 5 6 7 10 11 13 14 15 17 19
~~~

Số 1 được giữ vì không có bình phương nguyên tố nào chia nó. Số 0 không thuộc miền [1,X].

### 17.4. Số học và cận chi phí

Sau khi có mu tới √X, tổng trực tiếp dùng \(O(\sqrt X)\) số hạng.

Phép d*d phải được thực hiện trong kiểu đủ lớn trước phép chia. Với X≤\(10^{12}\), d≤\(10^6\), dùng long long cho bình phương là đủ.

Tính căn nguyên phải đúng ở các giá trị sát bình phương. Nếu lấy thiếu đúng một d có mu khác 0, có thể sai số đếm. Không dùng căn số thực rồi bỏ qua việc kiểm lại bằng số nguyên.

Đây là một ứng dụng riêng của bảng mu. Chương trình ở mục 14 không nhận truy vấn này; nếu thêm, cận tiền xử lý cần bao gồm căn nguyên của các X được hỏi.

## 18. Cặp phần tử từ một đa tập giá trị

Cho M phần tử dương:

\[
v_1,v_2,\ldots,v_M,\qquad v_i\le N.
\]

Các phần tử được phân biệt theo **chỉ số**, dù có cùng giá trị. Cần đếm cặp chỉ số i<j sao cho:

\[
\gcd(v_i,v_j)=1.
\]

Đặt:

\[
freq[x]=\#\{i:v_i=x\}.
\]

Số phần tử có giá trị chia hết cho d:

\[
\boxed{
B[d]=\sum_{\substack{x\le N\\d\mid x}}freq[x]
}.
\]

Có thể xây B bằng vòng trên các bội, thời gian O(N log N).

### 18.1. Đếm cặp không thứ tự với hai chỉ số khác nhau

Với d cố định, có:

\[
\binom{B[d]}2
\]

cặp chỉ số i<j mà cả hai giá trị chia hết cho d.

Áp dụng chỉ thị mu cho từng cặp:

\[
\boxed{
\#\{i<j:\gcd(v_i,v_j)=1\}
=
\sum_{d=1}^{N}
\mu(d)\binom{B[d]}2
}.
\]

Các bản sao cùng một giá trị vẫn là các phần tử khác nhau theo chỉ số. Không chuyển freq thành một cờ tồn tại nếu đề đếm cặp vị trí.

### 18.2. Ví dụ [1,2,2,3]

Có 6 cặp chỉ số tất cả. Chỉ cặp giữa hai phần tử giá trị 2 có gcd khác 1, nên đáp án 5.

Theo công thức:

- B[1]=4, cho \(+\binom42=6\).
- B[2]=2, cho \(-\binom22=-1\).
- B[3]=1, không có cặp.
- Các bội khác không đóng góp.

Tổng là 5.

Nếu chỉ xét tập nội dung {1,2,3}, số cặp không thứ tự chỉ còn 3. Hai mô hình đếm không tương đương.

### 18.3. Khi cho phép cặp có thứ tự và cùng chỉ số

Nếu đếm mọi (i,j), kể cả i=j, số cặp có hai giá trị chia hết cho d là:

\[
B[d]^2.
\]

Nếu đếm có thứ tự nhưng bắt buộc i khác j, dùng:

\[
B[d](B[d]-1).
\]

Nếu đếm i<j, dùng \(\binom{B[d]}2\).

Hàm Möbius chỉ khử điều kiện gcd; nó không tự chọn quy ước về thứ tự hay đường chéo. Đại lượng “dễ đếm trước khử” phải khớp miền cặp ngay từ đầu.

### 18.4. Phân bố gcd đúng bằng mỗi giá trị

Đặt:

\[
F[d]=\binom{B[d]}2,
\]

và G[g] là số cặp i<j có gcd đúng bằng g.

Mọi cặp mà cả hai giá trị chia hết cho d có gcd là một bội của d:

\[
F[d]=\sum_{\substack{k\ge1\\kd\le N}}G[kd].
\]

Có thể:

- Dùng nghịch đảo mu trên bội.
- Hoặc duyệt d giảm dần:

\[
\boxed{
G[d]
=
F[d]-\sum_{\substack{k\ge2\\kd\le N}}G[kd]
}.
\]

Cách thứ hai O(N log N) cho toàn bộ phân bố.

Kiểm lại:

\[
\sum_{g=1}^{N}G[g]=\binom M2.
\]

Mọi cặp giá trị dương có đúng một gcd dương, nên tổng không bỏ hoặc lặp cặp.

### 18.5. Tọa độ hoặc giá trị 0 cần tách riêng

Với một giá trị 0:

\[
\gcd(0,x)=x\quad(x>0).
\]

Mọi d dương đều chia 0, nên đưa 0 vào một bảng bội hữu hạn như một số dương bình thường không còn phản ánh cùng lập luận.

Nếu đề có số 0, tách các cặp chứa 0 theo định nghĩa gcd trước khi dùng công thức cho phần dương.

Ví dụ, một phần tử 0 chỉ nguyên tố cùng nhau với phần tử có giá trị 1. Không phải nó nguyên tố cùng nhau với mọi số hoặc với không số nào.

### 18.6. Tổ hợp và modulus hợp số

Nếu đáp án chỉ cần modulo M, phép khử mu vẫn làm được mà không cần M nguyên tố.

Nhưng \(\binom t2=t(t-1)/2\) có một phép chia nguyên chính xác. Nếu M chẵn, 2 không có nghịch đảo modulo M.

Có thể chia một trong t,t-1 cho 2 **trong số nguyên trước**, rồi nhân modulo bằng một cách an toàn. Không mặc định nhân với inverse(2) cho mọi modulus.

Đây là một ví dụ hai tầng điều kiện độc lập: phép nghịch đảo Möbius không cần modulus nguyên tố, còn một công thức tính dữ liệu đầu vào của nó có thể chứa phép chia cần xử lý riêng.

## 19. Tổ chức phép cộng theo ước và theo bội

Nếu đã có f[1..N] và cần:

\[
F[n]=\sum_{d\mid n}f[d],
\]

có thể:

~~~text
F[1..N] = 0
for d = 1..N:
    for multiple = d, 2d, 3d, ... <= N:
        F[multiple] += f[d]
~~~

Nếu cần:

\[
B[d]=\sum_{d\mid n}f[n],
\]

đổi hướng cập nhật:

~~~text
B[1..N] = 0
for d = 1..N:
    for multiple = d, 2d, 3d, ... <= N:
        B[d] += f[multiple]
~~~

Hai đoạn có cùng số cặp duyệt O(N log N), nhưng một đoạn cộng về bội, đoạn kia cộng về ước.

### 19.1. Viết một dòng ý nghĩa cho mỗi mảng

Các tên như count, sum hoặc ways chưa đủ để biết:

- Đếm giá trị đúng bằng d.
- Đếm giá trị chia hết cho d.
- Đếm ước của d.
- Đếm những đối tượng có gcd là một bội của d.

Nên ghi công thức hoặc một câu định nghĩa trước khi viết vòng lặp.

Một lỗi đổi nơi cập nhật có thể tạo một mảng số vẫn có vẻ hợp lý nhưng trả lời quan hệ ngược.

### 19.2. Không cập nhật tại chỗ nếu chưa chứng minh thứ tự

Nếu vừa cần giữ f ban đầu vừa xây F, dùng mảng riêng.

Một phép biến đổi tại chỗ có thể dùng giá trị đã được tổng hợp thay cho giá trị gốc, gây cộng trùng. Có những phép khử tại chỗ đúng nhờ thứ tự tăng hoặc giảm, nhưng phải chỉ rõ lúc nào một ô đã là giá trị cuối.

Công thức mu viết trực tiếp thường dùng mảng F đầu vào không đổi và mảng f đầu ra riêng, dễ theo dõi hơn ở bước đầu.

### 19.3. Các hàm trên ước là công cụ tái sử dụng

Ba đẳng thức quan trọng có thể được nhìn thống nhất:

\[
\sum_{d\mid n}1=\tau(n),
\]

\[
\sum_{d\mid n}\varphi(d)=n,
\]

\[
\sum_{d\mid n}\mu(d)=[n=1].
\]

Mỗi công thức có một đại lượng “đúng bằng” và một tổng trên quan hệ chia hết. Tìm đúng cặp đại lượng đó thường là bước quyết định trong bài đếm, trước khi tối ưu vòng lặp.


## 20. Những lỗi thường gặp

### 20.1. Để phi(1) hoặc mu(1) bằng 0

Số hạng d=1 trong công thức cặp coprime là AB. Nếu mu(1)=0, mất toàn bộ đóng góp gốc.

Đẳng thức tổng phi trên các ước cũng sai ngay tại n=1 nếu phi(1)=0.

Khởi tạo hai ô này trước vòng sàng từ 2.

### 20.2. Dùng tính nhân khi các đối số có gcd lớn hơn 1

Phi và mu nhân tính dưới điều kiện nguyên tố cùng nhau. Không có quy tắc chung:

\[
f(ab)=f(a)f(b)
\]

cho mọi cặp.

Trong sàng, phải tách “p đã chia i” và “p chưa chia i”. Dùng nhánh mới nguyên tố cho cả p đã có làm sai phi và bỏ mất giá trị mu=0.

### 20.3. Mu không phát hiện bình phương

Mu không chỉ là dấu theo số thừa số nguyên tố.

n=12 có ba thừa số khi tính lặp 2,2,3, nhưng mu(12)=0, không phải -1.

Một khi đã có bình phương nguyên tố, nhân thêm một nguyên tố khác không làm mu trở lại ±1.

### 20.4. Lưu mu hoặc hiệu prefix bằng kiểu unsigned

Mu có thể -1 và tổng tiền tố có thể âm. Hiệu của hai prefix cũng có thể âm.

Nếu vô tình chuyển sang unsigned trước phép nhân hai thương, một đóng góp loại trừ biến thành một số rất lớn.

Dùng kiểu signed cho cả trọng số, prefix và accumulator.

### 20.5. Đổi nhầm tổng trên ước với tổng trên bội

\[
F(n)=\sum_{d\mid n}f(d)
\]

khác:

\[
F(d)=\sum_{d\mid n,\ n\le N}f(n).
\]

Ghi rõ biến nào cố định, biến nào chạy, rồi mới chọn công thức nghịch đảo.

Một cách kiểm là viết dữ liệu N=6 và liệt kê các số được cộng vào F[2]. Tổng trên ước dùng 1,2; tổng trên bội dùng 2,4,6.

### 20.6. Nhầm gcd=1 với cả hai số đều nguyên tố

Cặp (8,9) được tính trong coprime dù không số nào nguyên tố.

Mu không lọc từng tọa độ thành nguyên tố; nó loại các ước nguyên tố chung.

### 20.7. Dùng phi cho hình chữ nhật tùy ý

\(2P[N]-1\) dùng cho hình vuông [1,N]² nhờ tính đối xứng qua đường chéo.

Với A khác B, không thay N bằng min(A,B) hoặc max(A,B) rồi dùng ngay công thức đó. Dùng tổng mu cho C(A,B), hoặc một công thức miền phù hợp được chứng minh riêng.

### 20.8. Quên chia cả hai đầu mút khi gcd mục tiêu là g

Điều kiện a=gu,b=gv làm miền mới là:

\[
u\le\lfloor A/g\rfloor,\qquad
v\le\lfloor B/g\rfloor.
\]

Không chỉ chia một đầu mút, không nhân đáp án coprime với g và không dùng g làm một trọng số trong công thức đếm đúng bằng.

### 20.9. Gom thương nhưng chỉ xét một trong hai đầu mút

Một khối của A/d có thể đi qua điểm thay đổi của B/d.

Điểm cuối phải lấy min của A/qA và B/qB. Bỏ một điều kiện có thể gom chung những số hạng không còn cùng hệ số.

Cũng cần chuyển left=right+1 để mọi d được dùng đúng một lần.

### 20.10. Nhân hai thương bằng int trước khi gán

A,B≤\(10^6\) nhưng AB có thể tới \(10^{12}\).

Đặt một toán hạng ở long long ngay từ đầu biểu thức. Trong mã, coefficient đã là long long nên phép nhân bắt đầu bằng kiểu rộng.

Đáp án cuối nhỏ không cứu một phép nhân trung gian đã tràn.

### 20.11. Giữ công thức đếm cặp nhưng đổi quy ước đường chéo

Các lựa chọn:

\[
B[d]^2,\quad B[d](B[d]-1),\quad\binom{B[d]}2
\]

lần lượt ứng với ba miền cặp khác nhau.

Không dùng một biểu thức rồi chia 2 cuối cùng mà quên các cặp i=j. Với giá trị 1, các cặp cùng chỉ số có gcd=1 thật sự góp vào công thức có đường chéo.

### 20.12. Coi sàng nhanh là đủ cho mọi bước

Sàng phi,mu tuyến tính không làm các phép biến đổi trên mọi cặp ước–bội trở thành tuyến tính.

Một tổng O(N) cho mỗi truy vấn vẫn thành O(QN) nếu gọi lặp. Một bảng prefix tới N rất lớn vẫn cần bộ nhớ O(N).

Tính riêng tiền xử lý, số truy vấn, số khối và chi phí biến đổi.

## 21. Bộ ca kiểm thử theo từng công thức

### 21.1. Giá trị phi và mu

| n | phi(n) | mu(n) |
|---:|---:|---:|
| 1 | 1 | 1 |
| 2 | 1 | -1 |
| 3 | 2 | -1 |
| 4 | 2 | 0 |
| 5 | 4 | -1 |
| 6 | 2 | 1 |
| 8 | 4 | 0 |
| 9 | 6 | 0 |
| 10 | 4 | 1 |
| 12 | 4 | 0 |
| 30 | 8 | -1 |
| 36 | 12 | 0 |
| 210 | 48 | 1 |

Các ca bao phủ:

- Đối số 1.
- Nguyên tố.
- Lũy thừa nguyên tố.
- Tích square-free có số nguyên tố chẵn/lẻ.
- Một bình phương kèm nguyên tố khác.
- Nhiều bình phương.

Chỉ thử số nguyên tố không kiểm được nhánh p đã chia i trong sàng.

### 21.2. Đẳng thức trên ước

Với từng n nhỏ, kiểm:

\[
\sum_{d\mid n}\varphi(d)=n,
\]

\[
\sum_{d\mid n}\mu(d)=[n=1],
\]

\[
\sum_{d\mid n}\mu(d)\frac nd=\varphi(n).
\]

Nên dùng một cách liệt kê ước độc lập và tính phép nhân trong kiểu đủ lớn.

Các đẳng thức hỗ trợ xác minh, nhưng không thay mọi đáp án trực tiếp. Các bảng sai theo cùng một quan hệ có thể thỏa một phần kiểm tra.

### 21.3. Đếm cặp và tổng gcd

| A | B | C(A,B) | H(A,B) |
|---:|---:|---:|---:|
| 0 | 6 | 0 | 0 |
| 1 | 1 | 1 | 1 |
| 2 | 2 | 3 | 5 |
| 3 | 3 | 7 | 12 |
| 4 | 6 | 16 | 36 |
| 5 | 5 | 19 | 37 |

Miền rỗng kiểm nhánh không chia cho thương 0.

A=B kiểm quan hệ với prefix phi. A khác B kiểm việc gom cả hai dãy thương.

### 21.4. Phân bố gcd của [1,4]×[1,6]

Số cặp có gcd đúng bằng:

| g | Số cặp |
|---:|---:|
| 1 | 16 |
| 2 | 5 |
| 3 | 2 |
| 4 | 1 |
| g≥5 | 0 |

Hai kiểm tra:

\[
16+5+2+1=24=4\cdot6,
\]

\[
1\cdot16+2\cdot5+3\cdot2+4\cdot1=36.
\]

Kiểm tra thứ nhất xác nhận phân bố bao phủ số cặp. Kiểm tra thứ hai liên hệ với tổng gcd.

### 21.5. Khối thương ở gần điểm thay đổi

Thử A,B có dạng:

- Bằng nhau.
- Một đầu mút bằng 1.
- Một đầu mút là bội của đầu kia.
- Hai đầu mút sát một bình phương.
- Hai đầu mút không bằng nhau như 8 và 10.
- Một đầu mút bằng 0.

Trong kiểm tra cục bộ, với mỗi khối [l,r], xác nhận mọi d trong khối thật sự giữ nguyên hai thương và r+1, nếu còn trong miền, làm ít nhất một thương đổi.

Mỗi khối phải không rỗng và left tăng nghiêm ngặt.

### 21.6. Các quy ước đường chéo

Với một đa tập chỉ có một phần tử giá trị 1:

- Cặp i<j: 0.
- Cặp có thứ tự i khác j: 0.
- Cặp có thứ tự cho phép i=j: 1.

Với hai phần tử giá trị 2:

- Không có cặp coprime ở bất kỳ quy ước nào.
- Có một cặp i<j có gcd=2.
- Có bốn cặp có thứ tự cho phép cùng chỉ số có gcd=2.

Các ca rất nhỏ này phát hiện nhầm quy ước tốt hơn một đa tập lớn.

### 21.7. Giá trị lớn trong miền hợp đồng

Cần kiểm cả:

- VALUES tại N lớn nhất.
- COPRIME và GCDSUM với A=B=\(10^6\).
- EXACT với g lớn hơn cả hai đầu mút.
- PHISUM 0.
- Q=0.
- Bộ truy vấn chỉ có miền cặp rỗng, nên cận sàng được giữ ở 1.

Không dùng một oracle int để kiểm các đáp án có thể tới hàng nghìn tỷ hoặc lớn hơn. Bộ đối chứng cũng phải dùng kiểu đủ rộng.

## 22. Đối chứng bằng phương pháp trực tiếp

### 22.1. Phi bằng gcd

Với n nhỏ, duyệt k=1..n và đếm:

\[
\gcd(k,n)=1.
\]

Đây là định nghĩa trực tiếp, không dùng lại công thức tích phi hoặc cùng nhánh sàng.

So kết quả với phi[n] trên mọi n nhỏ để kiểm cả nguyên tố lẫn hợp số.

### 22.2. Mu bằng phân tích thừa số

Với n nhỏ:

1. Thử chia để lấy số mũ của từng nguyên tố.
2. Nếu số mũ nào ít nhất 2, trả 0.
3. Nếu không, đếm số nguyên tố phân biệt và lấy dấu.
4. Với n=1, trả 1.

Không định nghĩa oracle bằng cùng cặp sinh tuyến tính; một lỗi trong điều kiện p chia i có thể bị sao chép sang cả hai bản.

### 22.3. Cặp bằng hai vòng lặp

Với A,B nhỏ:

~~~text
coprime = 0
gcdSum = 0
for a = 1..A:
    for b = 1..B:
        g = gcd(a,b)
        nếu g = 1: coprime++
        gcdSum += g
        exact[g]++
~~~

So ba đại lượng:

- COPRIME với coprime.
- GCDSUM với gcdSum.
- EXACT cho từng g với exact[g].

Cách này O(AB) lần tính gcd, chỉ dùng trên miền nhỏ. Nó xác minh trực tiếp ý nghĩa miền cặp và không dựa vào tổng mu.

### 22.4. So tổng từng d với tổng gom khối

Trên các đầu mút vừa phải, tính:

\[
\sum_{d=1}^{\min(A,B)}
w[d]\lfloor A/d\rfloor\lfloor B/d\rfloor
\]

bằng một vòng d, rồi so với weightedPairSum.

Nếu hai kết quả khác, tập trung vào:

- right của khối.
- Hiệu prefix.
- Kiểu nhân.
- Cập nhật left.

Nếu chúng bằng nhau nhưng cùng khác hai vòng gcd, vấn đề có thể ở bảng trọng số, công thức hoặc miền đếm. Tách các lớp giúp tránh sửa nhầm phần đã đúng.

### 22.5. Kiểm phép nghịch đảo bằng dữ liệu tự tạo

Chọn một dãy f nhỏ tùy ý, có thể có cả số âm.

1. Tạo F bằng tổng trên ước theo định nghĩa.
2. Áp dụng nghịch đảo mu để lấy f mới.
3. So từng ô với f ban đầu.

Làm tương tự với tổng trên bội và phép khử giảm dần.

Đừng chỉ dùng f=phi và F(n)=n. Dữ liệu quá đặc biệt có thể che một lỗi chỉ số hoặc một giá trị cơ sở.

### 22.6. Các quan hệ khi đổi đầu vào

- C(A,B)=C(B,A).
- H(A,B)=H(B,A).
- Tăng A hoặc B không làm hai đại lượng này giảm.
- Với N≥1, C(N,N)=2P[N]-1.
- Tổng số cặp EXACT trên mọi g là AB.
- Tổng g·EXACT là H(A,B).
- Với đa tập, hoán vị thứ tự phần tử giữ số cặp gcd theo chỉ số.

Không mọi tính chất đều đủ mạnh: một hàm luôn trả 0 cũng có thể đối xứng và không giảm. Kết hợp quan hệ cấu trúc với ca cố định và oracle trực tiếp.

## 23. Đọc phản hồi của hệ thống chấm

### 23.1. Wrong Answer ở số nhỏ hoặc lũy thừa nguyên tố

Kiểm phi[1],mu[1] và hai nhánh của sàng.

Nếu mu chỉ sai ở số chia hết cho p², kiểm bước đặt 0. Nếu phi sai ở p^e, kiểm công thức p·phi(i) khi p đã chia i.

Nếu sai ở tích nhiều nguyên tố, kiểm dấu mu và việc mỗi hợp số được sinh đúng một lần.

### 23.2. Wrong Answer ở truy vấn hình chữ nhật

Kiểm:

- Có dùng nhầm công thức hình vuông không.
- Có gom cả hai thương không.
- Dùng prefix[l-1] hay prefix[l].
- Có bỏ d=1 hoặc d=min(A,B) không.
- EXACT đã chia cả A và B cho g chưa.

Nếu đáp án âm cho một bài đếm, chưa thể chỉ “cộng một modulus” để chữa khi đề yêu cầu số chính xác. Cần tìm lỗi bảng, dấu hoặc miền.

### 23.3. Wrong Answer chỉ với số lớn

Kiểm kiểu của toàn biểu thức:

- Hai thương có bị nhân bằng int trước không.
- Prefix phi có dùng int không.
- Hệ số mu có bị chuyển unsigned không.
- Các phép nhân số lượng cặp có vượt miền không.
- Cận sàng có thật sự đủ cho chỉ số d lớn nhất không.

Nếu mở rộng A,B ngoài hợp đồng, kiểm lại cả cận \(AB\min(A,B)\), không chỉ cận AB.

### 23.4. Runtime Error

Các điểm dễ gây lỗi:

- VALUES 0 ngoài hợp đồng.
- EXACT có g=0 ngoài hợp đồng.
- Truy vấn prefix tới chỉ số chưa tiền xử lý.
- Chia cho qA hoặc qB bằng 0 ở miền cặp rỗng.
- Cấp mảng dài N thay vì N+1.
- Vòng sàng tính i·p trước khi kiểm cận.

Đọc trước truy vấn chỉ giúp chọn cận nếu việc xác định requiredLimit khớp mọi loại truy vấn thực sự được hỗ trợ.

### 23.5. Time Limit Exceeded hoặc Memory Limit Exceeded

Nếu nhiều truy vấn, không sàng phi/mu lại mỗi lần.

Nếu công thức đúng nhưng vẫn duyệt từng d tới N cho mọi truy vấn, cân nhắc prefix và gom thương.

Nếu bài chỉ cần phi cho một số đã phân tích thừa số, không nhất thiết tạo cả bốn bảng tới số đó.

Nếu miền giá trị rất lớn, O(N) tiền xử lý có thể không khả thi. Một cận truy vấn O(√N) sau prefix không làm chi phí tạo prefix biến mất.

Với bài trên đa tập, việc xây số phần tử chia hết cho mỗi d bằng các bội là O(N log N), cần được tính riêng với sàng O(N).


## 24. Bài tập tự thực hành

### 24.1. Đề bài

**Bài 1 — Phi và mu từ phân tích nguyên tố.**

Tính phi và mu của:

\[
1,\quad30,\quad210,\quad360.
\]

Với mỗi số, giải thích riêng:

1. Những nguyên tố nào xuất hiện trong tích của phi?
2. Có bình phương nguyên tố nào khiến mu bằng 0 không?
3. Nếu không, dấu mu được quyết định thế nào?

**Bài 2 — Lấy lại đóng góp từ tổng trên ước.**

Biết:

\[
F(n)=\sum_{d\mid n}f(d),
\]

và:

\[
F(1)=1,\quad F(2)=3,\quad F(3)=4,
\]

\[
F(4)=7,\quad F(6)=12.
\]

1. Tính f(4) bằng nghịch đảo Möbius.
2. Tính f(6).
3. Tính lại bằng cách khử các ước nhỏ hơn.
4. Vì sao không cần modulus nguyên tố nếu mọi giá trị chỉ được yêu cầu theo modulo M?

**Bài 3 — Phân bố gcd.**

Xét miền [1,4]×[1,6].

1. Tính C(4,6) bằng mu.
2. Tính số cặp có gcd đúng bằng 2,3,4.
3. Kiểm tổng số cặp theo phân bố gcd.
4. Dùng phi để tính tổng gcd.
5. Dùng phân bố ở câu 2 cùng C để kiểm lại tổng gcd.

**Bài 4 — Gom hai thương.**

Cho A=8,B=10.

1. Liệt kê các khối [l,r] mà cả floor(8/d),floor(10/d) đều không đổi.
2. Với khối cuối, tính tổng mu trên khối.
3. Tính C(8,10).
4. Tại sao không thể gom d=3 và d=4 chỉ vì floor(8/d) đều bằng 2?

**Bài 5 — Tổng phi và đường chéo.**

Cho N=6.

1. Tính P[6].
2. Có bao nhiêu phân số tối giản nằm hẳn giữa 0 và 1, mẫu số không vượt 6?
3. Nếu thêm 0/1 và 1/1, có bao nhiêu phần tử?
4. Có bao nhiêu cặp có thứ tự trong [1,6]² có gcd=1?
5. Có bao nhiêu cặp 1≤a<b≤6 có gcd=1?
6. Vì sao chỉ có một cặp trên đường chéo được tính?

**Bài 6 — Đa tập và chỉ số.**

Cho bốn phần tử:

~~~text
1 2 2 3
~~~

1. Tính B[1],B[2],B[3].
2. Tính số cặp i<j có gcd=1 bằng công thức mu.
3. Nếu đếm có thứ tự và i khác j, kết quả là bao nhiêu?
4. Nếu cho phép i=j, kết quả là bao nhiêu?
5. Nếu thêm một phần tử giá trị 0, số cặp i<j coprime tăng thêm bao nhiêu?

**Bài 7 — Không chứa bình phương nguyên tố.**

Dùng:

\[
Q(X)=\sum_{d\le\sqrt X}\mu(d)\lfloor X/d^2\rfloor
\]

để tính Q(30).

1. Những d nào phải xét?
2. Đóng góp của từng d là gì?
3. Vì sao d=4 không góp dù 16≤30?
4. Vì sao không cần xét d=6?
5. Số 1 có được tính không?

**Bài 8 — Điều kiện của công thức.**

Đánh giá:

1. Phi(ab)=phi(a)phi(b) với mọi a,b dương.
2. Mu(n)=0 khi n có một ước nguyên tố xuất hiện ít nhất hai lần.
3. Tổng mu trên các ước của n luôn bằng 0, kể cả n=1.
4. Nghịch đảo Möbius theo modulo yêu cầu modulus nguyên tố.
5. Số cặp có cả hai tọa độ chia hết cho g bằng số cặp có gcd đúng bằng g.
6. Prefix mu có thể âm.
7. Sàng mu trong O(N) làm phép biến đổi trên mọi cặp ước–bội tự động O(N).
8. Khi tính một tổng số nguyên chính xác, một đóng góp âm từ mu là bình thường.

### 24.2. Gợi ý

- Bài 1: \(210=2\cdot3\cdot5\cdot7\), \(360=2^3\cdot3^2\cdot5\).
- Bài 2: mu(4)=0, còn mu(6)=1.
- Bài 3: gcd=g chuyển thành coprime sau chia cả hai đầu mút cho g.
- Bài 4: khối phải giữ cả hai thương.
- Bài 5: phi(1)=1 nhưng không đại diện một phân số nằm hẳn giữa 0 và 1.
- Bài 6: đường chéo chỉ số có một đóng góp coprime từ phần tử giá trị 1.
- Bài 7: sqrt(30) có phần nguyên 5.
- Bài 8: tách giả thiết toán học, miền đếm và chi phí cài đặt.

### 24.3. Lời giải đối chiếu

**Bài 1.**

| n | Phi | Mu |
|---:|---:|---:|
| 1 | 1 | 1 |
| 30 | 8 | -1 |
| 210 | 48 | 1 |
| 360 | 96 | 0 |

Với 30:

\[
30\cdot\frac12\cdot\frac23\cdot\frac45=8.
\]

Có ba nguyên tố phân biệt, không có bình phương, nên mu=-1.

Với 210:

\[
210\cdot\frac12\cdot\frac23\cdot\frac45\cdot\frac67=48.
\]

Có bốn nguyên tố phân biệt, nên mu=1.

Với 360:

\[
360\cdot\frac12\cdot\frac23\cdot\frac45=96.
\]

Có \(2^2\) chia hết, nên mu=0; không cần tiếp tục đếm chẵn/lẻ các nguyên tố để quyết định dấu.

Với 1, cả tích nguyên tố và tập điều kiện loại đều rỗng; dùng giá trị cơ sở 1.

**Bài 2.**

\[
f(4)
=
\mu(1)F(4)+\mu(2)F(2)+\mu(4)F(1)
=
7-3=4.
\]

Với 6:

\[
f(6)
=
F(6)-F(3)-F(2)+F(1)
=
12-4-3+1=6.
\]

Khử trực tiếp:

\[
f(1)=1,
\]

\[
f(2)=3-1=2,
\]

\[
f(3)=4-1=3.
\]

Do đó:

\[
f(4)=7-f(1)-f(2)=4,
\]

\[
f(6)=12-f(1)-f(2)-f(3)=6.
\]

Phép nghịch đảo chỉ cộng, trừ và nhân với -1,0,1. Không cần phép chia modulo, nên modulus không cần nguyên tố.

**Bài 3.**

Tổng mu:

\[
C(4,6)=24-6-2=16.
\]

Các gcd khác:

\[
E_2=C(2,3)=5,
\]

\[
E_3=C(1,2)=2,
\]

\[
E_4=C(1,1)=1.
\]

Không có gcd≥5 vì tọa độ a≤4.

Tổng phân bố:

\[
16+5+2+1=24.
\]

Dùng phi:

\[
H(4,6)=24+6+4+2=36.
\]

Dùng phân bố:

\[
1\cdot16+2\cdot5+3\cdot2+4\cdot1=36.
\]

Hai cách có cùng kết quả nhưng mô tả hai cách nhóm khác nhau của các cặp.

**Bài 4.**

Các khối:

| [l,r] | floor(8/d) | floor(10/d) |
|---|---:|---:|
| [1,1] | 8 | 10 |
| [2,2] | 4 | 5 |
| [3,3] | 2 | 3 |
| [4,4] | 2 | 2 |
| [5,5] | 1 | 2 |
| [6,8] | 1 | 1 |

Trên [6,8]:

\[
\mu(6)+\mu(7)+\mu(8)=1-1+0=0.
\]

Vì mu(4)=0:

\[
C(8,10)
=
80-20-6+0-2+0=52.
\]

Không gom d=3,4 vì thương 10/d đổi từ 3 xuống 2, nên hệ số của mu không còn giống nhau.

**Bài 5.**

\[
P[6]=1+1+2+2+4+2=12.
\]

Phân số tối giản nằm hẳn giữa hai đầu:

\[
12-1=11.
\]

Có thêm 0/1,1/1:

\[
11+2=13.
\]

Cặp có thứ tự:

\[
C(6,6)=2\cdot12-1=23.
\]

Cặp có a<b là 11.

Trên đường chéo:

\[
\gcd(a,a)=a,
\]

chỉ a=1 cho gcd=1. Vì vậy chỉ có (1,1) và nó cần được tính đúng một lần khi ghép hai nửa đối xứng.

**Bài 6.**

\[
B[1]=4,\qquad B[2]=2,\qquad B[3]=1.
\]

Cặp i<j:

\[
\binom42-\binom22-\binom12
=
6-1-0=5.
\]

Cặp có thứ tự i khác j:

\[
2\cdot5=10.
\]

Cho phép cùng chỉ số, chỉ phần tử giá trị 1 có gcd với chính nó bằng 1, nên thêm 1:

\[
11.
\]

Thêm một phần tử 0 tạo đúng một cặp coprime mới với phần tử giá trị 1, vì gcd(0,x)=x. Số cặp i<j tăng 1 thành 6.

Không đưa 0 vào tổng bội của phần dương để suy các kết quả đó.

**Bài 7.**

Xét d=1,2,3,4,5:

\[
Q(30)
=
30-7-3+0-1=19.
\]

d=4 có mu(4)=0 vì 4 chứa \(2^2\), nên không góp dù d²=16 nằm trong miền.

d=6 không cần vì 6²=36>30, không số nào trong [1,30] chia hết cho 36.

Số 1 được tính. Nó không chia hết cho bình phương nguyên tố nào.

**Bài 8.**

1. **Sai.** Cần gcd(a,b)=1; a=4,b=2 là phản ví dụ.
2. **Đúng.** Đó là nhánh có bình phương nguyên tố.
3. **Sai.** Với n=1, tổng bằng 1.
4. **Sai.** Không có phép chia modulo trong công thức nghịch đảo.
5. **Sai.** Chia hết còn bao gồm gcd là các bội lớn hơn của g.
6. **Đúng.** Ví dụ M[3]=1-1-1=-1.
7. **Sai.** Duyệt mọi cặp ước–bội có tổng công việc O(N log N).
8. **Đúng.** Đó là cơ chế bao hàm–loại trừ; chỉ kết quả cuối của phép đếm phải không âm.

## 25. Quy trình áp dụng trong bài thi

1. Chốt đối số dương, số 0 ở biên, quy ước cặp và đường chéo.
2. Xác định đang đếm nguyên tố cùng nhau, gcd đúng bằng hay chỉ chia hết.
3. Dùng phi để đếm lớp nguyên tố cùng nhau hoặc khai triển trọng số gcd.
4. Dùng mu để khử các đóng góp trùng theo ước hoặc theo bội.
5. Viết rõ công thức tổng trước khi tối ưu vòng lặp.
6. Chọn phân tích từng số hoặc sàng chung theo số truy vấn và cận.
7. Khởi tạo phi(1)=mu(1)=1 và giữ mu bằng kiểu có dấu.
8. Tạo prefix nếu các hệ số còn lại giữ nguyên trên một khối.
9. Gom đồng thời mọi thương xuất hiện trong công thức.
10. Kiểm số trung gian, đối chiếu bằng gcd trực tiếp và các đẳng thức trên miền nhỏ.

Ba quan hệ trung tâm là:

\[
\boxed{\sum_{d\mid n}\varphi(d)=n}
\]

\[
\boxed{\sum_{d\mid n}\mu(d)=[n=1]}
\]

và:

\[
\boxed{
F(n)=\sum_{d\mid n}f(d)
\ \Longrightarrow\
f(n)=\sum_{d\mid n}\mu(d)F(n/d)
}.
\]

Phi mô tả số phần tử nguyên tố cùng nhau và các trọng số trên ước. Mu khử phần đóng góp lặp của quan hệ chia hết. Khi chuyển được câu hỏi gcd về những tổng này, nhiều bài đếm lớn trở thành một tiền xử lý số học và một số khối thương nguyên, thay cho duyệt mọi cặp.
