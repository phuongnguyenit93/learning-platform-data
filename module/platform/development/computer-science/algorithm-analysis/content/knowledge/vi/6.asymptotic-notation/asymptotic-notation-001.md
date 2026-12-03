# Định nghĩa O bằng hằng số và ngưỡng đủ lớn

Khi phân tích thời gian chạy của một thuật toán, ta thường muốn mô tả tốc độ tăng của chi phí khi kích thước đầu vào `n` lớn dần. Ký hiệu `O` diễn đạt một **cận trên tiệm cận**: từ một ngưỡng đủ lớn trở đi, hàm chi phí không vượt quá một hằng số nhân với hàm so sánh.

Ý nghĩa của định nghĩa nằm ở hai hằng số: hệ số `c` và ngưỡng `n₀`. Hệ số cho phép hàm thực tế lớn hơn hàm so sánh một lượng tỷ lệ cố định; ngưỡng cho phép bỏ qua một số kích thước đầu vào nhỏ. Cả hai phải cố định, không được thay đổi theo `n`.

Trong module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, ký hiệu tiệm cận là công cụ để so sánh thuật toán theo quy mô đầu vào. Bài này tập trung vào định nghĩa `O` bằng hằng số và ngưỡng đủ lớn, cách tìm các hằng số đó, cách chứng minh một cận đúng hoặc bác bỏ một cận sai, và những nhầm lẫn thường gặp khi sử dụng ký hiệu.

## 1. Định nghĩa chính thức

Giả sử `f(n)` và `g(n)` là các hàm không âm với `n` đủ lớn, đồng thời `g(n)` dương từ một ngưỡng nào đó trở đi. Ta nói:

\[
f(n) = O(g(n))
\]

nếu tồn tại hai hằng số `c > 0` và `n₀` sao cho:

\[
\boxed{0 \le f(n) \le c\,g(n)\quad
\text{với mọi } n \ge n_0.}
\]

Đối với kích thước đầu vào nguyên, `n` và `n₀` thường được hiểu là số nguyên không âm. Nếu ngưỡng tìm được không nguyên, ta có thể chọn một số nguyên lớn hơn hoặc bằng nó.

Định nghĩa này có bốn thành phần cần đọc đúng:

- **`f(n)`:** hàm cần được chặn, thường là số thao tác hoặc thời gian chạy của thuật toán.
- **`g(n)`:** hàm dùng làm mốc so sánh, chẳng hạn `1`, `log n`, `n`, `n log n` hoặc `n²`.
- **`c`:** một hằng số dương, không phụ thuộc vào `n`.
- **`n₀`:** một ngưỡng cố định; bất đẳng thức phải đúng với mọi `n` từ ngưỡng này trở đi.

Nói cách khác, ta không yêu cầu bất đẳng thức đúng với mọi kích thước đầu vào. Ta chỉ cần tìm được một cặp `c`, `n₀` để nó đúng mãi về sau.

## 2. Hiểu vai trò của hằng số và ngưỡng

Giả sử cần chứng minh `3n + 7 = O(n)`. Ta cần tìm `c` và `n₀` sao cho:

\[
3n + 7 \le cn \quad\text{với mọi } n \ge n_0.
\]

Khi `n ≥ 7`, ta có `7 ≤ n`. Vì vậy:

\[
3n + 7 \le 3n + n = 4n.
\]

Ta có thể chọn `c = 4` và `n₀ = 7`. Theo định nghĩa, `3n + 7 = O(n)`.

Trong ví dụ này, `c = 4` và `n₀ = 7` chỉ là một cặp phù hợp. Ta có thể chọn hệ số lớn hơn hoặc ngưỡng lớn hơn nếu bất đẳng thức vẫn đúng. Định nghĩa chỉ yêu cầu tồn tại ít nhất một cặp, không yêu cầu tìm cặp nhỏ nhất.

