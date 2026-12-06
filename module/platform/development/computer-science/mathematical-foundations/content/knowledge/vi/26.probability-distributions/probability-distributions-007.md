# Phân phối đều rời rạc và phân phối đều liên tục

Khi chọn ngẫu nhiên một mặt của xúc xắc cân bằng, mỗi mặt có xác suất bằng nhau. Khi chọn đều một điểm trên đoạn thẳng, các khoảng có cùng độ dài có cùng xác suất được chọn. Hai tình huống đều thể hiện ý tưởng “đều”, nhưng đối tượng được chọn khác nhau: xúc xắc có một số hữu hạn kết quả riêng biệt, còn điểm trên đoạn có vô hạn không đếm được giá trị.

**Phân phối đều rời rạc** gán cùng một xác suất cho mỗi giá trị trong một tập hữu hạn. **Phân phối đều liên tục** có mật độ không đổi trên một khoảng hữu hạn. Phân biệt hai loại này giúp tránh nhầm xác suất của một điểm với mật độ xác suất, đồng thời chọn đúng công thức khi tính xác suất, kỳ vọng, phương sai hoặc mô phỏng.

Bài học thuộc chương **Phân phối xác suất** của module **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS**. Các mô hình đều xuất hiện trong thuật toán ngẫu nhiên, lấy mẫu, mô phỏng, kiểm thử và phân tích dữ liệu. Ta sẽ xây dựng từng phân phối từ giả thiết, suy ra hàm xác suất hoặc mật độ, rồi so sánh cách tính trên hai loại không gian mẫu.

Sau bài học, bạn có thể:

- Phân biệt biến ngẫu nhiên rời rạc và liên tục.
- Viết hàm khối xác suất của phân phối đều rời rạc.
- Viết mật độ và hàm phân phối tích lũy của phân phối đều liên tục.
- Tính xác suất biến cố, kỳ vọng và phương sai trong hai mô hình.
- Giải thích vì sao một điểm đơn lẻ có xác suất 0 trong phân phối đều liên tục.
- Chuyển đổi một biến ngẫu nhiên đều trên `[0,1]` sang khoảng khác.
- Chọn mô hình đều phù hợp với giả thiết và nhận biết khi nào giả thiết đồng đều không hợp lý.

## 1. Ý tưởng chung của phân phối đều

Một phân phối đều thể hiện sự cân bằng giữa các kết quả trong miền được mô hình hóa. Tuy nhiên, cách hiểu “các kết quả có cơ hội như nhau” phụ thuộc vào loại không gian mẫu.

- Với một tập hữu hạn các giá trị rời rạc, mỗi giá trị có cùng xác suất.
- Với một khoảng liên tục, mật độ xác suất không đổi; do đó xác suất của một khoảng con tỷ lệ với độ dài của khoảng con đó.

Hai định nghĩa này không thể thay thế cho nhau. Trong mô hình liên tục, không thể gán một xác suất dương như nhau cho từng điểm vì có vô hạn không đếm được điểm trong một khoảng.

### Chọn đúng đối tượng ngẫu nhiên

Ví dụ, “chọn một số từ 1 đến 10” có thể mang hai ý nghĩa:

- Chọn một số nguyên trong `{1,2,...,10}`: có 10 kết quả rời rạc.
- Chọn một số thực trong `[1,10]`: có vô hạn không đếm được kết quả liên tục.

Nếu chọn đều, hai mô hình cho xác suất khác nhau. Trong mô hình rời rạc, mỗi số nguyên có xác suất `1/10`. Trong mô hình liên tục, xác suất một điểm cụ thể như `X=4` bằng 0; xác suất của một khoảng được tính theo độ dài của nó.

## 2. Phân phối đều rời rạc

Một biến ngẫu nhiên X có **phân phối đều rời rạc** trên tập hữu hạn không rỗng:

\[
S=\{x_1,x_2,\ldots,x_n\}
\]

nếu mọi giá trị trong S có cùng xác suất:

\[
\boxed{P(X=x_i)=\frac1n,\quad i=1,2,\ldots,n.}
\]

Hàm `p_X(x)=P(X=x)` được gọi là **hàm khối xác suất** (probability mass function, PMF). Cụ thể:

\[
p_X(x)=
\begin{cases}
\dfrac1n,&x\in S,\\
0,&x\notin S.
\end{cases}
\]

Tổng xác suất trên toàn bộ miền giá trị bằng 1:

\[
\sum_{x\in S}p_X(x)=n\cdot\frac1n=1.
\]

Phân phối đều rời rạc theo nghĩa này cần một tập giá trị hữu hạn. Trên một tập đếm được vô hạn, không thể gán cùng một xác suất dương cho mọi điểm mà tổng vẫn bằng 1; nếu gán xác suất 0 cho mỗi điểm thì tổng xác suất cũng bằng 0.

### Hàm phân phối tích lũy

Với tập hữu hạn S gồm n giá trị, hàm phân phối tích lũy là:

\[
F_X(x)=P(X\le x)
=\frac{|\{s\in S:s\le x\}|}{n}.
\]

Nếu S là các số nguyên liên tiếp `{a,a+1,...,b}`, đặt `n=b−a+1`, ta có:

\[
F_X(x)=
\begin{cases}
0,&x<a,\\
\dfrac{\lfloor x\rfloor-a+1}{n},&a\le x<b,\\
1,&x\ge b.
\end{cases}
\]

Hàm này là hàm bậc thang: nó tăng một lượng `1/n` tại mỗi giá trị nguyên trong miền hỗ trợ.

### Ví dụ: xúc xắc cân bằng

Gọi X là số chấm xuất hiện khi tung một xúc xắc cân bằng sáu mặt. Khi đó:

\[
S=\{1,2,3,4,5,6\},\qquad P(X=k)=\frac16.
\]

Xác suất ra số chẵn:

\[
P(X\in\{2,4,6\})=\frac16+\frac16+\frac16=\frac12.
\]

Xác suất ra số lớn hơn 4:

\[
P(X>4)=P(X=5)+P(X=6)=\frac26=\frac13.
\]

### Phân phối đều trên các số nguyên liên tiếp

Một trường hợp thường gặp là X nhận một trong các số nguyên:

\[
\{a,a+1,\ldots,b\},\qquad a\le b,
\]

trong đó a,b là số nguyên. Số giá trị có thể nhận là:

\[
n=b-a+1.
\]

Do đó:

\[
\boxed{P(X=k)=\frac1{b-a+1},\quad k=a,a+1,\ldots,b.}
\]

Ví dụ, chọn đều một số nguyên từ 10 đến 15 có 6 kết quả. Xác suất chọn số nguyên tố là:

\[
P(X\in\{11,13\})=\frac26=\frac13.
\]

### Xác suất của một tập giá trị

Với mọi tập con `A⊆S`:

\[
\boxed{P(X\in A)=\frac{|A|}{|S|}.}
\]

Đây là công thức đếm trong trường hợp các giá trị đơn đồng khả năng. Nếu tập A chứa r giá trị trong tổng số n giá trị, xác suất bằng `r/n`.

## 3. Kỳ vọng và phương sai của phân phối đều rời rạc

Với X đều trên `S={x₁,...,xₙ}`, kỳ vọng là:

\[
\begin{aligned}
E[X]
&=\sum_{i=1}^{n}x_iP(X=x_i)\\
&=\frac1n\sum_{i=1}^{n}x_i.
\end{aligned}
\]

Vì mỗi giá trị có trọng số bằng nhau, kỳ vọng là trung bình cộng của các giá trị trong tập.

Phương sai:

\[
\boxed{\operatorname{Var}(X)=E[X^2]-(E[X])^2,}
\]

trong đó:

\[
E[X^2]=\frac1n\sum_{i=1}^{n}x_i^2.
\]

### Trường hợp số nguyên từ a đến b

Nếu X đều trên `{a,a+1,...,b}`, đặt `n=b−a+1`. Trung bình của dãy số nguyên liên tiếp là trung bình hai đầu:

\[
\boxed{E[X]=\frac{a+b}{2}.}
\]

Phương sai là:

\[
\boxed{\operatorname{Var}(X)=\frac{n^2-1}{12}
=\frac{(b-a+1)^2-1}{12}.}
\]

Độ lệch chuẩn là căn bậc hai của phương sai:

\[
\sigma_X=\sqrt{\frac{n^2-1}{12}}.
\]

### Ví dụ: chọn đều số nguyên từ 1 đến 6

