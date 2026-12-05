# Tổng lũy thừa của số nguyên và các mẫu thường gặp

Trong toán rời rạc và phân tích thuật toán, ta thường phải cộng một dãy giá trị phụ thuộc vào chỉ số: tổng các số tự nhiên, tổng bình phương, tổng lập phương, tổng của một cấp số nhân hoặc tổng các biểu thức có thể triệt tiêu từng phần. Những tổng này có quy luật rõ ràng và thường xuất hiện khi đếm số thao tác, số phần tử được xử lý, số cách lựa chọn hoặc chi phí của một vòng lặp lồng nhau.

Một tổng lũy thừa cơ bản có dạng `1^p + 2^p + ... + n^p`, trong đó `p` là số nguyên không âm. Các công thức đóng giúp tính tổng nhanh, chứng minh bằng quy nạp và nhận ra tốc độ tăng trưởng của thuật toán. Ngoài công thức, cần hiểu cách ghép cặp, biến đổi hiệu liên tiếp và rút gọn tổng để có thể giải những bài toán chưa xuất hiện đúng nguyên dạng trong bảng công thức.

## 1. Ký hiệu tổng Sigma

Ký hiệu tổng:

\[
\sum_{k=m}^{n} a_k
\]

được đọc là tổng các giá trị `a_k` khi chỉ số `k` chạy từ `m` đến `n`:

\[
\sum_{k=m}^{n}a_k=a_m+a_{m+1}+\cdots+a_n.
\]

Trong đó:

- `k` là chỉ số chạy.
- `m` là cận dưới của chỉ số.
- `n` là cận trên của chỉ số.
- `a_k` là số hạng thứ `k`.

Ví dụ:

\[
\sum_{k=1}^{4}k^2=1^2+2^2+3^2+4^2=30.
\]

Nếu cận dưới lớn hơn cận trên, tổng được quy ước là tổng rỗng bằng 0. Chẳng hạn `Σ(k=1 đến 0) k = 0`.

Chỉ số chạy là biến giả: tên của nó có thể thay đổi mà giá trị tổng không đổi:

\[
\sum_{k=1}^{n}k^2=\sum_{i=1}^{n}i^2.
\]

Khi đổi tên chỉ số, cần đổi đồng bộ trong toàn bộ biểu thức và giữ nguyên cận tổng.

## 2. Các quy tắc biến đổi tổng

### Tính tuyến tính

Với các dãy `a_k`, `b_k` và hằng số `c`:

\[
\sum_{k=m}^{n}(a_k+b_k)
=\sum_{k=m}^{n}a_k+\sum_{k=m}^{n}b_k,
\]

\[
\sum_{k=m}^{n}c a_k
=c\sum_{k=m}^{n}a_k.
\]

Ví dụ:

\[
\sum_{k=1}^{n}(3k+2)
=3\sum_{k=1}^{n}k+2\sum_{k=1}^{n}1.
\]

### Tách một khoảng tổng

Nếu `m≤r<n`, ta có:

\[
\sum_{k=m}^{n}a_k
=\sum_{k=m}^{r}a_k+\sum_{k=r+1}^{n}a_k.
\]

### Dịch chỉ số

Đặt `j=k-c`, ta có thể viết lại tổng bằng chỉ số mới:

\[
\sum_{k=m}^{n}a_{k-c}
=\sum_{j=m-c}^{n-c}a_j.
\]

Phải dịch cả biểu thức và hai cận; nếu chỉ đổi biểu thức mà quên đổi cận, tổng sẽ khác.

### Tổng trên một đoạn bắt đầu từ `m`

Nếu biết:

\[
S(n)=\sum_{k=1}^{n}a_k,
\]

thì với `1≤m≤n`:

\[
\boxed{\sum_{k=m}^{n}a_k=S(n)-S(m-1).}
\]

Ví dụ:

\[
\sum_{k=5}^{10}k
=\frac{10\cdot11}{2}-\frac{4\cdot5}{2}=55-10=45.
\]

## 3. Tổng các số nguyên liên tiếp

Tổng `n` số nguyên dương đầu tiên là:

\[
\boxed{\sum_{k=1}^{n}k=\frac{n(n+1)}{2}.}
\]

### Chứng minh bằng ghép cặp

Viết tổng theo hai chiều:

\[
S=1+2+\cdots+(n-1)+n,
\]

\[
S=n+(n-1)+\cdots+2+1.
\]

Cộng theo cột, mỗi cột có tổng `n+1`, có `n` cột:

\[
2S=n(n+1).
\]

Suy ra `S=n(n+1)/2`.

### Chứng minh bằng quy nạp

- **Cơ sở:** với `n=1`, tổng bằng 1 và công thức cho `1·2/2=1`.
- **Bước quy nạp:** giả sử công thức đúng với `n`. Khi thêm số hạng `n+1`:

  \[
  \begin{aligned}
  \sum_{k=1}^{n+1}k
  &=\frac{n(n+1)}2+(n+1)\\
  &=\frac{(n+1)(n+2)}2.
  \end{aligned}
  \]

  Đây chính là công thức với `n+1`.

Vậy công thức đúng với mọi số nguyên dương `n`.

## 4. Tổng các số lẻ và số chẵn đầu tiên

Tổng `n` số lẻ dương đầu tiên là:

\[
\boxed{1+3+5+\cdots+(2n-1)=n^2.}
\]

Ta có thể thấy điều này từ hiệu hai bình phương liên tiếp:

\[
k^2-(k-1)^2=2k-1.
\]

Cộng từ `k=1` đến `n`, các số hạng triệt tiêu dạng dây chuyền:

\[
\sum_{k=1}^{n}(2k-1)=n^2-0^2=n^2.
\]

Tổng `n` số chẵn dương đầu tiên là:

\[
\boxed{2+4+\cdots+2n=n(n+1).}
\]

Vì:

\[
\sum_{k=1}^{n}2k=2\sum_{k=1}^{n}k=n(n+1).
\]

Hai công thức này hữu ích khi đếm số bước theo vòng lặp chỉ chạy trên chỉ số chẵn hoặc lẻ.

## 5. Tổng bình phương

Tổng bình phương của `n` số nguyên dương đầu tiên là:

\[
\boxed{\sum_{k=1}^{n}k^2
=\frac{n(n+1)(2n+1)}{6}.}
\]

Ví dụ với `n=3`:

\[
1^2+2^2+3^2=1+4+9=14,
\]

và công thức cho `3·4·7/6=14`.

### Suy ra bằng hiệu lập phương

Ta dùng hằng đẳng thức:

\[
(k+1)^3-k^3=3k^2+3k+1.
\]

Cộng hai vế từ `k=0` đến `n`:

\[
\begin{aligned}
\sum_{k=0}^{n}((k+1)^3-k^3)
&=3\sum_{k=0}^{n}k^2
 +3\sum_{k=0}^{n}k+(n+1).
\end{aligned}
\]

Vế trái triệt tiêu thành `(n+1)^3`. Vì số hạng `k=0` của `k` và `k²` bằng 0, ta có:

\[
(n+1)^3=3\sum_{k=1}^{n}k^2
 +3\frac{n(n+1)}2+(n+1).
\]

Giải phương trình theo tổng bình phương:

\[
\begin{aligned}
3\sum_{k=1}^{n}k^2
&=(n+1)^3-\frac{3n(n+1)}2-(n+1)\\
&=\frac{n(n+1)(2n+1)}2.
\end{aligned}
\]

Chia hai vế cho 3 thu được công thức cần chứng minh.

## 6. Tổng lập phương

Tổng lập phương của `n` số nguyên dương đầu tiên bằng bình phương tổng các số nguyên đó:

\[
\boxed{\sum_{k=1}^{n}k^3
=\left(\frac{n(n+1)}2\right)^2.}
\]

Ví dụ với `n=4`:

\[
1^3+2^3+3^3+4^3=1+8+27+64=100,
\]

và:

\[
\left(\frac{4\cdot5}{2}\right)^2=10^2=100.
\]

### Chứng minh bằng hiệu hai bình phương

Đặt số tam giác:

\[
T_k=\frac{k(k+1)}2.
\]

Ta có:

\[
\begin{aligned}
T_k^2-T_{k-1}^2
&=\frac{k^2(k+1)^2-k^2(k-1)^2}{4}\\
&=\frac{k^2((k+1)^2-(k-1)^2)}4\\
&=\frac{k^2(4k)}4\\
&=k^3.
\end{aligned}
\]

Cộng từ `k=1` đến `n`, vế trái triệt tiêu:

\[
\sum_{k=1}^{n}k^3=T_n^2-T_0^2=T_n^2.
\]

Vì `T₀=0`, ta được công thức tổng lập phương.

## 7. Tổng lũy thừa bậc bốn

Một công thức thường gặp khác là:

\[
\boxed{
\sum_{k=1}^{n}k^4
=\frac{n(n+1)(2n+1)(3n^2+3n-1)}{30}.
}
\]

Ví dụ với `n=2`:

\[
1^4+2^4=1+16=17.
\]

Thay `n=2` vào công thức:

\[
\frac{2\cdot3\cdot5\cdot(12+6-1)}{30}=17.
\]

Công thức có thể được suy ra từ:

\[
(k+1)^5-k^5=5k^4+10k^3+10k^2+5k+1,
\]

bằng cách cộng theo `k`, dùng tính chất triệt tiêu của hiệu liên tiếp và thay các công thức tổng bậc 1, 2, 3 đã biết. Khi cần tính tổng bậc cao hơn, cách làm tương tự tạo ra các phương trình liên hệ giữa các tổng lũy thừa.

## 8. Bảng công thức tổng lũy thừa cơ bản

Với `n` là số nguyên dương:

| Tổng | Công thức |
|---|---|
| `Σ 1` | `n` |
| `Σ k` | `n(n+1)/2` |
| `Σ k²` | `n(n+1)(2n+1)/6` |
| `Σ k³` | `[n(n+1)/2]²` |
| `Σ k⁴` | `n(n+1)(2n+1)(3n²+3n−1)/30` |
| `Σ (2k−1)` | `n²` |
| `Σ 2k` | `n(n+1)` |

Trong bảng, các tổng không ghi cận đều lấy `k=1` đến `n`. Với `p=0`, `k^0=1` cho `k≥1`, nên tổng bằng `n`.

Với một số nguyên không âm cố định `p`, tổng:

\[
S_p(n)=\sum_{k=1}^{n}k^p
\]

là một đa thức theo `n` có bậc `p+1`. Các công thức cho `p=1,2,3,4` là những trường hợp đầu của công thức tổng lũy thừa tổng quát, thường gắn với tên Faulhaber. Không cần ghi nhớ tất cả công thức bậc cao; thường có thể suy ra bằng hiệu lũy thừa hoặc quy nạp.

## 9. Tổng cấp số cộng

Một cấp số cộng có số hạng đầu `a`, công sai `d` và số hạng thứ `k`:

\[
a_k=a+(k-1)d.
\]

Tổng `n` số hạng đầu là:

\[
\boxed{S_n=\frac n2(a_1+a_n)
=\frac n2(2a+(n-1)d).}
\]

Lý do: viết tổng theo thứ tự thuận và nghịch. Mỗi cặp số hạng đối xứng có tổng `a₁+aₙ`; ghép cả dãy tạo ra `n` cặp theo cách đếm hai lần, nên chia cho 2.

Ví dụ tổng các số từ 5 đến 25, cách nhau 5:

\[
5+10+15+20+25
=\frac52(5+25)=75.
\]

Tổng các số nguyên liên tiếp là trường hợp `a=1`, `d=1`.

## 10. Tổng cấp số nhân

Một cấp số nhân có số hạng đầu `a` và công bội `r`:

\[
a, ar, ar^2,\ldots, ar^{n-1}.
\]

Tổng `n` số hạng đầu là:

\[
\boxed{
S_n=a\frac{1-r^n}{1-r},\quad r\ne1.
}
\]

Nếu `r=1`, tất cả số hạng đều bằng `a`, nên `S_n=na`.

### Chứng minh công thức

Đặt:

\[
S=a+ar+ar^2+\cdots+ar^{n-1}.
\]

Nhân hai vế với `r`:

\[
rS=ar+ar^2+\cdots+ar^n.
\]

Lấy `S-rS`, các số hạng ở giữa triệt tiêu:

\[
(1-r)S=a-ar^n=a(1-r^n).
\]

Với `r≠1`, chia cho `1-r` thu được công thức.

Ví dụ:

\[
1+2+4+8+16=\frac{1-2^5}{1-2}=31.
\]

## 11. Tổng rút gọn (telescoping sum)

Một tổng rút gọn có các số hạng triệt tiêu theo từng cặp khi khai triển. Dạng tổng quát:

\[
\sum_{k=m}^{n}(a_k-a_{k+1})=a_m-a_{n+1}.
\]

Ví dụ:

\[
\begin{aligned}
\sum_{k=1}^{n}\frac1{k(k+1)}
&=\sum_{k=1}^{n}\left(\frac1k-\frac1{k+1}\right)\\
&=1-\frac1{n+1}\\
&=\frac n{n+1}.
\end{aligned}
\]

Các số hạng trung gian `1/2, 1/3, ..., 1/n` xuất hiện một lần với dấu cộng và một lần với dấu trừ, nên bị triệt tiêu.

Một mẫu khác đến từ hiệu lũy thừa:

\[
(k+1)^{p+1}-k^{p+1}.
\]

Khi cộng qua nhiều giá trị `k`, vế trái luôn triệt tiêu thành hai số hạng ở hai đầu. Khai triển nhị thức Newton sau đó tạo ra quan hệ giữa các tổng `Σk^p`.

## 12. Tổng điều hòa và tổng nghịch đảo bình phương

Tổng điều hòa được định nghĩa:

\[
H_n=\sum_{k=1}^{n}\frac1k.
\]

Tổng này không có công thức đóng sơ cấp tương tự `Σk` hoặc `Σk²`, nhưng có cận quan trọng:

\[
\ln(n+1)\le H_n\le1+\ln n.
\]

Vì vậy:

\[
H_n=\Theta(\log n).
\]

Tổng nghịch đảo bình phương:

\[
\sum_{k=1}^{n}\frac1{k^2}
\]

bị chặn trên bởi một hằng số độc lập với `n` và hội tụ khi `n` tăng vô hạn. Trong giải tích, tổng vô hạn này bằng `π²/6`; khi phân tích thuật toán, điều thường cần biết là nó có tổng hữu hạn bị chặn, tức `Θ(1)` theo `n`.

## 13. Dùng tổng để phân tích vòng lặp

Tổng thường mô tả trực tiếp số lần một đoạn lệnh được thực thi.

### Một vòng lặp tuyến tính

```java
for (int i = 1; i <= n; i++) {
    process(i);
}
```

Thân vòng lặp chạy `n` lần:

\[
T(n)=\sum_{i=1}^{n}1=n=\Theta(n).
\]

### Hai vòng lặp lồng nhau với cận cố định theo `i`

```java
for (int i = 1; i <= n; i++) {
    for (int j = 1; j <= i; j++) {
        process(i, j);
    }
}
```

Với mỗi `i`, vòng trong chạy `i` lần. Tổng số lần gọi là:

\[
T(n)=\sum_{i=1}^{n}i
=\frac{n(n+1)}2
=\Theta(n^2).
\]

### Vòng lặp giảm dần

```java
for (int i = n; i >= 1; i--) {
    for (int j = 1; j <= i; j++) {
        process(i, j);
    }
}
```

Số lần thực thi vẫn là:

\[
n+(n-1)+\cdots+1=\frac{n(n+1)}2.
\]

Thứ tự tăng hay giảm không làm thay đổi tổng số lần gọi trong ví dụ này.

### Vòng lặp có số lần lặp là bình phương chỉ số

Nếu ở vòng `i`, một thao tác được thực hiện `i²` lần, tổng là:

\[
T(n)=\sum_{i=1}^{n}i^2
=\frac{n(n+1)(2n+1)}6
=\Theta(n^3).
\]