Hình dung theo trục kích thước đầu vào: trước `n₀`, đường biểu diễn `f(n)` có thể nằm trên hoặc dưới `c g(n)` tùy ý; từ `n₀` trở đi, đường `c g(n)` phải nằm trên hoặc trùng với `f(n)`.

```mermaid
flowchart LR
    A[Chọn hàm f và g] --> B[Tìm c > 0]
    B --> C[Tìm ngưỡng n₀]
    C --> D{Bất đẳng thức đúng với mọi n đủ lớn?}
    D -->|Có| E[Kết luận f(n) = O(g(n))]
    D -->|Không| F[Cặp c, n₀ này chưa chứng minh được]
    F --> B
```

## 3. Ví dụ chứng minh bằng định nghĩa

### 3.1. Chứng minh `5n² + 3n + 8 = O(n²)`

Với mọi `n ≥ 1`, ta có:

\[
3n \le 3n^2,\qquad 8 \le 8n^2.
\]

Do đó:

\[
\begin{aligned}
5n^2 + 3n + 8
&\le 5n^2 + 3n^2 + 8n^2 \\
&= 16n^2.
\end{aligned}
\]

Chọn `c = 16` và `n₀ = 1`. Bất đẳng thức đúng với mọi `n ≥ n₀`, nên:

\[
5n^2 + 3n + 8 = O(n^2).
\]

### 3.2. Chứng minh `7n + 20 = O(n)`

Với mọi `n ≥ 20`, ta có `20 ≤ n`, nên:

\[
7n + 20 \le 7n + n = 8n.
\]

Chọn `c = 8`, `n₀ = 20`. Suy ra `7n + 20 = O(n)`.

### 3.3. Chứng minh `n log n + 4n = O(n log n)`

Với `n ≥ 2`, ta có `log_2 n ≥ 1`, do đó:

\[
4n \le 4n\log_2 n.
\]

Suy ra:

\[
n\log_2 n + 4n \le 5n\log_2 n.
\]

Chọn `c = 5`, `n₀ = 2`. Vậy hàm đã cho thuộc `O(n log n)`.

## 4. Cách tìm c và n₀ trong một chứng minh

Không có một công thức duy nhất để tìm `c` và `n₀` cho mọi cặp hàm. Tuy nhiên, với các hàm đa thức và tổng các số hạng không âm, có thể dùng quy trình sau:

1. Viết bất đẳng thức cần chứng minh: `f(n) ≤ c g(n)`.
2. Chọn một ngưỡng đơn giản để so sánh các số hạng, thường là `n ≥ 1` hoặc `n ≥ 2`.
3. Biểu diễn mỗi số hạng của `f(n)` bằng một cận là hằng số nhân với `g(n)`.
4. Cộng các cận để thu được một hệ số `c` cụ thể.
5. Kiểm tra bất đẳng thức có đúng với mọi `n ≥ n₀` hay không.

Ví dụ, với `f(n) = 2n² + 9n + 6` và `g(n) = n²`, khi `n ≥ 1`:

\[
9n \le 9n^2,\qquad 6 \le 6n^2.
\]

Vì thế:

\[
2n^2 + 9n + 6 \le 17n^2.
\]

Ta chọn `c = 17`, `n₀ = 1`. Trong bài chứng minh khác, có thể tìm được hệ số nhỏ hơn hoặc ngưỡng khác; miễn là các hằng số thỏa định nghĩa.

Đôi khi cần chọn `n₀` lớn hơn để một số điều kiện trở nên đúng. Chẳng hạn, với `f(n) = n + 100` và `g(n) = n`, ta chọn `n₀ = 100`, khi đó `100 ≤ n` và:

\[
n + 100 \le 2n.
\]

Vậy có thể lấy `c = 2`, `n₀ = 100`. Điều này minh họa vì sao ngưỡng đủ lớn là một phần thiết yếu của định nghĩa.

## 5. Bác bỏ một cận O bằng phản chứng

