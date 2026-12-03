# Tổng điều hòa và xấp xỉ bằng logarit

Trong phân tích thuật toán, không phải tổng nào cũng có thể tính bằng cách nhân số hạng với số lần lặp. Có những vòng lặp mà số lượt thực hiện giảm dần theo chỉ số, chẳng hạn lượt thứ nhất làm `n` thao tác, lượt thứ hai làm khoảng `n/2`, lượt thứ ba làm khoảng `n/3`. Tổng chi phí khi đó chứa biểu thức

\[
H_n = 1 + \frac12 + \frac13 + \cdots + \frac1n,
\]

được gọi là **số điều hòa thứ `n`**. Tổng này tăng chậm hơn tuyến tính nhưng vẫn không bị chặn khi `n` tăng. Điểm quan trọng là `H_n` có cùng bậc tăng trưởng với logarit tự nhiên: `H_n = Θ(ln n)`. Nhờ xấp xỉ này, ta có thể chuyển một tổng phân số dài thành biểu thức dễ đọc và dễ so sánh trong phân tích thời gian.

Trong module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, các công cụ toán học như tổng, logarit và xấp xỉ tiệm cận giúp biến mô tả vòng lặp thành hàm chi phí theo kích thước đầu vào. Bài này xây dựng các cận cho tổng điều hòa, giải thích hằng số Euler–Mascheroni và minh họa cách nhận ra `Θ(n log n)` trong các thuật toán.

## 1. Định nghĩa tổng điều hòa

Với số nguyên `n ≥ 1`, số điều hòa thứ `n` được định nghĩa là:

\[
H_n = \sum_{i=1}^{n}\frac1i.
\]

Một vài giá trị đầu tiên:

| `n` | `H_n` xấp xỉ |
|---:|---:|
| 1 | 1,0000 |
| 2 | 1,5000 |
| 3 | 1,8333 |
| 4 | 2,0833 |
| 5 | 2,2833 |
| 10 | 2,9290 |

Ta có thể tính tuần tự bằng truy hồi:

\[
H_0 = 0, \qquad H_n = H_{n-1} + \frac1n.
\]

Định nghĩa này cho thấy mỗi khi tăng kích thước thêm một đơn vị, tổng chỉ tăng thêm `1/n`. Số hạng mới ngày càng nhỏ, nên `H_n` tăng chậm dần. Tuy vậy, tổng vẫn tăng mãi; việc các số hạng tiến về 0 không có nghĩa tổng vô hạn của chúng hội tụ.

## 2. So sánh tổng với diện tích dưới đồ thị

Ta dùng hàm `f(x) = 1/x`, là hàm dương và giảm trên miền `x > 0`. Vì hàm giảm, diện tích dưới đồ thị có thể được so sánh với các hình chữ nhật có chiều rộng 1 và chiều cao lấy tại đầu mút của mỗi khoảng.

Với mỗi `i` từ 1 đến `n`, trên đoạn `[i, i+1]` ta có `1/x ≤ 1/i`. Do đó:

\[
\int_i^{i+1}\frac{1}{x}\,dx \le \frac1i.
\]

Cộng các bất đẳng thức từ `i = 1` đến `n`:

\[
\int_1^{n+1}\frac{1}{x}\,dx
\le \sum_{i=1}^{n}\frac1i = H_n.
\]

Vì nguyên hàm của `1/x` là `ln x`, ta được:

\[
\boxed{\ln(n+1) \le H_n.}
\]

Để tìm cận trên, với mỗi `i` từ 2 đến `n`, trên đoạn `[i-1, i]` ta có `1/x ≥ 1/i`. Vì vậy:

\[
\frac1i \le \int_{i-1}^{i}\frac{1}{x}\,dx.
\]

Cộng từ `i = 2` đến `n`, rồi cộng thêm số hạng đầu tiên bằng 1:

\[
H_n \le 1 + \int_1^n\frac{1}{x}\,dx
     = 1 + \ln n.
\]

Kết hợp hai phía:

\[
\boxed{\ln(n+1) \le H_n \le 1 + \ln n.}
\]

Hai cận này đủ để kết luận `H_n = Θ(ln n)`. Chúng cũng chứng minh tổng điều hòa phân kỳ: khi `n` tăng không giới hạn, cận dưới `ln(n+1)` cũng tăng không giới hạn.

## 3. Vì sao logarit xuất hiện?

Logarit tự nhiên `ln n` là diện tích dưới đường cong `1/x` từ 1 đến `n`:

\[
\ln n = \int_1^n \frac{1}{x}\,dx.
\]

Trong khi đó, `H_n` cộng các giá trị rời rạc `1, 1/2, ..., 1/n`. Vì hàm `1/x` giảm đều, tổng các hình chữ nhật đơn vị gần với diện tích dưới đường cong. Khi `n` lớn, sai khác giữa tổng và logarit tiến dần đến một hằng số hữu hạn.

