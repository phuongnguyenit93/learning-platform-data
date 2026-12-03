# Chứng minh trực tiếp từ định nghĩa tiệm cận

Khi nói một thuật toán có thời gian `O(n²)` hoặc `Θ(n log n)`, ta đang phát biểu một quan hệ toán học giữa hàm chi phí và một hàm tăng trưởng tham chiếu. Để chứng minh phát biểu đó, cần chỉ ra các hằng số và một ngưỡng kích thước sao cho bất đẳng thức tương ứng luôn đúng từ ngưỡng ấy trở đi. Đây là cách **chứng minh trực tiếp từ định nghĩa tiệm cận**.

Trong module `COMPUTER_SCIENCE_ALGORITHM_ANALYSIS`, ký pháp tiệm cận giúp mô tả tốc độ tăng trưởng của thời gian và bộ nhớ theo kích thước đầu vào. Việc chứng minh trực tiếp làm rõ vì sao có thể bỏ qua hằng số và số hạng bậc thấp khi xét đầu vào đủ lớn, đồng thời giúp kiểm tra một cận có thật sự đúng hay chỉ là phỏng đoán từ vài giá trị nhỏ.

## 1. Ý nghĩa của các hằng số và ngưỡng

Giả sử `f(n)` mô tả chi phí của thuật toán với đầu vào kích thước `n`, còn `g(n)` là hàm dùng để so sánh. Phát biểu tiệm cận không yêu cầu hai hàm bằng nhau. Nó yêu cầu quan hệ bất đẳng thức giữa chúng phải giữ đúng từ một kích thước đủ lớn.

Trong các định nghĩa dưới đây, ta xét hàm không âm và giả sử `g(n) > 0` với mọi `n` đủ lớn.

- `c`, `c₁`, `c₂` là các hằng số dương, không phụ thuộc vào `n`.
- `n₀` là ngưỡng cố định. Ta chỉ cần chứng minh bất đẳng thức với mọi `n ≥ n₀`.
- Các giá trị `c` và `n₀` có thể phụ thuộc vào hai hàm đang xét, nhưng không được thay đổi theo từng `n`.

Không cần tìm những hằng số nhỏ nhất hoặc ngưỡng nhỏ nhất. Chỉ cần tìm một bộ hằng số hợp lệ là đủ để chứng minh.

## 2. Chứng minh `O` trực tiếp

Theo định nghĩa, `f(n) = O(g(n))` nếu tồn tại hằng số `c > 0` và số nguyên `n₀` sao cho:

\[
0\le f(n)\le c\,g(n),\qquad \forall n\ge n_0.
\]

Nói cách khác, từ một ngưỡng trở đi, `f(n)` không vượt quá một bội hằng số của `g(n)`.

### 2.1. Khuôn mẫu chứng minh

Để chứng minh `f(n) = O(g(n))`, hãy viết lời giải theo bốn bước:

1. Bắt đầu từ biểu thức `f(n)`.
2. Dùng các bất đẳng thức đúng với `n` trong miền đang xét để chặn `f(n)` bởi một biểu thức đơn giản hơn.
3. Đưa biểu thức đó về dạng `c g(n)` với `c` không phụ thuộc vào `n`.
4. Nêu rõ các hằng số `c`, `n₀` và kết luận bất đẳng thức đúng với mọi `n ≥ n₀`.

### 2.2. Ví dụ: chứng minh một đa thức thuộc `O(n²)`

Xét:

\[
f(n)=3n^2+5n+2.
\]

Ta muốn chứng minh `f(n)=O(n²)`. Với mọi số nguyên `n≥1`, ta có:

\[
n\le n^2,\qquad 1\le n^2.
\]

Nhân lần lượt với các hệ số dương và cộng lại:

\[
\begin{aligned}
f(n)&=3n^2+5n+2\\
&\le 3n^2+5n^2+2n^2\\
&=10n^2.
\end{aligned}
\]

Chọn `c=10` và `n₀=1`. Khi đó `0≤f(n)≤10n²` với mọi `n≥1`, nên:

\[
\boxed{3n^2+5n+2=O(n^2).}
\]

Điểm quan trọng là `10` và `1` được chọn cố định cho mọi `n` trong miền từ `1` trở đi.

### 2.3. Ví dụ: chứng minh `n log n = O(n²)`

Với `n≥2`, ta có `log₂ n ≤ n`. Do đó:

\[
n\log_2 n\le n^2.
\]

Chọn `c=1`, `n₀=2`, ta được:

\[
n\log_2 n=O(n^2).
\]

Nếu dùng cơ số logarit cố định khác `2`, công thức đổi cơ số chỉ tạo ra một hệ số hằng số, có thể hấp thụ vào `c`.