Với `X∼Uniform{1,2,3,4,5,6}`, ta có:

\[
E[X]=\frac{1+6}{2}=3,5.
\]

Phương sai:

\[
\operatorname{Var}(X)=\frac{6^2-1}{12}
=\frac{35}{12}.
\]

Kỳ vọng 3,5 không phải là một kết quả có thể xuất hiện trên xúc xắc; nó là giá trị trung bình dài hạn của số chấm qua nhiều lần tung.

## 4. Phân phối đều liên tục

Một biến ngẫu nhiên liên tục X có **phân phối đều liên tục** trên khoảng `[a,b]`, với `a<b`, nếu mật độ xác suất không đổi trên khoảng đó và bằng 0 ở ngoài khoảng.

Hàm mật độ xác suất (probability density function, PDF) là:

\[
\boxed{
f_X(x)=
\begin{cases}
\dfrac1{b-a},&a\le x\le b,\\
0,&\text{ngoài }[a,b].
\end{cases}}
\]

Ký hiệu thường dùng:

\[
\boxed{X\sim U(a,b).}
\]

Mật độ phải có tích phân trên toàn trục bằng 1:

\[
\int_{-\infty}^{\infty}f_X(x)\,dx
=\int_a^b\frac1{b-a}\,dx=1.
\]

Mật độ `1/(b−a)` không phải xác suất tại một điểm. Xác suất được tính bằng tích phân mật độ trên một tập có độ dài dương.

### Ví dụ: chọn đều trên đoạn [2,8]

Nếu `X∼U(2,8)`, mật độ là:

\[
f_X(x)=
\begin{cases}
\dfrac16,&2\le x\le8,\\
0,&\text{ngoài đoạn này}.
\end{cases}
\]

Xác suất X nằm trong `[3,5]`:

\[
P(3\le X\le5)
=\int_3^5\frac16\,dx
=\frac{2}{6}=\frac13.
\]

Khoảng `[3,5]` dài 2 trong khi toàn đoạn `[2,8]` dài 6, nên xác suất bằng tỷ lệ độ dài `2/6`.

## 5. Hàm phân phối tích lũy của phân phối đều liên tục

Hàm phân phối tích lũy (cumulative distribution function, CDF) được định nghĩa:

\[
F_X(x)=P(X\le x).
\]

Với `X∼U(a,b)`, ta xét ba miền:

- Nếu `x<a`, không có giá trị nào của X nhỏ hơn hoặc bằng x, nên xác suất bằng 0.
- Nếu `a≤x≤b`, lấy tích phân mật độ từ a đến x.
- Nếu `x>b`, toàn bộ khoảng hỗ trợ đã được bao phủ, nên xác suất bằng 1.

Do đó:

\[
\boxed{
F_X(x)=
\begin{cases}
0,&x<a,\\
\dfrac{x-a}{b-a},&a\le x\le b,\\
1,&x>b.
\end{cases}}
\]

Trong khoảng `[a,b]`, CDF là một đường thẳng tăng đều từ 0 đến 1.

### Tính xác suất khoảng bằng CDF

Với `a≤c≤d≤b`:

\[
P(c\le X\le d)=F_X(d)-F_X(c)
=\frac{d-c}{b-a}.
\]

Đối với biến ngẫu nhiên liên tục, xác suất tại từng điểm bằng 0, nên có thể thay đổi dấu đóng hoặc mở ở hai đầu mà không làm đổi xác suất:

\[
P(c\le X\le d)
=P(c<X<d)
=P(c<X\le d).
\]

Điều này không đúng nói chung cho biến rời rạc, nơi một điểm có thể có xác suất dương.

## 6. Vì sao xác suất tại một điểm bằng 0?

Với `X∼U(a,b)`, mật độ hữu hạn và không đổi. Xác suất X đúng bằng một điểm c trong `[a,b]` là:

\[
P(X=c)=\int_c^c\frac1{b-a}\,dx=0.
\]

Một điểm có độ dài bằng 0, vì vậy diện tích dưới mật độ trên điểm đó bằng 0.

Không nên diễn giải `P(X=c)=0` thành “X không thể nhận giá trị c”. Trong mô hình liên tục, X vẫn có thể nhận bất kỳ giá trị nào trong khoảng; chỉ là mỗi giá trị đơn lẻ có xác suất bằng 0. Xác suất dương được gán cho những tập có độ dài dương, chẳng hạn một khoảng.