Có thể hình dung phép so sánh qua các hình chữ nhật sau:

```text
Chiều cao
  1.0 |▉
      |▉ ▉
      |▉ ▉ ▉
      |▉ ▉ ▉ ▉
      +--------------------> chỉ số i
        1  2  3  4  ...

Mỗi cột có chiều rộng 1 và chiều cao 1/i.
Tổng diện tích các cột là H_n.
Diện tích dưới đường cong y = 1/x được mô tả bởi ln n.
```

Điều quan trọng không phải là hai đại lượng bằng nhau, mà là chúng chỉ khác nhau một lượng bị chặn khi `n` tăng. Vì vậy, trong ký pháp tiệm cận, có thể thay `H_n` bằng `Θ(log n)` khi chỉ cần bậc tăng trưởng.

## 4. Hằng số Euler–Mascheroni và xấp xỉ chính xác hơn

Hiệu `H_n - ln n` giảm dần và luôn dương. Hiệu này tiến tới một hằng số được gọi là **hằng số Euler–Mascheroni**, ký hiệu `γ`:

\[
\gamma = \lim_{n\to\infty}(H_n - \ln n)
\approx 0.5772156649.
\]

Do đó, khi `n` lớn:

\[
H_n = \ln n + \gamma + o(1).
\]

Một khai triển tiệm cận chính xác hơn là:

\[
H_n = \ln n + \gamma + \frac{1}{2n}
      - \frac{1}{12n^2} + O\left(\frac{1}{n^4}\right).
\]

Trong nhiều bài phân tích thuật toán, chỉ cần `H_n = ln n + O(1)` hoặc `H_n = Θ(ln n)`. Các số hạng `γ`, `1/(2n)` và những hiệu chỉnh nhỏ hơn không làm thay đổi bậc tăng trưởng. Khi cần ước lượng số lượng cụ thể, các số hạng hiệu chỉnh giúp kết quả gần hơn.

Ví dụ, với `n = 10`, `ln 10` xấp xỉ 2,3026 trong khi `H_10` xấp xỉ 2,9290. Sai khác khoảng 0,6264, gần với `γ`; khi `n` lớn hơn, sai khác tiến gần `γ` hơn nữa.

## 5. Logarit trong ký pháp tiệm cận

Trong phân tích độ phức tạp, cơ số của logarit thường không ảnh hưởng đến bậc tăng trưởng nếu cơ số là hằng số lớn hơn 1. Với `a > 1`:

\[
\log_a n = \frac{\ln n}{\ln a}.
\]

Vì `1/ln a` là hằng số, `log_a n = Θ(ln n)`. Do đó, `O(log_2 n)`, `O(log_{10} n)` và `O(ln n)` đều mô tả cùng một bậc tiệm cận. Tuy nhiên, khi tính số phép chia đôi hoặc chiều cao cây, cơ số cụ thể vẫn có thể hữu ích cho việc diễn giải.

Các cận tích phân cho ta cách đơn giản để nhận ra logarit trong tổng. Nếu một tổng có số hạng gần `1/i`, ta thường kỳ vọng xuất hiện `ln n`. Nếu số hạng gần `1/i^p` với `p` khác 1, tốc độ có thể khác:

- `p > 1`: tổng `\sum_{i=1}^{n} 1/i^p` bị chặn khi `n` tăng.
- `p = 1`: tổng là `H_n`, tăng theo `Θ(ln n)`.
- `0 < p < 1`: tổng tăng theo `Θ(n^{1-p})`.

Đây là một phép nhận dạng hữu ích khi gặp tổng trong phân tích vòng lặp, xác suất hoặc cấu trúc dữ liệu.

## 6. Ứng dụng: vòng lặp có số lượt giảm theo chỉ số

Xét đoạn giả mã:

```text
for i = 1 to n
    j = i
    while j <= n
        process(i, j)
        j = j + i
```

Khi `i` cố định, `j` nhận các giá trị `i, 2i, 3i, ...` không vượt quá `n`. Số lần chạy thân vòng lặp trong là:

\[
\left\lfloor\frac{n}{i}\right\rfloor.
\]

Tổng số lần gọi `process` trên mọi lượt của vòng ngoài là:

\[
\begin{aligned}
T(n)
&= \sum_{i=1}^{n}\left\lfloor\frac{n}{i}\right\rfloor \\
&= \Theta\left(n\sum_{i=1}^{n}\frac1i\right) \\
&= \Theta(nH_n) \\
&= \Theta(n\log n).
\end{aligned}
\]

Để thấy bước thứ hai, dùng bất đẳng thức:

\[
\frac{n}{i}-1 < \left\lfloor\frac{n}{i}\right\rfloor
\le \frac{n}{i}.
\]