Đây là lý do cần nhận diện đúng số hạng trong tổng trước khi kết luận Big-O.

## 14. Bậc tăng trưởng của tổng lũy thừa

Với `p≥0` cố định:

\[
\boxed{\sum_{k=1}^{n}k^p=\Theta(n^{p+1}).}
\]

Trực giác: có `n` số hạng, mỗi số hạng không vượt quá `n^p`, nên:

\[
\sum_{k=1}^{n}k^p\le n\cdot n^p=n^{p+1}.
\]

Với `p≥0`, có ít nhất khoảng `n/2` số hạng cuối không nhỏ hơn `(n/2)^p`, nên tổng cũng có cận dưới tỷ lệ với `n^{p+1}` khi `n` đủ lớn. Hai cận cho kết quả Theta.

Một số trường hợp:

| Tổng | Bậc tăng trưởng |
|---|---|
| `Σ 1` | `Θ(n)` |
| `Σ k` | `Θ(n²)` |
| `Σ k²` | `Θ(n³)` |
| `Σ k³` | `Θ(n⁴)` |
| `Σ k^p` với `p` cố định | `Θ(n^(p+1))` |
| `Σ 1/k` | `Θ(log n)` |
| `Σ 1/k²` | `Θ(1)` |

Với cấp số nhân có công bội cố định `r>1`:

\[
\sum_{k=0}^{n-1}r^k=\Theta(r^n).
\]

Nếu `r=1`, tổng bằng `n`; nếu `0<r<1`, tổng bị chặn trên bởi hằng số khi `n` tăng. Vì vậy, tổng cấp số nhân có thể tăng nhanh hơn tổng lũy thừa.

## 15. Tổng lồng nhau và cách đếm cặp

Một số thuật toán có hai chỉ số với điều kiện `i<j`. Tổng số cặp chỉ số là:

\[
\sum_{i=1}^{n-1}(n-i)
= (n-1)+(n-2)+\cdots+1
=\frac{n(n-1)}2.
\]

Đây cũng là số cách chọn 2 phần tử từ `n` phần tử:

\[
\binom n2=\frac{n(n-1)}2.
\]

Ví dụ, vòng lặp duyệt mọi cặp chỉ số khác nhau với `i<j` có số lần xử lý `Θ(n²)`, không phải `n²` chính xác. Cận tổng giúp đếm số cặp mà không cần mô phỏng vòng lặp.

Với ba vòng lặp duyệt `1≤i<j<k≤n`, số bộ ba là:

\[
\binom n3=\frac{n(n-1)(n-2)}6,
\]

nên có bậc `Θ(n³)`.

## 16. Cách chọn công thức phù hợp

Khi gặp một tổng, hãy xác định cấu trúc số hạng trước khi áp dụng công thức:

1. **Số hạng không đổi:** dùng `Σ c = cn`.
2. **Chỉ số tuyến tính `ak+b`:** tách tổng thành `aΣk+bΣ1`.
3. **Lũy thừa `k^p`:** dùng công thức tổng lũy thừa hoặc suy ra bằng hiệu lũy thừa.
4. **Cấp số cộng:** kiểm tra hiệu giữa hai số hạng liên tiếp có không đổi không.
5. **Cấp số nhân:** kiểm tra tỷ số giữa hai số hạng liên tiếp có không đổi không.
6. **Hiệu của hai biểu thức liên tiếp:** thử viết dưới dạng `a_k-a_{k+1}` để triệt tiêu.
7. **Số cặp hoặc bộ chỉ số:** xác định số lựa chọn còn lại sau khi cố định chỉ số ngoài.
8. **Tổng nghịch đảo:** xem có thể phân tích thành tổng điều hòa, tổng rút gọn hoặc dùng cận tích phân không.

Sau khi tìm được công thức, thay một giá trị nhỏ như `n=1`, `n=2` hoặc `n=3` để kiểm tra lỗi lệch chỉ số và cận tổng. Việc kiểm tra ví dụ không thay thế chứng minh, nhưng thường phát hiện sai sót đại số sớm.

## 17. Những lỗi thường gặp