### Ví dụ

Nếu `X∼U(0,1)`:

\[
P(X=0,5)=0,
\]

nhưng:

\[
P(0,49\le X\le0,51)=0,02.
\]

Khoảng nhỏ quanh 0,5 có độ dài 0,02 nên có xác suất 0,02.

## 7. Kỳ vọng và phương sai của phân phối đều liên tục

Với `X∼U(a,b)`, kỳ vọng được tính bằng tích phân:

\[
\begin{aligned}
E[X]
&=\int_a^b x f_X(x)\,dx\\
&=\frac1{b-a}\int_a^b x\,dx\\
&=\frac1{b-a}\left[\frac{x^2}{2}\right]_a^b\\
&=\frac{a+b}{2}.
\end{aligned}
\]

Vì vậy:

\[
\boxed{E[X]=\frac{a+b}{2}.}
\]

Đây là trung điểm của khoảng.

Để tính phương sai, trước hết:

\[
\begin{aligned}
E[X^2]
&=\frac1{b-a}\int_a^b x^2\,dx\\
&=\frac{b^3-a^3}{3(b-a)}\\
&=\frac{a^2+ab+b^2}{3}.
\end{aligned}
\]

Do đó:

\[
\begin{aligned}
\operatorname{Var}(X)
&=E[X^2]-(E[X])^2\\
&=\frac{a^2+ab+b^2}{3}
-\left(\frac{a+b}{2}\right)^2\\
&=\boxed{\frac{(b-a)^2}{12}}.
\end{aligned}
\]

Độ lệch chuẩn:

\[
\boxed{\sigma_X=\frac{b-a}{\sqrt{12}}.}
\]

### Ví dụ: thời điểm đến đều trong 10 phút

Giả sử thời điểm một yêu cầu đến, tính bằng phút sau mốc bắt đầu, được mô hình hóa bởi `X∼U(0,10)`. Khi đó:

\[
E[X]=5,\qquad
\operatorname{Var}(X)=\frac{100}{12}=\frac{25}{3}.
\]

Xác suất yêu cầu đến trong 2 phút đầu:

\[
P(0\le X\le2)=\frac2{10}=0,2.
\]

Đây là mô hình lý tưởng hóa. Trong hệ thống thực, thời điểm đến có thể tập trung theo giờ cao điểm hoặc chịu ảnh hưởng của tải; khi đó mật độ không còn đều.

## 8. So sánh hai phân phối đều

| Đặc điểm | Đều rời rạc | Đều liên tục |
|---|---|---|
| Miền giá trị | Tập hữu hạn | Khoảng liên tục hữu hạn |
| Hàm mô tả | PMF `p(x)` | PDF `f(x)` |
| Xác suất một giá trị | `1/n` trên n giá trị | 0 tại mỗi điểm |
| Xác suất một tập | Cộng PMF trên các giá trị | Tích phân PDF trên tập |
| Điều kiện chuẩn hóa | Tổng PMF bằng 1 | Tích phân PDF bằng 1 |
| Kỳ vọng | Trung bình các giá trị | Trung điểm `(a+b)/2` |
| Phương sai trên miền chuẩn | `(n²−1)/12` cho n số nguyên liên tiếp | `(b−a)²/12` |

Điểm giống nhau là xác suất được phân bố đồng đều theo các phần tử rời rạc hoặc theo độ dài trên khoảng. Điểm khác nhau nằm ở cách đo: đếm số giá trị trong mô hình rời rạc, đo độ dài trong mô hình liên tục.

## 9. Phép biến đổi từ phân phối đều chuẩn

Một biến ngẫu nhiên `U∼U(0,1)` có thể được biến đổi tuyến tính để tạo phân phối đều trên khoảng bất kỳ `[a,b]`, với `a<b`.

Đặt:

\[
\boxed{X=a+(b-a)U.}
\]

Khi U chạy từ 0 đến 1, X chạy từ a đến b. Vì phép biến đổi là tuyến tính và tăng, xác suất của các khoảng được bảo toàn theo tỷ lệ độ dài. Do đó:

\[
X\sim U(a,b).
\]

