# Ký hiệu o, ω và tăng trưởng nhỏ hơn hoặc lớn hơn nghiêm ngặt

Khi so sánh hai hàm chi phí, đôi khi chỉ biết chúng cùng có một cận trên hoặc cùng bậc tăng trưởng là chưa đủ. Ta còn muốn biết một hàm có trở nên nhỏ không đáng kể so với hàm kia khi đầu vào tăng hay không. Ký hiệu `o` (little-o) và `ω` (little-omega) diễn tả quan hệ tăng trưởng nghiêm ngặt này.

Nếu `f(n) = o(g(n))`, thì `f` tăng chậm hơn `g` theo nghĩa tỷ số `f(n)/g(n)` tiến về `0`. Nếu `f(n) = ω(g(n))`, thì `f` tăng nhanh hơn `g` theo nghĩa tỷ số đó tiến đến vô hạn. Hai ký hiệu này giúp phân biệt các hàm chỉ khác nhau bởi hằng số với các hàm có tốc độ tăng trưởng thực sự khác nhau.

Trong học phần phân tích thuật toán, `o` và `ω` bổ sung cho các ký hiệu `O`, `Ω` và `Θ`. Chúng thường được dùng để chứng minh một thành phần chi phí không đáng kể so với thành phần khác, so sánh các lớp tăng trưởng và diễn đạt cận dưới hoặc cận trên nghiêm ngặt.

## 1. Ôn lại quan hệ tăng trưởng tiệm cận

Giả sử `f(n)` và `g(n)` là các hàm không âm, và `g(n) > 0` với mọi `n` đủ lớn. Các ký hiệu tiệm cận cơ bản mô tả quan hệ giữa hai hàm khi `n` tiến tới vô hạn:

- `f(n) = O(g(n))`: `g` là cận trên tiệm cận của `f`, bỏ qua một hệ số hằng số.
- `f(n) = Ω(g(n))`: `g` là cận dưới tiệm cận của `f`, bỏ qua một hệ số hằng số.
- `f(n) = Θ(g(n))`: `f` và `g` có cùng bậc tăng trưởng, tức vừa có cận trên vừa có cận dưới cùng cấp.

Các ký hiệu viết hoa cho phép tỷ số `f(n)/g(n)` được chặn bởi một hằng số hoặc bị chặn dưới bởi một hằng số dương. Chúng không đòi hỏi tỷ số phải tiến về `0` hoặc vô hạn.

Ví dụ, `3n² + 5n` là `Θ(n²)`. Hệ số `3` không làm thay đổi bậc tăng trưởng; tỷ số `(3n² + 5n)/n²` tiến tới `3`, một hằng số dương.

## 2. Định nghĩa little-o: tăng trưởng nhỏ hơn nghiêm ngặt

Ta nói:

\[
\boxed{f(n)=o(g(n))}
\]

nếu với mọi hằng số `c > 0`, tồn tại một ngưỡng `n₀` sao cho:

\[
0\le f(n)<c\,g(n)
\quad\text{với mọi }n\ge n_0.
\]

Nói cách khác, dù chọn một tỷ lệ dương nhỏ đến đâu, từ một kích thước đầu vào đủ lớn, `f(n)` vẫn nhỏ hơn tỷ lệ đó của `g(n)`. Đây là ý nghĩa của “nhỏ hơn nghiêm ngặt” trong tăng trưởng tiệm cận.

Nếu giới hạn tồn tại, định nghĩa tương đương và thường dễ kiểm tra hơn:

\[
\boxed{f(n)=o(g(n))\iff
\lim_{n\to\infty}\frac{f(n)}{g(n)}=0.}
\]

Ví dụ:

\[
n^2+3n=o(n^3),
\]

vì:

\[
\lim_{n\to\infty}\frac{n^2+3n}{n^3}
=\lim_{n\to\infty}\left(\frac1n+\frac3{n^2}\right)=0.
\]

Điều này cho biết thành phần bậc hai trở nên không đáng kể so với thành phần bậc ba khi `n` đủ lớn.

## 3. Định nghĩa little-omega: tăng trưởng lớn hơn nghiêm ngặt

Ta nói:

\[
\boxed{f(n)=\omega(g(n))}
\]

nếu với mọi hằng số `c > 0`, tồn tại một ngưỡng `n₀` sao cho:

\[
f(n)>c\,g(n)
\quad\text{với mọi }n\ge n_0.
\]

Tức là, dù chọn hệ số dương lớn đến đâu, từ một kích thước đầu vào đủ lớn, `f(n)` vẫn lớn hơn hệ số đó nhân với `g(n)`.