**Sai cận tổng.** `Σ(k=1 đến n) k` có `n` số hạng, còn `Σ(k=0 đến n) k` có `n+1` số hạng dù số hạng đầu bằng 0. Cần đếm đúng số chỉ số.

**Nhầm tổng bình phương với bình phương tổng.** Nói chung:

\[
\sum_{k=1}^{n}k^2\ne\left(\sum_{k=1}^{n}k\right)^2.
\]

Tổng lập phương mới có đẳng thức đặc biệt `Σk³=(Σk)²`.

**Dùng công thức cấp số nhân khi công bội bằng 1.** Công thức có mẫu `1-r`, nên phải tách trường hợp `r=1`.

**Quên số dư trong tổng rút gọn.** Khi triệt tiêu, thường vẫn còn số hạng đầu và cuối. Hãy viết ra vài số hạng để nhìn rõ phần còn lại.

**Nhầm số lần lặp với bậc tăng trưởng.** `Σk` bằng `n(n+1)/2`, không phải `n`; hai vòng lặp lồng nhau có thể tạo tổng bậc hai.

**Bỏ qua phép toán bên trong vòng lặp.** Nếu thân vòng lặp thực hiện công việc có chi phí phụ thuộc `i`, tổng thời gian phải cộng chi phí đó, không chỉ đếm số lần lặp.

**Dùng công thức tổng trên số thực mà không kiểm tra miền chỉ số.** Các công thức trong bài áp dụng cho cận nguyên phù hợp; nếu chỉ số bắt đầu từ 0 hoặc từ một `m` khác 1, cần dịch cận.

## 18. Tự kiểm tra

1. Tính `Σ(k=1 đến 5) k`.
2. Tính `Σ(k=1 đến 4) k²`.
3. Tính `Σ(k=1 đến 4) k³` bằng bình phương tổng các số nguyên đầu tiên.
4. Chứng minh tổng `n` số lẻ đầu tiên bằng `n²`.
5. Tính `Σ(k=3 đến 8) k` bằng cách dùng tổng tiền tố.
6. Tính `1+3+9+27+81` bằng công thức cấp số nhân.
7. Rút gọn `Σ(k=1 đến n) 1/[k(k+1)]`.
8. Một thuật toán có vòng ngoài `i=1..n`, vòng trong `j=1..i`. Tổng số lần thực hiện thân trong là bao nhiêu và có bậc tăng trưởng nào?
9. Có bao nhiêu cặp `(i,j)` thỏa `1≤i<j≤n`?
10. Tổng `Σ(k=1 đến n) k^4` có bậc tăng trưởng nào?

**Gợi ý trả lời:**

1. `5·6/2=15`.
2. `1+4+9+16=30`.
3. `(1+2+3+4)²=10²=100`.
4. Dùng `k²-(k-1)²=2k-1` rồi cộng từ 1 đến `n`; vế trái triệt tiêu thành `n²`.
5. `8·9/2 - 2·3/2 = 36-3=33`.
6. `a=1`, `r=3`, `n=5`: `(1-3^5)/(1-3)=121`.
7. `Σ(1/k-1/(k+1))=1-1/(n+1)=n/(n+1)`.
8. `Σ(i=1 đến n)i=n(n+1)/2`, có bậc `Θ(n²)`.
9. `C(n,2)=n(n-1)/2` cặp.
10. `Θ(n^5)` vì tổng lũy thừa bậc 4 có bậc tăng trưởng `p+1=5`.

## Kết luận

Tổng lũy thừa `Σ(k=1 đến n)k^p` có các công thức cụ thể ở những bậc đầu và tăng theo `Θ(n^(p+1))` với `p` cố định. Các mẫu quan trọng khác gồm tổng cấp số cộng, cấp số nhân, tổng rút gọn và tổng điều hòa. Ký hiệu Sigma cùng các quy tắc tuyến tính, dịch chỉ số và tách khoảng giúp biến đổi tổng có hệ thống. Trong phân tích thuật toán, nhận ra tổng mà vòng lặp tạo ra là bước then chốt để đếm chính xác số thao tác và xác định bậc tăng trưởng.