Ngược lại, nếu `X∼U(a,b)`, ta có:

\[
U=\frac{X-a}{b-a}\sim U(0,1).
\]

### Biến đổi kỳ vọng và phương sai

Với `X=a+cU`, trong đó `c=b−a>0`:

\[
E[X]=a+cE[U]=a+\frac c2=\frac{a+b}{2}.
\]

\[
\operatorname{Var}(X)=c^2\operatorname{Var}(U)
=\frac{(b-a)^2}{12}.
\]

### Ví dụ

Một bộ sinh tạo `U∼U(0,1)`. Muốn tạo số thực đều trên `[20,50]`, đặt:

\[
X=20+30U.
\]

Nếu U nhận giá trị 0,4 thì X bằng 32. Mô hình lý thuyết cho `X∼U(20,50)`.

## 10. Mô phỏng phân phối đều rời rạc

Để tạo số nguyên đều từ a đến b, ta cần mỗi số nguyên trong đoạn có cùng xác suất. Nếu một bộ sinh cung cấp các bit độc lập và công bằng, có thể dùng **lấy mẫu loại bỏ** (rejection sampling):

```text
uniformInteger(a, b):
    n = b - a + 1
    k = ceil(log2(n))

    repeat:
        r = random k-bit integer in [0, 2^k - 1]
    until r < n

    return a + r
```

Khi chấp nhận, r có thể là bất kỳ số nào trong `0,...,n−1`. Mỗi giá trị được tạo bởi đúng một chuỗi k bit và các chuỗi bit có xác suất bằng nhau, nên kết quả trả về là đều trên `{a,...,b}`.

Nếu n là lũy thừa của 2, không có giá trị nào bị loại. Nếu n không phải lũy thừa của 2, một số giá trị r trong `[n,2^k−1]` bị loại; việc loại bỏ này tránh thiên lệch.

### Vì sao không luôn dùng phép modulo?

Một cách viết ngắn thường gặp là:

```text
return a + (randomInteger(0, M - 1) mod n)
```

Phép modulo chỉ cho phân phối đều nếu số lượng giá trị nguồn M chia hết cho n. Nếu không, một số phần dư xuất hiện nhiều hơn các phần dư khác. Ví dụ, lấy số đều từ 0 đến 7 rồi modulo 6: các phần dư 0 và 1 có hai giá trị nguồn ánh xạ tới, còn 2,3,4,5 chỉ có một giá trị nguồn. Kết quả bị lệch.

Trong triển khai thực tế, nên dùng hàm sinh số nguyên đều của thư viện đáng tin cậy hoặc phương pháp loại bỏ phù hợp. Mô hình lý thuyết giả định nguồn bit công bằng; chất lượng bộ sinh giả ngẫu nhiên là một vấn đề riêng.

## 11. Mô phỏng phân phối đều liên tục

Nếu có bộ sinh `U∼U(0,1)`, ta tạo biến liên tục đều trên `[a,b]` bằng:

```text
uniformReal(a, b):
    u = randomReal(0, 1)
    return a + (b - a) * u
```

Trong mô hình toán học, U có phân phối liên tục đều trên `[0,1]`. Trong máy tính, số thực được biểu diễn với độ chính xác hữu hạn nên tập giá trị sinh ra là hữu hạn; kết quả thực tế là một xấp xỉ rời rạc của mô hình liên tục.

### Kiểm tra mô phỏng

Để đánh giá một bộ sinh đều, có thể:

- Chia miền thành các khoảng con có cùng độ dài và so sánh tần suất rơi vào từng khoảng.
- Với phân phối đều rời rạc, đếm tần suất của từng giá trị.
- So sánh trung bình và phương sai mẫu với các giá trị lý thuyết.
- Lặp lại trên nhiều mẫu độc lập và dùng kiểm định thống kê phù hợp.

Tần suất quan sát không nhất thiết bằng xác suất lý thuyết trong một mẫu hữu hạn. Sai khác nhỏ là điều có thể xảy ra do biến thiên ngẫu nhiên; kiểm định cần xét kích thước mẫu và mức ý nghĩa.

## 12. Khi nào giả thiết phân phối đều phù hợp?

Phân phối đều là một giả thiết mô hình, không phải kết luận tự động từ việc không biết kết quả nào sẽ xảy ra.