Khi giới hạn tồn tại, ta có cách kiểm tra tương đương:

\[
\boxed{f(n)=\omega(g(n))\iff
\lim_{n\to\infty}\frac{f(n)}{g(n)}=+\infty.}
\]

Ví dụ:

\[
n^3=\omega(n^2),
\]

vì:

\[
\lim_{n\to\infty}\frac{n^3}{n^2}
=\lim_{n\to\infty}n=+\infty.
\]

Do đó, `n³` tăng nhanh hơn `n²` theo nghĩa nghiêm ngặt.

Với các hàm chi phí không âm và dương từ một điểm trở đi, hai quan hệ đối ngẫu với nhau:

\[
f(n)=\omega(g(n))\iff g(n)=o(f(n)).
\]

## 4. So sánh `O`, `Ω`, `Θ` với `o`, `ω`

Các ký hiệu viết hoa biểu thị quan hệ có thể sai khác bởi hệ số hằng số. Các ký hiệu viết thường yêu cầu tỷ số tiến về `0` hoặc vô hạn.

| Quan hệ | Điều kiện qua tỷ số `f(n)/g(n)` | Ý nghĩa |
| --- | --- | --- |
| `f = O(g)` | Bị chặn trên bởi một hằng số | `f` không tăng nhanh hơn `g` quá một hệ số hằng số |
| `f = Ω(g)` | Bị chặn dưới bởi một hằng số dương | `f` không tăng chậm hơn `g` quá một hệ số hằng số |
| `f = Θ(g)` | Bị chặn trên và dưới bởi hằng số dương | Cùng bậc tăng trưởng |
| `f = o(g)` | Tiến về `0` | `f` tăng chậm hơn `g` nghiêm ngặt |
| `f = ω(g)` | Tiến tới `+∞` | `f` tăng nhanh hơn `g` nghiêm ngặt |

Hai quan hệ kéo theo quan hệ tương ứng:

\[
f=o(g)\Rightarrow f=O(g),
\qquad
f=\omega(g)\Rightarrow f=\Omega(g).
\]

Chiều ngược lại không đúng. Chẳng hạn, `n² = O(n²)` và `n² = Ω(n²)`, nhưng `n²` không phải `o(n²)` cũng không phải `ω(n²)`, vì tỷ số bằng `1` chứ không tiến về `0` hoặc vô hạn.

Nếu `f` và `g` dương từ một điểm trở đi, thì:

- `f = Θ(g)` có nghĩa tỷ số `f/g` bị chặn trên và dưới bởi các hằng số dương.
- `f = o(g)` loại trừ khả năng chúng cùng bậc.
- `f = ω(g)` cũng loại trừ khả năng chúng cùng bậc, theo chiều ngược lại.

## 5. Ví dụ so sánh các lớp tăng trưởng

### Đa thức có bậc khác nhau

Nếu `a` và `b` là các hằng số nguyên dương với `a < b`, thì:

\[
n^a=o(n^b),
\]

vì tỷ số `nᵃ/nᵇ = 1/nᵇ⁻ᵃ` tiến về `0`. Đổi chiều, `nᵇ = ω(nᵃ)`.

Ví dụ:

\[
n\log n=o(n^2),\qquad n^4=\omega(n^3).
\]

### Logarit so với lũy thừa dương

Với mọi hằng số `ε > 0`:

\[
\log n=o(n^\varepsilon).
\]

Logarit tăng chậm hơn mọi lũy thừa dương của `n`. Cơ số logarit cố định không ảnh hưởng kết luận vì đổi cơ số chỉ nhân với một hằng số.

### Đa thức so với hàm mũ

Với `c > 1` là hằng số và `k` là hằng số không âm:

\[
n^k=o(c^n).
\]

Hàm mũ với cơ số lớn hơn `1` cuối cùng vượt xa mọi đa thức có bậc cố định.

### Hai hàm chỉ khác hệ số

Với `a, b > 0` là hằng số:

\[
a n^2=o(b n^3),
\]

nhưng:

\[
a n^2\ne o(b n^2),
\qquad a n^2\ne\omega(b n^2).
\]

Trong trường hợp thứ hai, tỷ số là `a/b`, một hằng số dương. Hai hàm cùng thuộc `Θ(n²)`.

### Ví dụ không thể kết luận bằng cách nhìn số mũ đơn giản

Xét `f(n)=n²` và `g(n)=n²+n`. Ta có:

\[
\lim_{n\to\infty}\frac{f(n)}{g(n)}
=\lim_{n\to\infty}\frac{1}{1+1/n}=1.
\]