## 3. Chứng minh `Ω` trực tiếp

Theo định nghĩa, `f(n) = Ω(g(n))` nếu tồn tại hằng số `c > 0` và số nguyên `n₀` sao cho:

\[
0\le c\,g(n)\le f(n),\qquad \forall n\ge n_0.
\]

Đây là cận dưới tiệm cận: từ một ngưỡng trở đi, `f(n)` ít nhất bằng một bội dương cố định của `g(n)`.

### 3.1. Khuôn mẫu chứng minh

Để chứng minh `f(n)=Ω(g(n))`:

1. Bắt đầu từ `f(n)` và tìm một phần của biểu thức đủ lớn để làm cận dưới.
2. Loại bỏ hoặc chặn các số hạng không âm theo hướng phù hợp.
3. Đưa phần còn lại về dạng `c g(n)` với `c>0`.
4. Chọn `n₀` sao cho mọi điều kiện dùng trong bất đẳng thức đều đúng.

### 3.2. Ví dụ: chứng minh một đa thức thuộc `Ω(n²)`

Với:

\[
f(n)=3n^2+5n+2,
\]

mọi số hạng đều không âm khi `n≥1`. Vì vậy:

\[
f(n)=3n^2+5n+2\ge3n^2.
\]

Chọn `c=3` và `n₀=1`. Ta có:

\[
f(n)\ge3n^2,\qquad \forall n\ge1,
\]

nên:

\[
\boxed{3n^2+5n+2=\Omega(n^2).}
\]

### 3.3. Cận dưới khi biểu thức có số hạng âm

Không thể luôn bỏ các số hạng có hệ số âm để tạo cận dưới. Ví dụ, với `f(n)=n²-100n`, ta không thể kết luận `f(n)≥n²` khi `n` lớn, vì số hạng `-100n` làm giá trị nhỏ hơn `n²`.

Ta có thể chọn ngưỡng đủ lớn để số hạng bậc cao chi phối. Với `n≥200`:

\[
n^2-100n=n(n-100)\ge\frac{n^2}{2}.
\]

Chọn `c=1/2`, `n₀=200`, suy ra `f(n)=Ω(n²)`.

Ví dụ này cho thấy `n₀` có thể cần lớn hơn `1`. Không được bỏ qua số hạng âm nếu chưa chứng minh bất đẳng thức đúng trên miền đang xét.

## 4. Chứng minh `Θ` trực tiếp

Theo định nghĩa, `f(n) = Θ(g(n))` nếu tồn tại hai hằng số `c₁,c₂>0` và số nguyên `n₀` sao cho:

\[
0\le c_1g(n)\le f(n)\le c_2g(n),\qquad \forall n\ge n_0.
\]

Muốn chứng minh `Θ`, phải có cả cận dưới và cận trên cùng bậc. Ta có thể chứng minh hai bất đẳng thức riêng rồi chọn ngưỡng chung `n₀` bằng giá trị lớn hơn trong hai ngưỡng.

### 4.1. Ví dụ: chứng minh `3n²+5n+2 = Θ(n²)`

Ở phần chứng minh `O`, ta đã có:

\[
3n^2+5n+2\le10n^2,\qquad n\ge1.
\]

Ở phần chứng minh `Ω`, ta đã có:

\[
3n^2+5n+2\ge3n^2,\qquad n\ge1.
\]

Kết hợp hai bất đẳng thức:

\[
3n^2\le3n^2+5n+2\le10n^2,\qquad n\ge1.
\]

Chọn `c₁=3`, `c₂=10`, `n₀=1`. Theo định nghĩa:

\[
\boxed{3n^2+5n+2=\Theta(n^2).}
\]

### 4.2. Ví dụ: chứng minh tổng `1+2+...+n` thuộc `Θ(n²)`

Xét số lần thực hiện phần thân của vòng lặp:

```text
for i = 1 to n:
    for j = 1 to i:
        process(i, j)
```

Tổng số lần gọi `process` là:

\[
S(n)=\sum_{i=1}^{n}i=\frac{n(n+1)}{2}.
\]

Với `n≥1`, ta có:

\[
\frac{n^2}{2}\le\frac{n(n+1)}{2}\le n^2,
\]

vì `n+1≥n` và `n+1≤2n`. Chọn `c₁=1/2`, `c₂=1`, `n₀=1`, suy ra:

\[
S(n)=\Theta(n^2).
\]

Nếu mỗi lần `process` tốn `Θ(1)`, thời gian của đoạn mã cũng là `Θ(n²)`. Nếu phần thân có chi phí phụ thuộc `i` hoặc `j`, cần tính tổng chi phí thực tế thay vì chỉ đếm số lần gọi.