Cộng theo `i` cho ta cận trên `nH_n` và cận dưới lớn hơn `nH_n - n`. Vì `H_n = Θ(ln n)`, tổng có bậc `Θ(n log n)`.

Ví dụ này cho thấy không thể chỉ đếm số lượt vòng ngoài rồi kết luận `O(n)`. Vòng trong không chạy cùng một số lần ở mọi lượt: nó chạy nhiều nhất ở đầu và ít dần khi `i` tăng. Tổng các lượt chính là tổng điều hòa nhân với `n`.

## 7. Ứng dụng: bài toán thu thập đủ các loại phiếu

Giả sử có `n` loại phiếu và mỗi lần nhận được một loại, mọi loại có xác suất như nhau, các lần nhận độc lập. Ta muốn biết số lần nhận kỳ vọng để có đủ tất cả các loại.

Khi đã có `j` loại khác nhau, xác suất lần nhận tiếp theo là một loại mới bằng `(n-j)/n`. Số lần thử kỳ vọng để nhận được một loại mới tiếp theo là nghịch đảo xác suất đó:

\[
\frac{n}{n-j}.
\]

Đặt `r = n-j`, số loại còn thiếu. Khi còn `r` loại chưa có, thời gian chờ kỳ vọng để nhận được một loại mới là `n/r`. Cộng thời gian chờ cho `r = n, n-1, ..., 1`:

\[
\begin{aligned}
\mathbb{E}[T]
&= \frac{n}{n} + \frac{n}{n-1} + \cdots + \frac{n}{1} \\
&= n\left(1 + \frac12 + \cdots + \frac1n\right) \\
&= nH_n \\
&= n\ln n + \gamma n + o(n).
\end{aligned}
\]

Vì vậy, số lần nhận kỳ vọng là `Θ(n log n)`. Đây là ví dụ cho thấy tổng điều hòa xuất hiện cả trong phân tích xác suất, không chỉ trong đếm vòng lặp.

## 8. Một số biến đổi tổng thường gặp

Khi phân tích chương trình, ta thường cần chuyển tổng về dạng quen thuộc. Các công thức sau hữu ích:

| Tổng | Bậc tăng trưởng |
|---|---|
| `\sum_{i=1}^{n} 1` | `Θ(n)` |
| `\sum_{i=1}^{n} i` | `Θ(n²)` |
| `\sum_{i=1}^{n} 1/i` | `Θ(log n)` |
| `\sum_{i=1}^{n} n/i` | `Θ(n log n)` |
| `\sum_{i=1}^{n} 1/i²` | `Θ(1)` |

Một vài quy tắc biến đổi:

1. **Tách hằng số:** `\sum c a_i = c\sum a_i` với `c` không phụ thuộc chỉ số.
2. **Tách tổng:** `\sum (a_i+b_i)=\sum a_i+\sum b_i`.
3. **Bỏ phần sàn khi xét bậc:** nếu tổng sai khác với tổng liên tục bởi một lượng `O(n)` và số hạng chính là `Θ(n log n)`, bậc tổng vẫn là `Θ(n log n)`.
4. **So sánh bằng tích phân:** với hàm dương, đơn điệu, có thể kẹp tổng giữa hai tích phân lân cận.

Khi dùng các quy tắc này, cần kiểm tra miền chỉ số và điều kiện của tham số. Chẳng hạn, tổng từ `i = 0` của `1/i` không xác định; tổng điều hòa bắt đầu từ `i = 1`.

## 9. Quy trình nhận dạng tổng điều hòa trong phân tích thuật toán

Khi gặp một đoạn mã có vòng lặp lồng nhau hoặc một tổng trong công thức truy hồi, hãy làm theo các bước:

1. Xác định số lượt thực hiện của vòng trong theo chỉ số vòng ngoài.
2. Viết tổng số thao tác dưới dạng tổng sigma, giữ nguyên các giới hạn và phép làm tròn.
3. Tìm xem số hạng có dạng `1/i`, `n/i` hoặc có thể kẹp giữa các biểu thức tương đương hay không.
4. Dùng so sánh tích phân để chứng minh cận trên và cận dưới.
5. Thay `H_n` bằng `Θ(log n)` khi chỉ cần bậc tăng trưởng; giữ thêm `γ` và các số hạng hiệu chỉnh nếu cần ước lượng chính xác hơn.
6. Kiểm tra các trường hợp nhỏ và giới hạn của vòng lặp để tránh bỏ sót số hạng đầu hoặc cuối.

Tổng điều hòa là một ví dụ điển hình về cách toán học biến một chuỗi thao tác không đều thành một mô hình chi phí dễ hiểu. Khi nhận ra `H_n`, ta biết ngay tổng tăng theo logarit; khi tổng được nhân với `n`, ta thường thu được `Θ(n log n)`. Kết hợp phép đếm thao tác với so sánh tích phân giúp lập luận này có cơ sở rõ ràng thay vì chỉ dựa vào trực giác.