### Tình huống thường phù hợp

- Tung xúc xắc được chế tạo và kiểm tra để có các mặt đồng khả năng.
- Chọn đều một chỉ số từ một mảng bằng cơ chế lấy mẫu không thiên lệch.
- Chọn một vị trí thực trên đoạn bằng cơ chế có mật độ không đổi theo độ dài.
- Chọn một phần tử từ danh sách hữu hạn bằng quy trình chọn đều.

### Tình huống cần thận trọng

- Chọn một người từ danh sách nhưng các người có trọng số chọn khác nhau.
- Chọn thời điểm yêu cầu đến trong hệ thống có tải thay đổi theo thời gian.
- Dùng bộ sinh giả ngẫu nhiên có thiên lệch hoặc ánh xạ modulo không cân bằng.
- Chọn một số thực bằng cách chọn số chữ số thập phân hữu hạn; cơ chế này tạo tập rời rạc, không phải phân phối liên tục chính xác.
- Chọn ngẫu nhiên một điểm trên một hình mà cơ chế chọn có thể làm mật độ không đều theo diện tích.

Khi mô hình không đều, cần xác định phân phối phù hợp từ cơ chế sinh dữ liệu hoặc từ giả thiết đã cho, thay vì ép dùng công thức đều.

## 13. Những lỗi thường gặp

- **Nhầm PMF với PDF:** PMF gán xác suất cho từng giá trị rời rạc; PDF là mật độ, không phải xác suất tại điểm.
- **Cho rằng mọi giá trị trong một khoảng đều có xác suất bằng nhau:** với liên tục, xác suất của khoảng tỷ lệ với độ dài; xác suất mỗi điểm bằng 0.
- **Dùng `1/n` cho mô hình liên tục:** một khoảng chứa vô hạn không đếm được điểm nên không thể chia xác suất đều dương cho từng điểm.
- **Quên tính số giá trị nguyên là `b−a+1`:** hai đầu mút đều được tính trong tập số nguyên từ a đến b.
- **Dùng độ dài khoảng sai:** với `U(a,b)`, mẫu số là `b−a`, không phải `b−a+1`.
- **Quên điều kiện `a<b`:** nếu a=b, công thức mật độ `1/(b−a)` không xác định; trường hợp suy biến cần mô hình riêng.
- **Nghĩ mật độ có thể lớn hơn 1 là sai:** mật độ là xác suất trên một đơn vị độ dài; nó có thể lớn hơn 1 nếu khoảng hỗ trợ ngắn, miễn tích phân bằng 1.
- **Nhầm kỳ vọng với giá trị có thể xảy ra:** kỳ vọng có thể nằm giữa các giá trị rời rạc và không nhất thiết thuộc miền giá trị.
- **Dùng modulo gây thiên lệch:** nếu kích thước miền nguồn không chia hết cho số giá trị đích, số giá trị nguồn ánh xạ tới mỗi phần dư có thể khác nhau.
- **Coi số thực máy tính là liên tục chính xác:** máy tính chỉ biểu diễn hữu hạn giá trị; mô hình liên tục là lý tưởng hóa.
- **Suy ra phân phối đều từ thiếu thông tin:** không biết cơ chế không có nghĩa là mọi kết quả đồng khả năng.

## 14. Quy trình giải bài toán phân phối đều

Khi gặp bài toán, hãy làm theo các bước:

1. **Xác định kiểu biến:** X nhận các giá trị rời rạc hay liên tục?
2. **Xác định miền hỗ trợ:** tập hữu hạn S hay khoảng `[a,b]`? Hai đầu mút có ý nghĩa gì?
3. **Kiểm tra giả thiết đều:** vì sao các giá trị rời rạc đồng khả năng hoặc mật độ liên tục không đổi?
4. **Chọn hàm phù hợp:** PMF cho rời rạc, PDF và CDF cho liên tục.
5. **Tính biến cố:** cộng xác suất các giá trị hoặc tích phân mật độ trên miền cần xét.
6. **Tính đặc trưng nếu cần:** dùng tổng cho kỳ vọng rời rạc hoặc tích phân cho kỳ vọng liên tục; tính phương sai từ `E[X²]−E[X]²`.
7. **Kiểm tra chuẩn hóa:** tổng PMF hoặc tích phân PDF phải bằng 1.
8. **Kiểm tra đơn vị và biên:** xác suất nằm trong `[0,1]`; với liên tục, mật độ có đơn vị nghịch đảo độ dài.
9. **Nêu giới hạn mô hình:** phân biệt phân phối lý thuyết với cách bộ sinh số thực tế hoạt động.