Để chứng minh `f(n)` không thuộc `O(g(n))`, ta phải chỉ ra rằng **không tồn tại** bất kỳ cặp hằng số `c > 0`, `n₀` nào thỏa bất đẳng thức định nghĩa.

Xét mệnh đề `n² = O(n)`. Giả sử mệnh đề đúng. Khi đó tồn tại `c > 0` và `n₀` sao cho:

\[
n^2 \le cn \quad\text{với mọi } n \ge n_0.
\]

Với `n > 0`, chia hai vế cho `n`:

\[
n \le c.
\]

Nhưng ta có thể chọn một số nguyên `n` lớn hơn cả `n₀` và `c`. Khi đó `n ≤ c` không còn đúng, tạo mâu thuẫn. Vì vậy:

\[
n^2 \notin O(n).
\]

Lập luận tương tự cho thấy `n log n` không thuộc `O(n)`: nếu `n log n ≤ cn` với mọi `n` đủ lớn thì chia cho `n` sẽ cho `log n ≤ c`, trái với việc logarit tăng không giới hạn.

Khi bác bỏ một cận, chỉ đưa ra vài giá trị `n` mà bất đẳng thức sai là chưa đủ. Định nghĩa chỉ yêu cầu bất đẳng thức đúng từ một ngưỡng nào đó trở đi; ta cần lập luận rằng với mọi lựa chọn `c` và `n₀`, vẫn có một `n ≥ n₀` làm bất đẳng thức thất bại.

## 6. Cận O có thể lỏng

Nếu `f(n) = O(g(n))`, điều đó chỉ khẳng định `g(n)` là một cận trên tiệm cận. Cận này có thể không chặt.

Ví dụ:

\[
n = O(n),\qquad n = O(n^2),\qquad n = O(n^3).
\]

Cả ba mệnh đề đều đúng khi `n ≥ 1`, nhưng `O(n²)` và `O(n³)` là các cận lỏng hơn cho hàm `n`. Trong phân tích thuật toán, ta thường muốn tìm một cận có ích để so sánh tốc độ tăng, nhưng định nghĩa `O` tự nó không yêu cầu cận phải chặt.

Nếu muốn biểu diễn cận trên và cận dưới cùng bậc, ta dùng `Θ`. Nếu muốn nói về cận dưới tiệm cận, ta dùng `Ω`.

| Ký hiệu | Điều kiện bằng hằng số và ngưỡng | Ý nghĩa |
|---|---|---|
| `O(g(n))` | Tồn tại `c > 0`, `n₀` sao cho `f(n) ≤ c g(n)` khi `n ≥ n₀` | Cận trên |
| `Ω(g(n))` | Tồn tại `c > 0`, `n₀` sao cho `f(n) ≥ c g(n)` khi `n ≥ n₀` | Cận dưới |
| `Θ(g(n))` | Tồn tại `c₁,c₂ > 0`, `n₀` sao cho `c₁g(n) ≤ f(n) ≤ c₂g(n)` khi `n ≥ n₀` | Cận chặt |

Ví dụ `3n² + 2n + 1 = Θ(n²)` vì có thể chứng minh cả cận trên và cận dưới theo `n²`. Từ đó cũng suy ra `3n² + 2n + 1 = O(n²)`, nhưng chiều ngược lại không đúng trong mọi trường hợp.

## 7. Những nhầm lẫn thường gặp

**Cho rằng `O` là thời gian chạy chính xác.** `O(n)` không có nghĩa chương trình mất đúng `n` giây hoặc đúng `n` thao tác. Nó mô tả một cận tăng trưởng đến sai khác bởi hằng số và các hành vi ở kích thước nhỏ.

**Cho rằng hệ số `c` phải nhỏ nhất.** Định nghĩa chỉ cần tồn tại một hệ số phù hợp. Hệ số lớn hơn vẫn hợp lệ nếu bất đẳng thức đúng từ ngưỡng đã chọn.

**Quên ngưỡng `n₀`.** Một bất đẳng thức có thể sai ở vài giá trị nhỏ nhưng vẫn chứng minh được cận tiệm cận. Phải ghi rõ từ ngưỡng nào trở đi bất đẳng thức đúng.