Vì vậy, hai hàm cùng bậc `Θ(n²)`. `f` không phải `o(g)` và cũng không phải `ω(g)`.

## 6. Cách chứng minh bằng giới hạn

Khi `f(n)` và `g(n)` dương từ một điểm trở đi, cách thường dùng là xét giới hạn tỷ số:

1. Lập tỷ số `f(n)/g(n)`.
2. Rút gọn biểu thức, chia cả tử và mẫu cho lũy thừa cao nhất hoặc dùng quy tắc giới hạn thích hợp.
3. Tính giới hạn khi `n` tiến tới vô hạn.
4. Kết luận theo ba trường hợp: giới hạn bằng `0` thì `f=o(g)`; bằng một hằng số dương hữu hạn thì `f=Θ(g)`; tiến tới `+∞` thì `f=ω(g)`.

Ví dụ, so sánh `f(n)=5n log₂ n + 7n` với `g(n)=n²`:

\[
\begin{aligned}
\lim_{n\to\infty}\frac{5n\log_2 n+7n}{n^2}
&=\lim_{n\to\infty}\left(\frac{5\log_2 n}{n}+\frac7n\right)\\
&=0.
\end{aligned}
\]

Suy ra:

\[
5n\log_2 n+7n=o(n^2).
\]

Ví dụ ngược lại, so sánh `f(n)=n²` với `g(n)=n log n`:

\[
\lim_{n\to\infty}\frac{n^2}{n\log n}
=\lim_{n\to\infty}\frac{n}{\log n}=+\infty.
\]

Do đó:

\[
n^2=\omega(n\log n).
\]

## 7. Cách chứng minh trực tiếp bằng định nghĩa

Đôi khi giới hạn khó tính hoặc ta cần trình bày rõ ngưỡng `n₀`. Khi đó, có thể dùng trực tiếp định nghĩa lượng từ.

### Chứng minh `n² + 3n = o(n³)`

Ta cần chứng minh rằng với mọi `c > 0`, tồn tại `n₀` sao cho:

\[
n^2+3n < cn^3\quad\text{khi }n\ge n_0.
\]

Chia hai vế cho `n³` với `n > 0`:

\[
\frac1n+\frac3{n^2}<c.
\]

Với `n ≥ 1`, ta có `1/n ≤ 1/n` và `3/n² ≤ 3/n`, nên:

\[
\frac1n+\frac3{n^2}\le\frac4n.
\]

Chọn `n₀` là một số nguyên lớn hơn `4/c`. Khi `n ≥ n₀`, ta có `4/n < c`, suy ra bất đẳng thức cần chứng minh. Vì `c` tùy ý dương, kết luận `n² + 3n = o(n³)`.

### Chứng minh `n³ = ω(n²)`

Ta cần chứng minh rằng với mọi `c > 0`, tồn tại `n₀` sao cho:

\[
n^3>cn^2\quad\text{khi }n\ge n_0.
\]

Với `n > 0`, bất đẳng thức tương đương `n > c`. Chọn `n₀` là số nguyên lớn hơn `c`. Khi `n ≥ n₀`, bất đẳng thức đúng. Vì `c` tùy ý dương, suy ra `n³ = ω(n²)`.

## 8. Một số quy tắc đại số

Các quy tắc sau thường giúp rút gọn chứng minh. Giả sử các hàm liên quan không âm và mẫu số dương từ một điểm trở đi:

- Nếu `f=o(g)` và `g=O(h)`, thì `f=o(h)`.
- Nếu `f=o(g)`, thì `f+g=Θ(g)`.
- Nếu `f=o(g)` và `h=O(g)`, thì `f+h=O(g)`.
- Nếu `f=ω(g)`, thì `g=o(f)`.
- Nếu `f=ω(g)` và `g=Ω(h)`, thì `f=ω(h)`.
- Nếu `f=o(g)` và `g=o(h)`, thì `f=o(h)`.
- Với hằng số `a > 0`, `af=o(g)` khi và chỉ khi `f=o(g)`.

Ví dụ, nếu một thuật toán có thời gian:

\[
T(n)=n^2+8n\log n+20n,
\]

ta có:

\[
8n\log n+20n=o(n^2).
\]

Vì thế:

\[
T(n)=n^2+o(n^2)=\Theta(n^2).
\]

Ký hiệu little-o cho biết chính xác rằng các thành phần còn lại nhỏ hơn nghiêm ngặt so với thành phần bậc hai khi `n` đủ lớn.

## 9. Ứng dụng khi phân tích thuật toán

### Bỏ qua thành phần chi phí không đáng kể

Giả sử thời gian thực hiện có dạng:

\[
T(n)=7n^3+4n^2+100n.
\]

Ta có `4n² + 100n = o(n³)`, nên:

\[
T(n)=7n^3+o(n^3)=\Theta(n^3).
\]

Phần `o(n³)` không ảnh hưởng đến bậc tăng trưởng chính khi đầu vào đủ lớn. Tuy nhiên, nó vẫn có thể ảnh hưởng đáng kể với đầu vào nhỏ hoặc khi triển khai thực tế.

### So sánh hai thuật toán

Giả sử thuật toán A có thời gian `T_A(n)=n log n`, còn thuật toán B có thời gian `T_B(n)=n²`. Vì:

\[
T_A(n)=o(T_B(n)),
\]

nên thuật toán A tăng chậm hơn thuật toán B khi `n` đủ lớn, theo các mô hình và giả định đã dùng để xây dựng hai hàm chi phí. Kết luận này nói về tốc độ tăng trưởng, không khẳng định A nhanh hơn với mọi kích thước đầu vào nhỏ.

### Chứng minh một cận là chặt hay chưa

Nếu ta đã chứng minh `T(n)=O(n²)` nhưng đồng thời có `T(n)=o(n²)`, thì cận `O(n²)` đúng nhưng chưa phản ánh sát bậc tăng trưởng. Chẳng hạn `T(n)=n log n` là `O(n²)` và cũng là `o(n²)`; cận `Θ(n²)` sẽ sai. Dùng `o` giúp kiểm tra một cận trên có còn quá lỏng hay không.

Tương tự, nếu `T(n)=ω(n log n)`, thì `Ω(n log n)` là đúng nhưng có thể chưa phải cận dưới chặt nhất. Cần tìm hàm có cùng bậc tăng trưởng với `T(n)` nếu mục tiêu là xác định `Θ`.

## 10. Các lưu ý khi sử dụng

- **Xét miền đủ lớn:** các định nghĩa tiệm cận chỉ yêu cầu bất đẳng thức đúng từ một ngưỡng `n₀` trở đi. Một số giá trị nhỏ có thể không tuân theo quan hệ đó.
- **Nêu điều kiện dương:** cách dùng giới hạn tỷ số giả định mẫu `g(n)` dương từ một điểm trở đi. Với hàm chi phí thông thường, đây là giả định tự nhiên nhưng vẫn nên nói rõ khi cần.
- **Phân biệt tăng trưởng và giá trị tại một điểm:** `f=o(g)` không có nghĩa `f(n)<g(n)` với mọi `n`; nó nói tỷ số trở nên nhỏ tùy ý khi `n` đủ lớn.
- **Không nhầm hệ số hằng số với tăng trưởng nghiêm ngặt:** `5n²` không phải `o(n²)` dù hệ số `5` khác `1`.
- **Cẩn thận với dao động:** nếu tỷ số không có giới hạn nhưng vẫn có thể dao động, không thể kết luận bằng quy tắc giới hạn đơn giản; cần quay lại định nghĩa hoặc dùng cận thích hợp.
- **Đúng miền đầu vào:** kết luận có thể thay đổi nếu chỉ xét một tập con kích thước đầu vào hoặc nếu hàm chi phí không được xác định trên toàn miền số nguyên dương.

## 11. Danh sách kiểm tra

Khi cần chứng minh quan hệ tăng trưởng nghiêm ngặt, hãy tự hỏi:

- Hai hàm `f(n)` và `g(n)` đang đo đại lượng gì?
- `g(n)` có dương từ một ngưỡng trở đi không?
- Tỷ số `f(n)/g(n)` tiến về `0`, một hằng số dương hay `+∞`?
- Nếu dùng định nghĩa trực tiếp, đã chứng minh với mọi `c > 0` và chọn được `n₀` phù hợp chưa?
- Kết luận là `o`, `ω`, `Θ`, hay chỉ là `O` hoặc `Ω`?
- Các hệ số hằng số có bị nhầm thành khác biệt về bậc tăng trưởng không?
- Quan hệ vừa chứng minh có giúp loại bỏ thành phần không đáng kể hoặc so sánh thuật toán không?

Ký hiệu `o` và `ω` mô tả hai hướng tăng trưởng nghiêm ngặt: `o` cho biết một hàm trở nên không đáng kể so với hàm kia, còn `ω` cho biết một hàm cuối cùng vượt mọi bội hằng số của hàm kia. Kết hợp chúng với `O`, `Ω` và `Θ`, ta có bộ công cụ rõ ràng để so sánh tốc độ tăng trưởng và giải thích thành phần nào chi phối chi phí thuật toán.