| Nếu đề bài nói... | Mô hình thường dùng | Công cụ tính |
|---|---|---|
| Chọn đều một phần tử trong n phần tử | Đều rời rạc | `P(X=x)=1/n` |
| Chọn đều một số nguyên từ a đến b | Đều rời rạc trên số nguyên liên tiếp | `1/(b−a+1)` |
| Chọn đều một số thực trên `[a,b]` | Đều liên tục `U(a,b)` | `f(x)=1/(b−a)` |
| Tính xác suất nằm trong `[c,d]` | Tùy kiểu biến | Đếm giá trị hoặc `(d−c)/(b−a)` |
| Tạo số thực đều từ `U(0,1)` | Biến đổi tuyến tính | `X=a+(b−a)U` |

## 15. Bài tập tự kiểm tra

**Bài 1 – Xúc xắc.** Gọi X là số chấm khi tung một xúc xắc cân bằng. Viết PMF của X và tính `P(X≥4)`, `E[X]` và `Var(X)`.

**Bài 2 – Số nguyên liên tiếp.** Chọn đều một số nguyên từ 12 đến 20. Tính xác suất chọn được số chia hết cho 3, kỳ vọng và phương sai.

**Bài 3 – Tập giá trị tùy ý.** X đều trên tập `{−2,0,3,7}`. Tính PMF, `E[X]` và `Var(X)`.

**Bài 4 – Mật độ liên tục.** Cho `X∼U(2,8)`. Viết PDF và CDF; tính `P(3≤X≤5)`, `P(X>6)` và `P(X=4)`.

**Bài 5 – Kỳ vọng và phương sai.** Với `X∼U(−1,5)`, tính kỳ vọng, phương sai và độ lệch chuẩn.

**Bài 6 – Biến đổi tuyến tính.** Nếu `U∼U(0,1)` và `X=10+20U`, xác định phân phối của X, kỳ vọng và phương sai.

**Bài 7 – Điểm và khoảng.** Giải thích vì sao với `X∼U(0,1)`, `P(X=0,25)=0` nhưng `P(0,2≤X≤0,3)=0,1`.

**Bài 8 – Mô phỏng số nguyên.** Muốn sinh số nguyên đều từ 0 đến 5 bằng nguồn 3 bit đều. Giải thích vì sao phép modulo 6 bị thiên lệch và mô tả cách lấy mẫu loại bỏ.

**Bài 9 – Chọn mô hình.** Với mỗi tình huống, xác định nên dùng mô hình đều rời rạc hay liên tục và nêu giả thiết cần có: (a) chọn một ngày trong 7 ngày với xác suất bằng nhau; (b) chọn thời điểm trong một giờ với mật độ không đổi; (c) chọn một số nguyên từ 100 đến 999; (d) chọn một số thực từ đoạn `[−2,4]`.

**Bài tập tổng hợp:** Một hệ thống mô phỏng thời điểm hoàn tất một tác vụ trong khoảng từ 4 đến 12 giây bằng `X∼U(4,12)`. Hãy viết PDF và CDF; tính xác suất tác vụ hoàn tất trong 3 giây đầu của khoảng, xác suất mất hơn 10 giây, kỳ vọng và phương sai. Sau đó đề xuất cách sinh X từ một biến `U∼U(0,1)` và nêu một lý do khiến mô hình đều có thể không phù hợp với dữ liệu thực tế.

Phân phối đều rời rạc chia xác suất bằng nhau cho từng giá trị trong một tập hữu hạn; phân phối đều liên tục giữ mật độ không đổi trên một khoảng và tính xác suất theo độ dài. Trước khi dùng công thức, hãy xác định loại biến, miền giá trị và cơ chế tạo kết quả. Khi mô phỏng, cần bảo đảm phép ánh xạ không tạo thiên lệch và phân biệt mô hình liên tục lý tưởng với số thực hữu hạn trong máy tính.