**Để `c` phụ thuộc vào `n`.** Nếu chọn `c = n`, ta không còn một hằng số cố định; cách chọn đó không đáp ứng định nghĩa.

**Chỉ thử một số giá trị.** Kiểm tra bằng bảng số có thể giúp phát hiện lỗi, nhưng chứng minh cần bao quát mọi `n ≥ n₀`.

**Đồng nhất `O` với `Θ`.** `O(n²)` chỉ cho cận trên. Muốn kết luận cận chặt `Θ(n²)`, cần chứng minh thêm cận dưới tương ứng.

**Bỏ qua điều kiện miền xác định.** Khi dùng `g(n)` làm cận, cần bảo đảm hàm này không âm và dương từ một ngưỡng trở đi theo mô hình đang xét. Với hàm chi phí thuật toán, các giá trị thường không âm.

## 8. Liên hệ với phân tích thời gian chạy

Giả sử một thuật toán thực hiện số thao tác:

\[
T(n) = 6n^2 + 4n + 12.
\]

Với `n ≥ 1`, ta có `4n ≤ 4n²` và `12 ≤ 12n²`. Vì vậy:

\[
T(n) \le 6n^2 + 4n^2 + 12n^2 = 22n^2.
\]

Chọn `c = 22`, `n₀ = 1`, ta có `T(n) = O(n²)`. Cách chứng minh này không cần biết chính xác thuật toán chạy bao nhiêu giây trên CPU. Nó chỉ cần một mô hình đếm thao tác và một bất đẳng thức hợp lệ.

Nếu một chương trình có nhiều thành phần chi phí, ví dụ `T(n) = 4n² + 7n log n + 3n + 20`, ta có thể chặn từng thành phần bởi một hằng số nhân với `n²` khi `n` đủ lớn. Từ đó suy ra `T(n) = O(n²)`. Quy tắc “giữ số hạng tăng nhanh nhất” là kết quả của một chứng minh cận như vậy, không phải một phép bỏ số hạng tùy ý.

Trong thực tế, hai thuật toán cùng thuộc `O(n²)` vẫn có thể khác nhau đáng kể do hệ số, chi phí khởi tạo, cấu trúc dữ liệu và hành vi cache. Ký hiệu tiệm cận mô tả xu hướng khi `n` lớn; phép đo trên máy thật bổ sung thông tin về kích thước cụ thể và môi trường thực thi.

## 9. Quy trình chứng minh một mệnh đề O

Khi được yêu cầu chứng minh `f(n) = O(g(n))`, hãy trình bày đủ các phần:

1. Nêu miền giá trị của `n` và điều kiện để `g(n)` dương.
2. Viết đúng điều cần chứng minh: tìm `c > 0` và `n₀` sao cho `f(n) ≤ c g(n)` với mọi `n ≥ n₀`.
3. Chọn một ngưỡng thuận tiện và biến đổi bất đẳng thức.
4. Chỉ ra rõ hệ số `c` và ngưỡng `n₀` đã chọn.
5. Kết luận theo định nghĩa.

Nếu cần chứng minh một mệnh đề không đúng, giả sử tồn tại `c` và `n₀`, rồi tìm cách chọn `n` đủ lớn để tạo mâu thuẫn. Đừng chỉ nói hàm này “tăng nhanh hơn” hàm kia mà không liên hệ nhận xét đó với định nghĩa.

Định nghĩa bằng hằng số và ngưỡng là nền tảng của ký hiệu `O`: nó biến ý tưởng “tăng không nhanh hơn” thành một điều kiện toán học có thể kiểm chứng. Khi hiểu rõ vai trò của `c` và `n₀`, ta có thể chứng minh cận một cách minh bạch, phân biệt cận lỏng với cận chặt và sử dụng ký hiệu tiệm cận chính xác hơn trong phân tích thuật toán.