## 5. Cách chọn hằng số và ngưỡng `n₀`

Trong nhiều chứng minh, khó khăn không nằm ở định nghĩa mà ở việc tìm một bộ hằng số đủ đơn giản. Một số kỹ thuật thường dùng:

### 5.1. Dùng bất đẳng thức cơ bản với `n≥1`

Với `n≥1`:

\[
1\le n\le n^2\le n^3\le\cdots.
\]

Do đó, khi chứng minh cận trên cho đa thức có hệ số không âm, ta có thể chặn các số hạng bậc thấp bằng số hạng bậc cao nhất. Ví dụ:

\[
2n^3+7n^2+4n+9
\le(2+7+4+9)n^3=22n^3.
\]

Vì vậy, biểu thức thuộc `O(n³)` với `c=22`, `n₀=1`.

### 5.2. Chọn ngưỡng để số hạng chính chi phối

Với biểu thức `n²-100n`, số hạng bậc hai chỉ chi phối theo bất đẳng thức mong muốn khi `n` đủ lớn. Ta giải điều kiện:

\[
n^2-100n\ge\frac12n^2
\quad\Longleftrightarrow\quad n\ge200.
\]

Từ đó chọn `n₀=200`. Cách làm này có hệ thống: viết bất đẳng thức cần đạt, giải điều kiện theo `n`, rồi chọn một ngưỡng thỏa mãn.

### 5.3. Không cần tối ưu hằng số

Nếu chứng minh được `f(n)≤22n³`, ta không cần tiếp tục tìm một hằng số nhỏ hơn như `14` hoặc `9`. Ký pháp `O` chỉ yêu cầu tồn tại một hằng số phù hợp. Tối ưu hằng số có thể hữu ích trong một bài toán khác, nhưng thường không cần thiết cho chứng minh tiệm cận.

### 5.4. Chọn một ngưỡng chung

Giả sử cận trên đúng khi `n≥10`, còn cận dưới đúng khi `n≥25`. Để chứng minh `Θ`, ta chọn `n₀=25`, vì mọi `n≥25` đều thỏa cả hai điều kiện. Nói chung, dùng:

\[
n_0=\max(n_{0,upper},n_{0,lower}).
\]

## 6. Chứng minh các quy tắc thường dùng từ định nghĩa

Các quy tắc đại số của ký pháp tiệm cận đều có thể được suy ra bằng cách kết hợp những bất đẳng thức từ định nghĩa.

### 6.1. Bỏ hằng số cộng và hệ số nhân dương

Với `a>0`, `b≥0` và `n≥1`, xét `f(n)=an+b`. Ta có:

\[
an\le an+b\le(a+b)n.
\]

Chọn `c₁=a`, `c₂=a+b`, `n₀=1`, suy ra:

\[
an+b=\Theta(n).
\]

Đây là chứng minh trực tiếp rằng hằng số cộng và hệ số nhân dương không làm thay đổi bậc tuyến tính.

### 6.2. Tổng của hai hàm `O`

Giả sử `f(n)=O(g(n))` và `h(n)=O(g(n))`. Theo định nghĩa, tồn tại các hằng số `c₁,c₂>0` và ngưỡng `n₁,n₂` sao cho:

\[
f(n)\le c_1g(n),\qquad h(n)\le c_2g(n)
\]

khi `n` đủ lớn. Với `n≥max(n₁,n₂)`:

\[
f(n)+h(n)\le(c_1+c_2)g(n).
\]

Chọn `c=c₁+c₂` và `n₀=max(n₁,n₂)`, ta có `f(n)+h(n)=O(g(n))`.

### 6.3. Tính bắc cầu

Giả sử `f(n)=O(g(n))` và `g(n)=O(h(n))`. Khi đó, với các hằng số dương `c₁,c₂` và mọi `n` đủ lớn:

\[
f(n)\le c_1g(n),\qquad g(n)\le c_2h(n).
\]

Suy ra:

\[
f(n)\le c_1c_2h(n).
\]

Chọn ngưỡng chung bằng giá trị lớn hơn của hai ngưỡng ban đầu, nên `f(n)=O(h(n))`. Các quy tắc tương tự cho `Ω` và `Θ` có thể được chứng minh bằng cách kết hợp cận dưới và cận trên tương ứng.

## 7. Phản ví dụ: khi một cận không thể đúng

Để bác bỏ một phát biểu `f(n)=O(g(n))`, cần chứng minh rằng với mọi `c>0` và mọi ngưỡng `n₀`, luôn tồn tại một `n≥n₀` làm bất đẳng thức `f(n)≤c g(n)` sai.

Ví dụ, khẳng định `n²=O(n)` là sai. Nếu điều đó đúng, phải tồn tại `c>0` và `n₀` sao cho:

\[
n^2\le cn,\qquad \forall n\ge n_0.
\]

Với `n>0`, chia hai vế cho `n` được `n≤c`. Nhưng ta luôn có thể chọn số nguyên `n>max(c,n₀)`, tạo ra mâu thuẫn. Vì thế:

\[
n^2\notin O(n).
\]

Tương tự, để bác bỏ `f(n)=Ω(g(n))`, ta cần chỉ ra rằng không có cặp hằng số `c,n₀` nào làm `f(n)≥c g(n)` đúng với mọi `n≥n₀`.

## 8. Phân biệt cận của hàm và trường hợp của thuật toán

Ký pháp `O`, `Ω`, `Θ` mô tả quan hệ giữa các hàm. Khi áp dụng cho thuật toán, cần chỉ rõ hàm đang mô tả điều gì.

Ví dụ, một thuật toán tìm kiếm tuyến tính có:

- Cận tốt nhất `Θ(1)` nếu phần tử cần tìm ở vị trí đầu tiên.
- Cận xấu nhất `Θ(n)` nếu phải kiểm tra toàn bộ mảng.
- Cận kỳ vọng `Θ(n)` trong mô hình vị trí tìm kiếm phân bố đều trên mảng có phần tử cần tìm.

Phát biểu “tìm kiếm tuyến tính là `O(n)`” thường nói về cận trên thời gian xấu nhất. Nó không có nghĩa mọi lần chạy đều cần tuyến tính thao tác. Trước khi chứng minh từ định nghĩa, phải xác định hàm `T(n)` là trường hợp tốt nhất, xấu nhất hay kỳ vọng.

## 9. Các lỗi thường gặp khi chứng minh

- **Chọn hằng số phụ thuộc vào `n`:** `c` phải cố định cho mọi `n≥n₀`.
- **Không nêu `n₀`:** Một bất đẳng thức có thể chỉ đúng từ một ngưỡng nhất định.
- **Chỉ thử vài giá trị nhỏ:** Ví dụ số không thay thế được chứng minh cho mọi `n` đủ lớn.
- **Chứng minh `O` rồi kết luận `Θ`:** Cần thêm một cận dưới `Ω` cùng bậc.
- **Dùng `Ω` như cận dưới cho mọi lần chạy:** Phải xác định rõ hàm chi phí và loại trường hợp.
- **Bỏ số hạng âm một cách tùy tiện:** Cần chứng minh cận vẫn đúng sau khi bỏ hoặc chặn số hạng đó.
- **Nhầm dấu bất đẳng thức:** `O` dùng cận trên, `Ω` dùng cận dưới, `Θ` cần cả hai.
- **Tối ưu hằng số không cần thiết:** Chỉ cần một bộ hằng số hợp lệ.
- **Không kiểm tra miền xác định:** Các giả định như `n≥1`, `g(n)>0` hoặc `n` nguyên cần được nêu.

## 10. Quy trình tự kiểm tra một chứng minh

Trước khi hoàn tất, hãy kiểm tra:

1. Đã định nghĩa rõ `f(n)`, `g(n)` và miền của `n` chưa?
2. Đã xác định đang chứng minh `O`, `Ω` hay `Θ` chưa?
3. Các hằng số được chọn có dương và độc lập với `n` không?
4. Ngưỡng `n₀` có bảo đảm tất cả bất đẳng thức trung gian đúng không?
5. Bất đẳng thức cuối có đúng với mọi `n≥n₀`, thay vì chỉ một vài giá trị không?
6. Nếu chứng minh `Θ`, đã có cả cận trên và cận dưới chưa?
7. Nếu hàm mô tả thuật toán, đã ghi rõ trường hợp tốt nhất, xấu nhất hoặc trung bình chưa?

## 11. Kết luận

Chứng minh trực tiếp từ định nghĩa tiệm cận là việc tìm các hằng số dương và một ngưỡng cố định để thiết lập bất đẳng thức giữa hàm chi phí và hàm tham chiếu. Với `O`, ta chứng minh cận trên; với `Ω`, ta chứng minh cận dưới; với `Θ`, ta phải chứng minh đồng thời cả hai cận cùng bậc.

Khi giải bài toán, hãy bắt đầu từ biểu thức cụ thể, dùng bất đẳng thức phù hợp, chọn hằng số không phụ thuộc vào kích thước đầu vào và nêu rõ `n₀`. Cách trình bày này biến nhận xét “hàm tăng giống như `n²`” thành một lập luận có thể kiểm tra và tái sử dụng trong phân tích vòng lặp, tổng hữu hạn, hệ thức truy hồi và các thuật toán khác.
